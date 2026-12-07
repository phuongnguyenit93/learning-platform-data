# Ánh xạ database-retention policy của 1.x sang bucket của 2.x

Khi chuyển từ InfluxDB 1.x sang InfluxDB 2.x, thay đổi cần xử lý cẩn thận nhất trong mô hình lưu trữ là việc InfluxDB 2.x thay cặp **database + retention policy** bằng **bucket**. Nếu chỉ tạo bucket rồi chép dữ liệu vào mà không thiết lập ánh xạ phù hợp, các ứng dụng vẫn gửi yêu cầu theo API 1.x hoặc truy vấn InfluxQL có thể đọc nhầm nơi, không thấy dữ liệu hoặc ghi vào bucket ngoài dự kiến.

Bài này tập trung vào InfluxDB OSS 1.x và 2.x. Các lệnh minh họa sử dụng CLI `influx` của 2.x; phần migration tự động tham chiếu quy trình `influxd upgrade` được tài liệu InfluxDB OSS 2.10 mô tả. InfluxDB 3 có mô hình database và cách tương thích riêng, vì vậy không áp dụng máy móc các quy tắc DBRP của bài này cho InfluxDB 3.

## 1. Hiểu mô hình nguồn: database và retention policy trong 1.x

Trong InfluxDB 1.x, database là một vùng logic chứa các measurement. Mỗi database có thể có nhiều retention policy (RP). Retention policy xác định dữ liệu được giữ trong bao lâu và một số đặc tính lưu trữ khác. Một RP trong database được đánh dấu là mặc định.

Ví dụ, database `telemetry` có thể có ba RP:

| Database | Retention policy | DURATION | Mặc định | Ý nghĩa sử dụng |
|---|---|---:|---|---|
| `telemetry` | `autogen` | `INF` | Có | Lưu dữ liệu gốc không giới hạn thời gian |
| `telemetry` | `30d` | `30d` | Không | Giữ dữ liệu vận hành chi tiết trong 30 ngày |
| `telemetry` | `downsampled` | `365d` | Không | Giữ dữ liệu đã tổng hợp trong một năm |

Tên RP và thời hạn lưu dữ liệu là hai thông tin khác nhau. `30d` trong ví dụ vừa là tên RP do người quản trị đặt, vừa trùng với thời hạn 30 ngày; InfluxDB không yêu cầu tên RP phải biểu diễn thời hạn. Một RP tên `recent` vẫn có thể có `DURATION 30d`.

Có thể kiểm kê RP bằng InfluxQL trên máy chủ 1.x:

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
```

Kết quả `SHOW RETENTION POLICIES` cung cấp các cột quan trọng như `name`, `duration`, `shardGroupDuration`, `replicaN` và `default`. Cần lưu lại cả tên, thời hạn và cờ `default`; chỉ ghi nhớ danh sách database là chưa đủ để thiết kế bucket đích.

Khi tạo database, InfluxDB 1.x thường tự tạo RP `autogen` với thời hạn vô hạn và đặt làm mặc định. Cấu hình máy chủ có thể tắt hành vi tự tạo này, nên không được giả định mọi database đều có `autogen`. Hãy dựa vào kết quả kiểm kê thực tế.

## 2. Mô hình đích: bucket và DBRP mapping trong 2.x

Trong InfluxDB 2.x, bucket là nơi lưu time-series data. Bucket thuộc về một organization và có retention period riêng. Database và retention policy không còn là hai cấp lưu trữ vật lý tách biệt như trong 1.x.

Để các client 1.x và truy vấn InfluxQL tiếp tục sử dụng quy ước cũ, InfluxDB 2.x cung cấp **database and retention policy mapping**, thường viết tắt là **DBRP mapping**. Một mapping liên kết ba giá trị:

- Tên database theo quy ước 1.x.
- Tên retention policy theo quy ước 1.x.
- ID của bucket đích trong 2.x.

Có thể biểu diễn quan hệ như sau:

```text
InfluxDB 1.x                         InfluxDB 2.x
database = telemetry
  RP = autogen  ------------------>  bucket = telemetry/autogen
  RP = 30d      ------------------>  bucket = telemetry/30d
  RP = downsampled ------------->  bucket = telemetry/downsampled
```

Về mặt logic, **mỗi tổ hợp DBRP xác định một đích bucket**. Vì vậy, một database có ba RP cần ba mapping nếu muốn giữ nguyên ba luồng dữ liệu và chính sách lưu trữ độc lập. Tài liệu InfluxData khuyến nghị tạo bucket cho từng tổ hợp database và retention policy duy nhất khi thực hiện migration thủ công.

Một DBRP mapping không phải là bản sao của database, cũng không phải thao tác chuyển dữ liệu. Nó là thông tin định tuyến: khi yêu cầu tương thích 1.x gửi database và RP, InfluxDB 2.x tra mapping để biết cần đọc hoặc ghi bucket nào. Việc tạo bucket, đặt retention, chuyển dữ liệu và tạo mapping là các công việc có liên quan nhưng khác nhau.

### 2.1. Vai trò của RP mặc định

Trong 1.x, một database có thể có nhiều RP nhưng chỉ có một RP mặc định. Nếu truy vấn hoặc yêu cầu ghi không chỉ rõ RP, InfluxDB sử dụng RP mặc định của database đó.

Trong 2.x, mapping cần giữ được quy tắc này. Khi tạo mapping bằng CLI, dùng `--default` cho RP cần trở thành mặc định của database:

```bash
influx v1 dbrp create \
  --db telemetry \
  --rp autogen \
  --bucket-id <bucket-id-autogen> \
  --default
```

Các RP còn lại được ánh xạ mà không đặt `--default`:

```bash
influx v1 dbrp create \
  --db telemetry \
  --rp 30d \
  --bucket-id <bucket-id-30d>

influx v1 dbrp create \
  --db telemetry \
  --rp downsampled \
  --bucket-id <bucket-id-downsampled>
```

`--rp` nhận **tên retention policy**, không nhận thời hạn lưu dữ liệu. Thời hạn được cấu hình trên bucket. Đừng dùng `--rp 30d` với suy nghĩ rằng lệnh này sẽ đặt retention của bucket thành 30 ngày; nó chỉ khai báo tên RP trong mapping.

Nếu bỏ sót `--default`, các yêu cầu không nêu RP có thể không đi tới bucket mà hệ thống cũ từng sử dụng. Nếu chọn sai RP mặc định, ứng dụng vẫn có thể ghi thành công nhưng dữ liệu sẽ đi vào bucket không mong muốn. Vì vậy, cần đối chiếu cột `default` ở nguồn với mapping đích.

### 2.2. Quy ước tên bucket và virtual DBRP mapping

Trong InfluxDB OSS 2.10, khi tạo bucket, hệ thống tự tạo virtual DBRP mapping dựa trên tên bucket:

- Bucket có tên dạng `database/retention-policy`, ví dụ `telemetry/autogen`, tạo virtual mapping với phần trước dấu `/` là database và phần sau là RP. Nếu database chưa có RP mặc định, RP được phân tích từ tên bucket sẽ được đặt làm mặc định.
- Bucket không có dấu `/`, ví dụ `telemetry`, tạo virtual mapping với database là `telemetry` và RP là `autogen`; `autogen` được đặt làm mặc định.

Virtual mapping được InfluxDB tạo thay người dùng và có tính chất chỉ đọc. Nếu cần định tuyến khác với quy ước suy ra từ tên bucket, hãy tạo explicit mapping. Explicit mapping có thể ghi đè cách ánh xạ ảo.

Quy ước `database/retention-policy` giúp người vận hành nhìn tên bucket là hiểu nguồn gốc của nó. Tuy vậy, tên bucket không thay thế việc kiểm tra mapping. Khi hệ thống có nhiều organization, hãy kiểm tra bucket ID và organization đang dùng; hai bucket có thể có tên dễ nhầm trong các môi trường khác nhau.

## 3. Thiết kế bảng ánh xạ trước khi migration

Trước khi chạy lệnh, hãy lập một bảng đối chiếu từ kết quả kiểm kê 1.x. Ví dụ:

| Nguồn 1.x (DBRP) | Retention nguồn | Mặc định | Bucket đích 2.x | Retention bucket dự kiến |
|---|---:|---|---|---:|
| `telemetry / autogen` | Vô hạn | Có | `telemetry/autogen` | Vô hạn (`0`) |
| `telemetry / 30d` | 30 ngày | Không | `telemetry/30d` | 30 ngày |
| `telemetry / downsampled` | 365 ngày | Không | `telemetry/downsampled` | 365 ngày |

Bảng này là hợp đồng migration giữa nguồn và đích. Nó giúp trả lời trước các câu hỏi: mỗi RP đi đâu, retention nào cần giữ, RP nào là mặc định và bucket nào chứa dữ liệu tương ứng. Nếu có chủ đích gộp nhiều DBRP vào cùng một bucket, cần ghi rõ quyết định đó và xác nhận các luồng dữ liệu có thể dùng chung retention cũng như quyền truy cập. Mặc định an toàn, dễ kiểm chứng là giữ một bucket cho mỗi DBRP.

Khi thiết kế bucket, hãy phân biệt các thuộc tính sau:

| Thuộc tính 1.x | Vai trò | Cách xử lý khi sang 2.x |
|---|---|---|
| Database name | Không gian logic của dữ liệu | Lưu trong trường `database` của DBRP mapping |
| RP name | Định danh chính sách trong database | Lưu trong trường `retention_policy` của DBRP mapping |
| RP `DURATION` | Thời gian giữ dữ liệu | Cấu hình thành retention period của bucket |
| RP `DEFAULT` | RP được dùng khi client không chỉ rõ RP | Đặt `--default` trên mapping tương ứng |
| RP `SHARD DURATION` | Khoảng thời gian mỗi shard group bao phủ | Đánh giá và cấu hình shard group duration riêng nếu cần |
| RP `REPLICATION` | Số bản sao trong mô hình triển khai hỗ trợ replication | Không được mang sang chỉ bằng DBRP mapping; đánh giá riêng topology của hệ thống đích |

Bucket retention `0` có nghĩa là giữ dữ liệu vô hạn. CLI tạo bucket hỗ trợ thời hạn như `30d`, `365d` hoặc `0`; retention hữu hạn tối thiểu là một giờ. Nếu RP nguồn có cấu hình shard group duration riêng, hãy xem xét riêng vì bucket 2.x có cơ chế shard group duration của nó. InfluxDB 2.x có thể tự xác định thời lượng shard group dựa trên retention period; InfluxDB OSS cho phép đặt rõ bằng `--shard-group-duration` khi tạo bucket.

Retention là một quyết định vận hành quan trọng. Đặt thời hạn ngắn hơn nguồn có thể khiến dữ liệu cũ bị xóa; đặt dài hơn nguồn có thể làm tăng dung lượng lưu trữ. Trong 2.x, retention enforcement xóa shard group khi toàn bộ khoảng thời gian của shard group đã vượt quá retention period, không xóa từng point ngay đúng thời điểm hết hạn. Vì vậy, dữ liệu có thể còn truy vấn được thêm một khoảng thời gian phụ thuộc shard group duration và chu kỳ enforcement.

## 4. Cách migration thứ nhất: nâng cấp tự động bằng `influxd upgrade`

Nếu có thể dùng quy trình nâng cấp tại chỗ, InfluxDB OSS 2.x cung cấp lệnh `influxd upgrade`. Đây là lệnh của binary `influxd` 2.x; tài liệu 2.10 yêu cầu sử dụng binary 2.10 có lệnh này.

Theo tài liệu InfluxData, quy trình nâng cấp tự động thực hiện các công việc chính:

1. Đọc cấu hình 1.x và tạo cấu hình tương ứng cho 2.x.
2. Chuyển các đường dẫn metadata và storage engine sang vị trí của 2.x.
3. Ghi dữ liệu hiện có và write-ahead log (WAL) vào các bucket 2.x.
4. Tạo DBRP mapping cần thiết để truy vấn dữ liệu bằng InfluxQL.
5. Đọc metadata người dùng và chuyển các user không phải admin cùng quyền tương ứng vào kho tương thích authorization 1.x.

Luồng thực hiện khái quát:

```text
InfluxDB 1.x đang chạy
        |
        v
Dừng dịch vụ và sao lưu dữ liệu
        |
        v
Chạy binary InfluxDB 2.x: influxd upgrade
        |
        v
Thiết lập user, organization và bucket chính
        |
        v
Nâng cấp dữ liệu/WAL và tạo DBRP mappings
        |
        v
Khởi động InfluxDB 2.x, kiểm tra mapping và truy vấn
```

Trước khi nâng cấp, phải sao lưu thư mục dữ liệu 1.x và dừng instance 1.x theo hướng dẫn của nhà cung cấp. Kiểm tra phiên bản binary bằng `influxd version` để tránh vô tình chạy nhầm binary. Sau nâng cấp, lần khởi động 2.x có thể cần xây dựng lại time-series index (TSI), thời gian chờ phụ thuộc lượng dữ liệu.

Lệnh cơ bản khi cấu hình 1.x nằm ở vị trí mặc định:

```bash
influxd version
influxd upgrade
```

Nếu file cấu hình 1.x nằm ở vị trí khác, truyền đường dẫn bằng `--config-file`. Đọc log nâng cấp nếu cần điều tra kết quả. Dù công cụ tự tạo mapping, vẫn phải kiểm tra danh sách DBRP và thử truy vấn sau khi nâng cấp; việc lệnh kết thúc không chứng minh mọi dashboard hay client đã hoạt động đúng.

Một giới hạn cần ghi nhớ: database `_internal` của 1.x không được `influxd upgrade` di chuyển theo quy trình này. Nếu cần tiếp tục thu thập metrics nội bộ, hãy thiết kế scraper lấy dữ liệu từ endpoint `/metrics` của 2.x và ghi vào bucket phù hợp.

## 5. Cách migration thứ hai: tạo bucket và DBRP mapping thủ công

Migration thủ công phù hợp khi cần kiểm soát từng bucket, thay đổi cách đặt tên, điều chỉnh retention hoặc chuyển dữ liệu theo từng đợt. Trong cách này, việc tạo mapping và việc chuyển time-series data là hai bước riêng biệt.

### Bước 1: kiểm kê toàn bộ DBRP ở nguồn

Trên InfluxDB 1.x, liệt kê database và retention policy của từng database:

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
```

Lặp lại lệnh thứ hai cho từng database cần chuyển. Ghi lại tên RP, `duration`, `shardGroupDuration` và `default`. Không tự tạo một dòng `autogen` trong bảng migration nếu nguồn thực tế không có RP này.

### Bước 2: tạo bucket trong organization đích

Giả sử organization đích là `observability`. Có thể dùng tên bucket theo quy ước `database/retention-policy`:

```bash
# RP autogen có DURATION INF: bucket retention 0 nghĩa là vô hạn.
influx bucket create \
  --name telemetry/autogen \
  --org observability \
  --retention 0

# RP 30d: giữ dữ liệu 30 ngày.
influx bucket create \
  --name telemetry/30d \
  --org observability \
  --retention 30d

# RP downsampled: giữ dữ liệu 365 ngày.
influx bucket create \
  --name telemetry/downsampled \
  --org observability \
  --retention 365d
```

Các lệnh trên giả định CLI đã được cấu hình host, organization và API token, hoặc các thông tin xác thực được truyền qua tham số tương ứng. Có thể kiểm tra bucket sau khi tạo bằng:

```bash
influx bucket list
```

Nếu muốn dùng tên bucket tùy ý, ví dụ `telemetry-hot`, `telemetry-30d` và `telemetry-archive`, hãy tạo các bucket đó với retention tương ứng trong bảng thiết kế; khi đó cần explicit DBRP mapping trỏ tới bucket ID thực tế. Lấy ID từ kết quả `influx bucket list`, không dùng tên bucket thay cho ID trong lệnh tạo mapping.

### Bước 3: tạo explicit DBRP mapping

Khi dùng tên bucket `database/retention-policy` như ví dụ trên, InfluxDB 2.x có thể đã tạo virtual mapping tương ứng. Nếu virtual mapping trỏ đúng bucket và đúng RP mặc định, chỉ cần xác minh bằng `influx v1 dbrp list`; không cần tạo thêm explicit mapping. Lệnh `influx v1 dbrp create` dưới đây minh họa trường hợp cần explicit mapping, chẳng hạn khi dùng các tên bucket tùy ý `telemetry-hot`, `telemetry-30d` và `telemetry-archive`.

```bash
# RP mặc định của database telemetry.
influx v1 dbrp create \
  --db telemetry \
  --rp autogen \
  --bucket-id <bucket-id-telemetry-hot> \
  --default

# Các RP còn lại của cùng database.
influx v1 dbrp create \
  --db telemetry \
  --rp 30d \
  --bucket-id <bucket-id-telemetry-30d>

influx v1 dbrp create \
  --db telemetry \
  --rp downsampled \
  --bucket-id <bucket-id-telemetry-archive>
```

`--db` và `--rp` giữ nguyên tên logic từ 1.x. `--bucket-id` là ID bucket trong organization đích. `--default` đánh dấu RP tương ứng là mặc định cho database. Các lệnh cần được chạy với organization và API token có quyền tạo mapping và truy cập bucket.

Nếu chọn cách đặt tên bucket `database/retention-policy`, InfluxDB 2.x có thể đã tạo virtual mapping. Hãy kiểm tra bằng lệnh list trước khi tạo explicit mapping. Virtual mapping chỉ đọc; tạo explicit mapping khi cần kiểm soát rõ ràng hoặc ghi đè ánh xạ ảo. Tránh tạo lại cùng một mapping một cách không cần thiết.

### Bước 4: xác minh mapping

Liệt kê mapping của database:

```bash
influx v1 dbrp list --db telemetry
```

Đối chiếu từng dòng với bảng thiết kế. Cần xác nhận:

- Tất cả DBRP cần giữ đều xuất hiện.
- Mỗi DBRP trỏ tới đúng bucket ID.
- RP mặc định trong 1.x vẫn là mặc định trong 2.x.
- Bucket thuộc đúng organization và có retention period đã thiết kế.
- Không có mapping cũ trỏ sang bucket khác gây nhầm lẫn.

Một tổ hợp DBRP duy nhất chỉ có thể ánh xạ tới một bucket tại một thời điểm. Nếu tạo mapping cho cùng database và RP nhưng trỏ sang bucket khác, mapping hiện tại sẽ bị ghi đè. Đây là thao tác thay đổi định tuyến, không phải thao tác hợp nhất dữ liệu giữa hai bucket.

### Bước 5: chuyển dữ liệu vào bucket tương ứng

Trong migration thủ công, tạo DBRP mapping không tự chép dữ liệu. Tài liệu InfluxData hướng dẫn xuất từng tổ hợp DBRP thành line protocol bằng `influx_inspect export`, sau đó ghi file vào bucket tương ứng bằng `influx write`.

Ví dụ chuyển dữ liệu của `telemetry.autogen`:

```bash
# Chạy công cụ export thuộc bộ công cụ InfluxDB 1.x.
influx_inspect export \
  -database telemetry \
  -retention autogen \
  -out telemetry_autogen.lp \
  -lponly

# Chạy CLI InfluxDB 2.x để ghi vào bucket đích.
influx write \
  --bucket telemetry/autogen \
  --file telemetry_autogen.lp
```

Lặp lại quy trình với từng RP, thay tên RP, file đầu ra và bucket tương ứng. Xuất từng DBRP riêng giúp giảm nguy cơ ghi nhầm dữ liệu vào bucket có retention khác. Flag `-lponly` yêu cầu file export chỉ chứa line protocol, bỏ phần comment và DDL khỏi đầu ra.

Nếu dữ liệu đã được chuyển bằng một pipeline khác, vẫn cần bảo đảm bucket đích trong mapping chính là bucket chứa dữ liệu đó. Một mapping hợp lệ nhưng trỏ đến bucket rỗng sẽ khiến truy vấn tương thích trả về không có dữ liệu.

## 6. Kiểm tra hành vi sau migration

Kiểm tra cấu hình chỉ là bước đầu. Cần xác minh cả định tuyến, dữ liệu và cách client sử dụng RP mặc định.

### 6.1. Kiểm tra mapping và retention

```bash
influx v1 dbrp list --db telemetry
influx bucket list
```

So sánh ID bucket trong mapping với bucket list. Kiểm tra retention period của từng bucket so với `duration` trong kết quả `SHOW RETENTION POLICIES` ở nguồn. Với RP vô hạn, bucket phải có retention `0`; với RP 30 ngày, bucket cần retention `30d` nếu mục tiêu là giữ nguyên chính sách cũ.

### 6.2. Kiểm tra truy vấn InfluxQL tương thích 1.x

DBRP mapping được dùng bởi API tương thích 1.x, gồm các luồng đọc và ghi sử dụng database và retention policy. Với truy vấn InfluxQL, database và RP được chỉ định sẽ quyết định bucket đích. Khi không nêu RP, database sử dụng mapping của RP mặc định.

Ví dụ trong InfluxQL shell tương thích:

```sql
SELECT LAST("value")
FROM "telemetry"."autogen"."temperature"
WHERE time > now() - 1h
```

Để kiểm tra RP mặc định, dùng dạng fully-qualified có database nhưng để trống RP:

```sql
SELECT LAST("value")
FROM "telemetry".."temperature"
WHERE time > now() - 1h
```

Thử ít nhất một truy vấn trên RP mặc định và một truy vấn trên RP không mặc định. Nếu client gửi yêu cầu ghi theo API 1.x, cũng cần ghi thử vào từng DBRP và xác nhận point xuất hiện trong bucket đúng.

### 6.3. Kiểm tra truy vấn Flux trực tiếp vào bucket

Flux trong 2.x truy cập bucket trực tiếp, không cần DBRP mapping:

```flux
from(bucket: "telemetry/30d")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "temperature")
  |> last()
```

Điểm khác biệt này giúp khoanh vùng lỗi. Nếu truy vấn Flux trực tiếp có dữ liệu nhưng truy vấn InfluxQL tương thích không có dữ liệu, hãy kiểm tra DBRP mapping, RP mặc định và thông tin database/RP client gửi. Nếu cả hai đều không có dữ liệu, kiểm tra lại bước import, measurement, khoảng thời gian và bucket đích.

### 6.4. Kiểm tra theo từng luồng ứng dụng

Sau khi mapping đúng, thử nghiệm với Telegraf, dashboard và các ứng dụng đang dùng client 1.x. Kiểm tra cấu hình database, retention policy, endpoint, tài khoản và quyền đọc/ghi. DBRP mapping chỉ giải quyết định tuyến dữ liệu; nó không tự bảo đảm user, password hoặc authorization cũ có đầy đủ quyền trong 2.x.

Nên so sánh một số phép đo có ý nghĩa vận hành: số measurement, khoảng thời gian dữ liệu cũ nhất và mới nhất, số point trong một cửa sổ thời gian đại diện, cùng kết quả một vài truy vấn dashboard quan trọng. Không nên chỉ kiểm tra rằng truy vấn trả về một dòng; cần xác nhận dữ liệu đến từ đúng RP và đúng khoảng thời gian.

## 7. Những lỗi ánh xạ thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| InfluxQL trả về rỗng nhưng bucket có dữ liệu | DBRP mapping trỏ tới bucket khác hoặc sai database/RP | Chạy `influx v1 dbrp list`, đối chiếu bucket ID và truy vấn lại |
| Ghi không chỉ rõ RP vào sai bucket | Thiếu hoặc đặt sai mapping `default` | So sánh RP mặc định ở nguồn và dùng `--default` cho đúng mapping |
| Dữ liệu cũ biến mất sớm | Bucket retention ngắn hơn RP nguồn | Kiểm tra `duration` ở nguồn và cập nhật retention bucket phù hợp |
| Dữ liệu cũ còn tồn tại lâu hơn dự kiến | Bucket retention dài hơn nguồn hoặc shard group chưa hết hạn | Kiểm tra retention period, shard group duration và chu kỳ retention enforcement |
| Tạo mapping nhưng không thấy dữ liệu | Mapping không chuyển dữ liệu | Thực hiện export/import hoặc xác minh bước `influxd upgrade` đã chuyển dữ liệu |
| Tạo mapping mới làm truy vấn đổi kết quả | Cùng một DBRP được ánh xạ sang bucket mới và mapping cũ bị ghi đè | Xác nhận bucket đích trước khi cập nhật; kiểm tra lại dữ liệu và mapping |
| Không tìm thấy RP `autogen` | Nguồn đã tắt tự tạo `autogen` hoặc database dùng RP khác | Dùng kết quả `SHOW RETENTION POLICIES`, không tự suy ra tên RP |

Hai lỗi dễ bị nhầm nhất là **sai mapping** và **thiếu dữ liệu**. Mapping chỉ định nơi cần đọc/ghi; nó không sao chép hay đồng bộ point. Vì vậy, phải kiểm tra độc lập rằng bucket được tham chiếu vừa đúng retention, vừa chứa dữ liệu đã chuyển.

## 8. Quy trình thực hành có thể lặp lại

Với mỗi database nguồn, thực hiện theo thứ tự sau:

1. Chạy `SHOW RETENTION POLICIES ON "<database>"` và lưu lại tên RP, duration, shard group duration, default.
2. Chọn một bucket đích cho từng DBRP cần giữ; ghi lại bucket name, bucket ID và retention dự kiến.
3. Tạo bucket trong đúng organization; cấu hình retention trước khi nạp dữ liệu.
4. Tạo hoặc xác minh DBRP mapping; chỉ định đúng RP mặc định.
5. Chuyển dữ liệu của từng DBRP vào bucket tương ứng nếu quy trình nâng cấp chưa thực hiện việc này.
6. Liệt kê lại mapping và bucket, kiểm tra retention và thử truy vấn cả bằng InfluxQL tương thích lẫn Flux.
7. Chuyển từng ứng dụng sang endpoint và thông tin xác thực đích; theo dõi lỗi ghi, truy vấn và dashboard trước khi kết thúc migration.

Không xóa dữ liệu nguồn chỉ vì đã tạo được mapping hoặc bucket. Chỉ xem migration hoàn tất khi dữ liệu đã được kiểm chứng, các luồng đọc/ghi quan trọng hoạt động và chính sách retention ở đích đã được xác nhận.

## 9. Ghi nhớ

- Trong 1.x, một database có thể chứa nhiều RP và một RP được chọn làm mặc định.
- Trong 2.x, bucket là vùng lưu trữ; DBRP mapping nối tên database và RP cũ tới bucket mới để duy trì khả năng tương thích 1.x.
- Mapping giữ thông tin định tuyến và mặc định; nó không tự đặt retention bucket hoặc chuyển point.
- Mỗi DBRP chỉ trỏ tới một bucket tại một thời điểm. Kiểm tra trước khi thay đổi mapping vì mapping mới có thể ghi đè mapping cũ.
- `influxd upgrade` có thể tự chuyển dữ liệu/WAL và tạo DBRP mapping; migration thủ công cần tạo bucket, mapping và chuyển dữ liệu theo từng DBRP.
- Luôn kiểm tra kết quả bằng `influx v1 dbrp list`, `influx bucket list`, truy vấn InfluxQL tương thích và truy vấn Flux trực tiếp.

## Tài liệu tham khảo

- [InfluxDB OSS v1 — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — retention policy, duration và default RP.
- [InfluxDB OSS v1 — Explore your schema using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/) — `SHOW RETENTION POLICIES` và cách đọc kết quả.
- [InfluxDB OSS v2 — Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — tạo DBRP mapping, quy ước tên bucket và export/import line protocol.
- [InfluxDB OSS v2 — Automatically upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/automatic-upgrade/) — hành vi `influxd upgrade` và các lưu ý sau nâng cấp.
- [InfluxDB OSS v2 — Database and retention policy mapping](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/dbrp/) — default RP, virtual mapping và định tuyến tương thích.
- [InfluxDB OSS v2 — Manage DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/) — tạo, liệt kê, cập nhật và xóa DBRP mapping bằng CLI/API.
- [InfluxDB OSS v2 — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — truy vấn InfluxQL qua shell và API tương thích 1.x.
- [InfluxDB OSS v2 — Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) — retention period và lệnh `influx bucket create`.
- [InfluxDB OSS v2 — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — retention period, shard group duration và thời điểm dữ liệu thực sự bị xóa.
