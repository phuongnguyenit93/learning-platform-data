# Phân biệt HA, replication và backup

> **Chương:** Triển khai và mở rộng. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học phân biệt ba lớp bảo vệ thường bị gọi chung là “dự phòng”: High Availability (HA) giữ dịch vụ tiếp tục hoạt động khi một thành phần lỗi; replication tạo bản sao dữ liệu trên node hoặc instance khác; backup tạo bản sao có thể khôi phục về một mốc đã chọn. Ba cơ chế giải quyết các loại sự cố khác nhau và cần được thiết kế cùng nhau.

## 1. Mục tiêu và phạm vi phiên bản

Một cụm InfluxDB có nhiều node không tự động có backup an toàn. Một bản sao dữ liệu ở node khác cũng không đảm bảo ứng dụng vẫn truy cập được khi endpoint, mạng hoặc control plane lỗi. Ngược lại, một bộ backup tốt có thể khôi phục dữ liệu sau khi xóa nhầm, nhưng thường cần thời gian để dựng lại dịch vụ.

Sau bài này, người học có thể:

1. Phân biệt HA, replication, backup và disaster recovery (DR).
2. Đặt mục tiêu Recovery Point Objective (RPO) và Recovery Time Objective (RTO).
3. Đánh giá những loại sự cố mà từng cơ chế xử lý được hoặc không xử lý được.
4. Phân biệt khả năng HA/replication/backup giữa InfluxDB OSS 1.x, Enterprise 1.x, OSS 2.x, InfluxDB 3 Core và InfluxDB 3 Enterprise.
5. Hiểu replication factor, write consistency và hinted handoff trong InfluxDB Enterprise 1.x.
6. Phân biệt replication stream của InfluxDB 2.x với HA đồng bộ.
7. Hiểu read replica, WAL replication và shared object storage trong InfluxDB 3 Enterprise.
8. Chọn đúng công cụ backup/restore theo thế hệ InfluxDB.
9. Thiết kế quy trình backup độc lập, kiểm thử restore và diễn tập DR.

**Phạm vi phiên bản:** các đặc điểm dưới đây tham chiếu InfluxDB OSS 1.x (tài liệu hiện hành 1.13), InfluxDB Enterprise 1.x, InfluxDB OSS 2.x (bao gồm replication API 2.10 và token hashing từ 2.9), InfluxDB 3 Core và InfluxDB 3 Enterprise. Tính năng HA và backup của InfluxDB Cloud là dịch vụ được quản lý; cần kiểm tra SLA, chính sách backup/restore và quyền xuất dữ liệu của đúng sản phẩm/plan.

## 2. Ba khái niệm giải quyết ba vấn đề khác nhau

### 2.1. High Availability (HA)

HA là khả năng duy trì dịch vụ ở trạng thái sử dụng được khi một hoặc nhiều thành phần gặp sự cố trong giới hạn thiết kế. HA thường bao gồm:

- Nhiều node có thể phục vụ cùng một workload.
- Health check để loại node lỗi khỏi lưu lượng.
- Load balancer hoặc cơ chế failover để chuyển request sang node còn khỏe.
- Dữ liệu và metadata sẵn có ở node thay thế.
- Quorum hoặc cơ chế điều phối để tránh hai phía cùng nhận vai trò ghi không hợp lệ.
- Capacity headroom để node còn lại chịu được tải sau khi mất node.

HA tập trung vào **khả năng tiếp tục phục vụ**. HA có thể làm giảm thời gian gián đoạn khi một server hỏng, nhưng không tự bảo vệ khỏi lệnh DELETE nhầm, ứng dụng ghi sai dữ liệu, lỗi schema, mã độc hoặc thao tác quản trị phá hủy toàn bộ bản sao.

### 2.2. Replication

Replication là quá trình sao chép dữ liệu từ một vị trí sang vị trí khác. Bản sao có thể nằm:

- Trên nhiều data node trong cùng một cluster.
- Trên các query node/read replica để phục vụ truy vấn.
- Trên một InfluxDB instance ở site hoặc region khác.
- Trong một hệ thống downstream để phân tích hoặc khôi phục khi site nguồn gặp sự cố.

Replication có hai đặc điểm cần xác định:

1. **Đồng bộ hay bất đồng bộ:** thao tác ghi chỉ được xác nhận sau khi replica ghi xong, hay được xác nhận trước rồi mới sao chép nền.
2. **Phạm vi thao tác:** chỉ ghi mới, hay cả delete, restore, metadata và các thay đổi quản trị.

Replication giúp tăng khả năng chịu lỗi và/hoặc phân phối tải, nhưng một thay đổi sai có thể được sao chép sang mọi replica. Bản sao trực tuyến không phải là bản backup độc lập.

### 2.3. Backup

Backup là bản sao dữ liệu và metadata được tạo tại một mốc thời gian, lưu tách biệt khỏi hệ thống đang chạy và có thể dùng để phục hồi sau mất mát hoặc hỏng dữ liệu.

Một chiến lược backup đáng tin cậy cần:

- Bao gồm dữ liệu và metadata cần thiết để khởi động lại hệ thống.
- Có lịch chạy, retention và kiểm tra tính toàn vẹn.
- Lưu ở failure domain khác với cluster nguồn.
- Có quyền truy cập riêng, mã hóa và chống sửa/xóa ngoài ý muốn.
- Có quy trình restore đã thử nghiệm.

Backup tập trung vào **khả năng quay về một trạng thái trước sự cố**. Backup không tự động chuyển traffic sang một node khác và cũng không đảm bảo dịch vụ tiếp tục chạy trong lúc restore.

### 2.4. Bảng so sánh

| Tiêu chí | HA | Replication | Backup |
| --- | --- | --- | --- |
| Mục tiêu | Tiếp tục phục vụ | Duy trì bản sao dữ liệu | Khôi phục về mốc an toàn |
| Thời điểm dữ liệu | Thường là dữ liệu hiện tại | Có thể gần thời gian thực hoặc trễ | Mốc backup hoặc chuỗi backup |
| Khi node hỏng | Failover sang node còn khỏe | Có thể đọc/ghi từ bản sao nếu kiến trúc hỗ trợ | Restore nếu không còn bản sao dùng được |
| Khi xóa nhầm dữ liệu | Thường không giúp | Delete có thể lan sang replica | Khôi phục bản trước khi xóa |
| Khi hỏng cả site | Cần site/cluster dự phòng khác | Replication liên site có thể giúp | Backup off-site giúp dựng lại |
| RTO | Thường thấp nếu failover tự động | Phụ thuộc promote và routing | Phụ thuộc dung lượng và tốc độ restore |
| RPO | Có thể rất thấp, tùy write consistency | Phụ thuộc độ trễ và bảo đảm replication | Phụ thuộc khoảng cách giữa các lần backup |

## 3. RPO và RTO: biến yêu cầu kinh doanh thành thiết kế

### 3.1. Recovery Point Objective (RPO)

RPO là lượng dữ liệu tối đa mà tổ chức chấp nhận mất, thường biểu diễn bằng thời gian.

Ví dụ:

- RPO = 0: không chấp nhận mất write đã được xác nhận; cần cơ chế đồng bộ/commit phù hợp và phải hiểu chính xác thời điểm write được xem là durable.
- RPO = 30 giây: chấp nhận mất tối đa khoảng 30 giây dữ liệu trong kịch bản DR đã định nghĩa.
- RPO = 24 giờ: có thể chấp nhận khôi phục từ bản backup gần nhất trong ngày.

Replication bất đồng bộ có RPO gắn với replication lag và khả năng giữ hàng đợi. Backup theo lịch có RPO gắn với lần backup thành công gần nhất và phần dữ liệu phát sinh sau đó.

### 3.2. Recovery Time Objective (RTO)

RTO là thời gian tối đa từ lúc dịch vụ gián đoạn đến khi workload trở lại mức phục vụ được.

RTO không chỉ là thời gian InfluxDB khởi động. Nó có thể bao gồm:

1. Phát hiện và xác nhận sự cố.
2. Quyết định failover hoặc DR.
3. Cấp phát hạ tầng và storage.
4. Khôi phục metadata và dữ liệu.
5. Đồng bộ lại replica hoặc replay dữ liệu còn thiếu.
6. Chuyển endpoint, DNS hoặc load balancer.
7. Kiểm tra query, write, dashboard và alert trước khi mở traffic.

### 3.3. Minh họa RPO/RTO

Giả sử một hệ thống tạo metrics liên tục:

| Cơ chế | Mốc dữ liệu khi sự cố | Thời gian phục vụ lại |
| --- | --- | --- |
| HA cùng cluster, replica đã bắt kịp | Gần dữ liệu hiện tại; còn phụ thuộc write consistency và replica lag | Có thể chỉ cần health check và chuyển traffic |
| Replication bất đồng bộ sang site khác | Đến write cuối cùng đã được nhận ở đích | Cần kiểm tra lag, promote đích và chuyển endpoint |
| Backup mỗi 6 giờ | Bản backup thành công gần nhất; có thể mất dữ liệu từ sau mốc đó | Cần dựng target, restore và xác minh |

Không gán một RPO/RTO cố định chỉ dựa trên tên tính năng. Hãy đo bằng diễn tập trên dung lượng, throughput và hạ tầng thật.

## 4. Sự cố nào cần cơ chế nào?

| Sự cố | HA | Replication | Backup/DR |
| --- | --- | --- | --- |
| Một process InfluxDB crash | Có thể chuyển sang node khác nếu có HA | Replica có thể còn dữ liệu | Không phải phản ứng đầu tiên |
| Một server hoặc disk hỏng | Có thể tiếp tục nếu replica/node còn khỏe | Cung cấp bản sao khác | Khôi phục nếu tất cả bản sao hiện hành bị mất |
| Một availability zone mất | Cần node và storage ở zone khác | Cần replication placement khác zone/site | Backup off-site có thể dựng lại |
| Mất toàn bộ region | HA nội region không đủ | Replication liên region có thể hỗ trợ DR | Backup ở region khác hỗ trợ phục hồi |
| Người vận hành DROP nhầm database/bucket | Thường không bảo vệ được | Lệnh xóa có thể lan sang replica | Restore từ bản trước thao tác |
| Ứng dụng ghi sai giá trị trong nhiều giờ | Không xử lý được | Có thể sao chép cả dữ liệu sai | Restore hoặc phục hồi có chọn lọc từ backup |
| Mã độc xóa dữ liệu và backup online | Không đủ | Replica online có thể bị xóa cùng | Cần backup immutable/offline và credential tách biệt |
| Lỗi cấu hình/upgrade làm cluster không khởi động | HA có thể không giúp nếu lỗi chung | Có thể có replica nhưng cùng phiên bản/cấu hình lỗi | Restore hoặc rollback theo runbook |

**Nguyên tắc:** HA xử lý lỗi thành phần; replication xử lý mất bản sao hoặc phân phối dữ liệu; backup xử lý mất mát logic và phục hồi lịch sử. Một thiết kế DR tốt thường cần cả ba.

## 5. Khả năng theo từng thế hệ InfluxDB

| Sản phẩm | HA/cluster tích hợp | Replication | Backup/restore |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | Không hỗ trợ clustering; triển khai một node | Không có replication factor cluster-native | influxd backup và influxd restore; portable format từ 1.5 |
| InfluxDB Enterprise 1.x | Cluster meta node + data node | Replication factor theo shard; write consistency và hinted handoff | influxd-ctl backup/restore, hỗ trợ full/incremental/metadata |
| InfluxDB OSS 2.x | Single-node; không có HA cluster-native | Replication streams/EDR bất đồng bộ tới remote bucket | influx backup và influx restore |
| InfluxDB Cloud (TSM) | Hạ tầng được quản lý bởi InfluxData | Theo dịch vụ/plan | CLI OSS backup/restore không áp dụng cho Cloud; xác minh cơ chế export/DR của dịch vụ |
| InfluxDB 3 Core | Single-node | Không có cluster replica HA tích hợp | Không có lệnh backup/restore built-in; backup thủ công object storage |
| InfluxDB 3 Enterprise | Multi-node HA và read replicas | WAL replication nội cluster; EDR giữa instance là cơ chế riêng | Backup/restore API trên upgraded storage engine; Core-style object storage procedure không thay thế API Enterprise khi API được hỗ trợ |
| InfluxDB 3 Cloud | Dịch vụ được quản lý | Hạ tầng do nhà cung cấp vận hành | Theo chính sách và SLA của dịch vụ |

Không suy ra tính năng của một sản phẩm từ cú pháp API tương thích. Ví dụ, InfluxDB 3 có thể nhận một số API write/query tương thích v1/v2 nhưng không có nghĩa nó dùng cơ chế cluster, storage engine hay backup của InfluxDB 1.x/2.x.

## 6. InfluxDB OSS 1.x và Enterprise 1.x

### 6.1. OSS 1.x: một node, không có HA cluster

InfluxDB OSS 1.x là triển khai single-node. Nếu server không hoạt động, write và query tới server đó không thể tiếp tục. Đặt thêm load balancer trước một node không tạo HA; load balancer chỉ chuyển request, không tạo thêm nơi lưu dữ liệu.

Để giảm rủi ro với OSS 1.x:

- Dùng storage bền vững và theo dõi disk/SMART/filesystem.
- Backup database và metadata định kỳ.
- Lưu backup ngoài máy chủ hoặc ngoài site.
- Chuẩn bị máy thay thế và kiểm tra restore.
- Nếu cần replica liên tục hoặc failover tự động, đánh giá InfluxDB Enterprise 1.x hoặc kiến trúc chuyển dữ liệu sang instance dự phòng do ứng dụng quản lý.

### 6.2. Enterprise 1.x: meta nodes và data nodes

InfluxDB Enterprise 1.x có hai nhóm node:

- **Meta nodes:** lưu cluster metadata như database, retention policy, shard placement, users, permissions và continuous queries. Các meta node dùng Raft để đạt consensus.
- **Data nodes:** lưu raw time-series data, measurement, tag và field values. Các data node trao đổi dữ liệu và phân phối query.

Cluster HA cần odd number of meta nodes để đạt quorum. Cấu hình phổ biến là ba meta nodes; cluster có thể tiếp tục hoạt động khi mất một meta node và hai node còn lại vẫn đạt quorum. Mất quorum có thể làm các thao tác metadata như tạo database, retention policy hoặc user không thực hiện được.

Data nodes được mở rộng theo nhu cầu lưu trữ, write và query. Một data node vẫn có thể tạo cluster hợp lệ nhưng không có data redundancy.

### 6.3. Replication factor (RF)

Replication factor được cấu hình trong retention policy và quyết định số bản sao của mỗi shard trên các data nodes:

- RF = 1: một bản sao; mất node giữ shard đó có thể làm dữ liệu của shard không truy cập được.
- RF = 2: hai bản sao trên hai data nodes khác nhau; có thể chịu lỗi một bản sao nếu topology và node còn lại đáp ứng.
- RF = 3: ba bản sao; tăng khả năng chịu lỗi nhưng tốn thêm storage, network và write work.

RF không phải số lượng node của cluster. Với N data nodes và RF = X, cluster phân phối shard theo shard group để dùng các node phù hợp. RF của một shard group đã tạo không tự tăng khi thêm data node sau đó; thay đổi topology cần được lên kế hoạch cho shard groups mới.

### 6.4. Write consistency trong Enterprise 1.x

HTTP write API hỗ trợ tham số consistency:

| Mức | Điều kiện trả thành công | Đánh đổi |
| --- | --- | --- |
| any | Có node nhận write thành công hoặc node nhận ghi write vào hinted handoff | Tăng khả năng nhận write khi replica lỗi; success có thể mới chỉ nằm trong hàng đợi hinted handoff |
| one | Ít nhất một replica ghi thành công | Độ trễ thấp hơn; các replica còn lại có thể cập nhật sau |
| quorum | Phần lớn replica ghi thành công | Cân bằng giữa khả năng ghi và mức xác nhận; với RF = 2, quorum tương đương all |
| all | Tất cả replica ghi thành công | Xác nhận chặt hơn nhưng một replica lỗi có thể làm write thất bại |

quorum chỉ có ý nghĩa khác all khi RF lớn hơn 2. Một write trả lỗi vẫn có thể được lưu sau đó nếu dữ liệu đã vào hinted handoff và hàng đợi được drain thành công. Ngược lại, một write trả thành công ở mức any có thể chưa được ghi trên mọi replica.

### 6.5. Hinted handoff không phải backup

Hinted handoff là hàng đợi bền vững trên disk để lưu write cần gửi tới data node đang offline hoặc lỗi. Khi node trở lại, hệ thống tiếp tục chuyển dữ liệu trong hàng đợi.

Hinted handoff giúp cluster bù các write bị lỡ trong một outage tạm thời. Nó không phải bản backup độc lập:

- Hàng đợi có giới hạn dung lượng và tuổi dữ liệu.
- Nếu node/host chứa queue bị mất cùng dữ liệu, queue cũng có thể mất.
- Nó không giữ nhiều phiên bản lịch sử để undo một lệnh xóa sai.
- Khi node trở lại, hinted handoff tạo write burst; cluster cần đủ headroom để vừa nhận traffic mới vừa drain queue.

### 6.6. Backup Enterprise 1.x

Enterprise 1.x cung cấp influxd-ctl backup và influxd-ctl restore. Backup có thể là:

- Full backup: metastore và shard data.
- Incremental backup: metastore và shard data thay đổi kể từ backup trước.
- Metadata-only backup: chỉ metastore.

Incremental là chiến lược mặc định của công cụ Enterprise khi thư mục backup đã có dữ liệu trước đó; nếu chưa có backup thì lần đầu tạo full backup. Giữ full, incremental và metadata-only backup theo các thư mục/quy trình riêng để tránh nhầm lẫn khi restore.

Metastore backup có thể chứa usernames và passwords. Bảo vệ backup bằng mã hóa, quyền truy cập chặt và storage tách biệt. Backup/restore đi qua meta node dùng để chạy lệnh; network I/O của meta node có thể giới hạn tốc độ backup/restore.

## 7. Backup InfluxDB OSS 1.x

### 7.1. Portable backup

Với InfluxDB OSS 1.5 trở lên, portable format là lựa chọn thường dùng nếu không cần tương thích ngược với 1.4 trở xuống.

Ví dụ backup database:

~~~bash
influxd backup -portable -db metrics /backups/metrics
~~~

Backup tất cả database:

~~~bash
influxd backup -portable /backups/influxdb-full
~~~

Portable format gồm metadata, các shard archive và manifest. Công cụ backup cần service influxd đang chạy, ngoại trừ một số quy trình offline legacy restore.

### 7.2. Những giới hạn phải hiểu

- influxd backup bỏ qua WAL files và dữ liệu chỉ còn trong in-memory cache.
- Backup theo -start/-end chọn shard có khoảng thời gian giao với range; nó không cắt riêng từng point trong shard. Restore có thể đưa vào dữ liệu nằm ngoài khoảng thời gian đã yêu cầu.
- InfluxDB OSS 1.13 không hỗ trợ incremental backup theo nghĩa của Enterprise.
- Portable backup nên được restore lên cùng version hoặc version chỉ khác minor theo ma trận tương thích được tài liệu cho phép; không giả định có thể restore xuyên major version.
- Restore vào database đã tồn tại có giới hạn và có thể cần restore vào database tạm rồi copy dữ liệu bằng query.

### 7.3. Ví dụ restore

Restore một database vào target chưa có database đó:

~~~bash
influxd restore -portable -db metrics /backups/metrics
~~~

Nếu database đích đã tồn tại, hãy đọc đúng hướng dẫn -newdb/-newrp của portable restore hoặc dùng database tạm để kiểm tra trước. Offline legacy restore có thể overwrite dữ liệu đích; không chạy trên production nếu chưa xác minh backup, target và kế hoạch rollback.

## 8. InfluxDB OSS 2.x: single-node, replication streams và backup

### 8.1. OSS 2.x không có cluster HA native

InfluxDB OSS 2.x là single-node. Việc chạy hai tiến trình OSS 2.x sau một load balancer không tạo thành một cluster có shared metadata, shard placement hoặc failover an toàn.

Nếu cần bản sao ở một instance khác, InfluxDB OSS 2.10+ có replication streams (InfluxDB Edge Data Replication) để chuyển write từ bucket được chọn sang bucket remote. Đây là replication bất đồng bộ, không phải cơ chế commit đồng bộ trên hai node.

### 8.2. Đặc điểm của replication stream v2

- Cấu hình remote connection và replication stream cho bucket nguồn/đích.
- Stream chuyển các write operation từ bucket đã chọn.
- Có queue size, max age và trạng thái response để theo dõi.
- Write request lớn có thể được chia thành các batch tối đa 500 kB khi gửi sang remote; một số batch có thể thành công trong khi batch khác lỗi.
- Chỉ write được replicate. Delete và restore không được replicate.

Vì chỉ sao chép write, replication stream không phải bản sao đầy đủ của mọi thao tác quản trị. Nếu người vận hành xóa dữ liệu ở nguồn, remote không tự nhận lệnh xóa tương ứng; nếu restore ở nguồn, restore đó cũng không tự chạy ở đích. Điều này có thể tạo khác biệt dữ liệu giữa hai instance và cần được quản lý rõ ràng.

### 8.3. Theo dõi replication stream

Dùng CLI influx replication list hoặc API GET /api/v2/replications để theo dõi:

- Queue size hiện tại so với giới hạn.
- Latest status code của write tới remote.
- Latest error message.
- Số bytes còn chờ đồng bộ.
- Số points đang được queue trong service metrics.

Queue tăng liên tục cho thấy remote không theo kịp, mạng lỗi hoặc write bị từ chối. Khi queue chạm giới hạn hoặc dữ liệu vượt max age, RPO có thể tăng và dữ liệu có thể bị drop tùy cấu hình. Không coi remote là DR-ready nếu chưa kiểm tra replication lag và khả năng truy vấn dữ liệu mới nhất tại đích.

### 8.4. Backup và restore OSS 2.x

Backup dữ liệu và metadata bằng CLI:

~~~bash
influx backup /backups/influxdb-2026-12-07 -t "$INFLUX_ROOT_TOKEN"
~~~

Restore toàn bộ dữ liệu và key-value metadata:

~~~bash
influx restore --full /backups/influxdb-2026-12-07
~~~

Lệnh --full thay thế dữ liệu và metadata trên server đích. Không dùng nó để “ghép” backup vào một server đang có dữ liệu cần giữ. Có thể restore một bucket sang bucket mới bằng --new-bucket, sau đó kiểm tra dữ liệu trước khi thay endpoint hoặc xóa bucket cũ.

Các lưu ý phiên bản:

- influx backup của OSS 2.x không tương thích với InfluxDB 1.x.
- CLI influx backup không backup dữ liệu InfluxDB Cloud (TSM); tài liệu cũng nêu restore không hỗ trợ trong InfluxDB Cloud.
- Từ InfluxDB OSS 2.9.0, token hashing bật mặc định. Backup không chứa plaintext operator token; khi full restore cần cung cấp token bằng --operator-token với CLI hỗ trợ (2.8.0+). Ghi lại token cần dùng trước khi nâng cấp vì token đã hash không thể lấy lại dạng plaintext.

## 9. InfluxDB 3 Core và Enterprise

### 9.1. InfluxDB 3 Core

InfluxDB 3 Core là bản open-source single-node. Core không cung cấp multi-node HA cluster hoặc read replicas như Enterprise. Dùng Core khi một node đáp ứng yêu cầu availability; nếu node hỏng, cần dựng lại instance từ storage/backup hoặc chuyển sang một kiến trúc dự phòng bên ngoài.

Core lưu dữ liệu và metadata vào object storage. Các backend được hỗ trợ gồm filesystem/local directory, AWS S3 hoặc S3-compatible storage, Azure Blob Storage và Google Cloud Storage. Object store memory không áp dụng cho quy trình backup/restore.

### 9.2. InfluxDB 3 Enterprise

InfluxDB 3 Enterprise hỗ trợ multi-node HA và read replicas. Một cluster nhiều node dùng chung object store, ví dụ S3, Azure Blob Storage hoặc GCS. File object store chỉ hỗ trợ single-node; không chia sẻ --data-dir của nhiều node qua network filesystem để giả lập cluster.

Các node có thể chạy mode riêng:

- ingest: nhận write và xử lý line protocol.
- query: thực thi query và trả dữ liệu.
- compact: compaction và tối ưu dữ liệu.
- process: chạy Processing Engine plugin.

Trong cluster nhiều node, dùng mode rõ ràng; all dành cho single-node Enterprise deployment. Kiến trúc có thể có ít nhất hai node ingest/query đọc ghi cùng object store, query node làm read replica, và một compactor node. Với workload lớn, tách ingest, query và compaction để cô lập tải.

### 9.3. WAL replication giữa ingest và query nodes

Trong kiến trúc multi-node, query nodes theo dõi WAL của ingest nodes và nạp dữ liệu được replicate để phục vụ query. Cấu hình --replication-interval có mặc định 250 ms trong tài liệu storage engine hiện hành; recovery concurrency, steady-state concurrency, queue length và replica buffer có thể điều chỉnh theo workload.

Đây là cơ chế replication nội cluster phục vụ read replicas và workload isolation. Nó có thể có độ trễ: query node lag có thể trả dữ liệu cũ hơn nếu WAL replication không theo kịp. Hãy giám sát replica lag và chọn query endpoint có trạng thái phù hợp.

Object store dùng chung là dependency quan trọng. Nhiều InfluxDB node không bảo vệ được dịch vụ nếu object store, credential, DNS hoặc network tới object store gặp lỗi diện rộng. HA cần được thiết kế trên cả failure domain của database node lẫn storage provider.

### 9.4. InfluxDB 3 Edge Data Replication (EDR)

EDR là cơ chế khác với read replica trong cluster. EDR chuyển dữ liệu từ một InfluxDB 3 Enterprise instance sang một instance khác, hoặc tới dịch vụ đích được hỗ trợ, qua kết nối có thể gián đoạn hoặc băng thông thấp.

Đặc điểm EDR:

- Delivery guarantee at-least-once.
- Hướng push từ upstream sang downstream.
- Giữ thứ tự WAL file theo từng ingest node.
- Có thể phục hồi lịch sử từ compacted files khi dữ liệu đã vượt thời gian giữ WAL.
- Hỗ trợ topology nhiều tầng, ví dụ edge → regional → central.

EDR không phải synchronous replication, không phải hệ thống giải quyết xung đột và không phải backup. At-least-once cũng có nghĩa downstream cần chấp nhận khả năng nhận lại cùng dữ liệu; thiết kế multi-ingest phải tuân theo yêu cầu idempotent writes của EDR.

## 10. Backup InfluxDB 3 Core

### 10.1. Không có lệnh backup/restore built-in

InfluxDB 3 Core hiện không có lệnh backup/restore tích hợp. Tài liệu hướng dẫn backup thủ công các file trong object storage theo thứ tự để tạo bản sao nhất quán.

Các thành phần chính theo node ID:

| Đường dẫn | Nội dung |
| --- | --- |
| catalog/ | Catalog log theo dõi thay đổi metadata |
| _catalog_checkpoint | Checkpoint của catalog |
| wal/ | Write-ahead log chứa dữ liệu đã ghi |
| dbs/ | Parquet files theo database, table và thời gian |
| snapshots/ | Snapshot files tóm tắt Parquet files đã persist |
| table-snapshots/ | Snapshot bảng có thể được tạo lại khi restart; tùy chọn trong backup |

### 10.2. Thứ tự backup

Tài liệu Core khuyến nghị sao chép theo thứ tự:

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Thực hiện trong thời gian downtime hoặc tải thấp nhất có thể để giảm nguy cơ tạo backup không nhất quán. Nếu dùng S3/GCS/Azure, lưu backup vào bucket/prefix riêng có quyền truy cập tách biệt. Đừng chỉ bật versioning cho bucket dữ liệu rồi mặc định xem đó là quy trình backup đã được kiểm chứng.

### 10.3. Thứ tự restore

Restore Core ghi đè dữ liệu đích. Tài liệu khuyến nghị:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Dừng InfluxDB trước khi restore, khôi phục đúng node ID và file layout, đặt lại ownership/permission, rồi mới khởi động. Không chạy lệnh xóa thư mục dữ liệu hoặc restore ghi đè trên production nếu chưa xác minh backup và target; hãy thử trên instance cô lập trước.

## 11. Backup InfluxDB 3 Enterprise

InfluxDB 3 Enterprise có Backup and Restore API cho upgraded storage engine. Các endpoint này yêu cầu:

- Storage engine nâng cấp, bật bằng --use-pacha-tree.
- Compactor node có backup/restore engine.
- Admin/operator token hoặc admin user.

Backup và restore chạy bất đồng bộ. Request bắt đầu trả về handle/trạng thái in_progress; operator cần poll endpoint trạng thái đến khi job completed hoặc failed.

Ví dụ bắt đầu full backup:

~~~bash
curl --request POST "https://influxdb3.example:8181/api/v3/enterprise/backup" \
  --header "Authorization: Bearer INFLUX_ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"name":"nightly-backup","type":"full","force":false}'
~~~

Ví dụ bắt đầu restore từ backup:

~~~bash
curl --request POST "https://influxdb3.example:8181/api/v3/enterprise/restore" \
  --header "Authorization: Bearer INFLUX_ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"backup_name":"nightly-backup"}'
~~~

Restore trả về restore_id để theo dõi. Chỉ một restore có thể chạy trên toàn cluster tại một thời điểm. Nếu upgraded storage engine hoặc compactor backup/restore engine không có trên node được gọi, API có thể trả 503 Service Unavailable.

Không suy luận API này tồn tại trên mọi bản 3 Enterprise hoặc mọi storage engine. Kiểm tra đúng version, engine state, node mode và tài liệu phát hành trước khi đưa lệnh vào runbook.

## 12. Vì sao replication không thay thế backup?

Replication thường tối ưu cho dữ liệu hiện tại và khả năng truy cập. Backup cần giữ các điểm khôi phục độc lập theo thời gian.

Các ví dụ:

1. Ứng dụng ghi sai nhiệt độ trong 8 giờ. HA và replication vẫn phục vụ ổn định nhưng sao chép dữ liệu sai; backup trước thay đổi có thể giúp phục hồi.
2. Người vận hành xóa bucket nhầm. Replica đồng bộ có thể cũng bị ảnh hưởng; replication stream v2 không replicate delete nên nguồn và đích lại lệch nhau. Cả hai trường hợp đều cần quy trình restore/đối soát.
3. Mã độc chiếm credential của cluster và xóa object storage. Nếu backup dùng chung credential/quyền xóa, bản backup cũng có thể bị xóa.
4. Một node chết nhưng object storage và replica còn hoạt động. HA/read replica có thể duy trì dịch vụ; không cần restore toàn bộ database chỉ vì một node lỗi.

Backup cần có failure domain và credential độc lập. Nếu backup chỉ là một bản copy trong cùng filesystem, cùng account cloud và cùng quyền quản trị với production, nó vẫn có thể bị phá hủy cùng lúc.

## 13. Vì sao backup không thay thế HA?

Backup bảo vệ dữ liệu lịch sử nhưng không phải endpoint phục vụ liên tục:

- Restore có thể cần nhiều phút hoặc nhiều giờ tùy dung lượng.
- Hạ tầng thay thế, DNS, load balancer và credential cần được chuẩn bị.
- Dữ liệu sau mốc backup có thể phải replay từ Telegraf, Kafka hoặc nguồn upstream.
- Sau restore cần xác minh schema, retention, task, dashboard, alert và quyền truy cập.

Nếu ứng dụng cần tiếp tục nhận write trong lúc một node lỗi, backup-only không đáp ứng mục tiêu RTO thấp. Cần HA hoặc một cơ chế failover đã được diễn tập.

## 14. Thiết kế chiến lược 3-2-1 và backup độc lập

Một chiến lược phổ biến là giữ ít nhất:

- 3 bản sao dữ liệu cần bảo vệ.
- 2 loại media hoặc failure domain khác nhau.
- 1 bản ở ngoài site/region chính.

Với time-series database, bổ sung:

1. **Immutable hoặc offline copy:** hạn chế tài khoản production xóa/sửa backup.
2. **Mã hóa:** mã hóa khi truyền và khi lưu; bảo vệ key riêng với storage.
3. **Credential tách biệt:** job backup dùng quyền đọc/copy tối thiểu; restore credential được giữ trong secret store riêng.
4. **Metadata:** lưu database/bucket, retention policy, organization, users/tokens, task, dashboard, alert và cấu hình liên quan theo cách an toàn.
5. **Catalog/manifest:** lưu manifest, timestamp, version, backup type và checksum để biết backup bao gồm những gì.
6. **Retention:** giữ daily, weekly và monthly restore points theo RPO/tuân thủ.
7. **Off-site:** bản backup không phụ thuộc cùng server, disk array, zone hoặc cloud account với nguồn.
8. **Restore test:** kiểm tra định kỳ trên target cô lập, không chỉ kiểm tra file backup tồn tại.

Đối với Enterprise 1.x, metastore backup có thể chứa thông tin xác thực; đối với OSS 2.x, token hashing ảnh hưởng nội dung backup và quy trình full restore. Hãy bảo vệ backup như dữ liệu production.

## 15. Xác định lịch backup từ RPO

Khoảng cách giữa các lần backup là một trong những yếu tố quyết định RPO. Ví dụ nếu RPO tối đa là 4 giờ, backup phải hoàn tất thường xuyên hơn 4 giờ và phải tính thêm thời gian job chạy, retry, lỗi storage và xác minh thành công.

Ví dụ lịch minh họa:

| Mục tiêu | Cách triển khai tham khảo |
| --- | --- |
| RPO 24 giờ | Full backup hằng ngày, off-site copy và kiểm tra job |
| RPO 4 giờ | Backup theo chu kỳ ngắn hơn 4 giờ, theo dõi thời điểm hoàn tất và có retry |
| RPO 15 phút | Cần cơ chế log/replication hoặc backup phù hợp với tần suất đó; backup hằng ngày không đáp ứng |
| RPO gần 0 | Cần thiết kế durability/replication đồng bộ hoặc cơ chế ghi bền vững được xác nhận; backup định kỳ vẫn cần để phục hồi lỗi logic |

Đừng dùng thời điểm bắt đầu backup làm mốc RPO. Dùng thời điểm backup hoàn tất và đã được xác minh. Nếu job backup kéo dài 90 phút, dữ liệu phát sinh trong thời gian đó có thể ảnh hưởng đến điểm khôi phục tùy snapshot semantics của sản phẩm.

## 16. Runbook failover và disaster recovery

### 16.1. Failover khi mất một node

1. Kiểm tra health endpoint, node status và lỗi storage/network.
2. Xác định loại node lỗi: meta, data, ingest, query hay compactor.
3. Kiểm tra quorum, shard replicas hoặc read replica lag.
4. Đưa node lỗi ra khỏi load balancer bằng health check.
5. Xác minh write/query qua node còn khỏe.
6. Theo dõi hinted handoff hoặc WAL replica catch-up.
7. Thay node lỗi, đồng bộ dữ liệu và đưa node trở lại khi đã healthy.
8. Ghi nhận thời gian gián đoạn và dữ liệu có thể bị trễ.

Không restore backup toàn cluster chỉ vì một node lỗi nếu cluster còn replica hợp lệ và metadata nhất quán. Restore sai phạm vi có thể ghi đè dữ liệu mới hơn.

### 16.2. DR khi mất cluster hoặc site

1. Tuyên bố sự cố và chốt mốc thời gian.
2. Chọn recovery site/region và xác định nguồn dữ liệu: replica, EDR remote hay backup.
3. Kiểm tra replication lag hoặc backup manifest/complete timestamp.
4. Khởi tạo storage và InfluxDB đúng version tương thích.
5. Khôi phục metadata, shard/bucket/table data và cấu hình theo quy trình phiên bản.
6. Nếu dùng replica bất đồng bộ, đối soát queue và phần dữ liệu còn thiếu.
7. Chuyển Telegraf/application writes và query endpoint sang đích.
8. Kiểm tra query theo các khoảng thời gian cũ/mới, sample count, retention và dashboard.
9. Chỉ mở toàn bộ traffic sau khi xác minh quyền, TLS, alert và capacity.
10. Giữ nguồn cũ ở trạng thái cô lập cho đến khi xác định được hướng đồng bộ ngược hoặc tái tạo.

### 16.3. Tránh split-brain

Không tự động bật hai cluster độc lập cùng nhận write cho cùng logical dataset nếu chưa có cơ chế xác định writer, routing và conflict policy. Khi site chính hồi phục, hai phía có thể chứa các point khác nhau hoặc cùng timestamp với field value khác nhau.

Trước khi failback:

- Chọn một nguồn authoritative.
- Dừng hoặc chặn write ở phía không authoritative.
- Xác định khoảng thời gian cần reconcile.
- Kiểm tra duplicate point và dữ liệu xung đột.
- Chỉ mở lại ghi sau khi đồng bộ hoàn tất và routing rõ ràng.

## 17. Kiểm thử restore và diễn tập HA

Backup chỉ được coi là có giá trị khi đã chứng minh có thể restore. Một lần diễn tập tối thiểu nên:

1. Tạo backup theo lịch production.
2. Copy backup sang storage hoặc account độc lập.
3. Khởi tạo InfluxDB target cô lập với version tương thích.
4. Restore metadata và dữ liệu.
5. Kiểm tra database/bucket, measurement/table, retention, users/permissions và task.
6. Chạy query đại diện trên nhiều time range.
7. So sánh số series/points hoặc aggregate kiểm chứng với nguồn.
8. Đo thời gian từ lúc bắt đầu restore đến lúc query/write hoạt động.
9. Ghi lại phần dữ liệu mất so với mốc cuối cùng.
10. Cập nhật RPO/RTO thực tế và sửa runbook nếu vượt mục tiêu.

### 17.1. Các bài diễn tập nên có

| Bài diễn tập | Điều cần xác minh |
| --- | --- |
| Dừng một data node Enterprise 1.x | Query routing, write consistency, hinted handoff |
| Mất một meta node | Raft quorum còn hoạt động |
| Mất query node InfluxDB 3 Enterprise | Load balancer loại node, query replica còn lại |
| Replica lag tăng | Cảnh báo, queue/buffer và thời gian catch-up |
| Mất kết nối site remote | EDR queue, retention và khả năng replay |
| Xóa nhầm bucket/database trong lab | Có thể phục hồi từ backup trước thao tác |
| Restore toàn bộ vào target mới | Metadata, token, dashboard và query hoạt động |
| Mất object storage access | Cluster xử lý lỗi và phục hồi khi storage trở lại |

Không diễn tập destructive trên production đang phục vụ người dùng. Dùng môi trường lab hoặc recovery target riêng và có người chịu trách nhiệm phê duyệt thời điểm thử nghiệm.

## 18. Các hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
| --- | --- |
| Có hai InfluxDB node là đã có HA | Cần cluster semantics, shared/replicated data, health check, routing và failover |
| RF = 2 nghĩa là có backup | Hai replica online có thể cùng nhận delete hoặc dữ liệu sai |
| Replication luôn đồng bộ | InfluxDB v2 EDR và v3 EDR là bất đồng bộ; InfluxDB Enterprise 1.x có write consistency levels riêng |
| Backup thành công nghĩa là restore được | Cần test restore trên version và môi trường tương thích |
| Object storage có versioning nghĩa là đã có backup | Vẫn cần snapshot/manifest consistency, retention, access separation và restore procedure |
| HA bảo vệ khỏi thao tác xóa nhầm | HA thường làm thao tác sai tiếp tục được phục vụ; backup mới cung cấp điểm khôi phục cũ |
| Replication stream v2 sao chép mọi thay đổi | Chỉ write operations; delete và restore không được replicate |
| Load balancer tạo HA cho OSS single-node | Khi node duy nhất lỗi, không có node dữ liệu thay thế |
| Một backup file là đủ | Cần nhiều restore points, off-site/immutable copy và kiểm tra integrity |
| Có thể failback hai site bằng cách bật cả hai | Cần một writer authoritative và quy trình reconcile để tránh split-brain |

## 19. Lab: thiết kế bảo vệ dữ liệu cho hệ thống metrics

### Bước 1. Viết mục tiêu

Chọn một workload giả lập:

- 20.000 points/giây.
- Dashboard cần query trong giờ làm việc.
- Chấp nhận mất tối đa 5 phút dữ liệu khi mất site.
- Dịch vụ phải trở lại trong 30 phút khi một node hỏng.
- Dữ liệu cần giữ 30 ngày.

RPO 5 phút và RTO 30 phút là mục tiêu của lab, không phải cam kết mặc định của InfluxDB.

### Bước 2. Chọn topology

So sánh:

- OSS single-node + backup: đơn giản, nhưng không đáp ứng RTO 30 phút nếu restore lớn hơn thời gian đó.
- Enterprise 1.x cluster với RF phù hợp: xử lý node failure; cần thêm backup off-site cho lỗi logic/site.
- OSS 2.x + EDR: có remote copy bất đồng bộ; phải theo dõi lag/queue và có runbook promote.
- InfluxDB 3 Enterprise multi-node: shared object storage, ingest/query replicas và compactor; vẫn cần backup/DR.

### Bước 3. Xác định replication policy

Với Enterprise 1.x, chọn RF và consistency dựa trên node failure budget, write latency và yêu cầu durability. Ghi rõ tại sao chọn one, quorum hoặc all.

Với OSS 2.x, cấu hình replication stream trong môi trường lab; theo dõi queue size, latest status và write errors. Thử ngắt remote để quan sát queue, sau đó khôi phục kết nối và đo thời gian catch-up.

Với InfluxDB 3 Enterprise, xác định ingest/query node, shared object store và compactor; đo query replica lag khi tăng write throughput.

### Bước 4. Xây backup schedule

Chọn lịch backup đáp ứng RPO 5 phút hoặc ghi rõ vì sao cơ chế backup không thể đạt yêu cầu đó. Nếu cần RPO ngắn hơn backup interval, kết hợp replication/streaming và backup độc lập.

### Bước 5. Thực hiện restore drill

Restore vào target mới. Không restore đè lên database đang chạy. Kiểm tra:

- Database/bucket/table và retention.
- Dữ liệu ở đầu, giữa và cuối khoảng retention.
- Một số measurement/series đại diện.
- Dashboard/query và quyền truy cập.
- Thời gian restore thực tế.

### Bước 6. Viết runbook

Ghi rõ người quyết định failover, endpoint cần đổi, node nào được promote, cách xác minh replica, backup nào được chọn và cách failback.

### Tiêu chí hoàn thành

- Giải thích được HA, replication, backup và RPO/RTO.
- Chỉ ra được OSS/Enterprise khác nhau ở từng thế hệ InfluxDB.
- Không nhầm replication stream với backup hoặc synchronous HA.
- Chọn được backup/restore command hoặc procedure đúng phiên bản.
- Có một restore test thực tế trong môi trường lab.
- Có runbook failover và DR với điểm kiểm tra dữ liệu.

## 20. Checklist trước khi đưa vào production

- [ ] Đã xác định chính xác sản phẩm và version: OSS 1.x, Enterprise 1.x, OSS 2.x, 3 Core, 3 Enterprise hay Cloud.
- [ ] Đã đặt RPO và RTO cho từng loại sự cố.
- [ ] Đã xác định node failure, zone failure và site failure cần chịu được.
- [ ] HA có health check, load balancer/routing và capacity headroom.
- [ ] Replica placement nằm ở failure domain phù hợp.
- [ ] InfluxDB Enterprise 1.x có meta-node quorum và RF rõ ràng.
- [ ] Write consistency và hinted handoff được chọn/giám sát theo workload.
- [ ] OSS 2.x replication stream được hiểu là asynchronous write replication, không phải HA synchronous.
- [ ] InfluxDB 3 Enterprise dùng shared object store được hỗ trợ và node modes phù hợp.
- [ ] Đã giám sát replica lag, replication queue, WAL backlog và storage errors.
- [ ] Backup bao gồm dữ liệu và metadata cần thiết.
- [ ] Backup được lưu off-site hoặc ở failure domain khác.
- [ ] Backup có encryption, access separation và immutable/offline protection.
- [ ] Backup schedule đáp ứng RPO sau khi tính cả thời gian job hoàn tất.
- [ ] Đã xác minh version compatibility và token/credential cần cho restore.
- [ ] Có restore test định kỳ trên target cô lập.
- [ ] Đã đo RTO thực tế từ lúc bắt đầu sự cố đến lúc ứng dụng hoạt động.
- [ ] Có quy trình xử lý accidental delete, corrupt write và ransomware.
- [ ] Có runbook failover, failback và chống split-brain.
- [ ] Cloud-managed service có SLA, backup/restore responsibility và export path được ghi rõ.

## 21. Câu hỏi tự kiểm tra

1. **HA giải quyết điều gì?** Duy trì dịch vụ khi node/thành phần lỗi trong giới hạn kiến trúc.
2. **Replication giải quyết điều gì?** Tạo bản sao dữ liệu trên node hoặc instance khác.
3. **Backup giải quyết điều gì?** Phục hồi dữ liệu và metadata về một mốc trước sự cố.
4. **Vì sao replication không thay backup?** Dữ liệu sai hoặc lệnh xóa có thể lan sang replica.
5. **RPO là gì?** Mức mất dữ liệu tối đa chấp nhận được, thường tính bằng thời gian.
6. **RTO là gì?** Thời gian tối đa để dịch vụ hoạt động trở lại.
7. **InfluxDB OSS 1.x có native clustering không?** Không; HA cluster là tính năng Enterprise 1.x.
8. **Ba meta nodes Enterprise 1.x có ý nghĩa gì?** Đạt Raft quorum và chịu được một meta node failure.
9. **RF = 1 có data redundancy không?** Không.
10. **quorum và all khác nhau thế nào?** Quorum cần đa số replica; all cần tất cả replica ghi thành công.
11. **Hinted handoff là backup không?** Không; đó là queue bền vững để bù write cho node tạm thời offline.
12. **InfluxDB OSS 2.x replication streams có replicate DELETE không?** Không; chỉ write operations được replicate.
13. **InfluxDB OSS 2.x có native HA cluster không?** Không; OSS 2.x là single-node.
14. **InfluxDB 3 Core có built-in backup commands không?** Không; dùng manual object-storage backup procedure.
15. **InfluxDB 3 Enterprise HA dựa trên điều gì?** Multi-node, shared object store, ingest/query modes và read replicas.
16. **InfluxDB 3 EDR có phải synchronous replication không?** Không; EDR là at-least-once asynchronous replication giữa instances.
17. **Tại sao phải test restore?** File backup có thể thiếu metadata, sai version hoặc không thể khôi phục như kỳ vọng.
18. **Vì sao phải có immutable/off-site backup?** Để giảm nguy cơ backup bị xóa hoặc mã hóa cùng production.

## 22. Tài liệu tham khảo chính thức

- [InfluxDB 1 OSS — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/clusters/): xác nhận OSS 1.x không hỗ trợ clustering.
- [InfluxDB Enterprise 1.x — Clustering](https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/): meta/data nodes, Raft quorum, replication factor, consistency và hinted handoff.
- [InfluxDB Enterprise 1.x — Backup and restore](https://docs.influxdata.com/enterprise_influxdb/v1/administration/backup-and-restore/): full, incremental và metadata-only backup.
- [InfluxDB OSS 1.x — Backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable format, restore constraints và WAL/cache limitations.
- [InfluxDB OSS 2.x — Replicate data](https://docs.influxdata.com/influxdb/v2/write-data/replication/replicate-data/): replication streams, queue, max age và các thao tác không được replicate.
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): influx backup, token requirement và Cloud limitations.
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): influx restore, full restore và token hashing.
- [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual object-storage backup/restore và thứ tự copy.
- [InfluxDB 3 Enterprise — Multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/): HA, shared object store, read replicas và node modes.
- [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): WAL replication, recovery concurrency và replica buffer.
- [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/): điều kiện, API async và restore handle.
- [InfluxDB 3 Enterprise — Edge Data Replication](https://docs.influxdata.com/influxdb3/enterprise/edr/): at-least-once replication giữa instances và các giới hạn.
- [InfluxDB 3 — Which product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): phân biệt Core single-node và Enterprise multi-node HA.

**Kết quả cần nhớ:** HA giữ dịch vụ tiếp tục hoạt động; replication giữ bản sao dữ liệu; backup giữ các điểm khôi phục độc lập. InfluxDB có cơ chế khác nhau theo từng thế hệ và edition: OSS 1.x/2.x và 3 Core là single-node, Enterprise 1.x có shard replication và quorum, còn 3 Enterprise có multi-node HA với shared object storage và read replicas. Hãy đặt RPO/RTO, theo dõi lag/queue, lưu backup ngoài failure domain và diễn tập restore trước khi coi hệ thống đã có khả năng phục hồi.
