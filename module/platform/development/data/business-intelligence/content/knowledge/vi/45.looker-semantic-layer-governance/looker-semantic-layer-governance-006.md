# Kiểm tra thời điểm làm mới bảng dẫn xuất và dữ liệu hiển thị trên dashboard

## Mục tiêu bài học

Một dashboard Looker có thể hiển thị dữ liệu cũ dù pipeline nguồn đã chạy xong. Nguyên nhân có thể nằm ở nhiều tầng: dữ liệu chưa được nạp đầy đủ vào warehouse, Persistent Derived Table (PDT) chưa được dựng lại, query cache chưa hết hạn, dashboard chưa chạy truy vấn mới hoặc lịch gửi báo cáo đã chạy trước khi dữ liệu mới sẵn sàng.

Để kiểm soát độ mới dữ liệu, cần phân biệt các mốc thời gian và cơ chế làm mới. PDT là bảng dẫn xuất được Looker lưu bền vững trong database. Datagroup có thể dùng một tín hiệu từ nguồn để điều khiển việc dựng lại PDT và vô hiệu hóa cache truy vấn. Dashboard và lịch gửi báo cáo lại có chu kỳ riêng.

Bài học này hướng dẫn **kiểm tra thời điểm làm mới bảng dẫn xuất và dữ liệu hiển thị trên dashboard**. Bạn sẽ xây dựng datagroup theo mốc ETL thành công, cấu hình PDT bằng datagroup_trigger, đồng bộ cache Explore bằng persist_with, phân biệt persist_for với trigger-based persistence, kiểm tra incremental refresh và đối soát thời điểm dữ liệu thực sự xuất hiện trên dashboard.

Sau bài học, bạn có thể:

- Phân biệt dữ liệu nguồn mới nhất, thời điểm PDT được dựng và thời điểm dashboard truy vấn.
- Giải thích PDT và vai trò của scratch schema.
- Dùng datagroup với sql_trigger và max_cache_age.
- Kết nối PDT với datagroup_trigger.
- Dùng persist_with để đồng bộ cache của Explore với datagroup.
- Phân biệt persist_for, interval-based refresh và datagroup-triggered refresh.
- Hiểu vì sao lịch gửi dashboard không đồng nghĩa với lịch nạp dữ liệu.
- Xử lý dữ liệu đến muộn, cập nhật bản ghi cũ và xóa dữ liệu.
- Phân biệt full rebuild với incremental PDT.
- Đo freshness lag theo mốc dữ liệu nguồn, PDT và dashboard.
- Điều tra PDT rebuild thất bại và dữ liệu hiển thị cũ.
- Thiết kế SLA và checklist nghiệm thu độ mới dữ liệu.

Bài thuộc chương **Quản trị lớp ngữ nghĩa Looker** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Pipeline Orders nạp dữ liệu mỗi 30 phút. Dashboard Sales Operations cần hiển thị dữ liệu từ batch nạp thành công gần nhất. PDT tổng hợp doanh thu theo ngày và khu vực. Dashboard được gửi email vào buổi sáng. Các mốc giờ trong bài là ví dụ minh họa; khi triển khai cần thống nhất múi giờ, SLA và chính sách vận hành của tổ chức.

## 1. Mô hình độ mới dữ liệu nhiều tầng

### 1.1. Vì sao một mốc Last Updated là chưa đủ?

Khi người dùng hỏi “dashboard đã cập nhật chưa?”, có thể họ đang hỏi một trong các việc sau:

- Nguồn dữ liệu đã nhận bản ghi mới chưa?
- ETL/ELT đã hoàn tất batch mới chưa?
- PDT đã được dựng lại từ batch đó chưa?
- Query cache đã được làm mới chưa?
- Dashboard đã chạy truy vấn sau khi cache hết hạn chưa?
- File hoặc email theo lịch đã được tạo sau khi dữ liệu mới sẵn sàng chưa?

Các mốc này không đồng nhất. Nguồn có thể đã cập nhật nhưng PDT vẫn chứa snapshot cũ. PDT có thể đã mới nhưng cache query vẫn còn kết quả cũ nếu chưa được cấu hình đồng bộ. Dashboard có thể mới khi mở trực tiếp nhưng email theo lịch đã được gửi trước đó.

### 1.2. Chuỗi xử lý

~~~mermaid
flowchart TD
    A["Nguồn giao dịch"] --> B["ETL / ELT nạp warehouse"]
    B --> C["Ghi nhận batch thành công"]
    C --> D["Datagroup kiểm tra SQL trigger"]
    D --> E["PDT được dựng lại"]
    D --> F["Query cache được vô hiệu hóa"]
    E --> G["Explore chạy truy vấn trên PDT mới"]
    F --> G
    G --> H["Dashboard hiển thị dữ liệu mới"]
    H --> I["Lịch gửi báo cáo chạy sau SLA"]
~~~

Datagroup giúp liên kết tín hiệu dữ liệu với cache và PDT. Tuy nhiên, dashboard vẫn cần thực hiện truy vấn sau khi dữ liệu mới sẵn sàng; một tab đang mở không nhất thiết tự tải lại ngay.

### 1.3. Các mốc cần theo dõi

| Mốc | Ý nghĩa | Nguồn kiểm tra |
|---|---|---|
| Source event time | Thời điểm nghiệp vụ phát sinh hoặc cập nhật dữ liệu | Bảng nguồn |
| ETL success time | Thời điểm batch nạp thành công | ETL control table / orchestrator |
| Datagroup trigger value | Giá trị SQL trigger gần nhất được Looker kiểm tra | Datagroup và log |
| PDT build completion | Thời điểm hoàn tất dựng PDT | PDT event / log / System Activity phù hợp |
| Dashboard query time | Thời điểm query được thực thi | Query history / activity |
| Delivery time | Thời điểm lịch gửi tạo và gửi báo cáo | Schedule history |

Không lấy thời gian sửa bản ghi cuối cùng làm thời gian batch hoàn tất nếu pipeline có nhiều bước hoặc nạp dữ liệu theo lô.

## 2. PDT là gì?

### 2.1. Persistent Derived Table

PDT là derived table mà Looker tạo và lưu bền vững trong database thay vì tính lại toàn bộ SQL derived table mỗi lần chạy Explore. Looker quản lý vòng đời PDT theo persistence strategy được khai báo trong LookML.

PDT có thể giúp:

- Tiền tổng hợp dữ liệu cho dashboard.
- Giảm công việc lặp lại của các truy vấn phức tạp.
- Chuẩn hóa một tập kết quả dùng chung.
- Tách logic biến đổi khỏi query tương tác.
- Kiểm soát thời điểm làm mới theo tín hiệu hoặc thời hạn.

PDT vẫn sử dụng tài nguyên database để tạo và lưu trữ. Dựng PDT có thể gây tải lớn nếu truy vấn nguồn nặng hoặc nhiều PDT cùng refresh.

### 2.2. Scratch schema

Looker thường tạo PDT trong schema được cấu hình dành cho các bảng tạm/persistent của Looker (scratch schema hoặc schema tương ứng theo database connection).

Cần đảm bảo:

- Database user của Looker có quyền tạo, đọc, thay thế và xóa bảng theo cấu hình.
- Scratch schema có đủ dung lượng.
- Chính sách cleanup không xóa nhầm bảng đang được sử dụng.
- DBA biết workload PDT có thể chạy ngoài giờ dashboard.
- Quyền truy cập và dữ liệu nhạy cảm trong PDT được quản lý.

PDT không phải một file cache nằm trong trình duyệt. Đây là bảng được tạo trong database và chịu chính sách vận hành của kết nối.

### 2.3. Derived table không persistent và PDT

Một derived table không có persistence strategy có thể được nhúng vào SQL của truy vấn Explore. PDT được lưu thành bảng vật lý trong database và có quy trình refresh.

Không phải mọi derived table đều tự động trở thành PDT. Cần khai báo persistence strategy phù hợp và đảm bảo database dialect hỗ trợ.

## 3. Persistence strategy thường gặp

### 3.1. persist_for

persist_for đặt thời hạn tồn tại hợp lệ của PDT, ví dụ:

~~~lookml
view: daily_sales_pdt {
  derived_table: {
    sql:
      SELECT
        order_date,
        region,
        SUM(net_revenue) AS net_revenue
      FROM analytics.orders
      GROUP BY 1, 2 ;;
    persist_for: "12 hours"
  }
}
~~~

Khi thời hạn hết, PDT cần được làm mới trước khi dữ liệu mới được sử dụng. Với chiến lược theo thời gian, việc hết hạn không có nghĩa người dùng nhìn thấy dữ liệu mới đúng vào giây hết hạn; thời điểm rebuild còn phụ thuộc cơ chế regenerator, hoạt động truy vấn và cấu hình instance.

Dùng persist_for khi:

- Nguồn không có watermark hoặc trigger đáng tin cậy.
- Độ trễ theo thời gian cố định là chấp nhận được.
- Không cần gắn refresh với một batch ETL cụ thể.

### 3.2. sql_trigger_value

Một PDT có thể dùng sql_trigger_value để kiểm tra một giá trị SQL. Khi giá trị trigger thay đổi, Looker biết đã đến lúc dựng lại PDT.

Ví dụ khái niệm:

~~~lookml
derived_table: {
  sql:
    SELECT
      order_date,
      region,
      SUM(net_revenue) AS net_revenue
    FROM analytics.orders
    GROUP BY 1, 2 ;;
  sql_trigger_value:
    SELECT MAX(batch_id)
    FROM ops.etl_batch_log
    WHERE pipeline_name = 'orders'
      AND status = 'SUCCESS' ;;
}
~~~

Giá trị trigger cần thay đổi khi dữ liệu mới đã sẵn sàng. Một trigger dựa trên MAX(updated_at) ở bảng giao dịch có thể thay đổi trước khi batch hoàn tất nếu ETL nạp nhiều bước. Tốt hơn là dùng control table chỉ ghi nhận batch sau khi toàn bộ pipeline thành công.

### 3.3. datagroup_trigger

Datagroup gom logic trigger và cache invalidation thành một chính sách có tên. PDT có thể dùng datagroup_trigger để refresh khi datagroup được kích hoạt.

Cách này hữu ích khi nhiều PDT và Explore cần đồng bộ theo cùng một mốc dữ liệu nguồn.

### 3.4. interval_trigger

Một số cấu hình PDT hỗ trợ trigger theo khoảng thời gian. Cơ chế này phù hợp khi dữ liệu cần refresh theo chu kỳ đều đặn nhưng không có watermark tin cậy.

Cần kiểm tra cú pháp, hỗ trợ dialect và hành vi theo phiên bản Looker đang dùng trước khi triển khai.

### 3.5. Không khai báo nhiều chiến lược thay thế cùng lúc

Các persistence strategy là những cách xác định thời điểm PDT cần refresh. Không kết hợp tùy tiện persist_for, sql_trigger_value và datagroup_trigger trong cùng một PDT. Chọn một chiến lược rõ ràng và kiểm thử hành vi thực tế.

## 4. Tạo datagroup theo batch ETL thành công

### 4.1. Vì sao dùng control table?

Giả sử ETL Orders chạy theo batch. Bảng nguồn có thể được nạp theo nhiều bước:

1. Nạp đơn hàng mới.
2. Cập nhật trạng thái.
3. Áp dụng refund.
4. Kiểm tra đối soát.
5. Đánh dấu batch thành công.

Nếu SQL trigger chỉ đọc MAX(updated_at) từ bảng orders, Looker có thể nhìn thấy dữ liệu mới trong lúc batch vẫn đang chạy. PDT có thể bắt đầu rebuild từ một trạng thái dữ liệu chưa hoàn chỉnh.

Một control table nên chỉ ghi batch thành công sau khi tất cả bước cần thiết hoàn tất.

### 4.2. Ví dụ control table

| pipeline_name | batch_id | completed_at | status |
|---|---:|---|---|
| orders | 1041 | 2026-12-15 06:00:00 | SUCCESS |
| orders | 1042 | 2026-12-15 06:30:00 | SUCCESS |
| orders | 1043 | 2026-12-15 07:00:00 | RUNNING |

Datagroup chỉ chọn batch SUCCESS. Batch RUNNING không kích hoạt refresh.

### 4.3. Định nghĩa datagroup

Trong model file:

~~~lookml
datagroup: orders_freshness {
  sql_trigger:
    SELECT MAX(batch_id)
    FROM ops.etl_batch_log
    WHERE pipeline_name = 'orders'
      AND status = 'SUCCESS' ;;
  max_cache_age: "24 hours"
}
~~~

Giải thích:

- sql_trigger trả về batch_id thành công mới nhất.
- Khi giá trị trả về thay đổi, datagroup được kích hoạt.
- max_cache_age đặt giới hạn tuổi tối đa của cache gắn với datagroup nếu trigger không đổi.
- Giá trị 24 hours chỉ là ví dụ; phải chọn theo SLA và tần suất dữ liệu.

Không dùng MAX(batch_id) nếu batch ID không tăng theo thứ tự hoàn tất hoặc có thể được cấp trước khi xử lý xong. Có thể dùng completed_at hoặc một version marker được đảm bảo đơn điệu và chỉ commit sau thành công.

### 4.4. Kiểm tra trigger SQL

Trước khi đưa vào LookML:

- Chạy SQL trực tiếp trên database.
- Xác nhận chỉ có một giá trị kết quả.
- Xác nhận batch RUNNING không làm trigger đổi.
- Xác nhận batch FAILED không được coi là dữ liệu mới thành công.
- Xác nhận batch SUCCESS mới làm giá trị đổi.
- Xác nhận quyền database user của Looker có thể đọc control table.

Datagroup phụ thuộc vào SQL trigger. Nếu control table sai, cả PDT refresh và cache invalidation có thể sai.

## 5. Kết nối PDT với datagroup

### 5.1. Khai báo PDT

Trong view file:

~~~lookml
view: daily_sales_pdt {
  derived_table: {
    sql:
      SELECT
        order_date,
        region,
        SUM(net_revenue) AS net_revenue
      FROM analytics.orders
      GROUP BY 1, 2 ;;
    datagroup_trigger: orders_freshness
  }

  dimension_group: order_date {
    type: time
    timeframes: [date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  measure: net_revenue {
    type: sum
    sql: ${TABLE}.net_revenue ;;
    value_format_name: decimal_2
  }
}
~~~

### 5.2. Hành vi mong đợi

Khi batch SUCCESS mới làm SQL trigger thay đổi:

1. Datagroup chuyển sang trạng thái triggered.
2. PDT gắn datagroup_trigger cần được dựng lại.
3. Khi rebuild thành công, PDT chứa dữ liệu đã nạp từ batch mới.
4. Query cache gắn với cùng datagroup được vô hiệu hóa.
5. Truy vấn Explore tiếp theo sử dụng dữ liệu mới theo mô hình.

Không tuyên bố dashboard đã mới ngay khi trigger đổi. Cần đợi PDT rebuild hoàn tất và query mới được chạy.

### 5.3. Lỗi cấu hình thường gặp

- Tên datagroup trong PDT không tồn tại.
- Datagroup được định nghĩa trong model khác không khả dụng với view.
- SQL trigger trả giá trị không đổi dù dữ liệu nguồn đã cập nhật.
- Trigger đổi trước khi ETL hoàn tất.
- Database user không có quyền tạo PDT.
- PDT query lỗi hoặc timeout.
- PDT build hoàn tất nhưng Explore cache không dùng cùng datagroup.

## 6. Đồng bộ cache của Explore bằng persist_with

### 6.1. Vì sao phải quản lý query cache?

Ngay cả khi PDT đã được dựng lại, người dùng vẫn có thể nhận kết quả query cache cũ nếu cache policy không được liên kết với datagroup phù hợp.

Dùng persist_with ở Explore để gắn cache của truy vấn với datagroup:

~~~lookml
explore: daily_sales {
  persist_with: orders_freshness
}
~~~

Tên datagroup phải khớp với datagroup được định nghĩa trong model.

### 6.2. Dùng chung datagroup cho PDT và Explore

Khi PDT dùng datagroup_trigger và Explore dùng persist_with cùng một datagroup:

- Một tín hiệu nguồn thành công có thể điều khiển PDT refresh.
- Cache query của Explore được vô hiệu hóa theo cùng tín hiệu.
- Sau khi PDT sẵn sàng, truy vấn mới có thể đọc dữ liệu mới.

Đây là cách giữ cho hai lớp persistence dùng cùng một mốc freshness.

### 6.3. Nếu chỉ gắn datagroup cho PDT

PDT có thể được dựng lại nhưng query cache của Explore vẫn có chính sách riêng. Dashboard có thể tiếp tục nhận kết quả cache cho đến khi cache hết hạn hoặc bị invalidated theo chính sách khác.

### 6.4. Nếu chỉ gắn datagroup cho Explore

Cache query được quản lý theo datagroup, nhưng derived table có thể chưa được cấu hình rebuild theo cùng tín hiệu. Nếu Explore dùng PDT cũ, query mới vẫn có thể đọc snapshot cũ.

Do đó hãy xác định rõ persistence ở cả PDT và Explore.

## 7. Phân biệt PDT refresh với dashboard refresh

### 7.1. PDT refresh

PDT refresh tạo lại bảng dẫn xuất trong database. Đây là bước cập nhật dữ liệu đã được materialize.

### 7.2. Query cache invalidation

Cache invalidation khiến kết quả query được tính lại khi truy vấn tiếp theo cần chạy. Nó không tự hiển thị dashboard đang mở trên màn hình.

### 7.3. Dashboard reload

Dashboard cần thực thi truy vấn mới để hiển thị dữ liệu mới. Người dùng có thể phải reload trang hoặc dashboard cần được tải lại theo cơ chế sản phẩm/cấu hình.

### 7.4. Scheduled delivery

Schedule gửi dashboard hoặc Look là cơ chế phân phối nội dung theo thời gian. Nó không thay thế ETL, PDT refresh hoặc cache invalidation.

Một schedule lúc 08:00 chỉ đảm bảo nội dung được xử lý theo lịch đã cấu hình; không đảm bảo dữ liệu nguồn mới nhất đã có nếu pipeline hoặc PDT còn chậm.

## 8. Tạo mốc freshness có thể hiển thị cho người dùng

### 8.1. Phân biệt thời điểm nghiệp vụ và thời điểm nạp

Có thể có hai timestamp:

- source_event_at: thời điểm giao dịch hoặc bản ghi được cập nhật trong hệ thống nghiệp vụ.
- warehouse_loaded_at: thời điểm dữ liệu được nạp thành công vào warehouse.

Hai mốc này khác nhau. Một bản ghi phát sinh lúc 06:10 có thể chỉ được nạp lúc 06:30.

### 8.2. Tạo bảng freshness control

Ví dụ bảng ETL control có:

| pipeline_name | batch_id | completed_at | source_watermark | status |
|---|---:|---|---|---|
| orders | 1041 | 06:00 | 05:58 | SUCCESS |
| orders | 1042 | 06:30 | 06:27 | SUCCESS |
| orders | 1043 | 07:00 | 06:58 | SUCCESS |

Dashboard có thể hiển thị source_watermark hoặc completed_at để người dùng hiểu dữ liệu mới nhất đến đâu.

### 8.3. Định nghĩa Freshness Lag

Freshness lag có thể được tính:

\[
Freshness\ Lag = Current\ Time - Source\ Watermark
\]

Nếu watermark là 06:58 và thời điểm hiện tại là 07:10, freshness lag là 12 phút.

Cần thống nhất:

- Múi giờ của timestamp.
- Đồng hồ hệ thống và database.
- Watermark là event time hay load time.
- Dữ liệu đến muộn có làm lùi watermark không.
- Timestamp có phản ánh batch thành công hay chỉ bản ghi mới nhất.

### 8.4. Hiển thị rõ nhãn

Trên dashboard nên dùng nhãn rõ:

- “Nguồn cập nhật đến: 06:58”.
- “Batch warehouse hoàn tất: 07:00”.
- “PDT cập nhật thành công: 07:08” nếu có nguồn xác thực mốc này.
- “Dashboard truy vấn lúc: 07:10”.

Không gộp tất cả thành “Last Updated: 07:10” nếu đó chỉ là thời điểm dashboard mở.

## 9. Ví dụ timeline và SLA

### 9.1. Timeline minh họa

Giả sử batch Orders thành công lúc 07:00.

| Thời điểm | Sự kiện |
|---|---|
| 07:00 | ETL ghi batch SUCCESS và source watermark |
| 07:03 | Looker kiểm tra SQL trigger và nhận giá trị mới |
| 07:03–07:09 | PDT bắt đầu và hoàn tất rebuild |
| 07:03 | Cache query gắn datagroup được invalidated |
| 07:10 | Người dùng mở dashboard; Explore chạy query mới |
| 07:10 | Dashboard hiển thị dữ liệu sau batch |
| 08:00 | Lịch gửi báo cáo tạo nội dung theo lịch |

Cache invalidation và PDT rebuild có thể bắt đầu gần nhau; thứ tự hoàn tất cụ thể phụ thuộc cơ chế thực thi. Trước khi dashboard query dữ liệu, cần xác nhận PDT đã sẵn sàng.

### 9.2. Freshness lag

Nếu source watermark là 06:58 và dashboard hiển thị lúc 07:10:

\[
07{:}10 - 06{:}58 = 12\ phút
\]

Đây là freshness lag theo event watermark, không phải thời gian PDT rebuild.

### 9.3. Đặt SLA theo từng tầng

Ví dụ SLA vận hành:

| Tầng | Mục tiêu |
|---|---|
| ETL batch | Hoàn tất trong 5 phút sau cửa sổ nạp |
| Datagroup trigger check | Nhận batch mới trong 5 phút |
| PDT rebuild | Hoàn tất trong 10 phút |
| Query cache | Invalidated sau khi datagroup trigger |
| Dashboard | Hiển thị dữ liệu mới trong 2 phút sau PDT sẵn sàng |
| Scheduled delivery | Chạy sau khi các tầng dữ liệu đã đạt SLA |

SLA cần dựa trên năng lực thực tế, không cộng máy móc các giới hạn nếu các bước chạy song song. Ghi rõ điểm bắt đầu và kết thúc của mỗi cam kết.

## 10. Full rebuild và incremental PDT

### 10.1. Full rebuild

Full rebuild tạo lại toàn bộ kết quả PDT từ truy vấn nguồn. Phù hợp khi:

- Dữ liệu không quá lớn.
- Logic có cập nhật hoặc xóa ở bất kỳ kỳ nào.
- Cần kết quả nhất quán từ toàn bộ lịch sử.
- Chi phí rebuild chấp nhận được.

Nhược điểm là có thể tốn thời gian và tài nguyên database.

### 10.2. Incremental PDT

Incremental PDT chỉ bổ sung hoặc làm mới một phần dữ liệu theo khóa thời gian/partition được cấu hình. Nó có thể giảm chi phí với bảng lớn, nhưng cần điều kiện dữ liệu phù hợp và dialect hỗ trợ.

Ví dụ về nguyên tắc:

- Dùng order_date làm incremental key.
- Mỗi lần refresh chỉ xử lý các partition gần đây.
- Chọn offset đủ rộng để bao phủ dữ liệu đến muộn.
- Xác định cách xử lý bản ghi cũ bị sửa hoặc xóa.

### 10.3. Dữ liệu đến muộn

Nếu đơn ngày 01/12 chỉ đến warehouse ngày 05/12, incremental refresh chỉ xử lý ngày mới nhất có thể bỏ sót bản ghi này.

Cần dùng offset hoặc cơ chế backfill để mở lại các partition gần đây. Offset phải dựa trên độ trễ thực tế của nguồn, không chọn tùy tiện.

### 10.4. Bản ghi cũ được sửa

Nếu trạng thái hoặc doanh thu của đơn tháng trước thay đổi, incremental refresh chỉ thêm ngày mới có thể giữ giá trị cũ.

Cần refresh lại partition chứa bản ghi bị sửa hoặc dùng full rebuild theo lịch đối soát.

### 10.5. Bản ghi bị xóa

Nếu bản ghi bị xóa khỏi nguồn, incremental strategy chỉ append dữ liệu mới có thể không loại bản ghi cũ khỏi PDT.

Cần có cơ chế rebuild partition, soft delete hoặc reconciliation. Kiểm tra số dòng và tổng measure sau refresh.

### 10.6. Khi nào không nên dùng incremental?

Không ưu tiên incremental khi:

- Nguồn thường xuyên sửa/xóa dữ liệu lịch sử.
- Không có khóa thời gian đáng tin cậy.
- Dữ liệu đến muộn vượt cửa sổ offset.
- Logic PDT cần tính lại toàn bộ lịch sử.
- Dialect hoặc cấu trúc truy vấn không hỗ trợ đúng.

## 11. Giám sát PDT và cache

### 11.1. Những thông tin cần theo dõi

Tùy quyền và phiên bản Looker, dùng PDT event history, System Activity, log của Looker và monitoring phía database để thu thập:

- Tên PDT.
- Tên connection.
- Thời điểm bắt đầu và kết thúc build.
- Trạng thái thành công/thất bại.
- Thời lượng build.
- SQL hoặc lỗi liên quan.
- Số lần rebuild.
- Datagroup trigger value.
- Cache invalidation và query time nếu có.

Không giả định mọi thông tin đều có sẵn trong một Explore duy nhất. Có thể phải kết hợp System Activity với database logs và ETL control table.

### 11.2. Kiểm tra database

DBA có thể kiểm tra:

- Scratch schema có đủ dung lượng.
- User Looker có quyền cần thiết.
- Query PDT có bị blocking.
- Execution plan và scan.
- CPU, memory, I/O.
- Số PDT cùng rebuild.
- Tài nguyên bị tranh chấp với workload production.

### 11.3. Theo dõi trigger

Lưu lại giá trị SQL trigger theo thời gian. Nếu warehouse batch đã thành công nhưng trigger value không đổi, kiểm tra:

- SQL filter sai pipeline_name.
- Status không được cập nhật SUCCESS.
- MAX trên trường không đơn điệu.
- Datagroup đang trỏ sai connection/schema.
- Query trigger đọc replica chậm.
- Timezone hoặc transaction chưa commit.

### 11.4. Theo dõi cache

Khi người dùng thấy dữ liệu cũ, xác định Explore có dùng persist_with đúng datagroup không. Kiểm tra datagroup trigger đã đổi chưa và query được chạy trước hay sau khi cache invalidated.

Không xóa toàn bộ cache production như bước đầu tiên. Trước tiên xác định chính sách cache, phạm vi ảnh hưởng và nguyên nhân.

## 12. Quy trình điều tra dashboard hiển thị dữ liệu cũ

1. **Ghi nhận phản ánh:** dashboard, user, thời điểm, filter và KPI bị cũ.
2. **Kiểm tra source watermark:** xác nhận batch mới nhất đã thành công.
3. **Kiểm tra warehouse:** đối soát trực tiếp dữ liệu và tổng measure.
4. **Kiểm tra SQL trigger:** chạy query trigger và so sánh giá trị.
5. **Kiểm tra datagroup:** xác nhận trigger đã được nhận diện.
6. **Kiểm tra PDT:** xem build có bắt đầu, hoàn tất hay thất bại.
7. **Kiểm tra cache policy:** xác nhận Explore gắn đúng persist_with.
8. **Chạy query mới:** xác nhận kết quả Explore sau khi PDT sẵn sàng.
9. **Reload dashboard:** xác nhận trang hiển thị kết quả mới.
10. **Kiểm tra schedule:** xác nhận thời điểm gửi sau khi dữ liệu đạt SLA.
11. **Ghi nguyên nhân:** xác định tầng gây trễ và owner.
12. **Theo dõi lần kế tiếp:** xác nhận lỗi không tái diễn.

## 13. Lỗi thường gặp và cách khắc phục

### 13.1. Trigger thay đổi trước khi ETL hoàn tất

Dùng control table chỉ ghi SUCCESS sau khi toàn bộ pipeline hoàn tất và đối soát xong.

### 13.2. Trigger không đổi dù nguồn đã cập nhật

Kiểm tra SQL, marker, status và connection. Không dùng timestamp có độ phân giải thấp hoặc giá trị không đơn điệu nếu nhiều batch có thể cùng marker.

### 13.3. PDT build thất bại

Kiểm tra log, SQL, quyền scratch schema, timeout, database capacity và blocking. Dashboard có thể tiếp tục dùng PDT cũ tùy trạng thái và cấu hình; cần xác nhận rõ thay vì giả định.

### 13.4. PDT mới nhưng dashboard vẫn cũ

Kiểm tra persist_with của Explore, cache policy, thời điểm query và việc dashboard đã reload chưa.

### 13.5. Cache invalidated nhưng PDT chưa sẵn sàng

Datagroup có thể điều khiển cả hai lớp nhưng việc rebuild cần thời gian. Đặt lịch dashboard sau SLA rebuild và kiểm tra trạng thái PDT trước khi phân phối.

### 13.6. Scheduled dashboard gửi dữ liệu cũ

Schedule chỉ điều khiển thời gian tạo/gửi nội dung. Đảm bảo ETL, datagroup, PDT và cache hoàn tất trước giờ schedule.

### 13.7. Incremental PDT bỏ sót bản ghi cũ

Tăng cửa sổ offset, chạy backfill hoặc full rebuild theo chu kỳ đối soát. Xác định chính sách late-arriving và update/delete.

### 13.8. Nhầm source timestamp với load timestamp

Event time phản ánh nghiệp vụ phát sinh; loaded_at phản ánh lúc warehouse nhận dữ liệu. Hiển thị đúng nhãn để người xem không hiểu nhầm.

### 13.9. Đổi timezone làm sai freshness lag

Chuẩn hóa UTC hoặc timezone báo cáo. Đảm bảo ETL, database, Looker và dashboard dùng cách diễn giải thống nhất.

## 14. Thiết kế dashboard minh bạch về độ mới

Một dashboard vận hành nên hiển thị một vùng thông tin freshness nhỏ nhưng rõ:

| Nhãn | Ví dụ |
|---|---|
| Dữ liệu nguồn đến | 06:58, 15/12/2026 |
| Batch warehouse hoàn tất | 07:00, 15/12/2026 |
| PDT build hoàn tất | 07:09, 15/12/2026 |
| Dashboard query lúc | 07:10, 15/12/2026 |
| Freshness lag | 12 phút |

Chỉ hiển thị mốc nào có nguồn xác thực. Nếu không có log PDT build completion, không tự suy ra thời gian này từ batch success.

Cần nêu timezone, ví dụ ICT (UTC+7), để người dùng so sánh với lịch vận hành.

## 15. Bài tập thực hành

Dùng tình huống Orders pipeline chạy mỗi 30 phút. Dashboard Sales Operations cần hiển thị batch thành công gần nhất.

### Bài 1 — Phân biệt các mốc

Giải thích sự khác nhau giữa source watermark, ETL success time, PDT build completion, dashboard query time và scheduled delivery time.

### Bài 2 — Viết datagroup

Viết datagroup orders_freshness dùng SQL trigger lấy batch_id thành công gần nhất từ ops.etl_batch_log và có max_cache_age phù hợp. Giải thích vì sao không chọn batch RUNNING.

### Bài 3 — Gắn trigger cho PDT

Viết derived_table sử dụng datagroup_trigger: orders_freshness. Nêu điều kiện cần có để PDT rebuild thành công.

### Bài 4 — Đồng bộ cache Explore

Viết Explore dùng persist_with: orders_freshness. Giải thích điều gì có thể xảy ra nếu chỉ PDT có trigger mà Explore không dùng cùng datagroup.

### Bài 5 — Tính freshness lag

Source watermark = 06:58; dashboard query time = 07:10. Tính freshness lag và nêu timezone cần thống nhất.

### Bài 6 — Phân tích incremental refresh

Một đơn ngày 01/12 được nạp muộn ngày 05/12. Incremental PDT chỉ xử lý ngày hiện tại. Vì sao đơn bị bỏ sót và cần điều chỉnh gì?

### Bài 7 — Điều tra dashboard cũ

ETL đã thành công, datagroup đã trigger, nhưng dashboard vẫn hiển thị số cũ. Liệt kê các tầng cần kiểm tra theo thứ tự.

### Bài 8 — Xây dựng SLA

Đề xuất SLA cho ETL, trigger check, PDT build, query cache và scheduled delivery. Ghi rõ điểm bắt đầu và kết thúc từng SLA.

## 16. Gợi ý tự đối chiếu

### Bài 1

- Source watermark: dữ liệu nghiệp vụ mới nhất được bao phủ.
- ETL success time: batch warehouse hoàn tất.
- PDT build completion: bảng dẫn xuất đã được dựng xong.
- Dashboard query time: truy vấn phục vụ dashboard được thực thi.
- Scheduled delivery time: báo cáo được tạo/gửi theo lịch.

### Bài 2

~~~lookml
datagroup: orders_freshness {
  sql_trigger:
    SELECT MAX(batch_id)
    FROM ops.etl_batch_log
    WHERE pipeline_name = 'orders'
      AND status = 'SUCCESS' ;;
  max_cache_age: "24 hours"
}
~~~

Batch RUNNING chưa hoàn tất nên không được dùng làm marker. max_cache_age là giá trị fallback cho tuổi cache; điều chỉnh theo SLA thực tế.

### Bài 3

~~~lookml
derived_table: {
  sql:
    SELECT
      order_date,
      region,
      SUM(net_revenue) AS net_revenue
    FROM analytics.orders
    GROUP BY 1, 2 ;;
  datagroup_trigger: orders_freshness
}
~~~

Cần SQL hợp lệ, database user có quyền tạo PDT, scratch schema đủ dung lượng và datagroup tồn tại trong model phù hợp.

### Bài 4

~~~lookml
explore: daily_sales {
  persist_with: orders_freshness
}
~~~

Nếu Explore không dùng cùng datagroup, query cache có thể theo chính sách khác và tiếp tục trả kết quả cũ sau khi PDT đã rebuild, cho đến khi cache hết hạn hoặc bị invalidated.

### Bài 5

07:10 - 06:58 = 12 phút. Hai timestamp cần cùng timezone hoặc được quy đổi về cùng chuẩn trước khi tính.

### Bài 6

Đơn ngày 01/12 nằm ngoài partition/ngày incremental được xử lý ngày 05/12 nên không được thêm vào PDT. Cần mở rộng offset/backfill các ngày gần đây, hoặc rebuild partition chứa ngày 01/12. Nếu dữ liệu cũ thường xuyên thay đổi, cân nhắc full rebuild hoặc reconciliation định kỳ.

### Bài 7

1. Xác nhận source watermark và batch SUCCESS.
2. Chạy lại SQL trigger, xác nhận marker.
3. Kiểm tra datagroup đã nhận trigger.
4. Kiểm tra PDT rebuild thành công và timestamp hoàn tất.
5. Kiểm tra Explore persist_with và cache.
6. Chạy query Explore mới.
7. Reload dashboard.
8. Kiểm tra lịch gửi nếu người dùng xem email hoặc file schedule.

### Bài 8

Ví dụ SLA:

- ETL: batch SUCCESS trong 5 phút sau cửa sổ nạp.
- Trigger check: nhận marker mới trong 5 phút sau SUCCESS.
- PDT: rebuild thành công trong 10 phút sau trigger.
- Query: cache invalidated sau trigger và query mới trả dữ liệu sau khi PDT sẵn sàng.
- Delivery: schedule chạy sau khi các bước dữ liệu đạt SLA.

Phải đo thực tế và xác định rõ SLA tính từ mốc nào; các bước có thể chồng lấn nên không cộng thời lượng một cách máy móc.

## Ghi nhớ để áp dụng

Độ mới dashboard là kết quả của nhiều tầng: dữ liệu nguồn, ETL, datagroup, PDT, query cache, dashboard query và scheduled delivery. Một mốc Last Updated đơn lẻ không đủ để giải thích dữ liệu đang cũ ở đâu.

Dùng control table ghi batch SUCCESS làm tín hiệu đáng tin cậy. Gắn PDT với datagroup_trigger và Explore với persist_with để đồng bộ rebuild và cache invalidation. Sau trigger, vẫn phải đợi PDT build thành công, chạy query mới và reload dashboard. Với incremental PDT, cần xử lý dữ liệu đến muộn, cập nhật và xóa bằng offset, backfill hoặc full rebuild.

Trước khi phát hành, hãy xác nhận: **batch nguồn đã SUCCESS chưa? trigger marker đã đổi chưa? PDT đã build thành công chưa? cache Explore có cùng datagroup không? dashboard đã query sau refresh chưa? schedule có chạy sau SLA không? freshness timestamp có đúng timezone và đúng ý nghĩa không?**
