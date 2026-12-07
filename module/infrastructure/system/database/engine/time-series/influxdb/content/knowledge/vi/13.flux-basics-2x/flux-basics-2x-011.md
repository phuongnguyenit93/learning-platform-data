# Đọc annotated CSV và xử lý nhiều bảng kết quả

> **Chương:** Flux cơ bản (2.x). **Phạm vi:** hiểu định dạng **annotated CSV** mà Flux trả về, đọc các annotation mô tả kiểu dữ liệu và group key, phân biệt một result với nhiều table, rồi tổ chức xử lý kết quả nhiều bảng trong client. Ví dụ dùng InfluxDB OSS 2.x, bucket **telemetry**, measurement **env_sensor**, tag **site**/**device_id** và field **temperature_c**.

Một truy vấn Flux không nhất thiết trả về một bảng duy nhất. Dữ liệu được chia thành các bảng theo group key; một truy vấn còn có thể phát nhiều result bằng các lời gọi **yield()**. InfluxDB 2.x thường truyền kết quả Flux qua HTTP dưới dạng **annotated CSV**: CSV thông thường được bổ sung các dòng metadata để mô tả kiểu cột, cột thuộc group key và giá trị mặc định. Muốn xử lý đúng, client phải đọc cả metadata lẫn dữ liệu, giữ ranh giới giữa các bảng và phân biệt tên result với chỉ số table.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao Flux trả về stream of tables và một truy vấn có thể tạo nhiều bảng.
2. Nhận diện cấu trúc annotated CSV: annotation rows, header, data rows và các block bảng.
3. Đọc ý nghĩa của **#datatype**, **#group** và **#default**.
4. Phân biệt cột **result** (tên kết quả) với cột **table** (định danh bảng trong response).
5. Hiểu mối quan hệ giữa **yield()**, group key và nhiều bảng trong một truy vấn.
6. Đọc các kiểu dữ liệu phổ biến và xử lý timestamp, giá trị rỗng, giá trị mặc định.
7. Viết Flux query tạo nhiều result/table có chủ đích.
8. Thiết kế parser không phụ thuộc vào thứ tự cột, không nhầm annotation với hàng dữ liệu và không mất bảng.
9. Chẩn đoán lỗi thường gặp khi client chỉ đọc bảng đầu tiên hoặc ép mọi giá trị thành chuỗi.

## 2. Vì sao Flux trả về nhiều bảng?

Flux làm việc với **stream of tables**. Mỗi bảng có các hàng cùng schema và group key. Group key là tập cột xác định những hàng nào thuộc cùng một bảng; các giá trị của cột group key không đổi trong một bảng.

Khi đọc dữ liệu từ bucket, InfluxDB thường giữ các series riêng biệt dựa trên measurement, field và tag set. Vì vậy một truy vấn có thể trả nhiều bảng dù chỉ đọc một measurement.

Ví dụ measurement **env_sensor** có ba thiết bị:

| site | device_id | field | Các mẫu |
|---|---|---|---|
| hcm | s-01 | temperature_c | 28.4, 28.7 |
| hcm | s-02 | temperature_c | 29.1, 29.3 |
| hn | s-03 | temperature_c | 27.8, 28.0 |

Nếu group key còn chứa **site**, **device_id**, **_measurement** và **_field**, mỗi tổ hợp tương ứng có thể được biểu diễn bằng một bảng riêng. Kết quả không phải một ma trận duy nhất chứa mọi thiết bị.

### 2.1 Group key quyết định ranh giới bảng

Group key không phải tên của bảng trong cơ sở dữ liệu. Nó là metadata mô tả cách các hàng được phân nhóm trong stream. Trong annotated CSV, dòng **#group** cho biết cột nào thuộc group key.

Ví dụ:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

Query trên có thể giữ các tag trong group key. Nếu có nhiều site và thiết bị, client nhận nhiều table. Muốn thay đổi cách chia bảng, Flux có thể dùng **group()**:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["site"])
```

Sau **group(columns: ["site"])**, group key chỉ còn cột **site**. Các point của cùng site được đưa vào cùng bảng, dù trước đó thuộc nhiều device series. Nếu muốn giữ phân biệt theo thiết bị, dùng **group(columns: ["site", "device_id"])**. Thay group key có thể thay đổi kết quả của hàm tổng hợp phía sau, nên chỉ gộp bảng khi ý nghĩa phân tích cho phép.

### 2.2 Một result có thể có nhiều table

Đây là phân biệt quan trọng:

- **Result** là một tập kết quả được phát ra từ biểu thức Flux; tên thường được đặt bằng **yield(name: "...")**.
- **Table** là một bảng nằm trong result, được xác định bởi group key.
- Một result có thể chứa một table hoặc nhiều table.
- Một query có thể phát nhiều result, mỗi result lại chứa một hoặc nhiều table.

Không suy ra số result từ số table. Ba thiết bị có thể tạo ba table trong cùng result **_result**; hai lời gọi **yield()** có thể tạo hai result tên khác nhau, mỗi result có nhiều table.

## 3. Annotated CSV là gì?

Annotated CSV là định dạng CSV có thêm các dòng annotation đứng trước header dữ liệu. Những annotation này giúp client biết kiểu dữ liệu của từng cột, cột nào thuộc group key và giá trị mặc định của ô trống.

Ba annotation thường gặp:

| Annotation | Nội dung | Dùng để |
|---|---|---|
| **#datatype** | Kiểu dữ liệu theo thứ tự cột | Chuyển đổi giá trị CSV sang kiểu phù hợp |
| **#group** | true/false theo thứ tự cột | Xác định các cột tạo group key |
| **#default** | Giá trị mặc định theo thứ tự cột | Điền giá trị mặc định cho ô trống khi có khai báo |

Một block annotated CSV thường có dạng:

```csv
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#group,false,false,true,true,false,false,true,true,true
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,_result,0,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
```

Đây là ví dụ minh họa một block có một hàng dữ liệu. Khi có nhiều table, các annotation/header có thể xuất hiện lại cho block tiếp theo. Client phải đọc CSV theo record và theo từng block, không giả định toàn bộ file chỉ có một header duy nhất.

### 3.1 Cột đầu tiên để trống

Trong header:

```csv
,result,table,_start,_stop,_time,_value,_field,_measurement,site
```

Ô đầu tiên để trống là vị trí dành cho nhãn annotation. Các dòng annotation dùng vị trí đầu để ghi **#datatype**, **#group** hoặc **#default**. Các hàng dữ liệu cũng có ô đầu tiên rỗng. Vì vậy không được loại bỏ cột đầu hoặc coi mọi dòng bắt đầu bằng dấu phẩy là dòng trống.

Các cột thực tế bắt đầu từ **result**. Một parser cần giữ đúng số cột và thứ tự trong header; không tự ý bỏ cột đầu tiên trước khi xác định loại record.

### 3.2 Annotation #datatype

**#datatype** mô tả kiểu của từng cột theo đúng thứ tự trong header. Ví dụ ở block trên:

| Cột | Datatype | Ý nghĩa |
|---|---|---|
| result | string | Tên result |
| table | long | Số định danh table trong response |
| _start | dateTime:RFC3339 | Bắt đầu range/window |
| _stop | dateTime:RFC3339 | Kết thúc range/window |
| _time | dateTime:RFC3339 | Timestamp của point/kết quả |
| _value | double | Giá trị đo |
| _field | string | Tên field |
| _measurement | string | Tên measurement |
| site | string | Tag site |

Các kiểu thường gặp:

- **string**: chuỗi ký tự.
- **long**: số nguyên có dấu.
- **unsignedLong**: số nguyên không dấu.
- **double**: số thực.
- **boolean**: giá trị đúng/sai.
- **dateTime:RFC3339**: timestamp ở dạng RFC3339.
- **dateTime:RFC3339Nano**: timestamp RFC3339 có độ chính xác nanosecond.
- **dateTime:number**: timestamp biểu diễn bằng số theo định dạng được chỉ rõ trong response.
- **duration**: giá trị thời lượng.
- **base64Binary**: dữ liệu nhị phân mã hóa Base64.

Danh sách kiểu cụ thể phụ thuộc schema và phiên bản Flux/API. Client nên dựa vào annotation nhận được thay vì đoán kiểu từ tên cột hoặc từ một vài hàng mẫu.

Không ép tất cả thành số hoặc chuỗi. Ví dụ giá trị **28.4** ở cột double là số thực; **28** ở cột long là số nguyên; timestamp phải được parse theo timezone/format của annotation. Nếu ép tất cả thành string, client có thể so sánh từ điển thay vì số học hoặc làm mất độ chính xác thời gian.

### 3.3 Annotation #group

**#group** có một giá trị boolean tương ứng mỗi cột:

- **true**: cột là một phần của group key.
- **false**: cột không thuộc group key.

Trong ví dụ, **_start**, **_stop**, **_field**, **_measurement** và **site** là cột group key. Trong một table, các giá trị này không thay đổi giữa các hàng. **_time** và **_value** thay đổi theo từng điểm; chúng không phải group key.

Dòng **#group** là cách client nhận biết cấu trúc bảng. Không suy ra group key chỉ từ tên tag: một phép **group()** có thể thay đổi group key trước khi dữ liệu được serialize.

### 3.4 Annotation #default

**#default** cung cấp giá trị mặc định theo từng cột. Ví dụ:

```csv
#datatype,string,long,double,string
#group,false,false,false,true
#default,_result,,,
,result,table,_value,_field
,_result,0,28.4,temperature_c
```

Trong ví dụ, cột **result** có default **_result**. Nếu ô result trong hàng dữ liệu để trống, client có thể áp dụng giá trị mặc định đó. Những cột không có default được để trống có thể biểu thị giá trị thiếu/null theo ngữ nghĩa của định dạng; không tự thay mọi ô trống bằng số 0.

Khi parse, cần giữ nguyên thông tin default cho từng cột và áp dụng theo đúng vị trí. Không lấy default của block trước dùng cho block sau nếu block sau có annotation khác.

## 4. Đọc header và data rows đúng cách

### 4.1 Header xác định schema

Header là dòng bắt đầu bằng ô trống, sau đó là các tên cột:

```csv
,result,table,_time,_value,_field,_measurement,site
```

Dùng header để ánh xạ vị trí sang tên cột. Không giả định **_time** luôn ở cột thứ tư hoặc **_value** luôn ở cột thứ năm; schema có thể thêm/bớt cột hoặc thay thứ tự.

### 4.2 Data row là một record CSV

Ví dụ:

```csv
,_result,0,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
```

Ánh xạ theo header:

| Cột | Giá trị |
|---|---|
| result | _result |
| table | 0 |
| _time | 2026-12-07T10:05:00Z |
| _value | 28.4 |
| _field | temperature_c |
| _measurement | env_sensor |
| site | hcm |

Ô đầu tiên không phải một field của point. Nó là vị trí annotation và để trống trong data row.

### 4.3 Dấu phẩy và dấu nháy trong CSV

CSV có quy tắc quoting. Một giá trị string có thể chứa dấu phẩy hoặc dấu nháy và được escape theo chuẩn CSV. Do đó:

- Không dùng **split(",")** để tách hàng.
- Dùng thư viện CSV chuẩn của ngôn ngữ lập trình.
- Giữ nguyên ô rỗng; đừng lọc bỏ các phần tử rỗng trong một hàng.
- Đọc record logic thay vì giả định một record luôn chỉ chiếm một dòng vật lý; CSV cho phép quoted field chứa newline.
- Xử lý CRLF/LF và encoding theo cách parser CSV hỗ trợ.

Một parser CSV chuẩn xử lý dấu phẩy trong quoted string, dấu nháy kép và newline trong field tốt hơn thao tác tách chuỗi thủ công.

## 5. Nhiều table trong cùng một annotated CSV

Một response có thể chứa nhiều table. Khi group key khác nhau, Flux serialize mỗi table như một block có metadata/header phù hợp. Ví dụ hai site khác nhau có thể tạo hai table cùng thuộc result **_result**:

```csv
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#group,false,false,true,true,false,false,true,true,true
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,_result,0,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
,_result,0,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,28.7,temperature_c,env_sensor,hcm
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#group,false,false,true,true,false,false,true,true,true
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,_result,1,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:05:00Z,27.8,temperature_c,env_sensor,hn
,_result,1,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,28.0,temperature_c,env_sensor,hn
```

Trong ví dụ:

- Cả hai table thuộc result **_result**.
- **table=0** và **table=1** phân biệt hai table trong response minh họa.
- Cột **site** thuộc group key, nên mỗi table giữ một giá trị site.
- Các hàng có cùng group key nằm trong cùng table.
- Mỗi block có annotation/header để mô tả schema và group key của table.

Không coi **table=0** là ID thiết bị hoặc ID ổn định giữa các lần query. Đây là định danh bảng trong response. Nếu cần định danh nghiệp vụ, hãy dùng các cột dữ liệu thực như **site**, **device_id**, measurement và timestamp.

### 5.1 Nhiều table không đồng nghĩa nhiều yield

Một lệnh Flux:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

có thể trả nhiều table do group key, dù không gọi **yield()** tường minh. Result mặc định thường mang tên **_result**.

Nếu có nhiều thiết bị, client có thể thấy nhiều table trong cùng result. Khi muốn tạo thêm một kết quả phân tích, có thể dùng một nhánh pipeline khác và **yield(name: "...")**.

## 6. Nhiều result bằng yield()

### 6.1 Đặt tên result

**yield()** phát kết quả của một nhánh và cho phép đặt tên result:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> yield(name: "temperature_samples")
```

Trong annotated CSV, tên này xuất hiện ở cột **result**. Nếu không đặt tên, kết quả mặc định thường là **_result**. Tên result giúp client phân biệt output có ý nghĩa khác nhau, ví dụ raw samples, hourly mean hoặc alerts.

### 6.2 Hai result, mỗi result có thể nhiều table

Ví dụ cùng một nguồn dữ liệu nhưng xuất hai cách phân nhóm:

```flux
base =
  from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c"
    )

base
  |> group(columns: ["site"])
  |> yield(name: "by_site")

base
  |> group(columns: ["site", "device_id"])
  |> yield(name: "by_device")
```

Kết quả có hai result:

| result | Group key sau group() | Ý nghĩa |
|---|---|---|
| by_site | site | Một table cho mỗi site |
| by_device | site, device_id | Một table cho mỗi tổ hợp site và thiết bị |

Nếu có 3 site, result **by_site** có thể có 3 table. Nếu mỗi site có 20 thiết bị, result **by_device** có thể có 60 table. Số table phụ thuộc dữ liệu và group key, không được cố định trong client.

### 6.3 Ví dụ response có nhiều result

Phần trích minh họa dưới đây thể hiện một table của result **by_site** và một table của result **by_device**. Trong response thực tế, mỗi table có thể có nhiều hàng và metadata phù hợp:

```csv
#datatype,string,long,dateTime:RFC3339,double,string,string,string
#group,false,false,false,false,false,false,true
#default,by_site,,,,,,
,result,table,_time,_value,_field,_measurement,site
,by_site,0,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
#datatype,string,long,dateTime:RFC3339,double,string,string,string,string
#group,false,false,false,false,false,false,true,true
#default,by_device,,,,,,,
,result,table,_time,_value,_field,_measurement,site,device_id
,by_device,1,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm,s-01
```

Cột **result** phân biệt nhánh **by_site** và **by_device**; cột **table** phân biệt table trong response. Ở result **by_site**, chỉ **site** thuộc group key; ở result **by_device**, cả **site** và **device_id** thuộc group key. Ví dụ này rút gọn để minh họa cấu trúc; query thực tế có thể giữ thêm các cột tag tùy group key.

## 7. Cách parse annotated CSV an toàn

### 7.1 Xử lý theo trạng thái block

Không parse cả response bằng một header cố định. Dùng một parser CSV chuẩn và theo dõi trạng thái hiện tại:

1. Đọc record CSV tiếp theo.
2. Nếu cột đầu là **#datatype**, lưu danh sách datatype cho block.
3. Nếu cột đầu là **#group**, lưu danh sách cờ group key.
4. Nếu cột đầu là **#default**, lưu danh sách giá trị mặc định.
5. Nếu record là header (ô đầu rỗng, tiếp theo là **result**, **table**), chốt block trước và bắt đầu schema mới.
6. Nếu record là data row, ánh xạ các giá trị theo header hiện tại.
7. Khi gặp block mới hoặc hết stream, chốt block hiện tại và giữ annotations tương ứng.

Các annotation phải được gắn với đúng header/table block. Nếu schema thay đổi giữa các table, parser phải cập nhật metadata trước khi ánh xạ hàng mới.

### 7.2 Pseudocode cho parser

Đây là thuật toán minh họa, không phải parser production hoàn chỉnh:

```text
annotations = {}
columns = []
current_table = none

for row in csv_reader(response_stream):
    if not row:
        continue

    if row[0] == "#datatype":
        finish(current_table)
        current_table = none
        annotations = {"datatype": row[1:]}
    elif row[0] == "#group":
        annotations["group"] = row[1:]
    elif row[0] == "#default":
        annotations["default"] = row[1:]
    elif row[0] == "" and row[1:3] == ["result", "table"]:
        columns = row[1:]
        current_table = new_table(
            columns,
            copy(annotations)
        )
    elif current_table exists and row[0] == "":
        values = row[1:]
        add_row(current_table, zip(columns, values))

finish(current_table)
```

Trong triển khai thật, cần bổ sung kiểm tra số cột, lỗi CSV, schema không khớp, default value, ép kiểu theo **#datatype**, xử lý stream kết thúc bất thường và giải phóng bộ nhớ. Không dùng một parser giả định mỗi bảng có số cột giống nhau.

### 7.3 Ánh xạ cột theo tên

Giả sử header là:

```csv
,result,table,_time,_value,_field,_measurement,site,device_id
```

Ánh xạ một hàng thành record theo tên cột, không truy cập vị trí cố định như **row[4]** cho _value trong mọi response. Khi schema có thêm cột, thứ tự có thể thay đổi; ánh xạ theo header giữ client ổn định hơn.

### 7.4 Áp dụng datatype và default

Với mỗi cột:

- Lấy datatype ở cùng vị trí trong annotation **#datatype**.
- Lấy default ở cùng vị trí trong **#default**, nếu có.
- Nếu ô trống và default không rỗng, áp dụng default theo định dạng.
- Nếu ô trống và không có default, giữ biểu diễn null/thiếu theo hợp đồng dữ liệu của client.
- Chuyển kiểu theo datatype, ví dụ long sang integer, double sang floating point, boolean sang boolean, dateTime sang datetime có timezone.
- Không chuyển cột **result** hoặc **table** thành dữ liệu sensor; đây là metadata của response.

Đặc biệt, timestamp RFC3339 cần giữ timezone. Không parse timestamp UTC rồi bỏ timezone khiến client diễn giải lại như giờ local.

## 8. Xử lý group key và nhiều bảng trong ứng dụng

### 8.1 Duyệt toàn bộ table

Client cần xử lý mọi table trong response:

```text
for result in response.results:
    for table in result.tables:
        process(result.name, table.group_key, table.rows)
```

Đây là cách tổ chức logic ở tầng ứng dụng: duyệt result trước, table sau. Tên và cấu trúc cụ thể của object phụ thuộc SDK; nếu đọc raw annotated CSV, parser phải tạo ra cấu trúc tương đương.

### 8.2 Không gộp bảng nếu chưa kiểm tra group key

Hai table có thể cùng measurement và field nhưng khác site hoặc device. Nếu ghép hàng mà bỏ group key, dashboard có thể gộp nhầm thiết bị, tạo biểu đồ không thể phân biệt nguồn. Giữ các cột tag và thông tin result/table cho tới khi bước nghiệp vụ quyết định cách tổng hợp.

Nếu mục tiêu là tính tổng toàn bộ site, hãy thực hiện **group()** có chủ đích trong Flux và hiểu rằng group key mới thay đổi ý nghĩa phép aggregate. Đừng chỉ xóa cột tag ở client để giả vờ dữ liệu đã được nhóm.

### 8.3 Không phụ thuộc table index

Cột **table** hữu ích để giữ ranh giới bảng trong một response. Nhưng index này không phải ID bền vững của series, thiết bị hoặc site. Thứ tự bảng có thể thay đổi khi dữ liệu hoặc group key thay đổi. Dùng group key và các tag nghiệp vụ làm định danh; dùng **result + table** chỉ để nhận diện block trong lần trả lời hiện tại.

### 8.4 Xử lý result rỗng

Một result có thể không có data row khi filter không tìm thấy dữ liệu. Client nên phân biệt:

- Response hợp lệ nhưng result không có table/data row.
- Có table/header nhưng không có row.
- Request lỗi HTTP hoặc lỗi Flux.
- Parser lỗi vì schema/annotation không hợp lệ.

Không tự tạo một hàng có **_value=0** để thay kết quả rỗng. Không có mẫu nhiệt độ không đồng nghĩa nhiệt độ bằng 0.

## 9. Gọi Query API và nhận annotated CSV

InfluxDB OSS 2.x Query API nhận Flux script và có thể trả annotated CSV. Ví dụ gửi query từ file:

```bash
curl --request POST "http://localhost:8086/api/v2/query?org=plant-ops" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data-binary @query.flux
```

Trong ví dụ:

- **POST /api/v2/query** là endpoint truy vấn InfluxDB 2.x.
- **Content-Type: application/vnd.flux** cho biết body là Flux script.
- **Accept: application/csv** yêu cầu kết quả CSV.
- **Authorization: Token** dùng token có quyền đọc bucket được query.
- Response chứa annotation và các block table để client parse.

Ví dụ này chỉ minh họa nơi annotated CSV xuất hiện trong luồng client. Cấu trúc annotation/table được mô tả ở các mục trên; không nên coi response là CSV phẳng có một header duy nhất.

## 10. Chọn cách xử lý: raw CSV hay SDK?

| Cách tiếp cận | Khi phù hợp | Điều cần lưu ý |
|---|---|---|
| Raw annotated CSV | Tích hợp HTTP tùy chỉnh, lưu trữ file trao đổi, debug giao thức | Phải parse annotation, header lặp, datatype, default và mọi table |
| InfluxDB client SDK | Ứng dụng dùng ngôn ngữ có SDK phù hợp | Kiểm tra SDK có giữ result/table/group key và kiểu dữ liệu cần thiết |
| CSV export cho người dùng | Tải báo cáo hoặc phân tích thủ công | Có thể cần chuyển đổi sang bảng phẳng; phải quyết định cách xử lý nhiều table |
| DataFrame/analytics layer | Phân tích bằng công cụ dữ liệu | Giữ cột result/group key hoặc thêm metadata trước khi nối bảng |

Nếu dùng SDK, đừng giả định SDK luôn trả một DataFrame duy nhất. Kiểm tra API của SDK để biết cách duyệt FluxTable, FluxRecord, result name và group key. Một số SDK cung cấp callback theo table hoặc record; client phải tiếp tục đọc tới khi stream hoàn tất.

## 11. Khi cần xuất nhiều table thành một bảng phẳng

Đôi khi downstream chỉ nhận một bảng duy nhất. Trước khi flatten, xác định các bảng có schema tương thích và các cột định danh cần giữ.

Quy trình an toàn:

1. Giữ cột **result** để phân biệt nhánh yield.
2. Giữ các cột group key hoặc chuyển chúng thành cột dữ liệu rõ ràng.
3. Kiểm tra schema từng table; không nối trực tiếp table có tập cột khác nhau mà không có quy tắc.
4. Chuẩn hóa kiểu dữ liệu theo annotation.
5. Bổ sung giá trị null/default đúng ngữ nghĩa.
6. Thêm cột nguồn như result name hoặc group label nếu bước flatten làm mất ranh giới table.
7. Chỉ sau đó mới nối các hàng và sắp xếp theo timestamp.

Ví dụ: nối các table theo site vào một DataFrame có cột **result**, **site**, **_time**, **_value**. Nếu bỏ **site**, bạn sẽ không còn biết mẫu nhiệt độ thuộc địa điểm nào. Nếu bỏ **result**, bạn có thể trộn dữ liệu raw với dữ liệu tổng hợp.

Không flatten các result có ý nghĩa khác nhau (ví dụ raw sample và hourly mean) vào cùng một cột **_value** mà không giữ nhãn result hoặc cột phân loại tương ứng.

## 12. Lỗi phổ biến khi xử lý annotated CSV

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Chỉ thấy table đầu tiên | Parser dừng sau header/data block đầu | Đọc tới hết stream và nhận diện header lặp |
| Cột bị lệch | Bỏ cột đầu rỗng hoặc split bằng dấu phẩy | Dùng CSV parser, giữ đủ trường rỗng |
| Tất cả giá trị thành string | Bỏ qua #datatype | Chuyển kiểu theo annotation |
| Timestamp lệch múi giờ | Parse RFC3339 rồi loại timezone | Giữ timezone/UTC trong datetime |
| Ô rỗng bị thành 0 | Parser mặc định mọi null thành zero | Áp dụng #default; nếu không có thì giữ null |
| Gộp nhầm hai thiết bị | Bỏ group key/tag khi flatten | Giữ tag và group key trong dữ liệu downstream |
| Nhầm số table với số result | Coi mỗi table là một yield | Nhóm theo result trước, table sau |
| Chỉ đọc một nhánh yield | Client lấy result đầu tiên | Duyệt toàn bộ result |
| Bảng sau sai schema | Dùng header cố định cho mọi block | Đọc annotation/header của từng block |
| ID table thay đổi giữa lần query | Dùng table index làm business key | Dùng tag/group key làm định danh ổn định |

## 13. Thực hành: tạo và đọc nhiều bảng

**Bối cảnh:** bucket **telemetry** có dữ liệu nhiệt độ trong 6 giờ. Cần tạo hai góc nhìn: kết quả theo site và kết quả theo thiết bị.

### Bước 1 — Tạo hai result từ một nguồn

```flux
base =
  from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c"
    )

base
  |> group(columns: ["site"])
  |> yield(name: "by_site")

base
  |> group(columns: ["site", "device_id"])
  |> yield(name: "by_device")
```

### Bước 2 — Kiểm tra annotated CSV

Khi chạy query với **Accept: application/csv**, tìm:

- Các block annotation **#datatype**, **#group**, **#default**.
- Header có các cột **result** và **table**.
- Các hàng mang result name **by_site** hoặc **by_device**.
- Cờ group key của **site** và **device_id** thay đổi giữa hai nhánh.

### Bước 3 — Đếm số table theo result

Duyệt hết response, nhóm theo **result** rồi đếm table riêng biệt. Kết quả dự kiến:

| Result | Số table dự kiến | Ý nghĩa |
|---|---|---|
| by_site | Một table cho mỗi site có dữ liệu | So sánh giữa các địa điểm |
| by_device | Một table cho mỗi cặp site/device có dữ liệu | So sánh thiết bị trong site |

Số table cụ thể phụ thuộc dữ liệu thực tế trong 6 giờ. Không đặt cứng số table là 2 chỉ vì query có hai lời gọi **yield()**.

### Bước 4 — Kiểm tra kiểu và timestamp

Với mỗi block, xác nhận:

- **_time** được parse từ **dateTime:RFC3339** và giữ timezone.
- **_value** được parse theo kiểu **double** hoặc datatype thực tế của block.
- **result** được giữ để phân biệt hai nhánh.
- **table** chỉ dùng định danh table trong response.
- **site** và **device_id** còn nguyên khi cần đối chiếu thiết bị.

### Bước 5 — Xuất báo cáo

Nếu báo cáo cần một bảng phẳng, giữ các cột **result**, **site**, **device_id**, **_time**, **_value** và chỉ nối những table có schema tương thích. Nếu báo cáo cần hai sheet riêng, xuất **by_site** và **by_device** thành hai tập kết quả để giữ ý nghĩa phân tích.

## 14. Bài tập tự kiểm tra

### Bài A — Đọc annotation

Trong annotated CSV, **#datatype** mô tả điều gì?

**Đáp án:** kiểu dữ liệu của các cột theo thứ tự header; client dùng nó để chuyển đổi giá trị đúng kiểu.

### Bài B — Group key

Nếu **#group** đánh dấu cột **site** là true, điều đó nói lên điều gì?

**Đáp án:** site là một phần group key; các hàng trong cùng table có cùng giá trị site.

### Bài C — Result và table

Một query có result **_result** và table ID 0, 1, 2. Có thể kết luận query có ba yield không?

**Đáp án:** Không. Đây có thể là một result có ba table do group key tạo ra.

### Bài D — Nhiều yield

Một query có **yield(name: "by_site")** và **yield(name: "by_device")**. Client cần làm gì?

**Đáp án:** đọc tất cả result, phân biệt theo result name, sau đó duyệt mọi table trong từng result.

### Bài E — Ô rỗng

Nếu một ô CSV rỗng, có thể tự động đổi thành 0 không?

**Đáp án:** Không. Kiểm tra **#default** của cột; nếu không có default thì giữ trạng thái null/thiếu theo hợp đồng client.

### Bài F — Parser

Vì sao không dùng **split(",")** để parse một dòng annotated CSV?

**Đáp án:** giá trị quoted có thể chứa dấu phẩy, dấu nháy hoặc newline; CSV parser chuẩn hiểu quoting và giữ đúng ranh giới trường.

### Bài G — Table index

Có nên dùng **table=0** làm ID thiết bị lưu lâu dài không?

**Đáp án:** Không. Table index chỉ nhận diện bảng trong response; dùng tag như site/device_id hoặc khóa nghiệp vụ ổn định.

## 15. Checklist triển khai client

- [ ] Dùng CSV parser chuẩn, không tách dòng bằng split dấu phẩy.
- [ ] Nhận diện annotation và header cho từng block.
- [ ] Lưu **#datatype**, **#group**, **#default** theo đúng block.
- [ ] Ánh xạ giá trị bằng tên cột, không cố định vị trí.
- [ ] Áp dụng datatype và default; giữ null đúng nghĩa.
- [ ] Parse timestamp với timezone và độ chính xác phù hợp.
- [ ] Duyệt toàn bộ result và table đến hết response stream.
- [ ] Phân biệt result name với table index.
- [ ] Giữ group key/tag khi gộp hoặc xuất dữ liệu.
- [ ] Không dùng table index làm định danh nghiệp vụ lâu dài.
- [ ] Kiểm tra schema trước khi flatten nhiều table.
- [ ] Xử lý response rỗng, lỗi HTTP, lỗi Flux và lỗi parser riêng biệt.

## 16. Kết luận

Annotated CSV mang theo dữ liệu và metadata cần thiết để diễn giải dữ liệu Flux: **#datatype** mô tả kiểu cột, **#group** mô tả group key, **#default** quy định giá trị mặc định. Cột **result** phân biệt kết quả được phát bằng **yield()**, còn **table** nhận diện bảng trong response. Một result có thể chứa nhiều table do group key; một query có thể tạo nhiều result và mỗi result lại có nhiều table. Client phải đọc từng block, dùng CSV parser chuẩn, chuyển kiểu theo annotation và giữ các tag/group key khi xử lý. Làm đúng các bước này giúp ứng dụng không bỏ sót bảng, không gộp nhầm thiết bị và không làm sai timestamp hoặc giá trị rỗng.

### Tài liệu chính thức

- [InfluxDB OSS 2.x — Annotated CSV](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/).
- [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/).
- [InfluxDB OSS 2.x — Query API](https://docs.influxdata.com/influxdb/v2/api/query-data/).
- [Flux — Group keys](https://docs.influxdata.com/flux/v0/get-started/data-model/).
- [Flux — yield()](https://docs.influxdata.com/flux/v0/stdlib/universe/yield/).
- [Flux — group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/).
