# Đóng, mở, xóa index và biện pháp tránh thao tác nhầm trong Elasticsearch

Trong quá trình vận hành Elasticsearch, quản trị viên có thể cần tạm ngừng sử dụng một index, mở lại dữ liệu cũ hoặc loại bỏ index không còn cần thiết. Ba thao tác **close**, **open** và **delete** nghe đơn giản nhưng khác nhau căn bản về khả năng đọc/ghi, dữ liệu còn lưu, quyền thực hiện và khả năng khôi phục. Đặc biệt, một lệnh xóa sai index có thể khiến toàn bộ dữ liệu, mapping và settings của index đó biến mất khỏi cluster.

Bài học nằm trong chương **Index và alias** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module này hướng tới việc lập chỉ mục, tìm kiếm toàn văn và phân tích document với mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Trọng tâm của bài là **quản lý vòng đời index một cách có kiểm soát**, bao gồm nhận diện đúng tài nguyên trước khi thao tác, bảo vệ alias/data stream và khôi phục khi cần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trạng thái index **open**, **closed** và **deleted**; hiểu tác động tới API tìm kiếm, ghi và dung lượng đĩa.
2. Thực hiện `POST /{index}/_close`, `POST /{index}/_open` và `DELETE /{index}` với **tên concrete index xác định rõ**.
3. Kiểm tra trạng thái index, alias, write index, data stream, shard và số lượng document trước khi ra quyết định.
4. Giải thích vì sao **close không phải backup**, **delete không phải close**, và việc mở index không đảm bảo shard đã sẵn sàng ngay.
5. Thiết kế trình tự an toàn: xác minh đích → ngừng/đổi hướng ghi nếu cần → snapshot/kiểm chứng → thực thi → kiểm tra sau thao tác.
6. Dùng alias để chuyển ứng dụng sang index mới, giữ đường lui trước khi xóa index cũ.
7. Nhận biết các trường hợp đặc biệt như backing index của data stream, quyền `manage`/`delete_index`, wildcard và lỗi thao tác giữa cluster bất ổn.

## 2. Ba trạng thái có ý nghĩa vận hành khác nhau

Một index thông thường được tạo ở trạng thái **open**. Khi đóng index, Elasticsearch giữ metadata và dữ liệu trên đĩa nhưng không cho phép truy cập document như một index đang mở. Khi xóa index, Elasticsearch loại bỏ chính tài nguyên index khỏi cluster; muốn có dữ liệu cũ phải có đường khôi phục độc lập, chẳng hạn snapshot hợp lệ.

| Tiêu chí | Open | Closed | Deleted |
|---|---|---|---|
| Index còn tồn tại trong metadata cluster | Có | Có | Không |
| Có thể tìm document bằng `_search` | Có, nếu shard sẵn sàng và đủ quyền | Không | Không |
| Có thể index/update/delete document | Có, nếu không bị block và đủ quyền | Không | Không |
| Dữ liệu cũ trên đĩa | Được duy trì | Được duy trì | Dữ liệu thuộc index bị loại bỏ khỏi cluster |
| Có thể mở bằng `_open` | Đã mở | Có, nếu môi trường cho phép | Không |
| Có thể khôi phục từ bản thân thao tác | Không cần | Dùng `_open` | Không có undo trực tiếp |
| Có thay thế snapshot/backup | Không | Không | Không |

```text
    PUT /index                         POST /index/_close
  (tạo index)                  +------------------------------+
        |                      |                              |
        v                      v                              |
     +--------+             +---------+                      |
     |  OPEN  | ----------> | CLOSED  |                      |
     +--------+             +---------+                      |
        ^                      |                              |
        +----------------------+                              |
               POST /index/_open                               |
        |                                                     |
        +---------------------- DELETE /index ----------------+
                                   |
                                   v
                               [DELETED]
                       (không thể _open trở lại)
```

Sơ đồ diễn tả chuyển trạng thái ở mức logic. Trên thực tế, `_close` và `_open` cần thay đổi cluster state, phân bổ/thu hồi tài nguyên shard và có thể chờ điều kiện cụ thể; `acknowledged` không nên được hiểu là mọi replica và truy vấn đã ngay lập tức sẵn sàng.

### 2.1. Closed index còn chiếm tài nguyên nào?

Closed index vẫn chiếm **dung lượng lưu trữ** và **metadata trong cluster state**. Nó giảm các tài nguyên phục vụ lập chỉ mục và tìm kiếm so với open index, nhưng không phải thao tác giải phóng đĩa, xóa log hay thay thế chính sách lưu trữ. Nếu mục tiêu là thu hồi dung lượng lâu dài, cần cân nhắc retention, snapshot và delete theo quy trình.

### 2.2. Delete index khác xóa document

So sánh ba API:

```http
DELETE /orders-v1/_doc/order-1001

POST /orders-v1/_delete_by_query
{
  "query": {
    "term": {
      "status": "expired"
    }
  }
}

DELETE /orders-v1
```

- `DELETE /orders-v1/_doc/order-1001` xóa **một document**.
- `_delete_by_query` xóa các document thỏa query, phụ thuộc điều kiện, quyền và cơ chế xử lý xung đột.
- `DELETE /orders-v1` xóa **cả index**: document, mapping, settings và các cấu trúc lưu trữ liên quan tới index đó. Đây là thao tác có mức ảnh hưởng lớn nhất.

Không sử dụng ví dụ cuối trên index nghiệp vụ thật nếu chưa hoàn tất các kiểm tra bảo vệ được trình bày ở phần sau.

## 3. Nhận diện đúng tài nguyên: concrete index, alias, data stream

Trước khi đóng, mở hoặc xóa, điều quan trọng nhất là biết tên bạn đang nhìn thấy đại diện cho **index thực**, **alias** hay **data stream**.

| Loại | Vai trò | Sai lầm cần tránh |
|---|---|---|
| Concrete index, ví dụ `products-v1` | Tài nguyên lưu dữ liệu, có shard, mapping và settings | Xóa nhầm index vẫn được ứng dụng ghi vào |
| Index alias, ví dụ `products-current` | Tên logic trỏ tới một hoặc nhiều index | Tưởng gỡ alias đồng nghĩa xóa dữ liệu, hoặc tưởng alias luôn trỏ một index |
| Data stream, ví dụ `events-app` | Tập các backing indices được quản lý theo mô hình dữ liệu sự kiện | Tự ý đóng/xóa **write backing index** đang nhận dữ liệu |
| Hidden/system index | Index phục vụ thành phần hệ thống hoặc nội bộ | Thao tác theo wildcard/tên gần giống gây hỏng dịch vụ |

Một **alias** không phải bản sao dữ liệu. Gỡ một ánh xạ alias chỉ thay đổi cách truy cập logic; index vật lý còn tồn tại. Ngược lại, một index có thể được nhiều alias tham chiếu, vì vậy xóa index sẽ ảnh hưởng đến mọi alias, pipeline và ứng dụng dựa vào nó.

### 3.1. Xác minh tên trước khi chạm vào index

Các lệnh dưới đây chủ yếu dùng cho mục đích **đọc và xác minh**; có thể chạy trong Kibana Dev Tools:

```http
GET /_resolve/index/products-current

GET /_alias/products-current

GET /_cat/indices/products-v1?v=true&h=health,status,index,docs.count,store.size

GET /products-v1/_settings

GET /products-v1/_mapping

GET /_cluster/health/products-v1?pretty
```

- `_resolve/index` giúp nhận diện tên đang là index, alias hay data stream trên các phiên bản hỗ trợ API này.
- `_alias/products-current` cho thấy alias trỏ tới những concrete index nào và có thuộc tính như `is_write_index`, filter hoặc routing hay không.
- `_cat/indices` hiển thị trạng thái `open`/`close` và một số số liệu quan sát; có thể thiếu thông tin document khi index đã đóng.
- `_settings` và `_mapping` giúp chắc chắn đang thao tác đúng index với thiết kế dự kiến.
- `_cluster/health/{index}` giúp kiểm tra tình trạng phân bổ shard trước khi đóng hoặc mở.

Nếu alias không tồn tại, `GET /_alias/...` có thể trả 404; đó là dữ liệu xác minh, chưa đủ để kết luận concrete index cùng tên có hay không. Luôn ghi lại **tên concrete index cụ thể** mà thao tác quản trị sẽ nhắm tới.

### 3.2. Có thể xóa qua alias không?

Các API quản trị index có quy tắc nhận tên và wildcard riêng. Đặc biệt, **Delete Index API yêu cầu tên concrete index**, không nên truyền tên alias rồi mong Elasticsearch tự chọn index cần xóa. Nếu tên alias trỏ đến nhiều index, việc chọn “index đầu tiên” là sai về mặt an toàn.

Ví dụ hai thao tác rất khác:

```http
DELETE /products-v1/_alias/products-current

DELETE /products-v1
```

Lệnh đầu **gỡ alias `products-current` khỏi `products-v1`**; lệnh sau **xóa index `products-v1`**. Nếu alias đang được ứng dụng dùng, gỡ alias cũng có thể làm dịch vụ gián đoạn, dù dữ liệu chưa bị xóa.

### 3.3. Cẩn trọng với data stream

Data stream thường có nhiều backing index và một **write index** hiện hành. Không nên thao tác trực tiếp lên backing index còn được data stream dùng để ghi. Với Delete Index API, Elasticsearch không cho xóa **write index hiện hành** của một data stream; cần rollover để có write index mới trước khi xem xét xử lý backing index cũ theo chính sách retention.

Kiểm tra một data stream bằng:

```http
GET /_data_stream/events-app
```

Với dữ liệu log/metrics/time-series, ưu tiên cơ chế **data stream lifecycle hoặc ILM** theo khả năng của phiên bản/triển khai thay vì quy trình thủ công đóng/xóa từng backing index. Tránh nhầm index alias thông thường với data stream alias vì quy tắc ghi và rollover có thể khác.

## 4. Đóng index: `POST /{index}/_close`

**Close index** hữu ích khi cần ngừng sử dụng một tập dữ liệu cũ mà vẫn giữ khả năng mở lại, hoặc khi chính sách vận hành cho phép đưa index ít sử dụng ra khỏi trạng thái searchable.

### 4.1. Cú pháp

```http
POST /products-v1/_close
```

Tác động ở mức người dùng:

1. Elasticsearch xử lý yêu cầu đóng index và chuyển trạng thái trong cluster.
2. Document và cấu trúc lưu trữ của index vẫn còn trên đĩa.
3. Các thao tác tìm kiếm/ghi document lên index bị chặn khi index đã closed.
4. Trạng thái index được quan sát qua API quản trị; chỉ có thể tìm kiếm lại sau khi mở thành công và shard phục hồi đủ điều kiện.

Khi được phép, một số phiên bản cho phép đóng nhiều index cùng lúc, nhưng trong quy trình vận hành an toàn nên dùng **tên index tường minh** và xem từng index có đang là write target hay không.

### 4.2. Close có giống chặn ghi không?

Không. Đóng index cũng chặn **tìm kiếm/đọc document**, trong khi nhu cầu thực tế đôi khi chỉ là “dừng ghi vào index cũ nhưng vẫn cho người dùng tra cứu”.

Nếu muốn giữ index có thể search nhưng tạm thời chặn ghi, có thể cân nhắc **write block**:

```http
PUT /products-v1/_block/write
```

Sau khi đã sẵn sàng cho ghi trở lại và đã xác minh lý do block, có thể gỡ bằng cấu hình tương ứng:

```http
PUT /products-v1/_settings
{
  "index.blocks.write": false
}
```

API thêm write block được thiết kế để hoàn tất việc áp dụng block theo cơ chế Elasticsearch; nó hữu ích trước các quy trình cần ngăn ghi mới. **Không tự ý gỡ block** nếu có nguyên nhân khác như chính sách hệ thống, sự cố dung lượng, quy trình migration hoặc bảo trì. Write block không phải biện pháp backup.

### 4.3. Tác động tới ứng dụng và job

Trước khi close, kiểm tra ứng dụng đang dùng index qua tên trực tiếp hay alias; các job ingest, bulk, update, transform, reindex, dashboard hoặc truy vấn vẫn có thể phụ thuộc index đó. Sau close, yêu cầu tìm kiếm/ghi thường gặp lỗi như `index_closed_exception`. Đây là thay đổi hành vi API có thể gây gián đoạn, dù dữ liệu vẫn còn.

Nếu là index cũ trong một đợt migration, thường nên chuyển alias/đường ghi sang index mới rồi mới close index cũ. Cũng cần kiểm tra **snapshot policy**: snapshot Elasticsearch thông thường chỉ chứa các **index đang open** đủ điều kiện, vì vậy hãy tạo/kiểm chứng bản sao lưu cần thiết **trước khi close**, thay vì coi closed index tự được bảo vệ trong snapshot về sau.

## 5. Mở index: `POST /{index}/_open`

**Open index** đưa một index đã đóng trở lại trạng thái có thể sử dụng. Elasticsearch cần phân bổ shard và phục hồi những tài nguyên cần thiết trước khi index phục vụ truy vấn đầy đủ.

```http
POST /products-v1/_open
```

Có thể yêu cầu chờ số shard copy active tối thiểu khi mở:

```http
POST /products-v1/_open?wait_for_active_shards=1&timeout=30s
```

Response của thao tác có thể chứa các trường như `acknowledged` và `shards_acknowledged`, tùy phiên bản. **`acknowledged: true` không đồng nghĩa toàn bộ replica đã STARTED**, còn `shards_acknowledged: false` cần được xem cùng cluster health và kết quả kiểm tra sau thao tác.

Sau khi open, kiểm tra:

```http
GET /_cat/indices/products-v1?v=true&h=index,status,health,docs.count

GET /_cat/shards/products-v1?v=true&h=index,shard,prirep,state,node

GET /_cluster/health/products-v1?wait_for_status=yellow&timeout=30s

GET /products-v1/_search
{
  "size": 1,
  "query": {
    "match_all": {}
  }
}
```

Ở cluster có primary hoạt động nhưng thiếu replica, health có thể là `yellow`; mở thành công không nhất thiết đưa cluster về `green` ngay. Cần xác định yêu cầu của ứng dụng và số replica thực sự được phân bổ trước khi chuyển production traffic.

### 5.1. Vì sao `_open` có thể thất bại hoặc chậm?

- Cluster thiếu tài nguyên lưu trữ/CPU/I/O để phân bổ shard.
- Một số primary shard không thể phục hồi hoặc thiếu bản sao hợp lệ.
- Allocation filtering, disk watermark hoặc quy tắc placement chặn gán shard.
- Quyền người gọi hoặc tính năng của môi trường managed/serverless không cho phép thao tác.
- Index chứa nhiều segment/dữ liệu và phục hồi cần thời gian.

Không cố “sửa” bằng cách xóa replica hay bỏ qua cảnh báo trước khi hiểu nguyên nhân. Dùng cluster health, shard allocation và logs để xác định vấn đề.

## 6. Xóa index: `DELETE /{index}`

**Delete Index API** là thao tác phá hủy tài nguyên index. Lệnh thành công loại bỏ index và metadata của index khỏi cluster; `_open` không thể hoàn tác việc xóa này.

```http
DELETE /products-v1
```

Lệnh trên là **minh họa cú pháp nguy hiểm**. Chỉ thực hiện khi `products-v1` thực sự là index được phép xóa và đã hoàn thành bước bảo vệ dữ liệu. Khi thực hành, sử dụng index test chuyên biệt ở phần 10.

### 6.1. Các hệ quả cần nắm rõ

- **Document, mapping, settings và dữ liệu lưu trong shard** của index bị loại bỏ; truy vấn theo index đó không còn hoạt động.
- **Alias trỏ tới index bị xóa** sẽ mất đường tham chiếu tương ứng. Nếu alias không còn index nào, ứng dụng có thể lỗi ngay.
- **Snapshot đã được tạo hoàn tất trước đó** có thể cho phép khôi phục dữ liệu, nhưng phải có repository hoạt động, snapshot hợp lệ và quy trình restore được thử.
- **Replica không phải bản backup độc lập:** xóa index tác động đến cả primary lẫn replica, không thể “mở replica” để hoàn tác.
- **Delete Index** khác **Delete Document** và **Delete By Query**; không chọn nhầm API vì tên gần giống.

Việc filesystem giải phóng chính xác bao nhiêu byte và vào thời điểm nào phụ thuộc trạng thái hệ thống, file handle, shard lifecycle và snapshot repository; không dùng một lần `DELETE` như cách chữa mọi sự cố dung lượng mà không xác minh.

### 6.2. Cơ chế bảo vệ tên index khi thao tác phá hủy

Elasticsearch có cluster setting `action.destructive_requires_name` để hạn chế các thao tác phá hủy sử dụng tên mơ hồ như `_all` hoặc wildcard. Trong cấu hình thường gặp, giá trị này là `true` và Delete Index API yêu cầu **tên index xác định**.

Nên giữ cơ chế bảo vệ này và tránh những cách như:

```text
DELETE /*
DELETE /_all
DELETE /logs-*
```

Những dòng trên chỉ để nhận diện thao tác **không được sử dụng trong runbook**. Hỗ trợ wildcard hoặc hành vi cụ thể có thể khác theo phiên bản và cấu hình; không nên vô hiệu hóa cơ chế bảo vệ để “tiện dọn dữ liệu”.

**Phòng ngừa:** mọi công cụ tự động cần lấy **danh sách concrete index dự kiến** ra trước, hiển thị cho người kiểm tra, so sánh với quy tắc cho phép và thực hiện từng đích tường minh. Không ghép biểu thức từ đầu vào không tin cậy rồi gửi thẳng vào Delete Index API.

### 6.3. Quyền xóa index cần riêng với quyền xóa document

Elasticsearch phân biệt quyền index-level như `delete` (xóa document) và `delete_index` (xóa cả index). Các API mở/đóng thường cần đặc quyền quản trị index như `manage` đối với index đích; Delete Index API yêu cầu đặc quyền phù hợp, thường là `delete_index`.

Một ứng dụng chỉ cần tìm kiếm hoặc ghi dữ liệu **không nên** được cấp `delete_index`. Với tác vụ dọn retention, nên dùng danh tính automation chuyên biệt, phạm vi index cụ thể và audit để truy vết người hoặc job thực thi.

## 7. Quy trình bắt buộc trước khi xóa index thật

Một lần xóa có thể xảy ra sau reindex, migration, kết thúc vòng đời dữ liệu hoặc cleanup. Chỉ định một index cụ thể (ví dụ `orders-v1`) và thực hiện tuần tự:

### Bước 1 — Xác minh môi trường, cluster và danh tính

- Xác định endpoint và cluster đang kết nối là **dev/staging/production** nào.
- Kiểm tra tài khoản đang sử dụng, mục đích thao tác và phạm vi index được phép quản trị.
- Ghi lại tên concrete index, namespace, ngày tạo/phiên bản logic, chủ sở hữu dữ liệu và ticket/runbook liên quan.
- Không suy luận index từ tiền tố tương tự; tên `orders-v1` và `orders-v10` khác nhau.

### Bước 2 — Xác minh index và các tham chiếu

```http
HEAD /orders-v1

GET /_cat/indices/orders-v1?v=true&h=index,status,health,docs.count,store.size

GET /orders-v1/_mapping

GET /orders-v1/_settings

GET /_alias
```

`GET /_alias` có thể trả nhiều alias của cluster, nên trong hệ thống lớn chỉ yêu cầu/quan sát phạm vi cần thiết. Mục tiêu là phát hiện alias trỏ đến index và ứng dụng đang dùng alias đó. Đồng thời kiểm tra data stream backing, pipeline ghi, dashboard, transform, batch job, ILM policy và bất kỳ nguồn truy cập trực tiếp nào.

### Bước 3 — Ngừng hoặc chuyển đường ghi và kiểm tra dữ liệu cuối

Nếu còn writer, việc xóa có thể gây mất dữ liệu phát sinh giữa lúc xác minh và lúc delete. Với migration, đưa ứng dụng sang alias/write index mới theo quy trình. Nếu cần chốt dữ liệu chính xác trước snapshot, kiểm soát writer và dùng write block khi phù hợp.

Để kiểm tra quy mô dữ liệu một cách có mục đích:

```http
GET /orders-v1/_count
{
  "query": {
    "match_all": {}
  }
}

GET /orders-v1/_search
{
  "size": 3,
  "query": {
    "match_all": {}
  }
}
```

Số document hoặc vài document mẫu chỉ hỗ trợ xác minh, không chứng minh toàn bộ dữ liệu đã được bảo vệ. Nếu dữ liệu nhạy cảm, không sao chép nội dung trả về vào ticket công khai.

### Bước 4 — Tạo snapshot trước khi xóa, kiểm chứng khả năng restore

Snapshot Elasticsearch thường được tạo qua một **repository đã đăng ký và cấu hình đúng**. Ví dụ, giả sử `ops_repo` đã tồn tại và có quyền truy cập:

```http
PUT /_snapshot/ops_repo/predelete-orders-v1-20261129?wait_for_completion=true
{
  "indices": "orders-v1",
  "include_global_state": false
}
```

Sau đó xác minh snapshot:

```http
GET /_snapshot/ops_repo/predelete-orders-v1-20261129
```

Chỉ tiếp tục quy trình khi snapshot **hoàn thành thành công** và chứa index mong muốn. Không xem việc API nhận yêu cầu tạo snapshot là bằng chứng rằng snapshot đã hoàn tất. Snapshot nên được tạo **khi index còn open**; closed index không nên được trông đợi là được backup trong snapshot thông thường.

Đối với hệ thống quan trọng, thử restore vào tên mới trên môi trường phù hợp (và kiểm tra mapping, document count, truy vấn mẫu):

```http
POST /_snapshot/ops_repo/predelete-orders-v1-20261129/_restore
{
  "indices": "orders-v1",
  "rename_pattern": "orders-v1",
  "rename_replacement": "orders-v1-restored",
  "include_global_state": false
}
```

Tên index restore **không được xung đột** với index hiện có; đồng thời cần kiểm tra version compatibility, phân quyền, dung lượng và tài nguyên shard. Nếu có người tiếp tục ghi sau snapshot, snapshot không tự chứa các thao tác phát sinh sau thời điểm dữ liệu của snapshot được chụp; vì vậy quãng chuyển đổi cần được kiểm soát.

### Bước 5 — Xác nhận tên và thực thi lệnh xóa

Trước khi gửi request, đối chiếu **chính xác một concrete index** với danh sách đã xét, độ đầy đủ của snapshot và trạng thái đường ghi. Quy trình tổ chức có thể yêu cầu người sở hữu dữ liệu xác nhận, nhất là production.

```http
DELETE /orders-v1
```

Sau khi server trả thành công, xác minh:

```http
HEAD /orders-v1

GET /_resolve/index/orders-current
```

`HEAD /orders-v1` trả 404 cho biết tên index không còn tồn tại tại thời điểm kiểm tra; cần đồng thời xác minh alias `orders-current` (nếu có) vẫn trỏ tới index hợp lệ và các writer/searcher đang hoạt động như dự kiến. Ghi lại kết quả vào nhật ký vận hành.

### Bước 6 — Giữ thông tin khôi phục và quan sát sau thao tác

Giữ snapshot và runbook restore theo chính sách retention. Kiểm tra lỗi 404/403/5xx của ứng dụng, tình trạng ingest, số lượng document tại write target mới và health cluster. Nếu phát hiện xóa nhầm, **ngừng những thao tác tiếp theo có thể làm phức tạp việc khôi phục** và thực hiện restore theo kế hoạch; không thử dùng `_open` trên index đã xóa.

## 8. Dùng alias để tránh xóa nhầm index đang phục vụ ứng dụng

Mục tiêu của alias là tách **tên logic mà ứng dụng dùng** khỏi **tên index vật lý**. Ví dụ:

```text
Ban đầu:
    Application ---> products-current (alias) ---> products-v1 (index)

Tạo index mới:
    Reindex/migrate ---> products-v2 (index)

Chuyển alias:
    Application ---> products-current (alias) ---> products-v2 (index)
    products-v1 vẫn tồn tại để đối chiếu/rollback

Sau khi hết thời gian lưu giữ và đã backup:
    Xóa products-v1 theo runbook
```

Giả sử `products-v2` đã được tạo, nhập đủ dữ liệu, kiểm tra mapping/truy vấn và đưa writer về trạng thái nhất quán. Để đổi alias bằng một request cập nhật alias nguyên tử:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-current"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true
      }
    }
  ]
}
```

Trong ví dụ, action `remove` chỉ gỡ ánh xạ alias khỏi `products-v1`, còn `add` đặt alias vào `products-v2`. Dùng `is_write_index` để chỉ rõ đích ghi; khi alias trỏ tới nhiều index, việc chỉ định write index phù hợp đặc biệt quan trọng. Sau khi đổi:

```http
GET /_alias/products-current

GET /products-current/_count
{
  "query": {
    "match_all": {}
  }
}
```

**Không đồng nhất các action `remove` và `remove_index` của Aliases API.** `remove_index` có tác dụng xóa index, còn `remove` chỉ gỡ alias; sử dụng nhầm có thể phá hủy dữ liệu. Không ghép `remove_index` vào request cutover nếu mục tiêu chỉ chuyển alias.

### 8.1. Alias giúp gì và không giúp gì?

Alias giúp chuyển hướng truy cập và giữ index cũ để rollback trong một khoảng thời gian. Tuy nhiên:

- Alias không đồng bộ dữ liệu giữa `products-v1` và `products-v2`.
- Reindex/migration cần giải quyết thay đổi phát sinh trong lúc chuyển dữ liệu; có thể cần khóa ghi, đồng bộ chênh lệch hoặc một cơ chế dual-write có kiểm soát.
- Cắt chuyển alias không thay thế snapshot và xác minh chất lượng dữ liệu.
- Nếu ứng dụng vẫn dùng tên concrete index `products-v1` trong cấu hình, nó sẽ không tự chuyển theo alias.
- Một alias có thể có filter/routing; khi chuyển alias phải kiểm tra các thuộc tính này để tránh thay đổi phạm vi đọc hoặc đường ghi ngoài ý muốn.

Trong những pipeline dữ liệu thời gian sử dụng data stream, nên học thêm rollover và lifecycle policy, vì quy trình backing index khác một chuỗi concrete index + alias tự quản lý.

## 9. Chọn thao tác phù hợp với mục tiêu

| Nhu cầu | Hướng thao tác | Điều phải kiểm tra |
|---|---|---|
| Tạm ngừng cả đọc và ghi trên index, giữ dữ liệu | `_close` nếu môi trường cho phép | Alias, job phụ thuộc, khả năng snapshot trước close |
| Cần truy vấn lại dữ liệu đã đóng | `_open` | Shard recovery, health, quyền, khả năng tìm kiếm |
| Ngừng ghi nhưng vẫn cho đọc | Write block hoặc chuyển write alias | Writer đã được điều phối, block đúng mục đích |
| Chuyển sang mapping/schema mới | Tạo index mới, reindex, kiểm tra, đổi alias | Tính đầy đủ dữ liệu, cutover và rollback |
| Giảm dung lượng do hết thời hạn lưu giữ | Snapshot theo chính sách rồi `DELETE /concrete-index` | Retention, data stream/ILM, danh sách đích, restore |
| Xóa một document sai | `DELETE /index/_doc/id` | ID, routing và OCC nếu cần |
| Xóa tập document theo điều kiện | `_delete_by_query` | Query, số document dự kiến, xung đột, tải |
| Xóa dữ liệu log theo thời gian tự động | Lifecycle/retention phù hợp data stream hoặc ILM | Điều kiện rollover, giai đoạn retention, quyền |
| Khôi phục index đã xóa | Restore từ snapshot còn hợp lệ | Repository, index name, compatibility, tài nguyên |

## 10. Lab an toàn: tạo → đóng → mở → xóa một index thử nghiệm

Các lệnh sau dành cho **cluster dev/test** có quyền quản trị index, sử dụng một tên dễ nhận diện `lab-index-lifecycle-001`. Chỉ thao tác trên index lab do chính bạn tạo. Nếu tên đã tồn tại, cần chọn tên khác để không ghi đè hay xóa dữ liệu của người khác.

### 10.1. Tạo index với mapping tối thiểu

```http
PUT /lab-index-lifecycle-001
{
  "mappings": {
    "properties": {
      "message": { "type": "text" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Chèn một document và chờ refresh để query nhìn thấy dữ liệu:

```http
PUT /lab-index-lifecycle-001/_doc/demo-1?refresh=wait_for
{
  "message": "Kiểm thử vòng đời index",
  "status": "demo",
  "created_at": "2026-11-29T09:00:00Z"
}
```

Kiểm tra:

```http
GET /_cat/indices/lab-index-lifecycle-001?v=true&h=index,status,health,docs.count,store.size

GET /lab-index-lifecycle-001/_doc/demo-1
```

Kết quả dự kiến: index ở trạng thái `open` và có document `demo-1`.

### 10.2. Đóng index và quan sát lỗi truy cập

```http
POST /lab-index-lifecycle-001/_close

GET /_cat/indices/lab-index-lifecycle-001?v=true&h=index,status,health,docs.count,store.size
```

Index chuyển sang `close`. Thử truy vấn:

```http
GET /lab-index-lifecycle-001/_search
{
  "query": {
    "match_all": {}
  }
}
```

Kết quả dự kiến: truy vấn không thành công do index đang closed (thường có `index_closed_exception`). Không giải thích lỗi này là document bị xóa.

### 10.3. Mở lại và kiểm tra dữ liệu

```http
POST /lab-index-lifecycle-001/_open?wait_for_active_shards=1&timeout=30s

GET /_cluster/health/lab-index-lifecycle-001?wait_for_status=yellow&timeout=30s

GET /lab-index-lifecycle-001/_doc/demo-1
```

Nếu primary đã active và quyền đúng, đọc lại `demo-1` thành công. Đây là bằng chứng dữ liệu vẫn được giữ sau close/open, không phải bằng chứng backup.

### 10.4. Xóa index lab sau khi kiểm tra đúng tên

Trước tiên xác nhận tên và trạng thái:

```http
GET /_cat/indices/lab-index-lifecycle-001?v=true&h=index,status,health,docs.count

HEAD /lab-index-lifecycle-001
```

Chỉ khi chắc chắn đây là index lab có thể bỏ và không cần giữ dữ liệu, mới chạy:

```http
DELETE /lab-index-lifecycle-001

HEAD /lab-index-lifecycle-001
```

Kết quả mong đợi: delete thành công, sau đó HEAD trả 404. Thử `POST /lab-index-lifecycle-001/_open` sẽ không làm dữ liệu cũ xuất hiện lại. Nếu index được tạo mới cùng tên, đó là **index mới**, không phải bản khôi phục từ index đã xóa.

### 10.5. Nếu muốn giữ một điểm khôi phục cho lab

Khi có snapshot repository thử nghiệm đã đăng ký, hãy tạo snapshot lúc lab index còn **open**, trước bước xóa. Việc restore sau đó nên thực hiện sang **tên index khác** để so sánh. Không nên thử quy trình backup bằng cách xóa index thật để “kiểm tra khôi phục”.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng cao | Cách xử lý |
|---|---|---|
`index_closed_exception` khi tìm kiếm | Index đã close | Kiểm tra trạng thái; mở lại nếu được phép và phù hợp |
`index_not_found_exception` sau khi delete | Index không tồn tại | Xác minh tên; nếu xóa nhầm, restore từ snapshot |
`security_exception` hoặc HTTP 403 | Thiếu quyền `manage` / `delete_index` | Kiểm tra role và danh tính; không cấp superuser tràn lan |
Alias trả sai index | Alias nhiều target hoặc cutover chưa đúng | `GET /_alias/{alias}`, kiểm tra `is_write_index` |
Open có `acknowledged: true` nhưng truy vấn lỗi | Shard chưa active hoặc recovery chưa xong | Kiểm tra `_cat/shards` và cluster health |
Delete bị chặn vì tên wildcard | `action.destructive_requires_name` hoặc hạn chế phiên bản | Chỉ định đúng concrete index, giữ nguyên safeguard |
Không xóa được write backing index | Index hiện là write index của data stream | Kiểm tra data stream, rollover/lifecycle trước |
Close bị từ chối trong môi trường managed | Chính sách/thiết lập cluster không hỗ trợ | Đọc thông báo, xem chính sách vận hành; cân nhắc ILM, write block hoặc alias |
Disk không giảm như kỳ vọng sau close | Close vẫn giữ dữ liệu | Dùng retention/snapshot/delete có kiểm soát |
Không có dữ liệu sau restore | Snapshot thiếu index, restore không đầy đủ, chọn sai tên | Kiểm tra snapshot manifest, trạng thái restore và tên index đích |

### 11.1. Kiểm tra index tồn tại và phân bổ shard

```http
HEAD /lab-index-lifecycle-001

GET /_cluster/health/lab-index-lifecycle-001?pretty

GET /_cat/shards/lab-index-lifecycle-001?v=true&h=index,shard,prirep,state,node
```

Trong môi trường lớn, các CAT API chủ yếu phục vụ người vận hành quan sát. Để tích hợp hệ thống giám sát hoặc job tự động, ưu tiên API JSON ổn định phù hợp chức năng, đồng thời lưu trace/audit của request thay đổi cấu hình.

## 12. Tích hợp vào công cụ quản trị Java/Spring

Ứng dụng Java hoặc Spring Data Elasticsearch thường làm việc với **document**, không cần quyền xóa toàn index. Các thao tác close/open/delete nên nằm trong **dịch vụ quản trị riêng**, chỉ chạy với danh tính có đủ quyền và cơ chế xác minh đích.

Với một `ElasticsearchClient` đã cấu hình sẵn, ví dụ ý tưởng sử dụng Elasticsearch Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;

public final class IndexLifecycleAdmin {
    private final ElasticsearchClient client;

    public IndexLifecycleAdmin(ElasticsearchClient client) {
        this.client = client;
    }

    public void closeLabIndex() throws Exception {
        client.indices().close(c -> c.index("lab-index-lifecycle-001"));
    }

    public void reopenLabIndex() throws Exception {
        client.indices().open(c -> c.index("lab-index-lifecycle-001"));
    }

    // Chỉ dùng với index lab được xác minh là có thể xóa.
    public void deleteLabIndex() throws Exception {
        client.indices().delete(c -> c.index("lab-index-lifecycle-001"));
    }
}
```

Đoạn mã chỉ minh họa việc gọi các API từ SDK; **chưa phải runbook production** và không nên để endpoint xóa index có thể gọi tùy ý từ giao diện người dùng. Khi xây dựng automation thật cần:

- Một **allowlist** hoặc cơ chế xác minh tên concrete index và môi trường.
- Quy trình dry-run chỉ liệt kê tài nguyên dự kiến tác động, không chạy lệnh phá hủy.
- Phân quyền tối thiểu tách khỏi tài khoản ứng dụng tìm kiếm/ingest.
- Nhật ký thực thi gồm cluster, tên index, người/job kích hoạt, request ID, kết quả và snapshot liên quan; loại bỏ credential/secret.
- Xử lý lỗi/timeouts có đối chiếu trạng thái thực tế trước khi retry. Không đoán rằng request timeout nghĩa là thao tác chưa diễn ra.

Tương tự với Spring Data Elasticsearch, nên kiểm tra phiên bản client/abstraction đang dùng và tránh để các thao tác vòng đời index bị gọi tự động trong mỗi lần khởi động ứng dụng, vì chúng ảnh hưởng tới toàn cluster.

## 13. Bài tập củng cố

### Bài 1 — Phân biệt close và delete

Tạo một index lab có vài document, đóng index rồi thử tìm kiếm. Mở lại và xác minh document vẫn còn. Sau đó xóa index lab, thử mở lại và giải thích vì sao không khôi phục được dữ liệu.

**Kết quả mong đợi:** phân biệt được dữ liệu còn tồn tại sau close với dữ liệu đã bị xóa; hiểu `_open` không phải restore.

### Bài 2 — Tìm nguy cơ từ alias

Tạo `orders-v1`, alias `orders-current` và ứng dụng test sử dụng alias. Sau đó tạo `orders-v2` và chuyển alias bằng `POST /_aliases`. Kiểm tra đích ghi, đích tìm kiếm và việc index cũ có còn tồn tại hay không.

**Kết quả mong đợi:** hiểu khác biệt giữa gỡ alias, chuyển alias và xóa concrete index; không sử dụng action `remove_index` để chuyển alias.

### Bài 3 — Xây checklist trước thao tác xóa

Giả sử có yêu cầu xóa `logs-2026.10` khỏi production. Hãy nêu thông tin cần kiểm tra: môi trường, write target, ILM/data stream, alias, số document, snapshot, khả năng restore, quyền và quan sát sau delete.

**Kết quả mong đợi:** chỉ chấp nhận thực thi khi đã xác minh rõ tên concrete index và không còn dữ liệu cần giữ.

### Bài 4 — Giữ khả năng đọc nhưng chặn ghi

Trên index lab đang open, thử dùng write block. Kiểm tra rằng thao tác ghi bị chặn trong khi truy vấn đọc vẫn có thể hoạt động; sau đó gỡ block theo quy trình.

**Kết quả mong đợi:** hiểu vì sao write block phù hợp hơn close trong một số tình huống migration.

### Bài 5 — Khôi phục sang tên mới

Với snapshot repository thử nghiệm, tạo snapshot của index lab khi nó còn open, khôi phục vào index mới và so sánh số document/mapping. Đối chiếu với trường hợp đóng/mở index để xác định cơ chế nào thực sự là phục hồi từ bản sao.

**Kết quả mong đợi:** nắm quan hệ giữa index lifecycle và snapshot/restore, không dựa vào replica hoặc close làm backup.

## 14. Câu hỏi tự kiểm tra

1. Closed index còn giữ metadata và dung lượng đĩa hay không? Khi nào nên dùng close?
2. Vì sao `DELETE /index` khác căn bản với `DELETE /index/_doc/id`?
3. Một alias đang trỏ tới hai index thì cần xem thuộc tính gì trước khi quyết định đích ghi?
4. Vì sao phải kiểm tra concrete index trước khi gửi Delete Index API?
5. `action.destructive_requires_name` bảo vệ điều gì? Có nên tắt nó để chạy wildcard cleanup không?
6. Sau khi open, tại sao nên kiểm tra shard state và cluster health?
7. Vì sao snapshot cần hoàn thành trước khi delete? Close có thể thay thế snapshot không?
8. Khi nào nên dùng write block thay vì close?
9. Vì sao không thể xóa trực tiếp write backing index đang hoạt động của data stream?
10. Sự khác nhau giữa `remove` và `remove_index` trong Aliases API là gì?
11. Nếu Delete Index request timeout, có nên lập tức gửi lại lệnh với tên dự đoán không?
12. Ứng dụng Java dùng Spring Data Elasticsearch có nên mặc định sở hữu quyền `delete_index` không? Vì sao?

## 15. Ghi nhớ

**Close** tạm ngừng đọc/ghi nhưng giữ index và dữ liệu trên đĩa; **open** đưa index đã đóng trở lại trạng thái có thể phục vụ sau khi shard sẵn sàng; **delete** loại bỏ index và không có thao tác undo trực tiếp. Quy trình an toàn bắt đầu từ việc biết chính xác tên tài nguyên và các alias/data stream liên quan, sau đó xác minh quyền, ảnh hưởng tới writer/searcher, backup và restore trước khi làm thay đổi trạng thái.

Khi vận hành Elasticsearch cho tìm kiếm toàn văn, aggregation hoặc vector search, một index có thể được nhiều ứng dụng truy cập, còn tài nguyên bên dưới được phân phối thành shard/replica. Vì vậy, thao tác vòng đời index cần được thiết kế như một thay đổi ở cấp hệ thống, kiểm soát bằng alias, quyền tối thiểu, snapshot và xác minh sau thao tác. Kinh nghiệm này cũng áp dụng khi viết công cụ quản trị bằng Java/Spring Data Elasticsearch: **API gọi lệnh ngắn, nhưng quyết định đúng tài nguyên và có đường khôi phục mới là phần quan trọng nhất.**
