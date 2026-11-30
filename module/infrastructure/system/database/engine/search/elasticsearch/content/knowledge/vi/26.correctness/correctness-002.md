# Wait for active shards và giới hạn bảo đảm của yêu cầu ghi

## 1. Bài toán: khi nào một yêu cầu ghi được xem là sẵn sàng?

Một ứng dụng đặt hàng gửi document đơn hàng đến Elasticsearch. API trả về thành công, nhưng replica của shard có thể đang khởi động lại hoặc chưa được phân bổ. Ứng dụng cần hiểu phản hồi đó bảo đảm điều gì: primary đã nhận dữ liệu, bao nhiêu bản sao đã sẵn sàng, replica đã xử lý xong chưa, và document đã tìm kiếm được ngay chưa?

Elasticsearch cung cấp tham số `wait_for_active_shards` để điều khiển số bản sao shard phải ở trạng thái active trước khi thao tác ghi bắt đầu. Tham số này tăng mức sẵn sàng cần có trước thao tác, nhưng không phải cam kết rằng tất cả bản sao được cấu hình sẽ luôn ghi thành công hoặc dữ liệu không thể mất trong mọi sự cố.

Để hiểu đúng giới hạn của nó, cần phân biệt bốn khái niệm:

- **Active shard copies**: số bản sao primary/replica đang active trước khi thao tác ghi bắt đầu.
- **Write acknowledgement**: thời điểm Elasticsearch xác nhận thao tác ghi đã hoàn tất theo replication model.
- **Translog durability**: thời điểm thao tác được fsync và commit vào transaction log trên các shard copies liên quan.
- **Search visibility**: thời điểm document xuất hiện trong kết quả search sau refresh.

Bài học thuộc chương **Tính đúng đắn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Nội dung này giúp ứng dụng hiểu chính xác phản hồi ghi trong môi trường phân tán, đặc biệt khi node hoặc shard gặp sự cố.

Sau bài học, bạn có thể cấu hình `wait_for_active_shards`, giải thích thứ tự primary/replica, đọc phần `_shards` của response, phân biệt acknowledgement với refresh và durability, xử lý timeout và thiết kế retry phù hợp.

## 2. Primary shard và replica shard

Mỗi index được chia thành một hoặc nhiều primary shard. Mỗi primary shard có thể có các replica shard để tăng khả năng phục vụ đọc và chịu lỗi khi một node gặp sự cố.

Ví dụ index có một primary và một replica:

```text
Index: orders
Replication group for shard 0:
  node-a: primary shard 0
  node-b: replica shard 0
```

Hai bản sao này tạo thành một replication group. Với một primary và một replica, tổng số shard copies được cấu hình là hai.

Nếu index đặt `number_of_replicas: 2`, mỗi primary shard có hai replica và tổng cộng ba bản sao:

```text
Replication group for shard 0:
  node-a: primary shard 0
  node-b: replica shard 0
  node-c: replica shard 0
```

Một shard copy chỉ có thể được phân bổ trên một node. Vì vậy, nếu cần ba copies active cho một replication group thì cluster phải có đủ node đủ điều kiện để chứa chúng, đồng thời thỏa các allocation rules, awareness và giới hạn tài nguyên.

Replica không phải một bản backup độc lập. Replica có thể giúp cluster tiếp tục hoạt động khi một node mất, nhưng thao tác xóa nhầm hoặc cập nhật sai vẫn được replication sang các bản sao. Cần snapshot để có phương án backup và khôi phục dữ liệu.

## 3. Luồng ghi document trong Elasticsearch

Một write request thường đi qua các giai đoạn:

1. **Coordinating**: node nhận request tính routing, thường từ document ID, để xác định replication group.
2. **Primary**: request được chuyển đến primary shard. Primary xác thực thao tác, mapping và dữ liệu.
3. **Replica**: primary gửi operation tới các replica đang thuộc tập in-sync copies.
4. **Acknowledgement**: primary phản hồi client khi replication model đã xử lý xong thao tác.

```mermaid
flowchart TD
    A["Client gửi write request"] --> B["Coordinating node xác định shard"]
    B --> C["Primary shard xác thực và thực thi"]
    C --> D["Gửi operation đến in-sync replicas"]
    D --> E{"Các in-sync copies phản hồi?"}
    E -->|Đầy đủ| F["Primary xác nhận thành công"]
    E -->|Replica gặp lỗi| G["Yêu cầu master loại copy lỗi khỏi in-sync set"]
    G --> H["Cluster state xác nhận thay đổi"]
    H --> F
    F --> I["Response về client"]
```

Luồng này giải thích vì sao một write request có thể được xác nhận ngay cả khi một replica gặp lỗi: replica lỗi phải được loại khỏi in-sync set trước khi primary xác nhận, để cluster không xem một bản sao thiếu operation là bản sao đủ điều kiện được promote thành primary.

Tập **in-sync copies** là các shard copies mà Elasticsearch bảo đảm đã xử lý các thao tác ghi/xóa được acknowledge. Primary phải replicate operation tới toàn bộ bản sao hiện còn trong tập này.

## 4. wait_for_active_shards kiểm tra điều gì?

`wait_for_active_shards` đặt điều kiện về số shard copies phải active **trước khi thao tác ghi bắt đầu**.

Mặc định, giá trị là `1`, nghĩa là chỉ cần primary shard active. Replica có thể chưa active mà request vẫn được phép bắt đầu.

Nếu cấu hình `wait_for_active_shards=all`, Elasticsearch đợi tất cả shard copies được cấu hình cho mỗi shard liên quan active trước khi bắt đầu write operation.

Ví dụ index có:

- `number_of_replicas: 1`
- Tổng cộng hai shard copies: một primary và một replica.

Khi đó:

| Giá trị | Điều kiện trước khi ghi |
|---|---|
| `1` | Primary active. |
| `2` | Hai copies active: primary và replica. |
| `all` | Tương đương `2` trong cấu hình này. |

Nếu index có hai replica, tổng cộng ba copies. `wait_for_active_shards=2` yêu cầu hai copies active, trong đó primary phải active để xử lý write; `all` yêu cầu đủ cả ba copies.

Giá trị hợp lệ là `all` hoặc một số nguyên dương không vượt quá tổng số copies được cấu hình, tức `number_of_replicas + 1`. Giá trị lớn hơn tổng copies hoặc số âm sẽ bị từ chối.

## 5. Cấu hình mặc định và phạm vi áp dụng

Có thể đặt điều kiện mặc định cho các write request của một index bằng setting:

```http
PUT /orders/_settings
{
  "index.write.wait_for_active_shards": "all"
}
```

Setting `index.write.wait_for_active_shards` có thể được cập nhật động. Nó ảnh hưởng đến giá trị `wait_for_active_shards` mặc định của các write operation tiếp theo trên index.

Một request cụ thể có thể ghi đè setting này:

```http
PUT /orders/_doc/order-1001?wait_for_active_shards=1
{
  "order_id": "order-1001",
  "status": "created"
}
```

Trong ví dụ này, request yêu cầu một active copy dù index có thể đặt default là `all`.

Nên chọn một chính sách mặc định theo yêu cầu của index, rồi chỉ ghi đè ở request khi có lý do rõ ràng. Nếu mọi request đều phải tự chọn giá trị, ứng dụng dễ tạo ra các mức bảo đảm không nhất quán.

## 6. Ví dụ tạo index và ghi với all

Tạo index thử nghiệm có một primary và một replica:

```http
PUT /orders-write-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Kiểm tra trạng thái shard:

```http
GET /_cat/shards/orders-write-lab?v
```

Nếu cả primary và replica đều active, gửi write request yêu cầu cả hai copies:

```http
PUT /orders-write-lab/_doc/order-1001?wait_for_active_shards=all&timeout=30s
{
  "order_id": "order-1001",
  "customer_id": "customer-42",
  "amount": 1250000,
  "status": "created",
  "created_at": "2026-11-29T10:15:00Z"
}
```

Nếu hai copies chưa active, request chờ cho đến khi đủ điều kiện hoặc hết timeout. Khi điều kiện được đáp ứng, thao tác ghi mới bắt đầu.

`wait_for_active_shards=all` có thể làm giảm khả năng ghi khi một replica không sẵn sàng. Đây là lựa chọn đánh đổi giữa yêu cầu có đủ copies trước khi ghi và khả năng tiếp tục ghi trong lúc cluster đang phục hồi.

## 7. Điều gì xảy ra khi replica chưa active?

Giả sử index có một primary và một replica, nhưng replica đang ở trạng thái `UNASSIGNED`:

```text
orders-write-lab:
  shard 0 primary: STARTED
  shard 0 replica: UNASSIGNED
```

Các request có hành vi khác nhau:

- `wait_for_active_shards=1`: điều kiện primary đã thỏa; write có thể bắt đầu.
- `wait_for_active_shards=2` hoặc `all`: điều kiện chưa thỏa; write phải chờ.
- Nếu replica được phân bổ và chuyển sang active trước timeout, request tiếp tục.
- Nếu không đủ copies trước timeout, request kết thúc bằng lỗi timeout/availability tương ứng.

Đặt `all` không tạo thêm node, không ép Elasticsearch bỏ qua allocation decider và không làm replica tự khởi động. Nếu cluster thiếu node, disk vượt watermark, shard allocation bị disable hoặc có awareness constraint, điều kiện có thể không bao giờ đạt.

Có thể dùng Cluster Health API để chờ trạng thái shard:

```http
GET /_cluster/health/orders-write-lab?wait_for_active_shards=all&timeout=30s
```

Đây là request kiểm tra/chờ health, không phải write request. Nó hữu ích để xác nhận điều kiện trước khi chạy một quy trình ingest.

## 8. Điều kiện active không phải số bản sao xác nhận cuối cùng

Đây là điểm quan trọng nhất của bài học.

`wait_for_active_shards` kiểm tra trạng thái active trước khi write bắt đầu. Khi write đã bắt đầu, replication có thể gặp lỗi trên một hoặc nhiều replica.

Elasticsearch không giữ một replica lỗi trong in-sync set rồi vẫn acknowledge như thể bản sao đó đã nhận operation. Thay vào đó, primary yêu cầu master loại replica lỗi khỏi in-sync set. Khi thay đổi này được xác nhận, primary có thể acknowledge operation.

Vì vậy, ngay cả khi request dùng `wait_for_active_shards=all`, điều đó không có nghĩa response luôn chứng minh mọi replica được cấu hình đã ghi thành công trong suốt thao tác. Điều kiện `all` chỉ được kiểm tra trước write.

Nếu cần xác nhận số shard copies thực tế đã xử lý operation, hãy đọc `_shards` trong response và đối chiếu trạng thái cluster sau đó.

## 9. In-sync copies và cách Elasticsearch bảo vệ tính nhất quán

Elasticsearch duy trì tập in-sync copies trong cluster state. Tập này đại diện cho các bản sao đã xử lý mọi operation được acknowledge.

Giả sử ban đầu có:

```text
in-sync copies = {primary-0, replica-0}
```

Khi primary nhận operation:

1. Primary thực thi operation.
2. Primary gửi operation tới replica.
3. Replica mất kết nối hoặc trả lỗi trước khi hoàn thành.
4. Primary yêu cầu master loại replica khỏi in-sync set.
5. Master xác nhận thay đổi.
6. Primary acknowledge operation.
7. Elasticsearch có thể khởi động recovery để tạo lại replica hợp lệ.

Sau khi loại bản sao lỗi:

```text
in-sync copies = {primary-0}
```

Cluster lúc này chỉ còn một bản sao tốt. Các write tiếp theo có thể tiếp tục nếu primary active và điều kiện `wait_for_active_shards` được đáp ứng. Tuy nhiên, mức dự phòng thấp hơn cho đến khi replica được phục hồi.

Nếu primary mất trong giai đoạn này, cluster không được promote một replica cũ đã bị loại khỏi in-sync set làm primary mới. Điều đó bảo vệ tính đúng đắn của dữ liệu đã acknowledge, nhưng không bảo vệ trước mất mát vật lý của bản sao duy nhất còn lại.

## 10. Đọc response của write request

Một index response thành công có thể chứa:

```json
{
  "_index": "orders-write-lab",
  "_id": "order-1001",
  "_version": 1,
  "result": "created",
  "_seq_no": 0,
  "_primary_term": 1,
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
```

Các trường cần đọc:

| Trường | Ý nghĩa |
|---|---|
| `result` | Kết quả thao tác như `created` hoặc `updated`. |
| `_version` | Version của document. |
| `_seq_no` | Sequence number do primary gán cho operation. |
| `_primary_term` | Primary term của primary thực hiện operation. |
| `_shards.total` | Số shard copies mà operation dự kiến chạy trên đó. |
| `_shards.successful` | Số shard copies xử lý thành công. |
| `_shards.failed` | Số shard copies thất bại. |
| `_shards.failures` | Chi tiết lỗi replication nếu có. |

Không chỉ kiểm tra HTTP status. Với một write request đơn lẻ, hãy đọc `result`, `_shards` và error body. Với bulk request, còn phải kiểm tra từng item.

Nếu `successful` nhỏ hơn `total` hoặc `failed` lớn hơn 0, cần điều tra replica failure và trạng thái allocation. Đừng giả định rằng số copies cấu hình trong index cũng là số copies đã xử lý operation.

## 11. Timeout có nghĩa gì?

Tham số `timeout` điều khiển thời gian request chờ các bước như:

- Tự động tạo index.
- Cập nhật dynamic mapping.
- Chờ đủ active shard copies.

Index API hiện có mặc định timeout là `1m`; thời gian thực tế có thể dài hơn khi nhiều bước chờ diễn ra liên tiếp. Có thể đặt timeout cụ thể theo request:

```http
PUT /orders-write-lab/_doc/order-1002?wait_for_active_shards=all&timeout=45s
{
  "order_id": "order-1002",
  "status": "created"
}
```

Timeout khi chờ active shards có nghĩa điều kiện trước khi write chưa đạt trong thời gian cho phép. Đây khác với việc write đã thực thi nhưng client không nhận được response vì network timeout hoặc client timeout.

Cần phân biệt:

| Tình huống | Ý nghĩa |
|---|---|
| Không đủ active copies trước khi write bắt đầu | Request chờ; hết timeout thì thao tác không được bắt đầu theo điều kiện đó. |
| Write đã bắt đầu, primary hoặc replica gặp lỗi | Elasticsearch xử lý theo replication failure model; xem response và trạng thái shard. |
| Client mất kết nối trước khi nhận response | Kết quả có thể chưa rõ với client; operation có thể đã được thực hiện. |
| Client timeout ngắn hơn timeout phía Elasticsearch | Client có thể ngừng chờ trong khi server vẫn xử lý request. |

Không retry mù quáng sau một timeout không rõ giai đoạn. Hãy thiết kế idempotency bằng document ID xác định, `create`, external versioning hoặc optimistic concurrency phù hợp với nghiệp vụ.

## 12. Write acknowledgement và translog durability

Một write acknowledgement không chỉ có nghĩa dữ liệu đã nằm trong RAM. Elasticsearch dùng transaction log gọi là **translog** để phục hồi các operation chưa nằm trong Lucene commit point.

Luồng khái quát:

1. Shard thực thi operation trong internal Lucene index.
2. Operation được ghi vào translog.
3. Translog được fsync và commit theo chế độ durability.
4. Khi shard recovery sau sự cố, Elasticsearch có thể replay operation trong translog chưa được đưa vào Lucene commit.

Mặc định `index.translog.durability` là `request`. Với chế độ này, Elasticsearch chỉ báo thành công cho index, update, delete hoặc bulk request sau khi translog được fsync và commit trên primary và các replica đã được allocate.

Điều đó tăng độ bền của acknowledged writes trước sự cố tiến trình, JVM, hệ điều hành hoặc phần cứng so với việc chỉ giữ operation trong bộ nhớ.

Tuy nhiên, translog durability vẫn không thay thế backup. Nếu mọi bản sao dữ liệu đều bị mất hoặc storage bị hỏng ngoài khả năng phục hồi, cần snapshot hoặc nguồn dữ liệu gốc để khôi phục.

## 13. So sánh translog durability=request và async

| Setting | Hành vi | Giới hạn |
|---|---|---|
| `request` | Fsync và commit translog sau mỗi request ghi; là mặc định. | Có chi phí I/O và latency cao hơn. |
| `async` | Fsync và commit nền theo `index.translog.sync_interval`, mặc định 5 giây. | Nếu node gặp sự cố trước lần sync kế tiếp, acknowledged operations kể từ lần sync trước có thể bị mất. |

Kiểm tra setting:

```http
GET /orders-write-lab/_settings?include_defaults=true&filter_path=*.settings.index.translog
```

Ví dụ thay đổi durability:

```http
PUT /orders-write-lab/_settings
{
  "index.translog.durability": "request"
}
```

Không chuyển sang `async` chỉ để giảm latency mà chưa đánh giá mức mất dữ liệu có thể chấp nhận. Với dữ liệu đơn hàng, thanh toán hoặc audit, chế độ mặc định `request` thường là điểm khởi đầu phù hợp.

`index.translog.sync_interval` điều khiển chu kỳ fsync ở chế độ async. Nó không làm `wait_for_active_shards` kiểm tra nhiều replica hơn và không thay đổi refresh behavior.

## 14. Durability không đồng nghĩa search visibility

Elasticsearch là hệ thống near-real-time. Sau khi write được acknowledge, document chưa chắc xuất hiện ngay trong kết quả search vì refresh có chu kỳ riêng.

Tham số `refresh` có ba lựa chọn:

| Giá trị | Hành vi |
|---|---|
| `false` | Mặc định; không thực hiện hành động refresh cho request. Document sẽ hiển thị sau một lần refresh sau đó. |
| `wait_for` | Chờ refresh làm thay đổi của request hiển thị trong search. |
| `true` | Chủ động refresh shard liên quan ngay sau thao tác. |

Ví dụ chờ document xuất hiện trong search:

```http
PUT /orders-write-lab/_doc/order-1003?wait_for_active_shards=all&refresh=wait_for
{
  "order_id": "order-1003",
  "status": "created"
}
```

`refresh=wait_for` không yêu cầu thêm replica và không tăng số bản sao đã xử lý write. Nó chỉ điều khiển search visibility.

Tránh dùng `refresh=true` cho mọi request production. Refresh cưỡng bức liên tục có thể tạo nhiều segment nhỏ, tăng chi phí indexing, search và merge. Nếu cần visibility đồng bộ, cân nhắc `refresh=wait_for` hoặc gom nhiều thao tác vào một bulk request.

## 15. Bulk request không phải transaction nguyên tử

Bulk API gom nhiều operation trong một request để giảm overhead mạng và tăng throughput. Tuy nhiên, các item được xử lý độc lập. Một số item có thể thành công trong khi item khác thất bại.

Ví dụ:

```http
POST /_bulk?wait_for_active_shards=all
{"index":{"_index":"orders-write-lab","_id":"order-2001"}}
{"order_id":"order-2001","status":"created"}
{"create":{"_index":"orders-write-lab","_id":"order-2002"}}
{"order_id":"order-2002","status":"created"}
{"update":{"_index":"orders-write-lab","_id":"missing-order"}}
{"doc":{"status":"paid"}}
```

Response Bulk có thể là HTTP 200 nhưng chứa:

- `errors: true` nếu một hoặc nhiều item thất bại.
- `items` chứa kết quả theo đúng thứ tự gửi.
- `status` và `error` ở từng item lỗi.
- `_shards` của từng operation index/update/delete.

Do đó, HTTP 200 của Bulk API không có nghĩa mọi item đều thành công. Ứng dụng phải đọc `errors` và từng phần tử `items`, rồi chỉ retry các item có thể retry an toàn.

`wait_for_active_shards` trong Bulk áp dụng điều kiện active shard copies cho các operation liên quan, nhưng không biến toàn bộ bulk thành một transaction. Không có rollback toàn bộ các item đã thành công chỉ vì một item khác thất bại.

## 16. Kịch bản thực hành: primary active, replica chưa active

Giả sử index có một primary và một replica. Cluster hiện chỉ có primary active.

### Bước 1: Kiểm tra trạng thái shard

```http
GET /_cat/shards/orders-write-lab?v
```

Xác nhận primary là `STARTED`, replica chưa active.

### Bước 2: Ghi với giá trị mặc định

```http
PUT /orders-write-lab/_doc/order-default
{
  "order_id": "order-default",
  "status": "created"
}
```

Mặc định `wait_for_active_shards=1`. Vì primary active, write có thể bắt đầu. Replica chưa active không ngăn điều kiện trước write.

### Bước 3: Ghi với all

```http
PUT /orders-write-lab/_doc/order-all?wait_for_active_shards=all&timeout=15s
{
  "order_id": "order-all",
  "status": "created"
}
```

Request phải chờ replica active. Nếu replica không active trong thời gian cho phép, request hết timeout ở giai đoạn chờ.

### Bước 4: Khôi phục replica

Khôi phục node hoặc điều kiện allocation theo quy trình vận hành cluster. Khi replica chuyển sang active, gửi lại request có ID xác định và kiểm tra kết quả.

Không cố tình dừng node production chỉ để thử ví dụ này. Hãy dùng cluster lab hoặc staging, và không thay đổi allocation settings của môi trường dùng chung nếu chưa có kế hoạch vận hành.

## 17. Thiết kế retry và idempotency

Trong hệ thống phân tán, client có thể mất kết nối sau khi Elasticsearch đã thực hiện write nhưng trước khi nhận response. Khi đó, client không biết chắc operation đã thành công hay chưa.

Một số cách giảm rủi ro khi retry:

- **Document ID xác định**: dùng ID đơn hàng hoặc event ID từ hệ thống nguồn thay vì ID ngẫu nhiên mới cho mỗi lần retry.
- **Create semantics**: dùng `_create` hoặc `op_type=create` nếu document chỉ được phép tạo một lần; retry sau khi thành công sẽ nhận conflict và có thể kiểm tra document hiện có.
- **External versioning**: dùng version từ database nguồn để ngăn update cũ ghi đè dữ liệu mới hơn.
- **Optimistic concurrency**: dùng `if_seq_no` và `if_primary_term` khi cập nhật dựa trên một phiên bản document đã đọc.
- **Retry có backoff**: với lỗi tạm thời như 429 hoặc shard unavailable, dùng exponential backoff và giới hạn số lần thử.
- **Đối soát kết quả**: khi response không rõ, đọc lại document theo ID hoặc đối chiếu với nguồn dữ liệu gốc trước khi phát lại nghiệp vụ.

Không dùng `POST /index/_doc` tạo ID tự động nếu retry có thể gửi cùng một sự kiện nhiều lần mà không có khóa idempotency. Mỗi lần retry có thể tạo một document mới.

## 18. Những điều wait_for_active_shards không bảo đảm

`wait_for_active_shards=all` không có nghĩa:

1. Tất cả copies chắc chắn sẽ hoàn thành replication thành công trong suốt operation.
2. Mọi node hoặc mọi bản sao sẽ không gặp sự cố sau khi điều kiện active được kiểm tra.
3. Write là một transaction nguyên tử trên nhiều document hoặc nhiều shard.
4. Document lập tức xuất hiện trong search.
5. Dữ liệu được bảo vệ trước mất mát vật lý đồng thời của mọi bản sao.
6. Dữ liệu đã có backup có thể khôi phục.
7. Client sẽ luôn nhận response nếu network hoặc client timeout.
8. Bulk request sẽ thành công toàn bộ nếu một item thất bại.

Đây là một điều kiện kiểm tra trạng thái shard trước khi bắt đầu write. Nó làm giảm khả năng bắt đầu ghi khi số bản sao sẵn sàng quá thấp, nhưng không loại bỏ mọi rủi ro của hệ thống phân tán.

## 19. Chọn wait_for_active_shards theo yêu cầu nghiệp vụ

| Loại dữ liệu | Điểm bắt đầu cân nhắc | Lý do |
|---|---|---|
| Log/telemetry khối lượng lớn | `1` hoặc cấu hình phù hợp workload | Ưu tiên khả năng tiếp tục ingest khi replica đang phục hồi; cần có buffer và retry ở shipper. |
| Catalog sản phẩm | `1` hoặc `all` tùy yêu cầu cập nhật và topology | Cân bằng khả năng ghi với mức sẵn sàng replica. |
| Đơn hàng | Đánh giá `all` cùng translog durability mặc định `request` | Dữ liệu nghiệp vụ cần mức bảo vệ và khả năng đối soát cao. |
| Audit/security event | Đánh giá `all`, durability và snapshot/backup | Cần bảo toàn dữ liệu và có lịch sử khôi phục. |
| Bulk backfill | Chọn theo số node và trạng thái shard thực tế | `all` có thể chặn toàn bộ batch khi một replica chưa active. |

Không có một giá trị đúng cho mọi index. Quyết định cần dựa trên:

- RPO và RTO của nghiệp vụ.
- Số bản sao và số node có thể chứa shard copies.
- Khả năng chịu latency khi replica chậm.
- Cơ chế retry và buffer phía ứng dụng.
- Translog durability.
- Snapshot và quy trình restore.
- Phân bố shard qua rack/availability zone.

Đặt `all` cho mọi index có thể khiến hệ thống ngừng nhận write trong lúc replica recovery. Đặt `1` cho mọi index có thể cho phép ghi khi chỉ còn primary active. Chọn mức phù hợp với hậu quả khi không ghi được và hậu quả khi chỉ có ít bản sao.

## 20. Theo dõi sức khỏe shard và write path

Một số API hỗ trợ chẩn đoán:

Kiểm tra cluster health:

```http
GET /_cluster/health/orders-write-lab
```

Kiểm tra shard placement:

```http
GET /_cat/shards/orders-write-lab?v
```

Kiểm tra allocation explanation khi shard chưa được phân bổ:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-write-lab",
  "shard": 0,
  "primary": false
}
```

Kiểm tra index settings:

```http
GET /orders-write-lab/_settings?include_defaults=true&filter_path=*.settings.index.number_of_replicas,*.settings.index.write.wait_for_active_shards,*.settings.index.translog
```

Khi theo dõi write request, cần quan sát:

- Tỷ lệ request timeout khi chờ active shards.
- Số shard copies active/unassigned.
- Thời gian replication và indexing latency.
- `_shards.successful`, `_shards.failed` và lỗi replica.
- Translog sync và disk latency.
- Recovery duration khi node quay lại.
- Bulk item failures và retry queue ở ứng dụng.

Một primary shard chậm hoặc một replica chậm trong in-sync set có thể làm write latency tăng. Vì primary chờ các in-sync copies xử lý operation, replica chậm cũng ảnh hưởng đến tốc độ ghi của replication group.

## 21. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Write chờ lâu khi dùng `all` | Một hoặc nhiều replica chưa active. | Kiểm tra CAT shards, cluster health và allocation explain. |
| Request hết timeout trước khi ghi | Điều kiện active copies chưa đạt. | Khôi phục allocation, điều chỉnh timeout hoặc chọn mức active phù hợp nghiệp vụ. |
| `wait_for_active_shards` lớn hơn số copies | Giá trị vượt `number_of_replicas + 1`. | Kiểm tra settings và dùng giá trị hợp lệ. |
| Cluster có đủ node nhưng replica vẫn unassigned | Disk watermark, awareness, allocation filtering hoặc shard limit. | Đọc allocation explain và xử lý nguyên nhân cụ thể. |
| Dùng `all` nhưng response có replication failure | Replica có thể gặp lỗi sau pre-check. | Đọc `_shards`, kiểm tra in-sync set và recovery. |
| Response thành công nhưng search chưa thấy document | Refresh chưa xảy ra. | Chờ refresh hoặc dùng `refresh=wait_for` khi thật sự cần. |
| Bulk trả HTTP 200 nhưng có document lỗi | Bulk xử lý từng item độc lập. | Kiểm tra `errors`, `items` và retry đúng item. |
| Client timeout nhưng document đã tồn tại | Server có thể hoàn tất write trước khi response bị mất. | Dùng ID xác định và đối soát trước khi retry. |
| Write latency tăng khi replica chậm | Primary chờ in-sync replicas hoàn tất. | Kiểm tra node/network/disk của replica và tải shard. |
| Acknowledged write mất khi crash trong chế độ async | Translog chưa được fsync ở lần sync gần nhất. | Đánh giá lại `index.translog.durability`; dùng `request` nếu cần bảo đảm cao hơn. |
| Không thể chịu lỗi sau khi replica bị loại khỏi in-sync set | Chỉ còn một bản sao tốt. | Khôi phục replica sớm, bảo đảm phân bố node và có snapshot. |

## 22. Checklist trước khi triển khai

| Kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Replication topology | Mỗi shard có bao nhiêu copies và chúng nằm trên node/zone nào? |
| Active shard threshold | Dùng `1`, số cụ thể hay `all`; vì sao? |
| Timeout | Request timeout có đủ cho recovery và dynamic mapping không? |
| Replication response | Ứng dụng có đọc `_shards` và lỗi từng item không? |
| Durability | `index.translog.durability` đang là `request` hay `async`? |
| Search visibility | Có thực sự cần `refresh=wait_for` không? |
| Retry | ID và version có giúp retry idempotent không? |
| Bulk | Ứng dụng có kiểm tra `errors` và từng `items` không? |
| Backup | Có snapshot và đã thử restore chưa? |
| Monitoring | Có cảnh báo replica unassigned, timeout và write latency không? |

## 23. Bài tập thực hành

**Bài 1 — Giá trị mặc định.** Index có một primary và một replica. Nếu không truyền `wait_for_active_shards`, điều kiện mặc định là gì?

*Đáp án:* `1`, chỉ cần primary shard active trước khi write bắt đầu.

**Bài 2 — Giá trị all.** Index có hai replica. `wait_for_active_shards=all` tương ứng bao nhiêu active copies?

*Đáp án:* Ba copies: một primary và hai replica.

**Bài 3 — Replica unassigned.** Primary active, replica unassigned. Request dùng `wait_for_active_shards=1` có thể bắt đầu không?

*Đáp án:* Có, vì primary đã active và ngưỡng yêu cầu là một copy.

**Bài 4 — Timeout.** Cùng trạng thái trên, request dùng `wait_for_active_shards=all&timeout=10s`. Điều gì xảy ra nếu replica không active trong 10 giây?

*Đáp án:* Request chờ điều kiện active copies và hết timeout trước khi write bắt đầu.

**Bài 5 — Replica lỗi sau pre-check.** Vì sao `wait_for_active_shards=all` vẫn không bảo đảm mọi replica được ghi thành công?

*Đáp án:* Điều kiện active được kiểm tra trước write. Replica vẫn có thể lỗi sau đó; Elasticsearch xử lý bằng cách loại shard copy lỗi khỏi in-sync set trước khi acknowledge.

**Bài 6 — In-sync set.** Vì sao Elasticsearch cần loại replica lỗi khỏi in-sync set trước khi xác nhận write?

*Đáp án:* Để replica thiếu operation không bị xem là bản sao hợp lệ có thể được promote thành primary.

**Bài 7 — Durability.** Giá trị mặc định của `index.translog.durability` là gì?

*Đáp án:* `request`; translog được fsync và commit sau mỗi request ghi trên primary và các replica đã allocate trước khi báo thành công.

**Bài 8 — Refresh.** `refresh=wait_for` có làm tăng số active shard copies không?

*Đáp án:* Không. Nó chỉ chờ thay đổi hiển thị trong search sau refresh.

**Bài 9 — Bulk.** Bulk trả HTTP 200 và `errors=true`. Có thể kết luận toàn bộ thao tác thành công không?

*Đáp án:* Không. Phải kiểm tra từng phần tử `items` để xác định operation thành công và thất bại.

**Bài 10 — Retry.** Client timeout khi ghi order-1001 và không biết server đã thực hiện chưa. Cách giảm nguy cơ tạo bản ghi trùng là gì?

*Đáp án:* Dùng document ID xác định hoặc create semantics, sau đó đối soát document trước khi retry. Thiết kế thêm version/OCC nếu có cập nhật cạnh tranh.

## 24. Tài liệu tham khảo

- [Elastic — Index API: Active shards](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-index): giá trị `wait_for_active_shards`, timeout, response và giới hạn của pre-check.
- [Elastic — Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents): coordinating, primary, replica, in-sync copies và failure handling.
- [Elastic — Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog): `request` và `async`, fsync, recovery và durability.
- [Elastic — The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): phân biệt refresh với write acknowledgement.
- [Elastic — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): kết quả từng item, lỗi từng operation và response của bulk.
- [Elastic — Cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): theo dõi số active shards và trạng thái cluster.
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): sequence number và primary term để kiểm soát cập nhật đồng thời.

**Ghi nhớ:** `wait_for_active_shards=all` là điều kiện về số shard copies active trước khi write bắt đầu. Nó không phải quorum, không thay thế replication acknowledgement, translog durability, refresh hay snapshot. Hãy đọc `_shards` trong response, kiểm tra in-sync copies khi có replica failure, dùng `request` durability nếu cần độ bền mặc định cao hơn và thiết kế retry bằng ID/version để xử lý response không rõ ràng.

