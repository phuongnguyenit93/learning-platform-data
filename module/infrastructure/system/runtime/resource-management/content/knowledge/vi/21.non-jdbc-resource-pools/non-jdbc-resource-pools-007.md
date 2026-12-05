# Idle eviction, max lifetime và chu kỳ bảo trì pool

Pool tài nguyên ngoài JDBC giữ các resource đắt hoặc có giới hạn để nhiều tác vụ có thể mượn, sử dụng rồi trả lại. Ví dụ gồm kết nối mạng, client/session tới dịch vụ bên ngoài, channel, SSH/SFTP session, object native, buffer đã cấp phát hoặc worker thread. Pool giảm chi phí tạo mới và giới hạn số resource đồng thời, nhưng cũng phải loại bỏ resource cũ, không còn được dùng hoặc không còn khỏe.

Ba cơ chế thường xuất hiện trong pool:

- **Idle eviction:** loại resource đã nằm không trong pool quá lâu hoặc vượt số lượng idle cho phép.
- **Max lifetime:** giới hạn tổng tuổi của resource kể từ lúc được tạo, kể cả khi nó được mượn và trả nhiều lần.
- **Maintenance cycle:** công việc nền chạy định kỳ để kiểm tra, loại bỏ, làm mới và bổ sung resource theo cấu hình.

Các cơ chế này giải quyết vấn đề khác nhau. Idle eviction kiểm soát resource nhàn rỗi và dung lượng giữ sẵn; max lifetime tránh tái sử dụng vô hạn một resource có thể bị server/proxy hoặc hệ điều hành thu hồi; maintenance cycle thực thi chính sách mà không bắt borrower phải tự quét toàn pool. Thiết kế phải phối hợp chúng với ownership, lease đang hoạt động, validation, capacity và shutdown.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học tập trung vào pool tài nguyên ngoài JDBC, cách quản lý idle resource, tuổi thọ tối đa, chu kỳ bảo trì, tránh đóng resource đang được mượn và theo dõi chi phí tạo/đóng resource trong JVM/container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vòng đời resource từ tạo, idle, borrow, return tới eviction.
- Phân biệt idle timeout, max lifetime, validation interval và keepalive.
- Chọn hard idle eviction hoặc soft eviction có giữ minIdle.
- Đánh dấu resource hết tuổi để đóng an toàn khi được trả về.
- Tránh race giữa borrower và maintenance thread.
- Thiết kế maintenance cycle có giới hạn công việc, jitter và xử lý lỗi.
- Bổ sung resource để duy trì minIdle mà không vượt maxTotal.
- Xử lý close failure, validation failure và tạo resource thay thế.
- Áp dụng chính sách phù hợp cho network connection, client, buffer và worker.
- Quản lý shutdown của scheduler và pool.
- Theo dõi idle count, active lease, eviction, lifetime và maintenance lag.

## 1. Vòng đời resource trong pool

Một resource được pool quản lý thường đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Idle: tạo thành công
    Creating --> Closing: tạo xong nhưng pool shutdown
    Idle --> Borrowed: borrower nhận lease
    Borrowed --> Idle: return và còn hợp lệ
    Borrowed --> RetireOnReturn: hết max lifetime / pool shutdown
    RetireOnReturn --> Closing: borrower trả lease
    Idle --> Evicting: idle timeout / max lifetime / unhealthy
    Evicting --> Closed: close hoàn tất
    Closing --> Closed
    Closed --> [*]
~~~

Pool cần phân biệt resource vật lý với lease mà borrower đang giữ. Một entry có thể lưu:

- Resource thực tế.
- Thời điểm tạo.
- Thời điểm được trả về pool gần nhất.
- Thời điểm validation gần nhất.
- Trạng thái hiện tại.
- Cờ retire-on-return.
- Thông tin owner/lease để chẩn đoán.

Các timestamp này không thay thế nhau. Một lần validation thành công không có nghĩa borrower vừa sử dụng resource; không cập nhật idle timestamp chỉ vì maintenance vừa ping resource.

### 1.1. Resource được tạo một lần, sử dụng nhiều lease

Pool có thể tạo sẵn minIdle resource khi khởi động hoặc tạo theo nhu cầu. Khi borrower trả lease, resource quay lại idle queue nếu nó còn khỏe, chưa hết tuổi và pool chưa vượt maxIdle.

Nếu resource không còn phù hợp, pool đóng nó và có thể tạo resource thay thế. Không tái sử dụng object chỉ vì phương thức close chưa được gọi; trạng thái entry phải thể hiện rõ resource đang idle, borrowed, validating, evicting hay closed.

### 1.2. Không phải mọi resource đều phù hợp để pool

Pool phù hợp khi resource có chi phí tạo đáng kể, có lifecycle rõ và có thể tái sử dụng an toàn sau khi reset. Không pool một object chỉ vì việc tạo object có vẻ tốn kém.

Ví dụ:

- Network connection hoặc session có thể được pool nếu protocol và client library hỗ trợ reuse.
- Client object thường nên được tạo theo service lifecycle; không tạo pool client nếu client đã tự quản lý connection pool bên trong.
- Buffer có thể được tái sử dụng qua allocator/pool chuyên dụng nếu có ownership và giới hạn dung lượng.
- Worker thread thường được quản lý bằng ExecutorService; idle thread timeout và core thread policy có semantics riêng.
- Native handle cần API close/release rõ ràng; không dùng một chính sách generic nếu resource có quy tắc riêng.

Không tạo pool lồng nhau mà không tính tổng capacity và thứ tự acquire. Một pool connection có thể nằm trong một pool session khác, khiến resource bị giữ chéo và gây starvation.

## 2. Phân biệt các mốc thời gian

| Cơ chế | Đo từ đâu | Mục đích |
|---|---|---|
| Idle timeout | Từ lần resource được trả về pool gần nhất | Không giữ resource nhàn rỗi quá lâu |
| Max lifetime | Từ lúc resource được tạo | Giới hạn tuổi tổng của resource |
| Validation interval | Từ lần kiểm tra gần nhất | Giảm tần suất health check |
| Keepalive interval | Từ lần keepalive gần nhất | Duy trì resource qua thiết bị mạng có idle timeout |
| Lease timeout | Từ lúc borrower nhận resource | Phát hiện borrower giữ resource quá lâu |
| Acquire timeout | Từ lúc borrower bắt đầu chờ | Giới hạn thời gian chờ resource |
| Maintenance interval | Giữa các lần chạy bảo trì | Điều khiển tần suất quét pool |

Không dùng một timeout cho tất cả các mục đích. Idle timeout không giới hạn thời gian borrower giữ resource. Max lifetime không phải thời gian tối đa của một lease. Validation interval không thay thế keepalive nếu middlebox chủ động đóng kết nối nhàn rỗi.

### 2.1. Dùng monotonic clock để đo elapsed time

Thời gian idle và lifetime là khoảng thời gian trôi qua, không phải thời điểm lịch. Dùng System.nanoTime() hoặc monotonic clock tương đương để so sánh elapsed time.

~~~java
long now = System.nanoTime();
long idleFor = now - entry.returnedAtNanos;
long age = now - entry.createdAtNanos;

boolean idleExpired = idleFor >= idleTimeoutNanos;
boolean lifetimeExpired = age >= maxLifetimeNanos;
~~~

Không dùng LocalDateTime hoặc currentTimeMillis() để đo idle duration vì đồng hồ hệ thống có thể bị chỉnh giờ. Chỉ dùng wall clock cho log hoặc thời điểm lịch cần hiển thị.

### 2.2. Timestamp cần được ghi ở đúng lifecycle boundary

- createdAt: khi resource thực sự được tạo thành công.
- borrowedAt: khi lease được cấp cho borrower.
- returnedAt: khi borrower trả resource và pool nhận lại quyền quản lý.
- validatedAt: khi health check hoàn tất.
- retiredAt: khi pool quyết định resource không được cấp lease mới.

Nếu tạo resource mất vài giây, không ghi createdAt trước khi factory hoàn tất. Nếu validation mất thời gian, không ghi validatedAt trước khi probe kết thúc.

## 3. Idle eviction

Idle eviction loại resource đã nằm trong idle queue quá thời gian cấu hình hoặc khi số idle vượt giới hạn. Mục tiêu là giảm resource giữ sẵn khi tải thấp và tránh giữ những kết nối mà server có thể đã hết hạn.

### 3.1. Hard idle timeout

Hard idle timeout loại resource khi thời gian idle vượt ngưỡng, kể cả khi số idle giảm xuống dưới minIdle. Sau đó pool có thể tạo resource mới để phục hồi minIdle.

Chính sách này phù hợp khi resource idle quá lâu có thể đã bị server/proxy đóng hoặc không còn đáng tin cậy.

### 3.2. Soft idle eviction

Soft eviction chỉ loại resource quá idle nếu số resource idle còn lại vẫn cao hơn minIdle. Mục tiêu là giảm phần dư nhưng vẫn giữ một số resource nóng sẵn sàng cho burst.

Ví dụ:

- minIdle = 3.
- idle hiện tại = 8.
- 5 resource cũ nhất đủ điều kiện soft eviction.
- Sau khi loại 5 resource, pool giữ lại 3 resource idle.

Nếu một resource bị max lifetime hoặc validation xác định là unhealthy, minIdle không được dùng để giữ resource đó. Pool phải loại resource hỏng và cố gắng tạo resource thay thế.

### 3.3. Max idle

maxIdle giới hạn số resource được giữ trong idle queue. Khi borrower trả resource và idle queue đã đủ maxIdle, pool có thể đóng resource vừa trả hoặc resource ít hữu ích nhất theo policy.

maxIdle khác minIdle:

- minIdle là mức pool cố gắng duy trì.
- maxIdle là giới hạn trên cho số resource nhàn rỗi.
- maxTotal là giới hạn tổng resource, gồm cả idle, borrowed và đang tạo/đóng theo cách pool tính capacity.

Phải có quan hệ hợp lý: minIdle không lớn hơn maxIdle, và maxIdle không lớn hơn maxTotal.

### 3.4. Idle eviction không được đóng resource đang mượn

Maintenance thread chỉ được chọn entry còn ở trạng thái idle. Borrower và evictor phải tranh quyền chuyển trạng thái theo một cơ chế atomic hoặc lock.

Nếu borrower chuyển IDLE sang BORROWED trước, evictor không được đóng resource đó. Nếu evictor chuyển IDLE sang EVICTING trước, borrower phải bỏ qua entry và lấy resource khác hoặc chờ tạo mới.

Không duyệt idle queue rồi đóng resource sau khi bỏ lock nếu entry chưa được đánh dấu EVICTING; borrower có thể lấy entry trong khoảng thời gian đó.

## 4. Max lifetime

Max lifetime giới hạn tuổi của resource kể từ khi được tạo. Resource có thể được mượn và trả nhiều lần nhưng vẫn tăng tuổi theo thời gian thực.

Mục đích:

- Thay connection trước khi server/proxy/load balancer đóng nó theo tuổi tối đa.
- Làm mới credential, certificate, DNS route hoặc session state.
- Tránh giữ một resource có thể đã xuống cấp hoặc mang state lâu dài.
- Phân tán việc tạo mới để giảm ảnh hưởng của resource quá cũ.

### 4.1. Max lifetime khác idle timeout

Một resource được sử dụng liên tục có thể không bao giờ vượt idle timeout, nhưng vẫn có thể đạt max lifetime. Ngược lại, resource mới tạo xong rồi nằm idle lâu có thể vượt idle timeout trước khi đạt max lifetime.

Ví dụ:

- Resource tạo lúc 09:00.
- Max lifetime = 60 phút.
- Borrower dùng và trả lúc 09:50.
- Idle timeout = 10 phút.
- Resource đủ điều kiện idle eviction lúc 10:00.
- Dù borrower có mượn lại lúc 09:55, resource vẫn đạt max lifetime lúc 10:00 nếu policy tính từ createdAt.

### 4.2. Soft expiration khi resource đang được mượn

Không nên đóng cưỡng bức resource đang được borrower sử dụng chỉ vì max lifetime đã tới, trừ khi loại resource có API hủy an toàn và policy cho phép.

Một chính sách phổ biến:

1. Maintenance phát hiện entry borrowed đã quá max lifetime.
2. Đánh dấu retireOnReturn.
3. Không cấp lease mới cho entry đó.
4. Borrower hiện tại tiếp tục sử dụng theo contract.
5. Khi borrower trả, pool đóng resource thay vì đưa về idle.
6. Pool tạo resource mới nếu cần duy trì minIdle hoặc capacity.

Đây là soft lifetime eviction. Với resource có nguy cơ mất kết nối hoặc credential hết hạn, có thể cần deadline lease hoặc cancellation rõ ràng; không đóng ngầm resource mà borrower vẫn tưởng đang hợp lệ.

### 4.3. Jitter max lifetime

Nếu tất cả resource được tạo cùng lúc và dùng chung max lifetime, chúng có thể hết hạn đồng thời. Pool sẽ tạo nhiều connection mới cùng lúc, gây spike CPU, TLS handshake, authentication và tải lên server.

Thêm jitter để phân tán thời điểm retirement:

~~~java
long jitter = random.nextLong(maxLifetimeJitterNanos);
long effectiveLifetime = configuredMaxLifetimeNanos - jitter;
~~~

Đảm bảo effective lifetime vẫn dương và thấp hơn giới hạn tuổi tối đa của server/proxy với một khoảng an toàn. Không dùng jitter để kéo dài resource vượt hard limit của upstream.

### 4.4. Max lifetime không thay thế validation

Resource mới tạo vẫn có thể hỏng ngay sau đó do network partition, server restart hoặc credential bị thu hồi. Resource chưa tới max lifetime vẫn có thể unhealthy. Cần validation theo policy phù hợp và xử lý lỗi khi sử dụng.

## 5. Validation và keepalive

Validation và keepalive có mục tiêu liên quan nhưng khác nhau.

### 5.1. Validation kiểm tra khả năng sử dụng

Validation xác định resource có còn hoạt động theo contract hay không. Ví dụ:

- Ping protocol hoặc health request trên network connection.
- Kiểm tra socket/channel chưa đóng và protocol state hợp lệ.
- Gọi health method của client/session.
- Kiểm tra native handle còn hợp lệ nếu API hỗ trợ.

Validation không chứng minh resource sẽ tiếp tục khỏe sau thời điểm kiểm tra. Nó chỉ là một phép kiểm tra tại một thời điểm.

### 5.2. Keepalive duy trì resource qua idle network timeout

Một số firewall, NAT, load balancer hoặc server đóng connection nếu không có traffic trong một khoảng thời gian. Keepalive gửi probe định kỳ để giữ đường kết nối hoặc phát hiện connection chết sớm.

Keepalive tiêu thụ network traffic, CPU và có thể kích hoạt server work. Không bật quá dày cho mọi resource. Chọn interval nhỏ hơn idle timeout của upstream với margin hợp lý và phân tán thời điểm probe.

### 5.3. Validation khi borrow, return hay idle

| Thời điểm | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| On borrow | Phát hiện resource lỗi trước khi giao cho borrower | Tăng latency acquire |
| On return | Phát hiện lỗi sau khi sử dụng | Borrower có thể đã thấy lỗi trước đó |
| While idle | Phát hiện sớm khi không có borrower | Tạo tải nền và cần tránh race với borrow |
| Khi operation lỗi | Có bằng chứng từ lỗi thật | Chỉ phát hiện sau khi đã giao resource |

Không nhất thiết bật mọi chế độ cùng lúc. Chọn theo protocol, chi phí probe và mức độ rủi ro. Validation khi idle phải chuyển entry sang VALIDATING hoặc trạng thái tương đương để borrower không nhận resource trong khi probe.

### 5.4. Validation thất bại

Nếu probe thất bại:

1. Đánh dấu entry không được cấp lease mới.
2. Loại khỏi idle queue hoặc giữ state VALIDATING/EVICTING.
3. Đóng resource.
4. Giảm capacity sau khi close attempt hoàn tất.
5. Tạo resource thay thế theo minIdle/maxTotal và rate limit.
6. Ghi metric và log nguyên nhân.

Không trả resource unhealthy lại vào idle chỉ vì validation exception tạm thời đã bị catch.

## 6. Chu kỳ bảo trì pool

Maintenance cycle là công việc nền chạy định kỳ để kiểm tra idle queue, expiration, validation và capacity. Nó không phải thread phục vụ borrower.

Một cycle có thể thực hiện:

1. Xác định entry idle quá hạn.
2. Xác định entry quá max lifetime.
3. Chọn một số entry idle để validation.
4. Đánh dấu và tách entry cần eviction khỏi queue.
5. Đóng resource bên ngoài lock chính.
6. Bổ sung resource để phục hồi minIdle.
7. Cập nhật metrics, failure counter và maintenance lag.

### 6.1. Tần suất maintenance

Chu kỳ quá dài khiến resource hết hạn nằm trong pool lâu trước khi bị phát hiện. Chu kỳ quá ngắn tạo nhiều lần quét, probe, lock contention và wakeup không cần thiết.

Chọn interval theo:

- Idle timeout và max lifetime.
- Số lượng resource trong pool.
- Chi phí validation/close/create.
- Độ trễ chấp nhận được khi resource hết hạn.
- Khả năng của scheduler và upstream.

Không cần quét mỗi vài mili giây để đạt idle timeout chính xác tuyệt đối. Maintenance interval là độ trễ thực thi policy, không phải deadline của borrower.

### 6.2. Jitter chu kỳ và tránh thundering herd

Nhiều replica khởi động cùng lúc có thể chạy maintenance cùng pha. Nếu mỗi replica cùng validate hoặc retire resource tại cùng thời điểm, database, cache hoặc service ngoài có thể nhận một đợt tải đột biến.

Có thể thêm initial delay hoặc jitter vào maintenance schedule, phân tán max lifetime và giới hạn số entry xử lý trong mỗi cycle.

### 6.3. Giới hạn công việc mỗi cycle

Không nên đóng hoặc validate toàn bộ pool lớn trong một lần nếu thao tác tốn thời gian. Dùng:

- Số entry tối đa mỗi lần quét.
- Thời gian tối đa cho một cycle.
- Timeout cho health check và close nếu API hỗ trợ.
- Một maintenance worker hoặc số worker nhỏ có giới hạn.
- Backoff khi tạo resource thất bại liên tục.

Maintenance thread không được giữ global pool lock trong khi thực hiện network I/O, validation hoặc close chậm.

### 6.4. Không để một exception dừng scheduler mãi mãi

Bao quanh mỗi cycle bằng xử lý lỗi ở ranh giới scheduler. Ghi log/metric, khôi phục trạng thái entry và tiếp tục cycle sau. Không nuốt lỗi mà không quan sát; cũng không để một resource close thất bại làm task định kỳ kết thúc vĩnh viễn.

## 7. Đồng bộ borrower và evictor

Maintenance và borrower cùng truy cập pool state. Nếu không có state transition nguyên tử, các race có thể làm đóng resource đang sử dụng hoặc cấp cùng resource cho hai borrower.

### 7.1. State transition

Một state machine tối thiểu:

| State | Ý nghĩa | Chuyển tiếp hợp lệ |
|---|---|---|
| CREATING | Factory đang tạo resource | IDLE hoặc CLOSING |
| IDLE | Có thể được borrow | BORROWED, VALIDATING, EVICTING |
| BORROWED | Đang có lease | IDLE, RETIRE_ON_RETURN, CLOSING |
| VALIDATING | Maintenance đang kiểm tra | IDLE hoặc EVICTING |
| RETIRE_ON_RETURN | Không cấp lease mới, chờ borrower trả | CLOSING |
| EVICTING | Đã tách khỏi pool, đang đóng | CLOSED |
| CLOSING | Đang đóng resource | CLOSED |
| CLOSED | Không thể tái sử dụng | Không chuyển tiếp |

Không cho phép CLOSED quay lại IDLE. Không cho phép BORROWED chuyển trực tiếp sang IDLE nếu pool đang shutdown hoặc entry đã được đánh dấu retire.

### 7.2. Đánh dấu trước, đóng sau

Một quy trình eviction an toàn:

1. Lấy lock hoặc CAS để xác nhận entry còn IDLE.
2. Chuyển state IDLE sang EVICTING.
3. Gỡ entry khỏi idle queue.
4. Thả lock.
5. Gọi close() bên ngoài lock.
6. Cập nhật state CLOSED, giảm total count và ghi metric.

Nếu close() thất bại, entry vẫn phải bị loại khỏi pool; không đưa lại vào idle. Có thể ghi cleanup failure để operator điều tra resource hệ điều hành còn sót.

### 7.3. Borrower phải kiểm tra entry sau khi lấy khỏi queue

Ngay cả khi entry được lấy từ idle queue, borrower vẫn cần xác nhận state/validity trước khi sử dụng. Nếu entry đã hết hạn hoặc pool đang shutdown, bỏ entry đó và thử lấy entry khác.

Không phát logical lease trước khi transition IDLE sang BORROWED thành công.

## 8. Ví dụ logic eviction định kỳ

Đoạn code sau minh họa ý tưởng cho pool có lock bảo vệ state. Các method factory, metrics và close wrapper được lược giản; production pool cần xử lý thêm interruption, close timeout, creation reservation và shutdown race.

~~~java
enum EntryState {
    IDLE,
    BORROWED,
    RETIRE_ON_RETURN,
    EVICTING,
    CLOSED
}

final class Entry<T extends AutoCloseable> {
    final T resource;
    final long createdAtNanos;
    long returnedAtNanos;
    EntryState state;

    Entry(T resource, long now) {
        this.resource = resource;
        this.createdAtNanos = now;
        this.returnedAtNanos = now;
        this.state = EntryState.IDLE;
    }
}
~~~

Một pass chọn resource hết hạn:

~~~java
List<Entry<Resource>> selected = new ArrayList<>();
long now = System.nanoTime();

poolLock.lock();
try {
    Iterator<Entry<Resource>> iterator = idleEntries.iterator();
    while (iterator.hasNext()) {
        Entry<Resource> entry = iterator.next();

        long age = now - entry.createdAtNanos;
        long idleFor = now - entry.returnedAtNanos;

        boolean lifetimeExpired = age >= maxLifetimeNanos;
        boolean hardIdleExpired = idleFor >= hardIdleTimeoutNanos;
        boolean excessIdle = idleEntries.size() > maxIdle;

        if (lifetimeExpired || hardIdleExpired || excessIdle) {
            iterator.remove();
            entry.state = EntryState.EVICTING;
            selected.add(entry);
        }
    }
} finally {
    poolLock.unlock();
}

for (Entry<Resource> entry : selected) {
    closeOutsidePoolLock(entry);
}
~~~

Đây là pseudocode, không phải một pool hoàn chỉnh. Production implementation phải:

- Áp dụng soft idle eviction và minIdle nếu policy yêu cầu.
- Để max lifetime và validation failure thắng minIdle.
- Không duyệt một snapshot stale mà không xác nhận state.
- Giữ capacity reservation chính xác trong lúc close đang diễn ra.
- Đóng resource ngoài lock.
- Xử lý close exception và giảm total count đúng một lần.
- Bổ sung resource mới có giới hạn để phục hồi minIdle.
- Không chạy hai maintenance pass chồng lấn nếu pool không hỗ trợ.

## 9. Duy trì minIdle và tạo resource thay thế

Sau khi eviction, pool có thể thấp hơn minIdle. Maintenance có thể tạo thêm resource, nhưng phải tính cả resource đang tạo để không vượt maxTotal.

### 9.1. Reserve capacity trước khi tạo

Nếu hai maintenance worker cùng thấy pool thiếu resource, cả hai có thể tạo quá số lượng cần thiết nếu không reserve slot.

Một cách tiếp cận:

1. Tính số slot cần bổ sung từ idle count và minIdle.
2. Dưới lock, reserve slot bằng cách tăng creating count.
3. Thả lock và gọi factory.
4. Khi tạo thành công, chuyển entry vào idle nếu pool vẫn hoạt động.
5. Nếu pool đã shutdown, đóng resource vừa tạo.
6. Khi factory thất bại, giảm creating count và ghi failure.

maxTotal phải tính idle + borrowed + creating + các resource đang closing theo chính sách accounting. Không tính thiếu sẽ làm pool vượt giới hạn trong lúc tạo/đóng đồng thời.

### 9.2. Creation failure và backoff

Nếu upstream đang down, maintenance có thể liên tục tạo resource thất bại, tạo log storm và tiêu thụ CPU. Dùng backoff có giới hạn, circuit breaker hoặc cooldown. Borrower vẫn phải nhận lỗi/timeout rõ ràng nếu không có resource.

### 9.3. Không tạo vô hạn để bù idle eviction

Nếu resource liên tục bị idle-evict rồi tạo lại do cấu hình minIdle/idleTimeout mâu thuẫn, pool sẽ tạo churn. Điều chỉnh minIdle, idle timeout, maintenance interval và upstream limits dựa trên số liệu thực tế.

## 10. Resource-specific policy

Chính sách phải phù hợp với resource được pool. Không áp dụng cùng một lifecycle cho mọi loại.

### 10.1. Network connection và protocol session

Idle eviction có thể giảm connection nhàn rỗi và tránh giữ socket mà server/proxy đã đóng. Max lifetime có thể đặt thấp hơn giới hạn tuổi của load balancer hoặc server.

Validation/keepalive cần tính tới:

- Protocol ping có tạo side effect hay không.
- Connection có đang multiplex nhiều stream không.
- Heartbeat có làm server reset idle timeout không.
- Close connection có an toàn khi borrower đang đọc/ghi không.
- TLS credential/certificate rotation có yêu cầu reconnect không.

Nếu client library tự quản lý connection pool, cấu hình lifecycle ở chính client library; không bọc thêm một pool connection ngoài nếu không có lý do rõ ràng.

### 10.2. HTTP client và connection pool nội bộ

HttpClient thường được tái sử dụng theo service lifecycle và tự quản lý connection. Một pool wrapper quanh HttpClient object không đồng nghĩa quản lý được tuổi thọ từng connection bên trong.

Đặt idle timeout/max lifetime tại layer thực sự sở hữu connection. Đóng một HttpClient có thể ảnh hưởng nhiều exchange; không dùng idle eviction để đóng client đang phục vụ request khác.

### 10.3. Buffer và native memory

Với buffer pool, idle eviction thường trả buffer về allocator hoặc loại buffer khỏi cache để giảm retained memory. Max lifetime có thể không phù hợp nếu buffer là vùng nhớ tái sử dụng vô thời hạn và allocator đã quản lý fragmentation.

Direct ByteBuffer không có một API close portable như SocketChannel. Không gọi reflection/cleaner nội bộ như chính sách generic. Dùng allocator có lifecycle rõ như Netty ByteBuf hoặc pool chuyên dụng, và release theo ownership contract.

### 10.4. Worker thread

ExecutorService quản lý worker thread và queue theo policy riêng. Core thread timeout có thể cho phép worker idle vượt mức core size bị kết thúc; max pool size và keep-alive time điều khiển số thread dư.

Không dùng generic max lifetime để cưỡng bức dừng thread đang chạy task. Nếu muốn retire worker, để executor xử lý sau khi task hoàn tất. Thread giữ ThreadLocal hoặc classloader reference cũng cần cleanup ở task boundary.

### 10.5. SSH/SFTP và session client

Session có thể giữ socket, authentication state, channel và buffer. Idle eviction nên đóng channel con trước session nếu API yêu cầu. Max lifetime có thể làm mới credential hoặc session. Không đóng session khi một operation còn đang chạy; đánh dấu retire-on-return hoặc dùng cancellation được hỗ trợ.

## 11. Maintenance và các timeout khác

Maintenance cycle không thay thế timeout của thao tác.

- Acquire timeout: borrower không chờ pool vô hạn.
- Connect/create timeout: factory không thiết lập resource vô hạn.
- Validation timeout: health check không giữ maintenance thread vô hạn.
- Operation timeout: borrower không giữ lease vô hạn khi I/O treo.
- Lease warning/timeout: phát hiện resource bị mượn quá lâu; không tự ý đóng nếu không an toàn.
- Close timeout: nếu API hỗ trợ, giới hạn thời gian cleanup.
- Shutdown timeout: pool chờ active lease và scheduler trong thời gian hữu hạn.

Timeout nên truyền theo deadline còn lại khi một tác vụ đi qua nhiều bước. Không đặt mỗi bước một timeout dài độc lập khiến tổng thời gian vượt SLO.

## 12. Scheduler và shutdown

Maintenance scheduler thuộc lifecycle của pool. Nếu mỗi pool tạo một scheduler riêng, số thread nền tăng theo số pool; có thể dùng scheduler dùng chung nếu có ownership và isolation phù hợp.

### 12.1. Chạy maintenance với fixed delay

~~~java
ScheduledExecutorService maintenance =
        Executors.newSingleThreadScheduledExecutor(
                runnable -> {
                    Thread thread = new Thread(
                            runnable, "resource-pool-maintenance");
                    thread.setDaemon(true);
                    return thread;
                });

maintenance.scheduleWithFixedDelay(
        this::runMaintenanceSafely,
        initialDelayMillis,
        maintenanceIntervalMillis,
        TimeUnit.MILLISECONDS);
~~~

Fixed delay bắt đầu lần tiếp theo sau khi lần trước kết thúc cộng với delay. Fixed rate cố giữ nhịp theo lịch và có thể gây dồn lịch nếu task chạy lâu. Chọn theo semantics cần thiết và bảo đảm không có cycle chồng lấn ngoài ý muốn.

### 12.2. Shutdown order

Một trình tự thường dùng:

1. Đánh dấu pool không nhận borrow mới.
2. Đánh thức borrower đang chờ để họ nhận lỗi shutdown.
3. Hủy future maintenance chưa chạy và chờ cycle hiện tại kết thúc theo deadline.
4. Đóng resource idle.
5. Đánh dấu borrowed resource retire-on-return; chờ lease active theo grace period.
6. Theo policy, yêu cầu cancellation cho operation còn lại nếu API hỗ trợ.
7. Đóng resource được trả về sau khi pool đã shutdown.
8. Shutdown scheduler và worker tạo/validation do pool sở hữu.
9. Báo cáo resource còn active hoặc close failure.

Không đóng resource đang được mượn chỉ vì scheduler đã dừng. Nếu pool phải force shutdown, contract phải nói rõ borrower có thể nhận lỗi và resource có thể bị đóng cưỡng bức.

### 12.3. Pool dùng scheduler chung

Nếu scheduler dùng chung cho nhiều pool, một pool shutdown không được shutdown toàn bộ scheduler. Scheduler owner cấp cao hơn chịu trách nhiệm dừng nó sau khi mọi pool đã detach task của mình.

## 13. Quan sát và cảnh báo

Theo dõi cả số lượng lẫn thời gian để phân biệt pool thiếu capacity, resource idle quá lâu và maintenance không chạy đúng lịch.

| Metric | Ý nghĩa |
|---|---|
| Total resources | Tổng entry do pool quản lý |
| Active/borrowed | Resource đang có lease |
| Idle | Resource có thể được borrow |
| Creating | Resource đang được factory tạo |
| Evicting/closing | Resource đang bị loại bỏ |
| Acquire waiters | Borrower đang chờ |
| Acquire latency | Thời gian chờ resource |
| Lease duration | Thời gian borrower giữ resource |
| Idle age distribution | Phân bố thời gian resource nằm idle |
| Resource age distribution | Phân bố tuổi kể từ lúc tạo |
| Idle evictions | Số resource bị loại do idle policy |
| Lifetime evictions | Số resource bị retire do max lifetime |
| Validation failures | Số resource không vượt health check |
| Close failures | Số lần cleanup thất bại |
| Creation failures | Số lần factory tạo resource thất bại |
| Maintenance duration/lag | Thời gian và độ trễ của cycle |
| Replacement rate | Tốc độ tạo resource mới thay resource bị loại |

### 13.1. Dấu hiệu cấu hình idle timeout quá thấp

- Eviction và creation rate tăng cao.
- TLS/authentication hoặc handshake latency tăng.
- Pool thường xuyên thấp hơn minIdle.
- CPU và upstream load tăng do tạo resource liên tục.
- Resource bị đóng ngay trước khi burst traffic tiếp theo cần dùng.

### 13.2. Dấu hiệu max lifetime quá cao

- Upstream đóng connection trước khi pool retire.
- Borrower gặp stale connection hoặc lỗi ngay đầu operation.
- Credential/certificate rotation không được áp dụng kịp.
- Nhiều resource già tập trung ở một số worker/replica.

### 13.3. Dấu hiệu maintenance bị nghẽn

- Idle resource quá hạn vẫn tồn tại lâu.
- Maintenance lag tăng.
- Cycle duration vượt interval.
- Validation hoặc close chậm làm worker không xử lý kịp.
- Exception khiến scheduled task ngừng chạy.

## 14. Các lỗi thường gặp

- **Nhầm idle timeout với max lifetime:** một đo thời gian nhàn rỗi, một đo tuổi từ lúc tạo.
- **Đóng resource đang borrowed:** gây lỗi ngẫu nhiên cho borrower.
- **Giữ minIdle bằng cách giữ resource unhealthy:** capacity tối thiểu không quan trọng hơn tính hợp lệ.
- **Evict trước khi đánh dấu state:** borrower có thể lấy resource trong lúc evictor đang đóng.
- **Đóng resource dưới global lock:** mọi borrower/return bị chặn bởi network close chậm.
- **Không reserve capacity khi tạo:** nhiều maintenance worker tạo vượt maxTotal.
- **Validation cập nhật idle timestamp:** resource luôn có vẻ vừa được sử dụng dù chỉ được ping.
- **Bật keepalive quá dày:** tăng network/CPU load và có thể che giấu idle timeout cấu hình sai.
- **Tất cả resource hết hạn cùng lúc:** tạo thundering herd khi reconnect.
- **Maintenance cycle không giới hạn:** quét/validate pool lớn làm nghẽn scheduler.
- **Nuốt exception:** scheduled task có thể dừng hoặc resource leak bị che giấu.
- **Không cleanup resource vừa tạo khi shutdown xảy ra:** tạo xong rồi bị bỏ lại.
- **Dùng max lifetime để giết thread đang chạy:** task bị cắt giữa chừng.
- **Pool lồng nhau không có budget:** resource bị giữ chéo và deadlock/starvation.
- **Dừng scheduler nhưng quên idle resources:** socket/native handle vẫn mở.

## 15. Quy trình thiết kế eviction policy

**1. Xác định resource.** Biết ai tạo, ai sở hữu, close/release có semantics gì và có thể tái sử dụng sau reset hay không.

**2. Xác định upstream limit.** Tìm idle timeout, max age, credential rotation, server maintenance và connection limit.

**3. Đặt capacity.** Xác định minIdle, maxIdle, maxTotal, concurrency và creation rate.

**4. Đặt idle policy.** Chọn hard hoặc soft idle eviction; xác định thời điểm trả resource và cách giữ warm capacity.

**5. Đặt max lifetime.** Thấp hơn upstream hard limit với margin và jitter; xác định retire-on-return cho borrowed resource.

**6. Đặt validation/keepalive.** Chọn on-borrow, on-return hoặc while-idle theo chi phí và protocol.

**7. Thiết kế maintenance.** Đặt interval, jitter, max entries/cycle, worker count và timeout.

**8. Đồng bộ state.** Borrower và evictor phải atomically claim entry; close bên ngoài lock.

**9. Xử lý replacement.** Reserve capacity, giới hạn factory và backoff khi upstream lỗi.

**10. Thiết kế shutdown.** Ngừng admission, dừng scheduler, đóng idle, chờ borrowed và đóng khi return.

**11. Đo lường.** Theo dõi age/idle distribution, eviction, creation, validation, close failure và maintenance lag.

## 16. Checklist vận hành

- [ ] Mỗi resource có owner và close/release contract rõ ràng.
- [ ] Idle timeout, max lifetime, validation và keepalive được cấu hình riêng.
- [ ] minIdle, maxIdle và maxTotal có quan hệ hợp lệ.
- [ ] Hard/soft idle eviction được chọn theo workload.
- [ ] Max lifetime áp dụng từ createdAt, không tính lại khi return.
- [ ] Borrowed resource hết lifetime được retire-on-return hoặc xử lý theo contract an toàn.
- [ ] Maintenance chỉ evict entry đã atomically chuyển khỏi IDLE.
- [ ] Validation không chạy đồng thời với borrower trên cùng entry.
- [ ] Resource được đóng ngoài global pool lock.
- [ ] Close failure không khiến entry quay lại pool.
- [ ] Creation reservation không vượt maxTotal.
- [ ] Factory failure có backoff và metrics.
- [ ] Maintenance cycle có giới hạn thời gian và số entry.
- [ ] Scheduler exception được quan sát và không làm dừng maintenance vĩnh viễn.
- [ ] Jitter giảm reconnect/validation đồng loạt.
- [ ] Timeout của acquire, create, validate, operation và shutdown được phân biệt.
- [ ] Shutdown không để scheduler hoặc idle resource tồn tại.
- [ ] Theo dõi active, idle, age, eviction, creation, close failure và maintenance lag.
- [ ] Đã kiểm thử race borrow/evict, lifetime expiry, validation failure và shutdown.

Idle eviction kiểm soát resource nhàn rỗi, max lifetime giới hạn tuổi từ lúc tạo, còn maintenance cycle thực thi các chính sách đó trong nền. Pool an toàn phải phối hợp state transition nguyên tử giữa borrower và evictor, không đóng resource đang được mượn, reserve capacity khi tạo thay thế và cleanup mọi resource trong shutdown. Theo dõi tuổi, idle duration, eviction rate và maintenance lag giúp điều chỉnh chính sách theo tải thực tế mà không tạo churn hoặc resource leak.
