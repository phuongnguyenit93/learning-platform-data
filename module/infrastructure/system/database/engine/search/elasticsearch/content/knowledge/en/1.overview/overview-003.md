# Tìm kiếm toàn văn, đối sánh chính xác và phân tích dữ liệu trong Elasticsearch

Elasticsearch là một công cụ tìm kiếm và phân tích dữ liệu theo mô hình tài liệu (*document*). Khi dữ liệu được lập chỉ mục, ứng dụng có thể vừa tìm các tài liệu gần với ý định người dùng, vừa lọc theo điều kiện xác định, vừa tổng hợp số liệu từ tập tài liệu phù hợp. Ba nhu cầu này liên quan với nhau nhưng dùng cách tổ chức dữ liệu và truy vấn khác nhau.

Bài học thuộc chương **Tổng quan** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phạm vi module bao gồm lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Bài này tập trung vào nền tảng để phân biệt **full-text search**, **exact matching** và **data analytics** trước khi đi sâu vào các kỹ thuật khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao trường `text` và `keyword` dẫn đến hành vi tìm kiếm khác nhau.
2. Chọn `match`, `multi_match`, `match_phrase`, `term`, `terms`, `range` và `bool.filter` theo yêu cầu thực tế.
3. Hiểu vai trò của *analyzer*, *inverted index* và điểm liên quan `_score` trong tìm kiếm toàn văn.
4. Dùng *aggregations* để đếm theo nhóm, tính chỉ số và phân tích theo thời gian.
5. Nhận biết các lỗi thường gặp khi kết hợp tìm kiếm, lọc, sắp xếp và phân tích dữ liệu.

## 2. Ba cách đặt câu hỏi trên cùng dữ liệu

Giả sử xây dựng chức năng tìm kiếm cho một trang thương mại điện tử. Một document sản phẩm có tên, mô tả, mã SKU, danh mục, giá và ngày tạo.

| Nhu cầu | Ví dụ câu hỏi | Cơ chế chính |
|---|---|---|
| Tìm kiếm toàn văn (*full-text search*) | “Sản phẩm nào liên quan đến chụp ảnh bằng điện thoại?” | Phân tích văn bản thành token; tìm và xếp hạng bằng truy vấn `match` hoặc `multi_match` |
| Đối sánh chính xác (*exact matching*) | “Sản phẩm nào có SKU là `SM-S24-256`?” | So sánh giá trị định danh đã lập chỉ mục bằng `term` trên trường `keyword` |
| Lọc theo thuộc tính | “Điện thoại nào có giá từ 10 đến 20 triệu?” | Ghép `term` với `range` trong ngữ cảnh `filter` |
| Phân tích dữ liệu (*analytics*) | “Mỗi danh mục có bao nhiêu sản phẩm, giá trung bình là bao nhiêu?” | Dùng `terms` và các metric aggregation như `avg` |

**Điểm cốt lõi:** tìm kiếm toàn văn thường trả lời “tài liệu nào *liên quan* nhất?”, đối sánh chính xác trả lời “giá trị nào *thỏa điều kiện*?”, còn aggregation trả lời “có thể *tổng hợp* điều gì từ các tài liệu?” Một yêu cầu tìm kiếm hoàn chỉnh thường phối hợp cả ba.

## 3. Elasticsearch lập chỉ mục dữ liệu như thế nào?

Một *index* chứa các document JSON; *mapping* quy định kiểu dữ liệu và cách Elasticsearch lập chỉ mục từng trường.

Với trường `text`, quy trình đơn giản hóa là:

```text
Document JSON
    |
    v
Trường text -- analyzer --> token đã chuẩn hóa
    |                         |
    |                         v
    |                  Inverted index
    |                  token -> document chứa token
    v
Trường keyword / số / ngày
    |
    +--> Cấu trúc tìm kiếm, lọc giá trị
    |
    +--> Doc values (phổ biến với keyword, số, ngày)
         phục vụ sắp xếp và aggregation
```

**Inverted index** giúp Elasticsearch tra nhanh các document chứa token thay vì duyệt tuần tự toàn bộ mô tả. Ví dụ, một token như `galaxy` có thể dẫn đến các document chứa từ đó. Trong khi đó, `doc_values` là cấu trúc lưu theo cột trên đĩa, thường dùng để sort và aggregate các trường tương thích.

*Analyzer* thường gồm các bước phân tách văn bản (*tokenizer*) và biến đổi token (*token filters*), chẳng hạn chuyển thành chữ thường. Elasticsearch thường phân tích cả dữ liệu khi lập chỉ mục và chuỗi truy vấn toàn văn lúc tìm kiếm. Vì vậy, kết quả của full-text search không tương đương với so sánh chuỗi từng ký tự.

### 3.1. Chọn kiểu trường theo ý định sử dụng

| Kiểu mapping | Dùng khi | Truy vấn hoặc thao tác thường gặp |
|---|---|---|
| `text` | Tên, nội dung, mô tả cần tìm theo từ/cụm từ | `match`, `match_phrase`, `multi_match` |
| `keyword` | SKU, mã trạng thái, slug danh mục, nhãn chuẩn hóa | `term`, `terms`, `terms aggregation`, sort |
| `long`, `integer`, `double`, `scaled_float` | Giá, số lượng, điểm số định lượng | `range`, `sum`, `avg`, `min`, `max` |
| `date` | Thời điểm tạo, cập nhật, phát sinh sự kiện | `range`, `date_histogram` |

Một trường có thể có nhiều cách lập chỉ mục nhờ *multi-fields*: `name` là `text` để tìm kiếm theo từ, còn `name.raw` là `keyword` để so sánh nguyên giá trị hoặc sắp xếp. Việc dùng `keyword` cho tìm kiếm toàn văn thường không đáp ứng được mong muốn tách từ; ngược lại, cố dùng trường `text` để aggregate hoặc tìm khớp toàn bộ chuỗi dễ gây sai kết quả hoặc tốn tài nguyên.

## 4. Dựng bộ dữ liệu thực hành

Các ví dụ dưới đây dùng cú pháp REST API có thể chạy trong Elasticsearch Dev Tools/Kibana Console. Chúng tạo một index thử nghiệm tên `products_demo` với dữ liệu giả lập.

### 4.1. Khai báo mapping

```http
PUT products_demo
{
  "settings": {
    "analysis": {
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": { "type": "text" },
      "sku": {
        "type": "keyword",
        "normalizer": "sku_lowercase"
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

Giải thích các quyết định mapping:

- `name` và `description` phục vụ truy vấn nội dung; `name.raw` giữ một giá trị `keyword` bổ sung, hữu ích khi lọc hoặc sort theo tên đầy đủ.
- `sku` dùng *normalizer* chuyển chữ hoa thành chữ thường khi đối sánh. Điều này hỗ trợ cách viết khác nhau của cùng một mã; giá trị gốc trong `_source` vẫn được lưu như đã gửi.
- `category` là một slug ổn định, thích hợp để lọc và nhóm.
- `price_vnd` dùng số nguyên biểu thị đơn vị VND, tránh sai số biểu diễn khi số tiền không cần phần thập phân.
- `created_at` là kiểu `date`, phù hợp với lọc theo khoảng và phân nhóm theo tháng.

Giới hạn `ignore_above: 256` nghĩa là giá trị `name.raw` quá dài sẽ không được lập chỉ mục vào trường con đó; `name` vẫn có thể được lập chỉ mục như `text`.

### 4.2. Thêm ba document

```http
PUT products_demo/_doc/1
{
  "name": "Điện thoại Samsung Galaxy S24",
  "description": "Điện thoại chụp ảnh đẹp, màn hình AMOLED",
  "sku": "SM-S24-256",
  "category": "dien-thoai",
  "price_vnd": 18990000,
  "created_at": "2026-01-10T08:00:00Z"
}

PUT products_demo/_doc/2
{
  "name": "Ốp lưng Samsung Galaxy S24",
  "description": "Ốp lưng chống sốc cho Galaxy S24",
  "sku": "CASE-S24-BLK",
  "category": "phu-kien",
  "price_vnd": 250000,
  "created_at": "2026-01-20T08:00:00Z"
}

PUT products_demo/_doc/3
{
  "name": "Điện thoại Xiaomi 14",
  "description": "Điện thoại chụp ảnh sắc nét, màn hình OLED",
  "sku": "XM-14-256",
  "category": "dien-thoai",
  "price_vnd": 14990000,
  "created_at": "2026-02-01T08:00:00Z"
}

POST products_demo/_refresh
```

Lệnh `_refresh` cuối cùng giúp các document mới có thể được tìm kiếm ngay trong bài thực hành. Trong ứng dụng thật, Elasticsearch hoạt động theo cơ chế tìm kiếm gần thời gian thực (*near real-time*): tài liệu vừa ghi thành công có thể cần chờ refresh trước khi xuất hiện trong kết quả tìm kiếm; không nên buộc refresh sau mỗi lần ghi vì làm tăng chi phí.

## 5. Tìm kiếm toàn văn: từ ý định đến mức độ liên quan

### 5.1. `match`: tìm theo nội dung đã phân tích

```http
GET products_demo/_search
{
  "query": {
    "match": {
      "description": {
        "query": "chụp ảnh",
        "operator": "and"
      }
    }
  }
}
```

Truy vấn này tìm các mô tả có liên quan đến cả hai token của cụm “chụp ảnh” sau khi analyzer xử lý. Trong bộ dữ liệu thử, sản phẩm 1 và 3 phù hợp, còn ốp lưng không có nội dung tương ứng.

Khi `operator` là `or` (mặc định với `match`), chỉ cần khớp một trong các token cũng có thể được xem xét. Khi là `and`, các token sau phân tích đều phải khớp; đây vẫn là điều kiện dựa trên token, **không có nghĩa chuỗi nguồn phải giống hệt câu truy vấn**.

### 5.2. `multi_match`: tìm trên nhiều trường

```http
GET products_demo/_search
{
  "query": {
    "multi_match": {
      "query": "galaxy s24",
      "fields": ["name^3", "description"],
      "type": "best_fields"
    }
  }
}
```

Toán tử `^3` tăng trọng số trường `name` so với `description` khi tính điểm; `best_fields` ưu tiên điểm từ trường khớp tốt nhất theo cách kết hợp điểm của loại truy vấn này. Phù hợp với màn hình tìm kiếm chung khi tên sản phẩm thường có giá trị hơn mô tả.

### 5.3. `match_phrase`: tìm cụm từ theo vị trí token

```http
GET products_demo/_search
{
  "query": {
    "match_phrase": {
      "name": "galaxy s24"
    }
  }
}
```

Truy vấn tìm chuỗi token theo đúng thứ tự và vị trí tương ứng sau phân tích; trong ví dụ, hai sản phẩm Samsung đều có cụm “Galaxy S24”. Có thể dùng `slop` để cho phép khoảng cách hoặc mức xê dịch vị trí, nhưng mặc định chặt hơn so với `match`.

**Phân biệt quan trọng:** `match_phrase` là khớp *cụm token*, không phải so sánh chính xác từng ký tự của toàn bộ tên. Muốn so sánh nguyên giá trị tên, cần trường `name.raw` hoặc một trường `keyword` phù hợp.

### 5.4. Analyzer tác động đến khả năng tìm tiếng Việt

Có thể quan sát token bằng API:

```http
GET products_demo/_analyze
{
  "field": "name",
  "text": "Điện thoại Samsung Galaxy S24"
}
```

Kết quả có các token cùng thông tin về vị trí và độ lệch ký tự; token cụ thể phụ thuộc analyzer đang cấu hình cho `name`. Trong mapping mẫu, không khai báo analyzer riêng nên trường `text` sử dụng analyzer mặc định của Elasticsearch.

Với tiếng Việt, việc tách token theo khoảng trắng không luôn phản ánh đầy đủ ranh giới từ ghép như “điện thoại” hoặc “công nghệ thông tin”. Nếu hệ thống cần phân tích ngôn ngữ sâu hơn, hãy kiểm tra kết quả `_analyze` và đánh giá một pipeline phân tách, chuẩn hóa, từ đồng nghĩa hoặc tokenizer tiếng Việt phù hợp. Không mặc định coi việc loại dấu hoặc chuyển chữ thường là tương đương hiểu ngữ nghĩa; ví dụ “ma”, “má” và “mã” có thể mang nghĩa khác nhau.

## 6. Đối sánh chính xác và lọc theo cấu trúc

### 6.1. `term` trên `keyword`

```http
GET products_demo/_search
{
  "query": {
    "term": {
      "sku": "sm-s24-256"
    }
  }
}
```

Vì trường `sku` có normalizer chuyển sang chữ thường, truy vấn trên khớp document 1 dù trong `_source` mã được ghi bằng chữ hoa. `term` là truy vấn cấp term: chuỗi đầu vào không được phân tích thành nhiều từ theo cách của `match`; quy tắc chuẩn hóa của trường `keyword` vẫn được áp dụng khi phù hợp.

Tìm theo danh mục:

```http
GET products_demo/_search
{
  "query": {
    "term": {
      "category": "dien-thoai"
    }
  }
}
```

Truy vấn trả về sản phẩm 1 và 3. Để chấp nhận một trong nhiều giá trị định danh, dùng `terms`:

```http
GET products_demo/_search
{
  "query": {
    "terms": {
      "category": ["dien-thoai", "phu-kien"]
    }
  }
}
```

Không dùng `term` trên `description` để tìm nguyên câu “Điện thoại chụp ảnh đẹp” vì `description` được phân tích thành các token; nguyên câu có thể không tồn tại dưới dạng một term. Tương tự, `term` trên `name.raw` sẽ xét giá trị tên đầy đủ, với sự phân biệt chữ hoa, chữ thường và dấu theo cấu hình hiện tại.

### 6.2. `range` trên số và ngày

```http
GET products_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lte": 20000000
      }
    }
  }
}
```

`gte` nghĩa là lớn hơn hoặc bằng, `lte` nghĩa là nhỏ hơn hoặc bằng. Dữ liệu thử trả về sản phẩm 1 và 3. Với trường `date`, `range` dùng nguyên tắc tương tự nhưng so sánh thời điểm.

### 6.3. `bool`: kết hợp độ liên quan với các điều kiện bắt buộc

Một tình huống điển hình: người dùng tìm “chụp ảnh”, chỉ chọn danh mục điện thoại và khoảng giá từ 10 đến 20 triệu.

```http
GET products_demo/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "chụp ảnh"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "dien-thoai"
          }
        },
        {
          "range": {
            "price_vnd": {
              "gte": 10000000,
              "lte": 20000000
            }
          }
        }
      ]
    }
  }
}
```

- `must` yêu cầu truy vấn con khớp và thường đóng góp vào điểm `_score` nếu truy vấn con có tính điểm.
- `filter` yêu cầu điều kiện đúng/sai và **không trực tiếp đóng góp vào `_score`**. Đây là vị trí phù hợp cho danh mục, khoảng giá, trạng thái và điều kiện truy cập; một số bộ lọc có thể được Elasticsearch tận dụng cache.
- `should` diễn tả điều kiện nên khớp để tăng điểm, hoặc điều kiện tối thiểu nếu cấu hình `minimum_should_match`; không nên mặc nhiên hiểu mọi `should` đều bắt buộc.
- `must_not` loại trừ document phù hợp điều kiện.

Việc đặt cùng một điều kiện trong `must` hay `filter` có thể làm thay đổi cách tính điểm và cách thực thi. Với giới hạn cứng như “chỉ sản phẩm đang bán”, nên ưu tiên `filter` khi không cần tính mức độ liên quan cho điều kiện đó.

## 7. Relevance scoring: vì sao một kết quả xuất hiện trước?

Khi chạy truy vấn toàn văn trong ngữ cảnh tính điểm, Elasticsearch sử dụng mô hình độ liên quan, thường là **BM25** cho trường `text`. Kết quả chứa `_score`; điểm này dùng để so sánh mức độ phù hợp *trong ngữ cảnh của một truy vấn*, không phải tỷ lệ phần trăm chính xác.

Những yếu tố thường ảnh hưởng đến điểm gồm:

- **Mức độ xuất hiện của term** trong trường (*term frequency*).
- **Mức độ phổ biến của term** trong tập document (*inverse document frequency*): từ hiếm thường cung cấp tín hiệu phân biệt cao hơn.
- **Độ dài trường** và cách chuẩn hóa độ dài.
- **Boost** do ứng dụng cấu hình, chẳng hạn ưu tiên `name^3`.
- **Kiểu truy vấn và cấu trúc kết hợp** trong `bool`.

Ví dụ, tìm “Galaxy S24” có thể ưu tiên tài liệu chứa cụm này trong tên hơn một tài liệu chỉ nhắc thoáng qua ở mô tả, đặc biệt khi tên được boost. Tuy nhiên, **không nên đoán thứ tự hoặc giá trị `_score` cố định** vì chúng còn phụ thuộc analyzer, tập dữ liệu, số lượng document, mapping và cách thực thi.

Nếu yêu cầu là “giá tăng dần” thay vì “liên quan nhất”, ứng dụng có thể sort theo trường số:

```http
GET products_demo/_search
{
  "query": {
    "term": {
      "category": "dien-thoai"
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Khi chỉ có bộ lọc và sort theo giá, điểm liên quan không còn là tín hiệu xếp hạng quan trọng. Khi phối hợp cả hai, có thể sắp xếp theo `_score` trước rồi dùng giá hoặc một định danh ổn định làm tiêu chí phụ.

## 8. Aggregations: phân tích từ chính tập document

Tìm kiếm trả về các document phù hợp (*hits*); **aggregation** trả về các nhóm (*buckets*) và số liệu (*metrics*) được tính từ các document đáp ứng truy vấn. Elasticsearch cho phép lồng metric aggregation vào bucket aggregation.

### 8.1. Đếm theo danh mục và tính giá trung bình

```http
GET products_demo/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        },
        "highest_price": {
          "max": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
```

Với ba document mẫu, kết quả về mặt ý nghĩa là:

| Bucket `category` | `doc_count` | `average_price.value` | `highest_price.value` |
|---|---:|---:|---:|
| `dien-thoai` | 2 | 16.990.000 | 18.990.000 |
| `phu-kien` | 1 | 250.000 | 250.000 |

`size: 0` ở cấp truy vấn có nghĩa không cần đưa danh sách hit vào phản hồi; nó **không tắt aggregation**. Ngược lại, `size: 10` bên trong `terms` giới hạn số bucket được trả về. Với dữ liệu có nhiều danh mục, `terms` mặc định không nhất thiết trả về toàn bộ giá trị duy nhất; cần lưu ý giới hạn bucket và tính chất phân tán khi diễn giải `doc_count`.

Các metric thường gặp:

| Aggregation | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| `sum` | Tổng | Tổng giá trị đã lập chỉ mục |
| `avg` | Trung bình | Giá trung bình theo danh mục |
| `min` / `max` | Giá trị nhỏ nhất/lớn nhất | Khoảng giá |
| `stats` | Tập chỉ số count, min, max, avg, sum | Bảng thống kê tổng hợp |
| `cardinality` | Ước lượng số giá trị phân biệt | Số SKU hoặc khách hàng duy nhất; kết quả có thể xấp xỉ |

Lưu ý: phép `avg` trên `price_vnd` phản ánh **giá trung bình của các document** hiện có, không tự suy ra doanh thu, số lượng bán hay giá trị giao dịch. Ý nghĩa kinh doanh phụ thuộc mô hình dữ liệu đầu vào.

### 8.2. Phân tích theo thời gian

```http
GET products_demo/_search
{
  "size": 0,
  "aggs": {
    "products_by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month"
      }
    }
  }
}
```

Với dữ liệu mẫu, tháng 01/2026 có 2 document và tháng 02/2026 có 1 document. `date_histogram` phù hợp khi cần lập biểu đồ theo ngày, tuần, tháng hoặc năm. Hãy cân nhắc múi giờ và ranh giới các kỳ khi tổng hợp dữ liệu thực tế; mốc thời gian trong ví dụ được ghi theo UTC (ký tự `Z`).

### 8.3. Kết hợp query với aggregation

```http
GET products_demo/_search
{
  "size": 0,
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000
      }
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Vì `query` lọc các document có giá từ 10 triệu, cả hai aggregation chỉ tính trên sản phẩm 1 và 3. Bucket còn `dien-thoai` với 2 document; giá trung bình là 16.990.000 VND. Điều này minh họa quy tắc quan trọng: **aggregation thường hoạt động trên tập document được query chọn**, trừ khi dùng cơ chế như `global` aggregation để thay đổi phạm vi.

### 8.4. Facet: hiển thị bộ lọc trong giao diện tìm kiếm

Trên trang kết quả, ứng dụng thường muốn hiển thị “Điện thoại (1), Phụ kiện (1)” cho những sản phẩm khớp từ khóa “Samsung”, nhưng danh sách hit chỉ hiển thị danh mục mà người dùng đã chọn. `post_filter` hỗ trợ tình huống này:

```http
GET products_demo/_search
{
  "query": {
    "match": {
      "name": "samsung"
    }
  },
  "aggs": {
    "available_categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  },
  "post_filter": {
    "term": {
      "category": "dien-thoai"
    }
  }
}
```

Ở đây, `query` xác định phạm vi cho aggregation, còn `post_filter` tiếp tục lọc **hits** sau khi tính aggregation. Vì vậy, bucket vẫn phản ánh cả hai danh mục khớp “Samsung”, trong khi hits chỉ còn sản phẩm điện thoại Samsung. Cần chủ động thiết kế phạm vi facet để không khiến người dùng hiểu nhầm con số.

## 9. Thiết kế truy vấn theo tình huống

| Yêu cầu của người dùng | Cách triển khai thích hợp | Điều cần tránh |
|---|---|---|
“Tìm sản phẩm mô tả khả năng chụp ảnh” | `match` trên `description` | `term` với nguyên câu trên `text` |
“Tìm tên hoặc mô tả có Galaxy S24” | `multi_match`, boost tên nếu cần | Đòi mọi trường đều phải khớp |
“Tìm đúng cụm từ Galaxy S24” | `match_phrase` trên `name` | Coi đây là đối sánh byte-to-byte |
“Lấy đúng SKU SM-S24-256” | `term` trên `sku` kiểu `keyword` | `match` trên mã định danh |
“Chỉ điện thoại từ 10 đến 20 triệu” | `bool.filter` + `term` + `range` | Dùng score để thể hiện điều kiện giá |
“Đếm sản phẩm mỗi danh mục” | `terms aggregation` trên `category` | Aggregate trực tiếp trên `text` |
“Xem biến động số document theo tháng” | `date_histogram` trên `created_at` | Nhóm trực tiếp trên chuỗi ngày không chuẩn |
“Bộ lọc danh mục không mất các facet khác” | Kết hợp `query`, `aggs`, `post_filter` theo mục đích | Áp một bộ lọc toàn cục mà không xét phạm vi facet |

Một nguyên tắc thiết kế tốt là xác định trước ba lớp yêu cầu: **điều kiện cần đúng**, **tín hiệu nên tăng độ liên quan**, và **số liệu cần tổng hợp**. Sau đó ánh xạ chúng lần lượt vào filter, scoring query và aggregation.

## 10. Các sai lầm phổ biến và hướng xử lý

**1. Dùng `term` để tìm câu trên trường `text`.** Vì văn bản đã được analyzer tách token, nguyên câu thường không phải một term duy nhất. Hãy dùng `match`/`match_phrase`, hoặc lập thêm `keyword` nếu thật sự cần khớp toàn chuỗi.

**2. Dùng `match` để kiểm tra định danh chính xác.** Trường định danh cần ổn định và thường không nên tách từ. Hãy dùng `keyword` kết hợp `term`, quy định rõ chính sách chữ hoa/chữ thường qua normalizer nếu cần.

**3. Aggregate/sort trực tiếp trên `text`.** Trường `text` thông thường không có `doc_values`; bật `fielddata` có thể tốn bộ nhớ. Hãy dùng trường `keyword` hoặc multi-field như `name.raw`.

**4. Nghĩ mọi kết quả khớp đều có cùng ý nghĩa.** Full-text search trả về mức độ liên quan; `_score` phụ thuộc nội dung và truy vấn. Nếu muốn một phép kiểm tra đúng/sai, hãy dùng điều kiện lọc phù hợp.

**5. Đọc sai số liệu tổng hợp.** Aggregation trên tập đã lọc trả lời một câu hỏi khác aggregation trên toàn bộ index. Luôn xác định rõ phạm vi tài liệu, đơn vị số liệu, kỳ thời gian và việc giá trị `cardinality` có thể xấp xỉ.

**6. Giả định vừa ghi là tìm thấy ngay.** Elasticsearch gần thời gian thực; cần hiểu chu kỳ refresh. Trong bài tập có thể gọi `_refresh`, còn môi trường vận hành nên chọn chính sách refresh phù hợp.

**7. Bỏ qua kích thước và đặc tính của tập dữ liệu.** `terms` có `size` và giới hạn bucket; với số nhóm rất lớn và cần duyệt đầy đủ, xem xét `composite aggregation`. Với phân trang sâu, nên tìm hiểu `search_after` và *point in time (PIT)* thay cho tăng `from`/`size` quá cao. Tránh truy vấn wildcard/regexp quá rộng khi chưa đo lường.

**8. Dùng số hit như số lượng tuyệt đối mà không kiểm tra.** Phản hồi `hits.total` có cả `value` và `relation`; khi `relation` là `gte`, số đó là ngưỡng dưới. Nếu cần đếm chính xác một cách có chủ ý, cân nhắc `track_total_hits: true` và chi phí đi kèm.

**9. Kỳ vọng analyzer mặc định xử lý mọi đặc thù tiếng Việt.** Hãy thử với từ ghép, dấu, tên riêng và lỗi gõ thực tế; đánh giá bằng bộ truy vấn kiểm thử, sau đó mới quyết định custom analyzer, synonym hoặc phương án tìm kiếm khác.

## 11. Bài tập tự thực hành

1. **Thay đổi toán tử:** chạy `match` trên `description` với `operator: "or"` rồi đổi sang `"and"`. So sánh tập kết quả sau khi thay đổi từ khóa; giải thích sự khác nhau dựa trên token.
2. **Kiểm tra exact match:** tìm `sku` bằng chữ hoa và chữ thường, rồi so sánh với truy vấn `term` trên `name.raw` có khác biệt chữ hoa. Giải thích vai trò của `normalizer`.
3. **Kết hợp lọc và điểm:** tìm từ khóa “galaxy” trên tên, lọc `category = "dien-thoai"`, sau đó bỏ bộ lọc. Quan sát số hit và `_score`.
4. **Đổi phạm vi thống kê:** tính trung bình `price_vnd` của toàn bộ index rồi chỉ của danh mục `dien-thoai`. Giải thích vì sao hai số khác nhau.
5. **Xây dựng facet:** tìm “samsung”, hiển thị bucket theo danh mục, chọn danh mục điện thoại bằng `post_filter` và kiểm tra vì sao bucket vẫn có phụ kiện.

### Câu hỏi tự kiểm tra

- Tại sao `text` hỗ trợ tìm theo từ nhưng không phải lựa chọn mặc định để aggregate theo giá trị đầy đủ?
- Khi nào `match_phrase` vẫn không được xem là “đối sánh chính xác”?
- Vì sao điều kiện danh mục nên đặt trong `bool.filter` khi mục tiêu chỉ là giới hạn kết quả?
- Nếu truy vấn `query` chỉ chọn sản phẩm đắt hơn 10 triệu, aggregation trên `category` sẽ nhìn thấy những tài liệu nào?
- Điểm khác nhau giữa `_score` và `doc_count` là gì?

## 12. Kết nối với các chủ đề tiếp theo

Từ ba khả năng nền tảng này, có thể tiếp tục học cách lựa chọn analyzer và multi-field trong **mapping**, tối ưu biểu thức **Query DSL**, giải thích và điều chỉnh **BM25/relevance**, thiết kế dashboard bằng **aggregations**, mở rộng sang **vector search** khi cần tìm theo ngữ nghĩa, và kiểm tra độ trễ khi phân bố dữ liệu trên **shard**. Các ứng dụng Java hoặc Spring Data Elasticsearch cuối cùng vẫn cần quyết định cùng một vấn đề: trường nào được lập chỉ mục theo cách nào, truy vấn nào dùng để tìm, điều kiện nào để lọc, và số liệu nào cần tổng hợp.

Thông điệp thực hành cần ghi nhớ: **chọn mapping theo mục đích của từng trường; dùng full-text query để đánh giá liên quan, term/range filter để kiểm tra điều kiện, và aggregation để trả lời câu hỏi thống kê trên tập dữ liệu đã xác định.**
