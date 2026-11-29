# Chi phí cập nhật tài liệu lớn và giới hạn kích thước trong Redis JSON

Redis có thể lưu một tài liệu JSON hoàn chỉnh, ví dụ hồ sơ người dùng, cấu hình sản phẩm hoặc trạng thái đơn hàng. Khi ứng dụng cần sửa một thuộc tính nhỏ bên trong tài liệu lớn, cách lưu và lệnh cập nhật được chọn sẽ quyết định lượng dữ liệu phải truyền qua mạng, chi phí xử lý ở Redis và ở Java, mức sử dụng RAM, cũng như rủi ro tranh chấp giữa các request đồng thời.

Có **hai cách rất khác nhau** thường bị gọi chung là “lưu JSON trong Redis”:

1. **Redis String chứa văn bản JSON**: dùng `GET`/`SET` thông thường, ứng dụng thường phải lấy cả chuỗi, sửa JSON rồi ghi lại toàn bộ.
2. **Redis JSON (RedisJSON/JSON capability)**: dùng nhóm lệnh như `JSON.SET`, `JSON.GET`, `JSON.NUMINCRBY` để thao tác theo đường dẫn bên trong tài liệu.

Cách thứ hai giúp nhiều thao tác tránh phải truyền toàn bộ tài liệu giữa Redis và client, **nhưng không có nghĩa mọi cập nhật một field đều có chi phí O(1)**. Redis vẫn phải quản lý cây JSON, bộ nhớ, phân bổ lại dữ liệu, ghi nhận thay đổi và phục vụ các client khác. Tài liệu quá lớn cũng có thể trở thành **hot key**, gây tăng độ trễ và làm khó việc phân chia tải trong Redis Cluster.

Bài thuộc chương **JSON** của mô-đun Redis về String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Trọng tâm là **chi phí cập nhật tài liệu lớn và giới hạn kích thước**, không phải xây dựng một trình truy vấn JSON đầy đủ.

> **Điều kiện môi trường:** Các lệnh có tiền tố `JSON.` cần một phiên bản/kiểu triển khai Redis **có hỗ trợ tính năng Redis JSON**, chẳng hạn Redis Stack hoặc bản phân phối có tích hợp chức năng phù hợp. Một Redis Server không có JSON capability sẽ báo `ERR unknown command 'JSON.SET'`. Không nhầm lệnh `JSON.SET` với `SET` của String.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chi phí cập nhật **String JSON nguyên khối** với **Redis JSON cập nhật theo path**.
2. Hiểu các tầng chi phí: phân tích JSON, tìm path, thay node, phân bổ RAM, serialize response, truyền mạng, persistence và replication.
3. Dùng `JSON.SET` ở **root** và **path**, `JSON.GET` chọn lọc, `JSON.NUMINCRBY` cùng các lệnh mảng trong bài lab.
4. Giải thích vì sao cập nhật một nhánh nhỏ không có nghĩa kích thước tài liệu tổng thể được giới hạn hoặc mọi thao tác có chi phí hằng số.
5. Nhận diện rủi ro của mảng lớn, document lồng nhau sâu, nhiều path match và truy vấn trả về toàn bộ tài liệu.
6. Phân biệt giới hạn **theo byte**, số field/phần tử, độ sâu, tổng số key, RAM và thông lượng; không áp đặt nhầm giới hạn String cho JSON.
7. Chọn khi nào nên giữ nguyên tài liệu, khi nào nên chia thành nhiều key/Hash/Stream và điều đó tác động gì tới Redis Cluster.
8. Thiết kế benchmark, metric và chính sách vận hành để tránh cập nhật JSON lớn làm giảm p95/p99 latency.

## 2. Mô hình dữ liệu và hai cách lưu JSON

Giả sử hệ thống thương mại lưu một đơn hàng:

```json
{
  "id": "order-1001",
  "userId": "user-42",
  "status": "created",
  "total": 350000,
  "shipping": {
    "city": "Da Nang",
    "priority": false
  },
  "items": [
    {"sku": "sku-1", "qty": 2, "price": 100000},
    {"sku": "sku-2", "qty": 1, "price": 150000}
  ],
  "events": []
}
```

Cấu trúc này chứa một số field nhỏ như `status`, nhưng cũng có các phần có thể tăng dần như `items` hoặc `events`. Nếu một đơn hàng có hàng chục nghìn events hoặc nội dung mô tả cực dài, kích thước document có thể vượt xa phần dữ liệu mà mỗi API thực sự cần.

### 2.1. String chứa JSON

Với String thường:

```bash
redis-cli SET demo:json:string:order:1001 '{"id":"order-1001","status":"created","total":350000}'
redis-cli GET demo:json:string:order:1001
redis-cli TYPE demo:json:string:order:1001
```

`TYPE` trả `string`. Redis xem JSON trên đây là **một dãy byte**; `GET` không tự hiểu field `status`, còn `SET` ghi một giá trị String mới.

Luồng sửa `status` phổ biến:

```text
GET key
  -> tải chuỗi JSON về Java
  -> parse toàn bộ chuỗi thành object
  -> đổi status
  -> serialize object thành chuỗi JSON
SET key newJson
```

**Chi phí đáng chú ý:** Dù chỉ thay vài byte của `status`, client có thể đọc/ghi **toàn bộ chuỗi**, parse/serialize toàn bộ và tăng nguy cơ ghi đè thay đổi của request khác nếu không dùng cơ chế kiểm soát đồng thời.

### 2.2. Redis JSON lưu dạng tài liệu có thể truy cập theo path

Khi Redis có JSON capability:

```bash
redis-cli JSON.SET demo:json:order:1001 '$' '{"id":"order-1001","userId":"user-42","status":"created","total":350000,"shipping":{"city":"Da Nang","priority":false},"items":[{"sku":"sku-1","qty":2,"price":100000},{"sku":"sku-2","qty":1,"price":150000}],"events":[]}'
redis-cli JSON.GET demo:json:order:1001 '$.status'
redis-cli TYPE demo:json:order:1001
```

Với Redis JSONPath `$.status`, `JSON.GET` thường trả **mảng chứa các kết quả khớp**, ví dụ `["created"]`, ngay cả khi chỉ có một field được chọn. `TYPE` trả loại dữ liệu tương ứng với Redis JSON của bản triển khai, không phải `string` như cách lưu văn bản JSON ở mục trước.

Để thay field nhỏ:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.status' '"packed"'
redis-cli JSON.GET demo:json:order:1001 '$.status'
```

`'"packed"'` là **một giá trị JSON string hợp lệ**. Nếu truyền `packed` không có dấu nháy JSON, Redis có thể báo lỗi parse value vì đó không phải chuỗi JSON hợp lệ.

**Lợi ích chính:** Client gửi path và giá trị mới nhỏ, không phải gửi toàn bộ document qua network. Nhưng Redis vẫn thực hiện công việc trên cấu trúc dữ liệu JSON bên trong; không suy ra rằng chi phí CPU/RAM của thao tác luôn chỉ tỷ lệ đúng số byte của giá trị mới.

## 3. Một lần cập nhật thực tế tốn những gì?

Giả sử:

- `D` là kích thước tài liệu khi serialize thành JSON, tính bằng byte.
- `d` là kích thước nhánh/giá trị cần cập nhật.
- `P` là chi phí tìm và đánh giá đường dẫn JSONPath.
- `M` là số vị trí mà JSONPath khớp.
- `R` là kích thước dữ liệu trả về cho client.

Các tầng chi phí có thể cùng xuất hiện:

| Tầng | String JSON với GET/SET | Redis JSON theo path |
| --- | --- | --- |
| **Client → Redis** | Gửi lại document đầy đủ khi `SET` | Thường chỉ gửi path và giá trị cập nhật |
| **Redis → client** | `GET` trả toàn bộ document | `JSON.GET` có thể chỉ trả nhánh được hỏi |
| **CPU Java** | Parse và serialize document đầy đủ | Có thể chỉ parse giá trị/response nhỏ |
| **CPU Redis** | Ghi String mới; xử lý bộ nhớ giá trị | Đánh giá path, thay đổi cây/nút JSON và quản lý cấu trúc nội bộ |
| **RAM Redis** | Giá trị String và overhead key | Cây JSON/nút con, overhead cấu trúc và phân bổ bộ nhớ |
| **Persistence/replication** | Ghi nhận lệnh/dữ liệu thay thế toàn khối tùy cấu hình | Ghi nhận lệnh thay đổi JSON và ảnh hưởng của dữ liệu/khung giao thức; RDB vẫn cần lưu trạng thái |
| **Đồng thời** | Chuỗi GET–sửa–SET riêng lẻ có thể mất cập nhật | Một lệnh cập nhật path có tính nguyên tử cấp lệnh; quy trình nhiều lệnh vẫn cần kiểm soát |

```mermaid
flowchart LR
    Client["Java API"] --> Choice{"Lưu JSON bằng gì?"}
    Choice -->|"String"| Full["GET toàn bộ<br/>parse + sửa + serialize<br/>SET toàn bộ"]
    Choice -->|"Redis JSON"| Path["JSON.SET key $.status value<br/>gửi path + giá trị mới"]
    Full --> Redis["Redis server"]
    Path --> Redis
    Redis --> Memory["CPU / RAM / allocator"]
    Redis --> Durable["Persistence / replication"]
```

### 3.1. Ước lượng traffic để thấy khác biệt

Giả sử một tài liệu JSON serialize dài **1 MiB**, trong khi cập nhật `status` chỉ cần một payload dưới **100 byte**.

- Với cách `GET + SET` String, nếu không nén và không có tối ưu khác, một lần cập nhật có thể truyền **xấp xỉ 1 MiB từ Redis về Java và 1 MiB từ Java về Redis**. Tổng dữ liệu payload khoảng 2 MiB, chưa tính metadata giao thức.
- Với `JSON.SET key '$.status' ...`, request chứa path và giá trị mới nhỏ, và phản hồi thường nhỏ. **Traffic trên đường cập nhật** có thể giảm rất nhiều.
- Nếu ứng dụng vẫn gọi `JSON.GET key '$'` để tải cả document ngay sau đó, ưu thế tiết kiệm traffic sẽ bị giảm tương ứng.

Ở tải 100 cập nhật/giây, **chỉ phần payload GET + SET** theo giả định String có thể lên tới khoảng **200 MiB/giây** tổng hai chiều, chưa tính truy vấn khác. Đây là phép tính minh họa, không phải benchmark hoặc con số giới hạn của Redis.

### 3.2. Đừng đồng nhất kích thước JSON serialize với RAM nội bộ

Một JSON serialize dài 1 MiB **không có nghĩa** chính xác 1 MiB RAM Redis:

- Redis JSON có thể dùng cấu trúc cây và nhiều đối tượng nội bộ.
- Field name, node, số, array/object và allocator có overhead.
- Giá trị có thể bị phân mảnh bộ nhớ; `used_memory_rss` có thể khác `used_memory`.
- String JSON cũng có overhead, nhưng thường có mô hình lưu khác với cây Redis JSON.
- Bản sao trên replica, buffer, AOF và snapshot RDB còn tăng tổng nhu cầu tài nguyên của hệ thống.

Vì thế, giới hạn thiết kế phải dựa trên **kích thước quan sát thực tế**, không chỉ độ dài file JSON trước khi ghi.

## 4. `JSON.SET` ở root và cập nhật theo path

### 4.1. Thay **toàn bộ document** ở root

```bash
redis-cli JSON.SET demo:json:order:1001 '$' '{"id":"order-1001","status":"shipped","total":350000,"shipping":{"city":"Da Nang","priority":false,"address":"A1"},"items":[],"events":[]}'
```

Đường dẫn `'$'` đại diện cho **root document**. Lệnh này thay giá trị root bằng object mới. Các field không nằm trong document mới **không còn tồn tại** ở root.

**Rủi ro:** Nếu request gửi lại bản object thiếu `shipping` hoặc `userId` vì dùng DTO không đầy đủ, thay root có thể **làm mất field** mà một service khác đang dùng. Đây là lỗi thiết kế dữ liệu, không phải lỗi JSON parser.

### 4.2. Sửa một giá trị nhỏ ở path đã tồn tại

```bash
redis-cli JSON.SET demo:json:order:1001 '$.status' '"delivered"'
redis-cli JSON.GET demo:json:order:1001 '$.status'
```

Ở ví dụ, `status` là field đã tồn tại trong document. Một lệnh `JSON.SET` theo path chỉ nhắm giá trị khớp. Với những document có nhánh rất lớn nhưng chỉ phải đổi trạng thái nhỏ, cách này thường tránh tải toàn bộ document qua network.

Tuy nhiên, Redis vẫn có thể cần:

1. Tìm path trong cây JSON.
2. Xác định node/nhánh được thay.
3. Cấp phát hoặc giải phóng bộ nhớ khi giá trị mới khác kích thước.
4. Cập nhật metadata cần thiết để cây còn hợp lệ.
5. Phục vụ các thao tác persistence/replication liên quan.

**Không khẳng định:** “Thay một field mất O(1) với mọi document và mọi path”. Chi phí thay đổi tùy cấu trúc, số node, path và phiên bản triển khai. Cần đo với kích thước document thực tế.

### 4.3. Cập nhật một nhánh object thay vì một scalar

Ví dụ:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.shipping' '{"city":"Hue","priority":true}'
```

Lệnh thay **toàn bộ nhánh `shipping`**, không chỉ field `city`. Với dữ liệu ở mục 4.1, field `address` trong nhánh này bị loại bỏ vì object mới không có nó; nếu nhánh còn chứa `postalCode`, field đó cũng bị loại bỏ.

Nếu chỉ cần sửa một trường, ưu tiên path sâu hơn khi cấu trúc hiện có cho phép:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.shipping.city' '"Hue"'
```

Mục tiêu là cập nhật **đơn vị dữ liệu nhỏ nhất có ý nghĩa nghiệp vụ**, không vô tình thay cả nhánh hoặc root.

### 4.4. Path không tồn tại và tạo mới field

Các đường dẫn JSONPath có quy tắc match/ghi khác với một số API thao tác object của Java. Khi muốn tạo field mới, **parent phải hợp lệ theo khả năng của Redis JSON**; không giả định `JSON.SET key '$.a.b.c' value` sẽ tự tạo mọi object trung gian nếu `a` hoặc `b` chưa tồn tại.

Sau thao tác có điều kiện, kiểm tra phản hồi `OK`/null hoặc lỗi theo command và phiên bản; không diễn giải một thao tác không match path là đã cập nhật thành công.

## 5. Độ phức tạp: phân biệt thao tác nhỏ và cấu trúc lớn

Các lệnh JSON không có **một mức độ phức tạp duy nhất cho mọi trường hợp**. Mục tiêu học là nhận ra **phần dữ liệu phải duyệt, thay đổi hoặc trả về**.

| Thao tác | Chi phí cần quan tâm | Nguy cơ khi document lớn |
| --- | --- | --- |
| `JSON.SET key '$' bigDoc` | Parse, tạo/cập nhật document lớn, thay root | CPU, RAM, ghi/cấp phát nhiều dữ liệu |
| `JSON.SET key '$.status' '"ok"'` | Tìm path và sửa node khớp | Thường nhỏ hơn thay root, nhưng không bảo đảm O(1) toàn cục |
| `JSON.GET key '$'` | Serialize và trả **toàn bộ document** | Phản hồi lớn, băng thông, Java heap/GC |
| `JSON.GET key '$.status'` | Tìm và trả giá trị khớp | Tốt cho projection nhỏ; path phức tạp vẫn có chi phí |
| `JSON.GET key '$..status'` | Truy vấn đệ quy có thể khớp nhiều vị trí | Có thể phải duyệt nhiều node và tạo response lớn |
| `JSON.ARRAPPEND` | Tìm array và thêm phần tử | Array tăng liên tục, làm tăng RAM và chi phí các lần đọc |
| `JSON.ARRINSERT` | Chèn vào vị trí trong array | Có thể phải dịch/điều chỉnh nhiều phần tử phía sau |
| `JSON.ARRTRIM` / `JSON.ARRPOP` | Xóa hoặc giữ đoạn phần tử | Thao tác trên array lớn có thể tốn đáng kể |
| `JSON.NUMINCRBY` | Tìm số và tăng giá trị | Tránh read–modify–write từ client; vẫn là lệnh JSON |
| `JSON.DEL` | Xóa node/nhánh hoặc toàn bộ key theo path | Xóa nhánh lớn có thể liên quan giải phóng nhiều đối tượng |

**Lưu ý về Big-O:** Độ phức tạp công bố của từng command có thể phụ thuộc việc JSONPath khớp **một giá trị** hay **nhiều giá trị**, cũng như kích thước nhánh gốc/nhánh đích. Không áp dụng một công thức đơn giản như `O(log N)` hay `O(1)` cho mọi command JSON. Đối với truy vấn trả `M` byte, riêng serialize và truyền `M` byte đã tạo phần chi phí tối thiểu tỷ lệ với kích thước phản hồi.

### 5.1. JSONPath trả nhiều match có thể làm chi phí tăng đột biến

Ví dụ:

```bash
redis-cli JSON.GET demo:json:order:1001 '$.items[*].sku'
redis-cli JSON.GET demo:json:order:1001 '$..status'
```

- `'$.items[*].sku'` duyệt các phần tử trong mảng `items` để lấy `sku`.
- `'$..status'` tìm `status` ở nhiều cấp lồng nhau; với document có hàng nghìn node, phạm vi tìm kiếm có thể rộng hơn rất nhiều so với `'$.status'`.
- Nếu một lệnh update sử dụng path khớp **nhiều node**, có thể phải cập nhật nhiều vị trí trong cùng một lệnh.

Đừng coi đường dẫn có wildcard là một “index” giúp Redis bỏ qua các node không liên quan. Redis JSON là mô hình tài liệu; nhu cầu lọc thường xuyên theo thuộc tính trên **nhiều key** có thể cần một chỉ mục riêng/công cụ truy vấn phù hợp thay vì quét document tùy ý.

## 6. Tài liệu lớn: những loại kích thước cần giới hạn

Không nên hỏi duy nhất “JSON của Redis tối đa bao nhiêu MB?” rồi thiết kế đến sát con số đó. Các giới hạn khác nhau có thể trở thành nút thắt sớm hơn nhiều.

| Loại giới hạn | Cách biểu hiện | Điều cần kiểm tra |
| --- | --- | --- |
| **Kích thước payload serialize** | Chuỗi JSON gửi/nhận có nhiều byte | Giới hạn request/response của API, client, gateway |
| **RAM cho một JSON key** | Cây JSON, field name, array, overhead allocator | `MEMORY USAGE key` và phép đo phù hợp với Redis JSON |
| **Tổng RAM instance** | Nhiều document nhân lên, cộng các buffer và dữ liệu khác | `maxmemory`, `INFO memory`, headroom |
| **Giới hạn giao thức/đầu vào** | Một argument JSON quá lớn bị từ chối | Cấu hình và giới hạn bản Redis/capability |
| **Giới hạn số node và độ sâu** | Object/array lồng rất sâu hoặc chứa quá nhiều phần tử | Giới hạn parser, triển khai, stack/CPU, test theo phiên bản |
| **Băng thông mạng** | `JSON.GET '$'` trả hàng MB trên hot path | Network throughput, client timeout, ingress/egress |
| **CPU và event-loop latency** | Command JSON lớn chạy lâu | p95/p99, `SLOWLOG`, `INFO commandstats` |
| **Replication/persistence** | Snapshot, AOF rewrite, replica catch-up tốn tài nguyên | RDB/AOF config, fork/COW, replication backlog |
| **Redis Cluster** | Một document là một key thuộc một hash slot | Hot key/hot slot, giới hạn mở rộng ngang |
| **Client Java** | Parse phản hồi lớn gây cấp phát và GC | Heap, allocation rate, pause time, OOM |

### 6.1. Không dùng nhầm giới hạn của String làm “giới hạn JSON cố định”

Trong nhiều bản Redis, một **String value** có giới hạn kích thước mặc định quen thuộc như **512 MiB**. Nhưng Redis JSON có mô hình dữ liệu, giao thức và các ràng buộc thực thi riêng; **không tự kết luận** mọi tài liệu JSON luôn có thể ghi tới 512 MiB, hoặc mọi document lớn hơn mức đó đều bị từ chối theo cùng cơ chế.

Mức tối đa khả dụng phụ thuộc phiên bản Redis và JSON capability, giới hạn argument giao thức, cấu hình máy chủ, RAM còn lại, client và platform hosting. Bài này **không đưa ra một “hard limit JSON” chung không có căn cứ**. Hãy kiểm tra tài liệu đúng phiên bản và thực hiện phép thử có giới hạn trên môi trường tách biệt.

Trong production, **ngưỡng document được ứng dụng cho phép** thường nên **nhỏ hơn rất nhiều** so với giới hạn kỹ thuật cao nhất có thể ghi. Một document chấp nhận được để lưu chưa chắc an toàn khi đọc/ghi hàng trăm lần mỗi giây.

### 6.2. Số byte của JSON không phản ánh số key

Ví dụ hệ thống có **50.000 document**, mỗi document khoảng **500 KB khi serialize**:

\[
50{,}000 \times 500{,}000
= 25{,}000{,}000{,}000\text{ byte}
\approx 25\text{ GB}
\]

Đây mới là **25 GB payload JSON theo hệ thập phân**, chưa tính cây nội bộ, overhead key, buffer và replication. Việc “mỗi key chỉ 500 KB” không có nghĩa một instance có vài GB RAM có thể giữ số lượng này.

### 6.3. Giới hạn theo số field hoặc phần tử cũng quan trọng

Hai document cùng dung lượng 1 MiB có thể có đặc tính rất khác:

- Document A có một field `description` chứa một chuỗi cực dài.
- Document B có 30.000 object con và 100.000 key name nhỏ.
- Document C có một mảng chứa hàng chục nghìn sự kiện được append liên tục.

CPU parse, overhead cấu trúc, hiệu quả truy vấn và chi phí thao tác array có thể khác nhau đáng kể. Vì thế nên đặt **nhiều ngưỡng**: tổng byte serialize, số phần tử tối đa của array, độ sâu document, số đối tượng con và kích thước tối đa từng field.

## 7. Mảng lớn là nguồn tăng chi phí dễ bị bỏ qua

Giả sử ứng dụng lưu lịch sử trạng thái vào `events` bên trong cùng document đơn hàng. Ban đầu chỉ có vài sự kiện, nhưng sau nhiều tháng mảng tăng lên hàng chục nghìn phần tử.

### 7.1. Append liên tục vào array

```bash
redis-cli JSON.ARRAPPEND demo:json:order:1001 '$.events' '{"type":"packed","at":1730000000000}'
redis-cli JSON.ARRAPPEND demo:json:order:1001 '$.events' '{"type":"shipped","at":1730000010000}'
redis-cli JSON.ARRLEN demo:json:order:1001 '$.events'
```

Mỗi `JSON.ARRAPPEND` thay đổi cấu trúc mảng ở path. Dù API Java gửi chỉ một event nhỏ, **document và RAM tăng dần**; `JSON.GET '$'` sau này phải trả thêm toàn bộ lịch sử.

Với mảng rất lớn, cả việc chèn tại giữa (`JSON.ARRINSERT`), cắt (`JSON.ARRTRIM`) hoặc lấy toàn bộ mảng có thể tạo chi phí đáng kể.

### 7.2. Trimming array không đơn giản là “giữ N sự kiện mới nhất”

Ví dụ:

```bash
redis-cli JSON.ARRTRIM demo:json:order:1001 '$.events' 0 1
```

Lệnh giữ **vị trí 0 đến 1** của array, tức hai phần tử **đầu tiên** nếu chúng tồn tại. Nếu ứng dụng **append phần tử mới vào cuối**, đây là cách giữ **các phần tử cũ nhất**, không phải giữ **hai phần tử mới nhất**.

Muốn giới hạn theo N sự kiện gần nhất, ứng dụng phải xác định vị trí dựa trên độ dài hiện tại hoặc chọn cấu trúc phù hợp hơn. Nếu nhiều writer append đồng thời, chuỗi thao tác `ARRLEN → tính chỉ số → ARRTRIM` riêng rẽ có thể gặp race condition. Cần thiết kế atomic update khi bắt buộc giữ giới hạn cứng.

### 7.3. Khi lịch sử tăng liên tục: nên tách khỏi document

Một thiết kế thường hợp lý hơn:

```text
order:{1001}:doc      -> Redis JSON, thông tin đơn hàng hiện tại
order:{1001}:events   -> Redis Stream (hoặc List giới hạn kích thước)
```

- JSON lưu trạng thái hiện tại và thuộc tính cần đọc cùng nhau.
- Stream giữ sự kiện có ID, có thể `XADD`/`XRANGE`/consumer group theo nhu cầu.
- List phù hợp với **N sự kiện gần nhất**, ví dụ `LPUSH + LTRIM`.
- Sorted Set phù hợp khi cần tra cứu/cắt theo score timestamp.
- Database nguồn phù hợp với lịch sử có yêu cầu lưu giữ lâu dài, truy vết hoặc kiểm toán.

Việc tách cũng cần quy định cách giữ nhất quán giữa document và event stream, nhất là nếu hai thao tác nằm ở các key khác slot trong Cluster.

## 8. Cập nhật số và tranh chấp nhiều writer

Một lỗi phổ biến là dùng nhiều lệnh riêng để tăng số:

```text
Worker A: JSON.GET '$.retryCount' -> [2]
Worker B: JSON.GET '$.retryCount' -> [2]
Worker A: JSON.SET '$.retryCount' 3
Worker B: JSON.SET '$.retryCount' 3
Kết quả cuối = 3 thay vì 4
```

Mỗi lệnh đơn lẻ của Redis được thực thi nguyên tử trên node, nhưng **quy trình đọc–tính–ghi gồm nhiều lệnh không tự nguyên tử**.

Nếu field là số và chỉ cần tăng:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.retryCount' '2'
redis-cli JSON.NUMINCRBY demo:json:order:1001 '$.retryCount' 1
redis-cli JSON.NUMINCRBY demo:json:order:1001 '$.retryCount' 1
redis-cli JSON.GET demo:json:order:1001 '$.retryCount'
```

Trong điều kiện không có cập nhật khác, giá trị cuối là **4**. `JSON.NUMINCRBY` thực hiện phép tăng trong một lệnh Redis, nên tránh được lost update của cặp `JSON.GET` rồi `JSON.SET` cho trường hợp cộng đơn giản.

**Không suy rộng:** Phép tăng nguyên tử một field không thay thế được các quy tắc nghiệp vụ phức tạp như “nếu status đang là created thì chuyển sang packed và đồng thời ghi một event” khi yêu cầu kiểm tra–thay đổi nhiều field. Trường hợp đó có thể cần giao thức version, transaction với `WATCH`, script/Redis Functions nếu các command/capability được hỗ trợ, hoặc xử lý nhất quán ở cơ sở dữ liệu nguồn.

### 8.1. Cập nhật JSONPath có thể match nhiều node

Một path có wildcard hoặc truy vấn đệ quy có thể match nhiều vị trí. Nếu cập nhật nhằm vào đúng **một trạng thái đơn hàng**, đừng dùng các path rộng kiểu `'$..status'` khi trong document có cả `shipping.status` và `payment.status`.

Thao tác rộng có thể ảnh hưởng nhiều node không dự kiến, tiêu tốn nhiều CPU và làm khó khả năng kiểm tra thay đổi. Nên dùng path tường minh, đúng schema và xác minh số match/response của lệnh khi thích hợp.

## 9. Không phải mọi truy vấn đều nên lấy cả document

### 9.1. Projection chỉ lấy field cần dùng

Nếu một màn hình danh sách chỉ cần trạng thái đơn hàng và tổng tiền:

```bash
redis-cli JSON.GET demo:json:order:1001 '$.status' '$.total'
```

Redis JSON có thể trả các giá trị khớp path thay vì toàn bộ trường `items` và `events`. Định dạng phản hồi khi chỉ định **nhiều path** không nhất thiết giống một document JSON gốc, vì RedisJSON phải biểu diễn kết quả theo từng path và số match.

Trong Java, phải parse phản hồi theo đúng định dạng JSONPath/phiên bản client; đừng giả định `JSON.GET '$.status'` luôn trả một scalar string thuần.

### 9.2. Đọc toàn bộ document chỉ khi thật sự cần

```bash
redis-cli JSON.GET demo:json:order:1001 '$'
```

Truy vấn này hợp lý với màn hình chi tiết cần gần như tất cả field trên một document **nhỏ và có kích thước được kiểm soát**. Với document chứa hàng nghìn sự kiện, kết quả có thể làm tăng:

- Latency tại Redis do serialize/đóng gói phản hồi.
- Băng thông và buffer của Redis/client.
- Heap allocation, parse JSON và GC trên Java.
- Độ trễ tổng thể của request.
- Rủi ro timeout khi gọi lặp lại ở nhiều request đồng thời.

Một **path update nhẹ** không cứu được hệ thống nếu **mọi request đọc vẫn tải toàn bộ document khổng lồ**.

### 9.3. JSON không tự tạo chỉ mục theo mọi field trên mọi key

`JSON.GET key path` tìm dữ liệu trong **một key đã biết**. Nếu nghiệp vụ hỏi “tìm tất cả đơn có status=packed”, RedisJSON cơ bản không tự cung cấp một truy vấn quét/chỉ mục toàn hệ thống tương đương SQL.

Có thể duy trì Set/ZSET index riêng hoặc dùng tính năng tìm kiếm/chỉ mục tương thích nếu platform hỗ trợ. Nhưng chỉ mục phát sinh chi phí cập nhật và cần chính sách đồng bộ; **đừng trộn chi phí index với chi phí JSON document mà không đo cả hai**.

## 10. TTL, retention và xóa nhánh lớn

Redis quản lý TTL thường ở **cấp key**, không phải tự đặt TTL cho từng field JSON trong document.

```bash
redis-cli EXPIRE demo:json:order:1001 3600
redis-cli TTL demo:json:order:1001
redis-cli JSON.SET demo:json:order:1001 '$.status' '"ready"'
redis-cli TTL demo:json:order:1001
```

Sau khi sửa document, hãy **kiểm tra TTL thực tế** theo phiên bản và các đường ghi được ứng dụng sử dụng; không giả định cách hoạt động của `SET` cho String tự động áp dụng y hệt cho mọi lệnh RedisJSON. Nếu nghiệp vụ muốn làm mới thời hạn, cần đặt chính sách `EXPIRE` rõ ràng.

### 10.1. Xóa một nhánh khác với xóa key

```bash
redis-cli JSON.DEL demo:json:order:1001 '$.shipping'
redis-cli JSON.GET demo:json:order:1001 '$'
```

`JSON.DEL` theo path xóa node tương ứng trong document nếu tồn tại. Nếu xóa ở root, kết quả có thể là **xóa toàn bộ JSON key**; phải xem path một cách cẩn thận.

Khi xóa một nhánh rất lớn:

- Redis phải xử lý các node liên quan và giải phóng/quản lý bộ nhớ.
- Mức giảm `MEMORY USAGE` có thể không tương ứng tức thì với việc hệ điều hành thu hồi RSS.
- Persistence, replication và những client khác có thể chịu tác động.
- Nếu nhiều API đọc path đã xóa, ứng dụng phải xử lý trường hợp path thiếu một cách rõ ràng.

Với dữ liệu có yêu cầu xóa chính xác theo thời gian hoặc quy định bảo mật, TTL/key deletion không tự thay thế kiểm soát backup, replica, retention hoặc quy trình kiểm chứng xóa.

## 11. Redis Cluster: tài liệu lớn không tự chia qua nhiều shard

Trong Redis Cluster, một **key thuộc một hash slot**. Một tài liệu JSON, dù có hàng triệu node, vẫn nằm dưới **một key** và được lưu tại node sở hữu slot đó.

```mermaid
flowchart TB
    App["Ứng dụng Java"] --> Cluster["Redis Cluster"]
    Cluster --> A["Primary A"]
    Cluster --> B["Primary B"]
    Cluster --> C["Primary C"]
    A --> Hot["order:{tenant42}:big-document<br/>toàn bộ cây JSON trong một key"]
    B --> Other["order:{tenant99}:doc:*"]
    C --> More["order:{tenant10}:doc:*"]
```

Hệ quả:

1. Thêm nhiều primary **không chia nhỏ một JSON key** trên các shard.
2. Một document lớn bị đọc/ghi rất nhiều có thể thành **hot key**, làm primary sở hữu slot bị nghẽn.
3. Phân chia dữ liệu thành nhiều key theo đối tượng, tenant, module hoặc phạm vi thay đổi có thể giúp giảm kích thước mỗi document và phân tán tải.
4. Nếu một transaction/script phải thao tác **nhiều key** trong Cluster, các key đó phải đáp ứng ràng buộc **cùng hash slot** với các lệnh được dùng.
5. Hash tag như `{order1001}` giúp đặt nhiều key liên quan vào cùng slot, nhưng lạm dụng cùng tag `{global}` ép toàn hệ thống vào một slot gây mất lợi ích phân tán.

Ví dụ mô hình tách theo vòng đời:

```text
order:{1001}:summary
order:{1001}:shipping
order:{1001}:events
```

Ở đây cùng hash tag giúp dễ phối hợp **những thao tác cần cùng-slot**, nhưng nếu yêu cầu scale cả một order rất nóng vượt một primary, phải cân nhắc không gom mọi phần vào cùng slot. Đó là một **trade-off giữa atomicity đơn giản và khả năng phân tán**.

### 11.1. Tránh tách tài liệu một cách máy móc

Không phải cứ tài liệu vượt vài KB là phải tách thành mười key. Việc tách quá nhỏ có thể khiến một request phải đọc nhiều key, tăng round-trip, quản lý TTL khó hơn và làm ứng dụng phải tự ghép dữ liệu.

Chọn ranh giới theo **cùng tần suất đọc/ghi**, **cùng vòng đời**, **cùng tính nhất quán** và **khả năng mở rộng**. Một object nhỏ được đọc trọn thường xuyên có thể vẫn phù hợp làm một JSON key.

## 12. So sánh Redis JSON, Hash và các cấu trúc khác

| Yêu cầu | Redis JSON | Redis Hash | Cấu trúc/nguồn dữ liệu khác |
| --- | --- | --- | --- |
| Object lồng nhau, array, schema JSON quen thuộc | **Phù hợp** | Phải tự biểu diễn cấu trúc lồng nhau | Document DB nếu cần truy vấn/durability sâu |
| Cập nhật một scalar field | `JSON.SET` theo path | `HSET` theo field | String JSON thường phải thay toàn chuỗi |
| Đọc vài field đã biết | `JSON.GET` theo path | `HMGET` | Tùy nhu cầu |
| Bộ đếm thường xuyên cập nhật | `JSON.NUMINCRBY` | `HINCRBY` | String integer và `INCR` |
| Lịch sử sự kiện tăng không giới hạn | **Không nên nhồi mãi vào array** | Không phù hợp để thay hàng đợi | **Stream**, kho sự kiện hoặc DB |
| Danh sách N bản ghi mới nhất | Có thể làm nhưng dễ phức tạp với array | Không phù hợp | List + `LPUSH/LTRIM` |
| Bảng xếp hạng theo điểm | Không tự có truy vấn rank | Không tự có rank | **Sorted Set** |
| Tìm theo thuộc tính trên nhiều object | Cần chỉ mục/truy vấn bổ sung | Cần chỉ mục bổ sung | Search engine/DB hoặc index phù hợp |
| Một object chứa rất nhiều blob nhị phân | Không lý tưởng | Không lý tưởng | Object storage + ID/link trong Redis |
| TTL riêng cho từng phần | Không tự có theo JSON field | TTL cấp key, khả năng field expiry phụ thuộc phiên bản | Tách key theo vòng đời hoặc mô hình khác |

### 12.1. Đừng chọn JSON chỉ vì payload HTTP là JSON

HTTP API có thể trả JSON nhưng Redis không bắt buộc phải lưu nguyên document ấy. Ví dụ endpoint chỉ cần `order.status` và `order.total`, cập nhật trạng thái hàng trăm lần mỗi giây, trong khi phần `auditEvents` rất lớn.

Một kiến trúc dễ tối ưu là:

```text
order:{1001}:summary      -> Hash hoặc Redis JSON nhỏ
order:{1001}:items        -> Redis JSON/Hash riêng, cập nhật ít
order:{1001}:events       -> Stream hoặc nguồn lịch sử chính
order:{1001}:attachments  -> ID/URL tham chiếu tới object storage
```

API vẫn có thể tổng hợp dữ liệu từ nhiều nguồn thành JSON trong response, **không cần giữ mọi thứ trong một JSON key khổng lồ**.

## 13. Java client: tránh đọc–sửa–ghi toàn document

Trong Java, nhiều thư viện có API Redis JSON hoặc hỗ trợ gửi command trực tiếp khi server có JSON capability. Tên class, cú pháp path và kiểu response khác nhau theo bản **Jedis/Lettuce/Redis Stack client**, nên phải kiểm tra dependency thực tế.

### 13.1. Mẫu dễ gặp vấn đề: String JSON với GET/SET

Pseudocode Java:

```java
// Redis lưu String chứa JSON:
String raw = redis.get("order:1001");
Order order = objectMapper.readValue(raw, Order.class);
order.setStatus("packed");
redis.set("order:1001", objectMapper.writeValueAsString(order));
```

Đoạn này minh họa đường đi dữ liệu, **không phải chương trình hoàn chỉnh**. Các vấn đề:

- `GET` và `SET` truyền toàn bộ document.
- `ObjectMapper` phải parse/serialize document đầy đủ.
- Nếu một client khác cập nhật `total` giữa `GET` và `SET`, giá trị `total` mới có thể bị ghi đè bằng giá trị cũ.
- `SET` String không kèm TTL phù hợp có thể ảnh hưởng TTL đang có; phải quy định đường ghi rõ ràng.

### 13.2. Mẫu sử dụng Redis JSON path

Pseudocode client-agnostic:

```java
String key = "order:1001";

// Ý tưởng: client gửi đúng command Redis JSON sau.
// JSON.SET order:1001 $.status "\"packed\""
redisJson.set(key, "$.status", "\"packed\"");

// Chỉ lấy trường cần dùng, không tải toàn bộ document.
// JSON.GET order:1001 $.status
String statusJson = redisJson.get(key, "$.status");
```

Trong đó `redisJson` là **adapter giả định ở tầng ứng dụng**, không phải tên API mặc định của Lettuce/Jedis. Mẫu nhằm làm rõ sự khác biệt về kích thước request. Khi hiện thực, chọn thư viện hỗ trợ RedisJSON theo phiên bản, kiểm tra API trả array JSONPath và xử lý null/exception/timeout.

### 13.3. Quy ước về kích thước và đồng thời ở Java

Một service production nên có các guardrail:

```java
// Pseudocode - cơ chế giới hạn trước khi ghi JSON document.
void validateDocument(JsonNode document) {
    if (estimateSerializedBytes(document) > MAX_DOC_BYTES) {
        throw new IllegalArgumentException("Document too large");
    }
    if (document.path("events").size() > MAX_EVENTS) {
        throw new IllegalArgumentException("Too many embedded events");
    }
    if (depth(document) > MAX_JSON_DEPTH) {
        throw new IllegalArgumentException("JSON nesting too deep");
    }
}
```

`estimateSerializedBytes`, `depth` và các hằng số là **hàm/chính sách ứng dụng cần tự triển khai**, không phải API có sẵn của Redis. Nếu cần giới hạn chính xác, kiểm tra byte sau serialize bằng UTF-8 và xử lý trường hợp dữ liệu đã đổi kể từ lúc kiểm tra.

Với nhiều writer, quan tâm:

- Dùng lệnh tăng nguyên tử hoặc path mutation khi chỉ cần thay một field.
- Sử dụng **version/optimistic locking** cho quy trình đọc–tính–ghi phức tạp.
- Đặt timeout, retry có kiểm soát và tránh retry mù những thao tác không idempotent.
- Giới hạn kích thước response mà client nhận và tránh log toàn bộ document nhạy cảm.
- Theo dõi Java heap, allocation rate và thời gian GC khi serialize JSON.

## 14. Lab: so sánh root update với path update

**Mục tiêu:** thấy sự khác nhau về dữ liệu gửi và phạm vi sửa, không cố đo benchmark chính xác từ vài lệnh CLI.

Chạy trong Redis **có JSON capability**, trên instance lab; các ví dụ dưới đây dùng shell theo kiểu Bash (dấu nháy đơn bảo vệ JSON). Với PowerShell hoặc shell khác, cần điều chỉnh quoting.

### Bước 1. Tạo document mẫu

```bash
redis-cli JSON.SET demo:json:lab:doc '$' '{"id":"doc-1","status":"new","price":100,"metadata":{"source":"demo","region":"north"},"items":[{"sku":"a","qty":2},{"sku":"b","qty":1}],"events":[]}'
redis-cli JSON.GET demo:json:lab:doc '$'
redis-cli JSON.TYPE demo:json:lab:doc '$'
```

`JSON.TYPE` trả loại JSON ở path; root của document này là object. `JSON.GET '$'` trả array chứa root object theo ngữ nghĩa JSONPath.

### Bước 2. Sửa field nhỏ

```bash
redis-cli JSON.SET demo:json:lab:doc '$.status' '"packed"'
redis-cli JSON.GET demo:json:lab:doc '$.status'
redis-cli JSON.GET demo:json:lab:doc '$.metadata'
```

`status` chuyển thành `packed`, nhánh `metadata` không bị thay khi cập nhật đúng path.

### Bước 3. Thay cả root với một document khác

```bash
redis-cli JSON.SET demo:json:lab:doc '$' '{"id":"doc-1","status":"shipped","events":[]}'
redis-cli JSON.GET demo:json:lab:doc '$'
redis-cli JSON.GET demo:json:lab:doc '$.metadata'
```

`metadata`, `items` và `price` **không còn** vì root đã bị thay bằng object mới chỉ chứa ba field. Đó là nguy cơ của root update khi service gửi DTO không đầy đủ.

### Bước 4. Đo bộ nhớ một cách có kiểm soát

```bash
redis-cli MEMORY USAGE demo:json:lab:doc
redis-cli JSON.DEBUG MEMORY demo:json:lab:doc
redis-cli INFO memory
redis-cli INFO commandstats
```

`MEMORY USAGE` ước lượng bộ nhớ Redis đang gán cho key. `JSON.DEBUG MEMORY` là lệnh chuyên biệt trong các triển khai RedisJSON hỗ trợ, giúp quan sát bộ nhớ JSON; cú pháp/kiểu output cần kiểm tra theo phiên bản. Không mặc định con số phải bằng kích thước chuỗi `JSON.GET`.

Để kiểm thử tác động của tài liệu lớn, hãy dùng **dữ liệu sinh có kiểm soát ở môi trường thử nghiệm**, không tạo một document hàng trăm MB trên production chỉ để “xem Redis chịu được bao nhiêu”.

### Bước 5. Kiểm tra kết quả và dọn key lab

```bash
redis-cli JSON.GET demo:json:lab:doc '$.status'
redis-cli DEL demo:json:lab:doc
```

Chỉ xóa đúng key lab. Không dùng `FLUSHDB`/`FLUSHALL` trên instance đang chia sẻ.

## 15. Thiết kế benchmark và quy tắc xác định ngưỡng

Đánh giá chi phí JSON nên so sánh **ít nhất ba workload** trên dữ liệu cùng phân phối thực tế:

1. **String GET–parse–SET nguyên khối**.
2. **Redis JSON SET path nhỏ**, không đọc toàn bộ document.
3. **Redis JSON GET root / cập nhật root** khi API thực sự phải sử dụng document đầy đủ.

### 15.1. Ma trận kiểm thử

| Biến số | Những mức nên thử | Điều cần quan sát |
| --- | --- | --- |
| Kích thước document | Nhỏ, trung bình, lớn theo dữ liệu thật | p50/p95/p99, memory, timeout |
| Kiểu document | Chuỗi lớn, nhiều field, nhiều mảng/lồng sâu | CPU và overhead khác nhau |
| Phạm vi update | Scalar, nhánh object, array, root | Chi phí phụ thuộc phần bị tác động |
| Tần suất | Ít, vừa và tải cao điểm | Hot key, queueing, saturating CPU |
| Concurrent writers | 1, 10, 100 client tùy môi trường | Lost update, response time, retry |
| Read pattern | Projection nhỏ vs root lớn | Network, Java heap và GC |
| Retention | Tài liệu ổn định vs array tăng liên tục | RAM growth, fragmentation |
| Redis mode | Standalone, primary/replica, Cluster | Tải node, replication, failover |
| Persistence | RDB, AOF theo cấu hình vận hành | Latency, disk, fork/COW, khôi phục |

Các con số client chỉ là ví dụ cấp độ tải; chọn workload không vượt khả năng môi trường lab. Đo bằng công cụ load test phù hợp với hệ thống đang chạy, không suy kết luận từ một request `redis-cli` đơn lẻ.

### 15.2. Chỉ số quan trọng

```bash
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli MEMORY USAGE demo:json:lab:doc
```

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **p95/p99 latency client** | Trải nghiệm request thực tế | Tăng mạnh khi root GET hoặc root SET lớn |
| **Command time/`SLOWLOG`** | Thời gian chạy lệnh ở Redis | Lệnh JSON nặng có thể trì hoãn các lệnh khác |
| **`used_memory` / `used_memory_rss`** | Bộ nhớ Redis và RSS process | Phân mảnh hoặc tăng document |
| **`maxmemory` / eviction** | Áp lực giới hạn RAM | Key có thể bị loại theo policy nếu áp lực bộ nhớ |
| **Network in/out** | Payload JSON đọc/ghi | Root fetch lớn có thể bão hòa network |
| **AOF/RDB activity** | Chi phí lưu bền, fork/IO | Việc ghi JSON lớn làm tăng tải nền |
| **Replica lag** | Replica theo kịp primary hay không | Đọc replica có thể stale |
| **Java GC / heap** | Chuyển đổi JSON phía client | Parse toàn bộ document nhiều lần |
| **Document-size distribution** | Percentile byte/field/array trong keyspace | Một số outlier document cực lớn gây p99 xấu |

`SLOWLOG` ghi thời gian thực thi lệnh ở server, **không** bao gồm toàn bộ network hoặc thời gian xử lý tại Java. `LATENCY LATEST` chỉ có dữ liệu hữu ích cho loại sự kiện đã được cấu hình theo dõi; không dùng một lệnh quan sát để kết luận toàn bộ latency end-to-end.

### 15.3. Đặt guardrail dựa trên kết quả đo

Các quy tắc vận hành nên được định nghĩa rõ bằng cấu hình ứng dụng:

- Ngưỡng **maxSerializedBytes** mỗi JSON document.
- Ngưỡng **maxArrayElements**, **maxDepth** và số field/node.
- Ngưỡng **maxResponseBytes** cho API đọc.
- Tốc độ cập nhật tối đa cho một **hot key** hoặc nhóm document.
- Cảnh báo khi document ở p95/p99 lớn dần theo thời gian.
- Backpressure/timeout cho request đọc root lớn.
- Ngân sách RAM, disk, replication lag và khoảng dự trữ cho RDB/AOF.

**Không có một giá trị giới hạn MB “chuẩn chung” cho mọi ứng dụng.** Ngưỡng cần được xác định từ SLA, hardware, topology và cách truy cập thật. Một document 2 MiB được đọc mỗi ngày có thể chấp nhận được trong môi trường nhất định; cùng document đó bị tải hàng nghìn lần mỗi giây lại là vấn đề khác.

## 16. Case study: đơn hàng có lịch sử lớn và nhiều lần cập nhật

**Bối cảnh:** ứng dụng thương mại có document đơn hàng ban đầu 20 KB, gồm trạng thái, tổng tiền, metadata giao hàng và các dòng sản phẩm. Mỗi lần workflow chuyển trạng thái, service append một event vào `events` nằm trong cùng JSON. Sau vài tháng, một số document tăng lên 3 MB; API chỉ muốn đổi `status` nhưng có nơi vẫn đọc/trả cả document.

### 16.1. Triệu chứng

- Request cập nhật trạng thái có p99 latency tăng khi gặp order lâu năm.
- Java heap/GC tăng vì deserialize JSON 3 MB nhiều lần.
- Redis network out tăng vì nhiều endpoint dùng `JSON.GET '$'`.
- `MEMORY USAGE` của một số key cao hơn đáng kể payload serialize.
- Khi hai worker cùng lưu root document từ những bản đọc khác nhau, cập nhật của worker này có thể ghi đè dữ liệu mới của worker kia.

### 16.2. Giải pháp theo từng lớp

**Lớp 1 — Sửa đường đọc/ghi:** Dùng `JSON.SET '$.status'` hoặc lệnh nguyên tử phù hợp, `JSON.GET` projection nhỏ; không tải root chỉ để đổi một field.

**Lớp 2 — Giới hạn tăng trưởng:** Dừng append lịch sử mãi vào `events` của JSON chính. Chuyển lịch sử sang **Redis Stream** hoặc kho sự kiện bền vững, giữ summary trong JSON nhỏ.

**Lớp 3 — Chia key theo vòng đời:** Thông tin shipping cập nhật với tần suất khác order summary có thể tách thành key riêng nếu số lần truy cập và ngữ nghĩa nhất quán cho phép.

**Lớp 4 — Quản lý đồng thời:** Dùng event ID/version, tránh root overwrite từ DTO cũ; với thay đổi có nhiều field liên quan, thiết kế transaction/update có điều kiện.

**Lớp 5 — Quan sát và bảo vệ:** Đo p99, network, memory và số document vượt ngưỡng; thiết lập alert và quy trình migration/rebuild an toàn.

### 16.3. Điều không nên làm

- Chỉ tăng `maxmemory` mà không giới hạn document có thể phình lên vô hạn.
- Chỉ dùng `JSON.SET path` nhưng vẫn trả cả document ở mỗi request.
- Dùng `JSON.ARRTRIM` với index không kiểm tra, làm mất lịch sử cần kiểm toán.
- Tự chia document thành nhiều key mà không xác định quy tắc nhất quán và Cluster.
- Xóa document có dữ liệu nghiệp vụ để “giải phóng RAM” khi chưa có bản nguồn/backup thích hợp.

## 17. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `ERR unknown command JSON.SET` | Redis thiếu JSON capability hoặc lệnh không được bật | Kiểm tra loại triển khai, phiên bản, module/tính năng và quyền |
| `WRONGTYPE` khi gọi JSON command | Key là String/Hash/kiểu khác | Kiểm tra `TYPE` và sửa xung đột mô hình dữ liệu |
| `JSON.SET ... status packed` báo parse lỗi | `packed` không phải JSON string literal | Gửi giá trị JSON là `'"packed"'` |
| Cập nhật root làm mất field | Document mới không chứa các field cũ | Dùng path update hoặc hợp đồng thay root đầy đủ |
| `JSON.GET '$.field'` trả array chứ không phải scalar | JSONPath trả danh sách match | Parse theo JSONPath và version client |
| Sửa `$.shipping` làm mất `shipping.address` | Đã thay toàn nhánh bằng object thiếu field | Cập nhật path sâu cần thiết |
| Path không tồn tại mà không có thay đổi | Parent/path không hợp lệ hoặc không match | Kiểm tra schema/path và phản hồi lệnh |
| `JSON.ARRAPPEND` làm RAM tăng đều | Array sự kiện không có giới hạn | Đặt chính sách retention hoặc chuyển sang Stream/List |
| `JSON.ARRTRIM 0 N-1` làm mất sự kiện mới | Với append vào cuối, giữ phần tử **đầu tiên** | Xác định đúng chiều dữ liệu, dùng cấu trúc phù hợp |
| Đổi một field vẫn chậm | Path phức tạp, document rất sâu, áp lực CPU/RAM hoặc hot key | Đo command time/path và phân phối kích thước |
| Redis dùng RAM cao hơn kích thước JSON | Overhead cây, allocator, key metadata | Đo `MEMORY USAGE`, fragmentation và total memory |
| Java OOM khi đọc document lớn | `JSON.GET '$'` truyền quá nhiều dữ liệu | Dùng projection, size cap và phân tách |
| Hai worker cùng cập nhật bị mất một lần thay đổi | Read–modify–write từ bản document cũ | Dùng mutation nguyên tử hoặc version/transaction |
| JSON key không chia được trên Cluster | Một key thuộc một hash slot | Chia theo object/vòng đời/truy cập nếu cần |
| Đặt TTL và field vẫn tồn tại quá lâu | TTL là cấp key; đường ghi/gia hạn không thống nhất | Kiểm tra `TTL` và chính sách expire/invalidation |
| Truy vấn theo field trên mọi document quá chậm | Không có chỉ mục đa key phù hợp | Thiết kế index/truy vấn theo workload |
| Key cũ rất lớn làm rewrite/snapshot tốn tài nguyên | Persistence phải xử lý trạng thái dữ liệu | Đánh giá AOF/RDB, headroom, migration và tải nền |
| Update hợp lệ nhưng dữ liệu sai schema | RedisJSON không tự áp mọi quy tắc nghiệp vụ | Validate schema/field và version ở ứng dụng |

## 18. Bài tập vận dụng có đáp án

**Câu 1.** Một document 2 MiB chỉ cần đổi `status` từ `new` thành `paid`. Vì sao `JSON.SET key '$.status' '"paid"'` thường tốt hơn `GET + SET` String?

**Đáp án:** Nó tránh truyền/parse/serialize toàn bộ 2 MiB ở phía Java cho mục tiêu cập nhật một field. Redis vẫn có chi phí đánh giá path và quản lý cây, nên không kết luận độ phức tạp luôn O(1).

**Câu 2.** `JSON.SET key '$' '{"status":"paid"}'` có giống `JSON.SET key '$.status' '"paid"'` không?

**Đáp án:** Không. Lệnh đầu thay cả root bằng object chỉ có field `status`, có thể làm mất các field khác. Lệnh sau nhắm vào field `status` của document hiện có.

**Câu 3.** Vì sao `JSON.GET key '$'` có thể chậm dù các lần cập nhật path nhỏ rất nhanh?

**Đáp án:** `JSON.GET '$'` vẫn phải serialize và trả cả document. Khi document lớn, network, buffer và Java parse/GC có thể chiếm chi phí lớn.

**Câu 4.** Một array `events` được append ở cuối. `JSON.ARRTRIM key '$.events' 0 49` giữ 50 event mới nhất hay cũ nhất?

**Đáp án:** Nó giữ tối đa 50 phần tử **đầu tiên** (thường là cũ nhất nếu append ở cuối). Muốn giữ event mới nhất phải tính lại đoạn cần giữ hoặc dùng cấu trúc phù hợp hơn.

**Câu 5.** Một tài liệu JSON dài 200 KB khi serialize có chắc chiếm đúng 200 KB RAM Redis không?

**Đáp án:** Không. Overhead cấu trúc JSON, key và allocator khiến RAM thực tế khác kích thước chuỗi. Dùng `MEMORY USAGE`/metric phù hợp để đo.

**Câu 6.** Đặt 50.000 document × 500 KB vào một instance có 8 GB RAM có an toàn không?

**Đáp án:** Không. Payload đã khoảng **25 GB** trước overhead; vượt xa 8 GB. Cần tính ngân sách keyspace, memory, replica/persistence và phân vùng tài nguyên phù hợp.

**Câu 7.** Redis Cluster có 10 primary. Một JSON document 50 MB có được tự chia 5 MB trên mỗi primary không?

**Đáp án:** Không. Một key thuộc một hash slot, nằm trên một node sở hữu slot. Phải thiết kế chia thành nhiều key nếu muốn phân tán document logic.

**Câu 8.** Hai worker cùng đọc JSON rồi cùng ghi lại root, điều gì có thể xảy ra?

**Đáp án:** **Lost update**: worker thứ hai ghi đè trường mới của worker thứ nhất vì giữ document cũ. Dùng path mutation nguyên tử cho thay đổi độc lập hoặc optimistic locking/transaction phù hợp cho thay đổi phụ thuộc trạng thái.

**Câu 9.** Có thể khẳng định tài liệu Redis JSON luôn có hard limit đúng bằng String value 512 MiB?

**Đáp án:** Không. Giới hạn khả dụng phụ thuộc JSON capability, phiên bản, cấu hình, giao thức và tài nguyên. Không lấy một giới hạn của String làm giới hạn duy nhất của JSON; áp dụng mức trần nghiệp vụ đã đo và kiểm chứng.

**Câu 10.** Sản phẩm cần lưu 10 triệu event lịch sử cho một order. Có nên đưa tất cả vào `events` của một JSON document để thuận tiện `JSON.GET '$'`?

**Đáp án:** Không phù hợp. Document sẽ phình lớn, đọc/ghi tốn kém và khó giữ retention. Nên tách lịch sử sang Stream/kho sự kiện hay hệ thống lưu dữ liệu bền vững theo yêu cầu, chỉ giữ summary trong document chính.

## 19. Checklist triển khai và ghi nhớ

Trước khi đưa Redis JSON vào production, hãy trả lời:

1. **Có JSON capability đúng phiên bản** trên server và thư viện Java chưa? Các lệnh `JSON.` có sẵn và ACL cho phép không?
2. **Tài liệu tăng trưởng đến đâu?** Có ngưỡng byte, depth, array count và số node hay không?
3. **Đường request thực sự cần field nào?** Có thể dùng `JSON.GET` projection thay vì root không?
4. **Đường ghi nào đang thay root?** Có nguy cơ xóa field hoặc ghi đè dữ liệu mới không?
5. **Nhánh nào thay đổi thường xuyên?** Có nên tách khỏi document ít thay đổi không?
6. **Lịch sử có tăng không giới hạn?** Nếu có, dùng Stream/List/kho dữ liệu khác.
7. **Phép cập nhật nào cần nguyên tử?** Dùng lệnh trực tiếp, tăng số nguyên tử, version hoặc transaction phù hợp.
8. **TTL và retention đã rõ chưa?** TTL của key khác hạn riêng theo node/field.
9. **Có một hot key hoặc hot slot không?** Một JSON key không tự chia qua nhiều primary.
10. **Đã đo p95/p99, RAM, network, persistence và Java GC chưa?** Chỉ số này quan trọng hơn một “giới hạn MB” lý thuyết.

### Tóm tắt cuối bài

- **Redis String chứa JSON:** cập nhật một field thường cần **GET–parse–serialize–SET toàn bộ**, tốn network/CPU và dễ lost update.
- **Redis JSON theo path:** giảm payload của thao tác cập nhật/đọc chọn lọc, nhưng **không bảo đảm mọi path mutation có chi phí hằng số** và không tự giải quyết mọi vấn đề đồng thời.
- **Root update, path match rộng và array lớn** có thể làm chi phí tăng mạnh; phải hiểu rõ phần dữ liệu bị thay đổi/serialize.
- **Kích thước serialize không bằng RAM thực tế**. Giới hạn an toàn dựa trên workload, cấu trúc JSON, RAM, network, persistence, Java heap và SLA.
- **Không lấy giới hạn mặc định của Redis String làm hard limit phổ quát của Redis JSON**; kiểm tra đúng phiên bản và tự đặt guardrail nhỏ hơn ngưỡng tối đa kỹ thuật.
- **Một JSON document vẫn là một Redis key trên một hash slot**, nên hot key và document lớn cần được giải quyết bằng thiết kế dữ liệu, không chỉ thêm shard.
- **Tối ưu bền vững:** đọc đúng path, cập nhật đúng nhánh, tách lịch sử tăng trưởng, đo hiệu năng và chọn cấu trúc Redis khác khi mô hình truy vấn phù hợp hơn.

Redis JSON hữu ích khi dữ liệu có cấu trúc lồng nhau và cần cập nhật từng phần. Nhưng để giữ được lợi thế của Redis như một kho dữ liệu truy cập nhanh, cần giới hạn kích thước tài liệu, tránh đưa lịch sử không giới hạn vào một key, kiểm soát concurrent writes và đo chi phí của cả đường đọc lẫn đường ghi.

