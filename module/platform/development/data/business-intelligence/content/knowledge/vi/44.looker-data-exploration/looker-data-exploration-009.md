# Kiểm tra tổng và đường đi từ chỉ số tới dữ liệu chi tiết

> **Chương:** Khám phá dữ liệu trong Looker  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Đối soát tổng trong Looker với số liệu từ nguồn dữ liệu.
- Truy vết một chỉ số từ measure trong LookML đến view, bảng nguồn và SQL được sinh ra.
- Dùng drill fields để mở đường đi từ một giá trị tổng hợp đến dữ liệu chi tiết.
- Thiết kế drill fields có khóa định danh và đủ thông tin nghiệp vụ.
- Kiểm tra filter được giữ lại khi drill từ một ô trong Explore.
- Phân biệt tổng cộng được với chỉ số không cộng được như distinct count, average và ratio.
- Nhận diện fanout, dữ liệu trùng, null và giới hạn số dòng trong kết quả drill.
- Kiểm tra tổng ở nhiều cấp: toàn bộ, theo nhóm và từng bản ghi.
- Thiết kế quy trình kiểm tra từ KPI đến chi tiết có thể lặp lại và kiểm toán.

## 2. Vì sao cần kiểm tra đường đi từ chỉ số đến chi tiết?

Một KPI trên dashboard thường là kết quả tổng hợp của nhiều dòng dữ liệu. Khi người dùng thấy doanh thu một cửa hàng tăng bất thường, họ cần trả lời được:

- Chỉ số này được định nghĩa bằng measure nào?
- Measure lấy dữ liệu từ view và bảng nguồn nào?
- Bộ lọc nào đang áp dụng?
- Giá trị tổng gồm những đơn hàng hoặc dòng hàng nào?
- Có bản ghi trùng, thiếu hoặc bị nhân lên qua join không?
- Tổng chi tiết có khớp với giá trị tổng hợp không?

Một báo cáo đáng tin cậy cần cho phép người dùng đi từ con số tổng đến các bản ghi giải thích được con số đó. Trong Looker, Explore, LookML, SQL và drill fields tạo thành đường truy vết này.

### 2.1. Ba lớp cần kiểm tra

| Lớp | Câu hỏi |
|---|---|
| Định nghĩa chỉ số | Measure đang tính gì, ở grain nào, dùng phép tổng hợp nào? |
| Truy vấn | Looker tạo SQL, join và filter ra sao? |
| Chi tiết | Những bản ghi nào tạo nên giá trị của ô đang xem? |

Không nên chỉ kiểm tra con số cuối cùng. Nếu measure đúng nhưng join làm nhân dòng, hoặc drill query không phản ánh đúng filter của ô, người dùng vẫn có thể đưa ra quyết định sai.

## 3. Bộ dữ liệu mẫu và grain

Dùng ví dụ bán hàng với hai bảng: `orders` và `order_items`.

**orders** — một dòng cho mỗi đơn hàng:

| order_id | customer_id | store | order_total |
|---|---|---|---:|
| O100 | C01 | A | 150 |
| O101 | C02 | B | 80 |
| O102 | C01 | A | 200 |
| O103 | C01 | B | 70 |
| O104 | C03 | B | 50 |
| **Tổng** | | | **550** |

**order_items** — một dòng cho mỗi dòng hàng:

| order_item_id | order_id | customer_id | store | product | quantity | net_sales |
|---|---|---|---|---|---:|---:|
| L01 | O100 | C01 | A | P01 | 2 | 100 |
| L02 | O100 | C01 | A | P02 | 1 | 50 |
| L03 | O101 | C02 | B | P01 | 1 | 80 |
| L04 | O102 | C01 | A | P02 | 2 | 200 |
| L05 | O103 | C01 | B | P03 | 1 | 70 |
| L06 | O104 | C03 | B | P01 | 1 | 50 |
| **Tổng** | | | | | | **550** |

Grain và khóa:

| View / bảng | Grain | Primary key |
|---|---|---|
| orders | Một đơn hàng | order_id |
| order_items | Một dòng hàng | order_item_id |

Trong ví dụ, tổng order_total và tổng net_sales cùng bằng 550 triệu VND. Đây là điều kiện đối soát được giả định cho bộ dữ liệu mẫu. Trong dữ liệu thực tế, hai tổng có thể khác nhau do thuế, phí giao hàng, chiết khấu cấp đơn, hoàn tiền hoặc quy tắc ghi nhận doanh thu. Trước khi so sánh, phải xác nhận hai chỉ số cùng định nghĩa và cùng phạm vi thời gian.

### 3.1. Tổng theo cửa hàng

| Store | Sales | Orders | Customers duy nhất |
|---|---:|---:|---:|
| A | 350 | 2 | 1 |
| B | 200 | 3 | 3 |
| **Toàn bộ** | **550** | **5** | **3** |

Tổng Sales và Orders có thể cộng từ hai cửa hàng vì mỗi dòng hàng và mỗi đơn thuộc một cửa hàng trong ví dụ. Distinct Customers không cộng được: C01 mua ở cả A và B, nên tổng distinct customer toàn bộ là 3 chứ không phải 1 + 3 = 4.

Đây là điểm cần nhớ khi kiểm tra tổng: không phải mọi measure ở cấp nhóm đều cộng lại để thành tổng toàn bộ.

## 4. Truy vết chỉ số từ LookML đến bảng nguồn

Trước khi drill, cần biết measure đang tính gì và field lấy dữ liệu ở đâu.

### 4.1. Khai báo view và khóa dòng

Ví dụ LookML cho view `order_items`:

~~~lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: order_item_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: store {
    type: string
    sql: ${TABLE}.store ;;
  }

  dimension: product {
    type: string
    sql: ${TABLE}.product ;;
  }

  dimension: quantity {
    type: number
    sql: ${TABLE}.quantity ;;
  }

  dimension: net_sales {
    type: number
    sql: ${TABLE}.net_sales ;;
    value_format_name: decimal_2
  }
}
~~~

`order_item_id` là khóa chính ở grain dòng hàng. Nếu khóa bị trùng hoặc null, một dòng chi tiết không còn được nhận diện duy nhất và việc kiểm tra fanout trở nên khó tin cậy.

### 4.2. Khai báo measure và drill fields

~~~lookml
measure: total_net_sales {
  label: "Doanh thu thuần"
  type: sum
  sql: ${net_sales} ;;
  value_format_name: decimal_2
  drill_fields: [
    order_id,
    order_item_id,
    customer_id,
    store,
    product,
    quantity,
    net_sales
  ]
}

measure: order_count {
  label: "Số đơn hàng"
  type: count_distinct
  sql: ${order_id} ;;
  drill_fields: [
    order_id,
    customer_id,
    store
  ]
}

measure: customer_count {
  label: "Số khách hàng"
  type: count_distinct
  sql: ${customer_id} ;;
  drill_fields: [
    customer_id,
    store,
    order_id
  ]
}

measure: average_order_value {
  label: "Giá trị đơn hàng trung bình"
  type: number
  sql: ${total_net_sales} / NULLIF(${order_count}, 0) ;;
  value_format_name: decimal_2
  drill_fields: [
    order_id,
    customer_id,
    store
  ]
}
~~~

Đoạn mã trên minh họa các measure bên trong view `order_items` ở mục trước. Đưa các khai báo này vào cùng định nghĩa view, tránh tạo hai block `view: order_items` trùng nhau trong cùng file.

`drill_fields` xác định các field xuất hiện trong kết quả drill của measure. Với measure doanh thu, danh sách có `order_item_id` để nhận diện từng dòng hàng và các dimension giúp người dùng hiểu dòng đó thuộc đơn, khách, cửa hàng và sản phẩm nào.

`drill_fields` không thay đổi công thức hoặc phép tổng hợp của measure. Nó chỉ định các field được đưa vào truy vấn drill. Grain của kết quả drill phụ thuộc tổ hợp field này; nếu không có khóa duy nhất, nhiều bản ghi nguồn có thể gộp thành một tổ hợp hoặc khó phân biệt.

Với measure đếm đơn, drill fields tập trung vào `order_id` và các thuộc tính của đơn. Với distinct customer, cần xem danh sách khách hàng và ngữ cảnh giao dịch tương ứng.

### 4.3. Khai báo Explore

~~~lookml
explore: order_items {
  label: "Phân tích doanh thu và dòng hàng"
}
~~~

Explore là nơi người dùng chọn dimension, measure và filter. Measure xác định logic KPI; drill fields xác định đường đi từ một giá trị measure đến tập field chi tiết có thể kiểm tra.

### 4.4. Lần theo định nghĩa một KPI

Với `total_net_sales`, đường truy vết là:

1. Người dùng chọn measure Doanh thu thuần trong Explore.
2. LookML định nghĩa measure bằng `type: sum`.
3. Measure tham chiếu dimension `net_sales`.
4. Dimension `net_sales` lấy từ cột `analytics.order_items.net_sales`.
5. SQL tổng hợp cột này theo dimensions và filters của truy vấn.
6. Khi drill vào một ô, Looker dùng drill fields để truy vấn chi tiết trong ngữ cảnh của ô đó.

Nếu bất kỳ bước nào không rõ, cần kiểm tra LookML hoặc SQL trước khi kết luận số liệu đúng.

## 5. Drill từ một giá trị tổng hợp đến dữ liệu chi tiết

Khi measure có `drill_fields`, người dùng có thể nhấp vào giá trị measure trong Explore hoặc một nội dung hỗ trợ drill để mở kết quả chi tiết.

### 5.1. Quy trình drill

1. Mở Explore dựa trên `order_items`.
2. Chọn Store và measure Doanh thu thuần.
3. Chạy truy vấn.
4. Xác nhận Store A có doanh thu 350.
5. Nhấp vào giá trị 350 của Store A.
6. Chọn hành động drill được hiển thị.
7. Kiểm tra các field chi tiết Looker trả về.
8. Xác nhận filter Store = A được áp dụng trong ngữ cảnh drill.
9. Đối chiếu các dòng hàng và tổng net_sales.
10. Quay lại Explore và thử Store B hoặc tổng toàn bộ.

Tên và cách hiển thị hành động drill có thể khác theo phiên bản Looker, cấu hình và loại nội dung. Hãy xác nhận trên giao diện thực tế của instance.

### 5.2. Kết quả drill của Store A

Với `drill_fields` của `total_net_sales`, kết quả dự kiến:

| order_id | order_item_id | customer_id | store | product | quantity | net_sales |
|---|---|---|---|---|---:|---:|
| O100 | L01 | C01 | A | P01 | 2 | 100 |
| O100 | L02 | C01 | A | P02 | 1 | 50 |
| O102 | L04 | C01 | A | P02 | 2 | 200 |
| **Tổng** | | | | | | **350** |

Tổng chi tiết: 100 + 50 + 200 = 350, khớp giá trị measure ở Explore.

### 5.3. Kết quả drill của Store B

| order_id | order_item_id | customer_id | store | product | quantity | net_sales |
|---|---|---|---|---|---:|---:|
| O101 | L03 | C02 | B | P01 | 1 | 80 |
| O103 | L05 | C01 | B | P03 | 1 | 70 |
| O104 | L06 | C03 | B | P01 | 1 | 50 |
| **Tổng** | | | | |---:| **200** |

Tổng chi tiết: 80 + 70 + 50 = 200.

### 5.4. Drill fields nên có gì?

Một bộ drill fields hữu ích thường gồm:

- **Khóa dòng:** order_item_id hoặc khóa duy nhất tương ứng với grain.
- **Khóa nghiệp vụ:** order_id, customer_id hoặc product_id.
- **Ngữ cảnh:** cửa hàng, khu vực, ngày giao dịch.
- **Nội dung giải thích:** sản phẩm, trạng thái, số lượng.
- **Measure cần đối soát:** net_sales, quantity hoặc amount.

Không đưa tất cả cột trong bảng vào drill chỉ vì có thể. Chọn những field giúp người dùng xác minh con số và hiểu giao dịch.

## 6. Filter và ngữ cảnh của kết quả drill

Drill cần giữ đúng ngữ cảnh của giá trị mà người dùng đã chọn. Nếu người dùng nhấp vào doanh thu của Store A trong tháng 01, kết quả chi tiết cần phản ánh Store A và tháng 01, cùng các filter liên quan của truy vấn gốc.

### 6.1. Kiểm tra filter của ô được chọn

Trước khi đối soát, xác nhận:

- Dimension trên hàng/cột của ô được nhấp.
- Filter người dùng chọn trong Explore.
- Filter từ dashboard hoặc dashboard action.
- Date range và timezone nếu chỉ số theo thời gian.
- Access filter hoặc điều kiện bảo mật áp dụng cho người dùng.

Không giả định rằng chỉ nhìn tên Store là đủ để biết tập dữ liệu drill. Cần kiểm tra filter hiển thị trong truy vấn chi tiết và đối chiếu với query gốc.

### 6.2. Filter thay đổi tổng như thế nào?

Ví dụ:

- Không filter Store: doanh thu = 550.
- Filter Store A: doanh thu = 350.
- Filter Store B: doanh thu = 200.
- Filter Product P01: doanh thu = 230 (100 + 80 + 50).

Nếu drill từ ô Store A, chi tiết phải giữ điều kiện Store A. Nếu drill từ ô Product P01, chi tiết phải giữ điều kiện Product P01 và các filter khác đang áp dụng.

### 6.3. Filter và quyền truy cập

Drill không phải cơ chế để vượt qua quyền truy cập. Người dùng chỉ nên thấy dữ liệu mà họ được phép truy vấn theo quyền Explore, access filter, user attributes và chính sách bảo mật của mô hình.

`drill_fields` không thay thế phân quyền. Không đưa trường nhạy cảm vào drill fields nếu người dùng của Explore không được phép xem trường đó. Kiểm thử bằng tài khoản có quyền khác nhau để xác nhận dữ liệu chi tiết tuân theo chính sách.

## 7. Kiểm tra tổng: additive và non-additive measures

Tổng ở Looker không phải lúc nào cũng bằng phép cộng các dòng đang hiển thị. Kết quả total thường được tính theo định nghĩa measure ở ngữ cảnh tổng thể, vì vậy các chỉ số không cộng được có thể khác tổng các giá trị nhóm.

### 7.1. Additive measure

Doanh thu thuần là chỉ số cộng được nếu các nhóm không chồng lấn và cùng phạm vi dữ liệu:

- Store A = 350.
- Store B = 200.
- Tổng = 550.

Khi drill chi tiết, tổng các dòng hàng cần khớp với measure ở cùng filter context.

### 7.2. Distinct count không cộng được qua nhóm chồng lấn

Số khách hàng duy nhất:

- Store A có C01: 1 khách.
- Store B có C01, C02, C03: 3 khách.
- Toàn bộ có C01, C02, C03: 3 khách.

1 + 3 = 4 nhưng distinct customer toàn bộ chỉ là 3 vì C01 xuất hiện ở cả hai cửa hàng.

Đây không phải lỗi tổng. Đây là đặc tính của `count_distinct`. Không cộng distinct count của các nhóm nếu một thực thể có thể xuất hiện ở nhiều nhóm.

Khi drill vào `customer_count`, danh sách có thể gồm nhiều đơn của cùng một customer nếu drill fields chứa cả `customer_id` và `order_id`. Khi xác minh số khách duy nhất, hãy đếm distinct `customer_id`; không lấy số dòng drill làm số khách hàng.

### 7.3. Average và ratio phải tính lại theo tử số, mẫu số

Giá trị đơn hàng trung bình:

- Store A: 350 / 2 = 175.
- Store B: 200 / 3 = 66,67.
- Toàn bộ: 550 / 5 = 110.

Không cộng 175 + 66,67 để ra tổng. Cũng không lấy trung bình đơn giản của hai AOV nếu số đơn ở mỗi cửa hàng khác nhau. Hãy tính lại bằng tổng doanh thu chia tổng số đơn.

### 7.4. Semi-additive measure

Một số measure có thể cộng theo một chiều nhưng không cộng theo chiều khác. Ví dụ tồn kho cuối ngày:

- Có thể cộng tồn kho của các sản phẩm tại cùng một ngày nếu mỗi sản phẩm/kho không bị trùng.
- Không nên cộng số tồn cuối ngày của nhiều ngày để suy ra tồn kho cuối tháng.

Với snapshot, phải chọn ngày cuối kỳ hoặc áp dụng logic semi-additive phù hợp. Drill nên cho thấy snapshot date để người dùng biết giá trị đại diện cho thời điểm nào.

## 8. Kiểm tra join, primary key và fanout

Một measure có thể đúng trong base view nhưng sai khi thêm dimension từ joined view nếu quan hệ làm nhân bản dòng.

### 8.1. Kiểm tra khóa chi tiết

Đối với `order_items`:

- Số dòng kỳ vọng = 6.
- Số `order_item_id` duy nhất = 6.
- Không có `order_item_id` null.
- Tổng `net_sales` = 550.

Nếu drill trả nhiều hơn sáu dòng trong tập toàn bộ mà không có lý do nghiệp vụ, kiểm tra join, grain và khóa.

### 8.2. Fanout khi nối orders với order_items

O100 có hai order_items. Nếu join orders sang order_items, `order_total` của O100 có thể xuất hiện hai lần:

| order_id | order_total | order_item_id |
|---|---:|---|
| O100 | 150 | L01 |
| O100 | 150 | L02 |
| O101 | 80 | L03 |
| O102 | 200 | L04 |
| O103 | 70 | L05 |
| O104 | 50 | L06 |

Tổng thô của order_total sau join = 150 + 150 + 80 + 200 + 70 + 50 = 700, trong khi tổng đúng từ orders là 550.

Looker có thể dùng symmetric aggregates để bảo vệ measure khi dialect hỗ trợ và LookML khai báo primary key, relationship chính xác. Tuy nhiên, hãy kiểm tra SQL và kết quả measure trong Explore; đừng coi drill hiển thị sáu dòng là bằng chứng mọi measure đều đã được bảo vệ.

### 8.3. Đối soát theo hai hướng

- Từ measure tổng xuống drill: tổng các dòng chi tiết phải khớp measure trong cùng filter context.
- Từ dữ liệu nguồn lên Explore: tổng và số dòng ở Explore phải khớp truy vấn độc lập trên bảng nguồn.
- Khi có join: kiểm tra cả số dòng, distinct primary key và measure ở hai phía.
- Khi có nhiều fact: kiểm tra từng fact riêng trước khi kiểm tra view kết hợp.

## 9. Dùng SQL để kiểm tra độc lập

Khi tổng trong Looker khác với số liệu nguồn, mở tab SQL của Explore và đọc truy vấn thực tế.

### 9.1. Truy vấn đối soát doanh thu

~~~sql
SELECT
  store,
  SUM(net_sales) AS total_net_sales,
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(DISTINCT customer_id) AS customer_count
FROM analytics.order_items
GROUP BY store
ORDER BY store;
~~~

Kết quả mong đợi:

| store | total_net_sales | order_count | customer_count |
|---|---:|---:|---:|
| A | 350 | 2 | 1 |
| B | 200 | 3 | 3 |

Tổng toàn bộ:

~~~sql
SELECT
  SUM(net_sales) AS total_net_sales,
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(DISTINCT customer_id) AS customer_count
FROM analytics.order_items;
~~~

Kết quả: total_net_sales = 550, order_count = 5, customer_count = 3.

### 9.2. Truy vấn kiểm tra khóa dòng

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNT(DISTINCT order_item_id) AS distinct_order_items,
  COUNTIF(order_item_id IS NULL) AS null_order_item_ids
FROM analytics.order_items;
~~~

Ví dụ trên dùng `COUNTIF` theo cú pháp BigQuery. Với Snowflake, Postgres, SQL Server hoặc dialect khác, thay bằng biểu thức tương ứng, chẳng hạn `SUM(CASE WHEN order_item_id IS NULL THEN 1 ELSE 0 END)`.

Kết quả mong đợi: row_count = 6, distinct_order_items = 6, null_order_item_ids = 0.

### 9.3. So sánh SQL của Looker với SQL nguồn

Tab SQL giúp kiểm tra:

- Bảng trong FROM.
- Những JOIN và điều kiện ON.
- Filter trong WHERE và HAVING.
- GROUP BY có đúng grain không.
- Phép aggregate và symmetric aggregate nếu có.
- Timezone, date truncation và logic null.
- Giới hạn dòng và sort order.

SQL độc lập cần dùng cùng điều kiện filter, cùng khoảng thời gian, cùng timezone và cùng định nghĩa KPI. Nếu không, hai con số khác nhau chưa chắc là lỗi.

## 10. Thiết kế drill fields và trải nghiệm kiểm tra

### 10.1. Chọn field theo mục đích

| Mục đích drill | Field nên có |
|---|---|
| Kiểm tra doanh thu dòng hàng | order_item_id, order_id, product, quantity, net_sales |
| Kiểm tra số đơn | order_id, customer_id, store, order date |
| Kiểm tra khách hàng duy nhất | customer_id, customer name hoặc mã thay thế được phép, store |
| Kiểm tra hoàn trả | return_line_id, order_id, product, return_amount, return_date |
| Kiểm tra tồn kho | product_id, warehouse_id, snapshot_date, on_hand_quantity |

### 10.2. Ưu tiên khóa định danh

Nếu drill chỉ hiển thị Product, Store và Sales mà không có khóa dòng, người dùng khó nhận diện hai dòng trông giống nhau. Hãy thêm primary key hoặc mã giao dịch phù hợp.

Với dữ liệu nhạy cảm, có thể dùng mã thay thế hoặc dimension đã được mask. Không cần đưa tên, email, số điện thoại hoặc thông tin cá nhân vào drill nếu mục tiêu chỉ là đối soát số liệu.

### 10.3. Giới hạn kết quả chi tiết

Một truy vấn drill có thể bị giới hạn bởi row limit, quyền truy cập hoặc giới hạn tải xuống. Nếu kết quả cho biết đã trả về một phần dữ liệu, không cộng phần đang nhìn thấy rồi kết luận đó là tổng đầy đủ.

Khi cần đối soát toàn bộ:

- Kiểm tra số dòng trả về và thông báo giới hạn.
- Tăng giới hạn nếu quyền và cấu hình cho phép.
- Dùng download theo chính sách của tổ chức.
- Hoặc chạy SQL đối soát ở cùng filter context.

Không xuất dữ liệu chi tiết ra ngoài hệ thống nếu chưa được phép.

## 11. Quy trình kiểm tra KPI từ tổng đến chi tiết

Có thể chuẩn hóa thành quy trình 8 bước để BI và người dùng nghiệp vụ cùng thực hiện:

1. **Chọn KPI:** ghi tên measure, định nghĩa, đơn vị và owner.
2. **Xác nhận grain:** xác định một dòng nguồn đại diện cho điều gì.
3. **Xác nhận phạm vi:** ghi filter, thời gian, timezone và quyền người dùng.
4. **Kiểm tra tổng:** chạy Explore ở cấp tổng và theo nhóm.
5. **Mở drill:** nhấp vào một ô có giá trị cần giải thích.
6. **Đối soát chi tiết:** kiểm tra khóa, số dòng và tổng measure từ các dòng drill.
7. **Đối chiếu nguồn:** chạy SQL hoặc truy vấn kiểm soát cùng điều kiện.
8. **Ghi nhận kết quả:** lưu query, filter, thời điểm, số liệu mong đợi/thực tế và nguyên nhân sai lệch nếu có.

### 11.1. Mẫu ghi nhận kiểm tra

| Trường | Ví dụ |
|---|---|
| KPI | Doanh thu thuần |
| Measure | total_net_sales |
| Explore | order_items |
| Grain nguồn | Một dòng hàng |
| Phạm vi | Store A, toàn bộ thời gian trong bộ dữ liệu |
| Giá trị Explore | 350 triệu VND |
| Số dòng drill | 3 |
| Tổng chi tiết | 350 triệu VND |
| Giá trị SQL nguồn | 350 triệu VND |
| Kết quả | PASS |

Nếu kết quả không khớp, ghi rõ chênh lệch, bước phát hiện, filter đang áp dụng và người phụ trách xử lý. Không tự điều chỉnh số liệu để làm cho tổng khớp.

## 12. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Drill không có field cần kiểm tra | drill_fields chưa được khai báo hoặc thiếu dimension | Bổ sung field phù hợp vào measure drill_fields |
| Drill trả quá nhiều dòng | Thiếu khóa hoặc grain drill quá chi tiết | Thêm primary key và xác định grain cần xem |
| Drill trả ít dòng hơn mong đợi | Filter, join hoặc row limit | Kiểm tra filter context, SQL và giới hạn kết quả |
| Tổng drill không khớp measure | Filter khác nhau, thiếu dòng hoặc measure không cộng được | Kiểm tra cùng filter và loại measure |
| Distinct count nhóm cộng lớn hơn total | Một thực thể xuất hiện ở nhiều nhóm | Đối soát distinct count ở cấp tổng |
| order_total bị cộng lặp | Fanout khi nối order_items | Kiểm tra primary key, relationship và symmetric aggregates |
| Giá trị drill bị trùng | Join tạo nhiều tổ hợp hoặc thiếu khóa join | Kiểm tra join path và khóa nghiệp vụ |
| Drill không giữ đúng Region/Store | Người dùng nhấp sai ô hoặc filter action không truyền đúng | Kiểm tra filter của drill query |
| SQL Looker khác SQL kiểm soát | Khác join, timezone, filter hoặc grain | So sánh từng thành phần của truy vấn |
| Một số field không xem được | Quyền truy cập hoặc field access | Kiểm tra quyền; không tìm cách bỏ qua bảo mật |
| Kết quả tải xuống thiếu dòng | Row limit hoặc giới hạn export | Kiểm tra số dòng và dùng SQL đối soát đầy đủ |
| Tổng tồn kho qua nhiều ngày quá lớn | Cộng snapshot qua thời gian | Chọn snapshot cuối kỳ hoặc logic semi-additive |

## 13. Bài tập thực hành độc lập

Một nhóm BI nhận được phản ánh rằng doanh thu Store A trên dashboard là 350 triệu VND nhưng người dùng chưa biết những dòng hàng nào tạo nên tổng này. Họ cũng muốn xác nhận tổng số đơn và số khách hàng.

### 13.1. Dữ liệu đầu vào

Sử dụng bảng `orders` và `order_items` ở mục 3, với grain:

- orders: một dòng cho mỗi order_id.
- order_items: một dòng cho mỗi order_item_id.

### 13.2. Yêu cầu thực hành

1. Tạo view order_items và khai báo order_item_id là primary key.
2. Tạo measure total_net_sales bằng SUM(net_sales).
3. Tạo measure order_count bằng COUNT_DISTINCT(order_id).
4. Tạo measure customer_count bằng COUNT_DISTINCT(customer_id).
5. Khai báo drill_fields cho từng measure.
6. Tạo Explore hiển thị Sales theo Store.
7. Drill vào Store A và đối soát các dòng L01, L02, L04.
8. Drill vào Store B và đối soát các dòng L03, L05, L06.
9. So sánh tổng Sales, số đơn và distinct customer theo Store với tổng toàn bộ.
10. Mở SQL tab và chạy truy vấn đối soát ở cùng filter context.
11. Thử thêm một join có quan hệ một-nhiều và kiểm tra nguy cơ fanout.
12. Ghi nhận kết quả theo mẫu kiểm tra KPI ở mục 11.

### 13.3. Kết quả tự đối chiếu

- Store A: Sales = 350; Orders = 2; Customers duy nhất = 1.
- Store B: Sales = 200; Orders = 3; Customers duy nhất = 3.
- Toàn bộ: Sales = 550; Orders = 5; Customers duy nhất = 3.
- Drill Store A phải có ba dòng L01, L02, L04; tổng net_sales = 350.
- Drill Store B phải có ba dòng L03, L05, L06; tổng net_sales = 200.
- Tổng distinct customer theo Store là 1 + 3 = 4, nhưng distinct customer toàn bộ chỉ là 3 do C01 xuất hiện ở cả hai Store.
- Tổng order_total từ orders = 550; tổng net_sales từ order_items = 550 trong bộ dữ liệu mẫu.
- Nếu join thô orders với order_items, tổng order_total có thể thành 700 do O100 xuất hiện hai lần.

Bài tập đạt yêu cầu khi người học truy vết được một giá trị tổng đến đúng các khóa dòng, đối soát được chỉ số cộng được và giải thích được chỉ số không cộng được.

## 14. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | order_item_id được khai báo primary key | Duy nhất, không null |
| **AC-02** | total_net_sales trên toàn bộ dữ liệu | 550 |
| **AC-03** | total_net_sales theo Store A | 350 |
| **AC-04** | total_net_sales theo Store B | 200 |
| **AC-05** | Drill total_net_sales của Store A | Có L01, L02, L04 |
| **AC-06** | Tổng net_sales trong drill Store A | 350 |
| **AC-07** | Drill total_net_sales của Store B | Có L03, L05, L06 |
| **AC-08** | Tổng net_sales trong drill Store B | 200 |
| **AC-09** | order_count toàn bộ | 5 |
| **AC-10** | order_count Store A | 2 |
| **AC-11** | order_count Store B | 3 |
| **AC-12** | customer_count toàn bộ | 3 |
| **AC-13** | customer_count Store A | 1 |
| **AC-14** | customer_count Store B | 3 |
| **AC-15** | Cộng distinct customer theo Store | Nhận diện 4 khác total 3 |
| **AC-16** | Drill giữ filter Store | Chỉ trả dòng thuộc Store đã chọn |
| **AC-17** | Drill giữ date/filter khác | Phạm vi khớp truy vấn gốc |
| **AC-18** | drill_fields có primary key dòng hàng | Nhận diện được từng bản ghi |
| **AC-19** | drill_fields không có khóa dòng | Phát hiện nguy cơ khó truy vết |
| **AC-20** | Drill result vượt row limit | Không dùng phần dữ liệu bị cắt làm tổng đầy đủ |
| **AC-21** | Join orders với order_items | Nhận diện O100 bị nhân dòng |
| **AC-22** | Tổng order_total trên join thô | Phát hiện 700 thay vì 550 |
| **AC-23** | Symmetric aggregates được hỗ trợ | Measure cấp đơn được đối soát đúng |
| **AC-24** | SQL tab | FROM, JOIN, WHERE, GROUP BY đúng |
| **AC-25** | SQL nguồn cùng filter | Sales theo Store A = 350, Store B = 200 |
| **AC-26** | average_order_value toàn bộ | 550 / 5 = 110 |
| **AC-27** | Snapshot tồn kho nhiều ngày | Không cộng snapshot qua thời gian |
| **AC-28** | Drill có field nhạy cảm | Tuân thủ quyền và chính sách dữ liệu |
| **AC-29** | Thêm dimension vào Explore | Kiểm tra lại grain và fanout |
| **AC-30** | Ghi nhận kết quả kiểm tra | Có query, filter, expected/actual và PASS/FAIL |
| **AC-31** | Drill customer_count có order_id | Đếm distinct customer_id, không lấy số dòng drill |
| **AC-32** | Thay drill_fields của measure | Nội dung drill đổi nhưng định nghĩa measure không đổi |

Mỗi ca kiểm thử lưu LookML version, Explore, measure, drill fields, filter context, SQL, số dòng drill, tổng kỳ vọng, tổng thực tế và PASS/FAIL.

## 15. Checklist trước khi phát hành và ghi nhớ

### 15.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Metric definition** | Measure có định nghĩa, đơn vị và owner |
| **Source mapping** | Biết view và bảng nguồn của measure |
| **Grain** | Grain của bảng và kết quả được ghi rõ |
| **Primary key** | Duy nhất, không null |
| **Drill fields** | Có khóa định danh và field giải thích cần thiết |
| **Filter context** | Drill giữ đúng filter của ô được chọn |
| **Additive measures** | Tổng chi tiết khớp tổng measure |
| **Non-additive measures** | Distinct count, average, ratio được tính lại đúng |
| **Join path** | Relationship và join condition được kiểm tra |
| **Fanout** | Không nhân bản measure ngoài ý muốn |
| **Symmetric aggregates** | Chỉ dựa vào khi khóa, relationship và dialect hỗ trợ |
| **SQL validation** | SQL Looker khớp truy vấn kiểm soát |
| **Row limit** | Không dùng kết quả drill bị cắt làm tổng đầy đủ |
| **Security** | Drill fields và kết quả tuân thủ quyền truy cập |
| **Audit record** | Có expected, actual, filter, query và PASS/FAIL |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 15.2. Ghi nhớ

Một KPI chỉ đáng tin khi có thể truy vết từ định nghĩa measure trong LookML đến view, bảng nguồn, SQL và những bản ghi chi tiết tạo nên giá trị đó. Trong Looker, `drill_fields` xác định những field người dùng có thể xem khi drill vào measure; nên có khóa dòng, khóa nghiệp vụ, ngữ cảnh và measure cần đối soát.

Khi kiểm tra tổng, hãy phân biệt measure cộng được với distinct count, average, ratio và snapshot. Tổng của các nhóm không phải lúc nào cũng bằng tổng toàn bộ. Join một-nhiều có thể gây fanout; primary key, relationship và symmetric aggregates hỗ trợ xử lý nhưng vẫn phải kiểm tra SQL và đối soát dữ liệu.

**Chỉ xác nhận KPI khi tổng, filter context, grain và đường đi đến dữ liệu chi tiết đều giải thích được và khớp với nguồn.**
