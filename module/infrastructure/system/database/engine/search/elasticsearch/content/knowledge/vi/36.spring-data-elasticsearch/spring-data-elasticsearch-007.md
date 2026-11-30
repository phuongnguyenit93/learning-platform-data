# Quản lý index, mapping và quyền sở hữu schema trong ứng dụng

Spring Data Elasticsearch ánh xạ entity Java thành document Elasticsearch và cung cấp các API để thao tác với index, mapping, repository và template. Tuy nhiên, việc một entity có annotation không có nghĩa ứng dụng nên tự ý tạo hoặc thay đổi schema trong mọi môi trường. Với production, cần xác định rõ ai sở hữu index và mapping, thay đổi schema được triển khai theo quy trình nào và quyền nào được cấp cho runtime service.

Một thiết kế dễ vận hành thường tách ba trách nhiệm: entity mô tả cách ứng dụng đọc/ghi document; migration hoặc nền tảng triển khai tạo index, mapping, template và lifecycle policy; runtime application chỉ thực hiện thao tác dữ liệu trong phạm vi quyền được cấp. Spring Data Elasticsearch vẫn có thể tạo mapping từ annotation, nhưng quyết định khi nào áp dụng mapping phải thuộc về một quy trình có kiểm soát.

## 1. Index, mapping và entity trong Spring Data Elasticsearch

Elasticsearch lưu document trong index. Mapping định nghĩa kiểu dữ liệu và cách từng field được lập chỉ mục, tìm kiếm hoặc tổng hợp. Spring Data Elasticsearch dùng metadata của entity để chuyển đổi giữa object Java và document Elasticsearch.

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Entity Java | Mô tả cấu trúc dữ liệu ứng dụng | `Product`, `Order`, `Customer` |
| Mapping metadata | Ánh xạ field Java sang field Elasticsearch | `String` thành `keyword` hoặc `text` |
| Index | Lưu document và inverted index/doc values | `products-v1` |
| IndexOperations | Tạo, xóa, kiểm tra index và đọc/ghi mapping | `operations.indexOps(Product.class)` |
| Repository/Operations | Đọc và ghi document | `ProductRepository`, `ElasticsearchOperations` |
| Schema migration | Triển khai thay đổi index/mapping theo phiên bản | Tạo `products-v2`, reindex và chuyển alias |

`@Document` xác định index mà entity gắn với; `@Id` xác định document ID; `@Field` điều khiển kiểu và thuộc tính mapping. Khi repository khởi tạo, Spring Data Elasticsearch có thể tự tạo index và mapping theo metadata nếu cấu hình cho phép. Cần chủ động quyết định hành vi này theo môi trường.

## 2. Khai báo entity và mapping bằng annotation

Ví dụ entity sản phẩm:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

import java.math.BigDecimal;
import java.time.Instant;

@Document(indexName = "products-v1", createIndex = false)
public class Product {

    @Id
    private String id;

    @MultiField(
        mainField = @Field(type = FieldType.Text, analyzer = "standard"),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Scaled_Float, scalingFactor = 100)
    private BigDecimal price;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    // Constructor, getters và setters được lược bỏ.
}
```

Các annotation quan trọng:

| Annotation | Mục đích |
|---|---|
| `@Document` | Gắn entity với index name và các tùy chọn mapping/index creation |
| `@Id` | Đánh dấu document ID (`_id`) |
| `@Field` | Khai báo Elasticsearch field type và thuộc tính như analyzer, format, store |
| `@MultiField` | Tạo nhiều cách lập chỉ mục cho cùng một giá trị |
| `@InnerField` | Khai báo subfield của multi-field, ví dụ `name.keyword` |
| `@Setting` | Tham chiếu cấu hình index settings, chẳng hạn analyzer |
| `@Mapping` | Tham chiếu mapping JSON tùy chỉnh khi annotation chưa đủ |
| `@Dynamic` | Kiểm soát dynamic mapping ở cấp entity hoặc field tùy phiên bản |
| `@Version` | Hỗ trợ optimistic locking cho document khi dùng version metadata phù hợp |

Các thuộc tính annotation có thể thay đổi theo phiên bản Spring Data Elasticsearch. Luôn dùng package và API cùng phiên bản dependency đã được Spring Boot BOM quản lý; không trộn annotation hoặc client API của các major version khác nhau.

### Chọn field type theo cách truy vấn

Không nên chọn mapping chỉ dựa trên kiểu Java. Cần xét cách ứng dụng sẽ tìm kiếm và tổng hợp:

| Nhu cầu | Elasticsearch field type thường dùng | Ghi chú |
|---|---|---|
| Tìm toàn văn, analyzer/tokenization | `text` | Không dùng trực tiếp làm sort/terms aggregation thông thường |
| Exact match, filter, sort, terms aggregation | `keyword` | Phù hợp mã, trạng thái, email đã chuẩn hóa |
| Giá, số lượng, điểm | `integer`, `long`, `float`, `double`, `scaled_float` | Chọn precision và phạm vi phù hợp |
| Thời gian | `date` hoặc `date_nanos` | Chuẩn hóa timezone và format |
| Địa chỉ IP | `ip` | Hỗ trợ truy vấn IP/range |
| Đối tượng lồng có quan hệ độc lập | `nested` | Giữ quan hệ giữa field trong cùng object |
| Đối tượng đơn giản | `object` | Các field con được flatten khi index |

Ví dụ `name` dùng multi-field để vừa full-text search qua `name`, vừa exact filter/sort qua `name.keyword`. Giá tiền dùng `scaled_float` với `scalingFactor = 100` để lưu chính xác đến hai chữ số thập phân theo quy ước của ứng dụng; cần chọn scaling factor theo đơn vị và độ chính xác nghiệp vụ. Không cần tạo multi-field cho mọi field; chỉ thêm subfield khi có use case cụ thể vì mỗi subfield làm tăng chi phí index và storage.

### Object và nested

Elasticsearch mặc định xử lý object array theo cách flatten. Nếu cần bảo toàn quan hệ giữa các field trong cùng phần tử array, dùng `nested`:

```java
public class Variant {
    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;
}

@Document(indexName = "products-v1", createIndex = false)
public class Product {
    @Id
    private String id;

    @Field(type = FieldType.Nested)
    private List<Variant> variants;
}
```

Với `nested`, query cần dùng nested query và aggregation cần dùng nested aggregation phù hợp. `nested` có chi phí lưu trữ và truy vấn cao hơn `object`; chỉ dùng khi nghiệp vụ cần giữ quan hệ giữa các field của từng phần tử.

## 3. Dynamic mapping và kiểm soát field mới

Nếu document gửi lên chứa field chưa có trong mapping, dynamic mapping có thể tự suy luận kiểu. Cách này tiện cho dữ liệu thử nghiệm nhưng rủi ro với event hoặc document có schema thay đổi không kiểm soát:

- Một field có thể bị suy luận sai kiểu từ document đầu tiên.
- Tên field động có thể làm mapping phình lớn.
- Các index được tạo ở thời điểm khác nhau có thể có mapping không đồng nhất.
- Field mới có thể xuất hiện mà không qua review về tìm kiếm, aggregation hoặc dữ liệu nhạy cảm.

Có thể chọn một trong các chế độ dynamic mapping:

| Chế độ | Hành vi | Khi phù hợp |
|---|---|---|
| `true` | Tự thêm field mới vào mapping | Dữ liệu linh hoạt, có kiểm soát |
| `false` | Không thêm field mới vào mapping; field vẫn có thể nằm trong `_source` | Muốn giữ dữ liệu nhưng không index field ngoài schema |
| `strict` | Từ chối document có field chưa khai báo | Schema cần kiểm soát nghiêm ngặt |

Với entity, có thể khai báo chế độ dynamic theo annotation được hỗ trợ ở phiên bản đang dùng, hoặc cấu hình trực tiếp trong mapping JSON. Ví dụ mapping Elasticsearch:

```json
{
  "dynamic": "strict",
  "properties": {
    "sku": { "type": "keyword" },
    "name": { "type": "text" },
    "price": { "type": "scaled_float", "scaling_factor": 100 }
  }
}
```

`strict` giúp phát hiện sớm producer gửi sai schema. Tuy nhiên, nếu hệ thống cần giữ các thuộc tính mở rộng, có thể dành một field `flattened` hoặc object có cấu trúc rõ thay vì cho phép mọi field cấp cao tự phát sinh.

## 4. Tách index settings khỏi mapping

Mapping mô tả field; index settings cấu hình số shard, replica, analyzer, refresh interval và các đặc tính index khác. Spring Data Elasticsearch hỗ trợ khai báo settings bằng `@Setting` hoặc file JSON riêng:

```java
@Document(indexName = "products-v1", createIndex = false)
@Setting(settingPath = "/elasticsearch/settings/products-settings.json")
@Mapping(mappingPath = "/elasticsearch/mappings/products-mapping.json")
public class Product {
    // fields
}
```

Các file trong ví dụ cần được đặt trong classpath resource của ứng dụng. `@Setting` và `@Mapping` giúp đóng gói cấu hình cùng mã nguồn, nhưng không tự giải quyết quyền sở hữu schema hoặc thứ tự triển khai. Nếu platform team quản lý index template và migration, nên dùng các file này như tài liệu/schema artifact hoặc cho migration job đọc, không để mọi instance ứng dụng tự ghi đè cấu hình production.

Ví dụ settings JSON khai báo analyzer:

```json
{
  "analysis": {
    "analyzer": {
      "product_name": {
        "type": "custom",
        "tokenizer": "standard",
        "filter": ["lowercase", "asciifolding"]
      }
    }
  }
}
```

Mapping field `name` có thể tham chiếu analyzer `product_name`. Analyzer phải tồn tại trong settings tại thời điểm tạo index. Không thể tùy ý thay analyzer của field đã được index mà không tạo index mới và reindex dữ liệu.

## 5. IndexOperations và ElasticsearchOperations

`ElasticsearchOperations` là API cấp cao để thao tác entity/document. `IndexOperations` quản lý index và mapping. Lấy `IndexOperations` từ entity class:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;

public class ProductIndexService {
    private final ElasticsearchOperations operations;

    public ProductIndexService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void inspectIndex() {
        IndexOperations indexOps = operations.indexOps(Product.class);

        boolean exists = indexOps.exists();
        if (exists) {
            Map<String, Object> mapping = indexOps.getMapping();
            // Ghi nhận hoặc so sánh mapping với schema mong muốn.
        }
    }
}
```

Các thao tác phổ biến:

| API | Mục đích |
|---|---|
| `exists()` | Kiểm tra index tồn tại |
| `create()` | Tạo index theo settings được cung cấp hoặc mặc định |
| `createWithMapping()` | Tạo index kèm mapping được sinh từ entity metadata |
| `putMapping()` | Cập nhật mapping với field/metadata được hỗ trợ |
| `getMapping()` | Đọc mapping hiện tại |
| `getSettings(...)` | Đọc index settings |
| `delete()` | Xóa index |
| `refresh()` | Yêu cầu refresh index |

Các method overload và return type phụ thuộc phiên bản Spring Data Elasticsearch. Dùng API reference của dependency đang cài để xác nhận chữ ký chính xác.

### Tạo index cùng mapping

Trong môi trường development hoặc migration job được chỉ định làm schema owner, có thể tạo index từ entity metadata:

```java
IndexOperations indexOps = operations.indexOps(Product.class);

if (!indexOps.exists()) {
    indexOps.createWithMapping();
}
```

Kiểm tra tồn tại rồi tạo index là thao tác có thể gặp race condition nếu nhiều instance chạy đồng thời. Vì vậy, chỉ nên thực hiện trong một migration job duy nhất hoặc một bước triển khai có khóa điều phối. Không nên để mọi pod ứng dụng tự chạy cùng logic lúc startup.

### Tạo index và áp dụng mapping riêng

Nếu mapping được quản lý bởi file hoặc migration artifact, có thể chủ động tách bước:

```java
IndexOperations indexOps = operations.indexOps(
    IndexCoordinates.of("products-v2")
);

if (!indexOps.exists()) {
    indexOps.create();
    indexOps.putMapping();
}
```

Đoạn ví dụ minh họa ý tưởng tách tạo index và mapping; khi dùng mapping file riêng, cần dùng overload nhận mapping phù hợp với phiên bản hoặc triển khai bằng migration REST request. Với entity metadata, `createWithMapping()` thường ngắn gọn hơn.

## 6. Repository có tự tạo index không?

Spring Data Elasticsearch có thể tự tạo index và mapping khi repository được khởi tạo nếu entity bật `createIndex` và index chưa tồn tại. `@Document` thường mặc định cho phép tạo index; hành vi cụ thể cần xác nhận theo phiên bản Spring Data Elasticsearch đang dùng.

Ví dụ tắt tự động tạo index:

```java
@Document(indexName = "products-v1", createIndex = false)
public class Product {
    @Id
    private String id;
}
```

Khi `createIndex = false`, ứng dụng giả định index đã được tạo bởi migration hoặc nền tảng triển khai. Nếu index chưa tồn tại, thao tác đọc/ghi có thể thất bại; do đó pipeline triển khai cần tạo schema trước khi mở readiness cho service.

### Khi nào bật tự động tạo?

| Môi trường | Chính sách gợi ý |
|---|---|
| Unit test dùng mock hoặc embedded test setup | Tạo index theo test fixture rõ ràng |
| Integration test với Elasticsearch thật | Có thể tạo index tự động để giảm boilerplate, sau đó xóa trong teardown |
| Local development | Có thể bật để thử nghiệm nhanh |
| Staging/production | Ưu tiên migration có kiểm soát và `createIndex = false` cho runtime entity |

Không dựa vào việc repository khởi tạo thành công để chứng minh mapping production đúng. Nếu index đã tồn tại, Spring Data có thể không tự thay đổi toàn bộ mapping để khớp entity mới.

## 7. Ai sở hữu schema? Ba mô hình triển khai

Schema ownership là quyết định tổ chức và kỹ thuật: thành phần nào có quyền tạo index, cập nhật mapping, template, alias và lifecycle policy.

### Mô hình A: Ứng dụng sở hữu schema

Ứng dụng chứa entity, mapping/settings artifact và migration code. Một bước triển khai có kiểm soát chạy migration trước khi service nhận traffic. Runtime service có thể được cấp quyền ghi document; quyền quản lý index chỉ cấp cho migration identity.

Phù hợp khi team phát triển sở hữu cả ứng dụng lẫn dữ liệu, release có quy trình migration và có thể kiểm thử schema cùng mã nguồn.

### Mô hình B: Platform/data team sở hữu schema

Platform hoặc data team tạo index template, component template, ILM policy, alias và index cụ thể. Ứng dụng chỉ khai báo mapping kỳ vọng trong entity để chuyển đổi dữ liệu, đồng thời dùng alias ổn định để đọc/ghi.

Phù hợp khi nhiều ứng dụng chia sẻ cluster, có yêu cầu quản trị tập trung hoặc cần tách quyền quản trị index khỏi quyền runtime.

### Mô hình C: Đồng sở hữu theo hợp đồng

Ứng dụng định nghĩa schema contract và version; platform team phê duyệt, triển khai template/index/alias. Hai bên phối hợp qua migration artifact, review mapping diff và compatibility test.

Phù hợp với tổ chức có nhiều team và cần kiểm soát thay đổi schema mà vẫn cho phép team ứng dụng chủ động tiến hóa dữ liệu.

| Tiêu chí | Ứng dụng sở hữu | Platform sở hữu | Đồng sở hữu |
|---|---|---|---|
| Tạo index | Migration của ứng dụng | Pipeline platform | Theo quy trình phối hợp |
| Sửa mapping | Pull request/release ứng dụng | Change platform | Schema contract và approval |
| Quyền runtime | Thường chỉ đọc/ghi dữ liệu | Chỉ đọc/ghi dữ liệu | Chỉ đọc/ghi dữ liệu |
| Ưu điểm | Đồng bộ code và schema | Kiểm soát tập trung | Cân bằng tốc độ và governance |
| Rủi ro | Ứng dụng có thể tự thay schema ngoài ý muốn | Release ứng dụng phụ thuộc platform | Quy trình phối hợp phức tạp hơn |

Điều quan trọng là chỉ có một cơ chế có thẩm quyền áp dụng thay đổi schema tại một thời điểm. Tránh vừa để repository auto-create, vừa để migration job tạo index, vừa để operator chỉnh mapping thủ công mà không có nguồn sự thật chung.

## 8. Mapping evolution: thay đổi nào an toàn?

Mapping của Elasticsearch có những giới hạn quan trọng. Một số thay đổi có thể bổ sung trực tiếp; một số thay đổi không thể thực hiện trên field đã tồn tại.

| Thay đổi | Có thể cập nhật trực tiếp? | Hướng xử lý |
|---|---|---|
| Thêm field mới | Thường có | Put mapping hoặc tạo index mới tùy schema policy |
| Thêm multi-field cho field hiện có | Có thể bổ sung mapping, nhưng dữ liệu cũ cần xử lý để có indexed value | Cập nhật mapping rồi reindex/update-by-query khi cần |
| Đổi field `text` thành `keyword` | Không đổi type trực tiếp | Tạo field/index mới và reindex |
| Đổi `integer` thành `long` hoặc kiểu khác | Không đổi type trực tiếp | Tạo index mới và reindex |
| Thay analyzer của field đã index | Không áp dụng lại cho token đã tồn tại | Tạo index mới với analyzer mới và reindex |
| Thay `object` thành `nested` | Không đổi trực tiếp | Tạo index mới và chuyển đổi dữ liệu |
| Thay số primary shard của index hiện hữu | Không đổi bằng update settings thông thường | Tạo index mới với shard count phù hợp, reindex |
| Thay replica count | Có thể | Update index settings theo policy vận hành |

Khi mapping không tương thích, quy trình phổ biến là tạo index version mới, reindex dữ liệu, kiểm thử, rồi chuyển alias. Không xóa index cũ trước khi xác nhận dữ liệu và khả năng rollback.

## 9. Versioned index và alias để triển khai schema an toàn

Không nên để ứng dụng gắn cứng vào physical index nếu cần thay mapping theo thời gian. Có thể dùng:

- `products-v1`: index vật lý hiện tại.
- `products-v2`: index vật lý mới với mapping đã thay đổi.
- `products-read`: alias đọc.
- `products-write`: alias ghi, có write index rõ ràng.

Tạo index mới với mapping tương thích code mới, sau đó reindex dữ liệu:

```http
PUT products-v2
{
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}

POST _reindex
{
  "source": { "index": "products-v1" },
  "dest": { "index": "products-v2" }
}
```

Sau khi kiểm tra số document, mapping, query và dữ liệu, chuyển alias bằng một request atomic:

```http
POST _aliases
{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

Đây là ví dụ đơn giản khi hệ thống có thể tạm dừng ghi hoặc đã có cơ chế đồng bộ các write phát sinh trong lúc reindex. Với hệ thống ghi liên tục, cần chiến lược dual-write, change capture hoặc một lần catch-up trước khi cutover để không mất document mới.

### Ứng dụng Spring Data dùng alias

Entity có thể trỏ đến alias ổn định:

```java
@Document(indexName = "products-read", createIndex = false)
public class Product {
    @Id
    private String id;
}
```

Với write, cần bảo đảm alias `products-read` được cấu hình write index nếu dùng chung alias; hoặc dùng `ElasticsearchOperations` với `IndexCoordinates` trỏ đến `products-write`. Repository thường gắn cố định index name từ entity metadata; nếu cần tách read/write alias, cân nhắc dùng `ElasticsearchOperations` và chỉ định coordinates rõ ràng.

Ví dụ chỉ định alias khi ghi:

```java
operations.save(product, IndexCoordinates.of("products-write"));
```

Và khi tìm kiếm:

```java
operations.search(query, Product.class,
    IndexCoordinates.of("products-read"));
```

Các overload có thể khác theo phiên bản; ý tưởng là tách physical index khỏi tên logic mà ứng dụng sử dụng.

## 10. Index template, component template và ILM

Entity annotation mô tả document mapping; nó không nên là nơi duy nhất quản lý toàn bộ cấu hình index production. Với index được tạo định kỳ hoặc data stream, nên dùng composable index template để áp dụng settings, mappings và lifecycle policy cho index mới.

Ví dụ index template:

```http
PUT _index_template/products-template
{
  "index_patterns": ["products-*"],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "products-retention"
    },
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "sku": { "type": "keyword" },
        "name": { "type": "text" },
        "created_at": { "type": "date" }
      }
    }
  },
  "priority": 200
}
```

Trong hệ thống lớn, tách phần dùng chung thành component templates rồi ghép qua `composed_of`. Template được áp dụng khi tạo index mới; thay template không tự động thay mapping của index đã tồn tại.

ILM policy quản lý rollover, retention và tier migration theo vòng đời index. Việc tạo hoặc sửa ILM policy, index template và alias thường thuộc migration/platform deployment, không phải thao tác của request xử lý nghiệp vụ.

## 11. Quyền runtime và quyền migration

Một nguyên tắc quan trọng của schema ownership là runtime service không cần quyền quản trị index nếu chỉ đọc/ghi document. Tách identity:

| Identity | Quyền thường cần |
|---|---|
| Runtime application | `read`, `write` hoặc privilege cụ thể trên alias/index được phép |
| Schema migration job | Quyền tạo index, update mapping, alias và template cần thiết |
| Platform operator | Quyền quản trị cluster/template/lifecycle theo phạm vi chịu trách nhiệm |
| Read-only analytics service | Quyền đọc và metadata cần thiết trên index được cấp |

Không cấp `manage` hoặc `all` cho service account chỉ để repository có thể tự tạo index. Khi runtime có quyền quản trị quá rộng, một lỗi code hoặc release có thể xóa index, tạo mapping sai hoặc thay đổi cấu hình ảnh hưởng nhiều workload.

Với API key, tạo role descriptor giới hạn index pattern và action cần thiết. Kiểm tra quyền thực tế bằng identity mà ứng dụng dùng, không chỉ bằng admin account.

## 12. Kiểm thử schema và mapping drift

Schema cần được kiểm tra trước khi release. Các kiểm thử nên xác nhận:

- Index template/mapping có thể tạo trên Elasticsearch test cluster.
- Entity Java serialize/deserialize đúng với document mẫu.
- Query repository hoạt động với mapping mới.
- Field dùng cho sort/aggregation có đúng type và doc values.
- Analyzer cho kết quả tokenization như mong đợi.
- Dynamic mapping không tạo field ngoài hợp đồng.
- Alias trỏ đến index đúng và write index duy nhất.
- Migration/reindex giữ đủ document và dữ liệu nghiệp vụ.

Có thể đọc mapping qua `IndexOperations`:

```java
IndexOperations indexOps = operations.indexOps(Product.class);
Map<String, Object> actualMapping = indexOps.getMapping();
```

Trong test, so sánh cấu trúc mapping thực tế với schema contract đã version hóa. Tránh so sánh chuỗi JSON thô nếu thứ tự key hoặc format có thể thay đổi; nên parse JSON và so sánh cấu trúc cần thiết.

### Phát hiện drift

Mapping drift xảy ra khi index production khác schema được khai báo trong repository/migration. Nguyên nhân có thể là thao tác thủ công, dynamic mapping, release khác nhau hoặc template được cập nhật không đồng bộ.

Một quy trình kiểm soát drift:

1. Lấy mapping/settings hiện tại từ cluster.
2. So sánh với schema artifact đã phát hành.
3. Phân loại khác biệt: field mới, type conflict, analyzer, shard/replica hoặc lifecycle.
4. Xác định nguồn thay đổi và chủ sở hữu.
5. Tạo migration để sửa hoặc ghi nhận ngoại lệ được chấp thuận.
6. Chạy kiểm thử trên môi trường tương đương trước production.

Không tự động ghi đè mapping production chỉ vì phát hiện khác biệt. Một số khác biệt là thay đổi hợp lệ có chủ đích; một số khác cần tạo index mới và reindex.

## 13. Quy trình triển khai schema theo release

Một pipeline release có thể tổ chức như sau:

1. **Thiết kế schema:** cập nhật entity, mapping/settings artifact và version schema.
2. **Review:** kiểm tra field type, analyzer, dynamic policy, shard/replica, alias và lifecycle.
3. **Test:** tạo index mới trên Elasticsearch test cluster, chạy serialization/query tests.
4. **Migration:** chạy job có quyền schema owner để tạo template/index/mapping.
5. **Backfill:** reindex hoặc chuyển đổi dữ liệu nếu schema thay đổi không tương thích.
6. **Validation:** so sánh document count, dữ liệu mẫu, mapping và truy vấn quan trọng.
7. **Cutover:** chuyển alias hoặc cấu hình ứng dụng theo kế hoạch.
8. **Observe:** theo dõi error rate, search/write latency, shard health và rejected requests.
9. **Rollback/cleanup:** giữ index cũ trong thời gian rollback; chỉ xóa sau khi xác nhận an toàn.

Đối với thay đổi tương thích như thêm field, migration có thể đơn giản hơn. Với thay đổi field type, analyzer, object/nested hoặc shard topology, nên tạo index version mới và chuyển dữ liệu.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Để mọi application pod tự tạo index lúc startup | Race condition, schema khác nhau giữa release | Dùng migration job hoặc schema deployment riêng |
| Cấp `manage` cho runtime service | Ứng dụng có thể thay/xóa schema ngoài ý muốn | Tách runtime identity và migration identity |
| Dùng `text` cho mọi string | Exact filter/sort/aggregation không phù hợp hoặc cần fielddata tốn bộ nhớ | Chọn `keyword`, multi-field hoặc text theo use case |
| Đổi field type trực tiếp | Elasticsearch từ chối hoặc schema không tương thích | Tạo index mới và reindex |
| Thay analyzer trên index đang dùng | Token cũ không được tái phân tích | Tạo index mới, reindex và cutover |
| Dùng dynamic mapping không kiểm soát | Mapping explosion và type conflict | Dùng strict/false, templates và schema contract |
| Chỉ dựa vào annotation entity | Bỏ sót settings, template, alias, ILM và quyền | Quản lý toàn bộ schema artifact bằng migration |
| Chuyển alias khi reindex chưa catch-up | Mất document được ghi trong thời gian migration | Pause write, dual-write hoặc đồng bộ phần chênh lệch |
| Xóa index cũ ngay sau cutover | Mất khả năng rollback nhanh | Giữ lại theo retention và xác minh trước khi cleanup |

## 15. Checklist quản lý schema trong production

- [ ] Entity có `@Document`, `@Id` và `@Field` phù hợp với use case.
- [ ] Field type phân biệt rõ full-text, exact match, số, thời gian và nested data.
- [ ] Dynamic mapping được kiểm soát bằng policy rõ ràng.
- [ ] Settings, analyzer và mapping artifact được version hóa.
- [ ] Đã xác định một schema owner và một quy trình migration có thẩm quyền.
- [ ] Runtime entity dùng `createIndex = false` nếu schema do migration/platform quản lý.
- [ ] Runtime service chỉ có quyền đọc/ghi cần thiết; migration job có quyền quản lý schema.
- [ ] Index version và alias được dùng cho thay đổi không tương thích.
- [ ] Reindex có kế hoạch xử lý document mới phát sinh và rollback.
- [ ] Index template, component template và ILM được triển khai theo pipeline.
- [ ] Integration test xác nhận mapping, analyzer, repository query và serialization.
- [ ] Có quy trình phát hiện mapping drift và không tự động ghi đè production.
- [ ] Chỉ xóa index cũ sau khi cutover và thời gian rollback đã được xác nhận.

Spring Data Elasticsearch giúp đồng bộ entity Java với document mapping, nhưng schema production cần một chủ sở hữu và quy trình thay đổi rõ ràng. Khi tách entity metadata khỏi quyền triển khai index, quản lý mapping theo version, dùng alias cho cutover và giới hạn quyền runtime, ứng dụng có thể tiến hóa schema an toàn mà không làm mất kiểm soát index trong cluster.
