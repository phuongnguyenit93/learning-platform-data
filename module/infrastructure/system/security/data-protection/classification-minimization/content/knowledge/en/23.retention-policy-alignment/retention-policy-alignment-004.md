# Retention trigger – Xác định sự kiện bắt đầu tính thời hạn lưu dữ liệu

**Retention trigger** là **sự kiện hoặc điều kiện nghiệp vụ được chính sách phê duyệt dùng làm mốc bắt đầu tính một thời hạn lưu giữ**. Nếu chính sách quy định phải giữ hồ sơ trong một khoảng thời gian tính từ khi kết thúc quan hệ dịch vụ, trigger có thể là **sự kiện quan hệ dịch vụ kết thúc có hiệu lực**, chứ không nhất thiết là lúc hồ sơ được tạo, cập nhật, xuất sang archive hoặc lúc một job dọn dẹp được chạy.

Ví dụ, một ticket hỗ trợ được tạo ngày 2/11, tạm đóng ngày 5/11, mở lại ngày 6/11 và đóng chính thức ngày 9/11. Nếu retention policy của loại hồ sơ này tính từ **lần đóng cuối theo điều kiện nghiệp vụ đã định nghĩa**, việc lấy createdAt, archivedAt hoặc lần đóng đầu tiên làm trigger đều có thể khiến dữ liệu bị xóa sớm hoặc giữ lâu hơn chính sách. Để quyết định chính xác, hệ thống cần lưu **trigger type, nguồn có thẩm quyền, thời điểm hiệu lực, version, policy áp dụng và bằng chứng đối soát**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, thuộc chương **Retention liên kết**, Retention trigger là cầu nối giữa **kiểm kê và phân loại dữ liệu, mục đích sử dụng, phạm vi chia sẻ** với việc giới hạn lưu trữ, masking, retention, xóa và kiểm soát log, bản sao, môi trường kiểm thử. Việc xác định trigger đúng phải đi cùng quyết định **dữ liệu nào cần giữ**, vì sao giữ và **khi nào thực sự đủ điều kiện xử lý**.

> **Nguyên tắc trung tâm:** không áp một trigger chung cho mọi bảng hay bucket. Chọn **sự kiện có ý nghĩa với loại hồ sơ và mục đích**, xác minh từ nguồn tin cậy, không để việc copy/migrate/restore tự động khởi động lại đồng hồ retention và không coi “đã đến hạn” là “chắc chắn được xóa ngay”.

## 1. Retention trigger là gì?

Trong thiết kế vòng đời dữ liệu, trigger trả lời câu hỏi **“từ mốc nào bắt đầu tính thời hạn?”**. Nó khác với khoảng thời gian phải giữ, ngày đến hạn dự kiến, điều kiện được xóa hoặc lúc lệnh xóa thực sự hoàn tất.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Record class** | Loại hồ sơ có mục đích và quy tắc lưu riêng | SUPPORT_TICKET, ORDER_RECORD, TRANSIENT_UPLOAD. |
| **Purpose** | Lý do xử lý/giữ dữ liệu | Giải quyết hỗ trợ, đối soát, nghĩa vụ hồ sơ. |
| **Trigger type** | Sự kiện khởi động đồng hồ | TICKET_FINAL_CLOSED, CONTRACT_ENDED. |
| **Trigger occurrence** | Lần xảy ra cụ thể, có ID, thời điểm và bằng chứng | Event đóng ticket cuối cùng theo policy. |
| **Retention duration/rule** | Khoảng lưu hoặc quy tắc được phê duyệt | Theo retentionPolicyRef và các điều kiện áp dụng. |
| **Calculated due time** | Thời điểm dự kiến đến hạn theo trigger + rule | Mốc tính toán từ sự kiện đã xác thực. |
| **Disposition eligibility** | Có đủ điều kiện xóa/giảm/ẩn danh/chuyển archive không? | Đã đến hạn, không còn purpose/hold chặn. |
| **Disposition execution** | Tác vụ xử lý được thực hiện ở nguồn và đích liên quan | Purge, redaction, revoke, archive transform. |
| **Verification** | Có bằng chứng tác vụ hoàn tất trong phạm vi nào? | SoR, cache/index, export và bản sao được đối soát. |

Một record có thể đã đến hạn theo một policy nhưng **chưa đủ điều kiện xóa** vì còn một nghĩa vụ giữ hợp lệ hoặc legal hold. Ngược lại, một bản sao tạm phục vụ xử lý có thể cần được dọn ngay khi kết thúc tác vụ dù hồ sơ nguồn vẫn còn phải giữ.

## 2. Vì sao chọn sai trigger gây hậu quả nghiêm trọng?

| Sai lệch | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Xóa quá sớm** | Lấy lần đóng ticket đầu khi ticket được mở lại | Mất dữ liệu cần cho khiếu nại, xử lý tiếp hoặc nghĩa vụ. |
| **Giữ quá lâu** | Lấy archivedAt thay ngày hợp đồng kết thúc | Đổi kho lưu làm kéo dài thời hạn không có căn cứ. |
| **Giữ vô hạn** | Chỉ có updatedAt và mọi job đều sửa updatedAt | Đồng hồ không bao giờ đến hạn. |
| **Sai đối tượng** | Dùng ngày kết thúc đơn để xóa mọi hồ sơ tài khoản | Các record class/mục đích khác có thể chưa kết thúc. |
| **Sai múi giờ** | Tính theo ngày địa phương nhưng so sánh timestamp UTC tùy tiện | Xử lý sớm hoặc muộn ở ranh giới ngày. |
| **Hồi sinh dữ liệu cũ** | Restore snapshot mang trigger/expiry lỗi thời | Bản đã xóa hoặc được sửa có thể trở lại. |
| **Sai với nhiều mục đích** | Một policy hết hạn, policy khác còn hiệu lực | Xóa sớm phần hồ sơ còn nghĩa vụ hoặc giữ toàn bộ dữ liệu không cần. |
| **Không có bằng chứng** | Scheduler tự suy trigger từ file creation time | Không giải thích được vì sao hồ sơ bị xóa/giữ. |
| **Bỏ sót người nhận** | Xóa tại SoR nhưng vendor vẫn giữ file export | Hoàn thành giả và tiếp tục sử dụng dữ liệu cũ. |

Đánh giá retention trigger là hoạt động **vừa về dữ liệu vừa về nghiệp vụ**, cần chủ dữ liệu, nhóm vận hành và bên kiểm soát nghĩa vụ xác nhận. Người viết job không nên tự quyết định rằng createdAt luôn là mốc đúng vì nó dễ truy vấn.

## 3. Trigger khác thời điểm thu thập, update, archive và delete

Một tài sản có nhiều timestamp. Các timestamp này có thể liên quan nhưng **không thể dùng thay nhau**.

| Timestamp | Nó mô tả điều gì? | Có mặc định là trigger không? |
| --- | --- | --- |
| **createdAt** | Bản ghi được tạo ở hệ thống cụ thể | Không; chỉ đúng khi policy chọn sự kiện tạo. |
| **collectedAt** | Dữ liệu được thu nhận | Không; một số dữ liệu tạm có thể dùng, nhiều hồ sơ lại tính từ sự kiện khác. |
| **updatedAt** | Bản ghi/metadata có thay đổi | Không; audit, migration và cập nhật kỹ thuật có thể làm đổi. |
| **businessEventAt** | Sự kiện nghiệp vụ xảy ra | Có thể, nếu được định nghĩa và kiểm chứng. |
| **effectiveAt** | Thời điểm sự kiện có hiệu lực | Có thể khác lúc event được ghi vào queue. |
| **closedAt/completedAt** | Workflow kết thúc theo logic nghiệp vụ | Có thể là trigger nếu trạng thái kết thúc đủ điều kiện. |
| **archivedAt** | Dữ liệu được chuyển vào archive | Không mặc định; archive không khởi động lại thời hạn. |
| **copiedAt/exportedAt** | Một bản sao được tạo | Không mặc định cho hồ sơ nguồn; bản sao có thể có TTL riêng. |
| **lastAccessedAt** | Lần đọc cuối | Không mặc định kéo dài thời hạn; có thể bị lạm dụng để giữ vô hạn. |
| **policyAppliedAt** | Chính sách được gắn/thực thi | Không tự thay sự kiện nghiệp vụ. |
| **dueAt** | Ngày tính toán đến hạn | Là kết quả, không phải trigger ban đầu. |
| **deletedAt** | Tác vụ xóa hoặc bước xử lý đã xảy ra | Không dùng để chứng minh xóa mọi bản sao nếu chưa xác minh. |

**Timestamp có cùng giá trị trong một ca thử không có nghĩa chúng cùng ngữ nghĩa**. Khi hồ sơ chuyển kho sau nhiều tháng, archivedAt thường lớn hơn triggerAt; việc lấy mốc lớn hơn vì “an toàn” có thể giữ thêm dữ liệu ngoài thời hạn cần thiết.

## 4. Những kiểu retention trigger thường gặp

Các ví dụ dưới đây minh họa cách tư duy, **không ấn định thời hạn pháp lý cho bất kỳ nhóm dữ liệu hay khu vực pháp lý nào**.

| Loại dữ liệu/hồ sơ | Trigger có thể phù hợp | Cần làm rõ |
| --- | --- | --- |
| **Hồ sơ hỗ trợ** | Ticket được đóng cuối theo quy tắc nghiệp vụ | Nếu mở lại thì tính lại hay có sự kiện kết thúc riêng? |
| **Hồ sơ hợp đồng** | Hợp đồng chấm dứt có hiệu lực | Gia hạn, phụ lục và tranh chấp ảnh hưởng thế nào? |
| **Hồ sơ đơn hàng** | Giao dịch hoàn tất, thanh toán đối soát xong hoặc mốc được policy chọn | Đơn bị hủy, hoàn tiền và mở tranh chấp có vòng đời riêng không? |
| **Hồ sơ tài khoản** | Quan hệ tài khoản kết thúc hoặc yêu cầu được xử lý hợp lệ | Những hồ sơ giao dịch liên quan có nghĩa vụ độc lập không? |
| **Session và token tạm** | Phát hành, hết hiệu lực hoặc phiên kết thúc | Cần revoke ngay và dọn cache/refresh token ra sao? |
| **Form draft/file upload tạm** | Upload thành công, hủy hoặc hết thời gian nháp | Dọn staging khi lỗi/crash, không giữ nháp vô hạn. |
| **Log vận hành** | Event phát sinh hoặc kết thúc phiên/sự cố theo policy | Log security và debug có mục đích khác nhau. |
| **Bản ghi sự cố bảo mật** | Sự cố được đóng theo quy trình đã xác minh | Hold hoặc nghĩa vụ khác có thể còn hiệu lực. |
| **Dữ liệu marketing theo hoạt động cụ thể** | Mục đích/kênh không còn hiệu lực, hoặc mốc đã duyệt | Không nhầm lựa chọn liên hệ với quy tắc lưu mọi hồ sơ khách hàng. |
| **Báo cáo tổng hợp** | Kỳ báo cáo được chốt hoặc công bố chính thức | Sửa số liệu có tạo bản revision hay thay đổi retention clock? |
| **Dataset thử nghiệm** | Kết thúc thử nghiệm/đợt phát triển hoặc hết kỳ cấp phép | Không cho CI rerun tự gia hạn bản production copy. |
| **Dữ liệu được chia sẻ cho đối tác** | Tác vụ/assignment kết thúc hoặc điều kiện theo thỏa thuận được duyệt | Bên nhận có nghĩa vụ hồ sơ riêng và bản sao nào? |
| **Archive chuyên biệt** | Sự kiện vòng đời hồ sơ nguồn, không phải ngày chuyển storage | Cần hiểu record class và hold của từng object/version. |

Một hồ sơ có thể sinh nhiều bản dữ liệu với **trigger khác nhau**. Ví dụ yêu cầu hỗ trợ có nội dung ticket cần giữ theo hồ sơ, nhưng file OCR staging phục vụ xử lý chỉ cần tồn tại đến khi job hoàn tất hoặc hết thời gian xử lý tạm được cho phép.

## 5. Xây dựng trigger từ purpose và record class

Thiết kế retention trigger nên bắt đầu từ **mục đích giữ dữ liệu**, không từ cột có sẵn trong database.

### Quy trình necessity và trigger selection

1. **Xác định dữ liệu nào đang được giữ:** field, record, attachment, file export, index hay backup.
2. **Liệt kê mục đích còn hiệu lực:** vận hành, đối soát, nghĩa vụ hồ sơ, xử lý khiếu nại, kiểm toán hoặc mục đích khác đã duyệt.
3. **Chọn record class:** các hồ sơ có ngữ nghĩa và thời hạn khác nhau không nên áp chung.
4. **Xác định sự kiện kết thúc/khởi đầu có ý nghĩa:** vì sao sự kiện đó bắt đầu thời hạn?
5. **Phân biệt business trigger và technical event:** hoàn tất giao dịch khác với job archive chạy.
6. **Xác định owner và nguồn có thẩm quyền:** service nào quyết định sự kiện đã thực sự xảy ra?
7. **Định nghĩa ngoại lệ:** reopen, rollback, correction, hold, tranh chấp, dữ liệu cần giữ riêng.
8. **Xác định hành động khi đến hạn:** delete, redaction, aggregate, revoke, archive transform hoặc review.
9. **Định nghĩa cách đối soát bản sao:** cache, index, log, export, đối tác, backup, test.
10. **Ghi evidence và version:** trigger type, event reference, policy version, các điều kiện và người duyệt.

### Mẫu câu mô tả một retention trigger

“Đối với record class **SUPPORT_RESOLUTION_RECORD**, khi ticket chuyển sang **FINAL_CLOSED** theo workflow được phê duyệt và không còn trạng thái mở lại đang chờ, sự kiện **TICKET_FINAL_CLOSED** do support SoR phát hành, kèm effectiveAt và sourceRevision, làm trigger cho retentionPolicyRef của hồ sơ này. Những attachment phục vụ xử lý tạm và bản export có lifecycle riêng; hold hợp lệ được kiểm tra khi quyết định disposition.”

Mô tả như vậy dễ review hơn câu “giữ từ closedAt”, bởi cột closedAt không nói rõ **đóng nào là đóng cuối và ai xác nhận**.

## 6. Trigger đơn, trigger có điều kiện và trigger kết hợp

Không phải mọi sự kiện trong workflow đều tạo mốc hợp lệ.

| Kiểu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event-based** | Một event có thẩm quyền khởi động đồng hồ | ContractTerminatedEffective. |
| **Condition-based** | Nhiều điều kiện cùng phải thỏa | Đơn giao hoàn tất và đối soát đã đóng. |
| **Terminal-state trigger** | Chỉ khi state machine đạt trạng thái kết thúc hợp lệ | Ticket FINAL_CLOSED, không phải WAITING_FOR_CUSTOMER. |
| **Period-close trigger** | Một kỳ báo cáo/hồ sơ được chốt | AnnualReportApproved. |
| **Time-bound transient trigger** | Bản tạm được dọn theo TTL hoặc hết task | UploadCancelled, DraftExpired. |
| **Review trigger** | Sự kiện yêu cầu đánh giá lại chứ không tự đổi đồng hồ | LegalHoldReleased, NewRetentionPolicyApproved. |
| **Derived/child trigger** | Bản dẫn xuất theo vòng đời của bản nguồn hoặc mục đích riêng | Search index của ticket, OCR output của attachment. |

**Reopen** có thể làm cho một trigger trước đó không còn là mốc cuối phù hợp. Nhưng không nên xây quy tắc “bất kỳ cập nhật nào cũng reset retention”; phải xác định chỉ **sự kiện nghiệp vụ nào được phép thay đổi trigger occurrence**.

Khi nhiều điều kiện cùng tạo trigger, đừng dùng biểu thức mơ hồ như “lấy ngày lớn nhất” mà chưa chứng minh ý nghĩa. Ngày lớn nhất của hai điều kiện đôi khi chính là lúc hồ sơ đủ điều kiện bắt đầu tính, nhưng cũng có thể tạo kéo dài không hợp lệ nếu một điều kiện được cập nhật kỹ thuật liên tục.

## 7. Nguồn trigger có thẩm quyền và bằng chứng sự kiện

Một trigger quan trọng không nên chỉ dựa trên timestamp do client gửi hoặc metadata của file.

### Hồ sơ trigger tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| **triggerOccurrenceRef** | ID bất biến hoặc tham chiếu xác thực của lần xảy ra sự kiện. |
| **triggerType** | Tên sự kiện theo vocabulary được duyệt. |
| **sourceSystemRef** | System of Record hoặc nguồn được ủy quyền xác nhận sự kiện. |
| **recordRef/recordClass** | Đối tượng và loại hồ sơ được áp dụng. |
| **effectiveAt** | Mốc nghiệp vụ có hiệu lực, có quy tắc timezone rõ. |
| **observedAt/committedAt** | Khi nguồn ghi nhận/commit, hỗ trợ đánh giá sự kiện đến muộn. |
| **sourceRevision** | Phiên bản theo namespace được định nghĩa, chống ghi đè ngược. |
| **processingPurposeRef** | Mục đích cụ thể khiến trigger áp dụng. |
| **retentionPolicyRef/version** | Quy tắc dùng để tính hạn và quyết định xử lý. |
| **evidenceRef** | Bằng chứng sự kiện/approval, tránh copy toàn payload. |
| **supersedesRef/reason** | Lần trigger trước có bị thay thế hợp lệ không và vì sao. |
| **verifiedState** | VERIFIED, PENDING_REVIEW, INVALIDATED hay CONFLICTED. |

Event từ một producer được xác thực **chưa chắc đã đúng nghiệp vụ** nếu có lỗi logic hoặc nguồn khác đang là authority cho trạng thái đó. Với dữ liệu có thể gây tác động lớn, cần đối chiếu trạng thái SoR, authorization và policy trước disposition.

**Không lưu raw customer record trong retention registry chỉ để làm bằng chứng.** Metadata tham chiếu, revision, quyết định và kết quả kiểm chứng thường phù hợp hơn; chính registry cũng cần phân quyền, phân loại và retention.

## 8. Thời gian, timezone và quy tắc tính due date

Tính ngày đến hạn tưởng đơn giản nhưng dễ gây lỗi:

| Tình huống | Cần quy định rõ |
| --- | --- |
| **Thời điểm UTC** | Lưu instant trong hệ thống, có mốc hiệu lực được xác thực. |
| **Theo ngày lịch địa phương** | Timezone và ngày nào tính là ngày đầu/kết thúc? |
| **Tháng/năm lịch** | Phải xử lý tháng không có ngày tương ứng, năm nhuận. |
| **Daylight saving time** | “Một ngày lịch” khác “24 giờ” trong một số vùng. |
| **End-of-day** | Được xử lý bắt đầu từ đầu hay cuối ngày đến hạn? |
| **Event đến muộn** | Trigger effectiveAt trước ngày hệ thống nhận; không tự đổi sang receivedAt. |
| **Clock skew** | Không dùng đồng hồ client hoặc consumer như nguồn chính của trigger. |
| **Timezone khi migrate** | Không reset hoặc diễn giải lại trigger chỉ vì chuyển vùng lưu. |
| **Policy version thay đổi** | Có áp dụng cho hồ sơ cũ không? Phải theo quyết định hiệu lực đã duyệt. |

### Công thức khái niệm

~~~text
verifiedTrigger = trustedBusinessEvent.effectiveAt
retentionRule = approvedPolicy.resolve(recordClass, purpose, context)
calculatedDueAt = retentionRule.calendarAwareAdd(verifiedTrigger)

eligibleForDisposition =
    calculatedDueAt <= trustedNow
    AND allRequiredPurposesResolved
    AND noActiveApplicableHold
    AND scopeAndEvidenceVerified
~~~

**Không coi công thức trên là định nghĩa pháp lý chuẩn**. Một chính sách có thể cần tính theo “sau khi kết thúc năm tài chính”, “kết thúc quan hệ + kỳ hồ sơ”, hoặc quy tắc không biểu diễn bằng phép cộng timestamp đơn giản.

Nên sử dụng thư viện thời gian đã được kiểm chứng và bộ test boundary cases; tránh tự chuyển tháng thành 30 ngày hoặc một năm thành số giây cố định khi quy tắc là ngày lịch.

## 9. Policy decision: khi nào đồng hồ bắt đầu, dừng và cần review?

Không nên trộn **retention clock**, **legal hold** và **job scheduling** vào một timestamp duy nhất.

~~~mermaid
stateDiagram-v2
    [*] --> AWAITING_TRIGGER
    AWAITING_TRIGGER --> TRIGGER_RECORDED: Sự kiện có thẩm quyền
    TRIGGER_RECORDED --> TRIGGER_REVIEW: Thiếu evidence hoặc conflict
    TRIGGER_REVIEW --> TRIGGER_RECORDED: Được xác minh
    TRIGGER_RECORDED --> RETENTION_ACTIVE: Tính dueAt theo policy
    RETENTION_ACTIVE --> TRIGGER_REVIEW: Reopen/correction hợp lệ
    RETENTION_ACTIVE --> DUE_FOR_REVIEW: Đạt thời điểm dueAt
    DUE_FOR_REVIEW --> RETAINED_UNDER_HOLD: Có hold đúng phạm vi
    RETAINED_UNDER_HOLD --> DUE_FOR_REVIEW: Hold được gỡ, review lại
    DUE_FOR_REVIEW --> DISPOSITION_APPROVED: Không còn purpose/hold chặn
    DISPOSITION_APPROVED --> DISPOSITION_RUNNING: Job được ủy quyền
    DISPOSITION_RUNNING --> PARTIAL: Có bản sao chưa xử lý
    PARTIAL --> DISPOSITION_RUNNING: Retry và đối soát
    DISPOSITION_RUNNING --> VERIFIED_DISPOSED: Đích yêu cầu xác minh xong
    VERIFIED_DISPOSED --> [*]
~~~

Sơ đồ minh họa **hold làm hoãn xử lý khi đến hạn**. Nó không khẳng định mọi hold phải “tạm dừng đồng hồ” và cộng thêm thời gian hold vào dueAt. Cách điều chỉnh thời hạn khi có hold phải theo **nghĩa vụ và quy tắc được phê duyệt**; nhiều trường hợp đồng hồ vẫn đi qua dueAt nhưng tác vụ disposition bị chặn.

Nếu trigger chưa được xác minh, cần trạng thái **PENDING_REVIEW** có owner, hạn xử lý và giới hạn sử dụng an toàn, không được mặc định giữ vô hạn hoặc xóa tùy tiện.

## 10. Reopen, correction và các trigger thay thế

Trigger của một hồ sơ có thể cần được đánh giá lại vì một sự kiện nghiệp vụ mới.

### Ticket đóng rồi mở lại

~~~text
2026-11-02: TICKET_CREATED          (revision 1)
2026-11-05: TICKET_CLOSED           (revision 8)
2026-11-06: TICKET_REOPENED         (revision 9)
2026-11-09: TICKET_FINAL_CLOSED     (revision 15)

Nếu policy chọn final closure:
  - Closure revision 8 không còn là trigger hiện hành.
  - Final closure revision 15 có thể là trigger mới sau xác minh.
  - Không tự reset vì comment hoặc indexing vào ngày 10/11.
~~~

**Reopen không mặc nhiên reset mọi thời hạn.** Có trường hợp hồ sơ mở lại để sửa một lỗi kỹ thuật, trong khi nghĩa vụ của hồ sơ lịch sử đã có rule khác. Cần mô tả hành vi theo record class và purpose; không dùng status “OPEN” ở một hệ thống phụ làm căn cứ đơn phương.

### Trigger correction

Nếu nguồn xác nhận ngày chấm dứt hợp đồng thực tế là 20/11 thay vì 18/11:

1. Ghi **correction event** có reason, sourceRevision và authority.
2. Xác minh bản nào thuộc cùng trigger occurrence và policy.
3. Tính lại dueAt theo mốc hiệu lực sửa.
4. Gửi thay đổi đến scheduler/index/partner trong phạm vi cần thiết.
5. Đối soát tác vụ đang chờ, kể cả job đã chọn record dựa trên mốc cũ.
6. Giữ audit lịch sử theo mức cần thiết để giải thích sửa đổi, không dùng audit cũ làm trigger hiện hành.

Một correction đến sau khi đã purge có thể không cho phép khôi phục nội dung đã xóa. Đó là lý do cần kiểm tra dữ liệu/trigger từ nguồn có thẩm quyền và **recheck ngay trước bước không thể đảo ngược**.

## 11. Sự kiện đến muộn, đảo thứ tự và replay

Retention trigger đi qua event bus, CDC, batch hoặc API có thể bị trễ, lặp hoặc mất. Nếu scheduler chỉ nhìn thời điểm consumer nhận event, dueAt có thể bị sai.

| Lỗi luồng | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Late event** | Event kết thúc hợp đồng đến sau nhiều ngày | Sử dụng effectiveAt đã xác minh, không tự lấy receivedAt. |
| **Duplicate** | Event đóng ticket được gửi hai lần | Idempotency theo eventId/occurrenceRef. |
| **Out-of-order** | Reopen revision 9 đến trước close revision 8 | Kiểm tra source revision/state machine, tránh quay về trigger cũ. |
| **Missing event** | CDC bỏ sót FINAL_CLOSED | Gap detection, reconciler với SoR. |
| **Replay snapshot cũ** | Restore tạo lại trigger đã superseded | Versioned state/tombstone và restore reconciliation. |
| **Schema drift** | Producer đổi nghĩa closedAt | Schema contract, version và migration review. |
| **Cross-system timestamps** | Hai nguồn đưa ngày khác nhau | Authority registry và quy tắc giải quyết conflict. |

### Event envelope minh họa

~~~json
{
  "eventId": "evt-ticket-final-15",
  "eventType": "TICKET_FINAL_CLOSED",
  "schemaVersion": 2,
  "recordRef": "T-508",
  "recordClass": "SUPPORT_RESOLUTION_RECORD",
  "sourceSystemRef": "support-service",
  "sourceRevision": 15,
  "effectiveAt": "2026-11-09T10:00:00Z",
  "committedAt": "2026-11-09T10:00:05Z",
  "purposeRef": "SUPPORT_RESOLUTION_RECORDKEEPING",
  "evidenceRef": "support-state-transition-15",
  "previousTriggerRef": "ticket-closure-revision-8"
}
~~~

Không có email, phone hay raw customerMessage trong event vì retention scheduler thường chỉ cần **mã hồ sơ, loại sự kiện, revision và mốc hiệu lực**. Nếu event chứa trường nhạy cảm, cần chứng minh từng trường cần thiết cho mục đích và người nhận.

## 12. Một hồ sơ có nhiều purpose và retention rule

Một record có thể phục vụ nhiều mục đích với thời hạn/trigger khác nhau. Không nên dùng một rule duy nhất chỉ vì tất cả field cùng nằm trong một row hoặc file PDF.

### Ví dụ

| Phần dữ liệu | Purpose | Trigger minh họa | Hành động khi hết nhu cầu |
| --- | --- | --- | --- |
| Thông tin xử lý ticket | Giải quyết và kiểm tra chất lượng hỗ trợ | TICKET_FINAL_CLOSED | Giữ theo record rule, sau đó review/dispose. |
| Attachment tạm để OCR | Trích nội dung phục vụ xử lý | OCR_JOB_COMPLETED hoặc UPLOAD_CANCELLED | Dọn phần tạm theo policy riêng. |
| Contact channel snapshot | Phản hồi ticket đang hoạt động | RESPONSE_TASK_COMPLETED | Xóa snapshot nếu không còn purpose khác. |
| Metadata giao dịch cần chứng minh | Đối soát/nghĩa vụ | RECORD_OBLIGATION_TRIGGER theo quy tắc được duyệt | Giữ tập trường thật cần, tách phần dư. |
| Audit metadata tối thiểu | Truy vết thao tác | AUDIT_EVENT_OCCURRED hoặc event được policy chọn | Lưu metadata có hạn, không raw input. |
| Số liệu báo cáo tổng hợp | Thống kê vận hành | REPORT_PERIOD_APPROVED | Lưu chỉ số theo policy, tránh bản raw. |

### Tránh hai lỗi đối lập

**Lỗi A – Xóa toàn bộ khi một purpose kết thúc:** có thể xóa sớm trường/hồ sơ vẫn phải giữ cho nghĩa vụ độc lập. **Lỗi B – Giữ nguyên toàn bộ vì một nghĩa vụ còn hiệu lực:** có thể giữ thừa attachment, contact, free text và token không còn cần.

Thiết kế tốt phân biệt **retention obligation theo record class/field/tài sản dẫn xuất**, giảm nội dung cần giữ, và giới hạn quyền sử dụng theo purpose còn hợp lệ. Đối với tài sản không thể tách vật lý, cần review biện pháp phù hợp thay vì áp dụng bừa “thời hạn dài nhất cho mọi dữ liệu”.

## 13. Legal hold và ngoại lệ hợp lệ

**Legal hold** hoặc lệnh bảo toàn dữ liệu hợp lệ có thể chặn việc xóa một tập hồ sơ khi đã đến hạn theo chính sách thông thường. Tuy nhiên, hold cần được quản lý có phạm vi và không được trở thành lý do giữ mọi dữ liệu vô thời hạn.

| Thuộc tính hold | Cần ghi |
| --- | --- |
| **holdRef/authority** | Quyết định và người/cơ quan có thẩm quyền. |
| **scope** | Record, người liên quan, vụ việc, khoảng thời gian và loại dữ liệu nào? |
| **reason/legal basis review** | Căn cứ và mô tả phù hợp quy trình. |
| **effectiveFrom/status** | Hold đang active, pending hay đã released? |
| **reviewOwner/nextReview** | Người rà soát và mốc đánh giá lại. |
| **allowedAccess** | Ai có quyền xử lý/tra cứu trong thời gian hold? |
| **releaseDecisionRef** | Bằng chứng kết thúc hold và chính sách áp dụng lại. |

**Không tự xóa để lách hold hợp lệ.** Cũng không coi hold là quyền dùng dữ liệu để marketing, AI training hoặc mục đích khác. Trong thời gian bảo toàn, dữ liệu vẫn cần phân quyền, bảo mật, minimization đối với các bản phụ không thuộc hold và giám sát truy cập.

Khi hold được gỡ, cần **đánh giá lại điều kiện disposition**, không tự động xóa mà chưa kiểm tra các purpose/nghĩa vụ còn lại. Việc có cộng thêm thời gian giữ hay không phụ thuộc policy/luật cụ thể, không có công thức mặc định duy nhất.

## 14. Retention trigger và nhãn dữ liệu

**Classification label** mô tả đặc tính hoặc tác động khi dữ liệu bị tiết lộ, còn **retention trigger** mô tả một sự kiện vòng đời. Chúng liên kết ở enforcement nhưng không thay thế nhau.

| Data category/sensitivity | Tác động đến handling | Trigger cần đánh giá riêng |
| --- | --- | --- |
| CONTACT_DATA / CONFIDENTIAL | Quyền xem, masking, chia sẻ giới hạn | Contact snapshot hết nhu cầu; không lấy nhãn để định số ngày. |
| AUTH_SECRET / RESTRICTED | Hạn chế log/hiển thị, revoke/rotate | Token/session hết hiệu lực; bí mật lộ cần xử lý ngay. |
| TRANSACTION_DATA / CONFIDENTIAL | Phân quyền theo hồ sơ và mục đích | Giao dịch hoàn tất hoặc sự kiện hồ sơ được duyệt. |
| DOCUMENT_ATTACHMENT / RESTRICTED | Quét an toàn, quyền chặt, kiểm soát bản dẫn xuất | Tác vụ/điều kiện lưu hồ sơ liên quan. |
| AGGREGATE_METRICS / INTERNAL | Kiểm soát công bố và liên kết nhóm nhỏ | Kỳ báo cáo được chốt, mục đích thống kê kết thúc. |
| FREE_TEXT / sensitivity theo nội dung | Có thể chứa dữ liệu bất ngờ hoặc bí mật | Workflow nghiệp vụ và retention riêng cho raw/derived content. |

Không có quy tắc chung “RESTRICTED giữ lâu hơn CONFIDENTIAL”. Một token rất nhạy cảm có thể cần hết hiệu lực và bị loại nhanh; một hồ sơ giao dịch ít nhạy cảm hơn có thể phải lưu theo nghĩa vụ được xác định.

**Nhãn thay đổi** có thể yêu cầu cập nhật quyền, masking hoặc storage policy; nhưng không tự reset retention trigger. Nếu một thay đổi làm phát sinh nghĩa vụ hoặc purpose mới, cần review có căn cứ và ghi phiên bản quyết định.

## 15. Thiết kế policy-as-data cho trigger và disposition

Một policy có thể biểu diễn **loại hồ sơ, sự kiện nguồn, điều kiện xác minh, phương pháp tính hạn, hành động và các đích phải đối soát**. YAML dưới đây là mẫu logic phục vụ học tập, **không phải cấu hình chạy sẵn hoặc giá trị thời hạn pháp lý**.

~~~yaml
retentionGovernance:
  registryRef: RETENTION_POLICY_REGISTRY
  version: "2.0"
  ownerRole: data_governance
  requireApprovedPurpose: true
  requireAuthoritativeTrigger: true
  defaultUnknownAction: PENDING_REVIEW_AND_RESTRICT_USE

  rules:
    - ruleId: SUPPORT_RESOLUTION_RECORD
      recordClass: SUPPORT_RESOLUTION_RECORD
      purposeRef: SUPPORT_RESOLUTION_RECORDKEEPING
      authoritativeSourceRef: support-service
      triggerType: TICKET_FINAL_CLOSED
      triggerVerificationRef: VERIFIED_TERMINAL_TRANSITION
      reopenHandling: REQUIRE_TRIGGER_REASSESSMENT
      durationPolicyRef: APPROVED_SUPPORT_RETENTION
      calendarRuleRef: RETENTION_CALENDAR_RULES
      dispositionAction: REVIEW_THEN_DISPOSE
      copyLineageRef: SUPPORT_RECORD_COPIES

    - ruleId: TEMP_OCR_ARTIFACT
      recordClass: OCR_STAGING_DATA
      purposeRef: DOCUMENT_PROCESSING
      authoritativeSourceRef: document-processing-service
      triggerType: OCR_JOB_COMPLETED_OR_ABORTED
      durationPolicyRef: APPROVED_TEMP_ARTIFACT_TTL
      dispositionAction: DELETE_IF_ELIGIBLE
      copyLineageRef: OCR_TEMP_COPIES

    - ruleId: APPROVED_WEEKLY_METRICS
      recordClass: AGGREGATE_REPORT
      purposeRef: OPERATIONAL_REPORTING
      authoritativeSourceRef: reporting-service
      triggerType: REPORT_PERIOD_APPROVED
      durationPolicyRef: APPROVED_METRICS_RETENTION
      dispositionAction: REVIEW_THEN_DISPOSE
      copyLineageRef: APPROVED_METRIC_COPIES

  protection:
    labelVocabularyRef: DATA_LABELS@2.0
    accessPolicyRef: RETENTION_WORKER_ACCESS
    auditPolicyRef: RETENTION_AUDIT_METADATA_ONLY
    noRawPayloadLogging: true
    legalHoldRegistryRef: APPROVED_HOLD_REGISTRY

  execution:
    dryRunBeforeBulkDisposition: true
    verifyTriggerAgainstSoR: true
    recheckHoldImmediatelyBeforeAction: true
    useIdempotentJobs: true
    reconcileCopiesBeforeCompletion: true
    failOnUnknownPolicyVersion: true

  reviewTriggers:
    - new_record_class
    - changed_processing_purpose
    - new_retention_obligation
    - source_event_semantics_changed
    - new_downstream_copy
    - legal_hold_change
    - backup_restore
~~~

**durationPolicyRef** được dùng thay số ngày ví dụ để nhấn mạnh thời hạn phải đến từ quyết định có thẩm quyền. Một policy do product team tự đặt trong YAML không thay được đánh giá nghĩa vụ pháp lý và hồ sơ phê duyệt.

Nếu engine thật không hỗ trợ nhiều policy trên cùng record, cần mô hình hóa riêng **asset segments/derived records** hoặc quy trình review. Đừng âm thầm lấy rule dài nhất và tuyên bố mọi trường đều còn cần giữ.

## 16. Bản ghi trigger occurrence và due decision

Một trigger nên có **bằng chứng lịch sử**, còn dueAt là **giá trị có thể cần tính lại** nếu trigger hoặc policy thay đổi hợp lệ.

~~~yaml
retentionTriggerOccurrence:
  triggerRef: ticket-final-close-15
  recordRef: ticket-T508
  recordClass: SUPPORT_RESOLUTION_RECORD
  triggerType: TICKET_FINAL_CLOSED
  sourceRef: support-service
  sourceRevision: 15
  effectiveAt: "2026-11-09T10:00:00Z"
  committedAt: "2026-11-09T10:00:05Z"
  verifiedState: VERIFIED
  evidenceRef: support-state-transition-15
  supersedesRef: ticket-close-8

retentionDecision:
  decisionRef: ticket-T508-retention-2
  recordRef: ticket-T508
  purposeRef: SUPPORT_RESOLUTION_RECORDKEEPING
  ruleRef: SUPPORT_RESOLUTION_RECORD
  retentionPolicyRef: APPROVED_SUPPORT_RETENTION
  policyVersion: "2.0"
  triggerRef: ticket-final-close-15
  dueAtRef: CALCULATED_BY_APPROVED_POLICY
  holdEvaluationRef: HOLD_REVIEW_CURRENT
  dispositionState: NOT_DUE
  copyLineageRef: SUPPORT_RECORD_COPIES
~~~

Các ID và ngày trong ví dụ là giả định. Trong thực tế, trạng thái VERIFIED chỉ được dùng khi đã đối chiếu bằng chứng; dueAt phải được tính theo thời hạn thực và các quy tắc ngày lịch, không gán chuỗi mô tả vào cột thời gian.

### Tách immutable facts và current decisions

- **Trigger occurrence:** chứng cứ một sự kiện đã xảy ra và được xác minh.
- **Trigger correction/supersession:** chứng cứ vì sao một occurrence không còn dùng để tính hạn.
- **Current retention decision:** rule đang áp dụng, dueAt, hold, trạng thái disposition.
- **Execution evidence:** job nào đã xử lý, scope/đích nào được xác minh, ngoại lệ nào còn tồn tại.

Cấu trúc này hỗ trợ giải thích việc dueAt thay đổi mà không xóa lịch sử kiểm tra.

## 17. SQL minh họa tính các hồ sơ đến hạn

Ví dụ PostgreSQL dưới đây dùng **retention_interval đã được hệ thống policy phê duyệt** làm input nội bộ; không đọc khoảng thời gian tự khai từ client. Ví dụ chỉ áp dụng loại quy tắc có thể biểu diễn bằng timestamp + interval; với luật theo ngày lịch/kết thúc năm tài chính hoặc điều kiện khác, cần calculation engine phù hợp.

~~~sql
CREATE TABLE retention_decision (
    record_ref          text NOT NULL,
    purpose_ref         text NOT NULL,
    trigger_ref         text NOT NULL,
    trigger_at          timestamptz NOT NULL,
    policy_ref          text NOT NULL,
    policy_version      text NOT NULL,
    retention_interval  interval NOT NULL,
    due_at              timestamptz NOT NULL,
    decision_state      text NOT NULL,
    source_revision     bigint NOT NULL,
    PRIMARY KEY (record_ref, purpose_ref)
);

-- Chỉ là ứng viên đến hạn; đây chưa phải lệnh xóa.
SELECT
    d.record_ref,
    d.purpose_ref,
    d.trigger_ref,
    d.policy_ref,
    d.policy_version,
    d.due_at
FROM retention_decision AS d
WHERE d.decision_state = 'NOT_DUE'
  AND d.due_at <= CURRENT_TIMESTAMP;
~~~

### Vì sao câu truy vấn trên chưa đủ để xóa?

Nó chưa xác minh **trạng thái nguồn, hiệu lực policy, nhiều purpose, legal hold, quyền của worker, record class, bản sao, phiên bản mới hoặc correction vừa đến**. Một hệ thống production không nên chạy DELETE FROM source WHERE due_at <= now() trực tiếp từ bảng tổng hợp này.

Có thể dùng **candidate selection** trong scheduler, rồi chuyển sang **decision evaluator** có khả năng kiểm tra thẩm quyền và phạm vi. Việc lựa chọn job và việc xóa là hai bước tách biệt, vì dữ liệu có thể thay đổi giữa hai thời điểm.

### Sai lầm khi tính dueAt bằng SQL

~~~sql
-- CHỐNG MẪU: đếm từ lần cập nhật cuối, không chắc là trigger nghiệp vụ.
SELECT id
FROM support_ticket
WHERE updated_at < CURRENT_TIMESTAMP - INTERVAL '1 year';
~~~

Câu truy vấn chống mẫu minh họa cách dùng updatedAt mà không biết chính sách; **“1 year” ở đây hoàn toàn không phải thời hạn khuyến nghị**. Nó có thể xóa sớm ticket mở lại, hoặc giữ quá lâu ticket liên tục bị chạm bởi job indexing.

## 18. Pseudocode: kiểm tra eligibility ngay trước khi disposition

~~~text
function evaluateRetentionDisposition(recordRef, purposeRef, worker):
    assertAuthorizedRetentionWorker(worker)

    record = trustedSoR.getMetadataAndCurrentRevision(recordRef)
    if record is null:
        return recordSafeOutcome("SOURCE_NOT_FOUND_RECONCILE")

    policy = approvedRetentionRegistry.resolve(
        record.classification, record.recordClass, purposeRef
    )
    if policy is null or not policy.isApproved:
        markReview(recordRef, "UNKNOWN_RETENTION_POLICY")
        return

    trigger = trustedTriggerRegistry.getCurrentVerifiedOccurrence(
        recordRef, policy.triggerType, policy.sourceRef
    )
    if trigger is null or trigger.state != "VERIFIED":
        markReview(recordRef, "UNVERIFIED_TRIGGER")
        return

    if not trustedSoR.confirmsTriggerStillApplicable(
        recordRef, trigger.sourceRevision, policy.triggerCondition
    ):
        markReview(recordRef, "TRIGGER_STATE_CHANGED")
        return

    dueAt = trustedPolicyClock.calculateDueAt(
        trigger.effectiveAt, policy.calendarRuleRef, policy.durationRuleRef
    )
    if trustedClock.now() < dueAt:
        return recordSafeOutcome("NOT_DUE")

    applicableHolds = trustedHoldRegistry.getApplicableActiveHolds(recordRef)
    requiredPurposes = trustedPurposeRegistry.getValidRequirements(recordRef)
    decision = trustedDispositionPolicy.evaluate(
        record = record,
        purpose = purposeRef,
        dueAt = dueAt,
        holds = applicableHolds,
        remainingPurposes = requiredPurposes
    )

    if decision.status != "ELIGIBLE":
        recordSafeOutcome(decision.status)
        return

    authorization = requireApprovedDispositionDecision(decision)
    assertSourceRevisionPolicyAndHoldUnchanged(
        recordRef, record.revision, policy.version, authorization
    )

    operation = trustedDispositionService.runIdempotently(
        recordRef = recordRef,
        action = authorization.action,
        scope = authorization.scope,
        expectedRevision = record.revision
    )

    copies = trustedCopyReconciler.applyAndVerify(
        recordRef, authorization.action, policy.copyLineageRef
    )
    safeAuditWithoutPayload(
        recordRef, trigger.reference, policy.reference,
        operation.status, copies.status
    )
    if not copies.allRequiredTargetsVerified:
        markIncompleteAndScheduleReview(recordRef)
~~~

**Mã giả là khung tư duy**, không phải mã production hoàn chỉnh. Cần thiết kế race conditions, concurrency/transaction boundaries, object lock, immutable backups, quyền tenant, rate limits, retry, partial failure và sự kiện đồng thời. Quan trọng nhất là **không quyết định xóa chỉ bằng dueAt**, phải đánh giá lại nguồn/hold/other purposes ngay sát tác vụ.

## 19. Từ trigger đến disposition: pipeline có đối soát

~~~mermaid
flowchart TD
    A["SoR phát business event có version"] --> B["Trigger registry xác minh occurrence"]
    B --> C["Retention policy resolver theo recordClass/purpose"]
    C --> D["Tính dueAt có version và quy tắc thời gian"]
    D --> E["Candidate scheduler / dry-run"]
    E --> F["Kiểm tra lại SoR, policy, hold và purpose"]
    F --> G{"Eligible đúng phạm vi?"}
    G -->|Không hoặc chưa rõ| H["NOT_DUE / HOLD / PENDING_REVIEW"]
    G -->|Có| I["Approval + idempotent disposition"]
    I --> J["SoR và object versions"]
    I --> K["Cache, index, temporary copies"]
    I --> L["Exports, partner, analytics/test"]
    I --> M["Backup/restore lifecycle review"]
    J --> N["Reconciliation"]
    K --> N
    L --> N
    M --> N
    N --> O{"Đủ bằng chứng theo scope?"}
    O -->|Không| P["PARTIAL / FAILED + owner + retry"]
    O -->|Có| Q["VERIFIED_DISPOSED + audit metadata"]
~~~

**Quyền và dữ liệu có thể thay đổi giữa lúc chọn candidate và lúc chạy disposition**. Do đó scheduler không được gửi lệnh xóa chứa toàn payload, và worker phải kiểm tra **các điều kiện vẫn hợp lệ**. Idempotency giúp chạy lại không gây xử lý sai khi queue trả về trễ hoặc job crash.

Đối với xử lý hàng loạt, cần dry-run có danh sách tham chiếu, số lượng, record classes và policyRefs, phê duyệt phạm vi, giới hạn tốc độ, canary execution khi phù hợp và khả năng dừng khi phát hiện bất thường.

## 20. Trigger và các bản sao: nguồn, archive, cache, log, test

Một trigger có thể liên quan nhiều tài sản, nhưng **không nên truyền một ngày hết hạn như quy tắc xóa mù quáng** đến mọi đích.

| Bản dữ liệu | Quan hệ với trigger nguồn | Điều cần kiểm chứng |
| --- | --- | --- |
| **SoR** | Nơi giữ hồ sơ gốc và trạng thái nghiệp vụ | Trigger đúng, các purpose/hold còn hiệu lực. |
| **Archive** | Có thể được lưu theo sự kiện nghiệp vụ của hồ sơ | archivedAt không reset đồng hồ; xét object versions. |
| **Operational cache** | Bản phục vụ tác vụ ngắn | TTL/invalidation riêng; không giữ plaintext lâu bằng hồ sơ nguồn. |
| **Search index/OCR text** | Dẫn xuất từ hồ sơ/file | Xóa/giảm khi nguồn hết purpose; không lộ snippet cũ. |
| **Event queue/DLQ** | Bản tin chứa reference hoặc data | TTL/replay, không hồi sinh đối tượng đã xóa. |
| **Analytics extract** | Bản raw/aggregate theo mục đích báo cáo | Chỉ giữ trường cần; đánh giá trigger riêng nếu mục đích khác. |
| **CSV/export gửi đối tác** | Bản đã chia sẻ theo recipient/purpose | Quy trình disposition/correction theo hợp đồng và nghĩa vụ. |
| **Log/audit** | Metadata sự kiện và bằng chứng tối thiểu | Không log raw để chứng minh xóa; thời hạn riêng. |
| **Backup/snapshot** | Khôi phục trạng thái tại một thời điểm | Lịch luân chuyển, giới hạn xóa chọn lọc, restore reconciliation. |
| **Data test/training** | Bản mẫu hoặc dữ liệu dẫn xuất | Ưu tiên synthetic; nếu dùng thật có purpose/trigger/retention riêng. |

Ví dụ một hồ sơ hỗ trợ có trigger FINAL_CLOSED trong khi **OCR staging** có trigger OCR_JOB_COMPLETED. Nếu cả hai bị giữ theo cùng quy tắc dài hạn, dữ liệu thừa có thể bị giữ lâu; nếu cả hai bị xóa ngay sau OCR hoàn tất, hồ sơ hỗ trợ có thể mất thông tin cần cho nghiệp vụ. Phải tách **tài sản và purpose**.

### Propagation và proof

Một sự kiện disposition có thể chứa recordRef, decisionRef, action và sourceRevision; consumer xác nhận đã xử lý hoặc ghi ngoại lệ. Nếu bên thứ ba vẫn giữ bản nhận, cần phân biệt **đã gửi yêu cầu**, **đã nhận xác nhận** và **đã xác minh đủ bằng chứng**.

## 21. Restore và nguy cơ khởi động lại đồng hồ

Một database restore, data migration hoặc đổi object storage class có thể làm các cột createdAt/updatedAt mới hơn giá trị gốc. **Không để việc phục hồi tự tạo trigger mới**, trừ trường hợp nghiệp vụ và policy có quy định rõ.

### Quy trình restore an toàn

1. Xác định snapshot/backup có record, trigger occurrence, policy version và hold state nào.
2. Khôi phục vào vùng giới hạn quyền phù hợp với sensitivity của nội dung.
3. Tải **quyết định correction, revoke và deletion có thẩm quyền** phát sinh sau thời điểm snapshot.
4. Đồng bộ trigger registry và current decision theo version, không tin toàn bộ state đã restore là mới nhất.
5. Chặn index/API/export đưa các bản đã xử lý hợp lệ trở lại môi trường phục vụ.
6. Kiểm tra các job disposition đã hoàn tất hoặc đang PARTIAL, tránh chạy lại sai scope.
7. Xác minh trạng thái hold/phân quyền/retention hiện hành trước khi mở truy cập.
8. Ghi bằng chứng phục hồi, kiểm tra và xử lý dữ liệu tạm.

**Backup bất biến** có thể không hỗ trợ purge từng hồ sơ ngay. Khi đó phải ghi giới hạn, cách giới hạn truy cập, thời điểm snapshot hết vòng đời và quy trình kiểm tra sau restore; không tự tuyên bố toàn bộ byte đã biến mất.

## 22. Phân biệt trigger của retention với trigger của yêu cầu xóa

Khi một cá nhân yêu cầu xóa, hạn chế xử lý hoặc sửa dữ liệu, đó là **sự kiện cần thẩm định theo quy trình**; không nhất thiết là trigger tự động để xóa mọi hồ sơ liên quan.

### Ví dụ phân biệt

| Sự kiện | Không nên làm | Cần làm |
| --- | --- | --- |
| Người dùng gửi yêu cầu xóa | Xóa ngay mọi dữ liệu không xét nghĩa vụ | Xác minh người yêu cầu, phạm vi, căn cứ và ngoại lệ hợp lệ. |
| Người dùng rút quyền liên lạc một kênh | Tiếp tục gửi vì log vẫn còn data | Chặn sử dụng kênh ngoài mục đích được phép; xem bản sao liên quan. |
| Người dùng sửa thông tin liên hệ | Reset retention tất cả hồ sơ | Sửa SoR hiện hành, propagate correction, phân biệt hồ sơ lịch sử. |
| Đơn hàng hoàn tất | Xóa mọi record ở tài khoản | Phân loại record class, purpose và trigger tương ứng. |
| Legal hold được giải tỏa | Tự động xóa không kiểm tra gì thêm | Review các rule/nghĩa vụ còn lại trước disposition. |

**Một request có thể mở workflow xóa/khắc phục theo thời hạn xử lý riêng**, nhưng không nên trộn deadline xử lý request với đồng hồ retention của từng loại hồ sơ. Những nghĩa vụ và quyền cụ thể phải theo khuôn khổ pháp lý/hoạt động áp dụng, không bịa một hạn chung cho mọi tổ chức.

## 23. Kiểm soát trigger trong API, event và quyền truy cập

Một đối tượng có thể giả mạo trạng thái đóng hoặc timestamp để cố làm dữ liệu bị xóa. Vì thế retention trigger phải là **sự kiện nghiệp vụ có quyền tạo**, không phải một trường request khách hàng có thể tùy ý gán.

| Đường vào | Kiểm soát đề xuất |
| --- | --- |
| **User API** | Người dùng chỉ được thực hiện action được phân quyền; không được tự gửi finalClosedAt hoặc policyRef để tạo trigger. |
| **Service event** | Xác thực producer, validate schema/version, trust boundary và record ownership. |
| **Admin action** | Quyền riêng, lý do, approval và audit; không dùng admin override như đường vòng mặc định. |
| **Migration/backfill** | Kiểm tra source of truth, plan và replay semantics, không tự tạo retention extension. |
| **Partner callback** | Callback có thể là tín hiệu, không mặc nhiên là authority cuối cùng cho record class. |
| **Scheduler** | Chỉ chọn candidate, không cấp quyền xóa nếu evaluator chưa duyệt. |
| **Data pipeline/BI** | Không cho analyst sửa triggerAt ở SoR chỉ để kéo dài hoặc rút ngắn thời hạn. |
| **Restore job** | Không đưa snapshot cũ trở lại như current policy state mà không đối soát. |

**Sự kiện được nhận phải có nghĩa chính xác:** một webhook deliveryStatus=COMPLETED có thể là sự kiện của đối tác, nhưng SoR phải xác định liệu giao dịch đã kết thúc thật chưa, có còn quy trình trả hàng hoặc đối soát không và trigger nào được retention policy dùng.

## 24. Theo dõi, kiểm thử và chất lượng trigger

Đừng đánh giá thành công chỉ bằng số job xóa chạy đúng lịch. Cần chứng minh **trigger được chọn đúng, sự kiện có đủ bằng chứng và các bản sao đã được xử lý trong phạm vi cần thiết**.

### Chỉ số theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| **Trigger coverage** | Tỷ lệ asset/record class có trigger type, nguồn, owner, purpose và policy hợp lệ. |
| **Unverified trigger count** | Số hồ sơ chưa thể xác minh event/ref/effectiveAt. |
| **Trigger source conflict rate** | Số hồ sơ có nguồn hoặc version mâu thuẫn. |
| **Late/missing trigger events** | Sự kiện đến muộn, bỏ sót, lặp hoặc đảo thứ tự. |
| **Due calculation accuracy** | Kết quả theo calendar rules và policy version đã duyệt. |
| **Reopen/correction processing lag** | Thời gian cập nhật due decision sau sự kiện thay đổi. |
| **Due backlog** | Số hồ sơ đã đến hạn nhưng chưa xử lý, có lý do/owner. |
| **Hold scope review** | Số hold quá hạn review hoặc có phạm vi không rõ. |
| **Disposition eligibility mismatch** | Candidate được chọn sai vì policy/hold/purpose thay đổi. |
| **Copy reconciliation coverage** | Tỷ lệ đích SoR/index/export/partner/backup có kết quả rõ. |
| **Resurrection events** | Bản đã xóa xuất hiện lại sau replay/migration/restore. |
| **Data minimization outcome** | Số bản raw/attachment/cache không còn cần được loại đúng thời điểm. |

### Bộ kiểm thử đề xuất

1. **Đóng ticket lần đầu:** trigger chỉ ghi theo terminal-state policy đã phê duyệt.
2. **Mở lại ticket:** trigger cũ bị superseded/review theo quy tắc, không xóa sớm.
3. **Comment kỹ thuật sau khi đóng:** updatedAt đổi nhưng trigger không tự reset.
4. **Archive được tạo muộn:** archivedAt không làm kéo dài đồng hồ hồ sơ nguồn.
5. **Event đến muộn:** effectiveAt và revision được kiểm tra, không lấy receivedAt thay bừa.
6. **Event đảo thứ tự/trùng:** phiên bản cũ không làm dueAt quay ngược sai.
7. **Trigger thiếu evidence:** chuyển review, không tự xóa hoặc cấp quyền mới.
8. **Hai purpose khác thời hạn:** phần còn cần được giữ đúng, phần dư được giảm nếu chính sách cho phép.
9. **Hold có phạm vi:** chỉ chặn các asset thuộc scope, không kéo dài toàn bộ dataset.
10. **Hold được gỡ:** điều kiện disposition được đánh giá lại, không kết luận máy móc.
11. **Giờ địa phương và UTC:** kiểm tra ranh giới ngày, tháng, năm nhuận và DST nơi áp dụng.
12. **Change policy version:** tính lại khi được phép theo effective rules, không áp hồi tố tùy tiện.
13. **Source correction:** event mới thay trigger sau review, scheduler recheck trước purge.
14. **Xóa có version:** noncurrent object versions không bị bỏ sót khi phải xử lý.
15. **Query candidate chạy đồng thời với reopen:** không xóa khi điều kiện nguồn đã đổi.
16. **Job lỗi giữa chừng:** ghi PARTIAL, retry idempotent, không báo VERIFIED_DISPOSED.
17. **Export gửi đối tác:** theo dõi trạng thái bên nhận và ngoại lệ khi chưa xác minh.
18. **Backup restore:** không reset trigger hoặc hồi sinh hồ sơ đã xử lý hợp lệ.
19. **File OCR staging:** được dọn theo job trigger riêng, không giữ cùng hồ sơ nguồn.
20. **Log/test data:** không copy raw payload để kiểm tra; dùng synthetic và metadata an toàn.

Kiểm thử với thời gian giả định và dữ liệu tổng hợp nên dùng **fake clock, synthetic records và policy fixtures**. Không cần dùng hồ sơ thật để thử năm nhuận hoặc sự kiện đến muộn.

## 25. Bài tập tình huống: hồ sơ hỗ trợ đóng/mở lại và archive bị giữ quá hạn

Một doanh nghiệp có luồng:

~~~text
support-service:
  ticketRef, accountRef, customerMessage, status
  createdAt, updatedAt, closedAt, statusRevision

document-service:
  attachments, OCR staging, previews, thumbnail, search index

archive-service:
  copies entire closed ticket + attachments
  stores archivedAt, originalClosedAt
  objectVersioning = enabled

analytics:
  monthly raw CSV export, weekly aggregate report

partner:
  receives attachment for authorized review

backup-test:
  snapshots source/archive; test has last-month copy

retention-job:
  selects WHERE archivedAt + configuredDuration <= now()

timeline:
  2026-11-02 TICKET_CREATED
  2026-11-05 TICKET_CLOSED
  2026-11-06 TICKET_REOPENED
  2026-11-09 TICKET_FINAL_CLOSED
  2026-11-20 ARCHIVED
  2026-11-22 metadata indexed again

special condition:
  one attachment belongs to a separately approved hold
  some ticket data remains needed for approved recordkeeping
  OCR temp files have no business reason to remain long-term
~~~

Nhóm vận hành muốn thay truy vấn retention từ archivedAt sang updatedAt vì updatedAt “luôn mới nhất”. Nhóm bảo mật yêu cầu xem xét trigger, bản sao và nghĩa vụ trước khi cho phép job xóa.

### Nhiệm vụ

1. Chỉ ra vì sao **archivedAt, updatedAt và lần đóng đầu** không mặc nhiên là trigger phù hợp.
2. Đề xuất **trigger type, source of authority, occurrenceRef và event/version** cho hồ sơ ticket.
3. Phân biệt **vòng đời ticket chính, attachment bị hold, OCR staging và báo cáo aggregate**.
4. Thiết kế xử lý **reopen, correction và sự kiện đến muộn** mà không reset retention tùy tiện.
5. Nêu cách xử lý **hold có phạm vi**, bao gồm sau khi hold được dỡ.
6. Tạo **dry-run decision table** cho NOT_DUE, DUE, HOLD, REVIEW_REQUIRED, PARTIAL.
7. Thiết kế propagation cho archive versions, search index, CSV, partner, backup và test.
8. Chọn **test/metrics/evidence** để chứng minh không xóa sớm hoặc giữ thừa.

### Gợi ý lời giải

**Câu 1 – Chọn đúng sự kiện.** archivedAt là ngày chuyển kho, updatedAt có thể đổi khi index metadata, lần đóng đầu đã bị reopen. Nếu policy chọn final closure thì occurrence ngày 9/11 mới là ứng viên trigger, nhưng vẫn cần xác minh điều kiện/nghĩa vụ của hồ sơ.

**Câu 2 – Contract.** Dùng TICKET_FINAL_CLOSED từ support SoR, recordRef, eventId, sourceRevision, effectiveAt, evidenceRef và retentionPolicyRef. Consumer ghi version, chống old event và có PENDING_REVIEW khi thiếu xác minh.

**Câu 3 – Tách scope.** Hồ sơ ticket có retention class riêng; attachment thuộc hold được giữ đúng phạm vi; OCR staging cần cleanup theo job completion/cancellation; aggregate report có trigger theo kỳ báo cáo, không đồng nhất với ticket raw.

**Câu 4 – Reopen.** Event revision mới phải đánh giá lại trigger. Không coi mọi update là reopen hoặc reset. Sự kiện đến muộn dùng effectiveAt/sourceRevision đã xác minh; scheduler recheck ngay trước disposition.

**Câu 5 – Hold.** Chặn xóa đúng đối tượng thuộc hold hợp lệ, hạn chế truy cập và review theo mốc; khi dỡ hold, kiểm tra purpose khác rồi mới xử lý theo policy. Không lách cơ chế bảo toàn hoặc dùng hold để giữ toàn bộ unrelated attachments.

**Câu 6 – Dry-run.** Ghi recordRef, triggerRef, policyRef, dueAt, holdRef, remainingPurposeRefs, dispositionCandidate và decisionReason. Không tạo file báo cáo chứa toàn bộ customerMessage hoặc ảnh giấy tờ.

**Câu 7 – Bản sao.** Archive cần xét noncurrent versions; index/OCR/preview có TTL riêng; CSV export và đối tác phải theo dõi người nhận và bằng chứng; backup có hạn chế xóa chọn lọc và quy trình restore; test ưu tiên synthetic.

**Câu 8 – Kiểm chứng.** Test event đảo thứ tự, reopen, update metadata, DST/calendar, hold/release, record correction, cross-purpose, object versioning, partial deletion, restore và job retry. Theo dõi trigger coverage, due backlog, copy reconciliation, resurrection và số bản raw tạm quá hạn.

## 26. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đúng | Cách khắc phục |
| --- | --- | --- |
| Dùng createdAt cho mọi hồ sơ | Nhiều thời hạn bắt đầu sau khi quan hệ/tác vụ kết thúc | Trigger theo record class và mục đích. |
| Dùng updatedAt vì lúc nào cũng có | Cập nhật kỹ thuật làm kéo dài retention | Xác minh business event và sourceRevision. |
| Dùng archivedAt vì dữ liệu ở archive | Di chuyển storage không tự tạo lý do giữ thêm | Giữ trigger gốc và policy version. |
| Chỉ chọn ngày lớn nhất của nhiều event | Ngữ nghĩa điều kiện có thể khác | Định nghĩa terminal/compound trigger được duyệt. |
| Trigger vừa đến là xóa ngay | Còn purpose, hold, phiên bản hoặc correction | Eligibility evaluator và recheck trước purge. |
| Hold dừng đồng hồ và cộng thời gian tự động | Không phải luật/policy nào cũng quy định vậy | Tách dueAt và disposition-blocking hold. |
| Một thời hạn cho mọi field/file | Dữ liệu tạm và hồ sơ chính có mục đích khác | Separate record classes và derived assets. |
| Lấy nhãn RESTRICTED để chọn số năm | Label là mức bảo vệ, không phải thời hạn | Purpose/obligation/trigger-based retention. |
| Client khai finalClosedAt là đủ | Có thể giả mạo trigger hoặc tự tạo quyền xóa | SoR-authoritative event và permission checks. |
| Event nhận trễ thì dùng receivedAt | Có thể kéo dài hoặc tính sai retention clock | Dùng effectiveAt được xác minh. |
| Event v11 replay sau v12 vẫn ghi đè | Trigger hiện hành bị quay về cũ | Monotonic revision và idempotency. |
| Job truy vấn dueAt rồi DELETE trực tiếp | Race với reopen/hold và nhiều purpose | Re-evaluate + approval + expected revision. |
| Xóa object là xóa mọi version | Noncurrent versions, index và export còn | Copy lineage và version-aware verification. |
| Partner nhận yêu cầu xóa là đã xóa | Có thể chưa xử lý hoặc có ngoại lệ | Theo dõi receipt/evidence theo recipient. |
| Restore backup reset thời hạn | Làm dữ liệu cũ tồn tại lâu hoặc hồi sinh | Trigger registry và restore reconciliation. |
| UNKNOWN trigger nghĩa là giữ mãi | Không có owner/review, kéo dài dữ liệu thừa | PENDING_REVIEW có hạn và hạn chế sử dụng. |
| Dùng log raw để chứng minh disposition | Tạo thêm bản sao nhạy cảm | Audit metadata tham chiếu và outcome. |
| Thay policy version mà không kiểm tra hồi tố | Có thể xóa sớm hoặc kéo dài không có căn cứ | Effective-date/versioned decisions và review. |

## 27. Checklist tự đánh giá

- Tôi có phân biệt **trigger, retention duration, dueAt, eligibility, execution và verification**?
- Tôi biết **record class và purpose nào** áp dụng cho mỗi loại dữ liệu/bản sao?
- Trigger có dựa trên **sự kiện nghiệp vụ có thẩm quyền**, không mặc định createdAt/updatedAt/archivedAt?
- Có mô tả rõ **terminal state, reopen, correction và điều kiện trigger kết hợp**?
- Trigger occurrence có **eventId, sourceRef, revision, effectiveAt, evidenceRef và policyRef**?
- Tôi không tin **timestamp và purposeRef do client tự khai** để quyết định xóa?
- Có quy tắc ngày lịch, timezone, cuối kỳ, DST và năm nhuận theo policy?
- Tôi phân biệt **effectiveAt, committedAt, receivedAt và dueAt**?
- Có xử lý **late event, duplicate, out-of-order, missing event và replay**?
- Một asset có nhiều purpose được đánh giá **từng phần dữ liệu và từng obligation**, không giữ/xóa toàn bộ tùy tiện?
- Legal hold có **scope, owner, review và release process**, không phải cờ giữ vô thời hạn?
- Tôi biết **đến hạn chưa đồng nghĩa đủ quyền xóa**, và hold không mặc định reset đồng hồ?
- Disposition worker có **expected revision, policy version, recheck nguồn/hold và authorization**?
- Có dry-run, phê duyệt, idempotency, retry, trạng thái PARTIAL và đối soát?
- Data map bao gồm **SoR, archive/version, cache, index, OCR, queue, export, partner, backup và test**?
- Các bản dẫn xuất/tạm có **trigger và TTL riêng** khi purpose khác nguồn?
- Restore có ngăn **đổi trigger hoặc hồi sinh dữ liệu đã xử lý hợp lệ**?
- Metadata/audit có ghi **reason và outcome** mà không sao chép raw customer payload?
- Monitor có theo dõi **trigger coverage, due backlog, correction lag, hold scope, copy reconciliation**?
- Tôi có test **reopen, correction, DST, policy drift, multi-purpose, race, partial failure và restore**?
- Với luật/nghĩa vụ chưa rõ, tôi có chuyển **privacy/legal/data owner review** thay vì tự chọn thời hạn?
- Khi hết mục đích, tôi có chứng minh **phần dữ liệu không còn cần đã được xử lý trên mọi đích thuộc phạm vi**?

**Kết quả học tập mong đợi:** người học có thể chọn và xác minh retention trigger theo sự kiện nghiệp vụ, mục đích và loại hồ sơ; tính dueAt theo policy có version và quy tắc thời gian phù hợp; xử lý reopen, late events, legal hold và nhiều nghĩa vụ song song; triển khai disposition có phê duyệt, kiểm tra lại, audit và idempotency; đồng thời giảm dữ liệu thừa trên SoR, archive, log, cache, bản xuất, đối tác, backup và môi trường kiểm thử mà không xóa sớm hoặc giữ quá lâu ngoài căn cứ đã được phê duyệt.
