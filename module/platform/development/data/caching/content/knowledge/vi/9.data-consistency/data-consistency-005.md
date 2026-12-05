# Cuộc đua giữa tải nguồn và vô hiệu hóa cache

## 1. Vấn đề: xóa cache thành công nhưng dữ liệu cũ quay lại

Cache thường được dùng để giảm độ trễ và tải lên cơ sở dữ liệu. Với mô hình *cache-aside*, nếu tra cache không thấy dữ liệu (*cache miss*), ứng dụng sẽ đọc từ nguồn, ghi kết quả vào cache rồi trả về. Khi dữ liệu nguồn thay đổi, ứng dụng có thể vô hiệu hóa (*invalidate*) khóa tương ứng để yêu cầu đọc tiếp theo nạp giá trị mới.

Nhưng **tải dữ liệu từ nguồn** và **vô hiệu hóa cache** có thể xảy ra đồng thời. Một request đã đọc giá trị cũ từ database trước khi một thao tác cập nhật hoàn tất vẫn có thể đang chờ xử lý. Nếu request đó ghi giá trị cũ trở lại sau khi cache đã bị xóa, dữ liệu **không còn mới** được tái đưa vào cache. Hiện tượng này thường gọi là **stale cache fill**, **stale repopulation** hoặc một cuộc đua *load versus invalidate*.

Đây là chủ đề trong chương **Nhất quán dữ liệu** của module **DATA_CACHING**. Mục tiêu của module là thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Một hệ thống có hit rate rất cao vẫn có thể trả sai giá, tồn kho hoặc quyền truy cập nếu không kiểm soát cuộc đua này.

Sau bài học, bạn cần xác định được:

1. Thứ tự sự kiện dẫn đến lỗi dù cả lệnh đọc nguồn lẫn lệnh vô hiệu hóa đều hoạt động đúng riêng lẻ.
2. Tại sao **invalidate sau commit** là nguyên tắc hữu ích nhưng chưa đủ để loại trừ mọi *stale fill*.
3. Vai trò và giới hạn của **version**, **generation/epoch**, thao tác **compare-and-set**, hàng rào (*fencing*) và đồng bộ theo khóa.
4. Cách thiết kế phù hợp cho cache cục bộ Caffeine, cache dùng chung Redis và lớp Spring Cache.
5. Các phép thử và chỉ số để phát hiện dữ liệu cũ xuất hiện trở lại sau vô hiệu hóa.

## 2. Luồng cache-aside bình thường

Xét khóa `product:SKU-42`, database là nguồn dữ liệu có thẩm quyền (*source of truth*), và cache chỉ giữ một bản sao.

```mermaid
flowchart TD
    A["GET product:SKU-42"] --> B{"Cache có mục hợp lệ?"}
    B -->|Hit| C["Trả dữ liệu cache"]
    B -->|Miss| D["Đọc sản phẩm từ database"]
    D --> E["Đưa kết quả vào cache"]
    E --> F["Trả dữ liệu"]
    W["Cập nhật sản phẩm"] --> X["Ghi và commit database"]
    X --> Y["Invalidate cache theo khóa"]
```

Trong hệ thống không có thao tác đồng thời, luồng này dễ hiểu:

- Lần đọc đầu miss, đọc nguồn `V1` rồi lưu `K → V1`.
- Lần đọc sau hit và trả `V1`.
- Khi ghi `V2` vào database, ứng dụng xóa `K` trong cache.
- Lần đọc tiếp theo miss, nạp `V2` rồi lưu `K → V2`.

Điểm cần nhớ là ba thao tác **đọc nguồn**, **commit dữ liệu mới** và **ghi lại cache** không nhất thiết được thực hiện trong một giao dịch nguyên tử. Chúng có thể đến từ nhiều request, thread, tiến trình hoặc máy chủ khác nhau.

## 3. Minh họa cuộc đua nguy hiểm nhất

Giả sử database ban đầu giữ `V1`, cache chưa có `K`. Có hai tác nhân:

- **Reader R:** xử lý yêu cầu đọc, thấy cache miss và tải `V1` từ nguồn.
- **Writer W:** thay đổi sản phẩm sang `V2`, commit và vô hiệu hóa cache.

### 3.1. Dòng thời gian lỗi

| Thời điểm | Reader R | Writer W | Trạng thái cần chú ý |
| --- | --- | --- | --- |
| `t0` | GET cache `K` → miss | | Cache chưa có `K` |
| `t1` | SELECT database → nhận `V1`, chưa kịp PUT cache | | Reader giữ snapshot cũ |
| `t2` | | UPDATE database thành `V2`, COMMIT | Nguồn chính đã là `V2` |
| `t3` | | Invalidate `K` thành công | Cache vẫn không có `K` |
| `t4` | PUT `K → V1` | | **Giá trị cũ được ghi trở lại** |
| `t5` | Request khác GET `K` → hit `V1` | | Hit cache nhưng không nhất quán với nguồn |

```mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Cache
    participant DB as Database
    participant W as Writer W
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V1
    Note over R: Giữ V1 trước khi PUT
    W->>DB: UPDATE K = V2
    DB-->>W: COMMIT thành công
    W->>C: INVALIDATE K
    C-->>W: Đã xóa / không còn mục
    R->>C: PUT K = V1
    Note over C: V1 xuất hiện lại sau invalidation
    R->>R: Có thể vẫn trả V1
```

Lệnh invalidate ở `t3` **không hề thất bại**: nó đã xóa hoặc xác nhận không có mục tại thời điểm đó. Lỗi nằm ở lệnh `PUT` đến **sau** invalidation. Cache không thể tự biết giá trị `V1` mà Reader mang về có được tải trước hay sau lần thay đổi nguồn nếu không có thông tin phiên bản hoặc quy tắc đồng bộ bổ sung.

### 3.2. Tại sao TTL không xử lý tận gốc?

Nếu Reader ghi `V1` với TTL 10 phút tại `t4`, các lần đọc trong thời gian đó có thể liên tục nhận dữ liệu cũ. TTL chỉ **giới hạn thời gian sống của mục theo chính sách hết hạn**; nó không chứng minh giá trị được ghi sau invalidation là giá trị mới nhất.

Với TTL trượt (*expire after access*), các lần hit còn có thể gia hạn thời gian sống của `V1`. Vì thế, ngay cả TTL tương đối ngắn cũng có thể không đưa ra giới hạn tuyệt đối về độ cũ nếu không có hard deadline hoặc cơ chế refresh/invalidation khác.

## 4. Những biến thể khác của cùng bài toán

### 4.1. Invalidate trước khi database commit

Một thứ tự có vấn đề là **xóa cache trước rồi mới cập nhật database**:

```text
W: INVALIDATE K
R: cache MISS
R: database SELECT K => V1 (nguồn chưa commit V2)
R: cache PUT K = V1
W: database COMMIT K = V2
```

Nếu W không invalidate lại sau commit, cache còn `V1` dù nguồn đã là `V2`. Do đó, với cache-aside, thường phải sắp xếp **commit nguồn trước rồi mới invalidation**. Tuy nhiên, ví dụ mục 3 chứng minh thứ tự này **vẫn không đủ** khi một loader đã đọc `V1` từ trước.

### 4.2. Hai loader trả kết quả theo thứ tự ngược

```text
R1: cache MISS, bắt đầu tải bản V1 (chậm)
W:  database COMMIT bản V2 và INVALIDATE cache
R2: cache MISS, tải V2 (nhanh), PUT K = V2
R1: tải xong V1, PUT K = V1 (ghi đè V2)
```

Nếu cache dùng chính sách **last write wins** theo thời điểm nhận lệnh, giá trị **được PUT sau cùng** có thể là giá trị **cũ hơn**. Thứ tự hoàn thành request không phải là thứ tự phiên bản dữ liệu.

### 4.3. Nhiều tiến trình hoặc nhiều tầng cache

```text
App A (L1 Caffeine) ---+
                      +--- Redis L2 --- Database
App B (L1 Caffeine) ---+
```

Nếu W chỉ xóa Redis L2, L1 ở App A hoặc B vẫn có thể trả `V1`. Nếu W gửi sự kiện invalidation, sự kiện có thể đến muộn hoặc mất khi một instance bị ngắt kết nối. Ngay cả khi cả L1 và L2 được xóa, một loader đang chạy tại App A vẫn có thể ghi `V1` trở lại một tầng nếu không có hàng rào phiên bản.

**Phạm vi của bảo đảm nhất quán phải nêu rõ:** một thread, một tiến trình, một vùng cache, nhiều replica hay toàn bộ các vùng địa lý.

### 4.4. Xóa cache thất bại sau khi commit nguồn

```text
W: UPDATE database V1 -> V2
W: COMMIT thành công
W: gửi lệnh invalidation tới Redis
   -> timeout / lỗi mạng / sự kiện bị mất
```

Đây là một lỗi **gửi invalidation** khác với cuộc đua *stale fill*. Cả hai có thể tồn tại trong cùng hệ thống. Cần retry có kiểm soát hoặc sự kiện bền vững để xử lý việc bỏ sót invalidation; đồng thời vẫn cần cơ chế ngăn loader cũ ghi lại nếu nghiệp vụ yêu cầu.

## 5. Đặt rõ yêu cầu nhất quán trước khi chọn giải pháp

"Cache phải nhất quán" có thể mang nhiều ý nghĩa. Hãy làm rõ mức bảo đảm mà nghiệp vụ cần:

| Mục tiêu | Điều ứng dụng muốn bảo đảm | Tác động thiết kế |
| --- | --- | --- |
| **Eventual consistency** | Giá trị cũ có thể xuất hiện tạm thời nhưng cuối cùng hội tụ về nguồn | TTL, retry invalidation, theo dõi độ cũ và cơ chế sửa lại |
| **Read-your-writes** | Người dùng vừa ghi `V2` có thể đọc lại `V2` trong một phiên tương tác | Có thể dùng đọc từ nguồn, ghi/đọc cùng version hoặc xử lý theo phiên |
| **Monotonic reads** | Sau khi một người dùng đã thấy phiên bản mới, họ không thấy phiên bản cũ hơn | Gắn version vào kết quả và kiểm soát lần đọc tiếp theo |
| **Không được fill dữ liệu cũ sau invalidation** | Loader bắt đầu trước invalidation không được tạo mục hợp lệ trong thế hệ sau | Cần generation/fencing, kiểm tra nguyên tử với thao tác ghi cache |
| **Global strong/linearizable reads** | Sau một mốc cập nhật đã hoàn thành, mọi lần đọc bắt đầu sau đó đều thấy phiên bản phù hợp | Cần giao thức nhất quán chặt giữa DB, cache và nhiều tiến trình; cache-aside đơn giản không đủ |

Ví dụ cache trang tin công khai có thể chấp nhận lỗi thời vài chục giây; dữ liệu về quyền truy cập hoặc tồn kho có thể yêu cầu kiểm tra có thẩm quyền hơn. Đừng đánh đổi an toàn nghiệp vụ chỉ để nâng hit rate.

### Hai mục tiêu hay bị nhầm

1. **Ngăn cache giữ `V1` sau invalidation:** cần kiểm soát lệnh ghi cache đến muộn.
2. **Ngăn một request trả `V1` sau khi database chuyển `V2`:** ngay cả khi đã bỏ qua lệnh PUT, Reader có thể **đã cầm `V1` trong bộ nhớ** và chuẩn bị trả nó cho client.

Giải quyết mục tiêu (1) **không tự động đạt** mục tiêu (2). Nếu cần bảo đảm mạnh cho phản hồi, ứng dụng có thể phải **tải lại sau khi phát hiện đổi version**, hoặc đọc trực tiếp nguồn có bảo đảm nhất quán phù hợp.

## 6. Cách 1 — Generation/epoch làm hàng rào chống ghi muộn

**Generation**, còn gọi là **epoch**, là một số phiên bản logic của một khóa hoặc vùng cache. Mỗi lần invalidation có chủ đích, generation tăng. Mọi request nạp dữ liệu ghi nhớ generation lúc bắt đầu; chỉ được publish giá trị nếu generation **chưa thay đổi**.

Ví dụ:

```text
Ban đầu: epoch(K) = 7, cache không có K

R: ghi nhớ epoch = 7, bắt đầu tải V1
W: commit V2, tăng epoch(K) từ 7 -> 8, invalidate K
R: tải V1 xong, kiểm tra epoch hiện tại = 8
R: epoch đã đổi => BỎ QUA PUT V1

Request mới bắt đầu sau invalidation:
  đọc epoch = 8, tải dữ liệu tương ứng, chỉ publish vào epoch 8
```

### 6.1. Mã giả cho một cache cục bộ

Mã sau mô tả **ý tưởng** trong một tiến trình, không phải API Java hoàn chỉnh. `gate(K)` là một khóa đồng bộ dùng chung cho mọi thao tác cache/version **trên cùng K**:

```text
read(K):
    lock(gate(K))
    hit = cache.getIfPresent(K)
    if hit exists:
        unlock(gate(K))
        return hit
    observedEpoch = epoch[K]
    unlock(gate(K))

    loaded = database.read(K)

    lock(gate(K))
    if epoch[K] == observedEpoch:
        cache.put(K, loaded)  // kiểm tra epoch và PUT cùng một đoạn đồng bộ
    else:
        // kết quả có thể là dữ liệu cũ; KHÔNG ghi cache
        markAsDiscarded()
    unlock(gate(K))

    // Nếu phải bảo đảm phản hồi mới sau invalidation,
    // cần retry/đọc có kiểm chứng thay vì mặc định trả loaded.

afterSuccessfulDatabaseCommit(K):
    lock(gate(K))
    epoch[K] = epoch[K] + 1
    cache.invalidate(K)
    unlock(gate(K))
```

**Điều kiện cốt lõi:** kiểm tra epoch và ghi cache phải nằm trong **cùng một thao tác loại trừ lẫn nhau** với việc tăng epoch và invalidate. Nếu làm `if (epoch == observed)` rồi mới `PUT` mà không có đồng bộ, một invalidate có thể chen vào giữa hai lệnh, gây lại lỗi ban đầu (*time-of-check to time-of-use*).

**Giới hạn của ví dụ:** khóa `gate(K)` và bộ đếm trong RAM chỉ điều phối **một tiến trình**. Nếu App A và App B có bộ đếm riêng, thế hệ của A không bảo vệ một lệnh ghi Redis do B thực hiện. Ngoài ra, khi database đã commit nhưng lệnh tăng epoch chưa chạy, vẫn có một **khoảng thời gian** mà các reader có thể thấy dữ liệu cũ. Muốn một bảo đảm mạnh hơn về phản hồi sau commit, cần phối hợp ranh giới commit và version ở nguồn có thẩm quyền.

### 6.2. Nếu dùng generation cho toàn vùng

Thay vì `epoch(K)`, hệ thống có thể quản lý `activeGeneration("products")`. Các khóa vật lý được hình thành như:

```text
products:v12:SKU-42
products:v12:SKU-99

Sau sự kiện invalidation:
products:v13:SKU-42
products:v13:SKU-99
```

Reader mang `v12` chỉ ghi vào namespace `v12`. Các reader đã nhận `v13` không đọc nó nữa. Điều này hữu ích khi **toàn bộ một vùng kết quả** thay đổi; nhưng phải bảo đảm mọi replica cập nhật generation đúng hạn và có kế hoạch dọn khóa cũ. Việc phiên bản tồn tại ở nhiều chỗ (process, Redis, config) đòi hỏi cơ chế đồng bộ, không chỉ thay chuỗi tiền tố.

## 7. Cách 2 — Gắn phiên bản dữ liệu và chỉ chấp nhận giá trị mới hơn

Thay vì chỉ biết lần invalidate thứ mấy, mỗi bản ghi nguồn có thể mang **version tăng đơn điệu** (ví dụ số version cập nhật trong cùng giao dịch database):

```json
{
  "sku": "SKU-42",
  "price": 1690000,
  "version": 42
}
```

Cache lưu cả `value` và `version`. Khi có kết quả tải nguồn:

- Nếu cache đang giữ version `42` và request chậm trả về version `41`, không được ghi đè bằng `41`.
- Nếu cache đang giữ version `41` và loader có version `42`, có thể thay bằng dữ liệu mới sau khi kiểm tra điều kiện.
- Nếu cache vừa bị **xóa trắng**, chỉ nhìn “không có mục” **không đủ** để kết luận một kết quả version `41` là hợp lệ. Cần biết **version tối thiểu phải chấp nhận** hoặc một dấu mốc invalidation (*tombstone/fence*) còn hiệu lực.

Đây là điểm dễ bỏ sót. **Compare-and-set so với mục hiện có** có thể chặn V1 ghi đè V2, nhưng không chặn stale fill khi cache vừa trống sau invalidate. Muốn chặn cả hai, cần một trong các cơ chế như generation trong mục 6, watermark version được giữ riêng, hoặc một quy trình đọc có xác nhận phiên bản nguồn.

### 7.1. Tính nguyên tử khi so sánh và ghi

Nếu hai request cùng làm:

```text
GET cache version
if loadedVersion >= cachedVersion:
    SET cache value
```

thì một request khác có thể cập nhật cache **giữa GET và SET**. Điều kiện version cần được kiểm tra và cập nhật **nguyên tử trong cùng phạm vi dữ liệu**; ví dụ dùng cấu trúc `compute`/khóa cục bộ phù hợp, giao dịch, lệnh có điều kiện hoặc Lua script trên Redis.

Khi dùng version nguồn, cần đảm bảo version được cấp nhất quán; timestamp từ đồng hồ các máy khác nhau không luôn là thứ tự cập nhật đáng tin cậy.

### 7.2. Tombstone/fence sống bao lâu?

Nếu cache xóa cả giá trị lẫn dấu mốc version, một request cũ vẫn còn chạy có thể nạp lại dữ liệu cũ sau đó. Dấu mốc phải tồn tại đủ lâu để bảo vệ **các lần tải có thể vẫn còn hoạt động**, hoặc phải dùng version được kiểm tra với nguồn có thẩm quyền. Nếu chỉ đặt TTL 1 giây cho fence nhưng loader đôi khi chạy 10 giây, cơ chế có thể mất tác dụng khi fence hết hạn.

Với cache nhiều tiến trình, cần nghĩ cả về restart, mất sự kiện và việc dọn metadata sao cho không vô tình cho phép một phiên bản cũ trở lại.

## 8. Cách 3 — Điều phối load và invalidate theo khóa

Khi chỉ có một instance hoặc một cache cục bộ, có thể đồng bộ các thao tác theo khóa:

- Reader lấy một **token/generation** trước khi tải, rồi kiểm tra token khi chuẩn bị publish.
- Writer cập nhật dữ liệu nguồn và xác định mốc invalidation rõ ràng.
- Các đoạn sửa cache và token dùng chung cơ chế đồng bộ; không để kiểm tra và PUT bị chen ngang.
- Reader phát hiện thay đổi phải loại kết quả cũ khỏi cache và có thể tải lại nếu hợp đồng nhất quán yêu cầu.

**Single-flight** (nhiều request cùng khóa chia sẻ một lần tải) giảm lượng truy vấn nguồn khi miss, đặc biệt khi TTL hết hạn hoặc cache bị xóa hàng loạt. Nhưng single-flight **không tự bảo vệ khỏi invalidation**: một loader duy nhất vẫn có thể trả `V1` và ghi lại sau khi Writer đã invalidate nếu không kiểm tra generation.

**Khóa phân tán** cũng không phải lời giải tự động. Nếu khóa có thời hạn thuê (*lease*) và chủ giữ khóa bị chậm quá lâu, một chủ khác có thể cập nhật dữ liệu rồi chủ cũ tiếp tục ghi muộn. Cần fencing token hoặc điều kiện version tại điểm ghi, tùy mức nhất quán.

Giữ một mutex xuyên suốt một truy vấn database kéo dài có thể tránh một số xen kẽ trong cùng tiến trình, nhưng tăng độ trễ, giảm đồng thời và khó áp dụng nhiều replica. Thường nên giữ đoạn đồng bộ **ngắn** tại điểm kiểm tra version và publish.

## 9. Cách 4 — Commit trước, phát invalidation tin cậy sau

Với cache-aside, quy tắc có ích là **thay đổi nguồn dữ liệu thành công trước rồi vô hiệu hóa cache**. Tuy nhiên, sau commit có thể mất mạng hoặc tiến trình crash trước khi gửi sự kiện invalidation.

Một giải pháp vận hành là **transactional outbox**:

```mermaid
flowchart LR
    A["Yêu cầu cập nhật"] --> B["Database transaction"]
    B --> C["Ghi bản ghi V2"]
    B --> D["Ghi outbox event K/version"]
    C --> E["COMMIT cùng giao dịch"]
    D --> E
    E --> F["Publisher đọc outbox"]
    F --> G["Phát invalidation / generation"]
    G --> H["Các cache nhận và xử lý sự kiện"]
```

Khi cập nhật bản ghi và ghi thông tin sự kiện trong **cùng giao dịch database**, hệ thống có thể phục hồi ý định phát invalidation sau khi tiến trình gửi gặp sự cố. Consumer cần xử lý sự kiện trùng, sai thứ tự và bị trì hoãn: dùng **version hoặc generation** giúp loại sự kiện cũ và chống các lệnh đến muộn.

Outbox **không tự loại bỏ** cuộc đua stale fill ở mục 3. Nó tăng độ tin cậy việc phát invalidation, còn hàng rào version/generation bảo vệ việc publish dữ liệu cũ sau khi invalidation đã được áp dụng. Nếu yêu cầu mạnh, cần phối hợp cả hai và xác định mốc hoàn tất cập nhật.

### Phương pháp "xóa hai lần" có đủ không?

Một mẹo đôi khi được nhắc tới là:

```text
1. Invalidate K
2. Update database và commit V2
3. Chờ một khoảng thời gian
4. Invalidate K lần nữa
```

Lần xóa thứ hai có thể quét sạch `V1` mà reader đã nạp lại trong khoảng chờ, nên đây là **biện pháp giảm xác suất lỗi**. Nhưng nếu reader tải rất chậm và PUT `V1` **sau lần xóa thứ hai**, lỗi vẫn xảy ra. Khoảng chờ cố định không bảo đảm mọi request cũ đã kết thúc, nhất là khi có timeout, retry, GC pause hoặc sự cố mạng.

Vì vậy, không coi *delayed double delete* là bằng chứng nhất quán mạnh. Nếu sử dụng, phải nêu rõ mức bảo đảm và kết hợp kiểm soát version khi cần.

## 10. Áp dụng với Caffeine

Caffeine là cache trong tiến trình Java, có API như `getIfPresent`, `get(K, mappingFunction)`, `put`, `invalidate` và `asMap()`. Ví dụ minh họa:

```java
Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

String key = "SKU-42";
ProductDto value = products.getIfPresent(key);
if (value == null) {
    ProductDto loaded = repository.findBySku(key);
    products.put(key, loaded);
}

// Một luồng khác có thể chạy:
products.invalidate(key);
```

Đoạn mã **cố tình đơn giản để chỉ ra race**: thao tác `repository.findBySku` có thể hoàn thành sau `invalidate`. Thêm `expireAfterWrite` chỉ giới hạn thời gian cache giữ mục, chưa ngăn stale fill.

### Khi nào `cache.get(key, loader)` giúp ích?

Caffeine có cơ chế tính toán/nạp dữ liệu cho cùng khóa với mức đồng bộ nhất định; cách dùng phù hợp có thể giảm việc nhiều thread cùng tải một khóa. Nhưng **đừng suy từ việc dùng loader rằng cache đã đồng bộ nguyên tử với commit database** hoặc rằng mọi phiên bản đã ngăn được race với các lệnh invalidation. Hãy kiểm tra hợp đồng của API và kết quả dưới tình huống read/load/invalidate đồng thời.

Đối với **một tiến trình**, có thể dùng cấu trúc khóa theo `K` và `asMap().compute(...)` hoặc cơ chế đồng bộ phù hợp để phối hợp sửa metadata và giá trị; nếu dùng hai cấu trúc riêng (map version và cache), phải bảo đảm đoạn kiểm tra + ghi được đồng bộ với thao tác tăng version + invalidate. **`ConcurrentHashMap` cho từng thao tác riêng là thread-safe chưa đủ** để làm chuỗi nhiều bước trở thành nguyên tử.

Nếu chạy nhiều replica, mỗi Caffeine cache là bản sao riêng. Cần một cơ chế lan truyền invalidation/version, hoặc chấp nhận một cửa sổ dữ liệu cũ có giới hạn. Mutex cục bộ ở App A không điều phối các yêu cầu của App B.

## 11. Áp dụng với Redis

Redis thường làm cache dùng chung qua mạng. Với cache-aside:

```redis
# Ví dụ lệnh đọc/ghi cache bình thường:
GET product:SKU-42
SET product:SKU-42 "{\"price\":1590000,\"version\":41}" EX 120

# Sau khi database đã thay đổi:
DEL product:SKU-42
```

Từng lệnh Redis được thực thi nguyên tử theo phạm vi lệnh, nhưng **chuỗi GET → đọc database → SET** không phải một giao dịch nguyên tử với database và `DEL`. Một request đọc nguồn chậm vẫn có thể thực hiện `SET` sau `DEL`.

### Dùng thế hệ khóa với Redis

Một ý tưởng:

```text
Đọc:
  epoch0 = Redis.GET(epochKey(K))
  value  = database.read(K)
  Redis.atomicIf(epochKey(K) == epoch0):
      SET cacheValue(K) = value

Invalidate:
  Redis.atomic:
      INCR epochKey(K)
      DEL cacheValue(K)
```

Đây là **mã giả về tính nguyên tử**, không phải cú pháp Redis chạy trực tiếp. Phần so sánh `epochKey` và `SET` cần thực hiện trong một script/giao dịch hoặc cơ chế tương đương. Phần `INCR` và `DEL` phải tuân theo cùng ranh giới loại trừ. Với Redis Cluster, các khóa trong một thao tác nguyên tử nhiều khóa thường cần nằm ở **cùng hash slot**; không thể tùy ý viết script xuyên shard rồi mặc định có tính nguyên tử toàn cluster.

**Tính đúng đắn phụ thuộc vòng đời epoch:** nếu `epochKey` bị xóa, hết TTL hoặc bị eviction trong lúc loader cũ đang chạy, một phép so sánh không cẩn thận có thể cho phép ghi lại bản cũ. Cần định nghĩa namespace, thời gian sống fence, cách reset sau restart và giới hạn quyền truy cập, hoặc chuyển sang version nguồn bền vững.

### Chỉ dùng `WATCH` có đủ không?

`WATCH` kết hợp `MULTI/EXEC` có thể thực hiện cập nhật có điều kiện dựa trên khóa Redis thay đổi. Nhưng ứng dụng vẫn phải thiết kế **đúng khóa cần theo dõi**, cách retry, tính nhất quán khi khóa bị expiration, và khoảng thời gian database được đọc ở ngoài Redis. Nó không biến Redis và database thành một giao dịch phân tán duy nhất.

## 12. Áp dụng với Spring Cache

Spring Cache cung cấp cách khai báo cache qua `@Cacheable`, `@CachePut` và `@CacheEvict`. Ví dụ:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto getProduct(String sku) {
    return repository.findBySku(sku);
}

@CacheEvict(cacheNames = "products", key = "#sku")
public void invalidateProduct(String sku) {
    // Được gọi qua Spring cache interceptor.
}
```

Một lần gọi `getProduct` có thể đi theo đường **miss → chạy phương thức để đọc nguồn → đưa kết quả vào cache**. Nếu luồng cập nhật gọi `invalidateProduct` trong lúc phương thức đang đọc nguồn, bản cache cũ có thể xuất hiện trở lại tùy thứ tự và cơ chế provider.

Các điểm cần kiểm tra:

1. **`@Cacheable(sync = true)`** có thể yêu cầu provider đồng bộ nhiều lần nạp cùng khóa, nếu provider hỗ trợ. Nó chủ yếu giải quyết **load trùng khi miss**, không tự bảo đảm thứ tự với commit database và `@CacheEvict`.
2. **`@CacheEvict(beforeInvocation = false)`** mặc định xử lý eviction sau khi phương thức hoàn thành thành công; không đồng nghĩa với **sau database commit** trong mọi cấu hình transaction.
3. Cơ chế proxy/interceptor có thể bị bỏ qua nếu gọi nội bộ trong cùng bean theo cấu hình proxy thông thường.
4. Cùng một tên vùng có thể dựa trên **Caffeine trong từng JVM** hoặc **Redis dùng chung**; phạm vi invalidation do `CacheManager` và provider quyết định.
5. **`@Transactional` và `@CacheEvict` không tự tạo một giao dịch nguyên tử giữa database và cache.** Nếu nghiệp vụ cần phát invalidation sau commit tin cậy, hãy thiết kế sự kiện hậu commit/outbox và version barrier phù hợp.

Để chặn stale fill chặt chẽ, có thể cần một lớp dịch vụ cache riêng quản lý generation hoặc version, thay vì trông đợi chỉ một annotation giải quyết toàn bộ quan hệ đồng thời giữa nguồn và cache.

## 13. Chọn giải pháp theo mức rủi ro

| Tình huống | Mức chấp nhận dữ liệu cũ | Cách thiết kế nên cân nhắc |
| --- | --- | --- |
| Trang danh mục nội dung công khai | Chấp nhận cũ vài chục giây | Cache-aside, TTL cố định, invalidation sau commit, theo dõi độ cũ |
| Giá bán hiển thị | Cần giảm giá cũ, nhưng nguồn là nơi tính tiền | Version dữ liệu, invalidation tin cậy, kiểm tra lại giá tại giao dịch quan trọng |
| Dữ liệu hồ sơ của người vừa sửa | Cần read-your-writes | Route đọc có version hoặc nguồn xác nhận, bảo vệ cache fill đến muộn |
| Quyền truy cập | Có thể yêu cầu hiệu lực ngay | Kiểm tra ở nguồn có thẩm quyền hoặc giao thức nhất quán được chứng minh; không chỉ tin TTL |
| Cache phân tán nhiều tầng | Có rủi ro sự kiện trễ ở từng tầng | Thế hệ khóa/phiên bản chung, lan truyền sự kiện có khả năng khôi phục, kiểm tra mỗi tầng |
| Kết quả tính toán đắt trên dữ liệu cố định | Có thể tái tạo và ít thay đổi | Single-flight để giảm stampede, TTL/invalidation khi đầu vào đổi |

Khi muốn **không bao giờ trả phiên bản cũ sau một mốc commit đã xác nhận**, thiết kế phải định nghĩa chính xác mốc đó, cách đọc version từ nguồn, cách bảo vệ cập nhật chéo và cách xử lý khi một thành viên mạng bị phân vùng. Không có tổ hợp `DEL` và `TTL` đơn giản nào tự cho bảo đảm này.

## 14. Quan sát và thử nghiệm cuộc đua

Race hiếm khi lộ ra trong các bài test tuần tự. Cần chủ động tạo **điểm tạm dừng** trong luồng đọc nguồn để tái hiện thứ tự:

```text
Setup:
    DB[K] = {value: V1, version: 41}
    cache.invalidate(K)

Thread R:
    cache MISS
    loaded = DB.read(K)       // V1, version 41
    pauseBeforeCachePut()     // tạm dừng tại đây

Thread W:
    DB.updateAndCommit(K, V2, version 42)
    invalidateAndAdvanceFence(K)

Thread R:
    resume()
    attemptCachePut(loaded)

Assert:
    Không tồn tại cache entry V1 được xem là hợp lệ
    trong epoch/version đã công bố sau cập nhật.
```

Nếu hệ thống cần bảo đảm cả **response freshness**, hãy kiểm tra Reader không trả `V1` trong các trường hợp thuộc phạm vi cam kết; việc chỉ assert cache không còn `V1` là chưa đủ.

Thử thêm các tình huống:

- **Nhiều loader:** R1 tải `V1` chậm, R2 tải `V2` nhanh; hoàn tất R1 sau R2.
- **Invalidate bị mất:** database commit nhưng không gửi được sự kiện; consumer hồi phục nhờ outbox.
- **Invalidate đến trễ hoặc ngược thứ tự:** version 42 đến trước sự kiện version 41.
- **L1/L2:** xóa Redis khi cache Caffeine ở một replica còn bản cũ.
- **Timeout/GC pause:** loader giữ token cũ lâu hơn TTL của metadata hàng rào.
- **Đọc theo replica DB:** một replica nguồn cập nhật chậm, loader đọc bản cũ sau khi primary đã commit; version hoặc read routing phải tính tới replication lag.

### Chỉ số nên đo

| Chỉ số | Điều muốn biết |
| --- | --- |
| `cache_stale_fill_rejected_total` | Bao nhiêu lần loader cũ bị fence/version chặn |
| `cache_version_regression_total` | Có thao tác nào cố hạ version cache? |
| `invalidation_lag_ms` | Mất bao lâu từ commit nguồn tới các cache nhận invalidation? |
| `cache_served_stale_total` / `data_age_ms` | Có trả dữ liệu cũ vượt giới hạn nghiệp vụ không? |
| `cache_hit_rate` và `source_qps` | Cơ chế chống race làm thay đổi hiệu quả cache ra sao? |
| `cache_loader_inflight` / `load_duration_ms` | Có nhiều loader chậm làm tăng cửa sổ race không? |
| `invalidation_failures_total` / `outbox_backlog` | Có bỏ sót hoặc chậm xử lý sự kiện cập nhật không? |
| `generation_mismatch_total` | Các bản sao hoặc tầng cache có đang dùng thế hệ khác nhau không? |

**Không chỉ đo số lần `DEL` thành công.** Với race này, lệnh xóa có thể thành công 100% nhưng giá trị cũ vẫn quay lại. Phải kiểm tra **phiên bản giá trị được lưu và được trả về** sau các mốc cập nhật.

## 15. Những nhầm lẫn cần tránh

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Invalidate sau commit thì không thể có stale cache.” | Loader đã đọc `V1` trước commit vẫn có thể PUT sau invalidate. |
| “Cache miss luôn đọc bản mới nhất.” | Nguồn có replica lag hoặc giao dịch đang diễn ra; phải hiểu bảo đảm đọc nguồn. |
| “TTL ngắn giải quyết hoàn toàn cuộc đua.” | TTL chỉ giới hạn tồn tại theo chính sách; không ngăn PUT cũ. |
| “So sánh version với mục hiện có là đủ.” | Nếu cache trống sau DEL, cần fence/watermark hoặc version nguồn phù hợp. |
| “Check epoch rồi PUT là an toàn.” | Nếu không nguyên tử với invalidation, một invalidate vẫn chen vào giữa. |
| “Single-flight ngăn stale fill.” | Nó gộp các loader trùng; loader còn lại vẫn có thể mang `V1`. |
| “Dùng Redis nghĩa là mọi replica Java đã được invalidate.” | Redis L2 không tự xóa các L1 Caffeine riêng. |
| “Outbox giải quyết mọi race.” | Outbox bảo vệ việc phát sự kiện; cần thêm cơ chế kiểm soát publish dữ liệu cũ. |
| “Không PUT bản cũ là đủ để bảo đảm phản hồi mới.” | Reader có thể vẫn đang cầm `V1` và trả cho client. |

## 16. Tự kiểm tra

**Câu 1.** Reader đọc `V1` từ database, Writer commit `V2` và xóa cache, rồi Reader mới PUT `V1`. Lệnh nào gây giá trị cũ quay lại? Lệnh invalidate có nhất thiết thất bại không?

**Câu 2.** Vì sao chuyển từ “xóa trước khi cập nhật nguồn” sang “commit nguồn rồi xóa” vẫn chưa loại bỏ mọi stale fill?

**Câu 3.** Với `epoch(K) = 10`, Reader bắt đầu tải ở epoch 10. Sau đó Writer tăng epoch lên 11. Reader cần làm gì khi chuẩn bị PUT? Nếu Reader vẫn phải trả một phản hồi đáp ứng read-your-writes thì cần cân nhắc thêm gì?

**Câu 4.** Khi cache vừa bị xóa, liệu chỉ kiểm tra `loadedVersion >= cachedVersion` có đủ để ngăn dữ liệu cũ ghi lại? Vì sao?

**Câu 5.** Vì sao `@Cacheable(sync = true)` hoặc mutex chỉ trong App A không bảo đảm nhất quán toàn bộ các replica?

**Câu 6.** Trong Redis, có thể dùng `GET epoch` rồi `SET value` ở hai lệnh độc lập mà khẳng định không còn race không?

**Câu 7.** Outbox bảo vệ vấn đề nào, và vì sao hệ thống vẫn có thể cần generation hoặc data version?

**Đáp án gợi ý:**

1. Lệnh PUT `V1` đến muộn; invalidate có thể đã hoàn thành đúng ở thời điểm chạy.
2. Loader đã đọc `V1` trước commit có thể hoàn thành sau invalidate và ghi lại.
3. Không được PUT vào thế hệ mới; nếu cần response mới, phải kiểm chứng và có thể tải lại thay vì trả `V1`.
4. Không đủ khi không có mục để so sánh; phải giữ version tối thiểu, tombstone hoặc hàng rào khác.
5. Single-flight hoặc khóa cục bộ không kiểm soát thứ tự commit/invalidation ở những tiến trình khác.
6. Không; invalidation có thể xen vào giữa kiểm tra và ghi. Cần kiểm tra + ghi nguyên tử cùng phạm vi.
7. Outbox giúp không làm mất ý định phát invalidation sau commit; generation/version giúp chặn loader cũ được publish sau khi thay đổi đã có hiệu lực.

Khi thiết kế cache cho **DATA_CACHING**, hãy xác định **giá trị đến từ phiên bản nguồn nào**, **mốc invalidation xảy ra khi nào** và **điều kiện nào cho phép một loader ghi cache**. Kiểm soát được ba yếu tố này giúp tránh tình huống xóa cache thành công nhưng dữ liệu cũ lại xuất hiện, đồng thời vẫn có thể đo và tối ưu độ trễ, tải nguồn và dung lượng một cách có cơ sở.
