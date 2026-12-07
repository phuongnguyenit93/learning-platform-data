# Kích hoạt một lần, nhiều lần và xử lý dữ liệu trùng

Trong lập trình **dataflow**, một tác vụ thường được kích hoạt khi dữ liệu và các quan hệ phụ thuộc cần thiết đã sẵn sàng. Tuy nhiên, câu nói “tác vụ chạy khi có dữ liệu” vẫn để ngỏ nhiều vấn đề: **chạy một lần cho cả pipeline, một lần cho mỗi bản ghi, hay chạy lại sau lỗi?** Nếu cùng một sự kiện được chuyển đến hai lần, chương trình có cộng tiền hai lần hay không?

Để vận hành pipeline đúng, cần phân biệt ba việc:

1. **Kích hoạt (*firing/activation*):** điều kiện nào làm một nút xử lý bắt đầu thực hiện một đơn vị công việc?
2. **Phát lại, thử lại và giao nhận (*replay/retry/delivery*):** vì sao cùng dữ liệu có thể đi qua nút nhiều lần?
3. **Tác động lên trạng thái (*effect*):** bao nhiêu lần một sự kiện logic được phép làm thay đổi database, tổng đếm hoặc dịch vụ bên ngoài?

Bài thuộc phần **Ngữ nghĩa thực thi** của `DATAFLOW_PROGRAMMING`: từ đồ thị phụ thuộc, pipeline và lịch thực thi đến cách kiểm soát dữ liệu trùng khi dùng `CompletableFuture`, Reactive Streams hoặc hệ xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích “kích hoạt một lần” **phải gắn với phạm vi**: một lần chạy đồ thị, một tập đầu vào, một khóa/cửa sổ, hay một sự kiện logic.
- Phân biệt **nhiều lần kích hoạt hợp lệ** với **xử lý lại cùng một sự kiện do retry/replay**.
- Phân biệt `at-most-once`, `at-least-once` và `exactly-once` theo **phạm vi bảo đảm**.
- Thiết kế khóa định danh, cơ chế deduplication và thao tác idempotent để hạn chế tác động trùng.
- Phân tích tình huống crash, timeout, ack thất lạc, checkpoint và side effect bên ngoài.
- Viết một ví dụ Java minh họa xử lý một sự kiện logic nhiều lần giao nhận nhưng chỉ cập nhật trạng thái một lần trong **phạm vi bộ nhớ của tiến trình**.

## 2. Các khái niệm cần tách bạch

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Sự kiện logic** | Một biến cố nghiệp vụ được nhận diện bằng định danh ổn định | `paymentId = PAY-42` cho một lần thanh toán |
| **Lần giao nhận (delivery)** | Một bản sao sự kiện tới consumer | Broker giao `PAY-42` lần thứ nhất, rồi giao lại sau timeout |
| **Lần kích hoạt (firing)** | Một lần nút được chạy với bộ dữ liệu/điều kiện đầu vào cụ thể | Operator được gọi khi nhận một delivery |
| **Lần thử thực thi (attempt)** | Một lần thử xử lý công việc, có thể thành công hoặc thất bại | Retry attempt #2 sau khi worker bị ngắt |
| **Tác động (effect)** | Thay đổi quan sát được ở trạng thái hoặc thế giới bên ngoài | Cộng 100 vào số dư, ghi một hàng DB, gửi email |
| **Idempotency** | Lặp lại cùng thao tác nhưng không tạo thêm tác động nghiệp vụ ngoài lần đầu | Ghi nhận `PAY-42` nhiều lần vẫn cộng tiền một lần |
| **Deduplication** | Nhận diện các bản sao trùng theo khóa/quy tắc để chỉ xử lý logic một lần | Bỏ qua delivery thứ hai có cùng `paymentId` |

**Một event có thể được giao hai lần và làm operator chạy hai lần, nhưng tác động nghiệp vụ vẫn chỉ xảy ra một lần.** Ngược lại, không có retry thì một operator vẫn có thể được kích hoạt nhiều lần bởi nhiều event **khác nhau**: đó là hành vi bình thường của một stream.

> Khi nói “exactly once”, cần hỏi tiếp: **exactly once của cái gì, trên phạm vi nào?** Một callback, cập nhật trạng thái nội bộ, kết quả được phát ra hay một giao dịch bên ngoài là các đối tượng bảo đảm khác nhau.

## 3. Khi nào một nút dataflow được kích hoạt?

### 3.1. Dataflow hữu hạn: một lần cho một thể hiện đồ thị

Trong một DAG hữu hạn, giả sử tác vụ `C` cần kết quả của cả `A` lẫn `B`:

```mermaid
flowchart LR
    I[Input của lần chạy R1] --> A[Task A]
    I --> B[Task B]
    A -->|a| C[Task C: combine]
    B -->|b| C
    C --> O[Output R1]
```

Nếu `A`, `B` cùng hoàn thành thành công, scheduler có thể cho `C` chạy **một lần đối với bộ kết quả của lần chạy `R1`**. Đây là ngữ nghĩa thường gặp ở các đồ thị công việc một lần. Nhưng:

- Chạy lại pipeline với đầu vào mới `R2` có thể tạo **lần kích hoạt `C` mới**.
- Một runtime hỗ trợ retry có thể **thử thực thi `C` nhiều lần** ngay trong `R1` nếu attempt trước bị lỗi; điều đó không đồng nghĩa `C` được phép ghi tác động trùng.
- Nếu đồ thị là kiểu **dynamic dataflow** hoặc node có nhiều phiên bản đầu vào, cùng một operator logic có thể tạo nhiều activation khác nhau.

Như vậy, “nút chạy đúng một lần” không phải thuộc tính chung của mọi dataflow. Nó phải được xác định theo **mô hình thực thi và phạm vi của một thể hiện công việc**.

### 3.2. Streaming: kích hoạt nhiều lần là hành vi bình thường

Với `source → filter → map → sink`, stream có thể nhận liên tục `E1`, `E2`, `E3`:

```mermaid
flowchart LR
    E1["E1: đơn #101"] --> V[Validate]
    E2["E2: đơn #102"] --> V
    E3["E3: đơn #103"] --> V
    V --> M[Map: tính amount]
    M --> S[Sink]
```

Một operator `map` có thể được gọi **một lần cho mỗi phần tử được phép đi qua**, hoặc xử lý theo batch/vector tùy runtime. Ba sự kiện khác nhau có thể dẫn đến ba kết quả hợp lệ: đây là **nhiều lần kích hoạt dự kiến**, không phải lỗi trùng dữ liệu.

Với operator có **nhiều đầu vào**, điều kiện kích hoạt phức tạp hơn:

| Cách ghép | Điều kiện tạo đầu ra minh họa |
| --- | --- |
| `zip(A, B)` | Ghép một phần tử từ `A` với một phần tử tương ứng từ `B`; cách ghép phụ thuộc thứ tự phần tử. |
| `combineLatest(A, B)` | Sau khi mỗi nguồn có ít nhất một giá trị, khi một nguồn phát giá trị mới có thể tạo đầu ra từ các giá trị mới nhất. |
| `join` theo khóa/cửa sổ | Ghép các phần tử khớp khóa và điều kiện thời gian; một phần tử có thể tạo 0, 1 hoặc nhiều kết quả. |
| `aggregate` có trạng thái | Cập nhật trạng thái mỗi khi nhận dữ liệu; kết quả phát ở thời điểm nào phụ thuộc trigger, window và chính sách emit. |

**Không thể đếm số lần một nút phát đầu ra chỉ bằng số mũi tên đi vào.** Phải biết quy tắc ghép dữ liệu và kích hoạt của operator. Trong stream, upstream và downstream cũng có thể chạy đồng thời, nên một cạnh không nhất thiết nghĩa là downstream chờ upstream **kết thúc toàn bộ**.

### 3.3. Kích hoạt nhiều lần khác với dữ liệu trùng

Giả sử hệ thống nhận:

```text
10:00  eventId=PAY-42, amount=100    (delivery #1)
10:01  eventId=PAY-43, amount=100    (delivery #1)
10:02  eventId=PAY-42, amount=100    (delivery #2)
```

Ba lần giao nhận có thể làm consumer được gọi ba lần, nhưng chỉ có **hai sự kiện thanh toán logic**: `PAY-42` và `PAY-43`. Hai khoản thanh toán cùng số tiền `100` **không tự động là trùng nhau**. Delivery thứ ba là ứng viên bị loại do có cùng `eventId` với lần đầu.

Nếu hệ thống nhận hai event cùng `eventId` nhưng nội dung **khác nhau**, đó có thể là lỗi producer, vi phạm hợp đồng định danh hoặc cập nhật phiên bản không được biểu diễn đúng; không nên âm thầm chọn một bản ghi theo ý muốn.

## 4. Vì sao cùng một event được giao hoặc xử lý lại?

Giả sử worker nhận `PAY-42`, cập nhật database thành công, nhưng **chưa gửi xác nhận (ack)** tới broker thì mất kết nối:

```mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    B->>W: Giao PAY-42
    W->>D: Cộng 100 vào số dư
    D-->>W: Commit thành công
    Note over W,B: Worker mất kết nối trước khi ack
    B->>W: Giao lại PAY-42
    W->>D: Xử lý cùng event lần nữa?
```

Broker không quan sát được giao dịch DB chỉ qua việc chưa nhận ack. Khi broker **giao lại** để tránh mất sự kiện, chương trình có thể bị cộng tiền hai lần nếu mỗi delivery được xử lý như một sự kiện mới.

Những nguyên nhân phổ biến khác:

1. **Retry ở client hoặc HTTP gateway** sau timeout, dù yêu cầu trước đã được xử lý.
2. **Consumer restart hoặc rebalance**, đọc lại một số message chưa ghi nhận offset/checkpoint.
3. **Task retry** sau lỗi ở worker; dữ liệu đầu vào được tính lại hoặc nạp lại.
4. **Replay chủ động** để tái tạo trạng thái, sửa lỗi hay kiểm thử thuật toán mới.
5. **Producer gửi trùng** sau timeout hoặc khi tự phát hành lại sự kiện.

Trường hợp replay có chủ đích cần xác định mục tiêu: tái dựng **trạng thái mới** từ toàn bộ lịch sử có thể được phép áp dụng các event lần nữa vào một kho dữ liệu mới, nhưng không được vô tình gửi lại email hoặc thu tiền ngoài đời thêm lần nữa.

## 5. Ba ngữ nghĩa giao nhận thông dụng

Các tên dưới đây thường mô tả **delivery** của message hoặc một phạm vi xử lý đã được hệ thống quy định, chứ không tự nói lên mọi side effect trong ứng dụng.

| Ngữ nghĩa | Ý nghĩa trong phạm vi được bảo đảm | Khi có lỗi có thể xảy ra | Đánh đổi |
| --- | --- | --- | --- |
| **At-most-once** | Một message được giao không quá một lần trong phạm vi đó | Có thể **mất message** nếu lỗi trước xử lý | Đơn giản, hạn chế giao trùng, không bảo đảm đủ dữ liệu |
| **At-least-once** | Với các điều kiện vận hành và cơ chế retry đáp ứng, message được giao ít nhất một lần | Có thể **nhận và xử lý lại** message | Cần idempotency/dedup ở consumer hoặc sink |
| **Exactly-once** | Mỗi sự kiện logic có **một tác động logic** trong phạm vi trạng thái/đầu ra được bảo đảm | Attempt thực thi hoặc delivery vẫn có thể lặp | Cần phối hợp trạng thái, checkpoint/transaction và sink phù hợp |

Một hệ thống có thể giao message **at-least-once** nhưng cung cấp **tác động nghiệp vụ một lần** nhờ consumer idempotent. Ngược lại, framework quảng cáo exactly-once cho **trạng thái nội bộ** không có nghĩa một API thanh toán không hỗ trợ idempotency sẽ tự động chỉ thu tiền một lần.

Ví dụ minh họa với event `PAY-42`:

| Lần giao tới consumer | Xử lý ngây thơ `balance += 100` | Xử lý có dedup đúng |
| --- | ---: | ---: |
| Giao lần 1 | +100 | +100 |
| Giao lại lần 2 | +100 | +0 |
| **Tổng tác động** | **+200 (sai)** | **+100 (đúng)** |

**Đặc biệt:** `exactly-once` không nhất thiết là “mã xử lý chỉ chạy vật lý một lần”. Nó thường là bảo đảm **kết quả quan sát được** tương đương một lần áp dụng sự kiện logic, mặc dù có thể có nhiều attempt bên trong.

## 6. Idempotency và deduplication

### 6.1. Hai phương pháp gần nhau nhưng không đồng nhất

Một phép biến đổi `f` có tính idempotent nếu lặp phép đó không đổi kết quả sau lần đầu:

\[
f(f(S,e),e)=f(S,e)
\]

Với `S` là trạng thái và `e` là sự kiện:

- `setStatus(orderId, "PAID")` *có thể* idempotent nếu không gây thêm side effect mỗi lần gọi.
- `balance += 100` **không idempotent**: áp dụng lần thứ hai tiếp tục cộng tiền.
- `append(event)` cũng **không idempotent** nếu mỗi lần gọi thêm một hàng mới mà không có ràng buộc duy nhất.

**Deduplication** là kiểm tra danh tính để quyết định event đã được áp dụng chưa:

```text
nhận event e
    |
    v
kiểm tra khóa eventId + phạm vi consumer
    |
    +-- đã xử lý --> trả kết quả trước / bỏ qua tác động trùng
    |
    +-- chưa xử lý --> áp dụng thay đổi + ghi nhận đã xử lý
```

Nhờ dedup, ta có thể đưa một thao tác **không idempotent tự nhiên** như cộng tiền vào quy trình có **tác động logic idempotent**. Nhưng khối “áp dụng thay đổi + ghi nhận đã xử lý” phải được phối hợp **nguyên tử** trong phạm vi dữ liệu liên quan.

### 6.2. Chọn đúng khóa nhận diện trùng

**Không dedup chỉ dựa trên `amount`, `timestamp` hay nội dung payload giống nhau.** Hai giao dịch hợp lệ có thể có cùng số tiền và thời gian. Khóa dedup nên xuất phát từ danh tính nghiệp vụ hoặc event được thiết kế ổn định:

| Trường hợp | Khóa ứng viên | Ghi chú |
| --- | --- | --- |
| Sự kiện thanh toán | `paymentId` hoặc `eventId` đã được bảo đảm duy nhất | Cần xác định một payment có nhiều event hợp lệ khác nhau không |
| Xử lý lệnh HTTP tạo tài nguyên | `idempotencyKey` do client cung cấp | Thường kết hợp phạm vi tenant/client và so sánh payload |
| Message từ nhiều nguồn | `(source, eventId)` | Tránh trùng ID ở các nguồn khác nhau |
| Một sự kiện được nhiều consumer xử lý | `(consumerName, source, eventId)` | Mỗi consumer có tác động và sổ ghi nhận riêng |
| Tổng hợp có phiên bản | `(entityId, version)` hoặc `(key, window, version)` | Phân biệt cập nhật hợp lệ với delivery lặp |

**Thời gian lưu khóa dedup (retention/TTL)** phải ít nhất đáp ứng khoảng thời gian retry và replay mà hệ thống cam kết. Nếu xóa dấu vết sau 24 giờ nhưng event cũ được giao lại sau 7 ngày, tác động trùng vẫn có thể xảy ra. Với nghiệp vụ tài chính, cần thiết kế thời hạn lưu và kiểm toán theo yêu cầu dữ liệu thực tế; không dùng TTL tùy tiện làm bảo đảm exactly-once.

### 6.3. Ba lỗi triển khai thường gặp

**Lỗi 1: kiểm tra rồi ghi thành hai thao tác rời rạc.**

```text
Worker A: thấy eventId chưa tồn tại
Worker B: thấy eventId chưa tồn tại
Worker A: cộng tiền
Worker B: cộng tiền
```

Hai worker cùng vượt qua bước `if (!seen)` gây **race condition**. Dùng ràng buộc **UNIQUE** kết hợp giao dịch DB, thao tác nguyên tử hoặc cơ chế serialize theo khóa phù hợp.

**Lỗi 2: ghi “đã xử lý” trước khi cập nhật kết quả.** Nếu worker ghi `processed=true` rồi crash trước khi ghi số dư, retry có thể bỏ qua event và làm **mất tác động**.

**Lỗi 3: cập nhật kết quả trước khi ghi “đã xử lý”.** Nếu commit số dư thành công rồi crash trước khi ghi `processed=true`, retry có thể **áp dụng lại tác động**. Cần commit cả dấu vết event và thay đổi nghiệp vụ trong cùng giao dịch, hoặc có giao thức đồng bộ tương đương.

## 7. Mô hình xử lý an toàn với database

Khi consumer cập nhật dữ liệu trong **một database hỗ trợ giao dịch**, một cách triển khai là lưu khóa event đã xử lý trong cùng transaction với cập nhật nghiệp vụ.

```mermaid
flowchart TD
    A[Nhận event PAY-42] --> B[Bắt đầu DB transaction]
    B --> C{Chèn khóa eventId duy nhất}
    C -->|Đã tồn tại| D[Kiểm tra payload, không cộng tiền]
    C -->|Chèn thành công| E[Cập nhật số dư]
    E --> F[Commit cả khóa và số dư]
    D --> G[Kết thúc không tác động trùng]
    F --> H[Ack / ghi nhận offset sau commit]
```

Ví dụ cấu trúc bảng ở PostgreSQL:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    payload_hash  TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE account_balances (
    account_id TEXT PRIMARY KEY,
    balance    BIGINT NOT NULL
);
```

Quy trình cho **một message** (pseudocode dùng cú pháp SQL PostgreSQL):

```sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_id, payload_hash)
VALUES (:consumer, :event_id, :payload_hash)
ON CONFLICT (consumer_name, event_id) DO NOTHING
RETURNING event_id;

-- CHỈ KHI INSERT trả về một hàng:
UPDATE account_balances
SET balance = balance + :amount
WHERE account_id = :account_id;

-- Nếu INSERT không trả hàng: kiểm tra hash/danh tính đã lưu;
-- nếu cùng event thì bỏ qua UPDATE; nếu nội dung khác thì báo lỗi.

COMMIT;
-- Xác nhận message/offset sau khi transaction commit thành công.
```

**Điều kiện bắt buộc của ví dụ:** phần ứng dụng phải kiểm tra kết quả `INSERT` và chỉ chạy `UPDATE` theo nhánh tương ứng; đây không phải script SQL để chạy liền từ đầu đến cuối. Phải bảo đảm tài khoản tồn tại hoặc kiểm tra số hàng được cập nhật; nếu update thất bại thì **rollback** để không đánh dấu event đã xử lý. Nếu worker crash trước commit, transaction rollback và retry có thể thử lại. Nếu crash **sau commit nhưng trước ack**, sự kiện được giao lại nhưng ràng buộc duy nhất chặn cập nhật lần hai.

Các hàng `processed_events` là dữ liệu trạng thái cần được lưu bền vững, backup và quản lý retention. Nếu một consumer có nhiều loại tác động khác nhau, khóa và transaction phải phản ánh đúng **đơn vị nghiệp vụ cần đảm bảo**.

**Ngoại lệ quan trọng:** giao dịch database nói trên không tự làm các thao tác ngoài database trở nên nguyên tử. Nếu trong cùng handler có `sendEmail()` hoặc `chargeCard()` qua HTTP, một transaction DB không thể rollback email đã gửi hay khoản tiền mà nhà cung cấp đã thu.

Đối với tác động bên ngoài, có thể kết hợp:

- **Idempotency key của hệ thống đích**, ví dụ API thanh toán xử lý cùng khóa một cách idempotent theo hợp đồng của họ.
- **Transactional outbox**: ghi thay đổi nghiệp vụ và bản ghi sự kiện cần phát trong cùng transaction DB; một tiến trình khác gửi sự kiện với khả năng retry, còn consumer đích vẫn cần xử lý trùng.
- **Inbox/processed-event ledger** ở từng consumer, cùng với unique key và transaction của tác động cục bộ.
- **Hành động bù trừ (compensation)** khi tác động không thể đảo ngược bằng cùng transaction; cần thiết kế trạng thái, retry và quy trình nghiệp vụ rõ ràng.

Không nên dùng nhãn “exactly-once end-to-end” nếu chưa chứng minh được phạm vi bao gồm producer, broker, consumer, kho trạng thái và mọi sink/side effect liên quan.

## 8. Ví dụ Java 17: consumer chịu được delivery trùng trong một tiến trình

Ví dụ dưới đây mô phỏng một stream có ba delivery nhưng chỉ hai sự kiện logic. Mỗi sự kiện tăng số dư tài khoản theo `amount` và có `eventId` ổn định. `synchronized` bảo vệ thao tác kiểm tra/cập nhật trong cùng đối tượng; `processedEvents` lưu dấu vết để tránh cộng lần hai. Để code dễ chạy, các cấu trúc được giữ hoàn toàn trong bộ nhớ.

```java
import java.util.HashMap;
import java.util.Map;

public class DeduplicatingDataflow {
    record Event(String eventId, String accountId, long amount) {}

    static class Consumer {
        private final Map<String, Event> processedEvents = new HashMap<>();
        private final Map<String, Long> balances = new HashMap<>();

        // Trả true nếu lần gọi này làm thay đổi số dư.
        public synchronized boolean onEvent(Event event) {
            Event previous = processedEvents.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalArgumentException(
                        "Same eventId with different payload: " + event.eventId()
                    );
                }
                return false; // Delivery lại: không cộng lần hai.
            }

            long current = balances.getOrDefault(event.accountId(), 0L);
            long updated = Math.addExact(current, event.amount());
            balances.put(event.accountId(), updated);
            processedEvents.put(event.eventId(), event);
            return true;
        }

        public synchronized long balanceOf(String accountId) {
            return balances.getOrDefault(accountId, 0L);
        }
    }

    public static void main(String[] args) {
        Consumer consumer = new Consumer();
        Event pay42 = new Event("PAY-42", "A-1", 100);
        Event pay43 = new Event("PAY-43", "A-1", 50);

        System.out.println(consumer.onEvent(pay42)); // true
        System.out.println(consumer.onEvent(pay43)); // true
        System.out.println(consumer.onEvent(pay42)); // false: duplicate
        System.out.println(consumer.balanceOf("A-1")); // 150
    }
}
```

Đọc ví dụ theo ngữ nghĩa thực thi:

- `onEvent` được **kích hoạt ba lần** vì có ba delivery.
- Chỉ hai `eventId` khác nhau được **áp dụng vào số dư**; kết quả cuối là `150` thay vì `250`.
- Hai event có `amount` giống nhau vẫn được xử lý riêng nếu có `eventId` khác nhau.
- Nếu event trùng ID nhưng payload khác, chương trình **báo lỗi** để tránh che giấu dữ liệu không nhất quán.

**Giới hạn nghiêm trọng nhưng có chủ đích:** đây là ví dụ **in-memory**, không phải một thiết kế exactly-once có độ bền. Nếu tiến trình restart, hai `Map` đều mất; nếu có nhiều instance, từng instance giữ ledger khác nhau; nếu cần cập nhật database và gọi HTTP cùng nhau, `synchronized` không giải quyết giao dịch xuyên hệ thống. Muốn đạt bảo đảm sau crash hoặc across workers, cần trạng thái bền vững và cơ chế giao dịch/khóa tương ứng như mục 7.

## 9. `CompletableFuture` và Reactive Streams không tự loại bỏ dữ liệu trùng

### 9.1. `CompletableFuture`: hoàn tất một lần, nhưng nghiệp vụ có thể chạy lại

Một `CompletableFuture<T>` đại diện cho **một kết quả hoàn tất** (thành công hoặc lỗi) của future đó. Ví dụ:

```java
CompletableFuture<Long> result = CompletableFuture
    .supplyAsync(() -> calculateAmount(order))
    .thenApply(amount -> amount * 2);
```

Mỗi dependent stage đăng ký ở đây được kích hoạt theo kết quả hoàn tất của stage trước. Tuy nhiên:

- **Tạo một future mới** khi retry là một công việc mới, có thể chạy lại toàn bộ logic nghiệp vụ.
- Một tác vụ có thể bị gọi từ **nhiều request hoặc nhiều phiên chạy pipeline**.
- Gắn **nhiều dependent callback** vào cùng một future tạo nhiều callback, mỗi callback có tác động riêng nếu được thiết kế như vậy.
- Nếu `supplyAsync` gọi database hoặc HTTP, việc future hoàn tất một lần **không bảo đảm** hệ thống đích chỉ nhận một yêu cầu logic trong toàn bộ vòng đời ứng dụng.

Chỉ nên dựa vào future để biểu diễn **quan hệ phụ thuộc và kết quả bất đồng bộ**, không xem nó là sổ cái phát hiện event trùng.

### 9.2. Reactive Streams: `request(n)` là demand, không phải xác nhận nghiệp vụ

Reactive Streams (trong Java là `java.util.concurrent.Flow` hoặc thư viện triển khai tương thích) dùng `Subscription.request(n)` để subscriber thông báo **nhu cầu nhận tối đa n phần tử bổ sung** theo giao thức. Cơ chế đó liên quan đến **backpressure**: downstream có thể điều tiết tốc độ phát.

`request(n)` **không** có nghĩa là message `n` đã được xử lý bền vững, cũng không tự đưa ra bảo đảm giao nhận exactly-once. Các chính sách retry, replay, redelivery, acknowledgement và ghi trạng thái là **hợp đồng bổ sung** của thư viện/broker và ứng dụng.

Một pipeline stream có thể xử lý cùng `eventId` hai lần nếu nguồn phát lại. Consumer có thể thực hiện `distinct`/dedup theo khóa, nhưng cần xét:

- Operator `distinct` có lưu trạng thái bền vững sau restart hay chỉ trong bộ nhớ?
- Phạm vi dedup là **toàn stream, cửa sổ thời gian hay subscription cụ thể**?
- Dữ liệu trùng sau khi trạng thái dedup bị xóa có thể xuất hiện lại không?
- Với nhiều partition, cùng ID có đi tới **cùng nơi lưu trạng thái dedup** không?

Trong stream liên tục, dedup vô hạn bằng cách giữ tất cả ID mãi mãi sẽ làm trạng thái tăng không giới hạn. Cần đánh đổi có chủ đích giữa **retention, chi phí lưu trữ và khoảng thời gian chống trùng**.

## 10. Checkpoint, replay và exactly-once state trong dataflow phân tán

Một runtime streaming có thể lưu **checkpoint nhất quán** gồm trạng thái operator và vị trí đã đọc của source. Khi lỗi, nó khôi phục trạng thái rồi đọc lại dữ liệu từ vị trí phù hợp. Các phần tử đã xử lý sau checkpoint nhưng chưa nằm trong checkpoint có thể được **tính lại**.

Ví dụ:

```text
Checkpoint C0: count = 5, sourceOffset = 100
Nhận event ở offset 101  → count trong bộ nhớ = 6
Nhận event ở offset 102  → count trong bộ nhớ = 7
Worker crash trước checkpoint C1
Khôi phục từ C0: count = 5, offset = 100
Replay offset 101, 102  → count = 7
```

Mặc dù hai event đã được **thực thi lại**, state cuối vẫn có thể đúng như xử lý mỗi event một lần nếu checkpoint trạng thái và vị trí source nhất quán. Nhưng nếu worker đã gửi một email ở offset 101 trước crash, replay có thể **gửi lại email** nếu sink không có idempotency hoặc cơ chế commit phối hợp.

Các điều kiện cần xem khi đánh giá lời hứa exactly-once của runtime:

1. **Source có thể replay đáng tin cậy** từ offset/chỉ số đã checkpoint không?
2. **Trạng thái operator và offset** có được snapshot/phục hồi nhất quán không?
3. **Sink** có hỗ trợ commit nguyên tử hoặc cơ chế idempotent phù hợp không?
4. **Side effect bên ngoài** có tham gia giao thức bảo đảm không, hay cần outbox/inbox/idempotency riêng?
5. **Retry, rescaling và lỗi worker** có làm phát lại event giữa nhiều partition/instance không?

Không nên diễn giải exactly-once như “không bao giờ thấy event trùng trong logs”. Đúng hơn, đó là **bảo đảm về kết quả/state** trong phạm vi hệ thống công bố, dưới các giả định mà hệ thống đó hỗ trợ.

## 11. Phân biệt duplicate, late event và out-of-order

Ba vấn đề này có thể cùng xuất hiện nhưng phải xử lý khác nhau:

| Hiện tượng | Dấu hiệu | Cách giải quyết phù hợp |
| --- | --- | --- |
| **Duplicate** | Hai delivery cùng danh tính sự kiện logic | Dedup/idempotency theo ID và phạm vi xử lý |
| **Out-of-order** | Event phiên bản `v3` đến trước `v2` | Quy tắc version/sequence, buffer hoặc cập nhật có điều kiện |
| **Late event** | Event-time thuộc cửa sổ cũ đến sau khi cửa sổ đã đóng/tạm phát | Watermark, allowed lateness, cập nhật lại kết quả hoặc side output |
| **Hai event hợp lệ cùng payload** | ID khác nhau nhưng dữ liệu giống nhau | Không loại nếu không có quy tắc nghiệp vụ xác định trùng |

Ví dụ, một tài khoản nhận cập nhật `balance=120, version=3` rồi sau đó `balance=100, version=2`. Đây có thể là **out-of-order**, không phải duplicate. Nếu sink chỉ làm `SET balance=100` theo thứ tự nhận, dữ liệu sẽ bị lùi về bản cũ; dùng kiểm tra version có điều kiện hoặc cơ chế xử lý thứ tự mới giải quyết được.

Ngược lại, một event `PAY-42` đến muộn sau 2 ngày vẫn là **cùng sự kiện logic** nếu ID không đổi. Nếu ledger dedup đã hết hạn, một pipeline thiếu chính sách retention sẽ có nguy cơ áp dụng lại event đó.

## 12. Những trường hợp lỗi phải kiểm thử

Một thiết kế chịu được dữ liệu trùng nên được kiểm chứng bằng **kết quả trạng thái quan sát được**, không chỉ bằng số log ghi “đã gọi handler”.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Gửi lại cùng `eventId` và payload | Chỉ một tác động nghiệp vụ; xử lý duplicate đúng chính sách |
| Hai worker đồng thời nhận cùng `eventId` | Một worker thắng thao tác nguyên tử; không cập nhật trùng |
| Crash trước commit | Không lưu “đã xử lý” giả; retry có thể hoàn tất đúng |
| Crash sau commit nhưng trước ack | Retry nhận biết event đã commit, không áp dụng lần hai |
| Trùng `eventId` nhưng payload khác | Phát hiện và xử lý conflict, không âm thầm ghi sai |
| Replay từ checkpoint cũ | State và kết quả cuối tương đương lịch sử xử lý một lần theo phạm vi bảo đảm |
| Duplicate đến sau TTL | Hành vi phù hợp chính sách retention hoặc phát hiện giới hạn của bảo đảm |
| Hai event khác ID nhưng cùng `amount` | Cả hai phải được xử lý nếu là hai nghiệp vụ hợp lệ |
| Update DB thành công nhưng gọi API ngoài lỗi | Có trạng thái retry/compensation/idempotency cho hệ thống đích |

Các chỉ số vận hành nên có gồm `received_messages_total`, `unique_events_applied_total`, `duplicates_skipped_total`, `retries_total`, `idempotency_conflicts_total`, thời gian xử lý, độ trễ consumer, số lượng bản ghi dedup và lỗi commit. Đếm theo `eventId` nhưng tránh gắn **eventId làm label Prometheus** vì cardinality quá cao; ID chi tiết nên nằm trong logs/traces có kiểm soát.

## 13. Bài tập áp dụng

**Tình huống:** một pipeline nhận sự kiện đặt hàng; mỗi đơn hợp lệ được ghi nhận doanh thu đúng một lần. Broker có thể giao lại message khi worker chưa ack. Trong một ca xử lý, consumer nhận theo thứ tự:

| Delivery | `eventId` | `orderId` | `amount` | Ghi chú |
| --- | --- | --- | ---: | --- |
| 1 | `EV-1` | `O-101` | 80 | Lần đầu |
| 2 | `EV-2` | `O-102` | 40 | Lần đầu |
| 3 | `EV-1` | `O-101` | 80 | Giao lại |
| 4 | `EV-3` | `O-103` | 80 | Đơn khác cùng số tiền |
| 5 | `EV-2` | `O-102` | 40 | Giao lại sau reconnect |

Hãy thực hiện:

1. Tính số **delivery**, số **sự kiện logic**, số lần cần **thực sự cập nhật doanh thu** và tổng doanh thu cuối.
2. Vẽ sơ đồ dataflow `broker → validate → dedup → update revenue → ack`, chỉ rõ chỗ cần transaction/đảm bảo nguyên tử.
3. Giả sử worker crash **sau khi cộng doanh thu `EV-2` nhưng trước ack**, giải thích vì sao delivery #5 xuất hiện và cách ngăn cộng lần thứ hai.
4. Đề xuất khóa dedup khi nhiều consumer cùng nhận event và khi hai producer có khả năng phát sinh ID trùng nhau.
5. Mô tả thử nghiệm với **hai worker chạy đồng thời** để chứng minh rằng một kiểm tra `containsKey` rời rạc không đủ.
6. Giải thích vì sao tăng `request(n)` của Reactive Streams hoặc đổi executor của `CompletableFuture` **không tự sửa** lỗi cập nhật doanh thu trùng.

**Đáp án đối chiếu:** có **5 delivery**, **3 sự kiện logic** (`EV-1`, `EV-2`, `EV-3`), **3 lần cập nhật hợp lệ**, và doanh thu **200** (`80 + 40 + 80`). Hai bản sao của `EV-1`/`EV-2` không được cộng lại. Tuy nhiên, `EV-1` và `EV-3` đều có `amount=80` vẫn là **hai sự kiện hợp lệ khác nhau**. Nếu hệ thống ghi doanh thu và ghi dấu vết đã xử lý cùng một transaction, retry sau commit có thể bỏ qua tác động trùng.

## 14. Ghi nhớ

- **Kích hoạt một lần** luôn phải kèm phạm vi cụ thể: một bộ đầu vào, một lần chạy, một khóa/cửa sổ hoặc một future.
- **Kích hoạt nhiều lần** là bình thường với dữ liệu liên tục; chỉ một số lần là **retry/replay của cùng event logic**.
- **At-most-once** có nguy cơ mất message; **at-least-once** có thể giao lại; **exactly-once** phải được đọc theo phạm vi bảo đảm trạng thái/tác động.
- Muốn ngăn tác động trùng, dùng **ID ổn định**, **dedup hoặc idempotency**, và **cập nhật trạng thái nguyên tử/bền vững** trong phạm vi cần bảo vệ.
- `CompletableFuture` hỗ trợ phối hợp kết quả bất đồng bộ, `Reactive Streams` hỗ trợ điều tiết demand; **không công cụ nào tự cam kết exactly-once cho side effect bên ngoài**.

Trong pipeline phân tán, hãy thiết kế để **một sự kiện có thể được xử lý lại mà kết quả nghiệp vụ vẫn đúng**; đây là nền tảng cho retry an toàn, replay, checkpoint và vận hành hệ dataflow đáng tin cậy.
