# Chiến lược write-around cho dữ liệu ít được đọc lại

Không phải dữ liệu nào vừa được ghi cũng sẽ được đọc lại sớm. Trong một hệ thống tiếp nhận sự kiện, ghi lịch sử giao dịch hoặc lưu các bản ghi phân tích, ứng dụng có thể tạo hàng trăm nghìn bản ghi mỗi ngày nhưng phần lớn chỉ được tra cứu khi người dùng tìm kiếm hoặc khi có sự cố. Nếu **mỗi lần ghi đều đưa dữ liệu vào cache**, dung lượng cache sẽ bị chiếm bởi nhiều mục không đem lại lượt đọc trúng (*cache hit*), thậm chí đẩy những mục đang được truy cập thường xuyên ra khỏi bộ nhớ.

**Write-around** là chiến lược xử lý tình huống đó: **ghi dữ liệu có thẩm quyền vào kho chính và bỏ qua bước nạp/cập nhật cache khi ghi**. Sau khi ghi thành công, ứng dụng cần **làm mất hiệu lực những giá trị cache cũ có liên quan**. Khi có yêu cầu đọc sau này, đường đọc mới quyết định có nạp dữ liệu vào cache hay không, thường theo mẫu *cache-aside*. Việc bỏ qua cache trong đường ghi giúp giảm các thao tác cache không đem lại lợi ích, nhưng có thể làm lượt đọc đầu tiên sau ghi chậm hơn.

Bài thuộc chương **Chiến lược ghi** của module **DATA_CACHING**. Nội dung tập trung vào cách chọn write-around khi dữ liệu ít được đọc lại, các giới hạn nhất quán, invalidation, cache key, TTL, eviction, chống cache stampede và cách triển khai với Caffeine, Redis, Spring Cache. Mục tiêu là **giảm độ trễ và tải nguồn dữ liệu** trong khi vẫn kiểm soát được tính đúng đắn, độ mới và dung lượng.

## 1. Write-around giải quyết vấn đề nào?

Giả sử một ứng dụng ghi nhật ký nghiệp vụ với các đặc điểm:

- Mỗi ngày tạo **100.000 bản ghi** có ID mới.
- Chỉ khoảng **5% bản ghi** được đọc lại trong thời gian cache còn hiệu lực.
- Các lượt tra cứu phần lớn theo ID; bản ghi sau khi tạo hầu như không thay đổi.
- Cache có dung lượng giới hạn và còn phục vụ các dữ liệu quan trọng như cấu hình, sản phẩm phổ biến.

Nếu chiến lược ghi luôn **đẩy bản ghi mới vào cache**, khoảng 95.000 bản ghi trong mỗi 100.000 bản ghi được tạo có thể không có lượt đọc nào đem lại cache hit trong cửa sổ xét. Số liệu này chỉ là **giả định minh họa**; tỷ lệ thực phải đo theo tập khóa và khoảng TTL.

Với write-around, những bản ghi này được ghi vào kho chính, nhưng **không chiếm một chỗ trong cache chỉ vì vừa được tạo**. Những bản ghi thực sự được tra cứu sẽ được cân nhắc nạp vào cache tại lần đọc đầu.

| Tình huống | Nạp cache ngay khi ghi | Write-around |
| --- | --- | --- |
| Bản ghi mới được ghi nhưng không ai đọc | Tốn một lần ghi cache và dung lượng cho một mục không có hit | Không tạo mục cache mới |
| Bản ghi mới được đọc ngay sau khi ghi | Có thể cache hit nếu đã cập nhật đúng | Thường cache miss, phải đọc nguồn |
| Bản ghi được đọc lặp lại nhiều lần | Có thể hữu ích nhờ cache được làm nóng trước | Sau lần đọc đầu, các lần đọc kế tiếp vẫn có thể hit |
| Ghi liên tục cho nhiều khóa ít được đọc | Có thể gây eviction dữ liệu đang nóng | Hạn chế ô nhiễm cache bởi các khóa mới |
| Đã có giá trị cũ trong cache khi ghi cập nhật | Phải làm mới giá trị đúng và đúng thứ tự | Phải **invalidate** giá trị cũ; chỉ bỏ qua cache mà không invalidate là sai |

**Phân biệt quan trọng:** *không nạp cache trên đường ghi* không có nghĩa *không làm gì với cache*. Với một key đã từng được cache, nếu không xóa/cập nhật dấu hiệu hiệu lực sau thay đổi nguồn, ứng dụng có thể tiếp tục đọc bản cũ đến khi TTL hết.

## 2. Hai luồng thực tế: đường ghi và đường đọc

Một triển khai write-around phổ biến kết hợp **write-around cho ghi** và **cache-aside cho đọc**.

```mermaid
flowchart TD
    W[Ứng dụng cập nhật bản ghi] --> DB[(Kho dữ liệu chính)]
    DB -->|Commit thành công| INV[Invalidate các khóa cache liên quan]
    INV --> WC[Hoàn tất đường ghi]
    R[Ứng dụng cần đọc] --> C{Cache có giá trị hợp lệ?}
    C -->|Có| HIT[Trả dữ liệu từ cache]
    C -->|Không| RD[Đọc kho chính]
    RD --> FILL[Ghi vào cache với TTL phù hợp]
    FILL --> RETURN[Trả kết quả]
```

**Đường ghi:**

1. Xác thực và kiểm tra quyền thực hiện thao tác ghi.
2. Ghi vào kho chính với giao dịch và ràng buộc nghiệp vụ phù hợp.
3. Sau khi commit, làm mất hiệu lực các cache chứa giá trị **phụ thuộc** vào thay đổi đó.
4. Không chủ động `cache.put(newValue)` chỉ vì thao tác ghi vừa thành công.

**Đường đọc:**

1. Kiểm tra quyền của người đọc trước khi cho phép sử dụng dữ liệu cache.
2. Tạo key theo tenant, ID, biến thể dữ liệu và phiên bản schema.
3. Nếu cache hit và còn đáp ứng yêu cầu độ mới, trả kết quả.
4. Nếu cache miss, đọc từ nguồn có thẩm quyền, nạp vào cache theo chính sách đọc và trả dữ liệu.

Điểm mấu chốt của write-around nằm ở **bước ghi**. Việc nạp cache trên *cache miss của lần đọc đầu* hoàn toàn phù hợp với write-around; hai cơ chế bổ trợ cho nhau.

### Ví dụ với lịch sử đơn hàng

```text
T0  POST /orders                -> ghi order-901 vào PostgreSQL
T1  PostgreSQL commit           -> thành công
T2  Invalidate order và danh sách liên quan; không SET order-901 vào Redis
T3  Không ai xem order-901      -> Redis không chứa order-901
T4  GET /orders/order-901       -> miss, đọc PostgreSQL, nạp Redis
T5  GET /orders/order-901       -> hit Redis nếu mục còn hợp lệ
```

Nếu người dùng **luôn** xem trang chi tiết ngay sau khi tạo, việc cố tình bỏ bước nạp cache lúc ghi có thể không có lợi. Hãy quan sát hành vi thực tế trước khi chọn chính sách.

## 3. Phân biệt write-around, write-through và write-behind

Các chiến lược được đặt tên theo **cách đường ghi liên quan tới cache và kho chính**:

| Chiến lược | Dòng ghi chính | Lợi ích thường thấy | Đánh đổi quan trọng |
| --- | --- | --- | --- |
| **Write-around** | Ghi kho chính; invalidate cache cũ; không nạp giá trị mới trên đường ghi | Tránh cache pollution khi ghi nhiều, đọc lại ít | Lần đọc đầu sau ghi có thể miss; cần invalidation đúng |
| **Write-through** | Ghi thông qua thành phần phối hợp cập nhật cache và kho chính, theo hợp đồng hoàn tất ghi đã định | Cache thường có giá trị mới sau khi ghi hoàn tất | Tăng thao tác ghi cache; phải xử lý lỗi từng phía và thứ tự cập nhật |
| **Write-behind / write-back** | Ghi vào cache/hàng đợi trước; đẩy xuống kho chính sau | Có thể giảm latency đường ghi | Dữ liệu chưa bền vững ở kho chính có thể mất khi lỗi; cần log/queue bền vững và đảm bảo thứ tự |
| **Cache-aside** | Chủ yếu mô tả **đường đọc**: miss mới nạp cache từ nguồn; ghi do ứng dụng tự phối hợp | Đơn giản, linh hoạt theo nhu cầu đọc | Không tự giải quyết invalidation hoặc race trên đường ghi |

**Write-around không đồng nghĩa với write-behind.** Với write-around, bản ghi có thẩm quyền phải được ghi vào kho chính theo hợp đồng nghiệp vụ trước khi báo ghi thành công. Với write-behind, một khoảng thời gian dữ liệu mới có thể còn nằm trong cache/buffer chờ được đẩy xuống nguồn; yêu cầu về độ bền và khôi phục hoàn toàn khác.

**Write-around cũng không tự bảo đảm tính nhất quán mạnh.** Nếu xóa cache theo một event bất đồng bộ, khoảng thời gian từ commit tới lúc event được xử lý vẫn có thể chứa dữ liệu cũ. Độ mới cuối cùng phụ thuộc vào ranh giới giao dịch, cơ chế invalidation và đường đọc.

## 4. Khi nào nên chọn write-around?

Phù hợp nhất khi nhiều bản ghi **được ghi nhưng hiếm khi được đọc lại trong cửa sổ TTL**, hoặc giá trị mới chưa cần xuất hiện ngay trong cache.

Một số ví dụ:

| Loại dữ liệu / thao tác | Write-around có thể hữu ích khi... | Cần cân nhắc thêm |
| --- | --- | --- |
| Nhật ký xử lý, lịch sử sự kiện | Phần lớn bản ghi được tạo một lần, tra cứu ít | Nếu dashboard đọc liên tục danh sách mới nhất thì phải invalidation đúng |
| Hóa đơn và chứng từ lịch sử | Nhiều đối tượng được sinh theo lô, chỉ số ít được mở lại | Không dùng cache làm cơ sở cuối cùng cho quyết định thanh toán |
| Import dữ liệu theo lô | Hàng triệu đối tượng được nhập mà chưa có nhu cầu đọc ngay | Cache warmup tràn lan có thể chiếm RAM và gây eviction |
| Hồ sơ ít được xem sau cập nhật | Cập nhật nhiều nhưng tần suất truy vấn thấp | Cần làm mất hiệu lực bản cũ, kể cả cache tìm kiếm/danh sách |
| Dữ liệu catalog phân bố dài (*long tail*) | Chỉ một phần nhỏ ID có lượt đọc lặp lại | Nhóm sản phẩm rất phổ biến có thể cần chính sách khác |
| Ảnh hoặc tài liệu mới upload | Không tự đưa mọi metadata vào cache khi lưu | CDN và các lớp cache HTTP có invalidation riêng |

Những trường hợp **không nên chọn theo thói quen**:

- Người dùng thường đọc ngay sau khi ghi, ví dụ trang chi tiết đơn hàng xuất hiện ngay sau khi đặt.
- Dữ liệu có nhiều lượt đọc trong vài giây đầu sau ghi và việc miss gây tải lớn.
- Có yêu cầu read-after-write nghiêm ngặt; nếu đường đọc chuyển qua replica trễ, không nạp cache lúc ghi có thể làm lộ ra bản cũ.
- Kho chính quá đắt khi tải đọc tăng do invalidate, trong khi write-through/update cache có thể an toàn và tiết kiệm hơn.
- Dữ liệu lưu vào cache chứa kết quả tính toán đắt nhưng gần như chắc chắn sẽ được dùng ngay sau khi tạo.

**Chiến lược có thể khác nhau theo loại dữ liệu, không nhất thiết theo cả hệ thống.** Ví dụ, ghi nhật ký dùng write-around, còn cập nhật tỷ giá hiển thị thường xuyên có thể cần invalidation chủ động, refresh hoặc một mẫu ghi khác.

## 5. Đánh giá bằng mô hình chi phí đơn giản

Hãy xét một khoảng thời gian có:

- `W` thao tác ghi cho các khóa khác nhau.
- `q` là tỷ lệ khóa vừa ghi **có ít nhất một lượt đọc trong thời gian hữu ích của mục cache**.
- `S` là kích thước trung bình của một giá trị, chưa tính overhead.
- `C_put` là chi phí một lần ghi cache.

Nếu chính sách cập nhật cache mọi lần ghi tạo một mục mới, trong tình huống đơn giản chi phí ghi cache khoảng:

```text
write-through-style eager population: ~ W lần cache put
write-around on write path:           ~ 0 lần cache put để làm nóng giá trị mới
read-driven population:               ~ q × W lần cache put nếu mỗi khóa được đọc ít nhất một lần
```

**Đây chỉ là mô hình gần đúng** cho trường hợp khóa mới gần như duy nhất, không có eviction sớm và không có tải đọc đồng thời cùng key; còn phải cộng chi phí **invalidation**, cache miss, serialization và đọc nguồn. Nếu cùng một khóa bị cập nhật nhiều lần, hoặc mỗi khóa có nhiều lượt đọc, cách tính thay đổi.

Ví dụ với `W = 100.000` khóa mới và `q = 0,05`:

- Chủ động nạp lúc ghi có thể tạo **100.000 lần put**.
- Với write-around, tối đa khoảng **5.000 khóa** có thể được nạp do đọc lại nếu ứng dụng có chính sách cache-aside.
- Số put để làm nóng giảm khoảng **95.000**, nhưng những khóa được đọc lần đầu phải truy vấn nguồn.

Nếu mỗi payload có kích thước **8 KiB**, 95.000 khóa không được đọc tương ứng khoảng **742 MiB dữ liệu payload danh nghĩa** không cần chủ động đưa vào cache. Đây **không phải lượng RAM được bảo đảm tiết kiệm**: TTL, eviction, overhead key/metadata, trùng khóa và thời điểm các mục cùng tồn tại quyết định bộ nhớ đỉnh thực tế.

Ngược lại, nếu `q` gần 1 và người dùng đọc ngay sau ghi, write-around có thể làm tăng cache miss và giảm hiệu quả. Cần đo **lợi ích bỏ put và giảm ô nhiễm cache** so với **chi phí miss đầu tiên và tải nguồn**.

## 6. Invalidation là điều kiện bắt buộc khi dữ liệu từng được cache

Một hiểu lầm phổ biến là “write-around không đụng tới cache”. Trong thực tế, write-around cần tránh **nạp dữ liệu mới khi ghi**, nhưng vẫn phải **invalidate dữ liệu cũ nếu có thể tồn tại trong cache**.

Giả sử:

```text
Redis:
product:v2:t:tenant-A:id:p-42 -> {price: 250000}, TTL còn 30s

PostgreSQL:
product p-42 -> price = 250000
```

Khi người quản trị đổi giá thành 240.000đ:

```text
1. UPDATE product SET price = 240000 WHERE tenant_id = A AND id = p-42;
2. COMMIT;
3. DEL product:v2:t:tenant-A:id:p-42;
4. Không SET giá trị mới vào cache trên đường ghi.
5. GET sau đó miss -> SELECT nguồn -> nạp {price: 240000}.
```

Nếu bỏ bước 3, lượt đọc có thể tiếp tục nhận 250.000đ cho đến khi TTL hết. Đó là **vi phạm độ mới có thể dự đoán trước** nếu nghiệp vụ yêu cầu giá phải phản ánh nhanh hơn TTL còn lại.

### Phạm vi invalidation rộng hơn một khóa chi tiết

Cùng một thao tác cập nhật giá có thể ảnh hưởng:

```text
productById:v2:t:tenant-A:id:p-42
categoryPage:v4:t:tenant-A:category:backpacks:page:1
searchResult:v3:t:tenant-A:q:backpack:sort:price:page:1
productCount:v1:t:tenant-A:category:backpacks
```

Nếu giá được nhúng trong danh sách, bộ lọc hoặc kết quả tìm kiếm, chỉ xóa `productById` là chưa đủ. Phải xác định **đồ thị phụ thuộc giữa thay đổi nguồn và các cache key dẫn xuất**.

Đối với ứng dụng đa tenant, mọi key và truy vấn nguồn phải giữ đúng `tenantId`; xóa toàn bộ namespace dùng chung có thể làm lạnh cache của tenant khác, tăng tải nguồn, nhưng xóa thiếu tenant còn có nguy cơ lẫn dữ liệu nếu ngay từ đầu key sai.

### Tạo mới, cập nhật và xóa khác nhau thế nào?

| Thao tác ghi | Cache liên quan cần xem xét |
| --- | --- |
| **CREATE** | Dấu âm `NOT_FOUND` nếu có negative caching; danh sách, bộ đếm, tìm kiếm chứa đối tượng mới |
| **UPDATE** | Cache theo ID, biến thể locale, danh sách/bộ lọc/tổng hợp có dữ liệu phụ thuộc |
| **DELETE** | Bản chi tiết dương đã cache; danh sách/tổng hợp; negative caching chỉ được ghi khi nguồn xác nhận không tồn tại |
| **BULK IMPORT / BATCH UPDATE** | Rất nhiều khóa và danh sách phụ thuộc; cần kế hoạch invalidation theo lô hoặc phiên bản namespace |

**Không coi “key chưa từng được đọc” là lý do bỏ qua invalidation cho kết quả dẫn xuất.** Bản ghi theo ID có thể chưa có trong cache, nhưng danh sách tổng hợp của tenant vẫn đang được cache và trở nên sai ngay khi có bản ghi mới.

## 7. Thời điểm invalidation và các race cần xử lý

### Sai lầm 1: xóa cache trước khi transaction commit

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    W->>DB: Bắt đầu transaction cập nhật
    W->>C: DEL key (quá sớm)
    R->>C: GET -> miss
    R->>DB: SELECT
    DB-->>R: Giá trị cũ (write chưa commit)
    R->>C: SET giá trị cũ
    W->>DB: COMMIT giá trị mới
    Note over C: Cache đã chứa lại bản cũ
```

Trong ví dụ này, **xóa trước commit** cho phép một reader nạp lại dữ liệu cũ rồi giữ nó sau khi writer commit. Bởi vậy, invalidation cần diễn ra **sau commit thành công** hoặc thông qua một cơ chế nhất quán có kiểm soát thứ tự và version.

### Sai lầm 2: xóa sau commit cũng chưa loại hết race

```text
T0  Reader R miss; SELECT trả sản phẩm phiên bản 5
T1  Writer W commit phiên bản 6
T2  Writer W invalidate key thành công
T3  Reader R (đang chạy từ T0) SET cache với phiên bản 5
T4  Reader mới GET -> nhìn thấy phiên bản 5
```

Đây là **stale fill after invalidation**: một request đọc cũ có thể ghi đè vào cache sau khi sự kiện xóa đã hoàn thành. Một lần `DEL` sau commit **không chứng minh** mọi lượt đọc kế tiếp đều nhìn thấy phiên bản mới.

Biện pháp tùy mức nhất quán:

1. **TTL ngắn, giới hạn stale rõ ràng** nếu nghiệp vụ chấp nhận độ trễ nhất quán cuối cùng.
2. **Kiểm tra revision/generation trước khi fill** và dùng thao tác có điều kiện/phiên bản để ngăn kết quả cũ ghi sau invalidation.
3. **Đường đọc có thẩm quyền khi cần read-after-write**, bỏ qua cache chưa xác minh, nhất là với quyết định giao dịch.
4. **Đồng bộ theo key hoặc cơ chế fencing thực sự** khi cần mức bảo đảm cao; chỉ khóa trên một instance không đủ cho nhiều instance.

Nếu dùng Redis để phối hợp nhiều writer, cần xem xét tính nguyên tử của điều kiện version và tính đúng đắn khi node lỗi. Một chuỗi `GET revision` rồi `SET` thông thường **không tự nguyên tử**. Có thể cần Lua script, giao dịch phù hợp hoặc thiết kế cache key gắn revision từ nguồn.

### Sai lầm 3: invalidation tới trước khi replica bắt kịp

```text
T0  Primary commit product p-42 phiên bản 6
T1  Event invalidation tới Redis, key bị xóa
T2  Reader miss, đọc replica đang ở phiên bản 5
T3  Reader cache lại phiên bản 5
T4  Replica mới áp dụng phiên bản 6
```

Write-around bảo vệ đường ghi vào kho chính, nhưng **đường đọc sau ghi** vẫn phải chọn nguồn đủ mới. Nếu cần read-your-writes, có thể định tuyến đọc tới primary hoặc đợi replica đạt vị trí replication theo yêu cầu; TTL chỉ là đường dự phòng cho dữ liệu được phép stale.

## 8. Sau commit, nếu Redis hoặc kênh invalidation lỗi thì sao?

Kho chính và Redis thường **không tham gia cùng một giao dịch nguyên tử**. Có thể xảy ra:

```text
T0  PostgreSQL commit thành công
T1  Tiến trình crash trước khi phát invalidation
T2  Redis giữ bản cache cũ đến TTL hoặc đối soát
```

Đặt việc xóa trong callback `AFTER_COMMIT` giúp tránh xóa trước commit, nhưng **không bảo đảm thông báo sẽ được phát nếu tiến trình crash sau commit**.

Một số mức giải pháp:

| Nhu cầu | Cơ chế thường xem xét | Giới hạn |
| --- | --- | --- |
| Dữ liệu ít rủi ro, chấp nhận stale vài giây/phút | Invalidation tốt nhất có thể + TTL dự phòng | Có khoảng stale khi lỗi kênh xóa |
| Cần gửi đủ sự kiện thay đổi | **Transactional outbox** lưu sự kiện cùng giao dịch nguồn, worker phát lại cho đến khi thành công | Phải xử lý retry, sự kiện trùng, sai thứ tự và sự cố consumer |
| Cần ràng buộc bản mới nhất khi đọc | Revision/version từ nguồn; đọc/ghi cache có điều kiện | Tăng chi phí kiểm tra và độ phức tạp đồng bộ |
| Không thể chấp nhận quyết định theo dữ liệu stale | Xác minh tại đường giao dịch có thẩm quyền | Có thể giảm availability khi nguồn không sẵn sàng |

Với **write-around**, kết quả ghi là **kết quả commit vào nguồn chính**, không phải việc cache đã nóng. Tuy nhiên, nếu API hứa “mọi GET sau khi PUT thành công sẽ thấy bản mới” thì hợp đồng đó còn phụ thuộc vào **đường đọc và invalidation**. Cần phát biểu rõ ràng người dùng có thể nhận dữ liệu cũ bao lâu, và hệ thống làm gì nếu không thể bảo đảm giới hạn đó.

## 9. Ví dụ Java/Spring: write-around với cache-aside khi đọc

Ví dụ có hai phần: lớp ghi **chỉ cập nhật nguồn**, phát sự kiện; lớp đọc dùng `@Cacheable` và **nạp cache khi đọc miss**. Cả hai đều sử dụng cùng một hàm tạo khóa.

Mô hình dưới đây là **khung minh họa**, cần bổ sung import, constructor, định nghĩa entity/DTO/repository, cấu hình giao dịch và cơ chế phân quyền theo dự án:

```java
package com.example.catalog.cache;

import java.util.UUID;

public final class ProductCacheKeys {
    private ProductCacheKeys() {}

    public static String byId(UUID tenantId, UUID productId) {
        if (tenantId == null || productId == null) {
            throw new IllegalArgumentException("Tenant/product ID required");
        }
        return "t:" + tenantId + ":p:" + productId;
    }
}
```

Đường đọc:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    // Actor phải được phân quyền TRƯỚC khi gọi method được cache.
    @Cacheable(
        cacheNames = "productByIdV2",
        key = "T(com.example.catalog.cache.ProductCacheKeys).byId(#p0, #p1)",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

Đường ghi:

```java
public record ProductChanged(UUID tenantId, UUID productId, long revision) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changeName(UUID tenantId, UUID productId, String newName) {
        Product product = repository.findByTenantIdAndId(tenantId, productId)
            .orElseThrow(ProductNotFoundException::new);

        product.rename(newName);
        repository.save(product);

        // Sự kiện trong cùng tiến trình; listener AFTER_COMMIT xử lý sau commit.
        events.publishEvent(new ProductChanged(tenantId, productId,
                                               product.revision()));
        // Không gọi cache.put(...) ở đường ghi: đó là write-around.
    }
}
```

Listener làm mất hiệu lực khóa chi tiết sau commit:

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productByIdV2");
        if (cache != null) {
            cache.evict(ProductCacheKeys.byId(
                event.tenantId(), event.productId()));
        }

        // Invalidate cả những cache danh sách/tổng hợp liên quan,
        // qua cơ chế phù hợp với dependency map của hệ thống.
    }
}
```

Điều ví dụ thể hiện:

- `changeName` ghi **nguồn chính trước**; không dùng `@CachePut` để nạp giá trị mới khi ghi.
- `@TransactionalEventListener(AFTER_COMMIT)` tránh xử lý xóa trước khi commit và không chạy listener ở transaction rollback trong cách sử dụng giao dịch chuẩn.
- `@Cacheable` chỉ nạp cache trên nhánh **cache miss**. Do key logic giống nhau ở hai nhánh, listener xóa đúng mục đang được đọc.
- `repository.findByTenantIdAndId` vẫn lọc theo tenant; key đúng không thể bù cho truy vấn nguồn sai tenant.
- Bất kỳ kiểm tra quyền nào cần thực hiện trên **mọi lượt đọc** phải nằm ở ranh giới thực sự được gọi cho cả hit lẫn miss, bởi `@Cacheable` có thể bỏ qua thân `read`.

**Giới hạn của ví dụ:** sự kiện Spring nội bộ chỉ tồn tại trong **một tiến trình**, nên listener trên node A không tự xóa cache Caffeine L1 trên node B. Với Redis chia sẻ, một lần xóa tại Redis có thể được các node nhìn thấy trên đường đọc Redis, nhưng không tự xóa cache cục bộ từng node. Listener nội bộ cũng không đảm bảo xử lý sau crash hoặc khi Redis lỗi; khi cần độ tin cậy phải bổ sung outbox/bus và retry/idempotency. Giá trị `revision()` minh họa metadata; nó không tự tạo cơ chế kiểm tra version.

### Vì sao không đơn giản đặt `@CacheEvict` trên method ghi?

```java
@CacheEvict(cacheNames = "productByIdV2", key = "...", beforeInvocation = false)
@Transactional
public void updateProduct(...) { ... }
```

Cách trên có thể phù hợp cho những yêu cầu đơn giản, nhưng **thứ tự proxy advice và thời điểm transaction commit** cần được xác nhận. `beforeInvocation=false` nghĩa là eviction diễn ra sau khi phương thức chạy thành công theo cơ chế interceptor; nó không phải một bảo đảm tổng quát về việc transaction đã commit tại thời điểm xóa. Vì vậy, với nghiệp vụ cần “invalidate sau commit”, nên thể hiện ranh giới này tường minh bằng callback/event thích hợp hoặc một cơ chế đáng tin cậy hơn.

## 10. Caffeine, Redis và cache nhiều tầng

Write-around là **chính sách đường ghi**, không phụ thuộc một sản phẩm cache cụ thể. Nhưng vị trí cache ảnh hưởng cách invalidation vận hành.

### Caffeine: cache cục bộ trong JVM

Nếu một dịch vụ có 8 instance, mỗi instance có một Caffeine riêng. Sau khi ghi cập nhật, invalidation trên instance nhận lệnh ghi **không xóa cache của 7 instance còn lại**.

Có thể lựa chọn:

- Phát sự kiện đến mọi instance để xóa đúng key; tính đến giao sự kiện trùng và mất.
- Giữ TTL tương đối ngắn với dữ liệu chấp nhận nhất quán cuối cùng.
- Dùng Redis chia sẻ làm L2 và chính sách đảm bảo L1 không giữ giá trị cũ quá ngưỡng.
- Với dữ liệu phải đọc ngay bản mới, bỏ qua local cache hoặc kiểm tra version trước khi dùng.

Caffeine có thể giới hạn kích thước bằng `maximumSize` hoặc `maximumWeight`, kết hợp `expireAfterWrite`. Write-around giảm số mục nạp bởi ghi, nhưng **không tự giới hạn** số khóa được nạp do đọc; vẫn phải có eviction.

### Redis: cache chia sẻ

Redis chia sẻ giữa nhiều instance giúp giảm số bộ cache phải xóa, nhưng một thao tác `DEL`/`UNLINK` vẫn phải đúng key và đúng phạm vi dữ liệu. Nếu ghi số lượng lớn bản ghi mới, đường ghi write-around chủ yếu dùng Redis để invalidate **những mục có thể đã tồn tại**, không thực hiện `SET` cho mọi bản ghi mới.

Nếu dùng Redis CacheManager của Spring, tên cache có thể được ghép thành prefix vật lý như `productByIdV2::<key>`, tùy cấu hình. **Không tự xây một lệnh xóa Redis** dựa trên key giả định nếu không biết cơ chế prefix và serializer; ưu tiên cùng `CacheManager`/`KeyGenerator` cho đọc và invalidation.

### Hai tầng Caffeine L1 + Redis L2

```text
Ứng dụng -> Caffeine L1 (TTL 10s) -> Redis L2 (TTL 60s) -> PostgreSQL
```

Một event xóa Redis L2 mà bỏ qua Caffeine L1 có thể khiến instance tiếp tục trả giá trị cũ đến khi L1 hết hạn. Nếu L1 miss nhưng L2 vẫn giữ giá trị cũ, L1 có thể **nạp lại giá trị cũ với TTL mới**. Hệ thống cần tính cả độ trễ invalidation, cache nhiều tầng và replication vào mức chấp nhận stale, thay vì giả định TTL ngắn nhất là giới hạn toàn hệ thống.

## 11. Write-around khi có negative caching

Đường đọc có thể đã lưu kết quả âm:

```text
productByIdV2:t:tenant-A:p:p-909 -> NOT_FOUND (TTL còn 8s)
```

Nếu một lệnh `CREATE` vừa tạo `p-909` mà đường ghi write-around **không nạp giá trị mới**, lần đọc sau có thể tiếp tục nhìn thấy `NOT_FOUND`, trừ khi dấu âm được invalidate.

Vì vậy, khi tạo mới:

1. Commit dữ liệu nguồn.
2. Invalidate **negative entry** theo đúng key và các cache danh sách/bộ đếm liên quan.
3. Không cần `put(FOUND)` nếu theo write-around.
4. Khi có GET tiếp theo, miss sẽ đọc nguồn mới rồi nạp cache nếu phù hợp.

Lỗi đồng thời vẫn tồn tại: request GET bắt đầu trước CREATE có thể ghi `NOT_FOUND` **sau** invalidation của CREATE. Cần TTL âm ngắn, version hoặc cơ chế kiểm soát race theo hợp đồng. Không cache timeout hoặc `403 Forbidden` như thể đó là `NOT_FOUND`.

Write-around thường kết hợp tốt với negative caching có TTL ngắn khi **không thể tìm thấy** là truy vấn lặp lại, nhưng phải đo rủi ro che khuất đối tượng vừa được tạo.

## 12. Tính đúng đắn khi ghi: retry, idempotency và thứ tự

Write-around **không thay thế các bảo đảm của kho lưu trữ chính**. Hãy xác định:

- **Ghi thất bại:** không invalidate dựa trên một cập nhật chưa commit; trả lỗi hoặc retry theo chính sách.
- **Ghi thành công nhưng response mất:** client có thể retry; lệnh tạo mới nên dùng idempotency key hoặc ràng buộc duy nhất để tránh tạo bản ghi trùng.
- **Nhiều writer cùng sửa một bản ghi:** kho chính phải cưỡng chế version/optimistic locking, transaction hoặc quy tắc thứ tự cập nhật; cache không phải nơi giải quyết xung đột nghiệp vụ.
- **Sự kiện invalidation đến sai thứ tự:** thao tác xóa lặp thường vô hại về giá trị, nhưng sự kiện kết hợp *refresh* hoặc *update cache* phải kiểm tra revision để tránh ghi dữ liệu cũ.
- **Ghi theo lô:** cần bảo đảm các cache tổng hợp được invalidate theo thay đổi cuối cùng; có thể dùng generation/version cho namespace nếu số khóa phụ thuộc rất lớn.
- **Khi Redis lỗi:** nguồn chính vẫn có thể commit; mức độ nhất quán đường đọc phụ thuộc cơ chế phục hồi invalidation, TTL và đường fallback.

Với nghiệp vụ quan trọng như giữ tồn kho, hạn mức và xác nhận thanh toán, **quyết định cuối cùng phải được thực hiện tại cơ chế có thẩm quyền**, không chỉ dựa vào giá trị cache vừa đọc. Write-around không thay đổi nguyên tắc đó.

## 13. Đo hiệu quả write-around trên môi trường thật

Một chiến lược đúng cần chứng minh **lợi ích bỏ thao tác cache vô ích** và **chi phí tăng lượt đọc nguồn**.

| Chỉ số | Cách dùng |
| --- | --- |
| **Tỷ lệ đọc lại sau ghi trong TTL** | Tính theo cohort khóa vừa ghi: bao nhiêu khóa có lượt đọc đầu trong 10s/60s/5 phút? |
| **Cache put trên mỗi lần ghi nguồn** | Xác nhận write-around không nạp cache ở đường ghi; phân biệt put do đọc miss |
| **Cache hit/miss theo loại dữ liệu** | Quan sát hit rate trước và sau khi chuyển chiến lược |
| **QPS và p95/p99 latency kho chính** | Đo tải tăng do lượt đọc đầu sau ghi |
| **P95/p99 latency GET** | Đảm bảo người dùng chấp nhận miss đầu tiên |
| **Số mục cache, memory, eviction, key cardinality** | Đánh giá ô nhiễm cache và sức ép RAM |
| **Invalidation success/lag/failure** | Phát hiện cập nhật nguồn thành công nhưng cache cũ chưa bị làm mất hiệu lực |
| **Stale-read rate / độ trễ thấy phiên bản mới** | Đảm bảo yêu cầu độ mới nghiệp vụ vẫn được đáp ứng |
| **Cache stampede và số load trùng key** | Phát hiện nhiều instance cùng đọc nguồn sau một đợt invalidation lớn |

**Không chỉ tối ưu cache hit rate.** Hit rate có thể giảm do bỏ nạp khi ghi, nhưng tổng chi phí hệ thống vẫn cải thiện đáng kể nhờ giảm memory, ít eviction và ít tác vụ serialization. Ngược lại, một chút giảm put không bù được việc hàng loạt lượt đọc đầu làm quá tải kho chính.

### Thử nghiệm A/B hoặc canary

1. Chọn một nhóm tài nguyên có tỷ lệ đọc lại thấp, giữ nhóm đối chứng dùng chính sách hiện hành.
2. Bảo đảm **cùng hợp đồng độ mới**, quyền truy cập, TTL và invalidation ở hai nhóm.
3. Theo dõi trong khoảng đủ dài để bắt được chu kỳ tải (ví dụ ngày làm việc và giờ cao điểm).
4. Đối chiếu chi phí ghi cache, memory, miss latency, QPS nguồn và tỷ lệ stale.
5. Mở rộng dần nếu hiệu quả ròng tốt và không vi phạm chất lượng dữ liệu.

Nếu bật write-around trên một cụm cùng lúc, **không nên dọn sạch cache toàn hệ thống một cách mặc định**. Có thể chuyển dần chính sách ghi, vẫn để các mục cũ hết hạn tự nhiên, và giữ invalidation đầy đủ khi nguồn thay đổi.

## 14. Lỗi thiết kế thường gặp

1. **“Write-around nghĩa là không bao giờ xóa cache.”** Sai: ghi nguồn có thể làm mục đã cache trở nên cũ; cần invalidation.
2. **“Bỏ cache trên đường ghi thì đọc lúc nào cũng xuống DB.”** Sai: đường đọc có thể cache-aside, nạp một lần rồi phục vụ nhiều cache hit.
3. **“Chỉ xóa cache theo ID.”** Có thể bỏ sót danh sách, bộ đếm, search result, bản theo tenant/locale hoặc các giá trị dẫn xuất.
4. **“Xóa cache trước commit để giảm độ trễ.”** Có thể khiến reader nạp dữ liệu cũ trong lúc transaction chưa commit.
5. **“Xóa sau commit thì không còn race.”** Request đọc cũ vẫn có thể fill stale sau lần xóa; replica cũng có thể trễ.
6. **“Chuyển sang write-around chắc chắn giảm tải database.”** Có thể **tăng tải đọc nguồn** nếu người dùng đọc ngay sau ghi.
7. **“Dữ liệu ít đọc không cần TTL hoặc eviction.”** Mọi cache đều có giới hạn bộ nhớ, vòng đời và độ mới phù hợp.
8. **“Một event Spring sau commit sẽ xóa mọi Caffeine instance.”** Event trong tiến trình không tự lan giữa node; cần kênh phân phối hoặc giới hạn stale.
9. **“Cache có thể quyết định giao dịch vì vừa được invalidate.”** Trạng thái ở cache vẫn có race; giao dịch cần bảo đảm riêng tại nguồn.

## 15. Bài tập thiết kế: import lịch sử đơn hàng

Một hệ thống nhập **200.000 đơn hàng lịch sử mỗi đêm**. Trong 24 giờ sau import:

- Chỉ **2%** số đơn được người dùng mở trang chi tiết.
- Người dùng có thể xem đơn mới sau **tối đa 30 giây** kể từ khi import commit.
- Trang “10 đơn gần nhất” được truy cập rất thường xuyên.
- Cache Redis dùng chung và Caffeine cục bộ đều đang tồn tại; một vài dịch vụ đọc từ replica.

Hãy xác định:

1. **Chiến lược đường ghi:** Có nên nạp cache chi tiết cho cả 200.000 đơn không? Khi nào write-around có lợi hơn?
2. **Phạm vi invalidation:** Ngoài cache `orderById`, trang “10 đơn gần nhất” và bộ đếm nào cần làm mới?
3. **Ngân sách độ mới:** Nếu 30 giây là cam kết, nên chọn TTL, invalidation sau commit, đường đọc từ replica và fallback thế nào?
4. **Ảnh hưởng hiệu năng:** Nếu không nạp chi tiết lúc import, 2% đầu tiên được đọc sẽ tạo bao nhiêu khóa cần nạp (giả sử mỗi khóa được đọc ít nhất một lần)?
5. **Lỗi và race:** Nếu event invalidation bị mất hoặc một reader ghi dữ liệu cũ sau commit thì xử lý ra sao?
6. **Đo lường:** Chỉ số nào chứng minh write-around tiết kiệm cache mà vẫn đáp ứng lượt xem đơn hàng?

**Gợi ý xử lý:** khoảng `200.000 × 2% = 4.000` đơn được mở, nên **không cần chủ động nạp 200.000 cache chi tiết** nếu dữ liệu có thể đọc lại từ nguồn với chi phí chấp nhận được. Tuy nhiên, trang “10 đơn gần nhất” có thể cần invalidation hoặc cơ chế làm mới riêng vì mỗi đợt import làm thay đổi kết quả. Cần kiểm soát tốc độ nạp khi nhiều lượt GET đầu tiên đến cùng lúc và đánh giá replication lag trong cam kết 30 giây.

## Kết luận

**Write-around phù hợp khi chi phí nạp cache trong lúc ghi cao nhưng xác suất đọc lại sớm thấp.** Ứng dụng ghi vào kho chính, làm mất hiệu lực các giá trị cache đã cũ, và chỉ nạp lại cache khi có nhu cầu đọc. Chiến lược này giảm cache pollution và áp lực dung lượng, đổi lại có thêm cache miss sau ghi. Để dùng an toàn cần kiểm soát invalidation sau commit, race giữa đọc và ghi, độ trễ replica, các tầng Caffeine/Redis, TTL, eviction và tải nguồn khi cache lạnh. Quyết định cuối cùng nên dựa vào **tỷ lệ đọc lại sau ghi và chỉ số vận hành** cùng yêu cầu chính xác/độ mới của dữ liệu, không chỉ dựa vào tên chiến lược.
