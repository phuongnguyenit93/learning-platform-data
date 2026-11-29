# Chia công việc theo bản ghi, lô hoặc khóa

Một pipeline doanh thu đang nhận 100.000 sự kiện thanh toán mỗi giây. Ta có thể **chia việc xử lý từng bản ghi cho nhiều worker**, gom **các bản ghi thành lô** rồi xử lý song song, hoặc **chia theo khóa nghiệp vụ** để mọi sự kiện của cùng khách hàng/nhóm được đưa đến đúng một worker phụ trách. Cả ba cách đều có thể tăng throughput, nhưng không tương đương về **thứ tự, trạng thái, khả năng mở rộng, độ trễ và tính đúng khi retry**.

Giả sử có hai thay đổi của cùng đơn hàng: bản `revision=1` ghi 100 VND và bản `revision=2` sửa thành 150 VND. Nếu hai worker nhận hai bản đó và đồng thời cập nhật một `HashMap` dùng chung, giá trị cuối có thể phụ thuộc lịch thực thi, bị ghi đè sai hoặc mất cập nhật. Ngược lại, việc chuẩn hóa 10.000 dòng CSV độc lập thường có thể chia tùy ý theo dòng vì mỗi kết quả không phụ thuộc dòng khác.

Bài thuộc chương **Đồng thời và song song** trong module **DATA_PROCESSING**. Ta sẽ thiết kế cách chia việc cho pipeline **chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp** bằng **Java 17, Collections và Stream API**; đồng thời phân biệt **batch, streaming và xử lý phân tán**, kiểm soát state, cửa sổ thời gian, backpressure, lỗi, checkpoint và đối soát kết quả.

## 1. Đồng thời, song song và đơn vị công việc

- **Đồng thời** (*concurrency*) là nhiều công việc có thời gian thực thi chồng lấn hoặc luân phiên; không nhất thiết chạy cùng lúc trên nhiều lõi CPU.
- **Song song** (*parallelism*) là nhiều phép tính thực sự chạy đồng thời trên các tài nguyên thực thi khác nhau, ví dụ nhiều lõi CPU.
- **Đơn vị công việc** (*granularity*) là lượng dữ liệu và thao tác được giao cho một task: một bản ghi, một lô, hoặc một partition theo khóa.
- **Ranh giới trạng thái** là phạm vi dữ liệu mà một task được phép đọc/ghi, quyết định có cần khóa, điều phối, chuyển state hoặc hợp nhất partial hay không.

Ba cách chia chủ đạo:

| Cách chia | Đơn vị được giao | Phù hợp nhất | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| **Theo bản ghi** (*per-record*) | Một sự kiện độc lập | Parse, validate, normalize, stateless map/filter | Race khi cập nhật shared state; quá nhiều task/overhead |
| **Theo lô** (*batch/chunk*) | Một tập bản ghi hữu hạn | Parse hàng loạt, partial aggregate, I/O theo batch | Batch chậm cản tiến độ; nhóm có thể nằm ở nhiều lô |
| **Theo khóa** (*key partitioning*) | Toàn bộ hoặc một chuỗi sự kiện của cùng khóa | Dedup, trạng thái đơn, join theo khóa, cửa sổ và aggregate stateful | Hot key, mất thứ tự khi chuyển owner, state skew |

**“Song song hơn” không đồng nghĩa “đúng hơn”.** Chọn đơn vị phù hợp với tính độc lập của phép toán và hợp đồng nghiệp vụ trước, rồi mới xác định số thread/worker.

### 1.1. Ví dụ một pipeline dùng nhiều cách chia

```mermaid
flowchart LR
    A["Nguồn / broker"] --> B["Chuẩn hóa độc lập từng bản ghi"]
    B --> C["Validate + định danh + chọn dữ liệu hợp lệ"]
    C --> D["Lô nhỏ / batch partial"]
    D --> E["Repartition theo business key"]
    E --> F["Keyed state: dedup, revision, join"]
    F --> G["Repartition/partial theo GroupKey"]
    G --> H["Merge count/sum theo cửa sổ"]
    H --> I["Sink idempotent + checkpoint"]
```

Sơ đồ là **một phương án**, không phải thứ tự bắt buộc trong mọi ứng dụng. Nếu các lô chứa các revision cùng business key, không được cộng tiền trước khi quyết định revision nào có hiệu lực. Nếu join dimension có nhiều bản ghi trên một khóa, phải giải quyết cardinality trước khi coi mỗi fact tạo đúng một đóng góp.

## 2. Chia theo bản ghi: khi mỗi bản ghi xử lý độc lập

Ví dụ các phép biến đổi có thể thực hiện riêng:

1. Parse timestamp ISO-8601 có offset thành `Instant`.
2. Kiểm tra `amountVnd` có phải số nguyên không âm.
3. Chuẩn hóa `status` thành enum chuẩn.
4. Tính trường suy ra chỉ từ chính bản ghi, như `businessDay` theo `Asia/Ho_Chi_Minh`.
5. Lọc `PAID` sau khi ghi quyết định hợp lệ/không hợp lệ.

Về mặt hàm, ta hướng tới:

```text
transform(record) -> normalizedRecord hoặc ValidationError

transform(E1) không phụ thuộc transform(E2)
```

**Ưu điểm:** dễ chia cho nhiều worker, mức độ song song cao khi có nhiều bản ghi, việc xử lý một bản ghi lỗi không nhất thiết dừng cả lô, dễ xác định reason code theo `sourceRef`.

**Giới hạn:** tạo một `Future` cho từng sự kiện ở tốc độ hàng trăm nghìn/giây có thể tạo áp lực scheduler, allocation, completion queue, GC và overhead. Với tập lớn nên dùng **chunk**, pipeline stage có buffer giới hạn hoặc worker nhận luồng liên tục, thay vì tạo vô hạn task.

### 2.1. Stateless và stateful không giống nhau

```java
// Ví dụ trên tập hữu hạn vừa RAM, phép biến đổi không mutate state chung.
List<Event> normalized = rawEvents.parallelStream()
    .map(raw -> normalize(raw, segments))
    .toList();
```

Đoạn trên chỉ an toàn về tính độc lập khi `normalize` không ghi state dùng chung không đồng bộ và không phụ thuộc thứ tự xử lý. `parallelStream()` **không tự bảo đảm chạy nhanh hơn**; nó sử dụng cơ chế thực thi của parallel stream và có overhead. Tùy nguồn và collector, việc bảo toàn encounter order ở đầu ra cũng có chi phí.

Ngược lại:

```java
// Không an toàn: HashMap không bảo đảm cập nhật đồng thời từ nhiều thread.
Map<String, BigDecimal> totals = new HashMap<>();
events.parallelStream().forEach(event -> {
    BigDecimal old = totals.getOrDefault(
        event.group().tenantId(), BigDecimal.ZERO);
    totals.put(event.group().tenantId(), old.add(event.amountVnd()));
});
```

Hai worker có thể cùng đọc `old=100`, lần lượt cộng 20 và 30 rồi ghi `120`, `130`; kết quả đúng phải là `150` nhưng một cập nhật đã bị mất. **Thay `HashMap` bằng `ConcurrentHashMap` không tự làm cho cặp thao tác `get` rồi `put` trở thành atomic.**

Với phép tổng hợp trên tập hữu hạn, ưu tiên collector tạo **partial riêng** rồi merge, hoặc dùng `ConcurrentHashMap.merge` / `compute` với các yêu cầu đúng về hàm update. Không đặt side effect ghi tiền thật vào hàm merge có thể bị gọi lại/khác thứ tự khi xử lý song song.

### 2.2. Kết quả theo bản ghi và thứ tự

Thứ tự **bắt đầu/chạy xong task** không bảo đảm theo thứ tự nhận. Nếu source có E1, E2, E3 và E2 xử lý lâu hơn, E3 có thể hoàn tất trước E2. Một phép biến đổi độc lập không cần order có thể chấp nhận điều này.

Nhưng nếu hai message là **revision của cùng order**, việc áp state theo thứ tự task hoàn tất là sai. Cần quy tắc chọn revision, hoặc đưa toàn bộ thay đổi của một business key về một luồng xử lý có thứ tự phù hợp.

## 3. Chia theo lô: xử lý nhiều bản ghi trong một task

Thay vì tạo một task cho mỗi event, có thể gom `B` bản ghi thành một lô:

```text
Input: [E1 E2 E3 E4 E5 E6 E7 E8 E9 E10 E11]
batchSize = 4

Batch 1: [E1 E2 E3 E4]
Batch 2: [E5 E6 E7 E8]
Batch 3: [E9 E10 E11]
```

Mỗi worker có thể:

1. Parse/validate các dòng của lô;
2. Tính **partial `count/sum`** cho các `GroupKey` trong lô;
3. Trả kết quả tạm cho bước merge;
4. Chỉ xác nhận phạm vi đầu vào khi partial và việc ghi/commit đã thỏa hợp đồng.

Nếu phép gộp là `count` hoặc `sum` tiền chính xác, partial của nhiều batch có thể hợp nhất mà không phụ thuộc cách chia:

```text
batchA(group) = (count=2, sum=250)
batchB(group) = (count=3, sum=300)

merged(group) = (count=5, sum=550)
```

**Trung bình** cần giữ `(sum,count)` và chia sau merge. Không lấy trung bình đơn giản của các trung bình từng lô nếu các lô có số bản ghi khác nhau. **Distinct chính xác** cần hợp tập ID hoặc cơ chế tương đương; cộng `distinctCount` của từng lô có thể đếm cùng một khách nhiều lần.

### 3.1. Vì sao batch thường hiệu quả?

- Giảm số task và số lần chuyển ngữ cảnh so với per-record.
- Tận dụng đọc/ghi theo trang, giảm round-trip tới sink.
- Cho phép partial aggregation giảm khối lượng shuffle.
- Có thể giới hạn RAM bằng **số batch đang in-flight × kích thước batch**.
- Phù hợp với nguồn log/poll, file chunk, micro-batch và phép chuẩn hóa vectorized.

### 3.2. Vấn đề của batch

- Batch quá lớn làm tăng **latency cuối** và cần nhiều RAM; batch quá nhỏ lại tăng overhead.
- Một bản ghi lỗi không nhất thiết có nghĩa phải loại cả batch: cần chính sách **partial success, quarantine hoặc atomic batch reject** rõ ràng.
- Không có nghĩa nhóm nghiệp vụ kết thúc tại ranh giới batch: cùng `GroupKey` có thể xuất hiện lại trong nhiều lô.
- Với dữ liệu lệch kích thước, batch “1000 bản ghi” có thể chứa 1000 payload vài KB hoặc một số payload nhiều MB; cần giới hạn **byte** ngoài count.
- Nếu partial được ghi xuống sink rồi crash trước checkpoint, retry có thể làm cộng cùng partial hai lần. Cần `batchId`/`runId`, nguồn offset và idempotent commit.

### 3.3. Lô song song và bất biến gộp

Một bộ tổng hợp phù hợp để chia/merge cần phép kết hợp tuân thủ điều kiện mà cách thực thi dựa vào:

```text
merge(merge(A,B),C) = merge(A,merge(B,C))
```

Đó là tính **kết hợp** (*associativity*). Phép cộng chính xác trên `BigDecimal` không cắt precision tùy tiện thỏa tính chất này. Ngược lại, làm tròn từng partial trước merge có thể cho tổng **khác** làm tròn cuối nhóm; `double` có sai số thứ tự cộng; phép cộng chuỗi thì không có tính giao hoán.

Khi không bảo đảm tính kết hợp hoặc thứ tự quan trọng, không được tùy tiện thay đổi thứ tự reduction để “song song hóa”. Một ví dụ khác là `min/max` có thể merge tốt trong luồng chỉ thêm, nhưng khi có correction rút cực trị, state cần hỗ trợ xóa hoặc tính lại.

## 4. Chia theo khóa: một chủ sở hữu logic cho trạng thái

Với các phép **stateful**, khóa đúng quan trọng hơn batch size:

| Phép xử lý | Khóa điều phối phù hợp | Vì sao? |
| --- | --- | --- |
| Dedup event theo tenant | `(tenantId,eventId)` | Các delivery cùng logical event cần gặp cùng state dedup |
| Latest revision của đơn | `(tenantId,orderId)` | Quyết định revision và rút/cộng đóng góp cũ |
| Enrichment bằng khách | `(tenantId,customerId)` hoặc lookup đồng bộ | Dữ liệu fact/dimension liên quan cùng khóa |
| Tổng doanh thu ngày/phân khúc | `(businessDay,tenantId,segment)` | Mọi partial của nhóm phải được hợp đúng |
| Sliding window | `(windowStart,tenantId,segment)` | Một event có thể thuộc nhiều cửa sổ |
| Phiên làm việc (*session*) | `(tenantId,userId)` | Các event cùng người có thể mở rộng/hợp session |

**Một pipeline có thể phải repartition hơn một lần.** Khóa dedup `(tenant,eventId)` không nhất thiết là khóa group `(date,tenant,segment)`. Giữ nguyên một partitioner cho mọi bước chỉ vì đỡ shuffle có thể làm sai state hoặc tạo điểm nghẽn.

### 4.1. Khái niệm key ownership

Đặt `worker = hash(key) mod P` với `P` là số partition/worker logic. Mọi event cùng khóa (theo cùng thuật toán hash, schema và cấu hình `P`) được đưa về cùng owner:

```text
Event E1 key=(2026-11-29,T1,VIP) --> lane 2
Event E3 key=(2026-11-29,T1,VIP) --> lane 2
Event E6 key=(2026-11-29,T1,VIP) --> lane 2

Event E2 key=(2026-11-29,T1,NEW) --> lane 0 (ví dụ minh họa)
```

Các số lane trong sơ đồ chỉ minh họa; mã Java dưới đây tính bằng hash thực tế. **Không được cam kết lane 2/0 là kết quả chính xác của một hệ hash khác.** Với hệ phân tán, cần quy định hash function và partition mapping ổn định; không tự dùng `Object.hashCode()` của một chương trình như giao thức định tuyến đa ngôn ngữ bền vững.

Nếu mỗi lane được một task sở hữu và duyệt `List<Event>` của lane tuần tự, map trạng thái **cục bộ theo lane** không cần nhiều thread cùng sửa. Khi có rescale/rebalance, phải **chuyển state và quyền sở hữu** nhất quán trước khi hai worker mới cùng cập nhật một khóa.

### 4.2. Keyed processing không tự tạo thứ tự từ hư không

Chỉ đưa hai event về cùng worker **không đủ** nếu producer có thể phát revision 2 trước revision 1, hoặc nhiều upstream worker chuyển dữ liệu theo thứ tự khác nhau. Cần thêm:

- Thứ tự trong partition nguồn, nếu broker cung cấp và key partitioning tương thích;
- `revision`/`sequenceNumber` và quy tắc xử lý đến lệch;
- Buffer reorder có giới hạn hoặc state chọn revision lớn nhất;
- Chính sách cho gaps, retry và conflict cùng revision.

Với bài toán chỉ cộng các `PAID` độc lập, order có thể ít quan trọng nếu đã dedup và các phép toán kết hợp đúng. Với **cập nhật trạng thái đơn hàng**, order và identity là phần bắt buộc của hợp đồng.

### 4.3. Hot key và độ lệch tải

Một khóa nhận **70% toàn bộ sự kiện** có thể khiến một lane bị quá tải dù các lane khác nhàn rỗi. Tăng số worker từ 4 lên 8 không tự làm một khóa được xử lý nhanh gấp đôi nếu hợp đồng yêu cầu một owner tuần tự cho khóa đó.

Với `count/sum` có tính kết hợp, có thể tách khóa nóng thành **subkey kỹ thuật** để partial aggregate và merge:

```text
T1/VIP --+--> (T1/VIP, shard0) --> partial count/sum --+
         +--> (T1/VIP, shard1) --> partial count/sum --+--> merge T1/VIP
         +--> (T1/VIP, shard2) --> partial count/sum --+
```

Điều này chỉ an toàn nếu mỗi logical event đóng góp đúng một lần, các partial được merge đúng, và mọi correction/retraction có thể tìm lại đóng góp cũ. **Không tự salt** chuỗi revision của một đơn khi cần thứ tự theo đơn. Nếu metric là distinct, không cộng distinct count từng shard; phải hợp tập hoặc dùng cấu trúc có quy tắc hợp nhất đúng.

## 5. Bảng chọn đơn vị chia theo tính chất phép toán

| Tầng pipeline | Theo bản ghi | Theo lô | Theo khóa |
| --- | --- | --- | --- |
| Parse, kiểm tra schema | Rất phù hợp | Phù hợp để giảm overhead | Thường chưa cần |
| Normalize timezone/currency có quy tắc cố định | Phù hợp nếu nguồn độc lập | Phù hợp | Chỉ cần khi có state theo key |
| Filter `PAID` sau validation | Phù hợp | Phù hợp | Không bắt buộc |
| Dedup theo `eventId` | Chỉ nếu có đồng bộ state an toàn | Lô cục bộ chưa dedup được xuyên batch | **Phù hợp** hoặc external dedup store |
| Theo dõi revision/order state | Không giao tùy ý cho nhiều writer | Cần đồng bộ xuyên lô | **Ưu tiên** key theo business entity |
| Join fact/dimension | Stateless lookup nếu snapshot bất biến | Hash/sort join theo partition/lô | Theo join key khi stateful/distributed |
| `count/sum` chính xác | Có thể map từng event vào partial | **Rất phù hợp** để partial merge | Phù hợp cho state nhóm |
| Average, variance | Cần accumulator đúng | Merge sufficient statistics | State theo group/window |
| Cửa sổ event time | Membership từng event độc lập | Partial theo batch, rồi merge | **WindowKey state** để chốt/cập nhật |
| Session join hoặc sequence pattern | Thường cần state | Chỉ batch khi có phạm vi chốt | **Cần state/ordering theo key** |
| Sink idempotent | Record output có khóa ổn định | Batch transaction/output version | Partition/order có thể quan trọng |

### 5.1. Chọn nhiều cấp cùng lúc

Một thiết kế thường hợp lý là **record-level normalization → bounded batches để amortize overhead → keyed state để đảm bảo đúng thứ tự/trạng thái → partial aggregation → global merge**. Không phải chọn một trong ba cho cả pipeline.

Điều cần cố định khi tối ưu:

1. **Logical identity** của event và business entity;
2. **Thứ tự cần bảo toàn** ở nơi có revision, session hoặc join temporal;
3. **Những phép toán có thể merge** và state cần giữ;
4. **Giới hạn RAM/in-flight** và ranh giới bền vững;
5. **Nội dung output và invariant** bất kể số worker hay batch size.

## 6. Bộ dữ liệu ví dụ và bất biến đối soát

Ta có một snapshot nhỏ gồm **15 lượt nhận** thanh toán từ hai tenant. Khách hàng được tra qua dimension bất biến, có khóa `(tenantId,customerId)` duy nhất. Trạng thái `PAID` đóng góp doanh thu; `CANCELLED` hợp lệ nhưng không nằm trong tổng. Số tiền là **VND nguyên không âm**. Ngày nghiệp vụ lấy theo `Asia/Ho_Chi_Minh` từ timestamp có offset.

| Lượt nhận | Sự kiện | Ngày VN | Tenant / segment | Amount VND | Xử lý |
| ---: | --- | --- | --- | ---: | --- |
| 1 | E1 | 29/11 | T1 / VIP | 100 | PAID |
| 2 | E2 | 29/11 | T1 / NEW | 200 | PAID |
| 3 | E3 | 29/11 | T1 / VIP | 50 | PAID |
| 4 | E4 | 29/11 | T2 / TRIAL | 300 | PAID |
| 5 | E5 | 29/11 | T1 / NEW | 500 | CANCELLED, hợp lệ nhưng excluded |
| 6 | E6 | 29/11 | T1 / VIP | 150 | PAID |
| 7 | E7 | **28/11** | T1 / NEW | 75 | PAID |
| 8 | E8 | 29/11 | T2 / TRIAL | 40 | PAID |
| 9 | E9 | 29/11 | T1 / NEW | 80 | PAID |
| 10 | E10 | 29/11 | T1 / VIP | 120 | PAID |
| 11 | E2 (gửi lại) | 29/11 | T1 / NEW | 200 | Duplicate cùng `Instant`, không cộng |
| 12 | E11 | 29/11 | T1 / VIP | -20 | Rejected: tiền âm |
| 13 | E1 (xung đột) | 29/11 | T1 / VIP | 101 | Rejected: cùng event key, amount khác |
| 14 | E14 | 29/11 | T2 / NEW | 25 | PAID |
| 15 | E15 | **28/11** | T1 / NEW | 25 | PAID |

Đầu vào đã chốt có:

```text
receivedDeliveries = 15
acceptedUnique = 12
duplicateDeliveries = 1
rejected = 2
includedPaid = 11
excludedCancelled = 1

15 = 12 + 1 + 2
12 = 11 + 1
```

Bảng kết quả nghiệp vụ đúng, bất kể cách chia:

| GroupKey `(businessDay,tenant,segment)` | Count | Sum (VND) |
| --- | ---: | ---: |
| 2026-11-28 / T1 / NEW | 2 | 100 |
| 2026-11-29 / T1 / NEW | 2 | 280 |
| 2026-11-29 / T1 / VIP | 4 | 420 |
| 2026-11-29 / T2 / NEW | 1 | 25 |
| 2026-11-29 / T2 / TRIAL | 2 | 340 |
| **Tổng** | **11** | **1.165** |

Mọi cách chia **theo bản ghi, lô hoặc khóa** đều phải ra đúng **5 nhóm**, **11 đóng góp**, **1.165 VND**, không sinh thêm tiền do nhiều thread/batch/partition. Việc chia khác nhau là **chiến lược thực thi**, không được đổi định nghĩa chỉ số.

## 7. Java 17: ba cách chia, cùng một kết quả

Ví dụ độc lập triển khai ba chiến lược trên **cùng một danh sách sự kiện đã chuẩn hóa và chống trùng**:

1. **Per-record:** mỗi `Event` được đưa vào một task `CompletableFuture` trả về **Contribution bất biến**. Thread gọi kết hợp kết quả, không có ghi `HashMap` chung từ worker.
2. **Per-batch:** chia danh sách thành các đoạn tối đa **3 sự kiện**, mỗi task tính một `Map<GroupKey,Stats>` riêng, sau đó merge các partial.
3. **Per-key:** định tuyến mọi `Event` có cùng `GroupKey` vào cùng một trong **3 lane**, mỗi lane được một task duyệt **tuần tự** và dùng map riêng. Cuối cùng hợp nhất kết quả các lane.

Chương trình còn có nhánh tham chiếu dùng `Collectors.groupingBy` trên tập hữu hạn để đối soát. Các phương án có thể thực thi song song trên một `ExecutorService` nhưng không dựa vào thứ tự hoàn tất của future để tính đúng.

**Giả định quan trọng:** tất cả record `PAID` được dùng để tổng hợp là **append-only logical events**, mỗi `eventId` chỉ đóng góp một lần. Đây **không phải** ví dụ xử lý sửa revision theo order. Với revision, cần đặt bước **keyed state theo `(tenantId,orderId)`** trước khi biến bản mới thành đóng góp doanh thu; không gán độc lập từng revision vào sum.

### 7.1. Mã nguồn

Lưu thành `WorkPartitioningDemo.java` khi thực hành trên Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class WorkPartitioningDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record CustomerKey(String tenantId, String customerId) {}
    record EventKey(String tenantId, String eventId) {}
    record Raw(String sourceRef, String tenantId, String eventId,
               String customerId, String status, String amountVnd,
               String eventTime) {}

    record GroupKey(LocalDate day, String tenantId, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int dayOrder = day.compareTo(other.day);
            if (dayOrder != 0) return dayOrder;
            int tenantOrder = tenantId.compareTo(other.tenantId);
            return tenantOrder != 0
                ? tenantOrder : segment.compareTo(other.segment);
        }
    }

    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, GroupKey group) {}

    record Contribution(GroupKey group, BigDecimal amountVnd) {}

    // Giá trị bất biến, merge không sửa đối tượng dùng chung.
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    record Audit(String sourceRef, String decision, String reason) {}
    record Prepared(List<Event> included, List<Audit> audit,
                    long accepted, long duplicate, long rejected,
                    long excluded) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static String required(String text, String code) {
        if (text == null || text.isBlank()) {
            throw new DataProblem(code);
        }
        return text.trim();
    }

    static Event normalize(
            Raw raw, Map<CustomerKey, String> segments) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant when;
        try {
            when = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        String segment = segments.get(
            new CustomerKey(tenant, customer));
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }

        GroupKey group = new GroupKey(
            when.atZone(BUSINESS_ZONE).toLocalDate(),
            tenant, segment
        );
        return new Event(new EventKey(tenant, id),
                         status, amount, when, group);
    }

    static Prepared prepare(
            List<Raw> received,
            Map<CustomerKey, String> segments) {
        Map<EventKey, Event> uniqueById = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();

        for (Raw raw : received) {
            Event event;
            try {
                event = normalize(raw, segments);
            } catch (DataProblem ex) {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED", ex.getMessage()));
                continue;
            }

            Event previous =
                uniqueById.putIfAbsent(event.key(), event);
            if (previous == null) {
                audit.add(new Audit(
                    raw.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Audit(
                    raw.sourceRef(), "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED",
                    "CONFLICTING_EVENT_ID"));
            }
        }

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicate = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();

        List<Event> included = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();
        long excluded = uniqueById.size() - included.size();
        return new Prepared(included, audit, accepted,
                            duplicate, rejected, excluded);
    }

    // 1. Per-record: task chỉ trả một contribution bất biến.
    // Không có worker nào được sửa map kết quả dùng chung.
    static Map<GroupKey, Stats> byRecord(
            List<Event> events, Executor pool) {
        List<CompletableFuture<Contribution>> futures =
            events.stream()
                .map(e -> CompletableFuture.supplyAsync(
                    () -> new Contribution(
                        e.group(), e.amountVnd()), pool))
                .toList();

        return futures.stream()
            .map(CompletableFuture::join)
            .collect(Collectors.groupingBy(
                Contribution::group,
                TreeMap::new,
                Collectors.reducing(
                    Stats.zero(),
                    c -> new Stats(1, c.amountVnd()),
                    Stats::plus
                )
            ));
    }

    // Local map chỉ thuộc sở hữu task đang xử lý batch/lane đó.
    static Map<GroupKey, Stats> aggregateLocal(
            List<Event> events) {
        Map<GroupKey, Stats> result = new HashMap<>();
        for (Event e : events) {
            result.merge(
                e.group(),
                new Stats(1, e.amountVnd()),
                Stats::plus
            );
        }
        return result;
    }

    // Chỉ thread tổng hợp kết quả futures mới sửa map merged.
    static Map<GroupKey, Stats> mergePartials(
            List<CompletableFuture<Map<GroupKey, Stats>>> futures) {
        Map<GroupKey, Stats> merged = new TreeMap<>();
        for (CompletableFuture<Map<GroupKey, Stats>> future : futures) {
            Map<GroupKey, Stats> partial = future.join();
            partial.forEach((key, stat) ->
                merged.merge(key, stat, Stats::plus));
        }
        return merged;
    }

    // 2. Per-batch: chia đoạn liên tiếp, mỗi đoạn có một map riêng.
    static Map<GroupKey, Stats> byBatch(
            List<Event> events, int batchSize, Executor pool) {
        if (batchSize < 1) {
            throw new IllegalArgumentException("INVALID_BATCH_SIZE");
        }
        List<CompletableFuture<Map<GroupKey, Stats>>> tasks =
            new ArrayList<>();
        for (int from = 0; from < events.size(); from += batchSize) {
            int to = Math.min(events.size(), from + batchSize);
            List<Event> batch = events.subList(from, to);
            tasks.add(CompletableFuture.supplyAsync(
                () -> aggregateLocal(batch), pool));
        }
        return mergePartials(tasks);
    }

    // 3. Per-key: tất cả event cùng GroupKey đi cùng lane.
    // Duyệt từng lane theo thứ tự list; state không bị nhiều writer sửa.
    static Map<GroupKey, Stats> byKey(
            List<Event> events, int laneCount, Executor pool) {
        if (laneCount < 1) {
            throw new IllegalArgumentException("INVALID_LANE_COUNT");
        }
        List<List<Event>> lanes = new ArrayList<>();
        for (int i = 0; i < laneCount; i++) {
            lanes.add(new ArrayList<>());
        }
        for (Event e : events) {
            int owner = Math.floorMod(
                e.group().hashCode(), laneCount);
            lanes.get(owner).add(e);
        }

        List<CompletableFuture<Map<GroupKey, Stats>>> tasks =
            new ArrayList<>();
        for (List<Event> lane : lanes) {
            tasks.add(CompletableFuture.supplyAsync(
                () -> aggregateLocal(lane), pool));
        }
        return mergePartials(tasks);
    }

    // Reference trên tập demo nhỏ: gom tuần tự, không đọc state worker.
    static Map<GroupKey, Stats> recompute(List<Event> events) {
        return events.stream()
            .collect(Collectors.groupingBy(
                Event::group,
                TreeMap::new,
                Collectors.reducing(
                    Stats.zero(),
                    e -> new Stats(1, e.amountVnd()),
                    Stats::plus
                )
            ));
    }

    static void assertSame(
            Map<GroupKey, Stats> actual,
            Map<GroupKey, Stats> expected) {
        Set<GroupKey> keys = new TreeSet<>();
        keys.addAll(actual.keySet());
        keys.addAll(expected.keySet());
        for (GroupKey key : keys) {
            Stats a = actual.get(key);
            Stats b = expected.get(key);
            if (a == null || b == null || a.count() != b.count()
                    || a.sum().compareTo(b.sum()) != 0) {
                throw new IllegalStateException(
                    "GROUP_MISMATCH: " + key);
            }
        }
    }

    static long count(Map<GroupKey, Stats> data) {
        return data.values().stream()
            .mapToLong(Stats::count).sum();
    }
    static BigDecimal sum(Map<GroupKey, Stats> data) {
        return data.values().stream()
            .map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void report(String mode, Map<GroupKey, Stats> groups) {
        System.out.printf(
            "%s groups=%d count=%d sum=%s%n",
            mode, groups.size(), count(groups),
            sum(groups).toPlainString());
    }

    static Raw raw(String source, String tenant, String id,
                   String customer, String status, String amount,
                   String eventTime) {
        return new Raw(source, tenant, id, customer,
                       status, amount, eventTime);
    }

    public static void main(String[] args) throws InterruptedException {
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C3"), "NEW",
            new CustomerKey("T2", "C1"), "TRIAL",
            new CustomerKey("T2", "C2"), "NEW"
        );

        List<Raw> received = List.of(
            raw("orders#1", "T1", "E1", "C1", "PAID", "100",
                "2026-11-28T17:05:00Z"),
            raw("orders#2", "T1", "E2", "C2", "PAID", "200",
                "2026-11-29T00:10:00+07:00"),
            raw("orders#3", "T1", "E3", "C1", "PAID", "50",
                "2026-11-29T00:15:00+07:00"),
            raw("orders#4", "T2", "E4", "C1", "PAID", "300",
                "2026-11-29T00:20:00+07:00"),
            raw("orders#5", "T1", "E5", "C2", "CANCELLED", "500",
                "2026-11-29T00:25:00+07:00"),
            raw("orders#6", "T1", "E6", "C1", "PAID", "150",
                "2026-11-29T00:30:00+07:00"),
            raw("orders#7", "T1", "E7", "C3", "PAID", "75",
                "2026-11-28T16:30:00Z"),
            raw("orders#8", "T2", "E8", "C1", "PAID", "40",
                "2026-11-29T00:40:00+07:00"),
            raw("orders#9", "T1", "E9", "C2", "PAID", "80",
                "2026-11-29T00:45:00+07:00"),
            raw("orders#10", "T1", "E10", "C1", "PAID", "120",
                "2026-11-29T00:50:00+07:00"),
            // Cùng eventId/tenant, cùng Instant nhưng biểu diễn khác.
            raw("orders#11", "T1", "E2", "C2", " paid ", "200",
                "2026-11-28T17:10:00Z"),
            raw("orders#12", "T1", "E11", "C1", "PAID", "-20",
                "2026-11-29T00:55:00+07:00"),
            raw("orders#13", "T1", "E1", "C1", "PAID", "101",
                "2026-11-28T17:05:00Z"),
            raw("orders#14", "T2", "E14", "C2", "PAID", "25",
                "2026-11-29T01:00:00+07:00"),
            raw("orders#15", "T1", "E15", "C3", "PAID", "25",
                "2026-11-28T23:40:00+07:00")
        );

        Prepared prepared = prepare(received, segments);
        List<Event> events = prepared.included();
        if (received.size() != prepared.audit().size()
                || received.size() != prepared.accepted()
                    + prepared.duplicate() + prepared.rejected()
                || prepared.accepted() !=
                    events.size() + prepared.excluded()
                || received.size() != 15
                || prepared.accepted() != 12
                || prepared.duplicate() != 1
                || prepared.rejected() != 2
                || events.size() != 11
                || prepared.excluded() != 1) {
            throw new IllegalStateException("INPUT_RECONCILIATION_FAILED");
        }

        Map<GroupKey, Stats> reference = recompute(events);

        ExecutorService pool = Executors.newFixedThreadPool(3);
        Map<GroupKey, Stats> perRecord;
        Map<GroupKey, Stats> perBatch;
        Map<GroupKey, Stats> perKey;
        try {
            perRecord = byRecord(events, pool);
            perBatch = byBatch(events, 3, pool);
            perKey = byKey(events, 3, pool);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                throw new IllegalStateException("POOL_TERMINATION_TIMEOUT");
            }
        }

        assertSame(perRecord, reference);
        assertSame(perBatch, reference);
        assertSame(perKey, reference);
        if (reference.size() != 5 || count(reference) != 11
                || sum(reference).compareTo(
                       new BigDecimal("1165")) != 0) {
            throw new IllegalStateException("TOTALS_NOT_PRESERVED");
        }

        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d%n",
            received.size(), prepared.accepted(),
            prepared.duplicate(), prepared.rejected(),
            events.size(), prepared.excluded());
        report("RECORD", perRecord);
        report("BATCH", perBatch);
        report("KEY", perKey);
        reference.forEach((key, value) ->
            System.out.printf("%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(), key.segment(),
                value.count(), value.sum().toPlainString()));
        System.out.println("RECONCILIATION=PASS");
    }
}
```

### 7.2. Kết quả dự kiến

Biên dịch/chạy khi thực hành Java 17:

```text
javac WorkPartitioningDemo.java
java WorkPartitioningDemo
```

```text
received=15 accepted=12 duplicate=1 rejected=2 included=11 excluded=1
RECORD groups=5 count=11 sum=1165
BATCH groups=5 count=11 sum=1165
KEY groups=5 count=11 sum=1165
2026-11-28 | T1 | NEW | count=2 sum=100 VND
2026-11-29 | T1 | NEW | count=2 sum=280 VND
2026-11-29 | T1 | VIP | count=4 sum=420 VND
2026-11-29 | T2 | NEW | count=1 sum=25 VND
2026-11-29 | T2 | TRIAL | count=2 sum=340 VND
RECONCILIATION=PASS
```

**Diễn giải:** 15 delivery có 12 event hợp lệ duy nhất, một bản ghi gửi lại E2 và hai bản bị từ chối (số tiền âm, xung đột E1). Trong 12 event hợp lệ, một `CANCELLED` không tính vào doanh thu. Ba chiến lược cùng giữ **11 logical PAID** và sinh đúng **5 nhóm / 1.165 VND**. E7 và E15 có event time thuộc **28/11 ở Việt Nam** dù chạy cùng snapshot ngày 29; bước phân nhóm phải dùng `eventTime`, không dùng lúc worker xử lý.

### 7.3. Điều chương trình chứng minh và điều nó chưa chứng minh

**Đã minh họa về logic:**

- Per-record task tạo output **bất biến**, không ghi map dùng chung.
- Per-batch mỗi task có map **cục bộ**, kết quả merge theo khóa.
- Per-key đưa **cùng GroupKey** đến cùng lane và duyệt lane **tuần tự**.
- `CompletableFuture::join` chỉ lấy kết quả đã hoàn thành; không phụ thuộc thứ tự task chạy xong vì phép cộng `Stats` có tính kết hợp và giao hoán cho dữ liệu mẫu.
- Ba map cùng được đối chiếu với `recompute` qua **hợp khóa**, không chỉ tổng toàn cục.

**Chưa có bảo đảm sản xuất:**

- Cả `List` nguồn, `List<Future>`, batch sublist, lane list, reference map và kết quả đều nằm trong RAM. Nếu phát một task cho mỗi event vô hạn, sẽ tăng số future không kiểm soát. Production cần **bounded in-flight**, đọc theo dòng/chunk và state backend.
- `ExecutorService` chỉ quản lý CPU/thread; không có kết nối thật tới broker, database, webhook hay giao thức checkpoint/offset. `RECONCILIATION=PASS` là đối soát **một lần chạy demo**, không bảo đảm exactly-once effect qua crash.
- Phần dedup được thực hiện **tuần tự trong RAM trước khi chia việc**. Production có thể xử lý validation song song trước, nhưng bước chống trùng/revision phải có state được đồng bộ hoặc phân vùng theo **định danh nghiệp vụ**, không coi `GroupKey` đủ thay thế `EventKey`.
- Ví dụ dùng `GroupKey.hashCode()` để chia lane cục bộ. Một hệ thật phải chọn partitioner và mapping ổn định, có version, state migration và ownership protocol khi thay đổi số partition/worker.
- Không có lỗi thời gian chạy được tiêm vào giữa task; khi `CompletableFuture` hoàn tất lỗi, `join()` ném ngoại lệ dạng completion, và cần chiến lược retry/quarantine/rollback phù hợp.
- Việc so với `recompute` trong cùng chương trình giúp phát hiện sai khác giữa cách thực thi nhưng **không thay thế golden dataset/đối chiếu độc lập**: lỗi chung ở `normalize` hoặc định nghĩa doanh thu có thể khiến cả bốn nhánh cùng sai.

## 8. Race condition, shared state và thiết kế accumulator

Khi nhiều task cùng chạm vào một trạng thái, tính đúng phụ thuộc **quy tắc ownership và tính nguyên tử của phép cập nhật**, không chỉ tên collection.

### 8.1. Ba mức cách ly trạng thái

| Kiểu trạng thái | Ví dụ | Chiến lược |
| --- | --- | --- |
| **Không có state dùng chung** | Parse/normalize bản ghi thành object bất biến | Task độc lập; thu kết quả có kiểm soát |
| **State cục bộ theo task/batch** | `HashMap<GroupKey,Stats>` trong một task | Partial aggregation rồi merge trên thread/step khác |
| **State theo khóa có owner** | `latestOrder`, `windowStats` | Repartition theo key, một writer logic, checkpoint |
| **State đồng thời được đồng bộ** | `ConcurrentHashMap.merge`, atomic accumulator | Chỉ khi update, thứ tự và failure semantics tương thích |
| **State có transaction** | Ledger, sink, checkpoint | Phối hợp commit/version để bảo vệ hiệu ứng bền vững |

Một `ConcurrentHashMap` cho phép truy cập đồng thời, nhưng:

- Một chuỗi hành động `get→kiểm tra→put` **không tự atomic**.
- Gộp theo một key có thể đồng bộ nội bộ nhưng hàm merge phải **thuần, ngắn, không side effect** và không trông đợi chạy đúng một lần trong mọi tình huống retry.
- Với state liên quan **hai khóa nhóm** (rút đóng góp cũ ở nhóm A, cộng vào nhóm B), atomic update của **một khóa** chưa đủ bảo đảm hai nhóm chuyển trạng thái cùng nhau.
- `LongAdder` hữu ích cho một số metric concurrent nhưng không tự cung cấp snapshot nhất quán với những field khác như `sumAmount`, `revision` và `checkpoint`.

Do đó, khi cập nhật phiên bản đơn hoặc join cần nhiều thay đổi liên quan, hãy chọn **keyed owner + state transaction/checkpoint** hoặc cơ chế lưu trữ hỗ trợ transaction rõ ràng, thay vì thêm synchronized rải rác mà không xác định ranh giới atomic.

### 8.2. Đừng dựa vào `forEach` song song có side effect

```java
// Vấn đề: ArrayList không thread-safe cho việc add đồng thời.
List<String> errors = new ArrayList<>();
records.parallelStream().forEach(record -> {
    if (!valid(record)) {
        errors.add(record.id());  // Có thể race, mất dữ liệu hoặc hỏng state.
    }
});
```

Một lựa chọn an toàn hơn là **biến kết quả validation thành dữ liệu** rồi collect:

```java
// Ví dụ ý tưởng: ValidationResult là immutable record.
List<ValidationResult> decisions = records.parallelStream()
    .map(this::validate)
    .toList();

List<ValidationResult> rejected = decisions.stream()
    .filter(result -> !result.valid())
    .toList();
```

Trong workload lớn, `toList()` cũng giữ toàn bộ kết quả trong RAM; cần phân đoạn/buffer bounded và đường lưu audit bền vững. **Thread-safe không đồng nghĩa memory-bounded**.

### 8.3. Thứ tự của collector và số học

Các phép cộng số nguyên/`BigDecimal` exact và việc merge `(count,sum)` tương đối thuận lợi cho parallel reduction. Nhưng:

- Với `double`, thứ tự cộng khác nhau có thể làm sai số dấu phẩy động khác nhau.
- Với phí phải **làm tròn theo nhóm**, không round từng partial rồi cộng; giữ exact sum và round ở điểm chốt.
- Với phép nối chuỗi, “chọn bản mới nhất”, first/last, hoặc cập nhật trạng thái theo chuỗi sự kiện, **thứ tự thường ảnh hưởng nghĩa**.
- Với `Collectors.toMap(...)` có trùng khóa, phải chọn merge function đúng hợp đồng, không để mặc định ném lỗi hoặc chọn “bản nào đến cuối” nếu dữ liệu cần revision.

`Collectors.groupingByConcurrent` có thể giúp một số bài toán group song song, nhưng không bảo đảm encounter order như nhu cầu của một thuật toán theo sequence, và chi phí tranh chấp/hot key có thể làm chậm hơn. Chỉ dùng khi các ràng buộc collector và ngữ nghĩa dữ liệu cho phép.

## 9. Giới hạn in-flight, backpressure và chọn kích thước lô

**Số task được tạo**, **số task đang chạy**, **số bản ghi/batch đang chờ**, **dung lượng state** và **số yêu cầu sink chưa được xác nhận** là các đại lượng khác nhau. `Executors.newFixedThreadPool(4)` chỉ giới hạn **số thread chạy cùng lúc**; queue nội bộ mặc định của fixed thread pool có thể tiếp tục nhận task không giới hạn theo cấu hình, gây tăng RAM nếu producer nộp nhanh hơn consumer.

### 9.1. Định lượng backlog

Nếu nguồn gửi `λ=12.000 sự kiện/giây`, hệ xử lý ổn định ở `μ=9.000 sự kiện/giây`, backlog có thể tăng khoảng:

```text
growthRate ≈ max(0, λ - μ) = 3.000 event/s
after 60 seconds ≈ 180.000 event chưa xử lý
```

Ngay cả khi giới hạn executor ở 8 thread, nếu mỗi task chứa một event, 180.000 task chờ có thể tiêu tốn rất nhiều heap và GC. Nếu mỗi event trung bình 500 byte (giả định đơn giản đã tính phần lưu đối tượng), lượng dữ liệu chờ riêng có thể tương đương khoảng **90 MB**, chưa tính future, queue node, serialization, state và headroom.

### 9.2. Giới hạn cần có

| Hạn mức | Chức năng |
| --- | --- |
| `maxConcurrentTasks` | Giới hạn số worker/task đang thực thi |
| `maxQueuedTasks` | Không cho executor giữ vô hạn đơn vị công việc |
| `maxInFlightRecords` | Giới hạn tổng event đã nhận nhưng chưa được xử lý/xác nhận |
| `maxInFlightBytes` | Chặn trường hợp payload lớn dù số bản ghi ít |
| `batchMaxRecords / batchMaxBytes` | Giới hạn kích thước mỗi chunk |
| `batchMaxWait` | Tránh chờ lô đủ lớn khi lưu lượng thấp |
| `stateKeys / stateBytes` | Bound trạng thái theo khóa, join và cửa sổ |
| `maxRetryAttempts / retryAge` | Ngăn retry vô hạn tiêu tốn mọi worker |

Một kiến trúc phù hợp thường là **bounded queue + tín hiệu backpressure đến nguồn có khả năng giữ backlog**, hoặc durable inbox/log rồi consumer chủ động điều tiết. Queue đầy phải đưa ra lựa chọn **chờ có thời hạn, giảm tốc, retry theo hợp đồng, hoặc lưu bền vững**, không được im lặng làm mất giao dịch.

Đặc biệt, `ThreadPoolExecutor.CallerRunsPolicy` có thể khiến thread nộp task trực tiếp chạy công việc, giảm tốc producer trong một số trường hợp, nhưng **không là giải pháp toàn diện**: phải kiểm tra hành vi khi executor shutdown, timeout, lỗi nhiệm vụ và ranh giới ACK. Không xem việc chỉ thay rejected-execution policy là bằng chứng “không mất sự kiện”.

### 9.3. Batch size không có con số tối ưu cố định

Chọn `batchSize` theo:

- Overhead tạo task và giao tiếp với source/sink;
- Phân bố kích thước bản ghi, tỷ lệ lỗi và chi phí mỗi event;
- Latency mục tiêu, cả p95/p99 thay vì chỉ throughput;
- RAM và số batch đồng thời;
- Khả năng rollback/retry một batch;
- Đặc điểm hot key và việc batch có hỗ trợ partial aggregate trước shuffle không.

Một mô hình định hướng:

```text
batchMemory ≈ sum(payloadAndObjectBytes)
              + partialStateBytes + temporaryBuffers

inFlightMemory ≈ concurrentBatches × batchMemory
                 + queueBytes + stateCache + headroom
```

Không chia lô theo `subList` trên một `List` khổng lồ rồi coi đã tiết kiệm RAM; `subList` là view lên danh sách gốc. Ví dụ Java ở mục 7 **cố ý dùng List nhỏ**; production nên đọc theo chunk từ nguồn bền vững và giải phóng/commit từng chunk đúng thứ tự.

## 10. Khi dữ liệu có correction và thứ tự theo khóa

Giả sử một đơn `T1/O9` tạo ra ba thay đổi:

| Revision | Trạng thái | Tiền VND | Đóng góp hiện hành |
| ---: | --- | ---: | --- |
| 1 | PAID | 100 | 100 |
| 2 | PAID | 150 | Rút 100, cộng 150 |
| 3 | CANCELLED | 150 | Rút 150, đóng góp cuối 0 |

Nếu chia tùy ý ba revision vào ba worker rồi cộng tiền từ cả ba lần nhận, tổng có thể thành **400 VND** dù đơn cuối đã bị hủy. Cũng không được dedup tất cả revision theo `orderId` như sự kiện trùng: revision là **thay đổi hợp lệ**, không phải bản giao trùng.

### 10.1. Hai tầng khóa

Một thiết kế thường cần:

```text
Changelog (tenantId, orderId, revision)
    -> route theo (tenantId, orderId)
    -> kiểm tra revision, chọn latest state
    -> retract old contribution, add new contribution
    -> route delta theo (businessDay, tenantId, segment)
    -> aggregate group/window
```

State theo `(tenantId,orderId)` có thể chứa:

```text
lastAcceptedRevision
currentStatus / currentAmount / currentGroupKey
lastAppliedSourcePosition
sourceRef / ruleVersion
```

Các chuyển trạng thái liên quan cần **checkpoint/transaction hoặc giao thức idempotent nhất quán**. Nếu source bảo đảm thứ tự theo order, single-key owner giúp đơn giản hóa; nếu không, thêm buffer/revision conflict policy và giới hạn dữ liệu chờ.

### 10.2. Chuyển nhóm không phải cộng delta một chỗ

Đơn `O9` đổi `businessDay` từ 28/11 sang 29/11, cùng 150 VND:

```text
old group: (2026-11-28,T1,VIP) -> count -1, sum -150
new group: (2026-11-29,T1,VIP) -> count +1, sum +150
```

Nếu worker owner order phát hai update nhưng sink chỉ nhận một, có thể xuất hiện lỗi đối soát **thiếu ở nhóm cũ hoặc thừa ở nhóm mới**. Cần xác định hiệu ứng chung bằng transaction, changelog bền vững và cơ chế xử lý lại an toàn.

### 10.3. Cửa sổ trượt có chồng lấn

Một logical event có thể thuộc nhiều cửa sổ event-time, ví dụ `W=10 phút, slide=5 phút`. Khi route theo `WindowKey`:

```text
E1 lúc 10:07 -> window [10:00,10:10) + window [10:05,10:15)
```

Đây là **hai đóng góp có chủ đích**, khác với duplicate delivery. Khi đối soát phải so `sum(window.count)` với **số membership hợp lệ**, không đơn giản với số event duy nhất. Nếu có correction đổi timestamp, rút sự kiện khỏi **toàn bộ cửa sổ cũ**, rồi thêm vào những cửa sổ mới. Khi state window đã dọn, cần quy tắc late correction/backfill.

## 11. Batch, streaming và phân tán: khác ranh giới công việc

### 11.1. Batch hữu hạn

Batch có một input snapshot và điểm kết thúc. Có thể:

- Tách file thành chunk theo số byte/dòng và xử lý parse song song;
- Sort hoặc partition theo `GroupKey`, tính partial rồi merge;
- Chạy các pipeline con theo tenant khi không có join xuyên tenant;
- Chốt kết quả cuối sau khi xác nhận **mọi chunk** trong phạm vi nguồn đã xử lý;
- Chạy full recompute từ cùng snapshot để đối soát với incremental output.

Nếu batch thất bại giữa chừng, cần phân biệt **partial đã commit** và kết quả tạm. Chạy lại không được cộng cả output của attempt cũ và attempt mới. Khi dữ liệu lớn hơn RAM, nên dùng external sort, spill, state store hoặc engine có phân phối thay vì `collect(toList())` toàn bộ file.

### 11.2. Streaming liên tục

Stream không có kết thúc tự nhiên, nên cần:

- **Consumer progress:** partition/offset hoặc cursor, giới hạn tốc độ nhận;
- **Keyed state:** đúng business key và window key ở đúng owner;
- **Event time và watermark:** quyết định window membership/chốt kết quả dù dữ liệu đến muộn;
- **Bounded queues và state retention:** chống OOM, không bỏ dữ liệu tài chính khi quá tải;
- **Checkpoint + sink commit:** phục hồi state và tiến độ nguồn nhất quán;
- **Output semantics:** upsert theo khóa/version hoặc delta, không tự cộng snapshot cập nhật vào tổng cũ;
- **Side output/quarantine:** phân biệt bản lỗi hợp đồng với retry do hạ tầng.

Một micro-batch gồm offsets `[100,200)` có thể đóng góp vào nhiều cửa sổ, và một cửa sổ có thể nhận sự kiện từ nhiều micro-batch. **Ranh giới batch không mặc nhiên là ranh giới cửa sổ hoặc ranh giới hoàn tất một GroupKey.**

### 11.3. Phân tán, shuffle và ownership

Trong cluster, hash partition theo `customerId` ở bước join không tự đúng cho aggregate theo `(businessDay,segment)`. Thường cần **shuffle/repartition** giữa các bước.

| Giai đoạn | Partition phù hợp | Cần kiểm tra |
| --- | --- | --- |
| Source log | Topic partition theo key nguồn | Thứ tự nào được broker bảo đảm? |
| Dedup/revision | Business event/order key | Delivery trùng/cũ/xung đột có cùng owner? |
| Join tham chiếu | Join key hoặc broadcast dimension | Bội số join, snapshot version, tham chiếu đến chậm |
| Aggregate | Group/window key | Partial merge, skew/hot key, không nhân đóng góp |
| Sink | Output key/version | Idempotent write, transaction, commit tiến độ |

Khi tăng số worker hoặc đổi số partition, phép `hash(key) mod P` có thể chuyển **rất nhiều khóa sang owner mới**. Không được vận hành hai owner đều tưởng mình là chủ chính thức. Cần checkpoint, state migration, fencing/version và nhất quán nguồn–state–sink theo khả năng engine.

Nếu một worker xử lý keys A và B, worker khác xử lý C, **không được kết luận** “thiếu reference” hoặc “không có event muộn” chỉ từ dữ liệu cục bộ khi các bản liên quan có thể ở partition khác.

## 12. Lỗi, retry và checkpoint: nơi chia việc dễ gây sai

Một tình huống với batch/lane:

```text
1. Worker-1 xử lý 100 sự kiện, tính partial P1.
2. Worker-1 ghi P1 vào output staging.
3. Worker crash trước khi chốt tiến độ nguồn.
4. Scheduler chạy lại cùng phạm vi và sinh P2.
5. Nếu merge cả P1 và P2, doanh thu bị nhân đôi.
```

Để tránh:

1. Gắn **`sourceSnapshot` / `partition` / `[startOffset,endOffset)` / `runId` / `attemptId`** cho partial.
2. Chỉ tính **partial của attempt được commit** theo giao thức được định nghĩa.
3. Lưu **state checkpoint và tiến độ nguồn** nhất quán; không commit offset sớm hơn hiệu ứng bền vững.
4. Sink dùng **idempotent upsert hoặc transaction** theo khóa output/version; khi retry không phát sinh khoản cộng mới ngoài hợp đồng.
5. Khi một task lỗi do bản ghi không hợp lệ, ghi **sourceRef + reason code** vào tuyến cách ly bền, tránh retry vô hạn một bản dữ liệu luôn sai.
6. Khi sink, broker, state backend hoặc mạng lỗi, **retry/dừng theo chính sách hạ tầng**; không chuyển lỗi kỹ thuật thành `INVALID_DATA`.

**Exactly-once effect** không đồng nghĩa message chỉ được truyền một lần. Một broker có thể phát lại, một task có thể chạy hai attempt; mục tiêu là **hiệu ứng cuối có đúng một đóng góp logic** với trạng thái được lưu bền vững.

### 12.1. Một lỗi giữa hai nhóm khác nhau

Khi áp correction từ nhóm A sang B, có thể cần hai cập nhật:

```text
A -= oldContribution
B += newContribution
```

Nếu task A thành công và task B thất bại, report tạm bị thiếu; nếu task B retry hai lần, B bị thừa. Để giữ tính đúng, cần **transaction trên hai nhóm**, hoặc một **changelog delta bền vững có event/version ID** mà mỗi consumer áp idempotent; khi kết quả chưa nhất quán, tránh công bố là cuối cùng.

### 12.2. Thứ tự giữa checkpoint và publication

Một thứ tự khái niệm:

```text
Poll/receive data -> validate -> update state
    -> durable state/output checkpoint or transaction
    -> commit source progress
    -> expose output as committed
```

Thứ tự và cơ chế thực tế phụ thuộc engine/sink. Không phải chỉ di chuyển dòng `commit()` xuống cuối một phương thức Java là giải quyết được tính nguyên tử khi crash giữa các hệ thống.

## 13. Đo hiệu quả trước khi tăng concurrency

Chọn per-record, batch hay keyed partitioning bằng **số liệu thực**, không chỉ lý thuyết.

### 13.1. Metric nên quan sát

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `input_records_per_second` | Nguồn đang tạo bao nhiêu dữ liệu? |
| `completed_tasks_per_second` | Số task hoàn tất có theo kịp nguồn? |
| `records_per_task`, `task_queue_depth` | Task có quá nhỏ/quá nhiều không? |
| `inflight_records`, `inflight_bytes` | Bộ nhớ chờ có gần giới hạn không? |
| `batch_size_p50/p99`, `batch_processing_latency` | Batch quá lớn gây tail latency? |
| `worker_utilization`, `cpu_usage`, `gc_pause` | Tăng thread còn có ích hay chỉ tăng tranh chấp? |
| `active_keys`, `state_bytes` | Key state có tăng vượt ngân sách không? |
| `top_key_share`, `partition_skew_ratio` | Có hot key gây nghẽn không? |
| `source_lag`, `watermark_lag` | Chậm ở đầu nhận hay chậm event-time progress? |
| `checkpoint_duration`, `checkpoint_failures` | Rescale/restart còn phục hồi được không? |
| `duplicate_delivery_count`, `retry_count` | Tăng concurrency có làm duplicate nhiều hơn không? |
| `rejected_by_reason`, `quarantine_write_failures` | Bản lỗi được xử lý đầy đủ và bền vững không? |
| `reconciliation_diff_count/sum` | Số liệu phân tán có khớp nguồn/tham chiếu không? |

### 13.2. Benchmark theo ít khóa, nhiều khóa và hot key

| Workload | Cách chia đáng cân nhắc | Điều phải đo |
| --- | --- | --- |
| 1 triệu record độc lập, parse CPU-bound | Per-batch hoặc record worker pool | Task overhead, CPU saturation, allocation |
| Nhiều record nhỏ, sink hỗ trợ bulk write | Batch có size/time limit | Throughput, p99 latency, timeout/retry |
| 1 triệu event, chỉ 10 group keys | Keyed/partial aggregate | Hot key CPU, contention, shuffle bytes |
| 1 triệu event, gần 1 triệu keys | Partition/external state | RAM/state bytes, skew, checkpoint |
| Một tenant chiếm 80% | Hot-key partial/salting nếu đúng ngữ nghĩa | Lag của partition nóng, khả năng merge |
| Revision đến lệch | Keyed state theo order + version | Stale/conflict policy, correctness |
| Sliding window W/S lớn | Pane/partial/window keyed | Membership fan-out, update rate, late corrections |
| Nhiều event có payload p99 rất lớn | Batch theo byte + bounded queue | Peak RSS, OOM và thời gian parse |

**Chỉ tăng số thread không làm throughput tăng vô hạn.** Với CPU-bound, số lõi và chi phí phối hợp là giới hạn; với I/O-bound, latency nguồn/sink, connection pool và quota thường quan trọng hơn. Các thuật toán `parallelStream`, executor pool, keyed stream runtime và virtual-thread server phục vụ nhu cầu khác nhau; không đồng nhất chúng thành một loại “song song”.

### 13.3. Đối soát là điều kiện để tối ưu được đưa vào vận hành

Khi thay `batchSize`, `workerCount` hoặc partitioner, chạy cùng dataset nguồn đã chốt và so:

```text
received = acceptedUnique + duplicate + rejected
acceptedUnique = included + excluded

sum(group.count) = included
sum(group.sum) = sum(amount của included logical events)

for each groupKey in union(baseline.keys, candidate.keys):
    baseline.count == candidate.count
    baseline.sum   == candidate.sum
```

Với correction/revision, cần thêm so sánh **latest entity state** và toàn bộ retraction; với window chồng lấn, `sum(group.count)` là **số membership hợp lệ**, không nhất thiết bằng số event. Chỉ so một tổng tiền toàn cục có thể bỏ sót sai lệch `+100` ở nhóm này và `-100` ở nhóm khác.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Tạo một `Future` cho mỗi event vô hạn | Queue/future object tăng, OOM | Bounded in-flight, chunk hoặc streaming stage |
| Dùng `parallelStream().forEach` ghi `HashMap` chung | Race, mất cập nhật | Immutable result, collector/partial hoặc keyed owner |
| Nghĩ `ConcurrentHashMap` làm mọi logic atomic | `get→put` và cập nhật nhiều khóa vẫn không atomic | `merge/compute` đúng hợp đồng hoặc transaction |
| Dedup riêng trong từng batch không có state chung | Duplicate ở lô khác vẫn được tính | Dedup theo event key bền vững/xuyên batch |
| Chia sửa revision của cùng order vào nhiều worker | Có thể ghi đè lùi hoặc double count | Keyed state theo order, kiểm tra revision |
| Cộng các partial `average` trực tiếp | Sai trọng số | Merge `(sum,count)` |
| Cộng distinct count theo shard | Đếm một khách nhiều lần | Hợp ID/merge sketch đúng hợp đồng |
| Batch quá lớn, không có ngưỡng byte | Latency lớn và có thể OOM | Giới hạn record, byte, thời gian chờ |
| Batch quá nhỏ cho mọi workload | Task/scheduling overhead cao | Benchmark throughput và p99 latency |
| Tăng worker mà không xử lý hot key | Một partition vẫn nghẽn | Partial aggregation/salting có merge |
| Rebalance mà không chuyển state an toàn | Hai owner hoặc mất state cùng key | Checkpoint, migration, fencing/version |
| Phát partial trước commit rồi merge cả attempt retry | Nhân đôi tiền | Chỉ đọc committed partial, idempotency |
| Ghi checkpoint trước khi sink bền vững | Crash có thể làm mất đóng góp | Phối hợp progress–state–sink |
| Round mỗi batch rồi cộng | Tổng phí lệch hợp đồng round nhóm | Giữ exact partial, round ở điểm chốt |
| Dùng processing time vì thread xử lý đến trễ | Event sang sai cửa sổ | Dùng event time, watermark/lateness |
| Chỉ đối soát tổng toàn cục | Không thấy nhóm sai bù trừ | So hợp GroupKey, count và sum |

## 15. Bài tập vận dụng

**Bài 1 — Chọn đơn vị công việc.** Với các thao tác (a) parse một dòng CSV, (b) ghi latest revision của đơn, (c) tính count/sum theo phân khúc, (d) gửi batch INSERT tới database, hãy chọn per-record, per-batch hoặc per-key. Nêu một trường hợp cần phối hợp hai cách.

**Bài 2 — Race condition.** Hai task cùng đọc doanh thu T1 đang là 100 VND, task A cộng 20, task B cộng 30 bằng `get→put` trên một map dùng chung. Những kết quả sai nào có thể xuất hiện? Tại sao chuyển sang `ConcurrentHashMap` nhưng giữ nguyên chuỗi thao tác không đảm bảo kết quả 150?

**Bài 3 — Batch partial.** Batch A có `count=2,sum=300`, batch B có `count=3,sum=175` cho cùng nhóm. Hãy tính kết quả merge. Nếu A được chạy lại sau lỗi và cả partial A cũ lẫn mới được merge, kết quả có gì sai và sửa ở ranh giới nào?

**Bài 4 — Keyed revision.** Một đơn O9 có các revision `PAID 100`, `PAID 150`, `CANCELLED 150`. Vì sao ba task độc lập chỉ cộng amount là sai? Hãy mô tả `latestState` và phép rút/cộng chính xác.

**Bài 5 — Chuyển khóa nhóm.** Một đơn PAID 200 VND được chuyển từ ngày 28 sang ngày 29, cùng tenant/segment. Hãy nêu delta cho `count/sum` ở hai nhóm. Vì sao một phép cộng `+0` vào tổng toàn cục chưa đủ để cập nhật dashboard?

**Bài 6 — Backpressure.** Nguồn gửi 12.000 sự kiện/giây, xử lý được 9.000 sự kiện/giây. Sau 60 giây backlog thêm bao nhiêu? `newFixedThreadPool(8)` có chắc giữ số task chờ nhỏ hơn 100 không? Đề xuất hai giới hạn vận hành thiết yếu.

**Bài 7 — Hot key.** 70% giao dịch vào `T1/VIP`; hệ có 8 partition theo `GroupKey`. Vì sao một partition có thể nghẽn dù nhiều worker nhàn? Trong trường hợp chỉ có `sum/count`, hãy đề xuất partial split và merge an toàn.

**Bài 8 — Chọn khóa partition.** Tại sao dedup theo `(tenantId,eventId)` không thể thay thế keyed revision theo `(tenantId,orderId)`? Một pipeline chuyển sang aggregate theo `(businessDay,tenantId,segment)` phải làm gì nếu dữ liệu đang partition theo order?

**Bài 9 — Số học.** Hai worker lần lượt có `sum=100,count=2` và `sum=800,count=8`. Average toàn cục là bao nhiêu? Nếu làm tròn average từng lô trước khi merge, vì sao dễ sai?

**Bài 10 — Streaming và cửa sổ.** Với sliding window 10 phút trượt 5 phút, E1 lúc 10:07 đóng góp vào những cửa sổ nào? Nếu E1 bị gửi lại, số đóng góp mới hợp lệ là bao nhiêu? Nếu E1 được correction sang 10:16 thì phải cập nhật những nhóm nào?

**Bài 11 — Checkpoint.** Worker A đã ghi partial P1 cho `[offset 100,150)` nhưng crash trước commit; worker B retry cùng khoảng và ghi P2. Thiết kế khóa partial và commit status thế nào để không merge cả hai lần? Nếu kết quả đã công bố cho downstream, nên xử lý version output ra sao?

**Bài 12 — Đối soát Java.** Dựa trên 15 lượt nhận trong ví dụ, hãy xác nhận số accepted, duplicate, rejected, included và tổng tiền. Nếu phương án per-batch làm thiếu nhóm `2026-11-28/T1/NEW` nhưng tổng toàn cục vẫn bằng cách khác, phải đối soát thế nào?

**Gợi ý đối chiếu:** Bài 1 parse per-record; latest order per-key; aggregate per-batch partial rồi group/per-key merge; database write per-batch. Bài 2 có thể mất một cập nhật, ra 120 hoặc 130 thay vì 150. Bài 3 merge đúng `count=5,sum=475`; nếu cộng A hai lần có `count=7,sum=775`. Bài 4 phải giữ revision cuối, rút 100 rồi cộng 150, sau đó rút 150 khi hủy; đóng góp cuối bằng 0. Bài 5 nhóm 28 `(-1,-200)`, nhóm 29 `(+1,+200)`. Bài 6 `(12.000−9.000)×60=180.000`; fixed pool không đủ giới hạn queue. Bài 7 dùng subkey kỹ thuật và merge đúng một lần. Bài 8 cần route theo order cho revision và shuffle/repartition theo group cho aggregate. Bài 9 `(100+800)/(2+8)=90`, không phải trung bình đơn giản của 50 và 100 là 75. Bài 10 E1 thuộc `[10:00,10:10)` và `[10:05,10:15)`; delivery trùng thêm **0 đóng góp**; khi đổi sang 10:16, rút hai cửa sổ cũ rồi thêm `[10:10,10:20)` và `[10:15,10:25)`. Bài 11 chỉ một attempt/partial được commit, giữ source progress và sink version nhất quán. Bài 12 `15=12+1+2`, `12=11+1`, số nhóm đúng là **5**, tổng đúng **1.165 VND**; phải so **hợp GroupKey, count, sum** chứ không chỉ tổng.

### Ghi nhớ

- **Theo bản ghi** phù hợp các phép biến đổi độc lập; **theo lô** giảm overhead và hỗ trợ partial aggregation; **theo khóa** cần thiết cho trạng thái, revision, join/cửa sổ và các điều kiện thứ tự nghiệp vụ.
- Chọn **khóa sở hữu đúng cho từng tầng**: `eventId` để dedup, `orderId` để xử lý revision, `GroupKey` để tổng hợp. Có thể cần repartition giữa các tầng.
- **Shared mutable state không an toàn chỉ vì có nhiều thread.** Ưu tiên object bất biến, map cục bộ cho task, merge đúng tính chất toán học hoặc single-owner keyed state với giao thức commit.
- Số thread, batch size và partition count phải đi cùng **giới hạn queue/bytes, backpressure, khả năng replay, checkpoint và sink idempotent**; đừng dùng parallelism để che tình trạng quá tải kéo dài.
- Trong batch, streaming và phân tán, **đổi cách chia việc không được đổi kết quả nghiệp vụ**. Kiểm chứng cùng snapshot qua logical identity, count/sum theo từng khóa, revision/correction và trạng thái công bố.
