# Phân biệt hoàn tất sao lưu với khôi phục sử dụng được

Một hệ thống báo cáo backup thành công không có nghĩa dịch vụ đã sẵn sàng khôi phục. Job có thể đã tạo file hoặc snapshot nhưng bản sao bị thiếu, không giải mã được, không nhất quán giữa các thành phần hoặc không thể phục hồi vì thiếu khóa, cấu hình, quyền truy cập hay hạ tầng phụ thuộc. Chỉ khi dữ liệu được khôi phục, kiểm tra và ứng dụng có thể sử dụng đúng theo yêu cầu nghiệp vụ, nhóm mới có bằng chứng rằng phương án backup thực sự hữu ích.

Trong đánh giá Operational Readiness, cần phân biệt ba kết quả: **backup operation completed** (tác vụ sao lưu hoàn tất), **backup artifact is recoverable** (bản sao có thể đọc và phục hồi) và **service recovery is usable** (dịch vụ sau khôi phục hoạt động đúng trong phạm vi đã xác định). Ba mức này cần bằng chứng riêng. Một trạng thái xanh trong công cụ backup chỉ chứng minh bước đầu tiên theo định nghĩa của công cụ.

## 1. Backup thành công và restore sử dụng được là hai điều kiện khác nhau

Backup là quá trình tạo và lưu một bản sao dữ liệu hoặc trạng thái hệ thống tại một thời điểm hay trong một khoảng thời gian. Restore là quá trình dùng bản sao đó để tái tạo dữ liệu, cấu hình hoặc thành phần dịch vụ về một recovery point đã chọn.

Một job backup có thể báo thành công nhưng restore vẫn thất bại vì:

- File hoặc snapshot chỉ được tạo một phần, metadata catalog không khớp hoặc chuỗi incremental bị thiếu.
- Bản sao bị hỏng, không thể đọc hết hoặc checksum không khớp.
- Khóa mã hóa, certificate, secret hoặc quyền truy cập cần thiết không còn sẵn có.
- Backup không nhất quán với transaction đang chạy, nên dữ liệu giữa các bảng hoặc dịch vụ lệch nhau.
- Phiên bản database, extension, schema hoặc công cụ restore không tương thích.
- Hạ tầng cần thiết để phục hồi không còn quota, image, package, DNS hoặc network route.
- Runbook thiếu bước, người thực hiện không có quyền hoặc thời gian thao tác vượt RTO.
- Dữ liệu đã restore nhưng ứng dụng không khởi động, không xác thực được hoặc không hoàn tất được giao dịch nghiệp vụ.

Do đó, không nên dùng tỷ lệ job backup thành công làm chỉ số duy nhất cho khả năng phục hồi. Cần đo thêm tỷ lệ restore thành công, thời gian restore, mức dữ liệu khôi phục được, tính nhất quán và khả năng phục vụ của ứng dụng sau restore.

### Ba lớp bằng chứng

| Lớp | Điều được xác nhận | Ví dụ bằng chứng |
|---|---|---|
| Backup completed | Tác vụ tạo bản sao đã hoàn tất theo hệ thống backup | Job status, thời điểm, phạm vi, dung lượng, catalog entry |
| Artifact recoverable | Bản sao đọc được, chuỗi backup đầy đủ và có thể giải mã | Checksum, catalog validation, test read, restore thử |
| Service usable | Dữ liệu và dịch vụ sau restore đáp ứng yêu cầu đã định | Integrity checks, smoke test, giao dịch nghiệp vụ, đo RTO/RPO |

## 2. Xác định mục tiêu khôi phục trước khi chọn cách backup

Backup strategy cần xuất phát từ tác động nghiệp vụ khi dữ liệu hoặc dịch vụ không còn sử dụng được. Hai mục tiêu quan trọng là RPO và RTO.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường biểu diễn bằng khoảng thời gian tính từ thời điểm sự cố về recovery point gần nhất có thể sử dụng.
- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động đã xác định sau sự cố.

Ví dụ, nếu owner nghiệp vụ đặt RPO 15 phút, nhóm cần chứng minh có thể khôi phục dữ liệu đến một điểm không cũ hơn giới hạn đó trong kịch bản được xét. Nếu RTO là 2 giờ, thời gian này cần bao gồm phát hiện và tuyên bố sự cố, lấy quyền truy cập, provision hạ tầng, restore, kiểm tra dữ liệu, khởi động ứng dụng và đưa traffic trở lại theo kế hoạch.

RPO/RTO không tự động được đáp ứng chỉ vì backup chạy mỗi 15 phút hoặc restore database mất 30 phút. Chu kỳ backup có thể khác với recovery point thực tế; restore database chỉ là một phần của toàn bộ quy trình phục hồi dịch vụ.

### Xác định mức dịch vụ sau khôi phục

“Khôi phục thành công” cần có định nghĩa rõ. Một dịch vụ có thể được khôi phục theo các mức:

- **Data available:** dữ liệu có thể đọc và kiểm tra.
- **Application started:** tiến trình ứng dụng khởi động và health check cơ bản đạt.
- **Core function usable:** giao dịch quan trọng có thể thực hiện đúng.
- **Normal service restored:** năng lực, độ trễ, tính sẵn sàng và chức năng trở về mục tiêu thông thường.

Nếu tổ chức cho phép khôi phục theo chế độ suy giảm, hãy ghi rõ chức năng nào được ưu tiên, chức năng nào tạm ngừng và tiêu chí nào cho phép quay lại hoạt động bình thường.

## 3. Phân biệt các loại bản sao và mục đích sử dụng

### Full backup

Full backup sao chép toàn bộ phạm vi dữ liệu được chọn tại một recovery point. Nó dễ hiểu và có thể đơn giản hóa restore, nhưng thường cần nhiều thời gian, dung lượng và băng thông hơn.

### Incremental backup

Incremental backup lưu thay đổi kể từ lần backup trước đó theo định nghĩa của công cụ. Restore có thể cần full backup nền cùng tất cả incremental cần thiết theo đúng thứ tự. Nếu một mắt xích trong chuỗi bị thiếu hoặc hỏng, recovery point phụ thuộc vào mắt xích đó có thể không sử dụng được.

### Differential backup

Differential backup lưu thay đổi kể từ full backup gần nhất. Restore thường cần full backup nền và differential tương ứng. Dung lượng differential có thể tăng theo thời gian cho đến full backup tiếp theo.

### Snapshot

Snapshot ghi lại trạng thái volume, filesystem, database hoặc tài nguyên tại một thời điểm theo cơ chế nền tảng. Snapshot có thể nhanh và thuận tiện cho khôi phục cục bộ, nhưng không mặc nhiên là bản sao độc lập. Nếu snapshot cùng nằm trong tài khoản, region hoặc hệ thống quản trị bị sự cố, nó có thể mất cùng tài nguyên gốc.

### Point-in-time recovery (PITR)

PITR kết hợp một bản backup nền với transaction log, write-ahead log hoặc change log để phục hồi đến một thời điểm cụ thể. Cần xác nhận log liên tục, retention đủ dài, thứ tự áp dụng đúng và thời điểm mục tiêu nằm trong khoảng có thể khôi phục.

### Replication không thay thế backup

Replication giúp duy trì bản sao gần với dữ liệu nguồn, thường để tăng availability hoặc giảm mất dữ liệu khi một thành phần lỗi. Tuy nhiên, xóa nhầm, ghi sai, mã hóa độc hại hoặc lỗi logic có thể được sao chép sang replica. Backup có retention và điểm khôi phục lịch sử độc lập giúp quay lại trạng thái trước khi lỗi xảy ra.

| Cơ chế | Mục đích chính | Giới hạn cần nhớ |
|---|---|---|
| Replication | Tiếp tục phục vụ hoặc đồng bộ dữ liệu | Có thể sao chép cả thao tác xóa/sai |
| Snapshot | Ghi lại trạng thái tài nguyên tại một thời điểm | Có thể phụ thuộc cùng nền tảng hoặc failure domain |
| Backup | Lưu bản sao có retention để phục hồi | Chỉ hữu ích nếu đọc, giải mã và restore được |
| Archive | Lưu giữ dài hạn, thường tối ưu chi phí | Thời gian truy xuất có thể dài, không phù hợp RTO ngắn |
| PITR | Khôi phục về thời điểm chi tiết trong retention log | Cần chuỗi log liên tục và quy trình replay đúng |

## 4. Đảm bảo tính nhất quán của bản backup

Một bản backup có thể đọc được nhưng chứa dữ liệu không nhất quán. Điều này thường xảy ra khi nhiều file, bảng, volume hoặc dịch vụ được sao lưu ở các thời điểm khác nhau trong lúc hệ thống vẫn ghi dữ liệu.

### Crash-consistent và application-consistent

- **Crash-consistent backup** tương tự trạng thái dữ liệu sau khi máy bị tắt đột ngột. Filesystem hoặc database có thể cần replay log và recovery khi khởi động. Nó không nhất thiết bảo đảm mọi ứng dụng đã flush dữ liệu hoặc mọi thành phần phân tán cùng ở một transaction boundary.
- **Application-consistent backup** phối hợp với ứng dụng hoặc database để tạo recovery point phù hợp, ví dụ flush buffer, quiesce ghi trong thời gian ngắn, dùng native backup API hoặc transaction log.

Tên gọi và bảo đảm cụ thể phụ thuộc công nghệ. Cần đọc đúng semantics của công cụ snapshot, database và storage đang dùng, sau đó xác minh bằng restore.

### Backup database đang hoạt động

Với database, ưu tiên cơ chế backup được hệ quản trị hỗ trợ. Xác định:

- Backup có bao gồm metadata, schema, index, sequence, extension và quyền cần thiết không.
- Transaction log/WAL có được lưu liên tục và khớp với full/incremental backup không.
- Backup có bảo đảm snapshot consistency hoặc application consistency không.
- Có thể khôi phục một database, một schema, một bảng hoặc một thời điểm cụ thể không.
- Phiên bản engine và định dạng backup có tương thích với môi trường restore không.
- Các transaction đang chạy hoặc giao dịch phân tán được xử lý như thế nào tại recovery point.

### Backup nhiều volume hoặc nhiều dịch vụ

Nếu một ứng dụng sử dụng database, object storage và message broker, khôi phục từng thành phần về các thời điểm không liên quan có thể tạo trạng thái chéo không hợp lệ. Ví dụ, database đã ghi đơn hàng nhưng message chứa sự kiện tương ứng chưa nằm trong recovery point của broker.

Nhóm cần xác định consistency boundary và cách hội tụ sau restore. Có thể cần tạm dừng producer, chụp snapshot theo trình tự, lưu checkpoint/offset, hoặc dùng reconciliation để tìm và tái tạo sự kiện bị thiếu. Không giả định nhiều snapshot độc lập tạo thành một bản sao nhất quán của toàn hệ thống.

## 5. Kiểm tra tính toàn vẹn của backup artifact

Trước khi thử restore, cần xác minh bản sao có thể được nhận diện và đọc đúng.

Các kiểm tra có thể gồm:

- Đối chiếu catalog với phạm vi nguồn: database, schema, volume, bucket, tenant và thời điểm.
- Kiểm tra kích thước, số lượng object, metadata và thời gian hoàn tất bất thường.
- Tính và so sánh checksum/hash theo khả năng của công cụ để phát hiện thay đổi ngoài dự kiến.
- Đọc thử hoặc kiểm tra định dạng archive, manifest và chuỗi incremental.
- Xác minh transaction log/WAL liên tục đến recovery point cần thiết.
- Xác nhận bản sao có thể giải mã bằng key còn khả dụng.
- Kiểm tra quyền đọc và khả năng truy cập từ môi trường khôi phục.
- Xác minh retention và lifecycle policy chưa xóa recovery point cần dùng.

Checksum giúp phát hiện nội dung bị thay đổi, nhưng không chứng minh dữ liệu đúng về nghiệp vụ. Một file backup có checksum hợp lệ vẫn có thể chứa dữ liệu đã sai trước thời điểm backup. Cần thêm kiểm tra invariant và giao dịch sau restore.

## 6. Bảo vệ backup khỏi cùng sự cố với hệ thống gốc

Backup cần được thiết kế để còn tồn tại khi môi trường chính bị mất, bị xâm phạm hoặc bị thao tác nhầm. Nếu người có quyền quản trị production cũng có thể xóa mọi backup, phương án phục hồi có thể thất bại đúng lúc cần nhất.

### Tách biệt failure domain

Xem xét lưu backup ở:

- Tài khoản, project hoặc subscription riêng với quyền quản trị tách biệt.
- Region hoặc vị trí địa lý khác khi yêu cầu DR cần bảo vệ trước sự cố diện rộng.
- Storage tier hoặc hệ thống backup độc lập với storage nguồn.
- Miền bảo mật riêng, hạn chế quyền xóa và sửa.

Việc tách biệt cần cân nhắc latency, chi phí, quy định vị trí dữ liệu và khả năng truy cập trong sự cố. Backup ở region khác nhưng phụ thuộc cùng một identity provider hoặc cùng quyền quản trị toàn cục vẫn có thể chịu rủi ro chung.

### Immutable và offline backup

Immutable backup sử dụng cơ chế retention lock hoặc write-once/read-many để ngăn thay đổi/xóa trong thời gian được bảo vệ. Offline hoặc air-gapped backup giảm khả năng bị truy cập từ mạng production. Cần kiểm tra chính sách thực tế: ai có quyền thay đổi retention, thời gian khóa, ngoại lệ quản trị và cách khôi phục khi credential quản trị bị mất.

Không nên chỉ ghi “backup immutable” trong tài liệu. Cần có bằng chứng cấu hình, audit và thử nghiệm rằng tài khoản thông thường hoặc workload bị xâm phạm không thể xóa bản sao đã khóa.

### Mã hóa và quản lý khóa

Backup có thể chứa toàn bộ dữ liệu nhạy cảm, nên cần mã hóa khi truyền và khi lưu. Đồng thời, khóa mã hóa phải có thể truy cập trong kịch bản khôi phục.

Kiểm tra:

- Key ID, key version, thuật toán và phạm vi dữ liệu được mã hóa.
- Quyền giải mã tách biệt với quyền xóa backup khi phù hợp.
- KMS/HSM hoặc key store có thể truy cập trong môi trường DR.
- Có bản sao hoặc quy trình khôi phục khóa theo policy mà không làm suy yếu bảo vệ.
- Rotation key không khiến bản backup cũ mất khả năng giải mã.
- Audit log ghi nhận việc truy cập và sử dụng khóa.

Mất khóa có thể khiến backup còn nguyên nhưng không thể sử dụng. Ngược lại, lưu khóa không được bảo vệ cạnh bản backup có thể làm giảm đáng kể khả năng chống xâm nhập.

## 7. Khôi phục cần cả dữ liệu, cấu hình và phụ thuộc

Ứng dụng hiếm khi chỉ cần database để hoạt động. Một quy trình restore có thể cần:

- Hạ tầng compute, network, load balancer, DNS và storage.
- Container image, binary, package, schema migration và phiên bản runtime.
- Cấu hình môi trường, feature flag, endpoint và service discovery.
- Secret, certificate, signing key, encryption key và identity/workload permission.
- Database, object storage, message broker, cache hoặc search index.
- Queue offset, event checkpoint, scheduler state và dữ liệu job.
- Logging, metrics, tracing, alerting và công cụ vận hành.
- Tài khoản, quota, license, registry và quyền quản trị khẩn cấp.

Không phải mọi thành phần đều cần backup theo cùng cách. Stateless compute có thể tái tạo từ image và Infrastructure as Code; cache có thể được làm nóng lại; search index có thể tái tạo từ nguồn dữ liệu; database giao dịch cần backup/PITR. Runbook cần chỉ rõ thành phần nào được restore, thành phần nào rebuild và thứ tự thực hiện.

### Thứ tự khôi phục

Một trình tự tham khảo:

1. Kích hoạt incident/DR process và xác nhận phạm vi, recovery point, RTO/RPO.
2. Thiết lập quyền truy cập an toàn, network và key management cần thiết.
3. Provision hạ tầng nền tảng và storage.
4. Khôi phục database và dữ liệu quan trọng theo đúng thứ tự phụ thuộc.
5. Khôi phục hoặc tái tạo broker, queue, offset và dữ liệu tích hợp.
6. Triển khai application version tương thích cùng cấu hình và secret reference.
7. Chạy kiểm tra integrity, invariant, reconciliation và smoke test.
8. Chuyển traffic từng bước, theo dõi SLI/SLO và queue lag.
9. Xử lý dữ liệu phát sinh trong thời gian gián đoạn, đồng bộ lại và xác nhận trạng thái cuối.

Thứ tự thực tế phải theo kiến trúc. Ví dụ, một hệ thống event-driven có thể cần khôi phục database trước broker, hoặc ngược lại theo cách bảo toàn offset và tránh replay sai. Phải ghi rõ điểm quyết định và điều kiện mở lại producer/consumer.

## 8. Kiểm thử restore trong môi trường cô lập

Restore test là cách trực tiếp để chứng minh bản backup có thể sử dụng. Nên khôi phục vào môi trường tách biệt để tránh ghi đè production, gửi dữ liệu nhạy cảm ra ngoài hoặc tạo side effect thật.

### Các bước của một restore test

1. Chọn recovery point đại diện, gồm bản gần nhất và một bản theo retention cần kiểm tra.
2. Ghi nhận nguồn backup, loại backup, catalog, key version và phạm vi dữ liệu.
3. Tạo môi trường restore có network, storage, quyền và tài nguyên tương ứng.
4. Lấy artifact và giải mã bằng quy trình được phép.
5. Restore theo runbook, ghi thời gian từng bước và mọi thao tác thủ công.
6. Chạy native integrity check, kiểm tra schema, index, sequence và log replay.
7. Kiểm tra invariant nghiệp vụ, quan hệ tham chiếu, số lượng bản ghi và control total.
8. Khởi động ứng dụng với cấu hình phù hợp; chạy smoke test và giao dịch đại diện.
9. Đo thời gian từ lúc bắt đầu phục hồi đến khi đạt tiêu chí usable.
10. Ghi phát hiện, giới hạn, hành động khắc phục và ngày cần thử lại.

### Vì sao cần môi trường cô lập?

Môi trường cô lập giúp tránh:

- Ghi đè dữ liệu production hoặc ghi nhầm vào database thật.
- Gửi email, SMS, webhook, thanh toán hoặc lệnh đến đối tác thật.
- Kết nối nhầm với queue production và phát lại message cũ.
- Mở quyền truy cập dữ liệu nhạy cảm cho người không có nhiệm vụ.
- Làm tăng tải hoặc chi phí ngoài dự kiến trên hệ thống đang phục vụ.

Khi restore dữ liệu production vào môi trường test, phải áp dụng chính sách bảo vệ dữ liệu, masking/tokenization hoặc giới hạn truy cập phù hợp. Không giả định dữ liệu đã sao lưu có thể được sử dụng tự do ở bất kỳ môi trường nào.

## 9. Xác minh dữ liệu sau restore

Restore command thành công mới chỉ chứng minh công cụ đã hoàn tất thao tác theo tiêu chí của nó. Cần kiểm tra nhiều lớp.

### Kiểm tra kỹ thuật

- Database engine khởi động, recovery log hoàn tất và không có lỗi corruption.
- Schema, index, constraint, sequence và extension cần thiết tồn tại.
- Object/file có thể đọc, metadata đúng và checksum phù hợp.
- Replication hoặc log replay kết thúc ở recovery point dự kiến.
- Quyền truy cập, owner, role và permission được khôi phục đúng.
- Ứng dụng có thể kết nối đến database, storage, broker và secret manager.

### Kiểm tra invariant nghiệp vụ

- Tổng số đơn, giao dịch hoặc bản ghi nằm trong phạm vi dự kiến.
- Khóa duy nhất không bị trùng và foreign key không có bản ghi mồ côi ngoài dự kiến.
- Tổng tiền, số dư hoặc control total khớp với nguồn kiểm tra độc lập.
- Trạng thái giao dịch hợp lệ; không có đơn thanh toán hai lần hoặc trạng thái chuyển sai.
- Event/queue không bị mất, xử lý trùng hoặc replay ngoài ý muốn.
- Timestamp và freshness nằm trong giới hạn recovery point đã chọn.

### Kiểm tra chức năng ứng dụng

Chạy các luồng đại diện theo mức độ quan trọng: đọc dữ liệu, tạo giao dịch test, cập nhật trạng thái, phát/nhận event trong sandbox và truy vấn báo cáo. Kiểm tra cả quyền truy cập và audit. Không dùng thao tác test gây side effect lên nhà cung cấp hoặc người dùng thật.

### Kiểm tra năng lực và SLI

Sau restore, dữ liệu có thể đúng nhưng hệ thống vẫn chậm do index chưa được rebuild, cache lạnh, replica chưa đồng bộ hoặc capacity thấp. Đo latency, error rate, throughput, saturation, queue lag và các SLI cốt lõi. Nếu chỉ phục hồi được chế độ suy giảm, ghi rõ giới hạn và kế hoạch đưa dịch vụ về bình thường.

## 10. Đo RTO và RPO trong restore test

### Đo RTO thực tế

Ghi timestamp cho các mốc:

- T0: sự cố được phát hiện hoặc DR được tuyên bố theo định nghĩa.
- T1: người có thẩm quyền quyết định recovery point và phương án.
- T2: quyền truy cập, network, key và môi trường sẵn sàng.
- T3: bắt đầu restore dữ liệu.
- T4: dữ liệu được khôi phục và kiểm tra kỹ thuật đạt.
- T5: ứng dụng khởi động, kiểm tra nghiệp vụ đạt.
- T6: traffic được mở và dịch vụ đạt tiêu chí usable.

RTO thực tế cần được tính theo điểm bắt đầu và điểm kết thúc đã thống nhất. Nếu mục tiêu là thời gian khôi phục dịch vụ từ lúc tuyên bố DR đến khi giao dịch cốt lõi sử dụng được, không dừng đồng hồ tại T4 khi database vừa restore xong.

### Đo RPO thực tế

Ghi thời điểm dữ liệu gần nhất có thể khôi phục và so sánh với thời điểm sự cố theo quy tắc đã định. Với PITR, xác nhận recovery point bằng transaction/log position hoặc timestamp đáng tin cậy. Với dữ liệu phân tán, cần đo riêng từng nguồn rồi xác định mức nhất quán đầu cuối; recovery point mới nhất của database không đảm bảo message broker hoặc object store có trạng thái tương ứng.

RPO thực tế cần kiểm tra bằng dữ liệu và giao dịch cụ thể, không chỉ bằng lịch chạy backup. Nếu bản backup hoàn tất lúc 10:00 nhưng transaction log chỉ được lưu đến 09:48, recovery point thực tế có thể cũ hơn thời điểm hoàn tất job.

### Ví dụ timeline

Giả sử dịch vụ có RTO 120 phút và RPO 15 phút. Trong restore drill:

| Mốc | Thời điểm minh họa | Nội dung |
|---|---|---|
| Sự cố/tuyên bố DR | 10:00 | Bắt đầu tính RTO theo định nghĩa |
| Hạ tầng và quyền sẵn sàng | 10:18 | Network, key và môi trường restore khả dụng |
| Restore dữ liệu xong | 10:58 | Database phục hồi và log replay hoàn tất |
| Kiểm tra dữ liệu đạt | 11:12 | Invariant và control total được xác minh |
| Ứng dụng usable | 11:35 | Smoke test và giao dịch cốt lõi thành công |

RTO thực tế là 95 phút, nằm trong mục tiêu 120 phút. Nếu dữ liệu khôi phục gần nhất có thể xác minh là 09:52, RPO thực tế tại thời điểm sự cố 10:00 là 8 phút, nằm trong mục tiêu 15 phút. Đây là ví dụ; cần dùng timestamp và định nghĩa thực tế của tổ chức.

## 11. Khôi phục một phần, PITR và lựa chọn recovery point

Không phải lúc nào cũng cần khôi phục toàn bộ hệ thống. Có thể cần khôi phục một database, schema, bảng, bucket, file hoặc một khoảng thời gian dữ liệu. Tuy nhiên, khôi phục một phần có thể tạo trạng thái tham chiếu không nhất quán.

Trước khi chọn partial restore, xác định:

- Thành phần được khôi phục có phụ thuộc vào dữ liệu ở thành phần khác không?
- Có thể giữ nguyên ID, khóa ngoại, sequence và quan hệ không?
- Dữ liệu sau recovery point có cần replay hoặc merge không?
- Có nguy cơ ghi đè dữ liệu mới hơn hoặc xóa cập nhật hợp lệ không?
- Ai xác nhận nguồn chuẩn khi hai phiên bản khác nhau?
- Có thể kiểm tra bằng đối soát trước khi mở lại traffic không?

Với PITR, cần chọn recovery point trước thao tác gây hỏng nhưng sau các giao dịch hợp lệ cuối cùng có thể giữ lại. Nếu không biết thời điểm lỗi bắt đầu, có thể phải khôi phục vào môi trường tạm, kiểm tra nhiều recovery point rồi mới quyết định. Không thực hiện restore đè lên production khi chưa xác nhận phạm vi và phương án bảo toàn dữ liệu phát sinh sau điểm đó.

## 12. Quản lý quyền truy cập và secret trong quá trình phục hồi

Restore thường cần quyền rộng hơn vận hành thường ngày. Cần chuẩn bị trước:

- Danh sách vai trò được phép tuyên bố và thực hiện recovery.
- Quy trình break-glass có thời hạn, phê duyệt, audit và review sau sử dụng.
- Quyền truy cập backup storage, KMS/HSM, secret manager và artifact registry.
- Tài khoản dịch vụ có thể hoạt động nếu identity provider chính bị ảnh hưởng.
- Cách cấp lại certificate, token và credential mà không đưa secret vào log hoặc tài liệu.
- Phân tách quyền đọc backup, giải mã, restore và xóa dữ liệu.

Không lưu password, private key hoặc token khẩn cấp trong runbook dạng văn bản. Runbook nên chỉ dẫn nơi lấy secret và quy trình cấp quyền an toàn. Các quyền đặc biệt cần được thử trong diễn tập; quyền tồn tại trên giấy nhưng không thể sử dụng khi DR xảy ra sẽ không giúp đạt RTO.

## 13. Lập lịch và phạm vi restore test

Tần suất kiểm thử cần theo mức độ quan trọng, tốc độ thay đổi, retention, công nghệ và yêu cầu tuân thủ. Không có một lịch duy nhất phù hợp cho mọi hệ thống.

Có thể tổ chức theo nhiều cấp:

- **Artifact validation:** kiểm tra catalog, checksum, encryption và khả năng đọc định kỳ.
- **Component restore:** khôi phục một database, volume hoặc object store vào môi trường cô lập.
- **Application recovery:** khôi phục dữ liệu và chạy ứng dụng cùng các smoke test.
- **End-to-end DR exercise:** thực hiện toàn bộ quy trình, bao gồm quyền truy cập, network, DNS, secret, traffic routing và thông báo.
- **Scenario exercise:** thử mất vùng, mất tài khoản, hỏng dữ liệu, xóa nhầm, ransomware hoặc mất key theo phạm vi được phê duyệt.

Restore test cần được lặp lại sau thay đổi lớn như nâng cấp database, thay đổi encryption key, chuyển storage, thay đổi IAM, đổi công cụ backup hoặc sửa runbook. Bản sao cũ có thể vẫn restore được trong môi trường cũ nhưng không còn tương thích với nền tảng mới.

## 14. Ghi nhận kết quả và xử lý phát hiện

Mỗi lần restore test nên có hồ sơ:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID và ngày | Mã lần diễn tập, thời gian bắt đầu/kết thúc |
| Phạm vi | Dịch vụ, database, bucket, volume, region và môi trường |
| Recovery point | Backup ID, snapshot/log position, timestamp và loại backup |
| Phiên bản | Database engine, application, schema, restore tool và config |
| Kết quả artifact | Catalog, checksum, giải mã, log continuity và lỗi đọc |
| Kết quả restore | Thời gian từng bước, thao tác thủ công, lỗi và retry |
| Kiểm tra dữ liệu | Invariant, control total, referential integrity và reconciliation |
| Kiểm tra ứng dụng | Smoke test, giao dịch đại diện, quyền và SLI |
| RTO/RPO | Mục tiêu, kết quả đo, cách tính và khoảng sai số |
| Findings | Tác động, mức độ, owner, thời hạn và hành động khắc phục |
| Xác nhận | Người thực hiện, người review và người chấp nhận rủi ro nếu có |

Nếu restore thất bại, ghi lại bước hỏng và điều kiện để tái hiện. Không chỉ ghi “test failed”. Ví dụ, lỗi giải mã do KMS permission khác với lỗi catalog; thiếu WAL khác với lỗi ứng dụng không tương thích. Mỗi loại cần owner và hành động khác nhau.

Các phát hiện phổ biến:

- Backup không đủ phạm vi hoặc retention ngắn hơn yêu cầu.
- Không có transaction log liên tục để đạt RPO.
- Key version cũ không còn khả dụng.
- Restore cần quota hoặc image không có sẵn trong region dự phòng.
- Dữ liệu khôi phục có orphan hoặc control total lệch.
- Ứng dụng không tương thích với schema đã restore.
- Thời gian kiểm tra và mở traffic làm tổng RTO vượt mục tiêu.
- Người trực thiếu quyền hoặc runbook phụ thuộc vào một cá nhân.

Mỗi finding cần có owner, thời hạn, mức độ và bằng chứng đóng. Nếu chưa khắc phục trước go-live, chuyển thành rủi ro cần quyết định theo chính sách; không coi việc backup job vẫn xanh là lý do để bỏ qua lỗi restore.

## 15. Ví dụ: backup database thành công nhưng dịch vụ chưa usable

Một Order Service có database PostgreSQL, object storage lưu hóa đơn và broker phát event đơn hàng. Công cụ báo full backup database hoàn tất lúc 02:00, snapshot object storage cũng hoàn tất và dashboard không có cảnh báo.

Trong restore drill, nhóm phát hiện:

1. Database được restore thành công nhưng WAL archive bị thiếu một đoạn, nên không thể phục hồi đến recovery point gần nhất mong muốn.
2. Object storage được khôi phục từ snapshot trước đó, thiếu một số hóa đơn đã được ghi sau thời điểm snapshot.
3. Ứng dụng khởi động nhưng không đọc được secret do workload identity ở môi trường restore chưa được cấp quyền.
4. Sau khi cấp quyền, API đọc đơn hàng hoạt động nhưng đối soát phát hiện một số event đã được broker nhận sau recovery point database.

Nhóm không kết luận restore thành công chỉ vì database đã mở được. Họ điều chỉnh quy trình archive WAL, xác định consistency point giữa database và object storage, bổ sung quyền restore đã được kiểm soát và tạo bước reconciliation giữa đơn hàng, hóa đơn và event. Sau khi sửa, nhóm chạy lại toàn bộ kịch bản và đo RTO/RPO đến khi giao dịch cốt lõi sử dụng được.

Ví dụ cho thấy backup thành công ở từng thành phần riêng lẻ không bảo đảm một recovery point nhất quán cho toàn dịch vụ.

## 16. Sử dụng kết quả trong Operational Readiness Review

Trong ORR, nhóm cần chứng minh cả khả năng tạo bản sao lẫn khả năng sử dụng bản sao để phục hồi dịch vụ.

Các câu hỏi review:

- Phạm vi dữ liệu và hệ thống cần bảo vệ đã được xác định theo mức độ quan trọng chưa?
- RPO/RTO được owner nghiệp vụ chấp thuận và có định nghĩa điểm bắt đầu/kết thúc rõ chưa?
- Backup bao gồm database, object, file, cấu hình, metadata và phụ thuộc cần thiết chưa?
- Bản backup có consistency phù hợp; log/PITR có liên tục và retention đủ không?
- Artifact có checksum/catalog validation và giải mã được bằng key có thể truy cập không?
- Backup có được tách biệt khỏi failure domain và quyền quản trị của hệ thống gốc không?
- Restore test gần nhất có bao gồm dữ liệu, ứng dụng, quyền, secret, network và kiểm tra nghiệp vụ không?
- RTO/RPO thực tế có đạt mục tiêu trong kịch bản đã thử không?
- Có kiểm tra invariant, referential integrity, control total và reconciliation sau restore không?
- Runbook, người thực hiện, quyền khẩn cấp và kênh escalation đã được thử chưa?
- Các phát hiện restore chưa đạt có owner, thời hạn và quyết định rủi ro phù hợp không?

Bằng chứng có thể gồm backup policy, inventory, job report, catalog, checksum, encryption/key metadata, immutable retention setting, PITR/WAL status, restore drill report, data validation, application smoke test, RTO/RPO measurement, runbook và action register. Bằng chứng phải ghi rõ recovery point, môi trường, phiên bản và phạm vi được kiểm tra.

Một dịch vụ chưa nên được coi là sẵn sàng nếu chỉ có log backup thành công mà chưa từng restore được dữ liệu quan trọng, chưa xác minh key hoặc không có bằng chứng ứng dụng sử dụng được sau khôi phục. Mức blocker và ngoại lệ phải theo criticality, nghĩa vụ dữ liệu và chính sách rủi ro của tổ chức.

## 17. Những sai lầm thường gặp

- **Job xanh nghĩa là backup tốt:** job chỉ xác nhận các bước theo định nghĩa công cụ; artifact và dịch vụ vẫn có thể không khôi phục được.
- **Snapshot là bản backup độc lập:** snapshot có thể cùng failure domain hoặc cùng quyền quản trị với dữ liệu nguồn.
- **Replication thay thế backup:** thao tác xóa hoặc ghi sai có thể lan sang replica.
- **Restore database là đủ:** ứng dụng còn cần object, broker, secret, key, cấu hình và hạ tầng.
- **Checksum đúng nghĩa là dữ liệu đúng:** checksum chỉ kiểm tra tính toàn vẹn byte theo cách tính, không xác minh invariant nghiệp vụ.
- **Backup mới nhất luôn là recovery point tốt nhất:** có thể chứa dữ liệu đã hỏng hoặc sai; cần chọn điểm trước khi lỗi xảy ra.
- **RTO là thời gian chạy lệnh restore:** RTO có thể bao gồm quyết định, quyền, provision, kiểm tra và mở traffic.
- **RPO bằng chu kỳ backup:** log archive, snapshot consistency và khoảng trống dữ liệu có thể làm recovery point cũ hơn.
- **Restore test một lần là đủ:** thay đổi engine, key, quyền, schema hoặc nền tảng có thể làm quy trình cũ mất hiệu lực.
- **Restore thử trực tiếp lên production:** có thể ghi đè dữ liệu hợp lệ hoặc tạo side effect không mong muốn.
- **Không cần test quyền khẩn cấp:** thiếu KMS, IAM hoặc secret access có thể làm toàn bộ restore dừng lại.
- **Không cần kiểm tra sau khi ứng dụng khởi động:** health check cơ bản không chứng minh giao dịch và dữ liệu đúng.

## 18. Checklist phân biệt backup hoàn tất và restore sử dụng được

1. Phạm vi backup có bao gồm toàn bộ dữ liệu và metadata cần cho recovery không?
2. Loại backup, recovery point, retention và chuỗi incremental/log có rõ ràng không?
3. Bản sao có consistency phù hợp với database và các thành phần liên quan không?
4. Catalog, checksum, khả năng đọc và giải mã đã được xác minh chưa?
5. Backup có tách biệt failure domain, tài khoản và quyền xóa phù hợp không?
6. Key, secret, certificate, image, package, network và quota cần cho restore có sẵn không?
7. Có restore test vào môi trường cô lập và ghi thời gian từng bước không?
8. Dữ liệu sau restore đã qua integrity check, invariant, control total và reconciliation chưa?
9. Ứng dụng đã khởi động, kết nối phụ thuộc và hoàn tất giao dịch đại diện chưa?
10. RTO/RPO thực tế đã được đo theo điểm bắt đầu/kết thúc và recovery point cụ thể chưa?
11. Người trực có quyền, runbook và kênh escalation đã được thử chưa?
12. Findings có owner, thời hạn, bằng chứng đóng và người chấp nhận rủi ro phù hợp chưa?

Phân biệt hoàn tất sao lưu với khôi phục sử dụng được giúp nhóm tránh cảm giác an toàn giả từ trạng thái job xanh. Khi artifact được kiểm tra, restore được diễn tập, dữ liệu được xác minh và ứng dụng hoàn thành giao dịch trong RTO/RPO, ORR mới có bằng chứng thực tế để đánh giá khả năng phục hồi của dịch vụ production.
