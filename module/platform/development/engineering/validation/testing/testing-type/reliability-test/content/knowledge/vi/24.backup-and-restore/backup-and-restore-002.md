# Kiểm tra backup có thể đọc và dùng để restore

Một hệ thống báo “backup completed” chưa chứng minh dữ liệu có thể khôi phục sau sự cố. File backup có thể tồn tại nhưng bị cắt cụt, checksum không khớp, thiếu một phần trong chuỗi incremental, dùng định dạng không tương thích hoặc được mã hóa bằng khóa mà đội vận hành không còn truy cập. Ngay cả khi công cụ restore chạy xong, dữ liệu sau khôi phục vẫn có thể thiếu giao dịch, sai quan hệ hoặc không đủ để ứng dụng hoạt động.

Vì vậy, cần kiểm tra backup ở hai mức riêng biệt: **đọc và xác minh được artifact**; **dùng artifact đó để restore rồi xác minh dữ liệu và ứng dụng**. Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào cách chứng minh backup thực sự có thể sử dụng, liên hệ với mục tiêu phục hồi, tính nhất quán dữ liệu, RTO/RPO và bằng chứng kiểm thử độ tin cậy.

## 1. Backup tồn tại, đọc được và restore được là ba trạng thái khác nhau

Một quy trình backup đáng tin cậy cần vượt qua nhiều bước:

1. **Created:** công cụ tạo artifact và báo hoàn tất.
2. **Located:** artifact được tìm thấy ở vị trí lưu trữ dự kiến, đúng bản backup và đúng thời điểm.
3. **Readable:** định dạng có thể được parser hoặc công cụ backup tương thích mở và đọc.
4. **Integrity verified:** kích thước, checksum, manifest và các thành phần phụ thuộc khớp với metadata đã ghi.
5. **Restorable:** công cụ có thể giải mã, giải nén, xử lý chuỗi backup và dựng dữ liệu vào một đích phục hồi.
6. **Consistent:** dữ liệu sau restore đáp ứng các ràng buộc kỹ thuật và nghiệp vụ.
7. **Usable:** ứng dụng có thể kết nối, đọc/ghi theo hợp đồng và hoàn thành hành trình quan trọng.

Một bước thành công không tự động chứng minh các bước sau. Ví dụ, checksum đúng chỉ cho biết bytes hiện tại khớp với checksum đã lưu; nó không chứng minh backup có đủ transaction log hoặc có thể được restore bởi phiên bản công cụ hiện tại. Tương tự, restore command kết thúc thành công chưa chứng minh dữ liệu nghiệp vụ đầy đủ.

| Mức kiểm tra | Câu hỏi | Bằng chứng |
|---|---|---|
| Artifact tồn tại | Đúng backup, đúng thời điểm và đúng vị trí không? | Backup ID, object path, timestamp, kích thước |
| Có thể đọc | Định dạng và cấu trúc có được nhận diện không? | Parser/backup tool đọc manifest và metadata thành công |
| Toàn vẹn | Artifact có bị hỏng hoặc thiếu thành phần không? | Checksum, manifest, số lượng part và chain validation |
| Có thể restore | Có thể giải mã, giải nén và dựng dữ liệu không? | Restore log, trạng thái job, thời gian và đích restore |
| Dữ liệu đúng | Bản ghi và quan hệ có đáp ứng yêu cầu không? | Count, checksum logic, transaction ledger, invariant |
| Ứng dụng dùng được | Hành trình có hoạt động sau restore không? | Smoke test, synthetic transaction, SLI và log ứng dụng |

## 2. Xác định loại backup và những phụ thuộc cần có

Trước khi kiểm tra, cần biết loại backup đang sử dụng vì mỗi loại có cách phục hồi và điểm lỗi khác nhau.

- **Full backup:** chứa bản dữ liệu đầy đủ tại một thời điểm theo cơ chế của công cụ. Restore thường bắt đầu từ một artifact chính, nhưng vẫn có thể cần cấu hình, schema, key hoặc metadata đi kèm.
- **Incremental backup:** chỉ chứa thay đổi kể từ một mốc backup trước. Muốn restore đến một thời điểm, cần bản nền và toàn bộ phần incremental bắt buộc theo chain.
- **Differential backup:** chứa thay đổi kể từ full backup gần nhất. Restore cần full backup và differential tương ứng.
- **Snapshot:** ảnh chụp trạng thái volume, filesystem hoặc storage tại một thời điểm. Cần hiểu snapshot có nhất quán với database/application hay chỉ là ảnh chụp crash-consistent.
- **Transaction log/WAL/binlog archive:** ghi lại thay đổi để phục hồi đến một điểm thời gian. Cần kiểm tra tính liên tục của log sequence và quan hệ với base backup.
- **Application-level export:** dữ liệu được xuất qua API hoặc định dạng logic. Cần xác minh schema, encoding, thứ tự import và các ràng buộc nghiệp vụ.

Với backup phụ thuộc chuỗi, một artifact riêng lẻ có thể đọc được nhưng không đủ để restore. Ví dụ, full backup thành công nhưng thiếu một incremental segment hoặc transaction log ở giữa thì không thể dựng trạng thái mong muốn. Vì vậy, kiểm tra phải bao gồm toàn bộ dependency chain và khả năng lấy đủ thành phần từ nơi lưu trữ.

Một manifest của backup nên mô tả:

- Backup ID, loại backup, thời điểm bắt đầu/kết thúc và phạm vi dữ liệu.
- ID của full/base backup và các incremental/differential liên quan.
- Phạm vi transaction log, sequence hoặc checkpoint cần thiết.
- Phiên bản database, backup tool, định dạng và schema.
- Thuật toán nén/mã hóa và key reference/version cần dùng.
- Danh sách part/object, kích thước và checksum.
- Trạng thái job, cảnh báo và kết quả validation ban đầu.

## 3. Kiểm tra artifact có thể đọc và toàn vẹn

Kiểm tra khả năng đọc nên bắt đầu từ metadata và sau đó mở/đọc artifact bằng công cụ tương thích. Không nên chỉ dựa vào tên file, phần mở rộng hoặc trạng thái job.

Các bước thường dùng:

1. Tìm backup theo ID và xác nhận timestamp, phạm vi dữ liệu, loại backup và vị trí lưu.
2. Kiểm tra manifest có đầy đủ part/object và các phụ thuộc của chain.
3. Xác minh kích thước thực tế so với metadata; phát hiện file rỗng, bị cắt cụt hoặc thiếu part.
4. Tính lại checksum/hash theo cách công cụ quy định và so sánh với giá trị đã ghi khi backup.
5. Dùng phiên bản backup tool tương thích để đọc metadata, liệt kê nội dung hoặc thực hiện chế độ verify/check nếu công cụ hỗ trợ.
6. Kiểm tra chuỗi full/incremental/log có liên tục và đúng thứ tự không.
7. Lưu kết quả, phiên bản công cụ, thời điểm, backup ID và thông tin lỗi nếu có.

**Checksum và hash có giới hạn.** Chúng giúp phát hiện thay đổi hoặc hỏng bytes so với giá trị tham chiếu. Nếu checksum được lưu cùng nơi và bị thay đổi cùng artifact, nó không tự chứng minh nguồn gốc hoặc tính xác thực. Với yêu cầu chống giả mạo, cần kiểm soát quyền ghi, chữ ký hoặc cơ chế xác thực phù hợp.

Kiểm tra đọc được cũng phải xác minh khả năng truy cập storage. Artifact có thể hợp lệ nhưng không thể tải xuống vì quyền IAM, network path, object lock, quota hoặc credential đã hết hạn. Ghi nhận cả thời gian tìm và lấy artifact vì nó ảnh hưởng trực tiếp đến RTO.

## 4. Kiểm tra mã hóa, nén và quyền truy cập

Backup thường được nén và/hoặc mã hóa để giảm dung lượng và bảo vệ dữ liệu. Điều này tạo thêm các phụ thuộc cần xác minh:

- Đúng thuật toán và định dạng nén có được công cụ restore hỗ trợ không?
- Artifact có thể giải nén đầy đủ, không bị cắt giữa stream hoặc thiếu dictionary không?
- Key reference và phiên bản key còn tồn tại, được cấp quyền và có thể truy cập trong quy trình phục hồi không?
- Secret hoặc key có được lưu ngoài backup theo cơ chế an toàn và có quy trình khôi phục quyền truy cập không?
- Quyền đọc artifact và quyền giải mã có được kiểm soát, ghi audit và giới hạn theo vai trò không?
- Khi key rotation diễn ra, backup cũ có còn giải mã được theo chính sách retention không?

Không ghi key, password, token hoặc secret vào manifest, log hay tài liệu kiểm thử. Chỉ lưu tham chiếu key, version/identifier và kết quả xác minh quyền truy cập. Nếu một backup được mã hóa bằng key đã bị xóa hoặc không thể khôi phục, artifact có thể còn nguyên vẹn về bytes nhưng không thể sử dụng.

## 5. Restore thử nghiệm trong môi trường cô lập

Đọc được backup vẫn chưa chứng minh quy trình restore thành công. Cần thực hiện restore thật vào một đích kiểm thử cô lập, có cấu hình tương thích và đủ tài nguyên.

Môi trường restore cần:

- Không ghi đè hoặc làm thay đổi dữ liệu production.
- Có phiên bản database/runtime/restore tool tương thích với backup.
- Có đủ dung lượng cho artifact, dữ liệu giải nén, index, log và file tạm.
- Có quyền truy cập storage và key theo quy trình được kiểm soát.
- Có mạng và dependency cần thiết để kiểm tra ứng dụng, nhưng không gửi thông báo hoặc giao dịch ra hệ thống thật.
- Có định danh riêng cho dữ liệu và tenant test để tránh trộn lẫn với production.

Trình tự restore tổng quát:

```mermaid
flowchart TD
    A[Chọn backup và thời điểm mục tiêu] --> B[Kiểm tra manifest và dependency chain]
    B --> C[Đọc, checksum và verify artifact]
    C --> D{Artifact hợp lệ?}
    D -->|Không| X[Ghi nhận FAIL và điều tra]
    D -->|Có| E[Chuẩn bị môi trường restore cô lập]
    E --> F[Giải mã / giải nén]
    F --> G[Restore full/base và phần incremental/log]
    G --> H[Kiểm tra database và dữ liệu]
    H --> I[Chạy ứng dụng và smoke test]
    I --> J[Đối soát, đo RTO/RPO và lưu bằng chứng]
```

Nếu restore thất bại, cần xác định lỗi ở artifact, chain, key, tool version, tài nguyên, quyền truy cập hay cấu hình đích. Không chỉnh sửa backup gốc trong quá trình điều tra; giữ nguyên artifact và log để có thể tái kiểm tra.

## 6. Xác minh dữ liệu sau restore

Restore thành công về mặt kỹ thuật chưa chắc dữ liệu đã đúng. Kiểm tra cần đi từ cấu trúc đến quy tắc nghiệp vụ.

**Kiểm tra cấu trúc và metadata:**

- Database/schema được tạo đúng và migration version phù hợp.
- Bảng, collection, partition, index, constraint và sequence tồn tại.
- Encoding, collation, timezone và kiểu dữ liệu được giữ đúng.
- Quyền truy cập, role và ownership cần thiết được phục hồi theo chính sách.

**Kiểm tra tính đầy đủ và toàn vẹn:**

- So sánh số lượng bản ghi theo bảng/partition hoặc phạm vi quan trọng.
- Đối chiếu checksum/hash logic trên tập dữ liệu đã chuẩn hóa nếu phù hợp.
- Kiểm tra khóa chính, khóa ngoại, uniqueness và tham chiếu chéo.
- Đối chiếu transaction ID hoặc ledger với nguồn chuẩn độc lập.
- Kiểm tra sequence/event không bị thiếu trong phạm vi cần phục hồi.

**Kiểm tra nghiệp vụ:**

- Trạng thái đơn hàng phù hợp với thanh toán và tồn kho.
- Các giao dịch đã xác nhận trước thời điểm sự cố tồn tại theo yêu cầu RPO.
- Không phát sinh bản ghi hoặc thao tác trùng do replay.
- Dữ liệu có độ mới và thứ tự phù hợp với hợp đồng của ứng dụng.
- Các hành trình quan trọng đọc và ghi được trong môi trường restore.

Không chỉ so sánh tổng số bản ghi. Một bản ghi bị mất và một bản ghi bị trùng có thể làm tổng count không đổi. Nên dùng khóa định danh, phạm vi partition, timestamp, invariant và nguồn dữ liệu chuẩn để phát hiện sai lệch.

## 7. Kiểm tra khả năng sử dụng backup với phiên bản và công cụ restore

Backup thường được giữ lâu hơn vòng đời của phiên bản ứng dụng hoặc công cụ tạo nó. Cần xác minh:

- Restore tool hiện tại có đọc được định dạng backup đã tạo bởi phiên bản cũ không?
- Có cần chạy restore bằng phiên bản trung gian rồi mới nâng cấp không?
- Schema và migration có thể được áp dụng theo thứ tự hợp lệ không?
- Extension/plugin, collation hoặc tính năng database có sẵn ở môi trường đích không?
- Backup có phụ thuộc vào catalog, encryption key, dictionary nén hoặc file cấu hình ngoài artifact không?
- Có thể khôi phục khi một vùng hoặc một account storage không còn khả dụng không?

Nên có ma trận tương thích cho các phiên bản backup tool, database và format quan trọng. Khi nâng cấp, hãy kiểm tra cả khả năng restore backup mới lẫn backup cũ còn nằm trong retention. Một backup vừa tạo hôm nay có thể restore tốt bằng tool hiện tại nhưng backup từ nhiều tháng trước lại không tương thích sau nhiều lần nâng cấp.

## 8. Đo RTO và RPO bằng một lần restore thực tế

**RTO (Recovery Time Objective)** là mục tiêu thời gian để đưa dịch vụ trở lại mức hoạt động được chấp nhận. Trong backup/restore test, thời gian phục hồi có thể gồm:

1. Phát hiện cần restore và xác định backup phù hợp.
2. Tìm, cấp quyền và tải artifact từ storage.
3. Giải mã, giải nén và xác minh chain.
4. Restore dữ liệu, replay transaction log nếu có.
5. Khởi tạo ứng dụng, kiểm tra dependency và chạy smoke test.
6. Đối soát dữ liệu và xác nhận hành trình đạt SLI/SLO.

Phải định nghĩa trước RTO kết thúc ở mốc nào. Nếu hợp đồng yêu cầu dịch vụ hoạt động với dữ liệu nhất quán, chỉ đo đến khi database báo restore complete là chưa đủ.

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận. Để xác minh, cần biết thời điểm backup/base snapshot và transaction log cuối cùng có thể phục hồi, rồi so sánh với các giao dịch đã xác nhận trước sự cố. Không suy ra RPO chỉ từ thời điểm file backup được tạo; cần kiểm tra điểm dữ liệu nhất quán thực tế sau restore.

Ví dụ, nếu backup nền được tạo lúc 01:00 và log archive có thể replay liên tục đến 01:47, điểm phục hồi thực tế có thể gần 01:47 nếu chain và dữ liệu được xác minh. Nếu thiếu một đoạn log từ 01:35 đến 01:40, restore có thể chỉ đến được điểm trước khoảng trống đó. Đây là ví dụ minh họa; kết quả thực tế phụ thuộc semantics của công cụ và transaction log.

Ghi riêng:

- Thời gian từ lúc bắt đầu restore đến lúc database sẵn sàng.
- Thời gian đến khi ứng dụng hoàn thành smoke test và đạt SLI/SLO.
- Thời gian đến khi dữ liệu được đối soát và xác nhận nhất quán.
- Điểm dữ liệu cuối cùng được phục hồi và các giao dịch bị thiếu nếu có.

## 9. Lịch kiểm tra backup và phạm vi mẫu

Một backup có thể đọc được hôm nay không chứng minh mọi backup trong retention đều dùng được. Cần chọn chiến lược kiểm tra theo rủi ro:

- **Mỗi lần backup:** kiểm tra trạng thái job, kích thước, manifest, checksum và khả năng đọc metadata.
- **Theo lịch định kỳ:** restore thử một tập backup đại diện vào môi trường cô lập.
- **Sau thay đổi lớn:** kiểm tra lại khi nâng cấp database, backup tool, format, encryption key, storage hoặc schema.
- **Theo retention:** chọn cả backup mới và backup cũ còn cần giữ để phát hiện vấn đề tương thích theo thời gian.
- **Theo failure domain:** thử lấy backup từ vùng/account/replica lưu trữ khác để xác minh khả năng truy cập khi một miền lỗi.
- **Trước khi thay đổi chính sách:** kiểm tra quy trình restore trước khi giảm retention, đổi key hoặc loại bỏ phiên bản công cụ cũ.

Mẫu kiểm tra cần bao gồm full backup và chuỗi incremental/log liên quan, không chỉ chọn một file độc lập. Với dữ liệu rất lớn, có thể dùng các mức verify khác nhau, nhưng vẫn cần lịch restore đầy đủ để chứng minh quy trình end-to-end.

## 10. Thiết kế tiêu chí PASS, FAIL và INCONCLUSIVE

- **PASS:** artifact đúng, manifest/chain hợp lệ, checksum và đọc metadata đạt; restore vào môi trường cô lập hoàn tất; dữ liệu và ứng dụng vượt qua kiểm tra; RTO/RPO nằm trong mục tiêu; bằng chứng đầy đủ.
- **FAIL:** artifact thiếu/hỏng, chain không đầy đủ, không giải mã được, restore thất bại, dữ liệu vi phạm invariant hoặc RTO/RPO vượt mục tiêu với bằng chứng hợp lệ.
- **INCONCLUSIVE:** môi trường restore không hợp lệ, thiếu quyền truy cập test, công cụ kiểm tra không tương thích ngoài phạm vi sản phẩm, nguồn đối soát không sẵn có hoặc telemetry thiếu khiến không thể kết luận; chưa có vi phạm bắt buộc nào khác được xác minh.

Nếu checksum sai hoặc thiếu một segment bắt buộc trong backup chain, đó là FAIL đối với tiêu chí backup integrity/restore. Nếu môi trường test không đủ dung lượng do cấu hình harness sai và không thể đánh giá artifact, có thể là INCONCLUSIVE. Nếu restore hoàn tất nhưng transaction đã ACK bị mất theo đối soát độc lập, kết quả là FAIL dù log restore báo thành công.

## 11. Bằng chứng cần lưu cho mỗi lần kiểm tra

Một báo cáo có thể tái kiểm chứng nên lưu:

- Backup ID, loại backup, timestamp, retention class và storage location.
- Manifest, danh sách part/chain, kích thước và checksum đã xác minh.
- Version backup tool, database, format và cấu hình restore.
- Key reference/version và kết quả kiểm tra quyền giải mã; không lưu secret value.
- Run ID, môi trường đích, topology và tài nguyên restore.
- Timeline tải artifact, verify, decrypt, restore, replay log, application startup và data validation.
- Log công cụ, lỗi, warning, metric tài nguyên và dung lượng sử dụng.
- Kết quả kiểm tra schema, count, invariant, transaction reconciliation và smoke test.
- Thời gian RTO, điểm dữ liệu RPO và các sai lệch đã phát hiện.
- Kết luận PASS/FAIL/INCONCLUSIVE, người xác nhận và hành động tiếp theo.

Bằng chứng phải liên kết được với đúng backup ID và đúng lần restore. Không chỉ chụp ảnh dashboard hoặc lưu dòng “backup successful”; giữ manifest, log và kết quả đối soát cần thiết theo chính sách retention.

## 12. Ví dụ thực hành: restore full backup và transaction log

Giả sử một dịch vụ đơn hàng tạo full backup hằng đêm và lưu transaction log liên tục. Nhóm cần chứng minh backup có thể đọc và restore đến điểm gần nhất trước một sự cố giả lập.

**Chuẩn bị:** chọn một backup ID, ghi manifest, phiên bản database/tool, key reference và khoảng transaction log cần thiết. Tạo môi trường restore cô lập có phiên bản tương thích, đủ dung lượng và không kết nối ra payment/notification production.

**Kiểm tra artifact:** xác minh object tồn tại, kích thước, checksum, manifest và chuỗi log liên tục. Dùng công cụ tương thích để đọc metadata và verify nội dung. Nếu thiếu một đoạn log, dừng kết luận restore đến thời điểm mục tiêu và ghi nhận lỗi chain.

**Restore:** giải mã/giải nén, dựng full backup, replay log đến điểm mục tiêu và ghi lại thời gian từng bước. Giữ workload production ngoài phạm vi; chỉ chạy dữ liệu test trên môi trường restore.

**Validation:** kiểm tra schema/index/constraint, số lượng đơn theo phạm vi, transaction ID đã xác nhận, quan hệ payment/order và invariant. Chạy hành trình đọc đơn và tạo một giao dịch test mới để xác minh ứng dụng có thể sử dụng dữ liệu đã restore.

**Đo phục hồi:** ghi thời điểm bắt đầu, database ready, application ready, SLI đạt ngưỡng và data reconciliation hoàn tất. So sánh với RTO; đối chiếu giao dịch cuối cùng đã xác nhận với điểm phục hồi để tính RPO.

Nếu artifact đọc được nhưng replay log thất bại, backup chưa đạt mục tiêu restore đến điểm yêu cầu. Nếu restore xong nhưng dữ liệu thiếu giao dịch đã xác nhận, kết quả là FAIL. Nếu môi trường restore bị dừng do lỗi máy test trước khi đánh giá được artifact, kết quả có thể INCONCLUSIVE và cần chạy lại với môi trường hợp lệ.

## 13. Mẫu kế hoạch kiểm tra backup và restore

Mẫu dưới đây mô tả một lần kiểm tra. Thay placeholder bằng giá trị đã phê duyệt và không ghi bí mật vào file.

```yaml
backup_restore_validation:
  test_run_id: backup-restore-check-001
  backup:
    backup_id: approved-backup-id
    type: full_plus_transaction_logs
    created_at: approved-timestamp
    manifest: manifest-reference
    artifact_parts: expected-part-list
    checksum_method: approved-method
    encryption_key_reference: key-reference-only
  compatibility:
    database_version: approved-compatible-version
    backup_tool_version: approved-tool-version
    schema_version: approved-schema-version
  restore_target:
    environment: isolated-restore-test
    production_connections_disabled: true
    capacity_profile: approved-capacity
  validation:
    - artifact_readable
    - checksum_and_chain_valid
    - decryption_succeeds
    - restore_completes
    - schema_and_constraints_valid
    - acknowledged_transactions_reconciled
    - application_smoke_test_passes
  recovery_targets:
    rto: approved_target
    rpo: approved_target
  evidence:
    - backup_manifest
    - integrity_report
    - restore_log
    - transaction_reconciliation
    - application_smoke_test
  result: pending
```

## 14. Những sai lầm thường gặp

- **Chỉ dựa vào trạng thái backup job.** Job báo thành công không chứng minh artifact có thể đọc hoặc restore.
- **Chỉ kiểm tra file tồn tại.** Cần checksum, manifest, part count và chain validation.
- **Chỉ kiểm tra checksum.** Checksum không chứng minh chain đầy đủ, key còn dùng được hoặc dữ liệu nghiệp vụ đúng.
- **Chỉ đọc metadata, không restore thật.** Không phát hiện lỗi giải mã, tương thích, replay log, tài nguyên hoặc cấu hình đích.
- **Restore vào production để thử.** Có nguy cơ ghi đè hoặc trộn dữ liệu; dùng môi trường cô lập.
- **Không kiểm tra backup cũ.** Có thể mất khả năng giải mã hoặc tương thích trong thời gian retention.
- **Bỏ qua key và quyền truy cập.** Artifact còn nguyên nhưng không thể giải mã hoặc tải về khi cần.
- **Chỉ so sánh tổng số bản ghi.** Có thể bỏ sót mất và trùng dữ liệu; cần khóa và invariant.
- **Coi database ready là recovery complete.** Phải kiểm tra ứng dụng, SLI/SLO, queue và dữ liệu.
- **Đo RTO từ lúc lệnh restore kết thúc.** Cần xác định mốc dịch vụ thực sự đáp ứng hợp đồng.
- **Không lưu bằng chứng.** Không thể tái kiểm chứng backup nào đã được dùng, bằng công cụ nào và kết quả ra sao.

Một backup đáng tin cậy là backup có thể được tìm thấy, đọc, xác minh toàn vẹn, giải mã và restore trong môi trường phù hợp; dữ liệu sau restore phải đúng và ứng dụng phải sử dụng được. Kiểm tra định kỳ cả artifact lẫn quy trình phục hồi, đo RTO/RPO và lưu bằng chứng theo từng backup ID giúp nhóm phát hiện sớm khoảng trống trước khi xảy ra sự cố thật.
