# Reindex với alias và xử lý thay đổi trong thời gian chuyển đổi

Khi cần đổi mapping, analyzer, số primary shard hoặc cấu trúc document, Elasticsearch thường yêu cầu tạo index mới rồi chuyển dữ liệu từ index cũ sang. API `_reindex` giúp sao chép document, còn alias cho phép ứng dụng tiếp tục dùng một tên logic ổn định trong lúc thay index vật lý.

Phần khó nhất là xử lý các thay đổi phát sinh trong khi reindex đang chạy. `_reindex` đọc dữ liệu nguồn theo một search context; nó không tự theo dõi mọi lần insert, update hoặc delete xảy ra sau khi quá trình đọc bắt đầu. Nếu ứng dụng vẫn ghi vào index cũ, index mới có thể thiếu document mới hoặc chứa giá trị cũ. Vì vậy, cần phối hợp reindex với maintenance window, CDC/outbox hoặc một cơ chế đồng bộ có version ordering trước khi chuyển alias.

## 1. Mô hình index vật lý và alias

Ứng dụng nên truy cập index qua alias ổn định thay vì gắn trực tiếp vào tên index vật lý:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Index cũ | `products-v1` | Đang phục vụ traffic trước migration |
| Index mới | `products-v2` | Nhận dữ liệu đã reindex với mapping/settings mới |
| Read alias | `products-read` | Tên logic để ứng dụng tìm kiếm |
| Write alias | `products-write` | Tên logic để ứng dụng ghi document |

Với index duy nhất, một alias có thể vừa đọc vừa ghi nếu được cấu hình `is_write_index` phù hợp. Tách read alias và write alias giúp kiểm soát rõ hơn, nhất là khi có nhiều index hoặc data stream.

```mermaid
flowchart LR
    APP[Application] --> RA[products-read]
    APP --> WA[products-write]
    RA --> OLD[products-v1]
    WA --> OLD
    OLD -->|_reindex| NEW[products-v2]
    CDC[CDC / outbox] --> NEW
    NEW -->|atomic alias switch| RA2[products-read]
    NEW --> WA2[products-write]
```

Trước cutover, cả hai alias có thể trỏ đến `products-v1`. Sau cutover, alias được chuyển sang `products-v2` trong một request `_aliases`. Ứng dụng vẫn gọi cùng tên alias, không cần đổi index name trong mọi service.

Alias không phải bản sao dữ liệu và cũng không tự đồng bộ hai index. Alias chỉ định tuyến request đến index được cấu hình tại thời điểm request được thực thi.

## 2. Khi nào cần reindex?

Các trường hợp thường cần tạo index mới:

- Đổi kiểu field, ví dụ `text` sang `keyword`, `integer` sang `long` hoặc `object` sang `nested`.
- Thay analyzer hoặc normalizer làm thay đổi token đã được lập chỉ mục.
- Thay đổi cấu trúc document hoặc tên field bằng ingest pipeline/script.
- Thay đổi số primary shard hoặc topology index theo kế hoạch capacity.
- Chuẩn hóa dữ liệu cũ, bổ sung field được tính toán hoặc loại bỏ dữ liệu không còn dùng.
- Tạo index theo schema version mới để triển khai thay đổi ứng dụng an toàn.

Một số thay đổi settings có thể thực hiện trực tiếp trên index hiện tại; không phải mọi thay đổi đều cần reindex. Trước khi tạo index mới, xác định thay đổi có thực sự bất tương thích và kiểm tra giới hạn cập nhật mapping/settings của phiên bản Elasticsearch đang chạy.

## 3. Chuẩn bị index đích trước khi chạy `_reindex`

`_reindex` sao chép document từ source sang destination; nó không tự sao chép đầy đủ settings, mappings, aliases, lifecycle policy hoặc template của source. Hãy tạo index đích trước với cấu hình mong muốn.

Ví dụ tạo index mới với mapping đã chuẩn hóa:

```http
PUT products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" },
      "source_version": { "type": "long" }
    }
  }
}
```

Các giá trị shard, replica và refresh interval là ví dụ. Chọn theo kích thước dữ liệu, throughput, khả năng chịu lỗi và nhu cầu search visibility. Nếu cần analyzer tùy chỉnh, khai báo analyzer trong `settings.analysis` trước khi tạo mapping field tham chiếu đến analyzer đó.

Kiểm tra mapping và settings sau khi tạo:

```http
GET products-v2/_mapping
GET products-v2/_settings
```

Không chạy reindex trước khi xác nhận index đích có đúng field type, analyzer, dynamic policy và alias/write policy. Nếu source chứa field không tương thích với mapping đích, bulk reindex có thể tạo nhiều item failure.

## 4. Chụp trạng thái ban đầu của alias

Trước migration, ghi nhận alias hiện tại và index vật lý:

```http
GET _alias/products-read
GET _alias/products-write
GET _cat/indices/products-*?v
```

Nếu alias chưa tồn tại, có thể tạo alias trỏ đến index cũ:

```http
POST _aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Nếu alias đã tồn tại và đang được dùng, không tạo lại một cách tùy tiện. Kiểm tra toàn bộ index đích của alias, write index hiện tại và các ứng dụng đang sử dụng tên alias.

Với một alias trỏ đến nhiều index, cần chỉ định write index rõ ràng. Request ghi vào alias có nhiều index mà không có write index phù hợp có thể bị từ chối.

## 5. Chạy reindex đồng bộ hoặc bất đồng bộ

### Reindex đơn giản

Với dữ liệu nhỏ và thời gian thực thi ngắn, có thể chờ API hoàn tất:

```http
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Response có các thông tin như `total`, `created`, `updated`, `deleted`, `batches`, `version_conflicts`, `noops`, `failures` và `took`. Kiểm tra `failures` và `version_conflicts`, không chỉ nhìn `created`.

### Chạy reindex dưới dạng task

Với dữ liệu lớn, chạy bất đồng bộ để nhận task ID và theo dõi tiến độ:

```http
POST _reindex?wait_for_completion=false&slices=auto&requests_per_second=1500
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

`wait_for_completion=false` trả về task ID để theo dõi. `slices=auto` cho phép Elasticsearch chia công việc theo shard để chạy song song; hiệu quả thực tế phụ thuộc số shard, kích thước document, CPU, disk và workload hiện tại. `requests_per_second` giới hạn tốc độ reindex để giảm ảnh hưởng đến cluster.

Ví dụ response khởi tạo:

```json
{
  "task": "node-01:123456"
}
```

Theo dõi task:

```http
GET _tasks/node-01:123456
```

Hoặc liệt kê các task reindex:

```http
GET _tasks?detailed=true&actions=*reindex
```

Khi cần giảm hoặc tăng tốc độ, dùng rethrottle API với task ID:

```http
POST _reindex/node-01:123456/_rethrottle?requests_per_second=500
```

Giá trị `-1` có thể được dùng để bỏ giới hạn tốc độ ở các phiên bản hỗ trợ. Hãy kiểm tra API reference của phiên bản đang chạy trước khi áp dụng.

### Hủy task

Nếu task gây ảnh hưởng lớn hoặc chạy sai cấu hình:

```http
POST _tasks/node-01:123456/_cancel
```

Cancellation diễn ra bất đồng bộ. Kiểm tra task đã dừng và kiểm tra index đích trước khi chạy lại. Một lần reindex bị hủy có thể để lại dữ liệu một phần; cần xóa/recreate index đích hoặc có chiến lược resume rõ ràng. Không coi task đã cancel là index đích sạch.

## 6. Lọc và biến đổi dữ liệu trong lúc reindex

Có thể giới hạn document nguồn bằng query:

```http
POST _reindex
{
  "source": {
    "index": "products-v1",
    "query": {
      "term": {
        "status": "ACTIVE"
      }
    }
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Có thể đổi tên field, thêm field hoặc chuẩn hóa dữ liệu bằng script:

```http
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.product_id = ctx._id; ctx._source.remove('legacy_name');"
  }
}
```

Script được thực thi cho mỗi document và có thể làm tăng đáng kể chi phí. Kiểm thử với một tập dữ liệu nhỏ, xác nhận kiểu dữ liệu và kiểm tra `failures` trước khi chạy trên toàn index.

Không dùng script reindex để thay thế một pipeline chuyển đổi phức tạp mà không đánh giá khả năng retry, tính deterministic và khả năng chạy lại. Script nên cho cùng kết quả với cùng input để migration có thể kiểm chứng.

## 7. `_reindex` không tự đồng bộ thay đổi phát sinh sau khi bắt đầu

Đây là điểm quan trọng nhất của migration có traffic ghi liên tục. Reindex đọc document từ source theo search/scroll context. Nó không đăng ký lắng nghe mọi thay đổi về sau và không tự sao chép các update/delete mới vào destination.

Ví dụ một race condition:

1. Reindex đọc document `p-100` với `price=100` từ source.
2. Ứng dụng cập nhật source thành `price=120`.
3. CDC ghi `price=120` vào index đích.
4. Reindex gửi bản đã đọc trước đó `price=100` đến destination sau CDC.
5. Destination có thể quay về giá trị cũ `price=100`.

Delete cũng có rủi ro: nếu CDC xóa document khỏi destination trước khi reindex gửi bản snapshot cũ, reindex có thể tạo lại document đã xóa. Do đó, không được mặc định chạy reindex và CDC song song là an toàn nếu không có ordering/version guard hoặc cơ chế replay được thiết kế rõ.

## 8. Chiến lược xử lý thay đổi trong thời gian reindex

### Chiến lược A: Tạm dừng ghi trong maintenance window

Đây là cách đơn giản nhất nếu có thể chấp nhận downtime ghi:

1. Thông báo maintenance và ngừng nhận các thao tác ghi mới ở tầng ứng dụng.
2. Chờ request ghi đang chạy hoàn tất.
3. Chặn ghi vào index cũ nếu cần bảo vệ ở tầng Elasticsearch.
4. Chạy reindex từ index cũ sang index mới.
5. Kiểm tra count, mapping, dữ liệu mẫu và query.
6. Chuyển read/write alias sang index mới trong một request atomic.
7. Xác nhận ứng dụng ghi/đọc thành công rồi mở lại traffic ghi.

Có thể đặt write block ở index cũ như lớp bảo vệ bổ sung:

```http
PUT products-v1/_settings
{
  "index.blocks.write": true
}
```

Write block sẽ từ chối các thao tác ghi trực tiếp vào index cũ, bao gồm thao tác đi qua write alias trỏ đến index đó. Nó không tự dừng producer ở database hoặc queue. Cần điều phối tầng ứng dụng và consumer trước khi bật block.

Nếu cần cho phép ghi lại vào index cũ trong rollback, có thể gỡ block theo kế hoạch:

```http
PUT products-v1/_settings
{
  "index.blocks.write": null
}
```

Ưu điểm là thứ tự dễ kiểm soát. Nhược điểm là thời gian ngừng ghi kéo dài theo thời gian reindex và validation.

### Chiến lược B: Buffer CDC/outbox rồi replay sau reindex

Đây là lựa chọn phù hợp khi hệ thống phải tiếp tục nhận ghi:

1. Xác định watermark T0 bằng cơ chế snapshot/CDC nhất quán của nguồn.
2. Bắt đầu capture insert/update/delete từ T0 vào durable log hoặc outbox stream.
3. Chạy reindex từ index cũ sang index mới.
4. Trong lúc reindex, buffer CDC nhưng chưa áp dụng vào index mới để tránh race với snapshot copy.
5. Khi reindex hoàn tất, phát lại CDC từ T0 theo thứ tự của từng document.
6. Tiếp tục consumer đến khi bắt kịp log tail.
7. Tạo barrier T1; nếu cần consistency nghiêm ngặt, tạm dừng ghi ngắn hạn và chờ mọi event đến T1 được áp dụng.
8. Chuyển alias và tiếp tục CDC vào index mới.

Điều kiện bắt buộc là log/queue giữ đủ event trong suốt thời gian reindex và replay. Nếu retention hết trước khi consumer đọc xong, phải có quy trình snapshot/recovery lại.

### Chiến lược C: Ghi song song có source version guard

Có thể áp dụng CDC và reindex đồng thời nếu mọi thao tác ghi mang source version có thứ tự đơn điệu theo document. Elasticsearch hỗ trợ external versioning để từ chối thao tác có version cũ hơn document hiện tại.

Ví dụ bulk index action:

```http
POST _bulk
{"index":{"_index":"products-v2","_id":"p-100","version":43,"version_type":"external_gte"}}
{"product_id":"p-100","price":120,"source_version":43}
```

Nếu CDC version 43 đã ghi trước, một bản reindex version 42 đến sau sẽ bị từ chối. Nếu version 42 đến trước, version 43 có thể ghi đè đúng trạng thái mới hơn. `external_gte` cho phép version bằng nhau; chọn `external` nếu cần từ chối cả trường hợp trùng version và thiết kế retry phù hợp.

Không phải mọi cách reindex đều tự mang version nguồn. `_reindex` mặc định không biết revision nghiệp vụ trong `_source`; nếu dùng version guard, cần bảo đảm source document có version đáng tin cậy và cấu hình versioning/đích phù hợp với API. Không dùng `_seq_no` của source index làm version nghiệp vụ cho index đích.

Đặc biệt, external version guard với thao tác delete cần xử lý tombstone. Nếu delete event xóa hẳn document trước khi reindex tạo lại bản cũ, destination không còn version hiện tại để so sánh. Có thể giữ tombstone document mang source version hoặc buffer/replay delete sau reindex. Chỉ chọn chiến lược concurrent apply sau khi kiểm thử cả insert, update, delete và event đến sai thứ tự.

## 9. Kiểm soát conflict và dữ liệu đã tồn tại ở destination

Nếu destination đã có document cùng `_id`, reindex có thể ghi đè theo semantics của `version_type` và `op_type`. Cần chọn rõ hành vi:

| Tùy chọn | Hành vi | Khi phù hợp |
|---|---|---|
| Mặc định (`internal`) | Dùng internal version của Elasticsearch; document đích có thể bị cập nhật | Destination mới, chưa có dữ liệu ghi song song |
| `op_type: create` | Chỉ tạo document nếu ID chưa tồn tại; conflict nếu đã có | Tránh reindex ghi đè document đã được CDC ghi trước, với lưu ý về delete/tombstone |
| `version_type: external` | Chỉ chấp nhận version lớn hơn version hiện tại | Source version có thứ tự và được chuyển chính xác |
| `version_type: external_gte` | Chấp nhận version lớn hơn hoặc bằng version hiện tại | Replay cùng version cần idempotent và payload cùng version phải bất biến |

Ví dụ dùng `op_type: create`:

```http
POST _reindex
{
  "source": { "index": "products-v1" },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  },
  "conflicts": "proceed"
}
```

`conflicts: proceed` cho phép tiếp tục khi có version conflict nhưng response vẫn phải được kiểm tra. Không coi conflict là thành công vô điều kiện: conflict có thể là document đã được CDC ghi đúng phiên bản mới, nhưng cũng có thể là dữ liệu trùng hoặc trạng thái không mong muốn. `op_type: create` không tự giải quyết delete đã xảy ra trước khi reindex tạo document.

## 10. Chuyển alias atomic

Sau khi index mới đã được kiểm tra và luồng thay đổi đã bắt kịp, chuyển alias bằng một request `_aliases`. Các thao tác remove/add trong cùng request được áp dụng như một thay đổi cluster state nguyên tử.

Ví dụ chuyển cả read và write alias:

```http
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    },
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-write"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Nếu alias hiện tại có nhiều index, phải mô tả đầy đủ các hành động và write index mong muốn. Tránh remove alias khỏi một index không đúng hoặc thêm index mới mà quên bỏ write index cũ.

Sau cutover, kiểm tra:

```http
GET _alias/products-read
GET _alias/products-write
GET _cat/indices/products-*?v
```

Sau đó chạy smoke test đọc và ghi qua alias, kiểm tra document ID, mapping và kết quả search. Alias swap không tự bảo đảm mọi request đang chạy trước thời điểm chuyển đã hoàn tất; hãy drain request hoặc xử lý retry/in-flight write theo thiết kế ứng dụng.

## 11. Validation trước và sau cutover

Không chỉ dựa vào số `created` trong reindex response. Nên kiểm tra nhiều lớp:

| Kiểm tra | Mục đích |
|---|---|
| Document count | Phát hiện chênh lệch số lượng tổng thể |
| ID/key sampling | Phát hiện document thiếu, trùng hoặc sai ID |
| Field checksum/hash | So sánh nội dung quan trọng giữa source và destination |
| Source version | Xác nhận destination không lùi về trạng thái cũ |
| Delete/tombstone | Xác nhận document đã xóa không bị phục hồi |
| Mapping/settings | Xác nhận index đích đúng schema và analyzer |
| Query regression | Xác nhận search, sort, aggregation và filter vẫn đúng |
| CDC lag/failure | Xác nhận mọi event đến watermark cutover đã được áp dụng |
| Cluster health | Xác nhận shard active và không có lỗi nghiêm trọng |

Đếm document sơ bộ:

```http
GET products-v1/_count
GET products-v2/_count
```

Nếu destination dùng soft-delete, filter hoặc biến đổi dữ liệu, count cần so sánh trên cùng tập logic. Count bằng nhau không chứng minh mọi document có nội dung đúng.

Có thể lấy mẫu document theo ID:

```http
GET products-v1/_doc/p-100
GET products-v2/_doc/p-100
```

So sánh field nghiệp vụ, source version, trạng thái và các field đã được transform. Với dữ liệu lớn, nên chia partition/hash để đối soát có hệ thống thay vì chỉ kiểm tra vài document ngẫu nhiên.

## 12. Rollback sau khi chuyển alias

Giữ index cũ trong một khoảng thời gian quan sát. Nếu phát hiện lỗi mapping hoặc query sau cutover, có thể chuyển alias trở lại index cũ bằng một request atomic tương tự.

Tuy nhiên, rollback alias không tự khôi phục dữ liệu mới đã được ghi vào index v2 sau cutover. Trước khi rollback, cần biết:

- Ứng dụng có tiếp tục ghi vào `products-v2` sau cutover không?
- Các thay đổi đó còn trong CDC/outbox để phát lại vào `products-v1` không?
- Có dual-write hoặc reverse sync được kiểm chứng không?
- Có thể chấp nhận mất các write mới trong khoảng thời gian nào không?

Nếu index cũ vẫn được đồng bộ song song trong thời gian rollback window, rollback đơn giản hơn nhưng làm tăng chi phí ghi và độ phức tạp. Nếu không giữ đồng bộ, phải replay các thay đổi mới vào index cũ trước hoặc ngay sau khi chuyển alias về. Không xóa index v1 cho đến khi rollback window kết thúc và dữ liệu đã được xác nhận.

## 13. Giám sát và điều tiết reindex

Reindex cạnh tranh CPU, disk I/O, heap, network và search/indexing thread pool với workload production. Cần theo dõi:

- Task progress: `total`, `created`, `updated`, `batches`, `version_conflicts`, `failures`.
- Thời gian chạy và tốc độ document/giây.
- CPU, heap, GC và disk latency.
- Search/write thread pool queue và rejected.
- CDC lag, queue depth và DLQ.
- Search latency và error rate của ứng dụng đang phục vụ.

Điều chỉnh tốc độ:

```http
POST _reindex/node-01:123456/_rethrottle?requests_per_second=300
```

Giảm `requests_per_second` khi production latency hoặc rejection tăng. Chỉ tăng tốc khi cluster còn capacity và CDC consumer vẫn theo kịp. `slices=auto` không phải lúc nào cũng nhanh hơn; quá nhiều slice có thể tăng overhead và cạnh tranh tài nguyên.

Nếu reindex gây ảnh hưởng người dùng, ưu tiên giảm throttle/concurrency hoặc tạm dừng theo runbook trước khi tăng tài nguyên cluster. Không tự ý restart node đang chạy reindex để “làm mới” task.

## 14. Quy trình migration hoàn chỉnh

Một quy trình triển khai có kiểm soát có thể chia thành các giai đoạn:

1. **Khảo sát:** xác định source index, alias, mapping hiện tại, dung lượng, write rate và yêu cầu downtime.
2. **Thiết kế đích:** tạo mapping/settings/index template cho index version mới.
3. **Chọn consistency strategy:** maintenance window, CDC buffer/replay hoặc concurrent version guard.
4. **Chuẩn bị capture:** nếu dùng CDC, xác định watermark T0, durable retention và cách xử lý delete.
5. **Chạy reindex:** chọn slices, throttle, filter/script nếu cần; nhận task ID.
6. **Theo dõi:** kiểm tra task progress, failures, conflicts và cluster workload.
7. **Catch-up:** replay CDC hoặc đồng bộ delta đến watermark T1; xử lý toàn bộ DLQ theo chính sách.
8. **Validation:** đối chiếu count, ID, content, source version, delete, mapping và query.
9. **Cutover:** drain in-flight writes nếu cần, swap read/write alias atomic và xác minh smoke test.
10. **Observe:** theo dõi latency, error rate, CDC lag và dữ liệu sau cutover.
11. **Rollback window:** giữ index cũ và cách đồng bộ ngược nếu cần rollback.
12. **Cleanup:** chỉ xóa index cũ sau khi hết thời gian rollback và được chủ sở hữu dữ liệu xác nhận.

## 15. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Index mới thiếu document mới phát sinh | Reindex không theo dõi insert sau khi bắt đầu | Replay CDC/outbox hoặc chạy catch-up delta |
| Document mới bị ghi đè bằng dữ liệu cũ | Reindex và CDC ghi cùng document không có version guard | Buffer/replay sau reindex hoặc dùng source version có thứ tự |
| Document đã xóa xuất hiện lại | Reindex gửi snapshot cũ sau delete | Replay delete sau reindex, dùng tombstone/version guard |
| Reindex trả nhiều `failures` | Mapping mismatch, script lỗi hoặc resource rejection | Phân loại item lỗi, sửa mapping/script và chạy lại có kiểm soát |
| `version_conflicts` tăng | Destination có document cùng ID/version hoặc CDC đã ghi trước | Kiểm tra source version và nội dung; không bỏ qua mù quáng |
| Task reindex chậm | Throttle thấp, shard nhiều, disk/CPU bận | Đo capacity, điều chỉnh throttle/slices |
| Task bị cancel nhưng index đích vẫn có dữ liệu | Cancellation không rollback các batch đã ghi | Xóa/recreate destination hoặc resume theo chiến lược đã kiểm chứng |
| Alias trỏ sai write index | Cấu hình `is_write_index` thiếu hoặc nhiều index | Đọc `_alias`, sửa bằng một `_aliases` request atomic |
| Rollback xong bị mất write mới | Index cũ không được đồng bộ sau cutover | Replay CDC/reverse sync trước khi phục vụ traffic |

## 16. Checklist trước khi hoàn tất cutover

- [ ] Source index và alias hiện tại đã được ghi nhận.
- [ ] Destination index đã được tạo với mapping/settings đúng.
- [ ] Đã chọn và kiểm thử chiến lược xử lý write trong thời gian reindex.
- [ ] CDC/outbox watermark và retention được xác nhận nếu dùng.
- [ ] Reindex task hoàn tất và `failures` đã được xử lý.
- [ ] Version conflict đã được giải thích, không bỏ qua tùy tiện.
- [ ] Update và delete trong thời gian chuyển đổi đã được catch-up.
- [ ] Destination đã được đối soát count, key, content và source version.
- [ ] Query, sort, aggregation và analyzer đã được regression test.
- [ ] CDC lag đạt ngưỡng cutover; DLQ có quyết định xử lý.
- [ ] In-flight write đã được drain hoặc có cơ chế xử lý an toàn.
- [ ] Read/write alias được chuyển trong một `_aliases` request atomic.
- [ ] Smoke test đọc/ghi qua alias mới thành công.
- [ ] Index cũ được giữ lại cùng kế hoạch rollback/catch-up.
- [ ] Chỉ cleanup index cũ sau khi rollback window kết thúc.

Reindex giúp chuyển document sang schema mới, còn alias giúp giữ tên truy cập ổn định cho ứng dụng. Để migration không làm mất hoặc lùi dữ liệu, phải xử lý riêng các thay đổi phát sinh sau khi reindex bắt đầu: tạm dừng ghi, buffer/replay CDC hoặc dùng source version guard đã kiểm chứng cho cả update và delete. Khi validation đạt, chuyển alias atomic, theo dõi sau cutover và giữ đường rollback trước khi xóa index cũ.
