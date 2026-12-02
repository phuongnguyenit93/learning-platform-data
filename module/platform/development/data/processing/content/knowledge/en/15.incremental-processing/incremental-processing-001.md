# So sánh tính lại toàn bộ với cập nhật từ phần dữ liệu thay đổi

> **Chương:** Xử lý tăng dần  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **tính lại toàn bộ (full recomputation)** và **xử lý tăng dần (incremental processing)** bằng một tập dữ liệu có thêm, sửa và xóa bản ghi.
2. Phân biệt **snapshot hiện hành**, **nhật ký thay đổi (change log/CDC)**, **delta**, **watermark/cursor** và **trạng thái tổng hợp (materialized state)**.
3. Xác định khi nào chỉ cần xử lý **phần mới phát sinh**, và khi nào phải **rút đóng góp cũ rồi áp dụng đóng góp mới**.
4. Dùng Java 17 và Collections/Stream API tính kết quả tổng hợp theo **hai phương án**, kiểm tra chúng bằng bất biến và đối soát.
5. Thiết kế **khởi tạo snapshot + đọc thay đổi**, checkpoint, dedup, replay, output idempotent và ranh giới phiên bản dữ liệu nhất quán.
6. Đánh giá chi phí theo kích thước đầu vào, tỷ lệ thay đổi, số khóa, độ phức tạp của join/group-by, bộ nhớ, I/O và trạng thái cần giữ.
7. Xử lý cập nhật/xóa, dữ liệu đến muộn, thay đổi quy tắc, trễ đồng bộ, CDC không đủ thông tin và thay đổi tham chiếu trong batch, micro-batch, streaming hoặc hệ thống phân tán.

## 2. Bài toán: cập nhật báo cáo thanh toán khi chỉ một phần dữ liệu đổi

Giả sử báo cáo cần tổng **tiền đã thu** theo **(tài khoản, phút giao dịch theo UTC)**. Đầu vào là trạng thái hiện hành của những khoản thanh toán đã xác nhận; **mỗi `paymentId` có đúng một phiên bản hợp lệ** tại mỗi snapshot.

**Snapshot S1 — trước khi thay đổi:**

| paymentId | accountId | eventTime (UTC) | amountVnd |
| --- | --- | --- | ---: |
| P1 | A | 2026-11-29T10:00:05Z | 100000 |
| P2 | A | 2026-11-29T10:00:40Z | 50000 |
| P3 | B | 2026-11-29T10:01:10Z | 70000 |
| P4 | A | 2026-11-29T10:01:30Z | 30000 |

Từ S1, tính được:

| Khóa nhóm (accountId, minuteStartUtc) | Số khoản | Tổng VND |
| --- | ---: | ---: |
| (A, 10:00) | 2 | 150000 |
| (A, 10:01) | 1 | 30000 |
| (B, 10:01) | 1 | 70000 |
| **Toàn bộ** | **4** | **250000** |

Sau đó xuất hiện ba thay đổi có thứ tự và định danh rõ ràng:

| changeId | Thao tác | Trạng thái cũ | Trạng thái mới | Tác động |
| --- | --- | --- | --- | --- |
| C1 | UPDATE P2 | A/10:00, 50000 | A/10:00, 80000 | +30000 VND ở nhóm A/10:00 |
| C2 | DELETE P3 | B/10:01, 70000 | Không còn | −70000 VND ở nhóm B/10:01 |
| C3 | INSERT P5 | Không có | B/10:01, 60000 | +60000 VND ở nhóm B/10:01 |

**Snapshot S2 — sau thay đổi:**

| paymentId | accountId | eventTime (UTC) | amountVnd |
| --- | --- | --- | ---: |
| P1 | A | 2026-11-29T10:00:05Z | 100000 |
| P2 | A | 2026-11-29T10:00:40Z | 80000 |
| P4 | A | 2026-11-29T10:01:30Z | 30000 |
| P5 | B | 2026-11-29T10:01:45Z | 60000 |

Kết quả đúng ở S2:

| Khóa nhóm | Số khoản | Tổng VND |
| --- | ---: | ---: |
| (A, 10:00) | 2 | 180000 |
| (A, 10:01) | 1 | 30000 |
| (B, 10:01) | 1 | 60000 |
| **Toàn bộ** | **4** | **270000** |

Có **hai phương án** tạo báo cáo S2:

- **Tính lại toàn bộ:** đọc đủ bốn hàng của S2 và tính các nhóm lại từ đầu.
- **Cập nhật tăng dần:** bắt đầu từ tổng hợp S1, áp dụng đúng ba thay đổi C1–C3, không cần quét lại các bản ghi P1 và P4 không thay đổi.

Phép đối soát tiền minh họa:

\[
250000 + (80000-50000) - 70000 + 60000 = 270000\ \text{VND}.
\]

**Điểm quan trọng:** S1 và S2 đều có bốn khoản nhưng **không cùng tập bản ghi**. Chỉ so sánh số hàng không phát hiện việc P3 đã bị xóa và P5 được thêm. Cần đối soát **khóa nghiệp vụ, phiên bản, trạng thái và giá trị**.

## 3. Tính lại toàn bộ (full recomputation)

### 3.1. Cơ chế

Một lần chạy full recomputation:

1. Chốt **snapshot nguồn S2** (hoặc tập dữ liệu trong phạm vi báo cáo).
2. Validate schema, bản ghi bắt buộc, kiểu, đơn vị tiền, event time và khóa.
3. Loại trùng/chọn revision hợp lệ để có **một trạng thái hiện hành cho mỗi `paymentId`**.
4. Tạo khóa `(accountId, minuteStartUtc)`, group-by và tính `count`, `sumVnd`.
5. Kiểm tra count/tổng, ghi **kết quả S2** theo cơ chế thay thế phiên bản hoặc upsert an toàn.
6. Ghi manifest chứa snapshot ID, contract/rule version, kết quả đối soát và thời điểm công bố.

~~~mermaid
flowchart LR
    S["Snapshot S2 đã chốt"] --> V["Validate + chuẩn hóa"]
    V --> D["Chọn trạng thái hiện hành / dedup"]
    D --> G["Group-by và tính lại tất cả"]
    G --> Q["Đối soát"]
    Q --> P["Publish output v2"]
~~~

### 3.2. Lợi thế

- **Ngữ nghĩa thường dễ kiểm tra:** cùng snapshot và cùng hợp đồng, tính lại toàn bộ cho một bảng kết quả duy nhất.
- **Tự phục hồi khi trạng thái cũ mất hoặc bị sai:** không cần tin vào tổng đã lưu từ lần chạy trước.
- **Dễ áp dụng khi thuật toán khó đảo ngược:** ví dụ `min`/`max` bị xóa mất phần tử cực trị, median, percentile chính xác hoặc thay đổi logic phức tạp.
- **Thích hợp khi thay đổi gần như toàn bộ tập dữ liệu:** chi phí duy trì/chuyển delta có thể không thấp hơn quét lại.
- **Thích hợp để đối soát định kỳ** với pipeline tăng dần và để thực hiện backfill sau thay đổi logic.

### 3.3. Hạn chế và hiểu nhầm thường gặp

- Chi phí I/O và CPU thường tăng theo **phạm vi dữ liệu đang tính**, dù chỉ một bản ghi đổi.
- Sắp xếp, join, group-by trên nhiều tỷ hàng có thể cần shuffle, spill hoặc thời gian công bố lớn.
- Phải dùng snapshot nguồn **nhất quán**; nếu dữ liệu bị cập nhật giữa lúc quét mà nguồn không hỗ trợ snapshot isolation, full recomputation vẫn có thể sai.
- Việc chạy lại không tự bảo đảm không ghi trùng. Nếu sink **append** kết quả mới bên cạnh bảng tổng cũ, consumer có thể cộng cả hai bản.
- “Full” nghĩa là **tính lại toàn bộ phạm vi đã chọn**, không nhất thiết là đọc tất cả dữ liệu từ ngày đầu hệ thống. Có thể chỉ tính lại **một ngày**, **một partition** hoặc **một tập nhóm bị ảnh hưởng** nếu phụ thuộc đã được xác định chính xác.

Một full recomputation dễ tái lập khi có **immutable snapshot + deterministic rules + atomic publish**. Thiếu bất kỳ yếu tố nào, lần chạy lại có thể cho kết quả khác ngoài ý muốn.

## 4. Xử lý tăng dần (incremental processing)

### 4.1. Cơ chế

Incremental processing lưu **kết quả trung gian/trạng thái đã tính tới một mốc**, sau đó chỉ xử lý các thay đổi xuất hiện **sau mốc đó**:

~~~text
State/Summary tại S1:
  A@10:00 = (count=2, sum=150000)
  A@10:01 = (count=1, sum=30000)
  B@10:01 = (count=1, sum=70000)

Áp dụng C1: rút P2 cũ (-50000), thêm P2 mới (+80000)
Áp dụng C2: rút P3 cũ (-70000)
Áp dụng C3: thêm P5 (+60000)

State/Summary tại S2:
  A@10:00 = (count=2, sum=180000)
  A@10:01 = (count=1, sum=30000)
  B@10:01 = (count=1, sum=60000)
~~~

Có thể biểu diễn tổng quát với hàm tổng hợp \(F\):

\[
R_2 = F(S_2), \quad
R_1 = F(S_1), \quad
R_2 = \operatorname{applyDelta}(R_1,\Delta_{1\to2}).
\]

Đẳng thức cuối chỉ đúng nếu **delta đầy đủ, có thứ tự/phiên bản đúng và quy tắc áp dụng phù hợp với phép F**.

### 4.2. Delta không chỉ là “dòng mới”

Một thay đổi có thể là:

| Loại | Ý nghĩa | Tác động tới state |
| --- | --- | --- |
| **INSERT** | Thực thể mới xuất hiện | Thêm đóng góp |
| **UPDATE** | Giá trị của thực thể hiện hành thay đổi | Rút đóng góp cũ và thêm đóng góp mới, hoặc áp dụng delta đã được định nghĩa |
| **DELETE** | Thực thể bị xóa/hủy khỏi tập hiện hành | Rút đóng góp cũ |
| **MOVE BETWEEN GROUPS** | Trường tạo khóa (account/time/tenant) đổi | Giảm nhóm cũ, tăng nhóm mới |
| **REPLAY/DUPLICATE** | Cùng change được gửi lại | Không tạo thêm hiệu ứng |
| **LATE CORRECTION** | Sửa một kỳ/cửa sổ cũ | Cập nhật/retract/backfill theo retention và contract |
| **REFERENCE CHANGE** | Dimension/rule đổi | Có thể làm ảnh hưởng nhiều fact dù chúng không đổi |

Một thuật toán chỉ biết `sum += newAmount` phù hợp **append-only** đã dedup, nhưng **sai** cho UPDATE dạng replacement hoặc DELETE.

### 4.3. Muốn rút đóng góp cũ phải biết “trước khi sửa”

Với UPDATE P2 từ 50000 thành 80000:

~~~text
Sai (nếu newAmount là trạng thái thay thế):
    currentSum += 80000

Đúng:
    currentSum -= 50000
    currentSum += 80000
~~~

Để làm đúng, có thể dùng:

- CDC **before image** và **after image**.
- Kho trạng thái theo `paymentId` lưu giá trị hiện hành đã áp dụng.
- Delta dạng **change in amount** từ nguồn có contract rõ ràng, không nhầm với absolute value.
- Recompute lại **nhóm/phân vùng bị ảnh hưởng** nếu không có before image đáng tin.

Nếu UPDATE đổi `accountId` hoặc phút nghiệp vụ, phải rút khỏi **khóa nhóm cũ** rồi thêm vào **khóa nhóm mới**. Chỉ lưu tổng mỗi nhóm mà không biết đóng góp cũ của từng payment có thể khiến việc sửa/xóa không thể thực hiện chính xác.

### 4.4. Không thể áp dụng thay đổi hai lần

Trong hệ thống at-least-once, C1 có thể được gửi lại sau lỗi mạng. Nếu C1 đã áp dụng một lần, áp dụng lại “−50000 +80000” sẽ tăng tổng thêm 30000 và làm báo cáo sai.

Cần có:

- **Change ID/sequence/offset bền vững** để nhận diện lần phát lại.
- **Precondition**: before image có khớp trạng thái hiện hành không?
- **Quy tắc thứ tự phiên bản** trên cùng business key.
- **Cơ chế commit** change progress, state và output phối hợp nhất quán.
- **Xử lý xung đột** khi cùng change ID nhưng nội dung khác nhau.

“Gặp lại ID” có thể là retry, nhưng cũng có thể là nguồn phát **hai thao tác cùng ID sai hợp đồng**. Không nên bỏ qua xung đột bằng cách chỉ kiểm tra `Set.contains(id)` nếu độ tin cậy của nguồn chưa được bảo đảm.

## 5. So sánh hai phương án

| Tiêu chí | Tính lại toàn bộ | Cập nhật tăng dần |
| --- | --- | --- |
| **Đầu vào** | Snapshot hiện hành của toàn phạm vi được chọn | Phần thay đổi kể từ mốc đã lưu + trạng thái trước đó |
| **Phạm vi tính toán** | Mọi bản ghi trong phạm vi | Các thay đổi và những kết quả phụ thuộc bị ảnh hưởng |
| **State lâu dài** | Có thể chỉ cần snapshot nguồn và output đã chốt | Cần giữ state/offset/phiên bản để tiếp tục |
| **UPDATE/DELETE** | Tự phản ánh trong snapshot mới | Phải rút giá trị cũ hoặc tái tính tập bị ảnh hưởng |
| **Độ đơn giản khi kiểm chứng** | Thường dễ giải thích hơn | Phải kiểm tra chuỗi delta, thứ tự, replay, drift |
| **Thời gian tới kết quả mới** | Phụ thuộc chi phí quét/tính toàn phạm vi | Có thể thấp khi delta nhỏ và state sẵn sàng |
| **Chi phí đọc** | Thường lớn theo N | Thường tăng theo số change, nhưng state/lookup có chi phí |
| **Khởi động ban đầu** | Đọc snapshot mới | Thường cần bootstrap từ một snapshot trước |
| **Khôi phục khi hỏng state** | Recompute từ nguồn đã chốt | Restore checkpoint + replay hoặc fallback full |
| **Thay đổi logic nghiệp vụ** | Tính lại theo logic mới | Có thể cần migration/replay/backfill |
| **Dữ liệu nguồn không có CDC đầy đủ** | Vẫn có thể dùng snapshot | Khó bảo đảm không mất UPDATE/DELETE |
| **Ứng dụng phù hợp** | Backfill, kiểm toán, data mart nhỏ, tái chốt | Dashboard liên tục, CDC, vật hóa kết quả lớn |

**Không có lựa chọn thắng tuyệt đối.** Quyết định dựa trên độ lớn phạm vi N, kích thước delta, yêu cầu SLA, khả năng cung cấp change log, chi phí state/IO, tần suất cập nhật, tính đảo ngược của phép tổng hợp và khả năng kiểm chứng.

Một phương án thực tế thường là **lai (hybrid)**: tính full ở lần đầu và định kỳ để đối soát; giữa các mốc đó sử dụng incremental, đồng thời **recompute các partition/khóa bị ảnh hưởng** khi gặp phép khó cập nhật.

## 6. Điều kiện để incremental đúng

### 6.1. Nguồn thay đổi phải đầy đủ

Có nhiều cách phát hiện delta:

| Nguồn thay đổi | Dữ liệu cung cấp | Điểm cần xác minh |
| --- | --- | --- |
| **CDC transaction log** | INSERT/UPDATE/DELETE kèm offset/sequence | Consistent cut, thứ tự theo khóa, before/after, tombstone |
| **Append-only event log** | Sự kiện phát sinh mới | Có event bù/reversal, edit/correction không? |
| **Bảng có `updated_at`** | Bản ghi vừa được cập nhật | Có phản ánh xóa cứng không? Timestamp có đủ độ phân giải không? |
| **Snapshot diff** | Chênh lệch giữa hai snapshot chốt | Cần so theo khóa/version, chi phí đọc snapshot |
| **File manifest/inventory** | Tệp/partition được thêm hoặc thay | Có phát hiện tệp bị thay nội dung/xóa không? |
| **Application outbox** | Sự kiện thay đổi do ứng dụng phát | Có ràng buộc transaction với DB nguồn không? |

**Chỉ lọc `updated_at > lastSeen` có thể bỏ sót thay đổi**: nhiều hàng cùng timestamp, bản ghi bị xóa không xuất hiện trong bảng hiện hành, đồng hồ bị chỉnh hoặc giao dịch commit sau nhưng mang timestamp cũ. Với cursor theo thời gian, thường cần **cặp khóa `(updated_at, id)`**, phạm vi đọc chồng lấn có dedup và cách xử lý DELETE riêng; các phương án này vẫn phụ thuộc cam kết cụ thể của nguồn.

**Watermark event time** và **cursor CDC** không giống nhau: watermark phục vụ xử lý trễ/cửa sổ theo thời gian nghiệp vụ; CDC offset/sequence xác định ranh giới đọc **thay đổi đã commit**. Dùng watermark để thay offset CDC có thể làm rơi update đến muộn hoặc bản sửa lịch sử.

### 6.2. Snapshot + change log cần một ranh giới nhất quán

Một mô hình bootstrap an toàn về mặt ý tưởng:

~~~mermaid
flowchart LR
    C["Chọn consistent cut C"] --> S["Đọc snapshot S tại C"]
    C --> L["Đọc CDC sau C theo thứ tự"]
    S --> I["Tính state ban đầu"]
    I --> D["Áp dụng delta CDC sau C"]
    L --> D
    D --> V["Kiểm tra tiến trình + state"]
    V --> O["Ghi/publish output"]
~~~

Nếu snapshot ghi nhận thay đổi đến offset C, thì changelog phải bắt đầu **sau C**, hoặc đọc chồng rồi dedup theo commit/transaction ID nếu connector quy định. Không được **bỏ khoảng trống giữa snapshot và log**; cũng không được áp dụng một thay đổi đã nằm trong snapshot lần nữa.

Ví dụ sai:

~~~text
Snapshot phản ánh dữ liệu tới 10:00
CDC lại bắt đầu đọc từ mốc 10:05
=> Các thay đổi commit 10:00–10:05 bị mất.
~~~

Một snapshot có thể lấy hàng phút hoặc nhiều giờ. “Thời điểm bắt đầu quét file” không mặc nhiên là **consistent cut**. Với hệ thống CDC, phải dùng commit/LSN/offset/chế độ snapshot chính thức của connector để xác định ranh giới.

### 6.3. Khóa nghiệp vụ, version và thứ tự

Một state hiện hành theo thanh toán thường có khóa `paymentId`. CDC theo cùng khóa phải áp dụng **đúng thứ tự phiên bản**:

~~~text
P2 rev1: amount=50000
P2 rev2: amount=80000
P2 rev3: amount=90000
~~~

Nếu `rev3` đã được áp dụng mà `rev2` đến muộn, không được dùng rev2 ghi đè ngược trạng thái. Mặt khác, nếu source xuất **delta** độc lập mà thứ tự không quyết định kết quả, cách gộp có thể khác; phải tuân theo contract nguồn.

**Kafka partition offset** chỉ có thứ tự trong từng partition, không tạo thứ tự tổng thể cho nhiều partition. Nếu cùng business key chuyển partition, cần cơ chế version/serialization hoặc thiết kế điều phối để ngăn đảo thứ tự.

### 6.4. Tính xác định và quyền truy cập tham chiếu

Cùng fact snapshot và change log chưa bảo đảm cùng kết quả nếu enrichment gọi bảng tham chiếu **latest** khác nhau giữa các lần chạy. Với incremental join:

- Pin version của bảng tham chiếu theo run/epoch, hoặc dùng **temporal/as-of join** có lịch sử đúng.
- Ghi lại phiên bản **rule, schema, currency/tỷ giá, timezone**.
- Khi tham chiếu đổi, xác định **những fact phụ thuộc** bị ảnh hưởng dù bản thân fact không đổi.
- Không phát tán dữ liệu nhạy cảm của nguồn qua change log, log lỗi hoặc sink ngoài phạm vi quyền được duyệt.

## 7. Java 17: cùng kết quả bằng full và incremental

Ví dụ sau **chạy độc lập trên Java 17**. Nó dùng `record` cho các bản ghi có kiểu, `Map` cho trạng thái fact và nhóm, và Stream API để kiểm tra/hiển thị.

- **Full:** tính lại summary từ tập `Payment` hiện hành sau khi áp dụng các thay đổi.
- **Incremental:** bắt đầu từ summary của snapshot S1, cập nhật chỉ những nhóm liên quan tới C1–C3.
- **Replay:** cố tình gửi lại C1 với cùng `changeId` và payload để chứng minh không cộng lần thứ hai **trong phạm vi JVM đang chạy**.
- **Kiểm chứng:** hai map summary phải bằng nhau, số hàng cuối và tổng tiền phải đúng.

### 7.1. Chương trình đầy đủ

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class FullVsIncrementalExample {

    enum Kind { INSERT, UPDATE, DELETE }

    record Payment(
        String paymentId, String accountId,
        Instant eventTime, long amountVnd
    ) {
        Payment {
            if (paymentId == null || paymentId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || eventTime == null || amountVnd <= 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record GroupKey(String accountId, Instant minuteStartUtc) {}

    record Summary(long count, long sumVnd) {}

    record Change(
        String changeId, Kind kind,
        Payment before, Payment after
    ) {
        Change {
            if (changeId == null || changeId.isBlank()
                    || kind == null) {
                throw new IllegalArgumentException("Invalid change");
            }

            boolean shapeValid = switch (kind) {
                case INSERT -> before == null && after != null;
                case UPDATE -> before != null && after != null
                    && before.paymentId().equals(after.paymentId());
                case DELETE -> before != null && after == null;
            };
            if (!shapeValid) {
                throw new IllegalArgumentException(
                    "Invalid before/after image: " + changeId
                );
            }
        }
    }

    static GroupKey keyOf(Payment p) {
        return new GroupKey(
            p.accountId(),
            p.eventTime().truncatedTo(ChronoUnit.MINUTES)
        );
    }

    // Phương án FULL: mọi bản ghi của snapshot hiện hành.
    static Map<GroupKey, Summary> recompute(
        Iterable<Payment> snapshot
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();
        for (Payment p : snapshot) {
            GroupKey key = keyOf(p);
            Summary old = result.getOrDefault(
                key, new Summary(0L, 0L)
            );
            result.put(key, new Summary(
                Math.addExact(old.count(), 1L),
                Math.addExact(old.sumVnd(), p.amountVnd())
            ));
        }
        return result;
    }

    // Tính state mới cho một khóa trong vùng staged.
    // Nếu nhiều phép chỉnh cùng khóa, đọc kết quả staged trước.
    static void stageAdjustment(
        Map<GroupKey, Summary> current,
        Map<GroupKey, Summary> staged,
        Payment payment,
        int sign
    ) {
        GroupKey key = keyOf(payment);
        Summary old = staged.containsKey(key)
            ? staged.get(key)
            : current.getOrDefault(key, new Summary(0L, 0L));

        long nextCount = Math.addExact(old.count(), sign);
        long nextSum = sign == 1
            ? Math.addExact(old.sumVnd(), payment.amountVnd())
            : Math.subtractExact(old.sumVnd(), payment.amountVnd());

        if (nextCount < 0 || nextSum < 0
                || (nextCount == 0 && nextSum != 0)) {
            throw new IllegalStateException(
                "Inconsistent aggregate for " + key
            );
        }
        staged.put(key, new Summary(nextCount, nextSum));
    }

    // Một lời gọi áp dụng một change trong JVM tuần tự.
    // Các bước tính toán được staging trước khi sửa state.
    static void applyIncremental(
        Map<String, Payment> facts,
        Map<GroupKey, Summary> totals,
        Map<String, Change> appliedChanges,
        Change change
    ) {
        Change previous = appliedChanges.get(change.changeId());
        if (previous != null) {
            if (!previous.equals(change)) {
                throw new IllegalStateException(
                    "Conflicting changeId: " + change.changeId()
                );
            }
            return; // Cùng change đã áp dụng: không cộng lại.
        }

        // Kiểm tra trạng thái fact trước khi áp dụng.
        switch (change.kind()) {
            case INSERT -> {
                if (facts.containsKey(change.after().paymentId())) {
                    throw new IllegalStateException(
                        "Insert already exists"
                    );
                }
            }
            case UPDATE, DELETE -> {
                Payment current = facts.get(
                    change.before().paymentId()
                );
                if (!Objects.equals(current, change.before())) {
                    throw new IllegalStateException(
                        "Before image mismatch"
                    );
                }
            }
        }

        // Tính trước các nhóm bị ảnh hưởng; UPDATE có thể
        // chuyển từ khóa nhóm cũ sang khóa nhóm mới.
        Map<GroupKey, Summary> staged = new HashMap<>();
        if (change.before() != null) {
            stageAdjustment(totals, staged, change.before(), -1);
        }
        if (change.after() != null) {
            stageAdjustment(totals, staged, change.after(), +1);
        }

        // Commit mô phỏng trong một thread, một JVM.
        // Hệ thống thật cần transaction/checkpoint bền vững.
        staged.forEach((key, value) -> {
            if (value.count() == 0) {
                totals.remove(key);
            } else {
                totals.put(key, value);
            }
        });

        switch (change.kind()) {
            case INSERT, UPDATE ->
                facts.put(
                    change.after().paymentId(), change.after()
                );
            case DELETE ->
                facts.remove(change.before().paymentId());
        }
        appliedChanges.put(change.changeId(), change);
    }

    static long total(Map<GroupKey, Summary> groups) {
        return groups.values().stream()
            .mapToLong(Summary::sumVnd)
            .reduce(0L, Math::addExact);
    }

    static String display(Map<GroupKey, Summary> groups) {
        return groups.entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Summary> e) ->
                        e.getKey().accountId()
                ).thenComparing(
                    e -> e.getKey().minuteStartUtc()
                )
            )
            .map(e -> e.getKey().accountId()
                + "@" + e.getKey().minuteStartUtc()
                + "=" + e.getValue().count()
                + "/" + e.getValue().sumVnd()
            )
            .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        Payment p1 = new Payment(
            "P1", "A", Instant.parse("2026-11-29T10:00:05Z"),
            100_000L
        );
        Payment p2 = new Payment(
            "P2", "A", Instant.parse("2026-11-29T10:00:40Z"),
            50_000L
        );
        Payment p3 = new Payment(
            "P3", "B", Instant.parse("2026-11-29T10:01:10Z"),
            70_000L
        );
        Payment p4 = new Payment(
            "P4", "A", Instant.parse("2026-11-29T10:01:30Z"),
            30_000L
        );
        Payment p2Updated = new Payment(
            "P2", "A", Instant.parse("2026-11-29T10:00:40Z"),
            80_000L
        );
        Payment p5 = new Payment(
            "P5", "B", Instant.parse("2026-11-29T10:01:45Z"),
            60_000L
        );

        Map<String, Payment> snapshotS1 = Map.of(
            "P1", p1, "P2", p2, "P3", p3, "P4", p4
        );

        List<Change> changes = List.of(
            new Change("C1", Kind.UPDATE, p2, p2Updated),
            new Change("C2", Kind.DELETE, p3, null),
            new Change("C3", Kind.INSERT, null, p5)
        );

        Map<String, Payment> currentFacts =
            new HashMap<>(snapshotS1);

        Map<GroupKey, Summary> incremental =
            recompute(snapshotS1.values());

        Map<String, Change> appliedChanges = new HashMap<>();

        System.out.println(
            "S1 total=" + total(incremental)
        );

        for (Change change : changes) {
            applyIncremental(
                currentFacts, incremental, appliedChanges, change
            );
        }

        // Thử phát lại C1; kết quả phải không đổi.
        applyIncremental(
            currentFacts, incremental, appliedChanges, changes.get(0)
        );

        // Phương án FULL: xây lại trên snapshot S2 hiện hành.
        Map<GroupKey, Summary> full =
            recompute(currentFacts.values());

        if (!full.equals(incremental)) {
            throw new AssertionError("Full/incremental mismatch");
        }

        System.out.println(
            "S2 paymentCount=" + currentFacts.size()
        );
        System.out.println(
            "Full total=" + total(full)
        );
        System.out.println(
            "Incremental total=" + total(incremental)
        );
        System.out.println("Groups: " + display(incremental));
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Kết quả mong đợi:

~~~text
S1 total=250000
S2 paymentCount=4
Full total=270000
Incremental total=270000
Groups: A@2026-11-29T10:00:00Z=2/180000, A@2026-11-29T10:01:00Z=1/30000, B@2026-11-29T10:01:00Z=1/60000
RECONCILIATION=PASS
~~~

### 7.2. Phân tích kết quả

- **`recompute`** đi qua **mọi payment hiện hành** của snapshot để xây map nhóm từ đầu.
- **`applyIncremental`** chỉ tác động tới nhóm của `before` và/hoặc `after` của mỗi change.
- UPDATE P2 có cùng khóa trước/sau nên nhóm A/10:00 thay đổi tổng **+30000**, count không đổi.
- DELETE P3 rút một khoản, có thể làm nhóm B/10:01 biến mất tạm thời khi count về 0; INSERT P5 tạo lại nhóm đó.
- Việc áp dụng lại **C1** được nhận diện bằng `changeId` và nội dung change giống nhau nên không cộng trùng. `appliedChanges` là **in-memory ledger minh họa**, không phải bằng chứng exactly-once khi crash.
- `HashMap` không có thứ tự duyệt ổn định; `display` sắp theo account và phút để tạo output có thể đối chiếu.
- `Math.addExact` và `Math.subtractExact` phát hiện tràn số `long`, nhưng bản thân các giá trị phải được validate đúng miền và đúng đơn vị tiền từ nguồn.
- Trong demo, snapshot S2 được **mô phỏng bằng cách áp dụng C1–C3 lên S1**. Trong vận hành thực, đối soát tốt nên dùng **một snapshot nguồn có thẩm quyền được chốt độc lập**, nhằm tránh việc hai nhánh dùng chung cùng một lỗi logic.

### 7.3. Giới hạn của ví dụ và tính nguyên tử

Đây là **chương trình học tập tuần tự**, không mô phỏng transaction bền vững. Dù thay đổi summary được tính trước trong `staged`, việc cập nhật `totals`, `facts` và `appliedChanges` trên nhiều map **không phải giao dịch atomic qua crash hoặc nhiều thread**. Không dùng nguyên cấu trúc này cho consumer đa luồng hay một hệ thống cần cam kết chính xác end-to-end.

Trong production, thao tác “áp dụng C1 + cập nhật state + đánh dấu offset/change đã xử lý + ghi output” cần được khôi phục **nhất quán** bằng state store/checkpoint/transaction và sink idempotent. Nếu UPDATE xảy ra giữa hai lần ghi mà tiến trình chết, phải **replay hoặc rollback** về một ranh giới được xác nhận.

Chương trình cũng giả định:

- Một `paymentId` không bị tái sử dụng cho thực thể khác.
- Change log có `before/after` đáng tin, không thiếu change.
- Đã xác định đúng thứ tự thay đổi trên cùng payment.
- Mỗi bản ghi trong ví dụ có tiền VND dương; hoàn tiền, chargeback hoặc payment status khác cần quy tắc riêng.
- Không có join tham chiếu hoặc thay đổi rule làm ảnh hưởng các khoản không xuất hiện trong CDC.
- Các `Payment` trong hai phương án có cùng schema/giá trị chuẩn hóa.

## 8. SQL: full recompute và incremental merge

### 8.1. Tính lại toàn bộ theo snapshot

Ví dụ SQL mang tính mô tả; cú pháp truncation phụ thuộc database:

~~~sql
SELECT
    account_id,
    date_trunc('minute', event_time) AS minute_start_utc,
    COUNT(*) AS payment_count,
    SUM(amount_vnd) AS total_vnd
FROM payments_snapshot_s2
WHERE status = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id, date_trunc('minute', event_time);
~~~

Hợp đồng phải xác nhận `event_time` là timestamp có timezone rõ ràng và nhóm theo **UTC**. Với những DB khác, cú pháp `date_trunc` hoặc cách timezone áp dụng có thể khác; không suy ra việc chạy thành công là đã nhóm đúng UTC.

Output full có thể được ghi vào **staging table**, kiểm tra đối soát rồi công bố theo **snapshot/output version**. Nếu dùng `INSERT INTO` vào bảng báo cáo cũ mà không phân vùng/version, kết quả có thể bị nhân đôi khi chạy lại.

### 8.2. Bảng delta có old/new contribution

Với ba thay đổi minh họa, có thể biểu diễn các đóng góp **có dấu**:

| changeId | groupKey | deltaCount | deltaAmountVnd |
| --- | --- | ---: | ---: |
| C1 | (A, 10:00) | −1 | −50000 |
| C1 | (A, 10:00) | +1 | +80000 |
| C2 | (B, 10:01) | −1 | −70000 |
| C3 | (B, 10:01) | +1 | +60000 |

Trước khi ghi state, có thể **gộp các contribution theo khóa**:

~~~text
A@10:00 -> deltaCount=0,  deltaAmount=+30000
B@10:01 -> deltaCount=0,  deltaAmount=-10000
~~~

Kết quả vẫn là 4 khoản, tổng tăng 20000 VND. Tuy nhiên, nếu muốn phân tích **số thao tác INSERT/DELETE** hoặc tình trạng group tạm thời, không được đánh đồng một delta tổng hợp với số change events; đó là hai hạt dữ liệu khác nhau.

### 8.3. `MERGE`/upsert là cơ chế ghi, không tự tạo delta đúng

Một engine có thể dùng `MERGE INTO` để cập nhật **bảng tổng theo khóa**. Nhưng một câu lệnh `MERGE` chỉ chính xác khi bảng nguồn thay đổi đã:

1. Được **dedup và sắp thứ tự** theo change ID/version.
2. Xác nhận **before/after** và điều kiện nghiệp vụ.
3. Tính ra **một delta tổng cho mỗi khóa output** hoặc tập upsert cuối được quyết định rõ.
4. Gắn **batch/transaction ID** để replay không cộng thêm lần nữa.
5. Có chiến lược commit đảm bảo **state + tiến trình đọc + output** không lệch nhau.

Mã giả về ý định, không phải cú pháp SQL đa hệ:

~~~text
BEGIN ATOMIC TRANSACTION (nếu hạ tầng hỗ trợ)
  reject batchId nếu đã commit thành công
  validate CDC sequence và preimage
  update materialized facts
  apply one grouped delta per aggregate key
  write applied batch/offset marker
COMMIT
~~~

Nếu engine chỉ hỗ trợ atomicity cho **một bảng** mà marker và summary nằm ở bảng khác, vẫn cần thiết kế transaction/outbox hoặc checkpoint thích hợp; không coi `MERGE` là bảo đảm exactly-once end-to-end.

## 9. Những phép tổng hợp nào cập nhật được?

Không phải mọi \(F(S)\) đều có **inverse** đơn giản để xử lý DELETE/UPDATE.

| Kết quả | Append-only | UPDATE/DELETE | Trạng thái phụ trợ có thể cần |
| --- | --- | --- | --- |
| **SUM** | Cộng giá trị mới | Trừ đóng góp cũ, cộng mới | Giá trị cũ theo business key |
| **COUNT** | +1 | −1/+1 tùy thao tác | ID/changelog để không đếm lặp |
| **AVG** | Duy trì sum và count | Điều chỉnh cả sum lẫn count | Bộ `(sum, count)`, không chỉ average |
| **MIN/MAX** | So với cực trị hiện tại | Nếu xóa cực trị, phải tìm cực trị kế | Multiset/index/sort hoặc recompute nhóm |
| **COUNT DISTINCT** | Thêm khóa vào set | Cần biết số lần xuất hiện/retraction | Set kèm reference count, hoặc recompute |
| **Median/percentile chính xác** | Cần giữ phân bố/thứ tự | Xóa/cập nhật phức tạp | Ordered state, histogram chính xác hoặc full |
| **Top-K đúng K** | Heap K cho append-only | Xóa/giảm điểm cần ứng viên ngoài K | Index toàn tập hoặc recompute nhóm |
| **JOIN nhiều-một** | Tra dimension phù hợp | Dimension đổi có thể ảnh hưởng nhiều fact | Reverse index, versioned dimension hoặc backfill |
| **Window aggregation** | Update state theo key+window | Bản muộn/correction thay cửa sổ cũ | Window state, watermark, retention |

**AVG là ví dụ điển hình của trạng thái gộp được:** không lấy trung bình của các trung bình theo partition nếu số lượng phần tử khác nhau. Hãy giữ **sum/count**, gộp chúng rồi tính `sum / count`.

**MIN/MAX sau DELETE:** nếu cực tiểu hiện tại bị xóa, chỉ giữ một số `min` là không đủ để biết cực tiểu kế tiếp. Có thể duy trì tập đa giá trị có count, chỉ mục theo thứ tự hoặc tính lại nhóm bị ảnh hưởng từ nguồn.

**Join có dimension thay đổi:** ngay cả khi không có fact mới, việc thay đổi phân khúc khách hàng có thể khiến hàng triệu fact cũ cần được **phân loại lại**. “Chỉ xử lý CDC của fact” có thể bỏ sót phụ thuộc của output vào dimension.

## 10. Kích thước dữ liệu, thuật toán và chi phí

### 10.1. Mô hình chi phí đơn giản

Ký hiệu:

- \(N\): số bản ghi trong phạm vi snapshot.
- \(\Delta\): số thao tác thay đổi trong kỳ.
- \(K\): số khóa tổng hợp đang lưu.
- \(T_\text{read}\): chi phí đọc/giải mã dữ liệu.
- \(T_\text{state}\): chi phí tra và cập nhật trạng thái.
- \(T_\text{publish}\): chi phí ghi và công bố kết quả.

Ước lượng khái niệm:

\[
T_{\text{full}} \approx
T_\text{read}(N)+T_\text{aggregate}(N)+T_\text{publish}(K).
\]

\[
T_{\text{incr}} \approx
T_\text{read}(\Delta)+T_\text{lookup/update}(\Delta)
+T_\text{publish}(\text{affected keys}).
\]

Nếu group-by theo khóa với map/hash state sẵn có, cập nhật một event thường chạm một hoặc hai nhóm. Nhưng giá thành thực còn có **network shuffle, random I/O, checkpoint, compaction, transaction, xử lý skew, backfill và retention**. Không được kết luận `O(Δ)` luôn nhanh hơn `O(N)` trong mọi cấu hình.

### 10.2. Ví dụ chọn phương án

| Bối cảnh | Cân nhắc chính | Hướng thường hợp lý |
| --- | --- | --- |
| 100 triệu dòng, 0,1% thay đổi/ngày, CDC đầy đủ | Full scan rất lớn, delta nhỏ | Incremental + đối soát định kỳ |
| 50 nghìn dòng, chạy mỗi đêm | Full rẻ và dễ kiểm chứng | Full có thể đơn giản hơn |
| 90% dòng được cập nhật mỗi kỳ | Duy trì delta/lookup cũng tốn nhiều | So sánh benchmark; full có thể thắng |
| Báo cáo cần median chính xác, dữ liệu xóa thường xuyên | State hỗ trợ DELETE phức tạp | Recompute nhóm/partition hoặc ordered index |
| Không có DELETE trong log, dữ liệu có xóa cứng | Delta không đầy đủ | Snapshot diff/full hoặc bổ sung CDC |
| Thay đổi quy tắc lịch sử | Kết quả cũ không còn cùng ngữ nghĩa | Backfill/full theo version mới |
| Yêu cầu dashboard phản ánh thay đổi dưới vài giây | Full có thể không đáp ứng độ trễ | Streaming incremental có checkpoint |
| Nguồn có nhiều người sửa dữ liệu lịch sử | Muộn, correction, retraction nhiều | Hybrid và kế hoạch replay/repair |

### 10.3. Bộ nhớ: incremental không nhất thiết nhỏ

Full có thể dùng **external sort, streaming group scan hoặc engine phân tán** để hạn chế RAM. Incremental có thể giữ:

- **Materialized facts** theo `paymentId` để biết preimage cho UPDATE/DELETE.
- **Aggregate state** theo `(accountId, minuteWindow)`.
- **Applied change IDs/offsets** để chống phát lại.
- **Indexes** cho join, reverse dependencies hoặc min/max.
- **Checkpoint, queue, timer và dữ liệu muộn**.

Khi có hàng trăm triệu `paymentId` hoặc hàng chục triệu group/window keys, state có thể lớn hơn nhiều so với vài chunk xử lý batch. Cần quản lý **state backend, compaction, spill, TTL và quyền truy cập**, không chỉ dùng một `HashMap` vô hạn.

### 10.4. Partition và nhóm nóng

Có thể chia state theo `paymentId` để quản lý cập nhật fact, còn summary lại theo `(accountId, minuteStartUtc)`. Một thay đổi có thể phải đi qua **hai phân vùng logic**, đặc biệt khi `accountId` đổi.

Hệ thống phân tán cần giải quyết:

- Change nào điều khiển phiên bản fact và idempotency?
- Ai sở hữu summary key hiện tại?
- Khi một event chuyển nhóm, làm sao rút **cũ** và cộng **mới** một cách nhất quán?
- Nếu worker đổi số lượng, keyed state được khôi phục/redistribute thế nào?
- Với một nhóm rất nóng, có thể dùng **local combine / hai tầng tổng hợp** hay cần thiết kế lại khóa?

Tăng partition không tự làm đúng các phép cập nhật nhiều khóa hoặc chống lại một **hot key** có lượng thay đổi lớn.

## 11. Event time, cửa sổ và thay đổi đến muộn

### 11.1. Thời gian cập nhật khác thời gian nghiệp vụ

Ba thời điểm cần phân biệt:

- **Event time:** khi thanh toán xảy ra theo nguồn nghiệp vụ.
- **Commit/change time:** khi source transaction/CDC ghi nhận UPDATE hoặc DELETE.
- **Processing time:** khi consumer áp dụng change.

Một UPDATE commit lúc 11:00 có thể sửa khoản thanh toán **đã xảy ra lúc 10:00**. Nếu báo cáo theo **phút giao dịch**, phải sửa nhóm 10:00, không dồn phần chênh lệch vào nhóm 11:00.

### 11.2. Cửa sổ đã đóng cũng có thể bị sửa

Ví dụ summary cho (A, 10:00) đã công bố 150000 VND. Sau đó, một change hợp lệ sửa P2 của phút đó từ 50000 lên 80000. Có ba chính sách phổ biến:

1. **Cho phép correction:** xuất bản summary mới **180000 VND** với revision tăng, consumer thay kết quả cũ.
2. **Giữ bảng đã chốt, lập báo cáo điều chỉnh:** không sửa bản chốt mà ghi adjustment riêng có liên kết lịch sử.
3. **Không nhận correction quá hạn:** theo hợp đồng có phê duyệt, cách ly/escalate/backfill; **không âm thầm bỏ** một sửa đổi tài chính quan trọng.

Watermark giúp engine xử lý event-time window và lateness, nhưng **không tự quyết định** thay đổi nghiệp vụ có được sửa báo cáo đã chốt hay không. Một CDC change có commit time mới vẫn có thể tác động lên **event-time window cũ**.

### 11.3. Trạng thái đã evict thì cập nhật ra sao?

Nếu group state phút 10:00 đã bị xóa khỏi bộ nhớ, consumer không thể chỉ `state[(A,10:00)] += 30000` rồi coi đây là tổng đầy đủ. Các lựa chọn:

- Đọc summary đã công bố và upsert với version/cơ chế locking thích hợp.
- Recompute lại **partition/ngày/cửa sổ** từ snapshot fact đúng.
- Dùng changelog/state backend lưu lâu hơn với retention hợp đồng.
- Xuất một **adjustment ledger** riêng và tính tổng kết hợp theo chính sách kế toán.

Dọn state quá sớm có thể làm sai số liệu; giữ toàn bộ state mãi mãi lại có thể vượt chi phí/khả năng phục hồi. Phải chốt **late correction horizon** và phương án xử lý sau hạn.

## 12. Checkpoint, replay và giao dịch đầu ra

### 12.1. Vì sao incremental cần nhất quán nhiều thành phần?

Một consumer thường cập nhật:

~~~text
currentFacts[paymentId] = latest payment/revision
summary[groupKey]       = count/sum
appliedChanges[changeId] = true
sourceOffset             = position đã xử lý
outputTable[groupKey]    = kết quả đã công bố
~~~

Nếu crash sau khi cập nhật một số thành phần, state có thể lệch. Ví dụ đã cộng C1 vào summary nhưng chưa commit offset; khi restart, C1 được đọc lại và có nguy cơ cộng thêm 30000.

Cần định nghĩa **ranh giới commit** sao cho có thể:

- Rollback những cập nhật chưa được xác nhận, hoặc
- Replay an toàn mà không làm thay đổi kết quả đã xác nhận, hoặc
- Tái dựng state từ snapshot/checkpoint và changelog theo một thứ tự xác định.

### 12.2. At-least-once, idempotency và exactly-once

- **At-least-once:** sự kiện có thể được giao lại; consumer phải chấp nhận replay.
- **Idempotent update:** áp dụng lại cùng change **không đổi** state sau lần đầu.
- **Exactly-once processing nội bộ:** engine có thể checkpoint state và source position theo một ranh giới nhất quán.
- **Exactly-once end-to-end:** còn phụ thuộc cơ chế ghi **sink**, transaction/outbox và phiên bản output; không tự xuất hiện khi gọi `MERGE` hoặc bật checkpoint.

Có thể dùng `(paymentId, revision)` hoặc `(sourcePartition, offset)` làm phần của khóa idempotency, tùy nguồn và chính sách thứ tự. Nếu change ID lặp với payload khác, báo conflict; nếu revision mới có cùng payment ID, đó **không phải bản gửi lặp**.

### 12.3. Kiểm soát phiên bản output

Một bảng báo cáo có thể lưu:

~~~text
Key: (accountId, minuteStartUtc, reportVersion)
Value: (count, totalVnd, sourceCut, ruleVersion, updatedAt)
~~~

Hoặc dùng một khóa nhóm ổn định cùng cột revision để **upsert bản hiện hành**. Consumer cần biết:

- Bản nào **mới nhất và đã được công bố**?
- Bản nào đã bị **retract/thay thế**?
- Snapshot/source cut nào tạo ra kết quả?
- Có được cộng các output revision với nhau không? **Không**, nếu chúng là **các phiên bản thay thế của cùng một tổng**.

Cách ghi vật hóa kết quả phải nhất quán với việc mỗi update mang **giá trị tổng mới** hay chỉ là **delta cần cộng**. Nếu consumer lấy giá trị tổng mới và cộng như delta, báo cáo sẽ sai ngay cả khi producer chính xác.

## 13. Đối soát incremental với full recomputation

Một thiết kế production mạnh thường dùng **full recompute như nguồn đối chứng độc lập** theo lịch hoặc khi nghi ngờ state bị lệch.

### 13.1. Các phép kiểm chứng

**Bất biến 1 — Cùng snapshot/cut, cùng kết quả.**

\[
F(S_c)=\operatorname{applyDelta}(F(S_0),\Delta_{0\to c}).
\]

Hai phía phải sử dụng **cùng hợp đồng, schema, tỷ giá/đơn vị, timezone, rule version và phạm vi dữ liệu**.

**Bất biến 2 — Không đổi khi replay cùng change.** Với change C1 đã áp dụng:

\[
apply(apply(R,C1),C1)=apply(R,C1).
\]

Điều này phụ thuộc cơ chế nhận diện ID/sequence và đảm bảo state/offset bền vững, không chỉ một `HashSet` trong RAM.

**Bất biến 3 — UPDATE bằng rút cũ/thêm mới.** Với cùng một payment thay đổi số tiền:

\[
\Delta_\text{sum}=newAmount-oldAmount.
\]

Nếu chuyển nhóm, cả **nhóm cũ và nhóm mới** phải được cập nhật, không chỉ tổng toàn tập.

**Bất biến 4 — DELETE giảm cả count và sum.** Sau khi xóa P3, nhóm B/10:01 tạm có 0 khoản và 0 VND; sau INSERT P5, nhóm có 1 khoản và 60000 VND.

**Bất biến 5 — Tổng thay đổi đúng:** ví dụ có S1=250000, delta=+20000, S2=270000 VND.

**Bất biến 6 — Không mất thao tác tại ranh giới bootstrap.** Các change có commit sau snapshot cut phải được áp dụng **đúng một lần về mặt hiệu ứng**, kể cả khi connector gửi lặp.

**Bất biến 7 — Join/nhóm không nhân hàng trái hợp đồng.** Nếu dimension một-nhiều nhưng nghiệp vụ dự kiến nhiều-một, full lẫn incremental có thể **cùng sai**. Cần thêm kiểm tra cardinality và tổng theo fact grain.

### 13.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| Chỉ INSERT P5 | B/10:01 tăng 1 khoản, +60000 | Không thêm khóa/đếm |
| UPDATE P2 50000→80000 | A/10:00 +30000, count không đổi | Cộng thẳng 80000 |
| DELETE P3 | B/10:01 −70000, count giảm 1 | Không xử lý tombstone |
| C1 được gửi lại | Không đổi output lần hai | Cộng delta hai lần |
| Cùng changeId nhưng payload khác | Conflict, không bỏ qua im lặng | Dùng `Set.contains` mà không kiểm tra payload |
| UPDATE chuyển A/10:00 sang B/10:01 | Rút cả count/sum nhóm cũ; thêm nhóm mới | Chỉ thêm nhóm mới |
| CDC đảo thứ tự rev3, rev2 | Không ghi đè state mới bằng rev2 | Xử lý theo thời điểm đến |
| Snapshot chứa C1 nhưng log bắt đầu từ C1 | Dedup/consistent cut, không cộng đôi | Chồng ranh giới |
| Snapshot tới C nhưng CDC bắt đầu sau C+5 phút | Phát hiện gap, không publish sai | Mất thay đổi |
| Xóa cứng không sinh tombstone | Incremental không được coi là đầy đủ | Tổng cũ tồn tại mãi |
| Thay đổi phân khúc dimension | Recompute/điều chỉnh các fact phụ thuộc | Chỉ đọc fact CDC |
| Xóa phần tử đang giữ MIN | Recompute min hoặc dùng multiset | Giữ min đã bị xóa |
| Cửa sổ đã evict rồi nhận correction | Theo policy correction/backfill | Khởi tạo sum từ 0 và publish sai |
| Restart sau ghi sink trước checkpoint | Không append bản tổng lặp | Thiếu idempotency |
| Đầu vào tăng và state nhiều khóa | Spill/partition/backpressure theo budget | Heap tăng không giới hạn |
| Đổi schema/state serializer | Migration hoặc rebuild có kế hoạch | Đọc sai checkpoint |
| Full và incremental cùng sai do data grain | Phải có đối soát nguồn độc lập | Chỉ so hai bảng có cùng lỗi |

### 13.3. Đối soát tập minh họa

~~~text
S1:
  paymentCount = 4
  grandTotal    = 250000 VND
  A@10:00       = 2 / 150000
  A@10:01       = 1 /  30000
  B@10:01       = 1 /  70000

Thay đổi:
  C1 UPDATE P2: +30000
  C2 DELETE P3: -70000
  C3 INSERT P5: +60000
  Delta tổng:   +20000

S2 (full và incremental phải khớp):
  paymentCount = 4
  grandTotal    = 270000 VND
  A@10:00       = 2 / 180000
  A@10:01       = 1 /  30000
  B@10:01       = 1 /  60000
~~~

Một kết quả chỉ có `grandTotal=270000` chưa đủ: nếu P2 bị cộng nhầm vào phút 10:01 và P4 bị chuyển ngược về 10:00, tổng toàn tập vẫn có thể đúng nhưng bảng theo phút sai. Cần so **tất cả khóa nhóm, count, sum, định danh nguồn và phiên bản output**.

## 14. Quan sát vận hành và quyết định khi có lỗi

### 14.1. Chỉ số hữu ích

| Metric/metadata | Vì sao cần |
| --- | --- |
| `snapshotId`, `sourceCut`, `lastAppliedOffset` | Tái lập và phát hiện mất đoạn CDC |
| `changeCountByKind` | Biết số INSERT/UPDATE/DELETE |
| `duplicateChangeCount`, `conflictingChangeId` | Phát hiện replay và vi phạm hợp đồng |
| `beforeImageMismatchCount` | Tìm mất/thứ tự sai thay đổi |
| `affectedGroupCount`, `activeGroupCount` | Đánh giá phạm vi tính toán và cardinality |
| `stateBytes`, `checkpointBytes`, `compactionLag` | Ngân sách state và khôi phục |
| `fullIncrementalMismatchCount` | Cảnh báo sai lệch khi đối soát |
| `inputRate`, `processingRate`, `queueDepth` | Backpressure |
| `eventTimeLag`, `lateCorrectionCount` | Đánh giá độ trễ và cửa sổ |
| `publishLatency`, `sinkRetryCount`, `outputRevision` | Hiệu ứng end-to-end của cập nhật |

Nên phân biệt **lỗi dữ liệu** (sai schema, before image không khớp) với **lỗi tạm thời hạ tầng** (sink timeout, broker unavailable) và **lỗi drift logic** (rule/schema/reference version thay đổi ngoài hợp đồng). Không biến một timeout lookup thành “không có bản ghi” rồi xóa khỏi báo cáo.

### 14.2. Chiến lược sửa sai và fallback

Khi phát hiện summary incremental lệch snapshot nguồn:

1. **Dừng công bố** các nhóm/phạm vi bị nghi ngờ, hoặc đánh dấu kết quả chưa được xác minh theo chính sách.
2. Ghi lại source cut, checkpoint, phiên bản, khóa bị ảnh hưởng và số chênh lệch **không kèm payload nhạy cảm**.
3. Xác minh có thiếu CDC, trùng change, sai thứ tự, thay schema/logic hay join nhân bản không.
4. Nếu có changelog đủ và checkpoint đúng, có thể **restore + replay** từ cut đáng tin.
5. Nếu thiếu preimage hoặc dữ liệu nguồn bị hỏng, **recompute từ snapshot có thẩm quyền** theo phạm vi bị ảnh hưởng.
6. **Publish output revision** và thông báo downstream cách thay thế/retract kết quả cũ.

Fallback full là một phần của thiết kế incremental đáng tin cậy, không phải dấu hiệu rằng incremental luôn sai hoặc nên bị loại bỏ.

## 15. Bài tập vận dụng

**Bài 1 — Tính delta.** Snapshot cũ có tổng 300000 VND. Có một UPDATE thay 70000 bằng 90000, một DELETE 40000 và một INSERT 25000. Tổng mới là bao nhiêu?

**Đáp án:** \(300000+(90000-70000)-40000+25000=305000\) VND.

**Bài 2 — Lỗi cộng thẳng after image.** P2 có 50000 đã nằm trong summary; CDC thông báo P2 mới là 80000. Tại sao `sum += 80000` sai?

**Đáp án:** 80000 là **trạng thái thay thế**, không phải phần chênh lệch. Phải rút 50000 rồi cộng 80000; tác động ròng là +30000, không phải +80000.

**Bài 3 — Chuyển khóa nhóm.** P4 đổi account từ A sang B nhưng tiền và event time giữ nguyên. Tổng toàn tập không đổi. Những nhóm nào cần cập nhật?

**Đáp án:** Giảm count/sum của khóa **(A, minute)** và tăng count/sum của **(B, minute)**. Chỉ kiểm tra tổng toàn tập sẽ không phát hiện lỗi nếu một trong hai nhóm bị sai.

**Bài 4 — Snapshot/CDC gap.** Snapshot nguồn phản ánh mọi commit đến offset 100. Consumer bắt đầu CDC ở offset 120. Vấn đề là gì?

**Đáp án:** Các thay đổi 101–119 có thể bị bỏ lỡ. Cần consistent cut, áp dụng log sau đúng ranh giới hoặc đọc chồng có cơ chế dedup đáng tin.

**Bài 5 — Chỉ có updated_at.** Pipeline chọn các hàng `updated_at > lastRunTime`. Nguồn xóa cứng một hàng. Incremental có phát hiện không?

**Đáp án:** Không nhất thiết, vì hàng đã xóa không còn để truy vấn. Cần tombstone/CDC, snapshot diff hoặc full recompute theo phạm vi.

**Bài 6 — AVG qua nhiều partition.** Partition A có sum=300, count=2; B có sum=100, count=1. Nên tính average toàn cục thế nào?

**Đáp án:** Merge `sum=400`, `count=3` rồi tính `400/3≈133,33`. Trung bình không trọng số của 150 và 100 là 125, sai.

**Bài 7 — MIN bị xóa.** Nhóm có giá trị [3,5,8] và chỉ lưu min=3. Khi bản ghi 3 bị DELETE, có thể cập nhật min chính xác chỉ từ min cũ và lệnh DELETE không?

**Đáp án:** Không. Cần giữ dữ liệu/thống kê đủ biết cực tiểu tiếp theo (5) hoặc recompute nhóm từ snapshot.

**Bài 8 — Streaming và correction.** Một UPDATE commit lúc 11:00 sửa khoản thu phát sinh lúc 10:00. Với KPI theo event time, cập nhật nhóm phút nào?

**Đáp án:** Phút **10:00**. Nếu cửa sổ đã chốt hoặc state đã evict, dùng correction/backfill theo hợp đồng, không dồn chênh lệch vào phút 11:00.

**Bài 9 — Chọn phương án.** Báo cáo 100 triệu hàng chỉ có 0,1% thay đổi mỗi ngày, nhưng nguồn không phát bản DELETE và không giữ lịch sử. Có thể dùng incremental an toàn ngay không?

**Đáp án:** Chưa đủ điều kiện để khẳng định. Cần bổ sung CDC/tombstone, snapshot diff hoặc kiểm soát xóa; có thể dùng full theo kỳ cho tới khi nguồn thay đổi đáng tin.

**Bài 10 — Restart.** C1 đã cập nhật summary và ghi sink nhưng crash trước khi commit offset. Điều gì cần để replay C1 không tạo thêm hiệu ứng?

**Đáp án:** ID/sequence và state bền vững, checkpoint/transaction nhất quán với source progress, cùng sink idempotent/upsert hoặc cơ chế publish giao dịch. Một `Set` in-memory không đủ sau crash.

**Bài 11 — Reference đổi.** Không có thanh toán mới, nhưng khách A chuyển phân khúc từ REGULAR sang VIP. Báo cáo giá trị đơn **theo phân khúc hiện hành** có cần thay đổi không?

**Đáp án:** Có thể cần chuyển toàn bộ đóng góp hiện hành của A giữa các nhóm phân khúc. Chỉ xử lý fact CDC sẽ không thấy thay đổi này; cần dependency tracking hoặc recompute phần fact liên quan tới thay đổi dimension.

---

**Ghi nhớ:** **Tính lại toàn bộ** lấy kết quả từ snapshot hiện hành của toàn phạm vi; **xử lý tăng dần** lấy kết quả cũ rồi áp dụng phần thay đổi một cách có kiểm soát. Tăng dần chỉ thật sự đúng khi có **delta đầy đủ, khóa/phiên bản rõ, before/after hoặc trạng thái cũ đáng tin, commit/replay idempotent và ranh giới snapshot–CDC nhất quán**. Với DATA_PROCESSING, cần so sánh **chi phí thực**, hiểu các phép không dễ đảo ngược, quản lý **state, cửa sổ, dữ liệu muộn, checkpoint, backpressure** và giữ khả năng **full recomputation để đối soát và khôi phục**.
