# Thiết kế tên chỉ mục, tiền tố khóa và phạm vi dữ liệu

Khi dùng Redis làm vector store cho Spring AI, mỗi `Document` được lưu thành một Redis JSON document và được Redis Search lập chỉ mục để tìm kiếm vector. Một ứng dụng có thể có nhiều tập dữ liệu: tài liệu phát triển và production, dữ liệu của các tenant, các collection theo nghiệp vụ hoặc nhiều phiên bản embedding. Nếu dùng tên index và key prefix tùy tiện, một index có thể quét nhầm key của ứng dụng khác, dữ liệu của tenant này có thể xuất hiện trong phạm vi tenant khác, hoặc hai vector store có schema khác nhau cùng lập chỉ mục một keyspace.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, cần phân biệt tên Redis Search index, tiền tố key và điều kiện giới hạn dữ liệu. Đây là ba khái niệm liên quan nhưng có vai trò khác nhau. Thiết kế chúng có quy ước giúp tổ chức keyspace, tách môi trường, giới hạn tenant, quản lý vòng đời index và chuyển đổi embedding profile an toàn.

## 1. RedisVectorStore lưu dữ liệu như thế nào?

`RedisVectorStore` của Spring AI sử dụng RedisJSON để lưu nội dung document, metadata và vector embedding. Redis Search tạo index trên các JSON document có key khớp với tiền tố được cấu hình, sau đó thực hiện KNN search, range search hoặc full-text search tùy cấu hình.

Luồng lưu trữ có thể hình dung như sau:

```mermaid
flowchart TD
    A[Document: id, text, metadata] --> B[EmbeddingModel]
    B --> C[Vector embedding]
    A --> D[Redis JSON document]
    C --> D
    D --> E[Redis key có prefix]
    E --> F[Redis Search index]
    F --> G[KNN / range / text search]
```

Một key ví dụ có thể có dạng `kb:prod:acme:docs:chunk-0007`. Redis Search index được tạo với một tên riêng và cấu hình `PREFIX` để chọn những key cần lập chỉ mục. Spring AI quản lý việc ghi document và truy vấn thông qua `RedisVectorStore`; ứng dụng không cần tự tạo JSON hoặc tự gọi lệnh `FT.CREATE` trong luồng thông thường nếu đã bật schema initialization.

Redis cần có Redis Search và RedisJSON. Redis 8 trở lên tích hợp sẵn các module này; với các phiên bản Redis cũ hơn, cần dùng Redis Stack hoặc bản phân phối có đủ module tương ứng. Hãy kiểm tra khả năng hỗ trợ của dịch vụ Redis đang triển khai trước khi cấu hình Spring AI.

## 2. Phân biệt index name và key prefix

Hai thuộc tính quan trọng nhất của `RedisVectorStore` là:

| Thuộc tính | Ý nghĩa | Giá trị mặc định trong Spring AI 2.1.0 |
|---|---|---|
| `index-name` | Tên Redis Search index chứa schema và chỉ mục vector | `spring-ai-index` |
| `prefix` | Tiền tố của Redis key được index theo keyspace | `embedding:` |

**Index name** là tên đối tượng tìm kiếm được Redis Search quản lý. Nó được dùng trong các lệnh như `FT.INFO`, `FT.SEARCH` và `FT.DROPINDEX`.

**Key prefix** xác định nhóm Redis key mà index theo dõi. Redis Search dùng tùy chọn `PREFIX` khi tạo index để chỉ lập chỉ mục các key bắt đầu bằng tiền tố đó. Ví dụ prefix `kb:prod:acme:docs:` khớp với key `kb:prod:acme:docs:chunk-0007`.

Đổi index name không tự tạo vùng dữ liệu riêng nếu hai index vẫn dùng cùng một prefix. Redis Search có thể tạo nhiều index trên cùng một keyspace, mỗi index có schema và cấu hình riêng. Ngược lại, đổi prefix sẽ thay đổi nhóm key mà index nhìn thấy. Vì vậy, khi tách collection hoặc tenant, cần thiết kế cả tên index lẫn prefix.

Không nên dùng một chuỗi cho cả hai thuộc tính chỉ vì chúng có liên quan. Tên index nên mô tả mục đích và phiên bản schema; prefix nên mô tả namespace của key.

## 3. Quy ước đặt tên index

Tên index nên ngắn, ổn định và thể hiện được phạm vi dữ liệu. Một mẫu dễ quản lý là:

```text
<domain>-<environment>-<scope>-<schema-version>-idx
```

Ví dụ:

| Index name | Phạm vi |
|---|---|
| `knowledge-dev-shared-v1-idx` | Tài liệu dùng chung trong môi trường phát triển |
| `knowledge-prod-shared-v1-idx` | Tài liệu dùng chung trong production |
| `knowledge-prod-acme-v1-idx` | Dữ liệu riêng của tenant `acme` |
| `knowledge-prod-acme-v2-idx` | Index mới trong quá trình nâng cấp schema hoặc embedding profile |

Một số quy tắc nên áp dụng:

- Dùng chữ thường, số và dấu gạch nối để dễ thao tác trong CLI, log và cấu hình.
- Ghi rõ môi trường như `dev`, `test`, `staging`, `prod` khi các môi trường dùng chung Redis deployment.
- Đưa tenant hoặc collection vào tên index khi mỗi phạm vi có index riêng.
- Thêm version khi thay đổi schema, dimensions, metric hoặc embedding profile theo cách không tương thích.
- Không dùng tên chứa dữ liệu nhạy cảm như email, tên người dùng hoặc thông tin cá nhân.
- Không thay đổi tên index đang được ứng dụng sử dụng nếu chưa có kế hoạch chuyển đổi và kiểm tra dữ liệu.

Index name phải duy nhất trong phạm vi Redis database nơi Redis Search quản lý index. Nếu tên đã tồn tại, thao tác tạo index sẽ báo lỗi. Trước khi bật `initialize-schema`, hãy chắc chắn ứng dụng đang kết nối đúng Redis database và tên index chưa bị một thành phần khác dùng với schema khác.

## 4. Quy ước đặt key prefix

Prefix nên mô tả namespace của dữ liệu và kết thúc bằng dấu phân cách, thường là dấu hai chấm `:`. Ví dụ:

```text
kb:dev:shared:docs:
kb:prod:shared:docs:
kb:prod:tenant:acme:docs:
kb:prod:tenant:globex:docs:
```

Dấu phân cách giúp tránh trùng tiền tố ngoài ý muốn. Nếu dùng `tenant:acme` mà không có dấu `:` cuối, prefix có thể khớp cả key `tenant:acme2:...`. Dùng `tenant:acme:` giúp ranh giới namespace rõ ràng.

Khi đặt prefix, cần cân nhắc:

1. **Môi trường:** tách `dev` và `prod` để index không quét nhầm key của môi trường khác.
2. **Nghiệp vụ:** dùng namespace riêng cho knowledge base, sản phẩm, FAQ hoặc dữ liệu hội thoại.
3. **Tenant:** thêm tenant ID nếu mỗi tenant có keyspace riêng.
4. **Phiên bản:** thêm version nếu cần giữ hai index song song trong thời gian migration.
5. **Độ ổn định:** tránh đưa thời điểm hoặc giá trị ngẫu nhiên vào prefix vì sẽ làm việc quản lý index và cleanup khó hơn.

Ví dụ một key đầy đủ có thể là:

```text
kb:prod:tenant:acme:v1:docs:<document-id>
```

Spring AI dùng prefix làm tiền tố cho Redis key của document. ID document được nối theo cơ chế của implementation; hãy kiểm tra key thực tế ở môi trường phát triển bằng `SCAN MATCH` thay vì tự giả định định dạng key cuối cùng trong mọi phiên bản.

## 5. Cấu hình index name và prefix trong Spring Boot

Spring AI cung cấp các property dưới namespace `spring.ai.vectorstore.redis.*`. Ví dụ cấu hình một index dùng chung trong môi trường phát triển:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD:}
      client-type: jedis
  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: knowledge-dev-shared-v1-idx
        prefix: kb:dev:shared:v1:docs:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
        hnsw-m: 16
        hnsw-ef-construction: 200
        hnsw-ef-runtime: 10
```

Trong ví dụ:

- `index-name` đặt tên cho Redis Search index.
- `prefix` giới hạn keyspace mà index lập chỉ mục.
- `dimensions` phải khớp với đầu ra của `EmbeddingModel`.
- `distance-metric` và `vector-algorithm` xác định cách tìm kiếm vector.
- `initialize-schema: true` yêu cầu Spring AI tạo schema/index khi khởi động.

`initialize-schema` mặc định là `false`. Nếu index chưa tồn tại mà ứng dụng tìm kiếm ngay, Redis Search có thể trả lỗi `SEARCH_INDEX_NOT_FOUND`. Bật khởi tạo trong môi trường phát triển giúp tạo index nhanh; trong production nên quản lý việc tạo và thay đổi index theo quy trình triển khai có kiểm soát.

Các module Redis của Spring AI hiện dùng Jedis. Khi ứng dụng có cả Jedis và Lettuce trên classpath, cần kiểm tra `spring.data.redis.client-type` và cấu hình connection factory theo đúng yêu cầu của phiên bản starter đang dùng. Không sao chép property từ một phiên bản Spring AI khác mà chưa kiểm tra tài liệu tương ứng.

## 6. Cấu hình thủ công bằng RedisVectorStore.Builder

Nếu cần kiểm soát trực tiếp tên index, prefix hoặc thuật toán, có thể tạo bean bằng builder:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.Algorithm;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.DistanceMetric;
import redis.clients.jedis.RedisClient;

@Bean
VectorStore knowledgeVectorStore(
        RedisClient jedisClient,
        EmbeddingModel embeddingModel) {

    return RedisVectorStore.builder(jedisClient, embeddingModel)
        .indexName("knowledge-prod-shared-v1-idx")
        .prefix("kb:prod:shared:v1:docs:")
        .vectorAlgorithm(Algorithm.HNSW)
        .distanceMetric(DistanceMetric.COSINE)
        .initializeSchema(false)
        .build();
}
```

Trong production, ví dụ tắt `initializeSchema` vì index được provision trước bằng bước triển khai hạ tầng. Bean này chỉ nên được dùng cho đúng Redis deployment/database và namespace đã chọn. Không tạo nhiều bean có cùng prefix nhưng khác dimensions hoặc schema nếu chưa có chủ đích, vì các index có thể cùng nhìn thấy một tập key và một số vector sẽ không phù hợp với schema của index còn lại.

## 7. Chọn phạm vi dữ liệu: dùng chung hay tách riêng?

Có ba chiến lược thường gặp. Lựa chọn phụ thuộc số tenant, quy mô dữ liệu, yêu cầu cách ly và chi phí vận hành.

| Chiến lược | Index và prefix | Cách giới hạn dữ liệu | Khi phù hợp |
|---|---|---|---|
| Một index dùng chung | Một index và một prefix cho nhiều tenant | Metadata filter theo tenant và quyền | Nhiều tenant, schema giống nhau, cần quản lý đơn giản |
| Index/prefix riêng cho từng tenant hoặc collection | Mỗi phạm vi có index name và prefix riêng | Keyspace được tách ngay từ lúc lập chỉ mục | Số tenant vừa phải, cần cấu hình hoặc vòng đời độc lập |
| Redis deployment/cluster riêng | Redis endpoint và namespace riêng | Ranh giới hạ tầng, credential và ACL | Yêu cầu cách ly cao, tải hoặc chính sách vận hành khác biệt |

### Một index dùng chung với tenant metadata

Với mô hình shared index, tất cả document nằm trong cùng keyspace nhưng phải có metadata `tenantId`. Khi truy vấn, ứng dụng luôn kết hợp điều kiện tenant với điều kiện nghiệp vụ khác.

```java
@Bean
List<RedisVectorStore.MetadataField> redisMetadataFields() {
    return List.of(
        RedisVectorStore.MetadataField.tag("tenantId"),
        RedisVectorStore.MetadataField.tag("status"),
        RedisVectorStore.MetadataField.numeric("publishedYear")
    );
}
```

Khi tìm kiếm:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .filterExpression(
        "tenantId == 'acme' && status == 'PUBLISHED'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Redis yêu cầu khai báo trước các metadata field dùng trong filter cùng kiểu `TAG`, `NUMERIC` hoặc `TEXT`. Field chưa khai báo có thể khiến truy vấn bị từ chối. `TAG` phù hợp với giá trị phân loại và so khớp chính xác như tenant, status hoặc loại tài liệu; `NUMERIC` dùng cho số và range; `TEXT` dùng cho full-text search.

Giá trị `tenantId` trong ví dụ phải lấy từ principal đã xác thực ở server. Không nhận tenant ID từ query parameter rồi dùng trực tiếp làm điều kiện bảo mật. Filter metadata giúp giới hạn truy xuất, nhưng không thay thế authentication, authorization hoặc ACL của Redis.

### Index và prefix riêng cho từng tenant

Nếu mỗi tenant có schema, dimensions, vòng đời hoặc chính sách dữ liệu riêng, có thể cấp riêng:

```text
Tenant acme:
  index-name = knowledge-prod-acme-v1-idx
  prefix     = kb:prod:tenant:acme:v1:docs:

Tenant globex:
  index-name = knowledge-prod-globex-v1-idx
  prefix     = kb:prod:tenant:globex:v1:docs:
```

Index `knowledge-prod-acme-v1-idx` chỉ theo dõi key có prefix của `acme`; index của `globex` theo dõi keyspace khác. Điều này giảm nguy cơ truy vấn chéo do thiếu filter, đồng thời cho phép thay index của một tenant độc lập. Đổi lại, số index và chi phí quản lý tăng theo số tenant; Redis Search cần bộ nhớ và tài nguyên để duy trì schema/index tương ứng.

Không nên tạo một index cho mỗi người dùng nếu số lượng rất lớn mà không đánh giá chi phí. Với nhiều tenant nhỏ có cùng schema, shared index cùng filter có thể dễ vận hành hơn.

### Tách Redis deployment hoặc cluster

Với dữ liệu yêu cầu cách ly mạnh, có thể tách Redis deployment/cluster và credential theo nhóm tenant hoặc theo khách hàng. Redis logical database và key prefix giúp tổ chức namespace, nhưng không nên xem riêng prefix là ranh giới bảo mật. ACL, network policy, credential và quyền truy cập Redis cần được thiết kế độc lập.

## 8. Metadata field và schema của index

Redis Search không tự động biến mọi metadata thành field có thể lọc theo mọi kiểu. `RedisVectorStore.MetadataField` cho phép khai báo field và kiểu tương ứng khi tạo index:

| Kiểu metadata | Mục đích | Ví dụ |
|---|---|---|
| `TAG` | Giá trị phân loại, so khớp chính xác hoặc tập hợp | `tenantId`, `status`, `department` |
| `NUMERIC` | So sánh số và khoảng | `publishedYear`, `priority`, `page` |
| `TEXT` | Tìm kiếm toàn văn trên trường text | `description`, `title` nếu cần text search |

Ví dụ:

```java
List<RedisVectorStore.MetadataField> fields = List.of(
    RedisVectorStore.MetadataField.tag("tenantId"),
    RedisVectorStore.MetadataField.tag("documentType"),
    RedisVectorStore.MetadataField.numeric("publishedYear"),
    RedisVectorStore.MetadataField.text("summary")
);
```

Chỉ khai báo các field thật sự cần filter hoặc text search. Thêm field vào schema index hiện có có thể yêu cầu tạo lại index; cập nhật bean metadata field mà không cập nhật index không đảm bảo field mới được tìm kiếm. Spring AI cũng cảnh báo metadata không được khai báo có thể bị thiếu khi đọc kết quả; hãy khai báo các field cần trả về, không chỉ những field dùng trong filter.

## 9. Prefix rộng và nguy cơ index nhầm dữ liệu

Redis Search dùng prefix theo quy tắc bắt đầu bằng chuỗi. Nếu prefix quá rộng, index có thể quét các JSON key không thuộc vector store. Ví dụ prefix `app:` có thể khớp cả:

```text
app:kb:chunk:001
app:session:123
app:cache:answer:456
```

Nếu schema index yêu cầu các field vector mà session/cache không có, những key đó có thể không được lập chỉ mục đúng hoặc phát sinh lỗi indexing. Nên chọn prefix chuyên biệt, ví dụ `app:kb:prod:docs:` thay vì chỉ `app:`.

Tránh dùng prefix chồng lấn giữa các vector store có schema khác nhau. Ví dụ `kb:prod:` và `kb:prod:tenant:acme:` có quan hệ tiền tố; index dùng prefix rộng có thể nhìn thấy key của index hẹp. Nếu cần index lồng nhau, phải xác định rõ mục tiêu và kiểm tra từng schema, thay vì vô tình chia sẻ keyspace.

## 10. Redis Cluster và vị trí key

Với Redis Cluster, cần xem xét cách Redis Search phân phối index và document giữa các shard. Tài liệu lệnh `FT.CREATE` nêu rằng trong triển khai cluster không có coordinator, các document thuộc index cần nằm cùng shard với index; hash tag trong Redis key có thể được dùng để điều khiển slot. Ví dụ native Redis:

```text
doc:1{kb-acme}
doc:2{kb-acme}
doc:3{kb-acme}
```

Các key có cùng hash tag `{kb-acme}` sẽ được đặt cùng hash slot. Nếu triển khai Redis Cluster, hãy xác nhận phiên bản Redis Search, Redis Cloud/Software và cơ chế coordinator hỗ trợ cách phân phối mong muốn. Không thêm hash tag vào prefix của Spring AI một cách máy móc nếu chưa kiểm tra key thực tế và yêu cầu phân phối; gom toàn bộ dữ liệu của tenant vào một slot có thể tạo điểm nóng khi tenant lớn.

## 11. Quản lý vòng đời index và key prefix

Index và document key là hai đối tượng khác nhau. Xóa index không nhất thiết xóa document key.

- `FT.INFO <index-name>` xem cấu hình prefix, schema và thống kê index.
- `FT.SEARCH <index-name> * LIMIT 0 5` kiểm tra một số document đang được index.
- `SCAN 0 MATCH <prefix>* COUNT 100` kiểm tra key thuộc namespace; dùng `SCAN` theo từng batch thay vì `KEYS` trên production.
- `FT.DROPINDEX <index-name>` xóa index nhưng mặc định giữ document keys.
- `FT.DROPINDEX <index-name> DD` xóa index cùng các document keys mà index quản lý.

Hãy đặc biệt cẩn thận với `DD`. Nếu prefix đang được dùng chung hoặc keyspace chứa dữ liệu cần giữ, xóa index kèm document có thể xóa dữ liệu ngoài dự kiến. Trước khi cleanup, xác nhận chính xác index, prefix và phạm vi key; backup hoặc thử trên môi trường staging.

Khi đổi embedding dimensions hoặc metadata schema, nên tạo index và prefix phiên bản mới, nạp lại dữ liệu, kiểm thử rồi chuyển ứng dụng sang index mới. Sau khi xác nhận không còn reader/writer dùng index cũ, mới lên lịch xóa index và key cũ.

## 12. Quy trình kiểm tra cấu hình

Trước khi đưa một Redis vector store vào sử dụng, hãy kiểm tra theo trình tự:

1. Xác nhận Redis có Redis Search và RedisJSON, đồng thời client Spring AI dùng đúng cấu hình kết nối.
2. Xác nhận `index-name` chưa được dùng bởi schema khác trong cùng Redis database.
3. Xác nhận `prefix` chỉ khớp các key thuộc collection mong muốn và có dấu phân cách rõ ràng.
4. Xác nhận dimensions khớp embedding model và metric/algorithm khớp mục tiêu truy vấn.
5. Khai báo `MetadataField` cho các field cần filter hoặc text search.
6. Bật `initialize-schema` trong môi trường thử nghiệm hoặc provision index bằng quy trình triển khai đã kiểm soát.
7. Ghi một số `Document` mẫu, kiểm tra key bằng `SCAN MATCH` và index bằng `FT.INFO`.
8. Tìm kiếm với query và metadata filter; xác nhận kết quả chỉ thuộc đúng phạm vi.
9. Kiểm tra log và `FT.INFO` để phát hiện lỗi indexing, đặc biệt khi vector có dimensions không khớp.
10. Thử quy trình xóa index trên môi trường thử nghiệm để hiểu rõ việc giữ hoặc xóa document keys.

Một vector có số chiều không khớp index có thể được ghi thành JSON document nhưng không được index để tìm kiếm. Vì vậy, chỉ thấy key tồn tại chưa chứng minh document đã sẵn sàng cho similarity search; hãy kiểm tra `FT.INFO`, số lượng document được index và kết quả truy vấn thực tế.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng index name như thể đó là key prefix | Index có thể vẫn quét nhầm keyspace cũ | Cấu hình riêng `index-name` và `prefix` |
| Prefix quá rộng | Redis Search thấy key không thuộc vector store | Dùng prefix chuyên biệt, có delimiter |
| Hai index schema khác nhau dùng chung prefix | Cùng key có thể bị nhiều index xử lý với schema/dimensions khác nhau | Tách prefix hoặc chủ động thiết kế index dùng chung |
| Dùng shared index nhưng quên tenant filter | Có nguy cơ trả dữ liệu chéo tenant | Lấy tenant từ principal và áp dụng filter bắt buộc ở server |
| Filter field chưa khai báo `MetadataField` | RedisVectorStore từ chối filter identifier | Khai báo field và đúng kiểu TAG/NUMERIC/TEXT trước khi tạo index |
| Thêm metadata field nhưng giữ index cũ | Field mới không được index hoặc trả về | Recreate/migrate index theo hướng dẫn phiên bản |
| Bật schema initialization tùy tiện trong production | Startup có thể va chạm index hiện hữu hoặc schema sai | Provision index có kiểm soát và kiểm tra `initialize-schema` |
| Dùng `FT.DROPINDEX ... DD` khi prefix dùng chung | Có thể xóa document keys cần giữ | Xác minh namespace và dùng drop index không kèm DD nếu chỉ muốn xóa index |

## 14. Kết luận

Trong Spring AI Redis VectorStore, `index-name` định danh Redis Search index, còn `prefix` xác định namespace của Redis key mà index theo dõi. Hai thuộc tính phải được thiết kế cùng nhau để tách môi trường, collection và tenant. Với shared index, dùng metadata field có kiểu rõ ràng và filter tenant bắt buộc ở phía server; với yêu cầu cách ly cao hơn, cân nhắc index/prefix riêng hoặc Redis deployment riêng. Hãy kiểm tra prefix thực tế, schema metadata, dimensions và trạng thái index trước khi nạp dữ liệu. Quản lý vòng đời index tách biệt với document keys giúp migration và cleanup an toàn hơn.

## Tài liệu tham khảo chính thức

- [Spring AI Redis VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI RedisVectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/redis/RedisVectorStore.html)
- [Redis FT.CREATE — Index name, PREFIX and SCHEMA](https://redis.io/docs/latest/commands/ft.create/)
- [Redis Index Management Best Practices](https://redis.io/docs/latest/develop/interact/search-and-query/best-practices/index-mgmt-best-practices/)
- [Redis FT.DROPINDEX](https://redis.io/docs/latest/commands/ft.dropindex/)
