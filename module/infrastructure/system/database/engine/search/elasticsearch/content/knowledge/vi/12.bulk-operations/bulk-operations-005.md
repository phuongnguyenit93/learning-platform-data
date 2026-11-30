# Update By Query và Delete By Query: phạm vi, xung đột và chi phí

## 1. Khi cần thay đổi hoặc xóa nhiều document cùng lúc

Một hệ thống thương mại điện tử lưu hàng triệu sản phẩm trong Elasticsearch. Sau một đợt thay đổi chính sách, đội vận hành cần chuyển mọi sản phẩm hết hạn sang trạng thái `archived`. Một chiến dịch khác yêu cầu xóa các bản ghi tạm đã hết thời gian lưu. Nếu phải đọc từng ID rồi gọi Update API hoặc Delete API riêng lẻ, ứng dụng sẽ tạo rất nhiều request và tự quản lý phân trang, retry, giới hạn tốc độ.

Elasticsearch cung cấp hai API làm việc theo **điều kiện tìm kiếm**:

- **Update By Query (`_update_by_query`):** tìm các document khớp Query DSL rồi cập nhật từng document bằng script Painless.
- **Delete By Query (`_delete_by_query`):** tìm các document khớp Query DSL rồi xóa chúng.

Hai API này phù hợp khi **tập document mục tiêu được xác định bằng query** thay vì danh sách ID có sẵn. Chúng xử lý theo lô trên nhiều shard, nhưng không tạo transaction nguyên tử cho toàn bộ tập dữ liệu. Khi chạy trên index lớn, cần hiểu rõ phạm vi query, snapshot, xung đột phiên bản, tải cluster và cách xử lý tác vụ dài.

Bài thuộc chương **Thao tác hàng loạt** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Nội dung kết nối thao tác document với Query DSL, mapping, quản trị shard, bảo mật, hiệu năng và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn giữa Update API, Bulk API, Update By Query và Delete By Query.
2. Xác định chính xác tập document sẽ bị thay đổi bằng Query DSL.
3. Hiểu snapshot ban đầu, internal versioning và hành vi version conflict.
4. Dùng `conflicts=proceed` đúng nghĩa, phân biệt bỏ qua conflict với xử lý lại nghiệp vụ.
5. Chạy tác vụ đồng bộ hoặc bất đồng bộ, theo dõi/cancel/rethrottle task.
6. Kiểm soát tốc độ, số lát xử lý (`slices`), kích thước batch và tác động lên cluster.
7. Bảo vệ tenant, tránh thao tác nhầm index/alias và tích hợp API trong Java/Spring.

## 2. Chọn đúng API cho đúng loại công việc

| API | Phạm vi xác định bằng | Mục tiêu | Khi nên dùng |
|---|---|---|---|
| Index API (`PUT /_doc/id`) | Một ID | Tạo hoặc thay toàn bộ document | Có source hoàn chỉnh và ID đã biết. |
| Update API (`_update/id`) | Một ID | Partial update hoặc script | Sửa một document cụ thể. |
| Bulk API (`_bulk`) | Danh sách thao tác/ID trong body NDJSON | Gộp nhiều index/update/delete | Ứng dụng đã biết ID của từng document. |
| Update By Query (`_update_by_query`) | Query DSL | Cập nhật mọi document khớp query | Cần sửa tập dữ liệu xác định bằng điều kiện. |
| Delete By Query (`_delete_by_query`) | Query DSL | Xóa mọi document khớp query | Dọn dữ liệu theo chính sách hoặc điều kiện nghiệp vụ. |
| Reindex API (`_reindex`) | Query nguồn + index đích | Sao chép document sang index khác | Đổi mapping, analyzer, index version hoặc placement. |

Ví dụ:

- Có 500 ID từ một file đồng bộ và mỗi document cần giá trị khác nhau: dùng **Bulk API**.
- Cần đặt `status=archived` cho mọi document có `expires_at` trước một mốc: dùng **Update By Query**.
- Cần xóa các session đã hết hạn: dùng **Delete By Query**.
- Cần đổi field `price` từ kiểu text sang long hoặc thay analyzer: tạo index mới rồi **Reindex**, không chỉ Update By Query.

Update By Query và Delete By Query phối hợp tìm kiếm, đọc theo scroll và gửi thao tác theo batch. Chúng không phải lệnh SQL transaction chạy tức thời trên cả index.

## 3. Cơ chế thực thi và phạm vi dữ liệu

### 3.1. Luồng tổng quát

```text
Client gửi _update_by_query hoặc _delete_by_query
                    |
                    v
       Elasticsearch xác định index/shard mục tiêu
                    |
                    v
        Tạo search snapshot tại thời điểm bắt đầu
                    |
                    v
       Scroll qua các document khớp Query DSL
                    |
                    v
       Chia kết quả thành các batch thao tác
                    |
          +---------+---------+
          |                   |
          v                   v
    Update bằng script    Delete document
          |                   |
          +---------+---------+
                    |
          Kiểm tra version conflict
                    |
          Ghi nhận kết quả từng batch
                    |
          Hoàn tất hoặc dừng do lỗi
                    |
           Trả response / task result
```

Đây là mô hình logic. Tùy API, tham số và phiên bản, Elasticsearch có thể chia công việc trên nhiều lát hoặc node, nhưng bản chất vẫn là **search tập mục tiêu rồi thực thi thao tác trên từng document**.

### 3.2. Query quyết định phạm vi, không phải script

Với Update By Query, phần `query` chọn document cần xử lý. Script thường thay đổi source của từng document đã chọn. Nếu query quá rộng, script dù viết đúng vẫn có thể thay đổi nhầm dữ liệu.

```http
POST /products/_update_by_query
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = 'archived'"
  }
}
```

Lệnh chỉ chọn document có `status=draft` trong target `products` rồi đặt trạng thái thành `archived`. Script không phải nơi thay thế cho điều kiện phạm vi.

### 3.3. Target có thể là index, alias hoặc wildcard

```http
POST /products-v1/_update_by_query
POST /products-read/_delete_by_query
POST /logs-app-*/_delete_by_query
```

Target có thể đại diện một index, alias hoặc nhiều index khớp wildcard tùy API và cấu hình. Đặc biệt cần thận trọng với alias trỏ nhiều index: một request có thể tác động đến **tất cả index trong phạm vi alias**. Trước khi chạy, kiểm tra alias và target thực tế:

```http
GET /_alias/products-read

GET /_resolve/index/products-*
```

Không dựa vào tên alias như `products-read` để mặc định rằng nó chỉ trỏ một index hoặc chỉ có dữ liệu thử nghiệm.

## 4. Chuẩn bị REST lab

Các lệnh dưới đây dành cho Kibana Dev Tools hoặc REST client trên cluster học tập. Index `products-bulk-query-lab` là tên mới để tránh chạm dữ liệu hiện có. Cấu hình một primary và không replica chỉ giúp lab chạy trên cluster một node; production phải chọn shard/replica theo dung lượng và yêu cầu sẵn sàng.

### Bước 1 — Tạo index với mapping rõ ràng

```http
PUT /products-bulk-query-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "expires_at": { "type": "date" },
      "archived_at": { "type": "date" },
      "updated_at": { "type": "date" }
    }
  }
}
```

`tenant_id`, `status` và `category` dùng `keyword` cho exact filter. `expires_at` và `updated_at` dùng `date` cho điều kiện thời gian. `dynamic: strict` giúp phát hiện field ngoài schema; nó không xác thực quyền tenant.

### Bước 2 — Nạp dữ liệu mẫu

```http
POST /products-bulk-query-lab/_bulk?refresh=wait_for
{"index":{"_id":"a-1001"}}
{"tenant_id":"tenant-a","product_id":"p-1001","status":"draft","title":"Bàn phím cơ","category":"keyboard","price_vnd":1290000,"expires_at":"2025-12-01T00:00:00Z"}
{"index":{"_id":"a-1002"}}
{"tenant_id":"tenant-a","product_id":"p-1002","status":"draft","title":"Chuột không dây","category":"mouse","price_vnd":490000,"expires_at":"2027-12-01T00:00:00Z"}
{"index":{"_id":"a-1003"}}
{"tenant_id":"tenant-a","product_id":"p-1003","status":"active","title":"Màn hình 27 inch","category":"monitor","price_vnd":3690000,"expires_at":"2027-12-01T00:00:00Z"}
{"index":{"_id":"b-2001"}}
{"tenant_id":"tenant-b","product_id":"p-2001","status":"draft","title":"Tai nghe Bluetooth","category":"headphone","price_vnd":1290000,"expires_at":"2025-10-01T00:00:00Z"}
{"index":{"_id":"b-2002"}}
{"tenant_id":"tenant-b","product_id":"p-2002","status":"deleted","title":"Loa mini","category":"speaker","price_vnd":250000,"expires_at":"2025-09-01T00:00:00Z"}
```

Bulk API nhận **NDJSON**: mỗi dòng action và mỗi dòng document là một JSON object riêng, không phải JSON array. HTTP body thực tế cần newline ở cuối; kiểm tra `errors` và từng `items`. `refresh=wait_for` ở đây giúp dữ liệu mẫu tìm được ngay sau khi nạp.

### Bước 3 — Xem dữ liệu và xác nhận phạm vi trước khi thay đổi

Đếm số document theo query dự định:

```http
GET /products-bulk-query-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Với dữ liệu mẫu, query trên chọn document `a-1001`. Đây là bước **đếm thử phạm vi**, không thay thế việc xem một số hit:

```http
GET /products-bulk-query-lab/_search
{
  "size": 20,
  "_source": ["tenant_id", "product_id", "status", "expires_at"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Trước thao tác thay đổi lớn, nên lưu lại query đã review, số document dự kiến, index/alias đích và người chịu trách nhiệm. **Count/search là bước xác nhận phạm vi**, không phải cơ chế khóa dữ liệu giữa lúc kiểm tra và lúc thực thi.

## 5. Update By Query: cập nhật theo điều kiện

### 5.1. Cấu trúc request

```http
POST /<target>/_update_by_query
{
  "query": {
    "..."
  },
  "script": {
    "lang": "painless",
    "source": "..."
  }
}
```

`<target>` là placeholder, phải thay bằng index/alias cụ thể. Query DSL chọn document; script Painless thay đổi `ctx._source` của từng document được xử lý.

### 5.2. Ví dụ: archive sản phẩm hết hạn của một tenant

```http
POST /products-bulk-query-lab/_update_by_query?refresh=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.new_status; ctx._source.archived_at = params.archived_at; ctx._source.updated_at = params.archived_at;",
    "params": {
      "new_status": "archived",
      "archived_at": "2026-11-29T00:00:00Z"
    }
  }
}
```

Request chọn document của tenant A, đang ở trạng thái `draft` và hết hạn trước mốc chỉ định. Script cập nhật trạng thái và hai mốc thời gian. Trong môi trường thật, thời điểm archive nên do service cấp hoặc dùng thời gian được chuẩn hóa thống nhất; ví dụ dùng literal cố định để kết quả lab có thể lặp lại.

### 5.3. Script có thể bỏ qua document bằng `ctx.op = 'noop'`

Query có thể chọn rộng hơn điều kiện thay đổi cuối cùng. Script kiểm tra trạng thái hiện tại và bỏ qua document không cần cập nhật:

```http
POST /products-bulk-query-lab/_update_by_query
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.status == 'draft') { ctx._source.status = 'review'; } else { ctx.op = 'noop'; }"
  }
}
```

`ctx.op = 'noop'` cho biết không cần ghi lại document hiện tại. Điều này hữu ích khi điều kiện script phụ thuộc vào dữ liệu từng document. Tuy nhiên, nếu có thể biểu diễn điều kiện bằng Query DSL, thường nên đưa điều kiện vào `query` để Elasticsearch không phải đọc và chạy script trên các document không cần thiết.

Update By Query script còn có thể điều khiển thao tác xóa document bằng `ctx.op = 'delete'` trong ngữ cảnh được hỗ trợ. Với yêu cầu xóa theo điều kiện đơn giản, `_delete_by_query` thường diễn đạt mục tiêu rõ ràng hơn.

### 5.4. Những gì Update By Query không làm

- Không tự thay đổi mapping field từ `keyword` sang `date` hoặc `long`.
- Không tự chuyển dữ liệu sang index mới.
- Không bảo đảm toàn bộ tập document được cập nhật nguyên tử.
- Không tự giải quyết xung đột nghiệp vụ giữa các event.
- Không tự thêm tenant filter hoặc xác thực người gọi.
- Không biến script thành transaction giữa Elasticsearch và database nguồn.

Nếu mục tiêu là đổi kiểu field/analyzer, hãy tạo index mới có mapping đúng rồi reindex. Update By Query chỉ cập nhật document theo mapping hiện tại.

## 6. Delete By Query: xóa document theo điều kiện

### 6.1. Cấu trúc request

```http
POST /<target>/_delete_by_query
{
  "query": {
    "..."
  }
}
```

`<target>` là placeholder, phải thay bằng index/alias cụ thể. Delete By Query tìm document khớp query rồi gửi thao tác xóa theo batch. API này không có phần script cập nhật field như Update By Query; mục tiêu là xóa toàn bộ document được chọn.

### 6.2. Ví dụ: xóa sản phẩm đã đánh dấu deleted và hết hạn

Đếm trước:

```http
GET /products-bulk-query-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-b" } },
        { "term": { "status": "deleted" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Sau khi xác nhận đúng số lượng và tenant, thực hiện:

```http
POST /products-bulk-query-lab/_delete_by_query?refresh=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-b" } },
        { "term": { "status": "deleted" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Với dữ liệu lab, document `b-2002` được chọn. Thao tác xóa là phá hủy dữ liệu ở index; không có rollback tự động nếu query viết nhầm hoặc request chạy một phần rồi lỗi.

### 6.3. Dọn dữ liệu theo thời hạn

Đối với log/session/event, query có thể dùng range:

```http
POST /sessions/_delete_by_query
{
  "query": {
    "range": {
      "expires_at": {
        "lt": "now"
      }
    }
  }
}
```

Với dữ liệu time-series/log, trước khi dùng Delete By Query cần xem xét Data Stream Lifecycle hoặc Index Lifecycle Management (ILM) và khả năng xóa theo index/backing index. Nếu toàn bộ index đã hết hạn, xóa index/rollover lifecycle thường hiệu quả hơn xóa từng document.

## 7. Snapshot, version conflict và tính không nguyên tử

### 7.1. Snapshot được tạo ở thời điểm bắt đầu

Update By Query và Delete By Query bắt đầu bằng việc xác định tập document theo một **search snapshot**. Khi tác vụ đang chạy:

- Document được tạo sau thời điểm snapshot thường không thuộc tập document ban đầu.
- Document trong snapshot bị writer khác thay đổi trước khi đến lượt xử lý có thể gặp version conflict.
- Document đã bị xóa trước khi thao tác đến lượt cũng có thể tạo conflict hoặc không còn xử lý được theo trạng thái snapshot.
- Tác vụ không khóa toàn bộ index để ngăn ứng dụng tiếp tục ghi.

Do đó, query ban đầu không phải transaction snapshot có thể commit tất cả document cùng lúc. Nó là cách xác định candidate; mỗi thao tác sau đó vẫn tuân thủ kiểm soát phiên bản.

### 7.2. Vì sao có version conflict?

```text
T0: Update By Query bắt đầu và đọc snapshot:
    order-1001 status = draft, version = 7

T1: Ứng dụng nghiệp vụ cập nhật:
    order-1001 status = paid, version = 8

T2: Update By Query cố cập nhật bản snapshot version 7

T3: Elasticsearch phát hiện version đã thay đổi
    -> version conflict
```

Update By Query/Delete By Query sử dụng internal versioning để phát hiện document đã thay đổi kể từ snapshot. Nhờ đó, tác vụ không âm thầm ghi đè phiên bản mới hơn.

### 7.3. Mặc định dừng hay tiếp tục?

Tham số `conflicts` có hai lựa chọn:

| Giá trị | Hành vi |
|---|---|
| `abort` (mặc định) | Dừng tác vụ khi gặp version conflict; response báo lỗi. |
| `proceed` | Ghi nhận conflict và tiếp tục xử lý các document khác. Document bị conflict được bỏ qua trong lần chạy đó. |

Ví dụ:

```http
POST /products-bulk-query-lab/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

**`conflicts=proceed` không tự đọc lại document và chạy lại business logic trên phiên bản mới.** Nó có nghĩa là bỏ qua conflict và tiếp tục phần còn lại. Sau tác vụ, cần đánh giá `version_conflicts`, kiểm tra document chưa cập nhật và quyết định chạy lại query có điều kiện hoặc xử lý riêng.

Nếu script có tác dụng phụ không idempotent, như tăng counter hoặc cộng tiền, chạy lại toàn query có thể áp dụng hiệu ứng lần thứ hai lên document đã thành công. Thiết kế script và điều kiện query sao cho thao tác lặp an toàn, hoặc dùng event/version marker để phân biệt dữ liệu đã xử lý.

### 7.4. Một batch lỗi không rollback các batch trước

Update By Query/Delete By Query thực hiện nhiều batch. Nếu batch đầu và batch thứ hai thành công rồi batch thứ ba gặp lỗi nghiêm trọng, thay đổi trước đó vẫn tồn tại. Response có thể chứa số lượng đã cập nhật/xóa, version conflicts, lỗi và trạng thái timeout.

Vì vậy:

- Không dùng API này như transaction toàn tập.
- Ghi lại request, target, thời điểm, task ID và response.
- Xây quy trình tiếp tục/đối soát dựa trên điều kiện query và version.
- Với xóa dữ liệu quan trọng, kiểm tra backup/snapshot và retention trước khi chạy.

## 8. Tham số kiểm soát phạm vi và chi phí

Các tham số thường dùng của Update By Query và Delete By Query:

| Tham số | Mục đích | Lưu ý |
|---|---|---|
| `conflicts` | Xử lý version conflict: `abort` hoặc `proceed` | Proceed bỏ qua conflict, không tự giải quyết. |
| `refresh` | Refresh các shard liên quan sau khi thao tác hoàn tất | `true` có chi phí; không có nghĩa từng batch đều refresh ngay. |
| `wait_for_completion` | Chạy đồng bộ hay trả task ID để chạy nền | Async cần polling task và xử lý kết quả sau. |
| `requests_per_second` | Throttle tốc độ batch | `-1` nghĩa là không throttle; số dương giới hạn tốc độ. |
| `scroll_size` | Số document đọc trong mỗi batch | Batch lớn tăng throughput nhưng cũng tăng áp lực. |
| `scroll` | Thời gian giữ scroll context giữa các batch | Chọn đủ cho thời gian giữa request; tránh giữ quá lâu không cần thiết. |
| `slices` | Chia công việc thành nhiều lát chạy song song | Tăng throughput có thể làm cluster tải nặng hơn. |
| `max_docs` | Giới hạn số document xử lý | Không thay thế việc viết query đúng; conflict có thể làm số thực tế thấp hơn. |
| `routing` | Giới hạn shard mục tiêu khi dữ liệu được ghi với routing tương ứng | Không phải tenant authorization. |

Giá trị mặc định và giới hạn có thể khác theo phiên bản. Hãy đối chiếu API docs của server đang triển khai trước khi dựa vào một tham số cụ thể trong production.

### 8.1. `requests_per_second`: giới hạn tốc độ

Ví dụ giới hạn tốc độ xử lý:

```http
POST /products-bulk-query-lab/_update_by_query?requests_per_second=100
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

Throttling làm chậm khoảng nghỉ giữa các batch để giảm áp lực lên cluster. Nó không bảo đảm latency truy vấn người dùng không bị ảnh hưởng; vẫn cần quan sát CPU, heap, I/O, indexing pressure, merge và search latency.

### 8.2. `scroll_size`: kích thước batch

```http
POST /products-bulk-query-lab/_delete_by_query?scroll_size=200&requests_per_second=50
{
  "query": {
    "term": {
      "status": "deleted"
    }
  }
}
```

Batch lớn có thể giảm số vòng trao đổi và tăng thông lượng, nhưng làm mỗi batch nặng hơn. Batch nhỏ giúp điều tiết tải và giảm lượng công việc mỗi lần, nhưng tạo thêm overhead. Không có con số tối ưu chung; benchmark trên dữ liệu, shard và node thực tế.

### 8.3. `slices`: chia tác vụ song song

```http
POST /products-bulk-query-lab/_update_by_query?slices=2&requests_per_second=100
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

`slices=2` chia công việc thành hai lát có thể chạy song song. `slices=auto` cho Elasticsearch tự chọn số lát dựa trên shard trong phạm vi API hỗ trợ. Lợi ích là tăng khả năng tận dụng song song, nhưng:

- Tạo thêm search/bulk subtask và tiêu thụ tài nguyên.
- Kết quả tổng hợp có thể hoàn tất ở thời điểm khác nhau giữa các lát.
- Không bảo đảm tốc độ tăng tuyến tính theo số slice.
- Tăng song song có thể làm nóng shard hoặc ảnh hưởng workload tìm kiếm trực tuyến.

Hãy bắt đầu bằng ít slice hoặc không slice, đo rồi mới tăng.

## 9. Chạy bất đồng bộ và quản lý task dài

Với tập document lớn, request đồng bộ có thể vượt timeout phía client hoặc giữ kết nối lâu. Có thể đặt `wait_for_completion=false` để Elasticsearch tạo task và trả task ID.

### 9.1. Khởi chạy nền

```http
POST /products-bulk-query-lab/_update_by_query?wait_for_completion=false&conflicts=proceed&requests_per_second=100&slices=2
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

Response trả thông tin task thay vì chờ toàn bộ thao tác hoàn tất. Lưu `task` ID ở hệ thống điều phối của ứng dụng; đừng để ID chỉ tồn tại trong log tạm.

### 9.2. Theo dõi tiến độ

```http
GET /_tasks/<task-id>
```

Task status có thể cho biết trạng thái đang chạy hay đã hoàn tất, số document đã tìm thấy/cập nhật/xóa, version conflict, lỗi, batch, retry, thời gian chạy và trạng thái throttle. `<task-id>` là placeholder, phải thay bằng ID nhận từ response khởi chạy.

### 9.3. Hủy task

```http
POST /_tasks/<task-id>/_cancel
```

Cancel yêu cầu tác vụ dừng. Nó **không rollback** các batch đã thành công. Sau khi hủy, vẫn phải đọc kết quả task và đối soát dữ liệu; nếu chạy lại, cần bảo đảm query/script an toàn khi áp dụng trên document đã thay đổi.

### 9.4. Thay đổi tốc độ task đang chạy

Với task Update By Query:

```http
POST /_update_by_query/<task-id>/_rethrottle?requests_per_second=25
```

Với task Delete By Query:

```http
POST /_delete_by_query/<task-id>/_rethrottle?requests_per_second=25
```

Hãy đối chiếu cú pháp với phiên bản server; thao tác rethrottle chỉ điều chỉnh tốc độ, không đổi query hay khôi phục batch đã thực hiện.

## 10. Tenant, routing và an toàn khi chạy hàng loạt

Trong hệ thống multi-tenant dùng index chung, một query thiếu `tenant_id` có thể cập nhật hoặc xóa document của nhiều khách hàng. Đây là lỗi có hậu quả lớn hơn một truy vấn search thông thường.

### 10.1. Đưa tenant vào query

```json
{
  "bool": {
    "filter": [
      { "term": { "tenant_id": "tenant-a" } },
      { "term": { "status": "draft" } }
    ]
  }
}
```

Không dùng `match` cho ID tenant dạng keyword nếu cần exact match. Tenant ID phải được lấy từ identity đã xác thực hoặc tenant context ở server, **không lấy nguyên giá trị tùy ý từ client**.

### 10.2. Routing giới hạn shard, không giới hạn quyền

Nếu document được index bằng `routing=tenant-a`, Update/Delete By Query có thể truyền `routing=tenant-a` để chỉ xử lý shard tương ứng. Nhưng vẫn cần tenant filter trong query để xác định đúng document.

**Routing không phải bảo mật**: nhiều tenant có thể cùng shard; người có quyền truy cập index có thể bỏ routing hoặc dùng routing khác nếu role không ngăn cản. Không dựa vào routing như ranh giới authorization.

### 10.3. Không chạy Delete By Query với `match_all` ngoài ý muốn

```http
POST /products/_delete_by_query
{
  "query": {
    "match_all": {}
  }
}
```

Lệnh có nghĩa xóa **mọi document trong phạm vi target**. Trước khi chạy, cần kiểm tra target có thể là alias hoặc wildcard trỏ nhiều index hay không. Với thao tác phá hủy, cần kiểm tra snapshot và chạy `_count`/`_search` với cùng query trước.

## 11. Chi phí và tác động lên cluster

Update By Query/Delete By Query không phải thao tác miễn phí chỉ vì client gửi một request HTTP. Elasticsearch phải tìm document, giữ trạng thái scroll, xử lý batch và gửi thao tác update/delete.

| Thành phần | Chi phí có thể phát sinh |
|---|---|
| Query phase | CPU để lọc, phân tích và duyệt document trên các shard. |
| Scroll context | Giữ search context và tài nguyên liên quan trong thời gian task chạy. |
| Batch write/delete | CPU, indexing pressure, translog, replication và I/O. |
| Update | Đọc source, chạy Painless, lập chỉ mục lại phiên bản document; script phức tạp tăng CPU. |
| Delete | Đánh dấu document đã xóa; segment merge sau đó có thể cần thu hồi không gian. |
| Refresh | Cập nhật khả năng nhìn thấy của searcher; refresh quá dày làm tăng overhead. |
| Slices/parallelism | Tăng số task đồng thời và tải phối hợp. |
| Conflict/failure | Retry/đối soát và công việc vận hành bổ sung. |

Xóa document không có nghĩa file segment trên đĩa lập tức nhỏ lại. Dung lượng được thu hồi dần qua merge và quá trình quản lý segment. Nếu mục tiêu là xóa lượng lớn dữ liệu theo thời gian, cân nhắc data stream/ILM hoặc xóa index/backing index thay vì Delete By Query từng document.

### 11.1. Dấu hiệu task quá tải

- Search latency p95/p99 tăng khi task chạy.
- CPU, heap, disk I/O hoặc indexing pressure tăng cao.
- Bulk thread pool/write queue bị từ chối hoặc node báo circuit breaker.
- Refresh/merge time tăng.
- Task tiến triển chậm, scroll context kéo dài, retry tăng.
- Shard cụ thể có tải lệch hoặc hot shard.

### 11.2. Quy trình chạy an toàn

1. Xác định index/alias và tenant scope.
2. Chạy `_count` và `_search` với query giống hệt để kiểm tra mẫu.
3. Xác nhận snapshot/backup phù hợp với mức độ quan trọng của dữ liệu.
4. Chọn `scroll_size`, `requests_per_second` và `slices` bảo thủ.
5. Chạy thử trên staging hoặc tập dữ liệu nhỏ.
6. Nếu tác vụ lớn, dùng async task và lưu task ID.
7. Theo dõi task cùng cluster metrics; giảm tốc hoặc cancel nếu ảnh hưởng dịch vụ.
8. Kiểm tra response, conflicts, failures và số document thực tế còn khớp query.
9. Chạy đối soát/catch-up có điều kiện nếu cần.

## 12. Đọc response và xử lý kết quả

Response đồng bộ của Update By Query/Delete By Query thường cung cấp các số liệu như:

| Trường | Ý nghĩa |
|---|---|
| `took` | Thời gian Elasticsearch xử lý tác vụ. |
| `timed_out` | Có xảy ra timeout trong xử lý hay không. |
| `total` | Số document được xử lý trong phạm vi kết quả báo cáo. |
| `updated` | Số document được cập nhật thành công. |
| `deleted` | Số document bị xóa thành công. |
| `noops` | Số document không cần thay đổi khi dùng logic noop. |
| `version_conflicts` | Số thao tác gặp version conflict. |
| `batches` | Số batch đã thực hiện. |
| `retries` | Số retry cho bulk/search trong các trường hợp tương ứng. |
| `throttled_millis` | Thời gian bị throttle. |
| `failures` | Các lỗi được ghi nhận trong quá trình xử lý. |

Không phải mọi field đều có giá trị khác 0 trong mọi response; một số thuộc tính xuất hiện tùy API và phiên bản. Với tác vụ async, kết quả đầy đủ thường được đọc khi task hoàn tất.

JSON rút gọn minh họa:

```json
{
  "took": 1200,
  "timed_out": false,
  "total": 1000,
  "updated": 995,
  "version_conflicts": 5,
  "batches": 1,
  "failures": []
}
```

Các số ở trên chỉ minh họa cách đọc. Không được kết luận `updated + version_conflicts` luôn bằng `total` trong mọi tình huống: còn noop, lỗi khác, timeout và khác biệt cách API báo cáo.

Sau tác vụ, chạy lại cùng query để biết còn document nào thỏa điều kiện:

```http
GET /products-bulk-query-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Nếu còn document, xác định chúng do conflict, lỗi, document mới phát sinh hay query chưa bao phủ đủ. Đừng tự chạy lại một script không idempotent chỉ vì số lượng chưa về 0.

## 13. Tích hợp Java API Client

Java API Client cung cấp phương thức typed cho cả hai API. Ví dụ dưới đây chạy đồng bộ, giới hạn conflict và refresh sau khi hoàn tất. Tên class/builder cần đối chiếu với phiên bản client tương thích server của dự án.

### 13.1. Update By Query

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Conflicts;
import co.elastic.clients.elasticsearch.core.UpdateByQueryResponse;
import java.io.IOException;

public class ProductMaintenance {
    private final ElasticsearchClient client;

    public ProductMaintenance(ElasticsearchClient client) {
        this.client = client;
    }

    public UpdateByQueryResponse archiveExpiredDrafts()
            throws IOException {
        return client.updateByQuery(r -> r
            .index("products-bulk-query-lab")
            .conflicts(Conflicts.Proceed)
            .refresh(true)
            .requestsPerSecond(100.0f)
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value("tenant-a")))
                .filter(f -> f.term(t -> t
                    .field("status")
                    .value("draft")))
                .filter(f -> f.range(v -> v
                    .date(d -> d
                        .field("expires_at")
                        .lt("2026-01-01T00:00:00Z"))))))
            .script(s -> s.inline(i -> i
                .lang("painless")
                .source("ctx._source.status = 'archived';")
            ))
        );
    }
}
```

Ví dụ tập trung minh họa API builder. Trong code thật, mốc thời gian và tenant phải đến từ cấu hình/identity đã được kiểm tra; không nhận raw script hoặc index name tùy ý từ request HTTP của người dùng.

### 13.2. Delete By Query

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Conflicts;
import co.elastic.clients.elasticsearch.core.DeleteByQueryResponse;
import java.io.IOException;

public class ProductCleanup {
    private final ElasticsearchClient client;

    public ProductCleanup(ElasticsearchClient client) {
        this.client = client;
    }

    public DeleteByQueryResponse deleteExpiredTenantBProducts()
            throws IOException {
        return client.deleteByQuery(r -> r
            .index("products-bulk-query-lab")
            .conflicts(Conflicts.Proceed)
            .refresh(true)
            .requestsPerSecond(50.0f)
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value("tenant-b")))
                .filter(f -> f.term(t -> t
                    .field("status")
                    .value("deleted")))
                .filter(f -> f.range(v -> v
                    .date(d -> d
                        .field("expires_at")
                        .lt("2026-01-01T00:00:00Z"))))))
        );
    }
}
```

Không gọi phương thức delete-by-query trực tiếp từ controller mà không có bước authorization, review phạm vi và quản lý kết quả. Với thao tác xóa lớn, thường cần job/service riêng, log request đã chuẩn hóa và cơ chế phê duyệt theo mức độ rủi ro.

### 13.3. Với Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp abstraction repository/operations cho nhiều thao tác document, nhưng mức hỗ trợ tham số của Update By Query/Delete By Query tùy phiên bản và API. Khi cần đầy đủ tùy chọn như `conflicts`, `slices`, `requests_per_second`, task async hoặc rethrottle, có thể dùng **Elasticsearch Java API Client** được cấu hình cùng ứng dụng.

Một thiết kế dễ vận hành:

- Service nghiệp vụ kiểm tra quyền và xác định tenant/target.
- Job builder tạo query từ các điều kiện đã validate.
- Worker gọi API, lưu task ID và theo dõi tiến độ.
- Kết quả task được ghi audit cùng số lượng updated/deleted/conflicts/failures.
- Sau khi hoàn tất, service chạy bước đối soát và phát trạng thái công việc cho người vận hành.

Đừng nhầm `@Transactional` của Spring với transaction xuyên Elasticsearch và database quan hệ. Nếu dữ liệu Elasticsearch là projection từ database nguồn, dùng outbox/event log và quy trình đồng bộ để xử lý các thay đổi xảy ra trong lúc Update By Query/Delete By Query chạy.

## 14. Lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `version_conflict_engine_exception` | Document thay đổi sau snapshot | Dùng `conflicts=proceed` nếu chấp nhận bỏ qua conflict, rồi đối soát; hoặc thiết kế lại luồng ghi. |
| Tác vụ dừng dù nhiều document còn lại | Mặc định abort khi có conflict hoặc lỗi nghiêm trọng | Đọc `failures` và `version_conflicts`; không chỉ dựa vào HTTP status. |
| Cập nhật nhầm tenant | Query thiếu tenant filter hoặc tenant lấy từ client không tin cậy | Tạo query ở server từ identity đã xác thực, kiểm thử cross-tenant. |
| Xóa quá nhiều document | Query quá rộng, target alias/wildcard lớn | Chạy count/search cùng query, xác nhận alias và index trước khi xóa. |
| Tác vụ gây search latency tăng | Batch lớn, throttle cao, quá nhiều slices hoặc shard nóng | Giảm `requests_per_second`, `scroll_size`, `slices`; chạy ngoài giờ cao điểm. |
| Task async khó tìm | Không lưu task ID hoặc task đã hoàn tất | Lưu ID ngay sau khi nhận response và lấy task result. |
| Cancel nhưng dữ liệu đã thay đổi | Cancel không rollback batch đã hoàn tất | Đối soát trạng thái, dùng backup/restore hoặc tác vụ bù có kiểm soát. |
| Chạy lại làm counter tăng nhiều lần | Script không idempotent | Dùng event ID/version, điều kiện query và logic chống xử lý lặp. |
| Update không đổi field mong muốn | Script sai field/mapping hoặc query không chọn document | Chạy count/search, xem source, kiểm tra script trên tập nhỏ. |
| Delete By Query chậm hơn dự kiến | Quét nhiều shard/document, tombstone và merge | Giới hạn target/routing, cân nhắc ILM hoặc xóa index nếu phù hợp. |
| HTTP request timeout nhưng task vẫn chạy | Client timeout trong khi server tiếp tục xử lý hoặc task async | Ưu tiên async task cho job dài; không gửi lại mù quáng. |

## 15. Checklist trước khi chạy production

**Phạm vi và quyền**

- Target là index/alias cụ thể, đã xác minh đích thực tế.
- Query được review và chạy thử bằng `_count`/`_search`.
- Tenant filter và routing (nếu dùng) được gắn từ identity đã xác thực.
- Quyền ghi/xóa tối thiểu; người gọi không thể tùy ý gửi target hoặc Painless script.

**Tính đúng đắn**

- Script đã kiểm tra null, kiểu dữ liệu và điều kiện noop.
- Tác vụ lặp lại có an toàn không? Nếu không, có event ID/version để chống trùng chưa?
- Có hiểu rằng snapshot không khóa ghi và version conflict có thể xảy ra không?
- Có chấp nhận partial success và biết cách đối soát/catch-up không?

**Vận hành**

- Có backup/snapshot phù hợp trước thao tác xóa quan trọng.
- Có kế hoạch throttle, scroll size và slices theo tải cluster.
- Tác vụ dài dùng async task và lưu task ID.
- Có người theo dõi progress, conflict, failures, search latency, CPU/heap/I/O.
- Biết cách cancel/rethrottle và hiểu cancel không rollback.
- Sau khi hoàn tất có bước xác minh số document còn khớp query.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Update theo tenant và ngày hết hạn

Trong `products-bulk-query-lab`, hãy:

1. Đếm document tenant A có `status=draft` và `expires_at` trước một ngày đã chọn.
2. Chạy Update By Query đặt `status=archived` và `archived_at`.
3. Đọc lại các document đã chọn và xác minh tenant B không thay đổi.
4. Chạy count lại với query ban đầu để kiểm tra còn document nào.

### Bài tập 2 — Xóa dữ liệu hết hạn

Tạo query chọn document `status=deleted`, xác nhận số lượng bằng `_count` và một số hit bằng `_search`, sau đó chạy Delete By Query. Kiểm tra response `deleted` và xác minh lại query. Mô tả cách phục hồi nếu query ban đầu chọn nhầm tenant.

### Bài tập 3 — Xung đột khi có writer đồng thời

Trong lúc Update By Query đang chạy, dùng Update API sửa một document cùng phạm vi. So sánh:

- Mặc định `conflicts=abort`.
- `conflicts=proceed`.
- Chạy lại query sau khi đối soát.

Giải thích vì sao proceed không tự áp dụng lại script trên phiên bản mới.

### Bài tập 4 — Điều tiết tác vụ

Chạy một tác vụ trên tập dữ liệu đủ lớn với `requests_per_second` thấp và `slices=1`. Sau đó quan sát thời gian hoàn tất, tăng slices/throttle có kiểm soát, so sánh CPU, latency search và tiến độ. Không chạy benchmark nặng trên cluster production.

### Câu hỏi

1. Update By Query khác Bulk Update ở chỗ nào về cách xác định document mục tiêu?
2. Snapshot ban đầu có ngăn các writer khác thay đổi document không?
3. Vì sao một task có thể cập nhật một phần rồi trả lỗi?
4. `conflicts=proceed` bỏ qua điều gì và không giải quyết điều gì?
5. Khi nào nên dùng `wait_for_completion=false`?
6. `requests_per_second`, `scroll_size` và `slices` ảnh hưởng tải theo những cách nào?
7. Vì sao query tenant phải được xây dựng từ identity đã xác thực?
8. Cancel task có hoàn nguyên những batch đã xóa không?
9. Khi nào xóa cả index/backing index hiệu quả hơn Delete By Query?
10. Vì sao script tăng counter không an toàn khi client retry cùng event?

## 17. Tài liệu tham khảo chính thức

- [Update By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query): query, script, conflicts, throttle, slices và task.
- [Delete By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete-by-query): xóa document theo query và các tham số thực thi.
- [Task management API](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-tasks): theo dõi, hủy và quản lý tác vụ bất đồng bộ.
- [Painless update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): thao tác trên `ctx._source` và `ctx.op`.
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): cập nhật nhiều document theo ID bằng NDJSON.
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): version và xung đột khi document được cập nhật đồng thời.

**Ghi nhớ:** Update By Query và Delete By Query hữu ích khi tập document được xác định bằng Query DSL, nhưng chúng **không phải transaction nguyên tử trên toàn index**. Query quyết định phạm vi, snapshot và internal versioning giúp phát hiện thay đổi đồng thời, còn `conflicts=proceed` chỉ cho tác vụ bỏ qua conflict để tiếp tục. Trước khi chạy, hãy xác nhận target và tenant, thử bằng count/search, giới hạn tốc độ, theo dõi task, đọc đầy đủ kết quả và có quy trình đối soát. Với thao tác xóa quan trọng, cần backup phù hợp vì cancel không hoàn tác những batch đã thành công.
