# Bucket retention trong InfluxDB 2.x

> **Chương:** Lưu giữ và xóa  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Cấu hình và vận hành thời hạn lưu dữ liệu ở cấp bucket trong InfluxDB OSS 2.x. Bài giải thích retention period, shard group duration, chu kỳ retention enforcement, cách tạo/cập nhật/kiểm tra bucket bằng CLI và HTTP API, cùng các tình huống dữ liệu chưa bị xóa ngay sau thời điểm hết hạn.

## 1. Bucket retention giải quyết vấn đề gì?

Metrics, cảm biến và sự kiện thường được ghi liên tục. Theo thời gian, dữ liệu tăng lên cả về dung lượng lưu trữ lẫn chi phí truy vấn. Không phải mọi dữ liệu đều cần giữ lâu như nhau:

- CPU, RAM và network metrics có thể chỉ cần dữ liệu chi tiết trong 14–30 ngày.
- Dữ liệu cảm biến môi trường có thể cần giữ nhiều tháng để phân tích mùa vụ.
- Sự kiện nghiệp vụ hoặc audit có thể có yêu cầu lưu giữ dài hơn theo chính sách riêng.
- Dữ liệu đã tổng hợp theo giờ/ngày có thể nhỏ hơn nhiều và được giữ lâu hơn raw samples.

Trong InfluxDB OSS 2.x, **bucket retention period** xác định khoảng thời gian bucket giữ dữ liệu. Khi point có timestamp cũ hơn cutoff của bucket, dữ liệu đủ điều kiện để retention enforcement service loại bỏ. Người vận hành không cần tự chạy một truy vấn xóa hằng ngày để duy trì chính sách thời hạn thông thường.

Tuy nhiên, retention không phải một bộ đếm ngược riêng cho từng point và cũng không xóa từng point ngay tại giây nó hết hạn. InfluxDB OSS 2.x tổ chức dữ liệu trên đĩa theo shard groups. Retention enforcement service xóa cả shard group khi toàn bộ khoảng thời gian của group đã nằm ngoài retention window.

Bài này tập trung vào **InfluxDB OSS 2.x**. InfluxDB 1.x dùng retention policy gắn với database; InfluxDB 2.x dùng bucket có retention period riêng. InfluxQL compatibility/DBRP mapping trong một số bản 2.x không biến bucket thành retention policy 1.x về mặt quản trị: thời hạn lưu thực tế vẫn được cấu hình ở bucket.

Sau bài học, người học có thể:

- Giải thích bucket retention và cách cutoff được tính theo timestamp.
- Phân biệt retention period với shard group duration.
- Chọn thời hạn lưu theo mục tiêu phân tích và chi phí lưu trữ.
- Tạo bucket có retention hữu hạn hoặc vô hạn.
- Cập nhật retention period bằng CLI hoặc HTTP API.
- Kiểm tra retention và shard group duration hiện tại.
- Dự đoán vì sao dữ liệu đã quá cutoff vẫn còn query được.
- Hiểu giới hạn xóa theo shard group và điều kiện cold shard.
- Thiết kế raw bucket và downsampled bucket với thời hạn khác nhau.
- Chẩn đoán retention enforcement chậm hoặc cấu hình sai.

## 2. Mô hình bucket và retention period

### 2.1. Bucket là ranh giới lưu trữ và chính sách

Trong InfluxDB 2.x, bucket là vùng lưu trữ dữ liệu thuộc một organization. Bucket chứa time-series data và có retention period cấu hình được.

Retention được đặt ở cấp bucket, không đặt riêng theo:
- Measurement.
- Field.
- Tag.
- Một thiết bị cụ thể.
- Một dashboard hoặc một Flux task.

Nếu dữ liệu CPU cần giữ 30 ngày nhưng dữ liệu audit cần giữ một năm, nên thiết kế hai bucket với chính sách riêng thay vì mong một bucket áp hai retention period khác nhau cho từng measurement.

Ví dụ:

| Bucket | Dữ liệu | Retention gợi ý |
| --- | --- | --- |
| `infra-raw` | CPU, RAM, disk, network samples | 30 ngày |
| `sensor-raw` | Mẫu cảm biến chi tiết | 90 ngày |
| `sensor-hourly` | Trung bình/min/max theo giờ | 2 năm |
| `api-events` | Event vận hành | Theo yêu cầu sản phẩm |
| `audit-events` | Sự kiện audit | Theo chính sách tuân thủ |

Các thời hạn trong bảng chỉ là ví dụ thiết kế. Thời hạn thực tế phải xuất phát từ nhu cầu truy vấn, dung lượng, chi phí, yêu cầu nghiệp vụ và quy định lưu trữ của tổ chức.

### 2.2. Retention period là khoảng thời gian tính từ hiện tại

Giả sử bucket có retention `30d`. Tại thời điểm hiện tại T, cutoff logic là:

\[
cutoff = T - 30\text{ ngày}
\]

Point có timestamp cũ hơn cutoff đủ điều kiện hết hạn. Point mới hơn cutoff vẫn nằm trong khoảng lưu giữ.

Retention dựa trên **timestamp của point**, không dựa trên thời điểm client gửi request hoặc thời điểm server nhận dữ liệu. Vì vậy, một batch backfill ghi hôm nay nhưng mang timestamp của sáu tháng trước có thể đã nằm ngoài retention window ngay khi được ghi.

Đây là điểm quan trọng khi nhập dữ liệu lịch sử: thời gian ingest mới không làm timestamp cũ trở thành dữ liệu mới.

### 2.3. Giá trị hữu hạn, tối thiểu và vô hạn

Trong InfluxDB OSS 2.x:

- Retention period hữu hạn ngắn nhất là **1 giờ**.
- `0` biểu thị **infinite retention** (giữ vô thời hạn).
- Các đơn vị duration được hỗ trợ gồm ns, us/µs, ms, s, m, h, d và w.

Ví dụ:

| Cấu hình | Ý nghĩa |
| --- | --- |
| `1h` | Thời hạn hữu hạn ngắn nhất |
| `7d` | Giữ dữ liệu trong 7 ngày |
| `30d` | Giữ dữ liệu trong 30 ngày |
| `52w` | Giữ khoảng 52 tuần |
| `0s` | Không tự hết hạn theo bucket retention |

Infinite retention không có nghĩa dữ liệu được bảo vệ vĩnh viễn trước mọi sự cố hoặc thao tác xóa. Nó chỉ có nghĩa retention enforcement không xóa dữ liệu theo tuổi của point. Backup, disaster recovery, quyền truy cập và các thao tác delete vẫn là những vấn đề riêng.

## 3. Retention period và shard group duration

### 3.1. Shard group là đơn vị thời gian trên đĩa

InfluxDB OSS 2.x tổ chức dữ liệu trên đĩa thành shards. Một shard group thuộc một bucket và bao phủ một khoảng thời gian xác định. Trong OSS, một shard group thường chứa một shard; shard chứa time-series data của khoảng thời gian đó trong các TSM files.

Ví dụ một bucket có retention 4 ngày và shard group duration 1 ngày:

~~~text
Thời gian cũ                                      Hiện tại
     |--------------|--------------|--------------|--------------|
     |  Shard group |  Shard group |  Shard group |  Shard group |
     |      1       |      2       |      3       |      4       |
     |--------------|--------------|--------------|--------------|
             Mỗi shard group bao phủ 1 ngày
             Retention window bao phủ 4 ngày gần nhất
~~~

Retention period trả lời: **bucket giữ dữ liệu trong bao lâu?**

Shard group duration trả lời: **mỗi shard group bao phủ khoảng thời gian dài bao nhiêu?**

Hai giá trị liên quan nhưng không phải một.

### 3.2. Duration mặc định được chọn theo retention

InfluxDB OSS 2.x tự chọn shard group duration theo retention period của bucket. Bảng mặc định trong tài liệu OSS 2.x:

| Bucket retention period | Shard group duration mặc định |
| --- | --- |
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

Shard group duration tùy chỉnh chỉ được hỗ trợ trong InfluxDB OSS. Giá trị tùy chỉnh phải ngắn hơn bucket retention period.

Ví dụ bucket retention `30d` có thể đặt shard group duration `1d`:

~~~bash
influx bucket create \
  --name infra-raw \
  --retention 30d \
  --shard-group-duration 1d
~~~

Không đặt shard group duration bằng hoặc lớn hơn retention period. Nếu không có lý do vận hành cụ thể, nên để InfluxDB chọn duration mặc định.

### 3.3. Vì sao shard group duration ảnh hưởng thời điểm xóa?

Retention enforcement không xóa từng point. Nó chỉ xóa một shard group khi toàn bộ time range của group đã vượt quá cutoff.

Ví dụ:
- Retention period: `3d`.
- Shard group duration: `1d`.
- Một shard group chứa point có timestamp từ ngày thứ 3 đến ngày thứ 4 tính lùi từ hiện tại.

Point đầu tiên trong group có thể đã cũ hơn 3 ngày, nhưng group vẫn chứa phần thời gian chưa hoàn toàn vượt cutoff. InfluxDB phải chờ toàn bộ group hết hạn rồi mới xóa group.

Tài liệu InfluxDB OSS 2.x mô tả thời gian point có thể tồn tại trong khoảng từ retention period đến retention period cộng shard group duration. Chu kỳ enforcement tiếp theo cũng quyết định lúc tác vụ xóa được thực thi.

Vì vậy, shard group duration càng dài thì ranh giới xóa càng thô. Không nên coi retention `30d` là cam kết rằng mọi point biến mất chính xác tại giây thứ 30 ngày.

## 4. Retention enforcement service xóa dữ liệu như thế nào?

### 4.1. Chu kỳ kiểm tra mặc định

InfluxDB OSS 2.x chạy retention enforcement service để tìm shard groups đã hết hạn. Chu kỳ mặc định là **30 phút**.

Có thể cấu hình khoảng kiểm tra bằng:

~~~toml
[storage]
  retention-check-interval = "30m"
~~~

Tên tùy chọn cấu hình là `storage-retention-check-interval`. Giá trị mặc định `30m` không có nghĩa dữ liệu được xóa đúng mỗi 30 phút kể từ lúc point hết hạn; service chạy theo chu kỳ và còn phải xét ranh giới shard group.

### 4.2. Xóa cả shard group, không xóa từng point

Quy trình logic:

~~~mermaid
flowchart TD
    A["Bucket có retention period"] --> B["Tính cutoff từ thời điểm hiện tại"]
    B --> C["Retention service kiểm tra shard groups"]
    C --> D{"Toàn bộ time range của group đã cũ hơn cutoff?"}
    D -->|Chưa| E["Giữ shard group"]
    D -->|Rồi| F{"Shard đã cold?"}
    F -->|Chưa| E
    F -->|Rồi| G["Xóa shard group và các shard/TSM files liên quan"]
    G --> H["Dữ liệu không còn được query"]
~~~

Điều kiện quan trọng:
- Toàn bộ khoảng thời gian của shard group phải nằm ngoài retention window.
- Shard phải ở trạng thái cold (không còn được ghi tích cực).
- Retention enforcement service phải chạy tới lượt kiểm tra tương ứng.

Khi group bị xóa, các shard và TSM files liên quan được loại bỏ. Đây là thao tác ở cấp group nên dữ liệu có thể còn tồn tại lâu hơn cutoff logic.

### 4.3. Dữ liệu vẫn query được cho tới khi bị xóa

Point có timestamp cũ hơn retention cutoff vẫn có thể xuất hiện trong kết quả query nếu shard group chứa point đó chưa bị retention service xóa.

Điều này không có nghĩa retention bị vô hiệu. Nó là hệ quả của cách xóa theo shard group và chu kỳ enforcement.

Ví dụ bucket có retention `3d`, shard group duration `1d`:
- Point vừa vượt mốc 3 ngày có thể vẫn query được.
- Khi toàn bộ shard group chứa point đã vượt cutoff và shard cold, group đủ điều kiện bị xóa.
- Sau lần enforcement phù hợp, dữ liệu trong group không còn truy vấn được.

Nếu một hợp đồng yêu cầu dữ liệu không còn truy cập được sau một mốc thời gian chính xác, không nên chỉ dựa vào bucket retention như một bộ hẹn giờ xóa từng point. Hãy thiết kế khoảng đệm và quy trình xác minh phù hợp với yêu cầu đó.

### 4.4. Trường hợp backfill dữ liệu lịch sử

InfluxDB OSS 2.x chỉ xóa cold shards. Khi backfill point có timestamp đã nằm ngoài retention period, dữ liệu có thể được ghi vào shard lịch sử và shard trở thành hot trong lúc ghi.

Dữ liệu backfill đó chỉ được xóa sau khi:
1. Shard trở lại trạng thái cold.
2. Retention enforcement service kiểm tra và xóa shard group đã hết hạn.

Vì vậy, ingest dữ liệu cũ không đảm bảo dữ liệu bị loại ngay sau write. Cần kiểm tra lịch backfill, trạng thái shard và retention service khi lập kế hoạch nhập dữ liệu lịch sử.

## 5. Tạo bucket với retention bằng CLI

### 5.1. Cú pháp cơ bản

Dùng lệnh `influx bucket create`:

~~~bash
influx bucket create \
  --name infra-raw \
  --retention 30d
~~~

Ví dụ trên tạo bucket `infra-raw` giữ dữ liệu 30 ngày. Lệnh giả định CLI đã có cấu hình host, organization và token phù hợp; nếu chưa, truyền thêm `--host`, `--org` hoặc `--org-id`, và `--token`.

### 5.2. Tạo bucket giữ vô thời hạn

~~~bash
influx bucket create \
  --name audit-archive \
  --retention 0s
~~~

`0s` biểu thị infinite retention. Hãy chỉ dùng khi có lý do rõ ràng và đã có kế hoạch dung lượng/backup; bucket không tự giải phóng dữ liệu theo tuổi.

### 5.3. Tạo bucket với retention hữu hạn và shard group tùy chỉnh

~~~bash
influx bucket create \
  --name sensor-raw \
  --retention 90d \
  --shard-group-duration 1d
~~~

`--shard-group-duration` chỉ áp dụng cho OSS. Duration phải ngắn hơn retention period. Với bucket `90d`, `1d` là một lựa chọn hợp lệ; hãy cân nhắc workload, lượng dữ liệu và độ mịn mong muốn khi xóa.

### 5.4. Không phụ thuộc vào giá trị mặc định

Tài liệu CLI OSS 2.x ghi mặc định `--retention` là `0` (infinite). Tài liệu API bucket mô tả default `everySeconds` là 2.592.000 giây (30 ngày). Vì đường tạo bucket có thể khác nhau, hãy chỉ định retention một cách tường minh trong automation, script triển khai và API request.

Điều này tránh việc một bucket vô tình giữ vô thời hạn hoặc chỉ giữ 30 ngày do client bỏ qua thuộc tính retention.

## 6. Tạo bucket bằng HTTP API

InfluxDB OSS 2.x cung cấp endpoint tạo bucket:

~~~http
POST /api/v2/buckets
Authorization: Token <API_TOKEN>
Content-Type: application/json
~~~

Ví dụ body tạo bucket giữ 30 ngày:

~~~json
{
  "orgID": "<ORG_ID>",
  "name": "infra-raw",
  "description": "Raw infrastructure metrics",
  "retentionRules": [
    {
      "type": "expire",
      "everySeconds": 2592000
    }
  ]
}
~~~

Trong đó:
- `orgID` là organization sở hữu bucket.
- `name` là tên bucket.
- `retentionRules` là danh sách quy tắc retention.
- `type: "expire"` biểu thị quy tắc hết hạn.
- `everySeconds` là số giây lưu dữ liệu; `2592000` tương đương 30 ngày.
- `everySeconds: 0` biểu thị giữ vô thời hạn.

Retention period tối thiểu hữu hạn là 3.600 giây (1 giờ). Không gửi giá trị nhỏ hơn mức tối thiểu.

Khi dùng API, nên gửi đầy đủ `retentionRules` thay vì dựa vào default. API token phải có quyền quản trị bucket phù hợp với thao tác tạo.

## 7. Cập nhật retention period

### 7.1. Cập nhật bằng CLI

Trước tiên lấy bucket ID:

~~~bash
influx bucket list
~~~

Sau đó cập nhật retention:

~~~bash
influx bucket update \
  --id <BUCKET_ID> \
  --retention 7d
~~~

Đặt vô thời hạn:

~~~bash
influx bucket update \
  --id <BUCKET_ID> \
  --retention 0s
~~~

Lệnh update yêu cầu bucket ID. Không nhầm ID với tên bucket.

### 7.2. Cập nhật trong UI

Trong InfluxDB OSS 2.x UI:

1. Mở **Data (Load Data) > Buckets**.
2. Chọn **Settings** của bucket cần sửa.
3. Chỉnh bucket retention period.
4. Chọn **Save Changes**.

Tên mục điều hướng có thể khác nhẹ theo bản UI, nhưng thao tác vẫn là mở bucket settings và sửa retention.

### 7.3. Cập nhật bằng API

Dùng endpoint cập nhật bucket theo ID:

~~~http
PATCH /api/v2/buckets/<BUCKET_ID>
Authorization: Token <API_TOKEN>
Content-Type: application/json
~~~

Body cập nhật retention:

~~~json
{
  "retentionRules": [
    {
      "type": "expire",
      "everySeconds": 604800
    }
  ]
}
~~~

`604800` giây tương đương 7 ngày. Khi cập nhật, gửi đúng bucket ID và xác nhận bucket thuộc organization dự kiến. Trước khi giảm retention, đánh giá tác động tới dashboard, Flux tasks, ứng dụng và các truy vấn lịch sử.

### 7.4. Thay đổi retention không lập tức xóa lịch sử

Khi rút retention từ 90 ngày xuống 7 ngày:
- Cutoff logic mới được tính theo 7 ngày.
- Các shard groups cũ chưa chắc đã có toàn bộ time range nằm ngoài cutoff.
- Retention service chạy theo chu kỳ, mặc định 30 phút.
- Shard đang hot do backfill có thể chưa được xóa cho tới khi trở lại cold.

Vì vậy, việc cập nhật cấu hình thành công không đồng nghĩa disk usage giảm ngay. Đừng xóa TSM files thủ công để thúc ép quá trình.

Khi tăng retention, dữ liệu đã bị retention service xóa trước đó không tự xuất hiện trở lại. Tăng thời hạn chỉ tác động đến dữ liệu còn tồn tại và dữ liệu được ghi sau đó.

## 8. Kiểm tra retention và shard group duration

### 8.1. Dùng CLI để xem bucket

~~~bash
influx bucket list
~~~

Kiểm tra:
- Bucket name và bucket ID.
- Organization.
- Retention period.
- Shard group duration.
- Bucket có đúng môi trường và mục đích sử dụng không.

Trong script vận hành, có thể dùng output JSON nếu cần kiểm tra tự động:

~~~bash
influx bucket list --json
~~~

Không chỉ nhìn tên bucket. Hai bucket có tên gần giống nhau có thể thuộc organization khác hoặc có retention khác nhau.

### 8.2. Kiểm tra dữ liệu bằng Flux

Truy vấn dưới đây chỉ kiểm tra dữ liệu trong 7 ngày gần nhất:

~~~flux
from(bucket: "infra-raw")
    |> range(start: -7d)
    |> limit(n: 20)
~~~

Query range và bucket retention là hai giới hạn khác nhau:
- Retention quyết định dữ liệu cũ có còn được giữ trong bucket hay không.
- `range()` quyết định truy vấn hiện tại đọc khoảng thời gian nào.

Query `range(start: -7d)` không cấu hình retention và cũng không xóa dữ liệu cũ.

### 8.3. Kiểm tra sau khi rút retention

Sau khi đổi retention:
1. Xác nhận bucket có retention mới bằng `influx bucket list`.
2. Ghi nhận shard group duration đang áp dụng.
3. Xác định cutoff theo thời gian hiện tại.
4. Chờ retention enforcement cycle và điều kiện shard group.
5. Chạy lại query có time range cũ để kiểm tra dữ liệu còn truy cập được hay không.
6. Kiểm tra log/metrics và disk usage nếu cần xác định tiến độ vật lý.

Một query không trả dữ liệu cũ có thể do query range, filter, organization hoặc bucket sai; hãy xác minh cấu hình bucket trước khi kết luận retention đã xóa.

## 9. Thiết kế retention cho raw data và downsampled data

### 9.1. Tách dữ liệu theo mục tiêu lưu trữ

Một cách thiết kế phổ biến:

~~~text
Telegraf / application writers
            |
            v
      infra-raw (30d)
            |
            | Flux task: aggregate theo giờ
            v
      infra-hourly (2y)
            |
            v
      Dashboard / reports
~~~

Raw bucket giữ mẫu chi tiết trong thời gian ngắn. Flux task tổng hợp dữ liệu theo giờ và ghi vào bucket có retention dài hơn.

Ví dụ:
- `infra-raw`: giữ 30 ngày.
- `infra-hourly`: giữ 2 năm.
- `infra-daily`: giữ 5 năm nếu có nhu cầu báo cáo dài hạn.

Các con số là ví dụ. Trước khi rút retention raw bucket, phải xác minh task downsample chạy ổn định, không bỏ sót khoảng thời gian và ghi dữ liệu tổng hợp sang bucket đích.

### 9.2. Downsampling phải hoàn tất trước khi raw data hết hạn

Nếu task tổng hợp chỉ chạy một lần mỗi ngày nhưng raw retention quá ngắn, task có thể chưa xử lý kịp dữ liệu trước khi shard group bị xóa.

Thiết kế cần tính:
- Chu kỳ task.
- Độ trễ ingest.
- Backfill/retry window.
- Khoảng thời gian task đọc lại để bù dữ liệu trễ.
- Thời gian shard group và enforcement.
- Dung lượng bucket raw và bucket rollup.

Nên có khoảng đệm giữa thời điểm task cần đọc raw data và thời điểm raw data có thể bị xóa. Không đặt raw retention sát đúng lịch chạy task.

### 9.3. Không dùng một bucket cho dữ liệu có vòng đời khác nhau

Nếu raw metrics, hourly aggregates và audit events dùng chung bucket, chúng bị buộc theo cùng retention period. Điều này có thể:
- Xóa raw data quá muộn, tăng dung lượng.
- Xóa aggregate quá sớm, làm mất lịch sử cần phân tích.
- Không đáp ứng thời hạn lưu riêng của audit data.

Tách bucket theo vòng đời dữ liệu giúp cấu hình và kiểm tra chính sách rõ ràng hơn. Cân nhắc số bucket, quyền truy cập và quy trình ingest để tránh phân mảnh quản trị không cần thiết.

## 10. Retention, delete API và backup là ba việc khác nhau

### 10.1. Retention tự động theo tuổi point

Bucket retention áp dụng một quy tắc tự động dựa trên timestamp. InfluxDB OSS 2.x kiểm tra shard groups và xóa group đã hết hạn theo điều kiện đã mô tả.

Đây là lựa chọn phù hợp cho chính sách vòng đời thông thường: giữ 7 ngày, 30 ngày, 90 ngày hoặc vô thời hạn.

### 10.2. Delete API phục vụ xóa có chọn lọc

Delete API là cơ chế riêng để xóa dữ liệu theo time range và predicate trong bucket. Nó phù hợp với trường hợp cần xóa có chủ đích theo điều kiện, chẳng hạn một measurement hoặc tập tag cụ thể, tùy khả năng predicate của API.

Delete API không thay thế bucket retention:
- Retention là chính sách hết hạn tự động.
- Delete API là thao tác xóa theo yêu cầu.
- Cả hai cần được kiểm soát quyền và xác minh phạm vi trước khi thực hiện.

Không gửi predicate rộng hoặc time range sai khi xóa dữ liệu production. Hãy kiểm tra bucket, start/stop và điều kiện trước thao tác.

### 10.3. Retention không phải backup

Retention xóa dữ liệu cũ theo chính sách; backup bảo vệ khả năng phục hồi dữ liệu khi có sự cố. Một bucket infinite retention vẫn có thể mất dữ liệu do hỏng ổ đĩa, xóa nhầm, lỗi vận hành hoặc thảm họa.

Cần phân biệt:
- Retention: dữ liệu được phép tồn tại bao lâu trong bucket hoạt động.
- Backup: bản sao có thể phục hồi.
- Restore: quy trình đưa dữ liệu trở lại.
- Delete: loại bỏ dữ liệu theo yêu cầu.
- Downsampling: chuyển dữ liệu chi tiết thành dữ liệu tổng hợp.

Không xem việc giữ vô thời hạn là phương án thay thế backup.

## 11. Tác động của retention tới dung lượng và hiệu năng

### 11.1. Ước lượng dung lượng sơ bộ

Một ước lượng ban đầu:

\[
Dung\ lượng \approx tốc\ độ\ ghi \times thời\ gian\ lưu \times dung\ lượng\ trung\ bình/point
\]

Ví dụ giả định:
- 2.000 point/giây.
- Trung bình 100 byte/point sau khi tính theo mô hình ước lượng.
- Retention 30 ngày.

Số point:

\[
2000 \times 86400 \times 30 = 5.184.000.000
\]

Dung lượng thô theo giả định:

\[
5.184.000.000 \times 100 = 518.400.000.000\ bytes
\]

Tương đương khoảng 518,4 GB theo hệ thập phân, trước khi tính compression, index, WAL, compaction, metadata, replication hoặc overhead filesystem.

Đây chỉ là phép ước lượng. TSM compression phụ thuộc tag cardinality, kiểu field, timestamp spacing, số shard và mẫu dữ liệu. Đo trên workload thật trước khi quyết định dung lượng đĩa.

### 11.2. Retention dài không chỉ làm tăng dung lượng

Dữ liệu cũ tồn tại lâu hơn có thể làm tăng:
- Dung lượng TSM files.
- Thời gian backup và restore.
- Công việc compaction.
- Chi phí lưu trữ và quản trị.
- Phạm vi dữ liệu phải bảo vệ.

Ngược lại, retention quá ngắn có thể làm mất dữ liệu cần cho điều tra sự cố, so sánh mùa vụ hoặc báo cáo xu hướng.

### 11.3. Chọn retention theo câu hỏi cần trả lời

| Câu hỏi | Dữ liệu cần giữ |
| --- | --- |
| Điều tra lỗi API trong tuần | Raw latency và request metrics trong vài tuần |
| So sánh hiệu năng theo tháng | Aggregate theo giờ/ngày trong nhiều tháng |
| Phân tích mùa vụ cảm biến | Aggregate dài hạn và raw đủ để kiểm chứng |
| Kiểm tra sự cố gần đây | Raw points với độ phân giải cao |
| Audit theo chính sách | Bucket riêng với thời hạn được phê duyệt |

Không chọn retention chỉ theo dung lượng hiện tại. Xác định ai sử dụng dữ liệu, họ cần độ phân giải nào và cần truy cập lịch sử bao lâu.

## 12. Troubleshooting retention

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Dữ liệu quá hạn vẫn query được | Retention service chưa chạy tới lượt; shard group chưa hoàn toàn vượt cutoff | Kiểm tra retention period, shard group duration và chu kỳ enforcement |
| Giảm retention nhưng disk chưa giảm | Shard group cũ còn một phần trong retention window hoặc shard vẫn hot | Kiểm tra time range của group, backfill và trạng thái shard |
| Bucket giữ dữ liệu vô hạn | Retention đang là 0 | Kiểm tra `influx bucket list` và cấu hình API |
| Bucket mới có retention ngoài dự kiến | CLI/API dùng default khác nhau hoặc script bỏ qua retention | Đặt rõ `--retention`/`everySeconds` |
| Lệnh update không thành công | Sai bucket ID, organization hoặc token permission | Xác minh ID, organization và quyền |
| Retention ngắn hơn 1 giờ bị từ chối | Dưới mức tối thiểu của OSS 2.x | Chọn ít nhất `1h` |
| Shard group duration không hợp lệ | Duration tùy chỉnh bằng/lớn hơn retention | Chọn duration ngắn hơn retention |
| Backfill cũ vẫn còn trên đĩa | Shard đang hot hoặc chưa qua retention check | Chờ shard cold và enforcement |
| Raw data mất trước khi downsample | Retention quá ngắn so với lịch task/backfill | Tăng raw retention và kiểm tra task |
| Query không thấy dữ liệu cũ | Có thể do filter/range/bucket sai, không nhất thiết đã xóa | Kiểm tra query và bucket trước khi kết luận |

### 12.1. Quy trình điều tra từng bước

1. Xác nhận phiên bản bằng `influxd version`.
2. Liệt kê bucket bằng `influx bucket list`.
3. Kiểm tra retention period và shard group duration.
4. Tính cutoff theo thời điểm hiện tại.
5. Xác định shard group chứa point cần kiểm tra.
6. Kiểm tra chu kỳ `storage-retention-check-interval`.
7. Xem shard có còn nhận backfill/write hay không.
8. Query lại đúng bucket và time range.
9. Kiểm tra log, disk usage và tiến trình compaction khi cần.
10. Ghi nhận kết quả trước khi thay đổi retention hoặc chạy delete.

Không xóa thủ công TSM files hoặc thư mục shard để buộc retention chạy nhanh hơn. Thao tác trực tiếp trên file storage có thể làm hỏng metadata và tính nhất quán của database.

## 13. Bài thực hành có đáp án

**Bài 1 — Tạo bucket 30 ngày.** Viết lệnh CLI tạo bucket `infra-raw` với retention 30 ngày.

**Đáp án:**

~~~bash
influx bucket create --name infra-raw --retention 30d
~~~

**Bài 2 — Retention vô hạn.** Giá trị nào biểu thị bucket giữ dữ liệu vô thời hạn?

**Đáp án:** `0` hoặc duration `0s` trong CLI; API dùng `everySeconds: 0`.

**Bài 3 — Retention tối thiểu.** Có thể đặt retention hữu hạn 15 phút không?

**Đáp án:** Không. InfluxDB OSS 2.x yêu cầu retention period hữu hạn ít nhất một giờ.

**Bài 4 — Chọn shard group.** Bucket retention 30 ngày có shard group duration mặc định bao lâu?

**Đáp án:** 1 ngày, vì retention nằm giữa 2 ngày và 6 tháng.

**Bài 5 — Thời điểm xóa.** Retention 3 ngày, shard group duration 1 ngày. Point vừa cũ hơn 3 ngày có chắc bị xóa ngay không?

**Đáp án:** Không. InfluxDB chỉ xóa shard group khi toàn bộ time range của group đã vượt cutoff và shard cold; retention service còn chạy theo chu kỳ.

**Bài 6 — Giảm retention.** Vừa giảm bucket từ 90 ngày xuống 7 ngày nhưng dữ liệu 20 ngày vẫn query được. Có phải cấu hình thất bại?

**Đáp án:** Chưa thể kết luận. Kiểm tra shard group duration, thời điểm enforcement tiếp theo và shard có còn hot do write/backfill hay không.

**Bài 7 — API duration.** 7 ngày tương ứng bao nhiêu giây trong `everySeconds`?

**Đáp án:** 7 × 24 × 60 × 60 = 604.800 giây.

**Bài 8 — Backfill lịch sử.** Vì sao dữ liệu backfill có timestamp cũ hơn retention vẫn có thể tồn tại sau khi ghi?

**Đáp án:** Shard lịch sử đang được ghi là hot; retention service chỉ xóa cold shards sau khi shard trở lại cold và shard group đủ điều kiện.

**Bài 9 — Raw và rollup.** Raw samples cần giữ 30 ngày, hourly aggregates cần giữ 2 năm. Nên thiết kế thế nào?

**Đáp án:** Dùng hai bucket có retention riêng; task downsample ghi hourly aggregates sang bucket thứ hai trước khi raw data hết hạn.

**Bài 10 — Retention hay backup.** Bucket có `0s` có được xem là đã backup không?

**Đáp án:** Không. `0s` chỉ tắt hết hạn tự động theo tuổi point; backup và restore là quy trình độc lập.

## 14. Checklist vận hành bucket retention

| Hạng mục | Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- | --- |
| Bucket | Đúng organization và bucket? | Không áp nhầm môi trường |
| Retention | Hữu hạn hay vô hạn? | Thời hạn được ghi rõ |
| Minimum | Retention hữu hạn có ít nhất 1 giờ? | Giá trị hợp lệ |
| Timestamp | Producer có gửi timestamp lịch sử? | Backfill được tính vào retention |
| Shard group | Duration có phù hợp retention? | Duration nhỏ hơn retention |
| Enforcement | Chu kỳ kiểm tra có phù hợp? | Biết `storage-retention-check-interval` |
| Cold shard | Có backfill hoặc write vào shard cũ? | Không kỳ vọng xóa ngay |
| Downsampling | Rollup đã chạy trước khi raw hết hạn? | Không mất lịch sử cần thiết |
| Query | Dashboard có cần dữ liệu cũ hơn retention? | Không bị cắt dữ liệu ngoài dự kiến |
| API/CLI | Đã đặt retention tường minh? | Không phụ thuộc default |
| Verification | Đã kiểm tra bằng `influx bucket list`? | Retention và shard duration đúng |
| Backup | Có quy trình backup/restore độc lập? | Có thể phục hồi khi sự cố |
| Audit | Ai thay đổi retention và khi nào? | Có log/change record |

## 15. Phạm vi phiên bản và những điều không nên nhầm

Bài này mô tả **InfluxDB OSS 2.x**:

- Retention được cấu hình ở cấp bucket.
- Retention hữu hạn tối thiểu là một giờ; `0` là infinite retention.
- Retention enforcement mặc định chạy mỗi 30 phút.
- OSS xóa shard groups khi toàn bộ time range của group vượt cutoff; không xóa từng point đúng thời điểm hết hạn.
- OSS chỉ xóa cold shards.
- Shard group duration mặc định phụ thuộc bucket retention period; custom duration chỉ hỗ trợ trong OSS và phải ngắn hơn retention.

Phân biệt với các thế hệ khác:

| Sản phẩm | Cơ chế thời hạn lưu |
| --- | --- |
| InfluxDB OSS 1.x | Retention policy gắn với database; shard group duration phụ thuộc RP duration |
| InfluxDB OSS 2.x | Bucket có retention period riêng; retention enforcement xóa shard groups |
| InfluxDB Cloud (TSM) | Cũng có bucket retention nhưng quy trình enforcement/tombstone và compaction khác OSS; không áp dụng nguyên xi chu kỳ OSS 30 phút |
| InfluxDB 3 Core | Kiến trúc lưu trữ và quản trị khác TSM 2.x; không áp dụng cấu hình bucket retention OSS 2.x |

Trong InfluxDB 2.10, InfluxQL compatibility API có thể ánh xạ database/retention policy qua DBRP mapping tới bucket. Mapping đó phục vụ tương thích truy vấn/ghi; retention thực tế vẫn thuộc bucket.

## 16. Tài liệu chính thức để tra cứu

1. [InfluxDB OSS 2.x — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention, retention enforcement, shard group và thời điểm xóa.
2. [InfluxDB OSS 2.x — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — shard group duration, cold shard và shard deletion.
3. [InfluxDB OSS 2.x — Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) — tạo bucket và retention period.
4. [InfluxDB OSS 2.x — influx bucket create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/) — CLI flags, default và duration hợp lệ.
5. [InfluxDB OSS 2.x — Update a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/update-bucket/) — cập nhật retention bằng UI/CLI.
6. [InfluxDB OSS 2.x — Buckets API](https://docs.influxdata.com/influxdb/v2/api/buckets/) — retentionRules, everySeconds và shardGroupDurationSeconds.
7. [InfluxDB OSS 2.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v2/reference/faq/) — shard group duration mặc định và lý do dữ liệu chưa bị xóa sau khi đổi retention.

> **Nguyên tắc vận hành:** bucket retention quyết định tuổi dữ liệu được phép giữ; shard group duration quyết định độ hạt của việc xóa; retention enforcement chạy theo chu kỳ và chỉ xóa shard group đã hết hạn khi shard cold. Hãy đặt retention tường minh, xác minh bằng CLI/API, dành khoảng đệm cho downsampling/backfill và giữ backup độc lập.
