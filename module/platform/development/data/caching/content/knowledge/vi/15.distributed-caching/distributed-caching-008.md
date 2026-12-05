# Đánh đổi nhất quán và tính sẵn sàng khi phân vùng mạng

## 1. Vì sao cache phân tán gặp bài toán khó hơn cache cục bộ?

Trong một ứng dụng đơn tiến trình, cache Caffeine nằm cùng JVM với phần lớn logic đọc dữ liệu. Khi chuyển sang **cache phân tán**, nhiều tiến trình hoặc dịch vụ dùng một lớp cache chung như Redis, có thể kèm các bản sao Redis, các cache L1 riêng trên từng JVM và hệ thống nguồn dữ liệu ở một cụm khác. Kết nối giữa những thành phần này không phải lúc nào cũng đáng tin cậy.

Giả sử hệ thống bán hàng có hai ứng dụng:

```text
App A / Caffeine L1 ----+
                       +---- Redis L2 ---- Database
App B / Caffeine L1 ----+
```

Giá của sản phẩm `SKU-42` vừa được cập nhật từ `V41` lên `V42` ở database. Lúc đó, mạng giữa App B và Redis bị ngắt, trong khi App B vẫn còn mục `V41` ở L1. Nếu App B tiếp tục trả `V41`, hệ thống có thể phục vụ được request nhưng dữ liệu cũ. Nếu App B bắt buộc phải xác nhận phiên bản mới qua Redis hoặc nguồn có thẩm quyền trước khi trả, request có thể thất bại khi không có đường mạng phù hợp.

Đây là **đánh đổi giữa tính nhất quán và tính sẵn sàng khi phân vùng mạng**. Bài thuộc chương **Cache phân tán** của module **DATA_CACHING**, với mục tiêu giảm độ trễ, giảm tải nguồn, nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Ta sẽ phân tích lựa chọn theo nghiệp vụ và cách quan sát chúng khi dùng Redis, Caffeine và Spring Cache.

Sau bài học, bạn cần:

1. Giải thích đúng **Consistency, Availability, Partition tolerance** của định lý CAP, không nhầm với TTL hay ACID.
2. Nhận biết một **network partition** khiến những thành phần nào mất khả năng liên lạc và những giá trị cache nào vẫn còn khả dụng.
3. Chọn chính sách **fail-open, fail-closed, stale fallback hoặc đọc nguồn có giới hạn** theo mức chấp nhận dữ liệu cũ.
4. Hiểu các giới hạn của Redis replication/failover, cache L1 cục bộ và thông báo invalidation giữa các instance.
5. Dùng version/generation, invalidation tin cậy, fencing và thử nghiệm lỗi để diễn đạt và kiểm tra bảo đảm nhất quán.

## 2. Định nghĩa CAP trong phạm vi một hệ thống dữ liệu phân tán

Định lý **CAP** phát biểu rằng khi có **phân vùng mạng** giữa các thành phần của một hệ thống phân tán, không thể đồng thời bảo đảm cả **consistency theo nghĩa CAP** và **availability theo nghĩa CAP** cho mọi thao tác trong phạm vi đang bị chia cắt.

| Thuộc tính | Ý nghĩa cần hiểu đúng |
| --- | --- |
| **C — Consistency** | Thường được diễn giải là **linearizability**: thao tác đọc/ghi quan sát hệ thống như một bản dữ liệu duy nhất, với thứ tự phù hợp thời gian thực; một lần đọc sau một lần ghi đã hoàn tất không được trả một giá trị đi ngược bảo đảm đó |
| **A — Availability** | Mọi yêu cầu gửi đến một nút **không bị lỗi** đều được đáp ứng bằng kết quả theo hợp đồng, trong hữu hạn thời gian; không thể gọi một lỗi từ chối là đáp ứng khả dụng theo nghĩa CAP |
| **P — Partition tolerance** | Hệ thống vẫn phải có cách hoạt động khi các nút bị mất hoặc gián đoạn liên lạc do mạng, dù bản thân các nút có thể vẫn sống |

**CAP không có nghĩa mọi hệ thống chỉ được chọn đúng hai chữ cái một lần cho mãi mãi.** Trong điều kiện mạng bình thường, một triển khai có thể cung cấp cả đọc/ghi nhất quán và độ sẵn sàng cao. **Khi phân vùng thực sự xảy ra**, nó phải quyết định những thao tác nào được tiếp tục và những thao tác nào phải chờ/từ chối nếu vẫn muốn giữ bảo đảm nhất quán mạnh.

### 2.1. C của CAP không đồng nghĩa với mọi loại "nhất quán"

Trong thực hành caching, từ *nhất quán* còn được dùng cho nhiều mục tiêu:

- **Cache coherence:** L1/L2 và database có hội tụ về cùng một giá trị hay không.
- **Freshness:** dữ liệu được trả có mới trong giới hạn nghiệp vụ cho phép hay không.
- **Read-your-writes:** sau khi người dùng ghi phiên bản `42`, lượt đọc tiếp theo của họ không thấy `41`.
- **Monotonic reads:** đã nhìn thấy `42` thì không bị trả lùi xuống `41`.
- **Snapshot consistency:** một tập nhiều khóa được đọc thuộc cùng một snapshot logic.
- **ACID consistency:** các ràng buộc database được giữ qua transaction.

Những thuộc tính này **không đồng nhất** với linearizability trong CAP. Ví dụ, một hệ thống eventual consistency có thể đạt monotonic reads trong một phiên nếu truyền watermark phiên bản, nhưng vẫn chưa trở thành một hệ thống linearizable toàn cục. Ngược lại, một cache có TTL 30 giây không vì thế được bảo đảm "nhất quán 30 giây" nếu loader có thể ghi lại dữ liệu cũ hoặc nguồn đọc có replica lag.

### 2.2. Không đánh đồng "trả HTTP 200" với availability đúng nghĩa

Nếu ứng dụng vẫn trả HTTP 200 bằng một giá trị cũ, nó có thể **sẵn sàng phục vụ theo hợp đồng cho phép stale**. Nếu hợp đồng yêu cầu giá chính xác tại thời điểm thanh toán, trả giá cũ với HTTP 200 không phải là một thành công hợp lệ. Tính sẵn sàng phải được định nghĩa **cùng hợp đồng đúng đắn của thao tác**.

## 3. Phân vùng mạng có thể xảy ra ở đâu?

Không cần toàn bộ trung tâm dữ liệu ngừng hoạt động mới có network partition. Một vài đường truyền bị lỗi đã đủ tạo ra các trạng thái khác nhau.

```mermaid
flowchart LR
    U["Client"] --> A["App A / L1"]
    U --> B["App B / L1"]
    A --> R1["Redis primary"]
    B -. "Mất kết nối" .-> R1
    R1 -. "Replication gián đoạn" .-> R2["Redis replica"]
    A --> DB["Database"]
    B --> DB
    W["Writer"] --> DB
    W -. "Invalidation event có thể đến trễ" .-> B
```

Các loại lỗi cần phân biệt:

| Mất kết nối | Điều còn có thể hoạt động | Nguy cơ |
| --- | --- | --- |
| App B không đến được Redis | B có thể còn L1 hoặc kết nối DB riêng | L1 stale, miss dồn vào DB, đọc/ghi cache không hội tụ |
| Redis primary và replica mất liên lạc | Một bên vẫn có dữ liệu cũ; quá trình failover tùy cơ chế cụm | Replication lag, khác biệt phiên bản, mất một số ghi đã được ACK trong tình huống failover |
| Kênh event invalidation bị chia cắt | Redis có thể đã xóa mục, một số L1 vẫn hit | Không phải mọi replica đều nhận update |
| Một vùng địa lý không tới được nguồn có thẩm quyền | Dịch vụ vùng đó có thể trả nội dung cache địa phương | Dữ liệu có thể vượt ngưỡng stale; ghi mới không thể xác nhận |
| Kết nối chậm/packet loss thay vì mất hẳn | Thao tác có thể vẫn hoàn tất nhưng trễ | Timeout, retry và duplicate load; không biết lệnh trước có được áp dụng |

**Mạng chậm và mạng bị phân vùng có thể khó phân biệt bằng timeout.** Ở thời điểm một request hết hạn, client thường chỉ biết mình **chưa nhận được phản hồi**; nó chưa chắc biết thao tác đã được server thực hiện hay chưa. Việc retry một lệnh ghi hoặc invalidation phải có quy tắc idempotency/version thích hợp.

## 4. Hai lựa chọn cơ bản khi không thể xác thực dữ liệu mới

Giả sử database đã commit `V42`, nhưng App B bị cô lập và chỉ giữ `V41`.

```mermaid
flowchart TD
    A["Request GET sản phẩm K ở App B"] --> B{"L1 có bản đủ mới đã chứng minh?"}
    B -->|Có| C["Trả bản hợp lệ"]
    B -->|Không hoặc không biết| D{"Có kết nối tới nguồn đủ thẩm quyền?"}
    D -->|Có| E["Đọc nguồn trong deadline và budget"]
    D -->|Không| F{"Nghiệp vụ cho phép stale có giới hạn?"}
    F -->|Có, giá trị còn trong giới hạn| G["Trả stale fallback kèm theo dõi"]
    F -->|Không| H["Từ chối / lỗi khả dụng theo hợp đồng"]
    E --> I{"Nguồn trả version hợp lệ?"}
    I -->|Có| C
    I -->|Không| F
```

### 4.1. Ưu tiên availability: phục vụ bản cũ có kiểm soát

Với nội dung ít nhạy như ảnh đại diện công khai, danh mục tin tức hoặc gợi ý sản phẩm, có thể cho phép bản cũ trong **giới hạn độ tuổi** đã công bố:

- Ưu tiên L1 khi bản cache còn đủ trẻ theo chính sách fallback.
- Nếu Redis L2 mất kết nối, không bắt mỗi request buộc phải tải DB.
- Có thể bật **stale-while-revalidate**, nhưng refresh nền cũng phải có deadline và giới hạn tải.
- Khi kết nối phục hồi, dùng invalidation/version để cache hội tụ về nguồn.

Đây là lựa chọn tăng khả năng phục vụ **đổi lấy nguy cơ trả dữ liệu cũ**. Điều kiện cần là nghiệp vụ thực sự chấp nhận giá trị cũ và giới hạn được đo/giám sát.

### 4.2. Ưu tiên consistency: từ chối hoặc chờ khi không có xác nhận

Với quyền truy cập, hạn mức tín dụng, giá chốt đơn hoặc giao dịch quan trọng, một bản cache không được xác nhận có thể không đủ tin cậy:

- Nếu không kiểm tra được nguồn có thẩm quyền hoặc version tối thiểu, **không trả giá trị cũ như thể chắc chắn đúng**.
- Có thể chờ trong một deadline ngắn hoặc truy cập tuyến đọc có bảo đảm mạnh hơn, nếu còn đường mạng.
- Hết deadline hoặc không có quorum/điểm xác thực cần thiết thì trả lỗi rõ ràng, thay vì sinh kết quả nghiệp vụ sai.
- Ghi nhận lỗi availability và thiết kế trải nghiệm retry phù hợp.

Đây là **fail-closed theo yêu cầu độ đúng**: người dùng có thể tạm không thực hiện được thao tác, nhưng tránh công bố một quyết định không được xác thực.

### 4.3. Lựa chọn nằm ở từng thao tác, không ở nhãn cả hệ thống

Một hệ thống bán hàng có thể:

- Cho phép trang danh mục hiển thị mô tả sản phẩm cũ tối đa một khoảng ngắn.
- Yêu cầu xác minh tồn kho và giá tại bước thanh toán.
- Từ chối thay đổi quyền truy cập nếu không xác thực được nguồn chính.

Đó là ba chính sách khác nhau trong **cùng ứng dụng**, không phải một lựa chọn "AP hay CP" áp dụng mù cho mọi route.

## 5. Bảng chính sách theo độ quan trọng của dữ liệu

| Dữ liệu / thao tác | Có thể trả stale khi bị partition? | Chính sách tham khảo |
| --- | --- | --- |
| Tin tức công khai, gợi ý đọc thêm | Có thể, trong giới hạn độ cũ đã công bố | L1 stale fallback, refresh có giới hạn, ghi metric độ cũ |
| Danh mục sản phẩm hoặc nội dung mô tả | Tùy nghiệp vụ | Phục vụ bản cũ có nhãn nếu không quyết định giao dịch |
| Giá sản phẩm trên trang giới thiệu | Tùy ràng buộc | Có thể stale để hiển thị nhưng giá thanh toán phải xác minh lại |
| Giá chốt giao dịch, tồn kho dành riêng | Thường không khi yêu cầu tính chính xác | Kiểm tra nguồn thẩm quyền; không có thì báo chưa thể hoàn tất |
| Quyền truy cập, trạng thái thu hồi quyền | Có thể gây rủi ro cao | Không mặc định tin cache cũ; xác minh theo chính sách bảo mật |
| Feature flag ít rủi ro | Tùy cờ và cách fail-safe | Có default/fallback được duyệt cho từng flag |
| Session hoặc token bảo mật | Phụ thuộc mô hình xác thực | Phân biệt token đã xác thực, thu hồi và chính sách hết hạn; không tùy tiện fail-open |

**Không thể dùng bảng này thay cho phân tích nghiệp vụ.** Chẳng hạn, một "feature flag" có thể chỉ đổi giao diện, nhưng cũng có thể bật cơ chế kiểm soát truy cập. Yêu cầu bảo mật và mức độ sai dữ liệu được phép mới quyết định fail-open hay fail-closed.

## 6. Một dòng thời gian thể hiện đánh đổi

Giả sử App A và App B mỗi nơi có L1, cùng dùng Redis và database:

| Mốc | Sự kiện | App A | App B |
| --- | --- | --- | --- |
| `t0` | Database và L1/L2 giữ `revision 41` | Đọc 41 | Đọc 41 |
| `t1` | Mạng B → Redis/event bị chia cắt | Kết nối bình thường | Chỉ còn L1 41 |
| `t2` | Writer commit `revision 42`, invalidation tới A/L2 | Có thể lấy 42 | Không biết 42 đã có |
| `t3` | Request đến A và B | Trả 42 theo hợp đồng | **Trả 41** nếu ưu tiên stale availability, hoặc **lỗi** nếu yêu cầu xác minh 42 |
| `t4` | B kết nối lại | A tiếp tục 42 | B cần catch-up hoặc kiểm tra version, bỏ 41 |

Ở `t3` không thể vừa yêu cầu B **trả ngay dữ liệu chắc chắn mới nhất** vừa cho phép B hoạt động độc lập dù **không có đường liên lạc cần thiết để biết bản 42**. Muốn tăng availability, có thể nới hợp đồng thành "cho phép stale tối đa X" hoặc cấp cho B một snapshot đã xác minh có giới hạn từ trước; nhưng đó là một **hợp đồng khác**.

### Đừng suy rằng đã nhận event là toàn hệ thống đã cập nhật

Nếu Writer phát "invalidate K", App A nhận, App B không nhận vì bị phân vùng, thao tác phát thành công **không** đồng nghĩa tất cả L1 đã bị xóa. Đối với hệ thống cần giới hạn stale, B phải có cơ chế phát hiện đã bỏ lỡ sự kiện, kiểm tra revision/generation hiện hành khi reconnect hoặc sau thời hạn phải xác thực lại.

## 7. Redis replication và failover: điều gì có thể xảy ra?

Redis hỗ trợ nhiều kiểu triển khai như standalone, replication với replica, Sentinel và Redis Cluster. **Không nên gán nhãn CP/AP tuyệt đối cho mọi cấu hình Redis**: hành vi phụ thuộc kiến trúc, routing của client, chính sách failover, số bản sao và trạng thái mạng.

### 7.1. Sao chép bất đồng bộ và khả năng mất ghi đã ACK

Trong cấu hình Redis replication thông thường, dữ liệu được sao chép **bất đồng bộ** từ primary sang replica. Ví dụ:

```text
t0  Primary ghi K = V42, trả ACK cho client.
t1  Replica vẫn đang giữ K = V41.
t2  Mạng giữa primary và replica bị ngắt.
t3  Cơ chế failover chọn replica chưa nhận V42 làm primary mới.
t4  Client đọc K ở primary mới và có thể thấy V41.
```

Đây là một **tình huống có thể xảy ra**, không phải khẳng định mọi lần failover đều mất ghi. Nếu client được phép đọc từ replica trước failover, nó cũng có thể quan sát replication lag. Cần kiểm thử kiến trúc thực, chứ không chỉ suy từ việc Redis có replica là "đồng bộ tức thời".

### 7.2. `WAIT` giúp gì, không giúp gì?

Redis có lệnh `WAIT` để client yêu cầu chờ một số replica xác nhận đã nhận các write trước đó trên **kết nối tương ứng**, trong thời gian giới hạn.

```redis
# Ví dụ minh họa, không phải giao dịch với database nguồn:
SET product:SKU-42 "{\"revision\":42,\"priceVnd\":1690000}" EX 120
WAIT 1 200
```

`WAIT 1 200` yêu cầu đợi tối đa khoảng 200 ms để một replica xác nhận tiến độ sao chép của các write liên quan; kết quả trả về là **số replica đã xác nhận**, có thể ít hơn số yêu cầu. Ứng dụng phải **kiểm tra số trả về** nếu muốn đưa nó vào hợp đồng.

Tuy nhiên, `WAIT` **không tự biến Redis thành kho dữ liệu linearizable hoặc bền vững tuyệt đối khi failover**. ACK sao chép không thay thế giao thức commit đồng thuận, không là commit của database nghiệp vụ, và không loại mọi tình huống mất dữ liệu khi sự cố. Đừng lấy một lần `WAIT` thành bảo đảm không bao giờ trả dữ liệu cũ.

### 7.3. Redis Cluster khi bị partition

Redis Cluster có phân chia hash slot và cơ chế phát hiện lỗi/failover. Khi các node hoặc slot không sẵn sàng, một số thao tác có thể gặp lỗi, timeout hoặc không được phục vụ, tùy trạng thái cụm và cấu hình. Điều này khác với việc "cứ mất mạng thì mọi replica đều được phép ghi độc lập".

Đặc biệt:

- Không giả định một replica mặc nhiên chấp nhận write nghiệp vụ khi không liên lạc được primary.
- Không giả định mọi client đều có cùng đường đến primary hoặc thấy cùng failover tại cùng thời điểm.
- Nếu dùng đường đọc từ replica, phải hiểu rằng dữ liệu đọc **có thể chậm hơn primary**.
- Những khóa Redis thuộc nhiều shard không tự tham gia một giao dịch nguyên tử toàn cluster.

Nếu Redis đang được dùng như **cache có thể tái tạo**, nhiều hệ thống ưu tiên khôi phục bằng miss và nạp từ database hơn là cố biến Redis thành nguồn sự thật. Nhưng nếu Redis là nơi duy nhất chứa dữ liệu quan trọng, chiến lược eviction/TTL/failover và bảo đảm durability phải được xem xét như một bài toán riêng.

## 8. Caffeine L1 khi Redis L2 không truy cập được

Một mô hình phổ biến:

```mermaid
flowchart LR
    U["Request"] --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["Database"]
    L1 -. "L2 lỗi mạng" .-> X["Stale fallback hoặc nguồn xác thực"]
```

Khi L2 mất kết nối, L1 có thể tiếp tục trả dữ liệu **đã tồn tại trong RAM**. Điều này tốt cho availability nhưng cần phân biệt:

1. **L1 hit vẫn nằm trong TTL:** chưa đủ để chứng minh dữ liệu đang mới nhất; invalidation có thể đã bị mất.
2. **L1 đã hết TTL:** Caffeine có thể không còn trả mục như hit hợp lệ; muốn stale fallback phải thiết kế lưu bản cũ và hard-stale limit riêng, không coi `getIfPresent` tự trả giá trị đã hết hạn.
3. **L1 miss:** nếu mọi request bypass Redis để gọi thẳng database, hệ thống có thể tạo cache stampede và làm sập nguồn.
4. **App A và App B giữ L1 khác nhau:** mỗi process có thông tin cục bộ; tăng availability bằng L1 không mặc nhiên tạo tính nhất quán giữa các process.

### 8.1. Soft TTL và hard stale limit

Nếu nghiệp vụ cho phép:

```text
softExpiry: thời điểm nên refresh lại dữ liệu
hardStaleUntil: mốc cuối cùng được phép phục vụ bản cache cũ

Nếu now <= softExpiry:
    trả mục nếu đáp ứng schema/version và quyền truy cập
Nếu softExpiry < now <= hardStaleUntil:
    có thể trả stale fallback khi nguồn lỗi theo hợp đồng
    đồng thời refresh nền với quota/deadline
Nếu now > hardStaleUntil:
    KHÔNG được trả stale như dữ liệu hợp lệ
```

Đây là **chính sách ứng dụng tự thiết kế**, không phải mọi Redis/Caffeine đều hỗ trợ sẵn hai mốc TTL. Nếu Caffeine/Redis đã xóa vật lý giá trị ở soft expiry thì không còn bản để fallback; cần chọn thời gian lưu vật lý và metadata hợp lý.

**Không dùng expire-after-access để kéo dài vô hạn độ cũ** nếu nghiệp vụ cam kết hard stale limit. Mốc giới hạn tuyệt đối cần được tính từ một điểm có nghĩa (ví dụ version/loadedAt đã kiểm chứng), không tự reset mỗi lần đọc.

## 9. Fail-open và fail-closed cần ghi rõ trong hợp đồng API

Một thiết kế có thể công bố:

```text
Endpoint: GET /catalog/products/{sku}
  Khi Redis/DB lỗi, chấp nhận bản cache đã xác thực
  có tuổi không quá 120 giây.
  Nếu không có bản phù hợp, trả 503 thay vì trả dữ liệu bịa.

Endpoint: POST /orders/confirm
  Không chấp nhận giá/tồn kho cũ chỉ từ cache.
  Khi không xác minh được nguồn thẩm quyền, trả lỗi có thể thử lại.
```

Giới hạn 120 giây chỉ là **ví dụ**, phải được nghiệp vụ duyệt. Không có con số mặc định chung cho mọi loại dữ liệu.

### Một hàm đọc có chính sách rõ ràng (mã giả)

```text
read(K, context):
    local = L1.getStoredEnvelopeIfAvailable(K)

    if local != null and local.meetsVersionAndHardRules(context):
        if local.isFresh():
            return local.value

    try:
        shared = L2.get(K, within = requestRemainingBudget)
        if shared != null and shared.meetsRequiredRevision(context):
            promoteToL1IfVersionAllows(shared)
            return shared.value
    catch NetworkError:
        recordCacheConnectivityFailure()

    if canReadAuthoritativeSourceWithinBudget(context):
        source = readSourceWithDeadlineAndConcurrencyLimit(K)
        if source.meetsContract(context):
            publishOnlyIfVersionAndGenerationStillValid(source)
            return source.value

    if context.policy.allowsStale
       and local != null
       and local.withinApprovedHardStaleWindow()
       and local.meetsPermissionAndMinRevision(context):
        recordStaleFallback()
        return local.value

    return UNAVAILABLE_OR_CONSISTENCY_ERROR
```

Đây là mã giả. Trong thực tế cần xử lý lỗi nguồn, cancellation, quyền truy cập, timeout và sự kiện ghi cache đến muộn; không có một `catch NetworkError` chung cho mọi client/driver. **Quan trọng:** nếu `minRevision` của request cao hơn L1, nhánh stale fallback cũng phải từ chối L1, dù vẫn nằm trong hard-stale window.

Nếu logic chỉ cần đọc nguồn khi Redis lỗi, hãy có **circuit breaker, semaphore, queue giới hạn và rate limit** ở đường fallback để tránh mọi request đồng loạt tấn công database.

## 10. Giữ read-your-writes và monotonic reads qua phân vùng

Giả sử khách hàng vừa đổi địa chỉ giao hàng thành `revision 42`. API cập nhật trả về version này. Sau đó request đọc được route sang App B, nơi L1 có `revision 41`.

Nếu nghiệp vụ yêu cầu **read-your-writes**, request đọc cần mang hoặc tra được ngưỡng tối thiểu:

```text
minRequiredRevision["shipping-address:user-7"] = 42

L1 revision 41  => KHÔNG hợp lệ
L2 revision 41  => KHÔNG hợp lệ
Nguồn revision 42 => hợp lệ

Nếu không truy cập được nguồn đủ mới:
  trả lỗi rõ ràng, không trả revision 41 như một thành công
```

**Phiên bản cần cùng phạm vi so sánh.** Nếu mỗi bản ghi cấp revision riêng, không so revision địa chỉ với revision sản phẩm để quyết định bản nào mới hơn. Nếu cần một snapshot trên nhiều khóa, phải dùng snapshot ID/commit position được nguồn xác định.

### Version watermark có được lưu ở cache đang bị partition không?

Nếu chỉ đặt `lastSeenRevision` vào Redis, lúc Redis mất kết nối ứng dụng có thể **không biết** người dùng đã thấy revision nào trước đó. Một số thiết kế truyền watermark trong token/request context đáng tin cậy hoặc lưu ở session có đường truy cập phù hợp. Nhưng:

- Không nên để client tự đặt version làm cơ sở cấp quyền.
- Không suy rằng version do một máy tự tăng đồng nghĩa thứ tự commit toàn hệ thống.
- Nếu session state cũng bị phân vùng, cam kết read-your-writes có thể phải từ chối thay vì giả vờ vẫn còn.

## 11. Ghi dữ liệu khi bị partition: cache không phải nguồn sự thật

Đối với cache-aside, **database thường là nguồn có thẩm quyền**. Khi ghi dữ liệu:

```text
1. Kiểm tra nghiệp vụ và UPDATE database trong transaction.
2. COMMIT thành công.
3. Phát thông tin cần invalidation / tăng version cache.
4. Những lần đọc tiếp theo nạp lại giá trị hợp lệ.
```

Nếu Redis không truy cập được sau bước 2, database có thể đã commit thành công dù cache chưa được xóa. Vì vậy không được:

- Tuyên bố "đã rollback database" khi chỉ có lỗi invalidate cache **sau commit**.
- Tự ghi dữ liệu quan trọng vào một cache cô lập rồi mặc định sẽ merge đúng khi kết nối hồi phục.
- Coi `DEL` gửi đi bị timeout là chắc chắn chưa chạy; nó có thể đã được Redis xử lý nhưng phản hồi bị mất.

### 11.1. Outbox giúp không bỏ sót invalidation

Một mô hình có thể dùng **transactional outbox**:

```mermaid
flowchart LR
    A["Transaction DB"] --> B["UPDATE K = revision 42"]
    A --> C["INSERT outbox: K, revision 42"]
    B --> D["COMMIT cùng transaction"]
    C --> D
    D --> E["Publisher gửi event có retry"]
    E --> F["L2 và các L1 áp dụng invalidation/version"]
```

Nếu transaction rollback, bản ghi outbox cũng rollback. Nếu DB commit nhưng tiến trình phát sự kiện bị ngắt mạng, ý định cập nhật cache **được lưu lại** để xử lý sau. Consumer phải idempotent; event revision 42 đến sau event revision 43 **không được hạ watermark**.

Outbox giải quyết **độ tin cậy của phát sự kiện**, không tự bảo đảm mọi replica đã áp dụng sự kiện ngay sau commit. Khoảng trễ và cách đọc khi event chưa tới vẫn phải được xác định theo hợp đồng.

### 11.2. Nếu hệ thống cho phép ghi offline?

Một số ứng dụng có chủ đích cho phép client/edge ghi khi không kết nối và hòa giải về sau. Đó là **mô hình đồng bộ dữ liệu riêng**, cần version vector, luật giải quyết xung đột, CRDT hoặc cơ chế nghiệp vụ thích hợp; không phải điều nhận được miễn phí từ việc dùng Redis cache. Với dữ liệu thanh toán hoặc tồn kho, không nên tự áp dụng last-write-wins dựa trên đồng hồ máy rồi giả định không mất cập nhật.

## 12. Chống stale fill và ghi đè sau khi phân vùng được chữa lành

Lỗi có thể tiếp diễn **ngay sau** khi mạng khôi phục: một loader cũ được khởi tạo trước partition có thể hoàn thành muộn và ghi dữ liệu cũ trở lại cache.

```mermaid
sequenceDiagram
    participant A as Loader cũ A
    participant DB as Database
    participant W as Writer
    participant R as Redis L2
    A->>DB: SELECT K, nhận V41
    Note over A: Network pause / tác vụ chậm
    W->>DB: COMMIT V42
    W->>R: Invalidate và công bố floorRevision=42
    Note over A: Mạng phục hồi
    A->>R: Cố PUT K=V41
    Note over R: Phải từ chối version 41 nếu floor=42
```

**Cache miss, single-flight, lock hay retry riêng lẻ đều không tự chặn lỗi này.** Cần kiểm tra version hoặc generation ở **điểm ghi cache**, với ranh giới nguyên tử phù hợp.

### 12.1. Version fence

Một mẫu thiết kế:

```text
cacheEntry(K) = {value, dataRevision}
floorRevision(K) = revision tối thiểu đã biết là hợp lệ

afterCommittedUpdate(K, newRevision):
    atomically:
        floorRevision(K) = max(floorRevision(K), newRevision)
        invalidate entry cũ nếu entry.revision < newRevision

loaderPublish(K, incoming):
    atomically:
        if incoming.revision >= floorRevision(K)
           and incoming.revision >= cachedRevision(K):
            cacheEntry(K) = incoming
        else:
            discard incoming
```

Đây là **mã giả**, chưa nêu cách tạo floor đáng tin nếu event bị chia cắt. Nếu `floorRevision` chỉ sống trong một L1 bị cô lập, nó không biết update của phía khác; tại thời điểm không xác nhận được nguồn, không thể dựa vào fence địa phương để tuyên bố linearizability toàn hệ thống.

Nếu fence có TTL và hết hạn **trước khi loader cũ dừng**, bản cũ có thể quay lại. Nếu Redis có eviction, phải bảo vệ vòng đời fence hoặc có nguồn version khác bền vững. Khi dùng script nhiều khóa trong Redis Cluster, các khóa cần phù hợp ràng buộc hash slot của thao tác nguyên tử.

### 12.2. Lease không đủ nếu không có fencing

Một distributed lock có TTL có thể giúp các pod tránh đồng thời tải một khóa, nhưng khi mạng chậm:

```text
t0  Owner A nhận lease 3 giây.
t3  Lease A hết hạn do A bị treo/mất mạng.
t4  Owner B nhận lease mới, cập nhật K thành V42.
t5  A tiếp tục chạy, vẫn giữ V41 trong bộ nhớ.
```

Nếu A được phép ghi mà không có điều kiện version/fencing, nó có thể **ghi đè kết quả của B**. Token ngẫu nhiên chỉ dùng để kiểm tra quyền unlock không phải một thứ tự tăng đơn điệu. Khi yêu cầu mạnh, cần fencing token hoặc data revision được điểm ghi kiểm tra để từ chối tác nhân cũ.

## 13. Spring Cache: chọn chính sách lỗi theo provider và nghiệp vụ

Spring Cache cung cấp `@Cacheable`, `@CachePut`, `@CacheEvict` và `CacheManager`. Annotation **không tự quyết định** chính sách CAP, độ cũ tối đa, fail-open/fail-closed hay quorum của cache.

Ví dụ:

```java
@Cacheable(cacheNames = "publicCatalog", key = "#sku")
public ProductDto getPublicProduct(String sku) {
    return repository.findBySku(sku);
}
```

Nếu backend là Redis và Redis lỗi, hành vi phụ thuộc provider và cách ứng dụng cấu hình **xử lý lỗi cache**. Đừng suy rằng annotation tự fallback về repository trong mọi lỗi Redis. Spring có điểm mở rộng `CacheErrorHandler` cho một số thao tác cache, nhưng một handler bỏ qua mọi lỗi cũng có thể làm nhiều request cùng gọi nguồn, tạo stampede.

### 13.1. Một ranh giới thiết kế rõ ràng

Có thể tách:

- **Ứng dụng đọc dữ liệu công khai:** có chính sách stale fallback đã định nghĩa.
- **Ứng dụng cập nhật/kiểm tra quyền:** sử dụng nguồn có thẩm quyền và trả lỗi khi không thể xác minh.
- **Cache service adapter:** biết L1/L2 nào được phép sử dụng, TTL nào là soft/hard, version nào phải đạt, và nguồn nào có quyền giải quyết thiếu nhất quán.

Nếu muốn read-your-writes bằng revision watermark, có thể cần **wrapper/service riêng** quanh cache thay vì chỉ `@Cacheable`, vì annotation không mặc định kiểm tra version trên từng cache hit.

### 13.2. Caffeine L1 và Redis L2 trong Spring

Spring Cache với một `CacheManager` không mặc nhiên xây dựng thuật toán hai tầng hoàn chỉnh. Nếu ứng dụng tự ghép hai provider, cần quy định:

1. Khi nào đọc L1, L2 và DB.
2. Redis timeout có bị coi nhầm là cache miss thông thường không.
3. Khi nào được trả L1 stale và tuổi tối đa là bao nhiêu.
4. Sau commit, invalidation nào đi tới L1 mọi replica và L2.
5. Khi kết nối lại, replica làm sao bắt kịp generation/revision.
6. Khi cả hai tầng lỗi, fallback có nằm trong ngân sách tải nguồn không.

## 14. Không để cache outage biến thành database outage

Khi Redis L2 lỗi, một ứng dụng có thể vô tình chuyển toàn bộ miss xuống database. Nếu trước đó có 10.000 request/s với hit rate cao, nguồn dữ liệu có thể không đủ công suất để chịu đồng thời lượng miss ấy.

### Ví dụ tính tải

Giả sử:

```text
Lưu lượng API:                  1.000 request/giây
Hit rate lúc cache khỏe:       95%
Miss rate lúc Redis lỗi:       80% (số giả định)
Mỗi miss:                      1 truy vấn DB

Tải DB bình thường:            1.000 x 5%  = 50 QPS
Tải DB trong sự cố:            1.000 x 80% = 800 QPS
Mức tăng:                      800 / 50 = 16 lần
```

Đây là **số liệu minh họa**, không phải dự báo Redis. Trong thực tế, một số request có thể được gộp theo single-flight hoặc stale fallback; các đường đọc khác có thể tạo hơn một truy vấn mỗi miss.

### Kết hợp bảo vệ nguồn

| Kỹ thuật | Điều được bảo vệ | Điều chưa được giải quyết |
| --- | --- | --- |
| **Single-flight** | Gộp những miss của **cùng khóa** | Nhiều khóa khác nhau vẫn tạo nhiều loader |
| **Semaphore/concurrency limit** | Giới hạn loader thực chạy | Không tự giới hạn số lượt/giây khi loader rất nhanh |
| **Rate limiter** | Giới hạn tốc độ gọi nguồn | Không tự giới hạn tổng loader đồng thời khi nguồn rất chậm |
| **Bounded queue và deadline** | Tránh chờ/giữ RAM vô hạn | Một số request phải bị từ chối hoặc fallback |
| **Circuit breaker** | Giảm gọi nguồn/Redis đang lỗi liên tục | Cần thăm dò phục hồi có giới hạn |
| **Stale fallback phù hợp** | Giữ một phần read availability | Không đáp ứng dữ liệu cần xác minh tức thì |
| **Retry với backoff + jitter** | Tránh đồng loạt retry ngay | Không bảo đảm nguồn sẽ hồi phục trong deadline |

Đặc biệt: nếu ứng dụng **giới hạn loader ở đường cache** nhưng khi bị từ chối lại cho mọi request **bypass cache để đọc DB không giới hạn**, chính sách bảo vệ nguồn đã bị vô hiệu hóa.

## 15. Phân vùng và hợp đồng về thời gian

Trong một sự cố, thời gian là một phần của đánh đổi:

- **Request deadline:** người dùng chờ bao lâu trước khi nhận kết quả hoặc lỗi?
- **L2 timeout:** chờ Redis trong bao lâu trước khi fallback?
- **DB timeout:** tuyến đọc nguồn có bao nhiêu ngân sách còn lại?
- **Maximum stale age:** một dữ liệu đã được kiểm chứng được phép cũ tối đa bao lâu?
- **Event propagation lag:** mất bao lâu để các L1/L2 bắt kịp một update?
- **Reconciliation deadline:** sau khi mạng hồi phục, bao lâu hệ thống phải hội tụ?

Ví dụ hợp đồng:

```text
publicCatalog:
  - p99 latency mục tiêu: 250 ms
  - lỗi Redis: được phép dùng L1 nếu age <= 120 s
  - khi vượt hard-stale limit: không được phục vụ bản cũ
  - refresh nền: tối đa 8 loader/pod, có quota DB

checkout:
  - không xác nhận giá/tồn kho bằng cache stale
  - nguồn thẩm quyền không truy cập được trong deadline: báo lỗi
```

Đây là **ví dụ cấu hình nghiệp vụ**, không phải giá trị chuẩn. Nếu timeout Redis là 200 ms nhưng p99 toàn endpoint cần 250 ms, gần như không còn ngân sách cho database và serialization; cần phân bổ deadline hợp lý.

**Đồng hồ các máy không hoàn toàn đồng bộ.** Nếu đo tuổi cache bằng timestamp giữa nhiều node, phải cân nhắc clock skew. Data revision/generation nên do nguồn nhất quán cấp; việc so thời lượng trong một tiến trình thường nên dùng đồng hồ monotonic cho deadline.

## 16. Hòa giải khi kết nối phục hồi

Một sai lầm khác là coi **network restored** đồng nghĩa **cache đã nhất quán**. Sau khi reconnect, vẫn có thể tồn tại:

- L1 của App B giữ bản cũ từ trước phân vùng.
- Sự kiện invalidation bị mất trong lúc App B offline.
- Một loader bị timeout logic nhưng query cũ vẫn chạy và chuẩn bị PUT.
- Redis replica/failover có revision thấp hơn trước đó.
- Các namespace/generation cũ tiếp tục chiếm RAM.

### Quy trình phục hồi tham khảo

1. **Đánh dấu sự cố kết nối đã hồi phục**, không lập tức tuyên bố dữ liệu đã đồng bộ.
2. **Lấy version/generation hiện hành** từ nguồn đáng tin cho từng vùng hoặc khóa cần thiết.
3. **Đối chiếu** metadata revision tại L1/L2; invalidate hoặc refresh những mục không đủ mới.
4. **Phát lại/reconcile sự kiện còn thiếu** nếu dùng outbox/log có khả năng replay.
5. **Từ chối loader cũ** ghi vào thế hệ mới qua version/fence.
6. **Giới hạn tải catch-up** để tránh mọi pod cùng làm nóng cache ngay khi Redis phục hồi.
7. **Xác nhận hội tụ** bằng version mismatch, age và kiểm thử đọc từ các replica, rồi mới rời trạng thái degraded nếu hợp đồng yêu cầu.

Nếu nguồn không có revision hoặc log, việc đối chiếu có thể chỉ dựa vào **clear toàn vùng và nạp lại**. Điều này giảm nguy cơ giữ bản cũ nhưng có thể tạo thundering herd và vẫn cần chặn stale fill của loader đến muộn. Do đó, cleanup hoặc rebuild cũng cần quota và ranh giới cutover rõ.

## 17. Quan sát đúng đánh đổi

Chỉ xem tỷ lệ cache hit/miss sẽ che khuất thời gian hệ thống **phục vụ giá trị cũ** hoặc **từ chối vì không xác minh được**.

| Metric gợi ý | Vì sao cần? |
| --- | --- |
| `redis_connectivity_failures_total` | Có lỗi kết nối hoặc timeout với Redis không? |
| `cache_l1_hit_total` / `cache_l2_hit_total` | Tầng nào đang trả dữ liệu khi một phần mạng lỗi? |
| `cache_stale_fallback_total` | Bao nhiêu request được phục vụ bằng dữ liệu cũ cho phép? |
| `cache_stale_age_ms` | Tuổi bản cache tại lúc trả có vượt ngưỡng không? |
| `cache_consistency_reject_total` | Bao nhiêu request bị từ chối để bảo vệ hợp đồng nhất quán? |
| `cache_revision_regression_total` | Có trường hợp version được quan sát bị lùi không? |
| `cache_invalidation_lag_ms` | Độ trễ từ commit nguồn đến các tầng nhận invalidation |
| `cache_event_replay_backlog` | Có sự kiện còn chờ phát lại sau partition không? |
| `redis_replication_lag` | Replica có bắt kịp primary trong phạm vi đo được không? |
| `cache_late_fill_rejected_total` | Bao nhiêu loader đến muộn bị fence chặn? |
| `db_fallback_qps` và `db_connections_active` | Fallback có làm quá tải nguồn không? |
| `api_latency_p95_p99` / `error_rate` | Người dùng thực sự chịu tác động gì? |
| `degraded_mode_duration_seconds` | Hệ thống ở chế độ giảm chức năng bao lâu? |

Đây là **tên metric gợi ý**, không phải mọi metric đều được Redis/Caffeine/Spring Cache xuất sẵn. Ghi lại mode phục vụ như `fresh_l1`, `fresh_l2`, `stale_fallback`, `source_verified`, `consistency_rejected`; hạn chế label chứa từng khóa/ID người dùng để tránh cardinality cao.

### Một dashboard có thể rất "xanh" mà hệ thống vẫn sai

Ví dụ, L1 hit rate tăng lên 99% trong sự cố Redis có thể làm độ trễ giảm, nhưng nếu phần lớn kết quả đến từ một bản cũ bị mất invalidation, hit rate **không nói lên tính đúng đắn**. Nên theo dõi song song độ cũ, revision mismatch và tỷ lệ request không thể hoàn tất khi yêu cầu xác minh.

## 18. Kiểm thử phân vùng mạng và failover

Không thể kiểm thử đầy đủ bài toán này chỉ bằng unit test cache hit/miss tuần tự. Cần thử tình huống **mất liên lạc, trễ phản hồi và phục hồi không đồng thời**.

### 18.1. App B không thể đến Redis

```text
Setup:
  DB và Redis: revision 42
  App A L1: revision 42
  App B L1: revision 41
  Ngắt kết nối B -> Redis/event.

Assert:
  Endpoint cho phép stale có thể trả 41 chỉ trong ngưỡng đã duyệt.
  Endpoint yêu cầu minRevision 42 KHÔNG trả 41.
  Sau hard-stale deadline, B không tự gia hạn stale vô hạn.
```

### 18.2. Writer commit khi event invalidation bị mất

```text
W COMMIT revision 43 và ghi outbox.
App B offline, không nhận event 43.
App B reconnect sau khi W đã hoàn thành.

Assert:
  B có cơ chế catch-up lấy thông tin revision 43.
  Event nhận lại xử lý idempotent.
  Không tiếp tục trả 42 nếu hợp đồng yêu cầu >= 43.
```

### 18.3. Redis replica lag và failover

```text
Primary nhận write V43; replica tạm còn V42.
Mô phỏng mất kết nối hoặc failover theo topology đang dùng.

Assert:
  Client biết đường đọc nào có thể trả bản cũ.
  Hợp đồng đọc revision >=43 không im lặng trả V42.
  Không suy rằng write ACK + WAIT đã tạo transaction DB+Redis.
```

### 18.4. Loader cũ hoàn tất sau khi mạng hồi phục

```text
F1 tải V41, bị giữ trước PUT.
W COMMIT V42 và invalidate, cập nhật fence.
Mạng phục hồi.
F2 tải và publish V42.
F1 tiếp tục cố PUT V41.

Assert:
  V41 không đè V42 ở L1/L2 theo phạm vi nhất quán cam kết.
  Có ghi nhận late fill bị từ chối.
```

### 18.5. Không tạo database stampede khi Redis outage

```text
Đặt DB budget tối đa 40 loader đồng thời trong test.
Làm Redis lỗi và tạo 1.000 request miss cho nhiều khóa.

Assert:
  Số loader thực không vượt hạn mức đã đặt.
  Queue/timeout/retry đều hữu hạn.
  Nếu quá tải, một phần request trả lỗi/fallback đúng hợp đồng.
  Không có đường bypass nguồn không giới hạn.
```

### 18.6. Hai vùng và schema khác nhau

- Redis L2 dùng namespace `schema-v2:g18`; một pod cũ vẫn đọc `schema-v1:g17`. Xác minh cả hai không giải mã nhầm hay ghi đè value của nhau.
- Ngắt event bus nhưng Redis vẫn khỏe: đo L1 stale và propagation lag.
- Ngắt Redis nhưng DB vẫn khỏe: xác minh chính sách read source và quota.
- Ngắt cả Redis lẫn DB: các API fail-open/fail-closed thực hiện đúng hợp đồng.
- Phục hồi kết nối nhiều pod đồng thời: kiểm tra catch-up/warm-up không tạo đỉnh QPS mới.

### 18.7. Tính nhất quán của một tập nhiều khóa

Nếu ứng dụng cần một snapshot nhất quán cho giá, khuyến mãi và thuế, chỉ có revision **riêng từng khóa** là chưa đủ để xác nhận bundle thuộc cùng một trạng thái. Kiểm thử request đọc trộn snapshot và yêu cầu nguồn cung cấp snapshot/version có ý nghĩa toàn cục hoặc bundle đã được chuẩn bị nguyên khối.

## 19. Những sai lầm thường gặp

| Nhận định sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| “CAP nghĩa là chọn hai trong ba thuộc tính mãi mãi.” | Thiết kế không theo thao tác và điều kiện mạng | Xác định đánh đổi **khi có partition** và theo hợp đồng |
| “C trong CAP là TTL ngắn hoặc ACID.” | Nhầm độ mới, transaction và linearizability | Định nghĩa đúng mức nhất quán cần bảo đảm |
| “Redis có replica nên read luôn mới.” | Không thấy replication lag/failover | Hiểu topology và đường đọc |
| “`WAIT` là commit đồng thuận.” | Cam kết độ bền/nhất quán quá mức | Kiểm tra ACK và giới hạn của asynchronous replication |
| “L1 Caffeine còn hit thì data chắc chắn đúng.” | L1 có thể bỏ lỡ invalidation | Version, TTL và độ cũ theo hợp đồng |
| “Khi Redis lỗi cứ đọc thẳng DB tất cả.” | Cache outage biến thành DB outage | Single-flight, limit nguồn, circuit breaker, fallback có kiểm soát |
| “Stale được phép thì giữ vô hạn.” | Dữ liệu cũ ngoài giới hạn nghiệp vụ | Hard stale deadline không tự kéo dài |
| “Event đã publish thì mọi pod nhận.” | Replica offline giữ bản cũ | Replay/outbox/catch-up và metric lag |
| “DEL sau commit ngăn mọi stale.” | Loader cũ có thể PUT muộn | Version/generation fence tại điểm publish |
| “Distributed lock hết hạn là owner cũ đã chết.” | Owner cũ ghi đè bản mới | Fencing/version tại nơi ghi |
| “Mạng phục hồi nghĩa là cache đã hội tụ.” | Giữ mismatch sau reconnect | Reconcile, dọn/refresh có giới hạn, đo kết quả |
| “Tỷ lệ cache hit cao là tốt.” | Che giấu việc trả sai phiên bản | Đo stale served, revision regression và source QPS |

## 20. Bài tập tình huống và câu hỏi tự kiểm tra

**Tình huống A — Danh mục sản phẩm.** Redis bị partition, App B chỉ có mô tả sản phẩm tải 40 giây trước. Nghiệp vụ chấp nhận mô tả cũ tối đa 120 giây. Bạn có thể thiết kế stale fallback cho App B với hard-stale deadline; khi vượt hạn phải chuyển sang lỗi hoặc nguồn hợp lệ, không tự gia hạn theo mỗi hit.

**Tình huống B — Thu hồi quyền.** Quyền truy cập vừa bị thu hồi ở database, nhưng App B bị cắt khỏi kênh invalidation. Nếu quyền cũ được dùng để cho phép thao tác nhạy cảm, không thể chỉ dùng L1 stale như một nguồn quyết định. Cần tuyến kiểm tra có thẩm quyền hoặc từ chối trong phạm vi hợp đồng an toàn.

**Tình huống C — Redis failover.** Primary đã ACK bản V43 nhưng replica chưa bắt kịp, sau đó replica được promote. Lần đọc có thể thấy V42. Phải hiểu replication/failover thực tế và không hứa linearizable reads chỉ vì dùng Redis.

**Tình huống D — Hồi phục sau partition.** App A giữ V41 do loader cũ, App B và Redis đã có V42. Mạng hồi phục và A cố PUT V41. Phải kiểm tra version/fencing để không làm lùi giá trị.

### Câu hỏi

1. **CAP:** Khi bị network partition, vì sao hệ thống không thể bảo đảm mọi nút đều trả ngay một kết quả linearizable khi không trao đổi được thông tin cần thiết?
2. **Độ mới:** Một L1 hit chưa hết TTL có đủ chứng minh đó là giá trị mới nhất không?
3. **Availability:** Vì sao trả HTTP 200 với giá thanh toán cũ không nhất thiết là lựa chọn tăng availability hợp lệ?
4. **Redis:** Tại sao một lần write ACK hoặc `WAIT` không cho phép hứa rằng mọi failover đều giữ write?
5. **Read-your-writes:** Người dùng đã nhận revision 42 nhưng L1 chỉ có 41 và không tới được nguồn. Nên xử lý thế nào nếu hợp đồng yêu cầu revision không thấp hơn 42?
6. **Sự kiện:** Redis đã invalidated, một pod offline không nhận được event. Sau khi reconnect cần làm gì?
7. **Tải nguồn:** Tại sao bypass Redis để đọc DB cho mọi miss là nguy hiểm khi L2 lỗi?
8. **Fencing:** Một loader cũ được hồi phục sau partition cố PUT version 41 khi giá trị mới là 42. Chỉ dùng TTL hay DEL có đủ không?
9. **Scope:** Có nên gán nhãn “Redis luôn AP” hoặc “Redis luôn CP” mà không nêu topology, read path và failover không?
10. **Giới hạn độ cũ:** Phân biệt `softExpiry` và `hardStaleUntil`. Vì sao việc reset hard deadline mỗi lần đọc có thể vi phạm hợp đồng?

### Đáp án gợi ý

1. Không có kênh trao đổi, một phía không thể biết bản commit mới nhất hoặc thứ tự yêu cầu ở phía còn lại. Nếu vẫn trả độc lập, có thể vi phạm linearizability; nếu chờ/từ chối thì giảm availability.
2. **Không.** Invalidation có thể bị mất, DB đã đổi hoặc replica bị lag.
3. Vì kết quả không thỏa điều kiện đúng đắn của thao tác; availability phải đi cùng hợp đồng nghiệp vụ.
4. Redis replication thông thường bất đồng bộ; xác nhận sao chép chưa là một giao thức commit đồng thuận tuyệt đối.
5. Không trả 41 như kết quả hợp lệ; thử nguồn thích hợp trong deadline hoặc báo lỗi theo hợp đồng.
6. Catch-up sự kiện hoặc kiểm tra generation/revision hiện hành, loại mục lỗi thời rồi hội tụ có kiểm soát.
7. Nhiều request miss đồng thời có thể làm tăng QPS/connection đột biến, gây lỗi lan tới database. Cần quota, coalescing, backpressure và fallback phù hợp.
8. **Không.** Cần version/generation và điều kiện publish đủ mạnh để chặn ghi đến muộn.
9. **Không.** Bảo đảm phụ thuộc cấu hình, tuyến đọc/ghi, phạm vi của partition và chính sách ứng dụng.
10. Soft expiry là mốc nên refresh; hard stale limit là mốc cấm trả bản cũ. Reset hard limit theo hit có thể duy trì dữ liệu sai vô hạn.

## 21. Checklist trước production

- [ ] Mỗi vùng dữ liệu có **hợp đồng độ mới và mức nhất quán** cụ thể, không chỉ nhãn CP/AP.
- [ ] Xác định nguồn có thẩm quyền, phạm vi revision và nơi lưu generation/watermark.
- [ ] Đường đọc L1/L2 xử lý minRevision; không lấy hit rate thay cho correctness.
- [ ] Chính sách Redis outage **phân biệt** lỗi mạng, cache miss và nguồn không tồn tại.
- [ ] Có giới hạn stale tối đa, request deadline và tuyến fail-closed cho dữ liệu nhạy.
- [ ] Fallback xuống DB có semaphore/rate limit/single-flight, không bỏ qua ngân sách nguồn.
- [ ] Invalidation sau commit có retry/outbox nếu yêu cầu không được mất sự kiện.
- [ ] Các replica offline có cách catch-up khi reconnect; event đến sai thứ tự không hạ version.
- [ ] Có hàng rào chống stale fill khi loader cũ ghi muộn.
- [ ] Kiểm tra Redis topology, replica reads, failover và hành vi lỗi thực tế.
- [ ] Đo độ cũ, read regression, replication/event lag và thời gian degraded.
- [ ] Thử network partition, latency, failover và reconnect dưới tải có kiểm soát.

**Kết luận:** Với **DATA_CACHING**, tính sẵn sàng của cache phân tán không chỉ là khả năng trả một giá trị thật nhanh. Khi bị phân vùng mạng, ứng dụng phải biết **giá trị cũ nào có thể phục vụ, thao tác nào bắt buộc xác minh ở nguồn, và phải từ chối khi nào**. CAP giúp nhận ra giới hạn căn bản; version, fencing, TTL có giới hạn cứng, invalidation tin cậy và bảo vệ tải nguồn giúp hiện thực hóa **một hợp đồng nhất quán/sẵn sàng có thể đo và kiểm thử**, thay vì hy vọng rằng Redis, Caffeine hay Spring Cache tự xử lý mọi mâu thuẫn.
