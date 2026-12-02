# Reindex sang index mới với mapping hoặc analyzer mới trong Elasticsearch

## 1. Mục tiêu bài học và bối cảnh

Bài thuộc chương **Thao tác hàng loạt** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch hỗ trợ lập chỉ mục, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation và vector search. Trong vòng đời hệ thống, mapping hoặc analyzer ban đầu có thể không còn đáp ứng yêu cầu: cần đổi kiểu field, bổ sung multi-field, cải thiện tìm kiếm tiếng Việt, thay tokenizer, điều chỉnh synonym, bỏ field cũ hoặc chia lại primary shard.

Những thay đổi này thường đòi hỏi một **index mới**. Ta tạo index đích với mapping/settings mới, sau đó **reindex** document từ index cũ sang index mới, kiểm tra kết quả và chuyển ứng dụng sang index đích thông qua alias.

Sau bài học, bạn có thể:

- Giải thích khi nào cần reindex và phân biệt reindex với update-by-query, snapshot/restore, split/shrink.
- Thiết kế mapping, analyzer, settings và alias cho index đích trước khi nạp dữ liệu.
- Dùng REST API `_reindex` để sao chép document, lọc dữ liệu, biến đổi field và bảo toàn routing.
- Chạy reindex bất đồng bộ, theo dõi task, điều tiết tốc độ và xử lý lỗi/xung đột.
- Hiểu vì sao một lần reindex không tự đồng bộ create/update/delete phát sinh sau thời điểm bắt đầu.
- Thiết kế migration có downtime ngắn hoặc gần như không downtime bằng write fence, outbox/CDC và catch-up.
- Đối chiếu dữ liệu, mapping, analyzer, truy vấn, aggregation, hiệu năng và khả năng phục hồi trước khi cutover.
- Chuyển read/write alias có kiểm soát và chuẩn bị rollback thực tế.
- Tổ chức migration trong ứng dụng Java/Spring Boot mà không để logic nghiệp vụ phụ thuộc tên index vật lý.

> **Nguyên tắc quan trọng:** Reindex là quá trình **đọc document từ nguồn và lập chỉ mục lại vào đích**. Nó không tự sao chép mapping, analyzer, index settings, alias, template hoặc thay đổi mới phát sinh sau khi tác vụ bắt đầu. Hãy chuẩn bị index đích và kế hoạch đồng bộ dữ liệu trước khi chạy.

## 2. Vì sao cần index mới?

Elasticsearch xây dựng inverted index và các cấu trúc dữ liệu tìm kiếm dựa trên mapping, analyzer và settings tại thời điểm document được lập chỉ mục. Khi cấu trúc này đã hình thành, không phải mọi thành phần đều có thể thay đổi động.

Các tình huống phổ biến:

| Nhu cầu | Vì sao cần index mới? | Ví dụ |
|---|---|---|
| Đổi kiểu field | Kiểu dữ liệu đã được dùng để xây dựng index/doc values | `price` từ `double` sang `long` theo đơn vị nhỏ nhất |
| Đổi index-time analyzer | Term trong inverted index cũ không tự được tạo lại | `standard + lowercase` sang analyzer có `asciifolding` hoặc tokenizer khác |
| Thêm field/multi-field cho dữ liệu cũ | Document cũ chưa có indexed values cho field mới | Bổ sung `name.folded` hoặc `title.autocomplete` |
| Đổi normalizer | Giá trị keyword cũ chưa được chuẩn hóa theo quy tắc mới | Chuẩn hóa mã hoặc tên category |
| Thay mapping object/nested | Cấu trúc index hiện tại không thể đổi tùy ý | Mảng object cần giữ quan hệ từng phần tử thành `nested` |
| Đổi số primary shard | `number_of_shards` là static setting của index | Từ 2 primary sang 6 primary |
| Xóa field khỏi schema | Xóa key khỏi từng document không xóa định nghĩa field trong mapping | Loại `legacy_label` khỏi mapping mới |
| Thay chiến lược vector | Field, dimension hoặc loại vector index có thể cần thiết kế lại | Đổi embedding dimension hoặc cấu hình vector |

### 2.1. Những gì có thể thay đổi trực tiếp?

Một số index settings như `number_of_replicas` hoặc `refresh_interval` có thể thay đổi động. Một số mapping có thể bổ sung field mới. Tuy nhiên, việc **bổ sung mapping** không tự tạo indexed value cho các document đã có.

Ví dụ: thêm multi-field `name.folded` vào mapping có thể thành công, nhưng các document cũ chưa được lập chỉ mục lại cho field mới. Query vào `name.folded` sẽ không tự có đầy đủ kết quả cũ chỉ vì mapping đã xuất hiện.

### 2.2. Reindex khác các API khác

| API/cơ chế | Mục tiêu | Có đổi mapping/analyzer cho dữ liệu đích? |
|---|---|---|
| `_reindex` | Sao chép document từ index nguồn sang index đích | **Có**, nếu index đích đã có mapping/analyzer mới trước khi ghi |
| `_update_by_query` | Cập nhật document đang tồn tại theo query/script | Không tự thay đổi cấu trúc field đã index; phù hợp biến đổi nội dung trong cùng index |
| `_bulk` | Gửi nhiều thao tác index/create/update/delete | Ghi theo mapping hiện hành của index nhận |
| `_split` / `_shrink` | Tăng/giảm số primary shard theo điều kiện kỹ thuật | Không phải công cụ tổng quát để đổi analyzer hoặc kiểu field |
| Snapshot/restore | Sao lưu và khôi phục index/cluster | Khôi phục cấu trúc đã snapshot; không tự chuyển schema theo mapping mới |

**Reindex không phải snapshot/restore.** Nó đọc nội dung document có thể truy cập từ nguồn rồi lập chỉ mục vào đích, vì vậy có thể thay đổi mapping, analyzer, số shard, replica và cấu trúc đích. Ngược lại, nếu `_source` không khả dụng hoặc thiếu dữ liệu cần thiết, reindex không thể tự tái tạo nội dung đã mất.

## 3. Kiến trúc migration bằng index phiên bản

Giả sử ứng dụng hiện dùng index `catalog-products-v1`. Ta muốn đổi analyzer của `name` và bổ sung field mới. Thay vì chỉnh index cũ tại chỗ, ta tạo `catalog-products-v2`.

```mermaid
flowchart LR
    APP["Java / Spring Boot"] --> READ["Alias catalog-products-read"]
    READ --> V1["catalog-products-v1"]
    SRC["Index hiện tại"] --> RI["Reindex"]
    RI --> V2["catalog-products-v2"]
    APP --> WRITE["Alias catalog-products-write"]
    WRITE --> V1
    V1 -. "Sau validation: chuyển alias" .-> V2
```

Trong giai đoạn đầu, ứng dụng vẫn đọc/ghi v1. Reindex tạo bản sao ban đầu ở v2. Sau đó hệ thống phải bắt kịp các thay đổi mới phát sinh, kiểm tra dữ liệu và cuối cùng chuyển alias.

**Alias không tự sao chép document.** Nó là tên logic trỏ đến index; chuyển alias chỉ đổi nơi request được định tuyến sau cutover.

## 4. Lập kế hoạch trước khi reindex

Trước khi tạo index đích, hãy xác định rõ dữ liệu và hành vi cần giữ.

### 4.1. Xác định nguồn dữ liệu có thẩm quyền

Trả lời:

- Index nguồn là nguồn dữ liệu gốc hay chỉ là read model được đồng bộ từ PostgreSQL/event stream?
- Có thể tái tạo document từ `_source` hay phải đọc lại từ database/object store?
- Có field nào bị loại bỏ, đổi tên hoặc chuyển đơn vị?
- Có document dùng custom routing, parent-child hoặc ID duy nhất trong phạm vi tenant không?
- Có dữ liệu nào đã bị xóa khỏi nguồn nhưng vẫn còn ở index cũ?
- Có snapshot/backup và kế hoạch phục hồi nếu thao tác sai không?

Nếu Elasticsearch là read model, nguồn có thẩm quyền thường là database hoặc event log. Khi đó cần đồng bộ thay đổi mới trong quá trình migration; reindex chỉ từ index cũ có thể không đủ nếu dữ liệu nguồn đã có quy tắc projection mới.

### 4.2. Kiểm tra khả năng reindex

Reindex thông thường đọc dữ liệu từ `_source`. Trước khi chạy, xác minh:

- `_source` được bật và chứa đủ field cần thiết.
- Index nguồn tồn tại, alias trỏ đúng index vật lý và quyền đọc đã được cấp.
- Mapping và analyzer hiện tại được ghi nhận.
- Plugin analyzer cần dùng ở đích đã được cài đặt đúng phiên bản trên các node liên quan.
- Document có custom routing hoặc quan hệ parent-child được xử lý đúng.
- Dung lượng cluster đủ cho cả v1 và v2 trong thời gian chuyển đổi.
- Số shard, replica, refresh interval và data tier của đích phù hợp.
- Có khả năng quan sát task, lỗi, disk watermark, heap, CPU, I/O và latency.

Nếu `_source` bị tắt hoặc không chứa field cần tái tạo, hãy nạp lại từ nguồn có thẩm quyền. Không giả định Elasticsearch có thể tái dựng JSON đầy đủ chỉ từ inverted index.

### 4.3. Chốt hợp đồng schema v2

Trước khi chạy reindex, cần xác định:

| Thành phần | Câu hỏi |
|---|---|
| Field name/type | Field nào giữ nguyên, thêm mới, đổi tên, đổi kiểu hoặc bỏ? |
| Analyzer/normalizer | Index-time và search-time có tương thích không? |
| Shard/replica | Số primary, replica và allocation có đủ capacity? |
| Refresh | Độ trễ tìm kiếm sau khi nạp dữ liệu có đáp ứng SLO? |
| Routing | Giữ routing cũ hay chuyển sang routing mới? |
| ID | Có bảo toàn `_id` hay tạo ID mới? |
| Data transform | Có cần script hoặc ingest pipeline để đổi document? |
| Alias | Ứng dụng đọc/ghi qua tên logic nào? |
| Validation | Điều kiện nào cho phép cutover và điều kiện nào buộc rollback? |

Đừng vừa thay analyzer, đổi kiểu tiền, đổi routing, đổi shard count và sửa logic nghiệp vụ trong một migration nếu không cần thiết. Khi thay ít biến hơn, việc xác định nguyên nhân nếu dữ liệu sai sẽ dễ hơn.

## 5. Tạo index đích với mapping hoặc analyzer mới

### 5.1. Ví dụ: analyzer mới và field mới

Giả sử v1 dùng analyzer cơ bản cho tên sản phẩm. V2 muốn thêm analyzer `catalog_vi` với `lowercase` và `asciifolding`, đồng thời thêm field `brand` và `price_minor`.

Tạo index đích trước:

```http
PUT /catalog-products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "5s",
    "analysis": {
      "analyzer": {
        "catalog_vi": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "catalog_vi",
        "search_analyzer": "catalog_vi",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "display_name": {
        "type": "text",
        "analyzer": "catalog_vi",
        "search_analyzer": "catalog_vi"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_vi"
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price_minor": {
        "type": "long"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

Giải thích:

- `number_of_shards` đặt số primary shard của v2 khi tạo index.
- `number_of_replicas` xác định số replica trên mỗi primary; phải có đủ node/capacity để phân bổ.
- `refresh_interval` điều khiển lịch refresh định kỳ; nó không phải cam kết dữ liệu luôn xuất hiện đúng sau số giây đó.
- `catalog_vi` là analyzer tùy chỉnh được định nghĩa trong settings và gắn vào field text.
- `name.raw` giữ một biểu diễn keyword cho sort/aggregation hoặc exact match.
- `price_minor` dùng `long` cho tiền theo đơn vị nhỏ nhất đã được quy định trong hợp đồng dữ liệu.
- `dynamic: strict` từ chối field không có trong mapping; hãy bảo đảm document nguồn phù hợp hoặc có bước transform.

**Lưu ý tiếng Việt:** `standard + lowercase + asciifolding` là ví dụ chuẩn hóa cơ bản, không phải tokenizer tiếng Việt hoàn chỉnh. Bỏ dấu có thể làm tăng recall nhưng cũng tạo false positive cho những từ khác nghĩa. Hãy kiểm thử gold set trước khi chọn analyzer cho production.

Trong lab chỉ có một data node, có thể đặt `number_of_replicas: 0` cho v2 để tránh replica unassigned. Production cần chọn replica theo yêu cầu chịu lỗi và bảo đảm đủ data node/capacity trước khi cutover.

### 5.2. Kiểm tra analyzer đích trước khi nạp dữ liệu

```http
POST /catalog-products-v2/_analyze
{
  "field": "name",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh"
  ]
}
```

Quan sát `tokens`, `position` và `offsets` theo response. Kiểm tra thêm các truy vấn có dấu, không dấu, tên riêng và từ khác nghĩa khi bỏ dấu. `_analyze` chỉ xác minh cách phân tích chuỗi hiện tại; nó chưa chứng minh toàn bộ document cũ đã được index lại.

### 5.3. Đọc lại mapping/settings

```http
GET /catalog-products-v2/_mapping
```

```http
GET /catalog-products-v2/_settings?flat_settings=true
```

Nếu dùng template, mô phỏng template cho tên index tương lai và kiểm tra cấu hình hiệu lực. Tạo index v2 với mapping tường minh trước reindex để tránh dynamic mapping tự suy luận field theo document đầu tiên.

## 6. Chuẩn bị index nguồn và dữ liệu lab

Trong production, `catalog-products-v1` đã tồn tại. Phần này minh họa cấu trúc nguồn để người học có thể chạy toàn bộ quy trình trong cluster thử nghiệm.

### 6.1. Tạo index nguồn mẫu

```http
PUT /catalog-products-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_old": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "catalog_old"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_old"
      },
      "category": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "legacy_label": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

```http
PUT /catalog-products-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Điện thoại thông minh",
  "description": "Thiết bị di động màn hình cảm ứng",
  "category": "electronics",
  "price_minor": 15900000,
  "legacy_label": "old-catalog",
  "updated_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /catalog-products-v1/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe Bluetooth",
  "description": "Tai nghe không dây chống ồn",
  "category": "audio",
  "price_minor": 1590000,
  "legacy_label": "old-catalog",
  "updated_at": "2026-11-29T09:05:00Z"
}
```

Lab dùng `number_of_replicas=0` để dễ chạy trên một data node. Đây là cấu hình phục vụ học tập, không phải khuyến nghị production. Giá trong nguồn được dùng làm dữ liệu minh họa; nếu đổi sang `price_minor`, cần xác định đơn vị và quy tắc chuyển đổi chính xác từ nguồn, không thực hiện chuyển tiền qua floating point một cách tùy tiện.

### 6.2. Ghi nhận trạng thái nguồn trước khi reindex

```http
GET /catalog-products-v1/_count
```

```http
GET /catalog-products-v1/_mapping
```

```http
GET /catalog-products-v1/_settings?flat_settings=true
```

```http
GET /_cat/indices/catalog-products-v1?v&h=index,health,status,pri,rep,docs.count,store.size,pri.store.size
```

Đối chiếu document mẫu theo ID:

```http
GET /catalog-products-v1/_doc/P001
```

Trước khi reindex, có thể yêu cầu refresh nguồn để các thao tác ghi đã được xác nhận và cần đưa vào snapshot tìm kiếm trở nên nhìn thấy được qua search:

```http
POST /catalog-products-v1/_refresh
```

Refresh không khóa ghi và không tạo snapshot bất biến cho toàn bộ vòng đời migration. Những thay đổi tiếp tục xảy ra sau thời điểm đọc snapshot vẫn cần được bắt lại bằng cơ chế đồng bộ riêng.

## 7. Chạy Reindex API cơ bản

### 7.1. Sao chép toàn bộ document

Khi index đích đã được tạo với mapping/analyzer mới, chạy:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('legacy_label');"
  }
}
```

Script ở request cơ bản này bỏ `legacy_label` trước khi ghi vào v2 vì destination dùng `dynamic: strict` và không khai báo field cũ đó. Những field còn lại từ document nguồn đã có mapping tương ứng ở v2.

Ý nghĩa:

- `source.index` là index vật lý đọc dữ liệu.
- `dest.index` là index vật lý ghi dữ liệu.
- `_id` của document được giữ theo mặc định.
- `routing: "keep"` yêu cầu giữ routing của document nguồn nếu có; quan trọng với document đã được index bằng custom routing hoặc quan hệ parent-child.
- Destination mapping/analyzer được sử dụng khi document được lập chỉ mục lại.
- Document được đọc từ nguồn và gửi tới đích theo các batch nội bộ; đây không phải một transaction toàn index.

Nếu nguồn không dùng custom routing, có thể bỏ cấu hình routing. Nếu muốn **thay đổi routing policy**, phải thiết kế đích và cách tính routing mới một cách rõ ràng; không giả định reindex tự lấy `tenant_id` trong `_source` thành routing.

### 7.2. Đọc response đồng bộ

Response rút gọn minh họa:

```json
{
  "took": 1250,
  "timed_out": false,
  "total": 2,
  "updated": 0,
  "created": 2,
  "deleted": 0,
  "batches": 1,
  "version_conflicts": 0,
  "noops": 0,
  "retries": {
    "bulk": 0,
    "search": 0
  },
  "throttled_millis": 0,
  "failures": []
}
```

Các field cần đọc:

| Field | Ý nghĩa |
|---|---|
| `total` | Số document được xử lý theo response |
| `created` / `updated` | Số document được tạo hoặc cập nhật ở đích |
| `deleted` | Số thao tác delete nếu script/pipeline hoặc loại thao tác phù hợp tạo ra |
| `batches` | Số batch được xử lý |
| `version_conflicts` | Số xung đột phiên bản |
| `noops` | Số document không cần thay đổi do logic xử lý |
| `retries` | Số lần retry do search/bulk bị từ chối trong các trường hợp hỗ trợ |
| `throttled_millis` | Thời gian tác vụ bị điều tiết |
| `failures` | Chi tiết lỗi xử lý document/shard nếu có |
| `timed_out` | Cho biết tác vụ có timeout hay không |

Các số trong ví dụ không phải kết quả thực tế của cluster. Một request HTTP thành công không đủ để kết luận migration đã đầy đủ; phải xem `failures`, `version_conflicts`, `timed_out` và validation dữ liệu đích.

### 7.3. Lọc document cần reindex

Có thể dùng Query DSL trong `source.query` nếu chỉ muốn sao chép một tập document:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1",
    "query": {
      "term": {
        "category": "audio"
      }
    }
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

Khi lọc, phải ghi rõ migration chỉ đưa **một phần dữ liệu** sang đích. Không so sánh count toàn index với count đích như thể hai tập dữ liệu phải bằng nhau. Nếu mục tiêu là chuyển toàn bộ index, bỏ query filter và kiểm tra số document theo tập ID.

### 7.4. Giới hạn batch size và payload

`_reindex` hỗ trợ tham số `size` trong source để kiểm soát số document của mỗi batch tìm kiếm. Ví dụ:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1",
    "size": 500
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

Batch lớn có thể tăng bộ nhớ và kích thước Bulk request; batch nhỏ có thể tăng overhead và thời gian tổng thể. Chọn dựa trên kích thước document, độ phức tạp mapping, năng lực cluster và metrics thực tế. Không tăng batch vô hạn để “đẩy nhanh” một cluster đã nghẽn.

## 8. Biến đổi document trong khi reindex

Reindex có thể kết hợp script hoặc ingest pipeline để thay đổi nội dung trước khi lập chỉ mục ở đích.

### 8.1. Xóa field cũ và đổi tên field

Giả sử v2 không còn dùng `legacy_label` và muốn đổi `name` thành `display_name`. Mapping đích đã khai báo `display_name`; nếu dùng biến thể này, query của ứng dụng phải chuyển sang field mới sau cutover:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.containsKey('name')) { ctx._source.display_name = ctx._source.remove('name'); } ctx._source.remove('legacy_label');"
  }
}
```

Điều kiện: mapping v2 phải có `display_name`. Script này là **biến thể transform** của migration, thay cho script chỉ xóa `legacy_label` ở mục 7.1; không chạy hai request reindex này nối tiếp trên cùng đích như thể chúng là hai bước incremental.

Script áp dụng trên bản document được reindex, không sửa document nguồn. Dù vậy, phải kiểm thử với field vắng mặt, null, object lồng nhau, kiểu dữ liệu không đúng và các document có schema cũ khác nhau.

### 8.2. Chuyển đổi cấu trúc object

Có thể dùng script để đổi tên hoặc loại field trong object lồng nhau, nhưng cần xử lý null và kiểu dữ liệu:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.details instanceof Map) { ctx._source.details.remove('legacy_color'); }"
  }
}
```

Đây là biến đổi ví dụ. Nếu schema có mảng object, nested hoặc nhiều cấu trúc cũ khác nhau, cần viết logic riêng và kiểm tra dữ liệu đại diện. Không giả định mọi document đều có cùng hình dạng chỉ vì mapping cho phép field.

### 8.3. Dùng ingest pipeline

Một ingest pipeline có thể chuẩn hóa dữ liệu trước khi ghi:

```http
PUT /_ingest/pipeline/catalog-v2-normalize
{
  "description": "Chuẩn hóa document cho catalog v2",
  "processors": [
    {
      "remove": {
        "field": "legacy_label",
        "ignore_missing": true
      }
    },
    {
      "rename": {
        "field": "name",
        "target_field": "display_name",
        "ignore_missing": true
      }
    }
  ]
}
```

Sau đó gọi reindex:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "pipeline": "catalog-v2-normalize",
    "routing": "keep"
  }
}
```

Pipeline được quản lý độc lập với index mapping. Hãy xác minh pipeline tồn tại, có quyền thực thi và không tạo dữ liệu sai. Khi thay pipeline, ghi nhận version của logic biến đổi để có thể tái lập kết quả migration.

### 8.4. Cẩn trọng với chuyển đổi tiền và số thực

Không nên viết script kiểu `Math.round(ctx._source.price * 100)` rồi coi đó là chuyển đổi tiền chính xác nếu `price` nguồn là floating point. Sai số nhị phân hoặc quy tắc làm tròn không rõ có thể làm sai giá trị.

Với tiền, hãy chuyển đổi từ nguồn có thẩm quyền bằng decimal/`BigDecimal` theo quy tắc tiền tệ đã định nghĩa, sau đó ghi giá trị đơn vị nhỏ nhất vào field `long`. Reindex script phù hợp với biến đổi cấu trúc đơn giản; phép chuyển đổi tài chính cần logic kiểm chứng riêng.

## 9. Bảo toàn ID, routing và quan hệ document

### 9.1. Document ID

Mặc định `_reindex` giữ `_id` của document nguồn. Nếu đích đã có cùng ID và cùng routing, thao tác mặc định có thể cập nhật document đích. Vì vậy, khi chạy lại một tác vụ sau lỗi, cần cân nhắc liệu nguồn có thể ghi đè những document mới đã được cập nhật ở đích hay không.

Có thể dùng `dest.op_type: "create"` để chỉ tạo document chưa tồn tại:

```http
POST /_reindex?conflicts=proceed
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "op_type": "create",
    "routing": "keep"
  }
}
```

Nếu document đích đã có, thao tác create có thể tạo version conflict. `conflicts=proceed` cho phép tiếp tục thay vì dừng ở xung đột, nhưng **không tự chứng minh document bị conflict là bản đúng hoặc mới nhất**. Phải đọc `version_conflicts` và có quy tắc hòa giải.

Không chạy lại toàn bộ reindex trên index đích đang chứa dữ liệu live mà không hiểu ngữ nghĩa overwrite/create. Trong nhiều trường hợp, tạo một index đích mới sạch là cách dễ kiểm soát hơn.

### 9.2. Custom routing

Nếu index nguồn dùng custom routing, routing quyết định shard logic chứa document. Khi chuyển sang đích, phải giữ hoặc tính lại routing một cách có chủ đích. Ví dụ:

```http
POST /_reindex
{
  "source": {
    "index": "tenant-events-v1"
  },
  "dest": {
    "index": "tenant-events-v2",
    "routing": "keep"
  }
}
```

`routing: "keep"` bảo toàn routing metadata từ nguồn khi có. Nếu đích yêu cầu routing bắt buộc mà document nguồn không có routing, thao tác có thể thất bại. Nếu muốn chuyển sang `routing=tenant_id`, cần kiểm tra cách gán routing mới theo từng document và kiểm thử GET/UPDATE/DELETE/Search trên đích; không chỉ đổi query parameter.

### 9.3. Parent-child và join field

Mô hình parent-child phụ thuộc routing để parent và child có thể nằm trong cùng shard. Khi reindex loại dữ liệu này:

- Phải bảo toàn routing hoặc tái tạo quy tắc routing hợp lệ.
- Phải bảo đảm parent được ghi đúng và các child giữ liên kết.
- Kiểm tra mapping `join` ở đích và những query `has_child`/`has_parent` liên quan.
- Đối chiếu các quan hệ sau reindex, không chỉ đếm document.

Một index mới có mapping khác hoặc partitioned routing khác có thể không tương thích với cấu trúc quan hệ cũ. Hãy thử trên tập dữ liệu nhỏ trước khi chuyển toàn bộ.

## 10. Chạy reindex bất đồng bộ, slicing và throttling

Với index lớn, request đồng bộ có thể kéo dài và giữ kết nối lâu. Reindex hỗ trợ chạy bất đồng bộ bằng `wait_for_completion=false`.

### 10.1. Bắt đầu tác vụ nền

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "catalog-products-v1",
    "size": 500
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

Response khởi tạo thường trả `task` ID. Ví dụ:

```json
{
  "task": "node-id:123456"
}
```

`node-id:123456` chỉ là giá trị minh họa. Phải lấy ID thật từ response để theo dõi.

### 10.2. Theo dõi task

```http
GET /_tasks/node-id:123456
```

Khi task hoàn tất, đọc kết quả có các thông tin như `completed`, `response` hoặc `error` tùy trạng thái. Kết quả cần xem:

- `created`, `updated` và `total`.
- `version_conflicts` và `failures`.
- `timed_out` và `retries`.
- `throttled_millis` và tốc độ request.
- Task có còn chạy hay đã kết thúc.

Không chuyển alias khi task chỉ mới được tạo hoặc đang chạy. Nếu task thất bại, xác định document/shard nào lỗi và vì sao trước khi tiếp tục.

### 10.3. Điều tiết tốc độ với `requests_per_second`

Để giảm áp lực cluster, có thể giới hạn tốc độ:

```http
POST /_reindex?wait_for_completion=false&requests_per_second=200
{
  "source": {
    "index": "catalog-products-v1",
    "size": 500
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

Giá trị `200` chỉ minh họa. Đây là tốc độ điều tiết theo batch/request semantics của API, không nên hiểu đơn giản là cam kết đúng 200 document mỗi giây trong mọi kích thước document và điều kiện cluster.

Có thể thay đổi tốc độ của task đang chạy bằng rethrottle API:

```http
POST /_reindex/node-id:123456/_rethrottle?requests_per_second=100
```

Nếu cluster đang chịu tải, giảm tốc độ; nếu còn capacity, có thể tăng dần và quan sát. Không chỉ nhìn CPU: disk I/O, merge, search latency, heap, thread pool rejection, recovery và network cũng quan trọng.

### 10.4. Slicing để chạy song song

Reindex hỗ trợ slicing để chia công việc đọc nguồn thành nhiều slice:

```http
POST /_reindex?slices=auto&wait_for_completion=false
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

`slices=auto` cho Elasticsearch lựa chọn mức song song dựa trên shard nguồn theo cơ chế của phiên bản. Slicing có thể tăng throughput nhưng cũng tăng tải search/bulk và số task. Không phải workload nào cũng nhanh hơn khi tăng slice.

Khi theo dõi task có slicing, có thể có parent task và child tasks; cần kiểm tra trạng thái phù hợp thay vì chỉ đọc một task ID rồi kết luận toàn bộ đã xong.

### 10.5. Hủy task khi cần

Nếu migration đang gây ảnh hưởng nghiêm trọng và cần dừng:

```http
POST /_tasks/node-id:123456/_cancel
```

Hủy task không rollback những document đã ghi vào đích. Index đích có thể ở trạng thái **một phần**. Trước khi chạy lại, hãy quyết định tiếp tục/đối chiếu hay xóa index đích và tạo lại. Không trỏ alias sang một đích chưa hoàn tất.

## 11. Reindex không đồng bộ thay đổi mới phát sinh

Đây là vấn đề quan trọng nhất của migration online.

`_reindex` đọc một tập document từ nguồn theo search context/scroll của tác vụ. Nó **không đăng ký lắng nghe** mọi thao tác create/update/delete tiếp tục phát sinh sau khi tác vụ bắt đầu.

Ví dụ:

```text
T0: bắt đầu reindex v1 -> v2
T1: reindex đọc document P001 (price = 100)
T2: ứng dụng cập nhật P001 ở v1 (price = 120)
T3: reindex hoàn tất, v2 vẫn có thể giữ price = 100
T4: alias chuyển sang v2
Kết quả: ứng dụng đọc giá cũ
```

Tình huống tương tự xảy ra với create mới và delete. Vì thế cần chọn một chiến lược.

### 11.1. Chiến lược A: tạm dừng ghi trong cửa sổ bảo trì

Phù hợp khi hệ thống có thể chấp nhận downtime ghi ngắn hoặc traffic ghi thấp:

1. Dừng hoặc đưa tất cả writer vào chế độ maintenance.
2. Chờ request đang chạy hoàn tất và xác nhận không còn write in-flight.
3. Refresh nguồn để bảo đảm dữ liệu cần chuyển đã có thể được đọc.
4. Chạy reindex từ v1 sang v2 và đợi hoàn tất.
5. Đối chiếu document, mapping, query, analyzer, shard health và số liệu.
6. Chuyển read/write alias sang v2.
7. Xác nhận ứng dụng đang ghi/đọc đúng alias rồi mở lại writer.

Ưu điểm là luồng dữ liệu đơn giản, ít write race. Nhược điểm là phải ngừng ghi trong thời gian backfill nếu không có một bản sao ban đầu chuẩn bị trước.

Một biến thể giảm downtime là backfill trước khi bảo trì, sau đó dừng ghi ngắn, đồng bộ phần thay đổi cuối cùng và cutover.

### 11.2. Chiến lược B: outbox/CDC và catch-up

Đối với hệ thống liên tục có dữ liệu thay đổi, nên dùng nguồn sự kiện có thứ tự hoặc cơ chế CDC/outbox.

```mermaid
flowchart TD
    DB[("PostgreSQL: source of truth")] --> OUT["Transactional outbox / CDC"]
    OUT --> LOG["Event log + sequence"]
    DB --> SNAP["Backfill snapshot tại watermark W0"]
    SNAP --> V2["Index v2: bulk reindex"]
    LOG --> CATCH["Consumer catch-up sau backfill"]
    CATCH --> V2
    V2 --> VALIDATE["Đối chiếu và validation"]
    VALIDATE --> FENCE["Write fence / watermark W1"]
    FENCE --> DRAIN["Drain event đến W1"]
    DRAIN --> CUT["Chuyển alias"]
    CUT --> RESUME["Resume writes"]
```

Quy trình khái niệm:

1. Xác định watermark/offset `W0` trong event log hoặc outbox, bảo đảm mọi thay đổi sau đó đều được lưu.
2. Tạo v2 với mapping/analyzer mới.
3. Backfill dữ liệu nền từ một snapshot có ranh giới nhất quán, hoặc từ nguồn dữ liệu theo checkpoint có thể xác định.
4. **Đợi backfill hoàn tất trước khi replay sự kiện có thể ghi đè cùng document**, trừ khi có cơ chế versioning/sequence bảo vệ thứ tự.
5. Replay các event sau `W0` theo thứ tự nghiệp vụ vào v2, xử lý create/update/delete và idempotency.
6. Khi consumer bắt kịp, tạo một write fence ngắn hoặc cơ chế chốt watermark `W1`; chờ request in-flight và drain toàn bộ event đến `W1`.
7. Kiểm tra v2, chuyển alias và chuyển writer sang target mới.
8. Tiếp tục consumer theo vị trí mới, giám sát backlog và sai lệch.

**Vì sao cần đợi backfill trước khi replay?** Nếu replay một update mới trước, sau đó reindex cũ mới ghi document snapshot cũ vào cùng ID, dữ liệu mới có thể bị ghi đè. Có thể giải quyết bằng external version/sequence được thiết kế phù hợp, nhưng nếu không có cơ chế đó, thứ tự backfill rồi catch-up dễ kiểm soát hơn.

Outbox/CDC cần giữ cả **delete event**. Nếu chỉ replay insert/update mà bỏ tombstone/xóa, document đã bị xóa ở nguồn có thể xuất hiện lại trong v2.

### 11.3. Chiến lược C: dual-write trực tiếp

Ứng dụng có thể ghi đồng thời v1 và v2 trong thời gian chuyển đổi. Cách này nghe có vẻ đơn giản nhưng tạo các tình huống:

- Ghi v1 thành công, ghi v2 thất bại.
- Ghi v2 thành công, ghi v1 thất bại.
- Retry tạo dữ liệu không đồng nhất hoặc ghi sai thứ tự.
- Một request timeout khiến không biết index nào đã nhận thao tác.
- Khi cutover, writer cũ vẫn có thể tiếp tục ghi v1.

Nếu dùng dual-write, cần outbox/retry, idempotency, version ordering, metrics đối chiếu và cách sửa sai. **Không coi hai request ghi độc lập là một transaction phân tán.** Trong nhiều hệ thống, outbox/CDC với một nguồn sự kiện có thứ tự là cách kiểm soát rõ hơn.

### 11.4. Những gì phải có trong event để catch-up an toàn?

Một event phục vụ migration nên có đủ thông tin để tái tạo thao tác:

| Trường | Mục đích |
|---|---|
| Entity ID / Elasticsearch ID | Xác định document cần upsert hoặc delete |
| Tenant/routing | Định tuyến đúng shard ở index đích |
| Event type | Phân biệt create/update/delete |
| Entity version hoặc sequence | Phát hiện event cũ, xử lý sai thứ tự |
| Payload hoặc khả năng đọc snapshot nguồn | Tạo projection theo schema v2 |
| Event ID | Khử trùng lặp khi retry |
| Timestamp / commit position | Theo dõi watermark và độ trễ |

Không dùng timestamp ứng dụng làm thứ tự tuyệt đối nếu nhiều producer có clock lệch. Ưu tiên sequence/commit position do nguồn dữ liệu có thẩm quyền cấp.

## 12. Chọn chiến lược khi reindex gặp lỗi

### 12.1. Version conflict

Nếu destination có document cùng ID và reindex dùng thao tác ghi có thể thay thế, kết quả phụ thuộc cấu hình version/op_type và trạng thái đích. Có thể dùng:

```http
POST /_reindex?conflicts=proceed
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "op_type": "create"
  }
}
```

`conflicts=proceed` yêu cầu tiếp tục khi gặp version conflict thay vì dừng ở conflict đầu tiên. Nó không bỏ qua tất cả loại lỗi mapping hoặc lỗi vận hành khác, cũng không biến dữ liệu đích thành đúng. Phải đọc `version_conflicts`, `failures` và đối chiếu các ID bị ảnh hưởng.

### 12.2. Mapping/parsing failure

Ví dụ nguồn có field `price` chứa chuỗi không hợp lệ, nhưng mapping đích yêu cầu kiểu số. Reindex có thể ghi các document khác thành công trong khi document lỗi được đưa vào `failures`.

Cách xử lý:

1. Xác định field và document ID từ lỗi.
2. Kiểm tra dữ liệu nguồn và mapping đích.
3. Quyết định sửa dữ liệu ở source, transform bằng script/pipeline hoặc đưa document vào quarantine.
4. Chạy lại có kiểm soát cho tập document lỗi.
5. Không chuyển alias nếu các lỗi ảnh hưởng dữ liệu quan trọng chưa được giải quyết hoặc được chấp nhận rõ ràng.

### 12.3. Disk watermark và shard allocation

Reindex làm tăng dữ liệu đích, segment merge và replica recovery. Khi đĩa gần ngưỡng, Elasticsearch có thể ngừng phân bổ shard hoặc từ chối ghi. Cần theo dõi:

- Dung lượng source và dest, disk available theo node.
- `_cat/allocation` và `_cat/shards`.
- Indexing pressure, thread pool, merge/refresh, heap, CPU và I/O.
- Replica unassigned, relocation và recovery.
- Search P95/P99 của index production đang phục vụ.

Nếu đích bị `yellow` do thiếu replica, không được coi là đạt yêu cầu chịu lỗi chỉ vì primary đã nhận dữ liệu.

### 12.4. Retry không phải lúc nào cũng an toàn

Nếu tác vụ bị timeout ở client, server có thể vẫn tiếp tục chạy; kiểm tra task trước khi khởi chạy một lần nữa. Nếu reindex bị hủy, đích có thể chứa một phần dữ liệu.

Khi retry, chọn rõ:

- Tiếp tục theo chiến lược kiểm tra/đối chiếu ID.
- Dùng `op_type=create` để tránh ghi đè document đích đã có, rồi xử lý conflict.
- Hoặc xóa index đích chưa dùng và tạo mới sạch nếu điều kiện vận hành cho phép.

Không lặp toàn bộ request mù quáng trong khi đích đang nhận dữ liệu live.

## 13. Điều tiết tải và tối ưu thời gian reindex

Reindex là workload kết hợp search ở nguồn và bulk indexing ở đích. Nó có thể tranh chấp CPU, disk I/O, heap, network, cache và thread pool với hệ thống đang phục vụ người dùng.

### 13.1. Cân nhắc settings của destination trong giai đoạn bulk

Với một migration có thể tái tạo lại từ nguồn, đôi khi có thể tạm thời:

- Giảm replica hoặc đặt `number_of_replicas=0` trong giai đoạn bulk để giảm chi phí replication.
- Đặt `refresh_interval=-1` để giảm refresh định kỳ khi không cần tìm kiếm đích trong lúc nạp.
- Dùng `requests_per_second` và `slices` vừa phải.
- Sau khi bulk hoàn tất, khôi phục replica/refresh theo mục tiêu production, chờ allocation/recovery và refresh trước validation.

Ví dụ tạm đặt refresh:

```http
PUT /catalog-products-v2/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Sau khi nạp xong:

```http
PUT /catalog-products-v2/_settings
{
  "index": {
    "refresh_interval": "5s"
  }
}
```

Nếu đã giảm replica, phải khôi phục đúng số lượng trước cutover và đợi shard được phân bổ theo SLO. Việc giảm replica làm mất dư địa chịu lỗi trong giai đoạn đó; chỉ thực hiện khi đã hiểu rủi ro, có thể tái tạo dữ liệu và có giám sát. Không thay settings trên source index production chỉ để tăng tốc reindex nếu chưa đánh giá tác động đến truy vấn đang chạy.

### 13.2. Tối ưu theo metrics

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Reindex chậm, CPU thấp | Có thể bị giới hạn I/O, network, throttle hoặc batch quá nhỏ |
| CPU/heap cao, search production chậm | Giảm slices/tốc độ, chuyển thời gian chạy, xem script và mapping |
| Bulk retries tăng | Node đang từ chối ghi hoặc có áp lực indexing; giảm tốc độ |
| Disk tăng nhanh | Kiểm tra dung lượng copy, replica, segment merge, headroom |
| Nhiều shard nhỏ | Xem lại primary count và số index; không tạo quá nhiều shard cho đích |
| Search v2 chưa thấy document | Kiểm tra refresh, task completion, query, mapping và analyzer |
| Một node đầy đĩa trước các node khác | Kiểm tra shard skew, tier, allocation awareness và kích thước shard |

### 13.3. Không benchmark chỉ bằng thời gian task

Thời gian reindex ngắn không đồng nghĩa index mới tốt. Phải đo thêm:

- Chất lượng search và thứ tự top-k.
- Search latency P50/P95/P99 dưới tải tương đương production.
- Indexing throughput và độ trễ catch-up.
- Số shard, kích thước shard và dung lượng đĩa.
- Tình trạng replica và thời gian recovery.
- Tính đầy đủ dữ liệu sau các sự kiện update/delete.
- Chi phí vận hành trong giai đoạn chạy song song hai index.

## 14. Kiểm chứng dữ liệu và hành vi trước cutover

### 14.1. Kiểm tra task hoàn tất và lỗi

Đảm bảo tác vụ đã hoàn tất, `timed_out=false`, `failures=[]` hoặc mọi lỗi đã được phân loại/giải quyết. Nếu dùng async, kiểm tra task response cuối cùng thay vì chỉ response khởi tạo.

### 14.2. Đối chiếu document count

```http
GET /catalog-products-v1/_count
```

```http
GET /catalog-products-v2/_count
```

Nếu migration toàn bộ và không có filter/delete/transform loại document, số lượng thường cần tương đương. Tuy nhiên, **count bằng nhau không chứng minh cùng tập ID hoặc cùng nội dung**. Nếu có filter, script loại document hoặc dữ liệu nguồn thay đổi, phải xác định count mong đợi theo quy tắc migration.

### 14.3. Kiểm tra ID và nội dung mẫu

Đọc cùng một tập ID ở hai index:

```http
GET /catalog-products-v1/_doc/P001
```

```http
GET /catalog-products-v2/_doc/P001
```

Đối chiếu:

- Field được giữ, đổi tên, bỏ hoặc chuyển đổi đúng.
- Giá trị null, field vắng mặt và field rỗng.
- ID, routing, parent-child và quan hệ document.
- Timestamp/version nghiệp vụ và trạng thái delete.
- Field số có đơn vị, precision và giới hạn đúng.

Với tập dữ liệu lớn, tạo danh sách ID mẫu theo nhóm (tenant, category, dữ liệu mới/cũ, field hiếm, document lớn) hoặc dùng job kiểm tra checksum/so sánh có kiểm soát. Không chỉ lấy vài document dễ đọc.

### 14.4. Kiểm tra mapping và field capabilities

```http
GET /catalog-products-v2/_mapping
```

Nếu so sánh nhiều index hoặc alias:

```http
GET /catalog-products-v*/_field_caps?fields=name,brand,category,price_minor,updated_at
```

Field capabilities giúp phát hiện cùng một field có kiểu không tương thích giữa các index. Đây là điều đặc biệt quan trọng nếu alias có thể trỏ tới nhiều index trong giai đoạn chuyển đổi.

### 14.5. Kiểm tra analyzer và truy vấn thật

```http
POST /catalog-products-v2/_analyze
{
  "field": "name",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh"
  ]
}
```

Chạy bộ query gold set trên v1 và v2:

- Query có dấu và không dấu.
- Từ khóa hiếm, tên thương hiệu và mã sản phẩm.
- `match_phrase`, synonym, typo tolerance hoặc autocomplete nếu có.
- Filter theo giá, category, trạng thái.
- Sort, aggregation và pagination.
- Query kết hợp text + vector nếu index có vector fields.

Đánh giá precision/recall, MRR/nDCG hoặc tiêu chí relevance do sản phẩm đặt ra. Một analyzer mới có thể tăng số hit nhưng giảm độ chính xác.

### 14.6. Kiểm tra Search API response và cluster

Không chỉ kiểm tra HTTP 200. Với search, xem `timed_out` và `_shards.failed`; với index health, xem primary/replica allocation.

```http
GET /_cluster/health/catalog-products-v2?level=shards
```

```http
GET /_cat/shards/catalog-products-v2?v&h=index,shard,prirep,state,docs,store,node
```

```http
GET /_cat/indices/catalog-products-v1,catalog-products-v2?v&h=index,health,status,pri,rep,docs.count,store.size,pri.store.size
```

Chỉ chuyển alias khi index đích đáp ứng yêu cầu về dữ liệu, chất lượng, hiệu năng, bảo mật và availability.

## 15. Chuyển alias và cutover

### 15.1. Vì sao ứng dụng nên dùng alias?

Thay vì hardcode `catalog-products-v1` trong mọi repository, service dùng:

```text
catalog-products-read  -> catalog-products-v1
catalog-products-write -> catalog-products-v1
```

Khi v2 sẵn sàng, alias được chuyển sang index vật lý mới. Ứng dụng giữ nguyên tên logic nếu client/repository được cấu hình theo alias.

Nếu lab chưa có alias, khởi tạo chúng trên v1 trước khi thực hành cutover:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

### 15.2. Chuyển alias trong một thao tác

Giả sử hai alias hiện đang trỏ tới v1. Sau khi đã bắt kịp dữ liệu và chốt write fence, chuyển cả read và write alias:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Các action alias trong request được áp dụng như một cập nhật metadata nguyên tử. Điều này tránh trạng thái alias bị tách rời giữa từng action trong cùng request. Nhưng nó **không biến việc đồng bộ dữ liệu v1/v2, request đang bay hoặc transaction PostgreSQL thành một transaction phân tán**.

Nếu alias hiện chưa tồn tại, có thể dùng các action `add` tương ứng; không gửi action `remove` cho một alias chưa được gán. Trước cutover, đọc trạng thái alias thực tế để xây dựng request chính xác.

### 15.3. Kiểm tra sau cutover

```http
GET /_alias/catalog-products-read
```

```http
GET /_alias/catalog-products-write
```

```http
GET /catalog-products-read/_search
{
  "query": {
    "match": {
      "name": "dien thoai"
    }
  }
}
```

Kiểm tra cả request ghi vào write alias trên document thử nghiệm hoặc quy trình canary được kiểm soát. Theo dõi traffic, lỗi mapping, search P95/P99, Bulk rejection, consumer lag và sai lệch document.

### 15.4. Đọc alias trỏ nhiều index

Trong một số hệ thống, read alias có thể trỏ đồng thời v1 và v2 để so sánh hoặc phục vụ chuyển đổi từng phần. Cần lưu ý:

- Cùng `_id` xuất hiện ở hai index vẫn có thể trở thành **hai hit khác nhau** trong search.
- `_score` của hai index có thể khó so sánh trực tiếp do analyzer, thống kê term và số shard khác nhau.
- Aggregation/count có thể đếm trùng.
- Field mapping xung đột có thể làm sort/aggregation thất bại hoặc hành vi không nhất quán.
- Write alias cần một write index rõ ràng nếu trỏ nhiều index.

Để đánh giá v2, thường an toàn hơn khi chạy **shadow query trực tiếp trên index đích** hoặc dùng môi trường so sánh riêng, rồi giữ read alias trỏ một index đã được chấp nhận.

## 16. Rollback phải tính đến dữ liệu ghi sau cutover

Rollback không đơn giản là chuyển alias trở lại v1. Sau cutover, nếu ứng dụng ghi vào v2, v1 có thể thiếu các thay đổi mới. Chuyển alias về v1 ngay có thể làm mất những cập nhật đã nhận trong v2.

Một kế hoạch rollback cần xác định:

1. Ngưỡng nào kích hoạt rollback (lỗi mapping, lỗi search, latency, dữ liệu thiếu, lỗi nghiệp vụ).
2. Writer có thể dừng trong bao lâu để đồng bộ ngược hoặc khôi phục v1.
3. Event log/outbox có thể phát lại thay đổi sau cutover vào v1 không.
4. Có version/sequence để tránh ghi đè bản mới bằng bản cũ không.
5. Alias sẽ chuyển lại khi v1 đã bắt kịp checkpoint nào.
6. Index v2 và log migration được giữ lại bao lâu để điều tra.

Nếu v2 chỉ được dùng read-only trong giai đoạn canary và mọi ghi vẫn được phản ánh từ source vào cả hai index qua pipeline có kiểm soát, rollback có thể đơn giản hơn. Nếu v2 đã trở thành nơi ghi duy nhất, cần **đồng bộ ngược hoặc tái tạo v1** trước khi chuyển lại.

Không xóa v1 ngay sau khi alias chuyển. Giữ index cũ trong khoảng thời gian xác minh theo retention/capacity, đồng thời kiểm soát quyền ghi để tránh ứng dụng tiếp tục cập nhật nhầm index vật lý cũ.

## 17. Tích hợp với Java và Spring Boot

### 17.1. Tách migration khỏi request nghiệp vụ

Reindex là một công việc quản trị/triển khai, thường chạy qua pipeline migration hoặc một worker có quyền riêng. Không nên để mỗi request người dùng tự kiểm tra mapping và tạo index.

Một cấu trúc hợp lý:

```mermaid
flowchart TD
    DEPLOY["Deployment / Migration Job"] --> CREATE["Create index v2 + mapping"]
    CREATE --> REINDEX["Start reindex task"]
    REINDEX --> VERIFY["Validate data and search"]
    VERIFY --> FENCE["Catch-up + write fence"]
    FENCE --> ALIAS["Atomic alias switch"]
    ALIAS --> APP["Spring Boot reads/writes aliases"]
    DB[("PostgreSQL / Outbox")] --> CATCH["CDC catch-up worker"]
    CATCH --> VERIFY
```

Ứng dụng chỉ cần biết alias ổn định và schema document đang dùng. Migration job quản lý index version, task, checkpoint, validation và cutover.

### 17.2. Ví dụ Java API Client khởi chạy reindex

Ví dụ sử dụng **Elasticsearch Java API Client** theo kiểu builder. Tên method/overload cần đối chiếu phiên bản client trong dự án:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ReindexResponse;

import java.io.IOException;

public class CatalogReindexJob {
    private final ElasticsearchClient client;

    public CatalogReindexJob(ElasticsearchClient client) {
        this.client = client;
    }

    public ReindexResponse reindexCatalog() throws IOException {
        return client.reindex(r -> r
            .source(s -> s
                .index("catalog-products-v1")
                .size(500)
            )
            .dest(d -> d
                .index("catalog-products-v2")
                .routing("keep")
            )
        );
    }
}
```

Đây là lời gọi đồng bộ minh họa. Với index lớn, ưu tiên API bất đồng bộ/REST task hoặc orchestration phù hợp để không giữ request ứng dụng quá lâu. Cần phân loại exception, theo dõi task, timeout, quyền truy cập và xử lý partial failures.

### 17.3. Dùng alias trong repository/service

Repository hoặc gateway nên dùng tên alias:

```java
public final class CatalogIndexNames {
    public static final String READ = "catalog-products-read";
    public static final String WRITE = "catalog-products-write";

    private CatalogIndexNames() {}
}
```

Tên index vật lý v1/v2 nằm trong migration config, không rải trong code nghiệp vụ. Nếu Spring Data Elasticsearch dùng annotation index name cố định, cần kiểm tra khả năng cấu hình động hoặc sử dụng ElasticsearchOperations/Java API Client với alias theo thiết kế dự án.

### 17.4. Tương thích document model

Nếu v2 đổi `price` thành `price_minor` hoặc `name` thành `display_name`, ứng dụng cần:

- Cập nhật DTO/serializer theo schema mới.
- Kiểm tra các query builder dùng đúng field.
- Cập nhật sort, aggregation, highlighting và source filtering.
- Cập nhật indexer/CDC projection để các document mới có cấu trúc v2.
- Có version/schema compatibility nếu các service triển khai không đồng thời.

Không chỉ chuyển alias trong Elasticsearch rồi cho rằng mọi ứng dụng đã tương thích với field mới.

## 18. Checklist vận hành trước khi cho phép cutover

### Nguồn và đích

- [ ] Đúng index nguồn vật lý; không nhầm alias trỏ nhiều index.
- [ ] `_source` có đủ dữ liệu để dựng document đích.
- [ ] Index đích đã tạo tường minh với mapping, analyzer, shard, replica và settings đúng.
- [ ] Plugin analyzer cần thiết có trên các node liên quan.
- [ ] Routing, `_id`, join/nested và quan hệ document được bảo toàn hoặc chuyển đổi có chủ đích.
- [ ] Có đủ disk/headroom cho hai index và quá trình merge/recovery.

### Reindex task

- [ ] Task hoàn tất; không chỉ khởi tạo thành công.
- [ ] `timed_out=false` hoặc đã giải thích rõ.
- [ ] `failures` rỗng hoặc tất cả lỗi đã được xử lý/đánh giá chấp nhận.
- [ ] `version_conflicts` được giải quyết; không dùng `conflicts=proceed` để che lỗi.
- [ ] Đã xác định reindex có filter/script/pipeline hay không.
- [ ] Đã theo dõi tốc độ, throttle, retry và tài nguyên cluster.

### Đồng bộ dữ liệu

- [ ] Có watermark/sequence cho thay đổi phát sinh sau backfill.
- [ ] Có create, update **và delete** event.
- [ ] Catch-up được xử lý theo thứ tự hoặc có version/idempotency.
- [ ] Đã chốt write fence/checkpoint cuối và drain request in-flight.
- [ ] Không có writer cũ tiếp tục ghi v1 sau khi alias chuyển mà không được đồng bộ.

### Validation và cutover

- [ ] Đã đối chiếu count, ID và nội dung theo tập dữ liệu đại diện.
- [ ] Analyzer và gold query đạt tiêu chí precision/recall/relevance.
- [ ] Query, aggregation, sort, pagination và vector search đã kiểm thử.
- [ ] Không có shard failure/timeout bất thường.
- [ ] P95/P99, throughput và cluster health đáp ứng SLO.
- [ ] Read/write alias được kiểm tra trước và sau cutover.
- [ ] Có rollback plan bao gồm dữ liệu ghi sau cutover.

## 19. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chạy reindex trước khi tạo mapping đích | Dynamic mapping tạo kiểu sai hoặc field mới không được index đúng | Tạo và kiểm tra destination mapping/settings trước |
| Nghĩ reindex tự copy analyzer/settings/alias | Đích thiếu cấu hình hoặc dùng analyzer mặc định | Khai báo settings, mapping và alias riêng |
| Dùng reindex như đồng bộ liên tục | Mất create/update/delete phát sinh sau snapshot | Outbox/CDC, catch-up và write fence |
| Chỉ kiểm tra HTTP 200 | Bỏ qua failures, version conflicts hoặc timeout | Đọc toàn bộ task/response |
| Chuyển alias ngay khi task khởi chạy | Ứng dụng đọc index đích chưa đầy đủ | Chờ task hoàn tất và validation đạt |
| Không giữ custom routing | GET/update/search hoặc parent-child không tìm đúng document | Dùng routing keep hoặc chiến lược routing mới có kiểm chứng |
| Reindex lại vào đích live mà không kiểm soát | Ghi đè document mới bằng snapshot cũ | Index đích sạch hoặc op_type/version policy rõ ràng |
| Bỏ qua delete event | Document đã xóa xuất hiện lại ở đích | Catch-up có tombstone/delete |
| Dùng script chuyển tiền qua float | Sai số/làm tròn không minh bạch | Decimal/BigDecimal theo đơn vị nhỏ nhất |
| Dùng `conflicts=proceed` rồi bỏ qua số conflict | Đích thiếu hoặc cũ document | Đối chiếu ID và xử lý từng conflict |
| Giảm replica/refresh mà quên khôi phục | Đích thiếu redundancy hoặc freshness sau cutover | Ghi lại settings ban đầu, kiểm tra sau bulk |
| Đọc alias trỏ đồng thời hai index mà không deduplicate | Hit và aggregation bị đếm trùng | Shadow query hoặc xử lý version/dedup rõ ràng |
| Rollback alias nhưng không đồng bộ ngược | Mất cập nhật đã ghi vào v2 | Replay event/rebuild v1 tới checkpoint |
| Xóa v1 ngay sau cutover | Mất đường rollback và bằng chứng điều tra | Giữ index cũ theo thời hạn xác minh/retention |
| Không cập nhật ứng dụng theo mapping mới | Query, sort hoặc DTO lỗi sau cutover | Test tích hợp client với schema v2 |

## 20. Bài tập thực hành

### Bài 1 — Tạo index v2 với analyzer mới

Tạo `catalog-lab-v1` với analyzer chỉ `standard + lowercase`. Tạo `catalog-lab-v2` với analyzer có thêm `asciifolding` và multi-field keyword. Nạp cùng một tập document, chạy `_analyze` trên query có dấu/không dấu, sau đó reindex v1 sang v2.

Ghi lại mapping/settings và giải thích vì sao tạo analyzer mới trong v2 chưa làm document v1 thay đổi.

### Bài 2 — Reindex có transform

Nguồn có field `legacy_label` và `name`; đích chỉ có `display_name`. Viết Painless script trong reindex để đổi tên field và xóa field cũ. Kiểm tra document thiếu `name`, `name=null` và document có object lồng nhau.

### Bài 3 — Chạy reindex bất đồng bộ

Tạo index thử nghiệm đủ lớn, chạy `_reindex?wait_for_completion=false&slices=auto`. Theo dõi task, đọc `created`, `failures`, `version_conflicts` và thử điều tiết bằng `_rethrottle`. Giải thích khi nào nên giảm tốc độ và khi nào có thể tăng.

### Bài 4 — Thiết kế catch-up khi dữ liệu đang thay đổi

Giả sử reindex mất 45 phút, trong lúc đó ứng dụng tạo 5.000 document, cập nhật 20.000 document và xóa 500 document. Thiết kế outbox/CDC với watermark W0/W1, thứ tự replay, idempotency, write fence và tiêu chí cho phép chuyển alias.

### Bài 5 — Bảo toàn routing

Nguồn có `_routing=tenant_id` và destination khai báo `_routing.required=true`. Chạy reindex với `routing: "keep"`. Thử document nguồn không có routing và quan sát lỗi. Đề xuất cách xử lý khi muốn thay routing policy sang `tenant_id + project_id`.

### Bài 6 — Kiểm tra chất lượng trước cutover

Tạo bộ 30 query gold set gồm từ khóa có dấu/không dấu, phrase, brand, category, price range và sort. Chạy trên v1/v2, so sánh top-10, Precision@10, zero-result rate và P95. Đặt ngưỡng chấp nhận và điều kiện rollback.

### Bài 7 — Phân tích lỗi reindex

Giả lập các tình huống: mapping conflict, disk watermark, version conflict, task bị cancel, timeout phía client và source index không còn tồn tại. Với mỗi trường hợp, xác định response/task field cần đọc, trạng thái đích và phương án retry an toàn.

### Bài 8 — Migration từ Spring Boot

Thiết kế migration job tạo v2, chạy reindex, catch-up event, validate và chuyển alias. Nêu cách tách cấu hình index name khỏi repository, cập nhật DTO/query builder và bảo đảm service cũ không tiếp tục ghi index v1.

### Bài 9 — Kế hoạch rollback

Sau cutover, v2 nhận 10.000 update mới nhưng analyzer mới làm giảm Precision@10 ở nhóm truy vấn quan trọng. Hãy xây dựng rollback plan: dừng/fence write, đồng bộ dữ liệu ngược hoặc dựng lại v1 từ nguồn, kiểm tra checkpoint, chuyển alias và xác minh không mất cập nhật.

## 21. Kiến thức cần ghi nhớ

Reindex sang index mới là một **quy trình migration dữ liệu và hành vi tìm kiếm**, không chỉ là một API copy document:

1. **Tạo index đích trước:** mapping, analyzer, settings, shard/replica, template và alias phải được thiết kế tường minh.
2. **Backfill bằng `_reindex`:** hiểu query filter, script, pipeline, routing, batch, slicing, throttle và task result.
3. **Đồng bộ thay đổi mới:** reindex không tail create/update/delete; dùng write fence hoặc outbox/CDC catch-up với watermark và thứ tự sự kiện.
4. **Kiểm chứng nhiều lớp:** task failures, count, ID, source, mapping, analyzer, relevance, aggregation, latency và shard health.
5. **Cutover qua alias:** thao tác alias có thể nguyên tử ở metadata, nhưng không thay thế đồng bộ dữ liệu và xử lý request đang bay.
6. **Rollback có dữ liệu:** nếu v2 đã nhận ghi mới, phải đồng bộ ngược hoặc dựng lại v1 trước khi chuyển alias.

Trong ứng dụng Java/Spring Boot, giữ tên alias ổn định trong lớp truy cập dữ liệu, quản lý schema version bằng migration job và coi source of truth/CDC là nền tảng cho tính nhất quán. Khi làm đúng các bước này, nhóm có thể thay mapping hoặc analyzer, cải thiện search và mở rộng index mà vẫn kiểm soát được rủi ro vận hành.
