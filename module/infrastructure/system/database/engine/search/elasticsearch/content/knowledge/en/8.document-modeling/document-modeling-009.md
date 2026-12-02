# Routing theo miền dữ liệu và nguy cơ phân bố lệch trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta học cách lập chỉ mục, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu hiệu năng, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Những khả năng đó đều phụ thuộc vào cách document được **phân bổ giữa các primary shard**.

Bài thuộc chương **Mô hình tài liệu** và tập trung vào **routing theo miền dữ liệu và nguy cơ phân bố lệch**. Một hệ thống đa khách hàng (*multi-tenant*) có thể lựa chọn đưa các document thuộc cùng khách hàng đến một shard để truy vấn nhanh hơn. Nhưng khi một khách hàng trở nên quá lớn hoặc quá hoạt động, shard đó có thể thành điểm nghẽn, dù cluster vẫn có nhiều node nhàn rỗi.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **routing mặc định theo `_id`** và **custom routing** theo tenant, organization, account hoặc miền nghiệp vụ.
2. Biết routing được dùng khi **index, get, update, delete, search**; không nhầm routing với filter hoặc cơ chế phân quyền.
3. Chỉ ra lợi ích của routing có chủ đích đối với phạm vi truy vấn, cache và phân bố tác vụ.
4. Phân tích **data skew**, **hot shard** và hậu quả của một khóa routing có lưu lượng quá lớn.
5. So sánh các giải pháp: giữ routing mặc định, routing theo tenant, **partitioned routing**, tách index cho tenant lớn, hoặc phân chia theo thời gian.
6. Dùng REST API để thiết kế index, gửi document, tìm kiếm đúng routing và quan sát phân bố shard.
7. Lập kế hoạch thay đổi routing an toàn khi cần reindex, di chuyển alias và đồng bộ dữ liệu từ Java/Spring Boot.

> **Nguyên tắc:** Routing là một quyết định về **vị trí lưu document và phạm vi truy vấn**. Chọn routing theo miền nghiệp vụ có thể làm truy vấn hiệu quả hơn, nhưng phải kiểm tra tính cân bằng về **kích thước dữ liệu**, **số lần ghi** và **tải tìm kiếm**.

## 2. Routing nằm ở đâu trong mô hình document?

Một **index** Elasticsearch chứa một hoặc nhiều **primary shard**; mỗi primary có thể có các **replica shard** tương ứng. Khi một document được ghi, hệ thống xác định **một primary shard logic** chịu trách nhiệm chứa document đó. Các replica giữ bản sao tương ứng để hỗ trợ tính sẵn sàng và năng lực phục vụ đọc.

Khái niệm trọng tâm:

| Thành phần | Vai trò | Cần phân biệt |
|---|---|---|
| `_id` | Định danh document trong ngữ cảnh index/routing | Không nhất thiết là khóa routing khi đã dùng custom routing |
| `_routing` | Giá trị để xác định shard logic sẽ chứa document | Là metadata định tuyến, không phải ràng buộc phân quyền |
| `number_of_shards` | Số primary shard của index | Không trực tiếp bằng số tenant hoặc số node |
| Primary shard | Đơn vị giữ một tập con document | Thường gồm nhiều tenant nếu nhiều routing key cùng ánh xạ vào một shard |
| Replica shard | Bản sao của primary tương ứng | Không chia nhỏ tải **ghi** của primary thành nhiều primary mới |
| Search routing | Thu hẹp tập shard được search | Không tương đương `term` filter để kiểm tra nội dung hay quyền truy cập |
| Shard allocation | Đặt primary và replica copy trên data node | Chọn node vật lý khác với quyết định document thuộc shard ID nào |

Trong kiến trúc phân tán, routing thường trải qua hai bước khái niệm:

1. Từ giá trị routing xác định **shard ID** bằng thuật toán băm và các tham số routing của index.
2. Từ shard ID, cluster xác định **node hiện đang giữ** primary/replica phù hợp để phục vụ request.

Do đó, **routing quyết định shard logic**, còn **allocation quyết định vị trí shard copy trên node**. Chuyển một shard từ Node A sang Node B không đồng nghĩa đổi routing của document. Thêm data node cũng không tự thay đổi số primary shard hoặc phân phối lại document giữa các primary đã tồn tại.

## 3. Routing mặc định theo `_id`

Nếu ứng dụng không gửi custom routing, Elasticsearch thường dùng giá trị `_id` làm routing. Ví dụ:

```http
PUT /product-events/_doc/e-1001
{
  "tenant_id": "tenant-a",
  "event_type": "view",
  "product_id": "P001"
}
```

Document có `_id=e-1001` được ánh xạ đến một primary shard dựa trên routing mặc định. Document khác có ID `e-1002` có thể đến shard khác dù cùng `tenant_id=tenant-a`.

**Tính chất:**

- Dễ sử dụng; Get/Update/Delete theo ID thường không cần truyền custom routing.
- Với ID có phân bố băm tốt, dữ liệu của một tenant có thể được trải ra nhiều primary.
- Search theo tenant cần quét **các shard liên quan đến index**, trừ khi có cơ chế định tuyến bổ sung có cơ sở.
- Vì tenant có document ở nhiều shard, một query theo `tenant_id` không thể mặc nhiên chỉ gửi đến một shard.

Sơ đồ khái niệm:

```mermaid
flowchart LR
    T["Tenant A có nhiều event ID"] --> E1["event-1001"]
    T --> E2["event-1002"]
    T --> E3["event-1003"]
    E1 --> S0["Primary shard 0"]
    E2 --> S2["Primary shard 2"]
    E3 --> S1["Primary shard 1"]
```

Đường đi là minh họa. Giá trị shard thực tế phụ thuộc hàm hash và cấu hình index; không thể suy shard ID chính xác chỉ từ sơ đồ.

### 3.1. Routing không có nghĩa dữ liệu được xếp theo từ khóa

Với full-text search, analyzer và inverted index quyết định cách từ khóa được lập chỉ mục bên **trong từng shard**. Routing **không phân phối document theo mức liên quan của văn bản**. Một index chứa `name:text`, `category:keyword` và `tenant_id:keyword` vẫn có thể dùng các kiểu query như `match`, `term`, `range`, aggregation hoặc vector search như thông thường.

Routing thay đổi **shard nào cần tham gia xử lý**, chứ không tự làm BM25 chính xác hơn, sửa analyzer tiếng Việt hay tạo bảo đảm rằng mọi kết quả trả về đều thuộc đúng người dùng.

## 4. Custom routing theo tenant hoặc miền dữ liệu

Trong một hệ thống SaaS có nhiều tổ chức, một ứng dụng có thể chọn:

```text
routing = tenant_id
```

Khi đó, mọi document cùng `tenant_id` và cùng giá trị routing được định tuyến đến **cùng một primary shard** trong một index không cấu hình partitioned routing. Những tenant khác vẫn có thể trùng shard do các giá trị routing khác nhau băm đến cùng shard ID.

Ví dụ request:

```http
PUT /tenant-events-v1/_doc/event-a-001?routing=tenant-a
{
  "event_id": "event-a-001",
  "tenant_id": "tenant-a",
  "event_type": "purchase",
  "message": "Đặt mua tai nghe",
  "created_at": "2026-11-29T09:00:00Z"
}
```

Có thể làm tương tự với các miền nghiệp vụ như `organization_id`, `account_id`, `store_id`, `project_id` hoặc `customer_group_id` nếu các truy vấn và vòng đời dữ liệu thực sự thường xuyên gắn với miền đó.

### 4.1. Tại sao co-location theo miền dữ liệu có ích?

Giả sử phần lớn request tìm sự kiện chỉ của một tenant:

```http
GET /tenant-events-v1/_search?routing=tenant-a
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
```

Nếu index dùng custom routing thông thường, Elasticsearch có thể gửi truy vấn này đến **shard group chứa routing `tenant-a`** thay vì mọi shard group của index. Lợi ích tiềm năng:

- Giảm số shard phải thực thi mỗi request, từ đó giảm một phần **fan-out và chi phí điều phối**.
- Cho phép những shard khác tránh một số công việc không liên quan đến tenant.
- Có thể cải thiện độ trễ và sử dụng cache khi workload theo tenant phù hợp.
- Thuận lợi khi toàn bộ truy vấn thường tập trung vào một miền dữ liệu.

Tuy nhiên, một shard group vẫn có primary và replica; Elasticsearch thường chọn **một shard copy** phù hợp cho mỗi shard group trong request, không bắt buộc truy vấn mọi replica.

### 4.2. Routing khác filter như thế nào?

Đây là khác biệt quan trọng nhất khi triển khai:

| Khía cạnh | `routing=tenant-a` | `term tenant_id: tenant-a` |
|---|---|---|
| Mục tiêu | Chọn shard cần truy vấn | Chọn document thỏa điều kiện |
| Dựa trên | Metadata routing đã dùng khi index | Trường được lập chỉ mục trong document |
| Nếu thiếu | Có thể tìm trên nhiều shard hơn | Có thể trả document của tenant khác nếu quyền/filter không được bảo vệ |
| Nếu routing sai | Có thể bỏ sót document cần tìm | Có thể không có hit hoặc lọc đúng theo dữ liệu, tùy truy vấn |
| Là kiểm soát truy cập? | **Không** | **Không đủ** nếu chỉ tin filter do client truyền |
| Có thể kết hợp? | **Có, thường nên** | **Có, cùng với kiểm soát quyền server-side** |

**Routing là tối ưu hóa vị trí truy vấn, không phải bảo mật.** Không cho client tự chọn một `tenant_id` hay routing key tùy ý rồi coi đó là bằng chứng có quyền đọc. Ứng dụng phải lấy tenant từ danh tính đã xác thực và áp dụng kiểm soát truy cập trên backend. Nếu dùng các tính năng phân quyền cấp document/field của Elasticsearch, phải cấu hình theo chính sách tương ứng; routing đơn thuần không thay thế các cơ chế đó.

### 4.3. Vì sao custom routing có thể gây nguy hiểm khi chọn nhầm khóa?

Nếu lấy `routing=country_code` cho một hệ thống nhiều triệu document:

- Chỉ có số lượng ít các giá trị như `VN`, `US`, `JP`.
- Một quốc gia có thể chiếm phần lớn dữ liệu.
- Mọi document của quốc gia đó cùng định tuyến đến một shard group.
- Dù index có nhiều primary shard, một số primary có thể gần như không có dữ liệu hoặc hoạt động.

Nếu lấy `routing=tenant_id` cho 100.000 tenant có quy mô tương đối đồng đều thì phân bố **có thể** tốt hơn. Nhưng số lượng routing key cao **không bảo đảm cân bằng** khi có một tenant chiếm 80% lượt ghi hoặc dữ liệu.

Quyết định routing cần xem cả:

1. **Cardinality**: số lượng routing key thực tế.
2. **Distribution**: kích thước dữ liệu và traffic của từng key.
3. **Query locality**: tỷ lệ request thực sự chỉ cần dữ liệu của một key.
4. **Growth**: khả năng một tenant/miền trở thành quá lớn theo thời gian.
5. **Lifecycle**: tenant có di chuyển, sáp nhập, đổi ID hoặc bị xóa không?

## 5. Data skew và hot shard

**Data skew** nghĩa là dữ liệu hoặc khối lượng công việc không phân bố đều giữa các shard. Có thể lệch theo số document, tổng byte, tốc độ ghi, tần suất tìm kiếm, lượng tính toán cho aggregation hoặc áp lực tài nguyên.

**Hot shard** là shard nhận lượng công việc lớn đến mức tạo điểm nghẽn so với các shard còn lại. Shard nóng có thể xuất hiện ngay cả khi các shard tương đương về dung lượng.

### 5.1. Ví dụ tenant lớn dồn vào một shard

Giả sử index có **4 primary shard** và **1 replica**; công việc đang phân bố như sau:

| Primary shard | Dung lượng primary | Ghi mới/giây (minh họa) | Tải search tương đối |
|---|---:|---:|---:|
| `p0` | 20 GiB | 100 | 10% |
| `p1` | 22 GiB | 120 | 12% |
| `p2` | 116 GiB | 1.500 | 65% |
| `p3` | 22 GiB | 130 | 13% |
| **Tổng** | **180 GiB** | **1.850** | **100%** |

Nếu tenant lớn được định tuyến tới `p2`:

- Primary `p2` phải xử lý phần lớn việc lập chỉ mục, update, tạo segment và merge.
- Replica của `p2` cũng cần thực hiện công việc sao chép và hỗ trợ đọc.
- Node đang giữ `p2` có thể chạm giới hạn CPU, I/O, heap hoặc queue sớm hơn các node khác.
- Truy vấn theo tenant lớn có thể vẫn bị giới hạn bởi khả năng một shard group phục vụ một request.
- Khi shard cần relocation/recovery, bản copy ~116 GiB có thể tốn nhiều thời gian và mạng hơn các shard ~20 GiB.

**Dữ liệu lệch không chỉ do routing.** Dynamic mapping bùng nổ field, nested document nhiều, analyzer nặng, vector index, wildcard query hoặc aggregation phức tạp cũng có thể tạo shard nóng dù số document cân bằng.

### 5.2. Một chỉ số lệch tải dễ hiểu

Có thể dùng tỷ số minh họa:

```text
skew_ratio_bytes = max(primary_shard_size) / avg(primary_shard_size)

Với ví dụ:
avg_size = 180 GiB / 4 = 45 GiB
skew_ratio_bytes = 116 / 45 ≈ 2,58
```

Tỷ số này cho thấy shard lớn nhất gấp khoảng 2,58 lần kích thước trung bình, nhưng **không phải ngưỡng cảnh báo chuẩn của Elasticsearch**. Nó cũng chưa nói lên tải ghi/tìm kiếm.

Một hệ thống tốt nên đo thêm:

- `max(write_ops_per_sec) / avg(write_ops_per_sec)` hoặc tỷ lệ ghi theo shard.
- `max(search_time_per_shard)`, thời gian xử lý shard chậm nhất, P95/P99 của truy vấn.
- Dung lượng đĩa và dung lượng trống từng node, disk watermark.
- Thời gian refresh, merge, indexing, search, thread-pool rejection, mức CPU/heap và I/O.
- Bất cân xứng theo tenant: `top tenant by document_count, bytes, write_rate, search_rate`.

Chỉ số chuẩn nên được thiết kế theo SLO và phương pháp thu thập của hệ thống, không dựa vào một tỷ lệ lý thuyết duy nhất.

### 5.3. Vì sao thêm replica không sửa hot shard ghi?

Nếu một tenant có custom routing cố định, mọi ghi của tenant đó vẫn đến **primary shard được chọn**. Thêm replica:

- Tạo thêm bản sao phục vụ tính sẵn sàng.
- Có thể giúp chia tải **truy vấn đồng thời**, nếu node và cache có năng lực.
- **Không biến một primary thành nhiều primary** để chia độc lập lượng ghi của cùng routing key.
- Làm tăng chi phí sao chép, lưu trữ, network và công việc merge trên các bản sao.

Vì vậy, khi nghẽn vì **write hot spot** của một tenant, chỉ tăng `number_of_replicas` thường không giải quyết gốc rễ. Cần thay đổi thiết kế phân phối document hoặc xử lý ghi, đồng thời đo từng thành phần.

## 6. Rủi ro đúng đắn dữ liệu khi sử dụng custom routing

### 6.1. Get/Update/Delete phải dùng routing tương ứng

Nếu index document với `routing=tenant-a`:

```http
PUT /tenant-events-v1/_doc/event-a-001?routing=tenant-a
{
  "event_id": "event-a-001",
  "tenant_id": "tenant-a",
  "event_type": "purchase"
}
```

Thì khi lấy, sửa hoặc xóa document, cần cung cấp **routing key phù hợp**:

```http
GET /tenant-events-v1/_doc/event-a-001?routing=tenant-a
```

```http
POST /tenant-events-v1/_update/event-a-001?routing=tenant-a
{
  "doc": {
    "event_type": "refund"
  }
}
```

```http
DELETE /tenant-events-v1/_doc/event-a-001?routing=tenant-a
```

Nếu truyền sai routing, request có thể tìm đến shard khác và **không tìm thấy document** hoặc gây ra hệ quả ngoài ý muốn tùy API/thao tác. Đây là lý do nên quy định routing ngay trong repository/service layer, tránh mỗi caller tự suy đoán.

### 6.2. Có thể trùng `_id` logic khi routing khác nhau

Elasticsearch không bảo đảm **uniqueness toàn index của `_id` đối với mọi routing key** trong mọi cách sử dụng custom routing. Ví dụ cùng ID `invoice-001` nhưng được ghi với routing `tenant-a` và `tenant-b` có thể nằm ở **hai shard khác nhau**, tạo hai document có cùng `_id` tại hai shard.

Điều này có thể là hành vi có chủ đích nếu ID chỉ duy nhất **bên trong tenant**, nhưng dễ gây lỗi nếu ứng dụng kỳ vọng `_id` là duy nhất toàn hệ thống.

Biện pháp:

- Thiết kế `_id` **ổn định và duy nhất theo phạm vi nghiệp vụ**, ví dụ `tenant-a:invoice-001`.
- Gửi routing key thống nhất trong mọi thao tác CRUD, Bulk và reindex.
- Dùng ràng buộc duy nhất trong nguồn dữ liệu giao dịch nếu nghiệp vụ cần uniqueness mạnh.
- Với entity có thể chuyển tenant, phải thiết kế quy trình xóa/ghi lại đúng routing, đồng bộ và xử lý xung đột.

Không coi `op_type=create` với một `_id` đơn lẻ là ràng buộc duy nhất toàn index khi ứng dụng có thể dùng nhiều routing key khác nhau.

### 6.3. Field `tenant_id` và routing có thể lệch nhau

Elasticsearch không tự kiểm tra `_routing=tenant-a` có trùng `_source.tenant_id=tenant-a` hay không.

Ví dụ sai logic:

```http
PUT /tenant-events-v1/_doc/event-002?routing=tenant-a
{
  "event_id": "event-002",
  "tenant_id": "tenant-b",
  "event_type": "view"
}
```

Document này đi theo routing `tenant-a` nhưng nội dung lại khai báo `tenant-b`. Truy vấn đúng filter tenant B nhưng sử dụng `routing=tenant-b` có thể **bỏ sót** nó.

Do đó phải:

1. Lấy tenant/routing từ một nguồn đã xác thực và kiểm chứng.
2. Kiểm tra ràng buộc giữa routing metadata và document body ở tầng ứng dụng/ingestion.
3. Xử lý sự kiện sai tenant trước khi lập chỉ mục.
4. Đo số lượng document không khớp quy ước khi thực hiện audit/reindex.

### 6.4. Mapping yêu cầu routing bắt buộc

Khi tất cả document của index phải dùng routing tùy biến, có thể cấu hình:

```json
{
  "mappings": {
    "_routing": {
      "required": true
    }
  }
}
```

Cấu hình này giúp phát hiện thao tác ghi thiếu routing (thường thành lỗi kiểu `routing_missing_exception`), giảm nguy cơ một số document dùng mặc định theo ID.

Tuy nhiên, nó **không xác thực quyền tenant** hoặc chứng minh body chứa đúng tenant. Ngoài ra, ứng dụng phải chuẩn hóa tất cả code paths: realtime Get, Update, Delete, Bulk, ingestion pipeline, reindex, test và các job dọn dữ liệu.

## 7. Lựa chọn mô hình routing cho từng miền dữ liệu

Không phải mọi hệ thống multi-tenant đều nên dùng `routing=tenant_id`. So sánh các chiến lược:

| Chiến lược | Khi phù hợp | Lợi ích | Chi phí/rủi ro |
|---|---|---|---|
| Routing mặc định theo `_id` | Tenant có quy mô lớn hoặc truy vấn thường xuyên xuyên tenant | Phân bố dữ liệu theo ID, dễ CRUD | Truy vấn từng tenant phải search nhiều shard; phụ thuộc phân bố ID |
| Custom routing theo `tenant_id` | Nhiều tenant vừa/nhỏ, truy vấn chủ yếu theo một tenant | Giảm fan-out cho query theo tenant, truy vấn có locality | Tenant lớn gây hot shard; routing phải nhất quán |
| Custom routing theo khóa có độ phân tán cao hơn | Có thể tạo miền truy vấn nhỏ hơn, hoặc chia workload | Giảm tập trung vào một routing key | Truy vấn tenant tổng thể có thể cần nhiều routing key |
| Partitioned routing | Tenant lớn hơn mức một shard có thể xử lý, nhưng vẫn cần giới hạn tập shard tìm kiếm | Một key có thể phân bố qua một **nhóm shard** | Fan-out tăng so với một shard; đòi hỏi cấu hình/thiết kế trước |
| Index riêng cho tenant lớn | Ít tenant rất lớn, cần tùy chỉnh capacity và lifecycle | Cách ly tài nguyên/retention tương đối rõ | Quá nhiều index/shard nếu tách mọi tenant nhỏ |
| Tách theo thời gian/data stream | Log/event, dữ liệu truy vấn theo thời gian, retention rõ | Rollover, quản lý dữ liệu tăng trưởng | Nhiều backing index và query xuyên thời gian; routing vẫn phải thiết kế |

### 7.1. Hybrid: shared index cho phần lớn tenant, index riêng cho tenant rất lớn

Ví dụ 100.000 tenant, nhưng chỉ 20 tenant đặc biệt lớn:

- Phần lớn tenant dùng **shared index** và routing theo tenant.
- Các tenant lớn được chuyển sang index riêng hoặc nhóm index theo workload.
- Ứng dụng có **tenant-to-index routing registry** để xác định index phù hợp khi CRUD/search.
- Khi tenant tăng quy mô, dùng một quy trình reindex/catch-up/chuyển read-write target có kiểm soát.

Giải pháp này giúp hạn chế số shard quá lớn do tạo mỗi tenant một index, đồng thời tránh để tenant khổng lồ chiếm hầu hết một shared shard.

**Cần lưu ý:** tách index không tự bảo đảm cô lập tài nguyên mạnh nếu tất cả index cùng dùng data node; muốn có mức cách ly cao hơn có thể cần data tier/node placement hoặc cluster độc lập theo SLO.

### 7.2. Routing theo khóa nhóm nhỏ hơn tenant

Nếu truy vấn thường ở phạm vi một **project** bên trong tenant, ứng dụng có thể dùng routing như:

```text
routing = tenant_id + ":" + project_id
```

Khi đó event của các project khác nhau có thể trải sang nhiều shard. Nhưng truy vấn **toàn tenant** không còn giới hạn vào một shard đơn lẻ; muốn giới hạn fan-out phải biết danh sách routing keys liên quan hoặc truy vấn toàn index.

Không nên thêm một giá trị ngẫu nhiên vào routing chỉ để làm đều dữ liệu nếu chức năng tìm kiếm không biết cách tìm đủ các phân vùng đó. Mọi thay đổi routing phải được đánh giá cùng các **đường truy vấn chủ đạo**.

## 8. Partitioned routing: chia một khóa routing lên nhiều shard

Elasticsearch cung cấp cơ chế **partitioned routing** thông qua `index.routing_partition_size` khi tạo index. Thay vì ánh xạ mỗi routing key vào một primary shard, cơ chế này cho phép một routing key được phân bố trên **một tập con các primary shard**. Vị trí của document còn được phân biệt bởi `_id` theo cơ chế phân vùng.

Ví dụ khái niệm: một index có 8 primary và `routing_partition_size=2`. Khi đó tenant A có thể phân tán document trên một nhóm hai shard thay vì chỉ một shard.

Để hình dung:

```mermaid
flowchart TD
    A["Routing: tenant-a"] --> G["Nhóm shard của tenant A"]
    G --> S2["Primary 2"]
    G --> S3["Primary 3"]
    B["Routing: tenant-b"] --> H["Nhóm shard của tenant B"]
    H --> S0["Primary 0"]
    H --> S6["Primary 6"]
```

Sơ đồ chỉ minh họa **số shard trong nhóm**, không thể hiện kết quả hash thực tế. Các nhóm có thể chồng nhau; không có một shard riêng biệt được cấp phát cho mỗi tenant.

Cấu hình mẫu **khi tạo index mới**:

```http
PUT /tenant-events-partitioned-v1
{
  "settings": {
    "number_of_shards": 8,
    "number_of_replicas": 1,
    "routing_partition_size": 2
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "event_id": { "type": "keyword" },
      "message": { "type": "text" },
      "created_at": { "type": "date" }
    }
  }
}
```

Các điều kiện cần nhớ:

- `index.routing_partition_size` được đặt **lúc tạo index**; cấu hình phải tương thích số primary shard và các yêu cầu của phiên bản Elasticsearch.
- Partitioned routing yêu cầu **routing bắt buộc** khi index document.
- Một truy vấn `?routing=tenant-a` có thể cần gửi tới **nhóm shard** tương ứng (trong ví dụ là hai shard), nên lợi thế giảm fan-out nhỏ hơn so với custom routing một shard nhưng có khả năng phân tán tải tốt hơn.
- Cần đánh giá những hạn chế của partitioned routing, bao gồm khả năng kết hợp với mapping kiểu `join` và mô hình parent-child; không tự giả định mọi thiết kế quan hệ document vẫn hoạt động như index thông thường.
- Khả năng phân bố tải thực tế còn phụ thuộc ID document, hash, kích thước tenant, shard allocation và tài nguyên node.

**Không thể bật partitioned routing như một “công tắc” để tách những document đã được định tuyến và lập chỉ mục ở một thiết kế khác.** Khi thay routing policy hoặc kiểu index, thường cần index mới và reindex dữ liệu theo quy tắc mới.

## 9. Thực hành từ đầu với REST API

Ví dụ này xây dựng một **shared index cho nhiều tenant** với custom routing thông thường; các request phù hợp khi chạy trong Kibana Dev Tools hoặc chuyển sang HTTP client. Đây là môi trường lab: cần quyền tạo index, ghi và đọc tương ứng.

### 9.1. Tạo index và yêu cầu routing bắt buộc

```http
PUT /tenant-events-v1
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "event_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "event_type": { "type": "keyword" },
      "message": { "type": "text" },
      "amount_minor": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

**Ý nghĩa:** một index có 4 primary, 1 replica trên mỗi primary (tổng 8 shard copy nếu được phân bổ đầy đủ). `_routing.required=true` giúp ngăn ghi document không kèm routing.

Nếu lab chỉ có một data node, trạng thái có thể `yellow` do không thể đặt replica cùng node với primary; đây là trạng thái allocation, không làm thay đổi quy tắc routing.

### 9.2. Ghi document của hai tenant

```http
PUT /tenant-events-v1/_doc/tenant-a:event-001?routing=tenant-a&refresh=wait_for
{
  "event_id": "event-001",
  "tenant_id": "tenant-a",
  "event_type": "purchase",
  "message": "Mua tai nghe Bluetooth",
  "amount_minor": 1590000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /tenant-events-v1/_doc/tenant-a:event-002?routing=tenant-a&refresh=wait_for
{
  "event_id": "event-002",
  "tenant_id": "tenant-a",
  "event_type": "search",
  "message": "Tìm kiếm tai nghe chống ồn",
  "amount_minor": 0,
  "created_at": "2026-11-29T09:05:00Z"
}
```

```http
PUT /tenant-events-v1/_doc/tenant-b:event-001?routing=tenant-b&refresh=wait_for
{
  "event_id": "event-001",
  "tenant_id": "tenant-b",
  "event_type": "purchase",
  "message": "Mua bàn phím cơ",
  "amount_minor": 990000,
  "created_at": "2026-11-29T09:10:00Z"
}
```

Ở đây `_id` được cấu tạo theo `tenant_id:event_id` để tránh trùng ID logic giữa các tenant. Giá tiền là `long` tính theo đơn vị nhỏ nhất để không phụ thuộc vào phép làm tròn số thực khi lọc/tổng hợp.

### 9.3. Tìm kiếm có routing và filter

```http
GET /tenant-events-v1/_search?routing=tenant-a
{
  "query": {
    "bool": {
      "must": [
        { "match": { "message": "tai nghe" } }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "range": { "created_at": { "gte": "2026-11-01" } } }
      ]
    }
  },
  "sort": [
    { "created_at": "desc" }
  ],
  "size": 10
}
```

Giải thích:

- `routing=tenant-a` thu hẹp tập shard cần tìm.
- `term tenant_id=tenant-a` giới hạn document theo nội dung đã lập chỉ mục.
- `match message` sử dụng analyzer để tìm toàn văn; chất lượng tiếng Việt còn phụ thuộc mapping/analyzer thực tế.
- `range created_at` lọc theo thời gian.
- `sort` theo thời điểm; vì chỉ sắp xếp theo date, `_score` có thể không được theo dõi hoặc không dùng để xếp hạng theo độ liên quan.
- Ứng dụng phải kiểm tra authorization ngoài việc gửi filter/routing, rồi xử lý `timed_out` và `_shards.failed` nếu cần kết quả đầy đủ.

### 9.4. Tìm kiếm không truyền routing

```http
GET /tenant-events-v1/_search
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
```

Nếu mọi document của tenant A được index với cùng routing `tenant-a`, query này vẫn có thể tìm thấy chúng vì sẽ tìm trên các shard liên quan của toàn index. Nhưng nó có thể phải làm nhiều shard work hơn.

**So sánh:** Hai query có thể trả dữ liệu giống nhau nhưng khác số shard đã tham gia, chi phí điều phối và thời gian thực thi. Dữ liệu lab ít document không đủ để chứng minh lợi thế hiệu năng; cần chạy với tập dữ liệu có phân bố và traffic giống thật.

### 9.5. Kiểm tra đọc theo ID và routing

```http
GET /tenant-events-v1/_doc/tenant-a:event-001?routing=tenant-a
```

Với mapping `_routing.required=true`, thử thiếu routing:

```http
GET /tenant-events-v1/_doc/tenant-a:event-001
```

Mục đích là quan sát Elasticsearch xử lý request thiếu routing ở endpoint này trong phiên bản đang chạy. Đừng tự suy ra nếu client nhận `404` rằng document chắc chắn không tồn tại; với custom routing, thiếu hoặc sai routing là một nguyên nhân quan trọng cần kiểm tra.

Thử indexing một document **thiếu routing**:

```http
PUT /tenant-events-v1/_doc/tenant-a:event-003
{
  "event_id": "event-003",
  "tenant_id": "tenant-a",
  "event_type": "view",
  "message": "Xem sản phẩm",
  "amount_minor": 0,
  "created_at": "2026-11-29T09:15:00Z"
}
```

Với `_routing.required=true`, request này phải bị từ chối thay vì âm thầm dùng routing mặc định. Đọc HTTP status cùng `error.type` và `error.reason` để xác nhận lý do.

### 9.6. Quan sát phân bố shard

```http
GET /_cat/shards/tenant-events-v1?v&h=index,shard,prirep,state,docs,store,node
```

Để xem thống kê ở mức shard:

```http
GET /tenant-events-v1/_stats?level=shards
```

Để xem cluster health của index:

```http
GET /_cluster/health/tenant-events-v1?level=shards
```

Các trường đáng xem:

| Nguồn | Dữ liệu | Cách diễn giải |
|---|---|---|
| `_cat/shards` | `shard`, `prirep`, `docs`, `store`, `node` | Shard nào lớn, có bao nhiêu bản copy, nằm trên node nào |
| `_stats?level=shards` | Thống kê indexing, search, store theo shard copy | Có shard nào xử lý nhiều công việc hơn phần còn lại không |
| `_cluster/health` | `status`, `active_shards`, `unassigned_shards` | Có bản copy chưa được gán, index `green/yellow/red` không |
| Log/metrics ứng dụng | Tenant ID, QPS, tốc độ ingest, thời gian truy vấn | Tenant nào tạo tải và request pattern nào gây nóng |

Không chỉ dựa vào counter tích lũy của `_stats` để kết luận tốc độ hiện tại. Muốn tính **ops/s**, phải so sánh số đếm ở hai mốc thời gian phù hợp, xử lý restart/reset counter và phân biệt primary/replica để tránh đếm trùng.

### 9.7. Kiểm thử bằng dữ liệu lệch tải

Tạo dữ liệu mô phỏng:

- Tenant A: khoảng 60% document và 75% thao tác ghi.
- Tenant B–Z: tổng cộng 40% document và 25% thao tác ghi.
- Các tenant có cùng schema, nhưng tần suất truy vấn và kích thước message khác nhau.

Đo ít nhất hai thiết kế trên **hai index mới độc lập**:

1. Index A: routing mặc định theo ID.
2. Index B: routing theo `tenant_id`.

Giữ tương đương số primary/replica, mapping, kích thước dữ liệu và cấu hình refresh. Đo **tốc độ ghi**, **P95/P99 search theo tenant**, **dung lượng/shard**, **CPU/I/O/node**, **thời gian recovery** và mức độ lệch tải. Không xem chênh lệch trong một vài truy vấn lab là benchmark đã đủ tin cậy.

## 10. Có thể đo routing tới shard nào không?

Trong vận hành, đôi khi cần xác định document được gửi tới shard ID nào. Có thể dùng API giải thích routing của một request tìm kiếm với tùy chọn phù hợp hoặc quan sát `_shard` trong một số API/response hỗ trợ, nhưng nên kiểm tra **hợp đồng API theo phiên bản** và tránh suy luận từ `_id` bằng hàm hash viết lại không khớp cấu hình cluster.

Một cách có thể thực hành là dùng **Search Shards API**:

```http
GET /tenant-events-v1/_search_shards?routing=tenant-a
```

Response cho thấy shard group có thể tham gia khi search với routing tương ứng. Khi đối chiếu với request:

```http
GET /tenant-events-v1/_search_shards?routing=tenant-b
```

Có thể thấy hai tenant nằm cùng hoặc khác shard group; **routing key khác nhau không có nghĩa chắc chắn khác shard**. Với partitioned routing, một key có thể ánh xạ tới nhiều shard group. Công cụ này hữu ích cho kiểm chứng routing nhưng không thay cho đo latency/CPU.

### 10.1. Khi shard allocation đổi node thì sao?

Nếu node chứa một shard bị lỗi hoặc cluster cân bằng lại, shard copy có thể chuyển vị trí vật lý. Routing vẫn xác định **shard ID** theo cấu hình index; cluster điều phối đến node đang nắm copy phù hợp. Ứng dụng không nên hardcode tên node để định tuyến document.

Đó là lý do một Java/Spring Boot client thường kết nối qua endpoint cluster/load balancer theo thiết kế triển khai và để Elasticsearch giải quyết shard placement, thay vì tự lưu bảng `tenant → node`.

## 11. Thay đổi routing khi dữ liệu đã tồn tại

Routing là một phần của **địa chỉ logic** của document trong index. Không thể chỉ sửa `tenant_id` trong `_source` và mong Elasticsearch chuyển document sang shard khác đúng với tenant mới.

Ví dụ document trước đó được index với `routing=tenant-a` nhưng sau này chuyển quyền sở hữu sang `tenant-b`. Cách xử lý phải được thiết kế rõ, thường gồm:

1. Xác định document bằng `_id` và routing cũ.
2. Kiểm tra quyền chuyển tenant và trạng thái nguồn dữ liệu giao dịch.
3. Tạo document mới với routing mới; xử lý ID và uniqueness.
4. Xóa document cũ bằng **routing cũ**.
5. Kiểm tra kết quả tìm kiếm theo cả tenant cũ/mới và xử lý retry/rollback.

Các thao tác này **không phải transaction ACID đa document** của Elasticsearch. Với yêu cầu nhất quán cao, cần một source of truth và quy trình sự kiện/điều phối phù hợp. Không thực hiện chuyển tenant bằng các thao tác rời rạc không có chiến lược xử lý lỗi.

### 11.1. Reindex giữa hai cách routing

Khi chuyển từ routing mặc định sang routing theo tenant:

- Tạo **index mới** với mapping, số primary, replica và `_routing.required` theo thiết kế đích.
- Tổ chức một pipeline **đọc dữ liệu từ nguồn** và ghi document với `routing=tenant_id` chính xác.
- Nếu dùng `_reindex`, phải kiểm tra kỹ **chính sách giữ/thay routing** cho destination và cách lấy tenant key; mặc định không tự suy `tenant_id` thành routing mong muốn.
- Bảo đảm không bỏ sót **create/update/delete** xuất hiện trong khi đang chuyển dữ liệu, ví dụ qua transactional outbox/CDC, dual-write có kiểm soát hoặc tạm dừng ghi.
- Kiểm tra số document, uniqueness, trường `tenant_id` và kết quả truy vấn/aggregation ở cả hai index.
- Chuyển **read/write alias** khi có bằng chứng index đích đã sẵn sàng, rồi theo dõi sai lệch và kế hoạch rollback.

Sơ đồ:

```mermaid
flowchart LR
    DB[("PostgreSQL: source of truth")] --> EVT["Outbox / CDC"]
    EVT --> IX["Indexer: normalize tenant + routing"]
    IX --> V1[("events-v1: default routing")]
    IX --> V2[("events-v2: tenant routing")]
    API["Spring Boot Search API"] --> ALIAS["Alias events-read"]
    ALIAS --> V1
    ALIAS -. "Chuyển có kiểm soát" .-> V2
```

Sơ đồ minh họa giai đoạn di chuyển; không bắt buộc một hệ thống thực luôn đồng thời ghi cả v1 và v2. Tùy cấu trúc nguồn, có thể reindex rồi replay sự kiện bù trước khi cutover.

### 11.2. Alias với routing là một khả năng, nhưng không thay thế quy tắc ở ứng dụng

Elasticsearch hỗ trợ alias có các thuộc tính routing cho index/search theo trường hợp phù hợp. Một alias theo tenant có thể giúp đóng gói một routing key; tuy nhiên, **số lượng alias rất lớn** tạo chi phí metadata/quản trị, và alias không phải ranh giới bảo mật tự thân.

Trước khi dùng alias trên nhiều index hoặc tạo nhiều alias tenant, cần đánh giá:

- Tên alias/index và quy tắc write target (ví dụ `is_write_index`).
- Routing được áp dụng cho search và indexing có khớp không.
- Tính an toàn của việc ghi document qua alias và khả năng truy vấn cross-tenant.
- Chi phí cluster state và vòng đời tạo/xóa alias.

## 12. Tích hợp trong Java / Spring Boot

Mô hình hóa routing một cách **nhất quán ở tầng ứng dụng** quan trọng hơn việc viết thêm một query parameter trong từng controller.

### 12.1. Hợp đồng rõ ràng cho định danh và tenant

Một DTO có thể biểu diễn:

```java
public record TenantEvent(
    String eventId,
    String tenantId,
    String eventType,
    String message,
    long amountMinor,
    String createdAt
) {}
```

Thiết kế repository/search gateway nên quy định:

- `tenantId` lấy từ **security context** hoặc nguồn đã xác thực, không chấp nhận tự do từ query string nếu không kiểm tra.
- `routing` được tạo từ `tenantId` theo một hàm duy nhất.
- `_id` theo quy tắc ổn định, ví dụ `tenantId + ":" + eventId`.
- Mọi Get/Update/Delete đều truyền routing đó.
- Search theo tenant vừa chỉ định routing, vừa đưa bộ lọc tenant vào Query DSL và kiểm tra quyền ở backend.

### 12.2. Ví dụ Java API Client

Ví dụ sử dụng **Elasticsearch Java API Client** kiểu fluent. Chi tiết các method và overload phụ thuộc phiên bản client phù hợp với Elasticsearch đang dùng:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class TenantEventGateway {
    private final ElasticsearchClient client;
    private final String index = "tenant-events-v1";

    public TenantEventGateway(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse save(TenantEvent event) throws java.io.IOException {
        String tenantId = requireTenant(event.tenantId());
        String documentId = tenantId + ":" + event.eventId();

        return client.index(i -> i
            .index(index)
            .id(documentId)
            .routing(tenantId)
            .document(event)
        );
    }

    public SearchResponse<TenantEvent> searchTenant(
        String authorizedTenantId
    ) throws java.io.IOException {
        String tenantId = requireTenant(authorizedTenantId);

        return client.search(s -> s
            .index(index)
            .routing(tenantId)
            .query(q -> q
                .term(t -> t
                    .field("tenant_id")
                    .value(tenantId)
                )
            ),
            TenantEvent.class
        );
    }

    private String requireTenant(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant ID");
        }
        return tenantId;
    }
}
```

**Điều kiện của ví dụ:** dữ liệu gửi đi có tên JSON field `tenant_id`, `event_id`... khớp mapping; Java record dùng camelCase nên **cần cấu hình serializer/annotation hoặc DTO phù hợp**. Không giả định client Java tự đổi `tenantId` thành `tenant_id`. Trong triển khai thật phải thống nhất cách serialization trước khi chạy ví dụ này.

Để tránh lỗi schema có thể:

- Sử dụng Java record với tên property trùng JSON, hoặc
- Tạo DTO dành riêng cho Elasticsearch với annotation của mapper, hoặc
- Dùng converter rõ ràng giữa domain object và document JSON.

Khi dùng Spring Data Elasticsearch, có thể chỉ định routing trong entity/annotation hoặc qua các API ElasticsearchOperations/IndexQuery tùy phiên bản. Quan trọng là **mọi đường ghi/đọc đều dùng cùng routing**, kể cả job đồng bộ hoặc Bulk API. Trước khi lựa chọn cụ thể, đối chiếu phiên bản Spring Data và Elasticsearch Java API Client.

### 12.3. Một lỗi dễ bỏ sót: Bulk không có routing cho từng action

Bulk dùng NDJSON, và routing thuộc **metadata của action**, không tự động lấy từ JSON body. Ví dụ:

```http
POST /_bulk
{ "index": { "_index": "tenant-events-v1", "_id": "tenant-a:event-010", "routing": "tenant-a" } }
{ "event_id": "event-010", "tenant_id": "tenant-a", "event_type": "view", "message": "Xem tai nghe", "amount_minor": 0, "created_at": "2026-11-29T10:00:00Z" }
{ "index": { "_index": "tenant-events-v1", "_id": "tenant-b:event-010", "routing": "tenant-b" } }
{ "event_id": "event-010", "tenant_id": "tenant-b", "event_type": "view", "message": "Xem chuột", "amount_minor": 0, "created_at": "2026-11-29T10:01:00Z" }
```

Payload Bulk cần định dạng NDJSON và kết thúc bằng newline khi gửi qua HTTP client phù hợp. Trong Dev Tools, cách hiển thị có thể khác cURL.

Bulk HTTP `200` có thể chứa `errors:true` và item thất bại. Hãy kiểm tra từng item `status`/`error`; nếu thiếu routing mà mapping yêu cầu, item đó có thể lỗi trong khi item khác thành công.

## 13. Bảo mật, nhất quán và giới hạn của routing

Routing giúp hiệu năng và locality, nhưng có ba ranh giới phải được bảo vệ:

**Ranh giới quyền truy cập:** Bất kỳ request nào chỉ cần thêm `routing=tenant-b` mà không có kiểm soát truy cập thích hợp đều có thể bị dùng để thử đọc dữ liệu khác tenant. Bảo mật phải đặt ở xác thực, phân quyền, network/TLS và các lớp kiểm tra tenant của ứng dụng.

**Ranh giới nhất quán:** Routing theo tenant không tạo transaction cho nhiều document. Elasticsearch vẫn có near real-time visibility, các thao tác qua nhiều shard hoặc hệ thống khác không tự có strong consistency.

**Ranh giới vận hành:** Routing giúp giảm fan-out nhưng có thể làm nóng một shard, kéo dài relocation/recovery và tạo vùng lỗi không cân bằng. Khi dùng vector search/aggregation, tải cũng phụ thuộc cấu trúc index và phân bố dữ liệu, không chỉ số document.

Quy trình kiểm tra trước production:

| Câu hỏi | Nếu trả lời chưa rõ |
|---|---|
| Mỗi tenant lớn nhất hiện có bao nhiêu document/GB, ghi và truy vấn/giây? | Chưa đủ dữ liệu để chọn `routing=tenant_id` |
| Tỷ lệ request query một tenant so với query toàn bộ index là bao nhiêu? | Chưa biết fan-out sẽ giảm được bao nhiêu |
| Nếu một tenant gấp 10 lần lưu lượng, shard nào sẽ nóng? | Cần thử dữ liệu lệch và benchmark |
| Client có dùng routing trong GET/UPDATE/DELETE và Bulk? | Có nguy cơ bỏ sót hoặc tạo trùng document |
| Có kiểm tra tenant ID trong body bằng danh tính đã xác thực? | Có nguy cơ rò rỉ dữ liệu hoặc sai partition logic |
| Tenant có chuyển chủ sở hữu hoặc cần di chuyển sang index khác không? | Cần quy trình migrate, reindex, catch-up và rollback |
| Có đủ node/capacity và snapshot/restore không? | Routing không tự đảm bảo chịu lỗi hoặc phục hồi |

## 14. Bài tập thực hành

### Bài 1 — Phân biệt routing mặc định và custom routing

Một index có 6 primary shard, mỗi tenant có 20.000 document. Hãy mô tả vị trí dữ liệu khi:

1. Không truyền `routing`, `_id` là ID ngẫu nhiên.
2. Truyền `routing=tenant_id` cho mọi document.
3. Truyền `routing=tenant_id + ":" + project_id`.

Với mỗi phương án, phân tích query toàn tenant và query theo một project cần đến những shard nào, cùng rủi ro phân bố lệch.

### Bài 2 — Sự cố GET không tìm thấy

Indexer ghi document `_id=tenant-a:invoice-001` với `routing=tenant-a`. API đọc theo ID nhưng không truyền routing và trả lỗi/không tìm thấy.

Xác định nguyên nhân có thể, cách kiểm tra trên REST API và cách sửa tầng repository. Vì sao việc đổi `_routing.required` không thay thế trách nhiệm client gửi đúng routing?

### Bài 3 — Dữ liệu sai tenant và routing

Một document có `tenant_id=tenant-b` trong `_source` nhưng được ghi bằng `routing=tenant-a`.

- Kết quả truy vấn `?routing=tenant-b` và `term tenant_id=tenant-b` có thể như thế nào?
- Truy vấn toàn index chỉ dùng filter `tenant_id=tenant-b` có thể thấy điều gì?
- Thiết kế validation, log/quarantine và cách sửa dữ liệu đã index sai.

### Bài 4 — Phân tích hot shard

Một cluster có 8 primary shard và 1 replica. Chỉ một tenant chiếm 70% dữ liệu và 80% lượng ghi của index; hệ thống dùng `routing=tenant_id`.

1. Vì sao tăng thêm replica chưa chắc giảm bottleneck ghi?
2. Tăng data node có nhất thiết khiến tenant đó phân bố đều giữa nhiều primary không?
3. So sánh partitioned routing, tách index cho tenant lớn và routing theo project.
4. Đề xuất các metrics chứng minh một phương án cải thiện P95/P99, throughput và recovery.

### Bài 5 — Partitioned routing

Thiết kế index mới có 8 primary và `routing_partition_size=2`. Ghi một tập document với `routing=tenant-large` và ID đa dạng.

- Dùng `_search_shards` để kiểm chứng số shard group tham gia khi query có routing.
- So sánh với index custom routing thường chỉ dùng một shard group.
- Giải thích đánh đổi giữa tính locality và năng lực phân tán dữ liệu.
- Kiểm tra các điều kiện mapping/routing và giới hạn với parent-child.

### Bài 6 — Di chuyển index theo routing mới

Một hệ thống Spring Boot đã chạy shared index với routing mặc định. Giờ cần custom routing theo tenant.

Lập kế hoạch: mapping/index mới, chiến lược reindex bảo đảm routing đích đúng, CDC/outbox để theo kịp update/delete, kiểm tra số lượng dữ liệu, chuyển alias có kiểm soát và rollback. Giải thích vì sao **chỉ reindex một lần rồi đổi alias** có thể bỏ sót thay đổi.

### Bài 7 — Thiết kế bảo mật

Trong multi-tenant API, người dùng chỉ được phép truy cập dữ liệu tenant A.

- Vì sao không nên cho người dùng tự truyền `routing=tenant-b` rồi tin request đó?
- Thiết kế cách lấy tenant từ security context và kiểm tra nhất quán với `_source.tenant_id`.
- Phân biệt tenant filter ở Elasticsearch với thực thi authorization.
- Nêu cách giám sát và điều tra truy vấn hoặc document có tenant metadata bất thường.

### Bài 8 — Chọn chiến lược theo dữ liệu

Có 100.000 tenant nhỏ, 10 tenant rất lớn; phần lớn query chỉ tìm một tenant nhưng 10% request tổng hợp xuyên tenant. Đề xuất ít nhất hai kiến trúc và giải thích khi nào chọn:

- Shared index routing theo tenant.
- Shared index + dedicated index cho tenant lớn.
- Partitioned routing hoặc routing theo project.
- Default routing + filter nếu workload phù hợp.

Trình bày rõ giả định dung lượng, QPS, tài nguyên, độ lệch và quy trình migration khi tenant tăng trưởng.

## 15. Kiến thức cần nhớ

- **Default routing** thường dựa trên `_id`; document của một tenant có thể nằm ở nhiều shard.
- **Custom routing** gom document theo khóa miền dữ liệu về cùng shard group trong cách định tuyến thông thường, có thể giảm fan-out cho truy vấn gắn với miền đó.
- **Routing khác filtering và authorization**: phải dùng filter và kiểm soát quyền đúng ở backend.
- **Data skew/hot shard** xuất hiện khi kích thước hoặc workload lệch; thêm replica không biến một routing key thành nhiều primary để chia tải ghi.
- **Partitioned routing** cho phép một routing key trải trên tập con shard, đổi lấy thêm fan-out và yêu cầu thiết kế trước.
- **CRUD và Bulk** cần routing thống nhất; cùng `_id` với routing khác có thể tạo nhiều document logic ngoài ý muốn.
- **Reindex, alias cutover và đồng bộ dữ liệu** cần kế hoạch khi thay routing hoặc di chuyển tenant; kiểm tra kết quả truy vấn và dữ liệu trước khi hoàn tất.

Chọn routing nên bắt đầu bằng **đơn vị truy vấn chủ đạo, phân bố tenant thực tế và khả năng tăng trưởng**, rồi mới quyết định nên gom hay chia dữ liệu. Với Elasticsearch trong ứng dụng Java/Spring Data Elasticsearch, một routing policy nhất quán và có kiểm thử là điều kiện quan trọng để vừa đạt hiệu năng, vừa bảo đảm dữ liệu được đọc và cập nhật đúng miền nghiệp vụ.
