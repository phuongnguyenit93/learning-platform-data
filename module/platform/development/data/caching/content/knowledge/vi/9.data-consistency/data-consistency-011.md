# Xử lý dữ liệu liên quan nằm ở nhiều khóa

## Mục tiêu học tập

Trong chương **Nhất quán dữ liệu** của module **DATA_CACHING**, bài học này hướng dẫn cách thiết kế cache khi một kết quả nghiệp vụ phụ thuộc **nhiều khóa hoặc nhiều bản sao**. Mục tiêu không chỉ là giảm độ trễ và tải nguồn dữ liệu, mà còn giữ **tính đúng đắn, độ mới và dung lượng** trong những tình huống đọc/ghi đồng thời.

Sau bài học, bạn có thể:

- Phân biệt **từng khóa đúng riêng lẻ** với **một tập giá trị nhất quán khi được ghép lại**.
- Nhận diện các lỗi *read skew*, *fractured read*, *stale refill*, invalidation chưa đầy đủ và dữ liệu đến sai thứ tự.
- Chọn giữa **gộp nhiều trường vào một entry**, **snapshot có phiên bản**, **generation**, **invalidation theo nhóm** và **đọc trực tiếp từ nguồn có thẩm quyền**.
- Phân tích giới hạn của các lệnh nhiều khóa và thao tác nguyên tử trong **Redis/Redis Cluster**, cache cục bộ **Caffeine** và abstraction **Spring Cache**.
- Thiết kế version, khóa và cập nhật có điều kiện mà không nhầm **phiên bản của một entity** với **phiên bản của cả tập dữ liệu**.
- Kiểm thử các tình huống race/failover và đo lợi ích bằng latency, origin QPS, tỷ lệ kết quả ghép sai phiên bản và chi phí bộ nhớ.

## 1. Vấn đề: mỗi entry hợp lệ chưa chắc tổng thể hợp lệ

Giả sử một API hiển thị sản phẩm có ba phần:

- `product:SKU-123:detail`: tên, danh mục và mô tả.
- `product:SKU-123:price`: giá bán.
- `product:SKU-123:availability`: trạng thái còn hàng.

Ứng dụng đọc ba khóa rồi xây một response:

```json
{
  "sku": "SKU-123",
  "name": "Bàn phím cơ",
  "price": 990000,
  "available": true
}
```

Tại thời điểm ban đầu, các giá trị trên cùng phản ánh trạng thái đã được nguồn xác nhận. Sau đó, một nghiệp vụ cập nhật **giá** và **trạng thái bán** cùng lúc: giá mới là 1.090.000 VND và sản phẩm tạm dừng bán.

Nếu hệ thống cập nhật nhiều cache key qua các thao tác riêng:

```text
T0: detail=old | price=990000  | available=true
T1: ghi price mới vào cache
T2: request đọc price=1090000 và available=true
T3: ghi available=false vào cache
T4: request đọc price=1090000 và available=false
```

Response tại T2 có thể là **tổ hợp không từng tồn tại trong một trạng thái nghiệp vụ hợp lệ**. Đây là vấn đề **nhất quán giữa nhiều khóa** (*multi-key consistency*).

**Điểm cốt lõi:** TTL chưa hết, cache hit và mỗi giá trị có thể được ghi thành công **không bảo đảm nhiều giá trị thuộc cùng một snapshot của nguồn**.

### 1.1. Một số ví dụ khác

| Miền dữ liệu | Những khóa thường liên quan | Sai lệch có thể xảy ra |
| --- | --- | --- |
| Giỏ hàng | `cart:items`, `cart:discount`, `cart:total` | Tổng tiền không tương ứng danh sách item/khuyến mãi |
| Tài khoản và quyền | `user:profile`, `user:roles`, `policy:version` | Dùng quyền đã thu hồi với thông tin người dùng mới |
| Sản phẩm | `product:detail`, `price`, `availability` | Cho phép đặt hàng theo trạng thái đã lỗi thời |
| Danh sách và số lượng | `query:page`, `query:total`, `query:facets` | Trang trả 20 item nhưng count/facet từ truy vấn khác |
| Báo cáo tổng hợp | `sales:daily`, `refunds:daily`, `net:daily` | Tổng thuần không khớp doanh thu và hoàn tiền |
| Dữ liệu đa dịch vụ | `catalog`, `pricing`, `inventory` | Dữ liệu có các version độc lập, chưa có snapshot chung |

Không phải mọi tổ hợp phiên bản khác nhau đều là lỗi nghiệp vụ. Việc hiển thị mô tả sản phẩm cũ trong vài giây có thể được chấp nhận; dùng giá hoặc trạng thái phân quyền không đúng để **ra quyết định giao dịch** có thể không được chấp nhận. Hãy bắt đầu bằng **hợp đồng nhất quán**, không bắt đầu bằng lựa chọn công nghệ.

## 2. Xác định ranh giới nhất quán trước khi thiết kế key

Mỗi tập dữ liệu liên quan cần một câu trả lời rõ ràng: **những trường nào phải được quan sát từ cùng một trạng thái hợp lệ?**

### 2.1. Các mức yêu cầu thường gặp

| Yêu cầu | Ý nghĩa thực tế | Cách tiếp cận ban đầu |
| --- | --- | --- |
| **Nhất quán của từng entry** | Mỗi value tự chứa các trường đúng theo lần nạp của nó | Ghi mỗi value như một khối; version/TTL theo entry |
| **Nhất quán snapshot cho một tập** | Các phần của một response phải cùng snapshot/version được xác nhận | Cache nguyên aggregate hoặc versioned snapshot |
| **Độ mới có giới hạn** | Cho phép kết quả cũ trong cửa sổ đã công bố | TTL + event invalidation/revalidation; quan sát stale |
| **Read-your-writes** | Sau cập nhật, client phải thấy thay đổi của mình | Session routing/overlay hoặc đọc nguồn sau commit |
| **Nhất quán mạnh tại quyết định** | Không được ra quyết định dựa trên trạng thái xung đột với nguồn | Transaction/kiểm tra điều kiện ở nguồn có thẩm quyền |

Một mục hiển thị có thể chấp nhận eventual consistency, nhưng endpoint đặt hàng vẫn phải **kiểm tra giá, tồn kho và điều kiện chấp nhận đơn tại nguồn** theo transaction hoặc giao thức nghiệp vụ tương ứng.

**Đừng sử dụng cache như nguồn xác nhận cuối cùng cho một invariant quan trọng** nếu nguồn có thẩm quyền mới kiểm soát được cập nhật đồng thời.

### 2.2. Viết invariant có thể kiểm thử

Ví dụ đối với giỏ hàng:

```text
total = sum(item.quantity × item.unitPrice) - discount + shipping
```

Để công thức này có ý nghĩa, cần biết:

- `items` và `discount` có được tính từ cùng một trạng thái giỏ không?
- Giá đơn vị là giá báo trước (*quote*) hay giá hiện tại có thể đổi?
- Mốc nào được coi là “tổng tiền hợp lệ”: lúc hiển thị hay lúc xác nhận đơn hàng?
- Cache có quyền trả tổ hợp không nhất quán trong vài giây hay không?

Nếu invariant phải luôn đúng cho response, cache riêng từng `items`, `discount`, `total` mà không có ràng buộc phiên bản là một thiết kế dễ lỗi.

## 3. Những kiểu sai lệch cần phân biệt

### 3.1. Read skew: ghép giá trị từ hai thời điểm

Giả sử nguồn chuyển từ trạng thái:

```text
Snapshot S10: (price=990000, available=true)
Snapshot S11: (price=1090000, available=false)
```

Một request có thể đọc:

```text
price     = 1090000 (S11)
available = true    (S10)
```

Đây là ví dụ **read skew / fractured read**: giá trị đã được ghép từ hai thời điểm khác nhau. Nếu invariant yêu cầu cặp giá/trạng thái được phát hành cùng nhau, response này không hợp lệ.

### 3.2. Invalidation một phần

Sau transaction nguồn, consumer xóa `price` nhưng quên `availability`. Lần đọc sau nạp giá mới, trong khi trạng thái bán vẫn lấy từ cache cũ. Cả hai key có thể **còn TTL**, nhưng chỉ một key được làm mới.

### 3.3. Stale refill sau invalidation

```text
T1  Request A miss cache, bắt đầu đọc snapshot S10
T2  Nguồn commit snapshot S11
T3  Consumer invalidation các key liên quan
T4  Request A hoàn tất chậm và ghi giá trị S10 vào cache
T5  Request B đọc lại key chứa dữ liệu S10
```

**Xóa đúng nhiều key sau commit vẫn chưa đủ** nếu một tác vụ tải cũ có thể ghi lại. Cần version/generation, cập nhật có điều kiện hoặc cơ chế kiểm chứng tại nguồn tùy hợp đồng.

### 3.4. Sự kiện đến lặp và sai thứ tự

Một luồng có thể nhận `S12` trước `S11`; nếu handler lấy payload `S11` ghi lại, cache có thể đi lùi. Nếu handler chỉ `DEL` thì dữ liệu có thể bị nạp lại không cần thiết nhưng vẫn phải đề phòng stale refill.

### 3.5. L1 và L2 không đồng bộ

Một instance giữ `price S10` trong **Caffeine L1**, Redis L2 đã được cập nhật `S11`, instance khác lại có `availability S11`. Nếu đường đọc kết hợp nhiều tầng không có hợp đồng nhất quán, kết quả có thể khác nhau theo tuyến request.

**TTL, eviction và cache hit không phải là bằng chứng snapshot.** Chúng là đặc tính vòng đời và hiệu năng.

## 4. Phân biệt các loại phiên bản

Khi thiết kế nhiều khóa, chữ “version” thường chỉ những khái niệm khác nhau:

| Loại | Phạm vi | Sử dụng |
| --- | --- | --- |
| `schemaVersion` | Cách serialize key/value | Phân biệt hợp đồng cache, ví dụ `product-view:v3` |
| `entityVersion` | Một entity, ví dụ `product SKU-123` | Chống ghi lùi phiên bản của entity |
| `aggregateVersion` | Một aggregate nghiệp vụ, ví dụ giỏ hàng | Ràng buộc các trường phải xuất phát từ cùng lần cập nhật |
| `snapshotId` | Một snapshot được nguồn phát hành | Tham chiếu các mảnh dữ liệu của cùng snapshot |
| `groupGeneration` | Nhóm cache/query có thể bị ảnh hưởng | Chuyển reader sang thế hệ key mới sau invalidation |
| `indexVersion` | Search index hoặc materialized view | Gắn kết quả tìm kiếm với mốc index được xây dựng |

### 4.1. Không so version của nguồn độc lập

Ví dụ `catalogVersion=42` và `inventoryVersion=108` là hai chuỗi số **khác phạm vi**. Không thể kết luận phiên bản 108 “mới hơn toàn bộ dữ liệu” so với phiên bản 42.

Nếu hệ thống ghép dữ liệu từ nhiều dịch vụ, có thể lưu **version vector**:

```json
{
  "versions": {
    "catalog": 42,
    "pricing": 15,
    "inventory": 108
  }
}
```

Version vector mô tả các trạng thái đã được quan sát; nó **không tự chứng minh các trạng thái đó được đọc trong một transaction phân tán**. Muốn bảo đảm snapshot chung phải có cơ chế phù hợp ở các nguồn hoặc giao thức điều phối được thiết kế rõ ràng.

### 4.2. Metadata cũng phải nhất quán với payload

Một anti-pattern:

1. Đọc `price` từ database tại S10.
2. Transaction khác commit S11.
3. Đọc riêng `version=11`.
4. Cache giá từ S10 nhưng gắn `version=11`.

Người đọc có thể tưởng giá trị đã thuộc S11. Cần lấy payload và version từ **cùng snapshot nhất quán của nguồn**, ví dụ từ một câu truy vấn/transaction có mức isolation phù hợp. Chỉ gắn timestamp lúc ghi cache không giải quyết sai lệch này.

## 5. Cách 1: gộp các trường cần nhất quán vào một cache entry

Nếu các trường thực sự tạo thành một **đơn vị đọc**, cách ít phức tạp nhất thường là cache **một aggregate/snapshot** thay vì chia thành nhiều key.

Ví dụ:

```text
catalog:prod:product-view:v3:tenant-42:sku-SKU-123
```

Value:

```json
{
  "schemaVersion": 3,
  "aggregateVersion": 11,
  "sourceUpdatedAt": "2026-12-05T03:05:00Z",
  "cachedAt": "2026-12-05T03:05:02Z",
  "data": {
    "sku": "SKU-123",
    "name": "Bàn phím cơ",
    "price": 1090000,
    "available": false
  }
}
```

Một thao tác ghi value mới vào cùng key giúp người đọc nhận **toàn bộ bản cũ hoặc toàn bộ bản mới** ở cấp entry, thay vì trộn từng trường trong lúc cache cập nhật.

**Điều kiện bắt buộc:** chính **value tổng hợp** phải được tạo từ một nguồn/snapshot hợp lệ. Nếu ứng dụng ghép ba truy vấn nguồn không nhất quán rồi lưu thành một JSON, thao tác cache nguyên tử chỉ giữ **nguyên vẹn một kết quả sai**.

### 5.1. Ưu điểm

- Đường đọc đơn giản: một lookup, một value, một version.
- Ghi đè value có tính nguyên tử ở phạm vi key của provider phù hợp.
- Giảm nguy cơ đọc trộn giá trị do cập nhật nhiều entry riêng.
- Dễ đặt TTL và invalidation theo aggregate, dễ kiểm thử invariant.

### 5.2. Đánh đổi

- Một trường thay đổi có thể buộc nạp/serialize lại **cả aggregate**.
- Value lớn gây tốn bộ nhớ, băng thông, network và chi phí serialize.
- Nếu chỉ một phần được đọc thường xuyên, lưu toàn bộ có thể không hiệu quả.
- Cùng một dữ liệu xuất hiện trong nhiều aggregate vẫn cần xử lý invalidation giữa các bản sao.
- TTL chung có thể bị chi phối bởi trường biến động nhanh nhất.

**Quy tắc lựa chọn:** ưu tiên một key khi **nhóm dữ liệu được đọc/đổi như một đơn vị**, kích thước hợp lý và nguồn có thể cung cấp snapshot đúng. Không gộp mọi thứ vào một value khổng lồ chỉ để né thiết kế nhất quán.

## 6. Cách 2: các mảnh dữ liệu bất biến có cùng snapshotId

Khi nhiều mảnh dữ liệu phải nằm ở **những key riêng** vì kích thước hoặc kiểu truy cập, có thể lưu chúng dưới **tên khóa có phiên bản**, rồi công bố một **con trỏ tới snapshot hiện hành**.

Ví dụ cho một aggregate `SKU-123`:

```text
product:{tenant-42:SKU-123}:detail:s11
product:{tenant-42:SKU-123}:price:s11
product:{tenant-42:SKU-123}:availability:s11
product:{tenant-42:SKU-123}:active-snapshot  -> 11
```

**Quy ước:** `s11` là snapshot được nguồn cấp và có ý nghĩa cho toàn bộ ba mảnh. Dấu `{tenant-42:SKU-123}` trong key Redis Cluster là **hash tag**, khiến các key có cùng phần trong ngoặc nhọn nằm cùng hash slot. Nó không tự thay đổi quyền truy cập hay TTL.

### 6.1. Quy trình publish snapshot

1. Ở nguồn có thẩm quyền, tạo snapshot S11 bảo đảm invariant theo hợp đồng.
2. Ghi tất cả fragment S11 vào cache với key có suffix `:s11`; **chưa công bố** snapshot 11 cho reader.
3. Kiểm chứng các fragment cần thiết đã được ghi theo mức bảo đảm yêu cầu.
4. Chỉ sau đó, cập nhật **active-snapshot pointer** từ S10 sang S11 theo quy tắc chống ghi lùi.
5. Đặt retention/TTL cho fragment cũ đủ dài cho các reader đang đọc, đồng thời có cleanup/bộ nhớ giới hạn.

```mermaid
flowchart TD
    A[Commit nguồn và tạo snapshot S11] --> B[Ghi các fragment bất biến :s11]
    B --> C{Tất cả fragment bắt buộc đã sẵn sàng?}
    C -->|Không| D[Chưa publish; retry hoặc đọc nguồn]
    C -->|Có| E[Đổi active snapshot từ S10 sang S11 có điều kiện]
    E --> F[Reader mới chọn snapshot S11]
    F --> G[Đọc các fragment :s11]
    G --> H{Đủ fragment và version hợp lệ?}
    H -->|Có| I[Ghép response từ S11]
    H -->|Không| J[Cache miss, thử lại có giới hạn hoặc đọc nguồn]
```

**Cảnh báo quan trọng:** không dùng ba fragment từ `S10`, `S11` và `S12` chỉ vì chúng cùng được tìm thấy trong cache. Reader phải **ghép cùng snapshotId** và có chính sách khi thiếu fragment.

### 6.2. Vì sao con trỏ cần chống ghi lùi?

Nếu worker B publish S11 trước, worker A đang xử lý S10 chậm đến sau và cập nhật pointer về S10, reader sẽ quay lại snapshot cũ.

Cần điều kiện kiểu:

```text
publish(candidateVersion) chỉ khi candidateVersion > activeVersion
```

Điều này chỉ có nghĩa khi version **tăng đơn điệu trong cùng aggregate**, do nguồn đáng tin phát hành. Với ID snapshot opaque, không được so `>` tùy ý; có thể dùng sequence riêng hoặc trạng thái được điều phối.

Con trỏ `active-snapshot` không nên bị eviction/reset ngẫu nhiên nếu điều đó làm một writer cũ được phép publish lại S10. Nếu pointer bị mất, reader nên chuyển sang quy trình **khôi phục từ nguồn**, không tự lấy “snapshot số nhỏ nhất thấy trong cache”.

### 6.3. Đọc một lần pointer có bảo đảm luôn mới không?

Không. Reader có thể đọc pointer S10 ngay trước khi publisher chuyển sang S11, sau đó đọc đủ mảnh S10 và trả **một snapshot cũ nhưng nội tại nhất quán**. Đây có thể phù hợp với eventual consistency có giới hạn, nhưng **không phải** lời hứa “mọi request bắt đầu sau commit đều thấy S11”.

Có thể đọc lại pointer sau khi lấy các fragment và thử lại nếu đã thay đổi. Cách đó giảm một dạng race nhưng **không tạo strong consistency xuyên nguồn và cache**. Nếu yêu cầu quyết định tức thời, cần xác minh tại nguồn.

### 6.4. Retention và giới hạn dung lượng

Nếu pointer đã sang S11 mà fragment S10 hết TTL ngay lập tức, một reader đã chọn S10 nhưng chưa đọc xong có thể gặp **cache miss**. Điều đó không nhất thiết sai nếu reader **không ghép bừa các fragment S11**, mà retry/đọc nguồn theo chính sách.

Tuy nhiên, giữ mọi snapshot cũ mãi sẽ làm bộ nhớ tăng theo số lần cập nhật:

```text
Bộ nhớ ≈ số snapshot đang giữ × kích thước mỗi snapshot
```

Cần giới hạn số version, TTL, dọn sau thời gian reader tối đa, và metrics số byte của snapshot cũ. TTL của fragment không được vượt ngân sách độ mới chỉ vì cần hỗ trợ reader; phải xác định rõ **snapshot cũ có thể phục vụ đến khi nào**.

## 7. Cách 3: dùng generation để tránh đọc lại thế hệ đã vô hiệu hóa

Với danh sách, kết quả tìm kiếm hoặc các query cache nhiều biến thể, không phải lúc nào cũng có một snapshot chứa sẵn đủ mảnh. Khi đó **group generation** là một phương án để chuyển reader sang namespace mới:

```text
catalog:prod:gen:tenant-42:category-keyboards = 17

Trước cập nhật:
catalog:prod:category:v2:tenant-42:keyboards:g17:page-1

Sau nguồn thay đổi và generation tăng 18:
catalog:prod:category:v2:tenant-42:keyboards:g18:page-1
```

Reader biết `g18` sẽ không hit kết quả `g17`, kể cả khi request cũ ghi trễ vào key `g17`. Đây là cách hạn chế **stale refill** trên query result.

### 7.1. Khi nào generation chưa đủ?

- Nếu L1 cache generation 17 quá lâu, reader vẫn chọn key cũ.
- Nếu source/search index chưa bắt kịp cập nhật, reader `g18` có thể nạp **dữ liệu cũ từ nguồn phụ**.
- Nếu một response ghép hai group có generation khác nhau, kết quả vẫn có thể thiếu snapshot chung.
- Nếu metadata generation bị reset/mất, key thế hệ cũ có thể bị dùng lại.
- Nếu mỗi event bị giao lại làm `INCR` lần nữa, cache bị lạnh không cần thiết: **INCR nguyên tử nhưng không idempotent**.

Generation giúp quản lý **tập khóa được phép đọc**; nó không tự tạo giao dịch nguyên tử giữa các nguồn hoặc giữa tất cả nhóm dữ liệu.

### 7.2. Một event ảnh hưởng nhiều nhóm

Sản phẩm đổi category A → B. Có thể phải tăng generation cho **cả A và B**. Nếu A thành công còn B lỗi, cần retry được B mà không đánh dấu đã xong toàn bộ event. Có thể lưu tiến độ `(eventId, group)`, xử lý lặp an toàn và ACK khi đạt điều kiện. Với Redis Cluster nhiều slot, không mặc định có transaction nguyên tử cho mọi group cùng lúc.

## 8. Cách 4: invalidation theo phụ thuộc và TTL có giới hạn

Nếu các mảnh dữ liệu không cần snapshot chặt nhưng cần độ mới tương đối, có thể dùng **invalidation theo nhóm**:

```text
Khi ProductUpdated(SKU-123):
  evict product detail key
  evict product price view
  evict product availability view
  evict category/search query groups bị ảnh hưởng
```

Thực tế cần giải quyết:

- **Phụ thuộc gián tiếp:** thay đổi giá ảnh hưởng danh sách sort theo giá, facet khoảng giá và tổng hợp khuyến mãi.
- **Nhóm cũ và mới:** đổi category A → B phải ảnh hưởng cả A và B.
- **Nhiều key/instance:** chỉ xóa Redis không làm L1 Caffeine của các JVM khác tự xóa.
- **Sự kiện mất hoặc trễ:** TTL có thể giảm thời gian tồn tại của bản sao cũ, nhưng không bảo đảm ngay sau commit.
- **Request đang nạp:** có thể nạp bản cũ sau khi event đã xóa cache.

TTL cho từng key còn có thể **hết hạn không đồng thời**; một key mới được nạp lại trong khi key khác vẫn còn TTL. Vì vậy, TTL không thay thế snapshot/version khi bắt buộc có invariant xuyên nhiều khóa.

### 8.1. Không quét toàn keyspace cho mỗi thay đổi

Với Redis, tránh dùng `KEYS pattern` trong đường request production để tìm mọi key liên quan. `SCAN` giúp duyệt dần nhưng **không biến quét và xóa thành một transaction nguyên tử**, cũng không tự biết truy vấn nào thực sự phụ thuộc bản ghi bị sửa.

Có thể dùng exact-key invalidation, group generation, reverse dependency index có giới hạn hoặc thay cấu trúc cache. Chọn theo workload và độ chính xác cần đạt.

## 9. Nguồn có thẩm quyền: nơi cần bảo vệ invariant cuối cùng

Giả sử giá và trạng thái bán được cập nhật trong một database hỗ trợ transaction:

```sql
BEGIN;

UPDATE product_offer
SET price = 1090000,
    available = FALSE,
    version = version + 1
WHERE tenant_id = 42
  AND sku = 'SKU-123';

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type
) VALUES (
    'evt-42',
    'PRODUCT_OFFER',
    'SKU-123',
    'OFFER_UPDATED'
);

COMMIT;
```

Ví dụ SQL mang tính minh họa; tên bảng, loại dữ liệu và việc tạo `event_id`/version phải phù hợp hệ thống thật. Nếu SQL cập nhật và outbox nằm trong **cùng transaction**, khi commit thành công chúng có thể cùng được ghi; nếu rollback, không có thay đổi nghiệp vụ bị công bố như đã commit.

Sau commit, publisher đọc outbox và phát sự kiện. Consumer cache có thể nhận trùng hoặc trễ, nên cần idempotency, version và retry. **Transaction database không tự tạo transaction nguyên tử với Redis/Caffeine**.

### 9.1. Đọc snapshot đúng từ database

Nếu nguồn là cùng một database, có thể đọc toàn bộ trường liên quan trong **một truy vấn**:

```sql
SELECT price, available, version
FROM product_offer
WHERE tenant_id = 42 AND sku = 'SKU-123';
```

Nếu dữ liệu nằm ở nhiều bảng, có thể đọc trong một transaction có isolation phù hợp với yêu cầu. Mức isolation và tính nhất quán thực tế tùy database; **đừng mặc định nhiều SELECT ở mặc định READ COMMITTED luôn tạo cùng snapshot**.

Nếu dữ liệu thuộc nhiều dịch vụ độc lập, một transaction của dịch vụ catalog không bao phủ inventory service. Muốn quyết định giao dịch đúng phải dùng giao thức nghiệp vụ phù hợp, chẳng hạn kiểm tra và reserve tồn kho tại hệ thống inventory có thẩm quyền rồi xác nhận tại bước commit.

### 9.2. Đừng cache quyết định giao dịch chỉ dựa trên tổ hợp view

Một response hiển thị `price=1090000, available=true` có thể phục vụ UX theo chính sách stale được công bố. Nhưng lệnh **đặt hàng** phải xác nhận lại điều kiện giá/tồn kho/khuyến mãi ở nguồn theo đúng nghiệp vụ. Cache là lớp tăng tốc, không thay transaction của hệ thống sở hữu dữ liệu.

## 10. Redis: nguyên tử nhiều khóa chỉ trong phạm vi hỗ trợ

Redis xử lý lệnh trên một server theo mô hình nguyên tử ở phạm vi lệnh; có thể dùng `MULTI/EXEC` hoặc Lua script cho nhóm thao tác được hỗ trợ. Nhưng phải phân biệt:

1. **Nguyên tử ở một thao tác Redis**.
2. **Cùng snapshot/version nghiệp vụ**.
3. **Nguyên tử giữa Redis và database nguồn**.

Ba mức này **không tương đương**.

### 10.1. Đọc hai key và nguy cơ nhìn thấy trạng thái trung gian

```text
GET product:SKU-123:price
GET product:SKU-123:available
```

Nếu có writer sửa một key **giữa hai lần GET**, reader có thể nhận hai thế hệ khác nhau. Kể cả nếu writer đã ghi hai key bằng thao tác nguyên tử, **hai lần GET riêng vẫn không phải một snapshot đọc nguyên tử** vì writer có thể commit giữa chúng.

Với các key nằm cùng slot và writer luôn cập nhật đủ nhóm nguyên tử, một lần `MGET` có thể đọc chúng trong một lệnh nguyên tử tại Redis:

```text
MGET product:{tenant-42:SKU-123}:price product:{tenant-42:SKU-123}:available
```

Điều này tránh writer Redis khác chen giữa hai lần GET **trong chính lệnh MGET**, nhưng không sửa được nguồn đã sinh ra hai value sai snapshot hoặc writer không giữ đúng hợp đồng cập nhật.

### 10.2. Cập nhật nhóm atomically trong Redis

Một ví dụ minh họa:

```text
MULTI
SET product:{tenant-42:SKU-123}:price 1090000 EX 300
SET product:{tenant-42:SKU-123}:available false EX 300
SET product:{tenant-42:SKU-123}:version 11 EX 300
EXEC
```

Với Redis Cluster, các key trong một lệnh/giao dịch nhiều khóa phải nằm **cùng hash slot**. Hash tag trong ví dụ định tuyến ba key vào cùng slot; không tự tạo đồng bộ trên các key ở slot khác hoặc trên nhiều cluster.

**Lưu ý:** `MULTI/EXEC` bảo vệ việc thực thi chuỗi lệnh trong một server/slot trước sự xen kẽ từ client khác, nhưng không phải cơ chế rollback đầy đủ như transaction database: lỗi thực thi một lệnh không nhất thiết hoàn tác mọi lệnh đã chạy. Cần validate đầu vào và xử lý lỗi cẩn thận.

Một reader dùng **hai GET riêng** vẫn có thể đọc xuyên ranh giới transaction: lấy `price` trước khi `EXEC` và `available` sau `EXEC`. Vì vậy, nếu yêu cầu đọc nhất quán, phải **định nghĩa cả cách đọc**, ví dụ một `MGET` phù hợp hoặc đọc snapshot bất biến.

### 10.3. Kỹ thuật versioned snapshot an toàn hơn cập nhật rời rạc

Một phương án là:

```text
product:{tenant-42:SKU-123}:snapshot:s10 = <aggregate JSON S10>
product:{tenant-42:SKU-123}:snapshot:s11 = <aggregate JSON S11>
product:{tenant-42:SKU-123}:active = 11
```

Đầu tiên ghi toàn bộ snapshot S11; sau khi thành công mới publish pointer. Reader chọn một snapshot version rồi đọc **một value nguyên vẹn** thay vì trộn các fragment. Nếu snapshot thiếu hoặc hết TTL, trả miss và nạp lại theo quy tắc, **không âm thầm ghép phần còn lại của S10**.

Khi nhiều writer cùng publish, cần **compare-and-set/version fence nguyên tử** cho pointer. Không dùng `SET active 10` từ một writer chậm để ghi lùi pointer sau khi đã publish 11. Nếu metadata pointer mất, phải khôi phục từ nguồn có thẩm quyền.

### 10.4. Giới hạn của Redis Cluster và clock

- Multi-key transaction/Lua cần xét **hash slot**; không giả định nguyên tử xuyên shard.
- Gom quá nhiều nhóm vào một hash tag tạo **hot slot**, phân phối tải kém.
- TTL độc lập có thể khiến fragment của cùng snapshot hết hạn ở những thời điểm khác nhau; reader phải xử lý miss.
- Redis replication/failover, persistence và cache eviction có thể làm mất metadata điều khiển nếu thiết kế không bảo vệ đúng mức.
- Một script cập nhật nguyên tử trong Redis **không chứng minh database đã commit** hoặc index tìm kiếm đã đồng bộ.

## 11. Caffeine: cập nhật một value nguyên tử, không có transaction đa instance

Caffeine phù hợp với cache cục bộ JVM. Nếu cần snapshot nhất quán của một sản phẩm, một lựa chọn thực tế là lưu **một object bất biến**:

```java
import java.math.BigDecimal;

public record ProductSnapshot(
        String sku,
        long sourceVersion,
        BigDecimal price,
        boolean available
) {}
```

Ví dụ cache:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> snapshotCache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .build();

ProductSnapshot current = snapshotCache.get(
        "tenant-42:SKU-123",
        key -> repository.loadConsistentSnapshot(
                "42", "SKU-123"));
```

`repository.loadConsistentSnapshot(...)` là API nghiệp vụ giả định, **phải** trả về snapshot và `sourceVersion` tương ứng từ nguồn. Caffeine giúp chỉ một mapping computation cho cùng key trên **cache object** trong trường hợp nạp thông qua `get(key, mappingFunction)`, nhưng không ngăn cùng key được nạp đồng thời trên các JVM khác.

Nếu ứng dụng thực sự dùng nhiều cache:

```text
detailCache.getIfPresent(key)
priceCache.getIfPresent(key)
stockCache.getIfPresent(key)
```

thì ba lần đọc độc lập **không được Caffeine bảo đảm là một snapshot**. Dù từng cache thread-safe, khả năng thread-safe của **mỗi cache object** khác với tính nguyên tử xuyên ba cache.

Khi phải xử lý update tại nhiều instance, cần event invalidation, version/generation hoặc dùng chung một snapshot tại L2. Caffeine không tự phát invalidation cho instance khác.

### 11.1. Từ kết quả nguồn đến cache: chống ghi lùi

Giả sử request A nạp `S10` chậm, request B nạp `S11` và ghi vào cache trước A. Nếu sau đó A ghi `S10`, cache đi lùi.

Với `sourceVersion` tăng đơn điệu trong cùng aggregate, có thể dùng cập nhật có điều kiện:

```java
static void putIfNewer(
        Cache<String, ProductSnapshot> cache,
        String key,
        ProductSnapshot candidate) {

    cache.asMap().compute(key, (ignored, existing) -> {
        if (existing == null
                || candidate.sourceVersion()
                   > existing.sourceVersion()) {
            return candidate;
        }
        return existing;
    });
}
```

Đoạn này bảo vệ thao tác ghi **trong một cache object Caffeine**, không bảo vệ các JVM khác, các cache khác hay trường hợp entity bị xóa mà cache đã mất dấu version xóa. Với DELETE/RESTORE và race sau eviction, có thể cần tombstone, generation hoặc xác minh lại nguồn.

## 12. Spring Cache: cấu hình method cache không tự tạo snapshot xuyên key

Với Spring Cache, bạn có thể cache **một response tổng hợp** theo key:

```java
@Cacheable(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProductSnapshot(
        String tenantId, String sku) {
    return repository.loadConsistentSnapshot(tenantId, sku);
}
```

Khi thiết kế thực tế, cần mở rộng key/prefix để phân biệt application, environment, tenant, locale và quyền nếu chúng ảnh hưởng kết quả. `@Cacheable` quản lý lookup/ghi cache theo cấu hình, nhưng **không làm repository.loadConsistentSnapshot trở nên nhất quán** nếu phương thức đó đọc từ nhiều nguồn thiếu snapshot chung.

Nếu thay đổi nguồn phải làm mất hiệu lực entry:

```java
@CacheEvict(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku"
)
public void evictProductSnapshot(
        String tenantId, String sku) {
    // Thao tác eviction theo CacheManager/provider.
}
```

Các giới hạn:

- `@CacheEvict` là thao tác cache, **không tự đồng bộ atomically với transaction database**.
- Nếu dùng cache name riêng cho `price`, `stock` và `detail`, nhiều annotation xóa cùng lúc **không tự tạo transaction đa key**.
- Với Spring proxy mặc định, self-invocation có thể không chạy interceptor cache; cần kiểm thử cách gọi thực tế.
- Nếu sử dụng CaffeineCacheManager, cache chỉ trong instance; RedisCacheManager sử dụng Redis chia sẻ nhưng vẫn chịu giới hạn consistency của source và Redis.
- `@TransactionalEventListener(phase = AFTER_COMMIT)` hỗ trợ xử lý sau commit trong tiến trình, **không thay thế transactional outbox** nếu yêu cầu không mất event khi crash.

Cần một lớp dịch vụ nghiệp vụ xác định aggregate/snapshot, version, invalidation group và fallback, thay vì kỳ vọng annotation suy ra các invariant liên quan.

## 13. Xử lý cập nhật, sự kiện và lỗi một phần

Một luồng thường gặp:

```mermaid
flowchart TD
    A[Nhận lệnh thay đổi aggregate] --> B[Transaction nguồn cập nhật dữ liệu và outbox]
    B --> C{Commit thành công?}
    C -->|Không| D[Rollback; không công bố version mới]
    C -->|Có| E[Outbox publisher phát AggregateChanged]
    E --> F[Consumer kiểm tra eventId và sourceVersion]
    F --> G[Invalidate group hoặc publish snapshot mới]
    G --> H[Thông báo L1 và điều khiển generation]
    H --> I[ACK theo mức hoàn tất đã cam kết]
```

**Transactional outbox** ghi thay đổi nghiệp vụ và bản ghi sự kiện trong cùng transaction nguồn, giảm cửa sổ “commit thành công nhưng không phát event”. Publisher và consumer vẫn có thể gửi/nhận trùng; cần xử lý idempotent và retry.

### 13.1. Điều gì xảy ra khi chỉ một phần invalidation thành công?

Giả sử sự kiện đổi category A → B phải evict:

- Product detail.
- Danh sách category A.
- Danh sách category B.
- Query tổng hợp count/facet.

Nếu xóa detail và A thành công nhưng B lỗi, không được ACK với ngữ nghĩa **“đã xử lý toàn bộ event”**. Có thể lưu trạng thái `(eventId, group)`, retry đúng phần chưa xong hoặc tăng generation của một nhóm rộng hơn khi phù hợp.

### 13.2. Lặp, sai thứ tự và stale refill

- **Lặp:** cùng `eventId` có thể tới hai lần; xóa lặp đôi khi chỉ gây miss nhưng tăng generation lặp sẽ làm cache lạnh.
- **Sai thứ tự:** phiên bản mới tới trước phiên bản cũ. Không ghi payload cũ đè payload mới.
- **Bỏ sự kiện trung gian:** nếu một item chuyển A → B rồi B → C, chỉ xử lý event B → C và bỏ event A → B có thể làm **group A không được invalidation**.
- **Stale refill:** request nạp kết quả cũ sau invalidation; dùng versioned key/fence hoặc cách đọc có điều kiện khi cần.
- **Delete:** một yêu cầu đọc cũ không được tạo lại bản ghi đã xóa khi hợp đồng không cho phép; cân nhắc tombstone/version xóa.

Cần phân biệt **bỏ qua event cũ an toàn đối với cache chi tiết** với **bỏ qua event cũ của danh sách/filter**. Với danh sách, event cũ có thể chứa một thay đổi nhóm mà event mới không bao phủ.

### 13.3. Cache stampede sau invalidation theo nhóm

Khi thay đổi một sản phẩm làm hàng nghìn query-key mất hiệu lực, nhiều request đồng thời miss có thể đẩy tải lớn xuống database/search index. Các biện pháp:

- Single-flight theo key trong phạm vi điều phối phù hợp.
- Giới hạn số lượng refresh/nạp đồng thời, backpressure và timeout.
- TTL jitter không vượt ngân sách độ mới.
- Làm ấm có chọn lọc hot query/aggregate sau publish snapshot, nếu có lợi ích được đo.
- Tránh invalidation rộng hơn cần thiết nhưng không hy sinh tính đúng đắn.

## 14. Chiến lược khi dữ liệu nằm ở nhiều dịch vụ

Không phải lúc nào có thể có một `aggregateVersion` cho catalog, pricing và inventory. Mỗi dịch vụ có quyền sở hữu, lịch cập nhật và transaction riêng.

Một API tổng hợp có thể ghi nhận:

```json
{
  "product": {
    "source": "catalog",
    "version": 42
  },
  "price": {
    "source": "pricing",
    "version": 15
  },
  "availability": {
    "source": "inventory",
    "version": 108
  }
}
```

Có thể giữ phiên bản từng phần để **truy vết**, và thỏa thuận:

- Bản hiển thị có thể nhận giá/tồn kho chậm một khoảng xác định.
- Khi xác nhận giao dịch, API phải kiểm tra và cam kết tại những dịch vụ có thẩm quyền theo giao thức nghiệp vụ.
- Nếu cần một ảnh chụp toàn hệ thống, phải có cơ chế snapshot/phiên bản toàn cục được các nguồn hỗ trợ; không tự lấy thời gian tường (*wall-clock*) của từng dịch vụ làm bằng chứng cùng một snapshot.
- Nếu không thể có snapshot chung, trả trạng thái rõ như `ESTIMATED`, `PENDING` hoặc `NEEDS_REVALIDATION` khi hợp đồng cho phép, thay vì hứa nhất quán mạnh.

Một version vector chỉ giúp biết **đã sử dụng những phiên bản nào**. Nó không tự tạo atomic commit, distributed transaction hay read-your-writes.

## 15. Chọn giải pháp theo yêu cầu và chi phí

| Bối cảnh | Phương án nên thử | Đánh đổi/chú ý |
| --- | --- | --- |
| Nhiều trường nhỏ, luôn được đọc cùng nhau | **Một aggregate cache key** | Ghi/nạp cả value khi một trường đổi |
| Nhiều fragment lớn phải truy cập riêng, có snapshotId chung | **Versioned immutable fragments + pointer** | Điều khiển publish, giữ version cũ, xử lý thiếu fragment |
| Nhiều query list/search bị ảnh hưởng cùng nhóm | **Generation theo group** + TTL | Metadata generation, old-key bytes, cold miss |
| Ít key phụ thuộc, xác định chính xác | **Evict theo group/exact keys** | Partial failure, stale refill, đa instance |
| Dữ liệu chỉ cần độ mới có giới hạn | **TTL + event invalidation/revalidation** | Chấp nhận cửa sổ stale được công bố |
| Dữ liệu từ nhiều nguồn độc lập | **Version từng nguồn + hợp đồng composition** | Không tự có snapshot nguyên tử toàn hệ thống |
| Quyết định giao dịch nghiêm ngặt | **Đọc/commit tại nguồn có thẩm quyền** | Có thể tăng độ trễ, không dùng cache thay logic nhất quán |

### 15.1. Checklist trước khi triển khai

1. Xác định **invariant nghiệp vụ** và độ cũ tối đa được phép cho từng endpoint.
2. Liệt kê **tất cả key/tầng cache** tham gia tạo response, nguồn dữ liệu tương ứng.
3. Chọn phạm vi **version chung** nếu có; nếu không, không ép số version độc lập thành một.
4. Chọn **đơn vị publish**: một entry, một snapshot hay generation.
5. Xác định đọc theo **một snapshot** bằng cách nào; không chỉ thiết kế đường ghi nguyên tử.
6. Định nghĩa hành vi khi **cache miss, fragment thiếu, TTL hết hoặc Redis lỗi**.
7. Xác định **eventId, retry, idempotency, dedup và ACK** cho invalidation.
8. Kiểm thử cập nhật ngược thứ tự, request chậm ghi lại, DELETE/RESTORE và nhiều instance.
9. Đặt hạn mức RAM/TTL cho fragment cũ, key generation cũ và metadata điều khiển.
10. Đo giảm origin QPS/latency **cùng với tính đúng đắn**, không chỉ cache hit ratio.

## 16. Kiểm thử lỗi nhất quán giữa nhiều khóa

### 16.1. Ma trận tình huống

| Tình huống | Điều kiện cần xác minh |
| --- | --- |
| Giá mới đến trước availability mới | Không trả tổ hợp vi phạm invariant nếu hợp đồng yêu cầu snapshot |
| Hai fragment cùng version nhưng lấy từ snapshot nguồn khác nhau | Không gắn nhãn sai; dữ liệu và version phải lấy cùng snapshot |
| Reader đọc pointer S10 ngay trước publish S11 | Trả S10 nhất quán hoặc thử lại theo chính sách, không trộn S10/S11 |
| Fragment của S10 hết TTL giữa chừng | Cache miss/retry, không ghép nhầm từ S11 |
| Writer S10 trả về sau khi S11 được publish | Pointer không đi lùi |
| Redis cập nhật nhiều key nhưng reader dùng GET riêng | Phát hiện nguy cơ đọc xuyên transaction; thay bằng hợp đồng đọc nhất quán |
| Các key nằm khác hash slot Redis Cluster | Không khẳng định multi-key atomicity không được hỗ trợ |
| Event invalidation tới trễ hoặc trùng | Không ghi payload cũ, không tăng generation quá nhiều |
| Consumer xóa L2 nhưng L1 còn bản cũ | Có cơ chế thông báo/version/TTL phù hợp SLA |
| Thay đổi category A → B → C, event sai thứ tự | Group A không bị bỏ sót invalidation |
| Cache đầy và eviction một fragment | Ghép response phải phát hiện thiếu fragment |
| Database/search index trả bản cũ | TTL/version cache không được coi là đã làm nguồn trở nên đúng |
| Nguồn đang cập nhật đồng thời | Đường commit/ra quyết định ở nguồn giữ invariant |
| Service phân tán mất kết nối | Fallback hoặc lỗi an toàn; không giả vờ có snapshot mạnh |

### 16.2. Chỉ số nên theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| **Composite consistency violation rate** | Tỷ lệ response có các phần không đáp ứng invariant/version |
| **Snapshot mismatch/retry rate** | Số lần reader phát hiện các fragment không cùng snapshot |
| **Stale served / freshness lag** | Mức dữ liệu cũ theo đối chứng đáng tin từ nguồn |
| **Cache hit ratio theo domain/tầng** | Lợi ích cache mà không trộn với kết quả composite lỗi |
| **Origin QPS và reload rate** | Tải nguồn do miss, refresh, retry mismatch hoặc invalidation |
| **p50/p95/p99 response latency** | Giá phải trả cho đồng bộ và kiểm chứng |
| **Generation / pointer regression count** | Dấu hiệu metadata điều khiển đi lùi |
| **Outbox/event backlog & invalidation lag** | Tốc độ truyền thay đổi tới reader |
| **Old snapshot count/bytes** | Dung lượng bị chiếm bởi fragment/version cũ |
| **Partial invalidation failures** | Group/key còn chưa được vô hiệu hóa sau sự kiện |
| **Stampede/duplicate loads** | Có nhiều request cùng tải khi một nhóm bị thay thế không |

**Đừng tạo metric label theo từng userId, eventId hay cache key**: cardinality quá cao. Có thể log/trace an toàn theo ID được lấy mẫu, còn metric tổng hợp theo domain, môi trường, loại cache và tình trạng.

### 16.3. Thử nghiệm có đối chứng

Dùng cùng một workload, so sánh:

- **Thiết kế A:** cache riêng `price` và `availability`, đọc bằng hai lần lookup độc lập.
- **Thiết kế B:** một `ProductSnapshot` có version, tải từ một snapshot nguồn.
- **Thiết kế C:** fragment có snapshotId và con trỏ publish có điều kiện.

Thực hiện các lần ghi đồng thời và cố ý chèn độ trễ giữa các thao tác; đo tỷ lệ response sai invariant, origin QPS, bộ nhớ, p95/p99 và số lần retry. Một phương án “hit nhiều hơn” nhưng trả kết quả ghép sai không phải tối ưu thành công.

## 17. Bài tập tình huống

Một dịch vụ đặt vé hiển thị thông tin chuyến:

```text
trip:42:detail       -> {name: "Chuyến A", version: 7}
trip:42:fare         -> {amount: 350000, version: 7}
trip:42:seat-status  -> {open: true, version: 7}
```

Một transaction nguồn cập nhật đồng thời giá lên **420.000 VND** và trạng thái còn ghế thành **false**, phát hành **aggregateVersion=8**. Để tăng tốc, ứng dụng đang lưu ba key độc lập trong Redis, có Caffeine L1 tại mỗi instance.

**Câu hỏi:**

1. Nếu `fare=version 8` nhưng `seat-status=version 7`, loại sai lệch nào có thể xảy ra?
2. Khi tất cả key có TTL còn 2 phút, điều đó có chứng minh một response ghép từ các key là đúng không?
3. Nếu yêu cầu **chỉ hiển thị** có thể stale 30 giây, giải pháp nào đơn giản để giảm sai lệch? Nếu yêu cầu **xác nhận mua vé**, kiểm tra nên nằm ở đâu?
4. Nếu API luôn cần cả ba phần cùng nhau, tại sao một cache entry chứa `TripSnapshot` có thể đơn giản hơn ba key riêng?
5. Nếu bắt buộc ba fragment, hãy mô tả trình tự ghi `:s8` và cập nhật `active-snapshot`.
6. Một request đã chọn snapshot 7 nhưng fragment `seat-status:s7` bị eviction. Có nên ghép với `seat-status:s8` cho đủ dữ liệu không?
7. Nếu writer S7 chậm tới sau writer S8, phải ngăn trạng thái `active` bị đưa từ 8 về 7 bằng cách nào?
8. Redis transaction ghi ba key có giúp hai lần `GET` độc lập luôn nhìn thấy cùng version không?
9. Nếu ba key nằm ở hai hash slot khác nhau trong Redis Cluster, có thể mặc định dùng một `MULTI/EXEC` hoặc script nhiều khóa để cập nhật nguyên tử không?
10. Nếu Redis L2 đã publish snapshot 8 nhưng một instance Caffeine vẫn trả snapshot 7, cần thêm cơ chế gì?
11. Với hệ thống gồm catalog, pricing và inventory độc lập, việc có bộ version `(42, 15, 108)` có bảo đảm snapshot toàn hệ thống không?
12. Những metric nào chứng minh thiết kế mới vừa giữ được invariant vừa không làm origin QPS và p99 tăng quá mức?

**Gợi ý đối chiếu:**

- Đây là **read skew/fractured read**, có thể ghép giá mới với trạng thái cũ.
- Không. TTL không kiểm tra quan hệ giữa các entry hoặc trạng thái nguồn.
- Với UI, có thể dùng aggregate snapshot/version, TTL và invalidation theo sự kiện; khi xác nhận mua vé, phải kiểm tra/commit điều kiện tại nguồn có thẩm quyền.
- Một entry cho phép đọc/ghi value tổng hợp theo một key; vẫn phải bảo đảm snapshot được **tạo đúng từ nguồn**.
- Ghi đủ các mảnh `:s8` từ cùng snapshot, xác nhận đã sẵn sàng, rồi **publish pointer 8 có điều kiện**; không publish trước khi mảnh còn thiếu.
- Không. Phải retry/đọc lại nguồn theo hợp đồng; trộn S7/S8 làm mất snapshot consistency.
- Dùng version tăng đơn điệu và so/ghi pointer **nguyên tử**, có cơ chế khôi phục nếu pointer bị mất.
- Không. Hai lệnh GET vẫn có thể chạy hai bên ranh giới transaction của writer.
- Không. Multi-key trong Redis Cluster chịu ràng buộc hash slot; cần thiết kế cùng slot, hoặc đổi mô hình lưu/điều phối.
- Cần broadcast invalidation, generation/phiên bản L1, TTL phù hợp hoặc phối hợp đọc snapshot ở L2.
- Không. Đây là ba version thuộc ba nguồn khác nhau, cần hợp đồng consistency/giao dịch riêng.
- Đo composite consistency violations, snapshot mismatch, stale served, origin QPS, p95/p99, cache hit, old snapshot bytes và invalidation lag.

## Ghi nhớ

**Nhất quán giữa nhiều khóa không tự xuất hiện khi từng key đều có TTL, version và thao tác ghi thành công.** Hãy xác định invariant nghiệp vụ và ranh giới snapshot trước; nếu dữ liệu được đọc như một đơn vị, thường nên cache **một aggregate value**. Khi cần nhiều key, có thể dùng **fragment bất biến gắn snapshotId và con trỏ publish có điều kiện**, hoặc **generation** để reader không dùng lại thế hệ cũ. Invalidation theo nhóm và TTL hữu ích nhưng không thay snapshot; cập nhật nguyên tử ở Redis không đồng nghĩa transaction của nguồn, đặc biệt trong Redis Cluster hay hệ thống nhiều dịch vụ. Caffeine và Spring Cache giúp quản lý bản sao, không tự bảo đảm nhất quán đa instance và đa nguồn. Cuối cùng, xác minh bằng **tình huống race, lỗi partial, độ cũ, bộ nhớ, latency và tải nguồn**, đồng thời giữ các quyết định nghiệp vụ quan trọng tại nguồn có thẩm quyền.
