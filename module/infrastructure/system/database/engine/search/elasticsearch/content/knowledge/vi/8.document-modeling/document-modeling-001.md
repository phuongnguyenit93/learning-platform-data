# Thiết kế document theo mẫu truy vấn và đơn vị cập nhật trong Elasticsearch

Thiết kế document là quyết định ảnh hưởng trực tiếp tới chất lượng tìm kiếm, chi phí cập nhật, độ phức tạp truy vấn và khả năng mở rộng của Elasticsearch. Một document JSON có thể biểu diễn một sản phẩm, một biến thể sản phẩm, một báo giá của nhà bán, một sự kiện hoặc một bản ghi đo đạc. Các cách chia này đều hợp lệ về cú pháp, nhưng không có cùng hiệu quả khi ứng dụng cần tìm kiếm, lọc, tổng hợp hay cập nhật dữ liệu.

Bài học thuộc chương **Mô hình tài liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng đến lập chỉ mục, tìm kiếm toàn văn và phân tích document qua mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Bài này tập trung vào một nguyên tắc nền tảng: **chọn ranh giới document dựa trên những gì thường được truy vấn cùng nhau và những gì cần cập nhật độc lập**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thực thể nghiệp vụ**, **document tìm kiếm**, **index** và **đơn vị cập nhật**.
2. Thu thập mẫu truy vấn thực tế để xác định dữ liệu nào nên nằm cùng một document.
3. So sánh cách biểu diễn dữ liệu liên quan bằng **trường phẳng**, **object**, **nested**, **flattened**, **join** hoặc **document riêng**.
4. Giải thích vì sao cập nhật một trường trong Elasticsearch thường làm lập chỉ mục lại document Lucene, và vì sao nested có chi phí cập nhật lớn.
5. Thiết kế mapping và Query DSL cho tình huống sản phẩm có nhiều nhà bán mà không khớp nhầm thuộc tính giữa các phần tử.
6. Quyết định khi nào nên **denormalize**, khi nào tách thành nhiều document/index, và cách kiểm soát độ trễ đồng bộ.
7. Đánh giá thiết kế bằng truy vấn thực tế, tốc độ cập nhật, cardinality, kích thước document và yêu cầu nhất quán.

## 2. Đơn vị document được chọn bằng hai câu hỏi

Trong cơ sở dữ liệu quan hệ, dữ liệu thường được chuẩn hóa thành các bảng như `products`, `sellers`, `offers`, `inventory`. Elasticsearch cho phép lưu một phần dữ liệu liên quan cạnh nhau trong JSON, nhưng không cung cấp phép `JOIN` quan hệ tổng quát tương đương SQL cho mọi truy vấn phân tán.

Khi chọn một document, hãy trả lời đồng thời:

- **Mẫu truy vấn (query pattern):** Người dùng cần tìm, lọc, sắp xếp và hiển thị những trường nào **trong cùng một lần tìm kiếm**?
- **Đơn vị cập nhật (update unit):** Trường nào thay đổi cùng nhau, trường nào thay đổi độc lập, và có cần xử lý xung đột giữa những thay đổi đồng thời hay không?

Ví dụ trang bán hàng cần tìm “điện thoại Galaxy, đang có hàng, giá dưới 20 triệu”; tiêu đề, danh mục, báo giá và tồn kho đều ảnh hưởng kết quả. Nhưng tiêu đề sản phẩm có thể chỉ đổi vài lần mỗi tháng, trong khi tồn kho cập nhật hàng trăm lần một ngày. Gộp toàn bộ dữ liệu vào một document giúp truy vấn thuận tiện nhưng có thể buộc cập nhật lại document lớn chỉ vì một đơn vị tồn kho đổi.

**Một document Elasticsearch không nhất thiết tương đương một row SQL hoặc một thực thể domain.** Nó thường là một **read model** hoặc một bản chiếu phục vụ truy vấn. Một thực thể nghiệp vụ có thể sinh nhiều search document, và một search document có thể mang dữ liệu tổng hợp từ nhiều bảng nguồn.

## 3. Từ yêu cầu nghiệp vụ đến ma trận truy vấn và cập nhật

Trước khi viết mapping, liệt kê các thao tác phổ biến và điều kiện đúng/sai của chúng.

| Nhu cầu | Trường tham gia | Mức độ thường xuyên | Hàm ý thiết kế |
|---|---|---|---|
| Tìm theo tên và mô tả | `title`, `description`, `brand` | Cao | Để dữ liệu văn bản trong document trả về kết quả; dùng `text`/multi-field thích hợp |
| Lọc theo danh mục và giá | `category`, `min_active_price_vnd` | Cao | Có thể đưa thông tin tổng hợp thành trường số/keyword để filter nhanh |
| Chỉ lấy báo giá đang hoạt động của cùng một nhà bán | `offers.seller_id`, `offers.status`, `offers.price_vnd` | Trung bình | Phải giữ **quan hệ giữa các thuộc tính của một phần tử**; cân nhắc `nested` hoặc document báo giá riêng |
| Hiển thị một thẻ kết quả sản phẩm | `product_id`, `title`, `thumbnail`, `min_active_price_vnd` | Cao | Tạo read model đủ thông tin; tránh đọc thêm nhiều nguồn trên mỗi hit |
| Cập nhật tồn kho của một nhà bán | `seller_id`, `stock` | Rất cao | Cân nhắc tách offer/inventory khỏi document sản phẩm lớn |
| Chỉnh tên/brand sản phẩm | `title`, `brand` | Thấp | Có thể cập nhật một search document hoặc phát sự kiện tái xây dựng |
| Thống kê số sản phẩm theo brand | `brand`, `product_id` | Cao | Một hit nên đại diện một sản phẩm nếu muốn đếm sản phẩm trực tiếp |
| Thống kê số báo giá theo trạng thái | `seller_id`, `status` | Trung bình | Document báo giá riêng thuận tiện hơn nếu đơn vị thống kê là offer |

Từ bảng trên, có thể đánh giá một số câu hỏi bắt buộc:

1. **Kết quả trả về là gì?** Một hit đại diện cho một sản phẩm, báo giá, cửa hàng hay sự kiện?
2. **Điều kiện nào phải đúng trên cùng một phần tử?** Ví dụ giá và trạng thái phải thuộc cùng nhà bán.
3. **Trường nào thay đổi với tốc độ khác nhau?** Tồn kho nhanh hơn tên và mô tả bao nhiêu lần?
4. **Cần nhất quán tới mức nào?** Giá hiển thị chậm vài giây có chấp nhận được không? Còn số dư hoặc quyết định thanh toán?
5. **Có bao nhiêu phần tử lặp bên trong một document?** Một sản phẩm có 3 hay 100.000 offer?
6. **Tổng hợp sẽ đếm gì?** Document sản phẩm, báo giá hay số lần phát sinh sự kiện?

Không nên quyết định chỉ vì JSON có thể lồng mọi thứ. Cần đánh giá đồng thời **chi phí đọc, chi phí ghi và ngữ nghĩa kết quả**.

## 4. Các kiểu mô hình document và trade-off

### 4.1. Trường phẳng (*flat document*)

Một document giữ các thuộc tính cần hiển thị và tìm kiếm của một sản phẩm:

```json
{
  "product_id": "p-101",
  "title": "Điện thoại Galaxy S24 256GB",
  "brand": "samsung",
  "category": "dien-thoai",
  "min_active_price_vnd": 15900000,
  "available": true
}
```

Ưu điểm: đơn giản, dễ `match` trên tên, `term` trên danh mục, `range` trên giá, sort theo `min_active_price_vnd`; một hit thường tương ứng một sản phẩm. Nhược điểm: các trường như giá thấp nhất và trạng thái sẵn hàng là **giá trị suy diễn**, phải được cập nhật khi dữ liệu báo giá thay đổi.

### 4.2. Object và mảng object

Cách lưu tự nhiên của JSON là đưa các báo giá vào trường `offers`:

```json
{
  "product_id": "p-101",
  "offers": [
    { "seller_id": "seller-a", "status": "inactive", "price_vnd": 11900000 },
    { "seller_id": "seller-b", "status": "active",   "price_vnd": 15900000 }
  ]
}
```

Nếu `offers` có mapping kiểu **`object`** thông thường, Elasticsearch có thể làm phẳng các thuộc tính thành các danh sách giá trị theo trường, ví dụ `offers.seller_id = [seller-a, seller-b]` và `offers.status = [inactive, active]`. Khi kết hợp hai điều kiện độc lập, Elasticsearch không tự giữ mối quan hệ “cùng offer”.

Truy vấn sau có nguy cơ **khớp sai** với document trên nếu `offers` chỉ là `object`:

```http
GET /products_objects/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "offers.seller_id": "seller-a" } },
        { "term": { "offers.status": "active" } }
      ]
    }
  }
}
```

Trong dữ liệu ví dụ, seller-a **inactive** và seller-b mới **active**, nhưng hai điều kiện có thể được đáp ứng bởi **hai phần tử khác nhau**. `object` phù hợp khi không cần ràng buộc thuộc tính cùng phần tử hoặc chỉ có một object cố định.

### 4.3. Nested: giữ ranh giới từng phần tử lặp

Khi `offers` được mapping là **`nested`**, mỗi phần tử của mảng được lập chỉ mục dưới dạng một Lucene document ẩn, gắn với document cha. `nested query` kiểm tra điều kiện trên **cùng một nested object**, giúp tránh lỗi đối sánh chéo.

Ưu điểm: một sản phẩm là một hit ở cấp cha; có thể lọc theo quan hệ seller/status/price chính xác và dùng `inner_hits` để biết offer nào khớp. Hạn chế: tăng số Lucene document; nested query/aggregation có thêm chi phí, và **cập nhật một nested offer thường phải lập chỉ mục lại cả khối document cha cùng nested children**.

### 4.4. Document riêng: mỗi offer là một đơn vị ghi

Nếu tồn kho/giá của từng offer đổi liên tục, có thể xây dựng index mà **mỗi document đại diện một offer**:

```json
{
  "offer_id": "p-101_seller-b",
  "product_id": "p-101",
  "seller_id": "seller-b",
  "status": "active",
  "stock": 6,
  "price_vnd": 15900000,
  "product_title": "Điện thoại Galaxy S24 256GB"
}
```

Ưu điểm: sửa một offer không phải ghi lại mọi offer của sản phẩm; số liệu “đếm offer” dễ diễn giải; document nhỏ hơn. Hạn chế: tìm một sản phẩm cùng tất cả offer và trả một kết quả duy nhất cần **ghép ở ứng dụng**, denormalize thuộc tính sản phẩm, hoặc áp dụng kỹ thuật khác; một sản phẩm có 10 offer tạo 10 hit nếu không xử lý nhóm. Việc nhân bản `product_title` khiến đổi tên sản phẩm phải cập nhật nhiều offer document.

### 4.5. Các lựa chọn khác

| Mô hình | Lý do chọn | Cần lưu ý |
|---|---|---|
| **Flat/denormalized** | Truy vấn một document nhanh, cấu trúc ít lồng nhau | Thông tin lặp hoặc giá trị tổng hợp có thể cũ |
| **Object** | Dữ liệu cấu trúc đơn giản, không cần ràng buộc nhiều object cùng nhóm | Mảng object có thể khớp chéo thuộc tính |
| **Nested** | Điều kiện trên cùng phần tử con; hiển thị một document cha | Write amplification, nested query và nested aggregation tốn tài nguyên hơn |
| **Separate document/index** | Thực thể con ghi/đọc độc lập, vòng đời khác nhau | Không có JOIN phân tán tổng quát; cần mô hình read-side hoặc ghép kết quả |
| **Flattened** | Dữ liệu khóa/giá trị linh hoạt, ví dụ thuộc tính tùy biến nhiều tên | Không tương đương nested; giá trị thường mang ngữ nghĩa keyword, không thay numeric mapping chuyên dụng |
| **Join field (parent-child)** | Quan hệ cha/con trong cùng index mà child cần cập nhật độc lập | Ràng buộc routing cùng shard; query join tốn bộ nhớ/tính toán; thường chỉ dùng khi có lý do mạnh |

**Không có mô hình tốt nhất cho mọi hệ thống.** Quyết định phụ thuộc truy vấn trội, tốc độ cập nhật, giới hạn tài nguyên và yêu cầu nhất quán.

## 5. Ví dụ xuyên suốt: một sản phẩm có nhiều báo giá

Giả sử ứng dụng có những yêu cầu:

- Trang tìm kiếm trả về **một thẻ cho mỗi sản phẩm**.
- Có thể tìm “Galaxy S24” theo tên, lọc danh mục `dien-thoai` và giá bán khả dụng.
- Người dùng chọn **seller-b còn hoạt động**, giá không quá 16 triệu; các điều kiện phải thuộc cùng offer.
- Giá, trạng thái và tồn kho của từng offer có thể cập nhật độc lập.
- Bộ phận vận hành cần dashboard số lượng sản phẩm theo danh mục; đội kinh doanh đôi khi cần số lượng offer.

Để minh họa đúng ngữ nghĩa lọc, trước tiên dùng **một document sản phẩm với `offers` nested**. Sau đó phân tích khi nào mô hình này cần tách vì tần suất cập nhật.

### 5.1. Tạo index và mapping cho read model sản phẩm

Các lệnh dưới đây là REST API dùng trong **Kibana Dev Tools/Elasticsearch Console** của một cluster thử nghiệm. Index `products_model_demo` là tên riêng cho bài học.

```http
PUT /products_model_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "min_active_price_vnd": { "type": "long" },
      "available": { "type": "boolean" },
      "updated_at": { "type": "date" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller_id": { "type": "keyword" },
          "status": { "type": "keyword" },
          "price_vnd": { "type": "long" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Giải thích mapping:

| Trường | Kiểu | Vai trò truy vấn/cập nhật |
|---|---|---|
| `product_id` | `keyword` | Định danh bền vững; thường dùng làm `_id` và khóa đồng bộ |
| `title` | `text` | Full-text search với `match`/`multi_match` |
| `title.raw` | `keyword` | Khớp hoặc sort theo tên nguyên giá trị khi thực sự cần |
| `brand`, `category` | `keyword` | Filter và aggregation theo nhãn chuẩn hóa |
| `min_active_price_vnd` | `long` | Giá thấp nhất trong các offer hợp lệ, phục vụ sort/filter nhanh |
| `available` | `boolean` | Trạng thái suy diễn để lọc nhanh |
| `updated_at` | `date` | Theo dõi thời điểm bản chiếu được cập nhật |
| `offers` | `nested` | Giữ đúng các trường thuộc cùng một nhà bán |

`dynamic: "strict"` giúp phát hiện tên field ngoài thiết kế khi ingest; dữ liệu sai field sẽ bị từ chối thay vì tự sinh mapping ngoài ý muốn. Đổi lại, tiến hóa schema cần được quản lý chủ động.

Trường `min_active_price_vnd` và `available` là **dữ liệu suy diễn** từ tập offers: phải định nghĩa rõ công thức, ví dụ chỉ tính offer có `status = active` và `stock > 0`. Nếu định nghĩa thay đổi, cần xây dựng lại document bị ảnh hưởng. Elasticsearch không tự tính và duy trì các trường tổng hợp này chỉ vì mảng nested đã thay đổi.

### 5.2. Ghi một document

```http
PUT /products_model_demo/_doc/p-101?refresh=wait_for
{
  "product_id": "p-101",
  "title": "Điện thoại Galaxy S24 256GB",
  "description": "Điện thoại chụp ảnh đẹp và màn hình sáng",
  "brand": "samsung",
  "category": "dien-thoai",
  "min_active_price_vnd": 15900000,
  "available": true,
  "updated_at": "2026-11-29T09:00:00Z",
  "offers": [
    {
      "seller_id": "seller-a",
      "status": "inactive",
      "price_vnd": 11900000,
      "stock": 0
    },
    {
      "seller_id": "seller-b",
      "status": "active",
      "price_vnd": 15900000,
      "stock": 6
    }
  ]
}
```

Với `_id = p-101`, mỗi lần upsert toàn bộ sản phẩm theo ID có thể cập nhật cùng thực thể tìm kiếm. `refresh=wait_for` giúp bài thực hành nhìn thấy document bằng search ngay sau phản hồi; dùng chính sách refresh hợp lý trong ứng dụng có tải ghi lớn.

### 5.3. Tìm sản phẩm theo nội dung và giá tổng hợp

```http
GET /products_model_demo/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Galaxy S24" } }
      ],
      "filter": [
        { "term": { "category": "dien-thoai" } },
        { "term": { "available": true } },
        {
          "range": {
            "min_active_price_vnd": {
              "lte": 16000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "min_active_price_vnd": "asc" }
  ]
}
```

Mô hình này cho phép điều kiện filter và sort trên trường ở cấp sản phẩm, không cần mở từng offer trong mọi truy vấn trang danh sách. Tuy nhiên, nếu thông tin `min_active_price_vnd` cập nhật trễ so với giá thực, kết quả cũng trễ theo. Đơn vị thanh toán cần kiểm tra lại giá/tồn kho trên nguồn giao dịch trước khi chốt đơn.

### 5.4. Tìm đúng offer thuộc cùng nhà bán

Yêu cầu: “sản phẩm có báo giá **seller-b**, **active**, **stock > 0**, **price <= 16 triệu**”. Dùng `nested query` để mọi điều kiện áp dụng lên **cùng một phần tử**:

```http
GET /products_model_demo/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "score_mode": "none",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller_id": "seller-b" } },
            { "term": { "offers.status": "active" } },
            { "range": { "offers.stock": { "gt": 0 } } },
            { "range": { "offers.price_vnd": { "lte": 16000000 } } }
          ]
        }
      },
      "inner_hits": {
        "size": 3
      }
    }
  }
}
```

Với dữ liệu mẫu, `p-101` khớp vì seller-b có giá 15.900.000 VND và tồn kho 6. `inner_hits` cho biết nested offer nào gây ra match, hữu ích nếu giao diện phải hiển thị đúng báo giá của nhà bán.

Nếu đổi điều kiện `offers.seller_id` thành `seller-a` nhưng giữ `status = active`, query phải **không trả về p-101**, vì seller-a đang inactive. Đây chính là tình huống mảng `object` thường khiến kết quả sai.

**Điểm đánh đổi:** nested bảo toàn tương quan trường trong truy vấn nhưng tạo thêm Lucene document ẩn. Nếu có 1 sản phẩm và 2 nested offers, Lucene lưu nhiều document nội bộ cho block đó dù ở cấp Elasticsearch bạn vẫn nhìn thấy **một hit sản phẩm**.

### 5.5. Phân biệt aggregation sản phẩm và aggregation nested offer

Đếm sản phẩm theo brand ở cấp cha:

```http
GET /products_model_demo/_search
{
  "size": 0,
  "aggs": {
    "products_by_brand": {
      "terms": { "field": "brand" }
    }
  }
}
```

Khi cần đếm **offer theo trạng thái**, đi vào nested scope:

```http
GET /products_model_demo/_search
{
  "size": 0,
  "aggs": {
    "all_offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_status": {
          "terms": { "field": "offers.status" }
        }
      }
    }
  }
}
```

Ở ví dụ, aggregation cấp cha có 1 sản phẩm brand `samsung`; aggregation nested đếm 2 offer (1 active, 1 inactive). **Không được diễn giải `doc_count` trong nested aggregation như số sản phẩm.** Nếu muốn quay về thống kê cha từ các bucket nested, tìm hiểu `reverse_nested`.

## 6. Đơn vị cập nhật: chi phí của nested và denormalization

### 6.1. Update chỉ một trường vẫn có thể tốn nhiều công việc

Elasticsearch hỗ trợ `_update` để chỉ gửi trường cần sửa:

```http
POST /products_model_demo/_update/p-101
{
  "doc": {
    "description": "Điện thoại có camera tốt và màn hình sáng",
    "updated_at": "2026-11-29T09:05:00Z"
  }
}
```

Đây là **partial update ở API**, nghĩa là ứng dụng không phải gửi lại toàn bộ JSON. Nhưng ở tầng Lucene, document đã lập chỉ mục về cơ bản được thay bằng một phiên bản mới: Elasticsearch đọc/biến đổi `_source` rồi lập chỉ mục lại kết quả; với nested, block parent và children liên quan cũng bị ảnh hưởng. Vì vậy **partial update không đồng nghĩa cập nhật tại chỗ đúng vài byte trên đĩa**.

Các hệ quả:

- Document lớn làm tăng chi phí serialize, parse, indexing và I/O mỗi lần sửa.
- Một mảng nested dài làm tăng số Lucene document nội bộ phải xây dựng lại.
- Nhiều client cùng sửa những nested child khác nhau vẫn có thể tranh chấp **cùng parent document**.
- Update thường xuyên làm phát sinh phiên bản document cũ cần xử lý qua vòng đời segment/merge.

### 6.2. Ví dụ sửa tồn kho nested

Có thể dùng Painless script để sửa một phần tử nested trong `_source`; ví dụ cập nhật tồn kho seller-b:

```http
POST /products_model_demo/_update/p-101
{
  "script": {
    "lang": "painless",
    "source": "for (def offer : ctx._source.offers) { if (offer.seller_id == params.seller_id) { offer.stock = params.stock; break; } }",
    "params": {
      "seller_id": "seller-b",
      "stock": 4
    }
  }
}
```

Lệnh thay đổi `stock` trong `_source`, nhưng vẫn cần lập chỉ mục lại document cùng các nested children liên quan. Nếu giá trị `available` hoặc `min_active_price_vnd` cần thay đổi theo kết quả mới, script/logic đồng bộ phải cập nhật các trường suy diễn đó một cách nhất quán. Không tự mặc định Elasticsearch có trigger tính lại các trường tổng hợp.

Mọi dữ liệu nghiệp vụ đưa vào script nên thông qua `params`, tránh nối chuỗi script từ đầu vào không tin cậy. Với bài toán tồn kho có nhiều giao dịch đồng thời, không nên coi Elasticsearch là nơi duy nhất đảm bảo trừ tồn kho có tính giao dịch.

### 6.3. Đơn vị ghi độc lập quyết định ranh giới document

Giả sử một sản phẩm có 1.000 offer và mỗi offer đổi giá 20 lần/giờ. Một parent document chứa toàn bộ 1.000 nested offers sẽ phải xử lý lượng công việc ghi rất lớn khi từng offer đổi. Trong bối cảnh đó, **mỗi offer là một document độc lập** thường có lợi hơn.

Ngược lại, nếu mỗi sản phẩm chỉ có tối đa 3 offer, ít khi cập nhật, và ứng dụng luôn cần tất cả offer trong một thẻ kết quả, nested có thể là lựa chọn hợp lý. Quyết định phải dựa trên **phân bố thực tế** (trung vị và trường hợp có nhiều offer nhất), không chỉ dựa vào trung bình.

## 7. Tách offer thành document riêng khi tốc độ cập nhật cao

Một phương án khác là lưu từng offer trong index `offers_model_demo`, đồng thời vẫn duy trì một read model sản phẩm tối giản phục vụ trang kết quả. Điều này thường là **hai bản chiếu của cùng nguồn nghiệp vụ**, với quy tắc đồng bộ rõ ràng.

### 7.1. Mapping cho offer document

```http
PUT /offers_model_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "offer_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "seller_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "stock": { "type": "integer" },
      "price_vnd": { "type": "long" },
      "product_title": { "type": "text" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Chèn một offer có ID ổn định:

```http
PUT /offers_model_demo/_doc/p-101_seller-b?refresh=wait_for
{
  "offer_id": "p-101_seller-b",
  "product_id": "p-101",
  "seller_id": "seller-b",
  "status": "active",
  "stock": 6,
  "price_vnd": 15900000,
  "product_title": "Điện thoại Galaxy S24 256GB",
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Với mô hình này, cập nhật `stock` của seller-b chỉ tác động đến **offer document tương ứng**, không phải toàn bộ offers của sản phẩm:

```http
POST /offers_model_demo/_update/p-101_seller-b
{
  "doc": {
    "stock": 4,
    "updated_at": "2026-11-29T09:05:00Z"
  }
}
```

Partial update vẫn phải lập chỉ mục lại **offer document**, nhưng đơn vị dữ liệu nhỏ và không buộc tái xây dựng toàn bộ sibling offers.

### 7.2. Truy vấn offer theo các điều kiện cùng document

```http
GET /offers_model_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "product_id": "p-101" } },
        { "term": { "seller_id": "seller-b" } },
        { "term": { "status": "active" } },
        { "range": { "stock": { "gt": 0 } } },
        { "range": { "price_vnd": { "lte": 16000000 } } }
      ]
    }
  }
}
```

Vì mỗi offer là một document, các điều kiện nằm cùng document mà không cần `nested`. Đổi lại, một sản phẩm có nhiều offer tạo nhiều hits nếu query không giới hạn seller hoặc không gom nhóm ở tầng ứng dụng.

### 7.3. Muốn một hit cho mỗi sản phẩm thì sao?

Có một vài lựa chọn:

1. **Search index sản phẩm:** duy trì một document/product chứa các trường tìm kiếm và tổng hợp như `min_active_price_vnd`. Trang kết quả truy vấn index này; khi xem chi tiết hoặc đặt hàng, đọc offers từ index/nguồn tương ứng.
2. **Denormalize dữ liệu sản phẩm vào offer:** mỗi offer có `product_title`/`brand` để tìm kiếm, rồi gom hits theo `product_id` ở ứng dụng. Đổi tiêu đề sản phẩm đòi cập nhật nhiều offer documents.
3. **Field collapsing:** nếu `product_id` là keyword có doc values, `collapse` có thể giới hạn hits về một hit đại diện cho mỗi product ID. Tuy nhiên **`hits.total` và aggregation không tự trở thành tổng số product duy nhất**; cần thiết kế thống kê riêng.
4. **Join field parent-child:** cân nhắc khi child thật sự cần cập nhật độc lập trong cùng index mà vẫn cần một số truy vấn quan hệ cha/con; chấp nhận chi phí join và yêu cầu routing.

Ví dụ collapse khi search trên offer:

```http
GET /offers_model_demo/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "product_title": "Galaxy S24" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "collapse": {
    "field": "product_id"
  }
}
```

Với dữ liệu có nhiều offer/product, `collapse` thay đổi cách chọn **hits hiển thị**, không phải phép gộp tất cả các trường hoặc một phép JOIN hai index. Muốn sắp theo **giá thấp nhất trong mỗi nhóm sản phẩm** và có pagination/aggregation chính xác, cần xác định ngữ nghĩa cụ thể rồi chọn read model phù hợp.

## 8. Join field: trường hợp ngoại lệ cần cân nhắc kỹ

Elasticsearch hỗ trợ kiểu `join` để biểu diễn parent-child **trong cùng một index**. Child có thể là document độc lập, nhưng parent và child liên quan **phải nằm cùng shard**, thường bằng routing theo parent. Các query như `has_child` và `has_parent` có chi phí cao hơn nhiều trường hợp denormalized/nested; việc duy trì global ordinals và phân bố dữ liệu cũng ảnh hưởng hiệu năng.

Ví dụ mapping tối giản:

```http
PUT /catalog_join_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "price_vnd": { "type": "long" },
      "relation": {
        "type": "join",
        "relations": {
          "product": "offer"
        }
      }
    }
  }
}
```

Document cha và con:

```http
PUT /catalog_join_demo/_doc/p-101
{
  "product_id": "p-101",
  "title": "Điện thoại Galaxy S24 256GB",
  "relation": "product"
}

PUT /catalog_join_demo/_doc/p-101_seller-b?routing=p-101
{
  "product_id": "p-101",
  "price_vnd": 15900000,
  "relation": {
    "name": "offer",
    "parent": "p-101"
  }
}
```

Query parent có child phù hợp:

```http
GET /catalog_join_demo/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "range": {
          "price_vnd": {
            "lte": 16000000
          }
        }
      },
      "score_mode": "none"
    }
  }
}
```

Đây là minh họa cơ chế, **không phải khuyến nghị mặc định**. Khi dùng join, cần quản lý cùng shard, routing khi cập nhật/xóa child, giới hạn quan hệ, chi phí truy vấn và hồi phục. Không thể dùng `join` như một cách nối hai index tùy ý. Các hệ thống có quan hệ đơn giản và số lượng child nhỏ thường nên so sánh với nested/denormalization trước.

## 9. Khi nào dùng `flattened`, `nested` hay field tường minh?

Nhiều hệ thống sản phẩm có tập thuộc tính tùy biến như:

```json
{
  "attributes": {
    "color": "black",
    "storage": "256GB",
    "network": "5G"
  }
}
```

Nếu mỗi danh mục có hàng trăm khóa khác nhau, việc tự động tạo field mapping cho mọi khóa có thể gây **mapping explosion**. Kiểu `flattened` (trên các phiên bản hỗ trợ) là lựa chọn để index một tập key/value linh hoạt mà không sinh một field mapping riêng cho từng khóa.

Tuy nhiên:

- `flattened` không giữ ngữ nghĩa **mảng object có nhiều phần tử** như `nested`.
- Giá trị được xử lý với hành vi gần với keyword; không nên mặc định truy vấn số học `range` trên chuỗi `"100"` và `"20"` giống so sánh `long`.
- Những field quan trọng đối với sort/filter số, ngày, địa lý hoặc relevance thường nên được mapping **tường minh**, còn thuộc tính phát sinh ít dùng có thể đưa vào `flattened` nếu phù hợp.
- Cần giới hạn kích thước/tổ hợp khóa và xác định chính sách validate dữ liệu ngay ở pipeline ingest.

Ví dụ kết hợp field chính và flattened:

```http
PUT /catalog_attributes_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "attributes": { "type": "flattened" }
    }
  }
}
```

Thiết kế này phù hợp khi ứng dụng cần filter nhanh trên giá bằng kiểu số, đồng thời có nhiều nhãn tùy biến ít quan trọng. Không dùng `flattened` chỉ vì muốn tránh phân tích yêu cầu dữ liệu.

## 10. Tách mô hình ghi nghiệp vụ khỏi mô hình tìm kiếm

Đối với hệ thống bán hàng, **nguồn dữ liệu giao dịch** thường là nơi quyết định chính thức về giá, tồn kho, đơn hàng và các quy tắc nhất quán. Elasticsearch đóng vai trò **search/read projection** được cập nhật từ nguồn đó.

Một luồng dữ liệu điển hình:

```mermaid
flowchart LR
    A["Transactional database / domain service"] --> B["Change event / CDC / outbox"]
    B --> C["Projection builder"]
    C --> D["Product search index"]
    C --> E["Offer search index"]
    U["Search API"] --> D
    U --> E
    P["Checkout / inventory API"] --> A
```

**Ý nghĩa:** người dùng có thể tìm nhanh bằng read model; thao tác cần độ chính xác giao dịch (chốt giá, trừ tồn kho) vẫn cần xác nhận ở dịch vụ nguồn. Search index có thể cập nhật **eventually consistent**, và độ trễ đồng bộ cần được đo/giám sát.

### 10.1. Thiết kế event để có thể tái lập projection

- Dùng **ID ổn định** làm `_id`, ví dụ `product_id` hoặc `product_id + seller_id`, để giảm tạo trùng khi xử lý sự kiện lại.
- Định nghĩa **thứ tự thay đổi** (version, timestamp đáng tin cậy hoặc sequence riêng của nguồn) để sự kiện cũ không ghi đè trạng thái mới.
- Có xử lý retry, dead-letter queue và replay khi mapping hoặc pipeline thay đổi.
- Cần khả năng **rebuild toàn bộ read model** từ nguồn chuẩn hoặc lịch sử sự kiện đủ đầy.
- Xử lý xóa nghiệp vụ rõ ràng: xóa hoặc đánh dấu không còn hiệu lực trong index, không để document “mồ côi”.
- Phân biệt **đồng bộ thành công** với **search visibility**; Elasticsearch gần thời gian thực và có chu kỳ refresh.

Nếu sự kiện giá và tồn kho của cùng offer đến lệch thứ tự, cập nhật từng field không có kiểm soát có thể tạo tổ hợp giá/tồn kho chưa bao giờ tồn tại ở nguồn. Thiết kế event cần nêu rõ **snapshot trạng thái** hay **delta**, quyền quyết định phiên bản và thứ tự xử lý.

### 10.2. Dùng version để ngăn cập nhật cũ

Elasticsearch hỗ trợ các cơ chế kiểm soát cạnh tranh như `if_seq_no` và `if_primary_term`. Ví dụ đọc document hiện tại:

```http
GET /products_model_demo/_doc/p-101
```

Lấy `_seq_no` và `_primary_term` từ phản hồi, sau đó dùng cặp giá trị này trong yêu cầu cập nhật:

```http
PUT /products_model_demo/_doc/p-101?if_seq_no=<SEQ_NO>&if_primary_term=<PRIMARY_TERM>
{
  "product_id": "p-101",
  "title": "Điện thoại Galaxy S24 256GB",
  "description": "Điện thoại có camera tốt và màn hình sáng",
  "brand": "samsung",
  "category": "dien-thoai",
  "min_active_price_vnd": 15900000,
  "available": true,
  "updated_at": "2026-11-29T09:10:00Z",
  "offers": [
    {
      "seller_id": "seller-a",
      "status": "inactive",
      "price_vnd": 11900000,
      "stock": 0
    },
    {
      "seller_id": "seller-b",
      "status": "active",
      "price_vnd": 15900000,
      "stock": 4
    }
  ]
}
```

Hai tham số trong dấu ngoặc nhọn là **placeholder cần thay bằng số thật** từ phản hồi GET. Nếu document đã bị client khác thay đổi, thao tác có thể trả `409 version_conflict_engine_exception`. OCC giúp tránh ghi đè một cách mù quáng; nó **không tự đảm bảo** rằng sự kiện từ hệ thống nguồn được xử lý theo đúng thứ tự nghiệp vụ. Với CDC/event stream, vẫn cần quy tắc version từ nguồn hoặc projection logic chống sự kiện đến muộn.

## 11. Thiết kế cho query và aggregation

### 11.1. Một hit là một đơn vị được đếm

Nếu index sản phẩm có 100 document và mỗi document có 3 offer, `terms aggregation` trên `brand` ở cấp sản phẩm có thể đếm 100 sản phẩm. Nếu mỗi offer là document riêng và có `brand` denormalized, aggregation tương tự sẽ đếm tới 300 **offer documents**. Hai số trả lời hai câu hỏi khác nhau.

Muốn số lượng sản phẩm duy nhất trên index offer, có thể dùng `cardinality` của `product_id`, nhưng đây là phép **ước lượng**, không tự đồng nghĩa đếm chính xác toàn bộ ID trong trường hợp lớn. Muốn báo cáo chính xác, cân nhắc read model với một document/product hoặc một pipeline thống kê riêng.

### 11.2. Một query có thể cần nhiều projection

Ví dụ trang thương mại điện tử:

1. Search trên `products_model_demo` để tìm sản phẩm theo tên, brand, category và sắp giá dự kiến.
2. Từ một trang hits có `product_id`, đọc thông tin offer hiện tại cho **các ID trong trang** bằng một batch query `terms` phù hợp, thay vì mỗi hit gửi một HTTP request riêng.
3. Khi checkout, xác nhận lại giá và tồn kho ở nguồn giao dịch.

Ưu điểm: không bắt mọi điều kiện động phải được nhúng vào product document lớn. Đổi lại, hai truy vấn đọc có thể nhìn thấy **hai thời điểm cập nhật khác nhau**; cần xác định UX chấp nhận độ trễ và hiển thị trạng thái dự phòng.

### 11.3. Độ lớn document ảnh hưởng đường truyền và bộ nhớ

Một search hit thường trả về `_source`, có thể chứa nested arrays dài. Với trang danh sách, chỉ cần các field thiết yếu; có thể dùng `_source` filtering:

```http
GET /products_model_demo/_search
{
  "_source": [
    "product_id",
    "title",
    "brand",
    "min_active_price_vnd",
    "available"
  ],
  "query": {
    "match": {
      "title": "Galaxy S24"
    }
  },
  "size": 10
}
```

Giới hạn trường trả về giúp giảm payload cho client, nhưng **không làm nhỏ document đã lập chỉ mục** và không loại chi phí index lại nested khi cập nhật. Vì vậy, vẫn cần quyết định đúng độ hạt dữ liệu.

## 12. Quy trình quyết định mô hình một cách có hệ thống

Có thể sử dụng chuỗi quyết định sau:

```text
Truy vấn trả một sản phẩm hay một offer/sự kiện?
       |
       +-- Sản phẩm: ưu tiên một product search document
       |      |
       |      +-- Cần kiểm tra nhiều thuộc tính cùng một offer?
       |      |      +-- Có: xem nested hoặc query offers riêng
       |      |      +-- Không: field tổng hợp/flat có thể đủ
       |      |
       |      +-- Offers cập nhật rất thường xuyên hoặc rất nhiều?
       |             +-- Có: tách offer document; dùng projection tổng hợp
       |             +-- Không: nested đáng để benchmark
       |
       +-- Offer/sự kiện: một document cho từng đơn vị độc lập
              |
              +-- Cần hiển thị/truy vấn thuộc tính sản phẩm?
                     +-- Denormalize có kiểm soát
                     +-- Hoặc lấy thêm dữ liệu theo batch ở ứng dụng
```

Sau đó kiểm tra:

| Tiêu chí | Câu hỏi kiểm chứng |
|---|---|
| **Search correctness** | Query có thể khớp sai thuộc tính từ hai object khác nhau không? |
| **Update granularity** | Một thay đổi nhỏ làm cập nhật bao nhiêu Lucene document? |
| **Write frequency** | Bao nhiêu update/giây trên một product ID hoặc shard group? |
| **Document size** | Kích thước `_source` trung bình/P95/P99 và số nested object lớn nhất? |
| **Read payload** | Có phải tải hàng nghìn offers chỉ để vẽ một thẻ sản phẩm? |
| **Aggregations** | Count/bucket đại diện sản phẩm, offer hay nested item? |
| **Consistency** | Trường tổng hợp và dữ liệu gốc có thể lệch bao lâu? |
| **Operational cost** | Index/shard count, memory, disk, merge, refresh và khả năng rebuild? |
| **Evolution** | Khi mapping đổi, có thể reindex và chuyển alias không? |

## 13. Khi nào dùng index khác, routing hoặc rollover?

### 13.1. Không chia index chỉ vì bảng dữ liệu khác nhau

Một bảng quan hệ không mặc nhiên cần một index Elasticsearch. Ngược lại, một bảng nguồn cũng có thể sinh nhiều **read index** cho các luồng query khác nhau, chẳng hạn index sản phẩm cho giao diện tìm kiếm, index offer cho bảng giá và index sự kiện cho phân tích lịch sử.

Số lượng index và shard có chi phí metadata, file handle, heap và vận hành. Chỉ tách index khi có lợi ích cụ thể về vòng đời dữ liệu, tốc độ cập nhật, mapping, phân quyền, truy vấn hoặc retention.

### 13.2. Routing không phải phép JOIN

Custom `routing` giúp chọn shard theo khóa (ví dụ `product_id`) nhưng không tự tạo quan hệ bảng hoặc ngữ nghĩa nested. Nếu định tuyến mọi offer của một sản phẩm tới cùng shard, một sản phẩm cực lớn có thể tạo **hot shard**. Nếu dùng custom routing, các truy vấn đọc/update/delete theo ID phải đưa đúng giá trị routing.

### 13.3. Với event theo thời gian, xem data stream và lifecycle

Log, clickstream, telemetry hoặc sự kiện đơn hàng thường có **đơn vị ghi bất biến là một event**, không phải document chứa một mảng mọi sự kiện của khách hàng. Với workload theo thời gian, có thể dùng data stream và lifecycle phù hợp để quản lý backing indices, rollover và retention. Tổ chức này khác với việc nhét hàng triệu event vào một document duy nhất rồi cập nhật liên tục.

### 13.4. Khi mapping thay đổi

Một số thay đổi kiểu field không thể áp trực tiếp lên dữ liệu đã lập chỉ mục theo cách mong muốn. Quy trình phổ biến:

1. Tạo index mới với mapping đã sửa.
2. Rebuild/reindex dữ liệu từ nguồn phù hợp.
3. Kiểm tra số lượng, query quan trọng, aggregation và chất lượng kết quả.
4. Chuyển alias của ứng dụng sang index mới theo quy trình cutover.
5. Giữ index cũ trong thời gian rollback cần thiết trước khi xử lý retention.

Việc thay mô hình từ nested sang offer documents riêng là thay đổi **ngữ nghĩa document và query**, không đơn giản chỉ đổi một dòng mapping.

## 14. Quan sát hiệu năng và sửa sai mô hình

Các chỉ báo cảnh báo mô hình document không còn phù hợp:

- Tăng đột biến CPU/indexing pressure khi chỉ có trường tồn kho thay đổi.
- Thời gian update tăng theo số lượng nested child trong một parent.
- Document có `_source` rất lớn, quá nhiều nested objects hoặc chạm giới hạn mapping/nested.
- Có nhiều version conflict vì các client sửa các phần khác nhau của cùng document.
- Aggregation đếm sai “số sản phẩm” vì đơn vị hit thực chất là offer.
- Dữ liệu tổng hợp như giá thấp nhất sai lệch vì pipeline cập nhật không đồng bộ.
- Query cần lọc seller/status trên cùng offer nhưng được viết trên `object` thường.
- Phải gửi hàng nghìn request đọc bổ sung vì document không chứa dữ liệu hiển thị cần thiết.

Một số API quan sát hữu ích trên index thử nghiệm:

```http
GET /products_model_demo/_stats/indexing,merges,refresh,search?pretty

GET /products_model_demo/_mapping

GET /products_model_demo/_search
{
  "profile": true,
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.status": "active"
        }
      },
      "score_mode": "none"
    }
  }
}
```

`profile: true` giúp nhìn thấy các thành phần truy vấn và thời gian thực thi theo shard, nhưng có overhead và không thể thay thế benchmark throughput/latency thực tế. Nên thử với kích thước dataset đại diện và nhiều kịch bản: tìm kiếm, lọc, aggregation, cập nhật đồng thời, bulk ingest và refresh.

Đặc biệt, cần đo **cả tốc độ update và độ trễ search**, vì mô hình nested có thể đọc tốt nhưng ghi đắt, còn mô hình offer riêng có thể ghi tốt nhưng truy vấn nhóm và thống kê phức tạp hơn.

## 15. Những sai lầm thường gặp

**Sai lầm 1 — Coi document là bản sao nguyên xi một row SQL.** Elasticsearch là công cụ tìm kiếm, nên một read model có thể kết hợp dữ liệu từ nhiều bảng. Cần xuất phát từ mẫu truy vấn thay vì ánh xạ một-một theo schema nguồn.

**Sai lầm 2 — Nhét tất cả quan hệ vào một JSON lớn.** Điều này làm cập nhật đắt, tăng kích thước `_source`, số nested objects và khả năng tranh chấp ghi. Chỉ gộp những gì thật sự cần đi cùng nhau.

**Sai lầm 3 — Dùng `object` cho mảng có nhiều điều kiện cùng phần tử.** Có thể xuất hiện match sai từ hai phần tử khác nhau. Dùng `nested` hoặc tách mỗi phần tử thành document riêng.

**Sai lầm 4 — Tưởng `_update` sửa vài byte tại chỗ.** API nhận partial document nhưng Lucene phải tạo phiên bản đã lập chỉ mục mới; nested child update có thể tái xây dựng cả khối parent/child.

**Sai lầm 5 — Dùng `join` vì “giống SQL hơn”.** Parent-child trong Elasticsearch có giới hạn cùng shard và chi phí query; không phải giải pháp mặc định cho quan hệ bất kỳ.

**Sai lầm 6 — Không phân biệt đơn vị aggregation.** Một document/offer và một document/product cho ra số lượng nhóm khác nhau. Nested aggregation lại có scope riêng.

**Sai lầm 7 — Xem trường tổng hợp là chân lý tuyệt đối.** `min_active_price_vnd` hoặc `available` cần có định nghĩa, pipeline cập nhật, chỉ số độ trễ và cơ chế rebuild.

**Sai lầm 8 — Dùng `flattened` cho mọi thuộc tính.** Không thay thế numeric/date/geo mapping hay quan hệ từng object; dữ liệu quan trọng cần kiểu phù hợp.

**Sai lầm 9 — Retry ghi không xét phiên bản.** Sự kiện cũ hoặc cập nhật đồng thời có thể ghi đè trạng thái mới. Cần ID ổn định, OCC/version từ nguồn và xử lý idempotency.

**Sai lầm 10 — Đo benchmark chỉ với vài document.** Chi phí nested, join, aggregation, cache và write amplification thường chỉ bộc lộ khi dữ liệu và số cập nhật tăng lên.

## 16. Bài tập thực hành

### Bài 1 — Phân tích workload trước khi thiết kế

Một sàn thương mại có 100.000 sản phẩm, mỗi sản phẩm trung bình 8 offer, nhưng có sản phẩm lên tới 20.000 offer; giá và tồn kho cập nhật thường xuyên. Hãy lập ma trận truy vấn/ghi và đề xuất ranh giới document cho trang danh sách sản phẩm, trang chi tiết và dashboard offer.

**Kết quả mong đợi:** phân biệt read model sản phẩm và offer cập nhật độc lập; giải thích rủi ro của việc đưa 20.000 offer vào một nested parent.

### Bài 2 — Chứng minh lỗi cross-object

Trên index test khác có `offers` kiểu `object`, nhập sản phẩm với seller-a inactive và seller-b active. Truy vấn kết hợp seller-a với active. Sau đó dùng mapping `nested` và chạy query tương ứng.

**Kết quả mong đợi:** giải thích vì sao object có thể match sai và nested buộc điều kiện thỏa trên cùng một offer.

### Bài 3 — So sánh cập nhật nested và offer riêng

Tạo dữ liệu cùng nội dung trong `products_model_demo` và `offers_model_demo`, cập nhật tồn kho seller-b. Ghi nhận kích thước JSON cần xử lý, số nested children của parent và ảnh hưởng khi số offer tăng.

**Kết quả mong đợi:** nhận biết đơn vị lập chỉ mục lại khác nhau; không kết luận hiệu năng chỉ từ hai lần chạy.

### Bài 4 — So sánh số sản phẩm và số offer

Thêm sản phẩm thứ hai có ba offer. Thực hiện aggregation theo brand trên product index, theo trạng thái trong nested, và theo trạng thái trên offer index.

**Kết quả mong đợi:** giải thích đúng `doc_count` ở từng cấp dữ liệu và lý do `cardinality(product_id)` có thể hữu ích nhưng là xấp xỉ.

### Bài 5 — Sửa mô hình từ nhu cầu nghiệp vụ

Giả sử đội kinh doanh muốn lọc “sản phẩm có ít nhất một offer active dưới 15 triệu”, đồng thời đội vận hành cần thay giá trong vài giây. Hãy chọn một phương án: nested parent, offer documents riêng, hay hai projection kết hợp. Trình bày đánh đổi truy vấn, cập nhật, refresh và consistency.

**Kết quả mong đợi:** đưa ra quyết định dựa trên mẫu truy vấn và đơn vị cập nhật; nêu biện pháp kiểm soát stale data.

### Bài 6 — Xây quy trình reindex

Đề xuất bước chuyển ứng dụng từ `products_model_demo` sang một version read model mới. Nêu cách rebuild, kiểm chứng query/aggregation, chuyển alias, quản lý sự kiện phát sinh trong lúc migration và chuẩn bị rollback.

**Kết quả mong đợi:** tránh mất update giữa các bước và biết rằng đổi mapping/model cần xử lý cả dữ liệu lẫn truy vấn.

## 17. Câu hỏi ôn tập

1. Tại sao một Elasticsearch document không nhất thiết bằng một thực thể trong cơ sở dữ liệu quan hệ?
2. Hai câu hỏi quan trọng nhất khi xác định ranh giới document là gì?
3. Một mảng `object` có thể gây false positive trong tình huống nào?
4. `nested` giữ quan hệ giữa các thuộc tính như thế nào, và đánh đổi lớn nhất khi update là gì?
5. Tại sao partial update qua REST không đồng nghĩa cập nhật tại chỗ ở Lucene?
6. Khi nào mỗi offer nên có một document riêng thay vì nằm trong parent product?
7. Vì sao denormalize `product_title` vào offer làm việc đổi tên sản phẩm tốn công hơn?
8. `join` khác với SQL JOIN tổng quát ở những giới hạn nào?
9. `flattened` phù hợp với kiểu thuộc tính nào và không phù hợp với kiểu truy vấn nào?
10. Vì sao `hits.total` khi collapse theo `product_id` không được xem là số sản phẩm duy nhất?
11. Một trường `min_active_price_vnd` được duy trì như thế nào khi giá/tồn kho nguồn thay đổi?
12. Tại sao một hệ thống có thể vừa cần index sản phẩm vừa cần index offer?
13. Quy tắc nào giúp ngăn event đến muộn ghi đè dữ liệu mới?
14. Vì sao giá/tồn kho khi checkout phải được xác nhận ở hệ thống nguồn có tính giao dịch?
15. Khi benchmarking, tại sao phải đo cả tốc độ cập nhật và độ trễ truy vấn?

## 18. Ghi nhớ và hướng học tiếp

Thiết kế document tốt bắt đầu bằng **mẫu truy vấn thực tế** và **đơn vị cập nhật độc lập**, sau đó mới chọn mapping. Nếu một trang tìm kiếm cần trả một sản phẩm, document sản phẩm là read model tự nhiên. Nếu các phần tử con phải khớp điều kiện trong cùng nhóm và cập nhật ít, `nested` phù hợp; nếu mỗi phần tử đổi thường xuyên hoặc có số lượng rất lớn, tách document thường đáng cân nhắc. `join` và `flattened` có mục đích riêng, cần hiểu giới hạn trước khi dùng.

Từ đây có thể học sâu hơn về mapping, analyzer và multi-fields cho text search; Query DSL và relevance scoring; aggregation theo từng đơn vị dữ liệu; shard routing và refresh; reindex/alias cho tiến hóa schema; vector fields cho tìm kiếm ngữ nghĩa; cùng quy trình đồng bộ Java/Spring Data Elasticsearch từ hệ thống nguồn. Mọi quyết định đều hướng đến một mục tiêu có thể kiểm chứng: **kết quả truy vấn đúng, cập nhật có thể kiểm soát và chi phí vận hành phù hợp khi dữ liệu tăng**.
