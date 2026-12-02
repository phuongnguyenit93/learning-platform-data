# Tiến hóa mô hình tài liệu mà vẫn duy trì khả năng tìm kiếm

## 1. Bối cảnh và mục tiêu

Một ứng dụng dùng Elasticsearch có thể khởi đầu với chức năng tìm kiếm tên sản phẩm, sau đó cần tìm tiếng Việt không dấu, lọc theo danh mục, sắp xếp theo giá, tìm chính xác theo biến thể màu/kích thước hoặc bổ sung quyền xem theo tenant. Mỗi thay đổi như vậy có thể đụng tới **hình dạng document**, **mapping**, **analyzer**, **cách nạp dữ liệu** và **Query DSL**.

Khó khăn không chỉ nằm ở việc tạo schema mới: trong khi index đang phục vụ truy vấn, dữ liệu liên tục được thêm, sửa và xóa. Nếu chuyển index không có quy trình, người dùng có thể thấy kết quả rỗng, thiếu bản ghi vừa cập nhật, nhận nhầm kết quả bị ẩn hoặc gặp aggregation sai.

Bài thuộc chương **Mô hình tài liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module giới thiệu lập chỉ mục và tìm kiếm toàn văn với mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search; cùng thực hành shard, hiệu năng, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Tại đây chúng ta tập trung vào quy trình **tiến hóa mô hình dữ liệu mà vẫn duy trì khả năng tìm kiếm**.

Sau bài học, người học có thể:

1. Phân loại thay đổi bổ sung và phá vỡ tương thích của document/mapping.
2. Chọn giữa cập nhật mapping tại chỗ, index lại các document cũ hoặc tạo index phiên bản mới.
3. Thiết kế read alias/write alias và kế hoạch backfill + catch-up dữ liệu.
4. Giải thích vì sao một lần `_reindex` hoặc đổi alias chưa đủ với dữ liệu đang ghi liên tục.
5. Đo khả năng tìm kiếm trước/sau qua tập ID, query, facet, sort, relevance và latency.
6. Thực hiện lab REST API có kiểm soát rồi xây kế hoạch cutover/rollback cho production.

> Các lệnh trong bài dành cho **cluster thực hành**. Với production, phải bổ sung quy tắc bảo đảm dữ liệu, theo dõi pipeline, phân quyền, lưu trữ/sao lưu và điều phối writer. Việc HTTP request thành công không tự chứng minh migration đã hoàn tất.

## 2. Mô hình tài liệu gồm nhiều lớp

Một document Elasticsearch có thể phản ánh bảng quan hệ ở nguồn, nhưng thường được **denormalize** để tối ưu việc đọc và tìm kiếm. Mỗi lớp có vòng đời khác nhau:

| Lớp | Ví dụ thay đổi | Hệ quả có thể thấy |
|---|---|---|
| **Nguồn chuẩn** | Product bổ sung biến thể hoặc thay đổi trạng thái công khai | Logic dựng search document phải đổi |
| **JSON document** | Thêm `brand`, đổi đơn vị `price`, thêm `variants[]` | Backend và pipeline nạp dữ liệu phải hỗ trợ |
| **Mapping** | `category` đổi `text` sang `keyword` | Thay điều kiện filter, sort và aggregation |
| **Analyzer** | Lowercase, bỏ dấu, tách từ tiếng Việt, synonym | Tập term và relevance thay đổi |
| **Document granularity** | Một product thành một document cho mỗi variant | Grouping, phân trang và kết quả thay đổi |
| **Routing/shard** | Routing theo tenant thay vì ID | Đường ghi, GET, update, delete và search phải thống nhất |
| **Search API** | Dùng field mới, thêm facet hoặc semantic search | Hợp đồng query và response phải tiến hóa |
| **Bảo mật** | Quyền truy cập theo tenant/ACL | Search không được làm lộ dữ liệu cũ hoặc mới |

Có ba dạng tương thích cần đánh giá độc lập:

- **Tương thích dữ liệu:** Có chuyển dữ liệu nguồn cũ thành schema mới mà không mất ý nghĩa không? Đổi float sang long hoặc đổi đơn vị tiền cần quy tắc xác định.
- **Tương thích API/truy vấn:** Client cũ còn dùng đúng tên field, kiểu dữ liệu, Query DSL và cấu trúc response không?
- **Tương thích chất lượng tìm kiếm:** Tập hit, xếp hạng, tiếng Việt, facet, sort và p95 latency còn đạt nhu cầu sản phẩm không?

Một migration có thể không lỗi 4xx/5xx nhưng vẫn thất bại nếu query tìm đúng sản phẩm trước đây giờ trả sai thứ tự hoặc không tìm thấy.

### 2.1. Chọn ranh giới document ngay từ đầu

Ví dụ search document của một sản phẩm:

~~~json
{
  "product_id": "P-101",
  "name": "Máy xay cà phê mini",
  "brand": "Demo Coffee",
  "category": "coffee-maker",
  "price_vnd": 950000,
  "is_active": true,
  "updated_at": "2026-11-29T08:00:00Z"
}
~~~

Đây có thể là bản sao đọc từ database có product, brand, category, inventory và variant riêng. Khi brand đổi tên, một thuộc tính được denormalize có thể buộc cập nhật nhiều document. Khi giá đổi, search index có thể trễ so với database giao dịch. Vì vậy, phải định nghĩa rõ **system of record**, nơi tạo schema mới và cách tái lập index.

Nếu Elasticsearch chỉ là search read model, nên có nguồn dữ liệu và event/change log đủ tin cậy để xây lại document. Nếu Elasticsearch là nguồn chính, yêu cầu backup, restore, đồng bộ và quản lý phiên bản càng phải được thiết kế rõ.

### 2.2. Chuyển object array sang nested là thay đổi ngữ nghĩa

Giả sử:

~~~json
{
  "product_id": "P-102",
  "variants": [
    { "color": "red", "size": "S" },
    { "color": "blue", "size": "L" }
  ]
}
~~~

Với `variants` là mảng `object` thông thường, khi query nhiều trường con, điều kiện có thể khớp **chéo hai phần tử**: `color=red` từ phần tử đầu và `size=L` từ phần tử sau. Nếu nghiệp vụ đòi cả hai điều kiện đúng trên **cùng một biến thể**, cần cân nhắc `nested`:

~~~json
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" }
        }
      }
    }
  }
}
~~~

Truy vấn:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "red" } },
            { "term": { "variants.size": "L" } }
          ]
        }
      }
    }
  }
}
~~~

Document ví dụ không có biến thể “red, L”, nên query nested không khớp. Chuyển object sang nested thường đòi **mapping mới và reindex**, đồng thời thay Query DSL. Nested có chi phí lưu trữ/truy vấn và giới hạn số đối tượng, nên còn có phương án mỗi variant một document search; phải chọn theo mô hình đọc thực tế.

## 3. Phân loại thay đổi mapping

### 3.1. Thay đổi bổ sung thường triển khai được trên index hiện có

Giả sử mapping ban đầu có `product_id`, `name` và `price_vnd`. Muốn thêm `brand_id` kiểu keyword:

~~~http
PUT /products_v1/_mapping
{
  "properties": {
    "brand_id": { "type": "keyword" }
  }
}
~~~

Từ thời điểm đó, document mới/cập nhật có thể chứa `brand_id`. Nhưng việc cập nhật mapping **không tự thêm dữ liệu** cho document cũ. Nếu nguồn cũ không có brand_id, vẫn phải backfill. Nếu đã có dữ liệu trong `_source` nhưng chưa được lập chỉ mục theo field mới, có thể phải index lại document để tạo cấu trúc tương ứng.

Tương tự, thêm multi-field `name.raw` vào `name` đã tồn tại có thể được phép, nhưng document cũ cần được index lại để subfield keyword chứa dữ liệu; `_update_by_query` là một lựa chọn khi mapping hiện tại hỗ trợ và yêu cầu thay đổi không đòi đổi kiểu field gốc.

### 3.2. Thay đổi phá vỡ tương thích thường cần index mới

Ví dụ:

- Đổi `category` từ `text` sang `keyword`.
- Đổi `price_text` là string thành số nguyên có đơn vị xác định.
- Đổi analyzer dùng lúc **index** để xử lý dấu tiếng Việt hoặc từ đồng nghĩa.
- Đổi `variants` từ object thành nested.
- Đổi routing key từ document ID sang tenant hoặc thay cấu trúc primary shard.
- Chuyển mô hình “mỗi sản phẩm một document” sang “mỗi variant một document”.
- Thêm vector/chunk index theo một quy trình embedding và truy xuất mới.

Đa số những thay đổi trên **không thể thực hiện bằng cách sửa trực tiếp kiểu mapping của field đã index**. Ngay cả thiết lập có thể thay đổi, document cũ không tự được phân tích/lập chỉ mục lại; cần kiểm chứng tác động với phiên bản Elasticsearch cụ thể.

| Thay đổi | Hướng xử lý khởi đầu | Điều cần kiểm tra |
|---|---|---|
| Thêm field `brand_id` | Put Mapping + backfill khi cần | Tài liệu cũ thiếu field, response/API |
| Thêm `name.raw` | Thêm multi-field + index lại document cũ | Sort/aggregation chỉ thấy document đã cập nhật |
| `category: text` → `keyword` | Tạo v2 + reindex | Truy vấn `term`, facet, mapping cũ/mới |
| Đổi index-time analyzer | Tạo v2 + reindex | Token, relevance, chi phí indexing |
| `object` → `nested` | Thiết kế v2 + reindex | Nested Query, grouping, giới hạn nested |
| Đổi routing/shard layout | Index mới với quy tắc mới | GET/update/delete/search có cùng routing |
| Đổi field trong nguồn nghiệp vụ | Schema transform + dữ liệu chuyển tiếp | Client cũ, null/missing/default, version |

**Không dùng dynamic mapping như migration mechanism**: suy kiểu từ document đầu tiên có thể dẫn tới mapping conflict và field explosion. Với dữ liệu quan trọng, khai báo chủ động hoặc kiểm soát dynamic templates rồi kiểm thử trên dữ liệu thật.

### 3.3. Những giải pháp tương thích tạm thời

Khi backend/client chưa chuyển đồng loạt:

- **API versioning hoặc feature flag:** query builder chọn field và response phù hợp schema v1/v2.
- **Đọc song song tên cũ/mới:** trong thời gian chuyển tiếp, với semantics được định nghĩa rõ.
- **Field alias trong mapping:** hỗ trợ tên trường thay thế cho một số thao tác đọc/truy vấn, có giới hạn và không tạo dữ liệu hay đồng nghĩa với rename field khi ghi.
- **Runtime field:** có thể tính giá trị trong lúc truy vấn để tạm tương thích, nhưng có chi phí hiệu năng và giới hạn tương ứng.
- **Cấu trúc dữ liệu kép có kiểm soát:** chỉ giữ khi thật cần và có thời điểm dừng cụ thể.

Không nên biến lớp compatibility thành nơi chứa vô hạn ngoại lệ. Mục tiêu là có một schema mới rõ ràng và một kế hoạch loại bỏ đường cũ sau khi được kiểm chứng.


## 4. Kiến trúc thay đổi: nguồn chuẩn, index phiên bản và alias

### 4.1. Tách tên logic khỏi index vật lý

Thay vì để client gọi trực tiếp `products_v1` ở mọi nơi, tạo hai tên logic:

~~~text
products_read   -> products_v1
products_write  -> products_v1
~~~

Sau khi v2 sẵn sàng, chuyển thành:

~~~text
products_read   -> products_v2
products_write  -> products_v2
~~~

Read alias và write alias tách biệt giúp điều phối nguồn đọc và đích ghi rõ ràng. Khi một **index alias** tham chiếu nhiều index, cần xác định một target ghi bằng `is_write_index` nếu cần ghi qua alias. Một read alias trỏ nhiều phiên bản có thể gây duplicate hit và xung đột field type; chỉ làm vậy khi có chủ đích và kiểm chứng.

**Alias chỉ đổi tên đích; không chuyển dữ liệu.** Đổi alias sang v2 rỗng nghĩa là người dùng nhận kết quả rỗng dù lệnh `POST /_aliases` thành công. Một request cập nhật alias có thể gom remove/add để thay metadata atomically, nhưng không tạo transaction xuyên dữ liệu, worker và các request đang chạy.

### 4.2. Luồng dữ liệu khi song song hai phiên bản

~~~mermaid
flowchart LR
    SRC[("Nguồn chuẩn<br/>PostgreSQL, event log...")] -->|"Backfill"| V2[("products_v2")]
    SRC -->|"Outbox/CDC"| W2["Consumer transform v2"]
    W2 --> V2
    SRC -->|"Pipeline hiện tại"| W1["Consumer transform v1"]
    W1 --> V1[("products_v1")]
    API["Search API"] --> A["Alias products_read"]
    A -->|"Trước cutover"| V1
    A -.->|"Sau cutover"| V2
    TEST["Đối soát + golden queries"] --> V1
    TEST --> V2
~~~

Trong mô hình này, database hoặc event log đóng vai trò nguồn dữ liệu có thẩm quyền, còn Elasticsearch là **search read model** có thể tái tạo. Hệ thống có thể dùng outbox, CDC hoặc một cơ chế thay đổi khác phù hợp. Điều cần đạt là mọi thay đổi được commit tại nguồn đều có đường đến v2 và có thể phục hồi khi worker lỗi.

Nếu Elasticsearch chính là system of record, không thể mặc định có nguồn khác để reindex; cần thiết kế snapshot, restore, lịch sử thay đổi và phục hồi riêng.

### 4.3. Vì sao chỉ chạy một lần `_reindex` chưa đủ?

Giả sử:

~~~text
10:00  Bắt đầu copy dữ liệu v1 -> v2
10:01  Nguồn chuẩn ghi P-101 giá mới, pipeline cập nhật v1
10:02  Batch cũ từ v1 ghi P-101 giá trước cập nhật vào v2
10:03  products_read chuyển sang v2
~~~

Nếu không có bước **catch-up**, người dùng có thể thấy giá cũ. Tệ hơn, nếu event mới đã vào v2 mà batch backfill cũ đến sau, dữ liệu có thể bị ghi **lùi phiên bản**.

Những nguyên tắc quan trọng:

1. **Document ID ổn định** dựa trên khóa nghiệp vụ, tránh duplicate khi retry.
2. **Phiên bản nguồn tăng đơn điệu**, cho phép từ chối cập nhật cũ nếu có cơ chế kiểm tra.
3. **Xử lý delete/tombstone** để một UPSERT cũ không hồi sinh document vừa bị xóa.
4. **Checkpoint/watermark** để xác định mốc đã backfill và tiêu thụ hết các sự kiện liên quan.
5. **Idempotency và retry** vì message/event có thể được giao nhiều lần hoặc đến sai thứ tự.
6. **Đối soát** count, IDs, giá trị quan trọng và version; không chỉ nhìn HTTP success.

`_seq_no` và `_primary_term` là thông tin optimistic concurrency trong Elasticsearch. Chúng không tự đóng vai trò version nghiệp vụ ổn định khi chuyển qua nhiều index. Nếu dùng external versioning hoặc script kiểm tra version, phải kiểm chứng cả UPSERT, retry và DELETE.

### 4.4. Quy tắc routing và shard có phải được chuyển cùng schema không?

Có. Nếu v1 index theo `_id` còn v2 dùng custom routing theo `tenant_id`, document cần được index vào shard theo quy tắc v2. Không thể chỉ gắn `search_routing` cho alias rồi kỳ vọng các document hiện có tự chuyển shard.

Phải cập nhật:

- Pipeline ghi/backfill sử dụng routing đúng.
- GET, update và delete theo ID truyền routing phù hợp.
- Search qua alias có/không routing theo nhu cầu tìm kiếm.
- Quyền truy cập tenant và kiểm tra field tenant đáng tin cậy.

Routing chọn shard, **không phải cơ chế kiểm tra quyền theo field**; nhiều tenant có thể chia sẻ shard do hash. Thay đổi shard layout/routing cần benchmark fan-out, hot shard, cân bằng tải và tốc độ phục hồi.

## 5. Bảo vệ hợp đồng tìm kiếm

### 5.1. Mapping khác nghĩa là Query DSL có thể phải đổi

Ví dụ v1 có `category: text`, analyzer có thể sinh các term `coffee` và `maker` từ `"coffee-maker"`. Với v2 `category: keyword`, trường này lưu giá trị chính xác `"coffee-maker"`.

**Query v1** có thể dùng:

~~~json
{
  "query": {
    "match": {
      "category": "coffee-maker"
    }
  }
}
~~~

**Query v2** để lọc đúng danh mục:

~~~json
{
  "query": {
    "term": {
      "category": "coffee-maker"
    }
  }
}
~~~

Nếu API client đã gắn cứng `category.keyword` ở v1 nhưng v2 chỉ có `category` keyword, việc chuyển alias không tự sửa tên field. Aggregation hoặc sort có thể lỗi, thiếu bucket hoặc trả sai dữ liệu.

Vì vậy, giữ schema/search API contract phải là một phần của release. Nên tập trung query builder ở backend/Java service và cho phép bật v2 theo cấu hình hoặc feature flag để có rollback về hành vi cũ khi cần.

### 5.2. Search qua cả v1 và v2 có thể gây lỗi

Khi một read alias đồng thời tham chiếu hai index:

- Một sản phẩm xuất hiện ở cả v1 và v2 có thể trở thành **hai hit**, vì cùng `_id` ở hai index khác nhau vẫn là hai document.
- `category` có type khác nhau (text/keyword) có thể gây lỗi hoặc khác semantics khi sort/aggregation.
- `name.raw` chỉ tồn tại ở v2, khiến document v1 không tham gia sort/facet như mong đợi.
- Relevance scoring phụ thuộc term statistics, analyzer và dữ liệu từng shard/index.
- Filter hoặc quyền tenant gắn qua alias cần được cấu hình đầy đủ trên từng index association.

Có thể kiểm tra loại field bằng Field Capabilities API:

~~~http
GET /products_v1,products_v2/_field_caps?fields=category,name.raw
~~~

API cho biết field capabilities của từng type trên các index, nhưng không chứng minh mọi query đều tương thích. Với **schema migration cùng tập product**, thường hợp lý hơn khi read alias chỉ trỏ **một phiên bản đủ dữ liệu** tại một thời điểm, trừ khi đã có cơ chế deduplicate và thống nhất schema.

### 5.3. Đánh giá analyzer và relevance như một thay đổi sản phẩm

Đổi analyzer tiếng Việt, normalization, synonym, n-gram hoặc thêm vector search đều có thể thay thứ tự kết quả, số hit và tài nguyên cần dùng. Nên chuẩn bị tập query đại diện:

| Nhóm query | Điều cần kiểm tra |
|---|---|
| Có dấu và không dấu | `cà phê` / `ca phe` |
| Tên nhiều từ | `máy xay cà phê`, phrase/proximity |
| Mã định danh | SKU/ID phải khớp chính xác |
| Thương hiệu và từ đồng nghĩa | Tránh false positives ngoài mong muốn |
| Filter cùng full-text | Danh mục, giá, trạng thái công khai, tenant |
| Facet/sort | Bucket và thứ tự đúng nghiệp vụ |
| Relevance | Precision@k, NDCG/MRR trên query có nhãn khi phù hợp |
| Latency | p50/p95/p99 ở tải và dữ liệu đại diện |

Một query mới trả nhiều hit hơn chưa chắc tốt hơn. Migration phải bảo vệ **trải nghiệm tìm kiếm** chứ không chỉ bảo đảm hệ thống còn trả HTTP 200.

## 6. Lab REST: thay model từ v1 sang v2

Lab xây index mới với dữ liệu mẫu, dừng ghi trong lúc reindex và cutover để minh họa cơ chế. Trên production có ghi liên tục, xem quy trình ở mục 7–8.

Các lệnh dùng cú pháp **Kibana Dev Tools Console**, cần quyền quản lý index/alias, ghi và tìm kiếm. Chỉ chạy trong môi trường lab với tên index và alias chưa dùng.

### 6.1. Tạo index v1

Ở v1, `name` và `category` đều là `text`; `name` chưa có subfield cho sort. Sử dụng `dynamic: strict` để việc ghi field không có trong schema được báo rõ:

~~~http
PUT /products_v1
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "text" },
      "price_vnd": { "type": "long" },
      "is_active": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

### 6.2. Tạo read/write alias trước khi ghi

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products_v1",
        "alias": "products_read",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "products_v1",
        "alias": "products_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

`is_write_index` được khai báo tường minh. Với một alias trỏ một index, Elasticsearch có một số mặc định cho write target, nhưng chủ đích đọc/ghi nên được ghi rõ để dễ bảo trì. Thuộc tính này **không thay phân quyền bảo mật**.

### 6.3. Nạp ba document qua write alias

~~~http
PUT /products_write/_doc/P-101?refresh=wait_for
{
  "product_id": "P-101",
  "name": "Máy xay cà phê mini",
  "category": "coffee-maker",
  "price_vnd": 950000,
  "is_active": true,
  "updated_at": "2026-11-29T08:00:00Z"
}
~~~

~~~http
PUT /products_write/_doc/P-102?refresh=wait_for
{
  "product_id": "P-102",
  "name": "Cà phê rang mộc",
  "category": "coffee-beans",
  "price_vnd": 180000,
  "is_active": true,
  "updated_at": "2026-11-29T08:10:00Z"
}
~~~

~~~http
PUT /products_write/_doc/P-103?refresh=wait_for
{
  "product_id": "P-103",
  "name": "Máy pha cà phê tự động",
  "category": "coffee-maker",
  "price_vnd": 2450000,
  "is_active": false,
  "updated_at": "2026-11-29T08:20:00Z"
}
~~~

`refresh=wait_for` làm bài lab có thể tìm document sau mỗi request. Trên luồng ghi production, cần cân nhắc throughput, batching và refresh policy.

### 6.4. Ghi lại baseline của v1

~~~http
GET /products_read/_search
{
  "_source": ["product_id", "name", "category", "price_vnd"],
  "query": {
    "match": {
      "name": "cà phê"
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
~~~

~~~http
GET /products_v1/_count
~~~

Với dữ liệu lab vừa tạo, count là `3`. Lưu danh sách ID, trường trả về, các query filter và thứ tự kết quả làm baseline. Không dùng `category` kiểu text của v1 để sort/facet như thể đây là keyword có doc values mặc định.

### 6.5. Tạo index v2 với mapping phục vụ search tốt hơn

Mục tiêu v2:

- `category` trở thành `keyword` để filter và aggregation chính xác.
- `name` vẫn là `text`, dùng analyzer minh họa chuyển lowercase và bỏ dấu.
- `name.raw` kiểu `keyword` phục vụ exact match/sort trong giới hạn `ignore_above`.
- Giữ `product_id`, `price_vnd`, `is_active`, `updated_at` để lab tập trung vào thay đổi mapping.

~~~http
PUT /products_v2
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "is_active": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

`standard + lowercase + asciifolding` là **baseline minh họa** cho chuỗi có/không dấu; nó **không thay thế bộ phân tích tiếng Việt chuyên dụng**, cũng không bảo đảm mọi kiểu từ ghép/đồng nghĩa hoạt động đúng. Cần kiểm thử analyzer thực tế trước khi dùng production.

### 6.6. Reindex khi đã dừng ghi trong lab

~~~http
POST /_reindex?refresh=true
{
  "source": { "index": "products_v1" },
  "dest": { "index": "products_v2" }
}
~~~

`_reindex` đọc document từ nguồn rồi index sang đích theo mapping/analyzer mới. Nó **không tự copy mapping/settings/alias**; chúng ta đã tạo v2 trước.

Kiểm tra response gồm `total`, `created`, `updated`, `version_conflicts`, `failures`. Không che xung đột bằng `conflicts=proceed` mà không thu thập và xử lý chúng. Với dữ liệu lớn, có thể chạy theo lô/slices, theo dõi task và tài nguyên phù hợp.

~~~http
GET /products_v2/_count
~~~

Kỳ vọng count bằng `3`. Tuy nhiên, **count bằng nhau chưa chứng minh mọi dữ liệu đã đúng**: phải đối chiếu ID, field, version, bản ghi đã xóa và query quan trọng.


### 6.7. Kiểm tra ngữ nghĩa truy vấn trên v2

**Lọc chính xác danh mục:**

~~~http
GET /products_v2/_search
{
  "_source": ["product_id", "name", "category"],
  "query": {
    "term": {
      "category": "coffee-maker"
    }
  }
}
~~~

Kỳ vọng có `P-101` và `P-103`. Nếu bạn thử `term` nguyên chuỗi `coffee-maker` trên v1, với `category: text` và analyzer mặc định, kết quả có thể không như mong đợi vì `coffee-maker` có thể bị tách thành `coffee` và `maker`. Sự khác biệt này xuất phát từ mapping/analyzer, không phải mất document trong source.

**Aggregation theo danh mục:**

~~~http
GET /products_v2/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
~~~

Kỳ vọng bucket `coffee-maker` có 2 document, `coffee-beans` có 1. Với dữ liệu phân tán lớn, cần quan sát giới hạn của terms aggregation và độ chính xác của bucket; ví dụ nhỏ chỉ minh họa cách dùng mapping.

**Sort theo tên chính xác:**

~~~http
GET /products_v2/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "name.raw": "asc" }
  ]
}
~~~

`name.raw` sort theo thứ tự keyword, **không nhất thiết** theo quy tắc collation của ngôn ngữ tiếng Việt. Nếu cần sắp xếp đúng theo locale, nên đánh giá một sort key/normalizer phù hợp.

**Tìm không dấu:**

~~~http
GET /products_v2/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match": {
      "name": "ca phe"
    }
  }
}
~~~

Hãy kiểm tra các sản phẩm liên quan “cà phê”, thử thêm query dài/ngắn và xem token với `_analyze`. Không mặc định rằng tìm được nhiều hit hơn là chất lượng tốt hơn: có thể xuất hiện false positives.

**Kiểm tra field capability v1/v2:**

~~~http
GET /products_v1,products_v2/_field_caps?fields=category,name.raw
~~~

Ở v1 `category` là text, v2 là keyword; `name.raw` chỉ có ở v2. Kiểm tra này cho thấy lý do không nên vô tình gộp v1/v2 vào cùng alias rồi dùng chung aggregation/sort.

### 6.8. Chuyển cả read/write alias trong một request

**Tiền đề cho lab:** mọi lệnh ghi đã dừng trước reindex, v2 đã chứa đủ dữ liệu, không có worker nào đang tiếp tục ghi v1. Với các tiền đề đó, chuyển hai alias:

~~~http
POST /_aliases
{
  "actions": [
    { "remove": { "index": "products_v1", "alias": "products_read" } },
    {
      "add": {
        "index": "products_v2",
        "alias": "products_read",
        "is_write_index": false
      }
    },
    { "remove": { "index": "products_v1", "alias": "products_write" } },
    {
      "add": {
        "index": "products_v2",
        "alias": "products_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Elasticsearch áp dụng thay đổi alias metadata từ request này như một thao tác cập nhật nguyên tử khi được chấp nhận. Tuy vậy, **không có transaction toàn cục** nào bảo đảm các job đang chạy, hàng đợi hoặc request in-flight đã dùng đúng schema mới.

Xác minh:

~~~http
GET /_alias/products_read
~~~

~~~http
GET /_alias/products_write
~~~

~~~http
GET /products_read/_search
{
  "query": {
    "term": {
      "category": "coffee-maker"
    }
  }
}
~~~

Kỳ vọng `P-101` và `P-103`. Chú ý phản hồi của `_aliases`, thông báo lỗi của từng action (nếu có) và metadata thực tế trước khi đánh dấu migration thành công.

### 6.9. Ghi mới sau cutover

~~~http
PUT /products_write/_doc/P-104?refresh=wait_for
{
  "product_id": "P-104",
  "name": "Bình giữ nhiệt cà phê",
  "category": "accessory",
  "price_vnd": 230000,
  "is_active": true,
  "updated_at": "2026-11-29T09:00:00Z"
}
~~~

~~~http
GET /products_read/_search
{
  "query": {
    "term": {
      "product_id": "P-104"
    }
  }
}
~~~

Kỳ vọng thấy P-104 từ v2. Vì writer v1 đã dừng trong bài lab, v1 không tự nhận P-104. **Nếu đổi alias về v1 lúc này, P-104 có thể biến mất khỏi kết quả tìm kiếm** cho tới khi có cơ chế đồng bộ/khôi phục.

### 6.10. Lab kết thúc khi nào?

Khi đã chứng minh được:

- Ở v1, `category` được phân tích toàn văn; ở v2, nó phục vụ filter/facet chính xác.
- `name.raw` chỉ có giá trị ở v2 vì v2 đã index lại document.
- Cả hai alias trỏ tới v2 sau cutover, trong khi URL phía ứng dụng không đổi.
- P-104 được ghi và tìm qua alias mới.
- V1 vẫn tồn tại như dữ liệu tham khảo/điểm rollback trong môi trường lab, chưa bị xóa.

Trong môi trường production, cần quy trình bắt kịp thay đổi nguồn, kiểm soát quyền, snapshot và rollback riêng trước khi đạt những điều kiện tương tự.

## 7. Production: migration khi dữ liệu vẫn liên tục thay đổi

### 7.1. Luồng backfill + CDC/outbox tham khảo

Một trình tự có thể áp dụng khi có database làm nguồn chuẩn:

1. **Chuẩn bị schema v2:** mapping, analyzer, routing, index settings, template và pipeline transform được phiên bản hóa.
2. **Xác lập checkpoint nguồn:** có cách liên kết ảnh chụp dữ liệu ban đầu với luồng sự kiện liên tục, bảo đảm không bỏ khoảng trống.
3. **Backfill v2:** đọc dữ liệu nguồn theo lô có checkpoint và dùng ID ổn định; theo dõi thất bại từng bản ghi.
4. **Consume thay đổi mới:** outbox/CDC ghi UPSERT/DELETE theo schema v2; retry/idempotency/ordering phù hợp.
5. **Chống ghi lùi:** backfill và consumer có version nguồn hoặc quy tắc đọc lại trạng thái mới nhất; xử lý event xóa và retry đến muộn.
6. **Đối soát đến watermark:** xác nhận những thay đổi đã commit trước checkpoint mong muốn đều đến v2.
7. **Shadow search:** thử cùng bộ query trên v1 và v2 mà không dùng v2 để trả lời người dùng; kiểm tra hit, relevance, facet, sort, quyền và latency.
8. **Chuyển hướng đọc/ghi:** điều phối điểm cắt và mọi worker theo quy tắc đã thiết kế; nếu cần, dùng pause ghi ngắn hoặc fencing để loại bỏ in-flight không kiểm soát.
9. **Giám sát sau cutover:** đo lag, lỗi query, lỗi index, số hit trống, lỗi quyền, tài nguyên và khả năng rollback.
10. **Loại bỏ v1 có kiểm soát:** chỉ sau khi cửa sổ rollback, đối soát và chính sách lưu giữ cho phép.

`_reindex` đọc từ một index Elasticsearch hiện có, nhưng nếu index ấy đã chậm so với database nguồn, một lần `_reindex` không bù được phần thiếu. Cần làm rõ nguồn dữ liệu nào quyết định trạng thái đúng cuối cùng.

### 7.2. Idempotency, version và delete

Xem một ví dụ:

~~~text
P-101:
  version 104 -> price_vnd=950000
  version 105 -> price_vnd=920000

Consumer đã ghi version 105 vào v2.
Batch backfill version 104 đến sau.
~~~

Nếu batch backfill ghi đè vô điều kiện, document v2 bị lùi giá về 950000. Thiết kế cần từ chối phiên bản cũ hoặc bảo đảm bản sao cuối phản ánh trạng thái nguồn mới nhất. Các lựa chọn có thể gồm external versioning có kỷ luật, script kiểm tra `source_version`, checkpoint/serialization theo thực thể hoặc đọc lại source. Cần kiểm thử hành vi **DELETE** vì bản ghi đã xóa có thể bị UPSERT cũ hồi sinh nếu thiếu tombstone/version.

Sử dụng `_id` ổn định giúp tránh nhiều document cho cùng một thực thể, nhưng **không tự giải quyết thứ tự sự kiện**. Đồng thời, `_seq_no` và `_primary_term` trong mỗi index là cơ chế concurrency của Elasticsearch, không tự thay thế version nghiệp vụ được chia sẻ giữa hai phiên bản index.

### 7.3. Dual-write trực tiếp không phải transaction nguyên tử

Nếu ứng dụng gửi tuần tự:

~~~text
Write products_v1 -> OK
Write products_v2 -> timeout
~~~

hai index có thể lệch dù lệnh tại database/source đã thành công. Đảo thứ tự cũng không khắc phục vấn đề cơ bản. Nếu sử dụng dual-write, cần retry có giới hạn, idempotency, version, hàng đợi xử lý lỗi và đối soát; một outbox được ghi cùng giao dịch nguồn hoặc CDC phù hợp thường giúp phát sự kiện có thể khôi phục đáng tin cậy hơn.

Không cần giữ cả hai writer mãi mãi. Càng kéo dài giai đoạn kép, càng tốn dung lượng, pipeline, replica, CPU, monitoring và tăng nguy cơ nhầm đích ghi.

### 7.4. Cutover nên có tiêu chí rõ ràng

Trước khi đổi alias, cần trả lời chính xác:

- Phiên bản v2 đã index dữ liệu nguồn tới **checkpoint nào**?
- Mọi thay đổi sau checkpoint sẽ được chuyển tới index nào?
- Ai sở hữu write alias và khi nào worker cũ ngừng ghi?
- Request đang in-flight sử dụng tên alias được resolve lúc nào?
- Client đã hỗ trợ field/mapping v2 chưa?
- Có thể chuyển read alias trước hay sau write path theo kế hoạch riêng không?
- Khi rollback mà v2 đã có ghi mới, cách bù dữ liệu cho v1 là gì?

Với hệ thống tải lớn, có thể cần **fencing token**, checkpoint của consumer, thủ tục handshake hoặc khoảng pause ghi ngắn để tạo ranh giới nhất quán. Một lệnh cập nhật alias chỉ giải quyết phần cấu hình metadata.

## 8. Kiểm thử khả năng tìm kiếm trong quá trình tiến hóa

### 8.1. Kiểm chứng dữ liệu

| Hạng mục | Ví dụ điều cần xác minh |
|---|---|
| Document IDs | Tập ID sống và số bản ghi bị thiếu/trùng |
| Nội dung thiết yếu | ID, giá, trạng thái, chủ sở hữu, ngày cập nhật, version |
| Delete | Document đã xóa không hồi sinh sau retry/backfill |
| Null/missing | Field mới thiếu giá trị có semantics rõ ràng |
| Mapping | Type, analyzer, nested, `doc_values`, `ignore_above` |
| Routing | GET/search/update/delete sử dụng routing phù hợp |
| Quyền | Tenant và tài liệu ẩn không xuất hiện trái phép |
| Event lag | Có metric từ lúc commit nguồn tới lúc search thấy thay đổi |

**Count bằng nhau là điều kiện cần rất yếu.** V2 có thể thiếu một ID và thừa một ID khác. Với thuộc tính cần đối soát chính xác, có thể so theo khóa hoặc checksum có ý nghĩa, ghi lại bản ghi không tương thích để sửa và replay.

### 8.2. Bộ golden queries

Bộ kiểm thử chất lượng nên phản ánh mục đích sản phẩm:

~~~text
Q1: "ca phe"                  -> tìm sản phẩm có dấu liên quan
Q2: "máy xay cà phê"          -> sản phẩm phù hợp đứng trong top-k
Q3: category=coffee-maker     -> lọc chính xác danh mục
Q4: is_active=true            -> không trả sản phẩm đã ẩn
Q5: sort=price_vnd asc        -> sắp đúng giá trị số
Q6: aggregation by category   -> bucket phản ánh dữ liệu hợp lệ
Q7: tenant=other              -> không lộ dữ liệu trái quyền
Q8: variant=red+L             -> không khớp chéo object nếu dùng nested
~~~

Đánh giá recall, precision@k, NDCG@k/MRR khi có nhãn, đồng thời theo dõi tỷ lệ query rỗng, lỗi tìm kiếm, lượng facet và latency. Không bắt buộc v2 có đúng thứ tự như v1 nếu yêu cầu thay đổi analyzer nhằm cải thiện relevance, nhưng mọi khác biệt quan trọng phải được giải thích hoặc phê duyệt theo mục tiêu sản phẩm.

### 8.3. Shadow search

Trước cutover, backend có thể gửi một phần truy vấn tới v2 và so sánh với v1 mà không đưa kết quả v2 cho người dùng:

~~~mermaid
flowchart LR
    USER["Truy vấn người dùng"] --> API["Search API"]
    API --> V1["v1: trả kết quả cho user"]
    API -.-> V2["v2: shadow query"]
    V1 --> CMP["So sánh hits, rank, facet, latency"]
    V2 --> CMP
    CMP --> R["Báo cáo khác biệt"]
~~~

Cần giới hạn tải, log an toàn dữ liệu, chuẩn hóa query theo schema v2 và biết rằng chỉ khác `_score` không phải lúc nào cũng là lỗi. Shadow search có thể giúp bắt lỗi phân quyền, sai mapping, thiếu document hoặc tăng latency trước khi chuyển mọi traffic.

### 8.4. Sau cutover cần SLO và cảnh báo

Ví dụ nhóm chỉ số:

- **Indexing lag / drift:** chênh lệch thời gian/cấu trúc giữa source và index.
- **Search errors:** timeout, shard failure, mapping conflict hoặc bad query.
- **p95/p99 latency:** theo loại query và tải đại diện.
- **Zero-result rate:** tăng bất thường có thể báo lỗi analyzer/field.
- **Relevance:** đánh giá offline và tín hiệu sản phẩm theo phương pháp phù hợp.
- **Tính đúng đắn:** dữ liệu tenant, trạng thái công khai, giá, delete đã được áp dụng.
- **Vận hành:** segment/merge, CPU, heap, disk, shard recovery và chi phí snapshot.

Đặt ngưỡng từ yêu cầu thực tế của dịch vụ, không lấy một con số chung cho mọi cluster.

## 9. Bảo mật, sao lưu và rollback

### 9.1. Trong migration có nhiều bản sao dữ liệu

Khi tồn tại v1/v2, dữ liệu có thể nằm đồng thời trong các index, snapshot, hàng đợi sự kiện, log lỗi và dataset kiểm thử. Phải xác định quyền truy cập, retention, xóa dữ liệu và kiểm soát thông tin nhạy cảm ở từng nơi.

Filtered alias hoặc `_source` filtering không thay kiểm soát quyền. Một filtered alias không tự bảo vệ mọi API đọc theo ID; nếu client được quyền gọi index gốc, có thể có các đường truy cập ngoài điều kiện filter của alias. Tầng ứng dụng và quyền Elasticsearch cần phù hợp với tenant/ACL.

### 9.2. Snapshot không đồng nghĩa đã đồng bộ nguồn

Snapshot giúp lưu trạng thái index để phục hồi theo cấu hình; nó **không** tự chứng minh rằng trạng thái index v2 đã theo kịp nguồn giao dịch, cũng không chuyển mapping cũ thành schema mới. Với migration quan trọng, nên có snapshot theo chính sách và diễn tập restore, đồng thời giữ phương án tái tạo index từ nguồn chuẩn.

Nếu Elasticsearch là hệ thống lưu trữ chính, phải thiết kế cụ thể mất dữ liệu chấp nhận được, khả năng phục hồi, cập nhật đồng thời và version ngoài scope tìm kiếm đơn thuần.

### 9.3. Rollback sau khi v2 đã nhận ghi mới

Giả sử chuyển sang v2 lúc 10:00, v2 nhận P-104 lúc 10:01 và v1 không nhận event ấy. Đổi `products_read` về v1 lúc 10:05 khiến P-104 vắng mặt.

Rollback cần trả lời:

1. V1 có thể được đồng bộ từ **nguồn chuẩn** tới mốc nào?
2. Nếu dữ liệu mới chỉ có ở v2, có thể tái phát hoặc chuyển ngược bằng cách nào?
3. Query builder cũ có còn tương thích với dữ liệu và quyền hiện hành không?
4. Các writer hiện ở đâu, cần pause/fence thế nào?
5. Khi nào được phép xóa v2 hoặc v1 sau rollback?

**Rollback là kế hoạch dữ liệu và vận hành**, không chỉ một thao tác đổi alias ngược. Nhiều migration đổi schema theo hướng mất thông tin còn phải thiết kế khả năng rollback hai chiều hoặc giới hạn rõ điều kiện đảo ngược.

## 10. Những lỗi thường gặp

**“Thêm mapping là document cũ tự có subfield.”**  
Không đúng. Mapping mô tả cách index giá trị khi document được ghi; dữ liệu đã index cần được cập nhật/reindex nếu muốn tạo subfield mới cho document cũ.

**“Có thể đổi field type và analyzer của index đang chạy theo ý muốn.”**  
Nhiều đặc tính lập chỉ mục không thay được trên field hiện có hoặc không áp dụng ngược; tạo index mới và reindex thường an toàn hơn.

**“Một lần `_reindex` thành công là production đã theo kịp.”**  
Không đúng khi v1/source vẫn nhận thay đổi. Cần checkpoint, stream catch-up, version và đối soát.

**“Cùng số document nghĩa là dữ liệu giống nhau.”**  
Không. Có thể khác tập ID, giá trị, phiên bản, routing, quyền hoặc relevance.

**“Alias swap bảo đảm zero-downtime migration toàn hệ thống.”**  
Chỉ bảo đảm cập nhật metadata alias theo cơ chế API; không tự điều phối writer, event pipeline, in-flight requests hay mapping compatibility.

**“Đưa cả v1 và v2 vào read alias chắc chắn tốt hơn.”**  
Có thể trùng hit, xung đột field types, aggregation sai hoặc ranking lệch.

**“Hai request ghi vào hai index là dual-write nguyên tử.”**  
Không có transaction nguyên tử cho hai thao tác độc lập; phải có cơ chế retry, idempotency và reconciliation.

**“Analyzer v2 nhiều hit hơn thì tốt hơn.”**  
Có thể tăng kết quả sai. Cần tập query có nhãn, thước đo relevance và kiểm thử sản phẩm.

**“Đổi alias về v1 là rollback hoàn chỉnh.”**  
Không đúng nếu v2 đã nhận ghi mới hoặc schema mới không thể chuyển ngược đơn giản.

**“Đã dùng alias thì có thể xóa v1 ngay.”**  
Cần xác minh dữ liệu, quyền, snapshot, thời gian rollback và chính sách lưu trữ trước khi dọn index cũ.

## 11. Bài tập tự kiểm tra

### Bài 1 — Phân loại migration

Với một index đang phục vụ người dùng, hãy phân loại:

1. Thêm `brand_id` kiểu keyword.
2. Đổi `category` từ text sang keyword.
3. Thêm `name.raw` cho 2 triệu document đã index.
4. Đổi `variants` từ object array sang nested.
5. Đổi analyzer phục vụ tiếng Việt.
6. Chuyển routing từ document ID sang tenant ID.

**Gợi ý:** (1) thêm mapping và backfill khi cần; (2), (4), (5), (6) thường tạo index mới/reindex; (3) có thể thêm multi-field nhưng phải index lại document cũ cho subfield. Với routing, kiểm tra tất cả đường ghi/đọc theo ID.

### Bài 2 — Vì sao facet sau cutover rỗng?

v1 có `category: text` và code cũ aggregate `category.keyword`. V2 đổi sang `category: keyword` mà không còn `category.keyword`. Query builder không đổi.

**Đáp án:** Tên field trong query đã không còn tương thích. Backend phải đổi aggregation sang `category` hoặc thiết kế compatibility schema có kiểm chứng. Alias chỉ giữ tên index logic, không tự đổi Query DSL.

### Bài 3 — Ghi lùi dữ liệu

Consumer đã ghi P-101 version 105 vào v2, nhưng batch backfill version 104 đến sau. Hãy chọn quy tắc xử lý.

**Đáp án tham khảo:** không cho update cũ ghi đè version mới; có thể dùng source_version/validation, điều phối thứ tự hoặc đọc lại nguồn chuẩn. Test cả retry và delete.

### Bài 4 — Đề xuất cutover trên hệ thống đang chạy

Thiết kế các bước: tạo v2 → backfill → xử lý CDC/outbox → bắt kịp checkpoint → shadow query → chuyển writer/read alias → giám sát → rollback → dọn v1. Ở mỗi bước, ghi rõ index nhận ghi, nguồn dữ liệu, trạng thái quyền, điểm đồng bộ và cách xử lý request in-flight.

**Tiêu chí đạt:** không mất cập nhật, không hồi sinh document xóa, không rò dữ liệu tenant và có khả năng khôi phục khi v2 đã nhận ghi.

### Bài 5 — Chọn mức granularity của document

Một sản phẩm có nhiều biến thể màu/kích thước; người dùng cần lọc “màu đỏ, size L, còn hàng”. Hãy so sánh:

- Một product document với `variants` kiểu nested.
- Một document cho mỗi variant, kết quả search được group theo product.

**Gợi ý:** nested giữ gắn kết điều kiện trong một document nhưng có chi phí nested/updates; variant-level document thuận tiện lọc từng biến thể nhưng thay đổi grouping và deduplication. Không có lựa chọn đúng cho mọi sản phẩm.

## 12. Checklist trước khi đánh dấu hoàn thành

| Câu hỏi | Điều kiện đạt |
|---|---|
| Nguồn chuẩn và khả năng tái tạo v2 đã được xác định? | Có thể khôi phục dữ liệu và reindex |
| Mapping/analyzer/routing của v2 đã được kiểm thử? | Không có xung đột quan trọng |
| Backfill hoàn tất tới checkpoint xác nhận? | Có metric và danh sách lỗi đã xử lý |
| Event UPSERT/DELETE đang phát sinh được theo kịp? | Có lag, retry, idempotency và version |
| Document ID/phiên bản nguồn có ổn định? | Không nhân đôi hoặc ghi lùi thiếu kiểm soát |
| Query builder tương thích v2? | Regression và golden queries đạt |
| Relevance, facet, sort/filter và tiếng Việt đạt? | Đã đo trên dữ liệu đại diện |
| Quyền tenant/document vẫn đúng? | Không có đường đọc làm lộ dữ liệu |
| Alias read/write trỏ đúng target? | Đã xác minh bằng `_alias` và thực tế ghi/đọc |
| Writer in-flight được điều phối? | Có pause/fencing/checkpoint rõ |
| Có phương án rollback sau ghi mới? | Có nguồn đồng bộ và quy trình kiểm chứng |
| V1 chỉ bị dọn khi đủ điều kiện? | Có snapshot/retention và ngưỡng an toàn |

## 13. Kết luận

Tiến hóa document trong Elasticsearch là một thay đổi kết hợp giữa **mô hình dữ liệu**, **mapping/analyzer**, **pipeline nạp dữ liệu** và **hợp đồng tìm kiếm**. Thêm field có thể đơn giản, nhưng đổi field type, nested, analyzer hoặc routing thường cần index mới và reindex. Nếu không kiểm chứng query và dữ liệu, một bản release “thành công” vẫn có thể làm người dùng không tìm thấy thứ họ cần.

**Index phiên bản + alias** giúp giữ URL ổn định; **backfill + catch-up + versioning** giúp không mất và không ghi lùi dữ liệu; **đối soát + golden queries + shadow search** bảo vệ chất lượng tìm kiếm; **snapshot + rollback có điều phối writer** bảo vệ khả năng khôi phục. Đó là nền tảng để mô hình tài liệu tiến hóa mà hệ thống vẫn phục vụ được người dùng.

## Tài liệu tham khảo

- [Elastic — Explicit mapping và cập nhật mapping](https://www.elastic.co/docs/manage-data/data-store/mapping/explicit-mapping).
- [Elastic — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex).
- [Elastic — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases).
- [Elastic — Update by query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query).
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested).
- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze).
- [Elastic — Field capabilities API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-field-caps).
