# Xung đột khóa, deadlock và khả năng hoàn thành

Khi nhiều request hoặc transaction cùng truy cập một tài nguyên, hệ thống cần cơ chế điều phối để tránh ghi đè dữ liệu hoặc tạo trạng thái không hợp lệ. Một transaction có thể giữ khóa trên một dòng dữ liệu trong khi transaction khác muốn đọc hoặc cập nhật dòng đó. Nếu hai thao tác không tương thích, một bên phải chờ, bị từ chối hoặc được xử lý theo cơ chế kiểm soát đồng thời của hệ thống.

Chờ khóa là hành vi bình thường trong nhiều hệ thống. Tuy nhiên, nếu các transaction giữ tài nguyên theo thứ tự không nhất quán, chúng có thể tạo thành **deadlock**: mỗi bên chờ tài nguyên do bên kia giữ và không bên nào tự tiến tiếp được. Ngoài deadlock, hệ thống còn có thể gặp starvation (một request chờ quá lâu vì liên tục bị request khác vượt qua), livelock (các bên liên tục phản ứng hoặc retry nhưng không tạo tiến triển) hoặc lock contention nghiêm trọng làm giảm khả năng hoàn thành.

Thiết kế test cần kiểm tra cả tính đúng đắn dữ liệu lẫn khả năng tiến triển. Test phải tạo được lịch thực thi có kiểm soát, xác minh xung đột được xử lý theo chính sách, phát hiện deadlock hoặc timeout, và chứng minh hệ thống có thể phục hồi mà không để lại thay đổi dở dang. Bài học này trình bày cách phân biệt các hiện tượng, mô hình hóa khóa và thiết kế test đồng thời có thể tái lập.

Sau bài học, người học có thể:

- Phân biệt lock conflict, blocking, deadlock, starvation và livelock.
- Giải thích các loại khóa và nguyên tắc tương thích cơ bản.
- Đọc wait-for graph để nhận diện chu trình deadlock.
- Xác định nguyên nhân deadlock từ thứ tự truy cập tài nguyên và ranh giới transaction.
- Thiết kế test khóa chờ, lock timeout, deadlock detection và recovery.
- Kiểm tra pessimistic locking, optimistic locking và lost update.
- Điều khiển lịch thực thi bằng barrier, latch và nhiều connection độc lập.
- Xác minh safety, liveness, rollback, retry và tính toàn vẹn dữ liệu sau tranh chấp.
- Truy vết kết quả bằng transaction ID, session, lock wait và log phù hợp.

## 1. Khóa và xung đột khóa

Khóa (lock) là cơ chế kiểm soát quyền truy cập đồng thời vào tài nguyên dùng chung. Tài nguyên có thể là dòng dữ liệu, trang, bảng, file, object trong bộ nhớ, key trong distributed lock service hoặc một tài nguyên nghiệp vụ được bảo vệ bằng mutex/semaphore.

Ví dụ hai transaction cùng cập nhật số dư một tài khoản:

1. T1 đọc số dư.
2. T2 đọc cùng số dư.
3. T1 tính số dư mới và ghi.
4. T2 ghi dựa trên giá trị cũ.

Nếu không có khóa hoặc cơ chế kiểm soát phiên bản phù hợp, cập nhật của T2 có thể ghi đè cập nhật của T1. Đây là lost update. Khóa giúp điều phối việc truy cập hoặc phát hiện xung đột để hệ thống xử lý có kiểm soát.

### 1.1. Lock conflict là gì?

Lock conflict xảy ra khi một transaction yêu cầu khóa không tương thích với khóa đang được transaction khác giữ. Tùy hệ thống, request mới có thể:

- Chờ cho tới khi khóa được giải phóng.
- Bị từ chối ngay.
- Chờ đến lock timeout rồi thất bại.
- Làm transaction hiện tại bị abort khi phát hiện deadlock.
- Được xử lý bằng optimistic concurrency thay vì chờ khóa lâu.

Xung đột khóa không đồng nghĩa với deadlock. Một transaction chờ khóa có thể hoàn tất bình thường khi transaction giữ khóa commit hoặc rollback.

### 1.2. Ví dụ xung đột khóa đơn giản

```text
T1: BEGIN
T1: UPDATE account A       -- giữ khóa ghi trên A

T2: BEGIN
T2: UPDATE account A       -- phải chờ T1

T1: COMMIT                 -- giải phóng khóa
T2: tiếp tục UPDATE A
T2: COMMIT
```

Ở đây T2 bị block trong một khoảng thời gian nhưng không có chu trình chờ. Khi T1 kết thúc, T2 có thể tiến tiếp. Đây là contention/blocking, không phải deadlock.

### 1.3. Khóa có thể được áp dụng ở nhiều cấp

- **Row/key lock:** bảo vệ một dòng hoặc khóa chỉ mục.
- **Page lock:** bảo vệ một trang dữ liệu chứa nhiều dòng.
- **Table lock:** bảo vệ cả bảng hoặc phần lớn thao tác trên bảng.
- **Range/predicate lock:** bảo vệ một khoảng khóa hoặc tập dòng thỏa điều kiện, tùy database và isolation.
- **Advisory/application lock:** khóa logic do ứng dụng hoặc database cung cấp để bảo vệ tài nguyên nghiệp vụ.
- **In-memory mutex/semaphore:** điều phối thread hoặc tác vụ trong một tiến trình.
- **Distributed lock:** phối hợp giữa nhiều instance qua một dịch vụ hoặc kho dữ liệu dùng chung.

Phạm vi và semantics khác nhau theo database, runtime và cấu hình. Không nên suy ra một câu lệnh SQL luôn chỉ khóa đúng một dòng; execution plan, index, isolation level và engine có thể ảnh hưởng phạm vi khóa.

## 2. Các loại khóa và tương thích cơ bản

Nhiều database hỗ trợ shared lock và exclusive lock. Đây là mô hình khái quát; database thực tế có thể có thêm update lock, intention lock, key-range lock hoặc các chế độ riêng.

### 2.1. Shared lock và exclusive lock

- **Shared lock (S):** cho phép nhiều transaction cùng đọc tài nguyên theo semantics của chế độ khóa đó; thường không tương thích với exclusive lock.
- **Exclusive lock (X):** dành quyền ghi độc quyền; thường xung đột với cả shared lock và exclusive lock khác trên cùng phạm vi.

Ma trận tương thích khái quát:

| Khóa đang giữ \ Khóa yêu cầu | Shared (S) | Exclusive (X) |
|---|---|---|
| Shared (S) | Thường tương thích | Xung đột |
| Exclusive (X) | Xung đột | Xung đột |

Ma trận này chỉ minh họa hai chế độ phổ biến. Cần đọc tài liệu của database cụ thể để biết hành vi thật, đặc biệt với update lock, row versioning và range lock.

### 2.2. Pessimistic locking

Pessimistic locking giả định xung đột có thể xảy ra và khóa tài nguyên trước hoặc trong khi thực hiện thao tác. Ví dụ database có thể dùng `SELECT ... FOR UPDATE` để khóa dòng trước khi cập nhật.

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 'A-01'
FOR UPDATE;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 'A-01';

COMMIT;
```

Test cần xác minh transaction khác không thể thực hiện cập nhật xung đột theo cách phá vỡ invariant trước khi khóa được giải phóng. Cũng cần kiểm tra lock wait, timeout và khả năng hoàn tất sau khi transaction đầu kết thúc.

### 2.3. Optimistic locking

Optimistic locking thường không giữ khóa độc quyền lâu trong toàn bộ thời gian xử lý. Thay vào đó, hệ thống đọc version hoặc timestamp rồi chỉ cập nhật nếu version chưa thay đổi.

```sql
UPDATE accounts
SET balance = 900000,
    version = version + 1
WHERE account_id = 'A-01'
  AND version = 7;
```

Nếu một transaction khác đã cập nhật version, câu lệnh có thể cập nhật 0 dòng. Ứng dụng phải phát hiện conflict và trả lỗi, đọc lại hoặc retry theo hợp đồng.

Test cần xác minh hai cập nhật đồng thời không âm thầm ghi đè nhau. Không phải lúc nào optimistic locking cũng loại bỏ mọi lock; database vẫn có thể khóa ngắn trong quá trình ghi.

### 2.4. Khóa logic và distributed lock

Ứng dụng có thể dùng lock theo business key, ví dụ `inventory:SKU-01`, để chỉ một worker xử lý một mặt hàng tại một thời điểm. Với distributed lock, cần xem xét:

- Lease/TTL và thời điểm hết hạn.
- Owner token hoặc fencing token.
- Mất kết nối trong khi đang giữ lock.
- Instance bị pause lâu hơn lease.
- Hai worker cùng tin rằng mình đang giữ lock.
- Cách giải phóng lock khi process chết.

Chỉ có TTL không đủ để chứng minh lock an toàn. Nếu worker cũ tiếp tục chạy sau khi lease hết hạn, fencing token hoặc cơ chế xác minh quyền sở hữu tại nơi ghi dữ liệu có thể cần thiết.

## 3. Blocking, deadlock, starvation và livelock

Các hiện tượng này đều liên quan đến khả năng tiến triển nhưng có nguyên nhân và cách kiểm thử khác nhau.

| Hiện tượng | Mô tả | Có tiến triển không? | Dấu hiệu kiểm thử |
|---|---|---|---|
| Blocking/lock wait | Một thao tác chờ khóa do thao tác khác giữ | Có thể có khi khóa được giải phóng | Request chờ rồi hoàn tất sau commit/rollback của bên giữ khóa |
| Deadlock | Các transaction tạo chu trình chờ tài nguyên của nhau | Không bên nào trong chu trình tự tiến được | Database/runtime phát hiện và abort một bên hoặc phá chu trình |
| Starvation | Một request liên tục không được cấp tài nguyên trong khi request khác vẫn tiến | Hệ thống có tiến triển nhưng request cụ thể có thể không | Một waiter chờ vượt giới hạn trong khi các request khác liên tục được phục vụ |
| Livelock | Các bên liên tục đổi trạng thái, nhường hoặc retry nhưng không hoàn tất công việc | Có hoạt động nhưng không có tiến triển hữu ích | Retry/abort lặp lại, không đạt trạng thái cuối |

### 3.1. Blocking không phải lúc nào cũng là lỗi

Một transaction chờ khóa trong vài mili giây có thể là hành vi bình thường. Nó trở thành vấn đề khi:

- Thời gian chờ vượt SLA hoặc timeout được quy định.
- Khóa bị giữ lâu do transaction không kết thúc.
- Một request quan trọng không thể hoàn tất.
- Hàng đợi waiter tăng làm cạn connection/thread pool.
- Tranh chấp làm giảm throughput dưới mức chấp nhận.

Test phải dựa trên giới hạn được cam kết hoặc ngưỡng kiểm thử đã thống nhất, không coi mọi lần chờ là failure.

### 3.2. Deadlock

Deadlock là tình huống có một tập transaction hoặc thread mà mỗi bên đang chờ tài nguyên do một bên khác trong tập đang giữ, tạo thành chu trình không thể tự phá vỡ nếu không có can thiệp.

Ví dụ:

- T1 giữ khóa A và chờ khóa B.
- T2 giữ khóa B và chờ khóa A.
- T1 không thể tiếp tục trước khi T2 nhả B.
- T2 không thể tiếp tục trước khi T1 nhả A.

Database thường có cơ chế phát hiện deadlock và chọn một transaction làm victim để rollback. Hệ thống ứng dụng cần xử lý lỗi này đúng cách, có thể retry toàn bộ transaction nếu an toàn.

### 3.3. Starvation

Starvation có thể xảy ra khi lock manager hoặc scheduler không bảo đảm công bằng, một request liên tục bị request mới vượt qua hoặc liên tục mất quyền truy cập do tranh chấp. Những request khác vẫn hoàn tất nên hệ thống có vẻ hoạt động bình thường, nhưng một request cụ thể không có tiến triển.

Test starvation cần quan sát thời gian chờ của từng waiter và chính sách fairness. Không thể kết luận starvation chỉ từ một request chậm; cần bằng chứng rằng request đó liên tục bị trì hoãn trong khi tài nguyên được cấp cho các request khác.

### 3.4. Livelock

Livelock xảy ra khi các bên liên tục phản ứng với nhau nhưng không hoàn tất công việc. Ví dụ hai worker phát hiện conflict, cùng rollback và retry ngay lập tức theo cùng một lịch, rồi lại va chạm lặp lại.

Backoff có jitter, giới hạn retry, phân xử thứ tự hoặc khóa theo tài nguyên có thể giúp giảm livelock. Test cần xác minh retry cuối cùng tạo được tiến triển hoặc kết thúc bằng lỗi có thể quan sát thay vì lặp vô hạn.

## 4. Wait-for graph và cách nhận diện deadlock

Wait-for graph (đồ thị chờ) biểu diễn quan hệ giữa transaction đang chờ và transaction đang giữ khóa mà nó cần.

- Mỗi node đại diện cho một transaction hoặc execution context.
- Cạnh `T1 → T2` có nghĩa T1 đang chờ tài nguyên do T2 giữ.
- Một chu trình trong đồ thị là dấu hiệu deadlock trong mô hình khóa tương ứng.

### 4.1. Ví dụ hai transaction

```mermaid
flowchart LR
    T1[T1 giữ A, chờ B] --> T2[T2 giữ B, chờ A]
    T2 --> T1
```

Chu trình `T1 → T2 → T1` cho thấy không bên nào có thể tiếp tục nếu không có transaction bị abort hoặc khóa được giải phóng từ bên ngoài.

### 4.2. Deadlock với ba transaction

```mermaid
flowchart LR
    T1[T1 chờ tài nguyên của T2] --> T2[T2 chờ tài nguyên của T3]
    T2 --> T3[T3 chờ tài nguyên của T1]
    T3 --> T1
```

Deadlock không chỉ giới hạn ở hai transaction. Một chu trình dài hơn vẫn là chu trình chờ.

### 4.3. Dùng graph để điều tra

Khi deadlock xảy ra, cần thu thập:

- Transaction/session ID.
- Resource hoặc row/key bị khóa.
- Khóa đang giữ và khóa đang yêu cầu.
- Câu lệnh hoặc thao tác tại mỗi node.
- Thời điểm bắt đầu chờ.
- Transaction được chọn làm victim.
- Isolation level và execution plan nếu liên quan.

Không phải mọi database đều cung cấp wait-for graph trực tiếp theo cùng cách. Có thể cần đọc deadlock report, lock table hoặc diagnostic log của engine.

## 5. Nguyên nhân deadlock thường gặp

### 5.1. Truy cập tài nguyên theo thứ tự ngược nhau

T1 cập nhật A rồi B; T2 cập nhật B rồi A. Nếu hai transaction chạy xen kẽ, chúng có thể giữ mỗi bên một khóa và chờ khóa còn lại.

### 5.2. Transaction giữ khóa quá lâu

Một transaction mở khóa ghi rồi gọi API bên ngoài hoặc thực hiện xử lý tốn thời gian trước commit. Transaction khác phải chờ lâu, làm tăng contention và khả năng deadlock.

### 5.3. Phạm vi khóa rộng hơn dự kiến

Thiếu index, query plan hoặc isolation level có thể làm database khóa nhiều dòng hoặc range hơn mong đợi. Hai câu truy vấn tưởng không liên quan vẫn có thể xung đột.

### 5.4. Đọc rồi nâng cấp khóa

Hai transaction cùng đọc bằng shared lock rồi cùng cố nâng lên exclusive lock có thể tạo xung đột nâng cấp. Một số engine dùng update lock hoặc cơ chế khác để giảm tình huống này.

### 5.5. Khóa qua nhiều hệ thống

Ứng dụng có thể giữ distributed lock trong khi chờ database lock, còn worker khác giữ database lock rồi chờ distributed lock. Nếu thứ tự lấy khóa không thống nhất, deadlock có thể xảy ra giữa các loại resource khác nhau.

### 5.6. Callback hoặc lock re-entry

Một callback gọi ngược vào thành phần đang giữ khóa, hoặc thread yêu cầu lại khóa không reentrant, có thể tự chờ chính nó hoặc tạo chu trình giữa các lock. Cần hiểu semantics reentrant/non-reentrant của primitive đang dùng.

## 6. Quy tắc giảm deadlock

Các biện pháp thiết kế có thể giảm khả năng deadlock nhưng không thay thế test.

### 6.1. Lấy khóa theo thứ tự nhất quán

Nếu một thao tác cần khóa nhiều tài nguyên, xác định thứ tự toàn cục, ví dụ theo ID tăng dần. Mọi code path nên lấy khóa theo cùng thứ tự.

```text
sort(resourceIds)
for each resourceId:
    acquire lock(resourceId)
```

Nếu T1 và T2 đều lấy A trước B, một transaction có thể chờ transaction kia, nhưng chu trình do thứ tự ngược nhau được loại bỏ trong phạm vi quy tắc đó.

### 6.2. Giữ transaction ngắn

- Không gọi API mạng trong khi giữ transaction nếu có thể tránh.
- Không chờ người dùng hoặc thao tác thủ công trong transaction.
- Chuẩn bị dữ liệu trước khi mở transaction khi an toàn.
- Commit/rollback sớm khi đã hoàn tất phần việc nguyên tử.

### 6.3. Chọn mức khóa phù hợp

Không khóa rộng hơn cần thiết. Dùng index phù hợp, câu lệnh có điều kiện và cơ chế optimistic locking khi xung đột thấp và nghiệp vụ cho phép.

### 6.4. Timeout và retry có giới hạn

Timeout giúp request không chờ vô hạn. Retry có thể phục hồi deadlock tạm thời nhưng phải:

- Retry toàn bộ transaction đã rollback, không tiếp tục giữa chừng với trạng thái không rõ.
- Giới hạn số lần retry.
- Có backoff và có thể thêm jitter.
- Chỉ retry lỗi được phân loại là tạm thời.
- Bảo đảm tác động bên ngoài idempotent hoặc có cơ chế đối soát.

### 6.5. Giám sát lock wait

Theo dõi thời gian giữ khóa, thời gian chờ, số waiter, deadlock count, timeout count và transaction dài bất thường. Chỉ số này giúp phát hiện tình trạng contention trước khi ảnh hưởng diện rộng.

## 7. Thiết kế test lock conflict và lock wait

Test lock wait cần có ít nhất hai session/connection độc lập và điều khiển được thời điểm lấy/nhả khóa.

### 7.1. Kịch bản một transaction giữ khóa

1. T1 bắt đầu transaction.
2. T1 cập nhật dòng A và giữ khóa.
3. T2 bắt đầu transaction độc lập.
4. T2 cố cập nhật cùng dòng A.
5. Xác minh T2 đang chờ hoặc được xử lý theo chính sách lock conflict.
6. T1 commit.
7. Xác minh T2 tiếp tục và hoàn tất.
8. Đọc lại dữ liệu để xác minh invariant.

### 7.2. Expected result

- T2 không được ghi đè dữ liệu trái quy tắc.
- T2 chờ cho đến khi T1 giải phóng khóa hoặc trả timeout theo cấu hình.
- Khi T1 commit, T2 có thể tiếp tục theo isolation và semantics của engine.
- Dữ liệu cuối phản ánh cả hai thao tác theo thứ tự được phép.
- Không có transaction hoặc connection bị giữ lại ngoài ý muốn.

### 7.3. Test lock wait timeout

Một biến thể giữ khóa lâu hơn lock timeout được cấu hình:

- T1 giữ khóa trên tài nguyên.
- T2 yêu cầu khóa xung đột.
- Lock wait timeout của T2 hết hạn.
- T2 nhận lỗi timeout theo hợp đồng.
- Transaction T2 được rollback hoặc đánh dấu trạng thái phù hợp.
- T1 vẫn có thể commit/rollback.
- Sau đó một transaction mới có thể truy cập tài nguyên.

Không nhầm lock wait timeout với request timeout ở HTTP client. Một request có thể timeout ở client trước khi database lock timeout xảy ra; cần phân biệt hai lớp thời gian.

## 8. Thiết kế test deadlock có kiểm soát

Deadlock test cần tạo chu trình chờ một cách xác định. Dùng nhiều session và cơ chế đồng bộ như barrier/latch để điều khiển thứ tự, tránh dựa vào `sleep` tùy tiện.

### 8.1. Kịch bản hai transaction khóa chéo

Giả sử có hai dòng A và B:

```text
T1: BEGIN
T1: lock A

T2: BEGIN
T2: lock B

Barrier: xác nhận cả T1 và T2 đã giữ khóa đầu tiên

T1: request lock B  -> chờ T2
T2: request lock A  -> tạo chu trình

Database: phát hiện deadlock và chọn một victim
Victim: rollback
Survivor: lấy được khóa còn lại và hoàn tất
```

### 8.2. Sequence diagram

```mermaid
sequenceDiagram
    participant T1
    participant DB
    participant T2
    T1->>DB: BEGIN; lock A
    T2->>DB: BEGIN; lock B
    T1->>T1: Barrier: đã giữ A
    T2->>T2: Barrier: đã giữ B
    T1->>DB: request lock B
    Note over T1,DB: T1 chờ T2
    T2->>DB: request lock A
    Note over T1,T2: Chu trình chờ được tạo
    DB-->>T1: hoặc T2: deadlock victim error
    Note over DB: Victim rollback, transaction còn lại tiếp tục
```

Database có thể chọn T1 hoặc T2 làm victim. Test không nên giả định victim luôn là một transaction cố định trừ khi engine và cấu hình cam kết điều đó.

### 8.3. Assertions cho deadlock test

- Deadlock được phát hiện trong thời hạn kiểm thử.
- Ít nhất một transaction nhận lỗi deadlock hoặc kết quả tương đương theo engine.
- Transaction bị chọn làm victim không để lại thay đổi dở dang.
- Transaction còn lại có thể hoàn tất sau khi khóa được giải phóng.
- Dữ liệu cuối thỏa tất cả invariant.
- Không còn lock wait hoặc connection bị treo sau cleanup.
- Retry nếu được cấu hình có giới hạn và cuối cùng thành công hoặc trả lỗi rõ ràng.

Không chỉ assert rằng “có exception”. Một exception có thể đến từ lỗi SQL khác hoặc timeout môi trường. Hãy xác minh loại lỗi và trạng thái dữ liệu.

## 9. Điều khiển lịch thực thi bằng barrier và latch

Concurrency test dễ flaky nếu phụ thuộc tốc độ máy hoặc `sleep`. Barrier và latch giúp đồng bộ các thread/session tại những điểm đã định.

### 9.1. Barrier

Barrier cho phép nhiều thread chờ tại một điểm cho đến khi tất cả đã tới. Ví dụ, T1 và T2 cùng giữ khóa đầu tiên rồi mới tiếp tục yêu cầu khóa thứ hai.

### 9.2. Latch

Latch thường dùng để một thread báo hiệu sự kiện hoặc cho thread khác chờ đến khi một điều kiện xảy ra. Có thể dùng:

- `lockAcquired`: báo transaction đã lấy khóa đầu tiên.
- `bothReady`: báo hai transaction đã sẵn sàng.
- `secondLockRequested`: báo một bên đã bắt đầu chờ khóa thứ hai.
- `testFinished`: báo tất cả worker đã kết thúc để test cleanup.

### 9.3. Pseudocode deadlock test

```java
CountDownLatch bothHaveFirstLock = new CountDownLatch(2);
CountDownLatch startSecondLock = new CountDownLatch(1);

Future<Result> t1 = pool.submit(() -> transaction(() -> {
    lockRow("A");
    bothHaveFirstLock.countDown();
    await(startSecondLock);
    lockRow("B");
    updateAandB();
}));

Future<Result> t2 = pool.submit(() -> transaction(() -> {
    lockRow("B");
    bothHaveFirstLock.countDown();
    await(startSecondLock);
    lockRow("A");
    updateAandB();
}));

assertTrue(bothHaveFirstLock.await(BOUND, MILLISECONDS));
startSecondLock.countDown();

Result r1 = getWithinDeadline(t1);
Result r2 = getWithinDeadline(t2);
assertOneDeadlockVictimAndOneCompletion(r1, r2);
```

Đây là pseudocode minh họa. Cần điều chỉnh transaction helper, timeout, exception mapping và connection pool theo framework thực tế. Không dùng một connection chung cho hai transaction đồng thời.

### 9.4. Không để test tự deadlock vô hạn

Mọi barrier, latch, future và lock wait cần timeout hữu hạn. Nếu worker không tới barrier, test phải fail có chẩn đoán và giải phóng thread/tài nguyên. Dùng `finally` hoặc cơ chế teardown để rollback transaction còn mở và đóng connection.

## 10. Kiểm tra recovery sau deadlock

Deadlock detection chỉ là một phần. Hệ thống phải tiếp tục phục vụ request khác và giữ dữ liệu nhất quán.

### 10.1. Transaction victim

Kiểm tra:

- Transaction victim được rollback toàn bộ theo semantics của engine.
- Không còn dữ liệu cập nhật một phần.
- Connection có thể được sử dụng lại hoặc được loại khỏi pool nếu hỏng.
- Ứng dụng trả lỗi có thể nhận diện hoặc xử lý retry.

### 10.2. Transaction sống sót

Kiểm tra:

- Transaction còn lại lấy được khóa sau khi victim rollback.
- Nó có thể hoàn tất hoặc cũng bị abort theo tình huống mới, nhưng không bị treo vô hạn.
- Dữ liệu cuối tuân theo invariant và thứ tự được phép.

### 10.3. Retry sau deadlock

Nếu ứng dụng retry:

- Retry toàn bộ transaction từ đầu.
- Không tái sử dụng trạng thái tính toán dựa trên dữ liệu đã lỗi thời nếu không đọc lại.
- Có giới hạn số lần retry.
- Backoff tránh các transaction va chạm liên tục theo cùng lịch.
- Side effect bên ngoài phải idempotent hoặc được trì hoãn đến sau commit.

Test cần kiểm tra số lần thực hiện, số giao dịch thực tế và trạng thái cuối, không chỉ việc retry method đã được gọi.

## 11. Kiểm thử optimistic locking và lost update

Optimistic locking thường phát hiện xung đột bằng version hoặc compare-and-swap.

### 11.1. Kịch bản hai cập nhật cùng version

Giả sử bản ghi có `version = 7`:

1. T1 đọc version 7.
2. T2 đọc version 7.
3. T1 cập nhật với điều kiện version = 7, thành công và tăng lên 8.
4. T2 cập nhật với điều kiện version = 7, không còn khớp.

Expected result:

- Chỉ một cập nhật được chấp nhận ở version 7.
- Transaction còn lại nhận conflict hoặc cập nhật 0 dòng theo cách được ánh xạ thành lỗi.
- Không có lost update âm thầm.
- Client có thể đọc lại version mới và quyết định retry theo hợp đồng.

### 11.2. Test optimistic locking

| Test ID | Tình huống | Expected result |
|---|---|---|
| OPT-01 | Một writer với version hiện tại | Cập nhật thành công, version tăng |
| OPT-02 | Hai writer cùng version | Một thành công, một conflict hoặc kết quả tuần tự tương đương |
| OPT-03 | Writer dùng version cũ | Từ chối cập nhật; dữ liệu mới không bị ghi đè |
| OPT-04 | Retry sau conflict với version mới | Có thể thành công nếu dữ liệu và rule còn hợp lệ |
| OPT-05 | Hai request cùng ghi giá trị giống nhau | Xử lý theo semantics version/idempotency, không suy đoán |

### 11.3. Không nhầm optimistic conflict với deadlock

Optimistic conflict thường là một cập nhật không còn thỏa version hoặc điều kiện compare-and-swap. Deadlock là chu trình chờ tài nguyên. Một hệ thống có thể dùng optimistic locking mà vẫn gặp lock wait ngắn ở database, nhưng hai kết quả cần được phân loại riêng.

## 12. Kiểm thử starvation và fairness

Starvation khó chứng minh bằng một test ngắn vì cần quan sát nhiều request theo thời gian và biết chính sách cấp khóa.

### 12.1. Kịch bản cơ bản

- Một waiter W yêu cầu khóa và chờ.
- Các request khác liên tục lấy và nhả khóa.
- Hệ thống vẫn hoàn tất các request mới nhưng W không được phục vụ trong thời hạn chấp nhận.

### 12.2. Điều cần xác định

- Lock manager có cam kết FIFO hoặc fairness không?
- Request mới có được phép vượt waiter cũ không?
- Có priority hoặc deadline làm thay đổi thứ tự không?
- Có giới hạn thời gian chờ cho từng request không?
- Hệ thống có hủy hoặc nâng mức ưu tiên waiter quá lâu không?

Không khẳng định fairness nếu database hoặc lock primitive không cam kết. Khi không có guarantee FIFO, test nên tập trung vào timeout, progress bound và không có request bị treo vô hạn theo chính sách.

### 12.3. Đo thời gian chờ

Ghi thời điểm request bắt đầu chờ, thời điểm được cấp khóa và tổng thời gian. Dùng monotonic clock để đo elapsed time. Đánh giá phân phối thời gian chờ dưới tải cần nhiều mẫu; một lần chạy không đủ để kết luận fairness của toàn hệ thống.

## 13. Kiểm thử livelock và retry storm

Livelock có thể xuất hiện khi nhiều worker cùng retry sau conflict theo cùng nhịp. Hệ thống có hoạt động liên tục nhưng công việc không hoàn tất.

### 13.1. Dấu hiệu

- Cùng request liên tục bị abort/retry.
- Số lần retry tăng nhưng số giao dịch thành công không tăng tương ứng.
- Các worker liên tục nhường hoặc đổi trạng thái.
- CPU/network/log tăng nhưng trạng thái nghiệp vụ không tiến triển.

### 13.2. Test retry có giới hạn

- Tiêm conflict trong một số lần đầu.
- Xác minh ứng dụng retry theo chính sách.
- Xác minh có backoff và giới hạn retry.
- Sau khi conflict biến mất, operation có thể hoàn tất.
- Nếu vượt số lần retry, trả lỗi rõ ràng và không để transaction dở dang.
- Xác minh không tạo tác động trùng.

### 13.3. Backoff và jitter

Backoff tăng thời gian chờ giữa các lần retry; jitter thêm độ lệch ngẫu nhiên để các worker không đồng bộ retry cùng lúc. Test có thể dùng random source hoặc scheduler giả lập để xác minh khoảng chờ mà không phải đợi thời gian thực dài.

Không assert một chuỗi jitter cố định nếu seed không được kiểm soát. Thay vào đó, xác minh giá trị nằm trong miền được cấu hình và tổng số lần retry không vượt giới hạn.

## 14. Lock timeout, deadlock timeout và request timeout

Các timeout có thể xảy ra ở nhiều lớp và không nên gộp thành một lỗi chung.

| Timeout | Phạm vi | Ý nghĩa |
|---|---|---|
| Lock wait timeout | Database hoặc lock manager | Chờ khóa vượt giới hạn |
| Deadlock detection/timeout | Database/runtime | Phát hiện hoặc giới hạn thời gian chờ chu trình tùy engine |
| Transaction timeout | Transaction framework/database | Transaction chạy quá thời gian được phép |
| Query timeout | Một câu truy vấn | Query không hoàn tất trong thời hạn |
| HTTP/client timeout | Client hoặc gateway | Client không nhận response đúng hạn |
| Distributed lock lease | Lock service | Quyền sở hữu khóa hết hạn |

### 14.1. Thứ tự timeout

Nếu HTTP client timeout sau 2 giây nhưng database lock wait timeout là 5 giây, client có thể ngắt kết nối trước khi database kết thúc chờ. Server có thể vẫn đang xử lý hoặc transaction cần cleanup. Cần kiểm tra cancellation và rollback sau khi client disconnect.

### 14.2. Test timeout cần xác minh

- Đúng lớp timeout được kích hoạt.
- Error code/message được ánh xạ đúng.
- Transaction được rollback hoặc hủy theo semantics.
- Connection/thread/lock được giải phóng.
- Request tiếp theo có thể sử dụng tài nguyên.
- Retry không tạo tác động trùng.

## 15. Distributed lock và lease expiration

Distributed lock được dùng khi nhiều instance cần phối hợp truy cập tài nguyên chung. Vì mạng và process có thể bị pause, việc “đã lấy được lock” không bảo đảm worker vẫn sở hữu lock trong suốt thời gian xử lý.

### 15.1. Rủi ro lease hết hạn

1. Worker A lấy lock với lease 5 giây.
2. A bị pause lâu hơn 5 giây.
3. Lease hết hạn.
4. Worker B lấy lock mới và cập nhật tài nguyên.
5. A chạy tiếp với thông tin lock cũ và ghi đè dữ liệu của B.

Nếu hệ thống chỉ kiểm tra lock lúc bắt đầu mà không bảo vệ thao tác ghi, có thể xảy ra hai worker cùng thực hiện công việc.

### 15.2. Fencing token

Một fencing token là số tăng đơn điệu được cấp mỗi lần lấy quyền. Tài nguyên đích chỉ chấp nhận thao tác có token mới hơn token đã xử lý. Worker cũ có token thấp hơn sẽ bị từ chối dù nó tiếp tục chạy sau khi lease hết hạn.

Test cần:

- Lấy token cho A rồi làm A bị trì hoãn.
- Cho lease A hết hạn và B lấy token mới hơn.
- B ghi thành công.
- A tiếp tục ghi với token cũ.
- Xác minh tài nguyên từ chối ghi của A và giữ trạng thái do B tạo.

### 15.3. Test giải phóng lock

- Owner hợp lệ giải phóng lock.
- Owner khác không được giải phóng lock của người khác.
- Lease hết hạn thì lock có thể được cấp lại theo chính sách.
- Process chết không để lock vĩnh viễn nếu hệ thống cam kết lease.
- Release lặp lại không làm hỏng lock mới của owner khác.

## 16. Isolation level và lock behavior

Isolation level ảnh hưởng cách transaction đọc và ghi dữ liệu đồng thời. Tên mức isolation có thể giống nhau nhưng hành vi chi tiết và cơ chế thực thi khác giữa database.

Các mức thường được nhắc tới:

- Read Uncommitted.
- Read Committed.
- Repeatable Read.
- Serializable.

Một số database dùng MVCC/row versioning để giảm blocking đọc-ghi; một số tình huống vẫn cần khóa ghi hoặc khóa range. Test cần chạy trên engine và cấu hình gần với môi trường thực tế.

### 16.1. Không suy luận từ tên isolation

Không giả định Repeatable Read ở mọi engine ngăn mọi phantom theo cùng cách, hoặc Serializable luôn có cùng biểu hiện timeout/deadlock. Đọc semantics và cấu hình thực tế.

### 16.2. Ma trận test theo isolation

| Kịch bản | Cần quan sát |
|---|---|
| T1 đọc, T2 cập nhật và commit, T1 đọc lại | Có thấy giá trị mới không theo isolation |
| T1 truy vấn range, T2 insert dòng thỏa điều kiện | Có phantom hoặc range conflict theo guarantee |
| Hai transaction cùng cập nhật một dòng | Blocking, conflict hoặc serialization failure |
| Hai transaction cập nhật các dòng khác nhau nhưng vi phạm invariant chung | Write skew có được ngăn theo cấu hình |
| Transaction đọc dữ liệu chưa commit | Dirty read có được phép không |

Test phải có expected result cụ thể theo database/version/configuration đã chọn.

## 17. Khả năng hoàn thành và liveness

Correctness không chỉ là dữ liệu cuối đúng; request cũng cần có khả năng hoàn tất trong điều kiện hệ thống được cam kết.

### 17.1. Safety và liveness

- **Safety:** điều xấu không xảy ra, ví dụ không bán vượt tồn, không trừ tiền hai lần, không có hai owner cùng ghi độc quyền trái hợp đồng.
- **Liveness:** điều tốt cuối cùng xảy ra, ví dụ waiter được cấp khóa, transaction hoàn tất hoặc thất bại có kiểm soát trong giới hạn.

Một test chỉ kiểm tra safety có thể bỏ qua request bị treo vô hạn. Một test chỉ kiểm tra liveness có thể pass dù dữ liệu bị cập nhật sai. Cần kiểm tra cả hai.

### 17.2. Định nghĩa progress bound

Ví dụ:

```text
When the blocking transaction commits within the configured window,
the waiting transaction must either complete or return a defined conflict
within the request deadline.
```

Giới hạn thời gian thực tế phải dựa trên SLA, timeout cấu hình hoặc ngưỡng test được thống nhất. Không dùng con số tùy tiện rồi coi đó là cam kết sản phẩm.

### 17.3. Không chờ vô hạn trong test

Mọi future, barrier, latch, lock acquisition và request cần timeout hữu hạn. Khi timeout, test phải thu thập thread dump, session state hoặc lock diagnostic nếu môi trường hỗ trợ, sau đó cleanup để không làm treo test suite.

## 18. Thiết kế concurrency test có thể tái lập

Concurrency test thường flaky nếu dựa vào thời gian ngẫu nhiên hoặc sleep cố định.

### 18.1. Nguyên tắc

- Dùng connection độc lập cho từng transaction.
- Dùng dữ liệu riêng cho test run.
- Điều khiển thứ tự bằng barrier/latch/semaphore.
- Dùng timeout hữu hạn cho mọi điểm chờ.
- Xác minh trạng thái đã đạt trước khi chuyển bước.
- Ghi log transaction ID, session ID, resource ID và timestamp.
- Cleanup transaction và worker trong `finally`.
- Chạy test lặp lại để phát hiện tính không ổn định, nhưng không dùng việc lặp lại thay cho đồng bộ hóa.

### 18.2. Tránh sleep làm cơ chế đồng bộ

`sleep(100)` không bảo đảm thread kia đã lấy khóa; nó chỉ trì hoãn thread hiện tại. Máy nhanh có thể chạy khác máy chậm, khiến test lúc tạo được deadlock, lúc không.

Thay vào đó, dùng tín hiệu rõ:

- Worker báo đã mở transaction.
- Worker báo đã lấy khóa đầu tiên.
- Test chờ cả hai worker sẵn sàng.
- Test cho phép bước lấy khóa thứ hai.
- Test quan sát trạng thái chờ hoặc deadlock qua diagnostic.

### 18.3. Giới hạn tài nguyên test

- Connection pool phải đủ connection cho số transaction đồng thời.
- Thread pool không được nhỏ đến mức một worker chờ barrier chiếm hết worker còn lại.
- Lock timeout và transaction timeout phải đủ để test quan sát trạng thái nhưng không làm suite treo lâu.
- Mỗi test cần dọn dữ liệu và giải phóng khóa ngay cả khi assertion fail.

## 19. Ví dụ tổng hợp: kiểm thử hai giao dịch chuyển tiền

Giả sử hai tài khoản A và B có số dư ban đầu lần lượt 1.000.000 và 800.000. Hai request chuyển tiền theo hướng ngược nhau:

- T1: chuyển 100.000 từ A sang B.
- T2: chuyển 50.000 từ B sang A.

Nếu code lấy khóa theo thứ tự nguồn rồi đích, T1 có thể khóa A trước B, trong khi T2 khóa B trước A. Đây là điều kiện có thể tạo deadlock.

### 19.1. Invariant

- Không tài khoản nào có số dư âm nếu nghiệp vụ không cho phép.
- Mỗi transfer thành công có một debit và một credit tương ứng.
- Tổng số dư được bảo toàn nếu không có phí.
- Transaction bị abort không để lại debit hoặc credit một phần.
- Retry không tạo transfer trùng.

### 19.2. Kịch bản

1. Tạo hai tài khoản và snapshot số dư.
2. Mở hai connection.
3. T1 khóa A; T2 khóa B.
4. Đồng bộ bằng barrier.
5. T1 yêu cầu B; T2 yêu cầu A.
6. Chờ deadlock detection hoặc kết quả theo lock manager.
7. Xác minh một transaction có thể bị abort và transaction còn lại hoàn tất.
8. Nếu ứng dụng retry, xác minh retry có giới hạn và an toàn.
9. Đọc lại cả hai tài khoản và transfer ledger.

### 19.3. Expected result

Không nhất thiết cả hai transfer đều phải thành công trong cùng lượt nếu database abort một transaction vì deadlock. Expected result phải theo retry policy:

- Nếu không retry: một transfer có thể thành công, transfer còn lại trả conflict/deadlock; số dư và ledger phản ánh đúng giao dịch đã commit.
- Nếu retry: sau khi retry thành công, cả hai có thể hoàn tất; tổng số dư vẫn được bảo toàn và mỗi transfer chỉ xuất hiện một lần.
- Trong cả hai trường hợp: không có thay đổi dở dang từ transaction victim.

## 20. Failure matrix cho lock conflict và progress

| Test ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| LOCK-01 | Hai shared lock cùng tài nguyên | Cả hai đọc được nếu chế độ khóa cho phép |
| LOCK-02 | Shared lock và exclusive lock | Một bên chờ hoặc bị từ chối theo engine |
| LOCK-03 | Hai exclusive lock cùng tài nguyên | Có điều phối; không ghi đè trái hợp đồng |
| LOCK-04 | T1 giữ khóa rồi commit | T2 tiếp tục trong giới hạn |
| LOCK-05 | T1 giữ khóa rồi rollback | T2 tiếp tục và đọc trạng thái đúng |
| LOCK-06 | T2 vượt lock wait timeout | T2 nhận lỗi đúng; connection được cleanup |
| DEAD-01 | T1 khóa A rồi chờ B; T2 khóa B rồi chờ A | Deadlock được phát hiện hoặc xử lý theo engine |
| DEAD-02 | Transaction victim bị abort | Không có partial update |
| DEAD-03 | Transaction sống sót tiếp tục | Có thể commit và giải phóng khóa |
| DEAD-04 | Retry sau deadlock | Giới hạn retry, không trùng side effect |
| OPT-01 | Hai writer cùng version | Một conflict được phát hiện; không lost update |
| STARVE-01 | Một waiter chờ dưới contention | Đáp ứng progress/fairness guarantee được công bố |
| LIVE-01 | Nhiều worker retry sau conflict | Không retry vô hạn; cuối cùng hoàn tất hoặc fail rõ |
| DIST-01 | Lease hết hạn, worker cũ chạy lại | Fencing token ngăn worker cũ ghi đè |

## 21. Mẫu test case concurrency

```markdown
## Test ID: DEAD-01

- Requirement/Invariant ID:
- Component/database/version:
- Isolation level:
- Lock type and resource scope:
- Progress/deadline requirement:

### Preconditions
- Resource A and B initial state:
- Connection/session T1:
- Connection/session T2:
- Pool/thread capacity:

### Controlled schedule
1. T1 begins and acquires A.
2. T2 begins and acquires B.
3. Both signal first-lock-acquired.
4. Release barrier for second lock requests.
5. Capture lock wait/deadlock diagnostics.

### Expected result
- Deadlock victim behavior:
- Surviving transaction behavior:
- Rollback/commit state:
- Retry policy:
- Final data invariants:

### Evidence
- Transaction/session IDs:
- Lock wait graph/report:
- Error codes:
- Timing and deadline:
- Before/after data snapshot:
- Cleanup result:
```

## 22. Những sai lầm thường gặp

**Gọi mọi lock wait là deadlock.** Chờ khóa đơn lẻ có thể kết thúc khi holder commit hoặc rollback. Deadlock cần chu trình chờ.

**Chỉ assert exception trong deadlock test.** Exception có thể do timeout hoặc lỗi SQL khác. Kiểm tra mã lỗi, victim, rollback và trạng thái cuối.

**Giả định một transaction cố định luôn là victim.** Database có thể chọn victim theo chi phí rollback hoặc thuật toán nội bộ. Test nên kiểm tra một transaction bị abort nếu hợp đồng chỉ yêu cầu phát hiện, không khóa vào danh tính victim.

**Dùng sleep để tạo lịch đồng thời.** Sleep không bảo đảm thứ tự lấy khóa. Dùng barrier/latch và xác minh trạng thái từng bước.

**Dùng chung một connection cho hai transaction.** Điều này không mô phỏng hai session độc lập và có thể khiến test sai bản chất.

**Không kiểm tra dữ liệu sau rollback.** Transaction có thể để lại partial change hoặc side effect ngoài transaction. Đọc lại toàn bộ dữ liệu liên quan.

**Retry một phần transaction đã abort.** Sau deadlock hoặc serialization failure, thường cần chạy lại toàn bộ đơn vị công việc từ đầu theo hợp đồng.

**Retry không giới hạn.** Retry storm có thể biến conflict thành livelock. Đặt giới hạn, backoff và kết quả cuối rõ ràng.

**Bỏ qua lock scope.** Một query có thể khóa nhiều dòng hoặc range do index và isolation. Kiểm tra plan/diagnostic trên engine thực tế.

**Không kiểm tra fairness hoặc progress bound.** Test có thể pass về dữ liệu nhưng request vẫn chờ vô hạn. Bổ sung deadline và quan sát waiter.

**Xem distributed lock có lease là đủ an toàn.** Worker cũ có thể tiếp tục sau khi lease hết hạn. Cần fencing hoặc kiểm tra quyền tại nơi ghi nếu rủi ro yêu cầu.

## 23. Checklist review test khóa và khả năng hoàn thành

- Tài nguyên dùng chung và phạm vi khóa đã được xác định chưa?
- Các lock mode và compatibility có được hiểu theo engine thực tế không?
- Test phân biệt lock conflict/blocking với deadlock chưa?
- Có test lock wait bình thường, commit/rollback của holder và lock timeout chưa?
- Deadlock test có tạo chu trình chờ xác định không?
- Barrier/latch có thay cho sleep tùy tiện không?
- Mỗi transaction có connection/session độc lập không?
- Test có deadline hữu hạn và cleanup khi fail không?
- Deadlock victim có rollback toàn bộ thay đổi trong transaction không?
- Transaction còn lại có thể tiến tiếp và hoàn tất không?
- Retry có chạy lại toàn bộ transaction, có giới hạn và backoff không?
- Side effect bên ngoài có idempotency hoặc cơ chế bù không?
- Optimistic locking có phát hiện stale version và ngăn lost update không?
- Có kiểm tra starvation, livelock hoặc progress bound khi thuộc phạm vi không?
- Distributed lock có kiểm tra lease expiry, owner và fencing token không?
- Isolation level và database version có được ghi lại không?
- Snapshot dữ liệu trước/sau có chứng minh invariant được giữ không?
- Evidence có transaction ID, session ID, lock report và timing không?

## 24. Tự kiểm tra kiến thức

1. Lock conflict khác deadlock ở điểm nào?
2. Một chu trình `T1 → T2 → T1` trong wait-for graph biểu thị điều gì?
3. Vì sao deadlock test không nên luôn kỳ vọng T1 là victim?
4. Làm thế nào phân biệt starvation với blocking thông thường?
5. Optimistic locking ngăn lost update bằng cơ chế nào?
6. Vì sao barrier/latch đáng tin cậy hơn sleep khi điều khiển concurrency test?
7. Sau khi transaction bị chọn làm deadlock victim, cần kiểm tra điều gì trước khi retry?
8. Distributed lock lease hết hạn có thể gây tình huống nào và fencing token giúp gì?

**Gợi ý trả lời:**

1. Lock conflict là yêu cầu khóa không tương thích; deadlock là chu trình chờ khiến các bên trong chu trình không thể tự tiến tiếp.
2. T1 chờ tài nguyên T2 giữ và T2 chờ tài nguyên T1 giữ; chu trình biểu thị deadlock trong mô hình tương ứng.
3. Database có thể chọn victim theo chi phí hoặc thuật toán nội bộ; danh tính không nhất thiết cố định.
4. Blocking có thể kết thúc khi holder nhả khóa; starvation là waiter liên tục không được phục vụ trong khi request khác vẫn tiến.
5. Cập nhật có điều kiện theo version; nếu version đã đổi, update không thành công và ứng dụng xử lý conflict.
6. Barrier/latch đồng bộ theo sự kiện thực tế; sleep chỉ trì hoãn theo thời gian và không bảo đảm thread khác đã đạt trạng thái cần thiết.
7. Xác minh transaction đã rollback, không còn partial change, dữ liệu được đọc lại và retry bắt đầu từ đầu với trạng thái mới.
8. Worker cũ có thể tiếp tục chạy sau khi lease hết hạn và ghi đè worker mới; fencing token giúp tài nguyên đích từ chối thao tác có token cũ.

## 25. Ghi nhớ về xung đột khóa, deadlock và khả năng hoàn thành

- Lock conflict có thể chỉ tạo blocking bình thường; deadlock cần một chu trình chờ.
- Starvation là một request thiếu cơ hội tiến triển; livelock là hoạt động/retry liên tục nhưng không hoàn tất.
- Shared/exclusive lock chỉ là mô hình khái quát; xác minh semantics theo database/runtime thực tế.
- Wait-for graph giúp nhận diện chu trình và điều tra transaction/resource liên quan.
- Lấy khóa theo thứ tự nhất quán, giữ transaction ngắn và đặt timeout giúp giảm rủi ro.
- Deadlock recovery cần rollback victim, giải phóng tài nguyên và retry có giới hạn nếu an toàn.
- Optimistic locking phát hiện cập nhật dựa trên version cũ; test phải chứng minh không có lost update.
- Barrier/latch và session độc lập tạo lịch concurrency có thể tái lập; tránh sleep tùy tiện.
- Kiểm tra cả safety và liveness: dữ liệu đúng và request có thể hoàn tất hoặc thất bại có kiểm soát.
- Với distributed lock, xem xét lease expiry, owner và fencing token.
- Lưu lock report, transaction/session ID, thời gian chờ và snapshot để truy vết nguyên nhân.
