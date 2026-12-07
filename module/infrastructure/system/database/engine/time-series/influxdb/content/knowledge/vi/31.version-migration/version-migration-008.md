# Xuất, nạp dữ liệu lịch sử và kiểm tra phương án di chuyển được hỗ trợ

> **Chương:** Di chuyển phiên bản. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này hướng dẫn chọn đường di chuyển dữ liệu lịch sử giữa InfluxDB 1.x, 2.x và 3.x; xuất dữ liệu thành line protocol, nạp vào database/bucket đích theo khả năng sản phẩm; và xác minh dữ liệu, schema, retention, truy vấn trước khi cutover. Phạm vi tập trung vào phương án được tài liệu InfluxData hỗ trợ, gồm InfluxDB OSS, Enterprise và các dịch vụ Cloud.

Di chuyển không đơn giản là đổi URL của client. Một phiên bản có thể dùng database/retention policy, phiên bản khác dùng bucket, còn InfluxDB 3 dùng database/table. Ngôn ngữ query, task, quyền truy cập và giới hạn schema cũng thay đổi. Một quy trình tốt phải tách ba việc: chuyển dữ liệu lịch sử, chuyển workload ứng dụng và chuyển cấu hình vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt upgrade tại chỗ, backup/restore, export/import và dual-write migration.
2. Chọn đường di chuyển phù hợp theo source, target, edition và phiên bản InfluxDB.
3. Xuất dữ liệu InfluxDB 1.x bằng `influx_inspect export` ở định dạng line protocol.
4. Dùng `influxd upgrade` khi nâng cấp tại chỗ từ InfluxDB 1.x lên InfluxDB OSS 2.x.
5. Xuất dữ liệu bucket InfluxDB OSS 2.x bằng `influxd inspect export-lp`.
6. Nạp line protocol vào bucket v2 hoặc database v3 bằng CLI/API phù hợp.
7. Di chuyển Cloud TSM theo các batch thời gian để kiểm soát quota và rate limit.
8. Ánh xạ database/retention policy, bucket, database và measurement/table.
9. Nhận diện schema TSM không hợp lệ với InfluxDB 3, bao gồm tag/field trùng tên và giới hạn số cột.
10. Lập kế hoạch chuyển Flux, InfluxQL, continuous query, task, dashboard, alert, token và Telegraf.
11. Giữ timestamp precision, dữ liệu field, tag set và ranh giới thời gian nhất quán.
12. Xác minh số lượng, time coverage, aggregate, sample record và query sau import.
13. Thực hiện cutover, rollback và nghiệm thu migration có bằng chứng.

## 2. Phân biệt upgrade, backup/restore và export/import

### 2.1. Upgrade tại chỗ

Upgrade tại chỗ chuyển cấu trúc dữ liệu/cấu hình của một instance sang phiên bản mới theo cơ chế được công cụ hỗ trợ. Ví dụ `influxd upgrade` chuyển InfluxDB 1.x sang InfluxDB OSS 2.x, sao chép database và retention policy thành bucket.

Đây là đường chuyển đổi instance cụ thể, không phải công cụ tổng quát để đưa mọi database 1.x/2.x sang mọi sản phẩm InfluxDB 3.

### 2.2. Backup/restore

Backup/restore phục vụ khôi phục instance theo định dạng và ma trận tương thích của sản phẩm. Không coi file backup 1.x là file import trực tiếp vào InfluxDB 3, hoặc dùng restore của 2.x thay cho export/import sang một storage engine khác.

Trước khi dùng backup/restore, kiểm tra tài liệu đúng phiên bản nguồn và đích. Khi chuyển giữa các thế hệ hoặc giữa các sản phẩm có data model khác nhau, line protocol export/import hoặc query-and-write theo batch thường là đường di chuyển được tài liệu hướng dẫn.

### 2.3. Export/import

Export/import tách dữ liệu chuỗi thời gian thành định dạng có thể chuyển giữa các hệ thống:

1. Chọn database/bucket và time range ở nguồn.
2. Xuất các point thành line protocol.
3. Kiểm tra file, timestamp precision và schema.
4. Tạo database/bucket cùng quyền ghi ở đích.
5. Nạp line protocol vào đích.
6. Đối chiếu dữ liệu và truy vấn.

Line protocol giữ measurement, tag set, field set và timestamp của point. Nó không tự mang theo user, token, dashboard, alert, task, continuous query, retention policy hay cấu hình server. Những thành phần đó cần tạo/mapping riêng.

### 2.4. Dual-write và cutover

Dual-write là giai đoạn tạm thời gửi dữ liệu mới tới cả nguồn và đích trong khi lịch sử được nạp. Nó giảm khoảng dừng ingest, nhưng hai hệ thống có thể tạm thời lệch nhau do retry, lỗi mạng hoặc khác biệt validation.

Không bắt đầu dual-write trước khi xác định cách tránh ghi trùng, watermark và nguồn dữ liệu chuẩn. Khi cutover, phải biết chính xác thời điểm ngừng ghi vào nguồn và thời điểm đích đã bắt kịp.

## 3. Ma trận phương án theo nguồn và đích

| Nguồn | Đích | Phương án thường dùng | Điểm cần chú ý |
| --- | --- | --- | --- |
| InfluxDB 1.x OSS/Enterprise | InfluxDB OSS 2.x | `influxd upgrade` tại chỗ hoặc `influx_inspect export` → `influx write` | DBRP mapping, bucket, auth, continuous query |
| InfluxDB 1.x OSS/Enterprise | InfluxDB 3 Core/Enterprise | `influx_inspect export -lponly` → line protocol write API | Schema v3, database đích, token, query language |
| InfluxDB 1.x OSS/Enterprise | InfluxDB Clustered | Export line protocol → tạo database bằng `influxctl` → v1/v2 write API | Không dùng v2 `influx` CLI với Clustered |
| InfluxDB 1.x OSS/Enterprise | Cloud Serverless / Cloud Dedicated | Export line protocol theo DB/RP và batch → write | Schema limit và quota Cloud |
| InfluxDB OSS 2.x | InfluxDB OSS 2.x hoặc Cloud TSM | `influxd inspect export-lp` → `influx write` | Bucket ID, engine path, compression và rate limit |
| InfluxDB OSS 2.x | InfluxDB 3 Core/Enterprise/Clustered/Cloud Serverless | Export bucket thành line protocol → write API/CLI được target hỗ trợ | Chuyển Flux sang SQL/InfluxQL; kiểm tra quota nếu là Cloud |
| InfluxDB Cloud (TSM) | Cloud Serverless | Flux task đọc/ghi theo time batch | Rate limit, query timeout, batch metadata |
| InfluxDB Cloud (TSM) | Cloud Dedicated | Flux task hoặc query-and-write theo time batch | Quota, schema, quyền đọc/ghi |
| InfluxDB 3 | InfluxDB 1.x/2.x | Không mặc định có đường downgrade tương đương upgrade; thiết kế export theo API/format hỗ trợ | Khả năng query/export phụ thuộc edition và API |

Đây là ma trận định hướng, không thay thế kiểm tra release cụ thể. InfluxDB 1 và InfluxDB OSS 2 vẫn có thể tiếp tục được dùng nếu workload phù hợp; không cần migration chỉ vì có thế hệ mới. Đánh giá lợi ích như SQL, object storage hoặc cardinality trước khi quyết định. https://docs.influxdata.com/influxdb3/which-influxdb-3/

## 4. Chuẩn bị inventory và điều kiện trước migration

### 4.1. Xác định chính xác sản phẩm

Ghi lại:
- InfluxDB version đầy đủ, ví dụ 1.8.x, 2.10.x hoặc 3.x.
- OSS, Enterprise, Cloud TSM, Cloud Serverless, Cloud Dedicated hay Clustered.
- Storage engine và trạng thái upgrade của engine nếu dùng InfluxDB 3 Enterprise.
- Hệ điều hành, kiến trúc CPU, data directory, WAL directory và engine path.
- Endpoint, TLS, auth scheme và công cụ CLI đang dùng.

Tên “InfluxDB Cloud” không đủ để xác định engine. Cloud TSM và Cloud Serverless là hai sản phẩm khác nhau; cách export/import và ngôn ngữ query khác nhau.

### 4.2. Inventory dữ liệu

Với từng database/bucket:
- Tên database, retention policy hoặc bucket.
- Retention duration, shard group duration và thời gian dữ liệu thực tế.
- Measurement/table, tag keys, field keys và field types.
- Số series/cardinality ước tính.
- Timestamp sớm nhất/muộn nhất.
- Số point theo ngày/giờ hoặc theo measurement quan trọng.
- Dữ liệu raw, aggregate và dữ liệu hệ thống cần giữ.

Với InfluxDB 1.x, một database có thể chứa nhiều retention policy. Mỗi cặp database/retention policy là một phạm vi dữ liệu riêng khi map sang bucket v2 hoặc database v3.

### 4.3. Inventory workload và cấu hình vận hành

Liệt kê các thành phần ngoài dữ liệu:
- Client library và phiên bản driver.
- Telegraf input/output, processor, aggregator và cấu hình timestamp precision.
- InfluxQL query, Flux query, dashboard và datasource.
- Continuous queries (CQ), InfluxDB 2.x tasks, Kapacitor TICKscript và alert handlers.
- Token, user, authorization, organization, bucket permissions.
- Retention, downsampling, backup, restore, monitoring và alert endpoints.
- Scheduled job, script, report và service đọc dữ liệu.

Không giả định chúng được chuyển cùng file line protocol. Lập danh sách chuyển đổi riêng cho từng thành phần.

### 4.4. Kiểm tra tài nguyên và tốc độ

Ước lượng:
- Dung lượng export sau nén và không nén.
- Thời gian đọc dữ liệu nguồn và ghi dữ liệu đích.
- Network throughput và giới hạn write/query.
- Disk tạm để lưu export file.
- Thời gian catch-up cho dữ liệu phát sinh trong lúc migration.
- Quota, request rate và batch size nếu đích là Cloud.

Với Cloud, batch nhỏ hơn có thể chậm hơn nhưng ít rủi ro timeout/rate-limit. Với self-hosted, batch quá lớn có thể làm tăng memory, write latency hoặc compaction pressure.

## 5. Ánh xạ data model giữa các thế hệ

### 5.1. InfluxDB 1.x sang 2.x

| InfluxDB 1.x | InfluxDB 2.x | Ý nghĩa |
| --- | --- | --- |
| Database + retention policy | Bucket | Một DBRP thường map tới một bucket |
| Measurement | Measurement | Tên measurement được giữ |
| Tag | Tag | Giữ tag key/value |
| Field | Field | Giữ field key/value/type nếu dữ liệu hợp lệ |
| Timestamp | Timestamp | Giữ thời điểm point |
| Database/retention query convention | DBRP mapping | Cho phép client v1 tiếp tục dùng tên DB/RP |

Một database có ba retention policy có thể cần ba bucket và ba DBRP mapping. Không gộp các retention policy nếu chúng có retention hoặc mục đích lưu trữ khác nhau mà chưa có quyết định rõ.

### 5.2. InfluxDB 1.x/2.x sang InfluxDB 3

InfluxDB 3 dùng database, table và columns:
- Database là vùng chứa dữ liệu, gần với bucket ở v2.
- Table tương ứng với measurement.
- Time, tag và field trở thành các cột trong table.
- Tag vẫn là chiều phân loại series; field là giá trị đo.
- Retention được cấu hình theo database/product, không còn là nhiều retention policy trong cùng database như v1.

Với InfluxDB Clustered, database có thể đặt tên theo dạng `db-name/rp-name` để giữ quy ước DBRP cho InfluxQL compatibility. Tài liệu Clustered hướng dẫn tạo một database cho mỗi cặp database/retention policy của v1. Với Serverless, có thể dùng bucket name tương ứng để giữ mapping logic, nhưng phải chọn retention period được gói dịch vụ hỗ trợ.

### 5.3. Không mất retention khi chỉ chuyển line protocol

Line protocol không chứa retention policy. Khi import, dữ liệu được ghi vào database/bucket đích và chịu retention của đích. Nếu v1 có:
- `autogen` giữ vô hạn.
- `last_30d` giữ 30 ngày.
- `archive_1y` giữ một năm.

thì phải tạo các đích phù hợp và chọn retention tương ứng trước khi nạp dữ liệu. Nếu ghi tất cả vào một bucket vô hạn, bạn đã thay đổi chính sách lưu trữ dù count ban đầu có thể đúng.

## 6. Kiểm tra schema trước khi chuyển sang InfluxDB 3

### 6.1. Tag và field không được trùng tên

TSM có thể cho phép một measurement có tag key và field key trùng tên. InfluxDB 3 không hỗ trợ tên cột trùng giữa tag và field trong cùng table.

Ví dụ nguồn có line protocol:

~~~text
home,room=Kitchen,temp=F co=0i,hum=56.6,temp=71.0 1672531200000000000
~~~

Ở đây `temp` vừa là tag vừa là field. Cần đổi một tên, ví dụ:

~~~text
home,room=Kitchen,tempScale=F co=0i,hum=56.6,temp=71.0 1672531200000000000
~~~

Có thể sửa dữ liệu nguồn trước export, biến đổi file line protocol có kiểm soát, hoặc dùng Flux `rename()` khi query-and-write từ Cloud TSM. Chọn một quy tắc duy nhất và cập nhật dashboard/query/client phụ thuộc tag cũ.

### 6.2. Giới hạn số cột theo sản phẩm

Các sản phẩm InfluxDB 3 có giới hạn schema khác nhau:
- Cloud Serverless: tài liệu migration nêu tối đa mặc định 200 columns cho một measurement.
- Clustered và Cloud Dedicated: tài liệu migration nêu tối đa mặc định 250 columns cho một measurement.
- Core/Enterprise: kiểm tra giới hạn theo release và cấu hình database đang dùng; không suy ra giới hạn của Serverless hay Clustered áp dụng nguyên xi.

Tổng cột bao gồm time, tag và field. Nếu vượt giới hạn, tách nhóm field thành các measurement/table có ý nghĩa. Không chỉ tăng limit để giữ nguyên schema nếu điều đó làm query kém hiệu quả.

### 6.3. Kiểm tra field type

Một field key phải có kiểu dữ liệu phù hợp trong phạm vi schema. Ví dụ `temperature` có lúc là float, có lúc là string `"unknown"` sẽ gây lỗi hoặc cần chuẩn hóa. Trước migration:
- Tìm type conflict giữa shard hoặc producer.
- Chuẩn hóa integer, float, boolean và string.
- Giữ suffix integer `i` khi line protocol cần biểu diễn integer.
- Kiểm tra ký tự escape trong measurement, tag, field và string.
- Không biến số đo thành string chỉ để import vượt qua lỗi type.

### 6.4. Kiểm tra tag cardinality và tên

Dù InfluxDB 3 xử lý cardinality khác TSM, schema vẫn cần nhất quán. Tránh đổi tag key tùy tiện giữa các site. Nếu phải đổi tên, cập nhật filter và query sau migration. Không chuyển một field đo liên tục thành tag chỉ để query dễ hơn; điều đó thay đổi semantics và schema.

## 7. Định dạng line protocol và timestamp precision

### 7.1. Cấu trúc point

Line protocol có dạng:

~~~text
measurement,tag_key=tag_value field_key=field_value timestamp
~~~

Ví dụ:

~~~text
temperature,site=plant-01,sensor=s-001 value=24.7,quality=0.98 1735689600000000000
~~~

Line protocol mang:
- Measurement.
- Tag set.
- Field set.
- Timestamp (nếu có).

Một dòng là một point logic. Khi export/import, giữ nguyên các thành phần trên trừ khi đã có kế hoạch biến đổi schema.

### 7.2. Timestamp precision phải khớp

Các API write có thể nhận timestamp ở ns, us, ms hoặc s. Nếu file chứa nanoseconds nhưng API được gọi với `precision=s`, timestamp sẽ bị hiểu sai theo bậc độ lớn. Kết quả có thể rơi vào thời gian rất xa hoặc bị từ chối.

Quy tắc:
1. Xác định precision của timestamp trong export file.
2. Đặt precision rõ trên lệnh/API import.
3. Dùng UTC/RFC3339 cho các tham số start/end.
4. Kiểm tra first/last timestamp sau import.
5. Không tự nhân/chia timestamp nếu không biết precision ban đầu.

Trong các ví dụ line protocol từ `influx_inspect export`, timestamp được xuất theo định dạng nanosecond. Với InfluxDB 3 compatibility `/api/v2/write`, đặt `precision=ns` nếu file mang nanoseconds.

### 7.3. Khoảng thời gian và ranh giới batch

Khi chia lịch sử thành các batch, định nghĩa ranh giới rõ ràng, ví dụ:

- Batch A: từ 00:00 ngày 1 đến trước 00:00 ngày 2.
- Batch B: từ 00:00 ngày 2 đến trước 00:00 ngày 3.

Nếu công cụ export dùng `-end` thay vì `-stop`, kiểm tra semantics của phiên bản đang chạy và so sánh count tại timestamp biên. Không để một point bị bỏ sót hoặc nạp hai lần vì hai batch hiểu ranh giới khác nhau.

Việc ghi lặp cùng measurement + tag set + timestamp có thể merge/ghi đè field thay vì tạo point mới. Điều này không bảo đảm migration đúng: dữ liệu có thể bị overwrite nếu hai batch chứa field values khác nhau. Dùng watermark, manifest và đối chiếu theo từng batch.

## 8. InfluxDB 1.x sang InfluxDB OSS 2.x

Có hai cách chính: upgrade tại chỗ và export/import thủ công.

### 8.1. Cách A — `influxd upgrade` tại chỗ

`influxd upgrade` chuyển instance InfluxDB 1.x sang InfluxDB OSS 2.x bằng cách sao chép database và retention policy sang bucket. Luôn backup trước, kiểm tra dung lượng đích và chạy theo hướng dẫn của đúng release.

Ví dụ:

~~~bash
influxd upgrade \
  --v1-dir /var/lib/influxdb \
  --engine-path /var/lib/influxdbv2/engine \
  --bolt-path /var/lib/influxdbv2/influxd.bolt \
  --org platform \
  --username admin \
  --password "$ADMIN_PASSWORD" \
  --token "$OPERATOR_TOKEN"
~~~

`--v1-dir` trỏ tới thư mục nguồn chứa `meta`, `data`, `wal`. `--engine-path` và `--bolt-path` chỉ định đường dẫn dữ liệu và metadata của v2. Không dùng `--overwrite-existing-v2` nếu chưa hiểu rõ dữ liệu đích hiện có sẽ bị thay thế như thế nào.

Sau upgrade:
- Kiểm tra bucket đã tạo.
- Kiểm tra DBRP mappings nếu client v1 tiếp tục truy cập theo DB/RP.
- Kiểm tra token và authorization.
- Kiểm tra cấu hình 1.x không còn tương đương trong v2.
- Chuyển continuous queries sang tasks theo hướng dẫn.
- Chạy lại query InfluxQL/Flux và dashboard.

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Nếu đang giữ token plaintext từ hệ cũ, lưu an toàn các token còn cần trước khi khởi động phiên bản mới; token đã hash trên disk không thể khôi phục lại chuỗi plaintext. Sau upgrade, kiểm tra authorization và tạo token mới nếu cần.

### 8.2. Cấu hình DBRP mapping

DBRP mapping gắn một cặp database/retention policy của v1 với bucket của v2. Ví dụ:

~~~bash
influx v1 dbrp create \
  --db telemetry \
  --rp autogen \
  --bucket-id "$BUCKET_ID" \
  --default

influx v1 dbrp list
~~~

Nếu database có nhiều retention policy, tạo mapping cho từng cặp và chỉ đánh dấu default cho retention policy mặc định phù hợp. Bucket có thể đặt tên theo convention `db-name/rp-name` để dễ nhận biết.

### 8.3. Cách B — Export/import thủ công

Xuất từng DBRP riêng để dễ map:

~~~bash
influx_inspect export \
  -database telemetry \
  -retention autogen \
  -out telemetry_autogen.lp \
  -lponly
~~~

Tạo bucket tương ứng ở v2, sau đó import:

~~~bash
influx write \
  --bucket telemetry/autogen \
  --file telemetry_autogen.lp
~~~

Lặp lại cho mỗi DBRP. Nếu dữ liệu lớn, xuất theo time range bằng tham số `-start` và `-end` ở định dạng RFC3339, hoặc chia file theo database/retention. Khi dùng gzip, xác nhận CLI hỗ trợ compression tương ứng và truyền đúng tùy chọn khi import.

`-lponly` bỏ DDL và DML context khỏi file; vì vậy database/bucket, retention và DBRP phải được tạo riêng trước khi write.

### 8.4. Khi nào chọn cách nào?

| Tình huống | Lựa chọn |
| --- | --- |
| Chuyển một instance v1 OSS sang v2 OSS cùng môi trường | `influxd upgrade` nếu tương thích |
| Cần đổi tên, lọc hoặc tách dữ liệu trước khi nạp | Export/import line protocol |
| Chuyển từng DBRP sang bucket khác nhau | Export/import thủ công |
| Chuyển lên Cloud hoặc máy chủ khác | Export/import theo tài liệu dịch vụ |
| Cần rollback độc lập, kiểm tra song song | Export/import sang đích mới, giữ nguồn nguyên trạng |

## 9. InfluxDB OSS 2.x sang InfluxDB OSS 2.x hoặc Cloud TSM

### 9.1. Xuất bucket bằng `influxd inspect export-lp`

Trên máy chủ OSS v2, lấy bucket ID:

~~~bash
influx bucket list --active-config oss
~~~

Xuất bucket thành line protocol:

~~~bash
influxd inspect export-lp \
  --bucket-id "$BUCKET_ID" \
  --engine-path /var/lib/influxdbv2/engine \
  --compress \
  --output-path telemetry.lp.gzip
~~~

Có thể thêm `--start` và `--end` để xuất từng khoảng thời gian. `--engine-path` phải trỏ tới engine path thực tế của instance. Lệnh export này đọc dữ liệu từ engine; nó không xuất user, token, task, dashboard hay cấu hình server.

### 9.2. Import sang bucket đích

~~~bash
influx write \
  --active-config target \
  --bucket telemetry \
  --file telemetry.lp.gzip \
  --compression gzip
~~~

Với Cloud TSM, theo dõi write rate limit và batch size. Có thể thêm `--rate-limit`:

~~~bash
influx write \
  --active-config target \
  --bucket telemetry \
  --file telemetry.lp.gzip \
  --compression gzip \
  --rate-limit "5MB/5min"
~~~

Rate limit cần phù hợp plan/quota và lưu lượng ghi đang chạy. Nén giảm băng thông mạng nhưng một số quota Data In tính theo payload line protocol không nén; không suy ra dung lượng nén là mức quota thực tế.

### 9.3. Export qua stdout và import qua stdin

Nếu dung lượng file tạm hoặc workflow cho phép, có thể nối export và import qua pipe:

~~~bash
influxd inspect export-lp \
  --bucket-id "$BUCKET_ID" \
  --engine-path /var/lib/influxdbv2/engine \
  --compress \
  --output-path - |
influx write \
  --active-config target \
  --bucket telemetry \
  --compression gzip \
  --rate-limit "5MB/5min"
~~~

Chỉ dùng pipe khi đã xác minh hai CLI và compression settings tương thích. Với migration lớn, file trung gian có checksum và manifest thường dễ retry, kiểm toán và chạy lại hơn.

## 10. InfluxDB 1.x sang InfluxDB 3 Core/Enterprise/Clustered

### 10.1. Export từ nguồn 1.x

Dùng `influx_inspect export` và chọn từng DB/RP:

~~~bash
influx_inspect export \
  -lponly \
  -database telemetry \
  -retention autogen \
  -out telemetry_autogen.lp
~~~

Nếu thư mục data/WAL không ở mặc định, chỉ định `-datadir` và `-waldir`. Với file lớn, thêm `-compress`. Có thể giới hạn theo RFC3339 bằng `-start` và `-end` để tạo các phần lịch sử.

### 10.2. Tạo database và token ở đích

Với InfluxDB 3 Core/Enterprise, tạo database và token có quyền write trước khi import. Database đích là nơi chứa các table/measurement. Với InfluxDB Clustered, dùng `influxctl database create` và `influxctl token create`; tài liệu Clustered không hỗ trợ chính thức dùng CLI `influx` v2 để quản trị cluster.

Ví dụ tạo database/token trên Clustered:

~~~bash
influxctl database create --retention-period 365d telemetry/autogen

influxctl token create \
  --write-database telemetry/autogen \
  "Migration writer"
~~~

Retention period ở đích là một quyết định riêng; line protocol không mang theo retention policy của nguồn.

### 10.3. Nạp line protocol qua v2-compatible API

Với InfluxDB 3 Core/Enterprise, endpoint `/api/v2/write` nhận line protocol theo compatibility API. Ví dụ:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v2/write?bucket=telemetry&precision=ns" \
  --header "Authorization: Bearer $DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @telemetry_autogen.lp
~~~

`bucket` trong endpoint compatibility được ánh xạ thành database name ở InfluxDB 3. Nếu dùng Clustered, thay host/port bằng endpoint cluster và token do `influxctl` tạo. Có thể dùng `/write?db=...` nếu giữ client v1-compatible. Đối với workload mới, ưu tiên native v3 write API; ở migration, chọn endpoint tương thích với công cụ đang dùng.

Các compatibility endpoints của InfluxDB 3 có hành vi riêng: `/api/v2/write` và `/write` là all-or-nothing cho một batch; nếu một line không hợp lệ, toàn batch có thể bị từ chối. Hãy chia batch, kiểm tra lỗi và sửa schema trước khi nạp lại.

### 10.4. Giới hạn schema của InfluxDB 3

Trước khi export, xử lý:
- Tag key và field key trùng tên trong cùng measurement.
- Measurement vượt column limit của sản phẩm đích.
- Field type conflict.
- Tên measurement/table và tag không phù hợp naming policy.
- Query phụ thuộc vào tag đã đổi tên.

Tài liệu migration hiện hành nêu 200 columns cho Cloud Serverless và 250 columns mặc định cho Clustered/Cloud Dedicated. Với Core/Enterprise, kiểm tra release/cấu hình thực tế. Không lấy giới hạn của một dịch vụ Cloud áp dụng cho tất cả edition.

## 11. InfluxDB OSS 2.x sang InfluxDB 3

### 11.1. OSS v2 self-hosted sang Core/Enterprise

Dùng `influxd inspect export-lp` để xuất theo bucket ID và engine path:

~~~bash
influxd inspect export-lp \
  --bucket-id "$BUCKET_ID" \
  --engine-path /var/lib/influxdbv2/engine \
  --start 2025-01-01T00:00:00Z \
  --end 2025-02-01T00:00:00Z \
  --compress \
  --output-path telemetry_jan.lp.gzip
~~~

Sau đó import vào database v3 bằng `/api/v2/write` hoặc `/api/v3/write_lp` theo target và client. Với API v2 compatibility, đặt `precision=ns` khi file chứa nanoseconds. Chia lịch sử thành các time slice và lưu manifest để retry từng slice.

### 11.2. Cloud TSM sang Cloud Serverless

Cloud TSM là nguồn TSM; Cloud Serverless là đích v3. Tài liệu hướng dẫn query nguồn bằng Flux theo time batch rồi write sang bucket đích. Một migration task có thể:
1. Đọc batch range kế tiếp từ metadata.
2. Query source bucket trong khoảng đó.
3. Ghi kết quả sang destination bucket.
4. Ghi metadata về batch đã hoàn tất.
5. Lặp lại cho tới `migration.stop`.

Ví dụ minh họa một batch:

~~~flux
from(bucket: "legacy_telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> to(
        host: "https://cloud2.influxdata.com",
        org: "target-org",
        bucket: "telemetry",
        token: secrets.get(key: "INFLUXDB_SERVERLESS_TOKEN"),
    )
~~~

Đây là một batch đơn để minh họa. Production migration cần task có metadata/progress để batch kế tiếp bắt đầu đúng watermark, xử lý batch rỗng và có thể retry. Không chạy lại cùng một batch với dữ liệu nguồn đã thay đổi mà không xác định chính sách ghi đè.

Tài liệu Cloud TSM khuyến nghị task interval 5 phút vì quota/rate limit được reset theo chu kỳ 5 phút. Batch interval phải dựa trên data density và response size; batch quá lớn có thể vượt quota hoặc query timeout. Bảo vệ token đích bằng secret store của nguồn, không nhúng token thật vào Flux script.

### 11.3. Cloud TSM sang Cloud Dedicated

Cloud Dedicated cũng dùng v3 storage engine nhưng là sản phẩm đích khác Serverless. Tài liệu migration hướng dẫn query nguồn TSM theo time batch rồi write sang database Dedicated. Cần kiểm tra schema limit của Dedicated, quota/rate limit, region, auth và retention trước khi chạy.

Không copy nguyên task cấu hình cho Serverless sang Dedicated mà chưa thay destination URL, organization/database, token và schema policy. Cloud Dedicated không hỗ trợ Flux làm ngôn ngữ query ứng dụng; Flux task ở nguồn TSM chỉ là công cụ đọc/đẩy dữ liệu trong quá trình migration.

### 11.4. API compatibility không thay thế data migration

InfluxDB 3 có:
- `/write`: v1-compatible write endpoint.
- `/api/v2/write`: v2-compatible write endpoint.
- `/query`: v1-compatible InfluxQL query API.

Các endpoint giúp client library và ứng dụng cũ tiếp tục gửi/đọc dữ liệu theo API tương thích. Chúng không tự sao chép lịch sử, user, token, bucket, dashboard hoặc task từ instance cũ. Để chuyển lịch sử, vẫn cần export/import hoặc query-and-write theo batch.

## 12. Chuyển query, task và thành phần vận hành

### 12.1. InfluxQL

InfluxDB 1.x và 2.x có thể dùng InfluxQL. InfluxDB 3 tiếp tục hỗ trợ InfluxQL qua API tương thích, nhưng cần kiểm tra các hàm, retention policy syntax và DBRP mapping cụ thể.

Không giả định mọi query InfluxQL phức tạp chạy giống hệt giữa các engine. Chạy regression suite trên target và so sánh output.

### 12.2. Flux

InfluxDB OSS 2.x dùng Flux cho query, task và một số alert workflow. Flux hiện ở chế độ maintenance; InfluxDB 3 không hỗ trợ Flux chính thức trên các sản phẩm v3. Một số Flux query có thể chạy trong một số bối cảnh compatibility nhưng không được coi là supported/optimized.

Nếu target là v3:
- Chuyển truy vấn dashboard sang SQL hoặc InfluxQL.
- Viết lại Flux task thành SQL query, scheduled job hoặc Processing Engine workflow phù hợp edition.
- Viết lại alert/check, notification và downsampling logic.
- Kiểm tra aggregate, window boundary, null handling và timezone.

### 12.3. Continuous queries và downsampling

Trong v1, continuous query (CQ) có thể tạo dữ liệu downsampled theo retention policy. Khi lên v2, chuyển CQ sang task theo tài liệu. Khi lên v3, thiết kế lại bằng cơ chế processing/scheduling được target hỗ trợ.

Không chỉ copy dữ liệu raw rồi quên dữ liệu aggregate đã có. Nếu downstream dashboard đang đọc measurement downsampled, cần migrate dữ liệu đó hoặc tính lại từ raw data và xác minh kết quả.

### 12.4. Telegraf, client và dashboard

- Thay URL/port, token, bucket/database và output plugin theo target.
- Kiểm tra timestamp precision và gzip.
- Tạo lại datasource và dashboard.
- Cập nhật task schedule, alert route, notification endpoint.
- Cấp quyền tối thiểu cho service account.
- Xác nhận app không còn ghi vào nguồn sau cutover.

Compatibility API giúp giảm thay đổi code write/query, nhưng không đảm bảo mọi dashboard, Flux function, auth flow hay control-plane resource tương thích.

## 13. Chiến lược migration ít downtime

### 13.1. Full load và delta load

Một quy trình phổ biến:

1. Chọn watermark `T0`.
2. Export/import toàn bộ lịch sử đến `T0`.
3. Trong khi import, giữ nguồn tiếp tục nhận write hoặc dual-write sang đích.
4. Nạp phần delta sau `T0`.
5. Đối chiếu count/time range và truy vấn.
6. Dừng write vào nguồn tại `T1`.
7. Nạp delta cuối đến `T1`.
8. Chuyển ứng dụng sang target.
9. Giữ nguồn ở chế độ read-only trong thời gian rollback.

Nếu không có khả năng dual-write, chọn maintenance window, dừng producer, hoàn tất export/import, xác minh rồi mới mở lại producer trên target.

### 13.2. Idempotency và duplicate

Khi retry batch:
- Giữ nguyên timestamp, measurement và tag set.
- Giữ cùng field values nếu ghi lại point đã tồn tại.
- Lưu manifest theo file/time range và trạng thái import.
- Không để hai job ghi cùng series key/timestamp với dữ liệu khác nhau.
- Nếu có correction/upsert, xác định nguồn nào là authoritative và thứ tự replay.

Một batch import được chạy lại có thể không làm tăng point count, nhưng vẫn có thể overwrite giá trị đã được sửa ở đích. Idempotent về khóa point không đồng nghĩa idempotent về business state.

### 13.3. Rollback

Giữ nguồn cũ cho đến khi:
- Đích đã qua smoke test và tải thực tế.
- Dashboard, alert và ứng dụng quan trọng đã chạy.
- Dữ liệu sau cutover có thể truy vấn.
- Đã có backup riêng của target.

Nếu phải rollback, xác định dữ liệu phát sinh trong thời gian target hoạt động sẽ được đưa trở lại nguồn như thế nào. Không chuyển traffic về nguồn rồi bỏ quên các write chỉ tồn tại ở target.

## 14. Xác minh dữ liệu sau import

### 14.1. So sánh cùng phạm vi

Đối chiếu theo:
- Measurement/table.
- Field đại diện và field quan trọng.
- Tag filters.
- UTC start/end.
- Source watermark và target watermark.

Không so sánh toàn bộ source hiện tại với target được export từ một cutoff cũ.

### 14.2. Kiểm tra count và time coverage

- Đếm field values theo measurement.
- Chọn field đại diện luôn có trên mỗi point nếu muốn ước lượng point count trong TSM.
- Đếm theo giờ/ngày và theo tag quan trọng.
- So sánh timestamp đầu/cuối.
- Kiểm tra gap ở giữa, không chỉ first/last.

Với InfluxDB 3 SQL, `COUNT(*)` đếm row trong table; với TSM, `COUNT(field)` đếm field values. Không dùng hai đại lượng khác nhau để kết luận dữ liệu bị mất.

### 14.3. So sánh aggregate và sample

Chạy:
- `MIN`, `MAX`, `MEAN`, `SUM` khi field phù hợp.
- Query theo site/sensor/host.
- Sample record ở đầu, giữa, cuối.
- Query dashboard/API thực tế.
- Query với token của service account thật.

Nếu count bằng nhau nhưng aggregate khác, kiểm tra type conversion, duplicate point, tag mapping và overwrite.

### 14.4. Kiểm tra metadata đích

- Bucket/database và retention đúng.
- Measurement/table và column schema đầy đủ.
- Token có quyền read/write đúng.
- DBRP mapping đúng nếu cần client v1.
- Telegraf output và client URL đã cập nhật.
- Task, dashboard, alert và scheduled job đã được tạo lại.

## 15. Ví dụ thực hành: chuyển InfluxDB 1.x sang InfluxDB 2.x

### 15.1. Nguồn và mục tiêu

Nguồn:
- InfluxDB OSS 1.8.
- Database `factory`.
- Retention policy `autogen` và `archive_1y`.
- Measurement `temperature`, `pressure`.
- Client hiện tại dùng InfluxQL.

Đích:
- InfluxDB OSS 2.10.
- Tạo bucket `factory/autogen` và `factory/archive_1y`.
- Giữ khả năng client v1 truy vấn bằng DBRP mapping.

### 15.2. Export từng DBRP

~~~bash
influx_inspect export \
  -lponly \
  -database factory \
  -retention autogen \
  -out factory_autogen.lp

influx_inspect export \
  -lponly \
  -database factory \
  -retention archive_1y \
  -out factory_archive_1y.lp
~~~

Ghi checksum, kích thước và số dòng của từng file. Giữ bản export gốc bất biến để retry.

### 15.3. Tạo bucket và import

~~~bash
influx bucket create --name factory/autogen
influx bucket create --name factory/archive_1y

influx write \
  --bucket factory/autogen \
  --file factory_autogen.lp

influx write \
  --bucket factory/archive_1y \
  --file factory_archive_1y.lp
~~~

Sau khi tạo bucket, lấy bucket ID và tạo DBRP mapping cho client v1:

~~~bash
influx v1 dbrp create \
  --db factory \
  --rp autogen \
  --bucket-id "$AUTOGEN_BUCKET_ID" \
  --default

influx v1 dbrp create \
  --db factory \
  --rp archive_1y \
  --bucket-id "$ARCHIVE_BUCKET_ID"
~~~

### 15.4. Xác minh và cutover

- Query mỗi bucket bằng Flux.
- Query InfluxQL qua DBRP mapping.
- So sánh count và timestamp theo từng measurement.
- Chạy dashboard và alert.
- Chuyển Telegraf/client sang endpoint v2.
- Giữ instance 1.8 read-only trong cửa sổ rollback.

Nếu target là InfluxDB 3 thay vì v2, không dùng `influx bucket create` hay DBRP mapping v2 như ví dụ này. Tạo database/token v3 và dùng API write tương thích hoặc native v3 theo hướng dẫn target.

## 16. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Import trả type conflict | Một field có nhiều kiểu ở nguồn | Chuẩn hóa type trước export hoặc tách measurement |
| Dữ liệu nằm sai năm | Timestamp precision không khớp | Xác nhận ns/us/ms/s và đặt precision rõ |
| Import thành công nhưng query cũ rỗng | Bucket/database hoặc DBRP mapping sai | Kiểm tra mapping và target query |
| Thiếu measurement | Chỉ export một DB/RP hoặc một bucket | So sánh inventory và export từng phạm vi còn thiếu |
| Dữ liệu ngoài retention dự kiến biến mất | Target retention ngắn hơn nguồn | Điều chỉnh retention trước import hoặc lưu vào database riêng |
| Cloud import bị 429/too many requests | Batch lớn hoặc rate limit | Giảm batch interval, đặt rate limit và retry có backoff |
| Cloud task timeout | Batch query quá dài hoặc dữ liệu quá dày | Giảm time range mỗi batch, kiểm tra query timeout |
| v3 từ chối một batch LP | Một line sai schema khiến batch all-or-nothing | Chia batch, kiểm tra line lỗi, sửa schema rồi retry |
| v3 báo duplicate tag/field name | Tên cột trùng trong TSM source | Rename tag hoặc field trước import |
| v3 từ chối measurement quá nhiều cột | Vượt giới hạn sản phẩm đích | Tách nhóm field thành nhiều measurement |
| Flux query/task không chạy ở v3 | Flux không được hỗ trợ chính thức | Viết lại bằng SQL/InfluxQL và workflow target hỗ trợ |
| Count đúng nhưng giá trị khác | Overwrite, retry hoặc chuyển kiểu | So sánh sample point, field type và thứ tự ghi |
| Token 2.x không hoạt động sau upgrade | Token hashing hoặc auth mapping | Lưu plaintext token cần thiết trước upgrade; tạo token/authorization mới |
| Import bị ghi đè file export | Nhiều lần export dùng chung output path | Dùng file riêng theo DB/RP/time window |
| Clustered quản trị không đúng bằng CLI v2 | Dùng sai công cụ quản trị | Dùng `influxctl` và API được Clustered hỗ trợ |

## 17. Checklist trước, trong và sau migration

### Trước migration

- [ ] Xác nhận source/target product, edition, version và storage engine.
- [ ] Chọn upgrade tại chỗ hay export/import.
- [ ] Có backup nguồn và kế hoạch rollback.
- [ ] Inventory database/bucket, retention, measurement, tags, fields và time range.
- [ ] Kiểm tra schema conflict và target column limits.
- [ ] Xác định timestamp precision và UTC boundaries.
- [ ] Lập mapping DB/RP → bucket/database.
- [ ] Inventory CQ, Flux task, Kapacitor, dashboard, alert, token và client.
- [ ] Tính dung lượng export, batch size, network và quota.
- [ ] Tạo target database/bucket, retention và token.

### Trong migration

- [ ] Export theo phạm vi nhỏ có manifest.
- [ ] Ghi checksum, kích thước và trạng thái từng file/batch.
- [ ] Import theo đúng bucket/database.
- [ ] Dùng rate limit và retry/backoff khi cần.
- [ ] Theo dõi write errors, rejected lines, quota và backlog.
- [ ] Giữ watermark và tránh overlap không kiểm soát.
- [ ] Ghi lại các schema transformation đã áp dụng.

### Sau migration

- [ ] Count và time coverage khớp theo cutoff.
- [ ] Aggregate và sample records hợp lý.
- [ ] Query ứng dụng và dashboard hoạt động.
- [ ] Retention, task, alert và auth được cấu hình lại.
- [ ] Telegraf/client ghi đúng target.
- [ ] Đã cutover và theo dõi lỗi thực tế.
- [ ] Có biên bản nghiệm thu và người sở hữu xác nhận.
- [ ] Giữ nguồn cũ trong thời gian rollback được phê duyệt.

## 18. Bài tập tự kiểm tra

### Bài 1 — Backup hay export?

Vì sao backup/restore không phải lúc nào cũng là cách chuyển dữ liệu giữa v1, v2 và v3?

**Đáp án:** Backup/restore phụ thuộc định dạng và ma trận tương thích của sản phẩm. Export/import line protocol là cách chuyển point data giữa các thế hệ; metadata và cấu hình vẫn cần xử lý riêng.

### Bài 2 — DBRP

Một database v1 có ba retention policy cần bao nhiêu bucket nếu giữ nguyên phạm vi dữ liệu trong v2?

**Đáp án:** Thường là ba bucket, một bucket cho mỗi cặp database/retention policy.

### Bài 3 — `influxd upgrade`

`influxd upgrade` làm gì khi chuyển v1 sang v2?

**Đáp án:** Sao chép database và retention policy của v1 thành bucket của v2, đồng thời tạo cấu hình v2 theo các tùy chọn tương thích.

### Bài 4 — `-lponly`

Vì sao dùng `-lponly` khi xuất dữ liệu v1 để import sang hệ khác?

**Đáp án:** Để file chỉ chứa line protocol, không kèm DDL/DML context của InfluxQL. Database, retention và cấu hình đích được tạo riêng.

### Bài 5 — v2 export

Công cụ nào xuất bucket của InfluxDB OSS 2.x thành line protocol?

**Đáp án:** `influxd inspect export-lp`, dùng bucket ID và engine path.

### Bài 6 — Cloud batch

Vì sao Cloud TSM sang Serverless nên query/write theo time batch?

**Đáp án:** Toàn bộ dữ liệu có thể vượt quota hoặc rate limit. Batch theo thời gian cho phép kiểm soát dung lượng, retry và tiến độ.

### Bài 7 — Schema v3

Hai điều kiện schema cần kiểm tra trước khi chuyển TSM sang v3 là gì?

**Đáp án:** Không có tên tag và field trùng nhau; số cột trong measurement không vượt giới hạn của sản phẩm đích.

### Bài 8 — Flux

Có thể coi Flux task hiện tại tự động chạy trên mọi sản phẩm InfluxDB 3 không?

**Đáp án:** Không. Flux không được hỗ trợ chính thức trên các sản phẩm v3; cần chuyển query/task sang SQL, InfluxQL hoặc workflow được target hỗ trợ.

### Bài 9 — Timestamp

File chứa timestamp nanoseconds nhưng API import đặt `precision=s`. Rủi ro là gì?

**Đáp án:** Timestamp bị diễn giải sai theo giây, làm thời điểm dữ liệu sai lệch rất lớn.

### Bài 10 — Import retry

Vì sao chạy lại một file line protocol có thể ghi đè giá trị đã có?

**Đáp án:** Point cùng measurement, tag set và timestamp có thể merge/ghi đè field values. Retry chỉ an toàn nếu payload không làm thay đổi giá trị authoritative.

### Bài 11 — Cutover

Vì sao cần delta load cuối trước khi chuyển ứng dụng?

**Đáp án:** Để chuyển các write phát sinh sau watermark ban đầu, tránh target thiếu dữ liệu mới nhất.

### Bài 12 — Rollback

Sau khi ứng dụng đã ghi vào target, điều gì cần làm trước khi rollback về source?

**Đáp án:** Xác định và chuyển/đối chiếu các write chỉ có ở target; nếu không, rollback sẽ làm mất dữ liệu phát sinh sau cutover.

## 19. Ghi nhớ

- Upgrade tại chỗ, backup/restore và export/import là các thao tác khác nhau.
- InfluxDB 1.x có thể nâng cấp tại chỗ lên OSS 2.x bằng `influxd upgrade`; manual migration dùng `influx_inspect export -lponly` và `influx write`.
- Mỗi cặp database/retention policy của v1 thường cần một bucket riêng ở v2 nếu giữ nguyên retention scope.
- InfluxDB OSS 2.x xuất bucket bằng `influxd inspect export-lp`; Cloud TSM thường cần query-and-write theo batch.
- Line protocol giữ point data, không tự chuyển token, dashboard, task, CQ hay retention metadata.
- InfluxDB 3 hỗ trợ v1/v2 compatibility write APIs nhưng các API đó không tự di chuyển lịch sử.
- Kiểm tra duplicate tag/field name, column limits và field types trước khi ghi vào v3.
- Cloud Serverless có limit 200 columns; Clustered/Cloud Dedicated có limit mặc định 250 columns theo tài liệu migration hiện hành.
- Flux không được hỗ trợ chính thức trên InfluxDB 3; lập kế hoạch chuyển query/task sang SQL hoặc InfluxQL.
- Luôn giữ timestamp precision, UTC window, watermark, manifest và checksum.
- Chỉ cutover khi dữ liệu, query, auth, dashboard, task và ứng dụng đã được kiểm tra; giữ nguồn để rollback trong thời gian được phê duyệt.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v1 — Influx Inspect and influx_inspect export](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/)
2. [InfluxDB OSS v2 — Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/)
3. [InfluxDB OSS v2 — influxd upgrade command reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/upgrade/)
4. [InfluxDB OSS v2 — Migrate data and export/import buckets](https://docs.influxdata.com/influxdb/v2/migrate-data/)
5. [InfluxDB Cloud TSM — Upgrade from InfluxDB OSS 2.x to Cloud](https://docs.influxdata.com/influxdb/cloud/upgrade/v2-to-cloud/)
6. [InfluxDB 3 Core — Migrate from InfluxDB v1 or v2 and compatibility APIs](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/)
7. [InfluxDB 3 Core — Compatibility APIs and client libraries for line protocol writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)
8. [InfluxDB 3 Clustered — Migrate data from InfluxDB 1.x](https://docs.influxdata.com/influxdb3/clustered/guides/migrate-data/migrate-1x-to-clustered/)
9. [InfluxDB Cloud Serverless — Migrate data from InfluxDB 1.x](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/migrate-data/migrate-1x-to-serverless/)
10. [InfluxDB Cloud Serverless — Migrate data from TSM](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/migrate-data/migrate-tsm-to-serverless/)
11. [InfluxDB Cloud Serverless — Migration overview and schema restrictions](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/migrate-data/)
12. [InfluxDB Cloud Dedicated — Migrate data from Cloud TSM](https://docs.influxdata.com/influxdb3/cloud-dedicated/guides/migrate-data/migrate-tsm-to-cloud-dedicated/)
13. [InfluxDB 3 — Which InfluxDB 3 product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/)
14. [InfluxDB 3 Core — Write API and timestamp precision](https://docs.influxdata.com/influxdb3/core/write-data/)

*Các lệnh và giới hạn được gắn với tài liệu sản phẩm/phiên bản tương ứng. `influxd upgrade` là đường chuyển đổi v1→v2; không dùng như lệnh nâng cấp v1/v2→v3. Migration giữa TSM và v3 dùng export/import hoặc query-and-write theo batch. Giới hạn schema Cloud Serverless (200 columns) khác Clustered/Cloud Dedicated (250 columns mặc định); kiểm tra tài liệu đúng edition/release. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
