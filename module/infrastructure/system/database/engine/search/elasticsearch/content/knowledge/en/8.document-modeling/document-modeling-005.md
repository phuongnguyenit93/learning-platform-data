# Phi chuẩn hóa dữ liệu và đánh đổi giữa đọc với cập nhật

## 1. Vấn đề: mô hình quan hệ tối ưu cho cập nhật chưa chắc tối ưu cho tìm kiếm

Trong cơ sở dữ liệu quan hệ, thông tin thường được **chuẩn hóa** để giảm lặp dữ liệu và cập nhật một thực thể ở một nơi. Ví dụ: bảng `sellers` giữ tên người bán, bảng `products` giữ sản phẩm với khóa `seller_id`. Khi hiển thị danh sách sản phẩm cùng tên người bán, ứng dụng thực hiện `JOIN`.

Trong **Elasticsearch**, mỗi kết quả tìm kiếm thường là một **document** hoàn chỉnh theo nhu cầu đọc. Nếu hầu hết truy vấn đều cần tiêu đề, giá, trạng thái, tên người bán và danh mục, ta có thể **phi chuẩn hóa (denormalization)**: đưa bản sao của những thuộc tính liên quan vào chính document sản phẩm. Điều này giảm nhu cầu kết hợp dữ liệu khi tìm kiếm, nhưng khi tên người bán đổi, có thể phải cập nhật rất nhiều document sản phẩm.

Bài thuộc chương **Mô hình tài liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Kiến thức ở đây giúp thiết kế index, mapping, analyzer, Query DSL, relevance scoring và aggregation phù hợp với ứng dụng đọc nhiều; đồng thời liên quan tới tối ưu shard, refresh, xử lý lỗi, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch.

**Mục tiêu học tập:**

- Phân biệt **chuẩn hóa**, **phi chuẩn hóa**, **nhúng object**, **mảng nested**, **join trong Elasticsearch** và **ghép dữ liệu ở tầng ứng dụng**.
- Định lượng sơ bộ lợi ích của việc giảm lượt đọc và cái giá phải trả khi cập nhật dữ liệu lặp.
- Nhận diện trường nào nên nhân bản vào document tìm kiếm, trường nào nên giữ ở nguồn dữ liệu chuẩn.
- Thiết kế một read model cho tìm kiếm sản phẩm, có REST API tạo index, truy vấn và cập nhật hàng loạt.
- Xây chiến lược đồng bộ sự kiện, kiểm soát tính nhất quán và đo hiệu năng trên workload thực tế.

> Bài này bàn về **mô hình dữ liệu phục vụ tìm kiếm**. Elasticsearch thường được dùng làm chỉ mục đọc có thể tái tạo từ hệ thống nguồn; việc sử dụng Elasticsearch làm nơi lưu dữ liệu chính phải có thiết kế riêng về durability, khôi phục và yêu cầu giao dịch.

## 2. Hai sơ đồ dữ liệu cho cùng một nghiệp vụ

Giả sử một sàn thương mại điện tử lưu người bán, sản phẩm và danh mục.

### 2.1. Dữ liệu chuẩn hóa ở hệ thống nguồn

~~~mermaid
erDiagram
    SELLERS ||--o{ PRODUCTS : owns
    CATEGORIES ||--o{ PRODUCTS : categorizes
    SELLERS {
      string seller_id PK
      string seller_name
      string city
      boolean verified
    }
    PRODUCTS {
      string product_id PK
      string seller_id FK
      string category_id FK
      string title
      long price_minor
      boolean available
    }
    CATEGORIES {
      string category_id PK
      string category_name
    }
~~~

Dữ liệu ví dụ:

~~~text
SELLERS
  s-17 | Cửa hàng Ánh Dương | Hà Nội  | true
  s-28 | Nhà bán Sóng Xanh  | Đà Nẵng | false

PRODUCTS
  p-101 | s-17 | c-audio | Tai nghe Bluetooth    | 1290000 | true
  p-102 | s-17 | c-audio | Loa Bluetooth mini    |  890000 | true
  p-103 | s-28 | c-home  | Đèn bàn thông minh    |  450000 | true
~~~

Khi đổi tên `s-17`, hệ thống nguồn chỉ sửa một bản ghi `SELLERS`. Nếu giao diện cần hiển thị tên cửa hàng cùng từng sản phẩm, query quan hệ sẽ `JOIN` hoặc sử dụng cơ chế lấy dữ liệu có liên quan.

### 2.2. Document phi chuẩn hóa phục vụ search

~~~json
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth",
  "price_minor": 1290000,
  "available": true,
  "category": {
    "id": "c-audio",
    "name": "Âm thanh"
  },
  "seller": {
    "id": "s-17",
    "name": "Cửa hàng Ánh Dương",
    "city": "Hà Nội",
    "verified": true
  }
}
~~~

Document `p-102` cũng chứa một bản sao `seller.name`, `seller.city`, `seller.verified` của `s-17`. Khi tìm sản phẩm, Elasticsearch có thể trả về **mọi trường phục vụ thẻ kết quả** trong một hit mà không cần gọi cơ sở dữ liệu người bán cho từng sản phẩm.

~~~mermaid
flowchart LR
    A["Hệ thống nguồn: Sellers, Products, Categories"] --> B["Outbox / CDC / đồng bộ theo sự kiện"]
    B --> C["Projector xây document sản phẩm"]
    C --> D["Elasticsearch: products_search"]
    E["Search API"] --> D
    D --> F["Hits có title + price + seller + category"]
    F --> G["Giao diện"]
~~~

**Điểm mấu chốt:** document search được thiết kế theo **mẫu truy vấn đọc**, trong khi mô hình nguồn được thiết kế theo ràng buộc nghiệp vụ và khả năng cập nhật chính xác.

## 3. Phi chuẩn hóa là gì và khác gì với nhúng object?

**Phi chuẩn hóa** là chủ động lặp hoặc tổng hợp thông tin để phục vụ truy vấn. **Nhúng object** là một cách biểu diễn JSON. Không phải mọi object lồng nhau đều chứa dữ liệu nhân bản, và cũng không phải mọi dữ liệu phi chuẩn hóa đều cần object lồng nhau.

Ví dụ:

~~~json
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth",
  "seller_name": "Cửa hàng Ánh Dương",
  "seller_city": "Hà Nội"
}
~~~

Đây là **phi chuẩn hóa với field phẳng**.

~~~json
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth",
  "seller": {
    "id": "s-17",
    "name": "Cửa hàng Ánh Dương",
    "city": "Hà Nội"
  }
}
~~~

Đây là **phi chuẩn hóa với object nhúng**. Cả hai đều nhân bản thuộc tính người bán trên nhiều document sản phẩm; khác biệt chủ yếu là cấu trúc field và cách truy vấn.

Một object đơn như `seller` thường có thể dùng kiểu `object` mặc định. Khi field chứa **mảng nhiều object** và cần bảo đảm các điều kiện thuộc **cùng một phần tử**, phải đánh giá kiểu `nested` (phần 7).

## 4. Đọc nhanh hơn ở đâu, cập nhật đắt hơn ở đâu?

### 4.1. Lợi ích phía đọc

Khi document chứa đầy đủ dữ liệu cần hiển thị, ứng dụng có thể:

1. Tìm sản phẩm theo `title` bằng `match` và lấy điểm relevance.
2. Lọc theo `seller.id`, `seller.city`, `available` bằng `term` hoặc `bool.filter`.
3. Tính `terms aggregation` theo `category.id` hoặc `seller.id`.
4. Trả về thông tin sản phẩm và người bán ngay từ `_source`.

Điều này giúp giảm **N+1 queries** (mỗi hit lại cần thêm một truy vấn tới dữ liệu liên quan) và giảm lượng dữ liệu cần ghép trên mỗi request. Tuy nhiên lợi ích thực tế phụ thuộc cách tầng ứng dụng đã tối ưu việc lấy dữ liệu nguồn: nếu hệ thống có batch GET hoặc cache tốt, khoảng chênh có thể nhỏ hơn kỳ vọng.

**Lợi ích khác:** có thể lọc và xếp hạng theo trường đã nhân bản ngay trong Elasticsearch. Nếu chỉ ghép seller ở ứng dụng **sau** khi lấy top 20 hit, ứng dụng khó lọc chính xác toàn bộ chỉ mục theo trường seller chưa nằm trong index.

### 4.2. Chi phí phía ghi

Nếu một người bán có 50.000 sản phẩm và `seller.name` được nhân bản trên từng document:

~~~text
Một lần đổi tên seller (1 bản ghi nguồn)
         |
         +--> xác định 50.000 product document liên quan
         +--> cập nhật/reindex nhiều document Elasticsearch
         +--> phát sinh indexing, refresh, Lucene segments và merge
         +--> chỉ hoàn tất đồng bộ khi mọi bản sao được cập nhật
~~~

Trong Elasticsearch, **Update API** là thao tác thuận tiện ở REST, nhưng Lucene không cập nhật một field của segment theo kiểu chỉnh sửa tại chỗ. Với cập nhật `_source` thông thường, Elasticsearch lấy document, thay đổi nội dung và **lập chỉ mục lại phiên bản document** ở shard tương ứng. Vì vậy đổi một field nhỏ vẫn có chi phí ghi lại document ở tầng index.

**Một công thức ước lượng tải:**

~~~text
Số bản document chịu ảnh hưởng từ một sự kiện thay đổi
    ≈ số thực thể đang mang bản sao của thuộc tính đó

Số document cần cập nhật mỗi ngày
    ≈ tổng theo sự kiện (số document chứa dữ liệu cần đổi)

Dung lượng dữ liệu nhân bản ở mức logic
    ≈ số document × kích thước bản tóm tắt được nhúng
~~~

Đây chỉ là **ước lượng tải logic**, không phải công thức chính xác cho dung lượng disk của Lucene. Nén, inverted index, doc values, `_source`, mapping, deleted docs và merge làm dung lượng thực tế khác tuyến tính đơn giản.

**Ví dụ giả định:** một hệ thống có 2.000 người bán, trung bình 50 sản phẩm/người bán, và trong ngày có 500 lần thay đổi thuộc tính người bán được nhúng. Nếu mỗi sự kiện ảnh hưởng trung bình 50 sản phẩm, đó là **khoảng 25.000 lần cập nhật document/ngày** chỉ để đồng bộ thông tin người bán. Nếu có một người bán sở hữu 50.000 sản phẩm và cập nhật liên tục, một sự kiện duy nhất có thể tạo tải lớn đột biến. Các con số là minh họa; phải đo số sản phẩm và tần suất đổi thực của hệ thống.

### 4.3. Cập nhật nhiều document không phải một transaction

Một tác vụ `_update_by_query` có thể tác động đến hàng nghìn document, nhưng không mang ngữ nghĩa **ACID transaction cho toàn bộ tập document**. Trong thời gian chạy, một số document đã cập nhật còn số khác vẫn mang dữ liệu cũ. Task có thể gặp version conflict, timeout hoặc lỗi từng phần.

Nếu nghiệp vụ yêu cầu **tính nhất quán tức thời toàn cục**, ví dụ hạn mức tài chính hoặc quyền truy cập nhạy cảm, không nên lấy thông tin nhân bản trong search index làm nơi quyết định cuối cùng. Hãy dựa vào hệ thống nguồn hoặc cơ chế kiểm chứng nhất quán được thiết kế riêng.

## 5. Chọn trường nào để nhân bản?

Không có quy tắc “nhúng mọi thứ”. Hãy hỏi bốn câu:

1. **Có thường xuyên xuất hiện trong kết quả và filter không?** Nếu có, nhân bản có thể hữu ích.
2. **Có thay đổi thường xuyên không?** Nếu có, chi phí fan-out update tăng.
3. **Có bao nhiêu document sử dụng cùng giá trị ấy?** Fan-out có thể gây tải ghi hoặc nghẽn shard.
4. **Độ cũ có thể chấp nhận là bao lâu?** Dữ liệu hiển thị gợi ý có thể cho phép trễ vài giây; số dư và hạn mức nghiệp vụ thường không.

| Trường | Tần suất đọc | Tần suất đổi | Chiến lược điển hình |
|---|---|---|---|
| `product.title` | Rất cao | Thấp/trung bình | Lưu trực tiếp vào document sản phẩm |
| `category.name` | Cao | Thấp | Có thể nhân bản nếu cần hiển thị/filter/aggregation |
| `seller.name` | Cao | Thấp | Có thể nhân bản; chuẩn bị cơ chế cập nhật hàng loạt |
| `seller.verified` | Trung bình/cao | Trung bình | Nhân bản nếu có SLA độ mới và giám sát đồng bộ |
| `seller.balance` | Hiếm trong search | Rất cao/nhạy cảm | Không nhân bản vào index search công khai |
| `inventory.available` | Rất cao | Cao | Chọn chiến lược riêng: index theo SLA, đọc lại nguồn khi xác nhận mua |
| `price_minor` | Rất cao | Có thể cao | Đặt ở search index để lọc/sort; xác nhận giá cuối từ hệ thống nguồn |
| `seller.internal_notes` | Không cần cho search | Bất kỳ | Không đưa vào `_source` của index sản phẩm |
| `product.embedding` | Dùng cho vector search | Phụ thuộc nội dung | Chỉ tạo từ nội dung thích hợp; tính chi phí tái tạo nếu nguồn đổi |

**Dữ liệu quan trọng để ra quyết định cuối cùng** như giá lúc thanh toán, lượng tồn có thể bán, hạn mức hoặc quyền truy cập phải được xác thực qua hệ thống có thẩm quyền. Search index có thể cung cấp thông tin gần đúng/đủ mới để điều hướng và tìm kiếm, không tự động bảo đảm giao dịch.

## 6. Thực hành: tạo read model sản phẩm đã phi chuẩn hóa

Dùng một index lab để quan sát rõ sự tiện lợi của truy vấn đọc và cái giá phải trả khi seller thay đổi.

### 6.1. Chuẩn bị

Ví dụ dùng **Bash + curl**. Cần endpoint Elasticsearch có HTTPS, API key được cấp quyền phù hợp và môi trường hỗ trợ tạo index, ghi dữ liệu, search, Update By Query. Nếu sử dụng một dịch vụ được quản lý với giới hạn API/setting, hãy đối chiếu khả năng được cung cấp.

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_products_denorm_005"
~~~

Các giá trị trên là placeholder. Không dùng credential production và không ghi API key thật vào log hoặc repository.

### 6.2. Tạo index với mapping rõ ràng

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "fields": {
            "raw": { "type": "keyword", "ignore_above": 256 }
          }
        },
        "description": { "type": "text" },
        "price_minor": { "type": "long" },
        "available": { "type": "boolean" },
        "category": {
          "properties": {
            "id":   { "type": "keyword" },
            "name": { "type": "keyword" }
          }
        },
        "seller": {
          "properties": {
            "id":       { "type": "keyword" },
            "name": {
              "type": "text",
              "fields": {
                "raw": { "type": "keyword", "ignore_above": 256 }
              }
            },
            "city":     { "type": "keyword" },
            "verified": { "type": "boolean" }
          }
        },
        "attributes": {
          "type": "nested",
          "properties": {
            "key":   { "type": "keyword" },
            "value": { "type": "keyword" }
          }
        },
        "source_version": { "type": "long" },
        "updated_at": { "type": "date" }
      }
    }
  }'
~~~

Các lựa chọn chính:

- `title` và `description` là `text` để tìm theo từ/ngữ nghĩa lexical.
- `seller.id`, `seller.city`, `category.id` là `keyword` để filter và aggregation.
- `seller.name` có `text` phục vụ search theo tên và `seller.name.raw` phục vụ exact/group/sort.
- `attributes` dùng **`nested`** vì mảng nhiều cặp `key/value` cần khớp đúng từng cặp. Điều này sẽ được kiểm chứng ở phần 7.
- `price_minor` dùng số nguyên của đơn vị tiền nhỏ nhất theo quy ước hệ thống, tránh số thực khi tính tiền.
- `source_version` hỗ trợ giám sát đồng bộ từ hệ thống nguồn, **không tự thực thi** điều kiện chống ghi phiên bản cũ nếu không có logic bổ sung.

### 6.3. Ghi ba document

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-101?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-101",
    "title": "Tai nghe Bluetooth chống ồn",
    "description": "Tai nghe không dây, chống ồn chủ động",
    "price_minor": 1290000,
    "available": true,
    "category": { "id": "c-audio", "name": "Âm thanh" },
    "seller": {
      "id": "s-17",
      "name": "Cửa hàng Ánh Dương",
      "city": "Hà Nội",
      "verified": true
    },
    "attributes": [
      { "key": "color", "value": "black" },
      { "key": "size", "value": "M" }
    ],
    "source_version": 10,
    "updated_at": "2026-11-29T08:00:00Z"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-102?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-102",
    "title": "Loa Bluetooth mini",
    "description": "Loa nhỏ gọn, hỗ trợ Bluetooth",
    "price_minor": 890000,
    "available": true,
    "category": { "id": "c-audio", "name": "Âm thanh" },
    "seller": {
      "id": "s-17",
      "name": "Cửa hàng Ánh Dương",
      "city": "Hà Nội",
      "verified": true
    },
    "attributes": [
      { "key": "color", "value": "blue" },
      { "key": "size", "value": "S" }
    ],
    "source_version": 11,
    "updated_at": "2026-11-29T08:05:00Z"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-103?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-103",
    "title": "Đèn bàn thông minh",
    "description": "Đèn đọc sách với nhiều mức sáng",
    "price_minor": 450000,
    "available": true,
    "category": { "id": "c-home", "name": "Gia dụng" },
    "seller": {
      "id": "s-28",
      "name": "Nhà bán Sóng Xanh",
      "city": "Đà Nẵng",
      "verified": false
    },
    "attributes": [
      { "key": "color", "value": "white" },
      { "key": "size", "value": "M" }
    ],
    "source_version": 7,
    "updated_at": "2026-11-29T09:00:00Z"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh `refresh=false` tránh ép refresh trên từng PUT. Sau một refresh chủ động, nếu cả ba lệnh ghi thành công, `_count` dự kiến bằng 3. Cơ chế near real-time khiến một document vừa ghi có thể chưa xuất hiện trong search trước refresh.

### 6.4. Search: lấy đủ dữ liệu của product card trong một truy vấn

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "Bluetooth" } }
        ],
        "filter": [
          { "term": { "seller.id": "s-17" } },
          { "term": { "available": true } }
        ]
      }
    },
    "_source": [
      "product_id", "title", "price_minor",
      "category.name", "seller.name", "seller.city"
    ],
    "size": 10,
    "aggs": {
      "by_category": {
        "terms": { "field": "category.id", "size": 10 }
      }
    }
  }'
~~~

Kỳ vọng có **hai sản phẩm `p-101` và `p-102`**. Mỗi hit chứa đủ title, giá, category và seller name cho giao diện. Điều kiện `match` sử dụng analyzer và relevance, trong khi `term` trên `seller.id` và `available` là filter chính xác. Aggregation đếm sản phẩm theo danh mục trong tập truy vấn.

Với analyzer mặc định, khả năng khớp tiếng Việt có thể chưa tối ưu. Khi ứng dụng cần search tiếng Việt thực tế, hãy điều chỉnh analyzer và đánh giá relevance bằng dữ liệu mẫu; thiết kế phi chuẩn hóa không thay thế thiết kế analyzer.

### 6.5. So sánh cập nhật giá một sản phẩm với đổi tên người bán

**Cập nhật giá một sản phẩm**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_update/p-101?refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "doc": {
      "price_minor": 1190000,
      "updated_at": "2026-11-29T10:00:00Z"
    }
  }'
~~~

Bề ngoài chỉ sửa trường `price_minor` của `p-101`, nhưng Update API vẫn có chi phí cập nhật nội dung document ở tầng Lucene. Nó không chạm tới document `p-102`.

**Đổi tên người bán `s-17`** lại là câu chuyện khác: cả `p-101` và `p-102` đang chứa bản sao tên cũ. Có thể minh họa với Update By Query:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_update_by_query?wait_for_completion=true&conflicts=proceed&refresh=true&requests_per_second=50" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": { "seller.id": "s-17" }
    },
    "script": {
      "lang": "painless",
      "source": "ctx._source.seller.name = params.new_name",
      "params": {
        "new_name": "Cửa hàng Ánh Dương Plus"
      }
    }
  }'
~~~

Với dữ liệu lab chưa có ghi cạnh tranh, **`updated` mong đợi bằng 2**. `refresh=true` trên Update By Query yêu cầu làm mới các shard liên quan khi tác vụ kết thúc thành công. `requests_per_second` giới hạn nhịp xử lý subrequest của tác vụ, **không được hiểu đơn giản là 50 document/giây**.

**Đọc toàn bộ response**: kiểm tra `updated`, `version_conflicts`, `failures`, `timed_out` và các trường phản ánh tác vụ. `conflicts=proceed` cho phép tiếp tục sau xung đột, **không tự sửa document xung đột**. Với production, cần có quy trình retry/reconciliation, giám sát tiến độ, phân lô và giới hạn tải; không nên copy nguyên lệnh lab cho một index lớn đang phục vụ người dùng.

### 6.6. Kiểm chứng bản sao của seller đã được đồng bộ

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": { "seller.id": "s-17" }
    },
    "_source": ["product_id", "seller.id", "seller.name"],
    "size": 10
  }'
~~~

Nếu Update By Query hoàn tất không có lỗi, cả `p-101` và `p-102` có `seller.name="Cửa hàng Ánh Dương Plus"`. Nếu còn một tên cũ, phải kiểm tra failure/version conflict, document được ghi sau snapshot tìm kiếm của tác vụ, hoặc race giữa các sự kiện.

**Câu hỏi quan sát:** hai document đã cập nhật dù sự kiện nghiệp vụ là “đổi một seller”. Khi số sản phẩm của seller tăng lên hàng chục nghìn, tổng số document cần cập nhật và thời gian đồng bộ sẽ tăng tương ứng.

### 6.7. Dọn dữ liệu lab

Chỉ chạy khi đã xác nhận `INDEX` chính là index lab do bạn tạo và không còn chứa dữ liệu cần giữ:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` xóa **toàn bộ index và dữ liệu trong index**. Không dùng trên index dùng chung hoặc index production.

## 7. Mảng object và nested: cùng nhúng nhưng khác ngữ nghĩa

Lựa chọn mô hình `object` hay `nested` đặc biệt quan trọng khi một field là **mảng object**.

### 7.1. Bẫy mất mối liên hệ giữa các thuộc tính

Document:

~~~json
{
  "attributes": [
    { "key": "color", "value": "black" },
    { "key": "size",  "value": "M" }
  ]
}
~~~

Nếu `attributes` là kiểu `object` thông thường, Elasticsearch thường **làm phẳng** mảng object thành các giá trị trường tương ứng về mặt indexing:

~~~text
attributes.key   -> ["color", "size"]
attributes.value -> ["black", "M"]
~~~

Một query đòi `attributes.key=color` **và** `attributes.value=M` có thể khớp sai document này, dù không có **phần tử nào** mang cặp `color=M`. Đó là hiện tượng **cross-object matching**.

### 7.2. `nested` giữ ranh giới từng object

Với mapping lab, `attributes` đã được khai báo `nested`. Truy vấn chính xác:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "nested": {
        "path": "attributes",
        "query": {
          "bool": {
            "filter": [
              { "term": { "attributes.key": "color" } },
              { "term": { "attributes.value": "black" } }
            ]
          }
        }
      }
    }
  }'
~~~

Kỳ vọng tìm được `p-101`, vì có đúng phần tử `{"key":"color","value":"black"}`.

Thử thay `"black"` bằng `"M"` trong cùng nested query: **không được khớp `p-101`** chỉ vì document có `size=M` ở phần tử khác. Với lab, không sản phẩm nào có cặp `color=M`, nên truy vấn đó trả 0 hit.

**Đánh đổi:** nested object được Lucene biểu diễn bằng các Lucene document ẩn liên quan tới root document. Số nested object lớn có thể làm tăng kích thước index, chi phí truy vấn và cập nhật. Khi cập nhật một nested object trong `_source` của parent, Elasticsearch thường phải **lập chỉ mục lại root document và các nested object liên quan**, không có API cập nhật độc lập một nested object như một thực thể riêng.

### 7.3. Khi nào nên dùng object, nested hoặc document riêng?

| Nhu cầu | Gợi ý | Đổi lại |
|---|---|---|
| Một đối tượng seller trong mỗi product | `object` | Đơn giản; đổi seller phải cập nhật nhiều product |
| Mảng cặp thuộc tính cần ràng buộc cùng phần tử | `nested` | Tránh false positive; tăng số Lucene document/chi phí update |
| Danh sách tag đơn giản | Mảng `keyword` | Không cần `nested` |
| Mỗi child thay đổi độc lập rất thường xuyên | Document riêng hoặc mô hình khác | Có thêm lượt đọc/khả năng join/phối hợp dữ liệu |
| Cần query parent-child chuyên biệt | `join` trong cùng index nếu thật cần | Chi phí query, routing và giới hạn mô hình |

**Nested không đồng nghĩa phi chuẩn hóa.** Nó giải quyết vấn đề bảo toàn tương quan của các phần tử trong một mảng object; đồng thời có thể được dùng trong một read model phi chuẩn hóa.

## 8. Những phương án thay thế phi chuẩn hóa toàn phần

Một hệ thống có thể dùng nhiều mô hình song song, phù hợp các yêu cầu khác nhau.

### 8.1. Document tham chiếu + ghép ở ứng dụng

Index sản phẩm chỉ lưu:

~~~json
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth",
  "seller_id": "s-17"
}
~~~

Search API trả 20 sản phẩm; ứng dụng lấy **tập seller ID duy nhất** của 20 hit, dùng một truy vấn batch tới service/cache/seller index rồi ghép kết quả vào response.

Ưu điểm: một lần đổi tên seller chỉ sửa thực thể seller, giảm fan-out write. Nhược điểm: thêm lượt truy cập và xử lý ở ứng dụng; cần cache, batching, timeout, fallback và xử lý dữ liệu seller thiếu. Nếu cần **lọc toàn bộ search index theo seller name** trước khi phân trang, ghép sau khi lấy top 20 hit sẽ **không đảm bảo đúng tập kết quả**.

Một biến thể thực tế là nhân bản vài field cần filter/search trong product index, còn các field chỉ để hiển thị được lấy theo batch từ seller service.

### 8.2. Parent-child join trong cùng Elasticsearch index

Elasticsearch có **`join` field type**, cho phép mô hình parent-child trong **cùng một index**. Ví dụ seller làm parent, product làm child; các child phải được định tuyến **cùng shard với parent**, thường qua `routing=parent_id`. Query dùng `has_parent` hoặc `has_child`.

Lược đồ khái niệm:

~~~json
{
  "mappings": {
    "properties": {
      "seller_product": {
        "type": "join",
        "relations": {
          "seller": "product"
        }
      }
    }
  }
}
~~~

Khi tạo product child, phải chỉ định quan hệ parent và routing phù hợp; ví dụ metadata quan hệ có dạng `{"name":"product","parent":"s-17"}`. Parent-child **không phải JOIN SQL tự do giữa hai index**. Nó có overhead cho query, bộ nhớ và global ordinals, cần lưu ý routing/shard và giới hạn quan hệ. Elastic khuyến nghị tránh dùng join nhiều cấp hoặc lạm dụng join nếu có thể thiết kế document trực tiếp.

**Khi cân nhắc:** số child rất lớn so với parent, cập nhật parent thường xuyên, và lợi ích giảm fan-out update bù được chi phí query. Cần benchmark cụ thể trước khi chọn.

### 8.3. Separate search indices hoặc read models theo use case

Không bắt buộc một index phục vụ mọi màn hình:

- `products_search`: title, price, vài seller field cần filter, trọng tâm tìm sản phẩm.
- `sellers_search`: hồ sơ người bán, danh mục, chỉ số seller ở mức tổng hợp.
- `orders_search`: read model lịch sử đơn hàng, ưu tiên lọc theo khách hàng và thời gian.

Mỗi index được xây theo query pattern và SLA khác nhau. Đổi lại, pipeline đồng bộ, triển khai schema, quan sát độ mới và chi phí vận hành tăng. Đừng tạo quá nhiều index/shard nhỏ chỉ để mô phỏng bảng quan hệ: shard cũng có chi phí tài nguyên cố định.

### 8.4. Bảng quyết định

| Mô hình | Lợi thế đọc | Lợi thế cập nhật | Ràng buộc đáng chú ý |
|---|---|---|---|
| Phi chuẩn hóa seller vào product | Một search có thể trả đủ dữ liệu và filter theo field seller | Cập nhật fan-out khi seller đổi | Dữ liệu lặp, eventual consistency, reindex nhiều document |
| Chỉ lưu `seller_id`, ghép ở application | Đọc search đơn giản; thêm batch lookup cho dữ liệu seller | Đổi seller tại một nguồn | Lọc/sort toàn tập theo seller field khó nếu không index |
| `nested` trong product | Query đúng từng phần tử mảng object | Không có cập nhật độc lập từng nested item | Tăng Lucene doc và chi phí index/update root |
| Parent-child `join` | Có query theo quan hệ trong cùng index | Có thể đổi parent không cần reindex mọi child | Overhead query/memory, routing và cùng shard |
| Nhiều read model/index theo use case | Chuyên biệt hóa query/SLO | Cập nhật đúng view bị ảnh hưởng | Pipeline và vận hành phức tạp hơn |

## 9. Đồng bộ dữ liệu nguồn sang Elasticsearch

Phi chuẩn hóa chỉ đáng tin nếu có đường đồng bộ rõ ràng từ hệ thống có thẩm quyền.

### 9.1. Luồng sự kiện đề xuất

~~~mermaid
sequenceDiagram
    participant DB as Database nguồn
    participant O as Outbox / CDC
    participant P as Projector / Indexer
    participant ES as Elasticsearch
    participant Q as Search API

    DB->>DB: Commit thay đổi product/seller
    DB->>O: Phát sự kiện cùng transaction hoặc CDC
    O->>P: Delivery (có thể lặp)
    P->>P: Đọc source state và tạo search document
    P->>ES: Index / Update theo _id ổn định
    ES-->>P: Ack hoặc lỗi
    P->>P: Ghi checkpoint sau khi xử lý thành công
    Q->>ES: Search
    ES-->>Q: Document của snapshot hiện searchable
~~~

Các cơ chế thường dùng:

- **Transactional outbox**: ghi bản ghi nghiệp vụ và sự kiện outbox trong cùng transaction tại database; worker đẩy sự kiện sau commit.
- **CDC (Change Data Capture)**: đọc các thay đổi đã commit từ log của database và tạo sự kiện.
- **Polling định kỳ**: quét theo `updated_at` hoặc phiên bản thay đổi, dễ triển khai nhưng cần xử lý trễ và cạnh tranh.
- **Rebuild/reindex định kỳ**: tái tạo index khi có thay đổi schema lớn hoặc dữ liệu lệch; cần alias/cutover và đối soát.

Nếu hệ thống nguồn ghi thành công nhưng Elasticsearch tạm thời lỗi, dữ liệu search có thể cũ. Thiết kế cần **retry**, dead-letter queue (khi phù hợp), giám sát độ trễ và quy trình đối soát để không đánh mất thay đổi.

### 9.2. Sự kiện đến lặp, sai thứ tự và cập nhật cạnh tranh

Một event có thể được giao hai lần; sự kiện `seller_name_changed(v12)` có thể đến sau `seller_name_changed(v13)`. Nếu không kiểm soát, document trong index có thể bị ghi ngược về phiên bản cũ.

Các biện pháp:

1. Dùng **ID document ổn định** như `p-101`; index lại cùng ID để tránh tạo thêm document mới do delivery lặp.
2. Mỗi thực thể có **version đơn điệu tăng** hoặc sequence theo nguồn; bảo đảm projector không áp dụng event cũ lên state mới.
3. Nếu dùng Index API và external versioning, phải nắm rõ điều kiện phiên bản của API/cluster; không nhầm với `source_version` chỉ là trường trong `_source`.
4. Với cập nhật nhiều sản phẩm do seller thay đổi, cân nhắc **project lại từng product từ snapshot nguồn hiện hành** thay vì áp một event cũ không có điều kiện cho mọi document.
5. Chỉ checkpoint khi xử lý thành công theo chính sách delivery; có retry giới hạn, backoff và cảnh báo khi kẹt.
6. Định kỳ chạy **reconciliation**: so số lượng, mẫu hash/field quan trọng và độ mới theo nguồn.

**`retry_on_conflict` chỉ hỗ trợ một nhóm tình huống xung đột cập nhật**, không tự giải quyết sự kiện đến sai thứ tự theo nghiệp vụ. **`conflicts=proceed` không có nghĩa mọi document đều được cập nhật**.

### 9.3. Refresh và độ trễ quan sát

Ngay cả khi Elasticsearch xác nhận request ghi thành công, `_search` có thể chưa thấy thay đổi đến khi refresh. Vì vậy **độ trễ hiển thị** bao gồm ít nhất:

~~~text
DB commit
   → thời gian phát/lấy event
   → queue + projector
   → Elasticsearch index/update
   → refresh
   → search nhìn thấy bản mới
~~~

Không nên ép `refresh=true` cho mọi event production chỉ để giảm trễ đọc. Hãy đo và chọn `refresh_interval`, `refresh=wait_for` hoặc chiến lược đọc phù hợp với SLO. Đổi seller hàng loạt và ép refresh trên từng document sẽ làm chi phí ghi và segment/merge tăng không cần thiết.

### 9.4. Khi một seller bị xóa hoặc ẩn

Nếu seller bị khóa hoặc bị xóa, các product document vẫn có thể giữ `seller.verified` và `seller.name` cũ cho tới khi đồng bộ. Nếu dữ liệu này quyết định **quyền hiển thị hay chính sách bán hàng**, ứng dụng phải có cơ chế cập nhật/ẩn sản phẩm nhanh, kiểm soát ở tầng API hoặc xác thực lại từ hệ thống nguồn. Không coi cache/read model trễ là nguồn quyết định quyền cuối cùng.

## 10. Đo lường đánh đổi bằng workload đại diện

Cần so sánh ít nhất **hai mô hình** trên dữ liệu và truy vấn tương đương:

- **A — Denormalized:** product chứa seller summary; một search trả đủ dữ liệu.
- **B — Reference + batch hydration:** product chỉ giữ seller ID; search rồi batch lấy seller từ database/cache/Index khác.

Các giả thuyết cần đo:

| Chỉ số | Khi denormalize | Khi ghép ở application |
|---|---|---|
| Search API p50/p95/p99 | Có thể ít lượt round-trip hơn | Có thêm phụ thuộc lookup và cache |
| Tổng số backend calls | Thường thấp hơn cho product card | Có thêm batch lookup; tránh N+1 |
| Khả năng filter toàn tập theo seller city/name | Dễ nếu field đã index | Cần duplicate field, query khác hoặc chấp nhận giới hạn |
| Indexing throughput | Bị ảnh hưởng kích thước document và mapping | Document sản phẩm nhỏ hơn |
| Số document update do seller đổi | Theo số sản phẩm liên quan | Thường cập nhật seller một nơi |
| Dung lượng index | Tăng vì copy seller summary | Có thể nhỏ hơn ở product index |
| Độ trễ đồng bộ seller | Có thể phụ thuộc tác vụ fan-out | Phụ thuộc lookup/source |
| Độ phức tạp ứng dụng | Đơn giản tại read path, phức tạp tại write/projector | Phức tạp hơn ở read path |
| Cập nhật cạnh tranh | Có thể xuất hiện nhiều bản copy khác version | Cần chính sách cache invalidation và consistency |
| Truy vấn/aggregation theo trường seller | Elasticsearch xử lý trực tiếp | Có thể không thực hiện chính xác sau pagination |

### 10.1. Một benchmark có thể lặp lại

1. Tạo dữ liệu 100.000 sản phẩm, 2.000 seller và tỷ lệ sản phẩm/seller đại diện cho thực tế; bổ sung một nhóm seller lớn để kiểm tra dữ liệu lệch.
2. Chạy bộ search theo `title`, filter theo `seller.city`, category, price và aggregation; đo **p95 latency**, throughput, cache hit, CPU, heap, disk và số request tới các service.
3. Đổi thông tin 100 seller; đo số document cần reindex, thời gian đồng bộ đến khi mọi hit đã đổi tên, xung đột, retry, độ trễ queue và mức tăng merge/segment.
4. Thử tình huống Elasticsearch chậm hoặc tạm lỗi trong lúc DB tiếp tục ghi; kiểm tra backlog, hành vi ứng dụng và khả năng phục hồi.
5. Chạy lại với dữ liệu có seller chiếm 20–40% sản phẩm, vì phân bố thực tế hiếm khi đều.
6. So sánh tổng chi phí: resource Elasticsearch, lưu trữ, network, cache/DB, công vận hành và rủi ro stale data.

Không coi các con số sinh giả là kết quả production. Benchmark tốt phải mô phỏng **mô hình truy vấn, kích thước document, tần suất cập nhật, tỷ lệ tenant lớn và độ mới yêu cầu** của chính ứng dụng.

### 10.2. Một mô hình đánh giá định tính

Nếu `R` là số lượt đọc/giây, `W` là số sự kiện cập nhật thuộc tính dùng chung/giây, `F` là số document trung bình chịu ảnh hưởng mỗi sự kiện, thì:

~~~text
Denormalized:
  Read path: 1 search (với field đã index)
  Update work từ field dùng chung: xấp xỉ W × F document updates/giây

Reference + hydration:
  Read path: 1 search + batch seller lookup
  Update work từ field seller: xấp xỉ W seller updates/giây
~~~

Đây không phải công thức dự báo thời gian xử lý; một document update tốn tài nguyên khác nhau tùy kích thước, analyzer, nested fields, vector, shard, refresh và cache. Nó giúp nhận diện **hệ số fan-out `F`** là biến quan trọng trong quyết định denormalization.

## 11. Liên hệ với shard, nested, vector và relevance

### 11.1. Shard và routing không tự giải quyết chi phí nhân bản

Có thể dùng custom `_routing` theo seller để giảm số shard khi search theo seller. Nhưng nếu seller có 50.000 sản phẩm và tất cả document được đặt trên một primary shard, chính seller lớn có thể tạo **hot shard** khi cập nhật hàng loạt. Cần đo phân bố dữ liệu, write throughput, replica và query fan-out trước khi chọn custom routing.

Thêm replica có thể tăng khả năng đọc/khả dụng nhưng không tự chia một primary shard đang chịu tải ghi thành nhiều primary shard. Nếu thay routing hoặc số shard, kế hoạch reindex/migration cần xem xét riêng.

### 11.2. Nested có thể làm chi phí update lớn hơn

Một document sản phẩm có hàng trăm nested review hoặc thuộc tính thay đổi thường xuyên có thể trở nên đắt khi update root. Nested hữu ích để **bảo toàn ranh giới các object khi query**, nhưng không giải quyết nhu cầu cập nhật từng phần tử độc lập rẻ như một document riêng. Với child có vòng đời độc lập, cân nhắc tách index/documents hoặc thiết kế query khác.

### 11.3. Relevance và filter

Nếu đưa `seller.name` vào product document, ứng dụng có thể kết hợp `match title` và `match seller.name` trong Query DSL, nhưng phải điều chỉnh **boost** để tên seller không vô tình lấn át tên sản phẩm. Dữ liệu nhân bản giúp truy vấn thuận tiện hơn, đồng thời tạo thêm bề mặt cần tuning scoring.

Các field chỉ dùng làm điều kiện đúng/sai, ví dụ `seller.verified=true`, thường đặt trong `bool.filter`; relevance của phần tìm kiếm nên do field text/vector liên quan quyết định.

### 11.4. Vector search không miễn phí khi reindex

Nếu embedding được tính từ `title` và `description`, việc đổi tên seller **không nhất thiết** cần tạo lại vector nếu seller name không tham gia đầu vào embedding. Ngược lại, nếu embedding được tính từ chuỗi tổng hợp có cả seller name, một sự kiện đổi seller có thể làm phát sinh **hàng nghìn yêu cầu tạo embedding mới** ngoài chi phí cập nhật document.

Tách rõ:

- Field nào làm đầu vào cho vector embedding.
- Field nào chỉ là metadata filter.
- Field nào chỉ để hiển thị.
- Chính sách khi metadata thay đổi: có cần cập nhật vector hay chỉ cập nhật trường metadata?

Hãy đo lại indexing và merge trên cấu hình vector thực, vì chi phí khác nhiều so với index chỉ có field text/keyword.

## 12. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Product card hiển thị tên seller cũ | Event chưa chạy, queue backlog, refresh chưa xảy ra | Kiểm tra lag, trạng thái task, search với seller ID |
| `_update_by_query` trả HTTP 200 nhưng không cập nhật hết | Version conflicts hoặc failures | Đọc `version_conflicts`, `failures`, đối soát số document |
| Một seller lớn làm cluster nóng | Fan-out update lớn; skew theo seller/routing | Đo throughput theo seller, metrics shard, giới hạn task |
| Query attribute `color=M` khớp sai | Mảng `object` bị flatten làm mất tương quan | Dùng `nested` và `nested query` nếu cần |
| Chuyển `object` thành `nested` trên field hiện có bị lỗi | Không thể đổi tùy tiện kiểu đã lập chỉ mục | Tạo index mới với mapping đúng, reindex và cutover |
| Hai seller có tên giống nhau bị gộp sai | Dùng name làm khóa định danh | Filter/aggregation theo `seller.id` thay vì tên |
| Bulk indexing trả 200 nhưng thiếu sản phẩm | Item riêng trong Bulk thất bại | Kiểm tra `errors` và `items[*].error` |
| Search chậm sau khi nhúng nhiều field | Document lớn, nhiều nested, mapping và aggregation nặng | Đo `_source`, profile/query metrics, shard và cache |
| Cập nhật giá đã commit nhưng search còn giá cũ | Pipeline + refresh trễ hoặc event sai thứ tự | Đo source-to-search lag, version/reconciliation |
| Xác nhận đặt hàng theo giá/tồn search bị sai | Read model có độ trễ | Lấy giá và tồn cuối từ hệ thống giao dịch có thẩm quyền |
| Cần sort theo seller name nhưng field là `text` | Thiếu `keyword` subfield | Bổ sung mapping mới/reindex và dùng `seller.name.raw` |
| Ứng dụng Java gửi đúng document nhưng mapping sai | Schema từ template/dynamic mapping khác mong đợi | Kiểm tra `GET /{index}/_mapping`, phiên bản client và deployment |

## 13. Gợi ý triển khai trong Java/Spring Data Elasticsearch

Một cách giữ rõ ranh giới trách nhiệm là tách **entity nghiệp vụ** khỏi **search document** và một **projector** chuyên xây read model.

~~~java
// Mẫu dữ liệu minh họa. Cấu hình annotation/mapping Elasticsearch
// cần triển khai và kiểm chứng riêng theo phiên bản Spring Data.
public record SellerSummary(
    String id,
    String name,
    String city,
    boolean verified
) {}

public record ProductSearchDocument(
    String productId,
    String title,
    long priceMinor,
    boolean available,
    String categoryId,
    SellerSummary seller,
    long sourceVersion
) {}

public interface ProductSearchProjector {
    ProductSearchDocument project(String productId);
    void index(ProductSearchDocument document);
    void remove(String productId);
}
~~~

Một luồng có thể là:

1. Service nghiệp vụ cập nhật DB nguồn trong transaction.
2. Outbox hoặc CDC phát sự kiện `ProductChanged` / `SellerChanged`.
3. Projector đọc trạng thái dữ liệu nguồn đã commit, tính document theo hợp đồng mapping.
4. Elasticsearch Java API Client hoặc Spring Data Elasticsearch ghi bằng **ID ổn định**, áp dụng chính sách version/ordering khi cần.
5. Worker ghi checkpoint, đo latency và báo lỗi nếu đồng bộ thất bại.

**Khi SellerChanged:** không nhất thiết đưa toàn bộ seller payload để update hàng nghìn document bằng một script; projector có thể lấy danh sách product ID liên quan và **project lại document hoàn chỉnh**. Cách này thường dễ bảo đảm schema nhất quán hơn khi có nhiều field phái sinh, nhưng cần kiểm soát số request và tải DB. Đối với thay đổi đơn giản có thể dùng Update By Query nếu đã đánh giá concurrency và lỗi từng phần.

**Khi Search API trả kết quả:** DTO không nên mặc định dùng trực tiếp mọi field từ `_source` để ra quyết định bảo mật hoặc giao dịch. Controller xác thực identity, kiểm tra quyền tenant, giới hạn query size/aggregation, rồi trả dữ liệu đã được phép công khai.

## 14. Bài tập thực hành

1. Một seller có 10 sản phẩm, đổi tên 2 lần mỗi tuần. Nếu `seller.name` được nhân bản vào từng product document, ước lượng số document cần đồng bộ mỗi tuần. Điều gì thay đổi nếu seller có 100.000 sản phẩm?
2. Vì sao cách nhân bản seller name có thể giảm N+1 queries, nhưng vẫn cần cân nhắc cache/batch hydration trước khi kết luận hiệu năng?
3. Trong mảng `attributes=[{"key":"color","value":"black"},{"key":"size","value":"M"}]`, truy vấn `key=color` và `value=M` có gì sai nếu mapping là `object`? Hãy viết một `nested` query đúng.
4. Khi `seller.name` đổi, tại sao Update By Query không cho bạn một transaction ACID duy nhất trên mọi sản phẩm?
5. Vì sao `refresh=true` không đảm bảo rằng mọi sản phẩm liên quan đã được cập nhật nếu task có version conflict hoặc fail?
6. Với `seller.id=s-17`, hãy viết Query DSL tìm sản phẩm tên chứa Bluetooth, còn hàng, và aggregation theo category. Vì sao cần dùng field `keyword` cho ID?
7. Cách dùng `join` field trong Elasticsearch khác JOIN SQL giữa bảng seller và product như thế nào? Điều kiện routing của parent-child là gì?
8. Khi hệ thống dùng outbox/CDC, nên làm gì để tránh sự kiện v12 ghi đè trạng thái mới hơn v13?
9. Trường `seller.balance` thay đổi thường xuyên, ảnh hưởng quyền tài chính. Vì sao không nên dùng giá trị nhân bản trong Elasticsearch để quyết định giao dịch?
10. Nếu embedding sản phẩm được tạo từ title + seller name, đổi tên seller ảnh hưởng gì tới chi phí indexing? Thiết kế nào giảm fan-out?
11. So sánh hai mô hình denormalized và reference + batch hydration trên cùng bộ 100.000 document. Bạn sẽ đo những metric nào để quyết định?
12. Nêu kế hoạch đổi mapping `attributes` từ `object` sang `nested` mà không làm gián đoạn search API: index mới, reindex, validation, alias cutover và rollback.

## 15. Checklist trước khi chốt mô hình document

- [ ] Có danh sách **query phổ biến** và các field thực sự cần cho hit/filter/sort/aggregation.
- [ ] Biết những thực thể nào là **nguồn dữ liệu có thẩm quyền**; search document có thể tái tạo được.
- [ ] Đã ước lượng **số bản sao**, tần suất cập nhật và fan-out đối với từng field nhúng.
- [ ] Đã xác định SLA độ mới của dữ liệu, bao gồm event lag và refresh.
- [ ] Chọn `object` hay `nested` dựa trên ngữ nghĩa query của mảng object.
- [ ] Chỉ dùng `join` khi có dữ liệu và benchmark chứng minh lợi ích.
- [ ] Có phương án app-side batch lookup nếu một số field đổi quá thường xuyên.
- [ ] Mapping tường minh; phân biệt `text`, `keyword`, số, ngày và vector.
- [ ] Có ID ổn định, quy tắc version/ordering, retry/backoff, idempotency và reconciliation.
- [ ] Đã kiểm tra phản hồi Bulk/Update By Query từng phần và kế hoạch xử lý lỗi.
- [ ] Đã đo latency read, throughput write, storage, merge, queue lag và hot shards.
- [ ] Quyền truy cập/tenant được kiểm soát ở hệ thống bảo mật đáng tin, không chỉ bằng filter.
- [ ] Có chiến lược reindex, alias/cutover, sao lưu và khôi phục khi thay schema.
- [ ] Đã thử bằng Java/Spring Data Elasticsearch với đúng phiên bản API và mapping thực tế.

## 16. Tài liệu tham khảo

- [Elasticsearch — Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping): thiết kế field và data types.
- [Elasticsearch — Object field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/object): hành vi object và mảng object.
- [Elasticsearch — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested): bảo toàn tương quan các phần tử và chi phí của nested.
- [Elasticsearch — Join field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/parent-join): parent-child, routing và hạn chế của join.
- [Elasticsearch — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update): cập nhật document bằng `doc` và script.
- [Elasticsearch — Update By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query): thao tác cập nhật nhiều document, version conflicts, throttling và task.
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex): tái tạo dữ liệu khi đổi index/mapping.

**Ghi nhớ:** phi chuẩn hóa đưa các thuộc tính cần đọc vào document để tìm kiếm và lọc hiệu quả hơn, nhưng làm xuất hiện **bản sao** phải đồng bộ khi nguồn thay đổi. Càng nhiều document phụ thuộc một thuộc tính thường xuyên cập nhật, chi phí ghi và rủi ro dữ liệu cũ càng cao. Quyết định tốt phải dựa vào read/write workload, SLA độ mới, mapping chính xác, chiến lược đồng bộ và benchmark thay vì một mô hình áp dụng cho mọi trường hợp.
