# Cảnh báo lỗi sao lưu và lần khôi phục kiểm thử không đạt

Backup chỉ có giá trị khi tổ chức có thể khôi phục được dữ liệu cần thiết trong thời gian cho phép. Một job báo thành công chưa chứng minh bản backup đầy đủ, không bị hỏng, có đủ log để phục hồi đến thời điểm mong muốn hoặc ứng dụng có thể sử dụng dữ liệu sau restore. Tương tự, một lần restore test thất bại có thể là dấu hiệu nghiêm trọng dù các job backup gần đây đều xanh.

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo backup và restore cần phản ánh khả năng phục hồi của dịch vụ, phạm vi dữ liệu được bảo vệ, RPO/RTO và tác động nếu phải khôi phục thật. Bài này hướng dẫn theo dõi kết quả và độ mới của backup, tính toàn vẹn và tính nhất quán dữ liệu, retention/immutability, kiểm thử restore, thiết kế alert có thể hành động và xây runbook để xử lý khi bản sao lưu hoặc lần khôi phục không đạt.

## 1. Phân biệt backup thành công và khả năng phục hồi

Một quy trình backup có nhiều bước: chọn dữ liệu, tạo snapshot hoặc dump, ghi dữ liệu ra kho lưu trữ, xác nhận hoàn tất, kiểm tra tính toàn vẹn, duy trì chuỗi backup và giữ metadata cần thiết để khôi phục. Chỉ một bước báo thành công chưa đủ để khẳng định toàn bộ quy trình đáng tin cậy.

Cần phân biệt ít nhất bốn trạng thái:

| Trạng thái | Điều đã được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| Job completed | Công cụ backup đã kết thúc theo trạng thái báo cáo | Dữ liệu có đầy đủ và có thể đọc không |
| Backup artifact verified | Artifact tồn tại, kích thước hợp lý và checksum/manifest hợp lệ | Có thể giải mã và restore vào môi trường đích không |
| Restore test passed | Quy trình restore đã chạy trong môi trường kiểm thử | Ứng dụng và dữ liệu có đáp ứng yêu cầu nghiệp vụ đầy đủ không, nếu chưa có kiểm tra ứng dụng |
| Recovery validated | Dữ liệu, ứng dụng và các tiêu chí phục hồi được kiểm tra đạt | Khả năng phục hồi trong mọi sự cố tương lai vẫn cần được kiểm tra định kỳ |

Một job backup có thể trả mã thoát thành công nhưng chỉ sao lưu một phần dữ liệu do cấu hình include/exclude sai. Artifact có thể tồn tại nhưng thiếu encryption key, catalog hoặc transaction log cần thiết. Restore có thể hoàn tất nhưng dữ liệu bị thiếu, sai quan hệ hoặc không nhất quán giữa database và object storage.

Do đó, alerting cần quan sát cả quá trình tạo backup và bằng chứng phục hồi. Không nên coi biểu tượng success của một job là bằng chứng duy nhất cho khả năng khôi phục.

## 2. Xác định RPO và RTO cho từng dịch vụ

RPO và RTO là cơ sở để xác định backup có đang đáp ứng nhu cầu phục hồi hay không.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian giữa thời điểm sự cố và điểm dữ liệu gần nhất có thể phục hồi.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về trạng thái có thể vận hành sau sự cố.

Ví dụ, một dịch vụ có RPO 15 phút cần có điểm phục hồi đủ mới để lượng dữ liệu mất tối đa không vượt khoảng 15 phút. Nếu lần backup hoặc log shipping thành công gần nhất đã cách hiện tại 45 phút, chính sách RPO đang bị vi phạm hoặc có nguy cơ vi phạm.

Một dịch vụ có RTO 2 giờ cần chứng minh quy trình restore, cấp phát hạ tầng, giải mã, replay log và kiểm tra ứng dụng có thể hoàn thành trong khoảng thời gian đó. Một backup hoàn tất trong 10 phút không chứng minh RTO 2 giờ nếu restore thực tế mất 5 giờ.

| Thuộc tính | Câu hỏi vận hành | Bằng chứng cần có |
|---|---|---|
| RPO | Có thể mất tối đa bao nhiêu dữ liệu? | Timestamp của recovery point gần nhất, backup/log chain |
| RTO | Cần bao lâu để dịch vụ hoạt động lại? | Thời gian restore, validation và đưa dịch vụ vào phục vụ |
| Retention | Cần giữ các điểm phục hồi trong bao lâu? | Policy và trạng thái lifecycle của artifact |
| Coverage | Những dataset, database, volume hoặc account nào phải được bảo vệ? | Inventory và đối chiếu phạm vi backup |
| Restore confidence | Có bằng chứng gần đây rằng quy trình hoạt động không? | Restore drill, checksum và application validation |

RPO/RTO cần được xác định theo dịch vụ hoặc nhóm dữ liệu. Không dùng một ngưỡng backup age giống nhau cho tất cả workload. Dịch vụ thanh toán, dữ liệu giao dịch và dữ liệu phân tích có thể có yêu cầu phục hồi rất khác nhau.

## 3. Theo dõi lịch chạy và độ mới của backup

Một trong những tín hiệu dễ hành động nhất là thời điểm backup thành công gần nhất. Job có thể thất bại, không được schedule, bị kẹt, bị bỏ qua hoặc hoàn tất nhưng quá muộn so với RPO.

Các thuộc tính nên theo dõi:

- Thời điểm dự kiến chạy và thời điểm thực sự bắt đầu.
- Thời điểm kết thúc và trạng thái cuối cùng.
- Thời điểm backup thành công gần nhất theo dataset/policy.
- Số lần retry và nguyên nhân thất bại.
- Thời lượng job so với baseline.
- Dung lượng đọc, ghi và kích thước artifact.
- Dataset, database, volume hoặc tenant được bao phủ.
- Backup chain hoặc recovery point liên quan.

Độ mới của backup có thể tính bằng thời gian hiện tại trừ timestamp của lần backup thành công gần nhất. Nếu kết quả tiến gần RPO, cảnh báo nên tăng mức theo chính sách; nếu vượt RPO, cần thông báo có mức độ phù hợp với criticality.

Ví dụ metric chuẩn hóa do pipeline backup xuất ra:

~~~text
backup_last_success_timestamp_seconds{service="orders",policy="daily-db"}
backup_job_success{service="orders",policy="daily-db"}
backup_job_duration_seconds{service="orders",policy="daily-db"}
backup_artifact_bytes{service="orders",policy="daily-db"}
~~~

Đây là tên metric minh họa, không phải tên mặc định của mọi công cụ backup. Cần chuẩn hóa metric từ hệ thống thực tế và xác nhận semantics, timestamp, label cùng đơn vị.

Ví dụ cảnh báo backup đã quá cũ:

~~~promql
time() - backup_last_success_timestamp_seconds{
  service="orders",
  policy="daily-db"
} > 900
~~~

Ngưỡng 900 giây chỉ là ví dụ cho một policy có RPO ngắn. Thực tế phải tính theo lịch chạy, thời gian hoàn thành, replication/log shipping và khoảng đệm trước khi vi phạm RPO. Không nên chờ đến khi RPO đã vượt mới bắt đầu gửi cảnh báo nếu đội cần thời gian khắc phục.

Cần có alert riêng khi metric timestamp không xuất hiện. Một chuỗi metric biến mất không đồng nghĩa backup vừa thành công hoặc age bằng 0.

~~~promql
absent(
  backup_last_success_timestamp_seconds{
    service="orders",
    policy="daily-db"
  }
)
~~~

Alert missing telemetry cần phân biệt với alert job failure. Nếu pipeline monitoring ngừng xuất metric, đội vẫn cần biết không thể xác nhận trạng thái backup.

## 4. Cảnh báo job backup thất bại và retry

Backup có thể thất bại do credential hết hạn, quota, storage full, network timeout, database lock, snapshot error, permission thay đổi hoặc lỗi phần mềm. Một retry thành công có thể tự khôi phục mà không cần page, nhưng chuỗi retry kéo dài hoặc job không hoàn tất trước RPO có thể gây rủi ro.

Nên phân biệt:

| Tình huống | Hành động gợi ý |
|---|---|
| Một attempt thất bại, retry tự động thành công và backup hoàn tất đúng hạn | Ghi nhận event hoặc ticket theo dõi nếu lặp lại |
| Job thất bại sau mọi retry | Ticket ưu tiên hoặc page theo criticality và RPO |
| Job chưa chạy khi quá lịch cho phép | Cảnh báo missed schedule |
| Job vẫn chạy nhưng duration tăng mạnh | Ticket điều tra; page nếu có nguy cơ vượt RPO |
| Job báo thành công nhưng artifact không xuất hiện | Cảnh báo integrity/verification |
| Backup chain bị đứt hoặc thiếu log segment | Cảnh báo nghiêm trọng vì recovery point có thể không dùng được |

Ví dụ rule cho job failure:

~~~yaml
groups:
  - name: backup-alerts
    rules:
      - alert: BackupJobFailed
        expr: backup_job_success{environment="production"} == 0
        for: 5m
        labels:
          severity: ticket
          team: data-platform
        annotations:
          summary: "Job backup production thất bại"
          description: "Kiểm tra attempt, retry, storage và log của backup policy."
          runbook_url: "https://runbooks.example/backup/job-failure"
~~~

Metric backup_job_success là metric chuẩn hóa minh họa. Nếu hệ thống chỉ phát metric khi job kết thúc, cần thiết kế cơ chế stale/missing để phân biệt job chưa chạy, job đang chạy và exporter mất dữ liệu. Không dùng giá trị 0 cho mọi trạng thái nếu không thể phân biệt nguyên nhân.

Với backup quan trọng có RPO ngắn, job thất bại sau retry hoặc nguy cơ vượt RPO có thể cần page. Với bản backup thứ cấp có thể trì hoãn, ticket có owner và thời hạn là phù hợp hơn.

## 5. Kiểm tra phạm vi dữ liệu được bảo vệ

Backup thành công vẫn có thể không đáp ứng nhu cầu nếu bỏ sót dataset, schema, volume, account hoặc vùng dữ liệu. Cần đối chiếu inventory dữ liệu bắt buộc với manifest của backup.

Các câu hỏi cần kiểm tra:

- Tất cả database, schema, bucket, volume và file store quan trọng có nằm trong policy không?
- Dataset mới được tạo có tự động thêm vào backup inventory không?
- Có tài nguyên bị exclude ngoài ý muốn không?
- Backup có bao gồm cấu hình, metadata, permission và encryption key reference cần để restore không?
- Các dependency cần thiết để khởi động ứng dụng có được bảo vệ hoặc tái tạo được không?
- Có dữ liệu nằm ở nhiều hệ thống cần được chụp tại một điểm nhất quán không?

Nên duy trì một danh mục coverage được đối chiếu định kỳ. Alert khi tài nguyên thuộc scope bắt buộc không có backup trong cửa sổ quy định hoặc khi inventory và backup manifest lệch nhau.

Không nên gắn từng resource ID có vòng đời ngắn vào alert labels nếu tạo cardinality cao. Có thể tổng hợp theo service, policy, environment và loại dữ liệu; chi tiết resource bị thiếu được đặt trong annotation, dashboard hoặc báo cáo inventory.

## 6. Kiểm tra tính toàn vẹn bằng checksum và manifest

Một artifact có thể tồn tại nhưng bị hỏng trong quá trình tạo, truyền hoặc lưu trữ. Checksum và manifest giúp phát hiện sai lệch ở mức byte và metadata.

Một quy trình verification có thể gồm:

1. Tạo checksum khi artifact được ghi hoàn tất.
2. Lưu checksum cùng manifest hoặc metadata có bảo vệ.
3. Đọc lại artifact từ kho lưu trữ và tính checksum độc lập.
4. So sánh với giá trị đã ghi nhận.
5. Kiểm tra kích thước, số phần, định dạng và trạng thái upload.
6. Kiểm tra manifest có tham chiếu đầy đủ các thành phần cần restore.
7. Định kỳ thử giải mã và đọc dữ liệu trong môi trường kiểm thử.

Checksum khớp chứng minh byte đọc lại trùng với byte đã được checksum ban đầu; nó không chứng minh dữ liệu logic đúng hoặc backup có đầy đủ mọi bảng/collection. Cần kết hợp kiểm tra ở mức database và ứng dụng.

Với backup phân mảnh hoặc incremental, manifest cần xác định các phần phụ thuộc và thứ tự áp dụng. Một full backup có thể đọc được nhưng không đủ để phục hồi đến điểm mong muốn nếu incremental hoặc transaction log cần thiết bị thiếu.

Các tín hiệu có thể chuẩn hóa:

~~~text
backup_verification_success{service="orders",policy="daily-db"}
backup_checksum_mismatch_total{service="orders",policy="daily-db"}
backup_manifest_complete{service="orders",policy="daily-db"}
backup_artifact_bytes{service="orders",policy="daily-db"}
~~~

Cảnh báo checksum mismatch hoặc manifest thiếu cần có mức nghiêm trọng cao vì bản backup có thể không đáng tin cậy. Tránh đưa checksum đầy đủ, tên file nhạy cảm hoặc đường dẫn chứa thông tin bí mật vào notification; cung cấp liên kết đến hệ thống lưu trữ có kiểm soát quyền.

## 7. Bảo đảm tính nhất quán của dữ liệu

Một bản sao lưu có thể chứa các phần dữ liệu được ghi ở những thời điểm khác nhau. Nếu ứng dụng đang ghi trong lúc backup, các bảng hoặc file liên quan có thể không phản ánh cùng một trạng thái logic.

Các kỹ thuật nhất quán tùy workload:

- Database snapshot hoặc cơ chế backup native có hỗ trợ consistency.
- Quiesce/freeze ứng dụng trong khoảng thời gian cần thiết khi phù hợp.
- Transaction log hoặc write-ahead log để point-in-time recovery.
- Snapshot phối hợp nhiều volume nếu dữ liệu được phân tán trên nhiều volume.
- Backup metadata/configuration cùng với data cần thiết.
- Application-level consistency check sau restore.

Cần phân biệt crash-consistent và application-consistent. Crash-consistent thường tương đương trạng thái có thể có sau một lần mất điện đột ngột; database có thể cần recovery log khi khởi động. Application-consistent có sự phối hợp để dữ liệu phản ánh một điểm nhất quán mà ứng dụng có thể sử dụng.

Với hệ thống phân tán, snapshot từng thành phần riêng lẻ có thể tạo ra trạng thái không đồng bộ. Runbook cần mô tả thứ tự phục hồi, cách replay log, đồng bộ các service và xác minh quan hệ dữ liệu sau restore.

## 8. Theo dõi backup chain và point-in-time recovery

Một số hệ thống dùng full backup kết hợp incremental/differential hoặc transaction log để phục hồi đến thời điểm cụ thể. Khả năng khôi phục phụ thuộc vào toàn bộ chuỗi, không chỉ file backup mới nhất.

Cần kiểm tra:

- Full backup nền tảng còn tồn tại và có thể đọc.
- Các incremental/differential cần thiết không bị thiếu hoặc hết hạn trước thời điểm phụ thuộc.
- Transaction log/WAL được thu thập liên tục và có thứ tự.
- Log sequence hoặc checkpoint không có khoảng trống.
- Catalog ánh xạ đúng các phần backup và thời điểm phục hồi.
- Encryption key và metadata cần thiết vẫn có thể truy cập.
- Retention không xóa thành phần vẫn đang được một recovery point phụ thuộc.

Ví dụ, một full backup thành công hôm qua không đủ để phục hồi đến 10 phút trước nếu hệ thống yêu cầu transaction log liên tục nhưng log shipping đã ngừng từ 2 giờ trước.

Nên xuất metric về timestamp của log segment cuối cùng, replication lag, khoảng trống trong chain và trạng thái catalog. Nếu không thể khôi phục đến RPO đã cam kết, cảnh báo phải phản ánh recovery point thực tế, không chỉ timestamp của full backup.

## 9. Retention, immutability và bảo vệ bản backup

Backup có thể bị xóa nhầm, ghi đè hoặc bị mã độc/credential bị lộ tác động. Retention và immutability giúp bảo vệ các điểm phục hồi cần thiết.

Các thuộc tính cần theo dõi:

- Retention policy áp dụng đúng cho từng loại dữ liệu.
- Artifact chưa bị xóa trước thời hạn cần giữ.
- Object lock hoặc immutable retention còn hiệu lực.
- Quyền xóa/ghi đè được giới hạn theo vai trò.
- Bản sao nằm ở account, region hoặc failure domain độc lập khi yêu cầu.
- Encryption at rest và in transit được bật theo policy.
- Key management có khả năng truy cập trong tình huống disaster recovery.
- Replication tới kho backup thứ cấp hoàn tất đúng hạn.

Không nên chỉ kiểm tra rằng bucket có bật versioning hoặc object lock; cần xác minh policy áp dụng cho đúng artifact và retention period. Một backup được mã hóa nhưng key bị mất cũng không thể phục hồi. Quy trình disaster recovery cần kiểm tra cả quyền truy cập và key recovery.

Các thay đổi bất thường như xóa hàng loạt, giảm retention, tắt immutability hoặc sửa quyền truy cập cần có audit alert riêng. Nếu phát hiện dấu hiệu phá hoại backup, chuyển theo quy trình security/incident tương ứng và bảo vệ bằng chứng.

## 10. Kiểm thử khôi phục là bằng chứng bắt buộc

Restore test (diễn tập khôi phục) xác nhận rằng tổ chức có thể lấy artifact, giải mã, tái tạo dữ liệu và đưa ứng dụng về trạng thái dùng được. Đây là bước khác biệt giữa “đã sao lưu” và “đã chứng minh có thể phục hồi”.

Một restore drill nên kiểm tra toàn bộ hoặc một phần quy trình đại diện:

1. Chọn recovery point và xác định RPO mục tiêu.
2. Lấy artifact, manifest và các log phụ thuộc.
3. Xác minh quyền truy cập và giải mã.
4. Khôi phục vào môi trường cô lập hoặc tài nguyên thử nghiệm.
5. Chạy database recovery/replay log theo quy trình.
6. Kiểm tra checksum, số bảng/bản ghi hoặc invariant dữ liệu phù hợp.
7. Khởi động ứng dụng và chạy smoke test/functional test.
8. Đo thời gian từ lúc bắt đầu restore đến khi đạt tiêu chí phục hồi.
9. Ghi lại lỗi, thời gian từng bước và bằng chứng.
10. Dọn tài nguyên thử nghiệm theo quy trình sau khi xác nhận kết quả.

Restore test cần có lịch định kỳ và bao phủ các loại dữ liệu quan trọng. Không chỉ kiểm tra một database nhỏ rồi kết luận mọi hệ thống đều phục hồi được. Với các hệ thống có nhiều dependency, nên diễn tập cả thứ tự khôi phục và khả năng đưa các thành phần hoạt động đồng bộ.

## 11. Bảo vệ production trong quá trình restore test

Restore drill phải được thiết kế để không ghi đè dữ liệu production, không gửi notification cho người dùng thật và không tạo side effect ngoài ý muốn.

Các nguyên tắc:

- Khôi phục vào account, project, namespace hoặc network cô lập.
- Dùng credential có quyền tối thiểu, không tái sử dụng quyền ghi production nếu không cần.
- Chặn outbound tới hệ thống thanh toán, email, webhook và đối tác thật.
- Tắt scheduler/worker có thể chạy lại job trên dữ liệu thử.
- Đổi endpoint và DNS sang địa chỉ test.
- Dùng dữ liệu đã được masking nếu có dữ liệu cá nhân hoặc bí mật.
- Đặt quota và thời hạn cho tài nguyên thử nghiệm.
- Có bước cleanup được kiểm soát và lưu bằng chứng trước khi xóa.
- Không thực hiện thử nghiệm destructive trên backup duy nhất hoặc bản production đang phục vụ.

Nếu cần kiểm tra failover hoặc khôi phục production thật, đó là một diễn tập riêng cần kế hoạch, người phê duyệt, phạm vi và rollback rõ ràng. Restore test thông thường nên giữ tác động trong môi trường cô lập.

## 12. Đánh giá kết quả restore test

Không nên chỉ ghi một trường success/failure. Cần lưu từng bước và tiêu chí đạt để biết test thất bại ở đâu.

| Giai đoạn | Kiểm tra | Ví dụ lỗi |
|---|---|---|
| Artifact discovery | Tìm được recovery point và manifest | Catalog thiếu hoặc metadata sai |
| Download/read | Đọc được toàn bộ artifact | Object mất, permission denied, checksum mismatch |
| Decryption | Có key và giải mã được | Key hết hạn, quyền KMS thiếu |
| Restore engine | Database/file system restore hoàn tất | Format không tương thích, chain bị đứt |
| Consistency | Dữ liệu đáp ứng invariant | Thiếu bảng, bản ghi sai hoặc log gap |
| Application startup | Ứng dụng khởi động và kết nối dependency | Config, secret hoặc schema không khớp |
| Functional validation | Luồng nghiệp vụ mẫu thành công | Smoke test thất bại |
| Recovery timing | Tổng thời gian nằm trong RTO | Restore quá chậm hoặc capacity thiếu |

Restore test chỉ được đánh dấu PASS khi tất cả tiêu chí bắt buộc của policy đạt. Nếu artifact restore thành công nhưng application smoke test thất bại, kết quả tổng thể vẫn phải là FAIL hoặc PARTIAL theo trạng thái được chuẩn hóa; không được báo success chỉ vì lệnh restore kết thúc mã 0.

Nên lưu timestamp bắt đầu/kết thúc, recovery point, version công cụ, loại dữ liệu, môi trường test, các bước đạt/không đạt và liên kết bằng chứng. Không lưu secret, credential hoặc dữ liệu nhạy cảm trong metric labels.

## 13. Cảnh báo restore test thất bại hoặc quá hạn

Một lần restore test không đạt có nghĩa tổ chức chưa có bằng chứng gần đây rằng backup có thể phục hồi theo yêu cầu. Mức phản hồi phụ thuộc criticality, thời gian kể từ lần test đạt gần nhất và RPO/RTO.

Ví dụ metric chuẩn hóa:

~~~text
restore_test_success{service="orders",policy="daily-db"}
restore_test_last_success_timestamp_seconds{service="orders",policy="daily-db"}
restore_test_duration_seconds{service="orders",policy="daily-db"}
restore_test_rto_seconds{service="orders",policy="daily-db"}
restore_test_recovery_point_age_seconds{service="orders",policy="daily-db"}
~~~

Ví dụ alert khi restore test thất bại:

~~~yaml
groups:
  - name: restore-validation-alerts
    rules:
      - alert: RestoreTestFailed
        expr: restore_test_success{environment="production"} == 0
        for: 1m
        labels:
          severity: ticket
          team: data-platform
        annotations:
          summary: "Kiểm thử khôi phục backup không đạt"
          description: "Kiểm tra giai đoạn thất bại, recovery point và bằng chứng restore."
          runbook_url: "https://runbooks.example/backup/restore-test"
~~~

Ví dụ alert khi lần restore test đạt gần nhất đã quá hạn:

~~~promql
time() - restore_test_last_success_timestamp_seconds{
  service="orders",
  policy="daily-db"
} > 604800
~~~

604800 giây tương đương 7 ngày và chỉ là ví dụ. Chu kỳ test cần theo policy và criticality. Cần thêm alert khi metric không có, vì không có timestamp không đồng nghĩa test vừa thành công.

Một lần test thất bại có thể tạo ticket nếu vẫn còn backup đã xác minh và thời gian để khắc phục. Nếu dịch vụ critical không còn recovery point đáng tin cậy, RPO/RTO đang bị đe dọa hoặc test thất bại lặp lại, cần nâng severity theo chính sách incident.

## 14. Cảnh báo RPO/RTO có nguy cơ bị vi phạm

Alert cần báo trước khi vượt mục tiêu nếu có thể. Độ mới của recovery point, backup lag và thời gian restore dự kiến là các tín hiệu để dự báo rủi ro.

Các trường hợp cần theo dõi:

- Backup age tiến gần RPO.
- Transaction log/WAL shipping lag tăng.
- Recovery chain có khoảng trống.
- Restore duration gần hoặc vượt RTO.
- Restore test liên tiếp thất bại.
- Kho backup không đủ capacity để hoàn thành job tiếp theo.
- Replication tới bản sao thứ cấp chậm hoặc lỗi.
- Key/credential sắp hết hạn trước lần backup/restore kế tiếp.

Có thể phân tầng cảnh báo:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Healthy | Recovery point mới hơn ngưỡng cảnh báo và restore test còn hiệu lực | Theo dõi |
| At risk | Backup age hoặc restore lag tiến gần RPO | Ticket ưu tiên, điều tra trước deadline |
| RPO breached | Recovery point cũ hơn RPO cho phép | Page/incident theo criticality |
| Restore validation overdue | Chưa có test đạt trong chu kỳ policy | Ticket; nâng mức nếu dịch vụ critical |
| RTO exceeded in drill | Restore test mất nhiều thời gian hơn mục tiêu | Incident/problem follow-up, capacity hoặc quy trình cải tiến |

Không nên suy ra RPO chỉ từ timestamp của một full backup nếu hệ thống còn transaction log hoặc replication. Dùng recovery point thực sự có thể áp dụng được. Tương tự, đo RTO đến khi ứng dụng và dữ liệu đạt tiêu chí phục hồi, không chỉ đến khi process restore kết thúc.

## 15. Quản lý retry, backlog và cửa sổ backup

Retry có thể giúp vượt qua lỗi tạm thời nhưng cũng che giấu một hệ thống đang suy giảm. Nếu mỗi đêm job phải retry nhiều lần nhưng vẫn hoàn tất sát RPO, cần ticket điều tra thay vì coi mọi thứ là bình thường.

Theo dõi:

- Attempt count và retry count.
- Job queue depth và thời gian chờ.
- Thời lượng backup theo dataset.
- Storage throughput và throttling.
- Concurrent job count.
- Lock/contention ở nguồn dữ liệu.
- Tỷ lệ job hoàn tất trước deadline.
- Job bị skip do lịch hoặc dependency.

Không để retry vô hạn. Cần giới hạn retry, backoff và cảnh báo khi tổng thời gian retry có nguy cơ làm lỡ cửa sổ backup. Một job kéo dài có thể làm các job sau xếp hàng, gây vi phạm RPO cho nhiều dataset.

Nếu backup window bị trễ, alert cần nêu policy và dataset bị ảnh hưởng, thời điểm dự kiến hoàn tất và RPO còn lại. Đây là thông tin giúp người nhận ưu tiên xử lý thay vì chỉ nhận dòng “backup failed”.

## 16. Runbook xử lý backup job thất bại

Khi nhận alert backup failure:

1. Xác định service, policy, dataset, môi trường và thời điểm job bắt đầu.
2. Kiểm tra trạng thái cuối, attempt/retry count và error code.
3. Xác nhận backup gần nhất còn hợp lệ và recovery point age so với RPO.
4. Kiểm tra nguồn dữ liệu: database availability, lock, snapshot, permissions và workload.
5. Kiểm tra destination: quota, capacity, network, object storage response và throttling.
6. Kiểm tra credential, encryption key, certificate và quyền truy cập cần thiết.
7. Xác định backup chain có bị đứt hoặc thiếu log segment không.
8. Thực hiện retry hoặc chạy lại theo runbook và giới hạn đã phê duyệt.
9. Xác minh artifact, manifest và checksum sau khi job hoàn tất.
10. Cập nhật recovery point và xác nhận RPO đã trở lại trong giới hạn.
11. Nếu không thể phục hồi trước deadline, mở incident/escalation theo criticality.
12. Ghi nguyên nhân và tạo follow-up nếu lỗi lặp lại.

Không xóa artifact cũ hoặc sửa retention để giải phóng dung lượng khi chưa xác định dependency của recovery chain. Hành động đó có thể làm mất các recovery point còn lại.

## 17. Runbook xử lý restore test không đạt

Khi restore drill thất bại:

1. Xác định recovery point, backup policy và bước đầu tiên thất bại.
2. Kiểm tra artifact có tồn tại, đọc được và checksum/manifest hợp lệ không.
3. Kiểm tra quyền truy cập, encryption key và key recovery path.
4. Kiểm tra full/incremental/log chain và thứ tự replay.
5. Xác minh phiên bản database, engine, plugin và công cụ restore tương thích.
6. Kiểm tra capacity, network throughput, quota và tài nguyên của môi trường test.
7. Đọc log restore và phân biệt lỗi dữ liệu với lỗi môi trường thử nghiệm.
8. Kiểm tra consistency, schema, record count hoặc invariant theo policy.
9. Chạy application smoke test và dependency check sau restore.
10. Đo thời gian từng giai đoạn và so sánh với RTO.
11. Khắc phục trong môi trường cô lập rồi chạy lại test theo quy trình.
12. Lưu bằng chứng, cập nhật trạng thái policy và thông báo owner.

Nếu test thất bại do môi trường test sai cấu hình, vẫn phải ghi nhận rằng lần diễn tập chưa chứng minh được khả năng phục hồi. Không tự chuyển kết quả thành PASS chỉ vì nghi ngờ nguyên nhân nằm ở test environment.

## 18. Thiết kế dashboard và notification cho backup/recovery

Dashboard nên giúp người trực trả lời nhanh: dữ liệu nào chưa được bảo vệ, recovery point mới nhất ở đâu, backup chain có đầy đủ không và lần restore gần nhất đã chứng minh điều gì.

Các panel hữu ích:

- Backup status theo service, policy và dataset.
- Last successful backup timestamp và backup age.
- Job duration, retry count và missed schedule.
- Artifact size, checksum verification và manifest completeness.
- Storage capacity, quota, replication lag và immutable retention.
- Transaction log/WAL age và chain continuity.
- Last successful restore test, test age và test duration.
- RPO/RTO target so với giá trị quan sát.
- Restore validation theo từng giai đoạn.
- Timeline thay đổi retention, credential, encryption key và backup configuration.

Notification nên có service, policy, dataset group, environment, severity, last known good recovery point, RPO còn lại, giai đoạn thất bại và liên kết runbook. Không đưa secret, key ID nhạy cảm hoặc nội dung dữ liệu vào alert.

Nếu một service có hàng trăm dataset, nên group theo service và policy rồi liệt kê số lượng cùng các dataset lỗi nổi bật. Giữ chi tiết trong dashboard để tránh tạo một page riêng cho từng file hoặc object.

## 19. Kịch bản kiểm thử cảnh báo backup và restore

Kiểm thử cần xác nhận cả phát hiện lỗi, đường thông báo và hành vi phục hồi.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Backup job thất bại sau mọi retry | Alert failure tới owner | Job status, retry count và receiver |
| Job không chạy đúng lịch | Missed schedule hoặc backup age alert | Scheduler và last success timestamp |
| Backup thành công nhưng artifact thiếu | Verification alert | Manifest, object count và artifact presence |
| Checksum mismatch | Alert integrity nghiêm trọng | Đọc lại artifact và checksum độc lập |
| Transaction log/WAL shipping bị gián đoạn | Alert recovery chain/lag | Recovery point thực tế và RPO |
| Backup age tiến gần RPO | Cảnh báo at-risk trước deadline | Ngưỡng và escalation |
| Backup age vượt RPO | Page/incident theo criticality | Owner, severity và recovery point |
| Restore test thất bại ở bước giải mã | Restore validation fail | Key access và quyền KMS |
| Restore engine hoàn tất nhưng smoke test fail | Tổng kết test không đạt | Application-level validation |
| Restore test vượt RTO | Cảnh báo RTO breach | Thời gian từng giai đoạn và bottleneck |
| Restore test quá hạn | Alert test overdue | Timestamp lần test PASS gần nhất |
| Metric backup biến mất | Telemetry missing alert | Không coi no data là success |
| Retention/immutability bị thay đổi ngoài policy | Security/backup protection alert | Audit log và policy drift |
| Restore test trong môi trường cô lập | Không ghi hoặc gửi side effect tới production | Network, credential và scheduler isolation |
| Retry thành công trong cửa sổ | Job cuối cùng PASS, retry được ghi nhận | Không page lặp nếu RPO vẫn an toàn |

Nên chạy test trong staging hoặc môi trường recovery cô lập. Có thể mô phỏng job failure, thiếu artifact, checksum mismatch và restore smoke-test failure bằng fixture/test data. Không cố tình xóa backup production hoặc làm hỏng recovery chain thật để kiểm tra alert.

## 20. Checklist trước khi đưa cảnh báo backup/recovery vào vận hành

- [ ] Mỗi service/dataset quan trọng có backup policy, owner và RPO/RTO.
- [ ] Có metric job status, last success, duration, retry và missed schedule.
- [ ] Có cảnh báo khi backup age tiến gần hoặc vượt RPO.
- [ ] Inventory được đối chiếu với manifest để phát hiện dữ liệu bị bỏ sót.
- [ ] Artifact có checksum/manifest verification và có thể đọc lại.
- [ ] Full/incremental/log chain và point-in-time recovery được kiểm tra.
- [ ] Có kiểm tra consistency ở mức database và ứng dụng.
- [ ] Retention, immutability, encryption và key recovery được giám sát.
- [ ] Restore drill chạy định kỳ trong môi trường cô lập.
- [ ] PASS chỉ được ghi khi artifact, data validation và application checks đạt.
- [ ] Restore duration được đo và so sánh với RTO.
- [ ] Có alert cho restore failure, overdue test và missing telemetry.
- [ ] Page/ticket được phân loại theo criticality và nguy cơ vi phạm RPO/RTO.
- [ ] Runbook backup failure và restore failure có owner, bước xác minh và escalation.
- [ ] Đã diễn tập các kịch bản failure, checksum mismatch, chain gap, restore fail và RTO breach.

Một chính sách backup đáng tin cậy phải chứng minh được dữ liệu được bảo vệ đúng phạm vi, recovery point còn mới, artifact toàn vẹn và quy trình restore đã được thử nghiệm. Khi cảnh báo dựa trên RPO/RTO cùng bằng chứng khôi phục thực tế, đội vận hành có thể phát hiện rủi ro trước khi xảy ra mất dữ liệu và xử lý sớm những bản backup không thể sử dụng.
