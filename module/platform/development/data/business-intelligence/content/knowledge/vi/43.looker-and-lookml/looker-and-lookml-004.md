# Khai báo dimension và dimension_group cho trường thời gian

Looker dùng LookML để mô tả dữ liệu mà người dùng có thể khám phá trong Explore. Trong một view, **dimension** biểu diễn thuộc tính dùng để lọc, nhóm hoặc xem chi tiết; **dimension_group** gom các trường thời gian có chung một cột nguồn và tạo ra nhiều cách xem thời gian như ngày, tuần, tháng, quý, năm hoặc timestamp gốc.

Khai báo thời gian đúng giúp người dùng chọn cùng một mốc nghiệp vụ theo nhiều mức chi tiết mà không phải tạo hàng loạt field rời rạc. Ví dụ, một cột created_at có thể sinh ra created_date, created_week, created_month và created_year. Tuy nhiên, một đơn hàng thường có nhiều mốc thời gian khác nhau: ngày tạo, ngày thanh toán, ngày giao hàng. Mỗi mốc cần được khai báo riêng để người dùng không nhầm ý nghĩa của chúng.

Bài học thuộc chương **Looker và LookML** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn khai báo dimension, dimension_group kiểu time, chọn timeframes, đặt tên field, xử lý múi giờ và kiểm tra kết quả trong Explore.

Sau khi hoàn thành, người học có thể:

1. Phân biệt dimension thông thường với dimension_group thời gian.
2. Khai báo dimension cho mã, trạng thái, số tiền và trường ngày.
3. Tạo dimension_group với type time và các timeframe phù hợp.
4. Sử dụng các field được sinh ra như date, week, month, quarter, year và raw.
5. Khai báo riêng thời gian tạo, thanh toán và giao hàng.
6. Giải thích ảnh hưởng của timezone, week start và lịch tài chính.
7. Xử lý NULL, timestamp và date-only theo đúng ý nghĩa nghiệp vụ.
8. Kiểm tra LookML và đối chiếu kết quả ngày/tháng trong Explore.

## 1. Dimension và dimension_group khác nhau thế nào?

### 1.1. Dimension là thuộc tính của một bản ghi

Dimension là field mô tả một thực thể hoặc giao dịch. Ví dụ trong bảng Orders:

- Order ID: mã đơn hàng.
- Status: trạng thái đơn.
- Customer ID: mã khách hàng.
- Region: khu vực.
- Order Amount: số tiền của đơn.
- Order Date: ngày đặt đơn.

Một dimension thường ánh xạ tới một biểu thức SQL. Ví dụ:

~~~lookml
dimension: status {
  type: string
  sql: ${TABLE}.status ;;
}
~~~

Looker dùng field này trong bộ lọc, nhóm dữ liệu và hiển thị kết quả. type mô tả cách Looker hiểu giá trị, chẳng hạn string, number, yesno hoặc date.

### 1.2. Dimension_group gom nhiều cách xem của một mốc thời gian

Dimension_group là một nhóm field có liên hệ với nhau, thường dùng cho thời gian hoặc khoảng thời lượng. Với type: time, Looker tạo các timeframe từ cùng một biểu thức SQL.

Ví dụ:

~~~lookml
dimension_group: created {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
~~~

Từ nhóm trên, Looker tạo các field như:

- created_raw
- created_date
- created_week
- created_month
- created_quarter
- created_year

Các field cùng xuất phát từ cột created_at, nhưng mỗi field biểu diễn một mức thời gian khác nhau.

### 1.3. Khi nào dùng dimension đơn?

Nếu nguồn chỉ có một cột ngày nghiệp vụ và báo cáo chỉ cần đúng giá trị ngày đó, có thể khai báo dimension kiểu date:

~~~lookml
dimension: order_date {
  type: date
  sql: ${TABLE}.order_date ;;
}
~~~

Nếu cần phân tích cùng trường theo tuần, tháng, quý và năm, dimension_group thường phù hợp hơn vì tạo ra các timeframe nhất quán từ cùng một cột.

Không khai báo cả dimension đơn và dimension_group trùng ý nghĩa một cách tùy tiện. Nếu cần field ngày đơn để tương thích với một quy ước cũ, hãy đặt tên và mô tả rõ để người dùng biết field nào nên sử dụng.

### 1.4. Dimension_group không phải measure

Dimension_group tạo các field thời gian để lọc và nhóm. Nó không tự tính tổng doanh thu hay số đơn.

Measure vẫn cần khai báo riêng, ví dụ:

~~~lookml
measure: total_orders {
  type: count
}

measure: total_order_amount {
  type: sum
  sql: ${order_amount} ;;
}
~~~

Khi Explore dùng created_month cùng total_order_amount, Looker nhóm measure theo tháng tạo đơn.

## 2. Bộ dữ liệu thực hành

### 2.1. Bảng Orders

Dùng bảng analytics.orders, một dòng cho mỗi đơn hàng:

| order_id | created_at (UTC) | paid_at (UTC) | shipped_at (UTC) | order_date | status | region | order_amount |
|---|---|---|---|---|---|---|---:|
| O100 | 2026-11-01 17:30:00 | 2026-11-01 18:10:00 | 2026-11-02 02:00:00 | 2026-11-01 | paid | North | 1.500.000 |
| O101 | 2026-11-02 03:15:00 | 2026-11-02 04:00:00 | 2026-11-03 01:00:00 | 2026-11-02 | shipped | South | 2.000.000 |
| O102 | 2026-11-02 15:45:00 | NULL | NULL | 2026-11-02 | pending | North | 750.000 |
| O103 | 2026-11-08 16:50:00 | 2026-11-08 17:20:00 | 2026-11-09 03:00:00 | 2026-11-08 | shipped | South | 3.250.000 |
| O104 | 2026-11-09 02:10:00 | 2026-11-09 03:00:00 | NULL | 2026-11-09 | paid | North | 1.250.000 |

Cột timestamp lưu theo UTC. Cột order_date là ngày nghiệp vụ đã được xác định ở nguồn và không chứa giờ. paid_at và shipped_at có thể NULL nếu đơn chưa đi tới bước tương ứng.

### 2.2. Tổng kiểm soát

Từ năm đơn:

- Tổng số đơn: **5**.
- Tổng giá trị đơn: **8.750.000 VND**.
- North: **3.500.000 VND**.
- South: **5.250.000 VND**.
- Đơn có paid_at: **4**.
- Đơn có shipped_at: **3**.

Các mốc thời gian UTC gần nửa đêm được cố ý đưa vào dữ liệu để kiểm tra việc chuyển timezone. Ví dụ O100 được tạo lúc 17:30 UTC ngày 01/11/2026; ở múi giờ Asia/Ho_Chi_Minh (UTC+7), thời điểm đó là 00:30 ngày 02/11/2026.

### 2.3. Phân biệt các mốc nghiệp vụ

- created_at: thời điểm hệ thống ghi nhận đơn được tạo.
- paid_at: thời điểm thanh toán được xác nhận.
- shipped_at: thời điểm đơn được bàn giao vận chuyển.
- order_date: ngày nghiệp vụ của đơn, được xác định ở hệ thống nguồn.

Không dùng created_at thay cho paid_at khi báo cáo doanh thu đã thu tiền. Không dùng shipped_at thay cho created_at khi đo số đơn phát sinh. Mỗi câu hỏi báo cáo cần chọn đúng mốc thời gian.

## 3. Khai báo một LookML view cơ bản

### 3.1. Khai báo view và dimension

Ví dụ view orders:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: order_amount {
    type: number
    value_format_name: decimal_2
    sql: ${TABLE}.order_amount ;;
  }

  dimension: order_date {
    type: date
    sql: ${TABLE}.order_date ;;
  }
}
~~~

sql_table_name chỉ định bảng nguồn. ${TABLE} đại diện cho bí danh bảng hiện tại trong SQL Looker sinh ra. Dùng ${TABLE}.column_name trong LookML giúp field tham chiếu đúng bảng khi Looker tạo truy vấn.

### 3.2. Khai báo primary key

primary_key: yes đánh dấu dimension đại diện cho khóa duy nhất của view. Chỉ khai báo khi giá trị thực sự duy nhất ở grain của view.

Trong ví dụ, mỗi dòng là một đơn nên order_id là khóa chính. Nếu nguồn có nhiều dòng cho một đơn hàng, order_id không còn duy nhất; khi đó cần khóa dòng đơn hoặc mô hình hóa đúng grain trước khi khai báo.

Khóa chính đúng rất quan trọng với joins, symmetric aggregates và phép đếm. Không gắn primary_key cho một field chỉ vì tên field có chữ ID.

### 3.3. Khai báo measure cơ bản

~~~lookml
measure: order_count {
  type: count
}

measure: total_order_amount {
  type: sum
  sql: ${order_amount} ;;
  value_format_name: decimal_2
}
~~~

Measure order_count đếm bản ghi theo grain của view. Measure total_order_amount cộng số tiền đơn hàng. Nếu view không ở grain một dòng mỗi đơn, cần xác định lại cách đếm và tổng hợp để tránh đếm lặp.

## 4. Khai báo dimension_group cho timestamp

### 4.1. Nhóm thời gian tạo đơn

~~~lookml
dimension_group: created {
  type: time
  timeframes: [raw, time, date, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
~~~

Looker tạo các field theo tên nhóm và timeframe, chẳng hạn:

- created_raw: timestamp gốc.
- created_time: phần thời gian trong ngày.
- created_date: ngày.
- created_week: tuần.
- created_month: tháng.
- created_quarter: quý.
- created_year: năm.

Tên field có thể được chọn trong Explore để làm filter, dimension hoặc trục thời gian. Chỉ thêm timeframe mà người dùng thực sự cần để field picker không quá dài.

### 4.2. Nhóm thời gian thanh toán và giao hàng

Mỗi mốc nghiệp vụ cần một dimension_group riêng:

~~~lookml
dimension_group: paid {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.paid_at ;;
}

dimension_group: shipped {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.shipped_at ;;
}
~~~

Các field được sinh ra:

- paid_date, paid_month, paid_year...
- shipped_date, shipped_month, shipped_year...

Khi người dùng chọn paid_month, Looker nhóm theo tháng thanh toán. Khi chọn created_month, Looker nhóm theo tháng tạo đơn. Cùng một measure có thể được phân tích theo nhiều mốc thời gian khác nhau nếu nghiệp vụ cho phép.

### 4.3. Chọn timeframe vừa đủ

Một số timeframe thường dùng:

| Timeframe | Ý nghĩa | Ví dụ |
|---|---|---|
| raw | Giá trị thời gian nguồn ở mức chi tiết | 2026-11-01 17:30:00 |
| time | Thời gian trong ngày | 17:30 |
| date | Ngày lịch | 2026-11-01 |
| week | Tuần | Tuần chứa ngày đó |
| month | Tháng | 2026-11 |
| quarter | Quý | Q4 2026 |
| year | Năm | 2026 |
| day_of_week | Thứ trong tuần | Sunday |
| day_of_month | Ngày trong tháng | 1, 2, 8 |
| month_name | Tên tháng | November |
| month_num | Số tháng | 11 |
| hour_of_day | Giờ trong ngày | 17 |

Danh sách timeframe cụ thể phụ thuộc loại trường, dialect và phiên bản Looker. Kiểm tra field picker và tài liệu tương ứng trước khi dùng timeframe ít phổ biến. Với báo cáo quản trị thông thường, raw/date/week/month/quarter/year thường đã đủ.

### 4.4. Không dùng tên tháng làm khóa thời gian

month_name hữu ích cho biểu đồ mùa vụ hoặc nhãn hiển thị, nhưng không phân biệt November 2025 với November 2026. Để phân tích chuỗi thời gian, dùng created_month hoặc một khóa Year-Month duy nhất.

Tương tự, không nhóm chỉ bằng day_of_month nếu dữ liệu có nhiều tháng hoặc nhiều năm. Ngày 1 của tháng 1 và ngày 1 của tháng 2 sẽ bị gom vào cùng nhóm nếu chỉ dùng số ngày.

## 5. Dùng dimension_group trong Explore

### 5.1. Phân tích doanh thu theo tháng tạo đơn

Trong Explore Orders:

1. Chọn Created Month.
2. Chọn measure Total Order Amount.
3. Thêm Region nếu cần so sánh khu vực.
4. Chạy query.
5. Kiểm tra tổng tháng và tổng toàn bộ có khớp dữ liệu nguồn.

Looker dùng timeframe month của nhóm created để tạo biểu thức SQL nhóm theo tháng. Người dùng không cần tự viết một field SQL riêng cho từng tháng.

### 5.2. So sánh tháng tạo đơn với tháng thanh toán

Có thể chọn Created Month và Paid Month trong cùng Explore để phân tích độ trễ giữa tạo đơn và thanh toán. Tuy nhiên, khi dùng đồng thời hai dimension thời gian, mỗi đơn có thể rơi vào tổ hợp tháng tạo × tháng thanh toán. Các đơn chưa thanh toán có Paid Month là NULL.

Không cộng tổng đơn theo cả hai chiều rồi diễn giải như hai phân nhóm độc lập. Hãy nêu rõ grain của kết quả là một đơn hàng và cặp mốc thời gian của đơn đó.

### 5.3. Chọn đúng mốc cho KPI

| KPI | Mốc thời gian thường phù hợp |
|---|---|
| Số đơn phát sinh | created_date / created_month |
| Doanh thu đã thanh toán | paid_date / paid_month |
| Số đơn giao thành công | shipped_date hoặc delivered_date theo định nghĩa |
| Thời gian từ tạo đến thanh toán | created_raw và paid_raw |
| Tuổi đơn chưa xử lý | created_raw và thời điểm hiện tại, với quy tắc timezone rõ |

Nếu doanh nghiệp ghi nhận doanh thu theo ngày hóa đơn hoặc ngày ghi sổ, cần khai báo thêm mốc đó từ cột nguồn riêng. Không suy ra ngày ghi nhận kế toán từ ngày tạo đơn.

## 6. Timezone và chuyển đổi ngày giờ

### 6.1. Vì sao timezone làm thay đổi ngày?

Một timestamp là một thời điểm cụ thể. Khi hiển thị ở múi giờ khác, giờ và đôi khi cả ngày lịch thay đổi.

Ví dụ O100:

- UTC: 2026-11-01 17:30.
- Asia/Ho_Chi_Minh: 2026-11-02 00:30.

Nếu báo cáo nhóm theo ngày địa phương, O100 thuộc ngày 02/11. Nếu báo cáo theo UTC, đơn thuộc ngày 01/11. Cả hai đều có thể đúng, nhưng phải chọn đúng quy ước báo cáo.

### 6.2. convert_tz

Dimension_group có thể dùng convert_tz để kiểm soát việc Looker chuyển đổi timezone khi truy vấn.

Ví dụ timestamp cần chuyển theo timezone người dùng/model:

~~~lookml
dimension_group: created {
  type: time
  timeframes: [raw, date, week, month, year]
  convert_tz: yes
  sql: ${TABLE}.created_at ;;
}
~~~

Với cột order_date là DATE thuần, không mang giờ, khai báo dimension type date và không áp dụng phép chuyển đổi timezone trong SQL nguồn:

~~~lookml
dimension: order_date {
  type: date
  sql: ${TABLE}.order_date ;;
}
~~~

convert_tz mặc định thường được bật cho các trường thời gian phù hợp, nhưng hãy khai báo tường minh khi logic báo cáo cần rõ ràng. Không tắt chuyển đổi timezone cho timestamp chỉ để kết quả trông khớp một ví dụ; hãy xác định timezone lưu ở nguồn, timezone báo cáo và timezone người dùng.

### 6.3. Quy tắc timezone cần thống nhất

Trước khi khai báo, xác nhận:

1. Timestamp nguồn được lưu theo UTC hay local time?
2. Cột có timezone-aware hay chỉ là datetime không kèm timezone?
3. Timezone mặc định của model là gì?
4. Người dùng có thể chọn timezone cá nhân không?
5. KPI cần ngày UTC, ngày tại nơi kinh doanh hay ngày theo lịch kế toán?
6. Cách xử lý giao dịch gần nửa đêm là gì?

Nếu nguồn lưu local time nhưng Looker hiểu là UTC, hoặc ngược lại, kết quả có thể lệch giờ/ngày. Việc đổi convert_tz không thể sửa một cột nguồn đã được gắn nhãn timezone sai.

### 6.4. Không chuyển timezone hai lần

Nếu pipeline đã chuyển timestamp sang local time và lưu vào cột local timestamp, cần tránh để Looker tiếp tục chuyển đổi như thể đó là UTC. Xác định rõ dữ liệu đã được chuẩn hóa ở tầng nào.

Một quy ước dễ quản trị là lưu timestamp chuẩn UTC ở nguồn, cấu hình timezone của Looker/model rõ ràng và chỉ chuyển sang timezone báo cáo ở lúc truy vấn/hiển thị. Nếu hệ thống có quy định khác, ghi rõ trong mô tả field.

## 7. Date-only, timestamp và NULL

### 7.1. Date-only

Cột DATE chỉ chứa ngày, ví dụ 2026-11-02. Nó không đại diện cho 00:00 UTC hay một thời điểm cụ thể. Không áp dụng chuyển đổi timezone như thể cột đó là timestamp.

Ví dụ:

~~~lookml
dimension: order_date {
  type: date
  sql: ${TABLE}.order_date ;;
}
~~~

### 7.2. Timestamp

Cột timestamp chứa ngày và giờ. Dùng dimension_group kiểu time để có nhiều timeframe từ cùng mốc.

~~~lookml
dimension_group: created {
  type: time
  timeframes: [raw, date, week, month, year]
  sql: ${TABLE}.created_at ;;
}
~~~

Nếu cần phân tích chính xác đến giây, giữ timeframe raw. Nếu chỉ cần doanh thu theo tháng, chọn month để tránh tăng độ chi tiết không cần thiết trong Explore.

### 7.3. NULL ở các mốc quy trình

Đơn chưa thanh toán có paid_at = NULL. Đây không phải ngày thanh toán bằng 0 hoặc ngày tạo đơn. Giữ NULL để người dùng có thể lọc các đơn chưa thanh toán và phân biệt với đơn đã thanh toán.

Có thể tạo dimension trạng thái có thanh toán:

~~~lookml
dimension: has_paid_at {
  type: yesno
  sql: ${TABLE}.paid_at IS NOT NULL ;;
}
~~~

Field này hỗ trợ lọc nhanh đơn có hoặc chưa có mốc thanh toán. Không thay NULL bằng một ngày giả như 1900-01-01 vì ngày đó có thể bị tính vào biểu đồ thời gian.

### 7.4. Mốc thời gian không đồng nghĩa trạng thái nghiệp vụ

paid_at có giá trị cho biết nguồn có thời điểm thanh toán; nó không tự chứng minh đơn đã đối soát kế toán hoặc tiền đã vào ngân hàng. Nếu quy trình có trạng thái xác nhận riêng, khai báo field trạng thái hoặc timestamp đối soát tương ứng.

## 8. Tuần, quý và năm tài chính

### 8.1. Tuần bắt đầu vào ngày nào?

Một tuần có thể bắt đầu vào Chủ nhật hoặc Thứ Hai tùy quy ước. Kết quả created_week phải nhất quán với lịch doanh nghiệp và cách nguồn dữ liệu tính tuần.

Cần kiểm tra cấu hình tuần của model/Looker và dialect cơ sở dữ liệu. Đặc biệt kiểm tra tuần đầu năm và tuần giao giữa hai năm vì ISO week-year có thể khác calendar year.

Ở cấp model, có thể khai báo ngày bắt đầu tuần theo quy ước doanh nghiệp, ví dụ:

~~~lookml
week_start_day: monday
~~~

Đây là cấu hình model, không đặt bên trong view hoặc dimension_group. Giá trị cần thống nhất với lịch dùng trong nguồn dữ liệu và báo cáo quản trị.

Không dùng week_of_year đứng riêng làm khóa thời gian vì tuần số 1 lặp lại mỗi năm. Dùng timeframe week hoặc khóa năm-tuần phù hợp để giữ đúng thứ tự.

### 8.2. Quý tài chính

Quý tài chính có thể khác quý lịch. Looker hỗ trợ cấu hình lịch tài chính ở cấp model và các timeframe tài chính phù hợp. Khi dùng fiscal timeframe, cần kiểm tra cấu hình tháng bắt đầu năm tài chính và xác minh bằng các ngày ở hai phía ranh giới năm.

Khi model đã cấu hình fiscal calendar, có thể yêu cầu các timeframe fiscal_quarter và fiscal_year trong dimension_group nếu phiên bản/dialect của dự án hỗ trợ. Ví dụ:

~~~lookml
dimension_group: created {
  type: time
  timeframes: [date, month, quarter, year, fiscal_quarter, fiscal_year]
  sql: ${TABLE}.created_at ;;
}
~~~

Không thêm fiscal timeframe khi chưa thống nhất tháng bắt đầu năm tài chính; nếu cấu hình model chưa đúng, nhãn quý/năm tài chính sẽ gây hiểu nhầm dù LookML hợp lệ.

Không tự tạo nhãn Q1/Q2 bằng cách chia tháng cho ba nếu doanh nghiệp dùng năm tài chính bắt đầu ở tháng khác hoặc lịch 4-4-5.

### 8.3. Thử nghiệm ranh giới lịch

Dữ liệu kiểm thử nên có:

- Ngày cuối tháng và ngày đầu tháng kế tiếp.
- Ngày 31/12 và 01/01.
- Ngày thuộc tuần giao giữa hai năm.
- Ngày cuối quý và ngày đầu quý.
- Ngày cuối năm tài chính và ngày đầu năm tài chính mới.
- Ngày nhuận 29/02 trong năm nhuận.

Các mốc này giúp phát hiện lỗi do timezone, week start, fiscal offset hoặc cách database trunc date.

## 9. Một view hoàn chỉnh cho Orders

### 9.1. LookML minh họa

Đoạn dưới đây kết hợp dimension cơ bản, các mốc thời gian và measure:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: order_amount {
    type: number
    value_format_name: decimal_2
    sql: ${TABLE}.order_amount ;;
  }

  dimension: order_date {
    type: date
    sql: ${TABLE}.order_date ;;
  }

  dimension_group: created {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    convert_tz: yes
    sql: ${TABLE}.created_at ;;
  }

  dimension_group: paid {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    convert_tz: yes
    sql: ${TABLE}.paid_at ;;
  }

  dimension_group: shipped {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    convert_tz: yes
    sql: ${TABLE}.shipped_at ;;
  }

  dimension: has_paid_at {
    type: yesno
    sql: ${TABLE}.paid_at IS NOT NULL ;;
  }

  measure: order_count {
    type: count
  }

  measure: total_order_amount {
    type: sum
    sql: ${order_amount} ;;
    value_format_name: decimal_2
  }
}
~~~

Đây là ví dụ minh họa; cần điều chỉnh tên bảng, tên cột, kiểu dữ liệu và SQL theo database thật. convert_tz: yes chỉ phù hợp khi cột timestamp và cấu hình timezone nguồn được xác định đúng.

### 9.2. Field người dùng nhìn thấy

| Field LookML | Field xuất hiện trong Explore | Ý nghĩa |
|---|---|---|
| dimension: order_date | Order Date | Ngày nghiệp vụ thuần |
| dimension_group: created | Created Date/Month/Year/Raw | Thời gian tạo |
| dimension_group: paid | Paid Date/Month/Year/Raw | Thời gian thanh toán |
| dimension_group: shipped | Shipped Date/Month/Year/Raw | Thời gian giao |
| measure: order_count | Order Count | Số dòng đơn theo grain view |
| measure: total_order_amount | Total Order Amount | Tổng giá trị đơn |

Tên hiển thị có thể được thay bằng label hoặc view_label nếu cần thân thiện hơn. Giữ tên field LookML ổn định để các Explore, dashboard và nội dung đã lưu không bị ảnh hưởng khi đổi nhãn.

### 9.3. Dùng field trong Explore

Ví dụ một truy vấn:

- Dimension: Created Month.
- Dimension: Region.
- Measure: Total Order Amount.
- Filter: Created Year = 2026.

Kết quả được nhóm theo tháng tạo đơn và khu vực. Để xem doanh thu đã thanh toán theo tháng, đổi sang Paid Month và thêm điều kiện Paid Date is not null hoặc trạng thái thanh toán theo định nghĩa nghiệp vụ.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy Created Month trong Explore | dimension_group sai tên, sai type hoặc chưa deploy model | Kiểm tra LookML validation và field picker |
| Ngày tạo lệch một ngày | Timezone nguồn/model/user không thống nhất | Kiểm tra UTC/local time và convert_tz |
| Order Date bị lệch dù chỉ là DATE | Áp dụng timezone conversion cho date-only | Dùng kiểu date và không chuyển timezone ở tầng SQL |
| Month Name trộn dữ liệu nhiều năm | Chỉ dùng month_name | Dùng created_month hoặc Year-Month |
| Week number không khớp báo cáo | Week start hoặc ISO week-year khác nhau | Xác nhận cấu hình tuần và kiểm tra ranh giới năm |
| Paid Month có giá trị rỗng | Đơn chưa có paid_at | Giữ NULL và lọc theo trạng thái phù hợp |
| Số đơn bị đếm trùng | order_id không duy nhất ở grain của view hoặc join fan-out | Kiểm tra primary key và quan hệ |
| Tổng tiền tăng sau khi join | Join làm nhân bản order rows | Xác định relationship và khóa duy nhất |
| Quý tài chính không đúng | Fiscal calendar chưa cấu hình đúng | Kiểm tra cấu hình fiscal và mốc bắt đầu năm |
| Query chậm khi thêm nhiều timeframe | Chọn nhiều field/biểu thức thời gian không cần thiết hoặc truy vấn phức tạp | Chỉ công bố timeframe cần dùng, kiểm tra SQL sinh ra |
| Timestamp raw không khớp nguồn | Chuyển timezone hoặc kiểu dữ liệu nguồn không đúng | So sánh raw, timezone database và timezone Looker |

### 10.1. Trình tự chẩn đoán

1. Kiểm tra cột nguồn là DATE, DATETIME hay TIMESTAMP.
2. Kiểm tra SQL của dimension_group có trỏ đúng cột không.
3. Kiểm tra type và timeframes.
4. Kiểm tra convert_tz và timezone model/user.
5. So sánh raw timestamp với date/month sinh ra.
6. Kiểm tra NULL và trạng thái nghiệp vụ.
7. Kiểm tra primary key, relationship và grain.
8. Kiểm tra SQL sinh ra và kết quả trong Explore.

## 11. Checklist nghiệm thu

### 11.1. Khai báo LookML

- [ ] View trỏ đúng bảng và schema.
- [ ] Dimension có type và SQL đúng.
- [ ] Primary key thực sự duy nhất ở grain view.
- [ ] Dimension_group dùng type time.
- [ ] Timeframes chỉ gồm các mức cần thiết.
- [ ] Mỗi mốc nghiệp vụ có nhóm riêng.
- [ ] Measure được khai báo riêng với dimension_group.

### 11.2. Thời gian và timezone

- [ ] Phân biệt DATE thuần với timestamp.
- [ ] Xác nhận timestamp nguồn lưu UTC hay local.
- [ ] convert_tz phù hợp với dữ liệu nguồn.
- [ ] Timezone model/user được thống nhất.
- [ ] Tuần, quý và năm tài chính theo đúng lịch doanh nghiệp.
- [ ] NULL của paid_at/shipped_at được giữ đúng ý nghĩa.
- [ ] Kiểm tra ngày gần nửa đêm và ranh giới tháng/năm.

### 11.3. Explore và chất lượng dữ liệu

- [ ] Field date/week/month/quarter/year xuất hiện đúng.
- [ ] Tổng số đơn và tổng tiền khớp dữ liệu nguồn.
- [ ] Created Month và Paid Month cho kết quả khác nhau đúng nghiệp vụ.
- [ ] Không nhân bản dòng khi join.
- [ ] Tên field và label rõ nghĩa.
- [ ] LookML validation không có lỗi trước khi triển khai.

## 12. Bài tập thực hành

Dùng bảng Orders ở mục 2. Timestamp lưu UTC; timezone báo cáo là Asia/Ho_Chi_Minh. Các bài tập độc lập, trừ khi đề bài nêu rõ cùng cấu hình.

### Bài 1 — Dimension hay dimension_group?

Một nguồn có các cột order_id, status, order_date và created_at.

1. Chọn loại field phù hợp cho từng cột.
2. Giải thích vì sao created_at nên dùng dimension_group khi cần xem theo ngày, tháng và năm.
3. Trường hợp nào order_date chỉ cần dimension type date?

### Bài 2 — Viết dimension_group

Viết LookML cho nhóm created với các timeframe raw, date, week, month, quarter và year. Giải thích các field được sinh ra.

### Bài 3 — Nhiều mốc thời gian

Viết riêng dimension_group cho paid_at và shipped_at. Vì sao không nên dùng chung một nhóm event_time cho cả ba cột?

### Bài 4 — Dự đoán timezone

O100 có created_at = 2026-11-01 17:30:00 UTC.

1. Thời gian tại Asia/Ho_Chi_Minh là mấy giờ, ngày nào?
2. Nếu nhóm theo UTC date, đơn thuộc ngày nào?
3. Nếu nhóm theo ngày địa phương, đơn thuộc ngày nào?
4. Vì sao phải thống nhất timezone trước khi đối chiếu báo cáo?

### Bài 5 — Date-only và NULL

1. order_date có cần chuyển timezone không?
2. paid_at NULL của O102 nên hiển thị thành ngày nào?
3. Viết dimension yesno kiểm tra có paid_at.
4. Vì sao không thay NULL bằng ngày 01/01/1900?

### Bài 6 — Chọn timeframe

Một dashboard cần doanh thu theo tháng, so sánh quý và xem timestamp chi tiết khi drill-through.

1. Những timeframe nào cần khai báo?
2. Có cần month_name làm dimension chính không?
3. Vì sao raw hữu ích cho drill-through nhưng không nên dùng làm grain của biểu đồ doanh thu tháng?

### Bài 7 — Kiểm tra measure

Khai báo order_count và total_order_amount. Với năm đơn trong dữ liệu:

1. Tổng số đơn kỳ vọng là bao nhiêu?
2. Tổng order_amount kỳ vọng là bao nhiêu?
3. Vì sao cần kiểm tra primary key trước khi dùng type count?

### Bài 8 — Kiểm thử lịch

Thiết kế bộ test cho dimension_group thời gian, gồm ngày gần nửa đêm, ngày cuối tháng, ngày cuối năm, tuần giao năm và ngày nhuận. Nêu cách xác minh Created Month và Paid Month không bị dùng nhầm.

## 13. Gợi ý tự đối chiếu

### Bài 1

- order_id: dimension string, primary key nếu duy nhất ở grain đơn.
- status: dimension string.
- order_date: dimension type date vì là ngày thuần.
- created_at: dimension_group type time vì cần nhiều timeframe từ timestamp.

### Bài 2

~~~lookml
dimension_group: created {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
~~~

Các field được sinh ra gồm created_raw, created_date, created_week, created_month, created_quarter và created_year.

### Bài 3

~~~lookml
dimension_group: paid {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.paid_at ;;
}

dimension_group: shipped {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.shipped_at ;;
}
~~~

Mỗi cột đại diện một sự kiện khác nhau. Dùng chung một nhóm sẽ làm mất ý nghĩa và khiến người dùng khó chọn đúng mốc nghiệp vụ.

### Bài 4

- UTC: 01/11/2026 17:30.
- Asia/Ho_Chi_Minh: **02/11/2026 00:30**.
- UTC date: **01/11/2026**.
- Local date: **02/11/2026**.

Hai kết quả khác nhau do mốc thời gian đi qua nửa đêm khi chuyển từ UTC+0 sang UTC+7.

### Bài 5

- order_date là DATE thuần, không cần timezone conversion.
- paid_at NULL vẫn là NULL, không phải một ngày cụ thể.
- LookML:

~~~lookml
dimension: has_paid_at {
  type: yesno
  sql: ${TABLE}.paid_at IS NOT NULL ;;
}
~~~

Ngày giả sẽ làm sai số liệu theo ngày và che giấu đơn chưa thanh toán.

### Bài 6

- Khai báo month, quarter và raw; thêm date/year/week nếu các bộ lọc hoặc báo cáo khác cần.
- Không dùng month_name làm khóa duy nhất vì tên tháng lặp lại mỗi năm.
- Raw giữ độ chi tiết timestamp; nếu đưa raw vào biểu đồ tổng hợp tháng, view có thể bị chia nhỏ thành nhiều mark.

### Bài 7

~~~lookml
measure: order_count {
  type: count
}

measure: total_order_amount {
  type: sum
  sql: ${order_amount} ;;
}
~~~

- Order Count = **5**.
- Total Order Amount = 1.500.000 + 2.000.000 + 750.000 + 3.250.000 + 1.250.000 = **8.750.000 VND**.
- Nếu order_id không duy nhất, type count sẽ đếm dòng ở grain view chứ không nhất thiết đếm đơn duy nhất.

### Bài 8

Bộ test cần có:

- Timestamp sát 00:00 UTC để kiểm tra ngày local.
- Ngày 30/11 và 01/12 để kiểm tra chuyển tháng.
- Ngày 31/12 và 01/01 để kiểm tra chuyển năm.
- Ngày ở tuần giao năm để kiểm tra week/year.
- Ngày 29/02 trong năm nhuận.
- Một đơn chưa thanh toán để kiểm tra paid_at NULL.

So sánh created_date/created_month với paid_date/paid_month trên cùng order_id. Đối chiếu từng timestamp với timezone đã thống nhất và xác nhận các đơn chưa thanh toán vẫn có Paid Date rỗng.

**Ghi nhớ:** Dimension mô tả thuộc tính của bản ghi; dimension_group kiểu time tạo nhiều timeframe từ một mốc thời gian. Hãy khai báo riêng created, paid và shipped, chọn timeframe đúng nhu cầu, xác định timezone trước khi nhóm ngày và giữ NULL cho những mốc nghiệp vụ chưa xảy ra. Sau cùng, kiểm tra các ranh giới ngày/tuần/tháng/năm và đối chiếu với nguồn trước khi đưa field vào Explore.

