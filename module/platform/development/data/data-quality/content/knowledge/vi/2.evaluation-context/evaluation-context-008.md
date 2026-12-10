# Phân biệt lỗi dữ liệu, ngoại lệ nghiệp vụ và trường hợp chưa xác định

> **Chương:** Ngữ cảnh đánh giá  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Đánh giá dữ liệu theo độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời trong **ngữ cảnh nghiệp vụ**. Một giá trị khác thường chưa đủ để kết luận là lỗi; tương tự, chưa đủ thông tin chưa có nghĩa là dữ liệu hợp lệ.

## 1. Tình huống mở đầu: cùng một dấu hiệu, ba kết luận

Giả sử hệ thống bán hàng chuyển bảng đơn hàng sang kho phân tích. Công cụ profiling phát hiện một số bản ghi không có `customer_id`:

| Bản ghi | `customer_id` | `is_guest` | Thông tin đi kèm | Nhận định |
| --- | --- | --- | --- | --- |
| A101 | `NULL` | `false` | Đơn của người dùng đã đăng ký; quy tắc bắt buộc có mã khách | **Lỗi dữ liệu** |
| A102 | `NULL` | `true` | Khách mua không cần tài khoản; chính sách cho phép không có mã | **Ngoại lệ nghiệp vụ hợp lệ** đối với phép kiểm tra thiếu mã khách chung |
| A103 | `NULL` | `NULL` | Chưa nhận được kết quả phân loại khách; vẫn trong thời gian chờ cho phép | **Chưa xác định** |

Một phép kiểm tra đơn giản như `customer_id IS NULL` phát hiện được **hiện tượng** nhưng chưa cho biết **bản chất**. Nếu lập tức loại cả ba bản ghi, hệ thống sẽ từ chối một đơn hàng hợp lệ. Nếu bỏ qua cả ba, dữ liệu thiếu bắt buộc có thể lọt vào báo cáo.

Người triển khai DATA_QUALITY cần biết khi nào phải chặn, khi nào chấp nhận theo quy tắc nghiệp vụ và khi nào cần thu thập thêm bằng chứng, đối soát hoặc kiểm tra lại sau.

## 2. Định nghĩa và ranh giới ba loại kết luận

### 2.1. Lỗi dữ liệu (*data error / quality violation*)

Là trường hợp **đã có đủ bằng chứng** để kết luận một bản ghi, tập dữ liệu hoặc việc phân phối dữ liệu vi phạm một yêu cầu áp dụng trong ngữ cảnh cụ thể. Yêu cầu có thể đến từ hợp đồng dữ liệu, quy tắc nghiệp vụ đã phê duyệt, nguồn đối soát đáng tin hoặc cam kết vận hành.

Ví dụ:

- `order_id` bắt buộc nhưng rỗng.
- `total_amount_minor = -5000` trong bảng **tổng tiền đơn hàng** mà miền giá trị chỉ cho phép không âm.
- Hai dòng cùng `order_id` trong bảng snapshot với hạt dữ liệu là một dòng cho mỗi đơn.
- Đơn không phải khách vãng lai bị thiếu `customer_id` khi thông tin loại khách đã được xác nhận.
- Pipeline không cung cấp batch đúng hạn theo cam kết, dù giá trị các trường trong batch có thể vẫn chính xác.

**Lưu ý:** Có thể chứng minh lỗi kịp thời của pipeline mà **chưa chứng minh** được số tiền hoặc trạng thái thanh toán trong bản ghi là sai. Phải lưu đúng loại vi phạm, không suy diễn sang một lỗi khác.

### 2.2. Ngoại lệ nghiệp vụ hợp lệ (*valid business exception*)

Là trường hợp dữ liệu **khác điều kiện thông thường hoặc bị rule khái quát hóa đánh dấu**, nhưng sự khác biệt được **quy tắc nghiệp vụ có hiệu lực cho phép** và có đủ bằng chứng áp dụng quy tắc đó.

Ví dụ:

- Đơn hàng của **khách vãng lai** không có `customer_id`, nếu loại đơn này được phép không có tài khoản.
- Tổng tiền đơn hàng bằng 0 vì chương trình tặng 100% giá trị hàng hóa được xác nhận; kiểm tra `total_amount_minor > 0` là quá chặt.
- Dòng điều chỉnh hoàn tiền mang số tiền âm trong **sổ giao dịch có quy ước dấu**; không thể lấy ràng buộc của cột “tổng giá trị đơn hàng” áp vào cột “số tiền điều chỉnh”.
- Dữ liệu một điểm bán đóng cửa theo lịch hợp lệ không phát sinh giao dịch, nếu lịch hoạt động được đưa vào quy tắc kiểm tra độ mới.

Để được công nhận là ngoại lệ hợp lệ, thường cần **điều kiện áp dụng rõ ràng, nguồn bằng chứng và người sở hữu chính sách**. Một giá trị cực đoan, hiếm gặp hoặc “nhìn có vẻ hợp lý” **không tự động** là ngoại lệ nghiệp vụ. Cũng không được dùng nhãn “ngoại lệ” để miễn trừ mọi kiểm tra khác cho bản ghi.

### 2.3. Trường hợp chưa xác định (*undetermined / insufficient evidence*)

Là trường hợp tại thời điểm đánh giá, **chưa đủ cơ sở** để khẳng định bản ghi vi phạm hay được phép. Kết luận phải được giữ ở trạng thái chờ xác minh, kèm lý do thiếu bằng chứng và thời điểm đánh giá lại.

Ví dụ:

- `is_guest` chưa được làm giàu từ hệ thống khách hàng; chưa biết việc thiếu `customer_id` có hợp lệ hay không.
- Cổng thanh toán chưa cung cấp trạng thái giao dịch đồng bộ với mốc thời gian đang xét; không thể kết luận `status = 'PAID'` của đơn là sai.
- Giá trị doanh thu lệch so với báo cáo tài chính nhưng hai hệ thống chưa thống nhất việc cộng thuế, trừ hoàn tiền, tiền tệ và thời điểm ghi nhận.
- Một đợt dữ liệu có số lượng bản ghi giảm mạnh nhưng chưa có lịch kinh doanh, khối lượng nguồn hoặc sự kiện đóng cửa để giải thích.

**Chưa xác định không phải là “không có lỗi”.** Nó cũng không đồng nghĩa với `NULL`: một trường `NULL` có thể là lỗi chắc chắn nếu trường đó bắt buộc; ngược lại, dữ liệu có đủ các trường vẫn chưa thể xác nhận chính xác nếu thiếu nguồn đối soát.

### 2.4. So sánh nhanh

| Tiêu chí | Lỗi dữ liệu | Ngoại lệ nghiệp vụ hợp lệ | Chưa xác định |
| --- | --- | --- | --- |
| Bằng chứng hiện tại | Đủ để xác nhận **vi phạm** | Đủ để xác nhận **quy tắc cho phép** | Chưa đủ hoặc mâu thuẫn |
| Quan hệ với quy tắc | Không đạt yêu cầu áp dụng | Đạt nhánh điều kiện đặc biệt của yêu cầu | Chưa quyết định được nhánh nào |
| Hành động chính | Cách ly, sửa tại nguồn, xử lý lại hoặc chặn xuất bản theo mức ảnh hưởng | Cho phép đi tiếp và gắn nhãn/ghi nhận căn cứ | Giữ trạng thái chờ, lấy nguồn tham chiếu, hẹn đánh giá lại |
| Ai xác nhận | Chủ sở hữu quy tắc, người vận hành, đội nguồn khi cần | Chủ sở hữu nghiệp vụ/chính sách | Chủ sở hữu nguồn còn thiếu và người quản trị chất lượng |
| Sai lầm thường gặp | Gọi mọi bất thường là lỗi | Dùng ngoại lệ để bỏ qua vi phạm thật | Coi “không chứng minh được sai” là “đúng” |

**Trạng thái đạt chuẩn (`PASS`)** cũng cần được phân biệt. Một bản ghi thông thường thỏa các quy tắc áp dụng là `PASS`. Một bản ghi đi qua **nhánh chính sách đặc biệt được phê duyệt** có thể được ghi `BUSINESS_EXCEPTION` để báo cáo lý do. Cả hai có thể được chấp nhận cho một mục đích sử dụng, nhưng phải lưu tách biệt để theo dõi chất lượng và xu hướng nghiệp vụ.

## 3. Phân loại phụ thuộc vào ngữ cảnh đánh giá

Không thể gắn nhãn chắc chắn chỉ dựa trên một ô dữ liệu. Trước khi viết SQL/Java, cần chốt **bộ ngữ cảnh**:

| Thành phần | Câu hỏi bắt buộc | Ví dụ |
| --- | --- | --- |
| **Mục đích sử dụng** | Dữ liệu phục vụ vận hành tức thời, đối soát hay báo cáo cuối ngày? | Trạng thái thanh toán tạm thời có thể đủ cho dashboard vận hành, chưa đủ cho ghi nhận doanh thu. |
| **Grain và phạm vi** | Mỗi dòng là snapshot, sự kiện hay dòng điều chỉnh? Khóa duy nhất trong phạm vi nào? | `order_id` lặp trong event log có thể hợp lệ; trong snapshot cuối cùng phải kiểm thêm. |
| **Định nghĩa ngữ nghĩa** | Trạng thái, số tiền, đơn vị, thời điểm mang nghĩa gì? | `PAID` là đã thu tiền (*captured*) hay mới chấp thuận (*authorized*)? |
| **Quy tắc và phiên bản** | Chính sách có hiệu lực vào ngày nào, với nhóm dữ liệu nào? | Cho phép `customer_id` trống nếu `is_guest = true`. |
| **Bằng chứng** | Nguồn nào xác nhận loại khách, chương trình giảm giá, giao dịch thanh toán? | Bảng khách hàng, ledger, trạng thái cổng thanh toán có mốc `as_of_at`. |
| **Thời gian và độ trễ** | Sự kiện đến muộn, nguồn đối soát cập nhật theo chu kỳ nào? | Làm giàu loại khách tối đa 15 phút sau ingest. |
| **Chính sách khi thiếu thông tin** | Chờ bao lâu, ai phụ trách và khi nào biến thành vi phạm SLA? | Sau 15 phút vẫn thiếu loại khách: lỗi thời hạn làm giàu, chưa chắc khách thuộc loại nào. |
| **Mức ảnh hưởng** | Sai lệch ở một dòng hay cả lô, có ảnh hưởng số liệu công bố không? | Sai khóa ở fact doanh thu có thể cần chặn; phân phối bất thường có thể cần điều tra. |

Ví dụ số tiền `-20.000` có thể:

- Là **lỗi** trong `orders.total_amount_minor` với ràng buộc tổng tiền không âm.
- Là **hợp lệ theo ngữ nghĩa nghiệp vụ** trong `refund_ledger.signed_adjustment_minor`.
- **Chưa xác định** nếu thiếu thông tin về việc cột được dùng để ghi tổng tiền hay điều chỉnh.

Tương tự, “không có đơn hàng nào trong 30 phút” không mặc nhiên là lỗi kịp thời: cần biết điểm bán đang hoạt động hay đã đóng cửa, hệ thống có dự kiến phát sinh dữ liệu hay không, và lịch pipeline.

## 4. Quy trình ra quyết định theo bằng chứng

Một quy trình triage dùng được trong vận hành nên tách **sàng lọc bất thường** khỏi **kết luận vi phạm**:

```mermaid
flowchart TD
    A["Phát hiện dấu hiệu bất thường hoặc rule fail"] --> B["Chốt mục đích, grain, rule và phiên bản"]
    B --> C{"Đã có vi phạm chắc chắn của quy tắc áp dụng?"}
    C -->|Có| D["DATA_ERROR: ghi loại vi phạm và bằng chứng"]
    C -->|Chưa| E{"Có chính sách cho phép và bằng chứng áp dụng?"}
    E -->|Có| F["BUSINESS_EXCEPTION: ghi điều kiện và căn cứ"]
    E -->|Không| G{"Đủ thông tin để kết luận đạt quy tắc thông thường?"}
    G -->|Có| H["PASS"]
    G -->|Không| I["UNDETERMINED: lý do, chủ sở hữu, hạn kiểm tra lại"]
    I --> J["Nhận thêm dữ liệu, đối soát hoặc hết hạn chờ"]
    J --> B
```

Các nhánh thể hiện **cách suy luận**, không phải một mệnh đề `if` duy nhất áp cho mọi dữ liệu. Đặc biệt:

1. **Phân biệt điều kiện chắc chắn vi phạm và điều kiện đang chờ chứng cứ.** `order_id` bắt buộc mà rỗng là lỗi ngay. Thiếu thông tin trạng thái thanh toán từ nguồn đang đồng bộ có thể mới là chưa xác định.
2. **Không xét ngoại lệ bằng cảm tính.** Nhánh ngoại lệ chỉ có hiệu lực khi chính sách cho phép đúng đối tượng, đúng thời điểm và có bằng chứng, chẳng hạn cờ khách vãng lai đáng tin.
3. **Đừng để một trạng thái duy nhất che mất nhiều vấn đề.** Một bản ghi có thể đồng thời sai `order_id`, trễ SLA và đang chờ đối soát thanh toán. Hệ thống thực tế nên lưu **danh sách phát hiện theo từng quy tắc**, rồi mới tổng hợp trạng thái điều phối.
4. **Giới hạn thời gian chờ không tạo ra sự thật mới.** Hết 15 phút có thể đủ kết luận **pipeline làm giàu trễ**; điều đó không chứng minh khách hàng chắc chắn là khách đã đăng ký. Giữ riêng kết luận về SLA và kết luận về loại khách.
5. **Nếu có mâu thuẫn giữa hai nguồn,** phải xác định thứ tự ưu tiên và độ tin cậy trước khi khẳng định một bên sai. Hai hệ thống dùng khác ngữ nghĩa có thể không thể đối soát trực tiếp.

## 5. Ví dụ có hợp đồng đánh giá: xác định mã khách hàng

Giả sử bảng staging `stg_orders` là **snapshot hiện tại** của đơn hàng, có các trường:

| Trường | Ý nghĩa và quy tắc trong bài |
| --- | --- |
| `order_id` | Khóa đơn hàng, bắt buộc không rỗng. |
| `customer_id` | Mã khách hàng; có thể thiếu nếu đơn là khách vãng lai. |
| `is_guest` | `true` = mua không cần tài khoản; `false` = khách đã đăng ký; `NULL` = chưa nhận kết quả phân loại loại khách. |
| `ingested_at` | Timestamp có múi giờ khi pipeline nhận đơn; bắt buộc, phải hợp lý so với đồng hồ hệ thống. |

**Chính sách minh họa:** Nguồn phân loại khách có tối đa **15 phút** sau `ingested_at` để xác định `is_guest`. Trong khoảng chờ, nếu thiếu cả `customer_id` và `is_guest`, kết luận về mã khách là chưa xác định. Sau hạn này, báo **lỗi chất lượng do không hoàn tất làm giàu đúng hạn**; vẫn chưa thể kết luận khách có tài khoản hay không. Mốc 15 phút và dung sai đồng hồ 2 phút chỉ là ví dụ, phải thay theo hợp đồng thực tế.

Giả sử thời điểm đánh giá là 10:00:

| Bản ghi | `customer_id` | `is_guest` | `ingested_at` | Kết luận về phép đánh giá |
| --- | --- | --- | --- | --- |
| A101 | Rỗng | `false` | 09:59 | **DATA_ERROR**: thiếu mã của khách đã đăng ký. |
| A102 | Rỗng | `true` | 09:58 | **BUSINESS_EXCEPTION**: khách vãng lai được miễn yêu cầu mã. |
| A103 | Rỗng | `NULL` | 09:57 | **UNDETERMINED**: còn trong hạn làm giàu. |
| A104 | Rỗng | `NULL` | 09:30 | **DATA_ERROR**: quá hạn làm giàu; chưa có kết luận về loại khách. |
| A105 | `C889` | `false` | 09:59 | **PASS** đối với phép kiểm mã khách. |
| A106 | Rỗng | `true` | `NULL` | **DATA_ERROR**: thiếu timestamp bắt buộc, dù thiếu mã khách được phép. |

Thứ tự các phép kiểm có ý nghĩa. Nếu `ingested_at` bắt buộc mà rỗng, bản ghi phải được ghi lỗi ngay, kể cả khi nhánh `is_guest = true` cho phép vắng `customer_id`. Để phục vụ xử lý, hệ thống có thể lưu cả hai kết quả theo hai rule khác nhau.

### 5.1. SQL PostgreSQL: phân loại có ngữ cảnh

Đây là **một phép kiểm cụ thể đối với mã khách và điều kiện tiên quyết**, không phải bộ kiểm chất lượng hoàn chỉnh cho tất cả trường đơn hàng. Cú pháp dùng PostgreSQL; `ingested_at` giả định có kiểu `timestamptz`.

```sql
WITH classified AS (
    SELECT
        order_id,
        customer_id,
        is_guest,
        ingested_at,
        CASE
            WHEN order_id IS NULL OR BTRIM(order_id) = ''
                THEN 'DATA_ERROR'
            WHEN ingested_at IS NULL
              OR ingested_at > CURRENT_TIMESTAMP + INTERVAL '2 minutes'
                THEN 'DATA_ERROR'
            WHEN customer_id IS NOT NULL AND BTRIM(customer_id) <> ''
                THEN 'PASS'
            WHEN is_guest IS TRUE
                THEN 'BUSINESS_EXCEPTION'
            WHEN is_guest IS FALSE
                THEN 'DATA_ERROR'
            WHEN ingested_at > CURRENT_TIMESTAMP - INTERVAL '15 minutes'
                THEN 'UNDETERMINED'
            ELSE 'DATA_ERROR'
        END AS assessment,
        CASE
            WHEN order_id IS NULL OR BTRIM(order_id) = ''
                THEN 'ORDER_ID_REQUIRED'
            WHEN ingested_at IS NULL
              OR ingested_at > CURRENT_TIMESTAMP + INTERVAL '2 minutes'
                THEN 'INVALID_INGESTED_AT'
            WHEN customer_id IS NOT NULL AND BTRIM(customer_id) <> ''
                THEN 'CUSTOMER_ID_PRESENT'
            WHEN is_guest IS TRUE
                THEN 'GUEST_CUSTOMER_ALLOWED'
            WHEN is_guest IS FALSE
                THEN 'REGISTERED_CUSTOMER_ID_REQUIRED'
            WHEN ingested_at > CURRENT_TIMESTAMP - INTERVAL '15 minutes'
                THEN 'WAITING_FOR_CUSTOMER_CLASSIFICATION'
            ELSE 'CUSTOMER_CLASSIFICATION_SLA_EXPIRED'
        END AS reason_code
    FROM stg_orders
)
SELECT
    order_id, customer_id, is_guest, ingested_at,
    assessment, reason_code
FROM classified
ORDER BY order_id NULLS FIRST;
```

Ở đây `IS TRUE` và `IS FALSE` giúp tách rõ `NULL` trong logic ba giá trị của SQL. Nếu viết `is_guest = false` trong biểu thức `WHERE`, những dòng `is_guest IS NULL` sẽ không được chọn như một giá trị `false`. Tương tự, kiểm miền trạng thái bằng `status NOT IN (...)` phải xét riêng `status IS NULL`, vì `NULL NOT IN (...)` cũng cho kết quả `UNKNOWN`.

**Quy ước biên thời gian:** Khi đủ đúng 15 phút, nhánh chờ kết thúc và lỗi SLA được ghi nhận. Dung sai đồng hồ 2 phút chỉ kiểm timestamp tương lai; nó không chứng minh `ingested_at` chính xác. Trong pipeline thật, nên cố định một `evaluation_time` theo `run_id` thay vì chạy lại cùng phép đo vào các thời điểm khác nhau và nhận kết luận không thể tái lập.

### 5.2. Đo tỷ lệ theo từng trạng thái

Giả sử kết quả kiểm trên được lưu vào bảng `dq_order_assessment` với mỗi dòng gồm `run_id`, `order_id`, `rule_id`, `assessment`, `reason_code`, `evaluated_at`. Chỉ số cho **một rule trong một lần chạy**:

```sql
SELECT
    assessment,
    COUNT(*) AS record_count,
    ROUND(
        COUNT(*)::numeric / NULLIF(SUM(COUNT(*)) OVER (), 0),
        4
    ) AS share_of_evaluated_records
FROM dq_order_assessment
WHERE run_id = :run_id
  AND rule_id = 'CUSTOMER_ID_CONTEXT_V1'
GROUP BY assessment
ORDER BY assessment;
```

` :run_id ` là tham số do ứng dụng hoặc công cụ truy vấn truyền vào, không phải biến SQL PostgreSQL tự tạo. Nếu chạy trực tiếp trong PostgreSQL thuần, thay bằng giá trị `run_id` đã escape/parameterize đúng cách. Mỗi tỷ lệ phải có **mẫu số** rõ: đây là phần trăm trong số bản ghi được **đánh giá bởi rule này**, không phải số bản ghi của toàn bộ hệ thống. Nếu chỉ đưa bản ghi nghi vấn vào bộ phân loại, mẫu số là tập nghi vấn, không thể dùng để tuyên bố “tỷ lệ lỗi của toàn bảng”.

Đồng thời theo dõi riêng tỷ lệ `DATA_ERROR`, `BUSINESS_EXCEPTION`, `UNDETERMINED`, số bản ghi không thể đánh giá do thiếu đầu vào và số bản ghi chưa được xử lý lại. Không gộp `UNDETERMINED` vào `PASS` để làm đẹp dashboard.

### 5.3. Java 17: cùng logic khi nhận dữ liệu

```java
import java.time.Duration;
import java.time.Instant;

public final class CustomerContextEvaluator {
    private static final Duration ENRICHMENT_GRACE =
        Duration.ofMinutes(15);
    private static final Duration FUTURE_CLOCK_TOLERANCE =
        Duration.ofMinutes(2);

    public enum Assessment {
        PASS, DATA_ERROR, BUSINESS_EXCEPTION, UNDETERMINED
    }

    public record OrderRow(
        String orderId,
        String customerId,
        Boolean isGuest,
        Instant ingestedAt
    ) {}

    public record Decision(
        Assessment assessment,
        String reasonCode,
        Instant recheckAt
    ) {}

    public static Decision evaluate(OrderRow row, Instant now) {
        if (row.orderId() == null || row.orderId().isBlank()) {
            return new Decision(
                Assessment.DATA_ERROR, "ORDER_ID_REQUIRED", null
            );
        }
        if (row.ingestedAt() == null ||
            row.ingestedAt().isAfter(now.plus(FUTURE_CLOCK_TOLERANCE))) {
            return new Decision(
                Assessment.DATA_ERROR, "INVALID_INGESTED_AT", null
            );
        }
        if (row.customerId() != null && !row.customerId().isBlank()) {
            return new Decision(
                Assessment.PASS, "CUSTOMER_ID_PRESENT", null
            );
        }
        if (Boolean.TRUE.equals(row.isGuest())) {
            return new Decision(
                Assessment.BUSINESS_EXCEPTION, "GUEST_CUSTOMER_ALLOWED", null
            );
        }
        if (Boolean.FALSE.equals(row.isGuest())) {
            return new Decision(
                Assessment.DATA_ERROR, "REGISTERED_CUSTOMER_ID_REQUIRED", null
            );
        }

        Instant deadline = row.ingestedAt().plus(ENRICHMENT_GRACE);
        if (now.isBefore(deadline)) {
            return new Decision(
                Assessment.UNDETERMINED,
                "WAITING_FOR_CUSTOMER_CLASSIFICATION",
                deadline
            );
        }
        return new Decision(
            Assessment.DATA_ERROR, "CUSTOMER_CLASSIFICATION_SLA_EXPIRED", null
        );
    }
}
```

Truyền `now` vào hàm giúp kết quả kiểm thử có thể lặp lại. Trong môi trường thật nên xử lý riêng `row == null`, đồng bộ mốc thời gian lấy từ clock/nguồn đáng tin, ghi version rule và tránh thay đổi trạng thái không kiểm soát giữa các lượt retry. Hàm trên chỉ kiểm **một ngữ cảnh**; nó không thay thế đối soát toàn tập bằng SQL, kiểm uniqueness hay kiểm toán nguồn chuẩn.

### 5.4. Vì sao `UNDETERMINED` phải được đánh giá lại?

Với A103, hệ thống nên lưu `assessment = UNDETERMINED`, `reason_code = WAITING_FOR_CUSTOMER_CLASSIFICATION`, `recheck_at = ingested_at + 15 minutes`. Khi thông tin làm giàu đến:

- Nếu `is_guest = true`, giữ nguyên `customer_id = NULL` có thể trở thành ngoại lệ hợp lệ.
- Nếu `is_guest = false` mà `customer_id` vẫn trống, xác nhận lỗi thiếu dữ liệu bắt buộc.
- Nếu vẫn chưa có `is_guest` sau hạn, xác nhận lỗi **không hoàn tất làm giàu đúng SLA**, đồng thời **giữ chưa xác định** về loại khách.

Hệ thống dùng một `assessment` tổng hợp có thể chọn `DATA_ERROR` khi vi phạm SLA đã chắc chắn, nhưng cần thêm một kết quả con cho phép kiểm “mã khách có bắt buộc hay không” để không đánh mất sự bất định. Đây là khác biệt giữa **trạng thái điều phối** và **kết luận theo từng quy tắc**.

## 6. Mở rộng: lỗi, ngoại lệ hay thiếu bằng chứng trong các chiều chất lượng?

| Chiều chất lượng | Ví dụ lỗi chắc chắn | Ví dụ ngoại lệ hợp lệ | Tình huống chưa xác định |
| --- | --- | --- | --- |
| **Đầy đủ** | Thiếu khóa bắt buộc của bản ghi đã chốt. | Đơn khách vãng lai không có mã tài khoản theo chính sách. | Chưa biết đơn thuộc loại khách nào khi nguồn đang làm giàu. |
| **Hợp lệ** | `status` ngoài tập đã thỏa thuận, không có quy tắc mở rộng. | Giá trị 0 được cho phép bởi chiến dịch giảm giá toàn phần. | Gặp mã trạng thái mới nhưng chưa xác minh đó là bản cập nhật hợp đồng hay lỗi ánh xạ. |
| **Chính xác** | Giá trị đã đối soát sai với chứng từ chuẩn cùng ngữ nghĩa/mốc thời gian. | Khoản điều chỉnh âm hợp lệ trong sổ hoàn tiền. | Nguồn chuẩn chưa về hoặc chưa thống nhất công thức tính. |
| **Nhất quán** | Hai giá trị mâu thuẫn sau khi bảo đảm cùng phiên bản và thời điểm. | Trạng thái tạm thời khác nhau trong thời gian đồng bộ được hợp đồng cho phép. | Chưa biết timestamp `as_of` và độ trễ mỗi nguồn. |
| **Duy nhất** | Hai dòng cùng khóa trong snapshot đã chốt grain. | Nhiều sự kiện cùng `order_id` trong event log có `event_id` riêng. | Chưa biết bảng là snapshot, CDC hay tập sự kiện. |
| **Kịp thời** | Batch đến trễ hơn SLA khi lịch chạy/điều kiện kích hoạt đã được xác nhận. | Nguồn không có phiên phát hành trong ngày nghỉ theo lịch được phê duyệt. | Thiếu watermark nguồn hoặc lịch phát sinh để quyết định luồng đã trễ. |

Nên xem “ngoại lệ hợp lệ” là **nhánh điều kiện của chính sách** thay vì “bỏ qua mọi lỗi của dòng”. Một đơn khách vãng lai có thể hợp lệ vì thiếu `customer_id` nhưng đồng thời sai số tiền, thiếu khóa hoặc đến quá muộn.

### Tình huống đối soát thanh toán

Một đơn có `status = 'PAID'`, trong khi bảng cổng thanh toán chưa thấy sự kiện `CAPTURED`. Các khả năng:

1. **Chưa xác định:** dữ liệu cổng thanh toán có độ trễ, watermark chưa bao phủ thời điểm cập nhật đơn, hoặc hai nguồn chưa cùng thời điểm `as_of`.
2. **Ngoại lệ nghiệp vụ:** một nhánh được phê duyệt như thanh toán không qua cổng này hoặc giao dịch giá trị 0; phải có cờ/loại thanh toán và bằng chứng tương ứng.
3. **Lỗi:** hợp đồng định nghĩa `PAID` bắt buộc đã thu tiền; nguồn đối soát đã đầy đủ đến sau mốc trạng thái đơn, giao dịch không thuộc ngoại lệ và vẫn không có bằng chứng thu tiền.

Chỉ đối soát cột mà không kiểm điều kiện **cùng nghĩa, cùng phạm vi, cùng thời điểm và độ đầy đủ của nguồn tham chiếu** dễ gây false positive. Ngược lại, chờ nguồn “vô thời hạn” gây false negative và che giấu vi phạm kịp thời.

## 7. Từ phát hiện bất thường đến kết luận vận hành

Các bộ kiểm tra có vai trò khác nhau:

| Lớp | Phát hiện gì? | Giới hạn |
| --- | --- | --- |
| **Data profiling** | Phân phối, tỷ lệ thiếu, giá trị lạ, trùng khóa, sự thay đổi so với baseline. | Thấy khác thường chưa chứng minh sai. |
| **Rule/constraint checks** | Ràng buộc có thể xác định: khóa bắt buộc, miền giá trị, liên hệ giữa các trường. | Rule thiếu điều kiện nghiệp vụ sẽ tạo false positive. |
| **Đối soát độc lập** | So với chứng từ, nguồn chuẩn, giao dịch và mốc thời gian đối chiếu. | Phải làm rõ nguồn nào đáng tin, có đồng bộ chưa. |
| **Quản lý ngoại lệ** | Chính sách đặc biệt, phạm vi áp dụng, chứng cứ và thời hạn hiệu lực. | Nếu không quản trị version, ngoại lệ trở thành “danh sách trắng” tùy tiện. |
| **Theo dõi sự bất định** | Trường hợp thiếu chứng cứ, người xử lý, deadline, số lần retry. | Nếu không có SLA và recheck, bản ghi bị treo mãi. |

### Bản ghi đánh giá nên lưu những gì?

Để theo dõi và truy vết, mỗi phát hiện nên có tối thiểu:

```yaml
run_id: "dq-20261210-1000"
record_key: "A103"
rule_id: "CUSTOMER_ID_CONTEXT"
rule_version: "1"
assessment: "UNDETERMINED"
reason_code: "WAITING_FOR_CUSTOMER_CLASSIFICATION"
evidence:
  customer_id: null
  is_guest: null
  ingested_at: "2026-12-10T09:57:00+07:00"
evaluated_at: "2026-12-10T10:00:00+07:00"
recheck_at: "2026-12-10T10:12:00+07:00"
owner: "customer-data-pipeline"
```

Đây là schema **minh họa** cho kết quả đánh giá, không phải định dạng chuẩn bắt buộc. Trong thực tế, có thể bổ sung phiên bản dữ liệu/contract, mã batch, checksum, liên kết đến bằng chứng nguồn, độ tin cậy, chính sách xử lý, người phê duyệt ngoại lệ và thời gian giải quyết. Tránh ghi dữ liệu cá nhân nhạy cảm trực tiếp vào log; lưu khóa tham chiếu và áp dụng quyền truy cập phù hợp.

### Hành động theo loại kết luận

**Với `DATA_ERROR`:** chỉ rõ rule vi phạm, quy mô ảnh hưởng và điểm phát sinh; tùy rủi ro có thể chặn phát hành, cách ly dòng lỗi, sửa tại nguồn, thực hiện backfill hoặc chạy lại idempotent. Phải đo tỷ lệ lỗi trước và sau xử lý, giữ dấu vết nguyên nhân.

**Với `BUSINESS_EXCEPTION`:** lưu mã chính sách, phạm vi, thời gian hiệu lực và bằng chứng. Vẫn chạy các quy tắc độc lập khác; theo dõi số lượng ngoại lệ để phát hiện việc sử dụng nhánh đặc biệt bất thường.

**Với `UNDETERMINED`:** xác định dữ liệu còn thiếu, chủ sở hữu, mốc thời gian chờ và bước điều tra. Lập lịch recheck theo watermark/sự kiện mới, báo động khi quá SLA, chống retry vô hạn và đảm bảo dashboard công khai thể hiện được mức độ chưa kết luận.

Không nên tự thay `NULL` bằng `0`, tự gắn `is_guest = true` hay loại tất cả bản ghi khác thường chỉ để tỷ lệ kiểm thử đẹp hơn. Những thay đổi như vậy có thể làm hỏng dữ liệu nghiệp vụ và che nguồn gây lỗi.

## 8. Giám sát, đo lường và tránh đánh giá sai chất lượng

Giả sử một lần chạy đánh giá 10.000 bản ghi, với kết quả tổng hợp **theo một rule**:

| Trạng thái | Số bản ghi | Tỷ lệ trên 10.000 |
| --- | ---: | ---: |
| `PASS` | 9.400 | 94% |
| `BUSINESS_EXCEPTION` | 300 | 3% |
| `DATA_ERROR` | 100 | 1% |
| `UNDETERMINED` | 200 | 2% |

Không thể nói “99% dữ liệu đạt chuẩn” bằng cách cộng 9.400 + 300 + 200: 200 bản ghi chưa xác định có thể đổi sang lỗi sau đối soát. Nếu mục tiêu là tỷ lệ vi phạm đã xác nhận, chỉ số là **1% trên tập đã đánh giá**, đồng thời công bố **2% chưa kết luận**. Nếu muốn tính tỷ lệ lỗi trên tập đã có quyết định cuối cùng thì mẫu số là `9.400 + 300 + 100 = 9.800`, kết quả khoảng **1,02%**; phải nêu rõ đã loại 200 bản ghi chờ khỏi mẫu số.

Một dashboard giám sát nên có:

- **Số lượng và tỷ lệ theo bốn trạng thái**, riêng cho từng rule, từng nguồn, từng đợt, cùng mẫu số.
- **Tuổi của các trường hợp `UNDETERMINED`**, số quá hạn, tỷ lệ được phân loại lại và thời gian đến khi có kết luận.
- **Số lượng ngoại lệ hợp lệ theo loại chính sách**; phát hiện tăng đột biến để xem có thay đổi nghiệp vụ hay lạm dụng miễn trừ.
- **Tỷ lệ lỗi theo sáu chiều chất lượng**, lỗi khóa trọng yếu, đối soát sai, độ trễ và tình trạng thiếu cả batch.
- **Phiên bản quy tắc, hợp đồng, mốc dữ liệu và watermark**, để giải thích sự thay đổi chỉ số theo thời gian.

**Hai mẫu số khác nhau:** tỷ lệ lỗi ở cấp **bản ghi** và tỷ lệ vi phạm ở cấp **rule evaluation** không như nhau. Nếu một bản ghi vi phạm ba rule, đếm số phát hiện có thể lớn hơn số bản ghi lỗi. Muốn có tỷ lệ bản ghi lỗi, phải đếm `DISTINCT record_key` trên tập đã chốt; muốn đo mức phổ biến của từng rule, sử dụng số lần rule đã chạy và số lần fail. Với batch rỗng, mẫu số 0 phải được biểu diễn là **không xác định/chưa có dữ liệu**, và kiểm riêng tính đầy đủ của batch.

## 9. Những sai lầm thường gặp

1. **Rule cứng thiếu điều kiện:** `customer_id IS NOT NULL` áp cho cả khách vãng lai. Cần viết điều kiện theo loại khách và nguồn xác nhận.
2. **Biến bất thường thống kê thành lỗi:** lượng giao dịch tăng gấp ba chưa nói được là gian lận hay lỗi thu thập; cần lịch sự kiện, nguồn chuẩn và thông tin chiến dịch.
3. **Biến lỗi thành ngoại lệ để tránh cảnh báo:** cho phép số tiền âm trong bảng tổng tiền đơn chỉ vì có vài dòng âm. Cần kiểm tra định nghĩa cột, nguồn và chính sách hoàn tiền.
4. **Gộp `UNKNOWN` với `FALSE`:** logic ba giá trị của SQL khiến `NULL` trong `WHERE` và `NOT IN` dễ bị bỏ sót nếu không xét tường minh.
5. **Không quản lý thời gian:** so trạng thái từ hai hệ thống khác watermark rồi kết luận mâu thuẫn; không có deadline khiến trạng thái chưa xác định tồn tại mãi.
6. **Chỉ có một nhãn trên toàn bản ghi:** miễn trừ thiếu `customer_id` vô tình bỏ qua khóa trùng hoặc sai tiền; cần kết quả theo từng rule.
7. **Lẫn lỗi quy trình và sự thật nghiệp vụ:** nguồn xác nhận chậm là lỗi SLA có thể đo, nhưng không chứng minh thanh toán không tồn tại.
8. **Không đo nhóm chưa kết luận:** báo 0% lỗi khi 40% bản ghi chưa có nguồn đối soát là diễn giải sai chất lượng.

## 10. Bài thực hành: quyết định và giải thích

Giả sử các chính sách sau đã được thống nhất:

- Bảng `orders_snapshot` có đúng một dòng cho mỗi `order_id`; khóa không được rỗng.
- Đơn không phải khách vãng lai phải có `customer_id`; khách vãng lai được phép thiếu trường này.
- `total_amount_minor` của **đơn hàng** không âm; đơn giá trị 0 chỉ được chấp nhận khi chính sách khuyến mại hoặc nghiệp vụ tương ứng được xác nhận.
- Đối soát `PAID` cần dữ liệu cổng thanh toán đã bao phủ cùng mốc trạng thái đơn và áp dụng cho cùng loại thanh toán.
- Nguồn phân loại khách có thời gian chờ tối đa 15 phút sau ingest.

Hãy phân loại từng tình huống, chỉ ra bằng chứng cần thu thập và hành động tiếp theo:

| Tình huống | Dữ kiện |
| --- | --- |
| 1 | `order_id` rỗng; mọi cột khác hợp lệ. |
| 2 | `customer_id` rỗng, `is_guest = true`; quy tắc khách vãng lai đang có hiệu lực. |
| 3 | `customer_id` rỗng, `is_guest = null`; đơn ingest 5 phút trước. |
| 4 | `customer_id` rỗng, `is_guest = null`; đơn ingest 40 phút trước và không có lần cập nhật làm giàu. |
| 5 | `total_amount_minor = -20000` trong bảng tổng tiền đơn hàng; không có giao ước cho phép âm. |
| 6 | `total_amount_minor = 0`, cờ khuyến mại 100% đang được kiểm tra từ hệ thống chiến dịch. |
| 7 | Đơn `PAID` nhưng hệ thống thanh toán chưa cập nhật watermark đủ đến thời điểm đơn. |
| 8 | Đơn `PAID`, nguồn thanh toán đã đầy đủ, cùng ngữ nghĩa và mốc thời gian, xác nhận chưa thu tiền; không thuộc hình thức thanh toán đặc biệt. |
| 9 | Hai dòng có cùng `order_id` trong snapshot; đối với log sự kiện, cùng mã này có thể xuất hiện nhiều lần. |

### Đáp án tham khảo

| Tình huống | Phân loại và lý do |
| --- | --- |
| 1 | **DATA_ERROR:** vi phạm khóa bắt buộc; cách ly/sửa nguồn. |
| 2 | **BUSINESS_EXCEPTION** đối với rule thiếu mã khách chung; có chính sách và bằng chứng xác định khách vãng lai. |
| 3 | **UNDETERMINED:** thiếu phân loại khách, vẫn trong hạn; hẹn recheck tại phút 15. |
| 4 | **DATA_ERROR về SLA làm giàu**; loại khách vẫn chưa xác định, cần giữ cả hai phát hiện. |
| 5 | **DATA_ERROR:** số âm trái ràng buộc của trường; không tự biến thành hoàn tiền. |
| 6 | **UNDETERMINED** đến khi có xác nhận chương trình; nếu khuyến mại hợp lệ thì thành ngoại lệ, nếu không thì kiểm tra lỗi giá trị 0 theo chính sách. |
| 7 | **UNDETERMINED về tính nhất quán thanh toán**; chưa thể kết luận thiếu capture, theo dõi watermark và thời hạn đối soát. |
| 8 | **DATA_ERROR về tính nhất quán/chính xác trạng thái** theo hợp đồng, với điều kiện nguồn và ngoại lệ đã được kiểm đủ. |
| 9 | **DATA_ERROR về uniqueness trong snapshot**, nhưng không áp nguyên rule cho event log nếu grain khác. |

**Bài tập lập trình:** Dựa vào Java/SQL phía trên, bổ sung `rule_id` và `rule_version`, viết ít nhất ba ca kiểm thử cho `is_guest = true/false/null`, một ca đúng biên 15 phút và một ca thiếu `ingested_at`. Sau đó mô tả cách tính tỷ lệ lỗi sao cho không coi `UNDETERMINED` là `PASS`. Cuối cùng, thử cho một bản ghi vừa có `order_id` rỗng vừa là khách vãng lai để kiểm tra thiết kế có lưu được **nhiều phát hiện độc lập** hay không.

## 11. Ghi nhớ

- **Lỗi dữ liệu:** có đủ bằng chứng về **vi phạm yêu cầu** trong ngữ cảnh đang xét.
- **Ngoại lệ nghiệp vụ hợp lệ:** có **chính sách cho phép và bằng chứng áp dụng**, không phải lý do xóa các cảnh báo khác.
- **Chưa xác định:** còn thiếu hoặc mâu thuẫn bằng chứng; cần **người phụ trách, hạn xử lý và cơ chế đánh giá lại**.
- Kiểm soát chất lượng đáng tin kết hợp **profiling, quy tắc, ngữ nghĩa, đối soát, SLA, xử lý lỗi và giám sát** trên SQL/Java; báo cáo cả những gì đã biết lẫn những gì chưa thể kết luận.
