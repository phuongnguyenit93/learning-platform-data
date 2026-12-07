# Đường ghi, WAL, vùng đệm và quá trình tạo dữ liệu bền vững

> **Chương: Bộ máy InfluxDB 3.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này đi sâu vào đường ghi của **InfluxDB 3 Core**, từ lúc nhận Line Protocol đến khi dữ liệu được xác nhận, có thể truy vấn, được ghi vào Write-Ahead Log (WAL), rồi chuyển thành Parquet trong object storage. Trọng tâm là phân biệt các vùng đệm, hiểu ý nghĩa của write acknowledgement, biết dữ liệu đang ở giai đoạn bền vững nào và cấu hình vận hành phù hợp với tải ghi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả thứ tự các bước trong write path của InfluxDB 3 Core.
2. Phân biệt write buffer trong RAM, WAL, queryable buffer, Parquet files và file cache.
3. Giải thích vì sao WAL là log có khả năng phục hồi, dù dữ liệu chưa được chuyển thành Parquet.
4. Phân biệt chế độ no_sync=false với no_sync=true và tác động của chúng tới thời điểm server xác nhận write.
5. Hiểu khi nào dữ liệu mới trở nên queryable và vì sao dữ liệu gần đây có thể chưa nằm trong Parquet.
6. Giải thích snapshot, WAL retention, wal-files-per-snapshot và gen1-duration.
7. Chọn object store phù hợp: local file, S3, Google Cloud Storage, Azure hoặc memory dùng cho kiểm thử.
8. Xử lý phản hồi HTTP, partial write, lỗi WAL buffer đầy và retry.
9. Nhận biết các thay đổi cấu hình theo mốc InfluxDB 3.11, 3.12 và 3.12.3.
10. Chẩn đoán write latency, thiếu dữ liệu, WAL backlog và lỗi persistence mà không nhầm cơ chế của TSM 1.x/2.x với Core 3.

## 2. Phạm vi và kiến trúc đang học

Bài này mô tả đường ghi của **InfluxDB 3 Core với Parquet storage engine**. InfluxDB 3 Core luôn ghi và lưu dữ liệu bằng Parquet storage engine. InfluxDB 3 Enterprise có thêm storage engine nâng cấp như một lựa chọn khác; không áp dụng máy móc các chi tiết của engine nâng cấp đó vào Core.

Trong InfluxDB 1.x/2.x, TSM engine sử dụng WAL, cache và các TSM files. InfluxDB 3 Core thay đổi kiến trúc lưu trữ: WAL và vùng đệm gần đây hỗ trợ write durability/low-latency query, còn Parquet là định dạng lưu trữ dữ liệu lâu dài. Vì vậy, tên gọi WAL vẫn xuất hiện nhưng không có nghĩa Core đang dùng nguyên vẹn write path TSM cũ.

Các thuật ngữ trong bài:

- **Write buffer:** vùng nhớ tiếp nhận dữ liệu sau khi validation.
- **WAL (Write-Ahead Log):** log ghi trước, lưu các write gần đây để có thể phục hồi.
- **Queryable buffer:** vùng dữ liệu gần đây đã qua WAL persistence và có thể được query.
- **Snapshot/Parquet persistence:** quá trình đưa dữ liệu cũ hơn trong vùng queryable sang các Parquet files.
- **Gen1 file:** Parquet file thuộc generation 1, được tổ chức theo khoảng thời gian gen1-duration.
- **In-memory cache:** cache các Parquet files gần đây để giảm lượt đọc object storage.

## 3. Toàn cảnh đường ghi

Một write request đi qua các bước chính:

```mermaid
flowchart TD
    A["Client / Telegraf / HTTP API"] --> B["Nhận request và xác thực"]
    B --> C["Kiểm tra Line Protocol, schema, timestamp"]
    C --> D["Write buffer trong RAM"]
    D --> E["WAL flush / persistence"]
    E --> F["Queryable buffer<br/>dữ liệu gần đây có thể query"]
    F --> G["Snapshot / Parquet persistence"]
    G --> H["Parquet files trong object storage"]
    H --> I["In-memory file cache"]
    F --> Q["Query recent data"]
    H --> Q
    I --> Q
```

| Giai đoạn | Dữ liệu nằm ở đâu? | Mục đích chính |
|---|---|---|
| Validation | Request/bộ phân tích | Loại dữ liệu sai cú pháp hoặc không hợp lệ |
| Write buffer | RAM | Gom write trước khi flush |
| WAL | Object storage hoặc backend lưu trữ đã cấu hình | Ghi bền vững các write gần đây |
| Queryable buffer | Buffer đọc gần đây | Cho phép query dữ liệu mới |
| Parquet persistence | Parquet files trong object storage | Lưu dữ liệu lâu dài, tối ưu scan |
| File cache | RAM | Giảm độ trễ khi đọc Parquet gần đây |

Các bước này có quan hệ nhưng không đồng nghĩa với nhau. Một request được nhận vào write buffer chưa chắc đã được xác nhận theo chế độ durability mặc định. Một điểm đã bền vững trong WAL chưa chắc đã được chuyển thành Parquet. Một Parquet file được cache trong RAM vẫn có bản lưu trữ gốc ở object store.

## 4. Bước 1 — Nhận và kiểm tra write request

InfluxDB 3 Core nhận dữ liệu theo Line Protocol qua API, client library, CLI hoặc Telegraf. Endpoint v3 là:

```http
POST /api/v3/write_lp
```

Một request có thể chứa nhiều point trong cùng batch:

```text
cpu,host=web-01 usage_user=12.4,usage_system=4.2 1796630400000000000
cpu,host=web-02 usage_user=8.7,usage_system=3.1 1796630400000000000
temperature,site=hcm,device=s01 value=28.5 1796630400000000000
```

Server kiểm tra request, cú pháp Line Protocol, quyền ghi, database, timestamp precision và tính hợp lệ của dữ liệu. Nếu field có kiểu xung đột với schema hiện tại, point có thể bị từ chối.

### 4.1. Timestamp precision là một phần của tính đúng đắn

API v3 hỗ trợ auto, nanosecond, microsecond, millisecond và second. Nếu bỏ precision, Core tự suy ra precision theo độ lớn timestamp. Trong môi trường ingest quan trọng, khai báo precision tường minh giúp tránh timestamp bị hiểu nhầm.

Ví dụ ghi nanosecond:

```bash
curl "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-binary 'temperature,site=hcm value=28.5 1796630400000000000'
```

Nếu timestamp thực tế là giây nhưng request khai báo nanosecond, điểm có thể nằm ở thời điểm rất xa quá khứ; nếu ngược lại, dữ liệu có thể nằm ở tương lai. Sai precision là một nguyên nhân thường gặp khiến người vận hành tưởng rằng write bị mất.

### 4.2. Partial write

Tham số accept_partial của /api/v3/write_lp mặc định là true. Điều này cho phép Core nhận phần point hợp lệ trong batch và từ chối các point sai. Một response 400 Bad Request có thể đồng nghĩa một phần batch đã được ghi thành công, chứ không nhất thiết toàn bộ request thất bại.

Vì vậy, khi nhận 400, hãy đọc response body và xác định:

- Những dòng nào bị từ chối.
- Lý do từ chối, ví dụ sai Line Protocol hoặc field type conflict.
- Có phần dữ liệu nào đã được ingest và queryable hay không.

Không retry toàn bộ batch vô điều kiện khi chưa hiểu trạng thái partial write, vì client có thể ghi lại các point đã được nhận.

## 5. Bước 2 — Write buffer trong RAM

Sau khi validation thành công, InfluxDB đưa dữ liệu vào **write buffer** trong bộ nhớ. Đây là vùng tiếp nhận write trước khi flush thành WAL.

Write buffer giúp server gom nhiều write lại, giảm số lần truy cập storage và tăng hiệu quả batch. Tuy nhiên, dữ liệu chỉ ở RAM chưa có cùng mức bảo vệ với dữ liệu đã được flush thành WAL bền vững.

Cần phân biệt:

- Request đã được parse/validate.
- Point đã được đưa vào write buffer.
- WAL đã được flush và lưu bền vững.
- Request đã được server xác nhận theo chế độ đồng bộ.

Đây là các mốc khác nhau. Không suy ra “client nhận HTTP success” có cùng ý nghĩa ở mọi chế độ; cần xem no_sync.

### 5.1. Tác động của memory pressure

Write buffer và các thao tác nội bộ dùng RAM. Quá trình chuyển dữ liệu thành Parquet cũng dùng execution memory pool. Nếu write workload lớn nhưng memory pool quá nhỏ, thời gian persistence có thể tăng, làm write latency tăng hoặc phát sinh lỗi bộ nhớ.

Tài liệu Core hiện mô tả mặc định exec-mem-pool-size là 20% RAM khả dụng. Với workload ghi nặng, hướng dẫn troubleshooting đề xuất cân nhắc khoảng 30–40% RAM khả dụng, sau khi đo thực tế và vẫn chừa đủ RAM cho hệ điều hành, cache và tiến trình khác.

Không tăng bộ nhớ theo cảm tính. Hãy theo dõi peak memory, write latency và thời gian persistence trong tải thực tế.

## 6. Bước 3 — WAL: Write-Ahead Log

WAL là log ghi trước, lưu các point mới được ghi. Nó giúp InfluxDB không phải chờ mỗi batch được chuyển ngay thành Parquet mới có thể bảo vệ dữ liệu.

Trong InfluxDB 3 Core:

- Write buffer được flush vào WAL theo chu kỳ.
- WAL được lưu trong object storage đã cấu hình.
- Mặc định wal-flush-interval là 1s.
- WAL tail là phần dữ liệu mới nhất chưa được lưu bền vững vượt ra ngoài WAL sang Parquet.
- Dữ liệu đã nằm trong WAL có thể được phục hồi sau khi tiến trình khởi động lại.

WAL là lớp bền vững cho dữ liệu gần đây, nhưng không phải định dạng lưu trữ dài hạn cuối cùng. Khi snapshot Parquet bao phủ dữ liệu, WAL cũ có thể được giữ thêm một thời gian rồi mới dọn theo chính sách giữ WAL.

### 6.1. Vì sao phải ghi WAL trước?

Giả sử một ứng dụng gửi metric CPU vào lúc 10:00:00. Nếu server chỉ giữ dữ liệu trong RAM và xác nhận ngay, một sự cố mất điện có thể làm mất dữ liệu đó. WAL cung cấp bản ghi có thể phục hồi sau restart.

WAL hỗ trợ hai mục tiêu:

1. **Durability:** bảo vệ write gần đây trước khi Parquet persistence diễn ra.
2. **Recovery:** phát lại dữ liệu WAL khi server khởi động để khôi phục trạng thái ghi gần đây.

WAL không có nghĩa dữ liệu đã được compaction thành file Parquet hoặc đã được tối ưu cho scan lịch sử. Nó là một giai đoạn riêng trong vòng đời dữ liệu.

### 6.2. WAL tail

WAL tail là phần dữ liệu gần nhất trong WAL mà Core chưa lưu bền vững vượt ra ngoài WAL sang Parquet. Khi WAL flush thành công vào object storage, WAL tail vẫn là dữ liệu bền vững; nó chỉ chưa được snapshot sang Parquet.

Do đó, có hai câu hỏi khác nhau:

- **Dữ liệu đã bền vững chưa?** Có thể đã bền vững trong WAL.
- **Dữ liệu đã nằm trong Parquet chưa?** Có thể chưa, nếu snapshot chưa bao phủ nó.

Không nên cảnh báo “mất dữ liệu” chỉ vì chưa thấy Parquet file mới ngay sau một write đã được xác nhận sau WAL persistence.

## 7. no_sync: thời điểm xác nhận write

Tham số no_sync quyết định server có chờ WAL persistence trước khi trả phản hồi hay không.

| Chế độ | Giá trị | Khi nào server trả response? | Trade-off |
|---|---|---|---|
| Mặc định | no_sync=false | Sau khi WAL persistence hoàn tất | Độ trễ write cao hơn một chút, bảo đảm durability mạnh hơn |
| Trả sớm | no_sync=true | Trước khi WAL persistence hoàn tất | Độ trễ thấp hơn, rủi ro mất dữ liệu cao hơn nếu sự cố xảy ra |

Ví dụ request mặc định:

```bash
curl "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond&no_sync=false" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-binary 'temperature,site=hcm value=28.5 1796630400000000000'
```

Ví dụ ưu tiên phản hồi sớm:

```bash
curl "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond&no_sync=true" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-binary 'temperature,site=hcm value=28.5 1796630400000000000'
```

no_sync=true phù hợp khi throughput/latency được ưu tiên và ứng dụng chấp nhận rủi ro durability trước WAL flush. Không dùng chế độ này cho dữ liệu không thể tái tạo, giao dịch quan trọng hoặc sự kiện kiểm toán nếu hệ thống không có cơ chế bảo vệ bổ sung.

**Quy tắc vận hành:** nếu dữ liệu quan trọng, giữ no_sync=false và chỉ xem một write hoàn tất sau khi server trả phản hồi đồng bộ thành công.

## 8. Bước 4 — Queryable buffer

Sau khi WAL persistence hoàn tất, dữ liệu được chuyển vào **queryable buffer** để các truy vấn có thể đọc được. Đây là vùng phục vụ dữ liệu gần đây, trước khi chúng được snapshot sang Parquet.

Theo cấu hình mặc định được tài liệu hóa:

- Core giữ tối đa khoảng 900 WAL files trong queryable buffer.
- Với flush interval mặc định 1 giây, con số này tương đương khoảng 15 phút dữ liệu.
- Khi Parquet persistence chạy, phần dữ liệu cũ hơn được chuyển sang Parquet.
- Dữ liệu mới nhất khoảng 5 phút tiếp tục được giữ trong bộ nhớ theo mô tả mặc định của durability guide.

Các mốc này là mặc định tài liệu, không phải SLA cố định cho mọi workload. Lưu lượng ghi, cấu hình WAL và thời điểm snapshot có thể ảnh hưởng lượng dữ liệu đang ở từng giai đoạn.

### 8.1. Queryable buffer không phải write buffer

| Đặc điểm | Write buffer | Queryable buffer |
|---|---|---|
| Thời điểm | Trước WAL persistence | Sau WAL persistence |
| Mục đích | Tiếp nhận/gom write | Phục vụ query dữ liệu gần đây |
| Trạng thái bền vững | Chưa được bảo vệ bởi WAL | Đã có WAL persistence |
| Tác động khi tăng kích thước | Tăng RAM dành cho write pending | Tăng RAM dành cho dữ liệu gần đây có thể query |

Nếu write request được xác nhận bằng no_sync=true, không nên giả định dữ liệu đã đi qua WAL persistence hoặc đã sẵn sàng cho query. Với chế độ mặc định, response được gửi sau WAL persistence.

## 9. Bước 5 — Snapshot và tạo Parquet files

WAL bảo vệ dữ liệu gần đây. Để lưu trữ và truy vấn dài hạn hiệu quả, InfluxDB 3 Core định kỳ chuyển dữ liệu cũ hơn từ queryable buffer sang **Parquet files** trong object storage.

Theo durability guide:

- Mặc định, quá trình persistence sang Parquet diễn ra mỗi 10 phút.
- Core ghi phần dữ liệu cũ hơn trong queryable buffer thành Parquet.
- Phần dữ liệu gần nhất khoảng 5 phút vẫn được giữ trong memory buffer.
- Quá trình chuyển đổi sang Parquet sử dụng exec-mem-pool-size.

Parquet là định dạng columnar, phù hợp với truy vấn phân tích quét một số cột trên nhiều hàng. Sau khi dữ liệu được lưu vào Parquet, truy vấn lịch sử có thể đọc từ object storage thay vì phụ thuộc vào WAL gần đây.

### 9.1. WAL persistence và Parquet persistence là hai mốc khác nhau

| Mốc | Ý nghĩa |
|---|---|
| WAL flush thành công | Write đã có bản ghi bền vững trong WAL |
| Dữ liệu queryable | Dữ liệu gần đây có thể được đọc qua query path |
| Parquet persistence thành công | Dữ liệu đã được ghi thành file Parquet |
| WAL retention cleanup | WAL files đã được snapshot có thể bị xóa khi vượt chính sách giữ |

Không đợi đến Parquet mới gọi WAL write là bền vững. Ngược lại, cũng không nhầm WAL persistence với việc đã có file Parquet.

### 9.2. Gen1 files và gen1-duration

gen1-duration quy định khoảng thời gian dữ liệu được sắp vào các Parquet files generation 1. Mỗi row được đưa vào file theo timestamp thuộc khoảng tương ứng.

Theo configuration reference hiện hành:

- Mặc định: 10m.
- Các duration được liệt kê: 1m, 5m, 10m.
- Các file này được gọi là Gen1 files.
- Trong InfluxDB 3 Enterprise, compactor có thể hợp nhất các generation thành file lớn hơn. Core không bao gồm storage engine nâng cấp đó.

gen1-duration không phải là chu kỳ Telegraf thu thập, cũng không phải trực tiếp là WAL flush interval. Dù giá trị mặc định của gen1-duration và Parquet persistence đều là 10 phút, hai khái niệm điều khiển khác nhau:

- wal-flush-interval: thời gian giữa các lần flush buffer vào WAL.
- wal-files-per-snapshot: số WAL files được xử lý trong một snapshot.
- gen1-duration: độ rộng thời gian mà Parquet Gen1 files được tổ chức theo timestamp.

Không thay đổi ba tham số này như thể chúng là một cấu hình duy nhất.

## 10. Bước 6 — In-memory cache cho Parquet

Sau khi Parquet files được tạo, InfluxDB 3 Core có thể đưa các file gần đây vào in-memory cache. Mục tiêu là giảm số lần đọc object storage khi truy vấn dữ liệu mới được persist.

Cache có tác dụng hiệu năng:

- Query lặp lại trên dữ liệu gần đây có thể đọc từ RAM.
- Giảm độ trễ và lưu lượng đọc object storage.
- Không thay thế bản Parquet gốc.
- Không phải là một lớp xác nhận durability độc lập.

Nếu cache bị evict hoặc tiến trình restart, hệ thống vẫn cần đọc dữ liệu từ object storage để nạp lại khi cần. Không được xóa hoặc thay đổi Parquet files bên dưới trong khi server đang sử dụng chúng.

## 11. Object storage quyết định nơi dữ liệu được lưu

InfluxDB 3 Core lưu Parquet và WAL trong object storage backend đã cấu hình. Các lựa chọn được tài liệu hóa gồm:

| Backend | Vị trí/lưu trữ | Ghi chú |
|---|---|---|
| file | Filesystem cục bộ | Mặc định; cần cấu hình data-dir |
| s3 | Amazon S3 | Cần bucket và credentials phù hợp |
| google | Google Cloud Storage | Cần bucket và service account |
| azure | Azure Blob Storage | Cần storage account và access key |
| memory | RAM | Hầu như không có object persistence; chỉ dùng thử nghiệm |
| memory-throttled | RAM có mô phỏng latency/throughput | Dùng kiểm thử hành vi tải, không dùng làm lưu trữ bền vững |

### 11.1. Ví dụ local file object store

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3
```

data-dir là bắt buộc khi dùng file object store. Mỗi tiến trình influxdb3 serve cần data directory riêng. Nếu nhiều host chia sẻ cùng object store, node-id phải duy nhất để tạo prefix object path không xung đột.

### 11.2. Không dùng memory object store cho dữ liệu cần bảo toàn

```bash
influxdb3 serve --object-store memory
```

Cấu hình này hữu ích để thử API hoặc kiểm tra logic ingest/query trong môi trường tạm. Nhưng tài liệu mô tả memory là gần như không có object persistence. Không dùng nó cho dữ liệu production cần phục hồi sau restart hoặc host failure.

### 11.3. Local file và cloud object store có đặc tính failure khác nhau

Với file, durability phụ thuộc filesystem, thiết bị lưu trữ và việc đồng bộ dữ liệu xuống disk. Với S3/GCS/Azure, durability phụ thuộc dịch vụ object storage, quyền truy cập, network và cấu hình credentials. Trong cả hai trường hợp, server chỉ có thể xác nhận write theo cơ chế WAL đã cấu hình; client vẫn cần kiểm tra HTTP response.

Không coi cache RAM hoặc ổ đĩa tạm của container là nơi lưu trữ bền vững nếu data-dir nằm trên filesystem ephemeral.

## 12. Các tham số WAL quan trọng

Bảng sau phản ánh cấu hình InfluxDB 3 Core trong tài liệu hiện hành. Luôn kiểm tra influxdb3 serve --help và config reference đúng bản cài đặt trước khi thay đổi.

| Tham số | Mặc định tài liệu | Vai trò |
|---|---:|---|
| wal-flush-interval | 1s | Chu kỳ flush write buffer sang WAL |
| wal-files-per-snapshot | 600 | Số WAL files được xử lý trong một snapshot |
| wal-max-buffered-writes | 100000 | Giới hạn write request chờ WAL flush |
| snapshotted-wal-files-to-keep | 300 | Số WAL files đã snapshot giữ lại trong object store |
| force-snapshot-mem-size | 50% | Ngưỡng bộ nhớ có thể kích hoạt forced snapshot |
| force-snapshot-max-age | 1h | Tuổi tối đa của WAL data chưa được snapshot trước khi ép snapshot |
| wal-replay-fail-on-error | false | Cách xử lý lỗi trong WAL replay |
| wal-replay-concurrency-limit | max(num_cpus, 10) | Giới hạn concurrency khi replay WAL |

### 12.1. wal-flush-interval

wal-flush-interval quyết định khoảng thời gian flush buffer vào WAL. Mặc định là 1 giây. Write chờ WAL confirmation có thể chờ tới khoảng thời gian này.

Tài liệu cấu hình lưu ý 100 ms là giá trị được khuyến nghị cho local disks trong trường hợp cần điều chỉnh. Flush thường xuyên hơn có thể giảm thời gian dữ liệu nằm trong write buffer, nhưng tăng số lượt I/O. Không giảm interval chỉ để theo đuổi con số latency mà chưa đo storage throughput và write workload.

Ví dụ cấu hình:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --wal-flush-interval 1s
```

### 12.2. wal-files-per-snapshot

wal-files-per-snapshot quy định số WAL files được xử lý trong một snapshot. Kết hợp với flush interval, giá trị này ảnh hưởng tần suất snapshot.

- Mặc định là 600.
- Với flush interval 1 giây, 600 files tương ứng xấp xỉ 10 phút.
- Đây là một cơ chế điều khiển snapshot, không phải retention của database.
- Giá trị lớn hơn có thể giảm tần suất snapshot nhưng giữ nhiều WAL data lâu hơn trước khi snapshot.
- Giá trị nhỏ hơn có thể tăng I/O và tần suất persistence.

### 12.3. wal-max-buffered-writes

Tham số này giới hạn số write requests đang chờ WAL flush. Mặc định là 100.000.

Trong **InfluxDB 3.12 trở lên**, giới hạn này được enforce. Khi buffer chạm giới hạn, các write mới có thể bị từ chối với HTTP 429 Too Many Requests và thông báo:

```text
wal buffer is full; writes are temporarily rejected, retry shortly
```

Client cần retry sau một khoảng chờ ngắn có backoff, đồng thời theo dõi xem WAL flush có đang bị chậm hoặc storage backend có vấn đề không. Không tăng giới hạn vô hạn để che giấu một storage bottleneck; buffer lớn hơn có thể làm tăng memory pressure và thời gian chờ.

### 12.4. snapshotted-wal-files-to-keep

Snapshot không đồng nghĩa WAL files bị xóa ngay. snapshotted-wal-files-to-keep quy định số WAL files đã snapshot còn giữ trong object store. Khi số file vượt ngưỡng, các file cũ hơn mới được dọn.

Mặc định hiện hành là 300. Việc giữ lại một lượng WAL đã snapshot hỗ trợ các thao tác recovery cần thiết theo cơ chế nội bộ. Không tự xóa các object WAL theo tên file hoặc timestamp bằng công cụ object storage.

### 12.5. Forced snapshot theo memory và age

Snapshot không chỉ được kích hoạt theo số lượng WAL files. Hai ngưỡng khác có thể ép snapshot:

- force-snapshot-mem-size: mặc định 50%, theo phần bộ nhớ khả dụng hoặc kích thước có đơn vị. Khi internal memory buffer đạt ngưỡng, hệ thống có thể ép snapshot.
- force-snapshot-max-age: mặc định 1 giờ. Khi WAL data cũ nhất chưa được snapshot đạt tuổi này, hệ thống ép snapshot dù chưa đủ số WAL files.

force-snapshot-max-age được bổ sung từ nhánh 3.11.5. Nó giúp giới hạn thời gian WAL data chờ snapshot ở workload rất ít write; nếu không có write mới, chỉ dựa vào file count có thể khiến dữ liệu chờ lâu.

### 12.6. WAL replay khi khởi động

Khi tiến trình khởi động lại, WAL data phải được replay/flush trước khi server nhận write mới. Đây là bước phục hồi trạng thái ghi gần đây.

wal-replay-concurrency-limit kiểm soát số tác vụ replay đồng thời. Giá trị mặc định được tính động, hiện tài liệu mô tả là max(num_cpus, 10). Đặt quá cao có thể gây OOM; đặt quá thấp có thể kéo dài startup khi WAL backlog lớn.

wal-replay-fail-on-error mặc định là false; tùy chọn này điều khiển server có fail khi replay gặp lỗi hay không. Không bật/tắt theo phỏng đoán: cần hiểu loại lỗi, khả năng phục hồi và quy trình vận hành của phiên bản cụ thể.

## 13. Snapshot và checkpoint metadata

Snapshot đưa WAL data vào giai đoạn lưu trữ tiếp theo. InfluxDB Core còn có checkpoint-interval để hợp nhất metadata snapshot thành checkpoint theo tháng, giúp giảm lượng metadata cần đọc khi khởi động.

- Mặc định checkpoint interval không bật.
- Khi bật, server tạo checkpoint định kỳ để khởi động nhanh hơn.
- Checkpoint không tự xóa các snapshot cũ.
- Snapshot và checkpoint là metadata điều phối persistence/recovery; không nhầm chúng với một bản backup độc lập của toàn bộ database.

Ví dụ:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --checkpoint-interval 1h
```

Chỉ bật checkpoint khi đã hiểu tác động đến startup và quản lý object store. Cấu hình này không thay thế backup hoặc quy trình phục hồi được kiểm thử.

## 14. Thời điểm xác nhận và khả năng phục hồi: các tình huống

Bảng dưới giúp hiểu điều gì xảy ra nếu có sự cố ở từng giai đoạn.

| Thời điểm sự cố | no_sync=false (mặc định) | no_sync=true |
|---|---|---|
| Trước khi request được validate | Request chưa được chấp nhận | Request chưa được chấp nhận |
| Sau validation, khi dữ liệu còn trong RAM và WAL chưa persistence | Server chưa gửi ACK thành công theo chế độ mặc định | Client có thể đã nhận ACK; dữ liệu vẫn có rủi ro mất khi sự cố xảy ra |
| Sau WAL persistence, trước Parquet snapshot | Client đã nhận ACK; dữ liệu có thể được phục hồi từ WAL | Nếu WAL đã persistence, dữ liệu được bảo vệ ở WAL |
| Sau Parquet persistence | Dữ liệu có bản lưu trong Parquet object storage | Dữ liệu có bản lưu trong Parquet object storage |
| Cache RAM bị mất | Có thể nạp lại Parquet từ object storage | Tương tự |

Đây là mô hình khái niệm. Mức bảo vệ cuối cùng còn phụ thuộc object store, filesystem, cấu hình đồng bộ và loại sự cố (process crash, host power loss, network partition hoặc mất object storage).

### 14.1. Process crash sau khi client nhận ACK

Với no_sync=false, ACK được gửi sau WAL persistence. Nếu tiến trình crash trước Parquet snapshot, WAL cung cấp dữ liệu để replay khi server khởi động lại, với điều kiện WAL object storage còn truy cập được và không bị hỏng.

### 14.2. Process crash khi no_sync=true

Nếu server trả ACK trước WAL persistence, client không thể coi response đó là bằng chứng dữ liệu đã bền vững. Một process/host failure xảy ra trước khi flush hoàn tất có thể làm mất các write đang chờ.

### 14.3. Object storage không truy cập được

Nếu backend object storage lỗi hoặc hết quyền, WAL/Parquet persistence có thể thất bại, khiến write đồng bộ không được xác nhận thành công. Hãy kiểm tra log, quyền IAM/service account, network, bucket/container và dung lượng/quota trước khi retry kéo dài.

### 14.4. Không thao tác trực tiếp lên WAL hoặc Parquet files

Không tự xóa, đổi tên, copy đè hoặc sửa object WAL/Parquet trong khi server đang hoạt động. Các file và metadata có quan hệ với snapshot sequence, catalog và recovery. Dùng API/CLI và quy trình backup/restore được tài liệu hóa cho phiên bản đang triển khai.

## 15. Xử lý phản hồi HTTP và retry

Một write client cần xử lý status code theo ý nghĩa thực tế:

| HTTP status | Ý nghĩa | Hành động |
|---|---|---|
| 204 No Content | Batch được ingest thành công | Ghi nhận thành công |
| 400 Bad Request | Một phần hoặc toàn bộ point bị từ chối | Đọc response body; sửa cú pháp/schema/precision; kiểm tra partial write trước retry |
| 401 Unauthorized | Token thiếu, sai hoặc không đủ quyền | Kiểm tra Authorization và quyền database |
| 404 Not Found | Database/resource không tồn tại | Kiểm tra tên database và resource |
| 429 Too Many Requests | WAL buffer đầy trong Core 3.12+ | Retry có backoff; điều tra flush backlog và storage |
| 500 Internal Server Error | Lỗi server | Lưu log/request context, điều tra trước retry |
| 503 Service Unavailable | Server tạm thời không nhận write | Tôn trọng Retry-After, retry có backoff |

### 15.1. Retry có kiểm soát

Một chiến lược retry hợp lý:

1. Với 429, chờ ngắn rồi retry bằng exponential backoff có jitter.
2. Với 503, ưu tiên giá trị Retry-After nếu có.
3. Với lỗi 400, không retry nguyên batch trước khi sửa dữ liệu lỗi.
4. Với 401/404, sửa token hoặc resource trước khi gửi lại.
5. Ghi log request ID, thời gian, database, số point và số lần retry.
6. Giới hạn retry và đưa batch thất bại vào hàng đợi/dead-letter để xử lý sau.

Không tạo vòng retry vô hạn khi object storage đang mất kết nối; điều đó có thể làm queue phía client và áp lực write buffer tăng thêm.

### 15.2. Đảm bảo thứ tự write

Tài liệu troubleshooting lưu ý: nếu cần InfluxDB xử lý các write theo đúng thứ tự gửi, hãy đợi response của request trước rồi mới gửi request kế tiếp. Gửi nhiều request đồng thời có thể tăng throughput, nhưng không nên dựa vào thứ tự hoàn tất giữa các request song song.

Với event có quan hệ thứ tự, cân nhắc batch hóa theo partition/thiết bị hoặc tuần tự hóa theo khóa nghiệp vụ, đồng thời vẫn tận dụng batch để giảm HTTP overhead.

## 16. Batching và Telegraf ở phía client

Telegraf thu thập metric, xử lý qua processor/aggregator plugin và gửi tới output plugin theo batch. Buffer phía Telegraf và WAL phía InfluxDB là hai thành phần khác nhau:

| Thành phần | Nơi chạy | Vai trò |
|---|---|---|
| Telegraf output batch | Agent Telegraf | Gom metric trước khi gửi request |
| Telegraf metric buffer | Agent Telegraf | Giữ metric khi output tạm thời ghi thất bại |
| InfluxDB write buffer | Server Core | Tiếp nhận write trong RAM trước WAL |
| InfluxDB WAL | Server/object storage | Bảo vệ write gần đây và hỗ trợ recovery |

Khi Telegraf không ghi được, output plugin có thể giữ metric trong metric buffer và thử flush lại khi write thành công. Nếu buffer đầy, metric cũ nhất có thể bị drop theo cơ chế Telegraf. Vì vậy, server WAL không thay thế được việc theo dõi buffer và dropped metrics ở agent.

### 16.1. Batch giảm overhead request

Thay vì gửi từng point một, gom nhiều dòng Line Protocol vào một HTTP request. Batch giúp giảm HTTP overhead. Tài liệu InfluxData thường khuyến nghị thử batch khoảng 5.000–10.000 points, nhưng workload thực tế có thể cần batch nhỏ hơn hoặc lớn hơn.

Không tăng batch chỉ để tối đa hóa points/request nếu payload quá lớn, latency cao hoặc partial write khó chẩn đoán. Hãy đo:

- Số point và field value mỗi batch.
- Kích thước request.
- Write response latency.
- Tỷ lệ 400, 429, 503.
- Telegraf buffer usage và dropped metrics.

### 16.2. Ví dụ output path

```text
Telegraf inputs
    -> processors / aggregators
    -> output batch
    -> HTTP write endpoint
    -> Core validation
    -> write buffer
    -> WAL
    -> queryable buffer
    -> Parquet
```

Nếu server trả 429 hoặc 503, Telegraf/client phải retry theo chính sách của output plugin. Nếu lỗi do field type conflict hoặc Line Protocol sai, retry liên tục không giải quyết được nguyên nhân.

## 17. Cấu hình object store và WAL theo môi trường

### 17.1. Môi trường phát triển

Có thể dùng local file object store:

```bash
influxdb3 serve \
  --node-id dev-node \
  --object-store file \
  --data-dir ./influxdb3-data
```

Dữ liệu được lưu trong thư mục ./influxdb3-data. Không đặt thư mục này trên volume ephemeral nếu cần giữ dữ liệu qua lần recreate container.

### 17.2. Môi trường production dùng S3

Mô hình cấu hình (không điền secret trực tiếp vào script chia sẻ):

```bash
influxdb3 serve \
  --node-id metrics-node-01 \
  --object-store s3 \
  --bucket metrics-prod \
  --aws-default-region ap-southeast-1
```

Credentials nên được cấp bằng cơ chế an toàn của môi trường (IAM role, environment/credential provider hoặc secret management phù hợp). Không commit access key vào repository hoặc file cấu hình không được bảo vệ.

### 17.3. Tách config khỏi quyết định durability

Có thể đặt options qua CLI hoặc environment variables. CLI options có độ ưu tiên cao hơn environment variables. Tên config đã thay đổi ở InfluxDB 3.11; khi nâng cấp, kiểm tra deprecation warnings và chuyển sang tên mới.

Không đổi wal-flush-interval, wal-files-per-snapshot, force-snapshot hoặc memory pool cùng lúc trong production nếu chưa có baseline. Thay từng tham số, đo write latency, query latency, memory, object I/O và recovery time.

## 18. Thay đổi tên và hành vi theo phiên bản

Một số khác biệt phiên bản cần nhớ:

| Phiên bản | Thay đổi liên quan đường ghi |
|---|---|
| Trước 3.11 | Một số options dùng tên cũ như wal-snapshot-size, wal-max-write-buffer-size, exec-mem-pool-bytes, force-snapshot-mem-threshold |
| 3.11.0 | Đổi nhiều tên config; tên cũ tiếp tục được chấp nhận dưới dạng deprecated aliases |
| 3.11.5 | Bổ sung force-snapshot-max-age để ép snapshot theo tuổi WAL chưa được snapshot |
| 3.12.0+ | wal-max-buffered-writes được enforce; buffer đầy trả HTTP 429 |
| 3.12.1 | Sửa lỗi WAL flush chạy song song có thể khiến acknowledged writes bị bỏ qua sau forced snapshot và restart |
| 3.12.3 | Với file object store, write và thư mục chứa file được sync xuống disk trước khi write hoàn tất; trước đó host crash/power loss có thể làm mất file mới |

Tên mới được khuyến nghị:

| Tên cũ | Tên mới |
|---|---|
| wal-snapshot-size | wal-files-per-snapshot |
| wal-max-write-buffer-size | wal-max-buffered-writes |
| exec-mem-pool-bytes | exec-mem-pool-size |
| force-snapshot-mem-threshold | force-snapshot-mem-size |
| Biến môi trường cũ INFLUXDB3_NUM_WAL_FILES_TO_KEEP | INFLUXDB3_SNAPSHOTTED_WAL_FILES_TO_KEEP / --snapshotted-wal-files-to-keep |

Tên cũ có thể vẫn hoạt động dưới dạng alias deprecated ở các bản hỗ trợ, nhưng nên chuyển cấu hình sang tên mới và kiểm tra log startup. Không suy luận một option từ tài liệu Enterprise upgraded storage engine là áp dụng cho Core Parquet engine.

## 19. Chẩn đoán write latency và WAL backlog

Khi write chậm hoặc có khoảng trống dữ liệu, kiểm tra theo thứ tự:

1. **Client:** HTTP timeout, batch size, retry, Telegraf buffer và dropped metrics.
2. **Validation:** Line Protocol, field type, timestamp precision, token và database.
3. **Write buffer:** memory pressure, số request đang chờ flush.
4. **WAL:** flush interval, lỗi object store, WAL buffer full, snapshot backlog.
5. **Parquet persistence:** thời gian tạo Parquet, execution memory pool, gen1-duration.
6. **Object storage:** latency, quota, network, IAM/service account, filesystem và dung lượng.
7. **Query availability:** xác nhận dữ liệu đã qua WAL persistence và queryable buffer.
8. **Response handling:** phân biệt 400 partial rejection, 429, 503 và lỗi auth/resource.

### 19.1. Bật log có mục tiêu

Core cho phép tăng log level riêng cho write buffer và WAL:

```bash
influxdb3 serve \
  --log-filter info,influxdb3_write_buffer=debug
```

Để trace WAL:

```bash
influxdb3 serve \
  --log-filter info,influxdb3_wal=trace
```

Log debug/trace có thể tạo lượng log lớn. Chỉ bật trong thời gian điều tra, ưu tiên component cụ thể và quay về mức log phù hợp sau khi xác định nguyên nhân.

### 19.2. Dấu hiệu và hướng xử lý

| Dấu hiệu | Nguyên nhân có thể | Việc cần kiểm tra |
|---|---|---|
| Write latency tăng theo chu kỳ khoảng 10 phút | Parquet persistence cần nhiều memory/I/O | exec-mem-pool-size, gen1-duration, object store latency |
| HTTP 429, thông báo WAL buffer full | Write requests chờ WAL flush đã chạm giới hạn | WAL flush, storage backend, client backoff |
| HTTP 503 | Server tạm thời không thể nhận write | Retry-After, server health, object store |
| HTTP 400 | Point bị từ chối hoặc partial write | Response body, Line Protocol, field type, precision |
| Write được ACK nhưng không query thấy ngay khi dùng no_sync=true | ACK xảy ra trước WAL persistence | Chờ persistence, xác minh response và query path |
| Startup lâu sau restart | WAL replay backlog lớn hoặc nhiều snapshot metadata | WAL files, replay concurrency, checkpoint |
| Query gần đây chậm hơn dự kiến | Dữ liệu chưa ở queryable buffer, file cache chưa nóng hoặc object storage chậm | WAL/queryable stage, Parquet cache và I/O |
| Dữ liệu mất sau host power failure | Storage backend hoặc phiên bản chưa bảo đảm sync như kỳ vọng | Phiên bản Core, file object store, filesystem, no_sync |

## 20. Tình huống thực tế: ingest metrics cảm biến liên tục

Giả sử hệ thống có 2.000 cảm biến, mỗi thiết bị gửi nhiệt độ và độ ẩm mỗi 10 giây.

### 20.1. Dòng dữ liệu

- Telegraf hoặc gateway gom metric thành batch.
- Client gửi Line Protocol tới /api/v3/write_lp.
- Core xác thực token, database, cú pháp và timestamp.
- Point vào write buffer.
- Mỗi chu kỳ WAL flush, dữ liệu được ghi bền vững vào object store.
- Sau WAL persistence, dữ liệu được đưa vào queryable buffer.
- Snapshot định kỳ chuyển dữ liệu cũ hơn thành Parquet.
- Query đọc dữ liệu gần đây từ queryable buffer và dữ liệu lịch sử từ Parquet; file cache giảm lượt đọc object store.

### 20.2. Quyết định durability

Nếu đây là telemetry vận hành có thể thu thập lại, đội vận hành có thể đánh giá no_sync=true để giảm write response latency. Nếu dữ liệu là chứng cứ sự cố, dữ liệu tài chính hoặc không thể tái tạo, giữ no_sync=false.

Không có lựa chọn đúng cho mọi workload; quyết định phải dựa vào giá trị dữ liệu, khả năng replay từ upstream và mục tiêu RPO.

### 20.3. Kiểm thử trước khi đưa vào production

1. Gửi batch hợp lệ và xác nhận 204.
2. Gửi một batch có một dòng sai để quan sát partial write và 400.
3. Gửi timestamp ở từng precision và kiểm tra thời điểm query.
4. Đo write latency với no_sync=false và true trong môi trường test.
5. Quan sát dữ liệu có thể query sau WAL flush.
6. Chờ Parquet persistence và xác nhận query lịch sử vẫn trả dữ liệu.
7. Thử restart có kiểm soát để kiểm tra WAL replay.
8. Thử object storage unavailable trong môi trường test và xác minh client retry.
9. Thử giới hạn WAL buffer trong test để xác nhận xử lý 429 trên Core 3.12+.
10. Kiểm tra file object store và backup trước khi triển khai production.

Không dùng thử nghiệm gây mất dữ liệu trên database production.

## 21. Bài tập thực hành có lời giải

### Bài tập 1 — Sắp xếp đúng write path

Sắp xếp các bước: Parquet, validation, WAL, write buffer, queryable buffer.

**Đáp án:**

1. Validation.
2. Write buffer.
3. WAL persistence.
4. Queryable buffer.
5. Parquet persistence.

Sau đó Parquet files gần đây có thể được đưa vào in-memory cache.

### Bài tập 2 — Phân biệt hai loại buffer

**Câu hỏi:** write buffer và queryable buffer khác nhau ở đâu?

**Đáp án:** write buffer giữ write trong RAM trước WAL persistence. Queryable buffer giữ dữ liệu gần đây sau WAL persistence để query. Queryable buffer là dữ liệu đã có WAL backing; write buffer chưa có cùng mốc durability.

### Bài tập 3 — no_sync=true có ý nghĩa gì?

**Câu hỏi:** Client nhận response thành công với no_sync=true; có thể kết luận dữ liệu đã bền vững trong WAL không?

**Đáp án:** không. no_sync=true cho phép server trả response trước khi WAL persistence hoàn tất. Client đã nhận ACK sớm nhưng vẫn có rủi ro mất dữ liệu nếu sự cố xảy ra trước persistence.

### Bài tập 4 — WAL tail có phải dữ liệu chưa được lưu không?

**Đáp án:** WAL tail là dữ liệu chưa được persist vượt ra ngoài WAL sang Parquet. WAL đã được flush vào object store vẫn là lớp bền vững; nó chưa nằm trong Parquet không đồng nghĩa dữ liệu chưa được bảo vệ.

### Bài tập 5 — Hai tham số cùng mặc định 10 phút

**Câu hỏi:** gen1-duration=10m có giống chu kỳ WAL flush không?

**Đáp án:** không. WAL flush mặc định 1 giây. gen1-duration tổ chức Parquet Gen1 files theo khoảng timestamp. Snapshot cadence lại liên quan wal-files-per-snapshot và các ngưỡng forced snapshot.

### Bài tập 6 — WAL buffer đầy

**Câu hỏi:** Core 3.12+ trả 429 với thông báo WAL buffer full. Client nên làm gì?

**Đáp án:** retry có backoff và jitter, kiểm tra WAL flush/object storage, giảm tốc độ gửi hoặc điều chỉnh batch/concurrency. Không tăng buffer vô hạn để che giấu bottleneck.

### Bài tập 7 — Query không thấy dữ liệu mới

**Câu hỏi:** Client dùng no_sync=true, nhận response sớm nhưng query ngay chưa thấy điểm. Nên kiểm tra điều gì?

**Đáp án:** xác nhận WAL persistence đã hoàn tất và dữ liệu đã chuyển vào queryable buffer; đồng thời kiểm tra write response, database, precision và query time range. Không xem ACK sớm là bằng chứng dữ liệu đã queryable.

### Bài tập 8 — Object store memory

**Câu hỏi:** Có thể dùng object-store memory cho dữ liệu production cần phục hồi sau restart không?

**Đáp án:** không. Memory object store gần như không có object persistence. Dùng file trên storage bền vững hoặc backend object storage phù hợp.

### Bài tập 9 — Restart sau khi WAL đã flush nhưng chưa có Parquet

**Đáp án:** WAL data có thể được replay khi khởi động lại. Server phải xử lý WAL replay trước khi nhận write mới. Đây là một lý do WAL tồn tại trước Parquet persistence.

### Bài tập 10 — Vì sao không nên xóa WAL files bằng tay?

**Đáp án:** WAL files liên quan tới snapshot sequence, metadata và recovery. Xóa thủ công có thể làm dữ liệu chưa được Parquet hóa không thể phục hồi hoặc khiến trạng thái metadata không nhất quán. Dùng cơ chế quản trị chính thức.

## 22. Checklist triển khai và vận hành

- [ ] Đã xác nhận đúng sản phẩm là InfluxDB 3 Core Parquet engine.
- [ ] Đã phân biệt write buffer, WAL, queryable buffer, Parquet và file cache.
- [ ] Đã chọn object store có persistence phù hợp với yêu cầu dữ liệu.
- [ ] Nếu dùng file, đã cấu hình data-dir trên storage bền vững.
- [ ] Không dùng memory object store cho dữ liệu production cần phục hồi.
- [ ] Đã xác định timestamp precision và kiểm tra dữ liệu mẫu.
- [ ] Đã chọn no_sync theo mục tiêu RPO và latency.
- [ ] Client kiểm tra response body khi có 400 partial write.
- [ ] Client retry 429/503 có backoff và giới hạn.
- [ ] Đã kiểm tra wal-flush-interval và wal-files-per-snapshot.
- [ ] Đã hiểu gen1-duration khác snapshot cadence.
- [ ] Đã kiểm tra memory pool và thời gian Parquet persistence.
- [ ] Đã có quy trình WAL replay/restart và backup.
- [ ] Đã kiểm tra các config rename ở 3.11 và WAL limit ở 3.12+.
- [ ] Đã kiểm tra phiên bản 3.12.3 hoặc bản vá mới hơn phù hợp với môi trường.
- [ ] Không xóa hoặc sửa WAL/Parquet objects trực tiếp.
- [ ] Đã kiểm thử lỗi object store và retry trước khi triển khai.
- [ ] Đã giám sát Telegraf metric buffer tách biệt với server WAL.
- [ ] Đã ghi lại cấu hình, response semantics và quy trình khôi phục cho đội vận hành.

## 23. Phạm vi phiên bản và các giới hạn cần nhớ

Bài này mô tả **InfluxDB 3 Core với Parquet storage engine**, đối chiếu tài liệu cấu hình và release notes đến nhánh 3.12.x.

- Core dùng Parquet storage engine; Enterprise có thể có upgraded storage engine riêng.
- no_sync ảnh hưởng thời điểm ACK so với WAL persistence.
- wal-max-buffered-writes được enforce từ 3.12 và có thể trả 429.
- Một số option được đổi tên ở 3.11; tên cũ có thể còn được hỗ trợ dưới dạng deprecated alias.
- Bản 3.12.1 sửa lỗi liên quan WAL flush và forced snapshot có thể làm mất acknowledged writes sau restart trong tình huống lỗi cụ thể.
- Bản 3.12.3 sửa durability của file object store bằng cách sync file và thư mục trước khi write hoàn tất.
- Không lấy các tham số compaction của Enterprise upgraded storage engine để suy luận hành vi Core.

Luôn kiểm tra tài liệu đúng phiên bản, influxdb3 serve --help, release notes và môi trường object storage thực tế trước khi áp dụng config vào production.

## 24. Kết luận

Đường ghi của InfluxDB 3 Core có nhiều mốc cần hiểu riêng: dữ liệu được validate, đưa vào write buffer, flush vào WAL, chuyển sang queryable buffer, rồi được snapshot thành Parquet. WAL bảo vệ dữ liệu gần đây và hỗ trợ recovery; Parquet là định dạng lưu trữ dài hạn; in-memory cache giúp tăng tốc truy vấn dữ liệu Parquet gần đây.

Quyết định quan trọng nhất đối với độ bền vững là thời điểm server xác nhận write. no_sync=false mặc định chờ WAL persistence; no_sync=true giảm latency nhưng trả response trước khi persistence hoàn tất. Bên cạnh đó, object store, WAL flush, snapshot, memory pool và retry behavior đều ảnh hưởng độ tin cậy của ingest. Nắm đúng các giai đoạn này giúp đội vận hành phân biệt write đã được nhận, write đã bền vững trong WAL và dữ liệu đã được lưu thành Parquet.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 3 Core — *Data durability and write path*, validation, write buffer, WAL, queryable buffer, Parquet và cache: https://docs.influxdata.com/influxdb3/core/reference/internals/durability/
2. InfluxDB 3 Core — *Configuration options*, object store, memory, WAL, snapshot, Gen1 và cache settings: https://docs.influxdata.com/influxdb3/core/reference/config-options/
3. InfluxDB 3 Core — *Storage engine*, Parquet storage engine của Core và khác biệt với Enterprise: https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/
4. InfluxDB 3 Core — *Write data with the v3 write_lp API*, no_sync, accept_partial và timestamp precision: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
5. InfluxDB 3 Core — *Troubleshoot write issues*, HTTP status, partial writes, memory và debug logs: https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/
6. InfluxDB 3 Core — *Glossary*, WAL, WAL tail và durability through restart: https://docs.influxdata.com/influxdb3/core/reference/glossary/
7. InfluxDB 3 Core — *Release notes*, thay đổi durability và cấu hình trong 3.11–3.12.3: https://docs.influxdata.com/influxdb3/core/release-notes/
8. InfluxDB 3 Core — *Write data using the CLI*, no-sync, timestamp precision và write behavior: https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/
