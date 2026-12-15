# Phân biệt họ cột rộng với cách lưu trữ dạng cột phục vụ phân tích

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **cơ sở dữ liệu họ cột rộng** (*wide-column database/column-family store*) và **lưu trữ dạng cột** (*columnar storage*) là hai khái niệm thuộc hai góc nhìn khác nhau.
2. Mô tả cách tổ chức khóa hàng, họ cột, phân vùng và truy cập dữ liệu của các hệ như Bigtable, HBase, Cassandra.
3. Mô tả cách một hệ thống phân tích lưu các giá trị cùng cột thành từng khối và vì sao cách đó giúp các phép quét, lọc, tổng hợp trên dữ liệu lớn.
4. Lựa chọn thiết kế phù hợp cho hai tình huống: **đọc/ghi theo khóa ở quy mô lớn** và **phân tích hàng triệu bản ghi trên một số cột**.
5. Tránh những suy luận sai như “cùng có chữ *column* nên hai mô hình giống nhau”, hoặc “mọi hệ họ cột rộng đều tối ưu cho truy vấn OLAP”.

## 1. Nguồn gốc nhầm lẫn: cùng có từ “cột”

Trong cơ sở dữ liệu, từ **cột** có thể nói đến *cấu trúc logic của dữ liệu* hoặc *cách dữ liệu được bố trí vật lý để đọc từ đĩa/bộ nhớ*.

- **Họ cột rộng (wide-column / column-family)** là cách **mô hình hóa và định địa chỉ dữ liệu**. Một bản ghi được xác định bởi khóa hàng hoặc khóa phân vùng; bên trong có thể có nhiều cột, nhóm cột và ô dữ liệu. Cách lưu trữ và truy vấn thường xoay quanh khóa, phân vùng và những nhóm dữ liệu liên quan.
- **Lưu trữ dạng cột (columnar storage)** là cách **bố trí các giá trị của cùng một cột gần nhau** theo các khối dữ liệu để chỉ đọc những trường cần dùng. Nó thường được sử dụng trong hệ thống phân tích (OLAP) và các định dạng tệp phân tích.

Hai khái niệm **không phải hai tên gọi cho cùng một kỹ thuật**: một bên chủ yếu mô tả *mô hình và giao diện truy cập*, bên kia mô tả *bố cục lưu trữ và chiến lược thực thi truy vấn*. Một sản phẩm có thể kết hợp nhiều kỹ thuật; tên nhóm sản phẩm không xác định toàn bộ cách cài đặt vật lý của nó.

### Ba câu hỏi giúp phân biệt

| Câu hỏi | Họ cột rộng | Lưu trữ dạng cột cho phân tích |
| --- | --- | --- |
| Đơn vị truy cập chính là gì? | Khóa hàng/khóa phân vùng; đôi khi thêm khóa sắp xếp bên trong phân vùng. | Tập giá trị của những cột được chọn trên nhiều hàng hoặc khối hàng. |
| Tổ chức dữ liệu được thiết kế để làm gì? | Ghi lớn, phân tán, tra cứu/phạm vi theo khóa có độ trễ thấp và mở rộng qua nhiều máy. | Quét, lọc, tổng hợp, nén tốt những cột cần dùng trên tập dữ liệu lớn. |
| “Cột” đóng vai trò gì? | Một phần của mô hình dữ liệu và nhóm lưu trữ/truy cập. | Một chiều vật lý được gom thành *column chunk/segment* để đọc hiệu quả. |

## 2. Họ cột rộng là mô hình dữ liệu như thế nào?

Nhóm này bao gồm những hệ thống có thiết kế riêng như **Google Bigtable**, **Apache HBase** và **Apache Cassandra**. Chúng không có giao diện hay bảo đảm giống hệt nhau, nhưng đều nhấn mạnh việc tổ chức dữ liệu theo khóa/phân vùng và khai thác một tập dữ liệu rất lớn trên hệ thống phân tán.

### 2.1. Ý tưởng khóa hàng và họ cột

Ở mô hình kiểu Bigtable/HBase, một ô dữ liệu có thể được nhận diện về mặt khái niệm qua:

```text
(row_key, column_family:column_qualifier, timestamp) -> value
```

Trong đó:

- **`row_key`**: định danh hàng; thường quyết định thứ tự và vị trí truy xuất chính.
- **`column_family`**: nhóm các cột có liên quan; thường là đơn vị cấu hình và tổ chức lưu trữ.
- **`column_qualifier`**: tên cột bên trong họ cột; có thể linh hoạt giữa các hàng.
- **`timestamp`**: biểu thị phiên bản giá trị trong các hệ thống hỗ trợ nhiều phiên bản ô, không nhất thiết là thời gian của sự kiện nghiệp vụ.
- **`value`**: nội dung ô.

Ví dụ mang tính khái niệm, không phải cú pháp lệnh của một sản phẩm cụ thể:

```text
row_key = "device-101#2026-12-15T08:40:00Z"
  measures:temperature_c  -> 31.5
  measures:humidity_pct   -> 72.0
  meta:site                -> "HCM-01"

row_key = "device-102#2026-12-15T08:40:00Z"
  measures:temperature_c  -> 29.2
  meta:site                -> "HCM-02"
  # Hàng này không có ô humidity_pct
```

Các hàng có thể chứa tập ô khác nhau; cột chưa tồn tại trong một hàng không nhất thiết phải có một ô `NULL` được ghi vật lý. **Tính thưa (sparse)** và họ cột là đặc điểm hữu ích trong một số mô hình thuộc nhóm này.

Tuy nhiên, **không nên áp nguyên xi sơ đồ ô Bigtable cho Cassandra**: Cassandra dùng mô hình bảng với khóa phân vùng và cột phân cụm theo CQL; các cột dữ liệu trong bảng thường được định nghĩa trong schema. Từ “column family” có lịch sử sử dụng ở Cassandra, nhưng cách làm việc hiện đại được trình bày qua bảng và khóa chính.

### 2.2. Khóa phân vùng, sắp xếp và mẫu truy vấn ở Cassandra

Ví dụ: ứng dụng IoT phải ghi liên tục nhiệt độ và độ ẩm từ nhiều thiết bị, đồng thời thường xem lịch sử của **một thiết bị trong một ngày**.

```sql
-- CQL của Apache Cassandra (không phải SQL chuẩn)
CREATE TABLE sensor_readings_by_device_day (
    device_id text,
    day date,
    measured_at timestamp,
    temperature_c double,
    humidity_pct double,
    PRIMARY KEY ((device_id, day), measured_at)
) WITH CLUSTERING ORDER BY (measured_at DESC);
```

Trong CQL này:

- `(device_id, day)` là **khóa phân vùng tổng hợp**: cùng thiết bị và ngày được nhóm logic trong một phân vùng.
- `measured_at` là **cột phân cụm** (*clustering column*): các hàng trong phân vùng được sắp xếp theo thời gian giảm dần.
- `temperature_c` và `humidity_pct` là các cột dữ liệu được đọc cùng bản ghi đo; chúng **không biến bảng này thành một bảng phân tích dạng cột**.
- Thiết kế phân vùng theo ngày giúp giới hạn lượng dữ liệu trên một phân vùng, nhưng kích thước hợp lý vẫn phải được xác định từ tần suất ghi thực tế; thiết bị ghi quá dày có thể cần chia nhỏ thành nhiều khoảng thời gian.

Truy vấn phù hợp với khóa:

```sql
-- CQL: lấy các số đo của một thiết bị trong một khoảng thời gian thuộc ngày
SELECT measured_at, temperature_c, humidity_pct
FROM sensor_readings_by_device_day
WHERE device_id = 'device-101'
  AND day = '2026-12-15'
  AND measured_at >= '2026-12-15T08:00:00Z'
  AND measured_at <  '2026-12-15T09:00:00Z';
```

Vì truy vấn cung cấp đủ khóa phân vùng và điều kiện trên cột phân cụm, hệ thống có thể xác định phần dữ liệu cần truy cập khá trực tiếp.

Ngược lại, bài toán “tính nhiệt độ trung bình **của tất cả thiết bị theo từng địa điểm trên toàn bộ tháng**” không phù hợp với bảng này như một truy vấn phân tích tùy ý. Cassandra không được thiết kế để tự động xử lý đầy đủ các phép JOIN, GROUP BY và quét đa phân vùng linh hoạt như một công cụ OLAP tổng quát. Thường cần **bảng dựng theo truy vấn**, luồng tính toán riêng, hoặc chuyển dữ liệu sang nền tảng phân tích.

> **Lưu ý:** Nếu một thiết bị có thể gửi nhiều số đo trùng đúng thời điểm, khóa chính trong ví dụ phải được mở rộng (ví dụ thêm `event_id` hoặc một trường phân biệt); nếu không, các lần ghi cùng khóa logic có thể ghi đè dữ liệu.

### 2.3. “Họ cột” không đồng nghĩa “toàn bộ giá trị cùng cột nằm liền nhau”

Một hệ họ cột rộng thường ưu tiên việc xác định **hàng hoặc phân vùng** và lấy các ô thuộc hàng/phân vùng đó. Một số hệ, như Bigtable và HBase, còn nhóm dữ liệu theo *column family* để phục vụ cấu hình và vị trí lưu trữ. Tuy nhiên, việc tổ chức theo **họ** hoặc **khóa** khác với việc tách toàn bộ trường `temperature_c` thành một dòng giá trị liên tục để tổng hợp hàng triệu sự kiện.

Vì vậy, tên gọi “wide-column” **không tự bảo đảm** các ưu điểm của bộ quét cột OLAP như đọc chọn cột trên khối hàng lớn, nén vectơ đồng nhất, hay thực thi tổng hợp theo lô. Chi tiết vật lý vẫn cần tra cứu theo từng sản phẩm và phiên bản.

## 3. Lưu trữ dạng cột cho phân tích hoạt động ra sao?

Giả sử bảng sự kiện có những dòng sau:

| event_id | site | temperature_c | humidity_pct |
| --- | --- | ---: | ---: |
| e01 | HCM-01 | 31.5 | 72.0 |
| e02 | HCM-02 | 29.2 | 78.0 |
| e03 | HCM-01 | 32.1 | 70.0 |

Trong cách bố trí **theo hàng** (*row-oriented*), thông tin thuộc cùng hàng được đặt gần nhau về mặt logic/vật lý. Trong cách bố trí **theo cột** (*column-oriented/columnar*), dữ liệu được chia thành các khối mà mỗi khối chứa giá trị của một cột trên một tập hàng:

```text
Minh họa đơn giản (không mô tả chính xác định dạng byte trên đĩa)

Theo hàng:
  [e01 | HCM-01 | 31.5 | 72.0]
  [e02 | HCM-02 | 29.2 | 78.0]
  [e03 | HCM-01 | 32.1 | 70.0]

Theo cột trong cùng một nhóm hàng:
  event_id       -> [e01, e02, e03]
  site           -> [HCM-01, HCM-02, HCM-01]
  temperature_c  -> [31.5, 29.2, 32.1]
  humidity_pct   -> [72.0, 78.0, 70.0]
```

Khi tính `AVG(temperature_c)` trên nhiều hàng, bộ máy có thể chỉ đọc các khối thuộc `temperature_c` (và cột liên quan đến bộ lọc), thay vì lấy toàn bộ các trường của mỗi bản ghi.

Trên thực tế, định dạng như **Apache Parquet** thường chia dữ liệu thành **row group**, rồi chia từng row group thành **column chunk**, tiếp đến thành các trang (*page*). Không phải toàn bộ giá trị của một cột trong cả tập dữ liệu luôn nằm trong một vùng liên tục duy nhất. Cần có thông tin về vị trí hàng để ghép các cột lại khi truy vấn yêu cầu.

### 3.1. Vì sao cách lưu này phù hợp OLAP?

**OLAP (Online Analytical Processing)** bao gồm những truy vấn quét, lọc, tổng hợp, nhóm và tính toán trên lượng lớn bản ghi; ví dụ doanh thu theo tháng, tỉ lệ lỗi theo vùng hoặc nhiệt độ trung bình theo trạm.

Lưu trữ dạng cột mang lại các lợi ích thường gặp:

1. **Column pruning — chỉ đọc cột cần dùng.** Truy vấn yêu cầu 3 trong số 40 trường có thể tránh đọc 37 trường còn lại ở các khối được thiết kế phù hợp.
2. **Nén dữ liệu tốt.** Các giá trị cùng kiểu và cùng ý nghĩa đặt gần nhau thường có đặc điểm lặp hoặc biến thiên nhỏ; kỹ thuật từ điển, mã hóa độ chênh, run-length, bit packing... có thể phát huy tác dụng.
3. **Xử lý theo lô/vectơ.** Một số công cụ xử lý nhiều giá trị cùng cột trong một lượt, giảm chi phí xử lý từng hàng; khả năng này phụ thuộc bộ máy thực thi, không chỉ định dạng file.
4. **Loại trừ khối dữ liệu.** Thống kê giá trị nhỏ nhất/lớn nhất, phân vùng, chỉ mục bỏ qua dữ liệu (*data skipping*) hoặc metadata phù hợp có thể giúp tránh đọc những khối không thỏa bộ lọc.
5. **Tối ưu cho tổng hợp.** Các phép `SUM`, `AVG`, `COUNT` và `GROUP BY` có thể vận hành hiệu quả trên luồng giá trị đã chọn, tùy chiến lược thực thi của hệ.

Ví dụ truy vấn phân tích:

```sql
-- SQL phân tích mang tính minh họa
SELECT site,
       DATE(event_time) AS ngay,
       AVG(temperature_c) AS nhiet_do_trung_binh,
       COUNT(*) AS so_ban_ghi
FROM sensor_events
WHERE event_time >= TIMESTAMP '2026-12-01 00:00:00'
  AND event_time <  TIMESTAMP '2027-01-01 00:00:00'
GROUP BY site, DATE(event_time)
ORDER BY ngay, site;
```

Truy vấn đọc dữ liệu trên **nhiều thiết bị** nhưng chỉ cần các trường `site`, `event_time` và `temperature_c`. Đây là kiểu tải công việc mà engine lưu trữ và thực thi phân tích dạng cột thường được tối ưu.

### 3.2. Cơ sở dữ liệu dạng cột và định dạng file dạng cột

Hai ví dụ dễ bị gọi chung là “columnar” nhưng giữ vai trò khác nhau:

| Loại | Ví dụ | Vai trò |
| --- | --- | --- |
| **Định dạng lưu trữ cột** | Apache Parquet, ORC | Quy định cách biểu diễn dữ liệu trong file, metadata, khối cột và cơ chế nén; **không tự là một DBMS**. |
| **Công cụ/DBMS phân tích sử dụng kỹ thuật cột** | ClickHouse, DuckDB, Vertica và nhiều nền tảng kho dữ liệu | Cung cấp thực thi truy vấn SQL, tối ưu hóa, quản lý dữ liệu và các khả năng vận hành với chi tiết khác nhau. |

Một file Parquet có thể được đọc bởi DuckDB, Spark hoặc công cụ khác; chính **công cụ thực thi** chịu trách nhiệm lập kế hoạch quét cột, lọc, nhóm và kết hợp kết quả. Nền tảng OLAP có thể dùng định dạng cột nội bộ khác Parquet và kết hợp thêm chỉ mục, cache hoặc dạng lưu phụ trợ.

### 3.3. Vì sao columnar không tối ưu cho mọi thao tác?

Đọc **một bản ghi đầy đủ** trên rất nhiều trường có thể đòi hỏi truy xuất các khối cột khác nhau và tái dựng hàng. Cập nhật thường xuyên một vài ô riêng lẻ có thể làm phát sinh chi phí quản lý phiên bản, ghi delta, hợp nhất hoặc tái cấu trúc khối tùy engine.

Vì vậy, nhiều hệ phân tích chấp nhận **ghi thêm theo lô hoặc luồng**, sau đó tổ chức lại dữ liệu trong nền để hỗ trợ quét hiệu quả. Tuy nhiên, không nên kết luận “columnar không cập nhật được”: khả năng INSERT, UPDATE, DELETE và giao dịch khác nhau theo sản phẩm và cấu hình.

## 4. So sánh trực diện

| Tiêu chí | Hệ quản trị họ cột rộng | Hệ thống lưu trữ cột phục vụ phân tích |
| --- | --- | --- |
| **Bản chất khái niệm** | Họ mô hình dữ liệu/cách tổ chức và truy cập theo khóa/phân vùng. | Cách bố trí vật lý; thường kết hợp engine truy vấn OLAP. |
| **Đơn vị truy cập thường được tối ưu** | Hàng, ô hoặc dải bản ghi thuộc một khóa/phân vùng. | Các cột được chọn trong nhiều hàng/khối. |
| **Thiết kế khóa** | Khóa hàng/khóa phân vùng và thứ tự trong phân vùng rất quan trọng. | Có thể dùng phân vùng, khóa sắp xếp, metadata hoặc chỉ mục để giảm dữ liệu quét. |
| **Khối dữ liệu điển hình** | Nhóm ô/hàng theo khóa và họ cột, hoặc các bản ghi sắp xếp trong phân vùng. | Column chunk/segment chứa giá trị cùng cột trong một tập hàng. |
| **Tải thường phù hợp** | Ghi sự kiện số lượng lớn; đọc lịch sử theo thiết bị/khóa; tra cứu phân tán. | Báo cáo, BI, phân tích nhiều chiều và tổng hợp trên tập dữ liệu lớn. |
| **Truy vấn tự do toàn tập** | Thường phải thiết kế bảng hoặc chỉ mục theo mẫu truy vấn; có hạn chế tùy hệ. | Thường hỗ trợ SQL, lọc, JOIN, GROUP BY rộng rãi hơn; hiệu năng vẫn tùy thiết kế. |
| **Cập nhật từng hàng** | Thường là thao tác quan trọng, hỗ trợ theo cơ chế của sản phẩm. | Được hỗ trợ ở những mức khác nhau; có thể tốn chi phí hơn ghi theo lô. |
| **Nén và quét chọn cột** | Có thể có nén/đọc theo nhóm; không mặc định là engine quét cột OLAP. | Thường là mục tiêu cốt lõi của bố cục dữ liệu và bộ máy thực thi. |
| **Nhất quán, giao dịch** | Phụ thuộc sản phẩm, ví dụ mô hình Cassandra khác HBase. | Cũng phụ thuộc sản phẩm; columnar **không tự quyết định ACID**. |
| **Ví dụ** | Bigtable, HBase, Cassandra. | Parquet/ORC (file); ClickHouse, DuckDB, Vertica (engine/DBMS). |

**Chú ý về tính trực giao:** Một hệ họ cột rộng có thể nén theo nhóm giá trị, và một engine phân tích dạng cột có thể cung cấp khóa sắp xếp, phân vùng hoặc tra cứu điểm. Sự khác nhau được nhận diện qua **mô hình dữ liệu, kế hoạch truy cập chủ đạo và cách tổ chức giá trị để phục vụ truy vấn**, không chỉ nhìn vào tên gọi hay một tính năng riêng lẻ.

## 5. Tình huống xuyên suốt: dữ liệu cảm biến

Một công ty có 50.000 thiết bị gửi dữ liệu nhiều lần mỗi phút. Đội kỹ thuật cần đáp ứng hai nhu cầu:

**Nhu cầu A: Ứng dụng giám sát tại chỗ.** Khi nhân viên mở trang thiết bị `device-101`, hệ thống phải tải 100 bản ghi mới nhất trong ngày, với độ trễ thấp; dòng dữ liệu vẫn liên tục được bổ sung.

**Nhu cầu B: Báo cáo vận hành.** Mỗi sáng, quản lý muốn xem nhiệt độ trung bình, phân vị, số lần vượt ngưỡng theo **địa điểm, ngày và nhóm thiết bị** trên toàn bộ tháng trước.

Hai kiểu truy vấn được minh họa:

```mermaid
flowchart TD
    E["Luồng sự kiện từ thiết bị"] --> W["Kho phục vụ truy cập theo khóa<br/>Cassandra / Bigtable / HBase"]
    E --> P["Tiến trình nạp và tổ chức dữ liệu"]
    P --> C["Kho phân tích dạng cột<br/>OLAP engine hoặc file Parquet"]
    A["Ứng dụng: lịch sử một thiết bị"] --> W
    B["BI: tổng hợp mọi thiết bị"] --> C
```

Đây là **một thiết kế khả thi**, không phải yêu cầu bắt buộc phải có hai hệ. Nếu quy mô và chức năng phù hợp, một sản phẩm có thể đáp ứng nhiều nhóm truy vấn; quyết định phụ thuộc độ trễ, khối lượng dữ liệu, tính tươi mới, chi phí và khả năng vận hành.

### 5.1. Truy vấn A: bắt đầu từ khóa, tìm một phạm vi hẹp

Với bảng Cassandra đã định nghĩa ở mục 2:

```sql
-- CQL
SELECT measured_at, temperature_c, humidity_pct
FROM sensor_readings_by_device_day
WHERE device_id = 'device-101'
  AND day = '2026-12-15'
LIMIT 100;
```

Khóa phân vùng giúp xác định phần dữ liệu của thiết bị/ngày; thứ tự `measured_at DESC` giúp đọc các thời điểm mới nhất trong phân vùng. Điều này minh họa cách **thiết kế theo mẫu truy vấn**. Nếu cần “100 bản ghi mới nhất bất kể ngày”, ứng dụng phải xét nhiều phân vùng hoặc duy trì mô hình dữ liệu riêng.

### 5.2. Truy vấn B: quét ít cột trên phạm vi rất lớn

Trong một kho phân tích, bảng có thể bao gồm các trường:

```text
sensor_events(
  device_id, site, device_group, event_time,
  temperature_c, humidity_pct, battery_level,
  firmware_version, signal_strength, error_code, ...
)
```

Để tính số bản ghi và nhiệt độ trung bình theo địa điểm/ngày, công cụ chỉ cần đọc những cột phục vụ **lọc, nhóm và tổng hợp**, chẳng hạn `site`, `event_time`, `temperature_c`. Các cột `battery_level`, `firmware_version`, `error_code` có thể được bỏ qua trong quá trình quét nếu không có điều kiện khác đòi hỏi đọc chúng.

Một engine phân tích sẽ dựa vào metadata/partition để giảm phạm vi đọc, lấy các khối cột còn lại, lọc và tính tổng hợp. Hệ quả chính là **giảm dữ liệu cần đọc** khi truy vấn sử dụng một phần nhỏ số cột trên rất nhiều hàng; độ nhanh cụ thể vẫn phụ thuộc độ chọn lọc, nén, sắp xếp, bộ nhớ và số lượng hàng.

### 5.3. Vậy chọn loại nào?

| Yêu cầu chính | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Tra cứu và ghi theo `device_id`, thời gian; nhiều node; tải liên tục | Hệ họ cột rộng có thiết kế phân vùng phù hợp. | Truy cập sát theo khóa, mở rộng ghi/phân phối dữ liệu. |
| Tổng hợp dữ liệu mọi thiết bị theo vùng, giờ, tháng; nhiều dashboard | Kho dữ liệu và engine phân tích dạng cột. | Đọc cột chọn lọc, nén, quét/tổng hợp trên tập hàng lớn. |
| Ứng dụng vừa phục vụ thời gian thực vừa báo cáo định kỳ | Xem xét kiến trúc kết hợp hoặc một engine đáp ứng cả hai. | Tối ưu cho hai mẫu truy vấn khác nhau với đánh đổi vận hành và đồng bộ. |

Trong phương án kết hợp, cần có quy trình nạp dữ liệu, kiểm soát sự kiện trùng, phát hiện dữ liệu tới muộn, theo dõi độ trễ nạp và xác định báo cáo được phép chậm bao lâu. Hai hệ thống lưu trữ có thể tốn thêm chi phí và công sức quản trị.

## 6. Cách nhận biết khi gặp một sản phẩm lạ

Đừng chỉ đọc nhãn “NoSQL”, “column”, “column-family” hoặc “warehouse”. Hãy kiểm tra lần lượt:

1. **Khóa truy cập chính:** Truy vấn tốt nhất bắt đầu bằng row key/partition key, hay quét nhiều hàng và chọn một số cột?
2. **Bố cục dữ liệu:** Tài liệu mô tả hàng/ô theo khóa, SSTable/phân vùng, hay column chunk/segment, row group, vectorized scan?
3. **Kiểu truy vấn hỗ trợ:** Có phù hợp với JOIN, GROUP BY và quét toàn tập không? Có cần tạo bảng theo từng truy vấn hoặc hệ xử lý phụ trợ không?
4. **Cách ghi và cập nhật:** Tần suất ghi, cập nhật điểm, nạp theo lô, hợp nhất dữ liệu và mức độ tươi mới đáp ứng tải thực tế thế nào?
5. **Bảo đảm vận hành:** Nhất quán, giao dịch, phân quyền, backup, phục hồi và chi phí mở rộng cụ thể ra sao?

Một ví dụ đặc biệt đáng nhớ: **Bigtable có column family**, **Parquet có column chunk**, còn **ClickHouse có engine xử lý cột**. Chúng cùng dùng chữ “cột” nhưng ở **những tầng trừu tượng khác nhau**. Việc lựa chọn đúng bắt đầu từ mẫu truy vấn và yêu cầu hệ thống, sau đó mới kiểm chứng công nghệ cụ thể.

## 7. Các ngộ nhận thường gặp

**Ngộ nhận 1: “Wide-column nghĩa là mọi dữ liệu của cùng cột được lưu nối tiếp như Parquet.”**  
Sai. Mô hình wide-column xác định cách đặt khóa, nhóm ô và truy cập dữ liệu; điều này không tương đương một định dạng lưu trữ phân tích tách cột thành các khối trên nhiều hàng.

**Ngộ nhận 2: “Cassandra có bảng/cột nên có thể dùng như kho dữ liệu SQL phân tích thông thường.”**  
Không suy ra được. Các truy vấn phân tán theo khóa là điểm mạnh của Cassandra; các phép tổng hợp tự do trên toàn bộ dữ liệu thường cần thiết kế bảng riêng hoặc công cụ phân tích.

**Ngộ nhận 3: “Cứ dùng lưu trữ cột là mọi truy vấn đều nhanh.”**  
Sai. Columnar thường có lợi khi quét nhiều hàng nhưng chỉ dùng một phần số cột. Tra cứu một bản ghi gồm tất cả các trường, cập nhật điểm liên tục hoặc truy vấn không chọn lọc có thể có đánh đổi khác.

**Ngộ nhận 4: “Parquet là DBMS và tự thực hiện được SQL.”**  
Sai. Parquet là định dạng file; cần engine hoặc thư viện hỗ trợ để đọc và thực hiện truy vấn.

**Ngộ nhận 5: “Họ cột rộng quyết định nhất quán yếu; columnar quyết định giao dịch mạnh.”**  
Sai. Mức nhất quán, giao dịch và phục hồi là những bảo đảm của **DBMS và cấu hình triển khai**, không phải đặc tính suy ra trực tiếp từ chữ “cột”.

## 8. Tự kiểm tra nhanh

**Câu 1.** Một ứng dụng cần lấy 50 sự kiện gần nhất của một thiết bị theo khóa thiết bị và ngày. Điều gì quan trọng nhất khi thiết kế bảng Cassandra?

*Gợi ý trả lời:* Chọn khóa phân vùng theo mẫu truy vấn và cột phân cụm theo thời gian; tránh để phân vùng quá lớn hoặc tập trung ghi vào một điểm nóng.

**Câu 2.** Một truy vấn tổng hợp 300 triệu sự kiện chỉ cần 3 trong 35 trường. Vì sao lưu trữ dạng cột có thể hữu ích?

*Gợi ý trả lời:* Có thể tránh đọc phần lớn các trường không sử dụng, tăng hiệu quả nén và xử lý hàng loạt; vẫn cần kiểm tra cách lọc, khối dữ liệu, metadata và bộ máy thực thi.

**Câu 3.** Một file Parquet có phải hệ quản trị cơ sở dữ liệu họ cột rộng không?

*Gợi ý trả lời:* Không. Parquet là định dạng lưu trữ cột phục vụ phân tích; không tự cung cấp toàn bộ vai trò của DBMS hay mô hình khóa/họ cột kiểu Bigtable.

**Câu 4.** Một công ty đã có Cassandra phục vụ truy vấn thời gian thực, nhưng muốn bổ sung dashboard GROUP BY theo nhiều chiều. Có buộc phải thay Cassandra không?

*Gợi ý trả lời:* Không nhất thiết. Có thể duy trì Cassandra cho truy cập theo khóa và đưa dữ liệu sang hệ phân tích hoặc sử dụng công cụ bổ trợ; cân nhắc chi phí, độ trễ đồng bộ và tính đúng đắn dữ liệu.

## Tổng kết

**Hệ họ cột rộng** tập trung vào **mô hình khóa, phân vùng, nhóm cột/ô và truy cập theo khóa ở quy mô lớn**. **Lưu trữ dạng cột phục vụ phân tích** tập trung vào **đặt giá trị cùng cột thành các khối để đọc ít dữ liệu hơn, nén và tổng hợp hiệu quả trên nhiều hàng**.

Khi đánh giá cơ sở dữ liệu quan hệ và phi quan hệ trong module `DATABASE_FUNDAMENTALS`, hãy tách ba câu hỏi: **dữ liệu được mô hình hóa thế nào, được lưu vật lý ra sao, và các truy vấn thực tế cần đọc/ghi theo cách nào?** Chính sự phân biệt này giúp chọn hệ quản trị, thiết kế khóa, chỉ mục, truy vấn và vận hành kho dữ liệu phù hợp với tải công việc.
