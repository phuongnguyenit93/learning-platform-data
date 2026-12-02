# Thiết kế bổ sung dữ liệu lịch sử và chạy bù (backfill)

Một hệ thống phân tích đơn hàng đang xử lý dữ liệu mới mỗi phút. Sau vài tháng, nhóm phát triển phát hiện một nguồn POS chưa được kết nối, một nhóm giao dịch đến muộn và một lỗi chuẩn hóa danh mục trong phiên bản pipeline cũ. Báo cáo hôm nay có thể tiếp tục cập nhật bình thường, nhưng số liệu từ những ngày trước vẫn sai. Để sửa, hệ thống cần **bổ sung dữ liệu lịch sử** hoặc **chạy bù** (*backfill*) mà không bỏ sót sự kiện mới, không nhân đôi đóng góp và không làm hỏng các bảng tổng hợp đã công bố.

Đây là bài trong chương **Xử lý tăng dần** của module **DATA_PROCESSING**. Nội dung kết nối thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API với batch, streaming, xử lý phân tán, quản lý state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả. Trọng tâm là xác định **ranh giới dữ liệu, hợp đồng cập nhật và quy trình chuyển giao** giữa phần lịch sử với phần tăng dần đang chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **backfill**, **replay**, **reprocessing**, **catch-up** và xử lý tăng dần thường xuyên.
2. Chọn phạm vi lịch sử cần bổ sung, khóa định danh, phiên bản nguồn và mốc dữ liệu để tránh bỏ sót hoặc xử lý lặp.
3. Thiết kế luồng từ snapshot lịch sử sang CDC/event stream đang hoạt động mà không mất các thay đổi xảy ra giữa chừng.
4. Xử lý **upsert**, sửa bản ghi, xóa/tombstone và việc cập nhật ngược những nhóm tổng hợp đã tính.
5. Dùng Java 17, Collections và Stream API để minh họa cập nhật trạng thái theo phiên bản, không cộng trùng khi retry.
6. Chọn phương án **rebuild + publish nguyên tử** hoặc **merge delta có kiểm soát** cho dữ liệu lịch sử.
7. Thiết kế checkpoint, tài nguyên, partition, giới hạn state và kế hoạch rollback cho batch/streaming/phân tán.
8. Kiểm chứng kết quả bằng bất biến số dòng, phiên bản cuối, tổng tiền, khoảng thời gian và đối soát với nguồn sự thật.

## 2. Backfill giải quyết loại vấn đề nào?

Backfill là quá trình xử lý một **phạm vi dữ liệu quá khứ** nhằm điền phần còn thiếu hoặc dựng lại kết quả theo quy tắc đã xác định. Nó có thể cần thiết khi:

- Nguồn mới được tích hợp hôm nay nhưng có dữ liệu hợp lệ từ nhiều tháng trước.
- Một hệ thống gửi giao dịch muộn; dữ liệu có `eventTime` cũ nhưng mới xuất hiện ở nguồn ingest.
- Pipeline trước đây bị lỗi parse tiền, chuẩn hóa mã, lọc hoặc join và đã công bố kết quả sai.
- Schema, bảng đối chiếu hoặc quy tắc nghiệp vụ thay đổi, phải xây dựng lại kết quả lịch sử theo **phiên bản logic mới**.
- Một partition/batch thất bại, cần chạy lại phần chưa hoàn tất.
- Hệ thống chuyển từ batch sang streaming, phải khởi tạo trạng thái ban đầu và tiếp tục xử lý các thay đổi mới.

### Những khái niệm liên quan nhưng không đồng nhất

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| **Incremental processing** | Xử lý phần dữ liệu hoặc thay đổi mới kể từ một ranh giới đã biết | Đọc các CDC event sau LSN đã checkpoint |
| **Backfill** | Bổ sung/xử lý lại một phạm vi lịch sử | Nạp toàn bộ giao dịch tháng 10 bị bỏ sót |
| **Replay** | Phát lại cùng chuỗi sự kiện, thường để khôi phục hoặc kiểm thử | Đọc lại offset 1000–2000 của message log |
| **Reprocessing** | Tính lại từ dữ liệu gốc, có thể bằng logic mới | Tính lại mã danh mục theo mapping v2 |
| **Catch-up** | Đuổi kịp các thay đổi phát sinh trong khi đang chạy backfill | Áp CDC từ mốc snapshot đến mốc hiện tại |
| **Backfill một phần (targeted)** | Chỉ xử lý phạm vi bị ảnh hưởng | Tính lại danh mục PHONE trong ba ngày |

**Không phải backfill nào cũng có thể thực hiện bằng “đọc lại và append”.** Nếu bảng đích lưu tổng doanh thu và một sự kiện đã được tính, cộng tiếp sự kiện đó lần thứ hai là sai. Nếu dữ liệu lịch sử có bản sửa hoặc xóa, kết quả phải được **thay thế hoặc điều chỉnh**, không chỉ thêm dòng mới.

## 3. Bài toán thực tế: dữ liệu lịch sử và dữ liệu mới gặp nhau

Giả sử bảng sự kiện chuẩn lưu doanh thu theo `eventId`; pipeline live đang tiếp nhận CDC từ hệ thống nguồn.

| Thời điểm logic | Sự kiện | Phiên bản nguồn | Giá trị |
|---|---|---:|---|
| Dữ liệu lịch sử | E-01 | 1 | 1.000 cent, PHONE |
| Dữ liệu lịch sử | E-02 | 1 | 2.000 cent, LAPTOP |
| Trong khi chạy backfill | E-01 được sửa | 2 | 1.200 cent, PHONE |
| Trong khi chạy backfill | E-02 bị xóa | 2 | Tombstone |
| Dữ liệu mới | E-03 | 1 | 700 cent, PHONE |

Nếu job backfill nạp phiên bản 1 của E-01 **sau** khi pipeline live đã áp phiên bản 2, việc ghi đè thiếu kiểm soát sẽ khiến doanh thu quay về 1.000. Nếu backfill coi E-02 phiên bản 1 là một dòng mới sau tombstone, giao dịch đã bị xóa lại xuất hiện. Nếu xử lý các bản sửa như **cộng thêm** thay vì thay thế đóng góp cũ, tổng có thể bị tăng hoặc giảm sai.

Do đó phải xác định hai thứ:

1. **Nguồn sự thật của bản ghi:** cùng một `eventId`, phiên bản nào thắng và một thao tác xóa được biểu diễn ra sao?
2. **Nguồn sự thật của kết quả tổng hợp:** có thể dựng lại từ trạng thái bản ghi cuối cùng hay phải áp các delta `-old + new` có kiểm chứng?

### Event time không phải thời điểm sự kiện được nhận

| Trường | Ý nghĩa |
|---|---|
| `eventTime` | Khi nghiệp vụ xảy ra; dùng cho báo cáo/cửa sổ theo thời gian sự kiện |
| `ingestedAt` | Khi dữ liệu đi vào pipeline; hữu ích theo dõi trễ và vận hành |
| `sourceRevision` hoặc CDC sequence | Trật tự thay đổi **của cùng một thực thể** theo nguồn, nếu nguồn cung cấp bảo đảm |
| `sourceOffset` / LSN / cursor | Vị trí trong log nguồn để checkpoint và catch-up |
| `processingTime` | Khi worker xử lý; không mặc định quyết định thứ tự nghiệp vụ |

Một sự kiện có `eventTime` tháng 10 nhưng đến tháng 11 vẫn là dữ liệu cần backfill hoặc cập nhật kết quả tháng 10. Chỉ lọc theo `ingestedAt >= hôm nay` sẽ không giúp xác định đúng ngày báo cáo. Ngược lại, chỉ đọc `eventTime < hôm nay` khi chuyển giao live có thể **bỏ sót các thay đổi đến muộn**; cần vị trí nguồn/CDC và chính sách overlap rõ ràng.

## 4. Hợp đồng bắt buộc trước khi chạy bù

| Thành phần | Cần định nghĩa | Lỗi nếu bỏ qua |
|---|---|---|
| Phạm vi nguồn | Bảng, tenant, partition, tháng/ngày, lịch sử đến đâu | Chạy thiếu hoặc quét sai dữ liệu |
| Khóa duy nhất | `(sourceSystem, eventId)` hoặc khóa nghiệp vụ thích hợp | Dedup sai, ghi đè thực thể khác |
| Đơn vị dữ liệu | Sự kiện bất biến, dòng order line hay trạng thái cuối của entity | Nhầm append-only với upsert |
| Phiên bản nguồn | Revision/sequence có thứ tự và điều kiện so sánh rõ | Bản lịch sử cũ ghi đè bản mới |
| Xóa dữ liệu | Tombstone/delete event và thời gian giữ dấu xóa | Bản đã xóa xuất hiện trở lại |
| Thời gian | Event time, processing time, timezone, cửa sổ và lateness | Ghi nhầm ngày, bỏ late event |
| Logic chuyển đổi | Version parser, chuẩn hóa, mapping, join, FX và rounding | Replay cùng input ra kết quả khác |
| Chiến lược ghi | Upsert có điều kiện, replace partition, staging + publish | Append trùng và kết quả nửa chừng |
| Tiến độ | Offset/LSN của nguồn và checkpoint theo partition | Mất dữ liệu trong lúc cutover |
| Kiểm chứng | Số bản ghi, tiền, phiên bản, sai lệch cho phép | Công bố dữ liệu chưa hoàn chỉnh |
| Rollback | Bảng/version cũ và nguồn có thể replay | Không thể quay lại khi backfill lỗi |

**Cần chọn rõ dữ liệu là append-only hay mutable.** Với sự kiện bất biến, `eventId` có thể là khóa dedup. Với CDC từ bảng thay đổi, mỗi khóa entity có thể có nhiều phiên bản; việc chỉ giữ bản đầu tiên sẽ bỏ sót cập nhật hợp lệ. Hai trường hợp cần logic ghi hoàn toàn khác nhau.

## 5. Bốn bước lớn của một kế hoạch backfill an toàn

```mermaid
flowchart TD
    A[Chốt phạm vi và hợp đồng nguồn] --> B[Chụp snapshot lịch sử với vị trí CDC C]
    B --> C[Backfill vào staging / state có phiên bản]
    C --> D[Đọc các thay đổi CDC kể từ ranh giới C]
    D --> E[Hợp nhất theo khóa và revision, xử lý tombstone]
    E --> F[Rebuild hoặc cập nhật kết quả tổng hợp]
    F --> G[Kiểm chứng phạm vi, số dòng và số tiền]
    G --> H{Đạt tiêu chí publish?}
    H -->|Có| I[Chuyển pointer/version đích một cách kiểm soát]
    H -->|Không| J[Giữ output cũ, điều tra và chạy lại phần lỗi]
    I --> K[Chuyển giao chế độ live + theo dõi lệch]
```

### 5.1. Chốt điểm bắt đầu CDC cùng snapshot lịch sử

Một chiến lược phổ biến khi nguồn hỗ trợ **snapshot nhất quán với log thay đổi**:

1. Tạo snapshot dữ liệu nguồn tại ranh giới logic `C`, đồng thời xác định vị trí CDC tương ứng (LSN/sequence/offset).
2. Quét snapshot đó và nạp vào vùng staging hoặc bảng đích phiên bản mới.
3. Đọc và áp mọi thay đổi **sau vị trí C** (hoặc từ vị trí tiếp theo theo đúng semantics của connector).
4. Khi đã đuổi gần kịp live, chuyển sang tiêu thụ liên tục bằng chính luồng CDC và ghi checkpoint.

**Cần sử dụng chính sách ranh giới của connector/DB**, vì vị trí CDC đôi khi là “đã đọc tới”, “tiếp theo cần đọc” hoặc đại diện cho một transaction. Không tự cộng 1 vào LSN/offset trừ khi API của nguồn quy định rõ.

Nếu không thể lấy snapshot nhất quán với CDC, phương án khác là **bắt đầu ghi nhận CDC trước**, sau đó quét bảng lịch sử, đệm/hợp nhất các thay đổi theo revision và giải quyết overlap. Phương án này phức tạp hơn: cần chống trùng, xử lý thứ tự đến đảo lộn và kiểm chứng không có khoảng trống giữa hai luồng.

### 5.2. Backfill vào nơi có thể kiểm tra trước khi công bố

Thay vì ghi đè bảng báo cáo đang phục vụ người dùng ngay từ đầu, có thể nạp vào:

- Bảng **staging** có `jobId`, `backfillRunId` và dữ liệu chuẩn hóa.
- Bảng phiên bản `report_v2` chạy song song với `report_v1`.
- Partition đã tính lại, nhưng chỉ **replace** sau khi kiểm tra hoàn chỉnh.

Lợi ích là có thể đối soát chéo, phát hiện thiếu tỷ giá/mapping hoặc overflow trước khi chuyển ứng dụng đọc sang kết quả mới. Thao tác publish cần có ranh giới phù hợp, ví dụ transaction đổi pointer/view hoặc thay partition có tính nguyên tử trên hệ lưu trữ hỗ trợ. Không giả định một chuỗi nhiều câu lệnh ghi là nguyên tử nếu không có transaction.

### 5.3. Catch-up các thay đổi phát sinh trong lúc backfill

Backfill có thể kéo dài nhiều giờ. Trong lúc đó, sự kiện mới và bản sửa/xóa vẫn xuất hiện. Khi tiếp tục xử lý live:

- Các record thay đổi phải được áp **đúng một lần về tác dụng phụ** hoặc idempotent theo khóa và revision.
- Bản cũ đến sau không được ghi đè bản mới.
- Tất cả partition cần có vị trí/tiến độ riêng; không dùng một timestamp chung thay cho checkpoint.
- Bản xóa (tombstone) phải có thứ tự và retention phù hợp để backfill cũ không làm sống lại bản đã xóa.
- Kết quả aggregate phải được tính từ dữ liệu **sau khi** hợp nhất các phiên bản, không chỉ cộng riêng tập snapshot và tập CDC.

Nếu pipeline live vẫn ghi vào bảng cũ trong thời gian backfill, cần xác định chiến lược **dual-write**, replay CDC vào version mới hoặc một pha chuyển giao có kiểm soát. Dual-write vào hai hệ đích không tự mang lại tính nguyên tử giữa chúng; mỗi bên cần giám sát lag và idempotency.

### 5.4. Chuyển giao và giám sát sau publish

Sau khi backfill được đối soát và catch-up đạt điều kiện đã định, mới chuyển người dùng hoặc pipeline downstream sang phiên bản kết quả mới. Giữ mốc/phiên bản trước đó để rollback khi cần. Sau chuyển giao, tiếp tục so sánh số liệu tại các mốc gần nhất, watermark, queue lag, số revision cũ bị bỏ qua và số lỗi ghi.

“Chạy xong job” không đồng nghĩa “backfill xong”: cần xác nhận tất cả phạm vi nguồn đã đọc đủ, các thay đổi mới đã được áp, đầu ra hợp lệ và không còn một số worker đang ghi theo quy tắc cũ.

## 6. Chọn cách ghi: append, upsert, replace hay retraction?

| Tình huống | Chiến lược thường phù hợp | Lưu ý |
|---|---|---|
| Sự kiện bất biến, ID duy nhất | Append vào bảng sự kiện + dedup theo ID | Không cộng lại khi replay |
| Bản ghi thực thể có revision | Upsert có điều kiện theo revision | Bản cũ không ghi đè bản mới |
| Sửa giá trị đã góp vào tổng | Trừ đóng góp cũ, cộng đóng góp mới | Cần biết đóng góp cũ hoặc dựng lại từ bảng fact |
| Xóa sự kiện/thực thể | Tombstone + trừ đóng góp cũ | Duy trì dấu xóa đủ lâu để chặn bản cũ |
| Thay đổi logic toàn tháng | Rebuild partition/report_v2 rồi replace | Tránh sót trường hợp sửa nhiều cấp nhóm |
| Thay đổi join mapping có hiệu lực lịch sử | Recompute theo snapshot mapping/version đã chọn | Không chỉ cộng CDC mới, vì cả record cũ có thể đổi nhóm |

### Công thức điều chỉnh tổng hợp

Nếu một bản ghi đã đóng góp `old` và phiên bản mới có đóng góp `new`:

```text
newAggregate = oldAggregate - oldContribution + newContribution
```

Khi bản ghi bị xóa, `newContribution = 0`. Khi bản ghi được chuyển từ danh mục PHONE sang LAPTOP hoặc từ ngày 27 sang ngày 28, phải **trừ ở nhóm cũ** rồi **cộng ở nhóm mới**.

Đây không phải lúc nào cũng là một phép trừ số học đơn giản: với `COUNT(DISTINCT)`, median, top-k hoặc trạng thái join phức tạp, cần giữ state đủ để đảo/điều chỉnh hoặc **rebuild** nhóm/cửa sổ bị ảnh hưởng. Không thể lấy trung bình cũ rồi “trừ trung bình của bản ghi”.

### Đổi logic không đồng nghĩa tăng revision nguồn

Một record có thể vẫn là `sourceRevision = 3` nhưng phiên bản pipeline mới phân loại nó khác vì bảng mapping đã đổi. **`sourceRevision` và `transformationVersion` là hai trục phiên bản khác nhau.** Upsert chỉ dựa vào revision nguồn không thể tự cập nhật lại mọi kết quả khi logic thay đổi. Khi backfill do đổi quy tắc, thường cần tạo output theo phiên bản logic mới và đối chiếu trước khi publish.

## 7. Java 17: minh họa backfill hợp nhất theo revision và cập nhật lại tổng

Ví dụ mô phỏng một tập bản ghi lịch sử và những thay đổi đến trong lúc backfill. Mỗi bản ghi có `eventId` duy nhất, `sourceRevision` tăng theo ID, ngày nghiệp vụ, danh mục, số tiền cent và cờ xóa. Hợp đồng giả định:

1. Với một `eventId`, revision lớn hơn luôn mới hơn; revision bằng nhau phải mang **cùng payload nghiệp vụ**.
2. Tombstone chứa ID và revision, được giữ để chặn phiên bản cũ xuất hiện lại.
3. Bản ghi không xóa có `businessDate` và `categoryCode` hợp lệ; `amountCents` không âm.
4. Mỗi bản ghi cuối cùng không xóa đóng góp đúng một lần vào `(businessDate, categoryCode)`.
5. Toàn bộ thay đổi trong một batch được áp lên **bản sao state**, chỉ trả về state mới khi batch thành công; không mô phỏng transaction với nguồn/sink bên ngoài.

```java
import java.time.LocalDate;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class IncrementalBackfillDemo {
    record Fact(
            String eventId,
            long sourceRevision,
            LocalDate businessDate,
            String categoryCode,
            long amountCents,
            boolean deleted
    ) {}

    record GroupKey(LocalDate day, String categoryCode) {}

    record State(
            Map<String, Fact> latestById,
            Map<GroupKey, Long> totalCentsByGroup
    ) {
        State {
            latestById = Map.copyOf(latestById);
            totalCentsByGroup = Map.copyOf(totalCentsByGroup);
        }

        static State empty() {
            return new State(Map.of(), Map.of());
        }
    }

    static void validate(Fact fact) {
        if (fact == null || fact.eventId() == null
                || fact.eventId().isBlank()
                || fact.sourceRevision() <= 0) {
            throw new IllegalArgumentException("ID/revision không hợp lệ");
        }
        if (!fact.deleted()
                && (fact.businessDate() == null
                    || fact.categoryCode() == null
                    || fact.categoryCode().isBlank()
                    || fact.amountCents() < 0)) {
            throw new IllegalArgumentException(
                    "Bản ghi chưa xóa có dữ liệu không hợp lệ");
        }
    }

    static void adjust(
            Map<GroupKey, Long> totals, Fact fact, boolean add
    ) {
        if (fact.deleted()) return;

        GroupKey key = new GroupKey(
                fact.businessDate(), fact.categoryCode());
        long previous = totals.getOrDefault(key, 0L);
        long next = add
                ? Math.addExact(previous, fact.amountCents())
                : Math.subtractExact(previous, fact.amountCents());
        if (next == 0L) {
            totals.remove(key);
        } else {
            totals.put(key, next);
        }
    }

    static State applyBatch(State current, List<Fact> changes) {
        Map<String, Fact> latest = new HashMap<>(current.latestById());
        Map<GroupKey, Long> totals =
                new HashMap<>(current.totalCentsByGroup());

        for (Fact incoming : changes) {
            validate(incoming);
            Fact old = latest.get(incoming.eventId());
            if (old != null) {
                if (incoming.sourceRevision() < old.sourceRevision()) {
                    continue; // Lịch sử cũ, không hồi sinh record.
                }
                if (incoming.sourceRevision() == old.sourceRevision()) {
                    if (!incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Cùng revision nhưng payload khác nhau");
                    }
                    continue; // Retry trùng, không tính thêm.
                }
                adjust(totals, old, false); // Rút đóng góp cũ.
            }

            adjust(totals, incoming, true); // Thêm bản mới nếu chưa xóa.
            latest.put(incoming.eventId(), incoming);
        }
        return new State(latest, totals);
    }

    static Fact fact(
            String id, long revision, String day,
            String category, long cents
    ) {
        return new Fact(
                id, revision, LocalDate.parse(day),
                category, cents, false);
    }

    static void printTotals(State state) {
        Comparator<GroupKey> byDayAndCategory =
                Comparator.comparing(GroupKey::day)
                        .thenComparing(GroupKey::categoryCode);
        Map<GroupKey, Long> sorted = new TreeMap<>(byDayAndCategory);
        sorted.putAll(state.totalCentsByGroup());
        sorted.forEach((key, cents) ->
                System.out.println(key.day() + " | "
                        + key.categoryCode() + " | " + cents));
    }

    public static void main(String[] args) {
        List<Fact> historical = List.of(
                fact("E-01", 1, "2026-11-27", "PHONE", 1000),
                fact("E-02", 1, "2026-11-27", "LAPTOP", 2000),
                fact("E-03", 1, "2026-11-28", "PHONE", 500)
        );

        // Những thay đổi có thể đến trong lúc backfill,
        // bao gồm sửa, xóa, record mới và replay bản cũ.
        List<Fact> catchUp = List.of(
                fact("E-01", 2, "2026-11-27", "PHONE", 1200),
                new Fact("E-02", 2, null, null, 0, true),
                fact("E-04", 1, "2026-11-28", "PHONE", 700),
                fact("E-03", 2, "2026-11-27", "LAPTOP", 500),
                fact("E-01", 2, "2026-11-27", "PHONE", 1200),
                fact("E-01", 1, "2026-11-27", "PHONE", 1000)
        );

        State afterHistory = applyBatch(State.empty(), historical);
        State afterCatchUp = applyBatch(afterHistory, catchUp);
        printTotals(afterCatchUp);
    }
}
```

Kết quả:

```text
2026-11-27 | LAPTOP | 500
2026-11-27 | PHONE  | 1200
2026-11-28 | PHONE  | 700
```

Tổng cuối bằng **2.400 cent**. Giải thích theo từng thay đổi:

- Ban đầu lịch sử có tổng `1.000 + 2.000 + 500 = 3.500` cent.
- E-01 được sửa từ 1.000 thành 1.200: tổng tăng 200.
- E-02 bị xóa: tổng giảm 2.000; **tombstone revision 2** vẫn được giữ.
- E-04 xuất hiện: tổng tăng 700.
- E-03 chuyển từ nhóm `(2026-11-28, PHONE)` sang `(2026-11-27, LAPTOP)`; tổng toàn bộ không đổi nhưng **hai nhóm** thay đổi.
- E-01 revision 2 bị gửi lại: không cộng thêm.
- E-01 revision 1 đến muộn sau đó: không ghi đè revision 2.

Vì vậy `3.500 + 200 - 2.000 + 700 = 2.400`. Mỗi nhóm cuối chỉ chứa đóng góp của **bản còn hiệu lực có revision lớn nhất** theo hợp đồng.

### Giới hạn của ví dụ

Ví dụ dùng `Map<String, Fact>` trong RAM để giải thích thuật toán. Nó **chưa** có kết nối CDC, giao dịch database, lưu bền vững checkpoint, phối hợp nhiều worker, retention tombstone hoặc xuất sink. Những yêu cầu ấy phải được triển khai ở hệ thống thật.

Đặc biệt:

- Revision chỉ có ý nghĩa nếu nguồn cung cấp **thứ tự tin cậy cho cùng eventId**. Một timestamp do các máy khác nhau sinh ra không mặc định là revision đơn điệu.
- `State.applyBatch()` là một phép chuyển đổi trong bộ nhớ; nó không bảo đảm atomic giữa state mới, offset nguồn và database đích.
- State `latestById` tăng theo số ID khác nhau; trong stream vô hạn cần state store/retention và chính sách tombstone, không giữ mãi trên heap.
- Khi schema hoặc logic phân loại thay đổi mà `sourceRevision` không đổi, phải tính lại báo cáo bằng version mới của phép chuyển đổi; đoạn demo không làm tự động.
- Nếu một nguồn có hai bản cùng revision nhưng nội dung khác nhau, code báo lỗi để tránh chọn bản theo thứ tự đến. Không tiếp tục cộng tiền bằng một lựa chọn ngẫu nhiên.
- Tiền là `long` cent chỉ để minh họa phép tổng; dữ liệu tài chính thật có thể cần currency/unit và `BigDecimal`, cùng kiểm tra overflow.

## 8. Backfill trong database: staging và upsert có điều kiện

Ví dụ minh họa kiểu SQL **PostgreSQL** cho bảng fact cập nhật theo phiên bản nguồn:

```sql
-- Bảng staging đã được chuẩn hóa và kiểm tra duy nhất:
-- mỗi (source_system, event_id) có đúng một bản cuối
-- trong đợt áp dụng, và có source_revision tin cậy.

INSERT INTO canonical_event AS current_event (
    source_system,
    event_id,
    source_revision,
    business_date,
    category_code,
    amount_cents,
    is_deleted
)
SELECT
    source_system,
    event_id,
    source_revision,
    business_date,
    category_code,
    amount_cents,
    is_deleted
FROM backfill_staging
WHERE TRUE
ON CONFLICT (source_system, event_id)
DO UPDATE SET
    source_revision = EXCLUDED.source_revision,
    business_date = EXCLUDED.business_date,
    category_code = EXCLUDED.category_code,
    amount_cents = EXCLUDED.amount_cents,
    is_deleted = EXCLUDED.is_deleted
WHERE current_event.source_revision < EXCLUDED.source_revision;
```

Điều kiện `ON CONFLICT` cần một **unique constraint hoặc unique index** tương ứng. Trước khi chạy, staging phải có **tối đa một dòng cho mỗi khóa** trong cùng lệnh: PostgreSQL có thể báo lỗi khi một `INSERT ... ON CONFLICT DO UPDATE` cố cập nhật một dòng đích nhiều lần trong một statement.

Quy trình ở tầng chuẩn bị phải phát hiện hai payload khác nhau có cùng `sourceRevision` thay vì bỏ qua âm thầm. Câu lệnh trên chỉ chặn revision cũ ghi đè revision mới; **không tự phát hiện mọi bất đồng dữ liệu cùng revision**.

Lưu tombstone dưới dạng `is_deleted = TRUE` và revision mới giúp chặn một snapshot lịch sử cũ làm “sống lại” dòng đã bị xóa. Không tự xóa mọi tombstone ngay sau khi áp CDC: nếu snapshot/backfill cũ còn có thể đến, thiếu tombstone có thể khiến một bản cũ được insert trở lại.

### Ghi fact đúng chưa đồng nghĩa aggregate đúng

Nếu bảng `canonical_event` thay đổi từ 1.000 lên 1.200, một bảng daily sales materialized đã cộng 1.000 trước đó **chưa tự chuyển thành 1.200**, trừ khi có logic cập nhật phù hợp. Có hai hướng:

1. **Rebuild theo partition/nhóm bị ảnh hưởng:** đọc các fact cuối cùng còn hiệu lực và tính lại sum/count, rồi publish kết quả thay thế.
2. **Incremental delta:** biết phiên bản cũ/new và áp `-old + new` trong transaction hoặc cơ chế idempotent phù hợp, đảm bảo mỗi thay đổi góp đúng một lần.

Ví dụ SQL dựng lại subtotal từ fact đã hợp nhất:

```sql
-- Đọc từ ảnh chụp dữ liệu / transaction nhất quán.
SELECT
    business_date,
    category_code,
    COUNT(*) AS event_count,
    SUM(amount_cents) AS total_cents
FROM canonical_event
WHERE is_deleted = FALSE
  AND business_date >= DATE '2026-11-27'
  AND business_date < DATE '2026-11-29'
GROUP BY business_date, category_code;
```

**Không nên** `DELETE` kết quả cũ rồi `INSERT` từng phần trong khi người dùng đang đọc nếu hệ lưu trữ không hỗ trợ transaction hoặc versioned publication. Sử dụng staging và chuyển đổi phiên bản theo cơ chế được hệ đích hỗ trợ.

## 9. Backfill do đổi quy tắc: khi nào phải rebuild toàn phạm vi?

Một pipeline đổi hàm chuẩn hóa `categoryAlias` hoặc bảng đối chiếu mã danh mục. Không có event nguồn mới; `sourceRevision` của tất cả event vẫn giữ nguyên. Nhưng một số giao dịch trước đây nhóm vào `OTHER` giờ phải nhóm vào `PHONE`.

Nếu chỉ chạy incremental dựa trên CDC mới, dữ liệu lịch sử **không được sửa**. Hướng đúng thường là:

1. Chốt phạm vi bị ảnh hưởng: tất cả event dùng alias đó trong khoảng hiệu lực mapping.
2. Chọn phiên bản logic mới, mapping snapshot và các dữ liệu tham chiếu cần thiết.
3. Tái xử lý từ **dữ liệu gốc đáng tin cậy** hoặc từ fact đủ thông tin để biến đổi lại.
4. Ghi vào bảng/partition đầu ra version mới; đối chiếu số lượng và tổng tiền ở cùng phạm vi.
5. Publish atomically hoặc chuyển pointer theo quy tắc, không trộn phiên bản vào cùng một báo cáo.

**Điều kiện ảnh hưởng có thể rộng hơn một partition:** nếu một bản sửa làm đổi `eventTime` từ ngày 27 sang ngày 28, phải tính lại **cả ngày 27 và ngày 28**. Nếu đổi mapping theo lịch sử hiệu lực, một sự kiện cũ có thể bị đổi nhóm dù không có CDC event nào của chính nó.

Đừng lẫn lộn **tính lại cùng dữ liệu theo logic mới** với **xử lý bản ghi source revision mới**. Cả hai có thể xảy ra trong cùng chiến dịch backfill, nhưng cần kiểm tra và version riêng.

## 10. Cắt lát phạm vi lịch sử và điều phối công việc

Backfill nhiều tháng thường phải chia nhỏ để kiểm soát tài nguyên và có thể retry:

| Cách chia | Ví dụ | Điểm cần chú ý |
|---|---|---|
| Theo ngày/tháng event time | `[2026-10-01, 2026-10-02)` | Event đến muộn hoặc đổi ngày cần cập nhật partition cũ |
| Theo khoảng khóa ID | `eventId` từ A đến F | Phù hợp khi khóa có phân bố đều; cần ranh giới không chồng lấn |
| Theo partition nguồn | CDC partition 0–N, file bucket | Phải lưu tiến độ riêng, tránh bỏ khoảng chưa quét |
| Theo tenant/nguồn | POS miền A, POS miền B | Khóa dedup có thể trùng giữa tenant; cần namespace đầy đủ |
| Theo shard + ngày | `(day, hash(eventId) mod P)` | Hỗ trợ song song nhưng cần hợp nhất kết quả đúng |

**Chia phạm vi không đồng nghĩa chia độc lập được mọi phép tính.** Nếu khử trùng lặp theo ID trên cả hai ngày, xử lý mỗi ngày độc lập có thể đếm một sự kiện hai lần. Nếu join theo khoảng hiệu lực hoặc session window vượt ranh giới ngày, các partition cần thêm **overlap** hoặc state đầu/cuối; sau đó phải tránh xuất trùng phần overlap.

### Ranh giới và checkpoint

Dùng khoảng **nửa mở** `[start, end)` để hai lát liên tiếp không chồng lấn:

```text
Ngày 1: [2026-11-27T00:00Z, 2026-11-28T00:00Z)
Ngày 2: [2026-11-28T00:00Z, 2026-11-29T00:00Z)
```

Nếu hợp đồng ngày sử dụng múi giờ Việt Nam hoặc timezone theo khách hàng, phải tính ranh giới theo `ZoneId` tương ứng rồi đổi về `Instant` khi cần. Không mặc định mọi ngày đều dài chính xác 24 giờ ở các múi giờ có chuyển đổi DST.

Một manifest cho từng lát có thể ghi:

```text
backfillRunId
sourceId / snapshotId / sourcePosition
rangeStart, rangeEnd, timezone
transformationVersion, mappingVersion
targetVersion / outputPartition
attempt, status, rowCount, checksum/summary
completedAt
```

Chỉ đánh dấu `COMPLETED` cho lát khi phần dữ liệu và kết quả ghi đã được xác nhận theo hợp đồng. Nếu worker chết sau khi ghi nhưng trước khi đánh dấu thành công, lần chạy lại phải **không nhân đôi kết quả**.

## 11. Batch, streaming và hệ phân tán

### 11.1. Batch

Với batch, có thể chốt snapshot nguồn và xử lý phạm vi theo thứ tự, lưu checksum/count theo partition. Các tác vụ backfill nên có `backfillRunId` và **đầu ra idempotent**: retry cùng một lát phải thay thế cùng một phiên bản, không append thêm một phần nữa vào bảng đang sử dụng.

Nếu backfill đọc nhiều file, đừng dựa vào thứ tự liệt kê thư mục để quyết định record nào mới nhất; cần khóa và nguồn phiên bản. Nếu tính toán bằng Java Stream API, `groupingBy` và `sum` chỉ là các phép tổng hợp trong JVM; để xử lý dữ liệu lớn, cần đọc theo phần hoặc dùng hệ phân tán phù hợp.

### 11.2. Streaming đang hoạt động

Luồng live tiếp tục nhận sự kiện trong khi backfill chạy. Điểm cần bảo vệ là **ranh giới chồng lấn** giữa dữ liệu lịch sử và thay đổi mới:

- Lấy một snapshot nhất quán với CDC position nếu nền tảng hỗ trợ.
- Giữ hoặc replay mọi thay đổi sau vị trí snapshot và áp theo revision tin cậy.
- Với sự kiện đến muộn, cập nhật đúng cửa sổ event time theo chính sách late data; kết quả có thể cần upsert/retraction.
- Khi logic chuyển đổi thay đổi, phối hợp phiên bản mới ở backfill và live; tránh việc backfill v2 chạy sau nhưng live vẫn ghi v1 vào đích v2.
- Chỉ chuyển traffic sau khi state/offset của live đã được khôi phục hoặc đồng bộ đúng theo version mới.

Watermark dùng để quản lý tiến độ **event time** và thời điểm có thể chốt cửa sổ; nó **không thay thế offset CDC** để chứng minh đã đọc đủ mọi thay đổi nguồn. Một sự kiện có `eventTime` cũ nhưng mới phát sinh trong CDC cần được phân loại theo chính sách lịch sử, không tự coi là đã có trong snapshot.

### 11.3. Phân tán

Trong hệ nhiều worker:

- Phân chia khóa nhất quán để mọi revision của một entity được hợp nhất có kiểm soát.
- Sử dụng partition/checkpoint riêng, không dùng một biến `lastProcessedTimestamp` chung để suy tiến độ tất cả nguồn.
- Đảm bảo đầu ra từng lát có thể **commit một lần theo hiệu lực** hoặc replace idempotent.
- Giữ ràng buộc `sourceRevision` ở nơi lưu cuối, không chỉ trong bộ nhớ worker.
- Đo độ lệch khóa, độ nở join, spill và áp lực lên database khi nạp lịch sử.
- Khi đổi số worker, bảo toàn mapping khóa/state và khả năng retry những lát chưa hoàn thành.

Việc tăng số worker không tự giảm thời gian backfill nếu nguồn chỉ cho số kết nối hoặc throughput hạn chế. Một job đọc lại nhiều tháng có thể ảnh hưởng luồng live nếu quét bảng nguồn, chiếm I/O hoặc bão hòa sink.

## 12. Điều tiết tải, giới hạn trạng thái và backpressure

Backfill chạy càng nhanh càng tốt **không phải lúc nào cũng là mục tiêu**. Nếu nó làm luồng live bị chậm hoặc database sản xuất hết connection, hệ thống có thể tạo thêm backlog và mất SLA.

| Nguồn tải | Biện pháp |
|---|---|
| Đọc database nguồn | Giới hạn query concurrency, scan theo range có index, đọc replica/snapshot nếu phù hợp |
| Network và shuffle | Chia partition hợp lý, partial aggregation, giới hạn batch byte |
| Bảng tham chiếu | Dùng snapshot/cache có phiên bản, tránh N+1 remote lookup |
| Sink | Giới hạn write concurrency, batch/upsert theo khóa, kiểm tra deadlock/transaction |
| State dedup/aggregate | Đặt TTL/retention theo hợp đồng, state backend phù hợp, đo cardinality |
| Streaming live | Ưu tiên tài nguyên cho đường live, theo dõi consumer lag và watermark |
| Retry khi lỗi | Exponential backoff có jitter, giới hạn attempt, tránh retry storm |

Nếu backfill quá lớn để giữ mọi `eventId` trên heap, hãy đưa state vào storage bền vững có index hoặc phân vùng có kiểm soát. Dọn tombstone và metadata revision chỉ khi có bằng chứng rằng không còn backfill/replay cũ có thể ghi lại bản thấp hơn; việc tiết kiệm bộ nhớ không được biến một record đã xóa thành record mới.

### Ước lượng dung lượng

Nếu phải đọc lại `N` sự kiện và tốc độ xử lý an toàn là `r` sự kiện/giây, thời gian chạy lý tưởng tối thiểu phụ thuộc `N/r`, chưa tính join, network, retry, checkpoint và publish. Dung lượng state có thể tăng theo số **khóa riêng biệt**, không chỉ theo số batch đang đọc. Cần đo độ phân biệt khóa, fanout join, dung lượng WAL/CDC giữ trong lúc catch-up và backlog sau khi giảm tốc độ.

## 13. Kiểm chứng sau backfill

### 13.1. Bất biến về tập bản ghi

Với mô hình latest-revision và tombstone, gọi `E` là tập ID phân biệt đã quan sát trong phạm vi và `latest(e)` là bản có revision lớn nhất hợp lệ của ID `e`. Khi dữ liệu đã catch-up đầy đủ:

```text
expectedActiveFacts
  = { latest(e) | e thuộc E và latest(e).deleted = false }

expectedTotals[group]
  = SUM(contribution(fact) cho mỗi fact thuộc expectedActiveFacts
        và thuộc group)
```

Đối với một bảng fact cập nhật, không nên chỉ kiểm tra `rowCount` vì tombstone có thể vẫn được lưu để ngăn hồi sinh. Phân biệt **tổng số khóa/version được giữ để phục hồi** với **số fact đang hoạt động có thể góp báo cáo**.

### 13.2. Đối chiếu tổng hợp

Cho cùng phạm vi và cùng phiên bản logic:

```text
Aggregate(rebuild từ latest active facts)
   == Aggregate(sau khi áp các thay đổi delta)
```

Trong ví dụ Java:

```text
Historical total: 3.500 cent
Corrected total:  2.400 cent

27/11 LAPTOP:  500 cent
27/11 PHONE:  1.200 cent
28/11 PHONE:    700 cent
Tổng:         2.400 cent
```

Nếu hai phía khác nhau, kiểm tra bản ghi bị loại, xung đột revision, tombstone, thay đổi nhóm/ngày, mapping/tỷ giá, duplicate join, offset thiếu và chính sách rounding. Với số tiền nhiều currency, chỉ đối chiếu tổng trong **cùng currency hoặc cùng hệ quy đổi đã xác nhận**.

### 13.3. Bộ test cần có

| Tình huống | Kỳ vọng |
|---|---|
| Chạy cùng một lát hai lần | Kết quả nghiệp vụ không thay đổi |
| Snapshot cũ chồng lấn CDC mới | Latest revision được giữ, không mất update |
| Bản revision thấp đến sau revision cao | Không ghi đè bản mới |
| Cùng revision nhưng payload khác | Báo xung đột; không tự chọn |
| Tombstone đến trước bản lịch sử cũ | Bản lịch sử không hồi sinh record |
| Correction đổi amount | Trừ đóng góp cũ, cộng số mới |
| Correction đổi ngày/danh mục | Trừ nhóm cũ và cộng nhóm mới |
| Một change đến nhiều lần do retry | Chỉ ảnh hưởng tổng một lần |
| Backfill bị lỗi giữa batch | Chạy lại từ checkpoint/manifest, không append trùng |
| Logic v1 và v2 khác nhau | Dựng output v2 riêng, không dùng sourceRevision giả tạo |
| Event đến muộn thuộc cửa sổ đã công bố | Xử lý theo late-data policy và điều chỉnh sink nếu được phép |
| Join bảng mapping một-nhiều bất ngờ | Chặn/đối soát fanout trước aggregate |
| Kết quả đọc từ hai phiên bản | Không trộn dữ liệu report_v1/report_v2 trong một câu trả lời |
| Tăng/giảm số worker | Retry và keyed state bảo toàn kết quả |
| CDC bị rơi log do retention | Phát hiện khoảng trống, không tuyên bố catch-up thành công |

### 13.4. Quan sát vận hành

Các metric thiết yếu:

- `backfill_rows_scanned`, `rows_valid`, `rows_rejected` và `partitions_completed`.
- `cdc_lag`, `source_offsets`, `last_completed_checkpoint` và tuổi snapshot nguồn.
- `upsert_inserted`, `upsert_updated`, `stale_revision_ignored`, `duplicate_revision_ignored` và `revision_conflict`.
- `tombstones_seen`, `late_events`, `retractions_applied` và `aggregate_diff`.
- Lưu lượng và độ trễ của job live trong khi backfill chạy; queue backlog, DB I/O, write latency, state size.
- Phiên bản logic/mapping ở từng worker, số partition staging đã xác minh và trạng thái publish.

Không sử dụng từng `eventId` làm nhãn metric vì cardinality quá cao. Khi cần điều tra một ID cụ thể, dùng audit log hoặc truy vấn có kiểm soát quyền truy cập.

## 14. Phương án phát hành và rollback

Một kế hoạch triển khai có thể gồm:

1. **Prepare:** mô tả lỗi/phạm vi, đo dữ liệu ảnh hưởng, chốt schema và version; xác nhận nguồn có lịch sử/CDC đủ để replay.
2. **Build:** tạo staging/report v2, chạy backfill theo lát, ghi checkpoint và thống kê từng lát.
3. **Catch-up:** tiếp nhận CDC từ ranh giới nguồn, merge theo revision/tombstone, kiểm tra backlog về mức chấp nhận được.
4. **Validate:** so sánh fact mới và aggregate với snapshot nguồn và kết quả kỳ vọng; điều tra chênh lệch có nguyên nhân.
5. **Publish:** chuyển truy vấn/người dùng sang version mới qua thao tác có ranh giới rõ ràng; đồng bộ writer live.
6. **Monitor:** theo dõi dữ liệu mới và sự kiện muộn, số liệu v1/v2 trong giai đoạn kiểm soát.
7. **Rollback:** nếu sai, quay pointer về output cũ **chỉ khi** bản cũ vẫn còn được cập nhật hoặc có thể catch-up đúng; không coi rollback là đổi tên bảng đơn giản nếu live writes đã đổi hướng.
8. **Retire:** sau thời gian theo dõi và retention, mới dọn staging/checkpoint/phiên bản cũ theo chính sách.

**Khi không thể publish nguyên tử:** phải đặt pipeline downstream vào chế độ đọc version rõ ràng, hoặc có cơ chế ngăn người dùng nhìn thấy kết quả nửa cũ nửa mới. Cần nêu rõ giới hạn nhất quán mà hệ đích thực sự hỗ trợ.

## 15. Sai lầm thường gặp

1. **Đọc lịch sử rồi append vào bảng aggregate.** Bản ghi cũ đã tính bị cộng lần nữa.
2. **Chỉ dùng `eventTime` để chuyển giao lịch sử–live.** Bỏ các cập nhật đến muộn có event time cũ.
3. **Không giữ CDC position ứng với snapshot nguồn.** Có thể tạo khoảng trống giữa backfill và live.
4. **Ghi đè bản mới bằng bản lịch sử cũ.** Upsert không có revision hoặc thứ tự nguồn đáng tin cậy.
5. **Xóa tombstone quá sớm.** Dữ liệu cũ chạy bù làm hồi sinh bản đã xóa.
6. **Chỉ cộng bản sửa vào tổng.** Không trừ đóng góp trước đó.
7. **Quên nhóm cũ khi bản ghi đổi ngày hoặc danh mục.** Một nhóm bị giữ dư và nhóm mới được cộng thêm.
8. **Cho rằng mọi phép đo hỗ trợ phép trừ delta.** Distinct, percentile, join phức tạp có thể cần rebuild.
9. **Dùng `sourceRevision` để đánh dấu đổi logic pipeline.** Không tái xử lý đúng những record không đổi ở nguồn.
10. **Backfill vào bảng production trực tiếp rồi để người dùng đọc giữa chừng.** Kết quả có thể nửa cũ nửa mới.
11. **Chia ngày độc lập dù dedup/join/cửa sổ vượt ranh giới.** Bỏ state cần thiết hoặc tính trùng overlap.
12. **Tăng song song vô hạn để “chạy nhanh hơn”.** Gây nghẽn database, live stream và sink.
13. **Chỉ kiểm tra job thành công mà không kiểm tra dữ liệu.** Dữ liệu trùng/thiếu vẫn được publish.
14. **Không lưu version mapping/FX/rule.** Backfill không thể tái lập hoặc so với báo cáo cũ.
15. **Rollback mà không xét writer live.** Bản cũ đã ngừng cập nhật có thể thiếu các sự kiện mới nhất.

## 16. Bài tập vận dụng

**Bài 1 — Ranh giới snapshot/CDC.** Một snapshot nguồn được chốt ở LSN C, job backfill mất 3 giờ. Trong khoảng đó có thêm 20.000 cập nhật và 500 thao tác xóa. Hãy mô tả cách catch-up để không bỏ những thay đổi này, đồng thời giải thích vì sao chỉ dùng `eventTime >= thời điểm chốt` chưa đủ.

**Bài 2 — Upsert có revision.** E-01 phiên bản 2 đã được ghi vào bảng đích. Worker backfill gửi E-01 phiên bản 1 sau đó. Hãy nêu điều kiện cập nhật đúng và điều gì xảy ra nếu nguồn không có revision đáng tin cậy.

**Bài 3 — Tombstone.** E-02 bị xóa ở revision 5. Một snapshot cũ chứa E-02 revision 3 được nạp muộn. Vì sao phải giữ thông tin xóa và revision, thay vì chỉ xóa vật lý E-02 khỏi bảng đích?

**Bài 4 — Tính lại tổng.** Một giao dịch PHONE 1.000 cent ở ngày 27 được sửa thành LAPTOP 1.400 cent ở ngày 28. Hãy liệt kê các thay đổi cần thực hiện với hai nhóm và các cấp subtotal liên quan; nêu rủi ro nếu chỉ cộng 1.400 vào ngày 28.

**Bài 5 — Backfill logic mới.** Quy tắc chuẩn hóa của danh mục `"DT"` đổi từ OTHER sang PHONE nhưng sourceRevision không thay đổi. Thiết kế cách backfill v2 để các đơn cũ được phân loại lại và báo cáo không trộn v1/v2.

**Bài 6 — Retry.** Job xử lý lát `[2026-11-27, 2026-11-28)`, ghi một nửa output rồi chết trước khi đánh dấu hoàn tất. Hãy đề xuất cơ chế staging/transaction/replace để retry an toàn, cùng các trường cần lưu trong manifest.

**Bài 7 — Streaming.** Một late event có event time ở cửa sổ đã công bố, được ingest sau hai ngày. Khi nào hệ thống nên cập nhật kết quả, khi nào đưa vào đối soát riêng? Những điều kiện về watermark, allowed lateness và chính sách báo cáo phải được xác định trước?

**Bài 8 — Tài nguyên.** Một chiến dịch cần nạp 500 triệu bản ghi trong khi consumer live chỉ có biên CPU/I/O nhỏ. Hãy thiết kế giới hạn số worker, batch size, tốc độ ghi, ưu tiên live, checkpoint và cảnh báo; giải thích vì sao tối đa hóa throughput backfill không luôn tối ưu.

**Bài 9 — Kiểm chứng.** Một đợt backfill có 1 triệu ID nguồn, 950.000 fact còn hoạt động sau khi chọn revision cuối, 50.000 tombstone. Hãy phân biệt số khóa trong state với số fact được tổng hợp, thiết kế các bất biến và cách so tổng với một phép rebuild độc lập.

**Bài 10 — Phân vùng.** Hai job xử lý hai ngày liên tiếp, nhưng cùng `eventId` có revision mới đổi `businessDate` từ ngày trước sang ngày sau. Tại sao không được chỉ rebuild ngày sau? Cần làm gì để sửa cả đầu ra ngày trước?

## 17. Ghi nhớ

**Backfill không đơn thuần là “chạy lại dữ liệu cũ”.** Đó là một quá trình đưa lịch sử và luồng thay đổi mới về **một trạng thái cuối nhất quán**, rồi công bố kết quả đã kiểm chứng. Thiết kế đúng cần khóa và revision nguồn, snapshot gắn với CDC position, xử lý overlap, tombstone, correction và ranh giới thời gian; đồng thời phân biệt rõ **phiên bản dữ liệu nguồn** với **phiên bản logic chuyển đổi**.

Trong module DATA_PROCESSING, dữ liệu lịch sử có thể tác động đến mọi công đoạn: chuẩn hóa mã, lọc, dedup, join, groupBy, tổng hợp và cửa sổ event time. Hãy ưu tiên **staging + kiểm chứng + publish có kiểm soát**, hoặc **delta idempotent** khi có đủ state và cơ chế transaction. Giới hạn tài nguyên để không làm nghẽn luồng live, lưu checkpoint từng phạm vi, và kiểm chứng bằng phép **rebuild độc lập từ latest active facts**. Chỉ coi một chiến dịch backfill hoàn thành khi không còn khoảng trống nguồn, không có đóng góp bị cộng trùng, kết quả sau publish có thể đối soát và kế hoạch khôi phục/rollback đã được xác nhận.
