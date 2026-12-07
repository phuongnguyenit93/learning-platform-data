# Field key, field value và các kiểu dữ liệu được hỗ trợ trong InfluxDB

> **Chương:** Mô hình dữ liệu  
> **Phạm vi:** InfluxDB cho metrics hạ tầng, cảm biến và sự kiện; trọng tâm là cách biểu diễn, ghi, truy vấn và duy trì **field key – field value** qua InfluxDB 1.x, 2.x và 3.  
> **Quy tắc nền tảng:** Field key là **tên đại lượng**, field value là **giá trị quan sát có kiểu**. Kiểu được xác định khi phân tích dữ liệu ghi, không phải khi nhìn vào tên field. Hãy giữ một kiểu ổn định cho từng đại lượng.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Chỉ đúng field key, field value, tag, measurement/table và timestamp trong một dòng **InfluxDB line protocol**.
2. Ghi hợp lệ năm kiểu field value: **float64, int64, uint64, string, boolean**; biết khi nào viết hậu tố `i`, `u` và cặp dấu ngoặc kép.
3. Giải thích khác biệt giữa `temperature=28`, `temperature=28i` và `temperature="28"`, cũng như nguyên nhân lỗi **field type conflict**.
4. Phân biệt ràng buộc kiểu trong engine TSM của InfluxDB 1/2 với schema cột của **InfluxDB 3 Core/Enterprise**.
5. Thiết kế field key ổn định, tránh field động, schema quá rộng, trường hợp thiếu giá trị và nhầm tag thành field.
6. Kiểm tra dữ liệu bằng InfluxQL 1.x, Flux 2.x và SQL/InfluxQL 3, đồng thời chuẩn hóa loại field bằng Telegraf.

**Tên sản phẩm quan trọng:** InfluxDB OSS 1.x/2.x dùng engine TSM; InfluxDB 3 Core/Enterprise dùng engine thế hệ 3 với bảng/cột và SQL. Một số dịch vụ Cloud cũng dùng engine 3, nhưng endpoint, quota và cách quản trị có thể khác. Ví dụ lệnh cần chạy ở **đúng** sản phẩm, không được đổi tên dịch vụ rồi giả định toàn bộ API giống nhau.

## 2. Field nằm ở đâu trong một point?

Line protocol biểu diễn dữ liệu quan sát theo dạng:

~~~text
measurement[,tag_key=tag_value,...] field_key=field_value[,field_key=field_value,...] [timestamp]
~~~

Một cảm biến ở nhà máy TP.HCM gửi:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1,battery_mv=3300i,bytes_rx=900u,online=true,state="ok" 1735689600000000000
~~~

Đọc dòng trên:

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Measurement / table | `factory_sensor` | Nhóm dữ liệu; v1/v2 gọi *measurement*, v3 hiển thị như *table* |
| Tag keys/values | `site=hcm`, `device=s17` | Metadata có giá trị chuỗi, phục vụ định danh/lọc/phân nhóm |
| **Field keys** | `temperature_c`, `humidity_pct`, `battery_mv`, `bytes_rx`, `online`, `state` | Tên các đại lượng/số đo/trạng thái |
| **Field values** | `28.6`, `62.1`, `3300i`, `900u`, `true`, `"ok"` | Giá trị có kiểu, tương ứng từng field key |
| Timestamp | `1735689600000000000` | Unix epoch **nano giây** = `2025-01-01T00:00:00Z` |

**Bắt buộc:** Một point phải có **ít nhất một field**. Tag set và timestamp có thể bị lược bỏ theo cú pháp line protocol; khi bỏ timestamp, server gắn thời điểm nhận. Không thể ghi một point chỉ có measurement + tags mà không có field.

### 2.1. Vì sao key và value là hai khái niệm khác nhau?

- **Field key** là tên thuộc tính, ví dụ `temperature_c`, có kiểu **string cho tên**. Bản thân key không có hậu tố kiểu; `temperature_c_i` không tự biến giá trị thành integer.
- **Field value** là dữ liệu quan sát: `28.6` là float, `28i` là signed integer, `"28"` là string.
- Một measurement/table có nhiều field keys. Một point có thể ghi nhiều field values **cùng timestamp và cùng tag set**.
- Cùng một field key xuất hiện qua nhiều thời điểm, mang các giá trị khác nhau nhưng nên luôn có **một kiểu dữ liệu nhất quán**.

Hình dung dạng bảng sau khi ghi vào InfluxDB 3:

| time (UTC) | site (tag) | device (tag) | temperature_c (float) | humidity_pct (float) | battery_mv (int) | bytes_rx (uint) | online (bool) | state (string) |
|---|---|---|---:|---:|---:|---:|---|---|
| 2025-01-01 00:00:00 | hcm | s17 | 28.6 | 62.1 | 3300 | 900 | true | ok |
| 2025-01-01 00:01:00 | hcm | s17 | 28.9 | 61.7 | 3298 | 940 | true | ok |

Trong engine TSM cũ, field values lưu theo cơ chế time series; hình dung dạng bảng vẫn hữu ích cho truy vấn InfluxQL. Trong Flux (InfluxDB 2), dữ liệu thường được truy vấn ở dạng **long format** với `_measurement`, `_field`, `_value`, `_time`, rồi dùng `pivot` nếu cần thành dạng cột.

### 2.2. Field khác tag ở điểm nào?

| Câu hỏi | Tag | Field |
|---|---|---|
| Giá trị là loại gì? | **String** | Float, integer, unsigned integer, boolean, string |
| Ví dụ hợp lý | `site=hcm`, `device=s17`, `line=A` | `temperature_c=28.6`, `online=true`, `error_count=3i` |
| Thường dùng để | Mô tả nguồn/nhóm, lọc theo chiều dữ liệu | Lưu giá trị đo và thực hiện phép tính |
| Ảnh hưởng series key | Có, vì tag set tạo danh tính series/point | Không tạo danh tính series mới |
| Lọc/hiệu năng trên TSM v1/v2 | Tag được lập chỉ mục phù hợp cho các bộ lọc thường xuyên | Field không được lập chỉ mục giống tag |
| Trên InfluxDB 3 | Cột tag tham gia khóa chính với timestamp, cần kiểm soát số tag | Cột field có kiểu cố định; số lượng field ảnh hưởng độ rộng bảng |

**Ví dụ chọn sai:** `device=s17` đưa vào field string làm việc lọc theo thiết bị khó tối ưu trên TSM; ngược lại `temperature_c=28.6` đưa vào tag khiến mỗi giá trị nhiệt độ sinh một tag value mới, gây cardinality lớn và mất ý nghĩa số học khi truy vấn như một field.

## 3. Năm kiểu field value được hỗ trợ

Line protocol của InfluxDB 2.x và InfluxDB 3 Core hỗ trợ các kiểu cơ bản sau; v1.x cần đối chiếu bản minor cụ thể nếu dùng unsigned integer. Đây là **kiểu của field value**, không phải kiểu timestamp và cũng không phải kiểu của tag.

| Kiểu | Cú pháp line protocol | Phạm vi/diễn giải | Dùng cho |
|---|---|---|---|
| **Float (float64)** | `value=28.6`; `value=28`; `value=-1.2e3` | Số thực IEEE 754 64 bit; **kiểu mặc định** của literal số không có hậu tố | Nhiệt độ, độ ẩm, tỷ lệ, CPU usage, điện áp |
| **Signed integer (int64)** | `value=42i`; `value=-5i` | Số nguyên có dấu 64 bit từ **−9.223.372.036.854.775.808** đến **9.223.372.036.854.775.807** | Counter, số lượng lỗi có thể cộng/trừ, số bước |
| **Unsigned integer (uint64)** | `value=42u`; `value=0u` | Số nguyên không dấu 64 bit từ **0** đến **18.446.744.073.709.551.615** | Số byte, số lượng sự kiện/counter không âm cần khoảng rộng |
| **Boolean** | `value=true` hoặc `value=false` | Trạng thái logic, không có dấu ngoặc kép | Online/offline, relay, lỗi có/không |
| **String** | `value="ok"`; `value="sensor ready"` | Chuỗi văn bản, **phải dùng ngoặc kép đôi** | Trạng thái mô tả, thông điệp/sự kiện ngắn |

### 3.1. Float: thiếu hậu tố kiểu nghĩa là float

~~~text
temperature_test sample=28
temperature_test sample=28.0
temperature_test sample=2.8e1
~~~

Ba biểu thức trên đều là literal **float** trong line protocol. Đặc biệt:

~~~text
sensor_count value=100
~~~

`100` ở đây **không tự trở thành integer** dù không có phần thập phân. Nếu field sẽ là integer, viết `100i` hoặc `100u` ngay từ lần ghi đầu tiên. Float64 chỉ biểu diễn chính xác mọi số nguyên tới **2^53**; không nên lưu các counter rất lớn bằng float nếu yêu cầu chính xác tuyệt đối.

### 3.2. Integer: hậu tố `i` nằm sát số

~~~text
factory_counter,site=hcm error_count=3i
factory_counter,site=hcm correction=-2i
~~~

Ví dụ không hợp lệ hoặc khác nghĩa:

| Cú pháp | Điều gì xảy ra |
|---|---|
| `error_count=3` | Đây là **float**, không phải signed integer |
| `error_count=3i` | Signed integer hợp lệ |
| `error_count=3.5i` | Không phải literal signed integer hợp lệ |
| `error_count="3"` | String; không thể tổng hợp số nếu chưa chuyển đổi |
| `error_count=3 i` | Dấu cách tách field set khỏi timestamp; cú pháp sai mục đích |

Đặt giới hạn min/max trước khi ingest. Khi counter tăng quá giới hạn, cân nhắc unsigned, chia thước đo thành nhiều phần hoặc lưu ở hệ thống chuyên biệt; **không âm thầm đổi field key cũ sang float/string**.

### 3.3. Unsigned integer: hậu tố `u`, không chấp nhận số âm

~~~text
network_traffic,host=gw01 bytes_rx=184467u
network_traffic,host=gw01 packets_rx=0u
~~~

Unsigned hữu ích cho counter không âm và có khoảng lớn. Tuy nhiên không phải mọi client library/hệ thống xuống dòng/JSON đều xử lý `uint64` với độ chính xác tuyệt đối; đặc biệt JavaScript `Number` chỉ bảo toàn số nguyên đến `2^53 - 1`. Nên dùng kiểu integer phù hợp của client, `BigInt` hoặc chuỗi khi cần truyền đủ 64 bit.

**Chú ý version:** InfluxDB OSS 2.x và InfluxDB 3 Core/Enterprise tài liệu hóa `u`; khi vận hành InfluxDB 1.x đời cũ, hãy tra khả năng hỗ trợ unsigned tại bản đang chạy và thử một point trước khi chọn schema sản xuất.

### 3.4. Boolean: `true` không giống `"true"`

~~~text
device_state,site=hcm online=true
device_state,site=hcm alarm=false
device_state,site=hcm alarm=t
device_state,site=hcm online=FALSE
~~~

Trong line protocol, các biểu diễn boolean được hỗ trợ gồm `t`, `T`, `true`, `True`, `TRUE` và `f`, `F`, `false`, `False`, `FALSE`. Nên chuẩn hóa về `true`/`false` vì dễ đọc và giảm lỗi khi tích hợp. `alarm="false"` là **string**, không phải boolean; `alarm=0` là float, không phải boolean.

Các biểu thức boolean khi ghi **không đồng nhất** với cú pháp của ngôn ngữ truy vấn. Ví dụ Flux, SQL và InfluxQL có quy tắc riêng cho hằng boolean và toán tử so sánh; không chép một raw value trong line protocol làm nguyên cả mệnh đề query.

### 3.5. String: chỉ dùng cặp ngoặc kép đôi

~~~text
machine_event,site=hcm message="sensor ready"
machine_event,site=hcm state="warning"
machine_event,site=hcm detail="said \"check now\""
~~~

Quy tắc:

- `"warning"` là field string, `warning` không có dấu kép **không hợp lệ** như một string field value.
- `'warning'` bằng dấu nháy đơn không phải cú pháp bao chuỗi field trong line protocol.
- Trong một string field value, cần escape **ngoặc kép `\"`** và **dấu gạch chéo ngược `\\`** khi đó là ký tự dữ liệu.
- Dấu phẩy hoặc dấu cách **bên trong chuỗi đã được bao bằng dấu kép** không cần escape như cú pháp tag/field key.
- InfluxDB line protocol không hỗ trợ giá trị object, array, date hoặc null như những **kiểu field riêng**. Nếu nguồn là JSON, cần trích field có kiểu tương ứng; chỉ serialize thành string khi chấp nhận không truy vấn từng thuộc tính.

Chuỗi rất dài làm tăng lưu trữ/chi phí query, đặc biệt nếu chứa JSON log nguyên khối; dùng time series cho các thuộc tính sự kiện cần tổng hợp và cân nhắc log store hoặc object store cho nội dung lớn.

## 4. Field key: quy tắc đặt tên, phân biệt chữ hoa và escape

Field key luôn là **tên dạng string**, ví dụ `temperature_c`, `cpu_usage_pct`, `error_count`. Tên nên ổn định qua mọi thiết bị/agent và mang **một ý nghĩa nghiệp vụ rõ**.

Các tên sau là **những field khác nhau**:

~~~text
temperature_c
Temperature_C
temperature
temp_c
~~~

InfluxDB phân biệt chữ hoa/chữ thường. Nếu mỗi team viết một kiểu, schema bị phân mảnh và dashboard phải xử lý nhiều cột; hãy thống nhất `snake_case` hoặc quy ước tương đương.

### 4.1. Đặt tên theo thước đo, không theo giá trị

| Nên dùng | Tránh | Lý do |
|---|---|---|
| `temperature_c=28.6` | `temperature_28_6=1i` | Giá trị không được nhúng vào field key |
| `humidity_pct=60.2` | `humidity="60.2%"` | Field số cho phép aggregate và cảnh báo ngưỡng |
| `error_count=3i` | `error_count="3"` | Giữ integer, tránh parse/cast khi query |
| `online=true` | `online="yes"` | Trạng thái nhị phân nên dùng boolean |
| `signal_dbm=-72.5` | `signal=-72.5` không mô tả đơn vị | Hậu tố đơn vị giúp tránh nhầm |
| `event_type="overheat"` | Tạo field `overheat=true`, `low_battery=true` theo từng loại bất kỳ | Giữ tập cột ổn định; nếu loại sự kiện nhiều, xem xét dùng tag `event_type` có kiểm soát |

Một field key không nên đồng thời mang ºC và °F, hay CPU percent và load factor, ở các thiết bị khác nhau. Chuyển về **đơn vị chuẩn trước ingest** hoặc đặt tên/metadata đủ phân biệt.

### 4.2. Escape trong line protocol

Với table/measurement, tag keys/values và field key, dấu cách, dấu phẩy hoặc dấu bằng có thể là ký tự cú pháp; vị trí nào được dùng thì phải escape theo quy tắc của phần đó:

| Phần | Các ký tự cần escape |
|---|---|
| Measurement/table | Dấu phẩy `,` và dấu cách |
| Tag key / tag value | Dấu phẩy `,`, dấu bằng `=` và dấu cách |
| **Field key** | Dấu phẩy `,`, dấu bằng `=` và dấu cách |
| Field **string value** | Ngoặc kép `"` và backslash `\` |

Ví dụ minh họa parser line protocol truyền thống (phù hợp khi engine cho phép các tên chứa khoảng trắng):

~~~text
sensor\ room,site=ho\ chi\ minh temp\ c=28.6
~~~

Tuy nhiên, **InfluxDB 3 Core có quy tắc đặt tên chặt hơn**: table name/tag key/field key phải bắt đầu bằng chữ hoặc số và sử dụng ký tự chữ, số, `-`, `_` theo tài liệu hiện hành. Bởi vậy, đừng lấy cú pháp escape được parser chấp nhận trên v1/v2 để giả định đó là **tên hợp lệ** trên v3. Mẫu tên chạy tốt liên thế hệ:

~~~text
sensor_room,site=ho_chi_minh temp_c=28.6
~~~

Khi query bằng SQL, nếu tên có ký tự đặc biệt hoặc trùng keyword SQL thì phải quote **identifier** theo cú pháp SQL. Trong InfluxQL, tên field thường đặt trong cặp dấu ngoặc kép. **Ngoặc kép của SQL/InfluxQL** và **ngoặc kép bao field string trong line protocol** phục vụ mục đích khác nhau.

### 4.3. Đừng dùng cùng tên cho tag key và field key

~~~text
# Anti-pattern: vừa tag status vừa field status
machine,site=hcm,status=active status="active"
~~~

Trên TSM v1/v2, tên trùng có thể làm query xuất hiện cột có hậu tố `_1` và đòi hỏi phân biệt `::tag`/`::field`. InfluxDB 3 lưu tags và fields dưới dạng cột chung của table và **từ chối** trường hợp trùng tên cột. Nên chọn một mục đích rõ:

~~~text
# status là tag: nhóm nhanh theo trạng thái
machine,site=hcm,status=active temperature_c=28.6

# hoặc status là field string: giá trị sự kiện, không trùng tag
machine,site=hcm status="active",temperature_c=28.6
~~~

Hai dòng trên chỉ là **hai phương án thiết kế**, không ghi chúng đồng thời vào cùng một table v3 vì `status` đổi vai trò từ tag sang field. Quyết định trước khi bắt đầu pipeline dữ liệu.

## 5. Một field có được đổi kiểu theo thời gian?

### 5.1. TSM ở InfluxDB 1.x/2.x: ràng buộc trong shard

Trên engine TSM, **một field key của một measurement không được đổi kiểu bên trong cùng shard**. Ví dụ cùng measurement:

~~~text
sensor_v1,site=hcm temperature_c=28.6 1735689600000000000
sensor_v1,site=hcm temperature_c=29i 1735689660000000000
~~~

Nếu hai timestamps nằm trong **cùng shard**, điểm thứ hai có thể bị lỗi:

~~~text
field type conflict: input field "temperature_c" on measurement
"sensor_v1" is type integer, already exists as type float
~~~

Nếu điểm rơi vào **shard khác**, engine TSM có thể giữ **nhiều kiểu** cho cùng field key qua các shard. Điều đó không có nghĩa schema đúng: câu truy vấn qua thời gian có thể gặp kết quả thiếu/méo, cast ngoài ý muốn hoặc cần tách theo kiểu. Tài liệu v2 hướng dẫn dùng `SHOW FIELD KEYS` để phát hiện nhiều field types và InfluxQL `"temperature_c"::float`/`::integer` khi cần truy vấn dữ liệu cũ.

**Không bao giờ chọn “đợi sang shard sau rồi đổi kiểu” làm chiến lược migration.** Cần chuẩn hóa ingest hoặc tạo field/measurement/bucket mới và di chuyển có kiểm chứng.

### 5.2. InfluxDB 3 Core/Enterprise: schema-on-write, ràng buộc cột

InfluxDB 3 sử dụng **schema-on-write**:

1. Điểm đầu tiên ghi vào table tạo hoặc mở rộng schema: mỗi field key thành cột với kiểu tương ứng; tags thành cột chuỗi.
2. Những point về sau được kiểm tra theo kiểu cột đã tồn tại.
3. Cùng field key với kiểu khác bị từ chối vì **schema conflict**; không có quy tắc “đổi kiểu qua shard mới” như TSM.
4. Có thể thêm **field key mới** vào table trong giới hạn cột, nhưng không thể tự do tái định nghĩa kiểu cột cũ bằng cách ghi một loại value khác.

~~~text
# Ghi đầu tiên: schema gán temperature_c = float64
sensor_v3,site=hcm,device=s17 temperature_c=28.6 1735689600000000000

# Hợp lệ: cùng field key, cùng float64
sensor_v3,site=hcm,device=s17 temperature_c=29.0 1735689660000000000

# Sai kiểu nếu gửi cùng table/database:
sensor_v3,site=hcm,device=s17 temperature_c=30i 1735689720000000000
~~~

Ngay cả khi thiết bị vừa đổi firmware, không viết `temperature_c=30i` nếu schema trước đó là float. Chuẩn hóa thành `temperature_c=30.0` ở adapter/Telegraf trước khi ghi.

### 5.3. So sánh theo thế hệ

| Vấn đề | InfluxDB 1/2 (TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|
| Field value types | Float, signed int, unsigned int theo phiên bản, boolean, string | Float, signed int, unsigned int, boolean, string |
| Khi tạo field mới | Khi ghi point, không cần `CREATE TABLE` | Khi ghi point, cột được đưa vào schema-on-write |
| Field key cùng tên nhưng kiểu khác | Bị từ chối trong **cùng shard**, có thể tồn tại ở shard khác | Bị từ chối vì **kiểu cột của table không khớp** |
| Thiếu một field ở một thời điểm | Không có field value cho point đó | Cột tương ứng của row đọc ra có thể là `NULL` |
| Field và tag trùng tên | Có thể dẫn đến truy vấn khó phân biệt | Không cho phép cùng tên cột |
| Truy vấn trường giá trị | InfluxQL hoặc Flux theo thế hệ | SQL hoặc InfluxQL; **không hỗ trợ Flux** |
| Hướng thay đổi loại dữ liệu | Field/measurement/bucket mới và backfill; có thể cast khi query | Tạo field/table mới và backfill; giữ schema cột ổn định |

**Phạm vi của bảng:** đây là cơ chế chung và hành vi tài liệu hóa của các dòng sản phẩm. Dịch vụ Cloud riêng có quota/schema limits/nhóm quyền và biến thể API khác nhau; khi gặp lỗi, xác nhận cả **sản phẩm** lẫn **phiên bản**.

## 6. Thiếu field value, null và schema thưa

Không phải cảm biến nào cũng đo đủ giá trị ở mọi thời điểm. Giả sử thiết bị có nhiệt độ và độ ẩm nhưng một lần đọc độ ẩm thất bại:

~~~text
env,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1 1735689600000000000
env,site=hcm,device=s17 temperature_c=28.7 1735689660000000000
~~~

Lần đo thứ hai chỉ có `temperature_c`. Không nên tự gán `humidity_pct=0` vì số 0 là **giá trị đo thực** có thể làm sai AVG/MIN và cảnh báo. Đồng thời, line protocol **không có literal field NULL** kiểu `humidity_pct=null`; token đó không hợp lệ như một giá trị typed null.

Đối với InfluxDB 3, khi SQL đọc dòng thiếu `humidity_pct`, cột đó thường được biểu diễn như `NULL`. Các hàm tổng hợp như `AVG(humidity_pct)` thường bỏ qua `NULL`, khiến số mẫu khác với tổng số dòng; người dùng phải hiểu chuyện này khi đánh giá KPI và alert.

**Ba cách thiết kế hợp lý:**

1. **Bỏ field không đo được** nhưng tiếp tục ghi các đại lượng đo được, và kiểm tra số lượng mẫu theo field khi báo cáo.
2. Ghi thêm field chất lượng như `humidity_valid=false` hoặc mã lỗi định danh như `sensor_error_code=12i` nếu nghiệp vụ cần phân biệt “không đo được” với “chưa gửi”.
3. Nếu thiết bị ngừng gửi **toàn bộ** point, dùng cảnh báo thiếu dữ liệu/heartbeat, không cố tạo point không có field.

Đừng trải một table duy nhất với hàng nghìn field ít khi xuất hiện. InfluxDB 3 cảnh báo **wide/sparse schema** làm tăng tài nguyên ghi, lưu và truy vấn. Nên nhóm các loại số đo tương đồng trong những table/measurement có cấu trúc ổn định.

### 6.1. Có thể “xóa” giá trị của một field bằng cách ghi null?

Không. Line protocol không có lệnh “set field thành NULL” trong một point cũ. Quy trình xóa dữ liệu, cập nhật schema và retention phụ thuộc phiên bản; không được dùng một value rỗng như `field=` hoặc `field=""` để ngầm xóa số đo. `field=""` là **string rỗng có kiểu string**, và có thể gây xung đột nếu field vốn là numeric.

## 7. Số học, cảnh báo và hành vi khi query

Mục tiêu của dữ liệu chuỗi thời gian thường là tính mean, max, rate, percentile hoặc ngưỡng. Kiểu field ảnh hưởng trực tiếp đến kết quả:

| Thước đo | Field hợp lý | Lưu ý |
|---|---|---|
| Nhiệt độ 28,6 °C | `temperature_c=28.6` | Float vì có thập phân |
| Số lần lỗi trong chu kỳ | `error_count=3i` | Integer; zero thực sự nghĩa là không phát sinh lỗi |
| Tổng byte nhận | `bytes_rx=900u` | Unsigned counter; cần xử lý reset/wrap khi tính rate |
| Trạng thái kết nối | `online=true` | Boolean; kiểm tra tỷ lệ online theo thiết kế |
| Loại sự kiện | `event_type="overheat"` hoặc tag `event_type=overheat` có kiểm soát | Chọn theo nhu cầu lọc/nhóm và cardinality |

**Các phép tổng hợp cần cân nhắc:**

- `AVG(temperature_c)` hợp lý với field float; khác với lấy trung bình của chuỗi `"28.6"`.
- `SUM(error_count)` cần hiểu **counter tuyệt đối** hay **số lỗi mới trong khoảng**, tránh cộng nhiều bản snapshot của counter tích lũy.
- `MAX(bytes_rx) - MIN(bytes_rx)` có thể sai khi counter reset; xử lý delta/rate theo ngữ nghĩa counter và khoảng lấy mẫu.
- Khi `online` là boolean, đừng chờ engine tự biến `true` thành 1 ở mọi hàm aggregate; biến đổi/cast có chủ đích ở công cụ truy vấn nếu cần tỷ lệ phần trăm.
- Các field đọc thiếu/null không đồng nghĩa với 0. Cảnh báo “giá trị vượt ngưỡng” và “không có dữ liệu” cần hai rule/điều kiện được kiểm thử riêng.

## 8. Truy vấn field đúng theo phiên bản

Để so sánh, giả định InfluxDB chứa measurement/table `factory_sensor`, có field `temperature_c` kiểu float và tag `site`.

### 8.1. InfluxDB 1.x — InfluxQL

~~~sql
-- Chạy với InfluxDB 1.x trong database chứa factory_sensor.
SELECT MEAN("temperature_c") AS "mean_temp"
FROM "factory_sensor"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m);
~~~

Khám phá schema field trong InfluxQL:

~~~sql
SHOW FIELD KEYS FROM "factory_sensor";
~~~

`SHOW FIELD KEYS` của TSM có thể trả **nhiều kiểu** cho một field nếu dữ liệu nằm ở các shards khác nhau. Có thể dùng `SELECT "temperature_c"::float FROM "factory_sensor"` trong truy vấn InfluxQL khi xử lý lịch sử không nhất quán, nhưng tốt nhất là sửa nguồn ingest.

### 8.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "factory_metrics_30d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Ở dạng kết quả Flux thông dụng:

| Cột | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `_measurement` | `factory_sensor` | Measurement |
| `_field` | `temperature_c` | **Field key** |
| `_value` | `28.6` | **Field value** |
| `_time` | `2025-01-01T00:00:00Z` | Timestamp |
| `site` | `hcm` | Tag |

Nếu một dashboard dùng `_value` dưới dạng string, hãy kiểm tra **type trước khi aggregate** thay vì kỳ vọng `mean()` tự hiểu text. InfluxQL tương thích trên InfluxDB 2.x cần cấu hình DBRP mapping; không lấy ví dụ Flux này để chạy trên InfluxDB 3.

### 8.3. InfluxDB 3 Core/Enterprise — SQL

~~~sql
-- SQL của InfluxDB 3 Core/Enterprise; factory_sensor là table.
SELECT
  time,
  site,
  device,
  temperature_c,
  humidity_pct,
  online
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time DESC
LIMIT 100;
~~~

Tổng hợp theo thiết bị:

~~~sql
SELECT
  device,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS valid_temperature_samples
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY device
ORDER BY device;
~~~

SQL có thể trả trực tiếp nhiều field dưới dạng cột. InfluxDB 3 cũng có **InfluxQL**:

~~~sql
-- Gửi câu này qua endpoint/CLI InfluxQL của InfluxDB 3.
SELECT MEAN("temperature_c")
FROM "factory_sensor"
WHERE time >= now() - 1h
GROUP BY "device";
~~~

**Không trộn ngôn ngữ:** InfluxDB 3 không cung cấp Flux native. `WHERE time >= now() - INTERVAL '1 hour'` là cú pháp SQL; `WHERE time >= now() - 1h` là cách biểu diễn InfluxQL, không tự thay thế cho nhau.

## 9. Lab ngắn: ghi đủ năm kiểu vào InfluxDB 3 Core

> **Môi trường:** Đã cài và chạy **InfluxDB 3 Core**, có admin token hợp lệ trong biến môi trường `INFLUXDB3_AUTH_TOKEN`; CLI `influxdb3` trỏ đến host mặc định `http://127.0.0.1:8181`. Nếu CLI khác phiên bản, đọc help của đúng phiên bản. Các ví dụ ghi **không gắn timestamp** để server tạo thời điểm hiện tại, giúp query `now() - 1h` hoạt động ngay.

### Bước 1 — Tạo database cho lab

~~~bash
influxdb3 create database field_types_lab
~~~

Tên database phục vụ lab, không dùng nhầm “bucket” của InfluxDB 2 vào native CLI InfluxDB 3.

### Bước 2 — Ghi point đầu tiên

~~~bash
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1,battery_mv=3300i,bytes_rx=900u,online=true,state="ok"'
~~~

Giải thích kiểu được tạo khi lần đầu ghi:

~~~text
time           = timestamp nhận của server
site, device   = tag columns / strings
temperature_c  = float64
humidity_pct   = float64
battery_mv     = int64
bytes_rx       = uint64
online         = boolean
state          = string
~~~

### Bước 3 — Ghi thêm point cùng schema

~~~bash
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s18 temperature_c=29.1,humidity_pct=61.8,battery_mv=3298i,bytes_rx=945u,online=true,state="ok"'
~~~

### Bước 4 — Truy vấn để kiểm chứng

~~~bash
influxdb3 query --database field_types_lab \
  "SELECT time, device, temperature_c, battery_mv, bytes_rx, online, state
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"
~~~

**Kết quả kỳ vọng:** Có point của `s17` và `s18`; `battery_mv` và `bytes_rx` là cột số nguyên, `temperature_c` là float, `online` là boolean, `state` là string.

### Bước 5 — Cố ý gây lỗi schema rồi khắc phục

~~~bash
# Trong database lab, temperature_c đã được khai báo thực tế là float.
# Dòng sau cố tình sai kiểu, dự kiến InfluxDB 3 từ chối.
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=30i'
~~~

Hệ thống không nên âm thầm đổi kiểu của cột `temperature_c`. Viết lại đúng:

~~~bash
influxdb3 write --database field_types_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=30.0'
~~~

Hoặc, nếu đây **thật sự** là một đại lượng integer khác, tạo field name mới có ý nghĩa rõ, ví dụ `sample_count=30i`; không dùng tên `temperature_c` cho số đếm.

### Bước 6 — Bài test bổ sung: float, integer và string không thay thế nhau

~~~text
# Đọc cú pháp: đây là năm kiểu khác nhau, không gửi liên tiếp
# vào cùng field key/schema nếu muốn tất cả đều thành công.
type_demo float_sample=42
type_demo int_sample=42i
type_demo text_sample="42"
type_demo bool_sample=true
type_demo uint_sample=42u
~~~

**Không thực hiện lab trên production.** Những dòng “cố ý sai kiểu” chỉ đưa vào database thí nghiệm, vì trên Core/Enterprise việc ghi điểm tạo schema ban đầu có thể ảnh hưởng các writer khác.

## 10. Telegraf: chuẩn hóa kiểu trước khi gửi vào InfluxDB

Telegraf nhận metrics từ input plugins (CPU, HTTP, MQTT, Kafka, file, cảm biến…) rồi đưa qua processor và output plugins. Khi nhiều firmware hoặc input parser cùng ghi một field, **converter** giúp thống nhất kiểu trước khi dữ liệu vào database.

Ví dụ đoạn `telegraf.conf` cho InfluxDB 3 Core, dùng output plugin `influxdb_v3` của phiên bản Telegraf có hỗ trợ:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[processors.converter]]
  [processors.converter.fields]
    float = ["usage_user", "usage_system", "usage_idle"]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  database = "field_types_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Đây là **mảnh cấu hình** phục vụ ý tưởng chuẩn hóa CPU floats. Có thể dùng converter cho những field được ingest dưới dạng string hoặc integer do đầu vào khác nhau:

~~~toml
[[processors.converter]]
  [processors.converter.fields]
    float = ["temperature_c", "humidity_pct"]
    integer = ["error_count", "battery_mv"]
    unsigned = ["bytes_rx"]
    boolean = ["online"]
~~~

**Không bật hai đoạn converter này đồng thời nếu không cần.** Chọn một bộ rules áp dụng đúng tên measurement/field thực tế, đặt processor trước output, và kiểm tra tác động theo input. Converter có thể **loại giá trị không thể chuyển đổi**; nếu một thiết bị gửi `temperature_c="sensor disconnected"` thì không nên ép sang 0 mà cần phát hiện lỗi và tạo cảnh báo phù hợp.

Đối với InfluxDB OSS v2, output sẽ là `outputs.influxdb_v2` cùng `organization`, `bucket` và token v2; đối với InfluxDB 1.x thường dùng `outputs.influxdb`. Một số dịch vụ Cloud v3 chỉ cung cấp compatibility write APIs, nên **không chọn output plugin chỉ dựa trên chữ “v3” của engine**. Hãy kiểm tra API đích và version Telegraf.

Khi muốn chạy thử đường parse/processor:

~~~bash
telegraf --test --config ./telegraf.conf
~~~

Kiểm tra dòng line protocol trên stdout: `temperature_c=28.6`, `error_count=3i`, `online=true`, thay vì `"28.6"`, `3` hoặc `"true"`. `telegraf --test` chủ yếu giúp kiểm tra đường **input/processor**; xác minh ghi thành công và schema server bằng truy vấn riêng. Trên một số input dạng service, chế độ test có thể không thu nhận đủ mẫu; cần kiểm thử thực tế của agent.

## 11. Field và point trùng: đừng dùng ghi đè để sửa dữ liệu tùy tiện

Trong InfluxDB, **danh tính point** gồm measurement/table + tag set + timestamp. **Field key/value không làm một point mới có danh tính khác**.

~~~text
# Cùng table, cùng tags, cùng timestamp: hai lần ghi cùng một danh tính
machine,site=hcm,device=s17 temperature_c=28.6 1735689600000000000
machine,site=hcm,device=s17 temperature_c=29.1 1735689600000000000
~~~

- **TSM InfluxDB 1/2:** điểm trùng thường hợp nhất field sets và khi trùng key, giá trị ghi mới được ưu tiên theo semantics TSM.
- **InfluxDB 3 Core:** field sets có thể được hợp nhất nhưng **giá trị nào thắng khi cùng field key là không bảo đảm**. Vùng đệm, thời điểm flush, compaction và node ingest có thể ảnh hưởng kết quả. Không dùng cách “ghi point cùng timestamp với value mới” để bảo đảm update trạng thái.

Ví dụ an toàn cho tình huống trạng thái thiết bị trên InfluxDB 3:

~~~text
machine_status,device=s17 state="running",temperature_c=28.6 1735689600000000000
machine_status,device=s17 state="stopped",temperature_c=27.3 1735689660000000000
~~~

Hai event có **hai timestamp khác nhau**; truy vấn `ORDER BY time DESC LIMIT 1` khi cần trạng thái gần nhất. Nếu sự kiện có thể trùng timestamp thật sự, đưa vào chiến lược dedup/upsert ở hệ thống nguồn và quy tắc event ordering riêng, không tạo field kiểu `version` rồi mong tự đổi khóa point.

## 12. Thiết kế field tốt cho metrics, sensor và event

### 12.1. Metrics hệ thống

~~~text
host_metrics,host=web01,region=ap-southeast-1 cpu_pct=72.4,memory_used_bytes=8396800u,disk_busy=true
~~~

- Tag `host`/`region` phục vụ lọc máy và địa điểm.
- Float `cpu_pct` thể hiện tỷ lệ; uint `memory_used_bytes` cho số đếm không âm.
- Boolean `disk_busy` cho cờ trạng thái, nhưng nếu muốn thống kê mức độ bận, nên có field float `disk_util_pct` thay vì suy diễn từ cờ.

### 12.2. Cảm biến IoT

~~~text
sensor_metrics,site=hcm,device=s17 temperature_c=28.6,humidity_pct=62.1,voltage_v=3.28,online=true
~~~

Những phép đo có thể tính trung bình giữ **float**; kiểu dữ liệu phải nhất quán khi thiết bị đổi firmware hoặc scale từ milli-unit sang unit.

### 12.3. Sự kiện vận hành

~~~text
factory_events,site=hcm,device=s17 event_type="overheat",severity=2i,acknowledged=false
~~~

Khi mục tiêu cần lọc `event_type` thường xuyên và tập loại sự kiện được kiểm soát, có thể cân nhắc đưa `event_type` thành **tag** (chuỗi), còn `severity=2i` và `acknowledged=false` giữ là fields. Không lưu một field mới cho mỗi event ID, và không dùng `event_id` với số lượng gần như vô hạn làm tag trên TSM khi chưa đánh giá cardinality.

### 12.4. Phân biệt “đơn vị” và “kiểu”

| Đại lượng nguồn | Chuẩn hóa trước khi ghi | Field đề xuất |
|---|---|---|
| Nhiệt độ từ firmware trả °F | Đổi sang °C theo hợp đồng | `temperature_c` float |
| Pin trả millivolt nguyên | Giữ mV hoặc đổi sang V nhất quán | `battery_mv` integer **hoặc** `voltage_v` float |
| CPU load từ text “72.4” | Parse số, kiểm tra khoảng 0–100 | `cpu_pct` float |
| Trạng thái “ON”/“OFF” | Chuẩn hóa boolean theo tài liệu thiết bị | `online` boolean |
| Counter bytes tăng dần | Xác định wrap/reset và quy tắc đo | `bytes_rx` unsigned |

Không đổi các field nêu trên giữa integer/float/string tùy ngày; nếu schema cần thay, hãy thiết kế tên field mới hoặc table mới và quá trình backfill.

## 13. Những sai lầm thường gặp

| Tình huống | Biểu hiện | Nguyên nhân và cách xử lý |
|---|---|---|
| Ghi `temp=28` rồi `temp=29i` | Field type conflict | Điểm đầu là float, điểm sau là integer; chuẩn hóa dùng `29.0` |
| Ghi `online="true"` | Query boolean không hoạt động | Dấu kép khiến value thành string; dùng `online=true` |
| Ghi `count="42"` | SUM/MEAN không chạy như số | String thay vì integer; dùng `count=42i` |
| Ghi `temp=` | Parser báo lỗi | Không có giá trị field; bỏ field khỏi point hoặc lưu trạng thái lỗi khác |
| Dùng field key động `temp_s17`, `temp_s18` | Bảng quá rộng | Dùng key `temperature_c` và tag `device=s17` |
| Dùng cùng tên `status` cho tag và field | Query nhầm hoặc ghi bị reject v3 | Đặt tên khác hoặc chọn đúng một vai trò |
| Thiết bị gửi `voltage_v=3.3` và `voltage_v="3.3"` | Conflict, rớt điểm | Parse ở input/Telegraf, kiểm tra schema |
| Lưu counter cực lớn bằng float | Giá trị mất đơn vị cuối | Dùng `int64`/`uint64` và client bảo toàn 64 bit |
| Lặp cùng timestamp+tags để sửa state | Kết quả không ổn định trên v3 Core | Ghi event mới timestamp mới; tính trạng thái mới nhất khi query |
| Dùng `value=0` thay cho “missing” | Trung bình/cảnh báo bị sai | Bỏ field thiếu, thêm quality flag/heartbeat |

### Quy trình xử lý lỗi “field type conflict”

1. **Khoanh vùng chính xác:** database/bucket, measurement/table, field key và timestamp đang bị từ chối.
2. **Đọc line protocol thô** trước khi parser thay đổi dữ liệu: `value=42` (float), `42i` (integer), `"42"` (string), `true` (boolean).
3. **Xác minh schema đang tồn tại** ở đích: trên v1/v2 có thể dùng `SHOW FIELD KEYS` và so shard; trên v3 dùng truy vấn/schema metadata được hỗ trợ của đúng version.
4. **Sửa nguồn dữ liệu**: ép kiểu đúng tại codec, Telegraf converter hoặc ingestion service và kiểm thử số mẫu bị loại.
5. Nếu cần thay ý nghĩa/kiểu, **tạo key/table mới** và chuyển dữ liệu có đối soát; không thay đổi kiểu ngầm trong cùng field.
6. Theo dõi metrics/log lỗi ghi, số point bị reject, schema changes; backfill các point bị mất nếu vẫn còn nguồn.

## 14. Kiểm thử nhanh và câu hỏi tự đánh giá

### Bộ ca kiểm thử nên có trước khi triển khai

| Case | Dòng field set | Kiểu kỳ vọng | Chấp nhận? |
|---|---|---|---|
| A | `temp=28` | Float | Có |
| B | `temp=28i` | Signed integer | Có nếu schema `temp` chưa bị khóa sang kiểu khác |
| C | `temp=28u` | Unsigned integer | Có nếu schema/hệ thống đích hỗ trợ và chưa conflict |
| D | `temp="28"` | String | Có nếu field mới được xác định là string |
| E | `online=true` | Boolean | Có |
| F | `online="true"` | String | Có **về cú pháp**, sai schema nếu `online` đã là boolean |
| G | `status='ok'` | Không phải string field đúng cú pháp | Không |
| H | `alarm_count=-1u` | Unsigned không có số âm | Không |
| I | `humidity_pct=null` | Không có null literal | Không |
| J | `error_count=42i` | Signed integer | Có nếu schema field đúng |

**Lưu ý:** Trong bảng, “Có” nghĩa là parser có thể chấp nhận **khi field chưa có kiểu xung đột**; không có nghĩa cứ gửi liên tiếp tất cả test vào một table/field sẽ đều thành công.

### Bài tập 1 — Phân loại

Cho dòng:

~~~text
gateway,site=hcm,model=g1 rpm=1800i,temperature_c=31.2,healthy=true,diagnostic="ok" 1735689600000000000
~~~

Hãy xác định field keys, value types, tags và timestamp.

**Đáp án gợi ý:** Field keys `rpm` (int64), `temperature_c` (float64), `healthy` (bool), `diagnostic` (string); tag keys `site`, `model` với values `hcm`, `g1`; timestamp epoch nanoseconds tương đương `2025-01-01T00:00:00Z`.

### Bài tập 2 — Sửa line protocol không đúng kiểu

Firmware mới gửi:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c="30.1",error_count=4,online="true"
~~~

Trong schema production hiện tại, `temperature_c` là float, `error_count` là int64, `online` là boolean. Sửa dòng đó.

**Đáp án:**

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=30.1,error_count=4i,online=true
~~~

### Bài tập 3 — Đổi kiểu trong shard và table

Bạn ghi `count=100` rồi muốn ghi `count=101i`. Hành vi trên TSM và v3 khác gì?

**Đáp án:** Điểm đầu làm `count` thành float; TSM từ chối type conflict **trong cùng shard** (có thể tồn tại kiểu khác ở shard khác, nhưng đó là dữ liệu thiếu nhất quán). InfluxDB 3 xác nhận field đã là cột float và từ chối ghi integer theo schema table. Cách đúng là giữ float `101.0` nếu schema hiện tại thực sự là phép đo float, hoặc thiết kế field/table mới nếu định nghĩa đúng của `count` phải là integer.

### Bài tập 4 — Trạng thái mới nhất

Thiết bị gửi hai lần `state="running"`, `state="stopped"` với cùng tag set và timestamp để “update”. Tại sao không đáng tin trên InfluxDB 3?

**Đáp án:** Trùng danh tính point; Core không bảo đảm ghi sau thắng ở field trùng khi flush/compaction. Cần ghi sự kiện với timestamp mới (append-only) và query state mới nhất theo `time`, hoặc dùng hệ thống có semantics cập nhật rõ.

### Bài tập 5 — Thiết kế schema

Hai thiết bị gửi nhiệt độ: thiết bị A trả số `29.5` °C, thiết bị B trả string `"85.1"` °F. Làm thế nào để cả hai ghi vào cùng table `sensor_metrics`?

**Đáp án:** Parser chuẩn hóa hai nguồn về °C dạng float, ví dụ A `temperature_c=29.5`, B `temperature_c=29.5` (85.1 °F tương đương 29.5 °C), kèm tag `device`; không gửi nguyên chuỗi °F vào field float đang tồn tại. Test thêm sai số làm tròn và khả năng nhận dữ liệu ngoài khoảng hợp lệ.

## 15. Ghi nhớ và nguồn tham khảo

**Năm nguyên tắc cốt lõi:**

1. **Field key đặt tên đại lượng**, field value mang kiểu; `42` = float, `42i` = signed integer, `42u` = unsigned integer, `"42"` = string.
2. **Tags luôn có giá trị chuỗi**, fields có thể là số, chuỗi hoặc boolean. Chọn role dựa trên cách lọc/nhóm và ngữ nghĩa.
3. **Kiểu phải ổn định:** TSM khóa kiểu trong shard, còn InfluxDB 3 kiểm tra theo schema cột của table.
4. **Thiếu giá trị không phải số 0**; field value không có literal null trong line protocol.
5. **Đừng ghi đè cùng point để làm update đáng tin trên InfluxDB 3 Core**; ưu tiên append-only và query sự kiện mới nhất.

Đối chiếu khi học và triển khai:

- [InfluxDB 3 Core — Line protocol reference, kiểu field, cú pháp escape và duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [InfluxDB 3 Core — Schema design: fields/tags, schema-on-write, wide/sparse schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
- [InfluxDB 3 Core — Get started: write data](https://docs.influxdata.com/influxdb3/core/get-started/write/)
- [InfluxDB 3 Core — Troubleshoot rejected points](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/)
- [InfluxDB 3 Core — Basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/)
- [InfluxDB OSS v2 — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB OSS v2 — Field type discrepancies and duplicate points FAQ](https://docs.influxdata.com/influxdb/v2/reference/faq/)
- [InfluxDB 1 OSS — Line protocol reference và shard field types](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
- [Telegraf — Converter Processor Plugin](https://docs.influxdata.com/telegraf/v1/processor-plugins/converter/)
- [Telegraf — Cú pháp biến môi trường trong cấu hình](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/)

**Điểm chốt:** Khi InfluxDB báo lỗi kiểu, hãy xem lại **field value thực sự được gửi** và **schema đã ghi**, thay vì chỉ nhìn tên field. Một hợp đồng dữ liệu nhất quán giữa thiết bị, Telegraf, InfluxDB và công cụ truy vấn giúp metrics chính xác, alert đáng tin và ít lỗi khi nâng cấp từ v1/v2 lên v3.
