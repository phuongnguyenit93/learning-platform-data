# Tương thích trạng thái khi thay đổi cấu trúc hoặc thuật toán

> **Trạng thái xử lý · DATA_PROCESSING** — Một pipeline dữ liệu hiếm khi giữ nguyên mã nguồn mãi mãi. Hôm nay hệ thống tính doanh thu theo trạng thái `PAID`; ngày mai cần hỗ trợ hoàn tiền, thêm thuộc tính mới, đổi khóa nhóm hoặc thay cách tính cửa sổ. Trong khi đó, pipeline batch và streaming có thể đã lưu **trạng thái xử lý** (*processing state*) từ những lần chạy trước. **Không phải trạng thái cũ nào cũng đọc được bằng chương trình mới, và đọc được cũng chưa chắc tính đúng.** Bài học này hướng dẫn phân tích khả năng tương thích, chọn cách chuyển đổi hoặc tái tính, bảo toàn idempotency và đối soát kết quả khi nâng cấp thuật toán xử lý dữ liệu.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **tương thích định dạng/serialization**, **tương thích cấu trúc schema**, **tương thích ngữ nghĩa** và **tương thích vận hành/khôi phục** của state.
2. Xác định phạm vi ảnh hưởng khi sửa kiểu trường, thêm bộ tích lũy, đổi khóa nhóm, đổi cách chuẩn hóa, đổi thuật toán dedup, tính lại trung bình hoặc thay cửa sổ thời gian.
3. Giải thích khi nào có thể **chuyển state V1 sang V2**, khi nào phải **tính lại từ sự kiện/bản ghi gốc** và khi nào không còn đủ dữ liệu để khôi phục kết quả chính xác.
4. Thiết kế Java 17 với state có phiên bản, hàm chuyển trạng thái và hàm migration có điều kiện, dùng Collections/Stream API để đối soát với kết quả tính lại.
5. Lập kế hoạch nâng cấp pipeline batch, streaming hoặc phân tán có snapshot, checkpoint/savepoint, mapping khóa, state TTL, watermark, replay và sink idempotent.
6. Đặt ra các phép kiểm chứng trước khi cutover và tiêu chí rollback rõ ràng, tránh ghi đè state không thể khôi phục.

## 2. Trạng thái xử lý là gì?

Trong một pipeline **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp**, state là những thông tin hệ thống cần nhớ **giữa các bản ghi hoặc giữa các lần xử lý** để tiếp tục tính toán đúng.

Ví dụ:

- **State gom nhóm:** tổng tiền, số đơn, số lượng và số bản ghi hợp lệ theo `(businessDate, region)`.
- **State khử trùng:** tập `eventId` đã xử lý hoặc map `eventId → fingerprint` để phát hiện bản gửi lại/xung đột.
- **State cửa sổ:** bộ tích lũy của từng khoảng thời gian, mốc đóng cửa sổ, timer và trạng thái sự kiện đến muộn.
- **State join:** những bản ghi ở hai phía còn chờ match, snapshot tham chiếu hoặc phiên bản có hiệu lực.
- **State chọn cực trị:** bản ghi nhỏ/lớn nhất; nếu hỗ trợ hủy hoặc cập nhật có thể cần thêm các ứng viên còn lại.
- **State vận hành:** tiến độ nguồn/offset, checkpoint metadata, phiên bản kết quả và thông tin giao dịch ghi sink.

Không phải mọi thứ đều là một loại state. Một `HashMap` cục bộ khi chạy một lần Java Stream khác với **keyed state bền vững** của một streaming engine; state nghiệp vụ cũng khác state dành riêng cho khôi phục tiến độ đọc. Khi nâng cấp phải biết **chính xác thành phần nào được lưu, tại đâu, dưới định dạng nào và được khôi phục bằng cơ chế nào**.

### 2.1. Mô hình chuyển trạng thái

Có thể diễn đạt logic như một hàm:

\[
(S_{t+1}, O_t)=F_v(S_t,E_t,C_v)
\]

Trong đó:

- \(S_t\): trạng thái trước khi xử lý một bản ghi/sự kiện;
- \(E_t\): bản ghi/sự kiện và metadata cần thiết;
- \(C_v\): hợp đồng dữ liệu, cấu hình và phiên bản quy tắc xử lý;
- \(F_v\): thuật toán đang chạy ở phiên bản `v`;
- \(S_{t+1}\): trạng thái sau cập nhật;
- \(O_t\): kết quả cần xuất, thay đổi hoặc thông tin lỗi.

Khi nâng cấp từ `F1` lên `F2`, bài toán không đơn giản là “đọc object V1 bằng class V2”. Ta phải bảo đảm trạng thái mới **mang đủ thông tin để áp dụng `F2` một cách đúng nghĩa**.

### 2.2. State không phải lịch sử đầy đủ

Ví dụ state `(count=2, sum=300)` có thể đến từ hai giao dịch `[100, 200]` hoặc `[150, 150]`. Từ `(count, sum)` không thể suy ra hai giao dịch gốc.

Nếu thuật toán mới cần **median**, phát hiện giao dịch hoàn tiền theo `orderId`, hoặc gán lại khu vực theo thời điểm xảy ra giao dịch, chỉ có `count/sum` thường **không đủ**. Khi ấy cần dữ liệu chi tiết được lưu, changelog/sự kiện gốc hoặc một chiến lược tái dựng có chứng cứ.

**Kết luận cơ bản:** khả năng *đọc state* không đồng nghĩa với khả năng *khôi phục thông tin đã mất*.

## 3. Bốn lớp tương thích phải kiểm tra

| Lớp | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **1. Serialization/byte** | Chương trình mới có đọc đúng byte của checkpoint/state cũ không? | Serializer đổi layout, class name, schema registry, mã hóa |
| **2. Cấu trúc/schema** | Trường cũ có ánh xạ sang trường mới với kiểu và giá trị hợp lệ không? | Thêm `refundedVnd`; đổi `int` sang `long`; đổi tên `total` |
| **3. Ngữ nghĩa/thuật toán** | State cũ có đủ thông tin cho định nghĩa kết quả mới không? | Đổi `gross` thành `net`; đổi khóa ngày UTC sang ngày Việt Nam |
| **4. Vận hành/khôi phục** | State, offset, topology, sink và phiên bản worker có phục hồi nhất quán không? | Đổi operator ID, key partition, TTL, checkpoint, giao thức commit |

Một thay đổi chỉ được coi là **an toàn** khi đáp ứng các lớp liên quan.

Ví dụ thêm trường vào Java `record`:

```java
record StateV1(long count, BigDecimal grossVnd) {}
record StateV2(long count, BigDecimal grossVnd,
               BigDecimal refundedVnd) {}
```

Ở mức **Java code**, việc viết constructor nhận thêm tham số là dễ. Nhưng nếu bytes được lưu bằng serializer yêu cầu thứ tự/trường chính xác, reader V2 **có thể không đọc được** snapshot V1. Dù reader có default `refundedVnd=0`, điều đó chỉ **đúng ngữ nghĩa** nếu chắc chắn dữ liệu trước nâng cấp chưa có khoản hoàn tiền cần tính. Nếu từng có hoàn tiền nhưng thuật toán V1 bỏ qua, gán 0 làm báo cáo net sai.

### Một thuật ngữ dễ nhầm: “backward compatible”

Trong hệ thống dữ liệu, cần nói rõ **ai đọc ai**:

- **Reader mới đọc dữ liệu/state cũ:** thường gọi là một dạng backward compatibility.
- **Reader cũ đọc dữ liệu/state mới:** thường gọi là một dạng forward compatibility.

Cách một hệ thống định nghĩa và kiểm tra tương thích còn phụ thuộc định dạng Avro/Protobuf/JSON/serializer riêng, quy tắc default, field tag, schema ID và khả năng resolver. **Không được suy rằng một serializer state của engine sẽ tự động tương thích chỉ vì một API schema khác có hỗ trợ default**.

## 4. Những thay đổi thường gặp và cách đánh giá

| Thay đổi | Có thể chuyển trực tiếp? | Điều kiện hoặc lý do |
|---|---|---|
| Thêm trường có default | **Có điều kiện** | Default phải có ý nghĩa đúng cho **toàn bộ lịch sử**; serializer/reader phải hỗ trợ |
| Đổi tên trường | **Có điều kiện** | Cần ánh xạ tên/tag và giữ nguyên nghĩa; không tự đọc được nếu định dạng dùng tên cũ |
| `int` → `long` | **Có điều kiện** | Không mất giá trị, nhưng cần migration/serializer hỗ trợ và kiểm tra overflow ở thuật toán mới |
| `long` cent → `BigDecimal` VND | **Có điều kiện** | Đơn vị, scale, miền giá trị xác định; chuyển đúng, không làm tròn |
| `BigDecimal` → `double` | **Rủi ro** | Có thể mất độ chính xác thập phân; không dùng ngầm cho tiền |
| Thêm tổng hoàn tiền `refundSum` | **Có điều kiện** | Mặc định 0 chỉ đúng khi trước đó không có refund cần tính hoặc đã được đối soát |
| Chỉ đổi tên biến/hàm không đổi định dạng và ngữ nghĩa | **Thường không cần đổi dữ liệu** | Vẫn phải kiểm tra mapping operator và cơ chế khôi phục |
| `COUNT` → `COUNT(DISTINCT orderId)` | **Thường không** | `count` cũ không lưu tập `orderId` nên không suy ra số phân biệt |
| `AVG` → trung bình có trọng số | **Thường không** | `sum/count` không cho biết tổng trọng số và `sum(value*weight)` |
| `SUM/COUNT` → median/percentile chính xác | **Thường không** | State cũ không có phân phối dữ liệu hoặc cấu trúc đủ chi tiết |
| Thay khóa `region` thành `(region, channel)` | **Thường không** | Tổng vùng không thể chia lại theo kênh nếu trước đó đã bỏ `channel` |
| Đổi nhóm ngày UTC → ngày theo `ZoneId` | **Thường không** | Một tổng theo ngày UTC có thể phải tách sang hai ngày địa phương |
| `eventId` → `(orderId,version)` để dedup | **Có điều kiện rất chặt** | Phải có ánh xạ lịch sử, version, xử lý xung đột và retention; `Set<eventId>` không đủ |
| Đổi cửa sổ 5 phút → 15 phút | **Có điều kiện** | Có thể gộp các cửa sổ 5 phút không chồng lấp **nếu** cùng anchor, phạm vi, late-event policy và state đủ; không áp dụng tổng quát cho sliding/session |
| Thay TTL từ 7 ngày → 1 ngày | **Rủi ro ngữ nghĩa** | Có thể mất khả năng dedup/replay hoặc join với dữ liệu đến muộn |
| Thay cấu trúc job/topology/operator ID | **Phụ thuộc engine** | Cần kiểm tra quy tắc mapping state/savepoint/checkpoint của engine và các connector |

**Quy tắc ra quyết định:** một phép migration chỉ được coi là đúng khi có thể chỉ ra **đầu vào cũ, quy tắc ánh xạ, bất biến được giữ và thông tin nào không thể phục hồi**. Một parser không báo lỗi không phải bằng chứng rằng kết quả nghiệp vụ đúng.

## 5. Ví dụ khó: đổi khóa nhóm từ ngày UTC sang ngày kinh doanh

Giả sử V1 nhóm đơn theo `LocalDate` lấy từ UTC, còn V2 yêu cầu ngày theo `Asia/Ho_Chi_Minh`.

Hai sự kiện:

| eventId | occurredAt (UTC) | Ngày UTC | Ngày tại Việt Nam | Amount |
|---|---|---|---|---:|
| E01 | 2026-11-01T16:50:00Z | 2026-11-01 | 2026-11-01 | 100000 |
| E02 | 2026-11-01T17:10:00Z | 2026-11-01 | 2026-11-02 | 200000 |

State V1:

```text
key=(2026-11-01 UTC, Bắc)
sum=300000
count=2
```

State V2 đúng phải là:

```text
key=(2026-11-01 Asia/Ho_Chi_Minh, Bắc)
sum=100000
count=1

key=(2026-11-02 Asia/Ho_Chi_Minh, Bắc)
sum=200000
count=1
```

Từ **một tổng `300000` và count `2`**, ta **không biết** phần nào xảy ra trước hay sau 17:00Z. Không thể “đổi tên khóa” `2026-11-01` rồi coi migration xong.

Nếu state cũ còn lưu **từng sự kiện với `Instant`**, có thể phân nhóm lại từ chi tiết. Nếu không, cần **đọc lại raw/event log** đúng phạm vi và phiên bản. Nếu lịch sử đã hết retention thì cần thừa nhận **không thể tái dựng chính xác** hoặc xác định ngày cutover với quy tắc báo cáo chuyển tiếp được nghiệp vụ chấp nhận.

### Một thay đổi nhỏ có thể thành thay đổi nghĩa

Ngay cả khi code chỉ sửa:

```java
// V1: ngày UTC
LocalDate dayV1 = event.occurredAt()
    .atZone(ZoneOffset.UTC).toLocalDate();

// V2: ngày kinh doanh Việt Nam
LocalDate dayV2 = event.occurredAt()
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
```

thì **các key trong state đã đổi nghĩa**. State chứa số tiền có thể không đổi kiểu, serializer có thể không đổi byte, nhưng **báo cáo sai** nếu chỉ khôi phục nguyên state cũ dưới key cũ.

## 6. Phân biệt các chiến lược nâng cấp state

```mermaid
flowchart TB
    A["Thay schema hoặc thuật toán"] --> B{"State V1 đủ thông tin<br/>cho nghĩa của V2?"}
    B -->|"Có"| C{"Reader V2 có đọc<br/>được định dạng V1?"}
    C -->|"Có, đã kiểm chứng"| D["Khôi phục/migrate có kiểm soát"]
    C -->|"Không"| E["Chuyển định dạng state<br/>hoặc công cụ migration"]
    B -->|"Không"| F{"Còn raw/event log đầy đủ<br/>và đúng phiên bản?"}
    F -->|"Có"| G["Rebuild/replay bằng V2<br/>và đối soát"]
    F -->|"Không"| H["Không khôi phục chính xác<br/>cần phương án nghiệp vụ"]
    D --> I["So kết quả + canary/shadow"]
    E --> I
    G --> I
    I --> J["Cutover với sink/offset<br/>nhất quán"]
```

### 6.1. Giữ state, chỉ nâng cấp code

Phù hợp khi thuật toán và schema của state **không đổi** hoặc thay đổi tương thích đã được engine xác nhận.

Ví dụ đổi cách trình bày log hoặc thay cách viết một phép `filter` nhưng kết quả nghiệp vụ, khóa, serializer, TTL, snapshot và mapping operator không thay đổi.

Dù có vẻ đơn giản, vẫn cần:

- So sánh kết quả trên cùng snapshot/sự kiện kiểm thử.
- Xác nhận reader state và operator identifiers.
- Kiểm tra rằng không có thay đổi vô ý về việc chuẩn hóa key, xử lý `null` hoặc thứ tự sự kiện.

### 6.2. Migration trực tiếp V1 → V2

Phù hợp khi có **ánh xạ xác định** giữa state cũ và state mới. Ví dụ từ `totalCents: long` sang `totalVnd: BigDecimal` với quy ước `100 cent = 1 đơn vị tiền`, hoặc thêm bộ đếm luôn bằng 0 trong lịch sử theo hợp đồng đã xác minh.

Migration cần:

1. Đọc bằng **đúng reader của V1**.
2. Xác thực schema ID/contract version, miền giá trị và các ràng buộc.
3. Chuyển sang V2 bằng hàm rõ ràng, kiểm tra overflow và đơn vị.
4. Ghi dưới **serializer của V2** và lưu nguồn/phiên bản của snapshot.
5. Chạy đối soát trên ví dụ ranh giới và dữ liệu thật đã được phép kiểm thử.

Không tự sửa byte checkpoint bằng cách thay class name; format state có thể chứa metadata serializer, partition, timer, checksum hoặc backend-specific structures.

### 6.3. Tính lại từ nguồn (*rebuild/replay*)

Phù hợp khi thuật toán mới cần thông tin mà state cũ đã bỏ, ví dụ đổi từ `SUM` sang `COUNT DISTINCT`, đổi key theo múi giờ hoặc tính lại lịch sử hoàn tiền.

Cần đảm bảo:

- Raw/event log đủ **phạm vi thời gian và độ chi tiết**, chưa bị cắt bởi retention.
- Quy tắc parse, ID, order/version, timezone, bảng tham chiếu và hợp đồng dữ liệu có thể tái dựng.
- Sự kiện lặp, thay đổi/hủy, bản đến muộn được xử lý theo đúng V2.
- Việc ghi lại kết quả không ghi đúp lên sink đang phục vụ người dùng.
- Có thể đối soát chênh lệch **được dự kiến vì thuật toán thay đổi** và chênh lệch bất thường.

Replay không phải “bấm chạy lại” nếu nguồn hoặc tham chiếu đã thay đổi. Muốn tái lập chính xác phải biết **snapshot/version** và các ngoại lệ được cho phép.

### 6.4. Chạy song song (*shadow/dual-run*)

Cho V1 và V2 xử lý **cùng dữ liệu nguồn** trong giai đoạn thử nghiệm, nhưng V2 ghi sang sink/cơ sở dữ liệu **riêng** hoặc namespace chưa công bố.

So sánh theo khóa và phiên bản:

- Input count, invalid, duplicate, unmatched.
- Số nhóm, số dòng kết quả và tổng tiền.
- Kết quả kỳ vọng đổi (ví dụ `gross` vs `net`) theo công thức đối soát.
- Lag, watermark, state size, checkpoint duration và chi phí tài nguyên.

**Không ghi cùng lúc hai luồng báo cáo không được phân biệt vào một sink chính thức.** Nếu có dual-write, cần khóa kết quả, version và cơ chế phân quyền công bố rõ ràng.

## 7. Java 17: chuyển state doanh thu V1 sang V2 khi thêm hoàn tiền

Ví dụ có chủ ý chọn một thay đổi **có thể migration** trong điều kiện đã xác minh:

- **V1** chỉ có sự kiện `PAID`, lưu `paidCount`, `grossVnd` và dấu vết các `eventId` đã xử lý.
- **V2** thêm `refundedVnd` và tính `netVnd = grossVnd - refundedVnd`. Mỗi sự kiện hoàn tiền `REFUND` là một bút toán riêng với số tiền dương; không thay thế/ghi đè một `PAID`.
- **Điều kiện quyết định:** trong toàn bộ thời gian trước nâng cấp **không có sự kiện hoàn tiền nào cần tính**. Khi đó `refundedVnd=0` có thể khởi tạo hợp lệ.
- **Phạm vi demo:** một nhóm báo cáo đã cố định, ví dụ `(2026-11-01, Bắc)`; khóa nhóm, vùng thời gian, đơn vị VND và cách fingerprint sự kiện **không thay đổi**. Khi dùng nhiều nhóm, thực hiện migration riêng cho từng keyed state với cùng các điều kiện.

Nếu có hoàn tiền xảy ra trước nâng cấp nhưng V1 chưa xử lý, **không được** gán `refundedVnd=0` rồi tuyên bố đã chuyển đúng. Phải backfill/replay những sự kiện hoàn tiền đó hoặc chọn chiến lược khác.

### 7.1. Sự khác nhau giữa “kiểu state” và “chính sách”

| Thành phần | V1 | V2 | Cần kiểm tra |
|---|---|---|---|
| Số sự kiện thanh toán | `paidCount` | `paidCount` | Cùng định nghĩa đếm `PAID` |
| Tổng thanh toán | `grossVnd` | `grossVnd` | VND, dữ liệu hợp lệ và chống trùng nhất quán |
| Hoàn tiền | Không lưu | `refundedVnd` | Có thể mặc định 0 **chỉ nếu lịch sử hợp lệ không có refund** |
| Chống trùng | `eventId → fingerprint` | Giữ cùng quy tắc | Không nhận lại sự kiện cũ sau cutover |
| Số tiền ròng | Chưa có | `grossVnd - refundedVnd` | Bút toán hoàn tiền có ngữ nghĩa rõ |
| Key, zone, window | Đã cố định | Giữ nguyên | Nếu đổi key/zone, demo migration không đủ |

Fingerprint trong ví dụ là một chuỗi canonical minh họa, **không phải hàm băm mật mã**. Trong ứng dụng thực tế, chuẩn hóa, phiên bản của thuật toán fingerprint và khóa unique phải được lưu/kiểm soát.

### 7.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.util.*;

public class StateCompatibilityDemo {
    enum Kind { PAID, REFUND }

    // Mỗi Event thuộc cùng một nhóm (day, region) trong demo.
    record Event(String eventId, String orderId, Kind kind,
                 BigDecimal amountVnd) {
        Event {
            eventId = normalizeId(eventId);
            orderId = normalizeId(orderId);
            Objects.requireNonNull(kind, "kind");
            Objects.requireNonNull(amountVnd, "amountVnd");
            if (amountVnd.signum() <= 0
                    || amountVnd.stripTrailingZeros().scale() > 0) {
                throw new IllegalArgumentException("INVALID_AMOUNT_VND");
            }
        }
    }

    record StateV1(long paidCount, BigDecimal grossVnd,
                   Map<String, String> fingerprintByEventId) {
        StateV1 {
            Objects.requireNonNull(grossVnd);
            fingerprintByEventId = Map.copyOf(fingerprintByEventId);
        }

        static StateV1 empty() {
            return new StateV1(0L, BigDecimal.ZERO, Map.of());
        }
    }

    record StateV2(long paidCount, BigDecimal grossVnd,
                   BigDecimal refundedVnd,
                   Map<String, String> fingerprintByEventId) {
        StateV2 {
            Objects.requireNonNull(grossVnd);
            Objects.requireNonNull(refundedVnd);
            fingerprintByEventId = Map.copyOf(fingerprintByEventId);
        }

        static StateV2 empty() {
            return new StateV2(
                0L, BigDecimal.ZERO, BigDecimal.ZERO, Map.of());
        }

        BigDecimal netVnd() {
            return grossVnd.subtract(refundedVnd);
        }
    }

    static String normalizeId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_ID");
        }
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static String fingerprint(Event event) {
        return event.orderId() + "|" + event.kind().name()
            + "|" + event.amountVnd()
                .stripTrailingZeros().toPlainString();
    }

    static void checkExisting(
        Map<String, String> seen, Event event
    ) {
        String old = seen.get(event.eventId());
        if (old != null && !old.equals(fingerprint(event))) {
            throw new IllegalStateException(
                "CONFLICTING_EVENT_ID: " + event.eventId());
        }
    }

    // V1 chỉ hiểu PAID. Trả state mới, không sửa state caller đang giữ.
    static StateV1 applyV1(StateV1 state, Event event) {
        if (event.kind() != Kind.PAID) {
            throw new IllegalArgumentException(
                "V1_ONLY_SUPPORTS_PAID");
        }
        checkExisting(state.fingerprintByEventId(), event);

        if (state.fingerprintByEventId()
                .containsKey(event.eventId())) {
            return state; // gửi lại y hệt, không cộng hai lần
        }

        Map<String, String> seen =
            new HashMap<>(state.fingerprintByEventId());
        seen.put(event.eventId(), fingerprint(event));

        return new StateV1(
            Math.addExact(state.paidCount(), 1L),
            state.grossVnd().add(event.amountVnd()),
            seen);
    }

    // Chỉ hợp lệ khi hợp đồng V1 bảo đảm không có refund lịch sử.
    static StateV2 migratePaidOnly(StateV1 oldState) {
        return new StateV2(
            oldState.paidCount(),
            oldState.grossVnd(),
            BigDecimal.ZERO,
            oldState.fingerprintByEventId());
    }

    // V2 nhận PAID và REFUND, dùng cùng định nghĩa eventId.
    static StateV2 applyV2(StateV2 state, Event event) {
        checkExisting(state.fingerprintByEventId(), event);

        if (state.fingerprintByEventId()
                .containsKey(event.eventId())) {
            return state;
        }

        Map<String, String> seen =
            new HashMap<>(state.fingerprintByEventId());
        seen.put(event.eventId(), fingerprint(event));

        if (event.kind() == Kind.PAID) {
            return new StateV2(
                Math.addExact(state.paidCount(), 1L),
                state.grossVnd().add(event.amountVnd()),
                state.refundedVnd(), seen);
        }
        return new StateV2(
            state.paidCount(),
            state.grossVnd(),
            state.refundedVnd().add(event.amountVnd()),
            seen);
    }

    // So sánh logic tiền bằng compareTo để không lệ thuộc BigDecimal scale.
    static boolean sameBusinessState(StateV2 a, StateV2 b) {
        return a.paidCount() == b.paidCount()
            && a.grossVnd().compareTo(b.grossVnd()) == 0
            && a.refundedVnd().compareTo(b.refundedVnd()) == 0
            && a.fingerprintByEventId()
                .equals(b.fingerprintByEventId());
    }

    static Event event(String id, String order, Kind kind, String vnd) {
        return new Event(id, order, kind, new BigDecimal(vnd));
    }

    public static void main(String[] args) {
        Event e01 = event("E01", "O-101", Kind.PAID, "120000");
        Event e02 = event(" E02 ", "O-102", Kind.PAID, "80000");
        Event e03 = event("E03", "O-103", Kind.PAID, "50000");
        Event r01 = event("R01", "O-101", Kind.REFUND, "20000");

        // Snapshot V1 sau khi đã xử lý 2 sự kiện PAID.
        StateV1 old = StateV1.empty();
        for (Event event : List.of(e01, e02)) {
            old = applyV1(old, event);
        }

        // Migration diễn ra đúng ranh giới checkpoint/cutover.
        StateV2 upgraded = migratePaidOnly(old);

        // E02 được gửi lại sau nâng cấp; E03 và R01 là sự kiện mới.
        for (Event event : List.of(e02, e03, r01)) {
            upgraded = applyV2(upgraded, event);
        }

        // Kiểm chứng độc lập: replay toàn bộ lịch sử từ state V2 rỗng.
        StateV2 replayed = StateV2.empty();
        for (Event event :
                List.of(e01, e02, e02, e03, r01)) {
            replayed = applyV2(replayed, event);
        }

        System.out.printf("V1 paid=%d gross=%s seen=%d%n",
            old.paidCount(), old.grossVnd().toPlainString(),
            old.fingerprintByEventId().size());

        System.out.printf(
            "MIGRATED paid=%d gross=%s refund=%s net=%s seen=%d%n",
            upgraded.paidCount(),
            upgraded.grossVnd().toPlainString(),
            upgraded.refundedVnd().toPlainString(),
            upgraded.netVnd().toPlainString(),
            upgraded.fingerprintByEventId().size());

        System.out.printf(
            "REPLAY paid=%d gross=%s refund=%s net=%s seen=%d%n",
            replayed.paidCount(),
            replayed.grossVnd().toPlainString(),
            replayed.refundedVnd().toPlainString(),
            replayed.netVnd().toPlainString(),
            replayed.fingerprintByEventId().size());

        System.out.println(
            "BUSINESS_STATE_EQUAL="
            + sameBusinessState(upgraded, replayed));
    }
}
```

### 7.3. Kết quả dự kiến

```text
V1 paid=2 gross=200000 seen=2
MIGRATED paid=3 gross=250000 refund=20000 net=230000 seen=4
REPLAY paid=3 gross=250000 refund=20000 net=230000 seen=4
BUSINESS_STATE_EQUAL=true
```

**Giải thích:**

- `E01` và `E02` đã đóng góp **200000 VND** vào state V1; hai ID được giữ để chống lặp sau nâng cấp.
- `migratePaidOnly` giữ `paidCount=2`, `gross=200000`, bản đồ fingerprint và khởi tạo `refund=0` theo **tiền đề đã kiểm chứng**.
- `E02` đến lại sau cutover được phát hiện trùng và **không cộng thêm 80000**.
- `E03` tăng số giao dịch thanh toán lên 3, `gross=250000`.
- `R01` ghi một bút toán hoàn tiền `20000`, nên `net=230000`; không giảm `paidCount` vì chỉ số đó đếm **sự kiện thanh toán**, không đếm “đơn hiện còn được thanh toán”.
- Khi replay cùng lịch sử bằng thuật toán V2 từ đầu, kết quả tương đương về số đếm, tiền và tập fingerprint.

**Giới hạn rất quan trọng:** ví dụ chứng minh logic chuyển đổi **trong bộ nhớ Java**, không phải tính tương thích tự động của checkpoint serializer hoặc snapshot trên bất kỳ streaming engine nào. Không được chỉ thêm trường vào class rồi mặc định engine sẽ đọc state cũ đúng.

### 7.4. Khi nào ví dụ này không còn migration được?

1. **V1 đã gặp refund nhưng bỏ qua:** state cũ không biết tổng refund → cần replay hoặc backfill từ nguồn.
2. **V1 chỉ lưu `Set<eventId>`, V2 cần so fingerprint để phát hiện xung đột:** có thể nhận diện “đã thấy” nhưng không thể kiểm tra payload khác; cần lịch sử hoặc chính sách chuyển tiếp.
3. **V1 lưu `grossVnd` dưới đơn vị cent còn V2 hiểu là VND:** phải đổi đơn vị chính xác, không được giữ nguyên con số.
4. **V1 nhóm theo UTC, V2 nhóm theo múi giờ địa phương:** phải tái nhóm từ các giao dịch/`Instant` gốc nếu state chỉ có tổng ngày.
5. **V2 yêu cầu bảo đảm refund không vượt tổng tiền từng đơn:** state V1 chỉ có tổng chung, không lưu lịch sử thanh toán theo `orderId`; phải thêm ledger/per-order state hoặc tái dựng.
6. **Event đã đổi định nghĩa:** nếu `eventId` cũ định danh thông điệp, còn V2 dùng `(orderId,version)`, map ID cũ không tự đủ để chống trùng theo quy tắc mới.
7. **Cùng ID nhưng chuyển sang khóa nhóm khác sau chỉnh sửa:** chỉ dedup trong từng `GroupKey` có thể cộng hai lần ở hai nhóm; cần xử lý cập nhật/retraction và phạm vi khóa ID nhất quán.

## 8. Tương thích state khi dùng khóa nhóm, cửa sổ và timer

Đối với một pipeline streaming, **state không chỉ là value**. Có thể hình dung:

```text
StateIdentity = (
    operatorId,
    stateName,
    keySerializer,
    key,
    namespace / window,
    stateValueSerializer
)

StateContents = (
    aggregates,
    dedupKeys,
    pendingJoinRecords,
    timers,
    retentionMetadata
)
```

Đây là **mô hình tư duy**, không phải định dạng chung của các engine. Một số hệ thống đặt key/namespace, timer và operator khác nhau trong cơ chế lưu state riêng.

### 8.1. Đổi khóa là thay đổi cấu trúc dữ liệu được phân vùng

V1:

```text
key = customerId
state = sumRevenue
```

V2:

```text
key = (customerId, currency)
state = sumRevenue
```

Nếu V1 đã cộng chung USD và VND, state V1 không đủ thông tin để chia thành hai tổng theo tiền tệ. Thay đổi cách serialize key không khôi phục được dữ liệu đã nhập chung. Cần replay các bản ghi còn `currency` và áp dụng quy tắc lọc/đổi tiền đúng.

Nếu đổi từ `(region, channel)` về `region` và state chỉ là tổng có tính kết hợp, **có thể** gộp các nhóm con lại khi chúng không chồng lặp và cùng đơn vị/quy tắc. Khả năng chuyển dữ liệu từ key chi tiết sang key ít chi tiết **không có nghĩa** chuyển ngược lại được.

### 8.2. Đổi thuật toán cửa sổ

Một cửa sổ được nhận diện không chỉ bằng độ dài, mà còn bởi:

- Event time hay processing time.
- Mốc căn cửa sổ và múi giờ.
- Tumbling, sliding hay session window.
- Ranh giới nửa mở, độ trễ cho phép và cách đóng cửa sổ.
- Trigger, timer, retention và chính sách cập nhật/retraction.

Ví dụ các cửa sổ tumbling 5 phút **cùng anchor, không chồng lặp** có thể gộp thành cửa sổ 15 phút bằng `SUM`/`COUNT` nếu đủ tất cả cửa sổ cần thiết và không có thay đổi chính sách late events. Nhưng một cửa sổ 15 phút không thể chia thành ba cửa sổ 5 phút nếu chỉ giữ một tổng.

Đổi sang **session window** dựa trên khoảng lặng giữa các sự kiện thường không thể tính lại đúng từ các tổng tumbling đã bỏ timestamp từng sự kiện.

### 8.3. TTL, watermark và timer cũng có ngữ nghĩa

- **TTL** quyết định khi nào state cũ bị loại. Giảm TTL có thể làm một bản gửi lại bị tính mới hoặc khiến join muộn không còn match.
- **Watermark** thể hiện tiến triển ước tính của event time và ảnh hưởng đến cửa sổ được công bố; đổi watermark policy có thể đổi tập dữ liệu được tính.
- **Timer/trigger** quyết định khi nào tạo hoặc hiệu chỉnh đầu ra. Restore aggregate mà quên timer có thể làm cửa sổ không bao giờ công bố đúng lúc.
- **Retention** của nguồn/event log là giới hạn thực tế của khả năng replay, không chỉ là cấu hình engine.

Cần xem state cùng **metadata thời gian và tiến độ đọc**, không chỉ kiểm tra `sum` và `count`.

## 9. Khi nâng cấp bộ chống trùng hoặc join state

### 9.1. Dedup state phải phù hợp khóa mới

Giả sử V1 lưu:

```text
seenEventIds = {E01, E02, E03}
```

V2 muốn chống trùng theo `(orderId, version)`. Từ một `Set<eventId>` không thể suy ra mỗi sự kiện thuộc `orderId`, `version` nào nếu các thông tin ấy đã bị bỏ.

Các lựa chọn:

- Replay dữ liệu có đủ `eventId/orderId/version` để dựng lại state mới.
- Migration dựa trên bảng ánh xạ đáng tin cậy **đã được lưu theo đúng phiên bản**, với kiểm tra xung đột.
- Cắt phiên bản tại một mốc rõ ràng và duy trì **hai chính sách nhận diện** trong thời gian chuyển tiếp; phải ghi nhận giới hạn và rủi ro bản cũ đến muộn.
- Nếu không có đủ lịch sử, không thể hứa dedup trọn đời theo khóa mới.

**Idempotency key của sink** cũng cần được xem xét khi đổi khóa. Nếu V1 ghi `eventId` còn V2 ghi `(orderId,version)`, một kết quả đã ghi có thể được ghi lại dưới key khác và tạo bản sao ngoài ý muốn.

### 9.2. Join state và phiên bản tham chiếu

V1 có thể join theo **region hiện tại** của khách; V2 chuyển sang **region có hiệu lực tại thời điểm giao dịch**. Nếu state cũ chỉ chứa `customerId → currentRegion`, không có lịch sử `validFrom/validTo`, thì không thể hồi tố xác định vùng của các đơn cũ.

Ngoài ra, thay bảng tham chiếu từ **một dòng trên mỗi khách** thành **nhiều phiên bản mỗi khách** có thể đổi cardinality từ N:1 thành N:M nếu join chỉ theo `customerId`. State/tổng tiền sau join có thể bị nhân. Phải sửa cả điều kiện thời gian và uniqueness, không chỉ sửa schema của record.

Với stream–stream join, state có thể chứa những sự kiện chưa match và các timer hết hạn. Thay window hoặc TTL phải đánh giá riêng **những bản còn chờ** tại lúc cutover; chỉ chuyển aggregate cuối là chưa đủ.

## 10. Checkpoint, savepoint và sự thật về tính tương thích

**Checkpoint** thường là một điểm khôi phục tự động bao gồm state và thông tin tiến độ liên quan theo cơ chế engine. **Savepoint** ở một số nền tảng là một snapshot chủ động cho vận hành/nâng cấp. Tuy nhiên, **tên gọi, định dạng và mức bảo đảm thay đổi theo engine và phiên bản**.

Không được khẳng định chung rằng:

- Mọi checkpoint đều portable giữa engine/phiên bản.
- Có thể đổi serializer hoặc operator ID tùy ý rồi restore được.
- Checkpoint chứa đầy đủ raw event lịch sử.
- Restore state đồng nghĩa mọi database, HTTP API hoặc message sink đã commit đúng một lần.
- Một state backend có thể đọc bytes của backend khác mà không có công cụ hỗ trợ.

Để nâng cấp an toàn, phải kiểm tra tài liệu và khả năng thực tế của engine đang chạy đối với **serializer snapshot compatibility, operator identity, key-group/partition mapping, state backend, window/timer state, source offset và sink transaction**.

### Checklist kỹ thuật trước khi restore

| Mục cần xác minh | Điều cần trả lời |
|---|---|
| Serializer | Reader V2 có đọc bytes V1 được, hay cần công cụ converter? |
| Key/namespace | Khóa và cửa sổ cũ có ánh xạ đúng sang khóa mới không? |
| Operator topology | Tên/ID operator và state name có còn gắn đúng state? |
| Version | Snapshot là phiên bản nào, từ run nào, dưới hợp đồng gì? |
| Tiến độ nguồn | Các offset/sequence đã commit tương ứng với state nào? |
| Timer & watermark | Sự kiện đến muộn, timer và đóng cửa sổ sau restore ra sao? |
| Sink | Kết quả V1/V2 có ghi trùng hoặc ghi chồng namespace không? |
| Rollback | Còn snapshot V1 và cách triển khai lại reader/processor V1 không? |

Không nên chỉ chạy thử bằng state rỗng: pipeline chạy tốt từ đầu **không chứng minh** nó khôi phục đúng từ checkpoint cũ.

## 11. Quy trình nâng cấp có thể kiểm chứng

Một quy trình tổng quát theo từng giai đoạn:

### Giai đoạn A — Thiết kế và phân loại thay đổi

1. **Đóng băng hợp đồng V1:** định nghĩa `key`, value schema, serializer, source offsets, window/timezone, dedup, state TTL và sink.
2. **Mô tả V2:** thay đổi trường nào, thuật toán nào, chỉ số nào, dữ liệu tham chiếu nào?
3. **Lập ma trận tương thích:** từng state cần giữ nguyên, migrate, chuyển cấu trúc hay replay.
4. **Kiểm tra khả năng phục hồi nguồn:** raw/event log có đủ phạm vi lịch sử và metadata không?
5. **Đặt công thức đối soát:** sự khác biệt nào được dự kiến (ví dụ V2 net thấp hơn V1 gross bằng số refund)?

### Giai đoạn B — Chuẩn bị và thử nghiệm

6. Dùng bản snapshot V1 **đã xác minh**; lưu metadata phiên bản và checksum nếu phù hợp.
7. Thử reader/migration V2 trên **bản sao**, không ghi đè snapshot gốc.
8. Chạy replay/shadow trên cùng nguồn, so sánh trạng thái và kết quả theo khóa.
9. Thử các tình huống khó: `null`, bản ghi sai, duplicate, sự kiện cùng ID khác payload, sự kiện đến muộn, bản ghi hủy/cập nhật, cửa sổ đang mở và nhóm có state lớn.
10. Kiểm tra nhu cầu bộ nhớ/CPU, thời gian restore, state size, lag và backpressure.

### Giai đoạn C — Cutover

11. Chọn ranh giới chuyển đổi có thể kiểm toán: offset/sequence, checkpoint/savepoint, thời điểm nghiệp vụ.
12. Dừng/điều tiết phiên bản ghi cũ theo cơ chế engine, tránh **hai consumer cùng công bố không phân biệt version**.
13. Restore hoặc build state V2 bằng chiến lược đã thử; bảo đảm không bỏ sót sự kiện giữa snapshot và lúc V2 tiếp tục đọc.
14. Chạy các bất biến đối soát, chỉ cho phép phát hành kết quả nếu vượt ngưỡng chất lượng được định nghĩa.
15. Công bố V2 qua sink dùng khóa/namespace/`resultVersion` rõ ràng; giữ khả năng truy vết V1 và quy trình rollback.

### Giai đoạn D — Sau chuyển đổi

16. Giám sát count, sum, invalid, duplicate, unmatched, state growth, checkpoint failures, watermark lag, sink errors.
17. Đối chiếu một số nhóm quan trọng trong nhiều chu kỳ để phát hiện drift hoặc dữ liệu muộn.
18. Chỉ dọn snapshot/state V1 theo chính sách retention đã chấp thuận, khi khả năng rollback/replay không còn cần hoặc có phương án thay thế.

**Rollback không luôn là “chạy lại binary cũ”**. Nếu V2 đã ghi state theo schema mới hoặc đã ghi đầu ra không tương thích với V1, binary V1 có thể không đọc được. Cần **giữ bản snapshot V1 độc lập**, biết offset tương ứng và có kế hoạch xử lý những sự kiện đã được V2 tiếp nhận trong thời gian chạy.

## 12. Đối soát trước khi bật thuật toán mới

### 12.1. So kết quả V1 và V2 đúng định nghĩa

Không nên kỳ vọng `grossV1 == netV2` khi V2 đã bổ sung refund. Đối chiếu đúng:

\[
\mathrm{netV2}=\mathrm{grossV2}-\mathrm{refundV2}
\]

và khi điều kiện lịch sử trả `refund=0` được chứng minh:

\[
\mathrm{grossV1}=\mathrm{grossV2\_at\_cutover},
\qquad
\mathrm{paidCountV1}=\mathrm{paidCountV2\_at\_cutover}.
\]

Sau khi nhận thêm sự kiện:

\[
\mathrm{grossV2}
=\mathrm{grossV1}+\sum\mathrm{PAID}_{\text{mới}},
\qquad
\mathrm{refundV2}
=\sum\mathrm{REFUND}_{\text{đã xử lý}}.
\]

Trong demo:

```text
trước cutover: paidCount=2, gross=200000, seen=2
sau cutover : paidCount=3, gross=250000, refund=20000
               net=230000, seen=4

2 PAID cũ + 1 PAID mới + 1 REFUND mới
= 4 eventId duy nhất

Một bản gửi lại E02 không thay đổi paidCount/gross/seen.
```

Điều này đối soát **một nhóm báo cáo**, không có lỗi parse, mất join hoặc điều chỉnh hồi tố. Với hệ thống thật cần đối soát theo `GroupKey` và toàn bộ các nhánh của pipeline.

### 12.2. Các bộ đếm và chỉ số tối thiểu

| Chỉ số | Vì sao cần? |
|---|---|
| `input_events`, `valid_events`, `invalid_events` | Biết có thay đổi parser/schema dẫn đến bỏ dữ liệu không |
| `duplicates`, `conflicting_event_ids` | Kiểm tra dedup state và key sau migration |
| `paid_count`, `refund_count` | Biết thay đổi hành vi nghiệp vụ có đúng |
| `gross_sum`, `refund_sum`, `net_sum` | Đối soát số tiền theo định nghĩa |
| `matched`, `unmatched` và số nhân dòng join | Phát hiện thay đổi reference snapshot/cardinality |
| `group_count`, số nhóm mới/biến mất | Phát hiện rekey, đổi timezone/window |
| `state_keys`, `state_bytes`, số timer | Nhận diện state migration thiếu hoặc tăng bất thường |
| `watermark_lag`, `consumer_lag`, `checkpoint_duration` | Nhận diện phục hồi chậm/dữ liệu đến muộn |
| `sink_write_conflicts`, `result_version` | Phát hiện V1/V2 cùng ghi, retry tạo bản sao |
| `source_snapshot_id`, `contract_version`, `algorithm_version` | Tái lập và giải thích chênh lệch |

Nếu bản ghi không được phép mất vì nghiệp vụ tài chính, các ngưỡng đối soát thường phải được kiểm tra **trước khi công bố**. Đối với thay đổi có chủ đích, có thể chấp nhận số nhóm hoặc doanh thu khác; nhưng phải có **bảng giải thích theo quy tắc V2**, không chỉ tuyên bố “chênh lệch nằm trong ngưỡng”.

### 12.3. Các kiểm thử bắt buộc

1. **Schema V1 rỗng và có dữ liệu:** đọc state rỗng, một khóa và nhiều khóa; kiểm tra null/default/version.
2. **Biên kiểu số:** `int` đến `long`, `long` đến `BigDecimal`, rất lớn, số âm, tiền có nhiều chữ số thập phân.
3. **Trùng sau restore:** sự kiện đã có trong state V1 đến lại, kết quả V2 không được tăng.
4. **Xung đột sau restore:** cùng eventId nhưng payload khác phải được nhận diện, không âm thầm giữ bản mới.
5. **Replay tương đương:** so migration + các sự kiện mới với replay V2 toàn bộ lịch sử trong **điều kiện migration hợp lệ**.
6. **Thay key:** ngày UTC và ngày Việt Nam sát nửa đêm; không gán lại tổng ngày cũ nếu không đủ thông tin.
7. **Thay window:** ranh giới `[start,end)`, sự kiện trễ, cửa sổ đang mở và timer chờ.
8. **Cập nhật/xóa:** hoàn tiền hoặc sửa đơn làm kết quả cũ bị giảm/bù đúng, không tính trùng.
9. **Đổi số worker:** kiểm tra partition/key-group mapping, skew và state đầy đủ sau rescale.
10. **Thất bại đúng lúc cutover:** mô phỏng lỗi sau khi state được ghi nhưng trước/sau sink commit; xác nhận idempotency và khả năng phục hồi.
11. **Shadow output:** V1 và V2 viết vào hai namespace, không chồng dữ liệu sản xuất.
12. **Rollback:** khởi động lại bản tương thích từ snapshot V1 còn nguyên, điều phối lại tiến độ nguồn và ngăn công bố kết quả sai.

## 13. Batch, streaming và phân tán: khác nhau ở đâu?

| Khía cạnh | Batch | Streaming | Phân tán |
|---|---|---|---|
| **Ranh giới state** | Snapshot/chunk/run, đôi khi tính lại từ đầu | State liên tục theo khóa/cửa sổ và offset | State chia nhiều worker/partition |
| **Nâng cấp schema** | Có thể đọc lại raw batch nếu còn | Cần restore từ checkpoint/savepoint hoặc replay | Cần mapping state và serializer nhất quán trên nhiều node |
| **Nâng cấp thuật toán** | Rebuild báo cáo theo snapshot V2 | Chạy cùng lịch sử/changelog và xử lý dữ liệu đến muộn | Cần phép kết hợp/partition đúng khóa sau thay đổi |
| **Khả năng đối soát** | So theo `runId`/snapshot | So theo window, watermark, offset, result version | So theo partition, key group, tổng toàn cục |
| **Tác động khi sai** | Có thể xuất báo cáo sai/làm lại lô | Có thể tiếp tục tích lũy state sai qua thời gian | Sai có thể lan rộng do phân phối/retry và nhiều sink |
| **Ràng buộc tài nguyên** | CPU, RAM, disk spill, dung lượng snapshot | State TTL, watermark lag, checkpoint, backpressure | Shuffle, skew, network, rescaling, recovery |

### 13.1. Batch không đồng nghĩa luôn vô trạng thái

Một job batch có thể lưu state của kết quả trung gian, cache lookup, checkpoint chia lô hoặc `Map` tổng theo khóa để phục hồi sau lỗi. Nếu thay thuật toán giữa hai chunk mà dùng chung accumulator cũ, dữ liệu có thể bị tính bằng **hai phiên bản quy tắc**. Cần xác định ranh giới run/snapshot và hoặc chạy lại toàn bộ, hoặc migration có bằng chứng đúng.

### 13.2. Streaming không có “dữ liệu xong” mặc định

Kết quả có thể được công bố nhiều lần theo window. Khi chuyển thuật toán, phải quyết định xử lý **các cửa sổ còn mở**, **cửa sổ đã công bố nhưng có thể cập nhật** và **cửa sổ đã hết TTL**.

Một cách triển khai có kiểm soát có thể yêu cầu V2 chỉ nhận những cửa sổ sau một mốc thời gian, trong khi dữ liệu lịch sử vẫn theo V1. Nhưng khi người dùng so sánh số liệu trước/sau mốc, phải công bố **định nghĩa chỉ số khác nhau**; không giả vờ đó là một chuỗi thống kê đồng nhất.

### 13.3. Phân tán có thêm bài toán partition và trạng thái dùng chung

Nếu V1 partition theo `customerId` nhưng V2 partition theo `(region,windowStart)`, state cũ không thể chỉ chuyển theo vị trí file mà phải phân lại theo **khóa mới**. Đối với state tổng hợp, việc chuyển nhóm còn có thể **không khả thi** nếu khóa cũ thiếu thuộc tính của khóa mới.

`parallelStream()` trong một JVM không tự cung cấp migration của state bền vững, checkpoint, giao thức phục hồi nguồn, timer hay transactional sink. Các hàm Java thuần túy như `applyV2`/`migratePaidOnly` hữu ích để kiểm thử **logic**, còn hệ thống điều phối phải chịu trách nhiệm serializer, repartition, checkpoint và công bố.

## 14. Mẫu hợp đồng phiên bản hóa state

Để tránh chỉ dựa vào tên class, có thể thiết kế metadata (minh họa khái niệm, không phải format bắt buộc của engine):

```yaml
stateSchemaVersion: 2
algorithmVersion: "revenue-net-v2"
contractVersion: "sales-v3"
sourceSnapshotId: "orders-snapshot-2026-11-01"
referenceSnapshotId: "customers-ref-2026-11-01"
reportingZone: "Asia/Ho_Chi_Minh"
groupKeyDefinition: "businessDate,region"
unit: "VND"
dedupKeyDefinition: "sourceSystem,eventId"
windowDefinition: "daily-business-zone"
migration:
  fromSchemaVersion: 1
  precondition: "historical-refunds-absent"
  method: "paid-only-v1-to-v2"
```

**Ý nghĩa:** metadata giúp **phát hiện** khác biệt và kiểm tra tiền đề; nó không tự bảo đảm migration đúng. Trong sản phẩm thật, snapshot IDs, phiên bản serializer, operator ID, checkpoint ID, sink transaction và thời điểm cutover cần được lưu theo hệ thống đang sử dụng.

Khi trường `precondition` không thể chứng minh từ nguồn đáng tin cậy, đừng dựa vào chuỗi chú thích để cho phép nâng cấp tự động. Hãy coi đó là **ràng buộc bắt buộc phải kiểm chứng** hoặc chuyển sang rebuild/replay.

## 15. Những sai lầm phổ biến

- **“Thêm field có default là tương thích”**: default có thể đúng về kiểu nhưng sai về lịch sử nghiệp vụ.
- **“Đọc checkpoint được nghĩa là số liệu đúng”**: serializer tương thích không chứng minh thuật toán tương thích.
- **“Đổi tên `sum` thành `net` là nâng cấp xong”**: gross không tự bao gồm refund.
- **“Đổi timezone chỉ đổi cách hiển thị”**: nếu timezone được dùng tạo key ngày, kết quả grouping cũng đổi.
- **“Đã có `SUM` là suy ra được median/COUNT DISTINCT”**: tổng hợp cũ có thể đã mất thông tin cần thiết.
- **“Chỉ đổi `Key` thì state tự chuyển”**: repartition có thể cần raw dữ liệu để chia nhóm.
- **“Chỉ lưu state mới, không giữ snapshot V1”**: rollback có thể không thực hiện được.
- **“Checkpoint chứa toàn bộ sự kiện lịch sử”**: checkpoint thường lưu state/tiến độ, không thay nguồn raw.
- **“Chạy song song V1 và V2 rồi ghi cùng bảng là được”**: có thể tạo bản sao hoặc ghi đè số liệu khác định nghĩa.
- **“Đổi TTL không ảnh hưởng kết quả”**: duplicate hoặc sự kiện đến muộn sau TTL có thể bị tính sai.
- **“State dedup chỉ cần một `Set`”**: xung đột cùng eventId và thay khóa nghiệp vụ có thể cần fingerprint/version.
- **“Có exactly-once là mọi API bên ngoài chỉ thực hiện một lần”**: phải kiểm tra phạm vi source, state, sink và retry.
- **“Bản ghi thiếu lịch sử cứ khởi tạo 0”**: giá trị mặc định không thay thế dữ liệu đã mất.
- **“Chỉ so tổng doanh thu toàn cục”**: sai lệch giữa các vùng/ngày có thể triệt tiêu; cần so **theo khóa**.
- **“Mã Java chạy với state mới là đủ”**: cần test **restore từ state thật cũ** và kiểm chứng toàn pipeline.

## 16. Câu hỏi và bài tập vận dụng

1. V1 lưu `(count,sum)`, V2 muốn median chính xác. Vì sao không thể migration từ hai số ấy? Nguồn nào cần có để tính lại?
2. V1 nhóm doanh thu theo UTC, V2 theo `Asia/Ho_Chi_Minh`. Dùng hai sự kiện `16:50Z` và `17:10Z` để chứng minh việc đổi tên khóa ngày là sai.
3. Một state V1 `long totalCents` đổi thành V2 `BigDecimal totalVnd`. Hãy viết hàm chuyển chính xác, nêu kiểm tra overflow/scale và đơn vị.
4. Nếu V1 đã bỏ sự kiện hoàn tiền mà V2 cần tính net, có được đặt `refundedVnd=0` không? Cần chứng cứ gì trước cutover?
5. Sau khi restore, `E02` đến lại và cùng fingerprint. Hãy giải thích vì sao `applyV2` giữ nguyên state. Điều gì xảy ra nếu cùng ID nhưng amount khác?
6. Tại sao việc thay đổi dedup key từ `eventId` sang `(orderId,version)` có thể cần replay dù serializer vẫn đọc được `Set<String>`?
7. Một pipeline tính trung bình bằng `(sum,count)`, phiên bản mới tính trung bình có trọng số. Hãy chỉ ra dữ liệu trung gian nào còn thiếu để migration đúng.
8. Nếu đổi cửa sổ tumbling 5 phút thành 15 phút, trong điều kiện nào có thể gộp state cũ? Khi nào bắt buộc phải replay?
9. Vì sao bản ghi join đang chờ match và timer của nó có thể làm restore sai dù bộ tổng `SUM` đã được chuyển đúng?
10. Thiết kế checklist canary: cần đối soát số bản ghi nào, state keys, sink version, lag, checkpoint và cách phát hiện chênh lệch do thuật toán đổi?
11. Một bản V2 đang ghi kết quả vào bảng mà V1 vẫn đọc. Cần cơ chế version/namespace hoặc cutover thế nào để không trộn số liệu?
12. Viết test Java tạo V1 từ `E01/E02`, migrate rồi xử lý `E02/E03/R01`; so với replay toàn bộ qua V2 và kiểm tra `net=230000`.
13. Nếu đã mất raw log của một kỳ nhưng muốn thay quy tắc phân vùng theo thuộc tính từng giao dịch, hãy trình bày giới hạn thực tế thay vì giả định có thể khôi phục.
14. Dùng một bảng định nghĩa contract state cho ba trường hợp: **giữ nguyên**, **migration được**, **rebuild bắt buộc**, nêu điều kiện và chiến lược rollback cho từng loại.

**Ghi nhớ:** Tương thích state không chỉ là đọc được class hoặc byte. Một nâng cấp đúng cần bảo đảm **kiểu dữ liệu, key, window, serializer, thuật toán, ý nghĩa kinh doanh, tiến độ nguồn và sink** phù hợp với nhau. Khi state cũ giữ đủ thông tin, có thể migration kèm điều kiện và đối soát; khi đã mất thông tin, cần **replay/rebuild từ nguồn còn lưu** hoặc thừa nhận giới hạn khôi phục. Trong `DATA_PROCESSING`, tách logic chuyển trạng thái khỏi I/O, giữ version/snapshot, chuẩn bị rollback và kiểm chứng theo từng nhóm giúp pipeline Java Collections/Stream API, batch, streaming và hệ thống phân tán tiếp tục cho kết quả chính xác sau thay đổi.
