# Phân biệt tiếp tục công việc với chạy lại toàn bộ

> **Lỗi và khôi phục · DATA_PROCESSING** — Một pipeline đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp có thể bị ngắt bởi lỗi mạng, crash JVM, task chậm, thiếu tài nguyên hoặc lỗi sink. Sau khi phục hồi, có hai hướng thường được nhắc đến: **tiếp tục công việc (resume)** từ một điểm đã ghi nhận đáng tin cậy, hoặc **chạy lại toàn bộ (full rerun/rebuild)** từ một tập nguồn đã xác định. Hai hướng không chỉ khác nhau ở số lượng bản ghi phải tính; chúng có yêu cầu riêng về **checkpoint, trạng thái trung gian, phiên bản nguồn, tính lặp an toàn, quyền công bố và đối soát kết quả**. Trong module **DATA_PROCESSING**, từ Java Collections/Stream API đến batch, streaming và xử lý phân tán, phục hồi đúng nghĩa phải giữ nguyên kết quả nghiệp vụ dù dữ liệu, worker và thứ tự xử lý thay đổi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **retry một bước**, **resume một run**, **replay một đoạn nguồn**, **restart một operator** và **rerun toàn bộ một generation**.
2. Phân biệt ba phạm vi: **đầu vào đã đọc**, **công việc đã commit bền vững** và **kết quả đã công bố**; không lấy một cờ `done` hoặc một offset làm bằng chứng đầy đủ.
3. Xác định khi nào có thể **tái sử dụng partial/checkpoint** và khi nào buộc phải **chạy lại từ nguồn**.
4. Thiết kế checkpoint chứa đúng trạng thái, source position, manifest, thuật toán, tham chiếu, schema và metadata phục hồi cần thiết.
5. Nhận biết những cửa sổ crash dễ gây **bỏ sót** hoặc **cộng trùng** nếu resume hay rerun không có idempotency.
6. Xây dựng mô hình **staging → accept partition → reconcile → publish generation** để một run không vô tình hiển thị báo cáo thiếu dữ liệu.
7. Hiểu vì sao **full rerun không được cộng thêm đầu ra mới vào đầu ra cũ**; cần generation riêng và chuyển phiên bản công bố an toàn.
8. Viết ví dụ Java 17 mô phỏng lỗi sau khi lưu partial, tiếp tục với những partition chưa hoàn tất và chạy lại toàn bộ trên một generation mới.
9. Liên hệ các nguyên tắc với batch, micro-batch, streaming, CDC, watermark, state TTL, backpressure, retry và xử lý phân tán.
10. Thiết lập phép kiểm chứng để hai con đường phục hồi cho **cùng kết quả trên cùng snapshot và hợp đồng**, không đếm lại sự kiện hoặc nhân doanh thu.

## 2. “Tiếp tục” và “chạy lại toàn bộ” khác nhau ở đâu?

Giả sử job được giao bốn partition dữ liệu nguồn:

```text
Manifest S42:
  P0 → dữ liệu 1
  P1 → dữ liệu 2
  P2 → dữ liệu 3
  P3 → dữ liệu 4

Tình trạng khi lỗi:
  P0: completed + partial accepted
  P1: partial đã ghi bền vững, chưa được accept
  P2: chưa xử lý
  P3: chưa xử lý
```

**Resume:** khôi phục tiến độ đáng tin cậy, giữ P0 đã hoàn tất, **xác thực và chấp nhận partial P1 nếu nó đã được lưu nguyên vẹn**, rồi chỉ tính P2 và P3. Không cần đọc và tính lại mọi dữ liệu nguồn nếu các điều kiện tái sử dụng vẫn hợp lệ.

**Full rerun:** khởi tạo một **run/generation mới**, đọc lại **toàn bộ P0..P3** theo một snapshot/manifest được lựa chọn, tính lại mọi partial và chỉ công bố khi đã đối soát đầy đủ. Không trộn output chưa hoàn tất của run cũ vào run mới khi không có giao thức tương thích rõ ràng.

| Tiêu chí | Resume | Full rerun / rebuild |
|---|---|---|
| Điểm bắt đầu | Checkpoint, cursor hoặc partial bền vững đã xác minh | Đầu phạm vi nguồn/snapshot của generation mới |
| Phần việc lặp lại | Chỉ phần chưa commit hoặc cần replay từ checkpoint | Toàn bộ phạm vi mục tiêu |
| State có thể tái sử dụng | Có, **nếu** đúng phiên bản và nhất quán | Thường xây mới để tránh trộn semantics cũ |
| Tham chiếu/thuật toán | Phải giữ hợp đồng tương thích với checkpoint | Có thể đổi, nhưng cần generation/contract mới |
| Giá thành xử lý | Thường thấp hơn khi checkpoint còn tốt | Thường cao hơn; hữu ích để sửa lỗi lịch sử |
| Rủi ro chính | Skip nhầm phần chưa commit; reuse state sai/thiếu | Ghi đè/ngược phiên bản; cộng chồng hai lần chạy |
| Điều kiện công bố | Đủ toàn bộ phạm vi bắt buộc và đối soát | Tương tự, với generation mới |
| Ví dụ | Node mất sau khi tính xong 90% lô | Đổi công thức KPI, cần tính lại toàn bộ tháng |

**Không được quyết định chỉ từ tên chức năng “Resume Job” hay “Restart”.** Một nút Restart có thể chạy lại từ checkpoint, còn một nút Rerun có thể tự lọc ngày/partition. Phải kiểm tra **thật sự đọc nguồn từ đâu, nạp state gì, và sink ghi theo khóa nào**.

## 3. Bốn thao tác thường bị gọi chung là “chạy lại”

### 3.1. Retry một thao tác (*attempt retry*)

Một request enrich khách bị timeout, worker thử lại **cùng thao tác** trong ngân sách thời gian. Nếu request trước đã ghi side effect bên ngoài, cần idempotency key. Retry là một phần nhỏ của pipeline, **không mặc nhiên chạy lại tất cả record**.

### 3.2. Replay một đoạn nguồn

Consumer đọc lại từ offset hoặc checkpoint cũ:

```text
checkpoint sourceNextOffset=120
crash sau khi đã thử xử lý offset 124
restart → đọc lại offset 120,121,122,123,124,...
```

Replay có thể làm một số sự kiện được **nhìn thấy nhiều lần**. Nó chỉ an toàn nếu state/sink/điểm commit phối hợp theo giao thức, hoặc các tác động được bảo vệ bằng dedup/idempotency.

### 3.3. Resume một run

Một batch đã có partial được accept có thể chỉ chạy lại partition còn thiếu. Một streaming operator có thể restore state và tiếp tục sau checkpoint. Dù hình thức khác nhau, ý nghĩa chung là **tái sử dụng trạng thái đã được chứng minh hợp lệ**, thay vì bắt đầu lại mọi thứ.

### 3.4. Full rerun / historical rebuild

Một job mới tính lại **toàn bộ phạm vi đã chọn**, ví dụ báo cáo doanh thu tháng từ object snapshot và log cập nhật. Nó cần input snapshot, reference version, thuật toán, logic dedup và output generation riêng. Nếu công bố thay cho bản cũ, phải có bước cutover có kiểm chứng.

**“At-least-once” của nguồn không phải tên khác của “full rerun”.** Nguồn có thể redeliver vài event quanh checkpoint trong khi pipeline vẫn được xem là resume.

## 4. Điểm phục hồi đáng tin không chỉ là một con số

Một bản ghi:

```text
lastProcessedOffset = 12345
```

không đủ để khẳng định có thể an toàn tiếp tục ở offset 12346. Cần biết:

- Offset đó thuộc **topic/source/partition và phiên bản nguồn** nào?
- Event tương ứng đã được **ghi state** và **ghi output bền vững** chưa?
- Có offset thấp hơn chưa hoàn tất nhưng offset cao hơn đã xong không?
- Tại thời điểm đó, **schema, thuật toán, tham chiếu, time zone, dedup policy** nào được sử dụng?
- Kết quả có bị người khác ghi đè hoặc bị công bố nhiều phiên bản không?

### 4.1. Hợp đồng checkpoint tối thiểu theo ngữ cảnh

| Thành phần | Batch theo manifest | Streaming có state |
|---|---|---|
| Phạm vi nguồn | Run ID, manifest ID, object version/checksum, partition range | Topic/partition/offset, source schema, source snapshot nếu có |
| Điểm tiến độ | Partition đã accept, partial object/attempt winner | Source position nhất quán với checkpoint |
| Trạng thái xử lý | Partial state, nhóm, dedup/validation counters | Keyed state, timer, watermark, event version, dedup state |
| Phụ thuộc | Tham chiếu, model/schema/algorithm version | Tương tự, thêm reference/temporal join state |
| Đầu ra | Staging object, generation, publish pointer | Sink transaction/mutation ID, resultVersion |
| Tính toàn vẹn | Checksum, số dòng, phạm vi, trạng thái commit | Checkpoint status, state backend integrity, transaction outcome |
| Quyền sở hữu | Task attempt, coordinator epoch | Worker/partition ownership, checkpoint/fencing epoch |

**Checkpoint hợp lệ** là một cặp/tập metadata và state có quan hệ nhất quán, không chỉ file `checkpoint.json` tồn tại. File bị ghi dở, thiếu index, hết retention hoặc trỏ đến snapshot khác đều không đủ để resume đúng.

### 4.2. Khác nhau giữa staged, accepted và published

```text
STAGED
  partial tính xong, đã được lưu vào vị trí trung gian.

ACCEPTED
  bộ điều phối đã kiểm tra và quyết định đây là một partial hợp lệ
  của logical partition tương ứng.

READY
  tất cả partition bắt buộc đã accepted, phép tổng hợp và đối soát đạt.

PUBLISHED
  report generation đã được chuyển thành bản hiện hành cho người đọc.
```

Một partial **STAGED** có thể được tái sử dụng nếu đã ghi nguyên vẹn và có bằng chứng hợp lệ; nếu chỉ là file tạm chưa flush/fsync hoặc upload chưa hoàn tất, không nên tự accept. Một run **READY** chưa mặc nhiên đã **PUBLISHED**, bởi publish có thể là transaction/CAS độc lập.

## 5. Khi nào nên resume, khi nào phải rerun?

### 5.1. Ưu tiên resume nếu…

- Lỗi là **tạm thời** (node mất, dịch vụ ngoài timeout, mất kết nối), không phải logic tính sai.
- Input snapshot/manifest và reference version **không đổi**.
- Checkpoint/partial bền vững, đầy đủ, có thể xác minh.
- Chưa đổi schema parser, business rule, event time và group-key semantics.
- Tiến độ nguồn và sink được đồng bộ hoặc idempotent theo hợp đồng.
- Chỉ một phần nhỏ công việc còn thiếu; chi phí tái tính toàn bộ cao.
- Source/stream vẫn giữ đủ dữ liệu để replay đoạn sau checkpoint.

### 5.2. Ưu tiên full rerun hoặc rebuild nếu…

- **Thuật toán đã sai**: ví dụ SUM(order.amount) sau join 1:N gây nhân tiền.
- Chuyển định nghĩa KPI từ gross sang net revenue, hoặc đổi cách tính trung bình.
- Thay đổi quy tắc schema, normalize, dedup, conflict resolution hoặc reference snapshot.
- Thay đổi cách căn **event-time window/ZoneId**, khiến state cũ không thể đổi nhãn an toàn.
- Checkpoint hỏng, thiếu, quá cũ, hoặc state không tương thích sau nâng cấp.
- Backfill dữ liệu lịch sử đến muộn ngoài state TTL, cần recompute kỳ đã chốt.
- Cần kiểm toán **toàn bộ phạm vi** bằng một generation độc lập.
- Partial đã tồn tại nhưng **không chứng minh được tính toàn vẹn/khả năng tái lập**.

**Full rerun không tự giải quyết mọi lỗi**: nếu input source đã mất dữ liệu hoặc tham chiếu vẫn sai, chạy lại chỉ tạo cùng vấn đề một lần nữa. Phải xác định nguyên nhân và chuẩn bị nguồn đúng trước khi rebuild.

### 5.3. Có những lựa chọn ở giữa

Không phải chỉ có hai cực đoan:

- **Recompute một partition** bị hỏng thay vì giữ partial đó.
- **Replay một đoạn offset** từ checkpoint nhất quán.
- **Backfill các cửa sổ/ngày bị ảnh hưởng** nếu có lineage chứng minh phạm vi không bỏ sót.
- **Incremental correction**: trừ đóng góp cũ rồi cộng đóng góp mới theo business version.
- **Chạy song song G2 với live G1**, rồi catch-up và chuyển bản công bố khi đã nhất quán.

Điều kiện quan trọng là chứng minh **phạm vi ảnh hưởng**; nếu không chứng minh được, full rerun thường dễ giải thích và đối soát hơn.

## 6. Các cửa sổ crash buộc phải xác định hành vi khôi phục

| Thời điểm crash | Nếu resume | Nếu full rerun | Bảo vệ cần có |
|---|---|---|---|
| Trước khi tính partial | Tính phần chưa làm | Tính lại mọi phần | Input snapshot cố định |
| Sau khi tính trong RAM, trước durable write | Phải tính lại | Tính lại | Không coi RAM là checkpoint |
| Sau durable partial, trước accept | Kiểm tra và có thể **reuse** | Tính lại trong generation mới | Partial integrity, content/version |
| Sau accept, trước publish | Giữ accepted partial, hoàn tất phần thiếu | Tính lại generation mới | Một winner/partition |
| Sau sink commit, trước ACK nguồn | Có thể replay event | Có thể đọc lại event | Sink idempotency/inbox |
| Sau publish, trước ghi cờ published | Phát lại yêu cầu publish có điều kiện | Không tạo bản cộng dồn | Idempotent CAS/resultVersion |
| Khi worker cũ trở lại sau failover | Không cho stale writer ghi | G2 có quyền mới | Epoch/fencing ở sink |
| Khi state/checkpoint đã hết TTL | Không được dùng state thiếu | Cần đọc lại nguồn từ phạm vi đáng tin | Source retention/backfill |
| Khi nguồn và tham chiếu cùng thay | Không reuse state không tương thích | Chốt snapshot/contract mới | Manifest/reference version |

**Nguyên tắc:** một “thao tác hoàn thành” phải được định nghĩa bằng **mốc commit ở hệ thống có thẩm quyền**, không dựa vào việc worker đã in log `SUCCESS`. Nếu lời gọi commit timeout và trạng thái không chắc chắn, phải kiểm tra idempotency/status trước khi quyết định chạy lại.

## 7. Đầu vào và đầu ra phải được chốt độc lập với tiến trình worker

### 7.1. Manifest bảo vệ batch khỏi đọc nhầm dữ liệu

Một run có thể mang:

```yaml
runId: R17
generation: G1
sourceSnapshot: S42
partitions:
  - P0
  - P1
  - P2
schemaVersion: schema-v3
algorithmVersion: revenue-v2
referenceSnapshot: customers-r7
timeBasis: EVENT_TIME
zone: UTC
window: PT5M
```

Đây là **cấu trúc minh họa trong bài**, không phải file metadata được yêu cầu tạo. Các object/version/checksum nguồn thực tế cần được gắn trong manifest.

Nếu P1 đã xử lý hôm qua rồi job resume hôm nay nhưng nguồn `/orders/current.csv` đã bị thay, **không được dùng P1 cũ và P2 mới tùy tiện** như một run có snapshot S42. Cần khóa phiên bản nguồn, hoặc dựng generation mới với manifest nhất quán.

### 7.2. Cần kiểm soát *attempt*, không chỉ partition

Một partition có thể được giao hai lần vì straggler hoặc node ngừng hoạt động:

```text
P1#1: staged partial X
P1#2: staged partial X, trả về trước
Coordinator: chấp nhận đúng một winner của P1.
P1#1: trả về sau → bỏ / so khớp checksum, không cộng lần hai.
```

Nếu P1#1 và P1#2 cho **hai kết quả khác nhau** dù cùng manifest và algorithm, đó là conflict cần kiểm tra. Không chọn “số tiền lớn hơn”, “attempt mới hơn” hoặc “worker về cuối” làm sự thật nghiệp vụ.

### 7.3. Generation bảo vệ output khỏi bị nhân hai lần

Nếu G1 đã công bố:

```text
G1 / revenue = 500000
```

và job full rerun tạo G2 cũng có `500000`, thì kết quả hiện hành **không** phải:

```text
500000 + 500000 = 1000000  ← Sai nếu G1 và G2 là hai bản báo cáo cùng phạm vi.
```

Phải có:

```text
report_generations:
  G1 → 500000 (historical)
  G2 → 500000 (historical)

publishedGeneration:
  G2

currentRevenue:
  report_generations[publishedGeneration] = 500000
```

Bảng history có thể giữ cả hai để kiểm toán, nhưng ứng dụng phải đọc **generation hiện hành**, không SUM các generation như hai tập sự kiện khác nhau. Khi có nhiều writer, thao tác chuyển từ G1 sang G2 cần CAS/transaction/fencing có thẩm quyền.

## 8. Sơ đồ điều phối hai hướng phục hồi

```mermaid
flowchart TB
    A["Pipeline gặp sự cố"] --> B{"Checkpoint và partial<br/>có thể xác minh?"}
    B -->|Có| C{"Cùng snapshot, schema,<br/>algorithm, reference?"}
    B -->|Không| G["Chốt nguồn khả dụng<br/>để rebuild"]
    C -->|Có| D["RESUME<br/>skip accepted, reuse staged,<br/>replay phần chưa commit"]
    C -->|Không| G
    D --> E["Đủ partition?<br/>Đối soát đủ?"]
    E -->|Chưa| D
    E -->|Đủ| P["Publish generation<br/>có điều kiện"]
    G --> H["FULL RERUN<br/>generation mới, recompute all"]
    H --> I["Reconcile + catch-up<br/>nếu có CDC/live"]
    I --> P
```

**Hai đường cùng cần bước công bố có điều kiện**. Resume không được phép publish một run chưa đủ partition; rerun không được phép ghi nối một generation cũ mà không kiểm tra semantics đầu ra.

## 9. Java 17: một lần lỗi, một lần resume và một full rerun độc lập

Ví dụ Java dưới đây dùng **ba logical partition P0, P1, P2**, chung snapshot `S42`. Lần chạy đầu:

1. Tính và accept P0.
2. Tính và **stage** P1, sau đó **crash được chủ động mô phỏng trước khi accept**.
3. P2 chưa chạy.
4. Một coordinator mới khôi phục từ `DurableRun` mô phỏng: **bỏ qua P0 đã accept, xác minh/reuse P1 staged, chỉ tính P2**.
5. Đủ ba partition, pipeline kiểm tra parse/dedup/filter/join/group/aggregate rồi publish **G1**.
6. Chạy lại từ đầu mọi partition trong một `DurableRun` khác thuộc generation **G2**.
7. So sánh **G1 và G2** trên cùng snapshot/algorithm, rồi publish G2. Giá trị hiện hành vẫn là **500.000 VND**, không cộng hai generation.

### 9.1. Hợp đồng dữ liệu mẫu

- **12 source rows**, chia đều 4 dòng mỗi partition; eventId `E02` xuất hiện ở P0 và P1 do producer gửi lặp.
- **1 INVALID** (E04, amount sai), **1 FILTERED** (E03, trạng thái CANCELLED), **1 UNMATCHED** (E07, không có khách trong snapshot), **1 DUPLICATE** (E02).
- Còn **8 sự kiện PAID đủ điều kiện**, doanh thu **500.000 VND**.
- Customer snapshot: `C01 → Bắc`, `C02 → Nam`; không tự gán vùng cho `C99`.
- Phân nhóm theo **event time** vào tumbling windows `[09:00,09:05)` và `[09:05,09:10)` UTC của ngày 01/11/2026.
- Ghi tiền bằng `BigDecimal` từ chuỗi VND nguyên dương. Một event chỉ đóng góp đúng một nhóm; nguồn ví dụ là các thanh toán độc lập, **không** phải nhiều snapshot của cùng một order.
- Phép tính theo từng partition chỉ **parse/validate** trước; **global dedup** thực hiện sau khi chọn đúng một partial/partition, vì E02 có thể xuất hiện trên nhiều partition.

| Partition | Event | Customer | Status | Amount (VND) | Event time UTC | Quyết định |
|---|---|---|---|---:|---|---|
| P0 | E01 | C01 | PAID | 100000 | 09:00:10 | Bắc / 09:00 |
| P0 | E02 | C02 | PAID | 80000 | 09:01:20 | Nam / 09:00 |
| P0 | E03 | C01 | CANCELLED | 20000 | 09:02:00 | FILTERED |
| P0 | E04 | C02 | PAID | `"bad"` | 09:04:00 | INVALID |
| P1 | E05 | C01 | PAID | 50000 | 09:03:00 | Bắc / 09:00 |
| P1 | E06 | C02 | PAID | 70000 | 09:06:00 | Nam / 09:05 |
| P1 | E02 | C02 | PAID | 80000 | 09:01:20 | DUPLICATE P0 |
| P1 | E07 | C99 | PAID | 40000 | 09:02:30 | UNMATCHED |
| P2 | E08 | C01 | PAID | 30000 | 09:07:00 | Bắc / 09:05 |
| P2 | E09 | C02 | PAID | 60000 | 09:08:00 | Nam / 09:05 |
| P2 | E10 | C01 | PAID | 20000 | 09:06:30 | Bắc / 09:05 |
| P2 | E11 | C02 | PAID | 90000 | 09:04:40 | Nam / 09:00 |

### 9.2. Chương trình độc lập với Java 17

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ResumeVsFullRerunDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String customerId,
        String statusText, String amountText, String occurredAt
    ) {}

    record Event(
        String eventId, String customerId, Status status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface Parsed permits Good, Bad {}
    record Good(Event event) implements Parsed {}
    record Bad(String eventId, String reason) implements Parsed {}

    record Partition(String id, List<RawEvent> rows) {
        Partition {
            rows = List.copyOf(rows);
        }
    }

    record Manifest(
        String snapshot, String algorithm,
        List<Partition> partitions
    ) {
        Manifest {
            partitions = List.copyOf(partitions);
        }
    }

    record Partial(
        String partitionId, String sourceSnapshot,
        String algorithm, String toyFingerprint,
        List<Parsed> rows
    ) {
        Partial {
            rows = List.copyOf(rows);
        }
    }

    record GroupKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }

    record Enriched(Event event, String region) {}
    record Report(
        long raw, long valid, long invalid,
        long duplicate, long unique, long filtered,
        long paid, long unmatched, long included,
        Map<GroupKey, Totals> groups
    ) {
        Report {
            groups = Map.copyOf(groups);
        }

        long reportCount() {
            return groups.values().stream()
                .mapToLong(Totals::count).sum();
        }

        BigDecimal revenue() {
            return groups.values().stream()
                .map(Totals::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static String upper(String value) {
        return value == null
            ? "" : value.strip().toUpperCase(Locale.ROOT);
    }

    static Parsed parse(RawEvent raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String id = upper(raw.eventId());
        String customer = upper(raw.customerId());
        String status = upper(raw.statusText());

        if (id.isBlank()) return new Bad("?", "MISSING_EVENT_ID");
        if (customer.isBlank()) {
            return new Bad(id, "MISSING_CUSTOMER");
        }
        if (!status.equals("PAID")
                && !status.equals("CANCELLED")) {
            return new Bad(id, "INVALID_STATUS");
        }
        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+")) {
            return new Bad(id, "INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        if (raw.occurredAt() == null) {
            return new Bad(id, "MISSING_TIME");
        }
        try {
            Instant instant = OffsetDateTime.parse(
                raw.occurredAt().strip()).toInstant();

            return new Good(new Event(
                id, customer, Status.valueOf(status),
                amount, instant));
        } catch (DateTimeParseException ex) {
            return new Bad(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static String fingerprint(Partition partition) {
        // Chỉ là fingerprint ĐƠN GIẢN cho DEMO.
        // Production phải dùng manifest/object version/checksum mạnh
        // và kiểm tra thực sự nội dung nguồn.
        return Integer.toHexString(partition.rows().hashCode());
    }

    static Partial prepare(Manifest m, Partition p) {
        List<Parsed> parsed = p.rows().stream()
            .map(ResumeVsFullRerunDemo::parse)
            .toList();
        return new Partial(
            p.id(), m.snapshot(), m.algorithm(),
            fingerprint(p), parsed);
    }

    static boolean matches(
        Manifest m, Partition p, Partial partial
    ) {
        return partial != null
            && partial.partitionId().equals(p.id())
            && partial.sourceSnapshot().equals(m.snapshot())
            && partial.algorithm().equals(m.algorithm())
            && partial.toyFingerprint().equals(fingerprint(p))
            && partial.rows().size() == p.rows().size();
    }

    // Mô phỏng lưu trữ BỀN VỮNG bằng một object được giữ lại
    // khi tạo Coordinator mới. Thực tế cần DB/object storage.
    static final class DurableRun {
        final String generation;
        final Map<String, Partial> staged = new HashMap<>();
        final Set<String> accepted = new HashSet<>();
        int computed, reused, skipped;

        DurableRun(String generation) {
            this.generation = generation;
        }
    }

    static final class Coordinator {
        final Manifest manifest;
        final DurableRun run;

        Coordinator(Manifest manifest, DurableRun run) {
            this.manifest = manifest;
            this.run = run;
        }

        void stage(Partition partition) {
            Partial old = run.staged.get(partition.id());
            if (old != null) {
                throw new IllegalStateException(
                    "PARTIAL_ALREADY_STAGED " + partition.id());
            }
            Partial result = prepare(manifest, partition);
            run.staged.put(partition.id(), result);
            run.computed++;
            System.out.println(
                "STAGED " + run.generation + " " + partition.id());
        }

        void accept(Partition partition) {
            Partial result = run.staged.get(partition.id());
            if (!matches(manifest, partition, result)) {
                throw new IllegalStateException(
                    "PARTIAL_NOT_TRUSTED " + partition.id());
            }
            if (run.accepted.add(partition.id())) {
                System.out.println(
                    "ACCEPT " + run.generation + " "
                    + partition.id());
            }
        }

        void stageAndAccept(Partition partition) {
            stage(partition);
            accept(partition);
        }

        void resume() {
            for (Partition partition : manifest.partitions()) {
                if (run.accepted.contains(partition.id())) {
                    if (!matches(
                            manifest, partition,
                            run.staged.get(partition.id()))) {
                        throw new IllegalStateException(
                            "ACCEPTED_PARTIAL_MISMATCH");
                    }
                    run.skipped++;
                    System.out.println(
                        "RESUME_SKIP_ACCEPTED "
                        + partition.id());
                    continue;
                }

                Partial previous = run.staged.get(partition.id());
                if (previous == null) {
                    stage(partition);
                } else if (matches(manifest, partition, previous)) {
                    run.reused++;
                    System.out.println(
                        "RESUME_REUSE_STAGED "
                        + partition.id());
                } else {
                    // Không giữ / âm thầm dùng partial không khớp.
                    throw new IllegalStateException(
                        "UNTRUSTED_STAGED_PARTIAL");
                }
                accept(partition);
            }
        }

        boolean ready() {
            return manifest.partitions().stream()
                .allMatch(p -> run.accepted.contains(p.id())
                    && matches(
                        manifest, p, run.staged.get(p.id())))
                && run.accepted.size()
                   == manifest.partitions().size();
        }

        List<Parsed> allAcceptedRows() {
            if (!ready()) {
                throw new IllegalStateException(
                    "GENERATION_NOT_READY");
            }
            // Duyệt theo manifest, không duyệt mọi attempt/staged
            // dư thừa; chỉ lấy 1 partial mỗi logical partition.
            return manifest.partitions().stream()
                .flatMap(p -> run.staged.get(
                    p.id()).rows().stream())
                .toList();
        }
    }

    static Instant windowStart(Instant t) {
        long sec = Math.floorDiv(
            t.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(sec);
    }

    static Report buildReport(Coordinator coordinator) {
        List<Parsed> rows = coordinator.allAcceptedRows();

        List<Bad> invalid = rows.stream()
            .filter(r -> r instanceof Bad)
            .map(r -> (Bad) r)
            .toList();

        List<Event> valid = rows.stream()
            .filter(r -> r instanceof Good)
            .map(r -> ((Good) r).event())
            .toList();

        // Dedup PHẢI xuyên partition sau khi chọn partial.
        Map<String, Event> unique = new LinkedHashMap<>();
        long duplicate = 0L;
        for (Event event : valid) {
            Event old = unique.putIfAbsent(
                event.eventId(), event);
            if (old == null) continue;

            if (!old.equals(event)) {
                throw new IllegalStateException(
                    "EVENT_ID_CONFLICT " + event.eventId());
            }
            duplicate++;
        }

        List<Event> paid = unique.values().stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();

        Map<String, String> regions = Map.of(
            "C01", "Bắc", "C02", "Nam");

        List<Event> unmatched = paid.stream()
            .filter(e -> !regions.containsKey(
                e.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regions.get(e.customerId()))
                .map(region -> new Enriched(e, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> groups =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    windowStart(e.event().occurredAt()),
                    e.region()),
                e -> new Totals(
                    1L, e.event().amountVnd()),
                Totals::merge
            ));

        Report report = new Report(
            rows.size(), valid.size(), invalid.size(),
            duplicate, unique.size(),
            unique.size() - paid.size(),
            paid.size(), unmatched.size(),
            included.size(), groups);

        if (report.raw() != report.valid() + report.invalid()
                || report.valid() !=
                   report.duplicate() + report.unique()
                || report.unique() !=
                   report.filtered() + report.paid()
                || report.paid() !=
                   report.unmatched() + report.included()
                || report.reportCount() != report.included()
                || report.revenue().compareTo(
                    new BigDecimal("500000")) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED");
        }
        return report;
    }

    static final class PublicationStore {
        final Map<String, Report> history =
            new LinkedHashMap<>();
        String activeGeneration;

        // DEMO: thay generation trong RAM.
        // Production: transaction/CAS + writer epoch/fencing.
        synchronized void publish(
            Coordinator coordinator, Report report
        ) {
            if (!coordinator.ready()) {
                throw new IllegalStateException(
                    "CANNOT_PUBLISH_INCOMPLETE_RUN");
            }
            String gen = coordinator.run.generation;
            Report before = history.putIfAbsent(
                gen, report);
            if (before != null && !before.equals(report)) {
                throw new IllegalStateException(
                    "GENERATION_CONTENT_CONFLICT");
            }
            activeGeneration = gen;
            System.out.printf(
                "PUBLISH %s count=%d revenue=%s%n",
                gen, report.reportCount(),
                report.revenue().toPlainString());
        }

        Report current() {
            return history.get(activeGeneration);
        }

        BigDecimal naiveSumOfAllGenerations() {
            return history.values().stream()
                .map(Report::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static RawEvent row(
        String eventId, String customer,
        String status, String amount, String time
    ) {
        return new RawEvent(
            eventId, customer, status, amount, time);
    }

    public static void main(String[] args) {
        Manifest manifest = new Manifest(
            "S42", "revenue-v2", List.of(
                new Partition("P0", List.of(
                    row("E01", "C01", "PAID", "100000",
                        "2026-11-01T09:00:10Z"),
                    row("E02", "C02", "PAID", "80000",
                        "2026-11-01T09:01:20Z"),
                    row("E03", "C01", "CANCELLED", "20000",
                        "2026-11-01T09:02:00Z"),
                    row("E04", "C02", "PAID", "bad",
                        "2026-11-01T09:04:00Z")
                )),
                new Partition("P1", List.of(
                    row("E05", "C01", "PAID", "50000",
                        "2026-11-01T09:03:00Z"),
                    row("E06", "C02", "PAID", "70000",
                        "2026-11-01T09:06:00Z"),
                    row("E02", "C02", "PAID", "80000",
                        "2026-11-01T09:01:20Z"),
                    row("E07", "C99", "PAID", "40000",
                        "2026-11-01T09:02:30Z")
                )),
                new Partition("P2", List.of(
                    row("E08", "C01", "PAID", "30000",
                        "2026-11-01T09:07:00Z"),
                    row("E09", "C02", "PAID", "60000",
                        "2026-11-01T09:08:00Z"),
                    row("E10", "C01", "PAID", "20000",
                        "2026-11-01T09:06:30Z"),
                    row("E11", "C02", "PAID", "90000",
                        "2026-11-01T09:04:40Z")
                ))
            )
        );

        PublicationStore published = new PublicationStore();

        // 1. Run G1: P0 accepted, P1 staged, giả lập crash.
        DurableRun durableG1 = new DurableRun("G1");
        Coordinator initial = new Coordinator(
            manifest, durableG1);
        initial.stageAndAccept(
            manifest.partitions().get(0));
        initial.stage(
            manifest.partitions().get(1));

        System.out.printf(
            "CRASH G1 computed=%d staged=%d accepted=%d%n",
            durableG1.computed,
            durableG1.staged.size(),
            durableG1.accepted.size());

        // 2. Coordinator MỚI dùng lại DURABLE STATE của G1.
        Coordinator recovered = new Coordinator(
            manifest, durableG1);
        recovered.resume();

        System.out.printf(
            "G1_RESUMED computed=%d reused=%d skipped=%d "
            + "staged=%d accepted=%d ready=%s%n",
            durableG1.computed, durableG1.reused,
            durableG1.skipped, durableG1.staged.size(),
            durableG1.accepted.size(), recovered.ready());

        Report g1 = buildReport(recovered);
        published.publish(recovered, g1);

        // 3. Full rerun: generation G2 có state riêng.
        DurableRun durableG2 = new DurableRun("G2");
        Coordinator rebuild = new Coordinator(
            manifest, durableG2);
        for (Partition p : manifest.partitions()) {
            rebuild.stageAndAccept(p);
        }

        System.out.printf(
            "G2_FULL_RERUN computed=%d reused=%d skipped=%d "
            + "accepted=%d ready=%s%n",
            durableG2.computed, durableG2.reused,
            durableG2.skipped,
            durableG2.accepted.size(), rebuild.ready());

        Report g2 = buildReport(rebuild);
        boolean equal = g1.equals(g2);
        System.out.println("G1_EQUALS_G2=" + equal);
        if (!equal) {
            throw new AssertionError(
                "RESUME_AND_RERUN_DIFFER");
        }

        published.publish(rebuild, g2);

        Report current = published.current();
        System.out.printf(
            "report raw=%d valid=%d invalid=%d "
            + "duplicate=%d unique=%d filtered=%d "
            + "paid=%d unmatched=%d included=%d groups=%d%n",
            current.raw(), current.valid(), current.invalid(),
            current.duplicate(), current.unique(),
            current.filtered(), current.paid(),
            current.unmatched(), current.included(),
            current.groups().size());

        current.groups().entrySet().stream()
            .sorted(Comparator
                .comparing(
                    (Map.Entry<GroupKey, Totals> e) ->
                        e.getKey().start())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                e.getKey().start(), e.getKey().region(),
                e.getValue().count(),
                e.getValue().revenue().toPlainString()));

        System.out.printf(
            "ACTIVE %s count=%d revenue=%s "
            + "storedGenerations=%d naiveHistorySum=%s%n",
            published.activeGeneration,
            current.reportCount(),
            current.revenue().toPlainString(),
            published.history.size(),
            published.naiveSumOfAllGenerations()
                .toPlainString());
    }
}
```

### 9.3. Kết quả dự kiến

```text
STAGED G1 P0
ACCEPT G1 P0
STAGED G1 P1
CRASH G1 computed=2 staged=2 accepted=1
RESUME_SKIP_ACCEPTED P0
RESUME_REUSE_STAGED P1
ACCEPT G1 P1
STAGED G1 P2
ACCEPT G1 P2
G1_RESUMED computed=3 reused=1 skipped=1 staged=3 accepted=3 ready=true
PUBLISH G1 count=8 revenue=500000
STAGED G2 P0
ACCEPT G2 P0
STAGED G2 P1
ACCEPT G2 P1
STAGED G2 P2
ACCEPT G2 P2
G2_FULL_RERUN computed=3 reused=0 skipped=0 accepted=3 ready=true
G1_EQUALS_G2=true
PUBLISH G2 count=8 revenue=500000
report raw=12 valid=11 invalid=1 duplicate=1 unique=10 filtered=1 paid=9 unmatched=1 included=8 groups=4
2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
2026-11-01T09:00:00Z | Nam | count=2 | revenue=170000
2026-11-01T09:05:00Z | Bắc | count=2 | revenue=50000
2026-11-01T09:05:00Z | Nam | count=2 | revenue=130000
ACTIVE G2 count=8 revenue=500000 storedGenerations=2 naiveHistorySum=1000000
```

### 9.4. Giải thích hai cách phục hồi

**G1 RESUME:**

- P0 đã **ACCEPTED** và partial còn khớp manifest → không parse lại P0 (`skipped=1`).
- P1 đã **STAGED** nhưng chưa accept → kiểm tra snapshot, algorithm, fingerprint minh họa và số dòng; tái sử dụng partial (`reused=1`).
- P2 chưa staged → tính P2 một lần.
- Tổng số lần tính partial của G1 là `3`, không phải `5`; resume chỉ cần **một lần tính bổ sung** sau sự cố.
- G1 chỉ publish khi `accepted=3` bằng số logical partition bắt buộc.

**G2 FULL RERUN:**

- Dùng một `DurableRun` **mới**; tính P0, P1, P2 **từ đầu**.
- Cùng snapshot và contract nên `Report.equals` cho kết quả giống G1.
- G2 được publish thay cho G1 trong khái niệm **current report**; G1 vẫn tồn tại trong history để audit.
- Nếu người đọc cộng `SUM(revenue)` của hai generation, sẽ thấy `1.000.000 VND`, **sai** vì cùng tám sự kiện được ghi vào hai bản báo cáo thay thế, không phải 16 giao dịch khác nhau.

### 9.5. Đối soát từng cấp

```text
Input scope S42:
  P0 = 4 raw records
  P1 = 4 raw records
  P2 = 4 raw records
  raw = 12

Classification:
  raw = valid + invalid
      = 11 + 1

  valid = duplicate + unique
        = 1 + 10

  unique = filtered + paid
         = 1 + 9

  paid = unmatched + included
       = 1 + 8

Window/group:
  [09:00,09:05) Bắc:
    E01 100000 + E05 50000 = 150000
  [09:00,09:05) Nam:
    E02 80000 + E11 90000 = 170000
  [09:05,09:10) Bắc:
    E08 30000 + E10 20000 = 50000
  [09:05,09:10) Nam:
    E06 70000 + E09 60000 = 130000

  reportCount = 2 + 2 + 2 + 2 = 8
  reportRevenue = 150000 + 170000 + 50000 + 130000
                = 500000 VND

Recovery:
  G1 accepted partitions = 3 / 3
  G1 partial computations = 3
  G1 partial reused after crash = 1
  G1 accepted partial skipped after crash = 1
  G2 partial computations = 3 / 3
  G1 report == G2 report

Publication:
  history = {G1, G2}
  publishedGeneration = G2
  CURRENT revenue = 500000
  naive SUM(history.revenue) = 1000000  ← KHÔNG phải doanh thu
```

Đối soát cần so **từng groupKey và count**, không chỉ số tiền toàn cục. Hai report có thể cùng `500000` nhưng sai vùng hoặc cửa sổ nếu đổi event-time rule hay join snapshot.

### 9.6. Các giới hạn của chương trình

- `DurableRun` là **đối tượng Java trong RAM được giữ lại** giữa hai đối tượng Coordinator; **không phải lưu trữ bền vững khi tắt JVM**. Đây là cách mô phỏng “nếu hệ thống có persisted checkpoint” để học logic.
- `fingerprint` dùng `List.hashCode()` nhằm minh họa kiểm tra dữ liệu. Nó **không phải checksum mật mã**; production cần object version/ETag đáng tin, checksum phù hợp và kiểm tra bytes nguyên vẹn.
- `staged`/`accepted` là `HashMap`/`HashSet` trong một tiến trình; concurrency và failover thật phải có transactional metadata, CAS, fencing epoch và object/DB storage.
- Chương trình cố ý dừng **sau staging P1** mà không phá dữ liệu partial. Với file ghi dở hoặc chưa flush/commit, việc reuse sẽ không an toàn.
- Mã không có source broker, checkpoint engine, HTTP, network, disk I/O, thread pool thật, retries đồng thời hoặc performance benchmark.
- `PAID` là các sự kiện giao dịch độc lập. Nếu nguồn là `orderId` nhiều bản cập nhật, cần business version/CDC/retraction, không chỉ dedup eventId.
- Global dedup được thực hiện tập trung sau khi đủ partial. Một hệ thống lớn có thể phải **shuffle theo eventId** trước khi aggregate để không giữ toàn bộ sự kiện trong bộ nhớ coordinator.
- Báo cáo sử dụng **event-time tumbling windows UTC**; ví dụ chưa quản lý watermark, late-event correction, state TTL hay cửa sổ chưa chốt.
- `PublicationStore` chỉ chuyển pointer trong RAM; production phải dùng **atomic publish/CAS** để job backfill cũ không ghi đè bản live mới.
- Ví dụ không xác nhận compile/run thật ở STEP 4. Kiểm thử và QA chuyên môn thuộc các bước tiếp theo của quy trình học liệu.

## 10. Resume đúng cách trong batch phân vùng

### 10.1. Khởi tạo run và chốt phạm vi

Một batch nên ghi:

```text
runId = R17
generation = G1
manifest = S42
referenceSnapshot = R7
algorithm = revenue-v2
expectedPartitions = {P0,P1,P2}
```

Phải có **một record công việc bền vững** cho mỗi logical partition. Không dùng số thread hoặc số attempt làm số partition cần hoàn tất.

### 10.2. Worker ghi partial vào staging

Worker có thể tạo:

```text
staging/G1/P1/attempt-2/partial-object
metadata:
  sourceVersion=S42
  sourceRange=P1
  algorithm=revenue-v2
  inputRowCount=4
  rejectCount=...
  payloadChecksum=...
  workerEpoch=12
```

Staging nên có commit marker hoặc object write atomic phù hợp. Nếu upload multipart bị đứt, không được coi file tồn tại là bằng chứng dữ liệu hoàn chỉnh.

### 10.3. Coordinator chọn winner

Trước khi chấp nhận P1:

- Kiểm tra source version và phạm vi P1.
- Kiểm tra checksum/độ dài/schema/counter.
- Kiểm tra attempt còn quyền và algorithm đúng.
- Dùng transaction/unique key trên `(runId,manifest,partition)` để chấp nhận **một winner**.
- Nếu một attempt khác hoàn thành muộn, không cộng thêm partial lần thứ hai.

Trong một run đang resume, **P0 accepted + P1 accepted + P2 accepted = READY**. Không được publish báo cáo 2/3 partition trừ khi chỉ số được thiết kế rõ ràng là **PARTIAL** và được dán nhãn tương ứng.

### 10.4. Không lẫn resume với “bỏ qua lỗi”

Nếu P1 thất bại vì lỗi **dữ liệu**, việc đánh dấu P1 completed để tránh chạy lại là sai. Resume phải xử lý bản hỏng theo policy: quarantine/durable rejection, sửa dữ liệu với generation mới, hoặc dừng run. Không dùng `try/catch { continue; }` để biến lỗi thật thành “tiến độ đã lưu”.

## 11. Resume trong streaming: checkpoint và offset phải đi cùng

Streaming có dữ liệu đến liên tục nên không có một “đầu file” hữu hạn luôn rõ ràng. Resume thường là:

1. Khôi phục checkpoint đã commit **của cùng job/contract**.
2. Restore keyed state, dedup state, timers, watermark và vị trí nguồn theo protocol.
3. Replay sự kiện sau checkpoint nếu cần.
4. Đảm bảo đầu ra replay không bị cộng trùng bằng transaction/idempotency/changelog phù hợp.
5. Tiếp tục theo dõi lag cho đến khi bắt kịp nguồn hiện tại.

### 11.1. Cặp state/offset sai có thể làm mất hoặc nhân dữ liệu

Giả sử E01 đã được cộng vào sum rồi worker crash:

| State sau restore | Offset sau restore | Nguy cơ |
|---|---|---|
| State đã có E01 | Offset còn trước E01 | Replay có thể **cộng trùng** nếu không dedup |
| State chưa có E01 | Offset đã vượt E01 | **Mất đóng góp** |
| State và offset nhất quán | Cùng một checkpoint được commit | Có cơ sở phục hồi theo bảo đảm engine |

“Có checkpoint” vẫn chưa đủ nếu sink không tham gia phạm vi bảo đảm. Một cuộc gọi HTTP bên ngoài có thể đã commit mặc dù checkpoint rollback; cần idempotency key/outbox/reconciliation.

### 11.2. Commit offset liên tục theo partition

Nếu các offset được xử lý song song:

```text
offset 10: COMPLETED
offset 11: IN_PROGRESS
offset 12: COMPLETED
offset 13: COMPLETED
```

không được commit vị trí tiếp theo là `14` khi 11 chưa có durable outcome. Có thể giữ `completedAhead={12,13}` rồi chỉ tiến con trỏ qua dãy liên tục từ offset đầu chưa hoàn thành.

Cơ chế nào cho phép xử lý song song trong một partition và cách commit offset phụ thuộc broker/consumer group. Không áp dụng quy tắc “offset cao nhất = an toàn nhất”.

### 11.3. Sự kiện trễ không biến thành sự kiện mới khi resume

Một bản có `eventTime=09:02` bị replay lúc processing time `11:00` vẫn thuộc cửa sổ event time `[09:00,09:05)`. Việc nó có được chấp nhận phụ thuộc watermark/allowed lateness và state TTL, **không** vì processing time hiện tại đã thay.

Khi một cửa sổ đã phát và nhận event muộn, output có thể phải **upsert/retraction theo resultVersion**. Không cộng mọi bản `PRELIMINARY/ON_TIME/CORRECTION` như các giao dịch mới.

## 12. Full rerun từ lịch sử có thể cần catch-up CDC

Trong hệ thống vừa có batch lịch sử vừa có stream live, một full rerun có thể:

```text
G1 live đang công bố
          |
          |--- snapshot S42 tại source position H
          |
G2 rebuild toàn bộ lịch sử tới H
G2 replay/catch-up CDC sau H
G2 đối soát nguồn và output
CAS publishedGeneration G1 → G2
```

Nếu G2 chỉ đọc snapshot S42 rồi công bố khi G1 đã nhận thêm dữ liệu, báo cáo mới có thể **bị lùi**. Cần biết **mốc nhất quán H** giữa snapshot và log thay đổi; timestamp lấy tùy ý từ đồng hồ ứng dụng không thay thế source log position.

### 12.1. Chọn phạm vi replay không chồng lấn và không hở

Giả sử snapshot chứa mọi thay đổi **đến và bao gồm H**. CDC cần bắt đầu ở vị trí **sau H** theo semantics nguồn, hoặc nếu có vùng chồng lấn thì phải có dedup/version policy để không tính hai lần.

Một pipeline CDC cần tính:

- Insert, update, delete và tombstone.
- Business version/sequence theo entity.
- Thứ tự event có thể lệch giữa partition.
- Snapshot reference/temporal join tại thời điểm có hiệu lực.
- Việc rút đóng góp cũ khi amount, region hoặc window của thực thể thay đổi.
- Bảo đảm replay log đủ lâu trong quá trình rebuild.

### 12.2. Rebuild chưa đủ dữ liệu thì không được publish

Ví dụ:

```text
G1 LIVE source position = 4000
G2 rebuilt snapshot tới H=3000
G2 đã catch-up tới 3500

→ G2 chưa bắt kịp mốc công bố mục tiêu.
→ Không chuyển con trỏ publication sang G2.
```

Điều kiện cutover thực tế tùy hệ thống, có thể cần đồng bộ một thời điểm ngắn, dual-write/catch-up hoặc quy tắc hợp nhất; không chỉ so một offset nếu nguồn có **nhiều partition**.

## 13. Hướng khôi phục ảnh hưởng đến tính đúng của join và aggregate

### 13.1. Join tham chiếu có phiên bản

Nếu G1 đang dùng bảng khách phiên bản `REF7`, resume với `REF8` mà không tính lại partial cũ có thể tạo báo cáo không nhất quán:

```text
P0 đã join C01 → Bắc theo REF7.
P2 mới join C01 → Nam theo REF8.
```

Phép `SUM` vẫn cộng được, nhưng cùng khách có thể bị phân vùng theo hai semantics trong một generation.

Đối với báo cáo lịch sử, có thể cần temporal/as-of join theo event time với các khoảng hiệu lực `[validFrom,validTo)`. Nếu join lịch sử có hai phiên bản hiệu lực chồng lấn, một event có thể tạo hai dòng và nhân doanh thu.

### 13.2. Dedup xuyên partition

Chọn đúng một partial/partition **không tự loại bản trùng của sự kiện** xuất hiện trong nhiều partition. Demo có E02 ở P0 và P1. Nếu chỉ SUM local partial đã tính cả hai E02, doanh thu sai tăng `80000` thành `580000`.

Cần dedup theo `(sourceSystem,eventId)` hoặc business contract trên toàn phạm vi phù hợp trước khi tổng hợp. Trong distributed processing có thể shuffle theo eventId hoặc sử dụng state store/unique constraint.

### 13.3. Phép tổng hợp phải có partial state đủ

`SUM` và `COUNT` có thể gộp bằng phép cộng chính xác trong miền hợp lệ. Nhưng `AVG` phải gộp `(sum,count)`, weighted average phải gộp `(weightedSum,weightSum)`. Không lưu partial average đã làm tròn rồi lấy trung bình các partial sau resume.

`COUNT DISTINCT` chính xác không được lấy tổng local distinct count nếu một ID xuất hiện ở nhiều partition; có thể cần hợp set hoặc thuật toán sketch có bảo đảm xấp xỉ và cấu hình tương thích.

### 13.4. Sửa/xóa sau khi report đã có state

Nếu nguồn dùng snapshot `O101/v1=100000` rồi `O101/v2=120000`, một rerun phải chọn trạng thái theo phiên bản và KPI. Không tự cộng hai bản thành `220000`. Với KPI hiện hành:

\[
\mathrm{sumNew}=
\mathrm{sumOld}
-\mathrm{oldContribution}
+\mathrm{newContribution}.
\]

Nếu thay vùng hoặc cửa sổ thời gian, phải rút ở **khóa cũ** rồi thêm vào **khóa mới**. Đối với event ledger, thanh toán và hoàn tiền có thể là hai bút toán riêng; không được xóa theo `distinct(orderId)`.

### 13.5. Đổi time zone hoặc quy tắc cửa sổ thường yêu cầu tính lại

Nếu state ngày được lưu theo UTC nhưng báo cáo mới cần `Asia/Ho_Chi_Minh`, không thể chỉ đổi tên ngày mà phân lại số tiền; state đã mất timestamp chi tiết. Cần replay raw events hoặc lưu partial đủ chi tiết hơn.

Tương tự, đổi từ event-time aggregation sang processing-time aggregation thay đổi **ngữ nghĩa của key**, không phải một thay đổi giao diện đơn thuần.

## 14. Đầu ra: idempotency, upsert và atomic publish

### 14.1. Chống trùng contribution

Một sink ghi:

```text
UPDATE region_revenue
SET sum_vnd = sum_vnd + 100000
WHERE region = 'Bắc';
```

sẽ cộng hai lần nếu retry sau khi database đã commit nhưng ACK bị mất. Để bảo vệ, cần:

- `mutationId` ổn định giữa các lần thử.
- Unique key của mutation **ở sink**.
- **Ghi mutationId và cập nhật aggregate trong cùng transaction**.
- Quy tắc conflict khi cùng mutationId nhưng payload khác.
- Retention của idempotency dài đủ cho replay/backfill.

**Không dùng attemptId làm mutationId** nếu hai attempt thực thi cùng sự kiện logic: attemptId khác nhau và sink sẽ tưởng chúng là hai mutation.

### 14.2. Upsert snapshot khác ghi delta

Có hai hợp đồng output khác nhau:

| Output | Ý nghĩa | Cách ghi/đọc |
|---|---|---|
| `(groupKey,revenue=500000,version=2)` | Snapshot số liệu hiện hành | **Thay thế** bản version cũ |
| `(mutationId,delta=+100000)` | Một thay đổi được áp dụng một lần | Idempotent delta/ledger |
| `(generation=G2,fullReport=...)` | Bản tái tính toàn phạm vi | Publish thế hệ mới, không cộng vào G1 |

Không được trộn snapshot, delta và generation như cùng một loại transaction. Khi nhận correction của cửa sổ, reader cần chọn `resultVersion` cao nhất hợp lệ theo key hoặc áp dụng changelog/retraction đúng protocol.

### 14.3. Công bố có điều kiện

Ý tưởng SQL (đơn giản hóa):

```sql
-- Mỗi generation được build và đối soát trong staging trước.
-- Chuyển pointer chỉ khi phiên bản hiện hành vẫn là G1.
UPDATE published_report
SET active_generation = 'G2'
WHERE report_id = 'paid-revenue'
  AND active_generation = 'G1';
```

Trong production còn cần transaction/locking, trạng thái READY, manifest/version/hash, writer epoch và kiểm tra số dòng được update. Không cho một worker cũ tùy ý ghi lại `active_generation='G1'` sau cutover. SQL trên minh họa nguyên tắc CAS, không phải giao thức publish đầy đủ.

## 15. Điều tiết tải và chi phí của hai chiến lược

### 15.1. Resume giảm tính lại nhưng có chi phí checkpoint

Checkpoint thường tạo thêm:

- I/O ghi state/partial và metadata.
- Dung lượng lưu, số lượng phiên bản và TTL.
- Thời gian verify checksum, restore state hoặc replay sau checkpoint.
- Đồng bộ giữa các worker và sink.
- Độ trễ chờ các task dài nếu checkpoint cần nhất quán.

Đặt checkpoint quá thường xuyên có thể làm giảm throughput; quá thưa khiến replay tốn nhiều. Chọn tần suất theo **chi phí tạo checkpoint, chi phí phục hồi, SLA và nguồn dữ liệu**.

### 15.2. Full rerun tốn tài nguyên và có thể ảnh hưởng live traffic

Rebuild toàn bộ kỳ lịch sử có thể:

- Đọc lại nhiều TB từ object storage.
- Tạo shuffle/join fan-out, tốn CPU/network.
- Cạnh tranh connection và transaction với job live.
- Tạo nhiều outbox mutation nếu không phân biệt generation.
- Kéo dài nguồn log cần giữ để catch-up.
- Làm watermark lag hoặc consumer backlog tăng nếu dùng chung cluster.

Cần rate limit, concurrency/bulkhead, ưu tiên công việc và capacity planning. Đừng để job backfill chiếm hết tài nguyên khiến đường live mất SLA.

### 15.3. Một ước lượng đơn giản

Giả sử batch có 100 partition tương đương, 90 partition đã accept và checkpoint đáng tin:

```text
Resume:
  cần xử lý lại 10 partition
  + thời gian verify/restore/merge.

Full rerun:
  cần tính lại 100 partition
  + build/publish generation mới.
```

Không kết luận resume luôn nhanh hơn 10 lần: nếu dữ liệu bị skew, 10 partition còn lại có thể chứa phần lớn byte; restore state đắt; hoặc full rerun được tối ưu song song tốt hơn. Cần đo **bytes, CPU, I/O, wall-clock, lag và correctness** thay vì chỉ đếm partition.

### 15.4. Backpressure khi sink chậm

Nếu nguồn gửi `5000 event/s` và sink chỉ ghi được `3000 event/s` trong mười phút, backlog lý tưởng hóa tăng:

\[
(5000-3000)\times600=1{,}200{,}000\ \text{event}.
\]

Resume phải biết offset/position nào còn chờ và có thể replay theo retention. Full rerun có thể làm sink chậm thêm nếu không được điều tiết. Không “giải quyết” backlog bằng cách **ACK khi state/output chưa được ghi bền vững**; hậu quả là mất event.

## 16. Quy trình ra quyết định khi hệ thống gặp sự cố

Một runbook có thể dùng các câu hỏi tuần tự:

1. **Phạm vi lỗi:** một call, một partition, một stage, một worker, một checkpoint, hay toàn generation?
2. **Input có còn truy cập được không?** Có manifest/object version/source log đủ retention không?
3. **State đã bền vững tới đâu?** Partial nào accepted, staged, chưa commit, hoặc hỏng?
4. **Output đã commit tới đâu?** Sink có thể đã nhận side effect dù caller timeout không?
5. **Version có thống nhất không?** Schema, algorithm, reference, window, timeBasis, dedup rule?
6. **Resume có thể chứng minh không bỏ/đếm lại?** State và source position nhất quán, sink idempotent?
7. **Nếu không, phạm vi rebuild nhỏ nhất có thể chứng minh là gì?** Một partition, một window, một kỳ hay toàn dữ liệu?
8. **Generation mới có thể xây độc lập không?** Có staging, catch-up CDC, đối soát và atomic cutover?
9. **Tài nguyên có đủ không?** Backpressure, retry budget, quota nguồn/sink, retention?
10. **Điều kiện hoàn thành là gì?** Đủ phạm vi, số nguồn, số rejected, số included, group totals, snapshot/version và publication state?

Một quyết định “resume” chỉ dựa vào **có folder checkpoint** mà không kiểm tra tính nhất quán là quá yếu. Một quyết định “full rerun” chỉ vì job hiện tại bị lỗi I/O tạm thời có thể lãng phí nghiêm trọng.

## 17. Metric và log giúp biết đang tiếp tục hay chạy lại

### 17.1. Metric tiến độ/công việc

| Metric | Câu hỏi |
|---|---|
| `logical_partitions_expected` | Tổng partition bắt buộc là bao nhiêu? |
| `logical_partitions_accepted` | Bao nhiêu partition có winner được commit? |
| `partial_staged_unaccepted_count` | Bao nhiêu partial có thể xác minh để resume? |
| `partial_recomputed_total` | Bao nhiêu partial phải tính lại sau lỗi? |
| `partial_reused_total` | Bao nhiêu partial đã reuse sau verify? |
| `checkpoint_last_completed_at` | Checkpoint gần nhất được commit khi nào? |
| `checkpoint_restore_duration_ms` | Khôi phục state tốn bao lâu? |
| `checkpoint_inconsistent_total` | Có bao nhiêu lần từ chối state/checkpoint không khớp? |
| `source_position_next{partition}` | Nguồn có lỗ hổng/lag nào? |
| `source_replay_records_total` | Bao nhiêu event được đọc lại? |
| `attempts_started_total` | Có bao nhiêu retry/speculative attempts? |
| `stale_attempt_fenced_total` | Có writer cũ còn cố ghi không? |
| `output_generation_ready` | Generation đủ điều kiện publish chưa? |
| `published_generation` | Bản report hiện hành là gì? |
| `output_commit_unknown_total` | Bao nhiêu sink writes không rõ kết quả? |
| `reconciliation_failed_total` | Có đẳng thức hoặc nhóm nào sai? |

Không dùng eventId hoặc attemptId làm metric label cardinality vô hạn; dùng log/trace theo retention và access control thích hợp.

### 17.2. Metric dữ liệu

- `raw_rows`, `valid_rows`, `invalid_rows`, `duplicate_rows`.
- `filtered_rows`, `unmatched_rows`, `included_rows`.
- `report_count` và `report_revenue` theo nhóm/window.
- `join_fanout_rows` hoặc unmatched reference rate.
- `late_accepted_rows` và `too_late_rows` theo event-time policy.
- `state_entries`, `state_bytes`, `checkpoint_bytes`.
- `consumer_lag`, `watermark_lag`, `retry_queue_age`.
- `sink_idempotency_conflicts`, `outbox_pending_count` và correction/version count.

Khi kiểm chứng cần so **từng groupKey**, đặc biệt các nhóm có amount bằng nhau do bù trừ sai: chỉ so tổng toàn cục có thể bỏ qua lỗi phân vùng hoặc cửa sổ.

### 17.3. Metadata tối thiểu cho mỗi generation

```json
{
  "runId": "R17",
  "generation": "G2",
  "sourceSnapshot": "S42",
  "sourcePositionHighWatermark": "nguồn xác thực",
  "schemaVersion": "schema-v3",
  "algorithmVersion": "revenue-v2",
  "referenceSnapshot": "customers-r7",
  "timeBasis": "EVENT_TIME",
  "zone": "UTC",
  "expectedPartitions": 3,
  "acceptedPartitions": 3,
  "reconciliationStatus": "PASS",
  "publicationState": "PUBLISHED"
}
```

`sourcePositionHighWatermark` trong mẫu là **giá trị mô tả chỗ cần điền**, không phải một checkpoint thật; nếu nguồn nhiều partition cần lưu vị trí theo từng partition chứ không tự lấy một scalar “high watermark” chung.

## 18. Kiểm thử phục hồi và đối soát

| Trường hợp | Thao tác thử | Kết quả mong đợi |
|---|---|---|
| Crash trước lưu partial | Dừng sau tính trong RAM | Resume tính lại phần đó, không coi đã staged |
| Crash sau durable write trước accept | Dừng sau upload/commit partial | Verify rồi reuse hoặc từ chối partial hỏng |
| Crash sau accept trước publish | Dừng coordinator | Resume giữ accepted, không tính trùng |
| Partial mismatch | Đổi snapshot/algorithm/checksum | Không âm thầm reuse |
| Source path thay bytes | Giữ filename, sửa content | Manifest/object version bắt lỗi |
| Speculative duplicate attempt | Chạy P1 hai lần | Chỉ một winner/partition |
| Duplicate event xuyên partition | E02 ở cả P0 và P1 | Global dedup trước aggregate |
| Sink commit mất ACK | Gây network timeout sau commit | Retry mutation không cộng hai lần |
| Full rerun cùng snapshot | Build G2 từ S42 | G1 và G2 bằng nhau theo key/count/sum |
| Publish G2 | CAS/transaction thay generation | Current đọc G2, không SUM G1+G2 |
| G2 cũ hơn live | Delay catch-up CDC | Không publish trước khi bắt kịp |
| Reference snapshot thay | Đổi vùng khách ở reference | Không reuse partial cũ không tương thích |
| Algorithm thay | Sửa nghĩa của KPI | Generation/contract mới và rebuild |
| Time zone/window thay | Đổi UTC sang local date | Tính lại từ event time chi tiết |
| Event update/cancel | Sửa bản cũ | Retract old contribution, apply new đúng |
| Checkpoint + offset lệch | Chỉ restore một phía | Phát hiện/khôi phục nhất quán |
| Kafka/queue reorder | Xử lý offset cao trước offset thấp | Không commit vượt khoảng trống |
| Watermark bị chậm | Một source partition idle | Không coi worker time là event-time completeness |
| Source log quá retention | Replay từ offset không tồn tại | Báo BLOCKED hoặc rebuild từ nguồn khác |
| Retry storm/backpressure | Sink 503 kéo dài | Bounded retry, không vượt quota |
| Incomplete generation | Chỉ 2/3 partition accepted | Không công bố trạng thái hoàn chỉnh |
| Coordinator failover | Writer cũ gửi sau fence | Sink từ chối epoch cũ |
| Dashboard audit | Có history G1,G2 | Chọn current generation, không cộng history |

### 18.1. Các bất biến cần kiểm tra

```text
sourceRows = valid + invalid
valid = duplicate + unique
unique = filtered + paid
paid = unmatched + included
SUM(report.count) = included
SUM(report.amount) = SUM(included.amount)

requiredPartitions = acceptedPartitions + missingPartitions

Nếu generation READY:
  missingPartitions = 0

Một logical partition trong một run:
  acceptedWinnerCount = 1

Khi cùng input/algorithm/reference/schema/window:
  REPORT(resume) == REPORT(full_rerun)

Khi G2 thay G1 trên cùng phạm vi:
  CURRENT = REPORT(G2)
  KHÔNG PHẢI REPORT(G1) + REPORT(G2)
```

Các công thức phân loại trong demo có nhánh loại trừ nhau. Với sliding window, join 1:N, weighted metric hay ledger bút toán âm, cần điều chỉnh bất biến theo **grain thực tế**.

### 18.2. Kiểm chứng bao phủ nguồn chứ không chỉ doanh thu

Một báo cáo có thể vô tình thiếu E01 trị giá `100000` nhưng đếm thừa một bản E11 có cùng tiền và vẫn cho tổng toàn cục “đúng”. Do đó nên kiểm tra:

- Danh sách partition/source range bắt buộc.
- Source record count và checksum (hoặc source log positions).
- Số valid/invalid/duplicate/conflict theo partition.
- Tập eventId đóng góp và nguồn lineage, có thể dùng fingerprint/checksum phù hợp.
- Count/sum theo từng `(window,region)`.
- Tính nhất quán của version tham chiếu và business state.
- Kết quả sink/DB, không chỉ kết quả tạm trong RAM.

**Đối soát nguồn → state → output** mới hỗ trợ tuyên bố phục hồi thành công.

## 19. Những sai lầm thường gặp

1. **“Resume nghĩa là bắt đầu sau dòng cuối đã đọc.”** Đã đọc chưa chắc đã ghi state/output bền vững.
2. **“File partial tồn tại là có thể dùng.”** Có thể ghi dở, sai checksum hoặc không cùng snapshot.
3. **“Lưu mỗi offset là đủ.”** Cần state, sink, ownership và contract nhất quán.
4. **“Đã tính một partition thì không cần biết attempt winner.”** Có thể có hai attempt cùng partition.
5. **“Resume có thể lấy reference version mới dù partial cũ dùng version trước.”** Làm trộn semantics.
6. **“Full rerun là cộng lại toàn bộ dữ liệu vào bảng kết quả cũ.”** Nhân doanh thu.
7. **“Generation hoàn thành sau luôn mới hơn dữ liệu live.”** Backfill có thể đọc snapshot cũ.
8. **“Đổi thuật toán chỉ cần tiếp tục từ checkpoint cũ.”** State có thể không tương thích.
9. **“Input file cùng tên nên cùng nội dung.”** Cần version/checksum đáng tin.
10. **“Mất ACK nghĩa là sink chưa commit.”** Side effect có thể đã thành công.
11. **“Retry dùng UUID mới mỗi lần vẫn idempotent.”** Sink không nhận ra mutation cũ.
12. **“ACK offset cao nhất là đủ.”** Bỏ qua các offset thấp còn chưa bền vững.
13. **“Khi source hết retention cứ resume.”** Có thể không còn replay dữ liệu cần thiết.
14. **“Một partition một partial nghĩa là dedup toàn hệ thống.”** EventId có thể trùng xuyên partition.
15. **“SUM kết hợp nên gộp bất kỳ partial nào cũng được.”** Partial có thể khác grain hoặc đếm trùng.
16. **“Cùng doanh thu toàn cục nghĩa là kết quả tương đương.”** Có thể sai ngày, vùng hoặc version.
17. **“Có checkpoint engine thì external HTTP tự exactly-once.”** Side effect ngoài phạm vi phải idempotent.
18. **“Watermark chỉ cần bằng đồng hồ server.”** Event-time progress và processing time khác nhau.
19. **“Bản ghi quá hạn cứ bỏ để phục hồi nhanh.”** Có thể mất nghiệp vụ, cần side output/correction.
20. **“Cứ tăng retry vô hạn khi có lỗi.”** Có thể gây retry storm và vượt nguồn retention.
21. **“Đã publish report là không thể điều chỉnh.”** Cần generation mới hoặc business adjustment.
22. **“Worker cũ đã hủy thì không còn quyền ghi.”** Cancel không thay fencing ở sink.
23. **“Chạy full rerun nhanh hơn nên luôn an toàn hơn.”** Nếu không khóa snapshot và atomic publish, vẫn sai.
24. **“Chỉ cần so report hiện hành sau crash.”** Phải kiểm tra nguồn, intermediate, generation và pending side effects.

## 20. Bài tập vận dụng

1. So sánh **retry**, **replay**, **resume**, **full rerun** và **incremental correction** theo phạm vi nguồn/state/output.
2. Một batch có 100 partition, 90 đã accepted. Những điều kiện nào cho phép chỉ tính 10 partition còn lại?
3. P1 đã ghi partial nhưng crash trước accept. Cần kiểm tra những metadata và ràng buộc nào để reuse?
4. Vì sao checkpoint chỉ chứa `lastProcessedOffset` không đủ để chứng minh đã ghi sink chính xác một lần?
5. Một client timeout sau DB commit nhưng trước ACK nguồn. Tại sao resume có thể thấy bản ghi lặp và cần cơ chế gì?
6. Trong code Java, vì sao G1 có `computed=3` dù có lỗi sau khi tính P1 và restart coordinator?
7. Vì sao `reused=1` không có nghĩa “không kiểm tra P1”? Điều gì xảy ra nếu fingerprint hoặc contract mismatch?
8. P0 đã accepted, P1 staged, P2 chưa xử lý: khi resume cần xử lý từng partition như thế nào?
9. Giải thích sự khác nhau giữa `accepted=3` và `published=G1`. Khi nào job đủ điều kiện READY nhưng chưa VISIBLE?
10. Với 12 source rows, hãy tính `valid,invalid,duplicate,filtered,unmatched,included` của ví dụ.
11. Tính bốn nhóm doanh thu của G1 và chứng minh tổng `500000 VND`.
12. Nếu bỏ global dedup E02, tổng doanh thu sai thành bao nhiêu? Tại sao một winner/partition chưa đủ?
13. G1 và G2 cùng có doanh thu `500000` nhưng dashboard `SUM` tất cả history thành `1000000`. Hãy thiết kế truy vấn current đúng.
14. Nếu đổi `customerSnapshot` giữa G1 và G2, vì sao `Report.equals` có thể không còn đúng và có nhất thiết là lỗi không?
15. Nếu G2 được tính bằng thuật toán sửa bug, vì sao cần contractVersion/generation mới thay vì tuyên bố G2 tương đương G1?
16. Khi G2 đọc snapshot tới H và G1 live đã tới vị trí H+100, cách nào để G2 bắt kịp trước cutover?
17. Một Kafka consumer xử lý offset 10, 12, 13 nhưng 11 chưa xong. Offset nào được phép commit và vì sao?
18. Một stateful operator khôi phục state có E01 nhưng replay offset trước E01. Cần idempotency/checkpoint gì để không tính hai lần?
19. Tại sao `Instant.now()` trong business filter có thể khiến cùng snapshot cho output khác nhau sau full rerun?
20. Nếu KPI đổi cách nhóm từ UTC sang `Asia/Ho_Chi_Minh`, có thể đổi nhãn ngày trên state tổng hợp UTC không?
21. Một late event nằm trong cửa sổ đã chốt và state đã bị xóa. Hãy đề xuất backfill/correction generation với output version.
22. Một worker cũ cố publish G1 sau khi G2 đã active. Cơ chế CAS/fencing phải được kiểm tra ở đâu?
23. Nêu tối thiểu mười metric phân biệt tiến độ, checkpoint, trạng thái dữ liệu, backlog và publication.
24. Hãy đưa ra failure-injection test cho bốn thời điểm: trước stage, sau stage trước accept, sau accept trước publish, sau publish trước ACK.
25. Đề xuất chính sách lựa chọn resume/full rerun khi source log bị xóa vì retention, checkpoint hỏng và thuật toán đã đổi.
26. Nếu một partition có hot key join tạo quá nhiều dòng, tại sao resume không tự giải quyết skew? Có cần thiết kế lại grain hoặc repartition?
27. Nếu source phát snapshot `O101/v1` và `O101/v2`, vì sao chỉ dedup eventId không đủ và phải xử lý business version/retraction?
28. Một rebuild cùng lúc với live job làm consumer lag tăng mạnh. Cần áp dụng rate limit/bulkhead/ưu tiên thế nào?
29. Xây bảng đối soát `sourceRows,invalid,duplicate,unique,filtered,unmatched,included,groupCount,revenue,publishedGeneration` cho cả G1 và G2.
30. Thiết kế runbook phục hồi minh bạch có điều kiện **GO/NO-GO** trước khi công bố output: cần những bằng chứng nào?

**Ghi nhớ:** **Tiếp tục công việc (resume)** nghĩa là khôi phục từ **điểm đã được commit và kiểm chứng**, tái sử dụng những partial/state còn đúng hợp đồng rồi chỉ xử lý phần chưa hoàn tất. **Chạy lại toàn bộ (full rerun)** nghĩa là dựng **một generation riêng** từ phạm vi nguồn đã chốt, tính lại và công bố bằng một bước chuyển phiên bản an toàn. Cả hai đều có thể đúng hoặc sai: quyết định phụ thuộc vào **manifest/source position, schema, tham chiếu, state, dedup, idempotency, checkpoint, watermark và sink commit**. Trong **DATA_PROCESSING**, chỉ báo hoàn thành khi **toàn bộ phạm vi bắt buộc đã được bao phủ, kết quả từng nhóm được đối soát, side effects không bị nhân và generation hiện hành được công bố nhất quán**.
