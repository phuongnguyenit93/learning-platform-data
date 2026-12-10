# Thiết lập mức chấp nhận theo rủi ro và mục đích sử dụng

**Dữ liệu đủ tốt để làm gì, cho ai và với rủi ro nào?** Đây là câu hỏi cần trả lời trước khi đặt ngưỡng chất lượng. Cùng một tập đơn hàng có thể đủ dùng để quan sát xu hướng bán hàng hằng ngày, nhưng không đủ an toàn để chốt doanh thu, tính tiền hoàn trả hoặc đưa ra quyết định đối với từng khách hàng.

Trong chương **Ngữ cảnh đánh giá** của mô-đun **DATA_QUALITY**, chúng ta học cách chuyển yêu cầu sử dụng dữ liệu thành **mức chấp nhận có thể đo và kiểm chứng**. Chất lượng được xem xét trên sáu chiều: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Trọng tâm là dùng data profiling, quy tắc SQL/Java, chỉ số theo dõi, phân tích rủi ro và quy trình xử lý lỗi để quyết định có nên phát hành dữ liệu hay không.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một tỷ lệ chất lượng chung không đủ để quyết định dữ liệu có dùng được hay không.
2. Xác định mục đích sử dụng, mức hạt, người sử dụng, mức thiệt hại và khả năng sửa sai trước khi đặt ngưỡng.
3. Chọn các chỉ số và ngưỡng chấp nhận thích hợp cho sáu chiều chất lượng; phân biệt ngưỡng **chặn**, **cảnh báo** và **theo dõi**.
4. Viết SQL đo lỗi theo kỳ xử lý và so sánh với ngưỡng; thực hiện quyết định phát hành bằng logic Java đơn giản.
5. Xử lý vùng dữ liệu bị lỗi, ngoại lệ có thời hạn, giám sát xu hướng và điều chỉnh ngưỡng dựa trên bằng chứng.

## 2. “Đạt chất lượng” phải gắn với quyết định cụ thể

Giả sử một file chứa **100.000 đơn hàng**, trong đó 50 đơn thiếu mã khách hàng. Tỷ lệ đầy đủ của mã khách hàng là **99,95%**:

- Với báo cáo tổng số đơn **không phân nhóm theo khách hàng**, việc thiếu mã có thể chấp nhận tạm thời nếu không ảnh hưởng các chỉ số quan trọng.
- Với tính toán **số khách hàng duy nhất**, 50 đơn thiếu mã có thể gây sai kết quả; cần kiểm tra quy mô ảnh hưởng và cách tính.
- Với **gửi thông báo cá nhân hóa** hoặc đối soát giao dịch theo từng khách hàng, bản ghi không có mã khách hàng có thể không được phép đi vào tác vụ.

Ngược lại, **một đơn duy nhất bị nhân đôi** có thể không làm thay đổi nhiều tỷ lệ chất lượng tổng thể, nhưng có thể khiến số tiền thanh toán hoặc hoàn tiền bị tính hai lần. Vì vậy, “99,95% đạt” không có nghĩa mọi cách sử dụng đều an toàn.

### 2.1. Phân biệt bốn khái niệm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Quy tắc (rule)** | Dữ liệu phải thỏa điều kiện gì? | `order_id` khác rỗng và duy nhất trong một kỳ. |
| **Chỉ số (metric)** | Có bao nhiêu lỗi, tỷ lệ bao nhiêu? | Số khóa trùng, tỷ lệ thiếu mã khách hàng. |
| **Ngưỡng chấp nhận (threshold)** | Mức đo nào được phép cho mục đích đã chọn? | Số khóa trùng = 0; tỷ lệ thiếu mã khách hàng ≤ 0,2% cho báo cáo tổng hợp. |
| **Hành động khi vượt ngưỡng (gate/action)** | Pipeline phải làm gì? | Chặn phát hành, cách ly dòng lỗi, phát cảnh báo hoặc chỉ ghi nhận. |

Một **tiêu chí chấp nhận** hoàn chỉnh nên có: đối tượng dữ liệu, mục đích, chỉ số và công thức, phạm vi/mẫu số, cửa sổ thời gian, ngưỡng và cách so sánh, mức nghiêm trọng, hành động, chủ sở hữu, cùng phiên bản hiệu lực.

Ví dụ chưa đủ rõ: “Dữ liệu khách hàng phải đầy đủ trên 99%”.

Ví dụ kiểm chứng được:

> Với báo cáo vận hành đơn hàng mỗi ngày, trên các bản ghi `PAID` của từng `batch_id`, tỷ lệ thiếu `customer_id` phải **≤ 0,2%** (đếm một lần cho mỗi dòng nguồn). Nếu vượt ngưỡng, gắn cờ và cảnh báo chủ dữ liệu; không dùng các dòng thiếu mã để tính số khách hàng duy nhất. Báo cáo doanh thu chỉ được phát hành nếu các quy tắc bắt buộc về số tiền và khóa đơn hàng đều đạt.

## 3. Xác định rủi ro trước khi chọn con số

Rủi ro là hậu quả của **quyết định sai do dữ liệu sai**, không đơn thuần là số lượng giá trị `NULL`. Để đánh giá, cần hỏi:

1. **Mục đích sử dụng:** dữ liệu phục vụ khám phá, dashboard, điều phối vận hành, tính tiền, tuân thủ hay quyết định tự động?
2. **Đối tượng chịu tác động:** một báo cáo nội bộ, khách hàng cụ thể, số tiền lớn hay toàn bộ hoạt động?
3. **Mức độ thiệt hại (impact):** sai lệch có thể gây tổn thất tài chính, tổn hại người dùng, quyết định sai hoặc vi phạm nghĩa vụ nào?
4. **Khả năng phát sinh (likelihood) và khả năng phát hiện:** lỗi có dễ xảy ra, dễ lọt qua nhiều bước và khó nhận thấy trước khi sử dụng không?
5. **Khả năng đảo ngược:** có thể sửa báo cáo ngày hôm sau, hay giao dịch đã được thanh toán/khách hàng đã nhận quyết định?
6. **Phạm vi phơi nhiễm:** dữ liệu ảnh hưởng bao nhiêu bản ghi, giá trị tiền, nhóm khách hàng và thời gian?

Có thể dùng ma trận **xác suất × hậu quả** (mỗi chiều 1–3) để ưu tiên kiểm soát. Điểm này là công cụ **sắp xếp ưu tiên**, không phải xác suất tổn thất được tính chính xác hay căn cứ duy nhất để quyết định mức chấp nhận.

| Hậu quả / Khả năng xảy ra | Thấp (1) | Vừa (2) | Cao (3) |
|---|---:|---:|---:|
| Thấp (1) | 1 | 2 | 3 |
| Vừa (2) | 2 | 4 | 6 |
| Cao (3) | 3 | 6 | 9 |

Ví dụ, sai một dấu phân cách trong trường mô tả tự do có thể chỉ cần cảnh báo. Sai số tiền thanh toán, nhân đôi khóa giao dịch hoặc ghép nhầm thông tin khách hàng có thể cần **chặn tuyệt đối**, dù tỷ lệ lỗi rất nhỏ. Quy tắc bắt buộc do pháp lý, hợp đồng, an toàn hoặc bảo mật không thể bị nới ngưỡng chỉ vì số lượng vi phạm ít.

### 3.1. Ba mục đích sử dụng, ba chính sách

| Mục đích sử dụng | Trường hoặc lỗi nhạy cảm | Hướng thiết lập mức chấp nhận |
|---|---|---|
| Chốt doanh thu/đối soát thanh toán | Số tiền, khóa giao dịch, khớp sổ cái | **0** đơn thiếu/sai số tiền, **0** khóa giao dịch trùng, **0** chênh lệch chưa giải thích; chặn phát hành nếu vi phạm. |
| Dashboard vận hành theo ngày | Số lượng đơn, trạng thái, thời điểm phát sinh | Khóa đơn phải duy nhất để không đếm kép; trường không tham gia KPI có thể có ngưỡng cảnh báo nhỏ; đặt SLA về độ trễ. |
| Phân tích khám phá | Phân bố, đặc trưng, xu hướng | Có thể dùng tập con đã gắn cờ và loại dòng lỗi theo quy tắc rõ ràng; công khai tỷ lệ mất dữ liệu, sai lệch mẫu và giới hạn kết luận. |

Các mức trên là **hướng thiết kế**, không phải quy chuẩn áp dụng chung. Ngay trong một dashboard, nếu chỉ số ảnh hưởng đến trả tiền cho đối tác thì độ rủi ro của chỉ số đó có thể tương đương quy trình tài chính. Cần phân loại theo **quyết định thực tế được đưa ra**, không theo tên công cụ hay bảng dữ liệu.

## 4. Gắn sáu chiều chất lượng với hậu quả và chỉ số

| Chiều chất lượng | Câu hỏi nghiệp vụ | Chỉ số gợi ý | Khi nào rủi ro cao? |
|---|---|---|---|
| **Đầy đủ (completeness)** | Có thiếu dòng hoặc trường thiết yếu không? | Tỷ lệ thiếu `customer_id`; số đơn nguồn chưa có ở đích | Thiếu tiền/khoản phải thu, mất sự kiện phải xử lý |
| **Hợp lệ (validity)** | Giá trị có đúng kiểu, miền và quy tắc nghiệp vụ không? | Số `amount_vnd ≤ 0`; tỷ lệ `status` ngoài tập cho phép | Giá trị không hợp lệ làm sai quyết định hoặc gây lỗi hệ thống |
| **Chính xác (accuracy)** | Giá trị phản ánh đúng thực tế không? | Số tiền lệch nguồn thanh toán có thẩm quyền; tỷ lệ nhãn sai trên mẫu kiểm chứng | Tính sai tiền, phân loại nhầm người, đo lường sai chỉ tiêu |
| **Nhất quán (consistency)** | Các bảng và hệ thống có khớp nhau không? | Số dòng nguồn/đích không khớp; chênh lệch tổng tiền; vi phạm quan hệ | Một hệ thống báo “đã thanh toán”, hệ khác báo “chưa” |
| **Duy nhất (uniqueness)** | Một thực thể/sự kiện có bị nhân đôi không? | Số khóa nghiệp vụ dư thừa; tỷ lệ đơn trùng | Thanh toán, gửi thông báo hoặc tính thưởng hai lần |
| **Kịp thời (timeliness)** | Dữ liệu có đến trước hạn cần ra quyết định không? | `p95` độ trễ, tuổi dữ liệu, số dòng quá SLA | Quyết định thời gian thực dựa trên trạng thái cũ |

Chỉ số **đầy đủ** không chứng minh **chính xác**; dữ liệu có đủ 100% các trường vẫn có thể sai tiền. Tương tự, kiểm tra định dạng `YYYY-MM-DD` không chứng minh ngày đúng sự kiện. Mỗi chiều cần quy tắc phù hợp và, khi có thể, kiểm chứng với nguồn độc lập.

Nên phân lớp theo **độ quan trọng của trường** (trường bắt buộc, trường thiết yếu đối với một KPI, trường tùy chọn), **theo phân khúc** (nguồn, vùng, khách hàng, sản phẩm) và **theo thời gian**. Tỷ lệ lỗi toàn hệ thống thấp có thể che giấu một nhóm nhỏ bị lỗi rất nặng.

## 5. Tình huống thực hành: một batch đơn hàng đã thanh toán

Giả sử có bảng đầu vào `raw_paid_orders` và bảng sổ thanh toán `payment_ledger`. Dữ liệu được nạp theo batch mỗi ngày:

```text
raw_paid_orders  ──► profiling + kiểm tra bắt buộc ──► phân loại bản ghi
                                                               │
                       payment_ledger                          ▼
                             │                           dữ liệu hợp lệ
                             └──► đối soát ◄───────────────────┘
                                         │
                               áp chính sách theo mục đích
                                  /        |         \
                               PASS       WARN       BLOCK
                                │          │           │
                            phát hành   phát hành*    không phát hành
                                       + cảnh báo     + xử lý/chạy lại

* Chỉ khi chính sách cho phép, có gắn cờ và nêu rõ phạm vi ảnh hưởng.
```

**Hợp đồng dữ liệu giả định**:

- `raw_paid_orders(batch_id TEXT, order_id TEXT, customer_id TEXT, amount_vnd NUMERIC(18,2), status TEXT, source_updated_at TIMESTAMPTZ, ingested_at TIMESTAMPTZ)`: mỗi dòng là một đơn đã thanh toán được nguồn gửi trong một batch. `order_id` sau khi bỏ khoảng trắng đầu/cuối phải không rỗng và duy nhất trong batch; `status` phải bằng `PAID`; `amount_vnd > 0`. Khách hàng có thể không có `customer_id` trong một số luồng mua không đăng ký, tùy mục đích sử dụng.
- `payment_ledger(batch_id TEXT, order_id TEXT, settled_vnd NUMERIC(18,2))`: trong bài này, một đơn có **đúng một** bút toán thanh toán đã hoàn tất, giá trị `settled_vnd` phải khớp `amount_vnd`. Đây là **nguồn đối chiếu có thẩm quyền được giả định**.
- `source_updated_at` là lúc nguồn cập nhật; `ingested_at` là lúc pipeline tiếp nhận. Trong bài, dữ liệu này chỉ là batch của một ngày, không chứa bản ghi CDC đa phiên bản.

Hợp đồng trên nhằm minh họa. Trong hệ thống thật, đơn hàng có thể thanh toán nhiều lần hoặc trả tiền từng phần; lúc đó phải đối soát **tổng các bút toán hợp lệ theo đúng định nghĩa**, không ép `payment_ledger` còn một dòng. Các ví dụ SQL dưới đây dành cho **PostgreSQL 15+**; tham số `$1` là `batch_id` do ứng dụng truyền vào.

### 5.1. Đo quy mô và tỷ lệ lỗi tại nguồn bằng SQL

```sql
WITH scoped AS (
    SELECT *
    FROM raw_paid_orders
    WHERE batch_id = $1
),
metrics AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(order_id), '') IS NULL
        ) AS missing_order_id,
        COUNT(NULLIF(BTRIM(order_id), ''))
          - COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
            AS duplicate_order_id_excess,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(customer_id), '') IS NULL
        ) AS missing_customer_id,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL OR amount_vnd <= 0
        ) AS invalid_amount,
        COUNT(*) FILTER (
            WHERE status IS DISTINCT FROM 'PAID'
        ) AS invalid_status,
        COUNT(*) FILTER (
            WHERE source_updated_at IS NULL OR ingested_at IS NULL
        ) AS missing_timestamps,
        COUNT(*) FILTER (
            WHERE ingested_at < source_updated_at
        ) AS negative_latency,
        PERCENTILE_CONT(0.95) WITHIN GROUP (
            ORDER BY EXTRACT(
                EPOCH FROM (ingested_at - source_updated_at)
            ) / 60.0
        ) FILTER (
            WHERE source_updated_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND ingested_at >= source_updated_at
        ) AS p95_ingest_latency_minutes
    FROM scoped
)
SELECT
    *,
    ROUND(
        100.0 * missing_customer_id / NULLIF(total_rows, 0), 4
    ) AS missing_customer_pct,
    ROUND(
        100.0 * duplicate_order_id_excess / NULLIF(total_rows, 0), 4
    ) AS duplicate_excess_pct
FROM metrics;
```

Diễn giải:

- `missing_order_id` bao gồm `NULL` và chuỗi rỗng sau khi loại khoảng trắng.
- `duplicate_order_id_excess` đếm **số dòng dư theo khóa khác rỗng**, không phải số nhóm khóa bị trùng. Ví dụ 3 dòng cùng khóa sinh **2** dòng dư.
- Một dòng có thể vi phạm nhiều quy tắc, nên không được cộng các cột đếm lỗi rồi kết luận đó là số **bản ghi lỗi khác nhau**. Nếu cần tỷ lệ bản ghi lỗi, hãy tạo cờ `is_invalid` bằng phép OR các điều kiện ở mức dòng.
- Nếu `total_rows = 0`, tỷ lệ lỗi bằng `NULL`: đó là trạng thái **không có dữ liệu**, cần xét riêng so với lịch nạp/manifest, không coi như đạt 100%.
- `p95` chỉ tính trên dấu thời gian hợp lệ. `missing_timestamps` và `negative_latency` cần kiểm tra riêng; không thể bỏ qua các dòng đó để làm đẹp số liệu độ trễ.

### 5.2. Đối soát chính xác tiền với nguồn có thẩm quyền

Trước khi JOIN, phải đảm bảo **cả hai bảng có khóa duy nhất trong batch**. Nếu khóa trùng, JOIN có thể nhân bản kết quả và làm sai số lần lệch. Sau khi vượt qua kiểm tra khóa và giá trị bắt buộc, dùng:

```sql
WITH source_orders AS (
    SELECT order_id, amount_vnd
    FROM raw_paid_orders
    WHERE batch_id = $1
),
ledger AS (
    SELECT order_id, settled_vnd
    FROM payment_ledger
    WHERE batch_id = $1
)
SELECT
    COUNT(*) FILTER (
        WHERE s.order_id IS NOT NULL AND l.order_id IS NULL
    ) AS source_only,
    COUNT(*) FILTER (
        WHERE l.order_id IS NOT NULL AND s.order_id IS NULL
    ) AS ledger_only,
    COUNT(*) FILTER (
        WHERE s.order_id IS NOT NULL AND l.order_id IS NOT NULL
          AND s.amount_vnd IS DISTINCT FROM l.settled_vnd
    ) AS mismatched_amount_rows
FROM source_orders AS s
FULL OUTER JOIN ledger AS l ON s.order_id = l.order_id;
```

Với giả định **mọi đơn đầu vào trong batch đã được thanh toán**, `source_only` và `ledger_only` phải bằng 0. Nếu có luồng trả chậm hoặc sổ cái cập nhật trễ theo thiết kế, cần ghép đúng *cửa sổ đối soát* và chỉ chốt sau thời điểm quy định. Dữ liệu không khớp thì lưu `order_id`, số tiền gốc, số tiền đối chiếu và nguyên nhân để truy vết. Nếu cả hai bảng lấy từ cùng một lỗi nguồn, đối soát nội bộ vẫn có thể “khớp nhưng sai”; nên bổ sung kiểm toán đối chiếu độc lập khi rủi ro cao.

### 5.3. Ví dụ đặt ngưỡng theo ngữ cảnh

Giả sử một batch có **10.000 dòng**, các phép kiểm tra trả về:

| Chỉ số | Quan sát | Tỷ lệ trên 10.000 dòng |
|---|---:|---:|
| Thiếu `customer_id` | 12 | 0,12% |
| Dòng `order_id` dư do trùng | 2 | 0,02% |
| `amount_vnd` rỗng hoặc không dương | 1 | 0,01% |
| Lệch `payment_ledger` sau khi xử lý khóa trùng và đối soát hợp lệ | 3 | 0,03% |
| `p95` trễ tiếp nhận | 8 phút | Không áp dụng |

Ví dụ hai chính sách:

| Quy tắc | Báo cáo tài chính cuối kỳ | Dashboard vận hành tổng hợp |
|---|---|---|
| Khóa đơn trùng | Tối đa **0**; vượt thì **BLOCK** | Tối đa **0** nếu đếm đơn; vượt thì **BLOCK** cho đến khi xử lý trùng |
| Số tiền không hợp lệ | Tối đa **0**; **BLOCK** | Tối đa **0** nếu hiển thị doanh thu; **BLOCK** |
| Số tiền lệch đối soát | Tối đa **0**; **BLOCK** | Tối đa **0** nếu dùng chỉ số tiền; **BLOCK** |
| Thiếu mã khách hàng | Theo yêu cầu định danh và phép tính cụ thể | Tối đa **0,2%**, **WARN**; không dùng dòng thiếu mã tính khách hàng duy nhất |
| `p95` độ trễ | Theo thời hạn chốt kỳ đã ký, ví dụ hoàn tất trước 09:00 ngày kế tiếp | Tối đa **10 phút**, **WARN** nếu quá SLA |

Với kết quả trên, **báo cáo tài chính phải BLOCK** vì có khóa trùng, sai tiền và lệch đối soát. Dashboard có dùng **doanh thu hoặc số đơn** cũng phải BLOCK ở trạng thái hiện tại, dù tiêu chí thiếu `customer_id` và `p95` riêng lẻ đều đạt. Sau khi xử lý các lỗi bắt buộc và đối soát lại, có thể phát hành dashboard theo chính sách, kèm cảnh báo về trường khách hàng nếu còn ảnh hưởng.

**Không được lấy trung bình các chỉ số để bù lỗi nghiêm trọng.** Một quy tắc `BLOCK` bị vi phạm phải giữ quyết định `BLOCK` ngay cả khi mọi chỉ số khác rất tốt.

## 6. Từ ngưỡng đến quyết định phát hành

Một chính sách có thể quy định **ba mức hành động**:

- **BLOCK:** Không phát hành dữ liệu bị ảnh hưởng. Áp dụng với vi phạm tính đúng đắn trọng yếu như thanh toán trùng, sai số tiền, mất bản ghi bắt buộc hoặc thiếu dữ liệu toàn batch.
- **WARN:** Có thể phát hành trong phạm vi đã phê duyệt; ghi rõ mức ảnh hưởng, chỉ số bị lỗi, người chịu trách nhiệm và cách bù/khắc phục. Không dùng `WARN` để bỏ qua ràng buộc bắt buộc.
- **OBSERVE:** Ghi nhận và theo dõi xu hướng đối với tín hiệu chưa ảnh hưởng quyết định đang xét; nâng mức nếu thay đổi hoặc vượt ngưỡng.

### 6.1. Dạng chính sách có phiên bản

Một bản ghi cấu hình ví dụ (chỉ để minh họa, **không** phải metadata của bài học):

```yaml
policy_id: paid-orders-operations-v1
dataset: raw_paid_orders
purpose: daily_operations_dashboard
scope: per_batch
owner: data-operations
effective_from: "2026-12-01"
rules:
  - id: ORDER_ID_DUPLICATE_EXCESS
    metric: duplicate_order_id_excess
    comparison: "<="
    limit: 0
    on_violation: BLOCK
  - id: INVALID_AMOUNT
    metric: invalid_amount
    comparison: "<="
    limit: 0
    on_violation: BLOCK
  - id: MISSING_CUSTOMER_PCT
    metric: missing_customer_pct
    comparison: "<="
    limit: 0.2
    unit: percent
    on_violation: WARN
  - id: INGEST_P95_MINUTES
    metric: p95_ingest_latency_minutes
    comparison: "<="
    limit: 10
    unit: minutes
    on_violation: WARN
```

Ngưỡng trong ví dụ là **giả định do nhóm sở hữu sản phẩm cần phê duyệt**. Một chính sách chạy thật còn phải có kiểm tra số dòng tối thiểu, các trường khóa rỗng, lỗi timestamp, đối soát tiền và logic phân loại hành động tùy KPI. Tránh khẳng định một bộ quy tắc minh họa là đủ để bảo đảm chất lượng toàn pipeline.

Để tránh tranh cãi trong lúc sự cố, cần lưu **phiên bản chính sách đã áp dụng cho batch** cùng kết quả đo, thời gian và quyết định; khi đổi ngưỡng, không âm thầm tính lại trạng thái lịch sử như thể đó là ngưỡng cũ.

### 6.2. Minh họa logic gate bằng Java 17+

Ví dụ sau nhận các chỉ số đã được SQL tính toán. Thay vì gộp thành “điểm chất lượng”, nó **ưu tiên lỗi BLOCK trước**, sau đó mới xét cảnh báo:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public final class QualityGate {
    public enum Decision { PASS, WARN, BLOCK }

    public record BatchMetrics(
        long totalRows,
        long missingOrderIds,
        long duplicateExcess,
        long invalidAmount,
        long ledgerDifferences,
        long missingCustomerIds,
        BigDecimal p95LatencyMinutes
    ) {}

    public record GateResult(Decision decision, List<String> reasons) {}

    public static GateResult evaluateOperations(BatchMetrics m) {
        List<String> blocks = new ArrayList<>();
        List<String> warnings = new ArrayList<>();

        if (m.totalRows() == 0)
            blocks.add("NO_DATA");
        if (m.missingOrderIds() > 0)
            blocks.add("MISSING_ORDER_ID");
        if (m.duplicateExcess() > 0)
            blocks.add("DUPLICATE_ORDER_ID");
        if (m.invalidAmount() > 0)
            blocks.add("INVALID_AMOUNT");
        if (m.ledgerDifferences() > 0)
            blocks.add("LEDGER_MISMATCH");

        // Mẫu số rỗng là lỗi riêng, không được tính thành tỷ lệ 0%.
        if (m.totalRows() > 0) {
            BigDecimal missingPct = BigDecimal.valueOf(
                m.missingCustomerIds()
            ).multiply(BigDecimal.valueOf(100))
             .divide(BigDecimal.valueOf(m.totalRows()), 4,
                     java.math.RoundingMode.HALF_UP);
            if (missingPct.compareTo(new BigDecimal("0.2")) > 0)
                warnings.add("MISSING_CUSTOMER_ABOVE_0_2_PCT");
        }

        if (m.p95LatencyMinutes() == null)
            blocks.add("LATENCY_METRIC_UNAVAILABLE");
        else if (m.p95LatencyMinutes()
                     .compareTo(new BigDecimal("10")) > 0)
            warnings.add("INGEST_LATENCY_ABOVE_10_MIN");

        if (!blocks.isEmpty()) return new GateResult(
            Decision.BLOCK, List.copyOf(blocks)
        );
        if (!warnings.isEmpty()) return new GateResult(
            Decision.WARN, List.copyOf(warnings)
        );
        return new GateResult(Decision.PASS, List.of());
    }
}
```

Ví dụ Java này giả định các lỗi `invalid_status`, timestamp và nguồn sổ cái đã được kiểm tra ở các cổng riêng trước khi gọi gate. Trong sản xuất, nếu thiếu phép đo bắt buộc hoặc phép đo lỗi, nên trả về **BLOCK/UNKNOWN** theo chính sách, không tự đánh dấu `PASS`. Không sử dụng một hàm gate minh họa như cơ chế kiểm soát duy nhất.

## 7. Khi dữ liệu vượt ngưỡng: xử lý ở đúng phạm vi

Không phải sự cố nào cũng cần xóa cả batch, nhưng không được âm thầm loại bỏ dữ liệu sai rồi báo chất lượng là 100%. Có ba hướng xử lý, tùy hậu quả và khả năng khôi phục:

| Tình huống | Cách xử lý | Điều kiện kiểm chứng |
|---|---|---|
| Một số dòng thiếu trường không thiết yếu đối với báo cáo tổng hợp | Cách ly hoặc gắn cờ dòng; báo tỷ lệ loại và phân khúc ảnh hưởng | KPI còn lại không lệch đáng kể; người dùng biết giới hạn |
| Khóa giao dịch trùng hoặc số tiền không khớp | Chặn tập dữ liệu liên quan; truy nguồn, sửa lỗi, nạp lại theo cách idempotent | Khóa và số tiền đối soát đạt; không tạo bản ghi trùng khi chạy lại |
| Trễ xử lý nhưng dữ liệu vẫn chính xác | Cảnh báo/hoãn phát hành theo thời hạn nghiệp vụ | Kiểm tra thời điểm quyết định, watermark và khoảng trống dữ liệu |
| Thay đổi schema gây thiếu cột bắt buộc | Dừng pipeline hoặc phiên bản tiêu thụ bị ảnh hưởng | Hợp đồng dữ liệu và consumer đã tương thích với schema mới |

Mỗi bản ghi lỗi nên mang `batch_id`, `record_id`, `rule_id`, `observed_value` (đã che dữ liệu nhạy cảm nếu cần), thời điểm, nguồn, phiên bản logic và trạng thái xử lý. Khi lỗi phát sinh từ nguồn, gửi bằng chứng về chủ nguồn; khi lỗi do JOIN, mapping hoặc chuẩn hóa, sửa tại tầng biến đổi rồi kiểm tra lại đầu ra.

**Ngoại lệ có kiểm soát** cần có: lý do nghiệp vụ, ảnh hưởng và rủi ro còn lại, người phê duyệt có thẩm quyền, phạm vi dòng/batch/consumer, biện pháp thay thế, hạn hết hiệu lực và điều kiện đóng ngoại lệ. Ngoại lệ không được thay đổi âm thầm lịch sử đo; báo cáo phải thể hiện rõ **vượt ngưỡng nhưng được phê duyệt sử dụng có điều kiện**.

## 8. Theo dõi và điều chỉnh ngưỡng theo thời gian

Ngưỡng ban đầu phải xuất phát từ hậu quả sử dụng, **sau đó** được kiểm tra bằng profiling và dữ liệu lịch sử:

1. **Lập đường cơ sở:** tối thiểu ghi tỷ lệ lỗi, phân vị độ trễ, số dòng theo ngày/batch, nhóm nguồn và xu hướng theo mùa. Phân biệt batch chốt kỳ, ngày lễ, backfill và luồng realtime.
2. **Kiểm tra độ nhạy:** nếu đặt ngưỡng 0,2% cho thiếu mã khách hàng, hãy phân tích số dòng thực tế, ảnh hưởng với các KPI và các nhóm khách hàng. 0,2% trên 100 dòng và trên 10 triệu dòng là hai mức tác động rất khác nhau.
3. **Thử ở chế độ quan sát:** trước khi chặn hàng loạt, xem ngưỡng dự kiến tạo bao nhiêu cảnh báo đúng/sai; kiểm tra khả năng đội vận hành xử lý.
4. **Phân lớp:** đánh giá chất lượng theo hệ nguồn, nhóm sản phẩm và lô dữ liệu. Đừng để tỷ lệ trung bình che giấu rủi ro ở nhóm ít bản ghi.
5. **Phê duyệt thay đổi:** ghi đề xuất, số liệu chứng minh, tác động consumer, ngày có hiệu lực, rollback và người chấp thuận. Việc ngưỡng tự tăng vì dữ liệu xấu dần là dấu hiệu phải điều tra, không phải lý do để tự nới ngưỡng.

Nên theo dõi đồng thời **ngưỡng tĩnh** (quy tắc bắt buộc, SLA) và **phát hiện bất thường** (đột biến tỷ lệ lỗi, giảm số dòng, thay đổi phân bố). Ví dụ: tỷ lệ thiếu mã khách hàng 0,15% vẫn dưới mức 0,2%, nhưng nếu trước đó luôn ở 0,01%, mức tăng gấp 15 lần đáng để cảnh báo. Một bất thường thống kê không tự động chứng minh sai nghiệp vụ, và dữ liệu ít quan sát cần được diễn giải thận trọng.

Các tín hiệu giám sát nên có người nhận và đường xử lý rõ ràng:

- **Rule-level:** tỷ lệ vi phạm, số dòng ảnh hưởng, giá trị tiền bị ảnh hưởng, mức nghiêm trọng.
- **Pipeline-level:** thời gian hoàn tất, freshness/watermark, thất bại kỳ chạy, số lần chạy lại.
- **Consumer-level:** bảng/KPI nào đã bị chặn, đang dùng phiên bản nào, ảnh hưởng tới quyết định nào.
- **Incident-level:** thời gian phát hiện và khắc phục, nguyên nhân gốc, tần suất lặp và hiệu quả của biện pháp sửa.

## 9. Sai lầm thường gặp khi đặt mức chấp nhận

| Sai lầm | Vì sao nguy hiểm | Cách điều chỉnh |
|---|---|---|
| “Mọi dữ liệu phải đạt 99%” | Trường khóa và số tiền có hậu quả khác trường mô tả | Đặt ngưỡng theo **rule × mục đích** |
| Lấy trung bình sáu chiều chất lượng | Điểm cao che khuất một lỗi chí mạng | Áp dụng cổng chặn độc lập cho rủi ro cao |
| Chỉ tính tỷ lệ mà không đếm dòng và giá trị tiền | Tỷ lệ thấp vẫn có thể là hàng nghìn khách hàng hoặc số tiền lớn | Lưu **số lượng, tỷ lệ, giá trị ảnh hưởng** và phân khúc |
| Xem batch rỗng như không có lỗi | Pipeline ngừng gửi dữ liệu vẫn được PASS | Kiểm tra số dòng, kỳ vọng nạp, heartbeat và `NULL` metric |
| Chỉ đo giá trị hợp lệ về định dạng | Số tiền “đẹp” vẫn có thể sai thực tế | Đối chiếu chứng từ/nguồn độc lập, kiểm tra logic nghiệp vụ |
| Tự nới ngưỡng khi hệ thống nhiều cảnh báo | Che giấu việc chất lượng đang suy giảm | Điều tra nguyên nhân; thay đổi qua quy trình phê duyệt |
| Loại bản ghi lỗi không ghi nhận | Báo cáo bị thiên lệch mà người dùng không biết | Theo dõi quarantine, số dòng loại, tác động và lineage |

## 10. Bài thực hành

Một đội dữ liệu cung cấp ba sản phẩm từ cùng batch **50.000 dòng đơn hàng**:

1. **Báo cáo doanh thu phải trả cho đối tác.**
2. **Dashboard tổng số đơn theo giờ.**
3. **Bảng phân tích khám phá tỷ lệ mua lại của khách hàng.**

Kết quả profiling: **4** dòng trùng `order_id` (số dòng dư), **0** dòng sai `status`, **0** dòng thiếu `amount_vnd`, **60** dòng thiếu `customer_id` và `p95` độ trễ là **7 phút**. Đối soát với sổ thanh toán có **2** đơn sai số tiền. Dashboard yêu cầu độ trễ `p95 ≤ 10 phút`; phân tích khám phá cho phép thiếu `customer_id ≤ 0,2%`, miễn là có báo cáo phân bố nhóm bị thiếu.

Hãy thực hiện:

1. Tính tỷ lệ trùng khóa và thiếu mã khách hàng.
2. Chỉ ra quy tắc nào cần `BLOCK` cho báo cáo doanh thu và dashboard tổng số đơn.
3. Đề xuất cách sử dụng có điều kiện cho bảng phân tích khám phá, đồng thời nêu một nguy cơ khi loại dòng lỗi.
4. Đề xuất thêm ít nhất hai thông tin phải lưu cùng quyết định gate để có thể kiểm toán.

### Đáp án tham khảo

- Tỷ lệ **dòng khóa trùng dư** = `4 / 50.000 × 100 = 0,008%`; tỷ lệ thiếu `customer_id` = `60 / 50.000 × 100 = 0,12%`. Đây là hai chỉ số có mẫu số và định nghĩa rõ, không phải điểm chất lượng chung.
- **Báo cáo doanh thu phải BLOCK** vì có khóa trùng và hai đơn không khớp số tiền; ngưỡng cho tiền và khóa trong nghiệp vụ thanh toán phải được xác nhận và kiểm tra chặt. **Dashboard tổng số đơn cũng phải BLOCK** hoặc dùng tập dữ liệu đã sửa, vì khóa trùng làm số đơn có thể bị đếm hai lần; `p95` 7 phút đạt ngưỡng riêng nhưng không bù cho lỗi đếm.
- **Phân tích khám phá** có thể dùng tập con đã xử lý trùng khóa và loại hoặc gắn cờ **60** dòng thiếu mã khách hàng; tỷ lệ 0,12% nằm dưới ngưỡng minh họa 0,2%. Tuy nhiên, cần công bố số lượng bị loại, cách chọn bản ghi khi trùng và so sánh tỷ lệ thiếu giữa các nhóm. Nếu nhóm khách hàng ít hoạt động bị thiếu mã nhiều hơn, ước lượng tỷ lệ mua lại có thể bị **thiên lệch** dù tỷ lệ thiếu tổng thể thấp. Không dùng những đơn sai tiền để tính chỉ số tiền nếu chưa xử lý.
- Cần lưu ít nhất: **`batch_id`**, **policy version**, bộ chỉ số và giá trị đo, người phê duyệt, thời gian, phạm vi consumer, lý do ngoại lệ (nếu có), bản ghi lỗi/quarantine và liên kết tới run xử lý.

## 11. Tổng kết kiến thức

Mức chấp nhận chất lượng dữ liệu là **hợp đồng giữa rủi ro và mục đích sử dụng**, được thể hiện bằng quy tắc và chỉ số đo được. Quy trình đầy đủ là **xác định quyết định được hỗ trợ → phân tích hậu quả lỗi → chọn chiều và chỉ số chất lượng → đặt ngưỡng, mẫu số và phạm vi → đánh giá PASS/WARN/BLOCK → xử lý, giám sát và đánh giá lại**. Một tỷ lệ “đẹp” chỉ hữu ích khi người sử dụng biết nó đo gì, bỏ qua lỗi nào và hậu quả nào vẫn còn.
