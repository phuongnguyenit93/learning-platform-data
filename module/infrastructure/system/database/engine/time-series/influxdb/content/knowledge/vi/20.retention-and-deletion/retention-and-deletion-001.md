# Chọn thời hạn lưu dữ liệu thô, dữ liệu tổng hợp và dữ liệu kiểm toán

> **Chương:** Lưu giữ và xóa. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này hướng dẫn thiết kế thời hạn lưu dữ liệu chuỗi thời gian theo mục đích sử dụng: dữ liệu thô có độ phân giải cao, dữ liệu tổng hợp/downsampled và dữ liệu kiểm toán. Nội dung cũng phân biệt retention tự động với thao tác xóa chủ động, đồng thời chỉ ra khác biệt giữa InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise.

Không có một thời hạn retention phù hợp cho mọi measurement. Dữ liệu thô cần đủ dài để điều tra sự cố và tính lại aggregate; dữ liệu tổng hợp thường cần giữ lâu hơn để xem xu hướng; dữ liệu kiểm toán cần đáp ứng thời hạn theo chính sách nội bộ và nghĩa vụ pháp lý áp dụng. Nếu đặt thời hạn quá ngắn, đội vận hành mất bằng chứng và không thể tái phân tích. Nếu giữ mọi thứ vô thời hạn, chi phí lưu trữ, sao lưu, phục hồi và quản trị dữ liệu sẽ tăng liên tục.

Một thiết kế tốt bắt đầu bằng việc phân loại dữ liệu và xác định thời gian cần truy cập, sau đó mới chọn cấu trúc retention phù hợp với phiên bản InfluxDB đang chạy. Đặc biệt, InfluxDB 3 Core và 3 Enterprise có semantics khác đáng kể so với TSM 1.x/2.x: cách biểu diễn vô hạn, thời điểm dữ liệu hết hạn, khả năng thay đổi retention và mức retention theo table không giống nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại dữ liệu thành raw telemetry, aggregate/downsampled và audit events.
2. Xác định thời hạn lưu từ nhu cầu điều tra, phân tích xu hướng, dung lượng và chính sách tuân thủ.
3. Thiết kế retention khác nhau cho dữ liệu có giá trị và độ phân giải khác nhau.
4. Dùng retention policy (RP) trong InfluxDB 1.x và bucket retention trong InfluxDB 2.x.
5. Phân biệt database retention trong InfluxDB 3 Core với database/table retention trong 3 Enterprise.
6. Hiểu thời điểm hết hạn logic khác thời điểm dữ liệu bị xóa vật lý.
7. Phân biệt retention tự động với DELETE, DROP SERIES, DROP MEASUREMENT, DROP RETENTION POLICY và xóa database/table.
8. Xây dựng quy trình downsample, xác minh aggregate và chỉ hết hạn raw sau khi dữ liệu dẫn xuất đã đầy đủ.
9. Lập kế hoạch capacity, kiểm thử retention và tránh xóa nhầm dữ liệu cần giữ.

## 2. Retention là chính sách vòng đời dữ liệu

### 2.1. Retention trả lời câu hỏi nào?

Retention period là khoảng thời gian hệ thống giữ dữ liệu dựa trên timestamp của point. Khi tuổi dữ liệu vượt thời hạn được cấu hình, dữ liệu được coi là hết hạn theo cơ chế của phiên bản đang dùng.

Retention cần được thiết kế cùng các câu hỏi:

- Dữ liệu này phục vụ dashboard real-time, điều tra sự cố, báo cáo tháng hay kiểm toán?
- Cần giữ độ phân giải gốc trong bao lâu?
- Aggregate nào phải được tạo trước khi raw hết hạn?
- Có yêu cầu giữ audit trail, legal hold hoặc thời gian lưu tối thiểu theo hợp đồng/quy định không?
- Dữ liệu hết hạn phải biến mất khỏi query khi nào, và được giải phóng dung lượng vật lý khi nào?
- Có bản sao lưu hoặc kho lưu trữ dài hạn độc lập không?

Retention không phải backup. Retention loại bỏ dữ liệu theo tuổi; backup phục vụ khôi phục khi mất hoặc hỏng dữ liệu. Một bucket/database giữ 365 ngày vẫn không thay thế backup, vì thao tác DROP hoặc lỗi vận hành có thể làm mất toàn bộ dữ liệu trước thời hạn.

### 2.2. Phân biệt ba lớp dữ liệu

| Loại dữ liệu | Đặc điểm | Mục đích chính | Cách giữ phổ biến |
| --- | --- | --- | --- |
| Raw telemetry | Mẫu gốc, độ phân giải cao, nhiều điểm | Debug, điều tra, phân tích chi tiết | Ngắn đến trung bình |
| Aggregate/downsampled | Giá trị đã gom theo phút/giờ/ngày | Dashboard dài hạn, xu hướng, capacity planning | Trung bình đến dài |
| Audit events | Sự kiện ghi nhận ai làm gì, với đối tượng nào, kết quả ra sao | Truy vết, bảo mật, kiểm toán, điều tra | Theo chính sách và nghĩa vụ áp dụng |

Một hệ thống có thể lưu CPU mỗi 10 giây trong 30 ngày, lưu trung bình/min/max theo 5 phút trong 13 tháng và lưu audit events trong 3 năm. Đây chỉ là cấu hình minh họa; con số thực tế phải xuất phát từ SLO, nhu cầu phân tích, chi phí và chính sách lưu trữ.

### 2.3. Retention theo measurement hay theo nơi lưu trữ?

Trong InfluxDB, cách gắn thời hạn phụ thuộc thế hệ:

- InfluxDB 1.x: retention policy gắn với database; cùng database có thể có nhiều RP.
- InfluxDB 2.x: retention period gắn với bucket; mỗi bucket có một thời hạn.
- InfluxDB 3 Core: retention period gắn với database; không có retention riêng theo table.
- InfluxDB 3 Enterprise: database retention là mặc định; table retention có thể ghi đè database retention cho từng table.

Do đó, quyết định raw/aggregate/audit có thể kéo theo việc tách RP, bucket hoặc database/table. Đừng thiết kế một nơi chứa chung nếu các loại dữ liệu cần vòng đời khác nhau mà phiên bản hiện tại không hỗ trợ retention ở mức chi tiết cần thiết.

## 3. Cách xác định thời hạn lưu

### 3.1. Bắt đầu từ thời gian cần truy cập

Với từng loại dữ liệu, hãy xác định:

1. **Detection window:** khoảng thời gian thường cần để phát hiện vấn đề.
2. **Investigation window:** khoảng thời gian cần truy vấn chi tiết để tìm nguyên nhân.
3. **Reporting window:** chu kỳ báo cáo cần so sánh, ví dụ ngày, tháng, quý hoặc năm.
4. **Late-arrival window:** khoảng thời gian dữ liệu có thể đến muộn và cần backfill.
5. **Compliance/contract window:** thời hạn tối thiểu phải giữ nếu có quy định hoặc hợp đồng áp dụng.
6. **Recovery window:** khoảng thời gian cần thiết để khôi phục sau sự cố.

Retention raw cần bao phủ investigation window, late-arrival window và thời gian đủ để tạo, kiểm tra aggregate. Aggregate cần bao phủ reporting window. Audit cần theo policy được phê duyệt và có thể cần kho lưu trữ độc lập lâu hơn khả năng lưu trực tuyến của InfluxDB.

### 3.2. Ma trận tham khảo ban đầu

| Loại dữ liệu | Thời hạn minh họa | Lý do |
| --- | --- | --- |
| Raw metrics/sensor | 14–30 ngày | Điều tra chi tiết, phát hiện lỗi ingest, tái tính rollup |
| Aggregate 1m/5m | 90–400 ngày | Xem xu hướng theo tháng/năm, so sánh mùa vụ |
| Aggregate 1h/1d | 1–3 năm | Capacity planning và báo cáo dài hạn |
| Audit/administrative events | Theo policy; ví dụ 1–7 năm | Phụ thuộc nghĩa vụ pháp lý, hợp đồng và khả năng điều tra |
| Dữ liệu tạm phục vụ kiểm thử | Vài giờ đến vài ngày | Không cần lưu dài hạn |

Các khoảng trên không phải mặc định InfluxDB và không phải tư vấn pháp lý. Chúng chỉ là điểm khởi đầu để thảo luận với owner của hệ thống, security, compliance và tài chính. Audit event có thể cần giữ lâu hơn metrics; một số metrics có thể cần giữ lâu hơn audit nếu phục vụ an toàn hoặc nghiên cứu.

### 3.3. Không để retention raw ngắn hơn quy trình tạo aggregate

Giả sử raw chỉ giữ 7 ngày nhưng pipeline downsample có thể ngừng hoạt động 10 ngày. Khi pipeline phục hồi, ba ngày dữ liệu cũ nhất đã hết hạn và không thể tạo lại aggregate từ raw trong InfluxDB.

Một quy tắc thực tế:

\[
T_{\text{raw}} \geq T_{\text{rollup lag}} + T_{\text{backfill}} + T_{\text{validation}} + T_{\text{safety margin}}
\]

Ví dụ:
- Rollup chạy mỗi 5 phút.
- Có thể chậm tối đa 24 giờ khi bảo trì.
- Cần 48 giờ để backfill và xác minh.
- Có thêm 48 giờ dự phòng.

Raw cần giữ ít nhất 5 ngày trong tình huống này; vận hành thực tế thường chọn khoảng dài hơn để còn thời gian điều tra. Không đặt retention chỉ dựa trên thời gian dashboard hiển thị.

### 3.4. Chọn độ phân giải aggregate theo câu hỏi

| Dữ liệu gốc | Aggregate | Câu hỏi được hỗ trợ |
| --- | --- | --- |
| CPU mỗi 10 giây | Mean/min/max theo 1 phút | Mức sử dụng trung bình và spike trong ngày |
| CPU mỗi 10 giây | Mean/max theo 1 giờ | Xu hướng tải theo tuần/tháng |
| Nhiệt độ mỗi 30 giây | Min/max/mean theo 5 phút | Theo dõi biến động và ngưỡng |
| Request counter | Delta/sum theo 1 phút | Throughput theo phút |
| Audit event | Không gộp thành số liệu duy nhất | Truy vết actor, hành động, đối tượng và kết quả |

Aggregate phải giữ đủ thông tin để trả lời câu hỏi về sau. Chỉ lưu mean có thể làm mất spike; chỉ lưu max không cho biết mức nền; chỉ lưu count không cho phép dựng lại thứ tự event. Với số liệu phân phối, có thể cần histogram hoặc sketch phù hợp thay vì trung bình.

### 3.5. Giữ audit theo mục đích, không theo dung lượng metrics

Audit record thường cần:
- Timestamp sự kiện.
- Actor hoặc service identity.
- Action và resource/target.
- Kết quả thành công/thất bại.
- Source, tenant hoặc scope cần thiết.
- Correlation/request ID để nối với log liên quan.
- Phiên bản schema và thông tin nguồn phát sinh.

Không gộp các audit event thành một dòng count nếu cần chứng minh ai thực hiện hành động cụ thể. Không dùng InfluxDB như kho audit bất biến duy nhất nếu yêu cầu kiểm toán đòi hỏi chống sửa/xóa; hãy lưu bản sao ở kho có retention lock/immutability và quy trình kiểm soát truy cập phù hợp.

## 4. Thiết kế raw telemetry

### 4.1. Vì sao raw thường có retention ngắn hơn?

Raw telemetry có độ phân giải cao và tốc độ ingest lớn. Nếu giữ mọi mẫu ở độ phân giải 10 giây trong nhiều năm, chi phí dữ liệu, index, compaction, backup và query sẽ tăng. Sau giai đoạn điều tra chi tiết, phần lớn câu hỏi vận hành có thể trả lời bằng aggregate.

Tuy nhiên, raw không nên hết hạn ngay khi dashboard đã có rollup. Giữ đủ lâu để:
- Điều tra incident được phát hiện trễ.
- Phát hiện và sửa lỗi mapping/tag/field.
- Backfill dữ liệu aggregate khi task bị lỗi.
- Kiểm tra spike ngắn bị mất khi gom bucket.
- Đối chiếu mẫu thật với giá trị aggregate.

### 4.2. Những field raw cần giữ lại

Raw nên giữ measurement, tags, fields và timestamp gốc. Không ghi đè raw bằng dữ liệu đã nội suy hoặc downsample. Nếu nguồn có event time và ingest time, cân nhắc giữ cả hai để điều tra dữ liệu đến trễ.

Khi thiết kế raw, tránh tạo tag cardinality cao không cần thiết. Retention giảm số point theo thời gian nhưng không sửa được schema có tag value duy nhất cho mỗi request/session; cardinality vẫn ảnh hưởng index và vận hành trong thời gian dữ liệu tồn tại.

### 4.3. Ví dụ chính sách raw

Giả sử:
- Host metrics mỗi 10 giây.
- Sensor nhiệt độ mỗi 30 giây.
- Raw được giữ 30 ngày.
- Rollup 1 phút được kiểm tra trước khi hết hạn raw.

Cấu hình 30 ngày là một lựa chọn minh họa. Nếu điều tra bảo mật cần xem metrics của 90 ngày trước, tăng raw retention hoặc tạo một lớp lưu trữ raw/archive riêng; đừng kỳ vọng aggregate có thể thay thế dữ liệu chi tiết đã mất.

## 5. Thiết kế dữ liệu tổng hợp và downsampled

### 5.1. Aggregate phải có hợp đồng dữ liệu

Trước khi rút ngắn raw, xác định:
- Khoảng bucket (1m, 5m, 1h, 1d).
- Hàm tổng hợp (mean, min, max, count, sum, last).
- Các tag dimension cần giữ.
- Cách xử lý NULL, missing samples và counter reset.
- Quy tắc timestamp đại diện cho bucket.
- Late data có làm tính lại bucket không.
- Ai chịu trách nhiệm kiểm tra rollup hoàn tất.

Không nên chỉ lưu mean cho mọi field. Với CPU, min/max/mean có thể hữu ích; với request counter, cần tính delta đúng và lưu sum/count; với nhiệt độ, min/max có thể quan trọng hơn mean khi phát hiện vượt ngưỡng.

### 5.2. Tránh tính trung bình của các trung bình

Nếu một bucket lớn được tổng hợp từ các bucket nhỏ có số mẫu khác nhau, không thể lấy trung bình đơn giản của các mean nếu muốn kết quả chính xác.

Ví dụ:
- Bucket A: mean 10, count 100.
- Bucket B: mean 20, count 10.

Mean chính xác của toàn bộ mẫu:

\[
\frac{10 \times 100 + 20 \times 10}{100 + 10} \approx 10.91
\]

Mean của hai mean là 15, sai lệch đáng kể. Để tổng hợp tiếp, giữ sum và count (hoặc aggregate có trọng số tương đương), sau đó tính sum(sum) / sum(count).

### 5.3. Giữ nhiều cấp aggregate

Một thiết kế có thể gồm:
- Raw: 10 giây, 30 ngày.
- Rollup: 1 phút, 400 ngày.
- Rollup: 1 giờ, 3 năm.

Không nhất thiết phải tạo mọi cấp. Chỉ tạo rollup nếu có query/dashboard/báo cáo thực sự sử dụng. Cấp 1 giờ có thể được tính từ raw hoặc từ rollup 1 phút nếu aggregate đủ thông tin và thuật toán có thể kết hợp chính xác.

### 5.4. Xác minh trước khi raw hết hạn

Một quy trình an toàn:
1. Ghi nhận watermark hoặc mốc thời gian rollup đã xử lý.
2. Kiểm tra task/continuous query chạy thành công.
3. Đối chiếu số bucket và sample count với raw trong một cửa sổ đại diện.
4. Kiểm tra gap, late arrival và dữ liệu bị reject.
5. Chỉ cho phép raw hết hạn sau khi rollup vượt qua validation window.
6. Theo dõi alert khi rollup lag tiến gần raw retention.

Không có phép kiểm tra nào khôi phục được raw đã bị retention xóa. Vì vậy, việc kiểm tra rollup là điều kiện trước khi để raw hết hạn, không phải việc tùy chọn sau đó.

## 6. Thiết kế dữ liệu kiểm toán (audit)

### 6.1. Audit không giống metrics

Metrics thường có thể gom theo thời gian và dimension. Audit events thường cần giữ từng sự kiện riêng lẻ để tái dựng chuỗi hành động. Nếu xóa event gốc và chỉ giữ count_by_actor, hệ thống có thể biết có 20 hành động nhưng không thể chứng minh từng hành động là gì.

Audit cần retention theo:
- Chính sách bảo mật và quản trị nội bộ.
- Hợp đồng với khách hàng/đối tác.
- Nghĩa vụ pháp lý áp dụng cho ngành và khu vực.
- Thời gian điều tra sự cố và tranh chấp.
- Legal hold hoặc yêu cầu tạm dừng xóa.

Không có con số chung đúng cho mọi tổ chức. Owner dữ liệu và bộ phận compliance phải phê duyệt thời hạn; InfluxDB chỉ thực thi cấu hình lưu trữ được giao.

### 6.2. Tách audit khỏi raw metrics

Không đặt audit events trong cùng retention scope với raw metrics nếu thời hạn khác nhau. Nếu raw metrics giữ 30 ngày còn audit cần 3 năm, hãy dùng RP/bucket/database/table phù hợp với thế hệ InfluxDB. Điều này tránh việc giảm retention metrics vô tình làm mất audit.

Nếu audit cần chống sửa đổi hoặc bằng chứng dài hạn, lưu bản sao có kiểm soát độc lập ngoài InfluxDB. Retention trong database không tự tạo ra tính bất biến, chữ ký số, legal hold hay chuỗi kiểm chứng toàn vẹn.

### 6.3. Không nhầm retention với xóa theo yêu cầu cá nhân

Retention tự động xóa dữ liệu theo tuổi và policy. Yêu cầu xóa có chủ đích cần xác định đúng phạm vi, căn cứ và ảnh hưởng tới bản sao dẫn xuất/backup. Với dữ liệu kiểm toán, không tự xóa sớm chỉ vì một dashboard không còn cần dữ liệu; phải theo đúng quy trình phê duyệt và lưu giữ đã ban hành.

### 6.4. Bản sao audit và quyền truy cập

Nếu có bản sao audit ở object storage hoặc hệ thống SIEM:
- Quy định ai được đọc, xuất và xóa.
- Bật versioning/retention lock nếu yêu cầu.
- Kiểm tra thời hạn của bản sao và bản gốc không mâu thuẫn.
- Theo dõi thao tác quản trị bucket/database.
- Đảm bảo quy trình khôi phục không ghi đè bằng bản cũ thiếu event.

## 7. Ước tính dung lượng và chi phí

### 7.1. Công thức sơ bộ

\[
\text{Storage} \approx \text{Measured daily growth} \times \text{Retention days}
\]

Nếu dữ liệu vật lý tăng 2 GB/ngày và retention 30 ngày, phần dữ liệu tương ứng xấp xỉ 60 GB trước khi cộng dự phòng, backup, replica và phần index/metadata chưa nằm trong số đo daily growth.

Dùng mức tăng vật lý thực đo trên môi trường đại diện, không lấy kích thước line protocol thô rồi giả định đó là dung lượng đĩa. Tỷ lệ nén thay đổi theo kiểu dữ liệu, tag cardinality, timestamp, field và pattern ghi.

### 7.2. Tính riêng từng lớp

| Lớp | Tốc độ tăng/ngày | Retention | Ước lượng sơ bộ |
| --- | ---: | ---: | ---: |
| Raw | 2 GB | 30 ngày | 60 GB |
| 1m rollup | 0.2 GB | 400 ngày | 80 GB |
| 1h rollup | 0.03 GB | 1.095 ngày | 32.85 GB |
| Audit | 0.05 GB | 1.095 ngày | 54.75 GB |
| **Tổng** | | | **227.6 GB** |

Đây là ví dụ tính toán theo tốc độ tăng vật lý giả định, chưa bao gồm backup, overhead, replica, compaction tạm thời và safety margin. Hãy đo từng lớp sau một khoảng vận hành đủ đại diện rồi cập nhật forecast.

### 7.3. Đưa tăng trưởng vào quyết định retention

Nếu ingest tăng 20% mỗi tháng, dung lượng dự kiến không tăng tuyến tính trong năm. Dùng lịch sử tăng trưởng để dự báo:
- Point/day và byte/day.
- Số series/tag cardinality.
- Số bucket/database/table.
- Dung lượng backup và thời gian restore.
- Dung lượng cần trong lúc compaction hoặc migration.

Retention ngắn hơn có thể giảm storage nhưng cũng giảm thời gian điều tra và khả năng backfill. Hãy đưa cả chi phí vận hành và rủi ro mất khả năng phân tích vào quyết định.

## 8. InfluxDB 1.x: retention policy và shard group

### 8.1. Mỗi database có thể có nhiều RP

Trong InfluxDB 1.x, retention policy gắn với database. Một database có thể chứa:
- raw_30d: raw metrics giữ 30 ngày.
- rollup_400d: aggregate giữ 400 ngày.
- audit_3y: audit events giữ 3 năm.

RP có duration tối thiểu một giờ; `INF` biểu thị vô hạn. Nếu chọn thời hạn dưới một giờ, InfluxDB 1.x không chấp nhận cấu hình đó.

Ví dụ:

~~~sql
CREATE DATABASE "telemetry";

CREATE RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;

CREATE RETENTION POLICY "rollup_400d"
ON "telemetry"
DURATION 400d
REPLICATION 1
SHARD DURATION 7d;

CREATE RETENTION POLICY "audit_3y"
ON "telemetry"
DURATION 1095d
REPLICATION 1
SHARD DURATION 7d;
~~~

Trong InfluxDB OSS, REPLICATION không tạo bản sao phân tán; OSS là single node và replication factor không có hiệu lực. Ví dụ dùng 1 để thể hiện cấu trúc InfluxQL quen thuộc. InfluxDB Enterprise cluster mới sử dụng replication factor cho các node dữ liệu.

Khi tạo database, InfluxDB 1.x thường tự tạo RP tên `autogen` với retention vô hạn. Tạo `raw_30d` với `DEFAULT` sẽ chuyển RP mặc định sang `raw_30d`, nhưng không tự xóa `autogen`. Kiểm tra `SHOW RETENTION POLICIES` và xác nhận không còn writer/query phụ thuộc RP cũ trước khi cân nhắc xóa nó; một RP vô hạn không còn được dùng vẫn có thể chiếm dung lượng nếu còn dữ liệu.

### 8.2. RP mặc định và đường dẫn dữ liệu

RP raw_30d được đặt DEFAULT, nên write/query không chỉ rõ RP sẽ dùng policy này trong database context. Đối với dữ liệu aggregate hoặc audit, hãy ghi rõ RP đích để tránh ghi nhầm vào raw:

~~~sql
SELECT MEAN("usage_user")
INTO "telemetry"."rollup_400d"."cpu_5m"
FROM "telemetry"."raw_30d"."cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Ví dụ minh họa truy vấn tổng hợp và ghi vào measurement đích trong RP dài hạn. Khi triển khai continuous query, cần thiết kế lịch RESAMPLE, khoảng backfill, grouping và xác minh output theo phiên bản InfluxDB 1.x cụ thể.

### 8.3. Thay đổi retention policy

Dùng ALTER RETENTION POLICY để thay đổi duration, shard duration hoặc default:

~~~sql
ALTER RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 21d
SHARD DURATION 1d;
~~~

Thay đổi duration ngắn hơn có thể làm dữ liệu cũ hết hạn theo policy mới. InfluxDB không xóa từng point lẻ để khớp chính xác timestamp; retention enforcement xóa shard group khi toàn bộ time range của shard group đã nằm ngoài retention.

### 8.4. Retention enforcement và shard group

InfluxDB 1.x kiểm tra retention theo chu kỳ; mặc định 30 phút và có thể cấu hình. Dữ liệu được xóa theo shard group, không phải từng point. Thời gian giữ thực tế có thể kéo dài đến khi shard group chứa dữ liệu hết hạn hoàn toàn và lần kiểm tra retention tiếp theo chạy.

Shard group duration mặc định phụ thuộc RP duration:
- RP dưới 2 ngày: shard group 1 giờ.
- RP từ 2 ngày đến 6 tháng: shard group 1 ngày.
- RP trên 6 tháng: shard group 7 ngày.

Nếu cần thời hạn gần với mục tiêu, phải tính cả shard group duration và chu kỳ enforcement. Không dùng thời điểm DURATION như cam kết dữ liệu biến mất khỏi đĩa đúng giây đó.

### 8.5. Xóa RP là thao tác phá hủy

~~~sql
DROP RETENTION POLICY "rollup_400d" ON "telemetry";
~~~

Lệnh này xóa toàn bộ measurement và dữ liệu trong RP đó. Nó không chỉ tắt policy hoặc đặt duration về 0. Trước khi chạy, kiểm tra query, continuous query, dashboard và job nào còn đọc RP; cần backup hoặc xác nhận dữ liệu đã được chuyển nếu cần.

## 9. InfluxDB 2.x: bucket retention

### 9.1. Bucket là đơn vị retention

Trong InfluxDB 2.x, retention period gắn với bucket. Nếu raw, rollup và audit cần thời hạn khác nhau, thường tạo bucket riêng:

~~~bash
influx bucket create --name "metrics-raw" --org "platform" --retention 30d
influx bucket create --name "metrics-5m" --org "platform" --retention 400d
influx bucket create --name "audit-events" --org "platform" --retention 1095d
~~~

Bucket retention có thể là vô hạn hoặc tối thiểu một giờ. Giá trị 0 có nghĩa vô hạn trong InfluxDB 2.x. Kiểm tra giới hạn của dịch vụ Cloud/TSM nếu dùng managed service thay vì OSS.

### 9.2. Xem và cập nhật retention

Liệt kê bucket:

~~~bash
influx bucket list --org "platform"
~~~

Có thể cập nhật bucket retention bằng CLI/API 2.x. Trước khi rút ngắn, kiểm tra:
- Bucket có đang chứa raw cần backfill không.
- Task/Flux job có ghi aggregate đầy đủ không.
- Consumer có query bucket theo thời gian dài hơn không.
- Backup có đủ để phục hồi khi thay đổi policy sai không.

### 9.3. Retention enforcement trong 2.x

Bucket retention tối thiểu một giờ. Shard group duration mặc định thường là 1 giờ khi retention dưới 2 ngày, 1 ngày khi retention từ 2 ngày đến 6 tháng và 7 ngày khi retention dài hơn 6 tháng. Có thể cấu hình shard-group duration riêng khi tạo hoặc cập nhật bucket, nhưng phải ngắn hơn bucket retention.

Trong InfluxDB OSS 2.x, retention enforcement service mặc định chạy mỗi 30 phút. Nó xóa shard group, không xóa từng point. Một shard group chỉ bị xóa khi toàn bộ time range của shard group nằm ngoài bucket retention period.

Ví dụ retention 3 ngày và shard group duration 1 ngày: dữ liệu có thể còn queryable tới khoảng 4 ngày tuổi, chờ shard group hết toàn bộ khoảng thời gian và chu kỳ enforcement. Nếu rút ngắn bucket retention, không mặc định rằng dữ liệu cũ biến mất ngay.

### 9.4. Xóa dữ liệu có điều kiện bằng API

InfluxDB 2.x cung cấp endpoint /api/v2/delete để xóa point theo bucket, time range và predicate:

~~~http
POST http://localhost:8086/api/v2/delete?org=platform&bucket=metrics-raw
Authorization: Token <API_TOKEN>
Content-Type: application/json

{
  "start": "2025-01-01T00:00:00Z",
  "stop": "2025-01-02T00:00:00Z",
  "predicate": "_measurement=\"temperature\" AND device_id=\"sensor-17\""
}
~~~

Nếu bỏ predicate, API xóa toàn bộ dữ liệu trong bucket thuộc khoảng thời gian start/stop. Vì vậy phải kiểm tra bucket, start/stop và predicate trước khi gửi request. API yêu cầu token có quyền phù hợp.

Retention tự động và /api/v2/delete có mục đích khác nhau: một bên hết hạn dữ liệu theo tuổi; bên còn lại xóa chủ động theo điều kiện.

## 10. InfluxDB 3 Core và 3 Enterprise

### 10.1. InfluxDB 3 Core: retention ở database

InfluxDB 3 Core gộp khái niệm database và retention policy cũ thành database retention period. Database có thể chứa nhiều table, nhưng Core không hỗ trợ retention riêng cho từng table.

Ví dụ tạo database raw giữ 30 ngày:

~~~bash
influxdb3 create database --retention-period 30d telemetry_raw
~~~

Tạo database aggregate giữ 400 ngày:

~~~bash
influxdb3 create database --retention-period 400d telemetry_rollup
~~~

Tạo database audit giữ 3 năm:

~~~bash
influxdb3 create database --retention-period 3y audit_events
~~~

Nếu không chỉ định retention period, dữ liệu không hết hạn. Dùng none để biểu thị retention vô hạn. Retention period tối thiểu thực tế là một giờ. Các tài liệu InfluxDB 3 Core hiện hành có khác biệt về việc liệt kê đơn vị phút giữa trang tạo database và trang internals; để tránh phụ thuộc vào khác biệt tài liệu/runtime, ví dụ ở đây dùng đơn vị giờ trở lên và cần xác minh cú pháp trên đúng release.

### 10.2. Quy tắc đặc biệt của InfluxDB 3 Core

- Retention period chỉ đặt khi tạo database và không thể cập nhật sau đó.
- Muốn đổi retention, phải tạo database mới với thời hạn mong muốn rồi migrate dữ liệu.
- none biểu thị không hết hạn.
- 0d hoặc 0h đánh dấu dữ liệu hết hạn ngay ở query time; không có nghĩa vô hạn như một số phiên bản cũ.
- Point vượt retention không còn queryable, dù dữ liệu vật lý có thể còn trong storage cho đến khi retention enforcement service dọn xong.

Điều này ảnh hưởng trực tiếp đến thiết kế raw/aggregate/audit: nếu cần thời hạn khác nhau, tạo database riêng ngay từ đầu. Đừng tạo một database duy nhất rồi kỳ vọng thay đổi retention theo table như 3 Enterprise.

### 10.3. InfluxDB 3 Enterprise: database retention và table override

InfluxDB 3 Enterprise hỗ trợ retention ở database và table:
- Database retention là mặc định cho các table.
- Table retention ghi đè database retention cho table đó.
- Table retention có thể ngắn hơn hoặc dài hơn database retention.
- Database retention có thể cập nhật sau khi tạo.
- Table retention hiện không thể cập nhật sau khi table được tạo; muốn đổi phải thiết kế lại/migrate table theo quy trình hỗ trợ.

Ví dụ database mặc định 90 ngày, bảng metrics raw chỉ giữ 7 ngày, bảng audit giữ 1 năm:

~~~bash
influxdb3 create database --retention-period 90d operations

influxdb3 create table \
  --database operations \
  --tags host,device_id \
  --retention-period 7d \
  metrics_raw

influxdb3 create table \
  --database operations \
  --tags actor,resource_type \
  --retention-period 1y \
  audit_events
~~~

Trong ví dụ, table metrics_raw hết hạn sau 7 ngày, audit_events sau 1 năm; các table không khai báo retention riêng dùng 90 ngày của database. Table retention override database retention, kể cả khi thời hạn table dài hơn database.

### 10.4. Thời điểm dữ liệu hết hạn trong 3.x

InfluxDB 3 Core và Enterprise lọc point hết hạn ở query time. Điều này có nghĩa point vượt retention không xuất hiện trong kết quả query ngay cả khi file vật lý chưa được xóa hoàn toàn.

Retention enforcement service dọn file/compaction bất đồng bộ:
- Core: dữ liệu hết hạn có thể còn trong storage cho tới khi service dọn xong.
- Enterprise: service xóa Parquet files chỉ chứa dữ liệu hết hạn; file trộn dữ liệu cũ/mới có thể được compact và rewrite.

Không dùng việc file còn tồn tại trên đĩa làm bằng chứng rằng dữ liệu vẫn hợp lệ để query. Cũng không xem retention là cam kết xóa vật lý tức thời; nếu có yêu cầu xóa an toàn theo thời hạn cụ thể, cần đối chiếu tài liệu vận hành và cơ chế xóa của đúng deployment.

## 11. So sánh retention theo thế hệ

| Khía cạnh | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- | --- | --- |
| Đơn vị retention | RP trong database | Bucket | Database | Database và table |
| Raw/aggregate/audit khác hạn | Nhiều RP | Nhiều bucket | Nhiều database | Table override hoặc database riêng |
| Vô hạn | INF | 0 | none | none |
| Ý nghĩa zero-duration | Không dùng như cấu hình vô hạn | Bucket retention 0 là infinite | 0d hết hạn ngay ở query time | 0d hết hạn ngay ở query time |
| Đổi retention sau tạo | ALTER RETENTION POLICY | Update bucket | Không hỗ trợ; tạo DB mới và migrate | Đổi database; table retention không đổi sau tạo |
| Thực thi hết hạn | Xóa shard group | Xóa shard group | Query-time filter + physical cleanup | Query-time filter + physical cleanup |
| Độ chi tiết | RP | Bucket | Database | Table override |

Không chuyển nguyên giá trị retention giữa các thế hệ mà không kiểm tra semantics. Đặc biệt, INF, 0, none và 0d không thể dùng thay thế cho nhau.

## 12. Retention tự động và xóa chủ động

### 12.1. Ba loại thao tác khác nhau

| Thao tác | Mục đích | Phạm vi |
| --- | --- | --- |
| Retention enforcement | Tự động hết hạn dữ liệu theo tuổi | RP, bucket, database/table retention |
| Delete theo predicate/time | Xóa một phần dữ liệu được chọn | Measurement/series/point trong khoảng hoặc điều kiện hỗ trợ |
| Drop resource | Xóa measurement, RP, bucket, table hoặc database | Có thể xóa toàn bộ dữ liệu và metadata liên quan |

Không dùng DROP resource để mô phỏng retention ngắn hạn. DROP thường xóa rộng và có thể làm mất dữ liệu ngoài phạm vi mong muốn.

### 12.2. InfluxDB 1.x: DELETE, DROP SERIES và DROP RETENTION POLICY

- DELETE xóa point nhưng không xóa series khỏi index.
- DROP SERIES xóa point và loại series khỏi index.
- DROP MEASUREMENT xóa dữ liệu và series của measurement.
- DROP RETENTION POLICY xóa tất cả measurement và dữ liệu trong RP.
- DROP DATABASE xóa toàn bộ dữ liệu, measurement, series, continuous query và RP của database.

Ví dụ xóa dữ liệu trước một mốc trong measurement:

~~~sql
DELETE FROM "cpu" WHERE time < '2025-01-01T00:00:00Z';
~~~

DELETE trong InfluxQL 1.x không hỗ trợ field trong WHERE. Nếu xóa theo RP, phải xác định đúng RP trong FROM. Với thao tác DROP, kiểm tra phạm vi database/RP/measurement trước và coi đây là thao tác phá hủy.

### 12.3. InfluxDB 2.x: Delete API và bucket deletion

/api/v2/delete xóa dữ liệu trong bucket theo time range và predicate. Nếu bỏ predicate, mọi point trong khoảng thời gian được chỉ định đều bị xóa. Xóa bucket là thao tác rộng hơn và có thể làm mất toàn bộ dữ liệu của bucket; không dùng thay cho delete có điều kiện.

### 12.4. InfluxDB 3: soft delete và hard delete

InfluxDB 3 Core có thao tác xóa table/database qua CLI hoặc HTTP API. Xóa mặc định có thể là soft delete, làm resource không queryable và lên lịch xóa; có thể chỉ định hard deletion ngay hoặc theo thời điểm. Xóa database/table là thao tác phá hủy và không thể khôi phục dữ liệu sau hard delete.

Ví dụ xóa table theo mặc định (soft delete), hoặc yêu cầu hard delete ngay:

~~~bash
influxdb3 delete table --database operations --token <AUTH_TOKEN> metrics_raw
influxdb3 delete table --database operations --token <AUTH_TOKEN> --hard-delete now metrics_raw
~~~

Lệnh hard delete bỏ qua giai đoạn chờ và xóa dữ liệu không thể khôi phục. Chỉ dùng sau khi xác minh database/table, backup, legal hold và phê duyệt xóa.

Không nhầm soft delete resource với retention period: một cái xóa/ẩn resource được chọn; một cái lọc dữ liệu theo tuổi trong resource còn hoạt động.

### 12.5. Quy trình an toàn trước khi xóa

1. Xác định mục tiêu: xóa point, series, measurement, RP, bucket, table hay database.
2. Xác nhận đúng environment, tenant, resource ID/name và time range.
3. Chạy query kiểm kê hoặc đếm dữ liệu trước khi xóa.
4. Kiểm tra backup/restore và legal hold.
5. Xem consumer, task, dashboard và pipeline có phụ thuộc dữ liệu không.
6. Nếu API hỗ trợ, dùng predicate hẹp nhất có thể.
7. Lưu lại ticket, người phê duyệt, điều kiện xóa và kết quả.
8. Xác minh sau xóa bằng query và kiểm tra trạng thái enforcement.

## 13. Bài lab: chọn retention cho hệ thống monitoring

### 13.1. Yêu cầu

Một hệ thống có:
- CPU và memory metrics mỗi 10 giây.
- Sensor nhiệt độ mỗi 30 giây.
- Rollup 5 phút dùng cho dashboard năm.
- Audit events ghi khi admin thay đổi cấu hình.

Đề xuất chính sách thử nghiệm:
- Raw telemetry: 30 ngày.
- Rollup 5 phút: 400 ngày.
- Rollup 1 giờ: 3 năm.
- Audit events: 3 năm theo giả định đã được owner/compliance phê duyệt.

Các con số audit và rollup là ví dụ. Không đưa cấu hình này vào production nếu chưa xác nhận yêu cầu tổ chức.

### 13.2. Phân chia dữ liệu

| Lớp | Measurement/table/bucket | Retention thử nghiệm |
| --- | --- | --- |
| Raw | metrics_raw | 30d |
| Rollup 5m | metrics_5m | 400d |
| Rollup 1h | metrics_1h | 3y |
| Audit | audit_events | 3y |

### 13.3. Triển khai trên InfluxDB 1.x

Tạo database monitoring, sau đó tạo RP tương ứng:
- raw_30d
- rollup_400d
- rollup_3y
- audit_3y

Đặt raw là default nếu phần lớn Telegraf writer không chỉ định RP. Cấu hình job/continuous query ghi rõ RP đích cho aggregate. Kiểm tra SHOW RETENTION POLICIES ON monitoring và xác nhận duration/shard duration.

### 13.4. Triển khai trên InfluxDB 2.x

Tạo bốn bucket trong organization tương ứng. Cấp token write cho Telegraf vào raw bucket, token write cho downsampling task vào aggregate bucket và quyền đọc phù hợp cho dashboard. Xác nhận retention bằng influx bucket list và thử /api/v2/delete trên môi trường test để hiểu phạm vi xóa chủ động.

### 13.5. Triển khai trên InfluxDB 3 Core

Tạo database riêng cho từng retention:
- monitoring_raw với 30d.
- monitoring_5m với 400d.
- monitoring_1h với 3y.
- audit_events với 3y.

Retention không thay đổi được sau khi tạo database trong Core. Kiểm tra chính sách ngay khi provisioning; nếu chọn sai, phải tạo database mới và migrate dữ liệu để thay đổi.

### 13.6. Triển khai trên InfluxDB 3 Enterprise

Có thể tạo database monitoring với retention mặc định 3 năm, sau đó tạo table metrics_raw với 30 ngày, metrics_5m với 400 ngày và metrics_1h với 3 năm. Audit table có thể dùng 3 năm hoặc thời hạn được phê duyệt. Vì table retention không thể cập nhật sau khi tạo, hãy chốt thời hạn trước khi tạo table.

### 13.7. Kiểm tra trước khi cho raw hết hạn

- [ ] Rollup 5m đã có dữ liệu cho toàn bộ cửa sổ cần giữ.
- [ ] Rollup 1h được tính từ nguồn đúng và có count/sum đủ để tổng hợp.
- [ ] Bucket/database đích có retention dài hơn raw.
- [ ] Task/continuous query có alert khi ngừng chạy.
- [ ] Backfill và late-arrival window đã được kiểm thử.
- [ ] Audit event vẫn còn nguyên từng record, không bị gộp thành count.
- [ ] Backup và restore đã được thử.
- [ ] Dữ liệu hết hạn đúng theo semantics của phiên bản.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Raw biến mất trước khi aggregate hoàn tất | Raw retention ngắn hơn rollup lag/backfill | Tăng raw retention và theo dõi watermark |
| Dữ liệu vẫn query được sau retention trong 1.x/2.x | Shard group chưa hết toàn bộ time range hoặc retention check chưa chạy | Kiểm tra shard duration và enforcement interval |
| Bucket 2.x không xóa dữ liệu ngay sau update | Enforcement chạy định kỳ và xóa nguyên shard group | Đợi chu kỳ enforcement; kiểm tra shard-group duration |
| Dữ liệu 3 Core không query được nhưng file còn trên đĩa | Query-time retention đã lọc; physical cleanup chưa xong | Kiểm tra retention enforcement, không suy luận từ file |
| 0d khiến dữ liệu 3.x biến mất khỏi query | Trong 3.x, zero-duration có nghĩa immediate expiry | Dùng none cho vô hạn |
| Không thể đổi retention của database 3 Core | Retention immutable sau create | Tạo database mới với hạn mong muốn và migrate |
| Table audit không giữ lâu hơn database trong 3 Enterprise | Table chưa có retention override | Tạo table với retention riêng; table retention không update sau create |
| DROP RETENTION POLICY làm mất nhiều dữ liệu | Lệnh xóa toàn bộ data trong RP | Kiểm tra RP đích và backup trước thao tác |
| Aggregate dài hạn sai số | Chỉ lưu mean rồi tính mean của mean | Lưu sum/count hoặc aggregate có trọng số |
| Audit thiếu chi tiết sau downsample | Gộp event thành count | Giữ từng audit event riêng và archive bất biến |
| Dung lượng tăng nhanh dù retention ngắn | Ingest tăng, cardinality cao hoặc backup/replica | Đo daily growth, kiểm tra schema và capacity |
| Thay retention nhưng dữ liệu cũ vẫn tồn tại | Nhầm hết hạn logic với xóa vật lý | Đọc semantics query-time và background deletion theo version |

## 15. Bài tập tự kiểm tra

### Bài 1 — Phân loại dữ liệu

CPU mỗi 10 giây, CPU mean/max mỗi 5 phút và event admin thay đổi cấu hình thuộc lớp nào?

**Đáp án:** CPU 10 giây là raw; mean/max 5 phút là aggregate; event admin là audit event.

### Bài 2 — Raw và rollup

Raw giữ 14 ngày nhưng downsampling job có thể gián đoạn 20 ngày. Có rủi ro gì?

**Đáp án:** Khi job chạy lại, dữ liệu raw cũ nhất đã hết hạn nên không thể backfill đầy đủ. Raw retention phải bao phủ thời gian outage, backfill, validation và margin.

### Bài 3 — InfluxDB 1.x

Một database cần raw 30 ngày và aggregate 400 ngày. Nên dùng một hay hai RP?

**Đáp án:** Hai RP trong cùng database nếu cần hai vòng đời khác nhau; chỉ định rõ RP khi ghi/query.

### Bài 4 — InfluxDB 2.x

Một bucket chứa raw và audit nhưng audit cần giữ lâu hơn raw. Cấu hình bucket retention đơn lẻ có đáp ứng được không?

**Đáp án:** Không. Bucket có một retention period; tách thành các bucket riêng hoặc chọn thiết kế lưu trữ khác.

### Bài 5 — InfluxDB 3 Core

Tạo database với retention 30 ngày, sau đó muốn đổi thành 90 ngày. Có thể update trực tiếp không?

**Đáp án:** Không trong Core. Retention chỉ đặt lúc tạo database; cần tạo database mới với 90 ngày và migrate dữ liệu.

### Bài 6 — InfluxDB 3 Enterprise

Database giữ 90 ngày, table metrics giữ 7 ngày, table audit giữ 1 năm. Retention nào áp dụng cho từng table?

**Đáp án:** Table metrics giữ 7 ngày; audit giữ 1 năm; các table không có override giữ 90 ngày.

### Bài 7 — Ý nghĩa của zero

0 trong InfluxDB 2 bucket retention và 0d trong InfluxDB 3 Core có cùng nghĩa không?

**Đáp án:** Không. Bucket retention 0 trong InfluxDB 2.x biểu thị vô hạn; 0d trong InfluxDB 3 Core đánh dấu dữ liệu hết hạn ngay ở query time. Dùng none để biểu thị vô hạn trong 3.x.

### Bài 8 — Shard group

Bucket 2.x retention 3 ngày, shard group duration 1 ngày. Vì sao một số dữ liệu có thể còn queryable tới khoảng 4 ngày tuổi?

**Đáp án:** Retention service xóa toàn bộ shard group khi toàn bộ time range của nó nằm ngoài retention. Dữ liệu có thể tồn tại tới retention period cộng shard-group duration, chờ lần kiểm tra tiếp theo.

### Bài 9 — DROP RETENTION POLICY

Chạy DROP RETENTION POLICY raw_30d ON telemetry có chỉ xóa policy metadata không?

**Đáp án:** Không. Lệnh xóa toàn bộ measurement và dữ liệu nằm trong RP đó. Đây là thao tác phá hủy.

### Bài 10 — Audit events

Audit events cần giữ 3 năm nhưng raw metrics chỉ cần 30 ngày. Có nên chỉ lưu audit dưới dạng count theo ngày không?

**Đáp án:** Không nếu cần truy vết từng hành động. Giữ từng event với actor, action, resource, result và timestamp; nếu cần tính bất biến, có bản sao ở kho lưu trữ phù hợp.

### Bài 11 — Mean của mean

Hai bucket có mean 10 với 100 mẫu và mean 20 với 10 mẫu. Mean chung có phải 15 không?

**Đáp án:** Không. Mean có trọng số là (10×100 + 20×10) / 110, xấp xỉ 10.91. Cần giữ sum/count để tổng hợp chính xác.

### Bài 12 — Retention hay DELETE?

Một số điểm sai cần xóa ngay trong 2.x nhưng bucket vẫn cần giữ 30 ngày. Nên đổi bucket retention hay dùng delete predicate?

**Đáp án:** Dùng /api/v2/delete với time range và predicate chính xác. Thay bucket retention sẽ ảnh hưởng toàn bộ dữ liệu trong bucket theo tuổi.

## 16. Ghi nhớ

- Chọn retention theo mục đích và thời gian cần truy cập, không theo một con số chung cho toàn hệ thống.
- Raw cần giữ đủ lâu cho incident investigation, late arrival, backfill và validation aggregate.
- Aggregate nên giữ lâu hơn raw nếu phục vụ dashboard, xu hướng và báo cáo dài hạn; giữ đủ sum/count/min/max cần thiết.
- Audit cần từng event và thời hạn được owner/compliance phê duyệt; retention trong InfluxDB không tự tạo tính bất biến.
- InfluxDB 1.x dùng RP trong database; InfluxDB 2.x dùng retention period của bucket.
- InfluxDB 3 Core dùng retention ở database và không cho thay đổi sau khi tạo; dùng database riêng nếu các loại dữ liệu cần hạn khác nhau.
- InfluxDB 3 Enterprise hỗ trợ table retention ghi đè database retention; table retention không thể cập nhật sau khi tạo.
- Trong 1.x/2.x, retention enforcement xóa shard group theo chu kỳ; dữ liệu có thể tồn tại lâu hơn duration danh nghĩa.
- Trong 3.x, point hết hạn bị lọc ở query time, còn xóa vật lý diễn ra bất đồng bộ.
- INF, 0, none và 0d có semantics khác nhau giữa các thế hệ. Xác minh đúng phiên bản trước khi cấu hình.
- Retention tự động khác DELETE có điều kiện và DROP resource. Kiểm tra phạm vi, backup, dependency và phê duyệt trước thao tác xóa.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Manage your database using InfluxQL: retention policy, ALTER/DROP RP, DELETE và DROP](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/)
2. [InfluxDB 1 OSS — Frequently asked questions: shard group duration và thời điểm retention xóa dữ liệu](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
3. [InfluxDB 1 OSS — Configuration: retention enforcement interval](https://docs.influxdata.com/influxdb/v1/administration/config/)
4. [InfluxDB OSS v2 — Data retention: bucket retention, shard groups và enforcement interval](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/)
5. [InfluxDB OSS v2 — Create a bucket: retention period và minimum one hour](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/)
6. [InfluxDB OSS v2 — Delete data: /api/v2/delete, start/stop và predicate](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/)
7. [InfluxDB 3 Core — Data retention: query-time expiry và retention period](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)
8. [InfluxDB 3 Core — Create a database: retention syntax và immutable retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
9. [InfluxDB 3 Core — Delete a table: soft delete và hard delete](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/)
10. [InfluxDB 3 Enterprise — Data retention: database/table override và physical deletion](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/)

*Tài liệu so sánh hành vi của InfluxDB OSS 1.x, OSS 2.x, 3 Core và 3 Enterprise. Các thời hạn trong ví dụ là giả định minh họa, không phải cấu hình mặc định hoặc tư vấn pháp lý. Kiểm tra phiên bản, edition, backup và chính sách lưu trữ của tổ chức trước khi triển khai. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
