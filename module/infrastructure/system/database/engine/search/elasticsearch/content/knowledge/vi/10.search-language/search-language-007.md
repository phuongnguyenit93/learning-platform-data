# Giữ nguyên mã sản phẩm, địa chỉ email và chuỗi định danh

## 1. Vì sao chuỗi định danh cần được tìm kiếm khác văn bản thông thường?

Trong chương **Ngôn ngữ tìm kiếm** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta dùng Query DSL để tìm document, từ tìm kiếm toàn văn bằng analyzer và relevance scoring đến lọc chính xác, sắp xếp và aggregation. Tuy nhiên, không phải mọi chuỗi JSON đều là văn bản cần tách thành từ.

Ba trường hợp thường gặp trong ứng dụng:

- **Mã sản phẩm (SKU):** `HP-0007/XL`, `AB_0012-BLK` hoặc `00001829`.
- **Địa chỉ email:** `Lan.Nguyen+vip@example.com`.
- **Chuỗi định danh:** `ORD:VN/2026-000042`, `customer-000001`, mã đối tác `X+P:100/2`.

Với những giá trị này, người dùng hoặc hệ thống thường yêu cầu **khớp toàn bộ giá trị**, chứ không tìm một phần từ. Nếu tách `HP-0007/XL` thành các token rời, truy vấn từ `HP` hoặc `XL` có thể trả những mã không liên quan. Nếu biến `00001829` thành số, các số 0 ở đầu bị mất. Nếu tự ý chuyển hoặc bỏ phần `+vip` của email, ta có thể biến một định danh thành định danh khác.

Vì thế, thiết kế đúng gồm **hai hợp đồng đi cùng nhau**:

1. **Hợp đồng lưu dữ liệu:** trường phải được mapping phù hợp, thường là `keyword`, và input phải được bảo toàn theo quy tắc nghiệp vụ.
2. **Hợp đồng truy vấn:** sử dụng Query DSL phù hợp, thường là `term`, `terms`, `ids` và `bool.filter`; không dùng tùy tiện ngôn ngữ truy vấn dạng text có cú pháp đặc biệt.

Bài này giúp phân biệt **giữ nguyên**, **so khớp chính xác**, và **tạo biểu diễn chuẩn hóa phục vụ tìm kiếm**. Ba việc ấy liên quan nhưng không đồng nghĩa.

### Mục tiêu học tập

Sau bài học, bạn sẽ có thể:

1. Chọn `keyword` cho SKU, email và ID thay vì dựa vào dynamic mapping hoặc `text`.
2. Giữ dấu gạch nối, dấu cộng, dấu hai chấm, dấu gạch chéo và số 0 đầu trong chuỗi định danh.
3. Dùng `term`, `terms`, `ids`, `bool.filter` để tìm đúng giá trị, không vô tình mở rộng tập kết quả.
4. Phân biệt `_id` của Elasticsearch với ID nghiệp vụ nằm trong `_source`.
5. Quyết định khi nào cần **normalizer** hoặc **multi-field** và khi nào phải giữ nguyên tuyệt đối.
6. Giải thích riêng các quy tắc email, đặc biệt phần trước và sau `@`.
7. Nhận biết ảnh hưởng của `ignore_above`, kiểu field, encoding, ingestion và migration đến kết quả tìm kiếm.
8. Kiểm chứng cách hoạt động bằng các REST API, đồng thời tránh lỗi hiệu năng và lộ dữ liệu cá nhân.

## 2. Kiểu chuỗi có thể biểu diễn hai ý nghĩa khác nhau

Xét hai giá trị:

```text
Tên sản phẩm: "Tai nghe Bluetooth chống ồn"
SKU:          "HP-0007/XL"
```

Tên sản phẩm cần tìm theo từ ngữ. Người dùng nhập “tai nghe” vẫn có thể muốn nhận document chứa tên đầy đủ. SKU lại thường là **một khóa nguyên khối**: không thể kết luận `HP-0007/XL` tương đương `HP-0007` hoặc `HP-XL`.

Elasticsearch phân biệt hai cách lập chỉ mục chính:

| Kiểu field | Cách hiểu giá trị | Trường hợp phù hợp | Query thường dùng |
| --- | --- | --- | --- |
| `text` | Văn bản được analyzer phân tích thành token | Tên sản phẩm, mô tả, bình luận | `match`, `multi_match`, `match_phrase` |
| `keyword` | Toàn bộ chuỗi là một giá trị để tra cứu | SKU, email, mã khách hàng, trạng thái | `term`, `terms`, `prefix` khi cần, `sort`/aggregation |
| `wildcard` | Kiểu field chuyên cho truy vấn pattern trên chuỗi trong trường hợp phù hợp | Dữ liệu máy sinh, tham chiếu dài cần tìm pattern | `wildcard`, `regexp` theo khả năng/phiên bản |
| `long`/`integer` | Đại lượng số học | Giá tiền, số lượng, counter | `range`, tính toán |
| `date` | Giá trị thời gian | Thời điểm đơn hàng, sự kiện | `range`, `date_histogram` |

**Nguyên tắc lựa chọn:** nếu một chuỗi là mã định danh, có dấu phân tách hoặc số 0 ở đầu và không mang ý nghĩa số học, hãy coi đó là **chuỗi**, ngay cả khi trông giống số hoặc ngày.

### 2.1. Analyzer có thể làm mất ý nghĩa nguyên khối

Với một trường `text` được cấu hình analyzer có tokenizer, chuỗi như:

```text
"HP-0007/XL"
"Lan.Nguyen+vip@example.com"
"ORD:VN/2026-000042"
```

có thể bị phân tách hoặc xử lý dấu câu theo quy tắc analyzer. Token cụ thể tùy analyzer và phiên bản, không nên đoán từ hình dạng chuỗi. Hãy dùng Analyze API để quan sát.

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "HP-0007/XL"
}
```

Đối chiếu với analyzer `keyword`:

```http
POST /_analyze
{
  "analyzer": "keyword",
  "text": "HP-0007/XL"
}
```

Analyzer `keyword` không tách chuỗi thành nhiều token; còn analyzer `standard` áp dụng quy tắc xử lý văn bản. Tuy nhiên, **một field `text` dùng keyword tokenizer không tự biến thành field `keyword` đúng nghĩa**: cấu trúc index, doc values, sort/aggregation và cấu hình khác vẫn phụ thuộc mapping. Khi cần định danh exact, hãy khai báo `type: "keyword"` trực tiếp.

### 2.2. Tại sao không nên dùng `match` theo thói quen?

`match` là full-text query và có hành vi phụ thuộc analyzer của field. Với `keyword`, một `match` đơn giản có thể cho kết quả giống khớp toàn giá trị, nhưng mục đích không rõ ràng bằng `term`. Với `text`, `match` có thể khớp một hoặc nhiều token, không phải so sánh chính xác toàn chuỗi như ID.

Nếu bài toán yêu cầu đúng SKU hoặc email, hãy viết **term-level query**. Đừng xem việc một truy vấn `match` “vẫn chạy” trên tập test nhỏ là chứng minh rằng mapping và semantics đã đúng.

## 3. Bảo toàn giá trị từ lúc nhận dữ liệu

Mapping đúng là cần thiết, nhưng không đủ nếu ứng dụng đã biến dạng dữ liệu trước khi gửi sang Elasticsearch.

### 3.1. Số 0 ở đầu là một phần của mã

```json
{
  "customer_id": "0000001234",
  "sku": "00001829",
  "postal_code": "00123"
}
```

Khác với:

```json
{
  "customer_id": 1234,
  "sku": 1829,
  "postal_code": 123
}
```

Với JSON number, các số 0 đầu không còn tồn tại trong giá trị để Elasticsearch có thể phục hồi. Nếu hệ thống nguồn đã chuyển `"0000001234"` thành `1234` trước khi gửi, mapping `keyword` cũng không thể đoán lại độ dài gốc của ID.

Khi xử lý ID trong Java, JavaScript hay các hệ thống khác:

- Giữ ID nghiệp vụ dưới dạng **`String`**, không phải kiểu số.
- Không gọi `parseInt` hoặc ép kiểu số đối với mã chỉ dùng để nhận diện.
- Tránh làm tròn số ID dài khi đi qua môi trường có giới hạn độ chính xác số nguyên như JavaScript number.
- Xác định quy ước độ dài, dấu phân tách và chữ hoa/thường ở **nguồn dữ liệu**.

### 3.2. Những ký tự đặc biệt có thể là dữ liệu hợp lệ

Ví dụ:

```text
SKU:           HP-0007/XL
Order ref:     ORD:VN/2026-000042
External ref:  X+P:100/2
Email:         Lan.Nguyen+vip@example.com
```

Trong JSON string, `-`, `/`, `:`, `+` và `@` không nhất thiết cần escape đặc biệt. Nhưng nếu đặt chúng vào **URL**, **Lucene query string** hoặc một cú pháp tìm kiếm khác, chúng có thể mang ý nghĩa cú pháp.

Vì vậy, phải phân biệt:

- **Dữ liệu JSON:** chuỗi nguyên vẹn cần được serialize đúng.
- **Đường dẫn URL:** ký tự đặc biệt trong path/query parameter cần được encode theo quy tắc URL và HTTP client.
- **Query DSL JSON:** giá trị field được truyền như dữ liệu trong cấu trúc query xác định.
- **`query_string`:** biểu thức do parser phân tích, có thể có toán tử và quy tắc escape riêng.

Không được áp dụng một quy tắc “escape” duy nhất cho cả bốn lớp.

### 3.3. Khoảng trắng và Unicode cũng là dữ liệu

Các chuỗi `"AB-001"`, `"AB-001 "` và `"ab-001"` có thể được xem là **ba định danh khác nhau** nếu hợp đồng nghiệp vụ yêu cầu khớp đúng từng ký tự.

Tương tự, Unicode có thể dùng nhiều cách biểu diễn code point cho một chuỗi hiển thị giống nhau (ví dụ dạng ký tự có dấu dựng sẵn so với dạng kết hợp dấu). Một field `keyword` không có normalizer không tự bảo đảm rằng hai chuỗi hiển thị giống nhau sẽ so khớp như nhau.

Nếu doanh nghiệp muốn chuẩn hóa khoảng trắng, Unicode, case hoặc quy tắc mã, hãy làm **có chủ đích** ở đầu vào hoặc một field tìm kiếm phụ, và lưu chính sách đó trong hợp đồng dữ liệu. Tránh tự ý `trim` hoặc `lowercase` mọi định danh.

## 4. Mapping tường minh cho SKU, email và ID

Hãy tạo index lab `identity-search-lab` với một mapping rõ ràng. Ta giữ các định danh gốc bằng `keyword` không normalizer, đồng thời thêm một multi-field chỉ để tìm SKU không phân biệt chữ hoa/thường khi cần.

```http
PUT /identity-search-lab
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lower_identifier": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword",
        "ignore_above": 256,
        "fields": {
          "ci": {
            "type": "keyword",
            "normalizer": "lower_identifier",
            "ignore_above": 256
          }
        }
      },
      "email": {
        "type": "keyword",
        "ignore_above": 512
      },
      "email_domain": {
        "type": "keyword",
        "normalizer": "lower_identifier"
      },
      "customer_id": {
        "type": "keyword"
      },
      "external_ref": {
        "type": "keyword",
        "ignore_above": 512
      },
      "title": {
        "type": "text",
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

### 4.1. Vì sao mapping như vậy?

| Field | Loại và cấu hình | Lý do |
| --- | --- | --- |
| `sku` | `keyword`, không normalizer | Giữ chính xác case, dấu gạch, dấu chéo và số 0 |
| `sku.ci` | Multi-field `keyword` với lowercase normalizer | Tìm SKU không phân biệt case **khi chính sách cho phép** |
| `email` | `keyword`, không normalizer | Giữ nguyên địa chỉ gồm dấu chấm, dấu cộng, case và tên miền |
| `email_domain` | `keyword`, lowercase normalizer | Lọc/gom theo domain; giá trị do ứng dụng phân tích và gửi |
| `customer_id` | `keyword` | Bảo toàn chuỗi số 0 đầu, không tính toán số học |
| `external_ref` | `keyword` | Khớp mã đối tác chứa ký tự đặc biệt |
| `title` | `text` | Tìm theo từ trong tên sản phẩm |
| `title.exact` | `keyword` | Exact match hoặc sort theo toàn tên khi cần |
| `created_at` | `date` | Lọc thời gian, độc lập với identifier |

**Không tạo một kiểu `email` chuyên dụng bằng cách viết `"type": "email"`**: Elasticsearch không có field type chuẩn tên `email` cho việc lập chỉ mục email như identifier. `keyword` là lựa chọn phù hợp cho so khớp toàn địa chỉ; cú pháp email hợp lệ cần được xác minh tại tầng ứng dụng hoặc pipeline.

`dynamic: "strict"` giúp phát hiện trường không có trong mapping, nhưng **không bắt buộc mọi trường đã khai báo phải xuất hiện**, cũng không tự xác minh SKU/email hợp lệ. Validation nghiệp vụ là bước riêng.

### 4.2. Multi-field không thay đổi `_source`

Field `sku.ci` được lập chỉ mục từ giá trị `sku`; ứng dụng **không gửi** `sku.ci` như một key JSON riêng. Khi đọc `_source`, bạn vẫn thấy `sku` gốc.

```text
_source.sku = "HP-0007/XL"
       |
       +--> sku     = "HP-0007/XL"   (giữ nguyên)
       |
       +--> sku.ci  = "hp-0007/xl"   (lowercase, không sửa _source)
```

Nhờ vậy ứng dụng có thể hỗ trợ hai mục đích mà không làm biến đổi khóa nghiệp vụ gốc.

### 4.3. Một lưu ý về `ignore_above`

`ignore_above` là giới hạn độ dài giá trị chuỗi được lập chỉ mục cho field tương ứng. Nếu giá trị dài vượt ngưỡng, Elasticsearch có thể **vẫn giữ nó trong `_source` nhưng không index giá trị cho field đó**. Hệ quả: document có tồn tại nhưng một `term` query hoặc aggregation trên field có thể không tìm thấy giá trị quá dài.

Không xem `ignore_above` là validation hợp đồng độ dài. Với email/ID, cần có giới hạn do ứng dụng quyết định, phù hợp dữ liệu thật; dùng `ignore_above` đủ lớn nhưng vẫn tính tới giới hạn term của Lucene và dung lượng lưu trữ. Các giá trị ví dụ `256` và `512` không phải quy chuẩn bắt buộc cho mọi dự án.

Nếu dùng dynamic mapping, các chuỗi có thể tự sinh thêm `.keyword` với `ignore_above` mặc định nào đó; vì vậy **mapping tường minh và kiểm tra lại `_mapping`** đáng tin cậy hơn khi phải bảo toàn identifier.

## 5. Nạp dữ liệu mẫu để kiểm tra khớp chính xác

Tạo ba document với những khác biệt có chủ đích. Các email sử dụng domain ví dụ, không phải địa chỉ của người thật.

```http
PUT /identity-search-lab/_doc/p-1?refresh=wait_for
{
  "sku": "HP-0007/XL",
  "email": "Lan.Nguyen+vip@example.com",
  "email_domain": "example.com",
  "customer_id": "0000001234",
  "external_ref": "PO:VN/2026-0001",
  "title": "Tai nghe Bluetooth chống ồn",
  "created_at": "2026-11-01"
}
```

```http
PUT /identity-search-lab/_doc/p-2?refresh=wait_for
{
  "sku": "hp-0007/xl",
  "email": "lan.nguyen+vip@example.com",
  "email_domain": "example.com",
  "customer_id": "0000001234",
  "external_ref": "PO:VN/2026-0002",
  "title": "Tai nghe Bluetooth màu đen",
  "created_at": "2026-11-02"
}
```

```http
PUT /identity-search-lab/_doc/p-3?refresh=wait_for
{
  "sku": "HP-0008/XL",
  "email": "alerts@SHOP.EXAMPLE",
  "email_domain": "shop.example",
  "customer_id": "0000005678",
  "external_ref": "X+P:100/2",
  "title": "Tai nghe có micro",
  "created_at": "2026-11-03"
}
```

**Vì sao hai SKU đầu khác nhau?** `HP-0007/XL` và `hp-0007/xl` chỉ khác case. Trong field gốc `sku` chúng được giữ tách biệt; trong multi-field `sku.ci`, cả hai cho cùng dạng lowercase. Nếu doanh nghiệp **không** cho phép hai mã chỉ khác case cùng tồn tại, phải có kiểm tra unique/canonicalization ở nguồn dữ liệu; Elasticsearch mapping không tự áp đặt ràng buộc uniqueness theo field `sku.ci`.

Với dữ liệu mẫu này, có thể kiểm tra số document:

```http
GET /identity-search-lab/_count
```

Nếu index mới chỉ chứa ba document và các request thành công, kết quả dự kiến là `3`.

### 5.1. Đọc lại dữ liệu nguồn

```http
GET /identity-search-lab/_doc/p-1
GET /identity-search-lab/_doc/p-2
GET /identity-search-lab/_doc/p-3
```

Kiểm tra `_source.sku`, `_source.email` và `_source.customer_id`. Chúng vẫn mang nguyên chuỗi như khi ghi. Nếu một ID bị mất số 0 ngay trong `_source`, lỗi thường bắt nguồn từ payload hoặc bước xử lý trước khi Elasticsearch nhận request.

`refresh=wait_for` phục vụ lab cần tìm ngay sau ghi. Trong pipeline Bulk lớn, nên thiết kế chiến lược refresh phù hợp, tránh ép refresh quá thường xuyên.

## 6. `term` query: phép so khớp đúng giá trị của một field

Để tìm một SKU chính xác, dùng `term` trên `sku`:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku": {
        "value": "HP-0007/XL"
      }
    }
  }
}
```

Kỳ vọng chỉ có **`p-1`**, bởi field `sku` không normalizer và `p-2` có chữ thường.

Tìm bằng chữ thường:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku": "hp-0007/xl"
    }
  }
}
```

Kỳ vọng chỉ có **`p-2`**.

### 6.1. So khớp không phân biệt case bằng multi-field

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku.ci": "HP-0007/XL"
    }
  }
}
```

Nếu normalizer `lower_identifier` hoạt động đúng, truy vấn sẽ khớp **`p-1` và `p-2`**. Đây là **lựa chọn có chủ đích**, không phải phép so sánh exact theo hợp đồng SKU gốc.

Cần quyết định rõ:

- API **xác thực SKU/tra cứu định danh** nên dùng `sku` nguyên bản nếu case có ý nghĩa.
- API **tìm kiếm hỗ trợ người dùng** có thể dùng `sku.ci` nếu nghiệp vụ cho phép gộp case.
- Không dùng kết quả của `sku.ci` như bằng chứng hai SKU có cùng danh tính.

### 6.2. Email chính xác: dấu cộng là một phần giá trị

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "email": "Lan.Nguyen+vip@example.com"
    }
  }
}
```

Kỳ vọng `p-1`. Query dưới đây khác case ở phần trước `@` nên **không** khớp `p-1` trên field không có normalizer:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "email": "lan.nguyen+vip@example.com"
    }
  }
}
```

Kỳ vọng `p-2`. Dấu cộng trong giá trị JSON này **không cần escape như toán tử Query DSL** vì chúng ta không dùng parser `query_string`.

### 6.3. Mã chứa dấu `:` và `/`

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "external_ref": "PO:VN/2026-0001"
    }
  }
}
```

Kỳ vọng `p-1`. Trường `external_ref` là `keyword`, vì vậy toàn bộ `PO:VN/2026-0001` là một term. Dấu hai chấm và dấu gạch chéo trong chuỗi JSON không khiến query tự tách thành các điều kiện.

Nếu ứng dụng dùng một UI cho phép người dùng nhập “query syntax” tự do, phải quyết định riêng cách parser xử lý các ký tự đó; **không mặc nhiên áp luật parser của `query_string` lên `term` query**.

## 7. `terms`, `ids` và `bool.filter`: công cụ cho tìm kiếm theo danh sách

### 7.1. `terms`: một field khớp bất kỳ giá trị nào trong danh sách

```http
GET /identity-search-lab/_search
{
  "query": {
    "terms": {
      "sku": [
        "HP-0007/XL",
        "HP-0008/XL"
      ]
    }
  }
}
```

Kết quả dự kiến gồm `p-1` và `p-3`. `p-2` không khớp vì danh sách dùng giá trị case-sensitive của field gốc.

`terms` không tạo ra phép tìm “các từ có trong SKU”; nó kiểm tra giá trị term của field thuộc **một tập cụ thể**. Với tập ID đầu vào rất lớn, nên xem giới hạn số terms và chi phí request trên phiên bản Elasticsearch đang dùng; không đẩy hàng triệu ID vào một request vô hạn.

### 7.2. `ids`: tìm theo `_id` của Elasticsearch

Các document lab có `_id` lần lượt là `p-1`, `p-2` và `p-3`. Nếu đã biết `_id`:

```http
GET /identity-search-lab/_search
{
  "query": {
    "ids": {
      "values": ["p-1", "p-3"]
    }
  }
}
```

Kết quả dự kiến gồm `p-1` và `p-3`.

**Đừng nhầm `_id` với `customer_id` hoặc `sku`:**

- `_id` là định danh document trong index Elasticsearch, dùng cho Index/Get/Update/Delete.
- `sku` là mã sản phẩm do nghiệp vụ cung cấp.
- `customer_id` là mã khách hàng được lưu trong `_source` và mapping riêng.

Hai document hoàn toàn có thể có cùng `customer_id` nhưng khác `_id`. Elasticsearch không tự đặt `_id = sku` trừ khi ứng dụng thực hiện quy ước này.

### 7.3. `bool.filter`: kết hợp những điều kiện bắt buộc

Ví dụ: tìm sản phẩm thuộc khách hàng `0000001234` và có SKU chính xác `HP-0007/XL`:

```http
GET /identity-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "customer_id": "0000001234"
          }
        },
        {
          "term": {
            "sku": "HP-0007/XL"
          }
        }
      ]
    }
  }
}
```

Kết quả dự kiến chỉ `p-1`. Hai filter đều phải thỏa, và chúng không được dùng như điều kiện chấm điểm BM25.

Nếu hệ thống còn cần tìm tên sản phẩm theo từ khóa, kết hợp `must` trên trường `text` và `filter` trên các field keyword:

```http
GET /identity-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "customer_id": "0000001234"
          }
        }
      ]
    }
  }
}
```

Đây là cách **giữ hai loại semantics riêng biệt**: full-text search có điểm relevance trên `title` và exact filtering trên ID. Với dữ liệu nhạy cảm, filter theo khách hàng trong query **không thay thế phân quyền truy cập**; phía server phải xác định identity và quyền hợp lệ.

## 8. Email: đừng chuẩn hóa toàn địa chỉ theo quy tắc của một nhà cung cấp

Địa chỉ email thường có dạng:

```text
local-part@domain
Lan.Nguyen+vip@example.com
^^^^^^^^^^^^^^ ^^^^^^^^^^^
local-part     domain
```

Hai phần có các quy tắc và hệ quả khác nhau.

### 8.1. Domain thường không phân biệt chữ hoa/chữ thường

Phần domain của email được xử lý theo quy tắc tên miền, nhìn chung không phân biệt case. Vì thế `EXAMPLE.COM` và `example.com` có thể được chuẩn hóa về cùng biểu diễn khi dùng làm **khóa phân nhóm domain**.

Trong lab, ứng dụng gửi một field `email_domain` riêng, đã phân tích/chuẩn hóa ở bước ingest:

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "email_domain": "EXAMPLE.COM"
    }
  }
}
```

Với normalizer `lower_identifier`, câu query dự kiến khớp `p-1` và `p-2`. Normalizer không tự tách địa chỉ `email` ra domain; field `email_domain` phải được cung cấp bởi ứng dụng hoặc pipeline.

Với domain quốc tế hóa, còn có quy ước IDNA/Punycode và validation riêng. Một normalizer `lowercase` không giải quyết toàn bộ chuẩn hóa email domain quốc tế.

### 8.2. Local-part không có một quy tắc canonical chung an toàn

Phần trước `@` có nhiều trường hợp dễ gây nhầm:

- Theo chuẩn email, việc phân biệt hoa/thường ở local-part có thể có ý nghĩa; trong thực tế nhiều hệ thống nhận thư chọn xử lý không phân biệt case.
- Dấu cộng `+vip` có thể là một alias/tag đối với một số nhà cung cấp nhưng **không phải** quy tắc áp dụng cho mọi email server.
- Dấu chấm trong local-part có thể được một số dịch vụ xử lý đặc biệt, nhưng **không thể** tự xóa dấu chấm của tất cả địa chỉ email.
- Hai địa chỉ chỉ khác local-part không mặc nhiên là một người hoặc cùng hộp thư.

Do đó, nếu mục tiêu là **giữ nguyên email do người dùng cung cấp**, hãy lưu field `email` như chuỗi gốc và dùng `term` để tra cứu đúng. Nếu có yêu cầu đăng nhập không phân biệt case, deduplicate hoặc xác minh email, phải xác định chính sách nghiệp vụ riêng, kiểm chứng danh tính bằng quy trình phù hợp và không coi normalizer là cơ chế xác thực danh tính.

### 8.3. Đừng trộn email hiển thị, email tìm kiếm và email xác minh

Một mô hình mở rộng có thể tách:

```json
{
  "email_original": "Lan.Nguyen+vip@example.com",
  "email_domain": "example.com",
  "email_verified": true
}
```

Nếu ứng dụng thật cần một khóa canonical cho tài khoản, hãy xác định bằng một **quy trình được quản lý** thay vì luôn lowercase/xóa dấu cộng/dấu chấm. Đặc biệt, đừng coi một chuỗi email khớp là bằng chứng người dùng đã sở hữu địa chỉ đó.

### 8.4. Bảo vệ email như dữ liệu cá nhân

Truy vấn email có thể xuất hiện trong log, telemetry và công cụ debug. Cần:

- Sử dụng HTTPS, xác thực và phân quyền đọc index phù hợp.
- Hạn chế lưu địa chỉ email thô trong application logs, slow logs hoặc báo cáo lỗi.
- Chỉ trả `_source` field thực sự cần cho UI; áp dụng data minimization và retention.
- Không dùng giá trị email làm credential hay token bí mật.
- Không đưa email cá nhân thật vào ví dụ, screenshot công khai hoặc bài lab chia sẻ.

Bỏ trường email khỏi response bằng `_source` filtering chỉ giới hạn **nội dung trả về của request đó**, không thay thế cơ chế bảo mật/field-level permissions và không xóa dữ liệu đã lưu.

## 9. Vì sao tránh dùng `query_string` cho identifier đầu vào tự do?

Elasticsearch có hai cách tiếp cận cần phân biệt:

1. **Query DSL có cấu trúc:** ví dụ `term` với giá trị truyền trong JSON.
2. **Ngôn ngữ truy vấn do parser xử lý:** ví dụ `query_string` dùng cú pháp để mô tả field, toán tử, cụm từ, wildcard, dấu ngoặc...

`query_string` rất hữu ích với giao diện tìm kiếm nâng cao, nhưng có ký tự mang vai trò cú pháp. Một SKU có `:`, `/`, `+`, `-` hoặc dấu ngoặc có thể phải được escape theo đúng luật parser.

Ví dụ không nên tạo query từ input người dùng bằng cách ghép chuỗi:

```text
query = "sku:" + userInput
```

Nếu `userInput = "HP-0007/XL"`, parser có thể hiểu dấu câu theo cách khác kỳ vọng; nếu input chứa toán tử, người dùng có thể vô tình hoặc cố ý thay đổi ngữ nghĩa truy vấn.

Cách rõ ràng hơn:

```json
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Ứng dụng dùng JSON serializer hoặc client builder để truyền giá trị dưới dạng string. Điều này giúp tách **dữ liệu** khỏi **cú pháp query** và tránh các lỗi nối chuỗi tự chế. Tuy nhiên, vẫn phải giới hạn độ dài đầu vào, xác minh field được phép truy vấn và áp dụng quyền truy cập.

### 9.1. Có khi nào nên dùng `query_string`?

Có, khi sản phẩm **chủ đích** cung cấp giao diện search nâng cao cho người dùng am hiểu cú pháp, ví dụ truy vấn nhiều field kèm toán tử. Khi đó cần kiểm soát:

- Danh sách field được phép tìm kiếm.
- Độ dài và độ phức tạp biểu thức.
- Escape/validation theo luật query parser.
- Tính năng pattern có thể tốn tài nguyên.
- Cách báo lỗi rõ ràng khi cú pháp không hợp lệ.

Không nên dùng `query_string` chỉ vì muốn tìm **một SKU hoặc một email nguyên vẹn**.

## 10. Khi cần tìm một phần mã: tách yêu cầu khỏi exact match

Người dùng đôi khi chỉ nhớ tiền tố `HP-` hoặc phần `0007` của SKU. Đây là nhu cầu khác với tìm khóa nguyên vẹn.

### 10.1. Tìm theo tiền tố

```http
GET /identity-search-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-"
      }
    }
  }
}
```

Với field `sku` case-sensitive, tiền tố `HP-` có thể khớp `p-1` và `p-3`, không khớp `p-2`. Nếu muốn không phân biệt case, thiết kế query trên field `sku.ci` (hoặc tùy chọn `case_insensitive` khi query/phiên bản hỗ trợ) phải được kiểm thử.

Prefix query là **so khớp đầu chuỗi**, không tự động tìm một đoạn ở giữa.

### 10.2. `wildcard` và `regexp`: linh hoạt nhưng có chi phí

```http
GET /identity-search-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "*0007*"
      }
    }
  }
}
```

Một wildcard có dấu `*` ở đầu có thể khiến Elasticsearch phải duyệt nhiều term, gây CPU/latency cao và có thể bị các chính sách hạn chế expensive queries từ chối. Không nên dùng mặc định cho mọi request khi dữ liệu lớn.

Đối với lượng mã định danh lớn cần **tìm substring/pattern liên tục**, có thể nghiên cứu thêm kiểu field `wildcard`, chiến lược n-gram hoặc mô hình index phụ phù hợp phiên bản và workload. Những phương án này có chi phí lập chỉ mục, lưu trữ và xác minh kết quả riêng.

### 10.3. Fuzzy search không phải phép xác nhận định danh

Nếu người dùng gõ sai một ký tự của SKU, fuzzy query có thể đưa ra **gợi ý** phù hợp. Nhưng việc gợi ý không chứng minh đó chính là mã người dùng yêu cầu.

Phân biệt rõ:

- **Exact lookup:** hệ thống xác nhận mã tồn tại đúng ký tự.
- **Autocomplete/prefix:** hỗ trợ tìm mã khi mới nhập một phần.
- **Fuzzy suggestion:** gợi ý mã gần giống nhưng có thể là một sản phẩm khác.
- **Authorization:** quyết định người dùng có được xem sản phẩm/đơn hàng tương ứng hay không, độc lập với cách tìm được mã.

Đặc biệt với mã đơn hàng, tài khoản hoặc API keys, không tự động sửa lỗi chính tả rồi hành động thay người dùng.

## 11. Sort và aggregation trên identifier

Vì `keyword` thường có doc values, nó phù hợp cho phân nhóm và sắp xếp từ điển khi cần.

Đếm document theo domain email:

```http
GET /identity-search-lab/_search
{
  "size": 0,
  "aggs": {
    "by_domain": {
      "terms": {
        "field": "email_domain",
        "size": 20
      }
    }
  }
}
```

Với dữ liệu mẫu, dự kiến `example.com` có 2 document và `shop.example` có 1 document.

Sort theo SKU:

```http
GET /identity-search-lab/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "sku": {
        "order": "asc"
      }
    }
  ]
}
```

**Lưu ý:** sort trên `keyword` không phải sắp xếp “theo phần số của SKU”. Với các mã `A-2`, `A-10`, thứ tự từ điển có thể không như thứ tự số. Nếu nghiệp vụ cần sắp theo một số thứ tự, hãy có **field sort key riêng** được xây từ dữ liệu nghiệp vụ, giữ lại SKU nguyên bản làm định danh.

### 11.1. Aggregation không thay thế unique constraint

Nếu một SKU xuất hiện trong hai document, `terms` aggregation có thể cho bucket `doc_count = 2`. Elasticsearch không tự báo lỗi chỉ vì field `sku` trùng, trừ khi ứng dụng có quy ước ID/validation phù hợp.

Để ngăn trùng SKU ở tầng dữ liệu, cần một hợp đồng định danh và chiến lược ghi nhất quán, có thể bao gồm sử dụng `_id` theo khóa nghiệp vụ khi phù hợp cùng với xử lý xung đột ở ứng dụng. Không nên coi `keyword` là một unique index kiểu RDBMS.

### 11.2. Cardinality cao và tài nguyên

Các field email và external reference thường có cardinality cao, đôi khi gần bằng số document. Aggregation `terms` trên hàng triệu email có thể tốn tài nguyên, sinh bucket không cần thiết và làm lộ dữ liệu nhạy cảm nếu không được kiểm soát.

Hãy chỉ aggregate vào loại ID thực sự có giá trị nghiệp vụ; với domain có cardinality thấp hơn, `email_domain` thường là mục tiêu hợp lý hơn toàn email. Khi thống kê danh tính khách hàng, phải xem xét yêu cầu bảo mật và làm tròn/ẩn thông tin theo chính sách dữ liệu.

## 12. Những cạm bẫy của dynamic mapping và automatic detection

Nếu không khai báo mapping rõ ràng, Elasticsearch có thể tự suy luận từ document đầu tiên:

- Chuỗi thường được mapping thành `text` với một subfield `keyword`.
- Chuỗi có hình dạng ngày có thể bị phát hiện thành `date` nếu `date_detection` và định dạng cho phép.
- Chuỗi số có thể chịu tác động của `numeric_detection` nếu tính năng được bật.
- Trường số JSON sẽ được xử lý như kiểu số, không phải identifier.
- Một mapping tạo ra từ dữ liệu đầu tiên có thể không đúng nhu cầu query tương lai.

Ví dụ chuỗi:

```json
{
  "external_ref": "2026-11-29",
  "customer_id": "0000001234",
  "sku": "HP-0007/XL"
}
```

`external_ref` chỉ tình cờ có dạng ngày, nhưng nó có thể là **mã phiên bản hoặc mã đối tác** cần giữ nguyên. Nếu dynamic date detection suy luận field này thành `date`, Elasticsearch sẽ thay đổi ngữ nghĩa truy vấn của field, dù dữ liệu ban đầu là một JSON string.

Để bảo toàn hợp đồng định danh:

1. Tạo index hoặc index template với explicit mapping cho các field quan trọng **trước khi ingest**.
2. Khai báo `keyword` cho SKU, email, ID và external reference.
3. Dùng JSON string tại nguồn, không phải number.
4. Kiểm tra `GET /<index>/_mapping` sau khi tạo index.
5. Nếu dữ liệu có vùng metadata động, đặt chính sách `dynamic` cho object phù hợp, tránh mapping explosion.

### 12.1. Không nhầm `"2026-11-29"` với dữ liệu thời gian

Trong một document có thể đồng thời tồn tại:

```json
{
  "reference_code": "2026-11-29",
  "created_at": "2026-11-29"
}
```

Cả hai có cùng văn bản JSON đầu vào, nhưng:

- `reference_code` cần `keyword` để giữ đúng mã.
- `created_at` cần `date` để thực hiện range query và xử lý thời gian.

**Kiểu trường được quyết định bởi ý nghĩa nghiệp vụ, không chỉ hình dạng chuỗi.**

## 13. Kiểm tra hệ thống bằng API trước khi kết luận query sai

Nếu một `term` query không tìm được mã mà bạn “nhìn thấy trong document”, hãy kiểm tra các tầng theo thứ tự.

### Bước 1 — Xác nhận document và `_source`

```http
GET /identity-search-lab/_doc/p-1
```

Đối chiếu chính xác `sku`, `email` và `customer_id`. Kiểm tra case, số 0, dấu, khoảng trắng và loại JSON đã gửi.

### Bước 2 — Xem mapping và index settings

```http
GET /identity-search-lab/_mapping
GET /identity-search-lab/_settings
```

Kiểm tra kiểu field, multi-fields, normalizer và `ignore_above`. Nếu thấy `sku` là `text` chứ không phải `keyword` như kỳ vọng, cần xem nguyên nhân ở bước tạo index.

### Bước 3 — Dùng Analyze API nếu có nghi ngờ về analyzer/normalizer

```http
POST /identity-search-lab/_analyze
{
  "field": "sku",
  "text": "HP-0007/XL"
}
```

Với mapping `keyword` không normalizer, kỳ vọng một token mang nguyên chuỗi. Đối chiếu:

```http
POST /identity-search-lab/_analyze
{
  "field": "sku.ci",
  "text": "HP-0007/XL"
}
```

Kỳ vọng một token lowercased `hp-0007/xl`. Nếu kết quả không đúng, cần kiểm tra mapping/settings đang chạy và đầu vào thực tế.

### Bước 4 — Dùng query tối giản

```http
GET /identity-search-lab/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Đừng thêm ngay nhiều điều kiện `bool`, `must_not`, range hoặc filter tenant khi chưa biết field cơ bản có khớp hay không.

### Bước 5 — Kiểm tra trường hợp field không được index

`ignore_above`, `index: false` hoặc cách xử lý field chưa khai báo với `dynamic: false` có thể khiến giá trị có trong `_source` nhưng không thể tìm như indexed term. Một field cũng có thể bị bỏ qua vì lỗi kiểu với `ignore_malformed` trong những cấu hình cho phép; cần kiểm tra `_ignored` hoặc metadata liên quan nếu có.

### Bước 6 — Xác nhận refresh và phạm vi truy vấn

Nếu vừa Index API xong, document có thể chưa xuất hiện trong `_search` đến khi refresh. `GET /index/_doc/id` và `_search` có cơ chế đọc khác nhau; không nên suy luận rằng tìm không thấy ngay lập tức là mapping sai.

Đồng thời kiểm tra xem có truy vấn đúng index/alias, có filter khác loại document hoặc tenant, và có dấu hiệu shard lỗi không.

### Bước 7 — Kiểm tra lỗi ở từng thao tác Bulk

Nếu nạp bằng `_bulk`, một request HTTP 200 vẫn có thể chứa `errors: true`, với lỗi mapping/field trong `items`. Chỉ dựa vào HTTP status có thể khiến bạn tưởng document đã được index nhưng thật ra thao tác ghi thất bại.

## 14. Chuẩn hóa dữ liệu: giữ nguyên hay tạo khóa phụ?

Có ba chiến lược thường gặp:

| Chiến lược | Dữ liệu lưu | Lợi ích | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Giữ nguyên hoàn toàn** | `sku`/`email` như nguồn gửi | Truy vết chính xác, không mất thông tin | Query của người dùng phải nhập đúng theo hợp đồng |
| **Chuẩn hóa tại nguồn** | Định danh được biến đổi ngay trước ghi | Mọi tầng dùng một canonical value | Có thể mất khả năng phục hồi giá trị gốc nếu không lưu riêng |
| **Giữ gốc + field tìm kiếm phụ** | `sku` raw và `sku.ci`, hoặc field canonical riêng | Vừa bảo toàn ID vừa hỗ trợ tìm linh hoạt | Tăng storage, mapping và phải thống nhất semantics của field phụ |

**Khuyến nghị thực hành:** với ID có ý nghĩa nhận dạng, hãy bảo toàn giá trị gốc. Nếu cần hỗ trợ tìm kiếm không phân biệt case, hãy dùng field phụ hoặc khóa tìm kiếm riêng, đồng thời ngăn việc kết luận sai rằng hai ID sau chuẩn hóa là cùng một thực thể.

### 14.1. Không tự ý normalizer toàn địa chỉ email

Một normalizer lowercase toàn địa chỉ có thể thuận tiện với một số hệ thống tài khoản nhưng không phải quy tắc an toàn để áp dụng chung. Trước khi làm, phải xác định chính sách theo nguồn email và cách xác minh người dùng.

Tách `email_domain` thành field riêng thường là nhu cầu độc lập, dễ định nghĩa hơn. Còn `email` raw vẫn được giữ cho việc liên hệ hoặc kiểm toán, trong phạm vi cho phép của chính sách bảo mật.

### 14.2. Không dùng tiền xử lý để lặng lẽ sửa khóa nghiệp vụ

Ví dụ thao tác:

```text
stripNonDigits("000-123")  -> "000123"
toLowerCase("AbC-01")      -> "abc-01"
removePlusTag("a+b@x.com") -> "a@x.com"
```

có thể hữu ích **nếu nghiệp vụ đã định nghĩa chúng là tương đương**, nhưng cũng có thể tạo xung đột khóa. Không biến những thao tác đó thành tiện ích chung áp dụng tự động cho mọi ID.

## 15. Index đã có dữ liệu: thay đổi mapping cần một quy trình riêng

Nếu `sku` hiện đang là `text` và ứng dụng cần exact lookup, không thể chỉ gửi một request thay `type` từ `text` sang `keyword` rồi kỳ vọng Lucene đổi toàn bộ dữ liệu đã lập chỉ mục.

Một cách thực hiện an toàn:

```mermaid
flowchart LR
  A["products-v1: mapping cũ"] --> B["Thiết kế mapping mới"]
  B --> C["Tạo products-v2"]
  C --> D["Reindex + transform có kiểm soát"]
  D --> E["Đối chiếu counts/IDs/term query"]
  E --> F["Chuyển alias, theo dõi, rollback"]
```

Các bước:

1. Khảo sát mapping cũ, dữ liệu thô, các trường bị mất số 0 và quy tắc ID ở nguồn.
2. Tạo index mới với `keyword`/multi-field phù hợp.
3. Chuyển dữ liệu và xử lý các trường sai định dạng ở tầng ứng dụng hoặc ingest pipeline.
4. Kiểm tra lại `_source`, chính xác từng mã, số document, term queries và uniqueness logic.
5. Đồng bộ những thay đổi phát sinh trong lúc chuyển dữ liệu; `_reindex` không tự thực hiện toàn bộ quy trình CDC/dual-write.
6. Chuyển alias đọc/ghi theo kế hoạch và giữ đường rollback trong thời gian cần thiết.

Ví dụ API `_reindex`, chỉ dùng khi nguồn/đích đã được chuẩn bị đúng:

```http
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Nếu ID đã bị mất số 0 ngay ở nguồn, `_reindex` **không thể suy ra lại chuỗi gốc một cách kỳ diệu**. Cần tìm dữ liệu chuẩn từ hệ thống nguồn hoặc quy tắc nghiệp vụ có kiểm chứng.

### 15.1. Thêm multi-field không tự sửa document cũ

Có những thay đổi mapping cho phép bổ sung multi-field mới, nhưng điều đó **không tự lập chỉ mục lại giá trị của document đã có** cho field mới. Để dữ liệu lịch sử tham gia truy vấn trên subfield mới, cần một quy trình reprocess/reindex thích hợp.

Không thực hiện các thay đổi schema trực tiếp trên production trước khi đánh giá tài nguyên, thời gian và cách đồng bộ ghi.

## 16. Triển khai với Java và Spring Data Elasticsearch

Ứng dụng Java có thể biểu diễn ID nghiệp vụ dưới dạng `String` bất kể chuỗi chỉ chứa chữ số. Ví dụ model:

```java
public record ProductSearchDocument(
    String sku,
    String email,
    String emailDomain,
    String customerId,
    String externalRef,
    String title
) {}
```

Trong Spring Data Elasticsearch, có thể mô tả các field đơn giản theo hướng:

```java
@Document(indexName = "identity-search-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Keyword)
    private String email;

    @Field(type = FieldType.Keyword)
    private String emailDomain;

    @Field(type = FieldType.Keyword)
    private String customerId;

    @Field(type = FieldType.Keyword)
    private String externalRef;

    @Field(type = FieldType.Text)
    private String title;

    // Constructor, getter/setter theo cách xây dựng ứng dụng.
}
```

**Chú ý:** đoạn annotation trên minh họa các kiểu field, **không tự tạo** toàn bộ settings normalizer hay multi-field `sku.ci` ở mục 4. Tùy phiên bản Spring Data Elasticsearch, phải cung cấp mapping/settings bổ sung qua phương thức cấu hình phù hợp và kiểm tra server mapping sau khi khởi tạo.

### 16.1. Query builder rõ ràng hơn nối chuỗi

Ở tầng service nên có hợp đồng:

```text
findByExactSku(sku: String)
    -> term query trên field "sku"

findBySkuIgnoringCase(sku: String)
    -> term query trên field "sku.ci"

findByExactEmail(email: String)
    -> term query trên field "email"

findByCustomerId(customerId: String)
    -> term query trên field "customer_id"
```

Các phương thức này minh họa ý tưởng, **không phải API SDK có sẵn**. Client cụ thể cần dùng builder/serializer đúng phiên bản để truyền chuỗi như dữ liệu và hạn chế việc nối query syntax thủ công.

### 16.2. Kiểm tra bảo toàn dữ liệu xuyên các tầng

Một quy trình test tích hợp nên kiểm tra:

- JSON serializer không biến `"0000001234"` thành số.
- HTTP client giữ nguyên `+`, `/`, `:` trong JSON string.
- Mapping của `sku` và `email` là `keyword` không normalizer.
- `term` trên `sku` phân biệt `HP-0007/XL` với `hp-0007/xl`.
- `term` trên `sku.ci` có thể gộp case khi chủ đích.
- `email_domain` được phân tích/chuẩn hóa đúng, không tự suy ra từ text field.
- `_source` trả dữ liệu gốc; field phụ không được hiểu nhầm là khóa canonical.
- Các truy vấn không mở quyền truy cập của người dùng ngoài phạm vi được cấp.
- Một thay đổi index template/mapping được kiểm thử lại với dữ liệu có Unicode và ký tự đặc biệt.

## 17. Bài tập thực hành và tình huống ra quyết định

### Bài tập A — Phân biệt dữ liệu số và định danh

Cho các giá trị:

```text
000042
2026-11-29
0123-456
18
99999999999999999999
```

Hãy quyết định giá trị nào là `keyword`, giá trị nào có thể là `integer/long` hoặc `date` **sau khi biết ngữ nghĩa nghiệp vụ**. Vì sao không đủ để quyết định chỉ dựa trên chuỗi trông giống số hoặc ngày?

### Bài tập B — Exact và case-insensitive

Với dữ liệu lab `p-1` và `p-2`, hãy viết và chạy:

1. `term` trên `sku` với `HP-0007/XL`.
2. `term` trên `sku` với `hp-0007/xl`.
3. `term` trên `sku.ci` với `HP-0007/XL`.

So sánh số hit và giải thích vì sao không thể suy ra hai SKU là cùng một thực thể chỉ từ kết quả của truy vấn thứ ba.

### Bài tập C — Email

Một ứng dụng nhận các địa chỉ:

```text
Lan.Nguyen+vip@example.com
lan.nguyen+vip@example.com
Lan.Nguyen@example.com
```

Hãy giải thích:

- `term` trên field `email` raw phân biệt những địa chỉ nào?
- Có thể tự xóa `+vip` để gộp tài khoản không? Vì sao?
- Vì sao lọc theo `email_domain=example.com` là một phép toán khác?
- Cần làm gì để xác thực người dùng thật sự sở hữu email?

### Bài tập D — Chẩn đoán search trả 0 hits

Bạn thấy `_source.customer_id = "00000123"` nhưng query `term` với `123` không trả kết quả. Liệt kê các bước kiểm tra và cho biết vì sao đây có thể là **hành vi đúng** khi ID phải được giữ nguyên.

Sau đó xét trường hợp ngược lại: source đã thành `"123"` từ lúc ingest. Mapping có sửa lại được số 0 hay không?

### Bài tập E — Tìm một phần SKU

Công cụ chăm sóc khách hàng cần tìm các mã bắt đầu bằng `HP-` và đôi khi chỉ nhớ `0007`.

Đề xuất:

1. Exact lookup cho mã đầy đủ.
2. Prefix lookup cho mã bắt đầu bằng `HP-`.
3. Giải pháp tìm substring phù hợp nếu tập mã rất lớn.
4. Cách giới hạn tài nguyên để tránh wildcard leading `*` ảnh hưởng cluster.
5. Cách ngăn việc gợi ý gần giống bị hiểu thành xác minh danh tính sản phẩm.

### Bài tập F — Migration

Index cũ có dynamic mapping tạo `sku` thành `text` và `sku.keyword` thành subfield. Hệ thống cần chuyển sang `sku` keyword chính thức và hỗ trợ tìm case-insensitive qua `sku.ci`.

Hãy lập kế hoạch tạo index mới, reindex, kiểm tra số 0 đầu, đối chiếu term queries, xử lý ghi đồng thời và chuyển alias. Nêu rõ những thông tin nào không thể khôi phục nếu payload đầu vào trước đây đã bị biến dạng.

### Câu hỏi ghi nhớ

1. Vì sao `keyword` phù hợp SKU hơn `text` trong exact lookup?
2. `term` trên `keyword` khác `match` trên `text` về mục đích gì?
3. Số 0 đầu bị mất từ JSON number có thể được phục hồi chỉ bằng mapping không?
4. Dấu `+` và `:` bên trong JSON string có phải escape theo cú pháp `query_string` khi dùng `term` không?
5. `_id` và `customer_id` có cùng phạm vi định danh không?
6. Nếu normalizer đổi case, `_source.sku` có thay đổi không?
7. Email domain và email local-part có cùng quy tắc so sánh không?
8. Vì sao `terms` aggregation trên email có thể rủi ro và không cần thiết?
9. Một giá trị dài vượt `ignore_above` có thể còn trong `_source` nhưng không tìm được không?
10. Khi nào dùng `prefix`, `wildcard`, `ids` hoặc `term`?
11. Vì sao mapping không tự tạo unique constraint cho `sku`?
12. Khi thêm multi-field mới vào index đã có dữ liệu, cần làm gì để document cũ tìm kiếm được bằng field mới?

**Ghi nhớ:** SKU, địa chỉ email và chuỗi định danh là **giá trị nhận dạng**, không phải văn bản cần mặc định phân tích thành nhiều từ. Hãy giữ chúng dưới dạng **JSON string**, map thành **`keyword`**, truy vấn bằng **`term`/`terms`/`ids`** theo đúng ý nghĩa và tách trường chuẩn hóa phụ khi thật sự cần. Bảo toàn ký tự, số 0 đầu, case và cấu trúc email là yêu cầu dữ liệu; các cơ chế tìm kiếm linh hoạt không được làm thay đổi danh tính nghiệp vụ một cách âm thầm.
