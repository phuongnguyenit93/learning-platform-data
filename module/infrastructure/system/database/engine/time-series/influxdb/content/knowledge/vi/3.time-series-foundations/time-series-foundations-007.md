# Dữ liệu lấy mẫu đều, không đều và khoảng thời gian bị thiếu

> **Chương:** Nền tảng thời gian. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích cách InfluxDB lưu và truy vấn dữ liệu chuỗi thời gian của metrics, cảm biến và sự kiện khi lịch lấy mẫu đều, không đều hoặc có khoảng trống. Trọng tâm là phân biệt **không có phép đo** với **giá trị bằng 0**, đánh giá chất lượng dữ liệu trước khi tổng hợp, chọn kỹ thuật điền khoảng trống phù hợp, và vận hành thu thập bằng Telegraf. Các ví dụ Flux, InfluxQL và SQL được chỉ rõ sản phẩm/phiên bản.

## 1. Mục tiêu và bối cảnh

Sau bài này, người học cần có thể:

1. Phân biệt **lấy mẫu định kỳ** (periodic sampling), **lấy mẫu không đều** (irregular sampling), **sự kiện phát sinh theo nhu cầu** (event-driven) và **khoảng thời gian thiếu dữ liệu** (missing interval).
2. Tính được khoảng cách giữa các timestamp, nhịp lấy mẫu dự kiến, độ lệch lịch (jitter), tỷ lệ đủ mẫu (coverage) và tuổi của bản ghi mới nhất (freshness).
3. Nhận diện khác biệt giữa **thiếu bản ghi**, **trường giá trị bị thiếu/null**, **giá trị bằng 0**, **dữ liệu đến muộn** và **dữ liệu đã bị xóa theo retention**.
4. Truy vấn dữ liệu thô và theo cửa sổ thời gian trong InfluxDB **1.x (InfluxQL)**, **OSS 2.x (Flux)** và **3 Core (SQL)**; hiểu khi nào các công cụ điền khoảng trống sinh kết quả ước lượng.
5. Chọn cách xử lý khoảng trống phù hợp với nhiệt độ, trạng thái thiết bị, counter, metrics và sự kiện; không làm sai cảnh báo hoặc chỉ số tổng hợp.
6. Dùng Telegraf tạo một luồng dữ liệu định kỳ, cố ý ngắt thu thập, đọc lại kết quả và xây dựng quy tắc giám sát mất dữ liệu.

**Vấn đề thực tế:** dashboard nhiệt độ hiển thị một đường phẳng trong 10 phút. Liệu nhiệt độ không đổi, cảm biến dừng gửi, API ghi gặp lỗi, hay phần mềm biểu đồ tự nối các điểm? Nếu không làm rõ **lịch lấy mẫu** và **ngữ nghĩa của khoảng trống**, một biểu đồ mượt có thể che khuất sự cố.

## 2. Ba kiểu xuất hiện của dữ liệu theo thời gian

### 2.1. Lấy mẫu đều: có lịch mong đợi

Thiết bị gửi một phép đo mỗi 10 giây, lý tưởng tại các mốc:

~~~text
10:00:00  10:00:10  10:00:20  10:00:30  10:00:40  10:00:50  10:01:00
   ●         ●         ●         ●         ●         ●         ●
   |<----------- khoảng cách danh nghĩa Δ = 10 giây ----------->|
~~~

Với lịch đều, hai khái niệm quan trọng là:

- **Chu kỳ lấy mẫu danh nghĩa Δ (sampling interval):** ví dụ 10 giây/mẫu. **Tần suất** f = 1/Δ, tức 0,1 mẫu/giây cho một cảm biến.
- **Độ lệch lịch (jitter):** thực tế có thể nhận mẫu tại 10:00:09, 10:00:21 thay vì đúng mốc 10:00:10, 10:00:20. Mẫu có jitter nhỏ không nhất thiết bị mất.

Lịch có thể do đồng hồ thiết bị, scheduler của Telegraf hoặc ứng dụng quyết định. Phải biết **ai tạo timestamp**. Mốc thiết bị thực sự đo khác mốc agent đẩy dữ liệu lên mạng.

### 2.2. Lấy mẫu không đều: khoảng cách biến đổi

Ví dụ cảm biến chỉ gửi khi giá trị thay đổi đủ lớn, hoặc một nguồn được thu theo lịch thích ứng:

~~~text
10:00:00  10:00:07      10:00:23                 10:00:52  10:01:03
   ●         ●             ●                        ●         ●
  7s           16s                        29s          11s
~~~

Chuỗi vẫn hợp lệ dù khoảng cách 7, 16, 29 và 11 giây khác nhau. **Không được kết luận mất dữ liệu chỉ vì không có mẫu mỗi 10 giây**, trừ khi hợp đồng nguồn đo khẳng định lẽ ra phải có. Ví dụ tiêu biểu:

| Kiểu thu thập | Nguồn điển hình | Có thể ước lượng số mẫu dự kiến không? |
| --- | --- | --- |
| Định kỳ, đồng hồ cố định | Telegraf CPU 10 giây/lần, cảm biến nhiệt độ 1 phút/lần | Có, dựa trên nhịp và thời gian hoạt động hợp lệ. |
| Định kỳ nhưng jitter | Poll HTTP qua mạng; thiết bị đẩy theo thời gian xử lý | Có, nhưng cần dung sai và cách gán mẫu vào ô lịch. |
| Theo thay đổi (change-driven) | Cảm biến chỉ gửi khi nhiệt độ đổi ít nhất 0,5 °C | Không dùng số điểm/giây cố định; cần heartbeat riêng nếu muốn kiểm tra còn sống. |
| Theo sự kiện | Cửa mở, lỗi đăng nhập, deploy | Không có sự kiện trong một giờ có thể là hoạt động bình thường. |
| Adaptive sampling | Tăng tần suất lúc bất thường, giảm khi ổn định | Chỉ tính coverage theo lịch thích ứng được ghi nhận. |

### 2.3. Khoảng trống trong chuỗi có lịch

Giả sử cảm biến **phải gửi mỗi 10 giây** trong khoảng **[10:00:00, 10:01:10)**, và thực tế có:

| Mốc theo lịch (UTC) | Dữ liệu thực tế | Diễn giải |
| --- | --- | --- |
| 10:00:00 | 25,0 °C | Đã nhận. |
| 10:00:10 | 25,2 °C | Đã nhận. |
| 10:00:20 | 25,1 °C | Đã nhận. |
| 10:00:30 | **Không có điểm** | Thiếu một mốc dự kiến. |
| 10:00:40 | **Không có điểm** | Thiếu thêm một mốc dự kiến. |
| 10:00:50 | 25,6 °C | Đã nhận. |
| 10:01:00 | 25,7 °C | Đã nhận. |

~~~text
Mốc dự kiến:  ●──●──●──●──●──●──●
Dữ liệu có:  ●──●──●────────●──●
                         ^ Hai mốc không có phép đo
~~~

Ở cửa sổ đã **căn đúng lịch** này, có **7 mốc dự kiến**, **5 điểm hợp lệ**, **2 điểm thiếu**; coverage = 5/7 ≈ **71,4%**. Khoảng cách giữa 10:00:20 và 10:00:50 là **30 giây**, nhưng điều đó tương ứng **hai** mốc thiếu (10:00:30 và 10:00:40), không phải “ba điểm mất”.

Ví dụ này chỉ có ý nghĩa khi có hợp đồng gửi đều 10 giây. Các mốc trên là tình huống minh họa; timestamp hiển thị UTC và không nhất thiết thuộc dữ liệu có trong InfluxDB của người học.

## 3. Mô hình dữ liệu trong InfluxDB liên quan thế nào tới khoảng trống?

Một bản ghi line protocol có dạng:

~~~text
environment,site=hn-01,sensor=th-07 temperature_c=25.1,battery_v=3.72 1704067200000000000
~~~

| Phần | Vai trò | Liên hệ với khoảng trống |
| --- | --- | --- |
| **Measurement** environment | Tên phép đo; trong InfluxDB 3 được truy vấn dưới dạng table. | Khoảng trống phải được xét trên đúng measurement/table. |
| **Tags** site, sensor | Nhãn định danh nguồn/nhóm; thường dùng để lọc. | Mỗi cảm biến có lịch riêng; không gộp dữ liệu hai sensor để che khoảng trống của một sensor. |
| **Fields** temperature_c, battery_v | Giá trị phép đo. | Một timestamp có thể có temperature_c nhưng không có battery_v; coverage của từng field khác nhau. |
| **Timestamp** số nguyên cuối dòng | Mốc thời gian của phép đo; ví dụ này là nanosecond. | Quyết định thứ tự mẫu và cửa sổ bị thiếu. Precision sai có thể làm điểm “biến mất” khỏi khoảng truy vấn. |

**Line protocol không dùng một field kiểu null để biểu diễn “không đo được”.** Nếu hoàn toàn không ghi một điểm ở mốc dự kiến, cơ sở dữ liệu không tự biết điểm đó phải tồn tại. Nếu chỉ gửi một số field mà bỏ temperature_c, kết quả truy vấn temperature_c có thể không có giá trị ở timestamp ấy. Khi query với Flux, cần lọc **_field == "temperature_c"** trước khi đếm để tránh đếm cả battery_v; với SQL 3 Core, dùng **COUNT(temperature_c)** nếu mục tiêu là số giá trị nhiệt độ có thực, khác với **COUNT(*)** là số hàng.

Một chuỗi/nhóm nguồn được nhận diện bằng measurement và nhãn phù hợp. Mỗi sensor phải có tiêu chuẩn riêng về sampling interval, trạng thái được kích hoạt và khoảng bảo trì. **Danh sách sensor dự kiến** thường đến từ cấu hình/inventory bên ngoài truy vấn: nếu cả sensor chưa từng ghi gì, cơ sở dữ liệu không thể tự tạo ra tên sensor chưa thấy chỉ nhờ phép GROUP BY.

### 3.1. Ba đồng hồ thời gian thường bị nhầm

- **Event time:** lúc cảm biến thực sự lấy mẫu (timestamp của điểm trong InfluxDB nếu ứng dụng gửi đúng).
- **Ingest/receive time:** lúc agent hoặc máy chủ nhận/ghi dữ liệu; có thể muộn nhiều giây/phút so với event time.
- **Query/processing time:** lúc dashboard hoặc tác vụ cảnh báo đọc dữ liệu.

Ví dụ điểm đo lúc **10:00:20** nhưng mạng mất đến **10:00:58** mới gửi thành công: tại 10:00:40 điểm chưa có trên dashboard; sau 10:00:58, truy vấn theo **event time** thấy lại điểm ở 10:00:20. Đây là **late arrival**, không nhất thiết là mất vĩnh viễn. Nếu hệ thống tự gắn timestamp lúc nhận, nó sẽ hiện tại 10:00:58 và có thể làm sai thứ tự/sampling thực tế.

Với dữ liệu quan trọng, theo dõi riêng **last measurement time** và **last successful ingest/heartbeat time** bằng metrics hoặc log của pipeline. Đừng suy thời điểm ingest bằng timestamp của bản ghi nếu nguồn đã cung cấp thời điểm đo.

## 4. Định lượng nhịp lấy mẫu và độ đầy đủ

### 4.1. Khoảng cách và jitter

Sắp xếp các timestamp **duy nhất** của cùng một sensor/field theo thứ tự tăng: t₁, t₂, …, tₙ. Đặt gᵢ = tᵢ − tᵢ₋₁ với i ≥ 2. Các chỉ số hữu ích:

- **Median gap:** mô tả khoảng cách điển hình, ít nhạy hơn mean khi có một lần mất kết nối kéo dài.
- **p95/p99 gap:** phản ánh phần đuôi của khoảng giãn bất thường.
- **Jitter so với lịch:** chênh lệch giữa timestamp thực và mốc lịch dự kiến; khác với trễ nhận dữ liệu.
- **Largest gap:** khoảng giữa hai phép đo liên tiếp lớn nhất; vẫn cần kiểm tra **khoảng từ đầu cửa sổ đến điểm đầu** và **điểm cuối đến cuối cửa sổ**.

Với lịch đều Δ và jitter nhỏ, quy tắc phát hiện sơ bộ là:

~~~text
gap_alarm nếu (timestamp_mới - timestamp_trước) > k × Δ
ví dụ Δ = 10 giây, k = 2,5 => khoảng cách > 25 giây cần điều tra.
~~~

Đây là ngưỡng kỹ thuật mang tính ví dụ. Đặt k dựa trên jitter, độ trễ cho phép, khả năng gộp batch và tình trạng kết nối. Khi cần tính số mốc bị thiếu với đồng hồ đều, có thể ước lượng:

~~~text
missing_between ≈ max(0, round(gap / Δ) - 1)
~~~

Công thức **chỉ hợp lệ** khi các phép đo bám sát cùng một lịch đồng hồ, không có nhiều mẫu cho cùng slot, không đổi tần suất và sai lệch nằm trong dung sai. Với timestamp tự phát hoặc jitter lớn, phải **gán từng điểm về mốc lịch** theo quy tắc rõ ràng, không đếm số khoảng cách vượt ngưỡng rồi coi là số mẫu thiếu chính xác.

### 4.2. Expected, observed và coverage

Với cửa sổ **nửa mở** [start, stop), lịch gửi đều Δ và start/stop căn đúng lưới:

~~~text
expected = (stop - start) / Δ
observed = số mốc có ít nhất một giá trị hợp lệ của field cần kiểm tra
missing  = expected - observed
coverage = observed / expected × 100%
~~~

Nếu khoảng không căn lịch, phải tạo danh sách timestamp dự kiến trong [start, stop) rồi đếm, thay vì áp dụng phép chia làm tròn tùy tiện. **Một điểm đúng tại stop** thuộc cửa sổ kế tiếp. Với lịch 10 giây, một phút trọn vẹn lý tưởng có **6** mẫu/cảm biến; một khoảng 5 phút có **30** mẫu nếu các mốc được căn chuẩn.

Nếu hai bản ghi đến trùng một slot, chúng không làm coverage vượt 100%. Quy tắc tổng hợp/trùng cần dựa trên **định danh slot hợp lệ**, không đơn thuần số request ghi. Trong InfluxDB, ghi lại cùng measurement, tag set và timestamp có thể có hành vi hợp nhất/cập nhật field phụ thuộc engine; vì vậy **COUNT số điểm đang lưu không đo được số lần đã gửi qua mạng**.

Ví dụ chất lượng một cửa sổ 5 phút:

| Thước đo | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Chu kỳ Δ | 10 giây | Hợp đồng của sensor. |
| Expected | 30 | 30 mốc trong cửa sổ trọn vẹn. |
| Valid observed | 27 | 27 slot có temperature_c hợp lệ. |
| Missing | 3 | Có 3 slot chưa ghi/không hợp lệ. |
| Coverage | 90% | Cảnh báo nếu SLA yêu cầu ít nhất 95%. |
| Latest age | 42 giây | Dữ liệu mới nhất đã cũ 42 giây tại lúc kiểm tra. |

Đối với sensor không đều hoặc sự kiện, **không dùng coverage theo số điểm mỗi phút**. Thay bằng heartbeat/SLA riêng, tỷ lệ thành công khi gửi sự kiện, hoặc đối soát sequence ID/tổng số sự kiện từ nguồn nếu có.

### 4.3. Freshness khác coverage

- **Coverage** đánh giá số slot đã có dữ liệu **trong cả cửa sổ**.
- **Freshness** đánh giá **độ mới của dữ liệu gần nhất** so với hiện tại.
- **Completeness sau xử lý muộn** đánh giá bao nhiêu slot đã đầy đủ **sau một khoảng grace period**, ví dụ 60 giây.

Một sensor có 100% mẫu trong 10 phút trước đó nhưng không gửi gì trong 2 phút hiện tại: coverage lịch sử đẹp nhưng freshness xấu. Một agent gửi dữ liệu bù về 10 phút trước: coverage quá khứ được cải thiện nhưng không chứng minh luồng **đang sống**.

Trong vận hành, nên theo dõi cả **last_seen_ingest**, **last_sample_event_time**, **p95 ingest lag** và **coverage của cửa sổ đã chốt**; cửa sổ hiện tại chưa kết thúc có thể thiếu tạm thời.

## 5. Vì sao lấy mẫu không đều có thể làm thống kê sai?

### 5.1. Trung bình theo số điểm không phải trung bình theo thời gian

Giả sử một giá trị **mức công suất đặt** (power level) được cập nhật khi thay đổi, với giả định **giữ nguyên cho tới lần cập nhật tiếp theo**:

| Event time | power_level |
| --- | --- |
| 00:00 | 10 |
| 00:01 | 30 |
| 00:09 | 20 |
| 00:10 | Kết thúc cửa sổ, không phải một mẫu mới |

Nếu lấy **trung bình cộng các bản ghi**, ta được (10 + 30 + 20) / 3 = **20**. Nhưng mức 30 tồn tại trong **8 phút**, trong khi mức 10 và 20 chỉ được giữ **1 phút**:

~~~text
Trung bình theo thời gian (giả định last-value-holds)
  = (10 × 1 phút + 30 × 8 phút + 20 × 1 phút) / 10 phút
  = 27
~~~

**27** là kết quả hợp lý cho một tín hiệu trạng thái giữ giá trị đến khi đổi, **chỉ khi giả định đó đúng**. Nếu đây là nhiệt độ của cảm biến bị mất kết nối từ phút 1 đến phút 9, không có cơ sở khẳng định nhiệt độ giữ nguyên 30 °C suốt 8 phút. Trong trường hợp ấy, cả giá trị điền tiếp (LOCF) lẫn nội suy có thể tạo cảm giác chắc chắn giả.

Tương tự, **AVG** của mẫu từ một sensor được phát dày lúc bất thường có thể bị lệch về giai đoạn bất thường; lấy mẫu định kỳ và lấy mẫu thích ứng không thể trộn mà không xét trọng số.

### 5.2. Các phép thống kê cần phân biệt

| Phép xử lý | Câu hỏi trả lời | Rủi ro với lấy mẫu không đều hoặc thiếu |
| --- | --- | --- |
| **COUNT** | Có bao nhiêu phép đo hợp lệ? | Không cho biết đầy đủ nếu không có lịch kỳ vọng. |
| **MEAN/AVG theo mẫu** | Giá trị trung bình của các bản ghi nhận được? | Thời kỳ có nhiều mẫu bị nặng trọng số. |
| **Trung bình theo thời gian** | Trạng thái/số đo trung bình trong khoảng thực? | Cần giả định nội suy hoặc giữ giá trị, phải giới hạn khoảng gap. |
| **MIN/MAX** | Biên nhỏ/lớn nhất **quan sát được**? | Đỉnh/đáy trong phần thời gian mất dữ liệu vẫn có thể không được ghi nhận. |
| **LAST** | Giá trị quan sát mới nhất là gì? | Không nói giá trị ấy **còn mới/đáng tin** hay không. |
| **Rate của counter** | Tốc độ tăng của bộ đếm theo thời gian? | Gap lớn làm giảm độ phân giải; counter reset phải được xử lý trước/sau theo semantics công cụ. |
| **Percentile** | Giá trị phân vị của các mẫu đã thấy? | Không tự tương đương phân vị theo thời gian với tốc độ lấy mẫu không đều. |

**Hiện tượng aliasing:** lấy mẫu quá thưa có thể bỏ lỡ dao động nhanh (ví dụ rung động 20 Hz nhưng chỉ lấy một mẫu/giây). Không một thao tác gap-fill nào có thể tái tạo các đỉnh đã không được đo. Với tín hiệu tuần hoàn, chọn tần suất lấy mẫu theo băng thông tín hiệu và tiêu chuẩn đo lường, thay vì chỉ theo kích thước dashboard.

## 6. Cửa sổ thời gian, ranh giới và downsampling

Truy vấn theo cửa sổ biến các điểm thô thành từng nhóm; ví dụ một cửa sổ phút **[10:02:00, 10:03:00)** chứa các điểm có timestamp từ 10:02:00 đến **trước** 10:03:00. Phải nhất quán:

- **Cửa sổ cố định (tumbling):** mỗi điểm nằm trong một nhóm không chồng nhau, ví dụ 1 phút.
- **Cửa sổ trượt (sliding/rolling):** các cửa sổ chồng nhau, ví dụ tính 5 phút gần nhất mỗi 1 phút; cùng điểm có thể thuộc nhiều cửa sổ.
- **Căn mốc (alignment/offset):** cửa sổ mặc định có thể căn theo epoch UTC; “5 phút theo giờ địa phương” cần nêu múi giờ và xử lý ngày đổi giờ DST.
- **Nhãn thời gian kết quả:** một engine có thể gắn nhãn bằng **đầu cửa sổ**, engine khác bằng **cuối cửa sổ**. Ví dụ Flux **aggregateWindow()** mặc định dùng thời gian _stop làm nhãn _time của giá trị aggregate; InfluxQL GROUP BY time và SQL DATE_BIN thường thể hiện mốc đầu nhóm.

Với môi trường phân tán, dùng **UTC cho event time**, múi giờ địa phương ở tầng hiển thị/báo cáo; nếu nghiệp vụ dùng “ngày làm việc” theo địa phương thì chỉ định rõ mốc và DST. Không so trực tiếp các nhãn cửa sổ của Flux, InfluxQL và SQL nếu chưa đưa về cùng cách căn và cùng nhãn đầu/cuối.

Đối với dashboard, ngoài **mean_5m** cần lưu **sample_count**, **expected_count**, **min**, **max** và nhãn chất lượng. Ví dụ một cửa sổ có **mean = 25,5 °C** nhưng chỉ nhận **1/30** mẫu không thể có mức tin cậy như cửa sổ có **30/30** mẫu.

## 7. Năm tình trạng khác nhau khi “không thấy dữ liệu”

| Quan sát | Ý nghĩa tiềm năng | Cách kiểm chứng |
| --- | --- | --- |
| **Không có row trong khoảng** | Sensor không đo, không gửi, ghi lỗi, retention xóa, query lọc sai hoặc toàn bộ nguồn chưa từng tồn tại. | Đọc raw, log agent/write, auth, retention, tag và phạm vi time. |
| **Có row nhưng field đích thiếu** | Một số field đã gửi nhưng field temperature_c không có ở thời điểm đó. | Đọc schema/field keys và payload thực; đếm đúng field. |
| **Giá trị NULL trong bảng aggregate** | Cửa sổ không có giá trị hợp lệ hoặc hệ query sinh bucket rỗng. | Kiểm tra hàm aggregate và kỹ thuật gap-fill đã áp dụng. |
| **Giá trị 0** | Có thể **thực sự đo bằng 0**, hoặc 0 do query/pipeline điền vào. | Truy dấu field raw và chính sách fill; 0 °C là nhiệt độ hợp lệ, không đồng nghĩa mất mẫu. |
| **Giá trị cũ được lặp lại** | Thiết bị giữ trạng thái hoặc biểu đồ/query dùng carry forward. | Kiểm tra timestamp raw cuối cùng và giới hạn “stale after”. |

**Dữ liệu đến muộn** là tình huống thứ sáu: điểm bị thiếu trong kết quả lúc đầu nhưng xuất hiện khi backfill. Cửa sổ tổng hợp hoặc cảnh báo cần chính sách cập nhật lại khi có late arrivals. Cũng cần phân biệt **hàng đang lưu** với **số lần agent gửi**: ghi trùng và cập nhật trên cùng identity có thể khiến số hàng không phản ánh số request mạng.

## 8. Quyết định xử lý khoảng trống theo ngữ nghĩa

Không có một hàm fill phù hợp mọi dữ liệu. Bắt đầu bằng việc trả lời: “khoảng trống là **không biết**, **chắc chắn bằng 0**, hay **giá trị cũ tiếp tục có hiệu lực**?”.

| Chiến lược | Sử dụng khi | Không nên sử dụng khi |
| --- | --- | --- |
| **Giữ gap/NULL và vẽ đường đứt** | Số đo quan trọng, cần phân biệt phần dữ liệu chưa biết. | Bảng hiển thị phải là lưới đầy đủ mà chưa có cơ chế biểu diễn null. |
| **Không sinh bucket rỗng (skip)** | Danh sách dữ liệu quan sát thực, ưu tiên không tạo giá trị giả. | Phát hiện sensor mất dữ liệu hoặc đánh giá availability chỉ dựa vào số dòng query. |
| **LOCF / carry forward** | Trạng thái thiết bị được định nghĩa giữ giá trị đến event tiếp theo. | Nhiệt độ/điện áp bị ngắt lâu; không có giới hạn tuổi của giá trị. |
| **Nội suy tuyến tính** | Tín hiệu biến đổi tương đối êm, gap ngắn, có điểm ở hai phía và mô hình được phê duyệt. | Gap dài, biến thiên đột biến, chỉ có một đầu mút hoặc cảnh báo an toàn. |
| **Điền 0** | Số sự kiện trong bucket **được xác nhận là đã quan sát đầy đủ** nhưng không có sự kiện. | Phép đo nhiệt độ, CPU, latency, doanh thu hay sensor đang offline. |
| **Ước lượng bằng mô hình** | Phân tích offline có nhãn uncertainty/estimated và được đánh giá sai số. | Ghi đè raw, báo động vận hành hoặc kiểm toán mà không đánh dấu dữ liệu suy diễn. |

Ví dụ ba cửa sổ 1 phút của một sensor:

| Bucket | Số mẫu thô | Mean quan sát | Trình bày trung thực |
| --- | ---: | ---: | --- |
| 10:00 | 6 | 20,0 °C | mean=20,0; count=6; quality=observed |
| 10:01 | 0 | Không xác định | mean=NULL; count=0; quality=missing |
| 10:02 | 5 | 23,0 °C | mean=23,0; count=5; quality=partial |

Phép nội suy có thể **hiển thị 21,5 °C** cho bucket 10:01 từ hai bucket lân cận, nhưng **21,5 là estimate**, không phải nhiệt độ đã đo. Hãy lưu/công bố cờ **is_estimated**, số mẫu gốc và khoảng cách tới hai điểm thật. Nếu alert “nhiệt độ vượt ngưỡng”, thông thường kiểm tra điểm raw thực và freshness riêng; không dùng đường nội suy để kết luận thiết bị an toàn.

**Giới hạn fill theo thời gian:** ví dụ chỉ fill nếu khoảng trống ≤ 20 giây và không có cờ sensor offline; với gap > 20 giây, giữ NULL. Một kết quả last-value-hold không nên sống vô hạn chỉ vì nó là điểm cuối cùng của sensor.

## 9. InfluxDB 1.x — nhận biết khoảng trống với InfluxQL

Giả sử InfluxDB **1.x** có database **iot**, measurement **environment**, field **temperature_c**, tag **sensor**, và dữ liệu đang được ghi hợp lệ. Query theo từng phút trong một giờ gần nhất:

~~~sql
SELECT
  MEAN("temperature_c") AS "mean_c",
  COUNT("temperature_c") AS "sample_count"
FROM "environment"
WHERE time >= now() - 1h
  AND time < now()
  AND "sensor" = 'th-07'
GROUP BY time(1m), "sensor"
fill(null)
~~~

Đây là **InfluxQL**, không phải SQL chuẩn. **GROUP BY time(1m)** gom bản ghi vào cửa sổ; **fill(null)** cho phép biểu diễn nhóm thiếu bằng NULL khi query có series/dữ liệu trong phạm vi thích hợp. Các chế độ phổ biến:

- **fill(null)**: giữ bucket rỗng với giá trị null (mặc định cho loại truy vấn aggregate này).
- **fill(none)**: bỏ timestamp và giá trị của bucket không có dữ liệu.
- **fill(previous)**: dùng kết quả của bucket trước, có nguy cơ che mất dữ liệu.
- **fill(linear)**: nội suy tuyến tính giữa các bucket có giá trị ở hai phía.
- **fill(0)**: điền giá trị 0, **không** đồng nghĩa đã đo 0.

**Giới hạn đáng nhớ:** trong InfluxQL 1.x, nếu **toàn bộ khoảng truy vấn không có điểm nào**, fill có thể không sinh bucket; fill(previous) không lấy giá trị ở ngoài khoảng truy vấn, fill(linear) cần hai đầu có dữ liệu trong phạm vi. Vì thế, một sensor chưa từng ghi điểm **không** tự xuất hiện trong kết quả. Khi cần giám sát toàn bộ inventory, hãy nối với danh sách sensor đang hoạt động hoặc tín hiệu heartbeat độc lập.

InfluxDB OSS 2.x cũng có InfluxQL qua compatibility API khi thiết lập DBRP mapping phù hợp, nhưng ví dụ phần này nhằm vào **1.x**. Nguồn: [InfluxDB 1.x – GROUP BY time và fill()](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).

## 10. InfluxDB OSS 2.x — Flux: raw, count và empty windows

Giả sử InfluxDB **OSS 2.x** có organization **training**, bucket **iot_raw**, phép đo environment và field temperature_c. Dữ liệu raw:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.sensor == "th-07"
  )
  |> sort(columns: ["_time"])
~~~

Truy vấn **số mẫu quan sát** trong mỗi phút:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.sensor == "th-07"
  )
  |> aggregateWindow(
    every: 1m,
    fn: count,
    createEmpty: true
  )
  |> yield(name: "samples_per_minute")
~~~

Truy vấn **trung bình theo mẫu**:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.sensor == "th-07"
  )
  |> aggregateWindow(
    every: 1m,
    fn: mean,
    createEmpty: false
  )
  |> yield(name: "observed_mean_1m")
~~~

**Chi tiết dễ nhầm trong Flux:**

1. **createEmpty: true** tạo **empty tables** cho cửa sổ trống khi dùng aggregate; không nên giả định tất cả client/UI sẽ hiển thị sẵn một hàng có timestamp và 0 cho mỗi bucket. Các hàm **selector** như last có thể loại empty tables theo thiết kế.
2. **createEmpty: false** không sinh empty tables; kết quả mean chỉ gồm các cửa sổ có dữ liệu. Điều đó không phải bằng chứng coverage 100%.
3. **fill(value: 0.0)** hoặc **fill(usePrevious: true)** chỉ thay NULL **trong hàng đang tồn tại**, **không tự tạo các bucket thời gian chưa tồn tại**. Không dùng fill để “chứng minh” đã khôi phục tất cả mẫu.
4. Trong Flux, dữ liệu thường ở dạng **_field/_value**; nếu bỏ lọc _field, một điểm có temperature_c và battery_v có thể bị đếm thành hai giá trị, khiến tỷ lệ đủ mẫu sai.
5. **aggregateWindow** mặc định gắn thời gian kết quả theo **_stop**; so sánh với InfluxQL/SQL cần quy đổi về cùng start/end cửa sổ.

Khi cần bảng **mọi phút trong ngày cho mọi sensor**, tạo lưới mốc dự kiến từ lịch và inventory, nối kết quả truy vấn theo (sensor, bucket_start), sau đó phân biệt NULL/no-data với count=0 đã được xác thực. Nguồn: [Flux aggregateWindow](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) và [OSS 2.x – fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/).

## 11. InfluxDB 3 Core — SQL: DATE_BIN và DATE_BIN_GAPFILL

Trong **InfluxDB 3 Core**, measurement được truy vấn như table. Sản phẩm này hỗ trợ **SQL** và **InfluxQL**, **không hỗ trợ Flux**. Ví dụ có database **iot_raw** và table **environment** với columns time, sensor, temperature_c.

### 11.1. Thống kê các bucket thực sự có dữ liệu

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 minute', time) AS bucket_start,
  sensor,
  COUNT(temperature_c) AS sample_count,
  AVG(temperature_c) AS mean_c,
  MIN(temperature_c) AS min_c,
  MAX(temperature_c) AS max_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND time < now()
  AND sensor = 'th-07'
GROUP BY 1, sensor
ORDER BY bucket_start;
~~~

**DATE_BIN** đưa timestamp về mốc đầu bucket 1 phút, nhưng **không tự tạo hàng cho phút không có dữ liệu**. **COUNT(temperature_c)** đếm giá trị nhiệt độ thực sự có trong hàng; không mặc định nó bằng số slot dự kiến. Nếu cần coverage, ghép với lịch sampling của sensor.

### 11.2. Hiển thị bucket thiếu và chỉ rõ việc ước lượng

Trong **InfluxDB 3 Core** có **DATE_BIN_GAPFILL**, yêu cầu ràng buộc thời gian trên và dưới trong WHERE. Ví dụ minh họa cho một khoảng cố định **[2026-12-07 08:00Z, 08:10Z)**: đổi các mốc này thành khoảng mà cơ sở dữ liệu thực tế đang chứa dữ liệu.

~~~sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
  sensor,
  AVG(temperature_c) AS observed_mean_c
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:10:00Z'
  AND sensor = 'th-07'
GROUP BY 1, sensor
ORDER BY bucket_start;
~~~

**DATE_BIN_GAPFILL** tạo bucket rỗng trong phạm vi phù hợp với giá trị aggregate **NULL**, giúp thấy khoảng không có dữ liệu thay vì chỉ thấy các phút có phép đo. Để phục vụ hiển thị nội suy (chỉ khi đã xác định ngữ nghĩa cho phép), 3 Core hỗ trợ:

~~~sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
  sensor,
  INTERPOLATE(AVG(temperature_c)) AS estimated_mean_c
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:10:00Z'
  AND sensor = 'th-07'
GROUP BY 1, sensor
ORDER BY bucket_start;
~~~

Có thể dùng **LOCF(AVG(temperature_c))** thay cho **INTERPOLATE(AVG(...))** khi muốn giữ quan sát trước, nhưng cả hai đều tạo **giá trị xử lý**, cần gắn nhãn ước lượng ở tầng báo cáo. Đừng dùng kết quả đã fill để tính số mẫu thật hoặc khẳng định sensor còn online. Như những truy vấn dựa trên series đã có dữ liệu, gap-fill không thay thế nguồn inventory để phát hiện một sensor **hoàn toàn chưa có dữ liệu**.

SQL của InfluxDB 3 dùng **DATE_BIN/DATE_BIN_GAPFILL**; không lấy đoạn SQL này dán sang InfluxDB 1.x. Nguồn: [InfluxDB 3 Core – SQL time/date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) và [Fill gaps in data](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/).

### 11.3. Bảng so sánh ba hệ để tránh nhầm cú pháp

| Mục tiêu | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Cửa sổ 1 phút | InfluxQL **GROUP BY time(1m)** | Flux **aggregateWindow(every: 1m, ...)** | SQL **DATE_BIN(INTERVAL '1 minute', time)** |
| Thể hiện gap | **fill(null/none/previous/linear)** | **createEmpty** cho empty tables, **fill** chỉ thay NULL đã có | **DATE_BIN_GAPFILL**, **INTERPOLATE**, **LOCF** |
| Bộ lọc thời gian | WHERE time ... | **range(start:, stop:)** | WHERE time ... |
| Bộ lọc field | Cột field key | **r._field** | Cột field |
| Định danh nguồn | Tags trong WHERE/GROUP BY | Tags và group keys | Tag columns trong WHERE/GROUP BY |
| Ghi chú | fill không tạo series mới khi toàn phạm vi không có điểm | Flux không chạy trên 3 Core | SQL gap-fill là khả năng của 3 Core, không có trong InfluxQL 1.x |

## 12. Thực hành với Telegraf: tạo gap thật và đo lại

Bài lab dưới đây dùng **InfluxDB OSS 2.x** để học bằng Flux; người dùng **3 Core** thay output bằng native plugin phù hợp và chạy query SQL ở mục 11. Mục tiêu là hiểu nguyên nhân gap, **không cần mô phỏng lỗi máy chủ**.

### Bước 1. Chốt hợp đồng thu thập

Giả sử Telegraf thu CPU tổng của một máy mỗi **10 giây**, gửi tới **bucket iot_raw**, org **training**, server 2.x ở http://localhost:8086. Chu kỳ danh nghĩa Δ = 10 giây, nhưng timestamp có jitter; sensor hoặc host đang trong bảo trì phải được loại khỏi thời gian kỳ vọng. Cấu hình mẫu **telegraf.conf**:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "training"
  bucket = "iot_raw"
~~~

Đặt biến môi trường **INFLUX_TOKEN** trước khi chạy agent, bảo đảm token có quyền ghi bucket. Không đưa token thật vào tài liệu hoặc git. Kiểm tra input:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

**--test** in metric ra stdout và **không ghi output**; **--once** thu thập một lượt có gửi output. Sau đó chạy liên tục với **telegraf --config telegraf.conf** theo môi trường vận hành. Lưu ý metric CPU thường có tag **cpu=cpu-total** khi cấu hình totalcpu=true.

### Bước 2. Ghi nhận nhịp lúc bình thường

Cho agent chạy đủ vài phút, truy vấn **Flux OSS 2.x** lấy số điểm **usage_idle** mỗi phút:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -20m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: true)
  |> yield(name: "cpu_samples_per_minute")
~~~

Trong các **phút trọn vẹn**, kỳ vọng xấp xỉ **6 mẫu/phút**. Có thể thấy 5 hoặc 7 nếu lịch không căn UTC, có jitter, khởi động giữa phút, hay dữ liệu đến muộn. So số lượng với timestamp raw trước khi gắn nhãn mất dữ liệu.

### Bước 3. Tạo khoảng trống có kiểm soát

Dừng tiến trình Telegraf một thời gian khoảng **60–90 giây** trong môi trường lab rồi bật lại; ghi chính xác thời điểm dừng/khởi động. Đây là khoảng ngưng thu thập có chủ đích. Query raw:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -20m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> sort(columns: ["_time"])
  |> yield(name: "raw_cpu")
~~~

Quan sát timestamp của điểm trước và sau khi dừng; nếu khoảng trống trùng thời gian ngưng agent, đó là chứng cứ thiếu thu thập. Khi bật lại, Telegraf **không nhất thiết có thể tái tạo** các phép đo CPU lẽ ra đã diễn ra lúc tiến trình ngừng; fill trong query chỉ suy diễn dữ liệu, không khôi phục phép đo thực.

### Bước 4. Phân loại kết quả và lập chính sách

Lập bảng theo mỗi phút: **observed_count**, **expected_count**, **coverage**, **max_gap**, **latest_age**, **reason**, **quality**. Với phút không có mẫu, để mean=NULL; không tự điền CPU=0% hoặc giữ CPU cũ nếu muốn giám sát đúng thời điểm gián đoạn. Chạy kiểm tra một phút bình thường và một phút mất dữ liệu, rồi giải thích sự khác biệt.

Nếu đổi sang **InfluxDB 3 Core** với Telegraf phiên bản hỗ trợ output native (ví dụ 1.38+), phần output được thay bằng:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "iot_raw"
~~~

Giữ input CPU, chuyển sang SQL **DATE_BIN** để đếm, **DATE_BIN_GAPFILL** để xem gap. Ở 3 Core, **database iot_raw** phải tồn tại và token có quyền ghi. Sản phẩm, plugin và endpoint cần được xác minh theo phiên bản đang dùng. **Không chạy Flux trên 3 Core**.

## 13. Cảnh báo và điều tra khoảng mất dữ liệu

Nên có **hai** quy tắc riêng thay vì một quy tắc “vẽ đường cho đẹp”:

| Quy tắc | Ví dụ điều kiện | Mục tiêu | Cách tránh báo động giả |
| --- | --- | --- | --- |
| **No data / stale** | Sensor định kỳ Δ=10 giây, không thấy điểm mới hơn 40–60 giây | Phát hiện agent/device không hoạt động hoặc luồng bị kẹt | Grace period cho jitter, lệnh bảo trì, dữ liệu đến muộn, kiểm tra ingest heartbeat. |
| **Low coverage** | Cửa sổ 5 phút đã đóng và hết grace period, coverage < 95% | Phát hiện mất mẫu rải rác mặc dù sensor vẫn gửi gần đây | Căn lịch/slot, chỉ đếm field hợp lệ, loại thời gian sensor inactive. |

Với **event-driven** không có nhịp bắt buộc, không tạo no-data alert đơn thuần vì “10 phút không có sự kiện”. Dùng heartbeat để kiểm tra producer còn sống, chỉ đối soát sự kiện đã có sequence ID hoặc số sự kiện được kỳ vọng từ hệ nguồn.

Khi phát hiện gap, điều tra theo thứ tự:

1. **Hợp đồng nguồn:** sensor có phải đang hoạt động, lịch có thay đổi, có lịch bảo trì hay không?
2. **Event time:** đồng hồ thiết bị đúng UTC chưa, có timestamp sai precision, tương lai hoặc quá khứ không?
3. **Thu thập:** Telegraf input phát metric đều không, có lỗi parse, metric type sai hoặc plugin dừng không?
4. **Vận chuyển:** backlog/buffer, retry, latency, mất mạng, quá tải batch, drop trước khi ghi?
5. **API ghi:** endpoint, token, quyền, database/bucket, write error và giới hạn ingest?
6. **Lưu trữ:** dữ liệu có bị retention xóa, xung đột schema hoặc ghi lại cùng timestamp/identity không?
7. **Truy vấn/biểu đồ:** đúng measurement, tag, field, time range, timezone, window alignment, NULL/fill và giới hạn query chưa?

Ghi lại sự kiện theo mẫu: sensor/host, UTC bắt đầu–kết thúc, expected/observed slots, độ trễ ingest, lỗi agent/server, tác động dashboard/alert, điểm đã backfill, điểm mất vĩnh viễn, hành động và người sở hữu.

## 14. Bài tập ứng dụng và tiêu chí đánh giá

**Tình huống:** một hệ giám sát nhà kính có **120 cảm biến nhiệt độ**, mỗi cảm biến gửi **một điểm mỗi 30 giây**. Một bộ cảm biến cửa ra vào chỉ phát sự kiện khi mở/đóng. Hệ thống cần dashboard theo 5 phút và cảnh báo khi cảm biến nhiệt độ ngừng gửi.

**Yêu cầu thiết kế:**

1. Chỉ rõ **temperature_c** là field, **sensor_id/site** là tags, **timestamp** là thời điểm đo; phân biệt event time và thời gian nhận.
2. Tính **số điểm dự kiến**: 120 / 30 = **4 điểm/giây** trên toàn hệ, **345.600 điểm/ngày** nếu hệ chạy trọn 24 giờ và mỗi phép đo là một điểm; **10 điểm/5 phút/cảm biến** trên cửa sổ căn lịch.
3. Nếu một cảm biến có **8/10** slot hợp lệ trong một cửa sổ, tính coverage = **80%**, giải thích vì sao mean trên 8 điểm vẫn có thể hiển thị bình thường nhưng không đảm bảo đại diện cho 5 phút.
4. Xây dựng **một truy vấn raw**, **một truy vấn count/5m** và **một cách hiển thị gap** theo đúng sản phẩm InfluxDB được chọn; ghi rõ InfluxQL/Flux/SQL.
5. Quyết định khi nào giữ NULL, khi nào có thể LOCF hoặc interpolate và giới hạn độ dài gap; mô tả cách đánh dấu ước lượng.
6. Cảnh báo **sensor no-data** và **low coverage** của chuỗi nhiệt độ; phân tích vì sao bộ cảm biến cửa **không** nên dùng cùng điều kiện “thiếu 10 mẫu mỗi 5 phút”.
7. Thử ngắt agent, đọc log và dữ liệu trước/sau, phân biệt gap gây bởi nguồn, đường ghi hay query; nêu phương án khi dữ liệu đến muộn.

**Tiêu chí đạt:** kết quả có bảng mốc dự kiến so với thực nhận, công thức coverage đúng mẫu, query đúng phiên bản, nguyên tắc điền gap không làm sai dữ liệu gốc và có cách phát hiện sensor hoàn toàn im lặng.

### Câu hỏi tự kiểm tra

1. Hai phép đo có timestamp 10:00:00 và 10:00:30: đã thiếu hai mẫu 10 giây chưa? **Chưa chắc**; cần biết lịch danh nghĩa và ngữ nghĩa của nguồn.
2. Vì sao **0 °C** và “không có điểm nhiệt độ” phải khác nhau? Vì 0 là phép đo hợp lệ, còn không có điểm là thiếu quan sát.
3. Một cửa sổ không có record trong Flux, có thể dùng **fill(value: 0.0)** để chắc chắn tạo đủ timestamp không? **Không**; Flux fill chỉ thay NULL trong dữ liệu đã có, không tạo lưới thời gian.
4. Vì sao cảm biến có coverage 100% trong giờ trước vẫn có thể cần no-data alert? Vì nó có thể ngừng gửi ngay sau cửa sổ đánh giá.
5. Khi nào **trung bình theo mẫu** khác **trung bình theo thời gian**? Khi khoảng cách giữa các mẫu không đều và giả định trạng thái giữa các phép đo ảnh hưởng trọng số.
6. Vì sao cần danh sách sensor dự kiến từ inventory? Bởi sensor chưa từng ghi điểm không thể tự xuất hiện chỉ từ các group tồn tại trong InfluxDB.
7. Vì sao không được coi kết quả **INTERPOLATE** hoặc **LOCF** là bằng chứng đã đo đủ? Vì các giá trị bổ sung chỉ được suy ra từ mẫu khác, không phải phép đo gốc.

## 15. Tài liệu kỹ thuật để đối chiếu phiên bản

Các hành vi fill/window có thể thay đổi giữa sản phẩm hoặc bản phát hành; khi triển khai phải dùng tài liệu ứng với **đúng InfluxDB 1.x, OSS 2.x, 3 Core/Enterprise**:

- [InfluxDB 1.x — GROUP BY time và fill()](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): các chế độ null, none, previous, linear và các giới hạn khi không có điểm.
- [Flux aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/): cửa sổ thời gian, timeSrc mặc định _stop, createEmpty và hành vi empty tables.
- [InfluxDB OSS 2.x — fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/): fill chỉ sửa NULL trong các hàng có sẵn.
- [InfluxDB 3 Core — SQL date_bin và date_bin_gapfill](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): cú pháp cửa sổ và khoảng trống.
- [InfluxDB 3 Core — Fill gaps in data](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/): interpolate, locf và điều kiện ràng buộc time range.
- [Telegraf — Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): chạy kiểm tra input và phân biệt chế độ --test, --once.

**Ghi nhớ:** một điểm bị thiếu không phải giá trị bằng 0; không có event chưa chắc là lỗi; một đường biểu đồ được nối đẹp chưa chắc là dữ liệu thật. Với InfluxDB, **sampling contract + dữ liệu raw + chất lượng từng cửa sổ + kiểm soát dữ liệu đến muộn** quan trọng ngang với câu lệnh query.
