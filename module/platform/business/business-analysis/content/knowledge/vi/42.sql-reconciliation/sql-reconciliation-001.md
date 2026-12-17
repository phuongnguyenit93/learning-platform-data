# Đặt câu hỏi đối soát từ góc nhìn đơn hàng, lần thử và khoản hoàn

Một câu hỏi như “Tổng tiền hai bên có khớp không?” chưa đủ để đặc tả chức năng đối soát. Tổng có thể khớp trong khi một đơn thiếu tiền và một đơn khác thừa đúng số đó. Ngược lại, hai tổng có thể lệch vì hai bên đang dùng hai mốc dữ liệu khác nhau, không phải vì có khoản tiền bị mất.

Trong BUSINESS_ANALYSIS, SQL là công cụ kiểm tra bằng chứng cho yêu cầu nghiệp vụ. Trước khi viết truy vấn, BA cần xác định: đang đếm đối tượng gì, giao dịch nào được tính tiền, khoản hoàn nào là thật, dữ liệu được chốt lúc nào và sai lệch sẽ được chuyển cho ai. Bài học này tập trung vào cách đặt những câu hỏi đó và chuyển chúng thành một đầu ra có thể nghiệm thu.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt đơn hàng, lần thử thanh toán, khoản hoàn thật và thông báo về khoản hoàn.
- Viết câu hỏi đối soát có phạm vi, đơn vị tiền, mốc chốt và công thức rõ ràng.
- Nhận diện phép nối làm nhân tiền, thông báo gửi trùng và dữ liệu xung đột.
- Định nghĩa bảng kết quả theo từng đơn, lý do cần tra soát và bên chịu trách nhiệm xác minh.

## 2. Một đơn hàng không đồng nghĩa với một giao dịch

### 2.1. Chọn đúng mức chi tiết

“Mức chi tiết” là ý nghĩa của một dòng dữ liệu. Trước khi hỏi tổng tiền, hãy hoàn thành câu: **Một dòng trong bảng này đại diện cho…**

| Đối tượng | Một dòng đại diện cho | Khóa nhận diện trong bài | Câu hỏi BA nên đặt |
|---|---|---|---|
| Đơn hàng | Một đơn được tạo | order_id | Đơn có tồn tại không? Có giao dịch hay chưa? |
| Lần thử | Một lần thử thanh toán | attempt_id | Đã thử mấy lần? Lần nào thực sự thu tiền? |
| Sự kiện hoàn | Một thông báo được gửi về khoản hoàn; cùng sự kiện có thể được gửi lại | event_id | Thông báo có bị gửi trùng hoặc thay đổi nội dung không? |
| Khoản hoàn thật | Một lần tiền được hoàn cho khách | refund_id | Khoản hoàn đã được tính đúng một lần chưa? |
| Dòng bảng kê | Số ròng đối tác ghi nhận cho một đơn | order_id trong statement | Có mã chỉ xuất hiện ở đối tác không? |

Trong tình huống của bài, chỉ trạng thái PAID được tính vào tiền thu. FAILED vẫn là một lần thử nhưng không tạo tiền thu. Tất cả khoản hoàn được cung cấp đều đã thành công.

Đừng suy ra “hai lần thử là thu tiền hai lần”. Cũng đừng suy ra “ba thông báo là hoàn ba lần”. Đó là ba câu hỏi khác nhau, cần ba cách đếm khác nhau.

### 2.2. Ví dụ ngắn về gửi trùng, độc lập với bài Minh An

Giả sử một đơn 900.000 đồng đã được thanh toán:

| Dòng nhận được | Khoản hoàn | Số tiền | Ý nghĩa |
|---|---|---:|---|
| 1 | R-A | 300.000 | Khoản hoàn thật thứ nhất |
| 2 | R-B | 200.000 | Khoản hoàn thật thứ hai |
| 3 | R-B | 200.000 | Gửi lại khoản hoàn thứ hai, không có tiền hoàn mới |

Tổng hoàn là 500.000 đồng, ròng nội bộ là 400.000 đồng. Nếu chỉ cộng ba dòng, tổng hoàn sai thành 700.000 đồng.

Câu hỏi đúng không phải “Có bao nhiêu dòng hoàn?” mà là:

> Có bao nhiêu khoản hoàn thật, nhận diện bằng khóa nào, và mỗi khoản đã được tính đúng một lần chưa?

Ví dụ này dùng hai khoản 300.000 và 200.000 đồng. Bài Minh An bên dưới dùng hai khoản khác nhau cùng bằng 100.000 đồng để kiểm tra thêm một lỗi: khử trùng theo số tiền. Hai tình huống độc lập, không cộng số liệu của chúng với nhau.

## 3. Viết hợp đồng đối soát trước khi viết SQL

Một hợp đồng đối soát là phần thống nhất ngắn về dữ liệu đầu vào và ý nghĩa của kết quả. Nó không thay thế hợp đồng thương mại; đây là đặc tả để nghiệp vụ, kỹ thuật và kiểm thử cùng hiểu một cách.

### 3.1. Những quyết định bắt buộc

| Thành phần | Quyết định cho bài Minh An |
|---|---|
| Đơn vị đầu ra | Một dòng cho mỗi order_id thuộc tập mã đơn nội bộ hợp với tập mã trên bảng kê |
| Tiền tệ | VND nguyên, không phí |
| Kỳ nghiệp vụ | Giao dịch phát sinh trước 00:00 ngày 01/07/2026, theo giờ Việt Nam |
| Dữ liệu lần đầu | Chỉ dùng dữ liệu nhận trước 00:00 ngày 01/07/2026 |
| Dữ liệu bổ sung | Nhận thêm dữ liệu trước 08:00 ngày 01/07/2026, không đổi kỳ nghiệp vụ |
| Tiền thu | Tổng amount của các lần thử PAID theo đơn |
| Tiền hoàn | Tổng các khoản hoàn thật theo refund_id, sau kiểm tra xung đột |
| Ròng nội bộ | Tiền thu trừ tiền hoàn |
| Chênh lệch | Ròng nội bộ trừ ròng đối tác |
| Xung đột | Báo toàn bộ đơn liên quan, không phát hành các cột tiền của bảng đối soát cho tới khi xác minh |

Các cột thời gian trong dữ liệu mẫu được hiểu là giờ Việt Nam. Dấu “trước” là điều kiện nhỏ hơn, không bao gồm đúng mốc chốt. Trên hệ thống thật, BA cần xác nhận kiểu thời gian và cách quy đổi múi giờ trước khi áp dụng điều kiện này.

Ở bài này, toàn bộ lần thử đã xảy ra trước giờ chốt và dữ liệu được cung cấp sẵn trong attempts. Điều kiện hai mốc nhận được áp dụng cho refund_events. Không tự suy diễn thêm một thời điểm nhận cho attempts khi đề chưa có trường đó.

### 3.2. Tách thời điểm phát sinh khỏi thời điểm nhận

- **occurred_at:** sự kiện thuộc thời điểm nghiệp vụ nào?
- **received_at:** hệ thống biết về sự kiện từ lúc nào?

Khoản hoàn phát sinh ngày 30/06 nhưng đến hệ thống lúc 07:00 ngày 01/07 vẫn thuộc kỳ nghiệp vụ 30/06. Nó chưa được tính ở lần chốt 00:00, nhưng được tính khi bổ sung trước 08:00.

Lần bổ sung không phải là lấy thêm mọi giao dịch của buổi sáng 01/07. Nó chỉ cập nhật lượng thông tin đã biết về **cùng kỳ nghiệp vụ**. Nếu không giữ ranh giới này, hai lần chạy không còn trả lời cùng một câu hỏi.

### 3.3. Khóa trùng và khóa xung đột không giống nhau

Quy tắc dữ liệu trong bài:

1. Một event_id chỉ được gắn với một bộ refund_id, order_id, amount và occurred_at.
2. Bản gửi lại cùng event_id có thể có received_at khác.
3. Nhiều event_id có thể cùng báo một refund_id.
4. Một refund_id chỉ thuộc một order_id và một amount.
5. Kiểm tra các quy tắc trong phạm vi dữ liệu đã nhận của từng lần chốt.

Hệ quả:

- Cùng event_id, cùng nội dung, khác giờ nhận: gửi lại hợp lệ.
- Khác event_id, cùng refund_id, cùng đơn và số tiền: vẫn chỉ có một khoản hoàn thật.
- Cùng event_id nhưng thay thời điểm phát sinh: xung đột, dù tổng tiền không đổi.
- Cùng refund_id nhưng đổi đơn: xung đột, kể cả event_id mới chưa từng xuất hiện.

Vì vậy, “lấy bản đến sau” không phải một quy tắc xử lý hợp lệ trong bài này. Cần giữ cả các phiên bản liên quan để bên quản lý hoàn tiền xác minh, lưu vết quyết định rồi chạy lại với cùng mốc chốt.

## 4. Chuyển câu hỏi chung thành câu hỏi kiểm chứng được

| Góc nhìn | Câu hỏi kiểm chứng được | Bằng chứng cần có | Cách dùng kết quả |
|---|---|---|---|
| Đơn hàng | Có đơn nào chưa có lần thử thanh toán? | orders so với attempts theo order_id | Phân biệt chưa thanh toán với thiếu dữ liệu |
| Lần thử | Mỗi đơn có bao nhiêu lần thử, bao nhiêu tiền PAID? | attempt_id, state, amount | Không tính FAILED thành tiền thu |
| Khoản hoàn | Mã nào lặp? Nội dung lặp có nhất quán không? | event_id và refund_id cùng các trường ràng buộc | Tách gửi trùng khỏi xung đột |
| Phép nối | Sau mỗi phép nối còn bao nhiêu dòng? | Số dòng trước và sau JOIN | Phát hiện nhân dòng trước khi SUM |
| Thời gian | Khoản nào phát sinh trong kỳ nhưng đến sau lần chốt đầu? | occurred_at và received_at | Giải thích thay đổi ở lần bổ sung |
| Bảng kê | Có mã chỉ tồn tại ở một bên không? | Tập hợp order_id của cả hai phía | Không làm mất mã do INNER JOIN |
| Sai lệch | Ròng nội bộ trừ ròng đối tác bằng bao nhiêu trên từng đơn? | paid, returned, external_net | Lập danh sách tra soát, không chỉ so tổng |
| Trách nhiệm | Ai xác minh nguyên nhân, cần chứng cứ nào? | Lý do sai lệch và nguồn dữ liệu | Chuyển đúng đầu mối, không tự chỉnh tiền |

Một câu hỏi tốt phải có kết quả mà người khác có thể tái tạo. Ví dụ:

> Với các sự kiện phát sinh trước 00:00 ngày 01/07 và nhận trước 08:00 cùng ngày, ròng nội bộ theo từng order_id lệch ròng đối tác bao nhiêu, sau khi loại thông báo lặp theo khoản hoàn và chặn mọi xung đột khóa?

Câu này rõ hơn “Kiểm tra giúp tiền hoàn”, vì đã xác định phạm vi, phép tính và điều kiện phát hành kết quả.

## 5. Bài thực hành: đối soát ngày 30/06 của cửa hàng Minh An

### 5.1. Dữ kiện và đầu vào

Tiền giả lập bằng VND nguyên, không phí. Mỗi order_id là một đơn, attempt_id là một lần thử, refund_id là một khoản hoàn thật. Một sự kiện có thể được gửi lại nguyên mã. Bảng kê có tối đa một dòng cho mỗi đơn; các trường trong mẫu đều có giá trị.

Trong dữ liệu này, các lần thử và khoản hoàn đều tham chiếu đơn nội bộ đã có. Vì thế tập mã đầu ra lấy từ orders hợp với statement là đủ. Nếu hệ thống thật có giao dịch mồ côi không có trong orders, BA phải đặc tả một kiểm tra riêng hoặc mở rộng tập mã; không mặc nhiên cho rằng truy vấn này đã bao phủ chúng.

Dùng các CTE sau làm đầu vào cho truy vấn chỉ đọc:

~~~sql
WITH orders(order_id, amount) AS (
  VALUES ('D1',900000),('D2',500000),('D3',300000),('D4',200000)
), attempts(attempt_id,order_id,state,amount) AS (
  VALUES ('A1','D1','FAILED',900000),('A2','D1','PAID',900000),
         ('A3','D2','PAID',500000),('A4','D4','PAID',200000)
), refund_events(event_id,refund_id,order_id,amount,occurred_at,received_at) AS (
  VALUES ('E1','R1','D1',100000,'2026-06-30 10:00','2026-06-30 10:01'),
         ('E1','R1','D1',100000,'2026-06-30 10:00','2026-06-30 10:02'),
         ('E2','R2','D1',100000,'2026-06-30 11:00','2026-06-30 11:01'),
         ('E3','R3','D2',50000,'2026-06-30 23:58','2026-07-01 07:00')
), statement(order_id,net) AS (
  VALUES ('D1',700000),('D2',440000),('D9',80000)
)
~~~

### 5.2. Nhiệm vụ

Trước tiên, viết các câu hỏi nghiệp vụ cần trả lời. Sau đó mới viết SQL và bảng kết quả:

1. Phân biệt số đơn, số lần thử, số thông báo hoàn và số khoản hoàn thật. Nêu khóa dùng cho từng phép đếm.
2. Chạy lần đầu với giờ nhận trước 00:00, rồi chạy bổ sung với giờ nhận trước 08:00. Giữ nguyên mốc phát sinh.
3. Dùng GROUP BY và HAVING để tìm mã lặp. Kiểm tra cả xung đột theo event_id và refund_id.
4. Đếm số dòng sau từng phép nối. Giải thích điều gì xảy ra khi nối trực tiếp attempts với refund_events theo order_id.
5. Trả đủ năm mã D1, D2, D3, D4, D9 nếu không có xung đột. Đầu ra gồm số lần thử, tiền thu, tiền hoàn, ròng nội bộ, ròng đối tác, chênh lệch và lý do.
6. Giải thích mỗi sai lệch và chỉ định đầu mối xử lý. Không coi một sai lệch là căn cứ đủ để sửa sổ hoặc hoàn thêm tiền.

Thử tiếp các ca độc lập sau. Mỗi ca bắt đầu từ dữ liệu gốc và chỉ thay bản E1 nhận lúc 10:02:

| Ca | Thay đổi |
|---|---|
| X1 | Đổi amount thành 120.000. |
| X2 | Giữ amount 100.000, đổi order_id thành D2. |
| X3 | Đổi event_id thành E4 và order_id thành D2, vẫn giữ refund_id R1. |
| X4 | Chỉ đổi occurred_at thành 10:01 ngày 30/06. |
| X5 | Chỉ đổi event_id thành E4, giữ nguyên toàn bộ dữ kiện của R1. |

Với từng ca, ghi mã đơn cần xác minh và quyết định có được phát hành bảng đối soát hay chưa. Không cộng dồn thay đổi giữa các ca.

**Sản phẩm nộp:** bộ câu hỏi và hợp đồng đối soát ngắn, truy vấn chỉ đọc, bảng năm mã cho hai mốc, số dòng kiểm tra sau JOIN, bảng xử lý X1–X5 và người chịu trách nhiệm xác minh từng loại sai lệch.

## 6. Tự đối chiếu: từ câu hỏi đến kết quả

Chỉ xem phần này sau khi đã tự xác định mức chi tiết và quy tắc chốt.

### 6.1. Vì sao nối đúng khóa vẫn có thể sai tiền?

D1 có hai lần thử A1, A2 và ba dòng thông báo hoàn. Nối thẳng hai bảng theo order_id tạo:

**2 lần thử × 3 dòng thông báo = 6 dòng.**

Khóa nối có thể đúng nhưng hai phía đều có nhiều dòng cho một đơn. Lúc này mỗi lần thử bị lặp theo số thông báo và mỗi thông báo bị lặp theo số lần thử.

Cũng không thể sửa bằng SUM(DISTINCT amount) trên hoàn tiền. R1 và R2 là hai khoản thật, đều 100.000 đồng. Khử trùng theo amount chỉ giữ một giá trị 100.000, làm thiếu tiền hoàn. Sau kiểm tra xung đột, phải nhận diện khoản hoàn bằng refund_id.

Cấu trúc an toàn trong bài là:

1. Tổng hợp attempts về một dòng mỗi đơn.
2. Kiểm tra xung đột sự kiện và khoản hoàn trong cửa sổ dữ liệu.
3. Khử các thông báo lặp về một dòng mỗi khoản hoàn thật.
4. Tổng hợp khoản hoàn về một dòng mỗi đơn.
5. Nối các kết quả đã tổng hợp vào tập mã đơn của cả hai bên.

### 6.2. Kiểm tra số dòng và mã lặp

Để xem mã sự kiện lặp trong một lần chốt, nối đoạn sau vào khối WITH đầu vào. Đây là kiểm tra lặp, chưa phải kiểm tra đầy đủ xung đột:

~~~sql
SELECT event_id, COUNT(*) AS received_rows
FROM refund_events
WHERE occurred_at < '2026-07-01 00:00'
  AND received_at < '2026-07-01 08:00'
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Dữ liệu gốc trả E1 với hai dòng. Cùng cách đếm theo refund_id cho R1 hai dòng. Kết quả “có mã lặp” chưa kết luận có lỗi tiền: phải đối chiếu các trường ràng buộc trước khi quyết định khử trùng.

Số dòng mong đợi ở hai lần chốt:

| Tập dữ liệu hoặc bước | Lần đầu 00:00 | Bổ sung 08:00 |
|---|---:|---:|
| attempts gốc | 4 | 4 |
| Sự kiện hoàn trong phạm vi | 3 | 4 |
| Khoản hoàn sau khử trùng | 2 | 3 |
| Tiền thu đã tổng hợp theo đơn | 3 | 3 |
| Tiền hoàn đã tổng hợp theo đơn | 1 | 2 |
| Tập mã orders hợp statement | 5 | 5 |
| Tập mã LEFT JOIN orders | 5 | 5 |
| Nối tiếp tiền thu đã tổng hợp | 5 | 5 |
| Nối tiếp tiền hoàn đã tổng hợp | 5 | 5 |
| Nối tiếp statement | 5 | 5 |

Các phép LEFT JOIN cuối không được làm tăng số dòng, vì mỗi nguồn tham gia đã có tối đa một dòng cho mỗi đơn. Nếu số dòng tăng, cần kiểm tra lại tính duy nhất của phía được nối; không vội dùng DISTINCT ở kết quả cuối để che nguyên nhân.

### 6.3. Truy vấn tham chiếu

Nối đoạn sau ngay sau khối WITH đầu vào. Đổi điều kiện received_at từ 08:00 sang 00:00 để chạy lần đầu. Truy vấn chỉ trả số khi không có đơn bị chặn; nếu có xung đột, chỉ trả các đơn cần xác minh với lý do REFUND_CONFLICT.

~~~sql
, in_scope AS (
  SELECT * FROM refund_events
  WHERE occurred_at < '2026-07-01 00:00'
    AND received_at < '2026-07-01 08:00'
), bad_events AS (
  SELECT event_id FROM in_scope GROUP BY event_id
  HAVING COUNT(DISTINCT refund_id) > 1
      OR COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
      OR COUNT(DISTINCT occurred_at) > 1
), bad_refunds AS (
  SELECT refund_id FROM in_scope GROUP BY refund_id
  HAVING COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
), blocked_orders AS (
  SELECT DISTINCT order_id FROM in_scope
  WHERE event_id IN (SELECT event_id FROM bad_events)
     OR refund_id IN (SELECT refund_id FROM bad_refunds)
), collected AS (
  SELECT order_id, COUNT(*) AS tries,
         SUM(CASE WHEN state='PAID' THEN amount ELSE 0 END) AS paid
  FROM attempts GROUP BY order_id
), unique_refunds AS (
  SELECT DISTINCT refund_id, order_id, amount FROM in_scope
), refunded AS (
  SELECT order_id, SUM(amount) AS returned
  FROM unique_refunds GROUP BY order_id
), ids AS (
  SELECT order_id FROM orders
  UNION
  SELECT order_id FROM statement
), balance AS (
  SELECT i.order_id,
         COALESCE(c.tries,0) AS tries,
         COALESCE(c.paid,0) AS paid,
         COALESCE(r.returned,0) AS returned,
         s.net AS external_net,
         CASE WHEN o.order_id IS NULL THEN 'EXTERNAL_ONLY'
              WHEN c.order_id IS NULL THEN 'NO_ATTEMPT'
              WHEN s.order_id IS NULL THEN 'MISSING_STATEMENT'
              WHEN c.paid-COALESCE(r.returned,0) <> s.net THEN 'MISMATCH'
              ELSE 'MATCH' END AS reason
  FROM ids i
  LEFT JOIN orders o ON i.order_id=o.order_id
  LEFT JOIN collected c ON i.order_id=c.order_id
  LEFT JOIN refunded r ON i.order_id=r.order_id
  LEFT JOIN statement s ON i.order_id=s.order_id
)
SELECT order_id, tries, paid, returned,
       paid-returned AS internal_net, external_net,
       paid-returned-COALESCE(external_net,0) AS delta, reason
FROM balance
WHERE NOT EXISTS (SELECT 1 FROM blocked_orders)
UNION ALL
SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL, 'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id;
~~~

Mẫu dùng VALUES và CTE để người học tập trung vào logic. Khi chuyển sang hệ quản trị cụ thể, cần dùng kiểu thời gian và cú pháp tương ứng; không thay đổi ngầm ý nghĩa của hai mốc chốt.

### 6.4. Kết quả năm mã ở lần đầu

Đơn vị: VND. Ký hiệu “—” là không có dòng bảng kê, không phải đối tác đã xác nhận ròng bằng 0.

| Mã | Lần thử | Thu | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng chênh lệch lần đầu là **+180.000 đồng**. Khoản R3 phát sinh lúc 23:58 thuộc kỳ, nhưng nhận lúc 07:00 nên chưa được tính.

### 6.5. Kết quả năm mã sau bổ sung

| Mã | Lần thử | Thu | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng chênh lệch sau bổ sung là **+130.000 đồng**. R3 giải thích được 50.000 đồng thay đổi, nhưng không giải thích hết sai lệch D2: vẫn còn +10.000 đồng cần tra soát.

Trong công thức delta của mẫu, ròng đối tác bị thiếu được thay bằng 0 để tính toán. Đây là quy ước tính chênh, không phải bằng chứng rằng đối tác có số ròng 0. Vì thế D3 có delta bằng 0 nhưng không được gán MATCH.

D3 vừa chưa có lần thử vừa thiếu bảng kê. Mẫu ưu tiên nhãn NO_ATTEMPT trước MISSING_STATEMENT. Nếu cần theo dõi đồng thời nhiều vấn đề, BA nên yêu cầu các cờ riêng như has_attempt và has_statement, thay vì trông chờ một cột lý do diễn đạt mọi trạng thái.

### 6.6. Kết quả các ca độc lập

| Ca | Điều bị vi phạm hoặc vẫn hợp lệ | Đơn phải xác minh | Được phát hành bảng số? |
|---|---|---|---|
| X1 | E1 đổi amount; R1 cũng có hai số tiền | D1 | Không |
| X2 | E1 gắn hai đơn; R1 cũng thuộc hai đơn | D1, D2 | Không |
| X3 | E4 mới không xung đột event_id, nhưng R1 thuộc hai đơn | D1, D2 | Không |
| X4 | Cùng E1 nhưng occurred_at khác | D1 | Không |
| X5 | E4 là thông báo khác về cùng R1, đơn và số tiền nhất quán | Không có | Có |

Trong X1–X4, mọi bản liên quan đều nằm trong cả hai cửa sổ nhận. Do đó các đơn bị chặn như nhau ở hai lần chốt. Chỉ trả các mã đơn liên quan với REFUND_CONFLICT và để trống cột số; không phát hành phần đối soát các đơn còn lại như thể kỳ đã được chốt.

X5 vẫn tính R1 đúng một lần. Hai lần chốt cho kết quả giống dữ liệu gốc ở mốc tương ứng. Chỉ thay received_at nhưng vẫn ở trong cùng cửa sổ cũng không tạo xung đột, vì received_at không thuộc bộ nội dung bất biến của event_id.

Điểm kiểm tra quan trọng của X3: chỉ kiểm tra event_id là chưa đủ. Khóa của thông báo và khóa của khoản tiền giải quyết hai vấn đề khác nhau.

## 7. Từ sai lệch sang trách nhiệm xử lý

Bảng đối soát không chỉ là một báo cáo SQL. Nó cần dẫn tới một bước xác minh có chủ sở hữu. Các vai trò dưới đây là phân công đề xuất cho tình huống giả lập; khi triển khai, BA cần thống nhất tên đội và người phê duyệt thực tế.

| Trường hợp | Giải thích hiện có | Đầu mối xác minh | Bằng chứng cần bổ sung |
|---|---|---|---|
| D1 ở dữ liệu gốc | Hai lần thử, một lần PAID; hai khoản hoàn thật; ròng khớp | Vận hành thanh toán lưu kết quả, chưa cần điều chỉnh tiền | Liên kết A2, R1, R2 và bảng kê |
| D2 | Sự kiện đến muộn giải thích 50.000, còn lệch 10.000 | Kế toán đối soát phối hợp vận hành thanh toán | Chi tiết số ròng 440.000 của đối tác và chứng từ thu/hoàn |
| D3 | Có đơn nhưng không có lần thử | Quản lý đơn hàng hoặc vận hành bán hàng | Trạng thái đơn, lý do chưa thanh toán hoặc dấu hiệu thiếu giao dịch |
| D4 | Đã thu 200.000 nhưng không có dòng bảng kê | Vận hành thanh toán và đầu mối bảng kê | Mã giao dịch phía đối tác, phạm vi và độ đầy đủ bảng kê |
| D9 | Đối tác có mã nhưng nội bộ không có đơn | Kế toán đối soát và đầu mối quản lý ánh xạ mã | Nguồn mã D9, khả năng khác mã hoặc nhầm phạm vi |
| REFUND_CONFLICT | Không xác định được bản dữ liệu đáng tin | Bên quản lý hoàn tiền; kỹ thuật tích hợp hỗ trợ truy vết | Các phiên bản thông báo, nhật ký nguồn và quyết định xác minh |

Không tự kết luận D2 bị thu phí, vì đề đã xác định không phí. Không tự tạo đơn D9 để làm khớp báo cáo. Không tự coi D4 là mất tiền chỉ vì thiếu một dòng bảng kê.

Đây là lúc BA phân định trách nhiệm giữa các hệ thống: hệ thống đơn hàng giải thích sự tồn tại và trạng thái đơn; hệ thống thanh toán giải thích thu và hoàn; nguồn bảng kê giải thích ròng đối tác. SQL chỉ giúp chỉ ra nơi cần hỏi tiếp.

## 8. Tiêu chí nghiệm thu cho yêu cầu đối soát

Một yêu cầu có thể nghiệm thu khi kiểm thử trả lời được các câu sau:

- Có ghi rõ kỳ nghiệp vụ, mốc nhận dữ liệu, múi giờ và phiên bản đầu vào của mỗi lần chạy không?
- Có phân biệt số lần thử với tiền thu PAID, thông báo với khoản hoàn thật không?
- Có kiểm tra xung đột trước khi phát hành các cột số không?
- Có giữ cả đơn chưa có lần thử và mã chỉ có ở đối tác không?
- Mỗi bước nối vào tập mã đã tổng hợp có giữ đúng năm dòng ở dữ liệu gốc không?
- D1 có ròng 700.000 dù nhận lặp E1 và có hai khoản hoàn cùng số tiền không?
- D2 có chênh +60.000 ở lần đầu và +10.000 sau bổ sung không?
- D3 có được nhận diện là NO_ATTEMPT thay vì MATCH dù delta bằng 0 không?
- X2 và X3 có trả đủ cả D1 lẫn D2, không tùy ý giữ phiên bản đến sau không?
- Sau xác minh xung đột, có lưu quyết định và chạy lại đúng mốc đã thống nhất không?

**Ghi nhớ:** bắt đầu bằng câu hỏi “một dòng là gì?” rồi mới hỏi “cộng được bao nhiêu?”. Đối soát tốt không chỉ tạo một con số; nó bảo toàn ý nghĩa của từng đơn, từng lần thử và từng khoản hoàn, đồng thời chỉ rõ điều gì đã biết và điều gì còn phải xác minh.
