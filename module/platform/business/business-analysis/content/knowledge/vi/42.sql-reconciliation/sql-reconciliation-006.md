# Vì sao SUM(DISTINCT số tiền) làm mất hai khoản hoàn hợp lệ bằng nhau?

## Mục tiêu

Trong SQL đối soát nghiệp vụ, một số tiền không phải là mã nhận diện giao dịch. Sau bài này, bạn có thể:

- Phân biệt bản tin gửi lại, sự kiện mới và khoản hoàn mới.
- Chỉ ra vì sao `SUM(DISTINCT amount)` cho kết quả sai dù làm giảm số dòng trùng sau phép nối.
- Kiểm tra xung đột định danh trước khi khử trùng, rồi cộng tiền ở đúng cấp dữ liệu.
- Viết tiêu chí nghiệm thu để hai khoản hoàn thật bằng nhau vẫn được tính đủ.

Đây là công việc BA của module BUSINESS_ANALYSIS: làm rõ ý nghĩa dữ liệu, diễn đạt quy tắc nghiệp vụ và biến chúng thành kết quả đối soát có thể kiểm chứng. Không cần sửa dữ liệu nguồn để làm cho báo cáo khớp.

## 1. Phân biệt giá trị và danh tính

`SUM(DISTINCT amount)` thực hiện hai việc: lấy tập **giá trị tiền khác nhau**, rồi cộng các giá trị đó. Nó không biết hai dòng có đại diện cho cùng một khoản hoàn hay không.

Ví dụ, hai khoản hoàn thật `R1` và `R2` đều bằng 100.000 VND:

```text
Danh tính khoản hoàn: R1, R2             → 2 khoản thật
Giá trị tiền:         100000, 100000
Tập giá trị khác nhau: {100000}          → SUM(DISTINCT amount) = 100000
Tổng phải ghi nhận:   100000 + 100000    → 200000
```

Quy tắc cần đặc tả là **mỗi khoản hoàn thật được tính đúng một lần**, không phải **mỗi mệnh giá được tính đúng một lần**.

| Cấp dữ liệu | Một dòng biểu diễn | Khóa cần hiểu |
|---|---|---|
| Đơn hàng | Một đơn mua | `order_id` |
| Lần thử thanh toán | Một lần thử, có thể thất bại | `attempt_id` |
| Bản tin nhận được | Một lần hệ thống nhận thông báo | Trong mẫu này chưa có mã riêng cho từng lần nhận |
| Sự kiện hoàn | Một sự kiện có thể được gửi lại | `event_id` |
| Khoản hoàn thật | Một khoản tiền hoàn thành công | `refund_id` |

Một `event_id` phải luôn gắn với cùng `refund_id`, `order_id`, `amount`, `occurred_at`. `received_at` được phép khác khi gửi lại. Nhiều sự kiện khác nhau cũng có thể báo cùng một khoản hoàn, nên `event_id` không thay thế được `refund_id` khi tính tiền.

## 2. Tình huống Minh An: chỉ xét đơn D1

Bài này lấy nhánh hai khoản hoàn bằng nhau của tình huống đối soát ngày 30/06/2026. Tiền là VND nguyên, không phí; các trường đều có giá trị và các khoản hoàn đều thành công. Các số tiền trong mẫu là số nguyên dương. Chỉ lần thử có trạng thái `PAID` được tính tiền thu.

Đơn `D1` trị giá 900.000 VND có hai lần thử:

| attempt_id | order_id | state | amount |
|---|---|---|---:|
| A1 | D1 | FAILED | 900000 |
| A2 | D1 | PAID | 900000 |

Các bản tin hoàn nhận được:

| event_id | refund_id | order_id | amount | occurred_at | received_at |
|---|---|---|---:|---|---|
| E1 | R1 | D1 | 100000 | 2026-06-30 10:00 | 2026-06-30 10:01 |
| E1 | R1 | D1 | 100000 | 2026-06-30 10:00 | 2026-06-30 10:02 |
| E2 | R2 | D1 | 100000 | 2026-06-30 11:00 | 2026-06-30 11:01 |

Bảng kê đối tác có một dòng: `D1`, ròng `700000`.

Kỳ nghiệp vụ gồm các giao dịch phát sinh trước `2026-07-01 00:00` theo giờ Việt Nam. Lần chốt đầu chỉ dùng dữ liệu nhận trước mốc đó. Lần bổ sung dùng dữ liệu nhận trước `2026-07-01 08:00`, vẫn giữ nguyên kỳ nghiệp vụ. Tất cả dữ liệu D1 ở trên đều đã nhận trước lần chốt đầu, nên kết quả D1 không đổi giữa hai lần.

**Không trộn bộ số liệu:** tình huống hoàn 300.000 và 200.000 trên đơn 900.000, trong đó yêu cầu thứ hai gửi trùng, là một ví dụ độc lập. Hai khoản thật ở ví dụ đó cho tổng hoàn 500.000 và ròng 400.000. Bài hiện tại dùng `R1 = 100000`, `R2 = 100000` để làm lộ lỗi mất tiền của `SUM(DISTINCT amount)`; không cộng thêm 300.000 hay 200.000 vào dữ liệu Minh An.

## 3. Hai lỗi khác nhau: nhân dòng và xóa nhầm khoản thật

### 3.1. Nối hai bảng chi tiết sẽ nhân dòng

Nếu nối các lần thử với tất cả bản tin hoàn theo `order_id`, D1 tạo ra `2 × 3 = 6` dòng:

```sql
SELECT a.attempt_id, a.state, e.event_id, e.refund_id, e.amount
FROM attempts a
JOIN refund_events e ON a.order_id = e.order_id;
```

Mỗi bản tin hoàn xuất hiện một lần với `A1`, một lần với `A2`. Vì vậy:

- Tổng tiền hoàn trên sáu dòng là 600.000, không phải 200.000.
- Ngay cả `SUM(CASE WHEN state = 'PAID' THEN a.amount ELSE 0 END)` cũng thành 2.700.000 vì `A2` bị lặp ba lần.
- Lọc `PAID` trước phép nối chỉ giảm còn ba dòng, vẫn lặp tiền thu và vẫn chứa bản tin E1 gửi lại.

Đây là lỗi cấp dữ liệu của phép nối. Cần đếm số dòng sau từng phép nối, không chỉ nhìn tổng cuối cùng.

### 3.2. SUM(DISTINCT amount) không sửa được lỗi định danh

Nếu thay tổng hoàn bằng:

```sql
SUM(DISTINCT e.amount)
```

thì sáu dòng đều mang số tiền `100000`. SQL chỉ giữ một giá trị tiền và cho tổng 100.000. Nếu tiền thu đã được tính đúng là 900.000, cách này tạo ròng sai 800.000 và chênh giả +100.000 so với bảng kê 700.000.

| Cách tính trên dữ liệu D1 | Tiền hoàn | Đánh giá |
|---|---:|---|
| Cộng cả 3 bản tin nguồn | 300000 | Tính lại E1 gửi trùng |
| Cộng sau khi nối 2 lần thử với 3 bản tin | 600000 | Vừa tính trùng bản tin vừa nhân dòng |
| `SUM(DISTINCT amount)` | 100000 | Làm mất khoản R2 hợp lệ |
| Mỗi `refund_id` hợp lệ một lần, rồi `SUM(amount)` | 200000 | Đúng ý nghĩa nghiệp vụ |

Không thay tiền thu bằng `SUM(DISTINCT a.amount)` để chữa tương tự. Với D1 nó có thể tình cờ ra 900.000, nhưng hai giao dịch thu thật có cùng số tiền cũng sẽ bị gộp sai. Khóa nghiệp vụ và quy tắc trạng thái mới quyết định dòng nào được tính.

## 4. Khử trùng đúng phải có bước kiểm tra xung đột

Một quy trình an toàn cho dữ liệu mẫu:

1. **Khoanh phạm vi:** giữ bản tin có `occurred_at` thuộc kỳ nghiệp vụ và `received_at` trước mốc dữ liệu của lần chốt.
2. **Kiểm tra danh tính:** một `event_id` không được có nhiều bộ dữ kiện bất biến; một `refund_id` không được thuộc nhiều đơn hoặc nhiều số tiền.
3. **Nếu có xung đột:** báo toàn bộ đơn liên quan và dừng phát hành bảng đối soát của lần chốt cho tới khi xác minh. Không tự lấy bản đến sau làm đúng.
4. **Nếu không có xung đột:** lấy một dòng cho mỗi khoản hoàn thật, sau đó cộng theo đơn.
5. **Tổng hợp tiền thu riêng:** đếm lần thử, chỉ cộng `PAID`, tạo một dòng mỗi đơn.
6. **Nối các bảng đã tổng hợp:** mỗi phía còn tối đa một dòng cho một đơn, rồi so sánh ròng.

Với giả định các trường không rỗng của đề, sau khi đã loại trừ xung đột, biểu thức sau giữ đúng một dòng mỗi khoản hoàn:

```sql
SELECT DISTINCT refund_id, order_id, amount
FROM in_scope;
```

Ở D1, nó trả `R1/D1/100000` và `R2/D1/100000`. Đây là `DISTINCT` trên **danh tính khoản hoàn và các thuộc tính đã xác minh**, không phải trên số tiền đơn lẻ.

Các cách dễ nhầm:

- `SELECT DISTINCT *` vẫn giữ hai lần nhận E1 vì `received_at` khác nhau.
- Chỉ khử trùng theo `event_id` chưa đủ nếu hai sự kiện khác nhau báo cùng `refund_id`.
- `GROUP BY refund_id` rồi lấy tùy ý một đơn hoặc `MAX(amount)` có thể che xung đột. Phải phát hiện và xử lý xung đột trước.
- Nhiều dòng cùng `refund_id` không tự động là lỗi: chúng có thể là thông báo lặp hợp lệ. Lỗi là các dòng mâu thuẫn về đơn hoặc số tiền.

## 5. Thực hành trước khi xem lời giải

Dùng dữ kiện D1 ở mục 2, chỉ viết truy vấn đọc:

1. Đếm dòng của phép nối chi tiết, rồi giải thích vì sao lọc `PAID` chưa giải quyết xong.
2. Dùng `GROUP BY` và `HAVING` tìm `event_id`, `refund_id` xuất hiện nhiều lần. Phân biệt “lặp mã” với “xung đột nội dung”.
3. Tính số lần thử, tiền thu, tiền hoàn, ròng nội bộ và chênh lệch so với bảng kê, tại cả hai mốc nhận dữ liệu.
4. Thử ba biến thể **độc lập**, mỗi lần chỉ thay bản E1 nhận lúc 10:02 trong dữ liệu gốc:

| Ca | Chỉ thay đổi |
|---|---|
| X1 | Số tiền thành 120000 |
| X4 | Thời điểm phát sinh thành `2026-06-30 10:01` |
| X5 | Mã sự kiện thành E4, giữ nguyên toàn bộ dữ kiện của R1 |

Với mỗi ca, cho biết tổng tiền có được phát hành không, đơn nào cần xác minh và vì sao. Không cộng dồn các biến thể. Đầu ra nộp gồm truy vấn, bảng kết quả, giải thích lỗi và người phụ trách xác minh.

## 6. Tự đối chiếu: truy vấn một đơn có chặn xung đột

Truy vấn dưới đây chỉ bao phủ nhánh D1 của bài này, không thay thế báo cáo đầy đủ của toàn bộ cửa hàng. Nó dùng các chuỗi thời gian ISO cùng định dạng, cùng giờ Việt Nam như dữ liệu mẫu. Khi dùng dữ liệu thật, BA cần thống nhất kiểu thời gian và múi giờ với đội dữ liệu thay vì dựa vào cách hiển thị chuỗi.

```sql
WITH params(business_cutoff, receipt_cutoff) AS (
  VALUES ('2026-07-01 00:00', '2026-07-01 00:00')
), orders(order_id, amount) AS (
  VALUES ('D1', 900000)
), attempts(attempt_id, order_id, state, amount) AS (
  VALUES ('A1', 'D1', 'FAILED', 900000),
         ('A2', 'D1', 'PAID',   900000)
), refund_events(event_id, refund_id, order_id, amount,
                 occurred_at, received_at) AS (
  VALUES ('E1', 'R1', 'D1', 100000,
          '2026-06-30 10:00', '2026-06-30 10:01'),
         ('E1', 'R1', 'D1', 100000,
          '2026-06-30 10:00', '2026-06-30 10:02'),
         ('E2', 'R2', 'D1', 100000,
          '2026-06-30 11:00', '2026-06-30 11:01')
), statement(order_id, net) AS (
  VALUES ('D1', 700000)
), in_scope AS (
  SELECT e.*
  FROM refund_events e CROSS JOIN params p
  WHERE e.occurred_at < p.business_cutoff
    AND e.received_at < p.receipt_cutoff
), bad_events AS (
  SELECT event_id
  FROM in_scope
  GROUP BY event_id
  HAVING COUNT(DISTINCT refund_id) > 1
      OR COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
      OR COUNT(DISTINCT occurred_at) > 1
), bad_refunds AS (
  SELECT refund_id
  FROM in_scope
  GROUP BY refund_id
  HAVING COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
), blocked_orders AS (
  SELECT DISTINCT order_id
  FROM in_scope
  WHERE event_id IN (SELECT event_id FROM bad_events)
     OR refund_id IN (SELECT refund_id FROM bad_refunds)
), paid_by_order AS (
  SELECT order_id, COUNT(*) AS tries,
         SUM(CASE WHEN state = 'PAID' THEN amount ELSE 0 END) AS paid
  FROM attempts
  GROUP BY order_id
), unique_refunds AS (
  SELECT DISTINCT refund_id, order_id, amount
  FROM in_scope
), refunds_by_order AS (
  SELECT order_id, SUM(amount) AS refunded
  FROM unique_refunds
  GROUP BY order_id
), totals AS (
  SELECT o.order_id, COALESCE(p.tries, 0) AS tries,
         COALESCE(p.paid, 0) AS paid,
         COALESCE(r.refunded, 0) AS refunded,
         COALESCE(p.paid, 0) - COALESCE(r.refunded, 0) AS internal_net,
         s.net AS external_net
  FROM orders o
  LEFT JOIN paid_by_order p ON o.order_id = p.order_id
  LEFT JOIN refunds_by_order r ON o.order_id = r.order_id
  LEFT JOIN statement s ON o.order_id = s.order_id
)
SELECT order_id, tries, paid, refunded, internal_net, external_net,
       internal_net - external_net AS delta,
       CASE WHEN external_net IS NULL THEN 'MISSING_STATEMENT'
            WHEN internal_net = external_net THEN 'MATCH'
            ELSE 'MISMATCH' END AS reason
FROM totals
WHERE NOT EXISTS (SELECT 1 FROM blocked_orders)
UNION ALL
SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL, 'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id;
```

Để chạy lần bổ sung, chỉ đổi `receipt_cutoff` trong `params` thành `'2026-07-01 08:00'`. Không đổi `business_cutoff`.

### Điểm kiểm tra số dòng

Dùng cùng khối CTE và thay câu `SELECT` cuối bằng truy vấn đếm tương ứng khi cần kiểm tra:

| Điểm quan sát, dữ liệu gốc D1 | Số dòng mong đợi |
|---|---:|
| `attempts` | 2 |
| `in_scope` | 3 |
| `attempts JOIN in_scope USING (order_id)` | 6 |
| Chỉ các lần thử PAID nối với `in_scope` | 3 |
| `paid_by_order` | 1 |
| `unique_refunds` | 2 |
| `refunds_by_order` | 1 |
| `orders LEFT JOIN paid_by_order` | 1 |
| Nối tiếp `refunds_by_order` | 1 |
| Nối tiếp `statement`, tức `totals` | 1 |

Ví dụ câu cuối để tìm mã sự kiện lặp:

```sql
SELECT event_id, COUNT(*) AS received_rows
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kết quả là `E1`, hai dòng. Thay `event_id` bằng `refund_id` cho kết quả `R1`, hai dòng. Cả hai chỉ là dấu hiệu cần kiểm tra; trong dữ liệu gốc, `bad_events` và `bad_refunds` đều rỗng.

### Kết quả tiền và biến thể

| Lần chốt D1, dữ liệu gốc | tries | paid | refunded | internal_net | external_net | delta | reason |
|---|---:|---:|---:|---:|---:|---:|---|
| Nhận trước 00:00 | 2 | 900000 | 200000 | 700000 | 700000 | 0 | MATCH |
| Nhận trước 08:00 | 2 | 900000 | 200000 | 700000 | 700000 | 0 | MATCH |

Chênh lệch trong bài được định nghĩa là **ròng nội bộ trừ ròng đối tác**. Ròng nội bộ không lấy từ giá trị đơn hàng một cách mặc định: nó dùng tiền thu của lần thử `PAID`, trừ các khoản hoàn thật.

| Ca độc lập | Kết luận tại cả hai mốc |
|---|---|
| X1 | E1 có hai số tiền và R1 cũng có hai số tiền. Chặn D1, chỉ trả `REFUND_CONFLICT` với các cột số để trống. |
| X4 | E1 có hai thời điểm phát sinh. Dù số tiền không đổi và R1 vẫn chỉ có một đơn, một số tiền, vẫn chặn D1. |
| X5 | E1 và E4 cùng báo R1 với cùng đơn, số tiền. Không xung đột; R1 chỉ tính một lần. Tổng hoàn vẫn 200000, ròng 700000, chênh 0. |

X5 giải thích vì sao khử trùng theo sự kiện rồi cộng tiền vẫn chưa đủ: có ba `event_id` khác nhau nhưng chỉ có hai `refund_id` thật. Chỉ thay `received_at` trong cùng cửa sổ nhận cũng không phải xung đột. Nếu chuyển giờ nhận ra ngoài cửa sổ, phạm vi dữ liệu của lần chốt thay đổi, không được nhầm đó với thay đổi danh tính khoản hoàn.

## 7. BA viết quy tắc và tiêu chí nghiệm thu thế nào?

Một đặc tả ngắn có thể dùng trực tiếp khi trao đổi với đội dữ liệu:

> Trong phạm vi dữ liệu của mỗi lần chốt, hệ thống phải kiểm tra tính nhất quán của mã sự kiện và mã khoản hoàn trước khi phát hành bảng đối soát. Nếu hợp lệ, mỗi khoản hoàn thật được tính đúng một lần theo refund_id; hai khoản có mã khác nhau được tính riêng dù số tiền bằng nhau. Tiền thu và tiền hoàn được tổng hợp riêng về cấp đơn trước khi nối.

Các ca nghiệm thu tối thiểu:

| Đầu vào/điều kiện | Kết quả cần kiểm chứng |
|---|---|
| Hai `refund_id` khác nhau, mỗi khoản 100000 | Tổng hoàn 200000, không phải 100000 |
| Gửi lại E1 với `received_at` mới trong cùng cửa sổ | Tiền không đổi |
| Sự kiện E4 báo lại R1, dữ kiện nhất quán | Tiền không đổi |
| E1 đổi số tiền hoặc thời điểm phát sinh | Không phát hành số đối soát; nêu đơn bị chặn |
| Một lần thử FAILED và một lần PAID | Đếm hai lần thử nhưng chỉ thu 900000 |
| Nối các bảng đã tổng hợp về cấp đơn | Số dòng D1 vẫn là một sau mỗi phép nối |

Khi có xung đột, người quản lý nghiệp vụ hoàn tiền xác minh hai phiên bản và quyết định khoản hoàn đúng. Đội tích hợp/dữ liệu cung cấp bản tin nguồn, mã và thời điểm nhận. BA ghi quy tắc, ảnh hưởng tới đơn liên quan và bằng chứng xử lý; người phụ trách đối soát chỉ phát hành lại sau xác minh. Lưu vết quyết định, sửa theo quy trình có thẩm quyền rồi chạy lại với cùng mốc chốt; không sửa số trong báo cáo cho khớp bảng kê.

## Ghi nhớ

`DISTINCT` không sai; **chọn sai thứ để phân biệt mới sai**. Hãy kiểm tra tính nhất quán của khóa, khử trùng theo khoản hoàn thật và cộng tiền sau đó. Hai khoản hoàn bằng nhau vẫn là hai khoản nếu danh tính nghiệp vụ của chúng khác nhau.
