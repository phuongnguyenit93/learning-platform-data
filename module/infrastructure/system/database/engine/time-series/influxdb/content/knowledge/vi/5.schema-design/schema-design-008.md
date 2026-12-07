# Schema rộng, schema thưa và tách table theo mẫu truy cập

> **Chương:** Thiết kế schema  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Trọng tâm:** Thiết kế table InfluxDB phù hợp với dữ liệu đo theo thời gian, cách truy vấn và vòng đời vận hành. Ví dụ chính dùng **InfluxDB 3 Core** và **SQL**; những khác biệt với InfluxDB 1.x/2.x được chỉ rõ khi liên quan.

## 1. Mục tiêu và bài toán xuất phát

Hãy hình dung một nhà máy có máy bơm, công tơ và cảm biến cửa. Mỗi 10 giây máy bơm gửi nhiệt độ, áp suất; mỗi phút công tơ gửi năng lượng tích lũy; còn cảm biến cửa chỉ gửi sự kiện khi trạng thái thay đổi. Một người thiết kế đề xuất đổ toàn bộ vào table `plant_data`, mỗi phép đo thêm một cột mới. Ban đầu chỉ có ba cột, nhưng một năm sau table có hàng trăm cột và phần lớn hàng không chứa giá trị cho đa số cột.

Thiết kế này có thể **ghi được dữ liệu** nhưng khiến việc lưu, tìm, tổng hợp và giám sát khó hơn. Bài học trả lời câu hỏi cốt lõi: **khi nào giữ nhiều field trong một table, khi nào dữ liệu trở nên quá rộng/thưa, và khi nào nên tách table dựa trên mẫu truy cập thực tế?**

Sau bài này, người học có thể:

1. Phân biệt **schema rộng** (*wide*) với **schema thưa** (*sparse*) và giải thích vì sao chúng không hoàn toàn đồng nghĩa.
2. Nhận diện schema thưa do trộn nhiều loại thiết bị, tần suất lấy mẫu khác nhau hoặc trường dữ liệu xuất hiện có điều kiện.
3. Chọn table theo **đơn vị quan sát, tag/field, nhịp ghi và mẫu truy vấn**, thay vì tạo một table cho tất cả hoặc một table cho mỗi thiết bị.
4. Đánh giá chi phí của việc tách table: số lượng table, số thao tác ghi file, truy vấn nhiều table, retention và khả năng dựng dashboard.
5. Thực hành viết line protocol và SQL trên **InfluxDB 3 Core**, đọc cấu trúc table, kiểm tra giá trị thiếu và phát hiện dấu hiệu cần tái thiết kế.

## 2. Nhắc lại mô hình cần có để thiết kế đúng

Trong InfluxDB 3, dữ liệu nằm trong **database → table → các hàng có timestamp**. Đối với người đã dùng các phiên bản trước:

| InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core |
| --- | --- | --- |
| `database` cùng retention policy | `bucket` trong organization | `database` với chính sách retention của database |
| `measurement` | `measurement` | `table` |
| InfluxQL | Chủ yếu Flux; InfluxQL qua cơ chế tương thích khi được cấu hình | SQL hoặc InfluxQL; **không hỗ trợ Flux** |

Một điểm line protocol ví dụ:

```text
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600000000000
```

- **Table:** `pump_telemetry` là nhóm phép đo liên quan.
- **Tag:** `site` và `device_id` là nhãn dạng chuỗi, thường dùng lọc/nhóm và tham gia **khóa chính**.
- **Field:** `temperature_c`, `pressure_bar`, `online` là dữ liệu đo/trạng thái, có kiểu xác định.
- **Timestamp:** số nguyên cuối là thời gian Unix **nano giây**, ở ví dụ tương ứng 2025-01-01 00:00:00 UTC.

Trong một table, danh tính điểm là **tag set + timestamp**. Hai field khác nhau với **hai timestamp khác nhau** tạo thành hai hàng; field **không** là thành phần khóa. Nếu hệ thống cần hai quan sát trong cùng một mẫu, nên cho chúng vào **một điểm có chung timestamp thực sự** ngay từ collector. Không chủ động làm tròn nhiều sự kiện độc lập về cùng timestamp chỉ để giảm số hàng, cũng không coi ghi trùng khóa là một cơ chế `UPDATE` giao dịch có bảo đảm.

InfluxDB 3 Core dùng **schema-on-write**: khi ghi hợp lệ, table/cột có thể được tạo và mở rộng; các cột đã xác định kiểu dữ liệu phải tiếp tục được ghi đúng kiểu. Vì vậy, **ghi được trong lần đầu** không chứng minh schema phù hợp khi dữ liệu tăng gấp hàng nghìn lần.

## 3. Schema rộng (*wide schema*) là gì?

**Schema rộng** là table có **nhiều cột tag và/hoặc field**. Số cột không phụ thuộc trực tiếp vào số hàng hay số giá trị khác nhau của một tag:

- Một table có 12 cột nhưng 100 triệu hàng **không phải schema rộng chỉ vì nhiều hàng**.
- Một table có 400 cột nhưng 1.000 hàng đã là schema rộng.
- Tag `device_id` có 20.000 giá trị là **cardinality cao**, không phải 20.000 cột. Ở InfluxDB 3, cardinality tag được xử lý rất khác 1.x/2.x; vẫn phải tính chi phí lọc, khóa và số tag, nhưng đừng đánh đồng cardinality với độ rộng cột.

### 3.1. Khi schema rộng gây hại

Giả sử một gateway tự sinh một field cho mỗi metric Prometheus:

```text
service_metrics,region=apac,host=h07 metric_a=10.2,metric_b=3.1,...,metric_z=4.9 ...
```

Trong thực tế, các điểm đến từ những exporter khác nhau hiếm khi cùng chứa tất cả các field. Theo tài liệu InfluxData, table có quá nhiều cột có thể làm tăng:

1. **Chi phí ingest và lưu bền:** server phải xử lý schema và tổ chức nhiều cột khi ghi, flush và nén.
2. **Chi phí sắp xếp:** quá nhiều **tag** làm khóa chính dài hơn, có thể ảnh hưởng quá trình sort.
3. **Chi phí query:** `SELECT *` phải đọc nhiều cột không cần thiết, trả payload lớn; việc thực thi trên table quá rộng tốn tài nguyên hơn.
4. **Độ phức tạp quản trị:** khó biết field nào thực sự thuộc loại phép đo nào, khó ổn định kiểu và giám sát schema drift.

**Giới hạn phiên bản:** InfluxDB 3 **Core** cho phép tối đa **500 cột/table**, tính cả cột `time`, tức tổng tag và field tối đa **499 cột**. Đây là **giới hạn kỹ thuật**, không phải “mục tiêu nên thiết kế 499 field”. Phiên bản/edition khác cần kiểm tra hạn mức riêng. Khi ghi vượt giới hạn, server từ chối yêu cầu ghi.

### 3.2. Schema rộng không luôn sai

Một thiết bị phát đồng thời 15 tín hiệu vào **cùng timestamp**, dashboard thường đọc 12 trong số đó để chẩn đoán, tất cả đều có ý nghĩa trong cùng một phép lấy mẫu. Giữ chúng trong **một table với 15 field** có thể đơn giản và hiệu quả hơn tách thành 15 table: ít hàng `NULL`, không phải nối nhiều tập dữ liệu, tag được quản lý nhất quán. Ngay cả nhiều cột hơn vẫn có thể chấp nhận nếu **mọi hàng tương đối đầy đủ** và truy vấn cần chúng cùng nhau.

Vì thế, **độ rộng** phải đánh giá kết hợp với **độ đầy đủ của hàng, số tag, kiểu field, kiểu truy vấn và tài nguyên thực đo**. Không có con số “10 cột là tốt, 20 cột là xấu” áp dụng cho mọi workload.

## 4. Schema thưa (*sparse schema*) là gì?

**Schema thưa** là table mà **phần lớn hàng thiếu giá trị ở nhiều cột**, thường hiển thị `NULL` trong kết quả truy vấn. InfluxDB không tự đổi dữ liệu thiếu thành 0. Một field vắng mặt có nghĩa là **không có phép đo/giá trị đó ở điểm ấy**, khác với “đo được bằng 0”.

### 4.1. Ví dụ dễ gặp: gộp thiết bị không cùng loại

Ba điểm sau hợp lệ nhưng rất khác nhau về mặt ngữ nghĩa:

```text
plant_data,site=hn01,device_id=p07 temperature_c=38.4 1735689600
plant_data,site=hn01,device_id=p07 energy_kwh_total=1200.2 1735689605
plant_data,site=hn01,device_id=door03 door_open=true 1735689610
```

Giả sử khi ghi dùng `precision=s`. Table logic có ba cột field:

| time (UTC) | device_id | temperature_c | energy_kwh_total | door_open |
| --- | --- | ---: | ---: | --- |
| 00:00:00 | p07 | 38.4 | NULL | NULL |
| 00:00:05 | p07 | NULL | 1200.2 | NULL |
| 00:00:10 | door03 | NULL | NULL | true |

Nếu **chỉ xét ba field này**, có 3 giá trị thực trên `3 hàng × 3 field = 9` ô; tỷ lệ giá trị tồn tại là `3/9 = 33,3%`, còn **66,7% ô thiếu**. Đây chỉ là phép đếm minh họa **độ đầy đủ**, không phải tỷ lệ byte lưu trên đĩa: Arrow/Parquet có cách nén, biểu diễn null và overhead riêng.

Một table có 300 field mà **mỗi bản ghi chỉ có 2–3 field** vừa **rộng** vừa **thưa**. Nhưng bảng 300 field mà mỗi bản ghi có đủ 300 field là **rộng nhưng không thưa**; bảng 8 field mà mỗi hàng chỉ có 1 field là **thưa nhưng không quá rộng**.

### 4.2. Thưa vì ghi từng field ở thời điểm khác nhau

Giả sử máy bơm đo hai tín hiệu nhưng collector gửi hai điểm không đồng bộ:

```text
pump_readings,site=hn01,device_id=p07 temperature_c=38.4 1735689600
pump_readings,site=hn01,device_id=p07 pressure_bar=2.1 1735689601
```

Hai timestamp khác nhau tạo hai hàng có các field còn lại là `NULL`. Nếu hai tín hiệu thực sự được lấy **cùng lúc**, gom thành:

```text
pump_readings,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1 1735689600
```

Nhưng nếu nhiệt độ và áp suất thực tế được lấy lệch nhau 1 giây, **đừng sửa lại thời gian lịch sử** chỉ để “làm đẹp” bảng. Có thể chọn hai table theo nhịp lấy mẫu, hoặc giữ hai hàng và chấp nhận thưa nếu dashboard cần cả hai trong cùng một nhóm và chi phí chấp nhận được. Một truy vấn cần **lấy mẫu lại theo cửa sổ thời gian** phải định nghĩa rõ cách tính trung bình, lần cuối hay nội suy; `NULL` không tương đương 0.

### 4.3. Đo mức độ thưa thay vì đoán bằng cảm giác

Trong SQL InfluxDB 3, `COUNT(field)` đếm số giá trị **không null**, `COUNT(*)` đếm số hàng. Ví dụ trên một table đã tồn tại:

```sql
SELECT
  COUNT(*) AS total_points,
  COUNT(temperature_c) AS points_with_temp,
  COUNT(pressure_bar) AS points_with_pressure
FROM pump_readings
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z';
```

Để so sánh nhiều field, dùng **một tập thời gian mẫu đủ đại diện**. Nếu `temperature_c` xuất hiện trên 99% hàng và `pressure_bar` chỉ xuất hiện trên 1%, phải tìm nguyên nhân: hai nhịp lấy mẫu khác nhau, thiết bị không hỗ trợ áp suất, hay pipeline thất thoát? Thiết kế lại chỉ hợp lý sau khi trả lời nguyên nhân và kiểu truy vấn cần có.

## 5. Quy tắc nền: một table nên chứa một nhóm quan sát đồng nhất

Tài liệu InfluxData khuyến nghị các hàng trong cùng table có **tập tag/field tương đối đồng nhất**. Đồng nhất không có nghĩa mỗi hàng bắt buộc có đủ mọi field; cảm biến có thể mất một giá trị, một field tùy chọn có thể không có. Đồng nhất nghĩa là các hàng kể về **cùng một loại quan sát**, có đơn vị, timestamp và mục đích truy vấn tương thích.

Một câu hỏi hữu ích trước khi đặt tên table:

> “Nếu truy vấn 100 hàng ngẫu nhiên của table này, liệu tôi có thể giải thích **mỗi hàng tượng trưng cho điều gì** bằng một câu duy nhất?”

Ví dụ “một lần đo trạng thái nhiệt/áp suất của một máy bơm” phù hợp với `pump_telemetry`. “Một phép đo nhiệt độ **hoặc** một sự kiện cửa mở **hoặc** tổng năng lượng hàng giờ **hoặc** lỗi HTTP” thì thường đã quá dị thể.

### 5.1. Cùng sự kiện quan sát → có thể giữ chung table

Nếu `temperature_c` và `pressure_bar` đến cùng lúc, cùng `site` và `device_id`, thường truy vấn và biểu diễn chung, hãy giữ trong một điểm `pump_telemetry`. Lợi ích là một hàng tự chứa thông tin cho phép đo đó, dễ lấy tương quan thời điểm và ít field trống.

### 5.2. Khác tần suất, ngữ nghĩa hoặc truy vấn → cân nhắc tách

Một chỉ số năng lượng tích lũy `energy_kwh_total` mỗi 60 giây có bản chất khác nhiệt độ mẫu mỗi 10 giây. Sự kiện `overheat` chỉ xuất hiện khi có biến cố cũng khác metric định kỳ. Nếu trộn cả ba vào một table, các hàng event và năng lượng chủ yếu có `NULL` ở cột nhiệt/áp suất. Nếu dashboard chủ yếu đọc nhiệt/áp suất 10 giây, table bị pha trộn làm truy vấn khó và tốn công lọc.

### 5.3. Không tách chỉ vì “một field thì một table”

Tách `temperature_c` và `pressure_bar` ra hai table khi luôn đi cùng nhau có thể làm số table gấp đôi, số luồng ghi tăng và dashboard phải join/đồng bộ timestamp. **Mục tiêu là tạo vài nhóm dữ liệu có cấu trúc rõ**, không tối đa hóa số table.

## 6. Thiết kế theo mẫu truy cập (*query/access patterns*)

Trước khi chọn table, hãy liệt kê những truy vấn/biểu đồ/cảnh báo thực sự cần chạy. Cấu trúc theo **đường đọc quan trọng**, đồng thời bảo đảm luồng ghi và kích thước dữ liệu phù hợp.

| Mẫu truy cập phổ biến | Điều kiện lọc/nhóm | Gợi ý schema và lý do |
| --- | --- | --- |
| Xem nhiệt độ, áp suất **cùng một máy bơm** trong 15 phút | `time`, `site`, `device_id` | Một `pump_telemetry` với hai field cùng mẫu; lọc một table, ít `NULL` |
| Đồ thị **năng lượng theo giờ** trên công tơ | `time`, `meter_id`, `site` | `meter_energy` với field năng lượng/tổng công suất cùng chu kỳ, không trộn với sự kiện cửa |
| Đếm sự kiện **mở cửa** theo vị trí | `time`, `site`, `event_type` | `door_events` riêng nếu event rời rạc, schema khác metric định kỳ |
| Phân tích lỗi của từng dịch vụ | `time`, `service`, `region`, `status_code` | Metric `http_requests` tập trung các field cùng đơn vị quan sát, hoặc `http_error_events` riêng nếu lưu mỗi event |
| Theo dõi 20 metric hệ thống luôn lấy đồng thời | `time`, `host` | Một/vài table theo nhóm metric (CPU, memory, disk) tùy truy vấn; không mặc định 20 table |
| Cảnh báo cảm biến **im lặng** | `time`, `device_id` | Có thể truy vấn timestamp điểm mới nhất trên table heartbeat hoặc đo gốc; thiếu dữ liệu không phải field bằng 0 |

### 6.1. Thứ tự tag phục vụ truy vấn

Ở **InfluxDB 3 Core**, **lần ghi đầu tiên định hình thứ tự cột/tag vật lý** của table; các tag được dùng để lọc nhiều nhất nên đặt trước. Ví dụ truy vấn thường lọc `site` rồi `device_id` thì:

```text
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1 1735689600
```

Tốt hơn việc đưa các nhãn động, ít được dùng ở đầu một table mới. Tag thêm sau sẽ đứng ở cuối thứ tự đã định. Đừng nhầm **thứ tự tag ảnh hưởng bố trí/sort dữ liệu** với **định danh logic của điểm**: danh tính vẫn là tập tag cùng timestamp.

Với InfluxDB 1.x/2.x, việc chọn tag còn chịu ảnh hưởng mạnh từ **series cardinality** trong engine TSM; InfluxDB 3 dùng kiến trúc khác và có thể hỗ trợ tag cardinality cao hơn nhiều. Vẫn cần chọn số lượng tag có mục đích vì khóa quá phức tạp có chi phí.

### 6.2. Tách table cũng có chi phí

InfluxDB 3 Core có giới hạn hiện hành **2.000 table trên toàn bộ database** và **5 database** trên một instance. Càng nhiều table có thể giúp engine xác định phạm vi dữ liệu cần đọc chính xác hơn; nhưng trong cấu hình object storage, nhiều table thường dẫn đến nhiều thao tác `PUT`/file Parquet và chi phí vận hành cao hơn.

Ví dụ **không nên** tự động tạo:

```text
pump_p00001
pump_p00002
...
pump_p20000
```

cho 20.000 thiết bị. Đây là 20.000 table, vượt giới hạn Core, trong khi **một table `pump_telemetry` với tag `device_id`** biểu diễn được mỗi thiết bị và tránh tăng số table theo số đối tượng.

Tách còn làm phức tạp truy vấn cần nhiều nhóm dữ liệu. SQL của InfluxDB 3 **hỗ trợ JOIN**, nhưng `JOIN` bằng `time` chỉ khớp khi timestamp thật sự bằng nhau. Dữ liệu từ cảm biến 10 giây và công tơ 1 phút không tự động có quan hệ thời gian một-một; phải **tổng hợp theo cửa sổ tương ứng** hoặc sử dụng logic ghép theo thời gian được kiểm nghiệm. Không tính chi phí này sẽ tạo thiết kế “table nào cũng đẹp riêng” nhưng dashboard khó xây.

### 6.3. Phân loại theo retention và người tiêu thụ

Retention thường áp dụng ở **cấp database** của InfluxDB 3 Core. Nếu raw 10 giây chỉ giữ 14 ngày nhưng rollup giờ phải giữ 6 tháng, cần cân nhắc **database khác chính sách**, pipeline tổng hợp hoặc hệ lưu lịch sử phù hợp với giới hạn edition. Chỉ tách ra hai table trong **cùng database** không tự tạo ra hai chính sách retention độc lập. Đồng thời, InfluxDB 3 Core được tối ưu cho truy vấn khoảng thời gian ngắn; phạm vi một truy vấn mặc định chỉ **khoảng 72 giờ**, không đồng nghĩa dữ liệu sẽ bị xóa sau 72 giờ.

## 7. Ví dụ thiết kế lại hệ thống IoT

**Yêu cầu:** 2.000 máy bơm, 200 công tơ và 500 cửa từ nhiều nhà máy. Giám sát nhiệt/áp suất máy bơm mỗi 10 giây; công tơ báo năng lượng tích lũy mỗi 60 giây; cửa phát trạng thái thay đổi bất kỳ lúc nào.

**Truy vấn quan trọng:**

1. Trong 15 phút, hiển thị đường nhiệt độ và áp suất của một máy bơm.
2. Mỗi giờ, tính mức tăng năng lượng tiêu thụ của từng công tơ.
3. Trong 5 phút, đếm số sự kiện mở cửa ở một `site`.
4. Phát cảnh báo máy bơm quá nóng liên tiếp và thiết bị không gửi dữ liệu quá thời hạn.

### 7.1. Thiết kế gộp quá mức

```text
plant_data,site=hn01,device_id=p07,type=pump temperature_c=38.4,pressure_bar=2.1 1735689600
plant_data,site=hn01,device_id=m11,type=meter energy_kwh_total=1200.2 1735689600
plant_data,site=hn01,device_id=door03,type=door door_open=true,event_type="opened" 1735689605
```

Trong table này, `type` giúp phân loại nhưng không làm các cột trở nên đồng nhất. Mỗi nhóm thiết bị có phần lớn field của các nhóm kia là `NULL`. Nếu tiếp tục thêm field từ hàng trăm loại sensor, table có thể vừa rộng vừa thưa. Query cũng phải mang thêm điều kiện `type` và xử lý hàng không chứa field muốn tính.

### 7.2. Phương án tách theo đơn vị quan sát

```mermaid
flowchart TD
    SRC["Nguồn: gateway, Telegraf, ứng dụng"] --> N["Chuẩn hóa nhãn, đơn vị và timestamp"]
    N --> P["pump_telemetry"]
    N --> E["meter_energy"]
    N --> D["door_events"]
    P --> QP["Dashboard nhiệt/áp suất + cảnh báo"]
    E --> QE["Báo cáo năng lượng + rollup"]
    D --> QD["Đếm event + điều tra trạng thái"]
```

| Table đề xuất | Một hàng là gì? | Tag khuyến nghị | Field điển hình | Tần suất |
| --- | --- | --- | --- | --- |
| `pump_telemetry` | Một lần lấy mẫu máy bơm | `site`, `device_id` | `temperature_c` float, `pressure_bar` float, `online` bool | 10 giây |
| `meter_energy` | Một lần đọc công tơ | `site`, `meter_id` | `energy_kwh_total` float, `power_kw` float | 60 giây |
| `door_events` | Một sự kiện thay đổi cửa | `site`, `device_id`, `event_type` | `event_id` string, `severity` int, `message` string | Theo sự kiện |

Ví dụ line protocol sau dùng **timestamp giây** vì dễ đọc; khi gửi bằng CLI ở phần thực hành, bắt buộc `--precision s`:

```text
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.9,pressure_bar=2.2,online=true 1735689610
meter_energy,site=hn01,meter_id=m11 energy_kwh_total=1200.2,power_kw=5.7 1735689600
door_events,site=hn01,device_id=door03,event_type=opened event_id="evt-0001",severity=1i,message="Door opened" 1735689605
```

Các điểm giờ khác nhau thuộc table khác nhau; `pump_telemetry` có field ổn định, `meter_energy` không còn tạo hàng trống ở nhiệt/áp suất. Để **đếm mỗi sự kiện riêng biệt**, cần xét thiết kế `event_id` và timestamp: nếu hai event của cùng `site,device_id,event_type` có cùng timestamp đến độ chính xác đã chọn, chúng có **cùng khóa logic** dù `event_id` là field khác. Có thể dùng thời gian sự kiện đủ chính xác hoặc mô hình định danh bằng tag sau khi đo chi phí; với dữ liệu kiểm toán/bất biến nên có kho sự kiện nguồn và quy tắc chống bản tin lặp.

**Vì sao ba table hợp lý?** Chúng phản ánh ba nhịp phát dữ liệu và ba tuyến truy vấn độc lập. **Vì sao không chia `temperature_c` và `pressure_bar` tiếp?** Chúng đồng thời và thường xuất hiện trong cùng truy vấn; chia quá nhỏ tạo thêm việc ghép dữ liệu.

### 7.3. Truy vấn theo đường đọc

**Tìm máy bơm nóng trong khoảng thời gian cụ thể:**

```sql
SELECT device_id, MAX(temperature_c) AS max_temp_c
FROM pump_telemetry
WHERE site = 'hn01'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
GROUP BY device_id
HAVING MAX(temperature_c) > 38.5;
```

**Đọc năng lượng tích lũy của công tơ:**

```sql
SELECT time, meter_id, energy_kwh_total, power_kw
FROM meter_energy
WHERE site = 'hn01'
  AND meter_id = 'm11'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
ORDER BY time;
```

Muốn báo cáo **điện năng tiêu thụ**, đừng lấy `SUM(energy_kwh_total)` trên một counter tích lũy. Phải lấy **độ tăng** giữa các lần đo hợp lệ, xử lý reset, mất mẫu và thay công tơ. Schema tốt không sửa được phép thống kê sai.

**Đếm các sự kiện cửa mở theo phút** (chỉ chính xác nếu một hàng tương ứng một sự kiện đã khử trùng theo yêu cầu):

```sql
SELECT
  DATE_BIN(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS minute_start,
  site,
  COUNT(*) AS opened_events
FROM door_events
WHERE event_type = 'opened'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY 1, site
ORDER BY minute_start, site;
```

Điểm chung của ba truy vấn là **lọc đúng thời gian, tag và table trước khi tổng hợp**. Khi biểu diễn trực quan, truy vấn chọn các cột cần dùng (`SELECT time, temperature_c`) thường phù hợp hơn `SELECT *` trên schema quá rộng.

## 8. Quy trình quyết định tách/gộp table

Không cần công thức cứng để xác định “mỗi table có bao nhiêu field”. Có thể làm theo sáu bước sau:

**Bước 1 — Lập danh sách đường đọc:** mỗi dashboard, cảnh báo, tác vụ phân tích và API đọc các field nào, lọc theo tag nào, cần khoảng thời gian/độ phân giải nào? Ghi lại số lần chạy và mức quan trọng của từng truy vấn.

**Bước 2 — Mô tả một hàng:** một lần đo thiết bị, một snapshot của máy chủ, một mẫu hệ thống hay một sự kiện? Nếu không định nghĩa nhất quán “một hàng” thì rất dễ gây sparse và đếm sai event.

**Bước 3 — Nhóm field cùng nhịp và cùng mục đích:** các field được sinh cùng timestamp, cần đọc chung và có kiểu ổn định là ứng viên cho **một table**. Các nhóm khác cadence hoặc cấu trúc thì cân nhắc **nhiều table**.

**Bước 4 — Ước tính độ rộng và độ thưa:** số tag/field thực tế, bao nhiêu field có mặt ở phần lớn hàng, mức độ thay đổi của schema trong tương lai. Đừng đợi chạm **500 cột** mới tách.

**Bước 5 — Tính chi phí tách:** số table tổng, dữ liệu phải JOIN hoặc tổng hợp liên table, tác động tới object storage, chính sách lưu giữ và cơ chế phân quyền. Đánh đổi giữa **giảm scan một table** và **tăng chi phí quản trị nhiều table**.

**Bước 6 — Thử bằng workload đại diện:** chạy ingest với dữ liệu đủ nhiều, truy vấn thật trong dashboard, theo dõi thời gian phản hồi, dung lượng, bộ nhớ, số file ghi, lỗi type/schema và mức `NULL`. Chọn thiết kế bằng số đo thay vì trực giác.

### Ma trận ra quyết định nhanh

| Tình huống | Mặc định cân nhắc | Khi nào thay đổi? |
| --- | --- | --- |
| 8–20 field cùng thiết bị, cùng thời điểm, luôn đọc chung | Giữ cùng table | Nếu các field rất ít khi cùng xuất hiện, có khác biệt lớn về truy vấn hoặc retention |
| Một table có 300 cột nhưng mỗi điểm chỉ chứa 2 field | Tách theo nhóm dữ liệu/tần suất | Nếu là bài toán đặc biệt có lợi rõ khi chung table và đã benchmark |
| 10.000 thiết bị cùng một schema | Một table có tag `device_id` | Tách theo loại thiết bị/schema khác nhau hoặc giới hạn quy mô được đo thực tế |
| Nhiều event types với payload rất khác | Table theo nhóm sự kiện cùng cấu trúc | Nếu chỉ dùng vài field chung như `event_type`, `severity`, có thể giữ bảng event thống nhất |
| Đọc một metric độc lập rất thường xuyên, chỉ có một field | Table riêng cho loại metric đó có thể hợp lý | Nếu số lượng metric tạo ra quá nhiều table và đường đọc vẫn cần kết hợp |
| Raw 10 giây và rollup 1 giờ | Table raw và rollup tách biệt; xem xét database/retention | Nếu retention và độ phân giải phù hợp chung, có thể tổ chức khác nhưng phải chứng minh dễ query |

## 9. Thực hành có thể chạy trên InfluxDB 3 Core

**Điều kiện:** server InfluxDB 3 Core đã hoạt động trên `http://127.0.0.1:8181`, có CLI `influxdb3` và token được phép tạo database/ghi/truy vấn. Các lệnh dùng **PowerShell**. Chỉ làm trên database thử nghiệm `schema_shapes_lab`; nếu database đã tồn tại, bỏ qua lệnh tạo. Timestamp cố định năm 2025 để kết quả tái lập được, vì vậy **không lọc bằng `now() - 15 minutes`** trong phần lab.

### 9.1. Tạo database thử nghiệm và ghi ba loại điểm

```powershell
# Thay bằng token thử nghiệm do hệ thống cấp.
$env:INFLUXDB3_AUTH_TOKEN = '<TOKEN_LAB>'

# Chỉ chạy nếu database chưa tồn tại.
influxdb3 create database schema_shapes_lab

# Đọc line protocol từ stdin: --precision s nghĩa là timestamp dạng giây.
@'
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.9,pressure_bar=2.2,online=true 1735689610
meter_energy,site=hn01,meter_id=m11 energy_kwh_total=1200.2,power_kw=5.7 1735689600
door_events,site=hn01,device_id=door03,event_type=opened event_id="evt-0001",severity=1i,message="Door opened" 1735689605
'@ | influxdb3 write --database schema_shapes_lab --precision s
```

Ba table được tạo khi ghi lần đầu vào Core (schema-on-write). Trên InfluxDB 3 Core không bắt buộc gọi SQL `CREATE TABLE` trước; cũng không dùng cú pháp Flux để đọc các table này.

### 9.2. Kiểm tra các cột và dữ liệu

```powershell
influxdb3 query --database schema_shapes_lab "SHOW TABLES"
influxdb3 query --database schema_shapes_lab "SHOW COLUMNS IN pump_telemetry"
influxdb3 query --database schema_shapes_lab "SHOW COLUMNS IN meter_energy"
influxdb3 query --database schema_shapes_lab "SHOW COLUMNS IN door_events"
influxdb3 query --database schema_shapes_lab "SELECT time, site, device_id, temperature_c, pressure_bar FROM pump_telemetry WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:01:00Z' ORDER BY time"
```

Kiểm tra rằng `pump_telemetry` chỉ có cột dành cho máy bơm, không “thừa” `energy_kwh_total` và `event_id`; các table còn lại có cấu trúc riêng. Sau đó đo mức đầy đủ field của table máy bơm:

```sql
SELECT
  COUNT(*) AS n_rows,
  COUNT(temperature_c) AS n_temperature,
  COUNT(pressure_bar) AS n_pressure
FROM pump_telemetry
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z';
```

Với dữ liệu đã nạp ở bước 9.1, dự kiến `n_rows = 2`, `n_temperature = 2` và `n_pressure = 2`. Đây là kiểm tra **cấu trúc và độ đầy đủ**; không chứng minh server đã tối ưu trong production.

### 9.3. So sánh với thiết kế trộn (đọc hiểu, chưa cần ghi)

```text
# Đây là mô hình gộp cần đánh giá, KHÔNG gửi vào database lab:
all_device_data,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1 1735689600
all_device_data,site=hn01,device_id=m11 energy_kwh_total=1200.2 1735689600
all_device_data,site=hn01,device_id=door03 door_open=true 1735689605
```

Nếu mở rộng từng ngày với nhiều loại thiết bị, hãy tính số cột tổng và tỷ lệ field có mặt. Đừng kết luận “tách luôn nhanh hơn” chỉ từ ba dòng demo. Cần đo trên số lượng hàng, chiều truy vấn và tần suất ghi tương đương hệ thống thật.

## 10. Telegraf, ingest và nguy cơ tạo schema ngoài ý muốn

Telegraf định hình **tên measurement/table, tag và field** trước khi chuyển dữ liệu đến InfluxDB. Cấu hình input/plugin, các phép đổi tên, bộ lọc và parser có thể tạo ra schema rất khác dự định.

**Trường hợp đáng lưu ý: Prometheus → Telegraf → InfluxDB 3 Core.** Tài liệu InfluxData khuyến nghị dùng `metric_version = 1` cho `inputs.prometheus`: mỗi tên metric trở thành tên metric/table tương ứng, tạo dữ liệu có cấu trúc “dày” hơn. Với `metric_version = 2`, tên các metric Prometheus được ánh xạ thành **các field của một measurement chung**, dễ tạo **table rộng và thưa** trong InfluxDB 3 Core. Nhưng nếu nguồn chứa **hàng nghìn metric khác nhau**, version 1 cũng làm tăng số table; cần kiểm kê, chọn lọc tên metric và cân đối hạn mức table thực tế.

Ví dụ cấu hình **Telegraf 1.38 trở lên**:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  metric_version = 1

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUX_TOKEN}"
  database = "schema_shapes_lab"
```

`http://localhost:9100/metrics` là endpoint minh họa, cần thay bằng nguồn thực tế. Trong PowerShell, đặt biến môi trường dùng chung với Telegraf:

```powershell
$env:INFLUX_TOKEN = '<TOKEN_LAB>'
telegraf --config .\telegraf.conf --test
```

`--test` dùng xem metric được parser tạo ra trước khi thực hiện ghi lâu dài; cấu hình Telegraf thực sự cần file `telegraf.conf` với ít nhất một input và một output, và phải kiểm tra nguồn metric có hoạt động. Khi đã đúng schema thì chạy `telegraf --config .\telegraf.conf` hoặc qua service manager thích hợp. Output `influxdb_v3` dùng API native InfluxDB 3; đối với Telegraf cũ hoặc InfluxDB 1.x/2.x, cần chọn output và cấu hình theo đúng phiên bản (không thể sao chép nguyên ví dụ này).

Với IoT, một MQTT parser phát bất kỳ JSON key nào thành field là nguy cơ tạo cột động (ví dụ `sensor_123_temperature`, `sensor_456_temperature`). **Mã thiết bị nên thành giá trị của tag `device_id`**, còn `temperature_c` là tên field ổn định. Với HTTP/application metrics, đừng nhúng region hoặc instance vào tên measurement (ví dụ `cpu_us-east-1_node7`) nếu có thể dùng tag `region` và `host`.

## 11. Đánh giá và cải tiến khi hệ thống đã chạy

Trong production, theo dõi những tín hiệu có thể phản ánh một schema thiếu phù hợp:

| Tín hiệu | Cách kiểm tra | Hành động có điều kiện |
| --- | --- | --- |
| Số cột/table tăng liên tục | `SHOW COLUMNS IN <table>` và kiểm kê tên field | Chặn key động, chuẩn hóa schema, cân nhắc chia theo loại phép đo |
| Phần lớn cột bị `NULL` | Dùng `COUNT(field)` / `COUNT(*)` trên khoảng mẫu | Xác định nguyên nhân: nguồn khác loại, thiếu mẫu, cadence lệch; tách nếu nhóm thực sự độc lập |
| Truy vấn `SELECT *` tốn tài nguyên | Xem SQL dashboard và thời gian phản hồi | Chỉ chọn cột cần thiết, thêm điều kiện tag và time |
| Cần JOIN liên tục sau khi tách | Kiểm tra các luồng dashboard ghép nhiều table | Xem lại nhóm field cùng nhịp, cân nhắc rollup và query chuẩn hóa theo cửa sổ |
| Nhiều table mới sinh từ ID | Theo dõi tổng số table; so với giới hạn Core | Đổi tên table cố định, chuyển ID thành tag |
| Lỗi ghi dữ liệu do type conflict | Log Telegraf và phản hồi InfluxDB | Sửa parser/kiểu trước khi ingest, không lặng lẽ đổi kiểu cột |
| Chi phí lưu object tăng | Số file/PUT, dung lượng Parquet, throughput | Kiểm soát số table, batch, cardinality tag, query và retention |

### 11.1. Cân nhắc di chuyển schema cũ

Không có một lệnh “chia table” duy nhất giúp tái tổ chức mọi dữ liệu lịch sử mà vẫn giữ nguyên tất cả tính chất. Khi phát hiện `all_device_data` quá rộng/thưa, có thể:

1. **Thiết kế table mới** với tên, tag, field và timestamp rõ ràng; không thay đổi tùy tiện ý nghĩa một cột đã được lưu.
2. **Cập nhật pipeline đầu ghi** để gửi dữ liệu mới tới table mới, kiểm soát thời điểm chuyển và idempotency. Nếu gửi kép tạm thời, định nghĩa cách dashboard tránh đếm kép.
3. **Xử lý dữ liệu lịch sử** bằng đường đọc/xuất/biến đổi/ghi lại tương thích với **edition và khả năng query** đang sử dụng; với InfluxDB 3 Core phải tính giới hạn cửa sổ truy vấn khoảng 72 giờ và dung lượng thực.
4. **Đối chiếu số điểm, độ đầy đủ, kiểu dữ liệu, timestamp và kết quả truy vấn** giữa phiên bản cũ/mới trước khi chuyển dashboard/cảnh báo.
5. **Quản lý retention và kế hoạch rollback**: không xóa dữ liệu cũ chỉ vì đường ghi mới đã chạy; kiểm tra backup và tính toàn vẹn theo SLA của tổ chức.

Với dữ liệu chuỗi thời gian, việc “thêm table” đôi khi đơn giản hơn đổi lại các quyết định đã được cố định bởi lần ghi đầu tiên: thứ tự tag, kiểu field và thành phần khóa.

## 12. Bài tập tình huống và đáp án định hướng

**Tình huống:** một công ty có 8.000 cảm biến thuộc ba dòng:

- Nhiệt/độ ẩm: mỗi 10 giây gửi `temperature_c` và `humidity_pct` cùng timestamp; dashboard đọc hai trường cùng lúc.
- Vibration: mỗi 100 mili giây gửi `vibration_rms`; dashboard thường chỉ quan tâm các cảm biến rung có độ lệch lớn.
- Thiết bị cửa: chỉ gửi sự kiện `opened`/`closed`, có mã sự kiện và timestamp nguồn.

Một đề xuất tạo **một table `all_sensors`**, gộp tất cả field và các tên field động `temp_device_001`, `temp_device_002`…; đề xuất thứ hai tạo **một table cho mỗi ID cảm biến**; đề xuất thứ ba dùng **ba table `climate_samples`, `vibration_samples`, `door_events`**.

Hãy trả lời:

1. Vì sao đề xuất một table có tên field động vừa tạo **schema rộng** vừa tạo **schema thưa**? Có thể ước tính số cột sẽ tăng theo số cảm biến ra sao?
2. Vì sao một table theo từng thiết bị sẽ tạo **8.000 table**, vượt giới hạn **2.000 table** của InfluxDB 3 Core hiện hành?
3. Vì sao `climate_samples` có thể chứa **hai field** cùng lúc, trong khi `vibration_samples` nên tách khỏi nhóm climate? Thời điểm và tần suất nào ảnh hưởng đến lựa chọn?
4. Chọn tag cụ thể cho mỗi table. Nếu dashboard lọc `site` trước rồi `device_id`, thứ tự tag ban đầu nên là gì?
5. Nếu cần đếm event cửa duy nhất trong một phút, vì sao `COUNT(*)` chưa chắc là số sự kiện duy nhất khi upstream gửi lại cùng event? Giải quyết ở nguồn ra sao?
6. Nếu báo cáo tổng hợp phải tồn tại 12 tháng, còn dữ liệu rung thô chỉ cần 7 ngày, tách table **trong cùng một database** đã đủ để có hai retention khác nhau chưa? Đề xuất một kiến trúc dữ liệu phù hợp edition.
7. Lập kế hoạch đo thử để chứng minh phương án ba table tốt hơn hai phương án còn lại: số cột, phần trăm field không null, độ trễ query, tốc độ ingest, số table và chi phí lưu.

**Định hướng:** phương án ba table là ứng viên khởi đầu tốt bởi ba **đơn vị quan sát** và nhịp lấy mẫu khác nhau. Nhưng đáp án đầy đủ phải chứng minh bằng workload truy vấn, không chỉ nói “tách table thì nhanh”; thiết kế có thể thay đổi nếu các metric thực sự luôn được đọc cùng nhau, retention hoặc cách tính chi phí khác dự kiến.

## 13. Tài liệu đối chiếu chính thức

Các tài liệu sau nên đọc đúng **edition và phiên bản** đang chạy; chúng giải thích các lựa chọn trong bài:

1. [InfluxDB 3 Core – Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): tránh schema rộng/thưa, tổ chức table đồng nhất, tag order và chọn kiểu dữ liệu.
2. [InfluxDB 3 Core – Manage databases](https://docs.influxdata.com/influxdb3/core/admin/databases/): giới hạn **5 database**, **2.000 table**, **500 cột/table** và chi phí số table/PUT.
3. [InfluxDB 3 Core – Best practices for writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): ghi batch và tầm quan trọng của thứ tự tag.
4. [InfluxDB 3 Core – Line protocol and write API](https://docs.influxdata.com/influxdb3/core/write-data/) và [CLI `influxdb3 write`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): timestamp, precision, cú pháp ghi.
5. [InfluxDB 3 Core – Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/) và [SQL JOIN reference](https://docs.influxdata.com/influxdb3/core/reference/sql/join/): lọc, group, tính toán, kết hợp table.
6. [InfluxDB 3 Core – Telegraf configuration](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): `metric_version = 1` khi thu Prometheus và output `influxdb_v3`.
7. [InfluxDB 3 Core – Query limitation](https://docs.influxdata.com/influxdb3/core/get-started/query/): giới hạn khoảng thời gian truy vấn Core và ngôn ngữ truy vấn tương ứng.
8. [InfluxDB OSS 2.x – Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/): đối chiếu với các mô hình cũ, đặc biệt về cardinality.

**Điểm cần nhớ:** Schema tốt không phải schema ít cột nhất hay nhiều table nhất. Với InfluxDB 3, hãy giữ **các field thuộc cùng một lần quan sát và cùng đường truy vấn** ở chung table; chia các nhóm **khác ngữ nghĩa, nhịp lấy mẫu và mục đích đọc** khi việc tách giúp giảm schema rộng/thưa mà không tạo chi phí table/JOIN không đáng có. Kiểm chứng bằng dữ liệu và truy vấn thật trước khi nhân rộng.
