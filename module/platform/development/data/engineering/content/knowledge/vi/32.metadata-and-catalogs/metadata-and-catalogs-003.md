# Quản lý glossary, định nghĩa chỉ số và thuật ngữ theo miền

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **business glossary**, **data dictionary**, **data catalog** và lớp định nghĩa chỉ số (semantic/metrics layer).
2. Xây dựng bộ thuật ngữ có ranh giới rõ ràng theo **miền nghiệp vụ (domain)**, có chủ sở hữu, ví dụ, quy tắc bao gồm/loại trừ và liên kết tới tài sản dữ liệu.
3. Viết một **metric contract** mô tả chính xác mẫu số, tử số, grain, khoảng thời gian, múi giờ, bộ lọc, nguồn dữ liệu và quy tắc làm mới.
4. Thiết kế quy trình đề xuất, phê duyệt, phiên bản hóa và ngừng sử dụng thuật ngữ/chỉ số.
5. Gắn các định nghĩa nghiệp vụ với mô hình lakehouse, pipeline batch/stream, dbt, Spark, data catalog, kiểm thử chất lượng và lineage.

Trong phạm vi **DATA_ENGINEERING**, metadata và catalog là cầu nối giữa việc thiết kế kho dữ liệu/lakehouse với cách người dùng hiểu dữ liệu. Một pipeline có thể nạp và biến đổi dữ liệu chính xác về mặt kỹ thuật nhưng vẫn tạo ra hai báo cáo bất đồng nếu hai nhóm hiểu khác nhau về “khách hàng hoạt động”, “đơn thành công” hoặc “doanh thu”. Glossary và metric contract giúp đưa những quyết định ngữ nghĩa này thành tài sản có thể kiểm soát, kiểm thử và truy vết trong hoạt động DataOps.

## 1. Bốn khái niệm thường bị nhầm lẫn

| Thành phần | Trả lời câu hỏi | Đối tượng điển hình | Ví dụ |
| --- | --- | --- | --- |
| **Business glossary** | “Thuật ngữ này có nghĩa gì trong nghiệp vụ?” | Khái niệm, định nghĩa, từ đồng nghĩa, owner, domain | “Yêu cầu đặt thuê” là yêu cầu do khách tạo, chưa chắc đã được chấp nhận |
| **Data dictionary** | “Trường dữ liệu này lưu gì và có kiểu nào?” | Cột, kiểu dữ liệu, nullable, mã trạng thái, ràng buộc | Cột booking_request_id là chuỗi định danh duy nhất |
| **Data catalog** | “Tài sản dữ liệu nằm ở đâu, ai quản lý và dùng thế nào?” | Dataset, bảng, cột, dashboard, pipeline, quyền truy cập, lineage | Bảng mart.fct_booking_request do đội Booking sở hữu |
| **Semantic/metrics layer** | “Chỉ số được tính từ dữ liệu bằng công thức và quy tắc nào?” | Measure, metric, dimension, grain, filter, join | Tỷ lệ yêu cầu đặt thuê được xác nhận trong 7 ngày |

**Glossary định nghĩa ý nghĩa; catalog ghi nhận và liên kết tài sản; metric contract chốt cách tính; data dictionary mô tả cấu trúc vật lý.** Chúng bổ trợ nhau, không nên thay thế lẫn nhau bằng một bảng Excel chỉ có cột “Tên” và “Mô tả”.

Ví dụ, trường status = 'CONFIRMED' trong hệ thống vận hành có thể là trạng thái **hiện tại** của yêu cầu. Chỉ số “đã từng được xác nhận trong 7 ngày” lại cần thời điểm xảy ra sự kiện xác nhận đầu tiên. Cùng một từ “xác nhận” nhưng cần ghi rõ dữ liệu nào chứng minh được định nghĩa.

## 2. Thiết kế glossary theo miền nghiệp vụ

### 2.1. Xác định miền và ranh giới

Miền nghiệp vụ là phạm vi có quy tắc, quy trình, người chịu trách nhiệm và ngôn ngữ chuyên môn tương đối ổn định. Trong ví dụ giả định về một nền tảng đặt thuê, có thể có:

| Miền | Khái niệm được sở hữu | Khái niệm dễ bị nhầm với miền khác |
| --- | --- | --- |
| **Booking** | Yêu cầu đặt thuê, xác nhận đặt thuê, hủy đặt thuê | Xác nhận đặt thuê khác hoàn tất thanh toán |
| **Payments** | Giao dịch thanh toán, ủy quyền, thu tiền, hoàn tiền | “Thanh toán thành công” có thể nói đến captured hay settled |
| **Listings** | Tin đăng, trạng thái hiển thị, khả dụng | Tin đang hiển thị không đồng nghĩa còn chỗ |
| **Customer** | Tài khoản, khách hàng, khách hàng hoạt động | Người đăng nhập không nhất thiết đã đặt thuê |

Một thuật ngữ nên có **domain chịu trách nhiệm chính**. Thuật ngữ dùng chung giữa nhiều miền được tham chiếu bằng cùng mã định danh hoặc được mô tả bằng quan hệ “liên quan đến”, “là tập con của”, “khác với”. Không tạo các bản sao cùng tên với nghĩa khác nhau mà thiếu namespace.

Chẳng hạn, Booking có thể định nghĩa **booking.confirmed_request** còn Payments định nghĩa **payments.captured_transaction**. Một yêu cầu đã xác nhận chưa nhất thiết có giao dịch thu tiền thành công. Nếu công ty cần khái niệm tổng hợp “đơn đủ điều kiện ghi nhận doanh thu”, phải giao rõ domain owner và điều kiện kết hợp hai khái niệm.

### 2.2. Một bản ghi glossary tối thiểu

| Thuộc tính | Ý nghĩa cần ghi rõ |
| --- | --- |
| **term_id** | Mã bền vững, có namespace theo domain; không tái sử dụng mã cho nghĩa khác |
| **preferred_name** | Tên chuẩn dùng trong báo cáo, họp và tài liệu |
| **definition** | Định nghĩa nghiệp vụ, đủ để quyết định một trường hợp có thuộc khái niệm hay không |
| **domain / owner / steward** | Miền sở hữu, người phê duyệt ý nghĩa, người vận hành hồ sơ |
| **includes / excludes** | Trường hợp được tính hoặc bị loại, nhất là các ngoại lệ |
| **synonyms / related_terms** | Từ đồng nghĩa, tên cũ, thuật ngữ liên quan; phân biệt rõ đồng nghĩa với gần nghĩa |
| **authoritative_source** | Sự kiện, bảng hoặc hệ thống đáng tin cậy chứng minh khái niệm |
| **sensitivity / access** | Mức nhạy cảm và lưu ý truy cập nếu liên quan dữ liệu cá nhân |
| **status / version / effective_from** | Trạng thái xét duyệt, phiên bản và thời điểm định nghĩa bắt đầu có hiệu lực |
| **examples / counterexamples** | Tình huống thuộc và không thuộc định nghĩa |

Ví dụ hồ sơ độc lập với cú pháp của một công cụ catalog cụ thể:

~~~yaml
term_id: booking.confirmed_request
preferred_name: Yêu cầu đặt thuê được xác nhận
domain: booking
definition: >
  Yêu cầu đặt thuê đã phát sinh ít nhất một sự kiện xác nhận hợp lệ
  từ hệ thống Booking.
includes:
  - Yêu cầu được xác nhận rồi sau đó bị hủy
excludes:
  - Yêu cầu mới được tạo nhưng chưa có sự kiện xác nhận
  - Sự kiện giả lập từ môi trường kiểm thử
synonyms:
  - Confirmed booking request
related_terms:
  - booking.created_request
  - booking.cancelled_request
  - payments.captured_transaction
owner_role: Booking Domain Owner
steward_role: Booking Data Steward
authoritative_source:
  dataset: silver.booking_events
  event_type: BOOKING_CONFIRMED
status: approved
version: 1.0.0
effective_from: 2026-11-01
~~~

Tệp YAML trên **chỉ minh họa nội dung glossary**, không phải schema mặc định của DataHub, OpenMetadata hay một sản phẩm nhất định. Khi đưa vào một catalog thực tế, cần ánh xạ trường sang API/schema mà sản phẩm hỗ trợ.

### 2.3. Quy tắc đặt tên và tránh trùng nghĩa

- Dùng tên nghiệp vụ dễ hiểu trước, có thể bổ sung tên tiếng Anh để trao đổi liên nhóm. Mã định danh ưu tiên ổn định, ví dụ booking.confirmed_request.
- Mỗi thuật ngữ nên có một định nghĩa chuẩn trong một domain. Nếu hai domain cần hai nghĩa khác nhau của “đơn thành công”, hãy đặt tên phân biệt, nêu quan hệ và hướng dẫn lựa chọn.
- Viết định nghĩa dưới dạng **điều kiện kiểm chứng được**; tránh câu như “khách hàng thường xuyên” hoặc “đơn hợp lệ” nếu chưa xác định tần suất và điều kiện hợp lệ.
- Không lấy tên cột, tên màn hình hay mã enum làm định nghĩa nghiệp vụ. Mã và giao diện có thể đổi nhưng bản chất nghiệp vụ vẫn cần được duy trì.
- Dùng cặp ví dụ và phản ví dụ. Một định nghĩa chỉ thực sự rõ khi người khác có thể áp dụng nó cho trường hợp biên và đi đến cùng kết quả.

## 3. Định nghĩa chỉ số: từ câu hỏi nghiệp vụ đến hợp đồng đo lường

**Thuật ngữ** mô tả đối tượng hoặc sự kiện; **chỉ số (metric)** mô tả phép đo đối tượng/sự kiện đó theo quy tắc thời gian, tập mẫu và phép tổng hợp. Một chỉ số tốt phải có thể được người khác tính lại độc lập.

Trước khi triển khai SQL, phải giải quyết ít nhất các câu hỏi sau:

| Chiều đặc tả | Câu hỏi phải trả lời |
| --- | --- |
| **Business question** | Chỉ số hỗ trợ quyết định nào? |
| **Tên/ID/owner** | Tên chuẩn và người có quyền chốt công thức là ai? |
| **Entity và grain** | Một dòng dữ liệu biểu diễn một sự kiện, một yêu cầu hay một khách hàng? |
| **Tử số / mẫu số** | Tập nào được đếm? Các trường hợp trùng/khuyết bị xử lý ra sao? |
| **Điều kiện bao gồm/loại trừ** | Test, gian lận, hoàn tiền, hủy sau xác nhận có được tính không? |
| **Thời gian** | Dùng thời điểm phát sinh sự kiện hay lúc hệ thống nhận dữ liệu? Múi giờ nào? |
| **Cửa sổ quan sát** | Chỉ nhìn kết quả trong cùng ngày, trong 7 ngày hay không giới hạn? |
| **Cohort và độ chín** | Ngày được gán theo sự kiện bắt đầu nào; khi nào có đủ thời gian quan sát? |
| **Dimension** | Có thể chia theo kênh, khu vực, sản phẩm nào mà không nhân đôi số đếm? |
| **Nguồn, refresh, late data** | Lấy từ bảng/sự kiện nào, cập nhật khi nào, dữ liệu muộn được xử lý thế nào? |
| **Phiên bản và kiểm thử** | Thay đổi công thức được duyệt ra sao, kiểm thử kết quả bằng gì? |

### 3.1. Ví dụ xuyên suốt: tỷ lệ xác nhận yêu cầu đặt thuê trong 7 ngày

Giả sử đội Booking muốn biết: **Trong các yêu cầu hợp lệ được tạo vào một ngày, bao nhiêu phần trăm nhận được xác nhận trong vòng 7 × 24 giờ kể từ thời điểm tạo?**

Tên chỉ số: **Booking Confirmation Rate 7D**, mã booking.confirmation_rate_7d, đơn vị %. Quy tắc:

1. **Grain nguồn:** một dòng cho mỗi booking_request_id duy nhất; nhiều sự kiện xác nhận của cùng yêu cầu vẫn chỉ được đếm một lần.
2. **Cohort:** ngày tạo yêu cầu theo múi giờ Asia/Ho_Chi_Minh, dựa trên created_at_utc; không dùng ngày cập nhật trạng thái cuối cùng.
3. **Mẫu số:** số yêu cầu được tạo trong cohort, loại tài khoản/test request và yêu cầu bị gắn cờ gian lận theo chính sách đã duyệt. Quy tắc chống trùng áp dụng trước khi đếm.
4. **Tử số:** trong tập mẫu số, số yêu cầu có **thời điểm xác nhận hợp lệ đầu tiên** lớn hơn hoặc bằng thời điểm tạo và **nhỏ hơn** thời điểm tạo cộng 7 ngày. Sử dụng sự kiện xác nhận, không suy từ status hiện tại.
5. **Hủy sau xác nhận:** vẫn được tính vào tử số vì chỉ số đo việc **đã được xác nhận trong hạn**. Nếu muốn đo “đặt thuê còn hiệu lực”, cần một chỉ số khác.
6. **Độ chín cohort:** chỉ công bố ngày mà mọi yêu cầu trong ngày đó đã có đủ 7 × 24 giờ quan sát, cộng thời gian trễ dữ liệu được phép. Các ngày chưa chín được gắn nhãn provisional hoặc chưa hiển thị.
7. **Độ hạt báo cáo:** ngày tạo, có thể chia theo channel tại thời điểm tạo; **công thức tổng hợp lại** phải là tổng tử số chia tổng mẫu số.

Biểu thức:

\[
\text{Confirmation Rate 7D}(d)=
100\times
\frac{\#\{r\in E_d:\;0\leq t_{confirm}(r)-t_{create}(r)<7\text{ ngày}\}}
{\#E_d}
\]

Trong đó \(E_d\) là tập yêu cầu hợp lệ được tạo trong ngày địa phương \(d\). Nếu mẫu số bằng 0, trả về **NULL/không đủ dữ liệu**, không tự báo 0% vì 0% có nghĩa là đã có yêu cầu nhưng không yêu cầu nào được xác nhận.

Giả sử một ngày đủ chín có 1.000 yêu cầu hợp lệ, 620 yêu cầu được xác nhận trong hạn, thêm 40 yêu cầu chỉ được xác nhận từ ngày thứ 8 trở đi. Kết quả là **620 / 1.000 × 100 = 62%**, không phải 66%. Yêu cầu từng xác nhận rồi bị hủy vẫn thuộc 620 nếu lần xác nhận đầu nằm trong hạn.

Nếu web có 800 yêu cầu và 500 xác nhận (62,5%), còn app có 200 yêu cầu và 120 xác nhận (60%), tỷ lệ toàn hệ thống là **(500 + 120) / (800 + 200) = 62%**. Lấy trung bình hai tỷ lệ (61,25%) là sai vì bỏ qua quy mô mẫu số.

### 3.2. Metric contract mẫu

Đặc tả dưới đây là mẫu trao đổi giữa domain owner, kỹ sư dữ liệu và người sử dụng chỉ số; không giả định một công cụ đã có sẵn toàn bộ các trường này.

~~~yaml
metric_id: booking.confirmation_rate_7d
display_name: Tỷ lệ xác nhận yêu cầu đặt thuê trong 7 ngày
domain: booking
owner_role: Booking Domain Owner
steward_role: Booking Data Steward
version: 1.0.0
status: approved
unit: percent
grain: booking_request_id
cohort:
  timestamp: created_at_utc
  timezone: Asia/Ho_Chi_Minh
  grouping: calendar_day
denominator:
  source: mart.fct_booking_request
  count: distinct booking_request_id
  exclude: [is_test, is_fraud]
numerator:
  condition: >
    first_confirmed_at_utc >= created_at_utc
    AND first_confirmed_at_utc < created_at_utc + 7 days
window: 7 * 24 hours after creation
publication_rule: full_cohort_matured_and_late_data_watermark_passed
dimensions:
  - creation_channel
source_of_truth:
  created: silver.booking_events/BOOKING_CREATED
  confirmed: silver.booking_events/BOOKING_CONFIRMED
empty_denominator: null
definition_effective_from: 2026-11-01
~~~

Các quy tắc loại trừ phải có tính nhất quán theo thời điểm báo cáo. Nếu hệ thống đánh dấu gian lận muộn, cần chính sách rõ ràng: cho phép sửa lại số quá khứ kèm nhật ký thay đổi hay đóng băng số đã công bố. Không để dashboard tự chọn một trong hai cách.

### 3.3. SQL tham chiếu cho Spark SQL/lakehouse

Giả sử mart.fct_booking_request đã chuẩn hóa một dòng trên mỗi yêu cầu, có created_at_utc, first_confirmed_at_utc, is_test, is_fraud và creation_channel. Pipeline điều phối tính sẵn tham số cohort_cutoff_utc: **đầu ngày địa phương đầu tiên chưa đủ 7 ngày quan sát**, chuyển sang UTC, đồng thời đã đáp ứng watermark dữ liệu muộn.

~~~sql
-- Ví dụ logic Spark SQL. :cohort_cutoff_utc là tham số do job/orchestrator bind.
-- Chỉ chạy sau khi mart đã được kiểm thử uniqueness của booking_request_id.
WITH eligible AS (
    SELECT
        booking_request_id,
        to_date(from_utc_timestamp(
            created_at_utc, 'Asia/Ho_Chi_Minh'
        )) AS cohort_date,
        created_at_utc,
        first_confirmed_at_utc,
        creation_channel
    FROM mart.fct_booking_request
    WHERE is_test = false
      AND is_fraud = false
      AND created_at_utc < :cohort_cutoff_utc
),
daily AS (
    SELECT
        cohort_date,
        COUNT(*) AS eligible_requests,
        SUM(CASE
            WHEN first_confirmed_at_utc >= created_at_utc
             AND first_confirmed_at_utc < created_at_utc + INTERVAL 7 DAYS
            THEN 1 ELSE 0
        END) AS confirmed_within_7d
    FROM eligible
    GROUP BY cohort_date
)
SELECT
    cohort_date,
    eligible_requests,
    confirmed_within_7d,
    CASE WHEN eligible_requests = 0 THEN NULL
         ELSE 100.0 * confirmed_within_7d / eligible_requests
    END AS confirmation_rate_7d_pct
FROM daily
ORDER BY cohort_date;
~~~

Lưu ý khi triển khai thực tế:

- Cú pháp tham số bắt đầu bằng dấu hai chấm chỉ mang tính minh họa; thay bằng cơ chế bind biến được engine/job hỗ trợ. Timestamp nguồn phải có quy ước UTC nhất quán.
- Việc dùng COUNT(*) là đúng **chỉ sau** khi mart đã bảo đảm khóa booking_request_id duy nhất. Nếu join bảng event với nhiều dòng xác nhận mà không gom về grain yêu cầu, tử số và mẫu số sẽ bị nhân lên.
- Cột first_confirmed_at_utc phải được suy từ **sự kiện xác nhận hợp lệ đầu tiên**. Bảng snapshot chỉ chứa trạng thái hiện tại không đủ để suy ngược lịch sử này.
- Nếu chạy streaming, phải xử lý duplicate event, event time, watermark và cập nhật kết quả muộn. Nếu chạy batch, cần cơ chế tái xử lý/incremental backfill khi sự kiện đến trễ.
- Không gộp số liệu chưa đủ thời gian quan sát vào cùng đường xu hướng với số liệu đã chốt; hiển thị trạng thái provisional hoặc ngày chốt theo hợp đồng chỉ số.

## 4. Gắn ngữ nghĩa vào kiến trúc dữ liệu và lineage

Glossary chỉ có ích khi người sử dụng có thể lần từ **tên thuật ngữ/chỉ số** đến **bảng, cột, sự kiện và pipeline** tạo ra nó.

~~~mermaid
flowchart LR
    A["Ứng dụng / CDC / sự kiện"] --> B["Bronze: dữ liệu gốc"]
    B --> C["Silver: chuẩn hóa sự kiện"]
    C --> D["Gold: fact/dimension"]
    D --> E["Semantic layer / chỉ số"]
    E --> F["Dashboard / sản phẩm dữ liệu"]
    G["Business glossary theo domain"] -. "định nghĩa và owner" .-> E
    G -. "liên kết thuật ngữ" .-> H["Data catalog"]
    B -. "metadata / lineage" .-> H
    C -. "metadata / lineage" .-> H
    D -. "metadata / lineage" .-> H
    E -. "metric contract" .-> H
~~~

Một đường truy vết hợp lý cho booking.confirmation_rate_7d:

1. **Thuật ngữ** booking.confirmed_request mô tả sự kiện xác nhận.
2. **Dữ liệu nguồn** có BOOKING_CREATED và BOOKING_CONFIRMED, kèm khóa yêu cầu, event time và ingestion time.
3. **Silver** loại/sửa bản ghi lỗi theo quy tắc đã duyệt, chuẩn hóa múi giờ, khử trùng lặp theo event_id, giữ lịch sử sự kiện.
4. **Gold** tạo mart.fct_booking_request ở grain một yêu cầu, suy ra first_confirmed_at_utc và cờ đủ điều kiện.
5. **Metric model** áp dụng cửa sổ 7 ngày và chính sách chốt cohort.
6. **Dashboard** chỉ tham chiếu metric đã duyệt; catalog hiện owner, định nghĩa, lineage, độ tươi và trạng thái chất lượng.

Việc gắn glossary vào catalog nên bao gồm cả **quan hệ có kiểu**: “định nghĩa cho”, “được hiện thực bởi”, “sử dụng trong”, “phụ thuộc vào”. Gắn nhãn glossary vào mọi bảng có chữ “booking” không đủ để chứng minh bảng đó hỗ trợ công thức được phê duyệt.

Với dbt, có thể dùng descriptions, data tests, source freshness, exposures, metadata trên model và tài liệu sinh tự động để làm điểm nối. Với Spark, có thể phát hành schema và lineage qua công cụ thu thập metadata phù hợp, cùng nhãn owner/classification. DataHub, OpenMetadata hoặc Apache Atlas là những ví dụ về hệ sinh thái catalog; cần kiểm tra khả năng hỗ trợ của phiên bản và cách tích hợp thực tế trước khi chọn.

## 5. Kiểm thử chất lượng cho định nghĩa chỉ số

Kiểm tra dữ liệu và kiểm tra ngữ nghĩa phải đi cùng nhau. Một chỉ số có thể chạy SQL thành công nhưng trả kết quả sai vì trùng khóa, sự kiện ngược thời gian hoặc bộ lọc không đúng.

### 5.1. Kiểm tra tại lớp dữ liệu

Ví dụ khai báo một số kiểm thử cơ bản cho model dbt:

~~~yaml
version: 2
models:
  - name: fct_booking_request
    description: Một dòng trên mỗi yêu cầu đặt thuê đã chuẩn hóa.
    columns:
      - name: booking_request_id
        data_tests:
          - not_null
          - unique
      - name: created_at_utc
        data_tests:
          - not_null
~~~

Kiểm tra bất biến nghiệp vụ bằng truy vấn trả về **các dòng lỗi**:

~~~sql
-- Có lỗi nếu xác nhận đầu tiên được ghi trước thời điểm tạo yêu cầu.
SELECT
    booking_request_id,
    created_at_utc,
    first_confirmed_at_utc
FROM mart.fct_booking_request
WHERE first_confirmed_at_utc IS NOT NULL
  AND first_confirmed_at_utc < created_at_utc;
~~~

Nên kiểm thêm: sự kiện xác nhận tham chiếu một yêu cầu tồn tại; cờ is_test/is_fraud có chính sách null rõ ràng; timestamp được chuẩn hóa sang UTC; tỉ lệ thiếu dữ liệu nguồn; freshness và độ trễ event; tổng số request theo channel khớp tổng toàn hệ thống khi channel là một thuộc tính đơn trị.

### 5.2. Kiểm tra tại lớp metric

Các bất biến trực tiếp của Booking Confirmation Rate 7D:

- 0 ≤ confirmed_within_7d ≤ eligible_requests với mỗi cohort đủ chín.
- Với mẫu số > 0, kết quả nằm trong khoảng [0%, 100%].
- Tổng tử số/tổng mẫu số của các nhóm channel phải khớp kết quả toàn hệ thống nếu mỗi yêu cầu có đúng một channel.
- Cùng một cohort, cùng phiên bản định nghĩa và cùng mốc dữ liệu **as of** phải cho kết quả tái lập được.
- Khi source schema, mã sự kiện hoặc công thức thay đổi, kiểm thử hồi quy phải so sánh trước/sau trên một tập sự kiện có kết quả mong đợi.

Ngưỡng cảnh báo như “tỷ lệ giảm quá 10 điểm phần trăm” là **data observability**; nó không thay thế kiểm thử đúng/sai của định nghĩa. Một chỉ số có thể giảm mạnh vì hành vi thật của người dùng, và cũng có thể giữ nguyên dù SQL đang đếm sai.

## 6. Quy trình quản trị glossary và metric

### 6.1. Vai trò và trách nhiệm

| Vai trò | Quyền/trách nhiệm chính |
| --- | --- |
| **Domain owner** | Chốt ý nghĩa nghiệp vụ, quy tắc bao gồm/loại trừ, phê duyệt thay đổi chỉ số |
| **Data steward** | Duy trì từ vựng, rà trùng lặp, theo dõi trạng thái và thời điểm hiệu lực |
| **Data engineer** | Ánh xạ sang sự kiện/bảng, bảo đảm grain, pipeline, dữ liệu lịch sử, lineage và data quality |
| **Analytics/BI owner** | Xác nhận chỉ số phục vụ câu hỏi kinh doanh, đồng bộ dashboard và kiểm thử tính nhất quán |
| **Catalog/platform admin** | Thiết lập quyền chỉnh sửa, workflow, tích hợp thu thập metadata và audit trail |

### 6.2. Vòng đời đề xuất → sử dụng → thay thế

~~~mermaid
flowchart LR
    A["Draft: đề xuất"] --> B["Review: so nghĩa và kiểm tra va chạm"]
    B --> C["Approved: domain owner phê duyệt"]
    C --> D["Published: gắn lineage và metric"]
    D --> E["Changed: version mới / migration"]
    E --> B
    D --> F["Deprecated: có phương án thay thế"]
    F --> G["Retired: dừng sử dụng có kiểm soát"]
~~~

Một thay đổi nên có **change request** ghi: mục đích, công thức trước/sau, ảnh hưởng đến dashboard/downstream, ngày hiệu lực, có tính lại dữ liệu lịch sử hay không, reviewer và kế hoạch rollback. Giữ lịch sử các phiên bản để giải thích vì sao cùng một báo cáo được công bố ở hai thời điểm có thể có số khác nhau.

Phân biệt:

- **Thay đổi biên tập:** sửa chính tả, thêm ví dụ nhưng không đổi tập đối tượng được đếm; có thể chỉ cần bản sửa nhỏ.
- **Thay đổi tương thích:** thêm dimension không làm đổi công thức hay kết quả cũ, vẫn phải kiểm thử grain và join.
- **Thay đổi phá vỡ ngữ nghĩa:** đổi “xác nhận trong 7 ngày” thành “xác nhận bất kỳ lúc nào”, hoặc thay tử số/mẫu số. Cần phiên bản metric mới, công bố tác động và cập nhật người sử dụng.

Tránh sửa thầm một định nghĩa đã duyệt rồi để tất cả dashboard hiển thị lại số quá khứ mà không có ghi nhận. Nếu phải backfill, lưu thời điểm chạy, phiên bản định nghĩa, phạm vi partition và nguyên nhân. Khi ngừng sử dụng một metric, catalog nên chỉ tới metric thay thế và các dashboard cần chuyển đổi.

### 6.3. Tích hợp vào DataOps

Một quy trình xuất bản thực tế có thể là:

1. Domain owner và steward duyệt bản ghi glossary/metric contract trong kho cấu hình có version control.
2. CI kiểm tra tính đầy đủ của định nghĩa, mã ID không trùng, owner tồn tại, dimension hợp lệ, liên kết dataset không bị đứt và bộ test SQL/dbt liên quan.
3. Pipeline batch hoặc streaming cập nhật Silver/Gold; job giám sát freshness, duplicate, event-time lag, schema drift và tính chính xác của trường mốc thời gian.
4. Job tính metric chỉ xuất bản cohort đủ chín, kèm phiên bản hợp đồng, thời điểm tính và trạng thái chất lượng.
5. Bộ kết nối đẩy metadata, nhãn glossary, liên kết model/metric/dashboard và lineage vào catalog; người xem có đường dẫn từ chỉ số về dữ liệu nguồn.
6. Khi xảy ra thay đổi schema/sự kiện, catalog/lineage giúp xác định metric và dashboard bị ảnh hưởng, từ đó mở quy trình kiểm định và thông báo đúng owner.

Cần phân quyền theo **nguyên tắc tối thiểu**: nhiều người có thể đọc định nghĩa, nhưng chỉ vai trò được ủy quyền mới sửa/duyệt nội dung chuẩn. Việc glossary tham chiếu dữ liệu khách hàng không đồng nghĩa mọi người được quyền truy cập PII ở bảng nguồn. Catalog nên thể hiện mức độ nhạy cảm và cơ chế yêu cầu quyền phù hợp.

## 7. Các lỗi phổ biến và cách phòng tránh

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Hai dashboard đều ghi “đơn thành công” nhưng số khác nhau | Không có owner, thiếu mô tả miền, dùng trạng thái khác nhau | Tạo hai thuật ngữ tách bạch hoặc thống nhất một định nghĩa chuẩn với metric ID |
| Tổng theo nhóm khác tổng toàn hệ thống | Join nhiều-nhiều hoặc dimension đa trị, lấy trung bình tỷ lệ | Chốt grain trước khi join; tính lại từ tổng tử số/mẫu số |
| Chỉ số các ngày gần đây thấp bất thường | Cohort chưa đủ thời gian quan sát | Áp dụng maturity cutoff/watermark và gắn nhãn provisional |
| Số quá khứ thay đổi không giải thích được | Sự kiện muộn, sửa cờ gian lận, backfill hoặc thay công thức không phiên bản | Ghi as-of timestamp, policy restatement, version và audit log |
| Từ khóa glossary có nhưng không tìm ra bảng liên quan | Chỉ lưu văn bản, không liên kết asset | Gắn dataset, cột, model, event, metric và lineage |
| Chỉ số thay đổi khi team sửa SQL dashboard | Nhiều bản sao công thức nằm ở nhiều nơi | Quản trị công thức trong semantic layer/metric model dùng chung và kiểm thử hồi quy |
| “Thanh toán thành công” hiểu là authorization ở nhóm A, settlement ở nhóm B | Thiếu ranh giới domain và thời điểm ghi nhận | Đặt thuật ngữ riêng cho authorized/captured/settled, liên kết rõ quan hệ |

## 8. Bài thực hành tự kiểm tra

### Tình huống

Đội Booking cung cấp dữ liệu giả định sau cho cohort **ngày 01/11/2026 theo Asia/Ho_Chi_Minh**. Mỗi hàng là một booking_request_id duy nhất. Mốc thời gian trong bảng dùng giờ địa phương và đều có thể chuyển đổi nhất quán sang UTC. Tất cả yêu cầu không có ghi chú đều là yêu cầu hợp lệ. Hệ thống đã có đầy đủ dữ liệu và watermark của cohort này.

| Request | Tạo lúc 01/11 | Xác nhận đầu tiên | Ghi chú |
| --- | --- | --- | --- |
| B01 | 09:00 | 01/11 11:00 | Hợp lệ |
| B02 | 10:00 | 04/11 10:00 | Hợp lệ |
| B03 | 10:30 | 09/11 10:30 | Hợp lệ |
| B04 | 12:00 | Không có | Hợp lệ |
| B05 | 13:00 | 06/11 13:00 | Bị hủy sau xác nhận |
| B06 | 14:00 | 02/11 14:00 | Yêu cầu kiểm thử |
| B07 | 15:00 | 01/11 16:00 | Được xác định là gian lận |
| B08 | 16:00 | 07/11 16:00 | Hợp lệ |
| B09 | 17:00 | 08/11 18:00 | Hợp lệ |
| B10 | 18:00 | 08/11 17:00 | Hợp lệ |

**Yêu cầu tự làm:**

1. Xác định tử số, mẫu số và Booking Confirmation Rate 7D của cohort.
2. Giải thích vì sao B05, B06, B07 và B09 được hoặc không được tính vào tử số.
3. Nêu ít nhất ba liên kết metadata mà catalog cần lưu để truy vết chỉ số này.
4. Một nhóm đề xuất đổi điều kiện thành “xác nhận trong 14 ngày”. Đây là thay đổi loại nào, cần xử lý ra sao với dashboard và số liệu lịch sử?

### Đáp án tự đối chiếu

- **Mẫu số = 8:** loại B06 (test) và B07 (fraud); các yêu cầu còn lại đều hợp lệ.
- **Tử số = 5:** B01, B02, B05, B08, B10 xác nhận trong khoảng từ lúc tạo đến **trước** mốc 7 × 24 giờ.
- **Tỷ lệ = 5/8 × 100 = 62,5%.** B03 xác nhận đúng mốc 8 ngày nên quá hạn; B04 chưa xác nhận; B09 vượt 7 ngày 1 giờ; B05 vẫn được tính vì hủy sau xác nhận không xóa sự kiện xác nhận đã diễn ra.
- **Liên kết metadata:** booking.confirmed_request ↔ sự kiện BOOKING_CONFIRMED; booking.confirmation_rate_7d ↔ mart.fct_booking_request; mart.fct_booking_request ↔ pipeline Silver/Gold; metric ↔ dashboard hoặc data product sử dụng.
- **Đổi 7 thành 14 ngày** là thay đổi phá vỡ ngữ nghĩa: phải có định nghĩa/phiên bản mới, sửa tên/ID hoặc ghi version rõ, điều chỉnh maturity cutoff, kiểm thử trên dữ liệu mẫu, đánh giá downstream và quyết định có backfill lịch sử hay không trước khi công bố.

## 9. Checklist trước khi công bố một chỉ số

Một chỉ số có thể được xem là sẵn sàng để công bố khi trả lời được toàn bộ các câu hỏi:

- **Ý nghĩa:** Người dùng và domain owner thống nhất từ vựng, điều kiện bao gồm/loại trừ, ví dụ biên?
- **Tính toán:** Có công thức, grain, numerator, denominator, dimension, logic thời gian/múi giờ và chính sách mẫu số rỗng?
- **Nguồn gốc:** Có nguồn có thẩm quyền, liên kết bảng/cột/sự kiện, pipeline và lineage?
- **Chất lượng:** Có kiểm tra uniqueness, null, timestamp, freshness, độ trễ, hồi quy và đối chiếu tổng?
- **Vận hành:** Có owner, phiên bản, mốc hiệu lực, refresh cadence, watermark, backfill policy và cách thông báo thay đổi?
- **Truy cập:** Có mô tả classification và quyền đọc dữ liệu phù hợp với catalog/dataset?

Một glossary tốt làm cho **cùng một từ có cùng ý nghĩa trong đúng miền**. Một metric contract tốt làm cho **cùng một chỉ số cho cùng kết quả khi áp dụng cùng định nghĩa, dữ liệu và thời điểm tính**. Khi được gắn với catalog, lineage và kiểm thử DataOps, hai thành phần này biến định nghĩa nghiệp vụ thành một phần có thể vận hành của kiến trúc dữ liệu.
