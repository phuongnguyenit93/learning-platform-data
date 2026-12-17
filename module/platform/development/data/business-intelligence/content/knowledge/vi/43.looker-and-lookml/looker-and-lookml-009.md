# Chọn bảng dẫn xuất tạm thời hoặc persistent derived table theo nhu cầu

## 1. Bài toán chọn cách lưu bảng dẫn xuất

Trong Looker, một derived table là kết quả của một truy vấn được dùng như thể nó là một bảng trong cơ sở dữ liệu. Derived table hữu ích khi cần chuẩn hóa phép tổng hợp phức tạp, tạo tập dữ liệu trung gian hoặc tái sử dụng logic cho nhiều dimension, measure và Explore.

Khi định nghĩa derived table trong LookML, có một quyết định quan trọng: để bảng dẫn xuất ở dạng **temporary derived table (bảng dẫn xuất tạm thời, không lưu vật lý)** hay biến nó thành **persistent derived table (PDT, bảng dẫn xuất lưu trữ)**.

- Temporary derived table không được ghi thành bảng trong database. Looker kết hợp SQL của derived table với truy vấn Explore. Khi kết quả không có trong query cache hợp lệ, database phải thực thi truy vấn lại.
- PDT được ghi vào scratch schema của database. Looker quản lý thời điểm tái tạo theo persistence strategy. Khi đã có PDT hợp lệ, các truy vấn Explore có thể đọc bảng đã được dựng thay vì tính lại toàn bộ truy vấn nguồn.

Không có lựa chọn luôn tốt hơn. Temporary derived table phù hợp với logic nhẹ, ít tốn tài nguyên hoặc cần dữ liệu cập nhật theo từng truy vấn. PDT phù hợp với phép tính nặng, được tái sử dụng thường xuyên và có thể chấp nhận một chính sách độ trễ dữ liệu được xác định rõ.

Bài này hướng dẫn chọn giữa hai loại theo tần suất sử dụng, thời gian chạy, độ mới dữ liệu, chi phí database và khả năng vận hành. Bài cũng phân biệt cách viết native derived table với SQL-based derived table, giải thích persist_for, datagroup_trigger, sql_trigger_value, incremental PDT và quy trình kiểm tra trước khi triển khai.

Đây là bài thuộc chương **Looker và LookML** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt temporary derived table và persistent derived table.
2. Giải thích mối quan hệ giữa derived table, native derived table và SQL-based derived table.
3. Chọn cách lưu dựa trên chi phí truy vấn, tần suất sử dụng và yêu cầu freshness.
4. Viết LookML cho derived table tạm thời và PDT.
5. Chọn persistence strategy phù hợp: persist_for, datagroup_trigger, sql_trigger_value hoặc interval_trigger.
6. Hiểu yêu cầu scratch schema, quyền ghi và hỗ trợ dialect.
7. Phân biệt PDT với query cache.
8. Nhận biết khi nào incremental PDT hữu ích và các giới hạn cần kiểm tra.
9. Lập kế hoạch thử nghiệm, theo dõi build và xử lý lỗi trước khi phát hành.

## 2. Derived table trong Looker là gì?

Derived table là một truy vấn mà kết quả của nó được dùng như một bảng trong mô hình Looker. Trong LookML, derived table được khai báo bên trong một view bằng tham số derived_table.

Ví dụ, bảng orders gốc có nhiều dòng theo đơn hàng. Nhóm BI muốn tạo một view có tổng doanh thu theo khách hàng:

```sql
SELECT
    customer_id,
    SUM(net_amount) AS customer_sales
FROM analytics.orders
GROUP BY
    customer_id
```

Kết quả có một dòng cho mỗi khách hàng. Looker có thể dùng kết quả này như một bảng, sau đó định nghĩa dimension và measure trên các cột của nó.

### 2.1. Native derived table và SQL-based derived table

Có hai cách mô tả truy vấn:

| Loại | Cách định nghĩa | Khi phù hợp |
|---|---|---|
| Native derived table | Dùng LookML trong explore_source | Muốn tái sử dụng dimension/measure đã được mô hình hóa và giữ logic trong LookML |
| SQL-based derived table | Dùng SQL trong tham số sql | Cần SQL tùy chỉnh, CTE, window function hoặc logic đặc thù của database |

Hai cách này mô tả **cách tạo truy vấn**. Temporary và persistent mô tả **cách lưu kết quả truy vấn**. Một native derived table có thể là temporary hoặc PDT; SQL-based derived table cũng vậy, miễn là dialect và cách định nghĩa hỗ trợ.

Ví dụ native derived table:

```lookml
view: customer_summary {
  derived_table: {
    explore_source: orders {
      column: customer_id {
        field: orders.customer_id
      }
      column: customer_sales {
        field: orders.total_sales
      }
    }
  }

  dimension: customer_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  measure: customer_sales_total {
    type: sum
    sql: ${TABLE}.customer_sales ;;
  }
}
```

Ví dụ SQL-based derived table:

```lookml
view: customer_summary {
  derived_table: {
    sql:
      SELECT
        customer_id,
        SUM(net_amount) AS customer_sales
      FROM analytics.orders
      GROUP BY customer_id ;;
  }

  dimension: customer_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  measure: customer_sales_total {
    type: sum
    sql: ${TABLE}.customer_sales ;;
  }
}
```

Các ví dụ giả định Explore orders có measure total_sales và database có bảng analytics.orders với cột customer_id, net_amount. Cần điều chỉnh tên trường, kiểu dữ liệu và dialect theo dự án thật.

## 3. Temporary derived table hoạt động thế nào?

Một derived table là temporary khi derived_table không có persistence strategy. Looker không ghi kết quả thành một bảng vật lý trong database.

Ví dụ:

```lookml
view: daily_sales_summary {
  derived_table: {
    sql:
      SELECT
        order_date,
        region_id,
        SUM(net_amount) AS daily_sales
      FROM analytics.orders
      GROUP BY
        order_date,
        region_id ;;
  }

  dimension_group: order_date {
    type: time
    timeframes: [date, week, month, year]
    sql: ${TABLE}.order_date ;;
  }

  dimension: region_id {
    type: number
    sql: ${TABLE}.region_id ;;
  }

  measure: daily_sales {
    type: sum
    sql: ${TABLE}.daily_sales ;;
    value_format_name: decimal_0
  }
}
```

Không có persist_for, datagroup_trigger, sql_trigger_value hoặc persistence strategy khác, nên đây là temporary derived table.

### 3.1. Khi người dùng chạy Explore

Về mặt logic:

1. Người dùng chọn dimension, measure và filter trong Explore.
2. Looker tạo SQL cho truy vấn Explore.
3. SQL của derived table được kết hợp vào truy vấn theo cách phù hợp với dialect, cùng với các trường và điều kiện người dùng chọn.
4. Database thực thi truy vấn nếu Looker không thể dùng kết quả query cache hợp lệ.
5. Looker trả kết quả cho Explore.

Temporary derived table không có nghĩa Looker luôn tạo một bảng tạm vật lý. Kết quả truy vấn có thể được nhúng như subquery hoặc CTE tùy dialect và cách Looker dựng SQL.

### 3.2. Ưu điểm và giới hạn

**Ưu điểm**

- Không cần scratch schema ghi được để lưu kết quả derived table.
- Không cần cấu hình PDT regenerator hoặc persistence trigger.
- Logic được chạy trên dữ liệu nguồn khi truy vấn được thực thi, nên không có bảng dẫn xuất vật lý cũ cần chờ rebuild.
- Phù hợp với phép tính nhỏ, ít tốn tài nguyên hoặc chỉ được dùng trong một số truy vấn.

**Giới hạn**

- Khi query cache không còn hợp lệ, database phải thực thi lại phần SQL của derived table.
- Truy vấn phức tạp có thể làm Explore chậm.
- Nhiều người dùng cùng chạy các truy vấn có derived table nặng có thể tạo tải lớn lên database.
- Không có bảng vật lý đã chuẩn bị sẵn để tái sử dụng giữa các truy vấn.

Temporary derived table vẫn có thể hưởng lợi từ query caching. Query cache và PDT là hai cơ chế riêng: cache lưu kết quả truy vấn theo chính sách cache; PDT lưu một bảng dẫn xuất trong database.

## 4. Persistent derived table (PDT) hoạt động thế nào?

PDT là derived table được Looker ghi vào một scratch schema trên database và tái tạo theo persistence strategy.

Khi người dùng chạy Explore, Looker có thể truy vấn bảng PDT đã được dựng sẵn. Điều này giúp tránh phải thực hiện lại một phép tổng hợp nặng trong từng truy vấn Explore.

### 4.1. Yêu cầu để dùng PDT

Trước khi viết LookML, cần xác minh:

- Database dialect hỗ trợ loại PDT dự định sử dụng.
- Looker connection đã bật **Enable PDTs**.
- Database có scratch schema dành cho PDT.
- Tài khoản database mà Looker sử dụng có quyền tạo, ghi, thay thế và xóa các bảng cần thiết trong scratch schema.
- Scratch schema được cấu hình đúng trong Looker connection.
- Môi trường production và QA có scratch schema riêng nếu dùng nhiều Looker instance.

Không dùng một schema dữ liệu nghiệp vụ đang được quản trị bởi quy trình khác làm scratch schema nếu chưa thống nhất với DBA. PDT có vòng đời do Looker quản lý và có thể được tạo lại hoặc xóa theo persistence strategy.

### 4.2. Luồng hoạt động

```mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["SQL / LookML derived table"]
    B --> C{"Persistence strategy?"}
    C -->|"Không có"| D["Temporary: truy vấn được nhúng vào Explore"]
    C -->|"Có"| E["Looker build PDT"]
    E --> F["Scratch schema"]
    F --> G["Explore truy vấn PDT"]
    H["Trigger / hết hạn"] --> I["Đánh dấu cần rebuild"]
    I --> E
```

Với trigger-based PDT, Looker thường tạo bản mới trước rồi chuyển truy vấn sang bản mới khi build hoàn tất; trong thời gian build, bản hiện có có thể tiếp tục phục vụ truy vấn nếu còn hợp lệ. Cách triển khai cụ thể phụ thuộc persistence strategy và trạng thái build.

## 5. Bốn persistence strategy thường dùng

Looker hỗ trợ các chiến lược do Looker quản lý như datagroup_trigger, sql_trigger_value, interval_trigger, persist_for; một số dialect còn hỗ trợ materialized view do database quản lý.

| Strategy | Khi nào tái tạo | Khi phù hợp |
|---|---|---|
| datagroup_trigger | Khi datagroup được kích hoạt | Có tín hiệu ETL/ELT hoặc cache policy dùng chung |
| sql_trigger_value | Khi giá trị truy vấn SQL trigger thay đổi | Có thể kiểm tra watermark hoặc batch ID bằng một câu SQL |
| interval_trigger | Theo khoảng thời gian định kỳ | Không có tín hiệu ETL cụ thể, chấp nhận chu kỳ cố định |
| persist_for | Khi bảng vượt quá tuổi tối đa được khai báo và có truy vấn cần dùng | Dữ liệu ít thay đổi, muốn đặt tuổi tối đa đơn giản |

Chọn một chiến lược phù hợp cho từng PDT. Không khai báo nhiều persistence trigger khác nhau trong cùng một derived_table.

### 5.1. persist_for

persist_for đặt thời gian tối đa mà một PDT được dùng trước khi hết hạn:

```lookml
view: customer_summary_pdt {
  derived_table: {
    persist_for: "6 hours"
    sql:
      SELECT
        customer_id,
        SUM(net_amount) AS customer_sales
      FROM analytics.orders
      GROUP BY customer_id ;;
  }

  dimension: customer_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  measure: customer_sales {
    type: sum
    sql: ${TABLE}.customer_sales ;;
  }
}
```

PDT dùng persist_for thường được build khi có truy vấn đầu tiên cần nó. Nếu bảng vẫn trong thời hạn, Looker có thể tiếp tục sử dụng bảng hiện có. Sau khi hết hạn, bảng được đánh dấu hết hạn; truy vấn tiếp theo có thể phải chờ rebuild trước khi nhận kết quả.

Do đó, persist_for: "6 hours" không có nghĩa Looker chắc chắn build đúng mỗi 6 giờ vào một thời điểm cố định. Nó đặt tuổi tối đa của bảng và việc rebuild gắn với nhu cầu truy vấn. PDT dùng persist_for không được hỗ trợ incremental build.

### 5.2. datagroup_trigger

Datagroup phù hợp khi quy trình ETL/ELT có một tín hiệu xác nhận dữ liệu đã nạp xong. Ví dụ, bảng kiểm soát ETL lưu loaded_at hoặc batch_id:

```lookml
datagroup: sales_etl {
  sql_trigger:
    SELECT MAX(batch_id)
    FROM analytics.etl_control ;;
  max_cache_age: "24 hours"
}
```

PDT tham chiếu datagroup:

```lookml
view: customer_sales_pdt {
  derived_table: {
    datagroup_trigger: sales_etl
    sql:
      SELECT
        customer_id,
        SUM(net_amount) AS customer_sales
      FROM analytics.orders
      GROUP BY customer_id ;;
  }

  dimension: customer_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  measure: customer_sales {
    type: sum
    sql: ${TABLE}.customer_sales ;;
  }
}
```

Khi giá trị trigger thay đổi, datagroup được kích hoạt và PDT được đưa vào quy trình rebuild. max_cache_age là chính sách cache của datagroup; không nhầm nó với thời gian lưu trữ vật lý của PDT.

Ưu tiên datagroup khi nhiều Explore hoặc PDT cần đồng bộ với cùng một quy trình nạp dữ liệu. Điều này giúp định nghĩa một tín hiệu freshness nhất quán.

### 5.3. sql_trigger_value

sql_trigger_value kích hoạt rebuild khi kết quả câu SQL thay đổi:

```lookml
view: customer_sales_pdt {
  derived_table: {
    sql_trigger_value:
      SELECT MAX(batch_id)
      FROM analytics.etl_control ;;
    sql:
      SELECT
        customer_id,
        SUM(net_amount) AS customer_sales
      FROM analytics.orders
      GROUP BY customer_id ;;
  }
}
```

Truy vấn trigger nên trả về đúng một hàng và một cột. Looker so sánh giá trị mới với giá trị lần trước; khi thay đổi, PDT được tái tạo. Mặc định Looker kiểm tra định kỳ theo lịch bảo trì PDT, thường là mỗi vài phút, nhưng lịch có thể được quản trị viên cấu hình.

Không dùng truy vấn trigger trả về một tập dữ liệu lớn. Hãy dùng batch ID, watermark hoặc một giá trị điều khiển ổn định và rẻ để kiểm tra.

### 5.4. interval_trigger

interval_trigger phù hợp khi muốn tái tạo theo khoảng thời gian, không cần đọc bảng điều khiển ETL:

```lookml
view: daily_sales_pdt {
  derived_table: {
    interval_trigger: "6 hours"
    sql:
      SELECT
        order_date,
        SUM(net_amount) AS daily_sales
      FROM analytics.orders
      GROUP BY order_date ;;
  }
}
```

Dùng interval khi chu kỳ cố định phù hợp với SLA dữ liệu. Nếu dữ liệu chỉ sẵn sàng sau khi pipeline hoàn tất, trigger theo datagroup thường phản ánh trạng thái dữ liệu chính xác hơn một lịch thời gian đơn thuần.

## 6. Bảng dẫn xuất tạm thời và PDT khác nhau thế nào?

| Tiêu chí | Temporary derived table | PDT |
|---|---|---|
| Lưu vật lý trong database | Không | Có, trong scratch schema |
| Cách thực thi | SQL derived table được kết hợp vào truy vấn Explore | Looker build bảng, Explore đọc bảng đã dựng |
| Tốc độ truy vấn lặp | Có thể phải tính lại nếu query cache không dùng được | Thường nhanh hơn khi bảng đã build và được tối ưu |
| Freshness | Nếu query cache không được dùng, truy vấn thực thi trên dữ liệu nguồn tại thời điểm chạy theo semantics của database; cache vẫn có chính sách riêng | Phụ thuộc trigger hoặc tuổi bảng; có thể có độ trễ |
| Tải database | Tăng theo số truy vấn cần chạy derived SQL | Chuyển một phần tải sang giai đoạn build và lưu bảng |
| Chi phí lưu trữ | Không lưu bảng dẫn xuất | Cần dung lượng scratch schema |
| Vận hành | Đơn giản hơn | Cần quyền ghi, trigger, theo dõi build và xử lý lỗi |
| Khả năng incremental | Không áp dụng | Có thể, nếu dialect và persistence strategy hỗ trợ |

Không nên chọn PDT chỉ vì truy vấn có nhiều dòng. Cần đo thời gian, tần suất truy vấn, số người dùng đồng thời, độ mới dữ liệu và chi phí build. Một PDT quá lớn hoặc rebuild quá thường xuyên có thể tạo tải nặng hơn temporary derived table.

## 7. Query cache không phải PDT

Hai khái niệm này thường bị nhầm:

- **Query cache** lưu kết quả của một truy vấn để có thể trả lại khi truy vấn tương tự được chạy trong điều kiện cache còn hợp lệ.
- **PDT** lưu kết quả của một derived table thành bảng vật lý trong scratch schema để nhiều truy vấn Explore có thể sử dụng.

Temporary derived table vẫn có thể được hưởng lợi từ query cache. Ngược lại, một PDT có sẵn không đồng nghĩa mọi truy vấn Explore đều có kết quả trong query cache; Looker vẫn có thể phải truy vấn PDT để tổng hợp theo filter và dimension người dùng chọn.

Ví dụ:

1. Một truy vấn Explore theo Region chạy lần đầu và tạo kết quả cache.
2. Người dùng chạy lại đúng truy vấn khi cache còn hợp lệ: Looker có thể trả kết quả cache.
3. Người dùng đổi filter hoặc cache hết hạn: Looker cần chạy truy vấn mới.
4. Nếu derived table là temporary, SQL derived table được thực thi lại trong truy vấn mới.
5. Nếu derived table là PDT, truy vấn mới có thể đọc bảng PDT đã được build.

PDT giảm chi phí tính lại phần derived table; query cache giảm chi phí chạy lại một truy vấn đã có kết quả phù hợp. Hai cơ chế có thể cùng tồn tại.

## 8. Khi nào nên chọn temporary derived table?

Temporary derived table thường phù hợp khi:

- Truy vấn nhẹ và thời gian thực thi chấp nhận được.
- Derived table chỉ được dùng bởi một vài Explore hoặc ít người dùng.
- Dữ liệu cần gần thời gian thực và không chấp nhận độ trễ do lịch rebuild.
- Không có scratch schema hoặc database connection không hỗ trợ PDT.
- Logic đang thử nghiệm, cần chỉnh sửa thường xuyên.
- Chi phí lưu trữ và vận hành PDT lớn hơn lợi ích truy vấn.

Ví dụ, một derived table tổng hợp số đơn theo ngày trên một bảng nhỏ, chỉ dùng trong một Explore nội bộ và truy vấn hoàn tất nhanh có thể không cần PDT.

Không nên giữ temporary chỉ vì dễ viết. Nếu derived SQL nặng, chạy lặp nhiều lần và gây tải cho database, hãy đo khả năng chuyển sang PDT.

## 9. Khi nào nên chọn PDT?

PDT thường phù hợp khi:

- Derived query tốn nhiều thời gian hoặc tài nguyên.
- Nhiều Explore hoặc nhiều người dùng tái sử dụng cùng kết quả trung gian.
- Dữ liệu có thể cập nhật theo chu kỳ hoặc trigger xác định.
- Có thể chấp nhận freshness SLA rõ ràng.
- Database hỗ trợ PDT và scratch schema được cấu hình đúng.
- Có kế hoạch theo dõi build, dung lượng và lỗi.

Ví dụ, một bảng customer lifetime value cần join nhiều fact, tính nhiều chỉ số và được sử dụng bởi nhiều dashboard có thể là ứng viên PDT.

Trước khi chuyển, đo thời gian build toàn bộ PDT, thời gian truy vấn Explore khi dùng temporary, thời gian truy vấn sau khi PDT đã build, tần suất rebuild, dung lượng bảng, tải database trong thời gian build và độ trễ giữa lúc dữ liệu nguồn sẵn sàng với lúc PDT mới được sử dụng.

## 10. Ma trận quyết định

| Điều kiện thực tế | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Truy vấn nhanh, ít người dùng, cần dữ liệu mới nhất | Temporary | Tránh build và lưu bảng không cần thiết |
| Truy vấn nặng, được gọi thường xuyên | PDT | Tính trước phần truy vấn tốn kém |
| Nhiều dashboard dùng chung một kết quả tổng hợp | PDT | Tái sử dụng bảng đã materialize |
| Dữ liệu chỉ sẵn sàng sau ETL hoàn tất | PDT + datagroup_trigger | Đồng bộ với tín hiệu ETL |
| Dữ liệu ít thay đổi, có thể chấp nhận tuổi dữ liệu tối đa | PDT + persist_for | Cấu hình đơn giản theo thời gian |
| Có batch ID hoặc watermark đáng tin cậy | PDT + sql_trigger_value | Rebuild khi giá trị kiểm soát thay đổi |
| Chỉ cần cập nhật theo chu kỳ cố định | PDT + interval_trigger | Không cần truy vấn kiểm tra trạng thái nguồn |
| Database không hỗ trợ ghi PDT | Temporary | Không thể dùng scratch schema theo cấu hình hiện tại |
| Bảng rất lớn nhưng chỉ phát sinh dữ liệu mới theo thời gian | Xem xét incremental PDT | Tránh rebuild toàn bộ nếu dialect hỗ trợ |

Đây là ma trận định hướng. Quyết định cuối cần dựa trên benchmark, SLA dữ liệu, năng lực database và khả năng vận hành của nhóm.

## 11. Incremental PDT cho bảng lớn

Mặc định khi PDT cần rebuild, Looker thường dựng lại toàn bộ bảng. Với một số database dialect hỗ trợ, có thể cấu hình incremental PDT để thêm dữ liệu mới theo từng khoảng thời gian thay vì tạo lại toàn bộ bảng.

Ví dụ:

```lookml
view: daily_order_pdt {
  derived_table: {
    datagroup_trigger: orders_etl
    increment_key: "created_date"
    increment_offset: 3
    sql:
      SELECT
        order_id,
        customer_id,
        created_date,
        net_amount
      FROM analytics.orders
      WHERE {% incrementcondition %} created_date {% endincrementcondition %} ;;
  }

  dimension_group: created {
    type: time
    timeframes: [raw, date, week, month, year]
    sql: ${TABLE}.created_date ;;
  }
}
```

Ví dụ này minh họa ý tưởng incremental SQL-based PDT. Cú pháp và vị trí của incrementcondition phải được kiểm tra theo dialect và tài liệu tham số tương ứng trước khi triển khai.

Với SQL-based incremental PDT, derived table phải dùng tham số sql; các cách định nghĩa bằng sql_create hoặc create_process không hỗ trợ incremental build. increment_key phải tham chiếu một time-based LookML dimension phù hợp và cần có tính tăng theo thời gian của dữ liệu mới. Không dùng ngày sinh hoặc một mốc thời gian không phản ánh thứ tự nạp dữ liệu làm increment key.

- increment_key xác định dimension thời gian dùng làm đơn vị nạp thêm, ví dụ ngày tạo đơn.
- increment_offset cho phép rebuild lại một số khoảng thời gian trước đó để xử lý dữ liệu đến trễ.
- Lần build đầu vẫn phải tạo toàn bộ bảng.
- Các lần sau có thể chỉ xử lý increment mới và phần offset được cấu hình.

Incremental PDT chỉ được hỗ trợ với persistence strategy dạng trigger như datagroup_trigger, sql_trigger_value hoặc interval_trigger; không hỗ trợ với persist_for. Database dialect phải hỗ trợ incremental PDT. Cột thời gian dùng làm increment key nên được tối ưu bằng partition, index hoặc cơ chế tương ứng.

Nếu nguồn có thể cập nhật giao dịch cũ, chọn increment_offset dựa trên độ trễ thực tế. Offset quá nhỏ có thể bỏ sót dữ liệu đến trễ; offset quá lớn làm tăng thời gian build.

Một lưu ý quan trọng: SQL window functions không được hỗ trợ trực tiếp trong incremental PDT theo cách thông thường vì mỗi increment chỉ xử lý một phần thời gian. Nếu cần window function, hãy tạo incremental PDT làm bảng cơ sở rồi dùng một derived table/PDT khác để tính window trên tập dữ liệu đầy đủ.

## 12. Tối ưu PDT sau khi chọn persistence

PDT không tự động nhanh chỉ vì đã được materialize. Cần xem xét:

- **Indexes:** thêm index trên các khóa join hoặc filter nếu dialect hỗ trợ và workload có lợi.
- **Distribution/partitioning:** chọn chiến lược phân phối hoặc phân vùng theo đặc tính truy vấn.
- **Giảm cột:** chỉ giữ trường cần dùng để tránh lưu và đọc dữ liệu không cần thiết.
- **Giảm grain:** tổng hợp tới mức chi tiết đủ cho Explore; không giữ order-line nếu người dùng chỉ cần customer-day.
- **Dependency:** tránh chuỗi PDT phụ thuộc quá dài nếu không cần thiết.
- **Build frequency:** không trigger rebuild thường xuyên hơn mức dữ liệu thực sự thay đổi.
- **Build cost:** đo thời gian và tài nguyên của câu SQL tạo PDT.

Các tham số tối ưu như indexes, distribution_style hoặc partition_keys phụ thuộc dialect. Không sao chép cấu hình của một database sang database khác mà không kiểm tra hỗ trợ.

## 13. Quản lý freshness và build lifecycle

Một PDT cần trả lời được ba câu hỏi:

1. Dữ liệu nguồn được xem là sẵn sàng khi nào?
2. Trigger nào làm PDT cần rebuild?
3. Người dùng có thể tiếp tục dùng bảng cũ trong khi bảng mới đang build hay phải chờ?

### 13.1. Gắn trigger với pipeline dữ liệu

Nếu ETL/ELT chạy mỗi giờ, datagroup có thể dùng watermark hoặc batch ID để nhận biết lần nạp thành công. Không nên chỉ trigger theo thời gian nếu pipeline có thể trễ hoặc thất bại.

### 13.2. Xác định SLA freshness

| Loại báo cáo | Freshness mong muốn | Chiến lược gợi ý |
|---|---|---|
| Dashboard vận hành gần thời gian thực | Vài phút | Temporary hoặc nguồn tối ưu; PDT chỉ khi trigger đáp ứng SLA |
| Báo cáo bán hàng theo giờ | Trong 1 giờ sau ETL | Datagroup trigger |
| Báo cáo quản trị ngày | Sau batch hằng đêm | Datagroup hoặc interval |
| Báo cáo phân tích ít thay đổi | Tối đa 24 giờ | Persist for |

Không hứa freshness tốt hơn tốc độ cập nhật của nguồn. Nếu dữ liệu nguồn chỉ nạp mỗi đêm, PDT rebuild mỗi 5 phút cũng không làm dữ liệu mới hơn.

### 13.3. Theo dõi build

Trong Looker, quản trị viên có thể theo dõi trạng thái PDT, thời gian build, lỗi và thông tin liên quan trong khu vực quản trị Persistent Derived Tables/PDT event logs, tùy phiên bản và quyền được cấp.

Khi build lỗi:

- Kiểm tra SQL tạo bảng và quyền database.
- Kiểm tra scratch schema, dung lượng và kết nối.
- Kiểm tra trigger có trả về giá trị hợp lệ.
- Kiểm tra dependency PDT nếu bảng phụ thuộc bảng khác.
- Kiểm tra dialect có hỗ trợ tính năng đang dùng.
- Không xóa bảng scratch thủ công nếu chưa hiểu vòng đời quản lý của Looker.

## 14. Quy trình chọn và triển khai

### Bước 1: Đo workload hiện tại

Ghi thời gian chạy derived query, số lần được gọi, số người dùng đồng thời, dung lượng nguồn và tải database.

### Bước 2: Xác định freshness

Thống nhất với nghiệp vụ dữ liệu cần mới tới mức nào và có thể chấp nhận trễ bao lâu.

### Bước 3: Thử temporary trước nếu chưa có bằng chứng cần PDT

Viết derived table không có persistence strategy. Chạy các truy vấn Explore đại diện và đo hiệu năng.

### Bước 4: Thử PDT trong môi trường phù hợp

Xác nhận dialect, Enable PDTs, scratch schema và quyền ghi. Chọn một trigger rõ ràng và đo thời gian build.

### Bước 5: Đối chiếu kết quả

So sánh số dòng, khóa chính, tổng và số đếm, null và duplicate, kết quả theo filter quan trọng và thời điểm dữ liệu mới nhất.

### Bước 6: Đo hiệu năng sau build

Chạy cùng truy vấn Explore trước/sau, cùng filter và cùng điều kiện cache. Tách thời gian build khỏi thời gian truy vấn đọc PDT.

### Bước 7: Theo dõi trong vận hành

Ghi nhận freshness, build failures, build duration, storage growth và query latency. Đặt ngưỡng cảnh báo phù hợp với SLA.

## 15. Ví dụ thực hành: tổng doanh thu theo khách hàng

**Tình huống giả định riêng:** nhóm BI có bảng analytics.orders với grain một dòng cho mỗi đơn hàng. Bảng có order_id, customer_id, created_date, net_amount và batch_id. Một Explore cần customer lifetime sales. Hiện tại truy vấn tổng hợp mất 18 giây và được dùng bởi nhiều dashboard mỗi ngày. Pipeline nạp dữ liệu hoàn tất vào 02:00 hằng ngày và ghi batch ID mới vào bảng analytics.etl_control.

### 15.1. Dữ liệu mẫu

| order_id | customer_id | net_amount |
|---|---|---:|
| O-001 | C01 | 100 |
| O-002 | C01 | 150 |
| O-003 | C02 | 200 |
| O-004 | C03 | 50 |
| O-005 | C02 | 100 |

Kết quả mong đợi:

| customer_id | customer_sales |
|---|---:|
| C01 | 250 |
| C02 | 300 |
| C03 | 50 |
| **Tổng** | **600** |

### 15.2. Nhiệm vụ

1. Viết SQL-based temporary derived table để tổng hợp doanh thu theo customer.
2. Xác định vì sao query cache không tương đương với PDT.
3. Chuyển derived table thành PDT dùng datagroup_trigger.
4. Viết datagroup dựa trên batch ID trong bảng ETL control.
5. Nêu các quyền và cấu hình database cần có trước khi build PDT.
6. So sánh thời gian Explore trước/sau khi PDT được build.
7. Xác định thời điểm PDT cần rebuild khi batch ID thay đổi.
8. Nếu bảng tăng lên hàng trăm triệu đơn hàng, nêu điều kiện cần kiểm tra trước khi dùng incremental PDT.
9. Đề xuất cách xử lý late-arriving data.
10. Lập bảng kiểm tra số dòng, customer total và freshness trước khi phát hành.

### 15.3. Gợi ý tự đối chiếu

- Temporary derived table không ghi kết quả thành bảng vật lý.
- PDT ghi kết quả vào scratch schema và có trigger quản lý rebuild.
- Query cache lưu kết quả truy vấn; PDT lưu bảng dẫn xuất để truy vấn khác có thể tái sử dụng.
- Batch ID đổi sau khi ETL hoàn tất sẽ kích hoạt datagroup và đưa PDT vào quy trình rebuild.
- Kết quả customer total phải là C01 = 250, C02 = 300, C03 = 50; tổng = 600.
- Incremental PDT cần dialect hỗ trợ, trigger-based persistence, cột thời gian tăng phù hợp và chiến lược offset cho dữ liệu đến trễ.

## 16. Lỗi thường gặp khi chọn derived table

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng PDT cho truy vấn rất nhẹ | Tăng vận hành và lưu trữ không cần thiết | Benchmark temporary trước |
| Giữ temporary cho truy vấn nặng được gọi liên tục | Database tính lại nhiều lần | Đánh giá PDT |
| Nhầm query cache với PDT | Kỳ vọng cache tạo bảng dùng chung | Phân biệt cache result và bảng vật lý |
| Dùng persist_for như lịch build cố định | Truy vấn đầu tiên sau hết hạn có thể phải chờ build | Chọn trigger phù hợp với SLA |
| Dùng trigger theo thời gian khi ETL hay trễ | PDT có thể rebuild trước khi dữ liệu sẵn sàng | Gắn datagroup với tín hiệu ETL |
| Thiếu quyền ghi scratch schema | PDT build thất bại | Làm việc với DBA để cấu hình quyền |
| Dùng cùng scratch schema cho nhiều instance | Có thể xung đột quản lý PDT | Tách schema theo instance |
| Tạo PDT quá lớn không có tối ưu | Build lâu và truy vấn vẫn chậm | Chọn grain, index, partition và distribution phù hợp |
| Dùng incremental PDT với persist_for | Cấu hình không được hỗ trợ | Dùng trigger-based strategy nếu dialect hỗ trợ |
| Offset quá nhỏ khi dữ liệu đến trễ | Bỏ sót cập nhật của kỳ cũ | Đo độ trễ và đặt increment_offset phù hợp |
| Dùng window function trực tiếp trong incremental PDT | Kết quả có thể thiếu hoặc sai qua ranh giới increment | Tách base incremental PDT và derived table tính window |

## 17. Checklist trước khi phát hành

- [ ] Đã xác định grain và mục tiêu của derived table.
- [ ] Đã xác định đây là native hay SQL-based derived table.
- [ ] Đã đo thời gian truy vấn temporary trong workload đại diện.
- [ ] Đã thống kê tần suất gọi và số người dùng đồng thời.
- [ ] Đã xác định freshness SLA với nghiệp vụ.
- [ ] Đã chọn temporary hoặc PDT theo bằng chứng.
- [ ] Nếu dùng PDT, dialect hỗ trợ và connection đã bật Enable PDTs.
- [ ] Scratch schema tồn tại và Looker database user có quyền cần thiết.
- [ ] Scratch schema được tách giữa các Looker instance nếu cần.
- [ ] Persistence strategy được chọn rõ ràng.
- [ ] Trigger phản ánh thời điểm dữ liệu nguồn sẵn sàng.
- [ ] Không khai báo nhiều persistence strategy xung đột trong cùng derived table.
- [ ] Đã kiểm tra SQL build và dependency.
- [ ] Đã đối chiếu số dòng, khóa, tổng và null với nguồn.
- [ ] Đã đo thời gian build và thời gian Explore đọc kết quả.
- [ ] Nếu incremental, dialect và trigger được hỗ trợ; increment key và offset phù hợp.
- [ ] Đã theo dõi build failure, freshness và storage sau triển khai.

## 18. Tài liệu tham khảo

- Google Cloud Looker: [Derived tables in Looker](https://docs.cloud.google.com/looker/docs/derived-tables)
- Google Cloud Looker: [Incremental PDTs](https://docs.cloud.google.com/looker/docs/incremental-pdts)
- Google Cloud Looker: [persist_for for derived tables](https://docs.cloud.google.com/looker/docs/reference/param-view-persist-for-for-derived-table)
- Google Cloud Looker: [datagroup_trigger](https://docs.cloud.google.com/looker/docs/reference/param-view-datagroup-trigger)
- Google Cloud Looker: [sql_trigger_value](https://docs.cloud.google.com/looker/docs/reference/param-view-sql-trigger-value)
- Google Cloud Looker: [increment_key](https://docs.cloud.google.com/looker/docs/reference/param-view-increment-key)
- Google Cloud Looker: [increment_offset](https://docs.cloud.google.com/looker/docs/reference/param-view-increment-offset)

**Kết luận:** Chọn temporary derived table khi truy vấn nhẹ, ít được gọi hoặc cần freshness cao mà không cần lưu kết quả vật lý. Chọn PDT khi phép tính nặng, được tái sử dụng thường xuyên và có thể quản lý freshness bằng trigger rõ ràng. Trước khi dùng PDT, phải xác nhận dialect, scratch schema, quyền ghi và chi phí build. Đo cả thời gian build lẫn thời gian Explore, đối chiếu kết quả với nguồn và theo dõi freshness sau triển khai.
