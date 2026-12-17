# Kiểm thử incremental so với xử lý lại toàn bộ

Xử lý incremental chỉ đọc hoặc tính lại phần dữ liệu cần thiết để giảm chi phí. Đổi lại, kết quả phụ thuộc vào trạng thái đã có, cách chọn thay đổi và cách cập nhật đích. Một lệnh chạy thành công không chứng minh các bản ghi cũ đã được sửa hoặc xóa đúng.

Một phép kiểm tra quan trọng là: **tại cùng một mốc dữ liệu nguồn, kết quả đi qua nhiều lần xử lý incremental có tương đương kết quả xây dựng lại từ đầu hay không?**

Bài học trình bày cách thiết kế phép so đó cho kho dữ liệu, lakehouse và pipeline DataOps. Các số liệu là ví dụ giáo dục tự tạo. SQL dùng PostgreSQL 16, chỉ được viết để minh họa và chưa được thực thi.

Sau bài học, bạn có thể:

- Định nghĩa điều kiện để hai đường xử lý có thể so sánh.
- Thiết kế fixture có insert, update, delete, dữ liệu muộn và đổi khóa tổng hợp.
- So sánh trạng thái chi tiết, tổng hợp và tiến độ nguồn.
- Kiểm tra retry, chia batch, backfill và thay đổi logic.
- Phân biệt tính đúng với mức tiết kiệm tài nguyên.

## 1. Định nghĩa tương đương trước khi đo

### 1.1. Hai đường tới cùng một kết quả

Gọi:

- S(c) là dữ liệu nguồn và các phụ thuộc đã được chốt tại mốc c.
- F(S(c)) là kết quả xây dựng từ đầu theo hợp đồng hiện tại.
- I(T, Δ) là một bước incremental, nhận trạng thái đích T và phần thay đổi Δ.
- c0 < c1 < ... < cn là các mốc xử lý.

Điều kiện mong muốn:

~~~text
T0 = F(S(c0))

T1 = I(T0, Δ(c0, c1])
T2 = I(T1, Δ(c1, c2])
...
Tn = I(Tn-1, Δ(cn-1, cn])

Kết quả nghiệp vụ của Tn = F(S(cn))
~~~

Đẳng thức này nói về các cột, bản ghi và trạng thái nghiệp vụ được hợp đồng xác định. Nó không yêu cầu mã run hoặc thời điểm vật lý tạo bảng của hai đường giống nhau.

Nếu một sản phẩm cố ý giữ kết quả lịch sử đã chốt và không cập nhật sau một thời hạn, trong khi full rebuild luôn áp dữ liệu mới nhất, hai đường đang có hợp đồng khác nhau. Cần sửa phạm vi so hoặc định nghĩa rõ phiên bản lịch sử nào được đối chiếu; không gọi mọi khác biệt là lỗi incremental.

### 1.2. Điều kiện hai phía phải dùng giống nhau

| Thành phần | Yêu cầu khi so |
|---|---|
| Phạm vi nguồn | Cùng mốc cutoff, tập tệp, offset hoặc snapshot |
| Phiên bản logic | Cùng ý nghĩa nghiệp vụ cần đạt, trừ test migration có mô tả riêng |
| Danh mục tham chiếu | Cùng snapshot hoặc quy tắc hiệu lực theo thời điểm |
| Grain và khóa | Cùng đơn vị dòng ở chi tiết và tổng hợp |
| Kiểu và đơn vị | Cùng precision, timezone, currency và quy tắc làm tròn |
| Dữ liệu thiếu/lỗi | Cùng chính sách giữ, loại hoặc chặn công bố |
| Xóa và cập nhật | Cùng nghĩa snapshot, tombstone hoặc sự kiện điều chỉnh |
| Thời gian đánh giá | Cố định khi kết quả phụ thuộc ngày hiện tại hoặc hạn hiệu lực |
| Bằng chứng hoàn tất | Cả hai đã thực hiện xong phạm vi cần kiểm tra |

Không đọc nguồn “hiện tại” cho full rebuild sau khi nguồn đã nhận thêm dữ liệu, rồi so với incremental đã dừng ở mốc c trước đó.

### 1.3. Full rebuild là đối chứng, chưa phải chân lý tuyệt đối

Hai đường có thể dùng chung một biểu thức tính sai và cho kết quả giống nhau. Ví dụ cả hai cùng quên nhân số lượng; phép so tương đương sẽ PASS dù hợp đồng bị vi phạm.

Vì vậy nên có hai loại khẳng định:

1. Fixture nhỏ có expected được tính độc lập từ hợp đồng.
2. So sánh incremental với full rebuild trên nhiều chuỗi và cách chia batch.

Loại thứ nhất kiểm chứng ý nghĩa nghiệp vụ ở các tình huống đã chọn. Loại thứ hai tìm lỗi phụ thuộc trạng thái, bộ lọc incremental và cách ghi đích.

Nếu full rebuild không có đủ lịch sử hoặc dùng nguồn tham chiếu khác, nó cũng có thể sai. Ghi rõ nguồn nào cho phép tái tạo trạng thái tại cutoff.

## 2. Phân biệt các chiến lược incremental

Incremental không chỉ có nghĩa “append những dòng mới”.

| Chiến lược | Dùng khi | Rủi ro cần kiểm thử |
|---|---|---|
| Append | Bản ghi bất biến, mỗi sự kiện được ghi đúng một lần theo cơ chế hệ thống | Phát lại tạo trùng; update/delete không được phản ánh |
| Upsert theo khóa | Có trạng thái mới cho một thực thể | Sai unique key, nhiều bản cùng khóa, phiên bản cũ ghi đè mới |
| Thay thế phân vùng | Xây lại toàn bộ các phân vùng bị ảnh hưởng | Thiếu phân vùng cũ hoặc ghi tập không đầy đủ |
| Tính lại nhóm bị ảnh hưởng | Tổng hợp hoặc quan hệ phụ thuộc thay đổi | Chỉ tính delta thay vì toàn bộ nhóm; nhóm rỗng còn sót |
| Áp thay đổi CDC | Nguồn có insert/update/delete có thứ tự | Bỏ tombstone, sai thứ tự, mất thay đổi khi lưu cursor |
| Cửa sổ nhìn lại | Cho phép đọc lại khoảng gần đây | Dữ liệu tới ngoài khoảng bị bỏ; retry tăng tác động |

Một chiến lược có thể kết hợp nhiều cách, chẳng hạn CDC cập nhật bảng chi tiết rồi tính lại các ngày bị ảnh hưởng.

dbt có các chiến lược incremental khác nhau và mức hỗ trợ tùy adapter, phiên bản và nền tảng. Cần xác định chiến lược thực tế thay vì suy từ materialized='incremental' rằng mọi update/delete đã được xử lý. [dbt — Incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy).

Tên MERGE hoặc upsert cũng không tự chứng minh đúng. Khóa, điều kiện tìm bản ghi đích, tập đầu vào và các nhánh xử lý mới quyết định kết quả.

## 3. Fixture xuyên suốt: lịch sử thay đổi đơn hàng

### 3.1. Hợp đồng nguồn và đầu ra

Nguồn có nhật ký thay đổi đã chốt, lưu đủ lịch sử cho ví dụ. Mỗi change_seq là một thay đổi nguồn duy nhất, có thứ tự toàn cục đã được nguồn xác nhận. Tại cutoff c, tất cả thay đổi có change_seq <= c đã được nhận đầy đủ.

Quy ước:

- order_id là khóa đơn, bắt buộc và không trùng trong trạng thái hiện tại.
- op = U nghĩa upsert toàn bộ trạng thái mới của đơn.
- op = D nghĩa xóa logic đơn khỏi trạng thái sống; payload không khóa của tombstone có thể NULL.
- Phiên bản có change_seq lớn nhất của mỗi order_id tại cutoff quyết định trạng thái hiện tại.
- Không có thay đổi sai kiểu hoặc xung đột cùng change_seq trong fixture.
- amount_minor là giá trị đơn theo cent, không âm, dùng USD hoặc EUR.
- status là paid hoặc cancelled.
- Một đơn có một dòng trong bảng chi tiết hiện tại.
- Bảng tổng hợp chỉ tính đơn paid chưa bị xóa.
- Grain tổng hợp là (order_day, currency); không cộng khác đồng tiền.
- Nếu một nhóm không còn đơn paid, nhóm đó phải **không có dòng**, không giữ giá trị cũ và không sinh dòng 0 theo hợp đồng này.

change_seq là một thứ tự nguồn giả lập đáng tin cậy trong bài. Không mặc định số ID, sequence cơ sở dữ liệu hoặc timestamp tự tăng trong hệ thật đã chứng minh thứ tự commit và không còn khoảng trống chưa nhận.

### 3.2. Trạng thái ban đầu tại cutoff 3

| change_seq | order_id | op | order_day | currency | amount_minor | status |
|---:|---|---|---|---|---:|---|
| 1 | O1 | U | 2024-01-10 | USD | 1000 | paid |
| 2 | O2 | U | 2024-01-10 | USD | 2000 | paid |
| 3 | O3 | U | 2024-01-11 | EUR | 3000 | paid |

Expected tổng hợp tại cutoff 3:

| order_day | currency | paid_order_count | paid_amount_minor |
|---|---|---:|---:|
| 2024-01-10 | USD | 2 | 3000 |
| 2024-01-11 | EUR | 1 | 3000 |

Đây là T0 cho đường incremental.

### 3.3. Thay đổi từ cutoff 3 đến cutoff 8

Các thay đổi này được nguồn chốt về sau, trong đó có bản ghi thuộc ngày nghiệp vụ cũ:

| change_seq | order_id | op | order_day | currency | amount_minor | status | Ý nghĩa |
|---:|---|---|---|---|---:|---|---|
| 4 | O1 | U | 2024-01-10 | USD | 1200 | paid | Sửa tiền |
| 5 | O2 | D | NULL | NULL | NULL | NULL | Xóa đơn |
| 6 | O4 | U | 2024-01-10 | USD | 500 | paid | Đơn đến muộn cho ngày cũ |
| 7 | O3 | U | 2024-01-12 | EUR | 3500 | paid | Sửa tiền và chuyển ngày |
| 8 | O5 | U | 2024-01-12 | USD | 900 | cancelled | Có trạng thái sống nhưng không tính paid |

Không cộng tám dòng log như tám đơn. Chúng là các phiên bản và tombstone của năm khóa đơn.

Trạng thái sống expected tại cutoff 8:

| order_id | change_seq mới nhất | order_day | currency | amount_minor | status |
|---|---:|---|---|---:|---|
| O1 | 4 | 2024-01-10 | USD | 1200 | paid |
| O3 | 7 | 2024-01-12 | EUR | 3500 | paid |
| O4 | 6 | 2024-01-10 | USD | 500 | paid |
| O5 | 8 | 2024-01-12 | USD | 900 | cancelled |

O2 không còn trong trạng thái sống. Có thể vẫn giữ tombstone hoặc phiên bản xử lý trong một bảng trạng thái kỹ thuật để ngăn phát lại cũ; bảng đó có grain và mục đích riêng.

Expected tổng hợp cuối:

| order_day | currency | paid_order_count | paid_amount_minor |
|---|---|---:|---:|
| 2024-01-10 | USD | 2 | 1700 |
| 2024-01-12 | EUR | 1 | 3500 |

Giải thích độc lập:

~~~text
2024-01-10 USD = O1 1200 + O4 500 = 1700

O2 đã xóa nên không còn góp 2000.
O3 rời ngày 11 và góp 3500 vào ngày 12 EUR.
O5 cancelled nên không tạo nhóm paid ngày 12 USD.
~~~

Hai dòng tổng hợp ở cutoff 3 và hai dòng ở cutoff 8 có cùng số lượng, nhưng nội dung khác. COUNT(*) = 2 không đủ để kết luận kết quả đúng.

## 4. Dựng đường xử lý toàn bộ làm đối chứng

### 4.1. Chốt đúng dữ liệu nguồn

Trong fixture, cutoff = 8 chọn tất cả thay đổi có change_seq <= 8. Đường full phải dựng trạng thái từ toàn bộ lịch sử đến mốc đó, không lấy tất cả dòng rồi cộng tiền.

Trong hệ thực, có thể dùng snapshot có phiên bản, danh sách tệp bất biến hoặc mốc CDC đã được xác nhận. Với nhiều nguồn, một số cutoff duy nhất có thể chưa đủ; cần bộ mốc hoặc snapshot nhất quán theo hợp đồng.

Một transaction không mặc nhiên cho nhiều câu SELECT cùng thấy một trạng thái nguồn. PostgreSQL 16 ở Read Committed có thể cho các câu SELECT liên tiếp nhìn các snapshot khác nhau; Repeatable Read có hành vi snapshot ổn định theo transaction. Việc chọn cơ chế còn tùy hệ và các nguồn liên quan. [PostgreSQL 16 — Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html).

Không cần giả định mọi nguồn đều dùng PostgreSQL. Điểm cần kiểm thử là hai đường thật sự đọc cùng phiên bản dữ liệu, không chỉ chạy gần nhau về thời gian.

### 4.2. SQL dựng lịch sử và kết quả full

Các bảng tạm dưới đây chỉ phục vụ ví dụ trong một phiên thử riêng:

~~~sql
CREATE TEMP TABLE order_changes (
    change_seq bigint PRIMARY KEY,
    order_id text NOT NULL,
    op text NOT NULL,
    order_day date,
    currency text,
    amount_minor bigint,
    status text
);

INSERT INTO order_changes VALUES
    (1, 'O1', 'U', DATE '2024-01-10', 'USD', 1000, 'paid'),
    (2, 'O2', 'U', DATE '2024-01-10', 'USD', 2000, 'paid'),
    (3, 'O3', 'U', DATE '2024-01-11', 'EUR', 3000, 'paid'),
    (4, 'O1', 'U', DATE '2024-01-10', 'USD', 1200, 'paid'),
    (5, 'O2', 'D', NULL, NULL, NULL, NULL),
    (6, 'O4', 'U', DATE '2024-01-10', 'USD',  500, 'paid'),
    (7, 'O3', 'U', DATE '2024-01-12', 'EUR', 3500, 'paid'),
    (8, 'O5', 'U', DATE '2024-01-12', 'USD',  900, 'cancelled');

CREATE TEMP TABLE full_current AS
WITH ranked AS (
    SELECT
        c.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY change_seq DESC
        ) AS version_rank
    FROM order_changes AS c
    WHERE change_seq <= 8
)
SELECT
    order_id,
    change_seq,
    order_day,
    currency,
    amount_minor,
    status
FROM ranked
WHERE version_rank = 1
  AND op = 'U';

CREATE TEMP TABLE full_result AS
SELECT
    order_day,
    currency,
    COUNT(*) AS paid_order_count,
    SUM(amount_minor) AS paid_amount_minor
FROM full_current
WHERE status = 'paid'
GROUP BY order_day, currency;
~~~

Thứ tự thao tác có ý nghĩa: chọn phiên bản mới nhất rồi mới loại tombstone và lọc paid. Nếu bỏ D trước khi xếp hạng, O2 bản cũ sẽ xuất hiện trở lại. Nếu bỏ cancelled trước khi chọn phiên bản, một đơn từng paid rồi chuyển cancelled có thể còn bị tính theo bản paid cũ.

Fixture có change_seq duy nhất và hợp đồng thứ tự rõ. Nếu hai payload cùng định danh thay đổi mâu thuẫn hoặc không có thứ tự đáng tin, cần phát hiện xung đột trước; ROW_NUMBER với tie tùy ý không tạo ra một phiên bản đúng.

So full_current và full_result với hai bảng expected ở mục 3. Đối chứng có thể được tạo bằng logic đơn giản, dễ kiểm tra hơn đường incremental, nhưng vẫn cần khẳng định expected độc lập.

### 4.3. Đừng trộn trạng thái hiện tại với lịch sử

full_current có bốn đơn sống, trong đó O5 cancelled. full_result chỉ có ba đơn paid gộp thành hai dòng. Một test tổng hợp đúng chưa chứng minh bảng chi tiết đã xóa O2 hoặc giữ O5 đúng trạng thái.

Nếu sản phẩm là bảng lịch sử thay đổi, expected khác: các phiên bản và tombstone có thể cần được giữ. Không dùng hợp đồng “một dòng hiện tại mỗi đơn” để đánh giá bảng log.

Nếu nguồn chỉ còn snapshot hiện tại và đã mất các đơn xóa, việc rebuild trạng thái hiện tại có thể vẫn thực hiện được từ snapshot ấy. Nhưng nó không chứng minh lịch sử thời điểm c trước đây đã được khôi phục đúng. Mục tiêu kiểm thử quyết định lịch sử nào cần giữ.

## 5. Thiết kế đường incremental và vùng ảnh hưởng

### 5.1. Chọn thay đổi bằng tiến độ nguồn phù hợp

Từ cutoff 3 đến 8, tập thay đổi là:

~~~text
3 < change_seq <= 8
~~~

Nó bao gồm cả O4 thuộc ngày nghiệp vụ 2024-01-10. Nếu lọc order_day > MAX(order_day) trong bảng đích ban đầu, O4 sẽ bị bỏ vì MAX lúc đó là ngày 11. O1 sửa tiền ngày 10 cũng bị bỏ; tombstone O2 thậm chí không có order_day.

Event date, ngày phân vùng và change sequence là các khái niệm khác nhau. Hãy dùng tín hiệu thay đổi nguồn có bảo đảm phù hợp hoặc một cơ chế quét lại có giới hạn được nêu rõ.

Nếu dùng updated_at, cần kiểm tra:

- Có phản ánh mọi update và delete không?
- Có nhiều dòng cùng timestamp không?
- Thứ tự commit có thể khác thứ tự timestamp không?
- Có bản ghi được ghi ngược thời gian hoặc đến sau cutoff không?
- Biên > hay >= được xử lý thế nào?
- Nếu đọc lại vùng chồng lấn, ghi đích có tránh tác động lặp không?

Một cursor timestamp kèm khóa để phân trang chỉ đúng khi các điều kiện về nguồn và thứ tự đã được bảo đảm. Nó không tự xử lý một bản ghi commit muộn với timestamp cũ ngoài vùng quét.

### 5.2. Lưu trạng thái trước khi cập nhật

Để biết O3 rời nhóm nào, phải có trạng thái trước thay đổi hoặc before image từ nguồn.

Tại bước 3 → 8, các đóng góp paid cũ là:

~~~text
O1 -> (2024-01-10, USD), 1000
O2 -> (2024-01-10, USD), 2000
O3 -> (2024-01-11, EUR), 3000
~~~

Các đóng góp paid mới là:

~~~text
O1 -> (2024-01-10, USD), 1200
O4 -> (2024-01-10, USD),  500
O3 -> (2024-01-12, EUR), 3500
~~~

O2 bị xóa, O5 không có đóng góp paid. Tập nhóm tối thiểu cần tính lại là hợp của khóa nhóm trước và sau:

~~~text
(2024-01-10, USD)
(2024-01-11, EUR)
(2024-01-12, EUR)
~~~

Có thể chọn vùng rộng hơn cho đơn giản nếu chi phí chấp nhận được. Tuy nhiên không được bỏ nhóm cũ ngày 11 chỉ vì nó không còn xuất hiện trong phần dữ liệu mới.

### 5.3. Một thuật toán tính lại nhóm bị ảnh hưởng

Giả mã dưới đây mô tả hành vi, không phải một giao dịch dùng chung cho mọi nền tảng:

~~~text
Given:
    current_state đúng tại cursor c0
    aggregate đúng tại cùng c0
    nguồn đã chốt c1

1. Đọc các thay đổi trong (c0, c1].
2. Kiểm tra định danh, thứ tự, schema và độ đầy đủ thay đổi.
3. Thu thập old_contributions cho các khóa đơn bị tác động.
4. Áp trạng thái mới nhất của từng khóa:
       U -> thay trạng thái theo thứ tự nguồn
       D -> bỏ khỏi trạng thái sống, giữ đủ thông tin chống hồi sinh
5. Thu thập new_contributions.
6. affected_groups = nhóm(old_contributions)
                     hợp nhóm(new_contributions).
7. Từ toàn bộ current_state sau cập nhật:
       tính lại aggregate cho affected_groups.
8. Thay kết quả cũ của tất cả affected_groups:
       nhóm có kết quả mới -> ghi đúng giá trị mới;
       nhóm không còn dòng -> xóa kết quả cũ.
9. Kiểm tra và công bố đúng phiên bản.
10. Ghi nhận cursor c1 theo giao thức hoàn tất/phục hồi.
~~~

Bước 7 đọc **toàn bộ thành viên hiện tại** của nhóm, không chỉ các đơn có thay đổi trong batch.

Một biến thể độc lập giúp test điều này: thêm O6 paid = 700 USD-cent vào ngày 10 ở trạng thái ban đầu và không thay đổi O6 sau đó. Kết quả cuối ngày 10 phải có O1 + O4 + O6, count = 3, amount = 2400. Một thuật toán chỉ tổng hợp các đơn thay đổi có thể bỏ O6.

### 5.4. Nhóm rỗng phải được xử lý tường minh

Sau khi O3 chuyển ngày, nhóm (2024-01-11, EUR) không có dòng mới. Nếu code chỉ MERGE những dòng GROUP BY trả về, nó có thể cập nhật ngày 10 và thêm ngày 12 nhưng để nguyên ngày 11 = 3000.

Khi đó incremental có một dòng thừa, dù tổng của hai dòng mới đúng. So hai chiều với full rebuild sẽ phát hiện.

Cần một cơ chế xóa hoặc thay thế theo **tập nhóm bị ảnh hưởng**, kể cả nhóm không còn output. Không suy “không có dòng mới” thành “không cần thay đổi dòng cũ”.

Với thay thế phân vùng, cùng nguyên tắc áp dụng ở cấp phân vùng: phân vùng cần xóa có thể rỗng trong kết quả mới. Cách engine thực hiện overwrite rỗng phải được kiểm tra ở ranh giới lưu trữ.

### 5.5. Tính delta bằng cộng/trừ cũng cần bằng chứng

Có thể áp dụng đóng góp mới trừ đóng góp cũ thay vì tính lại nhóm. Trong ví dụ:

~~~text
Ngày 10 USD:
    3000 - 1000 - 2000 + 1200 + 500 = 1700

Ngày 11 EUR:
    3000 - 3000 = 0, rồi bỏ dòng theo hợp đồng

Ngày 12 EUR:
    0 + 3500 = 3500
~~~

Cách này chỉ đúng khi before/after đầy đủ, thay đổi chỉ được áp một lần và thứ tự được quản lý. Retry một delta không có định danh ổn định có thể trừ/cộng thêm lần nữa.

COUNT DISTINCT, median hoặc một số phép tổng hợp khác không thể được sửa đúng chỉ bằng cộng các kết quả batch. Ngay cả AVG cũng cần giữ đủ sum và count hoặc tính lại; trung bình các trung bình batch không đúng khi kích thước batch khác nhau.

Chọn phương pháp cập nhật theo tính chất phép tính, không mặc định mọi aggregate đều cộng dồn được.

## 6. Tổ chức phép kiểm thử hai đường

### 6.1. Hai đích độc lập, một nguồn đã chốt

Không chạy full rebuild đè lên bảng incremental rồi coi việc bảng đúng sau đó là bằng chứng incremental đã đúng.

Dùng hai namespace hoặc bảng riêng:

~~~mermaid
flowchart LR
    S["Nguồn và phụ thuộc tại cutoff c"] --> F["Xây lại từ đầu ở đích F"]
    B["Trạng thái đúng tại c0"] --> I["Các bước incremental tới c"]
    S --> I
    F --> D["So schema, bản ghi, tổng hợp và tiến độ"]
    I --> D
    G["Expected nhỏ từ hợp đồng"] --> D
~~~

Đường full không nên lấy bảng incremental làm nguồn chuẩn cho phần đang được đối chiếu. Nếu nó đọc chính trạng thái sai đó, hai kết quả có thể giống nhau mà không kiểm chứng được lỗi.

Test harness gọi model hoặc module sản phẩm thật. Không sao chép logic incremental vào một hàm chỉ dùng trong test rồi bỏ qua code triển khai.

### 6.2. Kịch bản cơ bản

~~~text
Given:
    Fixture thay đổi 1..8 có phiên bản.
    Cutoff ban đầu c0=3 và cutoff cuối c=8.
    Hai namespace thử riêng, cấu hình tương ứng.
    Cùng hợp đồng, kiểu, đơn vị và phụ thuộc.

When:
    1. Dựng trạng thái incremental và aggregate tại c0.
    2. Chạy incremental cho (3,8] bằng đường sản phẩm.
    3. Xây full từ nguồn 1..8 ở namespace đối chứng.
    4. Đọc lại dữ liệu đã công bố của hai phía.

Then:
    current_state ở cả hai khớp expected bốn đơn sống.
    aggregate ở cả hai khớp expected hai nhóm.
    O2 không sống; nhóm ngày 11 EUR không còn.
    Không có trùng khóa hoặc dữ liệu ngoài cutoff.
    Tiến độ nguồn được ghi là đã hoàn tất tới 8.
~~~

Tạo trạng thái T0 bằng đường bootstrap của sản phẩm rồi kiểm tra nó với expected. Nếu nạp tay một T0 quá sạch và khác điều kiện thực tế, có thể bỏ sót lỗi khởi tạo hoặc schema.

### 6.3. So đa tập theo hai chiều

Giả sử runner đã tạo inc_result bằng code incremental thật, với các cột giống full_result ở mục 4:

~~~sql
WITH unexpected AS (
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM inc_result
    EXCEPT ALL
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM full_result
),
missing AS (
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM full_result
    EXCEPT ALL
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM inc_result
)
SELECT 'unexpected_incremental' AS difference_type, *
FROM unexpected
UNION ALL
SELECT 'missing_incremental' AS difference_type, *
FROM missing;
~~~

Expected là 0 dòng. Runner phải chuyển việc có diff thành thất bại, không chỉ kiểm tra SELECT có chạy xong hay không.

EXCEPT thường loại trùng; EXCEPT ALL xét số lần xuất hiện. Vì thế phép so đa tập giúp bắt trường hợp incremental có thêm một bản sao giống hệt. Hai phía phải có cột và kiểu tương thích. [PostgreSQL 16 — Combining Queries](https://www.postgresql.org/docs/16/queries-union.html).

Thực hiện phép so tương tự cho current_state theo các cột nghiệp vụ và change_seq mới nhất có ý nghĩa. Thêm kiểm tra khóa duy nhất để thông báo lỗi rõ ràng, thay vì chỉ xuất hiện một dòng diff không giải thích grain.

### 6.4. So những gì và không so những gì

| Thuộc tính | Cách xử lý |
|---|---|
| Khóa, trạng thái, giá trị tiền | So chính xác theo hợp đồng |
| Số lần xuất hiện | Giữ để phát hiện trùng |
| Kiểu, precision/scale, timezone | Kiểm tra schema riêng |
| NULL | Không biến thành 0 hoặc chuỗi rỗng để làm hai phía khớp |
| Số thực | Chỉ dùng sai số nếu có căn cứ, nêu rõ tuyệt đối/tương đối |
| Thứ tự dòng bảng | Không yêu cầu giống nếu hợp đồng không quy định |
| run_id, thời điểm vật lý ghi | Có thể khác; loại khỏi phép so nghiệp vụ theo danh sách rõ |
| Cutoff, phiên bản nguồn/logic | Phải xác nhận tương thích, không tùy ý bỏ qua |

Không loại mọi timestamp hoặc mọi cột “khó so”. updated_at nghiệp vụ có thể là dữ liệu cần bảo vệ, khác với loaded_at kỹ thuật của lần chạy.

Checksum và tổng toàn cục có thể giúp sàng lọc ở quy mô lớn, nhưng không thay thế phép so đủ chi tiết khi cần kết luận chính xác. Hai khoản lệch ngược chiều có thể làm tổng bằng nhau. Cũng không cộng USD và EUR thành một tổng tiền chung để đối chiếu.

### 6.5. So ở nhiều cutoff

Chạy chuỗi 3 → 4 → 5 → 6 → 7 → 8, và dựng full tại từng mốc. Expected tổng hợp:

| Cutoff | Ngày 10 USD | Ngày 11 EUR | Ngày 12 EUR |
|---:|---|---|---|
| 3 | count 2, amount 3000 | count 1, amount 3000 | Không có dòng |
| 4 | count 2, amount 3200 | count 1, amount 3000 | Không có dòng |
| 5 | count 1, amount 1200 | count 1, amount 3000 | Không có dòng |
| 6 | count 2, amount 1700 | count 1, amount 3000 | Không có dòng |
| 7 | count 2, amount 1700 | Không có dòng | count 1, amount 3500 |
| 8 | count 2, amount 1700 | Không có dòng | count 1, amount 3500 |

Cutoff 8 không đổi aggregate nhưng thêm O5 cancelled vào trạng thái sống. Vì vậy chỉ so aggregate sẽ không bắt được mọi lỗi ở bước đó.

So từng mốc giúp định vị thay đổi gây sai, thay vì chỉ thấy kết quả cuối lệch. Nó còn phát hiện lỗi tạm thời có thể bị một batch sau vô tình sửa.

### 6.6. Thay đổi cách chia batch

Với cùng dữ liệu và cùng cutoff cuối, thử các cách chia độc lập:

~~~text
A: 3 -> 8
B: 3 -> 4 -> 8
C: 3 -> 5 -> 6 -> 8
D: 3 -> 4 -> 5 -> 6 -> 7 -> 8
~~~

Kết quả nghiệp vụ cuối phải giống nhau và giống full tại 8 theo hợp đồng này.

Lựa chọn phiên bản cuối trong một batch cần đúng khi một khóa có nhiều thay đổi. Không yêu cầu mọi thao tác trung gian đều được ghi vào bảng hiện tại nếu sản phẩm chỉ lưu trạng thái cuối, nhưng log và cơ chế xử lý không được làm mất thứ tự cần thiết.

Nếu pipeline cố ý công bố các trạng thái trung gian khác nhau theo batch, các phiên bản trung gian vật lý có thể khác. Điều cần so là những mốc và cam kết nghiệp vụ đã định, không số tệp hoặc số lần commit giống nhau.

## 7. Kiểm thử tiến độ, retry và đồng thời

### 7.1. Chạy không có delta

Sau khi hoàn tất cutoff 8, chạy lại với nguồn vẫn chốt ở 8:

~~~text
Expected:
    current_state không đổi.
    aggregate không đổi.
    Không có thêm khóa hoặc lần cộng tiền.
    Tiến độ không lùi hoặc tạo xác nhận sai.
    Metadata có thể ghi thêm lần chạy không có thay đổi.
~~~

Test này phát hiện code append toàn bộ đầu ra hoặc cập nhật aggregate bằng cách cộng lại snapshot hiện tại.

Một batch không có thay đổi cho một model vẫn có thể có mốc nguồn mới được xác nhận. Cách ghi tiến độ trong trường hợp đó cần theo cơ chế nguồn; không suy rằng COUNT(delta)=0 có nghĩa đã đọc hết mọi thay đổi bắt buộc.

### 7.2. Phát lại cùng khoảng và phiên bản cũ

Thử retry (3,8] sau khi nó đã được ghi thành công. Đích phải giữ kết quả cuối, không thêm tác động.

Một ca riêng phát lại thay đổi cũ của O2 sau tombstone. Nếu bảng hiện tại đã xóa O2 và writer chỉ làm “không thấy khóa thì insert”, bản cũ có thể làm O2 sống lại.

Cần cơ chế phù hợp: không nhận lại thay đổi ngoài tiến độ đã hoàn tất, so phiên bản mới nhất theo khóa hoặc giữ tombstone/ledger đủ lâu. Test phải bao phủ đúng phạm vi bảo đảm; trạng thái có TTL không chứng minh chống phát lại mãi mãi.

Với cùng định danh thay đổi nhưng payload khác, không dùng ON CONFLICT để âm thầm ghi đè nếu hợp đồng coi đó là xung đột nguồn. Đó là một ca cần báo và xử lý riêng.

### 7.3. Lỗi giữa ghi đích và lưu cursor

Hai vị trí lỗi quan trọng:

| Vị trí | Rủi ro |
|---|---|
| Cursor lên 8 nhưng dữ liệu mới chưa được ghi đủ | Lần sau bỏ qua thay đổi chưa áp dụng |
| Đích đã ghi xong nhưng cursor vẫn 3 | Lần sau xử lý lại cùng thay đổi |

Trong một hệ có thể giao dịch chung, kiểm tra tính nguyên tử của dữ liệu và tiến độ theo thiết kế. Trong nhiều hệ lưu trữ, cần giao thức phục hồi, mã thao tác ổn định và kiểm chứng đích.

Một kịch bản:

~~~text
Given:
    Đích đúng tại 3.
When:
    Chạy (3,8], tạo lỗi có kiểm soát sau một bước đã biết.
    Khởi động lại hoặc retry theo đường sản phẩm.
Then:
    Sau phục hồi, đích đúng tại 8.
    Không có dữ liệu dở dang được công bố ngoài hợp đồng.
    Cursor chỉ xác nhận phạm vi thực sự hoàn tất.
    Retry không nhân đôi tác động đã commit.
~~~

Đọc bảng đích thật để xác minh. Mock writer trả success không chứng minh side effect thực tế đã đúng.

### 7.4. Dữ liệu mới tới trong lúc chạy

Giả sử run đã chốt cutoff 8, rồi nguồn có change_seq 9. Run hiện tại không được đọc 9 ở một bước nhưng loại 9 ở bước khác, rồi công bố một trạng thái trộn.

Test cần kiểm tra:

- Cutoff được giữ cố định cho toàn run và các phụ thuộc cần thiết.
- Phiên bản được công bố ghi nhận đúng mốc.
- Thay đổi 9 được xử lý trong run tiếp theo.
- Không có thay đổi <= 8 bị bỏ do cách nguồn xác nhận chưa đủ.

Nếu source sequence không bảo đảm tất cả <= 8 đã commit và nhận đủ, MAX(sequence)=8 chưa phải cutoff đáng tin. Cần metadata hoặc giao thức nguồn phù hợp trước khi phép kiểm thử tương đương có ý nghĩa.

### 7.5. Hai run chồng lấn

Hai run cùng đọc cursor 3 rồi ghi đích có thể tạo trùng hoặc ghi phiên bản cũ đè mới.

Có thể serialize theo dataset, dùng cơ chế compare-and-set cho tiến độ, kiểm soát phiên bản khi ghi hoặc giao thức khác. Bài kiểm thử phải kích hoạt đúng xung đột mà triển khai cần chịu, rồi xác nhận chỉ trạng thái hợp lệ được công bố.

Một test chỉ chạy tuần tự không chứng minh an toàn khi bộ điều phối cho phép song song. Ngược lại, nếu hợp đồng triển khai bảo đảm chỉ một run cho một dataset, cần kiểm tra cơ chế bảo đảm đó thay vì giả định.

## 8. Những thay đổi không nằm trong batch fact

### 8.1. Bảng tham chiếu thay đổi

Giả sử model vật hóa phân loại đơn theo phân khúc hiện tại của khách. Bảng đơn không đổi, nhưng khách C1 chuyển từ nhóm A sang B. Full rebuild với danh mục mới có thể phân loại lại các đơn cũ; incremental chỉ nhìn thay đổi ở fact sẽ giữ nhóm A.

Test phải xác định đúng nghĩa:

- Nếu dùng thuộc tính hiện tại, thay đổi danh mục có thể làm nhiều fact lịch sử bị ảnh hưởng.
- Nếu dùng thuộc tính có hiệu lực tại thời điểm đơn, cần join đúng phiên bản theo thời gian; không tự phân loại lại bằng giá trị hiện tại.
- Nếu kết quả không vật hóa thuộc tính mà join khi đọc, ranh giới cần kiểm tra nằm ở truy vấn phục vụ thay vì cập nhật cột fact.

Chốt phiên bản danh mục cho cả hai đường và đưa thay đổi phụ thuộc vào phép kiểm thử. “Không có delta ở bảng đơn” không chứng minh đầu ra model phải giữ nguyên.

### 8.2. Window function và phụ thuộc nhiều dòng

Một thay đổi có thể ảnh hưởng rộng hơn khóa vừa sửa:

| Phép biến đổi | Phạm vi có thể bị ảnh hưởng |
|---|---|
| Rank trong nhóm | Các bản ghi khác cùng nhóm |
| Tổng lũy kế | Các mốc sau điểm thay đổi |
| Tổng trượt 7 ngày kết thúc mỗi ngày | Thay đổi ngày d có thể ảnh hưởng d đến d+6 |
| Sessionization | Các sự kiện lân cận có thể bị nối/tách phiên |
| Chọn bản mới nhất | Các phiên bản và tombstone của cùng khóa |
| Phân bổ tỷ trọng | Các thành viên còn lại khi mẫu số nhóm đổi |

Không lọc input quá sớm chỉ để giảm số dòng mà làm mất ngữ cảnh phép tính. Một test có dòng không đổi nhưng cần tham gia cửa sổ hoặc nhóm giúp phát hiện điều đó.

Đường full và incremental phải cùng định nghĩa biên thời gian và cách xử lý late data. Nếu một bên chủ ý bỏ dữ liệu ngoài thời hạn, ghi rõ phạm vi đối chiếu hoặc dùng đối chứng mô phỏng cùng chính sách.

### 8.3. Đổi logic cần cập nhật lịch sử hay không?

Giả sử phiên bản model mới đổi cách tính giá trị cho mọi đơn. Chỉ xử lý các đơn mới theo logic mới sẽ làm bảng chứa hai cách tính.

Để test migration:

~~~text
Given:
    Đích lịch sử do logic v1 tạo.
    Hợp đồng mới v2 phải áp cho toàn bộ phạm vi đã định.

When:
    Chạy quy trình nâng cấp/backfill theo thiết kế.

Then:
    Kết quả khớp full rebuild v2 tại cùng cutoff.
    Không còn bản ghi lịch sử dùng cách tính v1
    trong phạm vi yêu cầu chuyển đổi.
~~~

Đây là phép so có chủ đích giữa trạng thái ban đầu v1 và đích cuối cần đạt v2. Không yêu cầu chỉ một batch mới tự sửa toàn lịch sử nếu sản phẩm có bước migration riêng; test phải chạy đúng quy trình đó.

Nếu hợp đồng cố ý giữ cách tính theo thời điểm hiệu lực, full rebuild cũng phải tái hiện quy tắc theo giai đoạn. Không lấy một biểu thức v2 áp đều mọi lịch sử làm oracle sai.

### 8.4. Đổi schema không đồng nghĩa backfill giá trị

Thêm cột ở đích chỉ tạo khả năng lưu giá trị; các dòng cũ có thể vẫn NULL hoặc giữ giá trị cũ.

dbt có on_schema_change cho incremental, nhưng tài liệu nêu các hành vi đó không tự backfill giá trị cho cột mới trên các bản ghi cũ. Cần có kế hoạch cập nhật lịch sử nếu hợp đồng yêu cầu. [dbt — Incremental models và schema change](https://docs.getdbt.com/docs/build/incremental-models#what-if-the-columns-of-my-incremental-model-change).

Một test chỉ assert cột tồn tại sẽ bỏ sót sai lệch so với full rebuild. Thêm expected cho dòng cũ, dòng mới và dòng được sửa sau thay đổi schema.

Kiểm tra cả kiểu, đơn vị và dữ liệu được ghi đọc lại. Nếu đổi precision hoặc cách diễn giải thời gian, một schema có vẻ tương thích vẫn có thể tạo giá trị khác.

### 8.5. Cửa sổ nhìn lại là một giả định có giới hạn

Đọc lại ba ngày gần nhất có thể xử lý dữ liệu tới muộn trong khoảng đó, nhưng không chứng minh sửa được một thay đổi sáu tháng trước.

Ca kiểm thử cần có:

- Thay đổi ngay trong khoảng nhìn lại.
- Thay đổi đúng biên.
- Thay đổi ngoài khoảng.
- Update/delete của bản ghi cũ.
- Phiên bản backfill hoặc đối soát định kỳ được thiết kế cho phần ngoài bảo đảm.

Nếu hệ thống chấp nhận độ trễ hữu hạn, ghi phạm vi bảo đảm và đường xử lý ngoại lệ. Không chỉnh fixture chỉ còn dữ liệu trong lookback rồi kết luận incremental luôn tương đương full.

## 9. Áp dụng với dbt, Spark và quy trình DataOps

### 9.1. Kiểm tra cả bootstrap lẫn nhánh incremental

Trong dbt, is_incremental() phụ thuộc vào việc model đã tồn tại dạng table, cấu hình incremental và không chạy full refresh; SQL cần hợp lệ ở cả hai nhánh. [dbt — is_incremental](https://docs.getdbt.com/docs/build/incremental-models#understand-the-is_incremental-macro).

Do đó cần ít nhất:

- Đích chưa tồn tại.
- Đích có schema nhưng rỗng.
- Đích đã có dữ liệu và tiến độ.
- Đường rebuild được yêu cầu rõ ràng.
- Dữ liệu mới không làm thay đổi output.
- Một hoặc nhiều batch có update/delete.

Bảng tồn tại nhưng rỗng là ca dễ gặp khi MAX trên đích trả NULL. Nếu bộ lọc không có xử lý đúng, có thể không nhận dòng nào ngay từ lần tiếp theo.

### 9.2. Unique key và điều kiện quét đích

unique_key cần khớp grain; các giá trị khóa thiếu hoặc không duy nhất có thể làm việc khớp/cập nhật sai tùy chiến lược. Khai báo cấu hình không thay cho kiểm tra dữ liệu khóa. [dbt — Unique key](https://docs.getdbt.com/docs/build/incremental-models#defining-a-unique-key).

Với aggregate của bài, khóa là (order_day, currency), không chỉ order_day. Với current_state, khóa là order_id. Dùng cùng một cấu hình khóa cho cả hai model sẽ không đúng ý nghĩa.

Một tối ưu hạn chế vùng tìm bản ghi đích cũng có thể thay đổi kết quả. Ví dụ chỉ cho writer tìm đích có order_day từ ngày 11 trở đi, trong khi O1 cũ nằm ngày 10. Bản sửa O1 có thể không khớp bản cũ, dẫn đến thêm bản sao hoặc lỗi ràng buộc thay vì update.

Test phải có bản ghi đích nằm ngoài vùng quét tối ưu và thay đổi liên quan đến nó. Giảm lượng scan chỉ được chấp nhận khi vẫn giữ hợp đồng hoặc giới hạn đã công bố.

Tombstone nguồn không tự biến thành thao tác xóa đúng ở mọi materialization. Kiểm tra code được sinh, hành vi adapter và kết quả đích thay vì dựa vào tên chiến lược.

### 9.3. Spark và lakehouse

Trong Spark hoặc một engine phân tán, giữ cùng nguyên tắc:

- Tập thay đổi có phiên bản hoặc cutoff.
- Khóa và thứ tự nguồn đủ để chọn trạng thái.
- Vùng ảnh hưởng bao gồm giá trị cũ và mới.
- Writer thực thi đúng update/delete/thay phân vùng.
- Retry không làm tăng tác động.
- Phiên bản công bố có thể truy vết.

Chạy test trên engine và format đích cần thiết cho ranh giới đang được kiểm chứng. Logic DataFrame pass với dữ liệu nhỏ chưa chứng minh overwrite, merge hoặc việc đọc snapshot đồng thời đúng trên hệ lưu trữ mục tiêu.

Không reset checkpoint hay xóa bảng đích giữa mọi lần test incremental rồi vẫn gọi đó là kiểm tra trạng thái qua nhiều batch. Cleanup namespace giữa các kịch bản độc lập là đúng; reset giữa các bước của cùng kịch bản có thể xóa phần rủi ro cần kiểm tra.

### 9.4. Lưu bằng chứng đối soát

Một kết quả kiểm thử nên nêu:

~~~text
test_id và fixture_version
code_version và contract_version
source_cutoff hoặc snapshot_ids
reference_versions
initial_state_version
danh sách khoảng incremental đã chạy
full_output_version và incremental_output_version
schema_result
current_state_diff
aggregate_diff
key_constraints_result
cursor/result_publication_checks
engine/adapter/config_version liên quan
~~~

Nếu có diff, lưu khóa thiếu/thừa và giá trị khác. Metadata “row_count bằng nhau” không đủ giải thích.

Bộ điều phối có thể chạy hai đường trong namespace thử rồi gọi bước so. Công cụ DataOps lưu kết quả và lineage giúp nối diff về thay đổi nguồn hoặc bước tính toán.

Full rebuild trong kiểm thử nên ở đích đối chứng riêng. Nếu quy trình triển khai thực sự cần rebuild, nó là thao tác phát hành có kế hoạch công bố và phục hồi riêng; phép test không cần phá trạng thái đang được so để lấy kết quả.

## 10. Tách tính đúng khỏi hiệu năng

Sau khi hai đường khớp, mới đánh giá mức tiết kiệm:

| Chỉ số | Ý nghĩa |
|---|---|
| Số dòng/byte quét | Có thật sự giảm đọc dữ liệu không |
| Phân vùng được đọc/ghi | Vùng ảnh hưởng có hợp lý không |
| Thời gian xử lý | Chi phí và độ trễ trong điều kiện đo |
| Tài nguyên/chi phí | Mức tiết kiệm thực tế |
| Lượng state và lịch sử cần giữ | Khả năng duy trì dài hạn |
| Chi phí retry/backfill | Hành vi khi sự cố hoặc sửa lịch sử |

Một thuật toán tên incremental nhưng vẫn quét toàn bộ nguồn có thể đúng mà chưa đạt mục tiêu hiệu năng. Ngược lại, chỉ quét một ngày chạy rất nhanh có thể sai vì bỏ update ngày cũ.

So hiệu năng cần điều kiện tương đương về tài nguyên, lượng dữ liệu, cache và phạm vi. Một fixture tám thay đổi dùng kiểm tra hành vi, không thể kết luận pipeline đủ nhanh cho production.

Không dùng kết quả hiệu năng để bỏ qua diff dữ liệu. Nếu cần chấp nhận độ trễ cập nhật hoặc tính gần đúng, đó là một thay đổi hợp đồng cần expected và giới hạn riêng.

## 11. Bài tập tự kiểm tra

Các câu dùng fixture ở mục 3, trừ dữ kiện bổ sung được nêu. Các biến thể độc lập, không cộng dồn giữa câu.

### Câu 1 — Tính trạng thái cuối

Tại cutoff 8:

1. Có bao nhiêu khóa đơn từng xuất hiện, bao nhiêu đơn còn sống và bao nhiêu đơn paid được tính?
2. Liệt kê các dòng aggregate expected.
3. Vì sao nhóm ngày 11 EUR phải biến mất?
4. Vì sao O5 phải có trong current_state nhưng không có đóng góp paid?

### Câu 2 — Bộ lọc theo ngày sự kiện

T0 tại cutoff 3 có MAX(order_day) = 2024-01-11.

Một incremental job chỉ đọc thay đổi có order_day > giá trị đó.

1. Những thay đổi nào trong 4..8 có thể bị bỏ?
2. Tombstone O2 có được biểu thức ngày nhận vào không?
3. Vì sao đổi > thành >= vẫn chưa giải quyết update và dữ liệu muộn ngày 10?
4. Cần dùng khái niệm tiến độ nào theo hợp đồng fixture?

### Câu 3 — Tính lại nhóm nhưng không xóa nhóm rỗng

Một triển khai cập nhật đúng ngày 10 USD thành 1700 và thêm ngày 12 EUR = 3500, nhưng không xóa ngày 11 EUR cũ.

1. Kết quả incremental có những dòng nào?
2. Phép so hai chiều phải báo dòng gì?
3. Vì sao chỉ kiểm tra những nhóm có output mới có thể không phát hiện?
4. Chọn tập affected_groups nào để sửa đúng?

### Câu 4 — Dòng không đổi cũng thuộc nhóm cần tính lại

Biến thể độc lập có thêm O6 paid, ngày 2024-01-10, USD, amount_minor = 700 ở trạng thái ban đầu. O6 không có thay đổi sau đó.

1. Kết quả cuối ngày 10 USD là gì?
2. Một bước chỉ tổng hợp O1 và O4 mới sau delta sẽ sai thế nào?
3. Cần lấy dữ liệu thành viên nhóm từ đâu?

### Câu 5 — Tương đương nhưng vẫn sai

Hai đường cùng có lỗi quên loại status cancelled trước khi tổng hợp. Chúng vẫn so với nhau không có diff.

1. Có thể kết luận hợp đồng đúng không?
2. Fixture nhỏ sẽ xuất hiện thêm nhóm nào?
3. Assertion độc lập nào cần có?
4. Vì sao việc dùng chung code cho hai đường không loại bỏ nhu cầu expected nghiệp vụ?

### Câu 6 — Retry và cursor

Một run xử lý 3 → 8 ghi aggregate xong nhưng mất phản hồi trước khi cập nhật cursor. Sau đó retry:

1. Nếu writer cộng output mới vào tổng hiện có thì rủi ro gì?
2. Test cần quan sát những trạng thái nào?
3. Nếu cursor lại được ghi lên 8 trước khi dữ liệu hoàn tất, rủi ro khác là gì?
4. Mô tả Given/When/Then cho quy trình phục hồi.

### Câu 7 — Thay đổi schema

Model thêm một cột phân loại cần có giá trị cho cả lịch sử. Incremental tạo được cột nhưng chỉ điền cho đơn mới. Full rebuild có giá trị cho mọi đơn.

1. Đây có phải một khác biệt chỉ về metadata được phép bỏ qua không?
2. Cần test dòng nào?
3. Quy trình nào phải có để đạt hợp đồng mới?
4. Khi nào việc full áp một phân loại hiện tại cho toàn bộ lịch sử lại có thể là oracle sai?

## 12. Gợi ý tự đối chiếu

### Câu 1

Có năm khóa từng xuất hiện: O1 đến O5. Bốn đơn sống là O1, O3, O4, O5. Ba đơn paid là O1, O3, O4.

Expected:

~~~text
2024-01-10, USD, count=2, amount=1700
2024-01-12, EUR, count=1, amount=3500
~~~

O3 là thành viên duy nhất của ngày 11 EUR và đã chuyển sang ngày 12. Nhóm cũ rỗng nên phải bỏ dòng theo hợp đồng.

O5 vẫn là một đơn tồn tại với trạng thái cancelled; chỉ phép tổng hợp paid loại đóng góp của nó. Nếu xóa O5 khỏi trạng thái sống chỉ vì không góp tổng, bảng current_state không còn phản ánh đúng nguồn.

### Câu 2

Thay đổi 4 của O1 và 6 của O4 thuộc ngày 10 nên bị bỏ. Thay đổi 5 là tombstone không có ngày, biểu thức so sánh với NULL không TRUE nên cũng không nhận nó.

Thay đổi 7 và 8 thuộc ngày 12 có thể được đọc. Tuy nhiên nhận chúng chưa đủ để làm sạch ngày 11 nếu thuật toán không biết nhóm cũ của O3.

Đổi > thành >= với ngày 11 vẫn bỏ ngày 10 và không giải quyết tombstone thiếu ngày. Trong fixture, phải đọc thay đổi theo khoảng change_seq đã được nguồn chốt đầy đủ, rồi tính vùng ảnh hưởng theo trạng thái trước/sau.

### Câu 3

Incremental có ba dòng:

~~~text
2024-01-10, USD, count=2, amount=1700
2024-01-11, EUR, count=1, amount=3000   <- thừa
2024-01-12, EUR, count=1, amount=3500
~~~

Phép inc_result EXCEPT ALL full_result báo dòng ngày 11 EUR thừa. Phía ngược lại không có dòng thiếu nếu hai dòng còn lại đều đúng.

Nếu chỉ kiểm tra ngày 10 và 12 vì chúng xuất hiện trong output mới, ngày 11 nằm ngoài phạm vi assert. affected_groups phải gồm ngày 10 USD, ngày 11 EUR và ngày 12 EUR; bước thay thế cần xóa kết quả cũ cả khi nhóm tính lại không trả dòng.

### Câu 4

Ngày 10 có O1 = 1200, O4 = 500 và O6 = 700, nên count = 3, amount = 2400.

Chỉ lấy các đơn thay đổi O1 và O4 cho count = 2, amount = 1700, bỏ O6 dù nó vẫn thuộc nhóm. Bước tính lại cần đọc toàn bộ trạng thái hiện tại của nhóm sau khi áp thay đổi, hoặc dùng thuật toán đóng góp có đủ before/after và trạng thái tương đương.

### Câu 5

Không có diff chỉ chứng minh hai đường giống nhau theo phép so, chưa chứng minh đúng hợp đồng.

Lỗi sẽ thêm nhóm 2024-01-12 USD, count = 1, amount = 900 từ O5. Golden expected ở mục 3 phải khẳng định nhóm này không có và chỉ ba đơn paid góp tổng.

Một biểu thức sai dùng chung dễ tạo lỗi giống nhau. Kết hợp expected nhỏ, test nhánh nghiệp vụ và phép so giữa đường full/incremental để bảo vệ cả ý nghĩa lẫn hành vi trạng thái.

### Câu 6

Writer cộng snapshot đầu ra một lần nữa có thể nhân tiền hoặc count. Retry phải giữ nguyên các dòng expected, trạng thái hiện tại và tiến độ nguồn cuối; cần đọc dữ liệu đã commit và phiên bản công bố, không chỉ xem log worker.

Nếu cursor đi trước dữ liệu, run tiếp theo có thể bỏ qua các thay đổi còn thiếu. Điều đó gây mất cập nhật thay vì chỉ lặp xử lý.

Một kịch bản tốt cố định điểm lỗi sau khi ghi đích nhưng trước xác nhận tiến độ, rồi gọi lại đường phục hồi thật. Expected là đích đúng tại 8, không trùng hoặc cộng lặp, cursor xác nhận đúng phạm vi hoàn tất và không có phiên bản dở dang được phục vụ.

Cần một kịch bản độc lập cho lỗi trước khi đích hoàn tất. Test không được tự sửa bảng bằng full rebuild trước khi đánh giá cơ chế phục hồi incremental.

### Câu 7

Cột phân loại là dữ liệu nghiệp vụ nên không được bỏ khỏi phép so chỉ vì nó mới được thêm. Cần kiểm tra dòng lịch sử không đổi, dòng mới, dòng vừa được sửa và schema/kiểu của cột.

Quy trình cần backfill hoặc rebuild/migration theo phạm vi hợp đồng. Chỉ tạo schema đích chưa chứng minh giá trị lịch sử đã được tính.

Nếu phân loại phải theo hiệu lực tại thời điểm đơn, full rebuild dùng danh mục hiện tại để áp đều lịch sử là oracle sai. Hai đường phải cùng dùng quy tắc phiên bản theo thời gian đã xác định, với dữ liệu tham chiếu đủ để tái hiện.

## 13. Tài liệu tham khảo

- [dbt — Configure incremental models](https://docs.getdbt.com/docs/build/incremental-models): nhánh incremental, khóa, rebuild và schema change.
- [dbt — Incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy): các chiến lược và sự phụ thuộc adapter.
- [PostgreSQL 16 — Combining Queries](https://www.postgresql.org/docs/16/queries-union.html): EXCEPT và EXCEPT ALL.
- [PostgreSQL 16 — Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html): phạm vi snapshot khi đọc dữ liệu.
