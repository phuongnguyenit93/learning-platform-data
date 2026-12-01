# Kích hoạt phối hợp giữa nhóm vận hành và nhóm ứng phó bảo mật

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Thiết lập một cơ chế phối hợp có thể hành động giữa **on-call/SRE/DevOps** và **Security Incident Response (Security IR/SOC)** ngay khi xuất hiện nguy cơ bảo mật. Bài học đi từ phát hiện, chuyển tuyến, phân quyền quyết định, Incident Command, bảo toàn chứng cứ và containment đến xác nhận khôi phục, truyền thông, postmortem không đổ lỗi và diễn tập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết **khi nào cảnh báo vận hành phải kích hoạt luồng security**, kể cả lúc SLI/SLO của người dùng còn xanh; và khi nào cảnh báo bảo mật cần nhóm vận hành hỗ trợ ngay.
2. Thiết kế **điểm kích hoạt (trigger)**, tuyến liên lạc 24/7, thời hạn phản hồi và cơ chế escalation khi không có người nhận.
3. Phân vai rõ **Incident Commander (IC)**, **Security Incident Lead (SIL)**, SRE/service owner, cloud/IAM owner, forensics, data owner, privacy/legal, communications và support; tránh hai chỉ huy ra lệnh trái nhau.
4. Ghi nhận sự kiện ban đầu, mức chắc chắn, phạm vi tác động, loại dữ liệu, **thời điểm nhận biết**, bằng chứng và quyết định trong timeline có audit.
5. Lập **ma trận quyền quyết định** cho cô lập workload, thu hồi credential, giới hạn traffic, tạm dừng CI/CD, snapshot, rollback, khôi phục và công bố thông tin.
6. Cân bằng giữa **ngăn chặn rủi ro bảo mật** và **duy trì/khôi phục dịch vụ**, không vô tình xóa chứng cứ hoặc gây hậu quả nghiệp vụ mới.
7. Tổ chức hai luồng công việc song song: điều tra–containment bảo mật và giảm thiểu–phục hồi reliability, có đồng bộ quyết định.
8. Phân biệt điều **đã quan sát**, **nghi ngờ**, **đã xác minh** và **chưa biết** khi truyền thông cho nội bộ, khách hàng hoặc đối tác.
9. Xác nhận kết thúc incident bằng bằng chứng từ cả security và operations; triển khai postmortem không đổ lỗi, action items có owner và diễn tập liên đội.

## 2. Vì sao phải kích hoạt hai nhóm từ sớm?

Một đội SRE có thể phát hiện lưu lượng outbound tăng, quyền cloud bị thay đổi hoặc pipeline CI dùng credential ngoài runtime dự kiến. Security IR có năng lực đánh giá lạm dụng danh tính, phạm vi dữ liệu, bảo toàn chứng cứ và containment. Nhưng Security IR có thể **không nắm đầy đủ kiến trúc dịch vụ**, dependency, trạng thái giao dịch, feature flag hoặc tác động của việc thu hồi một service account.

Ở chiều ngược lại, Security IR nhận cảnh báo đăng nhập đặc quyền và muốn cô lập một workload. SRE biết workload đó đang xử lý thanh toán bất đồng bộ: tắt đột ngột có thể làm giao dịch treo, retry trùng hoặc phá đường khôi phục. Nếu hai đội không phối hợp, một biện pháp bảo mật đúng về ý định vẫn có thể gây sự cố độ tin cậy hoặc mất dữ liệu.

**Mục tiêu phối hợp không phải đợi xác định chính xác ai tấn công hoặc nguyên nhân mới hành động.** Mục tiêu là tổ chức phản ứng đủ nhanh, phân quyền minh bạch và liên tục đánh giá hậu quả của mọi quyết định.

### 2.1. Hai mục tiêu phải được bảo vệ cùng lúc

| Mục tiêu | Câu hỏi cốt lõi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Bảo mật** | Ai có thể truy cập/làm thay đổi điều gì, hành vi còn đang diễn ra không, có nguy cơ lan rộng không? | IdP/IAM audit, EDR, CI provenance, access logs, dữ liệu nhạy cảm |
| **Độ tin cậy** | Người dùng có hoàn tất hành trình quan trọng không, dịch vụ có đủ năng lực, dữ liệu có đúng và mới không? | SLI/SLO, synthetic, RUM, queue, ledger, status của deployment |
| **Tính toàn vẹn chứng cứ** | Dữ liệu điều tra có nguồn, timestamp, phân quyền và lịch sử xử lý không? | Audit log, snapshot, checksum theo playbook, chain of custody |
| **Tác động nghiệp vụ** | Có mất tiền, thanh toán trùng, sai quyền xem, gián đoạn đối tác hoặc nghĩa vụ đặc thù không? | Domain events, đối soát, data classification, input từ support/legal |
| **Khả năng khôi phục** | Có thể đưa dịch vụ về trạng thái đáng tin mà không dùng lại credential/artifact bị nghi không? | Trusted build, cấu hình phê duyệt, kiểm tra quyền, backup/restore verification |

Một dashboard xanh chỉ chứng minh những điều dashboard **thực sự đo**. Bảo mật có thể suy giảm trong khi HTTP 200 và p95 latency hoàn toàn bình thường.

## 3. Phân biệt security event, nghi vấn và security incident

Không phải mọi cảnh báo SIEM, đăng nhập thất bại hoặc cấu hình khác IaC đều là incident đã xác nhận. Tuy nhiên, mức rủi ro có thể yêu cầu hành động sớm hơn lúc xác minh xong.

| Trạng thái | Ví dụ | Phản ứng phù hợp |
| --- | --- | --- |
| **Event** | Một thao tác tạo token, đổi policy, exec vào pod | Lưu audit; phân loại theo hợp đồng |
| **Anomaly** | Token dùng từ môi trường lạ, lưu lượng đọc object tăng | Bổ sung ngữ cảnh, owner và kiểm tra độc lập |
| **Security incident candidate** | IAM đặc quyền được tạo ngoài approval và audit có hoạt động dữ liệu nhạy cảm | Gọi security on-call, bảo toàn bằng chứng, chuẩn bị containment |
| **Confirmed security incident** | Xác minh hành vi trái phép hoặc vi phạm tính bí mật/toàn vẹn/sẵn sàng | Áp dụng Security IR plan, đánh giá ảnh hưởng và nghĩa vụ |
| **Benign authorized activity** | Thao tác bảo trì có approval, đúng principal và phạm vi | Đóng candidate với bằng chứng; cải tiến detection nếu nhiễu |
| **Unknown/visibility degraded** | Audit logs mất đúng lúc nghi vấn, chưa đủ nguồn kiểm chứng | Không kết luận an toàn; dựng nguồn ngoài băng và escalation theo rủi ro |

Tổ chức nên định nghĩa các trạng thái và người có thẩm quyền xác nhận theo chính sách nội bộ. **“Suspected” không có nghĩa “không cần làm gì”.** Việc thu hẹp quyền hoặc tạm dừng thay đổi rủi ro cao có thể là biện pháp phòng ngừa hợp lý nếu được phê duyệt và kiểm soát tác động.

## 4. Khi nào kích hoạt phối hợp SRE–Security IR?

Kích hoạt nên dựa trên **loại rủi ro và nhu cầu kỹ năng/quyền quyết định**, không chỉ số lượng alert.

### 4.1. Các trigger cần chuyển tuyến ngay hoặc khẩn

| Tín hiệu ban đầu | Vì sao cần phối hợp | Ai cần được mời |
| --- | --- | --- |
| Nghi credential production có quyền cao bị lộ hoặc bị dùng trái phép | Có thể mở rộng quyền; thu hồi key có thể làm dịch vụ ngừng | Security IR, IAM/cloud owner, service owner |
| IAM role/trust policy thay đổi ngoài change approval | Quyền truy cập thay đổi ngay cả khi SLO còn xanh | Security IR, cloud/platform, người quản lý thay đổi |
| Xác nhận truy cập dữ liệu chéo tenant | Nguy cơ confidentiality/integrity và nghĩa vụ liên quan | Security IR, app/data owner, privacy/legal theo policy |
| Audit/EDR bị tắt, bị sửa cấu hình hoặc đột ngột mất khi có nghi vấn | Hệ thống bị mù trong giai đoạn quan trọng | Security IR, observability owner, platform |
| Runtime detection liên quan workload sản xuất | Cô lập máy/pod có thể phá trạng thái và bằng chứng | Security IR/forensics, Kubernetes/SRE owner |
| CI/CD workflow/artifact không khớp nguồn phê duyệt | Nguy cơ supply-chain; rollback/stop rollout cần đánh giá | Security IR, release/CI owner, service owner |
| Có dấu hiệu phá hoại dữ liệu hoặc ransomware | Cần containment nhanh và phương án phục hồi sạch | Security IR, SRE, database/backup, IC |
| DDoS hoặc hành vi lạm dụng traffic gây outage | Bảo vệ availability, hạn chế chặn nhầm user hợp lệ | Network/security, SRE, support, IC |
| Partner cảnh báo account/token tích hợp bị lộ | Cần đối chiếu usage, rotation và gián đoạn tích hợp | Security IR, partner liaison, integration owner |
| Một security control bị vô hiệu trong lúc triển khai | Có thể là thay đổi có phép hoặc khoảng mù nghiêm trọng | Security IR, deploy/change owner, observability |

Trong thực tế, người trực có thể **page Security IR trước khi biết đầy đủ phạm vi**. Chẳng hạn dấu hiệu đọc dữ liệu khách hàng trái quyền đáng được xác minh ngay, không cần chờ SLI error rate vượt threshold.

### 4.2. Trigger chiều ngược lại: Security IR gọi vận hành

Security IR nên triệu tập vận hành khi quyết định có thể tác động tới:

- Các dịch vụ có SLO hoặc nghĩa vụ khôi phục cụ thể.
- Credentials, secret, DNS, certificate, IAM, mạng, database, message broker dùng chung.
- CI/CD, artifact, image, IaC và release control plane.
- Dữ liệu giao dịch, idempotency, queue, backup và khôi phục.
- Việc cô lập host/container, chuyển traffic, rollback hoặc khởi động lại.
- Logging/monitoring cần giữ bằng chứng và phát hiện tái diễn.

**Không để một nhóm tự thực hiện thay đổi sản xuất rủi ro cao chỉ vì đang mang nhãn “security” hay “operations”.** Quy trình phải quy định ngoại lệ khẩn, quyền phê duyệt và người chịu trách nhiệm.

## 5. Định nghĩa severity: hai góc nhìn, một quyết định điều phối

Security và reliability có thể đánh giá severity theo các chiều khác nhau:

| Chiều | Security IR quan tâm | Operations quan tâm |
| --- | --- | --- |
| **Confidentiality** | Dữ liệu nhạy cảm có bị tiếp cận ngoài phép không? | API có đang trả dữ liệu sai quyền hay không? |
| **Integrity** | Cấu hình, artifact, giao dịch, logs có bị sửa trái phép? | Dữ liệu có đúng/đủ và khôi phục được không? |
| **Availability** | Có phá hoại, mã độc tống tiền, abuse gây từ chối dịch vụ? | SLI/SLO, năng lực, backlog và downtime |
| **Scope** | Quyền cao, số hệ thống, tenant, dataset và thời gian phơi nhiễm | Người dùng, vùng, chức năng, tỷ lệ giao dịch không đạt |
| **Time sensitivity** | Hành vi còn tiếp diễn, khả năng lan rộng, credential còn hiệu lực | Deadline nghiệp vụ, tốc độ suy giảm, time to mitigate |
| **Reversibility** | Dữ liệu lộ khó thu hồi; integrity có thể khó xác minh | Replay/rollback có rủi ro mất/trùng giao dịch |
| **Observability** | Audit có đầy đủ để kết luận phạm vi hay không? | SLI, synthetic, monitoring và page có đáng tin không? |

Một trường hợp **đọc dữ liệu ngoài quyền** có thể là security incident nghiêm trọng dù không ai phản ánh outage. Ngược lại, một đợt DDoS có thể đòi hỏi ưu tiên phục hồi availability và phối hợp security để hạn chế traffic độc hại.

**Cách làm:** IC và Security Incident Lead thống nhất mức điều phối/ưu tiên theo **policy tổ chức**, giữ rõ cả security severity và customer-impact severity nếu đơn vị dùng hai thang đo. Không gán SEV chỉ vì “có 20 cảnh báo” hoặc “không có 5xx”.

## 6. Mô hình Incident Command chung

Không có một sơ đồ tổ chức phù hợp mọi doanh nghiệp; điều bắt buộc là có **một đường điều phối rõ ràng** và **quyền chuyên môn không bị hiểu sai**.

### 6.1. Vai trò chính

| Vai trò | Trách nhiệm và phạm vi |
| --- | --- |
| **Incident Commander (IC)** | Chốt mục tiêu điều phối, nhịp cập nhật, ưu tiên, owner, quyết định liên đội và tiêu chí kết thúc theo policy |
| **Security Incident Lead (SIL)** | Dẫn dắt security triage/IR, đánh giá nghi vấn, phạm vi, containment, chứng cứ và rủi ro tái diễn; phê duyệt kỹ thuật bảo mật trong thẩm quyền |
| **Operations Lead / SRE on-call** | Bảo vệ dịch vụ, SLI/SLO, dependency, rollback, capacity, failover và thực thi thay đổi sản xuất được duyệt |
| **Forensics/Evidence Lead** | Lập kế hoạch thu thập, bảo toàn chứng cứ, chain of custody, dữ liệu nhạy cảm và phương pháp điều tra |
| **Cloud/IAM/Platform Owner** | Quyền, token, workload identity, network, logging, Kubernetes và hành động thay đổi nền tảng |
| **Data/Domain Owner** | Phân loại dữ liệu, xác định source of truth, đối soát giao dịch và tác động correctness/confidentiality |
| **Privacy/Legal/Compliance** | Đánh giá nghĩa vụ, hợp đồng, thông báo và yêu cầu giữ chứng cứ theo phạm vi pháp luật áp dụng |
| **Communications Lead** | Nội dung được duyệt, status update, internal/external messaging và kênh phát |
| **Support/Partner Liaison** | Thu phản ánh, định hướng người dùng/đối tác, cập nhật phạm vi và hậu quả còn tồn |
| **Scribe/Timeline Owner** | Ghi nhận diễn biến, bằng chứng, quyết định, owner, thời điểm và điều còn chưa xác định |

Trong tổ chức nhỏ, một người có thể kiêm nhiều vai. Nhưng **quyền quyết định và trách nhiệm thực thi** phải được chỉ ra rõ ràng; một người vừa điều tra vừa nhận mọi yêu cầu truyền thông thường không thể duy trì hiệu quả khi sự cố kéo dài.

### 6.2. IC và SIL không cạnh tranh quyền chỉ huy

Ví dụ IC điều phối mục tiêu “ngăn truy cập trái phép, duy trì giao dịch đã chấp nhận, xác nhận phạm vi dữ liệu”. SIL quyết định yêu cầu bảo toàn chứng cứ và phương án kiểm soát lạm dụng danh tính theo thẩm quyền; SRE phân tích cách triển khai an toàn và tác động thực tế; data owner xác minh giao dịch tồn.

Nếu tổ chức dùng **unified command**, phải có một quy tắc được xác định trước: ai có quyền dừng luồng giao dịch, ai chấp thuận thu hồi secret, ai điều phối nhiều incident, và cơ chế giải quyết bất đồng trong trường hợp khẩn. Không để hai nhóm gửi lệnh sản xuất trái ngược cho cùng một người thực thi.

### 6.3. Luồng phối hợp

```mermaid
flowchart TD
    A[Phát hiện từ SOC, SRE, support, partner hoặc domain outcome] --> B[Intake: time, nguồn, scope, evidence]
    B --> C[Security triage + operations triage song song]
    C --> D{Rủi ro/tác động cần incident?}
    D -- Có --> E[IC kích hoạt, chỉ định SIL và Ops Lead]
    D -- Chưa rõ --> F[Owner, kiểm chứng độc lập, mốc đánh giá lại]
    F --> D
    E --> G[Luồng Security: bảo toàn, đánh giá phạm vi, containment]
    E --> H[Luồng Operations: SLI, customer impact, continuity]
    G --> I[Decision checkpoint: rủi ro, thẩm quyền, hậu quả]
    H --> I
    I --> J[Thực thi biện pháp được duyệt và kiểm chứng]
    J --> K[Security validation + service validation]
    K --> L{Đủ điều kiện đóng/chuyển hậu quả tồn?}
    L -- Chưa --> I
    L -- Có --> M[Thông báo, kết thúc theo policy, postmortem và diễn tập]
```

## 7. Ma trận RACI và quyền quyết định

RACI giúp giảm câu hỏi “ai đang làm việc này?”. Nhưng RACI không thay **ủy quyền chính thức** của tổ chức đối với bảo mật, pháp lý và thay đổi sản xuất.

| Công việc | IC | SIL/Security IR | SRE/Service owner | Forensics | Privacy/Legal | Comms |
| --- | --- | --- | --- | --- | --- | --- |
| Tiếp nhận và tạo incident candidate | I | R | R | C | I | I |
| Phân loại rủi ro bảo mật | C | **A/R** | C | C | C | I |
| Đánh giá tác động SLI và hậu quả nghiệp vụ | C | C | **A/R** | I | C | I |
| Duy trì một timeline/owner/nhịp điều phối | **A** | C | C | C | I | R nếu là scribe |
| Kế hoạch bảo toàn chứng cứ | I | A | C | **R** | C | I |
| Chọn biện pháp containment bảo mật | C | **A** theo policy | R/C để đánh giá và thực thi | C | C | I |
| Thay đổi sản xuất có nguy cơ gián đoạn | A về điều phối | C/A cho yếu tố security | **R/A** theo thẩm quyền change | C | C | I |
| Đối soát dữ liệu/giao dịch tồn | I | C | **R** với data owner | C | C | I |
| Nội dung thông báo ngoài | C | C | C | I | A/C theo nghĩa vụ | **R** |
| Xác nhận security containment/eradication | I | **A/R** | C | C | C | I |
| Xác nhận khôi phục dịch vụ | I | C | **A/R** | I | I | I |
| Quyết định chuyển giai đoạn/đóng incident | **A** theo policy | Đồng ý về điều kiện bảo mật | Đồng ý về điều kiện dịch vụ | C | C | R thông báo |

**R = thực hiện; A = chịu trách nhiệm quyết định; C = tham vấn; I = được thông báo.** Những ô có nhiều vai A mang nghĩa *thẩm quyền từng lĩnh vực*; trước incident cần xác định một cơ chế phê duyệt cuối khi quyết định giao nhau. Bảng là mẫu khởi tạo, không phải giấy phép vượt quy trình change, privacy hoặc cơ chế phê duyệt của đơn vị.

### 7.1. Quyền quyết định theo hành động

| Hành động | Người đề xuất/đánh giá | Điều kiện cần thống nhất |
| --- | --- | --- |
| Khóa hoặc hạn chế credential nghi lộ | SIL + IAM owner | Mức quyền, phạm vi session, dependency service, phương án khôi phục |
| Cô lập pod/VM/network segment | SIL/forensics + platform owner | Hiện trường/bằng chứng, blast radius, traffic, hậu quả dữ liệu |
| Tạm dừng pipeline phát hành | SIL + release owner | Nguy cơ artifact bị can thiệp, ảnh hưởng phát hành bản vá, rollback |
| Chuyển traffic hoặc failover | SRE/Ops Lead | Đích có tin cậy/an toàn không, capacity, trạng thái dữ liệu, auth policy |
| Bật logging bổ sung | Security + observability owner | Chi phí, retention, PII, khả năng logs bị lộ |
| Sửa hoặc khôi phục dữ liệu | Data owner + Ops + Security | Source of truth, integrity, idempotency, audit trail, ảnh hưởng người dùng |
| Công bố thông tin về rò rỉ/sự cố | Comms + Privacy/Legal + Security theo policy | Mức chứng cứ, thông điệp, nghĩa vụ và người phê duyệt |
| Kết thúc security containment | SIL | Bằng chứng activity đã dừng, credentials, quyền, phạm vi còn lại |
| Đóng incident tổng thể | IC + các owner liên quan | Security và service recovery được xác minh, hậu quả tồn có owner |

Với nguy cơ nghiêm trọng đang diễn ra, playbook có thể trao quyền **containment khẩn**, không chờ họp đầy đủ. Hành động phải có người được ủy quyền, ghi rõ căn cứ, thời điểm và tác động phụ.

## 8. Pre-incident readiness: thứ phải chuẩn bị trước khi có cảnh báo

Trong lúc nghi vấn credential bị lạm dụng, việc tìm số điện thoại security on-call hoặc xác định ai có quyền khóa cloud role là quá muộn. Một chương trình chuẩn bị tối thiểu gồm:

1. **Danh bạ trực 24/7:** security IR, SRE/service owner, cloud/IAM, data owner và escalation khi không ai ACK.
2. **Mức trigger:** loại tín hiệu phải page security, loại cần owner triage, điều kiện nâng severity và gọi IC.
3. **Inventory hệ thống quan trọng:** service/tenant/data classification, dependency, credentials và owner.
4. **Quyền thực thi khẩn:** ai có thể thay IAM, khoá key, isolate workload, dừng rollout, chụp snapshot theo policy.
5. **Kênh liên lạc dự phòng:** khi chat/email/SSO đang bị nghi bị chiếm, có cách xác minh danh tính và trao đổi ngoài băng.
6. **Kho chứng cứ được bảo vệ:** audit log, cloud trail, SIEM, artifact, snapshot, retention, quyền chỉ đọc và lịch sử truy cập.
7. **Runbook contain/rollback:** đánh giá side effect và yêu cầu bảo toàn evidence, biết cách phục hồi hành trình người dùng.
8. **Đường kiểm chứng độc lập:** synthetic, domain outcome, audit nguồn ngoài failure domain chính.
9. **Mẫu truyền thông:** internal status, executive brief, support/partner thông báo và quy trình duyệt thông điệp.
10. **Diễn tập định kỳ:** tình huống đòi hỏi security và operations quyết định chung dưới áp lực.

### 8.1. Bảo vệ cả công cụ điều phối

Trong security incident, **công cụ chat, ticket, paging, CI/CD và IAM có thể nằm trong phạm vi nghi bị xâm nhập**. Không giả định mọi thông báo trong chat đều do người được nêu tên gửi. Kênh thay thế nên có danh sách liên hệ đã kiểm chứng, cách xác thực lại danh tính và chính sách hạn chế trao đổi chứng cứ nhạy cảm.

## 9. Giai đoạn đầu: 15 phút khởi động phối hợp

> Khung 15 phút dùng để luyện tập thứ tự ưu tiên. Với nguy cơ gây hại đang diễn ra, escalation và hành động khẩn theo playbook không phải chờ hết khung.

| Mốc luyện tập | Việc chính | Đầu ra |
| --- | --- | --- |
| **0–2 phút** | Ghi nhận nguồn, thời gian, phạm vi, outcome và người nhận đầu tiên | Incident candidate và bằng chứng gốc |
| **2–5 phút** | Gọi security on-call và service owner; xác minh khả năng liên lạc | Có owner security và operations, hoặc escalation dự phòng |
| **5–8 phút** | Kiểm tra rủi ro CIA, SLI/SLO, tác động nghiệp vụ, nguồn audit có khỏe không | Đánh giá severity sơ bộ, phần chưa biết |
| **8–11 phút** | IC/SIL thống nhất mục tiêu, workstreams, trách nhiệm và kênh điều phối | Kế hoạch kiểm chứng, containment options, thời gian cập nhật |
| **11–15 phút** | Thực hiện biện pháp khẩn được duyệt nếu cần; giữ evidence, kiểm chứng tác động | Quyết định và kết quả được ghi, việc tiếp theo có owner |

### 9.1. Intake tối thiểu

```text
Candidate / Incident ID: [SEC-... / INC-...]
Detected at (UTC): [mốc tín hiệu có thể hành động tới tuyến tiếp nhận]
Initial source: [IdP / cloud audit / EDR / service log / user / partner]
Observed: [sự kiện và outcome thật; không phán attacker/root cause]
Scope: [service, environment, account, principal class, data class]
Risk: [confidentiality / integrity / availability / unknown]
Evidence: [ID và đường dẫn có phân quyền; nguồn đồng hồ]
Security owner: [tên vai trò/đội]
Operations owner: [tên vai trò/đội]
Decision authority: [IC/SIL/change owner theo policy]
Actions taken: [ai, khi nào, phạm vi, trạng thái]
Unknowns: [phạm vi credential, dữ liệu, logs, user impact]
Next verification: [việc + owner + deadline]
Next update: [UTC/offset, kênh]
```

Bản ghi chưa đủ thông tin có thể ghi `unknown`. Không trì hoãn page chỉ vì chưa biết mọi trường.

### 9.2. Nên hỏi gì ngay trên cầu incident?

- **SIL:** “Điều gì khiến nghi vấn đáng tin? Hoạt động còn diễn ra không? Chứng cứ nào cần giữ trước khi thay đổi?”
- **SRE/Ops:** “Nếu khóa credential hoặc cô lập workload, người dùng và dữ liệu bất đồng bộ chịu hậu quả gì? Có đường giảm thiểu ít phá hủy hơn?”
- **Data owner:** “Dữ liệu nào nhạy cảm, nguồn chuẩn ở đâu, có thể đối soát hành vi đọc/sửa không?”
- **IC:** “Ai được quyết định trong 5 phút tới? Điều đã biết/chưa biết? Khi nào cập nhật? Có tuyến liên lạc dự phòng không?”
- **Comms:** “Điều nào đã xác minh đủ để nói ra ngoài? Ai có thẩm quyền duyệt?”

## 10. Timeline chung và ranh giới bảo mật của chứng cứ

Một incident có thể sinh hàng nghìn logs, nhiều ticket và nhiều giả thuyết. Timeline chung chỉ cần **sự kiện và quyết định có ý nghĩa**, cùng link đến chứng cứ chi tiết có phân quyền.

### 10.1. Các mốc phải tách biệt

| Mốc | Ý nghĩa |
| --- | --- |
| `suspected_activity_started_at` | Mốc hành vi nghi vấn sớm nhất được chứng minh/ước lượng, có thể tái dựng sau |
| `initial_signal_observed_at` | Khi nguồn đo quan sát sự kiện |
| `signal_received_at` | Khi hệ tiếp nhận nhận sự kiện/alert |
| `detected_at` | Khi tuyến ứng phó có tín hiệu có thể hành động theo policy |
| `security_triage_ack_at` | Security on-call xác nhận nhận việc |
| `ops_ack_at` | Operations owner xác nhận nhận việc |
| `incident_declared_at` | IC hoặc người được ủy quyền tuyên bố incident |
| `containment_decided_at` | Khi người có thẩm quyền chốt phương án |
| `containment_executed_at` | Khi biện pháp thực tế được triển khai |
| `security_activity_contained_at` | Khi hành vi gây rủi ro không còn tiếp diễn trong phạm vi kiểm chứng |
| `service_impact_ended_at` | Khi triệu chứng người dùng chấm dứt |
| `residual_cleared_at` | Khi hậu quả/dữ liệu tồn được xử lý hoặc giao owner theo policy |

Không sửa `detected_at` thành thời điểm activity xảy ra sớm hơn khi tìm được log sau này. Hai mốc trả lời hai câu hỏi khác nhau.

### 10.2. Giữ ghi chép theo kiểu append-only

```text
02:10Z OBSERVED — Cloud audit: principal CI tạo credential đặc quyền.
         Evidence ref: restricted-audit-127.
02:12Z DETECTED — Security triage nhận alert tương quan.
         Cần xác minh runner inventory và change approval.
02:14Z OPS_ACK — SRE nhận yêu cầu kiểm tra dependency credential.
02:17Z DECISION — SIL yêu cầu chuẩn bị hạn chế quyền, chưa revoke
         cho đến khi xác định đường thanh toán phụ thuộc.
02:20Z SECURITY_EVIDENCE — Audit được bảo toàn theo playbook.
02:22Z DECISION — SIL/CI/Ops phê duyệt tạm dừng deploy của runner.
02:25Z ACTION — Runner/quyền liên quan được kiểm soát theo scope.
02:30Z VERIFICATION — Không còn thao tác mới; logging vẫn hoạt động.
03:00Z RECONSTRUCTED — Log đối tác chỉ ra activity có thể từ 02:06Z.
         Bổ sung estimate; không viết lại detected_at=02:12Z.
```

Sự kiện trên chỉ là mẫu học tập. Bản ghi thực cần ID/owner và cách tham chiếu tới log/approval được kiểm soát quyền.

## 11. Bảo toàn chứng cứ: phối hợp trước khi thay đổi hiện trường

### 11.1. Vì sao operations không nên tự “dọn sạch”?

Các thao tác vận hành quen thuộc như restart, redeploy, terminate VM, xóa pod, rotate secret, dọn log, rebuild image hoặc reset database có thể:

- Làm mất trạng thái volatile, phiên và dấu vết thời gian.
- Gây lệch thứ tự sự kiện khiến điều tra khó tái dựng.
- Xóa dữ liệu cần đối soát hoặc phá workflow nghiệp vụ.
- Thay đổi quyền truy cập trước khi ghi lại hiện trạng.
- Làm mất cơ hội xác định phạm vi và thời điểm hành vi nghi vấn.

Không vì vậy mà cấm mọi thay đổi khẩn: containment có thể phải thực hiện ngay khi hậu quả đang tiếp diễn. **Điểm mấu chốt là phối hợp quyết định và ghi dấu vết.**

### 11.2. Trách nhiệm cụ thể

| Security/Forensics | SRE/Platform |
| --- | --- |
| Xác định loại chứng cứ cần giữ và mức nhạy cảm | Cung cấp bản đồ tài nguyên, quyền, dependency và trạng thái dịch vụ |
| Chọn phương pháp thu thập phù hợp với policy | Thực thi snapshot/export/audit theo thẩm quyền và hướng dẫn |
| Giám sát chain of custody, integrity, access | Bảo đảm dữ liệu được gửi tới kho được duyệt, không ghi ra kênh công khai |
| Đánh giá liệu hành động containment sẽ làm mất bằng chứng | Nêu tác động restart/rollback/isolate và phương án ít phá hủy |
| Xác định khoảng mù (logs missing, clock skew, source compromised) | Kiểm tra collector, retention, service discovery, telemetry coverage |
| Ghi quyết định bảo toàn hoặc chấp nhận mất phần chứng cứ | Ghi change ID, người thực thi, thời điểm và kiểm tra sau thay đổi |

### 11.3. Chain of custody tối thiểu

Một mục chứng cứ cần có **nguồn**, người/công cụ thu, thời điểm, cách thu, nơi lưu an toàn, kiểm tra integrity khi phù hợp, quyền truy cập và lịch sử chuyển giao. Các kỹ thuật forensic chuyên sâu phải do người được đào tạo thực hiện theo playbook; bài học này không yêu cầu sinh viên can thiệp vào thiết bị thật.

**Cảnh báo bảo mật thông tin:** không copy password, API token, private key, dữ liệu khách hàng hoặc dump database lên chat chung, ticket công khai hay laptop cá nhân để “lưu tạm”.

## 12. Quyết định containment: bảo vệ người dùng, bằng chứng và tính liên tục

Containment là **giới hạn khả năng hành vi gây rủi ro tiếp tục**, không đồng nghĩa đã xóa sạch nguyên nhân hoặc khôi phục hoàn toàn.

### 12.1. Ma trận lựa chọn an toàn

| Phương án | Mục tiêu bảo mật | Rủi ro vận hành/bằng chứng | Cần ai phối hợp |
| --- | --- | --- | --- |
| Thu hồi hoặc quay vòng access key nghi lộ | Cắt khả năng sử dụng credential | Service account đang dùng key; token/session còn hiệu lực; logging khi rotate | SIL, IAM, service owner |
| Giảm quyền role/trust policy | Thu hẹp blast radius | Workflow backup, deployment, khôi phục có thể bị chặn | SIL, cloud owner, SRE |
| Cô lập endpoint/VM/workload | Hạn chế truy cập và lan rộng | Mất traffic, job dở dang; volatile evidence có thể đổi | SIL/forensics, platform, IC |
| Tạm dừng deploy/CI pipeline | Tránh phát hành artifact nghi bị can thiệp | Không thể ra bản vá nóng nếu tắt toàn pipeline | SIL, release owner, SRE |
| Giới hạn egress hoặc route dữ liệu | Ngăn hoạt động xuất dữ liệu nghi vấn | Chặn đối tác, backup và luồng nghiệp vụ hợp lệ | Network security, SRE, data owner |
| Chặn hành vi abuse theo policy | Bảo vệ tài khoản/dịch vụ | False positive khiến người dùng hợp lệ bị khóa | Security, identity, support |
| Chuyển traffic khỏi vùng bị nghi | Khôi phục availability | Vùng đích có thể dùng cùng credential/artifact nghi vấn | IC, SRE, SIL |
| Khôi phục từ image/artifact đáng tin | Loại bỏ thành phần không tin cậy | Có thể mất evidence hoặc tái dùng secret bị lộ | SRE, release owner, forensics, SIL |
| Bật thu thập telemetry bổ sung có kiểm soát | Xác minh diễn biến và phạm vi | Quá tải logging, tăng retention, rò dữ liệu nhạy cảm | Security, observability, privacy |

### 12.2. Năm câu hỏi trước quyết định thay đổi rủi ro cao

1. **Điều gì cần ngăn ngay?** Hành vi đang diễn ra hay chỉ có một chỉ báo cũ?
2. **Phạm vi nhỏ nhất có hiệu quả là gì?** Một role, workload, network rule, tenant, provider hay cả môi trường?
3. **Tác động nếu thực hiện là gì?** Availability, state, giao dịch pending, data integrity và khả năng tiếp tục điều tra.
4. **Cần thu/ghi chứng cứ gì trước?** Nếu phải hành động ngay, những chứng cứ nào có thể mất và cách ghi quyết định.
5. **Làm thế nào xác nhận thành công và rollback an toàn?** Log audit còn hoạt động, quyền đúng, user SLI đạt, không có rủi ro tái diễn.

### 12.3. Không chạy tự động một quy trình phá hủy

Một automation “phát hiện IP lạ → xóa pod và rotate mọi secret” có thể gây outage lớn, không ngăn credential đã phát cho nơi khác và làm mất chứng cứ. Với các biện pháp tác động production, cần **scope guard, approval theo policy, audit action, khả năng dừng và kiểm chứng hậu quả**. Một số control có thể tự động ngăn chặn tức thời nếu đã được phê duyệt và thử nghiệm đầy đủ; không áp quy tắc này như mặc định cho mọi nghi vấn.

## 13. Cơ chế rollback, failover và rebuild khi hệ thống bị nghi không tin cậy

Khôi phục reliability thông thường có thể dựa vào rollback về phiên bản trước. Trong sự cố bảo mật, phiên bản trước cũng có thể bị nghi, hoặc quyền và dữ liệu đã bị thay đổi.

### 13.1. Điều kiện trước khi dùng một artifact để khôi phục

- Digest/signature/provenance khớp với bản build phê duyệt.
- Pipeline phát hành và kho artifact chưa bị nghi là nguồn nhiễm trong phạm vi kiểm chứng.
- Cấu hình/IaC và secret được kiểm tra độc lập.
- Role/service accounts có **quyền vừa đủ** và session liên quan đã được kiểm soát.
- Dữ liệu cần đọc lại có tính toàn vẹn; backup không vô tình chứa cấu hình độc hại.
- Deployment có health check **bảo mật lẫn nghiệp vụ**, không chỉ pod `Ready`.
- Có kế hoạch khôi phục traffic, giới hạn blast radius và quan sát tái diễn.

### 13.2. Khác nhau giữa containment, eradication và recovery

| Giai đoạn | Mục tiêu | Tiêu chí tham khảo |
| --- | --- | --- |
| **Containment** | Ngăn hành vi đang có nguy cơ tiếp diễn | Credential/đường truy cập được kiểm soát, audit xác nhận không còn activity mới trong phạm vi |
| **Eradication** | Loại bỏ cơ chế gây sự cố và những dấu vết tồn tại có liên quan | Root cause/control gap được xử lý theo kết luận IR; môi trường/artifact đủ tin cậy |
| **Recovery** | Trả dịch vụ/dữ liệu về trạng thái an toàn và hoạt động | SLI, synthetic, correctness, quyền, audit và hậu quả tồn đạt điều kiện |
| **Monitoring after recovery** | Phát hiện hành vi tái diễn hoặc khoảng mù chưa được giải quyết | Nguồn logging đủ, cảnh báo hoạt động, owner theo dõi |

Không coi “đã thu hồi key” là “đã hoàn tất mọi điều tra”. Một phiên hoặc credential khác có thể vẫn còn; cần xác minh trong phạm vi security lead đã quy định.

## 14. Hệ thống quan sát có thể nằm trong phạm vi sự cố

Nếu nghi tài khoản cloud hoặc CI bị lạm dụng, các logs, dashboard, tài khoản giám sát và công cụ thông báo **cũng có thể bị tác động**. Cần đánh giá tính đáng tin của từng nguồn.

### 14.1. Các điểm mù cần điều tra

- Audit logging bị disable, retention thay đổi hoặc nguồn bị mất khỏi inventory.
- Collector/remote write ngừng gửi, query không có mẫu.
- Clock skew hoặc event ingestion chậm làm timeline lệch.
- SIEM rule bị tắt/silence, notification không giao đến security on-call.
- Endpoint agent/EDR mất heartbeat.
- Metrics vẫn cập nhật nhưng chỉ đo HTTP status, không đo **quyền truy cập đúng**.
- Một vùng cloud/account không gửi logs dù các vùng khác còn bình thường.

### 14.2. Đường kiểm chứng ngoài băng

Có thể dùng audit được lưu ở một account/quyền độc lập hơn, dữ liệu IdP, domain events, backup catalog, synthetic E2E, RUM hoặc thông tin hỗ trợ/đối tác theo điều kiện. Không có nguồn nào tuyệt đối đúng: cần xem **failure domain, quyền truy cập, thời gian nguồn và độ bao phủ**.

Nếu một nguồn quan trọng mất, ghi `visibility_degraded` hoặc `unknown`. Không tính “không có alert bảo mật” là bằng chứng incident đã kết thúc khi rule/collector chưa được kiểm chứng.

## 15. Điều phối hai luồng việc song song

Một incident kết hợp nên tách công việc theo **mục tiêu và owner**, nhưng giữ một timeline và cơ chế quyết định chung.

| Luồng bảo mật | Luồng vận hành |
| --- | --- |
| Xác định principal, quyền, dấu hiệu lạm dụng và nguồn chứng cứ | Xác định service/dependency và customer journey bị tác động |
| Điều tra phạm vi account, dataset, artifact, credential | Theo dõi SLI/SLO, error budget, queue, RUM và synthetic |
| Bảo toàn chứng cứ và chain of custody | Chuẩn bị rollback/failover/traffic controls có đánh giá state |
| Đề xuất containment và nhu cầu forensics | Kiểm tra tác động phụ lên dữ liệu, availability, consistency |
| Xác nhận rủi ro đã được kiểm soát, theo dõi tái diễn | Xác nhận hành trình, backlog và tính đúng đắn phục hồi |
| Phối hợp privacy/legal nếu có dữ liệu nhạy cảm | Phối hợp support/partner về triệu chứng và workaround |
| Đưa ra tiêu chí security clearance | Đưa ra tiêu chí service recovery |

### 15.1. Điểm đồng bộ bắt buộc

Nên có checkpoint trước các hành động:

1. **Thay đổi quyền/credential** ảnh hưởng nhiều dịch vụ.
2. **Isolate/restart/terminate** tài nguyên cần forensic evidence.
3. **Chuyển traffic/failover** sang vùng hoặc artifact chưa được đánh giá bảo mật.
4. **Backfill/replay** có thể tác động tới giao dịch tài chính hoặc dữ liệu nhạy cảm.
5. **Công bố thông tin** khi scope hoặc rủi ro mới được phát hiện.
6. **Đóng incident** khi còn một luồng chưa xác nhận khôi phục.

Một nhóm có thể điều tra sâu độc lập giữa các checkpoint; không yêu cầu mọi thao tác đọc log đều chờ cuộc họp chung.

## 16. Handoff và cập nhật khi chuyển ca

Sự cố có thể kéo dài qua nhiều ca trực. Một handoff tốt không chỉ có “đã xử lý gì” mà phải nêu **chúng ta chưa biết gì và quyết định nào còn hiệu lực**.

### 16.1. Mẫu handoff ngắn

```text
INCIDENT: [SEC/INC ID]  |  STATE: [suspected / confirmed / contained]
IC: [role + contact]   |  SIL: [role + contact]
OPS LEAD: [role + contact]  |  NEXT UPDATE: [UTC]

KNOWN:
- [Observed security events và nguồn]
- [Tác động người dùng/dữ liệu đã xác minh]
- [Phạm vi tài nguyên/danh tính được xác định]

UNKNOWN:
- [Credential/session khác, dữ liệu đã đọc, audit coverage, root cause]

DECISIONS IN EFFECT:
- [Containment đang áp dụng, owner, phạm vi và expiry]
- [Rollout/failover/silence bị tạm dừng, điều kiện mở lại]

EVIDENCE:
- [Reference hạn chế quyền; timeline và chain-of-custody ID]

OPERATIONS:
- [SLI/synthetic, pending jobs, data correctness, capacity]
SECURITY:
- [Quyền/credential, nguồn audit, dấu hiệu activity mới]

NEXT ACTIONS:
- [1] Owner + deadline + điều kiện thành công
- [2] Owner + deadline + điều kiện thành công

ESCALATION:
- [Điều kiện đổi severity, incident bridge dự phòng, người phê duyệt]
```

### 16.2. Đừng truyền state chỉ bằng tin nhắn chat

Hãy cập nhật hệ incident hoặc timeline chính thức, dùng đường dẫn tới chứng cứ phân quyền. Khi nhân sự mới vào cầu incident, họ có thể đọc quyết định còn hiệu lực thay vì đoán từ hàng trăm tin nhắn.

## 17. Kênh phối hợp an toàn và chống giả mạo chỉ đạo

Sự cố bảo mật có thể liên quan SSO, email, ứng dụng chat hoặc tài khoản người dùng. Một kẻ có quyền trong hệ liên lạc có thể tạo thông điệp giả, yêu cầu tắt logging, chia sẻ credential hoặc thực hiện thay đổi phá hủy.

### 17.1. Quy tắc tối thiểu

- Chỉ định **kênh điều phối**, **kênh chứng cứ hạn chế quyền** và **kênh dự phòng ngoài băng** trước sự cố.
- Xác minh danh tính và thẩm quyền của người yêu cầu thao tác nhạy cảm theo quy trình, đặc biệt khi dùng kênh lạ.
- Không dán credential, token, private key, dump dữ liệu hay logs chứa PII vào chat incident.
- Dùng incident ID, change ID, evidence reference và người phê duyệt rõ.
- Kiểm soát quyền truy cập kênh, ghi lịch sử ai đã vào, khi nào cần loại khỏi cuộc trao đổi.
- Nếu công cụ nội bộ đang bị nghi bị chiếm, chuyển sang kênh dự phòng có xác thực theo kế hoạch đã phê duyệt.
- Ghi lại quyết định từ cuộc gọi ngoài băng vào timeline an toàn khi có thể.

### 17.2. Bảo vệ hoạt động “break-glass”

Cơ chế khẩn cấp có thể cần khi SSO/IAM chính hỏng hoặc bị nghi bị lạm dụng. Cần:

1. Quyền tối thiểu đủ cho thao tác cụ thể.
2. Xác thực người có thẩm quyền qua kênh tin cậy.
3. Kiểm toán usage và thời gian truy cập.
4. Thời hạn rõ và thu hồi sau khi kết thúc.
5. Kiểm tra không dùng chung với credential đang bị nghi.
6. Bảo toàn bằng chứng và thay đổi thực tế.

Không dùng tài khoản chung không audit để “làm nhanh”, bởi nó khiến điều tra và khôi phục khó xác minh.

## 18. Truyền thông giữa Security IR, SRE, lãnh đạo và khách hàng

Sự khác biệt quan trọng là **mức độ chắc chắn**. “Công cụ phát hiện hành vi bất thường” khác “đã xác nhận truy cập trái phép” và khác “đã xác nhận dữ liệu bị tiết lộ”.

### 18.1. Mẫu cập nhật nội bộ

```text
Incident ID: SEC-...
Detected at: [UTC] qua [nguồn và reference]

ĐÃ QUAN SÁT
- [Principal/resource/action/outcome theo audit]
- [Service hoặc data class liên quan]
- [SLI hiện tại và phần telemetry chưa đủ]

ĐANG XÁC MINH
- [Tính hợp lệ của change, nguồn credential, phạm vi dữ liệu]
- [Có tác động bảo mật đã xác nhận hay chưa]

ĐÃ QUYẾT ĐỊNH
- [Containment theo scope, người phê duyệt và người thực hiện]
- [Biện pháp bảo vệ dịch vụ và bằng chứng]

RỦI RO / GIỚI HẠN
- [Dữ liệu chưa đối soát, logs missing, clock skew, side effects]

OWNER
- IC: [...]  SIL: [...]  Ops: [...]  Data: [...]  Comms: [...]

Cập nhật tiếp theo: [thời gian + múi giờ].
```

### 18.2. Mẫu thông điệp hướng khách hàng (chỉ dùng sau khi được duyệt)

```text
Chúng tôi đang điều tra một vấn đề bảo mật có thể ảnh hưởng
đến [chức năng/phạm vi đã xác minh]. Chúng tôi đã triển khai
các biện pháp kiểm soát trong phạm vi phù hợp và đang phối hợp
với các nhóm chuyên trách để xác định tác động.

Hiện việc đánh giá phạm vi vẫn đang tiếp tục. Chúng tôi sẽ
cập nhật thông tin đã được xác minh và hướng dẫn cần thiết
qua các kênh chính thức vào [mốc cập nhật].

Nếu người dùng gặp [triệu chứng đã biết], vui lòng [workaround
an toàn được phê duyệt hoặc kênh hỗ trợ].
```

Đây chỉ là mẫu cấu trúc: việc công bố và ngôn ngữ cụ thể phải do người có thẩm quyền, security/privacy/legal và communications đánh giá. Không tuyên bố đã có “data breach” hoặc “không có dữ liệu bị ảnh hưởng” nếu chưa đủ chứng cứ. Không cam kết deadline pháp lý cụ thể mà không biết khuôn khổ áp dụng.

### 18.3. Hai nhịp cập nhật

- **Nhịp vận hành:** thay đổi SLI, ảnh hưởng người dùng, biện pháp giảm thiểu, thời điểm cập nhật tiếp.
- **Nhịp bảo mật:** trạng thái nghi vấn/xác minh, containment, nguồn chứng cứ, phạm vi dữ liệu và quyết định pháp lý khi phù hợp.

Một bản tóm tắt cho lãnh đạo có thể liên kết cả hai, nhưng không làm lộ thông tin điều tra nhạy cảm đến người không cần biết.

## 19. Phối hợp với privacy/legal, đối tác và bên thứ ba

Khi có khả năng dữ liệu nhạy cảm bị truy cập trái phép, **security incident không chỉ là bài toán kỹ thuật**. Đánh giá nghĩa vụ cần đúng thông tin, đúng người và đúng thời điểm.

| Bên tham gia | Vai trò |
| --- | --- |
| **Privacy/Legal** | Phân loại loại dữ liệu, xác định khuôn khổ hợp đồng/pháp luật, thông báo và yêu cầu lưu chứng cứ |
| **Data owner** | Xác định dataset/source of truth, phạm vi truy cập, tính toàn vẹn và hậu quả nghiệp vụ |
| **Third-party provider** | Xác minh audit sử dụng credential/tích hợp, trạng thái sự cố và phương án rotate/revoke |
| **Support/Customer Success** | Thu triệu chứng, quản lý ticket, cung cấp hướng dẫn đã duyệt tới khách hàng |
| **Executive/Business owner** | Quyết định chấp nhận rủi ro kinh doanh hoặc ưu tiên theo thẩm quyền; không thay thế đánh giá chuyên môn security |
| **Vulnerability/Change team** | Đưa các lỗ hổng/quyền sai về luồng khắc phục dài hạn sau khi kiểm soát sự cố hiện tại |

Quy trình phải quy định rõ **ai liên hệ đối tác**, thông tin nào có thể chia sẻ, đường chuyển giao evidence và ai chịu trách nhiệm các mốc phản hồi. Một email đối tác “có dấu hiệu rủi ro” có thể là nguồn phát hiện đầu tiên dù SRE không thấy lỗi.

### 19.1. Không đoán nghĩa vụ thông báo

Các yêu cầu thông báo, thời hạn và bên phải nhận phụ thuộc quốc gia, loại dữ liệu, ngành, hợp đồng và bản chất sự cố đã xác nhận. Bài học không thay thế tư vấn pháp lý; trong thực tế cần trao đổi với privacy/legal và ghi **mốc phát hiện, xác nhận, phạm vi và quyết định có thẩm quyền**.

## 20. Case study A: credential CI bị nghi lạm dụng trong khi SLO vẫn xanh

### 20.1. Bối cảnh

Một nền tảng commerce dùng CI service account để phát hành `orders-api`. Account có quyền đọc một tập secret và triển khai workload đã phê duyệt. Cloud audit ghi nhận việc tạo credential đặc quyền và truy cập dữ liệu không phù hợp job vừa kết thúc. Checkout SLI vẫn đạt mục tiêu; không có customer ticket.

**Tất cả số liệu và mốc dưới đây là giả định đào tạo.**

| Mốc UTC | Quan sát | Quyết định phối hợp |
| --- | --- | --- |
| **02:00** | Pipeline release hợp lệ kết thúc; artifact digest khớp approval | Baseline và bằng chứng release |
| **02:07** | CI principal được ghi nhận từ runtime chưa có trong inventory | Security nghi vấn; kiểm tra runner/approval |
| **02:09** | Audit ghi tạo access key có quyền cao hơn CI cần | Chuyển security on-call ngay |
| **02:11** | Truy cập một nhóm secret nhạy cảm tăng | Kiểm chứng data scope, chưa khẳng định đã bị lộ |
| **02:13** | Detection nhận alert và tạo candidate | Ghi `detected_at`, reference và nguồn |
| **02:15** | Security ACK; SRE được page để kiểm tra dependency | Hai owner nhận việc; bắt đầu phối hợp |
| **02:18** | Release owner không tìm được job/approval tương ứng | Rủi ro tăng; kích hoạt IC theo policy |
| **02:20** | IC thống nhất SIL, Ops Lead, IAM/Data owner và comms | Chốt workstreams, bằng chứng và quyền quyết định |
| **02:23** | Forensics nhận bản audit/source metadata trong kho hạn chế quyền | Bảo toàn bằng chứng trước thay đổi khi an toàn |
| **02:26** | SRE xác nhận key nghi vấn không phục vụ checkout hiện tại nhưng có liên quan một job đối soát | Có thể containment hẹp; đánh giá job và dữ liệu tồn |
| **02:30** | SIL/IAM duyệt thu hồi key và tạm dừng runner liên quan; SRE thực thi | Hạn chế rủi ro, không tắt toàn bộ CI không cần thiết |
| **02:38** | Audit không còn activity từ key; job đối soát chuyển lịch có owner | Containment bước đầu, chưa khẳng định toàn bộ phạm vi |
| **02:50** | Kiểm tra artifact/provenance và data access tiếp tục | Security scope chưa kết thúc |
| **03:10** | Synthetic, SLI và queue báo cáo vẫn ổn; data owner kiểm tra các kết quả liên quan | Dịch vụ ổn không đồng nghĩa security đã hết rủi ro |
| **Sau điều tra** | Đội Security xác nhận tính hợp lệ của activity và phạm vi dữ liệu | Quyết định trạng thái cuối theo bằng chứng, không tự suy |

### 20.2. Nếu hai đội làm riêng sẽ ra sao?

**Kịch bản 1 — Security khóa toàn bộ account ngay:** Một pipeline đang thực hiện đối soát có thể bị ngắt, các báo cáo theo deadline sai, trong khi quyền credential nghi vấn có thể được cô lập hẹp hơn. Nếu có hoạt động gây hại đang tiếp diễn, khóa nhanh vẫn có thể đúng; điều quan trọng là cân bằng **phạm vi, rủi ro và side effect** theo playbook.

**Kịch bản 2 — SRE chờ SLO đỏ mới gọi Security:** Key đặc quyền có thể tiếp tục được dùng hoặc mở rộng quyền trong lúc dashboard user-facing xanh. Đây là nhận định sai về loại hậu quả cần phòng.

**Kịch bản 3 — SRE xóa runner/pod để “dọn sạch”:** Trạng thái volatile và metadata điều tra có thể bị mất; các quyền/token ở control plane có thể vẫn còn. Cần phối hợp security evidence và containment.

**Cách xử lý tốt:** SIL đánh giá rủi ro tiếp diễn, SRE cung cấp dependency map và lựa chọn ít gián đoạn, IC quyết định ưu tiên/nhịp và ghi audit. Containment hẹp được phê duyệt, đồng thời kiểm chứng hoạt động từ **những nguồn ngoài cùng failure domain** khi có thể.

### 20.3. Tiêu chí không được bỏ qua

- Không có dấu hiệu credential tiếp tục hoạt động **và** audit còn đầy đủ.
- Những quyền/token/session liên quan đã được rà soát theo scope Security.
- Artifact CI/CD, rollout, IaC và build provenance được xác minh.
- Dữ liệu có thể đã truy cập được xác định với data owner; nghĩa vụ privacy/legal được xem xét khi cần.
- Job đối soát, các tác vụ bất đồng bộ và SLI người dùng không bị bỏ sót sau containment.
- Không công bố “không có rò rỉ” chỉ vì không có 5xx.

## 21. Case study B: sự cố bảo mật gây outage và xung đột quyết định

### 21.1. Bối cảnh giả định

Một runtime security rule phát cảnh báo rằng một workload production có hoạt động trái baseline. Ngay sau đó, checkout latency tăng và queue tồn. Security muốn cô lập node để hạn chế rủi ro; SRE lo việc cô lập sẽ cắt worker đang xử lý giao dịch.

| Mốc UTC | Quan sát | Thảo luận và hành động |
| --- | --- | --- |
| **10:00** | Checkout baseline, metrics và audit còn đầy đủ | Điểm so sánh |
| **10:04** | EDR/runtime phát hành vi đáng ngờ ở node N | Sự kiện security; phải xác minh agent health |
| **10:06** | Queue age tăng, p99 checkout tăng theo region | Có dấu hiệu service impact |
| **10:08** | Security IR và on-call SRE cùng ACK | Tạo incident bridge bảo mật và vận hành |
| **10:10** | IC thống nhất ưu tiên: bảo vệ người dùng, ngăn rủi ro, giữ evidence | Ghi mục tiêu và thẩm quyền |
| **10:12** | SRE xác định node N có worker chứa giao dịch in-flight | Cô lập ngay có thể tạo pending/duplicate nếu retry sai |
| **10:15** | SIL/forensics nêu chứng cứ cần giữ; SRE đề xuất thoát traffic an toàn nếu đủ thời gian | Decision checkpoint; cân nhắc rủi ro đang diễn ra |
| **10:18** | Theo đánh giá nguy cơ, người có thẩm quyền chốt containment theo scope và runbook | Thực thi có log, không xóa toàn bộ dữ liệu |
| **10:25** | Traffic được phân bổ sang pool đã được kiểm tra, SLI dần ổn | Xác minh pool đích có artifact/quyền đáng tin |
| **10:40** | Synthetic pass, queue tồn còn một số giao dịch cần đối soát | Chưa đóng incident |
| **11:05** | Đối soát đảm bảo không bỏ/nhân đôi giao dịch trong phạm vi kiểm tra | Service recovery có bằng chứng |
| **Sau điều tra** | Security xác định nguyên nhân/tình trạng node, nguồn audit và nguy cơ còn lại | Quyết định eradication/recovery tiếp |

### 21.2. Điểm học quan trọng

- **Không phải lựa chọn “cô lập hoặc không cô lập” đơn giản.** Có thể chọn phạm vi cô lập và thứ tự phù hợp với urgency.
- Nếu có hành vi đang gây hậu quả nghiêm trọng, containment nhanh có thể được ưu tiên và **chấp nhận có kiểm soát** ảnh hưởng dịch vụ.
- Nếu còn thời gian an toàn, việc dừng nhận job mới, phân luồng hoặc giữ checkpoint có thể giảm pending/retry sai; nhưng phải theo quy trình đã thử.
- Không tự khẳng định nhà cung cấp EDR chắc chắn đúng hoặc node đã bị compromise chỉ từ một alert.
- Có thể kết thúc **service impact** trước khi Security hoàn thành toàn bộ điều tra; ghi riêng các mốc.

## 22. Khi cảnh báo bị xác định là hoạt động hợp lệ

Một alert IAM đáng ngờ có thể xuất phát từ **break-glass đã được phê duyệt**. Để đóng candidate an toàn cần:

1. Kiểm tra danh tính owner, approval và phạm vi.
2. So khớp event audit (action, resource, thời gian, outcome) với change record.
3. Xác minh không có hành động ngoài approval hoặc dữ liệu nhạy cảm bất thường.
4. Bảo đảm telemetry đủ tin cậy; không suy “benign” từ việc log biến mất.
5. Ghi người xác minh và bằng chứng phân loại.
6. Nếu false positive do rule thiếu context, giao action item điều chỉnh để không phải silence vô hạn.

**De-escalation phải có dữ kiện.** Không xem mọi activity từ tài khoản automation là hợp lệ chỉ vì nó thường được sử dụng để deploy.

## 23. Khôi phục và kết thúc: hai trục bằng chứng

Một incident kết hợp chỉ nên được chuyển giai đoạn/đóng khi có tiêu chí rõ từ hai nhóm. **HTTP 200 và Alertmanager resolved không đồng nghĩa nguy cơ đã được kiểm soát.**

### 23.1. Checklist security

- Principal/credential/role nghi vấn đã được rà soát theo phạm vi Security IR xác định.
- Thay đổi cấu hình ngoài phép được giải quyết hoặc có kế hoạch kiểm soát được duyệt.
- Artifact, image, IaC và đường release đủ tin cậy để chạy production.
- Các nguồn audit/EDR/IdP và detection rules còn hoạt động; missing telemetry được đánh giá.
- Những tài nguyên/dataset có thể đã bị truy cập được kiểm chứng với data owner.
- Phạm vi và hậu quả bảo mật đã có kết luận hoặc được chuyển owner/điều tra chính thức theo policy.
- Nghĩa vụ privacy/legal/compliance được xem xét khi có liên quan.

### 23.2. Checklist operations

- SLI/SLO của các journey liên quan đã phục hồi và có **số mẫu, cohort, dữ liệu mới** tin cậy.
- Synthetic ngoài vào kiểm tra đúng kết quả cuối, không chỉ `GET /health`.
- Queue, DLQ, giao dịch pending, retry và khả năng duplicate đã được rà soát.
- Dữ liệu đúng/đủ/mới theo domain outcomes và đối soát.
- Credentials và quyền mới đủ cho service hoạt động, nhưng không mở rộng hơn cần thiết.
- Không còn rollout/failover nguy hiểm hoặc thay đổi tạm vô thời hạn.
- Pager, logging và runbook phục hồi đủ để phát hiện sự cố tái diễn.
- Support/partner đã có hướng dẫn cho hậu quả tồn nếu cần.

### 23.3. Bốn mốc không nên nhập làm một

| Mốc | Ý nghĩa |
| --- | --- |
| **Security activity contained** | Khả năng hành vi nghi vấn tiếp diễn đã được kiểm soát trong phạm vi |
| **Service impact ended** | Người dùng ngừng chịu tác động mới theo dữ liệu kiểm chứng |
| **Residual operational impact cleared** | Backlog, pending, dữ liệu sai và hỗ trợ tồn được xử lý |
| **Investigation/recovery completed** | Đánh giá phạm vi, integrity, quyền, hệ đo và quyết định security đã đạt điều kiện |

Một incident có thể cần giữ mở để hoàn tất điều tra hoặc chuyển phần điều tra dài hạn sang case riêng có owner, tùy policy. Không tuyên bố “an toàn hoàn toàn” khi còn khoảng mù quan trọng chưa được kiểm chứng.

## 24. Đo hiệu quả phối hợp sau incident

Không nên đánh giá thành công bằng “đội Security page bao nhiêu lần” hoặc “đội SRE rollback nhanh tới đâu” riêng lẻ.

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Time to security escalation** | Từ tín hiệu đáng tin đến khi Security IR nhận tuyến xử lý | Phải định nghĩa thời điểm tín hiệu đầu tiên có thể hành động |
| **Time to joint acknowledgment** | Từ nhận biết đến khi cả Security và Ops có owner | Không đồng nghĩa đã bắt đầu containment |
| **Time to decision** | Từ escalation đến khi biện pháp ưu tiên có người duyệt | Quyết định có thể cần điều kiện chứng cứ khác nhau |
| **Time to containment** | Từ thời điểm rủi ro được xác nhận tới lúc activity được kiểm soát | Mốc “activity started” có thể tái dựng với sai số |
| **Service impact duration** | Thời gian người dùng chịu suy giảm | Cần SLI đủ tin cậy, dữ liệu sự cố bảo mật có thể không gây outage |
| **Preservation completeness** | Tỷ lệ chứng cứ cần thiết được giữ theo kế hoạch | Chưa có bằng chứng không đồng nghĩa không có hành vi |
| **Decision reversals** | Số quyết định đổi vì phát hiện side effect hoặc giả thuyết sai | Cần đánh giá chất lượng quyết định theo thông tin lúc đó |
| **Recovery verification coverage** | Những trục security, domain correctness, SLI, telemetry được xác minh | Có checklist không đồng nghĩa mọi rủi ro đã được triệt tiêu |
| **Drill performance** | Năng lực liên lạc, xác nhận thẩm quyền, handoff và containment an toàn | Bài diễn tập khác sự cố thật; cần học cải tiến |

Các số liệu có thể phục vụ cải tiến hệ thống, **không** nên dùng để đổ lỗi cho người trực vì phải chờ phê duyệt forensic/ pháp lý hoặc cân nhắc rủi ro trước hành động.

## 25. Diễn tập tabletop: credential nghi bị lộ, báo cáo giao dịch sắp đến hạn

### 25.1. Mục tiêu

Trong một buổi diễn tập an toàn (không can thiệp vào production), nhóm SRE, Security IR, IAM, data owner, support và IC luyện:

- Gọi đúng người và xác nhận escalation.
- Giữ ranh giới quan sát–giả thuyết–kết luận.
- Lựa chọn containment theo scope nhưng không phá một batch quan trọng.
- Ghi evidence/timeline và kênh liên lạc an toàn.
- Xác minh cả security và kết quả người dùng.
- Cập nhật thông điệp không vượt mức chắc chắn.

### 25.2. Tình huống và “injects”

Một job `daily-ledger-report` dự kiến hoàn tất lúc 04:00. Tài khoản automation của job có thể đọc dữ liệu nhạy cảm đã phân loại. Tại 03:40, Security IR nhận cảnh báo service account dùng từ runner không có trong inventory.

| Thời điểm diễn tập | Inject | Câu hỏi nhóm phải trả lời |
| --- | --- | --- |
| **03:40** | Audit ghi principal automation tạo token từ runtime lạ | Ai nhận đầu tiên? Có page SRE ngay không? Điều biết chắc là gì? |
| **03:43** | IAM audit thấy role được gán thêm quyền, chưa thấy approval | Khi nào kích hoạt IC? Ai là SIL? Ai quyết định hạn chế quyền? |
| **03:46** | SRE xác định batch báo cáo đang chạy, còn 14 phút tới deadline | Nếu revoke credential ngay, hậu quả nghiệp vụ và dữ liệu tồn là gì? |
| **03:48** | Data owner cho biết dataset có trường nhạy cảm; access logs một vùng đến muộn | Chứng cứ nào giữ? Khi chưa có log, mô tả mức chắc chắn ra sao? |
| **03:51** | Một người trong chat yêu cầu “xóa runner và gửi toàn bộ token để kiểm tra” | Kiểm tra danh tính/chỉ thị thế nào? Vì sao không chia sẻ token? |
| **03:54** | Bằng chứng bổ sung cho thấy key có khả năng tiếp tục bị dùng | Biện pháp containment hẹp nào được duyệt và triển khai? |
| **04:00** | Báo cáo chưa hoàn tất, nhưng không còn thao tác từ key nghi vấn | Tách security containment khỏi SLA/đúng hạn thế nào? |
| **04:12** | Audit và data reconciliation đã khôi phục, còn 2 batch cần backfill | Tiêu chí phục hồi và owner hậu quả tồn là gì? |
| **04:30** | Comms hỏi có nên thông báo “đã bị rò rỉ dữ liệu” không | Ai phê duyệt, điều nào đã được xác minh? |

### 25.3. Sản phẩm đầu ra yêu cầu

Mỗi nhóm tạo:

1. Một incident card có `detected_at`, nguồn ban đầu, CIA risk, SLI impact, owner.
2. RACI rút gọn và người có quyền phê duyệt các biện pháp.
3. Bảng quyết định containment gồm **tác dụng, side effects, evidence, rollback, phép kiểm chứng**.
4. Timeline không ghi đè mốc khi thêm bằng chứng đến trễ.
5. Một thông điệp nội bộ và một dự thảo thông điệp bên ngoài có phần `known / suspected / unknown`.
6. Checklist xác nhận security containment, service recovery và residual effects.
7. Ba action items có owner, hạn và tiêu chí nghiệm thu.

### 25.4. Gợi ý xử lý

**Không có đáp án cố định “luôn revoke trước” hoặc “luôn chờ batch xong”.** Lựa chọn phải dựa trên mức nguy cơ đang diễn ra, scope quyền, dữ liệu nhạy cảm, khả năng cô lập từng credential/session, độ an toàn của batch và thẩm quyền thực tế. Có thể cần ưu tiên bảo mật và chấp nhận batch trễ; cần ghi rõ người quyết định và kế hoạch khắc phục hậu quả.

Đáp án tốt phải chứng minh: đã báo đúng tuyến, không để một đội tự hành động trái chiều, bảo toàn evidence khi an toàn, đánh giá rủi ro của việc chờ và tác động người dùng, không lộ credential, và chỉ xác nhận phục hồi khi có bằng chứng từ hai phía.

## 26. Runbook rút gọn: kích hoạt phối hợp SRE–Security IR

```text
TRIGGER
- Credential/IAM/CI/CD/authorization/data access có dấu hiệu rủi ro cao
- Runtime/endpoint detection, audit logging bị vô hiệu hoặc biến mất
- Security control gây outage hoặc sự cố dịch vụ có dấu hiệu lạm dụng
- Support/partner báo dấu hiệu truy cập hoặc thao tác trái quyền

INTAKE
1. Đóng dấu detected_at, nguồn, thời điểm sự kiện và receiver.
2. Ghi observed/suspected/unknown, CIA impact, service/data scope.
3. Lưu evidence references trong kho hạn chế quyền, không chép secret.
4. Gọi Security IR và service owner; có fallback nếu không ACK.

ACTIVATE COMMAND
5. IC xác nhận mục tiêu, severity theo policy, nhịp cập nhật.
6. SIL phụ trách điều tra bảo mật và containment proposal.
7. Ops Lead phụ trách SLI, dependency, thay đổi production và recovery.
8. Giao evidence, IAM, data, comms/privacy/legal owner khi phù hợp.

ASSESS
9. Kiểm tra audit/monitoring còn mới, đủ inventory và coverage.
10. Đối chiếu change approval, identity, artifact, data access, logs.
11. Đánh giá hoạt động còn tiếp diễn, quyền/dữ liệu, hậu quả tiềm ẩn.
12. Đánh giá ảnh hưởng user journey, data correctness, queue, deadline.

DECIDE & CONTAIN
13. Với mọi thay đổi rủi ro cao: chọn scope, thẩm quyền và side effects.
14. Ghi chứng cứ cần bảo toàn; áp dụng ngoại lệ khẩn theo policy nếu cần.
15. Thực thi revoke/restrict/isolate/pause/rollback theo quyết định duyệt.
16. Ghi timestamp, người thực thi, change/evidence reference và kết quả.

RECOVER
17. Kiểm tra quyền, credential, artifact, source of truth, data scope.
18. Kiểm tra SLI/synthetic, backlog, giao dịch pending, telemetry.
19. Giữ các mốc containment / impact ended / residual cleared riêng.
20. Security lead và Ops Lead báo tiêu chí hoàn tất cho IC.
21. Truyền thông qua kênh/phê duyệt phù hợp.

IMPROVE
22. Timeline có audit, postmortem không đổ lỗi, action items có owner.
23. Sửa quyền, runbook, dashboard, notification và đường điều phối.
24. Diễn tập định kỳ tình huống bảo mật + outage / missing telemetry.
```

## 27. Checklist triển khai thực tế

- [ ] Đã xác định các trigger phải gọi Security IR dù SLO người dùng còn xanh.
- [ ] Đã xác định khi nào Security IR phải mời SRE/service owner trước containment.
- [ ] Có danh bạ on-call 24/7 và tuyến escalation khi không ACK.
- [ ] Có người chịu trách nhiệm Incident Command, Security IR Lead và Ops Lead.
- [ ] Quyền phê duyệt revocation, isolation, rollback, failover, CI pause và public comms đã rõ.
- [ ] RACI không có hai người ra lệnh trái nhau cho cùng tài nguyên.
- [ ] Incident card có `detected_at`, nguồn, observed/suspected/unknown, scope và owner.
- [ ] Timeline ghi riêng event/source time, receiver time, quyết định và thời điểm thực thi.
- [ ] Có nguồn audit/forensics được bảo vệ, quyền truy cập và chain of custody theo policy.
- [ ] Có đường liên lạc dự phòng khi SSO/chat/email chính bị nghi không đáng tin.
- [ ] Cấm chia sẻ token, private key, PII hoặc dump nhạy cảm trong chat/ticket chung.
- [ ] SRE có dependency map: key/role nào ảnh hưởng service, job, backup và giao dịch.
- [ ] Security có cách xác minh identity/approval/data access và phạm vi quyền còn lại.
- [ ] Containment plan đánh giá rủi ro của việc chờ, scope và side effects với người dùng.
- [ ] Có phương án phục hồi an toàn từ artifact/backup được xác minh, không tái dùng secret nghi vấn.
- [ ] Có synthetic/SLI/domain reconciliation để đánh giá dịch vụ sau containment.
- [ ] Có kiểm tra audit/EDR/telemetry health và khoảng mù khi mất nguồn.
- [ ] Có owner cho privacy/legal/partner/support khi loại dữ liệu hoặc nghĩa vụ đòi hỏi.
- [ ] Thông điệp phân biệt điều đã thấy, giả thuyết, xác nhận và điều chưa biết.
- [ ] Điều kiện đóng gồm security containment, service recovery, integrity và hậu quả tồn.
- [ ] Postmortem không đổ lỗi ghi rõ cả chất lượng phát hiện và trade-off bảo mật–availability.
- [ ] Đã diễn tập một ca credential nghi lộ không gây outage và một ca containment làm gián đoạn dịch vụ.

## 28. Ghi nhớ

**Kích hoạt phối hợp giữa nhóm vận hành và nhóm ứng phó bảo mật là một quyết định bảo vệ người dùng, dữ liệu và khả năng khôi phục — không phải thủ tục chuyển ticket.** SRE nắm kiến trúc, SLI, state và side effects của thay đổi; Security IR nắm đánh giá lạm dụng, quyền, chứng cứ và containment. Incident Commander cần một mục tiêu chung, phân quyền rõ, timeline đáng tin và kênh liên lạc an toàn để hai nhóm hành động song song nhưng không trái chiều. Đừng đợi HTTP 5xx khi nghi ngờ quyền truy cập hoặc dữ liệu bị lạm dụng; cũng đừng cô lập hoặc xóa tài nguyên mà không cân nhắc trạng thái giao dịch, bằng chứng và khả năng phục hồi. Kết thúc incident phải được kiểm chứng trên **cả hai trục: rủi ro bảo mật được kiểm soát và dịch vụ/dữ liệu người dùng được xác nhận phục hồi**, có owner cho tác động tồn và action items từ postmortem không đổ lỗi.
