# Xác định khoảng thời gian và thời điểm đánh giá

Trong **DATA_QUALITY**, nhận định “99% đơn hàng đầy đủ” chỉ có ý nghĩa khi trả lời được: **99% của những đơn hàng nào, trong khoảng thời gian nào, theo trạng thái dữ liệu ở thời điểm nào?** Cùng một pipeline, số liệu chất lượng có thể thay đổi nếu chọn ngày theo giờ phát sinh sự kiện, giờ dữ liệu được nạp, hoặc giờ chạy kiểm tra. Một bản ghi đến muộn cũng có thể khiến báo cáo của ngày hôm trước bị thay đổi.

Bài thuộc chương **Ngữ cảnh đánh giá** tập trung vào cách đặt **cửa sổ thời gian (evaluation window)** và **thời điểm chốt quan sát (evaluation time / as-of time)** trước khi profiling, xác định quy tắc và chỉ số, phát hiện bất thường hoặc xử lý bản ghi lỗi bằng SQL/Java. Đây là tiền đề để so sánh chính xác các kỳ đánh giá về tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **thời điểm sự kiện**, **thời điểm dữ liệu được tiếp nhận**, **thời điểm kiểm tra** và **thời điểm hiệu lực của dữ liệu tham chiếu**.
2. Thiết kế cửa sổ đánh giá theo giờ, ngày nghiệp vụ hoặc chu kỳ chạy pipeline; xác định ranh giới, múi giờ và quy tắc nhận dữ liệu đến muộn.
3. Chọn đúng quần thể bản ghi làm mẫu số cho các chỉ số chất lượng và phân biệt **kết quả tạm thời** với **kết quả đã chốt**.
4. Viết truy vấn SQL và xử lý Java có thể tái lập cùng một tập dữ liệu tại một thời điểm đánh giá đã ghi nhận.
5. Nhận diện khi nào cần mở lại kỳ, tính lại chỉ số và quản lý phiên bản kết quả.

## 2. Tại sao phải xác định ngữ cảnh thời gian?

Xét yêu cầu: “Tính tỷ lệ đơn hàng có mã khách hàng trong ngày 09/12/2026”.

Nếu không chỉ rõ ngữ cảnh, ít nhất bốn cách hiểu có thể xuất hiện:

- Đơn hàng **phát sinh** trong ngày 09/12/2026, dù được nạp vào hệ thống ngày hôm sau.
- Đơn hàng **được hệ thống tiếp nhận** trong ngày 09/12/2026, dù phát sinh từ ngày trước.
- Các đơn hàng đang tồn tại trong bảng **tại lúc chạy kiểm tra** ngày 10/12/2026.
- Các đơn hàng trong ngày 09/12/2026 được quan sát **đến 01:30 ngày 10/12/2026** và chốt làm số liệu cuối kỳ.

Cả bốn cách đều có thể phục vụ mục tiêu riêng. Tuy nhiên, chúng tạo ra **tử số, mẫu số và cách xử lý dữ liệu đến muộn khác nhau**. Vì vậy không được gộp chúng thành một chỉ số mà thiếu định nghĩa.

## 3. Phân biệt các mốc thời gian trong dữ liệu

| Mốc thời gian | Ý nghĩa | Câu hỏi cần làm rõ |
|---|---|---|
| **Event time** (event_at) | Thời điểm sự kiện nghiệp vụ xảy ra | Đơn được đặt lúc nào? Giao dịch thuộc ngày nào? |
| **Ingestion time** (ingested_at) | Thời điểm hệ thống nhận/lưu bản ghi | Bản ghi xuất hiện trong nền tảng dữ liệu lúc nào? |
| **Processing time** (processed_at) | Thời điểm một tác vụ xử lý bản ghi | Pipeline thực thi phép biến đổi hoặc kiểm tra lúc nào? |
| **Evaluation time** (evaluated_at) | Mốc quan sát dùng để kết luận một kỳ đánh giá | Tại thời điểm chốt này, những bản ghi nào đã có thể nhìn thấy? |
| **Reference effective time** (valid_from / valid_to) | Thời gian một quy tắc hoặc giá trị tham chiếu có hiệu lực | Đối chiếu theo bảng giá, trạng thái hay hợp đồng phiên bản nào? |

Ví dụ: đơn đặt lúc **23:55 ngày 09/12** nhưng đến kho dữ liệu lúc **00:15 ngày 10/12**. Nếu phân loại theo event time, đơn thuộc ngày 09/12; nếu phân loại theo ingestion time, đơn thuộc ngày 10/12. Nếu kiểm tra được chạy lúc 00:05 ngày 10/12, lúc đó đơn còn chưa xuất hiện.

**Event time** phù hợp để đánh giá chất lượng của nghiệp vụ theo ngày phát sinh. **Ingestion time** phù hợp để giám sát những gì pipeline tiếp nhận, đo chậm trễ và kiểm tra SLA nạp dữ liệu. **Processing time** giúp quan sát vận hành nhưng có thể thay đổi khi chạy lại job; không nên mặc nhiên dùng làm thời điểm phát sinh nghiệp vụ.

## 4. Hai khái niệm phải được định nghĩa độc lập

### 4.1. Khoảng thời gian đánh giá: *đánh giá nhóm bản ghi nào?*

Một cửa sổ thường được ký hiệu là:

**W = [start_at, end_at)**

Đây là khoảng **bao gồm đầu và loại trừ cuối**. Bản ghi tại đúng start_at được tính; bản ghi tại đúng end_at thuộc cửa sổ kế tiếp.

Ví dụ theo giờ Việt Nam, ngày nghiệp vụ **09/12/2026** là:

- start_at = **2026-12-09 00:00:00 +07:00**
- end_at = **2026-12-10 00:00:00 +07:00**
- Điều kiện lọc: **event_at >= start_at AND event_at < end_at**

Cách viết này tránh đếm trùng ở ranh giới giữa hai ngày và không phụ thuộc độ chính xác mili-giây hay micro-giây của timestamp. Không nên cố đặt cuối ngày thành “23:59:59.999”.

Có ba kiểu cửa sổ thường gặp:

| Kiểu | Cách xác định | Khi nào dùng |
|---|---|---|
| **Tumbling** (không chồng lấn) | Mỗi sự kiện thuộc đúng một cửa sổ liên tiếp, ví dụ từng ngày | Báo cáo ngày, tổng hợp kiểm tra theo từng lô |
| **Sliding** (trượt, có chồng lấn) | Ví dụ 24 giờ gần nhất, cập nhật mỗi giờ | Quan sát xu hướng tỷ lệ lỗi hoặc độ trễ |
| **Session / kỳ nghiệp vụ** | Theo phiên giao dịch, ca làm việc, kỳ đối soát hoặc thời điểm đóng sổ | Chỉ số phụ thuộc ngữ cảnh nghiệp vụ, không đơn thuần theo lịch |

Ở cửa sổ trượt, cùng một bản ghi có thể xuất hiện trong nhiều lần đánh giá. Điều này là có chủ đích; không được cộng tổng các cửa sổ trượt để coi như số bản ghi duy nhất.

### 4.2. Thời điểm đánh giá: *ta đã biết những gì vào lúc đó?*

**evaluated_at** là mốc “as-of” khi kiểm tra một cửa sổ. Dữ liệu chỉ được tính là đã quan sát nếu nó đã được tiếp nhận **không muộn hơn mốc đó**. Ví dụ:

- Kiểm tra lúc **00:05**: đơn đến lúc 00:15 chưa thể được đưa vào.
- Kiểm tra lại lúc **00:30**: đơn đó đã hiện diện và có thể được đánh giá.
- Chốt kỳ lúc **01:30**: cần một quy tắc nhất quán về những đơn đến sau 01:30.

Có thể chạy nhiều lần đánh giá trên **cùng một W** với evaluated_at khác nhau. Kết quả có thể khác nhau mà không phải do lỗi tính toán: dữ liệu nguồn đã thay đổi hoặc có bản ghi đến muộn.

Nếu một kỳ cần báo cáo cố định, phải lưu **cửa sổ, thời điểm chốt và phiên bản kết quả**; thời điểm job thực sự hoàn tất không tự động thay thế evaluated_at.

## 5. Múi giờ, lịch nghiệp vụ và ranh giới ngày

Timestamp trong cơ sở dữ liệu có thể lưu dạng **UTC**, trong khi ngày nghiệp vụ được hiểu theo **Asia/Ho_Chi_Minh (UTC+07:00)**. Ngày 09/12/2026 tại Việt Nam tương ứng khoảng UTC:

**[2026-12-08 17:00:00Z, 2026-12-09 17:00:00Z)**.

Quy trình khuyến nghị:

1. Chủ dữ liệu xác định **múi giờ của nghiệp vụ** và lúc bắt đầu ngày/ca, ví dụ 00:00 hoặc 06:00.
2. Chuyển ranh giới địa phương sang các **thời điểm tuyệt đối (Instant/UTC)** để truy vấn.
3. Lưu cùng lúc **business_date**, **timezone**, **start_at** và **end_at** trong cấu hình đánh giá.
4. Dùng chuẩn cùng múi giờ để đối chiếu giữa các nguồn; không so sánh chuỗi ngày giờ chưa gắn múi giờ.

**Lưu ý:** các múi giờ có chuyển giờ mùa hè (DST) có ngày dài **23 hoặc 25 giờ**. Với nghiệp vụ theo ngày địa phương, hãy tính hai mốc đầu ngày kế tiếp theo **múi giờ**, thay vì mặc định cộng đúng 24 giờ. Múi giờ Asia/Ho_Chi_Minh không áp dụng DST hiện nay, nhưng mã nguồn có thể được dùng cho hệ thống nhiều quốc gia.

## 6. Dữ liệu đến muộn, thời gian chờ và trạng thái chốt kỳ

Dữ liệu đến muộn là bản ghi có **event time thuộc cửa sổ đã qua** nhưng ingestion time xuất hiện sau một mốc mong đợi. Cần xác định ba giá trị khác nhau:

- **end_at:** thời điểm kết thúc khoảng sự kiện cần đánh giá.
- **allowed_lateness / grace period:** khoảng chờ thêm để nhận các bản ghi thuộc kỳ đó.
- **finalize_at = end_at + allowed_lateness:** thời điểm hệ thống có thể chốt kết quả theo chính sách đã chọn.

Đối với cửa sổ ngày 09/12/2026 tại Việt Nam và thời gian chờ **90 phút**:

| Mốc | Giờ Việt Nam | Vai trò |
|---|---|---|
| Bắt đầu kỳ | 09/12 00:00 | Mở cửa sổ sự kiện |
| Kết thúc kỳ | 10/12 00:00 | Ngừng nhận sự kiện **phát sinh trong kỳ** |
| Chốt kỳ dự kiến | 10/12 01:30 | Hết thời gian chờ bản ghi đến muộn |
| Chạy đánh giá cuối kỳ | 10/12 02:00 | Tính chỉ số theo ảnh chụp đã chốt |

Cửa sổ trước thời điểm finalize_at nên được gắn nhãn **PROVISIONAL** (tạm tính). Sau mốc này, chỉ gắn **FINAL** khi nguồn dữ liệu đã đáp ứng điều kiện hoàn tất đã định (chẳng hạn watermark, xác nhận hết lô, hoặc chứng từ đối soát). Grace period là **chính sách chờ của hệ thống**, không bảo đảm tuyệt đối rằng sẽ không còn bản ghi đến muộn.

Đối với **FINAL**, có hai chính sách phổ biến:

- **Đóng băng kết quả:** bản ghi nạp sau finalize_at không tự động thay đổi tỷ lệ đã công bố. Bản ghi được ghi nhận vào luồng xử lý đến muộn và có thể cần đối soát.
- **Tính lại có phiên bản:** khi dữ liệu đến muộn quan trọng, tái tính kỳ và phát hành phiên bản mới với lý do, thời điểm và khác biệt rõ ràng.

Không được vừa loại bản ghi đến muộn khỏi báo cáo đã chốt, vừa âm thầm đưa nó vào mẫu số của lần chạy lại bằng cùng mã phiên bản.

**Phân biệt:** cửa sổ nhận muộn 90 phút **không** đồng nghĩa mỗi sự kiện được phép có độ trễ nạp 90 phút. SLA độ trễ của từng bản ghi thường đo riêng bằng **ingested_at − event_at**, còn grace period liên quan đến **thời điểm đóng cả kỳ**.

## 7. Tình huống thực tế: đánh giá đơn hàng theo ngày

Một cửa hàng muốn đo trong ngày **09/12/2026**:

- **Completeness:** tỷ lệ đơn có mã khách hàng (customer_id).
- **Validity:** số đơn có số tiền **nhỏ hơn 0** (vi phạm quy tắc amount_vnd >= 0).
- **Timeliness:** số đơn phát sinh trong kỳ nhưng được nạp **sau thời điểm chốt**.

Chính sách: phân kỳ theo **event_at**, chờ 90 phút, chốt lúc 01:30 ngày 10/12, chạy đánh giá với **evaluated_at = 02:00 ngày 10/12**, tất cả theo giờ Việt Nam.

| Đơn | event_at | ingested_at | customer_id | amount_vnd | Xử lý |
|---|---|---|---|---:|---|
| O101 | 09/12 09:00 | 09/12 09:02 | C01 | 120.000 | Thuộc kỳ, trong hạn |
| O102 | 09/12 23:55 | 10/12 00:15 | NULL | 50.000 | Thuộc kỳ, trong hạn, **thiếu mã khách hàng** |
| O103 | 09/12 22:30 | 10/12 01:50 | C03 | 80.000 | Thuộc kỳ nhưng **đến sau mốc chốt** |
| O104 | 09/12 23:50 | 09/12 23:55 | C04 | -100 | Thuộc kỳ, trong hạn, **số tiền không hợp lệ** |
| O105 | 10/12 00:05 | 10/12 00:06 | C05 | 90.000 | Thuộc kỳ tiếp theo |

Tại snapshot FINAL theo chính sách đóng băng:

- Mẫu số kiểm tra completeness của kỳ này gồm **O101, O102 và O104**: 3 đơn.
- Có customer_id là **O101 và O104**: 2 đơn. **Completeness = 2 / 3 = 66,67%**.
- Có **1** đơn bị lỗi giá trị amount_vnd trong phạm vi đã chốt: **O104**.
- Có **1** đơn của kỳ được quan sát lúc 02:00 nhưng đến sau mốc 01:30: **O103**. Đưa vào danh sách đến muộn để xem xét, không âm thầm thay đổi mẫu số FINAL.
- **O105** không thuộc ngày 09/12 vì event_at nằm ngoài cửa sổ, dù được nạp trước lúc đánh giá.

Nếu đánh giá tạm thời lúc **00:10**, O102 và O103 đều chưa được nhìn thấy, nên mẫu số và kết quả có thể khác. So sánh con số tạm tính 00:10 với FINAL 02:00 mà không ghi trạng thái kỳ sẽ dễ tạo ra cảnh báo giả.

## 8. Thực hành PostgreSQL: chọn tập bản ghi theo cửa sổ và as-of

Truy vấn dưới đây tái hiện tình huống trên. Các timestamp được ghi rõ **+07:00** và có kiểu **timestamptz**. Dữ liệu mô phỏng được coi là các sự kiện bất biến; nguồn thực tế cần bảo đảm lịch sử nạp/phiên bản còn đủ để tái hiện as-of.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 02:00:00+07' AS evaluated_at,
        INTERVAL '90 minutes' AS allowed_lateness
),
orders (order_id, event_at, ingested_at, customer_id, amount_vnd) AS (
    VALUES
        ('O101', TIMESTAMPTZ '2026-12-09 09:00:00+07',
                 TIMESTAMPTZ '2026-12-09 09:02:00+07', 'C01', 120000),
        ('O102', TIMESTAMPTZ '2026-12-09 23:55:00+07',
                 TIMESTAMPTZ '2026-12-10 00:15:00+07', NULL::text, 50000),
        ('O103', TIMESTAMPTZ '2026-12-09 22:30:00+07',
                 TIMESTAMPTZ '2026-12-10 01:50:00+07', 'C03', 80000),
        ('O104', TIMESTAMPTZ '2026-12-09 23:50:00+07',
                 TIMESTAMPTZ '2026-12-09 23:55:00+07', 'C04', -100),
        ('O105', TIMESTAMPTZ '2026-12-10 00:05:00+07',
                 TIMESTAMPTZ '2026-12-10 00:06:00+07', 'C05', 90000)
),
classified AS (
    SELECT
        o.*,
        (o.event_at >= p.start_at
            AND o.event_at < p.end_at) AS in_window,
        (o.ingested_at <= p.evaluated_at) AS visible_as_of,
        (o.ingested_at <= p.end_at + p.allowed_lateness) AS within_grace,
        (o.event_at >= p.start_at
            AND o.event_at < p.end_at
            AND o.ingested_at <= p.evaluated_at
            AND o.ingested_at <= p.end_at + p.allowed_lateness)
            AS included_in_final
    FROM orders AS o
    CROSS JOIN params AS p
)
SELECT
    COUNT(*) FILTER (WHERE included_in_final) AS evaluated_orders,
    COUNT(*) FILTER (
        WHERE included_in_final
          AND NULLIF(BTRIM(customer_id), '') IS NOT NULL
    ) AS complete_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE included_in_final
              AND NULLIF(BTRIM(customer_id), '') IS NOT NULL
        ) / NULLIF(
            COUNT(*) FILTER (WHERE included_in_final), 0
        ), 2
    ) AS completeness_pct,
    COUNT(*) FILTER (
        WHERE included_in_final AND amount_vnd < 0
    ) AS invalid_amount_orders,
    COUNT(*) FILTER (
        WHERE in_window AND visible_as_of AND NOT within_grace
    ) AS late_orders_visible_as_of,
    COUNT(*) FILTER (WHERE NOT in_window) AS outside_window_orders
FROM classified;
~~~

Kết quả mong đợi:

| evaluated_orders | complete_orders | completeness_pct | invalid_amount_orders | late_orders_visible_as_of | outside_window_orders |
|---:|---:|---:|---:|---:|---:|
| 3 | 2 | 66.67 | 1 | 1 | 1 |

Một số điểm cần giữ khi đưa truy vấn vào pipeline:

1. **in_window** trả lời bản ghi có thuộc ngày nghiệp vụ không.
2. **visible_as_of** tránh đưa vào đánh giá dữ liệu chưa tồn tại ở thời điểm quan sát.
3. **within_grace** thực hiện chính sách khóa mẫu số của kỳ đã chốt.
4. **included_in_final** xác định tập dùng để tính các tỷ lệ chất lượng trong báo cáo FINAL.
5. Bản ghi thiếu **event_at** hoặc **ingested_at** cần được ghi nhận là lỗi timestamp/không đủ điều kiện phân loại; không được âm thầm biến mất khỏi báo cáo tổng số nhận.
6. Nếu bảng nguồn ghi đè hoặc xóa dữ liệu, lọc theo ingested_at **không đủ để tái tạo ảnh chụp lịch sử**. Cần snapshot, event log, CDC, bảng phiên bản hoặc cơ chế lịch sử tương đương.

Truy vấn minh họa một chính sách **đóng băng**. Muốn tính lại có phiên bản, cần quy định rõ cách mở khóa cutoff, cách chọn phiên bản sự kiện và cách xuất bản kết quả mới.

## 9. Thực hành Java 17: xây cửa sổ theo múi giờ nghiệp vụ

Java cung cấp kiểu **Instant** để so sánh thời điểm tuyệt đối và **LocalDate + ZoneId** để tạo cửa sổ theo ngày nghiệp vụ.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class EvaluationWindowExample {
    record Window(
        Instant startInclusive,
        Instant endExclusive,
        Instant finalizeAt,
        Instant evaluatedAt
    ) {}

    static Window forBusinessDay(
            LocalDate day,
            ZoneId businessZone,
            Duration allowedLateness,
            Instant evaluatedAt) {

        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException(
                "allowedLateness must be >= 0");
        }

        // Tạo hai mốc đầu ngày địa phương; hoạt động cả ở múi giờ có DST.
        Instant start = day.atStartOfDay(businessZone).toInstant();
        Instant end = day.plusDays(1)
                         .atStartOfDay(businessZone).toInstant();

        return new Window(
            start, end, end.plus(allowedLateness), evaluatedAt);
    }

    static boolean canPublishFinal(Window w) {
        return !w.evaluatedAt().isBefore(w.finalizeAt());
    }

    static boolean includedInFinal(
            Window w, Instant eventAt, Instant ingestedAt) {
        return !eventAt.isBefore(w.startInclusive())
            && eventAt.isBefore(w.endExclusive())
            && !ingestedAt.isAfter(w.evaluatedAt())
            && !ingestedAt.isAfter(w.finalizeAt());
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant evaluatedAt = ZonedDateTime.of(
            2026, 12, 10, 2, 0, 0, 0, zone).toInstant();

        Window w = forBusinessDay(
            LocalDate.of(2026, 12, 9),
            zone,
            Duration.ofMinutes(90),
            evaluatedAt
        );

        Instant eventAt = ZonedDateTime.of(
            2026, 12, 9, 23, 55, 0, 0, zone).toInstant();
        Instant ingestedAt = ZonedDateTime.of(
            2026, 12, 10, 0, 15, 0, 0, zone).toInstant();

        System.out.println(canPublishFinal(w)); // true
        System.out.println(includedInFinal(w, eventAt, ingestedAt)); // true
    }
}
~~~

Đoạn mã giả định eventAt và ingestedAt luôn hiện diện. Ứng dụng thực tế cần xử lý null, timestamp không đáng tin cậy, nguồn đồng hồ sai lệch và dữ liệu tham chiếu có phiên bản. Trước khi xuất FINAL, **canPublishFinal** chỉ xác nhận đủ thời gian chờ; pipeline vẫn phải xác nhận điều kiện nhận đủ dữ liệu theo nghiệp vụ.

## 10. Ảnh hưởng đến từng chiều chất lượng dữ liệu

| Chiều | Tác động của cửa sổ và thời điểm đánh giá |
|---|---|
| **Đầy đủ** (*completeness*) | Chốt quá sớm khiến bản ghi chưa đến bị xem như thiếu. Đầy đủ của một trường khác với đầy đủ **toàn bộ số sự kiện dự kiến**; loại sau cần nguồn xác nhận số sự kiện phải có. |
| **Hợp lệ** (*validity*) | Quy tắc có thể thay đổi theo thời gian. Cần nêu áp dụng phiên bản quy tắc tại **event_at** hay tại **evaluated_at**. |
| **Chính xác** (*accuracy*) | Bảng giá, hợp đồng, trạng thái khách hàng có thời điểm hiệu lực; đối chiếu với tham chiếu **đúng thời điểm nghiệp vụ**. |
| **Nhất quán** (*consistency*) | Hai hệ thống có độ trễ đồng bộ khác nhau; kiểm tra ngay sau cập nhật có thể phát hiện sai lệch tạm thời. Cần chốt các snapshot tương đương. |
| **Duy nhất** (*uniqueness*) | Trùng trong một ngày khác trùng **trên toàn bộ lịch sử**. Khóa đơn hàng phải duy nhất toàn cục thì không được chỉ kiểm tra từng cửa sổ độc lập. |
| **Kịp thời** (*timeliness*) | So sánh độ trễ sự kiện → tiếp nhận với SLA, kiểm tra tuổi dữ liệu nguồn, sự kiện trễ và khoảng thời gian nguồn ngừng cập nhật. |

Ví dụ về tính chính xác: giá của một sản phẩm tại **23:30 ngày 09/12** nên đối chiếu với bảng giá có hiệu lực lúc **23:30 ngày 09/12**, thay vì tự động dùng bảng giá mới có hiệu lực từ **00:00 ngày 10/12**. Dùng bảng giá mới có thể khiến dữ liệu đúng trong quá khứ bị đánh dấu sai.

Ví dụ về tính duy nhất: nếu **order_id** phải duy nhất toàn hệ thống, cùng một mã xuất hiện ngày 08/12 và 09/12 vẫn là vi phạm, dù kiểm tra trong từng cửa sổ ngày riêng lẻ đều thấy mỗi mã đúng một lần.

## 11. Thiết kế chính sách đánh giá có thể tái lập

Trước khi chạy profiling hoặc đặt ngưỡng cảnh báo, nên có một bản mô tả **evaluation context** gồm:

| Thuộc tính | Ví dụ | Vai trò |
|---|---|---|
| **dataset / entity** | orders | Tập dữ liệu và đối tượng đánh giá |
| **time_basis** | event_at | Cột dùng để xác định cửa sổ |
| **business_timezone** | Asia/Ho_Chi_Minh | Cách diễn giải ngày nghiệp vụ |
| **window_start / window_end** | 09/12 00:00 → 10/12 00:00 +07 | Phạm vi sự kiện [start, end) |
| **evaluated_at** | 10/12 02:00 +07 | Thời điểm quan sát kết quả |
| **allowed_lateness** | 90 phút | Quy tắc nhận sự kiện muộn |
| **finalize_at** | 10/12 01:30 +07 | Mốc chốt theo chính sách |
| **status** | PROVISIONAL / FINAL / RESTATED | Kết quả tạm, kết quả đã chốt, hoặc đã phát hành lại |
| **source_snapshot / watermark** | ID snapshot hoặc mốc watermark | Bằng chứng nguồn đã đến đâu |
| **rule_version / reference_version** | Phiên bản 3 / bảng giá 2026-12-09 | Tái lập quy tắc và phép đối chiếu |
| **run_id / result_version** | Mã lần chạy / phiên bản chỉ số | Truy vết, so sánh, phục hồi |

**Watermark** trong luồng sự kiện thường biểu diễn tiến độ ước lượng của event time đã được xử lý; nó không phải lời bảo đảm rằng không bao giờ có sự kiện muộn hơn. Quyết định FINAL cần kết hợp watermark với chính sách trễ và cam kết của nguồn dữ liệu.

Khi theo dõi theo ngày, hiển thị **cùng định nghĩa, cùng trạng thái kỳ**: so sánh FINAL ngày hôm qua với FINAL ngày trước nữa; không so sánh FINAL với PROVISIONAL rồi kết luận chất lượng giảm. Một dashboard nên hiển thị cả **mẫu số**, tỷ lệ bản ghi đến muộn, số dữ liệu chưa thể đánh giá và ngày/giờ được chốt.

Nếu có **backfill**, sửa lịch sử hoặc sửa quy tắc, hãy xuất kết quả **RESTATED** kèm phiên bản mới, lưu nguyên dấu vết so sánh. Điều này giúp đội vận hành xác định biến động do chất lượng dữ liệu thực sự hay do phạm vi đánh giá thay đổi.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Dùng ngày nạp để kết luận chất lượng theo ngày phát sinh | Gán sự kiện muộn sang sai ngày nghiệp vụ | Chọn time_basis theo câu hỏi kinh doanh |
| Dùng khoảng đóng cả hai đầu | Sự kiện đúng 00:00 bị tính ở hai ngày | Sử dụng [start_at, end_at) |
| Dùng giờ địa phương như chuỗi không có timezone | Lệch ngày khi hợp nhất các nguồn | Lưu timezone và quy đổi sang Instant/UTC |
| Chạy lúc 00:05 rồi gắn ngay FINAL | Thiếu bản ghi đến muộn, tỷ lệ không ổn định | Có grace/watermark và phân biệt PROVISIONAL |
| Chạy lại báo cáo cũ trên bảng hiện tại | Số liệu khác mà không biết nguồn nào đã thay đổi | Snapshot/CDC, rule_version và result_version |
| Cho rằng chốt kỳ xong thì không thể có dữ liệu trễ | Bỏ sót sự kiện và sửa lỗi | Có luồng hậu kiểm, bổ sung và restatement |
| Kiểm tra uniqueness chỉ trong một ngày | Bỏ lọt bản ghi trùng giữa các ngày | Xác định đúng phạm vi duy nhất toàn cục hoặc theo nghiệp vụ |
| Dùng tham chiếu mới nhất để đối chiếu mọi sự kiện cũ | Kết luận sai về accuracy của dữ liệu lịch sử | Đối chiếu theo effective time và phiên bản |

## 13. Bài tập ứng dụng

Giả sử nghiệp vụ tại Việt Nam có cửa sổ **[11/12/2026 00:00, 12/12/2026 00:00)**, cho phép trễ **60 phút**, đánh giá lúc **12/12/2026 01:30**. Quy tắc: sử dụng event time và đóng băng kết quả sau finalize_at.

1. Giao dịch A phát sinh **11/12 23:58**, đến kho **12/12 00:45**. Có thuộc mẫu số FINAL không?
2. Giao dịch B phát sinh **11/12 23:58**, đến kho **12/12 01:10**. Nên xử lý như thế nào?
3. Giao dịch C phát sinh đúng **12/12 00:00**, đến kho **12/12 00:02**. Có thuộc ngày 11/12 không?
4. Nếu đánh giá lúc **12/12 00:30**, có nên đặt trạng thái FINAL ngay không?
5. Cùng một ngày có tổng tỷ lệ hợp lệ 98% khi chốt, nhưng 99% khi tính lại từ bảng hiện tại hai ngày sau. Cần kiểm tra những thông tin nào trước khi kết luận có lỗi trong SQL?

**Đáp án tham khảo**

1. **Có.** A phát sinh trong kỳ, đến trước finalize_at = 12/12 01:00, và đã hiện diện lúc đánh giá.
2. **Không đưa vào mẫu số FINAL theo chính sách đóng băng.** B đến sau 01:00; ghi vào danh sách đến muộn và cân nhắc phiên bản RESTATED nếu cần điều chỉnh báo cáo.
3. **Không.** C ở đúng ranh giới end_at và thuộc ngày 12/12 nhờ khoảng [start, end).
4. **Chưa.** Vẫn trong thời gian chờ đến 01:00; kết quả nên là **PROVISIONAL**.
5. Kiểm tra **time_basis**, **window_start/end**, **timezone**, **evaluated_at**, **finalize_at**, dữ liệu đến muộn, **snapshot/CDC**, phiên bản quy tắc, phiên bản tham chiếu và **result_version**. Cùng cửa sổ nhưng khác dữ liệu quan sát hoặc khác quy tắc có thể tạo tỷ lệ khác nhau.

## 14. Ghi nhớ

**Khoảng thời gian đánh giá** quyết định sự kiện nào thuộc tập cần kiểm tra. **Thời điểm đánh giá** quyết định dữ liệu nào đã xuất hiện để quan sát. **Thời điểm chốt** quyết định cách kết quả chuyển từ tạm thời sang ổn định theo chính sách nhận muộn.

Một phép đo chất lượng dữ liệu chỉ có thể giải thích và tái lập khi nêu rõ **đối tượng, time_basis, ranh giới [start, end), múi giờ, evaluated_at, điều kiện chốt, mẫu số, phiên bản dữ liệu và quy tắc**. Các quyết định này là ngữ cảnh chung cho mọi chiều chất lượng và cho việc giám sát pipeline bằng SQL/Java.
