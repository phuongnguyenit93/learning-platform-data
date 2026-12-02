# Giới hạn thay đổi mapping và khi nào phải tạo index mới

## 1. Mapping là hợp đồng dữ liệu của index

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, người học dùng Elasticsearch để lập chỉ mục document, tìm kiếm toàn văn với analyzer và Query DSL, xếp hạng kết quả theo relevance, thực hiện aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Mapping quyết định cách các field được diễn giải và tổ chức trong Lucene: field nào là `text` để phân tích ngôn ngữ, field nào là `keyword` để lọc chính xác, kiểu số/ngày/địa lý, khả năng sắp xếp hoặc tổng hợp và nhiều thuộc tính khác.

Mapping giống một phần **hợp đồng giữa dữ liệu ghi và truy vấn đọc**. Một sai lầm tưởng nhỏ có thể có hậu quả lớn: ứng dụng lưu `price` dưới kiểu `keyword` thì phép lọc khoảng giá và các phép tính số không hoạt động như khi field là `long`; field `customer` kiểu `text` không được dùng trực tiếp như một field `keyword` để phân nhóm chính xác; một số thay đổi về analyzer hoặc cấu trúc `object`/`nested` làm thay đổi cách dữ liệu được lập chỉ mục.

**Đề bài:** Elasticsearch cho phép cập nhật mapping đến đâu và khi nào bắt buộc phải tạo một index khác?

Sau bài học, người học có thể:

1. Phân biệt thao tác **thêm field**, **thêm multi-field**, **sửa tham số được hỗ trợ** với **đổi kiểu field đã tồn tại**.
2. Hiểu vì sao thay đổi mapping không tự động viết lại dữ liệu đã được lập chỉ mục.
3. Chọn giữa `PUT /{index}/_mapping`, `_update_by_query`, field alias, runtime field và **tạo index mới + `_reindex`**.
4. Thiết kế một lần migration có kiểm chứng, chuyển alias có kiểm soát và phương án rollback.
5. Nhận diện rủi ro với dữ liệu lớn, ghi đồng thời, index template, data stream và quyền truy cập.

> Bài thực hành dùng các index riêng `lab_mapping_v1_010` và `lab_mapping_v2_010` cùng alias `lab_mapping_read_010`. Mọi ví dụ có thay đổi hoặc xóa dữ liệu chỉ dành cho môi trường lab. Các request sử dụng cú pháp **Kibana Dev Tools Console**: dòng `METHOD /path` kèm body JSON, không phải cú pháp lệnh Bash.

## 2. Vì sao nhiều thuộc tính mapping không thể thay đổi tại chỗ?

Khi document được index, Elasticsearch/Lucene tạo ra cấu trúc dữ liệu tương ứng với mapping tại thời điểm đó: inverted index cho các term, doc values cho nhiều kiểu field dùng sắp xếp/tổng hợp, dữ liệu vị trí của token phục vụ full-text search, point structures cho số hoặc tọa độ và những cấu trúc chuyên biệt khác.

Nếu một field đã được ghi dưới dạng `keyword`, việc đổi nhãn mapping thành `long` không biến các term đã lập chỉ mục thành cấu trúc số. Tương tự, thay `text` thành `keyword` hay đổi analyzer có thể yêu cầu **phân tích và lập chỉ mục lại toàn bộ các giá trị cũ**. Thay đổi `object` thành `nested` còn tác động đến cách các document con được biểu diễn trong Lucene.

```mermaid
flowchart TD
    A["Muốn thay đổi mapping"] --> B{"Thay đổi thuộc loại nào?"}
    B -->|"Thêm field / multi-field / tham số được phép"| C["PUT /{index}/_mapping"]
    C --> D{"Cần dữ liệu cũ có cấu trúc index mới?"}
    D -->|"Có"| E["Reprocess tài liệu cũ: _update_by_query hoặc reindex"]
    D -->|"Không"| F["Chỉ dữ liệu mới có giá trị được index từ nay"]
    B -->|"Đổi type, analyzer index-time, cấu trúc không tương thích"| G["Tạo index v2 với mapping đúng"]
    G --> H["Reindex/chuyển đổi dữ liệu, xác minh"]
    H --> I["Chuyển alias và xử lý ghi đồng thời"]
    B -->|"Chỉ muốn tên truy vấn mới"| J["Cân nhắc field alias"]
    B -->|"Thử logic tính field tại search-time"| K["Cân nhắc runtime field"]
```

Elasticsearch không có một lệnh `ALTER COLUMN TYPE` tổng quát tương đương SQL để chuyển mọi document đã lập chỉ mục. API cập nhật mapping vẫn hữu ích nhưng chỉ hỗ trợ **một tập thay đổi nhất định**. Những tham số được phép cập nhật cần xem tài liệu của **từng mapping parameter** trên phiên bản Elasticsearch đang chạy.

## 3. Ma trận quyết định: thay trực tiếp hay tạo index mới?

| Nhu cầu | Thực hiện trên index hiện có? | Phương án/điều kiện |
| --- | --- | --- |
| Thêm field `status` kiểu `keyword` | **Có** | `PUT /{index}/_mapping`; document cũ chưa có giá trị nếu `_source` cũ không chứa field đó. |
| Thêm field vào `properties` của `object` hiện có | **Có** | Thêm property con; cần kiểm tra xung đột tên và cấu trúc. |
| Thêm `customer.raw` kiểu `keyword` cho field `customer` kiểu `text` | **Có**, với dạng multi-field | Dữ liệu cũ chưa có giá trị trong subfield vừa thêm; cần `_update_by_query` hoặc reindex để lập chỉ mục lại. |
| Đổi `ignore_above` trên một field `keyword` | **Có**, vì tham số này hỗ trợ cập nhật | Không tự tạo lại giá trị đã bỏ qua ở dữ liệu cũ; cần lập chỉ mục lại nếu muốn khôi phục những giá trị đó. |
| Đổi `price` từ `keyword` sang `long` | **Không** | Tạo index mới với field `long` và reindex/biến đổi dữ liệu nguồn. |
| Đổi `text` sang `keyword` hoặc ngược lại trên cùng field | **Không** | Tạo index mới; cân nhắc multi-field nếu chỉ muốn **thêm** cách tìm kiếm thứ hai. |
| Đổi analyzer dùng lúc index trên field `text` đã tồn tại | **Thường không** | Tạo index mới và reindex; một số tham số cho search-time có quy tắc riêng. |
| Đổi field `object` sang `nested` | **Không** | Tạo index mới và reindex, kiểm tra lại Query DSL. |
| Đổi kích thước hoặc biểu diễn vector đã lập chỉ mục | **Không được giả định là hỗ trợ** | Xem hạn chế của `dense_vector` và phiên bản đang dùng; thường cần index mới và tạo lại embedding/index vector. |
| Đặt tên khác để **truy vấn** cùng một field | **Có thể** | Thêm `field alias`; không đổi tên trong `_source` và không ghi dữ liệu qua tên alias. |
| Thử một field được tính khi tìm kiếm | **Có thể** | Dùng `runtime_mappings` hoặc runtime field; chấp nhận thêm chi phí truy vấn và giới hạn use case. |
| Đổi số primary shard của index đã tạo | **Không qua mapping** | Đây là **index setting**, có quy trình riêng như tạo index mới/reindex hoặc split/shrink khi đủ điều kiện. |

Các cụm từ "có" trong bảng luôn đi kèm quyền thao tác tương ứng, kiểm tra giá trị đang tồn tại và tính tương thích của field. Không suy ra một tham số có thể cập nhật chỉ vì Elasticsearch cho phép gửi `PUT /_mapping` cho một field khác.

## 4. Khi thêm field, điều gì thay đổi với document cũ?

Giả sử ban đầu index chỉ có mapping cho:

```json
{
  "properties": {
    "customer": { "type": "text" },
    "price": { "type": "keyword" }
  }
}
```

Khi bổ sung (ví dụ minh họa, chỉ gửi request sau khi index `lab_mapping_v1_010` đã tồn tại; mục 6 sẽ tạo index này):

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "status": { "type": "keyword" }
  }
}
```

mapping cho phép những document **từ thời điểm này** có field `status` kiểu `keyword`. Nhưng việc thêm property **không** tự động thêm `status` vào `_source` của document đã lưu và không tự sinh giá trị mặc định. Một truy vấn `exists` trên `status` có thể chưa trả document nào cho tới khi có document được ghi hoặc cập nhật chứa giá trị đó.

Với một field đã có dữ liệu, việc cập nhật tham số mapping được hỗ trợ cũng **không** bắt buộc Lucene lập chỉ mục lại mọi document cũ. Ví dụ, tăng `ignore_above` cho `keyword` có thể cho phép các giá trị dài hơn được index trong các lần ghi sau; các giá trị cũ từng bị bỏ qua cần được cập nhật hoặc reindex nếu muốn xuất hiện trong search/aggregation.

### 4.1. Thêm multi-field cho dữ liệu cũ

Một field `text` có thể có thêm subfield `keyword` để xử lý hai nhu cầu:

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "customer": {
      "type": "text",
      "fields": {
        "raw": { "type": "keyword" }
      }
    }
  }
}
```

Sau khi cập nhật, `customer` vẫn hỗ trợ full-text search; `customer.raw` phù hợp cho `term` query, sorting và terms aggregation. **Lưu ý:** document đã index trước lúc thêm `raw` **chưa có giá trị được lập chỉ mục cho `customer.raw`**. Các lần ghi/cập nhật sau mới tạo subfield. Khi cần bổ sung cho dữ liệu cũ, một lựa chọn là:

```http
POST /lab_mapping_v1_010/_update_by_query?refresh=true
{
  "query": {
    "match_all": {}
  }
}
```

`_update_by_query` xử lý lại document và lập chỉ mục chúng theo mapping mới, ngay cả khi nội dung `_source` không đổi. Đây là tác vụ có chi phí đọc/ghi, có thể gặp version conflict khi ứng dụng đồng thời cập nhật. Với index lớn phải lên kế hoạch tốc độ, theo dõi task, giới hạn phạm vi và kiểm soát tác động đến hệ thống.

## 5. Phân biệt các cách giải quyết thường bị nhầm

**Field alias (`type: alias`)** cung cấp một tên **dùng khi tìm kiếm** cho một field thật. Nó không thêm dữ liệu vào `_source`, không thay đổi kiểu field đích, không đổi tên vật lý của field và không hỗ trợ ghi document vào tên alias. Alias target phải là field cụ thể tồn tại, không phải field alias khác hoặc `object`. Đây là khái niệm khác với **index alias** vốn trỏ tới index hoặc data stream.

Ví dụ thêm tên `customer_name` trỏ tới `customer`:

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "customer_name": {
      "type": "alias",
      "path": "customer"
    }
  }
}
```

Sau đó truy vấn `match` trên `customer_name` có thể dùng dữ liệu lập chỉ mục của `customer`. Tuy nhiên payload ghi vẫn phải dùng `customer`, và đọc `_source.customer_name` sẽ không xuất hiện chỉ vì thêm alias.

**Runtime field** tính giá trị ở thời điểm tìm kiếm hoặc qua một số cơ chế truy vấn nhất định. Nó hữu ích để thử biểu diễn mới, khắc phục lỗi mapping trong phạm vi đọc và tránh phải reindex ngay. Đánh đổi là chi phí thực thi script/tính toán lúc query và hạn chế của từng API, kiểu dữ liệu. Runtime field không biến cấu trúc Lucene đã tạo trước đó thành mapping index-time mới.

**Index alias** tạo tên logic để ứng dụng đọc/ghi vào index phù hợp và có thể được chuyển giữa index v1/v2 bằng API `POST /_aliases`. Đổi alias **không chuyển dữ liệu**, không tự dừng ghi đồng thời và không bảo đảm ứng dụng dùng mapping mới đúng cách. Nó là công cụ cutover, không thay thế bước migration.

**Index template** quy định mapping và settings cho **index/backing index tạo về sau**. Chỉnh template không tự làm index hiện hữu đổi kiểu field. Nếu tạo index đích v2, cần kiểm tra template match và mapping hiệu lực trước khi reindex để tránh vô tình kế thừa mapping sai.

## 6. Bài lab: từ `price: keyword` sang `price: long`

Ví dụ mô phỏng một ứng dụng lưu đơn hàng. Phiên bản v1 lưu giá bằng chuỗi `keyword`; nhóm phát triển muốn dùng range query và tổng hợp numeric trên giá, nên quyết định dùng `long` trong v2. Mỗi thao tác đều có đường dẫn cụ thể để tránh đụng index của bài khác.

### 6.1. Tiền điều kiện

- Có Elasticsearch đang chạy và Dev Tools Console (hoặc REST client gửi đúng method, URL, JSON).
- Tài khoản có quyền tạo index, xem/sửa mapping, đọc/ghi dữ liệu, gọi `_reindex` và cập nhật alias **chỉ trong môi trường lab**.
- Chưa có các index `lab_mapping_v1_010`, `lab_mapping_v2_010` và alias `lab_mapping_read_010`. Nếu đã tồn tại và có dữ liệu khác, **không ghi đè/xóa**; chuyển sang tên lab riêng và sửa nhất quán toàn bộ request.
- Trong bài lab chỉ có chúng ta ghi vào index; vì thế có thể reindex toàn bộ và chuyển alias sau khi xác minh. Hệ thống đang nhận ghi liên tục cần quy trình bổ sung ở mục 9.

Kiểm tra tên trước khi tạo:

```http
GET /_resolve/index/lab_mapping_v1_010,lab_mapping_v2_010,lab_mapping_read_010
```

Response `404` hoặc kết quả không có tài nguyên tương ứng là bình thường nếu chúng chưa tồn tại. Khi làm trên hệ thống dùng chung, đối chiếu index/alias hiện hữu và quyền sở hữu trước khi tiếp tục.

### 6.2. Tạo index v1 với mapping cố ý chưa phù hợp

```http
PUT /lab_mapping_v1_010
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "customer": { "type": "text" },
      "price": { "type": "keyword" },
      "notes": { "type": "text" }
    }
  },
  "aliases": {
    "lab_mapping_read_010": {}
  }
}
```

`dynamic: strict` giúp bắt lỗi khi document chứa field chưa có trong mapping. Giá là chuỗi để minh họa lỗi thiết kế; ứng dụng thật nên chọn kiểu dữ liệu phù hợp (ví dụ số nguyên đơn vị nhỏ nhất để tránh sai số biểu diễn tiền tệ). Alias `lab_mapping_read_010` ban đầu trỏ tới index v1.

Ghi hai document có ID cố định:

```http
PUT /lab_mapping_v1_010/_doc/order-1?refresh=wait_for
{
  "order_id": "order-1",
  "customer": "Mai Lan",
  "price": "150000",
  "notes": "Don hang uu tien"
}

PUT /lab_mapping_v1_010/_doc/order-2?refresh=wait_for
{
  "order_id": "order-2",
  "customer": "Vu Minh",
  "price": "90000",
  "notes": "Giao thuong"
}
```

Kiểm tra:

```http
GET /lab_mapping_v1_010/_mapping
GET /lab_mapping_v1_010/_count
GET /lab_mapping_read_010/_search
{
  "query": { "match_all": {} },
  "sort": [
    { "order_id": "asc" }
  ]
}
```

Kỳ vọng `_count.count = 2`, mapping `price.type = keyword` và alias tìm thấy hai document. Về mặt kỹ thuật, `keyword` có thể lọc chính xác theo chuỗi, nhưng không cung cấp ngữ nghĩa số phù hợp cho các truy vấn range/aggregation giá mà ta mong muốn.

### 6.3. Thử thay đổi hợp lệ trên v1

Thêm field `status` và subfield `customer.raw` trong cùng một request:

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "status": { "type": "keyword" },
    "customer": {
      "type": "text",
      "fields": {
        "raw": { "type": "keyword" }
      }
    }
  }
}
```

Xem lại mapping:

```http
GET /lab_mapping_v1_010/_mapping
```

Lúc này field `status` đã được khai báo, nhưng hai document cũ không tự xuất hiện `status` trong `_source`. Ta cập nhật có chủ đích một document:

```http
POST /lab_mapping_v1_010/_update/order-1?refresh=wait_for
{
  "doc": {
    "status": "paid"
  }
}
```

Để document `order-2` cũng được lập chỉ mục lại theo multi-field mới:

```http
POST /lab_mapping_v1_010/_update_by_query?refresh=true
{
  "query": { "match_all": {} }
}
```

Kiểm tra kết quả terms aggregation trên `customer.raw`:

```http
GET /lab_mapping_v1_010/_search
{
  "size": 0,
  "aggs": {
    "customers": {
      "terms": {
        "field": "customer.raw",
        "size": 10
      }
    }
  }
}
```

Kỳ vọng có hai bucket tên khách hàng với mỗi `doc_count = 1`. Trong thực tế, tác vụ `_update_by_query` có thể gặp version conflicts hoặc thất bại; kiểm tra phản hồi `failures`, `version_conflicts`, `updated` và trạng thái sau xử lý, thay vì chỉ nhìn HTTP 200.

### 6.4. Thử thay đổi không hợp lệ: đổi kiểu `price` tại chỗ

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "price": { "type": "long" }
  }
}
```

**Kỳ vọng:** Elasticsearch từ chối yêu cầu với HTTP 400 (chi tiết loại lỗi/reason tùy phiên bản) vì field `price` đã được định nghĩa `keyword`. Hai document trong index v1 vẫn còn và mapping cũ không biến thành `long`.

**Không** giải quyết bằng cách xóa và tạo lại **cùng tên index** khi đang có dữ liệu, cũng không xóa mapping rồi tạo lại: không có cách xóa riêng mapping cũ để chuyển kiểu mà giữ nguyên index đã lập chỉ mục. Thay vào đó ta tạo v2.

### 6.5. Tạo index v2 với mapping chính xác

```http
PUT /lab_mapping_v2_010
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "customer": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "price": { "type": "long" },
      "notes": { "type": "text" },
      "status": { "type": "keyword" }
    }
  }
}
```

V2 có mapping trước khi đưa dữ liệu vào; `_reindex` **không tự sao chép** settings, mapping hoặc alias từ index nguồn sang index đích. Đó là lý do phải tạo index mới với cấu hình mong muốn từ đầu. Index v2 cũng **chưa** mang read alias, giúp ta kiểm tra dữ liệu trước cutover.

### 6.6. Sao chép và chuyển đổi dữ liệu bằng `_reindex`

```http
POST /_reindex?refresh=true
{
  "source": {
    "index": "lab_mapping_v1_010"
  },
  "dest": {
    "index": "lab_mapping_v2_010"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.price != null) { ctx._source.price = Long.parseLong(ctx._source.price.toString()); }"
  }
}
```

Script chuyển `price` từ chuỗi thập phân sang số nguyên dài trước khi ghi vào index mới. Ví dụ chỉ có hai giá trị hợp lệ. Với dữ liệu thật, phải định nghĩa quy tắc cho `null`, chuỗi rỗng, dấu phân tách, số không hợp lệ, tràn `long`, đơn vị tiền tệ và các giá trị cần làm sạch; một document gây lỗi script/mapping có thể làm tác vụ thất bại.

Đọc response và xác minh các trường tiêu biểu:

```json
{
  "timed_out": false,
  "created": 2,
  "updated": 0,
  "version_conflicts": 0,
  "failures": []
}
```

Đây là **các trường minh họa**, phản hồi thực tế có nhiều trường khác và có thể khác về giá trị nếu chạy lại hay có ghi đồng thời. Không coi HTTP 200 là đủ: kiểm tra `failures` rỗng, `version_conflicts = 0` và số bản ghi khớp kỳ vọng.

Điều kiện quan trọng: `_reindex` cần `_source` của tài liệu nguồn; nó lấy snapshot logic của tài liệu cần chuyển và ghi lại vào index đích. Nó không chuyển đổi tự động mapping, index settings, templates hay alias. Không reindex nguồn và đích là **cùng một index**.

### 6.7. So sánh dữ liệu trước khi chuyển alias

```http
GET /lab_mapping_v1_010/_count
GET /lab_mapping_v2_010/_count

GET /lab_mapping_v2_010/_mapping/field/price

GET /lab_mapping_v2_010/_search
{
  "query": {
    "range": {
      "price": { "gte": 100000 }
    }
  },
  "sort": [
    { "order_id": "asc" }
  ]
}

GET /lab_mapping_v2_010/_search
{
  "size": 0,
  "aggs": {
    "total_price": {
      "sum": { "field": "price" }
    }
  }
}
```

**Kỳ vọng trong lab:** v1 và v2 đều có 2 document; mapping của v2 là `price: long`; range query trên `price >= 100000` trả một đơn `order-1`; aggregation `sum(price)` bằng `240000`. Trên v2, `customer.raw` có giá trị cho cả hai document vì chúng được lập chỉ mục trực tiếp theo mapping mới.

Khi kiểm tra migration thực tế, **count bằng nhau là cần nhưng chưa đủ**: cần đối chiếu một tập ID, giá trị `_source` đã biến đổi, kết quả truy vấn nghiệp vụ, aggregation, sorting, phân quyền và độ trễ. Dữ liệu có thể bị lặp, bị bỏ sót hoặc chuyển sai kiểu dù tổng số document bằng nhau.

### 6.8. Chuyển index alias một cách có kiểm soát

Trước khi chuyển:

```http
GET /_alias/lab_mapping_read_010
```

Nếu alias hiện trỏ **chỉ** vào `lab_mapping_v1_010`, thực hiện một request gồm hai action:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "lab_mapping_v1_010",
        "alias": "lab_mapping_read_010"
      }
    },
    {
      "add": {
        "index": "lab_mapping_v2_010",
        "alias": "lab_mapping_read_010"
      }
    }
  ]
}
```

Nhóm action hợp lệ được Elasticsearch áp dụng theo cơ chế cập nhật alias trong một thao tác cluster-state. **Cần kiểm tra** `acknowledged`, `errors` và `action_results` nếu có: một số lỗi action có thể cho kết quả một phần tùy tham số/phiên bản. Không tuyên bố cutover thành công chỉ vì HTTP 200.

Đối chiếu:

```http
GET /_alias/lab_mapping_read_010

GET /lab_mapping_read_010/_search
{
  "query": {
    "range": {
      "price": { "gte": 100000 }
    }
  }
}
```

Lúc này ứng dụng đọc qua `lab_mapping_read_010` phải thấy dữ liệu v2. Index v1 vẫn tồn tại để đối chiếu và, khi phù hợp, rollback alias. Chưa nên xóa v1 ngay sau khi đổi alias.

## 7. Nếu đang có ứng dụng ghi đồng thời thì sao?

Đây là bước thường bị bỏ qua trong các ví dụ reindex ngắn. Một lần `_reindex` **không** tự theo dõi mọi thay đổi xảy ra sau thời điểm nó bắt đầu đọc nguồn. Nếu ứng dụng vẫn ghi vào v1 trong khi reindex/cutover, có thể có ghi mới, cập nhật hoặc xóa **chưa được chuyển sang v2**.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant V1 as Index v1
    participant V2 as Index v2
    App->>V1: Ghi document A
    Note over V1,V2: Reindex đọc snapshot nguồn
    V1->>V2: Copy A và dữ liệu đã có
    App->>V1: Cập nhật hoặc ghi B
    Note over V2: B / bản cập nhật A có thể chưa có tại v2
    App->>V2: Cutover nếu đã đồng bộ delta và xác minh
```

Một số chiến lược có thể dùng:

1. **Maintenance window/quiesce writes:** dừng hoặc tạm ngưng ghi vào v1, đợi các request đang chạy hoàn tất, reindex, xác minh, chuyển read/write alias, rồi mới mở ghi. Dễ kiểm soát nhất nếu hệ thống chấp nhận thời gian bảo trì.
2. **Dual-write có kiểm soát:** ứng dụng ghi có ID ổn định tới cả hai index trong giai đoạn chuyển tiếp, xử lý retry, lỗi một bên và bảo đảm thứ tự cập nhật. Phức tạp hơn; nếu dữ liệu thay đổi nhiều thì phải có cơ chế đối soát.
3. **Backfill + delta sync:** copy dữ liệu ban đầu, tiếp tục bắt các thay đổi sau snapshot qua log/CDC hoặc cơ chế ứng dụng tin cậy, đồng bộ cả update/delete, sau đó khóa ngắn luồng ghi để hoàn tất đối soát và cutover.

Với **alias ghi**, nếu alias trỏ nhiều index, cần xác định đúng `is_write_index`; không nên giả định Elasticsearch biết tự chọn nơi ghi. Chuyển alias chỉ thay đổi định tuyến API sau thời điểm chuyển và không tự bảo đảm đồng bộ dữ liệu giữa hai index.

Rollback cũng cần kế hoạch dữ liệu: sau khi cutover, nếu chỉ v2 nhận các ghi mới thì việc trả alias về v1 có thể làm **thiếu dữ liệu mới**. Cần đồng bộ ngược hoặc duy trì đường đọc/ghi an toàn trước khi rollback, thay vì xem việc đổi alias là toàn bộ phương án khôi phục.

## 8. Kiểm tra cấu hình và rủi ro vận hành trước migration

| Câu hỏi | Việc cần làm |
| --- | --- |
| Dữ liệu có thể reindex không? | Kiểm tra `_source` được bật và đầy đủ, quyền `read` nguồn, `write` đích, tình trạng shard. |
| Mapping mới đã đúng chưa? | Xác định chính xác kiểu dữ liệu, analyzer, normalizer, doc values, object/nested, vector dimension, dynamic mapping và index template ảnh hưởng v2. |
| Trường dữ liệu có thể chuyển đổi? | Kiểm tra giá trị thiếu/sai định dạng, tràn số, múi giờ, phân tách số, ngôn ngữ; thử trên tập mẫu trước. |
| Hệ thống đủ tài nguyên? | Đo disk dư cho hai index, heap, CPU, I/O, replicas, refresh/merge và tải truy vấn; có throttling/slicing khi phù hợp. |
| Tác vụ reindex thất bại giữa chừng? | Xem `failures`, `version_conflicts`, task ID nếu chạy bất đồng bộ; xác định cách retry hoặc tạo lại index đích an toàn. |
| Có thay đổi cùng lúc? | Chọn quy trình chặn ghi, dual-write hoặc delta sync; xác minh cả tạo/cập nhật/xóa. |
| Cắt chuyển ứng dụng qua alias thế nào? | Kiểm tra alias đang trỏ index nào, quyền manage, write index, rollback và logging. |
| Khôi phục khi migration hỏng? | Giữ v1 cho đến khi hoàn tất kiểm tra, dùng snapshot/restore cho khôi phục ngoài cluster; kiểm thử phương án rollback. |

Với index rất lớn, có thể dùng `POST /_reindex?wait_for_completion=false` để nhận task ID và theo dõi `GET /_tasks/{task_id}`. Các tùy chọn `requests_per_second`, `slices` và `conflicts` cần được cân nhắc theo hiệu năng và tính nhất quán; `conflicts=proceed` không sửa được lỗi mapping hoặc script. **Không** bật retry vô hạn khi chưa rõ có document nào bị bỏ sót.

Một số giới hạn đáng chú ý:

- Đổi `dynamic` hoặc thêm template/field mới không chữa được mapping xấu đang nằm ở các segment cũ.
- Thay analyzer index-time có thể thay token và relevance. Phải so sánh search results trước/sau, không chỉ so số document.
- Chuyển `object` thành `nested` thay đổi cách query theo nhóm đối tượng; cần điều chỉnh truy vấn Java/Spring Data tương ứng.
- Với `dense_vector` hoặc vector search, thay kích thước/encoding/chiến lược index thường cần thiết kế index mới và có thể phải **tính lại embedding**.
- Data stream có các backing index và template riêng; quy trình thay mapping của backing index cần theo hướng dẫn data stream, không áp dụng máy móc thao tác alias index thông thường.
- Một số index setting là động; một số là tĩnh. **Mapping change** và **index setting change** là hai nhóm API có điều kiện khác nhau.

## 9. Dọn bài lab và thực hành rollback

Khi cần chứng minh rollback trong lab, giữ v1 và v2, gửi:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "lab_mapping_v2_010",
        "alias": "lab_mapping_read_010"
      }
    },
    {
      "add": {
        "index": "lab_mapping_v1_010",
        "alias": "lab_mapping_read_010"
      }
    }
  ]
}
```

Sau khi rollback alias, các truy vấn về `price` sẽ lại chạy trên mapping `keyword` của v1. Điều đó chứng minh alias chỉ thay đổi **đích định tuyến**, không tự chuyển đổi schema hay dữ liệu.

**Dọn tài nguyên khi hoàn thành:** kiểm tra cả hai index đúng là của bài lab, không có application nào đang dùng chúng, không còn ghi đồng thời, rồi mới xóa:

```http
GET /_alias/lab_mapping_read_010
GET /lab_mapping_v1_010/_count
GET /lab_mapping_v2_010/_count

DELETE /lab_mapping_v2_010
DELETE /lab_mapping_v1_010
```

Alias `lab_mapping_read_010` sẽ biến mất khi không còn index nào mang alias đó. `DELETE /{index}` xóa toàn bộ document/mapping của index; chỉ dùng cho **đúng hai tên lab**. Không dùng wildcard, không xóa data directory/Docker volume để dọn một bài thử nghiệm và không tự xóa index v1 của production sau cutover khi chưa có chính sách lưu giữ/backup đã được phê duyệt.

## 10. Những hiểu lầm thường gặp

**“`PUT /_mapping` trả thành công thì mọi document cũ có cấu trúc mới.”** Sai. Mapping chỉ điều khiển cách những giá trị được lập chỉ mục; các giá trị cũ cần được xử lý lại khi thay đổi cần tạo dữ liệu Lucene mới.

**“Thêm `customer.raw` thì terms aggregation trên mọi document cũ chạy ngay.”** Sai. Multi-field mới không được tự thêm vào những document đã lập chỉ mục; dùng `_update_by_query` hoặc reindex có kiểm soát.

**“Đổi kiểu field bằng cách ghi đè `type` trong JSON mapping là đủ.”** Sai. Kiểu field đã lập chỉ mục thường không thể đổi trực tiếp; tạo index đích với mapping đúng rồi reindex.

**“`_reindex` sẽ tự sao chép mapping, settings, template và alias.”** Sai. Cần cấu hình index đích trước, kiểm tra dữ liệu và định tuyến alias riêng.

**“Field alias là cách đổi tên field ở mọi API.”** Sai. Field alias phục vụ một số ngữ cảnh đọc/truy vấn, không đổi `_source`, không cho phép ghi vào tên alias và không giống index alias.

**“Đổi alias nguyên tử nghĩa là không thể mất ghi.”** Sai. Tính nguyên tử của thay đổi alias không giải quyết các ghi đang xảy ra trong quá trình copy dữ liệu.

**“Khi count bằng nhau, có thể xóa index cũ.”** Chưa đủ. Phải đối chiếu nội dung/kiểu dữ liệu, truy vấn nghiệp vụ, ghi đồng thời, hiệu năng, quyền và kế hoạch khôi phục.

## 11. Bài tập củng cố

1. **Phân loại thay đổi:** với các yêu cầu thêm `status`, chuyển `price: keyword → long`, thêm `customer.raw`, đổi `customer: text → keyword` và tạo tên `customer_name`, quyết định dùng `_mapping`, field alias hay index mới.
2. **Lập chỉ mục lại multi-field:** trước và sau `_update_by_query`, dùng terms aggregation trên `customer.raw` để quan sát sự khác biệt. Giải thích vì sao mapping đã hiển thị `raw` nhưng document cũ ban đầu chưa có giá trị.
3. **Xử lý dữ liệu lỗi:** thêm thử giá `price: "khong-biet"` vào nguồn v1 của một lab riêng; quan sát lỗi chuyển đổi trong `_reindex`, thiết kế quy tắc kiểm tra/loại bỏ hoặc chuẩn hóa trước khi migration.
4. **So sánh truy vấn:** dùng `range` và `sum` trên `price` v2; giải thích vì sao kiểu `long` phù hợp hơn kiểu `keyword` khi giá là số nguyên.
5. **Migration có ghi đồng thời:** giả định mỗi giây có 100 đơn hàng mới. Thiết kế chuỗi thao tác bảo đảm ghi vào v2 không bị bỏ sót trong thời gian reindex và khi chuyển read/write alias.
6. **Rollback:** giữ hai index, chuyển alias v1→v2→v1, mô tả lúc nào rollback có nguy cơ thiếu các ghi mới.
7. **Đối chiếu code Java:** nếu DTO trong Spring Data Elasticsearch đổi trường `price` từ `String` sang `Long`, những thay đổi nào cần có ở mapping, conversion, index name/alias và integration test?

**Tiêu chí hoàn thành:** người học biết khi nào được cập nhật mapping tại chỗ, hiểu vì sao việc thay đổi mapping có thể cần reprocess dữ liệu cũ, tự tạo được index v2 + reindex + kiểm tra + cutover alias, đồng thời giải thích được rủi ro của quá trình migration trên hệ thống đang có ghi.

## 12. Tài liệu chính thức

- [Elastic — Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping)
- [Elastic — Update mapping API examples](https://www.elastic.co/docs/manage-data/data-store/mapping/update-mappings-examples)
- [Elastic — Update field mappings API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-put-mapping)
- [Elastic — Reindex documents API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic — Index aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic — Field alias](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/field-alias)
- [Elastic — Modify a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/modify-data-stream)

Các khả năng cập nhật và tên tham số phụ thuộc phiên bản Elasticsearch; luôn đối chiếu tài liệu của **cluster thực tế**, nhất là trước thay đổi liên quan analyzer, vector field, dynamic templates hoặc data stream.
