# Chất lượng dữ liệu là gì và vì sao phải phù hợp mục đích sử dụng

**Chương:** Nền tảng  
**Module:** `DATA_QUALITY`

Một bộ dữ liệu có thể đúng kiểu dữ liệu, không lỗi cú pháp và vẫn dẫn đến quyết định sai. Ví dụ, đơn hàng được ghi nhận sau khi giao dịch phát sinh 10 phút có thể đủ tốt để tổng hợp doanh thu ngày hôm sau, nhưng quá chậm để phát hiện gian lận ngay lúc thanh toán. Vì vậy, câu hỏi cốt lõi của chất lượng dữ liệu không chỉ là **“Dữ liệu có lỗi không?”** mà còn là **“Dữ liệu có đủ tin cậy cho công việc cụ thể đang sử dụng nó không?”**

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chất lượng dữ liệu (*data quality*) dưới góc nhìn **phù hợp mục đích sử dụng** (*fitness for use*).
2. Phân biệt sáu chiều chất lượng: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
3. Chuyển yêu cầu nghiệp vụ thành quy tắc kiểm tra, chỉ số đo lường, ngưỡng chấp nhận và hành động khi vi phạm.
4. Đọc được ví dụ data profiling bằng SQL, kiểm tra bản ghi bằng Java và đề xuất cách xử lý dữ liệu lỗi trong pipeline.

## 1. Chất lượng dữ liệu là gì?

**Chất lượng dữ liệu** là mức độ dữ liệu đáp ứng những yêu cầu đã xác định để phục vụ một mục đích sử dụng. Yêu cầu đó có thể đến từ nghiệp vụ, người sử dụng dữ liệu, hệ thống xử lý, quy định hoặc cam kết vận hành. Một bộ dữ liệu chất lượng tốt giúp người dùng diễn giải đúng thực tế, tính toán đáng tin cậy và đưa ra quyết định đúng thời điểm.

Cần tách ba mức kiểm tra thường bị đánh đồng:

| Mức kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cú pháp và cấu trúc** | Bản ghi có đọc được, đúng schema và kiểu dữ liệu không? | `total_amount` là số; `ordered_at` là thời điểm hợp lệ. |
| **Ngữ nghĩa và quy tắc nghiệp vụ** | Giá trị có hợp lý, có tuân thủ quan hệ giữa các trường không? | Đơn đã thanh toán phải có thời điểm thanh toán; mã tiền tệ nằm trong danh mục được hỗ trợ. |
| **Phù hợp mục đích sử dụng** | Dữ liệu có đủ đúng, đủ đầy và đến kịp để hoàn thành tác vụ không? | Sự kiện thanh toán được đưa vào hệ thống chống gian lận trong vòng 2 phút. |

Kiểm tra định dạng chỉ chứng minh dữ liệu *có hình dạng mong đợi*. Nó không chứng minh một địa chỉ thực sự tồn tại, số tiền khớp với giao dịch gốc hay bản ghi đến đúng lúc người dùng cần.

Chất lượng cũng không phải thuộc tính “đạt/không đạt” chung cho mọi tình huống. Một bộ dữ liệu cần được đánh giá **theo trường dữ liệu, quy tắc nghiệp vụ, phạm vi bản ghi, khoảng thời gian và nhu cầu của từng nhóm sử dụng**.

## 2. Vì sao “phù hợp mục đích sử dụng” quyết định thế nào là đủ tốt?

Giả sử một nền tảng thương mại điện tử ghi nhận đơn hàng gồm `order_id`, `customer_id`, `total_amount`, `currency`, `status`, `ordered_at`, `ingested_at`. Cùng một bảng đơn hàng có thể phục vụ ba tác vụ:

| Mục đích | Điều quan trọng nhất | Ví dụ yêu cầu minh họa |
| --- | --- | --- |
| **Báo cáo doanh thu ngày** | Không thiếu, không đếm trùng các giao dịch được ghi nhận; quy đổi tiền tệ nhất quán. | Hoàn tất đối soát trước thời điểm chốt báo cáo ngày tiếp theo. |
| **Phát hiện gian lận khi thanh toán** | Sự kiện đến gần thời gian thực, nhận diện đúng đơn hàng và số tiền. | Ít nhất 99% sự kiện phải đến trong 2 phút. |
| **Chăm sóc khách hàng** | Gắn đúng đơn hàng với khách hàng và trạng thái xử lý mới nhất. | Đơn hiển thị phải thuộc đúng khách hàng và trạng thái không mâu thuẫn với hệ thống nguồn. |

Các thời hạn và tỷ lệ trên là **ví dụ thiết kế**, không phải chuẩn chung cho mọi doanh nghiệp. Ngưỡng thực tế phải được thống nhất theo rủi ro, chi phí sai sót, nhu cầu người dùng và khả năng của hệ thống.

Một sự kiện đặt hàng phát sinh lúc **09:00** nhưng chỉ được nạp vào hệ thống lúc **09:10** minh họa rõ tính phụ thuộc ngữ cảnh:

- Nếu dùng để lập báo cáo sau khi đã đối soát vào ngày hôm sau, độ trễ 10 phút có thể chấp nhận được.
- Nếu dùng để chặn giao dịch đáng ngờ trong 2 phút, chính sự kiện ấy **không đáp ứng yêu cầu kịp thời**.
- Nếu `order_id` bị gắn nhầm với khách hàng khác, độ trễ thấp vẫn không cứu được chất lượng của kết quả chăm sóc khách hàng.

Do đó, không nên đặt một điểm chất lượng tổng hợp rồi kết luận dữ liệu tốt cho mọi nhu cầu. Những lỗi nghiêm trọng ở trường quan trọng có thể bị che khuất bởi điểm trung bình cao.

### Từ mục đích đến tiêu chí có thể kiểm chứng

Quy trình thực hành nên đi theo chiều từ quyết định nghiệp vụ đến phép đo:

```mermaid
flowchart LR
    A[Quyết định / tác vụ cần hỗ trợ] --> B[Đối tượng và trường dữ liệu quan trọng]
    B --> C[Chiều chất lượng và quy tắc]
    C --> D[Chỉ số, ngưỡng, thời điểm đo]
    D --> E[Hành động khi vi phạm]
    E --> F[Theo dõi và cải tiến]
```

Ví dụ: “Không gửi lại yêu cầu thu tiền cho đơn đã thanh toán” dẫn đến yêu cầu xác định đúng `order_id`, trạng thái thanh toán nhất quán, không có bản ghi thanh toán trùng và dữ liệu trạng thái đủ mới. Đây là yêu cầu chất lượng có thể kiểm tra được, thay vì lời mô tả chung chung “dữ liệu phải sạch”.

## 3. Sáu chiều chất lượng dữ liệu cốt lõi

| Chiều | Ý nghĩa | Ví dụ quy tắc | Ví dụ chỉ số |
| --- | --- | --- | --- |
| **Đầy đủ (completeness)** | Có đủ dữ liệu bắt buộc trong phạm vi sử dụng. | Đơn đã thanh toán phải có `order_id`, `total_amount`; thông tin không áp dụng được loại khỏi mẫu số nếu đã quy định. | Tỷ lệ bản ghi có `order_id` hợp lệ về mặt hiện diện. |
| **Hợp lệ (validity)** | Giá trị tuân thủ miền giá trị, định dạng và quy tắc được định nghĩa. | `currency` nằm trong danh mục hỗ trợ; `total_amount >= 0` đối với đơn bán thông thường. | Tỷ lệ bản ghi thỏa tập quy tắc hợp lệ. |
| **Chính xác (accuracy)** | Dữ liệu phản ánh đúng sự thật hoặc nguồn tham chiếu có thẩm quyền. | Số tiền thanh toán khớp với dữ liệu đã xác nhận từ cổng thanh toán/sổ cái. | Tỷ lệ giao dịch khớp đối soát trong sai số cho phép. |
| **Nhất quán (consistency)** | Các biểu diễn của cùng sự thật không mâu thuẫn trong/between các hệ thống. | `status = 'PAID'` phải phù hợp với trạng thái giao dịch thanh toán được xác nhận. | Tỷ lệ bản ghi không mâu thuẫn giữa các nguồn. |
| **Duy nhất (uniqueness)** | Một thực thể hoặc sự kiện không bị ghi nhận trùng ngoài ý muốn. | Với bảng mỗi dòng là một đơn, `order_id` không trùng; với bảng dòng hàng phải dùng khóa `(order_id, line_id)`. | Tỷ lệ dòng trùng vượt quá bản ghi đầu tiên của từng khóa. |
| **Kịp thời (timeliness)** | Dữ liệu có mặt và được cập nhật đúng hạn so với tác vụ. | Dòng sự kiện đến hệ thống kiểm tra gian lận trong 2 phút kể từ `ordered_at`. | Tỷ lệ sự kiện đến trong SLA; độ trễ p95/p99. |

### Phân biệt những chiều dễ nhầm

**Hợp lệ không đồng nghĩa chính xác.** `total_amount = 500000` là số dương và có thể hoàn toàn hợp lệ, nhưng nếu người mua chỉ thanh toán `50000` thì dữ liệu vẫn sai. Muốn đánh giá độ chính xác thường phải có nguồn đối chiếu đáng tin cậy, chẳng hạn dữ liệu giao dịch gốc đã xác nhận. Nếu không có nguồn tham chiếu, hãy ghi rõ “chưa đánh giá được accuracy” thay vì tuyên bố “chính xác 100%”.

**Đầy đủ không đồng nghĩa với điền mọi ô.** `paid_at` được phép rỗng khi đơn chưa thanh toán, nhưng bắt buộc có khi đơn đã thanh toán. Quy tắc về giá trị thiếu phải xét điều kiện nghiệp vụ; một số giá trị `NULL` là đúng thiết kế. Đồng thời phân biệt giá trị rỗng, chuỗi trắng, mã giả như `UNKNOWN` và trường không áp dụng.

**Nhất quán không đồng nghĩa duy nhất.** Hai bản ghi trùng `order_id` nhưng có `status` khác nhau gây vấn đề cả duy nhất lẫn nhất quán. Việc loại trùng chỉ giải quyết một phần; vẫn cần xác định trạng thái nào là đúng dựa trên nguồn và thời gian cập nhật.

**Kịp thời không chỉ là dữ liệu “mới”.** Cần xác định hai thời điểm để đo: thời điểm sự kiện phát sinh, thời điểm nguồn cập nhật, thời điểm nạp, hay thời điểm sẵn sàng cho người sử dụng. Các loại độ trễ khác nhau có thể cho kết luận khác nhau; múi giờ và đồng hồ hệ thống phải được chuẩn hóa.

## 4. Đo chất lượng: đơn vị đo, mẫu số và ngưỡng

Đánh giá chất lượng có thể diễn ra ở cấp **ô dữ liệu**, **bản ghi**, **tập dữ liệu** và **pipeline**. Một chỉ số chỉ có ý nghĩa khi công bố rõ phạm vi, điều kiện và công thức.

Ví dụ với 10.000 đơn hàng được chọn vào kỳ đo:

- Có 100 dòng không có `order_id` theo quy tắc bắt buộc: **tỷ lệ đầy đủ của `order_id` = (10.000 − 100) / 10.000 = 99%**.
- Có 30 dòng trùng vượt quá dòng đầu tiên theo khóa đơn hàng: **tỷ lệ dòng trùng = 30 / 10.000 = 0,3%**.
- Có 200 sự kiện đến muộn hơn ngưỡng 2 phút hoặc có thời điểm không hợp lệ theo quy ước đo: **tỷ lệ kịp thời = (10.000 − 200) / 10.000 = 98%**.

Ba tỷ lệ này mô tả **ba vấn đề khác nhau**. Không thể cộng số dòng lỗi để suy ra tổng số dòng bị lỗi nếu chưa biết một dòng có vi phạm nhiều quy tắc hay không.

Một đặc tả chỉ số tốt cần nêu đủ:

| Thành phần | Ví dụ |
| --- | --- |
| **Đối tượng, mẫu số** | Các đơn hàng mới thuộc phạm vi kiểm tra trong một cửa sổ 15 phút, bao gồm bản ghi lỗi. |
| **Cách xác định đạt** | `order_id` khác `NULL` và khác chuỗi chỉ chứa khoảng trắng. |
| **Phương pháp đo** | Số dòng đạt / tổng số dòng thuộc phạm vi × 100%. |
| **Ngưỡng và mức độ ưu tiên** | 100% đối với khóa đơn hàng của luồng thu tiền; ngưỡng phải do bên sử dụng duyệt. |
| **Thời điểm và chủ sở hữu** | Đo sau khi nạp vào staging; nhóm quản lý pipeline chịu trách nhiệm cảnh báo. |
| **Cách xử lý khi không đạt** | Cách ly dòng thiếu khóa, ngăn ghi vào bảng phục vụ thu tiền, mở cảnh báo điều tra. |

**Không có ngưỡng phổ quát** như “98% là dữ liệu tốt”. Với một quy trình thanh toán, 0,1% bản ghi sai số tiền có thể là không chấp nhận được; với báo cáo xu hướng không trọng yếu, một phần dữ liệu thiếu nhưng đã được công bố có thể vẫn dùng được. Các chỉ số phải dẫn đến quyết định cụ thể: tiếp tục, tiếp tục có cảnh báo, cách ly một phần hay tạm dừng xuất bản.

## 5. Ví dụ data profiling và đặt quy tắc bằng SQL

Giả sử bảng `staging_orders` ở PostgreSQL có các cột:

```text
order_id TEXT
customer_id TEXT
total_amount NUMERIC(12,2)
currency TEXT
status TEXT
ordered_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
```

Đầu tiên, dùng **data profiling** để đo tình trạng hiện tại. Ví dụ dưới đây đánh giá tính hiện diện của khóa, hợp lệ của số tiền/mã tiền tệ, tỷ lệ đến đúng hạn theo ngưỡng **2 phút của luồng chống gian lận**, và số dòng trùng theo `order_id`:

```sql
WITH profile AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE order_id IS NULL OR BTRIM(order_id) = ''
        ) AS missing_id_rows,
        COUNT(*) FILTER (
            WHERE total_amount IS NULL
               OR total_amount < 0
               OR currency IS NULL
               OR currency NOT IN ('VND', 'USD')
        ) AS invalid_value_rows,
        COUNT(*) FILTER (
            WHERE ordered_at IS NULL
               OR ingested_at IS NULL
               OR ingested_at < ordered_at
               OR ingested_at > ordered_at + INTERVAL '2 minutes'
        ) AS late_or_bad_time_rows
    FROM staging_orders
), duplicates AS (
    SELECT COALESCE(SUM(group_count - 1), 0) AS extra_duplicate_rows
    FROM (
        SELECT COUNT(*) AS group_count
        FROM staging_orders
        WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
        GROUP BY order_id
        HAVING COUNT(*) > 1
    ) groups_with_duplicates
)
SELECT
    p.total_rows,
    p.missing_id_rows,
    p.invalid_value_rows,
    p.late_or_bad_time_rows,
    d.extra_duplicate_rows,
    ROUND(100.0 * (p.total_rows - p.missing_id_rows)
          / NULLIF(p.total_rows, 0), 2) AS order_id_completeness_pct,
    ROUND(100.0 * (p.total_rows - p.late_or_bad_time_rows)
          / NULLIF(p.total_rows, 0), 2) AS timeliness_pct
FROM profile p
CROSS JOIN duplicates d;
```

**Cách đọc và giới hạn của kết quả:**

- `missing_id_rows` giúp xác định vấn đề đầy đủ; `invalid_value_rows` đo một **tập quy tắc hợp lệ đã chọn**, chưa bao phủ toàn bộ logic nghiệp vụ.
- `extra_duplicate_rows` đếm số dòng dư sau khi giữ một dòng trong mỗi nhóm khóa giống nhau. Khóa cần được chọn theo mô hình dữ liệu; các dòng `order_id` rỗng được tính ở kiểm tra đầy đủ thay vì coi là trùng nhau.
- `timeliness_pct` coi thời điểm thiếu, thứ tự thời gian bất thường và độ trễ trên 2 phút là không đạt. Giá trị `NULL` khi không có bản ghi (`total_rows = 0`) có nghĩa **không đủ dữ liệu để tính**, không phải đạt 100%.
- SQL này **chưa xác nhận accuracy**: phải đối chiếu `total_amount`, trạng thái thanh toán với hệ thống nguồn có thẩm quyền. Quy tắc số tiền không âm cũng cần sửa nếu hệ thống biểu diễn hoàn tiền bằng số âm.

Data profiling thường đi trước việc đặt ngưỡng: đo tỷ lệ `NULL`, các giá trị xuất hiện nhiều nhất, phân bố số tiền, tuổi bản ghi và tỷ lệ trùng theo từng nguồn/khung giờ. Sau đó mới xác định mức mong đợi theo nhu cầu nghiệp vụ và theo dõi sự thay đổi theo thời gian. Một tỷ lệ bất thường đột ngột, kể cả khi chưa vượt ngưỡng cứng, vẫn có thể là tín hiệu pipeline hoặc nguồn dữ liệu đang gặp sự cố.

## 6. Kiểm tra bản ghi trong Java và xử lý dữ liệu lỗi

Ở bước nạp hoặc xử lý sự kiện, Java có thể áp dụng cùng quy tắc đã định nghĩa. Ví dụ đơn giản dưới đây trả về **danh sách mã lỗi** để biết vì sao một bản ghi cần được xem xét:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record Order(String orderId, BigDecimal totalAmount,
             Instant orderedAt, Instant ingestedAt) {}

class OrderQualityRules {
    static List<String> checkFraudStream(Order order) {
        List<String> errors = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("MISSING_ORDER_ID");
        }
        if (order.totalAmount() == null
                || order.totalAmount().signum() < 0) {
            errors.add("INVALID_TOTAL_AMOUNT");
        }
        if (order.orderedAt() == null || order.ingestedAt() == null) {
            errors.add("MISSING_TIMESTAMP");
        } else {
            Duration delay = Duration.between(
                    order.orderedAt(), order.ingestedAt());
            if (delay.isNegative() || delay.compareTo(Duration.ofMinutes(2)) > 0) {
                errors.add("TIMELINESS_VIOLATION");
            }
        }
        return errors;
    }
}
```

Đây là kiểm tra **trên một bản ghi**. Để phát hiện đơn trùng cần trạng thái chung như khóa duy nhất ở cơ sở dữ liệu hoặc bộ lưu khóa đã xử lý; để kiểm tra chính xác cần so với chứng từ/giao dịch nguồn. Đừng suy ra đủ sáu chiều chất lượng chỉ từ một hàm `validate`.

Khi bản ghi vi phạm, cách xử lý phụ thuộc vào mục đích:

1. **Phân loại:** đánh dấu mã quy tắc, mức độ nghiêm trọng, nguồn và thời điểm phát hiện; lưu bản ghi gốc để truy vết.
2. **Quyết định xử lý:** chặn dòng nguy hiểm, đưa vào vùng cách ly (*quarantine*), yêu cầu nguồn sửa, hoặc cho đi tiếp có cờ cảnh báo nếu đã được nghiệp vụ chấp nhận.
3. **Khắc phục và nạp lại:** điều tra nguyên nhân, sửa ở nguồn khi có thể, kiểm tra lại và xử lý bù (*reprocess/backfill*) mà không tạo thêm bản ghi trùng.
4. **Giám sát:** lưu số dòng đã nhận/đạt/lỗi, tỷ lệ theo quy tắc, độ trễ theo thời gian, nguồn phát sinh và phiên bản quy tắc; cảnh báo khi vượt ngưỡng hoặc biến động bất thường.

Không nên tự động thay giá trị lỗi bằng `0`, xóa im lặng bản ghi hỏng hoặc gán một trạng thái mặc định để “làm đẹp” chỉ số: những cách đó có thể che giấu lỗi và làm sai quyết định. Chất lượng dữ liệu phải được quản lý xuyên suốt pipeline, từ đầu vào cho đến tập dữ liệu mà người dùng thực sự truy vấn.

## 7. Bài tập tình huống

Trong cửa sổ kiểm tra có **1.000 đơn hàng**. Kết quả profiling cho thấy:

- 12 dòng thiếu `order_id` theo quy tắc bắt buộc.
- 8 dòng dư do trùng khóa đơn hàng, đã loại các dòng thiếu khóa khỏi phép kiểm tra trùng.
- 90 dòng có thời điểm nạp muộn hơn 2 phút hoặc timestamp không hợp lệ.

**Câu hỏi:**

1. Tính tỷ lệ đầy đủ của `order_id`, tỷ lệ dòng trùng và tỷ lệ kịp thời cho luồng chống gian lận.
2. Có thể kết luận có đúng `12 + 8 + 90 = 110` dòng lỗi khác nhau không? Vì sao?
3. Nếu cùng tập dữ liệu dùng cho báo cáo doanh thu ngày hôm sau, có thể tự động coi 90 dòng “trễ” là không đạt không?

**Gợi ý đáp án:**

1. Đầy đủ `order_id` = `(1.000 − 12) / 1.000 = 98,8%`; tỷ lệ dòng trùng = `8 / 1.000 = 0,8%`; kịp thời = `(1.000 − 90) / 1.000 = 91%` theo quy tắc 2 phút.
2. **Không.** Một dòng có thể vừa trùng khóa vừa đến trễ; chưa có thông tin về phần giao giữa các nhóm lỗi nên không thể tính số dòng lỗi phân biệt bằng cách cộng.
3. **Không.** Báo cáo doanh thu cần thời hạn chốt số liệu riêng, các quy tắc về giao dịch hợp lệ và đối soát. Ngưỡng 2 phút vốn được đặt cho tác vụ chống gian lận, không tự động chuyển sang trường hợp sử dụng khác.

## Ghi nhớ

- Chất lượng dữ liệu là **đủ tin cậy cho một mục đích xác định**, không chỉ đúng định dạng.
- Sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** soi vào các kiểu lỗi khác nhau; một phép kiểm tra không chứng minh được tất cả.
- Mỗi quy tắc cần có **đối tượng, mẫu số, cách đo, ngưỡng, người chịu trách nhiệm và hành động khi vi phạm**.
- SQL hỗ trợ profiling và đo chỉ số; Java hỗ trợ kiểm tra trong luồng xử lý; đối soát với nguồn đáng tin cậy cần thiết khi kết luận về độ chính xác.
- Theo dõi chất lượng và xử lý bản ghi lỗi phải gắn với quyết định nghiệp vụ, độ trễ pipeline và khả năng truy vết, sửa chữa dữ liệu.
