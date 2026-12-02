# Mapping kiểu trường và khác biệt giữa text với keyword

Một ứng dụng Java đồng bộ sản phẩm từ MongoDB sang Elasticsearch hoặc OpenSearch để hỗ trợ tìm kiếm. Sản phẩm có tên **“Điện thoại thông minh”**, mã SKU `DT-001-Pro`, trạng thái `ACTIVE` và giá bán `12990000` đồng. Người dùng muốn tìm “điện thoại”, lọc chính xác theo `status=ACTIVE`, tra SKU không phân biệt với các từ khác, sắp xếp theo giá và thống kê số sản phẩm theo thương hiệu. Nếu tất cả field đều được khai báo là `text` hoặc tất cả đều là `keyword`, một số tính năng sẽ sai ngữ nghĩa, không có hiệu năng mong muốn hoặc bị từ chối.

**Mapping** là hợp đồng giải thích *mỗi trường trong tài liệu được phân tích, lập chỉ mục và dùng để truy vấn như thế nào*. Trong các kho tìm kiếm dựa trên Lucene như Elasticsearch và OpenSearch, sự khác biệt giữa **`text`** và **`keyword`** là quyết định thiết kế quan trọng: `text` phục vụ tìm kiếm nội dung được phân tích thành token; `keyword` phục vụ giá trị nguyên vẹn để lọc chính xác, nhóm, sắp xếp và làm khóa định danh.

Bài thuộc chương **Kho tìm kiếm** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách Java truy cập các mô hình document, key–value, wide-column và graph; thực hành lựa chọn driver và thiết kế đọc/ghi với MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Kho tìm kiếm thường là một **read model chuyên dụng**, đồng bộ từ nguồn dữ liệu đã có, không tự thay thế transaction, uniqueness và quyền sở hữu dữ liệu của các hệ nguồn.

Sau bài học, người học có thể:

- Giải thích mapping, analyzer, tokenizer, token filter, normalizer, inverted index, `doc_values` và `_source`.
- Chọn `text`, `keyword`, numeric, boolean, date, `object`, `nested` phù hợp theo mẫu truy vấn.
- Dùng `match`/`match_phrase` cho full-text, `term`/`terms` cho lọc chính xác, sort/aggregation trên các field có cấu trúc phù hợp.
- Thiết kế **multi-field**: một chuỗi vừa tìm nội dung, vừa dùng được cho exact/sort, kèm chính sách chuẩn hóa tiếng Việt.
- Viết mapping, document và query DSL có tenant scope, rồi gọi từ Java mà không ghép dữ liệu không tin cậy vào cú pháp JSON.
- Xử lý dynamic mapping, `ignore_above`, null, mảng object, migration/reindex, đồng bộ bất đồng bộ và các ca test phân tích token thực tế.

## 1. Mapping nằm giữa dữ liệu JSON và khả năng tìm kiếm

Một tài liệu nguồn có thể trông như:

```json
{
  "tenantId": "T-1",
  "productId": "P-101",
  "sku": "DT-001-Pro",
  "title": "Điện thoại thông minh",
  "brand": "Sao Viet",
  "description": "Điện thoại chụp ảnh tốt, pin lâu",
  "status": "ACTIVE",
  "priceMinor": 12990000,
  "currency": "VND",
  "available": true,
  "createdAt": "2026-11-29T07:30:00Z"
}
```

Các câu hỏi truy vấn quyết định cách mapping:

| Câu hỏi cần trả lời | Field | Hướng mapping phù hợp |
| --- | --- | --- |
| Khách tìm từ “điện thoại”, “chụp ảnh” | `title`, `description` | `text` với analyzer được thử nghiệm |
| Tìm đúng SKU `DT-001-Pro` | `sku` | `keyword` |
| Giới hạn dữ liệu theo tenant | `tenantId` | `keyword`, luôn lọc theo quyền đã xác thực |
| Chỉ lấy trạng thái ACTIVE | `status` | `keyword` |
| Sắp xếp giá, lọc khoảng 10–15 triệu | `priceMinor` | `long` |
| Lọc hàng còn bán | `available` | `boolean` |
| Lọc theo thời gian tạo | `createdAt` | `date` |
| Thống kê số sản phẩm theo brand | `brand` | `keyword` hoặc subfield `brand.exact` |
| Hiển thị tiêu đề nguyên bản | `title` | Giá trị trong `_source` |
| Tìm theo hai tiêu chí trên cùng một biến thể | `variants` | Có thể cần `nested` |

Đừng coi mapping là việc “tự suy ra kiểu JSON nào cũng được”. Nếu engine đoán sai `sku` thành `text`, mã có dấu gạch nối có thể bị tách token; nếu `priceMinor` thành `keyword`, sort có thể theo chữ cái (ví dụ `"100"` trước `"20"`) thay vì theo số.

### Hai đường dữ liệu cần phân biệt

```text
          JSON document
                |
                +------> _source: nội dung được giữ để trả lại/đọc nguồn
                |
                +------> mapping & analysis
                             |
                  +----------+-----------+
                  |                      |
             inverted index          doc_values
                  |                      |
           term/full-text query      sort/aggregation
```

Sơ đồ giản lược: các cấu trúc thực tế tùy kiểu field, index settings và phiên bản engine. `_source` phục vụ khôi phục/hiển thị giá trị đã ingest; kết quả `search` không nhất thiết chỉ đọc từ `_source`. Ngược lại, một field có mặt trong `_source` **không chứng minh** nó đã được index để `term` query hoặc aggregation truy cập.

## 2. `text`: phân tích nội dung thành token để tìm kiếm

Field `text` thường đi qua **analyzer** khi lập chỉ mục. Analyzer có thể gồm character filters, tokenizer và token filters; mỗi bước có tác dụng riêng.

Ví dụ khái niệm với `standard` analyzer:

```text
Input:
  "Điện thoại thông minh"

Phân tích gần đúng:
  tokenizer -> ["Điện", "thoại", "thông", "minh"]
  lowercase -> ["điện", "thoại", "thông", "minh"]

Inverted index:
  "điện" -> danh sách document IDs có token đó
  "thoại" -> ...
```

Đây là **minh họa cơ chế**, không cam kết chính xác token trong mọi phiên bản, plugin và cấu hình Unicode. Dùng API `_analyze` để xem **kết quả thực** của index đang triển khai.

### Truy vấn match

```json
{
  "query": {
    "match": {
      "title": {
        "query": "điện thoại",
        "operator": "and"
      }
    }
  }
}
```

`match` phân tích câu nhập bằng analyzer phù hợp với field/query và tìm các token tương ứng. `operator=and` là chính sách yêu cầu các term khớp theo cơ chế match query, **không có nghĩa** phải khớp chính xác nguyên chuỗi hoặc thứ tự từ.

Nếu tìm câu có thứ tự/phân bố sát nhau, có thể dùng:

```json
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "điện thoại",
        "slop": 0
      }
    }
  }
}
```

`match_phrase` xét vị trí các token theo query semantics, không phải một phép so sánh byte-by-byte với `title` nguyên bản. Những filter như stopwords, synonyms và token graphs có thể ảnh hưởng hành vi. Với một câu tiếng Việt, cách tách từ của analyzer tiêu chuẩn không nhất thiết hiểu được mọi từ ghép hoặc ý nghĩa ngôn ngữ; cần test bằng tập truy vấn thật.

### Vì sao `term` trên `text` dễ gây lỗi logic?

```json
{
  "query": {
    "term": {
      "title": "Điện thoại"
    }
  }
}
```

`term` không thực hiện full-text analysis giống `match` trên chuỗi truy vấn. Nếu index chỉ lưu token `điện` và `thoại` thay vì toàn cụm `"Điện thoại"`, câu `term` nêu trên có thể không tìm ra document dù `_source.title` có đúng chữ đó. Cần kiểm tra analyzer và token thực tế thay vì coi kết quả bằng 0 là sản phẩm không tồn tại.

**Quy tắc:** với nội dung tiếng người cần tìm theo từ/ngữ nghĩa, mặc định cân nhắc `match` hoặc query full-text tương ứng; với mã/nhãn nguyên vẹn, dùng `keyword` và `term`.

## 3. `keyword`: giá trị nguyên vẹn cho exact-match và dữ liệu phân loại

Field `keyword` lưu toàn bộ giá trị như một term logic, có thể qua **normalizer** nếu được khai báo. Ví dụ:

```json
{
  "properties": {
    "tenantId": { "type": "keyword" },
    "productId": { "type": "keyword" },
    "sku": { "type": "keyword" },
    "status": { "type": "keyword" },
    "currency": { "type": "keyword" },
    "tags": { "type": "keyword" }
  }
}
```

Các trường này không cần tách `T-1` thành `t` và `1`, hay `DT-001-Pro` thành các từ riêng. Query đúng:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T-1" } },
        { "term": { "status": "ACTIVE" } },
        { "term": { "sku": "DT-001-Pro" } }
      ]
    }
  }
}
```

`filter` phù hợp điều kiện có/không, không cần tính điểm relevance như full-text `must`. Exact không đồng nghĩa tự bỏ qua hoa/thường: nếu `sku` không có normalizer và giá trị được index là `DT-001-Pro`, một truy vấn dùng `dt-001-pro` có thể không khớp. Quyết định case sensitivity theo **nghiệp vụ**, không theo thói quen.

### Những giá trị nên cân nhắc keyword

- Business ID, tenant ID, order ID, event ID, correlation ID, SKU.
- Trạng thái, loại sản phẩm, mã quốc gia, mã tiền tệ, tags có ý nghĩa chính xác.
- Email/username đã chuẩn hóa **nếu chính sách cho phép** làm khóa tra cứu, nhưng không đồng nhất chúng với khóa bất biến của entity.
- Tên thương hiệu khi mục tiêu là **group/sort** theo danh mục, thay vì tìm mọi từ trong brand.

### Khi nào `keyword` không phù hợp?

Nếu `description` chứa vài đoạn văn và người dùng muốn tìm một phần câu bất kỳ, một keyword đơn lẻ thường chỉ match **toàn bộ giá trị term** theo ngữ nghĩa exact; không tự cung cấp stemming, phân tích từ hoặc relevance score kiểu full-text. Dùng wildcard trên `keyword`, đặc biệt pattern có dấu `*` ở đầu hoặc giá trị rất dài, có thể tốn tài nguyên đáng kể và không thay thế thiết kế full-text.

## 4. So sánh trực tiếp text và keyword

| Tiêu chí | `text` | `keyword` |
| --- | --- | --- |
| Mục tiêu | Tìm kiếm nội dung/ngôn ngữ | Lọc chính xác, phân nhóm, sort, mã |
| Analysis lúc index | Có analyzer phân token | Có thể có normalizer nhưng không tách thành nhiều token |
| Truy vấn thường dùng | `match`, `match_phrase`, `multi_match` | `term`, `terms`, range theo thứ tự term khi phù hợp |
| Chấm điểm relevance | Thường áp dụng BM25/full-text scoring | Thường dùng trong filter không cần score |
| Sort/terms aggregation | Không phải lựa chọn mặc định; fielddata có thể rất tốn RAM | Phù hợp nhờ `doc_values` thường bật |
| Dữ liệu có dấu cách | Tách thành các token tùy analyzer | Giữ nguyên cả chuỗi logic |
| Case-insensitive | Tùy lowercase/token filters | Tùy normalizer/cơ chế query hỗ trợ |
| Giá trị ví dụ | `"Điện thoại chụp ảnh tốt"` | `"SKU-DT-001"` |
| Lỗi thiết kế dễ gặp | Sort/aggregate trực tiếp field text; dùng term sai | Đòi match một phần câu như full-text |
| Khi cần cả hai | Multi-field với `.exact` | Multi-field dạng phụ của trường text |

**Không có quy tắc “text xấu, keyword tốt”** hoặc ngược lại. Chúng phục vụ các mẫu truy vấn khác nhau; mapping cần được quyết định từ API và dữ liệu thật.

## 5. Multi-fields: một giá trị có cả đường tìm nội dung và exact

Nếu `title` cần vừa full-text vừa sắp xếp chính xác theo toàn chuỗi, không nên copy hai trường nguồn tùy tiện sang hai giá trị khác nhau. Các search store hỗ trợ **multi-field** để một property được lập chỉ mục theo nhiều cách:

```json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

Ý nghĩa:

- `title`: dành cho `match`/`match_phrase` với analyzer `standard`.
- `title.exact`: dành cho `term`/`sort`/`terms aggregation` theo giá trị nguyên vẹn nếu giá trị đủ điều kiện được index.
- `title.exact` là một **multi-field ở index**, không nhất thiết là một property mới trong `_source`.
- Nếu tên/title dài hơn ngưỡng `ignore_above`, subfield keyword có thể không được index; **dữ liệu gốc vẫn có thể tồn tại trong `_source`**, nhưng exact/sort/aggregation theo subfield sẽ không nhìn thấy giá trị đó.

### Query hai đường độc lập

```json
{
  "query": {
    "match": {
      "title": "điện thoại"
    }
  }
}
```

```json
{
  "query": {
    "term": {
      "title.exact": "Điện thoại thông minh"
    }
  }
}
```

Câu thứ nhất tìm token; câu thứ hai khớp với toàn chuỗi indexed trên subfield keyword. Đừng nhầm tên `.exact` với một phép search tự bỏ dấu/không phân biệt chữ hoa: muốn normalization thì phải khai báo.

### `ignore_above` là một quyết định nghiệp vụ

Nếu `productName` có tên dài, cắt ngưỡng quá thấp có thể làm mất khả năng aggregate/sort theo giá trị đó. Không nên “fix” bằng cách bật `fielddata=true` trên trường `text` mà chưa phân tích heap; thường thiết kế một keyword subfield với ngưỡng phù hợp hoặc dùng chiến lược sort key riêng.

## 6. Analyzer khác normalizer: tác động đến token và định danh

**Analyzer** dùng cho `text`; nó có thể tạo nhiều token, thay đổi các token và positions. **Normalizer** cho `keyword` xử lý một giá trị thành một term chuẩn hóa, dùng các bộ lọc được hỗ trợ mà không tạo nhiều token.

Ví dụ ý tưởng:

```json
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lower_folded": {
          "type": "custom",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  }
}
```

Một keyword `brand` với normalizer này có thể cho phép các biến thể chữ hoa/thường hoặc dấu được đối chiếu theo giá trị đã chuẩn hóa, tùy Unicode/filter thực tế. **Không áp dụng cùng normalizer cho business ID nếu hai ID khác nhau chỉ bởi chữ hoa hoặc dấu vẫn phải là hai thực thể khác nhau.**

### Ví dụ chuỗi tiếng Việt

Đối với `"Điện thoại thông minh"`:

- `standard` analyzer thường tách thành nhiều token và lowercase, nhưng **không mặc định hứa xử lý mọi dạng bỏ dấu**.
- `asciifolding` có thể chuyển nhiều ký tự có dấu sang dạng ASCII gần tương đương; cần xác minh các trường hợp tiếng Việt như `đ`, tên riêng và từ trùng nghĩa sau bỏ dấu.
- Stemming/synonyms/word segmentation tiếng Việt có thể cần analyzer/plugin cụ thể; không khẳng định một bộ lọc mặc định xử lý đúng mọi cụm từ ghép.

### Kiểm tra token thật bằng `_analyze`

```http
POST products-search-v1/_analyze
Content-Type: application/json

{
  "field": "title",
  "text": "Điện thoại thông minh"
}
```

Kết quả gồm các token, vị trí và offsets theo cấu hình index hiện tại. Đối với normalizer, có thể thử analyzer/normalizer theo API tương ứng của engine/version, hoặc tạo document test và thử `term` query thật. Không dùng ví dụ token viết trên giấy thay cho test môi trường.

### Normalization phải có chủ đích

Tên thương hiệu, tên người và mã sản phẩm có thể có quy tắc rất khác nhau. Một normalizer bỏ dấu giúp autocomplete/facet trong một số bối cảnh nhưng có thể gộp hai giá trị cần phân biệt. Nếu chỉ cần tìm kiếm không dấu, một hướng là dùng **subfield chuyên biệt** cho search/folding, giữ keyword canonical riêng cho identity và aggregations.

## 7. Mapping mẫu cho một kho sản phẩm đa tenant

Giả định một search index dành cho sản phẩm. Đây là ví dụ Elasticsearch/OpenSearch với cú pháp REST và những tính năng tương ứng trong các bản phân phối có hỗ trợ; trước khi áp vào production cần kiểm tra API/phiên bản đang chạy.

```http
PUT products-search-v1
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "normalizer": {
        "brand_folded": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "productId": { "type": "keyword" },
      "sku": { "type": "keyword" },
      "status": { "type": "keyword" },
      "currency": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "brand": {
        "type": "keyword",
        "normalizer": "brand_folded"
      },
      "priceMinor": { "type": "long" },
      "available": { "type": "boolean" },
      "createdAt": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "variants": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Những quyết định có ý nghĩa:

1. **`dynamic: strict`:** field mới không có trong mapping bị từ chối, giúp phát hiện schema drift; pipeline/source model phải có migration trước khi gửi field mới.
2. **`tenantId/productId/sku` là keyword:** giữ giá trị nguyên vẹn để tra exact; không dùng analyzer ngôn ngữ cho khóa.
3. **`title` là text + keyword subfield:** cùng một giá trị nguồn phục vụ tìm nội dung và exact.
4. **`brand` là keyword chuẩn hóa:** phù hợp facet nếu nghiệp vụ chấp nhận gộp các biến thể sau folding.
5. **`priceMinor` là long:** sort/range theo số nguyên đồng/đơn vị nhỏ nhất; không dùng floating-point cho tiền cần chính xác.
6. **`createdAt` là date:** lọc khoảng thời gian theo dạng đã công bố, tránh sort timestamp như string tùy ý.
7. **`variants` là nested:** giữ sự liên kết giữa những field nằm trong **cùng một biến thể**.
8. **`tags` là keyword:** một array string được lập chỉ mục như nhiều giá trị cùng kiểu, không cần kiểu array riêng.

### Index một tài liệu

```http
PUT products-search-v1/_doc/T-1%7CP-101
Content-Type: application/json

{
  "tenantId": "T-1",
  "productId": "P-101",
  "sku": "DT-001-Pro",
  "status": "ACTIVE",
  "currency": "VND",
  "tags": ["mobile", "camera"],
  "title": "Điện thoại thông minh",
  "description": "Điện thoại chụp ảnh tốt, pin lâu",
  "brand": "Sao Viet",
  "priceMinor": 12990000,
  "available": true,
  "createdAt": "2026-11-29T07:30:00Z",
  "variants": [
    {
      "sku": "DT-001-Pro-BLK",
      "color": "black",
      "size": "128GB",
      "stock": 5
    },
    {
      "sku": "DT-001-Pro-WHT",
      "color": "white",
      "size": "256GB",
      "stock": 0
    }
  ]
}
```

Document ID `T-1|P-101` được URL-encode trong ví dụ; thực tế nên dùng một hàm encode ổn định, tránh dấu phân cách có thể va chạm và không để client tự chọn ID thuộc tenant khác. **Index ID không tự tạo uniqueness ở MongoDB source**: nếu cùng business ID được cập nhật lại trong search index, đó là cập nhật một document projection, còn nguồn chuẩn và version phải được kiểm soát riêng.

`dynamic: strict` sẽ từ chối field lạ, kể cả field bị gõ sai. Không đồng nhất lỗi mapping với “Dynamo/Neo4j search engine đang tạm quá tải”; đây thường là lỗi dữ liệu/schema cần sửa upstream.

## 8. Truy vấn thực tế: full-text + filter chính xác + sort

Ví dụ người dùng thuộc tenant `T-1` muốn tìm “điện thoại”, chỉ lấy sản phẩm đang bán, giá dưới 15 triệu, sắp xếp theo giá tăng dần:

```http
POST products-search-v1/_search
Content-Type: application/json

{
  "_source": [
    "tenantId",
    "productId",
    "sku",
    "title",
    "status",
    "brand",
    "priceMinor",
    "currency"
  ],
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T-1" } },
        { "term": { "status": "ACTIVE" } },
        { "range": { "priceMinor": { "lt": 15000000 } } }
      ],
      "must": [
        {
          "match": {
            "title": {
              "query": "điện thoại",
              "operator": "and"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "priceMinor": { "order": "asc" } },
    { "productId": { "order": "asc" } }
  ]
}
```

Bảng ánh xạ query:

| Thành phần | Field | Vì sao? |
| --- | --- | --- |
| `match` | `title` (`text`) | Tìm các từ trong nội dung |
| `term` | `tenantId`, `status` (`keyword`) | Bảo vệ scope và exact filter |
| `range` | `priceMinor` (`long`) | So sánh số học |
| `sort` | `priceMinor` và `productId` | Sort theo số với tie-break ổn định |
| `_source` | Danh sách field | Không trả toàn bộ properties không cần thiết |
| `size` | 20 | Giới hạn response rows; không thay thế việc tối ưu query plan |

**Chú ý relevance:** khi sort chính theo giá, thứ tự kết quả **không còn là điểm BM25 cao nhất trước**. Nếu UI cần relevance trước rồi mới giá, hãy thiết kế sort/điều kiện khác và đo thực tế. Query chuẩn hóa hoặc analyzer có thể thay đổi _score; không so sánh scores giữa những index/model version mà không hiệu chuẩn.

### Tra cứu exact SKU

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T-1" } },
        { "term": { "sku": "DT-001-Pro" } }
      ]
    }
  }
}
```

Không dùng `match` trên `description` để giả tìm SKU chính xác. SKU là business identifier; kết quả tra cứu có thể có một document duy nhất nếu pipeline/ID quản lý đúng, nhưng **search engine mapping không thay thế uniqueness của nguồn**.

## 9. Aggregation và sorting: vì sao keyword thường có lợi thế

Một dashboard cần số sản phẩm theo thương hiệu:

```http
POST products-search-v1/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": { "tenantId": "T-1" }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20
      }
    }
  }
}
```

`brand` là `keyword` nên thường có `doc_values` hỗ trợ aggregation/sort hiệu quả hơn kiểu `text` mặc định. Nếu `brand` là `text`, terms aggregation trực tiếp thường không được hỗ trợ theo đường mặc định hoặc đòi bật `fielddata`, có thể tải dữ liệu đáng kể vào heap của node.

### Vì sao không bật fielddata một cách tùy tiện?

`fielddata` trên `text` có thể tăng chi phí bộ nhớ và CPU, trong khi buckets tạo theo **token** chứ không nhất thiết theo nguyên giá trị “Sao Viet”. Một aggregation trên text có thể đếm `"sao"` và `"viet"` thay vì đếm thương hiệu `"Sao Viet"` như một danh mục. Giải pháp thường đúng hơn là dùng `brand` dạng keyword hoặc `brand.exact`.

### Cardinality và top buckets

`terms aggregation` trả top buckets theo semantics của distributed aggregation; với nhiều shard/high cardinality, các số đếm có thể chịu sai số/giới hạn tùy config và cách chọn shard candidates. Nếu báo cáo tài chính cần chính xác tuyệt đối cho mọi brand, hãy đánh giá yêu cầu, cấu hình size/shard_size, truy vấn chứng minh hoặc dùng hệ thống aggregate có nguồn thẩm quyền. `keyword` không tự làm mọi aggregation phân tán thành một phép đếm chính xác vô hạn với chi phí nhỏ.

### Sort trên text thì sao?

```json
{
  "sort": [
    { "title.exact": "asc" }
  ]
}
```

Sort theo `title.exact` đúng về **kiểu trường có khả năng sort**. Nhưng thứ tự có thể dựa trên thứ tự từ vựng/normalization của keyword, **không phải thứ tự ngôn ngữ tiếng Việt** mà người dùng mong đợi. Nếu UI yêu cầu collation đặc thù, cần sort key/index field được tạo bằng quy tắc rõ ràng, kiểm thử với dấu và các trường hợp tiếng Việt.

## 10. Những kiểu field khác cũng quyết định query semantics

Không nên chỉ học `text` và `keyword` rồi gán tất cả field còn lại thành chuỗi.

| Kiểu | Dữ liệu điển hình | Hướng truy vấn | Anti-pattern |
| --- | --- | --- | --- |
| `integer` / `long` | Số lượng, giá minor units, version | Range, sort, numeric aggregate | Dùng `keyword` cho giá và sort lexicographic |
| `float` / `double` | Điểm đo không đòi chính xác tuyệt đối | Range, metric aggregate | Dùng float cho tiền kế toán |
| `boolean` | Còn bán, bật/tắt | Term filter | Lưu `"yes"`/`"no"` lẫn nhau |
| `date` | Created/updated timestamp | Date range, date histogram | Lưu timestamp format không nhất quán |
| `ip` | Địa chỉ IP | Lookup theo ngữ nghĩa IP | Lưu như text rồi tìm từ |
| `geo_point` | Vị trí địa lý | Geo distance/bounding box | Lưu lat/long không có CRS/định dạng |
| `object` | Thông tin cấu trúc đơn | Filter theo field con | Nhầm mảng object với nested correlation |
| `nested` | Các phần tử mảng cần match trong cùng object | Nested query | Quên query type nested |
| `keyword` | ID, enum, tag, brand | Term, sort, aggregation | Tìm toàn văn như text |
| `text` | Tiêu đề, mô tả | Match, phrase, scoring | Dùng term exact/sort/agg trực tiếp |

Các kiểu nâng cao như `flattened`, `wildcard`, vector/semantic types, runtime fields và analyzer/plugin cụ thể phụ thuộc Elasticsearch/OpenSearch và phiên bản triển khai. Đừng sao chép mapping từ một distribution khác mà không chạy validation tests. Chủ đề ở đây là **hợp đồng field theo truy vấn**, không phải học thuộc tên mọi kiểu.

### Arrays không phải một kiểu CQL/SQL riêng

Trong các search store này, một field có thể chứa nhiều giá trị cùng kiểu mà không phải khai báo `array`. Ví dụ:

```json
{
  "tags": ["mobile", "camera", "premium"]
}
```

Nếu `tags` được mapping là `keyword`, mỗi giá trị có thể match bởi `term`/`terms` theo semantics multi-valued. Cần xác định application muốn “có bất kỳ tag nào” hay “chứa tất cả tags”; `terms` không tự biểu đạt mọi điều kiện ALL.

## 11. Object và nested: tránh ghép nhầm thuộc tính giữa các phần tử

Giả sử sản phẩm có hai biến thể:

```json
{
  "variants": [
    { "color": "black", "size": "128GB", "stock": 5 },
    { "color": "white", "size": "256GB", "stock": 0 }
  ]
}
```

Nếu `variants` là `object` thông thường, việc lập chỉ mục các thuộc tính của mảng object có thể làm mất sự liên kết giữa `color` và `size` của **cùng một phần tử**. Query điều kiện `color=black AND size=256GB` có thể khớp sai vì tồn tại `black` ở phần tử thứ nhất và `256GB` ở phần tử thứ hai.

Với `variants` được mapping `nested` như mục 7:

```json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "black" } },
            { "term": { "variants.size": "256GB" } }
          ]
        }
      }
    }
  }
}
```

Đúng ngữ nghĩa: hai điều kiện phải cùng khớp **một nested object**, nên tài liệu ví dụ không khớp. Nếu cần biến thể `black + 128GB`, thay size thành `128GB` thì khớp.

**Đánh đổi:** `nested` có chi phí indexing/query riêng, tạo thêm tài liệu nội bộ theo cơ chế Lucene và có giới hạn số object/field; không nên dùng nested cho mọi dữ liệu lồng nhau. Cần thiết kế theo access pattern và đo số biến thể trung bình, P99, kích thước tài liệu và update frequency.

### Một trường hợp với quan hệ phức tạp

Nếu sản phẩm có hàng chục nghìn variants thay đổi độc lập, có thể cần index **mỗi variant thành document riêng** với product ID, hoặc giữ nguồn ở MongoDB rồi tạo read model chuyên dụng; không cố đặt mảng nested vô hạn trong một document tìm kiếm. Nếu use case là traversal nhiều bước giữa các entity, Neo4j có thể hợp hơn một index search nhưng phải tính chi phí đồng bộ.

## 12. Dynamic mapping, null, coercion và schema drift

### 12.1. Dynamic mapping có thể đoán sai kiểu

Với dynamic mapping bật, field lần đầu có giá trị `"12"` có thể được xem là chuỗi, còn `12` là số tùy cấu hình detection và index. Khi field đã có mapping, những document đến sau có kiểu khác có thể bị từ chối hoặc bị chuyển kiểu theo `coerce`.

Ví dụ lỗi thiết kế:

```json
{ "priceMinor": "12990000" }
```

Nếu service khác gửi:

```json
{ "priceMinor": 13990000 }
```

Đừng dựa vào thứ tự “document nào tới trước” để định nghĩa hợp đồng giá tiền. Khai báo explicit `long`, validate từ nguồn và chặn request sai schema. Khi cần map một trường không cố định, cân nhắc dynamic templates hoặc kiểu chứa key-value phù hợp **với quyền hạn của production version**, không bật dynamic vô điều kiện cho input không tin cậy.

### 12.2. Null, absent, empty string và empty array

Trong cơ chế index thông thường:

- `null` hoặc field không tồn tại thường không tạo term/indexed value như một string thật.
- `[]` thường không tạo indexed value.
- `""` có thể là chuỗi rỗng được lưu/index theo semantics tương ứng, không nhất thiết giống null.
- Một field trong `_source` không đồng nghĩa field đó có indexed value, ví dụ `ignore_above` hoặc `index: false`.
- `null_value` có thể được cấu hình cho một số kiểu field để thay giá trị null tường minh thành sentinel lúc index, nhưng **không tự áp dụng cho field bị thiếu**; phải test mapping thực.

Điều này ảnh hưởng đến `exists` query, sort missing values, aggregator missing buckets và cách API diễn giải dữ liệu “chưa có”, “trống” hoặc “không áp dụng”.

### 12.3. index, doc_values, store và _source không thay thế nhau

| Cấu hình | Tác dụng khái quát | Rủi ro khi hiểu sai |
| --- | --- | --- |
| `index: false` | Không tạo cấu trúc indexed search theo đường thông thường | Thấy field trong `_source` rồi tưởng có thể dùng term query hiệu quả |
| `doc_values: false` | Không giữ dạng columnar doc values theo field nếu được phép | Sort/aggregation có thể không chạy/không hiệu quả như dự kiến |
| `store: true` | Lưu riêng field theo cơ chế được hỗ trợ | Không đồng nghĩa đầy đủ với `_source` |
| `_source` | Giữ nội dung document để đọc lại/cập nhật | Không chứng minh analyzer/term indexing đúng |
| `ignore_above` | Bỏ index của giá trị keyword vượt ngưỡng | Exact/agg/sort có thể thiếu kết quả dài |

Một số kiểu field/phiên bản có thể có khả năng query giới hạn khi `index:false` nhưng `doc_values:true`, thường kém hiệu quả hơn index thông thường. Vì vậy, nói chính xác “không có đường inverted-index search thông thường” thay vì hứa không thể truy vấn trong mọi version.

## 13. Java gửi query có tham số: không dựng JSON bằng nối chuỗi

Search API thường nhận JSON DSL qua HTTP. Dù JSON không phải SQL/Cypher, **không được nối raw user input** vào chuỗi JSON query rồi hy vọng escape đúng. Hãy dùng thư viện client tương ứng Elasticsearch/OpenSearch hoặc serializer JSON có type safety.

Ví dụ dưới đây dùng **JDK 17+ `HttpClient` và Jackson `ObjectMapper`** để minh họa cấu trúc gửi request, không phụ thuộc một phiên bản client engine cụ thể. Đây là cách trình bày hợp đồng JSON; production có thể thay bằng Elasticsearch Java API Client hoặc OpenSearch Java Client **đúng phiên bản** để tận dụng request/response types, pooling, retry và authentication chuyên dụng.

### Repository search bounded

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ProductSearchRepository {
    private static final String SEARCH_PATH =
        "/products-search-read/_search";

    private final HttpClient http;
    private final ObjectMapper json;
    private final URI searchEndpoint;
    private final String apiKey;

    public ProductSearchRepository(
            URI searchBaseUri, String apiKey) {
        Objects.requireNonNull(searchBaseUri);
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("Search API key required");
        }

        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        this.json = new ObjectMapper();
        this.searchEndpoint = searchBaseUri.resolve(SEARCH_PATH);
        this.apiKey = apiKey;
    }

    public List<ProductHit> search(
            String authorizedTenant,
            String userText,
            int requestedSize)
            throws IOException, InterruptedException {

        if (authorizedTenant == null || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException("Tenant required");
        }
        if (userText == null || userText.isBlank()) {
            throw new IllegalArgumentException("Search text required");
        }

        int size = Math.max(1, Math.min(requestedSize, 50));

        // Field names and query shape are controlled by the server.
        // User text is only a serialized JSON value.
        Map<String, Object> query = Map.of(
            "size", size,
            "_source", List.of(
                "productId", "title", "priceMinor", "currency"),
            "query", Map.of("bool", Map.of(
                "filter", List.of(
                    Map.of("term", Map.of("tenantId", authorizedTenant)),
                    Map.of("term", Map.of("status", "ACTIVE"))),
                "must", List.of(Map.of("match", Map.of(
                    "title", Map.of(
                        "query", userText,
                        "operator", "and"))))
            ))
        );

        HttpRequest request = HttpRequest.newBuilder(searchEndpoint)
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .POST(HttpRequest.BodyPublishers.ofString(
                json.writeValueAsString(query),
                StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException(
                "Search failed, HTTP status=" + response.statusCode());
        }

        JsonNode hits = json.readTree(response.body())
            .path("hits").path("hits");
        if (!hits.isArray()) {
            throw new IOException("Unexpected search response shape");
        }

        List<ProductHit> items = new ArrayList<>();
        for (JsonNode hit : hits) {
            JsonNode source = hit.path("_source");
            JsonNode id = source.path("productId");
            JsonNode title = source.path("title");
            JsonNode price = source.path("priceMinor");
            JsonNode currency = source.path("currency");
            if (!id.isTextual() || !title.isTextual()
                    || !price.isIntegralNumber()
                    || !price.canConvertToLong()
                    || (!currency.isMissingNode()
                        && !currency.isTextual())) {
                throw new IOException("Invalid required search field types");
            }
            items.add(new ProductHit(
                id.asText(),
                title.asText(),
                price.longValue(),
                currency.isTextual() ? currency.asText() : ""
            ));
        }
        return List.copyOf(items);
    }

    public record ProductHit(
        String productId,
        String title,
        long priceMinor,
        String currency
    ) {}
}
```

**Giả định:** `products-search-read` là alias/index được deployment tạo; `searchBaseUri` là URI đáng tin của cluster/proxy, không phải URL do người dùng nhập. Ứng dụng chạy với TLS và credential lấy từ secret manager, account được giới hạn quyền, network policy ngăn truy cập tùy ý. Mã không log API key hoặc raw response. Ví dụ dùng Jackson `ObjectMapper` trong classpath và API Java 17; nếu dùng mTLS/SigV4/proxy, xác thực cần cấu hình bổ sung thích hợp.

### Điểm cốt lõi của ví dụ Java

- **Tenant đã được xác thực** được đưa vào `filter.term.tenantId`.
- `userText` chỉ xuất hiện ở **giá trị** `match.query`, không thay field/index/query DSL.
- Response chỉ ánh xạ các scalar cần hiển thị, không giữ graph hoặc toàn bộ document lớn.
- Có `size` và timeout; không giả định một request search không bao giờ lỗi.
- HTTP 2xx chỉ chứng minh request search được chấp nhận/xử lý theo response; nếu shards failed/partial results theo policy, ứng dụng vẫn phải kiểm tra các trường kết quả liên quan. Ví dụ rút gọn chưa triển khai policy `_shards.failures`, pagination, circuit breaker, backpressure và retry.
- Nếu thiếu field hoặc sai kiểu, production cần mapper có validation nghiêm ngặt, không âm thầm thay sai dữ liệu.

### Vì sao không dùng chung một Java SDK cho Elasticsearch và OpenSearch?

Elasticsearch Java API Client và OpenSearch Java clients có dependency, model class, HTTP transport, version compatibility và roadmap khác nhau. Không mặc định một ví dụ import `co.elastic.clients...` chạy nguyên xi với mọi OpenSearch version. Chọn client/DSL theo deployment, test bằng integration tests và giữ code search nằm sau một application port/adapter.

## 14. Indexing, refresh và đồng bộ từ nguồn NoSQL

Search index thường được cập nhật từ một hệ nguồn có thẩm quyền. Ví dụ:

```text
MongoDB (Products, authoritative model)
      |
      +--> Outbox/CDC(eventId, productId, version, payload)
                        |
                        v
                  Indexer Java
             +--> read source / validate schema
             +--> map fields & normalize
             +--> index products-search-write
                        |
                        v
                Search index (read model)
                        |
                        v
                API search / faceting
```

Ở kiến trúc này:

- MongoDB giữ uniqueness và business transaction của Product.
- Search store tạo đường tìm kiếm nhanh; nó không tạo transaction chung với MongoDB/Redis/Cassandra/Neo4j.
- `eventId` và `version` giúp indexer phát hiện replay, bản cập nhật cũ và dựng lại index.
- Indexing thường có độ trễ đến khi tài liệu khả kiến với search do chu kỳ **refresh/near-real-time**; không đồng nhất thành công của write/index API với việc mọi search ngay lập tức nhìn thấy tài liệu.
- Khi cần read-your-write ở index trong một luồng cụ thể, API `refresh=wait_for` hoặc cơ chế tương đương có thể giúp đợi refresh trên shard mục tiêu theo semantics engine/version; **không** giải quyết lag từ MongoDB tới index hoặc tạo ACID multi-store.

### Bulk indexing cũng có partial failure

```http
POST _bulk
Content-Type: application/x-ndjson

{"index":{"_index":"products-search-write","_id":"T-1|P-101"}}
{"tenantId":"T-1","productId":"P-101","sku":"DT-001-Pro","title":"Điện thoại thông minh","status":"ACTIVE","priceMinor":12990000}
{"index":{"_index":"products-search-write","_id":"T-1|P-102"}}
{"tenantId":"T-1","productId":"P-102","sku":"DT-002","title":"Tai nghe không dây","status":"ACTIVE","priceMinor":990000}
```

Định dạng `_bulk` dùng **NDJSON**, mỗi action và document nằm trên dòng riêng, thường yêu cầu newline cuối. Ví dụ có một request chứa hai actions; **không phải transaction all-or-nothing**. Response có thể báo `errors:true` và trạng thái/lỗi **theo từng item**, nên indexer phải phân loại retryable vs permanent (ví dụ mapping rejection), giữ checkpoint theo operation/item ID và đối soát khi timeout.

**Lưu ý với `dynamic:strict`:** ví dụ index trong mục 7 đã khai báo mapping cho các field trong bulk; thiếu các field tùy chọn hợp lệ không thành lỗi. Nếu source gửi một field **không được khai báo**, dynamic strict sẽ từ chối document đó. Không nên “chữa cháy” bằng cách vô điều kiện đổi mapping sang dynamic true.

### Replay và delete

Nếu một Product bị xóa ở MongoDB, indexer phải xóa/tombstone document search theo key và version; nếu bỏ qua delete event, search có thể trả sản phẩm đã biến mất. Nếu một update version 8 đến sau version 9, việc ghi cùng `_id` không tự chứng minh version mới thắng; dùng version protocol/external versioning được hỗ trợ hoặc kiểm tra nguồn/projection state với idempotency, rồi reconcile. Không dùng ingest timestamp làm thứ tự nghiệp vụ duy nhất.

## 15. Đổi mapping: phiên bản index, reindex và alias

Một số thuộc tính field có thể được bổ sung hoặc cập nhật theo API, nhưng **không thể tùy tiện đổi kiểu field đã index từ `text` sang `keyword` ngay trên index đang chứa dữ liệu**. Cách an toàn là xây index mới và tái lập dữ liệu.

Ví dụ `products-search-v1` trước đây đặt `brand` là `text`; nay cần aggregation chính xác theo brand.

Quy trình:

1. **Định nghĩa schema `products-search-v2`** với `brand` keyword hoặc multi-field đúng, analyzer/normalizer đã được kiểm thử.
2. **Tạo index mới** với settings/mappings cụ thể, không dựa vào dynamic field inference.
3. **Backfill/reindex** từ nguồn hoặc từ index cũ trong trường hợp dữ liệu đủ và transformation hợp lệ.
4. **Đồng bộ thay đổi trong thời gian backfill** bằng event replay/CDC, version, checkpoint hoặc quy trình dual-write có kiểm soát.
5. **Kiểm tra dữ liệu, counts, query relevance và tenant isolation** ở index mới; nếu cần exact sort/aggregation, so kết quả với nguồn.
6. **Đổi alias đọc** sang index mới bằng alias update atomically theo semantics API, đồng thời bảo đảm alias ghi/indexer đang chỉ tới mục tiêu đúng.
7. **Theo dõi sau cutover**, giữ kế hoạch rollback nếu có lỗi; chỉ xóa index cũ sau khi có bằng chứng và retention phù hợp.

Sơ đồ:

```text
Products source + event stream
            |
            +--> products-search-v1 (old mapping)
            |
            +--> products-search-v2 (new mapping, backfill + catch-up)
                          |
                       validate
                          |
                 atomic read-alias swap
                          |
              products-search-read -> v2
```

### Thêm subfield không tự index lại tài liệu cũ

Một số phiên bản cho phép thêm multi-field mới vào mapping đang có. Nhưng **các document cũ không tự được tái phân tích/lập index cho subfield mới chỉ vì mapping đã thêm**; có thể cần `update_by_query` hoặc reindex/rewrite theo quy trình hỗ trợ. Trước khi dùng `title.exact` cho toàn bộ dữ liệu, hãy test những document trước và sau migration.

### Analyzer và normalizer là một phần của hợp đồng API

Đổi analyzer có thể thay token/positions, dẫn tới khác kết quả `match`, phrase, highlights và scoring. Đổi normalizer có thể làm hai brand trước đây khác nhau gộp lại trong buckets. Cần versioned relevance tests, không chỉ kiểm tra số lượng document.

## 16. Hiệu năng, an toàn và quan sát

### Những mốc cần đo

| Tín hiệu | Giúp xác minh |
| --- | --- |
| `_analyze` tokens/positions | Analyzer đúng hợp đồng tiếng Việt và dấu |
| Query profile / execution time | Term filter và match query có đường thực thi hợp lý |
| Heap/fielddata usage | Có sort/aggregate nhầm trên text không |
| `doc_values` / sort behavior | Keyword/numeric có được dùng đúng không |
| Search latency P50/P95/P99 | Relevance/size/filter/aggregation dưới tải thật |
| Shard count, segment size, refresh cost | Chi phí index/store và ảnh hưởng đến độ mới |
| Bulk failures per item / rejection | Mapping drift, throttling, hotspot, invalid data |
| Projection lag và watermark | Search phản ánh nguồn trễ bao lâu |
| Query result count / zero-result rate | Mapping/analyzer có làm mất kết quả không |
| Aggregation cardinality/buckets | Brand/category được nhóm đúng, không gộp sai |
| Tenant isolation audits | Không lộ tài liệu tenant khác |
| Index alias version | API có đang dùng mapping intended không |

Không đưa `tenantId`, `productId`, raw query, email hay token vào metric labels có cardinality cao. Với logs/traces, ghi query template ID, index version, latency, status, correlation ID đã làm sạch; không log credentials hoặc toàn bộ nội dung `_source` chứa dữ liệu nhạy cảm.

### Những lỗi phổ biến và cách sửa

| Hiện tượng | Nguyên nhân đáng kiểm tra | Sửa đúng lớp |
| --- | --- | --- |
| Search “điện thoại” không thấy title | Dùng `term` trên `text`, analyzer không như mong đợi | `match` và `_analyze` |
| `term sku` trả 0 dù nhìn thấy đúng SKU | Field là text, case/normalizer hoặc value sai | Mapping keyword, exact query, đối chiếu source |
| Aggregation brand lỗi hoặc tốn heap | `brand` là `text` | `keyword`/`brand.exact` thay vì fielddata bừa |
| Sort giá 100 trước 20 | Giá được mapping như chuỗi/keyword | Dùng numeric type và migrate |
| Query black + 256GB match sản phẩm không có biến thể đó | `variants` là object array thường | `nested` và nested query |
| Update tài liệu bị từ chối | `dynamic:strict` gặp field mới/sai type | Schema migration hoặc sửa producer |
| Field hiện trong _source nhưng không lọc được | `ignore_above`, `index:false`, mapping lệch | Kiểm tra mapping/field caps, reindex nếu cần |
| Alias đổi nhưng query còn dữ liệu cũ | Indexer vẫn ghi v1, backfill thiếu hoặc alias sai | Versioned cutover/read-write aliases |
| Search kết quả cũ sau commit MongoDB | Async projection/refresh lag | SLO freshness, watermark, fallback đọc nguồn |
| Kết quả từ tenant khác | Bỏ tenant filter hoặc tin tenant input | Authorization + tenant-scoped query |
| Bulk 200 nhưng thiếu item | Có item-level errors | Inspect mỗi bulk action, retry/repair |
| Keyword sorting không đúng thứ tự tiếng Việt | Dựa vào lexicographic byte order | Thiết kế sort key/collation riêng |

## 17. Kiểm thử mapping và truy vấn theo dữ liệu đại diện

Một unit test Java chỉ kiểm tra chuỗi JSON chứa `"type":"text"` chưa chứng minh index phân tích, truy vấn, sort hoặc aggregation đúng. Dùng môi trường Elasticsearch/OpenSearch **cùng version/distribution** với production khi kiểm thử behavior.

| Tình huống | Dữ liệu mẫu | Điều phải xác minh |
| --- | --- | --- |
| Match title | `"Điện thoại thông minh"`, query `"điện thoại"` | Tìm theo token mong đợi |
| Exact SKU | `"DT-001-Pro"` | `term` khớp đúng, case policy nhất quán |
| Term sai field | `term title:"Điện thoại"` | Nhận diện vì sao thiếu kết quả |
| Match phrase | `"Điện thoại thông minh"` vs từ đảo thứ tự | Kết quả theo positions/slop |
| Dấu tiếng Việt | `"điện"` vs `"dien"` | Có/không folding đúng yêu cầu, không gộp sai brand |
| Title exact | Một title dài hơn `ignore_above` | `_source` còn, subfield exact có thể không index |
| Status filter | `ACTIVE` vs `INACTIVE` | Exact filter đúng, không scoring sai |
| Giá numeric | 20, 100, 12990000 | Sort/range theo số |
| Aggregation brand | 2 sản phẩm `Sao Viet` và 1 `SAO VIET` | Buckets theo normalizer đã chọn |
| Nested variants | black/128GB và white/256GB | Không match black+256GB sai |
| Null/absent | `null`, `[]`, `""`, thiếu field | `exists`/sort/missing chính xác |
| Dynamic strict | Producer gửi `price_minor` thay vì `priceMinor` | Index reject rõ, không tự sinh field |
| Multi-field migration | Cũ trước khi thêm `.exact` | Reindex/update_by_query trước khi dựa vào subfield |
| Bulk partial error | Một item hợp lệ, một item sai type | Chỉ item hợp lệ được chấp nhận; nhận diện lỗi từng item |
| Refresh timing | Index xong search ngay | Freshness phù hợp cơ chế refresh, không hứa đồng bộ tuyệt đối |
| Tenant isolation | T-1 và T-2 cùng SKU | Chỉ tài liệu được cấp quyền |
| Query injection | Chuỗi nhập chứa JSON/Cypher-like syntax | Chỉ nằm trong parameter value, không đổi query |
| Source/projection mismatch | Nguồn MongoDB đổi Product, index chưa kịp cập nhật | API/metric biểu diễn projection lag |
| Alias rollback | v1 và v2 khác analyzer | Cutover và rollback theo version/kiểm thử |
| High-cardinality aggregation | Nhiều brand/category | Đo buckets, latency, sai số theo cấu hình |

### Một bộ dữ liệu kiểm tra tối thiểu

```json
[
  {
    "tenantId": "T-1", "productId": "P-101",
    "sku": "DT-001-Pro", "title": "Điện thoại thông minh",
    "brand": "Sao Viet", "status": "ACTIVE", "priceMinor": 20
  },
  {
    "tenantId": "T-1", "productId": "P-102",
    "sku": "DT-002", "title": "Ốp lưng điện thoại",
    "brand": "SAO VIET", "status": "ACTIVE", "priceMinor": 100
  },
  {
    "tenantId": "T-2", "productId": "P-101",
    "sku": "DT-001-Pro", "title": "Điện thoại khác",
    "brand": "Sao Viet", "status": "INACTIVE", "priceMinor": 30
  }
]
```

Đây là bộ dữ liệu **cho kiểm tra text/keyword, tenant và sort**, chưa phải tài liệu hoàn chỉnh để index vào mapping `dynamic:strict` nếu bài tập yêu cầu các field khác phải có. Các field không khai báo không được thêm tùy ý; field đã khai báo nhưng không được gửi có thể vắng tùy hợp đồng schema. Khi test aggregation normalized brand, dự kiến `Sao Viet` và `SAO VIET` được gộp nếu normalizer hoạt động đúng; không suy ra từ tên normalizer mà hãy chạy query thật.

### PASS, FAIL và INCONCLUSIVE

- **PASS:** mapping và query thực thi trên index có cấu hình thực, trả record/bucket/sort đúng oracle, không lộ tenant, hiệu năng trong ngân sách.
- **FAIL:** mất record do mapping sai, sort sai kiểu, token không đáp ứng hợp đồng, query xuyên tenant hoặc alias/indexer không đồng bộ theo quy trình.
- **INCONCLUSIVE:** thiếu dữ liệu, không đúng engine version, refresh chưa hoàn tất, fault injection không thực sự tạo partial failure hoặc không có watermark để xác định độ mới.

Không chạy reindex toàn cluster hoặc thay alias production dùng chung chỉ để demo. Thử trên index/test cluster có quyền và giới hạn tài nguyên.

## 18. Bài tập tổng hợp: search sản phẩm Java với text, keyword và đồng bộ MongoDB

Một nền tảng thương mại dùng MongoDB làm nguồn chuẩn cho Product, Redis cache giá/availability, Cassandra lưu history và Neo4j quản lý quan hệ khách–sản phẩm. Elasticsearch/OpenSearch phục vụ tìm kiếm và lọc trên read model.

API cần:

```text
GET /products/search?q=dien%20thoai&brand=Sao%20Viet&maxPrice=15000000
GET /products/by-sku/{sku}
GET /products/facets?category=mobile
```

Dữ liệu có những thuộc tính:

- `tenantId`, `productId`, `sku` phải giữ định danh chính xác theo tenant.
- `title`, `description` là nội dung tiếng Việt, có thể cần tìm kiếm có hoặc không dấu theo hợp đồng.
- `brand`, `status`, `currency` và `tags` là dữ liệu phân loại.
- `priceMinor` là số nguyên, `available` boolean, `createdAt` date.
- `variants` là một array object có `color`/`size`/`stock`; filter phải match cùng biến thể.
- MongoDB phát event versioned qua outbox; search index có thể trễ và phải có migration mapping khi đổi analyzer.

**Nhiệm vụ thực hành:**

1. Lập bảng **field → type → analyzer/normalizer → query → sort/aggregation → null policy** cho toàn bộ schema.
2. Tạo index `products-search-v1` với explicit mapping và `dynamic:strict`; giải thích chọn keyword cho IDs, text cho title, long cho price.
3. Tạo `title.exact` làm keyword subfield. Viết một `match` query title và một `term` query title.exact; chỉ ra vì sao `term` trực tiếp trên title là anti-pattern.
4. Dùng `_analyze` kiểm tra “Điện thoại thông minh”, “dien thoai”, tên thương hiệu và các trường hợp dấu/Unicode; định nghĩa chính sách tiếng Việt theo kết quả test.
5. Viết query `bool` gồm tenant filter, status filter, price range, title match và sort numeric price. Giải thích sự khác nhau giữa filter và relevance scoring.
6. Viết aggregation theo brand, đánh giá normalizer và phân biệt buckets trên keyword với tokens trên text.
7. Viết nested query tìm biến thể black + 256GB; kiểm chứng nó **không** match sản phẩm ví dụ black/128GB + white/256GB.
8. Viết Java repository dùng serializer/client đúng engine version, truyền input thành **values**, map JSON response sang DTO có type validation, giới hạn size và timeout.
9. Đề xuất chiến lược reindex v2 khi đổi brand từ text sang keyword, dùng alias read/write và event replay/version checkpoint để không mất update.
10. Lập test cho bulk partial errors, refresh lag, title quá `ignore_above`, null/array/strict mapping và truy vấn sai tenant; đo P95/P99, heap/fielddata và projection lag.

**Gợi ý đối chiếu:**

- `tenantId/productId/sku/status` là `keyword`; `title/description` là `text`; `title.exact` là keyword subfield; `priceMinor` là `long`, `available` boolean, `createdAt` date.
- `match` chạy analysis để tìm nội dung; `term` dành cho exact trên keyword. Nếu cần match phrase hoặc tìm không dấu, phải chọn analyzer/normalizer phù hợp và đo token thật.
- `terms aggregation`/sort trên brand keyword thường phù hợp hơn `text`; `doc_values` không thay thế source và `fielddata` không phải bản vá miễn phí.
- Mảng object có hai biến thể cần `nested` để giữ tính liên kết giữa các thuộc tính cùng phần tử; object thông thường có thể khớp chéo sai.
- Dynamic mapping có thể suy kiểu không mong muốn; explicit mapping và schema migrations tránh lỗi giữa producer/consumer.
- Bulk index có thể thành công từng phần; search refresh gần thời gian thực và projection từ MongoDB là bất đồng bộ. Không biến một search hit thành bằng chứng commit xuyên MongoDB/Redis/Cassandra/Neo4j.

**Điểm cần nhớ:** **mapping quyết định ngữ nghĩa truy vấn**. `text` phân tích chuỗi thành token cho full-text search, trong khi `keyword` giữ giá trị nguyên vẹn cho exact filtering, sorting và aggregations; multi-field kết hợp cả hai khi cần. Chọn analyzer/normalizer theo ngôn ngữ và business identity, xác minh bằng `_analyze` và integration tests, rồi quản lý index như một read model có version, refresh lag, reindex/alias và đối soát với nguồn dữ liệu chuẩn.

