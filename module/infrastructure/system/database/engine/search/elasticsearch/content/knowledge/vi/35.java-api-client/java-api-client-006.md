# CRUD, optimistic concurrency và xử lý ElasticsearchException

## 1. Mục tiêu và phạm vi

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, ứng dụng Java thường cần tạo, đọc, cập nhật và xóa document trong Elasticsearch. Những thao tác này có vẻ đơn giản, nhưng khi nhiều request cùng sửa một document, khi ứng dụng gửi lại request sau timeout hoặc khi cluster trả lỗi, dữ liệu có thể bị ghi đè, cập nhật trùng hoặc mất thay đổi của người dùng khác.

Elasticsearch cung cấp Java API Client chính thức trong package `co.elastic.clients.elasticsearch`. Client có API kiểu hóa cho request/response, hỗ trợ ánh xạ JSON sang lớp Java và cung cấp cả API đồng bộ lẫn bất đồng bộ. Bài học tập trung vào CRUD, optimistic concurrency control (OCC) bằng `seq_no`/`primary_term` và cách phân loại ngoại lệ.

Sau bài học, người học có thể:

1. Cấu hình Elasticsearch Java API Client và quản lý vòng đời kết nối.
2. Ánh xạ document giữa Java record/class và JSON trong Elasticsearch.
3. Phân biệt `index`, `create`, `get`, `update` và `delete`.
4. Đọc response của CRUD, bao gồm `result`, `_version`, `_seq_no`, `_primary_term` và shard statistics.
5. Thực hiện cập nhật có điều kiện bằng `if_seq_no` và `if_primary_term`.
6. Nhận diện version conflict HTTP 409 và xử lý theo nghiệp vụ.
7. Phân biệt `ElasticsearchException`, `TransportException` và lỗi I/O/serialization.
8. Thiết kế retry có giới hạn, có backoff và an toàn với tính idempotent của thao tác.
9. Kiểm tra lỗi từng item trong Bulk API.
10. Xây dựng repository/service Java có thể kiểm thử và vận hành ổn định.

## 2. Java API Client trong kiến trúc ứng dụng

### 2.1. Ba thành phần chính

Java API Client gồm ba phần:

- **API client**: các lớp như `ElasticsearchClient` cung cấp phương thức typed cho API của Elasticsearch.
- **JSON mapper**: chuyển đổi object Java sang JSON và ngược lại. Cấu hình mặc định hiện dùng Jackson 2.
- **Transport**: thực hiện HTTP, quản lý kết nối và truyền request/response. Java API Client 9.x dùng REST 5 client làm transport mặc định.

Luồng gọi điển hình:

```mermaid
flowchart LR
    A["Application service"] --> B["Repository"]
    B --> C["ElasticsearchClient"]
    C --> D["JSON mapper"]
    C --> E["HTTP transport"]
    E --> F["Elasticsearch REST API"]
    F --> G["Primary shard"]
    G --> H["Replica shards"]
    F --> E
    E --> C
    C --> B
    B --> A
```

Ứng dụng làm việc với các kiểu Java và builder của client; transport đảm nhiệm giao tiếp HTTP. Điều này giúp code không phải tự ghép URL, serialize JSON hoặc parse response thủ công.

### 2.2. Chọn đúng client và phiên bản

Java API Client là client chính thức hiện hành cho ứng dụng Java. Không nhầm nó với:

- **Transport Client** cũ: đã bị loại bỏ khỏi các phiên bản Elasticsearch hiện đại.
- **Java High Level REST Client**: client đời trước, đã deprecated trong nhánh 7.x và không phải lựa chọn cho code mới.
- **Elasticsearch server internal Java API**: các lớp nội bộ của server không phải API để ứng dụng bên ngoài phụ thuộc.

Tại thời điểm tài liệu được cập nhật, trang cài đặt chính thức minh họa Java API Client `9.5.0` và yêu cầu Java 17 trở lên. Hãy chọn client theo major version tương thích với cluster; client 9.x dùng với server 9.x, client 8.x dùng theo nhánh server 8.x còn được hỗ trợ. Client forward-compatible trong cùng major theo chính sách Elastic, nhưng tính năng mới của server chỉ được client hiểu khi phiên bản client có API tương ứng.

### 2.3. Cài dependency

Ví dụ Maven:

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>9.5.0</version>
</dependency>
```

Ví dụ Gradle:

```groovy
dependencies {
    implementation 'co.elastic.clients:elasticsearch-java:9.5.0'
}
```

Nếu cluster đang chạy nhánh 8.x, thay dependency bằng phiên bản Java API Client tương ứng với nhánh 8.x được hỗ trợ. Không ép ứng dụng dùng client 9.x chỉ vì đó là ví dụ mới nhất.

## 3. Kết nối và quản lý vòng đời client

### 3.1. Kết nối bằng API key

Với Elastic Cloud hoặc endpoint đã cấp API key:

```java
String endpoint = System.getenv("ES_URL");
String apiKey = System.getenv("ES_API_KEY");

if (endpoint == null || endpoint.isBlank()
        || apiKey == null || apiKey.isBlank()) {
    throw new IllegalStateException("Missing Elasticsearch connection settings");
}

ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
    .host(endpoint)
    .apiKey(apiKey)
);
```

`ES_URL` là endpoint HTTPS của deployment; `ES_API_KEY` lấy từ secret manager hoặc biến môi trường. Không hard-code API key, password hoặc certificate private key trong source code, file cấu hình commit vào Git hay log.

### 3.2. Kết nối self-managed bằng CA fingerprint

Với cluster self-managed đã bật security, cần xác thực và kiểm tra certificate TLS. Có thể tạo `SSLContext` từ fingerprint của HTTP CA:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.transport.TransportUtils;
import javax.net.ssl.SSLContext;

String endpoint = System.getenv("ES_URL"); // ví dụ https://localhost:9200
String username = System.getenv("ES_USERNAME");
String password = System.getenv("ES_PASSWORD");
String fingerprint = System.getenv("ES_CA_FINGERPRINT");

SSLContext sslContext =
    TransportUtils.sslContextFromCaFingerprint(fingerprint);

ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
    .host(endpoint)
    .usernameAndPassword(username, password)
    .sslContext(sslContext)
);
```

Có thể dùng `TransportUtils.sslContextFromHttpCaCrt(...)` nếu ứng dụng có file `http_ca.crt`. Không dùng `insecureSSLContext()` trong production vì nó chấp nhận certificate không đáng tin cậy và tạo nguy cơ man-in-the-middle.

### 3.3. Đóng client đúng lúc

Client giữ transport và connection pool. Không tạo một client mới cho mỗi request hoặc mỗi lần gọi repository. Trong ứng dụng server, tạo client một lần ở application lifecycle, chia sẻ cho các service/repository và đóng khi ứng dụng shutdown. Trong chương trình nhỏ hoặc lab, có thể dùng try-with-resources:

```java
try (ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
        .host(endpoint)
        .apiKey(apiKey))) {
    // Thực hiện các thao tác CRUD.
}
```

Đóng client sẽ đóng transport và các kết nối mạng bên dưới. Nếu dùng dependency injection, đăng ký client như một bean có lifecycle rõ ràng và cấu hình destroy/close khi context dừng.

## 4. Mô hình document và mapping

### 4.1. Java record đại diện document

Ví dụ một sản phẩm:

```java
public record Product(
    String sku,
    String name,
    double price,
    String status
) {}

public record ProductStatusPatch(String status) {}
```

`Product` là document đầy đủ; `ProductStatusPatch` là phần dữ liệu nhỏ dùng khi update. Java API Client dùng JSON mapper để serialize/deserialize các object này. Record phù hợp với Java 17+, nhưng lớp Java phải tương thích với mapping và tên field thực tế trong index.

Đặt mỗi public record trong file Java cùng tên, hoặc khai báo chúng như nested record trong một class nếu muốn gom ví dụ vào một file.

### 4.2. Mapping phải khớp kiểu dữ liệu

Ví dụ mapping cho index `products`:

```http
PUT /products
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

Mapping cần được tạo trước khi index dữ liệu production, thường qua index template hoặc migration. Dynamic mapping tiện cho lab, nhưng có thể suy luận kiểu field sai nếu document đầu tiên gửi giá trị không đúng định dạng. Nếu Java record đổi tên field hoặc kiểu dữ liệu, hãy đánh giá migration/mapping tương ứng.

### 4.3. ID và routing

Document ID có thể do ứng dụng cung cấp, ví dụ SKU, hoặc để Elasticsearch tự sinh. ID xác định document trong index; nếu cùng ID được index lại, thao tác index mặc định thay thế nội dung document.

Nếu mapping dùng custom routing, mọi thao tác đọc, update và delete phải truyền cùng routing value đã dùng khi ghi. Thiếu routing có thể khiến GET không tìm thấy document hoặc DELETE/UPDATE báo lỗi nếu `_routing` được đặt `required`.

## 5. CRUD bằng ElasticsearchClient

### 5.1. Tạo index

Trong lab, có thể tạo index bằng client:

```java
client.indices().create(create -> create
    .index("products-java-lab")
);
```

Trong môi trường thực tế, tạo index qua template/migration với mapping và settings đã được duyệt. Lệnh tạo index sẽ lỗi nếu index cùng tên đã tồn tại; không bắt lỗi rồi bỏ qua mà không xác nhận mapping hiện hữu có đúng không.

### 5.2. Create: chỉ tạo nếu ID chưa tồn tại

`opType(OpType.Create)` bảo đảm thao tác chỉ thành công nếu document ID chưa có:

```java
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

Product product = new Product(
    "bk-100",
    "City Bike",
    123.0,
    "draft"
);

IndexResponse response = client.index(index -> index
    .index("products")
    .id(product.sku())
    .opType(OpType.Create)
    .document(product)
);

System.out.println("id = " + response.id());
System.out.println("result = " + response.result());
System.out.println("seq_no = " + response.seqNo());
System.out.println("primary_term = " + response.primaryTerm());
```

Nếu ID đã tồn tại, server trả version conflict `409`. Đây là hành vi đúng của create-only, không phải lỗi cần retry vô điều kiện. Có thể dùng ID ổn định để chống tạo trùng khi ứng dụng gửi lại một event; khi nhận conflict sau timeout, đọc document hiện có để xác minh request trước có thể đã thành công hay không.

### 5.3. Index: tạo mới hoặc thay toàn bộ document

Nếu bỏ `opType(Create)`, thao tác index mặc định tạo document nếu chưa có hoặc thay toàn bộ `_source` của document cùng ID:

```java
IndexResponse response = client.index(index -> index
    .index("products")
    .id(product.sku())
    .document(product)
);

System.out.println("version = " + response.version());
System.out.println("result = " + response.result());
```

Không dùng index để gửi một object chỉ chứa vài field với ý định patch. Những field không có trong object có thể biến mất khỏi document vì index thay toàn bộ source.

### 5.4. Get: đọc document theo ID

```java
import co.elastic.clients.elasticsearch.core.GetResponse;

GetResponse<Product> response = client.get(request -> request
    .index("products")
    .id("bk-100"),
    Product.class
);

if (response.found()) {
    Product product = response.source();
    System.out.println(product);
    System.out.println("seq_no = " + response.seqNo());
    System.out.println("primary_term = " + response.primaryTerm());
} else {
    System.out.println("Product does not exist");
}
```

GET theo ID là realtime theo mặc định và không phụ thuộc chu kỳ refresh như Search API. Vì vậy document vừa index có thể đọc bằng GET ngay cả khi chưa xuất hiện trong kết quả search. Khi `found()` là false, đó là document không tồn tại trong index đích; index không tồn tại hoặc request không được phép vẫn có thể trả exception.

### 5.5. Update: cập nhật một phần document

Update API nhận partial document qua `doc(...)`, hoặc script. Ví dụ chỉ đổi trạng thái:

```java
import co.elastic.clients.elasticsearch.core.UpdateResponse;

UpdateResponse<Product> response = client.update(update -> update
    .index("products")
    .id("bk-100")
    .doc(new ProductStatusPatch("published")),
    Product.class
);

System.out.println("result = " + response.result());
System.out.println("version = " + response.version());
```

Update API yêu cầu `_source` được bật. Elasticsearch đọc document trên shard, áp dụng partial document/script rồi index lại kết quả. Việc này giảm round-trip giữa ứng dụng và server, nhưng document vẫn phải được ghi lại trong Lucene.

Một số kết quả thường gặp:

- `updated`: source đã thay đổi.
- `noop`: không có thay đổi cần ghi, nếu `detect_noop` được bật.
- `created`: document mới được tạo thông qua upsert.
- `not_found`: script/update operation không tìm thấy document theo cách được cấu hình.

### 5.6. Upsert

Khi muốn tạo document nếu chưa tồn tại và patch nếu đã có, có thể dùng `docAsUpsert(true)`:

```java
Product newProduct = new Product(
    "bk-200",
    "Touring Bike",
    899.0,
    "draft"
);

UpdateResponse<Product> response = client.update(update -> update
    .index("products")
    .id(newProduct.sku())
    .doc(newProduct)
    .docAsUpsert(true),
    Product.class
);
```

`docAsUpsert` dùng nội dung `doc` làm document khi ID chưa tồn tại. Nếu ID đã tồn tại, `doc` được merge vào source hiện tại. Không nhầm upsert với create-only: upsert cho phép update document đã có.

### 5.7. Delete

```java
import co.elastic.clients.elasticsearch.core.DeleteResponse;

DeleteResponse response = client.delete(delete -> delete
    .index("products")
    .id("bk-100")
);

System.out.println("result = " + response.result());
```

Delete document không đồng nghĩa xóa index. Xóa document không tồn tại thường trả kết quả `not_found`; xóa index không tồn tại là một lỗi khác. Không gửi Delete API trực tiếp đến data stream: cần xác định backing index chứa document nếu phải xóa một document trong data stream.

### 5.8. Refresh và khả năng nhìn thấy dữ liệu

Write API mặc định không ép refresh ngay sau từng thao tác. GET theo ID là realtime, nhưng Search chỉ nhìn thấy document sau refresh. Có ba lựa chọn phổ biến:

| Refresh option | Hành vi | Khi dùng |
| --- | --- | --- |
| `false` (mặc định) | Không yêu cầu refresh | Throughput cao; chấp nhận độ trễ search bình thường. |
| `wait_for` | Chờ refresh kế tiếp làm thay đổi nhìn thấy được qua search | Request cần xác nhận document có thể được search ngay sau write. |
| `true` | Buộc refresh shard liên quan | Chỉ dùng khi thật sự cần; có thể ảnh hưởng hiệu năng. |

Tránh đặt refresh ngay lập tức cho mọi write trong luồng ingestion. Nếu ứng dụng cần đọc lại ngay, cân nhắc GET theo ID thay vì buộc refresh toàn bộ shard.

## 6. Optimistic concurrency control

### 6.1. Vấn đề lost update

Giả sử hai request cùng đọc một sản phẩm có giá 100:

1. Request A đọc giá 100.
2. Request B đọc giá 100.
3. A đổi giá thành 120 và ghi thành công.
4. B đổi trạng thái rồi gửi lại toàn bộ document cũ với giá 100.

Nếu không có kiểm soát concurrency, B có thể ghi đè thay đổi giá của A. Đây là lost update.

Optimistic concurrency control cho phép ứng dụng ghi chỉ khi document chưa bị thay đổi kể từ lần đọc mà ứng dụng đang dựa vào. Elasticsearch không khóa document trong suốt thời gian ứng dụng xử lý; thay vào đó nó kiểm tra token phiên bản tại thời điểm write.

### 6.2. Sequence number và primary term

Mỗi thao tác thay đổi document được primary shard gán sequence number. `seq_no` tăng theo lịch sử operation của shard. `primary_term` thay đổi khi primary shard được bầu lại, giúp phân biệt lịch sử primary trước và sau failover.

Cặp `(seq_no, primary_term)` xác định lần thay đổi cuối cùng của document. GET response trả hai giá trị này. Khi gửi index/update/delete, ứng dụng có thể truyền lại cặp đó bằng `if_seq_no` và `if_primary_term`. Server chỉ thực hiện write nếu cặp hiện tại vẫn khớp.

```mermaid
sequenceDiagram
    participant A as Client A
    participant ES as Elasticsearch
    participant B as Client B
    A->>ES: GET document (seq=10, term=3)
    B->>ES: GET document (seq=10, term=3)
    A->>ES: UPDATE if_seq_no=10, if_primary_term=3
    ES-->>A: 200 updated (seq=11, term=3)
    B->>ES: UPDATE if_seq_no=10, if_primary_term=3
    ES-->>B: 409 version conflict
    B->>ES: GET latest document
    ES-->>B: seq=11, term=3
    B->>ES: Merge business change and retry with latest token
    ES-->>B: 200 updated (seq=12, term=3)
```

OCC dựa trên sequence numbers. Nếu index đã tắt sequence numbers bằng setting `index.disable_sequence_numbers`, `if_seq_no` và `if_primary_term` sẽ bị từ chối.

### 6.3. Đọc token và cập nhật có điều kiện

Ví dụ service đọc document, giữ token rồi update:

```java
GetResponse<Product> current = client.get(get -> get
    .index("products")
    .id("bk-100"),
    Product.class
);

if (!current.found()) {
    throw new IllegalStateException("Product not found");
}

UpdateResponse<Product> updated = client.update(update -> update
    .index("products")
    .id("bk-100")
    .doc(new ProductStatusPatch("published"))
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm()),
    Product.class
);
```

Nếu một client khác thay document sau GET nhưng trước UPDATE, request này thất bại với HTTP 409. Ứng dụng không ghi đè thay đổi của client kia.

### 6.4. OCC cho index và delete

OCC không chỉ dùng với Update API. Index full replacement và Delete API cũng hỗ trợ cặp token:

```java
// Chọn một trong hai thao tác cho mỗi luồng nghiệp vụ; không chạy cả hai với cùng token.
IndexResponse replaced = client.index(index -> index
    .index("products")
    .id("bk-100")
    .document(replacement)
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm())
);

DeleteResponse deleted = client.delete(delete -> delete
    .index("products")
    .id("bk-100")
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm())
);
```

Chỉ dùng một trong hai thao tác trên trong một luồng xử lý cụ thể. Ví dụ code minh họa cách gắn token; nếu đã dùng token cho một write thành công thì token cũ không còn hợp lệ cho write kế tiếp.

### 6.5. Xử lý version conflict đúng cách

Khi server trả `409`, điều đó có nghĩa document đã thay đổi hoặc điều kiện version không còn đúng. Cách xử lý phụ thuộc nghiệp vụ:

1. Đọc lại document mới nhất.
2. So sánh thay đổi mới với ý định của người dùng/request hiện tại.
3. Merge các thay đổi không xung đột nếu có thể.
4. Tính lại giá trị dẫn xuất từ trạng thái mới.
5. Gửi write mới với `seq_no`/`primary_term` vừa đọc.
6. Giới hạn số lần thử và trả conflict cho caller nếu vẫn không thể merge.

Không lặp lại request cũ với cùng token. Nó sẽ tiếp tục conflict. Cũng không tự động đọc lại rồi ghi đè nếu nghiệp vụ yêu cầu người dùng xác nhận khi dữ liệu đã thay đổi.

### 6.6. `retry_on_conflict` khác với OCC ở tầng ứng dụng

Update API có tùy chọn `retry_on_conflict`. Nó cho phép Elasticsearch thử lại phần update nội bộ nếu có xung đột giữa bước đọc document và bước ghi kết quả trong cùng update operation. Đây là cơ chế retry ở server.

`retry_on_conflict` không giải quyết lost update trong ứng dụng khi client đã đọc một snapshot cũ, tính toán nghiệp vụ ở ngoài Elasticsearch rồi gửi update sau đó. Với trường hợp này, cần `if_seq_no` và `if_primary_term`, sau đó xử lý 409 bằng cách đọc lại và hòa giải thay đổi.

### 6.7. OCC và external versioning

Hai cách này giải quyết hai bài toán khác nhau:

| Cơ chế | Token do ai cấp? | Use case |
| --- | --- | --- |
| `if_seq_no` + `if_primary_term` | Elasticsearch | Chỉ ghi nếu document chưa thay đổi kể từ lần đọc gần nhất. |
| External versioning | Hệ thống nguồn | Chấp nhận write theo version tăng dần do database/event source cấp. |

Nếu đồng bộ từ một hệ thống nguồn có version đơn điệu, external versioning có thể phù hợp. Không tự lấy timestamp ngẫu nhiên làm external version, và không trộn hai cơ chế nếu chưa xác định rõ nguồn chân lý.

## 7. Xử lý ElasticsearchException và lỗi transport

### 7.1. Hai nhóm ngoại lệ chính

Java API Client phân biệt:

- `ElasticsearchException`: request đã đến Elasticsearch nhưng server từ chối hoặc không xử lý được. Exception chứa status code và error response do server trả về.
- `TransportException`: request không hoàn tất được ở tầng transport, ví dụ không kết nối được node, timeout mạng hoặc lỗi HTTP transport. Nó là một `IOException` và có thể giữ cause/response của tầng HTTP bên dưới.

Các API đồng bộ thường khai báo `IOException` và `ElasticsearchException`. Vì `TransportException` kế thừa `IOException`, cần bắt nó trước `IOException` nếu muốn phân loại riêng.

### 7.2. Đọc error response

`ElasticsearchException` cung cấp:

- `status()`: HTTP status do Elasticsearch trả về.
- `error().type()`: loại lỗi Elasticsearch.
- `error().reason()`: mô tả nguyên nhân.
- `endpointId()`: API endpoint gây lỗi.
- `response()`: error response đầy đủ.

Ví dụ:

```java
try {
    client.update(update -> update
        .index("products")
        .id("bk-100")
        .doc(new ProductStatusPatch("published")),
        Product.class
    );
} catch (ElasticsearchException e) {
    int status = e.status();
    String type = e.error().type();
    String reason = e.error().reason();

    System.err.println("endpoint = " + e.endpointId());
    System.err.println("status = " + status);
    System.err.println("type = " + type);
    System.err.println("reason = " + reason);
    throw e;
} catch (IOException e) {
    // TransportException cũng đi vào nhánh IOException này.
    throw new IllegalStateException("I/O failure calling Elasticsearch", e);
}
```

Trong code production, bắt `TransportException` trước `IOException` để ghi nhận riêng lỗi mạng/transport:

```java
try {
    // Gọi Elasticsearch API.
} catch (ElasticsearchException e) {
    log.error(
        "Elasticsearch rejected request: endpoint={}, status={}, type={}, reason={}",
        e.endpointId(),
        e.status(),
        e.error().type(),
        e.error().reason(),
        e
    );
    throw e;
} catch (TransportException e) {
    log.error(
        "Elasticsearch transport failure: endpoint={}, cause={}",
        e.endpointId(),
        e.getCause(),
        e
    );
    throw e;
} catch (IOException e) {
    log.error("I/O error while calling Elasticsearch", e);
    throw e;
}
```

Không log API key, password, request chứa PII hoặc toàn bộ `_source` khi lỗi. Nếu cần lưu request/response để điều tra, hãy lọc secret và dữ liệu cá nhân trước.

### 7.3. Phân loại status code thường gặp

| Status | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| 400 | JSON/query/mapping sai, field type không tương thích hoặc request validation lỗi | Sửa request/data; không retry cùng payload. |
| 401 | Thiếu hoặc sai authentication | Kiểm tra API key/token, expiration và credential source. |
| 403 | Principal không có index/cluster privilege cần thiết | Cấp quyền tối thiểu đúng index và operation. |
| 404 | Index/alias không tồn tại hoặc endpoint/resource không tìm thấy | Kiểm tra target; GET document không tồn tại thường trả `found=false`. |
| 409 | Version conflict, create trùng ID hoặc trạng thái xung đột | Đọc lại/reconcile; không retry mù cùng token. |
| 429 | Quá tải hoặc bị từ chối bởi giới hạn tài nguyên | Backoff, giảm concurrency/batch size và theo dõi cluster. |
| 5xx | Lỗi server, timeout hoặc trạng thái cluster tạm thời | Ghi correlation context, kiểm tra cluster và retry có điều kiện. |

Status code chỉ là một phần của chẩn đoán. Cần đọc `error.type`, `reason`, `endpointId`, cause và log phía server khi cần.

### 7.4. Phân biệt document không tồn tại với lỗi request

Không phải mọi trường hợp “không tìm thấy” đều là exception:

- GET document có thể trả `found=false`.
- DELETE document có thể trả `result=not_found`.
- GET index/resource không tồn tại có thể trả `ElasticsearchException` với 404.
- UPDATE document không tồn tại thường báo lỗi nếu không cấu hình upsert.

Service nên chuyển từng kết quả thành hành vi nghiệp vụ rõ ràng, ví dụ trả `Optional.empty()`, `NotFoundException` của ứng dụng hoặc kết quả delete idempotent.

### 7.5. Lỗi serialization/deserialization

Nếu Java object không serialize được hoặc response không ánh xạ được vào lớp Java, lỗi có thể phát sinh ở JSON mapper trước hoặc sau khi server xử lý request. Kiểm tra field type, constructor/record, custom serializer, unknown fields và cause của exception. Đây là lỗi mapping ở phía client; không mặc định coi nó là `ElasticsearchException` từ server.

## 8. Retry, idempotency và xử lý lỗi từng phần

### 8.1. Khi nào có thể retry?

Retry phù hợp với lỗi tạm thời như một số lỗi kết nối, timeout, 429 hoặc 5xx, nhưng phải xét thao tác có an toàn khi gửi lại hay không. Dùng exponential backoff có jitter, giới hạn số lần và tổng thời gian chờ.

| Operation | Retry có điều kiện | Điều cần chú ý |
| --- | --- | --- |
| GET | Thường an toàn | Có thể đọc trạng thái mới hơn ở lần retry. |
| Create với ID ổn định | Có thể dùng để chống trùng | Nếu response lần đầu bị mất nhưng server đã tạo document, lần retry có thể nhận 409; cần GET để xác minh. |
| Index full replacement với ID ổn định | Có thể lặp nếu payload giống hệt và không phụ thuộc state cũ | Có thể ghi đè thay đổi mới hơn; dùng OCC nếu dựa trên snapshot đã đọc. |
| Update partial đặt giá trị cố định | Có thể idempotent tùy payload | Script tăng counter hoặc append array không tự động idempotent. |
| Delete với ID cố định | Thường idempotent ở cấp nghiệp vụ | Cần cân nhắc OCC nếu không muốn xóa document đã thay đổi sau lần đọc. |
| Update có OCC | Không retry cùng token | Đọc lại và tính lại thay đổi với token mới. |

### 8.2. Không retry mù sau timeout

Timeout có thể xảy ra sau khi server đã ghi thành công nhưng trước khi client nhận response. Vì vậy ứng dụng không thể suy ra “server chưa thực hiện” chỉ từ việc client không nhận được kết quả.

Để xử lý:

- Dùng ID ổn định cho event/document khi có thể.
- Với create-only, xử lý 409 sau retry bằng cách đọc document và xác minh nội dung/operation ID.
- Với update có tác động cộng dồn, dùng event ID/idempotency key hoặc thiết kế script có điều kiện để tránh áp dụng hai lần.
- Với update dựa trên dữ liệu đã đọc, dùng OCC.
- Ghi operation ID/correlation ID để điều tra request đã được thực hiện hay chưa.

### 8.3. Retry của transport

Java API Client có cấu hình `RetryConfig` ở tầng transport. Cần cấu hình rõ exception/status nào được retry và backoff bao nhiêu lần. Không bật retry cho mọi lỗi và mọi request; retry mặc định của transport trong cấu hình `TransportOptions` hiện được tắt nếu không chỉ định.

Nếu transport retry một request, hãy chắc rằng request có thể lặp an toàn. Với create ID ngẫu nhiên, scripted increment hoặc thao tác có side effect, retry có thể tạo duplicate hoặc áp dụng thay đổi nhiều lần.

### 8.4. Bulk API có thể trả lỗi từng item

Bulk request có thể trả HTTP thành công nhưng một số item thất bại. Sau khi gọi Bulk API, kiểm tra `errors()` và từng item trong response; không chỉ kiểm tra việc method không ném exception.

Những lỗi như mapping error, version conflict hoặc thiếu privilege có thể chỉ xuất hiện ở một số item. Retry chỉ các item thất bại có thể retry an toàn; giữ lại ID, action và nguyên nhân lỗi để không gửi lại toàn bộ batch một cách mù quáng.

## 9. Quyền truy cập và các lưu ý vận hành

### 9.1. Index privileges

Với security bật, thao tác CRUD cần privilege phù hợp trên index hoặc alias:

| Operation | Privilege thường cần |
| --- | --- |
| Index/Create | `index` hoặc `write` |
| Get | `read` |
| Update | `index` hoặc `write` |
| Delete | `delete` hoặc privilege write phù hợp theo API |

Không cấp `superuser` cho service account của ứng dụng. Tạo API key theo workload, giới hạn index patterns và operation thực sự cần.

### 9.2. Custom routing

Nếu document được ghi với `routing("tenant-42")`, phải truyền routing tương ứng khi get/update/delete. Routing là một phần của cách xác định shard chứa document. Dùng sai routing có thể khiến ứng dụng báo không tìm thấy document dù document tồn tại trên shard khác.

### 9.3. Data streams

Data stream được thiết kế cho append-oriented indexing. Index document vào data stream phải tuân thủ quy tắc create-only và timestamp/mapping của stream. Không thể dùng Delete API trực tiếp trên tên data stream để xóa một document; cần tìm backing index chứa document và tuân thủ lifecycle/retention của data stream.

### 9.4. Refresh và search visibility

GET theo ID và Search có semantics khác nhau. GET realtime mặc định; Search chỉ thấy write sau refresh. Nếu test CRUD bằng cách index rồi search ngay, kết quả rỗng có thể do refresh chứ không phải index thất bại. Trong integration test, dùng `refresh=wait_for` khi cần xác nhận search visibility, hoặc GET theo ID để kiểm tra write trực tiếp.

## 10. Lab: CRUD và optimistic concurrency với Java API Client

Lab dùng index riêng `products-java-lab-006`. Chạy trên cluster thử nghiệm, không dùng index production.

### Bước 1 — Tạo index và mapping

Trong Kibana Dev Tools:

```http
PUT /products-java-lab-006
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

### Bước 2 — Khai báo model Java

```java
public record Product(
    String sku,
    String name,
    double price,
    String status
) {}

public record ProductStatusPatch(String status) {}
```

### Bước 3 — Kết nối và tạo document

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import co.elastic.clients.elasticsearch.core.DeleteResponse;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.transport.TransportException;

import java.io.IOException;

public class ProductCrudLab {
    private static final String INDEX = "products-java-lab-006";

    public static void main(String[] args) throws IOException {
        String endpoint = requiredEnv("ES_URL");
        String apiKey = requiredEnv("ES_API_KEY");

        try (ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
                .host(endpoint)
                .apiKey(apiKey))) {

            Product product = new Product(
                "lab-100",
                "City Bike",
                123.0,
                "draft"
            );

            IndexResponse created = client.index(index -> index
                .index(INDEX)
                .id(product.sku())
                .opType(OpType.Create)
                .document(product)
            );

            System.out.println("created = " + created.result());
            System.out.println("seq_no = " + created.seqNo());
            System.out.println("primary_term = " + created.primaryTerm());
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

Đặt `ES_URL` và `ES_API_KEY` trong môi trường chạy. Chạy lần đầu sẽ tạo document; chạy lại cùng ID sẽ nhận conflict vì thao tác là create-only.

### Bước 4 — Đọc document và lấy concurrency token

Thêm vào trong khối `try` sau khi tạo document:

```java
GetResponse<Product> current = client.get(get -> get
    .index(INDEX)
    .id("lab-100"),
    Product.class
);

if (!current.found()) {
    throw new IllegalStateException("Lab product was not found");
}

System.out.println("product = " + current.source());
System.out.println("read seq_no = " + current.seqNo());
System.out.println("read primary_term = " + current.primaryTerm());
```

### Bước 5 — Update có điều kiện

Dùng chính token lấy ở bước trước:

```java
UpdateResponse<Product> updated = client.update(update -> update
    .index(INDEX)
    .id("lab-100")
    .doc(new ProductStatusPatch("published"))
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm()),
    Product.class
);

System.out.println("update result = " + updated.result());
System.out.println("new seq_no = " + updated.seqNo());
```

### Bước 6 — Tái hiện conflict

Đọc hai snapshot trước khi write:

```java
GetResponse<Product> snapshotA = client.get(
    get -> get.index(INDEX).id("lab-100"),
    Product.class
);

GetResponse<Product> snapshotB = client.get(
    get -> get.index(INDEX).id("lab-100"),
    Product.class
);

client.update(update -> update
    .index(INDEX)
    .id("lab-100")
    .doc(new ProductStatusPatch("archived"))
    .ifSeqNo(snapshotA.seqNo())
    .ifPrimaryTerm(snapshotA.primaryTerm()),
    Product.class
);

try {
    client.update(update -> update
        .index(INDEX)
        .id("lab-100")
        .doc(new ProductStatusPatch("published"))
        .ifSeqNo(snapshotB.seqNo())
        .ifPrimaryTerm(snapshotB.primaryTerm()),
        Product.class
    );
} catch (ElasticsearchException e) {
    if (e.status() == 409) {
        System.out.println("Expected conflict: document changed after snapshotB");
    } else {
        throw e;
    }
}
```

Lần update thứ hai dùng token cũ nên phải bị từ chối. Đọc document mới nhất, quyết định trạng thái nào cần giữ và tạo update mới với token mới.

### Bước 7 — Delete có điều kiện

```java
GetResponse<Product> beforeDelete = client.get(
    get -> get.index(INDEX).id("lab-100"),
    Product.class
);

DeleteResponse deleted = client.delete(delete -> delete
    .index(INDEX)
    .id("lab-100")
    .ifSeqNo(beforeDelete.seqNo())
    .ifPrimaryTerm(beforeDelete.primaryTerm())
);

System.out.println("delete result = " + deleted.result());
```

### Bước 8 — Tiêu chí pass

- Client kết nối được bằng API key qua HTTPS.
- Document được tạo bằng ID ổn định và create-only.
- GET trả `found=true`, đúng source và có seq_no/primary_term.
- Partial update chỉ thay field mong muốn.
- Update với token cũ bị từ chối bằng HTTP 409.
- Ứng dụng nhận diện conflict và không retry mù.
- Delete có điều kiện thành công khi dùng token mới nhất.
- Chạy lại lab giải thích được conflict create-only do ID đã tồn tại.

## 11. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `ElasticsearchException` 400 | Mapping/type hoặc request body không hợp lệ | Đọc `error().type()` và `reason()`; sửa model/mapping/request. |
| 401 | API key/password sai hoặc hết hạn | Kiểm tra secret source, key expiration và endpoint. |
| 403 | Thiếu index privilege | Cấp quyền tối thiểu cho đúng index và operation. |
| 404 khi GET | Index không tồn tại hoặc resource không tồn tại | Phân biệt index missing với `found=false` của document. |
| 409 khi create | ID đã tồn tại | Đọc document hiện tại; xác định create trùng hay request trước đã thành công. |
| 409 khi update/delete có OCC | Document đã đổi sau lần đọc | GET lại, merge và gửi token mới. |
| `TransportException` | DNS, TLS, socket timeout, node unavailable hoặc lỗi transport | Kiểm tra cause, endpoint, certificate, network và cluster availability. |
| `IOException` | Lỗi I/O trong transport/mapper | Ghi cause và phân loại theo tầng phát sinh. |
| Document không xuất hiện trong Search ngay sau write | Chưa refresh | Dùng GET theo ID hoặc `refresh=wait_for`. |
| GET không tìm thấy document có custom routing | Thiếu hoặc sai routing | Truyền đúng routing value khi đọc/ghi/xóa. |
| Update không chạy | `_source` bị tắt hoặc request không đúng mapping | Bật source cho index phù hợp và kiểm tra update payload. |
| Bulk response có `errors=true` | Một hoặc nhiều item thất bại dù request tổng thể được xử lý | Duyệt từng item, lưu ID và error; retry có chọn lọc. |
| Duplicate sau retry | Request đầu có thể đã thành công nhưng response bị mất; ID ngẫu nhiên hoặc operation không idempotent | Dùng ID ổn định/idempotency key và xác minh trạng thái trước khi lặp. |

## 12. Checklist trước khi đưa CRUD service vào production

### Client và kết nối

1. Client version có tương thích major version với cluster không?
2. Java runtime có đáp ứng yêu cầu của client không?
3. HTTPS/TLS và certificate validation đã được bật đúng chưa?
4. Secret có được lấy từ secret manager/environment và không bị log không?
5. Client có được tạo một lần và đóng theo application lifecycle không?

### CRUD và data model

1. Mapping đã được định nghĩa trước khi ghi dữ liệu production chưa?
2. ID có ổn định và phù hợp idempotency không?
3. Create-only và full replace có được phân biệt rõ không?
4. Partial update có gửi đúng các field cần đổi không?
5. Upsert có document đầy đủ khi ID chưa tồn tại không?
6. Routing có được truyền nhất quán không?

### Concurrency và retry

1. Luồng read-modify-write có dùng `seq_no`/`primary_term` không?
2. Conflict 409 có được phân biệt với lỗi mạng không?
3. Khi conflict, ứng dụng có đọc lại và merge theo nghiệp vụ không?
4. Có giới hạn số lần retry và backoff không?
5. Script tăng số đếm hoặc append dữ liệu có idempotency key không?
6. Transport retry chỉ bật cho operation an toàn không?

### Exception và observability

1. Log có endpoint, status, error type và correlation ID không?
2. Có phân loại `ElasticsearchException` và `TransportException` không?
3. Bulk response có kiểm tra từng item không?
4. Log có loại bỏ credential, PII và raw document source không?
5. Có metric cho 409, 429, 5xx, timeout và retry rate không?

## 13. Bài tập củng cố

1. Viết repository có `create`, `findById`, `replace`, `patchStatus` và `delete`.
2. Thay ID ngẫu nhiên bằng ID nghiệp vụ ổn định; giải thích ảnh hưởng đến retry.
3. Tạo hai client cùng đọc một document, cập nhật cạnh tranh và quan sát 409.
4. Viết hàm retry OCC có giới hạn, đọc lại và merge thay đổi.
5. So sánh `index` với `update(doc)` khi chỉ thay một field.
6. Viết upsert và kiểm tra source khi document đã tồn tại/chưa tồn tại.
7. Mô phỏng 401, 403, 404 và 409; ánh xạ sang exception nghiệp vụ của ứng dụng.
8. Mô phỏng endpoint không truy cập được và xử lý `TransportException`.
9. Viết Bulk request có một item lỗi; chỉ retry item có thể retry an toàn.
10. Thêm routing cho document theo tenant và chứng minh GET thiếu routing không tìm thấy document.
11. Tạo integration test kiểm tra refresh visibility bằng `wait_for`.
12. Thiết kế log/metric để phân biệt server rejection, version conflict và network timeout.

**Tiêu chí hoàn thành:** người học triển khai được CRUD typed bằng Java API Client, sử dụng đúng seq_no/primary_term để ngăn lost update, giải thích và xử lý được HTTP 409, phân biệt server exception với transport exception và chỉ retry những thao tác có chiến lược idempotency rõ ràng.

## 14. Tài liệu tham khảo chính thức

- [Elastic — Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [Elastic — Getting started with the Elasticsearch Java client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started)
- [Elastic — Installation](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/installation)
- [Elastic — Connecting](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/connecting)
- [Elastic — Exception conventions](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/exception-conventions)
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic — Update a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Elastic — Delete a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic — Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Elastic — Java API Client 9.5.0 IndexRequest.Builder](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/core/IndexRequest.Builder.html)
- [Elastic — Java API Client 9.5.0 UpdateRequest.Builder](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/core/UpdateRequest.Builder.html)

Ví dụ dependency và API trong bài dùng tài liệu Java API Client 9.5.0 hiện hành. Hãy điều chỉnh client dependency theo major version cluster đang vận hành. Trước khi release, chạy integration test với đúng Elasticsearch version, security settings, mapping và routing của môi trường đích.
