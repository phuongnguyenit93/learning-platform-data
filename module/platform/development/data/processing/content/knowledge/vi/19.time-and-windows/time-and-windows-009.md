# Ảnh hưởng của phân vùng không phát sinh dữ liệu

> **Chương:** Thời gian và cửa sổ  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline nhận đơn hàng từ hai phân vùng (`partition-0` và `partition-1`), tổng hợp doanh thu theo cửa sổ 5 phút dựa trên **thời điểm sự kiện** (*event time*). `partition-0` liên tục gửi dữ liệu mới, nhưng `partition-1` không có giao dịch nào trong một giờ. Dù `partition-0` đã xử lý sự kiện của 10:30, báo cáo cửa sổ 10:00–10:05 vẫn không xuất hiện. Nguyên nhân có thể là **watermark toàn pipeline bị giữ lại bởi phân vùng không phát sinh dữ liệu**.

Đây không phải lỗi tính tổng và cũng không nhất thiết là lỗi mạng. Trong nhiều hệ xử lý phân tán, watermark ở điểm hợp nhất được xác định từ **tiến độ nhỏ nhất** của các đầu vào còn đang được xem là hoạt động. Nếu một đầu vào ngừng cung cấp watermark, nó có thể khiến cả pipeline không đủ điều kiện đóng các cửa sổ tiếp theo. Nếu ngược lại, hệ thống vội đánh dấu phân vùng đó là *idle*, watermark có thể tiến lên nhưng một sự kiện cũ xuất hiện trở lại sẽ bị xem là đến muộn và có thể không còn state để xử lý.

**Thông điệp trọng tâm:** “không có sự kiện mới” không có nghĩa “mọi sự kiện cũ đều đã đến”. Việc phát hiện phân vùng nhàn rỗi, loại nó khỏi phép tính watermark và đưa nó trở lại khi có dữ liệu phải tuân thủ **một hợp đồng về thời gian, nguồn, trạng thái, dữ liệu đến muộn và khả năng khôi phục**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một phân vùng im lặng có thể khiến **watermark hợp nhất** đứng yên dù các phân vùng khác đã tiến xa về event time.
2. Phân biệt event time, processing time, ingestion time, watermark, trạng thái idle, kết thúc nguồn (*end-of-input*) và partition bị chậm do backpressure.
3. Tính watermark hợp nhất từ các input đang hoạt động, nêu điều kiện của phép lấy giá trị nhỏ nhất và lý do không cho watermark đã công bố đi lùi.
4. Thiết kế chiến lược idle detection bằng thời gian quan sát thực, heartbeat/metadata nguồn và tín hiệu khôi phục.
5. Phân tích khi nào có thể đóng cửa sổ, công bố aggregate, dọn keyed/window state và tiếp nhận sự kiện muộn sau khi một partition hoạt động trở lại.
6. Viết mô phỏng Java 17 về hai partition, idle, resume, watermark không giảm và quyết định xử lý cửa sổ dạng `[startInclusive, endExclusive)`.
7. Nhận biết các giới hạn của batch, streaming phân tán, rebalance, checkpoint, TTL, retry, key skew, độ trễ và tính nhất quán đầu ra.

## 2. Nhắc lại các loại thời gian trong pipeline

Một sự kiện thường có ít nhất hai mốc thời gian:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Event time** | Giao dịch xảy ra lúc 10:02:30Z | Dùng để gán bản ghi vào cửa sổ theo lúc phát sinh |
| **Ingestion time** | Broker nhận event lúc 10:03:10Z | Dùng để đo chậm trễ đường nhận và quan sát nguồn |
| **Processing time** | Worker xử lý lúc 10:07:00Z | Bị ảnh hưởng bởi backlog, retry, CPU, mạng |
| **Watermark** | Tiến độ event time tại một input là 10:03Z | Một tín hiệu/ước lượng rằng dữ liệu có timestamp trước mốc tương ứng nhìn chung đã tiến qua |
| **Window boundary** | `[10:00Z,10:05Z)` | Quy tắc phân nhóm; không đổi theo giờ xử lý |
| **Allowed lateness** | Cho phép cập nhật kết quả muộn trong một khoảng được cấu hình | Ảnh hưởng thời điểm dọn state và cách xuất correction |

Ví dụ một `Sale` có `eventTime=10:02Z` nhưng `processedAt=10:10Z` vẫn thuộc cửa sổ 10:00–10:05 nếu bài toán báo cáo theo event time. Đổi sang processing time vì nó được xử lý muộn sẽ làm sai ngày/cửa sổ nghiệp vụ.

### Watermark không phải “đồng hồ của máy”

Trong nhiều mô hình, watermark là một **mốc tiến độ** do source/operator phát ra. Nó có thể được tính từ timestamp sự kiện đã quan sát kết hợp khoảng dung sai ngoài thứ tự, hoặc lấy trực tiếp từ nguồn có khả năng theo dõi tiến độ.

Watermark không được chứng minh chỉ bằng `Instant.now()`. Một partition không có sự kiện mới trong 30 phút có thể còn event cũ trong queue, hoặc upstream đang phục hồi; do đó thời gian xử lý hiện tại không chứng minh tiến độ event time.

Cũng không nên hiểu watermark như cam kết tuyệt đối rằng **không bao giờ có** sự kiện cũ hơn watermark. Nhiều hệ thống chấp nhận sự kiện muộn, với chính sách drop, side output, upsert hoặc retraction. Watermark chủ yếu điều phối tiến độ phát kết quả và vòng đời state theo một giả định về độ trễ nguồn.

## 3. Vì sao một partition idle có thể chặn toàn bộ cửa sổ?

Giả sử hai phân vùng cùng gửi vào một operator có cửa sổ 5 phút.

| Nguồn | Watermark cục bộ | Tình trạng |
| --- | --- | --- |
| `partition-0` | 10:15:00Z | Đang hoạt động |
| `partition-1` | 10:03:00Z | Không phát thêm event/watermark |

Nếu operator yêu cầu tiến độ từ **cả hai** input và sử dụng watermark nhỏ nhất:

\[
W_{\mathrm{global}}=\min(W_{p0},W_{p1})
=\min(10{:}15,10{:}03)=10{:}03.
\]

Cửa sổ `[10:00,10:05)` cần một tín hiệu tiến độ tương ứng **đã qua ranh giới kết thúc 10:05** theo quy ước được dùng. Với watermark toàn cục mới đến 10:03, cửa sổ chưa được đóng dù một phía đã tiến tới 10:15.

Sự khác biệt giữa watermark theo nguồn và watermark hợp nhất rất quan trọng:

```mermaid
flowchart LR
    P0["partition-0\nwatermark 10:15"] --> M["Merge: min watermark\n10:03"]
    P1["partition-1\nwatermark 10:03\nkhông có dữ liệu mới"] --> M
    M --> W["Window [10:00,10:05)\nchưa đủ điều kiện phát"]
```

Nếu `partition-1` được **xác định hợp lệ là idle** và hệ thống loại nó khỏi phép lấy `min`, watermark của các input hoạt động chỉ còn 10:15. Cửa sổ này có thể được kích hoạt theo policy.

**Điều kiện ngầm cần công bố:** mô hình lấy `min` ở đây áp dụng cho điểm hợp nhất theo tiến độ event time của các input có watermark riêng và được xem là active. Framework thực tế có thể dùng chiến lược propagation, alignment, watermark generator và trigger khác nhau. Không tự kết luận mọi engine đều có đúng API hoặc ranh giới kích hoạt như mô phỏng.

### Phân biệt quy ước mốc watermark

Để minh họa chính xác trong bài, dùng **watermark dạng cận dưới loại trừ cho timestamp của các sự kiện tương lai** (*exclusive event-time frontier*): khi công bố `W`, hệ thống dự kiến sẽ không còn event mới với `eventTime < W`. Một cửa sổ `[a,b)` có thể phát kết quả on-time khi `W >= b`.

Một số engine dùng watermark với nghĩa “các event có timestamp `<= W` được xem là đã đi qua” và kích hoạt ở `end-1 ms` hoặc một ngưỡng tương ứng với độ phân giải timestamp. Hai quy ước tương đương về ý tưởng nhưng không được đổi dấu `<`/`<=` một cách tùy tiện. **Khi triển khai phải theo đúng semantics và độ chính xác timestamp của engine đang dùng.**

## 4. “Không phát sinh dữ liệu” có thể là nhiều tình huống khác nhau

Đừng đánh đồng mọi phân vùng yên lặng là idle an toàn.

| Tình huống | Điều quan sát được | Nguy cơ nếu đánh dấu idle sai |
| --- | --- | --- |
| **Idle thật theo nguồn** | Partition có ít/không có giao dịch; nguồn vẫn khỏe và báo không còn dữ liệu trong đợt hiện tại | Nếu điều kiện tin cậy, có thể loại khỏi min; vẫn cần policy cho dữ liệu xuất hiện lại |
| **Đầu vào tạm im lặng** | Không nhận event trong một khoảng thời gian | Có thể có sự kiện trễ; idle timeout chỉ là heuristic |
| **Consumer bị backpressure** | Downstream chậm, hàng đợi còn dữ liệu cũ | Đánh dấu idle có thể làm watermark tiến sai khi event đang chờ |
| **Network partition / lỗi kết nối** | Không thấy message/heartbeat | Không biết dữ liệu mới có tồn tại ở nguồn hay không |
| **Source bị pause theo điều phối** | Chủ động ngừng poll | Không có event mới ở worker nhưng vẫn còn backlog tại broker |
| **Partition chưa được gán/khởi tạo** | Chưa phát watermark lần đầu | Không tự suy ra đã đến cuối lịch sử |
| **Rebalance/mất quyền sở hữu** | Partition chuyển sang worker khác | Sai đồng bộ epoch có thể làm lệch watermark và state |
| **Partition đã kết thúc hữu hạn** | End-of-input có xác nhận của nguồn | Có thể xử lý bằng tín hiệu hoàn tất riêng, không phải timeout idle |

Một số framework có cơ chế mark idle ở cấp source split/partition. Hãy sử dụng cơ chế chính thức của engine/source trước khi tự tạo timer. Mục tiêu không phải “cho watermark tiến nhanh bằng mọi giá” mà là **tiến lên khi có đủ cơ sở và xử lý được hậu quả của việc loại một input khỏi tập active**.

## 5. Active, idle và finished là ba trạng thái khác nhau

Một mô hình trạng thái tối thiểu:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: gán nguồn / đăng ký
    ACTIVE --> IDLE: đủ điều kiện xác định idle
    IDLE --> ACTIVE: nhận lại event hoặc tín hiệu tiến độ
    ACTIVE --> FINISHED: end-of-input được xác nhận
    IDLE --> FINISHED: nguồn kết thúc
    FINISHED --> [*]: hoàn tất vòng đời
```

- **ACTIVE:** input được xét trong phép tính tiến độ hợp nhất. Nếu chưa có watermark, hệ thống phải có chính sách giữ/cấp tiến độ khởi tạo thay vì tự giả định mốc rất lớn.
- **IDLE:** input tạm thời không tham gia vào phép lấy `min` theo policy; checkpoint vẫn cần biết trạng thái và tiến độ đã ghi nhận.
- **FINISHED:** input đã kết thúc trong một nguồn hữu hạn theo giao thức nguồn. Hệ thống có thể biết sẽ không có event mới từ input ấy trong snapshot/version đó.

Với **tất cả input đều idle**, không nên tự động phát watermark “vô hạn” chỉ vì tập active rỗng: không có bằng chứng rằng các stream đã kết thúc vĩnh viễn. Một pipeline có thể giữ watermark cuối cùng hoặc chờ một tín hiệu xử lý đặc biệt, tùy engine.

Ngược lại, khi **mọi input đã FINISHED** và tất cả dữ liệu hữu hạn đã được xử lý/đối soát, có thể có cơ chế kết thúc để flush các cửa sổ còn lại. End-of-input được xác nhận khác hoàn toàn việc không nhìn thấy sự kiện trong 60 giây.

### Trường hợp partition mới được tạo

Nếu source tăng từ hai lên ba partition, partition mới có thể chưa có watermark. Mặc nhiên coi nó đã bắt kịp 10:30 là không có căn cứ. Cần nguồn hoặc engine thiết lập tiến độ ban đầu, trạng thái active/idle và các mốc ownership theo đúng giao thức, rồi mới tham gia tổng hợp watermark.

## 6. Java 17: mô phỏng watermark hợp nhất, idle và resume

Ví dụ tạo coordinator cho hai partition. Mỗi partition có watermark cục bộ và trạng thái active/idle. Coordinator chỉ công bố tiến độ mới nếu có các input **active đã có watermark**. Nó không giảm watermark từng công bố, kể cả khi một partition vừa idle hoạt động trở lại với tiến độ cũ.

**Đây là mô hình giáo dục**, không phải một engine streaming có checkpoint và watermark generator đầy đủ. Watermark được truyền **tường minh** để phân biệt tín hiệu tiến độ với timestamp của từng event.

Quy ước trong ví dụ:

- `watermark` là **exclusive frontier**: event với `eventTime < watermark` được coi là muộn so với tiến độ đã công bố.
- Cửa sổ `[startInclusive,endExclusive)` được phép kích hoạt khi `publishedWatermark >= endExclusive`.
- Các partition active chưa có watermark ngăn coordinator tiến tới mốc mới.
- Partition idle bị loại khỏi phép lấy `min`; tất cả idle thì **giữ mốc đã công bố**, không suy ra `Instant.MAX`.
- Khi partition idle hoạt động lại, sự kiện cũ được phân loại là muộn nếu đứng trước watermark đã phát; local watermark không được tự giảm.
- Không dùng thay đổi trạng thái idle như bằng chứng đã ghi kết quả vào sink; state và commit cần cơ chế riêng.

Lưu vào `IdlePartitionWatermarkDemo.java`; chương trình độc lập cho Java 17+:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class IdlePartitionWatermarkDemo {
    static final class PartitionProgress {
        Instant watermark;      // null = chưa có tiến độ
        boolean idle;           // mặc định active
        boolean finished;       // end-of-input đã được xác nhận
    }

    static final class Coordinator {
        private final Map<String, PartitionProgress> byPartition =
            new HashMap<>();
        private Instant publishedWatermark;

        void register(String partition) {
            Objects.requireNonNull(partition, "partition");
            if (byPartition.putIfAbsent(
                partition, new PartitionProgress()) != null) {
                throw new IllegalArgumentException(
                    "Partition already registered: " + partition);
            }
        }

        private PartitionProgress get(String id) {
            PartitionProgress state = byPartition.get(id);
            if (state == null) {
                throw new IllegalArgumentException(
                    "Unknown partition: " + id);
            }
            return state;
        }

        void updateWatermark(String partition, Instant newWm) {
            Objects.requireNonNull(newWm, "newWm");
            PartitionProgress state = get(partition);
            if (state.finished) {
                throw new IllegalStateException(
                    "Partition is finished");
            }
            if (state.watermark != null &&
                    newWm.isBefore(state.watermark)) {
                throw new IllegalArgumentException(
                    "Local watermark cannot move backward");
            }
            state.watermark = newWm;
            state.idle = false;
            recompute();
        }

        void markIdle(String partition) {
            PartitionProgress state = get(partition);
            if (state.finished) {
                throw new IllegalStateException(
                    "Finished partition cannot become idle");
            }
            state.idle = true;
            recompute();
        }

        // Event xuất hiện sau idle: đánh giá lateness dựa trên
        // watermark ĐÃ CÔNG BỐ trước khi xử lý sự kiện.
        boolean resumeWithEvent(
            String partition, Instant eventTime
        ) {
            Objects.requireNonNull(eventTime, "eventTime");
            PartitionProgress state = get(partition);
            if (state.finished) {
                throw new IllegalStateException(
                    "Event after end-of-input");
            }
            boolean late = publishedWatermark != null
                && eventTime.isBefore(publishedWatermark);
            state.idle = false;
            // Không giảm watermark cục bộ chỉ vì event cũ.
            recompute();
            return late;
        }

        void markFinished(String partition) {
            PartitionProgress state = get(partition);
            state.finished = true;
            state.idle = false;
            recompute();
        }

        private void recompute() {
            Instant minimum = null;
            boolean hasActive = false;

            for (PartitionProgress state : byPartition.values()) {
                if (state.finished || state.idle) {
                    continue;
                }
                hasActive = true;
                if (state.watermark == null) {
                    // Một input active chưa có tiến độ:
                    // không thể tính min an toàn.
                    return;
                }
                if (minimum == null ||
                        state.watermark.isBefore(minimum)) {
                    minimum = state.watermark;
                }
            }

            // Không có input active: giữ nguyên watermark.
            // Phát tín hiệu end-of-input riêng nếu cần.
            if (!hasActive) return;

            // Watermark hợp nhất đã công bố không đi lùi.
            if (publishedWatermark == null ||
                    minimum.isAfter(publishedWatermark)) {
                publishedWatermark = minimum;
            }
        }

        Optional<Instant> watermark() {
            return Optional.ofNullable(publishedWatermark);
        }

        boolean windowCanFire(Instant endExclusive) {
            Objects.requireNonNull(endExclusive, "endExclusive");
            return publishedWatermark != null &&
                !publishedWatermark.isBefore(endExclusive);
        }

        long activeCount() {
            return byPartition.values().stream()
                .filter(p -> !p.idle && !p.finished)
                .count();
        }

        long idleCount() {
            return byPartition.values().stream()
                .filter(p -> p.idle && !p.finished)
                .count();
        }
    }

    static Instant t(String hhmm) {
        return Instant.parse(
            "2026-11-29T" + hhmm + ":00Z");
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Coordinator coordinator = new Coordinator();
        coordinator.register("p0");
        coordinator.register("p1");

        Instant windowEnd = t("10:05");

        // p0 phát tiến độ nhưng p1 vẫn ACTIVE chưa có WM:
        // không được tự giả định p1 đã bắt kịp.
        coordinator.updateWatermark("p0", t("10:15"));
        check(coordinator.watermark().isEmpty(),
            "Unknown active input must block progress");

        // p1 chỉ tiến tới 10:03, kéo min xuống 10:03.
        coordinator.updateWatermark("p1", t("10:03"));
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:03")),
            "Global watermark must equal active minimum");
        check(!coordinator.windowCanFire(windowEnd),
            "10:00-10:05 should not fire yet");

        // Policy xác định p1 idle; chỉ p0 còn active.
        coordinator.markIdle("p1");
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:15")),
            "Idle input should not hold back active min");
        check(coordinator.windowCanFire(windowEnd),
            "Window should become eligible to fire");
        check(coordinator.idleCount() == 1,
            "Expected one idle partition");

        // Cả hai idle KHÔNG có nghĩa source đã kết thúc.
        coordinator.markIdle("p0");
        check(coordinator.activeCount() == 0,
            "Both inputs should be idle");
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:15")),
            "All idle must not imply end-of-input");

        // p1 quay lại bằng event cũ: event đến muộn
        // so với watermark hợp nhất đã phát 10:15.
        boolean late = coordinator.resumeWithEvent(
            "p1", t("10:02"));
        check(late, "Resumed old event must be late");
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:15")),
            "Global watermark must never move backward");

        // Khi p1 phát tiến độ mới 10:20, các cửa sổ tiếp
        // tục có thể tiến, dù p0 vẫn idle.
        coordinator.updateWatermark("p1", t("10:20"));
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:20")),
            "Active partition should advance watermark");

        // Ngày tạm dừng không tự tạo Duration 24h;
        // ở đây 15 phút chỉ là khoảng hai watermark.
        check(Duration.between(t("10:05"), t("10:20"))
                .equals(Duration.ofMinutes(15)),
            "Unexpected interval");

        System.out.println("Before idle: 10:03");
        System.out.println("After p1 idle: 10:15");
        System.out.println("Window [10:00,10:05) eligible: true");
        System.out.println("All idle holds: 10:15");
        System.out.println("Resumed event 10:02 is late: " + late);
        System.out.println("After p1 catches up: " +
            coordinator.watermark().orElseThrow()
                .toString().substring(11, 16));
    }
}
```

Kết quả kỳ vọng:

```text
Before idle: 10:03
After p1 idle: 10:15
Window [10:00,10:05) eligible: true
All idle holds: 10:15
Resumed event 10:02 is late: true
After p1 catches up: 10:20
```

### Giải thích mô hình trong ví dụ

1. **Input active chưa có watermark ngăn tiến độ hợp nhất:** sau khi p0 gửi 10:15, p1 vẫn active nhưng chưa biết tiến độ; coordinator không được tự phát 10:15.
2. **Lấy min các input active:** khi p1 gửi 10:03, global chỉ là 10:03 nên cửa sổ kết thúc 10:05 chưa đủ điều kiện kích hoạt.
3. **Idle loại input khỏi min:** khi p1 idle, global có thể tiến tới watermark 10:15 của p0; cửa sổ 10:00–10:05 có thể phát.
4. **Tất cả idle không phải end-of-input:** sau khi cả p0 và p1 idle, global giữ 10:15. Một system thực có thể có thêm processing-time trigger/heartbeat, nhưng không phát event-time “vô hạn” chỉ vì im lặng.
5. **Resume và sự kiện cũ:** p1 gửi event 10:02 sau khi global 10:15 đã phát. Event ấy là late theo cận đã công bố; không thể đảo watermark về 10:02 để “mở lại quá khứ” một cách tự động.
6. **Cập nhật watermark cục bộ:** khi p1 gửi 10:20, nó có thể tiếp tục đóng góp tiến độ. Trên một pipeline thực, timestamp và watermark do source cung cấp có thể khác; chính sách window/late phải được định nghĩa riêng.
7. **Quyền sở hữu:** `Coordinator` là object mutable phục vụ ví dụ tuần tự. Với nhiều callback đồng thời, các lời gọi cập nhật `HashMap` và `publishedWatermark` phải được điều phối trên một owner thread hoặc bảo vệ theo concurrency contract. `ConcurrentHashMap` đơn lẻ không giải quyết atomicity của toàn bộ phép tính min/checkpoint.
8. **Tín hiệu finished:** ví dụ có hàm `markFinished` để nêu sự khác biệt với idle, nhưng không tự phát watermark cuối nguồn. Engine thực thường có protocol hữu hạn/end-of-input, cần được dùng thay cho “tự cộng một mốc vô cực”.

**Giới hạn quan trọng:** mô hình phân loại event muộn tại thời điểm nhận, nhưng không lưu state cửa sổ, không điều chỉnh kết quả đã công bố và không có watermark alignment, checkpoint hay source ownership. Đây là phần minh họa cơ chế tiến độ; những yêu cầu ấy phải được thiết kế tại pipeline hoàn chỉnh.

## 7. Idle detection dùng đồng hồ nào?

Để biết “phân vùng đã im lặng bao lâu”, cơ chế thường quan sát **processing time/monotonic clock**: thời gian tính từ lần gần nhất nhận tín hiệu nguồn hoặc sự kiện có ý nghĩa. Nếu quá ngưỡng `idleTimeout`, nó có thể đánh dấu partition là idle.

Tuy nhiên, **đồng hồ dùng để phát hiện im lặng không phải watermark**. Một timeout 30 giây không chứng minh event-time đã tiến thêm 30 giây.

### 7.1. Chọn tín hiệu hoạt động

Các cách quan sát:

| Tín hiệu | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Lần cuối nhận **event** tại source | Đơn giản, gần nghĩa “không phát sinh dữ liệu” | Không phân biệt nguồn thực sự rỗng với mạng/consumer chậm |
| Heartbeat nguồn có **tiến độ được chứng thực** | Có thể phân biệt nguồn còn sống và khoảng dữ liệu | Cần source hỗ trợ semantics và đồng bộ checkpoint |
| Broker end-offset/consumer lag | Cho biết partition còn backlog hay không | Lag không phản ánh luôn tiến độ event time hoặc in-flight downstream |
| Probe/poll không có bản ghi, theo API broker | Tín hiệu gần source hơn lần cuối downstream nhận | Không khẳng định vĩnh viễn không có sự kiện cũ |
| Tiến độ operator/queue in-flight | Phân biệt source idle với downstream nghẽn | Cần metric và ranh giới ownership rõ |
| Timeout do framework hỗ trợ | Đồng bộ với source split/watermark implementation | Chính sách, độ trễ và hành vi resume phụ thuộc engine |

Nếu một operator downstream chỉ quan sát “không có callback trong 30 giây” trong lúc upstream bị backpressure, đánh dấu idle có thể **sai nguy hiểm**: dữ liệu cũ đã tồn tại nhưng đang chờ CPU/network. Nên đặt cơ chế idleness ở nơi có đủ thông tin về nguồn và trạng thái hàng đợi.

### 7.2. Đánh đổi của timeout

**Timeout ngắn:**

- Cửa sổ có thể phát kết quả sớm hơn.
- Dễ đánh dấu nhầm khi nguồn ít dữ liệu nhưng vẫn có event cũ đến sau.
- Tăng số late events và correction/retraction nếu partition hoạt động lại.

**Timeout dài:**

- Giảm khả năng tự loại phân vùng hoạt động ngắt quãng quá sớm.
- Nhưng tăng thời gian watermark bị giữ, độ trễ báo cáo và thời gian giữ window state.
- Tăng áp lực checkpoint, memory và late-event backlog ở các phân vùng khác.

Không có một timeout cố định tốt cho mọi hệ thống. Cần đo phân bố **inter-arrival time**, độ trễ nguồn, watermark lag, producer pause, lịch tải, network và SLA công bố kết quả. Chọn ngưỡng là **quyết định vận hành kèm chính sách late data**, không chỉ là “tối ưu tốc độ”.

### 7.3. Phân vùng ít traffic

Một khu vực ít đơn hàng có thể chỉ phát một event mỗi vài giờ, trong khi khu vực khác phát hàng nghìn event/giây. Nếu mỗi khu vực là một partition nguồn, watermark thấp của khu vực ít traffic có thể giữ cả report chung.

Những hướng xử lý:

- Dùng phát hiện idleness theo partition/source split.
- Tách pipeline/aggregate theo nhóm nguồn khi nghiệp vụ cho phép.
- Cho source phát watermark/heartbeat hợp lệ khi không có dữ liệu, nếu source thực sự chứng minh được tiến độ.
- Chọn allowed lateness và sink correction phù hợp với độ trễ của khu vực ít traffic.
- Tránh quy tắc “không có event 5 phút nghĩa là đã hết ngày” nếu điều đó không được nguồn bảo đảm.

## 8. Khi một partition hoạt động trở lại, chuyện gì xảy ra?

Giả sử:

```text
p0: watermark 10:15, đang hoạt động
p1: watermark 10:03, được đánh dấu idle
Global watermark sau bỏ p1: 10:15

Sau đó p1 gửi event có eventTime 10:02.
```

Event mới này đã ở **trước global watermark được công bố**. Không thể làm watermark đã phát “lùi về 10:02” vì nhiều operator downstream có thể đã đóng, phát và dọn trạng thái của cửa sổ tương ứng.

### 8.1. Những chính sách thường dùng cho sự kiện muộn

| Chính sách | Khi nào hợp lý | Hệ quả |
| --- | --- | --- |
| **Drop và đo metric** | Sự kiện quá muộn, dữ liệu có thể bỏ theo hợp đồng | Kết quả không bao gồm event; cần `late_dropped_count` |
| **Side output / quarantine** | Cần kiểm tra hoặc xử lý lại ngoài luồng chính | Giữ lineage, reason, source offset và event time |
| **Allowed lateness + cập nhật kết quả** | Window state còn giữ, sink hỗ trợ cập nhật | Có thể phát bản `UPSERT`/version mới |
| **Retraction/delta** | Đã aggregate và cần trừ/cộng phần đóng góp | Cần lưu bản đóng góp cũ và bảo đảm idempotent |
| **Backfill/recompute** | Dữ liệu muộn vượt retention nhưng bắt buộc chính xác | Chạy lại phạm vi lịch sử với source/ref/rule version đã chốt |

Một sự kiện muộn **không tự đồng nghĩa dữ liệu hỏng**. Nó có thể là bản giao dịch hợp lệ đến sau vì nguồn thưa sự kiện, broker retry hoặc idleness heuristic quá ngắn. Cần gắn nguyên nhân và chính sách, không “sửa” eventTime thành processingTime.

### 8.2. Watermark không lùi, state có thể cập nhật nếu còn

Với cửa sổ `[10:00,10:05)` đã phát kết quả lúc global đạt 10:15, một event có eventTime 10:02 muốn được cộng phải thỏa **chính sách late update và retention** của engine. Nếu state đã bị xóa, không thể tự cập nhật bằng cách gọi `groupingBy` trên một event đơn lẻ và mong hệ thống nhớ tổng cũ.

Nếu nghiệp vụ cho phép cập nhật, cần xuất kết quả có **khóa cửa sổ** và version/upsert semantics:

```text
key=(region=HCM, windowStart=10:00)
version=1 amountTotal=100   # output đầu
version=2 amountTotal=120   # late correction
```

Consumer phải biết bản version 2 thay thế bản 1, không cộng `100 + 120` thành 220. Nếu dùng delta, phải bảo đảm delta `+20` được ghi đúng một lần.

### 8.3. Local watermark của partition phục hồi

Một partition vừa active lại có thể giữ local watermark cũ hoặc được khởi tạo theo protocol của nguồn/framework. Global watermark đã công bố **không thể giảm**. Nếu local watermark của partition thấp hơn global, việc tính min thô có thể cho một ứng viên thấp, nhưng operator phải giữ tính đơn điệu của watermark đã công bố.

Điều này không cho phép bỏ qua mọi event cũ mà không thống kê. Những event đến muộn phải được xử lý/quarantine/drop theo policy đã chọn; về lâu dài partition cần phát tiến độ mới để không tiếp tục cản global watermark.

## 9. Watermark, cửa sổ 5 phút và ranh giới thời gian

Một cửa sổ tumbling 5 phút theo event time có dạng:

\[
I_k = [t_0 + 5k\text{ phút},\ t_0 + 5(k+1)\text{ phút}).
\]

Một event đúng `10:05:00.000Z` thuộc cửa sổ `[10:05,10:10)`, không thuộc `[10:00,10:05)`. Không dùng điều kiện `<= endExclusive` vì có thể đếm đôi tại ranh giới.

Trong Java 17, có thể xác định cửa sổ dựa trên số giây Unix:

```java
import java.time.Instant;

static Instant windowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    return Instant.ofEpochSecond(
        Math.floorDiv(seconds, 300L) * 300L
    );
}
```

`Math.floorDiv` giúp xử lý đúng cả timestamp trước epoch khi chia lùi về ranh giới cửa sổ. Cửa sổ có `endExclusive = windowStart.plusSeconds(300)`. Điều này tạo cửa sổ **độ dài cố định 300 giây**, không phải ngày lịch theo múi giờ.

### Không gắn trực tiếp mốc idle detection vào cửa sổ

Một partition im lặng 10 phút theo **processing time** không có nghĩa mọi sự kiện của **10 phút event time** đã đến. Không được lấy `lastEventTime.plusMinutes(10)` làm watermark tự động nếu không có bằng chứng nguồn và mô hình out-of-orderness.

Nếu báo cáo cần **ngày địa phương**, ranh giới phải dùng `LocalDate` và `ZoneId` phù hợp; ngày chuyển DST có thể khác 24 giờ thực. Sự im lặng của partition không thay đổi mốc bắt đầu/kết thúc ngày nghiệp vụ, chỉ ảnh hưởng thời điểm operator được phép phát kết quả.

## 10. Idle và đóng cửa sổ: độ trễ khác với tính đúng

Khi bỏ một input idle khỏi min, watermark có thể nhảy từ 10:03 lên 10:15. Tác động có thể gồm:

1. Những cửa sổ đã đủ điều kiện nhận watermark mới được kích hoạt.
2. Downstream phát các bản aggregate on-time.
3. Timer theo event time đến hạn được gọi.
4. State đã hết **retention** có thể được dọn theo policy.
5. Late events phát sinh khi partition quay lại có thể bị drop hoặc phải correction.

Không nên đánh giá giải pháp chỉ bằng việc “latency giảm từ 12 phút xuống 0”. Cần đo cả:

- Tỷ lệ event đến sau watermark.
- Số correction/retraction.
- Tỷ lệ dữ liệu bị drop vì hết allowed lateness.
- Độ đầy đủ/doanh thu của kết quả cuối.
- Dung lượng state và checkpoint.
- Khả năng replay giống nhau với rule/source version.

### Event-time trigger không nhất thiết đồng nghĩa đóng vĩnh viễn

Một cửa sổ có thể phát kết quả đầu khi watermark đi qua ranh giới, nhưng vẫn giữ state để nhận late events trong một khoảng cho phép. Vì vậy cần phân biệt:

- **On-time firing:** phát kết quả ban đầu.
- **Late update:** cập nhật kết quả đã phát nếu policy/retention còn cho phép.
- **State cleanup:** xóa state khi không còn trách nhiệm nhận/sửa theo hợp đồng.

Một số framework có trigger/cleanup riêng; không thể suy ra việc watermark đi qua cửa sổ luôn lập tức xóa mọi state. Ngược lại, nếu cấu hình mặc định không cho lateness, event trở lại sau idle có thể bị loại ngay.

## 11. Keyed state, TTL và số cửa sổ còn sống

Giả sử có `K` khóa nhóm (khu vực, loại sản phẩm hoặc khách hàng) và `W` cửa sổ còn giữ. Số accumulator thực có thể gần với số cặp `(key, window)` đã phát sinh, ký hiệu `Q`:

\[
0 \le Q \le K \times W.
\]

Nếu watermark bị kẹt vì một partition không có dữ liệu mới, nhiều cửa sổ có thể không đóng và không hết retention. Với nguồn liên tục, số cặp state `Q` và dung lượng checkpoint có thể tiếp tục tăng, dù logic mỗi event là `O(1)` hoặc `O(\log K)` trung bình.

**Idle detection đúng** có thể giúp watermark tiến, kích hoạt cleanup và giảm state. Nhưng **idle detection sai** có thể dọn state quá sớm, làm mất khả năng sửa kết quả muộn. Đây là một đánh đổi giữa độ trễ, tài nguyên và tính đầy đủ dữ liệu.

### TTL theo processing time khác TTL theo event time

TTL của state store có thể dựa trên processing time, trong khi cửa sổ và watermark dùng event time. Nếu TTL chỉ là 5 phút thực tế kể từ lần cập nhật, một cửa sổ vẫn cần cho late event có thể bị xóa trước khi policy cho phép.

Một quy tắc thiết kế:

1. Định nghĩa lúc nào một window có thể phát.
2. Định nghĩa còn nhận late event đến khi nào.
3. Chọn cleanup/TTL bảo toàn ít nhất những thông tin cần để sửa/dedup theo policy.
4. Định nghĩa correction sau cleanup: quarantine/backfill hay từ chối.
5. Kiểm chứng restart/checkpoint không làm TTL thay đổi bất ngờ.

Không giả định “idle đã bật = có thể xóa toàn bộ state của partition”; keyed/window state có thể được chia sẻ theo khóa qua nhiều partition và cần checkpoint nhất quán.

## 12. Phân biệt idle với backpressure và partition bị lỗi

Một phân vùng có thể “không phát dữ liệu mới tới operator” vì:

- Broker còn backlog nhưng consumer không poll được do giới hạn in-flight.
- Consumer vẫn poll nhưng worker chưa hoàn tất parse/join.
- Sink quá chậm, upstream bị backpressure.
- Partition đang rebalance, mất quyền sở hữu hoặc bị pause.
- Lỗi mạng khiến không nhận được cả heartbeat lẫn event.

Nếu dùng duy nhất bộ đếm `secondsSinceLastEvent`, tất cả trường hợp trên trông giống nhau. Tuy nhiên một số trường hợp **đang có event cũ chờ xử lý**, nên loại watermark của input ấy có thể làm downstream phát và dọn cửa sổ trước khi event cũ được tiêu thụ.

### Cách kiểm tra trước khi đánh dấu idle

| Quan sát | Câu hỏi cần trả lời |
| --- | --- |
| `source_lag` | Broker còn bản ghi chưa fetch không? |
| `fetched_vs_processed` | Có nhiều event ở buffer/in-flight chưa xử lý không? |
| `last_poll_time` | Consumer có thực sự đang poll nguồn không? |
| `last_heartbeat_time` | Nguồn/owner còn sống không? |
| `checkpoint_age` | Tiến độ state/sink có đang bị kẹt không? |
| `backpressure_ratio` | Có stage chậm làm tắc đầu vào không? |
| `last_watermark_change` | Local watermark có tiến hay đứng yên? |
| `owner_epoch` | Có rebalance, worker cũ hay owner mới không? |

Không phải tất cả metric đều có sẵn ở mọi engine; ý chính là **đừng dùng absence of downstream events làm bằng chứng duy nhất**. Khi nghi ngờ sự cố hạ tầng, có thể ưu tiên không tiến watermark để bảo toàn tính đầy đủ, hoặc cho tiến theo policy có chấp nhận correction; lựa chọn nào cũng phải được ghi rõ.

### Idle do broker rỗng khác idle do consumer rỗng

Một broker partition không có bản ghi mới tại thời điểm poll là quan sát về **nguồn hiện tại**, vẫn không đảm bảo event xảy ra trong quá khứ sẽ không được gửi muộn từ producer. Một consumer không nhận bản ghi vì nó bị pause/đứng hàng đợi chỉ là quan sát về **quá trình đọc**, càng không đủ để suy event time.

## 13. End-of-input của batch khác idle trong streaming

Với batch hữu hạn, sau khi một partition đã đọc đủ file/chunk theo manifest, kiểm chứng số lượng và hoàn tất mọi tác động, nó có thể báo **finished**. Engine có thể dùng tín hiệu cuối nguồn để flush các cửa sổ còn lại.

Với streaming liên tục, source có thể không có dữ liệu nhiều giờ rồi lại có. Nó không “finished”; chỉ có thể được đánh dấu idle tạm thời theo policy.

| Tiêu chí | Idle tạm thời | End-of-input được xác nhận |
| --- | --- | --- |
| Bản chất | Không có tiến độ mới trong khoảng quan sát hoặc tín hiệu idle | Nguồn hữu hạn đã kết thúc tại snapshot/version |
| Có thể nhận event mới? | Có | Không, trong phạm vi snapshot kết thúc |
| Có nên suy watermark vô hạn? | Không | Chỉ theo giao thức kết thúc và điều kiện hoàn tất phù hợp |
| Có thể hoạt động trở lại? | Có, cần kiểm tra lateness | Không trong cùng phạm vi đã hoàn tất |
| Ảnh hưởng state | Có thể giúp đóng window nhưng cần giữ lateness | Có thể flush cuối nguồn và cleanup theo policy |
| Dùng trong backfill | Có thể, nhưng không thay tín hiệu kết thúc file | Cần dựa trên manifest/EOF/checkpoint đáng tin |

Một bài toán batch có 100 partition, trong đó 10 partition không chứa dòng nào, vẫn có thể hoàn thành. Nếu engine biết chính thức các partition rỗng đã kết thúc, chúng **không cần giữ watermark mãi mãi**. Nhưng chỉ đọc được 0 dòng vì lỗi quyền truy cập hoặc mất kết nối không phải bằng chứng partition rỗng.

## 14. Phân tán: source split, watermark hợp nhất và rebalance

Trong hệ thống nhiều worker, một worker có thể đọc nhiều partition nguồn. Mỗi partition có thể có local watermark và idle state, rồi watermark được tổng hợp ở cấp worker và tiếp tục hợp nhất downstream.

Sơ đồ minh họa:

```mermaid
flowchart TD
    A["Source split p0\nwatermark 10:15"] --> W0["Worker-0\nwatermark theo input active"]
    B["Source split p1\nidle"] --> W0
    C["Source split p2\nwatermark 10:12"] --> W1["Worker-1\nwatermark theo input active"]
    W0 --> M["Downstream merge\nwatermark min(10:15,10:12)=10:12"]
    W1 --> M
    M --> D["Event-time windows / timers"]
```

Nếu một partition idle không được đánh dấu ở **cấp source split** mà chỉ được quan sát sau khi đã gộp toàn bộ worker, có thể khó xác định input nào đang chặn. Framework có thể hỗ trợ idleness và watermark alignment ở các tầng khác nhau; cần đặt cấu hình ở đúng chỗ.

### Rebalance và việc input trở lại

Khi partition p1 chuyển từ worker A sang worker B:

1. Worker A dừng/nhường quyền theo owner epoch.
2. Chốt checkpoint/source progress và state theo protocol.
3. Worker B khôi phục tiến độ đã xác nhận, local watermark/idleness phù hợp.
4. Nếu B đọc lại event cũ hơn global watermark downstream, event phải theo late policy, không tự mở lại toàn bộ lịch sử.
5. Worker cũ không được phát checkpoint hoặc tác động sink sau khi đã mất quyền sở hữu nếu giao thức cần fencing.

**Không suy rằng watermark của worker mới bằng processing time hiện tại.** Nếu source chỉ có timestamp cũ, việc gán watermark ngay bằng “now” có thể biến hàng loạt bản ghi hợp lệ thành late.

### Watermark alignment khác idle detection

- **Idle detection:** loại input tạm im lặng khỏi việc chặn watermark hợp nhất.
- **Watermark alignment:** điều phối các input quá nhanh/quá chậm để hạn chế chênh lệch tiến độ và lượng buffer/state, tùy hỗ trợ của engine.

Hai cơ chế giải quyết các vấn đề khác nhau. Một phân vùng không phát sinh dữ liệu có thể cần idle detection; một phân vùng phát rất nhiều event nhưng bị chậm lại có thể cần quan sát lag/alignment, không nhất thiết phải đánh dấu idle.

## 15. Khi có nhiều nguồn join, input idle còn ảnh hưởng tính đúng của join

Không chỉ cửa sổ tổng hợp chịu ảnh hưởng. Một phép **interval join**, **temporal join** hoặc **two-stream join** thường cần tiến độ watermark từ cả hai phía để biết thời điểm có thể kết thúc giữ state ứng viên.

Ví dụ:

```text
Orders stream (event time):   đã tiến tới 10:30
Payments stream (event time): chỉ tiến tới 10:03, im lặng
Join window:                  chờ payment tương ứng
```

Nếu `Payments` thực sự idle, hệ thống có thể kích hoạt timeout/cleanup theo policy. Nhưng nếu payment của order 10:10 đến rất muộn sau khi phía payment bị loại khỏi watermark, phép join có thể không còn state để ghép.

Do đó, với nhiều input cần thống nhất:

- Mỗi input phát watermark theo ngữ nghĩa gì?
- Điều kiện nào cho phép loại một input idle?
- State của join sống bao lâu khi một phía im lặng?
- Late matches được drop, quarantine hay phát correction?
- Output của left/outer join có thể đã phát “unmatched” rồi được cập nhật khi match đến muộn hay không?
- Reference version theo event time có được giữ để replay đúng không?

**Tăng tiến độ watermark bằng cách bỏ input không có dữ liệu mới có thể làm tăng độ trễ sửa kết quả**, chứ không chỉ tăng tốc hiển thị.

## 16. Tài nguyên, độ phức tạp và điểm nghẽn

Gọi:

- `P` là số partition nguồn.
- `A` là số partition đang active.
- `I = P - A` là số partition idle hoặc finished theo trạng thái, cần phân biệt từng loại.
- `N` là số sự kiện đến trong một khoảng đo.
- `K` là số key nhóm còn hoạt động.
- `Q` là số cặp `(key, window)` đang giữ state.
- `L` là độ lệch watermark giữa các partition.
- `C` là số cửa sổ cần phát/cleanup sau một lần watermark nhảy lớn.

Với coordinator đơn giản quét mọi partition mỗi khi có cập nhật, chi phí tính lại min là `O(P)` mỗi cập nhật. Nếu có `U` lần cập nhật, tổng phần này là `O(UP)`. Khi P lớn, có thể cần cây/heap/index hoặc thuật toán tăng dần phù hợp để giảm chi phí, đồng thời quản lý việc input đổi active/idle. Ví dụ Java 17 phía trên ưu tiên tính dễ hiểu, không tối ưu cho hàng trăm nghìn partition.

State của phép tổng hợp có thể theo số cặp `Q`:

\[
S_{\mathrm{state}} \approx O(Q)
\]

khi mỗi cặp chỉ giữ accumulator kích thước bị chặn, chưa tính dedup state, buffers, reference index và checkpoint. Nếu watermark đứng lâu, `Q` có thể tăng theo event mới và số cửa sổ chưa được dọn.

Khi một input được mark idle và global watermark nhảy xa, có thể có **nhiều timer cùng đến hạn**. Điều này tạo burst CPU, I/O và sink writes:

- Phát hàng loạt window results.
- Cleanup một lượng lớn keyed state.
- Ghi checkpoint lớn.
- Tạo nhiều upsert/retraction nếu late events xuất hiện sau đó.

Vì vậy metric cần quan sát cả **đỉnh** khi watermark tiến nhanh, không chỉ trạng thái khi bị kẹt. Backpressure có thể xuất hiện chính lúc vừa “giải phóng” watermark.

### Không nhầm cải thiện latency với tiết kiệm tổng tài nguyên

Idle detection đúng có thể giảm số cửa sổ chờ và memory state. Nhưng nếu source thường xuyên active/idle, quá nhiều late corrections và writes có thể làm tổng I/O tăng. Đánh giá giải pháp bằng cả throughput, lateness rate, correction rate, peak state và sink costs.

## 17. Metric quan trọng và cảnh báo

| Metric | Dùng để trả lời |
| --- | --- |
| `partition_idle_count` | Bao nhiêu split đang được đánh dấu idle? |
| `partition_active_count` | Bao nhiêu split đang tham gia tính watermark? |
| `partition_last_event_age` | Bao lâu từ lần cuối source nhận event có ý nghĩa? |
| `partition_last_watermark_age` | Watermark cục bộ đứng yên bao lâu? |
| `watermark_global` | Tiến độ event time đã công bố của pipeline? |
| `watermark_lag_seconds` | Chênh lệch giữa tiến độ mong muốn và watermark thực? Nêu rõ mốc so sánh |
| `watermark_skew_seconds` | Các input active lệch tiến độ bao nhiêu? |
| `blocking_partition_count` | Bao nhiêu partition đang quyết định giá trị min? |
| `late_event_count` | Có bao nhiêu event đến sau tiến độ đã công bố? |
| `late_dropped_count` | Có bao nhiêu event bị loại vì quá hạn? |
| `late_correction_count` | Bao nhiêu bản upsert/retraction phát do late event? |
| `active_window_count`, `state_bytes` | Bao nhiêu window/state còn giữ? |
| `event_time_timer_backlog` | Có nhiều timer chờ watermark không? |
| `watermark_jump_seconds` | Watermark tiến đột ngột bao xa sau idle? |
| `source_backlog` / `consumer_lag` | Có sự kiện đang chờ ở nguồn không? |
| `in_flight_count` / `backpressure_ratio` | Có phải consumer xử lý chậm thay vì nguồn rỗng? |
| `checkpoint_duration` / `checkpoint_age` | State và tiến độ có đang khôi phục/ghi bền đúng không? |
| `partition_owner_epoch` | Có rebalance hoặc worker cũ tiếp tục phát tiến độ không? |

Một số nhãn như partition ID có thể rất nhiều giá trị; dashboard cần cân bằng mức chi tiết và cardinality metric. Không dùng từng `eventId` làm nhãn metric; với sự kiện cá nhân hoặc thanh toán, log và side output phải theo quyền truy cập/retention phù hợp.

### Mẫu kịch bản cảnh báo

- **Watermark toàn cục đứng nhưng input vẫn có throughput:** tìm partition active có watermark nhỏ nhất, so sánh backlog và idle state.
- **Idle count tăng đột ngột:** kiểm tra nguồn có thật sự rỗng hay mạng/broker đang lỗi.
- **Late-dropped tăng sau thay timeout:** nghi ngờ đánh dấu idle quá sớm hoặc consumer phục hồi với dữ liệu cũ.
- **State bytes tăng cùng watermark lag:** cửa sổ có thể đang bị giữ do một input chậm.
- **Watermark jump lớn và sink latency tăng:** timer/emit/cleanup burst sau khi loại input idle.
- **Resume sau rebalance làm global watermark muốn lùi:** cần kiểm tra local watermark/owner state, không hạ mốc đã công bố.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi không có event là end-of-input | Đóng window và xóa state quá sớm | Phân biệt idle tạm với finished được nguồn xác nhận |
| Lấy min từ cả partition đã idle | Watermark đứng mãi vì nguồn thưa dữ liệu | Sử dụng cơ chế idleness đúng của framework |
| Loại partition chỉ vì downstream không có callback | Backpressure bị nhầm idle | Quan sát source lag, queue và in-flight |
| Cho watermark đi lùi khi partition resume | Mâu thuẫn với timer/window đã phát | Giữ monotonic published watermark, xử lý late event |
| Dùng `Instant.now()` làm watermark khi im lặng | Đánh rơi event có event time cũ | Watermark dựa trên tiến độ nguồn và policy |
| Mark tất cả idle rồi phát `Instant.MAX` | Flush vĩnh viễn khi nguồn còn có thể sống lại | Giữ watermark cũ; chỉ dùng end-of-input thật |
| Không ghi nhận late event sau idle | Mất dấu doanh thu chưa được tính | Metric, side output, correction/backfill |
| Xóa state ngay khi window on-time fire | Không thể sửa kết quả trong allowed lateness | Retention phù hợp policy |
| Kết hợp output version bằng phép cộng | Double count kết quả sửa | Upsert hoặc retraction/delta idempotent |
| Dùng TTL theo processing time thay retention event time | State bị dọn trước khi late data đến | Phối hợp TTL, watermark, retry và correction |
| Chia report theo processing time khi partition hồi phục | Event rơi vào ngày/cửa sổ sai | Giữ `Instant` và window theo event time |
| Quên checkpoint watermark/idleness/source cursor | Replay khác tiến độ, không giải trình được | Snapshot state và source progress nhất quán |
| Dùng local offset làm global order | Sai khi nhiều partition có offset độc lập | Quản lý per-partition progress và hợp nhất theo event-time frontier |
| Timeout quá ngắn để giảm latency | Tăng late drop và correction | Đo inter-arrival/lag, điều chỉnh SLA có kiểm chứng |
| Timeout quá dài | Watermark kẹt, RAM và trễ tăng | Dùng idle detection có cơ sở nguồn |
| Giả định engine nào cũng dùng một dấu `>= end` | Sai ở ranh giới window | Xem watermark và timestamp precision semantics của engine |

## 19. Kiểm thử theo tình huống và bất biến

Một bộ test tốt cần kiểm tra không chỉ trường hợp bình thường mà cả **input hoàn toàn rỗng, backpressure, idle sai, late event và checkpoint recovery**.

| Ca kiểm thử | Thiết lập | Kết quả kỳ vọng |
| --- | --- | --- |
| Hai partition cùng tiến | p0=10:15, p1=10:12 | Global theo min = 10:12 |
| Một partition chưa có WM | p0=10:15, p1 active chưa khởi tạo | Chưa tiến theo p0 một cách vô điều kiện |
| Một partition idle | p0=10:15, p1 idle tại 10:03 | Global có thể đạt 10:15 |
| Tất cả idle | Cả hai không có event nhưng còn có thể resume | Không tự coi source finished |
| End-of-input thật | Manifest/EOF đã xác nhận | Flush cuối nguồn theo framework policy |
| Resume bằng event cũ | Global 10:15, event p1=10:02 | Phân loại late, không lùi global WM |
| Resume bằng event mới | Event p1 hợp lệ và local tiến dần | Global tiến theo active inputs |
| Backpressure nhưng còn backlog | Downstream im lặng, source có 1.000 queued | Không vội coi toàn bộ nguồn là idle an toàn |
| Chênh lệch watermark lớn | p0=11:00, p1=10:00 | Global bị giới hạn hoặc idle policy có hiệu lực |
| Late event còn retention | Cửa sổ đã phát, state còn | Update/retraction đúng một lần |
| Late event quá retention | State đã dọn | Drop/quarantine/backfill theo policy |
| Corrected event đổi nhóm | HCM → HN, event time không đổi | Trừ contribution cũ, cộng mới |
| New partition | Partition mới chưa phát WM | Khởi tạo progress đúng, không suy bằng now |
| Rebalance | p1 đổi worker | Owner epoch và watermark/state nhất quán |
| Checkpoint/replay | Restore local/global watermark và keyed state | Không hạ global đã công bố hoặc double count |
| Idle timeout biên | Event ngay trước/sau ngưỡng | Hành vi theo quy tắc đo thời gian/heartbeat |
| Cửa sổ đúng ranh giới | Event timestamp đúng 10:05 | Thuộc `[10:05,10:10)`, không `[10:00,10:05)` |
| All-idle lâu dài | 1 giờ không event | Không vô hạn state/timeout mà không giám sát |
| Watermark jump | p1 idle làm global nhảy 12 phút | Timer/emit/cleanup đúng, có metric burst |
| Processing-time lag | Event 10:02 xử lý 10:30 | Đúng event-time window; late policy rõ |

### Bất biến 1 — Watermark đã phát không giảm

Với hai lần công bố liên tiếp:

\[
W_{\text{published},t+1}\ge W_{\text{published},t}.
\]

Một input resume với local watermark thấp không được khiến downstream nhận watermark mới nhỏ hơn đã công bố. Late event được xử lý theo chính sách chứ không âm thầm chỉnh toàn bộ lịch đã đóng.

### Bất biến 2 — Min của tập active khi có đủ tiến độ

Khi mọi input active đã có watermark, ứng viên:

\[
W_{\text{candidate}}=\min_{p\in \mathrm{ACTIVE}} W_p.
\]

Giá trị công bố mới phải tôn trọng tính đơn điệu và giao thức cụ thể của engine. Nếu một input active chưa có watermark, không được tự coi nó có tiến độ bằng input nhanh nhất. Nếu tập active rỗng, không tự suy ra watermark vô hạn.

### Bất biến 3 — Event window không đổi khi arrival time đổi

Với cùng `eventTime` và window definition, sự kiện có cùng window key ngay cả khi được xử lý sau timeout idle. **Việc nó có còn được chấp nhận/cập nhật kết quả hay không** là câu hỏi khác, do watermark/late policy quyết định.

### Bất biến 4 — Đối chiếu đầu vào với xử lý late

Nếu một khoảng input có `N` logical event và mỗi event đã được đưa đến một quyết định cuối không chồng lấp:

\[
N = N_{\mathrm{onTimeAccepted}}
+ N_{\mathrm{lateAccepted}}
+ N_{\mathrm{lateDropped}}
+ N_{\mathrm{invalid}}
+ N_{\mathrm{otherExplicit}}.
\]

Cần phân biệt các record chưa xử lý/in-flight; với job đang chạy, không cộng chúng thành failed. Cũng cần phân biệt số message đọc lại và số event ID nghiệp vụ duy nhất.

### Bất biến 5 — Tổng tiền sau correction

Khi mỗi sale có một đóng góp cuối hợp lệ và sink theo upsert hoặc delta chính xác:

\[
\sum_{\text{window,key}}\mathrm{amountFinal}
=
\sum_{\text{accepted logical sale}}\mathrm{amount}.
\]

Nếu sự kiện bị loại vì quá late theo policy, vế phải chỉ gồm các sale **được chấp nhận theo cùng policy**, hoặc cần một đối soát riêng cho phần bị loại. Không dùng tổng tiền chỉ của on-time events rồi so với output đã nhận late corrections mà không đồng nhất tập đóng góp.

### Bất biến 6 — Chỉ source hữu hạn đã kết thúc mới flush theo EOF

Một partition không phát event trong một khoảng thời gian dài không đủ chứng minh nó đã finished. End-of-input phải do hợp đồng nguồn/manifest/connector chứng thực; restart có thể tạo dòng mới trong streaming không giới hạn.

## 20. Bài tập vận dụng

Một nền tảng thương mại điện tử có bốn partition Kafka-like, mỗi partition được gán cho một worker trong một consumer group. Dữ liệu gồm `tenantId`, `eventId`, `revision`, `region`, `amount`, `eventTime`, `partitionId` và `offset`. Cửa sổ doanh thu là **tumbling 5 phút theo event time**, còn sink hỗ trợ upsert theo `(region, windowStart, ruleVersion)`.

Trong 15 phút hoạt động:

- `p0` nhận giao dịch liên tục, local watermark tiến tới 10:30.
- `p1` chỉ có giao dịch cuối lúc 10:04, local watermark dừng ở 10:03.
- `p2` xử lý chậm vì DB lookup, đã fetch tới offset 900 nhưng còn 200 record trong queue, local watermark 10:12.
- `p3` không có event trong snapshot nguồn hữu hạn; connector có tín hiệu end-of-input chính thức.
- Lúc 10:20 processing time, operator chưa phát xong nhiều cửa sổ 10:05–10:15; hệ thống cần báo cáo sớm nhưng không được âm thầm mất doanh thu.
- Khi đánh dấu p1 idle, sau đó nó gửi event cũ có event time 10:02 và revision hợp lệ cho một giao dịch đã được ghi.

Yêu cầu:

1. Tính watermark hợp nhất khi p0/p1/p2 đều active, p3 finished; giải thích tại sao p1 có thể chặn cửa sổ dù p0 đã đến 10:30.
2. Chọn một chính sách idle detection cho p1 (nguồn thưa sự kiện) và nêu các tín hiệu cần xác minh trước khi loại nó khỏi min.
3. Giải thích vì sao **không** được đánh dấu p2 idle chỉ dựa vào downstream im lặng khi còn 200 record in-flight.
4. Khi p1 idle, xác định watermark ứng viên từ p0/p2. Cửa sổ 10:05–10:10 có đủ điều kiện firing theo quy ước exclusive frontier không?
5. Khi p1 quay lại với event 10:02, phân biệt điều kiện **late so với published watermark** và khả năng **late update** nếu window state còn giữ.
6. Thiết kế chính sách allowed lateness, TTL và correction/retraction để số tiền của giao dịch revision mới được phản ánh đúng một lần.
7. Mô tả hành vi khi **tất cả p0/p1/p2 idle** nhưng source chưa finished; có được tự phát “end-of-stream” không? Vì sao?
8. Thiết kế trạng thái partition gồm `ACTIVE/IDLE/FINISHED`, local watermark, checkpoint, owner epoch và last-event activity; vẽ state machine chuyển đổi.
9. Nêu cách khôi phục watermark/keyed state khi p1 rebalance sang worker mới, tránh watermark giảm và tránh worker cũ phát kết quả muộn.
10. Thiết kế metric/cảnh báo cho stuck global watermark, idle count, queued records, late drop, correction, window state bytes, checkpoint duration và watermark jump.
11. Viết ít nhất mười test cho p1 idle, p2 backpressure, all idle, finished, resume cũ/mới, cutoff của cửa sổ, rebalance, recovery và correction.
12. Đề xuất thử nghiệm A/B với hai `idleTimeout` khác nhau; nêu cách so sánh report latency, late correction rate, dropped revenue, state footprint và consistency, thay vì chỉ nhìn thời gian phát cửa sổ đầu tiên.

**Tiêu chí hoàn thành:** reviewer có thể trả lời **input nào đang quyết định watermark hợp nhất, vì sao được phép/không được phép loại nó khỏi phép lấy min, điều gì xảy ra với event cũ khi input quay lại và kết quả/state nào còn có thể sửa sau khi watermark tiến**.

## Ghi nhớ

**Một phân vùng không phát sinh dữ liệu có thể giữ toàn bộ watermark của pipeline đứng yên nếu nó vẫn được coi là active.** Trong một hệ thống hợp nhất watermark bằng `min`, mark idle hợp lệ giúp watermark và cửa sổ tiến tiếp, nhưng không có nghĩa dữ liệu từ phân vùng đó đã vĩnh viễn kết thúc. Khi nguồn hoạt động lại, event có timestamp cũ có thể trở thành late; watermark đã công bố không được đi lùi.

Trong DATA_PROCESSING, hãy phân biệt **idle thật, nguồn bị chậm, backpressure, rebalance và end-of-input**; cấu hình idleness ở đúng lớp nguồn/framework; theo dõi event-time lag, state size, late events và correction. Giữ nguyên cửa sổ theo event time, bảo toàn checkpoint/keyed state và chọn chính sách xử lý dữ liệu muộn rõ ràng để tăng tốc công bố kết quả **mà vẫn có thể giải thích, đối soát và khôi phục chính xác**.

