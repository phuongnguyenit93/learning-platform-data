# Nhất quán của ghi, đọc theo _id và tìm kiếm gần thời gian thực

Khi ứng dụng ghi một document vào Elasticsearch rồi đọc lại ngay sau đó, kết quả có thể khác nhau tùy API được dùng. Request ghi có thể đã được xác nhận, API đọc theo `_id` có thể trả về document mới, trong khi truy vấn `_search` vẫn chưa tìm thấy document đó. Đây là hành vi bình thường của Elasticsearch: thao tác GET theo ID có tính realtime, còn tìm kiếm dựa trên các segment đã được refresh nên có tính **near-real-time (NRT)**.

Để xây dựng ứng dụng đúng đắn, cần phân biệt ba việc: Elasticsearch tiếp nhận và xác nhận ghi, document có thể được đọc trực tiếp theo ID, và document trở nên khả dụng trong kết quả tìm kiếm. Ngoài ra, ứng dụng cần xử lý retry, ghi đồng thời và kết quả từng phần của Bulk API để tránh mất cập nhật hoặc tạo dữ liệu trùng.

## 1. Ba mốc khác nhau trong một thao tác ghi

Một thao tác index/update/delete có thể trải qua các mốc sau:

1. **Ghi được xử lý:** primary shard xử lý thao tác, gán sequence number và điều phối việc sao chép sang replica.
2. **Ghi được xác nhận:** request trả về kết quả. Cấu hình translog durability và tình trạng shard ảnh hưởng đến mức độ an toàn của dữ liệu sau khi xác nhận.
3. **Ghi có thể tìm kiếm:** refresh tạo một searcher mới nhìn thấy các thay đổi đã được xử lý. Từ thời điểm này, `_search` mới trả về document theo nội dung vừa ghi.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant P as Primary shard
    participant R as Replica shard
    participant S as Searcher
    App->>P: Index / Update / Delete
    P->>P: Xử lý thao tác và translog
    P->>R: Sao chép thao tác
    P-->>App: Phản hồi ghi
    Note over P,S: Trước refresh, GET theo _id có thể đọc dữ liệu mới
    App->>P: GET /index/_doc/id
    P-->>App: Document mới (realtime GET)
    P->>S: Refresh tạo searcher mới
    App->>S: _search
    S-->>App: Kết quả đã nhìn thấy document
```

Refresh và replication giải quyết hai vấn đề khác nhau. Replication duy trì các shard copy; refresh làm dữ liệu có thể được tìm kiếm. Một document chưa xuất hiện trong kết quả `_search` ngay sau khi ghi không nhất thiết có nghĩa là request ghi thất bại.

## 2. Đọc document theo `_id`: Realtime GET

API GET theo ID mặc định hoạt động ở chế độ realtime. Nó không cần chờ refresh và có thể trả về thay đổi mới nhất đã được xử lý, kể cả khi thay đổi đó chưa xuất hiện trong searcher.

Ví dụ ghi một document:

```http
PUT orders/_doc/ord-1001
{
  "order_id": "ord-1001",
  "status": "accepted",
  "amount": 1250000
}
```

Ngay sau khi request ghi thành công, có thể đọc lại bằng ID:

```http
GET orders/_doc/ord-1001
```

Response có trường `found: true` và `_source` chứa nội dung document. GET theo ID là lựa chọn phù hợp khi ứng dụng cần xác nhận trạng thái của một thực thể vừa ghi hoặc tải lại một document đã biết ID.

Có thể tắt chế độ realtime bằng `realtime=false`, nhưng thông thường không cần làm vậy:

```http
GET orders/_doc/ord-1001?realtime=false
```

Khi dùng custom routing lúc ghi, phải truyền cùng giá trị routing lúc đọc. Nếu bỏ routing, Elasticsearch có thể tìm ở shard khác và trả về `404` dù document vẫn tồn tại:

```http
PUT orders/_doc/ord-1002?routing=customer-42
{
  "customer_id": "customer-42",
  "status": "accepted"
}

GET orders/_doc/ord-1002?routing=customer-42
```

Quy tắc này cũng áp dụng khi dùng `_mget` hoặc thao tác theo ID có routing tùy chỉnh. Hãy lưu routing cùng với ID trong ứng dụng nếu cần đọc lại document đó.

GET theo ID khác với một truy vấn search lọc theo ID. Ví dụ:

```http
GET orders/_search
{
  "query": {
    "ids": {
      "values": ["ord-1001"]
    }
  }
}
```

Đây vẫn là `_search`, nên chỉ nhìn thấy dữ liệu đã được refresh. Không dùng truy vấn `ids` hoặc `term` trên `_id` để thay thế realtime GET khi yêu cầu là đọc ngay document vừa ghi.

## 3. Tìm kiếm là Near-Real-Time

Elasticsearch không cập nhật searcher sau từng document. Các thay đổi được tích lũy trong bộ nhớ và translog; khi refresh xảy ra, Elasticsearch mở searcher mới để các segment mới có thể tham gia tìm kiếm. Vì thế, có một khoảng thời gian ngắn giữa lúc ghi thành công và lúc truy vấn search nhìn thấy dữ liệu.

Trong các cấu hình phổ biến, `index.refresh_interval` thường được đặt khoảng một giây. Giá trị thực tế phụ thuộc cấu hình index và phiên bản. Refresh định kỳ giúp cân bằng giữa độ trễ xuất hiện trên kết quả tìm kiếm và chi phí tạo segment/searcher.

Có thể xem setting refresh hiện tại:

```http
GET orders/_settings?flat_settings=true&include_defaults=true
```

Nếu ứng dụng vừa ghi document rồi lập tức chạy search, kết quả đầu tiên có thể chưa chứa document mới. Sau lần refresh tiếp theo, truy vấn sẽ nhìn thấy thay đổi:

```http
GET orders/_search
{
  "query": {
    "ids": {
      "values": ["ord-1001"]
    }
  }
}
```

Điều này cũng áp dụng cho update và delete. Sau khi xóa thành công, GET realtime theo ID có thể báo `found: false`, trong khi search vẫn có thể trả về bản document cũ cho đến khi shard được refresh.

### Điều chỉnh refresh

Có ba lựa chọn thường dùng ở tham số `refresh` của API ghi:

| Giá trị | Hành vi | Khi nên dùng |
|---|---|---|
| `false` (mặc định) | Không chủ động refresh và không đợi refresh | Hầu hết thao tác ghi thông thường; ưu tiên throughput |
| `wait_for` | Đợi một lần refresh làm thay đổi của request có thể tìm kiếm | Khi cần search nhìn thấy dữ liệu ngay sau request nhưng vẫn muốn gom refresh theo chu kỳ |
| `true` | Chủ động refresh shard liên quan trước khi trả về | Chỉ dùng khi thật sự cần hiển thị ngay lập tức và hiểu chi phí hiệu năng |

Ví dụ index document và chờ nó có thể tìm kiếm:

```http
PUT orders/_doc/ord-1003?refresh=wait_for
{
  "order_id": "ord-1003",
  "status": "accepted"
}
```

Sau khi request trả về, truy vấn search trên shard liên quan có thể nhìn thấy document:

```http
GET orders/_search
{
  "query": {
    "ids": {
      "values": ["ord-1003"]
    }
  }
}
```

`refresh=wait_for` không yêu cầu Elasticsearch refresh ngay lập tức; nó đợi lần refresh kế tiếp. Vì vậy, độ trễ phụ thuộc `refresh_interval`. Nếu refresh tự động bị tắt bằng `index.refresh_interval: -1`, request `wait_for` có thể phải đợi một refresh được kích hoạt thủ công hoặc bởi một thao tác khác.

`refresh=true` tạo refresh ngay, có thể làm tăng số segment nhỏ, chi phí merge và áp lực I/O khi được dùng thường xuyên. Tránh gọi refresh sau từng document trong luồng ghi lớn. Với nhiều document, hãy gom thành Bulk API và dùng `refresh=wait_for` ở cấp request nếu cần đợi toàn bộ batch có thể tìm kiếm.

Có thể thay đổi refresh interval cho index:

```http
PUT orders/_settings
{
  "index.refresh_interval": "5s"
}
```

Giá trị lớn hơn làm tăng độ trễ xuất hiện trên search nhưng giảm tần suất refresh. Với workload ingest rất lớn, có thể tạm đặt `-1` trong một giai đoạn nạp dữ liệu có kiểm soát, rồi khôi phục interval và thực hiện refresh khi cần. Không nên giữ refresh bị tắt nếu ứng dụng phụ thuộc vào kết quả tìm kiếm cập nhật liên tục.

## 4. Ghi thành công có ý nghĩa gì?

Trong cụm có nhiều shard copy, primary shard điều phối thao tác ghi và chuyển thao tác đến replica. Elasticsearch dùng sequence number và primary term để theo dõi thứ tự operation và lịch sử shard. Phản hồi ghi thường có các trường như `_seq_no`, `_primary_term`, `_version`, `result` và `_shards`.

Ví dụ response rút gọn của một thao tác index:

```json
{
  "_index": "orders",
  "_id": "ord-1001",
  "_version": 1,
  "result": "created",
  "_seq_no": 418,
  "_primary_term": 3,
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
```

Các giá trị trên chỉ minh họa. Hãy kiểm tra `result`, `_shards.successful`, `_shards.failed` và chi tiết lỗi của response thực tế thay vì chỉ kiểm tra mã HTTP.

### Replica và `wait_for_active_shards`

Tham số `wait_for_active_shards` quy định số shard copy phải active trước khi thao tác ghi bắt đầu. Mặc định thường là `1`, nghĩa là primary shard phải active. Có thể yêu cầu chờ primary và một số replica:

```http
PUT orders/_doc/ord-1004?wait_for_active_shards=all
{
  "order_id": "ord-1004",
  "status": "accepted"
}
```

`wait_for_active_shards=all` có thể làm request chờ hoặc thất bại khi một replica chưa active. Tuy nhiên, đây là điều kiện trước khi bắt đầu thao tác; nó không phải một cam kết độc lập rằng mọi bản sao sẽ luôn tồn tại hoặc rằng không thể có lỗi replica trong khi xử lý. Hãy đọc `_shards` trong response và giám sát cluster health để biết tình trạng thực tế.

### Translog durability

Elasticsearch sử dụng transaction log (translog) để giữ các operation gần đây trước khi dữ liệu được flush thành segment. Với `index.translog.durability: request` — chế độ mặc định trong các cấu hình thông thường — Elasticsearch đồng bộ translog xuống storage theo request ghi trước khi xác nhận request. Chế độ `async` đồng bộ theo chu kỳ, có thể cải thiện throughput nhưng chấp nhận rủi ro mất các operation gần nhất nếu node dừng đột ngột trước lần sync tiếp theo.

Có thể kiểm tra hoặc cấu hình durability:

```http
GET orders/_settings?flat_settings=true&include_defaults=true

PUT orders/_settings
{
  "index.translog.durability": "request"
}
```

Translog durability, replication và refresh là ba cơ chế khác nhau. Durability liên quan đến khả năng phục hồi operation sau sự cố node; replication duy trì các shard copy; refresh quyết định thời điểm search nhìn thấy thay đổi. Không nên xem `refresh=true` là biện pháp thay thế backup hoặc durability.

## 5. Xử lý ghi đồng thời bằng optimistic concurrency control

Hai request có thể cùng đọc một document rồi cập nhật dựa trên cùng một phiên bản cũ. Nếu cả hai ghi mà không kiểm soát, thao tác đến sau có thể ghi đè thay đổi của thao tác đến trước. Đây là lost update.

Elasticsearch cung cấp optimistic concurrency control (OCC) bằng `_seq_no` và `_primary_term`. Khi đọc document, lưu hai giá trị này. Khi cập nhật, gửi lại cả hai trong query parameter. Elasticsearch chỉ chấp nhận thao tác nếu document vẫn ở đúng trạng thái đã đọc.

Đọc document:

```http
GET orders/_doc/ord-1001
```

Giả sử response trả về `_seq_no: 418` và `_primary_term: 3`. Cập nhật có điều kiện:

```http
PUT orders/_doc/ord-1001?if_seq_no=418&if_primary_term=3
{
  "order_id": "ord-1001",
  "status": "shipped",
  "amount": 1250000
}
```

Nếu document đã được một request khác thay đổi, Elasticsearch trả về `409 version_conflict_engine_exception`. Ứng dụng cần đọc lại document mới, áp dụng lại quy tắc nghiệp vụ và thử cập nhật theo sequence number/primary term mới. Không nên tự động retry cùng payload cũ vô hạn vì có thể ghi đè dữ liệu mới.

OCC hữu ích khi nhiều người dùng hoặc nhiều service cùng cập nhật một document. Với thao tác tăng bộ đếm hoặc cập nhật một phần, cân nhắc Update API với script/điều kiện phù hợp; vẫn phải thiết kế hành vi khi xảy ra conflict.

## 6. Thiết kế ID và retry để tránh document trùng

Khi dùng ID do Elasticsearch tự sinh bằng `POST /index/_doc`, gửi lại cùng một event sau timeout có thể tạo document thứ hai vì mỗi request nhận một ID mới. Nếu ứng dụng có khóa nghiệp vụ ổn định, nên tạo `_id` xác định để retry có thể nhắm đến cùng document.

Hai cách ghi có ngữ nghĩa khác nhau:

```http
PUT orders/_doc/ord-2001
{
  "order_id": "ord-2001",
  "status": "accepted"
}
```

`PUT /_doc/{id}` tạo mới hoặc thay thế document cùng ID. Nếu cần chỉ tạo mới và từ chối khi ID đã tồn tại, dùng `op_type=create`:

```http
PUT orders/_create/ord-2001
{
  "order_id": "ord-2001",
  "status": "accepted"
}
```

Hoặc dùng `?op_type=create` trên endpoint index. Nếu document đã tồn tại, Elasticsearch trả về conflict `409`. Ứng dụng có thể xem conflict là dấu hiệu event đã được xử lý trước đó, nhưng chỉ khi ID thực sự đại diện cho cùng một event và logic nghiệp vụ cho phép coi đó là retry trùng.

Với Bulk API, mỗi action có thể thành công hoặc thất bại độc lập. HTTP response của toàn request không đủ để kết luận tất cả document đã được ghi thành công:

```http
POST orders/_bulk
{ "create": { "_id": "ord-2002" } }
{ "order_id": "ord-2002", "status": "accepted" }
{ "index": { "_id": "ord-2003" } }
{ "order_id": "ord-2003", "status": "accepted" }
```

Ứng dụng cần duyệt mảng `items`, phân loại lỗi theo từng action và chỉ retry những item có lỗi tạm thời. Lỗi mapping, dữ liệu sai định dạng hoặc conflict nghiệp vụ cần được xử lý theo quy tắc riêng. Bulk không phải transaction: một số item có thể thành công dù item khác thất bại.

## 7. Các mẫu read-after-write thường gặp

| Yêu cầu ứng dụng | Cách thực hiện | Lý do |
|---|---|---|
| Ghi xong cần trả lại document vừa lưu | Ghi rồi gọi `GET /index/_doc/{id}` | Realtime GET không cần đợi refresh |
| Ghi xong cần search ngay để cập nhật màn hình | Ghi với `refresh=wait_for`, sau đó search | Đợi thay đổi trở nên khả dụng cho search |
| Ghi nhiều document, sau đó chạy một truy vấn tổng hợp | Bulk với `refresh=wait_for` nếu cần đảm bảo hiển thị ngay | Chỉ đợi refresh cho batch thay vì refresh sau từng document |
| Ghi throughput cao, chấp nhận độ trễ NRT | Dùng mặc định `refresh=false` | Tránh chi phí refresh đồng bộ |
| Nhiều service cùng cập nhật một document | OCC bằng `_seq_no` và `_primary_term` | Phát hiện cập nhật dựa trên phiên bản cũ |
| Producer retry event sau timeout | ID ổn định và `create` hoặc thao tác idempotent | Tránh sinh document mới cho cùng event |

Ví dụ một endpoint nghiệp vụ cần xác nhận đơn hàng đã được lưu và hiển thị trong danh sách tìm kiếm:

1. Ứng dụng ghi document với ID đơn hàng ổn định và `refresh=wait_for`.
2. Nếu ghi thành công, ứng dụng chạy search theo điều kiện nghiệp vụ.
3. Nếu response có lỗi, ứng dụng phân biệt lỗi tạm thời, conflict và lỗi dữ liệu; chỉ retry trường hợp phù hợp.
4. Nếu màn hình chỉ cần hiển thị chi tiết đơn hàng vừa tạo, có thể bỏ bước search và gọi GET theo ID để giảm chi phí.

Không nên dùng `refresh=true` trên mọi request chỉ để che đi sự khác biệt giữa GET và search. Chọn API theo đúng yêu cầu của luồng người dùng sẽ giữ được throughput và độ trễ ổn định.

## 8. Kiểm tra tính đúng đắn khi vận hành

Khi điều tra trường hợp ứng dụng báo ghi thành công nhưng không thấy document, hãy kiểm tra theo thứ tự:

1. **Kiểm tra response ghi:** đọc `result`, `_id`, `_index`, `_seq_no`, `_primary_term` và `_shards`. Với Bulk, duyệt từng `items` và trường `errors`.
2. **Đọc trực tiếp theo ID:** gọi GET realtime với đúng index/alias, ID và routing. Kiểm tra `found` và `_source`.
3. **Kiểm tra khả năng tìm kiếm:** chạy `_search` sau một lần refresh hoặc dùng `refresh=wait_for` trong lần ghi thử để phân biệt độ trễ NRT với lỗi ghi.
4. **Kiểm tra shard và cluster:** xem cluster health, shard allocation, replica và lỗi ghi. Xác định request có đi qua đúng index hoặc data stream không.
5. **Kiểm tra mapping và ingest pipeline:** một số document có thể bị từ chối do mapping conflict hoặc processor lỗi; đọc lỗi cụ thể thay vì chỉ nhìn tổng số request.
6. **Kiểm tra concurrency và retry:** tìm `409` conflict, retry không giới hạn, ID tự sinh hoặc các producer cùng cập nhật một document.

Một số API hữu ích:

```http
GET _cluster/health/orders?v
GET _cat/shards/orders?v
GET orders/_stats/indexing,refresh,translog?level=shards
GET orders/_settings?flat_settings=true&include_defaults=true
```

Khi kiểm thử, nên dùng một ID xác định và ghi lại response của từng bước: ghi, GET theo ID, search trước refresh và search sau refresh. Cách này giúp tái hiện rõ sự khác nhau giữa trạng thái đã ghi và trạng thái đã được lập chỉ mục cho tìm kiếm.

## 9. Những hiểu nhầm cần tránh

- **“HTTP 200 nghĩa là search thấy ngay.”** Request ghi được xác nhận không đồng nghĩa refresh đã xảy ra.
- **“GET theo ID và search theo ID giống nhau.”** GET API là realtime theo mặc định; `_search` vẫn tuân theo refresh.
- **“Refresh làm dữ liệu bền vững hơn.”** Refresh làm dữ liệu có thể tìm kiếm; translog durability và snapshot giải quyết những khía cạnh khác của độ bền dữ liệu.
- **“`wait_for_active_shards=all` là transaction trên mọi replica.”** Đây là điều kiện số shard copy active trước khi bắt đầu; vẫn phải xem shard result và trạng thái cluster.
- **“Bulk thành công nghĩa là mọi item thành công.”** Phải kiểm tra kết quả của từng item.
- **“Retry cùng request luôn an toàn.”** ID tự sinh có thể tạo document trùng; update dựa trên trạng thái cũ có thể ghi đè thay đổi mới.
- **“Clone hoặc replica thay thế backup.”** Replica hỗ trợ khả năng sẵn sàng của shard; snapshot mới là cơ chế sao lưu và khôi phục.

Thiết kế tính đúng đắn cho Elasticsearch bắt đầu từ việc xác định ứng dụng cần đọc theo ID hay tìm kiếm, cần thấy dữ liệu mới ở thời điểm nào, và chấp nhận mức rủi ro ghi nào. Khi ba yêu cầu đó được thể hiện rõ trong API, refresh policy, concurrency control và retry strategy, ứng dụng có thể xử lý nhất quán các tình huống ghi đọc đồng thời mà vẫn giữ hiệu năng phù hợp.
