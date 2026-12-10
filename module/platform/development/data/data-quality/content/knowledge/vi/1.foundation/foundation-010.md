# Các thuật ngữ cốt lõi và trình tự học Data Quality

## 1. Mục tiêu và bối cảnh

**Data Quality (chất lượng dữ liệu)** là mức độ dữ liệu phù hợp để sử dụng cho một mục đích cụ thể. Một bảng có thể đúng kiểu dữ liệu, không gây lỗi khi truy vấn nhưng vẫn đưa đến quyết định sai: doanh thu bị nhân đôi do đơn hàng trùng, khách hàng không có mã định danh, hoặc báo cáo được cập nhật quá muộn.

Trong module **DATA_QUALITY**, người học đánh giá chất lượng theo các khía cạnh **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; sau đó thực hành **data profiling**, thiết kế quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và triển khai kiểm soát bằng **SQL/Java**. Bài nền tảng này cung cấp ngôn ngữ chung và một trình tự học từ hiểu dữ liệu đến vận hành kiểm soát chất lượng.

Sau bài học, bạn có thể:

- Phân biệt các khái niệm thường bị dùng lẫn: *schema validation*, *data profiling*, *data quality rule*, *metric*, *threshold*, *anomaly* và *incident*.
- Giải thích sáu khía cạnh chất lượng, chọn cách đo và chỉ ra điều một phép kiểm tra **không** chứng minh được.
- Nhận diện các khái niệm vận hành như *data lineage*, *freshness*, *data contract*, *quarantine* và *SLA/SLO*.
- Sắp xếp đúng thứ tự công việc: hiểu nhu cầu → lập hồ sơ dữ liệu → định nghĩa quy tắc → đo lường → xử lý lỗi → giám sát và cải tiến.

Ví dụ xuyên suốt: hệ thống bán hàng ghi nhận đơn hàng vào bảng `stg_orders`, sau đó pipeline tổng hợp doanh thu mỗi giờ. Bảng có các cột `order_id`, `customer_id`, `total_amount`, `status`, `created_at`, `paid_at`, `ingested_at`. Một số kiểm tra chỉ cần bản thân bảng; các kiểm tra khác phải đối chiếu hệ thống nguồn hoặc quy tắc nghiệp vụ.

## 2. Bộ thuật ngữ cần nắm

### 2.1. Dữ liệu và ngữ cảnh nghiệp vụ

| Thuật ngữ | Ý nghĩa | Ví dụ với đơn hàng |
|---|---|---|
| **Dataset / bảng dữ liệu** | Tập bản ghi được quản lý hoặc xử lý cùng nhau. | `stg_orders` chứa dữ liệu đơn hàng đã nạp vào kho dữ liệu. |
| **Record / row (bản ghi)** | Một đơn vị quan sát; cần xác định mỗi dòng đại diện cho điều gì. | Một dòng đại diện cho **một đơn hàng**, hay một lần cập nhật trạng thái đơn hàng? |
| **Field / column (trường)** | Thuộc tính của bản ghi. | `total_amount` là số tiền của đơn hàng. |
| **Schema (lược đồ)** | Tên cột, kiểu dữ liệu và các ràng buộc cấu trúc. | `total_amount` kiểu `DECIMAL`, `created_at` kiểu thời gian. |
| **Grain (mức hạt)** | Mức chi tiết mà **một bản ghi** biểu diễn. | Một dòng cho mỗi `order_id`, khác với một dòng cho mỗi `(order_id, status_change_time)`. |
| **Business key (khóa nghiệp vụ)** | Trường hoặc bộ trường nhận diện thực thể theo quy ước nghiệp vụ. | `order_id` có thể duy nhất trong một hệ thống; đa hệ thống có thể cần `(source_system, order_id)`. |
| **Null / missing / blank** | `NULL` là thiếu giá trị trong SQL; chuỗi rỗng `''` hoặc chỉ có khoảng trắng có thể cũng phải coi là thiếu tùy trường. | `customer_id = NULL` và `customer_id = '  '` đều có thể vi phạm quy tắc bắt buộc. |
| **Reference data (dữ liệu tham chiếu)** | Danh mục chuẩn dùng để kiểm tra hoặc đối soát. | Danh mục trạng thái cho phép: `NEW`, `PAID`, `CANCELLED`. |
| **Source of truth (nguồn chuẩn)** | Nguồn được tổ chức thống nhất dùng khi có xung đột, theo **từng thuộc tính và mục đích**. | Hệ thống thanh toán là nguồn chuẩn để xác nhận số tiền thực thu. |
| **Metadata / data lineage** | Metadata mô tả dữ liệu; lineage ghi nhận dữ liệu đến từ đâu và đã biến đổi qua những bước nào. | `payment_events` → xử lý tổng hợp → `stg_orders` → bảng báo cáo doanh thu. |

Điểm khởi đầu quan trọng nhất là **grain**. Nếu `stg_orders` chứa nhiều sự kiện trạng thái cho cùng một đơn hàng, việc thấy `order_id` xuất hiện nhiều lần không tự động chứng minh có dữ liệu trùng. Phải xác định grain trước khi chọn khóa duy nhất hoặc tính doanh thu.

### 2.2. Kiểm tra, đo lường và vận hành

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Data profiling** | Khảo sát phân bố, số lượng, tỷ lệ null, giá trị khác biệt, phạm vi số, độ dài chuỗi, tần suất cập nhật để hiểu dữ liệu thực tế. | Hiện tại dữ liệu có những mẫu hình và bất thường nào? |
| **Data quality dimension** | Khía cạnh dùng để đánh giá dữ liệu, ví dụ đầy đủ hoặc duy nhất. | Ta đang đo loại chất lượng nào? |
| **Data quality rule** | Điều kiện có thể kiểm tra, xuất phát từ ngữ nghĩa dữ liệu hoặc yêu cầu nghiệp vụ. | `status = 'PAID'` có bắt buộc `paid_at` không null? |
| **Validation / check** | Phép thực thi quy tắc trên bản ghi, tập dữ liệu hoặc giữa nhiều hệ thống. | Quy tắc có được thỏa mãn trong lần chạy này không? |
| **Metric / KPI** | Đại lượng định lượng kết quả kiểm tra. | Bao nhiêu phần trăm đơn hàng có `customer_id` hợp lệ? |
| **Threshold (ngưỡng)** | Mức chấp nhận hoặc cảnh báo đã được thống nhất. | Dưới 99,5% đầy đủ thì cảnh báo hay dừng pipeline? |
| **Baseline (đường cơ sở)** | Mức phân bố/hành vi quan sát trong điều kiện được coi là bình thường; dùng so sánh theo thời gian. | Số bản ghi mỗi giờ thường dao động trong khoảng nào? |
| **Anomaly (bất thường)** | Mẫu hình lệch khỏi kỳ vọng hoặc baseline; là tín hiệu cần điều tra, chưa chắc là lỗi. | Số đơn trong giờ thấp hơn thường lệ 80% có phải do ngày nghỉ? |
| **Severity (mức độ nghiêm trọng)** | Tầm ảnh hưởng của một vi phạm tới hệ thống hoặc nghiệp vụ. | Thiếu mã đơn có làm sai doanh thu/đối soát không? |
| **Quarantine (vùng cách ly)** | Nơi giữ bản ghi không đạt kiểm tra để điều tra, sửa hoặc tái xử lý, kèm nguyên nhân. | Đơn hàng âm tiền được giữ ở đâu để không đi vào báo cáo? |
| **Incident / root cause** | Sự cố chất lượng ảnh hưởng đầu ra; nguyên nhân gốc là cơ chế gây lỗi, không chỉ triệu chứng. | Lỗi đến từ nguồn gửi sai hay phép biến đổi trong pipeline? |
| **Data contract** | Thỏa thuận giữa bên tạo và bên dùng dữ liệu về schema, ngữ nghĩa, chất lượng và kỳ vọng cung cấp. | Ai cam kết `order_id` có mặt và dữ liệu đến trước mấy giờ? |
| **SLA / SLO** | SLA là cam kết dịch vụ; SLO là mục tiêu đo được, chẳng hạn độ trễ cập nhật. Phạm vi và cách áp dụng do tổ chức quy định. | 99% lần nạp phải hoàn tất trong vòng 15 phút là mục tiêu nào? |
| **Observability** | Khả năng theo dõi sức khỏe pipeline qua log, metric, lineage, cảnh báo và diễn biến theo thời gian. | Lỗi bắt đầu từ bước nào, ảnh hưởng tới bảng nào? |

**Phân biệt ba cấp độ:** quy tắc là điều *phải đúng*; check là cách *kiểm tra* quy tắc; metric là cách *đo kết quả* theo thời gian. Ví dụ:

> Quy tắc: “Mỗi đơn hàng được tính doanh thu phải có `order_id`”. Check: `order_id IS NOT NULL AND TRIM(order_id) <> ''`. Metric: tỷ lệ bản ghi đạt check trong các đơn được đưa vào báo cáo. Threshold: đạt ít nhất 99,9% theo quyết định của chủ sở hữu dữ liệu.

Ngưỡng 99,9% trên chỉ là ví dụ minh họa; không có một ngưỡng chung đúng cho mọi bảng. Trường phục vụ thanh toán có thể cần yêu cầu nghiêm ngặt hơn trường phục vụ gợi ý sản phẩm.

## 3. Sáu khía cạnh cốt lõi của Data Quality

| Khía cạnh | Câu hỏi chính | Ví dụ quy tắc | Cách đo / lưu ý |
|---|---|---|---|
| **Completeness – Đầy đủ** | Các giá trị **bắt buộc theo ngữ cảnh** có hiện diện không? | Đơn hàng đã thanh toán phải có `paid_at`; đơn cần giao hàng phải có địa chỉ giao. | Tỷ lệ bản ghi đủ các trường bắt buộc trên **tập bản ghi áp dụng**. Không nên tính trường tùy chọn là lỗi. |
| **Validity – Hợp lệ** | Dữ liệu có tuân thủ kiểu, miền giá trị, định dạng và ràng buộc đã công bố không? | `status` thuộc tập cho phép; `total_amount >= 0`. | Tỷ lệ bản ghi đạt từng ràng buộc. Định dạng hợp lệ chưa đảm bảo nội dung đúng thực tế. |
| **Accuracy – Chính xác** | Giá trị có phản ánh đúng sự kiện/thực thể thực tế không? | Tổng tiền đơn hàng phải khớp kết quả đối soát đáng tin cậy từ nguồn thanh toán. | So sánh với nguồn chuẩn, chứng từ hoặc mẫu được xác minh; không thể khẳng định chỉ bằng regex hay kiểu dữ liệu. |
| **Consistency – Nhất quán** | Các giá trị liên quan có phù hợp với nhau trong cùng bảng, giữa bảng hoặc giữa hệ thống không? | `status = 'PAID'` thì `paid_at` có giá trị; tổng theo chi tiết hàng khớp tổng đơn theo quy tắc làm tròn. | Tỷ lệ quan hệ/đối soát đạt; cần thống nhất định nghĩa và thời điểm chụp dữ liệu. |
| **Uniqueness – Duy nhất** | Có bao nhiêu thực thể bị ghi lặp trái với grain và khóa nghiệp vụ? | Tại grain “mỗi đơn hàng một dòng”, `order_id` xuất hiện đúng một lần. | Tỷ lệ dòng thuộc khóa xuất hiện đúng một lần; không xem mọi lần lặp là lỗi trước khi xác định grain. |
| **Timeliness – Kịp thời** | Dữ liệu có sẵn đúng lúc cần dùng, với độ trễ chấp nhận được không? | Giao dịch phải xuất hiện trong báo cáo tối đa 15 phút sau khi hệ thống nguồn xác nhận. | Đo độ trễ từ sự kiện/nguồn đến khi dữ liệu sẵn sàng; phân biệt freshness của bảng với độ trễ từng bản ghi. |

Các khía cạnh có thể giao nhau, nhưng **không thay thế nhau**. `total_amount = 100000` là số không âm (hợp lệ) nhưng có thể sai số tiền thực thanh toán (không chính xác). Bảng không có `NULL` (có vẻ đầy đủ) vẫn có thể chứa đơn trùng hoặc đến trễ.

Một số hệ thống bổ sung **referential integrity** (toàn vẹn tham chiếu, chẳng hạn `customer_id` phải tồn tại trong bảng khách hàng) hoặc **reliability** làm khía cạnh riêng. Trong bài này, toàn vẹn tham chiếu có thể được biểu diễn bằng quy tắc nhất quán giữa các bảng; tên phân loại không quan trọng bằng điều kiện đo được và trách nhiệm xử lý.

### 3.1. Tỷ lệ chất lượng phải có mẫu số rõ ràng

Cho tập bản ghi (E_r) là các dòng mà quy tắc (r) **áp dụng**, và (P_r) là các dòng trong đó đạt quy tắc:

\[
\operatorname{pass\_rate}(r)=\frac{|P_r|}{|E_r|}\times 100\%.
\]

Nếu không có dòng nào thuộc (E_r), kết quả là **không có dữ liệu để đánh giá** (*N/A*), không mặc nhiên bằng 100%. Cần lưu đồng thời tử số, mẫu số, thời điểm chạy, phiên bản quy tắc và tập dữ liệu đã đánh giá.

Ví dụ trong 10 bản ghi thuộc phạm vi đánh giá:

- 8 bản ghi có `customer_id` bắt buộc → completeness của trường này là **80%**.
- 9 bản ghi có `total_amount` không null và không âm → validity của số tiền là **90%**.
- Một cặp dòng có cùng `order_id` tại grain “một đơn một dòng” → 8 dòng thuộc khóa xuất hiện đúng một lần, nên row-level uniqueness pass rate là **80%**.

Không nhân ba tỷ lệ trên để tạo một “điểm chất lượng tổng” nếu chưa có định nghĩa chính thức: cùng một dòng có thể vi phạm nhiều quy tắc, các phép đo dùng mẫu số khác nhau và mức độ rủi ro khác nhau. Nếu cần điểm tổng hợp, chủ sở hữu dữ liệu phải quyết định rõ trọng số, cách tính và mục đích sử dụng.

## 4. Data profiling: khảo sát trước khi đặt ngưỡng

*Data profiling* giúp phát hiện cấu trúc và phân bố thực của dữ liệu, từ đó chọn quy tắc có cơ sở. Với `stg_orders`, nên xem ít nhất:

1. **Quy mô và lịch sử:** tổng số dòng, số dòng theo ngày/giờ, số ngày không phát sinh dữ liệu.
2. **Độ thiếu:** tỷ lệ `NULL`, chuỗi rỗng, giá trị mặc định đáng ngờ (`'UNKNOWN'`, `'N/A'`, `0` tùy ngữ cảnh).
3. **Phân bố và miền giá trị:** top giá trị của `status`, min/max/percentile của `total_amount`, độ dài mã.
4. **Khóa và quan hệ:** số giá trị khác biệt, nhóm khóa trùng, khóa ngoại không tìm thấy bản ghi tương ứng.
5. **Thời gian:** ngày sự kiện, ngày nạp, độ trễ nạp; kiểm tra múi giờ và các bản ghi đến muộn.
6. **Xu hướng:** so sánh với dữ liệu lịch sử theo giờ, ngày trong tuần, mùa vụ, đợt khuyến mãi.

Ví dụ SQL dưới đây dùng **PostgreSQL**. Các hàm `FILTER`, `TRIM`, `EXTRACT` hoặc phép toán timestamp có thể cần điều chỉnh khi dùng hệ quản trị khác.

```sql
-- Profiling theo từng trường và trạng thái, giữ nguyên các dòng nguồn.
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR TRIM(customer_id) = ''
    ) AS missing_customer_count,
    COUNT(*) FILTER (
        WHERE total_amount IS NULL OR total_amount < 0
    ) AS invalid_amount_count,
    COUNT(*) FILTER (
        WHERE status IS NULL
           OR status NOT IN ('NEW', 'PAID', 'CANCELLED')
    ) AS invalid_status_count,
    MIN(created_at) AS earliest_created_at,
    MAX(created_at) AS latest_created_at,
    MAX(ingested_at) AS latest_ingested_at
FROM stg_orders;

-- Phân bố trạng thái, kể cả NULL nếu có.
SELECT status, COUNT(*) AS row_count
FROM stg_orders
GROUP BY status
ORDER BY row_count DESC;

-- Nhóm khóa bị lặp: chỉ xác định là LỖI khi grain là một dòng/một order_id.
SELECT order_id, COUNT(*) AS occurrences
FROM stg_orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

Kết quả profiling **không tự quyết định** một giá trị hiếm là sai. Đơn trị giá rất lớn có thể hoàn toàn hợp pháp; một `status` mới có thể là thay đổi sản phẩm được phê duyệt. Cần đối chiếu định nghĩa nghiệp vụ và thay đổi từ bên cung cấp trước khi kết luận.

## 5. Từ kỳ vọng nghiệp vụ đến quy tắc có thể chạy

Một quy tắc chất lượng nên được mô tả bằng ít nhất các thành phần sau:

| Thành phần | Ví dụ |
|---|---|
| **Rule ID và phiên bản** | `DQ_ORD_001`, phiên bản 1.0 |
| **Mục tiêu / dimension** | Tính đầy đủ của mã khách hàng trên đơn cần định danh |
| **Phạm vi áp dụng** | Dòng `status IN ('NEW', 'PAID')` thuộc kênh bán hàng yêu cầu tài khoản |
| **Điều kiện đạt** | `customer_id IS NOT NULL AND TRIM(customer_id) <> ''` |
| **Metric, mẫu số** | Số dòng đạt / số dòng thuộc phạm vi |
| **Ngưỡng và cách phản ứng** | Ví dụ dưới 99,5% cảnh báo; dưới 98% dừng bước xuất báo cáo theo chính sách đã duyệt |
| **Chủ sở hữu và đầu ra lỗi** | Nhóm dữ liệu đơn hàng; xuất `order_id`, lý do, thời gian, phiên bản rule |

**Lưu ý:** một phép kiểm tra tại thời điểm nạp có thể khác phép kiểm tra trước khi công bố báo cáo. Pipeline thời gian thực có thể chấp nhận bản ghi tạm thời thiếu `paid_at` trong khi giao dịch đang xử lý; sau khi trạng thái đã chuyển sang `PAID`, thiếu `paid_at` mới là vi phạm. Phạm vi và thời điểm kiểm tra quyết định ý nghĩa kết quả.

### 5.1. Kiểm tra SQL minh họa

Truy vấn sau kết hợp số dòng đạt và tỷ lệ đạt trên **toàn bộ** bảng theo một số quy tắc đơn giản. Điều kiện `order_id` duy nhất đang giả định grain “mỗi đơn hàng một dòng”.

```sql
WITH checked AS (
    SELECT
        order_id,
        customer_id,
        total_amount,
        status,
        paid_at,
        COUNT(*) OVER (PARTITION BY order_id) AS key_occurrences
    FROM stg_orders
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL AND TRIM(customer_id) <> ''
    ) AS customer_present_rows,
    COUNT(*) FILTER (
        WHERE total_amount IS NOT NULL AND total_amount >= 0
    ) AS valid_amount_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NOT NULL AND key_occurrences = 1
    ) AS unique_order_rows,
    COUNT(*) FILTER (
        WHERE status = 'PAID' AND paid_at IS NULL
    ) AS paid_without_paid_at_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL AND TRIM(customer_id) <> ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS customer_completeness_pct
FROM checked;
```

Nếu bảng rỗng, `NULLIF(COUNT(*), 0)` tránh chia cho 0 và trả tỷ lệ `NULL`; hệ thống giám sát nên hiển thị **N/A** và có kiểm tra riêng về việc bảng rỗng bất thường. Để kiểm tra tính chính xác của `total_amount`, truy vấn này **chưa đủ**: phải đối chiếu với số tiền từ nguồn chuẩn, có quy tắc xử lý hoàn tiền, giảm giá, thuế và chênh lệch thời điểm.

### 5.2. Kiểm tra Java minh họa

Ở lớp nhận dữ liệu, Java có thể kiểm tra từng bản ghi trước khi ghi nhận hoặc đưa vào bước biến đổi. Ví dụ Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record OrderInput(String orderId, String customerId,
                  BigDecimal totalAmount, String status) {}

public class OrderQuality {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");

    static List<String> violations(OrderInput order) {
        List<String> errors = new ArrayList<>();
        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("DQ_ORD_ID_REQUIRED");
        }
        if (order.totalAmount() == null ||
                order.totalAmount().compareTo(BigDecimal.ZERO) < 0) {
            errors.add("DQ_ORD_AMOUNT_NON_NEGATIVE");
        }
        if (order.status() == null ||
                !ALLOWED_STATUSES.contains(order.status())) {
            errors.add("DQ_ORD_STATUS_ALLOWED");
        }
        return errors;
    }
}
```

Hàm trả về **danh sách mã vi phạm**, giúp lớp gọi ghi log, cách ly hoặc phản hồi về nguồn. Kiểm tra tính duy nhất trên **toàn tập** không thể thực hiện đúng chỉ bằng hàm này vì nó không nhìn thấy các bản ghi khác; cần cơ sở dữ liệu, khóa/ràng buộc phù hợp hoặc trạng thái xử lý stream. Một `Set` lưu trong tiến trình cũng không đủ nếu dữ liệu phân tán nhiều instance hoặc xử lý lại sau khởi động.

Nên phân biệt **fail-fast** (dừng khi gặp lỗi nghiêm trọng) và **collect-errors** (thu thập đủ lỗi để xử lý hàng loạt). Chọn cách nào tùy tác động nghiệp vụ và yêu cầu latency; luôn giữ khả năng truy vết bản ghi, quy tắc và phiên bản kiểm tra.

## 6. Freshness, timeliness và phát hiện bất thường

**Freshness** mô tả dữ liệu mới đến mức nào, thường đo bằng thời điểm cập nhật gần nhất. **Timeliness** đánh giá dữ liệu có đến đúng thời hạn phục vụ nhu cầu hay không. Bảng vừa được cập nhật (*fresh*) vẫn có thể chứa sự kiện đến trễ nhiều giờ; ngược lại, một bảng không đổi trong ngày có thể bình thường nếu nguồn chỉ chạy theo ngày.

Hai thước đo thường dùng:

- **Độ tuổi lần nạp gần nhất:** `current_time - max(ingested_at)`, phù hợp để biết pipeline có ngừng nạp không.
- **Độ trễ từng sự kiện:** `ingested_at - created_at` (hoặc mốc nguồn đáng tin cậy), phù hợp để đo phần trăm bản ghi đến trong SLA. Phải thống nhất múi giờ, độ lệch đồng hồ, cửa sổ trễ và định nghĩa `created_at`.

```sql
-- PostgreSQL: số phút kể từ bản ghi được nạp gần nhất.
SELECT
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(ingested_at))) / 60.0
        AS minutes_since_last_ingest
FROM stg_orders;

-- Tỷ lệ giao dịch được nạp trong 15 phút, chỉ tính dòng có đủ hai mốc.
SELECT
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE ingested_at >= created_at
          AND ingested_at <= created_at + INTERVAL '15 minutes'
    ) AS on_time_rows
FROM stg_orders
WHERE created_at IS NOT NULL AND ingested_at IS NOT NULL;
```

Truy vấn thứ hai trả **số lượng** để tính tỷ lệ theo mẫu số `eligible_rows`; các dòng thiếu timestamp phải có **quy tắc completeness riêng**, tránh loại chúng khỏi phép đo độ trễ rồi vô tình che giấu lỗi. Số liệu “15 phút” chỉ là SLA minh họa, cần xác lập theo yêu cầu thực tế.

Phát hiện bất thường nên đặt cạnh ngữ cảnh: số dòng mỗi giờ, tỷ lệ null, tỷ lệ lỗi, tỷ lệ khóa trùng, phân bố trạng thái và độ trễ. So sánh theo cùng khung giờ/ngày trong tuần hoặc sự kiện kinh doanh để hạn chế cảnh báo giả. **Anomaly là tín hiệu điều tra; rule violation là kết quả vi phạm điều kiện đã định nghĩa.**

## 7. Xử lý lỗi và giám sát trong pipeline

Với một bản ghi vi phạm, quy trình khả thi là:

1. **Phát hiện và ghi bằng chứng:** ID bản ghi, nguồn, thời điểm nạp, `rule_id`, giá trị liên quan và kết quả check; tránh đưa dữ liệu nhạy cảm vào log không cần thiết.
2. **Phân loại tác động:** lỗi *blocking* ảnh hưởng báo cáo/thanh toán hoặc lỗi có thể chấp nhận tạm thời với cảnh báo; quyết định dựa trên chủ sở hữu dữ liệu.
3. **Cách ly/đánh dấu:** giữ bản ghi gốc và lý do vi phạm tại khu vực phù hợp; không âm thầm xóa dữ liệu để tăng tỷ lệ đạt.
4. **Xác minh nguồn và nguyên nhân:** lỗi có thể nằm ở dữ liệu đầu vào, chuyển đổi kiểu, join nhân bản dòng, xử lý trạng thái hoặc thay đổi schema.
5. **Khắc phục ở đúng điểm:** sửa nguồn hoặc phép biến đổi; tái xử lý (*replay/backfill*) theo cơ chế **idempotent** để không nhân đôi dữ liệu.
6. **Đo lại và phòng ngừa:** đối chiếu trước/sau, cập nhật kiểm tra hồi quy, ghi nhận incident, owner và hành động ngăn tái diễn.

Ví dụ, báo cáo doanh thu tăng gấp đôi có thể bắt nguồn từ phép `JOIN` giữa đơn hàng và nhiều dòng chi tiết. Nếu chỉ thêm `DISTINCT` vào báo cáo, kết quả có thể tạm đẹp lên nhưng vẫn che lỗi grain, làm mất các trường hợp hợp lệ. Cần kiểm tra khóa, quan hệ một-nhiều và phép tổng hợp đúng mức hạt.

Sơ đồ kiểm soát tổng quát:

```mermaid
flowchart LR
    A[Hệ thống nguồn] --> B[Nạp dữ liệu thô]
    B --> C[Profiling và kiểm tra quy tắc]
    C --> D{Đạt điều kiện công bố?}
    D -- Có --> E[Bảng đã kiểm soát]
    D -- Không --> F[Cách ly và ghi lỗi]
    F --> G[Điều tra, sửa, xử lý lại]
    G --> C
    E --> H[Báo cáo hoặc dịch vụ]
    C --> I[Metric, log, cảnh báo]
    I --> J[Theo dõi xu hướng và SLA]
```

Pipeline thực tế có thể cho phép **công bố có cảnh báo** đối với lỗi nhẹ. Khi đó cần nêu rõ tỷ lệ lỗi, phạm vi bản ghi bị loại và độ tin cậy của kết quả để người dùng hiểu giới hạn dữ liệu.

## 8. Trình tự học và thực hành đề xuất

Không nên bắt đầu bằng cách viết hàng chục điều kiện SQL khi chưa biết dữ liệu đại diện cho cái gì. Lộ trình dưới đây đi từ ý nghĩa nghiệp vụ tới vận hành, mỗi chặng có sản phẩm có thể kiểm chứng:

| Chặng | Nội dung cần học và làm | Kết quả đầu ra cần có |
|---|---|---|
| **1. Hiểu bối cảnh và grain** | Mục đích sử dụng, nguồn dữ liệu, đường đi pipeline, owner, tập trường quan trọng và khóa nghiệp vụ. | Sơ đồ nguồn → đích; mô tả grain và vài rủi ro gây quyết định sai. |
| **2. Profiling bằng SQL** | Đếm dòng, null/blank, phân bố, giá trị ngoài miền, khóa lặp và phân bố thời gian. | Báo cáo profiling có câu truy vấn, số liệu, khoảng thời gian và quan sát ban đầu. |
| **3. Chọn dimension và định nghĩa rule** | Liên kết sáu khía cạnh với nghiệp vụ; xác định phạm vi áp dụng, tử/mẫu số, nguồn chuẩn, ngưỡng, severity. | Danh mục quy tắc có `rule_id`, owner, cách đo và chính sách phản ứng. |
| **4. Triển khai check SQL/Java** | Kiểm tra ở điểm nạp, trong phép biến đổi và trước công bố; tổ chức kết quả theo bản ghi và theo lần chạy. | Chương trình/truy vấn cho kết quả lặp lại được, kèm dữ liệu lỗi truy vết được. |
| **5. Xử lý lỗi và xác nhận nguyên nhân** | Phân loại, cách ly, sửa tại nguồn, kiểm tra lại, backfill an toàn. | Nhật ký sự cố, danh sách lỗi, quyết định xử lý và số liệu trước/sau. |
| **6. Giám sát pipeline** | Lưu metric theo thời gian, freshness, volume, drift, cảnh báo theo threshold/SLO. | Dashboard hoặc báo cáo vận hành thể hiện vi phạm, xu hướng, owner và thời gian khắc phục. |
| **7. Cải tiến liên tục** | Rà lại false positive, thay đổi data contract, kiểm thử với lịch sử, cập nhật quy tắc khi nghiệp vụ đổi. | Bộ quy tắc có phiên bản và chu trình rà soát định kỳ. |

**Thứ tự phụ thuộc:** bước 1 quyết định cách hiểu lỗi; bước 2 cung cấp bằng chứng; bước 3 quyết định điều gì phải đúng; bước 4 thực thi; bước 5 và 6 giúp kiểm soát được vận hành; bước 7 giữ quy tắc không lỗi thời. Khi triển khai thực tế, profiling và tinh chỉnh quy tắc có thể lặp nhiều vòng.

### 8.1. Bài thực hành xuyên suốt

Giả sử mỗi dòng của `stg_orders` tương ứng một đơn hàng cuối cùng; doanh thu công bố lấy từ các đơn `PAID`. Thực hiện các yêu cầu:

1. Viết một câu định nghĩa grain và khóa nghiệp vụ. Nêu trường hợp giả định này không còn đúng (ví dụ dữ liệu là lịch sử thay đổi trạng thái).
2. Chạy ba truy vấn profiling ở mục 4. Xác định các giá trị thiếu, trạng thái lạ, nhóm `order_id` lặp và thời điểm cập nhật gần nhất.
3. Thiết kế ít nhất sáu quy tắc, mỗi khía cạnh chất lượng một quy tắc. Với **accuracy**, nêu nguồn thực tế dùng đối soát số tiền, không thay thế bằng kiểm tra số không âm.
4. Chọn hai quy tắc kiểm tra trong SQL và một quy tắc kiểm tra bản ghi bằng Java. Với mỗi quy tắc ghi rõ mẫu số, điều kiện pass, `rule_id` và cách xuất bản ghi lỗi.
5. Mô tả trường hợp một bản ghi `PAID` không có `paid_at`: phát hiện ở bước nào, mức độ ảnh hưởng, ai sửa, dữ liệu có được công bố không và xử lý lại ra sao.
6. Đề xuất tối thiểu ba metric vận hành: ví dụ tỷ lệ thiếu `customer_id`, số nhóm khóa trùng, tuổi lần nạp gần nhất; chọn ngưỡng minh họa và giải thích vì sao.

**Tiêu chí hoàn thành:** người khác có thể tái chạy phép kiểm tra trên cùng dữ liệu, hiểu vì sao bản ghi được coi là lỗi, biết ai xử lý và phân biệt lỗi đã xác thực với bất thường cần điều tra. Một dashboard chỉ có tỷ lệ xanh/đỏ nhưng không truy vết được dữ liệu hoặc nguyên nhân chưa đáp ứng mục tiêu này.

## 9. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Schema đúng nghĩa là chất lượng tốt.” | Schema validation chỉ bao phủ một phần tính hợp lệ; không chứng minh tính chính xác, đầy đủ, duy nhất hay kịp thời. |
| “Không có `NULL` nghĩa là đầy đủ.” | Chuỗi rỗng, giá trị mặc định giả và trường bắt buộc theo trạng thái cũng cần kiểm tra. |
| “Giá trị đúng định dạng thì đúng thực tế.” | Số điện thoại đúng mẫu vẫn có thể sai người; accuracy đòi hỏi nguồn đối chiếu đáng tin. |
| “Cứ trùng `order_id` là dữ liệu lỗi.” | Phải biết grain: bảng sự kiện có thể có nhiều dòng hợp lệ cho cùng một đơn. |
| “Có bất thường thì xóa ngay.” | Bất thường cần xác minh; xóa dữ liệu gốc có thể mất bằng chứng hoặc làm sai kết quả. |
| “Tỷ lệ pass cao là đủ.” | Cần biết mẫu số, mức độ nghiêm trọng, số lượng lỗi tuyệt đối, xu hướng, ảnh hưởng người dùng và thời gian khắc phục. |
| “Đã sửa bản ghi lỗi là xong.” | Phải khắc phục nguyên nhân, kiểm tra lại pipeline và bảo đảm chạy lại không tạo lỗi mới. |

**Ghi nhớ:** Data Quality là chuỗi công việc có thể đo, giải thích và vận hành. Hãy bắt đầu từ nhu cầu sử dụng và grain của dữ liệu; dùng profiling để hiểu thực trạng; biến kỳ vọng thành quy tắc có mẫu số, nguồn chuẩn và chủ sở hữu; dùng SQL/Java để thực thi; rồi theo dõi, xử lý và cải tiến qua từng lần chạy pipeline.
