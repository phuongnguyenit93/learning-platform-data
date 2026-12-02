# Set, Rename, Remove, Convert và Date processor

**Chương:** Ingest pipeline  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Chuẩn hóa document khi ingest bằng set, rename, remove, convert và date processor; hiểu thứ tự thực thi, field path, điều kiện, xử lý lỗi và mô phỏng pipeline; gắn pipeline vào Index/Bulk API; thiết kế dữ liệu đầu vào an toàn và tích hợp Java/Spring Data Elasticsearch.

## 1. Ingest pipeline giải quyết vấn đề gì?

Dữ liệu đưa vào Elasticsearch thường đến từ nhiều nguồn với cấu trúc và định dạng khác nhau:

- Hệ thống cũ gửi mã sản phẩm dưới tên legacy_code, hệ thống mới cần product_id.
- Giá bán và số lượng tồn kho đến dưới dạng chuỗi như "1299.50" hoặc "12".
- Timestamp có thể là ISO 8601, Unix seconds hoặc chuỗi ngày giờ theo định dạng riêng.
- Một số field chỉ phục vụ migration, debug hoặc chứa thông tin không cần lưu trong index.
- Document thiếu field tùy chọn hoặc có dữ liệu không đồng nhất giữa các nguồn.

Nếu mỗi ứng dụng tự chuẩn hóa theo cách riêng, mapping dễ phát sinh xung đột, query phải xử lý nhiều dạng dữ liệu và logic bị lặp ở nhiều service.

**Ingest pipeline** cho phép Elasticsearch chạy một chuỗi processor trên document trước khi document được index. Mỗi processor nhận document hiện tại, đọc hoặc thay đổi field, rồi chuyển kết quả cho processor tiếp theo.

Bài này tập trung vào năm processor cơ bản:

- **set:** gán giá trị hoặc tạo field.
- **rename:** đổi tên field hoặc di chuyển field sang path khác.
- **remove:** xóa field không cần lưu.
- **convert:** chuyển kiểu dữ liệu.
- **date:** parse chuỗi ngày giờ và ghi timestamp vào field đích.

Các processor này thường được kết hợp theo thứ tự: chuẩn hóa tên field, bổ sung giá trị mặc định, chuyển kiểu, parse ngày giờ, rồi loại field tạm hoặc dữ liệu không cần lưu.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích ingest pipeline và thứ tự processor.
- Tạo, đọc, cập nhật và xóa pipeline.
- Dùng set, rename, remove, convert và date đúng mục đích.
- Hiểu field path dạng lồng nhau và cách xử lý field không tồn tại.
- Dùng if, ignore_missing, override và on_failure phù hợp.
- Mô phỏng pipeline trước khi ghi dữ liệu thật.
- Gắn pipeline vào Index API, Bulk API hoặc index default.
- Thiết kế mapping tương thích với dữ liệu sau chuẩn hóa.
- Tích hợp pipeline trong Java/Spring Data Elasticsearch.
- Kiểm soát dữ liệu lỗi, thông tin nhạy cảm và chi phí ingest.

## 2. Pipeline chạy như thế nào?

Ingest pipeline là một danh sách processor được thực thi tuần tự trên document trước khi document được ghi vào index.

~~~mermaid
flowchart TD
    A["Document đầu vào"] --> B["Processor 1: set / rename"]
    B --> C["Processor 2: convert"]
    C --> D["Processor 3: date"]
    D --> E["Processor 4: remove"]
    E --> F["Mapping và index document"]
    B -. "Lỗi" .-> X["on_failure / xử lý lỗi"]
    C -. "Lỗi" .-> X
    D -. "Lỗi" .-> X
~~~

Ví dụ một hệ thống quản lý sản phẩm gửi document:

~~~json
{
  "legacy_code": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "unit_price": "1299.50",
  "stock_count": "12",
  "created_at_raw": "2026-11-20 09:30:00",
  "source_system": "legacy-catalog",
  "temporary_trace": "batch-20261120-01"
}
~~~

Document chuẩn hóa sau pipeline có thể trở thành:

~~~json
{
  "product_id": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "price": 1299.5,
  "stock": 12,
  "@timestamp": "2026-11-20T02:30:00Z",
  "source_system": "legacy-catalog"
}
~~~

Trong ví dụ này:

1. rename đổi legacy_code thành product_id.
2. convert đổi unit_price thành double và stock_count thành integer.
3. date parse created_at_raw theo timezone nguồn và ghi vào @timestamp.
4. remove xóa field nguồn và field tạm sau khi đã chuyển đổi.

Thứ tự rất quan trọng. Nếu remove created_at_raw trước khi date processor chạy, pipeline sẽ không còn dữ liệu để parse. Nếu rename field trước rồi convert, convert phải tham chiếu tên field mới.

### 2.1. Pipeline thay đổi document trước khi index

Processor sửa ingest document trong pipeline context. Mapping áp dụng lên document sau khi pipeline hoàn tất. Vì vậy, nếu convert biến chuỗi thành số, field mapping nên là numeric để nhận giá trị mới.

Pipeline không thay thế mapping:

- convert không tự thay đổi mapping đã tồn tại.
- rename không tự xóa mapping cũ khỏi index.
- date processor không tự sửa field mapping sai kiểu.
- Nếu index đã có mapping không tương thích, cần thiết kế index mới/reindex theo quy trình migration.

### 2.2. Processor chạy tuần tự

Mỗi processor nhìn thấy kết quả do processor trước tạo ra. Điều này hữu ích khi:

- set tạo field mặc định, rồi convert chuyển kiểu.
- rename đưa field về tên chuẩn, rồi date parse field đó.
- date tạo timestamp chuẩn, rồi remove field raw.
- set thêm metadata, rồi các processor sau dùng metadata đó trong điều kiện.

Không giả định các processor chạy song song hoặc tự sắp xếp theo tên.

## 3. Chuẩn bị index và dữ liệu lab

Tạo index cho catalog. Mapping phản ánh kiểu dữ liệu sau chuẩn hóa.

~~~http
PUT /products-ingest-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "price": {
        "type": "double"
      },
      "stock": {
        "type": "integer"
      },
      "category": {
        "type": "keyword"
      },
      "source_system": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "@timestamp": {
        "type": "date"
      },
      "ingest_error": {
        "type": "object",
        "properties": {
          "message": {
            "type": "keyword",
            "ignore_above": 1024
          },
          "processor": {
            "type": "keyword"
          },
          "raw_date": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

Các field legacy_code, unit_price, stock_count và created_at_raw là field đầu vào; chúng sẽ được chuyển đổi hoặc loại bỏ trước khi index. Mapping của index đích không cần khai báo các field đã bị remove.

Nếu muốn giữ lại dữ liệu nguồn để audit, hãy chọn field raw riêng và mapping rõ ràng thay vì xóa toàn bộ. Ví dụ có thể giữ created_at_raw trong index lưu trữ thô nhưng không giữ trong index phục vụ search.

## 4. Set processor: tạo hoặc gán giá trị

Set processor gán một giá trị vào field. Đây là cách đơn giản để:

- Tạo metadata như source_system.
- Gán trạng thái mặc định.
- Tạo field cố định để phân biệt loại document.
- Sao chép giá trị từ template có sẵn trong document.
- Ghi nhận giá trị fallback khi field chưa có.

### 4.1. Gán giá trị tĩnh

~~~http
PUT /_ingest/pipeline/products-set-lab
{
  "description": "Set metadata and default product status",
  "processors": [
    {
      "set": {
        "field": "source_system",
        "value": "legacy-catalog",
        "override": false
      }
    },
    {
      "set": {
        "field": "status",
        "value": "pending_review",
        "override": false
      }
    }
  ]
}
~~~

Giải thích:

- field là path cần ghi.
- value là giá trị được gán.
- override false giữ giá trị hiện có nếu field đã tồn tại.
- override mặc định là true; khai báo rõ override giúp ý định pipeline dễ đọc.

Với override false, processor không ghi đè dữ liệu đã có. Đây là lựa chọn phù hợp khi chỉ muốn gán default.

### 4.2. Set có điều kiện

Có thể dùng tùy chọn if để chỉ chạy processor khi điều kiện đúng. Điều kiện được viết bằng Painless và có thể truy cập document context qua ctx.

~~~http
PUT /_ingest/pipeline/products-set-conditional
{
  "processors": [
    {
      "set": {
        "if": "ctx.status == null",
        "field": "status",
        "value": "pending_review"
      }
    },
    {
      "set": {
        "if": "ctx.category == 'clearance'",
        "field": "review_required",
        "value": true
      }
    }
  ]
}
~~~

Nếu document đã có status, processor đầu tiên bỏ qua. Nếu category là clearance, processor thứ hai tạo review_required.

Điều kiện if chỉ quyết định processor có chạy hay không. Nó không phải query filter trên index và không thay thế authorization.

### 4.3. Set giá trị từ field khác bằng Mustache template

Set processor hỗ trợ template để lấy giá trị từ document:

~~~http
PUT /_ingest/pipeline/products-set-template
{
  "processors": [
    {
      "set": {
        "field": "display_name",
        "value": "{{product_name}}"
      }
    },
    {
      "set": {
        "field": "audit.source",
        "value": "{{source_system}}"
      }
    }
  ]
}
~~~

Template được render trong ingest context. Nếu field nguồn không có, kết quả có thể rỗng; hãy kiểm tra điều kiện tồn tại trước khi dùng template nếu giá trị là bắt buộc.

Không đưa chuỗi do người dùng kiểm soát vào cấu trúc source template hoặc pipeline definition. Dữ liệu đầu vào nên là giá trị document đã được validate.

### 4.4. Set vào field lồng nhau

Field path có thể dùng dấu chấm:

~~~json
{
  "set": {
    "field": "metadata.ingest_source",
    "value": "partner-api"
  }
}
~~~

Nếu metadata chưa tồn tại, Elasticsearch có thể tạo object path cần thiết. Nếu một phần path đang là scalar thay vì object, processor có thể thất bại do xung đột cấu trúc.

### 4.5. Copy field

Set processor hỗ trợ copy_from để lấy giá trị từ field khác thay vì Mustache template:

~~~json
{
  "set": {
    "field": "normalized_name",
    "copy_from": "product_name",
    "override": false
  }
}
~~~

copy_from và value là hai cách cung cấp dữ liệu cho set; không cấu hình cả hai trong cùng một processor. Kiểm tra khả năng hỗ trợ trên phiên bản cluster đang chạy nếu pipeline phải tương thích nhiều phiên bản.

## 5. Rename processor: chuẩn hóa tên field

Rename processor di chuyển giá trị từ field nguồn sang field đích. Nó hữu ích khi nhiều nguồn dùng tên field khác nhau nhưng index cần một schema thống nhất.

### 5.1. Đổi tên field cơ bản

~~~http
PUT /_ingest/pipeline/products-rename-lab
{
  "processors": [
    {
      "rename": {
        "field": "legacy_code",
        "target_field": "product_id"
      }
    },
    {
      "rename": {
        "field": "unit_price",
        "target_field": "price"
      }
    }
  ]
}
~~~

Sau rename:

- legacy_code không còn ở vị trí cũ.
- product_id nhận giá trị của legacy_code.
- unit_price được chuyển sang price.

Rename không chuyển kiểu dữ liệu. Nếu unit_price là chuỗi, field price vẫn là chuỗi sau rename; cần convert riêng nếu mapping đích là double.

### 5.2. Rename field lồng nhau

~~~json
{
  "rename": {
    "field": "customer.legacy_id",
    "target_field": "customer.customer_id"
  }
}
~~~

Dấu chấm biểu diễn object path. Field nguồn và đích phải tương thích với cấu trúc object hiện có.

### 5.3. Target field đã tồn tại

Mặc định rename không ghi đè target field đang tồn tại. Có thể cấu hình override true nếu chủ đích là thay giá trị đích:

~~~json
{
  "rename": {
    "field": "legacy_code",
    "target_field": "product_id",
    "override": true
  }
}
~~~

Nếu cả nguồn và đích đều có giá trị, override true sẽ thay target bằng giá trị nguồn. Hãy chọn rõ quy tắc ưu tiên dữ liệu; không dùng override true một cách máy móc vì có thể ghi mất ID chuẩn đã được hệ thống trước tạo.

### 5.4. ignore_missing

Nếu document có thể không chứa field nguồn, có thể dùng ignore_missing true:

~~~json
{
  "rename": {
    "field": "legacy_code",
    "target_field": "product_id",
    "ignore_missing": true
  }
}
~~~

Khi field không tồn tại, processor bỏ qua thay vì làm pipeline thất bại. Chỉ dùng ignore_missing khi field thực sự là tùy chọn. Nếu field bắt buộc theo hợp đồng dữ liệu, nên để pipeline báo lỗi để phát hiện upstream gửi sai schema.

## 6. Remove processor: loại field không cần index

Remove processor xóa field khỏi document ingest. Dùng khi:

- Xóa dữ liệu tạm sau khi chuyển đổi.
- Bỏ field nhạy cảm không cần lưu trong search index.
- Loại field debug, payload lớn hoặc metadata chỉ phục vụ upstream.
- Chuẩn hóa schema đầu ra.

### 6.1. Xóa một field

~~~http
PUT /_ingest/pipeline/products-remove-lab
{
  "processors": [
    {
      "remove": {
        "field": "temporary_trace"
      }
    }
  ]
}
~~~

Field temporary_trace sẽ không còn trong document được index nếu processor chạy thành công.

### 6.2. Xóa nhiều field

Để xóa nhiều path, khai báo một remove processor cho mỗi field:

~~~json
{
  "processors": [
    {
      "remove": {
        "field": "temporary_trace",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "debug_payload",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "internal_note",
        "ignore_missing": true
      }
    }
  ]
}
~~~

Mỗi remove processor xóa một field path. Tách từng field thành processor riêng giúp thứ tự và chính sách ignore_missing rõ ràng.

### 6.3. Xóa field lồng nhau

~~~json
{
  "remove": {
    "field": "customer.personal_phone",
    "ignore_missing": true
  }
}
~~~

Nếu xóa field cuối cùng trong object, cấu trúc object rỗng có thể vẫn còn tùy document và processor. Nếu cần xóa toàn bộ object, remove path object tương ứng.

### 6.4. Không dùng remove thay cho chính sách bảo vệ dữ liệu đầu vào

Remove processor chỉ xóa field khỏi document được index. Nó không xóa dữ liệu khỏi:

- Hệ thống nguồn.
- Log upstream hoặc dead-letter queue.
- Index khác.
- Snapshot/backup đã có.
- Message queue hoặc hệ thống analytics.

Nếu field nhạy cảm không nên đi qua Elasticsearch, tốt nhất loại bỏ hoặc giảm thiểu ngay tại nguồn và trên đường truyền. Pipeline là lớp phòng vệ bổ sung, không phải toàn bộ chiến lược privacy.

## 7. Convert processor: chuyển kiểu dữ liệu

Convert processor chuyển kiểu giá trị field để tương thích với mapping và query. Ví dụ:

- Chuỗi "1299.50" thành double.
- Chuỗi "12" thành integer.
- Chuỗi "true" thành boolean.
- Numeric ID thành string nếu schema yêu cầu.

### 7.1. Chuyển string thành double

~~~http
PUT /_ingest/pipeline/products-convert-lab
{
  "processors": [
    {
      "convert": {
        "field": "unit_price",
        "target_field": "price",
        "type": "double"
      }
    },
    {
      "convert": {
        "field": "stock_count",
        "target_field": "stock",
        "type": "integer"
      }
    }
  ]
}
~~~

Với input:

~~~json
{
  "unit_price": "1299.50",
  "stock_count": "12"
}
~~~

Output có các giá trị numeric:

~~~json
{
  "unit_price": "1299.50",
  "price": 1299.5,
  "stock_count": "12",
  "stock": 12
}
~~~

Khi dùng target_field khác field nguồn, pipeline tạo giá trị đã chuyển đổi ở đích. Field nguồn vẫn còn cho đến khi được remove. Đây là cách hữu ích khi muốn giữ dữ liệu raw trong một bước xử lý hoặc để debug.

### 7.2. Chuyển kiểu ngay trên field nguồn

Nếu không chỉ định target_field, convert thay giá trị tại field được chỉ định:

~~~json
{
  "convert": {
    "field": "stock_count",
    "type": "integer"
  }
}
~~~

Sau processor, stock_count trở thành số nguyên. Nếu mapping đích mong muốn tên field là stock, hãy kết hợp rename hoặc dùng target_field.

### 7.3. Các kiểu chuyển đổi thường dùng

Các kiểu phổ biến gồm:

| type | Kết quả | Ví dụ đầu vào |
|---|---|---|
| integer | Số nguyên 32-bit | "12" |
| long | Số nguyên 64-bit | "9000000000" |
| float | Số thực độ chính xác đơn | "12.5" |
| double | Số thực độ chính xác kép | "1299.50" |
| boolean | Boolean | "true" |
| string | Chuỗi | 123 |
| ip | Địa chỉ IP hợp lệ | "192.0.2.10" |
| auto | Tự suy luận kiểu từ giá trị | "12" |

Tập kiểu và chi tiết chuyển đổi phụ thuộc phiên bản Elasticsearch. Kiểm tra tài liệu đúng phiên bản, đặc biệt với auto và ip. Không giả định mọi chuỗi đều có thể convert thành boolean hoặc numeric.

### 7.4. Convert array

Nếu field chứa mảng giá trị cùng kiểu, convert có thể chuyển các phần tử phù hợp. Cần test với dữ liệu thực tế:

- Mảng có phần tử null.
- Mảng trộn chuỗi và số.
- Chuỗi rỗng.
- Giá trị ngoài miền numeric.
- Kiểu không thể chuyển đổi.

Không giả định một phần tử lỗi sẽ tự bị bỏ qua. Một lỗi convert có thể làm processor/pipeline thất bại nếu không có ignore_failure hoặc on_failure.

### 7.5. ignore_missing

~~~json
{
  "convert": {
    "field": "stock_count",
    "target_field": "stock",
    "type": "integer",
    "ignore_missing": true
  }
}
~~~

Nếu field không tồn tại hoặc null theo semantics của processor, ignore_missing true cho phép bỏ qua trường hợp đó. Giá trị tồn tại nhưng không thể chuyển đổi vẫn là lỗi conversion; đừng dùng ignore_missing để che lỗi định dạng.

### 7.6. Convert không thay thế validation nghiệp vụ

Chuỗi "999999999999999999999" có thể vượt miền integer. Giá "0" có thể convert thành công nhưng không hợp lệ về nghiệp vụ. Convert chỉ thực hiện chuyển kiểu; cần kiểm tra:

- Miền min/max.
- Giá trị âm/dương.
- NaN/Infinity nếu kiểu hoặc nguồn cho phép.
- Độ chính xác tiền tệ.
- Đơn vị tiền tệ.
- Các quy tắc domain khác.

Đối với tiền tệ, chọn mapping và precision có chủ đích. Không coi double là cách lưu tiền tệ chính xác tuyệt đối; cân nhắc scaled_float với scaling_factor hoặc biểu diễn minor units bằng long tùy yêu cầu.

## 8. Date processor: parse ngày giờ

Date processor đọc chuỗi hoặc giá trị ngày giờ ở field nguồn, parse theo một hoặc nhiều format, rồi ghi giá trị thời gian đã chuẩn hóa vào target field. Nó thường được dùng để tạo @timestamp cho event, log hoặc dữ liệu lịch sử.

### 8.1. Cú pháp cơ bản

~~~http
PUT /_ingest/pipeline/events-date-lab
{
  "processors": [
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ]
      }
    }
  ]
}
~~~

- field là field chứa ngày giờ đầu vào.
- target_field là field nhận timestamp đã parse; mặc định thường là @timestamp.
- formats là danh sách format được thử để parse giá trị.

Date processor không tự sửa mapping. Field đích nên có mapping date hoặc date_nanos theo độ chính xác cần thiết.

### 8.2. Nhiều format đầu vào

Nếu các nguồn gửi timestamp không đồng nhất, có thể khai báo nhiều format:

~~~http
PUT /_ingest/pipeline/events-date-multi-format
{
  "processors": [
    {
      "date": {
        "field": "event_time",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601",
          "yyyy-MM-dd HH:mm:ss",
          "UNIX",
          "UNIX_MS"
        ]
      }
    }
  ]
}
~~~

Elasticsearch thử các format được khai báo để parse giá trị. Nên giữ danh sách format vừa đủ, theo hợp đồng nguồn dữ liệu. Một danh sách quá rộng có thể khiến dữ liệu sai vô tình được parse theo format không mong muốn.

Các format đặc biệt thường gặp:

- ISO8601: timestamp ISO 8601.
- UNIX: số giây kể từ Unix epoch.
- UNIX_MS: số mili giây kể từ Unix epoch.
- UNIX_NANOS: số nano giây kể từ Unix epoch.
- Pattern tùy chỉnh theo cú pháp date format của Java.

### 8.3. Pattern tùy chỉnh

Ví dụ nguồn gửi ngày giờ dạng ngày-tháng-năm và giờ 24h:

~~~json
{
  "date": {
    "field": "created_at_raw",
    "target_field": "@timestamp",
    "formats": [
      "dd/MM/yyyy HH:mm:ss"
    ]
  }
}
~~~

Pattern cần khớp chính xác dữ liệu nguồn. Phân biệt:

- MM là tháng.
- mm là phút.
- dd là ngày trong tháng.
- HH là giờ 00–23.
- hh là giờ 01–12 và thường cần AM/PM marker.

Không dùng pattern gần giống mà chưa kiểm tra bằng simulate.

### 8.4. Timezone

Nguồn có thể gửi giờ địa phương mà không có offset. Khi đó cần cấu hình timezone để parser hiểu đúng thời điểm:

Nếu không khai báo timezone, date processor dùng UTC. Không nên dựa vào timezone mặc định khi nguồn thực tế gửi giờ địa phương.

~~~http
PUT /_ingest/pipeline/events-date-vietnam
{
  "processors": [
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "yyyy-MM-dd HH:mm:ss"
        ],
        "timezone": "Asia/Ho_Chi_Minh",
        "locale": "ENGLISH"
      }
    }
  ]
}
~~~

Ví dụ đầu vào "2026-11-20 09:30:00" theo Asia/Ho_Chi_Minh tương ứng "2026-11-20T02:30:00Z". Elasticsearch lưu thời điểm theo UTC epoch; khi trả về, date field thường được serialize theo định dạng ISO 8601 UTC.

Nếu input đã có timezone offset rõ ràng, offset trong input xác định thời điểm. timezone option chủ yếu giúp diễn giải input không chứa zone/offset. Không cộng hoặc trừ offset thêm một lần ở ứng dụng sau khi parser đã xử lý.

### 8.5. Locale

Locale cần thiết khi timestamp chứa tên tháng hoặc tên ngày phụ thuộc ngôn ngữ:

Locale mặc định là ENGLISH; khai báo rõ locale khi chuỗi ngày giờ phụ thuộc ngôn ngữ khác.

~~~json
{
  "date": {
    "field": "date_text",
    "target_field": "@timestamp",
    "formats": [
      "dd MMM yyyy"
    ],
    "locale": "ENGLISH"
  }
}
~~~

Ví dụ "20 Nov 2026" phụ thuộc locale để parse từ viết tắt tháng. Chọn locale khớp nguồn. Với dữ liệu đa ngôn ngữ, cân nhắc pipeline riêng theo nguồn/locale thay vì một parser mơ hồ.

### 8.6. Date processor và date mapping

Date processor parse dữ liệu trước khi index. Mapping date của field đích vẫn cần tương thích với giá trị đầu ra. Nếu muốn lưu độ chính xác nano giây, cân nhắc date_nanos và format/nguồn phù hợp.

Date processor không biến một field bất kỳ thành date mapping. Nếu field đã được mapping là keyword trong index hiện tại, việc pipeline ghi timestamp vào đó không tự thay đổi mapping và có thể gây mapping conflict.

### 8.7. Xử lý timestamp lỗi

Một timestamp không parse được có thể làm pipeline thất bại. Có thể dùng processor-level on_failure để đánh dấu document và giữ lại giá trị raw:

~~~http
PUT /_ingest/pipeline/events-date-resilient
{
  "processors": [
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601",
          "yyyy-MM-dd HH:mm:ss"
        ],
        "timezone": "Asia/Ho_Chi_Minh",
        "on_failure": [
          {
            "set": {
              "field": "ingest_error.message",
              "value": "{{_ingest.on_failure_message}}"
            }
          },
          {
            "set": {
              "field": "ingest_error.raw_date",
              "copy_from": "created_at_raw"
            }
          }
        ]
      }
    }
  ]
}
~~~

Trong handler, metadata _ingest.on_failure_message chứa thông tin lỗi của processor. Có thể ghi lại raw date để xử lý sau. Cần mapping phù hợp cho ingest_error và chính sách retention; không đưa toàn bộ raw payload nhạy cảm vào error field.

## 9. Kết hợp năm processor thành pipeline hoàn chỉnh

Ta xây pipeline cho catalog legacy:

1. Gán source_system nếu upstream chưa gửi.
2. Rename legacy_code thành product_id.
3. Convert unit_price thành price và stock_count thành stock.
4. Date parse created_at_raw sang @timestamp.
5. Remove field nguồn và temporary_trace.

~~~http
PUT /_ingest/pipeline/products-normalize-v1
{
  "description": "Normalize legacy product documents before indexing",
  "processors": [
    {
      "set": {
        "if": "ctx.source_system == null",
        "field": "source_system",
        "value": "legacy-catalog"
      }
    },
    {
      "rename": {
        "field": "legacy_code",
        "target_field": "product_id",
        "ignore_missing": false
      }
    },
    {
      "convert": {
        "field": "unit_price",
        "target_field": "price",
        "type": "double"
      }
    },
    {
      "convert": {
        "field": "stock_count",
        "target_field": "stock",
        "type": "integer"
      }
    },
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "yyyy-MM-dd HH:mm:ss",
          "ISO8601"
        ],
        "timezone": "Asia/Ho_Chi_Minh"
      }
    },
    {
      "remove": {
        "field": "legacy_code",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "unit_price",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "stock_count",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "created_at_raw",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "temporary_trace",
        "ignore_missing": true
      }
    }
  ]
}
~~~

Pipeline này giả định các field giá, tồn kho và ngày giờ bắt buộc phải hợp lệ. Nếu nguồn có thể gửi thiếu hoặc sai, hãy thiết kế ignore_missing/on_failure rõ ràng thay vì âm thầm bỏ qua dữ liệu lỗi.

### 9.1. Vì sao thứ tự này?

| Thứ tự | Processor | Lý do |
|---:|---|---|
| 1 | set | Bổ sung metadata khi thiếu |
| 2 | rename | Chuẩn hóa tên định danh |
| 3 | convert | Tạo giá trị numeric đúng kiểu |
| 4 | date | Tạo timestamp chuẩn |
| 5 | remove | Xóa field nguồn sau khi đã dùng |

Nếu remove chạy trước convert/date, dữ liệu nguồn không còn để chuyển đổi. Nếu rename field sang tên khác, các processor sau phải dùng tên mới.

### 9.2. Đầu vào mẫu

~~~json
{
  "legacy_code": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "unit_price": "1299.50",
  "stock_count": "12",
  "category": "keyboard",
  "created_at_raw": "2026-11-20 09:30:00",
  "temporary_trace": "batch-20261120-01"
}
~~~

### 9.3. Kết quả mong đợi

~~~json
{
  "product_id": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "price": 1299.5,
  "stock": 12,
  "category": "keyboard",
  "source_system": "legacy-catalog",
  "@timestamp": "2026-11-20T02:30:00Z"
}
~~~

Giá trị timestamp được chuẩn hóa về cùng một thời điểm UTC. Các field nguồn đã được chuyển đổi hoặc remove.

## 10. Xử lý lỗi: ignore_failure, on_failure và ignore_missing

Pipeline cần phân biệt ba tình huống:

- Field không tồn tại.
- Processor gặp lỗi khi xử lý giá trị tồn tại.
- Một lỗi có thể được xử lý và pipeline tiếp tục theo chính sách.

### 10.1. ignore_missing

ignore_missing thường có trên processor có thể tham chiếu field nguồn như rename, remove, convert hoặc date. Khi bật, field không tồn tại được bỏ qua theo semantics của processor.

Ví dụ:

~~~json
{
  "remove": {
    "field": "debug_payload",
    "ignore_missing": true
  }
}
~~~

Dùng khi field là tùy chọn. Không dùng để che việc upstream bỏ quên một field bắt buộc.

### 10.2. ignore_failure

ignore_failure true cho phép bỏ qua lỗi của processor và tiếp tục các processor tiếp theo:

~~~json
{
  "convert": {
    "field": "optional_rank",
    "type": "integer",
    "ignore_failure": true
  }
}
~~~

Cần thận trọng: nếu conversion thất bại, field có thể vẫn giữ giá trị ban đầu và processor sau có thể nhận dữ liệu không đúng kiểu. Dùng ignore_failure chỉ khi logic sau đó chấp nhận trạng thái này hoặc đã có bước kiểm tra khác.

### 10.3. on_failure ở cấp processor

Có thể xử lý lỗi ngay tại processor:

~~~json
{
  "convert": {
    "field": "unit_price",
    "target_field": "price",
    "type": "double",
    "on_failure": [
      {
        "set": {
          "field": "ingest_error.processor",
          "value": "convert_price"
        }
      },
      {
        "set": {
          "field": "ingest_error.message",
          "value": "{{_ingest.on_failure_message}}"
        }
      }
    ]
  }
}
~~~

Processor on_failure được thực thi khi processor đó lỗi. Sau khi handler xử lý, pipeline có thể tiếp tục với processor tiếp theo. Nếu cần đánh dấu document để kiểm tra, hãy set field trạng thái rõ ràng và mapping nó.

### 10.4. on_failure ở cấp pipeline

Có thể khai báo on_failure ở ngoài danh sách processors để xử lý lỗi không được handler riêng bắt:

~~~http
PUT /_ingest/pipeline/products-with-error-handler
{
  "processors": [
    {
      "convert": {
        "field": "unit_price",
        "target_field": "price",
        "type": "double"
      }
    },
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ]
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest_error.message",
        "value": "{{_ingest.on_failure_message}}"
      }
    },
    {
      "set": {
        "field": "ingest_error.processor",
        "value": "{{_ingest.on_failure_processor_type}}"
      }
    }
  ]
}
~~~

Pipeline-level on_failure xử lý lỗi phát sinh trong pipeline khi chưa được processor-level handler xử lý. Handler nên giữ thông tin đủ để quan sát và sửa dữ liệu, nhưng không nên ghi toàn bộ document nhạy cảm vào error metadata.

### 10.5. Không đánh đồng ignore_missing với ignore_failure

| Option | Trường hợp | Ý nghĩa |
|---|---|---|
| ignore_missing | Field không tồn tại | Bỏ qua thiếu field theo processor |
| ignore_failure | Processor phát sinh lỗi | Bỏ qua lỗi và tiếp tục |
| on_failure | Processor hoặc pipeline lỗi | Chạy chuỗi handler đã định nghĩa |

Một field có thể tồn tại nhưng giá trị không parse được. ignore_missing không giải quyết trường hợp đó. Ngược lại, ignore_failure có thể che lỗi conversion mà hệ thống cần phát hiện.

## 11. Processor condition và Mustache template

### 11.1. if condition

Các processor hỗ trợ tùy chọn if có thể chạy có điều kiện bằng Painless expression:

~~~json
{
  "convert": {
    "if": "ctx.unit_price != null",
    "field": "unit_price",
    "target_field": "price",
    "type": "double"
  }
}
~~~

Có thể dùng condition để xử lý nhiều schema nguồn:

~~~json
{
  "rename": {
    "if": "ctx.legacy_code != null && ctx.product_id == null",
    "field": "legacy_code",
    "target_field": "product_id"
  }
}
~~~

Điều kiện nên ngắn, rõ và tránh logic phức tạp. Nếu pipeline có nhiều nhánh lớn, cân nhắc pipeline riêng theo nguồn hoặc cấu trúc pipeline có mô tả rõ.

### 11.2. Mustache trong set

Set processor hỗ trợ Mustache template để lấy dữ liệu từ context:

~~~json
{
  "set": {
    "field": "audit.message",
    "value": "Imported product {{product_id}} from {{source_system}}"
  }
}
~~~

Không xem Mustache là cách thay thế validation. Nếu field thiếu, nội dung render có thể không như mong đợi. Dùng if hoặc bước kiểm tra trước.

### 11.3. Pipeline parameterization

Pipeline có thể nhận giá trị động qua ingest metadata hoặc các cách truyền context phù hợp với API. Không nên tạo pipeline definition mới cho từng document chỉ để thay một giá trị nhỏ. Với logic cần thay đổi theo request, hãy cân nhắc:

- Đưa giá trị vào document theo schema được kiểm soát.
- Dùng processor if để chọn nhánh.
- Dùng pipeline ID riêng theo nguồn hoặc phiên bản.
- Chỉ dùng script processor khi logic thực sự cần script.

Giữ pipeline definition ổn định giúp quản trị, test và rollback dễ hơn.

## 12. Simulate API: kiểm tra pipeline trước khi index

Không nên đưa pipeline mới vào production khi chưa kiểm tra output. Simulate API cho phép chạy pipeline trên document mẫu mà không ghi document vào index.

### 12.1. Mô phỏng pipeline đã lưu

~~~http
POST /_ingest/pipeline/products-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "legacy_code": "SKU-1001",
        "product_name": "Wireless Keyboard",
        "unit_price": "1299.50",
        "stock_count": "12",
        "category": "keyboard",
        "created_at_raw": "2026-11-20 09:30:00",
        "temporary_trace": "batch-20261120-01"
      }
    }
  ]
}
~~~

verbose true giúp xem kết quả sau từng processor, hữu ích khi xác định bước nào tạo field sai hoặc làm mất dữ liệu.

### 12.2. Mô phỏng pipeline inline

Có thể gửi pipeline definition trực tiếp tới simulate API:

~~~http
POST /_ingest/pipeline/_simulate
{
  "pipeline": {
    "processors": [
      {
        "set": {
          "field": "source_system",
          "value": "manual-test"
        }
      },
      {
        "convert": {
          "field": "stock_count",
          "target_field": "stock",
          "type": "integer"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "stock_count": "15"
      }
    }
  ]
}
~~~

Inline simulation hữu ích khi thử một pipeline nhỏ trước khi tạo stored pipeline.

### 12.3. Test nhiều trường hợp

Một bộ test nên có:

- Document hợp lệ đầy đủ field.
- Field tùy chọn bị thiếu.
- Field bắt buộc bị thiếu.
- Chuỗi numeric hợp lệ.
- Chuỗi numeric không hợp lệ.
- Timestamp ISO 8601.
- Timestamp theo pattern tùy chỉnh.
- Timestamp sai định dạng.
- Target field đã tồn tại.
- Field nguồn đã được rename từ lần xử lý trước.

Không chỉ test một document “đẹp”. Dữ liệu production thường chứa edge cases mà mẫu lý tưởng không thể hiện.

### 12.4. Simulate không kiểm tra mapping đích đầy đủ

Simulate xác minh hành vi processor và document output. Nó không thay thế kiểm tra mapping, index API hoặc Bulk API thật. Sau simulate:

1. Kiểm tra mapping đích.
2. Index một số document thử vào index staging.
3. Kiểm tra mapping conflicts và response.
4. Mới rollout pipeline vào workload thật.

## 13. Gắn pipeline vào Index API và Bulk API

### 13.1. Gọi pipeline theo request

~~~http
POST /products-ingest-lab/_doc?pipeline=products-normalize-v1
{
  "legacy_code": "SKU-2001",
  "product_name": "USB-C Hub",
  "unit_price": "49.90",
  "stock_count": "30",
  "category": "accessory",
  "created_at_raw": "2026-11-21 10:00:00"
}
~~~

Tham số pipeline chỉ định ingest pipeline cần chạy cho request. Pipeline được thực thi trước khi document được index.

### 13.2. Bulk API

~~~http
POST /products-ingest-lab/_bulk?pipeline=products-normalize-v1
{"index":{"_id":"SKU-2002"}}
{"legacy_code":"SKU-2002","product_name":"USB-C Cable","unit_price":"12.50","stock_count":"100","category":"accessory","created_at_raw":"2026-11-21 11:00:00"}
{"index":{"_id":"SKU-2003"}}
{"legacy_code":"SKU-2003","product_name":"Wireless Mouse","unit_price":"25.00","stock_count":"40","category":"accessory","created_at_raw":"2026-11-21 12:00:00"}
~~~

Pipeline query parameter áp dụng cho các operation phù hợp trong bulk request. Kiểm tra item-level errors trong Bulk response; HTTP request có thể trả về thành công nhưng một số item vẫn thất bại.

### 13.3. Default pipeline

Có thể cấu hình index setting index.default_pipeline để pipeline tự chạy khi request không chỉ định pipeline:

~~~http
PUT /products-default-pipeline-lab
{
  "settings": {
    "index.default_pipeline": "products-normalize-v1"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "price": { "type": "double" },
      "stock": { "type": "integer" },
      "@timestamp": { "type": "date" }
    }
  }
}
~~~

Nếu request chỉ định pipeline khác, pipeline trong request có thể thay default pipeline. Giá trị pipeline=_none có thể bỏ qua default pipeline trong request đó; final pipeline, nếu được cấu hình, vẫn chạy.

### 13.4. Final pipeline

index.final_pipeline chỉ định pipeline cuối cùng chạy sau pipeline được chọn bởi request/default pipeline. Final pipeline luôn được áp dụng theo index setting và không thể bị bỏ qua bằng cách đặt pipeline=_none.

Final pipeline hữu ích cho bước chuẩn hóa hoặc kiểm soát bắt buộc mà caller không được tự ý bỏ qua. Tuy nhiên, cần thận trọng vì mọi ingest request vào index đều chịu ảnh hưởng; thay đổi final pipeline có thể tác động toàn bộ producer.

### 13.5. Đọc và xóa pipeline

Đọc pipeline:

~~~http
GET /_ingest/pipeline/products-normalize-v1
~~~

Liệt kê pipeline:

~~~http
GET /_ingest/pipeline
~~~

Xóa pipeline lab:

~~~http
DELETE /_ingest/pipeline/products-normalize-v1
~~~

Chỉ xóa pipeline sau khi xác nhận không còn index setting hoặc producer nào tham chiếu ID đó.

## 14. Java và Spring Data Elasticsearch

### 14.1. Tạo pipeline bằng Elasticsearch Java API Client

Java API Client có request cho ingest pipeline. Ví dụ khái niệm:

~~~java
// PSEUDOCODE: generated builder và model khác nhau theo Elasticsearch Java API Client version.
PutPipelineRequest request = PutPipelineRequest.of(p -> p
    .id("products-normalize-v1")
    .description("Normalize legacy product documents")
    .processors(List.of(
        setProcessor("source_system", "legacy-catalog"),
        renameProcessor("legacy_code", "product_id"),
        convertProcessor("unit_price", "price", "double"),
        convertProcessor("stock_count", "stock", "integer"),
        dateProcessor(
            "created_at_raw",
            "@timestamp",
            List.of("yyyy-MM-dd HH:mm:ss", "ISO8601"),
            "Asia/Ho_Chi_Minh"
        ),
        removeProcessor(List.of(
            "legacy_code",
            "unit_price",
            "stock_count",
            "created_at_raw",
            "temporary_trace"
        ))
    ))
);

client.ingest().putPipeline(request);
~~~

Đây là pseudocode mô tả cấu trúc. Tên processor model, generated builder, cách tạo map cấu hình và overload của putPipeline phụ thuộc phiên bản client. Dùng REST JSON làm hợp đồng đối chiếu và kiểm tra JSON request thực tế trước khi triển khai.

### 14.2. Index document qua pipeline

Pseudocode với Java API Client:

~~~java
// PSEUDOCODE: xác nhận builder index/pipeline theo client version.
IndexRequest<ProductInput> request = IndexRequest.of(i -> i
    .index("products-ingest-lab")
    .id("SKU-2001")
    .pipeline("products-normalize-v1")
    .document(input)
);

IndexResponse response = client.index(request);
~~~

Ứng dụng gửi document raw và chỉ định pipeline ID. Elasticsearch chuẩn hóa document trước khi index.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch có ElasticsearchOperations và repository abstraction. Với ingest pipeline:

- Tạo pipeline qua Elasticsearch Java API Client hoặc API quản trị phù hợp.
- Khi index, truyền pipeline ID qua request options/API hỗ trợ trong phiên bản Spring Data đang dùng.
- Nếu abstraction hiện tại không expose pipeline parameter, dùng Elasticsearch Java API Client trực tiếp cho thao tác index đó.
- Không tự chạy cùng logic chuẩn hóa ở cả ứng dụng và ingest pipeline nếu không có hợp đồng rõ; có thể dẫn đến convert hoặc rename hai lần.

Một service thường có cấu trúc:

1. Validate request đầu vào ở application boundary.
2. Chọn pipeline ID từ allowlist theo loại nguồn.
3. Gửi document raw qua Index/Bulk API.
4. Kiểm tra item-level errors.
5. Map response và correlation ID cho observability.

### 14.4. Pipeline ID không phải dữ liệu do client tự do chọn

Không nhận bất kỳ pipeline ID nào từ user cuối. API nên ánh xạ loại nguồn hoặc phiên bản schema sang pipeline ID được cấu hình sẵn. Điều này ngăn client gọi pipeline ngoài phạm vi nghiệp vụ và tránh tạo dependency vào tên pipeline nội bộ.

## 15. Thiết kế pipeline có thể vận hành lâu dài

### 15.1. Idempotence và retry

Bulk request có thể được retry sau timeout hoặc lỗi mạng. Pipeline nên có hành vi ổn định khi cùng document được gửi lại:

- set với override false nếu chỉ bổ sung default.
- rename với ignore_missing true nếu nguồn có thể đã được chuẩn hóa trước, nhưng phải xử lý xung đột target.
- convert có thể lặp lại với giá trị đã là kiểu đích nếu processor hỗ trợ conversion đó.
- remove với ignore_missing true giúp retry không lỗi khi field đã bị xóa.
- date parser cần chấp nhận định dạng đầu vào thực tế và tránh parse nhầm timestamp đã chuẩn hóa.

Không giả định mọi pipeline tự động idempotent. Thiết kế retry dựa trên contract dữ liệu và kiểm tra simulate nhiều lần với output của lần trước.

### 15.2. Version hóa pipeline

Dùng ID rõ ràng như:

- products-normalize-v1
- products-normalize-v2
- events-normalize-v1

Quy trình thay đổi:

1. Tạo ID version mới.
2. Simulate bộ test cũ và test mới.
3. Index thử vào staging.
4. So sánh document output và mapping.
5. Chuyển producer/index setting sang version mới.
6. Theo dõi lỗi ingest và latency.
7. Giữ version cũ trong thời gian rollback cần thiết.
8. Xóa version cũ khi không còn caller.

PUT cùng ID cập nhật pipeline hiện tại; caller có thể chịu logic mới ngay sau khi thay đổi được áp dụng. Dùng version ID riêng giảm rủi ro rollout bất ngờ.

### 15.3. Tách pipeline theo nguồn

Nếu nguồn A gửi ISO 8601 và nguồn B gửi ngày dạng dd/MM/yyyy, không nên tạo một pipeline có quá nhiều nhánh mơ hồ. Có thể dùng pipeline riêng theo source contract, hoặc một pipeline chính có điều kiện rõ ràng.

### 15.4. Chọn field nào giữ lại

Mỗi field nên có mục đích:

- Field chuẩn hóa phục vụ query/aggregation.
- Field raw cần cho audit hoặc replay.
- Field tạm chỉ dùng để chuyển đổi.
- Field nhạy cảm cần loại bỏ hoặc giảm độ chính xác.

Không xóa field raw trước khi xác nhận giá trị đích được tạo thành công nếu dữ liệu nguồn cần cho recovery.

### 15.5. Quan sát và theo dõi lỗi

Theo dõi:

- Tỷ lệ Bulk item thất bại.
- Lỗi processor theo type/tag.
- Số document đi qua on_failure.
- Latency ingest và throughput.
- Mapping conflicts.
- Tỷ lệ document thiếu field chuẩn hóa.
- Số lượng field lỗi theo source system/schema version.

Dùng processor tag/description để nhận diện bước trong log và lỗi. Tránh lưu raw payload hoặc thông tin cá nhân vào error field.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| rename thất bại vì field không tồn tại | Nguồn không gửi field bắt buộc | Kiểm tra schema hoặc dùng ignore_missing có chủ đích |
| rename báo target đã tồn tại | Target field có giá trị và override false | Quy định nguồn nào được ưu tiên; dùng override true chỉ khi cần |
| convert báo lỗi parse | Chuỗi không phải số/boolean hợp lệ | Validate upstream, on_failure hoặc quarantine policy |
| mapping conflict sau convert | Mapping đích không đúng kiểu | Kiểm tra mapping trước khi index |
| date processor không parse được | Format hoặc timezone không khớp | Kiểm tra formats, locale và simulate |
| Timestamp lệch giờ | Diễn giải giờ địa phương sai timezone | Khai báo timezone IANA theo nguồn |
| Field raw vẫn còn | Chưa có remove hoặc remove sai path | Kiểm tra thứ tự và field path |
| Field bị xóa trước khi convert | Processor remove đứng quá sớm | Đưa remove về cuối pipeline |
| Pipeline thất bại khi thiếu field tùy chọn | ignore_missing chưa được bật | Bật theo đúng contract dữ liệu |
| Lỗi conversion bị che | Dùng ignore_failure không kiểm soát | Ghi nhận lỗi hoặc dùng on_failure |
| Bulk trả HTTP 200 nhưng một số document lỗi | Bulk item-level errors | Kiểm tra response.errors và từng item |
| Request không chạy pipeline mong muốn | Pipeline ID sai hoặc default/request setting khác | Kiểm tra tham số pipeline và index settings |
| Pipeline mới ảnh hưởng toàn bộ producer | Cập nhật cùng pipeline ID dùng chung | Version ID và rollout có kiểm soát |
| Pipeline lặp lại làm mất dữ liệu | Rename/set/remove không idempotent theo schema | Test retry và xử lý target collision |
| Simulate pass nhưng index thất bại | Mapping hoặc ingest/index integration chưa phù hợp | Test trên staging index với mapping thật |
| Ingest latency tăng | Nhiều processor/script hoặc parse phức tạp | Đo từng bước, giảm logic và chuẩn hóa ở nguồn |

## 17. Checklist trước khi đưa vào production

- [ ] Đã xác định schema đầu vào và schema đầu ra.
- [ ] Mapping index đích khớp kiểu dữ liệu sau pipeline.
- [ ] Processor chạy đúng thứ tự phụ thuộc.
- [ ] set có override phù hợp.
- [ ] rename xử lý target collision và missing field.
- [ ] remove chỉ xóa field không còn cần.
- [ ] convert kiểm tra miền giá trị và kiểu dữ liệu.
- [ ] date formats khớp mọi định dạng nguồn hợp lệ.
- [ ] Timezone và locale được xác định theo nguồn.
- [ ] on_failure/ignore_failure phản ánh chính sách lỗi.
- [ ] Simulate có verbose và test cả dữ liệu lỗi.
- [ ] Đã test Bulk item-level errors.
- [ ] Pipeline ID được quản lý/version hóa.
- [ ] Default/final pipeline được hiểu rõ.
- [ ] Retry không gây mất dữ liệu hoặc lỗi không kiểm soát.
- [ ] Field nhạy cảm được xử lý theo privacy policy.
- [ ] Đã đo ingest throughput và latency.
- [ ] Có rollback plan và người sở hữu pipeline.

## 18. Câu hỏi tự kiểm tra

1. Ingest pipeline chạy ở thời điểm nào trong vòng đời index document?
2. Processor có chạy song song hay tuần tự?
3. set khác rename ở hành vi nào?
4. override false của set có ý nghĩa gì?
5. Rename có tự chuyển kiểu field không?
6. Khi target_field đã tồn tại, rename xử lý thế nào?
7. ignore_missing khác ignore_failure ra sao?
8. Remove processor có thể xóa nhiều field như thế nào?
9. Convert string sang double cần chú ý những trường hợp lỗi nào?
10. Convert có tự thay đổi mapping không?
11. Date processor cần những thông tin nào để parse timestamp?
12. timezone ảnh hưởng thế nào với timestamp không có offset?
13. Khi input đã có offset, có nên cộng thêm timezone offset ở ứng dụng không?
14. Vì sao phải remove field raw sau khi đã chuyển đổi thay vì trước đó?
15. Simulate API giúp phát hiện vấn đề gì và không thay thế kiểm tra nào?
16. Default pipeline khác final pipeline ra sao?
17. Vì sao HTTP 200 của Bulk API chưa chắc mọi item thành công?
18. on_failure có thể dùng để ghi nhận metadata lỗi nào?
19. Vì sao cần version hóa pipeline ID?
20. Pipeline nên được thiết kế thế nào để chịu được retry?

### Bài tập tình huống

Một hệ thống catalog nhận dữ liệu từ ba nguồn:

- Hệ thống cũ gửi legacy_code, unit_price dạng string và created_at theo giờ Việt Nam.
- Partner API gửi productCode, price dạng numeric và timestamp ISO 8601 có offset.
- Batch import gửi stock_count dạng string, có thể thiếu category và chứa temporary_trace.

Hãy thiết kế:

1. Mapping đích thống nhất.
2. Pipeline cho từng source contract hoặc một pipeline điều kiện rõ ràng.
3. set default category/source metadata khi được phép.
4. rename mã sản phẩm về product_id.
5. convert giá và tồn kho.
6. date parse theo format/timezone chính xác.
7. remove temporary_trace và field raw sau khi chuyển đổi.
8. on_failure cho conversion/date lỗi.
9. Simulate test với dữ liệu thiếu, sai format và target collision.
10. Versioning, Bulk API rollout và rollback.
11. Kiểm tra mapping conflict, privacy và ingest latency.

Giải thích vì sao không nên dùng ignore_failure cho mọi processor và vì sao mapping cần được thiết kế theo output cuối cùng của pipeline.

## 19. Tài liệu tham khảo

- [Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines) — khái niệm pipeline, processor, simulate và cách áp dụng.
- [Set processor](https://www.elastic.co/docs/reference/enrich-processor/set-processor) — gán giá trị cho field.
- [Rename processor](https://www.elastic.co/docs/reference/enrich-processor/rename-processor) — di chuyển field và xử lý target collision.
- [Remove processor](https://www.elastic.co/docs/reference/enrich-processor/remove-processor) — loại field khỏi document.
- [Convert processor](https://www.elastic.co/docs/reference/enrich-processor/convert-processor) — chuyển đổi kiểu dữ liệu.
- [Date processor](https://www.elastic.co/docs/reference/enrich-processor/date-processor) — parse ngày giờ, formats, timezone và locale.
- [Simulate pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate) — mô phỏng pipeline trên document mẫu.
- [Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index) — index document và chọn pipeline.
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk) — ingest nhiều document và kiểm tra item-level errors.

**Tiêu chí hoàn thành:** Người học xây dựng được ingest pipeline dùng set, rename, remove, convert và date theo đúng thứ tự; xử lý được field thiếu, target collision, dữ liệu sai kiểu và timestamp đa định dạng; mô phỏng pipeline trước khi index; gắn pipeline vào Index/Bulk API hoặc default/final pipeline; đồng thời thiết kế mapping, error handling, versioning, retry và tích hợp Java/Spring Data Elasticsearch có kiểm soát.

