# Thứ tự xử lý, song song hóa và tranh chấp người tiêu thụ

## Mục tiêu và bài toán

Một hệ thống Redis có thể giao message rất nhanh nhưng vẫn tạo trạng thái nghiệp vụ sai nếu các worker hoàn tất không đúng thứ tự. Trong chương **Xử lý thông điệp**, bài này tập trung vào ba câu hỏi:

- Khi nói “giữ thứ tự”, cần giữ thứ tự ở mốc nào và cho đối tượng nào?
- Có thể tăng số consumer đến đâu mà vẫn đúng?
- Khi hai worker cùng tin rằng mình có quyền xử lý, hệ thống nào quyết định thay đổi được chấp nhận?

Ví dụ xuyên suốt là các sự kiện của một đơn hàng:

```text
order-42: phiên bản 1 = CONFIRMED
order-42: phiên bản 2 = PACKED
order-42: phiên bản 3 = SHIPPED
```

Các đơn khác nhau có thể xử lý song song. Với cùng `order-42`, không được để tác động phiên bản 2 bị phiên bản 1 ghi đè sau đó. Nhận lại phiên bản đã hoàn tất cũng không được lặp tác động.

Các ví dụ Redis dùng tập tính năng có trên Redis 6.2 trở lên khi đề cập `XAUTOCLAIM`. Lệnh CLI được nhập trong `redis-cli` trên namespace thử nghiệm riêng. Ví dụ Java minh họa điều phối trong JVM, không thay thế một consumer hoàn chỉnh.

## 1. Có nhiều loại thứ tự khác nhau

### 1.1. Từ nơi tạo sự kiện đến nơi quan sát kết quả

| Loại thứ tự | Câu hỏi cần trả lời |
|---|---|
| Thứ tự nghiệp vụ | Sự kiện nào thực sự đi trước theo quy tắc của đối tượng? |
| Thứ tự ghi | Redis lưu entry A trước hay B trước trong một cấu trúc? |
| Thứ tự giao | Consumer nào nhận A, consumer nào nhận B? |
| Thứ tự bắt đầu | Handler A hay B bắt đầu chạy trước? |
| Thứ tự commit | Tác động A hay B được ghi nhận trước? |
| Thứ tự quan sát | Người dùng hoặc dịch vụ khác nhìn thấy kết quả nào trước? |

Giữ được một hàng trong bảng không tự giữ được các hàng còn lại. Một Stream có ID tăng dần giúp xác định thứ tự entry bên trong Stream; ID đó không tự chứng minh thứ tự nghiệp vụ giữa nhiều producer hoặc giữa các Stream. Xem [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/).

Một timestamp do các máy khác nhau tạo cũng không tự giải quyết quan hệ trước–sau: đồng hồ có thể lệch, message có thể bị trễ, và hai thao tác có thể xảy ra đồng thời. Khi nghiệp vụ có chuỗi chuyển trạng thái, nên mang theo phiên bản hoặc thông tin tiền nhiệm do nguồn có thẩm quyền cấp.

### 1.2. Thứ tự giao không phải thứ tự hoàn tất

```text
Thời gian ->

worker-a: nhận A ---- xử lý chậm ---------------- commit A
worker-b:     nhận B ---- xử lý nhanh --- commit B
```

A được giao trước B nhưng commit sau B. Nếu B đặt trạng thái `PACKED`, còn A sau đó đặt lại `CONFIRMED`, trạng thái cuối cùng bị lùi.

Một lệnh Redis nguyên tử chỉ bảo vệ phần thao tác của lệnh đó. Nó không làm cho toàn bộ quá trình `đọc -> gọi API -> ghi database -> ack` của một worker trở thành một thao tác nguyên tử.

### 1.3. Xác định phạm vi nhỏ nhất phải tuần tự

Có ba yêu cầu khác nhau:

- **Toàn cục:** mọi sự kiện của hệ thống có một thứ tự hoàn tất duy nhất.
- **Theo partition:** các sự kiện trong một phân vùng được áp dụng tuần tự.
- **Theo khóa nghiệp vụ:** sự kiện cùng đơn hàng cần đúng thứ tự; các đơn độc lập được song song.

Yêu cầu toàn cục tạo một điểm tuần tự rất mạnh. Với nhiều hệ thống đơn hàng, giữ thứ tự theo `orderId` là đủ. Tuy nhiên, nếu một tác động liên quan đồng thời đến đơn hàng và tồn kho chung, chỉ tuần tự theo `orderId` chưa bảo vệ tài nguyên tồn kho. Phải xác định bất biến ở nơi dữ liệu được cập nhật.

## 2. Redis cung cấp gì và ứng dụng phải làm gì?

### 2.1. List chia công việc, không tuần tự hóa tác động

Cặp `RPUSH` và `BLPOP` trên một List có thể lấy phần tử theo FIFO. Nhiều consumer chờ cùng List sẽ chia việc; phần tử được pop đã rời List. Xem [BLPOP](https://redis.io/docs/latest/commands/blpop/).

```text
RPUSH demo:jobs job-A job-B
```

Nếu worker A lấy `job-A`, worker B lấy `job-B`, hai tác vụ vẫn có thể hoàn tất ngược nhau. Chuyển sang processing List giúp theo dõi công việc đang làm nhưng không tự tạo lịch thực thi tuần tự theo đối tượng nghiệp vụ.

### 2.2. Pub/Sub không phải hàng đợi chia việc bền

Subscriber đang kết nối nhận các thông báo theo cơ chế Pub/Sub. Nếu mỗi callback đưa tác vụ vào một pool nhiều luồng, thứ tự hoàn tất vẫn có thể đổi. Ngoài ra, Pub/Sub có ngữ nghĩa at-most-once và không giữ lịch sử để subscriber quay lại lấy phần đã bỏ lỡ; xem [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).

Phù hợp với tín hiệu trực tiếp có thể đồng bộ lại từ nguồn chuẩn. Không dựa riêng vào Pub/Sub để áp dụng một chuỗi chuyển trạng thái bắt buộc không được thiếu.

### 2.3. Consumer group chia entry, không gán cố định theo `orderId`

Ví dụ đọc mới:

```text
XREADGROUP GROUP shipping worker-a COUNT 1 STREAMS demo:{orders}:events >
XREADGROUP GROUP shipping worker-b COUNT 1 STREAMS demo:{orders}:events >
```

Các consumer trong group chia entry mới. Redis không tự phân tích field `orderId` để bảo đảm mọi entry của cùng đơn luôn vào một worker. Không giả định round-robin tuyệt đối hoặc tải chia đều tuyệt đối. Xem [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

Hai consumer trong cùng group khác với hai group: mỗi group có tiến độ riêng. Tạo một group cho mỗi worker sẽ làm các worker nhận cùng luồng độc lập, không còn là cách chia một công việc cho một worker.

### 2.4. Pending không phải khóa độc quyền suốt thời gian chạy

Một entry được giao thông thường sẽ được ghi vào Pending Entries List, viết tắt **PEL**. `XCLAIM` hoặc `XAUTOCLAIM` có thể chuyển ownership của entry pending sang consumer khác theo điều kiện phù hợp. Thao tác đó không ngắt handler cũ, không hủy request HTTP đang chạy và không rollback transaction ngoài Redis. Xem [XCLAIM](https://redis.io/docs/latest/commands/xclaim/) và [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

`XACK` nhận key, group và ID; cú pháp không mang một consumer name hoặc owner token để đối chiếu quyền tác động nghiệp vụ. Vì vậy, không dùng việc entry có trong PEL như một hàng rào độc quyền cho hệ thống bên ngoài. Xem [XACK](https://redis.io/docs/latest/commands/xack/).

## 3. Chọn mô hình song song theo hợp đồng

| Mô hình | Mức song song | Ưu điểm | Điều phải giải quyết |
|---|---|---|---|
| Một worker, xử lý xong mới đọc tiếp | Thấp | Dễ hiểu thứ tự trong luồng đã đọc | Head-of-line blocking, phục hồi worker, thứ tự nguồn |
| Một group, nhiều worker tùy ý | Cao khi tác vụ độc lập | Chia tải đơn giản | Trùng, xung đột và đảo thứ tự tác động |
| Chia partition theo khóa nghiệp vụ | Song song giữa partition | Có thể tuần tự trong từng partition | Ownership, rebalance, key nóng và migration |
| Nhiều worker, kiểm tra version khi ghi | Cao tùy dữ liệu | Nơi lưu trạng thái bảo vệ chuyển tiếp | Gap, retry, conflict và idempotency |
| Tác động giao hoán hoặc có thể hợp nhất | Có thể cao | Giảm nhu cầu tuần tự hóa | Phải chứng minh quy tắc hợp nhất đúng nghiệp vụ |

Những lựa chọn này có thể kết hợp. Ví dụ partition theo `orderId` giảm xung đột, còn version check và inbox bảo vệ khi recovery tạo hai worker chồng lấn.

### Tác vụ có thật sự độc lập hoặc giao hoán không?

Hai thao tác cộng vào một bộ đếm có thể đổi thứ tự mà vẫn cho cùng tổng, nếu cập nhật được thực hiện nguyên tử. Nhưng việc xử lý trùng vẫn làm tổng sai. “Không cần thứ tự” không có nghĩa “không cần idempotency”.

Hai thao tác đặt giá trị trạng thái thường không giao hoán. `SET status CONFIRMED` rồi `SET status PACKED` khác kết quả với thứ tự ngược lại. Cần kiểm tra semantics của tác động thay vì chỉ nhìn loại lệnh Redis.

## 4. Partition theo khóa nghiệp vụ

### 4.1. Định tuyến ổn định

Một hàm định tuyến do ứng dụng quy định:

```text
partition = stableHash(orderId) mod P
```

Ví dụ có bốn Stream:

```text
demo:orders:{p00}:events
demo:orders:{p01}:events
demo:orders:{p02}:events
demo:orders:{p03}:events
```

Producer phải dùng cùng quy tắc encoding, hash, cách xử lý số và số partition. Không dùng một hàm hash thay đổi ngẫu nhiên theo tiến trình nếu muốn định tuyến ổn định. Có thể ghi rõ thuật toán và test vector trong hợp đồng giữa các producer.

```mermaid
flowchart LR
    P[Producer có eventId và orderId] --> H[Định tuyến ổn định]
    H --> S0[Stream p00]
    H --> S1[Stream p01]
    H --> S2[Stream p02]
    S0 --> W0[Worker sở hữu p00]
    S1 --> W1[Worker sở hữu p01]
    S2 --> W2[Worker sở hữu p02]
    W0 --> V[Kiểm tra version và idempotency tại nơi ghi]
    W1 --> V
    W2 --> V
```

Cùng `orderId` vào cùng partition giúp tập trung chuỗi sự kiện. Nhưng producer vẫn có thể publish phiên bản 2 trước phiên bản 1 nếu chúng được tạo hoặc chuyển tiếp không đúng thứ tự. Định tuyến đúng không thay thế thứ tự của nguồn.

### 4.2. Một người sở hữu partition là quyết định của ứng dụng

Redis consumer group không tự cung cấp một cơ chế rebalance partition tương đương mọi loại broker khác. Nếu thiết kế yêu cầu một worker xử lý tuần tự mỗi partition, cần bộ điều phối hoặc cấu hình ownership rõ ràng.

Một worker có thể sở hữu nhiều partition. Một partition có thể chứa nhiều `orderId`; nếu xử lý hoàn toàn tuần tự, tác vụ chậm của một đơn có thể chặn các đơn còn lại trong cùng partition.

Ngay cả khi chỉ có một worker chủ động đọc mới, recovery có thể tạo chồng lấn với worker cũ. Cần quy trình chuyển quyền và hàng rào ở nơi ghi dữ liệu khi bất biến quan trọng.

### 4.3. Đổi số partition là thay đổi dữ liệu đang chạy

Nếu đổi `P` trong phép modulo, nhiều key có thể chuyển sang partition khác. Message cũ còn ở partition cũ trong khi message mới đã vào partition mới, cho phép cùng một đơn được xử lý tại hai nơi.

Một phương án migration do người thiết kế lựa chọn có thể gồm:

1. Công bố phiên bản định tuyến mới và ranh giới chuyển đổi.
2. Dừng hoặc kiểm soát luồng sự kiện của đối tượng đang chuyển.
3. Xác nhận phần việc cũ đã được commit hoặc có cơ chế chuyển tiếp rõ ràng.
4. Chuyển ownership và vị trí đọc theo kế hoạch.
5. Mở nhận ở vị trí mới, tiếp tục kiểm tra version và khử trùng.

Không cần áp dụng đúng quy trình này cho mọi hệ thống, nhưng phải có câu trả lời cho các entry đang chờ, đang xử lý và đang retry.

### 4.4. Partition ứng dụng khác hash slot của Redis Cluster

Hash tag `{p00}` đặt các khóa dùng cùng tag vào cùng slot. Nếu cần cập nhật nguyên tử Stream và khóa liên quan của partition, phải thiết kế khóa theo ràng buộc cluster. Tuy nhiên, tất cả Stream có cùng một tag toàn cục sẽ tập trung cùng slot, hạn chế lợi ích phân bố tải. Xem [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Một Stream duy nhất là một key, không tự được chia nội dung sang nhiều shard chỉ vì có nhiều consumer. Partition nghiệp vụ phải được thiết kế riêng với cách cluster bố trí key.

## 5. Kiểm tra version ở nơi ghi trạng thái

### 5.1. Đừng ghi đè chỉ vì đã nhận được sự kiện

Giả sử bảng trạng thái có:

```sql
CREATE TABLE order_projection (
    order_id varchar(200) PRIMARY KEY,
    version bigint NOT NULL,
    status varchar(30) NOT NULL
);
```

Với sự kiện chuyển từ phiên bản 1 sang phiên bản 2, có thể dùng cập nhật có điều kiện:

```sql
UPDATE order_projection
SET version = 2, status = 'PACKED'
WHERE order_id = 'order-42' AND version = 1;
```

Ứng dụng kiểm tra số hàng cập nhật. Nếu có một hàng, chuyển tiếp đã được chấp nhận. Nếu là `0`, cần phân loại thay vì mặc định “đã xử lý”:

| Quan sát sau xung đột | Khả năng cần kiểm tra |
|---|---|
| Đối tượng chưa có | Thiếu dữ liệu khởi tạo hoặc sự kiện tiền nhiệm |
| Version nhỏ hơn phiên bản tiền nhiệm | Có gap hoặc sự kiện tới sớm |
| Version đã bằng phiên bản mới | Có thể là duplicate; cần đối chiếu event ID/bằng chứng |
| Version lớn hơn phiên bản mới | Sự kiện cũ hoặc replay; áp dụng quy tắc nghiệp vụ riêng |
| Version vừa thay đổi bởi worker khác | Xung đột đồng thời; đọc lại hoặc retry transaction |

Đây là mẫu kiểm tra lạc quan. Cần triển khai với isolation và transaction phù hợp của database đang dùng. Nếu có nhiều thay đổi phải hoàn tất cùng nhau, gộp chúng vào cùng transaction.

### 5.2. Version check và idempotency giải quyết hai vấn đề khác nhau

- Version check bảo vệ quan hệ chuyển trạng thái.
- Inbox hoặc ràng buộc duy nhất theo `(handler, eventId)` bảo vệ việc áp dụng lại cùng sự kiện.

Một sự kiện bị publish hai lần có thể có hai Stream entry ID. Dùng entry ID làm toàn bộ khóa khử trùng sẽ không nhận diện được bản sao đó. `eventId` cần ổn định qua retry của producer.

Nếu ghi inbox và trạng thái trong một database có transaction, hai phần cần commit cùng nhau. Marker “đã xử lý” ghi trước rồi crash trước thay đổi nghiệp vụ sẽ làm mất tác động. Ghi marker sau trong một thao tác độc lập lại để cửa sổ lặp tác động.

### 5.3. Phiên bản phải có nghĩa với consumer

Không mặc định `aggregateVersion` luôn tăng đúng một cho mọi message mà handler nhìn thấy. Có hệ thống tăng version cho cả thay đổi không phát sự kiện hoặc consumer chỉ nhận một số loại sự kiện. Khi đó, quy tắc `next = current + 1` có thể chặn các sự kiện hợp lệ.

Cần định nghĩa một trong các hợp đồng:

- Consumer nhận toàn bộ chuỗi và version liên tiếp.
- Message mang `previousVersion` rõ ràng.
- Consumer dùng quy tắc monotonic hoặc snapshot phù hợp, không yêu cầu liên tiếp.

Chỉ được bỏ sự kiện cũ khi semantics cho phép. “Version thấp hơn” không tự chứng minh một email, một tác vụ giao hàng hay một tác động từ xa đã từng hoàn tất.

### 5.4. Có gap thì làm gì?

Có thể giữ entry pending hoặc đưa vào cơ chế chờ có kiểm soát, tìm sự kiện thiếu, đọc snapshot từ nguồn chuẩn, hoặc cách ly để điều tra. Không giữ vô hạn một bản sao trong RAM mà không có giới hạn và đường phục hồi sau restart.

Nếu sự kiện tiền nhiệm đã bị trim, retry nhanh mãi không tái tạo được nó. Phải có chính sách retention và đồng bộ lại tương ứng. Việc ack sự kiện tới sớm chỉ an toàn nếu trách nhiệm xử lý tiếp đã được chuyển sang một nơi bền khác.

## 6. Tranh chấp khi reclaim và worker cũ quay lại

### 6.1. Dòng thời gian dễ gây hiểu nhầm

```text
T0 worker-a nhận event-7, bắt đầu gọi phụ thuộc
T1 worker-a bị pause lâu
T2 event-7 quá idle, worker-b claim
T3 worker-b bắt đầu xử lý event-7
T4 worker-a hoạt động lại và tiếp tục tác động
```

Sau T2, metadata PEL chỉ một owner mới, nhưng vẫn có thể có hai đoạn mã thực thi. Thời gian idle của pending đo từ các thao tác giao/claim liên quan, không phải tiến độ nghiệp vụ từng bước của worker.

Idempotency ở nơi nhận tác động giúp hai lần thử không nhân đôi kết quả. Version check ngăn một phiên bản cũ ghi đè trạng thái mới. Với một tài nguyên cần độc quyền theo thế hệ ownership, có thể cần thêm fencing.

### 6.2. Lease và fencing khác nhau

**Lease** cho phép một worker nắm quyền trong một khoảng thời gian quy ước. **Fencing token** là số thế hệ mà nơi ghi dữ liệu có thể dùng để từ chối request từ chủ cũ.

Ví dụ khái niệm:

```text
worker-a có token 41
worker-b nhận quyền mới với token 42
nơi lưu dữ liệu đã chấp nhận token 42
request tới muộn với token 41 -> bị từ chối
```

Fencing chỉ có tác dụng nếu nơi lưu dữ liệu kiểm tra token nguyên tử cùng thay đổi. Thêm một field `token` vào message rồi không kiểm tra ở đích không tạo ra bảo vệ.

Nguồn cấp token phải đáp ứng yêu cầu đơn điệu và không tái sử dụng qua các lỗi được xét. Không mặc định một bộ đếm Redis bất kỳ sẽ bảo toàn thứ tự qua mọi kiểu failover hoặc khôi phục backup. Cần đánh giá cơ chế lưu bền và ownership thật sự của hệ thống.

### 6.3. Đừng dùng khóa tạm như bằng chứng hoàn tất

Một lệnh `SET lock token NX PX ...` có thể hỗ trợ phối hợp, nhưng worker có thể chạy lâu hơn TTL. Nếu giải phóng khóa, phải kiểm tra owner token thay vì `DEL` vô điều kiện. Các giới hạn thời gian, lỗi và fencing cần được cân nhắc khi dùng khóa phân tán; xem [Distributed Locks with Redis](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/).

Khóa, idempotency, version và fencing có vai trò khác nhau. Tăng TTL không tự chữa được mọi cửa sổ lỗi; giảm TTL không tự làm recovery an toàn hơn.

## 7. Song song hóa trong JVM

### 7.1. Một callback bất đồng bộ có thể phá thứ tự

Mã giả dễ gặp:

```java
for (Message message : batch) {
    executor.submit(() -> handle(message));
}
```

Nếu executor có nhiều luồng, các message cùng `orderId` có thể chạy đồng thời. Dù batch được nhận đúng thứ tự, kết quả vẫn có thể đảo.

Dùng một executor duy nhất giữ tuần tự trong JVM nhưng có thể chặn toàn bộ workload vì một tác vụ chậm. Một phương án trung gian là các lane đơn luồng: cùng key vào cùng lane, khác lane có thể chạy song song.

### 7.2. Ví dụ lane có hàng đợi giới hạn

```java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class KeyedLanes implements AutoCloseable {
    private final ThreadPoolExecutor[] lanes;

    public KeyedLanes(int laneCount, int queueCapacityPerLane) {
        if (laneCount <= 0 || queueCapacityPerLane <= 0) {
            throw new IllegalArgumentException("Positive sizes required");
        }
        lanes = new ThreadPoolExecutor[laneCount];
        for (int i = 0; i < laneCount; i++) {
            lanes[i] = new ThreadPoolExecutor(
                1,
                1,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacityPerLane),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }
    }

    public void execute(String key, Runnable action) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(action);
        int lane = Math.floorMod(key.hashCode(), lanes.length);
        lanes[lane].execute(action);
    }

    @Override
    public void close() {
        for (ThreadPoolExecutor lane : lanes) {
            lane.shutdown();
        }
    }
}
```

Ví dụ dùng một worker cho mỗi lane và queue có giới hạn. Khi đầy hoặc shutdown, `AbortPolicy` báo từ chối để caller xử lý. Quy tắc queue và rejection được mô tả trong [ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).

Giới hạn của đoạn mã cần được giữ rõ:

- Chỉ điều phối bên trong một JVM. Hai JVM vẫn có thể chạy cùng key.
- Tuần tự theo thứ tự được đưa vào lane, không sắp xếp lại theo `aggregateVersion`.
- Các key khác nhau nhưng cùng lane vẫn chặn nhau.
- Một action ném lỗi phải được tầng handler ghi nhận và phục hồi; đoạn mã không tự retry hay ack.
- `close` chỉ yêu cầu shutdown, chưa chờ hoàn tất. Ứng dụng cần chính sách chờ, timeout và dừng có kiểm soát.

Không thay `AbortPolicy` bằng `CallerRunsPolicy` mà vẫn mặc định có tuần tự cùng key: task mới có thể chạy trên luồng caller trong khi lane đang chạy task cũ. Những policy im lặng bỏ task cũng không phù hợp nếu ứng dụng coi submit là đã hoàn tất trách nhiệm.

`Executors.newSingleThreadExecutor` sử dụng hàng đợi không giới hạn theo mô tả API. Nó có thể giữ thứ tự thực thi nhưng không tự bảo vệ bộ nhớ khi producer nhanh hơn handler. Xem [Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html).

### 7.3. Ack theo kết quả, không theo việc đã submit

```text
nhận entry
    -> nhận được chỗ chạy hoặc chỗ chờ có giới hạn
    -> xử lý và commit thành công
    -> XACK
```

Nếu submit bị từ chối, không ack như đã xử lý. Entry đã giao có thể vẫn pending; phải có đường phục hồi cho phần này. Không bắt exception rồi bỏ qua mà không ghi nhận trách nhiệm.

Nếu tác vụ bất đồng bộ, ack batch chỉ được gồm các entry thực sự hoàn tất. Việc một task cuối batch hoàn tất không chứng minh các task đứng trước đều đã thành công.

### 7.4. Đừng để thời gian chờ cục bộ gây reclaim sai

Một entry vào PEL ngay khi được giao, có thể nằm chờ lâu trong queue JVM trước khi handler bắt đầu. Nếu đọc trước quá nhiều, reclaimer có thể coi chính các task đang chờ là quá idle.

Có thể thiết kế admission control để chỉ đọc thêm khi còn năng lực xử lý, giới hạn batch và giới hạn in-flight. Khi đặt ngưỡng reclaim, phải tính cả:

```text
thời gian chờ ở client + thời gian xử lý + độ trễ phụ thuộc + biên gián đoạn
```

Dùng P99 để tham khảo hiệu năng không biến nó thành giới hạn cứng cho mọi tác vụ. Vẫn cần idempotency và bảo vệ ở nơi ghi vì các đuôi trễ bất thường có thể xảy ra.

Với Java client, tách blocking read khỏi tài nguyên kết nối mà request khác cần dùng theo khả năng thư viện. Không chạy I/O dài ngay trên callback hoặc event loop của client. Khi dùng Lettuce, đối chiếu quy tắc kết nối và luồng thực thi trong [tài liệu kết nối](https://redis.io/docs/latest/develop/clients/lettuce/connect/).

## 8. Backpressure, key nóng và giới hạn thông lượng

### 8.1. Thêm worker không luôn làm hệ thống nhanh hơn

Trong mô hình lý tưởng, một lane có thời gian xử lý trung bình 20 ms đạt khoảng 50 tác vụ/giây nếu không có chi phí khác. Tám lane có thể đạt gần 400 tác vụ/giây khi tải phân bố đều và phụ thuộc đủ năng lực. Đây là phép tính ước lượng, không phải benchmark Redis.

Nếu một `orderId` hoặc một nhóm key cùng lane chiếm 300 tác vụ/giây, lane 50 tác vụ/giây vẫn quá tải. Thêm nhiều partition không chia nhỏ một key bắt buộc tuần tự.

Các giới hạn khác gồm pool database, giới hạn API đối tác, tranh chấp cùng row, CPU, bộ nhớ và độ trễ mạng. Tăng consumer quá mức có thể làm thời gian chờ tăng, dẫn đến reclaim nhiều hơn và tạo thêm công việc trùng.

### 8.2. Head-of-line blocking

Một message chậm ở đầu chuỗi có thể chặn message sau. Khi thứ tự là bắt buộc, đây có thể là chi phí đúng cần chấp nhận. Không “giải quyết” bằng cách bỏ qua message lỗi rồi vẫn tuyên bố chuỗi đã được áp dụng đầy đủ.

Có thể chọn: retry có giới hạn, cách ly cả aggregate, cho phép xử lý các aggregate khác, hoặc phục hồi từ snapshot. Quyết định phải dựa vào ý nghĩa nghiệp vụ của phần thiếu.

### 8.3. Đưa message lỗi sang DLQ có thể tạo lỗ hổng thứ tự

Giả sử phiên bản 2 vào DLQ, phiên bản 3 tiếp tục. Nếu phiên bản 3 phụ thuộc phiên bản 2, việc làm rỗng queue chính không đồng nghĩa xử lý đúng.

Cần quy tắc cho aggregate đang bị chặn: dừng chuỗi, lưu phần đến sau ở nơi bền, đồng bộ lại, hoặc cho phép bỏ qua theo một quyết định nghiệp vụ rõ ràng. Khi replay DLQ, vẫn giữ event ID và kiểm tra version để không lặp hoặc làm lùi trạng thái.

## 9. Dừng và chuyển quyền có kiểm soát

Một trình tự shutdown tham khảo:

1. Ngừng nhận thêm entry mới cho phần ownership đang dừng.
2. Để các tác vụ đã nhận hoàn tất trong thời hạn cho phép.
3. Ack những entry đã commit thành công; không ack phần chưa biết kết quả.
4. Đóng tài nguyên theo thứ tự phù hợp.
5. Cho worker kế tiếp đọc pending hoặc claim phần bị bỏ lại theo chính sách.

Nếu quá thời hạn shutdown, worker có thể bị dừng khi tác động đã commit nhưng chưa ack. Đây là lý do recovery cần idempotency dù có shutdown “êm”.

Không xóa consumer hoặc group một cách tùy tiện để dọn giao diện khi còn pending. Phải hiểu tác động của lệnh quản trị lên trách nhiệm xử lý và kiểm tra trên đúng phiên bản Redis.

Khi thay ownership, cần xác định thời điểm worker cũ mất quyền và cách đích ghi dữ liệu từ chối tác động tới muộn. Chỉ sửa bảng phân công ở bộ điều phối không tự dừng được tiến trình cũ.

## 10. Quan sát tranh chấp thay vì chỉ đếm consumer

Có thể bắt đầu bằng:

```text
XINFO GROUPS demo:{orders}:events
XINFO CONSUMERS demo:{orders}:events shipping
XPENDING demo:{orders}:events shipping - + 20
```

Thông tin group, consumer và pending giúp quan sát phân bố công việc. Ý nghĩa của một số trường idle hoặc inactive và trường có sẵn thay đổi theo phiên bản; đối chiếu [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/), [XINFO CONSUMERS](https://redis.io/docs/latest/commands/xinfo-consumers/) và [XPENDING](https://redis.io/docs/latest/commands/xpending/).

Ứng dụng cần đo thêm:

| Chỉ số | Điều có thể phát hiện |
|---|---|
| Thời gian chờ từng lane/partition | Tải lệch hoặc đọc trước quá nhiều |
| Thời gian xử lý và commit | Phụ thuộc chậm, tranh chấp database |
| Số version conflict và gap | Đảo thứ tự, thiếu sự kiện, sai hợp đồng phiên bản |
| Số duplicate bị chặn | Retry, ack timeout hoặc reclaim chồng lấn |
| Số request bị fencing từ chối | Worker cũ tiếp tục sau chuyển quyền |
| Tuổi pending lớn nhất | Công việc bị bỏ lại hoặc aggregate đang bị chặn |
| Tốc độ hoàn tất theo partition | Key nóng, ownership lệch hoặc worker lỗi |
| Queue depth trong JVM | Nguy cơ thiếu bộ nhớ và reclaim do chờ cục bộ |

Không diễn giải “pending bằng 0” thành “mọi tác động ngoài hệ thống đều đúng”: ứng dụng có thể ack quá sớm. Ngược lại, pending tăng không tự có nghĩa Redis chậm; có thể database hoặc worker mới là nút thắt.

Log nên chứa event ID, aggregate ID/version, Stream entry ID, group, consumer và kết quả xử lý. Phân biệt `received`, `started`, `committed`, `acknowledged` để không nhầm số lần nhận với số tác động đã hoàn tất.

## 11. Thực hành quan sát đảo thứ tự và tranh chấp

### 11.1. Tạo chuỗi sự kiện

Trên namespace thử nghiệm chưa có dữ liệu:

```text
XGROUP CREATE demo:{sequence}:events shipping 0 MKSTREAM
XADD demo:{sequence}:events * eventId evt-701 orderId order-42 version 1 status CONFIRMED
XADD demo:{sequence}:events * eventId evt-702 orderId order-42 version 2 status PACKED
```

Ghi lại hai ID Redis trả về. Dùng hai phiên, lần lượt thực hiện:

```text
XREADGROUP GROUP shipping worker-a COUNT 1 STREAMS demo:{sequence}:events >
```

Sau khi A đã nhận, cho B đọc:

```text
XREADGROUP GROUP shipping worker-b COUNT 1 STREAMS demo:{sequence}:events >
```

Giữ A chưa thực hiện tác động. B đã có thể nhận entry thứ hai dù cùng `orderId`. Đây là điều group làm được khi chia việc; nó không tự khóa aggregate.

### 11.2. So sánh hai cách ghi trạng thái

Trong một kho trạng thái mô phỏng:

- Nếu B ghi `PACKED`, sau đó A ghi vô điều kiện `CONFIRMED`, quan sát trạng thái bị lùi.
- Nếu trạng thái khởi tạo ở version 0 và B chỉ được chuyển từ 1 sang 2, lần thử đầu của B phải bị chặn vì thiếu version 1.
- Cho A áp dụng version 1, rồi B thử lại version 2; trạng thái cuối là version 2 và `PACKED`.
- Cho A nhận lại version 1. Kiểm tra inbox/version ngăn lặp tác động hoặc làm lùi trạng thái.

Đây là phép thử quy tắc ghi, không yêu cầu phải dùng đúng một database cụ thể.

### 11.3. Claim không hủy worker cũ

Giữ một entry ở pending và chưa ack. Trong môi trường thử nghiệm, dùng ID thật thay chỗ giữ chỗ:

```text
XCLAIM demo:{sequence}:events shipping worker-b 0 ENTRY_ID_THAT
```

Ngưỡng `0` chỉ dùng để quan sát claim ngay trong bài thực hành, không phải cấu hình vận hành đề xuất. Cho đoạn xử lý A đang giữ tiếp tục chạy sau claim và quan sát rằng Redis không tự ngắt nó. Kiểm tra hai lần thử đi qua cùng hàng rào idempotency/version hoặc fencing ở đích.

### 11.4. Kiểm tra áp lực trong JVM

Đặt queue lane nhỏ và tạo một số tác vụ chậm. Quan sát queue đầy và submit bị từ chối. Kiểm tra consumer không ack entry bị từ chối, có log và có đường nhận lại. Sau đó so sánh phân bố key đều với nhiều message cùng một key để thấy key nóng.

Kết quả cần chứng minh là bất biến nghiệp vụ:

```text
cùng aggregate không bị lùi phiên bản
cùng event không tạo thêm tác động khi giao lại
aggregate độc lập vẫn có thể tiến triển
message chưa hoàn tất vẫn có trách nhiệm phục hồi
```

Số consumer chỉ là một tham số thực thi. Thiết kế đúng cần nối được thứ tự nguồn, phân phối trong Redis, lịch chạy ở JVM và quy tắc chấp nhận thay đổi tại nơi lưu trạng thái.