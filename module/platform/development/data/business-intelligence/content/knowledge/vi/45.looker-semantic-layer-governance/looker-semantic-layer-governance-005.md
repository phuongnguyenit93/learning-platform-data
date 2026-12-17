# Chọn datagroup để đồng bộ bộ nhớ đệm với lịch nạp dữ liệu

Trong **Business Intelligence (BI)**, dữ liệu bán hàng có thể được nạp theo lịch mỗi ngày, trong khi người dùng Looker truy vấn và xem dashboard liên tục. Nếu Looker tiếp tục dùng kết quả truy vấn cũ sau khi warehouse đã có dữ liệu mới, báo cáo sẽ bị trễ. Ngược lại, nếu cache bị làm mới khi pipeline mới nạp được một phần dữ liệu, người dùng có thể nhìn thấy số liệu chưa hoàn chỉnh.

Trong Looker, **datagroup** là cơ chế gom chính sách cache và thời điểm làm mới Persistent Derived Table (PDT) theo một tín hiệu chung. Datagroup không chạy thay pipeline ETL và không tự nạp dữ liệu vào warehouse. Nó giúp Looker nhận biết khi dữ liệu nguồn đã đến một trạng thái cần làm mới cache hoặc PDT.

Bài học thuộc chương **Quản trị lớp ngữ nghĩa Looker** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là chọn datagroup để đồng bộ bộ nhớ đệm với lịch nạp dữ liệu, dùng **sql_trigger** hoặc **interval_trigger** đúng tình huống, gắn datagroup vào Explore và PDT, rồi kiểm tra độ mới của dữ liệu sau refresh.

Sau bài học, bạn có thể:

- Giải thích vai trò của datagroup trong quản trị cache và PDT.
- Phân biệt sql_trigger với interval_trigger.
- Thiết kế trigger dựa trên marker hoàn tất batch của ETL.
- Dùng persist_with để gắn chính sách cache cho Explore.
- Dùng datagroup_trigger để đồng bộ việc rebuild PDT.
- Phân biệt cache invalidation với nạp dữ liệu và rebuild PDT.
- Xử lý batch đến muộn, batch lỗi, backfill và thay đổi dữ liệu lịch sử.
- Kiểm tra chuỗi thời gian từ lúc ETL hoàn tất đến lúc dashboard hiển thị dữ liệu mới.

## 1. Datagroup giải quyết vấn đề gì?

Một dashboard thường đọc dữ liệu qua nhiều lớp:

1. Hệ thống nguồn phát sinh giao dịch.
2. Pipeline ETL/ELT nạp và biến đổi dữ liệu vào warehouse.
3. Looker truy vấn warehouse qua Explore.
4. Looker có thể lưu kết quả truy vấn trong cache.
5. Explore có thể sử dụng PDT để phục vụ truy vấn.

Nếu dữ liệu warehouse thay đổi nhưng cache chưa hết hạn, Looker có thể trả về kết quả cũ. Nếu PDT chưa được rebuild, Explore có thể vẫn đọc bảng trung gian được tạo từ dữ liệu của batch trước.

Datagroup cung cấp một tín hiệu để Looker biết khi nào một nhóm kết quả cần được làm mới. Khi trigger thay đổi hoặc đến kỳ:

- Cache của các Explore được gắn với datagroup được đánh dấu cần làm mới.
- Các PDT dùng datagroup đó làm persistence trigger được đưa vào quy trình rebuild.
- Những truy vấn tiếp theo có thể dùng dữ liệu mới sau khi các bước cập nhật hoàn tất.

Datagroup **không**:

- Khởi chạy job ETL hoặc điều khiển lịch nạp dữ liệu nguồn.
- Bảo đảm dữ liệu warehouse đã đầy đủ nếu trigger được thiết kế sai.
- Sửa bản ghi trùng, thiếu hoặc sai trong nguồn.
- Bảo đảm dashboard đổi ngay đúng giây ETL hoàn tất; Looker kiểm tra trigger theo chu kỳ của cơ chế quản lý persistence.

## 2. Tình huống thực hành: nạp dữ liệu bán hàng hằng ngày

Toàn bộ tên pipeline, thời gian và số liệu dưới đây là **giả định để học**.

Một doanh nghiệp nạp dữ liệu bán hàng vào warehouse theo lịch:

| Công việc | Lịch dự kiến | Kết quả |
|---|---|---|
| Trích xuất giao dịch | Hằng ngày, bắt đầu 05:00 | Dữ liệu nguồn của ngày trước |
| Nạp bảng Orders và Order Items | Sau khi trích xuất | Bảng fact được cập nhật |
| Kiểm tra và công bố mart | Sau khi nạp xong | Batch được đánh dấu SUCCESS |
| Looker cập nhật cache/PDT | Sau khi nhận trigger | Explore dùng dữ liệu mới |

Giả sử pipeline sales_mart chỉ được đánh dấu hoàn tất sau khi cả Orders, Order Items và bảng mục tiêu đã nạp, kiểm tra và commit thành công. Thời điểm hoàn tất có thể là 06:20, 06:45 hoặc muộn hơn tùy khối lượng dữ liệu.

Dashboard cần hiển thị doanh thu đến hết ngày trước đó. Vì thời gian ETL hoàn tất có thể thay đổi, nhóm BI muốn Looker làm mới sau khi mart đã được công bố, không chỉ dựa vào giờ 06:00.

### 2.1. Các mốc cần phân biệt

- **Scheduled start:** thời điểm pipeline bắt đầu.
- **Load completed:** dữ liệu đã được nạp và kiểm tra.
- **Publish marker:** bảng kiểm soát ghi nhận batch đã sẵn sàng cho BI.
- **Datagroup detected:** Looker phát hiện giá trị trigger thay đổi.
- **PDT rebuilt:** các PDT gắn với datagroup được tạo lại khi cần.
- **Query cache invalidated:** kết quả truy vấn cũ không còn được dùng theo chính sách datagroup.
- **Dashboard queried again:** lần truy vấn tiếp theo lấy dữ liệu mới.

Không gộp tất cả mốc này thành một khái niệm “refresh”. Một pipeline thành công chưa chứng minh cache đã hết hiệu lực; cache bị invalidated cũng không có nghĩa bảng nguồn vừa được nạp.

## 3. Chọn loại trigger cho datagroup

Looker thường dùng một trong hai cách để xác định khi nào datagroup được kích hoạt:

| Loại trigger | Cách hoạt động | Khi phù hợp |
|---|---|---|
| sql_trigger | Chạy câu SQL và so sánh giá trị trả về với lần kiểm tra trước. Khi giá trị thay đổi, datagroup được kích hoạt. | Có watermark, batch ID hoặc marker hoàn tất từ hệ thống ETL. |
| interval_trigger | Kích hoạt theo khoảng thời gian định kỳ. | Dữ liệu thay đổi theo chu kỳ cố định và không có marker hoàn tất đáng tin cậy. |

### 3.1. Ưu tiên SQL trigger khi cần đồng bộ theo trạng thái nạp

Nếu pipeline có bảng kiểm soát, hãy dùng sql_trigger để đọc batch đã hoàn tất. Khi ETL công bố batch mới, giá trị trả về thay đổi và Looker nhận biết cần làm mới.

Ưu điểm:

- Gắn thời điểm làm mới với trạng thái dữ liệu đã sẵn sàng.
- Không làm mới chỉ vì đồng hồ đã đến một giờ cố định trong khi ETL còn chạy.
- Có thể xử lý batch đến muộn mà không cần đổi lịch Looker.
- Có thể đồng bộ nhiều Explore và PDT theo cùng một tín hiệu.

### 3.2. Dùng interval trigger khi chu kỳ đủ ổn định

Nếu dữ liệu được cập nhật đều theo chu kỳ và không có bảng kiểm soát batch, có thể dùng:

```lookml
datagroup: sales_daily_refresh {
  interval_trigger: "24 hours"
}
```

Khoảng thời gian trên có nghĩa datagroup được kích hoạt định kỳ theo chu kỳ 24 giờ. Nó không có nghĩa Looker biết ETL đã hoàn tất, cũng không bảo đảm trigger luôn chạy đúng 06:00 sau mỗi lần nạp.

Nếu ETL có thể chậm hoặc thất bại, interval trigger có thể làm cache/PDT hết hạn trước khi dữ liệu mới sẵn sàng. Trong trường hợp đó, SQL trigger dựa trên trạng thái hoàn tất thường phù hợp hơn.

### 3.3. Không chọn trigger chỉ theo thói quen

Trước khi quyết định, trả lời:

- Pipeline có phát ra batch ID hoặc watermark hoàn tất không?
- Dữ liệu có được công bố nguyên tử sau khi tất cả bước kiểm tra thành công không?
- Có dữ liệu đến muộn hoặc backfill không?
- Nhiều Explore/PDT có cần cập nhật cùng lúc không?
- Nếu ETL thất bại, người dùng nên tiếp tục xem dữ liệu cũ hay xem một tập dữ liệu đang cập nhật dở?

Loại trigger phải phản ánh cách dữ liệu thực sự được công bố.

## 4. Thiết kế SQL trigger dựa trên batch hoàn tất

Một cách đáng tin cậy là tạo bảng kiểm soát batch ở warehouse. Ví dụ:

| pipeline_name | batch_id | status | completed_at |
|---|---:|---|---|
| sales_mart | 2026121301 | SUCCESS | 2026-12-13 06:20:00 |
| sales_mart | 2026121401 | RUNNING | NULL |

batch_id trong ví dụ là số tăng dần. Bản ghi SUCCESS chỉ được ghi sau khi các bảng mart đã nạp và kiểm tra thành công.

### 4.1. Câu SQL cho trigger

```sql
SELECT COALESCE(MAX(batch_id), 0)
FROM analytics.etl_batch_control
WHERE pipeline_name = 'sales_mart'
  AND status = 'SUCCESS'
```

Truy vấn trả về một giá trị duy nhất:

- Khi batch mới đang RUNNING, giá trị vẫn là batch thành công trước đó.
- Khi batch mới chuyển thành SUCCESS, giá trị MAX(batch_id) thay đổi.
- Looker phát hiện giá trị mới trong lần kiểm tra trigger tiếp theo.

Trong triển khai thực tế, tên bảng, cột và cú pháp cần phù hợp với database. Truy vấn trigger phải trả về một giá trị ổn định, có thể so sánh giữa các lần kiểm tra.

### 4.2. Vì sao không chỉ dùng MAX(order_date)?

Giả sử ngày 13/12 có một giao dịch cũ được gửi đến muộn, mang order_date là 10/12. Nếu bảng đã có giao dịch ngày 13/12, MAX(order_date) có thể không thay đổi, dù dữ liệu đã được cập nhật.

Tương tự, dùng MAX(updated_at) trên bảng đang được nạp có thể thay đổi ngay giữa batch, khiến Looker nhận trigger khi các bảng khác chưa hoàn tất.

Marker hoàn tất batch tránh hai vấn đề này nếu hệ thống ETL chỉ công bố marker sau khi toàn bộ dữ liệu liên quan đã sẵn sàng.

### 4.3. Điều kiện để trigger đáng tin cậy

- Batch ID tăng dần hoặc giá trị trigger có quy tắc thay đổi rõ ràng.
- Chỉ batch đã hoàn tất mới được tính vào kết quả.
- Marker được cập nhật sau khi dữ liệu mart đã commit và có thể đọc từ connection Looker.
- Nếu nhiều nguồn đầu vào, marker chỉ được công bố sau khi tất cả nguồn bắt buộc hoàn tất.
- Batch lỗi không được đánh dấu thành công.
- Backfill hoặc sửa dữ liệu lịch sử cũng phải tạo marker hoàn tất mới.

Nếu batch_id không tăng dần, hãy dùng một watermark khác có thứ tự ổn định, chẳng hạn số thứ tự lần công bố. Không dùng UUID ngẫu nhiên với phép MAX nếu giá trị không biểu diễn thứ tự batch.

## 5. Khai báo datagroup trong LookML

Datagroup được khai báo trong model file. Ví dụ:

```lookml
datagroup: sales_data_refresh {
  sql_trigger:
    SELECT COALESCE(MAX(batch_id), 0)
    FROM analytics.etl_batch_control
    WHERE pipeline_name = 'sales_mart'
      AND status = 'SUCCESS' ;;
}
```

Tên sales_data_refresh là tên datagroup dùng để tham chiếu ở Explore hoặc PDT. Phần SQL phải được kiểm tra trên đúng connection của model.

### 5.1. Thêm max_cache_age khi cần giới hạn tuổi cache

Có thể khai báo thêm giới hạn tuổi cache:

```lookml
datagroup: sales_data_refresh {
  sql_trigger:
    SELECT COALESCE(MAX(batch_id), 0)
    FROM analytics.etl_batch_control
    WHERE pipeline_name = 'sales_mart'
      AND status = 'SUCCESS' ;;

  max_cache_age: "26 hours"
}
```

max_cache_age đặt giới hạn tuổi tối đa cho kết quả query cache gắn với datagroup. Đây là lớp dự phòng cho cache nếu tín hiệu SQL chưa thay đổi trong khoảng thời gian dài.

Không xem max_cache_age là bằng chứng ETL đã thành công. Nếu nguồn đang ở trạng thái nạp dở, việc cache hết tuổi có thể khiến truy vấn đọc dữ liệu chưa hoàn chỉnh. Chỉ dùng giới hạn này khi quy trình publish dữ liệu bảo đảm người đọc không nhìn thấy trạng thái trung gian hoặc khi chủ sở hữu chấp nhận rõ hành vi dự phòng.

## 6. Gắn datagroup với Explore bằng persist_with

Datagroup cần được gắn với Explore để Looker biết cache truy vấn nào phải được đồng bộ theo tín hiệu này.

Ví dụ trong model file:

```lookml
explore: sales {
  persist_with: sales_data_refresh
}
```

Khi datagroup được kích hoạt:

- Cache query của Explore sales gắn với datagroup được đánh dấu hết hiệu lực.
- Truy vấn tiếp theo có thể chạy lại trên dữ liệu mới.
- Các dashboard sử dụng Explore này sẽ nhận kết quả mới khi truy vấn lại.

persist_with là chính sách cache cho Explore. Nó không có nghĩa mỗi lần trigger sẽ khởi chạy lại ETL, cũng không tự bảo đảm mọi dashboard đang mở sẽ tự tải lại ngay lập tức.

### 6.1. Chọn phạm vi áp dụng

Nếu chỉ Explore bán hàng phụ thuộc pipeline sales_mart, gắn datagroup ở Explore đó giúp phạm vi invalidation rõ ràng.

Nếu nhiều Explore cùng phụ thuộc một mart và cần cùng chính sách, có thể dùng persist_with ở cấp model khi phù hợp. Trước khi áp dụng rộng, xác nhận tất cả Explore trong model thực sự phụ thuộc cùng tín hiệu dữ liệu.

Không gắn một datagroup bán hàng cho Explore tài chính hoặc nhân sự nếu các nguồn đó có lịch nạp khác nhau.

## 7. Gắn datagroup với PDT bằng datagroup_trigger

Nếu Explore sử dụng Persistent Derived Table, cần cấu hình persistence của PDT. Ví dụ:

```lookml
view: sales_summary {
  derived_table: {
    sql:
      SELECT
        order_date,
        region,
        SUM(net_sales) AS total_sales
      FROM analytics.sales_mart
      GROUP BY order_date, region ;;

    datagroup_trigger: sales_data_refresh
  }

  dimension_group: order_date {
    type: time
    timeframes: [date, month, quarter]
    sql: order_date ;;
  }

  dimension: region {
    type: string
    sql: region ;;
  }

  measure: total_sales {
    type: sum
    sql: total_sales ;;
  }
}
```

Khi sales_data_refresh được kích hoạt, PDT dùng datagroup_trigger này được đưa vào quy trình rebuild. Sau khi PDT được tạo lại thành công, truy vấn có thể đọc phiên bản mới.

### 7.1. persist_with và datagroup_trigger khác nhau

| Thành phần | Áp dụng cho | Tác dụng |
|---|---|---|
| persist_with | Model hoặc Explore | Gắn chính sách datagroup với query cache. |
| datagroup_trigger | derived_table của PDT | Dùng datagroup làm điều kiện persistence/rebuild cho PDT. |
| max_cache_age | Datagroup | Giới hạn tuổi query cache gắn với datagroup. |
| interval_trigger | Datagroup | Kích hoạt theo chu kỳ thời gian. |
| sql_trigger | Datagroup | Kích hoạt khi giá trị SQL trigger thay đổi. |

Một datagroup có thể được dùng để đồng bộ cache Explore và một hoặc nhiều PDT phụ thuộc cùng dữ liệu. Cần cân nhắc tải warehouse nếu nhiều PDT lớn cùng rebuild khi một trigger thay đổi.

### 7.2. Không nhầm datagroup_trigger với persist_for

persist_for đặt thời gian tồn tại của PDT theo thời lượng. datagroup_trigger gắn việc rebuild PDT với trạng thái của một datagroup.

Nếu mục tiêu là rebuild sau khi pipeline công bố batch mới, datagroup trigger thường diễn tả đúng quan hệ phụ thuộc dữ liệu hơn một khoảng thời gian cố định. Tránh khai báo nhiều chính sách persistence mâu thuẫn trên cùng một derived table; chọn cơ chế phù hợp với yêu cầu cập nhật.

## 8. Đồng bộ lịch ETL với cache và PDT

```text
Nguồn giao dịch
      |
      v
ETL bắt đầu nạp
      |
      v
Nạp và kiểm tra tất cả bảng mart
      |
      v
Commit dữ liệu hoàn chỉnh
      |
      v
Ghi batch_id = SUCCESS vào bảng kiểm soát
      |
      v
Looker kiểm tra sql_trigger
      |
      v
Datagroup được kích hoạt
      |
      +------------------------------+
      |                              |
      v                              v
Invalidate query cache          Rebuild PDT
      |                              |
      +---------------+--------------+
                      |
                      v
              Truy vấn/dashboard
              đọc dữ liệu mới
```

Các bước cần phối hợp:

1. Nhóm dữ liệu thống nhất giờ bắt đầu và điều kiện hoàn tất pipeline.
2. Pipeline nạp tất cả bảng mà Explore/PDT phụ thuộc.
3. Pipeline chạy kiểm tra chất lượng và đối soát số liệu.
4. Pipeline commit dữ liệu đã công bố.
5. Pipeline ghi batch marker thành công.
6. Looker phát hiện giá trị SQL trigger thay đổi.
7. Cache được invalidated và PDT liên quan được rebuild.
8. Nhóm BI kiểm tra dashboard sau khi các bước persistence hoàn tất.

Trigger được kiểm tra theo chu kỳ của Looker, nên có thể có khoảng trễ giữa thời điểm ETL ghi marker và thời điểm datagroup được phát hiện. Không thiết kế SLA với giả định hai sự kiện xảy ra đồng thời.

## 9. Xử lý batch đến muộn, lỗi và backfill

### 9.1. Batch hoàn tất muộn

Nếu ETL dự kiến xong lúc 06:20 nhưng thực tế hoàn tất 07:10, marker chỉ đổi sau 07:10. SQL trigger giúp Looker đợi tín hiệu hoàn tất thay vì kích hoạt chỉ vì đồng hồ đã đến 06:20.

Trong khoảng chờ, dashboard có thể vẫn hiển thị dữ liệu của batch thành công gần nhất. Cần thể hiện thời điểm dữ liệu cập nhật gần nhất để người dùng biết phạm vi hiện tại.

### 9.2. Batch thất bại

Nếu batch thất bại:

- Không ghi trạng thái SUCCESS.
- Không thay đổi giá trị trigger thành công.
- Cache cũ tiếp tục được sử dụng theo chính sách hiện hành.
- Ghi nhận trạng thái pipeline và thông báo cho người phụ trách dữ liệu.

Không chuyển marker thành công chỉ để ép Looker làm mới. Việc đó có thể khiến dashboard đọc dữ liệu dở dang.

### 9.3. Backfill dữ liệu lịch sử

Một batch backfill có thể sửa doanh thu của tháng cũ mà không thay đổi ngày giao dịch lớn nhất. Vì vậy, trigger dựa trên MAX(order_date) có thể bỏ lỡ thay đổi.

Sau khi backfill hoàn tất và được công bố, hãy ghi batch ID hoặc publish sequence mới để datagroup phát hiện thay đổi. Kiểm tra các PDT và dashboard sử dụng dữ liệu lịch sử đó.

### 9.4. Nhiều nguồn phụ thuộc

Nếu mart bán hàng cần Orders, Returns và Exchange Rates, marker chỉ nên chuyển sang thành công khi cả ba nguồn đã hoàn tất và các bước biến đổi cần thiết đã commit. Nếu chỉ chờ Orders, Looker có thể rebuild PDT trong khi Returns hoặc Exchange Rates vẫn là dữ liệu cũ.

## 10. Kiểm tra datagroup trong môi trường Looker

Sau khi khai báo LookML:

1. Chạy kiểm tra cú pháp/validation LookML để phát hiện tên datagroup hoặc tham chiếu sai.
2. Xác nhận SQL trigger chạy được trên connection của model và trả về một giá trị.
3. Kiểm tra giá trị trigger trước và sau một batch thành công.
4. Xác nhận batch đang chạy hoặc thất bại không làm giá trị trigger thay đổi.
5. Kiểm tra Explore có persist_with đúng datagroup.
6. Kiểm tra PDT có datagroup_trigger đúng datagroup.
7. Theo dõi trạng thái rebuild và lỗi SQL của PDT trong khu vực quản lý PDT của Looker.
8. Chạy lại Explore sau khi cache được invalidated và PDT đã sẵn sàng.
9. Đối soát số liệu với warehouse và ghi nhận thời điểm hoàn tất.

### 10.1. Bảng theo dõi vận hành

| Mốc | Ví dụ thời gian | Bằng chứng cần có |
|---|---|---|
| ETL start | 05:00 | Log pipeline |
| Data load complete | 06:45 | Log nạp và kiểm tra chất lượng |
| Publish marker | 06:47 | Batch ID/status SUCCESS |
| Datagroup detected | Sau lần kiểm tra tiếp theo | Trạng thái datagroup |
| PDT rebuild complete | Sau khi rebuild thành công | Trạng thái PDT |
| Dashboard query | Sau các bước trên | Thời điểm dữ liệu hiển thị |

Thời gian trên chỉ là ví dụ. Khi vận hành, ghi nhận thời gian thực tế để đo độ trễ từ publish marker đến khi người dùng có thể xem dữ liệu mới.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dashboard vẫn hiển thị dữ liệu cũ | Trigger chưa thay đổi hoặc Explore chưa gắn đúng persist_with. | Kiểm tra marker, giá trị SQL và cấu hình Explore. |
| Cache bị làm mới khi ETL chưa xong | Trigger dựa trên giờ cố định hoặc watermark thay đổi giữa batch. | Chuyển sang marker hoàn tất sau commit. |
| Datagroup không kích hoạt | SQL trigger trả cùng giá trị, query lỗi hoặc batch marker chưa được ghi. | Chạy SQL trên connection, kiểm tra log và trạng thái batch. |
| PDT không rebuild | Derived table chưa gắn datagroup_trigger, PDT persistence chưa hoạt động hoặc rebuild lỗi. | Kiểm tra LookML, cấu hình PDT và log rebuild. |
| PDT rebuild quá thường xuyên | Trigger thay đổi nhiều lần trong một batch hoặc nhiều datagroup nhỏ không cần thiết. | Chỉ công bố marker một lần sau khi mart hoàn tất. |
| Cache refresh nhưng số liệu vẫn cũ | Warehouse chưa có dữ liệu mới hoặc Explore đọc bảng khác. | Kiểm tra nguồn, connection, SQL của view và PDT. |
| Backfill không làm mới dashboard | Trigger dùng MAX(order_date) không thay đổi. | Dùng publish batch ID hoặc watermark cập nhật sau backfill. |
| Cache hết hạn trong lúc dữ liệu dở dang | max_cache_age quá ngắn hoặc publish không nguyên tử. | Điều chỉnh chính sách cache và bảo đảm nguồn chỉ công bố dữ liệu hoàn chỉnh. |
| Rebuild đồng loạt gây tải lớn | Nhiều PDT lớn dùng chung datagroup. | Rà soát phụ thuộc, thời lượng rebuild và khả năng warehouse. |
| Người dùng không biết dữ liệu đã cũ | Không hiển thị thời điểm cập nhật hoặc trạng thái pipeline. | Thêm thông tin freshness vào dashboard và hướng dẫn khi batch lỗi. |

## 12. Bài tập thực hành

Một doanh nghiệp nạp dữ liệu sales_mart mỗi ngày. Pipeline bắt đầu lúc 05:00 và có thể hoàn tất trong khoảng 06:20–07:15. Bảng kiểm soát analytics.etl_batch_control có các trường:

- pipeline_name
- batch_id (số nguyên tăng dần)
- status (RUNNING, SUCCESS, FAILED)
- completed_at

Chỉ ghi SUCCESS sau khi Orders, Order Items và sales mart đã nạp, kiểm tra và commit hoàn tất. Explore sales và PDT sales_summary cùng phụ thuộc mart này.

Tự giải trước khi xem đáp án:

1. Chọn sql_trigger hay interval_trigger cho trường hợp này và giải thích.
2. Viết SQL trigger lấy batch thành công mới nhất của pipeline sales_mart.
3. Khai báo datagroup sales_data_refresh trong LookML.
4. Gắn datagroup với Explore sales.
5. Gắn datagroup với PDT sales_summary.
6. Giải thích chuyện gì xảy ra khi batch mới đang RUNNING.
7. Giải thích chuyện gì xảy ra khi batch mới FAILED.
8. Nêu cách trigger nhận biết một lần backfill dữ liệu lịch sử.
9. Phân biệt persist_with, datagroup_trigger và max_cache_age.
10. Liệt kê bằng chứng cần kiểm tra trước khi xác nhận dashboard đã dùng dữ liệu mới.

### Đáp án tự đối chiếu

1. Chọn sql_trigger vì pipeline có batch ID và trạng thái SUCCESS được ghi sau khi dữ liệu đã công bố; interval không biết ETL hoàn tất lúc nào.
2. Dùng SELECT COALESCE(MAX(batch_id), 0) FROM analytics.etl_batch_control WHERE pipeline_name = 'sales_mart' AND status = 'SUCCESS'.
3. Khai báo datagroup: sales_data_refresh với SQL trên trong model file.
4. Thêm persist_with: sales_data_refresh vào Explore sales.
5. Thêm datagroup_trigger: sales_data_refresh trong derived_table của sales_summary.
6. Khi batch là RUNNING, truy vấn chỉ thấy batch SUCCESS trước đó nên giá trị trigger chưa đổi.
7. Batch FAILED không được đưa vào kết quả SQL; datagroup không được kích hoạt bởi batch thất bại.
8. Sau khi backfill hoàn tất, ghi một batch ID/publish sequence thành công mới để SQL trigger trả giá trị mới.
9. persist_with gắn chính sách cache cho Explore; datagroup_trigger gắn persistence/rebuild với PDT; max_cache_age đặt tuổi tối đa cho query cache.
10. Kiểm tra log ETL, marker SUCCESS, giá trị SQL trigger, trạng thái datagroup, trạng thái PDT, cache và kết quả đối soát trên dashboard.

## 13. Checklist trước khi đưa datagroup vào vận hành

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Phụ thuộc dữ liệu** | Liệt kê tất cả bảng nguồn và mart mà Explore/PDT sử dụng. |
| **Trigger** | Chọn SQL theo publish marker hoặc interval theo chu kỳ thực tế. |
| **SQL trigger** | Trả một giá trị ổn định; chỉ thay đổi sau khi batch hoàn tất. |
| **Batch failure** | Batch RUNNING/FAILED không được phát tín hiệu SUCCESS. |
| **Backfill** | Có publish marker mới sau khi sửa dữ liệu lịch sử. |
| **Explore cache** | persist_with trỏ đúng datagroup. |
| **PDT** | datagroup_trigger trỏ đúng datagroup và rebuild thành công. |
| **Cache age** | max_cache_age được dùng có chủ đích, không thay thế kiểm tra trạng thái ETL. |
| **Tải hệ thống** | Đánh giá số lượng và thời gian rebuild PDT dùng chung datagroup. |
| **Freshness** | Có thể xác định thời điểm dữ liệu được công bố và thời điểm Looker cập nhật. |
| **Đối soát** | Measure trên Explore khớp warehouse sau refresh. |
| **Bàn giao** | Có chủ sở hữu pipeline, datagroup, Explore/PDT và quy trình xử lý lỗi. |

**Ghi nhớ:** Datagroup đồng bộ cache và PDT theo một tín hiệu làm mới chung; nó không thay thế ETL. Khi có marker hoàn tất đáng tin cậy, dùng sql_trigger để Looker chỉ nhận batch đã công bố. Gắn persist_with cho Explore và datagroup_trigger cho PDT cần rebuild. Kiểm tra cả batch lỗi, dữ liệu đến muộn, backfill và thời gian rebuild trước khi xác nhận dashboard đã hiển thị dữ liệu mới.
