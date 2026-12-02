# Ghi nhận bằng chứng chia sẻ

Trong chương **Chia sẻ và tiết lộ dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, ghi nhận bằng chứng chia sẻ là khả năng **giải thích, đối chiếu và xác minh một hoạt động cung cấp dữ liệu cá nhân cho bên nhận**: vì sao chia sẻ, dữ liệu nào, cho ai, theo phạm vi nào, qua kênh nào, đã thực sự xảy ra tới đâu và việc gì cần thực hiện sau đó.

Ví dụ, một nền tảng học tập cần gửi danh sách học viên đủ điều kiện tới đơn vị in chứng chỉ. Sau sáu tháng, học viên hỏi: “Dữ liệu của tôi từng được chuyển cho ai?”. Một hợp đồng đã ký hoặc câu “chúng tôi có sử dụng nhà cung cấp in chứng chỉ” **không chứng minh một lô chứa dữ liệu cá nhân đó đã được gửi**. Ngược lại, giữ nguyên mọi file, payload và email chỉ để có bằng chứng có thể tạo **kho dữ liệu cá nhân thứ cấp** khó kiểm soát. Bài học hướng dẫn thiết kế bằng chứng **đủ mạnh nhưng tối thiểu**, gắn với Privacy by Design trong toàn vòng đời dữ liệu.

> **Nguyên tắc trung tâm:** Phê duyệt chia sẻ, chuẩn bị file, thử truyền, hệ thống đích chấp nhận, bên nhận xác nhận, người dùng mở và đối tác xóa là **những sự kiện khác nhau**. Bằng chứng chỉ hỗ trợ kết luận ở mức được xác minh; không được suy “đã nhận và xử lý đúng” chỉ từ một HTTP 200 hoặc thư trong hộp Sent.

Đây là mô hình thực hành kết nối **giới hạn mục đích, tối thiểu hóa, thông báo minh bạch, quyền của chủ thể, quản lý chia sẻ, lưu giữ/xóa và đánh giá tác động quyền riêng tư**. Các điều kiện pháp lý, quyền cụ thể, vai trò bên nhận, chuyển giao xuyên biên giới và thời hạn lưu bằng chứng **phụ thuộc luật áp dụng và bối cảnh**; bài không tự đặt quy tắc phổ quát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **bằng chứng chia sẻ** khác gì với hợp đồng, phiếu phê duyệt, danh mục hoạt động xử lý và log.
2. Phân biệt **requested, approved, prepared, attempted, accepted, acknowledged, accessed, failed, deleted** theo bằng chứng thực tế.
3. Thiết kế **sharing register** có mục đích, bên nhận, phạm vi, dữ liệu, thời điểm, quyết định, trạng thái và người chịu trách nhiệm.
4. Xác định bằng chứng cho **API, webhook, tệp, email, portal, SFTP, đối tác SaaS, AI và chia sẻ thủ công**.
5. Liên kết **phê duyệt → data contract → manifest → attempt → xác nhận → xử lý vòng đời**.
6. Áp dụng minimization để tránh **log nguyên dữ liệu cá nhân, token, file và email riêng tư** vào kho chứng cứ.
7. Hiểu khả năng và giới hạn của **checksum/hash, chữ ký, đồng hồ, correlation ID, append-only và biên nhận**.
8. Kiểm soát **retry, gửi trùng, thành công một phần, thiếu xác nhận, thay người nhận và chia sẻ tiếp**.
9. Sử dụng bằng chứng khi hỗ trợ **quyền được biết, truy cập, đính chính, xóa/hạn chế, DSAR và xử lý sự cố**.
10. Xây dựng **policy, YAML, mã giả, kịch bản kiểm thử, đối soát, KPI và checklist** cho từng hoạt động chia sẻ.

## 2. Chia sẻ, tiết lộ và chuyển dữ liệu

**Chia sẻ** là việc cung cấp hoặc cho phép một bên khác tiếp cận dữ liệu trong quan hệ và phạm vi xác định. **Tiết lộ** nhấn mạnh việc dữ liệu được làm cho bên khác biết hoặc có thể tiếp cận; định nghĩa pháp lý cụ thể có thể khác nhau.

Những hoạt động có thể cần quản trị bằng chứng:

- Chuyển danh sách chứng chỉ cho nhà cung cấp in ấn.
- Cho đối tác truy cập API tiến độ được phê duyệt.
- Gửi thông tin người học qua dịch vụ email, SMS hoặc hỗ trợ.
- Cấp quyền tới bucket, folder hoặc báo cáo có dữ liệu cá nhân.
- Chuyển dữ liệu giữa đơn vị trực thuộc hoặc công ty liên kết.
- Cung cấp thông tin theo yêu cầu hợp lệ của cơ quan có thẩm quyền.
- Trả bản sao dữ liệu cho chính chủ thể hoặc đại diện đủ thẩm quyền.
- Đưa dữ liệu cá nhân vào công cụ phân tích, AI hoặc nhà cung cấp bên ngoài.
- Tiết lộ sai phạm vi khi nhân viên gửi nhầm người hoặc cho xem không đúng quyền.

**Không phải mọi lời gọi giữa các microservice đều là một hoạt động chia sẻ pháp lý độc lập**; nhưng luồng kỹ thuật cần được kiểm kê và kiểm soát. Ngược lại, một thư mục có tên “internal” vẫn có thể thuộc bên nhận SaaS ngoài tổ chức. Phải nhìn **thực tế vai trò, mục đích, quyền và người nhận**, không chỉ tên hệ thống.

## 3. Bằng chứng chia sẻ không phải một loại tài liệu duy nhất

| Thành phần | Nó trả lời câu hỏi gì? | Giới hạn |
| --- | --- | --- |
| Chính sách chia sẻ | Khi nào, ai được quyết định và kiểm soát nào cần có? | Không chứng minh một lần truyền đã xảy ra. |
| Danh mục hoạt động xử lý | Dữ liệu được xử lý cho mục đích và nhóm nhận nào? | Thường không có chi tiết từng lần giao. |
| Hợp đồng với bên nhận | Nghĩa vụ và phạm vi đã cam kết là gì? | Hợp đồng không xác nhận đã gửi file. |
| Yêu cầu/phê duyệt | Ai đã xét duyệt phạm vi nào? | Có thể chưa thực thi. |
| Sharing register | Hoạt động và sự kiện liên quan được liên kết ra sao? | Cần đối chiếu nguồn chứng cứ. |
| Data contract | Những trường, người nhận và luồng nào được phép? | Không xác nhận payload thực tế đúng. |
| Manifest/bản kê | Một lô được chuẩn bị gồm phạm vi nào? | Không tự chứng minh đã đến đầu nhận. |
| Log truyền/ACK | Có attempt, phản hồi hoặc biên nhận nào? | Tùy nguồn, không tự chứng minh đọc hoặc xóa. |
| Audit truy cập | Tài khoản nào truy cập hệ thống/tệp lúc nào? | Không tự chứng minh mục đích thực tế. |
| Xác nhận xử lý/xóa | Bên nhận tuyên bố đã thực hiện hành động gì? | Có thể cần kiểm chứng độc lập. |

Một hệ thống giải trình tốt cần phân biệt **sự kiện được ghi**, **điều có thể kết luận**, **nguồn bằng chứng** và **những giới hạn chưa thể kiểm chứng**.

## 4. Câu hỏi căn bản phải trả lời được

Đối với một hoạt động chia sẻ có dữ liệu cá nhân, cần biết:

1. **Mục đích gì?** Kết quả nghiệp vụ và giới hạn của nó.
2. **Ai yêu cầu, ai phê duyệt, ai thực thi?**
3. **Bên nhận thực tế là ai?** Tổ chức, hệ thống, tài khoản và vai trò.
4. **Dữ liệu gì?** Loại, nguồn, trường, đối tượng, quy mô và độ chi tiết.
5. **Căn cứ/điều kiện nào** đã được xác định theo quy định áp dụng?
6. **Khi nào** có yêu cầu, quyết định, chuẩn bị, gửi, xác nhận?
7. **Qua đường nào**: API, file, SFTP, email, portal, webhook?
8. **Nơi nhận ở đâu?** Endpoint, workspace, vùng xử lý, đơn vị phụ khi liên quan.
9. **Kết quả gì?** Thành công, thất bại, một phần hay chưa xác định?
10. **Phạm vi và bảo vệ:** quyền, minimization, mã hóa, retention và người nhận phụ.
11. **Có gửi trùng hoặc chuyển tiếp** cần đối soát không?
12. **Dữ liệu sẽ kết thúc vòng đời thế nào?** Hết hạn, xóa/hoàn trả/hạn chế.
13. **Có sự cố, khiếu nại, yêu cầu quyền** hoặc hành động khắc phục không?
14. **Những nguồn nào** hỗ trợ các kết luận trên?

Mức chi tiết phải tương xứng với rủi ro. Không cần chép nguyên hồ sơ cá nhân vào mỗi dòng sharing register.

## 5. Vòng đời bằng chứng: từ quyết định tới đóng hoạt động

Một workflow tham khảo gồm:

1. **Requested:** đề xuất mục đích, dữ liệu và bên nhận.
2. **UnderReview:** kiểm tra nhu cầu, mục đích, điều kiện và rủi ro.
3. **ApprovedScoped:** quyết định phạm vi cụ thể, có hiệu lực và điều kiện.
4. **Prepared:** tạo lô dữ liệu, kiểm tra data contract và manifest.
5. **Attempted:** một lần thử gửi hoặc cấp quyền đã xảy ra.
6. **TransportAccepted:** cổng đích hoặc giao thức phản hồi đã chấp nhận.
7. **RecipientAcknowledged:** bên nhận xác nhận lô hoặc nội dung theo cơ chế phù hợp.
8. **AccessObserved:** có sự kiện truy cập trong hệ thống được quan sát, nếu cần.
9. **OutcomeReconciled:** đối soát các nguồn để xác định kết quả.
10. **Retention/Deletion:** quản lý sử dụng, bản sao, xóa, hoàn trả, ngoại lệ.
11. **Closed:** có kết luận, owner và bằng chứng trong phạm vi phù hợp.

**Một trạng thái không tự bao trùm những trạng thái sau.** File được chuẩn bị nhưng chưa phát không phải đã chuyển. Một gateway trả 202 có thể chỉ xếp hàng. Email đã gửi không tự nghĩa người nhận đã đọc. Xác nhận xóa từ đối tác là một sự kiện cần ghi **nguồn và phạm vi xác nhận**, không mặc định được kiểm toán độc lập.

## 6. Phân loại bằng chứng theo kênh

| Kênh | Bằng chứng có thể ghi | Không được suy quá mức |
| --- | --- | --- |
| API | Request ID, endpoint, schema, status, ACK. | HTTP 200 không chứng minh đã xử lý nghiệp vụ sau đó. |
| Webhook | Event ID, consumer, attempt, ack/retry. | ACK không chứng minh không có xử lý trùng. |
| SFTP | File ID, đường giao có kiểm soát, checksum, xác nhận. | Tệp hiện diện không tự nghĩa đối tác đã dùng đúng. |
| Email | Nhận gửi từ server, bounce/delivery nếu có. | Sent không nghĩa tới đúng cá nhân hay đã mở. |
| Portal | Công bố file, cấp quyền, sự kiện tải. | Download không chứng minh xóa sau mục đích. |
| Object storage | Version, ACL, upload, access logs. | Có quyền đọc không nghĩa chắc chắn đã đọc. |
| BI/SaaS | Export log, workspace/recipient, truy cập. | Tên “nội bộ” không quyết định vai trò pháp lý. |
| Cấp bản sao DSAR | Hồ sơ xác minh, phạm vi, kênh và delivery. | Không được tự coi mọi thông tin trong bản sao là của một chủ thể. |
| Biên bản thủ công | Người ký nhận, phạm vi, thời điểm, hình thức giao. | Không biết bản sao được xử lý tiếp thế nào nếu chưa có bằng chứng. |

### 6.1. Chia sẻ nội bộ cũng cần nguyên tắc

Một nhóm hỗ trợ có thể được biết trạng thái tài khoản để giải quyết ticket, nhưng không nhất thiết được thấy ghi chú nhạy cảm hoặc xuất nhiều người. Quy mô evidence nội bộ có thể theo mức rủi ro và policy riêng.

## 7. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm về bằng chứng |
| --- | --- |
| Business requester | Nêu mục đích, đối tượng, người nhận và kết quả cần. |
| Data owner | Xác nhận nguồn, trường, phạm vi và các hạn chế. |
| Privacy/Legal/DPO theo vai trò thực tế | Đánh giá điều kiện chia sẻ, minh bạch, quyền, vai trò pháp lý, PIA/DPIA khi liên quan. |
| Security | Kênh, IAM, toàn vẹn bằng chứng, chống sửa, điều tra. |
| Engineering/Data | Sinh manifest, ID, event, enforcement và kiểm thử. |
| Vendor management | Hợp đồng, bên xử lý phụ, thay đổi bên nhận và xác nhận. |
| Operations/SRE | Delivery, retry, storage, audit, retention và đối soát. |
| DSAR/Support | Tra cứu phù hợp cho yêu cầu quyền và bảo vệ bên thứ ba. |
| Approver | Quyết định có phạm vi và điều kiện trong thẩm quyền. |
| Recipient/Custodian | Xác nhận giao nhận và xử lý tiếp theo thỏa thuận khi cần. |

Với chia sẻ rủi ro cao, nên xem **phân tách người đề xuất, phê duyệt, thực thi và xác nhận**. Một bản ghi do chính người gửi đánh dấu “mọi bên đã xóa” không nhất thiết có cùng độ tin cậy với xác nhận từ bên nhận và bằng chứng kiểm tra.

## 8. Mục đích và điều kiện đi trước bằng chứng

Bằng chứng tốt không hợp thức hóa một hoạt động vốn thiếu điều kiện. Trước khi bật chia sẻ dữ liệu thật, cần xem:

- Mục đích đã được xác định đủ cụ thể chưa?
- Dữ liệu và nhóm chủ thể có cần thiết cho mục đích không?
- Mục đích mới có vượt phạm vi thu thập và thông báo trước đó không?
- Bên nhận có vai trò, quyền dùng tiếp và nghĩa vụ được xác định không?
- Căn cứ/điều kiện xử lý, thông báo, consent/lựa chọn khi áp dụng đã được đánh giá?
- Có bên nhận phụ hoặc chuyển giao xuyên khu vực cần rà soát?
- Dữ liệu nhạy cảm, trẻ em, suy diễn hoặc tác động đáng kể có đòi hỏi kiểm soát bổ sung?
- Hợp đồng, retention, xóa/hoàn trả và hỗ trợ quyền đã có?
- Phê duyệt và rủi ro còn lại do đúng thẩm quyền quyết định?
- Hệ thống có thể kiểm soát phạm vi và cung cấp evidence đáng tin?

Nếu chưa đủ thông tin, **đặt trạng thái chờ/hoãn và không xử lý ngoài phạm vi**, không tự ghi approved dựa trên một flag.

## 9. Sharing register là gì?

**Sharing register** là hồ sơ chỉ mục các hoạt động chia sẻ, cho phép truy vết từ một yêu cầu nghiệp vụ tới dữ liệu, bên nhận và sự kiện thực tế. Nó có thể lưu trong công cụ governance hoặc hệ thống audit; không bắt buộc là spreadsheet.

### 9.1. Nhóm trường nên có

| Nhóm | Trường tham khảo | Mục tiêu |
| --- | --- | --- |
| Nhận diện | sharing_id, request_id, batch_id, version. | Phân biệt lô, yêu cầu và lần gửi. |
| Mục đích | purpose_id, approval_ref, policy_version. | Truy ngược điều kiện và quyết định. |
| Chủ thể vận hành | business_owner, data_owner, service_id. | Quy trách nhiệm. |
| Bên nhận | recipient_id, recipient_role, destination_ref, config_version. | Biết ai/ở đâu thực sự được nhận. |
| Dữ liệu | dataset_id, schema_version, field_set_ref, subject_scope_ref. | Phạm vi được chuẩn bị/chia sẻ. |
| Độ lớn | record_count, distinct_subject_count nếu được xác minh. | Không nhầm số hàng với số người. |
| Thời gian | requested_at, prepared_at, sent_at, ack_at, observed_at. | Đối soát sự kiện theo nguồn. |
| Kết quả | event_type, attempt, status, ack_ref, partial/unknown. | Không gộp nhiều trạng thái thành success. |
| Toàn vẹn | manifest_id, digest_ref, algorithm_version. | Đối chiếu bản được gửi/nhận. |
| Vòng đời | retention_ref, deletion_ref, exception_ref, incident_ref. | Truy vết xử lý về sau. |

### 9.2. Dữ liệu nào không nên lưu mặc định?

- Bản gốc toàn bộ file hoặc request body.
- Danh sách họ tên, email và ghi chú riêng của mọi người nếu chỉ cần metadata.
- Mật khẩu, token, Authorization header, URL tải còn hiệu lực.
- Bản sao tài liệu nhạy cảm hoặc ảnh người dùng trong event audit.
- Thông tin người thứ ba không phục vụ giải trình.
- Các bản log debug không có owner và thời hạn.

**Audit là một hoạt động xử lý dữ liệu**, nên cũng phải tuân thủ minimization, phân quyền, thời hạn và các quyền liên quan.

## 10. Danh mục bên nhận và quản lý phiên bản

Tên đối tác trong hợp đồng không đủ nếu bên nhận có nhiều dịch vụ, endpoint, tài khoản hoặc nơi lưu.

### 10.1. Thuộc tính cần xác định

- Recipient ID ổn định và đơn vị pháp lý.
- Vai trò xử lý dữ liệu theo đánh giá thực tế.
- Mục đích và phạm vi được nhận.
- Hợp đồng/thỏa thuận, subprocessor và phiên bản.
- Endpoint, workspace, service account và vùng xử lý.
- Loại trường/dataset được phép.
- Retention, hỗ trợ quyền, sự cố và kênh liên hệ.
- Ngày bắt đầu/kết thúc hoặc tạm dừng.
- Lịch sử thay đổi cấu hình và người nhận thứ cấp.

### 10.2. Lịch sử không nên bị ghi đè

Nếu vendor đổi endpoint, record của lô cũ phải giữ liên kết tới **cấu hình lúc giao**. Không join mọi bản ghi quá khứ với cấu hình hiện tại rồi kết luận dữ liệu ngày xưa tới địa điểm mới.

### 10.3. Người nhận thực tế khác người nhận dự kiến

Một approval cho vendor A không đủ nếu file vô tình được gửi đến địa chỉ B. Sharing register cần phân biệt **approved_recipient** và **actual_destination**, và phát hiện sai lệch.

## 11. Data contract và manifest

**Data contract** định nghĩa bên nhận được phép nhận những trường và sự kiện nào. **Manifest** mô tả một lô cụ thể đã được chuẩn bị, theo schema và phạm vi thực tế.

Ví dụ đối tác in chứng chỉ có thể cần mã tham chiếu, tên hiển thị trên chứng chỉ, tên khóa và ngày cấp. Họ có thể **không cần** ghi chú hỗ trợ, lịch sử truy cập, điểm chi tiết hoặc nội dung bài tập.

### 11.1. Manifest nên chứa

- ID lô và phiên bản nội dung.
- Source dataset, thời kỳ và scope khóa/lớp.
- Schema/version, danh mục các trường thực tế.
- Tổng bản ghi, số tệp, số chủ thể nếu có cách tính đáng tin.
- Kết quả kiểm tra row/column-level scope.
- Đích và recipient version được phép.
- Hash/checksum, đối tượng được băm và thuật toán khi phù hợp.
- Liên kết tới file/payload có kiểm soát, không công khai secret.
- Thời điểm chuẩn bị và owner.

### 11.2. Prepared khác disclosed

Nếu file đã sinh đúng nhưng job gửi bị chặn, trạng thái **Prepared** không biến thành đã chia sẻ. Nếu một batch có ba attempt, cần ba sự kiện gửi riêng, kể cả chúng cùng tham chiếu một manifest.

### 11.3. Theo dõi membership một cách tối thiểu

Một yêu cầu quyền cá nhân có thể cần biết lô nào có dữ liệu của họ. Có thể tạo **bảng ánh xạ có phân quyền** hoặc query lại nguồn dữ liệu theo phạm vi. Không nhất thiết chép toàn bộ danh sách chủ thể vào mỗi dòng audit rộng quyền.

## 12. Ví dụ YAML cho một sharing evidence record

~~~yaml
sharing_evidence:
  sharing_id: SHARE-DEMO-009
  batch_id: CERT-DEMO-009
  event_version: 1
  event_type: transport_accepted
  status: accepted_by_gateway
  purpose:
    id: certificate_printing
    approved_version: requires_confirmation
  decision:
    request_id: REQUEST-DEMO-009
    approval_ref: APPROVAL-DEMO-009
    scope_verified_ref: authorization_check_demo
  actor:
    service_id: certificate_export_service
    owner: assigned_operations_owner
  recipient:
    expected_recipient_id: approved_print_vendor
    actual_destination_ref: protected_channel_01
    recipient_config_version: recipient_v1
    role_review_ref: pending_reference
  data:
    dataset_id: eligible_certificates
    schema_version: certificate_transfer_v1
    subject_scope_ref: approved_cohort_scope
    field_set_ref: certificate_fields_v1
    manifest_id: MANIFEST-DEMO-009
    record_count: 48
    distinct_subject_count: pending_verification
  integrity:
    algorithm: sha256
    digest_ref: digest_of_canonical_manifest
    canonicalization_version: v1
  transport:
    attempt_id: ATTEMPT-DEMO-01
    gateway_ack_ref: ACK-DEMO-009
    attempt_time_utc: "2026-11-30T03:00:00Z"
  lifecycle:
    recipient_retention_ref: contract_policy_reference
    evidence_retention_ref: audit_policy_reference
    deletion_confirmation: pending
  reconciliation:
    final_business_ack: pending
    incident_ref: null
~~~

**Đây là hồ sơ giả lập, không phải chứng cứ thật.** Giá trị pending cần được giải quyết hoặc giữ trạng thái chưa xác nhận. Một phản hồi của gateway chỉ chứng minh điều gateway đã xác nhận theo giao thức, **không tự chứng minh đối tác đã sử dụng hoặc xóa đúng**.

## 13. Mã định danh và truy vết hai chiều

Có thể phân biệt:

- **request_id:** nhu cầu và bên đề xuất.
- **approval_id:** quyết định/điều kiện.
- **sharing_id:** hoạt động chia sẻ.
- **batch_id:** nhóm dữ liệu được chuẩn bị.
- **manifest_id:** mô tả nội dung cụ thể.
- **attempt_id:** từng lần thử gửi.
- **ack_id:** xác nhận kỹ thuật/nghiệp vụ.
- **recipient_id:** bên nhận theo phiên bản.
- **incident_id:** sai lệch/sự cố.
- **deletion_ref:** hành động xử lý vòng đời.

### 13.1. Từ mục đích tới thực thi

Từ yêu cầu in chứng chỉ lớp X, tìm ra **quyết định, các batch đã tạo, số lần gửi, người nhận và kết luận cuối có nguồn**.

### 13.2. Từ file về quyết định

Khi tìm thấy một file trong bucket, phải xác định **nó thuộc batch và manifest nào, được tạo vì sao, ai có quyền và khi nào phải dọn**. Một file không có lineage là khoảng trống quản trị.

### 13.3. Từ một chủ thể tới danh sách bên nhận

Khi có yêu cầu quyền hợp lệ, hệ thống phải tra những hoạt động chứa dữ liệu liên quan qua **membership mapping có kiểm soát**. Không trả về toàn bộ danh sách học viên của batch để đáp ứng yêu cầu của một người.

## 14. Dấu thời gian và nguồn sự kiện

Các mốc khác nhau có ý nghĩa khác nhau:

- **requested_at:** nhận đề xuất.
- **approved_at:** phê duyệt phạm vi.
- **prepared_at:** hoàn thành manifest/file.
- **sent_at:** producer bắt đầu/hoàn tất thử gửi.
- **accepted_at:** hệ thống đích phản hồi chấp nhận.
- **acknowledged_at:** bên nhận xác nhận theo quy trình.
- **observed_at:** audit collector nhận record.
- **accessed_at:** truy cập trong phạm vi hệ thống quan sát.
- **deleted_at:** hành động xử lý ở nơi tương ứng.
- **closed_at:** quyết định đóng hồ sơ.

### 14.1. Thời gian sự kiện không phải thời gian ingest

Một event có thể vào audit chậm do queue. **Event time** và **ingestion time** cần phân biệt. Khi sắp xếp dấu vết, kết hợp **correlation ID, thứ tự nhân quả và nguồn thời gian**, không chỉ timestamp.

### 14.2. Timezone và clock skew

Nên dùng mốc có timezone/UTC và nguồn đồng hồ được quản lý. Một timestamp có mili giây không chứng minh đồng hồ chính xác đến mili giây hoặc dữ liệu không bị chỉnh sửa.

### 14.3. Chính xác về trạng thái

Nếu ACK đến muộn hoặc không đến, không nên tự thay **unknown** thành “không gửi”. Nếu hệ thống nhận báo lỗi sau khi đã lưu một phần, cần kết quả **partial** và kiểm tra dữ liệu thực tế.

## 15. Hash, checksum và chứng minh toàn vẹn

Một hash có thể giúp xác minh **chuỗi byte cụ thể** của file/manifest không đổi giữa các điểm, với giả định thuật toán phù hợp và nguồn đo đáng tin.

### 15.1. Điều hash hỗ trợ

Nếu producer và recipient tính hash cho cùng file và kết quả trùng, đó là bằng chứng hỗ trợ rằng **file được so sánh có cùng nội dung byte**. Không tự chứng minh **bên nhận được phép nhận, file chỉ chứa dữ liệu cần, hoặc đã được đọc/xóa đúng**.

### 15.2. Hash không tự xác thực nguồn

Một người có quyền sửa cả file và hash có thể thay cả hai. Nếu cần chống giả mạo, xem **chữ ký số, MAC, lưu trữ chống sửa trái phép, đối chiếu nguồn độc lập và phân quyền** tùy rủi ro.

### 15.3. Quy tắc canonicalization

Hai CSV chứa cùng dòng nhưng khác thứ tự cột, xuống dòng, encoding hoặc thứ tự record có thể có hash khác. Nếu dùng hash của **manifest logic**, phải định nghĩa phiên bản quy tắc về **schema, thứ tự, định dạng thời gian, null, Unicode và thuật toán chuẩn hóa**.

### 15.4. Không băm email để coi là ẩn danh

Hash định danh dễ đoán có thể bị dò bằng danh sách ứng viên. Một digest ổn định còn cho phép liên kết hoạt động. Khi cần membership an toàn, xem **keyed digest hoặc token theo phạm vi**, giữ khóa có kiểm soát, không tự tuyên bố dữ liệu đã ẩn danh.

## 16. Chống sửa trái phép và nguồn gốc bằng chứng

Bằng chứng phải có khả năng giải thích **ai đã tạo, hệ thống nào phát ra và việc sửa/xóa có được kiểm soát**.

### 16.1. Các lớp có thể cân nhắc

- Phân quyền ghi/xóa và least privilege cho kho audit.
- Append-only event log hoặc lưu trữ có chính sách immutability.
- Đồng bộ tới kho audit độc lập với producer.
- Chữ ký/MAC/hash chain khi mức rủi ro cần.
- Schema version, nguồn hệ thống và cấu hình tạo event.
- Event correction riêng thay vì âm thầm ghi đè lịch sử.
- Giám sát việc thay retention, xóa log và quyền quản trị.
- Đối soát định kỳ log phía gửi, cổng và phía nhận.
- Sao lưu/phục hồi bằng chứng phù hợp.

### 16.2. Immutability có giới hạn

Kho được quảng cáo “immutable” vẫn có thể phụ thuộc **quyền quản trị, thời hạn, khóa, version, khả năng phục hồi và hợp đồng dịch vụ**. Không tuyên bố chống sửa tuyệt đối khi chưa kiểm thử.

### 16.3. Toàn vẹn khác chính xác

Log hash chain không bị sửa có thể vẫn ghi sai do bug producer. Cần **xác minh logic và đối chiếu với dữ liệu nguồn**; integrity không thay thế accuracy.

## 17. Biên nhận và xác nhận bên nhận

Một biên nhận đáng dùng phải nêu **bên nào xác nhận điều gì về bản/lô nào, theo quy trình nào và tại thời điểm nào**.

### 17.1. Hai lớp xác nhận

**Transport ACK:** bên đích hoặc gateway chấp nhận message/file theo giao thức.

**Business ACK:** hệ thống nghiệp vụ xác nhận đã kiểm tra/nhận tập dữ liệu, có thể nêu số bản ghi hợp lệ, số bị từ chối hoặc kết quả khác.

Hai lớp **không đồng nghĩa**. HTTP 202 thường chỉ xác nhận chấp nhận xử lý, không chắc downstream đã lưu hoặc sử dụng.

### 17.2. Biên nhận thiếu hoặc mơ hồ

Ghi **ack_not_received** hoặc **pending_reconciliation**, kèm attempt ID và kế hoạch đối soát. Không mặc định “thành công” vì không thấy thông báo lỗi.

### 17.3. Xác thực nguồn biên nhận

Nếu sử dụng ACK để quyết định đã chia sẻ, phải biết ACK đến từ **bên nhận đã được đánh giá**, không từ một endpoint hay client bất kỳ. Cách xác thực/cam kết dữ liệu tùy mức rủi ro và kênh truyền.

## 18. Retry, gửi trùng và thành công một phần

Một lô có thể được gửi nhiều lần do timeout hoặc retry. Đừng ghi mỗi sự kiện gửi thành một lô dữ liệu hoàn toàn khác hoặc gộp mọi attempt để mất dấu vết.

### 18.1. Cấu trúc phân biệt

- **Sharing ID:** quyết định/hoạt động.
- **Batch ID:** nội dung được chuẩn bị.
- **Attempt ID:** từng lần gửi cụ thể.
- **Idempotency key:** cơ chế xử lý thao tác lặp khi hỗ trợ.
- **Recipient ACK:** phản hồi theo lần gửi hoặc batch.
- **Reconciliation result:** kết luận sau đối soát nhiều nguồn.

### 18.2. Timeout không đồng nghĩa không nhận

Producer timeout nhưng recipient có thể đã lưu dữ liệu. Trạng thái đúng có thể là **outcome_unknown**; cần đối soát với đích và kiểm soát retry tránh tạo thêm bản sao ngoài dự kiến.

### 18.3. Thành công một phần

Nếu 100 bản ghi được gửi nhưng chỉ 97 được chấp nhận, cần ghi **phạm vi thành công và thất bại**, không mặc định “100 người đã được chia sẻ” hoặc “không ai được chia sẻ”. Tách **record count** với **số chủ thể** nếu một người có nhiều bản ghi.


## 19. Ghi bằng chứng cho API và event streaming

Chia sẻ qua API hoặc event stream có thể tạo lượng giao dịch rất lớn. **Lưu nguyên payload cho mọi giao dịch** thường không cần thiết và có thể khiến hệ thống audit trở thành nguồn lộ dữ liệu.

### 19.1. Phân tầng mức chi tiết

- **Tầng chính sách:** bên nhận, mục đích, data contract, phiên bản và điều kiện xử lý.
- **Tầng lô/khoảng thời gian:** loại sự kiện, phạm vi dữ liệu, số lần, số bản ghi và kết quả đối soát.
- **Tầng giao dịch khi cần:** request/attempt ID, recipient endpoint, trạng thái, thời điểm và một manifest reference.
- **Tầng cá nhân có kiểm soát:** membership mapping để tra cứu người bị ảnh hưởng khi thực hiện quyền hoặc điều tra.

### 19.2. Kiểm soát tại producer và consumer

Producer nên xác minh **mục đích, quyền, trường và bên nhận** trước khi phát dữ liệu. Consumer chỉ nên xử lý theo **schema và mục đích đã được chấp nhận**. Bằng chứng cần liên kết hai phía khi cần, nhưng không tự tạo bản sao thông tin người học.

### 19.3. Event ID không nói tất cả

Một event có thể được phát, giữ trong queue, nhận bởi consumer, retry hoặc dead-letter. Mỗi hệ thống có thể hiểu “thành công” khác nhau; định nghĩa **producer committed**, **broker accepted**, **consumer acknowledged** và **business processed** trong hồ sơ.

### 19.4. Thêm consumer mới

Nếu một hệ thống AI mới đăng ký nhận luồng tiến độ, đó có thể là **bên nhận/mục đích mới**. Không tự xem event đã tồn tại là cho phép mọi consumer sử dụng. Cần review data contract, quyền, retention và record bằng chứng thay đổi.

### 19.5. Khả năng tra cứu cá nhân

Khi phải xác định dữ liệu học viên A có được phát cho consumer X, một bản báo cáo tổng số event **không tự đủ**. Có thể cần membership index có kiểm soát theo từng trường hợp, nhưng không nên tạo công cụ theo dõi hành vi cá nhân rộng hơn nhu cầu giải trình.

## 20. Ghi bằng chứng cho tệp, báo cáo và email

Một hoạt động gửi file có thể tạo nhiều loại bằng chứng: phê duyệt, manifest, file version, quyền lưu trữ, attempt, link delivery, download, biên nhận và quá trình xóa.

### 20.1. Tên file không nên chứa dữ liệu nhạy cảm

Tên file, đường dẫn và subject email có thể bị log hoặc hiển thị rộng. Không đặt tên theo **họ tên, email, tình trạng sức khỏe, token tải hoặc số giấy tờ** nếu không cần. Dùng mã tham chiếu trung tính đã có quyền và thời hạn.

### 20.2. File trong bucket chưa chắc đã được nhận

Upload vào vùng lưu chỉ chứng minh hệ thống đã đặt file ở đó nếu có bằng chứng phù hợp. Khi bên nhận cần tải từ portal, nên phân biệt **published**, **accessible**, **downloaded** và **acknowledged**.

### 20.3. Link được gửi không thay bản giao

Một link có thể bị thu hồi, hết hạn hoặc truy cập từ tài khoản không đủ quyền. Cần xác định **recipient, ACL, expiry, trạng thái tải và khả năng chuyển tiếp** phù hợp. Không lưu nguyên signed URL còn hiệu lực vào audit hoặc ticket rộng quyền.

### 20.4. Email có nhiều cấp kết quả

Một hệ thống gửi trả “accepted” có thể chỉ nghĩa SMTP/gateway nhận để tiếp tục xử lý. Delivery có thể fail hoặc bounce. Không suy **người thật đã mở/đọc hoặc xóa dữ liệu** từ trạng thái Sent.

### 20.5. CSV, XLSX và PDF

Manifest cần gắn đúng **file bytes hoặc canonical content** được thực tế phát hành, không chỉ tên và số dòng. Với bảng tính, kiểm tra trường ẩn, sheet ẩn, metadata và nội dung có thể thực thi như công thức khi cần. Với PDF, lưu ý metadata, text có thể trích và attachment.

### 20.6. Xuất file cho nhiều người

Nếu một file chứa dữ liệu 200 học viên được gửi tới 10 recipient, đây là **một phạm vi dữ liệu và nhiều bên nhận/lần giao**. Cần truy vết người nhận thật; không chỉ ghi một hàng “sent_to_staff” mơ hồ.

## 21. Chia sẻ qua quyền truy cập thay vì gửi bản sao

Một tổ chức có thể cấp quyền tới **dashboard, folder, bucket, portal hoặc bảng BI** thay vì gửi dữ liệu.

### 21.1. Cấp quyền và truy cập là hai sự kiện

- **Grant:** quyền được cấp cho actor/group.
- **Permission effective:** quyền thực sự áp dụng trong hệ thống.
- **Access observed:** truy cập được ghi nhận.
- **Export/download:** dữ liệu được sao chép ra ngoài điểm kiểm soát.
- **Revoke:** quyền tiếp tục bị thu hồi.
- **Existing copies:** bản đã tải có thể vẫn tồn tại.

### 21.2. Chia sẻ theo group động

Khi quyền cấp cho group, thành viên có thể thay đổi. Bằng chứng cần xem **group membership theo thời điểm** hoặc có cách đối chiếu lịch sử, không mặc định danh sách thành viên hôm nay đại diện chính xác danh sách đã có quyền tháng trước.

### 21.3. Cảnh báo “link công khai”

Nếu báo cáo có dữ liệu cá nhân được đặt ở chế độ ai có link cũng truy cập, việc **mở khả năng tiếp cận** có thể là vấn đề ngay cả trước khi thấy event tải. Cần kiểm tra cấu hình và khả năng đã được tiếp cận, tránh kết luận “chưa lộ vì chưa ai tải” khi log thiếu hoặc không bao phủ.

### 21.4. Revoke có giới hạn

Thu hồi ACL/link giúp hạn chế truy cập trong tương lai; nó **không tự xóa file đã tải, email đã forward hoặc bản sao tại recipient**. Bằng chứng cần nói đúng hai phạm vi.

## 22. Bên nhận, subprocessor và chia sẻ tiếp

Một đối tác có thể có **bên xử lý phụ, đối tác giao nhận, nhà cung cấp cloud hoặc hệ thống phân tích khác**. Tùy luật và quan hệ, tổ chức có thể cần quản trị việc chia sẻ tiếp.

### 22.1. Câu hỏi cần ghi nhận

1. Bên nhận ban đầu là ai và vai trò gì?
2. Họ được dùng dữ liệu cho **mục đích cụ thể nào**?
3. Có chuyển tới bên xử lý phụ hoặc đơn vị khác không?
4. Bên thứ cấp nhận những trường nào, tại nơi nào?
5. Thay đổi subprocessor/region có trigger review không?
6. Việc chia sẻ tiếp có thông báo/phê duyệt theo hợp đồng hoặc luật áp dụng không?
7. Quyền của chủ thể và yêu cầu xóa/đính chính có đi theo luồng cần thiết không?
8. Có bằng chứng về thông tin, cam kết, kiểm toán hoặc xác nhận của bên nhận không?

### 22.2. Cam kết khác quan sát

Một điều khoản “không chia sẻ tiếp” là **cam kết**; không phải bằng chứng kỹ thuật rằng không có hệ thống phụ nào nhận. Khi mức rủi ro cao, có thể cần đánh giá cấu hình, đối chiếu danh sách subprocessor, báo cáo định kỳ hoặc kiểm toán phù hợp.

### 22.3. Phiên bản lịch sử

Nếu một vendor đổi công ty pháp lý, endpoint hoặc vùng xử lý sau sáu tháng, hồ sơ cũ cần liên kết tới **recipient version tại thời điểm chia sẻ**. Không sửa lịch sử thành cấu hình mới.

### 22.4. Chuyển giao xuyên biên giới

Vùng lưu/nhận có thể tác động điều kiện xử lý và nghĩa vụ chuyển giao. Sharing register nên có dữ liệu giúp xác định luồng nhưng **không tự kết luận hợp pháp chỉ bằng mã quốc gia hoặc một checkbox**; kết luận phải từ đánh giá có thẩm quyền.

## 23. Minh bạch, consent và các lựa chọn của chủ thể

### 23.1. Quyền được biết

Thông báo minh bạch cần phản ánh **hoạt động và nhóm bên nhận thực tế** theo nghĩa vụ áp dụng. Sharing register giúp tra soát điều đã xảy ra nhưng không thay thế việc thông tin đúng thời điểm hoặc nội dung cần thiết.

### 23.2. Consent khi áp dụng

Nếu một mục đích cụ thể dựa trên consent hợp lệ, bằng chứng có thể cần liên kết tới:

- Mục đích và version được giải thích.
- Bản lựa chọn/consent được áp dụng trong thời điểm.
- Trạng thái đồng ý/từ chối/rút lại khi liên quan.
- Thời điểm thay đổi trạng thái.
- Bằng chứng hệ thống thực thi điều kiện trước khi chia sẻ.

Không dùng cờ **consent=true** chung cho mọi mục đích. Cũng **không mặc định mọi hoạt động chia sẻ phải dựa vào consent**; các điều kiện xử lý tùy bối cảnh và luật.

### 23.3. Phản đối hoặc hạn chế xử lý

Nếu một chủ thể có quyền phản đối/hạn chế trong hoạt động cụ thể, hệ thống phải xem cách **ngăn hoạt động tiếp tục, ghi nhận thay đổi và xử lý các bên nhận đã có** theo quyết định được phê duyệt.

### 23.4. Lưu version của thông báo

Khi cần đối chiếu, có thể liên kết **notice_version, locale và phạm vi áp dụng** tại thời điểm xử lý. Không tự suy bản thông báo hiện tại đã được tất cả người dùng trước đó nhìn thấy.

### 23.5. Người nhận dữ liệu không chỉ là “nhóm chung chung”

Khi trả lời yêu cầu quyền, mức độ chi tiết về bên nhận hoặc nhóm bên nhận phải theo luật và hoàn cảnh. Metadata nội bộ không nên bị công bố nguyên nếu chứa bí mật vận hành hoặc thông tin người thứ ba không cần thiết; cần **trình bày chính xác, dễ hiểu và đúng phạm vi**.

## 24. Dùng bằng chứng để xử lý quyền chủ thể (DSAR)

Một học viên yêu cầu biết dữ liệu tiến độ/chứng chỉ của mình đã được chia sẻ với những bên nào trong một giai đoạn.

### Bước 1 — Xác minh danh tính và thẩm quyền tương xứng

Dùng phiên xác thực đáng tin khi phù hợp, kiểm tra đại diện/ủy quyền nếu có; tránh thu giấy tờ bổ sung quá mức.

### Bước 2 — Xác định các định danh và bản ghi liên quan

Tìm đúng subject ID, các alias và thông tin đã thay đổi. Không ghép nhầm người bằng tên hoặc email trùng.

### Bước 3 — Tra các lô và hoạt động chia sẻ

Dùng membership mapping hoặc dữ liệu nguồn có kiểm soát để tìm **batch thực sự chứa dữ liệu của người yêu cầu**, không chỉ liệt kê đối tác ký hợp đồng.

### Bước 4 — Phân biệt trạng thái

Ghi rõ lô nào chỉ **được phê duyệt**, lô nào **đã gửi**, lô nào **chưa xác định kết quả**, lô nào có **ACK của bên nhận**. Không suy mọi dữ liệu trong dataset rộng đều đã được chuyển.

### Bước 5 — Xem phạm vi quyền và ngoại lệ

DSAR/Privacy team xác định nội dung phải cung cấp, giới hạn và bảo vệ dữ liệu người thứ ba theo luật áp dụng. Không gửi nguyên manifest nhiều người hoặc raw audit log cho một người.

### Bước 6 — Trả lời bằng kênh được bảo vệ

Ghi thời điểm, phạm vi tra soát, nguồn, mức chắc chắn và thông tin đã cung cấp. Nếu bằng chứng thiếu, **nói rõ phần chưa thể xác minh**.

### Bước 7 — Thực hiện hành động tiếp theo nếu cần

Khi yêu cầu đính chính, xóa, hạn chế hoặc liên quan quyền khác, dùng danh sách bên nhận để xác định việc cần thông báo/xử lý trong phạm vi pháp luật và hợp đồng áp dụng.

**Bằng chứng phục vụ DSAR là mục đích chính đáng để thiết kế traceability, nhưng không cho phép mở quyền truy cập kho audit cho mọi nhân viên.**

## 25. Đính chính, xóa, hạn chế và xác nhận bên nhận

### 25.1. Đính chính

Nếu tên trên chứng chỉ của học viên được sửa, tổ chức cần biết **đối tác nào đã nhận phiên bản cũ**, từ đó xác định có cần gửi bản sửa, thu hồi hoặc hạn chế sử dụng không.

### 25.2. Xóa/hạn chế

Một yêu cầu có căn cứ có thể ảnh hưởng dữ liệu ở bên nhận và các bản sao. Bằng chứng nên ghi:

- Yêu cầu hoặc decision ID.
- Những recipient/batch nằm trong phạm vi.
- Thông báo/lệnh hoặc yêu cầu xử lý gửi cho bên nhận khi cần.
- Xác nhận đã nhận yêu cầu.
- Kết quả bên nhận báo thực hiện và thời điểm.
- Ngoại lệ, dữ liệu giữ lại hợp lệ, phần chưa thể kiểm chứng.
- Owner và lịch theo dõi những mục đang chờ.

### 25.3. Không nhầm “đã yêu cầu xóa” với “đã xóa”

Một API delete trả Accepted có thể chỉ nghĩa job đã được xếp hàng. Biên nhận xóa từ đối tác có thể mới là **lời xác nhận**, chưa chứng minh mọi backup hoặc bản xuất phụ được xử lý. Ghi trạng thái đúng, đối soát khi cần.

### 25.4. Xử lý audit liên quan tới quyền xóa

Bằng chứng có thể phải được giữ cho mục đích pháp lý/quản trị nhất định nhưng cũng có thể chứa dữ liệu cá nhân. Cần đánh giá **căn cứ giữ, loại metadata, retention, phân quyền, khả năng giảm định danh và ngoại lệ**; không mặc định “mọi audit log luôn được giữ vĩnh viễn”.

## 26. Retention của dữ liệu chia sẻ và retention của bằng chứng

Đây là **hai đối tượng vòng đời** có thể có mục đích và lịch giữ khác nhau.

| Đối tượng | Câu hỏi quản trị | Ví dụ xử lý |
| --- | --- | --- |
| Dữ liệu nguồn | Còn cần cho dịch vụ học tập không? | Theo retention nghiệp vụ và nghĩa vụ áp dụng. |
| File tạm khi xuất | Có cần sau khi giao thành công không? | TTL/cleanup theo thiết kế được duyệt. |
| File/bản sao tại recipient | Giữ đến khi nào, cho mục đích gì? | Theo thỏa thuận/điều kiện và xác minh khi cần. |
| Dữ liệu phái sinh | Có được tạo và giữ từ file chia sẻ? | Đánh giá mục đích, lineage và quyền. |
| Manifest và metadata audit | Cần để giải trình hoặc đối soát bao lâu? | Lịch chứng cứ riêng, tối thiểu dữ liệu. |
| Bằng chứng chi tiết được giữ đặc biệt | Có phục vụ điều tra/ngoại lệ hợp lệ? | Phân quyền hẹp, owner và thời hạn kiểm tra. |
| Backup | Khi restore có thể tái xuất hiện thông tin? | Chính sách phục hồi và tái áp dụng trạng thái. |
| Biên nhận/xác nhận bên nhận | Chứng minh điều gì và giữ bao lâu? | Chỉ các trường/bản cần theo chính sách. |

### 26.1. Không đặt thời hạn chung từ ví dụ

Bài không quy định phải giữ chứng cứ 90 ngày, 3 năm hay một số cố định. Thời hạn cần căn cứ **mục đích, nghĩa vụ, thời hiệu, rủi ro, quy trình và luật áp dụng**, có người phê duyệt.

### 26.2. Xóa nhầm chứng cứ quá sớm

Nếu xóa manifest trước khi hoàn thành đối soát hoặc giải quyết quyền hợp lệ, tổ chức có thể mất khả năng chứng minh phạm vi chia sẻ. Cần quản lý **lịch giữ chứng cứ có mục đích**, không đơn giản gắn TTL ngắn nhất cho mọi trường.

### 26.3. Giữ quá lâu gây rủi ro riêng

Nếu mọi audit event lưu full payload vô hạn, các bản sao trở thành mục tiêu tấn công và cản trở xử lý quyền. Ưu tiên **metadata đủ dùng và cơ chế xóa/hạn chế phù hợp**.

### 26.4. Retention khi đóng một quan hệ nhà cung cấp

Hết hợp đồng không tự có nghĩa mọi dữ liệu và chứng cứ ở bên nhận biến mất. Cần xem **quy trình return/delete, ngoại lệ, chứng nhận, bản sao và trạng thái đối soát**.

## 27. Phát hiện sai phạm vi và quản lý ngoại lệ

Bằng chứng không chỉ ghi các giao dịch thành công. **Sự kiện bị chặn và sai lệch** có thể là dữ liệu quan trọng để chứng minh kiểm soát hoạt động.

### 27.1. Những dấu hiệu cần đối chiếu

- Bên nhận thực tế khác approval.
- File chứa thêm cột ngoài data contract.
- Số bản ghi vượt phạm vi dự kiến.
- Scope gồm tenant/lớp không được duyệt.
- SDK/vendor tự thu hoặc chuyển thêm dữ liệu.
- Destination đổi sau khi approval cũ.
- ACK thiếu, sai batch hoặc trùng.
- File được công bố với ACL rộng hơn dự kiến.
- Trạng thái consent/quyền hiện hành không phù hợp với hoạt động cần điều kiện đó.
- Lô bị gửi sau khi mục đích đã suspended.
- Yêu cầu xóa gửi tới recipient nhưng không có phản hồi.

### 27.2. Status của ngoại lệ

Một danh mục có thể gồm **Detected, Triaged, Contained, UnderReview, Remediating, Reconciled, Closed**; tên chính xác tùy tổ chức. Mỗi trạng thái cần **owner, thời điểm, phạm vi, bằng chứng và bước tiếp**.

### 27.3. Không sửa sổ để “khớp” hoạt động sai

Nếu phát hiện file đã gửi tới recipient ngoài phạm vi, không chỉ thêm recipient vào hợp đồng hoặc register rồi đánh dấu success. Cần đánh giá **tính phù hợp, tác động, nghĩa vụ, xử lý bản sao và nguyên nhân**, sau đó lưu correction record có truy vết.

### 27.4. Sự kiện bị chặn cũng phải tối thiểu

Một request bị policy từ chối có thể ghi mã loại lỗi, actor/service, mục đích và field-set reference; **không log nguyên nội dung dữ liệu nhạy cảm bị từ chối**.

## 28. Bằng chứng khi xảy ra sự cố tiết lộ

Ví dụ, một nhân viên gửi file chứng chỉ của khóa A sang nhóm email rộng thay vì đối tác được duyệt. Bằng chứng cần giúp xác định **phạm vi thực tế**, không chỉ ghi “sent by mistake”.

### Bước 1 — Ghi nhận tối thiểu, đúng kênh

Tạo incident reference, loại dữ liệu, số bản ghi/nhóm chủ thể ước tính, người nhận dự kiến/thực tế và mốc thời gian. **Không đính kèm nguyên file nhạy cảm vào ticket chung**.

### Bước 2 — Hạn chế lan truyền

Tùy thẩm quyền, thu hồi link, dừng job, sửa ACL, ngăn lượt gửi tiếp hoặc yêu cầu bên nhận hạn chế sử dụng. Cần bảo toàn bằng chứng hợp lệ khi điều tra.

### Bước 3 — Lập bản đồ dữ liệu và bên nhận

Đối chiếu manifest, approval, danh sách gửi, ACK, download, nhóm email tại thời điểm gửi, bucket, cache và các bản sao liên quan. Ghi những phần chưa thể xác minh.

### Bước 4 — Đánh giá tác động và nghĩa vụ

Security/Privacy/Legal và owner xem loại dữ liệu, số người, khả năng truy cập và hậu quả; xác định nghĩa vụ thông báo/báo cáo nếu có. **Không mặc định mọi lỗi gửi đều có cùng nghĩa vụ**, cũng không mặc định “nội bộ nên không sao”.

### Bước 5 — Khắc phục dữ liệu đã phát sinh

Theo quyết định, yêu cầu xóa/hạn chế, xác minh người nhận, xử lý bản sao có thể kiểm soát, theo dõi trường hợp chưa có xác nhận.

### Bước 6 — Sửa nguyên nhân

Kiểm tra recipient mapping, ACL, phê duyệt, export schema, xác thực bên nhận, retry, lookup email group và kiểm thử trước gửi.

### Bước 7 — Đối soát và đóng

Ghi kết luận, evidence refs, phần đã xử lý, phần còn lại và owner. **Không đóng chỉ vì đã sửa code hoặc đã bấm revoke link**.

## 29. Đánh giá rủi ro bằng chứng chia sẻ và PIA/DPIA

Bằng chứng giúp giảm nguy cơ mất khả năng giải trình, nhưng bản thân việc ghi evidence cũng có thể tạo **rủi ro riêng tư mới**.

### 29.1. Rủi ro của chia sẻ

- Dữ liệu ngoài mục đích hoặc quá mức.
- Recipient không có thẩm quyền.
- Dữ liệu nhạy cảm/trẻ em đến người không cần biết.
- Bên nhận tiếp tục dùng dữ liệu cho mục đích khác.
- Sai lệch khi chuyển, file bị thay đổi, mất hoặc gửi trùng.
- Không biết bản sao đã tới đâu hoặc có thể thực hiện quyền.
- Chia sẻ xuyên biên giới hoặc qua subprocessor chưa được đánh giá.
- Retention vượt thời gian cần thiết.

### 29.2. Rủi ro của kho chứng cứ

- Full payload hoặc token bị log lại.
- Audit có membership index theo từng người quá rộng.
- Correlation ID ổn định cho phép theo dõi chéo mục đích.
- Log bất biến nhưng không có lịch xử lý quyền/retention.
- Người xem audit có quyền lớn hơn người xem dữ liệu nguồn.
- Thay đổi log/clock khiến kết luận không tin cậy.
- Biên nhận giả hoặc nguồn thiếu xác thực.
- Truy vấn phục vụ DSAR làm lộ dữ liệu người thứ ba.

### 29.3. PIA/DPIA như công cụ thiết kế

Khi hoạt động chia sẻ có quy mô, loại dữ liệu, AI/profiling, nhóm dễ chịu tác động hoặc rủi ro đáng kể, cần sàng lọc PIA/DPIA theo **luật và chương trình quản trị áp dụng**. Kết quả có thể yêu cầu đổi kênh, giảm cột, hạn chế recipient, kiểm soát onward sharing hoặc thiết kế evidence ít dữ liệu hơn.

### 29.4. Rủi ro còn lại phải có bằng chứng

Một task “implement audit immutability” chưa hoàn thành không đủ để hạ điểm rủi ro. Phải xác nhận kiểm soát được **triển khai, thử nghiệm và vận hành**.

## 30. Mô hình dữ liệu: tách quyết định, lô và sự kiện

Không nên thiết kế một bảng duy nhất có cột status thay đổi liên tục khiến mất lịch sử.

### 30.1. Các thực thể tham khảo

- **SharingRequest:** mục đích, phạm vi, owner, người nhận đề xuất.
- **SharingDecision:** approver, policy version, điều kiện, outcome.
- **DataManifest:** dataset, schema, field set, scope, digest, file ref.
- **SharingBatch:** liên kết request/decision/manifest và recipient version.
- **SharingAttempt:** mỗi lần thực thi gửi hoặc cấp quyền.
- **RecipientReceipt:** ACK theo batch/attempt, nguồn và điều được xác nhận.
- **SharingEvidenceEvent:** event append-only với timestamp và nguồn.
- **SubjectMembershipIndex:** mapping có phân quyền để phục vụ quyền/điều tra.
- **DeletionOrReturnRecord:** yêu cầu xử lý, bên nhận, xác nhận, ngoại lệ.
- **IncidentOrCorrection:** sai lệch, nguồn, bản điều chỉnh và quyết định.

### 30.2. Ví dụ event JSON minh họa

~~~json
{
  "evidence_event_id": "EVT-DEMO-001",
  "sharing_id": "SHARE-DEMO-009",
  "batch_id": "CERT-DEMO-009",
  "attempt_id": "ATTEMPT-DEMO-02",
  "event_type": "recipient_ack_received",
  "event_time_utc": "2026-11-30T03:12:00Z",
  "observed_at_utc": "2026-11-30T03:12:03Z",
  "source_system": "approved_delivery_gateway",
  "recipient_ref": "approved_print_vendor",
  "manifest_ref": "MANIFEST-DEMO-009",
  "ack_ref": "ACK-DEMO-009",
  "assertion": "gateway_has_accepted_batch",
  "verification_level": "authenticated_endpoint_receipt",
  "payload_logged": false,
  "correction_of": null
}
~~~

JSON chỉ có dữ liệu giả. Giá trị **assertion** phải phản ánh đúng ACK thật; không dùng tên sự kiện “recipient_ack_received” để khẳng định con người đã đọc nội dung nếu chỉ có xác nhận gateway.

### 30.3. Event correction

Khi phát hiện số record hoặc recipient sai, tạo **event điều chỉnh** liên kết bản cũ và nêu lý do/người xác minh. Không âm thầm thay lịch sử rồi làm mất khả năng kiểm toán.

## 31. Kiến trúc tham khảo cho chuỗi bằng chứng

~~~mermaid
flowchart TD
    A["Business request: mục đích và bên nhận"] --> B["Review: Privacy/Data/Security/Vendor"]
    B --> C{"Phê duyệt đúng phạm vi?"}
    C -- "Không/chưa đủ" --> X["Giữ trạng thái chờ hoặc từ chối"]
    C -- "Có" --> D["Export/Data service thực thi row-column policy"]
    D --> E["Manifest + data contract version"]
    E --> F["Đối chiếu recipient và cấu hình kênh"]
    F --> G["Thử gửi: attempt ID"]
    G --> H["Gateway/Recipient"]
    G --> I["Audit event metadata"]
    H --> J["ACK/rejection/partial result"]
    J --> I
    E --> I
    I --> K["Sharing register / evidence store có phân quyền"]
    K --> L["Reconcile status và ngoại lệ"]
    L --> M["DSAR, audit, incident, retention/deletion"]
    M --> N["Xác nhận/đối soát và đóng phạm vi"]
~~~

**Quan trọng:** Sơ đồ không có nghĩa mọi dữ liệu đi qua kho audit. Kho evidence chủ yếu giữ **metadata, chứng thực và liên kết**, còn file/payload được bảo vệ trong các hệ thống phục vụ mục đích chính.

## 32. Mã giả: ghi bằng chứng ở đúng điểm thực thi

~~~text
function executeApprovedSharing(request, actor):
    decision = loadCurrentDecision(request.sharingRequestId)

    if decision is missing or not approved_for_exact_scope:
        recordMinimalBlockedEvent(request, reason="no_valid_decision")
        return BLOCKED

    if not actorAndRecipientAllowed(actor, request, decision):
        recordMinimalBlockedEvent(request, reason="authorization_failed")
        return BLOCKED

    scope = deriveAllowedScopeFromServerPolicy(request, decision)
    dataset = queryMinimumNecessaryData(scope)

    if not validateFieldSetAndRecipient(dataset, decision):
        recordMinimalBlockedEvent(request, reason="scope_mismatch")
        return BLOCKED

    manifest = createProtectedManifest(
        data_contract_version = decision.dataContractVersion,
        scope = scope,
        field_set = knownAllowedFields(dataset),
        record_count = countRows(dataset),
        integrity_digest = canonicalDigest(dataset)
    )

    batch = registerPreparedBatch(decision, manifest)
    attempt = createUniqueAttempt(batch, decision.approvedRecipient)

    try:
        transportResult = transmitByApprovedChannel(
            dataset, decision.approvedRecipient, attempt.id
        )
        appendEvidenceEvent({
            sharing_id: batch.sharingId,
            attempt_id: attempt.id,
            manifest_ref: manifest.id,
            event_type: "transport_result",
            exact_transport_status: transportResult.status,
            source: transportResult.authenticatedSource
        })
        return statusAccordingToTransportEvidence(transportResult)
    catch knownTransportError:
        appendEvidenceEvent({
            attempt_id: attempt.id,
            event_type: "outcome_unknown_or_failed",
            requires_reconciliation: true
        })
        return HOLD_FOR_RECONCILIATION
~~~

### 32.1. Mã giả không phải quyết định pháp lý

Hàm kiểm tra scope cần dựa trên **quyết định có thẩm quyền, role, mục đích và data contract thực**, không đọc một cờ do client tự đặt. Cần thêm xác thực, đồng thời, idempotency, transaction, bảo mật dữ liệu, xử lý lỗi và kiểm thử phù hợp.

### 32.2. Không ghi “success” trước khi gửi

Trình tự quan trọng: một event **Prepared** được ghi sau khi tạo manifest; **Attempt** sau khi phát sinh lần truyền; **ACK** khi có nguồn thật; **Reconciled** khi đối soát. Nếu crash giữa các bước, hệ thống phải giữ trạng thái chưa xác minh, không tự ghi hoàn tất.

### 32.3. Không log nguyên payload khi gặp exception

Exception có thể chứa query, file path có token hoặc dữ liệu cá nhân. Chỉ log **mã lỗi, reference có phạm vi, attempt ID, nguồn và trạng thái cần thiết**, trong khi bằng chứng chi tiết có điều kiện được bảo vệ theo quy trình riêng.


## 33. Gherkin: kiểm thử bằng chứng trong từng giai đoạn

Các kịch bản dưới đây sử dụng **bên nhận và dữ liệu giả lập đã được ủy quyền**. Chúng kiểm tra sự chính xác của **trạng thái và bằng chứng**, không chỉ kết quả HTTP.

~~~gherkin
Feature: Ghi nhận bằng chứng chia sẻ dữ liệu có kiểm soát

  Scenario: Có phê duyệt nhưng chưa gửi dữ liệu
    Given yêu cầu in chứng chỉ giả lập đã được phê duyệt đúng phạm vi
    And chưa có hành động truyền dữ liệu
    When người quản lý xem sharing register
    Then bản ghi thể hiện trạng thái ApprovedScoped hoặc Prepared nếu có manifest
    And không có khẳng định rằng bên nhận đã nhận dữ liệu
    And không có sự kiện TransportAccepted giả tạo

  Scenario: Trường dữ liệu ngoài hợp đồng
    Given data contract chỉ cho phép tên hiển thị và mã chứng chỉ
    When job đề xuất gửi thêm ghi chú hỗ trợ giả lập
    Then hệ thống chặn hoặc xử lý theo policy đã duyệt trước truyền
    And audit ghi metadata của việc từ chối mà không log nội dung ghi chú
    And không tạo bằng chứng thành công chia sẻ ngoài phạm vi

  Scenario: Gateway trả accepted nhưng nghiệp vụ chưa xác nhận
    Given một manifest có phiên bản và hash đã được tạo
    When gateway bên nhận chấp nhận file
    Then ghi sự kiện TransportAccepted cùng attempt ID
    And không tự tạo sự kiện RecipientBusinessAcknowledged
    And trạng thái đối soát vẫn chờ xác nhận nếu chính sách yêu cầu

  Scenario: Timeout sau khi phát dữ liệu
    Given producer đang gửi một batch giả lập
    When phản hồi thất bại do timeout
    Then kết quả được ghi là chưa xác định nếu chưa có bằng chứng không nhận
    And không suy rằng bên nhận chắc chắn chưa tiếp cận
    And retry có attempt ID và cơ chế đối soát/idempotency thích hợp

  Scenario: Một phần bản ghi được xử lý
    Given batch giả lập có 100 record
    When bên nhận xác nhận chấp nhận 97 và từ chối 3 record
    Then bằng chứng ghi kết quả một phần cùng manifest và ACK liên quan
    And hệ thống không khẳng định toàn bộ 100 record đã xử lý thành công
    And các record bị từ chối được theo dõi theo phạm vi được phép

  Scenario: Chia sẻ nhầm bên nhận
    Given approval chỉ cho phép recipient A
    When cấu hình truyền dữ liệu chuyển sang recipient B
    Then policy gate từ chối trước gửi khi có thể
    And bằng chứng ghi actual destination khác expected recipient nếu có attempt
    And trường hợp đã phát dữ liệu được xử lý theo quy trình sự cố

  Scenario: DSAR tra cứu lịch sử chia sẻ
    Given một học viên A có quyền yêu cầu thông tin theo phạm vi thích hợp
    And tồn tại manifest chứa dữ liệu giả của A và B
    When đội DSAR tra cứu các bên nhận liên quan A
    Then hệ thống không tiết lộ dữ liệu riêng của B
    And phân biệt bản ghi phê duyệt với bản đã gửi thực tế
    And nêu phần kết quả chưa thể xác minh khi không có ACK

  Scenario: Quyền tải file đã bị thu hồi
    Given một file đã xuất và đã cấp quyền cho người nhận
    When quyền tải được thu hồi
    Then sự kiện revoke được ghi với thời điểm và phạm vi
    And không tự ghi rằng bản sao đã tải từ trước đã được xóa
~~~

### 33.1. Kiểm thử trạng thái, không chỉ đường giao

Test cần đối chiếu **request, quyết định, file/manifest, từng attempt, ACK, kho bằng chứng và kết quả query**. Một API trả success không chứng minh event audit hợp lệ hay đồng nhất.

### 33.2. Dữ liệu giả cho phép kiểm tra kết quả

Dùng mã học viên giả và marker phân biệt lô, trường hoặc bên nhận; không cần tên, điểm hoặc hồ sơ cá nhân thật.

## 34. Ma trận kiểm thử kỹ thuật theo đường chia sẻ

| Thành phần | Kịch bản test | Điều phải chứng minh |
| --- | --- | --- |
| Approval gate | Không có quyết định hoặc quyết định hết phạm vi. | Không phát dữ liệu thật ngoài scope. |
| Field allowlist | Schema mới thêm trường nhạy cảm. | Contract không tự cho truyền và ghi event phù hợp. |
| Recipient validation | Đổi endpoint hoặc account đích. | Phát hiện đích khác quyết định, yêu cầu review. |
| Manifest | Nhiều phiên bản file/batch. | Nội dung, field set và version khớp đúng lần gửi. |
| Hash | File bị thay đổi trong quá trình giao. | Có thể phát hiện sai byte/manifest theo quy tắc. |
| Log authenticity | Producer gửi event không được xác thực. | Không tự nhận là bằng chứng đáng tin. |
| Timestamp | Clock skew/late event. | Giữ event time và observed time, đối soát nhân quả. |
| Retry | Timeout rồi gửi lại. | Mỗi attempt có ID, không gộp sai kết quả. |
| Partial failure | Một phần record được chấp nhận. | Ghi trạng thái partial và phạm vi theo ACK. |
| File delivery | File có quyền nhưng chưa tải. | Không nhầm grant với download. |
| Email | SMTP accepted hoặc bounce. | Không suy thư đã được đọc. |
| API streaming | Consumer mới được thêm. | Policy/recipient review và sự kiện đúng version. |
| Onward sharing | Vendor thông báo subprocessor mới. | Có change review và lịch sử recipient version. |
| Retention | File/bằng chứng quá hạn. | Xử lý theo lịch riêng, có ngoại lệ hợp lệ. |
| DSAR | Tra cứu theo cá nhân, lô có nhiều người. | Không tiết lộ người thứ ba, mô tả mức chắc chắn. |
| Incident | Gửi sai người hoặc file public. | Truy đúng phạm vi, owner và hành động xử lý. |
| Restore | Bằng chứng cũ được khôi phục. | Không ghi đè event mới hoặc tái kích hoạt quyền. |
| Logging | Exception chứa payload. | Không chép dữ liệu nhạy cảm hoặc token vào audit. |

### 34.1. Negative-path rất quan trọng

Một hệ thống chỉ test gửi thành công dễ bỏ qua trường hợp **đã gửi nhưng không biết kết quả**, **phản hồi giả**, **bị chặn trước gửi**, **gửi trùng**, **đúng dữ liệu sai bên nhận**, và **đúng bên nhận nhưng sai trường**.

### 34.2. Kiểm thử tương thích với vận hành

Nếu hệ thống dùng queue có eventual consistency, test cần đợi hoặc mô phỏng **eventual reconciliation** theo cách xác định, tránh những assertion dựa vào thời gian ngẫu nhiên.

## 35. Case study: gửi chứng chỉ cho đối tác in

**Bối cảnh giả định:** Nền tảng học tập có 240 học viên đã hoàn thành khóa đào tạo. Đơn vị in chứng chỉ chỉ cần tên hiển thị, tên khóa, mã chứng chỉ và ngày cấp.

### 35.1. Đề xuất ban đầu

Một nhân viên đề xuất tải Excel với **toàn bộ thông tin hồ sơ**, bao gồm email, số điện thoại, điểm từng bài và ghi chú hỗ trợ, vì “file xuất tổng là nhanh nhất”. Đây là khoảng trống về **minimization và phạm vi**, trước cả câu hỏi bằng chứng.

### 35.2. Thiết kế lại lô chia sẻ

- Review mục đích **in và giao chứng chỉ**.
- Xác định đơn vị in, hợp đồng và người/đầu nhận thực tế.
- Giới hạn field set cần thiết theo nhiệm vụ được duyệt.
- Lọc chỉ học viên đủ điều kiện và giai đoạn cần.
- Kiểm tra quyền của service account tạo file.
- Tạo manifest có schema/version, record count và dấu vết phạm vi.
- Sinh file trong kho được bảo vệ, không gửi qua email rộng quyền nếu có kênh tốt hơn.
- Ghi từng attempt và kết quả gateway/recipient.
- Theo dõi retention, hoàn trả/xóa và xác nhận theo điều kiện đã đánh giá.

### 35.3. Những gì có thể khẳng định theo từng mốc

| Quan sát | Kết luận có cơ sở | Điều chưa thể khẳng định |
| --- | --- | --- |
| Approval tồn tại | Phạm vi đã được phê duyệt theo hồ sơ. | Dữ liệu đã được gửi. |
| Manifest tạo thành công | Đã chuẩn bị tập dữ liệu theo mô tả. | Tệp đã tới nơi. |
| Gateway báo accepted | Cổng nhận đã chấp nhận theo giao thức. | Đơn vị in đã xử lý đủ record. |
| Đối tác xác nhận 238/240 | Đã xác nhận xử lý 238 record theo nội dung ACK. | 2 record còn lại hoàn tất. |
| Một user mở portal | Có sự kiện mở portal trong phạm vi quan sát. | Tất cả file đã được xóa. |
| Đối tác ký xác nhận xóa | Có xác nhận theo phạm vi và thời điểm. | Mọi backup được kiểm tra độc lập nếu chưa có bằng chứng. |

### 35.4. Trường hợp một học viên đính chính tên

Nếu người học đã sửa tên chứng chỉ sau khi gửi, dùng sharing_id và manifest membership để tìm **batch/recipient nhận bản cũ**, xác định cần xử lý dữ liệu sửa theo điều kiện và ghi lô cập nhật riêng. Không tự thay manifest lịch sử rồi làm như chưa từng có bản sai.

### 35.5. Giá trị học được

Hồ sơ bằng chứng hữu ích không phải **chỉ là file Excel cũ**, mà là **tập dấu vết có liên kết giữa quyết định, scope, người nhận, kết quả thực tế, hành động tiếp theo và những giới hạn chưa thể xác minh**.

## 36. Case study: tiết lộ ngoài phạm vi qua folder chia sẻ

**Bối cảnh:** Một nhân viên đưa báo cáo chứa dữ liệu học tập của lớp A vào thư mục vốn dành cho nhóm vận hành, nhưng group quyền đã mở rộng đến cả một nhà thầu phụ không liên quan.

### 36.1. Các sự kiện cần tách

1. File được tạo từ nguồn lúc nào và chứa trường/bản ghi nào?
2. Thư mục được cấp quyền cho group nào, thành viên tại thời điểm đó là ai?
3. File xuất hiện trong thư mục từ khi nào?
4. Nhà thầu có quyền đọc từ lúc nào?
5. Có log truy cập/tải không, phạm vi log có đầy đủ không?
6. Có bản sao email, cache hoặc sync không?
7. Quyền đã được thu hồi khi nào và bên nhận đã xác nhận gì?
8. Có nghĩa vụ báo cáo, thông báo hoặc hành động khắc phục nào theo bối cảnh?

### 36.2. Không dựa vào thiếu download log để kết luận không lộ

Nếu logging không đủ bao phủ hoặc thư mục được đồng bộ tự động, **không thấy một sự kiện download** chưa chứng minh không ai tiếp cận. Cần ghi rõ **độ tin cậy và giới hạn nguồn quan sát**.

### 36.3. Ghi nhận nguyên nhân và khắc phục

Có thể xác định group membership drift, thiếu rà soát ACL hoặc cơ chế tạo link quá rộng. Cập nhật **người chịu trách nhiệm, quyền, cảnh báo, test và quy trình review**, không chỉ di chuyển file đi nơi khác rồi coi đã hoàn thành.

## 37. Những tình huống thực hành

### Tình huống A — HTTP 202 nhưng chưa có ACK nghiệp vụ

Một API gửi danh sách học viên nhận HTTP 202. Nhóm vận hành đánh dấu “đã xử lý 100%”.

**Câu hỏi:** Kết luận này đã có đủ bằng chứng chưa?

**Gợi ý:** Chưa. 202 có thể chỉ xác nhận được nhận/xếp hàng. Cần định nghĩa ACK nghiệp vụ, đối soát và ghi trạng thái đúng.

### Tình huống B — Phê duyệt có nhưng không phát sinh gửi

Đối tác được phê duyệt nhận dữ liệu khóa X, song job bị chặn vì thiếu contract.

**Gợi ý:** Record thể hiện approved/prepared nếu có, không tạo transport success. Khi hỏi quyền, không coi approval là sự kiện disclosure thực tế.

### Tình huống C — Gửi lại sau timeout

Producer báo timeout, retry cùng lô, sau đó bên nhận báo đã nhận hai file.

**Gợi ý:** Tách attempt ID, manifest và ACK; xử lý hai bản nhận, idempotency, retention và phạm vi thực tế.

### Tình huống D — Sai cột trong file

File in chứng chỉ chứa cả ghi chú hỗ trợ do exporter chọn tất cả cột.

**Gợi ý:** Cần chặn bằng data contract trước gửi, ghi sai lệch không log dữ liệu thô và xử lý các bản đã chuyển nếu có.

### Tình huống E — Có hash nhưng không biết ai nhận

Hệ thống giữ SHA-256 của file nhưng thiếu recipient ID và attempt.

**Gợi ý:** Hash chỉ hỗ trợ toàn vẹn của nội dung tương ứng; không chứng minh người nhận hay quyết định chia sẻ.

### Tình huống F — Bên nhận xác nhận xóa nhưng chưa nêu phạm vi

Đối tác trả email “Đã xóa dữ liệu” mà không có batch hoặc hệ thống liên quan.

**Gợi ý:** Cần xác nhận phạm vi, thời điểm, loại dữ liệu, bản sao/ngoại lệ và mức kiểm chứng theo nghĩa vụ; ghi chưa rõ thay vì tự khẳng định mọi nơi đã xóa.

### Tình huống G — Vendor thêm subprocessor

Nhà cung cấp in chuyển một bước xử lý sang công ty khác mà không cập nhật danh sách bên nhận.

**Gợi ý:** Trigger review hợp đồng, mục đích, dữ liệu, vùng xử lý, nghĩa vụ thông tin và bằng chứng thay đổi theo luật áp dụng.

### Tình huống H — Email sent nhưng bounce

Nhân viên gửi file cho đại diện hợp lệ, mail server nhận rồi trả bounce.

**Gợi ý:** Ghi attempt, delivery failure và thông tin kết quả; không tự trả lời rằng người nhận đã nhận file.

### Tình huống I — Nhóm nhỏ trong báo cáo tổng hợp

Một báo cáo được chia sẻ cho đối tác chỉ có một học viên của một khóa đặc biệt.

**Gợi ý:** Xem nguy cơ nhận diện lại dù không có tên, đánh giá người nhận và phương án giảm chi tiết.

### Tình huống J — Cần tìm lần chia sẻ của một cá nhân

Học viên hỏi dữ liệu mình đã được gửi tới ai, nhưng register chỉ lưu tổng số record mỗi ngày.

**Gợi ý:** Đánh giá có cần membership mapping có kiểm soát hoặc truy vết nguồn; không tự đoán tất cả lô đều có người đó.

### Tình huống K — Audit log lưu token tải file

Một logger ghi nguyên signed URL còn hiệu lực để “lưu chứng cứ”.

**Gợi ý:** Đây là rủi ro mới. Dùng mã tham chiếu, thời hạn và metadata, không để bí mật cấp quyền trong audit.

### Tình huống L — Dữ liệu cũ đã được sửa nhưng bằng chứng bị ghi đè

Sau khi sửa danh sách chứng chỉ, kỹ thuật sửa manifest lịch sử và xóa bản cũ.

**Gợi ý:** Giữ liên kết phiên bản, correction event, lý do và kết quả; không sửa lịch sử đến mức mất khả năng chứng minh bản từng chia sẻ.

### Tình huống M — Một nhóm email nội bộ có vendor mới

Nhóm nhận báo cáo vốn gồm nhân viên; một đối tác được thêm vào group nhưng tên group không đổi.

**Gợi ý:** Cần xác định recipient membership theo thời điểm, quyền và điều kiện chia sẻ, không mặc định “group nội bộ” giữ mãi cùng phạm vi.

### Tình huống N — Xóa ở nguồn nhưng bản xuất tiếp tục tồn tại

Sau một yêu cầu xóa hợp lệ, bản ghi nguồn đã được xử lý nhưng file chia sẻ vẫn trong workspace đối tác.

**Gợi ý:** Tra sharing_id/batch/recipient, đánh giá yêu cầu và ngoại lệ, gửi xử lý phù hợp, ghi xác nhận và giới hạn của việc kiểm chứng.

## 38. Đánh giá chất lượng bằng chứng theo cấp độ

Một bản ghi có thể cung cấp **mức tin cậy khác nhau**, tùy nguồn và cơ chế xác minh.

| Cấp minh họa | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Tuyên bố đơn lẻ** | Con người hoặc hệ thống tự ghi kết quả, chưa đối chiếu. | “Đã gửi” trên ticket không có request ID. |
| **Có log nguồn** | Có record hệ thống, nguồn và mốc thời gian. | Gateway log đã nhận file. |
| **Có liên kết nhiều dấu vết** | Request, approval, manifest, attempt và response liên kết. | Batch cụ thể, endpoint và ACK. |
| **Có xác minh đối chiếu** | Producer, recipient hoặc kiểm soát độc lập đối chiếu kết quả. | Hash/manifest và biên nhận khớp trong phạm vi. |
| **Được kiểm toán trong phạm vi** | Kiểm tra độc lập phù hợp với yêu cầu và rủi ro. | Kết luận đã xác minh nhưng nêu rõ giới hạn. |

**Đây không phải thang chứng nhận hay bằng chứng pháp lý tự động.** Một kiểm toán tốt vẫn phải nêu phạm vi và phương pháp; mức cao không chứng minh mọi hoạt động ở mọi thời điểm.

### 38.1. Không tạo bằng chứng giả bằng nhãn

Đổi trường **verification_level** thành audited không làm một sự kiện có kiểm toán thật. Cần có liên kết tới việc kiểm tra, người thực hiện và kết quả.

### 38.2. Xác nhận độc lập không phải lúc nào cũng cần

Một sự kiện nhỏ và ít rủi ro có thể cần metadata vừa đủ. Đừng áp mọi kỹ thuật đắt đỏ cho mọi lệnh gọi; chọn mức chứng cứ **tương xứng với nghĩa vụ và rủi ro**.

## 39. Đo lường hiệu quả hệ thống bằng chứng

| Chỉ số | Cách đo tham khảo | Cảnh báo diễn giải |
| --- | --- | --- |
| **Tỷ lệ hoạt động có purpose/owner** | Sharing events có mapping hợp lệ / phạm vi đã kiểm kê. | Không bỏ qua job, vendor, SaaS hoặc API. |
| **Tỷ lệ có recipient rõ ràng** | Lô có actual recipient và version phù hợp. | Tên nhóm rộng không đủ cho mọi trường hợp. |
| **Độ bao phủ manifest** | Lô cần manifest và có manifest hợp lệ. | Manifest đúng định dạng chưa bảo đảm field set đúng. |
| **Tỷ lệ đối soát trạng thái** | Batch có kết luận theo nguồn / batch cần đối soát. | Không tự đánh dấu thiếu ACK thành success. |
| **Số outcome unknown quá hạn** | Giao dịch cần truy xét chưa có kết luận. | Quy tắc quá hạn tùy loại luồng. |
| **Tỷ lệ sai lệch contract** | File/event ngoài field/recipient đã duyệt. | Số tăng có thể vì detection tốt hơn. |
| **Tỷ lệ evidence có version** | Decision, schema, recipient và policy version có thể truy vết. | ID không còn dữ liệu lịch sử không đủ. |
| **Độ bao phủ quyền cá nhân** | DSAR có thể tra lô chia sẻ liên quan. | Không vì thế giữ membership rộng vô hạn. |
| **Tỷ lệ hoàn thành xử lý vòng đời** | Bản nhận/xuất được xử lý theo lịch và ngoại lệ. | Có lời xác nhận không đồng nghĩa mọi nơi được kiểm toán. |
| **Tỷ lệ kiểm thử đường lỗi** | Retry, partial, timeout, wrong recipient được test. | Không chỉ đo số case mà phải đo mức bao phủ luồng. |
| **Số phát hiện dữ liệu nhạy cảm trong audit** | Bằng chứng ghi thừa payload/secret được ngăn. | Không biến công cụ phát hiện thành kho raw PII mới. |

Mỗi chỉ số phải có **owner, mẫu số rõ ràng, chu kỳ kiểm tra và hành động khi sai lệch**. Không nên tối ưu bằng cách tăng lượng dữ liệu cá nhân bị giám sát ngoài nhu cầu.

## 40. Những ngộ nhận thường gặp

| Ngộ nhận | Vấn đề | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “Có hợp đồng là đã chứng minh từng lần gửi.” | Hợp đồng chỉ quy định quan hệ, không phải giao dịch. | Gắn approval, manifest, attempt và ACK. |
| “HTTP 200 nghĩa đối tác đã xử lý xong.” | Có thể chỉ là phản hồi gateway. | Tách transport và business ACK. |
| “Đã gửi email nghĩa người nhận đã mở.” | SMTP/Inbox không chứng minh đọc. | Ghi chính xác mức được quan sát. |
| “Chỉ cần lưu file gốc mãi mãi.” | Tạo kho PII thứ cấp và retention dài. | Metadata tối thiểu, lưu chi tiết khi có căn cứ. |
| “Hash của file chứng minh mọi thứ.” | Không xác định bên nhận, quyền hay mục đích. | Hash + nguồn tin cậy + manifest + recipient/decision. |
| “Hash email là ẩn danh.” | Có thể dò hoặc liên kết người. | Đánh giá khả năng nhận diện, keyed digest khi phù hợp. |
| “Một batch chỉ có một lần gửi.” | Retry có thể tạo nhiều attempt/bản nhận. | ID riêng và reconciliation. |
| “Timeout là không ai nhận dữ liệu.” | Đích có thể đã chấp nhận. | Unknown và đối soát. |
| “Ghi audit log có nghĩa đã chặn rò rỉ.” | Audit ghi vết, không phải enforcement. | Policy gate trước khi chia sẻ. |
| “Folder nội bộ không cần quản trị bên nhận.” | Quyền group và vendor có thể thay đổi. | Lịch sử ACL và recipient. |
| “Revoke link là xóa mọi bản sao.” | File tải trước vẫn có thể còn. | Quản trị recipient, retention và xác nhận. |
| “Bên nhận xác nhận xóa là đã kiểm toán độc lập.” | Chứng nhận và kiểm toán khác nhau. | Ghi phạm vi và độ tin cậy đúng. |
| “Mục đích hợp lý thì được chia sẻ mọi cột.” | Data minimization vẫn áp dụng. | Field allowlist và kiểm tra thực tế. |
| “DSAR chỉ cần liệt kê tất cả vendor từng ký hợp đồng.” | Người hỏi cần phạm vi liên quan theo quyền. | Tra lô/membership và mức chắc chắn. |
| “Bằng chứng bất biến chắc chắn chính xác.” | Log nguồn có thể sai. | Đối chiếu logic và dữ liệu nguồn. |
| “Không có log download là chưa ai truy cập.” | Log có thể thiếu hoặc dữ liệu tự sync. | Nêu giới hạn và đánh giá rủi ro. |

## 41. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một approval không đủ để kết luận dữ liệu đã được tiết lộ?

*Gợi ý:* Phê duyệt có thể không được thực thi. Cần sự kiện chuẩn bị/gửi/nhận có căn cứ.

**Câu 2.** Bằng chứng transport accepted khác business acknowledged thế nào?

*Gợi ý:* Cổng nhận chấp nhận thông điệp khác việc hệ thống nghiệp vụ đã kiểm tra hoặc xử lý xong.

**Câu 3.** Vì sao không nên log nguyên file dữ liệu cá nhân vào audit?

*Gợi ý:* Tạo bản sao phụ, tăng người nhận/retention và rủi ro xâm phạm.

**Câu 4.** Một hash SHA-256 có chứng minh bên nhận đã xóa file không?

*Gợi ý:* Không. Hash chỉ hỗ trợ so nội dung của đối tượng được băm.

**Câu 5.** Timeout sau khi producer gửi phải ghi failed hay unknown?

*Gợi ý:* Nếu không biết bên nhận đã chấp nhận hay chưa, cần ghi chưa xác định và đối soát.

**Câu 6.** Tại sao record cần recipient/config version?

*Gợi ý:* Để biết endpoint, đơn vị và cấu hình đúng thời điểm lịch sử, không dùng cấu hình hiện tại thay thế.

**Câu 7.** Một lô 100 hàng có chắc chứa 100 chủ thể không?

*Gợi ý:* Không. Một người có nhiều hàng; phải phân biệt record count với distinct subject count.

**Câu 8.** Khi trả lời DSAR về bên nhận, có thể gửi nguyên manifest của lớp không?

*Gợi ý:* Không mặc định; cần bảo vệ người thứ ba và phạm vi quyền của người yêu cầu.

**Câu 9.** Revoke quyền portal có chứng minh file từng tải đã biến mất không?

*Gợi ý:* Không. Bản sao ngoài vùng quản lý vẫn có thể tồn tại.

**Câu 10.** Khi vendor đổi subprocessor, có cần cập nhật evidence lịch sử không?

*Gợi ý:* Giữ lịch sử cũ đúng phiên bản, mở review và ghi thay đổi; không ghi đè thông tin năm trước.

**Câu 11.** Audit hash-chain nguyên vẹn có đủ để bảo đảm log đúng không?

*Gợi ý:* Không. Producer có thể ghi sai; phải đối chiếu dữ liệu nguồn và logic.

**Câu 12.** Khi bằng chứng không đủ, nên trả lời thế nào?

*Gợi ý:* Ghi rõ điều đã xác minh và điều chưa, mở điều tra phù hợp; không suy đoán để lấp chỗ trống.

## 42. Checklist thực hành ghi nhận bằng chứng chia sẻ

### 42.1. Trước khi chia sẻ

- [ ] Có mục đích cụ thể và người chịu trách nhiệm.
- [ ] Đã xác định căn cứ/điều kiện xử lý và phạm vi được phép theo luật/chính sách áp dụng.
- [ ] Data owner đã xác định dataset, nhóm chủ thể, trường và nguồn.
- [ ] Đã xem phương án không chia sẻ hoặc chia sẻ dữ liệu ít hơn.
- [ ] Bên nhận, vai trò, địa chỉ/kênh và cấu hình được xác minh.
- [ ] Có review bên xử lý phụ, vùng xử lý/chuyển giao nếu liên quan.
- [ ] Có thông báo hoặc lựa chọn/consent khi áp dụng.
- [ ] Đã xem retention, quyền chủ thể và kế hoạch xóa/hoàn trả.
- [ ] Có PIA/DPIA/risk review khi cần.
- [ ] Quyết định có phiên bản, điều kiện và cấp phê duyệt phù hợp.

### 42.2. Khi chuẩn bị và gửi

- [ ] Data contract có field allowlist và phạm vi hàng/đối tượng.
- [ ] Manifest xác định rõ lô, schema version, record count và scope.
- [ ] File/payload đã được kiểm tra đúng scope trước khi phát.
- [ ] Bên nhận thực tế khớp quyết định và recipient version.
- [ ] Mỗi attempt có ID, mốc thời gian và kết quả riêng.
- [ ] Timeout được ghi unknown khi chưa thể kết luận.
- [ ] Có cơ chế đối soát gửi trùng, partial và retry.
- [ ] Nếu dùng hash/checksum, có đối tượng, thuật toán và quy tắc chuẩn hóa rõ.
- [ ] ACK được phân biệt giữa gateway và xử lý nghiệp vụ.
- [ ] Không log raw payload, bí mật hoặc link tải còn quyền.
- [ ] Kho audit có phân quyền, nguồn sự kiện và chống sửa trái phép tương xứng.

### 42.3. Sau chia sẻ

- [ ] Sharing register liên kết request, approval, manifest, attempt và recipient.
- [ ] Có thể truy vết theo lô/recipient và theo chủ thể khi thực sự cần.
- [ ] Không suy “đã đọc/xóa” từ accepted hoặc email sent.
- [ ] Có lịch đối soát trạng thái chờ, lỗi một phần và thiếu biên nhận.
- [ ] Có theo dõi thay đổi vendor, subprocessor hoặc vùng xử lý.
- [ ] Có retention riêng cho dữ liệu đã chia sẻ và bằng chứng.
- [ ] Có quy trình quyền truy cập/đính chính/xóa/hạn chế theo luật áp dụng.
- [ ] Có khả năng xác định và xử lý bản sao/recipient đã nhận dữ liệu sai phạm vi.
- [ ] Event correction được lưu thay vì âm thầm sửa lịch sử.
- [ ] Có runbook sự cố và owner liên hệ từng bên nhận.
- [ ] Đã test backup/restore, TTL, ACL và khả năng truy vết sau đổi hệ thống.
- [ ] Có báo cáo định kỳ về evidence completeness và dữ liệu thừa trong audit.

### 42.4. Kiểm thử và quản trị

- [ ] Dùng tài khoản và dữ liệu giả được ủy quyền; không truy xuất hồ sơ thật để thử tùy tiện.
- [ ] Có positive test và negative-path test.
- [ ] Có test mismatch data contract/recipient và thao tác bị chặn.
- [ ] Có test timeout, retry, ACK sai, partial và late event.
- [ ] Có test quyền tra sharing register và DSAR không lộ người thứ ba.
- [ ] Có test sự kiện xóa/hoàn trả và trạng thái còn chờ.
- [ ] Mỗi kết luận có nguồn và mức chắc chắn.
- [ ] Khi thiếu nguồn, hệ thống ghi chưa xác minh thay vì tự hoàn tất.
- [ ] Không coi STEP kỹ thuật hoàn tất là kết luận về nghĩa vụ pháp lý hay nội dung đã qua QA.

## 43. Tổng kết

**Ghi nhận bằng chứng chia sẻ** giúp tổ chức trả lời không chỉ câu hỏi **“chúng tôi có quy trình chia sẻ hay không?”**, mà cả **“một hoạt động cụ thể đã được cho phép và thực thi tới đâu, với dữ liệu nào, qua bên nhận nào, trong giới hạn gì và kết quả nào được xác minh?”**.

Một cơ chế hiệu quả phải liên kết **mục đích, quyết định, data contract, manifest, attempt, recipient ACK, sự kiện truy cập khi có, trạng thái đối soát và vòng đời xóa/hoàn trả**. Nó cũng phải trung thực về **sự khác nhau giữa phê duyệt và gửi, accepted và xử lý, thu hồi quyền và xử lý bản sao**, đặc biệt khi timeout, retry, partial failure, vendor/subprocessor hoặc quyền chủ thể thay đổi.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, đây là nền tảng giải trình của **Privacy by Design** trong toàn bộ vòng đời dữ liệu: **thu đúng mục đích, giảm dữ liệu trước chia sẻ, minh bạch, hỗ trợ quyền, quản lý bên nhận, lưu giữ/xóa và đánh giá tác động phù hợp**.

**Kết luận cuối:** Bằng chứng tốt không phải tập file và log lớn nhất, mà là **chuỗi dấu vết chính xác, đủ phạm vi, có nguồn tin cậy và được bảo vệ, giúp chứng minh điều thật sự đã xảy ra—đồng thời nói rõ điều chưa biết và không tự tạo thêm rủi ro quyền riêng tư**.

