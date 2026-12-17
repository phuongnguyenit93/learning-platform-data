# Cấu hình nguồn Debezium qua Kafka Connect trong môi trường thử và lưu thông tin lần chụp đầu

Một connector báo RUNNING chưa đủ chứng minh đã có ảnh nền đúng để tiếp tục CDC. Người vận hành cần biết connector đang đọc nguồn nào, phạm vi bảng nào, đã dùng cấu hình và schema nào, snapshot đã hoàn tất hay chưa và bản ghi thật được ánh xạ sang mô hình đơn hàng ra sao.

Bài này hướng dẫn chuẩn bị một nguồn Debezium trên Kafka Connect trong môi trường thử và lập hồ sơ lần chụp đầu. Phần thực hành dùng đúng dữ kiện liên quan của tình huống `phat-lai-cdc` — “Khôi phục đơn hàng ở ranh giới snapshot và log”. Mục tiêu là tạo một baseline có thể đối soát và truy vết, trước khi thực hiện các bài phục hồi/phát lại tiếp theo.

Nhánh cấu hình cụ thể dưới đây chọn PostgreSQL để có một ví dụ thực hiện được. Đây là lựa chọn minh họa của bài, không phải thông tin nguồn database được suy ra từ bộ CSV. Nếu môi trường thử dùng loại nguồn khác, phải dùng connector, quyền và vị trí log tương ứng; không đổi tên vài field rồi coi cấu hình PostgreSQL là dùng được cho mọi nguồn.

## 1. Kết quả cần đạt

Sau phần thực hành, bạn cần có:

- Một cấu hình connector nguồn được validate và đăng ký đúng môi trường thử.
- Bảng nguồn có baseline O1 phiên bản 2, amount 100 và O2 phiên bản 1, amount 60.
- Bằng chứng connector/task cùng trạng thái snapshot của đúng lần chạy.
- Ít nhất một thông điệp snapshot thật, giữ được key/value và metadata Kafka cần điều tra.
- Bảng ánh xạ từ thông điệp thật sang order_id, version, op, amount và source/transport metadata.
- Hồ sơ snapshot ghi cấu hình đã che bí mật, phiên bản phần mềm, phạm vi, thời điểm quan sát, vị trí nguồn/đích đã thu được và kết quả đối soát.

Bài viết không chứa kết quả chạy một hạ tầng Kafka/Debezium thật. Các lệnh là hướng dẫn để người học thực hiện ở môi trường thử của mình; mọi ô bằng chứng phải lấy từ lần chạy thực tế, không thay bằng JSON minh họa hoặc giá trị đoán.

## 2. Dữ kiện bắt buộc của tình huống `phat-lai-cdc`

### 2.1. Baseline ban đầu

```csv
order_id,version,amount
O1,2,100
O2,1,60
```

Có hai khóa. Tổng amount ban đầu là 160 theo đơn vị của bộ dữ liệu. Đề không cung cấp đơn vị tiền tệ, nên không tự ghi VND, USD hoặc nhân/chia theo đơn vị tiền.

`version` là phiên bản nghiệp vụ tăng theo từng đơn. Amount của một upsert là giá trị thay thế, không phải delta cần cộng vào giá trị cũ.

### 2.2. Đây là dữ liệu mô phỏng sau chuyển đổi

CSV thực hành không phải định dạng Debezium nguyên bản. Trong môi trường thử, cần lưu một thông điệp thật và ghi rõ đường dẫn field/metadata dùng để tạo từng cột chuẩn hóa.

Một bảng có cột `version` không tự nhận được quy tắc tăng version từ Debezium. Nó cần do nguồn/nghiệp vụ quản lý. Không dùng offset, timestamp hoặc version phần mềm connector thay cho cột này.

### 2.3. Ranh giới cần giữ cho bài sau

Tình huống có nhiều partition; offset chỉ so được trong cùng partition. Snapshot phải tạo baseline theo khóa, không tạo một số offset toàn cục đại diện mọi partition.

Quy tắc tiếp tục sau này là bỏ qua cùng version/cùng nội dung, báo conflict nếu cùng version khác nội dung và không cho version thấp hơn ghi đè version cao hơn. Khi có xóa, mốc version xóa còn cần được giữ trong state kiểm soát phiên bản.

Bài này tập trung vào cấu hình nguồn và hồ sơ snapshot; không chép lại toàn bộ chuỗi lỗi/phục hồi của tình huống. Một đoạn đầu log sẽ được dùng ở phần đối chiếu để chứng minh baseline được hiểu đúng.

## 3. Phân biệt các thành phần trước khi cấu hình

```text
Database thử: public.orders
  → Debezium source connector chạy trong Kafka Connect worker
  → topic sự kiện bảng
  → consumer quan sát/lưu raw
  → bước chuẩn hóa và state đơn hàng ở các bài tiếp theo
```

### 3.1. Worker và connector

Worker cung cấp môi trường chạy plugin, kết nối Kafka, REST và nơi giữ cấu hình/tiến độ theo chế độ triển khai. Connector là cấu hình một nguồn cụ thể được worker thực thi.

Không đưa `database.hostname` của nguồn vào chỗ bootstrap server Kafka, hoặc dùng địa chỉ REST Kafka Connect như địa chỉ database. Ghi rõ endpoint được truy cập từ host nào, nhất là khi worker chạy trong container/network khác máy terminal.

### 3.2. Danh tính nguồn và danh tính lần thử

Chuẩn bị một phạm vi thử có tên riêng cho database, connector, topic prefix, slot và publication của nhánh PostgreSQL. Ghi một run ID để gom bằng chứng, nhưng không đổi các danh tính nguồn mỗi lần restart tùy tiện.

Một lần restart hợp lệ cần tiếp tục đúng lịch sử. Một lần thử mới có chủ đích cần được mô tả là namespace/lineage mới, không coi dữ liệu cũ đã được xử lý chỉ vì tên connector đổi.

### 3.3. Ba loại vị trí khác nhau

| Loại | Ý nghĩa trong hồ sơ |
|---|---|
| Vị trí log nguồn/offset connector | Connector dùng để tiếp tục từ database theo giao thức của nó |
| Topic, partition, Kafka offset | Vị trí record ở broker; không thay cho LSN hoặc version nghiệp vụ |
| Vị trí consumer đọc tiếp | Tiến độ của consumer/bước xử lý đang quan sát, riêng với nguồn connector |

Không lấy offset 10 hay 20 trong CSV mô phỏng để điền vào hồ sơ connector thật. Không đặt LSN bằng một số Kafka offset chỉ vì cả hai có thể hiển thị như số.

## 4. Chuẩn bị môi trường thử và kiểm kê phiên bản

### 4.1. Phạm vi cần có

Chuẩn bị Kafka, Kafka Connect có plugin Debezium PostgreSQL tương thích, một PostgreSQL thử và một công cụ consumer có thể hiển thị/lưu metadata record. Bài không yêu cầu thay cấu hình hệ thống đang phục vụ dữ liệu thật.

Trước khi đăng ký nguồn, ghi phiên bản thực tế của Kafka broker, Connect worker, plugin Debezium, PostgreSQL, converter và công cụ quan sát. Ghi image tag/digest hoặc artifact ID nếu môi trường dùng chúng; không ghi mỗi từ `latest` như bằng chứng tái lập.

Nếu worker pool có nhiều instance, cần bảo đảm plugin/cấu hình liên quan sẵn sàng ở những worker có thể nhận task. Một phản hồi plugin từ một worker không tự chứng minh toàn bộ pool giống nhau.

### 4.2. Kiểm tra REST bằng PowerShell

Các lệnh dưới dùng endpoint minh họa; thay bằng endpoint thử đã được cấp và cơ chế xác thực tương ứng:

```powershell
$connectUri = 'http://127.0.0.1:8083'
Invoke-RestMethod -Method Get -Uri "$connectUri/"
Invoke-RestMethod -Method Get -Uri "$connectUri/connector-plugins"
```

Kafka Connect cung cấp REST để kiểm tra worker/plugin, validate config và theo dõi connector/task. Cần dùng API phù hợp phiên bản triển khai. [Kafka Connect User Guide](https://kafka.apache.org/43/kafka-connect/user-guide/)

Địa chỉ loopback chỉ có nghĩa từ máy đang gọi. Nếu không có dịch vụ/port mapping ở đó, phải sửa endpoint, không sửa cấu hình database ngẫu nhiên để chữa lỗi REST.

### 4.3. Ghi thông tin worker storage mà không sửa state

Ở chế độ triển khai đang dùng, xác định nơi worker giữ cấu hình/offset/status và cách nó được bảo vệ. Ghi tên/identity cần thiết trong hồ sơ; không sửa trực tiếp topic/file state để tạo cảm giác “snapshot đầu tiên”.

Nếu đây là một Connect cluster dùng chung, cấu hình storage và replication phải do phạm vi quản trị của môi trường thử quyết định. Không áp một giá trị replication lớn hơn số broker hiện có rồi coi lỗi tạo topic là lỗi Debezium.

## 5. Tạo baseline ở PostgreSQL thử

### 5.1. Điều kiện trước khi chạy SQL

Dùng một database thử dành riêng, minh họa là `cdc_lab`. Xác nhận kết nối đang ở đúng database/user và bảng chưa chứa dữ liệu cần bảo toàn. Nếu `public.orders` đã tồn tại, kiểm tra schema và dữ liệu trước; không tự DROP/TRUNCATE hoặc seed đè để làm kết quả khớp.

Ví dụ cho bảng mới trong phạm vi thử đã chuẩn bị:

```sql
CREATE TABLE public.orders (
    order_id text PRIMARY KEY,
    version bigint NOT NULL CHECK (version > 0),
    amount bigint NOT NULL
);

INSERT INTO public.orders (order_id, version, amount)
VALUES
    ('O1', 2, 100),
    ('O2', 1, 60);
```

Kiểu integer được chọn để giữ nguyên các số của bài. Không có phép quy đổi tiền hoặc tạo thêm trường nghiệp vụ ẩn.

### 5.2. Xác nhận baseline bằng key

```sql
SELECT order_id, version, amount
FROM public.orders
ORDER BY order_id;

SELECT COUNT(*) AS row_count, SUM(amount) AS total_amount
FROM public.orders;
```

Kỳ vọng đúng hai dòng như CSV và count 2, sum 160. Tổng khớp chưa đủ nếu O1/O2 hoặc version sai, nên giữ cả kết quả theo khóa.

Để đối soát snapshot đầu của bài gọn và xác định, chưa chạy chuỗi update/delete của tình huống trong lúc thu baseline này. Ghi rõ khoảng thời gian không có writer thay đổi bảng. Các bài kiểm tra nguồn tiếp tục thay đổi khi snapshot là một phạm vi khác cần kế hoạch đồng bộ riêng.

### 5.3. Primary key và replica identity

Primary key `order_id` là một phần của thiết kế nhận diện dòng. PostgreSQL yêu cầu replica identity phù hợp để truyền update/delete qua logical replication; cần kiểm tra theo cấu hình bảng và loại nguồn đang dùng. [PostgreSQL: Publication và replica identity](https://www.postgresql.org/docs/current/logical-replication-publication.html)

Không thay business key tùy ý khi chuyển sang Kafka. Cần giữ mapping từ key nguồn tới key record thật để bài phát lại sau có thể áp theo đúng đơn.

## 6. Chuẩn bị logical decoding, quyền và publication

### 6.1. Kiểm tra cấu hình phía nguồn

Trong nhánh lab này, người quản trị môi trường chuẩn bị logical decoding phù hợp, chọn `wal_level = logical` và đủ khả năng phục vụ slot/sender theo cấu hình phiên bản đang dùng. Có thể kiểm tra các giá trị hiện tại:

```sql
SHOW wal_level;
SHOW max_replication_slots;
SHOW max_wal_senders;
```

Không tự chạy ALTER SYSTEM/restart một server không thuộc phạm vi thử. Ghi thay đổi quản trị đã được thực hiện và phiên bản áp dụng trong hồ sơ.

Logical slot và WAL có vòng đời/tác động tài nguyên riêng; slot có thể còn giữ tài nguyên khi client ngừng. Cần quản lý retention và cleanup theo owner nguồn. [PostgreSQL: Logical decoding và replication slots](https://www.postgresql.org/docs/current/logicaldecoding-explanation.html)

### 6.2. Quyền của tài khoản connector

Người quản trị chuẩn bị một tài khoản đăng nhập/replication thích hợp, minh họa `dbz_lab`. Với database/bảng thử, cần quyền kết nối/đọc và truy cập schema phù hợp. Các GRANT minh họa cho role đã được tạo:

```sql
GRANT CONNECT ON DATABASE cdc_lab TO dbz_lab;
GRANT USAGE ON SCHEMA public TO dbz_lab;
GRANT SELECT ON TABLE public.orders TO dbz_lab;
```

Các dòng này không tự tạo toàn bộ chính sách kết nối, replication, TLS hoặc host authentication. Xác minh yêu cầu của phiên bản và môi trường bằng tài khoản/host mà worker thực sự dùng, không chỉ bằng phiên admin trên laptop.

### 6.3. Publication dành riêng cho bảng thử

Bài chọn publication được người quản trị tạo trước, không yêu cầu connector tự thu thập mọi bảng:

```sql
CREATE PUBLICATION lab_orders_pub_run01
FOR TABLE public.orders;
```

Kiểm tra phạm vi đã tạo:

```sql
SELECT pubname
FROM pg_publication
WHERE pubname = 'lab_orders_pub_run01';

SELECT schemaname, tablename
FROM pg_publication_tables
WHERE pubname = 'lab_orders_pub_run01';
```

Nếu publication đã tồn tại, kiểm tra đúng phạm vi/owner thay vì tạo trùng hoặc chỉnh sang mọi bảng. Tên riêng của bài chỉ là ví dụ; dùng tên thực tế trong config và hồ sơ.
### 6.4. Slot và phạm vi quản trị

Chọn slot riêng `lab_orders_slot_run01`. Người quản trị có thể tạo trước trong đúng database thử, nếu đó là quy trình của môi trường:

```sql
SELECT *
FROM pg_create_logical_replication_slot(
    'lab_orders_slot_run01',
    'pgoutput'
);
```

Chỉ chạy khi slot chưa tồn tại và thuộc kế hoạch lab. Nếu đã có, kiểm tra database/plugin/owner vận hành và consumer đang dùng, không tạo trùng hoặc drop để thử lại. Nếu để connector tạo slot, tài khoản phải có đúng quyền cần cho phiên bản đó; các GRANT SELECT ở trên không tự thay mọi quyền tạo tài nguyên.

Ghi rõ slot được tạo bởi ai/cơ chế nào. Một slot chuẩn bị trước nhưng connector chưa chạy vẫn cần được theo dõi vòng đời và dung lượng theo chính sách nguồn.

## 7. Tạo cấu hình connector mẫu

### 7.1. Request JSON

Lưu mẫu này trong khu vực làm việc của môi trường lab, chẳng hạn `connector.request.json`. Thay mọi placeholder bằng giá trị môi trường đã xác minh trước khi gửi; mẫu nguyên xi không phải cấu hình chạy được.

```json
{
  "name": "lab-orders-source-run01",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "tasks.max": "1",
    "database.hostname": "<SOURCE_HOST_FROM_CONNECT_WORKER>",
    "database.port": "5432",
    "database.user": "dbz_lab",
    "database.password": "<RESOLVED_TEST_SECRET>",
    "database.dbname": "cdc_lab",
    "topic.prefix": "lab_orders_run01",
    "plugin.name": "pgoutput",
    "slot.name": "lab_orders_slot_run01",
    "publication.name": "lab_orders_pub_run01",
    "publication.autocreate.mode": "disabled",
    "table.include.list": "public\\.orders",
    "snapshot.mode": "initial",
    "tombstones.on.delete": "true",
    "key.converter": "org.apache.kafka.connect.json.JsonConverter",
    "key.converter.schemas.enable": "true",
    "value.converter": "org.apache.kafka.connect.json.JsonConverter",
    "value.converter.schemas.enable": "true"
  }
}
```

Nhánh này dùng `pgoutput`, publication có sẵn, giữ envelope và chọn snapshot ban đầu. Đối chiếu tên thuộc tính với tài liệu đúng phiên bản cài đặt; tên topic mặc định theo nhánh này là `lab_orders_run01.public.orders`. [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)

Giá trị bí mật cần được cấp bằng cơ chế môi trường cho phép. Nếu dùng secret/config provider, phải cấu hình provider thật ở worker; không chèn một biểu thức placeholder chưa được hỗ trợ rồi coi nó sẽ tự resolve. Bản cấu hình nộp/chia sẻ phải che secret, nhưng bản runtime phải kết nối được.

### 7.2. Các lựa chọn riêng của lab

| Lựa chọn | Mục đích trong bài |
|---|---|
| Namespace `run01` | Tách tài nguyên của một lần thử có chủ đích |
| Một bảng `public.orders` | Giữ phạm vi baseline đúng hai khóa của tình huống |
| Converter JSON có schema | Dễ ghi rõ đường dẫn envelope/schema trong hồ sơ |
| Không cấu hình SMT unwrap/filter | Quan sát message nguồn trước bước làm phẳng/chuyển đổi |
| Giữ snapshot và streaming trong cùng lần thử | Chuẩn bị đường nối ảnh nền với các thay đổi sau này |
| Giữ delete/tombstone để quan sát ở bước sau | Không mất dữ kiện cần giải thích version xóa |

Không thêm một transform xóa field/version hoặc đổi topic chỉ để output giống CSV. CSV là mô hình sau chuyển đổi; bài cần giữ được nguồn gốc phép ánh xạ.

### 7.3. Không nhầm restart với tạo snapshot mới

Với `initial`, cần xem trạng thái offset đã có; không mặc định mỗi restart đều chụp lại. Hồ sơ phải phân biệt lần chụp mới, tiếp tục snapshot dở và tiếp tục streaming. [Debezium: snapshot modes](https://debezium.io/documentation/reference/stable/connectors/postgresql.html#postgresql-snapshots)

Nếu tên connector/tài nguyên đã có lịch sử, ghi nhận và chọn quy trình lần thử phù hợp. Không tự xóa offsets, đổi prefix/slot hoặc tạo nguồn thứ hai dùng cùng slot để “làm sạch” một lần chạy đang phục vụ bài sau.

## 8. Validate rồi đăng ký qua Kafka Connect

### 8.1. Tách config object với request tạo connector

REST validate nhận đối tượng config; request tạo connector dùng đối tượng có name/config. Giữ đúng hai body, không gửi nhầm wrapper.

Ví dụ PowerShell đọc tệp đã được chuẩn bị và cấp secret đúng cách trong môi trường thử:

```powershell
$connectUri = 'http://127.0.0.1:8083'
$request = Get-Content -Raw -LiteralPath '.\connector.request.json' |
    ConvertFrom-Json

$configBody = $request.config | ConvertTo-Json -Depth 32
$validationUri = "$connectUri/connector-plugins/io.debezium.connector.postgresql.PostgresConnector/config/validate"

$validation = Invoke-RestMethod `
    -Method Put `
    -Uri $validationUri `
    -ContentType 'application/json' `
    -Body $configBody

$validation.error_count
```

Xử lý lỗi validation trước khi tạo connector. API validate không thay việc chứng minh snapshot đã hoàn tất hoặc dữ liệu đích đúng. Các endpoint và body phải khớp bản Kafka Connect dùng trong lab. [Kafka Connect REST API](https://kafka.apache.org/43/kafka-connect/user-guide/#rest-api)

Không in toàn config/request ra log chia sẻ để tìm lỗi; xem field lỗi cần thiết và che giá trị bí mật.

### 8.2. Đăng ký một connector mới trong phạm vi đã xác nhận

Kiểm tra tên không đang thuộc một lần chạy cần giữ. Sau khi config hợp lệ và placeholder đã được thay:

```powershell
$createBody = $request | ConvertTo-Json -Depth 32

Invoke-RestMethod `
    -Method Post `
    -Uri "$connectUri/connectors" `
    -ContentType 'application/json' `
    -Body $createBody

$connectorName = $request.name
Invoke-RestMethod `
    -Method Get `
    -Uri "$connectUri/connectors/$connectorName/status"
```

Nếu tên đã tồn tại, không tự chuyển sang PUT ghi đè config để vượt lỗi. Đọc identity/trạng thái lần chạy và quyết định đúng mục đích tiếp tục hoặc tạo một namespace thử mới có chủ đích.

### 8.3. Kiểm tra connector và task

Đọc cả trạng thái connector lẫn từng task/worker assignment, cùng error/trace nếu lỗi. Trạng thái có thể thay đổi trong lúc phân công; lưu timestamp của từng quan sát. [Kafka Connect Administration](https://kafka.apache.org/43/kafka-connect/administration/)

Một HTTP response thành công khi tạo config không là bằng chứng task đã đọc được database. Một connector RUNNING cũng không thay bằng chứng snapshot hoàn tất.

## 9. Quan sát và lưu lần chụp đầu

### 9.1. Giữ ổn định baseline trong khoảng thu bằng chứng

Sau khi xác nhận O1/O2 đúng, giữ khoảng thử không có writer thay đổi bảng cho tới khi thu đủ baseline/snapshot evidence. Ghi thời điểm nguồn được kiểm tra và thời điểm các artifact được lưu.

Không lấy một SELECT sau khi đã chạy update/delete rồi gọi đó là ảnh snapshot ban đầu. Nếu có thay đổi ngoài dự kiến, ghi rõ và xác định lại phạm vi đối soát thay vì sửa số liệu trong hồ sơ.

### 9.2. Thu nhiều loại evidence

Kết hợp status, log/metric snapshot của đúng connector, message có marker snapshot thực tế và kết quả key/version/amount. Debezium có snapshot metrics như `SnapshotRunning` và `SnapshotCompleted`; đọc theo đúng lần chạy/version. [Debezium snapshot monitoring](https://debezium.io/documentation/reference/stable/connectors/postgresql.html#postgresql-monitoring)

Không suy snapshot hoàn tất từ việc thấy một record đầu tiên. Không lấy metric của connector khác, hoặc một mẫu cũ, làm bằng chứng cho lần chạy hiện tại.

### 9.3. Đối soát snapshot theo state duy nhất

Từ các snapshot record thuộc đúng nguồn/bảng, dựng baseline theo order_id và business version. Kỳ vọng:

| Order | Business version | Amount |
|---|---:|---:|
| O1 | 2 | 100 |
| O2 | 1 | 60 |

State có hai khóa, tổng 160. Nếu snapshot bị thử lại sau lỗi, raw có thể có thêm delivery; không cộng mọi ảnh snapshot như các khoản phát sinh mới.

Cùng order/version/nội dung là lần đọc lại hợp lệ theo quy tắc bài; cùng order/version nhưng nội dung khác cần conflict. Việc có đúng hai state cuối không tự chứng minh source log/offset đã được ghi bền vững; giữ thêm evidence tiến độ.

### 9.4. Snapshot event không đồng nghĩa tạo đơn mới

Trong mapping của bài, ảnh đọc ban đầu được đưa về upsert baseline. Không coi mỗi lần snapshot O1 là một lần tạo đơn hàng hoặc một khoản amount mới để cộng thêm vào tổng.

Consumer/bước áp sau này cần cả current state và version control tương ứng. Nếu chỉ append hàng snapshot vào fact cộng dồn, phép phát lại sẽ không còn cho kết quả đúng.

## 10. Lưu một thông điệp thật trước chuyển đổi

### 10.1. Nội dung cần giữ

Dùng công cụ consumer của môi trường có thể đọc đúng topic, giữ key/value và metadata. Tối thiểu lưu:

```text
Cluster/source identity phù hợp của lab
Topic, partition, offset, Kafka timestamp nếu có
Headers cần thiết và thời điểm quan sát
Key nguyên bản hoặc bytes + cách decode
Value nguyên bản hoặc bytes + cách decode
Cờ value là null ở cấp record
Converter/schema version và config transform thực tế
Connector/run ID và raw artifact reference
```

Không chỉ chụp màn hình phần after mà mất key/partition/offset. Một JSON đã sửa tay cho dễ đọc không thay bản raw gốc.

### 10.2. Bảo toàn null ở cấp thông điệp

`value = null` khác chuỗi ký tự `"null"`, khác JSON `{}` và khác một field amount bị null. Công cụ lưu cần phân biệt để các bước tombstone về sau có thể được giải thích.

Mã giả thu evidence, không phải API consumer cụ thể:

```text
Cho từng record quan sát:
  lưu topic/partition/offset/timestamp/headers
  lưu key bytes và thông tin giải mã
  lưu value_is_null
  nếu value không null: lưu value bytes nguyên bản
  tạo một bản decode để đọc và ánh xạ, giữ liên kết tới raw
```

Nếu công cụ đang dùng không lưu được loại metadata cần, ghi giới hạn và chọn cách thu đủ. Không tự điền offset hoặc marker snapshot để hoàn thiện một form.

### 10.3. Phân biệt bản raw, bản decode và bản chuẩn hóa

| Artifact | Vai trò |
|---|---|
| Raw record | Bằng chứng những bytes/metadata đã quan sát |
| Decoded view | Cách reader/converter diễn giải record để xem field |
| Normalized row | Kết quả mapping sang mô hình order/version/op/amount của bài |
| Mapping specification | Quy tắc nối từng field/metadata cùng xử lý null/lỗi |

Có thể tính hash artifact để phát hiện thay đổi ngoài ý muốn, nhưng hash không chứng minh connector đã lấy đúng nguồn hoặc snapshot đã đầy đủ. Identity, config và đối soát vẫn cần thiết.

## 11. Ánh xạ thông điệp thật sang mô hình đơn hàng

### 11.1. Bảng mapping phải lấy từ message đã thu

Với nhánh JSON envelope của bài, bảng dưới nêu những vị trí cần kiểm tra, không thay việc ghi đường dẫn/kiểu/giá trị thật:

| Cột chuẩn hóa | Nơi kiểm tra ở record thật | Quy tắc cần ghi |
|---|---|---|
| order_id | Key đã decode và ảnh after của snapshot | Xác minh cùng khóa, giữ đúng kiểu |
| version | Cột version trong ảnh dòng | Business version, không là metadata version phần mềm |
| amount | Cột amount trong ảnh dòng | Giá trị thay thế, giữ nguyên số của bộ |
| op | Loại operation/marker snapshot | Snapshot/read được ánh xạ baseline upsert theo quy tắc bài |
| source identity | Metadata nguồn và config | Database/schema/table/namespace đúng scope |
| partition, offset | Metadata Kafka record | Không lấy từ cột version hoặc LSN |
| snapshot evidence | Marker nguồn/log/metric quan sát được | Giữ nguyên giá trị/kiểu thực tế của phiên bản dùng |

Ở envelope Debezium, các field như `before`, `after`, `source`, `op` cần được đọc theo converter; `source.version` không phải cột `after.version` của đơn hàng. [Debezium change events](https://debezium.io/documentation/reference/stable/connectors/postgresql.html#postgresql-events)

### 11.2. Không mặc định mọi deployment có cùng JSON path

Với schema wrapper, đường dẫn có thể đi qua payload; sau transform hoặc converter khác, hình dạng có thể đổi. Vì bài cần message nguồn, giữ nguyên cấu hình quan sát và ghi đường dẫn thực tế.

Không làm phẳng trước rồi không còn biết version đến từ after, before hay một field tự tạo. Mọi mapping cần có source of truth và version quy tắc.

### 11.3. Snapshot/read và create không là cùng một ý nghĩa nguồn

Mapping baseline có thể quy cả snapshot read và upsert vào thao tác cập nhật current state. Điều đó không làm chúng thành cùng một loại hành động nghiệp vụ nếu downstream cần phân tích hành động.

Giữ operation nguồn trong lineage để sau này phân biệt ảnh nền với thay đổi tiếp theo. Không xóa marker chỉ vì normalized row nhìn gọn hơn.

### 11.4. Version xóa của tình huống cần hợp đồng riêng

Trong phần sau của `phat-lai-cdc`, O1 có delete version 4 rồi tombstone, sau đó upsert cũ version 3 không được phục hồi đơn. Mẫu CSV đã chứa business delete version đó; nó không tự xuất hiện chỉ từ việc cấu hình connector.

Một hard delete ở database thường cần kiểm tra dữ kiện before/replica identity và cách nghiệp vụ biểu diễn version xóa. Không suy before.version của hàng đang v3 tự thành v4; không lấy Kafka offset để bù version bị thiếu. Nếu nguồn không có dữ kiện xác nhận version xóa 4, phải nêu phần mapping chưa được giải quyết, không phát minh giá trị.

Tombstone null value không tự mang cột version để reset state. State kiểm soát phiên bản xóa phải được thiết kế ở bước áp, không bị xóa chỉ vì record tombstone có payload rỗng.

## 12. Ghi vị trí nguồn và vị trí Kafka theo đúng ranh giới

### 12.1. Source offset evidence

Lưu source offset/position do connector hoặc API/cơ chế được hỗ trợ trả về, cùng snapshot phase và identity. Nếu công cụ/version có API đọc offsets, dùng chế độ đọc; không gọi reset/update để thu bằng chứng.

Nếu chưa lấy được vị trí authoritative, ghi `NOT_CAPTURED` cùng lý do/cách bổ sung và không đánh dấu hạng mục đó PASS. Một LSN đọc tùy thời điểm từ server không tự là vị trí connector dùng để nối snapshot.

### 12.2. Kiểm tra slot bằng truy vấn quan sát

Trong database nguồn, có thể lưu kết quả đọc slot của đúng tên đã dùng:

```sql
SELECT
    slot_name,
    plugin,
    database,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots
WHERE slot_name = 'lab_orders_slot_run01';
```

Đây là evidence phía nguồn. Không tự coi một trong hai field LSN là business version, Kafka offset hoặc bằng chứng warehouse đã apply.

### 12.3. Kafka positions

Ghi từng topic/partition và các offsets thực quan sát khi lưu snapshot record. Nếu chụp end positions để đối soát, ghi timestamp và quy ước last/next của công cụ.

Hai phân vùng trong CSV mô phỏng không buộc snapshot thật phải tạo đúng partition/offset như CSV. Topic partition count và key routing phải được ghi theo môi trường thực; không sửa artifact cho khớp số 10/20.

### 12.4. Capture không thay apply

Connector đã giữ tiến độ và phát record không chứng minh state đích đã có O1/O2 đúng hoặc tổng 160. Bằng chứng baseline cần được đối soát ở bước đọc/áp đang thử.

Khi chuẩn bị pipeline Spark/lakehouse về sau, giữ checkpoint capture và checkpoint apply theo ranh giới rõ. Không dùng một số offset chung để đại diện mọi bước.
## 13. Lập hồ sơ lần chụp đầu

### 13.1. Cấu trúc bộ bằng chứng

Có thể tổ chức bài nộp của người học theo các artifact tương đương:

```text
run-manifest.json
connector-config.redacted.json
source-baseline.csv
source-baseline-check.txt
connector-status.json
snapshot-completion-evidence.txt
snapshot-record.raw
snapshot-record.decoded.json
field-mapping.md
positions-observed.json
```

Đây là gợi ý tên artifact trong khu vực thực hành của người học, không phải các file đã được bài viết tạo hoặc đã có kết quả thật. Nếu dùng một định dạng khác, phải giữ đủ thông tin và liên kết giữa chúng.

Raw và decoded phải được phân biệt. Bản config che bí mật dùng để review; nó không nhất thiết là bản có thể gửi lại nguyên xi để kết nối.

### 13.2. Manifest mẫu chưa có kết quả quan sát

```json
{
  "practice_context_id": "phat-lai-cdc",
  "run_id": "<ACTUAL_LAB_RUN_ID>",
  "source_branch": "PostgreSQL illustrative lab",
  "connector_name": "lab-orders-source-run01",
  "topic_prefix": "lab_orders_run01",
  "source_scope": {
    "database": "cdc_lab",
    "schema": "public",
    "table": "orders",
    "slot": "lab_orders_slot_run01",
    "publication": "lab_orders_pub_run01"
  },
  "versions_observed": {
    "kafka": null,
    "connect_worker": null,
    "debezium_plugin": null,
    "postgresql": null,
    "converter": null
  },
  "config_artifact": "connector-config.redacted.json",
  "snapshot": {
    "expected_row_count": 2,
    "expected_amount_sum": 160,
    "observed_unique_key_count": null,
    "observed_amount_sum": null,
    "status": "NOT_VERIFIED",
    "completion_evidence": []
  },
  "observations": {
    "source_checked_at_utc": null,
    "connector_status_observed_at_utc": null,
    "snapshot_record_observed_at_utc": null,
    "source_offset_artifact": null,
    "kafka_positions_artifact": null
  },
  "raw_record_artifact": "snapshot-record.raw",
  "mapping_artifact": "field-mapping.md",
  "amount_unit": "NOT_SPECIFIED_BY_PRACTICE_CONTEXT",
  "blockers_or_limits": []
}
```

Các null và `NOT_VERIFIED` là chỗ chưa có bằng chứng, không được nộp như PASS. Điền version/thời điểm/record từ môi trường thật và ghi riêng những phần chưa thu được.

Tên tài nguyên phải phản ánh cấu hình thực. Nếu môi trường dùng tên khác, cập nhật cả manifest/config/mapping thay vì giữ tên mẫu cho đẹp.

### 13.3. Thời điểm cần có nguồn gốc

Phân biệt thời điểm bắt đầu/kết thúc snapshot lấy từ evidence của connector với thời điểm người học quan sát/lưu artifact. Nếu không có timestamp bắt đầu authoritative, ghi chưa thu được, không lấy giờ tạo thư mục làm giờ snapshot.

Ghi timestamp có offset hoặc chuẩn UTC cùng cách thu. Không gán một thời gian nghiệp vụ vào bộ CSV vốn không cung cấp timestamp.

### 13.4. Điều kiện chốt hồ sơ baseline

Một hồ sơ baseline đủ để tiếp tục cần giải thích được:

- Tài nguyên và phiên bản nào đã được dùng.
- Baseline nguồn nào có O1/O2 cùng version/amount đúng.
- Snapshot evidence thuộc connector/run nào và mức hoàn tất nào đã xác nhận.
- Thông điệp thật nào được lưu và được decode bằng config nào.
- Từng cột chuẩn hóa lấy từ đâu, gồm những phần chưa giải quyết.
- Source/Kafka positions nào thực sự đã thu, với namespace và quy ước rõ.
- Raw, version control và retention nào cần giữ cho phần phát lại sau.

Nếu thiếu một hạng mục bắt buộc để tiếp tục, ghi blocker/giới hạn cụ thể. Không dùng trạng thái RUNNING để thay mọi ô evidence còn trống.

## 14. Đối chiếu baseline với đoạn đầu log mô phỏng

### 14.1. Đề tự kiểm tra

Dùng baseline của `phat-lai-cdc` vừa nêu và đọc đúng thứ tự ba dòng đầu của log mô phỏng:

```csv
partition,offset,order_id,version,op,amount
0,10,O1,2,upsert,100
1,20,O2,2,upsert,75
0,11,O1,3,upsert,120
```

Yêu cầu ghi state từng khóa, quyết định, lý do và next offset riêng của từng partition. Các số trong đoạn này là dữ kiện mô phỏng được giao, không phải số cần ép connector thật tạo ra.

Để theo dõi riêng đoạn trích, vị trí bắt đầu đọc là 10 ở partition 0 và 20 ở partition 1. Không từ đó suy lịch sử trước hai mốc này của một cluster thật đã được xử lý.

### 14.2. Quy tắc áp

```text
Theo từng order_id:
  version thấp hơn version đã biết → không hạ state
  cùng version, cùng nội dung → bỏ qua hiệu ứng lặp
  cùng version, khác nội dung → báo conflict
  version mới hơn hợp lệ → thay state bằng nội dung mới
```

Trong đoạn này chỉ có upsert. Không dùng offset partition 1 để phân xử version của một order ở partition 0. Offset là tiến độ transport; version là tiến trình nghiệp vụ theo khóa.

### 14.3. Bảng tự đối chiếu

| Sau dòng | O1 | O2 | Quyết định | Lý do | Tổng amount | Next P0 | Next P1 |
|---|---|---|---|---|---:|---:|---:|
| Baseline trước đoạn log | v2, 100 | v1, 60 | Đã có snapshot nền | Dữ kiện ban đầu | 160 | 10 | 20 |
| P0/10: O1 v2 100 | v2, 100 | v1, 60 | Không tạo hiệu ứng mới | Cùng version và nội dung với baseline | 160 | 11 | 20 |
| P1/20: O2 v2 75 | v2, 100 | v2, 75 | Áp thay thế | Version O2 tăng từ 1 lên 2 | 175 | 11 | 21 |
| P0/11: O1 v3 120 | v3, 120 | v2, 75 | Áp thay thế | Version O1 tăng từ 2 lên 3 | 195 | 12 | 21 |

Sau ba dòng, đúng O1 = 120, O2 = 75, tổng 195 và next positions là P0 = 12, P1 = 21 theo tình huống.

Cột next trong bảng là vị trí tiếp tục sau khi quyết định của dòng được hoàn tất theo hợp đồng bài. Khi thiết kế crash test ở bước sau, cần tách trạng thái đã áp với vị trí đã lưu bền vững; không tự coi chúng luôn cùng commit.

### 14.4. Vì sao kiểm tra này thuộc bài snapshot

Dòng O1 v2 lặp lại không làm tăng tổng từ 160 thành 260. Điều đó chứng minh baseline được dùng như current state có version, không như một số tiền đã cộng xong rồi mọi message sau đều cộng thêm.

O2 từ 60 sang 75 là thay thế, không thành 135. O1 từ 100 sang 120 cũng là thay thế. Nếu mapping amount/version sai, kết quả 195 không đạt ngay ở ranh giới đầu.

### 14.5. Không điền kết quả phục hồi cuối vào baseline

Tình huống đầy đủ còn có mốc bảng đang hoạt động tổng 115 sau khi ghi O3/xóa O1 nhưng chưa lưu vị trí, và kết quả cuối tổng 130 với next P0/P1 là 15/23. Các mốc đó thuộc giai đoạn tiếp tục/phục hồi, không phải tổng snapshot ban đầu.

Baseline của bài vẫn là hai khóa tổng 160. Khi làm những phần sau, giữ version xóa 4 của O1; tombstone null không được xóa mốc kiểm soát này. Không thay baseline để mọi lần chạy có cùng một tổng cuối ngay từ đầu.

## 15. Chẩn đoán lỗi thường gặp trong lần chụp đầu

| Biểu hiện | Hướng kiểm tra | Không được kết luận/tác động vội |
|---|---|---|
| REST không truy cập được | Endpoint, network, listener/auth của đúng Connect | Không đổi database hostname để chữa lỗi REST |
| Plugin không thấy | Artifact trên worker nhận request và pool thực tế | Không đổi connector.class sang một class đoán |
| Validate có lỗi | Field cụ thể, version plugin, placeholder/secret provider | Không POST nguyên config rồi hy vọng task tự sửa |
| Task không kết nối nguồn | Host từ worker, port, auth, database, quyền | Không mặc định cấp superuser là cách sửa duy nhất |
| Publication/slot không đúng | Tên, database, plugin, scope/active consumer và quyền | Không drop tài nguyên đang được nguồn khác dùng |
| RUNNING nhưng chưa có baseline | Phase, table filter, source rows, topic, snapshot evidence | Không coi RUNNING là snapshot đã hoàn tất |
| Không có snapshot mới sau restart | Offset/lịch sử hiện có và snapshot mode thực tế | Không xóa offsets/topic để ép ảnh mới |
| Message không có path như bảng dự kiến | Converter/schema/SMT và raw thật | Không sửa raw cho khớp một JSON minh họa |
| `version` nhìn như chuỗi phần mềm | Kiểm tra source.version với after.version | Không dùng metadata connector làm business version |
| Tổng snapshot tăng sau retry | Cách dựng state/dedup theo khóa/version | Không gọi mỗi ảnh r là một giao dịch mới |
| Không lấy được source position authoritative | API/cơ chế hỗ trợ và evidence còn thiếu | Không dùng Kafka offset hoặc LSN ngẫu nhiên thay thế |
| Delete version chưa xác định | Hợp đồng nguồn/normalization và dữ kiện before/outbox nếu có | Không suy offset cao hơn nghĩa là business version cao hơn |

Ghi lỗi cùng scope và thời điểm. Một lỗi query quan sát do quyền không chứng minh dữ liệu/offset không tồn tại. Một timeout cũng không tự chứng minh thao tác đăng ký/ghi đã hoàn toàn không xảy ra; kiểm tra trạng thái hiện tại trước khi thử lại có thể tạo tài nguyên trùng.

Nếu môi trường thiếu khả năng cần thiết, dừng phần chạy chưa hợp lệ và ghi blocker. Bài nộp có giới hạn trung thực hữu ích hơn một manifest đánh PASS từ các placeholder.

## 16. Nối hồ sơ nguồn với pipeline warehouse/lakehouse

### 16.1. Landing/raw

Record thật cùng source/transport metadata là bằng chứng cho bước chuẩn hóa. Giữ raw reference và mapping version để giải thích dữ kiện khi parser/config thay đổi.

Không chỉ giữ after rồi bỏ key, operation và marker liên quan nếu những phần đó cần cho version/delete/replay. Các bước lọc/unwrap về sau cần hợp đồng riêng và kiểm chứng thông tin còn đủ.

### 16.2. State đơn hàng và kiểm soát phiên bản

Baseline cần state theo order cùng version đã biết. Khi có delete, bảng active có thể không còn row O1 nhưng nơi kiểm soát version vẫn cần biết version xóa 4 theo bài thực hành.

Tombstone là record value rỗng ở transport, không tự là chỉ thị reset mọi kiểm soát version. Nếu reset mốc, upsert cũ O1 v3 có thể làm đơn sống lại sai.

Vị trí consumer đọc tiếp và state phải được checkpoint/ghi đích phối hợp khi thử crash ở bước sau. Connector nguồn đã giữ offset không tự làm mọi state downstream đúng.

### 16.3. Spark và dbt

Nếu dùng Spark để nhận và áp, ánh xạ source offset, Kafka position và engine checkpoint theo đúng connector/chế độ thực tế. Không nhập số mô phỏng 12/21 vào state engine để tạo một kết quả trông đúng.

Các model dbt bắt đầu từ bảng đã landing/chuẩn hóa theo hợp đồng; nó không tự xác định snapshot nguồn đã hoàn tất hay business version xóa lấy từ đâu.

Một incremental model chỉ lọc timestamp mới nhất có thể bỏ replay/correction ở phạm vi cũ. Giữ lineage/positions/version để lựa chọn affected scope đúng khi thực hành các phần tiếp theo.

### 16.4. Lakehouse và DataOps

Ghi qua engine/giao thức bảng/catalog tương thích, bảo vệ key/version/delete-state và thao tác replay. Một file raw có thật không tự chứng minh cả bảng đã commit hoặc người dùng đọc snapshot nhất quán.

Lưu owner nguồn/connector/raw/consumer, config redacted, version phần mềm và run evidence. Các bước stop/cleanup phải biết slot, offsets, topic và checkpoint nào còn cần cho bài phục hồi.

Không tự dọn slot/log/raw hoặc đổi namespace giữa hai phần thực hành mà không ghi lại; việc đó có thể làm mất đường tiếp tục đang được kiểm tra.

## 17. Bài nộp và tiêu chí chấp nhận

### 17.1. Checklist của người học

| Hạng mục | Điều cần nhìn thấy trong bài nộp |
|---|---|
| Phạm vi thử | Nguồn/database/schema/table/connector và owner rõ |
| Phiên bản | Giá trị thực quan sát, artifact/tag/digest khi có |
| Config | Body hợp lệ, tên đúng, không còn placeholder runtime, bản chia sẻ đã che bí mật |
| Baseline nguồn | O1 v2 100; O2 v1 60; count 2; sum 160 |
| Trạng thái | Status connector/task của đúng run, cùng timestamp |
| Snapshot evidence | Chứng cứ hoàn tất hoặc giới hạn cụ thể, không chỉ RUNNING |
| Record thật | Raw key/value và metadata Kafka cần, có phân biệt null |
| Mapping | Đường dẫn/kiểu/ý nghĩa từng field từ record thật |
| Positions | Source/Kafka/consumer phân biệt, không lấy số CSV thay số thực |
| Đối chiếu đầu log mô phỏng | Sau ba dòng tổng 195, next 12/21 và lý do từng dòng đúng |
| Giới hạn | Phần chưa thu/không hỗ trợ được ghi rõ, không giả PASS |
| Khả năng tiếp tục | Raw, version state và tài nguyên còn cần cho phần sau được nhận diện |

### 17.2. Những gì chưa được chứng minh chỉ từ bài này

Baseline đúng không tự chứng minh toàn bộ crash/replay cuối tình huống đã được chạy trên môi trường thật. Connector RUNNING không chứng minh mọi message đã vào warehouse hoặc tổng cuối 130 đã đạt.

Bài cần chuẩn bị evidence đúng để các bước sau kiểm tra những khẳng định đó. Không nộp một JSON mẫu như “thông điệp Debezium thật” hoặc ghi “đã kiểm thử” khi mới đọc hướng dẫn.

### 17.3. Thời điểm dọn môi trường

Chỉ dọn các tài nguyên thử khi biết phần thực hành tiếp theo không còn cần slot/offset/topic/raw/checkpoint tương ứng và có quy trình owner cho phép. Ghi danh sách tài nguyên đã tạo và trạng thái còn giữ.

Không cung cấp một lệnh xóa hàng loạt như cách kết thúc bài. Dọn một slot hoặc offset sai phạm vi có thể biến bài kiểm tra tiếp tục từ vị trí cũ thành một lần chụp mới khác nghĩa.

## 18. Bài tập tự kiểm tra

### Bài 1: Baseline và đơn vị

Baseline `phat-lai-cdc` gồm những order/version/amount nào? Count và tổng là bao nhiêu? Có được tự gọi amount là VND hoặc dùng metadata source.version làm version nghiệp vụ không?

### Bài 2: Cấu hình và scope

Trong nhánh PostgreSQL của bài, database, bảng, connector name, topic prefix, slot và publication có vai trò khác nhau thế nào? Vì sao địa chỉ database phải được xác minh từ worker chứ không chỉ từ terminal của người học?

Một publication có sẵn cho đúng bảng được chọn để giới hạn điều gì trong kế hoạch lab? Vì sao không tự xóa tài nguyên cũ để tên run01 dùng được?

### Bài 3: Validate và snapshot evidence

Config validate thành công và connector RUNNING có đủ kết luận baseline đã chụp xong không? Cần thêm những evidence nào và vì sao timestamp/scope của evidence quan trọng?

Nếu restart không phát snapshot mới, vì sao phải xem offset/mode/lịch sử trước khi reset?

### Bài 4: Message thật và mapping

Một người chỉ nộp ảnh after chứa O1, version 2, amount 100 nhưng không có key/topic/partition/offset/config. Bằng chứng đó thiếu gì?

Nếu converter hoặc SMT làm đổi hình dạng, có được dùng nguyên JSON path của một ví dụ khác không? Record value null khác amount null thế nào?

### Bài 5: Ba dòng đầu log

Từ snapshot, áp theo thứ tự P0/10 O1 v2 100, P1/20 O2 v2 75, P0/11 O1 v3 120. Ghi tổng sau mỗi dòng, quyết định và next positions của mỗi partition.

Vì sao không cộng 75 vào 60 hoặc cộng 100 lần nữa khi gặp O1 v2?

### Bài 6: Version xóa và tombstone

Trong phần phục hồi của tình huống, O1 được xóa ở version 4 rồi có tombstone và upsert cũ v3. Điều gì phải được giữ để upsert cũ không làm O1 sống lại?

Một hard delete khi hàng trước đó mang version 3 có tự tạo business delete version 4 chỉ nhờ Debezium không? Cần ghi điều gì nếu mapping chưa có dữ kiện thẩm quyền?

### Bài 7: Hồ sơ và lời khẳng định

Một manifest có expected count 2/sum 160 nhưng observed values còn null, source position chưa thu và message chỉ là JSON tự viết. Có được đánh PASS không?

Vì sao các mốc 195, 115, 130 và các next positions 12/21, 15/23 của tình huống không được điền tùy ý vào hồ sơ snapshot thực tế?

## 19. Gợi ý tự đối chiếu

**Bài 1:** O1 v2 amount 100, O2 v1 amount 60; count 2, tổng 160. Đề không ghi đơn vị tiền nên không tự thêm. Business version lấy từ cột nghiệp vụ đã ánh xạ; source.version là metadata phần mềm ở envelope, không thay cho nó.

**Bài 2:** Database/bảng là scope nguồn; connector là cấu hình task nguồn; topic prefix nhận diện namespace output; slot/publication thuộc cơ chế nguồn của nhánh lab. Worker có network/DNS khác terminal nên cần kiểm tra từ phạm vi kết nối thực. Publication riêng giúp kiểm soát bảng thử theo kế hoạch. Tài nguyên cũ có thể còn giữ offset/log hoặc đang được dùng; cần xác minh vòng đời/owner, không drop để ép một lần chạy mới.

**Bài 3:** Chưa đủ. Cần snapshot completion evidence đúng connector/run, raw snapshot record, mapping, state theo khóa và đối soát baseline, cùng positions đã thu ở các ranh giới. Mẫu cũ/nhầm connector không chứng minh lần chạy này. Initial/resume phụ thuộc mode và lịch sử offset thực, nên không reset để chữa một hành vi tiếp tục vốn có thể đúng.

**Bài 4:** Thiếu identity transport, key, bytes/raw nguồn, cách decode/config, marker/nguồn snapshot và lineage tới run. Không dùng path khác khi chưa kiểm tra message thật; SMT/converter có thể đổi hình dạng. Null value là thuộc tính toàn record, còn amount null là một field dữ liệu; chúng cần quy tắc khác và không được làm thành cùng một JSON giả.

**Bài 5:** Sau dòng đầu tổng 160, bỏ hiệu ứng lặp cùng O1 v2/nội dung; next P0/P1 = 11/20. Sau dòng hai tổng 175, O2 được thay bằng v2 75; next = 11/21. Sau dòng ba tổng 195, O1 thành v3 120; next = 12/21. Amount là giá trị thay thế và version theo order; cộng như delta sẽ sai.

**Bài 6:** Giữ mốc version xóa 4 trong state kiểm soát phiên bản của O1 dù row active đã mất. Tombstone null không được làm mất mốc; v3 cũ không được áp lại. Hard delete không tự chứng minh business version đã tăng từ 3 lên 4. Cần hợp đồng/dữ kiện nguồn hoặc mapping deletion version đã xác nhận; nếu chưa có, ghi blocker/giới hạn thay vì lấy offset/LSN hoặc một số tự tính làm version.

**Bài 7:** Không. Expected là kỳ vọng của đề, không phải quan sát thật; null và JSON tự viết không thay evidence. 195 là sau ba dòng mô phỏng, 115 là mốc dừng sau một phần thay đổi và 130 là kết quả phục hồi cuối. Các next positions đó thuộc log mô phỏng/tiến độ bài, không phải LSN, Kafka offset snapshot thực hay baseline ban đầu 160. Hồ sơ phải giữ đúng ranh giới và giá trị thực đã quan sát.

## 20. Ghi nhớ

Cấu hình nguồn thành công cần đi cùng baseline và bằng chứng snapshot có danh tính, thời điểm, mapping cùng vị trí đúng namespace. Thông điệp mô phỏng sau chuyển đổi không thay cho thông điệp Debezium thật được lưu trong môi trường thử.

Với `phat-lai-cdc`, giữ nguyên O1 v2 100 và O2 v1 60 làm baseline tổng 160. Business version, source position và Kafka offset có vai trò khác nhau; bảo toàn sự khác biệt đó để các bước tiếp tục/phát lại sau không làm mất hoặc nhân trạng thái đơn hàng.