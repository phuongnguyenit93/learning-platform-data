# Tính nhất quán khi một yêu cầu đi qua nhiều phiên bản cache

## 1. Bài toán: cùng một yêu cầu, nhiều phiên bản dữ liệu

Trong hệ thống có **cache nhiều tầng** (*multilevel caching*), một yêu cầu có thể đi qua cache cục bộ trong JVM (**L1 Caffeine**), cache phân tán dùng chung (**L2 Redis**) rồi mới đến database. Khi hệ thống có nhiều replica, request tiếp theo của cùng người dùng cũng có thể được xử lý bởi một JVM khác, nơi L1 vẫn giữ giá trị cũ.

Giả sử một sản phẩm vừa được cập nhật từ phiên bản dữ liệu `41` lên `42`:

```text
Database (nguồn sự thật)       product:42 -> revision 42
Redis L2                       product:42 -> revision 42
App A / Caffeine L1            product:42 -> revision 41
App B / Caffeine L1            product:42 -> revision 42
```

Nếu request đầu tiên được App B phục vụ và thấy `revision 42`, nhưng request kế tiếp được App A phục vụ và nhận `revision 41`, người dùng đã **đọc lùi phiên bản** (*read regression*). Nếu một request gọi nhiều service hoặc tải nhiều phần của một trang, nó còn có thể ghép các giá trị của những phiên bản khác nhau vào cùng kết quả.

Vấn đề không dừng ở TTL: L1 của App A có thể chưa hết hạn, Redis đã mới hơn, một event invalidation đến muộn hoặc một loader cũ có thể ghi `revision 41` trở lại sau khi giá trị mới đã được công bố.

Bài này thuộc chương **Cache nhiều tầng** của module **DATA_CACHING**. Mục tiêu là giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng, với các công nghệ Caffeine, Redis và Spring Cache. Trọng tâm là **hợp đồng nhất quán khi một yêu cầu đi qua những tầng, replica và thế hệ cache không đồng bộ phiên bản**.

Sau bài học, bạn cần:

1. Phân biệt phiên bản **dữ liệu**, phiên bản **định dạng/schema** và **generation/epoch** của cache.
2. Mô tả chính xác trường hợp L1 trả cũ hơn L2, replica A trả cũ hơn replica B, và kết quả nhiều khóa bị trộn các phiên bản.
3. Thiết kế **version envelope**, ngưỡng phiên bản tối thiểu và quy tắc ưu tiên giá trị để tránh đọc lùi trong phạm vi cam kết.
4. Nhận diện stale fill, event đến sai thứ tự và giới hạn của việc xóa cache, TTL, versioned key.
5. Triển khai ý tưởng với Caffeine, Redis, Spring Cache, rồi đo và kiểm thử tính nhất quán thực tế.

## 2. Có những loại “phiên bản cache” nào?

Trước khi nói về phiên bản, cần xác định **phiên bản của cái gì**. Ba khái niệm sau thường xuất hiện cùng lúc nhưng **không thay thế cho nhau**.

| Loại | Ví dụ | Ý nghĩa | Không tự bảo đảm |
| --- | --- | --- | --- |
| **Data revision** | `product:42 revision=42` | Bản dữ liệu cụ thể được cập nhật lần thứ mấy theo nguồn có thẩm quyền | Giá trị có cùng revision nhưng khác schema có đọc được hay không |
| **Schema/format version** | `product-view:v2` | Hợp đồng định dạng và cách diễn giải giá trị cache | Giá trị v2 là dữ liệu kinh doanh mới nhất |
| **Cache generation/epoch** | `product-view:g17` | Thế hệ khóa/vùng còn được phép đọc sau một lần cutover hoặc invalidation | Loader có chắc đã đọc bản database mới nhất hay không |

**Data revision** thường được tăng trong cùng transaction ghi dữ liệu nguồn, theo phạm vi một bản ghi hoặc đối tượng nghiệp vụ. Nếu hai sản phẩm có `revision=42`, không nên suy rằng chúng là một **snapshot toàn database tại thời điểm 42** trừ khi hệ thống thật sự cấp một mốc commit toàn cục.

**Schema version** giúp ngăn một ứng dụng cũ giải mã nhầm dữ liệu do ứng dụng mới ghi. Ví dụ `ProductViewV1` và `ProductViewV2` có thể khác tên field hoặc cách tính giá.

**Generation** thường được thay đổi khi cần vô hiệu hóa cả vùng, phát hành một tập dữ liệu dẫn xuất mới hoặc chuyển namespace. Một giá trị có thể thuộc `generation 17` nhưng vẫn chứa bản ghi nguồn cũ nếu loader đọc replica database bị lag. Ngược lại, tăng `dataRevision` không tự động cập nhật generation ở mọi instance.

### Ví dụ một cache envelope

```json
{
  "schemaVersion": 2,
  "generation": 17,
  "dataRevision": 42,
  "loadedAt": "2026-12-05T09:00:00Z",
  "payload": {
    "sku": "SKU-42",
    "priceVnd": 1690000
  }
}
```

Đây là cấu trúc **minh họa**. Những field cần thiết tùy hệ thống. `loadedAt` hữu ích để quan sát tuổi bản cache nhưng **timestamp từ đồng hồ các node khác nhau không nên được xem là data revision đáng tin cậy**. Nếu cần thứ tự cập nhật, nên dùng version do nguồn có thẩm quyền cấp.

## 3. Một đường đọc L1 → L2 → nguồn dữ liệu

Trong kiến trúc hai tầng:

```mermaid
flowchart LR
    U["Người dùng"] --> LB["Load balancer"]
    LB --> A["App A"]
    LB --> B["App B"]
    A --> L1A["L1 A: Caffeine"]
    B --> L1B["L1 B: Caffeine"]
    L1A --> R["L2: Redis"]
    L1B --> R
    R --> DB["Database / nguồn dữ liệu"]
    W["Writer"] --> DB
    W -. "Invalidation / revision event" .-> R
    W -. "Thông báo tới replica" .-> A
    W -. "Thông báo tới replica" .-> B
```

Thứ tự đọc thường là:

1. **L1 hit hợp lệ:** trả nhanh, không truy cập Redis.
2. **L1 miss hoặc không đáp ứng yêu cầu phiên bản:** tra Redis L2.
3. **L2 hit hợp lệ:** đưa giá trị về L1 (nếu đáp ứng chính sách) rồi trả.
4. **Cả hai tầng không có giá trị đạt yêu cầu:** đọc nguồn, sau đó publish kết quả phù hợp.

Điều quan trọng nằm trong chữ **“hợp lệ”**: một mục **chưa hết TTL** vẫn có thể không đủ mới cho request vừa thấy một revision lớn hơn; một mục **có key đúng** vẫn có thể thuộc generation cũ; một value **tải thành công** vẫn có thể không tương thích schema.

### Khi nào phải đi tiếp dù L1 hit?

Giả sử yêu cầu có `minRequiredRevision=42`:

| L1 | L2 | Xử lý hợp lý |
| --- | --- | --- |
| `revision 42` | Không cần kiểm tra | Có thể dùng L1 nếu schema/generation đúng |
| `revision 41` | `revision 42` | Bỏ qua L1, lấy từ L2 và có thể sửa L1 |
| `revision 41` | `revision 41` | Không được trả từ cache nếu cam kết phiên bản tối thiểu 42; cần tìm nguồn phù hợp |
| Không có | `revision 43` | Dùng 43 nếu thuộc đúng schema/generation và quy tắc nghiệp vụ cho phép |
| `revision 42` nhưng schema v1 | `revision 42` schema v2 | Ứng dụng v2 không được giải mã nhầm v1; đọc đúng vùng/namespace v2 |
| `revision 42` generation 16 | `revision 42` generation 17 | Nếu active generation là 17, không được coi mục generation 16 là hợp lệ |

Một lần L1 hit chỉ nói **có mục được tra ra**, chưa nói mục đó đáp ứng yêu cầu nhất quán.

## 4. Các kiểu nhất quán cần phân biệt

Không phải dịch vụ nào cũng đòi cùng một mức bảo đảm.

| Hợp đồng | Kỳ vọng | Cách kiểm soát thường cần |
| --- | --- | --- |
| **Eventual consistency** | Các tầng có thể tạm khác nhau, cuối cùng hội tụ | TTL, event invalidation có retry, theo dõi độ cũ |
| **Bounded staleness** | Dữ liệu không được cũ hơn một giới hạn xác định | Mốc thời gian/version tin cậy, kiểm tra trước khi trả |
| **Read-your-writes** | Người dùng vừa ghi phiên bản 42 không được đọc lại 41 trong phạm vi cam kết | Truyền version tối thiểu hoặc đọc nguồn có bảo đảm thích hợp |
| **Monotonic reads** | Sau khi client đã thấy 42, các lần đọc sau không lùi về 41 | Session/request version watermark, các tầng kiểm tra ngưỡng |
| **Snapshot/coherent multi-key read** | Một tập giá trị phải thuộc cùng một trạng thái logic nhất quán | Snapshot ID, revision toàn cục, dữ liệu tổng hợp versioned hoặc transaction nguồn phù hợp |
| **Strong/linearizable read** | Sau mốc cập nhật hoàn thành, mọi lần đọc mới phải thấy trạng thái theo thứ tự mạnh | Giao thức đọc/ghi có thẩm quyền; cache-aside + TTL thường không đủ |

**Monotonic read không đồng nghĩa luôn đọc bản mới nhất.** Nếu client đã thấy revision 42, hệ thống có thể trả 42 trong khi nguồn đã có 43 nếu hợp đồng chỉ yêu cầu **không lùi**. Nếu nghiệp vụ cần revision 43 ngay lập tức sau commit, một ngưỡng nhận từ client có thể vẫn chưa biết 43.

**Read-your-writes** cũng phải có phạm vi: cùng request, cùng phiên người dùng, sau một transaction hay xuyên nhiều thiết bị? Nếu server chỉ giữ `lastSeenRevision` trong RAM của App A mà người dùng chuyển sang App B, bảo đảm ấy có thể biến mất.

## 5. Tình huống 1: người dùng đọc lùi khi chuyển replica

```mermaid
sequenceDiagram
    participant U as User
    participant B as App B / L1 B
    participant A as App A / L1 A
    participant R as Redis L2
    U->>B: GET product:42
    B-->>U: revision 42
    Note over U: Người dùng đã quan sát revision 42
    U->>A: GET product:42 (request kế tiếp)
    Note over A: L1 A giữ revision 41
    A-->>U: revision 41 nếu không có version guard
    Note over U: Read regression!
    U->>A: GET với minRevision=42
    A->>R: L1=41, tra L2
    R-->>A: revision 42
    A-->>U: revision 42
```

Để giữ **monotonic reads** trong ví dụ này, client/gateway hoặc tầng phiên có thể chuyển **lastSeenRevision=42** vào request sau. App A cần từ chối các giá trị nhỏ hơn 42 ở cả L1 và L2.

Nếu toàn bộ hệ thống không có cơ chế truyền ngưỡng phiên bản, App A chỉ biết L1 có revision 41; nó không thể tự biết người dùng vừa nhận revision 42 ở App B. Một cơ chế phát event để cập nhật cache A **giảm xác suất lỗi** nhưng chưa tự cung cấp read-your-writes ngay tức thì khi event bị chậm.

### Watermark theo khóa, không trộn tùy tiện

Nếu revision tăng **theo từng sản phẩm**, dùng:

```text
lastSeenRevision["product:SKU-42"] = 42
lastSeenRevision["product:SKU-99"] = 7
```

Không tự lấy `max(42, 7)` thành một ngưỡng revision chung cho mọi sản phẩm. Một watermark toàn cục chỉ có ý nghĩa khi nguồn định nghĩa rõ **global commit position** hoặc snapshot/order toàn cục.

Trong hệ thống nhiều request nối tiếp, có thể truyền watermark có kiểm soát qua session token, request context hoặc kho phiên dùng chung. Phải cân nhắc kích thước token, thông tin nhạy cảm, khả năng giả mạo và giới hạn số khóa được theo dõi.

## 6. Tình huống 2: một request đọc nhiều khóa ở những phiên bản khác nhau

Giả sử trang thanh toán cần:

- Giá sản phẩm `price:SKU-42`.
- Khuyến mãi `promotion:CAMPAIGN-7`.
- Thuế `tax:VN`.

Một request có thể lấy giá từ L1 cũ, khuyến mãi từ Redis mới và thuế từ database. **Mỗi giá trị tự có dataRevision lớn nhất của chính nó** vẫn chưa bảo đảm các giá trị **cùng thuộc một snapshot nghiệp vụ**.

Ví dụ:

```text
Snapshot kinh doanh S100:
  price = 1.590.000
  discount = 10%
  taxRule = A

Snapshot kinh doanh S101:
  price = 1.690.000
  discount = 15%
  taxRule = B

Một request ghép:
  price từ S100
  discount từ S101
  taxRule từ S100

=> Không thể khẳng định kết quả giống một snapshot đã công bố.
```

### Version từng khóa không tạo snapshot toàn cục

Hai khóa có `revision 42` và `revision 17` không nhất thiết mô tả một thời điểm chung. Muốn **coherent multi-key read**, có thể cần một trong các cách:

1. Tạo **một giá trị tổng hợp** đã được tính/commit nhất quán cho nghiệp vụ, rồi cache cả bundle dưới một revision chung.
2. Dùng **snapshot ID/generation toàn vùng**: mọi thành phần gắn với một snapshot đã hoàn tất và chỉ công bố generation mới khi toàn bộ thành phần cần thiết sẵn sàng.
3. Đọc tại nguồn bằng transaction/snapshot phù hợp nếu quy tắc nhất quán quá mạnh để ghép an toàn bằng cache.
4. Đối với giao dịch quan trọng, dùng cache như dữ liệu tham khảo rồi **xác thực lại kết quả tại nguồn có thẩm quyền** trước khi commit nghiệp vụ.

**Không nên gán ngẫu nhiên một số version giống nhau cho nhiều khóa rồi suy rằng dữ liệu có tính nguyên tử.** Tính nhất quán snapshot phải được tạo từ quy trình xuất bản dữ liệu.

## 7. Tình huống 3: rolling deploy làm hai phiên bản schema cùng hoạt động

Khi rolling deploy, App A có thể còn chạy bản cũ (*reader v1*), App B đã chạy bản mới (*reader v2*). Nếu cả hai dùng cùng khóa Redis như `productDetails::SKU-42`, một bên có thể ghi dữ liệu không tương thích cách giải mã của bên kia.

| App v1 | App v2 | Rủi ro nếu dùng chung namespace |
| --- | --- | --- |
| Chờ field `price` | Ghi field `priceVnd` | v1 giải mã lỗi hoặc hiểu thiếu field |
| Giá dạng số nguyên | Giá dạng cấu trúc tiền tệ | Đọc sai kiểu / sai đơn vị |
| Bản dữ liệu tính theo quy tắc cũ | Quy tắc tính mới | Dữ liệu được đọc nhưng sai nghĩa |

Một cách đơn giản là **versioned namespace**:

```text
productDetails:schema-v1:SKU-42
productDetails:schema-v2:SKU-42
```

Khi ấy:

- App v1 chỉ đọc/ghi vùng `schema-v1`.
- App v2 chỉ đọc/ghi vùng `schema-v2`.
- TTL và cleanup dọn dữ liệu v1 khi không còn consumer cũ.
- Nếu schema thay đổi nhưng giá trị cũ vẫn tương thích ngược, có thể thiết kế migration tiết kiệm bộ nhớ hơn; cần xác nhận bằng hợp đồng serializer và test thực tế.

**Schema version không phải data revision.** App v2 vừa nạp được một đối tượng có `schema-v2` vẫn có thể đọc `dataRevision 41` nếu nguồn là read replica chưa bắt kịp bản 42.

### Quy trình rolling deploy tham khảo

1. **Chuẩn bị format mới** và serializer/deserializer tương thích với version mới.
2. **Phân vùng namespace** nếu format không tương thích; tránh v1 ghi đè v2.
3. **Canary bản mới** đọc/ghi đúng namespace, xác nhận nguồn và các sự kiện invalidation có đủ phạm vi.
4. **Rollout từng đợt**, quan sát miss, CPU Redis, DB QPS và lỗi deserialize.
5. **Xác nhận không còn reader v1** trước khi dọn khóa/schema cũ.
6. **Dọn có kiểm soát** bằng TTL, cleanup batch hoặc bỏ namespace; không `FLUSHALL` chỉ vì đổi format một vùng.

Khi rollback ứng dụng từ v2 về v1, namespace v1 phải còn đủ tương thích hoặc được nạp lại. Không mặc định dữ liệu mà v2 đã ghi sẽ luôn đọc được bởi v1.

## 8. Generation: chuyển toàn vùng mà không xóa từng khóa ngay

Nếu thay đổi công thức tính dữ liệu dẫn xuất của toàn bộ vùng, một chiến lược là đổi **generation**:

```text
activeGeneration("productViews") = g17

Khóa hiện có:
  productViews:g17:SKU-42
  productViews:g17:SKU-99

Sau khi đã chuẩn bị/gắn mốc dữ liệu mới:
activeGeneration("productViews") = g18

Reader dùng:
  productViews:g18:SKU-42
  productViews:g18:SKU-99
```

Ưu điểm: request mới biết `g18` sẽ không đọc nhầm mục `g17`, dù các khóa g17 vẫn tồn tại. Điều này tránh phải xóa vật lý hàng triệu khóa trong cùng một thời điểm.

Nhưng có các điều kiện quan trọng:

- **Nguồn của activeGeneration phải được thống nhất đủ nhanh và đáng tin** cho phạm vi cam kết. App A giữ g17 trong RAM còn App B dùng g18 có thể vẫn trả kết quả khác nhau.
- Nếu client đã quan sát g18 và cần monotonic reads, lần đọc sau không được tự quay về g17 vì bị route sang replica cũ.
- **Generation mới không tự bảo đảm loader mới.** App có thể dùng g18 nhưng truy vấn database từ read replica chưa có bản mới.
- **Dung lượng tăng trong giai đoạn hai thế hệ cùng tồn tại.** Cần TTL hoặc cleanup cho g17.
- Khi gọi clear/invalidate nhiều lần do retry, không được tăng generation một cách mù quáng gây thất thoát các mục vừa nạp đúng. Nên có ID thay đổi/idempotency rõ ràng.

### Schema version và generation có thể cần song song

```text
productView:schema-v2:g18:SKU-42
                  ^     ^
                  |     +-- thế hệ dữ liệu/cache
                  +-------- hợp đồng định dạng
```

Một lần **schema migration** có thể dùng `schema-v3`, còn một lần **đổi quy tắc định giá** có thể dùng `g19` mà vẫn giữ `schema-v2`. Tách các trục version giúp tránh tăng mọi loại version cho mọi thay đổi.

## 9. Thuật toán đọc có yêu cầu phiên bản tối thiểu

Giả sử mỗi giá trị cache là `CacheEnvelope` chứa `schemaVersion`, `generation` và `dataRevision`. Request mang một **ngưỡng revision** đã được biết và generation hiện hành:

```text
readProduct(K, requiredSchema, requiredGeneration, minRevision):
    candidate = L1.get(K, requiredSchema, requiredGeneration)
    if candidate exists
       and candidate.schema == requiredSchema
       and candidate.generation == requiredGeneration
       and candidate.revision >= minRevision:
        return candidate.value

    candidate = L2.get(K, requiredSchema, requiredGeneration)
    if candidate exists and candidate meets same requirements:
        updateL1IfNotDowngradingVersion(candidate)
        return candidate.value

    loaded = source.readVersioned(K, minRevision)
    if loaded cannot satisfy minRevision:
        return RETRY_WITH_BUDGET_OR_CONSISTENCY_ERROR

    if generationStillCurrentAndDataVersionAllowed(loaded):
        publishToL2AndL1WithCorrectFencing(loaded)
    else:
        discardCacheFillOrRetry()

    return onlyIfResponseContractSatisfied(loaded)
```

Đây là **mã giả kiến trúc**. Không phải hệ quản trị database nào cũng hỗ trợ `readVersioned(K, minRevision)`: đôi khi phải đọc primary, chờ replica bắt kịp tới deadline hoặc trả lỗi nếu không đạt. Nếu nguồn không cung cấp version tin cậy, ứng dụng không thể tự chế ra bảo đảm monotonic chỉ bằng cách so timestamp của hai cache.

**Đừng chỉ kiểm tra phiên bản ở L1.** Nếu L1 không đạt và L2 cũng thấp hơn `minRevision`, trả ngay L2 là vi phạm hợp đồng. Ngược lại, không nhất thiết phải truy vấn Redis để kiểm tra mỗi lần L1 hit nếu ứng dụng chấp nhận mức nhất quán được xác định bằng watermark cục bộ và TTL/event; điều này là một đánh đổi giữa độ trễ với tính mới.

### Một guard đơn giản cho request-scoped context

```text
requiredRevision[K] = max(
    revisionAlreadyObservedForKInThisRequest,
    sessionMinRevisionForK,
    revisionGuaranteedBySuccessfulWriteForK
)

Khi đọc một giá trị có revision R:
    if R < requiredRevision[K]:
        không dùng như cache hit hợp lệ
    else:
        requiredRevision[K] = max(requiredRevision[K], R)
```

Nếu request gọi nhiều service, ngưỡng có thể được truyền bằng metadata/tracing context được định nghĩa riêng, với giới hạn kích thước và xác thực phù hợp. Không lấy header revision do client tự gửi làm **quyền vượt kiểm tra truy cập**; version là thông tin về thứ tự dữ liệu, không phải chứng nhận được phép đọc dữ liệu.

## 10. Race: loader cũ ghi lại cache sau invalidation

Giả sử L1 và L2 ban đầu không có khóa, database giữ revision 41. Một loader chậm lấy `V41` trong khi writer commit `V42`:

```mermaid
sequenceDiagram
    participant R as Reader / Loader
    participant L1 as L1 Caffeine
    participant L2 as L2 Redis
    participant DB as Database
    participant W as Writer
    R->>L1: GET K
    L1-->>R: MISS
    R->>L2: GET K
    L2-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V41
    Note over R: Dừng trước publish
    W->>DB: UPDATE V42, COMMIT
    W->>L2: INVALIDATE K
    W->>L1: EVENT INVALIDATE K
    R->>L2: SET K = V41 đến muộn
    R->>L1: PUT K = V41 đến muộn
    Note over L1,L2: Giá trị cũ đã quay lại
```

Đây là **stale fill**. Lệnh invalidate đã chạy thành công nhưng không tự ngăn kết quả `V41` đã nạp trước đó ghi vào cache **sau** invalidation.

### Ba cơ chế bổ trợ nhau

1. **Sau commit:** phát invalidation sau khi cập nhật nguồn thành công; tránh xóa trước commit rồi reader nạp lại bản cũ.
2. **Phát sự kiện tin cậy:** event có thể bị mất hoặc đến muộn; outbox hoặc kênh có khả năng phục hồi giúp không bỏ sót ý định invalidation.
3. **Hàng rào ghi (*fencing*):** version/generation được kiểm tra tại **điểm PUT**, ngăn loader mang phiên bản cũ ghi đè giá trị mới hoặc ghi vào thế hệ không còn hiệu lực.

Không cơ chế nào một mình giải quyết cả ba vấn đề. Outbox không tự chặn loader chậm. Generation được tăng sau commit nhưng không được lan tới App A vẫn có thể khiến App A phục vụ g17. TTL có thể giới hạn độ cũ, nhưng giá trị lỗi thời được ghi lại thường bắt đầu một TTL mới.

## 11. Caffeine L1: giữ version cùng giá trị

Trong Java, có thể bọc giá trị bằng một record chứa metadata:

```java
record VersionedValue<V>(
    V value,
    long dataRevision,
    int schemaVersion,
    long generation
) {}
```

Một vùng cache Caffeine trong JVM:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, VersionedValue<ProductDto>> local =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();

String key = "SKU-42";
VersionedValue<ProductDto> stored = local.getIfPresent(key);

long requiredRevision = 42L;
int requiredSchema = 2;
long requiredGeneration = 18L;

boolean usable = stored != null
    && stored.dataRevision() >= requiredRevision
    && stored.schemaVersion() == requiredSchema
    && stored.generation() == requiredGeneration;

if (!usable) {
    // Bỏ qua L1; cần đi L2 hoặc nguồn theo cùng hợp đồng version.
}
```

Đây là **ví dụ kiểm tra một entry**, giả định các kiểu `ProductDto` và luồng đọc còn lại đã có trong ứng dụng. Nó **không tự giải quyết nhất quán nhiều replica** hoặc bảo vệ một lần nạp mới đến muộn.

### Không ghi đè bản mới bằng bản cũ trong cùng L1

Caffeine có thể dùng thao tác nguyên tử ở cấu trúc map để hạn chế *version regression*:

```java
// Phương thức giả định trả dữ liệu đã tải và kiểm tra schema/version.
VersionedValue<ProductDto> incoming = loadAndValidateProduct(key);

local.asMap().compute(key, (k, existing) -> {
    // Ví dụ giả định vùng cache đã được phân theo schema.
    if (existing != null) {
        if (existing.generation() > incoming.generation()) {
            return existing;  // Không hạ thế hệ cache đã biết.
        }
        if (existing.generation() == incoming.generation()
            && existing.dataRevision() > incoming.dataRevision()) {
            return existing;  // Không hạ revision trong cùng thế hệ.
        }
    }
    return incoming;
});
```

**Phạm vi bảo đảm của đoạn này chỉ nằm trong map L1 đối với lần so sánh với entry đang có.** Nó chưa so sánh với Redis, database hoặc một **fence đã tồn tại sau khi entry bị xóa**. Nếu cache trống vì invalidation, `existing == null` và một loader cũ vẫn có thể PUT dữ liệu cũ. Để chặn *stale fill*, cần generation/watermark được lưu và kiểm tra cùng phạm vi đồng bộ với invalidation.

Với nhiều JVM, `compute` tại App A **không** đồng bộ với `compute` ở App B. Cần xem xét propagation hoặc một nguồn version dùng chung cho yêu cầu mạnh hơn.

## 12. Redis L2: versioned key và cập nhật có điều kiện

Redis thường giữ cache L2 dùng chung. Một mô hình khóa dễ hiểu:

```text
productView:s2:g18:SKU-42
productView:s2:g18:SKU-99
```

Giá trị có thể được lưu bằng JSON kèm revision hoặc Redis hash:

```redis
HSET productView:s2:g18:SKU-42 revision 42 data "{\"sku\":\"SKU-42\",\"priceVnd\":1690000}"
PEXPIRE productView:s2:g18:SKU-42 300000

HGETALL productView:s2:g18:SKU-42
```

Hai lệnh `HSET` và `PEXPIRE` trong ví dụ **không phải một quy trình publish nguyên tử có version guard**. Trên hệ thống thật, cần thiết kế TTL, dữ liệu và điều kiện version trong một thao tác phù hợp nếu không cho phép một interleaving gây sai.

### Ví dụ ý tưởng compare-and-put bằng Lua

Với các khóa trong **cùng Redis hash slot** khi chạy Redis Cluster (ví dụ dùng hash tag theo SKU):

```text
KEYS[1] = "entry:product:{SKU-42}"
KEYS[2] = "floor:product:{SKU-42}"
ARGV[1] = incomingRevision
ARGV[2] = payload
ARGV[3] = positiveTtlMs
```

Một script minh họa chỉ ghi nếu revision nạp không nhỏ hơn watermark đã công bố và không nhỏ hơn revision cache đang có:

```lua
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not incoming or not ttl or ttl <= 0 then
    return redis.error_reply("invalid revision or TTL")
end

local floor = tonumber(redis.call("GET", KEYS[2]) or "0")
local current = tonumber(redis.call("HGET", KEYS[1], "revision") or "0")

if incoming < floor or incoming < current then
    return 0  -- từ chối phiên bản thấp
end

redis.call("HSET", KEYS[1], "revision", ARGV[1], "data", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttl)
return 1
```

Điểm mấu chốt là script so sánh và ghi trong **một thao tác nguyên tử trên Redis**. Nhưng **đây không phải hệ thống hoàn chỉnh**:

- Watermark `floor:product:{SKU-42}` phải được cập nhật nhất quán với sự kiện invalidation và có vòng đời không mất đi khi loader cũ còn chạy.
- Nếu watermark bị xóa, hết hạn hoặc bị eviction, script có thể chấp nhận bản cũ vì mặc định `floor=0`. Không dùng cấu hình `allkeys-*` có thể tự loại fence quan trọng mà vẫn kỳ vọng bảo đảm mạnh.
- Nếu `entry` chứa dữ liệu khác dạng hash, lệnh `HGET` sẽ lỗi; namespace và migration phải bảo đảm đúng kiểu.
- Số revision phải có miền và thứ tự so sánh được định nghĩa chính xác. `tonumber` có giới hạn biểu diễn số nguyên lớn; version nguồn quá lớn cần cách so sánh khác.
- Script không tạo **một giao dịch nguyên tử với database nguồn**. Nó chỉ bảo vệ phạm vi các khóa trong thao tác Redis.
- Với Redis Cluster, thao tác nhiều khóa/script phải thỏa ràng buộc cùng hash slot. Hash tag giúp nhóm các khóa liên quan, nhưng có thể gây lệch phân bố nếu thiết kế sai.

### Cập nhật fence khi vô hiệu hóa

Một quy trình logic có thể:

```text
Sau khi database đã COMMIT revision 43:
  atomically in the relevant Redis scope:
      floor[K] = max(floor[K], 43)
      invalidate entry[K] nếu entry.revision < 43

Loader cũ có incomingRevision=42:
  compare-and-put kiểm tra floor=43 => từ chối.
```

Không nên chỉ `DEL entry` rồi xóa luôn cả `floor`: ngay khi cache trống, loader cũ vẫn có thể ghi version 42 trở lại. Nếu event 42 đến sau event 43, consumer cũng không được hạ `floor` từ 43 về 42.

## 13. Spring Cache: annotation không tự tạo hợp đồng phiên bản

Spring Cache là abstraction dùng `CacheManager`, `@Cacheable`, `@CacheEvict` và `@CachePut`. Nó **không tự hiểu** khái niệm data revision, session watermark hay snapshot nghiệp vụ.

Ví dụ chia namespace theo **schema/generation**:

```java
@Cacheable(
    cacheNames = "productViewSchemaV2",
    key = "#generation + ':' + #sku"
)
public ProductViewV2 getProductView(String sku, long generation) {
    return repository.loadProductViewV2(sku);
}
```

Nếu caller truyền `generation=18` và cache chứa `g18:SKU-42`, đường đọc không chạm khóa g17. Nhưng ví dụ chỉ thể hiện **phân vùng theo generation**, **không kiểm tra dataRevision**. Nếu loader trả bản dữ liệu cũ, `g18` vẫn có thể chứa giá trị cũ.

Một số lưu ý triển khai:

1. Nếu `@Cacheable` nạp dữ liệu từ read replica bị lag, kết quả cache có thể cũ dù key theo thế hệ mới.
2. `@CacheEvict` yêu cầu xóa theo khóa/vùng trong provider liên quan, không tự làm sạch L1 Caffeine ở mọi JVM và Redis L2 nếu không thiết kế rõ.
3. `@Cacheable(sync = true)` chủ yếu liên quan tới việc gộp nạp cùng khóa khi provider hỗ trợ; nó không bảo đảm nhất quán data revision ở mọi tầng.
4. Khi cần kiểm tra `minRequiredRevision` trên hit, có thể phải dùng một **service cache wrapper** quản lý envelope và đường đọc thay vì chỉ một annotation.
5. Gọi nội bộ `this.getProductView(...)` trong cùng bean có thể bỏ qua Spring proxy ở chế độ proxy thông thường, khiến kỳ vọng caching/invalidation không đúng.
6. `@Transactional` và cache annotation không tự tạo transaction nguyên tử giữa database, Redis và Caffeine.

Trong một cấu hình **L1 Caffeine + L2 Redis**, Spring Cache với một `CacheManager` thông thường không tự định nghĩa toàn bộ thuật toán multi-level. Cần xác định adapter/wrapper thật sự đang gọi tầng nào, thứ tự xử lý miss/hit và propagation invalidation.

## 14. Invalidation giữa các tầng và thứ tự sự kiện

Một quy trình cập nhật:

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant E as Event / Outbox
    participant R as Redis L2
    participant A as App A L1
    participant B as App B L1
    W->>DB: UPDATE K, COMMIT revision 43
    W->>E: Công bố event K revision 43
    E->>R: Nâng watermark, invalidation K
    E->>A: Invalidate K / nâng revision đã biết
    Note over B: B bị ngắt kết nối, event tới chậm
    B-->>B: L1 vẫn có revision 42
    E-->>B: Khi kết nối lại: catch up revision 43
```

**Có thể có độ trễ lan truyền.** Nếu App B đang offline khi sự kiện được phát, nó có thể giữ revision 42. Thiết kế cần xác định:

- **Sự kiện có được lưu bền vững và phát lại không?** Một kênh pub/sub chỉ giao tin tới subscriber đang nghe có thể không đáp ứng yêu cầu catch-up.
- **Event có version và ID để idempotent không?** Nếu nhận 43 rồi mới nhận 42, không được làm bộ đếm trở về 42.
- **Khi reconnect/restart, instance đọc trạng thái hiện hành từ đâu?** Không thể giả định đã nhận đủ các event trước đó.
- **Xóa L1 và L2 theo thứ tự nào?** Nếu muốn mốc nhất quán mạnh, chỉ xóa tuần tự mà không có fence vẫn có khoảng hở.
- **Cache được nạp từ database nào?** Replica DB có thể chậm hơn revision 43, nên invalidation xong vẫn có thể nạp lại 42 nếu không kiểm tra kết quả.

### Redis Pub/Sub và kênh bền vững

Redis Pub/Sub có thể hữu ích để thông báo invalidation nhanh giữa instance, nhưng không nên xem thông điệp đã phát như một **log bền vững có replay** cho mọi node từng mất kết nối. Nếu muốn phục hồi sau lỗi, cần cơ chế tương ứng (ví dụ event log/outbox hoặc kiểm tra active generation tại nguồn chia sẻ khi reconnect).

**Không nên đồng nhất** “event đã được gửi” với “tất cả instance đã áp dụng event”. Cam kết hội tụ cần metric và cách xử lý consumer trễ/hỏng.

## 15. TTL và eviction không thay được version guard

Một số giả định dễ gây lỗi:

| Giả định | Vì sao chưa đủ |
| --- | --- |
| “Đặt TTL L1 ngắn hơn L2 là nhất quán.” | L1 vẫn có thể trả cũ trong cửa sổ TTL; L2 có thể cũ hơn DB. |
| “L1 vừa hết TTL sẽ đọc giá trị mới.” | L2 có thể còn phiên bản cũ hoặc read replica DB bị lag. |
| “L2 đã evict bản cũ nên L1 cũng hết.” | L1 giữ giá trị độc lập; eviction tại Redis không gửi invalidation tự động tới Caffeine. |
| “Một giá trị còn TTL là đúng.” | TTL không chứng minh revision đáp ứng minRevision hoặc đúng generation. |
| “Xóa toàn cache sẽ làm tất cả cùng mới.” | Loader cũ có thể put muộn; nhiều node/tầng nhận clear không cùng lúc. |

Trong eventual consistency, có thể sử dụng TTL tương đối ngắn để giới hạn thời gian stale theo giả định hoạt động. Nhưng khi giá trị được ghi lại sau invalidation, TTL của lần ghi mới có thể kéo dài thêm thời gian trả sai. Với expire-after-access, lượt đọc còn có thể gia hạn thời gian sống.

Nếu hệ thống yêu cầu độ mới mạnh, **version watermark và kiểm soát nguồn** quan trọng hơn việc chỉ tinh chỉnh TTL.

### Eviction và generation cũ

Chuyển sang namespace mới làm mục cũ trở nên không còn được tra cứu, **không có nghĩa bộ nhớ được giải phóng ngay**. Trong giai đoạn rolling deploy có thể cần lưu hai schema/generation song song. Dung lượng cache phải tính cả phần chồng lấn; nếu Redis ở áp lực maxmemory, nó có thể eviction các mục mới hữu ích hoặc metadata fence nếu cấu hình không bảo vệ đúng.

## 16. Thiết kế một hợp đồng nhất quán có thể kiểm thử

Một hợp đồng rõ ràng nên nêu:

| Phần hợp đồng | Câu hỏi phải trả lời |
| --- | --- |
| **Đối tượng** | Khóa một sản phẩm, một vùng dữ liệu, hay cả bundle nhiều khóa? |
| **Phạm vi** | Trong một request, cùng session, mọi pod trong một region hay đa vùng? |
| **Phiên bản** | Per-key revision, schema version, generation hay global snapshot ID? |
| **Mốc hiệu lực** | Sau khi DB commit, sau khi event áp dụng, hay sau khi đạt quorum/cutover? |
| **Read path** | Nếu L1 không đạt min revision, có đọc L2/primary, retry hoặc báo lỗi không? |
| **Write/fill path** | Có ngăn loader cũ PUT sau invalidation và ngăn revision thấp ghi đè không? |
| **Lỗi mạng** | Khi Redis/event bus không khả dụng, fail-open hay fail-closed theo nghiệp vụ? |
| **Độ cũ tối đa** | Có chấp nhận eventual consistency, và giới hạn thời gian cụ thể là bao nhiêu? |
| **Triển khai phiên bản** | App schema v1/v2 có dùng namespace tách biệt? Khi rollback app thì sao? |
| **Quan sát** | Đo được read regression, stale fill, event lag và version mismatch không? |

Nếu nghiệp vụ không yêu cầu nhất quán mạnh, có thể chọn **eventual consistency với TTL và invalidation sau commit**. Nhưng phải nêu mức độ cũ được chấp nhận, tránh gọi đó là “luôn đúng tức thì”.

### Ví dụ hợp đồng read-your-writes

```text
Sau khi POST /product/SKU-42 hoàn thành và trả dataRevision=43:
  các GET tiếp theo của cùng session cho SKU-42
  phải trả revision >= 43 hoặc trả lỗi nhất quán có thể retry;
  không được trả revision 42 như một hit hợp lệ.

Nếu L1/L2 đều giữ revision 42:
  đọc primary hoặc nguồn được bảo đảm >= 43 trong deadline.

Nếu nguồn không thể đáp ứng >=43:
  không thay bằng revision 42 mà báo thành công.
```

Đó là một **ví dụ hợp đồng**; không phải mọi ứng dụng đều cần read-your-writes. Điều quan trọng là thiết kế **có thể phát biểu và kiểm chứng**.

## 17. Đo lường nhất quán giữa nhiều phiên bản

Ngoài hit/miss và độ trễ, nên đo các chỉ số về version:

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `cache_l1_hit_total` / `cache_l2_hit_total` | Tầng nào thực sự trả dữ liệu? |
| `cache_revision_rejected_total` | Bao nhiêu hit bị từ chối vì thấp hơn minRevision? |
| `cache_schema_mismatch_total` | Bao nhiêu giá trị không tương thích định dạng? |
| `cache_generation_mismatch_total` | Có bao nhiêu mục của thế hệ cũ còn được tra? |
| `cache_read_regression_total` | Có trường hợp client/request thấy revision giảm không? |
| `cache_l1_l2_revision_gap` | Chênh lệch revision giữa các tầng trong mẫu đo có kiểm soát |
| `cache_stale_fill_blocked_total` | Bao nhiêu loader đến muộn bị từ chối publish? |
| `cache_invalidation_propagation_lag_ms` | Mất bao lâu event được áp dụng qua các replica? |
| `cache_unknown_revision_total` | Bao nhiêu mục không có revision đáng tin để so sánh? |
| `cache_namespace_memory_bytes` | Thế hệ/schema cũ chiếm bao nhiêu tài nguyên? |
| `db_source_qps` / `api_latency_p95_p99` | Độ đúng cải thiện có làm tăng tải nguồn/độ trễ không? |

Các tên metric là **gợi ý**, không phải chỉ số mặc định của Redis, Caffeine hoặc Spring Cache. Không gắn từng cache key/ID người dùng vào label gây cardinality rất cao; dùng cache region, app version, tier và loại kết quả làm chiều thống kê.

### Hit rate cao vẫn có thể trả sai

Ví dụ giả định:

```text
App A L1 hit rate = 96%
App B L1 hit rate = 94%
Redis L2 hit rate = 90%

Nhưng 5% request chuyển giữa A/B thấy revision giảm sau update.
```

Tỷ lệ hit cao **không** chứng minh cache nhất quán. Cần đo **mục nào được trả và revision gì**, không chỉ số request không phải truy vấn database.

## 18. Kiểm thử các tình huống phải có

### 18.1. Chuyển replica không được đọc lùi

```text
L1 A: K revision 41
L1 B: K revision 42
L2:   K revision 42

Request 1 tới B: trả revision 42, ghi nhớ session watermark 42.
Request 2 cùng session tới A: minRevision=42.

Assert:
  App A không trả revision 41;
  App A có thể lấy revision 42 từ L2 hoặc nguồn;
  response không lùi version.
```

### 18.2. L1 mới hơn L2

```text
L1 A: K revision 43
L2:   K revision 42
Request minRevision=43.

Assert:
  L1 đủ điều kiện có thể trả revision 43;
  các thao tác làm ấm/repair L2 không ghi ngược version 42 vào L1;
  nếu L1 bị evict, đường đọc tiếp theo không tự trả 42
  nếu session vẫn yêu cầu tối thiểu 43.
```

### 18.3. Rolling deploy schema v1/v2

```text
App A chạy schema v1, App B chạy schema v2.
Hai app cùng dùng Redis nhưng namespace khác nhau.

Assert:
  App B không giải mã nhầm khóa/schema v1;
  App A không ghi đè dữ liệu v2;
  rollback App B về v1 có đường đọc hợp lệ hoặc được nạp lại;
  cleanup v1 chỉ chạy khi không còn consumer v1.
```

### 18.4. Loader cũ hoàn thành sau invalidation

```text
R tải V41 từ DB, tạm dừng trước PUT.
W COMMIT V42, tăng fence hoặc generation và invalidate.
R tiếp tục cố PUT V41.

Assert:
  L1/L2 không cho V41 trở thành entry hợp lệ của generation mới;
  phản hồi của R tuân theo hợp đồng freshness đã công bố.
```

### 18.5. Event sai thứ tự, mất kết nối và restart

```text
App A nhận invalidation revision 43 trước event revision 42.
App B mất kết nối khi event 43 được phát.
App B reconnect hoặc restart.

Assert:
  A không hạ watermark về 42;
  B có cơ chế catch-up/kiểm tra generation hiện hành;
  nếu không thể xác thực version, B không trả dữ liệu cũ
  trong các luồng đã cam kết nhất quán mạnh.
```

### 18.6. Đọc nhiều khóa cần cùng snapshot

```text
Bundle thanh toán gồm giá, khuyến mãi và thuế.
Công bố snapshot S101 chứa cả ba kết quả.
Request vô tình nhận giá từ S100 và khuyến mãi từ S101.

Assert:
  Nếu hợp đồng yêu cầu snapshot S101, không trả bundle hỗn hợp;
  có thể đọc lại theo S101 hoặc từ nguồn có snapshot tương ứng.
```

### 18.7. TTL và dung lượng

- Dùng đồng hồ giả: L1 hết TTL trước L2 nhưng L2 vẫn cũ; request có watermark phải từ chối L2.
- Chạy nhiều schema/generation song song: xác minh bộ nhớ Redis và chính sách eviction không loại metadata cần cho fencing.
- Gây read replica lag: loader phải xử lý nguồn trả revision thấp hơn `minRevision`.
- Gây Redis timeout: kiểm tra fail-open/fail-closed và tính nhất quán theo hợp đồng.

## 19. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không phân biệt data revision, schema và generation | So sánh các số không cùng ý nghĩa | Định nghĩa metadata với tên và phạm vi rõ ràng |
| L1 hit là trả ngay không kiểm tra ngưỡng | Người dùng đọc lùi khi chuyển replica | Truyền/kiểm tra watermark theo session hoặc request khi cần |
| L1 mới hơn nhưng repair bằng L2 cũ | Ghi đè bản mới bằng bản cũ | Chỉ publish version không thấp hơn ngưỡng đã biết |
| Dùng version theo từng khóa làm global snapshot | Ghép giá/thuế/khuyến mãi không nhất quán | Snapshot ID hoặc bundle nghiệp vụ |
| Dùng chung Redis key cho schema không tương thích | Deserialize lỗi hoặc sai nghĩa dữ liệu | Namespace theo schema/serializer |
| Đổi generation nhưng để replica giữ version cũ mãi | Vẫn trả dữ liệu thế hệ cũ | Nguồn generation chung, propagation/catch-up |
| Chỉ DEL sau commit | Loader chậm vẫn có thể PUT dữ liệu cũ | Fence/version tại điểm publish |
| Chỉ tin Pub/Sub đã phát | Node offline bỏ lỡ invalidation | Log/outbox/catch-up hoặc kiểm tra generation khi reconnect |
| Chỉ đặt TTL L1 ngắn hơn L2 | L2 vẫn có thể stale | Độ mới phải dựa vào version/nguồn phù hợp |
| Chỉ theo dõi hit rate | Không thấy read regression | Đo mismatch và rejected revision |
| Dọn generation cũ tức thì khi đang rolling deploy | App cũ miss/đọc sai | Quy trình cutover và cleanup có điều kiện |

## 20. Tự kiểm tra

**Câu 1.** Cache L1 của App A giữ `revision 41`, L2 giữ `revision 42`. Request có `minRevision 42` đến App A. Ứng dụng có được trả ngay từ L1 vì đó là hit chưa hết TTL không?

**Câu 2.** Người dùng vừa thấy `revision 42` tại App B rồi được route sang App A có L1 `revision 41`. Cần truyền thông tin gì để đảm bảo monotonic reads trong phạm vi session?

**Câu 3.** Hai khóa sản phẩm khác nhau đều mang `dataRevision=42`. Có thể khẳng định chúng thuộc cùng một snapshot giao dịch toàn database không? Vì sao?

**Câu 4.** App v1 và App v2 ghi dữ liệu không tương thích schema vào cùng một Redis key. Cách giảm rủi ro trong rolling deploy là gì?

**Câu 5.** Writer commit revision 43 rồi invalidate Redis, nhưng loader cũ đã đọc revision 42 từ trước và PUT sau. Vì sao xóa cache chưa đủ? Điều kiện nào cần có tại điểm PUT?

**Câu 6.** Redis có `schema-v2:g18`, nhưng loader dùng read replica chậm và lấy dataRevision 41 khi nguồn primary đã ở 42. Generation mới có tự làm dữ liệu đúng không?

**Câu 7.** Nếu một yêu cầu dùng ba giá trị thuộc snapshot S100 và S101 trộn nhau, việc mỗi giá trị đạt revision riêng lớn nhất có đủ để đảm bảo tính nhất quán cả tập không?

**Câu 8.** App A đã nhận event revision 43, sau đó nhận event revision 42 do mạng trễ. Bộ đếm watermark nên thay đổi như thế nào?

**Đáp án gợi ý:**

1. **Không.** L1 không đạt minRevision; cần tra L2/nguồn phù hợp hoặc trả lỗi nhất quán theo hợp đồng.
2. Truyền hoặc lưu **lastSeenRevision tối thiểu 42** của đúng khóa và yêu cầu các tầng không trả revision thấp hơn.
3. **Không.** Revision theo từng khóa không suy ra một global snapshot; cần mốc snapshot toàn cục nếu nghiệp vụ yêu cầu.
4. Tách **namespace theo schema version**, kiểm thử tương thích và có kế hoạch cutover/rollback.
5. Loader có thể ghi lại bản cũ sau DEL; cần **fence/version/generation** kiểm tra nguyên tử cùng thao tác publish.
6. **Không.** Generation xác định không gian khóa hợp lệ, không chứng minh nguồn nạp đã bắt kịp revision mới.
7. **Không.** Cần coherent bundle/snapshot ID hoặc cơ chế nguồn bảo đảm đọc cùng snapshot.
8. **Không hạ về 42.** Giữ watermark lớn nhất đã công bố và xử lý event cũ idempotent.

**Kết luận:** Trong **DATA_CACHING**, một request đi qua nhiều tầng hoặc nhiều replica không nên chỉ dựa vào “cache hit” để quyết định giá trị hợp lệ. Phải xác định rõ phiên bản dữ liệu, schema và generation; áp dụng ngưỡng tối thiểu nếu cần monotonic/read-your-writes; bảo vệ các thao tác publish đến muộn; và hiểu khi nào dữ liệu nhiều khóa cần snapshot chung. Chỉ khi đó hệ thống mới giảm độ trễ và tải nguồn mà vẫn kiểm soát độ mới, tính đúng đắn và dung lượng khi cache nhiều tầng hoạt động không đồng bộ.
