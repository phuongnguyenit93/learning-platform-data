# Kiểm thử script trước khi dùng trong cập nhật hoặc xếp hạng

## 1. Vì sao cần kiểm thử Painless trước khi chạy?

Elasticsearch dùng Painless cho nhiều tác vụ: cập nhật document, tính runtime field, lọc kết quả và tùy chỉnh điểm relevance. Một script ngắn có thể ảnh hưởng đến hàng nghìn document hoặc làm thay đổi thứ hạng của toàn bộ kết quả tìm kiếm.

Ví dụ một script cập nhật giá có thể nhân nhầm tỷ lệ giảm giá; script tính điểm có thể chia cho 0 hoặc trả về số âm; script đọc field không tồn tại có thể gây lỗi khi chạy trên một số document. Những lỗi này thường chỉ xuất hiện khi dữ liệu thật có giá trị thiếu, kiểu dữ liệu khác dự kiến hoặc nhiều giá trị trong cùng field.

Elasticsearch cung cấp **Painless execute API** để chạy thử script trong một số context với dữ liệu mẫu. Với script cập nhật, cần kiểm thử thêm trên index thử nghiệm vì execute API không cung cấp update context. Với script xếp hạng, có thể kiểm tra bằng score context rồi chạy truy vấn tìm kiếm thực tế trên dữ liệu đại diện.

Bài học thuộc chương **Script và trường tính toán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Bài này tập trung vào quy trình kiểm thử Painless trước khi dùng trong thao tác cập nhật hoặc xếp hạng.

Sau bài học, bạn có thể phân biệt các Painless context, dùng `_scripts/painless/_execute` để kiểm tra logic và script score, kiểm thử update trên index cách ly, xác minh kết quả và triển khai thay đổi theo từng bước có thể kiểm soát.

## 2. Painless context quyết định script được phép làm gì

Painless không chạy với cùng một tập biến trong mọi thao tác. **Context** xác định:

- Những biến script được phép truy cập.
- Dữ liệu document được cung cấp theo cách nào.
- Script có thể đọc hay sửa dữ liệu.
- Kiểu kết quả mà script phải trả về.

Ví dụ:

| Context | Biến thường dùng | Kết quả hoặc tác động |
|---|---|---|
| `painless_test` | `params` | Trả về giá trị biểu thức; kết quả được chuyển thành chuỗi. |
| `filter` | `doc`, `params` | Trả về boolean để quyết định document có khớp hay không. |
| `score` | `doc`, `params`, `_score` | Trả về điểm số dạng double. |
| Runtime field | `doc`, `params`, `emit()` | Phát ra một hoặc nhiều giá trị của field tính toán. |
| `update` | `ctx`, `params` | Thay đổi `ctx._source` hoặc chọn thao tác qua `ctx.op`. |
| `ingest` | `ctx`, `params` | Thay đổi document trong pipeline ingest. |

Không thể lấy script của update context rồi dán nguyên xi vào score context. Ví dụ `ctx._source.price` hợp lệ trong update context, nhưng score context dùng `doc['price']` để đọc giá trị qua doc values.

Trước khi kiểm thử, hãy xác định script sẽ được gọi từ API hoặc tính năng nào. Nếu script dùng sai context, kết quả kiểm thử có thể không phản ánh hành vi lúc chạy thật.

## 3. Quy trình kiểm thử theo mức độ rủi ro

Một quy trình thực tế nên tăng dần mức độ gần với production:

1. **Kiểm tra biểu thức độc lập**: truyền các giá trị qua `params` và xác minh kết quả.
2. **Kiểm tra context có document**: dùng `filter`, `score` hoặc runtime field context cùng document mẫu.
3. **Kiểm thử tích hợp**: chạy script cập nhật trên index thử nghiệm có mapping và dữ liệu gần với thực tế.
4. **Kiểm tra truy vấn thật**: đo kết quả, thứ hạng và thời gian phản hồi trên tập dữ liệu đại diện.
5. **Triển khai có kiểm soát**: giới hạn phạm vi, theo dõi lỗi và xác minh kết quả sau khi chạy.

```mermaid
flowchart TD
    A["Xác định context và mục tiêu"] --> B["Kiểm tra logic với params"]
    B --> C["Kiểm tra document/context"]
    C --> D{"Script có ghi dữ liệu?"}
    D -->|Không, chỉ đọc hoặc tính điểm| E["Chạy query trên dữ liệu thử"]
    D -->|Có, update document| F["Chạy trên index cách ly"]
    E --> G["Đánh giá kết quả và hiệu năng"]
    F --> G
    G --> H["Triển khai giới hạn và xác minh"]
```

Mỗi giai đoạn cần có dữ liệu đầu vào, kết quả mong đợi và tiêu chí dừng. Một script chạy không báo lỗi chưa chắc đã đúng nghiệp vụ.

## 4. Painless execute API

Endpoint dùng để chạy thử Painless:

```http
POST /_scripts/painless/_execute
```

API nhận script, context và dữ liệu thiết lập context nếu cần. Nó chạy script trong môi trường thực thi cô lập để trả kết quả. Với filter, score và runtime field context, có thể truyền một document mẫu cùng index có mapping tương thích.

API này hữu ích khi cần kiểm tra cú pháp hoặc logic mà không phải ghi document lên index thật. Tuy nhiên, tài liệu API hiện hành đánh dấu Painless execute API là technical preview/experimental. Hãy kiểm tra trạng thái của đúng phiên bản Elasticsearch đang dùng và không phụ thuộc API preview như một giao diện ổn định bắt buộc cho quy trình production.

Các context được API hỗ trợ gồm:

- `painless_test`: context mặc định, chỉ có `params`.
- `filter`: chạy như script query.
- `score`: chạy như script_score.
- Các context runtime field như `boolean_field`, `date_field`, `double_field`, `geo_point_field`, `ip_field`, `keyword_field`, `long_field` và `composite_field`.

Danh sách context có thể thay đổi theo phiên bản. Đọc API reference đúng phiên bản trước khi dùng.

## 5. Kiểm tra biểu thức độc lập bằng painless_test

Context mặc định là `painless_test`. Nó chỉ cung cấp `params`, nên phù hợp với các phép tính không cần truy cập document.

Ví dụ tính giá sau giảm:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "params.price * (1.0 - params.discount)",
    "params": {
      "price": 250000.0,
      "discount": 0.12
    }
  }
}
```

Kết quả mong đợi:

```json
{
  "result": "220000.0"
}
```

Trong `painless_test`, kết quả được chuyển thành chuỗi. Đừng so sánh kiểu dữ liệu của response này với kiểu trả về của filter context hoặc score context.

Có thể kiểm tra các trường hợp biên bằng cách thay đổi params:

| Trường hợp | Input | Kết quả cần xác minh |
|---|---|---|
| Không giảm giá | `discount = 0` | Giá sau giảm bằng giá gốc. |
| Giảm toàn bộ | `discount = 1` | Giá bằng 0 nếu nghiệp vụ cho phép. |
| Giảm vượt mức | `discount > 1` | Phải bị từ chối hoặc được xử lý theo quy tắc nghiệp vụ. |
| Giá âm | `price < 0` | Phải bị từ chối nếu giá âm không hợp lệ. |
| Giá rất lớn | Giá gần giới hạn kiểu dữ liệu | Kiểm tra overflow hoặc sai số số thực. |

Không chỉ thử một ví dụ “đẹp”. Hãy thử cả dữ liệu sai, thiếu và ở biên.

## 6. Kiểm tra filter script với document mẫu

Chuẩn bị một index có mapping cho các field được dùng ở các ví dụ filter, runtime field và score:

```http
PUT /products-test
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "stock": { "type": "integer" },
      "price": { "type": "double" },
      "popularity": { "type": "integer" }
    }
  }
}

PUT /products-test/_doc/product-001?refresh=wait_for
{
  "title": "Máy lọc không khí cho phòng ngủ",
  "stock": 12,
  "price": 100.0,
  "popularity": 8
}
```

Index này là môi trường thử nghiệm cho các ví dụ tiếp theo. 

Khi script đọc field của document, chọn `filter` context. API cần:

- `context: "filter"`.
- `context_setup.index`: index có mapping tương thích.
- `context_setup.document`: document mẫu tạm thời dùng cho lần chạy script.
- `params`: các tham số nghiệp vụ.

Ví dụ kiểm tra tồn kho có đủ để nhận đơn hay không:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "doc['stock'].size() != 0 && doc['stock'].value >= params.min_stock",
    "params": {
      "min_stock": 5
    }
  },
  "context": "filter",
  "context_setup": {
    "index": "products-test",
    "document": {
      "stock": 12
    }
  }
}
```

Kết quả mong đợi:

```json
{
  "result": true
}
```

Script kiểm tra field có giá trị trước khi đọc `value`. Nếu field không tồn tại hoặc không có doc value, biểu thức trả về false thay vì truy cập một giá trị rỗng.

Index trong `context_setup` phải tồn tại và có mapping tương thích với document mẫu. Document được cung cấp chỉ được index tạm trong bộ nhớ cho lần thực thi, không được ghi thành document thật trong index.

## 7. Kiểm thử runtime field bằng emit

Runtime field script phát giá trị qua hàm `emit()`. Kiểu dữ liệu của runtime field quyết định chữ ký của emit.

Ví dụ tạo giá sau thuế dưới dạng double:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "if (doc['price'].size() != 0) { emit(doc['price'].value * (1.0 + params.tax_rate)); }",
    "params": {
      "tax_rate": 0.08
    }
  },
  "context": "double_field",
  "context_setup": {
    "index": "products-test",
    "document": {
      "price": 100.0
    }
  }
}
```

Kết quả là danh sách giá trị double được phát ra. Nếu không có giá trị đầu vào, script không gọi `emit`.

Các nguyên tắc:

- `emit(null)` không hợp lệ.
- Script có thể gọi `emit` nhiều lần để phát nhiều giá trị.
- Runtime field context phải khớp kiểu field khai báo.
- Thứ tự kết quả trong các field context không được bảo đảm.

Hãy thử cả document thiếu field và document có nhiều giá trị để xác nhận logic xử lý đúng.

## 8. Kiểm thử script_score bằng score context

Score context mô phỏng script chạy trong `script_score`. Script có thể đọc `doc`, `params` và `_score`. Giá trị trả về phải là điểm số hợp lệ.

Ví dụ tính điểm từ mức phổ biến của sản phẩm:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "doc['popularity'].size() == 0 ? 0.0 : doc['popularity'].value / params.max_popularity",
    "params": {
      "max_popularity": 10.0
    }
  },
  "context": "score",
  "context_setup": {
    "index": "products-test",
    "document": {
      "popularity": 8
    }
  }
}
```

Kết quả mong đợi:

```json
{
  "result": 0.8
}
```

Đây là điểm thành phần từ field popularity. Khi chạy search thật, script có thể kết hợp với `_score` từ query con:

```painless
double baseScore = _score;
double popularity = doc['popularity'].size() == 0
  ? 0.0
  : doc['popularity'].value;
return baseScore * (1.0 + popularity / params.max_popularity);
```

Không được giả định rằng score context có cùng biến với update context. `ctx._source` không phải cách đọc field trong script_score; dùng `doc['field']`.

## 9. Kiểm tra các điều kiện điểm số hợp lệ

Điểm cuối cùng của `script_score` không được âm. Các phép tính có thể tạo giá trị không hợp lệ:

- Chia cho 0.
- `Math.log(0)` hoặc log của số âm.
- Phép tính tạo `NaN`.
- Tràn số tạo vô cực.
- Dữ liệu thiếu làm phép tính nhận giá trị không mong muốn.

Ví dụ không an toàn:

```painless
return Math.log(doc['price'].value) * doc['rating'].value;
```

Nếu `price` bằng 0, `Math.log(0)` trả về âm vô cực. Nếu giá âm, kết quả là NaN. Cả hai đều có thể làm script score lỗi hoặc trả điểm không hợp lệ.

Phiên bản có kiểm tra:

```painless
if (doc['price'].size() == 0 || doc['rating'].size() == 0) {
  return 0.0;
}

double price = doc['price'].value;
double rating = doc['rating'].value;

if (price <= 0.0 || rating < 0.0) {
  return 0.0;
}

double score = Math.log1p(price) * rating;
if (Double.isNaN(score) || Double.isInfinite(score)) {
  return 0.0;
}
return Math.max(0.0, score);
```

Chọn fallback như 0.0 phải phù hợp nghiệp vụ. Có trường hợp dữ liệu thiếu cần loại document bằng filter thay vì cho điểm 0. Hãy quyết định rõ trước khi triển khai.

## 10. Chạy script_score trên truy vấn thật

Sau khi script vượt qua score context, chạy trên index thử nghiệm để kiểm tra tương tác với query, mapping và tập document.

```http
GET /products-test/_search
{
  "explain": true,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "status": "active"
              }
            }
          ],
          "must": [
            {
              "match": {
                "title": "máy lọc không khí"
              }
            }
          ]
        }
      },
      "script": {
        "source": "double popularity = doc['popularity'].size() == 0 ? 0.0 : doc['popularity'].value; return _score * (1.0 + popularity / params.max_popularity);",
        "params": {
          "max_popularity": 10.0
        }
      }
    }
  }
}
```

`explain: true` giúp đọc giải thích điểm số của kết quả. Dùng nó khi chẩn đoán trên tập nhỏ; không nên bật tùy tiện cho mọi truy vấn production vì response có thể lớn và việc tính giải thích làm tăng chi phí.

Script score được tính cho các document do query con trả về. Vì vậy, hãy thu hẹp tập ứng viên bằng filter/query trước khi chạy phép tính tốn kém.

## 11. Kiểm thử update context cần một bước riêng

Painless execute API hiện liệt kê các context như `painless_test`, `filter`, `score` và runtime field contexts. Nó không cung cấp `update` context để mô phỏng trực tiếp thao tác sửa `ctx._source`.

Vì vậy, kiểm tra công thức trong `painless_test` chỉ xác nhận phần tính toán thuần. Nó không xác nhận rằng:

- Field nguồn tồn tại trong `ctx._source`.
- Kiểu dữ liệu thực tế có thể chuyển đổi đúng.
- `ctx.op` được thiết lập đúng.
- Update script tương tác đúng với mapping, version và document thực tế.

Để kiểm thử update, hãy dùng một index cách ly có mapping tương thích và dữ liệu đại diện. Chạy đúng API update trên index đó, sau đó đọc document để xác minh thay đổi.

## 12. Tạo index thử nghiệm cho update

Tạo index riêng để không tác động dữ liệu ứng dụng:

```http
PUT /orders-script-test
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "discounted_price": {
        "type": "double"
      },
      "discount_applied": {
        "type": "boolean"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

Index document mẫu:

```http
PUT /orders-script-test/_doc/order-001?refresh=wait_for
{
  "order_id": "order-001",
  "price": 250000.0,
  "discount_applied": false,
  "status": "pending"
}
```

Đọc lại dữ liệu trước khi cập nhật:

```http
GET /orders-script-test/_doc/order-001
```

Xác nhận document có giá trị đầu vào như mong đợi. Nếu script phụ thuộc field khác, bổ sung field đó vào mapping và document mẫu để kiểm thử.

## 13. Thực thi update script trên index thử nghiệm

Ví dụ áp dụng giảm giá 10% và thêm cờ xác nhận:

```http
POST /orders-script-test/_update/order-001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": """
      if (ctx._source.containsKey('price') == false || ctx._source.price == null) {
        ctx.op = 'none';
      } else {
        ctx._source.discounted_price =
          ctx._source.price * (1.0 - params.discount_rate);
        ctx._source.discount_applied = true;
      }
    """,
    "params": {
      "discount_rate": 0.10
    }
  }
}
```

Đọc lại document:

```http
GET /orders-script-test/_doc/order-001
```

Kết quả mong đợi:

- `discounted_price` bằng 225000.0.
- `discount_applied` bằng true.
- `price` vẫn giữ nguyên 250000.0.
- `status` vẫn là pending.

Script dùng `ctx._source` vì đây là update context. Nếu không có `price`, script đặt `ctx.op = 'none'` để bỏ qua thao tác cập nhật document đơn lẻ. Hãy kiểm tra cả nhánh có dữ liệu và nhánh thiếu dữ liệu.

## 14. Kiểm tra noop, delete và upsert

Trong update context, `ctx.op` quyết định hành động:

| Giá trị | Ý nghĩa |
|---|---|
| `index` | Hành vi mặc định: ghi document sau khi script xử lý. |
| `none` | Không thực hiện thao tác trong Update API. |
| `delete` | Xóa document hiện tại. |

Với Update by Query, các thao tác được hỗ trợ là `index`, `noop` và `delete`. Không giả định mọi giá trị `ctx.op` có cùng semantics ở mọi API.

Nếu dùng upsert, kiểm tra riêng các trường hợp document đã tồn tại và chưa tồn tại. `scripted_upsert` quyết định script có chạy khi document chưa tồn tại hay không. Đừng đưa logic upsert vào production khi chưa thử cả hai nhánh.

Một script cập nhật tốt phải có hành vi xác định khi dữ liệu thiếu hoặc đã ở trạng thái đích. Điều này giúp tránh update lặp không cần thiết.

## 15. Kiểm tra update_by_query trước khi chạy hàng loạt

`_update_by_query` áp dụng script cho các document khớp query. Đây là thao tác ghi dữ liệu hàng loạt, không có chế độ dry-run bảo đảm chỉ mô phỏng mà không thay đổi document.

Trước khi chạy, thực hiện chính query lọc bằng `_search`:

```http
POST /orders/_search
{
  "size": 20,
  "_source": [
    "order_id",
    "price",
    "status",
    "discount_applied"
  ],
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "pending"
          }
        },
        {
          "term": {
            "discount_applied": false
          }
        }
      ]
    }
  }
}
```

Đọc số lượng, phân bố giá trị và các document mẫu. Query preview giúp xác nhận phạm vi chọn dữ liệu, nhưng không chạy script trên từng document. Vẫn cần kiểm thử script trên index thử nghiệm.

Sau khi xác minh trên staging, có thể chạy batch có giới hạn:

```http
POST /orders/_update_by_query?conflicts=abort
{
  "max_docs": 100,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "pending"
          }
        },
        {
          "term": {
            "discount_applied": false
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": """
      if (ctx._source.containsKey('price') == false || ctx._source.price == null) {
        ctx.op = 'noop';
      } else {
        ctx._source.discounted_price =
          ctx._source.price * (1.0 - params.discount_rate);
        ctx._source.discount_applied = true;
      }
    """,
    "params": {
      "discount_rate": 0.10
    }
  }
}
```

`max_docs` là giới hạn số document được xử lý, không phải chế độ dry-run. `conflicts=abort` là hành vi mặc định và khiến tác vụ dừng khi gặp version conflict. Chỉ dùng `conflicts=proceed` khi nghiệp vụ chấp nhận bỏ qua các document xung đột và đã có quy trình xử lý chúng.

Update by Query xử lý theo batch. Nếu một batch gặp lỗi, những cập nhật đã thành công trước đó vẫn được giữ; toàn bộ request không được rollback như một transaction duy nhất. Hãy cân nhắc snapshot/backup, staging và kế hoạch phục hồi trước khi chạy trên tập dữ liệu lớn.

## 16. Kiểm tra optimistic concurrency khi cập nhật một document

Update API hỗ trợ `if_seq_no` và `if_primary_term`. Hai giá trị này giúp chỉ cập nhật document nếu nó chưa bị thay đổi kể từ lúc ứng dụng đọc dữ liệu.

Đọc document và lấy `_seq_no`, `_primary_term`:

```http
GET /orders-script-test/_doc/order-001
```

Sau đó gửi hai giá trị trả về vào query parameter:

```http
POST /orders-script-test/_update/order-001?if_seq_no=SEQ_NO_VALUE&if_primary_term=PRIMARY_TERM_VALUE
{
  "script": {
    "source": "ctx._source.status = params.next_status",
    "params": {
      "next_status": "approved"
    }
  }
}
```

Thay các placeholder bằng giá trị thực từ response GET. Nếu document đã thay đổi, Elasticsearch trả version conflict thay vì áp dụng update dựa trên dữ liệu cũ.

Cơ chế này không thay thế kiểm thử logic. Nó bảo vệ tính nhất quán khi nhiều tiến trình cùng cập nhật một document.

## 17. Kiểm thử script trên dữ liệu biên

Một bộ test hữu ích nên có ít nhất các nhóm:

| Nhóm dữ liệu | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Bình thường | Field đủ, đúng kiểu | Kết quả theo công thức. |
| Thiếu field | Không có `price` hoặc `popularity` | Không truy cập `value` khi field rỗng. |
| Null | Source chứa giá trị null | Nhánh fallback hoặc noop đúng. |
| Rỗng | Danh sách không có phần tử | Không giả định có phần tử đầu tiên. |
| Nhiều giá trị | Field có nhiều giá trị | Xác định dùng phần tử đầu hay xử lý toàn bộ. |
| Biên số | 0, số âm, số rất lớn | Không chia cho 0, NaN, Infinity hoặc overflow. |
| Biên thời gian | Đúng thời điểm bắt đầu/kết thúc | Xác định rõ timezone và inclusive/exclusive. |
| Kiểu dữ liệu lạ | Chuỗi thay vì số | Mapping và dữ liệu nguồn phải nhất quán. |
| Chạy lặp | Script chạy lại trên document đã xử lý | Không cộng/trừ hoặc nhân lặp ngoài ý muốn. |

Với script update, hãy xác minh cả source trước và sau. Với script score, hãy kiểm tra điểm của các document đại diện và thứ tự xếp hạng, không chỉ kiểm tra một giá trị script trả về.

## 18. Đánh giá script xếp hạng và giải thích điểm

Sau khi kiểm tra bằng score context, chạy query trên tập dữ liệu thử và bật `explain` khi cần phân tích:

```http
GET /products-test/_search
{
  "explain": true,
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "máy lọc không khí"
        }
      },
      "script": {
        "source": """
          double baseScore = _score;
          double popularity = doc['popularity'].size() == 0
            ? 0.0
            : doc['popularity'].value;
          return baseScore * (1.0 + popularity / params.max_popularity);
        """,
        "params": {
          "max_popularity": 10.0
        }
      }
    }
  }
}
```

So sánh:

- Document nào được query con chọn.
- Điểm BM25 ban đầu trong `_score`.
- Giá trị field dùng để boost.
- Điểm cuối sau khi chạy script.
- Document nào đổi vị trí và vì sao.

Nếu một document đứng đầu chỉ vì giá trị popularity cực lớn, hãy kiểm tra giới hạn và cách chuẩn hóa field. Xếp hạng cần phản ánh mục tiêu tìm kiếm, không chỉ làm một tín hiệu áp đảo các tín hiệu khác.

## 19. Hiệu năng và cache script

Elasticsearch cache compiled script để tránh biên dịch lại cùng một source trong nhiều lần chạy. Hãy giữ source ổn định và truyền giá trị thay đổi qua `params`.

Nên:

- Dùng cùng script source cho nhiều request.
- Truyền ngưỡng, tỷ lệ hoặc trọng số qua `params`.
- Thu hẹp tập document bằng query/filter trước khi dùng script score.
- Tránh vòng lặp lớn và thao tác tốn kém trên từng document.
- Ưu tiên query, field value factor hoặc decay function dựng sẵn khi chúng đáp ứng nghiệp vụ.
- Đo latency và CPU trên dữ liệu đại diện.

Không nên tạo source string mới cho từng giá trị người dùng. Điều đó làm tăng số script phải compile và có thể giảm hiệu quả cache.

Ví dụ tốt:

```json
{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 1.1
    }
  }
}
```

Ví dụ kém:

```text
source = "doc['price'].value * 1.1"
source = "doc['price'].value * 1.2"
source = "doc['price'].value * 1.3"
```

Giữ source cố định và thay đổi `factor` qua params giúp tái sử dụng compiled script.

## 20. Bảo mật khi kiểm thử và triển khai script

Painless có sandbox và giới hạn API được phép, nhưng điều đó không làm mọi script trở nên an toàn về nghiệp vụ hoặc chi phí.

Các nguyên tắc:

- Không nhận nguyên văn Painless source tùy ý từ người dùng cuối.
- Chỉ cho phép các template/script đã được review.
- Truyền dữ liệu qua `params`, không ghép chuỗi đầu vào vào source.
- Giới hạn quyền ghi index cho tài khoản thực thi update.
- Tách quyền đọc/kiểm thử script khỏi quyền chạy cập nhật production.
- Không ghi token, secret hoặc dữ liệu cá nhân vào params hay log.
- Kiểm tra script context và allowlist theo chính sách cluster.
- Theo dõi lỗi compile, runtime và thời gian thực thi.

Script update có thể sửa hoặc xóa document nếu dùng `ctx.op`. Script score có thể ảnh hưởng đến thứ hạng mà người dùng nhìn thấy. Hãy review cả quyền thực thi và kết quả nghiệp vụ.

## 21. Checklist trước khi đưa script vào production

| Kiểm tra | Tiêu chí đạt |
|---|---|
| Context | Script được kiểm thử trong context đúng hoặc có bước tích hợp bù. |
| Mapping | Field và kiểu dữ liệu khớp với script. |
| Field thiếu | Có xử lý rõ khi field không tồn tại hoặc không có giá trị. |
| Params | Tên, kiểu và giới hạn tham số được xác định. |
| Kết quả số | Không tạo điểm âm, NaN, Infinity hoặc phép chia 0. |
| Update | Đã chạy trên index thử và đọc lại source. |
| Bulk update | Query phạm vi đã được preview bằng search; đã kiểm thử script trên staging. |
| Version conflict | Có chính sách abort/proceed và concurrency phù hợp. |
| Performance | Đã đo trên dữ liệu đại diện và giới hạn candidate/document. |
| Security | Source không đến trực tiếp từ user; quyền index phù hợp. |
| Rollback | Có snapshot/backup hoặc phương án khôi phục được kiểm chứng. |
| Observability | Có thể theo dõi lỗi, số update/noop và latency. |

Không đánh dấu script là sẵn sàng chỉ vì nó compile thành công. Cần xác minh cả logic, context, dữ liệu, side effect và chi phí thực thi.

## 22. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `Unknown variable [ctx]` | Đang chạy update script trong context không có `ctx`. | Dùng đúng API update hoặc tách logic thuần để test bằng params. |
| `Unknown variable [doc]` | Dùng biến doc trong context không hỗ trợ document. | Chọn filter/score/runtime context thích hợp. |
| `No field found for [x]` | Index context không có mapping field cần thiết. | Kiểm tra mapping của index trong `context_setup`. |
| Lỗi khi đọc `.value` | Field không có giá trị trong document. | Kiểm tra `doc['field'].size()` trước khi đọc. |
| Script score bị từ chối | Điểm âm, NaN, vô cực hoặc giá trị không hợp lệ. | Kiểm tra miền dữ liệu và bảo đảm score hữu hạn, không âm. |
| Update chạy nhưng source không đổi | Script chọn noop hoặc gán lại giá trị cũ. | Kiểm tra `ctx.op`, nhánh điều kiện và response update. |
| Update by query thất bại giữa chừng | Version conflict hoặc lỗi một batch. | Đọc `failures`; nhớ rằng cập nhật thành công trước đó vẫn được giữ. |
| Painless execute trả kết quả dạng chuỗi | Đang dùng `painless_test` context. | Đây là hành vi mặc định; các context khác có kiểu kết quả riêng. |
| Query script chậm | Script chạy trên quá nhiều document hoặc source phức tạp. | Thu hẹp query, dùng doc values và cân nhắc field/function dựng sẵn. |
| Script compile liên tục | Source thay đổi theo từng request. | Giữ source ổn định, chuyển biến đổi sang params. |

## 23. Bài tập thực hành

**Bài 1 — Context.** Vì sao script dùng `ctx._source.price` không thể chạy nguyên trạng trong score context?

*Đáp án:* Update context cung cấp `ctx` để sửa source; score context cung cấp `doc`, `params` và `_score` để đọc field và trả điểm.

**Bài 2 — Test API.** Context mặc định của `_scripts/painless/_execute` là gì và biến nào có sẵn?

*Đáp án:* `painless_test`; chỉ có `params`. Kết quả được chuyển thành chuỗi.

**Bài 3 — Filter.** Vì sao cần kiểm tra `doc['stock'].size()` trước khi đọc `.value`?

*Đáp án:* Field có thể không có giá trị trong document. Kiểm tra size giúp tránh truy cập giá trị không tồn tại.

**Bài 4 — Update.** Painless execute API có mô phỏng trực tiếp `ctx._source` trong update context không?

*Đáp án:* Không. API hiện liệt kê test, filter, score và runtime field contexts; update cần kiểm thử tích hợp trên index thử nghiệm.

**Bài 5 — Score.** Vì sao `Math.log(price)` có thể làm script_score lỗi khi price bằng 0?

*Đáp án:* Logarit của 0 là âm vô cực. Score cuối phải không âm và hữu hạn.

**Bài 6 — Runtime field.** Có được gọi `emit(null)` không?

*Đáp án:* Không. Phải bỏ qua emit nếu field nguồn không có giá trị.

**Bài 7 — Bulk update.** `max_docs: 10` trong update_by_query có phải dry-run không?

*Đáp án:* Không. Nó giới hạn số document được xử lý; những document đó vẫn bị cập nhật.

**Bài 8 — Partial failure.** Nếu update_by_query gặp lỗi sau khi một số batch đã thành công, Elasticsearch có rollback toàn bộ không?

*Đáp án:* Không. Những update đã thành công vẫn được giữ. Cần kế hoạch phục hồi trước khi chạy bulk update.

**Bài 9 — Cache.** Vì sao nên truyền tỷ lệ giảm giá qua params thay vì ghép trực tiếp vào script source?

*Đáp án:* Giữ source ổn định giúp tái sử dụng compiled script và giảm số lần compile.

**Bài 10 — Ranking.** Cách nào giúp hiểu thành phần điểm của một kết quả khi kiểm tra script_score?

*Đáp án:* Chạy truy vấn với `explain: true` trên tập thử nghiệm và so sánh điểm query con với điểm sau script.

## 24. Tài liệu tham khảo

- [Elastic — Run a script API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-scripts-painless-execute): endpoint kiểm thử Painless, context, context setup và kết quả.
- [Elastic — Painless execute API examples](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-api-examples): test, filter, score và runtime field contexts; trạng thái technical preview.
- [Elastic — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): biến và quyền truy cập theo từng context.
- [Elastic — Update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): `ctx._source`, `ctx.op` và hành vi update script.
- [Elastic — Update a document](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document): scripted update, noop, upsert và optimistic concurrency.
- [Elastic — Update by query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query): query, script, max_docs, conflicts, batch và response failures.
- [Elastic — Script score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-score-query): script score, field access và yêu cầu score không âm.
- [Elastic — Debug script score calculation errors](https://www.elastic.co/docs/explore-analyze/scripting/painless-script-score-calculation-errors): lỗi NaN, Infinity, logarit và chia cho 0.

**Ghi nhớ:** Hãy xác định đúng Painless context trước khi kiểm thử. `_scripts/painless/_execute` giúp thử logic, filter, score và runtime field mà không ghi document; nó không mô phỏng update context. Script cập nhật cần được chạy trên index cách ly và xác minh source sau thao tác. Với `_update_by_query`, query preview không phải dry-run, `max_docs` vẫn ghi dữ liệu và các batch đã thành công không tự rollback khi request gặp lỗi.

