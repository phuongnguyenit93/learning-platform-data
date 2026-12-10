# Vòng đời chất lượng từ thu thập đến khai thác dữ liệu

## 1. Vì sao chất lượng dữ liệu phải được quản lý xuyên suốt vòng đời?

Trong một hệ thống dữ liệu, bản ghi đi từ ứng dụng, dịch vụ hoặc tệp nguồn qua nhiều bước: **thu thập → lưu trữ thô → kiểm tra → biến đổi → công bố → khai thác**. Lỗi có thể xuất hiện ở bất kỳ bước nào. Một trường `total_amount` có kiểu `DECIMAL` vẫn có thể mang giá trị âm; mã đơn hàng có định dạng hợp lệ vẫn có thể bị gửi hai lần; một bảng hoàn toàn đúng cấu trúc vẫn có thể cập nhật chậm vài giờ và làm báo cáo sai thời điểm.

**Chất lượng dữ liệu (Data Quality)** là mức độ dữ liệu đáp ứng yêu cầu sử dụng đã xác định. Vì vậy, đánh giá chất lượng không dừng ở việc kiểm tra định dạng hay schema, mà phải xét ít nhất sáu chiều: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Các chiều có thể khác nhau giữa dữ liệu giao dịch, dữ liệu phân tích và dữ liệu phục vụ API.

Ví dụ xuyên suốt bài: doanh nghiệp nhận đơn hàng từ hệ thống bán hàng, đồng bộ sang kho dữ liệu và đưa vào dashboard doanh thu. Một đơn hàng thiếu `customer_id` có thể làm sai phân tích khách hàng; `total_amount` không khớp chi tiết dòng hàng làm sai doanh thu; đơn bị nhận trùng làm tăng giả số lượng đơn; đơn đến muộn làm dashboard hiển thị số liệu cũ.

### Sáu chiều chất lượng và cách nhận biết

| Chiều chất lượng | Câu hỏi cần trả lời | Ví dụ quy tắc / cách đo |
|---|---|---|
| **Đầy đủ (Completeness)** | Các giá trị bắt buộc có mặt không? | Tỷ lệ đơn có `order_id`, `customer_id`; số ngày chưa nhận tệp dự kiến. |
| **Hợp lệ (Validity)** | Giá trị có đúng kiểu, miền và quy tắc nghiệp vụ không? | `total_amount >= 0`; `currency` thuộc tập được hỗ trợ; `ordered_at` không nằm quá xa trong tương lai. |
| **Chính xác (Accuracy)** | Giá trị có phản ánh đúng thực tế hoặc nguồn đối soát đáng tin không? | Tổng tiền khớp hóa đơn/chứng từ; địa chỉ đối chiếu dữ liệu đã xác minh. |
| **Nhất quán (Consistency)** | Các biểu diễn của cùng sự thật có phù hợp nhau không? | Trạng thái đơn hàng trong hệ thống bán hàng và kho dữ liệu được ánh xạ thống nhất; tổng đơn khớp tổng chi tiết theo công thức đã thống nhất. |
| **Duy nhất (Uniqueness)** | Có bản ghi đại diện trùng cho cùng thực thể/sự kiện không? | Không có hai đơn hiện hành cùng khóa nghiệp vụ `(source_system, order_id)` trong một snapshot. |
| **Kịp thời (Timeliness)** | Dữ liệu có đến và được công bố đúng hạn sử dụng không? | 95% thay đổi đơn được tiếp nhận trong 30 phút; bảng báo cáo được làm mới trước 08:00. |

Một giá trị **hợp lệ** chưa chắc **chính xác**: `total_amount = 500000` hợp lệ về miền, nhưng sai nếu hóa đơn đã xác nhận là `450000`. Một giá trị **đầy đủ** cũng chưa chắc có ý nghĩa: chuỗi `N/A` là giá trị có mặt nhưng không thể được coi là mã khách hàng hợp lệ. Cần định nghĩa rõ các ngoại lệ trước khi đo.

## 2. Sơ đồ vòng đời chất lượng dữ liệu

```mermaid
flowchart LR
    A[Hệ thống nguồn] --> B[Thu thập và kiểm tra hợp đồng]
    B --> C[Raw / Landing bất biến]
    C --> D[Profiling và đánh giá quy tắc]
    D -->|Đạt ngưỡng| E[Chuẩn hóa, biến đổi, đối soát]
    D -->|Vi phạm| Q[Quarantine: lưu lỗi và phân công xử lý]
    Q -->|Sửa nguồn / sửa quy tắc / replay| D
    E --> F[Curated / Data Product]
    F --> G[BI, API, mô hình và người dùng]
    G -. Phản hồi chất lượng .-> A
    D -. Metrics và cảnh báo .-> M[Giám sát DQ và lineage]
    F -. Metrics và cảnh báo .-> M
    M -. Điều tra, điều chỉnh ngưỡng .-> B
```

Các chốt kiểm tra có thể chạy trong luồng (stream), theo lô (batch), khi ghi bảng và định kỳ sau công bố. **Không nhất thiết mọi lỗi đều chặn pipeline**: vi phạm khóa đơn hàng bắt buộc thường nghiêm trọng hơn một trường mô tả tùy chọn bị thiếu. Việc chặn, cách ly hay chỉ cảnh báo phải dựa vào tác động nghiệp vụ.

| Giai đoạn | Hoạt động và kiểm soát | Bằng chứng cần giữ |
|---|---|---|
| **1. Nguồn và hợp đồng dữ liệu** | Thống nhất định nghĩa trường, khóa, độ trễ cho phép, người sở hữu và thay đổi schema. | Data contract, từ điển dữ liệu, phiên bản quy tắc, SLA/SLO. |
| **2. Thu thập (ingestion)** | Kiểm tra tệp/batch đến đủ, schema tương thích, khóa nguồn, mã thời gian, số bản ghi và lỗi giao nhận. | `batch_id`, `source_system`, thời điểm nhận, manifest, số dòng, checksum nếu có. |
| **3. Raw / landing** | Giữ bản gốc để điều tra và chạy lại; phân vùng theo nguồn và thời điểm; ghi metadata lineage. | Payload nguồn, vị trí lưu, phiên bản schema, dấu vết đầu vào. |
| **4. Profiling và kiểm tra quy tắc** | Đo tỷ lệ null, phân phối, phạm vi, ngoại lệ, trùng khóa, chênh lệch với kỳ trước. | Metrics theo batch, vi phạm gắn `rule_id`, mẫu lỗi có kiểm soát. |
| **5. Làm sạch và biến đổi** | Chuẩn hóa đơn vị/thời gian/mã trạng thái; hợp nhất khóa; kiểm tra tính đúng đắn của phép nối và tổng hợp. | Quy tắc mapping, bảng đối chiếu, chênh lệch trước/sau biến đổi. |
| **6. Công bố (serving)** | Áp chất lượng tối thiểu trước khi đưa bảng chuẩn tới BI/API; xác nhận tính mới và số liệu đối soát. | Kết quả quality gate, phiên bản dữ liệu, thời điểm publish. |
| **7. Khai thác và phản hồi** | Theo dõi sự cố báo cáo sai, kết quả phân tích bất thường; truy nguyên nguồn và cải tiến quy tắc. | Incident, tác động, thời gian khắc phục, hành động phòng ngừa. |

**Lưu ý:** lưu raw bất biến nghĩa là bảo tồn bằng chứng và khả năng tái xử lý; không có nghĩa được giữ dữ liệu nhạy cảm vô thời hạn. Vẫn cần phân quyền, che dữ liệu nhạy cảm và áp dụng chính sách lưu giữ/xóa dữ liệu của hệ thống.

## 3. Bắt đầu từ mục đích sử dụng và hợp đồng dữ liệu

Trước khi viết SQL hoặc Java, nhóm nguồn và nhóm tiêu thụ thống nhất **data contract**: mỗi trường có ý nghĩa gì, khi nào được phép rỗng, dùng đơn vị nào, khóa nghiệp vụ là gì, dữ liệu được xem là cập nhật đúng hạn khi nào và khi vi phạm thì hệ thống phải làm gì.

Ví dụ contract cho bảng đơn hàng ở lớp staging (PostgreSQL):

| Trường | Ý nghĩa và quy ước | Quy tắc gợi ý |
|---|---|---|
| `batch_id` | Đợt thu thập; dùng truy vết và chạy lại. | Bắt buộc, không rỗng. |
| `source_system` | Hệ thống phát sinh đơn. | Bắt buộc, thuộc danh mục nguồn được phê duyệt. |
| `order_id` | Khóa đơn trong hệ thống nguồn. | Không null/chuỗi trắng; duy nhất theo phạm vi khóa đã định nghĩa. |
| `customer_id` | Khóa khách hàng. | Bắt buộc với đơn có tài khoản; đơn khách vãng lai cần quy ước riêng. |
| `ordered_at` | Thời điểm đặt hàng. | Có timestamp hợp lệ, thống nhất múi giờ; kiểm tra tương quan với thời gian nhận. |
| `total_amount` | Tổng tiền theo định nghĩa nghiệp vụ. | Số thập phân chính xác, `>= 0`; đối soát theo quy tắc thuế/giảm giá/phí. |
| `currency` | Mã tiền tệ. | Thuộc danh mục được hỗ trợ; không tự ngầm đổi tiền tệ. |
| `source_updated_at` | Lần cập nhật gần nhất phía nguồn. | Bắt buộc để đo độ trễ thay đổi. |
| `ingested_at` | Thời điểm hệ thống đích nhận bản ghi. | Được ghi tại ingestion; dùng cùng chuẩn UTC. |

Giả sử bảng `staging_orders` lưu **một snapshot của mỗi batch** với các trường trên. Trong ví dụ, `(source_system, order_id)` phải duy nhất **trong cùng một batch**. Với hệ thống CDC (Change Data Capture) có nhiều phiên bản của một đơn, phải đổi grain thành `(source_system, order_id, source_version)` hoặc chọn bản ghi hiện hành rồi mới đánh giá trùng; không được đánh dấu mọi lần cập nhật hợp lệ là lỗi.

Contract còn phải chỉ rõ **chủ sở hữu**: đội nguồn chịu trách nhiệm sửa dữ liệu phát sinh; đội nền tảng chịu trách nhiệm nhận, lưu và chạy rule; data owner/analyst xác nhận ý nghĩa nghiệp vụ và tác động đến báo cáo. Các ngưỡng bên dưới chỉ là ví dụ minh họa, cần hiệu chỉnh theo SLA thực tế.

## 4. Data profiling: biết dữ liệu đang như thế nào trước khi đặt ngưỡng

**Profiling** khám phá cấu trúc và phân phối thật của dữ liệu. Nó giúp xác định giá trị null, kiểu lỗi, giá trị ngoại lai, tần suất trạng thái, phạm vi thời gian, phân phối số tiền, độ trùng khóa và biến động giữa các batch. Một quy tắc dễ gây báo động giả nếu chỉ dựa vào giả định mà không khảo sát dữ liệu nguồn.

Quy trình gọn cho một batch:

1. Xác định **grain** (mỗi hàng là đơn, sự kiện, hay phiên bản thay đổi), phạm vi thời gian và population được kiểm tra.
2. Kiểm tra số dòng đầu vào, tỷ lệ null/chuỗi trắng, phân phối mã và giá trị biên; so với baseline các kỳ tương đương.
3. Kiểm tra trùng theo **khóa nghiệp vụ**, không theo toàn bộ nội dung dòng.
4. Ghi kết quả có `batch_id`, phiên bản rule và thời điểm thực thi để so sánh về sau.

Ví dụ SQL profiling cơ bản:

```sql
-- PostgreSQL; :batch_id là tham số do job truyền vào.
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id,
    COUNT(*) FILTER (WHERE total_amount IS NULL) AS missing_amount,
    COUNT(*) FILTER (WHERE total_amount < 0) AS negative_amount,
    MIN(ordered_at) AS min_ordered_at,
    MAX(ordered_at) AS max_ordered_at,
    MIN(total_amount) AS min_amount,
    MAX(total_amount) AS max_amount
FROM staging_orders
WHERE batch_id = :batch_id;

-- Một khóa xuất hiện nhiều lần trong cùng snapshot.
SELECT source_system, order_id, COUNT(*) AS occurrences
FROM staging_orders
WHERE batch_id = :batch_id
  AND order_id IS NOT NULL
  AND BTRIM(order_id) <> ''
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
```

Khi gặp giá trị lớn bất thường, chưa thể khẳng định đó là lỗi: có thể là đơn hàng doanh nghiệp hợp lệ. **Anomaly detection** tạo tín hiệu điều tra, còn kết luận **accuracy** cần đối soát với chứng từ hoặc nguồn độc lập. Cũng không lấy tỷ lệ trên tập dữ liệu đã lọc bỏ lỗi để chứng minh đầu vào có chất lượng tốt; luôn lưu cả mẫu số đầu vào.

## 5. Định nghĩa quy tắc, chỉ số và quality gate

Một **quy tắc DQ** cần ít nhất: mã rule ổn định, chiều chất lượng, tập bản ghi áp dụng, biểu thức kiểm tra, mức nghiêm trọng, cách xử lý, chủ sở hữu, ngưỡng và phiên bản. Một **chỉ số DQ** tổng hợp kết quả qua nhiều bản ghi, ví dụ tỷ lệ đơn đủ khóa hoặc tỷ lệ đến đúng hạn.

Một số công thức phổ biến:

\[
\text{Completeness(\%)} = 100\times\frac{\text{số bản ghi có giá trị bắt buộc hợp lệ về sự hiện diện}}{\text{số bản ghi phải có giá trị đó}}
\]

\[
\text{Error rate(\%)} = 100\times\frac{\text{số bản ghi có ít nhất một lỗi thuộc phạm vi đo}}{\text{tổng bản ghi đầu vào thuộc phạm vi đo}}
\]

Với uniqueness, phải công bố rõ đang đo **tỷ lệ hàng thuộc khóa không trùng** hay **tỷ lệ khóa bị trùng**; hai chỉ số có mẫu số khác nhau. Accuracy thường cần chứng cứ đối soát, không thể suy ra từ tỷ lệ bản ghi đúng schema.

Đo trực tiếp một batch với SQL (dùng `CASE` để giá trị null được tính là không đạt):

```sql
WITH scoped AS (
    SELECT
        o.*,
        COUNT(*) OVER (
            PARTITION BY source_system, order_id
        ) AS key_occurrences
    FROM staging_orders AS o
    WHERE batch_id = :batch_id
), checks AS (
    SELECT
        order_id IS NOT NULL AND BTRIM(order_id) <> '' AS has_order_id,
        customer_id IS NOT NULL AND BTRIM(customer_id) <> '' AS has_customer,
        total_amount IS NOT NULL AND total_amount >= 0
            AND currency IN ('VND', 'USD') AS valid_amount_currency,
        order_id IS NOT NULL AND BTRIM(order_id) <> ''
            AND key_occurrences = 1 AS unique_order_key,
        source_updated_at IS NOT NULL
            AND ingested_at >= source_updated_at
            AND ingested_at - source_updated_at <= INTERVAL '30 minutes'
            AS ingested_on_time
    FROM scoped
)
SELECT
    COUNT(*) AS total_rows,
    ROUND(100.0 * AVG(CASE WHEN has_order_id THEN 1 ELSE 0 END), 2)
        AS order_id_completeness_pct,
    ROUND(100.0 * AVG(CASE WHEN has_customer THEN 1 ELSE 0 END), 2)
        AS customer_completeness_pct,
    ROUND(100.0 * AVG(CASE WHEN valid_amount_currency THEN 1 ELSE 0 END), 2)
        AS validity_pct,
    ROUND(100.0 * AVG(CASE WHEN unique_order_key THEN 1 ELSE 0 END), 2)
        AS unique_key_row_pct,
    ROUND(100.0 * AVG(CASE WHEN ingested_on_time THEN 1 ELSE 0 END), 2)
        AS timeliness_pct
FROM checks;
```

Truy vấn trả về **một hàng với `total_rows = 0` và các tỷ lệ `NULL`** nếu batch không có dữ liệu. Đây là tín hiệu riêng về **thiếu batch/thiếu dữ liệu**, tuyệt đối không gán các tỷ lệ `NULL` thành 100%. `ingested_on_time` đo **độ trễ từ cập nhật nguồn đến lúc nhận**, chưa đo độ trễ của dashboard; đồng hồ nguồn/đích cần đồng bộ và phải có chính sách xử lý clock skew.

Ví dụ bộ ngưỡng cho dashboard doanh thu gần thời gian thực:

| Mã rule | Điều kiện, cách đo | Ngưỡng ví dụ | Khi vi phạm |
|---|---|---|---|
| `DQ-001` | `order_id` có mặt trên đơn áp dụng | 100% | Chặn bản ghi lỗi, yêu cầu nguồn xử lý. |
| `DQ-002` | `total_amount >= 0` và tiền tệ được hỗ trợ | >= 99,9% | Cách ly bản ghi sai, cảnh báo theo tỷ lệ. |
| `DQ-003` | Khóa đơn duy nhất trong snapshot | 100% | Chặn publish nếu không thể phân giải trùng. |
| `DQ-004` | Thời gian nhận trừ thời gian cập nhật nguồn <= 30 phút | >= 95% | Cảnh báo độ trễ, kiểm tra ingestion. |
| `DQ-005` | Chênh lệch tổng đơn so với chi tiết (theo định nghĩa chuẩn) | <= 0,01 đơn vị tiền tệ mỗi đơn | Chặn các đơn chưa đối soát. |
| `DQ-006` | Batch có mặt đúng lịch và đủ số lượng kỳ vọng | Theo manifest và lịch nguồn | Chặn chứng nhận bảng mới là đầy đủ. |

Một dòng có thể vi phạm nhiều rule. Vì vậy **tỷ lệ lỗi theo từng rule không cộng lại thành tỷ lệ bản ghi lỗi chung**; cần đếm bản ghi phân biệt khi tính tỷ lệ tổng. Với dữ liệu theo tiền tệ, ngưỡng sai lệch nên theo độ chính xác của từng đồng tiền hoặc quy tắc làm tròn đã thống nhất.

## 6. Kiểm tra khi biến đổi: tính nhất quán và độ chính xác

Khi ghép bảng, tổng hợp và đổi đơn vị, dữ liệu có thể lệch ngay cả khi từng bản ghi nguồn đều hợp lệ. Các kiểm tra cần thiết gồm **số hàng trước/sau join**, số khóa không khớp, phân bố trạng thái sau mapping, tổng tiền trước/sau và tính toàn vẹn quan hệ cha–con.

Ví dụ đối soát `total_amount` của đơn với `order_lines`. **Giả định nghiệp vụ cho riêng ví dụ này**: tổng đơn bằng tổng `(quantity × unit_price − discount_amount)` của các dòng, chưa bao gồm thuế hay phí vận chuyển:

```sql
SELECT
    o.source_system,
    o.order_id,
    o.total_amount,
    SUM(l.quantity * l.unit_price - COALESCE(l.discount_amount, 0))
        AS calculated_amount
FROM curated_orders AS o
JOIN order_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
GROUP BY o.source_system, o.order_id, o.total_amount
HAVING ABS(
    o.total_amount
    - SUM(l.quantity * l.unit_price - COALESCE(l.discount_amount, 0))
) > 0.01;
```

Query trả các đơn có tổng lệch đáng kể. Tuy nhiên cần **kiểm tra riêng đơn không có dòng hàng**, các giá trị `NULL`, số lượng/đơn giá âm và tình huống nhiều phiên bản chi tiết; `INNER JOIN` tự loại đơn không tìm thấy dòng. Phép đối soát trên chứng minh **nhất quán theo công thức đã chọn**; muốn chứng minh **chính xác ngoài thực tế** cần thêm nguồn đáng tin cậy, chẳng hạn hóa đơn đã phát hành hoặc giao dịch thanh toán đã đối soát.

Với pipeline cập nhật liên tục, cần phân biệt bản ghi **trễ** và bản ghi **sai**. Đơn đặt 09:00 nhưng đến 09:45 có thể đúng hoàn toàn về nội dung nhưng không đạt SLA 30 phút. Quy tắc cửa sổ (window), watermark và thời gian chờ dữ liệu đến muộn phải nhất quán giữa batch, streaming và dashboard.

## 7. Kiểm soát chất lượng tại ứng dụng bằng Java

SQL phù hợp kiểm tra trên tập lớn và đối soát nhiều bảng; Java hữu ích khi kiểm tra ngay lúc nhận message/API hoặc trong bước xử lý từng bản ghi. Ví dụ Java 17 dưới đây trả về danh sách **mã lỗi** để pipeline đưa bản ghi vào luồng xử lý phù hợp. Đây là kiểm tra cấp bản ghi; **duy nhất** vẫn cần kiểm tra với trạng thái lưu trữ/khóa hoặc tập dữ liệu, và **accuracy** cần nguồn đối soát.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class OrderQualityRules {
    public record Order(
        String orderId,
        BigDecimal totalAmount,
        String currency,
        Instant sourceUpdatedAt,
        Instant ingestedAt
    ) {}

    public static List<String> validate(Order order) {
        List<String> errors = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("DQ-001:MISSING_ORDER_ID");
        }
        if (order.totalAmount() == null
                || order.totalAmount().signum() < 0
                || order.currency() == null
                || !Set.of("VND", "USD").contains(order.currency())) {
            errors.add("DQ-002:INVALID_AMOUNT_OR_CURRENCY");
        }

        if (order.sourceUpdatedAt() == null || order.ingestedAt() == null
                || order.ingestedAt().isBefore(order.sourceUpdatedAt())
                || Duration.between(order.sourceUpdatedAt(), order.ingestedAt())
                    .compareTo(Duration.ofMinutes(30)) > 0) {
            errors.add("DQ-004:LATE_OR_INVALID_TIMESTAMP");
        }
        return errors;
    }
}
```

Khi tích hợp, service cần truyền metadata `batch_id`, `source_system`, `rule_version`, mã bản ghi và trace ID; ghi lỗi có cấu trúc thay vì chỉ log chuỗi tự do. **Không dùng `double` để đối soát tiền**: `BigDecimal` cùng quy tắc scale/rounding được thống nhất thích hợp hơn. Điều kiện kiểm tra `currency == null` được đặt trước phép tra tập mã để xử lý cả giá trị thiếu một cách an toàn.

## 8. Phát hiện bất thường và theo dõi chất lượng pipeline

Bên cạnh các rule cố định, hệ thống cần phát hiện **bất thường theo thời gian**: lượng đơn giảm đột ngột, tỷ lệ null tăng, giá trị tiền tăng bất thường, độ trễ kéo dài, số đơn trùng tăng sau một bản phát hành. Có thể bắt đầu bằng ngưỡng đơn giản hoặc baseline thống kê, rồi dùng kỹ thuật nâng cao khi có đủ lịch sử.

Ví dụ lượng đơn mỗi giờ thường quanh 1.000 nhưng bất ngờ còn 50: đây là tín hiệu cần điều tra. Tuy nhiên có thể do ngày lễ, giờ nghỉ hoặc chương trình bảo trì. Baseline nên tách **ngày trong tuần, khung giờ, nguồn và mùa vụ**; không tự động sửa/xóa đơn chỉ vì điểm dữ liệu khác thường.

Một bộ chỉ số giám sát tối thiểu:

- **Volume:** số bản ghi nhận được/được chấp nhận/bị cách ly, so với manifest và lịch đến dự kiến.
- **Quality:** tỷ lệ thiếu trường bắt buộc, số khóa trùng, tỷ lệ vi phạm từng `rule_id`, lỗi đối soát tiền.
- **Freshness:** `max(source_updated_at)`, `max(ingested_at)`, thời điểm publish gần nhất và độ trễ theo phân vị (ví dụ p95) thay vì chỉ trung bình.
- **Pipeline health:** thời gian chạy, số lần retry, batch thất bại, độ trễ queue, lỗi schema/contract.
- **Consumer impact:** dashboard dùng dữ liệu đến kỳ nào, báo cáo/API nào bị ảnh hưởng, số yêu cầu phản hồi sai hoặc thiếu.

Kết quả nên lưu theo `(dataset, source_system, batch_id, rule_id, rule_version, checked_at)` cùng **tử số, mẫu số và ngưỡng**. Dashboard giám sát hiển thị xu hướng và phân tách mức nghiêm trọng. Alert cần có **đường dẫn tới batch, rule, owner và runbook**, giúp người nhận tìm được nguồn gốc lỗi, thay vì chỉ nhận thông báo “DQ failed”.

**Hai kiểu kiểm soát freshness khác nhau:**

1. *Ingestion lag* = `ingested_at − source_updated_at`: nguồn thay đổi bao lâu mới đến đích.
2. *Serving freshness* = độ tuổi dữ liệu mới nhất đã công bố so với mốc dữ liệu người dùng kỳ vọng: bảng đã đến kỳ cập nhật chưa.

Hai giá trị có thể trái ngược: nguồn được nhận đúng giờ nhưng job publish hỏng, khiến dashboard vẫn dùng dữ liệu ngày hôm trước. Vì vậy cần đo cả hai đầu đường đi.

## 9. Xử lý bản ghi lỗi, tái xử lý và phản hồi về nguồn

Một quy trình xử lý chất lượng cần tránh hai cực đoan: âm thầm bỏ dữ liệu lỗi và làm hỏng toàn bộ dữ liệu đã đúng chỉ vì một trường không quan trọng. Có thể phân luồng theo mức độ:

| Tình huống | Cách xử lý phù hợp | Điều kiện quay lại pipeline |
|---|---|---|
| Thiếu khóa đơn, trùng không phân giải được, đối soát tiền sai | Cách ly bản ghi hoặc chặn bản công bố chịu ảnh hưởng. | Nguồn xác nhận và sửa, hoặc có quy tắc sửa được phê duyệt. |
| Mã tiền tệ chưa hỗ trợ nhưng có thể ánh xạ chính thức | Quarantine trước, cập nhật mapping được kiểm thử. | Chạy lại bằng `rule_version`/mapping version mới và xác minh. |
| Trường mô tả tùy chọn rỗng, không ảnh hưởng mục tiêu dùng | Ghi nhận cảnh báo; tiếp tục theo contract. | Theo dõi tỷ lệ và yêu cầu owner điều chỉnh khi vượt ngưỡng. |
| Batch đến muộn nhưng dữ liệu nội dung đúng | Đánh dấu freshness breach; cân nhắc publish kèm cảnh báo độ trễ. | Job làm mới, kiểm tra watermark và chạy lại phần phụ thuộc. |

Một **quarantine record** tối thiểu gồm `source_system`, `batch_id`, khóa bản ghi, tham chiếu đến raw payload, `rule_id`, `rule_version`, thời điểm phát hiện, mức nghiêm trọng, lý do, owner, trạng thái xử lý và số lần replay. Tránh nhúng trực tiếp dữ liệu cá nhân vào log/alert; phân quyền truy cập payload gốc.

Quy trình xử lý điển hình: **phát hiện → cô lập và ghi bằng chứng → đánh giá tác động → phân công owner → sửa tại nguồn hoặc ở bước biến đổi có kiểm soát → chạy lại idempotent → kiểm tra lại → đóng incident**. Nếu lỗi do schema nguồn thay đổi, sửa đúng chỗ và tăng phiên bản contract; không “chữa cháy” bằng cách tùy tiện cho qua rule.

**Idempotency** rất quan trọng: replay cùng một batch không được tạo thêm đơn trùng hoặc tăng doanh thu lần nữa. Sử dụng khóa nghiệp vụ, phiên bản sự kiện, cơ chế upsert/merge và ghi nhận batch đã xử lý. Cần lưu bản raw nguyên gốc và lịch sử những lần sửa/đánh giá để có thể giải thích vì sao kết quả một báo cáo thay đổi.

## 10. Kịch bản thực hành tổng hợp với SQL và Java

Giả sử batch `B-2026-12-09` có **sáu hàng** trong snapshot: hai hàng cùng khóa `(POS, A1001)`; đơn `A1002` có tổng tiền âm; đơn `A1003` thiếu `customer_id`; đơn `A1004` được nhận sau thời điểm cập nhật nguồn 45 phút; đơn `A1005` đạt mọi kiểm tra trên. Với giả định các trường còn lại hợp lệ, kết quả dự kiến:

| Chỉ số | Kết quả minh họa | Diễn giải |
|---|---:|---|
| Tổng hàng đầu vào | 6 | Mẫu số của các tỷ lệ đo cấp hàng. |
| Đủ `order_id` | 6/6 = 100% | Dù hai dòng trùng, mã đơn đều có mặt. |
| Đủ `customer_id` | 5/6 ≈ 83,33% | Chỉ `A1003` thiếu. |
| Đúng miền `total_amount` và `currency` | 5/6 ≈ 83,33% | `A1002` có số tiền âm. |
| Hàng có khóa duy nhất trong snapshot | 4/6 ≈ 66,67% | Cả hai dòng `A1001` cùng vi phạm uniqueness. |
| Nhận trong 30 phút | 5/6 ≈ 83,33% | `A1004` trễ 45 phút. |

**Bài tập:**

1. Viết SQL xuất `batch_id`, `source_system`, `order_id`, `rule_id` cho các vi phạm `DQ-001` đến `DQ-004` và ghi chúng vào bảng quản lý lỗi, bảo đảm một đơn có thể mang nhiều mã lỗi.
2. Tạo quality gate: không publish đơn thiếu khóa, tiền âm hoặc trùng không phân giải được; đơn trễ phải xuất hiện trong cảnh báo freshness. Xác định rule nào **cấp hàng** và rule nào **cấp batch**.
3. Viết hàm Java nhận một bản ghi đã parse, trả danh sách vi phạm; kiểm thử ba trường hợp `orderId` rỗng, `totalAmount = -1` và `ingestedAt` trễ 31 phút.
4. Giả sử batch hôm sau có `total_rows = 0`. Hãy giải thích vì sao không thể kết luận chất lượng 100% và đề xuất cảnh báo **missing batch**.
5. Mô tả cách khôi phục hai bản ghi `A1001`: phải kiểm tra đây là lỗi gửi trùng hay hai phiên bản CDC hợp lệ, rồi mới áp dụng chiến lược hợp nhất.

**Tiêu chí hoàn thành:** nêu rõ grain và mẫu số, chỉ ra đúng tất cả lỗi đã cài vào bộ dữ liệu, không gộp lỗi đến muộn với lỗi nội dung, ghi đủ bằng chứng cho mỗi lần kiểm tra, và sau replay không phát sinh bản ghi trùng mới.

## 11. Những sai lầm thường gặp và nguyên tắc vận hành

- **Chỉ kiểm tra schema:** dữ liệu đúng kiểu vẫn có thể sai nghiệp vụ, sai giá trị thực và sai thời điểm.
- **Sửa tự động không lưu dấu vết:** việc thay giá trị `NULL` bằng 0 hoặc loại dòng trùng tùy tiện có thể làm mất thông tin và che nguyên nhân.
- **Đặt mẫu số sai:** chỉ tính trên hàng “sạch” sẽ làm chỉ số đẹp giả; batch vắng mặt phải được phát hiện riêng.
- **Nhầm độ trễ với độ chính xác:** dữ liệu đến muộn không đồng nghĩa nội dung sai; dữ liệu đến đúng giờ cũng có thể không chính xác.
- **Đo uniqueness sai grain:** nhiều sự kiện cập nhật của cùng một đơn là hợp lệ nếu hợp đồng dữ liệu định nghĩa theo event/version.
- **Đưa tất cả lỗi vào cùng một ngưỡng:** lỗi khóa giao dịch, lỗi thuộc tính tùy chọn và bất thường thống kê cần phản ứng khác nhau.
- **Không có owner và vòng phản hồi:** dashboard cảnh báo liên tục nhưng không có nhóm xử lý sẽ không cải thiện chất lượng nguồn.

Để vận hành ổn định, mỗi dataset quan trọng nên có contract, rule catalog có phiên bản, profiling baseline, quality gate, bảng lỗi/quarantine, chỉ số giám sát, owner và runbook. Khi phát hiện sai lệch ở bước khai thác, truy ngược **lineage** đến transform, batch và hệ thống nguồn; dùng kết quả để bổ sung kiểm tra ở điểm sớm nhất có thể phát hiện lỗi. Đây là cách xây dựng **vòng đời chất lượng khép kín**: chất lượng được đo, kiểm soát, khắc phục và cải thiện liên tục từ lúc dữ liệu hình thành đến khi tạo ra quyết định.
