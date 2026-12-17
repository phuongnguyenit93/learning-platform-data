# Join nhiều nguồn và xử lý quan hệ làm tăng số lượng bản ghi

Một query join có thể không mất dòng, không lỗi kiểu và vẫn làm doanh thu tăng gấp nhiều lần. Nguyên nhân thường là các nguồn có grain khác nhau: một đơn có nhiều dòng hàng, nhiều lần giao và nhiều nhãn. Nối tất cả theo order_id tạo các tổ hợp hợp lệ về SQL nhưng không đại diện cho các giao dịch độc lập.

Mục tiêu không phải làm mọi join giữ nguyên số dòng. Mục tiêu là **chọn đúng quan hệ và grain của kết quả, rồi bảo đảm mỗi chỉ số chỉ được tính ở grain phù hợp**. Trong kho dữ liệu và lakehouse, đây là cơ sở để xây fact, dimension, bảng bridge và các model biến đổi có thể đối soát.

Sau bài học, bạn có thể:

- Dự đoán số dòng của join từ cardinality theo khóa.
- Phân biệt fan-out hợp lệ với duplicate do lỗi và join sai khóa.
- Chọn aggregate-before-join, semi join, bridge hoặc chọn một bản ghi có quy tắc.
- Kiểm soát null, bộ lọc, quan hệ có hiệu lực theo thời gian và dữ liệu nguồn chưa đầy đủ.
- Kiểm tra cả grain, tập khóa và giá trị chỉ số sau từng bước.

## 1. Grain là lời hứa về ý nghĩa một dòng

Grain mô tả một dòng đại diện cho điều gì. Ví dụ:

| Bảng | Grain | Khóa logic có thể có |
| --- | --- | --- |
| orders | Một đơn trong một tenant | tenant_id + order_id |
| order_lines | Một dòng hàng của đơn | tenant_id + order_id + line_id |
| shipments | Một lần giao của đơn | tenant_id + shipment_id |
| order_tags | Một quan hệ đơn–nhãn | tenant_id + order_id + tag_id |
| order_summary | Một đơn sau tổng hợp | tenant_id + order_id |

Cùng có cột order_id không có nghĩa hai bảng có cùng grain. Nối order_lines và shipments theo order_id có thể tạo một dòng cho **mỗi cặp dòng hàng–lần giao**, không còn là một dòng hàng đơn thuần.

Nếu nghiệp vụ không có quan hệ trực tiếp giữa từng line và từng shipment, một cặp trong output cũng không chứng minh dòng hàng đó đã nằm trong lần giao tương ứng.

### 1.1 Cardinality là quan hệ của khóa join

| Quan hệ | Ý nghĩa | Tác động thường thấy |
| --- | --- | --- |
| 1:1 | Mỗi khóa trái khớp tối đa một hàng phải và ngược lại | Có thể giữ grain nếu phạm vi đúng |
| n:1 | Nhiều hàng trái cùng khớp một hàng dimension | Có thể làm giàu mà không tăng dòng trái |
| 1:n | Một hàng trái khớp nhiều hàng phải | Grain mở rộng sang chi tiết |
| n:m | Nhiều hàng hai phía cùng khớp | Sinh các cặp, thường tăng mạnh số dòng |

Đây là quan hệ **đối với điều kiện join**, không phải nhãn cố định của cả bảng. Một dimension có unique surrogate_key vẫn có thể có nhiều hàng cho natural_key khi lưu lịch sử. Join theo natural_key mà bỏ điều kiện thời gian có thể trở thành n:m.

### 1.2 Số dòng tăng không tự là lỗi

Nếu muốn một dòng cho mỗi đơn–nhãn, một đơn có hai nhãn phải tạo hai dòng. Nếu muốn một dòng cho mỗi đơn, cùng phép join đó phá grain mong muốn.

Vì vậy, trước khi code hãy ghi:

```text
Grain đầu ra:
Khóa duy nhất dự kiến:
Nguồn và grain từng đầu vào:
Quan hệ kỳ vọng trên từng cạnh join:
Chỉ số nằm ở grain nào:
Chính sách khi không khớp, khớp nhiều hoặc key null:
```

Câu “join để lấy thêm cột” chưa đủ đặc tả, đặc biệt khi cột mới đến từ bảng chi tiết.

## 2. Ví dụ tự chứa: đơn, dòng hàng, lần giao và nhãn

Dữ liệu dưới đây là giả định học tập độc lập. Mọi amount tính bằng **VND**, đã thống nhất tiền tệ và phạm vi. Bài không cần tỷ giá.

Các nguồn được giả định là snapshot nhất quán, đầy đủ trong phạm vi ba đơn đang xét. Vì thế, trong ví dụ, không có dòng chi tiết nghĩa là không có chi tiết thuộc phạm vi, khác với một nguồn chưa nạp xong.

### 2.1 Orders

Tất cả thuộc tenant T1. Dùng tenant_id trong mọi khóa/join dù bảng hiển thị rút gọn.

| Order | Khách hàng | Order date |
| --- | --- | --- |
| O100 | C1 | 2026-11-12 |
| O200 | C2 | 2026-11-12 |
| O300 | C3 | 2026-11-12 |

Grain một dòng mỗi đơn; tổng ba dòng.

### 2.2 Order lines

line_net_amount là giá trị ròng của từng dòng sau quy tắc nghiệp vụ đã chuẩn hóa.

| Order | Line | line_net_amount |
| --- | --- | --- |
| O100 | L1 | 100000 |
| O100 | L2 | 50000 |
| O200 | L3 | 80000 |

Tổng dòng hàng đúng:

```text
O100 = 150000
O200 = 80000
O300 = 0 trong phạm vi dữ liệu đầy đủ
Tổng = 230000 VND
```

O300 được giữ để kiểm tra left join và trường hợp không có chi tiết.

### 2.3 Shipments

shipment_fee là phí riêng của mỗi lần giao.

| Order | Shipment | shipment_fee |
| --- | --- | --- |
| O100 | S1 | 10000 |
| O100 | S2 | 15000 |
| O200 | S3 | 8000 |

Tổng phí giao đúng là O100=25000, O200=8000, O300=0; toàn tập 33000 VND.

Không có dữ kiện line_id–shipment_id. Không được tự khẳng định L1 thuộc S1 và L2 thuộc S2 chỉ vì số dòng hai phía bằng nhau.

### 2.4 Order tags

| Order | Tag |
| --- | --- |
| O100 | TAG_A |
| O100 | TAG_B |
| O200 | TAG_A |

Ba quan hệ đơn–nhãn hợp lệ, không phải ba đơn khác nhau. O100 thuộc hai nhóm cùng lúc.

### 2.5 Mục tiêu biến đổi đầu tiên

Tạo order_summary có một dòng mỗi tenant/order:

- line_count.
- line_net_amount.
- shipment_count.
- shipment_fee.
- tag_count.

Không yêu cầu một dòng chứa một tổ hợp line–shipment–tag. Chọn cách join phải đáp ứng mục tiêu này.

## 3. Dự đoán fan-out trước khi chạy query

Một inner join tạo một hàng cho mỗi cặp thỏa điều kiện. Left join còn giữ hàng trái không khớp bằng phần phải null. Đây là ngữ nghĩa được PostgreSQL mô tả trong phần joined tables. Xem [PostgreSQL: table expressions và joins](https://www.postgresql.org/docs/current/queries-table-expressions.html).

Với join bằng một khóa k:

```text
inner output tại k = n_left(k) × n_right(k)
```

Nếu join left và xét một hàng trái, số hàng sau join bằng max(1, số match bên phải). Với nhiều bảng con độc lập chỉ nối theo cùng khóa đơn:

```text
output tại một đơn =
    max(1, line_count)
  × max(1, shipment_count)
  × max(1, tag_count)
```

Công thức này áp dụng cho hình dạng query cụ thể đang xét, không cho mọi điều kiện join. Nếu thêm quan hệ line–shipment hoặc điều kiện khác giữa các bảng con, số cặp phải được suy lại.

### 3.1 Query nối thẳng

```sql
SELECT
    o.tenant_id,
    o.order_id,
    l.line_id,
    l.line_net_amount,
    s.shipment_id,
    s.shipment_fee,
    t.tag_id
FROM orders o
LEFT JOIN order_lines l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
LEFT JOIN shipments s
  ON o.tenant_id = s.tenant_id
 AND o.order_id = s.order_id
LEFT JOIN order_tags t
  ON o.tenant_id = t.tenant_id
 AND o.order_id = t.order_id;
```

Số dòng dự kiến:

| Order | Lines | Shipments | Tags | Dòng sau ba left join |
| --- | --- | --- | --- | --- |
| O100 | 2 | 2 | 2 | 8 |
| O200 | 1 | 1 | 1 | 1 |
| O300 | 0 | 0 | 0 | 1 hàng có phần con null |
| Tổng | 3 | 3 | 3 | 10 |

Nếu dùng inner join cho cả ba cạnh, O300 mất và tổng còn 9 dòng. Inner join không sửa việc O100 vẫn có 8 tổ hợp.

### 3.2 Tám tổ hợp của O100

| Line | Shipment | Tag | line_net_amount | shipment_fee |
| --- | --- | --- | --- | --- |
| L1 | S1 | TAG_A | 100000 | 10000 |
| L1 | S1 | TAG_B | 100000 | 10000 |
| L1 | S2 | TAG_A | 100000 | 15000 |
| L1 | S2 | TAG_B | 100000 | 15000 |
| L2 | S1 | TAG_A | 50000 | 10000 |
| L2 | S1 | TAG_B | 50000 | 10000 |
| L2 | S2 | TAG_A | 50000 | 15000 |
| L2 | S2 | TAG_B | 50000 | 15000 |

Mỗi line bị lặp 2 shipments × 2 tags = 4 lần. Mỗi shipment cũng bị lặp 2 lines × 2 tags = 4 lần.

Nếu cộng trên bảng này:

```text
O100 line amount sai = (100000 + 50000) × 4 = 600000
O100 shipment fee sai = (10000 + 15000) × 4 = 100000

Toàn tập line amount sai = 600000 + 80000 = 680000
Toàn tập shipment fee sai = 100000 + 8000 = 108000
```

Số đúng lần lượt là 230000 và 33000. Không có duplicate trong input vẫn có fan-out trong output.

### 3.3 Group by order sau join không tự khôi phục số đúng

Query sau vẫn sai:

```sql
SELECT
    o.tenant_id,
    o.order_id,
    SUM(l.line_net_amount) AS line_net_amount,
    SUM(s.shipment_fee) AS shipment_fee
FROM orders o
LEFT JOIN order_lines l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
LEFT JOIN shipments s
  ON o.tenant_id = s.tenant_id
 AND o.order_id = s.order_id
LEFT JOIN order_tags t
  ON o.tenant_id = t.tenant_id
 AND o.order_id = t.order_id
GROUP BY o.tenant_id, o.order_id;
```

GROUP BY làm output có một hàng mỗi đơn, nhưng SUM đã nhận các giá trị lặp. Grain bề ngoài đúng không chứng minh số đo đúng.

## 4. Chẩn đoán: nhiều hàng vì nguyên nhân nào?

Trước khi sửa, phân biệt các loại:

| Nguyên nhân | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| Quan hệ 1:n thật | Một đơn có nhiều dòng | Giữ grain chi tiết hoặc tổng hợp có chủ đích |
| Hai nhánh chi tiết độc lập | Lines × shipments | Tổng hợp mỗi nhánh hoặc mô hình riêng |
| Duplicate do ingest/replay | Cùng line_id và cùng nội dung xuất hiện hai lần | Khử bản lặp theo định danh và hợp đồng |
| Cùng key khác nội dung | Một line_id có hai giá trị không phân xử được | Báo xung đột hoặc chọn version theo quy tắc |
| Join thiếu phạm vi | Bỏ tenant_id | Sửa key join |
| Dimension lịch sử | Một customer_id có nhiều version | Join theo hiệu lực hoặc snapshot đã chốt |
| Bridge n:m thật | Đơn có nhiều tag | Giữ quan hệ và quy tắc phân bổ/chỉ số phù hợp |
| Explode mảng độc lập | Hai mảng tạo tích số phần tử | Xác định quan hệ mảng, không explode tùy ý |

Không chữa mọi loại bằng một hàm dropDuplicates. Duplicate của một event và hai event hợp lệ có giá trị giống nhau là hai tình huống khác.

### 4.1 Kiểm tra grain tại từng đầu vào

```sql
SELECT tenant_id, order_id, line_id, COUNT(*) AS n
FROM order_lines
GROUP BY tenant_id, order_id, line_id
HAVING COUNT(*) > 1;
```

Truy vấn trả về key có nhiều hàng, chưa tự quyết định hàng nào đúng. Nếu bảng là lịch sử line version, nhiều hàng có thể hợp lệ ở grain lịch sử nhưng model “line hiện hành” cần bước chọn phiên bản.

Không kiểm tra uniqueness của order_id trên order_lines rồi kết luận hai dòng O100 là lỗi. Khóa đúng phải phản ánh grain.

### 4.2 Kiểm tra multiplicity theo join key

```sql
SELECT tenant_id, order_id, COUNT(*) AS lines_per_order
FROM order_lines
GROUP BY tenant_id, order_id;
```

Làm tương tự cho shipments/tags rồi tính số tổ hợp dự kiến. Cách này tìm được key nóng trước khi materialize một bảng join lớn.

Các chỉ số hữu ích là max/p95 multiplicity và những key có fan-out cao nhất. Số dòng trung bình nhỏ có thể che một đơn có hàng nghìn chi tiết ở nhiều nhánh.

### 4.3 Kiểm tra mọi key có cùng ngữ nghĩa

Trước khi join nhiều nguồn:

- Thống nhất kiểu mà không phá danh tính, như giữ số 0 đầu khi đó là mã.
- Xác định tenant, nguồn và code system.
- Kiểm tra mã có tái sử dụng theo thời gian không.
- Không dùng tên hiển thị thay mã ổn định.
- Xác định trạng thái nguồn: current, history, CDC hay snapshot.
- Ghim phạm vi và thời điểm đủ nhất quán cho phép đối soát.

Một join key cùng tên chưa chứng minh cùng thực thể. Một cột order_id ở marketplace có thể khác định danh order_id ở hệ thống quản lý kho.

## 5. Cách 1: tổng hợp từng nhánh về grain đích trước khi join

Với mục tiêu một dòng mỗi đơn, mỗi nhánh cần trở thành tối đa một dòng cho tenant/order trước khi ghép.

```sql
WITH line_totals AS (
    SELECT
        tenant_id,
        order_id,
        COUNT(*) AS line_count,
        SUM(line_net_amount) AS line_net_amount
    FROM order_lines
    GROUP BY tenant_id, order_id
),
shipment_totals AS (
    SELECT
        tenant_id,
        order_id,
        COUNT(*) AS shipment_count,
        SUM(shipment_fee) AS shipment_fee
    FROM shipments
    GROUP BY tenant_id, order_id
),
tag_totals AS (
    SELECT
        tenant_id,
        order_id,
        COUNT(*) AS tag_count
    FROM order_tags
    GROUP BY tenant_id, order_id
)
SELECT
    o.tenant_id,
    o.order_id,
    COALESCE(l.line_count, 0) AS line_count,
    COALESCE(l.line_net_amount, 0) AS line_net_amount,
    COALESCE(s.shipment_count, 0) AS shipment_count,
    COALESCE(s.shipment_fee, 0) AS shipment_fee,
    COALESCE(t.tag_count, 0) AS tag_count
FROM orders o
LEFT JOIN line_totals l
  ON o.tenant_id = l.tenant_id
 AND o.order_id = l.order_id
LEFT JOIN shipment_totals s
  ON o.tenant_id = s.tenant_id
 AND o.order_id = s.order_id
LEFT JOIN tag_totals t
  ON o.tenant_id = t.tenant_id
 AND o.order_id = t.order_id;
```

Kết quả:

| Order | line_count | line_net_amount | shipment_count | shipment_fee | tag_count |
| --- | --- | --- | --- | --- | --- |
| O100 | 2 | 150000 | 2 | 25000 | 2 |
| O200 | 1 | 80000 | 1 | 8000 | 1 |
| O300 | 0 | 0 | 0 | 0 | 0 |

Mỗi nhánh đã có grain một dòng mỗi đơn. Join n:1 từ orders tới từng nhánh giữ ba dòng.

### 5.1 COALESCE chỉ đúng với hợp đồng dữ liệu đầy đủ

Ví dụ đã giả định các snapshot đầy đủ. Vì vậy không có line của O300 được diễn giải là số line bằng 0 và amount bằng 0 trong phạm vi.

Nếu nguồn lines đang lỗi hoặc chưa nạp xong, thiếu match có thể nghĩa “chưa biết”. Khi đó biến null thành 0 làm người đọc tin rằng không có doanh thu thay vì biết nguồn chưa đủ.

Có thể bổ sung:

```text
line_source_status
shipment_source_status
input_frontier
is_complete_for_scope
```

Chỉ dùng zero khi đã chọn đúng ngữ nghĩa. Null, 0 và source incomplete là những trạng thái khác nhau.

PostgreSQL phân biệt COUNT(*) với COUNT(expression) và SUM bỏ qua null; SUM trên tập không có giá trị không tự trở thành zero. Xem [PostgreSQL: aggregate functions](https://www.postgresql.org/docs/current/functions-aggregate.html).

### 5.2 Tổng hợp phải giữ đủ thông tin cho phép tính sau

Nếu cần average phí mỗi shipment, giữ tổng fee và shipment_count rồi tính tỷ lệ. Không chỉ giữ một average mỗi đơn rồi lấy average các đơn nếu mục tiêu là average trên mọi shipment.

Với fixture:

```text
Tổng fee / tổng shipment_count
= 33000 / 3 = 11000 VND/shipment
```

Average của 12500 VND ở O100 và 8000 VND ở O200 là 10250, mang trọng số theo đơn có shipment, khác mục tiêu theo shipment.

Chọn grain giúp tránh nhân dòng; chọn phép tổng hợp phù hợp giúp tránh sai trọng số.

### 5.3 Không tổng hợp mất thuộc tính cần dùng

Một order_summary không còn chi tiết line. Nếu báo cáo cần sản phẩm của từng line, đừng buộc summary đáp ứng bằng cách thêm product_id tùy ý.

Có thể xây các model riêng:

- order_summary cho chỉ số cấp đơn.
- order_line_fact cho giá trị dòng hàng.
- shipment_fact cho chỉ số lần giao.
- order_tag_bridge cho thành viên nhãn.

Những model này chia sẻ dimension và khóa, nhưng không cần bị ép thành một bảng phẳng dùng cho mọi câu hỏi.

## 6. Cách 2: dùng EXISTS khi chỉ cần lọc theo sự tồn tại

Yêu cầu “các đơn có TAG_A” không cần thêm một hàng cho từng tag.

```sql
SELECT o.*
FROM orders o
WHERE EXISTS (
    SELECT 1
    FROM order_tags t
    WHERE t.tenant_id = o.tenant_id
      AND t.order_id = o.order_id
      AND t.tag_id = 'TAG_A'
);
```

Kết quả là O100 và O200, mỗi đơn một lần. Nếu một nguồn tag vô tình có hai record TAG_A giống nhau, EXISTS vẫn trả điều kiện tồn tại thay vì nhân dòng đầu ra. Duplicate trong nguồn vẫn cần được theo dõi chất lượng riêng.

Khi chỉ cần loại đơn có tag, dùng NOT EXISTS với ngữ nghĩa rõ. Không tự đổi sang NOT IN trên một subquery có thể chứa null rồi cho rằng hai dạng luôn tương đương.

### 6.1 Null trong key join

So sánh bằng thông thường không làm hai null tự khớp. Spark có toán tử null-safe `<=>` cho trường hợp cần so null bằng nhau. Dùng null-safe cho key thiếu có thể ghép mọi hàng “không biết mã” với nhau và tạo fan-out lớn. Xem [Spark SQL: NULL semantics](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html).

Do đó:

- Null key không mặc định cùng một thực thể.
- Không thay mọi null bằng chuỗi UNKNOWN rồi join nếu chưa có hợp đồng.
- Giữ unmatched/invalid-key để điều tra.
- Nếu có một unknown member trong dimension, nêu rõ đó là quy ước mô hình và chỉ số nào được phép dùng.

Một unknown member duy nhất có thể phục vụ báo cáo, nhưng không nên trở thành bằng chứng hai record nguồn thực sự cùng danh tính.

## 7. Cách 3: chọn một bản ghi theo quy tắc nghiệp vụ

Có nhu cầu hợp lệ chỉ lấy một hàng, chẳng hạn “lần giao đầu tiên đã hoàn tất của đơn”. Khi đó cần định nghĩa:

- Bộ lọc trạng thái.
- Cột thời gian dùng để xếp.
- Cách xử lý bằng thời gian.
- Định danh phân xử ổn định.
- Dữ liệu muộn/correction có làm lựa chọn thay đổi không.

SQL minh họa cho một nguồn có thêm shipped_at và status:

```sql
WITH ranked_shipments AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, order_id
            ORDER BY shipped_at, shipment_id
        ) AS rn
    FROM shipments s
    WHERE status = 'COMPLETED'
      AND shipped_at IS NOT NULL
)
SELECT
    o.tenant_id,
    o.order_id,
    s.shipment_id AS first_completed_shipment_id
FROM orders o
LEFT JOIN ranked_shipments s
  ON o.tenant_id = s.tenant_id
 AND o.order_id = s.order_id
 AND s.rn = 1;
```

Cột thời gian/status ở đây là phần mở rộng minh họa, không có trong fixture chính và không làm thay đổi đáp án của nó.

ROW_NUMBER giải quyết lựa chọn một hàng theo thứ tự đã quy định. Nó không hợp lệ nếu mục tiêu là tổng fee của mọi shipment; bỏ S2 sẽ làm thiếu 15000 ở O100.

Không dùng ANY_VALUE, MIN hoặc MAX để “lấy đại cột” nhằm vượt qua lỗi GROUP BY. Một giá trị ổn định về cú pháp chưa chứng minh đúng ý nghĩa.

## 8. Cách 4: giữ bridge và định nghĩa chỉ số đa giá trị

Order_tags là một bridge đơn–nhãn. Nó biểu diễn O100 đồng thời có TAG_A và TAG_B.

### 8.1 Chỉ số đầy đủ theo thành viên có thể không cộng được qua nhãn

Join order_summary đúng với order_tags:

| Tag | Các đơn thành viên | Tổng line amount theo thành viên |
| --- | --- | --- |
| TAG_A | O100, O200 | 230000 |
| TAG_B | O100 | 150000 |

Tổng hai dòng tag bằng 380000, lớn hơn tổng đơn 230000 vì O100 thuộc cả hai nhóm. Đây có thể là kết quả đúng với câu hỏi “mỗi tag liên quan tới bao nhiêu giá trị”, nếu người dùng biết các nhóm chồng lấn.

Không cộng mọi tag để suy tổng doanh thu toàn hệ thống. Distinct order count theo từng tag cũng không cộng tuyến tính khi thành viên chồng nhau.

### 8.2 Nếu cần tổng qua nhãn bằng tổng đơn, phải có phân bổ

Một quy tắc học tập là chia đều giá trị đơn cho các tag của nó:

```text
O100 có 2 tag → mỗi tag nhận weight 0.5
O200 có 1 tag → TAG_A nhận weight 1
```

Kết quả:

```text
TAG_A = 150000 × 0.5 + 80000 × 1 = 155000
TAG_B = 150000 × 0.5 = 75000
Tổng phân bổ = 230000
```

SQL khái niệm, sau khi xác nhận mỗi cặp đơn–tag duy nhất:

```sql
WITH tag_counts AS (
    SELECT tenant_id, order_id, COUNT(*) AS n
    FROM order_tags
    GROUP BY tenant_id, order_id
),
weighted_tags AS (
    SELECT
        t.tenant_id,
        t.order_id,
        t.tag_id,
        1.0 / c.n AS allocation_weight
    FROM order_tags t
    JOIN tag_counts c
      ON t.tenant_id = c.tenant_id
     AND t.order_id = c.order_id
)
SELECT
    w.tag_id,
    SUM(s.line_net_amount * w.allocation_weight)
        AS allocated_line_amount
FROM order_summary s
JOIN weighted_tags w
  ON s.tenant_id = w.tenant_id
 AND s.order_id = w.order_id
GROUP BY w.tag_id;
```

Chia đều là một quyết định nghiệp vụ của ví dụ, không tự là attribution đúng cho mọi chiến dịch. Có thể cần trọng số theo quy tắc khác, được version hóa và có chủ sở hữu.

### 8.3 Kiểm tra bảo toàn và trường hợp không có tag

Với mỗi đơn được phân bổ đầy đủ:

```text
SUM(weight theo tag của đơn) = 1
```

Một đơn không có tag nhưng có amount dương sẽ bị mất khỏi query inner join trên. Cần chọn chính sách: nhóm UNASSIGNED có weight 1, báo riêng phần chưa phân bổ hoặc loại với lý do được công bố.

Trong fixture, O300 có amount 0 nên tổng phân bổ vẫn bằng 230000. Không dùng tình cờ này để kết luận query đã bảo toàn mọi đơn trong dữ liệu thật.

Nếu làm tròn tiền theo từng nhánh phân bổ, cần quy tắc xử lý phần dư và phép đối soát. Không để tổng trọng số đúng nhưng tổng sau làm tròn sai mà không có giải thích.

## 9. Vì sao các cách sửa nhanh thường không an toàn?

### 9.1 SELECT DISTINCT toàn dòng

Trong tám tổ hợp O100, line_id, shipment_id hoặc tag_id khác nhau. DISTINCT toàn dòng vẫn giữ đủ tám hàng.

Nếu bỏ các ID rồi DISTINCT, có thể vô tình gộp hai giao dịch thật có cùng giá trị. Kết quả trông nhỏ hơn nhưng mất grain và lineage.

### 9.2 SUM(DISTINCT amount)

Nếu một đơn có hai line khác nhau cùng amount 100000, tổng đúng là 200000. SUM(DISTINCT amount) chỉ cộng 100000.

Tính duy nhất cần gắn với identity của fact, không gắn với giá trị số. Cùng giá trị không có nghĩa cùng sự kiện.

### 9.3 COUNT(DISTINCT line_id)

Cách này có thể đếm line đúng nếu line_id duy nhất trong scope và key đủ đầy, nhưng không sửa SUM(line_amount) hoặc SUM(shipment_fee) vẫn bị lặp.

Ngoài ra, nếu line_id chỉ duy nhất trong một đơn, đếm distinct line_id trên nhiều đơn có thể gộp nhầm. Dùng định danh đầy đủ hoặc một surrogate key được quản lý.

### 9.4 Chia tổng cho fan-out quan sát được

Với O100 ở fixture, chia 600000 cho 4 cho 150000. Nhưng hệ số có thể thay đổi theo order, filter, null, trạng thái hoặc quan hệ giữa bảng con.

Một phép chia chung cho cả tập có thể làm một số đơn đúng, số khác sai. Nó cũng không sửa mất dòng do inner join hoặc mapping sai.

Nếu nghiệp vụ thật sự có trọng số, biểu diễn weight ở grain quan hệ và kiểm tra bảo toàn như bridge, không suy một hệ số chữa số liệu từ kết quả đã sai.

### 9.5 Aggregate ở quá nhiều grain rồi cộng tiếp

Giả sử đã có một dòng order_summary nhưng lại join tags, rồi cộng line_net_amount qua tất cả tag mà không có phân bổ. Pre-aggregation đã sửa fan-out từ shipments/lines, nhưng quan hệ tag vẫn có ý nghĩa nhiều thành viên.

Mỗi lần đổi grain cần đánh giá lại tính cộng được của từng measure. Không có một bước GROUP BY ban đầu nào bảo vệ mọi phép join về sau.

## 10. Bộ lọc, unmatched và lịch sử dimension

### 10.1 ON và WHERE có thể làm đổi ý nghĩa left join

Giả sử chỉ muốn các shipment COMPLETED nhưng vẫn giữ mọi đơn.

```sql
SELECT o.order_id, s.shipment_id
FROM orders o
LEFT JOIN shipments s
  ON o.tenant_id = s.tenant_id
 AND o.order_id = s.order_id
 AND s.status = 'COMPLETED';
```

Nếu đưa `s.status='COMPLETED'` vào WHERE, hàng không match có s.status null sẽ bị loại. O300 có thể mất khỏi output. Bộ lọc sau outer join và điều kiện ON không mặc định tương đương. Xem [PostgreSQL: outer join và điều kiện lọc](https://www.postgresql.org/docs/current/queries-table-expressions.html).

Chọn theo câu hỏi: “mọi đơn và shipment hoàn tất nếu có” khác “chỉ những đơn có shipment hoàn tất”.

### 10.2 COUNT(*) sau left join không phải số chi tiết

O300 vẫn có một hàng output với cột line null. COUNT(*) theo order sẽ cho 1; COUNT(l.line_id) cho 0 nếu line_id của line thật luôn không null.

Tuy nhiên, sau nhiều nhánh join, COUNT(l.line_id) của O100 cũng bị nhân. Cần count ở nguồn line hoặc sau khi đã xác định đúng grain.

### 10.3 Dimension lịch sử cần điều kiện hiệu lực

Một customer dimension có hai phiên bản cho C1. Join orders với dimension chỉ bằng customer_id có thể tạo hai dòng cho O100.

Một quan hệ temporal khái niệm:

```sql
LEFT JOIN customer_history d
  ON o.tenant_id = d.tenant_id
 AND o.customer_id = d.customer_id
 AND o.order_time >= d.valid_from
 AND (d.valid_to IS NULL OR o.order_time < d.valid_to)
```

Khoảng cần không chồng nhau với cùng natural key. Điểm thời gian order_time phải đủ chính xác theo hợp đồng. Nếu chỉ có order_date và dimension đổi trong ngày, cần quy tắc khác; không bịa giờ để phân xử.

Một cột current_flag có thể phục vụ câu hỏi theo thuộc tính hiện tại, nhưng không mặc định đúng cho báo cáo tại thời điểm đặt đơn.

### 10.4 Cùng grain nhưng khác cutoff vẫn có thể sai

Nguồn order_lines đã nạp tới 10:00, shipments mới tới 09:00 có thể làm summary trông thiếu phí giao. Không có fan-out nhưng kết quả vẫn không cùng phạm vi thời gian.

Lưu input snapshot/frontier, thời điểm hiệu lực và trạng thái hoàn tất. Nếu dùng nguồn đang thay đổi, xác định mức nhất quán mong muốn và cách đối soát khi nguồn chậm bắt kịp.

Cardinality đúng là điều kiện quan trọng, không phải toàn bộ bảo đảm đúng dữ liệu.

## 11. Kiểm tra join bằng grain, tập khóa và số đo

Một model cần vượt qua ba lớp kiểm tra:

1. **Cấu trúc:** key, null và kiểu phù hợp.
2. **Quan hệ:** cardinality, matched/unmatched và phạm vi đúng.
3. **Số liệu:** mỗi measure được bảo toàn hoặc thay đổi theo quy tắc đã định nghĩa.

Unique output key chỉ xác nhận không có hai hàng cùng key. Nó không phát hiện một SUM đã bị nhân rồi group lại thành một hàng.

### 11.1 Kiểm tra grain đầu ra

Đối với order_summary:

```sql
SELECT tenant_id, order_id, COUNT(*) AS n
FROM order_summary
GROUP BY tenant_id, order_id
HAVING COUNT(*) <> 1;
```

Query trả về key trùng, nhưng không thấy key hoàn toàn thiếu. Cần so tập key orders với output.

```sql
SELECT
    o.tenant_id AS expected_tenant,
    o.order_id AS expected_order,
    s.tenant_id AS actual_tenant,
    s.order_id AS actual_order
FROM orders o
FULL OUTER JOIN order_summary s
  ON o.tenant_id = s.tenant_id
 AND o.order_id = s.order_id
WHERE o.order_id IS NULL
   OR s.order_id IS NULL;
```

Đoạn này giả định key nguồn và output đã được kiểm tra not null, và mỗi phía có grain duy nhất phù hợp. Một query đối soát không nên lại tạo fan-out do output đang trùng; có thể trước hết lấy distinct key cho phép so tập key, đồng thời giữ test trùng riêng.

### 11.2 Kiểm tra số đo theo khóa

Expected từ order_lines:

```sql
SELECT
    tenant_id,
    order_id,
    COUNT(*) AS expected_line_count,
    SUM(line_net_amount) AS expected_line_amount
FROM order_lines
GROUP BY tenant_id, order_id;
```

So sánh từng order với order_summary. Làm tương tự cho shipments. Đặt zero cho đơn không có chi tiết chỉ khi hợp đồng đầy đủ như fixture.

Nếu chỉ so tổng toàn tập, một đơn bị tăng và một đơn bị giảm có thể bù nhau. Cần cả tổng và phân rã theo key, thời gian hoặc nhóm liên quan.

### 11.3 Đếm match trên cạnh n:1

Nếu một model line_fact muốn thêm thuộc tính product từ dimension, kỳ vọng mỗi line có tối đa một match:

```sql
SELECT
    l.tenant_id,
    l.order_id,
    l.line_id,
    COUNT(d.product_key) AS matching_dimensions
FROM order_lines l
LEFT JOIN product_dimension d
  ON l.tenant_id = d.tenant_id
 AND l.product_id = d.product_id
GROUP BY l.tenant_id, l.order_id, l.line_id
HAVING COUNT(d.product_key) > 1;
```

Ở model có lịch sử, cần thêm điều kiện hiệu lực đúng. Product_key dùng để count phải không null ở dimension thật.

Một join n:1 chỉ giữ đúng số line khi dimension thực sự có tối đa một hàng khớp. Foreign key hoặc test tồn tại chưa tự chứng minh điều kiện uniqueness này.

### 11.4 Theo dõi row count sau từng cạnh

Với query nối thẳng của fixture:

| Giai đoạn | Dòng |
| --- | --- |
| orders | 3 |
| orders left join lines | 4 |
| Thêm shipments | 6 |
| Thêm tags | 10 |
| GROUP BY order | 3, nhưng số đo vẫn sai nếu cộng trực tiếp |

Đây là bằng chứng vì sao đếm chỉ bảng cuối có thể bỏ lỡ lỗi. Trace số dòng cùng số distinct key và tổng kiểm soát sau từng bước giúp tìm đúng cạnh bắt đầu nhân dữ liệu.

Không đặt cảnh báo “mọi row count tăng là lỗi”. Cảnh báo phải so với grain và multiplicity mong đợi.

### 11.5 Kiểm tra có thể đặt trong dbt

dbt hỗ trợ data tests để diễn đạt các assertion về cột, bảng hoặc view; có thể dùng test generic và truy vấn kiểm tra theo model. Xem [dbt: data tests](https://docs.getdbt.com/reference/resource-properties/data-tests).

Các kiểm tra phù hợp ở đây gồm:

- Key của orders/order_summary không null và duy nhất theo khóa đầy đủ.
- Quan hệ parent tồn tại.
- Mỗi dimension match tối đa một hàng theo điều kiện thực tế.
- Không có khoảng hiệu lực chồng nhau.
- Số line/shipments và tổng amount theo order khớp nguồn.
- Weight bridge cộng bằng 1 trong phạm vi được phân bổ đầy đủ.
- Input/output key coverage phù hợp.

Một relationships test kiểm tra tồn tại parent không tự ngăn parent có nhiều hàng cùng join key. Cần kiểm tra uniqueness ở grain được sử dụng.

Các đoạn SQL trong bài là đặc tả thực hành; bài không khẳng định đã chạy dbt hoặc một database thật.

## 12. Thiết kế pipeline để join giữ đúng hợp đồng khi vận hành

### 12.1 Tách model theo trách nhiệm

Một DAG khái niệm:

```mermaid
flowchart LR
    O[Orders đã chuẩn] --> OS[Order summary]
    L[Lines hiện hành hợp lệ] --> LA[Tổng line theo order]
    S[Shipments hiện hành hợp lệ] --> SA[Tổng shipment theo order]
    T[Quan hệ order-tag duy nhất] --> TA[Tổng tag theo order]
    LA --> OS
    SA --> OS
    TA --> OS
    OS --> B[Model theo tag có hợp đồng attribution]
    T --> B
    L --> LF[Line fact riêng]
    S --> SF[Shipment fact riêng]
```

Không nhất thiết materialize mọi nút thành bảng. Có thể dùng view hoặc CTE tùy quy mô, nhưng ranh giới grain và test cần rõ.

Line_fact không mang toàn bộ shipment_fee của đơn như một measure có thể cộng tự do. Nếu cần phân phí xuống line, phải có allocation riêng và kiểm tra bảo toàn.

### 12.2 Incremental phải nhận biết thay đổi ở mọi nhánh

Một lỗi phổ biến là chỉ làm mới order_summary khi bảng orders thay đổi. Shipment S2 được sửa fee hoặc tag mới được thêm mà orders không cập nhật; summary sẽ cũ.

Một cách xác định scope ảnh hưởng:

```text
affected_orders =
    order keys thay đổi trong orders
  ∪ order keys thay đổi trong order_lines
  ∪ order keys thay đổi trong shipments
  ∪ order keys thay đổi trong order_tags
  ∪ keys ảnh hưởng bởi correction dimension/mapping
```

Sau đó tái tính scope cần thiết từ các nguồn có trạng thái/phiên bản đúng và thay kết quả theo khóa.

Cần xử lý cả delete: xóa line cuối của một order có thể làm tổng về 0, không sinh row aggregate mới. Nếu chỉ upsert những row aggregate còn xuất hiện, giá trị cũ có thể tồn tại sai.

Dữ liệu đến muộn cũng phải cập nhật đúng order/time scope. Một cửa sổ incremental cố định quá ngắn có thể bỏ sửa đổi ở lịch sử cũ.

### 12.3 Phiên bản nguồn và lineage

Để giải thích một order_summary, nên tìm được:

- Các line và shipment đã góp vào tổng.
- Quan hệ tag và quy tắc attribution nếu có.
- Snapshot/frontier của từng nguồn.
- Quy tắc current/version/hiệu lực đã chọn.
- Model/transform version và run.
- Các lỗi còn mở ảnh hưởng tới scope.

Không nhất thiết lặp mọi ID thành một chuỗi dài trong mỗi hàng summary. Có thể tham chiếu manifest hoặc audit ở grain phù hợp.

Nếu phải replay, dùng lại các artifact cần thiết hoặc công bố thế hệ kết quả mới với chênh lệch được giải thích.

### 12.4 Công bố dữ liệu đủ điều kiện

Trước khi thay bảng phục vụ:

1. Xác nhận nguồn đủ phạm vi và key hợp lệ.
2. Kiểm tra grain/cardinality từng nhánh.
3. Xây output staging.
4. Đối soát key coverage và measure.
5. Công bố phiên bản khi điều kiện đạt.
6. Lưu trạng thái chất lượng và lineage.

Một job xanh chỉ cho biết query không thất bại theo engine. Nó chưa chứng minh số liệu đúng hoặc nguồn đã đủ.

## 13. Chi phí thực thi và giới hạn của tối ưu kỹ thuật

Fan-out thường vừa sai số liệu vừa tăng tài nguyên:

- Nhiều row trung gian hơn.
- Shuffle lớn hơn.
- Sort/aggregate nặng hơn.
- Tăng dung lượng ghi và thời gian downstream.
- Hot key làm một số task chậm bất thường.

Tổng hợp sớm có thể giảm chi phí khi phù hợp grain. Lọc nguồn trước join cũng có thể giúp, nhưng phải giữ đúng ngữ nghĩa outer join và phạm vi chỉ số.

### 13.1 Broadcast không sửa cardinality

Broadcast một dimension trùng key chỉ làm các bản trùng được phân phối theo cách khác. Kết quả vẫn có thể nhân dòng.

Tương tự, đổi join algorithm, tăng worker hoặc repartition không làm SUM bị lặp trở thành đúng. Sửa hợp đồng quan hệ trước, sau đó tối ưu kế hoạch thực thi.

### 13.2 Hot key cần chẩn đoán theo quan hệ

Nếu một order có 1000 lines, 100 shipments và 20 tags, query nối thẳng có thể tạo:

```text
1000 × 100 × 20 = 2000000 tổ hợp cho riêng order đó
```

Không cần đọc toàn bộ output mới đoán được nguy cơ. Tính multiplicity mỗi nhánh và phân bố key trước.

Nếu nghiệp vụ thật cần hai triệu cặp, chi phí đó là một phần bài toán cần thiết kế. Nếu mục tiêu chỉ là một summary, đó là tín hiệu đang chọn sai hình dạng biến đổi.

### 13.3 Explode nhiều mảng có cùng vấn đề

Một record có hai phần tử trong mảng items và ba phần tử trong mảng labels. Explode độc lập cả hai có thể tạo sáu tổ hợp.

Nếu hai mảng đại diện cho các cặp theo vị trí, cần một phép ghép theo vị trí có hợp đồng và kiểm tra độ dài; không explode chéo. Nếu chúng là hai tập độc lập, phải quyết định cần quan hệ tích hay hai bảng con riêng.

Không zip hai mảng chỉ để giảm row count khi nguồn không bảo đảm quan hệ theo vị trí.

## 14. Bài tập

Làm trước khi xem phần hướng dẫn đáp án.

### Bài 1 — Grain và quan hệ

Với bốn bảng trong fixture:

a. Viết grain và khóa logic từng bảng.

b. Vì sao order_id không phải khóa duy nhất của order_lines?

c. Join lines với shipments theo order_id tạo grain nào?

d. Nếu muốn “line nào nằm trong shipment nào”, còn thiếu dữ liệu gì?

### Bài 2 — Tính fan-out

a. Query ba left join tạo bao nhiêu dòng cho O100, O200 và O300?

b. Nếu cả ba cạnh là inner join, tổng bao nhiêu dòng?

c. Tổng line_net_amount và shipment_fee sai của query nối thẳng là bao nhiêu?

d. GROUP BY order sau join có tự sửa hai tổng không?

### Bài 3 — Chọn cách sửa theo mục tiêu

Chọn thiết kế cho từng yêu cầu:

a. Một dòng mỗi order gồm tổng line và tổng fee.

b. Danh sách order có TAG_A, mỗi order một lần.

c. Shipment đầu tiên đã hoàn tất của mỗi order.

d. Phân tích order thuộc những tag nào.

e. Tổng giá trị qua tag phải bằng tổng giá trị order.

Giải thích vì sao không nên dùng cùng một phép chọn “một hàng bất kỳ” cho mọi yêu cầu.

### Bài 4 — DISTINCT có cứu được không?

a. Một order có hai line_id khác nhau, mỗi line amount 100000. SUM(DISTINCT amount) cho gì và vì sao sai?

b. DISTINCT toàn dòng có giảm tám tổ hợp O100 trong fixture không?

c. COUNT(DISTINCT line_id) có sửa được shipment_fee bị lặp không?

### Bài 5 — Phân bổ qua bridge

Dùng order_summary đúng và order_tags:

a. Tổng giá trị theo thành viên TAG_A và TAG_B là bao nhiêu?

b. Vì sao tổng hai tag lớn hơn tổng order?

c. Chia đều theo số tag của order cho kết quả phân bổ nào?

d. Nếu có order amount dương không có tag, cần chọn chính sách gì để không mất phần đó?

### Bài 6 — Null, filter và dimension lịch sử

a. COUNT(*) sau left join lines cho O300 là bao nhiêu? COUNT(line_id) là bao nhiêu nếu key line thật không null?

b. Đặt điều kiện status của shipments trong WHERE có thể làm gì với O300?

c. Dimension có hai version cùng natural key; vì sao unique surrogate_key chưa đủ để join đúng?

d. Null-safe equality trên hai key thiếu có thể tạo vấn đề gì?

### Bài 7 — Thẩm định pipeline

Nhóm đề xuất:

```text
- Nối thẳng mọi bảng chi tiết theo order_id.
- Group by order để chắc chắn còn một dòng.
- Dùng SUM(DISTINCT amount) để tránh lặp.
- Chỉ kiểm tra output row count bằng số orders.
- Chỉ cập nhật summary khi orders thay đổi.
- Dùng broadcast để xử lý fan-out.
```

Nêu lỗi của từng ý và một kế hoạch kiểm tra/biến đổi thay thế.

## 15. Hướng dẫn đáp án

### Bài 1

a. Orders: một order, key tenant/order. Lines: một line, key tenant/order/line. Shipments: một lần giao, key tenant/shipment trong hợp đồng fixture. Tags: một quan hệ order–tag, key tenant/order/tag.

b. Một order có nhiều line hợp lệ, như O100 có L1/L2.

c. Một dòng là một cặp line–shipment cùng order, và thêm tag sẽ thành tổ hợp line–shipment–tag.

d. Cần quan hệ phân bổ/chi tiết giao hàng, chẳng hạn shipment_lines với line_id và quantity giao. Không suy từ việc cùng order rằng mọi line nằm trong mọi shipment.

### Bài 2

a. O100=8, O200=1, O300=1; tổng 10.

b. 9 dòng; O300 không có match ở các bảng con.

c. Line amount sai: O100=600000 cộng O200=80000, tổng 680000. Fee sai: O100=100000 cộng O200=8000, tổng 108000.

d. Không. Group chỉ gộp các giá trị đã bị lặp. Đáp án đúng là line amount 230000 và fee 33000.

### Bài 3

a. Tổng hợp lines và shipments về tenant/order, rồi join n:1 vào orders; làm tương tự với tag_count nếu cần.

b. EXISTS hoặc một semi join có ngữ nghĩa tương đương.

c. Lọc trạng thái rồi chọn một hàng theo thời gian và tie-breaker ổn định được định nghĩa.

d. Giữ bridge order–tag và công bố grain/chỉ số thành viên rõ ràng.

e. Có attribution/allocation được chấp thuận, weight và chính sách cho order chưa có tag; kiểm tra bảo toàn.

Một hàng bất kỳ làm mất thông tin khi cần tổng hoặc đầy đủ quan hệ. Nó chỉ hợp lệ nếu chính quy tắc nghiệp vụ thật sự chọn một đại diện theo điều kiện xác định.

### Bài 4

a. Nó cho 100000 thay vì 200000 vì unique theo giá trị số, không theo identity line.

b. Không; các ID của tổ hợp khác nhau.

c. Không. Nó chỉ có thể sửa phép đếm line trong một số scope; fee và các sum khác vẫn có thể bị nhân.

### Bài 5

a. TAG_A=230000, TAG_B=150000.

b. O100 xuất hiện đầy đủ trong cả hai nhóm. Tổng các nhóm chồng lấn không phải tổng toàn hệ thống.

c. O100 chia 0.5 cho mỗi tag, O200 weight 1 cho TAG_A. Kết quả TAG_A=155000, TAG_B=75000, tổng=230000.

d. Chọn nhóm UNASSIGNED, báo riêng phần chưa phân bổ hoặc loại theo hợp đồng được công bố. Nếu mục tiêu bảo toàn toàn bộ doanh thu, không được âm thầm bỏ order không tag.

### Bài 6

a. COUNT(*)=1 vì hàng placeholder của left join; COUNT(line_id)=0 với giả định đã cho.

b. O300 có cột shipment null, điều kiện WHERE không đạt nên có thể bị loại. Đặt điều kiện trong ON nếu cần giữ mọi order và chỉ match shipment phù hợp.

c. Join theo natural key có thể match nhiều surrogate_key/version. Cần điều kiện hiệu lực hoặc snapshot hiện tại theo câu hỏi, đồng thời kiểm tra không chồng khoảng.

d. Mọi record cùng thiếu key có thể khớp nhau, tạo nhiều cặp và gộp sai danh tính. Null không tự có nghĩa “cùng một unknown entity”.

### Bài 7

- Nối mọi chi tiết tạo tích multiplicity giữa các nhánh độc lập.
- GROUP BY làm grain đầu ra trông đúng nhưng không gỡ các đóng góp đã lặp.
- SUM(DISTINCT amount) có thể bỏ hai giao dịch khác nhau cùng giá trị.
- Row count đúng không chứng minh tập key và số đo đúng; thiếu/nhân có thể bù nhau.
- Chỉ theo dõi orders bỏ lỡ sửa line/shipment/tag và delete chi tiết.
- Broadcast thay kế hoạch thực thi, không thay quan hệ logic.

Một kế hoạch phù hợp là chốt grain và key, chuẩn hóa/current hóa từng nguồn theo hợp đồng, kiểm tra uniqueness/cardinality, tổng hợp từng nhánh hoặc giữ fact/bridge riêng, rồi đối soát từng key và measure. Incremental lấy scope thay đổi từ mọi nhánh; công bố kết quả có phiên bản input/lineage và trạng thái đầy đủ.
