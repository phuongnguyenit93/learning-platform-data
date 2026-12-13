# Lưu nhiều góc nhìn dẫn xuất mà không có cơ chế cập nhật nhất quán

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **nhiều góc nhìn dẫn xuất** (*derived views/projections*) của cùng dữ liệu có thể khiến hệ thống tự mâu thuẫn, dù từng cấu trúc dữ liệu nhìn riêng đều hợp lệ.
2. Phân biệt **nguồn sự thật** (*source of truth*), **dữ liệu dẫn xuất**, **cache**, **chỉ mục**, **bảng tổng hợp**, **materialized view** và **read model**.
3. Xác định bất biến chéo giữa các biểu diễn: `ordersById`, `openOrderIds`, `paidTotalsByCustomer`, `totalPaidCents`, index ID→slot và các cột SoA.
4. Nhận diện lỗi cập nhật thiếu nhánh, lỗi khi exception xảy ra giữa chừng, race condition, stale cache, delete/tombstone, dữ liệu từ hai version và sự kiện xử lý lặp.
5. So sánh các chiến lược: **tính lại khi đọc**, **cập nhật gia tăng**, **rebuild theo lô**, **snapshot bất biến công bố nguyên tử**, **giao dịch DB** và **đồng bộ read model bất đồng bộ**.
6. Thiết kế cơ chế publication để reader nhìn thấy **một phiên bản nhất quán**, thay vì trộn bản cũ với bản mới của từng index.
7. Hiểu vì sao `volatile` riêng cho từng trường, `ConcurrentHashMap` riêng cho từng bảng hay event delivery “at least once” **không tự tạo transaction nhiều trường**.
8. Viết ví dụ **Java 17** dùng canonical data và `AtomicReference` đến một snapshot chứa nhiều góc nhìn, với batch all-or-nothing và optimistic version check.
9. Tạo **golden tests**, kiểm thử bất biến, lỗi overflow, update/delete, concurrent writers, snapshot lifetime và các phép đối soát phát hiện divergence.
10. Chọn chiến lược giữ góc nhìn dẫn xuất bằng **chi phí truy vấn, tỷ lệ cập nhật, yêu cầu độ mới, bộ nhớ, consistency và khả năng phục hồi**, không chỉ vì một phép đọc nhanh.
11. Liên hệ với Data-Oriented Programming (DOP) và Data-Oriented Design (DOD): hợp đồng dữ liệu rõ, ít trạng thái biến đổi, bố cục bộ nhớ tách khỏi nghiệp vụ, ECS/SoA/batch tối ưu nhưng vẫn giữ identity và version.
12. Xây kế hoạch sửa hệ thống đang có nhiều cache/index: đo chênh lệch, chốt nguồn sự thật, tạo reconciliation, rollout an toàn và rollback được.

---

## 1. Lỗi thường gặp: một sự thật nhưng nhiều nơi đều muốn “có quyền đúng”

Giả sử một service đơn hàng duy trì cùng lúc:

- `ordersById: Map<OrderId, Order>` — thông tin từng đơn.
- `openOrderIds: Set<OrderId>` — các đơn chưa hoàn tất.
- `paidTotalsByCustomer: Map<CustomerId, Summary>` — số đơn đã thanh toán và tổng tiền.
- `totalPaidCents: long` — tổng đã thanh toán toàn hệ thống.
- Một cache response theo ID, hoặc một bản sao phân tích ở service khác.

Tất cả đều **liên quan tới cùng các `Order`**, nhưng không có cách cập nhật nguyên tử hay kiểm tra phiên bản.

Một lần đơn số 90 chuyển từ `OPEN` sang `PAID` có thể khiến:

```text
ordersById[90].status      = PAID      (đã cập nhật)
openOrderIds.contains(90) = true      (quên xóa)
paidTotalsByCustomer[7]  = 2500      (chưa cộng 1200)
totalPaidCents           = 3700      (đã cộng 1200)
```

Mỗi lời đọc đều “thành công”, không nhất thiết có exception. Nhưng hệ thống vừa nói **đơn 90 đã thanh toán**, vừa nói **đơn 90 đang mở**, đồng thời tổng theo khách không khớp tổng toàn hệ thống.

Đây là lỗi cốt lõi của bài **“Lưu nhiều góc nhìn dẫn xuất mà không có cơ chế cập nhật nhất quán”**, thuộc chương **Lỗi thường gặp** của module **DATA_ORIENTED_PROGRAMMING**.

Trong DOP, chúng ta muốn dữ liệu và quy tắc rõ ràng, phép xử lý có đầu vào/đầu ra xác định, giảm trạng thái biến đổi trùng lặp. Trong DOD, chúng ta có thể dùng SoA, memory layout, ECS, batch hoặc SIMD để đạt locality và throughput. Cả hai tư duy đều **không** cho phép một index nhanh hơn nhưng trỏ sai thực thể, hoặc một tổng hợp truy vấn nhanh nhưng không phản ánh canonical state.

### 1.1. Trục trặc này khác gì “cache stale bình thường”?

**Có thể chấp nhận stale** nếu hợp đồng nói rõ một read model được phép trễ 30 giây, có watermark/version và người dùng biết nó là snapshot cũ. **Không chấp nhận được** nếu:

- Ngay trong cùng một “snapshot”, `order.status=PAID` nhưng `openOrderIds` vẫn có ID đó.
- Một transaction confirmation đọc giá trị cũ dù contract đòi read-your-writes.
- Tổng tiền do retry bị cộng hai lần.
- Một API ghép hai projections thuộc hai version khác nhau mà không thông báo.
- Cơ chế đồng bộ đã chậm hơn giới hạn hứa hẹn và không có cảnh báo.

**Vấn đề không phải mọi góc nhìn phải luôn mới tuyệt đối. Vấn đề là chúng phải có một hợp đồng nhất quán được định nghĩa, kiểm chứng và thực thi.**

## 2. Định nghĩa chính xác các vai trò dữ liệu

| Khái niệm | Vai trò | Ví dụ | Có thể tạo lại từ gì? |
|---|---|---|---|
| **Canonical state/source of truth** | Dữ liệu có thẩm quyền theo hợp đồng | `ordersById` trong demo | Theo chính sách lưu trữ/backup |
| **Derived view/projection** | Giá trị tính từ canonical state | `openOrderIds` | Lọc orders có `OPEN` |
| **Secondary index** | Đường truy cập nhanh tới dữ liệu | `idToSlot`, `statusToIds` | Scan canonical records |
| **Aggregate/materialized summary** | Kết quả tính trước | `paidTotalsByCustomer` | Group/SUM từ orders |
| **Cache** | Bản lưu tạm của kết quả đọc/tính | `orderDtoCache` | Fetch/compute lại từ source |
| **Read model** | Biểu diễn tối ưu cho use case đọc | Analytical columnar replica | CDC/backfill + policy |
| **Snapshot** | Một phiên bản dữ liệu được quan sát cùng lúc | `State(version=8, views...)` | Từ cùng canonical revision |
| **Event log** | Lịch sử sự kiện theo contract | OrderPaid(eventId, orderId...) | Tùy hệ thống: có thể là nguồn sự thật hoặc chỉ kênh truyền |

Không có luật “database luôn là nguồn sự thật”: trong event sourcing, log có thể authoritative và bảng/query models là projections; trong một transactional service, bảng orders mới là authoritative. Cần **chọn rõ** nơi nào có quyền quyết định trạng thái, và khi xung đột thì lấy gì để đối soát.

### 2.1. Derived view là một hàm của canonical state

Lý tưởng hóa:

\[
V_i = f_i(S),
\]

với:

- \(S\): canonical state tại một version.
- \(f_i\): quy tắc tạo view thứ \(i\).
- \(V_i\): view được công bố.

Với trạng thái có version:

\[
V_{i,v}=f_i(S_v).
\]

Nếu reader ghép `V_1` ở version 12 và `V_2` ở version 11, chưa chắc bộ dữ liệu đó là hình ảnh hợp lệ của **bất kỳ** `S_v` nào.

### 2.2. Không phải mọi “trùng dữ liệu” đều xấu

Denormalization, cache, indexes và materialized views có thể rất cần thiết:

- Truy vấn liên tục nhưng cập nhật hiếm.
- Aggregate trên hàng tỷ row đắt nếu tính lại mỗi lần.
- ECS cần nhiều cột riêng để quét tuần tự.
- Search index cần biểu diễn khác row DB.
- Sản phẩm cần read model phục vụ API không tải nhiều lần vào DB.

Lỗi ở đây không phải **tồn tại nhiều view**, mà là **lưu và sử dụng chúng mà không thiết kế cập nhật, độ mới, ownership và recovery**.

## 3. Từ bất biến nghiệp vụ đến bất biến chéo của từng representation

Một hệ thống có thể tạo 10 cache rất nhanh, nhưng nếu không biết phải giữ bất biến nào thì không biết lúc nào nó sai.

### 3.1. Bộ bất biến của ví dụ đơn hàng

Quy ước demo:

- `Order` có ID và customer ID dương, số tiền cent không âm.
- `Status` thuộc `OPEN`, `PAID`, `CANCELLED`.
- `ordersById` là canonical state.
- `openOrderIds` chứa **chính xác** IDs của orders có `OPEN`.
- `paidTotalsByCustomer[c]` đếm và cộng tiền của orders `PAID` của khách `c`.
- `totalPaidCents` bằng tổng `amountCents` của tất cả orders `PAID`.
- Orders `CANCELLED` không đóng góp vào totals trong **quy tắc demo**.

Ta cần:

\[
OpenIds(S)=\{o.id \mid o\in S,\ o.status=OPEN\}.
\]

\[
PaidCount(c,S)=|\{o\in S\mid o.customerId=c,\ o.status=PAID\}|.
\]

\[
PaidSum(c,S)=
\sum_{\substack{o\in S\\o.customerId=c\\o.status=PAID}}
o.amountCents.
\]

\[
TotalPaid(S)=\sum_{o:\,o.status=PAID}o.amountCents.
\]

Và bất biến chéo:

\[
TotalPaid(S)=\sum_c PaidSum(c,S).
\]

**Lưu ý:** quy tắc `CANCELLED` không tính vào báo cáo và không có refund là lựa chọn minh họa, không phải luật kế toán chung. Production phải định nghĩa thanh toán, refund, chargeback, currency và time windows phù hợp.

### 3.2. Bất biến identity quan trọng hơn tổng

Giả sử hai đơn có số tiền 100 và 200 bị đổi trạng thái hoặc lẫn customerId. Tổng toàn cục vẫn có thể bằng 300 dù mỗi khách bị ghi sai.

Vì vậy chỉ kiểm tra:

```java
assertEquals(sumOfCustomerTotals, totalPaidCents);
```

**không đủ**. Phải kiểm tra từng ID/status/customer và từng nhóm aggregate. Bản total trùng nhau có thể là **lỗi đối xứng tự triệt tiêu**.

### 3.3. Bất biến SoA/AoS và ECS

Ngoài quy tắc nghiệp vụ, storage theo cột hoặc ECS có bất biến cấu trúc:

```text
ids.length == x.length == y.length == enabled.length
idToSlot[ids[i]] == i
generation(handle) còn hợp lệ
mỗi entity có đúng component set theo archetype
```

Một lỗi `swap-remove` có thể chuyển `position[i]` nhưng không chuyển `velocity[i]`. Khi đó một view vẫn “đủ chiều dài” nhưng **đã ghép dữ liệu của hai entity khác nhau**. Bất biến nội dung theo ID phải đi kèm bất biến kích thước mảng.

## 4. Cùng một thay đổi, nhiều đường cập nhật dễ quên

### 4.1. Khi chuyển `OPEN → PAID`

Một lệnh thanh toán thành công có thể cần cập nhật:

1. `ordersById[orderId].status`.
2. Xóa `orderId` khỏi `openOrderIds`.
3. Tăng count ở `paidTotalsByCustomer[customerId]`.
4. Cộng số tiền vào `paidTotalsByCustomer[customerId].sumCents`.
5. Cộng vào `totalPaidCents`.
6. Invalidate cache của `OrderView`.
7. Phát event/read-model delta theo cùng version.
8. Ghi audit/transaction record nếu contract cần.

Một lập trình viên thêm bước (1) ở code path mới nhưng quên (2)–(8); hoặc lỗi xảy ra tại bước (4) sau khi (1)–(3) đã mutate.

### 4.2. Khi cập nhật một order đã `PAID`

Nếu số tiền đổi từ 1000 thành 1200 cent (giả sử nghiệp vụ cho phép), không được cộng 1200 **mà quên trừ 1000**. Công thức delta đúng:

\[
\Delta =1200-1000=200\text{ cents}.
\]

Nếu customer ID cũng đổi, cần chuyển cả count và sum giữa hai khách. Nếu transaction đã xuất hóa đơn/thu tiền thì có thể **không được sửa giá trực tiếp**: phải tạo adjustment/refund record theo contract.

### 4.3. Khi xóa một order

Nếu order `PAID` bị xóa khỏi canonical state:

- Giảm đúng count và total của customer theo business rule.
- Giảm tổng toàn cục.
- Cập nhật secondary indexes.
- Không để cache/trả ID đã xóa.
- Phát tombstone/delete event nếu read model khác cần loại row.
- Bảo vệ idempotency nếu delete được gửi lại.

Nhưng production có thể **cấm hard-delete** đơn đã thanh toán vì audit, retention hoặc kế toán. Khi đó lệnh xóa phải được từ chối và view dẫn xuất theo trạng thái mới phù hợp. Không để một demo storage quyết định quy tắc pháp lý hay kế toán.

### 4.4. Khi rollback hoặc exception

```java
ordersById.put(id, paid);
openOrderIds.remove(id);
paidTotalCents = Math.addExact(paidTotalCents, amount);
// Nếu tại đây ArithmeticException vì overflow,
// hai cấu trúc trên đã bị thay đổi!
```

Một `synchronized` bao quanh đoạn code **không tự rollback** các mutation đã hoàn tất trước exception. Nó chỉ ngăn thread khác chen vào trong thời gian khóa được giữ.

Cần **staging rồi commit**, transaction, undo log đúng, hoặc rebuild từ canonical state đã được commit một cách nhất quán.

## 5. Ba kiểu lỗi tính nhất quán phải phân biệt

| Lỗi | Dấu hiệu | Ví dụ | Hướng phát hiện |
|---|---|---|---|
| **Intra-snapshot divergence** | Các view trong một version không khớp nhau | Order PAID vẫn nằm trong OPEN set | Cross-view invariants |
| **Cross-version tearing** | Reader ghép dữ liệu từ hai version | ID map mới + columns cũ | Snapshot/publish atomic |
| **Expected staleness bị hiểu sai** | Một replica hợp lệ nhưng cũ hơn source | Dashboard ở offset 120, source 125 | Watermark và freshness contract |
| **Missed update** | Một sự kiện chưa được áp vào view | Projection bỏ qua OrderPaid | Offset/sequence reconciliation |
| **Duplicate update** | Một sự kiện áp hai lần | Count hoặc revenue bị cộng đôi | Idempotency/event ID |
| **Reordered update** | Update v8 áp trước update v7 | State cuối quay ngược | Version/ordering |
| **Partial commit** | Chỉ vài index đã thay khi lỗi | Throw sau mutate primary map | Failure injection |
| **Stale cache entry** | Cache giữ kết quả cũ | API trả trạng thái OPEN | Invalidation/TTL/version |
| **Wrong-identity view** | Index trỏ sai đối tượng | ECS slot đã bị tái sử dụng | ID/generation checks |
| **Spec mismatch** | Hai view tính khác quy tắc | Một view lọc CANCELLED, view kia không | Contract/spec version |

**Không xử lý mọi trường hợp bằng cùng một “flush cache”**. Một cache stale có thể làm mới được; một số tiền bị cộng đôi do retry cần đối soát logic và nguồn sự thật.

## 6. Vì sao cập nhật từng Map hoặc volatile field chưa đủ?

### 6.1. Nhiều lời ghi không tạo một phép ghi nguyên tử

```java
// Phản ví dụ, mỗi collection có thể thread-safe
// nhưng toàn bộ nhóm cập nhật không atomic.
ordersById.put(id, paidOrder);
openOrderIds.remove(id);
paidTotalsByCustomer.compute(customerId, ...);
totalPaidCents.addAndGet(amount);
```

Dùng `ConcurrentHashMap`, `ConcurrentSkipListSet` và `AtomicLong` giúp từng thao tác có bảo đảm riêng, **không biến chuỗi bốn thao tác thành một transaction**. Reader chen giữa có thể quan sát partial state.

### 6.2. Hai biến volatile cũng không là snapshot

```java
volatile Map<Integer, Order> orders;
volatile Set<Integer> openIds;

// Writer:
orders = newOrders;
openIds = newOpenIds;
```

Reader có thể thấy `orders` mới và `openIds` cũ, vì hai phép publish xảy ra ở **hai bước**. `volatile` cung cấp visibility/order cho các truy cập tương ứng, không gộp nhiều trường thành atomic publication.

### 6.3. Reader đọc từng getter không chắc cùng version

```java
Map<Integer, Order> orders = service.orders();
Set<Integer> opens = service.openIds();
```

Ngay cả khi từng getter trả snapshot immutable, một writer có thể commit giữa hai lời gọi. Để đọc nhiều view nhất quán, caller cần **một đối tượng snapshot duy nhất**, hoặc API transaction/read-lock đủ bao trọn.

### 6.4. Lock có đúng tác dụng — nhưng phạm vi phải rõ

Một `synchronized` duy nhất cho cả read/write có thể bảo vệ compound invariants **nếu mọi đường truy cập đều dùng đúng lock** và implementation không publish state nửa chừng khi exception. Nếu một callback hoặc reference tới mutable map thoát ra ngoài, lock không còn đủ.

**Chọn một owner và một điểm công bố** thường dễ review hơn duy trì nhiều lock trên các collection dẫn xuất độc lập.

## 7. Thời điểm nào nên tính lại khi đọc thay vì cache?

Không phải mọi phép đọc đều cần một materialized view.

### 7.1. Derived on demand: ít state, nhiều CPU khi đọc

Ví dụ chỉ có canonical `ordersById`:

```java
long totalPaid(Map<Integer, Order> orders) {
    long sum = 0;
    for (Order order : orders.values()) {
        if (order.status() == OrderStatus.PAID) {
            sum = Math.addExact(sum, order.amountCents());
        }
    }
    return sum;
}
```

Ưu điểm:

- Không có mutable `paidTotal` riêng để quên đồng bộ.
- Dễ kiểm chứng bằng golden results.
- Kết quả đúng theo snapshot đầu vào.
- Không cần invalidation.

Đổi lại, mỗi query phải duyệt `O(N)` records theo mô hình đơn giản; với hàng triệu orders và nhiều query/s có thể không phù hợp.

### 7.2. Materialized view: đọc nhanh, cập nhật phức tạp

Nếu `totalPaidCents` được tính sẵn:

- Query gần `O(1)` trong RAM.
- Mỗi update có thêm chi phí giữ chỉ mục và invariant.
- Memory/storage footprint tăng.
- Recovery/rebuild logic phức tạp hơn.
- Một lỗi bỏ sót update có thể kéo dài cho đến lúc reconcile.

### 7.3. Câu hỏi lựa chọn

- `N` bao nhiêu? Có nằm trong cache/RAM không?
- Bao nhiêu read và write mỗi giây?
- Query cần một record theo ID hay scan nhóm lớn?
- Có cần tổng luôn đúng theo transaction mới commit không?
- Chi phí tính lại, cập nhật gia tăng và rebuild là bao nhiêu?
- Có thể trả kết quả trễ một chút hoặc cache theo TTL không?
- Có nguồn sự thật đáng tin để rebuild không?
- Có đủ ngân sách bộ nhớ, vận hành, logging, monitoring không?

Không materialize một phép tính `O(10)` chỉ vì “query nhiều lần”; cũng không ép scan hàng tỷ row mỗi request khi có nhu cầu aggregate thật.

## 8. Các chiến lược cập nhật phổ biến

### 8.1. Recompute on read

Giữ canonical state duy nhất, tính lại view khi client hỏi.

```text
Canonical orders snapshot
          |
          v
pure filter / group / sum
          |
          v
query result
```

**Thích hợp:** dữ liệu nhỏ, query hiếm, cần đơn giản, chấp nhận CPU scan.

### 8.2. Rebuild all projections khi canonical thay đổi

```text
Canonical S_v
    |
    +--> build openIds
    +--> build paidTotalsByCustomer
    +--> build totalPaid
    |
    v
publish State(v, all views)
```

**Thích hợp:** dữ liệu vừa phải, cập nhật không quá dày, muốn chứng minh tính đúng dễ; demo Java ở bài dùng cách này. Đánh đổi: mỗi update có thể tốn `O(N)` CPU/memory.

### 8.3. Incremental maintenance dưới một transaction/owner

Thay vì rebuild toàn bộ, tính delta:

```text
old order -> new order
  remove old contribution
  add new contribution
  update indexes
  validate
  commit all changes as one unit
```

**Thích hợp:** cập nhật dày, N lớn và có protocol rõ. Cần xử lý mọi transition, duplicate, delete, idempotency, overflow, conflict và rollback.

### 8.4. Materialized views trong database transaction

Nếu canonical table và bảng summary cùng một transactional database, có thể cập nhật trong **một transaction** với isolation/locking phù hợp, hoặc dùng cơ chế materialized view được engine hỗ trợ.

**Không mặc định mỗi database tự bảo đảm toàn bộ view cập nhật trong cùng commit**: một số materialized view được refresh thủ công/định kỳ, trigger có semantics riêng và read replicas có lag. Phải đọc hợp đồng engine cụ thể.

### 8.5. Asynchronous projection từ event log/CDC

Canonical source commit trước; change log được chuyển tới read model sau:

```text
Source of truth --committed changes--> CDC / outbox
                                      |
                                      v
                               projection worker
                                      |
                                      v
                            search/columnar/read model
```

**Thích hợp:** phân tách OLTP/OLAP, full-text search, dashboards lớn, chấp nhận eventual consistency và vận hành pipeline. Cần sequence, checkpoint, idempotency, lag metrics, backfill và reconciliation.

## 9. So sánh các lựa chọn bằng bảng quyết định

| Tiêu chí | Tính khi đọc | Rebuild + atomic snapshot | Gia tăng đồng bộ | Replica bất đồng bộ |
|---|---|---|---|---|
| Số bản state lưu | Ít | Canonical + derived snapshot | Canonical + indexes | Nhiều hệ |
| Chi phí read | Scan/group | Thường thấp | Thường thấp | Thấp theo engine |
| Chi phí update | Thấp | Có thể `O(N)` | Theo số index affected | Source nhanh, pipeline riêng |
| Độ mới | Theo canonical snapshot | Theo version vừa publish | Theo transaction | Có lag |
| Atomicity | Nhờ snapshot nguồn | Một publish nguyên tử | Cần transaction/lock/owner | Trong từng projection, không toàn hệ |
| Recovery | Dễ tính lại | Rebuild dễ hiểu | Cần reconcile hoặc rebuild | Backfill/CDC/replay |
| Memory/Storage | Thấp | Tăng theo projections | Tăng theo projections | Có thể lưu bản sao lớn |
| Rủi ro | Read cost cao | Build/peak memory | Quên delta/partial update | Duplicate/lag/order/outage |
| Khi nên thử | Ít data/read | Học thuật, moderate updates | High update throughput | Analytics/search/read isolation |

Không có lựa chọn tối ưu vĩnh viễn. Cần benchmark đúng workload, kiểm thử tính đúng và đánh giá chi phí vận hành.

## 10. Một snapshot có version là hợp đồng đọc quan trọng

Khi một API cần trả đồng thời `ordersById`, `openOrderIds` và tổng tiền, hãy thiết kế **một snapshot chứa cả ba**.

```text
                         +---------------------+
                         | AtomicReference     |
                         |        current      |
                         +----------+----------+
                                    |
                                    v
                 State(version=8)
                /        |         |          \
         ordersById  openIds   paidByCustomer  totalPaid
            |           |           |             |
          same version, same canonical base, immutable
```

Writer:

1. Đọc `State_v` hiện tại.
2. Tạo canonical candidate `S'` không làm đổi `State_v`.
3. Tính toàn bộ derived views từ `S'`.
4. Kiểm tra validation, overflow và invariants.
5. **Công bố duy nhất một reference** tới `State_{v+1}`, theo cơ chế đồng bộ phù hợp.
6. Reader lấy `State` **một lần** rồi dùng mọi view từ object đó.

### 10.1. Tại sao single-reference publication có ích?

Nếu tất cả field trong `State` là giá trị bất biến hoặc được sở hữu riêng và không sửa sau publish, một reader giữ reference `State_v` sẽ thấy các view từ **cùng một version**, ngay cả khi một writer công bố `State_{v+1}` trong lúc reader đang xử lý.

Mô hình này là **snapshot isolation cho việc đọc của chính instance RAM** theo phạm vi đã định, không phải một transaction DB tự động.

### 10.2. `AtomicReference` không tự đóng băng object

Phản ví dụ:

```java
record State(Map<Integer, Order> orders, Set<Integer> open) {}
AtomicReference<State> ref = ...;

// Một writer vẫn có thể sửa nội dung Map bên trong:
ref.get().orders().put(5, newOrder);
```

Reference vẫn trỏ cùng `State`, nhưng object bên trong bị mutate. `AtomicReference` chỉ bảo đảm thao tác trên **reference**, không cấp deep immutability cho tất cả object được tham chiếu.

Cần:

- Dữ liệu trong state là immutable, hoặc không bị mutate sau publish.
- Bản sao có sở hữu rõ, không có alias mutable thoát ra ngoài.
- Validation trước publish.
- Reader chỉ giữ/sử dụng snapshot, không nhận buffer có thể bị writer tái sử dụng.

### 10.3. Vấn đề version và vòng đời

Nếu version dùng `long`, phải định nghĩa hành vi khi vượt miền; trong ví dụ sẽ không cho `version++` wrap. Với hệ thống nhiều process, một số version cục bộ không đủ để so sánh thứ tự toàn cục; có thể cần transaction sequence, log offset, revision của source hoặc vector clocks tùy mô hình.

**Đừng dùng timestamp wall-clock làm phiên bản thứ tự tuyệt đối** nếu đồng hồ nhiều node có thể lệch hoặc hai commit trùng millisecond.

### 10.4. Một API trả nhiều view đúng cách

```java
State snapshot = store.view();
Order one = snapshot.ordersById().get(90);
boolean open = snapshot.openOrderIds().contains(90);
long paid = snapshot.totalPaidCents();
```

Ba giá trị cùng thuộc `snapshot.version()`. Tránh:

```java
Order one = store.view().ordersById().get(90);
boolean open = store.view().openOrderIds().contains(90);
long paid = store.view().totalPaidCents();
```

Vì ba lần `view()` có thể lấy **ba phiên bản khác nhau**, dù mỗi lần trả một State bất biến hoàn toàn hợp lệ.

## 11. Cập nhật gia tăng: đúng quy tắc delta mới được tối ưu

Rebuild tất cả từ canonical dễ chứng minh, nhưng có thể quá tốn CPU khi có hàng triệu record và hàng nghìn updates/s. Lúc đó cần **delta maintenance**.

### 11.1. Delta phải xét cả giá trị cũ và giá trị mới

Với một order có `old` và `next`, không chỉ “cộng next”. Nên định nghĩa:

```text
removeContribution(old):
  nếu old OPEN, bỏ old.id khỏi open set
  nếu old PAID, trừ 1 và trừ amount khỏi paid summary

addContribution(next):
  nếu next OPEN, thêm next.id vào open set
  nếu next PAID, cộng 1 và amount vào paid summary
```

Sau đó, một transition `OPEN → PAID`, `PAID → CANCELLED` hoặc chuyển customer đều có đường cập nhật thống nhất.

### 11.2. Chi phí của một delta được tối ưu thế nào?

Một hàm thuần có thể tính `DeltaPlan`:

```text
DeltaPlan:
  oldOrder
  newOrder
  openIdsToAdd/remove
  customerSummaryChanges
  totalPaidChange
  cacheKeysToInvalidate
  expectedVersion
```

Nhưng `DeltaPlan` chỉ là **dữ liệu mô tả**; apply phải bảo đảm tất cả thay đổi được commit nguyên khối. Nếu apply hai Map rồi fail trước trường thứ ba, plan thuần vẫn không cứu được state.

### 11.3. Không dùng phép trừ rồi cộng khi logic không phù hợp miền số

Nếu tổng là cent không âm, delta giữa old/new có thể âm. Dùng `Math.subtractExact`/`addExact` hoặc decimal/fixed-point đã định nghĩa để tránh wrap. Nếu currency khác nhau, không gộp vào cùng tổng mà không có currency dimension/FX policy.

Ví dụ `oldPaid=100`, `newPaid=120` thì delta +20 cent. Nếu refund/chargeback cần sự kiện riêng, không nên mô hình hóa đơn giản thành “sửa PAID amount xuống” chỉ để thuật toán tiện hơn.

### 11.4. Thêm chỉ mục nghĩa là thêm một nghĩa vụ cập nhật

Mỗi index mới có chi phí:

- Các code paths create/update/delete.
- Locking/version/snapshot constraints.
- Bộ nhớ và fragmentation.
- Rebuild/backfill.
- Test các transition.
- Theo dõi drift và quy trình reconcile.

Một cache “giúp API nhanh hơn 2 ms” nhưng làm số liệu sai một lần mỗi tuần có thể là đánh đổi tệ, nhất là khi view dùng cho thanh toán, inventory hay quyền truy cập.

## 12. Cập nhật theo lô và all-or-nothing

Một batch chứa:

```text
Upsert(Order 90 -> PAID)
Delete(Order 30)
Upsert(Order 50 -> OPEN)
```

Trong cùng business transaction giả định, hệ thống không được công bố:

- Order 90 đã PAID.
- Order 30 vẫn nằm trong canonical state.
- Order 50 chưa xuất hiện.
- Tổng tiền tính theo batch đã hoàn thành.

**Khi hợp đồng yêu cầu atomic batch**, reader chỉ được thấy `State_before` hoặc `State_after`, không có nửa kết quả.

### 12.1. Hai pha compute–commit

```mermaid
flowchart TD
    A["Current immutable State(v)"] --> B["Copy/stage canonical state"]
    B --> C["Apply commands in order"]
    C --> D["Build all derived views"]
    D --> E{"Validation/overflow OK?"}
    E -->|Không| F["Reject; current state unchanged"]
    E -->|Có| G{"Expected revision & CAS OK?"}
    G -->|Không| H["Conflict; retry/reload per policy"]
    G -->|Có| I["Publish one State(v+1) reference"]
    I --> J["Readers see consistent State"]
```

### 12.2. Batch order là một phần hợp đồng

Ví dụ:

```text
Delete(90), Upsert(90, newOrder)
```

khác:

```text
Upsert(90, newOrder), Delete(90)
```

nếu commands được áp **theo thứ tự**. Nếu muốn normalize batch thành set, phải định nghĩa xử lý duplicate commands/last-write-wins/conflicts trước, không bỏ order một cách tự động.

### 12.3. No-op batch và version

Phải xác định rõ:

- Empty batch có tăng version không?
- Upsert giá trị y hệt có tăng version không?
- Delete ID không có là no-op hay lỗi?
- Một batch bị reject có tăng version không?

Ví dụ Java của bài chọn:

- Empty batch: không đổi state/version.
- Nonempty batch thành công: tăng version **một lần**, kể cả upsert trùng giá trị.
- Delete ID không tồn tại: lỗi và **không commit** phần còn lại.
- Overflow: lỗi và **không commit**.
- Expected version mismatch: conflict và **không commit**.

Đây là đặc tả để test, không phải tiêu chuẩn bắt buộc mọi hệ thống.

## 13. Concurrency: CAS, snapshot, conflicts và ABA

### 13.1. Hai writer cùng đọc revision 7

```text
Writer A: read State(v7) → build candidate A
Writer B: read State(v7) → build candidate B
Writer A: compareAndSet(v7, A_v8) → SUCCESS
Writer B: compareAndSet(v7, B_v8) → FAIL
```

Nếu B không kiểm tra CAS mà gán thẳng current=B, update A có thể bị mất (*lost update*). CAS giúp từ chối một thay đổi dựa trên snapshot cũ. Sau thất bại, B có thể retry với snapshot mới **nếu contract cho phép**, hoặc trả conflict cho caller.

### 13.2. Có cần retry tự động?

Không phải mọi command được phép tự động chạy lại:

- Một phép tăng số lượng có thể commutative trong một số miền.
- Một lệnh “đặt tổng tiền bằng X” có thể ghi đè decision mới.
- Một external payment có side effect không thể replay tùy ý.
- Một lệnh có precondition version phải bị từ chối khi version đổi.

Ở ví dụ, `applyBatch(expectedVersion, commands)` có **expectedVersion tường minh**, nên writer khác đã commit sẽ làm lệnh bị báo conflict. Không tự âm thầm áp lại lên state mới nếu caller chưa cho phép.

### 13.3. ABA và identity reference

CAS trên một reference có thể gặp vấn đề ABA nếu giá trị quay từ A→B→A và equality theo identity không nhận ra thay đổi. Trong mô hình ví dụ, mỗi commit tạo **một State object mới** và version tăng đơn điệu, không tái sử dụng State cũ làm current, nên nguy cơ ấy được giảm trong phạm vi protocol đã định.

Đối với một cache/lock-free data structure có reference bị tái sử dụng, cần xem stamped references, generation counters hoặc reclamation policy.

### 13.4. Readers cần safe publication

Trong Java, `AtomicReference.set/compareAndSet` tạo những bảo đảm memory visibility cần thiết cho reference và dữ liệu đã dựng trước khi publish, **với điều kiện state không tiếp tục bị sửa trái phép sau publish**.

Đừng cho `byte[]`/`long[]` internal thoát ra và bị writer tái sử dụng, rồi giả định CAS tự khiến mọi truy cập đọc an toàn.

### 13.5. Độ nhất quán qua nhiều lần đọc

Một `view()` trả một snapshot nhất quán. Nhưng:

```java
long before = store.view().totalPaidCents();
doOtherWork();
long after = store.view().totalPaidCents();
```

có thể đọc hai phiên bản khác nhau — hoàn toàn bình thường. Nếu caller cần một phép xử lý dài dùng cùng snapshot, phải **giữ biến `snapshot`**, không gọi lấy lại mỗi lần.

## 14. Ví dụ miền và dữ liệu chuẩn cho phần Java

Để triển khai rõ ràng, bài sử dụng Java 17:

- `OrderId` và `CustomerId` được minh họa bằng `int` dương; production có thể dùng value objects để tránh nhầm kiểu.
- `amountCents` là `long` không âm, cùng đơn vị/currency demo.
- `OPEN`: xuất hiện trong `openOrderIds`.
- `PAID`: xuất hiện trong `paidByCustomer` và đóng góp vào `totalPaidCents`.
- `CANCELLED`: không nằm trong hai views.
- `Order` immutable; các views chứa collection bất biến.
- Mỗi batch áp command theo thứ tự, commit nguyên snapshot bằng CAS.

### 14.1. Golden fixture ở revision 0

| ID | Customer | Amount (cent) | Status |
|---:|---:|---:|---|
| 90 | 7 | 1.200 | OPEN |
| 10 | 7 | 2.500 | PAID |
| 30 | 8 | 600 | PAID |
| 40 | 7 | 300 | CANCELLED |

Kết quả tính **độc lập bằng tay**:

```text
version = 0
openOrderIds = {90}
paidByCustomer:
  7 -> (count=1, sumCents=2500)
  8 -> (count=1, sumCents=600)
totalPaidCents = 3100
```

### 14.2. Batch cập nhật revision 0 → revision 1

```text
Upsert(90, customer=7, amount=1200, PAID)
Delete(30)
Upsert(50, customer=8, amount=700, OPEN)
```

Sau commit:

| ID | Customer | Amount (cent) | Status |
|---:|---:|---:|---|
| 90 | 7 | 1.200 | PAID |
| 10 | 7 | 2.500 | PAID |
| 40 | 7 | 300 | CANCELLED |
| 50 | 8 | 700 | OPEN |

Kết quả chuẩn:

```text
version = 1
openOrderIds = {50}
paidByCustomer:
  7 -> (count=2, sumCents=3700)
  8 -> không có entry, vì không còn order PAID
totalPaidCents = 3700
```

Lưu ý **nội dung collection và identity**: khách 8 vẫn có đơn `OPEN` nhưng không có entry trong `paidByCustomer`. Đây là khác biệt hợp lệ giữa “khách có đơn hàng” và “khách có đơn đã thanh toán”.

### 14.3. Vì sao golden này hữu ích?

Nó chứa:

- Một transition `OPEN → PAID`.
- Xóa một `PAID`.
- Tạo một `OPEN`.
- Một `CANCELLED` không bị ảnh hưởng.
- Một customer biến mất khỏi paid summary.
- Một customer có hai đơn paid.
- ID không theo thứ tự tăng.
- Một version cũ cần giữ nguyên khi writer công bố version mới.

Nếu code chỉ test tổng tiền mà quên `openIds` hoặc paid summary theo customer, nhiều lỗi sẽ lọt qua.

## 15. Java 17: thiết kế một snapshot bất biến chứa tất cả các góc nhìn

Ví dụ **`ConsistentViewsDemo.java`** dùng một canonical map, ba góc nhìn dẫn xuất và `AtomicReference<View>` để công bố một bản nhất quán.

Đây là **in-memory demonstration**. Nó không thay DB transaction, ghi log bền vững hay distributed consistency. Mục tiêu là thấy rõ **hợp đồng và thứ tự compute–publish**.

Các đoạn `java` từ mục 15–18 được ghép theo thứ tự vào **một file duy nhất**, chỉ mở lớp công khai một lần và chỉ đóng lớp ở đoạn `main`.

### 15.1. Domain records và dữ liệu immutable

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class ConsistentViewsDemo {
    private ConsistentViewsDemo() {}

    public enum Status {
        OPEN, PAID, CANCELLED
    }

    public record Order(
        int id,
        int customerId,
        long amountCents,
        Status status
    ) {
        public Order {
            if (id <= 0 || customerId <= 0) {
                throw new IllegalArgumentException(
                    "IDs phải dương"
                );
            }
            if (amountCents < 0) {
                throw new IllegalArgumentException(
                    "Amount không được âm"
                );
            }
            Objects.requireNonNull(status, "status");
        }
    }

    public record CustomerPaid(
        long count,
        long amountCents
    ) {
        public CustomerPaid {
            if (count <= 0 || amountCents < 0) {
                throw new IllegalArgumentException(
                    "Summary không hợp lệ"
                );
            }
        }
    }
```

**Đặc điểm:**

- `Order`/`CustomerPaid` chỉ chứa primitive và enum, không có tham chiếu tới mutable collection.
- `Order` có giá trị theo record, không phải ORM entity có lazy-loading.
- Hợp đồng đơn vị `amountCents` và status đã được xác định trước.
- Không có “đơn đang mở” được lưu thành boolean thứ hai bên trong Order: một field status là canonical về trạng thái.

### 15.2. View là một giá trị được dựng một lần

```java
    public static final class View {
        private final long version;
        private final Map<Integer, Order> ordersById;
        private final Set<Integer> openOrderIds;
        private final Map<Integer, CustomerPaid> paidByCustomer;
        private final long totalPaidCents;

        private View(
            long version,
            Map<Integer, Order> canonical,
            Set<Integer> openIds,
            Map<Integer, CustomerPaid> customerTotals,
            long totalPaidCents
        ) {
            if (version < 0 || totalPaidCents < 0) {
                throw new IllegalArgumentException(
                    "Version hoặc total không hợp lệ"
                );
            }

            this.version = version;
            this.ordersById = Map.copyOf(canonical);
            this.openOrderIds = Set.copyOf(openIds);
            this.paidByCustomer = Map.copyOf(
                customerTotals
            );
            this.totalPaidCents = totalPaidCents;
        }

        public long version() {
            return version;
        }

        public Map<Integer, Order> ordersById() {
            return ordersById;
        }

        public Set<Integer> openOrderIds() {
            return openOrderIds;
        }

        public Map<Integer, CustomerPaid> paidByCustomer() {
            return paidByCustomer;
        }

        public long totalPaidCents() {
            return totalPaidCents;
        }
    }
```

**Quan trọng:** constructor `View` là private; `Store` bên dưới chỉ tạo View qua `rebuild`. `Map.copyOf`/`Set.copyOf` tạo collections không sửa qua public API, còn giá trị `Order`/`CustomerPaid` là immutable. Không có đường truy cập mảng private hay map mutable gốc qua View.

Một view immutable **chưa tự chứng minh** nội dung ba derived collections đúng; điều đó cần bảo đảm ở hàm `rebuild` và kiểm thử invariant/golden.

### 15.3. Command typed: upsert và delete

```java
    public sealed interface Change
        permits Upsert, Delete {}

    public record Upsert(Order order)
        implements Change {

        public Upsert {
            Objects.requireNonNull(order, "order");
        }
    }

    public record Delete(int id)
        implements Change {

        public Delete {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "ID xóa phải dương"
                );
            }
        }
    }
```

Bằng cách dùng `Upsert` và `Delete` làm **dữ liệu mô tả thay đổi**, ta có thể:

- Validate cả batch trước khi publish.
- Kiểm thử cùng chuỗi command trên reference model.
- Truyền expected version tường minh.
- Tách thao tác quyết định dữ liệu khỏi thao tác công bố trạng thái.

Command **chưa phải một external effect**; chúng chỉ mô tả ý định thay đổi một store RAM trong demo.

## 16. Rebuild tất cả views từ canonical state rồi mới publish

### 16.1. Hàm dựng View xác định

```java
    private static View rebuild(
        long version,
        Map<Integer, Order> canonical
    ) {
        Set<Integer> openIds = new HashSet<>();
        Map<Integer, CustomerPaid> byCustomer =
            new HashMap<>();
        long total = 0L;

        for (Order order : canonical.values()) {
            if (order.status() == Status.OPEN) {
                openIds.add(order.id());
                continue;
            }

            if (order.status() == Status.PAID) {
                CustomerPaid old =
                    byCustomer.get(order.customerId());

                long oldCount =
                    old == null ? 0L : old.count();
                long oldAmount =
                    old == null ? 0L : old.amountCents();

                long nextCount = Math.addExact(
                    oldCount, 1L
                );
                long nextAmount = Math.addExact(
                    oldAmount, order.amountCents()
                );
                total = Math.addExact(
                    total, order.amountCents()
                );

                byCustomer.put(
                    order.customerId(),
                    new CustomerPaid(
                        nextCount, nextAmount
                    )
                );
            }

            // CANCELLED: không đóng góp vào view trên.
        }

        return new View(
            version,
            canonical,
            openIds,
            byCustomer,
            total
        );
    }
```

Hàm `rebuild` nhận canonical state và version, tạo derived views **mới** mà không sửa Map đầu vào. Nếu bất kỳ phép cộng nào overflow, `ArithmeticException` xảy ra **trước lúc có reference được publish**.

**Độ phức tạp khái quát:** `O(N)` thời gian để scan canonical records và thêm entry vào hash collections theo giả định chi phí hash trung bình; `O(N)` bộ nhớ phụ trong trường hợp nhiều customers/open orders. Với hash collisions hoặc GC, chi phí thực tế có thể khác; hãy đo trên workload.

### 16.2. Store chỉ giữ **một** atomic reference

```java
    public static final class Store {
        private final AtomicReference<View> current;

        public Store(Collection<Order> initial) {
            Objects.requireNonNull(initial, "initial");
            Map<Integer, Order> canonical =
                new HashMap<>();

            for (Order order : initial) {
                Objects.requireNonNull(order, "order");

                if (canonical.putIfAbsent(
                    order.id(), order
                ) != null) {
                    throw new IllegalArgumentException(
                        "ID trùng: " + order.id()
                    );
                }
            }

            current = new AtomicReference<>(
                rebuild(0L, canonical)
            );
        }

        public View view() {
            return current.get();
        }

        public View applyBatch(
            long expectedVersion,
            List<Change> changes
        ) {
            if (expectedVersion < 0) {
                throw new IllegalArgumentException(
                    "Expected version không được âm"
                );
            }

            // Copy defensive để caller không sửa danh sách
            // commands trong lúc transaction đang xử lý.
            List<Change> commands = List.copyOf(
                Objects.requireNonNull(changes, "changes")
            );

            for (;;) {
                View before = current.get();

                if (before.version() != expectedVersion) {
                    throw new ConcurrentModificationException(
                        "Expected revision "
                        + expectedVersion
                        + ", actual " + before.version()
                    );
                }

                if (commands.isEmpty()) {
                    return before;
                }

                if (before.version() == Long.MAX_VALUE) {
                    throw new ArithmeticException(
                        "Version overflow"
                    );
                }

                Map<Integer, Order> candidate =
                    new HashMap<>(before.ordersById());

                for (Change command : commands) {
                    if (command instanceof Upsert upsert) {
                        Order order = upsert.order();
                        candidate.put(order.id(), order);
                    } else if (command instanceof Delete delete) {
                        if (candidate.remove(delete.id())
                                == null) {
                            throw new IllegalArgumentException(
                                "Không tồn tại ID: "
                                + delete.id()
                            );
                        }
                    } else {
                        throw new IllegalArgumentException(
                            "Command không hỗ trợ"
                        );
                    }
                }

                View after = rebuild(
                    before.version() + 1L,
                    candidate
                );

                // Chỉ có MỘT điểm commit/công bố.
                if (current.compareAndSet(before, after)) {
                    return after;
                }

                // Writer khác đã publish; vòng sau sẽ
                // kiểm tra expectedVersion và trả conflict.
            }
        }
    }
```

### 16.3. Tại sao không có partial commit?

Các thay đổi xảy ra ở `candidate`, là Map riêng:

- Nếu một `Delete` không tìm thấy ID, exception xảy ra và `current` không đổi.
- Nếu rebuild bị overflow, exception xảy ra và `current` không đổi.
- Nếu writer khác thắng CAS, `after` không được publish; vòng sau kiểm tra revision và trả conflict.
- Chỉ khi **toàn bộ** command và rebuild thành công, CAS mới đặt `current` sang một `View` hoàn chỉnh.

### 16.4. Không nên gọi đây là database ACID

Ví dụ bảo đảm tính nhất quán nội bộ của **một Store instance trong RAM** với một reference và các object immutable. Nó không:

- Ghi bền vững sau crash.
- Ghi transaction ra nhiều bảng/database.
- Trả lời network timeout hay external side effects.
- Tự đồng bộ giữa hai JVM/process.
- Bảo vệ những hệ thống ngoài Store không theo cùng commit protocol.

Trong production, có thể xây một adapter transaction với cùng ý tưởng **validate/compute before commit**, nhưng transaction/isolation semantics là trách nhiệm của engine thật.

### 16.5. Đánh đổi của full rebuild và copy

Mỗi nonempty batch:

1. Copy canonical map.
2. Áp các commands.
3. Quét lại tất cả orders.
4. Tạo set/map tổng hợp.
5. Copy collections vào View.
6. Publish.

Thiết kế này đơn giản để chứng minh tính đúng, nhưng chưa phải lựa chọn cuối cho một workload cập nhật hàng nghìn lần/s với hàng triệu record.

Một bước tối ưu hợp lý sau khi contract tests PASS là chuyển sang **persistent data structures**, **copy-on-write theo chunk**, **incremental delta maintenance dưới ownership** hoặc **DB materialized views**. Tuy nhiên phải giữ snapshot/atomicity semantics và đo cả build cost, GC, peak memory.

## 17. Đọc đồng nhất và chống rò rỉ representation

### 17.1. Đọc một snapshot và giữ nó

```java
Store store = ...; // Giả sử đã tạo.
View snapshot = store.view();

Order order = snapshot.ordersById().get(90);
boolean isOpen =
    snapshot.openOrderIds().contains(90);
CustomerPaid totals =
    snapshot.paidByCustomer().get(7);
long paidAcrossAllCustomers =
    snapshot.totalPaidCents();
```

**Các phép đọc cùng `snapshot.version()`**, kể cả nếu writer commit sau khi `store.view()` trả về.

Không áp đặt thứ tự duyệt `HashMap/Map.copyOf`: nếu API hứa output order, phải sort/projection theo key hoặc lưu order có contract riêng.

### 17.2. Đừng lộ một Map có thể thay đổi

Phản ví dụ:

```java
class BadView {
    Map<Integer, Order> orders;

    Map<Integer, Order> ordersById() {
        return orders; // Live mutable Map.
    }
}
```

Caller có thể `put` một Order mới mà không cập nhật `openIds` hoặc `paidTotals`. Ngay cả trong single-thread, invariant bị phá.

Nếu API cần copy nhỏ:

```java
return Map.copyOf(internalMap);
```

Nhưng phải bảo đảm **values** cũng immutable hoặc được clone theo ownership. `Map.copyOf` không deep-freeze object values.

### 17.3. Một snapshot lâu sống tốn bộ nhớ

Một reader giữ `View_v` trong nhiều phút làm canonical Map và derived collections của version cũ tiếp tục được giữ sống; Java GC không thể thu hồi chúng ngay.

Điều này hữu ích cho **snapshot consistency**, nhưng dễ tăng peak heap trong workload có nhiều commits và long-lived readers. Cần:

- Giới hạn lifetime/retention của snapshot.
- Không cache toàn bộ history vô hạn.
- Đo retained heap và allocation.
- Dùng chunk/structural sharing khi cần.
- Không để API response giữ reference tới toàn bộ dataset chỉ vì cần một phần nhỏ.

**Bất biến và hiệu năng phải cùng được đo; không suy rằng “immutable luôn rẻ”.**

## 18. Golden tests cho nhiều view trong một transaction

Bộ kiểm thử sau cũng đặt trong `ConsistentViewsDemo.java`, dưới `Store` ở mục 16. Nó dùng expected values **đã tính tay ở mục 14**, không tạo expected bằng chính `rebuild`.

### 18.1. Helpers assert và golden states

```java
    private static void equal(
        Object expected,
        Object actual,
        String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                label
                + "\nExpected: " + expected
                + "\nActual: " + actual
            );
        }
    }

    private static void expectThrows(
        Class<? extends RuntimeException> type,
        Runnable action
    ) {
        try {
            action.run();
        } catch (RuntimeException thrown) {
            if (type.isInstance(thrown)) {
                return;
            }
            throw new AssertionError(
                "Sai exception: " + thrown,
                thrown
            );
        }
        throw new AssertionError(
            "Thiếu exception: " + type.getSimpleName()
        );
    }

    private static List<Order> initialOrders() {
        return List.of(
            new Order(90, 7, 1_200, Status.OPEN),
            new Order(10, 7, 2_500, Status.PAID),
            new Order(30, 8, 600, Status.PAID),
            new Order(40, 7, 300, Status.CANCELLED)
        );
    }

    private static void checkInitial(View view) {
        equal(0L, view.version(), "initial version");
        equal(Set.of(90), view.openOrderIds(),
            "initial open IDs");
        equal(
            Map.of(
                7, new CustomerPaid(1, 2_500),
                8, new CustomerPaid(1, 600)
            ),
            view.paidByCustomer(),
            "initial paid customers"
        );
        equal(3_100L, view.totalPaidCents(),
            "initial total paid");
        equal(4, view.ordersById().size(),
            "initial order count");
        equal(
            new Order(40, 7, 300, Status.CANCELLED),
            view.ordersById().get(40),
            "initial cancelled untouched"
        );
    }

    private static void checkAfter(View view) {
        equal(1L, view.version(), "version after batch");
        equal(Set.of(50), view.openOrderIds(),
            "open IDs after batch");
        equal(
            Map.of(7, new CustomerPaid(2, 3_700)),
            view.paidByCustomer(),
            "paid customer after batch"
        );
        equal(3_700L, view.totalPaidCents(),
            "total paid after batch");
        equal(4, view.ordersById().size(),
            "number of orders after batch");
        equal(null, view.ordersById().get(30),
            "deleted order should be absent");
        equal(
            new Order(90, 7, 1_200, Status.PAID),
            view.ordersById().get(90),
            "order 90 must be PAID"
        );
        equal(
            new Order(50, 8, 700, Status.OPEN),
            view.ordersById().get(50),
            "new open order"
        );
    }
```

### 18.2. Vì sao `checkInitial` và `checkAfter` không phải chỉ so aggregate?

Chúng đồng thời kiểm tra:

- Version.
- Tập `OPEN` chính xác.
- Từng customer paid summary.
- Tổng tiền toàn bộ.
- Số canonical orders.
- Các ID đã xóa/thêm/chuyển status.
- `CANCELLED` không bị ảnh hưởng.

Nếu một implementation cộng tiền đúng nhưng quên xóa ID khỏi `openIds`, golden test vẫn **FAIL**.

### 18.3. Batch success, immutable old snapshot và lỗi giữa chừng

```java
    private static void runContractTests() {
        Store store = new Store(initialOrders());
        View original = store.view();

        checkInitial(original);

        View updated = store.applyBatch(0L, List.of(
            new Upsert(
                new Order(90, 7, 1_200, Status.PAID)
            ),
            new Delete(30),
            new Upsert(
                new Order(50, 8, 700, Status.OPEN)
            )
        ));

        checkAfter(updated);
        checkAfter(store.view());

        // Snapshot cũ phải nguyên vẹn qua commit.
        checkInitial(original);

        // Các collections chỉ đọc, không sửa qua API.
        expectThrows(
            UnsupportedOperationException.class,
            () -> original.openOrderIds().clear()
        );
        expectThrows(
            UnsupportedOperationException.class,
            () -> updated.ordersById().clear()
        );

        // Batch không có command là no-op theo contract.
        View afterEmpty = store.applyBatch(
            1L, List.of()
        );
        equal(1L, afterEmpty.version(),
            "Empty batch tăng version");
        checkAfter(store.view());

        // Một command hợp lệ đi trước một Delete lỗi.
        // Không được giữ lại mutation đầu tiên.
        expectThrows(
            IllegalArgumentException.class,
            () -> store.applyBatch(1L, List.of(
                new Upsert(new Order(
                    10, 7, 9_999, Status.PAID
                )),
                new Delete(999)
            ))
        );
        checkAfter(store.view());

        // Rebuild bị overflow sau khi staging.
        expectThrows(
            ArithmeticException.class,
            () -> store.applyBatch(1L, List.of(
                new Upsert(new Order(
                    60, 7, Long.MAX_VALUE,
                    Status.PAID
                ))
            ))
        );
        checkAfter(store.view());

        // Expected revision cũ => conflict.
        expectThrows(
            ConcurrentModificationException.class,
            () -> store.applyBatch(0L, List.of(
                new Delete(10)
            ))
        );
        checkAfter(store.view());

        // Trùng ID ngay lúc tạo source phải bị từ chối.
        expectThrows(
            IllegalArgumentException.class,
            () -> new Store(List.of(
                new Order(1, 1, 100, Status.OPEN),
                new Order(1, 2, 200, Status.PAID)
            ))
        );

        Store empty = new Store(List.of());
        equal(0L, empty.view().version(),
            "Empty initial version");
        equal(Set.of(), empty.view().openOrderIds(),
            "Empty open set");
        equal(Map.of(), empty.view().paidByCustomer(),
            "Empty paid summary");
        equal(0L, empty.view().totalPaidCents(),
            "Empty total");

        // Không làm mất case empty-but-nonempty-command.
        View one = empty.applyBatch(0L, List.of(
            new Upsert(new Order(
                1, 4, 500, Status.PAID
            ))
        ));
        equal(500L, one.totalPaidCents(),
            "Empty -> paid");
        equal(1L, one.version(),
            "One committed batch should increment once");
    }
```

Các tests quan trọng:

- **Commit đúng:** ba commands, cùng một new version.
- **Snapshot lifetime:** reader giữ `original` vẫn thấy dữ liệu version 0.
- **Không lộ mutation:** các public collections từ `View` không cho chỉnh sửa.
- **Failure atomicity:** lỗi ở command thứ hai hoặc khi tổng overflow không để lại thay đổi của command trước.
- **Optimistic conflict:** command nhắm version cũ bị từ chối.
- **Empty state:** một store rỗng được biểu diễn thống nhất, không cần special-case rắc rối trong query.
- **Duplicate identity:** `Map.put` không được âm thầm overwrite input trùng ID.

### 18.4. Thử cập nhật một PAID order sang khách khác

Nếu chỉ test chuyển `OPEN → PAID`, implementation incremental có thể vẫn sai khi một PAID order đổi amount hoặc customer. Thêm một test:

```java
    private static void checkReassignment() {
        Store store = new Store(initialOrders());

        store.applyBatch(0L, List.of(
            new Upsert(new Order(
                90, 7, 1_200, Status.PAID
            )),
            new Delete(30),
            new Upsert(new Order(
                50, 8, 700, Status.OPEN
            ))
        ));

        // Order PAID #10 chuyển từ customer 7 sang 8,
        // đồng thời amount 2500 -> 900.
        View revised = store.applyBatch(1L, List.of(
            new Upsert(new Order(
                10, 8, 900, Status.PAID
            ))
        ));

        equal(2L, revised.version(),
            "Reassignment version");
        equal(Set.of(50), revised.openOrderIds(),
            "Open set không được thay");
        equal(
            Map.of(
                7, new CustomerPaid(1, 1_200),
                8, new CustomerPaid(1, 900)
            ),
            revised.paidByCustomer(),
            "Reassignment phải chuyển count/sum"
        );
        equal(2_100L, revised.totalPaidCents(),
            "Paid total sau reassignment");

        // Không được trả customer 7 count=2 nữa.
        equal(new CustomerPaid(1, 1_200),
            revised.paidByCustomer().get(7),
            "Old customer retained wrong summary");

        // Chuyển OPEN #50 thành CANCELLED.
        View cancelled = store.applyBatch(2L, List.of(
            new Upsert(new Order(
                50, 8, 700, Status.CANCELLED
            ))
        ));
        equal(Set.of(), cancelled.openOrderIds(),
            "Cancelled order vẫn OPEN");
        equal(2_100L, cancelled.totalPaidCents(),
            "Cancelled OPEN order không đổi paid");
        equal(3L, cancelled.version(),
            "Cancel version");
    }

    public static void main(String[] args) {
        runContractTests();
        checkReassignment();
        System.out.println(
            "Consistent derived views: PASS"
        );
    }
}
```

Lưu ý: `checkReassignment()` không có nghĩa production được tự ý sửa số tiền giao dịch đã thanh toán. Đây là một **transition tổng quát để kiểm tra thuật toán index**, không phải quy tắc kế toán. Trong sản phẩm thực, có thể cần adjustment/refund events bất biến thay cho sửa Order đã PAID.

### 18.5. Ghép và chạy file Java

Đặt **chỉ những khối code triển khai** sau theo đúng thứ tự vào `ConsistentViewsDemo.java`:

1. `15.1`: import, mở class, `Order` và `CustomerPaid`.
2. `15.2`: `View`.
3. `15.3`: `Change`/`Upsert`/`Delete`.
4. `16.1`: `rebuild`.
5. `16.2`: `Store`.
6. `18.1`: assert, fixture và golden checks.
7. `18.3`: test success/fail/no-op.
8. `18.4`: test reassignment và `main` đóng class.

**Không** ghép các khối phản ví dụ rời ở mục 10, 11, 17 — chúng chỉ giải thích anti-pattern và không phải một phần chương trình runnable.

Lệnh chạy nếu có JDK 17+:

```bash
javac --release 17 ConsistentViewsDemo.java
java ConsistentViewsDemo
```

Kết quả **mong đợi** khi mọi test qua:

```text
Consistent derived views: PASS
```

Đây là **kết quả dự kiến**, không phải log đã biên dịch hoặc thực thi trong quá trình soạn bài. Cần chạy thực tế và kiểm tra trên JDK/môi trường mục tiêu trước khi dùng trong hệ thống.

### 18.6. Các giới hạn cố ý của ví dụ

- Mỗi update rebuild toàn bộ view; chưa tối ưu cho data lớn.
- Không có DB, WAL, replication, crash recovery hoặc filesystem.
- Không cấp transaction nhiều Store/process.
- Không có business authorizations, tenant scoping hoặc payment integration.
- Không hỗ trợ nhiều currencies và quy tắc kế toán thực.
- `applyBatch` chấp nhận upsert/delete tuần tự, không có idempotency event ID.
- `AtomicReference` chỉ giúp publication nhất quán trong **một JVM instance**.
- Test không thay toàn bộ concurrency stress/property-based suite.
- Việc hai getter thuộc **hai lần `view()` khác nhau** không hứa một snapshot chung.

Mục tiêu quan trọng là minh họa **một điểm commit của tất cả những góc nhìn đã dẫn xuất**, thay vì mỗi cấu trúc tự cập nhật rồi hy vọng không bị lệch.

## 19. Thiết kế test bất biến để bắt lỗi bị che bởi tổng hợp

### 19.1. Kiểm tra từng view bằng reference model độc lập

Một test chuyên sâu nên có một reference function đơn giản:

```text
referenceFromCanonical(orders):
  openIds = {id | status OPEN}
  paidRows = all orders with status PAID
  paidByCustomer = group paidRows by customer
  totalPaid = exact sum paidRows
```

Sau mỗi batch, so:

```text
actual.openOrderIds == reference.openIds
actual.paidByCustomer == reference.paidByCustomer
actual.totalPaidCents == reference.totalPaid
actual.ordersById == expectedCanonical
```

**Đừng gọi chính hàm `Store.rebuild` làm oracle** nếu muốn differential test mạnh. Nó có thể chứa cùng bug. Golden fixture ở `14` và reference implementation độc lập giúp giảm rủi ro *common-mode failure*.

### 19.2. Các case biên quan trọng

| Input/thay đổi | Rủi ro cần bắt |
|---|---|
| Store rỗng | Null, missing summary, version |
| Một order OPEN | Open index có đúng ID? |
| Một order PAID amount 0 | Count tăng nhưng sum không tăng |
| Nhiều PAID cùng customer | Count và sum chính xác |
| PAID từ customer A sang B | Gỡ contribution cũ |
| PAID amount giảm hoặc tăng | Điều chỉnh total đúng |
| OPEN → CANCELLED | Xóa khỏi open set |
| CANCELLED → PAID | Thêm paid summary |
| Delete PAID | Trừ contribution/tombstone |
| Delete ID không tồn tại | Lỗi/no-op theo contract |
| Upsert cùng ID hai lần trong batch | Thứ tự command/last operation |
| Delete rồi Upsert cùng ID | Recreate theo policy |
| Amount gần `Long.MAX_VALUE` | Arithmetic overflow, rollback |
| Invalid status/null/IDs | Validation |
| Snapshot giữ qua nhiều commits | Không đổi nội dung |
| Hai writer cùng revision | Không lost update |
| Bản sao từ hai version | Reader không được ghép |
| Đảo thứ tự input | ID mapping và aggregate không sai |
| Retry cùng eventId | Không cộng gấp đôi nếu contract idempotent |
| N quanh chunk/SIMD width | Không mất tail |

### 19.3. Thử cố ý gây lỗi

Mutation testing có thể thay:

- Bỏ `openIds.remove` khi trạng thái chuyển sang PAID.
- Quên trừ contribution cũ trước khi cộng mới.
- Đưa sai `customerId` vào Map.
- Bỏ một row khi rebuild.
- Chỉ update `totalPaid` nhưng không `paidByCustomer`.
- Bỏ `Math.addExact` để overflow wrap.
- Publish `ordersById` trước khi derived map build xong.
- Dùng `Map.put` cho input có duplicate IDs và không báo lỗi.

Nếu không có test nào phát hiện những thay đổi sai này, bộ test chưa đủ mạnh cho việc thay layout.

## 20. Concurrency testing: đọc một snapshot hay nhiều mảnh?

Một reader muốn hiển thị:

```text
Order #90: PAID
Open order count: 1
Total paid: 3700
```

Ba trường có thể hợp lệ ở ba thời điểm riêng, nhưng **không tạo cùng một ảnh chụp** nếu thực chất một trường ở version 0 và hai trường ở version 1.

### 20.1. Stress test nên kiểm tra điều gì?

- Nhiều readers giữ mỗi người một `View` qua nhiều lượt writer.
- Từng `View` phải tự nhất quán theo `ordersById`.
- Version của view không thay sau publish.
- Không có mutable collection bị sửa sau khi view được trả.
- Hai writers cùng `expectedVersion`: nhiều nhất một commit thành công nếu có changes nonempty.
- Mọi reader chỉ thấy **complete before/after snapshots**, không intermediate.
- Không có race khi nhiều writer build candidate song song; CAS thất bại không để lại state.

### 20.2. Test theo lịch xen kẽ thay vì chỉ “chạy nhiều thread”

Nếu chỉ chạy test stress vài giây, race hiếm có thể không xảy ra. Khi có thể:

1. Dùng barrier để hai writers cùng đọc revision 0.
2. Cho cả hai build candidates.
3. Cho CAS tranh nhau.
4. Kiểm tra đúng một winner, loser conflict.
5. Kiểm tra final snapshot theo winner và invariants.
6. Lặp với các command types/delete/overflow khác.

Có thể dùng test hooks/barriers riêng cho test hoặc model checker có kiểm soát. **Không đưa `Thread.sleep` như một cơ chế bảo đảm ordering**; delay không tạo happens-before.

### 20.3. Read isolation không bằng no-stale toàn hệ thống

Một reader giữ `View_v` qua 5 giây có thể tiếp tục thấy dữ liệu cũ dù writer đã commit `View_{v+1}`; đó là **hợp đồng snapshot**, không phải tearing. Nếu ứng dụng yêu cầu luôn đọc bản mới tại thời điểm gọi, phải định nghĩa lại cách lấy snapshot và version, không sửa nội dung cũ dưới chân reader.

### 20.4. Version visibility qua network

Trong hệ nhiều process, một local `AtomicReference` không bảo vệ client đọc từ pod A ở revision 100 rồi từ pod B ở revision 98. Muốn read-your-writes/monotonic reads, cần session/version routing hoặc storage/replication policy phù hợp.

## 21. Đối chiếu và tự sửa khi view đã lệch

Một hệ thống production có thể đã lưu nhiều projections trong thời gian dài. Khi phát hiện sai, không đủ nói “từ hôm nay code cập nhật đúng”: **dữ liệu cũ vẫn sai**.

### 21.1. Reconciliation job

Một job đối soát có thể:

1. Chọn canonical snapshot và checkpoint/version.
2. Tính lại các derived views độc lập.
3. So counts, sums và từng ID/partition.
4. Báo mismatch có giới hạn, tránh lộ dữ liệu.
5. Đánh dấu các partition/view cần rebuild.
6. Rebuild trong vùng staging.
7. Chỉ swap/activate view mới sau khi kiểm tra version/offset.
8. Theo dõi chênh lệch sau khi đồng bộ tiếp các changes mới.

### 21.2. Vì sao một global checksum chưa đủ?

Hai lỗi có thể triệt tiêu tổng; hash có xác suất collision; việc canonicalizing sai có thể giấu duplicate. Nên:

- So counts per status/customer/partition.
- So cả identity mappings, không chỉ tổng.
- Dùng checksums/hash per chunk **như bộ lọc**, có đường drill-down tới row/field khi khác.
- Ghi source revision, projection revision và schema/policy version.
- Chú ý kiểu số/currency/timezone/collation khi đối soát.

### 21.3. Rebuild trong lúc dữ liệu nguồn đang thay đổi

Nếu snapshot bắt đầu ở log offset 1000 và cập nhật mới 1001..1500 vẫn đến, phải thiết kế:

```text
source snapshot @ offset 1000
            |
            v
build projection baseline
            |
            v
replay events 1001..current
            |
            v
verify watermark / atomic cutover
```

Cần tránh gap giữa lúc snapshot được đọc và lúc CDC bắt đầu; cũng cần chống duplicate replay ở ranh giới. Một “rebuild xong rồi đặt view mới” mà không xử lý updates phát sinh trong lúc rebuild có thể **đưa hệ thống quay về trạng thái cũ**.

### 21.4. Phân loại mismatch theo mức rủi ro

- **Sai payment/revenue/authorization:** cần xử lý ưu tiên, có thể khóa nghiệp vụ/rollback tùy quy trình.
- **Search index chậm vài giây trong giới hạn cho phép:** có thể theo dõi lag và queue.
- **Dashboard summary thiếu partition:** rebuild hoặc backfill có checkpoint.
- **Cache hiển thị thiếu mới:** invalidate/TTL và kiểm tra nguồn gốc.

Không tự sửa canonical source để “khớp” derived cache khi nguồn sự thật chưa bị chứng minh sai. Thường projection mới là thứ phải rebuild, nhưng quyết định tùy authority contract.

## 22. Giao dịch trong database: nhiều bảng được cập nhật theo nghĩa nào?

Trong hệ thống thực, canonical và derived views có thể nằm cùng database hoặc nhiều hệ khác nhau.

### 22.1. Cùng database, cùng transaction

Giả sử có:

```text
orders(id, customer_id, amount_cents, status, version)
customer_paid_summary(customer_id, paid_count, amount_cents)
```

Một đường cập nhật có thể làm:

```sql
BEGIN;

-- SQL minh họa, không phải transaction portable đầy đủ.
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status = 'OPEN';

-- Chỉ tiếp tục nếu UPDATE ở trên sửa đúng 1 row.
-- Bảng tổng hợp phải phản ánh đúng contribution cũ/mới.
UPDATE customer_paid_summary
SET paid_count = paid_count + 1,
    amount_cents = amount_cents + :amount_cents
WHERE customer_id = :customer_id;

COMMIT;
```

**Cảnh báo:** SQL trên chỉ minh họa ý tưởng. Nó chưa xử lý việc summary row chưa tồn tại, concurrent changes, overflow numeric/constraint, affected-row checks, failures, event publishing và isolation. Không copy trực tiếp vào production.

Nếu cả updates nằm trong **một DB transaction đúng** và isolation/locking/constraints phù hợp, readers theo transaction semantics có thể tránh một phần dirty/partial state. Nhưng còn phải kiểm tra:

- SQL query có đọc nhất quán hai bảng trong cùng snapshot không?
- Có lost updates/write skew khi nhiều writers không?
- Summary row có unique constraint và null policy không?
- Delete/rollbacks có cập nhật summary?
- Khi ứng dụng retry transaction, có double-apply không?
- Một SQL write thứ hai fail thì cả transaction rollback đúng chứ?
- Read replica/CDC có độ trễ không?

### 22.2. Transaction không tự phát hiện logic sai

Nếu code **quên update `customer_paid_summary`**, transaction có thể commit thành công một `orders.status=PAID` mà aggregate vẫn cũ.

ACID bảo vệ tính nguyên tử/durability theo phạm vi DB, nhưng **không tự biết phép tính `paidSum` trong miền nghiệp vụ là gì**. Cần constraints, materialized view mechanism, triggers được kiểm chứng hoặc test/reconciliation.

### 22.3. Trigger có lợi nhưng cũng là một đường viết ẩn

Trigger có thể cập nhật summary mỗi khi một row orders đổi trạng thái. Lợi ích: gom quy tắc cập nhật vào DB boundary.

Rủi ro:

- Một team không biết trigger tồn tại, tưởng mình chỉ ghi một bảng.
- Tác động lên write latency/lock contention.
- Trigger handling cho multi-row updates, rollback và recursive effects.
- Schema migration làm trigger thiếu cột/case mới.
- Backfill/replay cần kiểm tra có kích hoạt trigger đúng lần không.

Dùng trigger khi hợp đồng và vận hành đủ rõ, không phải giải pháp ma thuật tránh mọi consistency problem.

### 22.4. Materialized view tự động hay refresh theo lô?

Một engine có thể duy trì view incrementally; engine khác dùng `REFRESH MATERIALIZED VIEW` hoặc task batch. Sự khác biệt quyết định:

- Độ mới được hứa.
- Việc đọc trong cùng transaction.
- Peak CPU/IO khi refresh.
- Atomic swap hay reader thấy vùng trống/stale.
- Blocking/locking và write amplification.

**Đừng suy từ tên “materialized view” rằng nó luôn được cập nhật cùng transaction nguồn.** Kiểm tra DBMS/engine và phiên bản cụ thể.

### 22.5. Index do DBMS quản lý khác cache tự viết

Một B-tree/secondary index của DBMS thường được cập nhật theo cơ chế storage transaction của engine. Nếu ứng dụng tự quản `Map<CustomerId,Total>` ở cache khác, nó **không thừa hưởng transaction semantics** chỉ vì dữ liệu gốc nằm trong DBMS.

Đôi khi dùng **index/covering index** của DB có đủ hiệu năng và ít rủi ro hơn xây thêm projection mutable ở application layer. Hãy đo query plan trước.

## 23. Read model bất đồng bộ: có quyền cũ nhưng không có quyền sai

Ví dụ OLTP database là nguồn sự thật, analytics/search view được cập nhật qua CDC hoặc outbox.

### 23.1. Định nghĩa freshness bằng offset/watermark

```text
source committed offset:       1200
projection applied offset:     1195
projection lag (by offset):       5 events
```

Lag “5 events” không đồng nghĩa “5 giây”: tốc độ và số lượng event có thể không đều. Nên quan sát:

- Source commit offset/time.
- Applied offset/time.
- Queue backlog/oldest age.
- Wall elapsed lag khi có timestamp/clock thích hợp.
- Errors, retries, dead-letter và throughput.
- Contract về read-after-write, staleness limit hoặc snapshot consistency.

Một dashboard cho phép chậm 30 giây cần kiểm tra **độ trễ theo thời gian**, không chỉ count events.

### 23.2. Idempotency cho event at-least-once

Giả sử `OrderPaid(eventId=E7,orderId=90,amount=1200)` được gửi lại sau timeout. Projection worker:

```java
// Phản ví dụ:
paidTotal += event.amountCents();
```

Hai lần delivery → paid total tăng 2400 dù business event chỉ xảy ra một lần.

Một protocol an toàn hơn:

```text
apply(event):
  check eventId/aggregateVersion against durable checkpoint
  if duplicate: skip
  else:
    validate order/version/transition
    compute new canonical projection state
    update derived views
    persist state + dedupe marker/checkpoint atomically
```

**Quan trọng:** kiểm tra duplicate rồi ghi marker ở một transaction riêng có thể vẫn có race hoặc crash gap. Dedupe checkpoint và state apply cần cùng atomic boundary hoặc cơ chế idempotent tương đương.

### 23.3. Reordering và version theo entity

```text
Order 90:
  v7 = OPEN
  v8 = PAID
  v9 = CANCELLED
```

Nếu projection xử lý `v9` trước `v8`, và sau đó áp v8 như mới, trạng thái cuối bị quay ngược `PAID`.

Có thể chọn:

- Bắt buộc sequence theo entity key.
- So `expectedVersion` và buffer thiếu event.
- Áp last-write-wins **chỉ khi semantics và nguồn thời gian hợp lệ**.
- Rebuild từ canonical source khi phát hiện gap.
- Quy tắc snapshot/compaction phù hợp.

Không chỉ kiểm tra `event.timestamp` nếu clocks từ nhiều process lệch hoặc event time khác commit order.

### 23.4. Delete/tombstone và TTL

Khi order bị xóa hoặc không còn hiện diện, read model phải biết:

- Xóa ngay hay đánh dấu tombstone.
- Event delete có thể đến trước update cũ không?
- Khi nào được purge tombstone mà vẫn chặn old event resurrect?
- Replay từ lịch sử có tạo lại dữ liệu đã phải xóa không?
- Retention/audit/privacy rules.

Một projection bị “hồi sinh” record từ event cũ sau khi delete là lỗi điển hình nếu tombstone/version bị quên.

### 23.5. Outbox không biến toàn bộ đường thành exactly-once

Transactional outbox giúp ghi business state và event intent trong cùng DB transaction. Relay có thể gửi lại sau crash, consumer có thể nhận trùng. Cần idempotency ở phía áp projection.

Một pipeline có vẻ “exactly once” trong một engine có thể chỉ có bảo đảm trong một phần ranh giới. Luôn chỉ ra **phạm vi của guarantee**.

### 23.6. Thống kê không nên trộn snapshot

Nếu báo cáo doanh thu lấy `orders` ở replica version 1000, `refunds` ở version 995, và `currencies` ở version 980, kết quả có thể không mang ý nghĩa thời điểm thống nhất.

Cần common watermark/snapshot hoặc contract mô tả sự chênh lệch chấp nhận được giữa các nguồn. Nếu không thể có transaction across sources, hãy công bố độ mới và tránh dùng kết quả như ledger tức thời.

## 24. Cache invalidation: TTL không thay contract về tính đúng

Một API có thể cache:

```text
order:90 -> {id=90,status=OPEN,amount=1200}
customer:7:paidTotal -> 2500
```

Sau `OPEN → PAID`, canonical đã mới, cache có thể chưa invalidate. Cần chọn chiến lược:

### 24.1. Cache-aside

```text
Read:
  get from cache
  if miss -> fetch canonical -> populate cache

Write:
  commit canonical
  invalidate/update relevant keys
```

Rủi ro race:

```text
Reader A: cache miss, bắt đầu fetch bản cũ
Writer B: DB commit bản mới, invalidate key
Reader A: fetch hoàn tất, populate lại cache bản cũ
```

**Xóa cache sau write chưa tự bảo đảm không có stale fill race.** Có thể giải quyết bằng versioned cache entries, conditional set, lease/generation hoặc các chính sách khác phù hợp consistency contract.

### 24.2. Write-through và write-behind

- **Write-through:** một lớp trung gian ghi cache và source theo protocol; không mặc nhiên atomic xuyên hai hệ.
- **Write-behind:** ghi cache/queue trước rồi flush về source sau; có rủi ro mất dữ liệu, reorder, crash và read consistency riêng.
- **Cache-aside:** ứng dụng chủ động quản lý invalidate/read; dễ dùng nhưng race và invalidation coverage cần kiểm tra.

Đừng chỉ gọi một pattern rồi suy đã có tính nhất quán.

### 24.3. TTL là giới hạn tuổi cache, không phải bảo đảm transaction

TTL 60 giây **có thể** chấp nhận với danh sách gợi ý sản phẩm. Với trạng thái thanh toán, quyền truy cập hoặc inventory reservation, dữ liệu cũ 60 giây có thể gây sai nghiệp vụ.

Và TTL không chứng minh cache sẽ được refresh **đúng sau 60 giây** trong mọi môi trường: lazy expiration, background eviction, replication và clock behavior còn phụ thuộc cache engine.

### 24.4. Cache key phải chứa đủ context

Một kết quả đọc bị chi phối bởi:

- Tenant/customer permissions.
- Currency/timezone/locale.
- Policy/feature-flag version.
- Data snapshot/revision.
- Query filter/pagination.
- Schema version.

Nếu cache key chỉ có `orderId` nhưng response khác theo tenant/role, có thể rò dữ liệu hoặc sai quyền. **Không coi cross-tenant cache leakage là “chỉ stale”**; đó là lỗi bảo mật.

### 24.5. Cache stampede và phiên bản cũ

Khi một key phổ biến hết hạn, hàng nghìn readers có thể cùng rebuild view, làm DB/CPU quá tải. Có thể dùng request coalescing, bounded concurrency, stale-while-revalidate (nếu contract cho phép), prewarm hoặc cache snapshot theo version.

Nếu dùng stale-while-revalidate, cần hiển thị/tuân thủ freshness contract; không bật nó cho dữ liệu cần read-after-write nghiêm ngặt.

## 25. SoA/ECS: mỗi cột là một góc nhìn của cùng identity

Trong Data-Oriented Design, tách dữ liệu thành columns là một tối ưu hợp lý cho access pattern. Nhưng nó làm các thao tác structural change phức tạp hơn.

### 25.1. Một ví dụ sparse set

```text
denseIds:   [A, B, C, D]
posX:       [1, 2, 3, 4]
velX:       [5, 6, 7, 8]
enabled:    [T, T, F, T]
idToSlot:   A→0, B→1, C→2, D→3
```

Sau `swap-remove(B)`:

```text
denseIds:   [A, D, C]
posX:       [1, 4, 3]
velX:       [5, 8, 7]
enabled:    [T, T, F]
idToSlot:   A→0, D→1, C→2
```

Nếu chỉ swap `denseIds` và `posX`, còn `velX` giữ vị trí cũ, mọi mảng có thể cùng length nhưng entity D có vận tốc của B.

### 25.2. Không cho nhiều system sửa cùng cấu trúc không có barrier

```text
MovementSystem writes pos[]
HealthSystem removes entity and swap-removes slots
RenderingSystem reads pos[] with cached slot index
```

Nếu các system chạy không có ownership/scheduler conflict rules, vị trí slot có thể đổi giữa vòng xử lý. Cần:

- Lịch đọc/ghi component rõ.
- Structural command buffer.
- Synchronization/barrier hoặc epoch/version.
- Handle generation khi tái sử dụng slot.
- Cập nhật tất cả columns và index nhất quán.
- Test stale handles và delayed readers.

### 25.3. Chọn nguồn sự thật trong ECS

Một số ECS dùng archetype chunks chính là canonical component storage. `idToLocation` là derived index. Không nhất thiết có một `Map<EntityId,EntityObject>` khác là canonical.

**Không lưu song song cả object graph và SoA** chỉ vì “để dễ dùng API” nếu không có update protocol. Thay vào đó, xây typed projections/views từ source ECS, hoặc đặt một authoritative owner và cập nhật đối tượng khác theo version.

### 25.4. SIMD và batch processing không giải quyết atomicity

Một vectorized kernel có thể tính `newPosX[]` rất nhanh, nhưng nếu trong lúc đó entity bị xóa/chuyển chunk thì kết quả vẫn sai. Cần tách:

1. Snapshot/ownership của input.
2. Pure batch transform hoặc staging output.
3. Validation và tail handling.
4. Structural changes/commit tại barrier.
5. Publish version và invalidation cache/index.

**Hiệu năng của một vòng quét và tính nhất quán của toàn hệ thống là hai bài toán khác nhau**.

## 26. Chi phí của nhiều góc nhìn: tốc độ đọc chưa phải tổng chi phí

Một materialized aggregate có thể giảm query latency, nhưng chi phí hệ thống gồm:

- Xây view ban đầu.
- Duy trì view với mỗi update/delete.
- Bộ nhớ cho index/cache.
- Allocation/GC hoặc write amplification/compaction.
- Kiểm tra version và đồng bộ.
- Backfill/rebuild và reconciliation.
- I/O/CPU của pipeline CDC.
- Rủi ro inconsistency và công sức phục hồi.
- Latency tail của writer khi phải cập nhật nhiều projections.

### 26.1. Mô hình tổng quát

Giả sử trong một khoảng đo:

- \(Q\) lượt đọc.
- \(W\) lượt cập nhật.
- \(T_{\text{scan}}\): thời gian/CPU cost để tính từ source mỗi read.
- \(T_{\text{lookup}}\): cost để đọc view đã dựng.
- \(T_{\text{maint}}\): cost cập nhật views mỗi write.
- \(T_{\text{build}}\): chi phí tạo/rebuild theo lịch.

Một mô hình so sánh **khái niệm**:

\[
C_{\mathrm{onDemand}}\approx Q T_{\mathrm{scan}}.
\]

\[
C_{\mathrm{materialized}}\approx
T_{\mathrm{build}}+QT_{\mathrm{lookup}}+WT_{\mathrm{maint}}.
\]

Còn memory, GC, storage, recovery và consistency không tự biến thành cùng đơn vị trong phương trình này; khi so thực tế, phải đo riêng hoặc quy đổi bằng mô hình chi phí minh bạch.

### 26.2. Ví dụ số **giả định**

Giả sử một khoảng một giây có:

- 500 queries tổng hợp.
- 10 updates.
- Recompute scan 12 ms/query.
- Lookup materialized 0,2 ms/query.
- Rebuild toàn views 20 ms/update.

**Tính lại mỗi lần đọc:** \(500\times12=6.000\) ms thời gian thực thi cộng dồn trong một giây đo.

**Materialize và rebuild mỗi update:** \(500\times0{,}2+10\times20=300\) ms cộng dồn.

Về **tổng chi phí thực thi theo các giả định trên**, materialized có vẻ hấp dẫn. Nhưng không được suy request latency = 6 giây hay 0,3 giây: các phép có thể song song trên nhiều core, chia sẻ cache/locks, và peak memory thay đổi. Các số không phải benchmark.

### 26.3. Cập nhật dày có thể đảo kết quả

Nếu tỷ lệ cập nhật tăng từ 10 lên 1.000/s, full rebuild 20 ms/update lý thuyết tạo **20.000 ms công việc cộng dồn/s** — quá lớn cho tài nguyên hạn chế. Khi đó ứng viên gồm:

- Incremental maintenance.
- Batch updates rồi rebuild một lần cho nhiều commands.
- COW/persistent state có structural sharing.
- Chỉ materialize projections thật sự nóng.
- Read model bất đồng bộ nếu freshness contract cho phép.
- Dùng query/index của database engine thay cho cache tự viết.

Không phải cứ tăng batch size là tốt; batch lớn có thể tăng **writer latency, peak memory và độ trễ công bố phiên bản**.

### 26.4. Memory budget và số snapshot giữ lại

Nếu một version View giữ 200 MB dữ liệu dẫn xuất và hàng chục readers giữ 10 phiên bản khác nhau, retained memory có thể lớn hơn nhiều so với chỉ phiên bản mới nhất, dù có thể có structural sharing.

Đo:

- Heap/RSS peak.
- Retained old snapshots.
- GC pauses/allocation rate.
- Build/rebuild duration p95/p99.
- Number of active snapshot versions.
- Write backlog và application throughput.
- Page cache / DB index size nếu views nằm trên disk.

### 26.5. Chi phí của consistency cũng là một mục tiêu sản phẩm

Một projection cho trang thống kê thường có thể trễ 10–60 giây. Một projection quyết định có cho phép rút tiền hay không có thể cần consistency chặt hơn. Không nên áp cùng một chính sách eventual consistency lên cả hai chỉ vì cùng framework caching.

## 27. Case study: tồn kho theo kho và nhiều bảng dẫn xuất

Một service quản lý hàng hóa có canonical data:

```text
StockByWarehouse(productId, warehouseId, quantity, revision)
```

Để phục vụ UI và vận hành, service tạo:

- `stockByProduct[productId]`: tổng tồn nhiều kho.
- `outOfStockProductIds`: tập sản phẩm có tổng tồn bằng 0.
- `availableByWarehouse[warehouseId]`: sản phẩm đang còn hàng.
- `searchIndex`: bộ lọc “còn hàng”.
- `inventoryCardCache`: response card nhanh.
- `lowStockAlerts`: danh sách cảnh báo cho nhân viên.

### 27.1. Một lệnh nhập kho bình thường

```text
SKU P1 tại warehouse W2:
  quantity: 0 -> 15
```

Nếu canonical được cập nhật nhưng `outOfStockProductIds` không được xóa P1, trang sản phẩm vẫn nói hết hàng. Nếu search index chưa được cập nhật, tìm kiếm và trang chi tiết mâu thuẫn.

### 27.2. Không phải mọi derived view phải được cập nhật cùng transaction

Chọn theo yêu cầu:

- **Quyết định đặt hàng/reserve:** đọc authoritative state với locking/version và consistency phù hợp.
- **Thẻ sản phẩm trên trang chủ:** có thể dùng cache stale vài giây nếu sản phẩm chấp nhận.
- **Search index:** eventual consistency có lag đã công bố.
- **Báo cáo low stock cuối ngày:** batch rebuild theo lịch.
- **Cảnh báo tồn kho nghiêm trọng:** cần delivery/idempotency riêng.

Vấn đề là **định nghĩa rõ đường nào authoritative và đường nào chỉ để đọc gần đúng**, không phải bắt search index transaction cùng DB trên mọi lệnh nhập kho.

### 27.3. Concurrency khiến derived total dễ sai

Hai yêu cầu bán 7 và 9 đơn vị của một stock 15:

```text
A: read available = 15; wants 7
B: read available = 15; wants 9
A: write available = 8
B: write available = 6
```

Hai thao tác đều tưởng thành công, dù tổng yêu cầu 16 > 15. Đây là **lost update/oversell**; cache total dù đồng bộ cũng không sửa được nếu authoritative reservation không atomic.

Một giải pháp tùy DB có thể là conditional update:

```sql
-- Minh họa: DB phải kiểm tra affected rows,
-- transaction, locking/isolation và các constraint.
UPDATE stock
SET quantity = quantity - :reserved
WHERE product_id = :product
  AND warehouse_id = :warehouse
  AND quantity >= :reserved;
```

Sau khi source transaction thành công, cập nhật read models theo protocol đã thiết kế. Nếu reservation gồm nhiều warehouses/rows, cần xét transaction across those rows và các preconditions khác.

### 27.4. Từ một view sai tới ảnh hưởng chuỗi

```mermaid
flowchart TD
    A["Canonical stock commit"] --> B["Derived total updated"]
    A --> C["Out-of-stock index missed update"]
    C --> D["Product listing shows wrong status"]
    D --> E["Search/read model caches wrong listing"]
    E --> F["Customer sees contradictory availability"]
    F --> G["More retries/support requests"]
```

Đây là ví dụ cho thấy một derived view sai có thể sinh thêm load/chi phí, không chỉ sai một số.

### 27.5. Kế hoạch sửa hệ thống inventory

1. Chọn `StockByWarehouse` có version là canonical source, không lấy UI cache làm authority.
2. Chụp source snapshot nhất quán và định nghĩa `stockByProduct`/`outOfStock` theo hàm xác định.
3. Thêm reconciliation per warehouse/product/ID.
4. Đưa version/watermark vào từng projection/read model.
5. Dùng transaction/atomic publication cho nhóm views cần strict consistency.
6. Dùng CDC/outbox với dedupe/ordering cho nhóm views eventual.
7. Thêm metrics lag, mismatch, missing keys và backlog.
8. Shadow-compare trong giai đoạn triển khai, không tạo duplicate stock movements.
9. Bật canary và có rollback/rebuild/repair.
10. Đo lại write latency, memory, GC, search lag, p99 và oversell/errors.

## 28. Quan trắc tính nhất quán: metric nào thực sự hữu ích?

Không chỉ đo “cache hit rate 99%”. Một cache hit vẫn có thể trả dữ liệu cũ hoặc sai.

### 28.1. Bộ metric gợi ý

| Metric khái niệm | Phạm vi | Dùng để |
|---|---|---|
| `projection_source_version` | Source partition/aggregate | Biết canonical version |
| `projection_applied_version` | Mỗi projection | Phát hiện lag và regression |
| `projection_lag_seconds` | Source→view | Đo độ mới theo thời gian |
| `projection_rebuild_duration_seconds` | Rebuild job | Theo dõi chi phí rebuild |
| `projection_rebuild_failures_total` | Pipeline | Cảnh báo rebuild lỗi |
| `projection_reconcile_mismatch_total` | Sample/partition | Thấy divergence |
| `projection_reconcile_checked_total` | Cùng mẫu số | Tính tỷ lệ sai khác có nghĩa |
| `projection_event_duplicates_total` | Consumer | Kiểm tra retry/dedupe |
| `projection_event_out_of_order_total` | Consumer | Phát hiện sequence gaps |
| `projection_backlog_oldest_age_seconds` | Queue | Xem nguy cơ vượt freshness SLO |
| `cache_stale_read_total` | Cache/read path | Theo dõi stale khi xác định được |
| `snapshot_retained_versions` | In-memory store | Phát hiện giữ quá nhiều view cũ |
| `projection_publish_conflicts_total` | CAS/transaction | Theo dõi update contention |

Đây chỉ là **tên minh họa**, không khẳng định framework exporter nào đang có sẵn các metric đó. Nên phân biệt counters, gauges, histograms và label cardinality phù hợp.

### 28.2. “Mismatches = 0” có thật sự là PASS?

Nếu job reconciliation chưa chạy, metric mismatch bằng 0 chẳng có nghĩa dữ liệu đúng. Nên đi kèm:

- Số records/partitions đã kiểm tra.
- Khoảng thời gian từ lần kiểm tra gần nhất.
- Source revision và projection revision.
- Sample strategy.
- Những vùng bị bỏ qua vì lỗi/timeout.
- Sai khác được phê duyệt do policy/version.
- Tổng số view/partition chưa được đối soát.

Đừng tạo dashboard chỉ có một ô xanh “0 errors” trong khi job bị treo.

### 28.3. Sampling, bảo mật và cardinality

Đối soát từng order/customer trong logs có thể làm lộ dữ liệu cá nhân hoặc tạo hàng triệu metric labels. Nên:

- Dùng aggregate counts/histograms thay vì ID làm label.
- Giữ ID/event correlation trong trace/log được phép và có redaction.
- Lưu reproducer tổng hợp/synthetic cho debug.
- Chỉ lấy mẫu payload theo security policy.
- Giới hạn backfill/reconcile rate để không gây quá tải source.

### 28.4. Một alarm có ý nghĩa

Thay vì “projection lag > 0” (vốn luôn đúng với eventual replica), dùng:

> “Read model dành cho dashboard đang trễ hơn giới hạn 60 giây trong 5 phút, backlog tăng và 2 partition chưa reconcile thành công.”

Kết hợp **ngưỡng, thời gian, phạm vi và tác động sản phẩm** để tránh báo động vô ích.

## 29. Lộ trình sửa lỗi trong một hệ thống đã có nhiều caches và indexes

### Bước 1 — Inventory tất cả representation

Với mỗi view ghi:

- Nó dẫn xuất từ nguồn nào?
- Ai là owner và nơi thực thi update?
- Có code path nào có thể sửa trực tiếp view không?
- Khi add/update/delete/rollback/retry, ai chịu trách nhiệm?
- Có thể rebuild từ nguồn nào?
- Những consumers có đòi strict hay eventual consistency?

### Bước 2 — Khóa hợp đồng và version

Định nghĩa:

- Identity, schema, currency/units và null/duplicate policy.
- Source revision/log offset.
- Freshness SLO.
- Transaction/atomicity boundary.
- Đường read nào phục vụ giao dịch quan trọng.
- Retry/idempotency và thứ tự event.
- Behavior khi source và projection mismatch.

### Bước 3 — Tạo golden/reference và reconciliation

- Viết expected nhỏ độc lập.
- So từng ID và aggregates, không chỉ global total.
- Tạo dry-run compare từ cùng snapshot.
- Đo mismatch rate, sample size và rebuild cost.
- Lưu root cause và minimal reproducer.

### Bước 4 — Chốt một authoritative write path

- Ngừng cập nhật cùng một sự thật ở nhiều code paths không quản lý.
- Chọn một transaction/owner/source và một điểm commit logic.
- Đặt derived views sau boundary có version.
- Thêm precondition checks, không mutate state khi lỗi.

### Bước 5 — Backfill/rebuild projection đúng revision

- Chụp source snapshot.
- Xây derived view trong staging.
- Theo kịp delta/CDC phát sinh trong lúc build.
- Verify invariant và watermark.
- Swap/activate atomically hoặc phục vụ theo policy.
- Giữ fallback/rollback tới bản biết đúng.

### Bước 6 — Rollout có kiểm soát

- Shadow reads/diffs không có side effect đôi.
- Canary theo partition/tenant/traffic khi phù hợp.
- Theo dõi lag, mismatch, CPU/GC, memory, write/read latency.
- Dừng rollout nếu correctness hoặc SLO xấu.
- Truy nguyên và sửa những records/view đã lệch trong quá khứ.

### Bước 7 — Dọn state trùng không cần thiết

Nếu một view không còn cần thiết, xóa **sau** khi bảo đảm consumers đã chuyển và không còn đường viết/đọc cũ. Mỗi view bị loại bớt:

- Một nơi có thể sai.
- Một nghĩa vụ cập nhật.
- Một kịch bản recovery.
- Một khoản memory/storage và test burden.

**Đơn giản hóa có thể là tối ưu tốt nhất**, nhất là khi data chỉ nhỏ hoặc query có index tốt.

## 30. Anti-pattern: những cách “tối ưu” khiến nhiều view lệch nhau

| Cách làm sai | Vì sao rủi ro | Cách khắc phục |
|---|---|---|
| Lưu `isPaid` và `status` riêng, cả hai có thể sửa | Hai sự thật cạnh tranh | Một canonical status, derived predicate |
| Lưu nhiều `Map` và cập nhật trong mỗi controller | Quên một đường viết | Một owner/commit protocol |
| Dùng `ConcurrentHashMap` cho mọi Map và cho rằng transaction | Thread-safe từng operation, không atomic cả nhóm | Lock/transaction/immutable snapshot |
| Đặt `volatile` cho từng view field | Reader thấy bản mới/cũ trộn | Publish một State reference |
| Ghi canonical trước rồi tính derived sau | Exception có thể để partial state | Compute/validate trước commit |
| Update count bằng +1 cho mọi event | Event retry làm cộng hai lần | Idempotency và version |
| Chỉ cộng `new.amount` khi update | Không trừ old contribution | Delta old→new |
| Chỉ theo dõi tổng toàn hệ | Sai từng customer/identity bị che | Golden per ID/per group |
| Biến list thành Set khi so | Mất duplicates, che missing rows | Bag/multiset/unique ID checks |
| Sửa map trả từ getter | Bypass invariant và version | Immutable view/no alias |
| Dùng `Map.copyOf` với values mutable | Copy chỉ shallow | Deep immutable/ownership |
| Dùng slot làm domain ID | Swap-remove/reuse gây sai identity | Stable ID và generation mapping |
| Delete record mà quên tombstone | Old event có thể hồi sinh | Version/tombstone policy |
| Dùng TTL 60s cho trạng thái thanh toán | Stale read trái contract | Strong read hoặc version barrier |
| Key cache chỉ theo OrderId, bỏ tenant/role | Sai quyền và rò dữ liệu | Auth context và policy version |
| Invalidate sau write nhưng bỏ stale-fill race | Reader cache lại bản cũ | Versioned conditional fill |
| Coi outbox là exactly-once end-to-end | Replay vẫn duplicate | Consumer idempotency |
| Coi timestamp là thứ tự commit toàn cầu | Clock skew/duplicate timestamp | Version/sequence/offset |
| Backfill xong rồi swap, bỏ events trong lúc build | Đưa view quay về bản cũ | Snapshot-offset + CDC catchup |
| Chỉ đo cache-hit rate | Cache có thể hit nhưng sai | Lag/mismatch/invariant metrics |
| Chỉ kiểm tra mismatch total=0 | Không biết job đã chạy chưa | Checked count/coverage/last run |
| Khi drift, sửa source cho khớp cache | Đảo ngược authority | Verify source rồi rebuild view |
| Thêm 10 derived tables vì query một lần | Write/memory/recovery cost cao | Scan/query DB khi hợp lý |
| Rebuild tất cả trên từng update lớn | CPU/GC/peak RAM tăng | Batch/incremental/chunked view |
| Materialize async mà đòi read-after-write | Contract không được đáp ứng | Route theo consistency requirements |
| Gộp cả dữ liệu nhiều currency vào một total | Tổng vô nghĩa | Currency dimension và FX policy |
| Bỏ `Math.addExact` để tối ưu | Overflow biến tổng thành sai số | Exact numeric policy |
| Không phân biệt refunded/cancelled | Summary khác nghiệp vụ | Domain spec, audit transitions |
| Đổi view schema không version | Consumer đọc sai | Schema evolution/golden fixtures |
| Chỉ test happy path | Mất delete/retry/overflow/race | Contract + failure-injection |
| Đo “SoA nhanh” nhưng bỏ rebuild/index | So sánh hai bài toán khác nhau | End-to-end cost model |
| Tắt old code trước khi data path rollback được | Không khôi phục khi mismatch | Expand–migrate–contract |

### 30.1. Ba câu hỏi để review một derived view mới

Trước khi chấp nhận PR có thêm một Map, cache, index hay summary:

1. **“View này là hàm của nguồn sự thật nào, và theo version nào?”**
2. **“Ai chịu trách nhiệm khi create/update/delete/rollback/retry?”**
3. **“Nếu mất hoặc lệch, có thể phát hiện, rebuild và phục hồi mà không đoán mò không?”**

Nếu chưa trả lời được, đừng để đường view mới quyết định nghiệp vụ quan trọng.

## 31. Bài tập thực hành

### Bài 1 — phát hiện bất biến bị phá

```text
ordersById[90] = Order(90, customer=7, amount=1200, PAID)
openOrderIds = {90}
```

**Yêu cầu:** chỉ ra mâu thuẫn và viết một assertion tự động phát hiện.

**Gợi ý:** `openOrderIds` phải chứa đúng IDs có `status==OPEN`, không chỉ một tập “gần đúng”.

### Bài 2 — tính golden ban đầu

Cho bốn orders ở `14.1`.

**Yêu cầu:** tự tính `openIds`, `paidByCustomer` và `totalPaidCents` theo quy tắc demo.

**Gợi ý:** `{90}`; khách 7 (1,2500), khách 8 (1,600); total 3100.

### Bài 3 — batch có ba thay đổi

Áp `Upsert(90→PAID)`, `Delete(30)`, `Upsert(50→OPEN)`.

**Yêu cầu:** tính lại toàn bộ derived views và version; lý giải vì sao khách 8 không còn trong `paidByCustomer`.

**Gợi ý:** open `{50}`; khách 7 (2,3700); total 3700; version 1.

### Bài 4 — cập nhật một PAID order

Đơn #10 đã PAID, amount từ 2500 sang 900, customer từ 7 sang 8.

**Yêu cầu:** tìm tổng theo customer và total sau thay đổi, dựa trên state của bài 3.

**Gợi ý:** khách 7 còn 1200; khách 8 là 900; total 2100.

### Bài 5 — lỗi không phải do exception

Hệ thống quên cập nhật `openIds` nhưng vẫn trả HTTP 200.

**Yêu cầu:** tại sao log exception và monitoring error rate không đủ? Chọn ba metrics/assertions.

**Gợi ý:** invariant drift, stale count, missing or extra IDs, reconciliation coverage.

### Bài 6 — nhiều Map thread-safe

Một service dùng `ConcurrentHashMap` cho orders và summaries, `AtomicLong` cho total.

**Yêu cầu:** giải thích vì sao reader vẫn có thể thấy partial update. Vẽ timeline một writer, một reader.

**Gợi ý:** mỗi operation atomic riêng; các operations không có chung commit.

### Bài 7 — hai biến volatile

Writer gán `orders=newOrders` rồi `openIds=newOpenIds`, reader lấy giữa hai lệnh.

**Yêu cầu:** làm sao reader thấy kết quả trộn? Đề xuất thiết kế snapshot.

**Gợi ý:** `AtomicReference<View>` hoặc lock chung với một owner.

### Bài 8 — exception giữa batch

Batch thay `Order 10` rồi xóa ID=999 không tồn tại.

**Yêu cầu:** nếu API yêu cầu all-or-nothing, trạng thái sau lỗi phải thế nào? Viết test.

**Gợi ý:** version và tất cả views giống trước batch.

### Bài 9 — overflow

`totalPaidCents=3700`, thêm order `PAID` có `amount=Long.MAX_VALUE`.

**Yêu cầu:** kết quả nên là gì theo hợp đồng exact? Vì sao không được wrap?

**Gợi ý:** `ArithmeticException` và no commit.

### Bài 10 — no-op version

`applyBatch(expectedVersion=1, List.of())`.

**Yêu cầu:** version có tăng không theo ví dụ? Nếu một hệ khác muốn tăng, nên ghi điều đó ở đâu?

**Gợi ý:** demo giữ version 1; khác policy phải nêu contract/test.

### Bài 11 — snapshot cũ

Reader giữ `View(version=0)`, writer commit version 1.

**Yêu cầu:** reader có được thấy nội dung view 0 đổi không? Test nào bắt alias mutable?

**Gợi ý:** không; so view 0 với expected sau nhiều commits.

### Bài 12 — hai writers tranh CAS

A và B cùng đọc version 7, cùng tạo candidates khác nhau; A CAS thành công.

**Yêu cầu:** B phải làm gì khi expectedVersion=7 là precondition của lệnh?

**Gợi ý:** báo conflict; retry tự động chỉ nếu contract cho phép.

### Bài 13 — old contribution

Một PAID order amount=1000 được sửa thành 1200. Incremental updater chỉ cộng 1200.

**Yêu cầu:** sai bao nhiêu, viết phép delta đúng và đề xuất test.

**Gợi ý:** tăng 200, không phải 1200; remove old rồi add new.

### Bài 14 — chuyển customer ID

Một order PAID đổi từ customer A sang B, amount không đổi.

**Yêu cầu:** total toàn cục có thể không đổi nhưng `paidByCustomer` phải đổi thế nào?

**Gợi ý:** trừ count/amount ở A, cộng ở B; identity-based test.

### Bài 15 — delete/tombstone

Một event `Delete(version=9)` đến trước `Update(version=8)`.

**Yêu cầu:** làm sao tránh bản ghi bị hồi sinh khi v8 tới trễ?

**Gợi ý:** per-entity version/tombstone và replay policy.

### Bài 16 — duplicate delivery

Sự kiện `OrderPaid(E7, amount=1200)` được nhận hai lần.

**Yêu cầu:** nếu projection dùng `total += amount` mỗi lần, tổng sai ra sao? Thiết kế dedupe checkpoint.

**Gợi ý:** +2400 thay vì +1200; marker và state apply cần atomic.

### Bài 17 — rebuild với CDC

Snapshot source tại offset 1000, worker xây view trong lúc sự kiện 1001..1500 tiếp tục đến.

**Yêu cầu:** thiết kế quy trình không mất hoặc nhân đôi events lúc cutover.

**Gợi ý:** baseline snapshot + catch-up log + verified watermark + atomic activation.

### Bài 18 — TTL và read-after-write

API trạng thái thanh toán cache 60 giây, client vừa thanh toán xong nhưng query trả `OPEN`.

**Yêu cầu:** phân tích hợp đồng và đề xuất route/query khác.

**Gợi ý:** authoritative read, version routing hoặc cache policy đáp ứng read-after-write.

### Bài 19 — stale-fill race

Reader cache miss, writer commit và invalidate, reader đặt lại bản cũ vào cache sau đó.

**Yêu cầu:** mô tả timeline và đề xuất ít nhất hai giải pháp.

**Gợi ý:** versioned cache entry, conditional populate/lease hoặc invalidation generation.

### Bài 20 — key cache và tenant

Một cache key chỉ gồm `orderId`, nhưng hai tenants có cùng ID cục bộ và dữ liệu khác.

**Yêu cầu:** phân tích lỗi bảo mật và thiết kế cache key chính xác.

**Gợi ý:** tenant/authorization scope, policy/schema version và query context.

### Bài 21 — ECS swap-remove

Với `denseIds=[A,B,C,D]`, `posX=[1,2,3,4]`, `velX=[5,6,7,8]`, xóa B bằng swap D.

**Yêu cầu:** viết các arrays/index đúng và chỉ ra lỗi nếu chỉ cập nhật `posX`.

**Gợi ý:** `[A,D,C]`, `[1,4,3]`, `[5,8,7]`; D→slot1.

### Bài 22 — snapshot từ nhiều nguồn

Một report dùng orders version 100, refunds version 98, currency policy version 96.

**Yêu cầu:** có thể gọi kết quả là cùng một transaction snapshot không? Cần contract nào?

**Gợi ý:** common watermark, temporal consistency/known lag hoặc reconciliation.

### Bài 23 — quyết định có materialize không

Một bảng 100 row được query 1 lần/phút nhưng update 100 lần/giây.

**Yêu cầu:** giải thích vì sao tính lại khi đọc có thể tốt hơn một view luôn được cập nhật.

**Gợi ý:** cost cập nhật và recovery có thể lớn hơn scan 100 row thỉnh thoảng.

### Bài 24 — tính chi phí ví dụ

Có 500 queries/s, 10 updates/s; scan cost 12 ms, materialized lookup 0,2 ms, full rebuild 20 ms/update.

**Yêu cầu:** tính chi phí cộng dồn theo mô hình `26.2`; giải thích vì sao không được coi đó là p99 latency.

**Gợi ý:** 6000 ms vs 300 ms công việc cộng dồn/s; concurrency và contention chưa mô hình hóa.

### Bài 25 — tăng write throughput

Từ 10 updates/s tăng lên 1000 updates/s, mỗi full rebuild 20 ms.

**Yêu cầu:** tính chi phí cộng dồn chỉ của rebuild và nêu ba phương án khác.

**Gợi ý:** 20.000 ms/s; incremental, batching, persistent data/chunking hoặc async projections nếu contract cho phép.

### Bài 26 — tổng tiền đa currency

Một aggregate cộng 100 USD cents và 100 EUR cents thành 200 “cents”.

**Yêu cầu:** chỉ ra hợp đồng bị thiếu và thiết kế canonical grouping phù hợp.

**Gợi ý:** group theo currency hoặc FX conversion có version/time rõ, không cộng trực tiếp.

### Bài 27 — kiểm thử reconciliation

Job kiểm tra 0 records do lỗi config, metric mismatch giữ giá trị 0.

**Yêu cầu:** tại sao dashboard xanh là sai và cần thêm metric/gate nào?

**Gợi ý:** checked count, last success time, coverage và source/projected versions.

### Bài 28 — transactional DB trigger

Một trigger cập nhật paid summary trên UPDATE orders, nhưng migration import dữ liệu theo đường không chạy trigger.

**Yêu cầu:** hệ thống sẽ sai ở đâu? Cần test/backfill gì?

**Gợi ý:** source rows đúng nhưng materialized total sai; rebuild/reconcile và kiểm tra mọi write path.

### Bài 29 — thiết kế read model search

Trang search được phép stale 30 giây; API quyết định cho phép mua không được stale.

**Yêu cầu:** kiến trúc phân tuyến truy vấn và watermark/metrics thế nào?

**Gợi ý:** search eventual, authoritative stock reservation transactional; đo lag và hiển thị khi cần.

### Bài 30 — kế hoạch giảm số derived views

Một service có 7 caches và 3 indexes tự viết, nhưng 2 caches không còn consumer.

**Yêu cầu:** đề xuất thứ tự loại bỏ an toàn, kiểm thử và rollback.

**Gợi ý:** inventory consumers, shadow compare, disable writer/reader có flag, đo SLO, xóa khi chắc chắn.

## 32. Checklist review nhiều góc nhìn dẫn xuất

### 32.1. Canonical state và hợp đồng

- [ ] Đã xác định nguồn sự thật, owner và authoritative write path.
- [ ] Mỗi derived view có công thức/semantics rõ từ canonical source.
- [ ] Đã xác định version/snapshot hoặc consistency window.
- [ ] ID, customer/tenant, currency, rounding, null/duplicate policy rõ ràng.
- [ ] Không có hai trạng thái “cùng là nguồn sự thật” cho một quyết định.
- [ ] Đã liệt kê read paths cần strict vs eventual consistency.
- [ ] Không để authorization dựa vào stale/incomplete projection trái contract.

### 32.2. Update và publication

- [ ] Mọi create/update/delete/transition đều được kiểm tra.
- [ ] Incremental delta gỡ contribution cũ trước khi thêm mới.
- [ ] Lỗi validation/overflow/commit không để partial update.
- [ ] Có atomic publication/DB transaction/owner barrier đúng phạm vi.
- [ ] Reader có thể lấy **một snapshot** khi cần đọc nhiều views.
- [ ] Collections và values không lộ alias mutable sau publish.
- [ ] Optimistic concurrency kiểm tra expected version tại commit.
- [ ] Empty/no-op batch, retry và conflict semantics được định nghĩa.
- [ ] Không nhầm thread-safe từng Map với compound transaction.
- [ ] Không dùng `volatile` riêng lẻ cho các trường cần đọc cùng version.

### 32.3. Async cache/CDC/read models

- [ ] Mỗi event có identity/sequence để dedupe và ordering phù hợp.
- [ ] Checkpoint và effect apply có atomic boundary/idempotency.
- [ ] Tombstone/delete và replay/backfill có chính sách rõ.
- [ ] Source offset và applied offset/watermark được quan sát.
- [ ] Cache key có tenant/policy/query/schema context cần thiết.
- [ ] Cache invalidation xử lý stale-fill race khi contract đòi.
- [ ] TTL/stale-while-revalidate chỉ dùng trong freshness budget.
- [ ] Rebuild không làm mất events đến trong lúc build.
- [ ] Có phương án khôi phục khi projector ngừng lâu hoặc đổi schema.

### 32.4. Kiểm thử, chi phí và vận hành

- [ ] Có golden fixtures tính độc lập cho trạng thái trước/sau.
- [ ] So theo ID, field, count và per-group totals, không chỉ global sum.
- [ ] Có failure tests: overflow, duplicate, missing delete, conflict.
- [ ] Có concurrency tests và snapshot lifetime tests.
- [ ] Có tests cho ECS mapping, generation, chunks/SIMD tails nếu dùng.
- [ ] Có reconciliation với checked count/coverage, không chỉ mismatch=0.
- [ ] Có monitoring lag, errors, backlog, rebuild duration và stale reads.
- [ ] Đã đo CPU, GC, memory peak, update latency, query p95/p99.
- [ ] Đã so on-demand, rebuild, incremental và async trên workload thật.
- [ ] Có canary, recovery, rollback và không log dữ liệu nhạy cảm.
- [ ] Derived views không còn dùng được loại bỏ khi an toàn.

## 33. Bảng thuật ngữ

| Thuật ngữ | Diễn giải |
|---|---|
| **Source of truth/canonical state** | Trạng thái có thẩm quyền theo hợp đồng |
| **Derived view/projection** | Biểu diễn dẫn xuất từ canonical source |
| **Secondary index** | Cấu trúc tìm nhanh theo key/thuộc tính |
| **Materialized view** | Kết quả truy vấn được lưu trước |
| **Cache** | Kết quả tạm phục vụ truy cập nhanh |
| **Reconciliation** | Đối soát projection với canonical dữ liệu |
| **Rebuild/backfill** | Tạo lại dữ liệu dẫn xuất từ source/history |
| **CDC** | Change Data Capture, truyền thay đổi đã commit |
| **Outbox** | Lưu ý định event cùng business state trong transaction |
| **Watermark/offset** | Vị trí tiến độ áp log/source |
| **Idempotency** | Lặp lại cùng lệnh/event không tạo hiệu ứng mới ngoài contract |
| **Atomic publication** | Công bố một trạng thái hoàn chỉnh tại một điểm |
| **CAS** | Compare-and-set theo reference/version đã đọc |
| **Snapshot isolation** | Quan sát dữ liệu trong một snapshot nhất quán theo phạm vi engine/protocol |
| **Read-your-writes** | Một client thấy các writes của chính nó theo contract |
| **Eventual consistency** | Replica có thể trễ nhưng hội tụ theo giả định/hợp đồng |
| **Tombstone** | Dấu xóa giúp ngăn resurrect trong replay |
| **TTL** | Thời hạn tồn tại dự kiến của cache entry |
| **Cache stampede** | Nhiều readers cùng miss và rebuild dữ liệu |
| **Ownership** | Quy tắc ai được sửa/giữ một vùng dữ liệu |
| **Immutable snapshot** | Một phiên bản không thay đổi sau publish |
| **SoA/AoS** | Cách bố trí cột riêng so với từng record |
| **ECS** | Entity–Component–System; thực thể và components |
| **Swap-remove** | Xóa bằng cách chuyển phần tử cuối vào slot trống |
| **Write amplification** | Số bytes/operations ghi thực vượt ghi logic |
| **Golden fixture** | Input và expected nhỏ đã được xác minh độc lập |

## 34. Ghi nhớ

- **Đừng lưu hai sự thật không có owner**: hãy chọn canonical state, từ đó xác định từng derived view là một hàm theo version.
- **Một view đọc nhanh chưa đủ**: phải biết ai cập nhật khi create, delete, retry, rollback, reorder và overflow.
- **Thread-safe từng Map không tạo transaction giữa nhiều Map**; nhiều `volatile` fields không cho một snapshot chung.
- **Một atomic reference tới immutable State** là cách minh họa rõ cho việc đọc nhiều góc nhìn cùng version trong một JVM; nó không thay DB transaction hay distributed consistency.
- **Compute/validate trước commit** giúp tránh nửa update khi lỗi; expected version/CAS giúp tránh lost updates theo phạm vi protocol.
- **Lưu các contribution cũ và mới** khi update incremental, không chỉ cộng giá trị mới vào summary.
- **Stale có thể hợp lệ khi hợp đồng cho phép**; nhưng cần watermark/lag/version rõ, không được dùng replica chậm thay authoritative path trong giao dịch quan trọng.
- **CDC/outbox có thể gửi lại events**; cần idempotency, ordering, tombstones và checkpoint atomic/replay-safe.
- **Cache invalidation có race**; TTL hay cache-aside không tự bảo đảm read-after-write.
- **SoA/ECS tạo thêm ràng buộc identity**: các columns, slot mapping, generation và structural changes phải đồng bộ tại barrier.
- **Golden tests và reconciliation là bắt buộc**: so từng ID, per-group, state/version và lỗi, không chỉ global checksum hay tổng tiền.
- **Đo tổng chi phí**, gồm rebuild, incremental maintenance, memory/GC, write latency, lag, recovery và vận hành, không chỉ thời gian query.
- **Thường ít derived views hơn sẽ dễ tin cậy hơn** nếu workload cho phép tính lại hoặc tận dụng indexes của engine đã có.

Trong Data-Oriented Programming, dữ liệu chỉ là nền tảng đáng tin khi **những góc nhìn được dẫn xuất từ nó không mâu thuẫn về identity, giá trị và phiên bản**. Việc tách xử lý thành hàm rõ nghĩa và tối ưu representation bằng SoA, ECS, batch hoặc SIMD đều có ích, nhưng không thay thế một cơ chế **cập nhật, công bố, kiểm thử và tái xây dựng nhất quán**. Hãy giữ một nguồn sự thật đủ rõ, chọn mức consistency đúng use case và coi mỗi index/cache/tổng hợp mới là **một cam kết phải duy trì được suốt vòng đời dữ liệu**.
