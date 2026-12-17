# Kiểm tra độ đầy đủ, tính duy nhất, hợp lệ và nhất quán

Một pipeline chạy thành công chỉ cho biết các tác vụ đã hoàn tất theo điều kiện kỹ thuật của chúng. Để đưa dữ liệu vào kho dữ liệu hoặc lakehouse, kỹ sư dữ liệu còn phải xác định: có nhận đủ dữ liệu cần thiết không, có ghi lặp thực thể không, giá trị có tuân thủ quy tắc không và các giá trị có mâu thuẫn với nhau không.

Bài học tập trung vào bốn câu hỏi đó và cách chuyển chúng thành phép kiểm tra có phạm vi, mẫu số, bằng chứng lỗi và quyết định sử dụng dữ liệu. Các nguyên tắc áp dụng cho luồng theo lô lẫn thời gian thực; phần SQL dùng một lô nhỏ để người học theo dõi được từng dòng.

Sau bài học, bạn có thể:

- Phân biệt độ đầy đủ, tính duy nhất, tính hợp lệ và tính nhất quán.
- Viết quy tắc theo đơn vị dữ liệu mà mỗi dòng đại diện, thay vì chỉ nhìn tên cột.
- Tính tỷ lệ đạt với mẫu số rõ ràng và xử lý đúng dữ liệu thiếu.
- Đọc kết quả SQL, nhận ra trường hợp “không thấy lỗi” nhưng chưa đủ bằng chứng để kết luận đạt.
- Gắn kết quả kiểm tra với quyết định công bố dữ liệu và cách điều tra nguyên nhân.

## 1. Bốn chiều chất lượng trả lời các câu hỏi khác nhau

| Chiều chất lượng | Câu hỏi chính | Ví dụ trong bảng đơn hàng |
|---|---|---|
| Độ đầy đủ — completeness | Các bản ghi và giá trị bắt buộc đã có đủ chưa? | Có đủ các đơn trong danh sách nguồn; mỗi đơn có khách hàng |
| Tính duy nhất — uniqueness | Một thực thể có bị biểu diễn nhiều lần ngoài quy định không? | Mỗi mã đơn chỉ xuất hiện một lần trong bảng ở cấp đơn |
| Tính hợp lệ — validity | Giá trị có đúng kiểu, định dạng, miền và khoảng cho phép không? | Trạng thái thuộc tập được chấp nhận; số tiền không âm |
| Tính nhất quán — consistency | Những giá trị có liên quan có phù hợp với nhau không? | Thành tiền bằng số lượng nhân đơn giá; mã khách tồn tại trong bảng tham chiếu |

Cách phân biệt này tương ứng với bốn chiều trong [Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework). Một tập dữ liệu có thể đầy đủ và hợp lệ nhưng vẫn sai so với thực tế. Chẳng hạn, một số điện thoại đúng định dạng có thể thuộc về người khác.

Các chiều không phải những hộp hoàn toàn tách biệt. Một mã khách không có trong danh mục có thể được phân loại là vi phạm miền giá trị hoặc vi phạm quan hệ tham chiếu. Nhóm cần thống nhất cách gọi để phân công xử lý; điều quyết định vẫn là điều kiện kiểm tra cụ thể.

Không nên lấy trung bình bốn tỷ lệ rồi kết luận “chất lượng đạt 97%”. Một lỗi trùng khóa có thể làm nhân đôi số tiền ở phép nối dù các cột khác đều đạt 100%. Quy tắc phục vụ báo cáo tài chính và quy tắc phục vụ phân tích thăm dò cũng có thể cần mức chấp nhận khác nhau.

## 2. Xác định hợp đồng kiểm tra trước khi viết SQL

Một quy tắc hữu ích phải nói rõ **kiểm tra dữ liệu nào, theo nghĩa nào, tại thời điểm nào và xử lý kết quả ra sao**.

| Thành phần | Điều cần ghi rõ |
|---|---|
| Đối tượng và phiên bản | Bảng, model, snapshot hoặc phiên bản dữ liệu được kiểm tra |
| Phạm vi | Nguồn, phân vùng, khoảng thời gian, trạng thái nghiệp vụ được đưa vào |
| Đơn vị của một dòng — grain | Một đơn, một dòng hàng, một sự kiện hay một phiên bản thực thể |
| Khóa | Khóa đơn hoặc khóa ghép xác định một dòng theo grain |
| Điều kiện bắt buộc | Cột nào phải có giá trị, trong điều kiện nào |
| Định nghĩa giá trị thiếu | Chỉ NULL hay bao gồm chuỗi rỗng, khoảng trắng, mã thay thế |
| Nguồn đối chiếu | Manifest, danh sách khóa nguồn, danh mục hoặc bảng tham chiếu, cùng phiên bản |
| Cách đo | Số đạt, số lỗi, số chưa đánh giá, mẫu số và đơn vị tính |
| Quyết định | Ngưỡng đạt, trường hợp dừng công bố, trường hợp cảnh báo |
| Truy vết | Mã quy tắc, phiên bản quy tắc, lần chạy và người chịu trách nhiệm |

Ví dụ, “order_id phải duy nhất” chưa đủ nếu bảng chứa nhiều cửa hàng. Khóa có thể là (store_id, order_id). Nếu một dòng là một mặt hàng trong đơn, khóa có thể là (order_id, line_id); nhiều dòng cùng order_id khi đó là đúng thiết kế.

Tương tự, “đủ dữ liệu ngày 10” cần quy định múi giờ và thời điểm chốt. Với cột thời gian, có thể chọn khoảng nửa mở từ 00:00 UTC ngày 10 đến trước 00:00 UTC ngày 11, viết là [S, E). Phạm vi này tránh tính trùng bản ghi đúng thời điểm E vào hai ngày. Dữ liệu theo thời điểm phát sinh và dữ liệu theo thời điểm nhận có thể tạo ra hai tập khác nhau, vì vậy phải chọn một cách diễn giải.

### NULL không đại diện cho mọi dạng thiếu

Trong SQL, NULL khác chuỗi rỗng, chuỗi chỉ chứa khoảng trắng, chuỗi 'null' và số 0. Phải định nghĩa cách nhận diện thiếu theo từng cột:

- Với mã khách dạng text, có thể coi NULL và chuỗi rỗng sau khi bỏ khoảng trắng là thiếu.
- Với số tiền, 0 có thể là giá trị hợp lệ; thay NULL bằng 0 sẽ thay đổi ý nghĩa nghiệp vụ.
- Với ngày kết thúc hợp đồng đang hiệu lực, NULL có thể là trạng thái hợp lệ theo mô hình.

Nếu chuẩn hóa mã, hãy quy định rõ chữ hoa/thường và khoảng trắng có mang nghĩa hay không. Giữ lại giá trị gốc để điều tra; không tùy ý đổi mã rồi coi dữ liệu nguồn đã đúng.

## 3. Bộ dữ liệu minh họa và quy tắc nghiệp vụ

Toàn bộ số liệu sau là **ví dụ giáo dục tự tạo**, không phải dữ liệu vận hành. Các câu lệnh được trình bày theo cú pháp **PostgreSQL 16** và chưa được thực thi trong bài.

### 3.1. Phạm vi và dữ liệu đối chiếu

Giả sử nguồn đã chốt một lô đơn hàng có thời điểm phát sinh trong ngày **2024-01-10 UTC**. Ba bảng bên dưới là các snapshot cố định của cùng lần chốt:

- **orders_candidate**: dữ liệu ứng viên đã lọc đúng phạm vi ngày; grain mong đợi là một dòng cho một order_id.
- **expected_orders**: danh sách khóa mà nguồn xác nhận phải có trong lô, gồm O1 đến O10. Danh sách này được lấy độc lập từ bản kiểm soát của nguồn, không suy ra từ bảng ứng viên.
- **customer_ref**: snapshot danh mục khách hàng tương ứng, gồm C1, C2, C3, C4; khóa không thiếu và không trùng.

Mỗi đơn trong ví dụ chỉ có một mặt hàng, không có thuế, chiết khấu, hoàn tiền hoặc phụ phí. Tất cả trạng thái, kể cả cancelled, vẫn lưu giá trị gốc của đơn theo cùng công thức. Vì thế:

~~~text
amount_minor = quantity × unit_price_minor
~~~

Đơn vị tiền là đơn vị nhỏ nhất: với USD và EUR trong ví dụ, 100 đơn vị nhỏ bằng 1 đơn vị tiền chính. Không cộng USD với EUR thành một tổng tiền chung. Giá trị đơn cũng không tự động có nghĩa là doanh thu đã ghi nhận.

Quy tắc bắt buộc của lô:

1. order_id và customer_id phải có giá trị không rỗng; mỗi order_id xuất hiện đúng một lần.
2. Mọi khóa trong expected_orders phải xuất hiện; không được có khóa ngoài danh sách.
3. status chỉ nhận paid, pending hoặc cancelled; currency chỉ nhận USD hoặc EUR.
4. quantity là số nguyên dương; unit_price_minor và amount_minor là số nguyên không âm, đều bắt buộc.
5. customer_id phải tham chiếu được đến customer_ref.
6. Công thức thành tiền phải đúng. Nếu thiếu một toán hạng, kiểm tra công thức ghi nhận **NOT_EVALUATED**; kiểm tra độ đầy đủ vẫn ghi nhận lỗi.

### 3.2. Các dòng ứng viên

NULL trong bảng biểu thị giá trị SQL NULL, không phải chuỗi ký tự.

| row_no | order_id | customer_id | status | currency | quantity | unit_price_minor | amount_minor |
|---:|---|---|---|---|---:|---:|---:|
| 1 | O1 | C1 | paid | USD | 2 | 1500 | 3000 |
| 2 | O2 | C2 | paid | USD | 1 | 4000 | 4000 |
| 3 | O3 | C3 | pending | EUR | 1 | 2000 | 2000 |
| 4 | O3 | C3 | pending | EUR | 1 | 2000 | 2000 |
| 5 | O4 | NULL | paid | USD | 1 | 500 | 500 |
| 6 | O5 | C2 | settled | USD | 1 | 700 | 700 |
| 7 | O6 | C9 | cancelled | USD | 1 | 800 | 800 |
| 8 | O7 | C4 | paid | EUR | 1 | 900 | 950 |
| 9 | O8 | C1 | paid | USD | 1 | 1000 | NULL |
| 10 | O9 | C2 | paid | USD | 1 | 1100 | -1100 |

row_no chỉ là định danh dòng tiếp nhận để tìm bằng chứng, không phải khóa nghiệp vụ. Hai dòng 3 và 4 giống nhau ở mọi cột nghiệp vụ.

### 3.3. SQL dựng ví dụ trong một phiên riêng

Các bảng tạm dưới đây chỉ phục vụ minh họa. orders_candidate cố ý chưa có ràng buộc duy nhất trên order_id và chưa có khóa ngoại để dữ liệu lỗi có thể xuất hiện trong vùng ứng viên.

~~~sql
CREATE TEMP TABLE orders_candidate (
    row_no integer PRIMARY KEY,
    order_id text,
    customer_id text,
    status text,
    currency text,
    quantity bigint,
    unit_price_minor bigint,
    amount_minor bigint
);

INSERT INTO orders_candidate VALUES
    (1,  'O1', 'C1', 'paid',      'USD', 2, 1500,  3000),
    (2,  'O2', 'C2', 'paid',      'USD', 1, 4000,  4000),
    (3,  'O3', 'C3', 'pending',   'EUR', 1, 2000,  2000),
    (4,  'O3', 'C3', 'pending',   'EUR', 1, 2000,  2000),
    (5,  'O4', NULL, 'paid',      'USD', 1,  500,   500),
    (6,  'O5', 'C2', 'settled',   'USD', 1,  700,   700),
    (7,  'O6', 'C9', 'cancelled', 'USD', 1,  800,   800),
    (8,  'O7', 'C4', 'paid',      'EUR', 1,  900,   950),
    (9,  'O8', 'C1', 'paid',      'USD', 1, 1000,  NULL),
    (10, 'O9', 'C2', 'paid',      'USD', 1, 1100, -1100);

CREATE TEMP TABLE expected_orders (
    order_id text PRIMARY KEY
);

INSERT INTO expected_orders VALUES
    ('O1'), ('O2'), ('O3'), ('O4'), ('O5'),
    ('O6'), ('O7'), ('O8'), ('O9'), ('O10');

CREATE TEMP TABLE customer_ref (
    customer_id text PRIMARY KEY
);

INSERT INTO customer_ref VALUES ('C1'), ('C2'), ('C3'), ('C4');
~~~

Các cột số đã dùng kiểu bigint nên ví dụ không chứa lỗi chuyển chuỗi sang số. Trong pipeline nhận CSV hoặc JSON, cần kiểm tra việc phân tích kiểu ở bước tiếp nhận, lưu giá trị gốc cùng lý do không chuyển được; việc kiểm tra khoảng giá trị ở bảng đã có kiểu không chứng minh mọi dòng nguồn đã được đọc thành công.

## 4. Kiểm tra độ đầy đủ ở nhiều cấp

### 4.1. Đầy đủ giá trị bắt buộc trong các dòng đã nhận

Với một cột bắt buộc trên mọi dòng trong phạm vi:

~~~text
Tỷ lệ đầy đủ của cột
= số dòng có giá trị được coi là hiện diện
  / tổng số dòng phải có giá trị
~~~

Câu lệnh sau đo customer_id và amount_minor. Chính sách của ví dụ coi customer_id thiếu nếu NULL hoặc rỗng sau khi bỏ khoảng trắng đầu/cuối; với amount_minor, chỉ NULL được xem là thiếu.

~~~sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NOT NULL
    ) AS customer_present_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS customer_missing_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(customer_id), '') IS NOT NULL
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS customer_completeness_pct,
    COUNT(amount_minor) AS amount_present_rows,
    COUNT(*) - COUNT(amount_minor) AS amount_missing_rows,
    ROUND(
        100.0 * COUNT(amount_minor) / NULLIF(COUNT(*), 0),
        2
    ) AS amount_completeness_pct
FROM orders_candidate;
~~~

Kết quả dự kiến:

| Chỉ số | Giá trị |
|---|---:|
| received_rows | 10 |
| customer_present_rows | 9 |
| customer_missing_rows | 1 |
| customer_completeness_pct | 90,00% |
| amount_present_rows | 9 |
| amount_missing_rows | 1 |
| amount_completeness_pct | 90,00% |

Trong PostgreSQL, COUNT(*) đếm dòng, còn COUNT(cột) đếm các dòng mà biểu thức không NULL. SUM cũng bỏ qua giá trị NULL; SUM trên tập không có dòng trả về NULL. Vì vậy một tổng tiền vẫn có số không có nghĩa mọi dòng đều có số tiền. [Tài liệu aggregate của PostgreSQL 16](https://www.postgresql.org/docs/16/functions-aggregate.html).

Hệ số 100.0 giúp phép tính tỷ lệ dùng số thập phân. NULLIF ở mẫu số ngăn chia cho 0; nó không thay thế cho chính sách đối với tập rỗng.

Để lấy bằng chứng thay vì chỉ giữ phần trăm:

~~~sql
SELECT row_no, order_id, customer_id, amount_minor
FROM orders_candidate
WHERE NULLIF(BTRIM(customer_id), '') IS NULL
   OR amount_minor IS NULL
ORDER BY row_no;
~~~

Truy vấn trả dòng 5 và 9. Nếu đo **tỷ lệ dòng có đủ tất cả trường bắt buộc**, hai dòng này đều chưa đầy đủ, còn tám dòng khác đầy đủ: 8/10 = 80%. Đó là chỉ số khác với tỷ lệ đầy đủ của riêng customer_id hoặc amount_minor. Các cột bắt buộc còn lại đều đã có giá trị trong bộ ví dụ.

Quy tắc có điều kiện cần đổi mẫu số. Chẳng hạn, nếu chỉ đơn đã giao bắt buộc có delivered_at, mẫu số là số đơn đã giao, không phải toàn bộ đơn. Đồng thời cần một quy tắc riêng bảo đảm status đủ và hợp lệ; nếu status thiếu khiến dòng bị loại khỏi tập “đã giao”, phép đo có điều kiện có thể che mất vấn đề.

### 4.2. Đầy đủ bản ghi so với nguồn kỳ vọng

Không thể phát hiện một đơn hoàn toàn vắng mặt bằng cách tìm NULL trong bảng ứng viên. Phải có thông tin độc lập về tập cần nhận.

Trong ví dụ, COUNT(*) bằng 10, đúng bằng số đơn kỳ vọng. Tuy nhiên O3 được nhận hai lần và O10 chưa có. So sánh tổng số dòng sẽ bỏ sót tình huống này.

Tìm khóa còn thiếu:

~~~sql
SELECT e.order_id
FROM expected_orders AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM orders_candidate AS o
    WHERE o.order_id = e.order_id
)
ORDER BY e.order_id;
~~~

Kết quả là O10. Tìm khóa ngoài phạm vi:

~~~sql
SELECT DISTINCT o.order_id
FROM orders_candidate AS o
WHERE NULLIF(BTRIM(o.order_id), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM expected_orders AS e
      WHERE e.order_id = o.order_id
  )
ORDER BY o.order_id;
~~~

Truy vấn thứ hai không trả khóa nào trong bộ ví dụ. DISTINCT ở đây chỉ dùng để trình bày danh sách khóa ngoài phạm vi một lần; nó không sửa bảng ứng viên.

Đo độ phủ tập khóa kỳ vọng:

~~~sql
SELECT
    COUNT(*) AS expected_keys,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM orders_candidate AS o
            WHERE o.order_id = e.order_id
        )
    ) AS matched_expected_keys,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE EXISTS (
                SELECT 1
                FROM orders_candidate AS o
                WHERE o.order_id = e.order_id
            )
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS expected_key_coverage_pct
FROM expected_orders AS e;
~~~

Kết quả là 10 khóa kỳ vọng, 9 khóa đã thấy, độ phủ 90%. Mỗi khóa kỳ vọng chỉ được tính một lần dù bảng ứng viên có nhiều bản sao.

Phép đo này giả định expected_orders đáng tin và cùng phạm vi với orders_candidate. Nếu danh sách nguồn cũng thiếu O10, kết quả sẽ tạo cảm giác đầy đủ sai. Cần biết nguồn tạo bản kiểm soát, thời điểm chốt, số lượng, phiên bản và cơ chế xác nhận hoàn tất.

Khi nguồn chỉ cung cấp số dòng kỳ vọng mà không cung cấp khóa, so sánh số dòng vẫn có ích nhưng không chứng minh hai tập bản ghi giống nhau. Nên mô tả kết luận là “đạt kiểm tra số lượng”, không nâng thành “không thiếu bản ghi”.

### 4.3. Đầy đủ phân vùng, tệp và nguồn đóng góp

Một bảng có thể không có NULL nhưng thiếu toàn bộ dữ liệu của một cửa hàng hoặc một giờ. Khi đó cần một tập kỳ vọng ở cấp cao hơn:

| Đối tượng kỳ vọng | Dấu hiệu cần kiểm tra |
|---|---|
| Tệp nguồn | Danh sách tệp đã xác nhận, số tệp đã nhận và khả năng đọc |
| Phân vùng ngày/giờ | Các khoảng bắt buộc có được tạo và chốt không |
| Nguồn hoặc đơn vị | Mỗi hệ thống, cửa hàng, khu vực cần đóng góp đã gửi đủ chưa |
| Lô tiếp nhận | Lô có trạng thái hoàn tất hay mới nhận một phần |
| Dữ liệu sau biến đổi | Những khóa bị mất qua lọc, phép nối hoặc bước chuyển kiểu |

Đo trước và sau các biến đổi giúp tìm nơi dữ liệu biến mất. Nếu raw có đủ O10 nhưng bảng ứng viên không có, hãy xem điều kiện lọc, lỗi phân tích kiểu hoặc phép nối trong pipeline trước khi quy lỗi cho nguồn.

Một INNER JOIN có thể làm mất dòng không khớp danh mục. Khi đo chất lượng, nên giữ tập đầu vào và gắn cờ không khớp, để mẫu số không tự giảm sau phép nối.

### 4.4. Tập rỗng cần được diễn giải riêng

Có ba tình huống khác nhau:

- Nguồn xác nhận kỳ vọng 10 đơn nhưng nhận 0: độ phủ khóa là 0%, lô không đạt.
- Nguồn xác nhận không phát sinh đơn, tập kỳ vọng và tập ứng viên đều rỗng: có thể đạt kiểm tra đối soát tập; tỷ lệ đầy đủ trường có mẫu số 0 nên ghi là không áp dụng.
- Không có dữ liệu và chưa nhận được xác nhận nguồn: chưa đủ bằng chứng để kết luận, ghi UNKNOWN hoặc trạng thái tương đương.

Một truy vấn “trả các dòng có customer_id NULL” trả về 0 dòng trong cả ba tình huống. Do đó không được dùng kết quả đó làm bằng chứng duy nhất cho việc lô đã đầy đủ.

## 5. Kiểm tra tính duy nhất theo khóa và grain

### 5.1. Trùng khóa không đồng nghĩa với trùng toàn bộ dòng

Có ít nhất hai hiện tượng:

- **Bản sao giống nhau về nghiệp vụ**: O3 ở dòng 3 và 4 có cùng nội dung, thường cần điều tra phát lại hoặc tiếp nhận lặp.
- **Cùng khóa nhưng nội dung khác nhau**: hai dòng O3 có số tiền hoặc trạng thái khác nhau. Đây có thể là lỗi, hoặc là nhiều phiên bản hợp lệ nếu bảng được thiết kế lưu lịch sử.

Đối với bảng ở cấp đơn của ví dụ, cả hai hiện tượng đều vi phạm yêu cầu một dòng cho mỗi order_id. Nếu bảng là nhật ký thay đổi, cần khóa sự kiện hay khóa (order_id, version), không áp đặt quy tắc của bảng snapshot.

Truy vấn nhóm khóa:

~~~sql
SELECT order_id, COUNT(*) AS occurrences
FROM orders_candidate
WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY order_id;
~~~

Kết quả: O3 có 2 lần xuất hiện. Khóa thiếu được kiểm tra riêng bằng quy tắc độ đầy đủ. Không để một nhóm NULL bị diễn giải thành một thực thể nghiệp vụ bị trùng.

Để lấy đầy đủ các dòng nằm trong nhóm trùng:

~~~sql
WITH keyed_rows AS (
    SELECT
        o.*,
        COUNT(*) OVER (
            PARTITION BY order_id
        ) AS key_occurrences
    FROM orders_candidate AS o
    WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
)
SELECT *
FROM keyed_rows
WHERE key_occurrences > 1
ORDER BY order_id, row_no;
~~~

Kết quả gồm cả dòng 3 và 4. Nếu chỉ giữ dòng có ROW_NUMBER() > 1, bạn đang lấy số dòng dư theo thứ tự đã chọn, không phải tất cả dòng bị ảnh hưởng. Thứ tự tiếp nhận cũng chưa chứng minh dòng nào đúng.

### 5.2. Phân biệt các chỉ số trùng lặp

Với các nhóm khóa không thiếu, gọi n(k) là số dòng của khóa k:

~~~text
Số nhóm khóa trùng = số khóa có n(k) > 1

Số dòng thuộc nhóm trùng = tổng n(k) trên các nhóm n(k) > 1

Số dòng dư so với một dòng mỗi khóa
= tổng [n(k) - 1] trên các nhóm n(k) > 1
~~~

Trong bộ ví dụ:

| Chỉ số | Kết quả |
|---|---:|
| Tổng số dòng | 10 |
| Số khóa phân biệt | 9 |
| Số nhóm khóa trùng | 1 |
| Số dòng thuộc nhóm trùng | 2 |
| Số dòng dư | 1 |
| Tỷ lệ khóa phân biệt trên số dòng | 9/10 = 90% |
| Tỷ lệ dòng thuộc nhóm chỉ có một dòng | 8/10 = 80% |

Hai tỷ lệ cuối đều có thể được dùng trong báo cáo, nhưng không được gọi cùng một tên mơ hồ như “tỷ lệ duy nhất”. Hãy đặt tên theo công thức thực tế.

SQL đo số nhóm, số dòng ảnh hưởng và số dòng dư:

~~~sql
WITH key_counts AS (
    SELECT order_id, COUNT(*) AS n
    FROM orders_candidate
    WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
    GROUP BY order_id
)
SELECT
    COUNT(*) FILTER (WHERE n > 1) AS duplicate_key_groups,
    COALESCE(SUM(n) FILTER (WHERE n > 1), 0)
        AS rows_in_duplicate_groups,
    COALESCE(SUM(n - 1) FILTER (WHERE n > 1), 0)
        AS excess_rows
FROM key_counts;
~~~

COALESCE ở đây chuyển tổng không có nhóm lỗi thành số lượng lỗi bằng 0. Đây là phép biểu diễn một số đếm, khác với việc biến số tiền chưa biết thành 0. Kiểm tra độ đầy đủ lô vẫn cần thực hiện riêng.

Nếu order_id chỉ duy nhất trong từng cửa hàng, hãy GROUP BY store_id, order_id và kiểm tra sự hiện diện của cả hai thành phần. Nếu cần duy nhất trên toàn bộ bảng, chỉ kiểm tra phân vùng hôm nay không bắt được khóa hôm nay trùng với dữ liệu các ngày trước.

### 5.3. Không dùng DISTINCT như một quyết định nghiệp vụ

SELECT DISTINCT có thể bỏ bản sao hoàn toàn giống nhau ở tập cột được chọn. Nó không quyết định đúng khi hai bản ghi cùng khóa khác số tiền hoặc khác phiên bản. Nếu có row_no, thời điểm tiếp nhận hoặc mã lần chạy trong SELECT, hai bản sao nghiệp vụ còn có thể không bị loại.

Trước khi khử trùng, cần xác định:

1. Khóa biểu diễn thực thể hay sự kiện nào.
2. Nguyên nhân phát lại và liệu hai bản ghi có cùng mã sự kiện hay không.
3. Quy tắc chọn phiên bản: số phiên bản, thứ tự nguồn hoặc thời điểm hiệu lực nào là căn cứ.
4. Cách xử lý khi không thể phân thắng bại bằng quy tắc.
5. Cách lưu bản gốc và dấu vết đã loại hoặc hợp nhất.

Trong ví dụ, ngay cả khi loại một bản sao O3 theo chính sách đã phê duyệt, O10 vẫn thiếu. Khử trùng thành công không giải quyết được độ đầy đủ.

## 6. Kiểm tra tính hợp lệ theo miền nghiệp vụ

### 6.1. Từ đúng kiểu đến đúng điều kiện

Kiểu dữ liệu là lớp kiểm tra đầu tiên, không bao phủ toàn bộ tính hợp lệ:

| Lớp kiểm tra | Ví dụ | Điều chưa được chứng minh |
|---|---|---|
| Chuyển kiểu | Chuỗi số lượng chuyển được thành bigint | Số lượng có thể vẫn âm |
| Định dạng | Mã có hình thức O rồi đến chữ số | Mã có thể không thuộc lô cần nhận |
| Khoảng giá trị | quantity > 0 | Giá trị có thể sai so với đơn thực tế |
| Miền giá trị | status thuộc paid, pending, cancelled | Trạng thái có thể không khớp sự kiện nguồn |
| Điều kiện nghiệp vụ | Ngày giao không trước ngày đặt | Hai ngày có thể cùng bị ghi sai |

Một số tiền không âm và đúng kiểu chỉ cho biết nó thỏa quy tắc đã nêu. Để biết số tiền có chính xác không, cần đối chiếu nguồn có thẩm quyền hoặc chứng từ phù hợp.

Miền hợp lệ còn phụ thuộc phiên bản hợp đồng. Nếu nguồn bổ sung trạng thái refunded, pipeline dùng danh sách cũ sẽ báo vi phạm. Cần điều tra thay đổi hợp đồng và ý nghĩa trạng thái đó trước khi mở rộng danh sách; không tự chấp nhận mọi giá trị mới chỉ để kiểm tra chuyển xanh.

### 6.2. Kiểm tra tập trạng thái cho phép

Một truy vấn trả các dòng không thỏa yêu cầu “trạng thái có mặt và thuộc tập cho phép”:

~~~sql
SELECT row_no, order_id, status
FROM orders_candidate
WHERE (status IN ('paid', 'pending', 'cancelled')) IS NOT TRUE
ORDER BY row_no;
~~~

Kết quả dự kiến là dòng 6, O5, status = settled. Chín dòng còn lại đạt quy tắc này.

Trong PostgreSQL, phép so sánh thông thường với NULL cho kết quả chưa biết; WHERE chỉ giữ kết quả TRUE. IS NOT TRUE bắt cả FALSE và UNKNOWN. IS DISTINCT FROM hỗ trợ so sánh khác nhau có xét NULL như một giá trị so sánh. [Tài liệu phép so sánh PostgreSQL 16](https://www.postgresql.org/docs/16/functions-comparison.html).

Vì vậy, khi một cột bắt buộc có giá trị, chỉ viết WHERE status NOT IN (...) sẽ chưa đủ để tìm cả trường hợp status NULL. Có hai cách thiết kế rõ ràng:

- Một quy tắc riêng tìm giá trị thiếu, một quy tắc miền chỉ đánh giá các giá trị có mặt.
- Một quy tắc kết hợp mà thiếu hoặc ngoài miền đều là không đạt, như truy vấn trên.

Cả hai cách đều có thể dùng. Cần đặt tên và mẫu số sao cho người đọc hiểu đúng; không trộn hai cách giữa các lần chạy.

### 6.3. Phân biệt “hợp lệ khi có giá trị” và “bắt buộc, hợp lệ”

Xét amount_minor không âm:

~~~sql
SELECT
    COUNT(*) AS scope_rows,
    COUNT(amount_minor) AS evaluated_rows,
    COUNT(*) FILTER (
        WHERE amount_minor IS NULL
    ) AS not_evaluated_rows,
    COUNT(*) FILTER (
        WHERE amount_minor >= 0
    ) AS valid_non_null_rows,
    COUNT(*) FILTER (
        WHERE amount_minor < 0
    ) AS invalid_non_null_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_minor >= 0
        ) / NULLIF(COUNT(amount_minor), 0),
        2
    ) AS validity_among_present_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_minor >= 0
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS present_and_valid_pct
FROM orders_candidate;
~~~

Kết quả dự kiến:

| Chỉ số | Giá trị | Diễn giải |
|---|---:|---|
| scope_rows | 10 | Mọi dòng phải có số tiền |
| evaluated_rows | 9 | Chín dòng có thể xét không âm |
| not_evaluated_rows | 1 | Dòng 9 chưa có số tiền |
| valid_non_null_rows | 8 | Tám giá trị không âm |
| invalid_non_null_rows | 1 | Dòng 10 có giá trị âm |
| validity_among_present_pct | 88,89% | 8/9 trong các giá trị đã có |
| present_and_valid_pct | 80,00% | 8/10 vừa có vừa hợp lệ |

Tỷ lệ 88,89% không bao gồm vấn đề thiếu số tiền. Tỷ lệ 80% là một quy tắc kết hợp, gồm cả sự hiện diện và khoảng giá trị. Báo cáo cần giữ tên chỉ số và mẫu số tương ứng.

Để lấy các dòng vi phạm quy tắc kết hợp:

~~~sql
SELECT row_no, order_id, amount_minor
FROM orders_candidate
WHERE (amount_minor >= 0) IS NOT TRUE
ORDER BY row_no;
~~~

Truy vấn trả dòng 9 và 10, với hai nguyên nhân khác nhau: thiếu và âm. Khi lưu bằng chứng, nên gắn mã nguyên nhân riêng để chọn cách khắc phục.

Trong bộ ví dụ, quantity và unit_price_minor đều đạt kiểm tra bắt buộc và khoảng giá trị, currency đều thuộc USD hoặc EUR. Điều này không làm các quy tắc thừa: cần chúng để phát hiện những thay đổi ở các lô khác.

### 6.4. Một quy tắc hợp lệ cần diễn đạt được ngoại lệ

“Amount không âm” chỉ đúng với phạm vi đơn không có hoàn tiền của ví dụ. Nếu bảng lưu cả hoàn tiền, giá trị âm có thể hợp lệ tùy loại giao dịch. Khi đó cần xét loại giao dịch, đơn gốc và cách biểu diễn số tiền, thay vì dùng ngưỡng chung.

Tương tự, định dạng email hay số điện thoại chỉ là bước kiểm tra hình thức. Không nên dùng một biểu thức chính quy đơn giản làm bằng chứng địa chỉ có thể liên lạc được. Hãy ghi rõ điều mà quy tắc thực sự chứng minh.

## 7. Kiểm tra tính nhất quán trong và giữa các bảng

### 7.1. Nhất quán giữa các trường trong một dòng

Với hợp đồng đã nêu, amount_minor phải bằng quantity nhân unit_price_minor. Để phân biệt không đủ toán hạng với sai công thức:

~~~sql
SELECT
    row_no,
    order_id,
    amount_minor,
    quantity::numeric * unit_price_minor
        AS expected_amount_minor,
    CASE
        WHEN quantity IS NULL
          OR unit_price_minor IS NULL
          OR amount_minor IS NULL
            THEN 'NOT_EVALUATED'
        WHEN amount_minor::numeric
             = quantity::numeric * unit_price_minor
            THEN 'PASS'
        ELSE 'FAIL'
    END AS arithmetic_result
FROM orders_candidate
ORDER BY row_no;
~~~

Ép quantity sang numeric trước phép nhân giúp tránh việc hai số bigint lớn gây tràn trong phép nhân bigint. Với dữ liệu tiền theo đơn vị nhỏ nhất, ví dụ dùng so sánh bằng chính xác. Nếu hệ thống dùng số thực hoặc có quy tắc làm tròn, phải định nghĩa cách làm tròn và sai số được phép theo nghiệp vụ.

Kết quả cần chú ý:

| row_no | order_id | Giá trị thực | Giá trị theo công thức | Kết quả |
|---:|---|---:|---:|---|
| 8 | O7 | 950 | 900 | FAIL |
| 9 | O8 | NULL | 1000 | NOT_EVALUATED |
| 10 | O9 | -1100 | 1100 | FAIL |

Bảy dòng còn lại đạt công thức. Tỷ lệ đạt trong các dòng đủ toán hạng là 7/9, khoảng 77,78%; có hai dòng sai công thức và một dòng chưa đánh giá được. Chính sách ví dụ vẫn đánh giá công thức cho giá trị âm đã có kiểu số, nên dòng 10 đồng thời vi phạm tính hợp lệ và tính nhất quán.

Nếu muốn quy tắc kết hợp “phải đủ toán hạng và công thức đúng”, có thể viết:

~~~sql
SELECT row_no, order_id
FROM orders_candidate
WHERE (
    quantity IS NOT NULL
    AND unit_price_minor IS NOT NULL
    AND amount_minor IS NOT NULL
    AND amount_minor::numeric
        = quantity::numeric * unit_price_minor
) IS NOT TRUE
ORDER BY row_no;
~~~

Truy vấn kết hợp trả dòng 8, 9 và 10. Không được gọi ba dòng này đều là “sai phép nhân”: dòng 9 chưa có đủ dữ liệu để so sánh.

Đây cũng là lý do không thay NULL bằng 0 trước kiểm tra. Việc đó biến “chưa biết số tiền” thành “biết số tiền bằng 0”, làm đổi loại lỗi và có thể tác động các tổng downstream.

### 7.2. Nhất quán tham chiếu

Một đơn có customer_id = C9 không thiếu mã và mã có định dạng giống các mã khác, nhưng danh mục hiện tại không có C9.

Trước hết phải bảo đảm bảng tham chiếu đúng phiên bản, khóa đầy đủ và duy nhất. Trong ví dụ, PRIMARY KEY đã bảo đảm điều đó cho customer_ref. Trong hệ thống không thực thi ràng buộc, cần kiểm tra bảng tham chiếu bằng các quy tắc riêng.

Tìm mã có mặt nhưng không tham chiếu được:

~~~sql
SELECT o.row_no, o.order_id, o.customer_id
FROM orders_candidate AS o
WHERE NULLIF(BTRIM(o.customer_id), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customer_ref AS c
      WHERE c.customer_id = o.customer_id
  )
ORDER BY o.row_no;
~~~

Kết quả là dòng 7, O6, C9. Dòng 5 thiếu customer_id được theo dõi bởi quy tắc độ đầy đủ, không được tính là một mã có mặt nhưng mồ côi.

Trong chín dòng có customer_id, tám dòng khớp danh mục: tỷ lệ khớp khi có mã là 8/9, khoảng 88,89%. Nếu yêu cầu mọi đơn phải vừa có mã vừa tham chiếu được, tỷ lệ đạt là 8/10 = 80%.

NOT EXISTS diễn đạt trực tiếp việc không có bản ghi phù hợp. Nếu dùng NOT IN với truy vấn con có thể trả NULL, các mã không khớp có thể nhận kết quả UNKNOWN và bị bỏ qua trong WHERE. Nếu dùng LEFT JOIN để tính số lượng, khóa trùng ở bảng tham chiếu có thể nhân dòng và làm sai mẫu số. Dù EXISTS không nhân dòng, nó cũng không chứng minh bảng tham chiếu duy nhất; đó vẫn là một kiểm tra riêng.

### 7.3. Nhất quán theo thời điểm

Một mã có thể không khớp do lỗi dữ liệu, hoặc do so sánh hai snapshot ở những thời điểm khác nhau. Ví dụ, khách C9 đã được tạo trước đơn nhưng dữ liệu danh mục chưa tới nơi.

Cần xác định câu hỏi nghiệp vụ:

- Kiểm tra khách có tồn tại trong danh mục tại thời điểm chốt lô hay tại thời điểm đặt đơn?
- Bảng tham chiếu là trạng thái hiện tại hay lịch sử có khoảng hiệu lực?
- Nếu danh mục lưu lịch sử, phép nối phải lấy phiên bản nào và có bảo đảm mỗi thời điểm chỉ khớp một phiên bản không?
- Dữ liệu đến muộn được chờ bao lâu; khi nào từ “đang chờ” chuyển thành vi phạm cuối cùng?

Không tự động bỏ qua mã không khớp chỉ vì có khả năng dữ liệu đến muộn. Hãy ghi nhận trạng thái đang chờ cùng thời hạn và kiểm tra lại theo chính sách. Một lỗi thực thi truy vấn cũng không phải bằng chứng của dữ liệu không khớp: đó là ERROR của lần kiểm tra.

### 7.4. Đối soát giữa các bảng và tầng dữ liệu

Có thể kiểm tra các bất biến như:

- Mỗi khóa nguồn thuộc phạm vi phải có ở bảng đích, trừ các loại loại bỏ được quy định.
- Tổng giá trị trước và sau một phép biến đổi bảo toàn tiền phải khớp, theo cùng đồng tiền.
- Tổng dòng chi tiết phải phù hợp với bảng tổng hợp theo cùng ngày, trạng thái và quy tắc nghiệp vụ.
- Một đơn đã giao phải có thời điểm giao không trước thời điểm đặt.

Đối soát cần thống nhất đơn vị, múi giờ, điều kiện lọc, grain, phiên bản và thời điểm chốt. Không so sánh tổng các đơn paid với bảng chứa cả pending rồi diễn giải chênh lệch là mất dữ liệu.

Tổng bằng nhau cũng chưa chứng minh từng bản ghi đúng: một dòng tăng 100 và một dòng giảm 100 có thể bù nhau. Kết hợp kiểm tra số lượng, tập khóa, giá trị theo khóa và tổng theo nhóm phù hợp với mục đích.

## 8. Đọc kết quả tổng thể mà không đếm sai

### 8.1. Bảng kết quả cho lô minh họa

Các phép đo sau đều tính trên bộ dữ liệu gốc của ví dụ, chưa xóa bản sao hoặc sửa giá trị:

| Quy tắc/chỉ số | Kết quả | Điều cần diễn giải |
|---|---|---|
| Số dòng so với số khóa nguồn | 10 so với 10 | Bằng số lượng nhưng chưa đủ khóa |
| Độ phủ khóa nguồn | 9/10 = 90% | Thiếu O10 |
| Khóa ngoài danh sách nguồn | 0 | Chỉ nói về các khóa đã nhận |
| customer_id hiện diện | 9/10 = 90% | Dòng 5 thiếu |
| amount_minor hiện diện | 9/10 = 90% | Dòng 9 thiếu |
| Dòng đủ mọi trường bắt buộc | 8/10 = 80% | Dòng 5 và 9 chưa đầy đủ |
| Nhóm khóa trùng | 1 nhóm, 2 dòng, 1 dòng dư | O3 ở dòng 3 và 4 |
| Trạng thái thuộc miền | 9/10 = 90% | Dòng 6 có settled |
| Số tiền không âm, trong các giá trị đã có | 8/9 ≈ 88,89% | Dòng 10 âm; dòng 9 chưa đánh giá |
| Số tiền vừa có vừa không âm | 8/10 = 80% | Kết hợp hiện diện và hợp lệ |
| Tham chiếu khớp, trong các mã có mặt | 8/9 ≈ 88,89% | C9 ở dòng 7 không khớp |
| Mã khách vừa có vừa khớp | 8/10 = 80% | Dòng 5 và 7 không đạt |
| Công thức tiền khi đủ toán hạng | 7/9 ≈ 77,78% | Dòng 8, 10 sai; dòng 9 chưa đánh giá |

Tỷ lệ ở cấp dòng có thể bị tác động bởi bản sao: cả hai dòng O3 đều tham gia mẫu số và đều có đủ trường. Nếu sau này cần tỷ lệ ở cấp thực thể, phải tạo tập một dòng cho mỗi thực thể theo chính sách hợp nhất rõ ràng rồi tính lại; không gọi tỷ lệ ở cấp dòng là tỷ lệ ở cấp đơn.

### 8.2. Số vi phạm quy tắc không phải số dòng lỗi

Với chính sách kiểm tra tách riêng trong bài, bằng chứng lỗi ở các dòng đã nhận có thể biểu diễn như sau:

| row_no | Mã quy tắc vi phạm | Lý do |
|---:|---|---|
| 3 | order_key_unique | Thuộc nhóm O3 có hai dòng |
| 4 | order_key_unique | Thuộc nhóm O3 có hai dòng |
| 5 | customer_required | Thiếu customer_id |
| 6 | status_domain | Trạng thái settled ngoài miền |
| 7 | customer_reference | C9 không khớp danh mục |
| 8 | amount_arithmetic | 950 khác 900 |
| 9 | amount_required | Thiếu amount_minor |
| 10 | amount_nonnegative | -1100 là giá trị âm |
| 10 | amount_arithmetic | -1100 khác 1100 |

Bảng có **9 lần vi phạm nhưng chỉ 8 dòng khác nhau**. Dòng 10 vi phạm hai quy tắc. Dòng 9 còn có trạng thái NOT_EVALUATED ở kiểm tra công thức; trạng thái đó không phải một kết quả PASS.

O10 bị thiếu không có row_no trong tập ứng viên. Bằng chứng cần ghi order_id = O10 ở cấp khóa kỳ vọng, thay vì tạo ra một dòng ứng viên giả rồi trộn vào mẫu số. Không cộng số khóa thiếu với số dòng lỗi và gọi tổng đó là “số dòng hỏng”.

Nếu mục tiêu là tìm các dòng đã nhận đạt toàn bộ các quy tắc ở cấp dòng được nêu, chỉ dòng 1 và 2 đạt. Điều này vẫn không chứng minh lô đủ bản ghi, vì quy tắc độ phủ tập khóa còn không đạt.

### 8.3. Lưu kết quả đủ để giải thích và tái hiện

Một bản ghi kết quả quy tắc nên chứa ít nhất:

~~~text
dataset: orders_candidate
dataset_version: batch_20240110_v1
scope: event_date_utc=2024-01-10
rule_id: amount_nonnegative_when_present
rule_version: 1
reference_version: not_applicable
scope_rows: 10
evaluated_rows: 9
passed_rows: 8
failed_rows: 1
not_evaluated_rows: 1
pass_rate_denominator: evaluated_rows
pass_rate: 8/9
decision_threshold: failed_rows=0
result: FAIL
~~~

Đây là cấu trúc minh họa, không phải định dạng bắt buộc của một công cụ. Với quy tắc tính trên tập khóa kỳ vọng, thay các bộ đếm cấp dòng bằng bộ đếm cấp khóa và ghi rõ đơn vị. Gắn thêm mã lần chạy, thời điểm kiểm tra, vị trí bằng chứng, chủ sở hữu và phiên bản truy vấn trong hệ thống thực tế.

Phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Kiểm tra đã hoàn tất và thỏa điều kiện chấp nhận trong phạm vi đã định |
| FAIL | Kiểm tra đã hoàn tất và không thỏa điều kiện chấp nhận |
| NOT_EVALUATED | Một phần dữ liệu không được đánh giá theo chính sách, chẳng hạn thiếu toán hạng |
| UNKNOWN | Chưa đủ đầu vào hoặc thông tin để kết luận, chẳng hạn chưa nhận manifest chốt |
| ERROR | Không thực hiện được kiểm tra, chẳng hạn không đọc được snapshot tham chiếu |

Tên trạng thái có thể khác giữa các hệ thống, nhưng cần giữ sự phân biệt này. Nếu cho phép dữ liệu đã đánh giá đạt 100% trong khi còn nhiều dòng NOT_EVALUATED, dashboard phải thể hiện cả độ phủ đánh giá; quyết định công bố phải xét các quy tắc bắt buộc liên quan.

Bằng chứng nên đủ để tìm đúng dữ liệu lỗi: row_no hoặc khóa nguồn, mã quy tắc, giá trị quan sát, giá trị kỳ vọng khi có thể tính, mã lô và nguồn gốc. Chỉ lưu “tỷ lệ hôm nay 90%” sẽ khó xác định cần sửa ở đâu. Với dữ liệu nhạy cảm, lưu khóa định vị hoặc bằng chứng đã che phù hợp thay vì sao chép toàn bộ nội dung vào log chung.

## 9. Đưa kiểm tra vào pipeline và quyết định công bố

### 9.1. Kiểm tra tại điểm có đủ thông tin

Một cách bố trí trong pipeline kho dữ liệu hoặc lakehouse:

~~~mermaid
flowchart LR
    S["Nguồn và bản kiểm soát"] --> R["Raw có dấu vết nguồn"]
    R --> C["Dữ liệu ứng viên"]
    C --> Q["Kiểm tra trên phiên bản cố định"]
    F["Danh mục cùng phiên bản phù hợp"] --> Q
    Q --> E["Kết quả và bằng chứng"]
    E --> G{"Thỏa điều kiện công bố?"}
    G -->|Có| P["Công bố phiên bản đã kiểm tra"]
    G -->|Chưa| H["Giữ lô và điều tra"]
~~~

Ở vùng raw, ưu tiên kiểm tra tệp/lô, khả năng đọc, số bản ghi tiếp nhận và dấu vết chuyển kiểu. Sau chuẩn hóa, kiểm tra trường bắt buộc, khóa, miền và quan hệ. Sau biến đổi hoặc tổng hợp, thêm đối soát tập khóa và bất biến nghiệp vụ.

Nếu dữ liệu có thể thay đổi trong lúc các truy vấn kiểm tra chạy, các chỉ số có thể thuộc những trạng thái khác nhau của bảng. Chọn phiên bản hoặc snapshot cố định; khi công bố, phải đưa đúng phiên bản đã kiểm tra tới người dùng.

Lưu lineage giúp đi từ bằng chứng lỗi ở bảng đích về tệp nguồn, offset sự kiện hoặc tác vụ tạo ra dữ liệu đó. Nó cũng giúp phân biệt lỗi nguồn với lỗi do một phép nối hay điều kiện lọc trong pipeline.

### 9.2. Chọn ngưỡng theo tác động

Với ví dụ này, giả sử hợp đồng yêu cầu mọi quy tắc bắt buộc không có lỗi trước khi công bố. Lô phải được giữ lại vì có khóa thiếu, trùng khóa và các vi phạm khác. Đây là ngưỡng của tình huống minh họa, không phải ngưỡng chung cho mọi hệ thống.

Trong thực tế, có thể phân biệt:

- Quy tắc chặn công bố: lỗi làm sai khóa, mất bản ghi bắt buộc hoặc làm sai phép tính trọng yếu.
- Quy tắc cảnh báo: vẫn có thể sử dụng theo phạm vi và giới hạn được chủ dữ liệu chấp nhận.
- Quy tắc theo dõi xu hướng: phát hiện thay đổi bất thường để điều tra, chưa tự chứng minh vi phạm nghiệp vụ.

Khi dùng ngưỡng tỷ lệ, nên xem cả số lỗi tuyệt đối và phân bố. Tỷ lệ lỗi 0,1% trên một tỷ dòng vẫn là một triệu dòng; một trường quan trọng ở cửa hàng nhỏ có thể đạt 0% dù tỷ lệ toàn hệ thống nhìn rất cao. Đo theo nguồn, phân vùng hoặc nhóm nghiệp vụ có ý nghĩa bên cạnh số toàn cục.

Nếu cách ly dòng lỗi để tiếp tục xử lý phần còn lại, phải công bố rõ phần thiếu và mục đích sử dụng được phép. Không xóa lỗi khỏi mẫu số rồi báo tỷ lệ đầu vào đã tăng. Giữ riêng số đầu vào, số được chấp nhận, số bị cách ly và lý do.

### 9.3. Xử lý nguyên nhân trước khi sửa biểu hiện

| Hiện tượng | Hướng điều tra | Cách sửa cần tránh khi chưa có căn cứ |
|---|---|---|
| Thiếu O10 | Kiểm soát nguồn, danh sách tệp, lỗi đọc, lọc hoặc nối làm mất khóa | Tự sinh đơn giả để đủ số lượng |
| Trùng O3 | Phát lại lô, retry, khóa sự kiện, cơ chế ghi đích | SELECT DISTINCT toàn bảng mà không hiểu grain |
| Thiếu customer_id | Hợp đồng nguồn, ánh xạ cột, lỗi chuyển đổi | Điền một khách bất kỳ hoặc mã thay thế không được quy định |
| Trạng thái settled | Thay đổi miền nguồn, bảng ánh xạ, phiên bản hợp đồng | Thêm mọi giá trị vào miền cho phép |
| C9 không khớp | Độ trễ danh mục, sai snapshot, mã sai | Xóa đơn bằng INNER JOIN để kết quả còn lại đều khớp |
| Sai thành tiền | Đơn vị tiền, số lượng, quy tắc tính và biến đổi | Ghi đè số tiền theo công thức khi chưa biết trường nào sai |

Sau khi có bản sửa, tạo phiên bản ứng viên mới và kiểm tra lại cả các quy tắc có liên quan. Lưu mối liên hệ với phiên bản lỗi và quyết định sửa. Một lần chạy lại cần tránh tạo thêm bản sao, nếu không hoạt động khắc phục có thể làm tăng lỗi duy nhất.

### 9.4. Ánh xạ sang dbt và công cụ DataOps

dbt cung cấp các generic data test not_null, unique, accepted_values và relationships. Có thể viết singular test cho quy tắc nghiệp vụ bằng truy vấn trả các dòng vi phạm. Tài liệu mô tả cách test tìm bản ghi không thỏa điều kiện và kết quả không có dòng vi phạm trong phạm vi truy vấn. [Data tests của dbt](https://docs.getdbt.com/docs/build/data-tests).

Ánh xạ theo ý nghĩa:

| Nhu cầu | Kiểm tra tương ứng |
|---|---|
| Cột bắt buộc | not_null, cộng quy tắc chuỗi rỗng nếu hợp đồng yêu cầu |
| Khóa theo grain | unique hoặc quy tắc khóa ghép, cùng kiểm tra thành phần bắt buộc |
| Miền trạng thái | accepted_values theo phiên bản hợp đồng |
| Mã tham chiếu | relationships, cùng kiểm tra sự hiện diện của mã và chất lượng khóa tham chiếu |
| Đủ tập đơn nguồn | Quy tắc đối soát expected_orders với tập ứng viên |
| Công thức thành tiền | Quy tắc riêng trả dòng sai hoặc thiếu theo chính sách đã chọn |

Các test cột không tự chứng minh tập dữ liệu đủ phân vùng hoặc đủ đơn nguồn. Cần đọc đúng phạm vi, cách xử lý NULL và cấu hình mức nghiêm trọng của test đang dùng. Cú pháp cấu hình tùy phiên bản dự án; bài học này tập trung vào ý nghĩa quy tắc, không đưa một cấu hình YAML để áp dụng cho mọi phiên bản.

Với Spark hoặc công cụ xử lý phân tán, vẫn giữ cùng định nghĩa grain, phạm vi, tử số và mẫu số. Trước khi chuyển SQL giữa các hệ, kiểm tra ngữ nghĩa NULL, phép chia, ép kiểu, ràng buộc và hành vi lỗi. Số phân biệt gần đúng hoặc lấy mẫu có thể hỗ trợ quan sát ở quy mô lớn, nhưng không chứng minh không có trùng hoặc không có lỗi trong toàn tập khi hợp đồng yêu cầu kết luận chính xác.

### 9.5. Khi áp dụng cho luồng thời gian thực

Thay lô ngày bằng cửa sổ thời gian không làm biến mất câu hỏi “đã đủ chưa”. Cần định nghĩa cửa sổ theo thời điểm phát sinh hay nhận, giới hạn chờ dữ liệu đến muộn và thời điểm kết luận cuối cùng.

Ví dụ, độ phủ mới 90% trước thời điểm chốt có thể là trạng thái tạm thời. Sau thời hạn đã thỏa thuận, cùng con số đó có thể là FAIL. Lưu thời điểm đánh giá và trạng thái tạm thời/cuối cùng để người dùng hiểu kết quả.

Tính duy nhất cũng cần phạm vi: chống lặp trong một cửa sổ không chứng minh một sự kiện không được phát lại ở cửa sổ sau. Khóa sự kiện, khoảng lưu trạng thái và cách ghi đích cần phù hợp với thời gian phát lại có thể xảy ra. Các chi tiết thực thi có thể khác nhau; tiêu chí nghiệp vụ về một sự kiện hay một đơn vẫn phải rõ trước.

## 10. Bài tập tự kiểm tra

Dùng bộ dữ liệu và các quy tắc ở mục 3. Không sửa dữ liệu khi làm câu 1 và 2. Các phương án ở câu 3 **độc lập**, mỗi phương án bắt đầu lại từ bộ dữ liệu gốc; không cộng dồn thay đổi.

### Câu 1 — Chọn đúng mẫu số

Tính và giải thích:

1. Tỷ lệ hiện diện của customer_id trong các dòng đã nhận.
2. Độ phủ tập khóa nguồn.
3. Số nhóm khóa trùng, số dòng thuộc nhóm trùng và số dòng dư.
4. Tỷ lệ số tiền không âm trong những dòng đã có số tiền.
5. Tỷ lệ các dòng vừa có số tiền vừa có số tiền không âm.

Vì sao COUNT(*) = 10 không đủ để kết luận lô đã đầy đủ?

### Câu 2 — Phát hiện SQL tạo kết luận thiếu

Một kỹ sư dùng hai câu lệnh:

~~~sql
SELECT
    100.0 * COUNT(customer_id)
    / NULLIF(COUNT(customer_id), 0) AS completeness_pct
FROM orders_candidate;

SELECT row_no, order_id
FROM orders_candidate
WHERE amount_minor <> quantity::numeric * unit_price_minor
ORDER BY row_no;
~~~

Trả lời:

1. Câu đầu cho kết quả gì và vì sao không đo được độ đầy đủ bắt buộc của customer_id?
2. Câu thứ hai trả các dòng nào? Dòng nào cần chú ý nhưng không xuất hiện?
3. Hãy đề xuất cách đo hoặc truy vấn để không che mất vấn đề.

### Câu 3 — Kiểm tra lại sau một thay đổi

Tính kết quả từng phương án độc lập:

- **A:** Chỉ loại dòng 4 theo một chính sách khử trùng đã được xác nhận. Lô còn trùng order_id không? Đã đủ khóa nguồn chưa?
- **B:** Chỉ thêm dòng 11: O10, C1, paid, USD, quantity = 1, unit_price_minor = 600, amount_minor = 600. Độ phủ khóa đạt bao nhiêu? Tính duy nhất đã đạt chưa?
- **C:** Chỉ thay amount_minor ở dòng 9 từ NULL thành 0. Độ đầy đủ số tiền, số giá trị âm và số lỗi công thức thay đổi ra sao? Thay đổi này có chứng minh dữ liệu đã chính xác không?

### Câu 4 — Xây quy tắc cho grain khác

Một bảng mới lưu dòng hàng ở nhiều cửa hàng. order_id chỉ duy nhất trong từng cửa hàng; một đơn có nhiều line_id, và line_id chỉ duy nhất trong một đơn. Bảng chứa store_id, order_id, line_id, quantity, unit_price_minor, line_amount_minor, currency.

Nguồn cung cấp danh sách các bộ (store_id, order_id, line_id) kỳ vọng cho một lô đã chốt. Mỗi dòng hàng không có thuế hoặc giảm giá và chỉ dùng USD/EUR. Các mã khóa đều bắt buộc.

Hãy nêu:

1. Grain và khóa cần kiểm tra.
2. Cách kiểm tra đủ bản ghi.
3. Ít nhất hai quy tắc hợp lệ và một quy tắc nhất quán.
4. Thông tin cần lưu để tái hiện kết quả kiểm tra.

## 11. Gợi ý tự đối chiếu

### Câu 1

1. customer_id hiện diện ở 9/10 dòng, đạt 90%; dòng 5 thiếu.
2. Chín khóa kỳ vọng có mặt trong mười khóa, đạt 90%; thiếu O10.
3. Một nhóm trùng O3, hai dòng bị ảnh hưởng, một dòng dư.
4. Tám số tiền không âm trong chín giá trị đã có: 8/9 ≈ 88,89%.
5. Tám dòng vừa có vừa không âm trong mười dòng bắt buộc: 8/10 = 80%.

Mười dòng gồm hai bản sao O3 và thiếu O10. Tổng số dòng bằng số lượng kỳ vọng không chứng minh đúng tập khóa.

### Câu 2

Câu đầu trả 100 vì tử số và mẫu số đều là 9. Nó loại dòng thiếu khỏi cả hai vế nên không phản ánh yêu cầu mọi dòng phải có customer_id. Với chính sách chỉ xét NULL, dùng COUNT(customer_id) / COUNT(*); với chính sách cả chuỗi rỗng, dùng điều kiện hiện diện như mục 4.1 và vẫn lấy toàn bộ dòng bắt buộc làm mẫu số.

Câu thứ hai trả dòng 8 và 10. Dòng 9 không xuất hiện vì so sánh có toán hạng NULL không cho TRUE trong WHERE. Không được suy ra dòng 9 có công thức đúng.

Có thể tách kiểm tra hiện diện với kiểm tra công thức và ghi NOT_EVALUATED khi thiếu toán hạng. Nếu muốn một truy vấn lỗi kết hợp, dùng điều kiện đủ toán hạng và công thức đúng, rồi chọn các trường hợp điều kiện đó IS NOT TRUE như mục 7.1.

### Câu 3

| Phương án | Kết quả chính |
|---|---|
| A | Còn 9 dòng, 9 order_id khác nhau; không còn nhóm khóa trùng. Vẫn thiếu O10, độ phủ khóa vẫn là 9/10 = 90%. |
| B | Có 11 dòng, đủ 10 khóa kỳ vọng, độ phủ 100%. O3 vẫn trùng: một nhóm, hai dòng ảnh hưởng, một dòng dư. |
| C | Số tiền có đủ ở 10/10 dòng; vẫn có một giá trị âm ở dòng 10. Dòng 9 có 0 thay vì 1000 nên trở thành lỗi công thức. |

Trong C, kiểm tra công thức có 10 dòng được đánh giá, 7 đạt và 3 không đạt, không còn dòng NOT_EVALUATED. Số tiền vừa có vừa không âm tăng từ 8/10 lên 9/10, nhưng lỗi công thức tăng từ hai lên ba. Điền giá trị làm một chỉ số tốt hơn không có nghĩa dữ liệu đúng hơn; chưa có căn cứ nghiệp vụ để thay số tiền của O8 bằng 0.

### Câu 4

Grain là một dòng hàng trong một đơn của một cửa hàng. Khóa cần kiểm tra là (store_id, order_id, line_id); cả ba thành phần phải có mặt. order_id xuất hiện nhiều lần là bình thường.

Đối chiếu tập bộ ba kỳ vọng với tập bộ ba thực nhận để tìm khóa thiếu và khóa ngoài phạm vi. Dùng so sánh theo đủ ba thành phần; không nối chỉ theo order_id.

Ví dụ quy tắc hợp lệ: quantity là số nguyên dương, unit_price_minor và line_amount_minor là số nguyên không âm, currency thuộc USD/EUR. Quy tắc nhất quán: line_amount_minor bằng quantity nhân unit_price_minor theo giả định không thuế, giảm giá. Tiếp tục tách trạng thái thiếu toán hạng hoặc chọn quy tắc kết hợp một cách tường minh.

Để tái hiện, cần phiên bản dữ liệu ứng viên và danh sách kỳ vọng, phạm vi lô, thời điểm chốt, mã và phiên bản quy tắc, mẫu số, các bộ đếm, kết quả, cùng khóa hoặc vị trí bằng chứng. Các thông tin này cho phép biết kết luận thuộc dữ liệu nào, thay vì chỉ biết một tỷ lệ tại thời điểm dashboard được xem.

## 12. Tài liệu tham khảo

- [Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework): khung khái niệm các chiều chất lượng.
- [PostgreSQL 16 — Comparison Functions and Operators](https://www.postgresql.org/docs/16/functions-comparison.html): phép so sánh và xử lý NULL.
- [PostgreSQL 16 — Aggregate Functions](https://www.postgresql.org/docs/16/functions-aggregate.html): hành vi COUNT, SUM và các hàm tổng hợp.
- [dbt — Data tests](https://docs.getdbt.com/docs/build/data-tests): quy tắc generic và singular để kiểm tra dữ liệu.
