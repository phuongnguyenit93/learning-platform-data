# Xác định RPO, RTO và phạm vi dữ liệu cần khôi phục

> **Chương:** Sao lưu và phục hồi  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Xác định mục tiêu mất dữ liệu và thời gian gián đoạn có thể chấp nhận; phân loại phạm vi cần khôi phục; gắn các mục tiêu đó với cách backup/restore của InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise.

## 1. Vì sao phải xác định RPO và RTO trước khi chọn backup?

Một bản backup tồn tại không có nghĩa hệ thống đã đáp ứng yêu cầu phục hồi. Bản sao có thể quá cũ, thiếu metadata, không chứa các lần ghi gần nhất, không thể khôi phục trên phiên bản đích hoặc mất quá nhiều thời gian để đưa ứng dụng trở lại hoạt động.

Hai câu hỏi nghiệp vụ cần trả lời trước:

- **RPO (Recovery Point Objective):** tổ chức chấp nhận mất tối đa bao nhiêu dữ liệu tính ngược từ thời điểm sự cố?
- **RTO (Recovery Time Objective):** tổ chức chấp nhận dịch vụ ngừng hoạt động tối đa bao lâu trước khi phải khôi phục khả năng sử dụng đã cam kết?

RPO và RTO là mục tiêu của dịch vụ, không phải thuộc tính tự động của lệnh backup. Chúng phải được xác định theo mức độ quan trọng của dữ liệu, nguồn dữ liệu có thể tái tạo hay không, ảnh hưởng tới người dùng và khả năng vận hành.

Ví dụ:
- Dashboard giám sát nhiệt độ có thể chấp nhận mất 10 phút metrics nếu cảm biến vẫn giữ dữ liệu cục bộ để gửi bù.
- Hệ thống ghi nhận sự kiện sản xuất hoặc trạng thái thiết bị phục vụ kiểm toán có thể cần RPO gần bằng 0 vì dữ liệu không thể tái tạo.
- Dịch vụ phân tích nội bộ có thể chấp nhận RTO vài giờ.
- Nền tảng giám sát dây chuyền đang vận hành có thể cần RTO dưới 30 phút.

Không áp dụng một con số duy nhất cho toàn bộ cluster nếu các database/bucket phục vụ những nghiệp vụ khác nhau.

## 2. Định nghĩa RPO bằng điểm khôi phục thực tế

RPO là lượng dữ liệu tối đa có thể mất, đo bằng khoảng thời gian giữa thời điểm sự cố và điểm dữ liệu mới nhất có thể khôi phục một cách nhất quán.

\[
RPO_{actual} = T_{incident} - T_{recovery\ point}
\]

Trong đó:
- T_incident là thời điểm sự cố làm dữ liệu hiện tại không còn đáng tin cậy hoặc không thể truy cập.
- T_recovery_point là timestamp mới nhất của trạng thái dữ liệu nhất quán mà quy trình phục hồi thực sự có thể đưa trở lại.

Ví dụ: sự cố xảy ra lúc 10:19:30. Bản backup gần nhất hoàn tất lúc 10:05, nhưng sau khi kiểm tra, điểm dữ liệu nhất quán mới nhất trong backup là 10:04:50.

\[
RPO_{actual} = 10{:}19{:}30 - 10{:}04{:}50 = 14\ phút\ 40\ giây
\]

Nếu RPO mục tiêu là 10 phút thì bản backup này không đạt yêu cầu, dù job backup đã báo thành công.

**Không dùng thời điểm job bắt đầu hoặc job hoàn tất thay cho recovery point.** Một job có thể kéo dài, chỉ sao chép dữ liệu đã persist, hoặc tạo bản sao nhất quán tại một snapshot cũ hơn thời điểm kết thúc.

### 2.1. RPO không đồng nghĩa với chu kỳ backup

Chu kỳ backup là khoảng thời gian giữa các lần tạo bản sao. RPO thực tế còn phụ thuộc:
- Backup có chạy đúng lịch hay không.
- Job mất bao lâu để hoàn thành.
- Điểm nhất quán mà engine đưa vào backup.
- Dữ liệu mới ghi đã được flush/persist hay vẫn nằm trong bộ đệm.
- Replication hoặc object copy có độ trễ hay không.
- Bản backup có kiểm tra thành công và còn truy cập được hay không.

Nếu yêu cầu RPO là 15 phút, lịch backup mỗi 15 phút thường không có đủ biên an toàn. Chỉ cần job chậm, một lần thất bại hoặc dữ liệu chưa persist là mục tiêu có thể bị vượt. Hãy chọn chu kỳ ngắn hơn RPO và theo dõi tuổi của recovery point mới nhất.

### 2.2. Ví dụ chọn chu kỳ cho telemetry

Một nhà máy ghi nhiệt độ mỗi 10 giây. Nhóm vận hành yêu cầu RPO không quá 10 phút.

| Thành phần | Giá trị minh họa |
| --- | ---: |
| Chu kỳ ghi | 10 giây |
| Chu kỳ backup dự kiến | 5 phút |
| Thời gian hoàn thành backup p95 | 90 giây |
| Độ trễ persist/flush cần dự phòng | 30 giây |
| RPO mục tiêu | 10 phút |

Chu kỳ 5 phút tạo khoảng dự phòng cho thời gian chạy và persist. Tuy nhiên, chỉ benchmark và diễn tập mới xác nhận mục tiêu có đạt hay không. Nếu backup thất bại liên tiếp 20 phút, tuổi recovery point sẽ vượt RPO dù lịch cấu hình là 5 phút.

Tạo cảnh báo khi:
- Tuổi bản backup thành công gần nhất vượt ngưỡng cảnh báo.
- Job backup không hoàn thành hoặc không thể xác minh.
- Chuỗi incremental thiếu một mắt xích.
- Storage đích hết dung lượng hoặc không thể truy cập.
- Điểm dữ liệu mới nhất trong recovery point cũ hơn giới hạn đã cam kết.

## 3. Định nghĩa RTO theo thời gian dịch vụ thực sự phục hồi

RTO là khoảng thời gian tối đa từ lúc dịch vụ bị gián đoạn theo định nghĩa của tổ chức đến khi dịch vụ phục hồi ở mức có thể sử dụng.

Một lần chạy lệnh restore xong chưa chắc là dịch vụ đã phục hồi. Thời gian thực tế có thể bao gồm:

1. Phát hiện sự cố và xác định phạm vi ảnh hưởng.
2. Tuyên bố sự cố và chọn recovery point.
3. Cấp máy chủ, volume, object storage hoặc cluster thay thế.
4. Khôi phục dữ liệu và metadata.
5. Khởi động InfluxDB, chờ recovery/replay và kiểm tra health.
6. Kết nối lại Telegraf, SDK, Grafana và các ứng dụng.
7. Xác minh query, write, alert và độ đầy đủ dữ liệu.
8. Mở lại traffic và thông báo hệ thống hoạt động.

Ví dụ RTO mục tiêu là 60 phút:

| Công đoạn | Thời gian dự kiến |
| --- | ---: |
| Phát hiện và phân loại | 5 phút |
| Quyết định recovery point | 3 phút |
| Provision hạ tầng thay thế | 10 phút |
| Restore dữ liệu và metadata | 22 phút |
| Kiểm tra dữ liệu, query và write | 12 phút |
| Reconnect ứng dụng và mở traffic | 5 phút |
| **Tổng** | **57 phút** |

Trong ví dụ này, chỉ còn 3 phút dự phòng. Nếu restore được dự báo mất 40 phút thay vì 22 phút, kiến trúc hiện tại không đáp ứng RTO 60 phút và cần tối ưu hoặc thay đổi chiến lược.

### 3.1. Đo RTO bằng diễn tập

Đo từ thời điểm sự cố bắt đầu theo quy ước đã thống nhất, không chỉ từ khi người vận hành bắt đầu chạy restore.

Ghi ít nhất:
- Thời điểm phát hiện và thời điểm tuyên bố sự cố.
- Thời điểm bắt đầu provision và thời điểm hạ tầng sẵn sàng.
- Thời điểm bắt đầu/kết thúc restore.
- Thời điểm InfluxDB báo ready.
- Thời điểm query và write smoke test thành công.
- Thời điểm ứng dụng và dashboard sử dụng lại được.

RTO đo từ lần diễn tập phải bao gồm các bước thường bị bỏ quên như lấy credential, khôi phục cấu hình, DNS, certificate, network rule, quyền object storage và kiểm tra dashboard. Nếu cần thao tác thủ công của một cá nhân duy nhất, thời gian chờ người đó cũng là một phần RTO.

## 4. RPO, RTO, retention và backup là các khái niệm khác nhau

| Khái niệm | Trả lời câu hỏi | Không có nghĩa là |
| --- | --- | --- |
| RPO | Có thể mất tối đa bao nhiêu thời gian dữ liệu? | Khoảng retention hoặc chu kỳ backup |
| RTO | Dịch vụ được phép ngừng tối đa bao lâu? | Thời gian riêng của lệnh restore |
| Retention | Giữ dữ liệu trực tuyến trong bao lâu? | Có thể khôi phục dữ liệu đã hết retention |
| Backup frequency | Tạo recovery copy bao lâu một lần? | Mọi lần ghi giữa hai lần backup đều chắc chắn được bảo vệ |
| Replication | Có bản sao dữ liệu trên node/zone khác không? | Có thể khôi phục khỏi xóa nhầm hoặc dữ liệu hỏng đã được replicate |
| Archive | Lưu dữ liệu dài hạn ở tầng chi phí thấp hơn | Có thể query hoặc restore ngay trong RTO ngắn |

Ví dụ bucket có retention 90 ngày nhưng backup gần nhất cách sự cố 3 giờ. Retention 90 ngày không làm RPO trở thành 3 giờ hay 0 phút; nó chỉ quy định dữ liệu trực tuyến được giữ trong 90 ngày.

Replication cũng không thay thế backup. Nếu một thao tác xóa nhầm, dữ liệu hỏng hoặc ghi sai được replicate, các bản sao có thể cùng phản ánh lỗi đó. Cần recovery copy độc lập với nguồn dữ liệu chính.

## 5. Phân loại sự cố trước khi chọn phạm vi restore

Không phải mọi sự cố đều cần khôi phục toàn bộ cluster.

| Loại sự cố | Mục tiêu khôi phục có thể cần | Câu hỏi quyết định |
| --- | --- | --- |
| Xóa nhầm một database/bucket | Database/bucket hoặc dữ liệu liên quan | Metadata và tên tài nguyên có còn không? |
| Ghi sai dữ liệu trong một khoảng thời gian | Phạm vi dữ liệu bị ảnh hưởng hoặc point-in-time rollback | Có thể xác định timestamp bắt đầu sai không? |
| Mất một node hoặc volume | Node/cluster state theo kiến trúc | Catalog, WAL và data files nằm ở đâu? |
| Hỏng toàn bộ object store | Cluster hoặc toàn bộ object-store namespace | Có backup ở account/bucket khác không? |
| Mất region/site | Dựng dịch vụ ở site/region DR | Network, license, secrets và endpoint thay thế đã sẵn sàng chưa? |
| Lộ credential hoặc bị xâm nhập | Dữ liệu sạch từ recovery point trước khi xâm nhập | Backup có nằm ngoài quyền xóa của attacker không? |
| Dashboard/alert bị xóa | Dashboard/alert/config riêng | Những tài nguyên này có được backup ngoài InfluxDB không? |
| Telegraf hoặc ứng dụng ngừng ghi | Khôi phục pipeline ingest | Có thể replay dữ liệu từ nguồn không? |

Với dữ liệu ghi sai, khôi phục bản backup cũ có thể làm mất dữ liệu hợp lệ được ghi sau đó. Hãy so sánh phạm vi mất dữ liệu với phạm vi cần loại bỏ. Nếu engine không hỗ trợ selective restore phù hợp, có thể cần restore sang môi trường tạm, lọc dữ liệu và nạp lại theo kế hoạch được kiểm chứng.

## 6. Xác định phạm vi dữ liệu cần khôi phục

Trước khi tạo backup, lập danh sách tài nguyên và phụ thuộc. Một hệ thống InfluxDB không chỉ có các điểm time-series.

### 6.1. Dữ liệu time-series

Xác định cụ thể:
- Database hoặc bucket nào cần bảo vệ.
- Measurement/table nào quan trọng.
- Time range phải khôi phục.
- Tag set và field cần có để query/alert hoạt động.
- Timestamp mới nhất cần bảo toàn.
- Retention policy hoặc bucket retention.
- Dữ liệu raw, dữ liệu tổng hợp và dữ liệu dẫn xuất.
- Dữ liệu có thể replay từ sensor, broker hoặc hệ thống nghiệp vụ hay không.

Không mặc định toàn bộ database có cùng mức quan trọng. CPU metrics có thể tái tạo từ máy chủ sau khi phục hồi; sự kiện dây chuyền, trạng thái cảnh báo hoặc dữ liệu cảm biến không có buffer có thể không tái tạo được.

### 6.2. Metadata và catalog

Metadata quyết định cách dữ liệu được định danh và truy cập. Phạm vi có thể gồm:
- Database, bucket, organization hoặc namespace.
- Retention policy và cấu hình liên quan.
- Measurement/table, schema, tag/field type và catalog.
- DBRP mapping trong môi trường InfluxDB 2.x dùng InfluxQL compatibility.
- Shard metadata ở InfluxDB 1.x.
- Catalog checkpoint và catalog log ở InfluxDB 3.
- Metadata phục vụ phân quyền và kết nối client.

Một bản sao chỉ có data files mà thiếu metadata cần thiết có thể không đưa dữ liệu trở lại trạng thái query được.

### 6.3. Cấu hình, danh tính và tài nguyên bên ngoài

Các thành phần sau có thể nằm ngoài backup dữ liệu InfluxDB:
- File cấu hình server, environment, service definition và container manifest.
- Token, user, organization, credential và secret store.
- TLS certificate, private key và CA.
- Telegraf configuration, plugin, secret-store reference và agent state.
- Grafana datasource, dashboard, folder, alert rule và contact point.
- Kapacitor task hoặc integration nếu hệ thống còn sử dụng.
- DNS, load balancer, firewall, IAM role và object-store policy.
- License và cấu hình Enterprise.
- Runbook, automation và script triển khai.

Hãy ghi rõ tài nguyên nào được backup bởi InfluxDB, tài nguyên nào do nền tảng triển khai quản lý và tài nguyên nào cần export riêng. Không cho rằng backup bucket đã bao gồm dashboard Grafana, file Telegraf hoặc certificate.

## 7. Ma trận phạm vi khôi phục theo cấp độ

| Cấp | Phạm vi | Khi nào dùng | Thành phần cần xác minh |
| --- | --- | --- | --- |
| Cấp 1 | Point/measurement/table hoặc khoảng thời gian | Sửa lỗi dữ liệu cục bộ nếu công cụ hỗ trợ | Schema, timestamp, tag/field và query liên quan |
| Cấp 2 | Database/bucket | Xóa nhầm hoặc hỏng một vùng dữ liệu | Retention, mapping, quyền truy cập |
| Cấp 3 | Instance/node | Mất máy, volume hoặc state cục bộ | WAL, data files, catalog, config và identity |
| Cấp 4 | Cluster/object store | Mất region, hỏng object store hoặc sự cố diện rộng | Tất cả node, catalog, storage, license, network và secrets |
| Cấp 5 | Toàn bộ dịch vụ telemetry | Mất cả InfluxDB lẫn pipeline ingest/visualization | InfluxDB, Telegraf, Grafana, broker, source replay và runbook |

Khả năng restore từng cấp phụ thuộc phiên bản. Ví dụ:
- InfluxDB 1.x hỗ trợ lựa chọn database, retention policy, shard và time range; nhưng time-based backup hoạt động ở mức shard, không phải từng point.
- InfluxDB 2.x hỗ trợ backup/restore toàn bộ hoặc theo bucket; restore vào bucket đã tồn tại có giới hạn.
- InfluxDB 3 Core dùng thủ tục sao chép object storage theo trạng thái node; không nên giả định có lệnh restore một table riêng.
- InfluxDB 3 Enterprise trên storage engine nâng cấp hỗ trợ full/incremental backup và point-in-time restore ở cấp cluster.

Nếu yêu cầu khôi phục ở cấp nhỏ hơn công cụ hỗ trợ, hãy dự kiến thêm một môi trường tạm để phục hồi rộng hơn, rồi trích xuất và nạp lại phạm vi cần thiết.

## 8. Xác định phạm vi theo thế hệ InfluxDB

| Phiên bản | Đơn vị dữ liệu chính trong backup/restore | Điểm cần lưu ý |
| --- | --- | --- |
| InfluxDB 1.x | Database, retention policy, shard và metadata | Portable/legacy format; time range chọn shard |
| InfluxDB 2.x | Bucket và metadata; full restore có thể thay thế time-series cùng KV data | Restore vào bucket đang tồn tại cần xử lý tên bucket; token hashing ảnh hưởng full restore |
| InfluxDB 3 Core | Object-store state theo node: catalog, WAL, snapshots, Parquet data | Không có lệnh backup/restore tích hợp; copy đúng thứ tự |
| InfluxDB 3 Enterprise, storage engine nâng cấp | Full/incremental backup và cluster point-in-time restore | CLI chỉ hoạt động trên node chạy compaction |
| InfluxDB 3 Enterprise, Parquet engine cũ | Object-store files theo cluster và node | Dùng manual object-storage procedure |

Cần ghi lại chính xác edition và storage engine, không chỉ ghi “InfluxDB 3”. Enterprise có hai đường backup khác nhau tùy cluster đã nâng cấp storage engine hay chưa.

## 9. InfluxDB 1.x: database, retention policy, shard và time range

InfluxDB 1.x cung cấp công cụ influxd backup và influxd restore. Với InfluxDB 1.5–1.13, portable format thường là lựa chọn phù hợp hơn nếu cần tương thích giữa các bản 1.x và Enterprise.

Ví dụ backup portable:

~~~bash
influxd backup -portable /backups/influxdb-$(date +%Y%m%d-%H%M%S)
~~~

Backup một database:

~~~bash
influxd backup -portable \
  -db telemetry \
  /backups/telemetry
~~~

Có thể giới hạn theo retention policy hoặc shard. Nếu không chỉ định database, công cụ có thể backup tất cả database; nếu không chỉ định retention policy, phạm vi có thể bao gồm mọi retention policy.

### 9.1. Time-based backup không phải point-level backup

Khi dùng -start và -stop, InfluxDB 1.x chọn shard có dữ liệu nằm trong khoảng thời gian. Nếu một shard chứa bất kỳ điểm nào thuộc khoảng chọn, toàn bộ shard được đưa vào backup. Khi restore, dữ liệu ngoài khoảng thời gian mong muốn có thể xuất hiện.

Ví dụ:
- Yêu cầu khôi phục dữ liệu từ 10:00 đến 11:00.
- Shard bao phủ cả ngày và có điểm trong khoảng 10:00–11:00.
- Backup có thể chứa toàn bộ shard, không chỉ một giờ đó.

Do đó, không cam kết RPO/RTO ở độ phân giải từng point chỉ dựa trên -start/-stop. Nếu cần loại bỏ một khoảng dữ liệu sai, cần kiểm tra shard boundary và có kế hoạch lọc sau restore.

### 9.2. WAL và in-memory cache

Tài liệu InfluxDB 1.x nêu influxd backup bỏ qua WAL và dữ liệu trong in-memory cache. Vì vậy, không lấy thời điểm lệnh chạy làm mốc chắc chắn cho điểm ghi mới nhất được bảo vệ. Cần theo dõi cơ chế snapshot/flush và xác minh timestamp cuối trong bản restore thử nghiệm.

Restore portable vào một database đã tồn tại không đơn giản là merge dữ liệu. Một cách an toàn hơn là restore sang tên database tạm, xác minh rồi quyết định chuyển dữ liệu hoặc đổi tên theo quy trình.

### 9.3. Tương thích phiên bản

Nguồn và đích cần cùng phiên bản hoặc chênh lệch trong giới hạn minor version mà tài liệu hỗ trợ. Không dùng backup InfluxDB 1.x như thể có thể restore trực tiếp vào InfluxDB 2.x hoặc 3.x. Nâng cấp/migration là một quy trình khác với disaster recovery.

## 10. InfluxDB OSS 2.x: bucket và full restore

InfluxDB OSS 2.x dùng influx backup để backup data và metadata. Ví dụ:

~~~bash
influx backup /backups/influxdb-2 \
  -t "$INFLUX_ROOT_TOKEN"
~~~

CLI yêu cầu token có quyền cần thiết cho thao tác backup; bảo vệ token bằng secret manager và không ghi vào shell history hoặc log.

Có thể restore một bucket:

~~~bash
influx restore /backups/influxdb-2 \
  --bucket telemetry
~~~

Nếu bucket đích đã tồn tại, influx restore không restore trực tiếp vào bucket đó. Có thể restore với tên mới bằng --new-bucket, sau đó kiểm tra và chuyển ứng dụng sang bucket mới hoặc thực hiện quy trình thay thế được phê duyệt.

Ví dụ:

~~~bash
influx restore /backups/influxdb-2 \
  --bucket telemetry \
  --new-bucket telemetry_recovered
~~~

### 10.1. Full restore bao gồm những gì?

influx restore --full khôi phục toàn bộ time-series data và InfluxDB key-value data như token, user, dashboard và các metadata tương ứng trong backup. Đây là phạm vi rộng hơn restore một bucket.

Full restore có thể thay thế trạng thái hiện tại. Hãy xác nhận:
- Có cần khôi phục toàn bộ organization/bucket hay không.
- Có muốn giữ token/user hiện tại hay phục hồi trạng thái từ backup.
- Các ứng dụng đang dùng token nào.
- Có xung đột tên bucket hoặc resource hay không.
- Đã có bản sao trạng thái hiện tại trước khi thay thế hay chưa.

### 10.2. Token hashing từ InfluxDB 2.9.0

InfluxDB OSS 2.9.0 trở lên bật token hashing mặc định. Backup từ hệ thống đã hash token không chứa plaintext operator token. Full restore cần cung cấp operator token qua --operator-token và CLI hỗ trợ (tài liệu nêu influx CLI v2.8.0+).

Ví dụ hình thức lệnh:

~~~bash
influx restore --full \
  --operator-token "$INFLUX_OPERATOR_TOKEN" \
  /backups/influxdb-2
~~~

Hãy lưu operator token cần cho recovery trước khi nâng cấp lên 2.9.0. Nếu token gốc bị mất sau khi hash, không thể khôi phục plaintext từ backup; cần phát hành và cập nhật credential theo quy trình phù hợp.

influx backup của InfluxDB OSS 2.x không backup dữ liệu InfluxDB Cloud. Khả năng backup/restore Cloud phải theo dịch vụ và chính sách của nhà cung cấp, không áp dụng lệnh OSS một cách máy móc.

## 11. InfluxDB 3 Core: khôi phục theo object-storage state

InfluxDB 3 Core lưu dữ liệu và metadata vào object storage. Core không có lệnh backup/restore tích hợp như influx backup của 2.x. Backup/restore được thực hiện bằng cách sao chép các thành phần object storage theo thứ tự để giữ trạng thái nhất quán.

Các backend được tài liệu hỗ trợ gồm:
- File system/local directory.
- AWS S3 và S3-compatible storage như MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

Quy trình không áp dụng cho memory-based object store.

### 11.1. Những thành phần phải đưa vào phạm vi

Trong node state của InfluxDB 3 Core có các thành phần:

| Đường dẫn tương đối | Vai trò | Có cần quan tâm? |
| --- | --- | --- |
| node_id/_catalog_checkpoint | Checkpoint trạng thái catalog | Có |
| node_id/catalog/ | Catalog log | Có |
| node_id/wal/ | Write-ahead log chứa dữ liệu ghi | Có |
| node_id/snapshots/ | Snapshot tóm tắt Parquet files đã persist | Có |
| node_id/dbs/{db}/{table}/{date}/ | Parquet data files | Có |
| node_id/table-snapshots/ | Table snapshot được tạo lại khi restart | Có thể bỏ khỏi backup theo tài liệu |

Không chỉ sao chép thư mục dbs. Catalog, checkpoint, WAL và snapshots liên kết với nhau để xác định dữ liệu nào hợp lệ và có thể truy vấn.

### 11.2. Thứ tự backup và restore

Thứ tự sao chép backup được tài liệu Core khuyến nghị:

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Thứ tự restore:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Có thể thực hiện với công cụ native của storage provider, ví dụ copy local filesystem hoặc aws s3 sync, miễn là giữ nguyên cấu trúc node và thứ tự đã tài liệu hóa.

Backup nên chạy khi downtime hoặc tải thấp. Sao chép các file khi database đang hoạt động có thể tạo trạng thái không nhất quán. Nếu dùng snapshot của filesystem/storage, phải xác minh tính nhất quán của snapshot đó.

### 11.3. Điểm khôi phục và giới hạn dữ liệu mới ghi

Theo tài liệu InfluxDB 3 Core, recovery thành công tại một thời điểm nhất quán là snapshot mới nhất có trong backup. Dữ liệu ghi sau snapshot có thể không xuất hiện nếu WAL tương ứng đã bị xóa sau khi backup. Parquet file không có snapshot reference sẽ bị bỏ qua.

Vì vậy:
- RPO phải dựa trên timestamp của snapshot/recovery point thực tế.
- Không lấy thời điểm copy file cuối cùng làm recovery point.
- Cần lưu trạng thái backup và kiểm tra timestamp dữ liệu sau restore.
- Không giả định mọi write đã được xác nhận đều chắc chắn nằm trong bản copy nếu quy trình backup chưa tạo được trạng thái nhất quán theo tài liệu.

### 11.4. Restore là thao tác ghi đè

Thủ tục manual restore của Core ghi đè dữ liệu hiện có. Trước khi thực hiện:
- Xác minh đúng node ID, backup prefix và object-store target.
- Lưu lại trạng thái hiện tại nếu cần điều tra.
- Dừng service/node theo hướng dẫn triển khai.
- Chỉ làm sạch target sau khi đã xác minh backup và phê duyệt.
- Khôi phục đúng cấu trúc và thứ tự.
- Đảm bảo owner/permission phù hợp với service account.
- Khởi động lại và kiểm tra catalog, database/table, query và timestamp.

Không chạy thao tác xóa thư mục hoặc bucket trên production chỉ để thử nghiệm. Thực hành trên môi trường khôi phục cô lập.

### 11.5. Versioning không thay thế backup

Object-store versioning/soft delete có thể giúp khôi phục file bị xóa nhầm trong thời gian ngắn. Tài liệu Core gợi ý cửa sổ versioning ngắn, thường 1–2 ngày, tùy chi phí và yêu cầu. Versioning không thay thế backup định kỳ sang bucket/container/account độc lập, đặc biệt khi:
- Object store chính bị hỏng hoặc bị xâm nhập.
- Nhiều file bị xóa hoặc thay đổi.
- Dữ liệu sai được ghi vào nguồn chính.
- Cần khôi phục sang môi trường khác.

## 12. InfluxDB 3 Enterprise: xác định storage engine trước

InfluxDB 3 Enterprise có hai đường backup/restore tùy storage engine:

- **Upgraded storage engine:** new clusters dùng mặc định; cluster cũ cần hoàn thành storage engine upgrade. Có lệnh influxdb3 backup/restore tích hợp.
- **Parquet engine cũ:** các cluster khởi chạy trên 3.10 hoặc cũ hơn và chưa chạy storage engine upgrade. Dùng thủ tục manual object-storage copy.

Không xác định engine trước có thể dẫn đến lệnh trả 404 hoặc chọn sai quy trình.

### 12.1. Backup full và incremental trên upgraded storage engine

Ví dụ tạo full backup:

~~~bash
influxdb3 create backup --name base
~~~

Lệnh trả về khi quá trình bắt đầu, không có nghĩa backup đã hoàn tất. Kiểm tra trạng thái:

~~~bash
influxdb3 status backup --name base
~~~

Chỉ tạo incremental khi parent backup đã có trạng thái completed:

~~~bash
influxdb3 create backup \
  --name inc-1 \
  --incremental \
  --parent base
~~~

Có thể tiếp tục tạo chuỗi incremental:

~~~bash
influxdb3 status backup --name inc-1

influxdb3 create backup \
  --name inc-2 \
  --incremental \
  --parent inc-1
~~~

Khi restore từ inc-2, engine tự đi theo parent chain về full backup. Không cần tự chạy restore từng mắt xích.

Không xóa một incremental parent tùy tiện: xóa một backup với tùy chọn incremental có thể xóa cả các incremental backup phụ thuộc vào nó.

### 12.2. Những gì backup Enterprise ghi nhận

Backup chỉ bao gồm dữ liệu đã persist vào object storage. Các write còn nằm trong memory và chưa flush vào WAL không được đưa vào backup.

Tài liệu khuyến nghị giữ hành vi mặc định no_sync=false, theo đó write được acknowledge sau khi WAL persistence hoàn tất, để giảm cửa sổ dữ liệu chưa persist trước backup. Dù vậy, vẫn phải đo recovery point thực tế và kiểm tra trạng thái backup completed.

Các lệnh backup/restore tích hợp phải chạy trên node có vai trò compactor, bao gồm node mode=all, và cần admin token hoặc admin user. Query-only node và ingest-only node không đáp ứng vai trò chạy backup/restore.

### 12.3. Restore Enterprise là point-in-time rollback

Ví dụ:

~~~bash
influxdb3 create restore --backup base
~~~

Khôi phục từ incremental:

~~~bash
influxdb3 create restore --backup inc-2
~~~

Restore chạy bất đồng bộ trên live cluster, không yêu cầu restart; chỉ một restore được chạy trên toàn cluster tại một thời điểm. Theo dõi trạng thái:

~~~bash
influxdb3 status restore
influxdb3 show restores
~~~

Restore là point-in-time rollback, không phải additive merge. Nó khôi phục catalog và file của backup, đưa WAL về watermark của backup. Không giả định các write sau backup sẽ được giữ lại.

Tài liệu hiện hành cũng nêu một số giới hạn: các row-delete state files chưa được backup nên thao tác xóa row có thể vẫn còn hiệu lực sau restore. Khi thiết kế phạm vi phục hồi cho sự cố xóa dữ liệu, phải kiểm tra giới hạn này và không cam kết khôi phục lại row chỉ dựa trên backup thông thường.

### 12.4. Disaster recovery sang object store khác

Với Enterprise, license có thể gắn với cấu hình object store và cluster ID. Khôi phục sang bucket, storage account, endpoint hoặc cluster khác có thể cần license DR mới. Cần chuẩn bị license và cấu hình DR trước sự cố; không giả định chỉ cần copy backup sang bucket mới là cluster sẽ chạy.

Với cluster Parquet engine cũ, manual backup/restore có thứ tự riêng cho compactor node, các node dữ liệu, catalog/checkpoint và license. Hãy theo đúng tài liệu tương ứng với engine; không áp dụng thứ tự Core hoặc lệnh upgraded engine.

## 13. Chọn phạm vi theo khả năng công cụ

| Yêu cầu nghiệp vụ | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- | --- | --- |
| Khôi phục toàn bộ dữ liệu | Portable/legacy backup theo phiên bản | influx restore, full restore nếu cần metadata | Manual object-store state restore | Full backup/restore hoặc manual nếu Parquet engine cũ |
| Khôi phục database/bucket | Database/RP/shard | Bucket-selective restore | Không có lệnh table/database restore tích hợp tương đương | Full/incremental cluster backup; selective recovery cần quy trình riêng |
| Khôi phục khoảng thời gian | Chọn shard; có thể dư dữ liệu ngoài range | Thường cần bucket/export/import theo mục tiêu | Manual full-state procedure; xử lý chọn lọc riêng | Point-in-time rollback ở cấp backup; không phải point-level merge |
| Khôi phục metadata | Metadata trong backup format | Full restore có KV data | Catalog/checkpoint trong object-store state | Catalog trong backup |
| Khôi phục dashboard/Telegraf | Export riêng nếu không thuộc thành phần backup | Full restore có dashboard metadata nhưng Telegraf/config ngoài | Export riêng | Export riêng hoặc theo hệ thống quản lý cấu hình |

Bảng là hướng dẫn lựa chọn phạm vi, không thay thế yêu cầu tương thích chi tiết của phiên bản/edition đang triển khai.

## 14. Xác định thứ tự ưu tiên dữ liệu

Khi một cluster chứa nhiều loại telemetry, xếp hạng theo tác động nghiệp vụ và khả năng tái tạo.

| Nhóm dữ liệu | Khả năng tái tạo | Mức ưu tiên đề xuất | Câu hỏi |
| --- | --- | --- | --- |
| Sự kiện nghiệp vụ/production | Thấp nếu không có nguồn khác | Cao | Có phải dữ liệu kiểm toán hoặc điều khiển quy trình không? |
| Telemetry cảm biến quan trọng | Tùy buffer của thiết bị | Cao | Thiết bị có giữ dữ liệu khi mất kết nối không? |
| Metrics hệ thống | Thường có thể thu thập lại từ thời điểm phục hồi | Trung bình | Có cần lịch sử để phân tích sự cố không? |
| Dữ liệu tổng hợp/rollup | Có thể tái tạo từ raw data nếu còn đủ | Trung bình/thấp | Có thể chạy lại aggregation không? |
| Dashboard cache hoặc derived view | Có thể dựng lại | Thấp hơn dữ liệu gốc | Có export định nghĩa riêng không? |

Không coi dữ liệu có thể tái tạo là không cần backup. Việc tái tạo có thể tốn thời gian, phụ thuộc vào nguồn khác hoặc không giữ được timestamp gốc.

## 15. Lập RPO/RTO theo từng tier

Có thể chia dịch vụ thành các tier:

| Tier | Ví dụ | RPO minh họa | RTO minh họa | Chiến lược phù hợp |
| --- | --- | ---: | ---: | --- |
| Tier 0 | Sự kiện vận hành không thể tái tạo | Gần 0 | 15 phút | Durability/replication, backup liên tục hoặc rất thường xuyên, DR sẵn sàng |
| Tier 1 | Telemetry phục vụ vận hành nhà máy | 5 phút | 30 phút | Backup thường xuyên, restore đã diễn tập, ingest replay nếu có |
| Tier 2 | Metrics giám sát nội bộ | 30 phút | 2 giờ | Backup định kỳ, môi trường khôi phục dự phòng |
| Tier 3 | Dữ liệu phân tích có thể tái tạo | 24 giờ | 1 ngày | Backup ít thường xuyên hơn, archive và replay |

Các con số chỉ minh họa cách phân tầng. Chủ dữ liệu, vận hành, bảo mật và nghiệp vụ phải thống nhất mục tiêu thật dựa trên tác động mất dữ liệu và downtime.

Một cluster có thể chứa nhiều tier. Nếu không thể backup hoặc restore từng phần theo mức độ độc lập, RPO/RTO của cả cluster có thể bị quyết định bởi workload quan trọng nhất hoặc bởi giới hạn chung của công cụ.

## 16. Xây dựng recovery point có thể tin cậy

Một backup chỉ trở thành recovery point được chấp nhận khi có bằng chứng rằng:
- Job đã hoàn tất, không chỉ mới bắt đầu.
- File/objects đã tồn tại đầy đủ ở storage đích.
- Manifest, catalog, checkpoint hoặc parent chain còn nguyên.
- Phiên bản và edition tương thích với target.
- Token, license, key và quyền truy cập cần thiết sẵn sàng.
- Có kiểm tra tính toàn vẹn hoặc restore thử nghiệm.
- Có timestamp dữ liệu mới nhất để đo actual RPO.

Ví dụ trạng thái cần lưu trong backup inventory:

~~~yaml
backup_name: telemetry-2026-12-07T010000Z
engine: influxdb3-enterprise
storage_engine: upgraded
backup_type: incremental
parent: telemetry-2026-12-07T000000Z
started_at: 2026-12-07T01:00:00Z
completed_at: 2026-12-07T01:03:20Z
status: completed
recovery_point_time: 2026-12-07T00:59:40Z
scope:
  databases:
    - telemetry
  metadata: catalog
verification:
  object_copy: passed
  restore_test: 2026-12-07
~~~

Đây là manifest minh họa do quy trình vận hành tự quản lý, không phải định dạng file bắt buộc của InfluxDB. Không ghi plaintext token hoặc secret vào inventory.

### 16.1. Đo tuổi recovery point

Một dashboard vận hành có thể theo dõi:

~~~text
recovery_point_age_seconds = now - newest_verified_recovery_point
backup_completion_age_seconds = now - newest_successful_backup_completion
backup_job_duration_seconds = completed_at - started_at
~~~

Cảnh báo theo recovery_point_age_seconds mới trực tiếp phản ánh khoảng cách tới RPO. backup_completion_age_seconds là chỉ báo phụ, vì completion time không luôn bằng recovery point time.

## 17. Thiết kế RTO cho môi trường khôi phục

RTO ngắn thường cần chuẩn bị trước nhiều thành phần thay vì đợi sự cố mới dựng.

Danh sách cần chuẩn bị:
- Máy chủ/cluster DR hoặc hạ tầng có thể provision tự động.
- Phiên bản InfluxDB và storage engine tương thích.
- Volume, object-store bucket/container và network route.
- IAM role, access key hoặc workload identity.
- Token/admin credential và secret manager.
- TLS certificate, DNS, load balancer và firewall rule.
- Telegraf, Grafana, ứng dụng client và connection endpoint.
- License Enterprise phù hợp với storage/cluster DR.
- Runbook theo đúng phiên bản và người phê duyệt.
- Dữ liệu kiểm thử để xác nhận query/write.

Cold standby có chi phí thấp hơn nhưng thời gian provision và restore thường dài hơn. Warm standby có sẵn hạ tầng và cấu hình giúp rút ngắn RTO. Hot standby có thể giảm thời gian chuyển đổi nhưng tăng chi phí và độ phức tạp; vẫn cần backup độc lập để xử lý xóa nhầm, corruption và ransomware.

## 18. Xác minh dữ liệu sau khi restore

Đừng đánh giá phục hồi chỉ bằng việc service trả HTTP 200 hoặc CLI báo hoàn tất.

### 18.1. Kiểm tra cấu trúc

- Database/bucket cần thiết tồn tại.
- Measurement/table và schema mong đợi có thể truy vấn.
- Retention và cấu hình namespace đúng.
- Tag/field type không bị thay đổi ngoài dự kiến.
- Catalog hoặc metadata không báo lỗi.
- Token, user, role và permission cần thiết hoạt động.
- Telegraf và ứng dụng có thể kết nối.

### 18.2. Kiểm tra độ đầy đủ time-series

Với mỗi measurement/table quan trọng:
- Kiểm tra timestamp sớm nhất và mới nhất.
- So sánh số điểm hoặc số dòng trong các khoảng đại diện.
- Kiểm tra khoảng trống bất thường.
- Kiểm tra tag set và field quan trọng.
- Chạy query dashboard và alert rule.
- Kiểm tra dữ liệu trước/sau recovery point.
- Xác minh retention không xóa dữ liệu cần giữ.

Ví dụ SQL kiểm tra timestamp trong InfluxDB 3:

~~~sql
SELECT
    MIN(time) AS first_seen,
    MAX(time) AS last_seen,
    COUNT(*) AS point_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
~~~

Ví dụ InfluxQL trong InfluxDB 1.x/2.x compatibility:

~~~sql
SELECT COUNT("temperature_c")
FROM "sensor_readings"
WHERE time > now() - 24h
~~~

Câu query cần chỉnh theo schema và ngôn ngữ truy vấn đang dùng. Không dùng cùng một query cho mọi thế hệ InfluxDB.

### 18.3. Kiểm tra ingest sau phục hồi

Sau khi khôi phục:
- Kiểm tra Telegraf output và lỗi write.
- Kiểm tra broker/queue backlog nếu pipeline có message broker.
- Quyết định có replay dữ liệu bị thiếu hay không.
- Xác định cách xử lý duplicate point hoặc event.
- So sánh timestamp sự kiện với timestamp ingest.
- Xác nhận alert không firing giả vì thiếu dữ liệu.
- Theo dõi write throughput, query latency và disk/object-store pressure.

Nếu replay từ nguồn, phải xác định cursor/offset hoặc khoảng thời gian cần replay. Không gửi lại toàn bộ lịch sử mà không đánh giá semantics ghi và nguy cơ ghi trùng.

## 19. Backup độc lập cho các thành phần ngoài InfluxDB

Một kế hoạch khôi phục dịch vụ telemetry nên có ma trận riêng:

| Thành phần | Dữ liệu/cấu hình cần bảo vệ | Cách bảo vệ |
| --- | --- | --- |
| Telegraf | telegraf.conf, plugin config, secret reference, service config | Git riêng tư, secret manager, configuration management |
| Grafana | Dashboard, datasource provisioning, alert rules, contact points | Grafana provisioning/export và backup database phù hợp |
| Kapacitor | Task, TICKscript, state/config nếu còn sử dụng | Export task và bảo vệ storage |
| Broker | Topic/queue config, retention, consumer offsets nếu cần replay | Backup config và cơ chế snapshot/replication của broker |
| Object storage | Bucket policy, IAM, versioning, lifecycle | Infrastructure as code và backup account riêng |
| Secrets | Token, key, certificate, CA | Secret manager có versioning và recovery procedure |
| Hạ tầng | DNS, firewall, VM/container spec, volume mapping | IaC, image/version pinning và runbook |
| Tài liệu | Runbook, schema, data ownership, RPO/RTO | Repository có kiểm soát và bản sao độc lập |

Không đặt secret plaintext trong cùng repository chứa dashboard hoặc Telegraf config. Backup của cấu hình cũng cần kiểm soát quyền truy cập và encryption.

## 20. Lập lịch backup và retention của bản backup

Backup retention là chính sách giữ recovery copies, khác với retention của bucket/database.

Ví dụ chính sách minh họa:
- Backup thường xuyên để đáp ứng RPO ngắn.
- Daily recovery point giữ 30 ngày.
- Weekly recovery point giữ 8–12 tuần.
- Monthly archive giữ theo yêu cầu kiểm toán.
- Một bản sao nằm ở account/region độc lập.
- Object lock/immutability nếu yêu cầu bảo vệ khỏi xóa hoặc ransomware.

Thiết kế retention phải tính tới:
- Dung lượng full backup.
- Tốc độ thay đổi dữ liệu và kích thước incremental.
- Số mắt xích phụ thuộc giữa incremental backup.
- Thời gian cần giữ theo nghiệp vụ/kiểm toán.
- Chi phí storage, retrieval và egress.
- Khả năng restore về phiên bản tương thích.
- Quyền xóa backup và tách biệt quyền quản trị.

Định kỳ kiểm tra cả backup cũ. Một bản backup lưu 12 tháng nhưng không còn tool/version để restore vẫn không phải recovery point đáng tin.

## 21. Runbook chọn recovery point

Khi có sự cố, thực hiện theo trình tự quyết định:

1. Xác định thời điểm dữ liệu bắt đầu không đáng tin cậy.
2. Xác định loại sự cố: mất hạ tầng, xóa nhầm, corruption, ghi sai hay compromise.
3. Xác định database/bucket/table và khoảng thời gian bị ảnh hưởng.
4. Xác định phiên bản, edition và storage engine.
5. Liệt kê recovery points thành công, integrity đã xác minh và tuổi dữ liệu.
6. Chọn recovery point đáp ứng mục tiêu nghiệp vụ và tránh đưa dữ liệu hỏng trở lại.
7. Tính actual RPO dự kiến từ timestamp của recovery point.
8. Ước tính thời gian provision, restore, validation và cutover để so với RTO.
9. Kiểm tra license, token, key, network và phụ thuộc bên ngoài.
10. Phê duyệt phạm vi restore và thông báo downtime.
11. Restore trong môi trường hoặc cluster đã chọn.
12. Xác minh dữ liệu, query, write và ứng dụng trước khi mở lại traffic.

Nếu không có recovery point nào đạt RPO, báo rõ lượng dữ liệu dự kiến mất và xin quyết định nghiệp vụ. Không âm thầm chọn backup cũ nhất hoặc restore toàn cluster khi phạm vi sự cố chỉ nằm ở một bucket.

## 22. Diễn tập phục hồi và cải tiến mục tiêu

Thực hiện diễn tập theo nhiều tình huống:

- Mất một database/bucket.
- Mất node hoặc volume.
- Object store chính không truy cập được.
- Xóa nhầm hoặc ghi sai dữ liệu.
- Mất token, license hoặc secret.
- Khôi phục sang host/region mới.
- Khôi phục toàn bộ pipeline Telegraf → InfluxDB → Grafana.

Mỗi lần diễn tập cần:
- Chọn recovery point có timestamp rõ ràng.
- Đo actual RPO sau restore.
- Đo RTO từ lúc bắt đầu sự cố theo quy ước tới lúc service usable.
- Ghi bước nào mất nhiều thời gian nhất.
- Ghi lỗi do thiếu credential, permission, network hoặc version.
- Cập nhật runbook và automation.
- Kiểm tra lại backup chain và quyền truy cập.
- Lập hành động cải tiến có owner và deadline.

Một quy trình backup chỉ được coi là đạt khi đã có bằng chứng restore. Job xanh trong scheduler chỉ chứng minh tác vụ đã chạy, không chứng minh dữ liệu có thể sử dụng.

## 23. Bài thực hành có đáp án

**Bài 1 — RPO.** Sự cố xảy ra lúc 14:30, recovery point mới nhất đã xác minh có dữ liệu đến 14:18. Actual RPO là bao nhiêu?

**Đáp án:** 12 phút. So sánh 12 phút với RPO mục tiêu của workload.

**Bài 2 — RTO.** Lệnh restore chạy 20 phút, nhưng cần thêm 10 phút kiểm tra query và 5 phút reconnect ứng dụng. Nếu mục tiêu RTO là 30 phút, hệ thống có đạt không?

**Đáp án:** Chưa. Tổng thời gian phục hồi là ít nhất 35 phút, chưa tính phát hiện và provision nếu chúng thuộc định nghĩa RTO.

**Bài 3 — Retention.** Bucket giữ dữ liệu 90 ngày. Điều này có bảo đảm có thể restore về 90 ngày trước không?

**Đáp án:** Không. Retention quy định dữ liệu trực tuyến được giữ bao lâu; khả năng restore phụ thuộc backup/archive và recovery point còn tồn tại.

**Bài 4 — InfluxDB 1.x.** Backup với -start và -stop có chỉ lấy từng point trong time range không?

**Đáp án:** Không. InfluxDB 1.x chọn shard có dữ liệu trong range và backup toàn bộ shard; khi restore có thể xuất hiện dữ liệu ngoài range.

**Bài 5 — InfluxDB 2.x.** Restore bucket có tên đã tồn tại có được hỗ trợ trực tiếp không?

**Đáp án:** Không. Dùng --new-bucket để restore vào tên mới hoặc thực hiện quy trình thay thế bucket được kiểm soát.

**Bài 6 — InfluxDB 2.9+.** Vì sao full restore cần lưu operator token trước nâng cấp?

**Đáp án:** Token hashing mặc định khiến backup không chứa plaintext operator token; full restore cần token qua --operator-token.

**Bài 7 — InfluxDB 3 Core.** Có thể dùng influx backup như InfluxDB 2.x không?

**Đáp án:** Không. Core hiện không có built-in backup/restore commands; phải sao chép object-storage state theo đúng thứ tự được tài liệu hóa.

**Bài 8 — InfluxDB 3 Enterprise.** Backup incremental inc-2 cần restore riêng base, inc-1, inc-2 theo ba lệnh không?

**Đáp án:** Không. Restore từ incremental mới nhất tự đi theo parent chain về full backup.

**Bài 9 — Phạm vi.** Grafana dashboard và Telegraf configuration có chắc nằm trong backup object storage của InfluxDB 3 Core không?

**Đáp án:** Không. Đây là tài nguyên ngoài InfluxDB và cần export/backup bằng hệ thống quản lý cấu hình tương ứng.

**Bài 10 — Xác minh.** CLI báo restore hoàn tất. Có thể mở traffic ngay không?

**Đáp án:** Chưa. Phải kiểm tra database/table, timestamp, point count, query, write, permission, Telegraf, dashboard và alert trước khi coi dịch vụ usable.

## 24. Checklist xác định RPO, RTO và phạm vi

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Owner | Ai chịu trách nhiệm dữ liệu và quyết định khôi phục? | Có owner nghiệp vụ và kỹ thuật |
| Criticality | Dữ liệu phục vụ nghiệp vụ nào? | Đã phân tier |
| RPO target | Mất tối đa bao nhiêu thời gian dữ liệu? | Có con số được phê duyệt |
| Recovery point | Timestamp mới nhất đã xác minh là gì? | Đo được actual RPO |
| RTO target | Dịch vụ phải usable trong bao lâu? | Có thời hạn được phê duyệt |
| RTO measurement | Có bao gồm phát hiện, provision, validation và cutover? | Định nghĩa bắt đầu/kết thúc rõ |
| Data scope | Database/bucket/table/time range nào? | Danh sách cụ thể |
| Metadata | Catalog, retention, mapping, shard và permission nào cần? | Đã kiểm kê |
| External assets | Telegraf, Grafana, broker, secrets, TLS, license có backup riêng? | Có nguồn khôi phục |
| Version | InfluxDB edition, version và storage engine? | Đã chọn đúng backup procedure |
| Compatibility | CLI/backup format có tương thích target? | Có kiểm tra trước restore |
| Consistency | Backup point có nhất quán và đã completed? | Có bằng chứng trạng thái |
| Independence | Backup có tách khỏi nguồn chính? | Có account/region hoặc storage độc lập |
| Restore behavior | Restore overwrite, rollback hay additive? | Đã hiểu ảnh hưởng dữ liệu sau backup |
| Validation | Có kiểm tra timestamp, count, query và write? | Có test script/runbook |
| Replay | Có thể lấy lại dữ liệu từ nguồn? | Cursor, duplicate và replay path rõ |
| Drill | Đã diễn tập và đo RPO/RTO? | Có kết quả và hành động cải tiến |

## 25. Tài liệu chính thức để tra cứu

1. [InfluxDB 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — backup format, database/RP/shard, time-range backup, giới hạn shard và restore.
2. [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — influx backup, dữ liệu/metadata và token hashing.
3. [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — bucket restore, full restore, --new-bucket và --operator-token.
4. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — manual object-storage backup/restore, copy order, recovery point và versioning.
5. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — upgraded storage engine, full/incremental backup, restore, Parquet engine cũ và license DR.

> **Nguyên tắc quyết định:** chọn RPO từ lượng dữ liệu nghiệp vụ chấp nhận mất; chọn RTO từ thời gian tối đa dịch vụ được phép gián đoạn; sau đó xác định chính xác database/bucket/table, metadata, cấu hình và phụ thuộc cần khôi phục. Đánh giá theo recovery point nhất quán và kết quả diễn tập, không dựa riêng vào lịch backup hoặc trạng thái job thành công.
