# Phân biệt chất lượng dữ liệu, ngữ nghĩa dữ liệu và hợp đồng dữ liệu

> **Chương:** Nền tảng  
> **Module:** DATA_QUALITY  
> **Trọng tâm:** Phân biệt ba lớp vấn đề thường bị gộp làm một: dữ liệu có đáng tin khi sử dụng, dữ liệu có mang đúng ý nghĩa kinh doanh, và bên cung cấp/bên sử dụng đã cam kết điều gì về dữ liệu.

## 1. Vì sao cần phân biệt ba khái niệm?

Một cột tên `total_amount` chứa toàn số nguyên dương, không có `NULL`, không trùng khóa và được cập nhật đúng giờ. Về hình thức, bảng có vẻ hoàn hảo. Nhưng nếu đội bán hàng hiểu đó là **tiền khách phải trả sau giảm giá** còn đội tài chính hiểu là **tổng giá trị hàng trước giảm giá**, hai báo cáo vẫn có thể lệch nhau dù không có lỗi định dạng nào.

Một trường hợp khác: bên tạo dữ liệu đổi tên `total_amount` thành `order_amount` mà không thông báo. Ý nghĩa nghiệp vụ và giá trị có thể hoàn toàn giữ nguyên, song ứng dụng nhận dữ liệu có thể ngừng hoạt động vì giao diện dữ liệu đã thay đổi.

Để xử lý đúng nguyên nhân, cần tách ba câu hỏi:

| Khái niệm | Câu hỏi cốt lõi | Kết quả cần đạt |
| --- | --- | --- |
| **Chất lượng dữ liệu** (*data quality*) | Dữ liệu thực tế có đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời **cho mục đích sử dụng** không? | Chỉ số, quy tắc kiểm tra, bản ghi lỗi, cảnh báo và bằng chứng khắc phục. |
| **Ngữ nghĩa dữ liệu** (*data semantics*) | Mỗi trường, bản ghi và chỉ số **có nghĩa gì** trong nghiệp vụ? | Định nghĩa thống nhất về đơn vị đo, thời điểm, phạm vi, trạng thái, mức độ chi tiết và cách tính. |
| **Hợp đồng dữ liệu** (*data contract*) | Bên sản xuất và bên tiêu thụ **thống nhất điều gì** về cấu trúc, ý nghĩa, chất lượng, nhịp cung cấp và thay đổi? | Đặc tả có chủ sở hữu, có phiên bản và cơ chế kiểm chứng khi xuất bản/tiếp nhận dữ liệu. |

Ba lớp **liên quan chặt chẽ nhưng không đồng nhất**. Ngữ nghĩa giúp xác định thế nào là một giá trị đúng; hợp đồng ghi nhận những kỳ vọng mà các bên thống nhất; kiểm soát chất lượng đo lường dữ liệu vận hành có đáp ứng các kỳ vọng đó hay không. Một quy tắc có thể vừa là kiểm tra chất lượng, vừa là điều khoản trong hợp đồng, nhưng hai khái niệm vẫn có vai trò khác nhau.

## 2. Tình huống xuyên suốt: dữ liệu đơn hàng

Giả sử hệ thống thương mại điện tử đưa dữ liệu vào bảng staging `stg_orders_snapshot`. Mỗi lần đồng bộ, hệ thống gửi **trạng thái mới nhất của mỗi đơn hàng**; bảng staging có thể chứa lỗi trước khi được chuẩn hóa vào bảng phân tích `orders_snapshot`.

| Trường | Kiểu kỳ vọng | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| `order_id` | Chuỗi | Mã đơn hàng, duy nhất trong phạm vi nguồn đơn hàng đang xét. |
| `customer_id` | Chuỗi, có điều kiện được rỗng | Mã khách hàng; có thể rỗng nếu `is_guest = true`. |
| `is_guest` | Boolean | Đơn được tạo theo luồng mua hàng không cần tài khoản. |
| `status` | Chuỗi | Trạng thái hiện tại: `CREATED`, `PAID`, `CANCELED`. |
| `total_amount_minor` | Số nguyên 64 bit | Tổng tiền sau chiết khấu, **gồm thuế, không gồm phí vận chuyển**, tính bằng đơn vị tiền nhỏ nhất của đồng tiền tương ứng. |
| `currency_code` | Chuỗi | Mã tiền tệ, chẳng hạn `VND` hoặc `USD`. |
| `updated_at` | Timestamp có múi giờ | Thời điểm bản ghi được cập nhật ở hệ thống nguồn. |
| `ingested_at` | Timestamp có múi giờ | Thời điểm bản ghi được hệ thống nhận dữ liệu ghi nhận. |

**Hạt dữ liệu (grain)** là “một dòng đại diện cho trạng thái hiện tại của một `order_id`”, không phải “một dòng cho mỗi lần thay đổi trạng thái”. Quy tắc duy nhất theo `order_id` chỉ đúng sau khi ta xác nhận grain này. Nếu nguồn là nhật ký sự kiện, cùng `order_id` xuất hiện nhiều lần có thể hoàn toàn hợp lệ và cần khóa sự kiện khác.

Giả định trong ví dụ: một số đơn có giá trị 0 do khuyến mại 100%, vì vậy điều kiện hợp lệ về số tiền là **không âm**, không phải “bắt buộc lớn hơn 0”. Chỉ được thay giả định này khi có quyết định nghiệp vụ tương ứng.

### Cùng một trường qua ba góc nhìn

Đối với `total_amount_minor`:

- **Ngữ nghĩa:** Là tổng tiền sau chiết khấu, gồm thuế, không gồm vận chuyển; `VND` biểu diễn theo đồng, `USD` theo xu. Không cộng trực tiếp các đồng tiền khác nhau.
- **Hợp đồng:** Trường bắt buộc, kiểu `int64`, không âm; mã tiền tệ bắt buộc; khi thay đổi định nghĩa về thuế hay phí vận chuyển phải đánh giá tác động và quản lý phiên bản.
- **Chất lượng:** Theo dõi tỷ lệ `NULL`, giá trị âm, sai mã tiền tệ, bất thường theo phân phối và độ khớp với hệ thống tham chiếu sau khi quy đổi cùng cách tính.

Ví dụ, `50000` với `currency_code = 'VND'` có thể đúng về kiểu dữ liệu và ràng buộc không âm. Nếu nơi tạo thực chất ghi số tiền **trước** giảm giá, vấn đề chính là sai ngữ nghĩa; khi định nghĩa được ghi trong hợp đồng, đây đồng thời là vi phạm hợp đồng và tạo ra dữ liệu không chính xác theo mục đích dùng.

## 3. Chất lượng dữ liệu: đo trạng thái thực tế

Kiểm tra chỉ kiểu dữ liệu và `NOT NULL` chưa đủ. Chất lượng gắn với **mục đích sử dụng (fitness for use)** và cần được mô tả bằng các chiều đo, quy tắc có thể chạy, mẫu số thích hợp, ngưỡng và người chịu trách nhiệm.

| Chiều chất lượng | Câu hỏi kiểm tra | Ví dụ đối với đơn hàng |
| --- | --- | --- |
| **Đầy đủ** (*completeness*) | Bản ghi/trường bắt buộc có bị thiếu? | `order_id` không rỗng; `customer_id` bắt buộc ở đơn `is_guest = false`. |
| **Hợp lệ** (*validity*) | Giá trị có thuộc miền và tuân quy tắc? | `status` thuộc tập cho phép; `total_amount_minor >= 0`; mã tiền tệ đúng chuẩn đã chốt. |
| **Chính xác** (*accuracy*) | Giá trị có phản ánh thực tế hoặc nguồn chuẩn? | Đối soát số tiền, trạng thái thanh toán với nguồn đáng tin; không thể kết luận chỉ từ biểu thức chính quy. |
| **Nhất quán** (*consistency*) | Các trường, bảng, hệ thống có phù hợp logic chung? | Đơn đăng ký có `customer_id`; đơn `PAID` ở bảng đơn phù hợp bảng thanh toán theo chính sách chốt dữ liệu. |
| **Duy nhất** (*uniqueness*) | Có bản ghi lặp ngoài grain dự kiến? | Một `order_id` chỉ có một bản ghi trong snapshot đã chuẩn hóa. |
| **Kịp thời** (*timeliness/freshness*) | Dữ liệu có đến đủ sớm cho công việc? | Độ trễ `ingested_at - updated_at` và tuổi dữ liệu gần nhất so với cam kết cấp dữ liệu. |

### Định nghĩa chỉ số để không tự đánh lừa mình

Một số chỉ số minh họa có thể đưa vào bảng đo:

| Chỉ số | Cách tính | Diễn giải |
| --- | --- | --- |
| Tỷ lệ đầy đủ `order_id` | Số dòng có `order_id` / tổng số dòng | Bỏ qua toàn bộ dòng sẽ làm mẫu số sai; bảng rỗng phải được xử lý riêng. |
| Tỷ lệ `customer_id` hợp lệ | Số đơn **không phải khách vãng lai** có `customer_id` / số đơn không phải khách vãng lai | Không bắt các đơn khách vãng lai phải có mã khách hàng. |
| Tỷ lệ khóa trùng | Số dòng **dư** so với một dòng/khóa / số dòng có khóa | Cần chốt trước grain và phạm vi của khóa. |
| Tỷ lệ trạng thái sai | Số dòng có `status` không thuộc tập cho phép hoặc rỗng / tổng số dòng | Tập trạng thái phải được quản trị cùng phiên bản nghiệp vụ. |
| Tỷ lệ đến muộn | Số dòng có độ trễ nhận dữ liệu vượt ngưỡng / số dòng có đủ hai mốc thời gian | Không thể kiểm được nếu timestamp thiếu hoặc đồng hồ nguồn sai. |
| Độ mới của luồng | Thời điểm đo trừ `MAX(ingested_at)` | Cần đối chiếu lịch chạy và việc có phát sinh đơn mới; đừng dùng duy nhất để kết luận mất dữ liệu. |

Với mọi tỷ lệ, cần lưu **số lỗi, mẫu số, thời gian đo, phạm vi dữ liệu, tên quy tắc và phiên bản quy tắc**. Ví dụ `2/10` và `2/10.000.000` là hai mức ảnh hưởng khác nhau, dù đều có hai dòng lỗi. Mục tiêu như “không trùng khóa” hoặc “độ trễ không quá 30 phút” phải được thống nhất theo nhu cầu sử dụng; các ngưỡng trong bài là ví dụ, không phải giá trị mặc định cho mọi dự án.

### Profiling và kiểm tra bằng SQL

Đoạn SQL sau sử dụng cú pháp **PostgreSQL**, chạy trên staging trước khi loại bỏ bản ghi lỗi. Các giá trị thời gian giả định dùng `timestamptz` và đã chuẩn hóa múi giờ.

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE order_id IS NULL OR TRIM(order_id) = '')
        AS missing_order_id,
    COUNT(*) FILTER (
        WHERE status IS NULL
           OR status NOT IN ('CREATED', 'PAID', 'CANCELED')
    ) AS invalid_status,
    COUNT(*) FILTER (
        WHERE total_amount_minor IS NULL OR total_amount_minor < 0
    ) AS invalid_amount,
    COUNT(*) FILTER (
        WHERE is_guest IS NULL
           OR (is_guest = FALSE AND customer_id IS NULL)
    ) AS invalid_customer_policy,
    COUNT(*) FILTER (
        WHERE updated_at IS NULL
           OR ingested_at IS NULL
           OR updated_at > ingested_at + INTERVAL '2 minutes'
    ) AS invalid_timestamps,
    COUNT(*) FILTER (
        WHERE updated_at IS NOT NULL AND ingested_at IS NOT NULL
          AND ingested_at - updated_at > INTERVAL '10 minutes'
    ) AS late_rows,
    MAX(ingested_at) AS latest_ingested_at
FROM stg_orders_snapshot;
```

Hai phút dung sai ở phép so thời gian phía trên chỉ là giả định nhằm giảm báo động giả do lệch đồng hồ; phải được đồng thuận. Trường hợp `customer_id = ''` cũng cần chuẩn hóa thành rỗng theo hợp đồng trước khi kiểm tra, nếu nguồn có dùng chuỗi rỗng thay cho `NULL`.

Kiểm tra số dòng thừa theo `order_id` và xem khóa có bị lặp:

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM stg_orders_snapshot
WHERE order_id IS NOT NULL AND TRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

Chỉ nên tính trùng sau khi xác nhận bảng là **snapshot** và không phải tập sự kiện. Nếu staging chứa các lần xuất bản lại cùng một đơn, cần có chính sách `upsert` hoặc chọn phiên bản mới nhất theo `updated_at` với quy tắc xử lý hòa rõ ràng, rồi kiểm tính duy nhất ở bảng đích.

Tính tỷ lệ không hợp lệ và độ mới của luồng:

```sql
SELECT
    COUNT(*) AS total_rows,
    ROUND(
        COUNT(*) FILTER (
            WHERE status IS NULL
               OR status NOT IN ('CREATED', 'PAID', 'CANCELED')
        )::numeric / NULLIF(COUNT(*), 0), 4
    ) AS invalid_status_rate,
    NOW() - MAX(ingested_at) AS feed_age
FROM stg_orders_snapshot;
```

Nếu bảng rỗng, tỷ lệ trả `NULL` thay vì kết luận 0% lỗi; pipeline phải kiểm riêng trường hợp không nhận dữ liệu. Ngoài `feed_age`, giám sát số dòng theo mỗi đợt, watermark nguồn, độ trễ từng phân vị (ví dụ P95), lịch chạy và lần chạy thành công gần nhất để tránh bỏ sót tình trạng dữ liệu không được chuyển.

**Giới hạn của SQL nội bộ:** Một cột `total_amount_minor` có giá trị dương và phân phối ổn định vẫn có thể sai vì mã giảm giá tính nhầm. Muốn kiểm tra **accuracy**, cần đối soát với chứng từ/hệ thống chuẩn hoặc một quy trình xác nhận độc lập, sau khi làm rõ thời điểm, trạng thái, tiền tệ, hoàn tiền và các thành phần được tính vào tổng.

### Kiểm tra ở bước nhận dữ liệu bằng Java

Ví dụ Java 17 dưới đây minh họa validate **một bản ghi**; kết quả lỗi có thể được ghi vào bảng cách ly thay vì để dữ liệu sai đi thẳng vào báo cáo.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record OrderRow(
    String orderId, String customerId, Boolean isGuest, String status,
    Long totalAmountMinor, String currencyCode,
    Instant updatedAt, Instant ingestedAt
) {}

public class OrderQualityValidator {
    private static final Set<String> STATUSES =
        Set.of("CREATED", "PAID", "CANCELED");
    private static final Set<String> CURRENCIES = Set.of("VND", "USD");

    public static List<String> validate(OrderRow row) {
        List<String> errors = new ArrayList<>();
        if (row.orderId() == null || row.orderId().isBlank()) {
            errors.add("order_id_required");
        }
        if (row.isGuest() == null) {
            errors.add("is_guest_required");
        } else if (!row.isGuest() &&
                   (row.customerId() == null || row.customerId().isBlank())) {
            errors.add("registered_customer_id_required");
        }
        if (row.status() == null || !STATUSES.contains(row.status())) {
            errors.add("invalid_status");
        }
        if (row.totalAmountMinor() == null || row.totalAmountMinor() < 0) {
            errors.add("invalid_total_amount");
        }
        if (row.currencyCode() == null ||
            !CURRENCIES.contains(row.currencyCode())) {
            errors.add("unsupported_currency");
        }
        if (row.updatedAt() == null || row.ingestedAt() == null) {
            errors.add("missing_timestamps");
        } else if (row.updatedAt().isAfter(
                row.ingestedAt().plus(Duration.ofMinutes(2)))) {
            errors.add("source_timestamp_ahead_of_ingestion");
        }
        return errors;
    }
}
```

Danh sách `CURRENCIES` chỉ là phạm vi hỗ trợ giả định, phải lấy từ hợp đồng và cấu hình thực tế. Kiểm tra Java một bản ghi **không** phát hiện được khóa trùng trên toàn tập, thiếu đơn hàng hoàn toàn, doanh thu sai so với hệ thống chuẩn hoặc vi phạm SLA toàn pipeline; cần thêm kiểm tra tập dữ liệu và giám sát lịch chạy.

## 4. Ngữ nghĩa dữ liệu: thống nhất cách hiểu trước khi kiểm tra

Ngữ nghĩa không chỉ là mô tả tên trường. Cần xác định được các lớp sau:

1. **Thực thể và grain:** Một hàng là đơn, dòng hàng, sự kiện thanh toán hay trạng thái hiện tại? Một `order_id` xuất hiện nhiều lần là lỗi hay bình thường?
2. **Định nghĩa chỉ số:** `gross_sales`, `net_sales`, doanh thu ghi nhận và giá trị đơn hàng khác nhau về chiết khấu, thuế, phí vận chuyển, hoàn tiền, kỳ kế toán và điều kiện trạng thái.
3. **Đơn vị và chuẩn hóa:** Tiền ở đơn vị nhỏ nhất hay đơn vị tiền tệ chính; tỷ lệ lưu `0.15` hay `15`; timestamp lưu UTC hay giờ địa phương.
4. **Phạm vi và thời điểm:** “Đơn thanh toán trong ngày” dựa trên ngày tạo, thời điểm thanh toán hay thời điểm ingest? Một sự kiện đến muộn có được cập nhật báo cáo của ngày cũ?
5. **Mã nghiệp vụ và trạng thái:** `PAID` có nghĩa đã được ngân hàng chấp thuận (*authorized*) hay tiền đã được thu (*captured*)? `CANCELED` có bao gồm đơn đã hoàn tiền không?
6. **Nguồn sự thật và xử lý xung đột:** Khi đơn hàng, cổng thanh toán và sổ cái lệch nhau, nguồn nào được ưu tiên cho từng chỉ số và theo thời điểm nào?

### Ví dụ: cùng dữ liệu, khác cách tính

Giả sử đơn A có giá niêm yết 1.000.000 VND, giảm giá 100.000 VND, thuế đã nằm trong số tiền sau giảm giá và phí vận chuyển 30.000 VND:

| Thuật ngữ | Giá trị minh họa | Điều kiện diễn giải |
| --- | ---: | --- |
| Giá hàng trước giảm giá | 1.000.000 VND | Chưa trừ khuyến mại. |
| `total_amount_minor` theo ngữ nghĩa của bài | 900.000 VND | Đã trừ giảm giá, gồm thuế, chưa gồm phí vận chuyển. |
| Tiền khách thanh toán nếu không có điều chỉnh khác | 930.000 VND | Bao gồm phí vận chuyển 30.000 VND. |

Nếu một dashboard cộng `total_amount_minor` rồi đặt tên “doanh thu thuần”, kết quả **chưa chắc đúng**: dữ liệu snapshot đơn hàng tự nó chưa mô tả đầy đủ hoàn tiền, điều chỉnh, thu tiền thực nhận và nguyên tắc ghi nhận doanh thu. Phải thống nhất phép tính với nghiệp vụ, có nguồn chi tiết phù hợp, sau đó mới viết kiểm thử SQL.

Đầu ra hữu ích của quản trị ngữ nghĩa gồm **business glossary**, định nghĩa metric, mô tả grain, chủ sở hữu thuật ngữ, ánh xạ từ hệ thống nguồn sang mô hình phân tích, và ví dụ biên. Chỉ tạo mô tả rồi không gắn với logic ETL/SQL thực tế thì chưa kiểm soát được sự khác biệt.

### Khi nào nghi ngờ lỗi ngữ nghĩa?

- Cùng tên cột nhưng hai nhóm diễn giải khác đơn vị, điều kiện lọc hoặc kỳ ghi nhận.
- Mọi bản ghi đều hợp lệ về kiểu nhưng báo cáo nghiệp vụ vẫn lệch có hệ thống.
- Một nhóm thay cách định nghĩa `PAID` hay `net_sales` mà không thay schema.
- Dashboard trộn trạng thái hiện tại của đơn với lịch sử sự kiện và tính trùng doanh thu.

Khắc phục cần đi từ **quyết định định nghĩa** và chủ sở hữu nghiệp vụ, rồi mới sửa ánh xạ và tái tính. Ép dữ liệu bằng một biểu thức SQL để hai báo cáo ra cùng số mà chưa biết số nào đúng có thể che giấu lỗi.

## 5. Hợp đồng dữ liệu: cam kết giữa producer và consumer

**Data contract** là thỏa thuận được ghi thành đặc tả mà các bên cung cấp và sử dụng có thể xem, phê duyệt, kiểm tra và quản lý thay đổi. Không có một định dạng YAML phổ quát áp dụng cho mọi nền tảng; ví dụ dưới đây là **đặc tả minh họa**, cần chuyển sang cấu trúc của công cụ thực tế khi triển khai.

```yaml
data_product: sales.orders_snapshot
version: 1.0.0
producer: orders-platform
consumers: [analytics, customer-support]
grain: "Một bản ghi cho trạng thái mới nhất của mỗi order_id"
primary_key: [order_id]
schema:
  order_id: {type: string, required: true}
  customer_id: {type: string, required: false}
  is_guest: {type: boolean, required: true}
  status:
    type: string
    required: true
    allowed: [CREATED, PAID, CANCELED]
  total_amount_minor: {type: int64, required: true, min: 0}
  currency_code: {type: string, required: true}
  updated_at: {type: timestamptz, required: true}
  ingested_at: {type: timestamptz, required: true}
semantics:
  total_amount_minor: "Sau giảm giá; gồm thuế; không gồm vận chuyển"
  currency_code: "Mã tiền tệ tương ứng với đơn vị nhỏ nhất của số tiền"
  customer_id: "Bắt buộc khi is_guest=false"
quality_objectives:
  duplicate_order_id_rate_max: 0.0
  invalid_status_rate_max: 0.0
  feed_freshness_minutes_max: 30
change_policy:
  breaking_change: "Đánh giá tác động với consumer; nâng major version"
```

Phần `schema` quy định **cấu trúc và miền giá trị**; phần `semantics` quy định **ý nghĩa**; phần `quality_objectives` nêu **điều kiện chất lượng mong đợi**. Một hợp đồng hữu dụng còn có kênh liên hệ/chủ sở hữu, lịch hoặc cơ chế phân phối, chính sách versioning, cách thông báo thay đổi, xử lý sự cố, ràng buộc bảo mật và cách đánh giá tương thích. Những điều này có thể lưu ở đặc tả hoặc hệ thống quản trị liên kết.

### Phân biệt hợp đồng với schema và bộ kiểm tra

| Đối tượng | Làm được | Chưa đủ để bảo đảm |
| --- | --- | --- |
| Schema DB / Avro / JSON Schema | Xác định tên, kiểu, trường bắt buộc, một số ràng buộc cấu trúc. | Cách tính doanh thu, cam kết độ mới, quy trình thông báo đổi nghĩa. |
| Test SQL hoặc Java | Phát hiện vi phạm trên tập dữ liệu đã kiểm hoặc tại điểm ingest. | Bản thân test không xác nhận hai bên đã đồng ý định nghĩa và cách xử lý vi phạm. |
| Business glossary | Giải thích thuật ngữ và định nghĩa. | Dữ liệu thực tế có đạt ngưỡng chất lượng hoặc hệ thống có tương thích không. |
| Data contract | Ghi rõ kỳ vọng, trách nhiệm và quy trình thay đổi giữa các bên. | Không tự động bảo đảm thực thi; cần validator, CI/CD, cảnh báo và đối soát. |

### Thay đổi tương thích và thay đổi phá vỡ

- **Thêm cột tùy chọn** thường có thể tương thích với consumer có khả năng bỏ qua trường lạ, nhưng vẫn phải kiểm tra từng giao diện thực tế.
- **Xóa/đổi tên trường, đổi kiểu dữ liệu, đổi khóa hoặc grain** có nguy cơ phá vỡ parser, mô hình dữ liệu và chỉ số hiện tại.
- **Giữ nguyên schema nhưng đổi ý nghĩa** (ví dụ `PAID` từ “đã thu tiền” sang “đã được chấp thuận”) cũng có thể là thay đổi phá vỡ nghiêm trọng. Kiểm tra schema sẽ không phát hiện trường hợp này.
- **Đổi lịch cấp dữ liệu** từ 5 phút sang mỗi ngày có thể phá vỡ SLA của consumer ngay cả khi tất cả giá trị đều hợp lệ.

Quy trình thay đổi điển hình: producer đề xuất thay đổi → xác định consumer đang sử dụng → đánh giá schema, ngữ nghĩa, chất lượng/SLA → thử nghiệm với dữ liệu mẫu và kiểm tra tương thích → chốt phiên bản và thời gian chuyển đổi → phát hành, giám sát và có phương án quay lại khi cần. Phiên bản theo `major.minor.patch` chỉ là một lựa chọn; nguyên tắc cốt lõi là phân loại tác động thật.

## 6. Nhận diện đúng loại sự cố

| Hiện tượng | Trọng tâm phân tích | Hành động phù hợp |
| --- | --- | --- |
| `status = 'DONE'` xuất hiện khi tập giá trị được chốt chỉ có ba trạng thái | **Chất lượng:** không hợp lệ; **hợp đồng:** vi phạm miền giá trị nếu đã cam kết. | Cách ly dòng lỗi, kiểm tra nguồn, sửa mapping hoặc thay đổi hợp đồng có phê duyệt. |
| Trùng `order_id` trong snapshot đích | **Chất lượng:** không duy nhất; có thể vi phạm khóa trong hợp đồng. | Kiểm grain, cơ chế `upsert`, idempotency và thứ tự phiên bản. |
| Mọi dòng hợp lệ nhưng báo cáo tài chính cao hơn sổ cái vì bỏ qua hoàn tiền | **Ngữ nghĩa:** định nghĩa chỉ số; **chất lượng:** không chính xác theo mục đích báo cáo. | Thống nhất định nghĩa, bổ sung nguồn hoàn tiền và đối soát. |
| Producer đổi `total_amount_minor` sang đơn vị tiền chính mà giữ tên/kiểu cũ | **Ngữ nghĩa** và **hợp đồng** bị phá vỡ; giá trị có thể vẫn qua test kiểu. | Chặn phát hành, thống nhất lại đơn vị, cập nhật phiên bản và kiểm thử hồi quy. |
| Dữ liệu nguồn đúng nhưng pipeline trễ hai giờ | **Chất lượng:** không kịp thời; **hợp đồng:** vi phạm nếu có SLA. | Kiểm lịch chạy, watermark, queue lag, retry, cảnh báo và backfill. |
| Producer đổi tên cột nhưng giữ nguyên ý nghĩa | **Hợp đồng giao diện:** rủi ro tương thích. | Kiểm hợp đồng trong CI, thông báo consumer, hỗ trợ song song khi chuyển đổi. |
| `customer_id` rỗng ở đơn khách vãng lai | **Không nhất thiết là lỗi** nếu ngữ nghĩa cho phép. | Kiểm theo điều kiện `is_guest` đã thống nhất, tránh ép điền giá trị giả. |

Một sự cố có thể thuộc nhiều lớp. Cách phân loại giúp chọn **điểm sửa** phù hợp, tránh biến một hiểu nhầm nghiệp vụ thành hàng nghìn bản ghi bị loại oan.

## 7. Đưa ba lớp vào pipeline dữ liệu

```mermaid
flowchart LR
    A["Producer và định nghĩa nghiệp vụ"] --> B["Data contract có phiên bản"]
    B --> C["Kiểm schema và hợp lệ tại ingest"]
    C --> D["Staging + profiling / kiểm tra tập dữ liệu"]
    D --> E{"Đạt chính sách chất lượng?"}
    E -->|Có| F["Dữ liệu chuẩn hóa / semantic model"]
    E -->|Không| G["Cách ly, cảnh báo, sửa và xử lý lại"]
    G --> D
    F --> H["Consumer: báo cáo, API, phân tích"]
    H --> I["Giám sát SLO và đối soát nghiệp vụ"]
    I --> A
```

Một quy trình triển khai thực tế:

1. **Chốt mục đích dùng và người chịu trách nhiệm.** Xác định báo cáo/quyết định cần dữ liệu, dữ liệu nguồn nào là chuẩn, mức ảnh hưởng nếu sai và ai có quyền xác nhận định nghĩa.
2. **Định nghĩa semantics trước khi viết rule.** Ghi grain, đơn vị, tập trạng thái, thời điểm và công thức chỉ số; thiết kế ca biên như đơn 0 đồng, đơn khách vãng lai, hoàn tiền và bản ghi đến muộn.
3. **Profiling trên dữ liệu thực.** Tính tỷ lệ rỗng, phân phối, miền giá trị, khóa trùng, độ trễ, drift và so sánh giữa các nguồn. Tách lỗi sẵn có khỏi ràng buộc mới đề xuất.
4. **Thống nhất hợp đồng và chỉ tiêu.** Ghi schema, semantics, chủ sở hữu, ngưỡng, nhịp cung cấp, chính sách versioning và cơ chế xử lý vi phạm; trao đổi với consumer trước thay đổi phá vỡ.
5. **Triển khai các tầng kiểm tra.** Dùng Java/schema validator cho bản ghi khi nhận, SQL cho quy tắc nhiều dòng và đối soát, kiểm tra trong CI với thay đổi hợp đồng, giám sát runtime theo mỗi lần chạy.
6. **Xử lý lỗi có dấu vết.** Ghi `rule_id`, `contract_version`, `dataset`, `run_id`, thời điểm, khóa dòng và lý do vi phạm. Cách ly/quarantine, retry, backfill hoặc sửa nguồn tùy nguyên nhân; tái xử lý theo cách idempotent để tránh phát sinh trùng.
7. **Theo dõi và cải tiến.** Báo cáo xu hướng tỷ lệ lỗi, số bản ghi bị ảnh hưởng, P95 độ trễ, phiên bản gần nhất, thời gian phát hiện và khắc phục. Khi semantics hoặc hợp đồng đổi, cập nhật cả test và baseline giám sát.

**Không nên tự sửa dữ liệu để “đạt test”** bằng cách thay `NULL` thành `0`, tự gán khách hàng, xóa dòng trùng tùy ý hoặc đổi trạng thái lạ thành `CREATED`. Những thao tác đó có thể làm giảm tỷ lệ lỗi đo được nhưng che giấu mất dữ liệu hoặc bóp méo ý nghĩa. Việc sửa phải có quy tắc nghiệp vụ, dấu vết và khả năng đối soát.

### Ranh giới giữa chặn pipeline và chỉ cảnh báo

Với quy tắc vi phạm làm sai khóa, số tiền hoặc hợp đồng phá vỡ, chính sách có thể chặn xuất bản phần dữ liệu bị ảnh hưởng, cách ly hoặc từ chối toàn bộ batch tùy rủi ro. Với bất thường phân phối chưa đủ bằng chứng, có thể cảnh báo và điều tra trước. Việc chọn mức phản ứng phụ thuộc consumer, quy mô lỗi và khả năng phục hồi; không có một ngưỡng chặn áp dụng cho tất cả bảng.

## 8. Bài thực hành tự kiểm tra

Đội dữ liệu nhận các trường hợp sau cho `stg_orders_snapshot`. Hãy chỉ ra (a) lỗi chất lượng nào có thể đo, (b) ngữ nghĩa nào cần xác nhận, (c) điều khoản hợp đồng nào bị ảnh hưởng:

1. Bảng phân tích đích có hai dòng `order_id = 'O-101'`, cả hai mang trạng thái mới nhất.
2. Đơn khách vãng lai có `customer_id = NULL`, `is_guest = true`.
3. Có 3% bản ghi `status = 'PAID'` nhưng cổng thanh toán mới chỉ chấp thuận giao dịch, chưa thu tiền.
4. Producer đổi `total_amount_minor` từ đồng/xu sang đơn vị tiền chính mà không đổi tên cột.
5. Batch hợp lệ nhưng đến sau lịch cung cấp đã cam kết 90 phút.

**Gợi ý đối chiếu:**

| Ca | Nhận định cần đạt |
| --- | --- |
| 1 | Lỗi **uniqueness** nếu grain đúng là một dòng/đơn; kiểm quy tắc khóa và thao tác upsert của hợp đồng. |
| 2 | **Hợp lệ** theo điều kiện ngữ nghĩa đã nêu; không tính là thiếu dữ liệu bắt buộc. |
| 3 | Kiểm tra định nghĩa `PAID`; nếu hợp đồng hứa “đã thu tiền”, đây là sai ngữ nghĩa, có thể làm sai accuracy và vi phạm hợp đồng. |
| 4 | **Thay đổi ngữ nghĩa/đơn vị phá vỡ** dù schema không đổi; cần kiểm phiên bản, chuẩn hóa và liên hệ consumer. |
| 5 | **Timeliness** không đạt; đối chiếu lịch/SLA trong hợp đồng và số liệu lag của pipeline. |

Khi đưa bài tập vào SQL/Java, hãy viết ít nhất một test cho khóa duy nhất, một test điều kiện theo `is_guest`, một metric độ trễ và một đối soát với nguồn thanh toán đã thống nhất cùng ngữ nghĩa. Thử thêm một batch rỗng để chắc chắn hệ thống không báo sai thành “0% lỗi”.

## 9. Ghi nhớ khi thiết kế hệ thống chất lượng dữ liệu

- **Chất lượng** nói về trạng thái dữ liệu **đo được** theo mục đích dùng và tiêu chí rõ ràng; không thể suy ra dữ liệu chính xác chỉ vì đúng schema.
- **Ngữ nghĩa** trả lời **dữ liệu có nghĩa gì**; thiếu ngữ nghĩa thống nhất thì một quy tắc kiểm tra có thể hợp cú pháp nhưng sai nghiệp vụ.
- **Hợp đồng** trả lời **các bên đã cam kết điều gì** và **thay đổi thế nào**; phải có cơ chế thực thi và giám sát để cam kết trở thành kiểm soát thực tế.
- Hệ thống đáng tin cần cả ba: định nghĩa nghiệp vụ được chốt, cam kết có chủ sở hữu và dữ liệu thực tế được profiling, kiểm tra, đối soát, giám sát rồi xử lý sai lệch có dấu vết.
