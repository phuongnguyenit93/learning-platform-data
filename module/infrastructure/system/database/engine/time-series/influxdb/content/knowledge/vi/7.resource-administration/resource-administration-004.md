# Cấu hình thời hạn lưu dữ liệu theo khả năng của từng sản phẩm

> **Chương:** Quản trị tài nguyên. **Phạm vi:** quản trị dữ liệu chuỗi thời gian trên InfluxDB cho metrics, cảm biến và sự kiện. Bài tập trung vào **retention**: dữ liệu được phép truy vấn trong bao lâu, khi nào hết hạn và cách cấu hình theo **đúng thế hệ/sản phẩm**. Ví dụ dành cho InfluxDB OSS **1.x**, **2.x**, **3 Core**, **3 Enterprise** và một số dịch vụ Cloud; mỗi nhóm có CLI/API, kiểu tài nguyên và giới hạn khác nhau.

Một nhóm vận hành cần giữ metrics CPU chi tiết 7 ngày, thống kê 5 phút trong 180 ngày và sự kiện phục vụ kiểm toán 1 năm. Cài một retention duy nhất cho mọi dữ liệu thường làm một trong hai việc: **xóa dữ liệu quá sớm** khiến không thể điều tra, hoặc **giữ quá nhiều** khiến dung lượng/chi phí tăng. Trước khi gõ lệnh cấu hình, cần biết **mình đang sử dụng sản phẩm InfluxDB nào** và retention áp dụng ở cấp **retention policy, bucket, database hay table**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích retention là gì và phân biệt **thời hạn có thể truy vấn** với **thời điểm xóa vật lý khỏi lưu trữ**.
2. Chỉ rõ retention được cấu hình tại **retention policy (1.x)**, **bucket (OSS 2.x/Cloud TSM/Cloud Serverless)**, **database (3 Core/Cloud Dedicated/Clustered)** hoặc **database và table (3 Enterprise)**.
3. Nhận biết bẫy quan trọng: **`0`/`0d` không có cùng ý nghĩa giữa các sản phẩm**; chọn đúng cách giữ vô hạn.
4. Thực hành tạo/xem/đổi retention qua **InfluxQL của 1.x**, **`influx` CLI 2.x** và **`influxdb3` CLI 3.x**, phân biệt khả năng cập nhật sau khi đã tạo.
5. Thiết kế lịch lưu **raw → downsampled** cho cảm biến/metrics và kiểm tra dữ liệu đến muộn, timestamp precision, cardinality và các yêu cầu cảnh báo.
6. Lập kế hoạch thay đổi retention có **kiểm tra tác động**, tránh hiểu nhầm việc tăng retention có thể khôi phục dữ liệu đã bị xóa.
7. Dùng checklist và phép thử query phù hợp để xác minh cấu hình thay vì chỉ tin thao tác UI thành công.

## 2. Retention thực sự có nghĩa gì?

**Retention period** là khoảng thời gian hệ thống cho phép dữ liệu có timestamp cũ được giữ và truy vấn, thường tính tương đối với **đồng hồ hiện tại**. Một point có timestamp `t` và retention `R` được xem là quá hạn khi `t` nằm trước ranh giới thời gian hiện tại trừ `R`, với cách áp dụng chính xác phụ thuộc sản phẩm.

```text
                     timeline (UTC)
        dữ liệu quá hạn                  dữ liệu còn hạn
----- x ----- x ----- x ----- | ----- x ----- x ----- now()
                          now() - R
                     ^ ranh giới retention
```

Ba khái niệm không nên gộp:

- **Event time / timestamp của point:** thời điểm phép đo hoặc sự kiện xảy ra; nhiều query và chính sách retention dựa vào mốc này.
- **Collection/write time:** lúc agent đọc hoặc DB tiếp nhận point; có thể muộn hơn event time do hàng đợi/mất mạng.
- **Deletion time:** lúc engine thực sự dọn shard group, tombstone hoặc Parquet file đã hết hạn; không đồng nhất với lúc point chạm ranh giới retention.

**Ví dụ:** Sensor offline 10 ngày rồi gửi bù điểm có event timestamp từ 10 ngày trước vào vùng lưu retention 7 ngày. Dù request gửi **hôm nay**, bản ghi vẫn quá hạn theo timestamp gốc. Tùy sản phẩm và API, bản ghi có thể bị từ chối, bị ẩn khi query, hoặc được dọn sau đó; không được dùng việc HTTP trả thành công để chứng minh điểm sẽ tồn tại cho truy vấn lâu dài.

> **Cần nhớ:** retention **không phải backup**, không phải cơ chế lưu trữ bất biến phục vụ pháp lý, và không thay thế chính sách quản lý bí mật, phân quyền, sao lưu/khôi phục, audit log hoặc lưu trữ ngoài InfluxDB.

### 2.1 Mốc logic và xóa vật lý khác nhau giữa các engine

| Sản phẩm | Khi vượt retention | Cơ chế dọn dữ liệu chính | Điều cần nhớ |
|---|---|---|---|
| **InfluxDB OSS 1.x / OSS 2.x (TSM)** | Các shard group đủ điều kiện sẽ bị xóa khi retention enforcement chạy | Xóa **shard group**, không xóa từng point theo giây | Trong OSS 2.x, point quá hạn **có thể vẫn query được** cho đến khi shard group bị dọn |
| **InfluxDB Cloud (TSM)** | Point quá hạn được đánh dấu **tombstone** và bị loại khỏi query | Dọn vật lý trong compaction sau đó | Không dựa vào file còn trên disk để xác định khả năng truy vấn |
| **InfluxDB 3 Core / Enterprise** | Retention được **thực thi tại query time**, điểm quá hạn không xuất hiện | Xóa/viết lại Parquet files theo lịch enforcement/compaction | Dữ liệu có thể còn trong storage một thời gian nhưng không query được |
| **Cloud Serverless / Dedicated / Clustered** | Dữ liệu quá hạn bị **lọc khỏi query** | Dọn Parquet/tài nguyên nền theo chính sách dịch vụ | Không áp cùng một độ trễ xóa vật lý cho mọi dịch vụ |

Điều đó giải thích vì sao không nên kiểm tra retention bằng cách “đợi đúng 7 ngày rồi xem file còn không”. Hãy kiểm tra **cấu hình quản trị** và **khả năng truy vấn**; việc giải phóng bytes trên disk có nhịp khác và không phải SLA xóa dữ liệu đến từng giây.

### 2.2 Đừng nhầm query range với retention

Ví dụ Flux OSS 2.x:

```flux
from(bucket: "sensor_raw_7d")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
```

`range(start: -1h)` chỉ giới hạn **khoảng tìm dữ liệu của lần truy vấn**. Nó không làm retention bucket thành 1 giờ. Ngược lại, tăng `range(start: -90d)` cũng không khôi phục các điểm đã bị dọn khỏi bucket retention 7 ngày.

## 3. Bảng lựa chọn theo sản phẩm: cấu hình ở đâu và giữ vô hạn ra sao?

| Sản phẩm | Cấp gắn retention | Cú pháp/cách giữ vô hạn | Có thể đổi retention sau tạo? | Cơ chế quản trị điển hình |
|---|---|---|---|---|
| **InfluxDB OSS 1.x** | **Retention policy (RP)** thuộc database | `DURATION INF` trong InfluxQL | **Có**, `ALTER RETENTION POLICY` | InfluxQL `CREATE/ALTER RETENTION POLICY` |
| **InfluxDB OSS 2.x** | **Bucket** thuộc organization | `--retention 0` (hoặc `0s`) | **Có**, update bucket theo **bucket ID** | `influx bucket create/list/update`, UI, API v2 |
| **InfluxDB Cloud (TSM)** | **Bucket** | “Never”/retention vô hạn nếu gói hỗ trợ | Có theo khả năng/gói | UI, `influx` CLI/API bucket |
| **InfluxDB Cloud Serverless** | **Bucket** | `--retention 0d` = vô hạn theo tài liệu **Serverless** | **Có**, update bucket | `influx bucket create/update`, UI/API bucket |
| **InfluxDB 3 Core** | **Database** | **`--retention-period none`** | **Không**; retention được cố định lúc tạo database | `influxdb3 create database` hoặc API v3 |
| **InfluxDB 3 Enterprise** | **Database**, có thể **ghi đè ở table** | **`none`** | **Database: có**; table: đối chiếu bản triển khai và API được hỗ trợ | `influxdb3 create/update database`, `create table` |
| **InfluxDB Cloud Dedicated / Clustered** | **Database** | `0d` = vô hạn theo **`influxctl` của các dịch vụ này** | **Có**, bằng UI/management API/`influxctl` | `influxctl database ...`, Admin UI |
| **InfluxDB 3 Cloud** | **Database**, khả năng table phụ thuộc gói | “Retain Forever” trong Admin UI; CLI/API theo sản phẩm | **Có** với database theo tài liệu dịch vụ | InfluxDB 3 Cloud Admin UI / `influxdb3` |

**Điểm có thể gây mất dữ liệu nhất:**

- `0` hoặc `0d` trong **OSS 2.x/Cloud Serverless/Cloud Dedicated** biểu thị retention vô hạn theo **CLI tương ứng**.
- `0d` trong **InfluxDB 3 Core/3 Enterprise** biểu thị thời hạn **0 ngày**, khiến dữ liệu đủ điều kiện bị loại **ngay tại query time**; muốn vô hạn phải dùng **`none`**.
- Với **InfluxDB 1.x**, ví dụ InfluxQL rõ ràng và dễ đọc là **`DURATION INF`**, không đưa cú pháp `none` của 3.x vào lệnh InfluxQL.
- Với các dịch vụ **Cloud**, cùng chữ “InfluxDB” không đồng nghĩa mọi giới hạn, CLI hoặc ý nghĩa thời lượng đều giống nhau. Luôn đọc đúng **tên sản phẩm, phiên bản, loại gói/plan và API**.

## 4. Thiết kế retention từ câu hỏi truy vấn và giá trị dữ liệu

Giả sử một nhà máy có 120 cảm biến đo nhiệt độ/độ ẩm mỗi 10 giây và một hệ thống Telegraf thu metrics máy chủ:

| Nhu cầu | Dữ liệu cần giữ | Retention ví dụ | Nguồn truy vấn |
|---|---|---|---|
| Phát hiện quá nhiệt trong vài giây | Raw/peak/event gần thời gian thực | Raw **7 ngày** | Cảnh báo, điều tra nhanh |
| Điều tra sự cố cách đây 10 ngày | Raw theo từng cảm biến, event time gốc | Nếu cần tra 10 ngày phải chọn **ít nhất 14 ngày** | Bucket/database raw phù hợp |
| Dashboard xu hướng 90 ngày | Mean/max/count theo cửa sổ 5 phút | Rollup **180 ngày** | Dữ liệu đã tổng hợp |
| Kiểm toán sự kiện 1 năm | Sự kiện gốc cần truy nguyên | **365 ngày** hoặc theo quy định | Kho sự kiện riêng, có kiểm soát |
| Metrics CPU/host | Metrics chi tiết theo host | **7 ngày** | Telegraf/system dashboard |

Các kỳ hạn trên là **giả định bài tập**, không phải một tiêu chuẩn pháp lý bắt buộc. Hãy xác định:

1. Người dùng cần hỏi lịch sử **bao xa**, liệu có cần raw hay chỉ trend.
2. **Độ phân giải nhỏ nhất** để phát hiện spike, an toàn máy móc và điều tra lỗi.
3. Sự kiện nào cần **bằng chứng gốc** hay khả năng audit bất biến mà time-series rollup không thay thế được.
4. Tỷ lệ dữ liệu gửi muộn, mức mất mạng tối đa, thời gian chạy task downsampling và RPO/RTO.
5. Dung lượng, tốc độ ghi, cardinality, truy vấn đồng thời và giá lưu trữ dự kiến.
6. Thời hạn xóa dữ liệu do hợp đồng/pháp lý quy định, kể cả dữ liệu trong backup và hệ phụ trợ.

### 4.1 Tính nhanh số lượng điểm

Với 120 sensor, 1 point có 3 field mỗi 10 giây:

\[
N_{\mathrm{raw/day}}=120\times\frac{86\,400}{10}=1\,036\,800\ \mathrm{point/day}.
\]

Giữ raw **7 ngày** khoảng **7.257.600 point**, không tính điểm bị thiếu/ghi trùng. Nếu downsample thành một point/thiết bị mỗi **5 phút**:

\[
N_{\mathrm{rollup/day}}=120\times\frac{86\,400}{300}=34\,560,
\]
\[
N_{\mathrm{rollup/180d}}=34\,560\times180=6\,220\,800.
\]

Điểm dữ liệu danh nghĩa ở lớp rollup thấp hơn lớp raw **30 lần cho cùng khoảng thời gian**. Không dùng tỷ lệ 30:1 để suy ra chắc chắn tỷ lệ byte trên disk: index, số field trong point, kiểu dữ liệu, compression, shard/Parquet và metadata tạo chênh lệch.

### 4.2 Muốn giữ lại ý nghĩa nào sau khi xóa raw?

Đừng chỉ giữ `mean` nếu cảnh báo hỏi “có lần nào vượt 45°C hay không”: mean của các điểm trong cửa sổ có thể thấp hơn 45°C dù đã có một điểm vượt ngưỡng. Có thể lưu:

- `temperature_c_mean`: xu hướng trung bình.
- `temperature_c_max`: giá trị lớn nhất **trong các mẫu đã nhận**.
- `temperature_c_min`: giá trị nhỏ nhất.
- `temperature_c_count`: số mẫu hợp lệ, đánh giá coverage và làm trọng số khi ghép mean.
- `temperature_c_sum` (tùy nhu cầu): tái tính mean toàn bộ mẫu khi tổng hợp tiếp.
- Sự kiện `threshold_exceeded` khi thiết bị phát hiện spike ngắn nằm giữa hai chu kỳ lấy mẫu.

Mỗi thống kê trả lời một câu hỏi khác nhau. **`mean(mean_5m)`** không nhất thiết bằng mean tất cả raw khi các cửa sổ có số mẫu khác nhau; dùng count hoặc sum để gộp với trọng số phù hợp. Một record rollup đã ghi không tự cập nhật khi raw gửi bù muộn trừ khi task được thiết kế để **tính lại**.

## 5. InfluxDB OSS 1.x: retention policy trong database

**Chỉ dành cho InfluxDB OSS 1.x / InfluxQL.** Trong mô hình 1.x, mỗi database có các **retention policy (RP)**. Một RP xác định `DURATION` (thời hạn), `SHARD DURATION` (kích thước khoảng shard group) và thuộc tính khác theo engine. Database thường được tạo kèm RP mặc định `autogen` có retention vô hạn, trừ khi cấu hình sản phẩm thay đổi việc tạo tự động.

Ví dụ trên hệ thống **lab 1.x**:

```sql
-- Tạo database demo nếu chưa có.
CREATE DATABASE "metrics_lab";

-- Tạo RP raw 7 ngày và đặt làm mặc định của database.
CREATE RETENTION POLICY "raw_7d"
ON "metrics_lab"
DURATION 7d
REPLICATION 1
DEFAULT;

-- Tạo RP thứ hai cho dữ liệu đã tổng hợp.
CREATE RETENTION POLICY "rollup_180d"
ON "metrics_lab"
DURATION 180d
REPLICATION 1;

-- Xem chính sách.
SHOW RETENTION POLICIES ON "metrics_lab";
```

`REPLICATION 1` là ví dụ cho **OSS 1.x single node**. Replication factor không tạo thêm bản sao thực trong OSS 1.x; InfluxDB Enterprise 1.x cluster có mô hình riêng.

Đổi thời hạn của RP qua **InfluxQL**:

```sql
-- Thực hiện khi đã đánh giá tác động đến dữ liệu.
ALTER RETENTION POLICY "raw_7d"
ON "metrics_lab"
DURATION 14d;

SHOW RETENTION POLICIES ON "metrics_lab";
```

**Giữ vô hạn trong 1.x:** dùng `DURATION INF`, không dùng `--retention-period none` của CLI 3.x:

```sql
CREATE RETENTION POLICY "raw_forever"
ON "metrics_lab"
DURATION INF
REPLICATION 1;
```

**Quy tắc vận hành:**

- Có thể có **nhiều RP trong một database** và ghi/query vào RP cụ thể. Không mặc nhiên tất cả dữ liệu chuyển sang RP mới chỉ vì thay RP mặc định.
- Khi chuyển dữ liệu giữa RP, cần chủ động **ghi lại/chuyển tiếp**; thay `DEFAULT` không tự đổi đường đi của dữ liệu lịch sử.
- **Không chạy `DROP RETENTION POLICY`** để “làm sạch” khi chưa kiểm tra: thao tác này xóa dữ liệu của RP, không chỉ metadata.
- Ở OSS 1.x, retention được thực thi theo shard; không mặc định point mất ngay đúng thời hạn đến từng giây.

## 6. InfluxDB OSS 2.x: retention gắn trực tiếp với bucket

**Trọng tâm thực hành:** InfluxDB OSS **2.x** có `organization`, `bucket`, `API token`. Retention đặt **ở cấp bucket**, không phải measurement, tag hoặc field. Một bucket có retention riêng và có thể cập nhật sau khi đã tạo.

Giả định đã cài server OSS 2.x tại `http://localhost:8086`, CLI `influx` 2.x và organization `plant-ops` đã được khởi tạo. Các lệnh dưới chạy trong **Bash**, với token có quyền quản lý bucket:

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_QUAN_TRI_HOP_LE"
```

Không ghi token thật vào git, lịch sử command chia sẻ, ảnh chụp màn hình hoặc file lesson. CLI cần token đủ quyền quản trị; Telegraf thông thường chỉ nên có token **write** giới hạn bucket đích.

### 6.1 Tạo bucket raw và bucket rollup với hai retention

```bash
influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_raw_7d \
  --retention 7d

influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_5m_180d \
  --retention 180d

influx bucket list --org "$INFLUX_ORG"
```

**Kỳ vọng:** hai bucket thuộc organization `plant-ops`, hiển thị retention và **bucket ID** khác nhau. Các lệnh tạo chỉ chạy khi bucket chưa tồn tại; không chạy lặp trên hệ thống thật với tên trùng.

Lệnh `influx bucket create --retention 0` tạo bucket **vô hạn** trong OSS 2.x:

```bash
# Chỉ dùng trong lab hoặc khi có chính sách giữ vô hạn rõ ràng.
influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_lab_forever \
  --retention 0
```

**Tối thiểu:** retention hữu hạn trong OSS 2.x là **1 giờ**. `0` là trường hợp đặc biệt nghĩa là giữ vô hạn; không hiểu nó là “xóa lập tức” như trên InfluxDB 3 Core/Enterprise.

### 6.2 Cập nhật retention bằng bucket ID

`influx bucket update` cần **bucket ID**, không chỉ tên; lấy ID thật từ `influx bucket list` rồi thay placeholder:

```bash
# Đọc danh sách để tìm ID thực tế của sensor_raw_7d.
influx bucket list --org "$INFLUX_ORG"

# Bước thay đổi ví dụ từ 7 ngày thành 14 ngày:
influx bucket update \
  --id ID_SENSOR_RAW_7D \
  --retention 14d

# Xem lại kết quả.
influx bucket list --org "$INFLUX_ORG"
```

**Đây là ví dụ thay đổi có tác động dữ liệu.** Trước khi chạy ở production, phải phê duyệt chính sách lưu giữ, dự báo chi phí và xác định liệu những point cũ đã bị xóa từ trước hay chưa. **Tăng** retention lên 14 ngày không tự phục hồi dữ liệu 8–14 ngày tuổi đã bị xóa khi bucket còn retention 7 ngày. **Giảm** retention có thể khiến nhiều shard đủ điều kiện bị dọn trong các đợt tiếp theo.

### 6.3 Xóa vật lý không xảy ra ngay trong OSS 2.x

InfluxDB OSS 2.x dùng **retention enforcement service**: mặc định chạy theo chu kỳ **30 phút** (có thể điều chỉnh `storage-retention-check-interval`). Engine TSM xóa **shard group khi toàn bộ khoảng thời gian shard group đã vượt retention**, thay vì xóa từng point ở đúng mili giây hết hạn.

Do vậy, bucket retention 7 ngày vẫn có thể trả về một số điểm **hơn 7 ngày tuổi** nếu shard group của chúng chưa đủ điều kiện hoặc service chưa chạy. Điều này khác InfluxDB 3, nơi query loại point đã quá hạn ngay cả khi file vật lý còn tồn tại.

> **Không dùng retention như cơ chế “xóa trong đúng 7×24 giờ” cho yêu cầu pháp lý tới từng thời điểm.** Nếu cần cam kết xóa riêng/không thể phục hồi, phải xét backup, snapshot, object storage, luật lưu giữ và cơ chế xóa được sản phẩm hỗ trợ.

### 6.4 Kiểm tra bằng Flux và metadata

Ví dụ Flux **chỉ dùng InfluxDB 2.x**:

```flux
from(bucket: "sensor_raw_7d")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> count()
```

Script trả số mẫu `temperature_c` trong khoảng 24 giờ gần đây, theo các bảng/nhóm tùy group keys. **Số mẫu** có thể thấp do sensor ngừng gửi hoặc query filter sai; không thể kết luận retention đã xóa chỉ từ `count()`.

Để xác nhận retention đã thiết lập, ưu tiên **`influx bucket list`/UI/API metadata**. Sau đó kiểm tra điểm mẫu có timestamp được kiểm soát trong một **bucket lab**, quan sát HTTP response và query lại theo `_time`. Đừng tùy tiện thử timestamp quá hạn trên bucket sản xuất.

## 7. InfluxDB Cloud (TSM) và Cloud Serverless: đều có bucket nhưng cơ chế dọn khác

### 7.1 InfluxDB Cloud (TSM)

Sản phẩm **InfluxDB Cloud (TSM)** dùng bucket và retention tương tự mô hình 2.x, nhưng dịch vụ quản lý enforcement: tài liệu mô tả service **theo chu kỳ hàng giờ**, đánh dấu điểm quá hạn (tombstone), loại khỏi query rồi dọn bytes trong compaction. Không áp cơ chế shard deletion của **OSS 2.x** làm mô tả chính xác cho Cloud TSM.

Cách quản trị thường là **UI, `influx bucket list/create/update` hoặc API bucket** theo quyền của tài khoản. Giá trị vô hạn và giới hạn retention khả dụng còn tùy **gói dịch vụ**; phải xác nhận trực tiếp trên tổ chức/gói.

### 7.2 InfluxDB Cloud Serverless

**Cloud Serverless** dùng bucket và API/CLI `influx` nhưng engine lưu **Parquet**; retention được thực thi **tại query time**. Điểm quá hạn không truy vấn được, trong khi Parquet hết hạn có thể còn tồn tại một thời gian vì cơ chế dọn và phục hồi của dịch vụ.

Ví dụ lệnh tạo bucket **Cloud Serverless** với CLI đã cấu hình endpoint và token đúng của tenant:

```bash
influx bucket create \
  --org ORG_NAME \
  --name cloud_sensor_30d \
  --retention 30d

influx bucket list --org ORG_NAME
```

**Quy tắc vô hạn theo chính tài liệu Cloud Serverless** là `--retention 0d`, khác **InfluxDB 3 Core/Enterprise**. Sản phẩm này có chữ “Serverless” và dùng engine 3, nhưng cách quản trị bucket lại dùng CLI/bucket semantics riêng. Không thay `0d` thành `none` ở lệnh `influx bucket create` chỉ vì đã đọc hướng dẫn 3 Core.

Một số dịch vụ có quy định về số table/column, tài nguyên, quota và tính năng theo gói; các giới hạn đó **không đồng nghĩa** với chính sách retention. Kiểm tra cả cấu hình bucket **và** quota/plan khi dự kiến lưu lâu.

## 8. InfluxDB 3 Core: retention ở database và được chốt khi tạo

**Không sử dụng CLI `influx` hay truy vấn Flux 2.x trong phần này.** InfluxDB **3 Core** quản trị bằng `influxdb3`, dùng **database** chứa tables; retention cấp **database** được thiết lập **lúc tạo** và **không hỗ trợ đổi sau khi tạo** trong Core theo tài liệu của sản phẩm.

Ví dụ giả sử server 3 Core đang chạy ở `http://127.0.0.1:8181` và có admin token. Dùng placeholder; truyền token bằng cơ chế bí mật ở hệ thống thật:

```bash
influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --retention-period 7d \
  sensor_raw_7d

influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --retention-period 180d \
  sensor_rollup_180d

influxdb3 show databases \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN
```

Để giữ dữ liệu **vô hạn**, dùng **`none`**:

```bash
influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --retention-period none \
  audit_forever
```

Tạo database không khai báo retention cũng có mặc định **không hết hạn** ở Core theo tài liệu, nhưng nên ghi rõ `none` khi cần một chính sách có thể review.

**Không sử dụng `--retention-period 0d` trong InfluxDB 3 Core để biểu thị “vô hạn”:** tài liệu nêu `0d` là thời hạn 0, khiến tất cả point vượt hạn **ngay khi query**. Các đơn vị phổ biến ở CLI 3.x là `h`, `d`, `w`, `mo`, `y`; tối thiểu hữu dụng **1h**, tháng tính theo định nghĩa thời lượng của sản phẩm, không mặc nhiên là tháng dương lịch.

### 8.1 Nếu Core cần đổi retention thì làm sao?

Vì Core **không đổi retention của database đã tồn tại**, một kế hoạch thay đổi thực tế phải:

1. Tạo **database mới** với retention mong muốn.
2. Thống kê lượng dữ liệu còn thực sự truy vấn được; xuất/migrate dữ liệu cần thiết bằng công cụ và phương án tương thích.
3. Cập nhật client/Telegraf/dashboard để ghi/đọc database mới, kiểm chứng tính đầy đủ và timestamps.
4. Theo dõi song song, chỉ cắt chuyển khi kiểm thử đạt; giữ rollback theo chính sách.
5. Sau khi xác nhận backup/phê duyệt, mới quyết định vòng đời database cũ.

**Không có thao tác đơn giản “`ALTER DATABASE RETENTION`” để sửa Core như 2.x.** Cũng không thể tự khôi phục dữ liệu đã hết hạn ở database cũ chỉ bằng tạo database mới.

### 8.2 Xác minh retention hiệu lực

Ngoài `show databases`, CLI 3 Core có lệnh hiển thị retention hiệu lực:

```bash
influxdb3 show retention \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --database sensor_raw_7d
```

Lệnh cho phép kiểm tra thời hạn và **nguồn cấu hình** cho tables (ví dụ database). Khi query dữ liệu đã quá hạn, engine **lọc khỏi kết quả ngay tại query time** dù file Parquet có thể chưa bị xóa vật lý. Không suy dung lượng ổ đĩa giảm ngay tương ứng với retention.

## 9. InfluxDB 3 Enterprise: database retention và table override

Khác Core, InfluxDB **3 Enterprise** cho phép:

- Đặt **retention mặc định của database** khi tạo.
- **Cập nhật retention của database** sau khi tạo.
- Đặt **table-level retention** để ghi đè mặc định của database cho một bảng cụ thể.

Giả sử bạn có database metrics chung, muốn metrics sensor chi tiết chỉ giữ 7 ngày nhưng sự kiện kiểm toán giữ 1 năm:

```bash
# Enterprise: database mặc định giữ 90 ngày.
influxdb3 create database \
  --retention-period 90d \
  --token YOUR_ADMIN_TOKEN \
  plant_metrics

# Enterprise: table raw chỉ giữ 7 ngày, override database 90 ngày.
influxdb3 create table \
  --database plant_metrics \
  --tags device_id,site \
  --retention-period 7d \
  --token YOUR_ADMIN_TOKEN \
  sensor_raw

# Enterprise: table audit giữ lâu hơn database.
influxdb3 create table \
  --database plant_metrics \
  --tags device_id,event_type \
  --retention-period 1y \
  --token YOUR_ADMIN_TOKEN \
  audit_event
```

**Các lệnh này là ví dụ cho Enterprise trên instance đã xác thực**, không dùng nguyên cho Core. Hãy kiểm tra phiên bản `influxdb3 --version`, quyền và tên table/database trước khi chạy.

Hiệu lực dự kiến:

| Tài nguyên | Retention hiệu lực |
|---|---|
| `plant_metrics` (mặc định) | 90 ngày |
| `sensor_raw` với table override | **7 ngày**, ghi đè 90 ngày |
| `audit_event` với table override | **1 năm**, ghi đè 90 ngày |
| Table khác không có override | Thừa hưởng **90 ngày** |

Đổi mặc định database sang 180 ngày trong Enterprise:

```bash
influxdb3 update database \
  --retention-period 180d \
  --token YOUR_ADMIN_TOKEN \
  plant_metrics
```

Khi update database, những table có retention **riêng** vẫn giữ giá trị riêng, table không có override mới chịu mặc định 180 ngày. Dùng `influxdb3 show retention` để kiểm tra **effective retention**, không suy từ database default là đủ.

> **Ghi chú tương thích:** khả năng **chỉnh retention của một table đã tồn tại** và endpoint cập nhật có thể thay đổi theo phiên bản API Enterprise. Ví dụ trong bài chỉ **thiết lập table override tại bước tạo table**. Trước thay đổi table đang có dữ liệu, đọc tài liệu tương ứng với **đúng patch/edition** và xác minh thao tác trên staging; không lấy khả năng `update database` để suy chắc chắn table cũng chỉnh bằng cùng lệnh.

## 10. Cloud Dedicated, Clustered và InfluxDB 3 Cloud

Dù cũng dựa trên công nghệ 3, các **dịch vụ Cloud** có bộ công cụ quản trị và cách diễn đạt retention riêng:

### 10.1 Cloud Dedicated / Clustered dùng `influxctl`

Ở **Cloud Dedicated** và **Clustered**, retention thông thường gắn với **database**, cấu hình qua **Admin UI, `influxctl` CLI hoặc Management API**. Với **`influxctl` của những dịch vụ này**, `--retention-period 0d` biểu thị **vô hạn** (khác với `influxdb3` của Core/Enterprise).

Ví dụ **Cloud Dedicated** với kết nối và quyền quản trị đã cấu hình:

```bash
influxctl database list

# Ví dụ thay đổi database có sẵn thành giữ 30 ngày:
influxctl database update \
  --retention-period 30d \
  sensor_metrics
```

Không dùng `influxctl` của Cloud Dedicated để quản lý một máy **3 Core local** nếu không có khả năng đó. Kiểm tra tài liệu, cluster endpoint, tenant, quyền và cú pháp riêng cho Cloud Clustered trước khi thực thi.

### 10.2 InfluxDB 3 Cloud mới

Trong **InfluxDB 3 Cloud**, Admin UI cho phép chỉnh database retention, có lựa chọn **Retain Forever**. Mô hình database/table và khả năng quản trị chi tiết phụ thuộc sản phẩm/plan; không áp bảng định giá hoặc giới hạn của Core vào một dịch vụ Cloud mới chỉ vì cùng kiến trúc engine.

### 10.3 Không tráo nghĩa “0” giữa các CLI

| Công cụ cụ thể | `0` / `0d` | Giá trị vô hạn nên dùng |
|---|---|---|
| `influx bucket ...` trên **OSS 2.x** | **Vô hạn** | `--retention 0` |
| `influx bucket ...` trên **Cloud Serverless** | **Vô hạn** | `--retention 0d` |
| `influxctl ...` trên **Cloud Dedicated/Clustered** | **Vô hạn** theo cú pháp dịch vụ | `--retention-period 0d` |
| `influxdb3 ...` trên **3 Core / 3 Enterprise** | **0 ngày**, dữ liệu hết hạn ngay | `--retention-period none` |
| InfluxQL **OSS 1.x** | Dùng cú pháp `INF` thay vì đoán ý nghĩa 0 | `DURATION INF` |

Đây là lý do **tên CLI, loại sản phẩm và version** phải nằm trong tài liệu vận hành cùng giá trị retention. Một dòng “set retention 0” mà không ghi engine/công cụ là yêu cầu **chưa đủ an toàn để triển khai**.

## 11. Retention, timestamp và dữ liệu gửi muộn

Retention nhìn vào **timestamp của point**, không chỉ lúc nhận HTTP request. Một sensor đo lúc 00:00, mất mạng và gửi lúc 10:00 có thể tạo một điểm 10 giờ tuổi. Nếu bucket chỉ giữ 6 giờ, điểm đã quá hạn ngay khi về hệ thống.

### 11.1 Các trường hợp cần kiểm tra

| Tình huống | Quan sát | Xử lý |
|---|---|---|
| Sensor offline gửi bù quá hạn | Điểm bị từ chối/ẩn/xóa theo engine | Chọn retention hợp mức trễ hoặc có quy trình backfill vào vùng lưu khác |
| Timestamp epoch giây nhưng API 2.x hiểu nanosecond | Điểm rơi gần 1970, query `-1h` rỗng | Đặt `precision=s` hoặc gửi timestamp ns thực |
| Đồng hồ sensor nhanh 2 giờ | Điểm nằm trong tương lai; query gần đây không thấy | Đồng bộ clock, kiểm tra UTC/offset |
| Flux task đã tổng hợp rồi dữ liệu raw đến muộn | Rollup đã ghi **không tự sửa** | Thiết kế lookback/recompute, tránh ghi trùng |
| Dữ liệu vượt retention 2.x vẫn query được | Shard group chưa hết hạn hoàn toàn hoặc service chưa chạy | Kiểm tra shard duration/enforcement; không hiểu là retention vô hiệu |
| Dữ liệu vượt retention 3.x không query được nhưng object bytes còn | Query-time enforcement trước physical cleanup | Theo dõi lịch compaction/retention và chính sách dịch vụ |

### 11.2 Một phép thử timestamp có kiểm soát

Dùng **bucket/database test riêng** với retention đủ dài, không đưa dữ liệu lịch sử cũ vào bucket production. Trong InfluxDB OSS 2.x, line protocol có timestamp cuối theo epoch giây phải khai báo `precision=s`:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=plant-ops&bucket=sensor_raw_7d&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'env_sensor,device_id=s-01 temperature_c=28.4 1704067200'
```

**Đoạn trên chỉ minh họa cấu trúc, không nên chạy nguyên vào bucket retention 7 ngày** vì timestamp `2024-01-01T00:00:00Z` đã quá cũ tại những thời điểm thử nghiệm sau đó. Để kiểm chứng trên môi trường thật, thay bằng **epoch hiện tại**, hoặc tạo bucket lab retention vô hạn theo đúng 2.x rồi truy vấn thời gian tuyệt đối:

```flux
from(bucket: "sensor_lab_forever")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

`range` không thay retention. Nếu dữ liệu đã nằm ngoài quyền truy vấn do retention, mở rộng `range` không làm nó xuất hiện trở lại.

## 12. Downsampling: giảm độ chi tiết theo thời hạn lưu

Một chiến lược phổ biến cho metrics/cảm biến là **raw ngắn hạn → rollup dài hạn**. Ví dụ trong **InfluxDB OSS 2.x**:

```mermaid
flowchart LR
    S["Sensor / Telegraf\n1 point mỗi 10 giây"] --> R["Bucket raw\nretention 7 ngày"]
    R -->|"Flux task: mean / max / count, mỗi 5 phút"| G["Bucket rollup\nretention 180 ngày"]
    R --> A["Cảnh báo & điều tra chi tiết"]
    G --> D["Dashboard xu hướng 90 ngày"]
```

Để đọc raw trong Flux 2.x và xem mean/max **trước khi ghi xuống rollup**:

```flux
raw = from(bucket: "sensor_raw_7d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )

raw
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_mean_5m")

raw
  |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
  |> yield(name: "temperature_max_5m")

raw
  |> aggregateWindow(every: 5m, fn: count, createEmpty: false)
  |> yield(name: "sample_count_5m")
```

Ba luồng có ý nghĩa khác nhau. `mean` từ những mẫu hiện diện không mặc định là **trung bình theo thời gian liên tục**; `max` chỉ bắt đỉnh **đã được lấy mẫu**; `count` giúp xem các cửa sổ thiếu dữ liệu.

**Tạo dữ liệu rollup thực tế** cần task/job ghi sang bucket đích, với identity có quyền **read raw + write rollup**, lịch chạy/offset, dữ liệu đến muộn và kiểm soát cập nhật cửa sổ. Trong 2.x có thể dùng Flux task và `to(bucket: "...", org: "...")` sau khi ánh xạ measurement/field của thống kê. Trong **InfluxDB 3 Core** không chạy được nguyên Flux task; phải thiết kế lại bằng công cụ xử lý/SQL và pipeline tương ứng với phiên bản đó.

### 12.1 Quy tắc thứ tự vận hành

1. Dựng bucket/database **rollup** có retention dài hơn theo chính sản phẩm.
2. Tạo/kiểm thử công việc tổng hợp và theo dõi tỷ lệ thành công/độ trễ.
3. Chứng minh rollup đã có dữ liệu **trước khi** raw đi qua ranh giới retention.
4. Giữ cửa sổ tính lại phù hợp late arrivals; tính toán idempotent hoặc cơ chế ghi đè đúng khóa thống kê.
5. Xác nhận dashboard và báo cáo dài hạn chuyển sang nguồn rollup.
6. Chỉ sau đó mới **rút ngắn retention raw** nếu chính sách cho phép; không rút ngắn trước rồi hy vọng dữ liệu cũ vẫn dùng được.

## 13. Thay đổi retention là thao tác có tác động dữ liệu

### 13.1 Tăng retention

Từ 7 ngày thành 14 ngày:

- **Dữ liệu đã bị xóa vật lý hoặc không còn truy cập được không tự tái sinh**.
- Dung lượng/chi phí dự kiến tăng nếu giữ thêm điểm mới.
- Dashboard có thể cần thay đổi nguồn/cửa sổ query nếu trước đó luôn chỉ xem 7 ngày.
- Với **OSS 2.x**, dùng `influx bucket update`; với **3 Core**, cần database mới và migration; với **3 Enterprise** có thể update database retention.

### 13.2 Giảm retention

Từ 90 ngày xuống 7 ngày:

- Một lượng lớn dữ liệu có thể **lập tức hết hiệu lực query** trong engine 3.x, trước khi disk giảm.
- Ở TSM OSS 2.x, các shard group lớn hơn ranh giới có thể được dọn trong những chu kỳ enforcement tiếp theo; việc dọn có độ trễ và granularity.
- Nếu report 90 ngày đang dựa trên nguồn đó, report sẽ bị mất khả năng tra lịch sử sau khi dữ liệu bị loại.
- **Rollback bằng cách tăng retention không khôi phục point đã bị xóa**. Cần backup hoặc nguồn dữ liệu gốc có thể replay.

**Checklist change review:** kiểm tra version và lệnh, danh sách bucket/database/table chịu ảnh hưởng, lịch sử còn cần truy cập, task/downsampling, backup/restore test, nhu cầu pháp lý, chi phí dự kiến, cảnh báo và rollback. Ghi nhận giá trị trước/sau qua metadata, thực hiện thay đổi trên staging trước nếu có thể.

### 13.3 Retention và sao lưu

Retention chỉ quy định vòng đời dữ liệu trong **nguồn lưu đang quản lý**. **Backup, snapshot, export, object store copy, message queue và hệ analytics khác** có thể có vòng đời riêng. Nếu yêu cầu xóa theo hợp đồng, phải thiết kế cả **thời hạn backup** và truy vết dữ liệu; không tuyên bố “đã xóa hoàn toàn” chỉ từ một cấu hình retention trên database.

## 14. Kiểm thử và giám sát retention sau cấu hình

Mọi thay đổi cần ít nhất hai loại kiểm chứng:

**A. Cấu hình quản trị:** xác nhận **retention hiệu lực** ở đúng tài nguyên. Ví dụ:

```text
OSS 1.x:  SHOW RETENTION POLICIES ON "metrics_lab"
OSS 2.x:  influx bucket list --org plant-ops
3 Core:    influxdb3 show retention --database sensor_raw_7d
3 Enterprise: influxdb3 show retention --database plant_metrics
Cloud Dedicated: influxctl database list
Cloud Serverless: influx bucket list --org ORG_NAME
```

**B. Hành vi query và luồng dữ liệu:** trong môi trường test, dùng các point có timestamp khác nhau (còn hạn, sát ranh giới, quá hạn) và xác nhận theo **đúng cơ chế của engine**. Với OSS 2.x, không kỳ vọng điểm quá hạn biến mất trước khi shard group bị xóa; với 3 Core/Enterprise, phải xác minh query-time filtering. Không sử dụng dữ liệu production để “test xóa” khi chưa phê duyệt.

Các chỉ số quan sát nên có:

- Kích thước/lượng ghi mỗi bucket/database; tốc độ tăng.
- Tuổi bản ghi mới nhất; số điểm kỳ vọng/đã nhận; tình trạng mất tín hiệu.
- Số task rollup thành công, cửa sổ thiếu, độ trễ và số bản ghi đến muộn.
- Storage pressure, tốc độ compaction, lỗi retention enforcement và tài nguyên hệ thống.
- Truy vấn báo cáo còn đọc đúng dải lịch sử đã cam kết; dữ liệu đã rollup vẫn có mean/max/count như thiết kế.
- Việc đổi thời hạn có sinh lỗi write/backfill hoặc thay đổi chi phí bất ngờ.

## 15. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra/điều chỉnh |
|---|---|---|
| Tạo database **3 Core** với `0d` và query không thấy điểm | Hiểu nhầm `0d` là vô hạn | Trong Core dùng `none` và tạo database mới đúng retention |
| `influx bucket update` báo thiếu ID | Dùng tên thay vì `--id` | Lấy bucket ID qua `influx bucket list` |
| Bucket OSS 2.x giữ một số điểm cũ hơn retention | Shard group chưa đủ điều kiện xóa hoặc service chưa chạy | Xem shard group duration/enforcement; không kết luận policy bị bỏ qua |
| 3 Enterprise database retention 90 ngày nhưng table chỉ còn 7 ngày | Table có override ngắn hơn | `influxdb3 show retention`, xem `Source` và policy của table |
| Cloud Serverless dùng `influxdb3 create database` thất bại | Nhầm CLI/API sản phẩm | Dùng UI/`influx bucket`/API đúng Cloud Serverless |
| Đổi retention lên 90 ngày mà không thấy dữ liệu 30 ngày trước | Dữ liệu cũ đã bị xóa | Kiểm tra backup, export hoặc replay từ nguồn còn giữ |
| Giảm retention nhưng disk chưa nhỏ lại | Enforcement, shard/compaction hoặc retention vật lý có độ trễ | Xem metadata, query time, chu kỳ dọn và tình trạng disk |
| Ghi bù 10 ngày vào raw 7 ngày không dùng được | Event timestamp đã quá hạn | Thiết kế backfill/retention phù hợp trước khi gửi |
| Query `range(-90d)` trống | Bucket chỉ giữ 7 ngày hoặc filter/timestamp sai | Kiểm tra retention metadata, `_time` và query filters |
| Báo cáo lịch sử chỉ còn mean, không biết đỉnh | Rollup không lưu max hoặc sự kiện vượt ngưỡng | Định nghĩa lại thống kê trước khi raw hết hạn |
| Point khác múi giờ bị coi là cũ | Epoch precision/offset sai | Dùng UTC, kiểm tra `precision` khi ingest |
| Thay retention để “đáp ứng luật xóa” nhưng backup vẫn còn | Chính sách backup khác retention DB | Lập lịch backup expiration và xác minh quy trình xóa đầy đủ |

## 16. Bài tập ứng dụng có đáp án gợi ý

### Bài A — Chọn retention cho ba nguồn

Một hệ thống có: metrics CPU chi tiết cần 7 ngày, biểu đồ nhiệt độ theo 5 phút cần 180 ngày, audit event cần 1 năm.

**Nhiệm vụ:** Thiết kế cấp retention theo **OSS 2.x** và **3 Enterprise**.

**Gợi ý:** OSS 2.x dùng ba bucket có retention 7d, 180d, 365d; 3 Enterprise có thể chọn các database riêng **hoặc** một database với table overrides khi yêu cầu phân quyền và truy vấn phù hợp. Cần kiểm chứng quyền, backfill và raw → rollup. Dữ liệu audit quan trọng có thể cần kho bất biến/backup riêng.

### Bài B — Giải thích ý nghĩa `0`

Đánh giá bốn thiết lập:

1. OSS 2.x: `influx bucket create --retention 0 ...`.
2. Cloud Serverless: `influx bucket create --retention 0d ...`.
3. InfluxDB 3 Core: `influxdb3 create database --retention-period 0d ...`.
4. InfluxDB 3 Enterprise: `influxdb3 create database --retention-period none ...`.

**Đáp án:** (1), (2), (4) giữ vô hạn theo sản phẩm tương ứng; (3) đặt thời hạn 0, điểm quá hạn ngay khi query. Không thay cú pháp giữa các phiên bản.

### Bài C — Thay đổi sau tạo

Một bucket OSS 2.x retention 7 ngày cần kéo dài thành 14 ngày. Database 3 Core cũng đang retention 7 ngày và cần kéo dài tương tự.

**Đáp án:** OSS 2.x lấy ID qua `influx bucket list` rồi `influx bucket update --id ... --retention 14d`. 3 Core phải tạo **database mới** retention 14 ngày và có phương án migrate/cutover; không hỗ trợ update retention tại chỗ theo tài liệu Core.

### Bài D — Retention và query

Bucket OSS 2.x retention 7 ngày nhưng Flux trả được một số điểm 7 ngày 8 giờ tuổi. Có phải cấu hình sai?

**Đáp án:** **Không đủ căn cứ**. OSS 2.x xóa theo shard group và chu kỳ retention service; phải xem shard group duration, điểm còn trong group và metadata bucket. Cơ chế 3 Core lọc quá hạn ngay khi query sẽ cho hành vi khác.

### Bài E — Ước tính dung lượng

120 cảm biến, một point/10 giây, raw 7 ngày, rollup 5 phút 180 ngày. Tính số point danh nghĩa mỗi lớp.

**Đáp án:** raw khoảng **7.257.600 point**, rollup khoảng **6.220.800 point**; số byte còn phụ thuộc số field, tags, nén và engine. Đừng suy rằng lưu 180 ngày rollup chắc chắn luôn rẻ hơn 7 ngày raw nếu thống kê quá nhiều và schema/cardinality khác nhau.

### Bài F — Dữ liệu gửi muộn

Một gateway gửi bù 20 ngày dữ liệu vào bucket raw 7 ngày, và dashboard cần xem tháng trước. Có thể chỉ tăng `range()` để xem được không?

**Đáp án:** **Không**. Retention dựa vào timestamp; điểm vượt hạn có thể bị từ chối/lọc/xóa theo engine. Phải có vùng ingest/backfill hoặc retention phù hợp từ trước và xác minh việc tái tổng hợp.

## 17. Quy trình quyết định và xác minh cuối bài

1. **Xác định đúng sản phẩm, version, CLI/API** trước khi chạm cấu hình.
2. **Viết câu hỏi truy vấn cần lưu bao lâu** cho raw, rollup, audit và cảnh báo.
3. **Chọn cấp tài nguyên có retention** (RP, bucket, database hoặc table).
4. **Chọn thời lượng cụ thể**, chú ý ý nghĩa `0`, `none`, `INF` và giới hạn tối thiểu.
5. **Thiết kế downsampling** và xử lý dữ liệu đến muộn trước khi giảm retention raw.
6. **Kiểm tra quyền** của operator, Telegraf, task và dashboard; token phân theo nhu cầu.
7. **Ước lượng chi phí/dung lượng**, giám sát cardinality và số point, tính cả backup/compaction.
8. **Thử trên staging**: metadata, timestamp được kiểm soát, query còn hạn/quá hạn theo engine.
9. **Ghi nhật ký thay đổi**, kiểm chứng sau khi triển khai, xác nhận có thể rollback bằng backup/migration khi cần.
10. **Giám sát liên tục** tính đầy đủ dữ liệu, tuổi mẫu, retention enforcement và các báo cáo lịch sử.

Một cấu hình retention tốt phải trả lời được cả hai câu: **“Người dùng còn truy vấn được dữ liệu cần thiết đến khi nào?”** và **“Khi dữ liệu không còn cần thiết, cơ chế nào sẽ dọn nó an toàn và có thể kiểm chứng?”**. Hai câu này chỉ trả lời chính xác khi biết **đúng sản phẩm InfluxDB** đang chạy.

### Tài liệu chính thức theo từng sản phẩm

- [InfluxDB OSS 1.x — CREATE/ALTER RETENTION POLICY trong InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
- [InfluxDB OSS 2.x — tạo bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/), [cập nhật bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/update-bucket/), [retention và shard deletion](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB Cloud (TSM) — retention/tombstone](https://docs.influxdata.com/influxdb/cloud/reference/internals/data-retention/).
- [InfluxDB Cloud Serverless — tạo bucket và `0d`](https://docs.influxdata.com/influxdb3/cloud-serverless/organizations/buckets/create-bucket/), [data retention](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/internals/data-retention/).
- [InfluxDB 3 Core — retention `none`/`0d` và bất biến](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/), [show retention](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/retention/).
- [InfluxDB 3 Enterprise — database/table retention và precedence](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/), [CLI tạo table](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/table/).
- [InfluxDB Cloud Dedicated — quản trị retention bằng influxctl](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/databases/update/), [Cloud Clustered](https://docs.influxdata.com/influxdb3/clustered/reference/internals/data-retention/).
- [InfluxDB 3 Cloud — quản trị database retention](https://docs.influxdata.com/influxdb3/cloud/admin/databases/).
- [InfluxDB OSS 2.x — truy vấn Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) và [Flux `aggregateWindow()`](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
