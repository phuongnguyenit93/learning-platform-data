# Series và cách tính số lượng chuỗi theo từng bộ máy

> **Chương:** Mô hình dữ liệu. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài học dành cho metrics, cảm biến và sự kiện trong InfluxDB. Chúng ta phân tích “từng bộ máy” theo **máy/thiết bị phát dữ liệu** (`host`, `device`) và phân biệt cách quan sát số series của **InfluxDB 1.x/2.x (TSM/TSI)** với **InfluxDB 3 Core (IOx)**. Trong các ví dụ, những con số được ghi rõ là *series keys*, *luồng đo theo field* hay *points*, tránh gộp các khái niệm này.

Một hệ thống có 1.000 máy chủ, mỗi máy lấy mẫu CPU trên tám lõi, ghi bốn field mỗi 10 giây. Liệu nó chứa 8.000 chuỗi, 32.000 chuỗi hay nhiều triệu chuỗi? Cả ba con số có thể xuất hiện khi chúng ta đếm những đối tượng khác nhau. Nắm rõ **series** và **cardinality** giúp dự đoán chi phí index, thiết kế tags, giới hạn dữ liệu sensor và lập dashboard đúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc line protocol và phân biệt measurement/table, tag set, field set, timestamp, point và series.
2. Tính số **series keys** theo từng host, theo measurement và toàn database/bucket.
3. Tính riêng số **luồng chỉ số theo field** và giải thích vì sao phép đếm này khác số series keys.
4. Xác định khi nào được nhân số lượng giá trị tags và khi nào phải đếm những **tổ hợp tags thật sự xuất hiện**.
5. Viết truy vấn kiểm tra tổ hợp tags trong InfluxDB 3 Core; biết giới hạn của các lệnh InfluxQL và Flux ở từng thế hệ.
6. Ước lượng tác động của thiết kế tags, Telegraf, retention và truy vấn lên vận hành.

## 2. Series là gì trong mô hình dữ liệu thời gian?

### 2.1. Một điểm và các thành phần định danh

Xét một dòng **line protocol**:

~~~text
cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
~~~

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Measurement ở InfluxDB 1/2; table ở InfluxDB 3 | `cpu` | Tên loại dữ liệu |
| Tags | `site=hcm`, `host=web01`, `core=cpu0` | Chiều phân loại/định danh nguồn |
| Fields | `usage_user=12.0`, `usage_system=3.0` | Giá trị đo của các chỉ số |
| Timestamp | `1735689600000000000` | 2025-01-01 00:00:00 UTC khi đơn vị là ns |

Một **point** có measurement/table, tag set, field set và timestamp. Khi ghi lại một điểm ở timestamp khác nhưng giữ nguyên tag set, ta thêm lần đo vào cùng một chuỗi nhận diện.

Trong mô hình **series key** của InfluxDB OSS dựa trên TSM, một khóa được xác định bởi:

~~~text
series_key = measurement + toàn bộ tag_set
~~~

Với dòng trên, series key có thể biểu diễn chuẩn hóa như sau:

~~~text
cpu | core=cpu0,host=web01,site=hcm
~~~

Việc hoán đổi thứ tự các tags trong bản ghi không tạo một tổ hợp tag mới. Cần phân biệt **tag key** (`core`), **tag value** (`cpu0`), và **tag set** (toàn bộ các cặp `key=value`). Thay `usage_user` từ 12 sang 20 không thay tag set. Nhưng thay `core=cpu0` thành `core=cpu1` tạo một khóa khác.

### 2.2. Vì sao có hai kiểu “số series”?

Tài liệu của InfluxDB có nơi mô tả **series key** bằng measurement + tag set; một số trang glossary hoặc cách biểu diễn time series theo từng field còn dùng measurement + tag set + field key. Flux trong InfluxDB 2.x thường có cột `_field` và `_value`, khiến mỗi field được hiển thị như một luồng dữ liệu riêng.

Để không phụ thuộc cách gọi của một công cụ, bài này quy ước hai phép đếm rõ ràng:

| Ký hiệu | Đang đếm | Khóa phân biệt | Dùng cho |
| --- | --- | --- | --- |
| **K — series keys** | Tổ hợp định danh của một series theo tags | `(measurement/table, tag set)` | Phân tích số tổ hợp tags, legacy TSM/TSI index, kiểm soát độ đa dạng tag sets |
| **F — field-level metric streams** | Dãy giá trị của một field trên một tag set | `(measurement/table, tag set, field key)` | Số đường metrics theo field, mô hình hóa dữ liệu dạng dài/Flux, số phép đo logic |

Ví dụ một dòng `cpu` chứa **hai** fields `usage_user` và `usage_system` trên cùng `host/core/site`: **K = 1**, **F = 2**. Cả K và F không tăng chỉ vì thêm nhiều timestamp với những cột giống nhau. Khi nói “cardinality”, hãy ghi kèm định nghĩa K hay F, phiên bản InfluxDB, phạm vi và cửa sổ thời gian. Không mặc định một lệnh mang tên `CARDINALITY` của các sản phẩm khác nhau đều trả cùng một đại lượng.

### 2.3. Phân biệt series, point, row và giá trị field

Giả sử cùng một máy gửi hai mẫu:

~~~text
cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,site=hcm,host=web01,core=cpu0 usage_user=14.0,usage_system=4.0 1735689660000000000
~~~

Ta đếm được:

- **K = 1:** chỉ một measurement + tag set.
- **F = 2:** hai field keys trong tag set đó.
- **P = 2:** hai points có hai timestamp.
- **V = 4:** bốn field observations (mỗi point chứa hai giá trị field).

Trong InfluxDB 3 Core, các field thường hiện thành các **cột** của một table dạng rộng; hai dòng trên thành hai rows với hai cột số đo. Một truy vấn Flux ở InfluxDB 2 có thể trả dữ liệu `_field/_value` thành nhiều hàng dạng dài. Hình dạng kết quả không phải số series keys.

Timestamp tham gia **định danh point** của InfluxDB 3 Core (table + tag set + timestamp), nhưng không được đưa vào K. Nếu đếm mỗi timestamp thành một series, bạn đang đếm số point và khiến cardinality tăng theo thời gian lấy mẫu.

## 3. Ví dụ: tính chuỗi theo từng máy chủ

Giả sử ba máy chủ gửi metrics CPU, mỗi máy có hai lõi, mỗi lõi đo hai chỉ số:

~~~text
cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,site=hcm,host=web01,core=cpu1 usage_user=22.0,usage_system=4.0 1735689600000000000
cpu,site=hcm,host=web02,core=cpu0 usage_user=17.0,usage_system=3.5 1735689600000000000
cpu,site=hcm,host=web02,core=cpu1 usage_user=15.0,usage_system=2.1 1735689600000000000
cpu,site=hn,host=web03,core=cpu0 usage_user=13.0,usage_system=2.4 1735689600000000000
cpu,site=hn,host=web03,core=cpu1 usage_user=19.0,usage_system=3.9 1735689600000000000

# Thêm một mẫu mới của web01/cpu0 sau 60 giây:
cpu,site=hcm,host=web01,core=cpu0 usage_user=14.0,usage_system=4.0 1735689660000000000
~~~

Dòng bắt đầu bằng `#` là **chú thích giải thích**, không phải dòng line protocol để gửi qua API. Khi ghi dữ liệu thật, loại bỏ dòng chú thích và dòng trống.

| host | site | Giá trị `core` đã ghi | K (series keys) | F (field streams) | P (points) |
| --- | --- | --- | ---: | ---: | ---: |
| `web01` | `hcm` | `cpu0`, `cpu1` | 2 | 4 | 3 |
| `web02` | `hcm` | `cpu0`, `cpu1` | 2 | 4 | 2 |
| `web03` | `hn` | `cpu0`, `cpu1` | 2 | 4 | 2 |
| **Toàn bộ** | | | **6** | **12** | **7** |

**Cách tính:** Có ba bộ `(site,host)` thật sự xuất hiện: `(hcm,web01)`, `(hcm,web02)`, `(hn,web03)`. Mỗi bộ đi với hai `core`. Do đó **K = 3 × 2 = 6**. Mỗi K có hai field keys đã ghi, nên **F = 6 × 2 = 12**. Có bảy points, mỗi point có hai fields, tức **14 giá trị đo**. Một dashboard vẽ hai field cho mỗi lõi có thể có 12 đường, dù chỉ tồn tại 6 series keys theo tags.

### 3.1. Một thay đổi làm tăng phép đếm nào?

| Tình huống, giữ toàn bộ dữ liệu trước đó | K sau thay đổi | F sau thay đổi | Vì sao? |
| --- | ---: | ---: | --- |
| Ghi thêm 1.000 timestamps cho `web01/cpu0` với cùng fields | 6 | 12 | Tăng P, không tăng tag set/field keys |
| Thay giá trị nhiệt độ hay `usage_user` ở lần đo mới | 6 | 12 | Giá trị field không định danh chuỗi |
| Thêm field `usage_idle` cho cả 6 tag sets | 6 | 18 | Có thêm 1 luồng field trên mỗi K |
| Thêm `core=cpu2` cho `web01` với 2 fields | 7 | 14 | Một tag set mới |
| `web02` đổi từ `site=hcm` sang `site=dn`, tiếp tục ghi cả hai lõi | 8 | 16 | Hai tag sets cũ vẫn tồn tại cùng hai bộ mới |
| Ghi mỗi sự kiện với tag `request_id` gần như duy nhất | Tăng nhanh | Thường tăng tương ứng | Mỗi giá trị tag mới tạo tổ hợp khác |

Các số trên giả sử những thay đổi chỉ gồm **một thao tác độc lập** bắt đầu từ tập dữ liệu gốc, dữ liệu cũ chưa bị loại khỏi phạm vi đếm và các field mới thực sự đã được ghi.

## 4. Công thức đếm đúng và bẫy tích cardinality

### 4.1. Công thức với tập hợp các tổ hợp có thật

Gọi `m` là measurement hoặc table, `t(p)` là **tập tags chuẩn hóa** của point `p`, `fields(p)` là tập field keys có mặt trong point:

~~~text
K(m) = số phần tử phân biệt trong { t(p) : p thuộc m }

F(m) = số cặp phân biệt (t(p), f)
       với p thuộc m và f thuộc fields(p)

K(phạm_vi) = tổng K(m), lấy qua các measurement/table thuộc phạm vi
F(phạm_vi) = tổng F(m), lấy qua các measurement/table thuộc phạm vi
~~~

Một phép tính chỉ có ý nghĩa khi xác định rõ phạm vi: **database/retention policy** ở 1.x; **bucket** ở 2.x; **database** ở InfluxDB 3; hoặc một cửa sổ thời gian cụ thể. Cùng tên measurement và tag set trong hai database khác nhau không được gộp thành một nếu đang tính tổng chi phí hai nơi lưu trữ.

### 4.2. Vì sao không nhân bừa tất cả tag cardinalities?

Trong tập mẫu có:

~~~text
site: 2 giá trị (hcm, hn)
host: 3 giá trị (web01, web02, web03)
core: 2 giá trị (cpu0, cpu1)
~~~

Tích ngây thơ là `2 × 3 × 2 = 12`. Nhưng **K thật là 6** vì `site` phụ thuộc `host`: một host chỉ thuộc một site trong tập dữ liệu hiện hữu. Có **ba** cặp (`site,host`) thay vì mọi sáu cặp lý thuyết.

Tích cardinality của từng tag key là **giới hạn trên trong mô hình mọi tổ hợp được phép tồn tại**, không phải mặc định bằng số series keys thực tế. Ngoài tương quan giữa tags còn có ràng buộc theo loại máy, sensor, môi trường hoặc vùng triển khai. Tag có thể vắng mặt ở một số points; khi đó tổ hợp *không có tag* cũng phải được xem là tình huống riêng.

### 4.3. Bài toán 1.000 máy và 8 lõi CPU

Giả định:

- 1.000 host phân biệt, mỗi host thuộc đúng một site;
- 8 core trên mỗi host;
- 1 measurement `cpu`, 4 field keys có dữ liệu trên mỗi tổ hợp (`host,core`);
- mọi tổ hợp `(host,core)` đều đã ghi tối thiểu một lần.

Khi đó:

~~~text
K = 1 000 hosts × 8 cores = 8 000 series keys
F = 8 000 tag sets × 4 field keys = 32 000 field streams

Nếu mỗi tag set được lấy mẫu mỗi 10 giây trong 1 giờ:
P = 8 000 × 360 = 2 880 000 points
V = 2 880 000 × 4 = 11 520 000 field observations
~~~

Bốn con số nói về **bốn đối tượng khác nhau**. Khi tính P đã giả định đủ 360 lần đo trên mỗi tổ hợp trong một giờ, không bị mất mẫu, retry trùng timestamp hoặc lệch lịch. Thêm 10.000 lần lấy mẫu trong cùng schema có thể tăng số point rất nhiều nhưng không nhất thiết tăng K/F.


## 5. Đếm series trong từng thế hệ InfluxDB

Việc chọn công cụ đo cardinality phụ thuộc **phiên bản, engine và API**, không chỉ dựa trên tên InfluxDB. Các thế hệ có nhiều khái niệm chung nhưng cách lưu trữ và khả năng truy vấn khác nhau.

| Hệ thống | Cấu trúc dữ liệu | Lưu trữ/index trọng tâm | Cách xem và đếm có thể sử dụng | Điểm cần chú ý |
| --- | --- | --- | --- | --- |
| InfluxDB 1.x | Database, retention policy, measurement, tags, fields | **TSM** cho giá trị; TSI hoặc in-memory index tùy cấu hình | InfluxQL `SHOW SERIES`, `SHOW SERIES CARDINALITY`, `SHOW SERIES EXACT CARDINALITY` | Số series keys lớn gây áp lực index và bộ nhớ; xác định đúng database/RP |
| InfluxDB 2.x OSS (dòng TSM) | Bucket, measurement, tags, fields | TSM/TSI | Flux `influxdb.cardinality()` hoặc đường InfluxQL tương thích nếu được cấu hình DBRP | Phân biệt phạm vi bucket, thời gian đếm và predicate |
| InfluxDB 3 Core | Database, table, tags, fields, `time` | Engine IOx, Apache Arrow, Parquet và object store/caching | **SQL** với `SELECT DISTINCT` trên đầy đủ tag columns; InfluxQL cho một số truy vấn series | Không có cùng bộ metaqueries InfluxQL như 1.x; Core giới hạn độ rộng khoảng truy vấn |

### 5.1. TSM/TSI của 1.x/2.x: chi phí tạo nhiều series

Ở các hệ thống InfluxDB TSM, các tổ hợp measurement + tags khác nhau phải được nhận diện và index. Nếu đưa `request_id` hoặc `session_id` gần như duy nhất vào tag trên mỗi request, số series keys có thể tăng theo khối lượng request. Khi dữ liệu lưu lâu, nhiều series keys tác động đến RAM, dung lượng index và thời gian khởi tạo/truy vấn. TSI giúp đưa index lên đĩa để giảm áp lực RAM so với index thuần bộ nhớ, nhưng không biến cardinality thành chi phí bằng không.

Một điều cần tách biệt: **retention** ảnh hưởng dữ liệu nào vẫn còn lưu; cardinality của chỉ những điểm đang lưu và cardinality của một khoảng thời gian có thể không bằng nhau. Trong InfluxDB 1.x, đo trên nhiều retention policies hay shards có thể mang ý nghĩa khác với đo tại một measurement của một RP cụ thể.

### 5.2. InfluxDB 3 Core: cùng mô hình logic, engine vật lý khác

InfluxDB 3 Core vẫn dùng **table + tag set + time** để định danh điểm, nhưng engine IOx xây trên Arrow/Parquet thay cho TSM/TSI đời trước. Khả năng xử lý tags có cardinality cao được cải thiện; vì thế **không mang nguyên các ngưỡng giới hạn và dự báo RAM của InfluxDB 1.x sang InfluxDB 3 Core**.

Tuy nhiên, cardinality không phải tài nguyên duy nhất đáng quan tâm. Vẫn cần theo dõi số columns, độ rộng table, các cột thưa `NULL`, kích thước batch, thời gian lọc dữ liệu và lượng dữ liệu đọc từ Parquet. Không biến mỗi request thành một **field key mới**: việc này tạo schema rất rộng, khó kiểm soát. Một trường định danh như `request_id` nên được cân nhắc theo câu hỏi nghiệp vụ và chi phí thực tế trên edition đang chạy, không quy về quy tắc duy nhất “mọi high-cardinality ID đều phải là field” hay “mọi ID đều là tag”.

### 5.3. Vì sao không thay một lệnh metadata cũ bằng tên giống hệt?

InfluxQL của 1.x có các lệnh `SHOW SERIES CARDINALITY` và `SHOW SERIES EXACT CARDINALITY`. **InfluxDB 3 Core không hỗ trợ đầy đủ các metaquery InfluxQL legacy**, gồm các lệnh cardinality đó trong bảng hỗ trợ tính năng. SQL `DISTINCT` trên một table của Core trả **số tổ hợp tags quan sát được trong phạm vi dữ liệu được truy vấn**, chứ không đương nhiên là thống kê toàn bộ series index từng tồn tại trong một deployment TSM.

Điều này dẫn đến quy ước khi báo cáo vận hành:

~~~text
Metric: CPU series keys quan sát được
Product: InfluxDB 3 Core
Database: cardinality_lab
Table: cpu
Window: [2025-01-01T00:00:00Z, 2025-01-02T00:00:00Z)
Identity: DISTINCT(site,host,core)
Value: 6
~~~

Thiếu phần **Identity** hoặc **Window**, hai báo cáo “số series” có thể không so sánh được.

## 6. Thực hành trên InfluxDB 3 Core: tính K và F bằng SQL

Lab dùng **InfluxDB 3 Core** chạy sẵn tại `http://localhost:8181`, máy có `curl` và CLI `influxdb3`, token phù hợp trong biến môi trường `INFLUX_TOKEN`. Thời điểm mẫu là **2025-01-01**, mục đích là kiểm tra số đếm độc lập với thời điểm thực hành. Core chỉ cho phép một khoảng truy vấn có độ rộng tối đa xấp xỉ **72 giờ**, nên chúng ta truy vấn một cửa sổ **24 giờ**, dù đó là dữ liệu lịch sử. Giới hạn độ rộng truy vấn này **không phải** retention 72 giờ.

### Bước 1: tạo database thử nghiệm

~~~bash
influxdb3 create database \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  cardinality_lab
~~~

Trong Core, database và table (schema implicit) được tạo/quản trị theo lệnh và API tương ứng; table `cpu` sẽ tự phát sinh khi ghi dòng line protocol đầu tiên. **Không** tạo lại database của môi trường chung nếu tên đã tồn tại; nếu có dữ liệu khác trong `cardinality_lab`, chọn tên thử nghiệm khác rồi sửa tham số `db` và `--database` nhất quán.

### Bước 2: ghi bảy points mẫu

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=cardinality_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,site=hcm,host=web01,core=cpu1 usage_user=22.0,usage_system=4.0 1735689600000000000
cpu,site=hcm,host=web02,core=cpu0 usage_user=17.0,usage_system=3.5 1735689600000000000
cpu,site=hcm,host=web02,core=cpu1 usage_user=15.0,usage_system=2.1 1735689600000000000
cpu,site=hn,host=web03,core=cpu0 usage_user=13.0,usage_system=2.4 1735689600000000000
cpu,site=hn,host=web03,core=cpu1 usage_user=19.0,usage_system=3.9 1735689600000000000
cpu,site=hcm,host=web01,core=cpu0 usage_user=14.0,usage_system=4.0 1735689660000000000'
~~~

Tất cả timestamps ở đây là **nanosecond**, được khai báo tường minh bằng `precision=nanosecond`. Nếu quên `precision`, InfluxDB 3 v3 API có cơ chế tự phát hiện; trong bài học nên luôn chỉ định đơn vị để không phụ thuộc suy đoán. Nếu ghi thành công trên một database trống, table `cpu` có 7 rows với các cột `time`, `site`, `host`, `core`, `usage_user` và `usage_system`.

### Bước 3: tính K theo từng host

~~~sql
SELECT
  host,
  COUNT(*) AS series_keys
FROM (
  SELECT DISTINCT site, host, core
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time <  '2025-01-02T00:00:00Z'
) AS observed_series
GROUP BY host
ORDER BY host;
~~~

Kết quả mong đợi:

| host | series_keys |
| --- | ---: |
| `web01` | 2 |
| `web02` | 2 |
| `web03` | 2 |

`SELECT DISTINCT site,host,core` loại bỏ lần ghi lặp tổ hợp tags ở timestamp mới. `COUNT(*)` ngoài cùng đếm số **tag sets sau DISTINCT**, nên đúng K theo host. Nếu bảng có thêm một tag key `region` hay `service`, bắt buộc đưa nó vào tập columns `DISTINCT` khi muốn đếm **full tag set**; thiếu một tag sẽ đếm thiếu series keys.

Câu truy vấn này có thể gọi qua CLI (SQL là ngôn ngữ mặc định):

~~~bash
influxdb3 query \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database cardinality_lab \
  "SELECT host, COUNT(*) AS series_keys
   FROM (
     SELECT DISTINCT site,host,core
     FROM cpu
     WHERE time >= '2025-01-01T00:00:00Z'
       AND time < '2025-01-02T00:00:00Z'
   ) AS s
   GROUP BY host ORDER BY host"
~~~

### Bước 4: tính tổng số K, so với P và số host

~~~sql
-- K: số tag sets khác nhau trong table cpu
SELECT COUNT(*) AS series_keys
FROM (
  SELECT DISTINCT site, host, core
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time < '2025-01-02T00:00:00Z'
) AS s;

-- P: số point/row trong cửa sổ
SELECT COUNT(*) AS points
FROM cpu
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z';

-- Số máy chủ, một phép đếm khác K
SELECT COUNT(DISTINCT host) AS hosts
FROM cpu
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z';
~~~

Chạy **ba statement riêng** trên các client/API nhận một truy vấn mỗi lần. Kỳ vọng lần lượt **6, 7, 3**. Chỉ nhìn `COUNT(*) FROM cpu` mà kết luận “7 chuỗi” là nhầm **row count** với **series cardinality**.

### Bước 5: tính F theo từng field key

Vì các fields `usage_user` và `usage_system` là **hai cột** trong InfluxDB 3 Core, ta chuẩn hóa tạm thành các record có tên field rồi đếm cặp (`tag set, field key`):

~~~sql
WITH stream_rows AS (
  SELECT site, host, core, 'usage_user' AS field_name
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time <  '2025-01-02T00:00:00Z'
    AND usage_user IS NOT NULL

  UNION ALL

  SELECT site, host, core, 'usage_system' AS field_name
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time <  '2025-01-02T00:00:00Z'
    AND usage_system IS NOT NULL
)
SELECT
  host,
  COUNT(*) AS field_streams
FROM (
  SELECT DISTINCT site, host, core, field_name
  FROM stream_rows
) AS s
GROUP BY host
ORDER BY host;
~~~

Kỳ vọng **4** luồng field trên mỗi host và **F = 12** toàn table. Điều kiện `IS NOT NULL` nhằm chỉ đếm field key thực sự có dữ liệu trên tag set trong cửa sổ, không “tính chay” một cột đã có trong schema nhưng chưa từng được ghi ở tổ hợp tags ấy. Khi table có nhiều field keys, có thể tự động dựng truy vấn từ schema ở tầng ứng dụng, nhưng cần kiểm soát cách sinh SQL và số cột.

**Giới hạn phép đo SQL:** `DISTINCT` đòi hỏi đọc và xử lý các rows nằm trong cửa sổ; không miễn phí với một table rất lớn. Đặt bộ lọc thời gian và, khi cần, filter theo `site`/`host`. Nó cho biết số tổ hợp **quan sát được**, không bảo đảm phản ánh series đã hết retention hoặc nằm ngoài cửa sổ.

## 7. Truy vấn legacy InfluxDB 1.x và InfluxDB 2.x

### 7.1. InfluxDB 1.x: InfluxQL `SHOW SERIES` và cardinality

Với database tên `metrics`, measurement `cpu`:

~~~sql
USE metrics;

SHOW SERIES FROM "cpu" LIMIT 20;

SHOW SERIES CARDINALITY FROM "cpu";

SHOW SERIES EXACT CARDINALITY FROM "cpu";
~~~

`SHOW SERIES` trả các series keys (measurement + tags) để kiểm tra thực tế từng tổ hợp. `SHOW SERIES CARDINALITY` trả kết quả ước lượng nhanh hơn trong các trường hợp/phiên bản dùng thống kê; `SHOW SERIES EXACT CARDINALITY` yêu cầu độ chính xác cao hơn nhưng có thể tốn chi phí khi số series rất lớn. Không dùng `LIMIT 20` rồi tưởng đó là toàn bộ series.

Lệnh `USE metrics` phụ thuộc shell/client v1; một số HTTP client dùng tham số `db=metrics` của endpoint `/query`. Nếu measurement `cpu` tồn tại ở nhiều retention policies, phải kiểm tra đúng RP hoặc truy vấn theo tên đầy đủ để phép đo có phạm vi hợp lệ.

### 7.2. InfluxDB 2.x OSS: dùng Flux `influxdb.cardinality()`

Trong hệ InfluxDB 2 OSS có Flux, có thể dùng hàm `influxdb.cardinality()` để đếm cardinality series theo bucket và khoảng thời gian:

~~~flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "metrics",
  start: -24h,
  predicate: (r) => r._measurement == "cpu"
)
~~~

Đây là truy vấn **Flux cho InfluxDB 2.x**, không được chạy trực tiếp trên **InfluxDB 3 Core** (Core **không hỗ trợ Flux**). Những deployment InfluxDB 2.x có endpoint tương thích InfluxQL/DBRP cũng có thể dùng truy vấn InfluxQL thích hợp, nhưng cần cấu hình đúng mapping database/retention policy. Kết quả `influxdb.cardinality` có phạm vi bucket, thời gian và predicate nêu trong lời gọi; không xem đó là thống kê vĩnh viễn toàn storage.

Nếu cần **đếm theo từng host** trên Flux, việc đếm cụ thể có thể dựa vào pipeline lọc bucket, phân nhóm theo tập tags, loại bỏ kết quả trùng và aggregate. Phải giữ đúng các chiều tags đang định nghĩa K, đồng thời xác minh schema kiểu rộng/dài của kết quả trước khi viết phép `count()`; chỉ `group(columns:["host"]) |> count()` có thể đếm **rows** chứ không phải series keys.

### 7.3. Kiểm tra sự khác biệt khi di trú

Khi chuyển từ v1/v2 sang InfluxDB 3 Core, người thực hiện nên ghi lại:

- **Phạm vi:** database/RP ở v1, bucket ở v2, database ở v3; có ánh xạ DBRP hay không.
- **Định nghĩa:** phép đếm dựa trên tag set hay gồm cả field key.
- **Cửa sổ:** toàn dữ liệu còn lưu hay `[start,end)`.
- **Ngôn ngữ truy vấn:** InfluxQL v1, Flux v2 hoặc SQL v3.
- **Schema:** measurement có thành table nào, các tags/fields được giữ hay chuyển vai trò, tên tags/values có thay đổi hay không.

Không nên kỳ vọng hai dashboard cardinality đời cũ và mới khớp chỉ vì tên biểu đồ giống nhau.

## 8. Thiết kế schema cho từng loại bộ máy, sensor và sự kiện

### 8.1. Metrics CPU từ Telegraf

Telegraf thường thu thập CPU theo từng lõi. Ví dụ cấu hình input:

~~~toml
[[inputs.cpu]]
  percpu = true
  totalcpu = true
~~~

Với máy **hai lõi**, input `cpu` thường sinh dữ liệu cho `cpu0`, `cpu1` và `cpu-total` (theo tag nhận diện CPU của plugin), tức **ba** tag sets `cpu` trên mỗi host, không phải hai. Nếu cả `totalcpu` lẫn `percpu` bật, việc “đếm bằng số lõi” mà quên hàng tổng sẽ đếm thiếu. Bên cạnh đó `host`, tags môi trường và tags do processor plugin bổ sung có thể làm tăng số tổ hợp.

Khi các field sử dụng giống nhau trên cả ba tổ hợp, với 100 host hai lõi và một measurement:

~~~text
K_cpu = 100 hosts × (2 cores + 1 cpu-total) = 300 series keys
F_cpu = K_cpu × số field keys đã thật sự ghi trên mọi tag set
~~~

Không lấy con số F khi số field keys thực tế khác nhau giữa các tag sets. Hãy kiểm tra payload Telegraf gửi và schema sau khi InfluxDB ghi, thay vì chỉ suy từ tên plugin.

### 8.2. Cảm biến công nghiệp

Ví dụ:

~~~text
environment,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0
environment,site=plant-a,device=s02 temp_c=28.1,humidity_pct=58.2
~~~

Nếu một site có 200 thiết bị và mỗi thiết bị có hai fields, thường có **K = 200**, **F = 400** (giả định mỗi thiết bị đã gửi cả hai fields). Tăng tần suất từ 1 lần/phút lên 1 lần/giây khiến P tăng xấp xỉ 60 lần nhưng K không tự tăng. Nếu thêm tag `sensor_channel` với 8 kênh thực sự được ghi trên mỗi device, K có thể tăng đến `200 × 8 = 1.600`.

### 8.3. Sự kiện ứng dụng và các tag có cardinality cao

Đối với bảng `app_event`:

~~~text
app_event,service=checkout,env=prod event_count=1i,latency_ms=37.2
~~~

`service` và `env` là những chiều thường lọc/phân nhóm. `latency_ms` là field số để tính percentile/trung bình/tổng hợp. Còn `request_id`, `trace_id` hoặc UUID nếu ghi làm **tag** có thể tạo một tag set mới gần như mỗi sự kiện, đặc biệt nguy hiểm với hệ TSM/TSI cũ. Với InfluxDB 3, thiết kế high-cardinality tags có thể khả thi hơn, nhưng hãy cân nhắc nhu cầu filter/join, schema và khối lượng trước khi áp dụng.

**Nguyên tắc thiết kế thực tế:** lựa chọn tag cho chiều cần lọc hoặc group thường xuyên; lựa chọn field cho giá trị đo/payload; giữ tên field keys ổn định; không tạo mỗi một event type thành một cột mới chỉ vì tên sự kiện khác nhau. Cùng tên key không nên dùng lúc là tag lúc là field trong cùng table.

### 8.4. Nhiều table và sự thay đổi schema

Nếu vừa có `cpu` vừa có `memory`, số K toàn database là tổng K của hai measurement/table, dù chúng có cùng tag set `host=web01,site=hcm`. Đổi tên measurement `cpu` thành `cpu_usage` tạo một phạm vi series khác; phải cộng cả hai khi xét dữ liệu còn lưu. Chuyển một thuộc tính từ field sang tag có thể đổi số K; ngay cả khi values không đổi, phép tính trước và sau chuyển schema chưa chắc so sánh trực tiếp được.


## 9. Theo dõi cardinality và tối ưu vận hành

Không có một ngưỡng cardinality tuyệt đối dùng chung cho tất cả hệ thống. Một triệu tag sets có thể là vấn đề lớn trên một deployment TSM dùng index bộ nhớ, trong khi một triển khai InfluxDB 3 có tài nguyên/kiến trúc khác sẽ xử lý theo mô hình chi phí riêng. Cần theo dõi **xu hướng tăng** và **chi phí thực tế**, không chỉ một số đếm chụp tại một thời điểm.

### 9.1. Bộ chỉ số kiểm tra định kỳ

| Câu hỏi cần trả lời | Phép quan sát nên thực hiện | Giải thích kết quả |
| --- | --- | --- |
| Có bao nhiêu series keys của `cpu` đang xuất hiện? | Đếm DISTINCT đầy đủ các tag columns trong một cửa sổ | K theo table và thời gian |
| Host nào phát nhiều tổ hợp tags bất thường? | K theo `host`, sắp giảm dần | Phát hiện một máy sinh thêm cores, devices, interface hoặc dimension lạ |
| Một tag key có tăng số giá trị phân biệt đột biến? | Đếm DISTINCT của `request_id`, `device`, `container_id`... | Gợi ý nguyên nhân tăng cardinality |
| Mức ghi dữ liệu đang tăng vì thêm series hay thêm samples? | So K cùng P/giây và dữ liệu ingest | Tách tăng nguồn/nhóm khỏi tăng tần suất |
| Truy vấn có chậm? | Theo dõi latency, CPU/memory, bytes/rows scan, phạm vi thời gian | Cardinality có thể là một yếu tố trong nhiều yếu tố |
| Retention hoặc schema thay đổi có làm hai báo cáo lệch? | So cùng scope, time window, full tag set và phiên bản | Tránh hiểu nhầm do phương pháp |

Với dataset Core trong bài, truy vấn sau minh họa cách xác định số points và số cores khác nhau theo máy; **đây chưa phải phép tính K đầy đủ** nếu còn tags khác `site/host/core`:

~~~sql
SELECT
  host,
  COUNT(*) AS points,
  COUNT(DISTINCT core) AS distinct_cores
FROM cpu
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY host
ORDER BY points DESC;
~~~

Khi phân tích một production system, bổ sung hoặc kiểm tra tất cả các tag columns trong schema và loại trừ các field columns. SQL nhìn tag và field như cột nên **không thể chỉ nhìn tên cột để suy vai trò** nếu không biết cách ứng dụng đã ghi line protocol.

### 9.2. Khi tăng cardinality bất thường, xử lý ra sao?

Một quy trình thực tế:

1. **Đóng băng định nghĩa đo:** ghi database, table, khoảng thời gian, danh sách tag keys dùng cho K, phiên bản server.
2. **Chọn phạm vi hẹp:** tìm host/site/table có mức K tăng nhanh nhất; kiểm tra có tag mới `pod_uid`, `request_id`, `interface` hay `cpu` không.
3. **Đối chiếu chính sách ghi:** Telegraf input/processor có vừa thêm tag không; agent có retry với timestamp mới không; client có đổi measurement names theo ID không.
4. **Kiểm tra workload:** lượng point/giây, số field keys, bytes ingest, độ trễ query và giới hạn retention. Tăng point rate và tăng series cardinality là hai nguyên nhân khác nhau.
5. **Sửa schema nguồn phát dữ liệu:** dùng bộ tag phù hợp, chuẩn hóa dimension và chặn sự mở rộng field keys không kiểm soát. Đối với các hệ đời cũ có cardinality quá lớn, cân nhắc phân vùng và retention theo nhu cầu truy vấn.
6. **Đánh giá lại bằng cùng phương pháp đếm:** đo trước/sau cùng cửa sổ và cùng cấu hình; lưu chú thích khi đổi phiên bản engine.

Ví dụ nếu một tag `request_id` mới được thêm vào mọi dòng CPU, cardinality có thể tăng gần bằng số request, dù mỗi host chỉ có hai cores. Thao tác **xóa tag trong dashboard** không tự xóa các tag sets đã được ghi trong database; cần sửa pipeline ghi và áp dụng retention hoặc phương pháp xử lý dữ liệu phù hợp với sản phẩm đang chạy. Không tự ý xóa dữ liệu lịch sử trong bước kiểm tra.

### 9.3. Cảnh báo cardinality và cảnh báo metrics khác nhau

Một ngưỡng `temp_c > 27` là **cảnh báo giá trị field**. Một ngưỡng “K của `cpu` tăng gấp đôi trong 24 giờ” là **cảnh báo thiết kế/khối lượng dữ liệu**. Cả hai cần cơ chế thực thi truy vấn theo lịch, lưu kết quả và gửi notification. **Bản thân truy vấn SQL không tự phát cảnh báo.** Khi dùng InfluxDB 3 Core, có thể triển khai job/Processing Engine hay công cụ giám sát bên ngoài tùy phiên bản và vận hành; chú ý giới hạn thời gian truy vấn và tần suất tính `DISTINCT` trên tập lớn.

Nếu phép đếm chỉ quan sát những series có điểm trong 24 giờ, các series ít khi gửi dữ liệu có thể *biến mất khỏi kết quả 24 giờ* nhưng vẫn tồn tại trong dữ liệu lưu lâu hơn. Vì thế, không nên mặc định K theo “24 giờ qua” bằng cardinality toàn bộ lưu trữ.

## 10. Bài tập thực hành và lời giải

### Bài 1 — Tính số chuỗi của cụm server

Một cụm có 50 host. Mỗi host gửi `cpu` cho 4 lõi và `cpu-total`, mỗi tag set ghi 3 field keys cùng lúc. Giả định tất cả tag sets đều có dữ liệu và `site` phụ thuộc `host`. Hỏi K và F?

**Lời giải:**

~~~text
K = 50 × (4 + 1) = 250 series keys
F = 250 × 3 = 750 field-level streams
~~~

Nếu còn một measurement `mem` với 1 tag set và 2 field keys trên mỗi host, đóng góp thêm **K_mem = 50**, **F_mem = 100**, nên toàn database có **K = 300**, **F = 850** trong phạm vi hai measurements này.

### Bài 2 — Tag cardinality và tích sai

Tập dữ liệu có tags `region` (2 giá trị), `site` (5 giá trị), `host` (100 giá trị). Mỗi host chỉ thuộc đúng một site và mỗi site chỉ thuộc đúng một region. Có một measurement, một tag set trên mỗi host và không có dimension nào khác. Hỏi K?

**Lời giải:** **K = 100**, không phải `2 × 5 × 100 = 1000`, vì region và site đã được xác định bởi host. Nếu thêm tag `core` có đúng 8 giá trị trên mỗi host, **K = 800**.

### Bài 3 — Thay đổi nào làm tăng K?

Tập mẫu có `K = 6`, `F = 12`, `P = 7`. Ghi thêm một điểm vào `web01/cpu0` ở thời điểm mới với ba fields `usage_user`, `usage_system` và `usage_idle`. Tính lại.

**Lời giải:** **K = 6**, **F = 13**, **P = 8**. Field mới chỉ xuất hiện ở **một** tag set nên F tăng **1**, chứ không tăng 6. Số field observations ban đầu 14, mẫu mới thêm ba fields nên thành **17**.

### Bài 4 — Tìm bug SQL khi đếm

Một bạn học dùng truy vấn:

~~~sql
SELECT host, COUNT(*) AS total_series
FROM cpu
GROUP BY host;
~~~

Với lab của bài, truy vấn trả `web01=3, web02=2, web03=2`. Tại sao đó không phải cardinality?

**Lời giải:** Đây là **số rows/points** trên từng host, vì `web01/cpu0` có hai timestamps. Để đếm series keys, phải `SELECT DISTINCT site,host,core` (và mọi tag khác nếu có), rồi đếm trên kết quả DISTINCT, như mục 6.3.

### Bài 5 — Di trú giữa các phiên bản

Hệ thống cũ dùng InfluxDB 2.x Flux `influxdb.cardinality()`. Sau khi chuyển sang InfluxDB 3 Core, nhóm thử chạy nguyên truy vấn Flux và nhận lỗi. Nên làm gì?

**Lời giải:** InfluxDB 3 Core không hỗ trợ Flux; chuyển mục đích tính K thành SQL với full tag set, phạm vi database/table và cửa sổ thời gian đã xác định. Kiểm tra schema sau di trú, vì thay đổi mapping bucket/database, measurement/table hoặc tags/fields có thể làm hai phép đo khác nhau. Không gọi `SHOW SERIES CARDINALITY` theo thói quen v1 rồi kỳ vọng Core phải hỗ trợ.

### Bài 6 — Phân tích một cảnh báo sai

Một job chạy mỗi phút, tính K với `WHERE time >= now() - INTERVAL '5 minutes'`. Số K của các sensor ngủ 10 phút/lần đột ngột giảm. Có phải series đã bị xóa?

**Lời giải:** **Chưa thể kết luận.** Cửa sổ 5 phút chỉ thấy series có ít nhất một point trong khoảng này; những sensor phát thưa 10 phút/lần sẽ vắng mặt ở nhiều lần đo. Cần dùng một cửa sổ phù hợp chu kỳ sensor và retention, hoặc báo cáo rõ “active series keys trong 5 phút” thay vì “tổng series của toàn hệ thống”.

## 11. Ghi nhớ

- **Series key K** trong phép tính của bài là tổ hợp **measurement/table + toàn bộ tag set**. **F** còn phân biệt thêm **field key**. Đừng đồng nhất cả hai với số points hoặc số rows SQL.
- Thay **timestamp** hay **giá trị field** thường không tạo series key mới. Thêm/chỉnh **tag values**, tag keys hoặc measurement có thể tạo tổ hợp mới.
- Khi tính cardinality từ số giá trị tags, nhân các miền độc lập chỉ là trường hợp đặc biệt; số K thực tế phải đếm **tổ hợp đã xuất hiện**, nhất là khi `site` phụ thuộc `host`.
- InfluxDB 1.x và 2.x OSS/TSM có cơ chế cardinality và index khác InfluxDB 3 Core. Cần dùng lệnh phù hợp từng edition; **Core truy vấn bằng SQL để tính tag combinations đã xuất hiện** và không hỗ trợ Flux.
- Luôn ghi **database/bucket, table/measurement, cửa sổ thời gian, full tag set, phiên bản và cách đếm** cùng kết quả cardinality để vận hành và so sánh được.
- Theo dõi K, F, P, các tags cardinality cao và hiệu năng thực tế cùng nhau; lựa chọn schema phải xuất phát từ nhu cầu truy vấn, Telegraf/thiết bị nguồn và chi phí của engine đang sử dụng.

## Tài liệu chính thức tham khảo

1. [InfluxDB 2.x — Data elements: measurement, tag set, series key và field set](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/)
2. [InfluxDB 2.x — FAQ: series cardinality, index và kiểm soát cardinality](https://docs.influxdata.com/influxdb/v2/reference/faq/)
3. [InfluxDB 2.x Flux — influxdb.cardinality()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/cardinality/)
4. [InfluxDB 1.x — InfluxQL schema exploration và SHOW SERIES](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/)
5. [InfluxDB 1.x — InfluxQL specification](https://docs.influxdata.com/influxdb/v1/query_language/spec/)
6. [InfluxDB 3 Core — Series và data model glossary](https://docs.influxdata.com/influxdb3/core/reference/glossary/)
7. [InfluxDB 3 Core — Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
8. [InfluxDB 3 Core — Hỗ trợ tính năng InfluxQL](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
9. [InfluxDB 3 Core — Get started: query SQL và InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/)

*Các ví dụ SQL/HTTP nhắm InfluxDB 3 Core; phần InfluxQL metadata và Flux được ghi rõ cho thế hệ tương ứng. Hãy đối chiếu với đúng phiên bản/edition trước khi dùng trong production. Vòng Content QA chuyên môn của chương trình học thuộc STEP 6 NEW.*
