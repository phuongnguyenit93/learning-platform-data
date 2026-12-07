# Thu thập bản tái hiện tối thiểu và xác minh nguyên nhân sau sửa lỗi

Một lỗi InfluxDB chỉ được xử lý đáng tin cậy khi người khác có thể tái hiện nó bằng một bộ dữ liệu, cấu hình và thao tác nhỏ, đồng thời kết quả sau sửa có thể được kiểm tra độc lập. Ảnh chụp dashboard hoặc một dòng log thường chỉ mô tả triệu chứng; chúng chưa đủ chứng minh nguyên nhân.

Quy trình trong bài này áp dụng cho InfluxDB OSS 1.x và 2.x, cùng Telegraf 1.x. Các lệnh được ghi rõ phiên bản vì endpoint, xác thực, ngôn ngữ truy vấn và công cụ chẩn đoán khác nhau giữa các thế hệ. Trước khi chạy lệnh, xác định chính xác phiên bản máy chủ và client đang gặp lỗi.

## 1. Bản tái hiện tối thiểu là gì?

Bản tái hiện tối thiểu (minimal reproducible example, MRE) là tập nhỏ nhất gồm dữ liệu, cấu hình và thao tác vẫn làm lỗi xuất hiện với kết quả quan sát được. Một MRE tốt trả lời được năm câu hỏi:

1. Hệ thống và thành phần nào bị ảnh hưởng?
2. Điều kiện ban đầu nào cần có?
3. Những bước chính xác nào làm lỗi xuất hiện?
4. Kết quả thực tế khác kết quả mong đợi ở đâu?
5. Bằng chứng nào cho thấy lỗi xuất hiện lặp lại và biến mất sau khi sửa?

Mục tiêu là loại bỏ các yếu tố không liên quan. Ví dụ, nếu một điểm cảm biến không xuất hiện trong bucket, hãy thu hẹp từ toàn bộ pipeline Telegraf xuống một input, một processor, một output và một dòng line protocol. Nếu một truy vấn chậm, hãy cố định bucket, measurement, khoảng thời gian, tag filter và số series trước khi thay đổi cú pháp.

MRE không nhất thiết là bản sao dữ liệu production. Nó phải giữ được điều kiện gây lỗi như kiểu field, tag set, timestamp precision, retention, cardinality hoặc thứ tự request. Nếu bỏ một điều kiện làm lỗi biến mất, điều kiện đó có thể là một phần của nguyên nhân.

## 2. Ghi nhận sự cố trước khi thay đổi

Trước khi restart dịch vụ, sửa cấu hình hoặc xóa dữ liệu, lưu lại trạng thái ban đầu. Một lần restart có thể xóa dấu vết tạm thời, làm thay đổi cache hoặc khiến lỗi khó tái hiện hơn.

### 2.1. Phiếu thông tin tối thiểu

| Nhóm | Thông tin cần ghi |
|---|---|
| Thời điểm | Thời điểm bắt đầu lỗi, lần gần nhất hoạt động đúng, timezone và khoảng quan sát |
| Phạm vi | Một host hay toàn cụm; một measurement, bucket/database, dashboard hay mọi luồng ghi |
| Phiên bản | InfluxDB, Telegraf, CLI, plugin, client library, hệ điều hành và kiến trúc |
| Triệu chứng | Thông báo lỗi nguyên văn đã loại bỏ secret, HTTP status, request ID, log ID và tần suất |
| Mong đợi | Điểm dữ liệu hoặc kết quả truy vấn đúng phải trông như thế nào |
| Thực tế | Điểm nào thiếu, sai timestamp, sai field, sai tag, truy vấn chậm hay request bị từ chối |
| Thay đổi gần đây | Deploy, đổi token, config, plugin, retention, schema, DNS, firewall hoặc nâng cấp |
| Mức tái hiện | Luôn xảy ra, thỉnh thoảng, chỉ với một host, một batch hoặc một time range |

Không ghi token, mật khẩu, private key, cookie, URL có credential hoặc dữ liệu cảm biến nhạy cảm vào phiếu. Thay bằng placeholder ổn định như TOKEN_REDACTED; giữ nguyên tên option, kiểu dữ liệu, cấu trúc tag và quan hệ giữa các trường để bản tái hiện còn giá trị.

### 2.2. Xác định đúng phiên bản

Với InfluxDB 1.x:

~~~sh
influxd version
curl -i http://localhost:8086/ping
~~~

Header phản hồi của endpoint /ping có thể chứa X-Influxdb-Version. Dịch vụ 1.x thường ghi log vào systemd journal hoặc /var/log/influxdb tùy hệ điều hành và cách cài đặt.

Với InfluxDB OSS 2.x:

~~~sh
influxd version
curl -s http://localhost:8086/health
curl -s http://localhost:8086/ready
~~~

Trên 2.x, /health báo trạng thái sức khỏe của instance; /ready cho biết instance đã sẵn sàng nhận request hay còn đang khởi động. InfluxDB 2.10 trở lên có thể giới hạn chi tiết trong response khi bật hardening hoặc health-auth-mode. Không diễn giải một response đã bị ẩn thông tin như thể không có check lỗi.

Với Telegraf:

~~~sh
telegraf version
~~~

Ghi lại cả phiên bản plugin nếu plugin được cài ngoài. Cùng một tên plugin có thể có option hoặc hành vi khác giữa các bản Telegraf.

## 3. Chia pipeline thành các lớp để khoanh vùng

Đừng bắt đầu bằng việc thay đổi hàng loạt cấu hình. Xác định lỗi nằm ở đâu trong đường đi của dữ liệu:

~~~mermaid
flowchart LR
    A["Nguồn / thiết bị"] --> B["Telegraf input"]
    B --> C["Processor / aggregator"]
    C --> D["Telegraf output"]
    D --> E["HTTP / mạng / xác thực"]
    E --> F["InfluxDB write API"]
    F --> G["Bucket hoặc DB / RP"]
    G --> H["Query API"]
    H --> I["Dashboard / alert / ứng dụng"]
~~~

| Lớp | Câu hỏi chẩn đoán | Bằng chứng |
|---|---|---|
| Nguồn | Thiết bị hoặc endpoint nguồn có trả dữ liệu không? | Payload gốc, mã trạng thái, thời gian phản hồi |
| Input | Plugin có thu thập được metric không? | Kết quả Telegraf --test, log plugin |
| Processor/aggregator | Có đổi tên measurement, tag, field hoặc loại bỏ metric không? | So sánh metric trước và sau từng processor |
| Output | Telegraf gửi tới đúng host, organization, bucket hoặc database/RP không? | Cấu hình đã che secret, debug log, file output |
| Mạng/xác thực | DNS, TLS, proxy, firewall và token có hợp lệ không? | Kết quả kết nối, HTTP status, certificate và quyền |
| Write API | Máy chủ chấp nhận toàn bộ batch hay từ chối một phần? | Response status và body |
| Storage/schema | Điểm có được ghi vào đúng nơi, đúng kiểu và trong retention không? | Query đọc trực tiếp, schema và retention |
| Query | Câu truy vấn có lọc nhầm thời gian, tag, field hoặc bucket không? | Truy vấn tối giản, kết quả thô |
| Ứng dụng | Dashboard có dùng đúng datasource, timezone và biến không? | Request/query thực tế từ ứng dụng |

Nếu query trực tiếp trả đúng nhưng dashboard sai, tập trung vào datasource, template variable, timezone và cache dashboard. Nếu Telegraf tạo metric đúng nhưng write thất bại, tập trung vào output, HTTP và quyền. Nếu write trả thành công nhưng query rỗng, kiểm tra bucket/database, RP, timestamp và điều kiện truy vấn.

## 4. Tạo dữ liệu tái hiện nhỏ nhất

Line protocol là cách thuận tiện để loại bỏ thiết bị, plugin input và phần lớn pipeline Telegraf khỏi phép thử. Một dòng gồm measurement, tag set, field set và timestamp.

Ví dụ:

~~~text
sensor,device=sensor-07,site=plant-a temperature=21.4,quality=1i 1765000000000000000
~~~

Trong ví dụ:

- Measurement là sensor.
- Tags là device và site.
- Fields là temperature kiểu float và quality kiểu integer.
- Timestamp cuối dòng là Unix nanosecond.

Giữ nguyên kiểu field và timestamp của lỗi thật. Nếu sự cố chỉ xảy ra khi một field đổi từ float sang integer, một MRE chỉ có float sẽ không tái hiện được schema conflict. Nếu lỗi liên quan đến tag cardinality, hãy giữ số lượng series đại diện đủ để tái hiện ngưỡng; một series đơn lẻ không thể mô phỏng vấn đề cardinality.

### 4.1. Ghi thử vào InfluxDB OSS 2.x

Tạo file **repro.lp** chỉ chứa một vài dòng cần thiết, sau đó gửi trực tiếp đến write API:

~~~sh
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=my-org&bucket=debug-repro&precision=ns" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --data-binary @repro.lp
~~~

Thay organization, bucket và token bằng giá trị kiểm thử. Token phải có quyền ghi vào bucket. Dùng --data-binary để giữ nguyên newline và nội dung file. Nếu cần tái hiện lỗi với batch, bắt đầu bằng một dòng rồi tăng dần kích thước batch cho đến khi lỗi xuất hiện.

### 4.2. Ghi thử vào InfluxDB 1.x

Với InfluxDB 1.x, endpoint ghi là /write; database và retention policy được chỉ định qua query parameters:

~~~sh
curl -i --request POST \
  "http://localhost:8086/write?db=debug_repro&rp=autogen&precision=ns" \
  --data-binary @repro.lp
~~~

Nếu xác thực bật, thêm cơ chế xác thực đúng với cấu hình máy chủ. Không lấy cú pháp token của API 2.x áp dụng nguyên xi cho endpoint 1.x.

### 4.3. Đọc lại chính điểm vừa ghi

Với 2.x, dùng một truy vấn Flux nhỏ, giới hạn bucket, measurement, field và time range:

~~~flux
from(bucket: "debug-repro")
    |> range(start: 2025-12-06T00:00:00Z, stop: 2025-12-07T00:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature" and
        r.device == "sensor-07")
~~~

Điều chỉnh khoảng thời gian để bao gồm timestamp của điểm thử. Với InfluxQL 1.x:

~~~sql
SELECT "temperature", "quality"
FROM "debug_repro"."autogen"."sensor"
WHERE "device" = 'sensor-07'
  AND "site" = 'plant-a'
  AND time >= '2025-12-06T00:00:00Z'
  AND time < '2025-12-07T00:00:00Z'
LIMIT 10
~~~

Nếu query trực tiếp tìm thấy điểm nhưng ứng dụng không thấy, dữ liệu đã đi qua write path; tiếp tục kiểm tra query của ứng dụng, quyền đọc và datasource. Nếu query trực tiếp cũng không thấy, quay lại write response và xác minh bucket hoặc database/RP.

## 5. Đọc HTTP response trước khi suy đoán

InfluxDB OSS 2.x trả trạng thái cuối cùng của write request. Một HTTP 204 có nghĩa toàn bộ dữ liệu trong request đã được ghi. HTTP 422 có nghĩa một phần hoặc toàn bộ điểm bị từ chối; các điểm không bị từ chối vẫn có thể đã được ghi và truy vấn được. Vì vậy, không retry mù toàn bộ batch khi chưa đọc response body.

| HTTP status | Ý nghĩa thường gặp với write API 2.x | Việc cần kiểm tra |
|---|---|---|
| 204 | Toàn bộ request đã được ghi | Kiểm tra query, bucket, time range nếu không nhìn thấy dữ liệu |
| 400 | Request hoặc line protocol sai cú pháp; toàn bộ batch bị từ chối | Đọc dòng lỗi đầu tiên và kiểm tra escape, comma, space, newline |
| 401 | Header token thiếu/sai hoặc token không có quyền ghi | Kiểm tra scheme Token, token và quyền bucket/organization |
| 404 | Organization hoặc bucket không tồn tại | Xác nhận tên và ID tài nguyên đích |
| 413 | Request quá lớn; toàn bộ request bị từ chối | Giảm batch size, kiểm tra proxy và giới hạn HTTP |
| 422 | Dữ liệu hợp cú pháp nhưng một số điểm sai ngữ nghĩa | Đọc message, partial write, schema conflict và retention |
| 500 | Lỗi nội bộ máy chủ | Đối chiếu log cùng thời điểm, request ID và tải hệ thống |
| 503 | Máy chủ tạm thời không nhận write | Đọc Retry-After, kiểm tra readiness và retry có backoff |

Body của 422 có thể mô tả số điểm bị dropped, field gây conflict hoặc điểm nằm ngoài retention policy. Các nguyên nhân phổ biến khiến điểm bị từ chối là lỗi parse line protocol, timestamp không hợp lệ, schema conflict và retention violation.

### 5.1. Thu hẹp batch bị lỗi

Nếu batch 1.000 dòng trả 422:

1. Lưu nguyên file batch và response body.
2. Thử một dòng đại diện để xác nhận endpoint và quyền.
3. Chia batch lỗi thành hai nửa, gửi riêng từng nửa.
4. Tiếp tục chia nửa bị lỗi cho đến khi tìm được dòng hoặc nhóm dòng gây lỗi.
5. So sánh dòng lỗi với dòng thành công: measurement, tag set, field type, timestamp và retention.

Đây là cách chia đôi để cô lập đầu vào lỗi. Chỉ dùng trong bucket kiểm thử hoặc sau khi hiểu rõ ảnh hưởng vì write API có thể ghi thành công một phần của batch. Tránh dùng các dòng có cùng series và timestamp trong phép thử chia batch nếu việc ghi trùng có thể làm thay đổi field đã tồn tại.

### 5.2. Các lỗi dữ liệu thường gặp

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| Parse error tại một dòng | Escape dấu phẩy, dấu cách, dấu bằng, dấu nháy hoặc newline sai |
| Field type conflict | Cùng measurement/series có field key từng được ghi bằng kiểu khác |
| Điểm bị loại vì retention | Timestamp cũ hơn hoặc nằm ngoài giới hạn lưu của bucket/RP |
| Điểm lệch xa hiện tại | Precision khai báo không khớp đơn vị timestamp |
| Query không thấy nhưng write 204 | Query trỏ nhầm bucket/DB/RP, time range sai hoặc filter tag/field sai |
| Một phần batch mất | 422 partial write; chỉ các điểm hợp lệ được ghi |

Với InfluxDB 1.x, một số kiểu field có thể khác nhau giữa các shard, làm truy vấn trên khoảng thời gian dài trả lỗi hoặc kết quả không nhất quán. Khi đó, thu hẹp time range theo shard và kiểm tra field type ở từng khoảng trước khi kết luận dữ liệu đã mất.

## 6. Tái hiện sự cố ở Telegraf

Telegraf có thể thu thập đúng nhưng biến đổi metric hoặc ghi sai output. Dùng chế độ chạy theo từng bước để xác định ranh giới.

### 6.1. Kiểm tra input, processor và aggregator

~~~sh
telegraf --config telegraf.conf --test
~~~

Chế độ --test chạy input, processor và aggregator một lần rồi in metric ra stdout; nó không chạy output nên không ghi dữ liệu vào InfluxDB. Với service input chờ dữ liệu đẩy vào, dùng --test-wait để cho plugin thời gian nhận payload:

~~~sh
telegraf --config telegraf.conf --test --test-wait 10
~~~

Nếu output metric sai ngay trong --test, vấn đề nằm ở nguồn, input, processor hoặc aggregator. Bỏ từng processor khỏi bản sao cấu hình để tìm bước làm mất hoặc đổi dữ liệu. Không sửa file cấu hình production trong khi đang thu thập bằng chứng.

### 6.2. Kiểm tra output và kết nối

Sau khi metric trong --test đúng, chạy toàn bộ pipeline một lần:

~~~sh
telegraf --config telegraf.conf --once
~~~

Khác với --test, --once chạy cả output và ghi vào đích đã cấu hình. Chỉ chạy trên dữ liệu thử hoặc đích an toàn nếu plugin có thể ghi dữ liệu production.

Nếu --test hiển thị metric đúng nhưng InfluxDB không nhận được, thêm output file vào bản cấu hình tái hiện:

~~~toml
[[outputs.file]]
  files = ["stdout"]
~~~

File output cho thấy chính xác metric sau input/processor/aggregator mà Telegraf gửi đi. So sánh line protocol này với file repro.lp ghi trực tiếp bằng curl. Nếu file output đúng nhưng output InfluxDB lỗi, tập trung vào URL, token, bucket/database, TLS, proxy và quyền.

### 6.3. Bật debug có thời hạn

Có thể bật debug ở bảng agent:

~~~toml
[agent]
  debug = true
~~~

Hoặc chạy Telegraf với cờ --debug. Thu thập log trong khoảng thời gian tái hiện, rồi đưa cấu hình về mức log bình thường. Log debug có thể chứa endpoint, tên plugin, payload hoặc thông tin nhạy cảm tùy plugin; phải rà soát và che trước khi chia sẻ.

Khi nghi ngờ Telegraf dùng CPU hoặc bộ nhớ bất thường, có thể bật pprof trên địa chỉ loopback:

~~~sh
telegraf --config telegraf.conf --pprof-addr localhost:6060
~~~

Sau đó kiểm tra profile tại /debug/pprof/. pprof tắt theo mặc định. Không bind endpoint profiling ra mạng công cộng; chỉ bật trong thời gian cần chẩn đoán và đóng khi hoàn tất.

## 7. Thu thập chẩn đoán từ InfluxDB

### 7.1. Log máy chủ

Với InfluxDB 1.x trên Linux dùng systemd:

~~~sh
sudo journalctl -u influxdb.service --since "2025-12-06 10:00:00" --until "2025-12-06 10:15:00"
~~~

Trên một số hệ thống SysV, log thường nằm ở /var/log/influxdb/influxd.log. Nếu chạy trực tiếp, InfluxDB 1.x ghi log ra stderr.

Với InfluxDB OSS 2.x, log mặc định đi ra stdout của tiến trình influxd. Nếu chạy bằng systemd, xem journal của service:

~~~sh
sudo journalctl -u influxdb.service --since "2025-12-06 10:00:00" --until "2025-12-06 10:15:00"
~~~

Log level của 2.x gồm error, info và debug; info là mức mặc định. Chỉ tăng lên debug trong khoảng ngắn vì log nhiều có thể làm tăng dung lượng, gây nhiễu và tác động hiệu năng. Nếu chạy trong container, lấy log từ runtime container thay vì giả định có file log bên trong container.

InfluxDB 2.x có thể bật Flux query log bằng cấu hình flux-log-enabled:

~~~sh
export INFLUXD_FLUX_LOG_ENABLED=true
~~~

Hoặc dùng cờ --flux-log-enabled khi khởi động. Query log có thể chứa câu Flux nguyên văn, thời gian compile/execute, response size và thông tin cấp phát bộ nhớ. Chỉ bật khi cần; truy vấn có thể chứa tên tài nguyên hoặc giá trị nhạy cảm nên cần kiểm soát quyền truy cập log.

### 7.2. Health, readiness và metrics trong 2.x

~~~sh
curl -i http://localhost:8086/health
curl -i http://localhost:8086/ready
curl -i http://localhost:8086/metrics
~~~

Health và ready giúp phân biệt máy chủ có đang chạy, có đang khởi động hay đã sẵn sàng nhận request. Endpoint metrics trả số liệu nội bộ theo định dạng Prometheus, hữu ích để đối chiếu tải, tài nguyên và hoạt động hệ thống tại cùng thời điểm lỗi.

Nếu bật hardening hoặc health-auth-mode, response của /health và /ready có thể ẩn chi tiết check đối với caller không có quyền operator. Từ InfluxDB OSS 2.10, điều này đặc biệt cần lưu ý khi thu thập bằng chứng từ health endpoint.

### 7.3. Profiling runtime

InfluxDB OSS 2.x cung cấp endpoint pprof để thu thập profile CPU, heap, goroutine, block và mutex. Ví dụ lấy bộ profile:

~~~sh
curl --request GET \
  "http://localhost:8086/debug/pprof/all" \
  --header "Authorization: Bearer INFLUX_TOKEN" \
  --output influxdb-profiles.tar.gz
~~~

Profile có thể chứa stack trace và thông tin nội bộ về tiến trình. Lưu ở nơi có quyền truy cập hạn chế, ghi lại thời gian bắt đầu/kết thúc và không công khai endpoint debug trên mạng không tin cậy.

Với InfluxDB 1.x, log và công cụ query analysis thường đủ cho bước đầu. Nếu cần profile sâu hơn, kiểm tra đúng phiên bản và tài liệu vận hành của bản đang chạy; không áp dụng endpoint debug 2.x cho máy chủ 1.x.

## 8. Tái hiện và phân tích truy vấn

Truy vấn phải được rút gọn theo cùng dữ liệu, khoảng thời gian và group key. Trước tiên chạy truy vấn thô với LIMIT, sau đó thêm từng điều kiện.

### 8.1. Trường hợp InfluxQL trả về rỗng

Một nguyên nhân thường gặp là quote sai giá trị tag hoặc string field. Trong InfluxQL:

- Dùng dấu nháy kép cho identifier như measurement, field key và tag key.
- Dùng dấu nháy đơn cho giá trị string trong WHERE.

Ví dụ:

~~~sql
SELECT "temperature"
FROM "sensor"
WHERE "device" = 'sensor-07'
  AND time >= '2025-12-06T00:00:00Z'
  AND time < '2025-12-07T00:00:00Z'
LIMIT 10
~~~

Giá trị tag không có nháy hoặc dùng nháy kép có thể làm truy vấn trả rỗng mà không nhất thiết phát sinh lỗi cú pháp. Khi hai key cùng tên tồn tại dưới dạng tag và field, dùng cú pháp ::tag hoặc ::field để chỉ rõ loại identifier trong SELECT.

### 8.2. Kiểm tra measurement, tag và field

Với InfluxDB 1.x, có thể kiểm tra schema bằng:

~~~sql
SHOW MEASUREMENTS
SHOW TAG KEYS FROM "sensor"
SHOW FIELD KEYS FROM "sensor"
SHOW RETENTION POLICIES ON "debug_repro"
~~~

Đảm bảo measurement, tag key, field key và RP đúng với dữ liệu thực. Một lỗi phổ biến là query vào RP mặc định trong khi Telegraf đang ghi vào RP khác.

### 8.3. Khoanh vùng time range và GROUP BY

Thử truy vấn theo thứ tự:

1. Một measurement và một field, không có GROUP BY.
2. Thêm time range hẹp.
3. Thêm từng tag filter.
4. Thêm aggregate function.
5. Thêm GROUP BY tag.
6. Cuối cùng thêm GROUP BY time() và fill().

GROUP BY time() căn cửa sổ theo boundary và offset; timestamp kết quả có thể là đầu cửa sổ chứ không phải timestamp của điểm đầu tiên. Khoảng trống mặc định trả null. fill(previous), fill(linear), fill(none) và fill(number) thay đổi cách hiển thị khoảng trống; fill không tự tạo giá trị nếu hoàn toàn không có điểm trong query time range.

Để tái hiện lỗi biên thời gian, ghi rõ timezone, start inclusive và stop exclusive/inclusive theo ngôn ngữ truy vấn. Không so sánh hai truy vấn dùng hai khoảng thời gian gần giống nhau rồi kết luận dữ liệu bị mất.

### 8.4. Đo hiệu năng truy vấn theo phiên bản

Với InfluxDB 1.x, EXPLAIN ANALYZE thực thi SELECT và trả cây phân tích gồm planning time, execution time, iterator, cursor và thông tin block storage:

~~~sql
EXPLAIN ANALYZE
SELECT MEAN("usage_user")
FROM "cpu"
WHERE time >= '2025-12-06T00:00:00Z'
  AND time < '2025-12-06T01:00:00Z'
~~~

EXPLAIN ANALYZE bỏ qua chi phí serialize kết quả JSON/CSV. Vì vậy, nó không đo đầy đủ độ trễ mà dashboard hoặc client nhìn thấy.

Với Flux trong InfluxDB OSS 2.x, dùng profiler package:

~~~flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "debug-repro")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature")
~~~

Query profiler cung cấp thời gian compile, queue, plan và execute ở cấp toàn query; operator profiler giúp xác định bước tốn tài nguyên. Kết quả profiler được trả như một bảng bổ sung. Không giả định EXPLAIN ANALYZE của InfluxDB 1.x hoạt động trên mọi endpoint InfluxQL compatibility của 2.x.

## 9. Rút gọn MRE bằng cách loại bỏ từng yếu tố

Khi lỗi chỉ xuất hiện trong cấu hình lớn, dùng phương pháp thu hẹp có kiểm soát:

1. Sao chép cấu hình và dữ liệu cần thiết sang môi trường tái hiện.
2. Ghi lại hành vi lỗi với cấu hình gốc.
3. Tắt một nhóm plugin hoặc một processor, chạy lại cùng input.
4. Nếu lỗi vẫn còn, tiếp tục loại bỏ nhóm đó; nếu lỗi biến mất, khôi phục nhóm và thu hẹp từng thành phần bên trong.
5. Lặp lại cho đến khi còn một cấu hình nhỏ nhất vẫn gây lỗi.
6. Thực hiện tương tự với payload, query, time range, tag và batch size.

Đây là phép thử loại trừ. Chỉ thay một yếu tố mỗi lần để biết thay đổi nào làm lỗi biến mất. Nếu thay đồng thời token, query và retention policy, kết quả tốt lên không chứng minh yếu tố nào là nguyên nhân.

### Ví dụ thu hẹp một lỗi mất metric

Giả sử dashboard thiếu metric temperature:

| Bước | Phép thử | Kết luận có thể rút ra |
|---|---|---|
| 1 | Kiểm tra thiết bị hoặc API nguồn | Xác nhận nguồn có phát số đo |
| 2 | Chạy Telegraf --test | Nếu metric không xuất hiện, khoanh vùng input hoặc parser |
| 3 | Bỏ từng processor | Xác định processor nào đổi tên field hoặc loại bỏ metric |
| 4 | Thêm file output | Xem line protocol cuối cùng Telegraf tạo |
| 5 | Ghi file đó bằng curl | Tách lỗi Telegraf output khỏi lỗi InfluxDB |
| 6 | Đọc lại điểm bằng query tối giản | Xác nhận bucket, time range và schema |
| 7 | Đưa cấu hình đã rút gọn về trạng thái ban đầu từng phần | Chứng minh điều kiện nào làm lỗi xuất hiện trở lại |

Kết quả có sức thuyết phục khi cùng một input tạo cùng lỗi trước sửa, bản sửa làm lỗi biến mất và khôi phục lại thay đổi gây lỗi khiến lỗi xuất hiện lại trong môi trường kiểm thử.

## 10. Xác định nguyên nhân gốc thay vì dừng ở triệu chứng

Một nguyên nhân gốc phải giải thích được vì sao lỗi xảy ra trong điều kiện cụ thể và dự đoán được kết quả khi điều kiện đó thay đổi.

Viết giả thuyết theo cấu trúc:

**Khi [điều kiện], [thành phần] thực hiện [hành vi], dẫn đến [triệu chứng]. Nếu thay [điều kiện hoặc hành vi], lỗi phải biến mất; nếu phục hồi điều kiện ban đầu, lỗi phải tái xuất hiện.**

Ví dụ:

“Khi Telegraf gửi field temperature dạng integer trong khi series đó đã lưu field temperature dạng float, InfluxDB trả 422 partial write do schema conflict. Nếu serializer giữ kiểu float nhất quán, dòng dữ liệu được chấp nhận. Nếu gửi lại integer trên cùng series, lỗi xuất hiện.”

Phân biệt ba tầng:

- **Triệu chứng:** dashboard thiếu một khoảng dữ liệu.
- **Nguyên nhân trực tiếp:** một số điểm bị InfluxDB từ chối do field type conflict.
- **Nguyên nhân gốc:** một thay đổi trong parser hoặc serializer làm cùng field được phát ra dưới hai kiểu khác nhau tùy nguồn.

Sửa thông báo lỗi hoặc tăng timeout có thể che triệu chứng mà không sửa nguyên nhân. Tăng timeout không giải quyết một field type conflict; retry vô hạn không biến payload sai cú pháp thành payload hợp lệ.

### Ma trận giả thuyết và bằng chứng

| Giả thuyết | Phép thử phân biệt | Bằng chứng xác nhận |
|---|---|---|
| Sai quyền token | Gửi một dòng hợp lệ bằng token kiểm thử có quyền ghi | 401 biến mất với token đúng quyền |
| Sai bucket hoặc database | Ghi một điểm vào đích xác định và query trực tiếp cùng đích | 404 hoặc query rỗng được giải thích bởi tên/ID sai |
| Sai precision | Gửi cùng payload với precision đã biết và đọc timestamp lại | Timestamp khớp khi precision đúng |
| Field type conflict | Ghi cùng series với kiểu field đã biết | 422 chỉ xuất hiện khi kiểu xung đột |
| Processor loại bỏ metric | So sánh --test trước/sau khi bật processor | Metric biến mất tại đúng bước xử lý |
| Query lọc sai tag | Bỏ filter rồi thêm lại với giá trị quote đúng | Kết quả chỉ xuất hiện với filter đúng |
| Query tốn bộ nhớ | Giới hạn time range, thêm profiler và pushdown filter | Thời gian hoặc memory allocation giảm theo bước tốn kém |
| Server chưa sẵn sàng | So sánh /health và /ready với thời điểm lỗi | 503 trùng với trạng thái chưa ready hoặc unhealthy |

Nếu bằng chứng không phân biệt được hai giả thuyết, chưa nên kết luận nguyên nhân gốc. Thu thập thêm một phép thử có khả năng cho hai kết quả khác nhau.

## 11. Xác minh bản sửa

Một bản sửa chỉ được xem là có hiệu lực khi kiểm tra lại trên cùng điều kiện đã làm lỗi xuất hiện. So sánh trước/sau phải dùng cùng payload, phiên bản, time range, query, quyền và môi trường.

### 11.1. Bộ kiểm thử sau sửa

| Loại kiểm thử | Câu hỏi phải trả lời |
|---|---|
| Reproduction test | Input cũ có còn gây lỗi không? |
| Positive test | Trường hợp hợp lệ tương tự vẫn hoạt động không? |
| Negative test | Input sai vẫn bị từ chối đúng cách và có thông báo rõ không? |
| Boundary test | Timestamp biên, precision, retention và batch size ở giới hạn có đúng không? |
| Regression test | Các measurement, tag, field và query liên quan khác có còn đúng không? |
| Integration test | Telegraf, write API, query, dashboard và alert hoạt động xuyên suốt không? |
| Performance test | Độ trễ, CPU, RAM và throughput có nằm trong SLO không? |

Với sửa lỗi truy vấn, lưu kết quả kỳ vọng cho một tập timestamp và giá trị mẫu. Với sửa lỗi ingest, kiểm tra cả số dòng chấp nhận và số dòng bị từ chối. Với sửa lỗi processor, kiểm tra line protocol đầu ra để bảo đảm tag/field và kiểu dữ liệu không thay đổi ngoài dự kiến.

### 11.2. Kiểm tra lặp lại và quan sát

Chạy lại MRE nhiều lần, gồm cả lúc hệ thống bình thường và lúc có tải đại diện. Lỗi theo race condition hoặc buffer có thể không xuất hiện trong một lần chạy. Sau đó theo dõi tỷ lệ write error, 422 partial write, queue lag, query latency và tài nguyên máy chủ trong một cửa sổ quan sát đã thống nhất.

Nếu bản sửa chỉ làm lỗi biến mất trong MRE nhưng vẫn xuất hiện trong production, kiểm tra các điều kiện chưa được đưa vào MRE: nhiều agent cùng ghi, series cardinality lớn, shard khác nhau, retention thực, payload đến trễ, proxy, TLS hoặc khác biệt phiên bản.

### 11.3. Tiêu chí đóng sự cố

Chỉ đóng sự cố khi:

- MRE tái hiện được lỗi trước sửa.
- Có bằng chứng cụ thể cho nguyên nhân gốc.
- Bản sửa giải quyết được MRE và kiểm thử hồi quy liên quan.
- Không còn lỗi tương tự trong cửa sổ quan sát.
- Dữ liệu bị thiếu hoặc bị từ chối đã được xử lý theo chính sách khôi phục.
- Runbook, cấu hình và ghi chú phiên bản đã được cập nhật.

Nếu không thể tái hiện lại lỗi trước sửa, ghi rõ giới hạn bằng chứng. Một thay đổi có tương quan với việc lỗi biến mất chưa tự động chứng minh quan hệ nhân quả.

## 12. Ví dụ hoàn chỉnh: Telegraf báo ghi thành công nhưng dashboard thiếu điểm

### Triệu chứng

Telegraf vẫn chạy và dashboard thiếu một số điểm temperature. Người vận hành thấy agent không báo lỗi rõ ràng.

### Thu thập ban đầu

1. Ghi phiên bản Telegraf và InfluxDB.
2. Ghi lại thời điểm thiếu điểm theo UTC, measurement, device tag và khoảng thời gian.
3. Lưu log Telegraf, HTTP status/body từ output nếu có và query dashboard thực tế.
4. Kiểm tra bucket/database, RP và retention.
5. Sao chép cấu hình Telegraf, loại bỏ token và endpoint nhạy cảm.

### Tái hiện

Chạy:

~~~sh
telegraf --config telegraf.conf --test
~~~

Metric temperature xuất hiện với field type integer. Dùng file output xác nhận line protocol cuối cùng. Ghi trực tiếp dòng đó vào bucket kiểm thử và nhận 422. Response body chỉ ra field temperature xung đột kiểu dữ liệu trong cùng series.

### Xác định nguyên nhân

Một processor chuyển chuỗi số từ một nguồn cảm biến thành integer, trong khi nguồn khác gửi cùng field dưới dạng float. Dữ liệu lịch sử của series đã dùng float nên batch có integer bị từ chối.

### Sửa và xác minh

Chuẩn hóa kiểu temperature trong processor/serializer thành float. Chạy lại --test và xác nhận line protocol có cùng kiểu. Gửi batch thử, kiểm tra 204, query đọc lại đúng điểm và chạy regression với cả hai nguồn cảm biến. Cuối cùng theo dõi 422 và dashboard trong cửa sổ quan sát.

Trường hợp này minh họa vì sao cần kiểm tra cả metric sau processor, write response và dữ liệu đọc lại. Chỉ thấy Telegraf service đang chạy không chứng minh mọi điểm đều đã được ghi.

## 13. Gói bằng chứng để chuyển cho người khác

Một gói tái hiện nên nhỏ, tự mô tả và có thể chạy lại. Cấu trúc gợi ý:

~~~text
influxdb-issue/
  README.md
  versions.txt
  repro.lp
  repro-query.flux
  repro-query.influxql
  telegraf-minimal.conf
  expected.txt
  actual.txt
  logs/
    influxd-window.log
    telegraf-window.log
  results/
    before-fix.txt
    after-fix.txt
~~~

README cần nêu:

- Điều kiện tiên quyết và phiên bản chính xác.
- Cách tạo bucket/database và retention tối thiểu.
- Cách chạy từng bước để tái hiện.
- Kết quả mong đợi và kết quả thực tế.
- Cách kiểm tra bản sửa và điều kiện PASS.
- Những phần đã lược bỏ khỏi cấu hình gốc.

Không đính kèm toàn bộ database, token, file cấu hình có password, dữ liệu cá nhân hoặc log không giới hạn. Chỉ giữ các dòng và khoảng thời gian cần thiết. Nếu lỗi phụ thuộc cardinality hoặc tải, mô tả số series, tốc độ ghi và cách tạo tải thay vì gửi dữ liệu production.

## 14. Checklist thực hành

### Thu thập trước khi sửa

- [ ] Đã ghi thời điểm, timezone, phiên bản server/client và phạm vi ảnh hưởng.
- [ ] Đã lưu log, HTTP status/body, request ID và cấu hình đã che secret.
- [ ] Đã xác định nguồn dữ liệu chuẩn và kết quả mong đợi.
- [ ] Đã tạo payload hoặc query nhỏ nhất có thể.
- [ ] Đã xác định bước đầu tiên mà metric hoặc kết quả truy vấn sai.
- [ ] Đã kiểm tra health/readiness, quyền, bucket/DBRP, schema và retention.

### Xác định nguyên nhân

- [ ] Đã nêu giả thuyết có thể kiểm chứng.
- [ ] Đã thiết kế phép thử phân biệt giả thuyết.
- [ ] Đã thay một yếu tố mỗi lần.
- [ ] Đã tái hiện lỗi trước sửa bằng cùng điều kiện.
- [ ] Đã có bằng chứng nối nguyên nhân trực tiếp với triệu chứng.

### Xác minh sau sửa

- [ ] MRE không còn lỗi.
- [ ] Positive, negative và boundary test đều PASS.
- [ ] Kiểm thử hồi quy cho measurement, tags, fields, query và dashboard liên quan PASS.
- [ ] Không tăng write error, queue lag hoặc query latency ngoài ngưỡng.
- [ ] Dữ liệu bị thiếu đã được xử lý.
- [ ] Gói bằng chứng và hướng dẫn tái hiện đã được cập nhật.

## Tài liệu tham khảo

- [Troubleshoot Telegraf](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/) — kiểm tra cấu hình bằng --test, chạy --once, file output, debug log và pprof.
- [Telegraf commands and flags](https://docs.influxdata.com/telegraf/v1/commands/) — ý nghĩa các chế độ chạy và cờ debug.
- [Troubleshoot issues writing data to InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — HTTP status, partial write, rejected points, schema conflict và retention violation.
- [Manage InfluxDB logs](https://docs.influxdata.com/influxdb/v2/admin/logs/) — vị trí log, log level và Flux query log.
- [InfluxDB configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — flux-log-enabled, hardening-enabled và health-auth-mode.
- [Health API](https://docs.influxdata.com/influxdb/v2/api/health/) — kiểm tra sức khỏe của InfluxDB OSS 2.x.
- [Ready API](https://docs.influxdata.com/influxdb/v2/api/ready/) — kiểm tra instance đã sẵn sàng nhận request.
- [InfluxDB OSS metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — metrics nội bộ theo Prometheus exposition format.
- [Debug API](https://docs.influxdata.com/influxdb/v2/api/debug/) — runtime profiles và pprof.
- [Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/) — pushdown và Flux query profiler.
- [InfluxQL EXPLAIN ANALYZE](https://docs.influxdata.com/influxdb/v1/query_language/spec/) — đo planning, execution, iterator, cursor và block trong InfluxDB 1.x.
- [Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — cú pháp WHERE, tag/string quoting, GROUP BY time() và fill().
- [InfluxDB 1.x frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — xác định phiên bản, log, timestamp và các lỗi truy vấn thường gặp.

> Các ví dụ InfluxQL và Flux trong bài áp dụng cho InfluxDB 1.x và OSS 2.x tương ứng. Endpoint, authentication scheme, plugin options và công cụ profiling có thể thay đổi theo phiên bản. Khi lập MRE, luôn ghi lại phiên bản chính xác và kiểm tra tài liệu của đúng nhánh đang vận hành.
