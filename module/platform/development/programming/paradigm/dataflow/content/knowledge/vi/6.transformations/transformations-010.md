# Loại trùng và quản lý phạm vi ghi nhớ

Trong một pipeline dataflow, cùng một dữ liệu có thể xuất hiện nhiều lần vì producer gửi lại sau timeout, broker phát lại khi consumer khởi động, hoặc hai nhánh hội tụ cùng chuyển một sự kiện. Nếu tác vụ ghi dữ liệu, gửi thông báo hay cộng dồn số liệu thực hiện hiệu ứng mỗi lần nhận được, việc xử lý lặp có thể làm **ghi trùng giao dịch, gửi hai email hoặc tính tổng sai**.

**Loại trùng (deduplication)** là bước nhận diện và xử lý những lần xuất hiện được xem là cùng một sự kiện hoặc cùng một thao tác. Nhưng quyết định loại trùng luôn cần một câu trả lời rõ ràng: *trùng theo tiêu chí nào, trong phạm vi nào và trong bao lâu?*

- **Khóa nhận diện (deduplication key):** định danh dùng để nhận ra các lần xuất hiện thuộc cùng một sự kiện.
- **Trạng thái ghi nhớ (deduplication state):** tập khóa hoặc thông tin được lưu để biết khóa nào đã được xử lý.
- **Phạm vi (scope):** miền dữ liệu mà trạng thái đó áp dụng, ví dụ theo một tenant, tài khoản, partition, cửa sổ thời gian hoặc toàn hệ thống.
- **Thời hạn lưu (retention/TTL):** khoảng thời gian trạng thái còn được dùng để nhận diện lần gửi lặp.
- **Chính sách khi gặp bản ghi trùng:** bỏ qua, trả lại kết quả cũ, cập nhật trạng thái, hoặc chuyển sang luồng kiểm tra tùy nghiệp vụ.

Bài học thuộc chương **Phép biến đổi** của module `DATAFLOW_PROGRAMMING`. Loại trùng không chỉ là một phép lọc record; nó là phép biến đổi **có trạng thái**, cần thiết kế cùng khóa, phạm vi ghi nhớ, vòng đời state, thứ tự, partition, backpressure và khả năng phục hồi.

## 1. Vì sao một sự kiện có thể xuất hiện nhiều lần?

Giả sử producer gửi sự kiện thanh toán `EV-42` đến consumer:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Database
    P->>B: EV-42
    B->>C: EV-42
    C->>DB: Ghi thanh toán
    DB-->>C: Commit thành công
    Note over C,B: Consumer mất kết nối trước khi ack
    B->>C: Phát lại EV-42
    C->>DB: Ghi lại nếu không có dedup
```

Lần phát lại có thể xảy ra dù lần xử lý đầu tiên đã commit thành công. Consumer không biết chắc kết quả chỉ từ việc nó không nhận được acknowledgement. Đây là tình huống thường gặp với mô hình giao hàng **at-least-once**.

Các nguồn tạo bản ghi lặp thường gồm:

1. **Retry ở producer:** gửi lại khi timeout hoặc mất phản hồi.
2. **Redelivery ở broker:** consumer chưa ack, bị dừng hoặc mất kết nối.
3. **Khôi phục từ checkpoint:** hệ thống chạy lại một phần dữ liệu sau lỗi.
4. **Fan-out và fan-in:** hai nhánh có thể cùng chuyển một sự kiện tới một node hội tụ.
5. **Nguồn dữ liệu lặp:** file được nhập lại, client gửi lại request, hoặc upstream phát cùng một event nhiều lần.
6. **Lỗi nghiệp vụ:** cùng một hành động được tạo hai lần với các ID khác nhau.

Không phải mọi bản ghi có nội dung giống nhau đều là trùng. Một khách hàng có thể hợp pháp đặt hai đơn hàng giống hệt nhau; hai cảm biến có thể gửi cùng một giá trị nhiệt độ trong hai thời điểm khác nhau. Vì vậy, so sánh toàn bộ payload hoặc loại các dòng giống nhau một cách máy móc có thể xóa mất dữ liệu hợp lệ.

## 2. Phân biệt trùng vận chuyển, trùng sự kiện và trùng nghiệp vụ

Trước khi chọn thuật toán, cần xác định loại trùng mà node đang xử lý.

| Loại trùng | Dấu hiệu | Ví dụ | Cách nhận diện thường dùng |
|---|---|---|---|
| **Trùng lần giao (delivery duplicate)** | Cùng một message được gửi/phát lại | Broker giao lại `EV-42` | Message ID hoặc event ID ổn định |
| **Trùng sự kiện (event duplicate)** | Hai message biểu diễn cùng sự kiện logic | Producer gửi cùng event qua hai đường | `eventId` do nguồn tạo |
| **Trùng thao tác (operation duplicate)** | Cùng yêu cầu nghiệp vụ được thực hiện lại | Client retry lệnh thanh toán | Idempotency key của request |
| **Trùng theo nội dung (content duplicate)** | Payload giống nhau theo quy tắc chuẩn hóa | Hai file chứa cùng bản ghi | Hash/fingerprint của nội dung đã canonicalize |
| **Trùng theo nghiệp vụ (semantic duplicate)** | Khác ID nhưng được xem là cùng hành động theo quy tắc nghiệp vụ | Hai yêu cầu tạo hóa đơn cho cùng đơn trong một kỳ | Khóa nghiệp vụ và cửa sổ/quy tắc rõ ràng |

Ví dụ hai sự kiện sau có cùng tài khoản và số tiền nhưng có ID khác:

```json
{"eventId":"EV-100","accountId":"AC-7","amountMinor":50000}
{"eventId":"EV-101","accountId":"AC-7","amountMinor":50000}
```

Chúng có thể là hai giao dịch hợp lệ. Nếu yêu cầu là ngăn **retry của cùng request**, dùng `eventId` hoặc idempotency key. Nếu yêu cầu là “mỗi tài khoản chỉ được nhận một khoản phí X trong một kỳ”, đó là một quy tắc nghiệp vụ khác, cần khóa và cửa sổ khác.

**Nguyên tắc:** định nghĩa “cùng một sự kiện” trước khi viết code dedup. Thuật toán chính xác nhưng khóa sai vẫn tạo ra kết quả sai.

## 3. Thiết kế khóa loại trùng

Một khóa dedup tốt cần ổn định qua retry, duy nhất trong phạm vi đã chọn và có thể tái tạo ở mọi consumer cần chia sẻ trạng thái.

Ví dụ event ID:

```text
dedupKey = tenantId + ":" + producerId + ":" + eventId
```

Thêm `tenantId` hoặc `producerId` khi `eventId` chỉ duy nhất bên trong một tenant hay một nguồn. Nếu event ID đã là UUID duy nhất toàn hệ thống theo hợp đồng, các thành phần bổ sung có thể không cần thiết.

### 3.1. Khóa dựa trên định danh

Đây thường là lựa chọn tốt nhất cho retry:

- Producer tạo ID một lần trước lần gửi đầu tiên.
- Mọi lần gửi lại giữ nguyên ID.
- Consumer lưu ID cùng trạng thái xử lý.
- Hai consumer cùng xử lý một sự kiện phải dùng cùng quy tắc tạo khóa.

Không tạo ID mới cho mỗi lần retry; nếu làm vậy, dedup không thể nhận ra hai lần gửi thuộc cùng thao tác.

### 3.2. Khóa dựa trên nội dung

Khi nguồn không cung cấp ID, có thể tạo fingerprint từ một biểu diễn chuẩn hóa của các trường được chọn:

```text
fingerprint = SHA-256(canonical(event fields))
```

Cần định nghĩa `canonical(...)`: thứ tự trường, encoding, cách biểu diễn số, timestamp, null, Unicode và trường nào được đưa vào hash. Nếu hash toàn bộ JSON nguyên bản, hai payload có cùng ý nghĩa nhưng thứ tự key khác nhau có thể cho hash khác nhau.

Hash cũng không thay thế hợp đồng nghiệp vụ. Có thể lưu fingerprint cùng các trường khóa để kiểm tra khi cần; không nên coi mọi hash là bằng chứng tuyệt đối rằng hai nội dung giống nhau vì vẫn tồn tại xác suất va chạm.

### 3.3. Khóa nghiệp vụ

Ví dụ chỉ một hóa đơn được phát hành cho mỗi `orderId` và `invoiceType`:

```text
dedupKey = tenantId + orderId + invoiceType
```

Khóa này có thể ngăn hai request khác ID nhưng cùng tạo một hóa đơn nghiệp vụ. Tuy nhiên, nó chỉ đúng nếu nghiệp vụ thật sự giới hạn một hóa đơn trong phạm vi đó; nếu đơn hàng có thể có nhiều hóa đơn điều chỉnh, khóa cần thêm phiên bản hoặc loại lần phát hành.

| Tiêu chí | Event ID | Fingerprint nội dung | Khóa nghiệp vụ |
|---|---|---|---|
| Mục đích | Nhận diện cùng event | Nhận diện payload tương đương | Ngăn lặp theo quy tắc nghiệp vụ |
| Cần nguồn cung cấp ID | Thường có | Không bắt buộc | Cần các trường nghiệp vụ |
| Nhạy với thay đổi payload | Không, nếu ID giữ nguyên | Có | Phụ thuộc các trường khóa |
| Nguy cơ loại nhầm | Nếu ID bị tái sử dụng | Nếu canonicalization quá rộng | Nếu quy tắc nghiệp vụ đặt sai |
| Ví dụ | `eventId` | Hash record đã chuẩn hóa | `orderId + invoiceType` |

## 4. Phạm vi ghi nhớ quyết định điều gì được xem là trùng

Một dedup state không tồn tại “ở mọi nơi” theo mặc định. Nó chỉ có hiệu lực trong phạm vi nơi trạng thái được lưu và chia sẻ.

```mermaid
flowchart TD
    E["Sự kiện đến"] --> K["Tạo dedup key"]
    K --> S["Tra cứu state"]
    S --> D{"Đã thấy key<br/>trong scope?"}
    D -->|Có| X["Bỏ qua / trả kết quả cũ"]
    D -->|Chưa| I["Ghi key nguyên tử"]
    I --> P["Xử lý nghiệp vụ"]
    P --> O["Phát kết quả"]
```

Một số phạm vi thường gặp:

| Scope | Phạm vi ghi nhớ | Khi phù hợp | Giới hạn |
|---|---|---|---|
| **Trong một lần xử lý** | Một invocation hoặc một batch | Bỏ phần tử lặp ngay trong batch | Không nhận diện retry ở batch khác |
| **Trong một process** | Bộ nhớ của một instance | Pipeline cục bộ, dữ liệu ngắn hạn | Mất khi restart; instance khác không thấy |
| **Theo key/partition** | Một worker hoặc state shard xử lý một nhóm khóa | Streaming theo tài khoản/đơn hàng | Cần bảo đảm cùng key đi đúng partition |
| **Theo window** | Các event trong một cửa sổ thời gian | Loại event lặp trong cửa sổ | Ngoài cửa sổ có thể được nhận lại |
| **Theo session** | Một phiên hoạt động được định nghĩa | Click, tương tác hoặc chuỗi hoạt động theo phiên | Cần quy tắc bắt đầu/kết thúc session |
| **Toàn hệ thống** | Kho trạng thái hoặc ràng buộc dùng chung | Ngăn thao tác lặp trên nhiều instance | Cần tính nguyên tử, khả năng mở rộng và độ bền |

Ví dụ: consumer A và consumer B chạy trên hai máy, mỗi máy có một `HashSet` riêng. Nếu cùng một event được gửi tới cả hai, cả hai đều có thể kết luận “chưa thấy” và cùng xử lý. Dedup trong bộ nhớ từng process **không phải** dedup toàn hệ thống.

Để scope phân tán hoạt động đúng, cần định tuyến các event có cùng khóa về cùng partition/owner, hoặc dùng một kho trạng thái chia sẻ với thao tác kiểm tra và ghi nguyên tử.

## 5. TTL, cửa sổ và vòng đời state

Nếu giữ mọi khóa từ khi hệ thống bắt đầu, state sẽ tăng mãi. Do đó cần một chính sách xác định khi nào khóa hết hiệu lực.

### 5.1. TTL (Time To Live)

TTL quy định thời gian một khóa còn được ghi nhớ. Ví dụ, hệ thống giữ idempotency key 24 giờ; retry cùng request trong khoảng đó được nhận diện là đã xử lý. Sau TTL, cùng key có thể được chấp nhận lại, trừ khi có ràng buộc bền vững khác.

Cần chọn mốc tính TTL:

- **Processing-time TTL:** tính từ lúc consumer nhận/ghi nhớ event.
- **Event-time retention:** dựa trên thời điểm sự kiện xảy ra.
- **Thời hạn nghiệp vụ:** ví dụ idempotency key được giữ đến hết thời hạn retry hoặc vòng đời của một đơn hàng.

Không nên dùng TTL ngắn hơn khoảng thời gian producer/broker có thể phát lại dữ liệu nếu mục tiêu là ngăn mọi retry hợp lệ.

### 5.2. Window dedup

Với luồng sự kiện, có thể chỉ loại trùng trong một cửa sổ:

```text
dedupKey = (accountId, eventId, eventTimeWindow)
```

Hoặc dùng `eventId` làm khóa và giữ nó đến khi cửa sổ đã đủ điều kiện đóng. Cần phân biệt cửa sổ **tumbling**, **sliding** và **session**; chúng định nghĩa phạm vi dữ liệu khác nhau.

### 5.3. Watermark và sự kiện đến muộn

Trong xử lý event time, watermark là tín hiệu tiến độ mà engine dùng để quyết định một phần thời gian có thể được xem là tương đối hoàn tất. Nó không chứng minh rằng sẽ không bao giờ có sự kiện muộn hơn.

Ví dụ window `10:00–10:05` có thể được dọn state khi watermark vượt qua `10:05` cộng với allowed lateness. Nếu một event thuộc cửa sổ đó đến sau khi state đã bị dọn, engine có thể không nhận ra nó là trùng nữa. Chính sách phải xác định: bỏ sự kiện muộn, cập nhật kết quả, gửi vào side output hoặc chấp nhận khả năng trùng.

```mermaid
flowchart LR
    A["Event thuộc 10:00–10:05"] --> W["Window state"]
    W --> M["Giữ dedup keys"]
    M --> T["Watermark vượt end + lateness"]
    T --> C["Đóng window và dọn state"]
```

### 5.4. TTL không phải lúc nào cũng là window

TTL có thể trượt theo từng key (mỗi key có thời điểm hết hạn riêng), trong khi window gom nhiều event theo một ranh giới thời gian chung. Dọn state theo processing-time TTL cũng khác dọn theo event-time watermark. Chọn cơ chế dựa trên ý nghĩa dữ liệu, không chỉ sự tiện lợi của thư viện.

## 6. Bộ nhớ, giới hạn state và eviction

State phải được giới hạn bằng ít nhất một hoặc nhiều tiêu chí:

- **TTL:** xóa khóa quá hạn.
- **Maximum entry count:** giới hạn số khóa đang giữ.
- **Maximum bytes:** giới hạn tổng kích thước ước tính hoặc đo được.
- **Window/partition lifecycle:** dọn theo vòng đời dữ liệu.
- **Backpressure:** giảm tốc khi state hoặc queue gần đầy.
- **Durable store:** lưu state ở kho bền vững khi cần vượt qua restart.

Ví dụ, nếu có 500 event mới mỗi giây và cần giữ mỗi khóa trong 10 phút:

```text
Số khóa đang giữ xấp xỉ:
500 event/s × 600 s = 300.000 khóa
```

Nếu mỗi entry có overhead trung bình 100 byte (chỉ là giả định minh họa), state cần khoảng 30 MB, chưa tính key string, object header, hash table capacity, allocator và dữ liệu phụ. Trong JVM, chi phí thực tế có thể lớn hơn đáng kể.

**Eviction theo LRU** giới hạn số entry bằng cách xóa entry ít được truy cập gần đây nhất. Nhưng LRU có thể xóa một idempotency key vẫn còn trong thời hạn retry; sau đó retry có thể được xử lý lại. Nếu yêu cầu correctness cần giữ khóa ít nhất 24 giờ, eviction do áp lực bộ nhớ không được âm thầm làm ngắn retention đó. Khi không đủ dung lượng, phải có chính sách rõ: backpressure, ghi sang durable store, từ chối tải hoặc cảnh báo vận hành.

### Bloom filter có thể giúp gì?

Bloom filter là cấu trúc xác suất để kiểm tra một phần tử có thể đã xuất hiện:

- Kết quả **definitely not present** có thể dùng để tránh tra cứu state chính trong một số thiết kế.
- Kết quả **possibly present** có thể là false positive; cần kiểm tra kho chính xác nếu không được phép loại nhầm sự kiện hợp lệ.

Bloom filter có thể tiết kiệm chi phí tra cứu, nhưng không nên là nguồn quyết định duy nhất cho dedup chính xác khi false positive sẽ làm mất giao dịch. Bloom filter cũng không tự cung cấp TTL, phân tán state hay bảo đảm nguyên tử.

## 7. Kiểm tra và ghi key phải nguyên tử

Một lỗi cạnh tranh phổ biến:

```text
Consumer A: kiểm tra key EV-42 → chưa có
Consumer B: kiểm tra key EV-42 → chưa có
Consumer A: xử lý và ghi
Consumer B: xử lý và ghi
```

Nếu thao tác “check rồi insert” không nguyên tử, hai worker có thể cùng xử lý một key. Cần một primitive đảm bảo **chỉ một bên thắng**:

- `putIfAbsent` hoặc thao tác compare-and-set trong state store.
- Unique constraint trên cột idempotency key ở database.
- Transaction kết hợp ghi key và ghi kết quả.
- Partition ownership bảo đảm một worker xử lý key tại một thời điểm, cùng cơ chế phục hồi khi đổi owner.

Ngay cả khi thao tác claim key nguyên tử, vẫn phải quyết định **khi nào đánh dấu đã xử lý**. Nếu ghi key trước rồi process crash trước khi hoàn thành nghiệp vụ, lần retry có thể bị loại dù kết quả chưa được commit. Nếu đánh dấu sau khi xử lý nhưng process crash sau commit trước khi ghi key, lần retry có thể lặp hiệu ứng.

Một thiết kế mạnh thường lưu **idempotency key và kết quả nghiệp vụ trong cùng transaction** hoặc dùng sink có thao tác idempotent. Không nên tách chúng thành hai thao tác không có cơ chế phục hồi rồi kỳ vọng dedup tự giải quyết khoảng trống lỗi.

## 8. Dedup khác với idempotency và exactly-once

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi | Vai trò |
|---|---|---|
| **Deduplication** | Đây có phải một event/key đã gặp trong scope này? | Nhận diện hoặc loại lần xuất hiện lặp |
| **Idempotency** | Gọi cùng thao tác nhiều lần có tạo cùng trạng thái cuối như một lần không? | Làm retry an toàn |
| **Exactly-once effect** | Hiệu ứng nghiệp vụ có được áp dụng đúng một lần trong phạm vi đã định không? | Kết quả cuối cùng khi phối hợp delivery, state và sink |

Một thao tác idempotent có thể an toàn khi chạy lặp mà không cần bỏ message: ví dụ đặt trạng thái đơn hàng thành `PAID` thay vì cộng thêm một khoản tiền mỗi lần nhận. Ngược lại, dedup có thể bỏ message lặp dựa trên key, nhưng nếu key sai hoặc state đã hết TTL, hiệu ứng vẫn có thể lặp.

Không thể khẳng định **exactly-once end-to-end** chỉ vì broker hỗ trợ exactly-once trong một phạm vi hoặc stream processor có checkpoint. Cần xem toàn bộ đường đi: nguồn, offset/checkpoint, state store, transaction của sink, external API và khả năng khôi phục. Một email gửi qua dịch vụ ngoài chẳng hạn có thể không tham gia cùng transaction với checkpoint của stream processor.

## 9. Ví dụ Java 17: dedup cục bộ với TTL và giới hạn số key

Ví dụ sau minh họa một deduplicator trong **một JVM**. Nó giữ khóa theo thứ tự được thêm vào, xóa khóa hết TTL và giới hạn số entry. Phương thức `accept` được đồng bộ để thao tác kiểm tra và ghi key là một bước nguyên tử trong instance này.

```java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

public class DedupStateDemo {
    static final class Deduplicator {
        private final long ttlNanos;
        private final int maxEntries;
        private final Map<String, Long> seenAtNanos =
                new LinkedHashMap<>();

        Deduplicator(long ttlNanos, int maxEntries) {
            if (ttlNanos <= 0 || maxEntries <= 0) {
                throw new IllegalArgumentException("TTL và capacity phải dương");
            }
            this.ttlNanos = ttlNanos;
            this.maxEntries = maxEntries;
        }

        // true: key mới được chấp nhận; false: key đã thấy trong scope.
        synchronized boolean accept(String key, long nowNanos) {
            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException("dedup key rỗng");
            }

            // Dọn các key hết TTL.
            Iterator<Map.Entry<String, Long>> iterator =
                    seenAtNanos.entrySet().iterator();
            while (iterator.hasNext()) {
                Map.Entry<String, Long> entry = iterator.next();
                if (nowNanos - entry.getValue() >= ttlNanos) {
                    iterator.remove();
                }
            }

            if (seenAtNanos.containsKey(key)) {
                return false;
            }

            seenAtNanos.put(key, nowNanos);

            // Giới hạn state: xóa key được thêm sớm nhất.
            while (seenAtNanos.size() > maxEntries) {
                Iterator<String> keys = seenAtNanos.keySet().iterator();
                keys.next();
                keys.remove();
            }
            return true;
        }

        synchronized int size() {
            return seenAtNanos.size();
        }
    }

    public static void main(String[] args) {
        long second = 1_000_000_000L;
        Deduplicator dedup = new Deduplicator(
                10 * second, // TTL 10 giây cho demo
                3            // Tối đa 3 key
        );

        System.out.println(dedup.accept("tenant-1:EV-42", 0));
        System.out.println(dedup.accept("tenant-1:EV-42", second));
        System.out.println(dedup.accept("tenant-1:EV-43", 2 * second));
        System.out.println(dedup.accept("tenant-1:EV-44", 3 * second));
        System.out.println("Số key: " + dedup.size());
        System.out.println(dedup.accept("tenant-1:EV-45", 4 * second));
        System.out.println("Số key sau eviction: " + dedup.size());
        System.out.println(dedup.accept("tenant-1:EV-42", 11 * second));
    }
}
```

Lưu thành `DedupStateDemo.java`, chạy `javac DedupStateDemo.java` và `java DedupStateDemo` (Java 17 trở lên). Kết quả mẫu:

```text
true
false
true
true
Số key: 3
true
Số key sau eviction: 3
true
```

**Giải thích kết quả:**

- Lần đầu `EV-42` được chấp nhận; lần thứ hai trong TTL bị nhận diện là trùng.
- `EV-43` và `EV-44` là các key mới.
- Khi thêm `EV-45`, capacity 3 buộc xóa key cũ nhất; trong ví dụ, `EV-42` bị eviction trước khi hết TTL.
- Ở giây thứ 11, `EV-42` được chấp nhận lại vì state của nó đã bị eviction/hết hạn.

**Giới hạn quan trọng:** đây là minh họa state cục bộ, không phải dedup phân tán. Khi JVM restart, map mất toàn bộ; instance khác không nhìn thấy key; việc eviction có thể cho phép retry cũ được xử lý lại. Ví dụ dùng `nowNanos` để minh họa TTL theo thời gian đơn điệu; ứng dụng thật có thể truyền `System.nanoTime()` để đo khoảng thời gian, không dùng đồng hồ wall-clock có thể nhảy. Việc dọn toàn bộ map mỗi lần gọi có chi phí O(n), phù hợp ví dụ nhỏ nhưng cần cấu trúc expiry chuyên dụng khi state lớn.

Nếu yêu cầu giữ idempotency qua restart và nhiều worker, dùng kho state bền vững hoặc database với unique key/transaction phù hợp, đồng thời thiết kế retention dài hơn khoảng retry cần bảo vệ.

## 10. Dedup trong pipeline phân tán

Một pipeline điển hình:

```mermaid
flowchart LR
    S["Event source"] --> P["Partition by key"]
    P --> D["Dedup state"]
    D -->|Mới| W["Business processing"]
    D -->|Đã thấy| X["Skip / return prior result"]
    W --> T["Transactional / idempotent sink"]
```

### Partition theo khóa

Nếu tất cả event có cùng `accountId` cần đi qua cùng một worker, partition theo `accountId` giúp state theo tài khoản được quản lý cục bộ. Tuy nhiên, nếu dedup key là `eventId` toàn cục và cùng event có thể đến từ nhiều partition khác nhau, partition theo `accountId` chỉ hiệu quả khi mọi bản sao giữ cùng account key. Nếu key có thể sai/thiếu, cần xử lý dữ liệu không hợp lệ trước khi partition.

### State store và checkpoint

Với stream processor, state dedup có thể được lưu theo key và khôi phục từ checkpoint. Khi restore, engine cần phối hợp offset nguồn với state để tránh bỏ sót hoặc xử lý lặp ngoài hợp đồng. Checkpoint không tự bảo vệ một side effect bên ngoài nếu sink không tham gia giao dịch hoặc không idempotent.

### Nhiều bản sao cùng key

Nếu hai partition/worker có thể cùng nhận một key, cần cơ chế đồng bộ toàn cục hoặc định tuyến có tính sở hữu. Một `ConcurrentHashMap` trên mỗi worker không giải quyết cạnh tranh giữa các máy. Database unique constraint hoặc conditional write ở kho chung thường là cách đơn giản để tạo điểm thắng nguyên tử, nhưng throughput và contention trên key nóng cần được đánh giá.

### Lỗi và dead-letter

Không phải mọi message trùng đều được bỏ im lặng. Nếu cùng `eventId` nhưng payload khác nhau, đó có thể là lỗi producer hoặc xung đột ID. Nên lưu fingerprint hoặc các trường quan trọng để phát hiện **same key, different payload**, rồi chuyển sang cảnh báo/quarantine thay vì coi là retry hợp lệ.

## 11. Chọn chính sách theo từng loại pipeline

| Tình huống | Khóa/scope gợi ý | Retention | Xử lý khi trùng |
|---|---|---|---|
| Retry API tạo thanh toán | Idempotency key theo tenant + request | Theo thời hạn retry và chính sách nghiệp vụ | Trả lại kết quả đã lưu |
| Broker phát lại event | Event ID theo nguồn/tenant | Ít nhất bằng thời gian có thể redeliver/replay | Bỏ tác động lặp, ack theo hợp đồng |
| Import file định kỳ | File ID + row ID hoặc business key | Theo lịch sử import cần hỗ trợ | Bỏ dòng đã nhập hoặc báo xung đột |
| Telemetry có thể gửi lặp | Device ID + sequence/event ID | Theo retention và độ trễ đến muộn | Bỏ bản sao trong scope |
| Một lần mỗi ngày cho mỗi account | Account ID + ngày nghiệp vụ + loại thao tác | Theo thời hạn nghiệp vụ | Trả kết quả/đánh dấu đã thực hiện |
| Fan-in từ nhiều nhánh | Event ID ổn định xuyên nhánh | Theo lifecycle của luồng hội tụ | Chỉ xử lý một lần sau join |
| Session analytics | Session ID + event ID | Đến khi session/window hết hạn và allowed lateness kết thúc | Bỏ event lặp trong session |

Không sao chép một cấu hình TTL cho mọi pipeline. Retry API có thể chỉ kéo dài vài giờ, trong khi replay từ data lake có thể phát lại dữ liệu nhiều tháng. Nếu yêu cầu ngăn tái thực hiện một hành động nghiệp vụ vĩnh viễn, TTL ngắn trong cache không đủ; cần ràng buộc bền vững tại nơi lưu kết quả nghiệp vụ.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng hash toàn payload làm key mặc định | Loại nhầm hai sự kiện hợp lệ giống nội dung | Chọn event ID hoặc khóa nghiệp vụ theo yêu cầu |
| Producer tạo ID mới mỗi lần retry | Không nhận ra cùng request | Giữ idempotency key xuyên mọi lần gửi |
| State chỉ nằm trong memory từng worker | Hai worker cùng xử lý một event | Partition đúng hoặc state store dùng chung |
| Check rồi insert không nguyên tử | Race condition, xử lý trùng đồng thời | CAS, `putIfAbsent`, unique constraint hoặc transaction |
| TTL ngắn hơn retry/replay horizon | Bản sao đến muộn được coi là mới | Chọn retention theo nguồn phát lại và nghiệp vụ |
| Eviction vì đầy cache mà không báo | Mất khả năng nhận diện key còn hạn | Backpressure, durable state, alert và capacity plan |
| Dọn state theo processing time trong khi nghiệp vụ theo event time | Xử lý sai sự kiện đến muộn | Window/watermark và allowed lateness rõ |
| Đánh dấu key trước khi nghiệp vụ commit | Event lỗi bị bỏ qua vĩnh viễn | Transactional state hoặc trạng thái pending/recovery |
| Ghi nghiệp vụ xong nhưng chưa lưu key | Retry có thể lặp side effect | Cùng transaction hoặc sink idempotent |
| Cùng key nhưng payload khác vẫn bỏ qua | Che giấu xung đột producer | Lưu fingerprint, cảnh báo/quarantine |
| Dùng Bloom filter như quyết định cuối | False positive làm mất event hợp lệ | Dùng như prefilter rồi xác nhận ở store chính xác |

## 13. Quy trình thiết kế node dedup

Trước khi triển khai, hãy trả lời tuần tự:

1. **Đơn vị nào được loại trùng?** Delivery, event, request, record nội dung hay hành động nghiệp vụ?
2. **Khóa nào đại diện cho sự kiện?** Ai tạo khóa, khóa duy nhất trong tenant/source hay toàn cục?
3. **Scope ở đâu?** Batch, process, key/partition, window, session hay toàn hệ thống?
4. **Giữ state bao lâu?** TTL tính theo processing time, event time hay thời hạn nghiệp vụ?
5. **State được giới hạn thế nào?** Số key, byte, TTL, partition, spill-to-disk và backpressure?
6. **Check-and-set có nguyên tử không?** Hai worker cùng nhận key có thể cùng thắng không?
7. **Khi nào ghi nhận thành công?** Trước hay sau commit? Làm sao phục hồi khoảng trống giữa hai thao tác?
8. **Cùng key nhưng khác payload thì sao?** Bỏ qua, cập nhật, báo xung đột hay quarantine?
9. **Khi replay hoặc restart thì sao?** State có được khôi phục cùng offset/checkpoint không?
10. **Quan sát bằng gì?** Duplicate rate, key conflict, state size, eviction, TTL expiration, late events và retry count.

Nên coi node dedup là một **stateful transformation** có hợp đồng đầu vào/đầu ra và vòng đời state, không chỉ là một `filter(event -> seen.add(id))` đặt tùy tiện giữa hai bước.

## 14. Bài tập vận dụng

Một pipeline xử lý lệnh chuyển tiền có các đặc điểm:

- Producer retry cùng request trong tối đa 48 giờ khi không nhận được phản hồi.
- Event có `tenantId`, `requestId`, `accountId`, `amount` và `occurredAt`.
- Consumer chạy trên 4 instance.
- Một số sự kiện có thể được replay từ broker sau khi restore checkpoint.
- Cùng `requestId` nhưng payload khác nhau được xem là lỗi nghiêm trọng.

**Câu hỏi:**

1. Khóa dedup nào phù hợp nếu `requestId` chỉ duy nhất trong một tenant?
2. Dedup state nên nằm trong memory của từng instance hay một cơ chế dùng chung?
3. TTL 1 giờ có đáp ứng retry 48 giờ không?
4. Nếu hai instance cùng nhận key lần đầu, cần cơ chế gì để chỉ một bên thực hiện giao dịch?
5. Nếu key đã tồn tại nhưng payload hash khác, nên làm gì?
6. Vì sao checkpoint của broker/stream processor chưa đủ để khẳng định side effect chuyển tiền được áp dụng đúng một lần?

**Đáp án gợi ý:**

1. `tenantId + requestId`, vì request ID chỉ duy nhất trong tenant.
2. Dùng state dùng chung hoặc phân vùng có ownership chắc chắn; memory cục bộ từng instance không đủ khi cùng key có thể tới nhiều instance và khi restart.
3. Không. TTL phải bao phủ ít nhất khoảng retry 48 giờ và tính thêm độ trễ/replay cần hỗ trợ theo chính sách.
4. Unique constraint hoặc conditional insert/transaction trên idempotency key; việc check và claim phải nguyên tử.
5. Báo xung đột, ghi audit/quarantine và điều tra producer; không coi là retry hợp lệ.
6. Checkpoint chỉ quản lý tiến độ/state trong phạm vi engine. Giao dịch chuyển tiền ở sink phải tham gia transaction hoặc có cơ chế idempotent/đối soát để chống hiệu ứng lặp.

### Ghi nhớ

**Dedup phụ thuộc vào khóa, scope và thời gian ghi nhớ.** Chọn khóa để phản ánh đúng ý nghĩa “cùng sự kiện”; chọn scope để bao phủ mọi worker có thể xử lý bản sao; chọn TTL theo retry, replay và thời hạn nghiệp vụ. State phải được giới hạn mà không âm thầm phá retention, thao tác check-and-set cần nguyên tử, và side effect nên được bảo vệ bằng transaction hoặc idempotency. Chỉ khi các phần này phối hợp với delivery, checkpoint và sink, pipeline mới xử lý bản sao an toàn.
