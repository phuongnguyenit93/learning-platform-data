# Mô hình nguồn, công đoạn xử lý và nơi nhận kết quả

> **Chương:** Thiết kế luồng  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu bằng chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; sử dụng Java Collections và Stream API, đồng thời hiểu batch, streaming, xử lý phân tán và các vấn đề vận hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ và giải thích một pipeline theo ba nhóm thành phần: **nguồn (source)**, **công đoạn xử lý (processing stage)** và **nơi nhận kết quả (sink)**.
2. Xác định đầu vào, đầu ra, điều kiện đúng/sai và cách xử lý lỗi cho từng công đoạn trước khi viết code Java.
3. Chọn cách tổ chức các phép chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp theo mục tiêu nghiệp vụ.
4. Phân biệt tác động của batch, streaming và xử lý phân tán lên thứ tự, trạng thái, thời gian và việc ghi kết quả.
5. Đề xuất cách kiểm chứng dữ liệu, chống ghi trùng và theo dõi luồng khi chạy thực tế.

## 2. Nhìn toàn bộ luồng trước khi viết phép biến đổi

Một **luồng xử lý dữ liệu** là đường đi có chủ đích của dữ liệu từ nơi phát sinh đến kết quả có thể sử dụng. Mỗi nút xử lý tiếp nhận một dạng dữ liệu, thực hiện một trách nhiệm được mô tả rõ và tạo ra dữ liệu cho bước kế tiếp. Luồng có thể phân nhánh, hợp nhất nhiều nguồn hoặc đưa bản ghi lỗi đến một nơi lưu riêng.

Hãy xét yêu cầu: *Từ các sự kiện đơn hàng, tính tổng giá trị đơn đã thanh toán theo ngày và khách hàng để phục vụ báo cáo.* Một thiết kế ở mức logic có thể là:

```mermaid
flowchart LR
    A[(Nguồn: sự kiện đơn hàng)] --> B[Đọc / giải mã]
    B --> C{Kiểm tra hợp lệ}
    C -->|Sai| X[(Sink lỗi: quarantine / DLQ)]
    C -->|Đúng| D[Chuẩn hóa và loại sự kiện trùng]
    D --> E[Lọc trạng thái PAID]
    E --> F[Nhóm theo ngày và khách hàng]
    F --> G[Tổng hợp số tiền]
    G --> H[(Sink kết quả: daily_revenue)]
    G --> I[Đối soát và chỉ số vận hành]
```

Trong sơ đồ, `source` cung cấp bản ghi, các hình chữ nhật là `stage`, còn hai nơi lưu kết quả và lỗi đều là `sink`. Mũi tên thể hiện **hợp đồng dữ liệu được truyền giữa các bước**, không chỉ là thứ tự gọi hàm.

Ví dụ này có một giả định nghiệp vụ quan trọng: mỗi sự kiện `PAID` đại diện cho một khoản tiền thanh toán được tính đúng một lần. Nếu hệ thống phát sinh nhiều sự kiện `PAID` cho cùng một khoản thanh toán, cần khóa định danh giao dịch thanh toán hoặc quy tắc cập nhật, không thể chỉ cộng tất cả các bản ghi có trạng thái `PAID`.

### Ba góc nhìn cần tách biệt

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Logic** | Dữ liệu nào đi qua phép biến đổi nào? | Kiểm tra → chuẩn hóa → lọc → tổng hợp |
| **Vật lý** | Dữ liệu và tác vụ thực sự chạy ở đâu? | File trên object storage, job Java, bảng cơ sở dữ liệu |
| **Vận hành** | Tiến độ, lỗi và khôi phục được quản lý thế nào? | Offset, checkpoint, retry, cảnh báo bản ghi lỗi |

Một sơ đồ logic đúng chưa đủ để chạy ổn định. Thiết kế cần nối được cả ba góc nhìn.

## 3. Source: mô tả rõ dữ liệu đến từ đâu

**Source** là giao diện đưa dữ liệu vào pipeline, có thể là dữ liệu hữu hạn hoặc chuỗi sự kiện chưa biết điểm kết thúc.

| Loại source | Đơn vị đọc thường gặp | Rủi ro phải thiết kế |
|---|---|---|
| File CSV/JSON/Parquet | File, dòng hoặc khối dữ liệu | File dở dang, trùng file, lỗi định dạng, thay đổi schema |
| Cơ sở dữ liệu | Snapshot hoặc bản ghi theo cursor | Snapshot không nhất quán, cập nhật đồng thời, quá tải DB |
| API bên ngoài | Trang kết quả, cursor | Rate limit, timeout, phân trang thiếu/đúp |
| Message broker (ví dụ Kafka) | Message với partition và offset | Giao hàng lặp, lệch thứ tự giữa partition, tiến độ đọc |
| CDC (change data capture) | Sự kiện thay đổi dữ liệu | Snapshot ban đầu, cập nhật/xóa, thứ tự theo khóa |

Với mỗi source, ghi thành **source contract**:

- **Định dạng và schema:** tên trường, kiểu dữ liệu, trường bắt buộc, version, cách biểu diễn `null`, đơn vị tiền, timezone.
- **Định danh:** `eventId`, `orderId`, khóa nghiệp vụ và quy tắc phát hiện bản ghi lặp.
- **Ranh giới lần đọc:** file nào, khoảng thời gian nào, `offset`/`cursor` nào, snapshot tại thời điểm nào.
- **Ngữ nghĩa thời gian:** `eventTime` là lúc sự kiện xảy ra; `ingestionTime` là lúc hệ thống nhận được. Hai thời điểm có thể chênh nhau.
- **Đảm bảo đầu vào:** bản ghi có thể đến trễ, lặp lại, mất thứ tự hoặc được cập nhật hay không.
- **Quy mô:** số bản ghi/ngày, số byte, tốc độ cao điểm, mức tăng trưởng và giới hạn đọc.

Chẳng hạn, `amount = 120000` sẽ mơ hồ nếu không có `currency = VND`; `2026-11-27 00:10` cũng mơ hồ nếu không xác định timezone. Đừng để từng `stage` tự đoán ý nghĩa của dữ liệu nguồn.

Đọc source nên tách khỏi nghiệp vụ: *adapter* chịu trách nhiệm đọc, giải mã và phát bản ghi có kiểu; các công đoạn sau xử lý dữ liệu mà không cần biết nó đến từ CSV hay message broker. Điều này làm luồng dễ thử nghiệm và có thể thay nguồn mà ít ảnh hưởng logic.

## 4. Processing stage: mỗi công đoạn một hợp đồng

Một stage nên có tên dựa trên hành vi, đầu vào/đầu ra được mô tả rõ và phương án xử lý bản ghi lỗi. Sau đây là các công đoạn thường thấy trong `DATA_PROCESSING`:

| Công đoạn | Ví dụ đầu vào → đầu ra | Lưu ý thiết kế |
|---|---|---|
| Giải mã và kiểm tra | JSON → `OrderEvent`, bản ghi lỗi → quarantine | Phân biệt lỗi cú pháp với lỗi nghiệp vụ |
| Chuẩn hóa | `" paid "` → `"PAID"`; mã khách hàng được trim | Quy định locale, timezone, đơn vị đo |
| Lọc | Chỉ nhận sự kiện thanh toán thành công | Có thể làm giảm số bản ghi; nêu rõ bản ghi nào bị loại |
| Biến đổi (`map`) | Event → dữ liệu phục vụ báo cáo | Ưu tiên hàm xác định, không gây tác dụng phụ |
| Join / enrich | Đơn hàng + thông tin khách hàng → bản ghi mở rộng | Chọn khóa join, xử lý thiếu dữ liệu và thời điểm hiệu lực |
| Gom nhóm và tổng hợp | `(ngày, khách)` → tổng tiền | Cần nhớ trạng thái giữa các bản ghi; quan tâm dữ liệu trùng |
| Sắp xếp / phân vùng | Theo `customerId`, `eventTime` | Thứ tự có thể chỉ được đảm bảo trong từng phân vùng |
| Định dạng đầu ra | Kết quả tổng hợp → hàng của bảng | Chọn khóa duy nhất, kiểu số và quy tắc ghi |

Trong luồng thực tế, `filter` có thể loại bản ghi hợp lệ vì **không thuộc mục tiêu báo cáo**, còn `validate` xác định bản ghi **không thỏa hợp đồng**. Không nên gộp hai lý do thành một bộ đếm “bỏ qua” vì sẽ mất khả năng đối soát.

### Stage có trạng thái và không trạng thái

`trim`, chuyển chữ hoa, kiểm tra trường bắt buộc và ánh xạ một bản ghi sang một bản ghi mới thường là **stateless**: kết quả phụ thuộc vào đầu vào hiện tại và quy tắc xử lý. Ngược lại, loại trùng, join nhiều bản ghi, đếm, `groupingBy` hay tính tổng theo cửa sổ là **stateful**: cần giữ dữ liệu giữa các lần xử lý.

Với stage có trạng thái, trả lời trước:

1. **Khóa trạng thái** là gì: `eventId`, `customerId`, hay `(customerId, day)`?
2. **Trạng thái được giữ ở đâu:** bộ nhớ tiến trình, database, hoặc state store phân tán?
3. **Tồn tại bao lâu:** một lần chạy batch, tới khi đóng cửa sổ, hay theo TTL?
4. **Khôi phục thế nào:** đọc lại dữ liệu nguồn, checkpoint, changelog hay snapshot?
5. **Đầu vào đến trễ/sửa/xóa:** cập nhật kết quả cũ, phát bản ghi bù hay đưa vào luồng đối soát?

Không thiết kế trạng thái từ đầu dễ dẫn tới tổng sai sau khi restart, tốn bộ nhớ hoặc không xử lý được sự kiện đến muộn.

### Join cần một giả định thời gian

Giả sử đơn hàng có `customerId` và cần thêm hạng khách hàng (`tier`). Với batch, có thể join sự kiện với bảng khách hàng tại một snapshot đã xác định. Với streaming, `tier` của một khách hàng có thể thay đổi: pipeline phải chọn **giá trị hiện tại lúc xử lý** hoặc **giá trị có hiệu lực tại `eventTime`**. Hai lựa chọn đều hợp lý cho các nghiệp vụ khác nhau nhưng có thể tạo kết quả khác nhau. Cần ghi rõ quy tắc join, khóa, cách xử lý khi không khớp và phiên bản dữ liệu tra cứu.

## 5. Sink: xác định “kết quả đúng” được ghi ra sao

**Sink** là đích nhận dữ liệu đã xử lý: bảng quan hệ, kho phân tích, file báo cáo, cache, search index, topic mới hoặc hệ thống nhận cảnh báo. Có thể có nhiều sink từ cùng một pipeline: **kết quả nghiệp vụ**, **bản ghi lỗi**, **chỉ số/đối soát**.

Thiết kế sink cần xác định:

| Quyết định | Câu hỏi | Ví dụ với `daily_revenue` |
|---|---|---|
| Kiểu kết quả | Append sự kiện hay snapshot hiện tại? | Tổng tiền mới nhất cho mỗi `(day, customerId)` |
| Khóa ghi | Điều gì xác định một hàng duy nhất? | Khóa chính `(day, customer_id)` |
| Cách ghi | Insert, append, upsert hay thay cả partition? | Upsert theo khóa chính |
| Độ chính xác | Có chấp nhận sự kiện lặp hoặc ghi trễ? | Ghi lại một kết quả không làm nhân đôi doanh thu |
| Nguyên tử | Khi ghi nhiều hàng, lỗi giữa chừng xử lý thế nào? | Transaction hoặc commit theo partition/batch |
| Hợp đồng tiêu thụ | Người đọc kỳ vọng kiểu số, độ mới, timezone nào? | `DECIMAL`, ngày UTC, cập nhật sau mỗi lần chạy |
| Bảo trì | Retention, backfill, kiểm soát truy cập ra sao? | Giữ lịch sử và chạy lại có thể kiểm soát |

**Idempotency (tính lặp lại an toàn)** nghĩa là thực hiện cùng một thao tác với cùng đầu vào nhiều lần vẫn tạo trạng thái kết quả tương đương một lần. Ví dụ, `UPSERT daily_revenue SET total = 150000` theo khóa ổn định có thể idempotent; `UPDATE daily_revenue SET total = total + 150000` sẽ bị cộng lặp nếu retry. Dù upsert, kết quả tính toán vẫn có thể sai nếu nguồn chứa bản ghi trùng chưa được xử lý.

**Không đánh đồng việc xử lý thành công với việc ghi thành công.** Nếu đã ghi vào sink nhưng tiến độ đọc chưa được xác nhận, lần chạy sau có thể đọc lại cùng bản ghi. Đảm bảo *exactly-once từ đầu đến cuối* đòi hỏi cơ chế phối hợp giữa source, state và sink (chẳng hạn transaction hoặc checkpoint/sink hỗ trợ), không xuất hiện tự động chỉ vì Java Stream chạy một lần.

## 6. Thiết kế hợp đồng giữa các bước

Hợp đồng (`contract`) giúp code, dữ liệu và kiểm thử thống nhất ý nghĩa. Với luồng đơn hàng, ta có thể mô tả:

| Ranh giới | Dữ liệu tối thiểu | Bất biến cần giữ | Lỗi đi đâu? |
|---|---|---|---|
| Source → validate | `eventId`, `orderId`, `customerId`, `occurredAt`, `status`, `amount`, `currency` | Có thể nhận trùng hoặc đến sai thứ tự; chưa tin dữ liệu | Bản ghi không giải mã được → sink lỗi |
| Validate → normalize | Bản ghi đúng kiểu, có các trường cần thiết | Số tiền không âm; thời gian hợp lệ; tiền tệ được hỗ trợ | Quarantine kèm mã lý do |
| Normalize → filter | Trạng thái viết hoa, mã được trim | `eventId` dùng nhận biết sự kiện lặp | Bản ghi trùng được đếm riêng |
| Filter → aggregate | Chỉ các khoản `PAID` cần tính | Cùng một quy tắc ngày UTC; tiền cùng đơn vị | Lỗi xử lý được ghi nhận và cảnh báo |
| Aggregate → sink | `(day, customerId, total)` | Tổng dùng `BigDecimal`, khóa ghi ổn định | Retry có giới hạn; sau đó cảnh báo/điều tra |

Một số bất biến xuyên suốt cần đặc biệt kiểm chứng:

- **Không tự đổi đơn vị:** nếu nhận nhiều loại tiền tệ, phải tính theo từng `currency` hoặc chuyển đổi theo tỷ giá có nguồn và thời điểm xác định; không cộng trực tiếp VND với USD.
- **Không làm mất dấu vết:** giữ `eventId`, thời điểm và nguồn ở giai đoạn cần đối soát, hoặc lưu tham chiếu truy vết tương đương.
- **Không bỏ lỗi trong im lặng:** số bản ghi đọc phải đối soát được với số đã nhận, bị lọc hợp lệ, bị loại trùng và lỗi; lưu ý phép join một-nhiều có thể làm số bản ghi tăng nên phải so theo từng ranh giới.
- **Không thay đổi ngữ nghĩa thời gian ngầm định:** ngày theo UTC có thể khác ngày theo giờ Việt Nam (`Asia/Ho_Chi_Minh`); chọn một timezone nghiệp vụ và dùng nhất quán.

## 7. Ví dụ batch với Java Collections và Stream API

Ví dụ Java 17 dưới đây mô phỏng một source đã giải mã ra `List<OrderEvent>`. Code phân tách bước kiểm tra/chuẩn hóa/loại trùng, rồi dùng Stream API để lọc, nhóm và tổng hợp. `System.out.printf` chỉ mô phỏng thao tác ghi sink; hệ thống thực tế phải dùng repository hoặc writer có khóa và quy tắc commit rõ ràng.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class OrderFlowExample {
    record OrderEvent(
        String eventId,
        String orderId,
        String customerId,
        Instant occurredAt,
        String status,
        BigDecimal amount,
        String currency
    ) {}

    record DailyKey(LocalDate day, String customerId) {}

    public static void main(String[] args) {
        // SOURCE: dữ liệu mẫu đã được giải mã sang kiểu Java.
        List<OrderEvent> source = List.of(
            new OrderEvent("ev-1", "ord-1", "c-01",
                Instant.parse("2026-11-27T01:00:00Z"), " paid ",
                new BigDecimal("120000"), "VND"),
            new OrderEvent("ev-2", "ord-2", "c-01",
                Instant.parse("2026-11-27T03:00:00Z"), "PAID",
                new BigDecimal("30000"), "VND"),
            new OrderEvent("ev-2", "ord-2", "c-01",
                Instant.parse("2026-11-27T03:00:00Z"), "PAID",
                new BigDecimal("30000"), "VND"), // bản sao sự kiện
            new OrderEvent("ev-3", "ord-3", "c-02",
                Instant.parse("2026-11-27T04:00:00Z"), "PENDING",
                new BigDecimal("10000"), "VND"),
            new OrderEvent("ev-4", "ord-4", "c-02",
                Instant.parse("2026-11-27T05:00:00Z"), "PAID",
                new BigDecimal("-10000"), "VND") // dữ liệu sai hợp đồng
        );

        // STAGE 1: kiểm tra, chuẩn hóa, nhận biết sự kiện trùng.
        List<OrderEvent> normalized = new ArrayList<>();
        List<OrderEvent> rejected = new ArrayList<>();
        Set<String> seenEventIds = new HashSet<>();
        int duplicates = 0;

        for (OrderEvent e : source) {
            if (e.eventId() == null || e.eventId().isBlank()
                    || e.orderId() == null || e.orderId().isBlank()
                    || e.customerId() == null || e.customerId().isBlank()
                    || e.occurredAt() == null || e.status() == null
                    || e.amount() == null || e.amount().signum() < 0
                    || e.currency() == null
                    || !"VND".equalsIgnoreCase(e.currency().strip())) {
                rejected.add(e);
                continue;
            }

            String eventId = e.eventId().strip();
            if (!seenEventIds.add(eventId)) {
                duplicates++;
                continue;
            }

            normalized.add(new OrderEvent(
                eventId,
                e.orderId().strip(),
                e.customerId().strip(),
                e.occurredAt(),
                e.status().strip().toUpperCase(Locale.ROOT),
                e.amount(),
                "VND"
            ));
        }

        // STAGE 2: lọc rồi tổng hợp. Chỉ cộng tiền tệ VND.
        Map<DailyKey, BigDecimal> dailyTotals = normalized.stream()
            .filter(e -> "PAID".equals(e.status()))
            .collect(Collectors.groupingBy(
                e -> new DailyKey(
                    e.occurredAt().atZone(ZoneOffset.UTC).toLocalDate(),
                    e.customerId()
                ),
                Collectors.reducing(
                    BigDecimal.ZERO, OrderEvent::amount, BigDecimal::add
                )
            ));

        // SINK (minh họa): thực tế dùng UPSERT theo (day, customerId).
        dailyTotals.forEach((key, total) -> System.out.printf(
            "UPSERT day=%s customer=%s totalVnd=%s%n",
            key.day(), key.customerId(), total.toPlainString()
        ));
        System.out.printf("Rejected=%d, duplicates=%d%n",
            rejected.size(), duplicates);
    }
}
```

Với đầu vào mẫu, sink hiển thị tổng **150000 VND** cho khách hàng `c-01` ngày `2026-11-27` theo UTC, cùng `Rejected=1, duplicates=1`. Bản ghi `PENDING` hợp lệ nhưng không góp vào doanh thu; bản ghi số tiền âm bị từ chối, còn bản sao `ev-2` không được cộng lại.

Một số giới hạn **có chủ đích** của ví dụ:

- `HashSet` chỉ loại trùng trong một lần chạy và không tồn tại sau restart. Streaming cần state store, TTL/checkpoint hoặc khóa duy nhất bền vững theo hợp đồng nguồn.
- `eventId` nhận biết message phát lại; nếu hai sự kiện khác ID cùng biểu diễn một khoản thanh toán, phải xác định thêm khóa giao dịch thanh toán để tránh tính hai lần.
- `List` giữ toàn bộ dữ liệu trong bộ nhớ, không phù hợp với file cực lớn hoặc stream vô hạn. Với batch lớn, đọc theo chunk hoặc dùng công cụ xử lý ngoài bộ nhớ; với streaming, cần state/window có giới hạn.
- Ví dụ chưa xử lý hoàn tiền, hủy đơn sau thanh toán, thay đổi trạng thái hồi tố hoặc chuyển đổi tiền tệ. Các trường hợp đó phải được mô hình hóa bằng sự kiện điều chỉnh, phép cập nhật hoặc phép tính lại phù hợp.
- `System.out` không phải database sink; khi tích hợp thực, cần kiểm chứng transaction, retry, tính idempotent và khả năng đối soát.

## 8. Cùng một luồng logic trong batch, streaming và phân tán

| Khía cạnh | Batch | Streaming | Phân tán (batch hoặc streaming) |
|---|---|---|---|
| Biên dữ liệu | Tập hữu hạn theo file/kỳ chạy | Dòng liên tục, không biết điểm kết thúc | Chia dữ liệu và tác vụ cho nhiều nút |
| Cách tổng hợp | Theo tập dữ liệu của lần chạy | Theo cửa sổ hoặc bảng trạng thái cập nhật | Cần phân vùng theo khóa và gộp kết quả |
| Tiến độ | Job ID, file/partition đã xử lý | Offset, checkpoint, watermark | Theo task/partition và checkpoint phối hợp |
| Xử lý lại | Chạy lại kỳ, ghi đè/upsert có kiểm soát | Replay message, phục hồi state | Tránh tính trùng khi task retry hoặc chuyển nút |
| Rủi ro chính | Dữ liệu quá lớn, job lỗi giữa chừng | Đến trễ, backpressure, state tăng | Shuffle, skew, thứ tự, lỗi một phần |

**Batch:** Nếu chạy báo cáo doanh thu mỗi đêm, chọn ranh giới dữ liệu rõ ràng như `occurredAt` trong ngày UTC và lưu `runId`. Cần xử lý trường hợp đơn hàng của hôm qua được cập nhật sau lần chạy: tính lại partition/ngày liên quan hoặc phát sự kiện điều chỉnh.

**Streaming:** Giả sử mỗi event làm cập nhật tổng doanh thu ngay lập tức. Nếu cần kết quả theo từng ngày, phải xác định cửa sổ ngày và điều kiện chốt kết quả. `watermark` là cơ chế ước lượng tiến độ thời gian sự kiện; nó giúp quyết định thời điểm coi một cửa sổ đủ dữ liệu, nhưng không bảo đảm mọi sự kiện đến trước đó. Sự kiện đến sau ngưỡng chấp nhận cần chính sách rõ: cập nhật lại, đưa sang luồng trễ hoặc đối soát batch.

**Phân tán:** Các bản ghi của cùng `(day, customerId)` thường phải được gom về cùng nơi duy trì trạng thái tổng; việc chia partition sai có thể tạo nhiều tổng cục bộ chưa được hợp nhất. Khóa phân vùng có độ lệch cao (một khách hàng phát sinh phần lớn sự kiện) gây **skew**, khiến một nút chậm và giảm thông lượng toàn luồng. Phân tán cũng buộc chú ý việc tái xử lý task sau lỗi, shuffle và các giới hạn thứ tự.

## 9. Đường đi khi có lỗi, nghẽn tải và dữ liệu đến trễ

Để pipeline vận hành được, hãy vẽ **đường đi lỗi** ngay trong thiết kế:

```mermaid
flowchart TD
    A[Đọc bản ghi] --> B{Bản ghi có hợp lệ?}
    B -->|Không| C[(Quarantine + mã lỗi + nguồn gốc)]
    B -->|Có| D[Xử lý nghiệp vụ]
    D --> E{Ghi sink thành công?}
    E -->|Có| F[Xác nhận tiến độ / checkpoint]
    E -->|Lỗi tạm thời| G[Retry có giới hạn + backoff]
    G --> E
    E -->|Lỗi không phục hồi / vượt ngưỡng| H[(Lưu lỗi + cảnh báo)]
```

Sơ đồ biểu diễn thứ tự quyết định về mặt logic, không áp đặt một giao thức commit duy nhất. Việc checkpoint hoặc xác nhận offset chỉ được thực hiện sau khi đáp ứng bảo đảm ghi kết quả mà hệ thống chọn; cách phối hợp cụ thể phụ thuộc source và sink.

### Phân loại lỗi để xử lý đúng

- **Dữ liệu không hợp lệ:** thiếu trường, sai schema, tiền tệ không hỗ trợ. Lưu bản gốc (hoặc tham chiếu an toàn), mã lỗi và metadata để sửa hoặc replay sau.
- **Lỗi hạ tầng tạm thời:** timeout DB, mạng gián đoạn, broker chậm. Retry có giới hạn với backoff và jitter; không retry vô tận khiến toàn luồng tắc nghẽn.
- **Lỗi logic hoặc bất biến:** tổng âm bất thường, join tạo số lượng hàng ngoài kỳ vọng, sai lệch đối soát. Ghi nhận và cảnh báo; quyết định dừng job hoặc cách ly dữ liệu theo mức nghiêm trọng.

**Backpressure** xuất hiện khi tốc độ dữ liệu đến vượt năng lực xử lý/ghi. Ví dụ source nhận 10.000 event/giây nhưng sink chỉ ghi được 3.000 event/giây trong thời gian dài; hàng đợi hoặc state sẽ tăng. Biện pháp có thể gồm giới hạn tốc độ đọc, batch write, tăng năng lực sink, phân vùng hợp lý và theo dõi queue lag. Không xử lý bằng cách âm thầm bỏ bớt event nghiệp vụ.

**Khôi phục sau lỗi:** phải biết đơn vị có thể phát lại (`file`, `partition`, `offset`), vị trí trạng thái đã lưu và dữ liệu nào đã ghi sink. Khi chạy lại, kết quả phải có khả năng kiểm chứng, đặc biệt ở các stage stateful.

## 10. Kiểm chứng thiết kế và quan sát khi chạy

Chỉ số cần gắn với **ranh giới stage** và với cùng một kỳ/đơn vị đo. Ví dụ:

| Chỉ số / kiểm tra | Ý nghĩa | Hành động khi bất thường |
|---|---|---|
| `records_read`, `records_valid`, `records_rejected` | Số bản ghi đọc và kết quả validation | Điều tra tỷ lệ bản ghi lỗi tăng |
| `records_duplicate`, `records_filtered` | Phân biệt phát lại và lọc theo nghiệp vụ | Xem lại khóa sự kiện hoặc điều kiện lọc |
| Số nhóm, tổng tiền, số giao dịch | Đối soát sản phẩm dữ liệu | So với nguồn độc lập và các kỳ trước |
| Processing latency, sink latency | Đo độ trễ từng stage | Xác định bước nghẽn |
| Consumer lag / backlog | Nguồn có đến nhanh hơn năng lực xử lý? | Điều tiết tải hoặc mở rộng điểm nghẽn |
| Checkpoint age, retry count, DLQ size | Sức khỏe khôi phục và xử lý lỗi | Cảnh báo, replay có kiểm soát |
| Event-time lateness, late records | Độ muộn so với cửa sổ/watermark | Điều chỉnh chính sách dữ liệu trễ |

Khi thử nghiệm, chuẩn bị ít nhất các trường hợp: dữ liệu hợp lệ; trường bắt buộc thiếu; trùng `eventId`; trạng thái không cần tính; khác timezone ở sát nửa đêm; sự kiện đến sai thứ tự; retry sau khi sink đã ghi; sự kiện tới muộn; nhiều bản ghi cùng khóa; nguồn rỗng; và bản ghi làm join không có đối tác. Với batch, so sánh kết quả chạy lần thứ hai cùng dữ liệu với lần thứ nhất để phát hiện ghi cộng dồn sai.

Đối soát theo số lượng cũng phải hiểu phép biến đổi: `filter` làm giảm bản ghi, `flatMap` hoặc join một-nhiều có thể tăng bản ghi, `groupBy` gộp nhiều bản ghi thành ít nhóm. Vì thế không thể đòi hỏi số hàng của mọi stage bằng nhau; cần mô tả kỳ vọng ở từng ranh giới.

## 11. Quy trình thiết kế một pipeline mới

1. **Nêu đầu ra cần dùng:** chỉ số gì, ai dùng, độ mới cần đạt, phạm vi thời gian và định nghĩa nghiệp vụ chính xác.
2. **Liệt kê nguồn và hợp đồng nguồn:** vị trí, schema, khóa, thời gian, tần suất, giới hạn tải, khả năng replay.
3. **Vẽ luồng logic:** mỗi stage làm gì; luồng nào bị lọc, bị từ chối hoặc được join; đánh dấu stage có trạng thái.
4. **Chọn sink và hợp đồng ghi:** bảng hoặc message, khóa kết quả, append/upsert, quy tắc cập nhật và khả năng chịu retry.
5. **Quyết định cách chạy:** batch hay streaming; nếu phân tán, chọn khóa phân vùng và cách hợp nhất trạng thái; xác định watermark/TTL khi cần.
6. **Thiết kế lỗi và khôi phục:** quarantine, retry, checkpoint, replay, backfill và đối soát.
7. **Viết ví dụ dữ liệu nhỏ rồi kiểm chứng:** thử ca trùng, đến trễ, sai schema, không khớp join và restart trước khi mở rộng quy mô.

Đầu ra tối thiểu của bước thiết kế nên gồm: một sơ đồ source → stages → sinks; schema/contract tại từng ranh giới; danh sách giả định nghiệp vụ; quyết định về trạng thái và thời gian; mô tả ngữ nghĩa ghi; và bộ ví dụ dùng để kiểm chứng.

## 12. Bài tập vận dụng

Một hệ thống nhận hai nguồn: `orders` chứa đơn hàng và `payments` chứa các giao dịch thanh toán. Cần tạo báo cáo tổng doanh thu thanh toán thành công theo ngày và khu vực khách hàng; dữ liệu có thể đến trễ 48 giờ, `payments` có thể được phát lại, và thông tin khu vực khách hàng có thể thay đổi.

Hãy thiết kế sơ đồ nguồn → stages → sinks, rồi tự trả lời:

1. Khóa nào dùng để join đơn hàng với thanh toán? Một đơn có thể có nhiều lần thanh toán không?
2. Cần khóa nào để loại trùng thanh toán, và lưu trạng thái loại trùng trong bao lâu?
3. Khu vực khách hàng được lấy theo thời điểm thanh toán hay theo dữ liệu hiện tại?
4. Cửa sổ báo cáo theo ngày thuộc timezone nào? Sau 48 giờ, sự kiện đến trễ được cập nhật hay đưa sang quy trình đối soát?
5. Khi sink đã ghi kết quả nhưng job chết trước checkpoint, cơ chế nào tránh nhân đôi doanh thu?
6. Những chỉ số nào giúp chứng minh kết quả có thể giải thích và truy vết đến bản ghi nguồn?

Một thiết kế tốt không chỉ có phép `filter`, `map`, `join` hay `collect` đúng cú pháp. Nó còn chỉ ra dữ liệu đến từ đâu, từng công đoạn cam kết điều gì, kết quả được ghi thế nào và toàn bộ luồng phản ứng ra sao khi dữ liệu hoặc hạ tầng không diễn ra như dự kiến.
