# Tham số `index`, `doc_values`, `store`, `null_value` và `ignore_above`

## 1. Mục tiêu và bối cảnh

Khi khai báo mapping cho một field trong Elasticsearch, việc chọn `type` mới chỉ trả lời **giá trị này thuộc loại gì**. Các tham số mapping tiếp theo quyết định Elasticsearch có tạo cấu trúc phục vụ tìm kiếm hay không, lưu dữ liệu theo cột để sắp xếp/tổng hợp hay không, có lưu riêng trường để lấy lại hay không, xử lý giá trị `null` như thế nào và có bỏ qua giá trị chuỗi quá dài khi lập chỉ mục hay không.

Năm tham số trọng tâm:

- **`index`**: điều khiển việc lập chỉ mục phục vụ tra cứu/truy vấn.
- **`doc_values`**: điều khiển cấu trúc lưu theo document, định hướng cột, thường dùng cho sort, aggregation và script.
- **`store`**: lưu riêng giá trị field vào các stored fields có thể truy xuất.
- **`null_value`**: thay thế `null` tường minh bằng một giá trị hợp lệ **ở lớp lập chỉ mục**, không thay JSON gốc.
- **`ignore_above`**: bỏ qua một giá trị chuỗi vượt ngưỡng ký tự khi đưa vào cấu trúc lập chỉ mục của các kiểu field được hỗ trợ.

Đây là bài thuộc chương **Mapping cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Trong toàn bộ module, người học xây dựng khả năng lập chỉ mục và tìm kiếm document bằng Elasticsearch, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và Java/Spring Data Elasticsearch. Năm tham số này nằm ở ranh giới giữa **ngữ nghĩa dữ liệu**, **khả năng truy vấn** và **chi phí lưu trữ**.

Sau khi học, bạn cần:

1. Giải thích vì sao một field xuất hiện trong `_source` nhưng không thể dùng để tìm kiếm hoặc sort.
2. Chọn cấu hình `index`/`doc_values`/`store` theo nhu cầu Query DSL, aggregation, sort và fetch.
3. Phân biệt `null` tường minh, trường bị thiếu, mảng rỗng và chuỗi bị bỏ qua do `ignore_above`.
4. Viết mapping có chủ đích, dự đoán hành vi `term`, `exists`, `range`, `sort` và `stored_fields`.
5. Chạy lab REST API để chứng minh hành vi thay vì suy đoán từ dữ liệu trong JSON gốc.
6. Nhận diện những thay đổi mapping đòi hỏi lập chỉ mục lại và các rủi ro khi tối ưu dung lượng quá mức.

> **Giới hạn:** Không phải tham số nào cũng được hỗ trợ bởi mọi field type. Một field `text` và một field `keyword` có cơ chế lập chỉ mục và lựa chọn `doc_values` khác nhau. Khi triển khai thực tế, cần kiểm tra mapping hiện tại và tài liệu tương ứng với phiên bản Elasticsearch đang sử dụng.

## 2. Tách các lớp lưu trữ của một field

Một document nguồn:

~~~json
{
  "sku": "SKU-1001",
  "title": "Cà phê rang mộc",
  "price_vnd": 150000,
  "note": "Kiểm tra thủ công"
}
~~~

Elasticsearch không chỉ “lưu lại JSON rồi tìm trong JSON đó”. Theo mapping, cùng một giá trị có thể đi vào nhiều cấu trúc khác nhau.

~~~mermaid
flowchart TD
    A["JSON document gửi lên"] --> B["Mapping + phân tích field"]
    A --> SRC["`_source`: JSON nguồn<br/>nếu được lưu"]
    B --> IDX["`index: true`<br/>cấu trúc phục vụ search"]
    B --> DV["`doc_values: true`<br/>giá trị theo cột"]
    B --> ST["`store: true`<br/>stored field riêng"]
    IDX --> Q["Query/filter toàn văn,<br/>term, range tùy field"]
    DV --> AG["Sort / aggregation / script<br/>và một số truy vấn"]
    ST --> FE["`stored_fields` fetch"]
    SRC --> OUT["`_source` fetch"]
~~~

Đây là mô hình logic. Cấu trúc vật lý phụ thuộc field type và phiên bản Lucene/Elasticsearch. Ví dụ:

- Trường `text` thường được analyzer biến thành token và lưu dưới dạng inverted index phục vụ tìm kiếm toàn văn.
- Trường `keyword` thường index giá trị chính xác và mặc định có `doc_values` để filter/aggregation/sort.
- Trường số và ngày có cơ chế tìm kiếm phù hợp kiểu dữ liệu, đồng thời thường có `doc_values`.
- `_source` giữ document gốc (theo cấu hình và khả năng của index) để phục vụ trả về và những thao tác khác; nó **khác** cấu trúc dùng để tìm kiếm.
- `store: true` lưu một bản field có thể fetch riêng, nhưng không có nghĩa field đó có thể tìm kiếm.

Một field có thể đồng thời có inverted/search index, doc values, stored field và xuất hiện trong `_source`. Bỏ một cấu trúc không tự động bỏ tất cả cấu trúc còn lại.

### 2.1. Bảng nhận diện nhanh

| Câu hỏi | Cấu trúc/thiết lập liên quan |
|---|---|
| Tìm document có một term trong `title`? | `index` của `title`, analyzer và Query DSL |
| Lọc chính xác `category` theo keyword? | Search index của `category`; một số field có thể truy vấn qua doc values khi không index |
| Sắp xếp sản phẩm theo `price_vnd`? | `doc_values` của field số |
| Tính `terms` aggregation theo `category`? | Thường dùng `doc_values` của `keyword` |
| Lấy nội dung document để hiển thị? | `_source` hoặc các phương án fetch phù hợp |
| Lấy riêng một field đã stored? | `store: true` và `stored_fields` |
| Muốn người dùng tìm các document có `status: null`? | Cân nhắc `null_value` với sentinel có chủ đích |
| Chuỗi quá dài xuất hiện trong `_source` nhưng không lọc được? | Kiểm tra `ignore_above` và metadata giá trị bị bỏ qua |

## 3. `index`: có tạo cấu trúc phục vụ truy vấn không?

### 3.1. Cách khai báo

Ví dụ mapping:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index": true
      },
      "internal_note": {
        "type": "text",
        "index": false
      }
    }
  }
}
~~~

- `title` cần full-text search nên được index.
- `internal_note` chỉ cần giữ nội dung để hiển thị nội bộ; nếu không cần tìm kiếm trên field, `index: false` có thể là lựa chọn hợp lý.

Với nhiều field thông dụng, mặc định `index` là `true`. Tuy nhiên, bạn không nên suy ra mọi field có cùng cách lập chỉ mục: `text`, `keyword`, số, ngày, địa lý và vector có các cơ chế khác nhau.

### 3.2. `index: false` có xóa giá trị khỏi document không?

**Không.** Nếu `_source` được lưu, giá trị field vẫn có thể xuất hiện ở `_source`:

~~~json
{
  "_source": {
    "title": "Cà phê rang mộc",
    "internal_note": "Kiểm tra thủ công"
  }
}
~~~

Nhưng `match` trên `internal_note` không hoạt động như trên field `text` được index bình thường. Nếu field không có cấu trúc được hỗ trợ để truy vấn, Elasticsearch có thể báo lỗi thay vì âm thầm quét toàn bộ `_source`.

Điều này quan trọng khi thiết kế các trường như ghi chú nội bộ, payload chẩn đoán, mô tả phụ hoặc thông tin chỉ hiển thị mà không phải tìm kiếm.

### 3.3. Ngoại lệ đáng nhớ: doc-value-only fields

Với **một số kiểu field hỗ trợ doc values** như `keyword`, kiểu số, ngày, boolean hoặc IP, Elasticsearch có thể hỗ trợ truy vấn **khi `index: false` nhưng `doc_values: true`**, thường chậm hơn việc truy vấn trên cấu trúc index được tối ưu.

Ví dụ:

~~~json
{
  "rating": {
    "type": "double",
    "index": false,
    "doc_values": true
  }
}
~~~

Trường `rating` có thể dùng trong sort và aggregation; một số truy vấn kiểu `range` cũng có thể thực hiện qua doc values. Đây không phải lời hứa rằng mọi kiểu truy vấn vẫn hoạt động hay mọi field đều truy vấn được khi không index.

**Phân biệt:**

- `index: false` và `doc_values: true`: có thể vẫn hỗ trợ truy vấn nhất định, nhưng hiệu năng thường không tối ưu cho lọc thường xuyên.
- `index: false` và `doc_values: false`: thường không còn cấu trúc để tìm kiếm/sort/aggregation trên field, dù giá trị có thể vẫn nằm trong `_source` hoặc stored fields.
- `index: true` và `doc_values: false`: vẫn có thể tìm kiếm theo khả năng của field, nhưng không còn phương tiện doc values mặc định cho sort/aggregation/script.

Với điều kiện được dùng thường xuyên để lọc, đừng tắt `index` chỉ để tiết kiệm một ít dung lượng mà không benchmark.

### 3.4. Khi nào cân nhắc `index: false`?

- Dữ liệu cần trả lại cho người dùng nhưng **không bao giờ** dùng làm điều kiện tìm kiếm.
- Giá trị chỉ dùng sort hoặc aggregation trong một workload chấp nhận đặc tính của doc values.
- Payload phụ lớn có thể giữ trong `_source` mà không cần tạo term index, với điều kiện vẫn kiểm soát dung lượng.
- Dữ liệu nhạy cảm không cần index: bỏ search index giúp hạn chế một cách sử dụng, nhưng **không thay thế phân quyền** trên `_source`, snapshots hoặc API.

Nếu mục tiêu là bỏ qua toàn bộ parsing/indexing của một object, còn có cơ chế như `enabled: false` cho object trong những tình huống được hỗ trợ. Nó **khác** với `index: false` trên một field cụ thể và cần được học riêng.

## 4. `doc_values`: lưu theo cột để đọc giá trị của field

### 4.1. Vì sao truy cập theo cột hữu ích?

Khi tìm kiếm bằng inverted index, ta thường đi từ **giá trị/term đến danh sách document**. Nhưng để sort kết quả theo giá, công cụ cần biết **giá của từng document** trong tập kết quả.

Ví dụ:

~~~text
Document      price_vnd
P-001         150000
P-002         320000
P-003         85000
~~~

Cấu trúc **doc values** phục vụ truy cập theo hướng document/field rất phù hợp để sắp xếp, tổng hợp và truy cập giá trị từ script. Về cách tổ chức, đây là cấu trúc định hướng cột, được duy trì trên đĩa cùng các dữ liệu index liên quan.

### 4.2. Mặc định và phạm vi hỗ trợ

`doc_values` thường được bật mặc định cho các kiểu như:

- `keyword`;
- số: `integer`, `long`, `double`...;
- `date`, `boolean`;
- một số kiểu khác tùy khả năng mapping và phiên bản.

**Field `text` được analyzer để full-text search không có `doc_values` theo cùng cơ chế.** Muốn sort/aggregation theo tên hoặc danh mục chính xác, thường tạo một **multi-field `keyword`**:

~~~json
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "raw": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
~~~

Khi đó:

- `name` dùng `match`, `match_phrase`, relevance scoring.
- `name.raw` có thể dùng `term`, sort và aggregation khi giá trị đủ điều kiện được index/doc-values.
- `ignore_above` ở `name.raw` giới hạn khả năng index các chuỗi dài của **subfield**, không tự xóa token trong `name`.

Không nên bật `fielddata` cho mọi `text` chỉ để aggregation; tính năng đó có thể tiêu thụ đáng kể bộ nhớ heap và thường không phù hợp khi có thể dùng `keyword` subfield.

### 4.3. Bật/tắt `doc_values`

~~~json
{
  "mappings": {
    "properties": {
      "category": {
        "type": "keyword",
        "index": true,
        "doc_values": true
      },
      "external_key": {
        "type": "keyword",
        "index": true,
        "doc_values": false
      }
    }
  }
}
~~~

Ở mapping trên:

- `category` phù hợp làm filter, sort và aggregation.
- `external_key` vẫn có thể tra cứu chính xác theo term vì `index: true`; nhưng sort/aggregation dựa vào doc values sẽ không còn như cấu hình mặc định.

`doc_values` không quyết định document có xuất hiện trong `_source` hay không; cũng không đồng nghĩa field đã `store: true`.

### 4.4. Ví dụ Query DSL dùng doc values

~~~http
GET /products_mapping_demo/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "rating": "desc"
    }
  ],
  "_source": ["sku", "title", "rating"]
}
~~~

Nếu `rating` là `double` và `doc_values: true`, Elasticsearch có cơ sở để truy xuất giá trị dùng trong sort ngay cả khi `index: false`.

~~~http
GET /products_mapping_demo/_search
{
  "size": 0,
  "aggs": {
    "average_rating": {
      "avg": {
        "field": "rating"
      }
    }
  }
}
~~~

Aggregation cũng có thể đọc `rating` qua doc values. Nếu chỉ cần tìm kiếm toàn văn trên `title`, các thao tác này không nên thực hiện trực tiếp trên `text` như thể field đã là keyword/numeric.

### 4.5. Có phải doc values luôn giúp tìm kiếm nhanh?

**Không.** Doc values tối ưu cho một số kiểu truy xuất giá trị, nhất là sort/aggregation. Chúng **không phải** giải pháp thay thế tổng quát cho inverted index hoặc cấu trúc tìm kiếm của từng field. Với field thường xuyên xuất hiện trong điều kiện lọc và cần độ trễ thấp, index phù hợp có thể quan trọng hơn khả năng tồn tại của doc values.

Không nhầm `doc_values` (cấu trúc vật lý) với phần `fields` trong response: một field có thể được trả qua Fields API mà không đồng nghĩa cơ chế lấy dữ liệu là `stored_fields` hay `_source` duy nhất.

## 5. `store`: lưu riêng giá trị field để fetch

### 5.1. `store: true` thực sự làm gì?

Mặc định, nhiều field có `store: false`. Elasticsearch vẫn có thể trả lại giá trị từ `_source`. Nếu bật `store: true` cho field được hỗ trợ, giá trị của field đó được **lưu riêng** trong các stored fields của Lucene để có thể yêu cầu lấy trực tiếp.

~~~json
{
  "properties": {
    "sku": {
      "type": "keyword",
      "store": true
    },
    "description": {
      "type": "text",
      "store": false
    }
  }
}
~~~

Không phải mọi trường nên bật `store: true`. Nếu `_source` đã đáp ứng việc trả dữ liệu, lưu thêm một bản riêng có thể làm tăng dung lượng mà chưa mang lại lợi ích.

### 5.2. `store` độc lập với `index` và `doc_values`

Một field có thể chỉ được dùng để hiển thị:

~~~json
{
  "internal_note": {
    "type": "text",
    "index": false,
    "store": true
  }
}
~~~

Nó **không được lập chỉ mục cho truy vấn văn bản**, nhưng giá trị có thể lấy qua `stored_fields`. Ví dụ:

~~~http
GET /products_mapping_demo/_search
{
  "_source": false,
  "stored_fields": ["internal_note"],
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Một hit điển hình:

~~~json
{
  "_index": "products_mapping_demo",
  "_id": "1",
  "_score": 1.0,
  "fields": {
    "internal_note": ["Đã kiểm tra thủ công"]
  }
}
~~~

Các trường metadata/điểm là minh họa; giá trị `_score` phụ thuộc truy vấn và thống kê index. **Lưu ý quan trọng:** `stored_fields` có thể trả giá trị trong **mảng**, kể cả khi trong `_source` đó là scalar.

### 5.3. `store`, `_source` và `doc_values` khác nhau ở đâu?

| Khía cạnh | `_source` | `store: true` | `doc_values: true` |
|---|---|---|---|
| Phạm vi giá trị | Document JSON nguồn hoặc biểu diễn source theo chế độ index | Field được lưu riêng | Giá trị được mã hóa theo cột của field |
| Mục tiêu phổ biến | Trả document, reindex/update theo khả năng index | Fetch riêng một field | Sort, aggregation, script và một số query |
| Dùng để tìm toàn văn? | Không trực tiếp | Không | Không phải lựa chọn cho `text` |
| Dùng để sort/aggregation? | Không phải cấu trúc mặc định | Không phải cấu trúc mặc định | Có, với kiểu được hỗ trợ |
| Cấu hình | `_source` và index mode phù hợp | `store` trên field | `doc_values` trên field |
| Hành vi với `null` | Giữ giá trị nguồn | Phụ thuộc giá trị lưu thực tế | Chịu tác động của `null_value` ở lớp index nếu có |

**Không nên tắt `_source` chỉ vì đã bật `store`.** `_source` có vai trò quan trọng đối với nhiều chức năng Elasticsearch, reindex và thao tác cập nhật; chế độ nguồn và khả năng tắt nguồn còn có thể phụ thuộc loại index và phiên bản. Tối ưu hóa này cần đánh giá riêng, không suy ra từ `store: true`.

### 5.4. Khi nào `store: true` có thể đáng cân nhắc?

- Ứng dụng thường chỉ cần một số field nhỏ trong document có `_source` rất lớn.
- Có nhu cầu fetch riêng giá trị field trong cấu hình lưu trữ được hỗ trợ.
- Đã đo đủ lợi ích đối với latency/payload so với chi phí lưu thêm dữ liệu.

Ngược lại, nếu chỉ muốn HTTP response gọn hơn, **`_source` filtering** là bước nên xem trước. Cách này chọn field được trả cho client mà không cần lưu thêm stored field:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match_all": {}
  }
}
~~~

Việc giới hạn response không tự chứng minh giảm I/O đọc source ở mọi tình huống; tối ưu thực tế cần benchmark.

## 6. `null_value`: tạo giá trị có thể tìm kiếm cho `null` tường minh

### 6.1. Tại sao `null` thường khó tìm?

Với một field được lập chỉ mục bình thường, ba document sau khác nhau trong `_source`:

~~~json
{"sku": "SKU-001", "status": "available"}
{"sku": "SKU-002", "status": null}
{"sku": "SKU-003"}
~~~

Mặc định, một `null` tường minh thường **không tạo giá trị được index**. Trường vắng mặt cũng không tạo giá trị; do đó, truy vấn `exists` có thể không phân biệt được hai trường hợp này nếu chỉ nhìn cấu trúc index.

`null_value` cho phép thay `null` tường minh bằng một **sentinel** hợp lệ khi lập chỉ mục:

~~~json
{
  "status": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

Khi ghi:

~~~json
{
  "sku": "SKU-002",
  "status": null
}
~~~

Elasticsearch có thể ghi nhận giá trị `__NULL__` cho `status` trong cấu trúc index/doc values, để bạn truy vấn bằng:

~~~json
{
  "query": {
    "term": {
      "status": "__NULL__"
    }
  }
}
~~~

**Nhưng `_source.status` vẫn là `null`**, không bị biến thành chuỗi `"__NULL__"`. Đây là lý do cùng một document có thể trông khác nhau khi bạn xem `_source` so với kết quả truy vấn.

### 6.2. `null_value` không xử lý mọi dạng “không có giá trị”

| Dữ liệu đầu vào | Có xử lý bởi `null_value`? | Ý nghĩa |
|---|---|---|
| `"status": null` | Có, nếu type hỗ trợ và đã cấu hình | Index sentinel |
| Không có khóa `status` | Không | Trường thiếu vẫn thiếu |
| `"status": []` | Không | Mảng rỗng không có phần tử để lập chỉ mục |
| `"status": ["active", null]` | Phần tử `null` có thể dùng sentinel | Có thể có cả term `active` và sentinel |
| `"status": ""` | Không tự hiểu là null | Chuỗi rỗng là một giá trị khác nếu type hỗ trợ |
| `"status": "unknown"` | Không | Giá trị string thật, khác sentinel trừ khi vô tình trùng nhau |

Điều quan trọng nhất là phân biệt **explicit null** với **missing field**. Nếu nghiệp vụ cần tìm cả document thiếu field và document chứa `null`, chỉ cấu hình `null_value` chưa đủ; cần thiết kế biểu diễn dữ liệu từ nguồn hoặc logic truy vấn bổ sung.

### 6.3. Chọn sentinel có chủ đích

Sentinel phải là giá trị **hợp lệ cho field type**. Ví dụ:

~~~json
{
  "properties": {
    "status": {
      "type": "keyword",
      "null_value": "__NULL__"
    },
    "price_vnd": {
      "type": "long",
      "null_value": -1
    }
  }
}
~~~

`-1` chỉ là ví dụ nếu miền giá hợp lệ của hệ thống không bao giờ chứa giá âm. Nếu `-1` cũng có thể là giá trị thật, term/range/aggregation trên nó không phân biệt được dữ liệu gốc `null` với dữ liệu gốc `-1`.

Các nguyên tắc:

1. Dùng sentinel **không trùng giá trị hợp lệ** theo quy tắc nghiệp vụ.
2. Ghi rõ ý nghĩa trong schema/API; đừng để client hiểu `__NULL__` như trạng thái thật.
3. Cẩn thận với aggregation: sentinel có thể xuất hiện như một bucket hoặc góp vào số liệu.
4. Nếu cần phân biệt ba trạng thái **thiếu**, **null**, **có giá trị**, xem xét thêm field biểu thị trạng thái dữ liệu do hệ thống ghi tạo ra.
5. Không tùy tiện dùng `null_value` trên object, nested hoặc text; kiểm tra type hỗ trợ.

### 6.4. `exists` thay đổi ra sao?

Giả sử `status` có `null_value: "__NULL__"`:

- Với `"status": "available"`: `exists(status)` khớp.
- Với `"status": null`: `exists(status)` cũng có thể khớp vì có sentinel được index.
- Với document hoàn toàn không có `status`: `exists(status)` không khớp.
- Với `"status": []`: không có giá trị được index; không khớp trừ khi cấu trúc dữ liệu khác tạo giá trị.

Nếu muốn tìm các document có null tường minh đã được index bằng sentinel, dùng truy vấn `term` trên sentinel. Nếu muốn tìm field **thiếu giá trị được lập chỉ mục**, có thể dùng `must_not` với `exists` nhưng cần hiểu các nguyên nhân không được index khác, đặc biệt `ignore_above` và `index/doc_values` đều tắt.

## 7. `ignore_above`: bỏ qua giá trị chuỗi quá dài khi lập chỉ mục

### 7.1. Cơ chế

Với một số kiểu field biểu diễn chuỗi chính xác như `keyword`, `ignore_above` chỉ định giới hạn độ dài chuỗi được chấp nhận để index. Ví dụ:

~~~json
{
  "properties": {
    "tags": {
      "type": "keyword",
      "ignore_above": 12
    }
  }
}
~~~

Nếu dữ liệu đầu vào có:

~~~json
{
  "tags": ["coffee", "very-long-tag-value"]
}
~~~

Thì:

- `"coffee"` ngắn hơn hoặc bằng ngưỡng → được index như một giá trị `keyword`.
- `"very-long-tag-value"` dài hơn ngưỡng → giá trị đó bị bỏ qua ở các cấu trúc lập chỉ mục tương ứng.
- Cả hai giá trị vẫn còn trong `_source` nếu source được lưu.
- Một `term` query tìm chính xác `"very-long-tag-value"` trên `tags` sẽ **không tìm được** document này chỉ dựa trên giá trị bị bỏ qua, dù chuỗi hiện diện trong JSON nguồn.
- Mảng được xét **theo từng phần tử chuỗi**; phần tử hợp lệ không bị bỏ chỉ vì phần tử khác dài quá ngưỡng.

**`ignore_above` không cắt ngắn chuỗi thành 12 ký tự.** Nó chọn có đưa giá trị vào cấu trúc lập chỉ mục hay không. Trường hợp một giá trị bị bỏ qua có thể làm `exists` không khớp nếu không còn giá trị nào khác được index.

### 7.2. Khi nào hữu ích?

- Field `keyword` nhận giá trị từ bên ngoài mà một số chuỗi bất thường quá dài.
- Multi-field tên/mô tả có `text` phục vụ full-text và `keyword` subfield phục vụ so khớp/sort chính xác.
- Tránh lập chỉ mục những keyword rất dài không có ích cho phân tích mà có thể làm tăng chi phí hoặc gặp giới hạn term byte của Lucene.
- Chủ động định nghĩa “giá trị quá dài không còn đủ điều kiện tìm kiếm chính xác” và kiểm tra tác động lên nghiệp vụ.

Ví dụ multi-field:

~~~json
{
  "properties": {
    "title": {
      "type": "text",
      "fields": {
        "exact": {
          "type": "keyword",
          "ignore_above": 20
        }
      }
    }
  }
}
~~~

Với `title = "Máy xay cà phê cầm tay loại tốt"`:

- Các token do analyzer sinh ra ở `title` vẫn có thể được lập chỉ mục để tìm full-text.
- Vì giá trị đầy đủ dài hơn 20 ký tự, subfield `title.exact` không có giá trị indexed/doc-values cho chuỗi đó.
- Sort hoặc aggregation trên `title.exact` sẽ coi document như thiếu giá trị ở subfield ấy.

Điều này giải thích trường hợp người dùng **tìm được** sản phẩm bằng `match` nhưng không thấy nó trong bucket aggregation theo `title.exact` như mong đợi.

### 7.3. Độ dài ký tự và giới hạn byte của Lucene

`ignore_above` thường được nêu bằng **số ký tự** của giá trị chuỗi. Tuy nhiên, Lucene còn có giới hạn độ dài term theo **byte UTF-8** (cỡ tối đa 32.766 byte cho một term trong những phiên bản phổ biến). Một chuỗi Unicode có thể cần nhiều byte hơn số ký tự.

Vì vậy:

- Không đặt ngưỡng cực lớn chỉ vì dữ liệu tiếng Việt trông có ít ký tự.
- Cẩn thận với emoji hoặc ký tự có biểu diễn UTF-8 nhiều byte.
- Chọn ngưỡng dựa trên nhu cầu truy vấn thực tế, đặc điểm nguồn dữ liệu và phiên bản Elasticsearch/Lucene.
- Nếu dữ liệu cần tìm nguyên chuỗi rất dài, xem lại thiết kế: lưu ở `text` để tìm theo từ, hash/ID chuẩn hóa cho so khớp chính xác, hoặc một cấu trúc phù hợp khác. Không giả định mọi chuỗi đều nên trở thành một keyword term duy nhất.

### 7.4. Mặc định và dynamic mapping

Trong một số kiểu dynamic mapping phổ biến, Elasticsearch tạo subfield `keyword` cho chuỗi và gắn `ignore_above: 256`. Đây là **một hành vi theo ngữ cảnh/version**, không phải lý do để cho rằng mọi field `keyword` khai báo tường minh đều mặc định là 256.

Luôn xem cấu hình thực tế:

~~~http
GET /products_mapping_demo/_mapping
~~~

Nếu thấy `title.exact.ignore_above: 20`, hãy hiểu rằng giá trị vượt 20 ký tự có thể thiếu ở subfield chính xác, dù `title` dạng `text` vẫn được tìm kiếm bình thường.

### 7.5. Nhận diện giá trị bị bỏ qua

Trong các phiên bản và kiểu dữ liệu có hỗ trợ, Elasticsearch có thể cung cấp metadata `_ignored` hoặc các thông tin như `ignored_field_values` khi dùng Fields API để hỗ trợ chẩn đoán giá trị bị bỏ qua. Chi tiết biểu diễn phụ thuộc API/phiên bản.

Không lấy sự vắng mặt của `_ignored` làm bằng chứng duy nhất rằng dữ liệu đã được index. Phương pháp kiểm tra vững chắc hơn:

1. Đọc mapping và ngưỡng `ignore_above`.
2. Đọc `_source` của document để thấy giá trị đầu vào.
3. Kiểm tra bằng `term` hoặc `exists` trên field/subfield phù hợp.
4. Nếu cần, dùng thông tin ignored fields theo phiên bản để bổ trợ điều tra.

## 8. So sánh năm tham số theo tình huống

| Tham số | Điều khiển | Tác động thường thấy khi tắt/bật | Có làm thay đổi `_source` gốc? |
|---|---|---|---|
| `index` | Search index của field | Tắt có thể làm mất khả năng truy vấn nhanh; một số loại còn query được qua doc values | Không |
| `doc_values` | Giá trị theo cột | Tắt thường ảnh hưởng sort/aggregation/script | Không |
| `store` | Stored field riêng | Bật cho phép lấy riêng field bằng `stored_fields` | Không |
| `null_value` | Giá trị thay thế khi index `null` tường minh | Cho phép tìm sentinel/`exists` theo biểu diễn lập chỉ mục | Không |
| `ignore_above` | Ngưỡng dài chuỗi được index | Giá trị vượt ngưỡng không tham gia tra cứu/sort/aggregation theo cấu trúc liên quan | Không |

### 8.1. Các cấu hình điển hình

**Tra cứu theo mã sản phẩm + nhóm danh mục:**

~~~json
{
  "sku": {
    "type": "keyword",
    "index": true,
    "doc_values": true
  },
  "category": {
    "type": "keyword",
    "index": true,
    "doc_values": true
  }
}
~~~

**Tìm toàn văn và sort theo tên chính xác:**

~~~json
{
  "title": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
~~~

**Giá trị chỉ cần hiển thị:**

~~~json
{
  "internal_note": {
    "type": "text",
    "index": false,
    "store": true
  }
}
~~~

**Thống kê theo một điểm số, ít dùng để filter:**

~~~json
{
  "rating": {
    "type": "double",
    "index": false,
    "doc_values": true
  }
}
~~~

**Trạng thái phân biệt null tường minh:**

~~~json
{
  "status": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

Những snippet này minh họa cấu hình của **field**, không phải toàn bộ body `PUT index`. Khi triển khai, đặt chúng dưới `mappings.properties` đúng schema Elasticsearch.

## 9. Lab REST API: thấy cùng một giá trị ở các cấu trúc khác nhau

Lab dùng môi trường Elasticsearch thử nghiệm, thao tác bằng **Kibana Dev Tools Console** hoặc HTTP client tương thích. Cần quyền tạo index, ghi và đọc document. Các số liệu về `took`, `_score` hoặc thời gian thực thi chỉ là ví dụ, không cần giống hệt giữa các lần chạy.

### 9.1. Bước 1 — Tạo mapping có đủ năm tham số

~~~http
PUT /products_mapping_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword",
        "index": true,
        "doc_values": true,
        "store": true
      },
      "title": {
        "type": "text",
        "index": true,
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 20
          }
        }
      },
      "status": {
        "type": "keyword",
        "null_value": "__NULL__"
      },
      "tags": {
        "type": "keyword",
        "ignore_above": 12
      },
      "rating": {
        "type": "double",
        "index": false,
        "doc_values": true
      },
      "internal_note": {
        "type": "text",
        "index": false,
        "store": true
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

**Giải thích các lựa chọn:**

- `dynamic: "strict"` giúp bài lab nhận ra field chưa khai báo thay vì tự tạo mapping ngoài ý muốn.
- `sku` vừa được index, vừa có doc values và stored field để so sánh.
- `title` tìm theo token; `title.exact` có ngưỡng 20 ký tự, dùng minh họa việc bị bỏ qua.
- `status` phân biệt null tường minh với vắng mặt bằng sentinel.
- `tags` dùng ngưỡng thấp 12 ký tự để dễ tạo test case.
- `rating` có doc values nhưng không có search index.
- `internal_note` không được index mà được lưu riêng để fetch.
- `created_at` là date chuẩn, minh họa field mà ứng dụng thường dùng range/sort.

Trong production, số 12/20 là **cố ý nhỏ để thử nghiệm**, không phải ngưỡng gợi ý chung cho sản phẩm. Chọn ngưỡng phù hợp dữ liệu và loại truy vấn.

### 9.2. Bước 2 — Thêm bốn document

~~~http
PUT /products_mapping_demo/_doc/1?refresh=true
{
  "sku": "SKU-001",
  "title": "Cà phê rang mộc",
  "status": "available",
  "tags": ["coffee", "very-long-tag-value"],
  "rating": 4.2,
  "internal_note": "Đã kiểm tra thủ công",
  "created_at": "2026-01-10T08:00:00Z"
}
~~~

~~~http
PUT /products_mapping_demo/_doc/2?refresh=true
{
  "sku": "SKU-002",
  "title": "Máy xay cà phê cầm tay loại tốt",
  "status": null,
  "tags": ["appliance"],
  "rating": 4.6,
  "internal_note": "Chưa duyệt ảnh mô tả",
  "created_at": "2026-01-11T09:00:00Z"
}
~~~

~~~http
PUT /products_mapping_demo/_doc/3?refresh=true
{
  "sku": "SKU-003",
  "title": "Ấm pha cà phê",
  "tags": [],
  "rating": 3.9,
  "internal_note": "Hàng chưa niêm yết",
  "created_at": "2026-01-12T10:00:00Z"
}
~~~

~~~http
PUT /products_mapping_demo/_doc/4?refresh=true
{
  "sku": "SKU-004",
  "title": "Bình giữ nhiệt",
  "status": "available",
  "tags": ["coffee"],
  "rating": 4.8,
  "internal_note": "Được phép hiển thị",
  "created_at": "2026-01-13T11:00:00Z"
}
~~~

Kỳ vọng trong `_source`:

| ID | `status` | `title.exact` | `tags` |
|---|---|---|---|
| 1 | `available` | Có indexed value vì ngắn hơn 20 ký tự | `coffee` được index; chuỗi dài không được index |
| 2 | `null` tường minh | Không có indexed value vì tiêu đề dài hơn 20 | `appliance` được index |
| 3 | Thiếu field | Có indexed value | Mảng rỗng không tạo term |
| 4 | `available` | Có indexed value | `coffee` được index |

Tại lab này, dùng `refresh=true` để search thấy document sau mỗi request. Đây là lựa chọn cho demo; gửi refresh liên tục trong luồng ghi production có thể ảnh hưởng throughput và chi phí tài nguyên.

### 9.3. Bước 3 — Xem `_source` để xác nhận dữ liệu gốc

~~~http
GET /products_mapping_demo/_doc/2
~~~

Bạn sẽ thấy:

~~~json
{
  "_source": {
    "sku": "SKU-002",
    "title": "Máy xay cà phê cầm tay loại tốt",
    "status": null,
    "tags": ["appliance"],
    "rating": 4.6,
    "internal_note": "Chưa duyệt ảnh mô tả",
    "created_at": "2026-01-11T09:00:00Z"
  }
}
~~~

Đoạn JSON trên chỉ trích nhánh `_source`. Thực tế GET còn có metadata `_index`, `_id`, `_version`, `_seq_no`, `_primary_term` hoặc các trường khác tùy request.

Quan sát rằng `status` vẫn là `null` dù mapping có `null_value: "__NULL__"`. Đây là điểm cốt lõi.

### 9.4. Bước 4 — Tìm null tường minh bằng sentinel

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "status"],
  "query": {
    "term": {
      "status": "__NULL__"
    }
  }
}
~~~

**Kỳ vọng:** document `2` khớp, vì giá trị `status: null` đã được biểu diễn thành sentinel trong index.

Thử truy vấn tồn tại:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "status"],
  "query": {
    "exists": {
      "field": "status"
    }
  }
}
~~~

**Kỳ vọng:** document `1`, `2`, `4`. Document `3` không có field `status` nên không khớp. Điều này cho thấy `exists` hoạt động dựa trên giá trị có thể lập chỉ mục, không chỉ kiểm tra khóa xuất hiện trong JSON gốc.

Tìm field thiếu:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "status"],
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "status"
          }
        }
      ]
    }
  }
}
~~~

**Kỳ vọng:** `SKU-003`. Không nhầm trường hợp này với `SKU-002` có `null` tường minh.

### 9.5. Bước 5 — Chứng minh `ignore_above` không cắt nội dung nguồn

Truy vấn trên `tags`:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "tags"],
  "query": {
    "term": {
      "tags": "coffee"
    }
  }
}
~~~

**Kỳ vọng:** `SKU-001` và `SKU-004`.

Nhưng:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "tags"],
  "query": {
    "term": {
      "tags": "very-long-tag-value"
    }
  }
}
~~~

**Kỳ vọng:** không có hit, vì giá trị dài hơn ngưỡng `ignore_above: 12`.

Đọc lại:

~~~http
GET /products_mapping_demo/_doc/1
~~~

Bạn sẽ thấy `"very-long-tag-value"` vẫn tồn tại nguyên vẹn trong `_source.tags`. Elasticsearch bỏ qua nó ở các cấu trúc lập chỉ mục liên quan, chứ không sửa chuỗi nguồn.

### 9.6. Bước 6 — Multi-field có giá trị tìm kiếm khác nhau

Thử:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "title"],
  "query": {
    "exists": {
      "field": "title.exact"
    }
  }
}
~~~

**Kỳ vọng:** document `1`, `3`, `4`. Với `2`, tiêu đề dài hơn 20 ký tự nên `title.exact` không có indexed value.

Sau đó truy vấn `match` trên field `title` gốc:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "máy xay cà phê"
    }
  }
}
~~~

Document `2` vẫn là một ứng viên phù hợp cho tìm kiếm toàn văn, vì `ignore_above` chỉ đặt trên `title.exact`. Analyzer mặc định có thể ảnh hưởng cách tách token tiếng Việt, nên hãy dùng `_analyze` khi cần giải thích chính xác những term nào được sinh ra.

### 9.7. Bước 7 — Sort/aggregation trên field có doc values

`rating` trong mapping có `index: false` và `doc_values: true`.

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "rating"],
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "rating": {
        "order": "desc"
      }
    }
  ]
}
~~~

Kỳ vọng thứ tự rating cao tới thấp: `SKU-004`, `SKU-002`, `SKU-001`, `SKU-003`.

~~~http
GET /products_mapping_demo/_search
{
  "size": 0,
  "aggs": {
    "avg_rating": {
      "avg": {
        "field": "rating"
      }
    }
  }
}
~~~

Giá trị trung bình được tính từ `4.2, 4.6, 3.9, 4.8`, tức khoảng `4.375`. Các giá trị kiểu floating point có thể có biểu diễn số gần tương đương tùy client/engine.

Để thấy trường hợp **doc-value-only query** được hỗ trợ trên kiểu số, thử:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "rating"],
  "query": {
    "range": {
      "rating": {
        "gte": 4.5
      }
    }
  }
}
~~~

Kỳ vọng `SKU-002` và `SKU-004`. Việc truy vấn có thể hoạt động **không có nghĩa** `index: false` tối ưu cho filter range thường xuyên. Hãy so sánh hiệu năng trên dữ liệu lớn với `index: true`.

### 9.8. Bước 8 — Lấy riêng stored field

~~~http
GET /products_mapping_demo/_search
{
  "_source": false,
  "stored_fields": ["internal_note", "sku"],
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Phần hit minh họa:

~~~json
{
  "_id": "1",
  "fields": {
    "internal_note": ["Đã kiểm tra thủ công"],
    "sku": ["SKU-001"]
  }
}
~~~

- `internal_note` có `store: true` dù `index: false`.
- `sku` có thể dùng để tìm do `index: true` và được fetch như stored field vì `store: true`.
- Kết quả `fields` trả mảng trong trường hợp stored fields; ứng dụng cần xử lý đúng cấu trúc.
- Không suy ra `internal_note` có thể tìm kiếm bằng `match` chỉ vì nó được trả về.

Để so sánh, đọc lại với `_source` filtering:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "internal_note"],
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Lúc này dữ liệu đến từ nhánh `_source` trong response, thường có dạng scalar đúng JSON nguồn; đó là đường lấy dữ liệu khác với `stored_fields`.

### 9.9. Bước 9 — Kiểm tra mapping thay vì suy đoán

~~~http
GET /products_mapping_demo/_mapping
~~~

Hãy kiểm tra:

- `title.exact.ignore_above = 20`.
- `tags.ignore_above = 12`.
- `status.null_value = "__NULL__"`.
- `rating.index = false` và `rating.doc_values = true`.
- `internal_note.index = false` và `internal_note.store = true`.
- `sku.index = true`, `sku.doc_values = true`, `sku.store = true`.

Sau đó so sánh kết quả `_search`, `_doc`, `stored_fields`, `exists` và aggregation. Cùng một document có các “góc nhìn” khác nhau tùy cấu trúc được dùng.

## 10. Các hiểu lầm và lỗi cấu hình phổ biến

### 10.1. “Có trong `_source` thì chắc chắn tìm được”

**Sai.** `_source` là biểu diễn dữ liệu nguồn, không phải bản đồ đầy đủ của các term đã index. Field có thể bị `index: false`, giá trị dài bị `ignore_above` hoặc `null` không tạo giá trị index nếu thiếu `null_value`. Trường hợp đó dữ liệu vẫn xuất hiện trong JSON nguồn.

**Cách kiểm tra:** mapping → analyzer/type → điều kiện `null_value`/`ignore_above` → query phù hợp.

### 10.2. “`index: false` thì mất mọi khả năng đọc field”

**Sai.** Dữ liệu có thể đọc từ `_source` hoặc stored fields. Một số kiểu có `doc_values: true` còn hỗ trợ sort, aggregation và truy vấn nhất định. Nhưng nên hiểu đặc tính hiệu năng và khả năng theo từng field type.

### 10.3. “`doc_values: true` giúp tìm full-text”

**Sai.** `text` thường dùng inverted index do analyzer tạo term. `doc_values` không thay thế token positions, analyzer, relevance scoring hoặc Query DSL toàn văn.

### 10.4. “Muốn trả một field phải bật `store: true`”

**Sai.** Mặc định, ứng dụng có thể trả field từ `_source`. Stored fields là cấu trúc bổ sung khi thực sự cần. Bật `store: true` cho mọi field có thể tăng dung lượng index và không bảo đảm cải thiện tốc độ.

### 10.5. “`null_value` sửa JSON thành sentinel”

**Sai.** `null_value` thay thế giá trị cho **mục đích lập chỉ mục**, còn `_source` thường giữ `null` nguyên bản. Dễ xảy ra khác biệt giữa log nhìn từ API và số liệu aggregation.

### 10.6. “`null_value` cũng xử lý field không tồn tại”

**Sai.** Trường thiếu, `[]` và explicit `null` là các trường hợp khác nhau. Muốn phân biệt đầy đủ, hệ thống ghi cần định nghĩa schema/trạng thái rõ ràng.

### 10.7. “`ignore_above` cắt chuỗi rồi index phần đầu”

**Sai.** Với `keyword` được hỗ trợ, chuỗi quá ngưỡng bị bỏ qua ở index/doc values. Không được coi giá trị rút ngắn là term có thể tìm kiếm. `_source` vẫn có chuỗi dài nếu nguồn được lưu.

### 10.8. “Dùng field trong aggregation là có thể tin số bucket luôn đầy đủ”

**Sai.** Nếu field keyword có `ignore_above`, các giá trị dài có thể không xuất hiện trong aggregation mặc dù còn trong `_source`. Nếu mapping dùng `null_value`, sentinel có thể trở thành bucket. Ngoài ra, một số kiểu aggregation phân tán có sai số hoặc giới hạn riêng.

### 10.9. “Tắt cả `index` và `doc_values` rồi vẫn dùng `exists` được như trước”

**Không nên giả định.** `exists` phụ thuộc khả năng nhận diện giá trị đã index; nếu field không có cả hai cấu trúc, kết quả/khả năng query sẽ không còn như cấu hình mặc định. Khi cần xác định một giá trị thật sự tồn tại trong JSON nguồn, hãy xét bài toán biểu diễn dữ liệu và loại field phù hợp.

### 10.10. “Có thể đổi các tham số mapping tùy ý rồi dữ liệu cũ tự cập nhật”

**Sai.** Những thay đổi ảnh hưởng cấu trúc index/doc values/stored field hoặc xử lý term thường **không tự biến đổi document đã index**. Nhiều thiết lập không thể thay đổi trực tiếp trên field hiện có hoặc chỉ có tác dụng đối với document được index lại. Cần lên kế hoạch tạo index mới, reindex và chuyển alias khi thay đổi tác động đến dữ liệu cũ.

## 11. Thực hành thiết kế mapping cho ứng dụng thực tế

### 11.1. Từ yêu cầu API đến quyết định từng field

Giả sử hệ thống thương mại điện tử cần:

- Tìm sản phẩm theo từ khóa từ tên/mô tả.
- Lọc theo SKU, danh mục, trạng thái.
- Sắp xếp theo giá và ngày tạo.
- Hiển thị ghi chú nội bộ cho nhân viên đã có quyền.
- Không tìm kiếm hoặc thống kê trên một payload chẩn đoán dài.
- Phân biệt trạng thái “chưa xác định” với “chưa có field”.
- Không làm index phình to vì một số mã keyword bất thường.

Một mapping hợp lý thường có:

| Field | Loại gợi ý | Search index | Doc values | Store | Ghi chú |
|---|---|---|---|---|---|
| `title` | `text` | Có | Không theo kiểu `text` | Tùy nhu cầu | Analyzer phù hợp tiếng Việt |
| `title.raw` | `keyword` | Có | Có | Thường không | `ignore_above` theo nhu cầu |
| `sku` | `keyword` | Có | Có nếu cần sort/agg | Tùy | Ràng buộc uniqueness phải giải quyết ở nguồn nghiệp vụ |
| `price_vnd` | `long` | Có nếu filter range | Có | Không cần | Dùng đơn vị tiền nguyên, tránh sai số float |
| `category` | `keyword` | Có | Có | Không cần | Dùng cho filter/aggregation |
| `status` | `keyword` | Có | Có | Không cần | Sentinel `null_value` chỉ khi thật cần |
| `internal_note` | `text` | Không nếu chỉ hiển thị | Không | Tùy | Kiểm soát quyền ở API |
| `debug_payload` | Có thể giữ ngoài index | Không nếu không query | Không | Không cần | Cân nhắc lưu ở nguồn khác |

Không nên sao chép bảng này thành “best practice cho mọi hệ thống”. Nhu cầu dữ liệu, yêu cầu đối soát và độ dài chuỗi thực tế sẽ thay đổi lựa chọn.

### 11.2. Tránh tối ưu một field mà phá vỡ khả năng vận hành

Các tham số mapping tiết kiệm dung lượng có thể ảnh hưởng việc điều tra sự cố:

- Tắt `index` khiến công cụ hỗ trợ không còn lọc được theo field.
- Tắt `doc_values` khiến dashboard dùng aggregation bị lỗi.
- Đặt `ignore_above` quá nhỏ làm tag/danh mục không xuất hiện trong bucket.
- Dùng sentinel trùng giá trị nghiệp vụ làm đếm sai hoặc lẫn null với giá trị thật.
- Chỉ dùng stored fields mà bỏ nhu cầu tái lập dữ liệu gốc khiến reindex/migration khó khăn.

Trước khi áp dụng, ghi rõ **những query nào phải tiếp tục chạy**, đâu là dữ liệu chuẩn, khả năng rollback và cách đối chiếu index mới.

### 11.3. Thay mapping và reindex

Một kế hoạch cơ bản:

1. Đánh giá mapping hiện tại, số document và tập truy vấn thực tế.
2. Tạo `products_v2` với cấu hình mapping mới (ví dụ thay `ignore_above` hoặc cách lưu field).
3. Đọc lại document nguồn, reindex/backfill từ system of record hoặc index nguồn phù hợp; kiểm soát các thay đổi phát sinh trong thời gian sao chép.
4. Kiểm tra số lượng document, truy vấn `term`/`exists`/`range`, sort, aggregation và fetch trên cả hai phiên bản.
5. Kiểm thử những trường hợp biên: `null`, missing field, `[]`, chuỗi dài, tiếng Việt có dấu, dữ liệu lỗi.
6. Chuyển read/write alias theo quy trình có kiểm soát và có phương án rollback.
7. Chỉ xóa index cũ khi đạt điều kiện khôi phục/đối soát.

**Chú ý:** API `_reindex` thông thường lấy document source rồi lập chỉ mục theo mapping đích. Nếu source thiếu một trường, hoặc xử lý sentinel/ignore_above khác ở index mới, tập term sẽ thay đổi. Vì vậy, cùng một JSON gốc có thể cho kết quả query khác nhau sau reindex; đó có thể là mục tiêu của thay mapping, nhưng phải được kiểm chứng.

### 11.4. Hiệu năng và chi phí phải đo

Đánh giá cấu hình bằng:

- Kích thước index, doc values và stored fields ở workload đại diện.
- Tốc độ ghi/indexing, refresh và merge dưới tải.
- Latency p95/p99 của truy vấn quan trọng, đặc biệt doc-value-only queries.
- Độ chính xác của sort/aggregation, tỷ lệ giá trị bị bỏ do `ignore_above`.
- Số document có null tường minh, missing field, sentinel và giá trị bất thường.
- Chi phí snapshot/restore và khả năng reindex.

Một field tiết kiệm dung lượng đĩa có thể làm truy vấn tốn CPU/I/O hơn; ngược lại, lưu thêm doc values trên field không dùng đến cũng là chi phí. Không có cấu hình tối ưu nếu không biết workload.

### 11.5. Bảo mật và dữ liệu nhạy cảm

Nếu field chứa thông tin nhạy cảm, việc đặt `index: false` chỉ làm giảm một số cách truy vấn. Field vẫn có thể tồn tại trong `_source`, `stored_fields`, snapshots hoặc các bản sao dữ liệu. Cần chính sách dữ liệu tối thiểu, phân quyền field/document khi phù hợp, kiểm soát client và các luồng sao chép. Không dùng `store: false` hay `ignore_above` như một công cụ xóa dữ liệu bảo mật.

## 12. Bài tập tự kiểm tra

### Bài 1 — Phân biệt truy vấn và fetch

Mapping:

~~~json
{
  "properties": {
    "memo": {
      "type": "text",
      "index": false,
      "store": true
    },
    "priority": {
      "type": "integer",
      "index": true,
      "doc_values": false
    }
  }
}
~~~

Hãy trả lời:

1. Có thể lấy `memo` bằng `stored_fields` không?
2. Có nên mong đợi `match` trên `memo` hoạt động như field `text` có index?
3. Có thể dùng `priority` trong truy vấn lọc kiểu số không?
4. Sort/aggregation theo `priority` còn hoạt động như khi `doc_values: true` không?

**Gợi ý đáp án:** (1) Có; (2) Không; (3) Có thể truy vấn nhờ `index: true`; (4) Không thể dựa vào khả năng sort/aggregation mặc định qua doc values, vì chúng đã bị tắt.

### Bài 2 — Null hay missing?

Mapping:

~~~json
{
  "status": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

Dữ liệu:

~~~text
A: { "status": null }
B: { "status": "open" }
C: {}
D: { "status": [] }
~~~

Hỏi: `term(status, "__NULL__")` tìm được gì? `exists(status)` tìm được gì?

**Đáp án:** `term` tìm A; `exists` tìm A và B. C thiếu field, D có mảng rỗng nên không sinh indexed value.

### Bài 3 — Chuỗi dài và multi-field

Mapping:

~~~json
{
  "title": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 10
      }
    }
  }
}
~~~

Document:

~~~json
{
  "title": "Elasticsearch nâng cao"
}
~~~

Câu hỏi: Vì sao `match` trên `title` vẫn có thể tìm document nhưng `term` trên `title.raw` với toàn bộ chuỗi không tìm thấy?

**Đáp án:** `title` tạo token cho full-text; `title.raw` là keyword subfield với giới hạn 10 ký tự, nên toàn chuỗi vượt giới hạn bị bỏ khi index subfield.

### Bài 4 — Chọn cách lưu cho số liệu

Ứng dụng dùng field `latency_ms` để sort dashboard, tính percentile và thỉnh thoảng lọc theo range. Hãy đề xuất mapping và nêu đánh đổi khi để `index:false, doc_values:true` so với bật cả hai.

**Gợi ý:** `long` hoặc kiểu số phù hợp, `doc_values: true` là quan trọng cho sort/aggregation; `index: true` đáng cân nhắc khi lọc range thường xuyên và cần độ trễ thấp. Benchmark cả hai với khối lượng thật.

### Bài 5 — Giải thích kết quả `exists` không như ý

Một field `tag` kiểu keyword có `ignore_above: 8`. Document là:

~~~json
{
  "tag": "long-value-of-tag"
}
~~~

`_source` có `tag` nhưng `exists(tag)` không khớp. Đây có phải lỗi dữ liệu đã mất không?

**Đáp án:** Không nhất thiết. Giá trị có thể vẫn đầy đủ trong `_source` nhưng bị bỏ qua khi lập chỉ mục do vượt ngưỡng. Cần kiểm tra mapping, `_source` và truy vấn trước khi kết luận dữ liệu bị xóa.

## 13. Những điểm cần nhớ

- `index` quyết định cấu trúc tìm kiếm; `index: false` không tự xóa dữ liệu nguồn, và một số field vẫn có khả năng query qua doc values với đánh đổi hiệu năng.
- `doc_values` chủ yếu phục vụ truy cập theo cột để sort, aggregation và script; `text` không có doc values như `keyword`.
- `store: true` cho phép fetch field riêng bằng `stored_fields`; không phải điều kiện để giá trị có mặt trong `_source`.
- `null_value` chuyển `null` tường minh thành sentinel **ở lớp index**, không sửa `_source` và không tự xử lý missing field hay mảng rỗng.
- `ignore_above` bỏ qua giá trị chuỗi quá dài khi index, **không cắt chuỗi gốc**. Với multi-field, subfield keyword có thể thiếu giá trị dù text field vẫn tìm được.
- Các tham số này tạo thành **hợp đồng truy vấn và lưu trữ** của field; thay đổi chúng cần đánh giá lại dữ liệu đã index, reindex và regression tests.

Muốn hiểu một document “có dữ liệu nhưng không tìm được”, hãy kiểm tra **field type → mapping parameters → analyzer → dữ liệu trong `_source` → Query DSL**, thay vì chỉ nhìn JSON ban đầu.

## Tài liệu tham khảo chính thức

- [Elasticsearch — `index` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-index)
- [Elasticsearch — `doc_values`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Elasticsearch — `store` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-store)
- [Elasticsearch — `null_value` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value)
- [Elasticsearch — `ignore_above` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/ignore-above)
- [Elasticsearch — Retrieve selected fields from a search](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields)
