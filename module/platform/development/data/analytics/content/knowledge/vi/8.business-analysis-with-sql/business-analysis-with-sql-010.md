# Kiểm chứng truy vấn bằng đơn hủy, thanh toán nhiều lần và giao dịch đến muộn

## Mục tiêu học tập

Một truy vấn SQL có thể chạy thành công, trả số đẹp và vẫn **sai về nghiệp vụ**. Ba tình huống đặc biệt dễ làm sai báo cáo giao dịch là **đơn bị hủy**, **một đơn có nhiều sự kiện thanh toán** và **giao dịch xảy ra trong kỳ nhưng đến kho dữ liệu sau kỳ báo cáo**. Muốn kiểm chứng truy vấn, cần chuẩn bị những trường hợp này thành **dữ liệu thử có kết quả mong đợi**, sau đó đối soát số đếm, số tiền, thời gian và ý nghĩa của từng dòng kết quả.

Sau bài học, bạn có thể:

1. Viết câu hỏi phân tích đủ rõ để phân biệt **đơn được tạo**, **đơn hoàn tất**, **tiền thu thành công**, **tiền hoàn trả** và **dòng tiền ròng**.
2. Đọc grain và quan hệ giữa bảng đơn hàng với lịch sử lần thử thanh toán, nhận diện lỗi **nhân dòng sau JOIN**.
3. Xử lý đúng một đơn **bị hủy nhưng từng có khoản thu**, một đơn **thanh toán thất bại rồi thử lại**, và một đơn **được thanh toán bằng nhiều khoản hợp lệ**.
4. Phân biệt thời điểm giao dịch xảy ra (**event time**) với thời điểm kho nhận bản ghi (**ingestion time**), so sánh báo cáo tại hai mốc chốt dữ liệu.
5. Xây dựng truy vấn PostgreSQL tự đối soát và bảng kiểm thử có kết quả dự kiến, kèm các điều kiện không được tự suy luận.

Bài học thuộc chương **Bài toán kinh doanh với SQL** trong **DATA_ANALYTICS**. Một tập kết quả đã kiểm chứng có thể được dùng tiếp trong Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo. Nếu dữ liệu SQL sai vì thiếu các trường hợp biên, các kết luận sau đó cũng có thể sai.

## 1. Bắt đầu từ câu hỏi kinh doanh, không bắt đầu từ `SUM`

Giả sử nhóm vận hành một nền tảng cho thuê cần báo cáo hoạt động tháng **11/2026**, theo múi giờ `Asia/Ho_Chi_Minh`. Người quản lý hỏi:

> “Tháng 11 có bao nhiêu đơn hoàn tất, giá trị những đơn đó bao nhiêu, và thực tế trong tháng đã thu ròng được bao nhiêu tiền? Hãy bảo đảm đơn hủy, thử thanh toán lại và các giao dịch đến muộn không làm sai số.”

Ba câu hỏi được tách ra như sau:

| Câu hỏi cần trả lời | Đơn vị tính (grain) | Mốc thời gian | Định nghĩa minh họa |
|---|---|---|---|
| **A. Có bao nhiêu đơn được tạo và hoàn tất?** | Một `order_id` | `orders.created_at` trong tháng 11 | Đếm tất cả đơn được tạo; trong đó đếm đơn có trạng thái cuối `completed`. |
| **B. Tổng giá trị danh nghĩa của đơn hoàn tất?** | Một `order_id` | Cùng tập đơn được tạo tháng 11 | Cộng `order_amount_vnd` **một lần/đơn** khi trạng thái cuối `completed`. |
| **C. Dòng tiền thanh toán ròng phát sinh trong tháng?** | Một sự kiện thu hoặc hoàn tiền hợp lệ | `payment_events.occurred_at` trong tháng 11 | Tổng khoản **thu thành công** trừ tổng khoản **hoàn tiền thành công**, tính theo sự kiện tiền. |

Đây là **ba chỉ số khác nhau**, không bắt buộc cho cùng kết quả:

- Đơn tạo ngày 30/11 có thể hoàn tất thanh toán ngày **01/12**: thuộc cohort đơn tạo tháng 11 nhưng tiền thu thuộc tháng 12.
- Một đơn đã thu tiền có thể bị hủy rồi **hoàn tiền**: khoản thu và khoản hoàn cần được phản ánh trong sổ sự kiện, nhưng đơn đó không còn là đơn hoàn tất.
- Một đơn có thể phải thử thanh toán hai lần: **số lần thử không phải số đơn**. Một đơn cũng có thể thu bằng hai khoản thành công hợp lệ: **không thể tùy tiện lấy một khoản duy nhất**.

**Phạm vi quan trọng:** Bài học dùng một ảnh chụp **trạng thái đơn cuối cùng** để tính A và B. Nếu quản lý muốn biết chính xác “trạng thái đơn tại 12:00 ngày 01/12”, một bảng chỉ giữ trạng thái hiện tại sẽ **không đủ**; cần lịch sử trạng thái hoặc snapshot theo thời điểm. Còn chỉ số C sẽ được so sánh tại hai mốc nhập kho, với giả định sự kiện thanh toán dạng **append-only** và thời điểm nhập kho bất biến.

Các số liệu và lược đồ dưới đây **hoàn toàn giả định để học tập**. Đơn vị tiền là **VND**; giá trị đơn chưa phải doanh thu kế toán, vì có thể cần thêm quy tắc về thuế, phí, ghi nhận nghĩa vụ và hoàn trả.

## 2. Đọc lược đồ và chốt grain

Giả định có hai nguồn:

| Bảng | Một dòng đại diện cho | Khóa dự kiến | Trường trọng yếu |
|---|---|---|---|
| `orders` | Một đơn đặt thuê, với trạng thái cuối trong ảnh chụp hiện tại | `order_id` | `created_at`, `order_status`, `order_amount_vnd` |
| `payment_events` | Một sự kiện lần thử **thu tiền** hoặc một sự kiện **hoàn tiền** | `event_id` | `order_id`, `event_type`, `event_status`, `amount_vnd`, `occurred_at`, `ingested_at` |

Quan hệ dự kiến: **một đơn có 0, 1 hoặc nhiều sự kiện thanh toán**. Sự kiện `charge` là một lần thử thu tiền; chỉ `event_status = 'succeeded'` mới là khoản thu được ghi nhận. Sự kiện `refund` có `amount_vnd` **dương** nhưng được **trừ** khi tính dòng tiền ròng; sự kiện hoàn tiền thất bại không được trừ.

```mermaid
erDiagram
    ORDERS ||--o{ PAYMENT_EVENTS : has
    ORDERS {
        text order_id PK
        timestamptz created_at
        text order_status
        numeric order_amount_vnd
    }
    PAYMENT_EVENTS {
        text event_id PK
        text order_id FK
        text event_type
        text event_status
        numeric amount_vnd
        timestamptz occurred_at
        timestamptz ingested_at
    }
```

**Không đánh đồng “một dòng thanh toán” với “một đơn”.** Cũng không được mặc định mọi lần thanh toán thành công đều là giao dịch thu tiền mới: trong hệ thống thật, một nhà cung cấp thanh toán có thể gửi **lặp webhook** cho cùng một giao dịch. Cần xác minh định danh sự kiện và định danh **giao dịch tiền duy nhất** trước khi tổng hợp. Bộ dữ liệu minh họa này giả định mỗi dòng đã là **một sự kiện nghiệp vụ độc nhất**, không có webhook trùng.

### 2.1. Sáu đơn được tạo trong tháng 11/2026

| Đơn | Thời điểm tạo (UTC+07) | Trạng thái cuối | Giá trị đơn (VND) | Diễn giải |
|---|---|---|---:|---|
| O201 | 01/11 08:00 | `cancelled` | 150.000 | Đã thu tiền rồi hoàn đủ tiền sau khi hủy. |
| O202 | 02/11 09:00 | `completed` | 300.000 | Lần thu đầu thất bại, thử lại thành công. |
| O203 | 29/11 23:50 | `completed` | 120.000 | Giao dịch thu tiền tháng 11 nhưng **đến kho ngày 02/12**. |
| O204 | 30/11 23:58 | `completed` | 180.000 | Đơn tạo tháng 11, **thu tiền ngày 01/12**. |
| O205 | 30/11 17:00 | `cancelled` | 90.000 | Hủy trước khi thanh toán, không có sự kiện tiền. |
| O206 | 30/11 21:00 | `completed` | 60.000 | Thanh toán bằng **hai khoản thu hợp lệ**: 20.000 + 40.000. |

**Mốc đối soát của bảng đơn:** Tổng **6** đơn được tạo; **4** đơn `completed`; **2** đơn `cancelled`. Tổng giá trị đơn hoàn tất bằng:

```text
O202 300.000 + O203 120.000 + O204 180.000 + O206 60.000
= 660.000 VND
```

Đây là giá trị danh nghĩa của **bốn đơn được tạo trong tháng 11 và có trạng thái cuối hoàn tất**. Nó không được tự gọi là tiền thu trong tháng 11.

### 2.2. Tám sự kiện thanh toán

Tất cả các mốc ở bảng này theo **giờ Việt Nam (UTC+07)**. Cột `amount_vnd` luôn dương; loại sự kiện quyết định cộng hay trừ. `occurred_at` được giả định là thời điểm sự kiện tài chính **được hệ thống thanh toán xác nhận**, không phải đồng hồ thiếu tin cậy của thiết bị người dùng.

| Event | Đơn | Loại | Kết quả | Số tiền (VND) | Xảy ra | Nhập kho |
|---|---|---|---|---:|---|---|
| P01 | O201 | `charge` | `succeeded` | 150.000 | 01/11 08:05 | 01/11 08:06 |
| P02 | O201 | `refund` | `succeeded` | 150.000 | 03/11 11:00 | 03/11 11:01 |
| P03 | O202 | `charge` | `failed` | 300.000 | 02/11 09:02 | 02/11 09:03 |
| P04 | O202 | `charge` | `succeeded` | 300.000 | 02/11 09:06 | 02/11 09:07 |
| P05 | O203 | `charge` | `succeeded` | 120.000 | **29/11 23:55** | **02/12 09:00** |
| P06 | O204 | `charge` | `succeeded` | 180.000 | **01/12 00:05** | 01/12 00:06 |
| P07 | O206 | `charge` | `succeeded` | 20.000 | 30/11 21:05 | 30/11 21:06 |
| P08 | O206 | `charge` | `succeeded` | 40.000 | 30/11 21:07 | 30/11 21:08 |

Bảng có **8 sự kiện**: **7** sự kiện `succeeded` (gồm 6 khoản thu và 1 khoản hoàn), **1** lần thử thu thất bại. Các trường hợp cần kiểm chứng:

- **O201:** Có `charge` thành công và `refund` thành công cùng 150.000 VND; **dòng tiền ròng của đơn bằng 0**, nhưng **không** được đếm vào đơn `completed`.
- **O202:** Có hai lần thử `charge`, chỉ **một lần thành công**; số tiền thực thu 300.000 VND, **không phải 600.000 VND**.
- **O203:** Khoản thu xảy ra tháng 11 nhưng đến kho sau thời điểm chốt báo cáo sớm.
- **O204:** Đơn tạo cuối tháng 11 nhưng khoản thu phát sinh tháng 12; không được đưa 180.000 vào **tiền thu theo sự kiện của tháng 11**.
- **O205:** Không có sự kiện tiền; `LEFT JOIN` từ đơn sang thanh toán phải giữ đơn này.
- **O206:** Hai khoản thu thành công **khác nhau, đều hợp lệ**, có tổng 60.000 VND; không được lấy `MAX(amount_vnd) = 40.000`, cũng không đếm thành hai đơn.

### 2.3. Các giá trị kỳ vọng trước khi viết truy vấn

| Đại lượng | Kết quả đúng theo ví dụ |
|---|---:|
| Đơn tạo trong tháng 11 | **6** |
| Đơn có trạng thái cuối `completed` | **4** |
| Đơn có trạng thái cuối `cancelled` | **2** |
| Giá trị danh nghĩa của đơn `completed` tạo tháng 11 | **660.000 VND** |
| Tổng khoản `charge` thành công **xảy ra trong tháng 11** | **630.000 VND** |
| Tổng `refund` thành công **xảy ra trong tháng 11** | **150.000 VND** |
| **Dòng tiền ròng theo sự kiện tháng 11**, sau khi tất cả event đã đến | **480.000 VND** |
| Dòng tiền ròng tháng 11 **kho biết tại 01/12 12:00** | **360.000 VND** |
| Khoản `charge` thành công **xảy ra tháng 12** từ O204 | **180.000 VND** |

Đối soát tiền thu tháng 11 sau khi dữ liệu đã đủ:

```text
Thu thành công tháng 11:
  150.000 (O201)
+ 300.000 (O202)
+ 120.000 (O203)
+  20.000 (O206)
+  40.000 (O206)
= 630.000 VND

Hoàn thành công tháng 11:
  150.000 (O201)

Ròng tháng 11 = 630.000 - 150.000 = 480.000 VND
```

Không gộp số tiền danh nghĩa 660.000 VND của **đơn tạo trong tháng** với tiền thu ròng 480.000 VND của **sự kiện tiền xảy ra trong tháng**: chúng có **khác phạm vi thời gian, khác đơn vị và khác cách ghi nhận**.

## 3. Ba truy vấn dễ sai và cách nhận diện

### 3.1. Đơn hủy: đếm mọi đơn như đơn hoàn tất

```sql
-- Sai nếu câu hỏi là "bao nhiêu đơn hoàn tất".
SELECT
    COUNT(*) AS supposed_completed_orders,
    SUM(order_amount_vnd) AS supposed_completed_value
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

Truy vấn này trả **6 đơn** và tổng giá trị **900.000 VND** (`150 + 300 + 120 + 180 + 90 + 60 = 900` nghìn). Nó đếm cả O201 và O205 đã hủy. Đó có thể là một phép đo hợp lệ nếu tên chỉ số là **tổng số đơn được tạo và tổng giá trị đặt ban đầu**, nhưng **không đúng** với số đơn hoàn tất.

Nếu bảng `orders` có **một dòng/đơn** và chỉ dùng trạng thái cuối đã thống nhất:

```sql
SELECT
    COUNT(*) AS created_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'completed'
    ) AS completed_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'cancelled'
    ) AS cancelled_orders,
    COALESCE(
        SUM(order_amount_vnd) FILTER (
            WHERE order_status = 'completed'
        ),
        0::numeric
    ) AS completed_order_value_vnd
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

Kỳ vọng: `created_orders = 6`, `completed_orders = 4`, `cancelled_orders = 2`, `completed_order_value_vnd = 660000`.

**Giới hạn:** Nếu mục tiêu là **số đơn hoàn tất trong tháng** theo `completed_at`, thì lọc `created_at` không phù hợp. Nếu cần lịch sử “tại ngày chốt”, phải dùng trạng thái theo thời gian, không mặc nhiên dùng `order_status` hiện tại.

### 3.2. Nhiều lần thanh toán: JOIN rồi cộng lại số tiền cấp đơn

Một phép nối như sau sẽ **nhân số dòng của đơn** theo số sự kiện thanh toán:

```sql
-- Sai khi cộng giá trị ĐƠN trên grain SỰ KIỆN thanh toán.
SELECT
    COUNT(DISTINCT o.order_id) AS distinct_completed_orders,
    SUM(o.order_amount_vnd) AS incorrect_completed_value_vnd
FROM orders AS o
LEFT JOIN payment_events AS p
    ON p.order_id = o.order_id
WHERE o.order_status = 'completed'
  AND o.created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

O202 có hai sự kiện và O206 có hai sự kiện; O203 và O204 mỗi đơn có một sự kiện. Kết quả trung gian có **6 dòng** cho **4 đơn**:

| Đơn hoàn tất | Dòng sau JOIN | Số tiền đơn (VND) | Số tiền bị cộng sau JOIN (VND) |
|---|---:|---:|---:|
| O202 | 2 | 300.000 | **600.000** |
| O203 | 1 | 120.000 | 120.000 |
| O204 | 1 | 180.000 | 180.000 |
| O206 | 2 | 60.000 | **120.000** |
| **Tổng** | **6** | **660.000** | **1.020.000 (sai)** |

`COUNT(DISTINCT o.order_id)` có thể trả đúng **4 đơn**, nhưng `SUM(o.order_amount_vnd)` **vẫn sai**. `SUM(DISTINCT o.order_amount_vnd)` cũng **không phải giải pháp tổng quát**, vì hai đơn khác nhau có thể có cùng giá trị và vẫn cần được cộng hai lần.

**Cách phòng tránh:** Tính chỉ số **ở đúng grain**. Nếu chỉ cần số đơn và tổng giá trị đơn, không cần JOIN thanh toán. Nếu cần thêm số lần thử hoặc số tiền thu cho từng đơn, **tổng hợp `payment_events` thành một dòng/`order_id` trước khi JOIN**.

### 3.3. Trộn lần thử thất bại, thu tiền và hoàn tiền

```sql
-- Sai nếu dùng tổng sau làm dòng tiền thu ròng.
SELECT SUM(amount_vnd) AS incorrect_money_vnd
FROM payment_events
WHERE event_status = 'succeeded';
```

Trên **toàn bộ tám sự kiện**, kết quả sai là **960.000 VND**: nó coi khoản `refund` thành công 150.000 là tiền cộng vào thay vì trừ ra, và cũng gồm khoản thu tháng 12 của O204. Nếu bỏ lọc trạng thái `succeeded`, còn cộng nhầm khoản thử thất bại 300.000.

Phân biệt:

```text
Tổng charge thành công mọi ngày = 810.000 VND
Tổng refund thành công mọi ngày = 150.000 VND
Net payment events mọi ngày   = 660.000 VND

Net payment events tháng 11  = 480.000 VND
```

Tổng tiền ròng **mọi ngày** tình cờ bằng tổng giá trị đơn hoàn tất 660.000 VND trong bộ ví dụ. Sự bằng nhau này **không chứng minh hai chỉ số có thể thay thế nhau**: một chỉ số dựa trên tiền thu/hoàn theo **ngày dòng tiền**, chỉ số còn lại dựa trên **đơn được tạo trong tháng và trạng thái cuối**. Trong dữ liệu thực, hoàn tiền ngoài kỳ, thanh toán từng phần, phí và điều chỉnh có thể làm chúng khác nhau.

## 4. Truy vấn đúng: tổng hợp tiền về một dòng/đơn

Giả sử đã xác minh mỗi `event_id` là một sự kiện tiền riêng, duy nhất, không phải thông báo trùng từ nhà cung cấp thanh toán. Dùng `GROUP BY order_id` trước khi nối:

```sql
WITH payment_by_order AS (
    SELECT
        order_id,
        COUNT(*) FILTER (
            WHERE event_type = 'charge'
        ) AS charge_attempts,
        COUNT(*) FILTER (
            WHERE event_type = 'charge'
              AND event_status = 'succeeded'
        ) AS successful_charges,
        COALESCE(
            SUM(amount_vnd) FILTER (
                WHERE event_type = 'charge'
                  AND event_status = 'succeeded'
            ),
            0::numeric
        ) AS captured_vnd,
        COALESCE(
            SUM(amount_vnd) FILTER (
                WHERE event_type = 'refund'
                  AND event_status = 'succeeded'
            ),
            0::numeric
        ) AS refunded_vnd
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_status,
    o.order_amount_vnd,
    COALESCE(p.charge_attempts, 0) AS charge_attempts,
    COALESCE(p.successful_charges, 0) AS successful_charges,
    COALESCE(p.captured_vnd, 0) AS captured_vnd,
    COALESCE(p.refunded_vnd, 0) AS refunded_vnd,
    COALESCE(p.captured_vnd, 0)
      - COALESCE(p.refunded_vnd, 0) AS net_payment_vnd
FROM orders AS o
LEFT JOIN payment_by_order AS p
    ON p.order_id = o.order_id
WHERE o.created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY o.order_id;
```

**Grain của `payment_by_order`:** một dòng/đơn có sự kiện thanh toán. **Grain của kết quả cuối:** một dòng/đơn tạo trong tháng 11, kể cả O205 không có thanh toán, nhờ `LEFT JOIN`.

Kết quả dự kiến sau khi **mọi sự kiện của bộ ví dụ đã đến kho**:

| Đơn | Trạng thái | Số lần thử thu | Số lần thu thành công | Thu (VND) | Hoàn (VND) | Ròng (VND) |
|---|---|---:|---:|---:|---:|---:|
| O201 | `cancelled` | 1 | 1 | 150.000 | 150.000 | **0** |
| O202 | `completed` | 2 | 1 | 300.000 | 0 | **300.000** |
| O203 | `completed` | 1 | 1 | 120.000 | 0 | **120.000** |
| O204 | `completed` | 1 | 1 | 180.000 | 0 | **180.000** |
| O205 | `cancelled` | 0 | 0 | 0 | 0 | **0** |
| O206 | `completed` | 2 | 2 | 60.000 | 0 | **60.000** |

Đối với O202, **2 lần thử nhưng chỉ 1 thành công**. Đối với O206, **2 khoản thu thành công hợp lệ**. Phép tổng hợp theo đơn phân biệt được hai trường hợp này.

**Quan trọng:** Truy vấn trên **không lọc thời điểm `occurred_at`** nên tổng hợp toàn bộ sự kiện tiền đã có của từng đơn, kể cả khoản thu tháng 12 của O204. Nó phục vụ **đối soát ở cấp đơn**, **không phải** truy vấn trả lời “dòng tiền xảy ra trong tháng 11”. Để tính chỉ số theo kỳ dòng tiền, cần lọc chính `occurred_at` và quan tâm `ingested_at` như phần sau.

## 5. Giao dịch đến muộn: cùng một tháng nghiệp vụ, hai ảnh chụp khác nhau

Sự kiện **P05 của O203**:

```text
Thời điểm charge thành công (occurred_at): 29/11/2026 23:55 +07
Thời điểm vào kho (ingested_at):           02/12/2026 09:00 +07
Độ trễ nhập kho:                          57 giờ 05 phút
```

Mọi thời điểm này được hiểu là **instant có offset rõ ràng**. Không tính tháng từ `ingested_at` nếu câu hỏi là **dòng tiền phát sinh theo sự kiện thanh toán**.

Đặt hai mốc chốt:

- **Ảnh chụp sớm:** `01/12/2026 12:00+07` — P05 **chưa đến kho**.
- **Ảnh chụp muộn:** `03/12/2026 12:00+07` — P05 **đã đến kho**.

Giả định các bản ghi là **append-only** và `ingested_at` bất biến; việc lọc `ingested_at < as_of` khi đó mô phỏng những sự kiện mà kho đã nhận tại thời điểm chốt. Nếu có UPSERT, sửa/xóa bản ghi hoặc ghi đè `ingested_at`, cách lọc này **không tái hiện đầy đủ lịch sử**; cần snapshot bất biến, lịch sử thay đổi hoặc cơ chế time travel.

### 5.1. Truy vấn khoản thu, hoàn và ròng theo event time tại một snapshot

```sql
-- PostgreSQL: đổi as_of để so báo cáo ở hai thời điểm chốt.
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-01 12:00:00+07' AS as_of,
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS period_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS period_end
),
payment_month AS (
    SELECT
        COALESCE(
            SUM(p.amount_vnd) FILTER (
                WHERE p.event_type = 'charge'
                  AND p.event_status = 'succeeded'
            ),
            0::numeric
        ) AS gross_captured_vnd,
        COALESCE(
            SUM(p.amount_vnd) FILTER (
                WHERE p.event_type = 'refund'
                  AND p.event_status = 'succeeded'
            ),
            0::numeric
        ) AS refunded_vnd
    FROM payment_events AS p
    CROSS JOIN params AS t
    WHERE p.occurred_at >= t.period_start
      AND p.occurred_at <  t.period_end
      AND p.ingested_at <  t.as_of
)
SELECT
    gross_captured_vnd,
    refunded_vnd,
    gross_captured_vnd - refunded_vnd AS net_payment_vnd
FROM payment_month;
```

| Snapshot | Thu thành công tháng 11 | Hoàn thành công tháng 11 | Ròng tháng 11 |
|---|---:|---:|---:|
| **01/12 12:00** | **510.000** | **150.000** | **360.000** |
| **03/12 12:00** | **630.000** | **150.000** | **480.000** |
| Chênh lệch do P05 đến muộn | +120.000 | 0 | **+120.000** |

P05 phát sinh tháng 11 nên khi đến muộn, số tiền của **tháng 11** được cập nhật thêm 120.000 VND. **Không** đưa P05 vào tháng 12 chỉ vì `ingested_at` là 02/12. Ngược lại, P06 của O204 **thực sự phát sinh vào 01/12** nên **không** thuộc tiền thu tháng 11, dù đơn được tạo ngày 30/11.

### 5.2. Thời điểm tạo đơn, thời điểm thu tiền và thời điểm nhập kho

| Câu hỏi | Cột thời gian | Đơn/sự kiện làm rõ khác biệt |
|---|---|---|
| “Những đơn nào được **tạo trong tháng 11**?” | `orders.created_at` | O204 nằm trong cohort tháng 11. |
| “Tiền nào **thu thành công trong tháng 11**?” | `payment_events.occurred_at` | P06 thu 01/12 nên **không** thuộc tháng 11. |
| “Kho **nhận bao nhiêu bản ghi trong tháng 12**?” | `payment_events.ingested_at` | P05 là bản ghi nhận tháng 12 nhưng xảy ra tháng 11. |
| “Báo cáo **biết gì tại 01/12 12:00**?” | Event time **kèm** điều kiện `ingested_at < as_of` | P05 chưa nằm trong ảnh chụp sớm. |

Để nhóm theo **tháng Việt Nam** trong PostgreSQL, với `occurred_at` kiểu `timestamptz`:

```sql
SELECT
    DATE_TRUNC(
        'month',
        occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS payment_month_vn,
    event_type,
    COUNT(*) AS events
FROM payment_events
WHERE occurred_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
GROUP BY 1, 2
ORDER BY 1, 2;
```

Điều kiện lọc dùng **khoảng nửa mở** theo giờ Việt Nam. `AT TIME ZONE 'Asia/Ho_Chi_Minh'` được áp dụng **trước khi lấy tháng**. Truy vấn này **đếm sự kiện theo loại**, chưa lọc trạng thái thành công; vì vậy không được gọi trực tiếp kết quả của nó là tổng số đơn thanh toán thành công.

### 5.3. Khi nào coi dữ liệu tháng đã đầy đủ?

Một báo cáo tháng 11 chỉ nên được gọi **đã chốt** nếu có cơ sở xác minh: các nguồn đã nạp đủ, xử lý độ trễ, đối soát với giao dịch gốc, kiểm tra cả những khoản hoàn/điều chỉnh đến muộn và thống nhất chính sách khóa kỳ hoặc tái tính.

**Một phân vị độ trễ `p95` không chứng minh 100% dữ liệu đã đến.** Cũng không thể đo tỷ lệ sự kiện không bao giờ đến chỉ bằng bảng những sự kiện đã nhận. Với dữ liệu tiền, nên đối soát thêm với sổ giao dịch từ nhà cung cấp thanh toán hoặc hệ thống ghi sổ đáng tin cậy.

## 6. Truy vấn PostgreSQL tự chứa để kiểm chứng số liệu

Đoạn dưới đây tạo chính **6 đơn và 8 sự kiện** từ ví dụ bằng `VALUES`, sau đó trả các KPI đơn theo trạng thái cuối và dòng tiền tháng 11 theo **hai mốc chốt**. Không cần tạo bảng hoặc sửa dữ liệu thật để đọc và kiểm tra logic. Các con số thời gian đều có offset `+07`.

```sql
WITH
orders (order_id, created_at, order_status, order_amount_vnd) AS (
    VALUES
        ('O201', TIMESTAMPTZ '2026-11-01 08:00:00+07',
            'cancelled', 150000::numeric),
        ('O202', TIMESTAMPTZ '2026-11-02 09:00:00+07',
            'completed', 300000::numeric),
        ('O203', TIMESTAMPTZ '2026-11-29 23:50:00+07',
            'completed', 120000::numeric),
        ('O204', TIMESTAMPTZ '2026-11-30 23:58:00+07',
            'completed', 180000::numeric),
        ('O205', TIMESTAMPTZ '2026-11-30 17:00:00+07',
            'cancelled', 90000::numeric),
        ('O206', TIMESTAMPTZ '2026-11-30 21:00:00+07',
            'completed', 60000::numeric)
),
payment_events (
    event_id, order_id, event_type, event_status,
    amount_vnd, occurred_at, ingested_at
) AS (
    VALUES
        ('P01', 'O201', 'charge', 'succeeded', 150000::numeric,
            TIMESTAMPTZ '2026-11-01 08:05:00+07',
            TIMESTAMPTZ '2026-11-01 08:06:00+07'),
        ('P02', 'O201', 'refund', 'succeeded', 150000::numeric,
            TIMESTAMPTZ '2026-11-03 11:00:00+07',
            TIMESTAMPTZ '2026-11-03 11:01:00+07'),
        ('P03', 'O202', 'charge', 'failed', 300000::numeric,
            TIMESTAMPTZ '2026-11-02 09:02:00+07',
            TIMESTAMPTZ '2026-11-02 09:03:00+07'),
        ('P04', 'O202', 'charge', 'succeeded', 300000::numeric,
            TIMESTAMPTZ '2026-11-02 09:06:00+07',
            TIMESTAMPTZ '2026-11-02 09:07:00+07'),
        ('P05', 'O203', 'charge', 'succeeded', 120000::numeric,
            TIMESTAMPTZ '2026-11-29 23:55:00+07',
            TIMESTAMPTZ '2026-12-02 09:00:00+07'),
        ('P06', 'O204', 'charge', 'succeeded', 180000::numeric,
            TIMESTAMPTZ '2026-12-01 00:05:00+07',
            TIMESTAMPTZ '2026-12-01 00:06:00+07'),
        ('P07', 'O206', 'charge', 'succeeded', 20000::numeric,
            TIMESTAMPTZ '2026-11-30 21:05:00+07',
            TIMESTAMPTZ '2026-11-30 21:06:00+07'),
        ('P08', 'O206', 'charge', 'succeeded', 40000::numeric,
            TIMESTAMPTZ '2026-11-30 21:07:00+07',
            TIMESTAMPTZ '2026-11-30 21:08:00+07')
),
snapshots (as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-01 12:00:00+07'),
        (TIMESTAMPTZ '2026-12-03 12:00:00+07')
),
order_kpis AS (
    -- Chỉ số dùng trạng thái CUỐI trong bộ đơn giả định,
    -- KHÔNG tái dựng trạng thái đơn tại từng as_of.
    SELECT
        COUNT(*) AS created_orders,
        COUNT(*) FILTER (
            WHERE order_status = 'completed'
        ) AS completed_orders,
        COUNT(*) FILTER (
            WHERE order_status = 'cancelled'
        ) AS cancelled_orders,
        COALESCE(
            SUM(order_amount_vnd) FILTER (
                WHERE order_status = 'completed'
            ), 0::numeric
        ) AS completed_order_value_vnd
    FROM orders
    WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
),
monthly_money_at_snapshot AS (
    SELECT
        s.as_of,
        COALESCE(
            SUM(CASE
                WHEN e.event_type = 'charge'
                 AND e.event_status = 'succeeded'
                    THEN e.amount_vnd
                ELSE 0
            END), 0::numeric
        ) AS captured_vnd,
        COALESCE(
            SUM(CASE
                WHEN e.event_type = 'refund'
                 AND e.event_status = 'succeeded'
                    THEN e.amount_vnd
                ELSE 0
            END), 0::numeric
        ) AS refunded_vnd
    FROM snapshots AS s
    LEFT JOIN payment_events AS e
        ON e.occurred_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
       AND e.occurred_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
       AND e.ingested_at < s.as_of
    GROUP BY s.as_of
)
SELECT
    m.as_of AT TIME ZONE 'Asia/Ho_Chi_Minh' AS snapshot_vn,
    o.created_orders,
    o.completed_orders,
    o.cancelled_orders,
    o.completed_order_value_vnd,
    m.captured_vnd,
    m.refunded_vnd,
    m.captured_vnd - m.refunded_vnd AS net_payment_vnd
FROM monthly_money_at_snapshot AS m
CROSS JOIN order_kpis AS o
ORDER BY m.as_of;
```

Kết quả mong đợi của **một lần chạy trên dữ liệu giả định**:

| `snapshot_vn` | `created_orders` | `completed_orders` | `cancelled_orders` | `completed_order_value_vnd` | `captured_vnd` | `refunded_vnd` | `net_payment_vnd` |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-01 12:00 | 6 | 4 | 2 | 660.000 | 510.000 | 150.000 | **360.000** |
| 2026-12-03 12:00 | 6 | 4 | 2 | 660.000 | 630.000 | 150.000 | **480.000** |

**Vì sao hai hàng có cùng số đơn?** `order_kpis` chỉ dùng bảng đơn giả định chứa **trạng thái cuối** và không có cột lịch sử trạng thái; các trường đơn được lặp lại nhằm đối chiếu giữa hai mốc. Chỉ hai trường `captured_vnd` và `net_payment_vnd` thay đổi theo **sự kiện tiền đã đến kho tại từng snapshot**. Trong hệ thống thực, **không được gọi `completed_orders = 4` là “số đơn hoàn tất đã biết tại snapshot sớm”** khi chưa có lịch sử đơn tương ứng.

Để đưa ví dụ sang dữ liệu thật, cần **bỏ các CTE `VALUES`** và thay bằng nguồn đã kiểm tra, giữ nguyên các ràng buộc grain, trạng thái, loại sự kiện, thời gian và chất lượng. Đây là một **bộ kiểm thử logic**, không phải lý do bỏ qua đối soát nguồn.

## 7. Thiết kế bộ kiểm thử SQL theo trường hợp biên

Thay vì chỉ kiểm tra tổng cuối, hãy tạo **ma trận kiểm thử**: đầu vào có trường hợp bất thường nào, kết quả nào **phải đúng**, truy vấn nào dễ làm sai và kiểm tra ở cấp nào.

| Ca kiểm thử | Kết quả cần xác minh | Lỗi mà ca này bắt được |
|---|---|---|
| **O201 – hủy sau thu, hoàn đủ** | Không tính vào đơn `completed`; thu 150.000, hoàn 150.000, ròng **0**. | Đếm mọi đơn là thành công; coi hoàn tiền là thu dương. |
| **O202 – thất bại rồi thành công** | 1 đơn hoàn tất, **2** lần thử, **1** khoản thu thành công 300.000. | Đếm lần thử như đơn; cộng cả lần thử thất bại. |
| **O203 – tiền đến kho muộn** | Tính 120.000 cho **tháng 11** sau khi event đến; ảnh chụp 01/12 12:00 chưa biết khoản này. | Nhóm theo `ingested_at`; báo tháng 11 giảm giả vì chưa đủ dữ liệu. |
| **O204 – tạo đơn tháng 11, thu tháng 12** | Có trong giá trị đơn hoàn tất tạo tháng 11; **không** trong dòng tiền tháng 11. | Dùng ngày tạo đơn thay cho ngày phát sinh khoản thu. |
| **O205 – hủy, không có sự kiện tiền** | Đơn vẫn xuất hiện khi `LEFT JOIN`; khoản thu/hoàn đều 0. | `INNER JOIN` loại mất đơn không có thanh toán. |
| **O206 – hai khoản thu hợp lệ** | 1 đơn, **2** lần thu thành công, thu tổng **60.000**. | Chỉ lấy một khoản; SUM giá trị đơn sau JOIN bị nhân đôi. |
| **P03 – lần thu thất bại** | Không cộng 300.000 vào khoản thu thành công. | Chỉ lọc `event_type = 'charge'` mà quên trạng thái. |
| **P02 – hoàn tiền** | Trừ 150.000 khi tính ròng tháng 11. | Cộng mọi `succeeded` như doanh thu. |

### 7.1. Các truy vấn audit nguồn cần có

Ví dụ PostgreSQL trên các bảng thật cùng schema:

```sql
-- 1. Đơn bị trùng khóa: phải trả 0 dòng nếu grain là một dòng/đơn.
SELECT order_id, COUNT(*) AS row_count
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 2. Sự kiện bị trùng khóa: phải trả 0 dòng
-- nếu event_id thực sự định danh từng sự kiện nghiệp vụ.
SELECT event_id, COUNT(*) AS row_count
FROM payment_events
GROUP BY event_id
HAVING COUNT(*) > 1;

-- 3. Thanh toán không liên kết được với đơn nguồn.
SELECT p.event_id, p.order_id
FROM payment_events AS p
LEFT JOIN orders AS o
    ON o.order_id = p.order_id
WHERE p.order_id IS NULL
   OR o.order_id IS NULL;

-- 4. Thời gian nhập kho trước thời gian xảy ra:
-- cần điều tra múi giờ, đồng hồ nguồn, backfill và semantics.
SELECT event_id, occurred_at, ingested_at
FROM payment_events
WHERE occurred_at IS NULL
   OR ingested_at IS NULL
   OR ingested_at < occurred_at;

-- 5. Thông tin ngoài miền nghiệp vụ cho phép.
SELECT event_id, event_type, event_status, amount_vnd
FROM payment_events
WHERE event_type IS NULL
   OR event_type NOT IN ('charge', 'refund')
   OR event_status IS NULL
   OR event_status NOT IN ('succeeded', 'failed')
   OR amount_vnd IS NULL
   OR amount_vnd <= 0;
```

**Kỳ vọng trong bộ ví dụ:** Các truy vấn kiểm tra này không trả bản ghi bất thường. Trong dữ liệu thật, việc `ingested_at < occurred_at` chưa chắc chứng minh giao dịch giả; có thể là đồng hồ nguồn sai hoặc timestamp được diễn giải sai múi giờ. Cần xác định nguyên nhân trước khi loại bản ghi.

Ngoài `event_id`, hệ thống thanh toán thường cần một **khóa giao dịch từ nhà cung cấp** (`provider_transaction_id` hoặc khóa tương đương) để phát hiện nhiều webhook đại diện cho cùng một giao dịch tiền. Nếu hai dòng có cùng amount và cùng order nhưng là **hai khoản thu riêng biệt** như O206, không được khử chúng chỉ bằng `DISTINCT amount_vnd`. Quy tắc dedupe phải dựa trên **định danh và semantics thực tế**.

### 7.2. Kiểm tra bất biến về số lượng và số tiền

Với bộ ví dụ, một báo cáo được chấp nhận về mặt logic cần thỏa:

```text
Số đơn tạo tháng 11                         = 6
Số đơn completed + số đơn cancelled          = 4 + 2 = 6
Tổng giá trị danh nghĩa đơn completed        = 660.000 VND
Tổng charge thành công xảy ra tháng 11       = 630.000 VND
Tổng refund thành công xảy ra tháng 11       = 150.000 VND
Tiền ròng tháng 11 sau khi dữ liệu đủ        = 480.000 VND
Tiền ròng tháng 11 tại 01/12 12:00           = 360.000 VND
Mức tăng do P05 đến muộn                     = 120.000 VND
O202: số lần thử charge / charge thành công  = 2 / 1
O206: số lần thử charge / charge thành công  = 2 / 2
O201: ròng sau charge và refund              = 0 VND
O205: không có payment event                 = 0
```

Những bất biến này chỉ là **kết quả mong đợi của dữ liệu thử có kiểm soát**. Chúng không có nghĩa mọi dữ liệu thật đều phải có số đơn `completed + cancelled = created`, vì hệ thống thật có thể có thêm `pending`, `failed` hoặc các trạng thái khác. Khi thêm trạng thái mới, phải cập nhật cả **định nghĩa chỉ số và ma trận kiểm thử**.

### 7.3. Kiểm tra đúng grain trước và sau JOIN

Một phương pháp ngắn gọn:

1. Đếm số khóa `order_id` phân biệt trong tập đơn nguồn.
2. Nối bảng tiền vào, đếm **số dòng sau JOIN** và **số `order_id` phân biệt**; ghi nhận các đơn tạo nhiều dòng.
3. Tổng hợp tiền theo `order_id` trước, nối lại và xác minh kết quả **một dòng/đơn**.
4. Đối soát tổng tiền thành công theo **sự kiện** với tổng tiền theo **đơn sau tổng hợp**, nhưng phải dùng **cùng tập sự kiện, cùng kỳ và cùng snapshot**.
5. Kiểm tra riêng các đơn chưa có thanh toán, có khoản hoàn, có nhiều lần thử và có nhiều khoản thu thực sự.

Đừng dùng một phép đối soát tổng tiền **khác kỳ** để kết luận nguồn sai. Ví dụ, `660.000` danh nghĩa đơn tháng 11 và `480.000` dòng tiền tháng 11 khác nhau **theo định nghĩa**, nên chênh lệch ở đây không phải lỗi SQL.

## 8. Đưa kết quả vào kế hoạch phân tích và báo cáo

Sau khi kiểm chứng truy vấn, có thể lập bảng tổng hợp phục vụ quyết định kinh doanh. Nhưng mỗi dòng kết quả cần công bố **grain, kỳ, múi giờ, thời điểm chốt và chính sách trạng thái**.

| Trường trong báo cáo | Ví dụ đặc tả |
|---|---|
| `metric_name` | `created_orders`, `completed_orders`, `completed_order_value_vnd`, `net_payment_vnd` |
| `grain` | Một dòng/tháng báo cáo đối với bảng KPI; các bảng trung gian lần lượt một dòng/đơn hoặc một dòng/sự kiện tiền |
| `period_start / period_end` | `[2026-11-01 00:00+07, 2026-12-01 00:00+07)` |
| `business_timezone` | `Asia/Ho_Chi_Minh` |
| `business_event_time` | Đơn: `created_at`; dòng tiền: `occurred_at` |
| `data_as_of` | `2026-12-01 12:00+07` hoặc `2026-12-03 12:00+07` |
| `status_policy` | `order_status` ở trạng thái cuối; charge/refund chỉ lấy `succeeded` |
| `deduplication_policy` | Đơn theo `order_id`; sự kiện tiền theo khóa nghiệp vụ đã được xác nhận |
| `maturity / completeness` | Theo dõi độ trễ, backfill và đối soát với hệ thống thanh toán |
| `limitations` | Chưa phải doanh thu kế toán; trạng thái lịch sử đơn cần snapshot riêng nếu phân tích `as-of` |

### 8.1. Ví dụ cách diễn giải cho người quản lý

> “Trong bộ dữ liệu minh họa, có 6 đơn tạo tháng 11, gồm 4 đơn hoàn tất với tổng giá trị danh nghĩa 660.000 VND và 2 đơn hủy. Dòng tiền theo các sự kiện thu và hoàn **xảy ra trong tháng 11** là 480.000 VND sau khi dữ liệu đủ; báo cáo sớm tại 01/12 12:00 chỉ thấy 360.000 VND do một khoản 120.000 VND đến kho muộn. Hai số liệu ‘giá trị đơn hoàn tất’ và ‘dòng tiền tháng 11’ được xác định theo hai trục khác nhau và không nên so trực tiếp như cùng một KPI.”

Một phân tích kinh doanh có thể tiếp tục kiểm tra: số lần thử trước khi thành công, tỷ lệ hủy, số tiền hoàn, độ trễ nhập kho theo nhà cung cấp, sự khác biệt giữa thiết bị hoặc nhóm khách. Nhưng **không được suy ra “nhiều lần thử làm đơn bị hủy” từ bảng mô tả này**. Để kiểm định giả thuyết cần dữ liệu và thiết kế phù hợp, kiểm soát các yếu tố gây nhiễu.

### 8.2. Đọc số tiền theo đúng ý nghĩa kế toán và nghiệp vụ

`net_payment_vnd = captured_vnd - refunded_vnd` trong bài là **một phép đo dòng tiền theo sự kiện**. Với hệ thống thật, doanh thu ròng, doanh thu ghi nhận, tiền sẵn sàng chi trả, tổng giá trị đặt chỗ hay lợi nhuận là những khái niệm khác; có thể cần thêm phí nền tảng, thuế, thời điểm thực hiện dịch vụ, chargeback, thanh toán nhiều loại tiền tệ hoặc điều chỉnh.

Trước khi lấy số này làm KPI chính thức, hãy thống nhất **câu hỏi, quy tắc ghi nhận, trạng thái thanh toán và cách đối soát** với người chịu trách nhiệm.

## 9. Lỗi thường gặp và cách phòng tránh

| Lỗi | Vì sao sai | Hướng sửa |
|---|---|---|
| Coi mọi đơn được tạo là đơn hoàn tất | Bao gồm cả đơn hủy hoặc chưa xử lý. | Chốt trạng thái và thời điểm nghiệp vụ cần đo. |
| `COUNT(*)` trên bảng JOIN đơn–thanh toán | Một đơn có thể xuất hiện nhiều dòng. | Đếm theo `order_id` hoặc tổng hợp về grain một dòng/đơn. |
| `SUM(order_amount_vnd)` sau JOIN | Giá trị cấp đơn bị lặp cho từng sự kiện thanh toán. | Cộng trực tiếp ở grain đơn, hoặc tổng hợp các bảng phụ trước JOIN. |
| Cộng cả lần thử thanh toán `failed` | Lần thử không thành công không tạo khoản thu hợp lệ. | Chỉ cộng `charge` có `event_status = 'succeeded'`. |
| Cộng `refund` thành số dương vào thu | Đảo dấu nghiệp vụ, báo tiền ròng quá cao. | Tách `captured` và `refunded`, sau đó lấy hiệu. |
| Lấy `MAX(amount)` cho một đơn có nhiều khoản thu | Bỏ sót các khoản thu từng phần hợp lệ. | Tổng hợp các giao dịch tiền **độc nhất** theo `order_id`. |
| Dedupe bằng `SUM(DISTINCT amount)` | Hai giao dịch hợp lệ có cùng số tiền bị loại một lần. | Dedupe theo khóa giao dịch thực, không theo giá trị tiền. |
| Nhóm theo `ingested_at` cho KPI tiền phát sinh | Giao dịch đến muộn bị đẩy sang tháng nhận dữ liệu. | Nhóm theo `occurred_at`, dùng `ingested_at` để đo độ trưởng thành/snapshot. |
| Lấy `created_at` của đơn để tính tiền tháng | Đơn O204 tạo tháng 11 nhưng thu tháng 12. | Chọn `payment_events.occurred_at` cho dòng tiền theo tháng. |
| Coi báo cáo ngày đầu tháng sau là số cuối | Chưa có đủ event đến muộn, refund hoặc backfill. | Có chính sách chốt kỳ, đối soát và gắn nhãn snapshot. |
| Lọc `ingested_at < as_of` trên bảng bị UPSERT | Không tái dựng được các bản ghi từng tồn tại hoặc đã bị sửa. | Dùng lịch sử bất biến, CDC hoặc snapshot thật. |
| Thấy tổng tiền khớp là khẳng định đúng | Các sai số đối nghịch có thể vô tình triệt tiêu. | Kiểm tra từng trường hợp biên và các bất biến theo khóa. |

## 10. Bài tập tự luyện

### Bài 1 — Đơn hủy và giá trị đơn

Từ sáu đơn ở mục 2, hãy tính:

1. Số đơn được tạo trong tháng 11.
2. Số đơn có trạng thái cuối `completed`.
3. Tổng giá trị **danh nghĩa** của các đơn `completed`.
4. Vì sao không thể lấy tổng giá trị của **mọi đơn được tạo** làm doanh thu đã hoàn tất?

### Bài 2 — Thanh toán thử lại và thanh toán từng phần

Với O202 và O206, hãy xác định số lần thử thu tiền, số lần thu thành công, số tiền thu thực tế và số đơn được đếm. Nếu nối `orders` sang `payment_events` rồi cộng `order_amount_vnd`, hai đơn này sẽ đóng góp **bao nhiêu sai** vào tổng giá trị đơn hoàn tất?

### Bài 3 — Hoàn tiền sau khi hủy

O201 được thu 150.000 VND rồi hoàn thành công 150.000 VND. Phân biệt kết quả của O201 trong ba chỉ số: **số đơn hoàn tất**, **tổng thu gộp**, **dòng tiền ròng**. Nếu phép truy vấn lọc `event_status = 'succeeded'` rồi cộng `amount_vnd`, nó sai ở đâu?

### Bài 4 — Event time và ingestion time

P05 xảy ra 29/11 23:55 nhưng đến kho 02/12 09:00. Hãy cho biết:

1. P05 thuộc **tháng nào** nếu báo cáo theo `occurred_at`?
2. P05 thuộc **tháng nào** nếu báo cáo theo `ingested_at`?
3. Vì sao số tiền ròng tháng 11 ở snapshot 01/12 12:00 và 03/12 12:00 khác nhau **120.000 VND**, dù không có sự kiện tiền nào mới xảy ra trong tháng 11 sau ngày 30/11?

### Bài 5 — Giao dịch qua ranh giới tháng

O204 tạo lúc 30/11 23:58 nhưng P06 thu thành công lúc 01/12 00:05. Hãy xác định O204 có góp vào **giá trị đơn hoàn tất được tạo tháng 11** hay không và P06 có góp vào **dòng tiền xảy ra tháng 11** hay không.

### Bài 6 — Kiểm thử truy vấn mới

Một nhà cung cấp gửi hai webhook khác nhau (`W01`, `W02`), nhưng cả hai cùng chỉ đến **một giao dịch thu tiền thật** có mã `provider_transaction_id = T999` và số tiền 80.000 VND. Truy vấn hiện tại đếm hai khoản thu. Cần bổ sung khóa/điều kiện và phép kiểm tra gì? Vì sao không đơn giản dùng `SUM(DISTINCT amount_vnd)` trên mọi giao dịch?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Có **6** đơn tạo trong tháng 11; **4** đơn `completed`; giá trị danh nghĩa **660.000 VND**. Nếu cộng cả hai đơn hủy, tổng thành **900.000 VND** và không còn là giá trị đơn hoàn tất. Số tiền này chưa đồng nghĩa doanh thu kế toán.

**Bài 2.** O202: **2 lần thử, 1 thành công, thu 300.000 VND, 1 đơn**. O206: **2 lần thử, 2 thành công hợp lệ, thu 20.000 + 40.000 = 60.000 VND, 1 đơn**. JOIN làm O202 có 2 dòng nên giá trị đơn bị cộng thành 600.000 thay vì 300.000 (dư **300.000**), và O206 bị cộng thành 120.000 thay vì 60.000 (dư **60.000**). Tổng toàn bộ đơn hoàn tất bị đội từ 660.000 lên **1.020.000 VND**.

**Bài 3.** O201 **không** tính vào số đơn `completed`; thu gộp **150.000 VND**, hoàn **150.000 VND**, ròng **0 VND**. Nếu chỉ lọc `succeeded`, khoản `refund` bị cộng dương thành 150.000 thay vì trừ, nên ròng bị tính sai.

**Bài 4.** Theo `occurred_at`, P05 thuộc **tháng 11**; theo `ingested_at`, thuộc **tháng 12**. Ảnh chụp sớm chưa biết P05, ảnh chụp muộn đã nhận nên tăng `captured_vnd` tháng 11 từ 510.000 lên 630.000 và `net_payment_vnd` từ 360.000 lên **480.000**. Sự kiện **đến kho muộn**, không phải mới phát sinh trong tháng 12.

**Bài 5.** O204 **có** trong tập đơn tạo tháng 11 và trạng thái cuối `completed`, góp **180.000 VND** vào giá trị danh nghĩa 660.000. P06 **không** nằm trong tiền phát sinh tháng 11 vì thời điểm thu là **01/12**.

**Bài 6.** Cần phân biệt `webhook_id` với **khóa của giao dịch tiền thật** như `provider_transaction_id`, xác định quy tắc chọn một bản ghi hợp lệ cho mỗi giao dịch (và cách xử lý cập nhật trạng thái), kiểm tra số khóa trùng trước khi tổng hợp. `SUM(DISTINCT amount_vnd)` sai vì hai giao dịch thật khác nhau cũng có thể cùng giá trị 80.000 VND.

</details>

## Ghi nhớ

**Kiểm chứng SQL phải dựa trên tình huống nghiệp vụ và kết quả kỳ vọng, không chỉ dựa trên việc truy vấn chạy được.** Đơn hủy không tự trở thành đơn hoàn tất; một đơn có thể có nhiều lần thử hoặc nhiều khoản thu hợp lệ; hoàn tiền phải được xử lý theo dấu đúng; và giao dịch đến muộn phải thuộc **kỳ xảy ra**, dù chỉ xuất hiện trong **snapshot dữ liệu về sau**. Chốt grain, trạng thái, trục thời gian, khóa chống trùng và mốc chốt trước khi tổng hợp. Sau đó dùng dữ liệu thử gồm các trường hợp biên, đối soát từng đơn và từng sự kiện, rồi mới tin vào KPI hoặc đưa kết quả sang bước phân tích tiếp theo.
