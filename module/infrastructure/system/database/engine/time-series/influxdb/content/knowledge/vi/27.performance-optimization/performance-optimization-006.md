# Chi phí pivot, join, sắp xếp và truy vấn nhiều chuỗi

> **Chương:** Tối ưu hiệu năng  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Phân tích chi phí CPU, bộ nhớ, I/O và dữ liệu trung gian khi biến đổi dữ liệu chuỗi thời gian bằng pivot, join, sort và khi truy vấn nhiều series. Ví dụ phân biệt InfluxDB 1.x/2.x dùng InfluxQL hoặc Flux với InfluxDB 3 dùng SQL; trọng tâm là giảm số hàng, số cột, số nhóm và lượng dữ liệu phải giữ trong bộ nhớ.
> **Phạm vi phiên bản của ví dụ:** InfluxQL minh họa truy vấn TSM 1.x/2.x; Flux minh họa InfluxDB 2.x (cần kiểm tra Flux version đi kèm bản server); SQL và DataFusion plan minh họa InfluxDB 3 Core.

## 1. Vì sao bốn thao tác này dễ làm query chậm?

Dữ liệu chuỗi thời gian thường được lưu theo dạng dài (long format): mỗi điểm đo có timestamp, tag set, field key và field value. Cấu trúc này thuận lợi cho ingest và lưu trữ, nhưng dashboard hoặc phép tính liên quan nhiều metric đôi khi cần dạng rộng (wide format), cần ghép dữ liệu từ nhiều measurement/table hoặc cần sắp xếp kết quả theo thời gian.

Bốn thao tác thường xuất hiện trong các truy vấn đó:

- **Pivot:** chuyển các giá trị phân biệt trong một cột thành nhiều cột. Bảng kết quả có thể rộng lên nhanh theo số field hoặc dimension được pivot.
- **Join:** ghép các hàng của hai tập dữ liệu dựa trên khóa chung. Khóa không đủ chặt có thể khiến một hàng khớp với nhiều hàng phía bên kia và làm số hàng đầu ra tăng mạnh.
- **Sort:** sắp xếp hàng theo một hoặc nhiều cột. Sắp xếp tập dữ liệu lớn tiêu tốn CPU và thường cần giữ hoặc xử lý nhiều hàng trước khi trả kết quả.
- **Truy vấn nhiều series:** mở rộng phạm vi từ một host hoặc sensor sang hàng trăm/hàng nghìn tag set. Số series, bảng, iterator, window và kết quả trung gian cùng tăng.

Các thao tác này không phải lúc nào cũng xấu. Pivot có ích khi cần ghép nhiều field cùng timestamp; join cần thiết khi hai nguồn có schema khác nhau; sort cần thiết khi kết quả phải có thứ tự xác định. Vấn đề xuất hiện khi thực hiện quá sớm, trên phạm vi dữ liệu quá rộng hoặc với khóa nhóm không phù hợp.

Một truy vấn có thể được xem như chuỗi các tập dữ liệu trung gian:

~~~text
Nguồn dữ liệu
    |
    v
Lọc thời gian + tag + measurement/table
    |
    v
Chọn field/cột cần thiết
    |
    v
Aggregate hoặc downsample (nếu phù hợp)
    |
    +----> Pivot / Join
                |
                v
              Sort
                |
                v
          Kết quả trả về
~~~

Thứ tự thực tế còn phụ thuộc vào query planner và khả năng pushdown của từng phiên bản. Sơ đồ này thể hiện nguyên tắc giảm dữ liệu đầu vào trước khi chạy phép biến đổi tốn tài nguyên.

## 2. Mô hình chi phí cần quan sát

### 2.1. Bốn đại lượng ảnh hưởng trực tiếp

| Đại lượng | Câu hỏi cần trả lời | Dấu hiệu truy vấn tốn kém |
|---|---|---|
| Số hàng đầu vào | Query đọc bao nhiêu point/row? | Time range dài, filter thiếu chọn lọc |
| Số nhóm/series | Có bao nhiêu tag set hoặc group key? | Nhiều host/device/region cùng được truy vấn |
| Kích thước dữ liệu trung gian | Sau pivot/join còn bao nhiêu hàng và cột? | Row multiplication, bảng rộng, nhiều cột không dùng |
| Chi phí thứ tự | Bao nhiêu hàng phải được sắp xếp? | Sort nhiều hàng trước khi aggregate hoặc limit |

Một query có thể đọc không quá nhiều point nhưng vẫn tốn bộ nhớ nếu pivot tạo bảng rất rộng. Ngược lại, một query có kết quả cuối nhỏ vẫn có thể chậm nếu join phải ghép hai tập dữ liệu lớn rồi mới loại bỏ phần lớn hàng.

### 2.2. Ước lượng fan-out của nhiều series

Giả sử một hệ thống có 2.000 thiết bị, mỗi thiết bị gửi metric mỗi giây. Truy vấn một giờ dữ liệu thô có thể đọc khoảng:

\[
2.000 \times 3.600 = 7.200.000 \text{ điểm}
\]

Nếu query tạo bucket một phút, số hàng tổng hợp lý tưởng còn khoảng:

\[
2.000 \times 60 = 120.000 \text{ hàng}
\]

Đây chỉ là ước lượng theo một metric và một điểm mỗi giây; số thực tế phụ thuộc số field, tag set, tần suất ingest và dữ liệu thiếu. Tuy vậy, phép tính cho thấy downsample trước khi pivot/join có thể giảm mạnh lượng dữ liệu trung gian.

### 2.3. Chi phí khác nhau giữa TSM và InfluxDB 3

- **InfluxDB 1.x và 2.x dùng TSM:** series được nhận diện bởi measurement và tag set. Tag được index, field value không được index theo cách tag được index. Query nhiều series có thể cần nhiều series iterator và đọc nhiều TSM blocks. Trong InfluxQL, `EXPLAIN` cho thấy số shard, series, file và block liên quan.
- **InfluxDB 2.x dùng Flux:** kết quả được tổ chức thành các table theo group key. Nhiều group key tạo nhiều bảng; pivot/join/sort và các hàm không pushdown có thể khiến dữ liệu được xử lý trong bộ nhớ của Flux runtime.
- **InfluxDB 3:** dữ liệu được tổ chức theo database/table, lưu trữ theo dạng cột trên Parquet. Bộ lọc thời gian/tag và projection cột có thể giúp giảm số file/cột cần đọc. SQL planner có thể tối ưu thứ tự và cách thực thi join, nhưng `ORDER BY` trên tập dữ liệu lớn và truy vấn nhiều giá trị chuỗi vẫn có chi phí đáng kể.

Không nên lấy một chỉ số từ TSM áp nguyên xi sang InfluxDB 3. Số series, số table, số row và số file Parquet là các tín hiệu khác nhau; hãy dùng công cụ phân tích của đúng engine.

## 3. Pivot: đổi dữ liệu dài thành bảng rộng

### 3.1. Pivot làm gì?

Ví dụ dữ liệu dạng dài:

| _time | host | _field | _value |
|---|---|---|---:|
| 10:00 | edge-01 | cpu_pct | 42 |
| 10:00 | edge-01 | mem_pct | 71 |
| 10:01 | edge-01 | cpu_pct | 45 |
| 10:01 | edge-01 | mem_pct | 72 |

Sau pivot theo `_field`, kết quả dạng rộng:

| _time | host | cpu_pct | mem_pct |
|---|---|---:|---:|
| 10:00 | edge-01 | 42 | 71 |
| 10:01 | edge-01 | 45 | 72 |

Pivot thuận tiện khi cần so sánh nhiều field tại cùng timestamp. Tuy nhiên, mỗi giá trị phân biệt của `columnKey` có thể tạo một cột mới. Nếu `columnKey` là một dimension có hàng nghìn giá trị, bảng kết quả có thể trở nên rất rộng.

### 3.2. Các yếu tố quyết định chi phí pivot

Trong Flux, `pivot()` dùng ba tham số quan trọng:

- `rowKey`: xác định các hàng logic của bảng sau pivot.
- `columnKey`: giá trị nào trở thành tên cột mới.
- `valueColumn`: cột chứa giá trị được đưa vào ô của bảng rộng.

Chi phí thường tăng theo:

1. Số hàng đầu vào phải xét.
2. Số tổ hợp `rowKey` cần tạo.
3. Số giá trị phân biệt của `columnKey`.
4. Số group key/table phải xử lý.
5. Kích thước các giá trị và số cột được giữ lại.

Một phép pivot với `columnKey: ["_field"]` và chỉ vài field ổn định thường dễ kiểm soát hơn pivot theo `device_id`, `request_id` hoặc một tag có hàng chục nghìn giá trị.

Một điểm quan trọng về tính đúng đắn: nếu nhiều hàng đầu vào cùng ánh xạ đến một cặp `rowKey` và `columnKey`, Flux pivot dùng giá trị cuối cùng gặp được cho ô đó. Nếu đây không phải kết quả mong muốn, phải aggregate hoặc loại trùng trước pivot.

### 3.3. Không pivot trước khi lọc

Truy vấn kém hiệu quả thường bắt đầu từ một khoảng thời gian rộng, lấy nhiều measurement/field rồi pivot, sau đó mới lọc host hoặc field. Khi đó, runtime phải tạo bảng rộng cho dữ liệu sẽ bị loại bỏ sau cùng.

Nên lọc time range, measurement, field và tag trước khi pivot:

~~~flux
from(bucket: "infra")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r.host == "edge-01" and
        (r._field == "cpu_pct" or r._field == "mem_pct")
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

Query này giới hạn còn một host, hai field và dữ liệu đã aggregate theo phút trước khi chuyển sang dạng rộng. Nếu dashboard cần nhiều host, có thể bỏ filter host nhưng vẫn giữ host trong `rowKey` hoặc group key để không trộn dữ liệu của các máy.

### 3.4. Chọn rowKey đủ nhận diện series

Nếu `rowKey` chỉ chứa `_time` nhưng input có nhiều host, dữ liệu từ các host có thể bị đặt vào cùng một hàng logic trong cùng table. Nếu group key vẫn tách từng host, Flux có thể giữ các table riêng; tuy nhiên khi chủ động ungroup trước pivot, thiếu host trong rowKey sẽ làm mất identity của series.

Ví dụ an toàn khi muốn giữ riêng từng host và region:

~~~flux
data
    |> group(columns: ["region", "host"])
    |> pivot(
        rowKey: ["_time", "region", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

Quy tắc: mọi dimension cần phân biệt trong kết quả phải nằm trong group key hoặc `rowKey`. Không bỏ tag nhận diện chỉ để giảm số cột, nếu điều đó khiến các thiết bị bị gộp sai.

### 3.5. Hạn chế độ rộng bảng

Trước khi pivot:

- Chỉ giữ field cần cho phép tính hoặc panel.
- Chọn `columnKey` có số giá trị hữu hạn và nhỏ.
- Aggregate các điểm trùng về cùng timestamp nếu nghiệp vụ cho phép.
- Giữ tag định danh cần thiết trong row key/group key.
- Không pivot các ID ngẫu nhiên hoặc dimension gần như duy nhất.
- Nếu cần hàng nghìn cột, cân nhắc giữ dạng dài và để visualization/grouping xử lý thay vì buộc query tạo một bảng rộng.

Pivot không làm giảm lượng thông tin; nó thay đổi cách bố trí thông tin. Dạng rộng có thể tiện cho consumer nhưng có thể tốn bộ nhớ hơn dạng dài.

## 4. Khi nào dùng union + pivot thay cho join trong Flux?

### 4.1. Hai field cùng nguồn dữ liệu thường không cần join

Nếu CPU và memory là hai field của cùng measurement/bucket, chúng có cùng nguồn và thường chia sẻ timestamp/tag set. Cách đơn giản là lọc cả hai field trong một stream, aggregate rồi pivot:

~~~flux
from(bucket: "infra")
    |> range(start: -2h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r.host == "edge-01" and
        (r._field == "cpu_pct" or r._field == "mem_pct")
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

Cách này tránh tạo hai stream độc lập rồi ghép từng cặp hàng. Nó cũng giảm nguy cơ group key giữa hai stream không tương thích.

### 4.2. Hai stream từ cùng nguồn: union rồi pivot

Nếu hai nhánh query được định nghĩa riêng, có thể dùng `union()` để nối stream rồi pivot:

~~~flux
cpu =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host" and
            r._field == "cpu_pct"
        )
        |> keep(columns: ["_time", "host", "_field", "_value"])

mem =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host" and
            r._field == "mem_pct"
        )
        |> keep(columns: ["_time", "host", "_field", "_value"])

union(tables: [cpu, mem])
    |> group(columns: ["host"])
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> sort(columns: ["_time"])
~~~

`union()` nối các hàng từ hai stream; `pivot()` căn các field theo `_time` và `host`. Với hai tập cùng schema, tài liệu Flux khuyến nghị cách `union()` + `pivot()` vì thường hiệu quả hơn join package.

Cần giữ các cột `_time`, tag nhận diện, `_field` và `_value` trong cả hai nhánh. Nếu group key của các stream khác nhau, hãy chuẩn hóa bằng `group()` trước pivot. Đừng bỏ `host` nếu kết quả cần tách từng máy.

## 5. Join: chi phí ghép hai tập dữ liệu

### 5.1. Join tạo hàng mới theo khóa khớp

Khác với union, join ghép các hàng từ hai phía dựa trên điều kiện. Giả sử mỗi host có 60 điểm CPU và 60 điểm memory trong một giờ:

- Join theo `host` đơn lẻ: mỗi hàng CPU có thể khớp với mọi hàng memory của cùng host.
- Join theo `host` và timestamp: mỗi điểm chỉ khớp với điểm cùng host và cùng thời điểm (nếu timestamp trùng).
- Join sau khi aggregate theo cùng cửa sổ: số hàng cần ghép nhỏ hơn nhiều.

Nếu một khóa có `m` hàng ở bên trái và `n` hàng ở bên phải, join theo khóa đó có thể tạo đến `m × n` cặp hàng. Đây là lý do join theo tag host đơn lẻ thường gây bùng nổ kết quả khi mỗi host có nhiều điểm thời gian.

### 5.2. Chọn khóa join đầy đủ

Đối với dữ liệu chuỗi thời gian, khóa thường gồm:

- Timestamp hoặc timestamp đã được chuẩn hóa theo cùng window.
- Tag nhận diện đối tượng, chẳng hạn `host`, `device` hoặc `site`.
- Các dimension khác nếu cần tách series.

Không join chỉ theo `host` khi hai phía đều chứa nhiều điểm cho mỗi host. Nếu hai metric có sampling interval khác nhau, timestamp gốc có thể không khớp. Hãy aggregate về cùng cửa sổ thời gian trước khi join hoặc dùng phương pháp căn thời gian phù hợp với semantics nghiệp vụ.

Inner join loại các hàng không có đối tác ở phía còn lại. Left join giữ mọi hàng bên trái và trả null ở cột bên phải khi không tìm thấy match. Chọn loại join theo ý nghĩa dữ liệu, không chỉ vì một loại cho kết quả ít hàng hơn.

### 5.3. Flux join cần group key tương thích

Trong Flux, join package ghép các table có group key instance tương ứng. Hai stream có cùng cột join nhưng group key khác nhau vẫn có thể không ghép được hoặc trả kết quả bất ngờ. Chuẩn hóa group key trước khi join.

Ví dụ hai nguồn khác nhau, đã aggregate cùng phút và cùng host:

~~~flux
import "join"

cpu =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host_cpu" and
            r._field == "usage_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "cpu_pct"})
        |> group(columns: ["host"])

mem =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host_memory" and
            r._field == "used_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "mem_pct"})
        |> group(columns: ["host"])

join.inner(
    left: cpu,
    right: mem,
    on: (l, r) => l.host == r.host and l._time == r._time,
    as: (l, r) => ({l with mem_pct: r.mem_pct})
)
    |> sort(columns: ["_time"])
~~~

Hai stream cùng group theo `host`; điều kiện join gồm cả host và `_time`. Các cột không cần thiết đã được loại trước join. Việc aggregate theo cùng phút giảm số hàng và làm timestamp có cơ hội khớp.

Hàm `join()` cũ trong package universe được đánh dấu deprecated khi Flux chuyển sang join package API ở mốc 0.172.0; các hàm như `join.inner()` và `join.left()` là cú pháp cần dùng ở phiên bản Flux hỗ trợ chúng. Các bản Flux cũ có thể chỉ có hàm `join()` dạng cũ. Kiểm tra phiên bản Flux đi kèm InfluxDB trước khi dùng cú pháp mới; không sao chép ví dụ từ một phiên bản Flux khác mà không xác minh tương thích.

### 5.4. Khi nào join thật sự cần thiết?

Dùng join khi hai stream có schema khác nhau hoặc đến từ hai nguồn dữ liệu khác nhau và cần ghép thành một hàng logic. Ví dụ:

- Metric CPU trong một bucket và metric memory trong bucket khác.
- Telemetry cảm biến ghép với bảng hiệu chuẩn hoặc metadata thiết bị.
- Số liệu thời gian ghép với lịch ca vận hành hoặc trạng thái sự kiện.

Nếu hai tập dữ liệu cùng nguồn, cùng schema và chỉ khác field, thử một query nhiều field hoặc union + pivot trước. Join tổng quát hơn nhưng có nhiều điều kiện ghép, yêu cầu group key và nguy cơ tăng số hàng.

## 6. InfluxDB 3 SQL: join và sắp xếp

### 6.1. SQL hỗ trợ JOIN giữa các table

InfluxDB 3 Core dùng SQL dựa trên Apache Arrow DataFusion và hỗ trợ các dạng INNER, LEFT, RIGHT và FULL OUTER JOIN. SQL tiện khi ghép các measurement/table khác nhau, nhưng join vẫn cần khóa phù hợp và phạm vi đầu vào có kiểm soát.

Ví dụ ghép CPU và memory theo host và phút:

~~~sql
WITH cpu AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(cpu_pct) AS cpu_pct
    FROM host_cpu
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, 2
),
memory AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(mem_pct) AS mem_pct
    FROM host_memory
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, 2
)
SELECT
    c.bucket AS time,
    c.host,
    c.cpu_pct,
    m.mem_pct
FROM cpu AS c
INNER JOIN memory AS m
    ON c.bucket = m.bucket
    AND c.host = m.host
ORDER BY time, host;
~~~

Mỗi CTE đã giới hạn time range và aggregate về một hàng mỗi host mỗi phút trước khi join. Đây thường là cách giảm chi phí so với join hai tập point thô.

Nếu muốn giữ host có CPU nhưng thiếu memory ở một phút, dùng LEFT JOIN và hiểu rằng `mem_pct` có thể null. Không thay null thành 0 nếu điều đó làm sai ý nghĩa của phép đo.

### 6.2. Tránh many-to-many join ngoài ý muốn

Ví dụ không nên:

~~~sql
SELECT
    c.time,
    c.host,
    c.cpu_pct,
    m.mem_pct
FROM host_cpu AS c
JOIN host_memory AS m
    ON c.host = m.host
WHERE c.time >= now() - INTERVAL '1 hour'
  AND m.time >= now() - INTERVAL '1 hour';
~~~

Nếu mỗi host có nhiều điểm CPU và memory trong một giờ, mọi điểm CPU của host đó có thể khớp với mọi điểm memory của cùng host. Kết quả có thể phình lên theo tích số hàng của hai phía. Query còn không xác định cặp timestamp nào có ý nghĩa.

Sửa bằng cách aggregate theo cùng time bin và join theo cả bucket lẫn host, như ví dụ ở mục 6.1. Nếu mục tiêu chỉ là tính trung bình CPU và memory độc lập, có thể query và aggregate từng table riêng rồi trả hai kết quả, không cần join.

### 6.3. Project cột cần thiết trước join

Không dùng `SELECT *` khi chỉ cần một vài cột. Mỗi cột thừa làm tăng dữ liệu phải đọc, chuyển qua operator và serialize về client. Với bảng telemetry có nhiều tag/field, hãy chọn chính xác:

- Timestamp hoặc bucket.
- Tag dùng để nhận diện series/join.
- Các field cần tính hoặc hiển thị.

Trong CTE, dùng projection rõ ràng và chỉ giữ các khóa cùng metric cần thiết. Điều này đặc biệt hữu ích khi table có nhiều tag hoặc schema rộng.

### 6.4. Predicate pushdown và giới hạn thời gian

Đặt điều kiện thời gian và tag trong từng nhánh CTE trước join. InfluxDB 3 lưu dữ liệu trong Parquet; bộ lọc `WHERE` theo time range và tag giúp giảm file/row cần truy xuất. Nếu chỉ lọc ở query ngoài sau khi join, engine có thể phải xử lý nhiều dữ liệu trung gian hơn, tùy khả năng optimizer đẩy predicate vào trong.

Nên kiểm tra physical plan thay vì giả định mọi predicate đều được pushdown. Query planner có thể biến đổi thứ tự operator, nhưng một truy vấn có phạm vi thời gian rõ và projection nhỏ vẫn dễ tối ưu và dễ đọc hơn.

## 7. Sort: chỉ sắp xếp khi thứ tự có ý nghĩa

### 7.1. Sort là một bước xử lý thực sự

Sắp xếp yêu cầu engine so sánh khóa và tổ chức lại hàng. Với tập kết quả lớn, sort có thể tiêu tốn CPU và bộ nhớ; một truy vấn có thể nhanh khi bỏ `ORDER BY` nhưng chậm đáng kể khi yêu cầu sắp xếp toàn bộ dữ liệu.

Trước khi thêm sort, xác định:

- Người dùng có thật sự cần thứ tự toàn cục hay chỉ cần nhóm theo series?
- Query đã trả dữ liệu theo thứ tự thời gian phù hợp chưa?
- Có thể aggregate để giảm số hàng trước khi sort không?
- Có thể giới hạn số hàng bằng `LIMIT` mà vẫn giữ đúng kết quả không?
- Có đang sort các cột chuỗi dài hoặc nhiều dimension không cần thiết không?

Không bỏ sort nếu hợp đồng API yêu cầu thứ tự xác định. Thay vào đó, giảm tập dữ liệu trước khi sort.

### 7.2. Flux sort sau group/pivot

Trong Flux, `group()` có thể thay đổi cách chia table và không đảm bảo thứ tự hàng. Nếu pipeline cần thứ tự thời gian sau regroup hoặc pivot, dùng `sort()` ở cuối phần biến đổi:

~~~flux
from(bucket: "infra")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r._field == "cpu_pct"
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

Không đặt `sort()` trước filter hoặc aggregate nếu những bước sau sẽ loại bỏ phần lớn hàng. Sort sau khi giảm số hàng thường ít tốn kém hơn.

Trong InfluxDB OSS 2.10, tài liệu tối ưu Flux liệt kê tổ hợp `sort() |> limit()` trong các tổ hợp có thể pushdown. Điều này phụ thuộc dạng query và phiên bản; hãy dùng profiler để xác nhận thay vì coi mọi sort đều được đẩy xuống storage.

### 7.3. SQL ORDER BY và LIMIT

Trong SQL, `ORDER BY` quy định thứ tự kết quả toàn cục. Ví dụ lấy 100 điểm gần nhất:

~~~sql
SELECT time, host, cpu_pct
FROM host_cpu
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY time DESC
LIMIT 100;
~~~

Query này có mục đích khác với việc sắp xếp toàn bộ 24 giờ theo thời gian tăng dần rồi trả tất cả hàng. Nếu chỉ cần 100 điểm mới nhất, hãy nói rõ điều đó bằng `ORDER BY time DESC LIMIT 100`.

Nếu query cần toàn bộ chuỗi thời gian để vẽ biểu đồ, hãy giảm độ phân giải bằng aggregate/window trước khi order. Tránh sắp xếp hàng triệu điểm thô nếu biểu đồ chỉ hiển thị vài trăm hoặc vài nghìn điểm.

### 7.4. Không nhầm thứ tự của từng series với thứ tự toàn cục

Một truy vấn trả nhiều series có thể có thứ tự thời gian trong từng series nhưng không đảm bảo một thứ tự toàn cục giữa tất cả series. Nếu client cần merge thành một timeline duy nhất, phải quy định khóa sort rõ ràng, ví dụ `_time` rồi `host`.

Trong Flux, sort thường thực hiện trong từng table. Nếu cần thứ tự xuyên nhiều host, phải cân nhắc ungroup thành một table rồi sort, nhưng thao tác đó có thể gom lượng dữ liệu lớn vào cùng một luồng. Chỉ làm khi consumer thật sự cần.

## 8. Truy vấn nhiều series: chi phí của fan-out

### 8.1. Một series trong TSM không giống một table trong Flux

Trong InfluxDB 1.x/2.x TSM, một series gắn với measurement và tag set. Ví dụ `host=web-01,region=ap-southeast-1` là một series riêng so với `host=web-02,region=ap-southeast-1`.

Trong Flux, các tag thường nằm trong group key, vì vậy nhiều tổ hợp tag tạo nhiều table. Mỗi operator có thể phải xử lý nhiều table; số series/table tăng làm tăng overhead quản lý và dữ liệu kết quả.

Trong InfluxDB 3, table chứa các tag/field và query engine dùng columnar Parquet. Không nên coi số table là số series TSM. Tuy vậy, truy vấn nhiều giá trị tag và trả nhiều hàng vẫn làm tăng scan, compute, sort và kích thước kết quả.

### 8.2. Tag filter và field filter có chi phí khác nhau trong TSM

Với InfluxDB 1.x/2.x TSM, tag values được index còn field values không được index theo cách tương tự. Một điều kiện chọn lọc trên tag thường giúp thu hẹp series trước khi đọc field values.

Ví dụ:

~~~sql
SELECT mean("cpu_pct")
FROM "host"
WHERE time >= now() - 1h
  AND "region" = 'ap-southeast-1'
GROUP BY time(1m), "host";
~~~

Điều kiện region là tag filter. Nếu `region` được lưu thành field, engine có thể phải xét nhiều dữ liệu hơn để lọc theo field. Schema phải đặt các dimension thường dùng để filter/group ở tag phù hợp và tránh tag cardinality tăng không kiểm soát.

### 8.3. Không truy vấn mọi series khi chỉ cần một nhóm

Các cách thu hẹp fan-out:

- Giới hạn time range.
- Filter tag có tính chọn lọc như region, site, host hoặc device.
- Chỉ chọn field cần thiết.
- Aggregate theo window phù hợp với mục tiêu.
- Chia dashboard thành tổng quan và drill-down.
- Tránh truy vấn tag có hàng chục nghìn giá trị nếu không cần.
- Tránh trả toàn bộ raw points cho dashboard có độ phân giải thấp.

Nếu query cần tất cả host, vẫn có thể truy vấn nhiều series; nhưng hãy chọn window và field sao cho tổng số hàng trả về phù hợp với client và visualization.

### 8.4. Số window nhân với số series

Một query `aggregateWindow(every: 1m)` trên 5.000 host trong 24 giờ có thể tạo khoảng:

\[
5.000 \times 1.440 = 7.200.000 \text{ hàng}
\]

Nếu dashboard chỉ cần xu hướng theo 15 phút:

\[
5.000 \times 96 = 480.000 \text{ hàng}
\]

Nếu người xem chỉ cần tổng quan theo site, aggregate theo site có thể giảm số nhóm hơn nữa. Chọn độ phân giải dựa trên câu hỏi cần trả lời, không chỉ dựa trên độ phân giải raw data.

## 9. Cách viết query nhiều series theo từng thế hệ

### 9.1. InfluxQL: GROUP BY time và tag

InfluxQL trong InfluxDB 1.x/2.x có thể trả nhiều series bằng `GROUP BY time()` và tag:

~~~sql
SELECT mean("cpu_pct")
FROM "host"
WHERE time >= now() - 1h
  AND "region" = 'ap-southeast-1'
GROUP BY time(1m), "host"
fill(null);
~~~

Mỗi giá trị host tạo một nhóm series trong kết quả. `GROUP BY` không phải join; InfluxQL không hỗ trợ JOIN giữa measurement theo cú pháp SQL thông thường. Nếu cần ghép hai measurement trong InfluxDB 1.x/2.x, thường phải dùng Flux hoặc ghép ở tầng ứng dụng.

Đừng thêm tag vào GROUP BY chỉ để có thêm label nếu consumer không cần dimension đó. Mỗi dimension bổ sung có thể chia nhóm nhỏ hơn và tăng số series đầu ra.

### 9.2. Flux: giữ group key có chủ đích

Ví dụ truy vấn CPU theo host:

~~~flux
from(bucket: "infra")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r._field == "cpu_pct" and
        r.region == "ap-southeast-1"
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

`group(columns: ["host"])` giữ mỗi host thành một table. Nếu cần tách thêm theo region, thêm region vào group key. Nếu không cần chia theo host, có thể aggregate chung sau khi regroup, nhưng phải xác định rõ ý nghĩa của giá trị tổng hợp.

Tránh `group()` với danh sách cột rỗng một cách vô tình. Nó gộp các table thành một group và có thể khiến dữ liệu từ các series bị trộn vào cùng phép tính.

### 9.3. InfluxDB 3 SQL: filter, aggregate và group

Ví dụ SQL cho nhiều host:

~~~sql
SELECT
    date_bin(INTERVAL '1 minute', time) AS minute,
    host,
    avg(cpu_pct) AS avg_cpu_pct
FROM host
WHERE time >= now() - INTERVAL '1 hour'
  AND region = 'ap-southeast-1'
GROUP BY 1, host
ORDER BY 1, host;
~~~

Query chỉ đọc một time range, một tag filter, một field và một group dimension. Nếu thêm `device`, `process` hoặc `container_id` vào GROUP BY, số nhóm có thể tăng đáng kể. Hãy thêm dimension chỉ khi người dùng cần drill-down đến mức đó.

Trong InfluxDB 3 Core, schema design docs khuyến nghị sắp xếp tag theo thứ tự ưu tiên truy vấn trong lần ghi đầu tiên của table. Các cột xuất hiện sớm hơn trong layout có thể được filter/truy cập nhanh hơn. Đây là đặc tính lưu trữ của InfluxDB 3, không phải quy tắc có thể áp nguyên sang TSM 1.x/2.x.

## 10. Đo và chẩn đoán chi phí truy vấn

### 10.1. InfluxDB 1.x/2.x InfluxQL: EXPLAIN

InfluxQL `EXPLAIN` hiển thị thông tin về query plan. Trong TSM, các chỉ số hữu ích gồm số shard, số series, cached values, file, block và kích thước block.

~~~sql
EXPLAIN
SELECT mean("cpu_pct")
FROM "host"
WHERE time >= now() - 1h
  AND "region" = 'ap-southeast-1'
GROUP BY time(1m), "host";
~~~

Nếu số series hoặc block rất lớn, kiểm tra time range, tag filter và GROUP BY. InfluxQL không hỗ trợ JOIN; nếu query cần join, cần chọn Flux hoặc xử lý ở tầng phù hợp.

### 10.2. InfluxDB 2.x Flux: profiler

Flux profiler có thể thêm thống kê cho toàn query và từng operator:

~~~flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "infra")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r._field == "cpu_pct"
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

Dùng profiler để xác định operator nào tiêu tốn thời gian và so sánh query trước/sau thay đổi. Một bước pivot/join có thời gian lớn có thể là dấu hiệu đầu vào quá rộng hoặc group key không phù hợp.

Tài liệu Flux khuyến nghị bắt đầu bằng các thao tác pushdown như `range()`, `filter()` và các tổ hợp được hỗ trợ. Khi một non-pushdown function chạy, Flux có thể phải kéo dữ liệu vào bộ nhớ và các bước tiếp theo tiếp tục xử lý trong runtime. Danh sách pushdown thay đổi theo phiên bản InfluxDB/Flux; kiểm tra đúng phiên bản đang triển khai.

### 10.3. InfluxDB 3 SQL: EXPLAIN và EXPLAIN ANALYZE

`EXPLAIN` cho biết logical plan và physical plan mà DataFusion dùng để chạy query. `EXPLAIN ANALYZE` thực thi query và bổ sung runtime metrics, số hàng đầu ra cùng thời gian operator.

~~~sql
EXPLAIN ANALYZE
SELECT
    date_bin(INTERVAL '1 minute', time) AS minute,
    host,
    avg(cpu_pct) AS avg_cpu_pct
FROM host
WHERE time >= now() - INTERVAL '1 hour'
  AND region = 'ap-southeast-1'
GROUP BY 1, host
ORDER BY 1, host;
~~~

Khi đọc plan, chú ý:

- Table scan và projection: engine có chỉ đọc các cột cần thiết không?
- Filter: time range/tag predicate có nằm gần scan không?
- Aggregate: có giảm số hàng trước sort/join không?
- Join: hai nhánh có bị scan quá rộng hoặc tạo quá nhiều hàng không?
- Sort: sort nhận bao nhiêu hàng và có phải sort lại không?
- Output rows: kết quả có lớn hơn dự kiến do nhiều series hoặc join key không?

Nếu plan cho thấy phải đọc nhiều file Parquet, thu hẹp WHERE hoặc xem lại partition/layout. Nếu output rows tăng bất thường sau join, kiểm tra tính duy nhất của khóa ghép.

### 10.4. So sánh trước và sau bằng cùng điều kiện

Một phép đo có ý nghĩa phải giữ cùng:

- Time range.
- Bộ tag filter.
- Các field cần trả.
- Độ phân giải aggregate.
- Số series được chọn.
- Môi trường và tải hệ thống gần tương đương.

Ghi nhận execution time, rows scanned/produced nếu có, peak memory, CPU và kích thước kết quả. Thay một yếu tố mỗi lần, ví dụ pivot trước/sau aggregate, join theo host so với host+time, hoặc sort trước/sau filter. Xác nhận kết quả vẫn đúng trước khi kết luận query mới tốt hơn.

## 11. Các mẫu tối ưu và phản mẫu

| Mẫu kém hiệu quả | Vấn đề | Mẫu nên ưu tiên |
|---|---|---|
| Pivot trước filter | Tạo cột/hàng cho dữ liệu sẽ bị loại | Filter time, measurement, field, tag trước |
| Pivot theo ID gần như duy nhất | Bảng cực rộng | Pivot theo field key hữu hạn |
| Pivot khi cùng dữ liệu chỉ khác field | Không cần join tổng quát | Một stream nhiều field hoặc union + pivot |
| Join chỉ theo host | Nhiều điểm cùng host ghép chéo | Join theo host và time bucket |
| Join hai tập raw points | Nhiều hàng trung gian | Aggregate mỗi nhánh trước join |
| Flux join với group key khác nhau | Không có table pair phù hợp | Chuẩn hóa group key trước join |
| Sort trước aggregate/filter | Sắp xếp nhiều hàng sẽ bị loại | Giảm hàng trước sort |
| SELECT * trong SQL | Đọc/serialize cột không cần thiết | Projection đúng cột cần dùng |
| Query mọi host và mọi field | Fan-out lớn | Filter tag và chọn field |
| GROUP BY nhiều tag không cần thiết | Số nhóm tăng | Chỉ group theo dimension cần hiển thị |
| Flux group() không tham số ngoài ý muốn | Trộn các series vào một table | Giữ group key hoặc chỉ định columns rõ |
| Trả raw points cho biểu đồ tổng quan | Nhiều dữ liệu hơn độ phân giải hiển thị | Aggregate/downsample theo khoảng phù hợp |

## 12. Bài thực hành: ghép CPU và memory cho nhiều host

### 12.1. Kịch bản và yêu cầu

Một cụm có 1.000 host. CPU và memory được ghi vào hai measurement/table khác nhau, mỗi host gửi một mẫu mỗi 10 giây. Dashboard cần hiển thị trung bình CPU và memory theo từng phút trong 6 giờ.

Nếu query raw data, mỗi metric có khoảng:

\[
1.000 \times 6 \times 60 \times 6 = 2.160.000 \text{ điểm}
\]

Hai metric có thể tạo khoảng 4,32 triệu điểm đầu vào trước khi ghép. Sau aggregate một phút, mỗi metric còn khoảng:

\[
1.000 \times 6 \times 60 = 360.000 \text{ hàng}
\]

Hai nhánh được giảm dữ liệu trước join. Nếu join theo host đơn lẻ, số cặp có thể tăng theo tích số hàng mỗi host. Join theo host và bucket phút tạo tối đa một cặp tương ứng cho mỗi host/phút nếu dữ liệu đã được aggregate thành duy nhất.

### 12.2. Flux: aggregate rồi join

~~~flux
import "join"

cpu =
    from(bucket: "infra")
        |> range(start: -6h)
        |> filter(fn: (r) =>
            r._measurement == "host_cpu" and
            r._field == "usage_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "cpu_pct"})
        |> group(columns: ["host"])

mem =
    from(bucket: "infra")
        |> range(start: -6h)
        |> filter(fn: (r) =>
            r._measurement == "host_memory" and
            r._field == "used_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "mem_pct"})
        |> group(columns: ["host"])

join.inner(
    left: cpu,
    right: mem,
    on: (l, r) => l.host == r.host and l._time == r._time,
    as: (l, r) => ({l with mem_pct: r.mem_pct})
)
    |> sort(columns: ["_time"])
~~~

Kiểm tra số hàng sau aggregate và số hàng sau join. Nếu số hàng sau join cao hơn nhiều so với số host × số phút, kiểm tra trùng khóa, tag set và timestamp.

### 12.3. InfluxDB 3 SQL: CTE và join

~~~sql
WITH cpu AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(usage_pct) AS cpu_pct
    FROM host_cpu
    WHERE time >= now() - INTERVAL '6 hours'
    GROUP BY 1, 2
),
memory AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(used_pct) AS mem_pct
    FROM host_memory
    WHERE time >= now() - INTERVAL '6 hours'
    GROUP BY 1, 2
)
SELECT
    c.bucket AS time,
    c.host,
    c.cpu_pct,
    m.mem_pct
FROM cpu AS c
INNER JOIN memory AS m
    ON c.bucket = m.bucket
    AND c.host = m.host
ORDER BY time, host;
~~~

Dùng `EXPLAIN ANALYZE` để xác minh engine thực sự aggregate từng nhánh trước join và kiểm tra số hàng trung gian. Không giả định CTE luôn được materialize; DataFusion có thể inline hoặc tối ưu CTE. Điều cần xác nhận là physical plan có filter/projection/aggregate hợp lý và join không làm nở dữ liệu ngoài dự kiến.

### 12.4. So sánh với truy vấn một metric

Nếu dashboard chỉ cần CPU, không truy vấn memory rồi join chỉ để dùng chung một panel. Query đúng một table, một field và một khoảng thời gian thường đơn giản hơn:

~~~sql
SELECT
    date_bin(INTERVAL '1 minute', time) AS minute,
    host,
    avg(usage_pct) AS avg_cpu_pct
FROM host_cpu
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, host
ORDER BY 1, host;
~~~

Mỗi phép join cần một lý do nghiệp vụ. Không ghép nhiều metric chỉ vì chúng có cùng tag host.

## 13. Checklist review query

### Pivot

- [ ] Đã lọc time range, measurement/table, field và tag trước pivot.
- [ ] `columnKey` có số giá trị phân biệt nhỏ và ổn định.
- [ ] `rowKey` giữ đủ identity của series.
- [ ] Đã kiểm tra trường hợp nhiều hàng trùng row/column pair.
- [ ] Đã aggregate hoặc deduplicate trước pivot khi cần.
- [ ] Chỉ giữ các cột cần thiết.

### Join

- [ ] Join thật sự cần thiết; cùng nguồn/schema đã cân nhắc union + pivot.
- [ ] Hai phía có group key tương thích (Flux).
- [ ] Khóa ghép gồm timestamp/bucket và dimension nhận diện.
- [ ] Đã kiểm tra tính duy nhất của khóa ở mỗi phía.
- [ ] Hai nhánh đã filter và aggregate trước join khi phù hợp.
- [ ] Loại join inner/left/right/full phản ánh đúng semantics dữ liệu.
- [ ] Đã đo số hàng trước và sau join.

### Sort

- [ ] Thứ tự kết quả có yêu cầu thực sự.
- [ ] Đã filter, project và aggregate trước sort.
- [ ] Không sort raw points nếu chỉ cần kết quả downsample.
- [ ] Có limit khi nghiệp vụ chỉ cần một phần kết quả.
- [ ] Đã kiểm tra sort sau group/pivot và thứ tự toàn cục so với từng table.

### Nhiều series

- [ ] Time range và tag filters đủ chọn lọc.
- [ ] Chỉ truy vấn field/cột cần thiết.
- [ ] Số series/table/group key phù hợp với câu hỏi.
- [ ] Window duration phù hợp với độ phân giải hiển thị.
- [ ] Không GROUP BY dimension có cardinality cao nếu không cần.
- [ ] Đã đo bằng công cụ đúng phiên bản: InfluxQL EXPLAIN, Flux profiler hoặc SQL EXPLAIN ANALYZE.

## 14. Bài tập và lời giải

### Bài 1 — Pivot có luôn giảm số hàng không?

Một bảng có 10.000 hàng long-format, hai field cho mỗi timestamp. Pivot theo field có thể giảm số hàng nhưng có làm mất chi phí không?

**Đáp án:** Không. Pivot thường giảm số hàng theo số field được gom vào cùng row, nhưng tạo thêm cột và phải xử lý các tổ hợp rowKey/columnKey. Chi phí bộ nhớ và độ rộng bảng vẫn có thể tăng.

### Bài 2 — Chọn columnKey

Một query pivot có 20 field key hoặc pivot theo 50.000 request ID. Lựa chọn nào an toàn hơn?

**Đáp án:** Pivot theo field key hữu hạn thường kiểm soát được độ rộng hơn. Request ID gần như duy nhất có thể tạo bảng cực rộng và không phù hợp làm columnKey.

### Bài 3 — Join theo host

Mỗi host có 60 điểm CPU và 60 điểm memory. Join chỉ theo host có thể tạo bao nhiêu cặp cho một host?

**Đáp án:** Tối đa 60 × 60 = 3.600 cặp. Join theo host và timestamp hoặc bucket đã chuẩn hóa để ghép đúng các mẫu tương ứng.

### Bài 4 — Vì sao join Flux không ra hàng?

Hai stream có cùng cột host và time nhưng group key khác nhau. Nguyên nhân có thể là gì?

**Đáp án:** Join package ghép các table có group key instance tương ứng. Dùng `group()` để chuẩn hóa group key của hai stream trước khi join.

### Bài 5 — Cùng bucket, hai field

CPU và memory là hai field của cùng measurement/bucket. Có nên tạo hai stream rồi join không?

**Đáp án:** Thường không. Query cả hai field trong một stream rồi pivot; nếu đã tách nhánh, cân nhắc union + pivot. Tài liệu Flux khuyến nghị union + pivot cho cùng nguồn/schema vì thường hiệu quả hơn join package.

### Bài 6 — Sort trước filter

Query sort 5 triệu hàng rồi filter còn 1.000 hàng. Nên thay đổi thứ tự thế nào?

**Đáp án:** Đưa filter lên trước sort để giảm số hàng cần sắp xếp. Nếu có aggregate/downsample, thực hiện trước sort khi không làm thay đổi semantics.

### Bài 7 — Nhiều host và window một phút

Một query có 4.000 host trong 12 giờ, window một phút. Ước lượng số hàng tổng hợp là bao nhiêu?

**Đáp án:** 4.000 × 12 × 60 = 2.880.000 hàng cho một metric nếu mỗi host có một hàng mỗi window. Cần filter host hoặc tăng window nếu dashboard không cần mức chi tiết đó.

### Bài 8 — InfluxQL JOIN

Có thể viết SELECT ... FROM cpu JOIN memory trong InfluxQL 1.x/2.x không?

**Đáp án:** Không. InfluxQL không hỗ trợ JOIN giữa measurement theo cú pháp SQL. Dùng Flux hoặc ghép ở tầng ứng dụng; InfluxDB 3 SQL hỗ trợ JOIN.

### Bài 9 — Flux group() không tham số

Một query gọi `group()` rồi aggregate mean. Vì sao kết quả có thể không còn một mean riêng cho mỗi host?

**Đáp án:** `group()` với columns rỗng gộp các table thành một group. Nếu muốn mean theo host, giữ host trong group key hoặc group lại theo host trước aggregate.

### Bài 10 — EXPLAIN ANALYZE

SQL query trả 500 hàng nhưng mất nhiều giây. Chỉ nhìn output rows có đủ chẩn đoán không?

**Đáp án:** Không. Dùng EXPLAIN ANALYZE để xem physical plan, số hàng trung gian và thời gian operator. Query có thể scan nhiều Parquet files hoặc join/sort tập dữ liệu lớn rồi mới trả 500 hàng.

### Bài 11 — CTE có luôn materialize không?

Dùng hai CTE aggregate trước join có bảo đảm database ghi kết quả CTE ra đĩa rồi mới join không?

**Đáp án:** Không. Query optimizer có thể inline hoặc biến đổi CTE. Kiểm tra physical plan để xác minh filter, aggregate và join thực tế.

### Bài 12 — Sort trong Flux sau group

Sau `group(columns: ["host"])`, query cần thứ tự thời gian trong từng table. Làm gì?

**Đáp án:** Dùng `sort(columns: ["_time"])` sau group. Nếu cần thứ tự toàn cục giữa các host, phải thiết kế group/ungroup và sort rõ ràng, đồng thời đo chi phí.

### Câu hỏi tự kiểm tra

1. **Pivot làm thay đổi dạng dữ liệu nào?** Từ long sang wide bằng cách đưa giá trị columnKey thành cột.
2. **Ba tham số quan trọng của Flux pivot là gì?** rowKey, columnKey và valueColumn.
3. **Yếu tố nào làm pivot rộng nhanh?** Số giá trị phân biệt của columnKey.
4. **Flux pivot xử lý duplicate row/column pair thế nào?** Giá trị cuối cùng gặp được được dùng.
5. **Vì sao lọc trước pivot?** Giảm hàng và cột phải xử lý.
6. **Khi nào union + pivot phù hợp hơn join?** Khi ghép dữ liệu cùng nguồn và cùng schema nhưng khác field.
7. **Join tạo hàng dựa trên điều gì?** Các giá trị khóa chung thỏa điều kiện join.
8. **Join theo host có thể nguy hiểm khi nào?** Khi mỗi host có nhiều hàng ở cả hai phía.
9. **Một khóa có m hàng trái và n hàng phải có thể tạo bao nhiêu cặp?** Tối đa m × n.
10. **Flux join package yêu cầu gì ngoài cột join?** Group key tương thích giữa các input table.
11. **Vì sao aggregate trước join?** Giảm số hàng và tạo granularity phù hợp để ghép.
12. **Inner join xử lý hàng không có match thế nào?** Loại hàng đó khỏi kết quả.
13. **Left join xử lý hàng trái không có match thế nào?** Giữ hàng trái và trả null cho cột bên phải.
14. **InfluxQL 1.x/2.x có JOIN không?** Không.
15. **InfluxDB 3 SQL dựa trên engine SQL nào?** Apache Arrow DataFusion.
16. **Vì sao SELECT * có thể chậm?** Đọc, truyền và serialize các cột không cần thiết.
17. **ORDER BY trên nhiều hàng có chi phí gì?** CPU và bộ nhớ để sắp xếp dữ liệu.
18. **Flux group() có bảo đảm thứ tự hàng không?** Không; sort nếu pipeline cần thứ tự sau regroup.
19. **InfluxDB 2.10 có tổ hợp sort |> limit được liệt kê là pushdown không?** Có, trong các dạng query được hỗ trợ.
20. **InfluxDB 1.x/2.x TSM dùng gì để nhận diện series?** Measurement và tag set.
21. **Vì sao tag filter thường hiệu quả hơn field filter trong TSM?** Tag values được index; field values không được index theo cùng cách.
22. **Flux group key ảnh hưởng gì?** Cách dữ liệu được chia thành các table và xử lý theo nhóm.
23. **Nhiều series làm tăng chi phí ở đâu?** Số iterator/table/group, hàng trung gian, aggregate và kích thước output.
24. **InfluxDB 3 Core dùng storage format nào cho dữ liệu?** Parquet theo dạng cột.
25. **EXPLAIN ANALYZE trong InfluxDB 3 cho biết gì?** Logical/physical plan, runtime metrics và số hàng do operator tạo ra.
26. **Flux profiler có thể đo cấp nào?** Toàn query và từng operator.
27. **Khi nào cần sort toàn cục giữa nhiều series?** Khi consumer yêu cầu thứ tự xác định trên toàn bộ kết quả, không chỉ trong từng table.
28. **Tại sao cần giữ host trong rowKey/group key?** Để không trộn các series của những host khác nhau.
29. **CTE có bảo đảm materialize không?** Không; xem query plan để biết optimizer thực thi ra sao.
30. **Thước đo quan trọng khi so sánh hai query là gì?** Cùng semantics, thời gian thực thi, rows/files scanned nếu có, intermediate/output rows, CPU và memory.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [Flux — Pivot function](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/).
- [Flux — Join data](https://docs.influxdata.com/flux/v0/join-data/).
- [Flux — Join function and deprecation](https://docs.influxdata.com/flux/v0/stdlib/universe/join/).
- [Flux — Troubleshoot join operations](https://docs.influxdata.com/flux/v0/join-data/troubleshoot-joins/).
- [InfluxDB 1.x — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
- [InfluxDB 3 Core — EXPLAIN command](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB Clustered — Optimize queries](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/optimize-queries/).
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/query-data/).

**Ghi nhớ:** pivot làm bảng rộng, join có thể nhân hàng, sort phải xử lý thứ tự và truy vấn nhiều series làm tăng fan-out. Hãy giới hạn time range/tag/field trước khi biến đổi, aggregate trước join, dùng union + pivot cho các field cùng nguồn khi phù hợp, giữ group key/khóa ghép đầy đủ và chỉ sort khi cần. Đo query bằng Flux profiler, InfluxQL EXPLAIN hoặc SQL EXPLAIN ANALYZE trên đúng thế hệ InfluxDB.
