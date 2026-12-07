# Nối theo khóa và điều kiện khớp bản ghi

## 1. Vì sao phải nối luồng theo khóa?

Trong **DATAFLOW_PROGRAMMING**, dữ liệu đi qua các nút xử lý theo quan hệ phụ thuộc. Khi một pipeline có nhiều nguồn phát sự kiện độc lập, ta thường cần ghép những bản ghi liên quan để tạo ra kết quả đầy đủ hơn. Ví dụ, hệ thống thương mại điện tử nhận thông tin đơn hàng từ một luồng và thông tin thanh toán từ luồng khác. Hai bản ghi có thể đến lệch thời điểm, đảo thứ tự hoặc được xử lý trên các worker khác nhau.

Nếu ghép theo **thứ tự đến**, bản ghi đầu tiên của luồng đơn hàng có thể bị ghép với bản ghi đầu tiên của luồng thanh toán dù chúng thuộc hai đơn khác nhau. Cách đúng là xác định một **khóa tương quan** như `orderId`, rồi chỉ ghép các bản ghi thỏa mãn khóa và những điều kiện nghiệp vụ liên quan.

```mermaid
flowchart LR
    O["Luồng đơn hàng"] --> K1["Chuẩn hóa orderId"]
    P["Luồng thanh toán"] --> K2["Chuẩn hóa orderId"]
    K1 --> J["Join theo orderId"]
    K2 --> J
    J --> R["Đơn hàng + thanh toán"]
```

Chủ đề này thuộc chương **Kết hợp luồng** của module **DATAFLOW_PROGRAMMING**. Nó nối tiếp các kiến thức về đồ thị, điều kiện kích hoạt, hợp đồng dữ liệu và phép biến đổi để giải quyết bài toán ghép dữ liệu trong pipeline, xử lý bất đồng bộ, Reactive Streams và hệ thống phân tán.

Sau bài học, bạn có thể:

- Chọn khóa ghép phù hợp, gồm khóa đơn, khóa ghép và khóa có phiên bản.
- Phân biệt inner join, left/right/full outer join, semi join và anti join trong xử lý luồng.
- Xác định điều kiện khớp bổ sung như thời gian, trạng thái hoặc khoảng giá trị.
- Xử lý nhiều bản ghi trùng khóa, dữ liệu đến trễ, cửa sổ thời gian và trạng thái chờ.
- Thiết kế cách phân vùng, giới hạn bộ nhớ, xử lý lỗi và chống ghép trùng khi chạy phân tán.

## 2. Khóa ghép và điều kiện khớp

Một **khóa ghép (join key)** là thuộc tính hoặc tập thuộc tính dùng để nhận diện các bản ghi có liên quan. Ví dụ:

| Luồng | Bản ghi | Khóa |
|---|---|---|
| `orders` | `{orderId: "O-17", customerId: "C-2", total: 125}` | `orderId = O-17` |
| `payments` | `{paymentId: "P-8", orderId: "O-17", amount: 125}` | `orderId = O-17` |
| `shipments` | `{shipmentId: "S-3", orderId: "O-17", carrier: "VNPost"}` | `orderId = O-17` |

Nối ba luồng theo `orderId` cho phép tạo bản ghi tổng hợp cho cùng một đơn. Khóa cần có các đặc tính:

- **Ổn định:** không thay đổi tùy cách viết, thời gian hoặc vị trí xử lý.
- **Nhất quán:** các producer dùng cùng quy tắc chuẩn hóa và cùng ý nghĩa.
- **Đủ phân biệt:** không ghép nhầm hai thực thể khác nhau.
- **Có thể truy vết:** giữ được khóa qua các nút biến đổi để phục vụ join và quan sát.

### 2.1. Khóa đơn và khóa ghép

Khóa đơn dùng một trường, chẳng hạn `orderId`. Khi một giá trị chỉ duy nhất trong phạm vi tenant hoặc hệ thống, cần bổ sung phạm vi vào khóa:

\[
K=(tenantId, orderId).
\]

Ví dụ, `orderId = 1001` có thể xuất hiện ở hai tenant. Ghép chỉ bằng `orderId` sẽ trộn dữ liệu giữa hai khách hàng tổ chức. Khóa ghép có thể được biểu diễn bằng tuple hoặc một kiểu dữ liệu có `equals`/`hashCode` nhất quán:

```java
record OrderKey(String tenantId, String orderId) {}

OrderKey key = new OrderKey("tenant-a", "1001");
```

Không nên nối chuỗi tùy tiện như `tenantId + orderId` nếu không có dấu phân cách hoặc encoding không mơ hồ: `("ab", "c")` và `("a", "bc")` đều có thể thành `"abc"`. Tuple hoặc serialization có cấu trúc tránh được xung đột này.

### 2.2. Điều kiện khớp không chỉ là bằng khóa

Một phép join tổng quát có thể được mô tả bằng predicate:

\[
match(a,b)=key(a)=key(b)\land P(a,b),
\]

trong đó `P(a,b)` là điều kiện bổ sung. Ví dụ chỉ ghép giao dịch cùng `orderId` nếu:

- trạng thái thanh toán là `SETTLED`;
- thời điểm thanh toán nằm trong khoảng cho phép quanh thời điểm tạo đơn;
- loại tiền của hai bản ghi giống nhau;
- số tiền khớp với tổng cần thanh toán.

Điều kiện này giúp loại các bản ghi có cùng khóa nhưng không thuộc cùng một sự kiện nghiệp vụ. Tuy nhiên, cần phân biệt **điều kiện khớp** với **điều kiện lọc kết quả**: nếu chỉ lọc sau join, các cặp không hợp lệ vẫn có thể chiếm bộ nhớ và tạo nhiều kết quả trung gian.

### 2.3. Khóa null, chuẩn hóa và phiên bản

Khóa thiếu hoặc null cần chính sách tường minh. Trong SQL, so sánh `NULL = NULL` không trả về `TRUE`; nó cho kết quả `UNKNOWN`. Một số API hoặc thư viện có thể xử lý null khác. Đừng giả định mọi bản ghi thiếu khóa sẽ tự ghép với nhau. Thông thường nên đưa chúng sang nhánh lỗi/không hợp lệ hoặc định nghĩa rõ quy tắc riêng.

Các giá trị khóa cũng cần chuẩn hóa nhất quán: `"o-17"` và `"O-17"`, khoảng trắng đầu/cuối, Unicode normalization hoặc mã định danh có phân biệt hoa thường. Nếu producer và consumer chuẩn hóa khác nhau, bản ghi hợp lệ có thể không tìm được đối tác. Khi quy tắc khóa thay đổi, cân nhắc thêm `keyVersion` hoặc chuyển đổi tương thích để các luồng cũ và mới không ghép sai.

## 3. Các loại join và ý nghĩa đầu ra

Giả sử luồng trái là `orders`, luồng phải là `payments`, điều kiện là `orders.orderId = payments.orderId`.

| Loại join | Kết quả |
|---|---|
| **Inner join** | Chỉ phát cặp có bản ghi khớp ở cả hai luồng |
| **Left outer join** | Giữ mọi bản ghi bên trái; trường bên phải vắng mặt nếu không có đối tác theo chính sách hoàn tất |
| **Right outer join** | Giữ mọi bản ghi bên phải; trường bên trái vắng mặt nếu không có đối tác |
| **Full outer join** | Giữ bản ghi từ cả hai phía, ghép những cặp khớp và thể hiện phần không có đối tác |
| **Semi join** | Phát bản ghi bên trái nếu tồn tại ít nhất một bản ghi bên phải khớp; thường không nhân bản bản ghi trái theo số lượng đối tác |
| **Anti join** | Phát bản ghi bên trái nếu chưa có bản ghi bên phải khớp trong phạm vi và thời hạn đã định |

Ví dụ dữ liệu:

```text
orders:   O-1, O-2, O-3
payments: O-1, O-3, O-4
```

| Loại | Các khóa/kết quả minh họa |
|---|---|
| Inner | `O-1`, `O-3` |
| Left outer | `O-1`, `O-2 (payment absent)`, `O-3` |
| Right outer | `O-1`, `O-3`, `O-4 (order absent)` |
| Full outer | `O-1`, `O-2 (payment absent)`, `O-3`, `O-4 (order absent)` |
| Semi trái | `O-1`, `O-3` |
| Anti trái | `O-2` sau khi xác định đã hết thời gian có thể nhận payment phù hợp |

Với **luồng vô hạn**, left/full/anti join có một câu hỏi khó hơn bảng dữ liệu hữu hạn: khi nào được kết luận rằng một bản ghi sẽ không còn đối tác? Chỉ vì chưa thấy payment tại thời điểm hiện tại không có nghĩa payment sẽ không đến trong tương lai. Vì vậy cần thời hạn, cửa sổ, watermark hoặc tín hiệu hoàn tất theo hợp đồng.

## 4. Cardinality: một-một, một-nhiều và nhiều-nhiều

Khóa giống nhau không có nghĩa mỗi phía chỉ có một bản ghi. **Cardinality** mô tả số lượng bản ghi có thể khớp trên mỗi khóa:

| Quan hệ | Ví dụ | Hệ quả khi join |
|---|---|---|
| Một-một (1:1) | Một đơn có một bản ghi thanh toán cuối cùng | Mỗi đơn tối đa một cặp |
| Một-nhiều (1:N) | Một đơn có nhiều lần thử thanh toán | Một đơn có thể tạo nhiều cặp với các lần thử |
| Nhiều-một (N:1) | Nhiều dòng chi tiết tham chiếu một sản phẩm | Mỗi dòng có thể ghép với cùng bản ghi sản phẩm |
| Nhiều-nhiều (N:M) | Một khách có nhiều đơn, một chiến dịch gắn nhiều khách | Số kết quả có thể tăng theo tích số bản ghi mỗi phía |

Nếu một khóa có \(m\) bản ghi bên trái và \(n\) bản ghi bên phải, equijoin thông thường có thể tạo tối đa:

\[
N_{out}=m\times n.
\]

Ví dụ `O-17` có 2 lần thử thanh toán và 3 sự kiện cập nhật giao hàng cùng khóa. Join trực tiếp có thể tạo 6 cặp. Đây không nhất thiết là lỗi của engine: đó là hệ quả của ngữ nghĩa nhiều-nhiều. Nếu nghiệp vụ chỉ cần **lần thanh toán thành công cuối cùng**, phải lọc/chọn bản ghi phù hợp trước khi join hoặc định nghĩa predicate chặt hơn.

Để tránh nhân bản ngoài ý muốn:

- Xác định khóa duy nhất và cardinality kỳ vọng của từng luồng.
- Nếu chỉ cần biết có đối tác hay không, dùng semi join thay vì join rồi loại trùng.
- Nếu cần bản ghi mới nhất, xác định thứ tự bằng `eventTime` và tie-breaker ổn định.
- Nếu một bản ghi có thể khớp nhiều bản ghi, giới hạn kết quả hoặc tổng hợp trước khi phát.
- Đo số lượng match trên mỗi key để phát hiện khóa nóng hoặc dữ liệu bất thường.

## 5. Nối theo khóa trên hai luồng hữu hạn

Với hai tập dữ liệu đã có đầy đủ, có thể dùng **hash join**: xây dựng bảng tra cứu cho một phía theo khóa, sau đó duyệt phía còn lại để tìm các bản ghi khớp. Ví dụ đơn giản:

```text
hashTable = map key -> list of right records

for each rightRecord in rightInput:
    hashTable[rightRecord.key].append(rightRecord)

for each leftRecord in leftInput:
    matches = hashTable[leftRecord.key]
    for each rightRecord in matches:
        if predicate(leftRecord, rightRecord):
            emit(join(leftRecord, rightRecord))
```

Nếu phía phải có \(N\) bản ghi, phía trái có \(M\) bản ghi và hash hoạt động trung bình tốt, thời gian kỳ vọng xấp xỉ \(O(N+M+R)\), trong đó \(R\) là số cặp kết quả được phát. Bộ nhớ hash table tỷ lệ với số bản ghi phía phải được giữ. Nếu khóa không phân bố đều, một bucket có thể rất lớn và chi phí thực tế tăng.

### 5.1. Chọn phía build và probe

Hash join thường chọn phía **nhỏ hơn** làm bảng tra cứu (*build side*) để giảm bộ nhớ, rồi duyệt phía còn lại (*probe side*). Tuy nhiên, nếu cần left outer join, hệ thống phải theo dõi bản ghi trái nào đã được khớp; nếu full outer join, phải theo dõi cả hai phía để phát các bản ghi không khớp. Với dữ liệu lớn hơn bộ nhớ, cần thuật toán partitioned hash join, spill ra đĩa hoặc engine phân tán.

### 5.2. Ví dụ SQL

```sql
SELECT
    o.order_id,
    o.customer_id,
    p.payment_id,
    p.status,
    p.amount
FROM orders AS o
INNER JOIN payments AS p
    ON p.order_id = o.order_id
   AND p.currency = o.currency
WHERE p.status = 'SETTLED';
```

Ở đây khóa là `order_id`, còn `currency` là điều kiện khớp bổ sung. `status` được lọc sau khi join trong ví dụ này. Nếu chỉ muốn tạo cặp với payment đã `SETTLED`, có thể đưa predicate trạng thái vào `ON` để giữ đúng ý nghĩa khi đổi sang outer join; vị trí điều kiện `ON` và `WHERE` có thể làm thay đổi kết quả của outer join.

SQL trên minh họa join trên tập hữu hạn đã lưu. Với stream, cần thêm chính sách thời gian để xác định bản ghi nào còn được phép khớp và trạng thái nào có thể được dọn.

## 6. Nối hai luồng vô hạn: state, thời gian và cửa sổ

Trong stream processing, hai luồng có thể không bao giờ kết thúc. Engine không thể giữ mọi bản ghi đã thấy mãi mãi để chờ đối tác. Nó thường lưu trạng thái theo khóa và giới hạn phạm vi khớp bằng **cửa sổ thời gian (time window)**, **thời hạn (TTL)** hoặc một điều kiện hoàn tất khác.

Ví dụ, ghép sự kiện `OrderCreated` với `PaymentSettled` nếu chúng có cùng `orderId` và xảy ra trong vòng 30 phút:

\[
match(o,p)\iff o.orderId=p.orderId
\land 0\le p.eventTime-o.eventTime\le 30\text{ phút}.
\]

```mermaid
flowchart LR
    O["OrderCreated"] --> S["State theo orderId"]
    P["PaymentSettled"] --> S
    S --> W{"Cùng khóa và trong 30 phút?"}
    W -->|"Có"| J["Phát OrderPayment"]
    W -->|"Không / hết hạn"| U["Không khớp / nhánh xử lý riêng"]
```

### 6.1. Event time và processing time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp trong dữ liệu.
- **Processing time:** thời điểm hệ thống nhận/xử lý sự kiện.

Hai giá trị có thể khác nhau do mạng chậm, retry, đồng hồ nguồn hoặc batch gửi muộn. Nếu nghiệp vụ nói “thanh toán trong vòng 30 phút sau khi tạo đơn”, thường cần event time. Nếu dùng processing time, một payment xảy ra đúng hạn nhưng được gửi trễ có thể bị loại nhầm.

### 6.2. Tumbling, sliding và session window

| Loại cửa sổ | Cách xác định | Trường hợp sử dụng |
|---|---|---|
| **Tumbling** | Các khoảng cố định, không chồng lấp | Ghép dữ liệu theo từng phút hoặc từng giờ |
| **Sliding** | Khoảng có độ dài cố định, trượt theo bước nhỏ hơn độ dài | Phân tích trong 10 phút gần nhất, cập nhật mỗi phút |
| **Session** | Nhóm sự kiện theo khoảng im lặng giữa các sự kiện | Gom hoạt động người dùng cho đến khi không còn tương tác đủ lâu |

Chọn window phải dựa vào ý nghĩa nghiệp vụ và tần suất sự kiện. Một cửa sổ dài tăng khả năng bắt được bản ghi đến trễ nhưng giữ trạng thái lâu và có thể tạo nhiều cặp hơn. Cửa sổ ngắn tiết kiệm tài nguyên nhưng có nguy cơ bỏ lỡ đối tác hợp lệ.

### 6.3. Watermark và bản ghi đến trễ

**Watermark** là ước lượng tiến độ event time của luồng: hệ thống dùng nó để suy ra rằng phần lớn sự kiện có timestamp nhỏ hơn một mốc đã đến. Watermark không chứng minh tuyệt đối rằng không còn bản ghi cũ; sự kiện có thể đến trễ hơn giả định.

Khi watermark đi qua mốc đóng cửa sổ, engine có thể phát kết quả cuối, phát bản ghi không khớp của outer join và dọn trạng thái. Với sự kiện đến sau watermark, hệ thống cần chính sách:

- bỏ qua và ghi nhận số liệu late event;
- đưa sang side output hoặc dead-letter stream;
- cho phép cập nhật kết quả trong một khoảng lateness bổ sung;
- phát kết quả điều chỉnh (*retraction/update*) nếu sink hỗ trợ.

Không nên diễn giải watermark như một bộ đếm thời gian chính xác. Độ trễ, skew đồng hồ và phân bố nguồn phải được tính trong cấu hình.

## 7. Trạng thái join và vòng đời của khóa

Một keyed stream join thường duy trì trạng thái tương tự:

```text
state[key] = {
    leftRecords:  [...],
    rightRecords: [...],
    timers:       [...],
    matchedIds:   [...]
}
```

Khi một bản ghi đến:

1. Chuẩn hóa và trích khóa.
2. Tìm trạng thái của khóa đó hoặc khởi tạo trạng thái mới.
3. Tìm các bản ghi phía đối diện thỏa điều kiện khớp (khóa, thời gian, predicate).
4. Phát kết quả cho từng cặp hợp lệ theo cardinality đã định.
5. Lưu bản ghi mới và cập nhật trạng thái đã khớp.
6. Đăng ký timer/TTL để xử lý bản ghi không có đối tác và giải phóng trạng thái.

Pseudo-implementation:

```text
onLeft(left):
    key = keyOf(left)
    expireOldState(key, currentWatermark)
    matches = state[key].rightRecords.filter(
        right -> withinWindow(left, right) && predicate(left, right))
    for right in matches:
        emit(combine(left, right))
    state[key].leftRecords.add(left)
    scheduleCleanup(key, expiryOf(left))

onRight(right):
    key = keyOf(right)
    expireOldState(key, currentWatermark)
    matches = state[key].leftRecords.filter(
        left -> withinWindow(left, right) && predicate(left, right))
    for left in matches:
        emit(combine(left, right))
    state[key].rightRecords.add(right)
    scheduleCleanup(key, expiryOf(right))
```

Đoạn pseudocode trên minh họa logic cho inner join; nó chưa xử lý đồng bộ đồng thời, bản ghi trùng, outer join, watermark cụ thể hoặc checkpoint. Một runtime thực tế cần thực hiện cập nhật trạng thái và ghi nhận đầu ra theo cơ chế bảo đảm nhất quán của nền tảng.

### 7.1. TTL và dọn trạng thái

Nếu khóa chỉ xuất hiện một lần, trạng thái có thể được xóa sau khi đã khớp và hoàn tất mọi lần phát cần thiết. Nếu một phía có nhiều bản ghi, không thể xóa cả bucket ngay sau cặp đầu tiên. Cần biết khi nào không còn bản ghi hợp lệ có thể tới, ví dụ khi cửa sổ đóng hoặc TTL hết hạn.

TTL chỉ giới hạn **thời gian giữ state theo processing time** trong một số hệ thống; nó không tự tương đương với event-time window. Nếu nguồn bị chậm, TTL ngắn có thể xóa trạng thái trước khi đối tác đến. Vì vậy, lựa chọn dọn trạng thái phải gắn với mô hình thời gian, watermark và SLA của nguồn.

## 8. Điều kiện khớp phức hợp và temporal join

Nhiều nghiệp vụ không thể chỉ dùng phép bằng khóa. Một số dạng predicate phổ biến:

| Điều kiện | Ví dụ | Lưu ý |
|---|---|---|
| Khóa + khoảng thời gian | Cùng `deviceId`, cách nhau không quá 5 giây | Cần chọn event time hay processing time |
| Khóa + trạng thái | Cùng `orderId`, payment có trạng thái `SETTLED` | Trạng thái có thể đổi theo thời gian |
| Khóa + khoảng số | Cùng `productId`, nhiệt độ nằm trong ngưỡng | Cần xác định đơn vị và biên inclusive/exclusive |
| Khóa ghép | `(tenantId, accountId)` | Cần chuẩn hóa từng thành phần |
| Temporal/as-of join | Ghép với phiên bản hồ sơ có hiệu lực tại thời điểm sự kiện | Cần lưu lịch sử phiên bản và khoảng hiệu lực |

### 8.1. Temporal/as-of join

Giả sử luồng giao dịch cần lấy tỷ giá có hiệu lực **tại thời điểm giao dịch**. Luồng tỷ giá phát các phiên bản:

```text
USD/EUR = 0.91, validFrom = 09:00
USD/EUR = 0.92, validFrom = 10:30
```

Giao dịch lúc `10:10` phải ghép với tỷ giá `0.91`, còn giao dịch lúc `10:45` ghép với `0.92`. Điều kiện thường là:

\[
rate.validFrom\le transaction.eventTime
\]

và chọn bản ghi có `validFrom` lớn nhất nhưng không vượt quá thời điểm giao dịch, trong cùng cặp tiền. Đây là dạng **as-of join**, không phải join bằng timestamp bằng nhau.

Nếu nguồn tỷ giá phát dữ liệu sửa hồi tố, kết quả đã phát có thể cần được cập nhật hoặc giữ lại phiên bản được dùng để audit. Cần quy định rõ dùng **thời điểm sự kiện** hay **thời điểm hệ thống biết thông tin** (bitemporal semantics) để tránh thay đổi kết quả quá khứ một cách bất ngờ.

### 8.2. Điều kiện khớp không gian hoặc phạm vi

Trong một số bài toán, predicate có thể là khoảng cách hoặc phạm vi: thiết bị cùng `siteId` và cách nhau dưới 100 mét; cảm biến cùng khu vực và đo trong một cửa sổ. Khi đó không phải mọi bản ghi có cùng khóa đều khớp. Có thể cần index không gian, bucketing hoặc bước lọc thô rồi xác minh predicate chính xác. Nếu dùng geohash hoặc bucket để tăng tốc, hai vị trí sát biên ô có thể thuộc bucket khác nhau; phải kiểm tra lân cận để không bỏ sót cặp hợp lệ.

## 9. Ví dụ Java: join theo khóa trong bộ nhớ

Ví dụ sau minh họa inner join một-một cho hai danh sách hữu hạn bằng `Map`. Nó phù hợp để hiểu nguyên tắc khóa; không phải engine stream phân tán và không quản lý event time hoặc backpressure.

```java
import java.util.*;

public class KeyedJoinDemo {
    record Order(String orderId, String customerId, long totalCents) {}
    record Payment(String paymentId, String orderId, String status,
                   long amountCents) {}
    record OrderPayment(Order order, Payment payment) {}

    static List<OrderPayment> innerJoin(
            List<Order> orders, List<Payment> payments) {
        Map<String, List<Payment>> byOrder = new HashMap<>();
        for (Payment payment : payments) {
            byOrder.computeIfAbsent(payment.orderId(), ignored -> new ArrayList<>())
                    .add(payment);
        }

        List<OrderPayment> result = new ArrayList<>();
        for (Order order : orders) {
            for (Payment payment : byOrder.getOrDefault(
                    order.orderId(), List.of())) {
                // Điều kiện bổ sung: chỉ ghép thanh toán đã quyết toán
                // và có số tiền bằng tổng đơn hàng.
                if ("SETTLED".equals(payment.status())
                        && payment.amountCents() == order.totalCents()) {
                    result.add(new OrderPayment(order, payment));
                }
            }
        }
        return result;
    }

    public static void main(String[] args) {
        var orders = List.of(
                new Order("O-1", "C-1", 12500),
                new Order("O-2", "C-2", 9000));
        var payments = List.of(
                new Payment("P-1", "O-1", "SETTLED", 12500),
                new Payment("P-2", "O-2", "PENDING", 9000),
                new Payment("P-3", "O-9", "SETTLED", 7000));

        innerJoin(orders, payments).forEach(System.out::println);
        // Chỉ có cặp O-1 / P-1.
    }
}
```

Lưu thành `KeyedJoinDemo.java`, chạy bằng JDK 17 trở lên:

```bash
javac KeyedJoinDemo.java
java KeyedJoinDemo
```

Trong ví dụ:

- `byOrder` là hash table ánh xạ `orderId` sang danh sách thanh toán.
- Vòng lặp ngoài duyệt từng đơn hàng; vòng trong kiểm tra mọi payment cùng khóa.
- Predicate bổ sung yêu cầu `SETTLED` và `amountCents` khớp `totalCents`.
- Nếu có nhiều payment cùng khóa và cùng điều kiện, kết quả có thể có nhiều cặp; mã không tự đảm bảo một-một.

Nếu nghiệp vụ yêu cầu đúng một payment cho mỗi đơn, cần xác định tính duy nhất và hành vi khi có hai payment hợp lệ: báo lỗi dữ liệu, chọn bản ghi mới nhất theo thời gian cùng tie-breaker, hoặc tổng hợp. Không nên chọn phần tử đầu tiên của `List` mà không có thứ tự xác định.

## 10. Phân vùng và thực thi phân tán

Khi hai luồng được xử lý trên nhiều worker, các bản ghi cùng khóa cần được đưa đến cùng nơi lưu state hoặc có cơ chế tra cứu trạng thái nhất quán. Cách phổ biến là **partition theo hash của khóa**:

\[
partition(k)=hash(k)\bmod N,
\]

với \(N\) là số partition. Producer của cả hai luồng phải dùng cùng quy tắc để các bản ghi cùng khóa đến cùng partition. Khi thay đổi số partition, thay đổi thuật toán hash hoặc chuyển hệ thống, cần chiến lược di chuyển state và tránh chia đôi một khóa giữa hai worker trong lúc chuyển tiếp.

### 10.1. Hot key và skew

Nếu phần lớn bản ghi có cùng một `customerId` hoặc `tenantId`, partition tương ứng sẽ nhận tải lớn hơn nhiều partition khác. Đây là **data skew/hot key**. Tăng số worker không giải quyết triệt để nếu cùng khóa vẫn buộc về một partition.

Các biện pháp có thể cân nhắc:

- Chọn khóa ghép có độ phân biệt phù hợp nhưng vẫn bảo toàn ý nghĩa join.
- Tách tiền xử lý/tổng hợp theo shard phụ, sau đó hợp kết quả ở bước cuối nếu phép toán cho phép.
- Dùng broadcast cho bảng tham chiếu nhỏ, hoặc cache bản ghi dimension nếu dữ liệu thay đổi theo chính sách rõ ràng.
- Theo dõi số bản ghi, kích thước state và độ trễ trên từng partition.

Không thêm thành phần ngẫu nhiên vào khóa chỉ để phân tán tải nếu hai luồng không thể tái tạo cùng khóa đó; làm vậy sẽ phá khả năng ghép.

### 10.2. Retry, duplicate và nhất quán đầu ra

Trong hệ thống phân tán, một sự kiện có thể được giao lại sau lỗi worker. Nếu cùng cặp bản ghi được xử lý hai lần, sink có thể nhận hai kết quả join giống nhau. Cần định danh kết quả ổn định, chẳng hạn `(leftEventId, rightEventId, joinVersion)`, và chính sách idempotency hoặc giao dịch phù hợp. Checkpoint của state và offset nguồn cũng phải nhất quán với đầu ra theo mức đảm bảo mà hệ thống công bố.

Không nên gọi join là “exactly once” chỉ vì code kiểm tra cặp trước khi phát. Đảm bảo đó còn phụ thuộc việc lưu state, checkpoint, commit offset, sink và cách khôi phục sau crash.

## 11. Backpressure và giới hạn state

Join thường cần giữ một phía chờ phía còn lại. Nếu luồng trái phát nhanh hơn luồng phải hoặc một key có quá nhiều bản ghi, state tăng dần. Những giới hạn cần có:

| Giới hạn | Mục đích | Hành động khi vượt |
|---|---|---|
| Số bản ghi chờ trên mỗi key | Ngăn một key chiếm toàn bộ bộ nhớ | Báo lỗi, spill hoặc giới hạn theo hợp đồng |
| Tổng dung lượng state | Giữ tài nguyên hệ thống ổn định | Backpressure, spill hoặc từ chối dữ liệu |
| TTL/window | Giới hạn tuổi của bản ghi không được ghép | Phát unmatched/late hoặc dọn theo chính sách |
| Số kết quả mỗi key | Ngăn nổ số lượng khi cardinality N:M | Giới hạn, tổng hợp hoặc yêu cầu nghiệp vụ rõ |
| Số tác vụ in-flight | Không để downstream quá tải | Điều chỉnh demand hoặc số worker |

Trong Reactive Streams, subscriber có thể yêu cầu `request(n)` để giới hạn lượng phần tử upstream gửi. Nhưng **backpressure không tự giải quyết state của join**: một bản ghi đã nhận có thể cần được giữ nhiều phút để chờ đối tác. Engine vẫn cần giới hạn state, TTL/window và chính sách khi một luồng bị lệch tốc độ.

Với hai luồng, việc điều tiết có thể cần cân bằng cả hai phía. Nếu chỉ dừng luồng nhanh mà không có cách tiếp tục nhận luồng chậm, join có thể trì hoãn chính dữ liệu cần để hoàn tất cặp. Chính sách demand cần dựa trên khả năng chứa state và tiến độ của từng nguồn.

## 12. Quan sát và kiểm thử keyed join

Khi vận hành, cần theo dõi không chỉ số kết quả mà cả **chất lượng khớp**:

- số bản ghi nhận ở từng luồng;
- số khóa duy nhất, số khóa không có đối tác và số khóa có nhiều đối tác;
- số cặp phát ra trên mỗi key, tỷ lệ match;
- số bản ghi bị loại do predicate, timestamp ngoài window hoặc khóa thiếu;
- số late event, duplicate và lần retry;
- kích thước state, tuổi bản ghi chờ, số timer và độ trễ cleanup;
- tải theo partition, phân bố hot key và số tác vụ in-flight.

Một tập kiểm thử hữu ích:

1. **Đến lệch thứ tự:** payment đến trước order và ngược lại; kết quả cuối phải giống nhau nếu cả hai còn trong phạm vi khớp.
2. **Khóa khác nhau:** không phát cặp khi `orderId` không khớp.
3. **Khóa null/thiếu:** đi đúng nhánh lỗi hoặc unmatched theo hợp đồng.
4. **Nhiều bản ghi cùng khóa:** kiểm tra số cặp theo cardinality, không giả định một-một.
5. **Predicate sai:** cùng khóa nhưng sai trạng thái, tiền tệ hoặc thời gian không được ghép.
6. **Biên cửa sổ:** kiểm tra chính xác thời điểm bằng ngưỡng, trước ngưỡng và sau ngưỡng.
7. **Late event:** xác nhận hành vi sau watermark theo chính sách.
8. **Restart/retry:** không phát trùng ngoài hợp đồng sau khôi phục.
9. **Hot key và tải cao:** state không tăng vô hạn và độ trễ được quan sát.

Nên kiểm tra cả **safety** (không ghép nhầm, không phát sai cặp) và **liveness** (cặp hợp lệ cuối cùng được phát hoặc kết thúc theo timeout xác định). Một hệ thống có tỷ lệ match cao nhưng ghép sai tenant vẫn không an toàn; một hệ thống không ghép sai nhưng giữ unmatched vô thời hạn cũng không thể vận hành ổn định.

## 13. Bài tập tự thực hành

**Bài 1 — Chọn khóa ghép.** Hai luồng `orders` và `payments` đều có `orderId`, nhưng `orderId` chỉ duy nhất trong từng `tenantId`. Hãy xác định khóa ghép và nêu một ví dụ cho thấy điều gì xảy ra nếu chỉ ghép bằng `orderId`.

**Bài 2 — Cardinality.** Với khóa `O-17`, luồng trái có 3 bản ghi và luồng phải có 2 bản ghi. Inner join theo khóa có thể tạo tối đa bao nhiêu cặp? Nếu chỉ cần biết bên phải có ít nhất một bản ghi, nên dùng loại join nào?

**Bài 3 — Điều kiện thời gian.** `OrderCreated` xảy ra lúc 10:00, `PaymentSettled` lúc 10:25. Predicate cho phép thanh toán từ 0 đến 30 phút sau khi tạo đơn. Nếu payment được hệ thống nhận lúc 11:10, dùng event time hay processing time để đánh giá? Điều gì xảy ra nếu watermark đã vượt cửa sổ?

**Bài 4 — Outer và anti join trên stream.** Một order chưa thấy payment sau 2 phút. Vì sao không thể kết luận ngay rằng đơn chưa thanh toán nếu payment có thể đến trễ? Hãy đề xuất cơ chế xác định unmatched.

**Bài 5 — Nối nhiều lần thử thanh toán.** Một order có hai payment `PENDING` và `SETTLED`. Nếu join tất cả theo `orderId`, điều gì xảy ra? Hãy mô tả predicate hoặc bước chọn bản ghi để chỉ tạo một hóa đơn hợp lệ.

### Gợi ý đáp án

- **Bài 1:** Khóa ghép `(tenantId, orderId)`. Nếu chỉ dùng `orderId`, `tenant-A/O-17` có thể bị ghép với payment của `tenant-B/O-17`.
- **Bài 2:** Tối đa \(3\times2=6\) cặp. Nếu chỉ cần kiểm tra tồn tại, dùng semi join để không nhân bản bản ghi trái.
- **Bài 3:** Dùng event time vì điều kiện nghiệp vụ nói về thời điểm sự kiện xảy ra; payment lúc 10:25 vẫn nằm trong cửa sổ dù nhận lúc 11:10. Nếu watermark đã đóng cửa sổ, phải áp dụng chính sách late event (bỏ, side output hoặc cập nhật kết quả nếu hỗ trợ).
- **Bài 4:** Chưa thấy payment chưa chứng minh không có payment; cần window/timeout hoặc watermark để xác định thời hạn nhận. Sau khi đóng cửa sổ mới phát unmatched/anti-join result theo hợp đồng.
- **Bài 5:** Join trực tiếp tạo nhiều cặp, kể cả với `PENDING`, nếu không có predicate. Lọc `status='SETTLED'` và quy định tính duy nhất; nếu có nhiều bản ghi `SETTLED`, chọn theo thứ tự event time cùng tie-breaker hoặc báo lỗi cardinality.

## 14. Tổng kết

**Nối theo khóa** ghép các bản ghi có cùng định danh nghiệp vụ; **điều kiện khớp** bổ sung quy tắc về trạng thái, thời gian, đơn vị hoặc phạm vi. Thiết kế join phải làm rõ loại join, cardinality, cách xử lý khóa thiếu/trùng, phạm vi thời gian và vòng đời state. Với luồng vô hạn, watermark/window/TTL giúp xác định lúc nào có thể kết luận unmatched và giải phóng bộ nhớ.

Trong **DATAFLOW_PROGRAMMING**, keyed join là nút hợp nhất quan trọng để kết hợp nhiều nguồn bất đồng bộ và phân tán. Hãy giữ khóa tương quan xuyên suốt pipeline, phân vùng hai luồng theo cùng quy tắc, giới hạn state và kết quả, xử lý late/duplicate event có chủ đích, rồi kiểm thử cả tính đúng của cặp ghép lẫn khả năng tiến triển dưới tải thực tế.
