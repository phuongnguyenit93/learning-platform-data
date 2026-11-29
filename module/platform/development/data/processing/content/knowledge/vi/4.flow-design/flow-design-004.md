# Phân biệt cấu hình luồng với dữ liệu và trạng thái lúc chạy

Khi thiết kế một pipeline xử lý dữ liệu, có ba nhóm thông tin thường xuất hiện trong cùng một chương trình: **cấu hình luồng** quy định *pipeline phải làm gì*, **dữ liệu lúc chạy** là *những gì pipeline đang xử lý*, và **trạng thái lúc chạy** ghi nhớ *những gì đã xảy ra để xử lý tiếp cho đúng*. Nhầm lẫn các nhóm này dễ dẫn đến kết quả không tái lập, bản ghi bị cộng trùng, không khôi phục được sau lỗi hoặc thay đổi cấu hình làm hỏng kết quả đang tính dở.

Bài nằm trong chương **Thiết kế luồng** của module **DATA_PROCESSING**. Ta dùng ví dụ chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections và Stream API, rồi xét hệ quả khi vận hành theo batch, streaming hoặc phân tán. Những khái niệm **window, state, checkpoint, watermark, backpressure, replay** chỉ có thể dùng đúng khi xác định được thông tin nào thuộc về cấu hình, dữ liệu hay trạng thái.

## 1. Ba khái niệm, ba vai trò

| Nhóm | Câu hỏi trả lời | Ví dụ | Ai tạo/cập nhật? | Vòng đời điển hình |
| --- | --- | --- | --- | --- |
| **Cấu hình luồng** (*flow configuration/definition*) | **Xử lý theo quy tắc và cấu trúc nào?** | Các bước `normalize → filter → enrich → group → sum`; múi giờ báo cáo; kích thước cửa sổ; phiên bản luật tính; giới hạn số tác vụ đồng thời | Người thiết kế, cấu hình triển khai hoặc hệ điều phối; thay đổi qua quy trình quản lý phiên bản | Được nạp và cố định cho một phiên chạy hoặc phiên bản pipeline |
| **Dữ liệu lúc chạy** (*runtime data*) | **Sự kiện/bản ghi cụ thể nào đang đi qua pipeline?** | Sự kiện `E-101`, số tiền `100000 VND`, `customerId=C1`, `eventTime=10:03`; bản ghi đã chuẩn hóa; kết quả join | Nguồn phát và các phép biến đổi sinh ra | Thay đổi theo từng bản ghi/lô; có thể lưu lại hoặc phát đi |
| **Trạng thái lúc chạy** (*runtime state*) | **Pipeline cần nhớ điều gì từ những lần xử lý trước?** | Tổng tạm theo cửa sổ, tập `eventId` đã nhận, bản ghi chờ join, offset đã xử lý, watermark, tiến độ checkpoint | Engine/worker duy trì khi xử lý; có thể snapshot và khôi phục | Thay đổi theo sự kiện, bị giới hạn vòng đời và cần phục hồi khi có lỗi |

Một **cấu hình** có thể chứa giá trị như `windowSize=5 phút`; một **bản ghi** chứa `eventTime=10:03`; còn **trạng thái** có thể chứa `total[(10:00, VIP)] = 350000`. Ba giá trị ấy có quan hệ nhân quả nhưng khác nhau về vai trò và cách quản lý.

```mermaid
flowchart TB
    C["Cấu hình luồng v3: các bước, quy tắc, cửa sổ"] -. "chi phối" .-> P["Pipeline: nhận → chuẩn hóa → lọc → join → tổng hợp"]
    D["Dữ liệu: sự kiện đơn hàng liên tục"] --> P
    R[("Trạng thái: ID đã thấy, tổng cửa sổ, offset")] <--> P
    P --> O["Kết quả: doanh thu theo nhóm"]
    R -. "snapshot / khôi phục" .-> K[("Checkpoint")]
```

**Điểm cốt lõi:** cùng một cấu hình có thể xử lý hàng triệu bản ghi; mỗi bản ghi đi qua các bước để tạo dữ liệu mới; trạng thái tổng hợp ghi nhớ kết quả tích lũy giữa các bản ghi. Một thành phần hạ tầng có thể chứa cả ba loại, nhưng cách **lưu, thay đổi và kiểm chứng** chúng vẫn cần tách rõ.

## 2. Cấu hình luồng: bản thiết kế các phép xử lý

Cấu hình mô tả **cấu trúc xử lý** và những lựa chọn có chủ đích của người thiết kế. Một flow có thể được khai báo bằng file YAML, JSON, mã Java, builder API, giao diện kéo thả hoặc kết hợp các hình thức đó. Hình thức lưu không quyết định bản chất; một object Java bất biến cũng có thể đại diện cho cấu hình.

Một ví dụ cấu hình minh họa:

```yaml
flowId: paid-revenue-by-segment
flowVersion: 3
input:
  source: order-events
  schemaVersion: 2
steps:
  - normalize
  - deduplicate-by-event-id
  - filter-paid
  - join-customer-segment
  - group-by-window-and-segment
  - sum-amount-vnd
rules:
  includedStatus: PAID
  reportTimezone: Asia/Ho_Chi_Minh
  windowType: tumbling
  windowSize: PT5M
  allowedLateness: PT10M
  customerSegmentSnapshot: customers-2026-11-28
operationalLimits:
  maxInFlight: 1000
output:
  destination: revenue-window-summary
  key: [windowStart, segment, flowVersion]
  writeMode: upsert
```

Đây là **bản mô tả thiết kế**, chưa phải chương trình streaming hoàn chỉnh. Engine thực tế phải hiểu và triển khai các bước, cơ chế giữ state, watermark, checkpoint và giới hạn tải. `allowedLateness` là **quy tắc cho phép trễ**; watermark hiện tại là **trạng thái quan sát**. `maxInFlight` là **giới hạn được cấu hình**; số phần tử đang chờ hiện tại là **số đo trạng thái vận hành**.

### 2.1. Những gì nên nằm trong cấu hình

- **Định tuyến và topology:** nguồn, đích, thứ tự bước, nhánh phân luồng lỗi, tên của các phép biến đổi và sơ đồ phụ thuộc.
- **Quy tắc nghiệp vụ:** trạng thái nào được tính, cách định nghĩa doanh thu, đơn vị tiền, khóa join/khóa nhóm, phiên bản chỉ số.
- **Quy tắc thời gian:** múi giờ báo cáo, kiểu cửa sổ, kích thước cửa sổ, chính sách watermark và khoảng cho phép đến muộn.
- **Ràng buộc vận hành:** số worker hoặc tác vụ, giới hạn đồng thời/buffer, chính sách retry, thời gian giữ state, chu kỳ checkpoint và ngưỡng cảnh báo.
- **Phiên bản và tham chiếu:** phiên bản schema, mã quy tắc, phiên bản snapshot của bảng tra cứu và nơi lưu kết quả.

Tốt nhất một phiên xử lý có **định danh cấu hình và phiên bản rõ ràng**. Khi cần tái tính một lô cũ, phải biết đã dùng rule nào, múi giờ nào và dữ liệu tham chiếu phiên bản nào. Chỉ biết “chạy code mới nhất” là không đủ nếu luật tính đã đổi.

### 2.2. Cấu hình không phải nơi nhét dữ liệu đang thay đổi

Các giá trị sau thường **không thuộc cấu hình luồng**:

| Giá trị | Phân loại phù hợp | Lý do |
| --- | --- | --- |
| `eventId = E-101` trong thông điệp đến | Dữ liệu đầu vào | Khác nhau theo từng sự kiện |
| `amountVnd = 100000` của một đơn hàng | Dữ liệu đầu vào | Là nội dung nghiệp vụ được xử lý |
| Tổng doanh thu đang tích lũy cho cửa sổ 10:00 | Trạng thái lúc chạy | Thay đổi sau từng sự kiện |
| Offset broker đã xử lý đến 8217 | Trạng thái tiến độ | Phụ thuộc phiên chạy và partition |
| `currentQueueDepth = 850` | Quan sát vận hành ở thời điểm hiện tại | Biến động theo tải; có thể xuất ra metric |
| Bảng khách hàng có 500.000 hàng | **Dữ liệu tham chiếu** | Là dữ liệu để join; cấu hình có thể trỏ đến **phiên bản** của nó |

Ví dụ `customerSegmentSnapshot=customers-2026-11-28` trong YAML là **tham chiếu cấu hình**; hàng `{customerId: C1, segment: VIP}` bên trong snapshot lại là **dữ liệu tham chiếu**. Không nên hiểu mọi dữ liệu được load khi khởi động là cấu hình. Một bảng tra cứu lớn vẫn là dữ liệu, dù được cache trong bộ nhớ để join nhanh.

## 3. Dữ liệu lúc chạy: mỗi bản ghi mang nội dung nghiệp vụ

Dữ liệu lúc chạy là phần đi vào, di chuyển giữa các bước và rời khỏi luồng. Ví dụ nguồn phát sự kiện thanh toán:

```json
{
  "eventId": "E-101",
  "customerId": "C1",
  "amountVnd": "100000",
  "status": "paid",
  "eventTime": "2026-11-28T10:03:00+07:00"
}
```

Luồng **chuẩn hóa** có thể tạo một object mới với `status=PAID`, `amountVnd=BigDecimal(100000)` và `eventTime` được parse thành `Instant`. Sau **join**, object có thể được bổ sung `segment=VIP`. Sau **group/aggregate**, một hoặc nhiều bản ghi đầu vào góp vào một hàng tổng theo `(windowStart, segment)`.

Trong các bước này, dữ liệu có thể đổi **hình dạng** và **ý nghĩa**:

```text
RawOrderEvent --normalize--> ParsedOrderEvent
ParsedOrderEvent --filter-->  EligibleEvent
EligibleEvent --join-->     EnrichedEvent
EnrichedEvent --group-->   WindowContribution
WindowContribution --sum--> WindowRevenue
```

`RawOrderEvent` và `EnrichedEvent` đều là dữ liệu, không biến thành cấu hình chỉ vì chúng là object Java. **Tổng doanh thu cuối được phát ra** là dữ liệu đầu ra; **tổng đang giữ để chờ sự kiện tiếp theo** là trạng thái nội bộ. Đôi khi hai giá trị bằng nhau tại một thời điểm, nhưng vai trò và vòng đời khác nhau.

### 3.1. Tính bất biến của bản ghi giúp dễ truy vết

Trong Java, có thể dùng `record` để biểu diễn các giá trị dữ liệu, tạo object mới tại mỗi bước thay vì sửa đi sửa lại trường của cùng một object. Ví dụ:

```java
record RawOrder(String eventId, String amountText, String statusText) {}
record ParsedOrder(String eventId, java.math.BigDecimal amount,
                   String status) {}

RawOrder raw = new RawOrder("E-101", "100000", " paid ");
ParsedOrder parsed = new ParsedOrder(
    raw.eventId(), new java.math.BigDecimal(raw.amountText().trim()),
    raw.statusText().trim().toUpperCase(java.util.Locale.ROOT));
```

`record` tạo một lớp giữ dữ liệu gọn và các trường tham chiếu là `final`; tuy nhiên **không tự bảo đảm bất biến sâu** nếu trường giữ `List` hoặc `Map` còn sửa được. Khi cần bất biến sâu, nên kiểm soát việc sao chép/phơi bày các collection. Dữ liệu được giữ trong `List` của một batch có thể hữu hạn; dữ liệu được nhận từ broker có thể đến liên tục. Cả hai vẫn là **dữ liệu lúc chạy**, dù cách nhận khác nhau.

### 3.2. Metadata đi kèm dữ liệu không nhất thiết là state

Một message có thể được đóng gói cùng `source`, `partition`, `offset`, `ingestedAt` và `schemaVersion`. Chúng là **metadata của lần nhận cụ thể**. Ngược lại, `lastCommittedOffset` do consumer lưu để biết khởi động lại từ đâu là **trạng thái tiến độ**. Phân biệt hai vai trò giúp tránh nhầm *offset nằm trong envelope* với *offset đã được xử lý an toàn*.

## 4. Trạng thái lúc chạy: bộ nhớ logic của pipeline

Các phép chỉ dựa trên từng bản ghi như `map` hoặc `filter` có thể xử lý không cần nhớ bản ghi cũ. Nhưng **deduplication, group/aggregate tăng dần, join hai dòng dữ liệu hoặc phát kết quả theo cửa sổ** thường cần nhớ những gì đã đi qua. Đó là trạng thái lúc chạy.

| Loại state | Ví dụ | Vì sao cần? | Khi nào được dọn? |
| --- | --- | --- | --- |
| **Deduplication state** | Tập `(sourceId, eventId)` đã xử lý | Một sự kiện được gửi lại không làm cộng thêm tiền | Theo cửa sổ chống trùng và thời hạn phát lại của nguồn |
| **Aggregation state** | `sum[(10:00, VIP)] = 350000` | Cập nhật kết quả khi sự kiện mới đến | Sau khi cửa sổ đóng và hết thời hạn cập nhật trễ |
| **Join state** | Sự kiện thanh toán đang chờ bản ghi khách hoặc bản ghi đối ứng | Ghép các sự kiện đến không đồng thời | Theo thời hạn chờ, TTL và quy tắc xử lý trường hợp thiếu |
| **Progress state** | Offset/partition đã xử lý an toàn | Khôi phục từ vị trí phù hợp sau lỗi | Được cập nhật và checkpoint theo tiến độ |
| **Time state** | Watermark, timer, cửa sổ chờ phát kết quả | Biết khi nào có thể đóng hoặc cập nhật cửa sổ | Theo tiến độ sự kiện và chính sách cho phép trễ |
| **Operational state/metric** | Queue depth, in-flight requests, số lần retry đang chờ | Điều tiết tải, giám sát sức khỏe hệ thống | Thay đổi theo tải; không nhất thiết là state nghiệp vụ cần checkpoint |

**State không nhất thiết nằm trong RAM.** Một engine có thể giữ state trong bộ nhớ, trong kho key-value, trên đĩa hoặc hệ lưu trữ phân tán; snapshot của state được lưu bền vững để khôi phục. Ngược lại, dữ liệu thô được lưu trong database vẫn là **dữ liệu nguồn**, không tự trở thành trạng thái chỉ vì nó tồn tại trên đĩa.

### 4.1. Một thay đổi ở cùng khóa nhóm làm state biến đổi thế nào?

Giả sử cấu hình dùng cửa sổ cố định 5 phút, chỉ tính `PAID` và join phân khúc `VIP`:

| Lượt nhận | Dữ liệu mới | Thao tác lên state | `total[(10:00, VIP)]` |
| --- | --- | --- | ---: |
| 1 | `E-1`, 100.000, lúc 10:01 | Ghi `E-1` đã thấy, cộng 100.000 | 100.000 |
| 2 | `E-2`, 200.000, lúc 10:03 | Ghi `E-2` đã thấy, cộng 200.000 | 300.000 |
| 3 | Phát lại chính `E-2` | Nhận diện trùng, **không cộng** | 300.000 |
| 4 | `E-3`, 50.000, lúc 10:04 | Ghi `E-3` đã thấy, cộng 50.000 | 350.000 |

**Cấu hình cửa sổ 5 phút không đổi** sau bốn lượt. **Dữ liệu** khác nhau ở từng lượt. **Trạng thái** chuyển qua các giá trị 100.000 → 300.000 → 300.000 → 350.000. Nếu chỉ lưu định nghĩa flow mà mất `seenIds` và tổng đang tính, khởi động lại có thể cộng trùng hoặc mất phần tổng chưa ghi bền vững.

### 4.2. Watermark, checkpoint và backpressure thuộc nhóm nào?

Phân biệt **quy tắc cấu hình** với **giá trị hiện hành**:

| Cặp khái niệm | Cấu hình luồng | Trạng thái/quan sát khi chạy |
| --- | --- | --- |
| Window | `windowSize = PT5M`, `windowType = tumbling` | Tổng, số bản ghi và timer đang giữ cho từng window |
| Late event | `allowedLateness = PT10M` | Watermark hiện tại; window còn được phép cập nhật hay không |
| Checkpoint | `checkpointInterval = PT30S` | Checkpoint gần nhất đã hoàn tất, nội dung state/offset trong snapshot |
| Backpressure | `maxInFlight = 1000`, giới hạn buffer | Hiện có 870 phần tử chờ, lag tăng, tốc độ xử lý thực tế |
| Retry | `maxRetries = 3`, khoảng nghỉ giữa các lần thử | Bản ghi nào đang retry, đã thử bao nhiêu lần |
| Partitioning | Chia state theo `customerId` hoặc `(windowStart, segment)` | Partition đang được worker nào sở hữu; trạng thái thực tế của từng khóa |

Đối với hệ xử lý dữ liệu liên tục, **watermark là tiến độ ước lượng theo event time**, không phải dấu thời gian cấu hình cố định. Cách phát watermark là quy tắc; **watermark đang ở mốc nào** là trạng thái phát sinh từ dữ liệu đã quan sát và cơ chế của engine. Watermark tiến qua cuối cửa sổ không chứng minh tuyệt đối rằng sẽ không có sự kiện cũ, nên vẫn phải có chính sách cho sự kiện đến muộn.

## 5. Vòng đời của cấu hình, dữ liệu và state

Một chu trình triển khai thường gồm các giai đoạn:

```mermaid
flowchart LR
    A["Định nghĩa flow + phiên bản"] --> B["Kiểm tra cấu hình và schema"]
    B --> C["Khởi động worker, tải reference data"]
    C --> D["Nhận bản ghi và xử lý"]
    D --> E["Cập nhật state / ghi kết quả"]
    E --> F["Checkpoint state và tiến độ"]
    F --> D
    F -. "khôi phục sau lỗi" .-> C
```

1. **Thiết kế:** định nghĩa các bước, hợp đồng nguồn/đích, schema, quy tắc join, nhóm, window và cách xử lý lỗi. Cấu hình cần được kiểm tra trước khi chạy.
2. **Khởi động:** nạp cấu hình theo phiên bản cụ thể và dữ liệu tham chiếu tương ứng; khởi tạo state rỗng hoặc khôi phục một snapshot tương thích.
3. **Xử lý:** dữ liệu đầu vào đến, tạo dữ liệu trung gian rồi đọc/cập nhật state; phát bản ghi đầu ra khi thỏa quy tắc.
4. **Ghi nhận tiến độ:** phối hợp checkpoint của state với vị trí đọc và hiệu ứng ghi đầu ra để phát lại không nhân đôi hoặc bỏ sót kết quả.
5. **Dừng hoặc chuyển phiên bản:** bảo đảm có điểm khôi phục thích hợp; không dùng state cũ với một định nghĩa khóa/window mới khi chưa có kế hoạch tương thích hoặc chuyển đổi.

**Ví dụ về lỗi:** worker cộng `E-5` vào tổng trong RAM nhưng bị dừng trước checkpoint. Nếu nguồn cho phép phát lại, worker đọc lại `E-5` và tái lập state từ snapshot cũ. Việc phát lại đúng hay sai phụ thuộc vào **cách snapshot, offset và nơi ghi kết quả được phối hợp**. Việc có một `Set` nhận diện trùng trong RAM không đủ để cam kết chính xác một lần (*exactly-once effects*).

## 6. Java 17: tách FlowConfig, dữ liệu bản ghi và RuntimeState

Ví dụ tiếp theo mô phỏng một worker xử lý sự kiện thanh toán theo **ngày và cửa sổ 5 phút của giờ Việt Nam**, rồi tổng hợp số tiền theo phân khúc khách. Cùng cấu hình có thể xử lý nhiều bản ghi. Dữ liệu tham chiếu khách hàng là một snapshot riêng có ID, còn state ghi nhận `eventId`, tổng theo nhóm, các bộ đếm và vị trí đã xử lý trong lần chạy.

Các giả định để minh họa:

- `eventId` duy nhất trong phạm vi nguồn; bản ghi gửi lại với cùng ID và nội dung đã chuẩn hóa là trùng hợp lệ, còn cùng ID nhưng nội dung khác bị cách ly.
- `amountVnd` là số VND nguyên không âm, `eventTime` có UTC offset, `status` thuộc `PAID` hoặc `CANCELLED`. Chỉ `PAID` đóng góp vào tổng.
- `segmentByCustomer` có tối đa một phân khúc cho mỗi `customerId`, được chốt trong phiên bản snapshot đã chọn. Không tìm thấy khách là lỗi cần cách ly.
- Cửa sổ là các khoảng **cố định 5 phút** tính từ mốc Unix epoch; ngày báo cáo lấy theo `Asia/Ho_Chi_Minh`. Mỗi sự kiện đủ điều kiện thuộc đúng một cửa sổ.
- Các offset tăng theo thứ tự nhận trong **một partition giả lập**. Code chỉ giữ state trong RAM; chưa thực hiện checkpoint hoặc khôi phục thật.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class FlowConfigDataStateDemo {
    // 1. CẤU HÌNH: cố định cho một phiên chạy, quản lý theo version.
    record FlowConfig(String flowId, int version, ZoneId reportZone,
                      Duration windowSize, String includedStatus,
                      String customerSnapshotId) {
        FlowConfig {
            Objects.requireNonNull(flowId);
            Objects.requireNonNull(reportZone);
            Objects.requireNonNull(windowSize);
            Objects.requireNonNull(includedStatus);
            Objects.requireNonNull(customerSnapshotId);
            if (flowId.isBlank() || customerSnapshotId.isBlank()
                    || version <= 0 || windowSize.isNegative()
                    || windowSize.isZero() || windowSize.toMillis() == 0) {
                throw new IllegalArgumentException("INVALID_FLOW_CONFIG");
            }
            if (!includedStatus.equals("PAID")) {
                throw new IllegalArgumentException("Ví dụ chỉ tính PAID");
            }
        }
    }

    // Reference data là dữ liệu join, không phải runtime state của phép tổng.
    record CustomerSnapshot(String id, Map<String, String> segmentByCustomer) {
        CustomerSnapshot {
            Objects.requireNonNull(id);
            segmentByCustomer = Map.copyOf(segmentByCustomer);
        }
    }

    // 2. DỮ LIỆU: mỗi lần nhận mang một offset và sự kiện riêng.
    record RawEvent(String eventId, String customerId, String amountVnd,
                    String status, String eventTime) {}
    record Envelope(long offset, RawEvent data) {}
    record OrderEvent(String id, String customerId, BigDecimal amountVnd,
                      String status, Instant eventTime) {}

    record GroupKey(LocalDate businessDay, Instant windowStart, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = businessDay.compareTo(other.businessDay);
            if (byDay != 0) return byDay;
            int byWindow = windowStart.compareTo(other.windowStart);
            return byWindow != 0 ? byWindow : segment.compareTo(other.segment);
        }
    }

    // 3. STATE: biến đổi theo lượt nhận; đây chưa phải state bền vững.
    static final class RuntimeState {
        final Map<String, OrderEvent> seenEvents = new HashMap<>();
        final Map<GroupKey, BigDecimal> runningTotals = new TreeMap<>();
        final List<String> rejected = new ArrayList<>();
        int received;
        int included;
        int excluded;
        int duplicates;
        long lastHandledOffset = -1;
    }

    static String required(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return text.trim();
    }

    static OrderEvent normalize(RawEvent raw) {
        String id = required(raw.eventId());
        String customerId = required(raw.customerId());
        String amount = required(raw.amountVnd());
        if (!amount.matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        String status = required(raw.status()).toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }
        Instant eventTime = OffsetDateTime.parse(
            required(raw.eventTime())).toInstant();
        return new OrderEvent(id, customerId, new BigDecimal(amount),
                              status, eventTime);
    }

    static Instant windowStart(Instant time, Duration windowSize) {
        long periodMillis = windowSize.toMillis();
        long startMillis = Math.floorDiv(time.toEpochMilli(), periodMillis)
                           * periodMillis;
        return Instant.ofEpochMilli(startMillis);
    }

    static void processOne(FlowConfig config, CustomerSnapshot customers,
                           RawEvent raw, RuntimeState state) {
        state.received++;
        OrderEvent event;
        try {
            event = normalize(raw);
        } catch (RuntimeException ex) {
            state.rejected.add(raw.eventId() + ": INVALID_INPUT");
            return;
        }

        OrderEvent prior = state.seenEvents.putIfAbsent(event.id(), event);
        if (prior != null) {
            if (prior.equals(event)) {
                state.duplicates++;
            } else {
                state.rejected.add(event.id() + ": CONFLICTING_EVENT_ID");
            }
            return;
        }
        if (!config.includedStatus().equals(event.status())) {
            state.excluded++;
            return;
        }
        String segment = customers.segmentByCustomer().get(event.customerId());
        if (segment == null) {
            state.rejected.add(event.id() + ": UNKNOWN_CUSTOMER");
            return;
        }

        GroupKey key = new GroupKey(
            event.eventTime().atZone(config.reportZone()).toLocalDate(),
            windowStart(event.eventTime(), config.windowSize()), segment);
        state.runningTotals.merge(key, event.amountVnd(), BigDecimal::add);
        state.included++;
    }

    public static void main(String[] args) {
        FlowConfig config = new FlowConfig(
            "paid-revenue", 3, ZoneId.of("Asia/Ho_Chi_Minh"),
            Duration.ofMinutes(5), "PAID", "customers-v7");
        CustomerSnapshot customers = new CustomerSnapshot("customers-v7",
            Map.of("C1", "VIP", "C2", "NEW"));
        if (!config.customerSnapshotId().equals(customers.id())) {
            throw new IllegalStateException("Sai phiên bản tham chiếu");
        }

        // Danh sách chỉ mô phỏng những lần nhận sự kiện liên tục.
        List<Envelope> deliveries = List.of(
            new Envelope(100, new RawEvent("E1", "C1", "100000", "PAID",
                "2026-11-28T10:01:00+07:00")),
            new Envelope(101, new RawEvent("E2", "C2", "60000", "paid",
                "2026-11-28T10:02:00+07:00")),
            new Envelope(102, new RawEvent("E3", "C1", "20000", "CANCELLED",
                "2026-11-28T10:03:00+07:00")),
            new Envelope(103, new RawEvent("E4", "C1", "40000", "PAID",
                "2026-11-28T10:07:00+07:00")),
            new Envelope(104, new RawEvent("E2", "C2", "60000", "paid",
                "2026-11-28T10:02:00+07:00")), // gửi lại
            new Envelope(105, new RawEvent("E5", "C9", "12000", "PAID",
                "2026-11-28T10:04:00+07:00")), // thiếu tham chiếu
            new Envelope(106, new RawEvent("E6", "C1", "-100", "PAID",
                "2026-11-28T10:08:00+07:00")), // số tiền lỗi
            new Envelope(107, new RawEvent("E4", "C1", "43000", "PAID",
                "2026-11-28T10:07:00+07:00"))  // ID trùng, payload khác
        );

        RuntimeState state = new RuntimeState();
        for (Envelope delivery : deliveries) {
            processOne(config, customers, delivery.data(), state);
            // Đây là tiến độ xử lý trong RAM, CHƯA phải offset đã commit.
            state.lastHandledOffset = delivery.offset();
        }

        DateTimeFormatter localTime = DateTimeFormatter.ofPattern("HH:mm")
            .withZone(config.reportZone());
        state.runningTotals.forEach((key, sum) ->
            System.out.printf("%s | %s | %s | %s VND%n",
                key.businessDay(), localTime.format(key.windowStart()),
                key.segment(), sum.toPlainString()));

        BigDecimal total = state.runningTotals.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        int rejected = state.rejected.size();
        if (state.received != state.included + state.excluded
                + state.duplicates + rejected) {
            throw new IllegalStateException("Đối soát số lần nhận sai");
        }
        System.out.printf("flowVersion=%d snapshot=%s%n",
            config.version(), config.customerSnapshotId());
        System.out.printf("received=%d included=%d excluded=%d "
                + "duplicates=%d rejected=%d lastOffset=%d total=%s%n",
            state.received, state.included, state.excluded, state.duplicates,
            rejected, state.lastHandledOffset, total.toPlainString());
    }
}
```

Kết quả dự kiến:

```text
2026-11-28 | 10:00 | NEW | 60000 VND
2026-11-28 | 10:00 | VIP | 100000 VND
2026-11-28 | 10:05 | VIP | 40000 VND
flowVersion=3 snapshot=customers-v7
received=8 included=3 excluded=1 duplicates=1 rejected=3 lastOffset=107 total=200000
```

Chương trình có ba ranh giới rõ ràng:

- **`FlowConfig`** mô tả luật tính: version, múi giờ, cửa sổ, status được tính và snapshot tham chiếu. Object này **không thay đổi theo mỗi sự kiện**.
- **`Envelope`/`RawEvent`/`OrderEvent`** là dữ liệu đầu vào và dữ liệu trung gian. Bản ghi `E4` mang số tiền 40.000 và thời điểm xảy ra 10:07, không phải một giá trị cấu hình.
- **`RuntimeState`** giữ `seenEvents`, `runningTotals`, số đếm và `lastHandledOffset`. Sau khi nhận bản ghi, các giá trị này **được cập nhật**, và sẽ mất nếu chương trình tắt mà không có cơ chế lưu lại.

Đối soát minh họa: **8 lượt nhận = 3 góp tổng + 1 loại theo nghiệp vụ + 1 gửi lại + 3 bị từ chối**; tổng ba nhóm = **200.000 VND**. `lastHandledOffset=107` chỉ là dấu vết trong bộ nhớ sau khi `processOne` trở về bình thường, **chưa phải checkpoint bền vững hoặc offset đã commit**. Trong hệ thống thật cần lưu tiến độ cùng state và phối hợp nơi ghi đầu ra; một exception không được bắt có thể xảy ra sau khi một phần state đã thay đổi.

**Giới hạn của ví dụ:** chỉ xử lý một danh sách hữu hạn giả lập dòng liên tục; không có consumer broker, watermark, state backend, sự kiện đến muộn, backpressure hoặc transaction thật. `RuntimeState` và `HashMap` không được thiết kế cho nhiều thread đồng thời; muốn phân tán cần bảo đảm cùng khóa đi đến đúng nơi và snapshot nhất quán. Code minh họa một dạng xử lý cộng dồn sự kiện `PAID`; nếu đơn hàng có revision thay đổi số tiền hoặc hoàn tiền, phải xây dựng quy tắc rút đóng góp cũ và tính lại phù hợp.

## 7. Mở rộng sang batch, streaming và xử lý phân tán

Các loại cấu hình, dữ liệu và state vẫn tồn tại ở cả ba mô hình nhưng có **đặc điểm vận hành khác nhau**:

| Mô hình | Cấu hình | Dữ liệu lúc chạy | Trạng thái lúc chạy |
| --- | --- | --- | --- |
| **Batch hữu hạn** | Nguồn snapshot, schema, các phép biến đổi, quy tắc nhóm, đích và phiên bản job | Các file/hàng thuộc một phạm vi đầu vào đã chốt | Bộ đếm và tổng đang tính, tập khóa chống trùng, các partition đã hoàn tất; có thể hủy sau job nếu đầu ra đã commit an toàn |
| **Streaming liên tục** | Chính sách event time, window, watermark, late event, state TTL, checkpoint, retry | Các sự kiện đến theo thời gian, bao gồm phát lại và đến sai thứ tự | Tổng cửa sổ, event IDs đã thấy, join buffer, watermark, timer, offset; cần giới hạn kích thước và khôi phục |
| **Xử lý phân tán** | Khóa phân vùng, parallelism, cách shuffle, chiến lược checkpoint và ghi sink | Các partition dữ liệu đi đến nhiều worker | State chia theo khóa/partition; tiến độ và snapshot phải phối hợp khi rebalance hoặc mất worker |

### 7.1. Batch: cùng flow, nhiều lần chạy

Một job tính doanh thu mỗi đêm có thể giữ **cùng cấu hình xử lý**, nhưng mỗi lần chạy đọc **snapshot đầu vào khác nhau**. Tập dữ liệu ngày 28/11 và ngày 29/11 là hai đầu vào, không phải hai định nghĩa flow. Để tái tính, nên lưu `flowVersion`, `inputSnapshotId`, `referenceSnapshotId`, thời gian chạy và checksum/offset đầu vào. Có thể dùng Collections/Stream API trong một JVM khi tập vừa RAM; dữ liệu lớn có thể chia phần hoặc phân tán mà không thay đổi hợp đồng đầu ra.

### 7.2. Streaming: cấu hình cố định, state phát triển liên tục

Trong streaming, cùng một cấu hình có thể chạy hàng tháng. `windowSize=5 phút` không đổi, nhưng state **mở rồi đóng hàng nghìn cửa sổ**, mỗi cửa sổ có khóa, tổng tạm và thời hạn giữ. Nếu sự kiện `eventTime=10:03` đến sau khi pipeline đã thấy một sự kiện `10:08`, luật xử lý phụ thuộc watermark và **chính sách late event**; không được suy ra mọi sự kiện đến sau đều thuộc cửa sổ mới.

Trạng thái chống trùng và join cũng phải có TTL/cách dọn dẹp. Nếu nguồn có thể phát lại dữ liệu trong 7 ngày mà state chống trùng chỉ giữ 10 phút, một sự kiện rất cũ có thể được cộng lại. Khi hệ thống bị quá tải, `maxInFlight` là **ngưỡng cấu hình**, nhưng queue depth, độ trễ và lag là **giá trị vận hành đang biến động** cần theo dõi để backpressure hoạt động đúng.

### 7.3. Phân tán: một định nghĩa, nhiều bản state theo partition

Cùng một `FlowConfig` có thể được triển khai trên nhiều worker. Không nên mỗi worker tự ý sửa luật lọc hoặc snapshot khách hàng của riêng mình. State lại được phân chia: worker A có thể giữ tổng cho nhóm `VIP`, worker B giữ tổng cho nhóm `NEW`. Khi thay đổi số worker hoặc partition, hệ thống phải di chuyển/khôi phục state tương ứng và tránh ghi trùng.

Các phép `map`/`filter` thường dễ chạy độc lập; `join` và `groupBy` cần **đưa những bản ghi liên quan về cùng khóa** hoặc thực hiện bước gộp cục bộ rồi gộp toàn cục. `parallelStream()` trong Java sử dụng song song trong một JVM và không tự cung cấp checkpoint phân tán, di chuyển state hoặc cơ chế giao dịch giữa nguồn và đích.

## 8. Thay đổi cấu hình khi pipeline đang chạy

Đây là tình huống dễ gây sai dữ liệu nhất: **không phải mọi thay đổi cấu hình đều có thể áp dụng trực tiếp lên state cũ**.

| Thay đổi | Ảnh hưởng đến dữ liệu/state | Cách xử lý nên cân nhắc |
| --- | --- | --- |
| Tăng `maxInFlight` từ 1000 lên 1500 | Chủ yếu ảnh hưởng tài nguyên, độ trễ và tải | Kiểm tra khả năng chịu tải; áp dụng theo cơ chế cấu hình của engine |
| Đổi `windowSize` từ 5 lên 10 phút | **Khóa nhóm và nội dung state tổng hợp thay đổi** | Tạo `flowVersion` mới, chuyển đổi state có kiểm chứng hoặc chạy lại từ dữ liệu gốc |
| Đổi múi giờ từ UTC sang `Asia/Ho_Chi_Minh` | Ngày/nhóm báo cáo có thể thay đổi | Tái tính các kỳ bị ảnh hưởng; cập nhật định nghĩa chỉ số |
| Đổi trạng thái được tính từ `PAID` sang thêm `REFUNDED` | Ý nghĩa doanh thu và cách cộng/trừ thay đổi | Định nghĩa lại hợp đồng nghiệp vụ, version metric, đối soát dữ liệu lịch sử |
| Đổi snapshot phân khúc khách | Kết quả join của các bản ghi cũ có thể khác | Chốt snapshot theo phiên chạy hoặc dùng temporal join; xác định có cần backfill |
| Đổi khóa chống trùng | State `seenIds` cũ không còn tương thích | Chuyển đổi có kiểm tra hoặc khởi động phiên bản mới với kế hoạch replay |
| Tăng số worker | State theo khóa có thể phải phân phối lại | Dùng cơ chế rebalance/checkpoint của engine, bảo vệ hiệu ứng ghi đích |

### 8.1. Quy tắc thay đổi cấu hình an toàn

1. **Gắn phiên bản:** lưu `flowId`, `flowVersion`, schema version, metric version và phiên bản dữ liệu tham chiếu ở đầu ra hoặc metadata điều hành.
2. **Phân loại thay đổi:** thay đổi thuần tài nguyên, thay đổi tương thích state, hay thay đổi ý nghĩa đầu ra. Mỗi loại cần cách áp dụng khác nhau.
3. **Kiểm tra tương thích:** state của khóa/window cũ có còn đọc được và mang đúng nghĩa với cấu hình mới không? Nếu không, lập kế hoạch migration hoặc backfill.
4. **Có điểm khôi phục:** chỉ cutover khi đã chốt nguồn, state và sink theo cơ chế engine; tránh hai phiên bản cùng ghi một khóa đầu ra mà không có quy tắc hòa giải.
5. **Đối soát trước và sau:** cùng một tập đầu vào, quy tắc nào dự kiến giữ kết quả và quy tắc nào cố ý đổi kết quả phải được ghi rõ.

Một giá trị cấu hình đọc từ hệ quản lý cấu hình có thể được **thay đổi lúc chạy**, nhưng sự thay đổi đó vẫn là **một sự kiện quản trị cấu hình cần kiểm soát**, không tự trở thành “state nghiệp vụ”. Nếu engine hỗ trợ cập nhật nóng (*hot reload*), phải xác định rõ tác động tới những bản ghi đang chờ và state được tạo theo phiên bản trước.

## 9. Các ranh giới trách nhiệm trong thiết kế code Java

Có thể tổ chức mã theo hướng:

```text
FlowDefinition / FlowConfig (bất biến, có phiên bản)
    ├── source/sink, schema và thứ tự bước
    ├── rules: chuẩn hóa, lọc, join, group, aggregate
    └── timing/limits: zone, window, retry, backpressure

RawEvent -> ParsedEvent -> EnrichedEvent -> Result (dữ liệu)

RuntimeState (thay đổi, có thể checkpoint)
    ├── dedup IDs, window totals, join buffers
    └── timers, watermark, progress/offset

ExecutionContext (kết nối các thành phần lúc chạy)
    ├── phiên bản FlowConfig được chọn
    ├── snapshot/reference data tương ứng
    ├── state backend và checkpoint coordination
    └── metrics/logs và kết nối source/sink
```

`ExecutionContext` là **đối tượng tập hợp phụ thuộc** cho một phiên chạy; nó có thể chứa tham chiếu đến config, state và connection nhưng không có nghĩa bản thân mọi trường trong đó đều thuộc cùng loại. Không cần tạo một lớp tên `ExecutionContext` trong mọi dự án: điều quan trọng là tách trách nhiệm và hạn chế sửa đổi nhầm.

Một số quy tắc triển khai hữu ích:

- Tránh để giá trị `windowSize`, `reportZone` hoặc `includedStatus` là biến toàn cục có thể bị sửa tùy ý trong lúc các bản ghi đang xử lý; ưu tiên config bất biến theo phiên bản.
- Tránh để phép `map()` vừa sửa state toàn cục, vừa gọi API không idempotent và vừa tạo dữ liệu đầu ra nếu không có hợp đồng rõ ràng. Phép chuyển đổi thuần dữ liệu dễ kiểm thử hơn.
- Không dùng `static HashMap` như state của một phiên chạy nếu có thể có nhiều flow/tenant cùng chạy trong JVM; state cần phạm vi sở hữu và vòng đời xác định.
- Không copy bảng tra cứu lớn vào YAML như cấu hình. Tách **địa chỉ/phiên bản** tham chiếu khỏi **nội dung dữ liệu** và xác định chính sách đồng bộ snapshot.
- Không coi số `lastProcessedOffset` trong RAM là offset đã an toàn; tách khái niệm **đã xử lý tạm thời**, **đã checkpoint**, **đã commit nguồn** và **đã ghi sink**.

## 10. Kiểm chứng cấu hình, dữ liệu và state

Mỗi nhóm có các tiêu chí đúng khác nhau:

| Phạm vi kiểm tra | Ví dụ kiểm chứng |
| --- | --- |
| **Cấu hình** | `windowSize > 0`, zone hợp lệ, các bước có thứ tự đúng, nguồn và đích tồn tại, key nhóm khớp schema, snapshot tham chiếu sẵn sàng, version không rỗng |
| **Dữ liệu** | Schema đúng phiên bản, `amountVnd` parse được và không âm, `eventTime` có offset, `eventId` có phạm vi duy nhất, join tìm thấy tham chiếu hoặc ghi lỗi có lý do |
| **State** | Không cộng lại sự kiện trùng, tổng nhóm đúng, watermark tiến theo chính sách, TTL được thực thi, khôi phục checkpoint không làm thay đổi hiệu ứng cuối |
| **Quan hệ giữa ba nhóm** | Một kết quả cho biết đã dùng flow version/snapshot nào, lấy từ khoảng offset nào, và sau replay có thể tái tạo được theo cùng hợp đồng |

### 10.1. Bất biến số lượng và tổng tiền

Với hợp đồng của ví dụ Java và **cùng một tập lượt nhận**, một phép đối soát là:

```text
received = included + excludedByRule + duplicateDelivery + rejected
sum(windowTotals) = sum(amountVnd của những sự kiện included)
```

Phép đối soát đầu chỉ đúng khi các nhóm **loại trừ nhau và bao phủ tất cả lượt nhận**. Nếu có nhánh `pending` chờ join, phải thêm nhóm pending hoặc xác định thời điểm nào bản ghi được coi là hoàn tất. Với streaming, các số đếm phải có cùng ranh giới offset/checkpoint trước khi so sánh; việc so hai bản snapshot ở hai thời điểm khác nhau có thể tạo ra sai lệch giả.

Ví dụ Java có `received=8`, `included=3`, `excluded=1`, `duplicates=1`, `rejected=3`; `8 = 3 + 1 + 1 + 3`. Tổng `60000 + 100000 + 40000 = 200000 VND`, khớp tổng ba khóa nhóm. Khi tổng tiền dùng `BigDecimal`, nếu có khác biệt scale hợp lệ thì nên so giá trị bằng `compareTo(...) == 0` thay vì dựa trên `equals()`.

### 10.2. Các tình huống cần kiểm thử

| Tình huống | Phát hiện điều gì? |
| --- | --- |
| Cùng dữ liệu và **cùng cấu hình phiên bản** chạy lại | Kết quả nghiệp vụ lặp lại được trong điều kiện đầu vào/snapshot tương đương |
| Đổi `windowSize=5 phút` thành `10 phút` | Khóa nhóm và số nhóm có thể thay đổi; state cũ phải được xử lý tương thích |
| Sự kiện ở đúng biên `10:05` | Với cửa sổ `[10:00,10:05)` và `[10:05,10:10)`, vào cửa sổ sau |
| Sự kiện 10:03 đến sau sự kiện 10:08 | Dùng event time, xử lý late event đúng chính sách |
| Cùng `eventId`, payload khác | Cách ly xung đột, không âm thầm coi là gửi lại bình thường |
| Một `customerId` có hai hàng snapshot | Cảnh báo sai cardinality join, tránh nhân đôi doanh thu |
| Worker lỗi sau ghi sink nhưng trước commit offset | Khôi phục không mất hoặc cộng lại hiệu ứng ngoài hợp đồng |
| Buffer đầy/lag tăng | Backpressure theo giới hạn, state không tăng vô hạn |
| Thay snapshot khách giữa một lô chưa xong | Phát hiện tính không nhất quán và cố định version theo cam kết |
| Scale từ 2 sang 4 worker | State phân vùng được di chuyển/khôi phục đúng khóa và không nhân đôi đầu ra |

## 11. Tình huống thực hành

**Tình huống A — Đọc trạng thái hệ thống.** Một dashboard vận hành hiển thị:

```text
flowVersion       = 8
windowSize        = PT5M
allowedLateness   = PT10M
currentWatermark  = 2026-11-28T03:17:00Z
activeWindowCount = 43
queueDepth        = 850
maxInFlight       = 1000
lastCheckpoint    = cp-317
```

Hãy phân loại từng dòng thành cấu hình, state cần khôi phục hoặc thông số quan sát lúc chạy. Giải thích vì sao đổi `windowSize` khác với tăng `queueDepth`, và giá trị `lastCheckpoint` có phải cấu hình checkpoint hay không.

**Tình huống B — Dữ liệu tham chiếu.** Flow ghi `segmentSnapshot=customers-v7`. Trong snapshot có dòng `C1 → VIP`, sau đó bảng nghiệp vụ chuyển `C1 → NEW`. Nếu pipeline đang chạy dùng `customers-v7` để tái tính lịch sử, nó có nên tự chuyển sang dữ liệu mới không? Nếu yêu cầu nghiệp vụ đổi sang phân khúc hiện tại, cần thay hợp đồng và version đầu ra như thế nào?

**Tình huống C — Worker khởi động lại.** Worker đã xử lý `E1` và `E2`, trong RAM có `seenIds={E1,E2}` và tổng 300.000 VND. State snapshot gần nhất mới có `E1`. Sau lỗi, nguồn gửi lại `E2`. Hãy xác định dữ liệu nào được phát lại, state nào cần khôi phục và điều kiện gì phải giữ để không cộng trùng hoặc mất 200.000 VND đã ghi ở sink.

**Tình huống D — Tách code.** Một lớp Java duy nhất có các field mutable `windowSize`, `currentTotal`, `lastOffset`, `customerMap`, `currentEvent` và `retryCount`. Hãy đề xuất cách tách thành cấu hình, dữ liệu, dữ liệu tham chiếu, trạng thái nghiệp vụ, trạng thái tiến độ và metric vận hành. Trường nào cần gắn phiên bản? Trường nào được checkpoint? Trường nào phải được xử lý riêng khi đổi cấu hình?

**Gợi ý tự đối chiếu:** A có `flowVersion`, `windowSize`, `allowedLateness`, `maxInFlight` thuộc cấu hình; `currentWatermark` và `lastCheckpoint` thuộc tiến độ, `activeWindowCount`/`queueDepth` là quan sát runtime. B phải nêu rõ phiên bản snapshot và chính sách join. C phải phối hợp checkpoint, replay, dedup và sink idempotent. D cần tránh để cấu hình thay đổi theo từng bản ghi hay state của mọi flow dùng chung một biến toàn cục.

### Ghi nhớ

**Cấu hình luồng** mô tả *các bước, quy tắc, thời gian và giới hạn*; nên được kiểm tra và quản lý phiên bản. **Dữ liệu lúc chạy** là *bản ghi đi qua các bước*, gồm dữ liệu gốc, dữ liệu trung gian, dữ liệu tham chiếu và kết quả được phát ra. **Trạng thái lúc chạy** là *bộ nhớ logic của tiến trình xử lý* như dedup, tổng cửa sổ, join buffer, watermark và tiến độ; cần quản lý vòng đời và khôi phục an toàn.

Phân biệt ba nhóm giúp thiết kế đúng cả pipeline Java đơn giản lẫn batch, streaming hoặc xử lý phân tán. Cùng một cấu hình có thể xử lý nhiều dữ liệu khác nhau, còn state thay đổi theo dữ liệu; mọi thay đổi cấu hình làm đổi khóa nhóm, định nghĩa chỉ số hoặc ý nghĩa state cần được kiểm soát và đối soát trước khi áp dụng.
