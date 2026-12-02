# Component template, composable index template và độ ưu tiên

**Chương:** Index và alias  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Thiết kế cấu hình tạo index trong Elasticsearch bằng component template và composable index template; hiểu quy tắc ghép cấu hình, chọn template theo `priority`, mô phỏng trước khi tạo index và phối hợp với alias trong hệ thống tìm kiếm document.

## 1. Bài toán: tạo nhiều index nhưng vẫn kiểm soát mapping

Một nền tảng bán hàng dùng Elasticsearch để tìm kiếm sản phẩm theo tên, lọc danh mục, sắp xếp giá và phân tích số lượng sản phẩm bằng aggregation. Dữ liệu được đồng bộ từ cơ sở dữ liệu nghiệp vụ. Ban đầu ứng dụng chỉ có index `catalog-demo-000001`. Sau vài tháng, đội phát triển cần tạo `catalog-demo-000002` để đổi analyzer và tái lập chỉ mục, rồi chuyển alias cho ứng dụng Java hoặc Spring Data Elasticsearch truy vấn index mới.

Nếu mỗi lần tạo index đều chép nguyên khối mapping, analyzer, settings và alias vào request thủ công, rất dễ xảy ra sai khác:

- Index mới bị dynamic mapping suy đoán sai kiểu field; `price_cents` có thể không còn tối ưu cho range/aggregation.
- Field `title` có analyzer khác khiến `match`, `multi_match` và relevance scoring thay đổi ngoài dự kiến.
- Index mới thiếu thiết lập replica, refresh hoặc chính sách vòng đời phù hợp.
- Một index khớp nhiều mẫu tên và được áp dụng cấu hình khác với điều người triển khai tưởng.
- Ứng dụng chuyển alias sang index mới nhưng không kiểm tra được mapping và dữ liệu đã sẵn sàng.

Elasticsearch giải quyết phần **quy chuẩn cấu hình index khi tạo mới** bằng hai cấp:

1. **Component template:** khối cấu hình dùng lại được, chứa một phần hoặc toàn bộ settings, mappings, aliases.
2. **Composable index template:** quy tắc gắn với `index_patterns`, tham chiếu component qua `composed_of`, có thể bổ sung cấu hình riêng và dùng `priority` để chọn template thắng khi nhiều mẫu cùng khớp.

Các template này **không tự tạo document**, không tự viết Query DSL và không tự chuyển dữ liệu từ index cũ sang index mới. Chúng xác định cấu hình được áp dụng khi một index hoặc backing index của data stream phù hợp được tạo.

### Kết quả cần đạt

Sau bài học, bạn phải tự trả lời được:

1. Khi nào tạo component template, khi nào tạo composable index template?
2. Tại sao component template không có `index_patterns` và không có `priority`?
3. Nếu một tên index khớp ba index template, template nào được chọn?
4. Settings/mappings/aliases đến từ những tầng nào và tầng nào có quyền ghi đè?
5. Làm sao kiểm tra cấu hình kết quả **trước khi** tạo index thật?
6. Vì sao sửa template không làm mapping của index đã tồn tại tự thay đổi?
7. Alias nào có thể đọc từ nhiều index; khi nào cần một write index được chỉ định rõ?

## 2. Phân biệt ba đối tượng: component, index template và index thật

| Đối tượng | API quản lý | Chức năng | Điều không làm |
|---|---|---|---|
| **Component template** | `/_component_template/{name}` | Đóng gói cấu hình `settings`, `mappings`, `aliases` để tái sử dụng | Không trực tiếp chọn index theo tên; không tự áp dụng khi đứng một mình |
| **Composable index template** | `/_index_template/{name}` | Dùng `index_patterns` chọn nhóm index, `priority` giải quyết chồng lấn, `composed_of` ghép component | Không tạo hoặc chỉnh sửa ngay những index đã có |
| **Concrete index** | `/{index}`, `/{index}/_mapping`, `/{index}/_settings` | Lưu và tìm kiếm document thực tế trên shard/segment Lucene | Không tự nhận mọi thay đổi sau này của template nguồn |

**Component template** giống một bộ cấu hình tái sử dụng; **composable index template** là chính sách xác định khi nào sử dụng những bộ cấu hình đó; **index thật** là tài nguyên được tạo sau khi Elasticsearch đã giải quyết các quy tắc.

~~~mermaid
flowchart LR
    C1["Component: analysis"] --> T["Composable index template"]
    C2["Component: field mapping"] --> T
    C3["Component: shared settings"] --> T
    T --> P["index_patterns + priority"]
    P --> S{"Tên index có khớp không?"}
    S -- "Có, thắng độ ưu tiên" --> I["Concrete index mới"]
    S -- "Không / thua ưu tiên" --> X["Không áp dụng template này"]
    I --> L["Shard + Lucene segments"]
    A["Index alias"] --> I
~~~

Sơ đồ minh họa quan hệ cấu hình; alias có thể được khai báo trong template hoặc thêm/chuyển bằng API riêng. Các component không trở thành shard hay segment.

### Không nhầm với legacy index template

Elasticsearch có API template cũ dạng `/_template/{name}` (legacy). Composable index template là cơ chế hiện đại được khuyến nghị cho triển khai mới. Khi có composable template khớp tên index, nó được ưu tiên sử dụng so với legacy template. Không dựa vào giả định rằng cấu hình của legacy template và composable template sẽ luôn được ghép với nhau.

Nếu dự án còn cấu hình cũ, cần lập kế hoạch chuyển sang component và composable template có kiểm thử thay vì chép các quy tắc cũ một cách máy móc.

## 3. Component template: đóng gói cấu hình dùng chung

Một component template có thể chứa:

- **`template.settings`:** cấu hình index, chẳng hạn analyzer, refresh interval hoặc các thiết lập được phép khai báo tại thời điểm tạo.
- **`template.mappings`:** định nghĩa field, kiểu dữ liệu, analyzer, multi-field, dynamic mapping, v.v.
- **`template.aliases`:** alias được tạo kèm index, có thể có cấu hình filter hoặc routing nếu tính năng phù hợp.
- **`version` và `_meta`:** metadata do nhóm phát triển quản lý để theo dõi cấu hình và chủ sở hữu.

Ví dụ component chỉ quản lý analyzer:

~~~http
PUT /_component_template/ct_catalog_analysis_v1
{
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "Analyzer chung cho tên sản phẩm"
  },
  "template": {
    "settings": {
      "analysis": {
        "analyzer": {
          "catalog_text_v1": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase"]
          }
        }
      }
    }
  }
}
~~~

Ví dụ component quản lý mapping và một settings chung:

~~~http
PUT /_component_template/ct_catalog_fields_v1
{
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "Field phục vụ tìm kiếm và lọc sản phẩm"
  },
  "template": {
    "settings": {
      "index.refresh_interval": "10s"
    },
    "mappings": {
      "properties": {
        "sku": {
          "type": "keyword"
        },
        "title": {
          "type": "text",
          "analyzer": "catalog_text_v1",
          "fields": {
            "raw": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "category": {
          "type": "keyword"
        },
        "price_cents": {
          "type": "long"
        },
        "status": {
          "type": "keyword"
        },
        "updated_at": {
          "type": "date"
        }
      }
    }
  }
}
~~~

Mapping trên có mục đích rõ ràng:

| Field | Kiểu | Nhu cầu |
|---|---|---|
| `sku` | `keyword` | Đối sánh mã chính xác, kết nối với nguồn dữ liệu |
| `title` | `text` | Tìm toàn văn với `match`/`multi_match`, relevance scoring |
| `title.raw` | `keyword` | So khớp/sắp xếp theo giá trị nguyên chuỗi khi thực sự cần |
| `category` | `keyword` | Filter, terms aggregation, facet |
| `price_cents` | `long` | Range, sort và metrics theo đơn vị tiền nhỏ nhất |
| `status` | `keyword` | Chỉ trả sản phẩm đang bán |
| `updated_at` | `date` | Filter theo thời điểm, kiểm tra đồng bộ |

Component `ct_catalog_fields_v1` **tham chiếu analyzer** `catalog_text_v1`, nhưng analyzer lại nằm ở component khác. Điều đó hợp lệ khi một composable index template tham chiếu **đủ cả hai** component ở thời điểm tạo index. Nếu quên component analyzer, việc tạo index có thể thất bại do tên analyzer không tồn tại.

> Chú ý với tiếng Việt: analyzer `standard` + `lowercase` chỉ để demo cú pháp; nó không bảo đảm tách từ ghép, bỏ dấu, đồng nghĩa hay relevance tối ưu cho tiếng Việt. Hãy thử bằng `_analyze` trên dữ liệu thật trước khi triển khai.

### Điều gì xảy ra khi chỉ tạo component?

Chỉ gọi `PUT /_component_template/...` **không** làm các index tên `catalog-demo-*` tự động nhận mapping trên. Component cần được một composable index template tham chiếu bằng `composed_of`. Cũng không phải cứ sửa component là Elasticsearch sẽ cập nhật những concrete index đã tạo từ trước.

Nếu component thay đổi, các index **được tạo mới về sau** thông qua index template tham chiếu nó sẽ dùng cấu hình mới (khi không bị tầng khác ghi đè). Vì vậy với thay đổi quan trọng, nên cân nhắc version hóa component để kiểm soát triển khai.

## 4. Composable index template: ghép component và chọn nhóm index

Để index có tên `catalog-demo-*` sử dụng hai component trên, tạo một composable index template:

~~~http
PUT /_index_template/it_catalog_demo_main_v1
{
  "index_patterns": ["catalog-demo-*"],
  "priority": 501,
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "Index tìm kiếm sản phẩm cho bài lab"
  },
  "composed_of": [
    "ct_catalog_analysis_v1",
    "ct_catalog_fields_v1"
  ],
  "template": {
    "settings": {
      "index.number_of_shards": 1,
      "index.number_of_replicas": 0,
      "index.refresh_interval": "2s"
    },
    "aliases": {
      "catalog-demo-all": {}
    }
  }
}
~~~

Giải thích từng trường:

| Trường | Ý nghĩa | Lỗi thường gặp |
|---|---|---|
| `index_patterns` | Danh sách mẫu tên index áp dụng; hỗ trợ ký tự đại diện theo cú pháp Elasticsearch | Mẫu quá rộng làm cấu hình đè lên index của ứng dụng khác |
| `priority` | Quyết định composable index template nào thắng khi nhiều template cùng khớp | Tưởng priority lớn hơn nghĩa là các template thấp hơn vẫn được trộn |
| `composed_of` | Các **tên component template** được ghép theo thứ tự | Tham chiếu component chưa tồn tại hoặc bỏ sót analyzer |
| `template.settings` | Settings riêng cho index được tạo | Ghi đè giá trị component mà không chủ ý |
| `template.mappings` | Mapping riêng của index template nếu cần | Ghi đè field có cùng tên và kiểu không tương thích |
| `template.aliases` | Alias tự thêm vào index được tạo bởi template | Dùng alias cho nhiều index làm nơi ghi mà không chọn write index |
| `version` | Số phiên bản quản trị tùy chọn | Nhầm với version của Elasticsearch hoặc cơ chế upgrade tự động |
| `_meta` | Thông tin mô tả tùy chọn | Cho rằng metadata thay đổi cách Elasticsearch chạy query |

Trong bài lab, `index.number_of_replicas: 0` và một primary shard giúp chạy trên môi trường đơn node. **Đây không phải khuyến nghị production**; replica/shard phải được tính theo dung lượng, tính sẵn sàng, tốc độ ingest và nhu cầu tìm kiếm.

### Alias trong template được áp dụng ra sao?

`catalog-demo-all` sẽ được khai báo khi mỗi index phù hợp được tạo từ template. Nếu tạo `catalog-demo-000001` và `catalog-demo-000002`, alias này có thể trỏ đến **cả hai index**. Điều đó phù hợp với một số nhu cầu đọc tổng hợp, nhưng có thể gây duplicate hit nếu hai index cùng lưu bản sao sản phẩm.

Với chiến lược reindex và chuyển phiên bản, thường cần **alias đọc hiện hành** riêng, ví dụ `catalog-demo-current`, và chuyển nó có kiểm soát qua `/_aliases` sau khi index mới đã sẵn sàng. Nếu alias trỏ nhiều index và ứng dụng muốn ghi qua alias, phải thiết kế `is_write_index` phù hợp; không mặc định một alias đa index cho phép ghi an toàn.

## 5. Hai cấp thứ tự ưu tiên: chọn index template và hợp nhất component

Đây là phần quan trọng nhất của bài học. Có **hai bài toán độc lập**:

1. Chọn **một composable index template thắng** trong số những template có `index_patterns` khớp tên index. Quy tắc quyết định chính là `priority`.
2. Trong template thắng, **ghép các component được tham chiếu** rồi áp dụng cấu hình tại `template` của index template và cấu hình tường minh trong request tạo index.

### 5.1. Khi nhiều composable index template cùng khớp

Giả sử cluster có:

| Index template | `index_patterns` | `priority` |
|---|---|---:|
| `it_catalog_general` | `catalog-*` | 100 |
| `it_catalog_demo` | `catalog-demo-*` | 300 |
| `it_catalog_demo_2026` | `catalog-demo-2026-*` | 501 |

Khi tạo `catalog-demo-2026-000001`, **cả ba mẫu đều khớp**, nhưng `it_catalog_demo_2026` thắng vì có priority lớn nhất.

Những điểm cần nhớ:

- **Template thấp priority không tự trộn vào template thắng.** Nếu cần cấu hình chung, hãy tách chúng thành component template và tham chiếu từ các index template liên quan.
- **Độ dài hoặc độ đặc hiệu của pattern không tự quyết định thắng thua.** Một pattern rộng hơn vẫn có thể thắng nếu priority cao hơn.
- **Component template không có priority dùng để cạnh tranh pattern.** Thứ tự của component do `composed_of` quyết định sau khi đã chọn index template.
- Nếu không khai báo `priority`, index template dùng giá trị mặc định tương ứng của Elasticsearch (thường là `0`).
- Các composable index template có mẫu chồng lấn và cùng priority có thể bị Elasticsearch từ chối để tránh chọn template mơ hồ. Nên thiết kế mức priority khác nhau và kiểm tra bằng API mô phỏng.

~~~mermaid
flowchart TD
    N["Tạo index catalog-demo-2026-000001"] --> F["Tìm composable templates có pattern khớp"]
    F --> C{"Có nhiều template?"}
    C -- Không --> W["Dùng template khớp"]
    C -- Có --> P["Chọn template có priority cao nhất"]
    P --> W
    W --> M["Merge component templates trong composed_of"]
    M --> O["Áp dụng settings/mappings/aliases từ index template"]
    O --> E["Áp dụng cấu hình tường minh trong create-index request"]
    E --> I["Tạo concrete index"]
~~~

Trình tự trên mô tả các tầng cấu hình. Nếu không có composable template khớp, Elasticsearch mới xét các cơ chế còn lại phù hợp (bao gồm legacy template nếu còn dùng và các mặc định), chứ không có bước “ghép mọi composable template đang khớp”.

### 5.2. Thứ tự ghi đè cấu hình khi đã chọn template

Hãy xét cùng một key `index.refresh_interval` được khai báo ở nhiều nơi.

| Nguồn | Giá trị trong ví dụ | Thứ tự xét |
|---|---|---|
| Component thứ nhất | `5s` | Mức component |
| Component thứ hai, đứng sau trong `composed_of` | `10s` | Có thể ghi đè cấu hình trùng của component trước |
| `template.settings` của composable index template | `2s` | Ghi đè cấu hình trùng từ component |
| Settings được nêu trực tiếp khi `PUT /{index}` | `7s` | Ghi đè thiết lập template tương ứng cho index vừa tạo |

Tóm lại, trong các cấu hình tương ứng: **component sau > component trước; index template > component; create-index request > index template**.

Tuy nhiên, không nên nghĩ Elasticsearch “lấy nguyên một JSON rồi ghi đè toàn bộ” theo cùng cách ở mọi nhánh: việc hợp nhất settings, mappings và aliases có quy tắc cụ thể; **mapping xung đột kiểu field** hoặc analyzer không hợp lệ có thể khiến mô phỏng/tạo index lỗi. Luôn kiểm tra kết quả sau khi merge.

Ví dụ khi mapping chung khai báo `price_cents` là `long`, đừng tùy tiện khai báo lại thành `keyword` ở tầng cao hơn. Việc tạo index có thể bị từ chối hoặc cho ra cấu trúc không tương thích với range/aggregation của ứng dụng.

### 5.3. Composable template và cấu hình tích hợp của Elasticsearch

Một cluster có thể đã có template tích hợp cho các namespace như `logs-*-*`, `metrics-*-*` và các chức năng khác; Fleet/Integrations có thể bổ sung template. Một số phiên bản sử dụng priority thường thấy như **100** cho template tích hợp và **tới 200** cho template do Fleet quản lý. Các giá trị và mẫu chính xác cần kiểm tra trong cluster/phiên bản đang chạy.

Khi tự tạo template:

- Dùng namespace rõ ràng thuộc quyền quản lý của ứng dụng, chẳng hạn `catalog-demo-*`, để giảm nguy cơ trùng pattern.
- **Nếu cố ý muốn thay thế template tích hợp**, có thể cần priority cao hơn (ví dụ trên 500 trong các hướng dẫn Elastic có liên quan), nhưng phải hiểu hệ quả với integration và data stream.
- **Nếu muốn hệ thống tích hợp thắng**, để priority riêng thấp hơn các template đó và xác minh bằng mô phỏng; không suy đoán chỉ từ tên.
- Không vô hiệu hóa toàn bộ template tích hợp để “giải quyết” một xung đột đơn lẻ.

`priority: 501` trong bài lab phù hợp vì namespace `catalog-demo-*` được dành riêng. Trên hệ thống thật, hãy xem danh sách template trước khi quyết định mức ưu tiên.

## 6. Lab thực hành: component → index template → concrete index

**Điều kiện:** Elasticsearch có quyền quản lý template và tạo index; dùng Kibana Dev Tools hoặc REST client có HTTPS/xác thực phù hợp. Tên `catalog-demo-*` được chọn cho lab. Thực hiện trên môi trường phát triển để không ghi đè template hoặc alias của nghiệp vụ thật.

### Bước 1 — Tạo hai component template

Chạy hai yêu cầu `PUT /_component_template/ct_catalog_analysis_v1` và `PUT /_component_template/ct_catalog_fields_v1` từ mục 3.

Kiểm tra nội dung:

~~~http
GET /_component_template/ct_catalog_analysis_v1
GET /_component_template/ct_catalog_fields_v1
~~~

Xác nhận tên analyzer trong mapping `title` trùng tên đã được định nghĩa ở component analysis.

### Bước 2 — Thêm template priority thấp để quan sát xung đột

~~~http
PUT /_index_template/it_catalog_demo_fallback_v1
{
  "index_patterns": ["catalog-demo-*"],
  "priority": 50,
  "version": 1,
  "_meta": {
    "purpose": "Fallback để minh họa priority trong lab"
  },
  "template": {
    "settings": {
      "index.refresh_interval": "30s"
    }
  }
}
~~~

Template này có cùng `index_patterns` với template chính nhưng priority thấp hơn. Sau đó tạo `it_catalog_demo_main_v1` từ mục 4 (priority **501**), để cấu hình chính có quyền thắng.

Vì Elasticsearch ngăn các trường hợp xung đột mơ hồ, đừng tạo hai template chồng lấn pattern mà có cùng priority chỉ để thử; nếu request bị từ chối, đó là cơ chế bảo vệ cấu hình.

### Bước 3 — Mô phỏng template được áp dụng trước khi tạo index

~~~http
POST /_index_template/_simulate_index/catalog-demo-000001
~~~

Simulation mô phỏng kết quả cấu hình cho tên index dự kiến. Quan sát:

- Index template thắng có đúng là `it_catalog_demo_main_v1` theo mức priority hay không?
- Mapping kết quả có `title` kiểu `text` với analyzer `catalog_text_v1`, `sku`/`category` kiểu `keyword` và `price_cents` kiểu `long` không?
- Settings kết quả có `index.refresh_interval` tương ứng **2s**, do template chính ghi đè component `10s` không?
- Alias `catalog-demo-all` có được đưa vào cấu hình mô phỏng không?
- Nếu response cung cấp danh sách template chồng lấn, liệu có pattern từ template tích hợp hay dự án khác cùng khớp không?

Có thể mô phỏng trực tiếp một template theo tên để kiểm tra cách ghép component:

~~~http
POST /_index_template/_simulate/it_catalog_demo_main_v1
~~~

**Simulation chỉ kiểm tra khả năng phân giải cấu hình.** Nó không tạo index, không chuyển dữ liệu và không chứng minh rằng truy vấn ứng dụng sẽ có relevance/latency mong muốn. Sau khi tạo index thật, vẫn phải kiểm tra `_settings` và `_mapping`.

### Bước 4 — Tạo index thật và quan sát cấu hình hiệu lực

~~~http
PUT /catalog-demo-000001

GET /catalog-demo-000001/_mapping
GET /catalog-demo-000001/_settings?flat_settings=true
GET /_alias/catalog-demo-all
~~~

Index này được tạo từ template chính nếu không có thay đổi ngoài lab. Cần nhìn thấy mapping đã ghép và refresh interval `2s`; alias chung trỏ tới `catalog-demo-000001`.

Tạo dữ liệu:

~~~http
PUT /catalog-demo-000001/_doc/SKU-001?refresh=wait_for
{
  "sku": "SKU-001",
  "title": "Laptop học lập trình",
  "category": "laptop",
  "price_cents": 18990000,
  "status": "active",
  "updated_at": "2026-11-15T10:00:00Z"
}

GET /catalog-demo-000001/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "laptop" } }
      ],
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    }
  }
}
~~~

Với `refresh=wait_for`, request ghi chờ một refresh phù hợp để thay đổi có thể nhìn thấy với search. Trong workload thật, cần cân nhắc throughput và chính sách refresh; không ép refresh trên mọi document theo mặc định.

Để nhìn cách analyzer xử lý chuỗi, dùng:

~~~http
POST /catalog-demo-000001/_analyze
{
  "field": "title",
  "text": "Laptop học lập trình Elasticsearch"
}
~~~

Như vậy, component template ảnh hưởng thực tế đến cách token được tạo, sau đó ảnh hưởng `match`, relevance scoring và kết quả tìm kiếm.

### Bước 5 — Chứng minh create-index request có quyền ghi đè

~~~http
PUT /catalog-demo-000002
{
  "settings": {
    "index.refresh_interval": "7s"
  }
}

GET /catalog-demo-000002/_settings?flat_settings=true
GET /catalog-demo-000002/_mapping
GET /_alias/catalog-demo-all
~~~

Kỳ vọng `catalog-demo-000002` vẫn nhận mapping chung và alias từ template, nhưng `index.refresh_interval` là **7s** vì được chỉ định ngay khi tạo index. Điều này chứng minh create-index request có thể ghi đè một thiết lập của template.

Đến đây alias `catalog-demo-all` trỏ hai index. Chỉ nên dùng để đọc khi ứng dụng thực sự muốn kết hợp cả hai. Nếu index mới chứa cùng sản phẩm với index cũ sau reindex, query alias chung có thể trả trùng bản ghi, vì Elasticsearch không tự deduplicate bằng `sku` trên các index.

### Bước 6 — Dùng alias riêng để chuyển từ index cũ sang mới

Đầu tiên, tạo alias đọc cho bản đang phục vụ:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "catalog-demo-000001",
        "alias": "catalog-demo-current"
      }
    }
  ]
}
~~~

Sau khi đã tái lập chỉ mục/đồng bộ vào `catalog-demo-000002`, xác nhận mapping, số lượng dữ liệu, chất lượng kết quả và quyền truy cập, chuyển alias trong **một request**:

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-demo-000001",
        "alias": "catalog-demo-current"
      }
    },
    {
      "add": {
        "index": "catalog-demo-000002",
        "alias": "catalog-demo-current"
      }
    }
  ]
}

GET /_alias/catalog-demo-current
~~~

Thay đổi alias trong một thao tác giúp tránh khoảng trống định tuyến giữa việc gỡ và thêm alias. Nhưng **alias switch không sao chép document**, không tự đồng bộ các cập nhật phát sinh trong lúc reindex và không chứng minh chất lượng tìm kiếm. Đội triển khai phải có kế hoạch dữ liệu đồng bộ và rollback.

Nếu ứng dụng ghi qua alias, cần xác định có đúng **một write index**. Khi alias có nhiều index, sử dụng `is_write_index` theo thiết kế; không cho nhiều writer dựa vào alias đọc chung mà thiếu quy tắc ghi.

### Bước 7 — Dọn tài nguyên trong môi trường lab

Chỉ xóa các tài nguyên `catalog-demo-*` được tạo cho bài lab và xác minh không có dữ liệu thật trước khi chạy:

~~~http
DELETE /catalog-demo-000001
DELETE /catalog-demo-000002

DELETE /_index_template/it_catalog_demo_main_v1
DELETE /_index_template/it_catalog_demo_fallback_v1

DELETE /_component_template/ct_catalog_fields_v1
DELETE /_component_template/ct_catalog_analysis_v1
~~~

Alias gắn với index sẽ mất khi index tương ứng bị xóa. Nếu bạn dùng chung tên template/component với môi trường khác, không áp dụng bước dọn tài nguyên này mà cần xác minh chủ sở hữu trước.

## 7. Thay đổi template và triển khai index phiên bản mới

Một điều cần nắm chắc: **template được áp dụng lúc tạo index, không phải một chính sách liên tục ép mọi index cũ cập nhật mapping**.

Giả sử `catalog-demo-000001` đang dùng analyzer v1. Bạn muốn thay tokenizer hoặc thêm multi-field mới:

1. Tạo `ct_catalog_analysis_v2`, `ct_catalog_fields_v2` nếu có thay đổi để giữ cấu hình v1 có thể kiểm tra và rollback.
2. Cập nhật composable index template hoặc tạo phiên bản template phù hợp để các index tiếp theo tham chiếu component v2. Kiểm soát pattern và priority tránh trùng xung đột.
3. Chạy `_simulate_index` với **tên index mới** trước khi tạo.
4. Tạo index `catalog-demo-000003` với cấu hình mới; xác minh settings, mappings, analyzer.
5. Nạp dữ liệu bằng reindex hoặc tiến trình đồng bộ từ nguồn. Theo dõi lỗi Bulk API ở từng item, lag đồng bộ và giới hạn tài nguyên.
6. Đánh giá query mẫu về exact match, full-text, BM25, aggregation, vector search nếu có, phân trang và quyền truy cập.
7. Chuyển alias đọc và write alias theo kế hoạch, có rollback khi kết quả không đạt; chỉ loại bỏ index cũ sau thời gian theo dõi và khả năng khôi phục phù hợp.

~~~mermaid
sequenceDiagram
    participant DEV as Người triển khai
    participant TM as Templates
    participant ES as Elasticsearch
    participant APP as Java / Spring Search API
    DEV->>TM: Tạo components v2 và index template
    DEV->>ES: _simulate_index(catalog-demo-000003)
    ES-->>DEV: Mapping/settings/aliases dự kiến
    DEV->>ES: Tạo index v3, reindex và đối soát dữ liệu
    DEV->>ES: _aliases: remove cũ + add mới
    APP->>ES: Query alias catalog-demo-current
    ES-->>APP: Trả kết quả từ index mới
~~~

### Những thay đổi nào cần reindex?

Một số cấu hình index có thể cập nhật trên index hiện hữu, một số chỉ thay được khi tạo index, và những thay đổi mapping quan trọng (như **đổi kiểu field**, thay analyzer index-time cho field đã tồn tại) thường yêu cầu **index mới và reindex**. Cần tra khả năng cập nhật của setting cụ thể trong phiên bản Elasticsearch đang dùng.

Đừng sửa một component template rồi kỳ vọng `_search` trên index cũ tự trả kết quả theo analyzer mới. Kiểm tra bằng `GET /{index}/_mapping`, `GET /{index}/_settings` và `_analyze` trên index cụ thể.

### Version và _meta chỉ là metadata quản lý

`version: 2` không tự kích hoạt migration, reindex, alias switch hay nâng cấp Elasticsearch. `_meta` cũng không biến template thành quy tắc phân quyền. Nhóm phát triển phải tự quy định:

- Ai sở hữu từng template và thành phần.
- Quy tắc tên/phiên bản để không ghi đè nhầm cấu hình đang được dùng.
- Quy trình duyệt thay đổi mapping, analyzer, shard count và ILM.
- Cách so sánh kết quả simulation giữa môi trường dev, staging, production.
- Phương án rollback alias và phục hồi dữ liệu khi rollout lỗi.

## 8. Tương tác với data stream và vòng đời dữ liệu

Composable index template không chỉ phục vụ concrete index thông thường. Với bài toán dạng log, metric và dữ liệu chuỗi thời gian, template có thể khai báo:

~~~json
{
  "index_patterns": ["logs-appdemo-*"],
  "data_stream": {},
  "composed_of": ["ct_logs_fields_v1"],
  "priority": 300
}
~~~

Đây là **cấu trúc minh họa**, yêu cầu component `ct_logs_fields_v1` tồn tại, các field bắt buộc phù hợp với data stream (đặc biệt timestamp) và cấu hình vận hành được kiểm tra theo phiên bản trước khi sử dụng. Nếu template có `data_stream`, cơ chế tạo/ghi backing index khác với tạo concrete index thông thường.

Khi thiết kế index theo thời gian, cần phân biệt:

- **Index template:** quy định cấu hình khi index/backing index mới được tạo.
- **Index lifecycle management (ILM)** hoặc cơ chế vòng đời tương ứng: quản lý rollover, tier, retention và xóa index theo chính sách được cấu hình.
- **Alias:** tên tham chiếu logic đến index; có thể hỗ trợ mô hình rollover của index thông thường.
- **Data stream:** abstraction quản lý chuỗi backing indices cho dữ liệu phù hợp; có cơ chế ghi và rollover riêng.

Không đồng nhất `priority` của template với độ ưu tiên index lifecycle hay thứ tự shard allocation. Đây là các cơ chế quản trị khác nhau.

## 9. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Tạo index mới nhưng không có mapping mong muốn | Tên index không khớp pattern, template khác thắng, thiếu component | `_simulate_index`, kiểm tra `index_patterns` và `priority` |
| Analyzer không tồn tại | Component mappings tham chiếu analyzer chưa được ghép | Kiểm tra `composed_of`, settings analysis trong simulation |
| API từ chối thêm template | Chồng lấn pattern với template cùng priority hoặc nội dung không hợp lệ | Xem error response, điều chỉnh pattern/priority và mô phỏng |
| Cấu hình component bị “mất” | Index template hoặc create-index request ghi đè key tương ứng | So cấu hình ở từng tầng, đọc index settings thật |
| Sửa template nhưng index cũ không đổi | Template chỉ áp dụng cho lần tạo index mới | Lập kế hoạch update setting hợp lệ hoặc index mới + reindex |
| Alias trả trùng sản phẩm | Alias trỏ đồng thời index cũ và mới cùng chứa document | Dùng alias phiên bản hiện hành thay vì alias đọc tất cả |
| Ghi qua alias báo lỗi | Alias trỏ nhiều index nhưng thiếu hoặc có cấu hình write index không phù hợp | Thiết kế `is_write_index` và xác minh đích ghi |
| Index mới có shard không như mong muốn | Settings bị override hoặc quy tắc tạo index khác | Kiểm tra request tạo index và `_settings` |
| Khi triển khai data stream, index mới không đúng cấu hình | Template data stream/priority/pattern bị cạnh tranh | Mô phỏng đúng tên, kiểm tra data stream template và integration |
| Alias đã chuyển nhưng search rỗng | Chưa reindex hoặc chưa refresh, sai filter/routing, lỗi đồng bộ | Kiểm tra count, mapping, query, indexing lag và shard health |

### Quy trình kiểm tra từng bước

Đối với một index chuẩn bị tạo, nên đi theo thứ tự:

1. **Tên index:** mẫu tên có đúng namespace dự kiến và không trùng pattern ngoài ý muốn?
2. **Template thắng:** `_simulate_index` trả về cấu hình tổng hợp như thiết kế chưa?
3. **Component:** tên và thứ tự `composed_of` có đúng; analyzer, mappings, aliases có được ghép đầy đủ?
4. **Override:** settings/mappings tại tầng index template hoặc create-index request có vô tình ghi đè?
5. **Index thật:** `_mapping`, `_settings`, `_alias` sau khi tạo có khớp simulation không?
6. **Chức năng:** test truy vấn full-text, filter, sort, aggregation và các case tiếng Việt thực tế.
7. **Vận hành:** health shard, khả năng phục hồi replica, dung lượng, refresh/merge và chính sách backup có phù hợp?

Nếu một query chậm hoặc điểm BM25 sai, **template không phải bằng chứng đầy đủ**. Cần xem mapping/analyzer của concrete index, dữ liệu thực, Query DSL, shard/segment và số liệu profiling.

## 10. Quy tắc thiết kế cho dự án thật

### Phân tách trách nhiệm cấu hình

Nên gom những phần có thể dùng chung lâu dài thành component theo trách nhiệm:

| Component mẫu | Nội dung | Khi thay đổi |
|---|---|---|
| `ct_analysis_v1` | Analyzer, normalizer, token filter | Thử `_analyze`, đánh giá tác động đến relevance |
| `ct_fields_v1` | Mappings cho ID, text, keyword, numeric, date, vector | Kiểm tra tương thích với API và khả năng reindex |
| `ct_common_settings_v1` | Settings chung có chủ đích, không gắn chặt một môi trường | Kiểm tra tác động đến search/indexing |
| `ct_common_aliases_v1` | Alias thật sự dùng chung, nếu cần | Kiểm tra alias đa index và đích ghi |
| `it_products_v1` | Patterns, priority, composed_of và override theo use case | Kiểm tra simulation, rollout và rollback |

Không nên phân mảnh thành quá nhiều component chỉ để tăng số lượng file, cũng không nên đặt mọi trường hợp vào một template toàn cục có `index_patterns: ["*"]`. Tính tái sử dụng phải cân bằng với khả năng kiểm tra, quyền sở hữu và mức ảnh hưởng khi thay đổi.

### Phân quyền và kiểm soát thay đổi

Template có thể thay đổi mapping, analyzer, alias và cách dữ liệu được lưu trữ; người có quyền ghi template có thể ảnh hưởng đến các index được tạo trong tương lai. Cấp quyền quản trị template và tạo index theo vai trò phù hợp; bảo vệ API quản trị bằng TLS/xác thực, lưu lịch sử thay đổi, đánh giá impact trước rollout. Không coi `_meta.owner` là cơ chế bảo mật.

Các field nhạy cảm phải được kiểm soát từ mô hình dữ liệu, ingest, mapping cho đến Query DSL và quyền truy cập API. Việc tắt index một field hoặc giấu field ở `_source` không thay thế được thiết kế quyền truy cập dữ liệu đầy đủ.

### Version hóa và khả năng tái lập

Lưu bản mô tả template theo phiên bản trong hệ thống quản lý cấu hình của nhóm phát triển, kiểm tra trước khi deploy:

- Component nào được thêm, xóa hoặc đổi tên?
- Mapping/analyzer nào làm thay đổi kết quả full-text hoặc semantic/vector search?
- `priority` mới có thắng một namespace mà nhóm khác đang dùng?
- Thông số shard/replica/refresh có phù hợp quy mô và môi trường?
- Template mới sẽ tác động đến index sắp rollover/create hay không?
- Đã có bước mô phỏng, tạo index thử, truy vấn mẫu, giám sát và rollback alias chưa?

Không thay template production “để xem thế nào” khi một data stream hoặc pipeline tự động có thể tạo backing index bất cứ lúc nào.

## 11. Câu hỏi và bài tập tự đánh giá

### Câu hỏi

1. Component template và composable index template khác nhau ở khả năng lựa chọn tên index như thế nào?
2. Tại sao `composed_of` không làm tất cả component có priority riêng?
3. Có hai template khớp `products-2026-001` với priority 150 và 300. Template nào thắng? Template còn lại có được ghép tự động không?
4. Một component định nghĩa `index.refresh_interval=10s`, index template đặt `2s`, create-index request đặt `7s`. Giá trị hiệu lực dự kiến là gì?
5. Vì sao kiểm tra `_simulate_index` trước `PUT /{index}` lại quan trọng khi cluster có template do Fleet quản lý?
6. Nếu index `products-000001` đã được tạo, việc thay `ct_products_fields_v1` có tự đổi mapping trong index đó không?
7. Khi muốn thay analyzer của field `title`, tại sao phải cân nhắc tạo index mới và reindex?
8. Alias `products-all` trỏ hai index cùng chứa SKU 100. Điều gì có thể xảy ra với `_search`?
9. Chuyển alias trong một request có đồng nghĩa với việc mọi dữ liệu đã được đồng bộ không?
10. Vì sao version của template và version Elasticsearch là hai khái niệm riêng?
11. `priority` có áp dụng trực tiếp cho việc lựa chọn shard hay thời điểm rollover không?
12. Bạn sẽ kiểm tra những API nào để chứng minh mapping đã được tạo đúng trên index thật?

### Bài tập thực hành mở rộng

Hãy thiết kế template cho ứng dụng **Thư viện kỹ thuật** với các index `kb-articles-000001`, `kb-articles-000002` và alias đọc `kb-current`. Dữ liệu gồm `article_id`, `title`, `body`, `tags`, `status`, `published_at`.

Yêu cầu:

1. Tạo ít nhất hai component template: một cho analyzer, một cho mappings; giải thích kiểu field của từng thuộc tính.
2. Tạo composable index template có `index_patterns`, `composed_of`, `priority`, `version` và `_meta` rõ ràng.
3. Tạo một index template khác có pattern chồng lấn và priority thấp hơn; dùng `_simulate_index` chứng minh template thắng.
4. Tạo concrete index, xác nhận mapping/settings và chạy truy vấn `match` cùng `terms` aggregation.
5. Mô phỏng yêu cầu đổi analyzer sang v2; tạo index v2, nạp dữ liệu mẫu và chuyển alias bằng `/_aliases`.
6. Viết ngắn gọn kế hoạch rollback khi index v2 có relevance scoring không đạt hoặc dữ liệu đồng bộ thiếu.

**Tiêu chí hoàn thành:** Có thể giải thích và thực hành đúng ba tầng cấu hình — component, composable index template, create-index request — biết `priority` chọn **một** template thắng, biết simulation xác nhận cấu hình dự kiến, và hiểu alias chỉ đổi đường truy cập dữ liệu chứ không tự tạo hay đồng bộ dữ liệu. Các tham số và hành vi cụ thể phải được kiểm chứng trên phiên bản Elasticsearch đang triển khai trước khi đưa vào production.
