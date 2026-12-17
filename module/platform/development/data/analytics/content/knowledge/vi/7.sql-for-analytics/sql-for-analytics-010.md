# So sánh RANK và DENSE_RANK khi nhiều khách hàng có cùng doanh thu

Một nhóm kinh doanh muốn “xếp hạng khách hàng theo doanh thu để chọn những khách hàng đứng đầu”. Báo cáo SQL trả về hai khách hàng cùng doanh thu ở vị trí thứ 2. Vậy khách tiếp theo phải được đánh số **4** hay **3**? Cả hai cách đều hợp lý, nhưng chúng mô tả **hai ý nghĩa thứ hạng khác nhau**.

Trong **SQL cho phân tích**, RANK() và DENSE_RANK() là các *window function* dùng để xếp thứ tự các dòng theo giá trị được chỉ định. Chúng đều cho **cùng một thứ hạng** đối với các dòng bằng nhau theo biểu thức sắp xếp, nhưng khác nhau ở việc **có bỏ qua số thứ hạng sau nhóm hòa hay không**. Hiểu đúng sự khác biệt giúp nhà phân tích không chọn nhầm khách hàng “top 3”, không đếm sai số bậc doanh thu và không đưa ra khuyến nghị sai khi phân khúc khách hàng.

Trong **Data Analytics**, việc xếp hạng không chỉ để trình bày bảng: nó còn hỗ trợ chọn khách hàng ưu tiên, so sánh khu vực, lập phân khúc doanh thu và theo dõi thay đổi qua các kỳ. Khi viết SQL, Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết hay dự báo, người phân tích phải làm rõ **đơn vị**, **doanh thu**, **kỳ đo**, **điều kiện đủ tư cách** và **ý nghĩa của thứ hạng** trước khi kết luận.

Sau bài học, người học có thể:

- Diễn giải chính xác RANK(), DENSE_RANK() và ROW_NUMBER() khi có khách hàng hòa doanh thu.
- Dự đoán thứ hạng bằng tay, viết SQL tương ứng và giải thích vì sao thứ hạng bị “nhảy số”.
- Lựa chọn hàm phù hợp cho **top-N vị trí**, **top-N mức doanh thu phân biệt** hoặc **đúng N khách hàng**.
- Xếp hạng theo từng phân khúc bằng PARTITION BY mà không nhầm thứ hạng toàn hệ thống với thứ hạng trong nhóm.
- Tính doanh thu theo đúng mỗi khách hàng, tránh lỗi nhân dòng khi JOIN và xác định quy tắc xử lý giá trị NULL, số 0, hoàn tiền và nhiều loại tiền tệ.
- Kiểm tra chất lượng dữ liệu và trình bày kết quả để người ra quyết định hiểu rõ trường hợp hòa hạng.

## 1. Câu hỏi kinh doanh quyết định cách xếp hạng

Trước khi chọn hàm, hãy xác nhận người yêu cầu thực sự muốn gì:

| Cách diễn đạt của người dùng | Ý nghĩa có thể cần | Công cụ phù hợp |
| --- | --- | --- |
| “Mỗi khách đứng vị trí nào trong danh sách doanh thu?” | Vị trí kiểu thi đấu: bằng nhau cùng hạng, sau đó có khoảng trống | RANK() |
| “Có bao nhiêu mức doanh thu cao hơn khách này?” | Xếp theo các mức doanh thu phân biệt, không bỏ số | DENSE_RANK() |
| “Chọn đúng 10 khách đầu để mời, không quá 10” | Cần đúng số dòng, có quy tắc phá hòa minh bạch | ROW_NUMBER() với thứ tự phụ rõ ràng |
| “Lấy 3 mức doanh thu cao nhất, ai bằng mức ấy đều được chọn” | Chọn ba **giá trị doanh thu phân biệt** cao nhất | DENSE_RANK() <= 3 |
| “Lấy những người có vị trí thi đấu từ 1 đến 3, kể cả hòa” | Thứ hạng có khoảng trống; số khách có thể nhiều hơn 3 | RANK() <= 3 |
| “Chọn top 3 khách hàng có doanh thu cao nhất” | **Chưa rõ quy tắc hòa và giới hạn số người** | Hỏi để làm rõ trước khi chọn hàm |

Điểm quan trọng: **RANK() <= N có thể trả về nhiều hơn N dòng**, nếu nhiều khách hòa ở một hạng nằm trong ngưỡng. **DENSE_RANK() <= N** chọn tất cả các khách ở N mức doanh thu cao nhất, nên thường cũng nhiều hơn N dòng. Nếu mục tiêu là **chính xác N người**, cả hai không tự bảo đảm số lượng đó.

Ví dụ, với một danh sách doanh thu 20, 15, 15, 12, 12, 9 (triệu đồng), “top 2 theo RANK” có ba người (hạng 1, 2, 2), trong khi “top 2 theo DENSE_RANK” cũng có ba người nhưng vì có hai **mức doanh thu** 20 và 15. Khi thay đổi dữ liệu, hai nhóm có thể rất khác nhau.

## 2. Cơ chế RANK và DENSE_RANK

Cả hai hàm thường có cú pháp:

~~~sql
RANK() OVER (ORDER BY revenue_vnd DESC)

DENSE_RANK() OVER (ORDER BY revenue_vnd DESC)
~~~

Trong đó:

- **OVER** cho biết đây là hàm cửa sổ; hàm tính thứ hạng trên các dòng trong cửa sổ chứ không gộp chúng thành một dòng.
- **ORDER BY revenue_vnd DESC** sắp từ doanh thu cao xuống thấp. Nếu dùng ASC thì khách có doanh thu thấp sẽ đứng trước.
- Các dòng có **cùng giá trị ở toàn bộ biểu thức ORDER BY của window** là nhóm hòa (*peers*), được nhận cùng hạng.

### 2.1. RANK(): giữ khoảng trống sau nhóm hòa

RANK() cho thứ hạng bằng **1 cộng số dòng đứng trước có giá trị sắp xếp cao hơn** (khi sắp theo doanh thu giảm dần).

Nếu ba khách cùng đứng hạng 2 thì khách ở mức doanh thu kế tiếp sẽ đứng **hạng 5**, vì ba vị trí 2, 3, 4 đã được chiếm bởi nhóm hòa.

Ví dụ:

| Doanh thu (triệu đồng) | RANK() |
| ---: | ---: |
| 20 | 1 |
| 15 | 2 |
| 15 | 2 |
| 15 | 2 |
| 12 | 5 |

Đặc điểm dễ nhớ: **1, 2, 2, 2, 5**.

### 2.2. DENSE_RANK(): không bỏ số sau nhóm hòa

DENSE_RANK() cho thứ hạng bằng **1 cộng số mức doanh thu phân biệt cao hơn** doanh thu của dòng hiện tại.

Với cùng dữ liệu:

| Doanh thu (triệu đồng) | DENSE_RANK() |
| ---: | ---: |
| 20 | 1 |
| 15 | 2 |
| 15 | 2 |
| 15 | 2 |
| 12 | 3 |

Đặc điểm dễ nhớ: **1, 2, 2, 2, 3**.

### 2.3. ROW_NUMBER(): đánh số dòng, không giữ hòa hạng

ROW_NUMBER() đánh số **1, 2, 3, ...** cho từng dòng theo thứ tự sắp xếp. Nếu chỉ sắp bằng doanh thu, thứ tự giữa những khách có cùng doanh thu **không được bảo đảm ổn định**. Muốn có kết quả tái lập, cần thêm tiêu chí phụ như customer_id hoặc quy tắc ưu tiên đã được duyệt.

| Hàm | Khách có doanh thu bằng nhau | Sau một nhóm hòa | Có thể đảm bảo đúng N dòng khi lọc <= N? |
| --- | --- | --- | --- |
| **RANK()** | Cùng thứ hạng | Nhảy số | Không |
| **DENSE_RANK()** | Cùng thứ hạng | Không nhảy số | Không |
| **ROW_NUMBER()** | Mỗi dòng một số | Không có hòa số thứ tự | Có, nếu có ít nhất N dòng và tiêu chí sắp xếp xác định |

Không có hàm nào “chính xác hơn” về mặt nghiệp vụ khi đứng một mình. Cần lựa chọn theo ý nghĩa câu hỏi và chính sách đối xử với các trường hợp bằng nhau.

## 3. Bộ dữ liệu giả định xuyên suốt

Xét 8 khách hàng đủ điều kiện trong kỳ báo cáo. Doanh thu đã được xác định theo cùng một quy tắc nghiệp vụ và cùng đơn vị **đồng Việt Nam (VND)**. Các số liệu dưới đây **hoàn toàn giả định để học SQL**.

| customer_id | Tên khách hàng | Khu vực | Doanh thu kỳ (triệu VND) |
| ---: | --- | --- | ---: |
| 101 | An | Bắc | 20 |
| 102 | Bình | Bắc | 15 |
| 103 | Chi | Bắc | 15 |
| 104 | Dũng | Bắc | 12 |
| 105 | Hà | Nam | 12 |
| 106 | Lan | Nam | 9 |
| 107 | Minh | Nam | 0 |
| 108 | Vy | Nam | 0 |

Ở đây:

- **Tám dòng ứng với tám khách hàng**, mỗi customer_id xuất hiện một lần.
- “Doanh thu” đã là số **tổng hợp theo khách hàng trong cùng kỳ**, không phải một đơn hàng hay một dòng thanh toán riêng lẻ.
- Khách hàng có doanh thu **0** vẫn nằm trong quần thể xếp hạng vì bài toán giả định cần xếp hạng **toàn bộ khách hàng đủ điều kiện**.
- Hai khách Bình và Chi cùng 15 triệu, Dũng và Hà cùng 12 triệu, Minh và Vy cùng 0 đồng.

Nếu bài toán thực tế chỉ muốn xếp hạng **khách có ít nhất một giao dịch đủ điều kiện**, cần đổi mẫu số/quần thể trước khi chạy hàm xếp hạng. Không tự động loại khách doanh thu bằng 0 chỉ vì thấy họ ở cuối danh sách.

## 4. SQL PostgreSQL: tính và so sánh ba hàm

Đoạn SQL dưới đây chạy theo cú pháp **PostgreSQL**, dùng VALUES tạo dữ liệu ngay trong truy vấn để người học có thể thử mà không cần bảng có sẵn.

~~~sql
WITH customer_revenue AS (
    SELECT *
    FROM (
        VALUES
            (101, 'An',   'Bắc', 20000000::numeric),
            (102, 'Bình', 'Bắc', 15000000::numeric),
            (103, 'Chi',  'Bắc', 15000000::numeric),
            (104, 'Dũng', 'Bắc', 12000000::numeric),
            (105, 'Hà',   'Nam', 12000000::numeric),
            (106, 'Lan',  'Nam',  9000000::numeric),
            (107, 'Minh', 'Nam',        0::numeric),
            (108, 'Vy',   'Nam',        0::numeric)
    ) AS v(customer_id, customer_name, region, revenue_vnd)
)
SELECT
    customer_id,
    customer_name,
    region,
    revenue_vnd,
    RANK() OVER (
        ORDER BY revenue_vnd DESC
    ) AS revenue_rank,
    DENSE_RANK() OVER (
        ORDER BY revenue_vnd DESC
    ) AS revenue_dense_rank,
    ROW_NUMBER() OVER (
        ORDER BY revenue_vnd DESC, customer_id ASC
    ) AS revenue_row_number
FROM customer_revenue
ORDER BY revenue_vnd DESC, customer_id ASC;
~~~

Kết quả mong đợi:

| Tên khách hàng | Doanh thu (triệu VND) | RANK | DENSE_RANK | ROW_NUMBER |
| --- | ---: | ---: | ---: | ---: |
| An | 20 | 1 | 1 | 1 |
| Bình | 15 | 2 | 2 | 2 |
| Chi | 15 | 2 | 2 | 3 |
| Dũng | 12 | 4 | 3 | 4 |
| Hà | 12 | 4 | 3 | 5 |
| Lan | 9 | 6 | 4 | 6 |
| Minh | 0 | 7 | 5 | 7 |
| Vy | 0 | 7 | 5 | 8 |

Hãy kiểm tra từng bước:

1. An cao nhất: **RANK = 1**, **DENSE_RANK = 1**.
2. Bình và Chi cùng mức 15 triệu: đều **RANK = 2** và **DENSE_RANK = 2**.
3. Dũng và Hà cùng mức 12 triệu: RANK **nhảy từ 2 lên 4** vì có ba khách doanh thu cao hơn hoặc bằng mức 15 triệu đứng trước; DENSE_RANK **từ 2 lên 3** vì chỉ có hai mức doanh thu cao hơn.
4. Lan có 9 triệu: **RANK = 6** do có năm khách doanh thu cao hơn; **DENSE_RANK = 4** vì có ba mức doanh thu cao hơn (20, 15, 12 triệu).
5. Minh và Vy có 0 đồng: đều **RANK = 7**, **DENSE_RANK = 5**, còn ROW_NUMBER lần lượt 7 và 8.

### Vì sao ORDER BY xuất hiện ở hai nơi?

- **ORDER BY bên trong OVER** xác định *cách tính thứ hạng*.
- **ORDER BY cuối truy vấn** xác định *thứ tự trình bày kết quả*.

Nếu chỉ dùng ORDER BY trong OVER mà không có ORDER BY ngoài cùng, không nên giả định các dòng đầu ra luôn được hiển thị theo đúng thứ tự đó. Vì vậy, bài toán cần một danh sách có thứ tự rõ ràng nên có ORDER BY cuối.

### Tại sao có customer_id trong ROW_NUMBER nhưng không có trong RANK?

ROW_NUMBER() cần một tiêu chí xác định ai đứng trước khi doanh thu hòa nhau. Với ví dụ trên, customer_id ASC đóng vai trò tiêu chí kỹ thuật **phá hòa khi đánh số dòng**.

RANK() và DENSE_RANK() lại cần bảo toàn tính hòa doanh thu. Nếu thêm customer_id vào ORDER BY **bên trong hai hàm này**, những khách cùng doanh thu nhưng khác ID sẽ không còn là nhóm hòa theo toàn bộ biểu thức sắp xếp. Đó là một lỗi rất thường gặp.

## 5. Lỗi thường gặp: thêm khóa phụ vào window ORDER BY

So sánh hai cách viết:

~~~sql
-- ĐÚNG khi yêu cầu là: cùng doanh thu phải cùng hạng.
RANK() OVER (
    ORDER BY revenue_vnd DESC
) AS rank_by_revenue

-- SAI cho chính yêu cầu trên: customer_id làm mất nhóm hòa.
RANK() OVER (
    ORDER BY revenue_vnd DESC, customer_id ASC
) AS rank_by_revenue_and_id
~~~

Với tập customer_id duy nhất, cách thứ hai có thể khiến các hạng trở thành **1, 2, 3, 4, ...** dù nhiều khách có doanh thu bằng nhau.

Hãy tách hai nhu cầu:

- **Xếp hạng công bằng theo doanh thu:** Trong OVER chỉ đưa các biểu thức xác định mức doanh thu cần so sánh.
- **Hiển thị ổn định giữa các khách hòa hạng:** Dùng ORDER BY revenue_vnd DESC, customer_id ASC **ở cuối SELECT**.
- **Chọn đúng N người có ưu tiên riêng:** Dùng ROW_NUMBER() với các tiêu chí đã thống nhất trước trong OVER (doanh thu, ngày tham gia, ID...), và nêu rõ cách phá hòa.

Có một trường hợp thêm tiêu chí khác vào RANK() là hợp lệ: khi nghiệp vụ **thật sự định nghĩa thứ hạng bằng nhiều tiêu chí** (ví dụ doanh thu rồi số giao dịch). Khi ấy, hai khách có cùng doanh thu nhưng số giao dịch khác nhau **không còn hòa theo định nghĩa mới**. Không nên gọi nó là “xếp hạng chỉ theo doanh thu” nữa.

## 6. Top-N: ba cách chọn ra ba kết quả khác nhau

Điểm dễ gây nhầm lẫn nhất là điều kiện lọc **thứ hạng <= N**. Với tập dữ liệu ở phần 3, xét N = 3:

| Quy tắc chọn | Khách hàng được chọn | Số khách |
| --- | --- | ---: |
| **RANK <= 3** | An (1), Bình (2), Chi (2) | 3 |
| **DENSE_RANK <= 3** | An (1), Bình (2), Chi (2), Dũng (3), Hà (3) | 5 |
| **ROW_NUMBER <= 3** | An, Bình, Chi theo quy tắc customer_id ASC khi hòa | 3 |

Ở tập này, **không có khách nào có RANK = 3**, bởi hạng 2 đã có hai người. Do đó, điều kiện RANK <= 3 không bao gồm khách có mức doanh thu 12 triệu, dù họ đứng ở **mức doanh thu phân biệt thứ ba**.

### 6.1. Lấy top 3 theo RANK

Mục đích: lấy tất cả khách có **vị trí thi đấu từ 1 đến 3**, giữ hòa hạng.

~~~sql
WITH ranked AS (
    SELECT
        customer_id,
        revenue_vnd,
        RANK() OVER (
            ORDER BY revenue_vnd DESC
        ) AS revenue_rank
    FROM customer_revenue
)
SELECT customer_id, revenue_vnd, revenue_rank
FROM ranked
WHERE revenue_rank <= 3
ORDER BY revenue_vnd DESC, customer_id;
~~~

Trong đoạn trên, customer_revenue là bảng/CTE **đã tổng hợp một dòng mỗi khách** như ở ví dụ phần 4. Đoạn SQL là một **mẫu truy vấn** cần chạy sau khi tạo nguồn này hoặc thay bằng tên bảng tương ứng.

Lưu ý: với một tập khác có hạng **3 bị hòa bởi bốn khách**, RANK <= 3 có thể trả về nhiều hơn 3 người. Đây không phải lỗi của SQL; đó là ý nghĩa của điều kiện chọn theo thứ hạng.

### 6.2. Lấy top 3 mức doanh thu phân biệt bằng DENSE_RANK

Mục đích: lấy khách hàng thuộc **ba giá trị doanh thu cao nhất** (ở ví dụ là 20, 15 và 12 triệu):

~~~sql
WITH ranked AS (
    SELECT
        customer_id,
        revenue_vnd,
        DENSE_RANK() OVER (
            ORDER BY revenue_vnd DESC
        ) AS revenue_dense_rank
    FROM customer_revenue
)
SELECT customer_id, revenue_vnd, revenue_dense_rank
FROM ranked
WHERE revenue_dense_rank <= 3
ORDER BY revenue_vnd DESC, customer_id;
~~~

Kết quả gồm **năm khách**: An, Bình, Chi, Dũng và Hà. Đây là lựa chọn phù hợp nếu chương trình thưởng muốn bao gồm tất cả khách thuộc **ba mức doanh thu dẫn đầu**, không đặt giới hạn số khách.

### 6.3. Chọn đúng ba khách bằng ROW_NUMBER

Mục đích: cần **tối đa ba người** để liên hệ vì nguồn lực giới hạn, đồng thời có quy tắc phá hòa.

~~~sql
WITH numbered AS (
    SELECT
        customer_id,
        revenue_vnd,
        ROW_NUMBER() OVER (
            ORDER BY revenue_vnd DESC, customer_id ASC
        ) AS customer_position
    FROM customer_revenue
)
SELECT customer_id, revenue_vnd, customer_position
FROM numbered
WHERE customer_position <= 3
ORDER BY customer_position;
~~~

Với ít nhất ba dòng đủ điều kiện, truy vấn trả đúng ba khách. Nhưng **customer_id nhỏ hơn không có nghĩa có giá trị kinh doanh cao hơn**. Nếu thực sự chỉ có ba suất và có hòa ngay tại ranh giới, cần chính sách phá hòa có thể giải thích và được phê duyệt: chẳng hạn thời điểm đạt mốc, điểm ưu tiên khác hoặc quay số minh bạch.

**Không nên âm thầm loại khách hòa doanh thu chỉ bằng một ID kỹ thuật rồi gọi kết quả là “top 3 theo doanh thu tuyệt đối”.**

### 6.4. Vì sao không lọc window function trực tiếp trong WHERE?

Trong SQL thông thường, hàm cửa sổ được tính sau bước WHERE của cùng cấp truy vấn. Vì vậy cách viết sau không hợp lệ trong PostgreSQL:

~~~sql
-- Không hợp lệ trong PostgreSQL:
SELECT customer_id, revenue_vnd
FROM customer_revenue
WHERE DENSE_RANK() OVER (ORDER BY revenue_vnd DESC) <= 3;
~~~

Hãy tính thứ hạng trong một **CTE** hoặc subquery rồi lọc ở SELECT bên ngoài. Một số hệ quản trị hỗ trợ cú pháp **QUALIFY** để lọc trên kết quả window function; đây là khác biệt theo hệ quản trị, không phải cú pháp PostgreSQL mặc định.

## 7. PARTITION BY: xếp hạng trong từng khu vực

Người ra quyết định có thể muốn **top khách toàn hệ thống** hoặc **top khách ở từng khu vực**. Hai câu hỏi không tương đương.

Cú pháp xếp hạng theo khu vực:

~~~sql
SELECT
    region,
    customer_id,
    revenue_vnd,
    RANK() OVER (
        PARTITION BY region
        ORDER BY revenue_vnd DESC
    ) AS rank_in_region,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY revenue_vnd DESC
    ) AS dense_rank_in_region
FROM customer_revenue
ORDER BY region, revenue_vnd DESC, customer_id;
~~~

**PARTITION BY region** chia các dòng thành nhóm khu vực; thứ hạng **bắt đầu lại từ 1 trong mỗi nhóm**. Dùng bộ dữ liệu giả định ở phần 3, kết quả là:

| Khu vực | Khách | Doanh thu (triệu VND) | RANK trong khu vực | DENSE_RANK trong khu vực |
| --- | --- | ---: | ---: | ---: |
| Bắc | An | 20 | 1 | 1 |
| Bắc | Bình | 15 | 2 | 2 |
| Bắc | Chi | 15 | 2 | 2 |
| Bắc | Dũng | 12 | 4 | 3 |
| Nam | Hà | 12 | 1 | 1 |
| Nam | Lan | 9 | 2 | 2 |
| Nam | Minh | 0 | 3 | 3 |
| Nam | Vy | 0 | 3 | 3 |

Dũng là **hạng 4 theo RANK khu vực Bắc**, nhưng là **hạng 3 theo DENSE_RANK khu vực Bắc**. Hà có doanh thu 12 triệu và **đứng hạng 1 ở Nam**, mặc dù trên toàn hệ thống Hà hòa cùng Dũng ở hạng 4 theo RANK.

Nếu muốn lấy top 2 mức doanh thu ở mỗi khu vực:

~~~sql
WITH ranked AS (
    SELECT
        region,
        customer_id,
        revenue_vnd,
        DENSE_RANK() OVER (
            PARTITION BY region
            ORDER BY revenue_vnd DESC
        ) AS regional_revenue_level
    FROM customer_revenue
)
SELECT region, customer_id, revenue_vnd, regional_revenue_level
FROM ranked
WHERE regional_revenue_level <= 2
ORDER BY region, regional_revenue_level, customer_id;
~~~

Kết quả là **Bắc: An, Bình, Chi**; **Nam: Hà, Lan**. Mỗi khu vực có thể có số khách được chọn khác nhau vì số người hòa doanh thu khác nhau.

### Khi nào PARTITION BY làm thay đổi quyết định?

Ví dụ doanh nghiệp muốn chăm sóc hai nhóm khách doanh thu dẫn đầu **ở từng khu vực** để tránh chỉ tập trung nguồn lực vào nơi có thị trường lớn. Xếp hạng toàn hệ thống sẽ ưu tiên khách có doanh thu tuyệt đối cao, còn xếp theo khu vực phản ánh vị trí **tương đối trong từng thị trường**. Cả hai phục vụ quyết định khác nhau và cần được đặt nhãn rõ trong báo cáo.

## 8. Trước khi RANK: tính doanh thu theo đúng một dòng mỗi khách

RANK() và DENSE_RANK() **không tự tổng hợp doanh thu**. Nếu bảng nguồn có một dòng mỗi giao dịch mà áp dụng window function trực tiếp, SQL sẽ xếp hạng **giao dịch**, không phải **khách hàng**.

Ví dụ một khách có hai đơn 4 và 6 triệu, khách khác có một đơn 9 triệu. Nếu xếp hạng từng dòng đơn, khách thứ nhất được so sánh bằng 4 và 6 triệu. Nhưng tổng doanh thu khách thứ nhất là **10 triệu**, cao hơn 9 triệu của khách thứ hai. Hai bài toán sẽ đảo thứ tự.

Quy trình đúng:

1. **Chốt định nghĩa doanh thu:** Tổng giá trị đơn, doanh thu thuần, doanh thu ghi nhận hay số tiền thanh toán? Có trừ hoàn tiền, thuế, phí, mã giảm giá không?
2. **Chọn kỳ đo:** Theo thời điểm đặt, xác nhận, thanh toán hay ghi nhận? Cần mốc bắt đầu và kết thúc nhất quán.
3. **Xác định quần thể khách:** Tất cả khách đủ điều kiện hay chỉ khách có đơn phát sinh trong kỳ?
4. **Chuẩn hóa đơn vị:** Cùng loại tiền tệ, cùng đơn vị và quy tắc làm tròn đã được chốt.
5. **Tổng hợp một dòng mỗi customer_id** rồi mới dùng window function.

### 8.1. Ví dụ dữ liệu giao dịch giả định

Giả định có:

- **customers:** một dòng mỗi khách, chứa customer_id, customer_name, region và is_in_scope. Trường is_in_scope phản ánh điều kiện chọn quần thể đã được định nghĩa từ trước.
- **order_facts:** một dòng mỗi đơn đã được đối soát, chứa order_id duy nhất, customer_id, settled_at, net_revenue_vnd và is_valid_for_revenue. Giá trị net_revenue_vnd ở đây được **giả định đã xử lý hoàn tiền và các điều chỉnh theo chính sách và thời điểm chốt**.

Các bảng và cột này là **schema minh họa**, không phải một hệ thống cụ thể. Cần kiểm tra tính duy nhất của order_id, giá trị doanh thu không thiếu và logic điều chỉnh trước khi dùng.

~~~sql
WITH revenue_by_customer AS (
    SELECT
        c.customer_id,
        c.customer_name,
        c.region,
        COALESCE(SUM(o.net_revenue_vnd), 0::numeric) AS revenue_vnd,
        COUNT(o.order_id) AS eligible_orders
    FROM customers AS c
    LEFT JOIN order_facts AS o
        ON o.customer_id = c.customer_id
       AND o.settled_at >= TIMESTAMPTZ '2027-05-01 00:00:00+07'
       AND o.settled_at <  TIMESTAMPTZ '2027-06-01 00:00:00+07'
       AND o.is_valid_for_revenue IS TRUE
    WHERE c.is_in_scope IS TRUE
    GROUP BY
        c.customer_id,
        c.customer_name,
        c.region
),
ranked AS (
    SELECT
        customer_id,
        customer_name,
        region,
        revenue_vnd,
        eligible_orders,
        RANK() OVER (
            ORDER BY revenue_vnd DESC
        ) AS revenue_rank,
        DENSE_RANK() OVER (
            ORDER BY revenue_vnd DESC
        ) AS revenue_dense_rank
    FROM revenue_by_customer
)
SELECT *
FROM ranked
ORDER BY revenue_vnd DESC, customer_id;
~~~

Điểm cần hiểu:

- **SUM()** tổng hợp giá trị ở mức khách hàng **trước khi RANK()**.
- **LEFT JOIN** giữ khách trong quần thể c.is_in_scope dù họ không có đơn đủ điều kiện; nếu mục tiêu chỉ xếp khách có giao dịch, có thể thay đổi eligibility theo chính sách đã chốt.
- Đưa điều kiện thời gian và hợp lệ của đơn vào **ON** bảo toàn ý nghĩa LEFT JOIN. Nếu chuyển điều kiện o.settled_at sang WHERE mà không xử lý tương ứng, khách không có đơn sẽ biến mất.
- **COALESCE(..., 0)** chỉ thích hợp khi thực sự biết khách **không có đơn hợp lệ**, không phải khi giá trị doanh thu của một đơn đã có nhưng bị thiếu. Nếu net_revenue_vnd có NULL trên các đơn thực tế, phải kiểm tra và xử lý trước, vì SUM() bỏ qua NULL.
- Để GROUP BY thực sự ra **một dòng mỗi khách**, bảng customers phải có customer_id duy nhất và quan hệ khách–đơn phải đúng. Nếu cùng khách tồn tại nhiều hồ sơ CRM rồi nối thẳng trước khi SUM, có thể nhân doanh thu lên.
- Truy vấn này giả định net_revenue_vnd trong các dòng đơn đã được tính nhất quán theo mốc chốt. **Không nên cộng toàn bộ các dòng hoàn tiền như giao dịch dương** hoặc vừa trừ ở nguồn vừa trừ lại trong truy vấn.

### 8.2. Kiểm tra việc nhân doanh thu do JOIN

Giả sử một đơn trị giá 1 triệu đồng có ba dòng sự kiện tương tác. Khi nối order_facts với bảng events (một–nhiều) rồi SUM giá trị đơn, đơn đó có thể bị tính thành **3 triệu đồng**.

Hướng xử lý:

- Xác định grain của từng bảng.
- Đếm số order_id trước và sau JOIN.
- Tổng hợp nguồn sự kiện về một dòng mỗi order_id nếu chỉ cần các đặc trưng, rồi mới nối với đơn.
- Đối chiếu tổng doanh thu trước và sau JOIN theo đơn, khách và kỳ.

Một lỗi JOIN có thể làm hai khách **hòa doanh thu giả tạo**, hoặc phá một trường hợp hòa thật; khi đó cả RANK() và DENSE_RANK() đều đang xếp hạng **giá trị sai**.

## 9. Doanh thu bằng nhau: chính xác số học và quy tắc làm tròn

Hai khách có cùng doanh thu hiển thị trên dashboard chưa chắc có cùng giá trị dùng để xếp hạng.

Ví dụ:

| Khách | Doanh thu chi tiết | Hiển thị sau làm tròn đến triệu |
| --- | ---: | ---: |
| A | 15.400.000 VND | 15 triệu VND |
| B | 15.100.000 VND | 15 triệu VND |

Nếu cửa sổ xếp hạng dùng **giá trị gốc**, A đứng trước B. Nếu dùng **ROUND(revenue_vnd / 1000000.0)** và xếp theo số đã làm tròn, hai người có thể bị coi là hòa. Đó là **hai định nghĩa khác nhau**, không phải SQL hoạt động không nhất quán.

Nên thống nhất:

- Xếp theo **doanh thu gốc đã đối soát** hay mức doanh thu được làm tròn?
- Nếu làm tròn, đến đơn vị nào và quy tắc làm tròn áp dụng trước hay sau khi cộng?
- Đang dùng **VND**, số tiền nguyên nhỏ nhất hay nhiều loại tiền tệ cần quy đổi?
- Nếu quy đổi ngoại tệ, dùng tỷ giá theo thời điểm nào và nguồn nào?
- Số âm do hoàn tiền có được đưa vào bảng xếp hạng không, và ý nghĩa của nó là gì?

Với tiền, ưu tiên kiểu số **NUMERIC/DECIMAL** phù hợp thay vì dùng số thực nhị phân xấp xỉ (FLOAT/DOUBLE) khi cần so sánh bằng nhau chính xác. Kiểu số xấp xỉ có thể làm hai giá trị được kỳ vọng bằng nhau trở nên khác nhau do tính toán.

Hãy sử dụng **cùng một trường đã chuẩn hóa** cho sắp xếp, kết quả hiển thị và các bước kiểm tra, hoặc ghi rõ khi giá trị hiển thị là phiên bản làm tròn của dữ liệu xếp hạng.

## 10. Giá trị NULL, số 0 và khách không có giao dịch

**0 đồng** và **NULL** có ý nghĩa khác nhau:

- **0:** Theo định nghĩa dữ liệu, khách được ghi nhận có doanh thu bằng 0 trong kỳ.
- **NULL:** Chưa biết, không có dữ liệu hợp lệ hoặc không thể tính theo quy tắc hiện hành.
- **Không có khách trong bảng tổng hợp:** Có thể khách ngoài quần thể, không giao dịch hoặc dữ liệu chưa được kết nối; cần làm rõ.

Trong **PostgreSQL**, ORDER BY revenue_vnd DESC **mặc định có thể đưa NULL lên đầu** do quy tắc sắp xếp NULL của hệ quản trị. Để tránh báo khách chưa có doanh thu xác minh là hạng cao nhất, cần xử lý NULL có chủ ý.

Ví dụ:

~~~sql
SELECT
    customer_id,
    revenue_vnd,
    DENSE_RANK() OVER (
        ORDER BY revenue_vnd DESC NULLS LAST
    ) AS revenue_level
FROM customer_revenue
ORDER BY revenue_vnd DESC NULLS LAST, customer_id;
~~~

Tuy nhiên, **NULLS LAST chỉ chuyển NULL xuống cuối, không làm giá trị chưa biết thành doanh thu 0**. Các khách có doanh thu NULL có thể nhận cùng thứ hạng cuối. Nếu KPI chỉ được xác định cho khách có doanh thu kiểm chứng, hãy **loại giá trị NULL khỏi tập xếp hạng sau khi báo tỷ lệ thiếu và hậu quả** hoặc cung cấp trạng thái “chưa thể xếp hạng”.

Không được dùng COALESCE(revenue_vnd, 0) chỉ để có kết quả đẹp, trừ khi nghiệp vụ xác nhận NULL ở trường hợp đó thực sự có nghĩa bằng 0.

Ngoài ra, cần quyết định có giữ **khách không có đơn** trong kỳ hay không. Hai cách chọn quần thể:

1. **Xếp hạng toàn bộ khách đủ điều kiện:** Bắt đầu từ bảng khách rồi LEFT JOIN doanh thu, giữ những khách không có giao dịch với doanh thu 0 khi điều kiện xác nhận.
2. **Xếp hạng khách phát sinh giao dịch đủ điều kiện:** Bắt đầu từ khách có giao dịch hoặc lọc theo eligible_orders > 0.

Cả hai hợp lệ cho hai mục tiêu, nhưng tạo bảng thứ hạng khác nhau ở phần cuối và có thể làm thay đổi mẫu số các tỷ lệ liên quan.

## 11. Kiểm tra chất lượng bảng xếp hạng

Một truy vấn chạy không lỗi vẫn có thể cho danh sách không đúng câu hỏi. Nên thực hiện các bước kiểm tra sau trước khi trình bày:

| Kiểm tra | Cách đối chiếu | Vì sao quan trọng |
| --- | --- | --- |
| Một dòng mỗi khách | COUNT(*) bằng COUNT(DISTINCT customer_id) ở bảng tổng hợp, nếu customer_id không NULL | Tránh một người có nhiều hạng hoặc làm nhảy số sai |
| Doanh thu đúng kỳ | Đối chiếu mốc settled_at/recognition_at, trạng thái và nguồn | Sai kỳ tạo hòa giả hoặc thay đổi vị trí |
| Doanh thu đúng định nghĩa | Kiểm tra hoàn tiền, phí, thuế, ngoại tệ, sửa giao dịch | Không trộn tổng thanh toán và doanh thu thuần |
| Giá trị NULL | Đếm số khách có doanh thu chưa xác minh; ghi chính sách xử lý | Không xếp “không biết” như 0 hay mức cao nhất |
| Bằng nhau thật | So sánh số chuẩn hóa dùng trong ORDER BY, không chỉ nhãn hiển thị | Phát hiện hòa do làm tròn |
| Đối chiếu RANK/DENSE_RANK | Các khách có cùng doanh thu phải cùng hạng ở mỗi hàm | Kiểm tra có khóa phụ trong window hay không |
| Thứ hạng có khoảng trống | RANK phải phản ánh số khách ở mức doanh thu cao hơn | Phát hiện trộn lẫn hai ý nghĩa xếp hạng |
| Xếp theo khu vực | PARTITION BY và GROUP BY dùng cùng khái niệm khu vực tại mốc phù hợp | Tránh lấy khu vực hiện tại để xếp dữ liệu lịch sử |
| Giới hạn top-N | Đếm số dòng thực trả, kiểm tra hòa ở ranh giới | Phát hiện chương trình chỉ có N suất nhưng lọc ra > N người |
| Khả năng tái lập | Cố định dữ liệu as-of, kỳ đo, quy tắc hòa và thứ tự hiển thị | Hai lần chạy không có cơ sở so sánh nếu dữ liệu đã sửa |

### 11.1. Những bất biến hữu ích trên dữ liệu không có NULL

Với cùng một tập dòng và cùng ORDER BY theo doanh thu:

- Hạng **bắt đầu bằng 1** khi tập dữ liệu không rỗng.
- Hai khách có **cùng doanh thu** phải có cùng RANK và cùng DENSE_RANK.
- Hai khách có doanh thu **khác nhau** không thể có cùng hạng theo một trong hai hàm, nếu ORDER BY chỉ dựa trên doanh thu.
- Với mọi dòng, **RANK >= DENSE_RANK**.
- **DENSE_RANK lớn nhất** bằng số mức doanh thu phân biệt của tập.
- Nếu mọi khách có doanh thu khác nhau, **RANK = DENSE_RANK = ROW_NUMBER** khi cùng thứ tự doanh thu và không có hòa.

Riêng trong trường hợp có NULL, phải xác định cách đưa NULL vào tập và cách hệ quản trị đối xử với nhóm giá trị đó trước khi kiểm tra số mức doanh thu.

### 11.2. Tác động đối với ra quyết định

Hãy báo cả **số khách được chọn** lẫn **quy tắc chọn**. Một slide chỉ viết “Top 3: 5 khách hàng” sẽ gây thắc mắc nếu không giải thích rằng đó là **top 3 mức doanh thu phân biệt theo DENSE_RANK**.

Trong phân tích hành vi, kết quả thứ hạng có thể là đầu vào cho các nhóm “khách hàng ưu tiên”, “nhóm doanh thu cao” hoặc “khách theo vị trí trong khu vực”. Những nhóm này chỉ đáng tin khi định nghĩa hạng nhất quán qua các kỳ; nếu doanh thu, giá trị NULL hoặc tiêu chí hòa thay đổi, sự dịch chuyển nhóm có thể do **định nghĩa**, không hẳn do hành vi kinh doanh.

## 12. Hiệu năng và khả năng tái lập khi dữ liệu lớn

Window function thường cần sắp xếp dữ liệu trong từng partition. Với hàng triệu khách, cần tránh thao tác thừa nhưng **không đổi ý nghĩa nghiệp vụ chỉ để chạy nhanh**.

Một số cách tổ chức:

1. **Lọc kỳ và quần thể trước:** Chỉ đưa các giao dịch và khách đủ điều kiện vào tập tính doanh thu.
2. **Tổng hợp đúng grain trước:** Một dòng mỗi khách giúp window function xử lý ít dòng hơn và đúng mục đích.
3. **Giữ ít cột cần thiết:** Không mang theo toàn bộ nội dung CRM, log sự kiện hoặc thuộc tính thừa khi xếp hạng.
4. **Kiểm tra kế hoạch truy vấn:** Với PostgreSQL có thể dùng EXPLAIN (ANALYZE) trong môi trường được phép khi thật sự cần đánh giá chi phí, tránh chạy tùy tiện trên hệ thống sản xuất.
5. **Quản lý tính mới của dữ liệu:** Ghi thời điểm chốt, lịch cập nhật, khả năng chỉnh sửa hoàn tiền và phiên bản dữ liệu.
6. **Ổn định thứ tự hiển thị:** ORDER BY cuối có khóa phụ rõ, tránh hai lần xuất cùng một tập trông như thay đổi vị trí giữa các khách hòa.

Đừng dựa vào việc “SELECT trả đúng thứ tự ở lần chạy thử” để cho rằng thứ tự luôn cố định. SQL chỉ bảo đảm thứ tự đầu ra khi có ORDER BY cấp ngoài phù hợp.

### Vì sao không nên dùng LIMIT 3 như một chính sách hòa hạng?

LIMIT 3 đơn thuần lấy ba dòng sau khi sắp xếp. Nếu hạng thứ ba hòa với các khách khác, LIMIT có thể **cắt ngang nhóm hòa**. Khi không có tiêu chí phụ để sắp giữa các khách bằng doanh thu, những người bị cắt có thể thay đổi theo kế hoạch thực thi.

Nếu cần giữ tất cả các khách bằng mức doanh thu tại ranh giới, phải dùng quy tắc **giữ hòa** phù hợp, ví dụ RANK() <= N theo vị trí hoặc cú pháp WITH TIES nếu hệ quản trị và ý nghĩa thứ tự tương thích. Nếu cần đúng N suất, hãy dùng ROW_NUMBER() với chính sách phá hòa đã duyệt.

## 13. Sai lầm thường gặp và cách sửa

| Cách làm có vấn đề | Vì sao sai hoặc gây nhầm | Cách sửa |
| --- | --- | --- |
| Dùng RANK rồi mô tả “thứ hạng liên tục” | RANK có thể bỏ số sau nhóm hòa | Dùng DENSE_RANK nếu cần các bậc doanh thu liên tiếp |
| Dùng DENSE_RANK <= 10 để lấy đúng 10 khách | Lấy tới 10 **mức doanh thu**, có thể nhiều hơn 10 khách | Dùng ROW_NUMBER với tiêu chí phá hòa nếu phải đúng 10 |
| Thêm customer_id vào ORDER BY của RANK | Mất hòa doanh thu do khóa duy nhất | Chỉ xếp theo doanh thu trong OVER; phá hòa ở ORDER BY ngoài |
| Xếp hạng trên từng dòng đơn hàng | Một khách có nhiều đơn bị xếp nhiều lần | GROUP BY customer_id, tính doanh thu rồi mới xếp |
| Dùng COUNT(*) sau JOIN một–nhiều để suy ra số khách | Nhân bản người/đơn trong kết quả nối | Kiểm tra grain, khóa và tổng hợp trước khi JOIN |
| Trộn doanh thu thuần với doanh thu gộp | So sánh các đại lượng khác nghĩa | Dùng định nghĩa và kỳ thống nhất |
| Xếp theo số đã làm tròn nhưng báo “hòa doanh thu chính xác” | Hòa do xử lý hiển thị | Xếp theo giá trị chuẩn hoặc tuyên bố quy tắc làm tròn |
| COALESCE mọi giá trị NULL thành 0 | Biến “chưa biết” thành “không có doanh thu” | Phân biệt thiếu dữ liệu và 0 thật, có chính sách rõ |
| Dùng RANK toàn hệ thống nhưng gắn nhãn “top mỗi khu vực” | Thiếu PARTITION BY | Dùng PARTITION BY region khi cần xếp trong từng khu vực |
| Đặt điều kiện window function ngay trong WHERE | Không hợp lệ trong PostgreSQL | Dùng CTE/subquery để lọc sau |
| Không ghi quy tắc hòa hạng khi làm danh sách ưu tiên | Người nhận không biết vì sao top 3 lại gồm 5 người | Nêu hàm, ngưỡng và số khách thực tế |
| Kết luận khách được xếp cao có “giá trị dài hạn” hơn | Doanh thu một kỳ không tự đại diện CLV, lợi nhuận hay tác động nhân quả | Giới hạn diễn giải ở doanh thu định nghĩa, bổ sung chỉ số nếu quyết định yêu cầu |

## 14. Bài tập áp dụng

*Tình huống sau là dữ liệu học tập giả định, độc lập với ví dụ tám khách hàng phía trên.*

Một nhóm quản lý muốn xếp hạng **bảy khách hàng** theo tổng doanh thu đã đối soát trong quý. Mỗi khách chỉ có một dòng; doanh thu được cho bằng **triệu VND**:

| customer_id | Khách | Doanh thu quý (triệu VND) |
| ---: | --- | ---: |
| 201 | Nam | 10 |
| 202 | Mai | 8 |
| 203 | Linh | 8 |
| 204 | Huy | 7 |
| 205 | Vy | 5 |
| 206 | Khôi | 5 |
| 207 | Ánh | 2 |

Người quyết định yêu cầu ba cách xuất danh sách: **hạng theo vị trí thi đấu**, **hạng theo mức doanh thu liên tục** và **chọn đúng ba khách để liên hệ**. Giả định nếu cần phá hòa để chọn đúng số lượng thì dùng customer_id tăng dần, vì đây là quy tắc minh họa đã được bên nghiệp vụ chấp thuận trong bài tập.

**Câu hỏi:**

1. Điền RANK, DENSE_RANK và ROW_NUMBER cho từng khách theo doanh thu giảm dần, customer_id tăng dần khi cần phá hòa.
2. Nếu lọc **RANK <= 3**, có những khách nào? Vì sao hạng 3 không xuất hiện?
3. Nếu lọc **DENSE_RANK <= 3**, có những khách nào? Kết quả này có còn là “đúng 3 khách” không?
4. Nếu lọc **ROW_NUMBER <= 3**, những khách nào được chọn? Tiêu chí nào giải quyết trường hợp Mai và Linh hòa doanh thu?
5. Nếu muốn chọn toàn bộ khách ở **hai mức doanh thu dẫn đầu**, nên dùng hàm và điều kiện gì?
6. Nhà phân tích thêm customer_id ASC vào ORDER BY bên trong DENSE_RANK rồi thấy mỗi khách có một hạng khác nhau. Vì sao sai với đề bài?
7. Nếu một khách thứ tám có doanh thu NULL, nên xử lý thế nào trước khi xếp hạng?
8. Viết một câu giải thích cho người quản lý phân biệt kết quả “top 3 vị trí” và “top 3 mức doanh thu”.

### Gợi ý tự đối chiếu

| Khách | Doanh thu | RANK | DENSE_RANK | ROW_NUMBER |
| --- | ---: | ---: | ---: | ---: |
| Nam | 10 | 1 | 1 | 1 |
| Mai | 8 | 2 | 2 | 2 |
| Linh | 8 | 2 | 2 | 3 |
| Huy | 7 | 4 | 3 | 4 |
| Vy | 5 | 5 | 4 | 5 |
| Khôi | 5 | 5 | 4 | 6 |
| Ánh | 2 | 7 | 5 | 7 |

- **Câu 2:** RANK <= 3 chọn **Nam, Mai, Linh**. Không có hạng 3 vì hai người đồng hạng 2 chiếm vị trí thứ 2 và thứ 3, nên mức doanh thu kế tiếp bắt đầu ở hạng 4.
- **Câu 3:** DENSE_RANK <= 3 chọn **Nam, Mai, Linh, Huy**: bốn người thuộc ba mức doanh thu 10, 8 và 7 triệu. Không phải đúng ba người.
- **Câu 4:** ROW_NUMBER <= 3 chọn **Nam, Mai, Linh**; customer_id 202 đứng trước 203 khi hai khách có cùng 8 triệu. Nếu ranh giới N cắt một nhóm hòa, quy tắc ID chỉ là chính sách phá hòa của bài, không tự chứng minh khách nào có giá trị hơn.
- **Câu 5:** DENSE_RANK() OVER (ORDER BY revenue_vnd DESC) <= 2, trả **Nam, Mai, Linh**.
- **Câu 6:** Thêm khóa duy nhất vào biểu thức window ORDER BY khiến hai khách có cùng doanh thu không còn ngang hàng theo toàn bộ tiêu chí sắp xếp. Điều đó đổi ý nghĩa hạng từ “theo doanh thu” sang “theo doanh thu và ID”.
- **Câu 7:** NULL thể hiện doanh thu chưa biết hoặc không tính được; cần đối chiếu nguồn, xác định eligibility và chính sách xử lý, không mặc định bằng 0. Trong PostgreSQL có thể dùng NULLS LAST để trình bày nhưng phải phân biệt với kết quả đã xác minh.
- **Câu 8:** Có thể giải thích: “Top 3 theo RANK là khách có vị trí xếp hạng không vượt quá 3, giữ nguyên hòa và có thể thiếu một số số hạng; top 3 theo DENSE_RANK là khách thuộc ba **mức doanh thu phân biệt** cao nhất, nên có thể nhiều hơn ba khách.”

## 15. Checklist trước khi dùng thứ hạng cho quyết định

- [ ] Đã xác nhận đơn vị phân tích là **khách hàng**, không phải dòng giao dịch.
- [ ] Doanh thu có định nghĩa, kỳ đo, nguồn và đơn vị tiền tệ nhất quán.
- [ ] Có một dòng trên mỗi customer_id trước khi chạy RANK/DENSE_RANK.
- [ ] Doanh thu không bị nhân bởi JOIN, sự kiện lặp hoặc trạng thái giao dịch.
- [ ] Đã kiểm tra giá trị thiếu, doanh thu 0, hoàn tiền và quy tắc làm tròn.
- [ ] Biết câu hỏi cần vị trí thi đấu, mức doanh thu phân biệt hay đúng N khách.
- [ ] Trong OVER, ORDER BY chỉ chứa những tiêu chí thực sự xác định khái niệm hòa hạng.
- [ ] Có ORDER BY cuối truy vấn để hiển thị ổn định.
- [ ] Nếu cần phá hòa để chọn đúng N, quy tắc đã được thống nhất và giải thích.
- [ ] Nếu phân nhóm, PARTITION BY đúng khu vực/phân khúc và thời điểm thuộc tính.
- [ ] Truy vấn lọc top-N sau khi tính window function bằng CTE/subquery.
- [ ] Đã đếm số khách thực tế được chọn và kiểm tra hòa ở ranh giới.
- [ ] Đã đối chiếu kết quả bằng bảng nhỏ có hòa doanh thu và trường hợp cạnh.
- [ ] Báo cáo mô tả đúng hàm, mức doanh thu, số khách và giới hạn diễn giải.
- [ ] Không dùng bảng hạng doanh thu để khẳng định nguyên nhân, lợi nhuận hoặc giá trị khách hàng dài hạn khi chưa có bằng chứng tương ứng.

**Ghi nhớ:** **RANK()** giữ khoảng trống sau nhóm hòa; **DENSE_RANK()** đánh số liên tục giữa các mức doanh thu; **ROW_NUMBER()** đánh số từng khách theo thứ tự được xác định. Khi nhiều khách cùng doanh thu, chọn hàm không phải chuyện cú pháp nhỏ: đó là **quyết định về ý nghĩa của “top khách hàng”**, có thể thay đổi những người được nhận ưu đãi, chăm sóc hoặc đưa vào phân tích tiếp theo.
