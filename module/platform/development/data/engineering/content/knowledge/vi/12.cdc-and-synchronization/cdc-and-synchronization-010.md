# Đánh giá công cụ CDC và mức ảnh hưởng tới hệ thống nguồn

Một công cụ CDC có thể chuyển nhiều sự kiện mỗi giây nhưng vẫn không phù hợp nếu snapshot làm chậm giao dịch nghiệp vụ, một phiên consumer dừng khiến log nguồn tăng quá mức hoặc việc phục hồi bỏ sót delete. Đánh giá cần chứng minh cả tính đúng của dữ liệu lẫn khả năng bảo vệ nguồn trong những trạng thái bình thường và khi có sự cố.

Đối tượng đánh giá không chỉ là tên sản phẩm. Đó là một cấu hình triển khai cụ thể: phiên bản nguồn, connector, chế độ snapshot, vị trí đọc, tài nguyên, sink và cơ chế lưu tiến độ. Bài học hướng dẫn xây tiêu chí, thiết kế PoC và đọc kết quả để chọn cấu hình CDC phù hợp cho kho dữ liệu hoặc lakehouse.

Sau bài học, bạn có thể:

- So sánh các cơ chế CDC theo loại tác động lên nguồn.
- Xác định điều kiện bắt buộc trước khi chấm điểm công cụ.
- Đo ảnh hưởng trong snapshot, streaming, bắt kịp và phục hồi.
- Phân biệt tài nguyên nguồn với tài nguyên connector và sink.
- Ước lượng backlog, nhu cầu giữ log và khả năng bắt kịp.
- Viết kết luận có bằng chứng, cấu hình và giới hạn áp dụng.

## 1. Bắt đầu bằng hợp đồng dữ liệu và giới hạn nguồn

Trước khi chọn công cụ, hãy xác định dữ liệu đích cần thể hiện điều gì:

- Chỉ trạng thái mới nhất hay mọi thay đổi committed?
- Cần insert, update, hard delete, truncate hoặc đổi khóa không?
- Cần after-image đầy đủ, before-image hay transaction metadata?
- Có yêu cầu nhất quán giữa nhiều hàng/bảng không?
- Snapshot ban đầu phải hoàn tất trong bao lâu?
- Độ trễ được đo đến journal, bảng đích hay thời điểm người dùng đọc được?
- Sau dừng hoặc failover, mức mất dữ liệu và thời gian phục hồi chấp nhận được là gì?
- Những schema và kiểu dữ liệu nào phải được bảo toàn?

Nếu cần lịch sử mọi thay đổi, một cơ chế chỉ thăm dò trạng thái hiện tại định kỳ có thể bỏ qua các giá trị trung gian. Nếu cần hard delete, polling theo `updated_at` không tự biết một hàng đã biến mất khi không có cơ chế bổ sung.

Bên cạnh yêu cầu dữ liệu, ghi rõ giới hạn nguồn: ngân sách CPU/I/O, độ trễ giao dịch, thời gian khóa, dung lượng log, quyền truy cập, thay đổi cấu hình được phép và cửa sổ vận hành.

Một yêu cầu có thể kiểm tra được là:

> Trong các pha được hỗ trợ, p95 độ trễ giao dịch nghiệp vụ không tăng quá 10% so với baseline tương ứng; p99 không vượt ngưỡng tuyệt đối đã đặt; snapshot và phục hồi vẫn phải đáp ứng tiêu chí đúng dữ liệu.

Các con số phải đến từ hệ thống đang đánh giá. Không có một tỷ lệ overhead chuẩn áp dụng cho mọi nguồn.

## 2. So sánh cơ chế thu thập, không suy từ nhãn sản phẩm

| Cơ chế | Nơi tạo chi phí | Khả năng cần xác minh |
|---|---|---|
| Đọc transaction log | Ghi log theo cấu hình, đọc/giải mã, giữ log và truyền dữ liệu | Snapshot nối log, delete, schema, transaction, failover |
| Polling bảng nguồn | Truy vấn lặp, index/scan, bộ nhớ đệm, kết nối | Mốc tăng dần, cập nhật cùng timestamp, delete, giá trị trung gian |
| Trigger ghi bảng thay đổi | Đường ghi nghiệp vụ, log bổ sung, bảng change và dọn dẹp | Rollback/transaction, độ trễ ghi, lỗi trigger, retention |
| Ứng dụng phát sự kiện/outbox | Thay đổi ứng dụng, ghi outbox, publisher và dọn dẹp | Tính nguyên tử với nghiệp vụ, độ phủ mọi đường ghi, replay |

Đọc log có thể tránh việc liên tục quét các bảng để tìm hàng thay đổi, nhưng vẫn có chi phí. Polling có thể đủ cho một bảng nhỏ với hợp đồng đơn giản, nhưng cần đo truy vấn và kiểm tra giới hạn ngữ nghĩa. Trigger có thể có tác động trực tiếp lên transaction ghi. Outbox cung cấp sự kiện theo hợp đồng ứng dụng nhưng không tự bao phủ những thay đổi được ghi ngoài các đường ứng dụng đã tích hợp.

Không kết luận “log-based không ảnh hưởng nguồn” hoặc “managed service không dùng tài nguyên nguồn”. Cơ chế nguồn vẫn hoạt động dù tiến trình connector được chạy ở hạ tầng khác.

### Vị trí lọc quyết định chi phí nào được giảm

Nếu bộ lọc chỉ chạy sau khi connector đã đọc và giải mã log, nó có thể giảm lưu lượng downstream nhưng không loại hết chi phí capture tại nguồn. Nếu nguồn hoặc publication hỗ trợ lọc sớm, tác động lại khác.

Hỏi rõ bộ lọc bảng/cột/hàng được thực hiện ở đâu. Số sự kiện đầu ra thấp không chứng minh source log hoặc công việc giải mã cũng thấp tương ứng.

### Một công cụ có nhiều cấu hình tác động khác nhau

Cùng connector nhưng snapshot một luồng, nhiều luồng, dùng read replica hoặc dùng chunk có thể tạo tải khác nhau. Bản thử phải ghi rõ các cấu hình này.

Ví dụ tài liệu Debezium MySQL mô tả các workflow snapshot có global read lock hoặc table-level lock, tùy môi trường và cấu hình. Thời gian giữ lock cũng phụ thuộc chế độ; không gộp mọi snapshot thành một nhận xét “không khóa” hoặc “khóa suốt lần quét”. [Debezium MySQL: Snapshots](https://debezium.io/documentation/reference/stable/connectors/mysql.html#mysql-snapshots)

## 3. Chốt điều kiện bắt buộc trước khi chấm điểm

Một cấu hình không đáp ứng điều kiện bắt buộc không nên được bù bằng điểm giá rẻ hoặc thông lượng cao.

| Điều kiện | Bằng chứng cần có |
|---|---|
| Hỗ trợ đúng phiên bản/topology nguồn | Tài liệu tương ứng phiên bản, thử kết nối và luồng dữ liệu |
| Đủ semantics dữ liệu | Fixture insert/update/delete, khóa, transaction và rollback |
| Bootstrap không bị hở | Snapshot và luồng thay đổi khớp tại ranh giới xác nhận |
| Kiểu/schema đúng | Decimal, thời gian, bytes, null, cột thay đổi và replay lịch sử |
| Phục hồi không mất hoặc nhân tác dụng sai | Restart/crash, checkpoint và đối soát từng khóa |
| Ảnh hưởng nguồn trong giới hạn | Số đo nghiệp vụ, CPU/I/O/lock/log theo từng pha |
| Đủ quyền và khả năng triển khai | Danh sách quyền, cấu hình nguồn, mạng và cách quản lý bí mật |
| Quan sát và vận hành được | Lag, retention, lỗi, checkpoint, runbook và chủ sở hữu |

Danh sách cần được điều chỉnh theo hợp đồng thực tế. Không thêm một tính năng không cần thiết thành điều kiện loại chỉ vì một sản phẩm có nó.

Nếu một connector không hỗ trợ DDL tự động nhưng tổ chức có migration phối hợp đáp ứng yêu cầu, vẫn có thể phù hợp. Ngược lại, ghi “hỗ trợ schema evolution” chưa đủ nếu một thay đổi cụ thể làm mất precision hoặc không replay được dữ liệu cũ.

Mức bảo đảm cũng phải xét toàn đường đi. Connector có checkpoint tốt không tự làm sink lũy đẳng. Một broker nhận đúng một bản không chứng minh hàng cuối cùng ở đích chỉ được áp dụng một lần.

## 4. Lập hồ sơ cho từng cấu hình ứng viên

Mỗi ứng viên cần một bản cấu hình có thể tái hiện:

```text
candidate_id
product_and_connector_version
source_engine_version
source_topology_and_endpoint
capture_mechanism
snapshot_mode_and_parallelism
included_tables_and_columns
row_image_or_replica_identity_settings
source_retention_settings
connector_cpu_memory_disk
transport_and_network
target_engine_and_write_mode
checkpoint_and_schema_history_storage
config_version
test_dataset_and_workload_version
```

Không lưu mật khẩu hoặc token trong báo cáo. Giữ tham chiếu cấu hình được quản lý và đủ thông tin để người khác biết đã thử những gì.

Tách rõ phần nào được tài liệu xác nhận, phần nào đã đo, phần nào chỉ suy luận và phần nào chưa kiểm tra. Ví dụ:

| Khẳng định | Loại bằng chứng |
|---|---|
| Connector hỗ trợ topology X | Tài liệu phiên bản và điều kiện triển khai |
| p95 nguồn tăng 7% khi snapshot | Phép đo trên workload, cấu hình và khoảng thời gian đã ghi |
| Có thể giảm tải bằng replica | Giả thuyết cần thử, chưa phải kết quả |
| Failover không cần snapshot lại | Chỉ kết luận sau xác minh điều kiện và diễn tập phù hợp |

Không coi tài liệu của phiên bản hiện tại là bằng chứng cho một bản cũ đang được triển khai. Khi thư viện, nguồn hoặc cấu hình thay đổi, xác định những kết luận nào cần thử lại.

## 5. Tách chi phí bật tính năng và chi phí chạy connector

Một PoC có thể đánh giá thấp ảnh hưởng nếu baseline đã bao gồm một phần chi phí CDC nhưng báo cáo không nói rõ.

Có thể chia các giai đoạn:

| Giai đoạn | Cấu hình | Mục đích |
|---|---|---|
| B0 | Nguồn như trước kế hoạch CDC | Mốc tác động tổng thể |
| B1 | Đã bật các cấu hình/logging cần thiết, chưa chạy capture | Chi phí chuẩn bị ở nguồn |
| B2 | Capture streaming ổn định | Chi phí capture liên tục |
| B3 | Snapshot cùng tải nghiệp vụ | Chi phí bootstrap |
| B4 | Dừng/giảm tốc downstream rồi bắt kịp | Retention, backlog và tải phục hồi |
| B5 | Sau khi kết thúc thử và xử lý tài nguyên | Xác nhận không còn tải/tài nguyên không được quản lý |

B1 có thể đòi thay cấu hình hoặc restart tùy engine. Đây là một phần của kế hoạch triển khai, không được ẩn khỏi chi phí chỉ vì phép đo B2 bắt đầu sau đó.

B0 và các pha sau cần có workload nghiệp vụ so sánh được. Nếu nguồn xử lý ít transaction hơn trong B3, CPU thấp chưa chắc là ít overhead; có thể giao dịch đang bị chặn.

Đo cả tốc độ yêu cầu gửi vào, số transaction thành công, lỗi/timeout và độ trễ. Chỉ so một biểu đồ CPU hoặc throughput hoàn tất sẽ không tách được nguồn chạy nhẹ hơn với nguồn đang không phục vụ kịp.

## 6. Những ảnh hưởng lên nguồn cần quan sát

### CPU, I/O, mạng và bộ nhớ đệm

Snapshot đọc nhiều dữ liệu có thể cạnh tranh I/O với giao dịch nghiệp vụ và thay đổi dữ liệu đang nằm trong cache. Tăng song song snapshot có thể giảm thời gian quét nhưng làm đỉnh tải nguồn cao hơn.

Streaming tạo công việc đọc/giải mã log và truyền dữ liệu. Row image rộng, cột lớn hoặc nhiều bảng có thể thay đổi số byte trên mỗi event đáng kể, dù số event/giây không đổi.

Phân biệt CPU nguồn, CPU connector và CPU sink. Một phép nén chạy trên connector không được ghi là chi phí CPU tại nguồn; song nó vẫn có thể làm capture chậm và kéo dài retention ở nguồn.

### Lock và transaction dài

Snapshot nhất quán có thể dùng transaction/read view kéo dài hoặc những lock ngắn tại một số giai đoạn. Cần đo thời gian chờ và giao dịch bị ảnh hưởng, không chỉ thời gian chương trình giữ lock thành công.

Một lock định nghĩa là “ngắn” trong tài liệu vẫn có thể chờ lâu khi gặp transaction hoặc DDL khác. Ngược lại, không nên giả định toàn bộ thời gian snapshot là thời gian chặn ghi.

### Retention và khả năng thu hồi phiên bản cũ

Nguồn có thể phải giữ log hoặc các phiên bản cần thiết lâu hơn vì snapshot/consumer còn cần. Đây là tác động xuất hiện theo thời gian, không nhất thiết lộ trong bài thử streaming vài phút.

PostgreSQL mô tả replication slot tồn tại độc lập với kết nối và có thể giữ WAL hoặc tài nguyên cần thiết ngay cả khi consumer dừng. Do đó, “đã stop connector” không đồng nghĩa “nguồn không còn chịu tác động”. [PostgreSQL: Logical decoding and replication slots](https://www.postgresql.org/docs/current/logicaldecoding-explanation.html)

### Kiểm tra chất lượng cũng có thể tạo tải

Các truy vấn đối soát toàn bảng hoặc checksum ở nguồn có thể tốn CPU/I/O riêng. Nếu chúng chạy đồng thời trong PoC, ghi nhận để không quy toàn bộ tải cho capture.

Muốn giảm tải đối soát, có thể chọn phạm vi/chunk và lịch chạy phù hợp, nhưng phải giữ mức chứng minh tính đúng đã yêu cầu. Lấy ít mẫu hơn không tự chứng minh đầy đủ hơn.

## 7. Định nghĩa số đo trước khi chạy

Một bảng số đo nên ghi tên, đơn vị, nơi đo, cách lấy mẫu và ý nghĩa của mỗi đại lượng.

| Mục tiêu | Số đo phù hợp | Điều không nên suy ra |
|---|---|---|
| Trải nghiệm nghiệp vụ | p50/p95/p99, timeout, lỗi và transaction hoàn tất | CPU thấp nghĩa là giao dịch không bị chậm |
| Tải nguồn | CPU, read/write byte, IOPS, latency storage, kết nối | CPU connector là CPU nguồn |
| Chặn giao dịch | Lock wait, blocked transaction, thời gian transaction | Thời gian snapshot bằng thời gian khóa ghi |
| Giữ lịch sử | Log còn cần, dung lượng trống, tuổi/vị trí cũ nhất | Số byte log bằng số event thuộc bảng capture |
| Capture | Tốc độ nhận, frontier bền vững, độ trễ capture | Đã capture nghĩa là đích đã áp dụng |
| Apply | Tốc độ commit đích, backlog, độ trễ công bố | Event đến sink nghĩa là đã nhìn thấy được trong query |
| Tính đúng | Khóa/giá trị thiếu, thừa, sai; delete và transaction | Lag thấp chứng minh dữ liệu đúng |
| Vận hành | Thời gian phục hồi, số bước thủ công, số lần snapshot lại | Tự restart nghĩa là đã khôi phục liên tục |

### Độ trễ cần điểm đầu và điểm cuối

Một định nghĩa kiểm thử có thể là:

```text
E2E lag của event
    = thời điểm hàng đúng được công bố ở đích
      - thời điểm thay đổi được nguồn công nhận committed
```

Cần hiểu timestamp nguồn có thật sự biểu diễn commit không, đồng hồ có đồng bộ không và cách quan sát ở đích có thêm chu kỳ polling nào. Nếu chỉ có timestamp nghiệp vụ được ghi trước commit, không gắn nhãn đó là commit-to-visible latency chính xác.

Có thể dùng transaction/event ID đối chứng trong workload thử, hoặc heartbeat có chủ đích. Nếu heartbeat tạo thêm ghi vào nguồn, giữ tần suất nhỏ được xác định và tính nó vào thiết kế thử.

Một số công cụ có metric riêng cho capture và target. Ví dụ AWS DMS cung cấp `CDCLatencySource` và `CDCLatencyTarget` với định nghĩa riêng để hỗ trợ khoanh vùng. Không so các metric khác tên/ngữ nghĩa giữa sản phẩm như thể chúng cùng là commit-to-visible lag, cũng không tự lấy hiệu hai metric làm một phép đo mới chưa được xác nhận. [AWS DMS: Monitoring and metrics](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Monitoring.html)

### Phần trăm và điểm phần trăm

Nếu CPU nguồn tăng từ 45% lên 51%:

```text
Mức tăng tuyệt đối = 6 điểm phần trăm
Mức tăng tương đối = (51 - 45) / 45 ≈ 13,33%
```

Nếu p95 giao dịch từ 20 ms lên 21,5 ms, mức tăng tương đối là 7,5%. Ghi rõ cách tính để tránh báo “tăng 6%” cho hai ý nghĩa khác nhau.

Khi baseline gần 0, tỷ lệ tương đối có thể gây hiểu nhầm. Dùng cả giá trị tuyệt đối và chênh lệch. Giữ các percentile cùng cách tính và cùng loại giao dịch khi so sánh.

Không lấy trung bình p95 của các cửa sổ rồi gọi là p95 toàn bộ request. Nên giữ histogram hoặc dữ liệu phân phối đủ để tổng hợp đúng, hoặc báo rõ đang dùng giá trị theo từng cửa sổ.

## 8. Thiết kế workload đại diện

PoC cần nhiều hơn một bảng nhỏ chỉ có insert. Bộ dữ liệu và thao tác nên phản ánh:

- Kích thước bảng, số bảng và phân bố số hàng.
- Khóa đơn/khóa ghép, bảng thiếu khóa nếu thực tế có.
- Dòng hẹp, dòng rộng, cột lớn và dữ liệu ít/nhiều thay đổi.
- Tỷ lệ insert/update/delete và số hàng mỗi transaction.
- Một khóa bị update nhiều lần, transaction dài, rollback.
- Giờ tải thường, tải đỉnh, batch nghiệp vụ và bảo trì chạy đồng thời.
- Các kiểu dữ liệu có rủi ro như decimal, timezone, Unicode, bytes.
- Schema đổi và đường phục hồi sau sự cố.

Kích thước log không chỉ phụ thuộc số hàng thay đổi. Update dòng rộng, cấu hình row image, index và hành vi engine có thể làm số byte khác nhau. Báo cả event/giây và byte/giây ở những tầng đo được.

### Giữ tải nghiệp vụ tương đương

Nếu client chỉ có một số worker cố định và gửi request tiếp theo sau khi request trước hoàn tất, nguồn chậm sẽ làm tốc độ gửi giảm. CPU có thể không tăng nhiều dù người dùng đang chờ lâu hơn.

Vì vậy, khi mục tiêu là so ảnh hưởng dưới cùng tải, kiểm soát tốc độ gửi và phân bố transaction, đồng thời đo queue, lỗi, request gửi/hoàn tất. Không tăng tải mù quáng khi nguồn đã vượt ngưỡng; bản thử cần có điều kiện dừng và cách ghi nhận khoảng thất bại.

Giữ cùng dữ liệu ban đầu, index, cấu hình nguồn, tài nguyên và topology khi so hai ứng viên. Những khác biệt có chủ đích phải được ghi như một phần của phương án, không giấu trong kết quả.

### Cache và thứ tự các lần thử

Snapshot đầu tiên có thể gặp cache lạnh, còn công cụ thử sau hưởng dữ liệu đã được đọc. Workload hoặc storage cũng có thể biến động theo giờ.

Dùng giai đoạn làm nóng phù hợp, lặp các lần đo có ý nghĩa và thay đổi thứ tự ứng viên khi cần. Ghi rõ điều kiện cold/warm cache; không gọi một lần đo trên môi trường biến động là bằng chứng phổ quát.

Không chạy các ứng viên đồng thời trên cùng nguồn rồi dùng kết quả đó làm phép so đơn lẻ, trừ khi mục tiêu chính là đánh giá tải cộng dồn của nhiều consumer.

## 9. Ma trận PoC theo pha

Một kế hoạch có thể gồm:

| Pha | Thao tác thử | Bằng chứng cần thu |
|---|---|---|
| Baseline | Chạy workload nghiệp vụ, chưa capture | Phân phối độ trễ, thông lượng, CPU/I/O/log |
| Bật cấu hình nguồn | Chuẩn bị logging/identity/quyền cần thiết | Chi phí thay đổi, yêu cầu restart, log tăng |
| Snapshot | Quét dưới cùng tải nghiệp vụ | Thời lượng, đỉnh tải, lock, retention, tính đầy đủ |
| Streaming thường | Insert/update/delete có kiểm soát | Lag, tính đúng, tải ổn định |
| Tải đỉnh | Tăng tốc độ và độ rộng event theo kịch bản | Backlog, đỉnh tài nguyên, tốc độ thoát backlog |
| Dừng capture | Ngừng connector một khoảng đã định | Log nguồn giữ lại, khả năng resume và ảnh hưởng nguồn |
| Sink chậm | Giảm tốc/gián đoạn đích | Backpressure, buffer, vị trí ack và retention |
| Restart/crash | Dừng tại các ranh giới commit/checkpoint | Replay, trùng, mất, thời gian phục hồi |
| Schema/failover | Thử thay đổi và topology đã yêu cầu | Tính liên tục, giới hạn, công việc thủ công |
| Kết thúc | Xác nhận tài nguyên thử còn thuộc ai | Slot/job/trigger/bảng phụ, tải và log sau thử |

Dừng capture và dừng sink là hai phép thử khác nhau. Khi sink dừng, capture vẫn có thể ghi vào journal rồi xác nhận nguồn. Khi capture dừng, nguồn thường phải giữ phần thay đổi chưa được lấy đi theo cơ chế cụ thể.

Nếu journal không bền hoặc retention không đủ, việc ack nguồn sớm có thể làm mất khả năng khôi phục. PoC cần kiểm tra dữ liệu ở đâu còn có thể replay, không chỉ quan sát rằng nguồn đã giải phóng log.

### Điều kiện dừng là một phần của thiết kế thử

Ví dụ, khi độ trễ nghiệp vụ, dung lượng trống hoặc thời gian chặn vượt ngân sách đã đặt, dừng tăng tải/snapshot và ghi nhận ứng viên không đạt tại cấu hình đó.

Hành động dừng phải xét retention. Stop connector có thể làm log nguồn tiếp tục tăng; cần runbook chuyển sang trạng thái an toàn, giữ hoặc giải phóng tài nguyên theo đúng quyết định phục hồi. Không tự xóa slot/checkpoint đang cần rồi gọi đó là “giảm ảnh hưởng” nếu việc ấy làm mất đường tiếp tục.

## 10. Quan sát PostgreSQL bằng truy vấn chỉ đọc

Ví dụ sau minh họa phần quan sát trên PostgreSQL primary. Trước khi dùng trong hệ thực tế, đối chiếu cột/hàm với phiên bản và quyền giám sát đã cấp. Không chạy trên standby bằng cách thay token hoặc endpoint tùy ý.

```sql
SELECT
    CURRENT_TIMESTAMP AS measured_at,
    slot_name,
    database,
    active,
    restart_lsn,
    confirmed_flush_lsn,
    xmin,
    catalog_xmin,
    pg_wal_lsn_diff(
        pg_current_wal_lsn(), restart_lsn
    ) AS wal_distance_from_restart_bytes
FROM pg_replication_slots
WHERE slot_type = 'logical';
```

Cách đọc:

- `restart_lsn` là vị trí WAL cũ nhất slot còn có thể cần theo định nghĩa của nguồn.
- `confirmed_flush_lsn` phản ánh mốc consumer đã xác nhận nhận dữ liệu; không chứng minh bảng phân tích đã commit cùng mốc.
- `active=false` cho biết slot không đang được stream, không có nghĩa slot không còn giữ tài nguyên.
- `xmin` và `catalog_xmin` giúp nhận diện yêu cầu giữ phiên bản liên quan.
- Giá trị null không được tự biến thành 0 hoặc coi là “không có lag”.

View còn có các trường liên quan trạng thái WAL và khả năng tiếp tục tùy phiên bản. Dùng định nghĩa chính thức khi thiết kế cảnh báo, không chỉ nhìn một con số khoảng cách. [PostgreSQL: pg_replication_slots](https://www.postgresql.org/docs/current/view-pg-replication-slots.html)

`pg_wal_lsn_diff` trả khoảng cách byte giữa hai vị trí WAL. Truy vấn trên dùng nó làm chỉ báo khoảng cách log, không phải số event, số giây hoặc số byte vật lý chỉ riêng slot đó giữ. Các slot có thể cùng cần một đoạn WAL, nên không cộng các khoảng cách này như dung lượng riêng của từng consumer. [PostgreSQL: WAL location functions](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADMIN-BACKUP)

Giữ cùng tần suất lấy mẫu trong baseline và PoC. Kết hợp với số đo storage thực tế, log generation, workload nghiệp vụ và trạng thái connector. Một truy vấn view không thay thế dashboard toàn nguồn.

Các engine khác có cơ chế capture và chỉ số khác. Dùng metric tương ứng của binlog, bảng change, log reader hoặc cơ chế dịch vụ; không áp công thức LSN PostgreSQL lên mọi token nguồn.

## 11. Ước lượng retention và backlog

### Dung lượng log khi capture dừng

Giả sử đây là một phép tính minh họa:

- Log nguồn cần giữ được tạo với tốc độ ổn định 8 MiB/giây.
- Capture dừng 30 phút.
- Chưa xét phần log tồn tại trước đó và các khoản dự phòng.

Phần log phát sinh:

```text
8 MiB/s × 30 × 60 s = 14.400 MiB = 14,0625 GiB
```

Nếu snapshot kéo dài 6 giờ mà nguồn phải giữ toàn bộ log của khoảng đó trước khi có thể giải phóng:

```text
8 MiB/s × 6 × 3.600 s = 172.800 MiB = 168,75 GiB
```

Ngân sách 120 GiB sẽ không đủ cho mô hình giữ log suốt 6 giờ này. Không kết luận nó đủ chỉ vì bài thử dừng 30 phút không gặp lỗi.

Đây là ước lượng theo tốc độ và phạm vi log đã giả định. Cần đo toàn dòng log mà cơ chế phải giữ, kể cả thay đổi không đi ra tập bảng cuối nếu chúng vẫn thuộc khoảng log bị giữ. Dung lượng file/segment, chính sách dọn dẹp, log nền và biến động tải làm số thực khác ước lượng.

Nếu capture được offload bền vững sang journal và có thể ack nguồn trong lúc snapshot, nhu cầu giữ ở nguồn có thể khác. Chi phí giữ dữ liệu chuyển một phần sang journal; phải chứng minh giao thức đó đủ để phục hồi.

### Có buffer lớn chưa có nghĩa bắt kịp được

Giả sử capture dừng 30 phút, nguồn phát 5.000 event/giây và sau đó quay lại cùng tốc độ:

```text
Backlog ban đầu = 5.000 × 1.800
                = 9.000.000 event
```

Sau resume, một tầng xử lý thực sự đạt 11.000 event/giây trong cùng cấu hình:

```text
Tốc độ giảm backlog = 11.000 - 5.000 = 6.000 event/giây

Thời gian bắt kịp đầu luồng đang tăng
    ≈ 9.000.000 / 6.000
    = 1.500 giây
    = 25 phút
```

Phép tính giả sử không có bottleneck khác và các tốc độ ổn định. Nếu chỉ chia backlog cho 11.000, ta bỏ qua các thay đổi mới đang tiếp tục sinh ra.

Nếu sink chỉ đạt 4.000 event/giây trong khi nguồn phát 5.000, backlog tăng. Thêm bộ nhớ/retention tạo thời gian trước khi hết tài nguyên, nhưng không làm hệ thống bắt kịp bền vững.

Cần đo năng lực giảm backlog trong lúc nguồn vẫn xử lý nghiệp vụ và còn trong giới hạn tải. Một tốc độ catch-up chỉ đạt khi làm nguồn quá tải không phải năng lực vận hành được chấp nhận.

## 12. Đọc replica có thể dời tải, không xóa tải

Đọc snapshot hoặc CDC từ replica có thể giảm một phần công việc trực tiếp trên primary, nhưng phải kiểm tra:

- Connector có hỗ trợ đúng kiểu replica và phiên bản nguồn không.
- Replica có đủ log, identity và metadata cần thiết không.
- Snapshot và log position có nối nhất quán trên endpoint đó không.
- Replication lag của replica có làm thay đổi độ trễ sản phẩm dữ liệu không.
- Tải quét có ảnh hưởng tốc độ apply trên replica hoặc workload đọc khác không.
- Failover có giữ được vị trí liên tục hay cần bootstrap lại không.
- Replica có vai trò HA nào cần bảo vệ và chi phí tài nguyên là bao nhiêu.

Nguồn vẫn có thể cần cấu hình logging hoặc cơ chế feedback/retention liên quan. “Primary CPU không tăng” chưa bao quát độ trễ replica, disk, mạng hoặc khả năng phục hồi.

Một phương án đọc từ replica là một topology riêng trong hồ sơ ứng viên. Đo lại các pha quan trọng thay vì sao chép kết quả thử trên primary rồi trừ chi phí snapshot theo ước đoán.

## 13. Ví dụ ra quyết định từ kết quả PoC

Các số dưới đây hoàn toàn là dữ kiện giả định để học cách đọc báo cáo, không phải benchmark của một sản phẩm hay nhà cung cấp.

Hệ thống minh họa:

- 80 bảng, tổng dữ liệu nguồn 600 GiB.
- Workload tạo trung bình 5.000 CDC event/giây; tỷ lệ event và transaction nghiệp vụ được theo dõi riêng.
- Baseline cùng workload: p95 giao dịch 20 ms, p99 60 ms, CPU nguồn 45%.
- p95 được so trong các cửa sổ 5 phút có workload tương ứng.
- Yêu cầu giữ đầy đủ hard delete và xử lý replay không làm đổi kết quả hợp lệ.

Ngưỡng của PoC:

| Tiêu chí | Điều kiện đạt |
|---|---|
| p95 giao dịch nghiệp vụ | Không tăng quá 10% trong các cửa sổ pha được thử |
| p99 giao dịch nghiệp vụ | Không vượt 80 ms trong các cửa sổ pha được thử |
| CPU nguồn | Trung bình mỗi cửa sổ 5 phút không vượt 70% |
| Snapshot | Hoàn tất trong 6 giờ, nối CDC đúng |
| E2E lag khi streaming ổn định | p95 không vượt 5 giây theo cùng định nghĩa đo |
| Phục hồi sau dừng capture 30 phút | Bắt kịp về ngưỡng lag yêu cầu trong 30 phút sau resume |
| Dữ liệu | Không còn sai lệch khóa/giá trị/delete trong bộ kiểm thử; replay đúng |
| Log và retention | Không vượt ngân sách và còn đường replay đã xác nhận |

Ứng viên X và Y đều đọc log nhưng có cấu hình khác nhau. Z dùng polling theo timestamp và chưa có cơ chế hard delete.

| Số đo/khả năng | X | Y | Z |
|---|---:|---:|---|
| Snapshot | 4 giờ | 5,5 giờ | Không dùng để bù thiếu semantics |
| p95 nguồn cao nhất trong các cửa sổ thử | 24 ms | 21,5 ms | Chưa xét tiếp |
| p99 nguồn cao nhất trong các cửa sổ thử | 90 ms | 72 ms | Chưa xét tiếp |
| CPU nguồn cao nhất theo cửa sổ 5 phút | 80% | 62% | Chưa xét tiếp |
| CPU nguồn khi streaming ổn định | 51% | 49% | Chưa xét tiếp |
| E2E lag p95 ổn định | 2 giây | 3,5 giây | Chưa xét tiếp |
| Tốc độ catch-up đo được khi nguồn vẫn phát 5.000 event/s | 14.000 event/s | 11.000 event/s | Chưa xét tiếp |
| Bắt kịp sau dừng 30 phút trong phép thử | 16 phút 40 giây | 25 phút | Chưa xét tiếp |
| Đối soát dữ liệu và replay trong bộ thử | Đạt | Đạt | Thiếu hard delete |
| Kết luận ở cấu hình đã thử | Không đạt ảnh hưởng nguồn | Đủ điều kiện đi tiếp trong PoC | Không đạt hợp đồng dữ liệu |

Cách diễn giải:

- X có p95 tăng 20%, p99 vượt 80 ms và CPU vượt 70% trong pha thử. Snapshot nhanh và streaming lag thấp không bù được các điều kiện này.
- Y có p95 tăng 7,5%, p99 và CPU trong giới hạn, snapshot dưới 6 giờ và phục hồi dưới 30 phút theo số đo giả định.
- Z chưa đáp ứng hard delete nên không cần dùng điểm tải thấp để cạnh tranh với phương án đáp ứng đầy đủ.

Có thể điều chỉnh concurrency hoặc tốc độ snapshot của X rồi thử lại pha chịu ảnh hưởng, cùng các điều kiện đúng dữ liệu liên quan. Kết luận mới phải gắn với cấu hình mới; không sửa bảng kết quả cũ như thể X ban đầu đã đạt.

Y là ứng viên đi tiếp trong tình huống này, không phải lời khẳng định rằng một loại triển khai luôn tốt hơn loại khác. Nếu failover, schema đặc biệt hoặc vận hành dài ngày chưa được thử, báo chúng là phần chưa có bằng chứng trước khi kết luận triển khai đáp ứng toàn bộ yêu cầu.

### Điểm có trọng số dùng sau điều kiện bắt buộc

Với các phương án đã qua điều kiện loại, có thể dùng điểm trọng số để so mức phù hợp:

| Nhóm | Trọng số minh họa |
|---|---:|
| Ảnh hưởng nguồn và khả năng điều tiết | 30% |
| Độ phủ dữ liệu, kiểu và khả năng mở rộng hợp đồng | 25% |
| Phục hồi, replay và HA | 20% |
| Quan sát, triển khai và vận hành | 15% |
| Tổng chi phí sở hữu | 10% |

Nếu mỗi nhóm chấm từ 1 đến 5:

```text
Điểm tổng = tổng(trọng số × điểm nhóm / 5)
```

Phải định nghĩa điểm 1/3/5 bằng bằng chứng cụ thể, tránh chấm theo cảm giác. Chẳng hạn điểm cao về phục hồi có thể yêu cầu đã diễn tập restart, sink outage và failover trong thời gian mục tiêu, có runbook và đối soát đạt.

Không cho ô “chưa thử” điểm trung bình mặc định. Giữ trạng thái chưa biết và nêu ảnh hưởng tới quyết định.

## 14. Kiểm tra tính đúng trước khi tin hiệu năng

Một cấu hình có thể nhanh hơn vì bỏ cột lớn, bỏ sự kiện lỗi hoặc giảm precision. Vì thế benchmark phải giữ cùng phạm vi và cùng yêu cầu dữ liệu.

Bộ đối soát tối thiểu nên kiểm tra:

1. Insert, nhiều update trên cùng khóa và delete.
2. Transaction nhiều hàng, rollback và trường hợp yêu cầu nguyên tử.
3. Khóa ghép, đổi khóa hoặc trường hợp thiếu khóa trong phạm vi hỗ trợ.
4. Kiểu decimal, thời gian, null, bytes và dữ liệu biên.
5. Thay đổi trong lúc snapshot, gồm hàng đã quét bị update/delete.
6. Replay sau crash ở các ranh giới ghi đích và lưu checkpoint.
7. Schema đổi, sự kiện cũ phát lại và schema history còn phân giải được.
8. So khóa và giá trị ở cả hai chiều tại cùng một frontier/snapshot.

Số event nguồn không luôn bằng số hàng hiện tại ở đích: nhiều update có thể quy về một trạng thái. Cần đối chiếu theo hợp đồng sản phẩm dữ liệu, không ép hai số đếm khác grain trở thành bằng nhau.

Nếu đích là bảng hiện trạng, kiểm tra state tại mốc xác định. Nếu đích là log lịch sử, kiểm tra danh tính/thứ tự các thay đổi cần giữ. Nếu đích có cả raw và bảng chuẩn hóa, đo riêng tính đầy đủ từng tầng.

### At-least-once và xử lý lũy đẳng

Một connector có thể gửi lại sự kiện sau restart mà vẫn phù hợp với thiết kế at-least-once. Điều cần chứng minh là replay không làm sai state hoặc tạo tác dụng lặp ngoài hợp đồng.

After-image upsert và delta cộng/trừ có rủi ro replay khác nhau. Các thao tác phụ như đếm, ghi lịch sử hoặc phát thông báo cũng cần kiểm tra, không chỉ giá trị hàng cuối.

Khi đọc báo cáo sản phẩm về “exactly once”, xác định ranh giới của cam kết: capture, broker, transaction hay sink cuối. Không chuyển một tuyên bố ở tầng này thành cam kết toàn pipeline nếu chưa có bằng chứng tích hợp.

### Tốc độ lỗi không được gộp vào thông lượng thành công

Ghi riêng event nhận, giải mã thành công, cách ly, áp dụng, commit và công bố. Một million event/giây nhận vào không tương đương một million thay đổi đã được người dùng đọc đúng ở đích.

Nếu sự kiện bị lỗi mà pipeline vẫn nâng checkpoint, throughput có thể đẹp nhưng dữ liệu không còn đầy đủ. Đây là lý do tính đúng là điều kiện bắt buộc của PoC.

## 15. Đánh giá khả năng vận hành và tổng chi phí

Hai phương án cùng đạt tải nguồn vẫn có thể khác đáng kể về công việc duy trì.

Cần làm rõ:

- Ai nâng cấp connector và xác minh tương thích nguồn.
- Ai quản lý schema history, checkpoint, journal và backup cấu hình.
- Cách phát hiện connector sống nhưng không tiến độ.
- Cách xử lý hết retention, schema lỗi và log không còn.
- Thời gian bổ sung bảng mới hoặc bootstrap lại một phần.
- Cách giới hạn snapshot và catch-up khi nguồn gần ngưỡng.
- Quyền truy cập, audit, mạng và cách quản lý credential.
- Phạm vi hỗ trợ khi nguồn failover hoặc phiên bản nguồn được nâng.

### Tổng chi phí không chỉ là giá dịch vụ

Một khung chi phí gồm:

```text
Hạ tầng connector/transport/sink
+ storage log, journal và staging
+ mạng và truyền dữ liệu
+ nguồn/replica bổ sung nếu có
+ giấy phép/dịch vụ/hỗ trợ theo phương án
+ công triển khai, theo dõi, nâng cấp và trực sự cố
+ chi phí phục hồi, bootstrap lại và thay đổi công cụ
```

Khi tính trên một đơn vị, ghi rõ đơn vị là event, GiB nguồn, GiB truyền hay GiB đích. Nén, row image và batch có thể làm các số byte khác nhau.

Không dùng một đơn giá niêm yết không có cấu hình, vùng, thời điểm và phạm vi sử dụng để kết luận phương án rẻ nhất. Đối với bài học, khung chi phí giúp xác định những khoản cần đo/tra cứu; quyết định thực tế cần thông tin giá và vận hành phù hợp thời điểm triển khai.

### Phụ thuộc và khả năng thay thế

Xem có thể xuất raw event, schema, checkpoint hoặc metadata phục hồi theo cách nào. Một phương án dễ bắt đầu nhưng không có đường dựng lại/di chuyển dữ liệu có thể làm tăng chi phí dài hạn.

Điều đó không tự loại dịch vụ được quản lý. Cần so lợi ích giảm vận hành với giới hạn tính năng, quyền điều khiển, quan sát và khả năng di chuyển mà tổ chức thực sự cần.

## 16. Hồ sơ quyết định và giới hạn kết luận

Một báo cáo tốt cho người không tham gia PoC phải đọc được kết luận và kiểm tra bằng chứng.

Có thể dùng cấu trúc:

```yaml
decision_id: cdc-evaluation-01
scope:
  source: engine-version-and-topology
  target: engine-and-write-mode
  tables: explicitly-defined-set
  data_contract: contract-version

candidate:
  id: candidate-config-id
  connector_version: tested-version
  config_ref: versioned-reference

requirements:
  correctness: required-cases
  source_latency_budget: defined-thresholds
  source_resource_budget: defined-thresholds
  snapshot_and_recovery: defined-targets

evidence:
  workload_ref: versioned-workload
  baseline_ref: measurement-artifacts
  phase_results_ref: phase-measurements
  reconciliation_ref: key-and-value-comparisons
  failure_drills_ref: recovery-results

conclusion:
  mandatory_gates: pass-fail-unknown
  remaining_limits: explicit-unverified-cases
  selected_next_step: concrete-action
  owner: responsible-team
```

Đây là mẫu tổ chức thông tin, không phải cấu hình của một công cụ CDC cụ thể.

Dẫn liên kết tới biểu đồ/số liệu gốc, cấu hình, nguồn đối chứng và báo cáo lỗi. Tách kết quả đo khỏi số liệu ước lượng như phép tính retention. Ghi cả một lần thử thất bại để tránh chỉ chọn những khoảng thời gian đẹp.

Kết luận nên có dạng:

> Cấu hình Y đáp ứng các điều kiện đã thử trên workload và topology được ghi nhận; snapshot mất 5,5 giờ và ảnh hưởng nguồn trong ngân sách. Cần hoàn tất các trường hợp chưa thử được liệt kê trước khi mở rộng phạm vi.

Không viết “công cụ Y nhẹ nhất” từ một PoC chỉ có hai cấu hình hoặc từ nguồn đã khác tải. Độ tin cậy của kết luận đi cùng phạm vi bằng chứng.

### Triển khai theo phạm vi tăng dần

Sau PoC, bắt đầu bằng phạm vi có thể quan sát và phục hồi, rồi tăng bảng/lưu lượng theo tiêu chí đã đặt. Theo dõi lại các metric nguồn khi thêm nhiều bảng, nhiều connector hoặc một batch nghiệp vụ mới.

Kết quả streaming ổn định không thay thế một kế hoạch snapshot lại, mở rộng schema hoặc phục hồi sau outage. Các tình huống đó vẫn có thể tạo đỉnh tác động khác ngày thường.

Khi kết thúc thử, xác nhận tài nguyên CDC nào tiếp tục được quản lý, tài nguyên nào đã được giải phóng theo kế hoạch và source đã về trạng thái mong muốn. Một slot/job/trigger bỏ quên có thể tiếp tục tạo chi phí dù dashboard PoC không còn được mở.

## 17. Bài tập thực hành

### Bài 1 — Phân loại điều kiện loại

Một nguồn cần mọi update và hard delete, độ trễ tối đa theo hợp đồng 5 giây. Ứng viên A chỉ polling theo updated_at, không có cơ chế theo dõi xóa nhưng rất ít CPU. Ứng viên B đọc log và đáp ứng các event cần thiết, nhưng chưa thử snapshot.

Xác định kết luận có thể đưa ra cho từng ứng viên. Vì sao không nên cho A điểm cao về CPU để bù thiếu delete, và vì sao chưa thể coi B là đã đạt toàn bộ?

### Bài 2 — Đọc overhead đúng đơn vị

Baseline CPU 45%, khi streaming là 51%. p95 giao dịch từ 20 ms lên 21,5 ms.

Tính chênh CPU theo điểm phần trăm, phần trăm tương đối và mức tăng p95. Nếu p95 đạt ngưỡng nhưng số transaction hoàn tất giảm 15% trong khi lượng request gửi không đổi, cần điều tra thêm gì?

### Bài 3 — Giữ log và snapshot

Nguồn phát log cần giữ ở mức 8 MiB/giây, ngân sách retention bổ sung 120 GiB. So sánh nhu cầu cho capture dừng 30 phút và trường hợp phải giữ 6 giờ snapshot.

Nêu vì sao hai kết quả không cho phép kết luận cùng một mức an toàn. Nếu dùng journal để giảm thời gian giữ tại nguồn, cần chứng minh điều gì?

### Bài 4 — Bắt kịp và tài nguyên nguồn

Nguồn tạo 5.000 event/giây. Sau dừng capture 30 phút, sink xử lý 11.000 event/giây trong khi nguồn vẫn chạy.

Tính backlog và thời gian bắt kịp. Sau đó xét cấu hình mới đạt 14.000 event/giây nhưng làm p95 nguồn tăng 20% trong khi ngân sách là 10%. Có được chọn cấu hình mới chỉ vì phục hồi nhanh hơn không?

### Bài 5 — Phát hiện benchmark không công bằng

X được thử đầu tiên trên dữ liệu lạnh, gồm cả cột lớn. Y được thử sau, loại cột lớn, dùng replica riêng và báo lag tới broker; X báo lag tới bảng đích.

Liệt kê những khác biệt cần làm rõ. Thiết kế lại phép so để có thể kết luận về tác động nguồn và độ trễ của hai phương án.

### Bài 6 — Dừng connector chưa phải hết tác động

Sau PoC PostgreSQL, connector đã dừng. Slot vẫn tồn tại, active=false và khoảng cách từ restart_lsn tiếp tục tăng. Đội thử nghiệm đề nghị đóng báo cáo vì CPU nguồn đã trở về bình thường.

Nêu rủi ro còn lại, các bằng chứng cần thu và thông tin phải bàn giao trước khi kết thúc. Có được tự động coi confirmed_flush_lsn là mốc đã commit của warehouse không?

## 18. Gợi ý tự đối chiếu

### Bài 1

A chưa đáp ứng hợp đồng dữ liệu vì không có hard delete, và polling trạng thái hiện tại cũng cần chứng minh khả năng giữ mọi update mà yêu cầu đặt ra. Điểm CPU không tạo ra các sự kiện còn thiếu.

B đáp ứng một phần ngữ nghĩa nhưng snapshot, ảnh hưởng nguồn, phục hồi và các ca còn lại vẫn chưa có bằng chứng. Ghi trạng thái chưa thử, tiếp tục PoC theo điều kiện bắt buộc.

### Bài 2

CPU tăng 6 điểm phần trăm, tương đương khoảng 13,33% so với baseline. p95 tăng 1,5 ms, tức 7,5%.

Thông lượng hoàn tất giảm dưới cùng tốc độ gửi có thể chỉ ra queue, timeout, lỗi hoặc nguồn bị chặn. Kiểm tra request chưa hoàn tất, phân phối độ trễ, timeout và chênh tốc độ gửi/hoàn tất; không chỉ dùng p95 của các request đã xong để kết luận nguồn không bị ảnh hưởng.

### Bài 3

30 phút tạo khoảng 14,0625 GiB. Sáu giờ tạo khoảng 168,75 GiB, vượt ngân sách 120 GiB trước cả dự phòng theo giả định bài.

Cần hiểu nguồn phải giữ đoạn nào và đến khi nào, tốc độ thực tế cùng biến động. Journal chỉ giảm yêu cầu ở nguồn nếu capture đã ghi bền đầy đủ, có thể replay, metadata/schema còn đủ và ack nguồn không giải phóng phần chưa an toàn.

Dung lượng được dời sang journal vẫn phải được tính và kiểm thử khi sink chậm.

### Bài 4

Backlog là 9.000.000 event. Tốc độ giảm backlog là 6.000 event/giây, nên thời gian bắt kịp đầu luồng xấp xỉ 1.500 giây, tức 25 phút.

Cấu hình đạt 14.000 có tốc độ giảm backlog 9.000, thời gian khoảng 1.000 giây, tức 16 phút 40 giây. Tuy nhiên, nó vượt điều kiện p95 nguồn nên không đạt ở cấu hình đã thử. Cần điều chỉnh và đo lại, không bù điều kiện bảo vệ nguồn bằng thời gian phục hồi nhanh.

### Bài 5

Các yếu tố đang khác gồm cache, phạm vi cột/độ rộng payload, topology/tài nguyên và định nghĩa điểm cuối lag. Kết quả không phải phép so tương đương.

Chốt hợp đồng và phạm vi dữ liệu, giữ workload/baseline tương ứng, báo cache, đo cả primary lẫn replica khi có, dùng cùng commit-to-visible lag hoặc ánh xạ rõ các metric. Nếu replica là một phần phương án, tính đủ chi phí và rủi ro của nó thay vì coi là tài nguyên miễn phí.

### Bài 6

Slot không active vẫn có thể giữ WAL/tài nguyên theo cơ chế nguồn. Khoảng cách tăng là dấu hiệu cần theo dõi cùng log generation, dung lượng thực tế, trạng thái slot và yêu cầu phục hồi.

Bàn giao chủ sở hữu, mốc cần giữ, cảnh báo, thời hạn thử và kế hoạch quản lý slot. Chỉ giải phóng tài nguyên khi đã xác định không còn cần cho phục hồi hoặc có nền tảng thay thế; không bỏ quên chỉ vì CPU giảm.

confirmed_flush_lsn phản ánh xác nhận ở consumer của slot. Nó không tự chứng minh dữ liệu đã commit và được công bố trong warehouse. Cần liên kết capture, journal, apply và sink commit theo thiết kế thực tế.
