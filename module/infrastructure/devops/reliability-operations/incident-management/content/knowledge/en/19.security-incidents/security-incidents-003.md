# Phân biệt mục tiêu phục hồi với yêu cầu cô lập và bảo toàn bằng chứng

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Mục tiêu trọng tâm:** Khi nghi ngờ hệ thống bị xâm nhập, thao tác SRE thường dùng để phục hồi dịch vụ — khởi động lại, triển khai lại, rollback, failover, khôi phục từ backup, quay vòng khóa — có thể xung đột với nhu cầu **cô lập rủi ro (containment)** và **bảo toàn chứng cứ (evidence preservation)**. Bài học hướng dẫn cách phân biệt mục tiêu, đánh giá trade-off, phân quyền quyết định, bảo vệ người dùng và xác nhận khôi phục an toàn trong quy trình Incident Command.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **khôi phục dịch vụ (service recovery)**, **cô lập sự cố (containment)**, **loại bỏ điều kiện gây hại (eradication)**, **bảo toàn chứng cứ (evidence preservation)** và **điều tra phạm vi (scoping)**.
2. Giải thích vì sao **dịch vụ hết 5xx**, **không còn hoạt động nghi vấn** và **đã thu đủ bằng chứng** là ba kết luận khác nhau.
3. Nhận diện các thao tác làm biến đổi hiện trường: restart, terminate node/pod, recreate container, xóa logs, rotate/revoke secret, rebuild, restore backup, rollback và chuyển traffic.
4. Đánh giá **nguy cơ tiếp diễn, hậu quả người dùng, mất chứng cứ, tính đảo ngược, độ khẩn và độ tin cậy** trước khi phê duyệt containment/recovery.
5. Sử dụng mô hình Incident Command kết hợp **Security Incident Lead, SRE/Ops Lead, Forensics/Evidence Lead, data owner, privacy/legal và communications** để quyết định khi mục tiêu xung đột.
6. Thiết kế **recovery gates**: hệ thống đích đủ tin cậy, danh tính/quyền/secret đã được kiểm soát, dữ liệu đúng, telemetry hoạt động, SLI/SLO và giao dịch tồn được đối soát.
7. Ghi nhận timestamp, người ra quyết định, bằng chứng và hậu quả vào timeline không xóa lịch sử; hiểu các yêu cầu tối thiểu của **chain of custody**.
8. Thực hành hai tình huống: runtime production có dấu hiệu đáng ngờ nhưng đang xử lý thanh toán, và backup sau nghi vấn ransomware hoặc can thiệp dữ liệu.
9. Xây dựng runbook, checklist và bài diễn tập để cải tiến khả năng ra quyết định qua postmortem không đổ lỗi.

## 2. Nghịch lý của sự cố bảo mật: phục hồi nhanh có thể làm khó điều tra

Giả sử một worker xử lý thanh toán bắt đầu có egress bất thường và runtime detection báo hoạt động trái chính sách. Đồng thời, queue age tăng, người dùng có giao dịch pending. Một người trực có thể muốn **xóa pod và deploy bản sạch** để giảm backlog; Security IR muốn **giữ trạng thái và dấu vết** để xác định chuyện gì đã xảy ra; business owner muốn **ngăn giao dịch trùng** và không làm gián đoạn thanh toán thêm.

Cả ba nhu cầu đều chính đáng, nhưng **mục tiêu, bằng chứng thành công và tác động phụ khác nhau**:

- Xóa pod có thể giải phóng tài nguyên hoặc thay một bản chạy lỗi, nhưng cũng có thể làm mất thông tin volatile hữu ích.
- Giữ nguyên pod để thu thập có thể duy trì trạng thái điều tra, nhưng nếu hoạt động gây hại đang tiếp diễn thì kéo dài phơi nhiễm.
- Thu hồi credential có thể ngăn truy cập trái phép, nhưng nếu chính credential đó phục vụ callback hoặc backup hợp lệ thì còn làm chức năng quan trọng ngừng hoạt động.
- Restore backup có thể giúp app chạy lại, nhưng backup chứa dữ liệu đã bị sửa trái phép hoặc cấu hình yếu có thể **tái đưa rủi ro vào production**.

**Nguyên tắc:** không lấy một hành động kỹ thuật duy nhất làm đáp án cho mọi mục tiêu. Phải biết *đang tối ưu điều gì, có bằng chứng gì, ai được quyết định, và cách nào xác minh sau thực hiện*.

### 2.1. Câu hỏi căn bản

1. **Cần chặn điều gì ngay?** Hành vi đang diễn ra, credential còn hiệu lực, truy cập dữ liệu hay lan rộng sang tài nguyên khác?
2. **Cần giữ điều gì để biết đã xảy ra chuyện gì?** Logs, trạng thái bộ nhớ, thông tin runtime, IAM changes, artifact, source/destination metadata, dữ liệu gốc?
3. **Cần khôi phục điều gì cho người dùng?** Login, checkout, API, dữ liệu đúng, đối soát giao dịch, khả năng backup, kết quả theo deadline?
4. **Nếu chọn hành động này, sẽ mất gì?** Volatile evidence, khả năng rollback, dữ liệu chưa commit, thời gian dịch vụ hoặc khả năng xác định phạm vi?
5. **Ai có thẩm quyền cân đối đánh đổi?** Security lead, Incident Commander, Operations Lead, data owner, privacy/legal trong phạm vi liên quan?

## 3. Năm mục tiêu khác nhau trong cùng một incident

| Mục tiêu | Câu hỏi cần trả lời | Bằng chứng thành công | Điều **không** được suy ra |
| --- | --- | --- | --- |
| **Containment — cô lập** | Hành vi nguy hại có thể tiếp tục hoặc lan rộng không? | Quyền/đường kết nối bị kiểm soát, hoạt động mới bị chặn trong phạm vi có kiểm chứng | Chưa chứng minh root cause đã bị xóa hoặc dữ liệu chưa từng bị truy cập |
| **Evidence preservation — bảo toàn chứng cứ** | Có giữ được trạng thái/dữ liệu điều tra đáng tin không? | Nguồn, mốc thu thập, integrity, nơi lưu, quyền và lịch sử chuyển giao | Chứng cứ đủ để kết luận mọi hành vi đã xảy ra |
| **Investigation/scoping — điều tra phạm vi** | Principal/tài nguyên/dữ liệu/hành vi nào liên quan? | Phạm vi và mức chắc chắn được ghi, giả thuyết được kiểm chứng | Hệ thống đã an toàn để mở lại |
| **Eradication — loại bỏ điều kiện gây hại** | Các cơ chế cho phép sự cố và sự tồn tại liên quan đã được xử lý chưa? | Credentials, artifact, quyền, cấu hình, control gaps được kiểm tra và xử lý theo kết luận IR | Dịch vụ đã khôi phục công suất và tính đúng |
| **Recovery — phục hồi an toàn** | Người dùng có thể dùng dịch vụ/dữ liệu đúng và đủ tin cậy không? | SLI, synthetic, domain outcomes, integrity, quyền và logging đạt recovery gates | Không còn trách nhiệm điều tra, lưu chứng cứ hoặc thông báo |

Các giai đoạn có thể **chồng lấn**: vừa cô lập quyền nguy hiểm, vừa dựng môi trường sạch để chuyển traffic; vừa khôi phục dịch vụ, vừa tiếp tục điều tra chi tiết. Không nhất thiết chờ toàn bộ forensic hoàn tất mới được phục hồi, nhưng phải có **quyết định rủi ro được ủy quyền** và tiêu chí kiểm tra phù hợp.

### 3.1. Security recovery khác reliability recovery ở đâu?

Trong sự cố availability thuần túy, một rollback về version ổn định có thể là mitigation tốt. Trong security incident, trước khi rollback cần hỏi:

- Artifact “ổn định” có thực sự được build/signed từ nguồn tin cậy?
- CI/CD, registry, configuration hoặc IAM có nằm trong phạm vi nghi bị ảnh hưởng?
- Dữ liệu mà bản rollback sẽ đọc có bị sửa trái phép không?
- Credential đang bị nghi có bị tái sử dụng trong quá trình deploy?
- Có đủ telemetry để phát hiện hành vi tiếp diễn sau rollback?

Một hệ thống **chạy lại được** chưa chắc là **hệ thống được phép tin cậy để chạy production**.

## 4. Mô hình đánh đổi giữa an toàn, bằng chứng và tính liên tục

Có thể nhìn quyết định dưới ba trục:

1. **Safety/containment:** giảm xác suất và mức thiệt hại bảo mật tiếp diễn.
2. **Evidence integrity:** giữ khả năng xác minh sự kiện, phạm vi và nguyên nhân.
3. **Business continuity/correctness:** giảm thời gian gián đoạn và tránh hỏng dữ liệu nghiệp vụ.

```mermaid
flowchart TD
    A[Nghi vấn security incident + tác động dịch vụ] --> B[Đánh giá nguy cơ còn đang diễn ra]
    B --> C[Kiểm kê bằng chứng dễ mất và tài nguyên liên quan]
    C --> D[Ước lượng hậu quả người dùng / state / deadline]
    D --> E{Có nguy cơ tức thời gây hại lớn?}
    E -- Có --> F[Containment khẩn theo thẩm quyền, ghi tác động lên chứng cứ]
    E -- Chưa rõ hoặc chưa --> G[Thu bằng chứng phù hợp trước hành động phá hủy nếu an toàn]
    F --> H[Khôi phục bằng nguồn sạch và đường đo đáng tin]
    G --> I[Chọn containment hẹp + kế hoạch recovery]
    I --> H
    H --> J[Security validation + service validation + residual impact]
    J --> K{Còn rủi ro/thiếu kiểm chứng?}
    K -- Có --> B
    K -- Không --> L[Chuyển giai đoạn hoặc đóng theo policy]
```

Sơ đồ là cách **ra quyết định có điều kiện**, không yêu cầu chờ thu đủ chứng cứ khi một hành vi nguy hiểm đang tiếp diễn. Nếu tổ chức đã có emergency playbook, kích hoạt đúng playbook trước rồi cập nhật timeline và rà soát hậu quả.

### 4.1. Hành động ít phá hủy trước, khi phù hợp

Một số lựa chọn có thể đạt containment mà giữ lại nhiều khả năng điều tra hơn, chẳng hạn **giới hạn một quyền hoặc một đường kết nối có kiểm soát** thay vì lập tức xóa cả cluster. Tuy nhiên, “ít phá hủy” **không đồng nghĩa đủ an toàn**: một credential khác có thể vẫn còn hiệu lực hoặc traffic có thể đi qua đường khác.

Phải kiểm tra tính hiệu lực trên **đường thực sự bị nghi**, không chỉ trên dashboard cấu hình. Nếu một biện pháp hẹp không giảm được nguy cơ đang diễn ra, cần điều chỉnh nhanh theo thẩm quyền.

## 5. Điều gì bị mất khi ta thay đổi hiện trường?

Trong security incident, hệ điều hành, container, control plane và storage có những loại chứng cứ với độ bền khác nhau.

| Loại chứng cứ | Có thể chứa gì? | Hành động khiến dễ mất/đổi | Ghi chú bảo toàn |
| --- | --- | --- | --- |
| **Volatile runtime state** | Process/connection hiện hành, trạng thái bộ nhớ, task đang chạy | Restart, terminate VM/pod, kernel reboot | Phương pháp thu thập chuyên biệt do forensics quyết định |
| **Container/pod filesystem tạm** | Dữ liệu tạm, metadata phiên, logs trong container | Pod recreation, image rollout, garbage collection | Phân biệt ephemeral filesystem với persistent volumes |
| **Host/runtime audit** | Process events, agent status, connection metadata | Agent reset, rotate logs, rebuild host | Cần bảo toàn ở kho độc lập và xác minh tính toàn vẹn |
| **Cloud/IAM audit** | Actor, action, resource, quyền và thời gian | Thay logging/retention, quyền đọc, xóa trail | Giữ trong account/kho độc lập hơn nếu policy cho phép |
| **Application logs/traces** | Hành trình request, lỗi authorization, correlation IDs | Deploy đổi schema, retention quá ngắn, sampling | Giữ timestamp nguồn và ingestion time |
| **CI/CD provenance** | Commit, build, artifact digest, approval, runner context | Xóa runner/workflow history, build lại không lưu bản cũ | Lưu reference tới nguồn có kiểm soát quyền |
| **Database domain events** | Giao dịch, quyền và trạng thái được xác nhận | Replay sai, ghi đè, restore nhầm snapshot | Bảo toàn bản gốc và dùng source of truth |
| **Backups/snapshots** | Bản trạng thái theo mốc thời gian | Retention, overwrite, snapshot trên nguồn chưa tin cậy | Kiểm tra nguồn, mốc và integrity, không auto-trust |
| **Ticket/partner evidence** | Người báo, mốc tác động, logs độc lập | Hợp nhất/xóa ticket, dịch email không giữ header | Lưu bản gốc, nguồn và lịch sử chỉnh sửa |

**Không tự thực hiện thu thập volatile evidence trên production nếu không được đào tạo và ủy quyền.** Việc thu thập có thể thay đổi trạng thái, gây gián đoạn hoặc tạo dữ liệu nhạy cảm mới; cần theo playbook của Forensics/Security IR.

### 5.1. “Snapshot” không tự chứng minh mọi thứ

Snapshot một ổ đĩa, một VM hay một volume có thể có ích, nhưng không đương nhiên bao gồm:

- Memory hoặc connection state volatile.
- Logs nằm ở backend khác hoặc đã bị drop.
- Control-plane IAM/SSO activity bên ngoài VM.
- Event queue chưa commit ở hệ ngoài.
- Dữ liệu nhất quán tại một thời điểm giữa nhiều dịch vụ phân tán.
- Chứng cứ về quyền truy cập thực tế hoặc sự kiện trước snapshot.

Cần ghi rõ **snapshot chứng minh điều gì, không bao phủ điều gì và điều kiện nhất quán nào đã được áp dụng**. Không coi một snapshot là “sao lưu đầy đủ hiện trường”.

## 6. Bảo toàn chứng cứ đúng nghĩa: provenance, integrity, chain of custody

### 6.1. Nguyên tắc tối thiểu

Một chứng cứ có giá trị điều tra cần được mô tả bằng:

1. **Nguồn gốc:** service/account/host/region/dataset, loại dữ liệu và nguồn thu.
2. **Thời gian:** thời điểm sự kiện, thời điểm thu, thời điểm receiver nhận, UTC/offset và sai số.
3. **Người và phương pháp thu:** danh tính/nhóm được ủy quyền, công cụ và phiên bản/quy trình khi thích hợp.
4. **Tính toàn vẹn:** checksum/hash hoặc cơ chế kiểm soát sửa đổi, bản gốc và bản phân tích riêng.
5. **Nơi lưu:** kho được duyệt, mã tham chiếu, phân quyền, retention/legal hold khi phù hợp.
6. **Chuỗi chuyển giao:** ai truy cập/xuất/sao chép, thời điểm, mục đích và người nhận.
7. **Giới hạn:** mất dữ liệu, clock skew, sampling, nguồn có thể đã bị ảnh hưởng.
8. **Liên hệ incident:** ID, phạm vi, giả thuyết và quyết định dựa trên chứng cứ.

### 6.2. Ví dụ manifest chứng cứ

```yaml
# Ví dụ cấu trúc học tập, không phải quy trình thu thập forensic.
evidence_id: "EVD-2026-0042"
incident_id: "SEC-2026-018"
artifact_type: "cloud_iam_audit_export"
source:
  cloud_account_ref: "prod-account-redacted"
  region: "region-a"
  event_time_range_utc:
    from: "2026-12-01T01:00:00Z"
    to: "2026-12-01T02:00:00Z"
collected_at: "2026-12-01T02:13:04Z"
collected_by_role: "security-evidence-lead"
collection_method_ref: "approved-playbook-v3"
integrity:
  algorithm: "SHA-256"
  sha256: "<hash-được-tính-khi-thu>"
storage_ref: "restricted-evidence://SEC-2026-018/EVD-0042"
access_classification: "restricted"
known_limitations:
  - "Cloud audit chỉ bao phủ account và thời gian nêu trên"
  - "Chưa đối chiếu identity-provider logs"
```

Hash giúp phát hiện **bản đã thu có bị thay đổi** sau mốc băm hay không, nhưng **không chứng minh nguồn gốc trước lúc thu là trung thực** hoặc chứng cứ bao phủ mọi sự kiện. Việc tạo manifest/snapshot thực phải dựa vào hướng dẫn đã được phê duyệt, không tự lấy ví dụ này làm tiêu chuẩn pháp lý.

### 6.3. Ghi nhận hoạt động như một chuỗi sự kiện không xóa lịch sử

```text
02:10Z OBSERVED:
  Runtime alert trên workload checkout-worker region-a.
  Evidence ref: restricted-alert-582.
  Chưa xác nhận compromise.

02:12Z IMPACT:
  Queue age tăng và synthetic checkout fail; ước lượng tác động
  từ 02:08Z dựa trên dữ liệu hiện tại.

02:14Z DECISION:
  SIL yêu cầu không redeploy ngay khi chưa đánh giá evidence.
  Ops Lead kiểm tra tác động giao dịch pending.

02:16Z RISK UPDATE:
  Có dấu hiệu thao tác tiếp diễn; Security đánh giá cần containment khẩn.

02:18Z ACTION:
  Biện pháp containment được thực thi theo scope, có người phê duyệt.
  Ghi hậu quả lên volatile evidence và service.

02:23Z RECOVERY PLAN:
  Dựng worker pool từ artifact/provenance tin cậy; không tái dùng
  credential bị nghi.

02:40Z SERVICE CHECK:
  SLI cải thiện, queue tồn chưa xử lý xong.

03:10Z SECURITY CHECK:
  Không còn activity nghi vấn trong phạm vi đã kiểm tra; audit đủ mới.
  Điều tra nguồn gốc và phạm vi dữ liệu vẫn tiếp tục.
```

Ghi nguyên câu “chưa xác nhận compromise” tại 02:10, dù đến 04:00 điều tra chứng minh có sự cố thật. Sau này bổ sung mục **RECONSTRUCTED** với nguồn, không ghi đè quan sát/giả thuyết ban đầu.

## 7. “Contain trước hay giữ bằng chứng trước?” là câu hỏi thiếu điều kiện

Hai câu trả lời cực đoan đều sai:

- **“Luôn lấy đủ chứng cứ rồi mới cô lập.”** Có thể kéo dài rò rỉ dữ liệu hoặc hành vi phá hoại đang diễn ra.
- **“Luôn cô lập/xóa ngay, chứng cứ tính sau.”** Có thể làm mất cơ sở xác định phạm vi, bỏ sót quyền/tài nguyên còn liên quan, hoặc gây thêm mất dữ liệu.

Quyết định thực tế dựa trên **nguy cơ tiếp diễn, khả năng bảo toàn trong thời gian an toàn, độ tin cậy nguồn và thẩm quyền**.

### 7.1. Ma trận quyết định

| Tình huống | Ưu tiên trước mắt | Ví dụ hướng xử lý |
| --- | --- | --- |
| Có bằng chứng đáng tin hành vi phá hoại/đọc dữ liệu trái phép **đang tiếp diễn** và thiệt hại lớn | **Containment khẩn** có phạm vi, ghi nhận chứng cứ khả thi mà không trì hoãn nguy hiểm | Hạn chế quyền/đường truy cập theo playbook; thu thập phần khả thi; đánh giá tác động |
| Chỉ có anomaly, chưa thấy hậu quả, hệ ổn định và đủ thời gian | **Kiểm chứng và bảo toàn** trước thay đổi có thể xóa chứng cứ | Đối chiếu approval, audit độc lập, inventory; forensics quyết định thu thập |
| Một workload đang lỗi và chứa giao dịch in-flight | **Cân bằng containment và correctness** | Đánh giá state, idempotency, khả năng drain/cách ly có kiểm soát |
| Nghi CI/registry bị can thiệp, chưa có outage | **Đóng băng thay đổi rủi ro cao**, kiểm tra nguồn tin cậy | Tạm dừng rollout liên quan; bảo toàn provenance; dựng đường release sạch |
| Audit log không còn dữ liệu trong lúc có nghi vấn | **Khôi phục visibility và giảm phơi nhiễm** | Nguồn log độc lập, expected source check, hạn chế thay đổi không cần thiết |
| Người dùng đã outage diện rộng do containment | **Phục hồi từ đường sạch** song song với Security IR | SRE kiểm tra dữ liệu/credential/artifact đích; IC theo dõi SLI và rủi ro |

### 7.2. Chấp nhận rủi ro phải ghi lại

Nếu IC/SIL quyết định cô lập sớm dù có thể mất volatile evidence, ghi:

- Nguy cơ hiện tại và cơ sở tin cậy.
- Thiệt hại nếu chờ.
- Bằng chứng dự kiến mất và phần đã giữ.
- Những phương án khác được cân nhắc.
- Người phê duyệt, thời điểm và phạm vi.
- Điều kiện kiểm chứng rằng hành động đã ngăn đúng nguy cơ.
- Tác động tới người dùng/dữ liệu và kế hoạch khắc phục.

Không nên đánh giá quyết định chỉ theo **kết quả biết được sau điều tra**; postmortem phải xem bằng chứng và lựa chọn **có sẵn tại thời điểm ra quyết định**.

## 8. Ma trận tác động của các thao tác SRE thường gặp

| Thao tác | Hỗ trợ recovery? | Có thể hỗ trợ containment? | Rủi ro cho chứng cứ và nghiệp vụ |
| --- | --- | --- | --- |
| **Restart process/service** | Có thể xử lý deadlock hoặc lỗi runtime | Không đáng tin để cắt mọi hành vi trái phép | Mất process state, reset connection; rủi ro retry trùng |
| **Delete/recreate pod** | Tạo instance mới | Có thể loại workload đang chạy nhưng quyền còn tồn | Mất ephemeral state/log; điều kiện gây hại có thể tái diễn |
| **Terminate VM** | Có thể hỗ trợ thay bằng máy sạch | Ngăn VM tiếp tục xử lý | Mất volatile evidence; data/state trên máy cần đánh giá |
| **Rollback application** | Khôi phục phiên bản trước | Chỉ nếu artifact đích đáng tin và lỗi liên quan version | Rollback từ pipeline bị nghi có thể không an toàn; schema migration |
| **Rebuild từ image tin cậy** | Có, nếu CI/provenance đủ tin | Có thể loại thay đổi runtime không mong muốn | Có thể xóa hiện trường; phải rà secret/IAM/dữ liệu |
| **Rotate/revoke credential** | Có thể là điều kiện phục hồi an toàn | Có thể chặn danh tính bị lạm dụng | Service khác mất quyền; session cũ có thể còn; audit cần bảo toàn |
| **Failover traffic** | Giảm tác động availability | Có thể tránh vùng bị nghi nếu thật sự độc lập | Đích chia sẻ credential/artifact hoặc replication sai dữ liệu |
| **Restore database/volume** | Phục hồi trạng thái trước lỗi | Có thể loại thay đổi dữ liệu sai sau khi xác minh | Ghi đè chứng cứ và giao dịch hợp lệ mới; có thể tái nhiễm |
| **Flush queue/delete DLQ** | Có thể giảm backlog nhìn thấy | Thường không phải containment đúng nghĩa | **Rất nguy hiểm**: mất thao tác và bằng chứng, phá đối soát |
| **Tắt logging để giảm tải** | Có thể giảm chi phí ngắn hạn | Không | Tạo khoảng mù bảo mật và mất khả năng chứng minh |
| **Snapshot/thu thập theo playbook** | Hỗ trợ điều tra, chưa trực tiếp phục hồi | Có thể hỗ trợ quyết định containment | Tác động I/O, trạng thái, dữ liệu nhạy cảm; cần thẩm quyền |
| **Tạm dừng CI/CD** | Giảm rủi ro rollout sai | Có thể chặn kênh supply-chain nghi vấn | Cản release bản vá nếu dừng quá rộng |

Bảng này **không phải chỉ dẫn thao tác trực tiếp**; hiệu quả phụ thuộc runtime, loại lưu trữ, state và kiểm soát thực tế. Lưu ý một thao tác vừa hỗ trợ containment vừa gây outage có thể vẫn là lựa chọn đúng nếu rủi ro lớn, nhưng cần quyết định có căn cứ.

## 9. Phân vai giữa Incident Commander, Security và Operations

### 9.1. Một mục tiêu điều phối, nhiều quyền chuyên môn

| Vai trò | Quyền và trách nhiệm chính |
| --- | --- |
| **Incident Commander (IC)** | Điều phối mục tiêu, severity, workstreams, quyết định xuyên nhóm, timeline và nhịp cập nhật |
| **Security Incident Lead (SIL)** | Đánh giá nghi vấn, phạm vi, containment/eradication, tính đủ của security validation |
| **Operations/SRE Lead** | SLI/SLO, dependency, change risk, queue/state, phương án recovery và thực thi production theo thẩm quyền |
| **Forensics/Evidence Lead** | Xác định chứng cứ cần bảo toàn, phương pháp thu, chain of custody và giới hạn |
| **Cloud/IAM/Identity Owner** | Roles, tokens, sessions, policy, network và các đường quyền liên quan |
| **Data/Domain Owner** | Source of truth, consistency, rollback/replay, dữ liệu nhạy cảm và tác động correctness |
| **Privacy/Legal/Compliance** | Nghĩa vụ giữ chứng cứ, đánh giá dữ liệu, thông báo theo pháp luật/hợp đồng áp dụng |
| **Communications/Support** | Thông điệp được duyệt, triệu chứng khách hàng, cảnh báo workaround an toàn |
| **Scribe/Timeline Owner** | Ghi ai nói gì, bằng chứng nào, quyết định nào, mốc thời gian và điều chưa biết |

Không để SIL và Ops Lead ra **hai lệnh trái nhau** cho cùng một tài nguyên. IC thống nhất quy trình phê duyệt; quyết định chuyên môn bảo mật và thay đổi sản xuất cần đúng thẩm quyền được ủy quyền. Trong trường hợp nguy hiểm tức thời, playbook có thể cho phép containment khẩn và cập nhật điều phối ngay sau.

### 9.2. RACI minh họa

| Công việc | IC | Security/SIL | SRE/Ops | Forensics | Data/Privacy |
| --- | --- | --- | --- | --- | --- |
| Mở incident và phân luồng phối hợp | **A** | R/C | R/C | I | I |
| Đánh giá nguy cơ bảo mật đang tiếp diễn | C | **A/R** | C | C | C |
| Đánh giá tác động reliability/state | C | C | **A/R** | I | R/C |
| Xác định yêu cầu giữ chứng cứ | I | **A** | C | **R** | C |
| Phê duyệt containment bảo mật | C | **A** theo policy | C/R | C | C |
| Thực thi production change | A/C theo điều phối | C/A với security impact | **R/A** theo change authority | C | C |
| Khôi phục dữ liệu đúng/đủ | C | C | **R** | C | **A** cho domain data |
| Xác nhận security clearance | I | **A/R** | C | C | C |
| Xác nhận service recovery | I | C | **A/R** | I | C |
| Quyết định đóng/chuyển giai đoạn | **A** | Đồng ý security gates | Đồng ý service gates | C | C |

**R** là thực hiện, **A** là chịu trách nhiệm quyết định, **C** là tham vấn, **I** là thông báo. Bảng có thể có nhiều “A” ở các phạm vi **quyền khác nhau**, không phải hai người cùng có quyền cao nhất cho một thao tác. Trước sự cố phải làm rõ cách giải quyết bất đồng và escalation.

## 10. Nhịp quyết định khi sự cố đang diễn ra

Một sự cố có nguy cơ bảo mật và reliability nên chạy **hai luồng song song, một nhật ký chung**:

```mermaid
flowchart LR
    T[Incident Command chung] --> S[Luồng Security IR]
    T --> O[Luồng Ops/SRE]
    S --> E[Bằng chứng / phạm vi / containment]
    O --> R[SLI / dữ liệu / reliability recovery]
    E --> C[Decision checkpoint]
    R --> C
    C --> A[Biện pháp được phê duyệt]
    A --> V[Security + Service validation]
    V --> T
```

### 10.1. Các checkpoint bắt buộc

- **Trước restart/terminate/replace** tài nguyên nghi vấn, nếu có thể bảo toàn an toàn.
- **Trước thu hồi credential rộng**, đặc biệt account dùng chung giữa nhiều service.
- **Trước failover/rollback** vào môi trường/artifact chưa được xác minh.
- **Trước restore/replay** có thể ghi đè trạng thái dữ liệu hoặc gây giao dịch trùng.
- **Trước thay retention hoặc cấu hình log/audit** trong khoảng điều tra.
- **Trước thông báo công khai** về rò rỉ hoặc phạm vi ảnh hưởng.
- **Trước tuyên bố security recovery hoặc đóng incident**.

Tương tác thông thường như xem metrics, kiểm tra owner, đọc audit qua quyền được cấp không cần họp đầy đủ cho mỗi bước. IC cần tách **decision checkpoints** khỏi hoạt động điều tra độc lập để giảm chậm trễ.

### 10.2. Mẫu phiếu quyết định

```text
DECISION ID: DEC-017
Incident: SEC-2026-018
Proposed action: [ví dụ hạn chế quyền một service account]
Reason: [dấu hiệu + rủi ro hành vi còn diễn ra]
Confidence: [observed / suspected / confirmed / unknown]
Scope: [service/account/region/credential]
Evidence to preserve: [IDs; trạng thái chưa thu]
Possible service impact: [API, batch, retry, queue, deadline]
Alternatives considered: [hạn chế hẹp / chuyển traffic / chờ thêm]
Decision authority: [role, người phê duyệt, UTC]
Executor: [owner, change reference]
Verification: [audit không còn activity; SLI/queue ổn]
Fallback/rollback: [điều kiện và owner, không tái mở đường nguy hiểm]
Follow-up: [mốc đánh giá lại + người chịu trách nhiệm]
```

Bản ghi không đòi hỏi mọi thông tin phải chắc chắn. Quan trọng là **quyết định có mục tiêu, scope, người chịu trách nhiệm và phép xác minh**.

## 11. RTO/RPO quan trọng, nhưng không được lấn át điều kiện an toàn

### 11.1. RTO và RPO có ý nghĩa gì?

- **RTO — Recovery Time Objective:** mục tiêu thời gian để khôi phục dịch vụ/quy trình đến mức hoạt động được định nghĩa sau một sự cố gián đoạn.
- **RPO — Recovery Point Objective:** mức dữ liệu có thể chấp nhận mất theo khoảng thời gian khi khôi phục từ một điểm sao lưu/khôi phục.

Ví dụ một dịch vụ có **RTO 1 giờ, RPO 5 phút** theo kế hoạch liên tục kinh doanh. Nếu phát hiện bản backup mới nhất đã bị can thiệp hoặc thiếu integrity, khôi phục theo RTO bằng cách mở dữ liệu sai có thể gây hậu quả nghiêm trọng hơn outage.

**RTO/RPO là mục tiêu quản trị phục hồi, không phải giấy phép bỏ qua security gates.** Khi trade-off vượt khả năng chấp nhận rủi ro của policy, IC cần ghi escalation và quyết định có thẩm quyền.

### 11.2. Ví dụ định lượng

Một database nhận 120 giao dịch hợp lệ mỗi phút. Bản backup đáng tin gần nhất cách hiện tại 20 phút. **Nếu** chọn restore từ backup mà không có replay đối soát, có thể có tối đa khoảng:

\[
120 \times 20 = 2\,400\text{ giao dịch}
\]

…nằm ngoài snapshot theo giả định tốc độ đều. Con số **2.400 không phải số giao dịch chắc chắn mất**: có thể tồn tại WAL/event log, ledger, replication hoặc nguồn đối soát để phục hồi; cũng có thể có giao dịch đã được xác nhận tới người dùng nhưng chưa có trong backup. Vì vậy cần dựng kế hoạch **reconciliation, replay có idempotency, cutoff/watermark và bằng chứng nhất quán**, không coi RPO đơn thuần là được phép mất tất cả.

### 11.3. Mục tiêu an toàn và RTO có thể xung đột

| Tình huống | Phục hồi nhanh đề xuất | Rủi ro bảo mật/correctness | Cách đánh giá |
| --- | --- | --- | --- |
| Phục hồi từ backup gần nhất | Downtime ngắn | Backup có thể đã bị sửa hoặc chứa điều kiện gây hại | Kiểm tra trust, integrity, recovery point và audit |
| Dựng lại từ image sẵn có | Có ngay replica | Registry/build pipeline có thể thuộc phạm vi nghi vấn | Kiểm tra provenance và secret mới |
| Chuyển sang vùng khác | Giảm availability impact | Vùng dùng chung IAM/credential hoặc data replication sai | Kiểm tra failure domain và state |
| Tiếp tục chạy workload nghi vấn | Tránh outage | Hành vi đang gây rủi ro có thể tiếp diễn | Security lead đánh giá nguy cơ và containment |
| Cô lập mọi service dùng chung role | Giảm nhanh mặt phơi nhiễm | Gây outage nhiều hệ và ảnh hưởng backup/recovery | Tìm scope hẹp có hiệu lực hoặc chấp nhận outage có căn cứ |

## 12. Tính toàn vẹn dữ liệu: điều kiện phục hồi dễ bị bỏ quên

Khi nghi có hành vi sửa dữ liệu hoặc malware, **dịch vụ đọc/ghi được** chưa chứng minh dữ liệu đúng. Phải phân biệt:

- **Availability:** hệ thống trả lời được.
- **Freshness:** dữ liệu đủ mới.
- **Completeness:** không thiếu bản ghi/sự kiện hợp lệ.
- **Correctness:** giá trị, quyền và mối liên hệ nghiệp vụ đúng.
- **Authorization:** chủ thể đọc/ghi được dữ liệu đúng quyền.
- **Auditability:** có đủ dấu vết tin cậy cho các thay đổi.

### 12.1. Reconciliation khi khôi phục

Với pipeline thanh toán, phải đối chiếu theo **operation ID hoặc business key**, không chỉ tổng lượng request:

1. Danh sách giao dịch đủ điều kiện và thời điểm cutoff.
2. Sự kiện chấp nhận/authorize/settle từ nguồn có thẩm quyền.
3. Kết quả đơn hàng đã xác nhận tới người dùng.
4. Giao dịch pending, DLQ, retry và idempotency keys.
5. Những thay đổi trong khoảng nghi vấn có thể cần đảo/ngăn tiếp diễn.
6. Kết quả sau replay/backfill, có kiểm soát tránh charge trùng.

Không xóa queue hoặc DLQ cho “dashboard về 0 backlog” khi chưa đối soát. Có thể chính chúng chứa **chứng cứ** lẫn **trạng thái cần phục hồi**.

### 12.2. Điểm phục hồi “sạch” không chỉ là snapshot có checksum đúng

Checksum xác minh blob chưa đổi sau khi được lưu; không xác minh nội dung lúc tạo đã an toàn. Một bản snapshot được tạo **sau khi dữ liệu bị thay đổi trái phép** vẫn có checksum hợp lệ. Cần đánh giá:

- Timeline của hoạt động nghi vấn so với mốc backup.
- Integrity checks và audit về các bản ghi nhạy cảm.
- Quyền của principal có thể tác động backup.
- Tính bất biến/độc lập của storage và catalog.
- Khả năng dựng môi trường thử để xác minh trước production.
- Dữ liệu hợp lệ phát sinh sau mốc restore phải phục hồi ra sao.

## 13. Cloud/IAM: cô lập danh tính không đồng nghĩa khôi phục sạch

### 13.1. Những điều cần xét khi thu hồi một credential

Nếu một access key có dấu hiệu bị dùng trái phép:

- Chủ sở hữu thực và ứng dụng phụ thuộc là ai?
- Những phiên/tokens ngắn hạn liên quan còn hiệu lực theo cơ chế nào?
- Có role/policy/trust relationship mới hoặc credential phụ được tạo?
- Những API thay đổi dữ liệu/cấu hình đã thực thi thành công?
- Có account/vùng khác bị ảnh hưởng?
- Audit trail có đầy đủ, có bị tắt hay đi qua cùng account nghi vấn?
- Quy trình deploy/recovery có vô tình dùng lại secret cũ?

Thu hồi key có thể là containment quan trọng, nhưng **không phải toàn bộ recovery**. Sau đó cần kiểm tra **quyền, artifact, session, state và kết quả nghiệp vụ**.

### 13.2. Phối hợp để hạn chế outage

Một service account dùng chung cho checkout, invoice và backup là một thiết kế tạo blast radius lớn. Khi cần revoke:

- Security đánh giá rủi ro tiếp diễn và phạm vi phải chặn.
- Ops lập bản đồ dependency, ước lượng downtime/state impact.
- IAM owner đề xuất cách thay credential có kiểm soát và giới hạn quyền.
- Data owner xác định có job đang commit/đối soát không.
- IC phê duyệt thứ tự và ghi tác động nếu phải chấp nhận gián đoạn.

Sau incident, action item có thể là **tách danh tính theo service**, thu hẹp quyền, credential ngắn hạn và diễn tập rotation, thay vì chỉ thêm một cảnh báo.

## 14. Kubernetes/containers: “xóa pod” không phải forensic hay eradication

Một pod có thể chạy trên node dùng chung, mount persistent volume, sử dụng service account token, gọi API cloud và gửi logs tới hệ riêng. Khi phát hiện tín hiệu đáng ngờ, phải xác định ranh giới nào thực sự bị ảnh hưởng.

| Thành phần | Vấn đề cần hỏi trước recovery |
| --- | --- |
| **Pod/container** | Có state tạm nào dễ mất? Image digest nào đang chạy? |
| **Node/runtime** | Có dấu hiệu ảnh hưởng tới node khác hay chỉ một container? |
| **ServiceAccount/RBAC** | Pod dùng quyền nào, có phát sinh role binding/token mới không? |
| **Persistent volumes** | Dữ liệu nào còn lưu, có integrity/cutoff và bản sao an toàn? |
| **Network policy/egress** | Những đường nào cần kiểm soát mà không cắt toàn bộ service? |
| **CI/registry** | Artifact khởi tạo pod mới có được chứng thực không? |
| **Audit/logs** | Log nằm ở đâu, còn đủ không, collector có khỏe không? |
| **Readiness/liveness** | Probes có chỉ đo HTTP hay kiểm tra hành trình và quyền? |

Nếu pod bị xóa và controller lập tức tạo lại từ cùng cấu hình/secret nghi vấn, hành vi có thể **tái diễn**; trong khi chứng cứ của pod cũ đã mất. Để khôi phục đúng, cần **nguyên nhân/cấu hình/quyền và artifact được tin cậy** trong phạm vi Security IR đã xác định.

### 14.1. Quy trình câu hỏi trước hành động

```text
1. Tín hiệu là gì, nguồn có đáng tin không?
2. Hành vi đang tiếp diễn và rủi ro đến mức nào?
3. Cần giữ trạng thái gì trước khi mutate pod/node?
4. Cô lập traffic hay thay đổi identity có hiệu lực đủ không?
5. Worker đang xử lý job nào, có idempotency/checkpoint không?
6. Pool mới có artifact, secret, policy và node đủ tin cậy không?
7. Ai phê duyệt? Ai thực thi? Kế hoạch rollback an toàn?
8. Dùng audit + synthetic + domain outcomes nào xác nhận?
```

Bảng này là **câu hỏi điều phối**, không thay thế playbook forensic hoặc runbook Kubernetes cụ thể. Tổ chức phải thử trước cách cô lập và recovery trong môi trường có kiểm soát.

## 15. CI/CD và software supply chain: recovery gate về provenance

Một đợt rollback/redeploy sau nghi vấn supply-chain cần xác minh:

1. **Source:** commit, branch protection, quyền người duyệt, tag/release đã được kiểm tra.
2. **Build:** runner/workflow, dependencies, artifact digest, attestation/signature theo cơ chế doanh nghiệp.
3. **Storage:** registry/package repository và quyền publish có thuộc phạm vi nghi vấn không?
4. **Deploy:** release authority, IaC/config và secret dùng ở môi trường đích.
5. **Runtime:** image chạy thực tế khớp artifact đã xác minh.
6. **Outcome:** SLI, security controls, authorization, domain correctness hoạt động đúng.
7. **Monitoring:** provenance và deployment/audit logs vẫn được thu đủ.

Nếu CI/CD bị nghi lộ, không tự rebuild trên **chính runner** bị nghi rồi coi artifact mới là sạch. Cần một **đường build và kiểm chứng có tin cậy phù hợp** theo phương án Security và release owner phê duyệt.

### 15.1. Tạm dừng release không có nghĩa mất khả năng vá khẩn

Một pause toàn bộ pipeline có thể chặn cả bản vá cần thiết. Nên chuẩn bị trước quy trình **emergency trusted release path** với quyền tối thiểu, kiểm toán và phê duyệt đặc biệt; không tự dựng đường bypass review/signature trong lúc sự cố.

## 16. Backup, phục hồi dữ liệu và rủi ro mã hóa/phá hoại

Với dấu hiệu ransomware hoặc sửa dữ liệu bất thường, quyết định phục hồi dữ liệu đòi hỏi phối hợp Security IR, storage/DB owner, data owner và IC.

### 16.1. Những kiểm tra trước restore

- Xác định **thời điểm nghi vấn bắt đầu** với khoảng sai số; đừng chọn “backup mới nhất” tự động.
- Kiểm tra bản backup có bị ảnh hưởng bởi cùng identity/storage account không.
- Kiểm tra trạng thái immutability, retention, catalog và khả năng truy cập từ môi trường sạch.
- Kiểm tra integrity của nội dung và khả năng khôi phục thử.
- Xác định dữ liệu hợp lệ phát sinh sau mốc restore, WAL/journal/event logs còn dùng được không.
- Xác định quyền/secret phải thay trước khi mở lại.
- Kiểm tra yêu cầu lưu giữ bản dữ liệu bị nghi cho điều tra.
- Xác định ngưỡng **RTO/RPO** và quyết định chấp nhận rủi ro nếu không thể đạt đồng thời.

### 16.2. Không restore đè ngay nguồn chứng cứ

Nếu khả thi và theo playbook, giữ dữ liệu gốc/snapshot phục vụ điều tra và thực hiện phục hồi vào **môi trường/đích được kiểm soát** rồi xác minh trước khi cutover. Nhưng điều này phụ thuộc chi phí, thời gian và rủi ro; khi outage đe dọa hoạt động thiết yếu, IC/Security có thể cho phép phương án khác và **ghi lý do cùng bằng chứng có thể mất**.

### 16.3. Tiêu chí khôi phục dữ liệu

| Điều kiện | Cách chứng minh |
| --- | --- |
| Nguồn backup được chấp nhận | Provenance, quyền, thời điểm và integrity theo policy |
| Không tái đưa điều kiện gây hại | Security checks về quyền, artifact, cấu hình và đường truy cập |
| Dữ liệu nhất quán | Domain invariants, reconciliation, kiểm thử schema và kết quả nghiệp vụ |
| Không làm mất thao tác mới | Cutoff/watermark, WAL/event reconciliation, idempotent replay |
| Phát hiện hoạt động tái diễn | Audit, EDR, logging và cảnh báo mới đủ bao phủ |
| Đáp ứng người dùng | Synthetic E2E, SLI có mẫu đáng tin, support/partner xác nhận |
| Hậu quả tồn có owner | Danh sách record/job chưa xử lý, trách nhiệm và deadline |

## 17. Điểm mù: monitoring và log có thể cũng bị ảnh hưởng

Nếu hệ giám sát/audit chia sẻ credential, account, DNS hoặc vùng với hệ nghi bị ảnh hưởng, “không còn dấu hiệu bất thường” có thể chỉ là **không còn dữ liệu**.

### 17.1. Ba thuộc tính cần kiểm tra

- **Presence:** nguồn audit/metric/EDR nào **đáng lẽ có** và hiện còn?
- **Freshness:** sự kiện/heartbeat mới có tới theo nhịp kỳ vọng không?
- **Completeness:** có thiếu account, region, namespace, service, phiên bản hoặc tenant nào không?

Một collector khỏe không chứng minh exporter đã phát **đủ** các sự kiện bảo mật; một dashboard SLI xanh không chứng minh dữ liệu chưa bị đọc sai quyền.

### 17.2. Kết hợp nguồn độc lập

Các nguồn đối chiếu có thể gồm:

- Cloud audit lưu ở account với quyền tách biệt.
- Identity provider logs, credential issuance/revocation records.
- Domain ledger và đối soát dữ liệu.
- Synthetic từ ngoài vào, RUM và support/partner phản ánh.
- Registry/provenance hoặc backup catalog được kiểm soát riêng.
- Security controls và paging canary/receiver ngoài băng.

Cần đánh giá **failure domain dùng chung**. Hai dashboard cùng đọc một backend không phải hai bằng chứng độc lập.

### 17.3. Cảnh báo khi mất khả năng quan sát

```promql
# Ví dụ: nguồn audit liên tục được kỳ vọng nhưng mất toàn bộ
# heartbeat trong một cửa sổ. Metric và labels là giả định.
absent_over_time(
  security_audit_heartbeat_timestamp_seconds{
    account="production-critical",
    source="cloud-audit"
  }[10m]
)
```

Rule này chỉ phát hiện **cả nhóm selector không có mẫu**, không tự phát hiện thiếu 1/4 region nếu 3 region còn xuất dữ liệu. Cần expected-source inventory/coverage và kiểm tra đường giao alert độc lập. Không để no-data của hệ audit trở thành trạng thái “không có sự cố”.

## 18. Recovery gates: các điều kiện phải đạt trước khi mở lại

Dùng mô hình **nhiều cổng kiểm chứng**, không dựa một chỉ số `Ready`:

| Gate | Câu hỏi | Owner kiểm chứng |
| --- | --- | --- |
| **G1 — Threat containment** | Đường truy cập/hành vi gây nguy cơ đã được kiểm soát ở phạm vi đã xác minh? | SIL/IAM/security |
| **G2 — Trusted execution** | Hệ điều hành, image, artifact, CI, config, secret được xác minh phù hợp để chạy lại? | Security + Platform/Release |
| **G3 — Data integrity** | Dữ liệu đúng, không thiếu, không sai quyền, có kế hoạch replay đối soát? | Data owner + SRE |
| **G4 — Evidence preserved** | Chứng cứ cần giữ đã được thu hoặc chấp nhận mất có thẩm quyền và audit? | Forensics/Evidence Lead |
| **G5 — Observability restored** | Audit/metrics/logs/alerts mới, đủ scope và notification hoạt động? | Observability + Security |
| **G6 — User outcome** | Synthetic/SLI và các hành trình trọng yếu đạt điều kiện chấp nhận? | Service owner/SRE |
| **G7 — Residual impact** | Backlog, pending, dữ liệu sai, việc khách hàng cần làm đã xử lý hoặc giao owner? | Domain owner/Support |
| **G8 — Communications & obligations** | Các thông điệp, nghĩa vụ liên quan và quyết định theo policy được xử lý? | Comms/Privacy/Legal/IC |

Một gate có thể được **miễn/điều chỉnh theo chính sách** trong tình huống khẩn hoặc khi phạm vi không liên quan, nhưng phải ghi ai chấp nhận rủi ro và giám sát bù. Không tự quyết “đã sạch” khi Security IR chưa đánh giá G1/G2/G4.

### 18.1. Checklist release-to-production

```text
[ ] Security lead xác nhận phạm vi containment đang có hiệu lực.
[ ] Hệ đích/artifact/config/identity không nằm trong trust gap chưa giải quyết.
[ ] Có phương án và chứng cứ phục hồi dữ liệu đúng/đủ.
[ ] Bản chứng cứ cần giữ đã được quản lý hoặc exception được duyệt.
[ ] Audit, SLI, logs, synthetic và đường page hoạt động.
[ ] Thử nghiệm ở phạm vi nhỏ có kết quả đúng với dữ liệu an toàn.
[ ] Capacity/dependencies của pool mới đạt yêu cầu.
[ ] Giao dịch pending/retry có idempotency và reconciliation.
[ ] Có rollback/fallback không tái đưa rủi ro bảo mật.
[ ] Ops và Security thông báo điều kiện đã đạt/chưa đạt cho IC.
[ ] IC chốt mở rộng traffic theo policy, ghi timestamp và owner.
[ ] Tiếp tục monitoring sau cutover để phát hiện tái diễn.
```

Không coi checklist này là bằng chứng độc lập; mỗi mục phải có **reference và tiêu chí chấp nhận**.

## 19. Mẫu trạng thái kép trong Incident Command

Một incident có thể có:

- **Security state:** suspected → contained → investigation ongoing → eradication verified → monitoring/closed.
- **Service state:** impacted → mitigating → recovering → restored → residual reconciliation.
- **Evidence state:** not assessed → preservation in progress → secured with limitations → available for investigation.

```mermaid
flowchart TD
    A[Security incident + service impact] --> B[Security: suspected]
    A --> C[Service: degraded]
    A --> D[Evidence: needs preservation]
    B --> E[Contained; scope still investigated]
    C --> F[Mitigation / clean recovery]
    D --> G[Evidence secured with provenance]
    E --> H[Security validation]
    F --> I[SLI/domain validation]
    G --> H
    H --> J[IC decision]
    I --> J
    J --> K[Recovery accepted or next actions owned]
```

Không dùng một nhãn duy nhất `RESOLVED` cho mọi chiều. Nếu Security đã contained nhưng dịch vụ vẫn outage, khách hàng vẫn cần thông tin và SRE vẫn cần ownership. Nếu dịch vụ đã khỏe nhưng rủi ro bảo mật còn chưa đánh giá, incident có thể cần tiếp tục hoặc chuyển sang case chuyên trách có owner theo policy.

### 19.1. Mốc thời gian khác nhau

| Mốc | Ý nghĩa |
| --- | --- |
| `security_contained_at` | Biện pháp đã ngăn activity trong phạm vi xác minh |
| `evidence_preserved_at` | Bằng chứng cần thiết được đưa vào kho bảo vệ theo kế hoạch |
| `service_impact_ended_at` | Hành trình người dùng ngừng chịu lỗi mới |
| `residual_cleared_at` | Giao dịch tồn/dữ liệu sai/backlog đã xử lý hoặc chuyển owner |
| `security_recovery_verified_at` | Kiểm tra quyền, artifact, integrity, telemetry và rủi ro tái diễn đạt điều kiện |
| `incident_closed_at` | Quyết định hành chính theo chính sách sau khi các luồng có kết luận |

Các mốc có thể đến **không theo thứ tự cố định**. Ví dụ phục hồi service từ pool sạch có thể hoàn tất trước toàn bộ điều tra chứng cứ cũ.

## 20. Case study A: worker thanh toán bị nghi, khách hàng đang chờ

### 20.1. Bối cảnh giả định

Một hệ thống checkout có API trả HTTP 202, queue và worker xử lý callback thanh toán. Runtime detection báo hành vi lạ trên một worker, cùng lúc có request đi tới destination mạng không có trong inventory. Worker này cũng đang giữ 80 thao tác đang xử lý; xóa ngay có thể tạo pending hoặc retry trùng. Mọi số liệu và mốc sau đều **giả định phục vụ đào tạo**.

| Mốc UTC | Tín hiệu | Hướng đánh giá |
| --- | --- | --- |
| **09:00** | Checkout SLI bình thường; 4 worker theo inventory | Baseline |
| **09:04** | Runtime alert trên worker W-3, chưa xác minh compromise | Ghi nguồn, evidence và độ tin cậy |
| **09:06** | Egress tới destination không thuộc baseline | Kiểm tra change/vendor hợp lệ, risk đang diễn ra |
| **09:08** | Queue lag tăng; W-3 có 80 thao tác in-flight | Rủi ro dịch vụ và dữ liệu song song |
| **09:10** | Security on-call và SRE ACK; IC lập bridge | Giao SIL, Ops Lead, Evidence Lead |
| **09:12** | SIL đánh giá có nguy cơ hoạt động tiếp diễn | Cân nhắc containment khẩn, không chờ root cause |
| **09:14** | Evidence Lead nêu phần chứng cứ volatile; SRE nêu tác động terminate | Decision checkpoint |
| **09:16** | IC/SIL/Ops phê duyệt biện pháp có phạm vi theo policy | Ghi trách nhiệm, side effects và bằng chứng có thể mất |
| **09:20** | Worker W-3 không tiếp nhận công việc mới và đường rủi ro được kiểm soát theo biện pháp được duyệt | Xác minh hành vi, không chỉ trạng thái rule |
| **09:24** | Pool worker mới từ artifact tin cậy, identity/secret đã kiểm tra | Recovery bắt đầu theo gate |
| **09:31** | Synthetic checkout pass, SLI mới cải thiện; vẫn còn pending | Chưa đóng tác động tồn |
| **09:46** | Reconciliation 80 thao tác bảo đảm không charge trùng | Đạt một điều kiện correctness quan trọng |
| **10:15** | Audit kiểm tra hành vi không còn tái diễn trong phạm vi; chứng cứ đã lưu | Containment/visibility được xác minh, điều tra tiếp |
| **Sau đó** | Security hoàn tất đánh giá tài khoản, node và các data access liên quan | Quyết định security recovery riêng |

### 20.2. Ba phương án phải được so sánh

**Phương án 1 — Xóa pod/worker ngay, deploy lại.** Có thể đưa worker mới lên nhanh nhưng dễ làm mất trạng thái, phá in-flight handling và không cắt hết credential/đường truy cập nguy hiểm. Chỉ phù hợp khi policy và nguy cơ chấp nhận, không nên là phản xạ mặc định.

**Phương án 2 — Giữ nguyên vô thời hạn để thu mọi chứng cứ.** Có thể tốt cho forensic nhưng nguy hiểm nếu có hoạt động gây hại đang diễn ra; người dùng vẫn có thể chịu tác động và dữ liệu bị đọc/sửa tiếp.

**Phương án 3 — Containment có scope và recovery song song.** Security lead đánh giá rủi ro, Evidence Lead chỉ ra mục cần thu khả thi, Ops Lead xem state/idempotency, IC ghi quyết định và giám sát. Đưa traffic sang pool **đã được kiểm chứng** chứ không đơn thuần “pool còn sống”; đối soát giao dịch.

Phương án 3 thường là mô hình **phối hợp ra quyết định** hữu ích, nhưng không có quy tắc cố định áp dụng cho mọi tình huống. Nếu rủi ro tiếp diễn nghiêm trọng, biện pháp mạnh hơn có thể cần ngay; ghi rõ vì sao.

### 20.3. Tính toán impact và residual risk

Giả sử trong 10 phút có 2.000 checkout hợp lệ, 50 thao tác quá deadline 2 phút. Tỷ lệ thao tác không đạt:

\[
\frac{50}{2000}\times100\% = 2.5\%
\]

Đây là **service impact** trong tập đo, không chứng minh tỷ lệ dữ liệu bị truy cập trái phép. Dù metrics phục hồi về tỷ lệ thấp, 80 thao tác W-3 từng giữ vẫn phải đối soát theo business IDs; không được suy “80 lỗi” hoặc “80 giao dịch bị trừ hai lần” khi chưa kiểm chứng.

### 20.4. Các câu hỏi hậu kiểm

- Vì sao SRE có hoặc không có runbook bảo toàn state trước recreate?
- Có account/credential dùng chung khiến containment không thể hẹp?
- Synthetic có kiểm tra trạng thái cuối hay chỉ API 202?
- Audit/logs có nằm ngoài failure domain bị nghi?
- Có evidence manifest và người quyết định chấp nhận phần dữ liệu không giữ được?
- Quy trình chuyển traffic có đảm bảo idempotency/queue consistency?
- Khi nào Security xác nhận risk contained, khi nào SRE xác nhận user outcome?
- Những tiêu chí nào nên được diễn tập trong môi trường an toàn?

## 21. Case study B: dữ liệu bị nghi can thiệp, cần restore gấp

### 21.1. Bối cảnh giả định

Một hệ quản lý đơn hàng phát hiện checksum kiểm soát domain và các audit event không khớp; nhiều bản ghi trạng thái bị đổi ngoài workflow phê duyệt. Bộ phận kinh doanh muốn restore database từ snapshot gần nhất để giảm downtime. Security IR nghi một danh tính quản trị có thể đã thay dữ liệu trong vài giờ trước, còn backup mới nhất nằm ngay trong khoảng nghi vấn.

| Mốc | Dữ kiện | Hành động phối hợp |
| --- | --- | --- |
| **13:00** | Domain integrity check báo dữ liệu không nhất quán | Ghi business scope, không tự sửa hàng loạt |
| **13:05** | SRE thấy API lỗi tăng và muốn restore snapshot 12:55 | Ghi đề xuất, đánh giá recovery point |
| **13:08** | Security audit có IAM change chưa giải thích ở 12:20 | Khoanh khoảng nghi vấn, cần phân loại |
| **13:12** | Data owner xác nhận một số record mới sau 12:20 là hợp lệ | Restore toàn bộ có thể làm mất giao dịch thật |
| **13:15** | IC, SIL, DB/Data Lead và Evidence Lead họp quyết định | Tránh hai lệnh restore/contain trái nhau |
| **13:22** | Phê duyệt bảo toàn nguồn/backup metadata và hạn chế quyền nghi vấn theo scope | Kiểm soát risk và không xóa bằng chứng |
| **13:30** | Kiểm tra snapshot ở môi trường cô lập được duyệt và domain invariants | Không tự tin vào checksum snapshot |
| **13:45** | Nhóm xác định mốc phục hồi thích hợp và nguồn event hợp lệ để replay | Kế hoạch integrity + RPO/impact |
| **14:10** | Phục hồi có kiểm soát, kiểm thử read/write và phân quyền | Kiểm tra sản phẩm khôi phục thực |
| **14:30** | Đối soát các đơn hàng phát sinh sau mốc snapshot | Không mất/đếm trùng bản ghi hợp lệ |
| **15:00** | Service SLI và correctness đạt; Security vẫn rà phạm vi account | Hai luồng trạng thái riêng |

### 21.2. Vì sao “snapshot mới nhất” không mặc định tốt nhất?

- Nó có thể chứa chính dữ liệu đã bị can thiệp.
- Restore đè có thể xóa audit và trạng thái cần điều tra.
- Nó có thể làm mất giao dịch hợp lệ sau mốc restore.
- Nó có thể tái áp dụng quyền, cấu hình hoặc artifact chưa đủ tin cậy.
- Kiểm thử `SELECT 1` hoặc HTTP 200 không chứng minh domain state đúng.

Kế hoạch tốt cần **backup trust + source-of-truth reconciliation + điều kiện mở lại**, được Security, Ops, data owner và IC nhất trí theo quyền quyết định.

### 21.3. Cách ghi nhận sự không chắc chắn

Không khẳng định “dữ liệu đã bị mã độc chỉnh” chỉ vì checksum không khớp; có thể là migration hoặc bug. Hãy ghi:

- **Observed:** integrity check fail trên cohort cụ thể; IAM event không khớp approval đang có.
- **Suspected:** dữ liệu có thể bị can thiệp trái phép trong một khoảng.
- **Unknown:** actor, nguồn gốc, số record, backup bị ảnh hưởng hay không.
- **Immediate priority:** bảo vệ truy cập, lưu chứng cứ và tránh restore gây mất dữ liệu hợp lệ.
- **Recovery proof:** source of truth và domain invariants được kiểm chứng, quyền và monitoring tin cậy.

## 22. Tình huống biên: khi phải chấp nhận mất một phần chứng cứ

Không thể tối ưu tuyệt đối mọi mục tiêu. Một hệ thống quan trọng có thể bị hành vi nguy hiểm đang diễn ra đến mức **thời gian chờ thu chứng cứ làm tăng thiệt hại**. Một quyết định có trách nhiệm có thể ưu tiên containment lập tức dù một số volatile evidence không được giữ.

Yêu cầu tối thiểu:

1. Có trigger đủ tin cậy và severity/rủi ro được mô tả.
2. Người có thẩm quyền kích hoạt playbook khẩn.
3. Ghi quyết định và thời điểm hành động, nếu có thể trong tình huống thực.
4. Bảo toàn các nguồn **không trì hoãn nguy hiểm** (ví dụ nguồn audit độc lập đã có).
5. Sau containment, rà soát nguồn nào mất, phần điều tra nào không thể kết luận.
6. Không điền lấp khoảng mù bằng giả thuyết như một sự thật.
7. Có phương án khôi phục và theo dõi hoạt động tái diễn.

Một postmortem không đổ lỗi không nên quy “sai” cho quyết định containment dựa trên việc sau này hóa ra alert là dương tính giả. Cần xem **thông tin, thời gian và phạm vi quyền** tại thời điểm ra quyết định.

## 23. Truyền thông: không đồng nhất đã khôi phục với đã kết luận bảo mật

### 23.1. Mẫu cập nhật nội bộ

```text
Incident ID: SEC-... / INC-...
Time: [UTC]
Current states:
- Security: [suspected / contained / investigation ongoing / verified]
- Service: [degraded / mitigating / restored]
- Evidence: [preservation in progress / secured / limitations]

Đã xác minh:
- [Hành vi/tác động cụ thể, nguồn, scope]
- [Biện pháp đã thực hiện, người phê duyệt, tác động]

Chưa xác minh:
- [Có dữ liệu bị truy cập/trích xuất không?]
- [Credential khác hoặc vùng khác liên quan?]

Đánh đổi đã chấp nhận:
- [Ví dụ: containment có thể làm một batch trễ]
- [Bằng chứng chưa thu và lý do]

Tiếp theo:
- Security owner: [action, deadline]
- Ops/Data owner: [reconciliation/SLI, deadline]
- IC: [quyết định + nhịp cập nhật]

Next update: [time with timezone]
```

### 23.2. Mẫu thông điệp khách hàng khi có outage song song

```text
Chúng tôi đang xử lý một vấn đề ảnh hưởng đến khả năng
[thực hiện chức năng đã xác nhận] của một số người dùng.

Nhóm vận hành và nhóm an toàn thông tin đang phối hợp thực hiện
các biện pháp bảo vệ phù hợp và xác minh trạng thái giao dịch.
Một phần chức năng đã được khôi phục, nhưng chúng tôi vẫn
đang kiểm tra tính đầy đủ của các kết quả còn tồn đọng.

Chúng tôi sẽ cập nhật phạm vi ảnh hưởng và hướng dẫn cần thiết
qua kênh chính thức vào [thời điểm, múi giờ].
```

Mẫu **không tự tuyên bố có rò rỉ dữ liệu** hoặc phủ định rủi ro khi chưa xác minh. Communications phối hợp với Security/Privacy/Legal theo policy và quy định áp dụng; không lấy thông điệp “service restored” làm xác nhận bảo mật đã kết thúc.

### 23.3. Giới hạn chia sẻ chứng cứ

Incident channel có thể gồm nhiều nhóm. Chỉ đưa **sự kiện tổng hợp và reference có phân quyền**; không dán memory dump, token, thông tin người dùng, bí mật nội bộ hoặc bản sao dữ liệu nhạy cảm vào chat/ticket rộng. Nếu kênh liên lạc chính bị nghi bị xâm nhập, cần dùng kênh dự phòng đã xác thực.

## 24. Tính toán những chỉ số hữu ích

### 24.1. Phân biệt các độ trễ

| Chỉ số | Khoảng đo gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Time to detect** | `impact_or_activity_start → detected_at` | Khả năng nhận biết; mốc bắt đầu có thể không chắc |
| **Time to security escalation** | `detected_at → security_oncall_ack` | Đường phối hợp security |
| **Time to containment** | `detected_at → security_contained_at` | Tốc độ giới hạn hành vi gây rủi ro |
| **Time to service mitigation** | `detected_at → first_effective_mitigation` | Tốc độ cải thiện tác động người dùng |
| **Time to evidence secured** | `detected_at → evidence_preserved_at` | Khả năng giữ dữ liệu điều tra có ích |
| **Time to service restored** | `service_impact_start → service_impact_end` | Thời gian ảnh hưởng dịch vụ |
| **Time to residual cleared** | `service_impact_end → residual_cleared_at` | Thời gian giải quyết hậu quả tồn |

Khi tính “trung bình”, phải định nghĩa sample set và phần **unknown**. Không biến mốc ước lượng thành chính xác đến giây rồi dùng để đánh giá cá nhân.

### 24.2. Đo chất lượng quyết định, không chỉ tốc độ

- **Containment effectiveness:** hoạt động nghi vấn còn tiếp diễn không, từ những nguồn đủ độc lập?
- **Evidence preservation coverage:** có giữ được các nguồn cần cho câu hỏi điều tra chính không?
- **Recovery integrity:** giao dịch/dữ liệu/quyền có đúng sau khôi phục?
- **Availability impact của containment:** biện pháp security gây gián đoạn thêm bao nhiêu, và có phương án thay thế an toàn hơn không?
- **Residual work ownership:** có item tồn được chỉ định owner và thời hạn không?
- **Repeat compromise risk:** root control gaps đã được xử lý và kiểm chứng?
- **Drill readiness:** các đội có thể liên hệ, phê duyệt và thực thi đúng quy trình không?

Đừng đặt một KPI “thời gian phục hồi thấp nhất” khiến đội cố restart/xóa tài nguyên trước khi đánh giá bảo mật.

## 25. Bài thực hành: ra quyết định với ba phương án xung đột

### 25.1. Đề bài

Một dịch vụ xử lý hóa đơn dùng một VM cũ và hai worker mới. Vào 15:00 UTC:

- Security IR nhận EDR alert trên VM cũ, nghi có hành vi trái policy.
- VM đang xử lý 300 invoice chưa commit kết quả cuối; retry không phải lúc nào cũng có idempotency.
- Cloud audit ghi một quyền IAM ngoài change approval từ 14:45.
- Dashboard uptime vẫn xanh; SLI `invoice_published_on_time` giảm do job pending.
- Forensics muốn giữ memory/volatile state phù hợp, nhưng dữ liệu đang tiếp tục biến động.
- Business owner có deadline xuất hóa đơn 15:30.
- Có ba lựa chọn đề xuất: **A)** terminate VM ngay; **B)** để nguyên đến khi thu đủ forensic evidence; **C)** phối hợp containment có scope, bảo toàn phù hợp và dựng pool sạch để tiếp tục job có đối soát.

**Yêu cầu:**

1. Viết **mục tiêu** khác nhau của Security, Operations, Forensics và business owner.
2. Liệt kê ít nhất năm câu hỏi để đánh giá rủi ro trước quyết định.
3. Chọn thứ tự hành động có điều kiện, chỉ rõ khi nào A hoặc B vẫn có thể hợp lý.
4. Đề xuất decision log với người phê duyệt, owner, timestamp, evidence và rollback.
5. Xác định các nguồn chứng cứ cần bảo toàn, gồm cả IAM và business events.
6. Viết recovery gates để invoice không bị thiếu hoặc phát hành trùng.
7. Nêu cách truyền thông nếu service deadline trễ nhưng chưa có bằng chứng dữ liệu bị lộ.
8. Chọn ba action items hậu kiểm và một kịch bản diễn tập an toàn.

### 25.2. Gợi ý lời giải

**Câu 1:** Security cần ngăn hành vi và mở rộng quyền; Ops cần duy trì dịch vụ, SLI và state nhất quán; Forensics cần bảo toàn chứng cứ có thể kiểm chứng; business owner cần phát hành invoice đúng/đủ và giải thích cho khách hàng nếu trễ. IC thống nhất ưu tiên và quyền quyết định.

**Câu 2:** Hành vi đang tiếp diễn không? IAM role có phạm vi nào? 300 invoice đã tới bước commit nào? Có idempotency/ledger độc lập không? VM chứa chứng cứ volatile nào? Có pool mới đủ tin cậy không? EDR/log có đủ và đúng timestamp không? Có thể giới hạn scope truy cập thay vì terminate không? Nếu chờ thêm 5 phút, mức hại tiềm năng ra sao?

**Câu 3:** C là mô hình cân đối nếu có thời gian và khả năng kiểm soát nguy cơ; nhưng nếu nguy cơ phá hoại/đọc dữ liệu nghiêm trọng đang xảy ra và không có biện pháp hẹp hiệu quả, A có thể phải ưu tiên theo playbook khẩn. B chỉ hợp lý nếu nguy cơ tiếp diễn đã được kiểm soát hoặc được đánh giá đủ thấp, và thời gian chờ có giới hạn/owner. Không có lựa chọn cố định cho mọi incident.

**Câu 4:** Ghi decision ID, observed facts, threat status, phương án, scope, bằng chứng dễ mất, side effects, người phê duyệt (SIL/IC/Ops theo policy), executor, UTC, điều kiện thành công, rollback/fallback an toàn và bước xác minh tiếp theo.

**Câu 5:** Cloud/IAM audit, EDR/runtime detections, source/destination metadata, config/image digest, service logs, job checkpoints/ledger, queue offsets, invoice status, change approvals và evidence manifest trong kho phân quyền. Việc thu cụ thể do Security/Forensics chỉ định.

**Câu 6:** Worker pool sạch có artifact/credential hợp lệ; nguồn job đủ và không trùng; invoice pending được đối soát theo ID; synthetic publish và domain SLI đạt; audit còn mới; security containment được xác minh; hậu quả đã có owner. Không chỉ dựa vào “queue rỗng”.

**Câu 7:** Thông báo có thể nêu sự cố khiến một số hóa đơn phát hành chậm, phương án xử lý và mốc cập nhật đã xác minh. Không công bố hoặc phủ định data breach nếu chưa được Security/Privacy/Legal kết luận.

**Câu 8:** Tách service account theo workload, thực thi idempotency và checkpoint cho invoice, thử nghiệm evidence-preserving isolation/recovery; diễn tập tình huống EDR alert trùng deadline batch với audit missing từ một vùng.

### 25.3. Bài nâng cao: so sánh RTO với security gate

Giả sử kế hoạch liên tục kinh doanh yêu cầu RTO 45 phút, nhưng sau 40 phút vẫn chưa xác minh được artifact clean. Người học phải nêu **ai được phép chấp nhận vượt RTO**, cách cập nhật lãnh đạo/khách hàng và vì sao không nên đưa một artifact chưa đủ tin cậy vào production chỉ để đạt chỉ số.

Gợi ý: IC phải báo sự chậm so với mục tiêu, Security/Release owner đưa tiêu chí evidence và các lựa chọn recovery có kiểm soát; business owner đánh giá tác động. Lựa chọn vượt hoặc giảm yêu cầu phải theo cơ chế risk acceptance của tổ chức, có giới hạn và giám sát bù. Không dùng “deadline” để tự bỏ qua các kiểm soát không được phép miễn trừ.

## 26. Runbook: phân biệt phục hồi, cô lập và bảo toàn chứng cứ

```text
TRIGGER
- Runtime/EDR/IAM/CI/data integrity signal liên quan production.
- Có nhu cầu restart/redeploy/restore/failover khi nghi security incident.
- Containment dự kiến có thể gây customer impact, state loss hoặc mất logs.
- Monitoring/audit suy giảm ngay trong lúc cần xác minh.

INTAKE
1. Ghi signal, nguồn, UTC event/received/detected, affected assets.
2. Tách observed, suspected, confirmed, unknown; ghi CIA risk.
3. Gọi Security IR + Ops Lead; kích hoạt IC theo policy.
4. Giữ evidence references phân quyền; không phát tán secret/PII.

ASSESS
5. Hành vi đang tiếp diễn? Nguy cơ nếu trì hoãn là gì?
6. Mục chứng cứ nào dễ mất nếu restart/delete/revoke?
7. Service state, job in-flight, queue, SLI, deadline và data correctness?
8. Thay đổi IAM/secret/artifact nào cần xác minh?
9. Source of truth, backup trust, RTO/RPO và recovery target?
10. Hệ logs/alerts/audit có còn đủ presence/freshness/completeness?

DECIDE
11. Security/Forensics đánh giá preservation và containment options.
12. Ops/Data đánh giá blast radius, idempotency, failover và recovery.
13. IC xác định authority, scope, ưu tiên, owner và nhịp cập nhật.
14. Nếu nguy cơ khẩn: containment theo playbook, ghi evidence impact.
15. Nếu đủ thời gian an toàn: giữ chứng cứ cần thiết theo phương pháp duyệt.

EXECUTE
16. Thực thi containment với scope và người phê duyệt rõ.
17. Không xóa queue/DB/log hoặc rebuild trên nguồn chưa tin cậy.
18. Dựng môi trường/credential/artifact tin cậy theo recovery plan.
19. Ghi timestamp, executor, thay đổi, kết quả và rollback conditions.

VERIFY
20. Security: không còn activity nguy hiểm trong scope, quyền và audit đúng.
21. Evidence: manifest, integrity, chain of custody và gaps được ghi.
22. Ops: SLI/synthetic/domain outcomes và capacity đạt yêu cầu.
23. Data: đối soát pending/backfill, correctness, no duplicate/missing.
24. Communication: trạng thái đã xác minh và update được duyệt.

CLOSE / TRANSITION
25. Ghi riêng contained_at, evidence_preserved_at, impact_ended_at.
26. Residual work có owner; IC/SIL/Ops chốt gates theo policy.
27. Postmortem không đổ lỗi, cập nhật runbook và diễn tập.
```

## 27. Checklist sẵn sàng trước một security incident

- [ ] Có định nghĩa containment, evidence preservation, eradication và recovery, không dùng thay thế lẫn nhau.
- [ ] Có danh bạ/security on-call, Incident Commander và Ops Lead dự phòng.
- [ ] Đã phân quyền quyết định cho revoke/rotate, isolation, terminate, rollback, failover, restore và thông báo.
- [ ] Có RACI và cơ chế giải quyết bất đồng nhanh giữa Security và SRE.
- [ ] Có inventory credentials, service accounts, dependencies, backup, CI và data stores quan trọng.
- [ ] Có mô hình expected telemetry/audit sources; dashboard không coi no-data là an toàn.
- [ ] Có kho evidence được bảo vệ, retention/chain of custody và cách tham chiếu trong incident.
- [ ] Có policy bảo vệ PII/secrets trong chat, ticket, logs và artifact phân tích.
- [ ] Có runbook riêng cho runtime/VM/container có state tạm và cho dịch vụ stateless.
- [ ] Có phương án kiểm tra trước khi restart/xóa pod hoặc terminate VM nghi vấn.
- [ ] Có cơ chế containment khẩn khi rủi ro đang diễn ra mà không trì hoãn nguy hiểm.
- [ ] Có đường build/deploy từ artifact/provenance tin cậy nếu CI/CD bị nghi.
- [ ] Recovery kế hoạch không tự tái dùng credential hoặc quyền bị nghi.
- [ ] Database/queue/ledger có đối soát, idempotency và quy tắc replay theo cutoff.
- [ ] Backup đã thử restore và xác minh integrity, không chỉ biết “backup thành công”.
- [ ] Có recovery gates về security, trust, evidence, data, telemetry, SLI và residual.
- [ ] Có cách ghi timeline append-only, decision log và các mốc containment/recovery riêng.
- [ ] Có kênh liên lạc dự phòng nếu SSO/chat/IdP nằm trong phạm vi nghi vấn.
- [ ] Privacy/legal/comms/data owner biết lúc nào cần tham gia và ai duyệt thông điệp.
- [ ] Có diễn tập tình huống containment làm outage và phục hồi nhanh làm mất chứng cứ.
- [ ] Postmortem không đổ lỗi đánh giá quyết định theo thông tin tại thời điểm đưa ra.
- [ ] Action items có owner, deadline, bằng chứng nghiệm thu và bài test thực tế.

## 28. Ghi nhớ

**Phục hồi dịch vụ, cô lập hành vi nguy hiểm và bảo toàn chứng cứ là ba mục tiêu khác nhau, có thể phải thực hiện song song và đôi khi xung đột.** Restart, redeploy hay restore có thể giúp SLI xanh trở lại nhưng chưa chứng minh hệ thống đáng tin hoặc dữ liệu đúng; ngược lại, giữ nguyên hiện trường quá lâu có thể khiến hành vi gây hại tiếp tục. Hãy đánh giá **mức khẩn của rủi ro, phần chứng cứ dễ mất, trạng thái nghiệp vụ, khả năng đảo ngược và thẩm quyền ra quyết định** trước hành động. Incident Commander điều phối một mục tiêu chung; Security IR quyết định các yêu cầu containment và điều tra theo thẩm quyền; SRE và data owner xác định phương án khôi phục an toàn cho người dùng. Chỉ chấp nhận recovery khi **đường thực thi, quyền và dữ liệu đủ tin cậy, evidence được quản lý, telemetry hoạt động, hành trình người dùng đạt và hậu quả tồn có owner**. Mọi đánh đổi cần được ghi rõ để postmortem không đổ lỗi và các buổi diễn tập làm hệ thống phản ứng tốt hơn.
