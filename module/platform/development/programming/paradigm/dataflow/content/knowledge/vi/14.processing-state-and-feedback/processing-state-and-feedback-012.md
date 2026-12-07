# Bảo vệ bất biến và tránh chia sẻ đối tượng có thể sửa đổi

## 1. Vì sao chia sẻ đối tượng có thể sửa đổi nguy hiểm trong dataflow?

Trong **Dataflow Programming**, một kết quả có thể được nhiều nhánh cùng đọc, nhiều actor xử lý bất đồng bộ hoặc được giữ lại trong state qua nhiều lần firing. Nếu các nhánh cùng giữ tham chiếu đến một đối tượng có thể sửa đổi, một nhánh có thể vô tình thay đổi dữ liệu mà nhánh khác đang đọc.

Ví dụ, một event đơn hàng được đưa đồng thời tới ba nhánh: tính doanh thu, kiểm tra rủi ro và gửi thông báo. Nếu cả ba nhánh nhận cùng một object `Order` có các field mutable, nhánh kiểm tra rủi ro có thể chuẩn hóa địa chỉ bằng cách sửa object gốc trong lúc nhánh tính doanh thu đang đọc nó. Kết quả phụ thuộc vào thứ tự thread chạy; cùng một input có thể tạo output khác nhau giữa các lần chạy.

Đây là vấn đề **aliasing** (nhiều tham chiếu cùng trỏ tới một đối tượng), **data race** (nhiều luồng truy cập cùng dữ liệu, trong đó có ít nhất một thao tác ghi mà không có đồng bộ phù hợp) và vi phạm **invariant** (bất biến mà hệ thống yêu cầu luôn đúng).

Bài này thuộc chương **Trạng thái và phản hồi** của module **DATAFLOW_PROGRAMMING**. Ta sẽ tập trung vào cách bảo vệ dữ liệu được chia sẻ, giữ invariant qua các lần chuyển trạng thái và thiết kế ranh giới giữa actor sao cho việc chạy song song không làm thay đổi ý nghĩa của dữ liệu.

Sau bài học, bạn có thể:

1. Nhận diện aliasing và các tình huống data race trong pipeline.
2. Phân biệt immutable object, unmodifiable view, defensive copy và ownership transfer.
3. Thiết kế message bất biến để nhiều nhánh có thể đọc an toàn.
4. Định nghĩa invariant và kiểm tra chúng tại ranh giới nhận dữ liệu, cập nhật state và phát output.
5. Chọn cách quản lý state phù hợp: single-writer, immutable state transition, lock, atomic update hoặc transaction.
6. Sử dụng Java 17 record, collection copy và defensive copy đúng cách.
7. Kiểm thử rằng dữ liệu không bị thay đổi ngoài ý muốn khi graph chạy đồng thời.

## 2. Invariant là gì?

**Invariant** là một điều kiện phải luôn đúng tại những thời điểm mà hệ thống xem state là hợp lệ. Invariant có thể áp dụng cho một object, một actor, một partition hoặc toàn bộ pipeline.

Ví dụ trong hệ thống xử lý đơn hàng:

- Số lượng sản phẩm phải lớn hơn 0.
- Tổng tiền không âm và dùng đúng đơn vị tiền tệ.
- Version state chỉ tăng, không giảm.
- Sequence của event trong cùng một key không đi lùi.
- Một đơn hàng ở trạng thái CANCELLED không được chuyển thẳng sang SHIPPED.
- Tổng số token hoặc số phần tử trong một window không vượt giới hạn đã định.

Invariant giúp ta xác định **trạng thái nào được phép tồn tại**. Nếu một phép biến đổi tạo ra state không thỏa invariant, actor cần từ chối input, phát lỗi có cấu trúc hoặc chuyển event sang luồng cách ly theo hợp đồng.

### 2.1. Invariant cục bộ và invariant liên thành phần

| Phạm vi | Ví dụ | Nơi thường kiểm tra |
|---|---|---|
| Field/object | quantity lớn hơn 0, mã không rỗng | Constructor hoặc factory |
| Message | Event ID hợp lệ, timestamp có giá trị | Ingress adapter |
| Actor state | Sequence tăng đơn điệu | State transition |
| Partition/key | Chỉ một update đang commit cho cùng key | Keyed state owner |
| Graph | Output chỉ phát sau khi mọi input bắt buộc hợp lệ | Operator/transaction boundary |
| Business workflow | Không giao hàng trước khi thanh toán được xác nhận | Domain transition |

Invariant liên thành phần không thể luôn được bảo vệ bằng constructor của một object. Ví dụ “chỉ một actor được ghi state của account tại một thời điểm” cần một quy tắc ownership, partitioning hoặc đồng bộ ở cấp runtime.

### 2.2. Invariant phải đúng tại ranh giới nào?

Một phép biến đổi có thể dùng biến tạm ở trạng thái chưa hoàn chỉnh bên trong hàm, miễn là trạng thái đó không bị luồng khác quan sát và chỉ công bố kết quả sau khi invariant được khôi phục.

Quy tắc thực tế:

1. Kiểm tra input trước khi đưa vào graph.
2. Tạo state kế tiếp trong vùng riêng hoặc dưới cơ chế đồng bộ.
3. Kiểm tra invariant của state kế tiếp.
4. Commit state và output theo một ranh giới nhất quán.
5. Chỉ công bố tham chiếu sau khi object đã hoàn tất và không còn bị sửa.

Nếu publish object trước rồi tiếp tục sửa field, các consumer có thể quan sát một phần dữ liệu hoặc các phiên bản khác nhau của cùng object.

## 3. Aliasing: nhiều nhánh cùng giữ một tham chiếu

Một biến Java kiểu object lưu tham chiếu. Khi gán một biến sang biến khác, thông thường ta sao chép tham chiếu, không sao chép object.

Ví dụ:

```java
Order shared = new Order("O-42", "  Hanoi  ");
Order forRisk = shared;
Order forRevenue = shared;
```

`forRisk` và `forRevenue` cùng trỏ tới một object. Nếu `Order` có setter và nhánh risk gọi `setAddress("Hanoi")`, nhánh revenue cũng nhìn thấy thay đổi đó.

```mermaid
flowchart TD
    E[Order event] --> R[Risk branch]
    E --> V[Revenue branch]
    E --> N[Notification branch]
    R -. same object reference .-> O[(Shared mutable Order)]
    V -. same object reference .-> O
    N -. same object reference .-> O
```

Vấn đề không chỉ xuất hiện khi có nhiều thread. Ngay cả khi chạy tuần tự, một nhánh thay đổi object có thể làm thay đổi input mà nhánh khác dự kiến nhận. Chạy song song làm lỗi khó tái hiện hơn vì thứ tự đọc/ghi có thể thay đổi.

### 3.1. Shallow copy không giải quyết mọi aliasing

Giả sử một object chứa danh sách địa chỉ:

```java
class Customer {
    String id;
    List<Address> addresses;
}
```

Sao chép `Customer` nhưng giữ nguyên `addresses` chỉ tạo bản sao nông (*shallow copy*). Hai Customer vẫn chia sẻ cùng List; ngay cả khi tạo List mới, các phần tử `Address` có thể vẫn là object mutable được dùng chung.

Muốn tách ownership thật sự, cần biết toàn bộ object graph nào có thể sửa đổi. Có thể:

- Dùng các kiểu dữ liệu bất biến ở mọi cấp.
- Sao chép sâu (*deep copy*) những phần mutable.
- Chuyển ownership để chỉ một bên được phép sửa.
- Giữ state sau một API có đồng bộ và không để tham chiếu nội bộ thoát ra.

Không phải lúc nào cũng cần deep copy toàn bộ dữ liệu. Nếu mọi phần tử con đều immutable, sao chép cấu trúc ngoài bằng `List.copyOf` có thể đủ.

## 4. Immutable object, unmodifiable view và defensive copy

Ba khái niệm này thường bị nhầm lẫn:

| Cách tiếp cận | Ý nghĩa | Bảo vệ được điều gì? |
|---|---|---|
| Immutable object | Trạng thái object không đổi sau khi tạo | Nhiều reader có thể chia sẻ cùng object |
| Unmodifiable view | API không cho caller sửa qua view đó | Không ngăn nguồn backing collection bị sửa nơi khác |
| Defensive copy | Tạo bản sao tách khỏi dữ liệu do caller sở hữu | Ngăn thay đổi bên ngoài tác động vào bản sao |
| Ownership transfer | Chuyển quyền sử dụng/sửa cho một bên | Tránh nhiều bên cùng ghi nếu hợp đồng được tuân thủ |

### 4.1. Unmodifiable view không phải immutable snapshot

`Collections.unmodifiableList(source)` trả về view không cho phép sửa qua view. Nhưng nếu một bên khác sửa `source`, view vẫn phản ánh thay đổi đó.

```java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]
```

Nếu cần snapshot cấu trúc tại thời điểm tạo, dùng `List.copyOf(source)`. Tuy nhiên, đây vẫn là bản sao nông: nếu phần tử là object mutable, phần tử đó vẫn có thể thay đổi.

### 4.2. Defensive copy ở cả đầu vào và đầu ra

Khi nhận một collection từ caller, copy nó trước khi lưu vào object. Nếu accessor trả trực tiếp collection nội bộ mutable, caller vẫn có thể thay đổi state sau khi constructor hoàn tất.

Mẫu tổng quát:

```java
public final class Snapshot {
    private final List<String> names;

    public Snapshot(List<String> names) {
        this.names = List.copyOf(names);
    }

    public List<String> names() {
        return names;
    }
}
```

Mẫu này phù hợp vì `String` là immutable. Với `List<MutableItem>`, `List.copyOf` không làm các `MutableItem` trở thành immutable; cần copy hoặc chuyển đổi từng phần tử.

### 4.3. Defensive copy cho array và buffer

Array trong Java có thể sửa đổi dù field tham chiếu được khai báo final. Nếu object lưu `byte[]`, phải clone khi nhận và khi trả ra:

```java
public final class Packet {
    private final byte[] payload;

    public Packet(byte[] payload) {
        this.payload = payload.clone();
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

Không trả mảng nội bộ trực tiếp. Với `ByteBuffer`, `asReadOnlyBuffer()` ngăn ghi qua view đó nhưng không nhất thiết làm vùng nhớ backing bất biến nếu nơi khác vẫn giữ quyền ghi. Hãy kiểm soát ownership của vùng nhớ hoặc sao chép nếu cần snapshot độc lập.

## 5. Java 17: record không tự động làm object graph immutable

Record cung cấp field final, constructor và accessor được sinh tự động. Điều đó giúp mô tả dữ liệu rõ ràng, nhưng **record chỉ bất biến nông**: nếu component là List mutable, array hoặc object mutable, caller vẫn có thể sửa nội dung được tham chiếu.

Ví dụ:

```java
record UnsafeBatch(List<String> values) {}
```

`values` không thể được gán lại qua record accessor, nhưng nếu caller còn giữ List ban đầu thì vẫn có thể thêm hoặc xóa phần tử.

Một record an toàn hơn với phần tử immutable:

```java
record Batch(List<String> values) {
    Batch {
        values = List.copyOf(values);
    }
}
```

Nếu component là danh sách các object mutable, cần chuyển đổi từng phần tử sang kiểu immutable hoặc tạo defensive copy phù hợp. Không nên chỉ thêm final hay đổi class thành record rồi kết luận dữ liệu đã thread-safe.

### 5.1. Các kiểu thường dùng để xây message immutable

- `String`, các wrapper số như `Integer`, `Long`, `Boolean`.
- `Instant`, `LocalDate`, `LocalDateTime` và các kiểu `java.time` immutable.
- Enum.
- Record chỉ chứa các component immutable hoặc đã được bảo vệ bằng defensive copy.
- `List.copyOf`, `Set.copyOf`, `Map.copyOf` với phần tử/key/value immutable.

`Map.copyOf` và `Set.copyOf` cũng chỉ bảo vệ cấu trúc collection. Nếu value hoặc phần tử mutable, trạng thái của chúng vẫn có thể đổi.

### 5.2. Những kiểu cần chú ý

| Kiểu | Rủi ro | Cách xử lý |
|---|---|---|
| `ArrayList`, `HashMap` | Có thể thêm/xóa/sửa | Copy hoặc giữ ownership riêng |
| Array | Phần tử có thể ghi | Clone đầu vào và đầu ra |
| `Date`, `Calendar` | Có API thay đổi trạng thái | Chuyển sang `Instant` hoặc copy |
| `StringBuilder` | Nội dung mutable | Chuyển thành `String` trước khi publish |
| DTO có setter | Caller có thể sửa field | Immutable DTO hoặc mapping sang event record |
| `ByteBuffer` | View read-only có thể chia sẻ backing storage | Quản lý ownership hoặc copy |

## 6. Công bố object an toàn giữa các thread

Một object bất biến chỉ giúp tránh race khi nó được xây dựng hoàn chỉnh và công bố đúng cách. Nếu constructor để `this` thoát ra ngoài trước khi hoàn tất, hoặc object chứa tham chiếu mutable vẫn bị sửa sau khi publish, reader vẫn có thể quan sát trạng thái không mong muốn.

Trong Java, các cơ chế như `ExecutorService.submit`, concurrent queue, `volatile`, synchronized và atomic variable tạo ra các quan hệ *happens-before* theo hợp đồng của chúng. Chúng giúp bảo đảm visibility và thứ tự bộ nhớ; chúng không tự làm cho object mutable trở thành immutable.

### 6.1. Những quy tắc công bố an toàn

1. Khởi tạo đầy đủ mọi field trước khi publish tham chiếu.
2. Không cho `this` thoát ra khỏi constructor.
3. Dùng field final cho trạng thái bất biến và không giữ tham chiếu mutable chưa được bảo vệ.
4. Dùng concurrent queue/executor hoặc synchronization đã được định nghĩa rõ để chuyển message giữa thread.
5. Sau khi publish, không sửa message hoặc các object con có thể quan sát được.
6. Nếu cần cập nhật state, tạo phiên bản mới hoặc dùng một cơ chế đồng bộ duy nhất.

### 6.2. Visibility không đồng nghĩa atomicity

`volatile` bảo đảm visibility và một số quy tắc ordering cho field đó, nhưng thao tác đọc-sửa-ghi như `counter++` vẫn không atomic. Tương tự, một concurrent map bảo vệ cấu trúc map không có nghĩa các object mutable lưu trong map tự an toàn khi nhiều thread cùng sửa.

Ví dụ, `ConcurrentHashMap<String, MutableState>` bảo vệ thao tác map, nhưng nếu hai thread cùng gọi `state.increment()` trên cùng MutableState thì cần synchronization/atomic state bên trong hoặc một quy tắc single-writer.

## 7. Thiết kế message bất biến cho fan-out

Khi một event đi tới nhiều nhánh, cách đơn giản và dễ kiểm tra là tạo một message immutable tại ingress rồi chia sẻ cùng tham chiếu cho các reader.

```mermaid
flowchart LR
    S[External input] --> V[Validate and normalize]
    V --> I[Immutable event]
    I --> A[Risk analysis]
    I --> B[Revenue calculation]
    I --> C[Notification]
    A --> OA[Risk result]
    B --> OB[Revenue result]
    C --> OC[Notification result]
```

Các nhánh có thể đọc cùng event mà không cần sao chép toàn bộ payload. Nếu một nhánh cần chuẩn hóa riêng, nó tạo object mới cho output của mình; không ghi ngược vào event dùng chung.

### 7.1. Phân tách command và event

- **Command** biểu thị yêu cầu thực hiện một hành động; handler có thể cập nhật state theo quy tắc sở hữu.
- **Event** biểu thị điều đã xảy ra; event đã publish nên bất biến để mọi subscriber nhìn thấy cùng một sự kiện.
- **Snapshot** biểu thị một phiên bản state tại một thời điểm; consumer đọc snapshot không được sửa nó.

Phân biệt ba loại message giúp tránh việc một subscriber vô tình thay đổi dữ liệu được xem là lịch sử đã xảy ra.

### 7.2. Chuẩn hóa tại ingress, không chuẩn hóa lại trên object dùng chung

Nếu nhiều nhánh cần cùng một dạng dữ liệu chuẩn, hãy normalize một lần trước fan-out và publish event immutable. Nếu mỗi nhánh có quy tắc khác nhau, tạo projection riêng:

- Risk projection có feature đã chuẩn hóa cho mô hình rủi ro.
- Revenue projection có amount/currency đã xác thực.
- Notification projection có nội dung đã định dạng.

Các projection có thể giữ chung những value immutable như ID và timestamp, nhưng mỗi nhánh sở hữu cấu trúc output riêng.

## 8. Quản lý state bằng immutable transition

Một actor có state thường thực hiện chuyển đổi:

\[
S_{n+1}=f(S_n,E_n)
\]

Trong đó \(S_n\) là state hiện tại và \(E_n\) là event đầu vào. Nếu hàm `f` không sửa `S_n` mà tạo `S_{n+1}` mới, ta có thể kiểm tra và so sánh các phiên bản state dễ hơn.

Một transition tốt nên:

1. Nhận state và event đã được xác thực.
2. Kiểm tra event có đúng key và sequence không.
3. Tạo state kế tiếp mà không thay đổi state cũ.
4. Kiểm tra invariant trên state mới.
5. Commit phiên bản mới theo quy tắc concurrency.
6. Phát output sau khi commit thành công.

Cách này làm rõ ranh giới giữa tính toán và commit. Nó cũng giúp replay vì cùng state và event có thể tạo cùng state tiếp theo nếu hàm transition thuần và không phụ thuộc thời gian/ngẫu nhiên bên ngoài.

### 8.1. Ví dụ invariant cho state theo thiết bị

Giả sử mỗi thiết bị phát telemetry có sequence tăng dần. State giữ:
- `deviceId`: định danh thiết bị.
- `version`: số lần state được cập nhật.
- `lastSequence`: sequence mới nhất đã nhận.
- `readings`: cửa sổ hữu hạn các mẫu gần nhất.

Invariant:

- `deviceId` không rỗng.
- `version` không âm và tăng đúng một sau mỗi transition thành công.
- `lastSequence` không giảm.
- Mọi reading thuộc cùng device.
- Sequence trong cửa sổ tăng nghiêm ngặt.
- Số reading không vượt `WINDOW_SIZE`.

Nếu event có sequence nhỏ hơn hoặc bằng `lastSequence`, transition từ chối event hoặc chuyển sang nhánh duplicate/out-of-order theo chính sách. Không được âm thầm cập nhật state lùi về quá khứ.

## 9. Java 17: immutable event và state transition

Ví dụ sau dùng record cho event và snapshot state. Danh sách được copy khi tạo; các phần tử `Reading` cũng là record chỉ chứa kiểu immutable. Hàm `append` tạo state mới và giữ state cũ nguyên vẹn.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ImmutableDataflowStateDemo {
    private static final int WINDOW_SIZE = 5;

    record Reading(
        String deviceId,
        long sequence,
        Instant eventTime,
        double value
    ) {
        Reading {
            Objects.requireNonNull(deviceId, "deviceId");
            Objects.requireNonNull(eventTime, "eventTime");

            if (deviceId.isBlank()) {
                throw new IllegalArgumentException("deviceId is blank");
            }
            if (sequence < 0) {
                throw new IllegalArgumentException("sequence must be non-negative");
            }
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("value must be finite");
            }
        }
    }

    record DeviceWindow(
        String deviceId,
        long version,
        long lastSequence,
        List<Reading> readings
    ) {
        DeviceWindow {
            Objects.requireNonNull(deviceId, "deviceId");
            readings = List.copyOf(readings);

            if (deviceId.isBlank()) {
                throw new IllegalArgumentException("deviceId is blank");
            }
            if (version < 0) {
                throw new IllegalArgumentException("version must be non-negative");
            }
            if (readings.size() > WINDOW_SIZE) {
                throw new IllegalArgumentException("window is too large");
            }

            long previous = -1;
            for (Reading reading : readings) {
                if (!reading.deviceId().equals(deviceId)) {
                    throw new IllegalArgumentException("mixed device IDs");
                }
                if (reading.sequence() <= previous) {
                    throw new IllegalArgumentException("sequence is not increasing");
                }
                previous = reading.sequence();
            }

            long expectedLast = readings.isEmpty()
                ? -1
                : readings.get(readings.size() - 1).sequence();

            if (lastSequence != expectedLast) {
                throw new IllegalArgumentException("lastSequence mismatch");
            }
        }

        static DeviceWindow empty(String deviceId) {
            return new DeviceWindow(deviceId, 0, -1, List.of());
        }
    }

    static DeviceWindow append(DeviceWindow current, Reading incoming) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(incoming, "incoming");

        if (!current.deviceId().equals(incoming.deviceId())) {
            throw new IllegalArgumentException("event belongs to another device");
        }
        if (incoming.sequence() <= current.lastSequence()) {
            throw new IllegalArgumentException("duplicate or out-of-order event");
        }

        List<Reading> nextReadings = new ArrayList<>(current.readings());
        nextReadings.add(incoming);

        if (nextReadings.size() > WINDOW_SIZE) {
            nextReadings.remove(0);
        }

        return new DeviceWindow(
            current.deviceId(),
            current.version() + 1,
            incoming.sequence(),
            nextReadings
        );
    }

    public static void main(String[] args) {
        DeviceWindow state0 = DeviceWindow.empty("sensor-7");

        Reading first = new Reading(
            "sensor-7", 10, Instant.parse("2026-12-06T08:00:00Z"), 28.4);
        Reading second = new Reading(
            "sensor-7", 11, Instant.parse("2026-12-06T08:00:01Z"), 28.5);

        DeviceWindow state1 = append(state0, first);
        DeviceWindow state2 = append(state1, second);

        System.out.println("state0 version=" + state0.version()
            + ", samples=" + state0.readings().size());
        System.out.println("state1 version=" + state1.version()
            + ", samples=" + state1.readings().size());
        System.out.println("state2 version=" + state2.version()
            + ", lastSequence=" + state2.lastSequence());

        // The list is unmodifiable and Reading values are immutable.
        try {
            state2.readings().add(first);
        } catch (UnsupportedOperationException expected) {
            System.out.println("Cannot mutate published snapshot");
        }
    }
}
```

Lưu thành **ImmutableDataflowStateDemo.java**, biên dịch bằng **javac ImmutableDataflowStateDemo.java** và chạy **java ImmutableDataflowStateDemo** với JDK 17 trở lên.

### 9.1. Điều gì được bảo vệ trong ví dụ?

- `Reading` kiểm tra field bắt buộc và giá trị hợp lệ ngay khi tạo.
- `DeviceWindow` dùng `List.copyOf` để tách cấu trúc danh sách khỏi caller.
- Các phần tử `Reading` immutable nên bản sao nông của list là đủ cho ví dụ này.
- Constructor kiểm tra sequence tăng, device ID đồng nhất, giới hạn window và `lastSequence`.
- `append` không sửa state cũ; nó tạo một snapshot mới với version tăng một.
- Event duplicate hoặc đến sai thứ tự bị từ chối trước khi state mới được tạo.

Trong production, state transition còn cần một quy tắc commit khi có nhiều worker cùng xử lý một device. Ví dụ có thể partition theo `deviceId` để một actor sở hữu state của key, hoặc dùng compare-and-set/version check để chỉ một transition thắng. Immutable object không tự giải quyết xung đột khi hai worker cùng commit từ một phiên bản cũ.

## 10. Chọn chiến lược quản lý state

Không phải mọi hệ thống đều cần biến mọi object thành immutable. Điều quan trọng là kiểm soát ai có quyền ghi, khi nào state được công bố và invariant được bảo vệ thế nào.

| Chiến lược | Cách hoạt động | Khi phù hợp | Rủi ro/cost |
|---|---|---|---|
| Immutable state | Mỗi update tạo phiên bản mới | Fan-out, snapshot, state nhỏ/vừa | Copy có thể tốn CPU/memory |
| Single-writer | Một actor/partition sở hữu state của key | Stateful stream, keyed aggregation | Cần routing và failover đúng |
| Lock/synchronized | Bảo vệ vùng đọc/ghi chung | State mutable nhỏ, contention thấp | Có thể nghẽn hoặc deadlock |
| Atomic/CAS | Commit nếu version chưa đổi | Update cạnh tranh có thể retry | Retry contention, logic phải lặp an toàn |
| Copy-on-write | Reader dùng snapshot, writer tạo bản mới | Nhiều reader, ít writer | Update tốn copy |
| Transaction | State và output commit cùng ranh giới | Side effect/offset/state cần nhất quán | Cần transaction support |
| Ownership transfer | Một bên nhận quyền sửa duy nhất | Buffer/worker handoff | Quy tắc ownership phải rõ |

### 10.1. Single-writer theo key

Một cách đơn giản để tránh race là định tuyến mọi event của cùng key đến một state owner. Các key khác nhau vẫn có thể chạy song song.

```mermaid
flowchart LR
    E[Events] --> P[Partition by deviceId]
    P --> W1[Worker 1: keys A, D]
    P --> W2[Worker 2: keys B, E]
    P --> W3[Worker 3: keys C, F]
    W1 --> S1[Owned state]
    W2 --> S2[Owned state]
    W3 --> S3[Owned state]
```

Cách này giảm nhu cầu lock trong actor. Tuy nhiên, khi rebalance partition hoặc worker fail, phải chuyển state, checkpoint và quyền sở hữu nhất quán. Có thể dùng epoch/fencing token để worker cũ không ghi tiếp sau khi key đã được chuyển giao.

### 10.2. Lock và synchronized

Nếu nhiều thread bắt buộc cập nhật cùng một object mutable, có thể dùng lock để bảo vệ toàn bộ invariant. Phải giữ vùng critical section ngắn, không gọi network hoặc callback bên ngoài khi đang giữ lock và thống nhất thứ tự lấy nhiều lock để giảm deadlock.

Không nên khóa từng field riêng nếu invariant liên quan nhiều field. Ví dụ `balance` và `version` phải được cập nhật cùng nhau; nếu hai field có lock khác nhau, reader có thể quan sát một cặp giá trị không hợp lệ.

### 10.3. Atomic update và compare-and-set

Với state immutable, có thể lưu tham chiếu state trong `AtomicReference` và cập nhật bằng CAS:

```java
AtomicReference<DeviceWindow> stateRef =
    new AtomicReference<>(DeviceWindow.empty("sensor-7"));

while (true) {
    DeviceWindow current = stateRef.get();
    DeviceWindow next = append(current, incoming);

    if (stateRef.compareAndSet(current, next)) {
        break;
    }
}
```

Nếu CAS thất bại, một worker khác đã thay state; vòng lặp đọc phiên bản mới và tính lại. Hàm transition cần thuần hoặc ít nhất không phát side effect trước khi CAS thành công. Nếu gọi API thanh toán bên trong vòng lặp, CAS retry có thể gọi API nhiều lần.

### 10.4. Transaction và output

Nếu actor cập nhật state rồi phát event, crash giữa hai thao tác có thể khiến state đã đổi nhưng output chưa được publish, hoặc output đã publish nhưng state chưa commit. Khi cần bảo đảm nhất quán, dùng transaction bao trùm state/output nếu nền tảng hỗ trợ, hoặc transactional outbox: ghi state và outbox record trong cùng transaction rồi publisher gửi outbox theo cơ chế idempotent.

## 11. Bảo vệ invariant ở các ranh giới dataflow

Một pipeline nên chỉ rõ ranh giới chịu trách nhiệm cho từng invariant:

| Ranh giới | Trách nhiệm | Ví dụ |
|---|---|---|
| Ingress | Xác thực dữ liệu ngoài | ID không rỗng, schema hợp lệ |
| Normalize | Chuẩn hóa thành message immutable | Chuẩn hóa currency/timezone |
| Queue/fan-out | Không sửa message sau publish | Chia sẻ event immutable |
| Actor transition | Bảo vệ state invariant | Sequence tăng, version hợp lệ |
| Commit | Chống lost update | Single-writer, CAS hoặc transaction |
| Sink | Bảo vệ business invariant | Unique event ID, idempotency key |
| Recovery | Khôi phục state cùng input position | Checkpoint và snapshot nhất quán |

Không nên chỉ kiểm tra invariant ở cuối graph. Nếu input sai đi qua nhiều stage, lỗi có thể làm state sai lan rộng và khó truy nguyên.

### 11.1. Validate một lần hay validate nhiều lần?

Có thể xác thực cấu trúc/schema tại ingress, nhưng actor vẫn cần kiểm tra invariant liên quan tới state hiện tại. Ví dụ ingress xác nhận `sequence >= 0`; actor kiểm tra `sequence > lastSequence`. Hai kiểm tra bảo vệ hai hợp đồng khác nhau.

Đối với dữ liệu đã được xác thực và immutable, không cần lặp lại mọi phép kiểm tra đắt ở mỗi nhánh. Tuy nhiên, boundary giữa các trust domain hoặc sau deserialize vẫn cần xác minh dữ liệu theo hợp đồng.

### 11.2. Không để trạng thái trung gian thoát ra ngoài

Một phép update có thể gồm nhiều bước: trừ tồn kho, ghi version, tạo output. Nếu consumer khác quan sát state sau bước trừ kho nhưng trước khi cập nhật version, invariant có thể bị vi phạm.

Dùng object mới rồi thay tham chiếu một lần, lock bao trọn transition hoặc transaction. Chỉ công bố state khi mọi điều kiện đã được kiểm tra.

## 12. Copying, structural sharing và hiệu năng

Immutable không đồng nghĩa phải copy toàn bộ dữ liệu ở mọi stage. Copy quá nhiều có thể tạo allocation và garbage collection đáng kể. Có một số cách giảm chi phí:

- Dùng immutable payload và chia sẻ cùng tham chiếu giữa các reader.
- Chỉ copy phần cấu trúc cần thay đổi; giữ các node con immutable dùng chung.
- Dùng persistent data structure nếu update collection thường xuyên và dữ liệu lớn.
- Dùng batch immutable để giảm số object nhỏ.
- Chuyển ownership của buffer khi producer không còn sử dụng.
- Giới hạn kích thước state/window để chi phí copy có trần.
- Dùng read-only view chỉ khi backing memory không còn bên ghi nào giữ quyền sửa.

### 12.1. Structural sharing

Một persistent tree/list có thể tạo phiên bản mới bằng cách chia sẻ các nhánh không đổi với phiên bản cũ. Vì các node dùng chung đều immutable, nhiều phiên bản có thể tồn tại mà không cần copy toàn bộ cấu trúc.

Ví dụ, một snapshot cấu hình mới chỉ thay một entry trong map lớn; các entry không đổi được chia sẻ. Java standard collections không phải persistent collections tổng quát, nhưng có thể dùng immutable collection library phù hợp nếu workload cần.

### 12.2. Khi nào defensive copy là đủ?

- Payload nhỏ và tần suất không cao: defensive copy đơn giản, dễ audit.
- Payload lớn nhưng immutable: chia sẻ tham chiếu.
- Buffer lớn cần chuyển worker: ownership transfer với hợp đồng rõ.
- Nhiều reader, ít writer: snapshot/copy-on-write.
- Nhiều writer: single-writer theo key, lock, CAS hoặc transaction.
- Dữ liệu cần lưu lâu: immutable snapshot có version và schema.

Chọn cách đơn giản nhất vẫn đáp ứng invariant, throughput và memory budget. Đừng tối ưu bằng cách chia sẻ mutable reference nếu chưa có một ownership/synchronization contract rõ ràng.

## 13. Kiểm thử bất biến và race condition

Kiểm thử một lần chạy thành công không chứng minh không có race. Lỗi concurrency có thể chỉ xuất hiện dưới tải, thứ tự thread cụ thể hoặc khi worker bị dừng giữa transition.

Các nhóm kiểm thử nên có:

| Test | Cách thực hiện | Điều cần chứng minh |
|---|---|---|
| Defensive copy | Sửa collection đầu vào sau khi tạo message | Message không đổi |
| Accessor protection | Thử sửa collection/array trả ra | Không sửa được state nội bộ |
| Shallow vs deep | Dùng phần tử con mutable | Kiểm tra đúng giới hạn copy |
| Fan-out | Gửi cùng message tới nhiều nhánh | Các nhánh không làm thay đổi input chung |
| Invariant | Gửi sequence âm/trùng/lùi | Transition từ chối hoặc route lỗi |
| Concurrent update | Nhiều worker cập nhật cùng key | Không mất update/version |
| CAS retry | Ép nhiều CAS cạnh tranh | Không lặp side effect |
| Snapshot consistency | Đọc state trong lúc update | Reader thấy một phiên bản hợp lệ |
| Recovery | Restart sau khi state commit | State và offset khớp nhau |
| Property-based | Sinh nhiều chuỗi event | Invariant luôn giữ sau mỗi transition |

### 13.1. Một số property có thể kiểm tra tự động

- `version` của state sau transition thành công bằng version trước cộng một.
- `lastSequence` không giảm.
- Mọi phần tử trong snapshot thuộc đúng key.
- Kích thước window luôn nằm trong `[0, WINDOW_SIZE]`.
- Cùng một state và event hợp lệ tạo cùng state kế tiếp nếu transition là deterministic.
- Event bị từ chối không làm thay đổi state trước đó.
- Sửa collection đầu vào sau khi publish không thay đổi snapshot đã công bố.

### 13.2. Kiểm thử stress không thay thế kiểm tra thiết kế

Stress test có thể làm race dễ xuất hiện hơn nhưng không chứng minh absence of race. Cần kết hợp review ownership, kiểm tra happens-before, static analysis và test concurrency phù hợp. Khi lỗi xuất hiện, ghi lại event ID, key, state version, worker và thứ tự commit để có thể tái dựng.

## 14. Các lỗi thường gặp

**Cho rằng final đồng nghĩa immutable.** final ngăn gán lại tham chiếu, không ngăn sửa object được tham chiếu.

**Cho rằng record tự động deep immutable.** Record chỉ bảo vệ component reference; collection và object con vẫn có thể mutable.

**Dùng unmodifiable view như snapshot.** Backing collection vẫn có thể bị sửa bởi owner khác.

**Copy list nhưng không copy phần tử mutable.** Aliasing vẫn tồn tại ở object graph bên trong.

**Trả array nội bộ từ accessor.** Caller có thể sửa dữ liệu của object sau khi publish.

**Dùng concurrent collection rồi sửa value không đồng bộ.** Collection an toàn không làm value object an toàn.

**Đọc-sửa-ghi bằng volatile.** Visibility không biến một chuỗi thao tác thành atomic.

**Phát message rồi tiếp tục sửa nó.** Các nhánh có thể thấy dữ liệu thay đổi giữa lúc xử lý.

**Thực hiện side effect trong vòng CAS retry.** CAS thất bại có thể làm side effect chạy nhiều lần.

**Cập nhật nhiều field mà không có một commit boundary.** Reader có thể thấy trạng thái nửa cũ, nửa mới.

**Dùng deep copy vô điều kiện cho payload lớn.** Có thể gây allocation, GC và latency không cần thiết; hãy dùng immutable sharing hoặc ownership khi phù hợp.

## 15. Bài thực hành: bảo vệ state của pipeline telemetry

### Bối cảnh

Một pipeline nhận telemetry theo `deviceId`. Ba nhánh cùng đọc event: cảnh báo ngưỡng, tổng hợp cửa sổ và lưu lịch sử. Actor tổng hợp giữ 5 mẫu gần nhất và sequence cuối cùng của mỗi thiết bị.

### Yêu cầu

Thiết kế message và state sao cho:

- Cả ba nhánh có thể đọc cùng event mà không sửa dữ liệu chung.
- Mỗi state chỉ nhận event có sequence lớn hơn sequence đã xử lý.
- Cửa sổ không quá 5 mẫu.
- Mỗi lần cập nhật thành công tăng version đúng một.
- Hai worker không ghi đè update của nhau.
- Replay event cũ không làm state lùi hoặc tạo output duplicate.

### Các bước triển khai

1. Tạo immutable `Reading` với device ID, sequence, event time và value.
2. Validate event tại ingress và chuẩn hóa timestamp.
3. Tạo `DeviceWindow` snapshot với defensive copy của readings.
4. Viết transition thuần `append(current, event)` trả state mới.
5. Định tuyến event theo `deviceId` để có single writer, hoặc dùng CAS/version check.
6. Chỉ publish output sau khi commit state thành công.
7. Dùng event ID/idempotency key tại sink để bảo vệ replay.
8. Kiểm thử sequence trùng, sequence lùi, payload sai và nhiều update đồng thời.
9. Đo allocation/GC khi window và event rate tăng.

### Tiêu chí nghiệm thu

- Message đã publish không bị nhánh nào sửa được.
- State cũ vẫn giữ nguyên sau khi tạo state mới.
- Invariant về sequence, version và window size được kiểm tra ở mỗi transition.
- Concurrent update không làm mất version hoặc ghi đè state mới hơn.
- Duplicate/out-of-order event được xử lý theo policy rõ ràng.
- Side effect không được thực hiện trước khi commit hoặc không được lặp khi retry.
- Chi phí copy nằm trong memory/latency budget.

## 16. Checklist trước khi chia sẻ object giữa các actor

1. **Ownership:** ai tạo object, ai được phép sửa và khi nào quyền sửa kết thúc?
2. **Aliasing:** có bao nhiêu tham chiếu tới object và các object con?
3. **Immutability:** field, collection, array và payload lồng nhau có thực sự immutable không?
4. **Defensive copy:** có copy ở đầu vào và bảo vệ accessor không?
5. **Publication:** object có được xây dựng xong trước khi chuyển qua queue/executor không?
6. **Invariant:** điều kiện nào phải đúng trước và sau mỗi transition?
7. **State owner:** cùng key có một writer hay cần lock/CAS/transaction?
8. **Atomicity:** nhiều field liên quan có được commit cùng nhau không?
9. **Fan-out:** các nhánh có chỉ đọc event chung và tạo projection riêng không?
10. **Replay:** transition có deterministic và side effect có idempotent không?
11. **Performance:** copy, allocation và GC có nằm trong budget không?
12. **Observability:** log có event ID, key, version và lý do từ chối transition không?

Trong dataflow, chia sẻ một tham chiếu không tự nó là nguy hiểm; rủi ro xuất hiện khi nhiều bên có thể thay đổi cùng trạng thái mà không có quy tắc ownership hoặc đồng bộ rõ ràng. Message immutable, state transition tạo phiên bản mới và invariant được kiểm tra tại ranh giới commit giúp các nhánh chạy song song mà vẫn nhìn thấy dữ liệu nhất quán. Khi state buộc phải mutable, hãy giới hạn writer hoặc bảo vệ toàn bộ transition bằng lock, CAS hay transaction phù hợp.
