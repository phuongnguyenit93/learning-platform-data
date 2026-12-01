# Chuẩn bị runbook, mẫu thông báo và danh sách kiểm tra

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Lúc 09:05, tỷ lệ thanh toán thành công giảm mạnh. Người trực tìm được một trang tài liệu chỉ ghi “kiểm tra lỗi và rollback nếu cần”, nhưng không cho biết dashboard nào đáng tin, ai có quyền đổi tuyến thanh toán, liệu rollback có tương thích dữ liệu hiện tại hay phải kiểm tra các giao dịch đã thu tiền nhưng chưa có đơn. Cùng lúc, bộ phận chăm sóc khách hàng hỏi khi nào dịch vụ phục hồi; mỗi nhóm đưa ra một thông điệp khác nhau. Incident Commander (IC) phải vừa điều phối kỹ thuật vừa tự nhớ từng bước xác nhận khôi phục.

Ba loại tài sản được chuẩn bị trước giúp giảm những khoảng trống đó:

1. **Runbook** biến dấu hiệu quan sát được thành các bước chẩn đoán, giảm thiểu và xác minh **có điều kiện an toàn**.
2. **Mẫu thông báo** giúp đội chia sẻ đúng mức độ chắc chắn và cập nhật nhất quán cho nội bộ, khách hàng, đối tác.
3. **Danh sách kiểm tra (checklist)** giúp không bỏ sót các trách nhiệm, điểm quyết định và bằng chứng quan trọng trong từng giai đoạn incident.

Ba loại này có mục đích khác nhau, nhưng cần dùng chung **service_id, incident_id, chính sách severity, nguồn dữ liệu và liên kết hiện hành**. Chuẩn bị tốt giúp đội chuyển nhanh từ **phát hiện → phân cấp → Incident Command → điều tra → giảm thiểu → khôi phục có chứng cứ → truyền thông → postmortem không đổ lỗi**.

**Kết quả học tập:** Sau bài này, người học có thể:

- Phân biệt runbook, playbook, procedure, mẫu thông báo và checklist; xác định khi nào nên dùng mỗi loại.
- Viết runbook theo **triệu chứng/hành trình**, với tiền điều kiện, phạm vi, quyền thao tác, tiêu chí dừng, giảm thiểu, rollback, kiểm chứng và chuyển cấp.
- Tạo mẫu thông báo nội bộ/bên ngoài phù hợp với trạng thái incident, tránh suy đoán nguyên nhân hoặc hứa ETA chưa có cơ sở.
- Thiết kế checklist theo vai trò và giai đoạn để IC, Technical Lead, Scribe và Communications sử dụng khi áp lực cao.
- Kết nối các tài sản với alert, bản đồ phụ thuộc, dashboard, lịch trực và incident record.
- Kiểm thử tài liệu bằng tabletop/game day, theo dõi độ mới và sửa dựa trên bằng chứng thực tế.

## 1. Phân biệt các tài sản hướng dẫn ứng phó

| Tài sản | Câu hỏi chính | Dạng sử dụng | Ví dụ |
| --- | --- | --- | --- |
| **Runbook** | Với dấu hiệu này, kiểm tra và thao tác an toàn theo thứ tự nào? | Hướng dẫn vận hành có điều kiện và điểm xác minh | Chẩn đoán checkout timeout, rollback cấu hình đã được duyệt |
| **Playbook** | Với loại tình huống này, cần phối hợp các vai trò/quy trình nào? | Chiến lược ứng phó nhiều nhánh, liên đội | Major incident do mất vùng, liên hệ IC/DB/network/vendor |
| **SOP / procedure** | Một thao tác lặp lại được thực hiện và kiểm soát ra sao? | Quy trình chuẩn, có thể được runbook tham chiếu | Thủ tục tạo quyền JIT, phê duyệt failover |
| **Mẫu thông báo** | Nói điều gì với ai và khi nào, bằng mức chắc chắn nào? | Văn bản có trường thay thế, cần kiểm chứng trước khi gửi | Initial acknowledgement, update, recovery notice |
| **Checklist** | Điều quan trọng nào bắt buộc đã được xem xét/xác nhận? | Danh sách thao tác hoặc quyết định ngắn có đánh dấu | Checklist tuyên bố incident, xác nhận khôi phục |
| **Postmortem template** | Sau sự cố cần lưu dữ kiện và học hỏi như thế nào? | Cấu trúc phân tích nguyên nhân hệ thống và cải tiến | Timeline, contributing factors, action item |

**Không nên dùng một runbook dài thay cho mọi tài sản.** Runbook giúp Technical Lead thao tác, checklist giúp IC xác nhận điểm quyết định, mẫu thông báo giúp Communications duy trì thông tin nhất quán. Một playbook có thể liên kết nhiều runbook nhưng không được lặp lại toàn bộ lệnh/chi tiết dễ lỗi thời.

### 1.1. Bốn tiêu chí của tài liệu dùng được trong incident

1. **Tìm được:** Người trực có đường đi rõ từ alert, service catalog hoặc incident record.
2. **Hiểu được:** Không đòi hỏi trí nhớ của tác giả; ký hiệu, điều kiện và chủ sở hữu minh bạch.
3. **Làm được:** Quyền, công cụ, đường dự phòng và thao tác đã được kiểm thử với vai trò trực thực tế.
4. **Kiểm chứng được:** Có bằng chứng cho tác động trước/sau, trạng thái dữ liệu và việc còn tồn.

Một runbook “cập nhật năm nay” nhưng chỉ người viết mới hiểu là **chưa sẵn sàng**. Một checklist dài đến mức không ai dùng trong SEV-1 cũng có thể vô dụng. Tài liệu cần vừa **đủ sâu cho người thực thi** vừa **đủ ngắn ở tuyến quyết định**.

## 2. Chọn runbook dựa trên dấu hiệu chứ không đoán root cause

Trong phút đầu, người trực thường chỉ biết **triệu chứng và ảnh hưởng**. Vì vậy nên đặt đường tìm kiếm runbook theo **hành trình/dịch vụ/symptom**, không chỉ theo nguyên nhân đã kết luận.

| Dấu hiệu người trực quan sát | Runbook nên tìm | Những giả thuyết chưa được khẳng định |
| --- | --- | --- |
| Tỷ lệ checkout hợp lệ thành công giảm | Checkout — tỷ lệ hoàn tất thấp | Gateway, inventory, payment, database, feature flag |
| Login không tạo được phiên mới | Identity — lỗi đăng nhập đầu-cuối | SSO, token issue, DNS, policy, network |
| Thanh toán đã chấp thuận nhưng đơn chưa ghi | Payment/order consistency — trạng thái giao dịch không rõ | Timeout, mất phản hồi, lỗi commit, webhook trễ |
| Queue age tăng vượt hạn giao việc | Messaging — tác vụ không hoàn tất đúng hạn | Consumer dừng, broker lỗi, upstream không phát event |
| Nhiều dịch vụ timeout cùng vùng | Shared dependency — lỗi kết nối hoặc nền tảng vùng | DNS, certificate, network, IAM, control plane |
| Không mở được công cụ vận hành | Response-tool fallback — mất SSO/PAM/chat/observability | Phụ thuộc chung với hệ thống chính, lỗi phân quyền |

**Quy tắc:** Một alert có thể dẫn tới nhiều runbook. Trang đầu phải chỉ ra **cách lựa chọn dựa trên dữ kiện**, phạm vi áp dụng và các điều kiện phải chuyển sang nhánh khác.

### 2.1. Runbook theo hành trình và theo thành phần

- **Runbook hành trình:** Bắt đầu từ kết quả người dùng như tạo đơn, đăng nhập, nhận vé; liên kết các phụ thuộc cần kiểm tra. Hữu ích khi chưa biết dịch vụ nào là nguyên nhân.
- **Runbook dịch vụ:** Kiểm tra metric, trạng thái và biến thể deploy của một service. Hữu ích cho owner đã được paging.
- **Runbook nền tảng:** Chuyên về DNS, IAM, database, network, Kubernetes hoặc queue; chỉ nhóm có quyền tương ứng thực hiện.
- **Runbook phục hồi an toàn dữ liệu:** Đối soát, xử lý bản ghi pending, phân biệt trạng thái chưa rõ; có kiểm soát rủi ro cao hơn thao tác ứng dụng thông thường.

Kết nối các runbook bằng **liên kết và mã dịch vụ ổn định**. Tránh sao chép nguyên một SOP failover vào nhiều nơi vì khi cập nhật dễ lệch phiên bản.

## 3. Kiến trúc của một runbook sẵn sàng ứng phó

Runbook nên trả lời cả **điều cần làm** và **điều tuyệt đối không làm khi chưa có chứng cứ hoặc quyền**.

### 3.1. Metadata ở đầu tài liệu

| Trường | Cần ghi |
| --- | --- |
| **ID / tiêu đề** | Tên theo symptom, service_id và phiên bản nếu có |
| **Mục tiêu** | Hành trình hoặc trạng thái cần phục hồi; khác mục tiêu tìm root cause |
| **Phạm vi** | Môi trường production/staging, region, phiên bản, loại khách hàng hoặc feature flag |
| **Trigger** | Alert, SLI, phản ánh hoặc tình huống dẫn tới tài liệu |
| **Owner / reviewer** | Đội chịu trách nhiệm và đội phụ thuộc cần duyệt |
| **Quyền yêu cầu** | Đọc telemetry, JIT, thẩm quyền thay đổi production, kiểm soát dữ liệu |
| **Prerequisites** | Dashboard, runbook liên quan, thông tin cấu hình, trạng thái backup/replication |
| **Risks / stop conditions** | Dữ liệu, thanh toán, quyền riêng tư, thay đổi lan rộng, thiếu khả năng quan sát |
| **Escalation** | Tuyến on-call, IC, security/data owner/vendor khi phù hợp |
| **Recovery evidence** | SLI kết quả người dùng, kiểm tra dữ liệu, backlog và phân đoạn |
| **Review information** | Last verified, tested version, bằng chứng diễn tập, các ngoại lệ đang mở |

Một runbook không cần nhúng số điện thoại cá nhân hay token. Dùng **link đến nguồn on-call hiện hành và hệ thống quản lý quyền**. Đối với thao tác nguy cơ cao, link tới SOP có thẩm quyền; không tạo lối tắt bỏ kiểm soát.

### 3.2. Sáu khối nội dung phải có

1. **Triage:** Xác nhận signal đáng tin, ảnh hưởng người dùng, thời điểm bắt đầu, môi trường/vùng.
2. **Diagnose:** Kiểm tra các giả thuyết theo dấu hiệu có thể xác nhận/bác bỏ, không chỉ liệt kê hàng chục lệnh.
3. **Decide:** Điều kiện để chọn phương án; ai có quyền quyết định; rủi ro và điều kiện dừng.
4. **Mitigate:** Các bước cụ thể, thứ tự, phạm vi, cách ghi lại và điều kiện tránh thao tác trùng.
5. **Verify and rollback:** Tín hiệu sau thay đổi, kết quả end-to-end và cách hoàn tác **khi an toàn**.
6. **Escalate and hand off:** Khi nào gọi đội khác/IC, dữ liệu cần chuyển giao, phần còn tồn và cách lưu timeline.

Thiếu khối **Verify** dễ gây tuyên bố khôi phục nhầm khi chỉ một dashboard xanh. Thiếu **Decide/Stop** dễ gây thao tác nguy hiểm vì runbook bị hiểu là lệnh phải thực hiện vô điều kiện.

## 4. Viết bước hành động theo cấu trúc kiểm soát

Mỗi thao tác quan trọng nên có mô tả ngắn dạng sau:

| Thuộc tính | Câu hỏi mẫu |
| --- | --- |
| **Why** | Thao tác này nhằm giảm tác động nào? |
| **When** | Tín hiệu nào cho phép thực hiện; điều gì khiến chưa được thực hiện? |
| **Who** | Vai trò nào có quyền thực hiện, ai phê duyệt, ai quan sát? |
| **Where** | Service, namespace, account, cluster, environment, region và nhóm traffic nào? |
| **What** | Cần làm thay đổi gì, bằng công cụ/runbook tham chiếu nào? |
| **Before** | Snapshot/baseline, idempotency, backup, trạng thái dữ liệu và tác động của bước trước? |
| **Expected** | Trong khoảng quan sát phù hợp, metric/hành trình nào phải cải thiện? |
| **Abort/Rollback** | Dấu hiệu nào phải dừng, có thể hoàn tác bằng cách nào và khi nào không thể? |
| **Record** | Ghi change ID, người thực hiện, người phê duyệt, thời điểm và kết quả ở đâu? |

**Ví dụ không đạt:** “Nếu Payment API timeout, thử chuyển provider.”  
**Ví dụ tốt hơn:** “Chỉ xem xét chuyển một phần traffic trả trước sang provider B nếu tích hợp B đã được phê duyệt/kiểm thử, trạng thái giao dịch pending được đối soát, quyền thay đổi được cấp và có metric theo provider để kiểm chứng. Nếu không đáp ứng, dừng và gọi Payments + owner dữ liệu; không retry thanh toán trạng thái chưa rõ.”

### 4.1. Thao tác có tính phá hủy và không thể hoàn tác

Đối với chuyển primary database, replay queue, xóa dữ liệu, sửa quyền truy cập hoặc thao tác khóa chứng thực, câu “rollback nếu lỗi” có thể **không khả thi**. Runbook phải chỉ rõ:

- Có thể đảo ngược tác động nào, tác động nào không?
- Backup, snapshot hoặc trạng thái replication có được **xác minh** chưa?
- Có thể thực hiện trên một nhóm nhỏ/canary trước không?
- Quyền data owner/security/technical approver nào bắt buộc?
- Nếu dừng giữa chừng, trạng thái hệ thống và dữ liệu có thể ở đâu?

Không hứa rằng mọi thao tác đều có rollback. Khi không chứng minh được phương án hoàn tác an toàn, nên ưu tiên biện pháp **giảm ảnh hưởng có giới hạn** hoặc chuyển cấp để quyết định với đúng thẩm quyền.

### 4.2. Cảnh báo về tự động hóa và lệnh

Lệnh mẫu có thể hữu ích, nhưng trong tài liệu đào tạo nên ưu tiên **cấu trúc thao tác và precondition** hơn một câu lệnh production cụ thể thiếu ngữ cảnh. Khi triển khai lệnh thật:

1. Ghi rõ môi trường, biến đầu vào, tài nguyên đích và phiên bản công cụ.
2. Phân biệt thao tác **read-only/dry-run** với thao tác thay đổi.
3. Không dùng wildcard rộng hoặc target mặc định dễ chọn nhầm production.
4. Gắn bước phê duyệt, kiểm tra trạng thái trước/sau và giới hạn retry.
5. Không để lệnh chứa mật khẩu, token, thông tin thanh toán hay dữ liệu cá nhân.
6. Kiểm tra script trên môi trường an toàn và kiểm chứng hoạt động ở phiên bản hiện hành.

Một runbook có thể tham chiếu **script được quản lý phiên bản và có kiểm soát quyền**, thay vì chép lệnh nguy hiểm vào wiki.

## 5. Mẫu runbook Markdown dùng để biên soạn

Mẫu dưới đây chỉ là **khung soạn**, không tự động là một phương án production đã được phê duyệt.

~~~markdown
# Runbook: <service_id> — <triệu chứng/hành trình>

Runbook ID: RB-<service>-<symptom>
Owner team: <owner>
Reviewer: <đội liên quan>
Scope: <production/staging, region, version, cohort>
Last verified: <timestamp + timezone>
Test evidence: <link tabletop/game day>
Status: <verified / partial / stale>

## 1. Khi nào mở tài liệu này?
- Trigger: <SLI/alert/triệu chứng>
- Không áp dụng khi: <điều kiện loại trừ>
- Dấu hiệu rủi ro phải tuyên bố incident ngay: <data/security/impact>

## 2. Triage trong những phút đầu
- [ ] Xác minh service/environment và thời điểm đầu tiên
- [ ] Xác minh tác động end-to-end theo nhóm người dùng
- [ ] Kiểm tra mức độ mới và vùng bao phủ của telemetry
- [ ] Quyết định tuyên bố/escalate theo incident policy
- [ ] Mở incident record nếu cần, gắn IC và owner

## 3. Giả thuyết và phép kiểm chứng
| Giả thuyết | Bằng chứng cần tìm | Điều bác bỏ | Owner |
| --- | --- | --- | --- |
| <H1> | <metric/query> | <điều kiện> | <team> |

## 4. Lựa chọn giảm thiểu
- Mục tiêu: <kết quả người dùng cần khôi phục>
- Tiền điều kiện: <trạng thái hệ thống, dữ liệu, công suất>
- Quyền và phê duyệt: <vai trò, link SOP>
- Stop conditions: <tín hiệu bắt buộc dừng>
- Phương án: <thao tác được kiểm soát / script version>
- Dấu hiệu thành công: <SLI và thời gian quan sát>
- Cách hoàn tác hoặc chuyển cấp: <điều kiện an toàn>

## 5. Xác minh và xử lý tồn đọng
- [ ] Hành trình đầu-cuối hoạt động trên phân đoạn bị ảnh hưởng
- [ ] Không có dữ liệu/giao dịch trùng hoặc trạng thái chưa rõ bỏ sót
- [ ] Queue, retry, DLQ và webhook đã có owner nếu chưa hoàn tất
- [ ] Khách hàng và bên liên quan được cập nhật theo chính sách

## 6. Timeline, bàn giao và cải tiến
- Incident ID / change ID: <link>
- Ai thực hiện, ai duyệt, timestamp và kết quả: <ghi vào incident record>
- Những điều chưa biết: <giả thuyết còn mở>
- Handoff: <người nhận, xác nhận, việc tồn>
- Action item/runbook gap: <owner, hạn, phép kiểm tra lại>
~~~

Không nên để các placeholder **chưa được thay** khi xuất bản một runbook được đánh dấu verified. Chủ sở hữu phải điền và kiểm thử các trường liên quan với hệ thống thực tế.

## 6. Ví dụ runbook: tỷ lệ thanh toán trả trước suy giảm

### 6.1. Phạm vi và điều kiện áp dụng

**Hệ thống giả định:** Checkout API gọi Payment Adapter, Order Database và một nhà cung cấp thanh toán. Có hai hành trình: **trả trước** và **thanh toán khi nhận hàng**. Email xác nhận là xử lý nền. Incident xảy ra khi tỷ lệ hoàn tất đơn trả trước giảm, hoặc khách báo đã thanh toán nhưng không có mã đơn.

| Trường | Giá trị minh họa |
| --- | --- |
| **ID** | RB-CHECKOUT-PAID-LOW-SUCCESS |
| **Trigger** | Paid-checkout journey success giảm hoặc giao dịch thanh toán có trạng thái không rõ |
| **Owner** | Commerce Reliability và Payments; Data Platform cho dữ liệu đơn |
| **Impact** | Người mua không hoàn tất đơn, nguy cơ thu tiền trùng hoặc đơn không được ghi |
| **Dữ liệu cần** | Journey SLI theo region/provider, trace correlation, payment status, DB commit, pending reconciliation |
| **Điều kiện dừng** | Không thể xác minh trạng thái giao dịch, dữ liệu sai khác lan rộng, mất nguồn quan sát tin cậy |
| **Đường điều phối** | On-call Checkout → Payments/Data Platform → IC theo mức ảnh hưởng |

Các ngưỡng, URL và route phải là giá trị được tổ chức xác nhận, **không có số SLA chung** cho mọi dịch vụ thanh toán.

### 6.2. Bước 1 — Triage và khai báo

1. Xác minh **production, region, loại thanh toán, khoảng thời gian** và tính mới của dữ liệu.
2. Đo **số giao dịch hợp lệ hoàn tất / tổng giao dịch hợp lệ**; kiểm tra traffic để tránh mẫu số quá nhỏ hoặc giao dịch từ chối hợp lệ bị coi là lỗi.
3. Hỏi liệu giao dịch “được PSP chấp thuận nhưng không có đơn” đã được xác nhận bằng bằng chứng hay chỉ là phản ánh chưa đối chiếu.
4. Đánh giá **rủi ro dữ liệu/tài chính**. Nếu đáng tin cậy và có khả năng gây hậu quả lớn, tuyên bố incident theo chính sách mà không đợi xác định nguyên nhân.
5. Tạo record với incident ID, severity tạm thời, ảnh hưởng đã biết/chưa rõ, IC/owner và lần cập nhật tiếp.

### 6.3. Bước 2 — Tách nhánh giả thuyết

| Giả thuyết | Bằng chứng cần xem | Khi nào chuyển nhóm? |
| --- | --- | --- |
| Payment Adapter/PSP timeout | Client timeout, provider status, trace theo request và region | Khi dấu hiệu liên quan provider, gọi Payments/vendor liaison |
| Order Database commit lỗi | DB commit error, transaction state, replication lag, lock contention | Khi dữ liệu sai/trễ hoặc nghi mất commit, gọi Data Platform |
| Checkout rollout/config mới | Change timeline, canary cohort, feature flag, chênh giữa versions | Khi lỗi tương quan thay đổi có căn cứ, gọi deploy owner |
| Network/DNS dùng chung | DNS failures, TLS errors, vùng lỗi và các dịch vụ khác | Khi nhiều service có cùng pattern, gọi Platform/Network |
| Queue/webhook trễ | Event age, DLQ, consumer lag, đối soát status cuối | Khi kết quả cuối cùng phụ thuộc xử lý nền, gọi Messaging/Payments |

Các nhánh là **giả thuyết**. Cùng thời điểm phát sinh timeout và rollout không chứng minh rollout gây lỗi; phải kiểm chứng bằng dữ liệu và mức tác động sau thay đổi.

### 6.4. Bước 3 — Chọn giảm thiểu với hàng rào an toàn

~~~mermaid
flowchart TD
    A["Đã xác minh ảnh hưởng paid-checkout"] --> B{"Có rủi ro giao dịch trạng thái chưa rõ / thu trùng?"}
    B -->|"Có"| C["Huy động Payments + Data owner; đối soát và chặn retry mù"]
    B -->|"Chưa thấy"| D["Tiếp tục điều tra theo bằng chứng"]
    C --> E{"Có phương án giảm thiểu đã thử và được phê duyệt?"}
    D --> E
    E -->|"Có"| F["Giới hạn phạm vi/canary; thực hiện theo quyền và runbook"]
    E -->|"Không"| G["Giảm chức năng an toàn, điều phối ảnh hưởng và chuyển cấp"]
    F --> H{"SLI và tính đúng đắn được xác minh?"}
    H -->|"Chưa"| I["Dừng/mở rộng điều tra hoặc hoàn tác an toàn theo điều kiện"]
    H -->|"Có"| J["Theo dõi ổn định, backlog và giao dịch pending"]
~~~

**Các phương án có thể cân nhắc** (không phải mệnh lệnh thực thi):

- **Rollback cấu hình/phiên bản ứng dụng:** Chỉ khi biết rollback tương thích schema, trạng thái dữ liệu và đường phục hồi đã được kiểm chứng.
- **Chuyển một phần traffic sang provider dự phòng:** Chỉ khi provider B sẵn sàng, điều kiện tài chính/hợp đồng phù hợp, idempotency được kiểm soát, có cách theo dõi giao dịch pending và người có quyền phê duyệt.
- **Tạm dừng trả trước nhưng giữ trả sau:** Chỉ nếu nghiệp vụ/pháp lý cho phép, hành trình thay thế đã được kiểm thử và khách hàng được thông báo rõ.
- **Điều chỉnh retry/timeout có giới hạn:** Tránh tạo retry storm hoặc nhiều lần thu tiền; cần rõ idempotency key và trạng thái giao dịch.

Nếu không có phương án an toàn, **không tự phát minh lệnh khôi phục dưới áp lực**. IC điều phối chuyển cấp, truyền thông và bảo vệ người dùng; Technical Lead tiếp tục kiểm tra lựa chọn phù hợp.

### 6.5. Bước 4 — Kiểm chứng và đóng vấn đề

Một mục trong checklist recovery phải phân biệt:

- Hành trình **tạo đơn trả trước mới** đã thành công lại ở những vùng/provider bị ảnh hưởng.
- Hành trình **trả sau** vẫn hoạt động, không bị biện pháp giảm thiểu làm lỗi.
- Trạng thái **authorized/captured/settled/refunded** và đơn hàng được đối soát theo nguồn chuẩn, không tự retry giao dịch chưa rõ.
- Các webhook, retry queue, DLQ và backlog có kế hoạch giải quyết; không có giao dịch mất dấu.
- Những phân đoạn khách hàng hoặc phương thức thanh toán ít traffic cũng được kiểm tra thích hợp.
- Communications đã gửi bản cập nhật đúng mức độ phục hồi và việc tồn, không tuyên bố “đã sửa hết” chỉ vì 5xx giảm.

Việc đã **mitigated** không tự chứng minh đã **recovered**; và recovered có thể khác thời điểm **closed** khi còn đối soát tồn đọng có owner. Runbook phải kết nối quyết định đóng với chính sách incident và hồ sơ hiện tại.

## 7. Ví dụ runbook cho một phụ thuộc vận hành bị lỗi

Giả sử SSO nội bộ không cấp phiên mới khi Identity production đang suy giảm. Runbook ứng phó không nên hướng dẫn người trực chia sẻ password hoặc bỏ MFA. Nó nên nêu:

1. **Dấu hiệu kích hoạt:** Người trực không mở được dashboard/runbook/console bằng đường đăng nhập thông thường; phân biệt lỗi SSO với lỗi mạng/tài khoản cá nhân.
2. **Ảnh hưởng:** Vẫn đo được những gì về người dùng? Có thể paging IC và owner qua kênh độc lập không?
3. **Nguồn dự phòng:** Bản runbook đã kiểm chứng, kênh điều phối, danh bạ khẩn và nguồn telemetry còn truy cập được.
4. **Quyền hợp lệ:** Liên hệ IAM/Security duty và vai trò có thẩm quyền để đánh giá JIT hoặc break-glass theo chính sách đã duyệt, không sử dụng tùy tiện.
5. **An toàn:** Không lưu secret trong log/chat; các thao tác production quan trọng vẫn cần thẩm quyền và điều kiện dữ liệu.
6. **Khôi phục:** Kiểm chứng người dùng tạo phiên mới thành công, những phân đoạn cũ được xử lý phù hợp và công cụ vận hành đã vào lại được.
7. **Kết thúc:** Thu hồi quyền đặc biệt, kiểm tra audit, nhập bù timeline khi công cụ chính khôi phục.

**Ranh giới:** Đây là runbook **điều phối khi mất đường truy cập**, không thay thế SOP vận hành IAM hoặc bí quyết lấy chứng thực. Người thực thi phải đi qua cơ chế đã được phê duyệt và kiểm toán.

## 8. Mẫu thông báo: mục tiêu và nguyên tắc biên soạn

Trong khủng hoảng, nhóm kỹ thuật liên tục thay đổi giả thuyết. Mẫu thông báo giúp chia sẻ **sự thật đã xác minh** mà không biến một suy đoán thành tuyên bố chính thức.

### 8.1. Bảy thông tin thường cần

1. **Sự kiện/incident ID** ở kênh nội bộ, nếu phù hợp.
2. **Chức năng bị ảnh hưởng** theo cách người nhận hiểu được.
3. **Phạm vi và thời điểm** đã xác minh hoặc đang ước lượng.
4. **Trạng thái hiện tại:** đang điều tra, giảm thiểu, theo dõi, đã phục hồi một phần/toàn bộ theo bằng chứng.
5. **Điều chưa rõ:** Những nhận định vẫn là giả thuyết, không khẳng định nguyên nhân.
6. **Hành động hoặc hướng dẫn an toàn** dành cho người nhận nếu có.
7. **Thời điểm cập nhật tiếp**, kênh hoặc nơi tìm trạng thái chính thức.

Mẫu phải cho phép dùng khi **chưa có ETA**. Nếu chưa có dữ liệu đủ tin cậy để dự báo khôi phục, hãy nói rõ chưa thể cung cấp ETA và hẹn **thời điểm cập nhật tiếp**. Không dùng “sắp xong”, “đã chắc chắn do vendor” hoặc “không ảnh hưởng dữ liệu” nếu chưa được xác minh.

### 8.2. Phân biệt người nhận

| Người nhận | Điều cần biết | Điều nên tránh |
| --- | --- | --- |
| **Đội ứng phó** | Impact, severity, giả thuyết có nguồn, owner, quyết định cần duyệt, việc tiếp và mốc phản hồi | Kết luận root cause sớm, chỉ nói “đang xử lý” |
| **Lãnh đạo/duty manager** | Hậu quả người dùng, phạm vi, rủi ro, nguồn lực/nhận định cần quyết định | Chi tiết log dài không phục vụ quyết định |
| **Chăm sóc khách hàng** | Kịch bản phản hồi khách, hành vi an toàn, chức năng nào hoạt động, lần cập nhật tới | Gợi ý retry có thể gây giao dịch trùng |
| **Khách hàng** | Điều gì có thể không hoạt động, từ khi nào nếu biết, nên làm gì và khi nào có thông tin mới | Lộ thông tin nội bộ, dữ liệu cá nhân, suy đoán kỹ thuật |
| **Đối tác/vendor** | Thông số lỗi đủ để phân tích, thời điểm có timezone, phạm vi tích hợp, incident reference | Payload nhạy cảm không cần thiết hoặc yêu cầu thiếu dữ kiện |
| **Security/privacy/legal** | Dấu hiệu rủi ro, nguồn chứng cứ và phạm vi dữ liệu theo phân quyền | Công bố thông tin điều tra ra kênh công khai |

### 8.3. Độ chắc chắn trong ngôn ngữ

| Mức | Có thể viết | Không nên viết |
| --- | --- | --- |
| **Đã xác minh** | “Tỷ lệ hoàn tất trả trước suy giảm ở region A từ khoảng 09:05” | “Mọi khách hàng đều bị lỗi” nếu chưa kiểm tra |
| **Đang xác minh** | “Đang xem xét khả năng liên quan Payment Adapter” | “Payment Adapter gây sự cố” |
| **Ước lượng** | “Bằng chứng hiện có cho thấy ảnh hưởng bắt đầu khoảng 09:05” | “Sự cố bắt đầu chính xác 09:05” khi không có dữ kiện |
| **Chưa có ETA đáng tin** | “Chưa thể xác nhận thời điểm khôi phục; cập nhật tiếp lúc 09:30” | “Sẽ sửa xong trong 10 phút” |
| **Khôi phục một phần** | “Giao dịch mới đã cải thiện, còn xử lý các giao dịch pending” | “Toàn bộ hệ thống đã bình thường” |

**Tập trung tác động trước nguyên nhân.** Khi root cause chưa biết, cập nhật vẫn có ích nếu thông báo rõ vùng ảnh hưởng, trạng thái và hành vi khách hàng nên làm/không nên làm.

## 9. Bộ mẫu thông báo theo vòng đời incident

Mỗi mẫu dưới đây là **văn bản có trường thay thế**, cần người có quyền kiểm chứng và phê duyệt trước khi gửi. Các mốc thời gian chỉ là ví dụ, không quy định nhịp cố định cho mọi tổ chức.

### 9.1. Mẫu tuyên bố nội bộ ban đầu

~~~text
[INCIDENT INITIAL — NỘI BỘ]
Incident: <incident_id>
Declared at: <timestamp + timezone>
Severity: <SEV tạm thời + căn cứ; mức độ tin cậy>
Service/journey: <service_id, hành trình bị ảnh hưởng>
Impact đã xác minh: <ai, chức năng gì, vùng nào, từ khi nào>
Đang xác minh: <điều chưa chắc và nguồn bằng chứng cần kiểm tra>
Incident Commander: <vai trò/người được giao>
Technical Lead: <vai trò/người được giao>
Comms/Scribe: <vai trò/người được giao>
Kênh chính + bridge: <liên kết có quyền>
Mục tiêu tức thời: <giảm tác động nào, rủi ro nào cần ngăn>
Lần cập nhật tới: <timestamp + timezone>
~~~

Không tự lấy **severity từ mức ưu tiên của alert**; quyết định dựa trên chính sách và tác động. Nếu chưa có IC trong phút đầu, ghi **IC đang được huy động** và người tạm điều phối, không giả tên một người chưa nhận trách nhiệm.

### 9.2. Mẫu cập nhật nội bộ định kỳ

~~~text
[INCIDENT UPDATE — NỘI BỘ]
Incident: <incident_id> — <severity/status hiện tại>
As of: <timestamp + timezone>
Tác động hiện tại: <số liệu và nguồn; phân đoạn bị ảnh hưởng>
Thay đổi so với lần trước: <tăng/giảm/không đổi có bằng chứng>
Điều đã xác minh: <facts>
Giả thuyết đang thử: <hypotheses và owner>
Biện pháp đã thực hiện: <change ID, người duyệt, kết quả>
Rủi ro và việc chưa rõ: <data, backlog, vùng chưa quan sát>
Việc tiếp theo: <action, owner, mốc phản hồi>
Quyết định cần hỗ trợ: <nếu có>
Next update: <timestamp + timezone>
~~~

**Không có tin mới vẫn cần nói thật:** “Phạm vi đã xác minh chưa thay đổi; nhóm đang chờ kết quả đối soát giao dịch, cập nhật tiếp…” tốt hơn im lặng khi đã cam kết lịch.

### 9.3. Mẫu thông báo khách hàng khi đang điều tra

~~~text
[THÔNG BÁO DỊCH VỤ — ĐANG ĐIỀU TRA]
Chúng tôi đang ghi nhận <chức năng/hành trình> có thể không hoạt động
đúng như kỳ vọng đối với <nhóm/vùng bị ảnh hưởng đã xác minh>.
Các dấu hiệu hiện có cho thấy sự cố bắt đầu khoảng <thời gian nếu biết>.
Đội ngũ đang xác minh phạm vi và triển khai các bước giảm ảnh hưởng.
<Hướng dẫn an toàn dành cho khách hàng nếu đã được duyệt>.
Chúng tôi sẽ cập nhật tình trạng tiếp theo lúc <thời gian + múi giờ>
tại <kênh chính thức>. Chúng tôi chưa xác nhận nguyên nhân/ETA
nếu chưa có bằng chứng đáng tin cậy.
~~~

Không công khai **incident ID nội bộ, người trực, link dashboard, phiên cấu hình hoặc dữ liệu nhạy cảm** nếu không có lý do và quyền phê duyệt. Nếu một nhóm người dùng không bị ảnh hưởng, không mở rộng câu chữ thành “toàn bộ khách hàng” chỉ để đơn giản hóa.

### 9.4. Mẫu sau khi giảm thiểu nhưng còn việc tồn

~~~text
[SERVICE UPDATE — MITIGATED / MONITORING]
Chúng tôi đã triển khai một biện pháp giảm ảnh hưởng lúc <thời gian>.
<Chức năng> hiện <đã cải thiện/phục hồi ở phạm vi nào>,
dựa trên <bằng chứng phù hợp để công bố>.
Chúng tôi tiếp tục theo dõi tính ổn định và xử lý <tác động còn lại:
giao dịch pending, thông báo trễ, dữ liệu cần đối soát...>.
<Hướng dẫn khách hàng nếu có>.
Lần cập nhật kế tiếp: <timestamp + timezone>.
~~~

**Mitigated không đồng nghĩa recovered.** Mẫu phải cho phép ghi rõ biện pháp tạm thời và giới hạn, ví dụ một phương thức thanh toán đã hoạt động lại nhưng dữ liệu cũ vẫn cần đối soát.

### 9.5. Mẫu xác nhận khôi phục/đóng

~~~text
[SERVICE RECOVERY / RESOLUTION]
Từ <thời gian có căn cứ>, <hành trình/chức năng> đã đáp ứng
điều kiện khôi phục tại <phạm vi/region/nhóm khách hàng>.
Chúng tôi đã xác minh bằng <phép kiểm tra hoặc kết quả phù hợp để công bố>.
<Các vấn đề tồn đọng ảnh hưởng khách hàng, kênh hỗ trợ và cam kết xử lý>.
Chúng tôi tiếp tục theo dõi và sẽ thông tin thêm nếu có thay đổi.
<Câu cảm ơn/xin lỗi phù hợp chính sách tổ chức>.
~~~

Chỉ dùng từ **resolved** khi được người có thẩm quyền xác nhận theo chính sách và đã xử lý cách thông báo phần hậu quả còn tồn. Không tuyên bố “không mất dữ liệu” nếu nhóm dữ liệu chưa có bằng chứng.

### 9.6. Mẫu yêu cầu vendor hỗ trợ khẩn

~~~text
[VENDOR SUPPORT ESCALATION]
Internal reference: <incident_id>
Integration/product/region: <đối tượng>
First observed: <timestamp + timezone>
Customer impact: <hành trình, tỷ lệ hoặc phạm vi đã xác minh>
Symptoms: <error class, correlation/request IDs đã lọc nhạy cảm>
Checks completed: <đã xác minh điều gì; giới hạn quan sát>
Assistance requested: <câu hỏi kỹ thuật rõ, thông tin cần từ vendor>
Current workaround: <nếu có, không chứa cấu hình nhạy cảm>
Internal contact route: <kênh/owner được ủy quyền>
Next sync: <timestamp + timezone>
~~~

Vendor status **không tự là bằng chứng khôi phục người dùng** của hệ thống mình. Đội nội bộ vẫn cần đo SLI, trạng thái giao dịch và dữ liệu.

## 10. Quy trình phê duyệt và phát hành thông báo

### 10.1. Tách ba công việc

1. **Thu thập dữ kiện:** Technical Lead/owner cung cấp metric, phạm vi, kết quả thao tác và độ chắc chắn.
2. **Biên tập thông điệp:** Communications chuyển dữ kiện thành ngôn ngữ phù hợp đối tượng, tránh lộ bí mật và hứa quá khả năng.
3. **Phê duyệt/phát hành:** Vai trò có quyền theo chính sách xác nhận nội dung/kênh/thời điểm. Khi có rủi ro bảo mật, quyền riêng tư hoặc nghĩa vụ hợp đồng, phối hợp bộ phận chuyên trách.

IC **điều phối và bảo đảm có thông điệp kịp thời**, nhưng không mặc nhiên sở hữu quyền đăng status page hoặc quyết định nghĩa vụ pháp lý. Với tổ chức nhỏ, một người có thể kiêm vai trò nhưng **phân biệt lúc soạn, lúc duyệt và lúc gửi**.

### 10.2. Nhịp cập nhật không thay thế tính chính xác

| Tình huống | Ví dụ nhịp thiết kế | Điều cần làm |
| --- | --- | --- |
| SEV-1/major incident | Cập nhật nội bộ ngắn thường xuyên; ngoài theo lịch công bố, ví dụ 15–30 phút | Nêu impact, điều chưa rõ, hành động và lần cập nhật tới |
| SEV-2 | Ví dụ 30–60 phút hoặc theo mốc quan trọng | Điều chỉnh khi phạm vi tăng, giảm hoặc phát sinh rủi ro |
| SEV-3 | Theo ticket/kênh phù hợp | Không spam người dùng nhưng bảo đảm bên liên quan được biết |

Đây là **ví dụ tham khảo**, không phải chuẩn áp dụng mọi nơi. Nhịp thật phải dựa vào chính sách nội bộ, hợp đồng, quy định và năng lực vận hành. Khi có thay đổi lớn về tác động, cần cập nhật **ngoài lịch**, không đợi timer. Khi chưa có tiến triển, vẫn giữ cam kết cập nhật và nói điều đã xác minh.

### 10.3. Một nguồn dữ kiện cho nhiều kênh

~~~mermaid
flowchart LR
    A["Metrics, user reports, workstreams"] --> B["Incident record: facts, impact, timeline"]
    B --> C["IC / Technical Lead xác nhận dữ kiện"]
    C --> D["Communications soạn theo audience"]
    D --> E{"Đúng thẩm quyền duyệt?"}
    E -->|"Chưa"| F["Chỉnh sửa / bổ sung xác minh"]
    F --> D
    E -->|"Rồi"| G["Status page / CS / partner update"]
    G --> H["Lưu phiên bản thông điệp, thời gian, người duyệt"]
    H --> B
~~~

Không tự động đăng nguyên bản chat, log hoặc giả thuyết kỹ thuật ra ngoài. Bản thông báo đã gửi cần được lưu trong incident record, bao gồm thời điểm và phiên bản, để sau đó so khớp với timeline và giải thích nếu nhận định thay đổi.

## 11. Checklist: nhiệm vụ không được bỏ qua dưới áp lực

Checklist khác runbook ở **mức chi tiết**. Runbook giải thích *thực hiện và kiểm chứng như thế nào*. Checklist nhắc *điểm nào cần được xác nhận* trong một giai đoạn hoặc vai trò.

Một checklist hữu ích:

- **Có thể hành động:** “Ghi owner của giao dịch pending” thay vì “xem xét giao dịch”.
- **Có điểm kích hoạt:** Chỉ chạy checklist khôi phục khi đang xác nhận recovery, không phải mọi phút.
- **Có người chịu trách nhiệm:** IC chịu trách nhiệm điều phối, owner kỹ thuật cung cấp bằng chứng, Communications lo công bố.
- **Có điều kiện bỏ qua:** Một mục không áp dụng được đánh dấu **N/A và lý do**, không im lặng coi như đạt.
- **Có bằng chứng/link:** Mục quan trọng ghi nơi kiểm tra, timestamp hoặc người xác nhận.
- **Không dài vô hạn:** Checklist ở tuyến quyết định nên ngắn; chi tiết nằm ở runbook/SOP.

### 11.1. Loại checklist theo thời điểm

| Loại | Khi mở | Người phụ trách chính |
| --- | --- | --- |
| **Initial triage & declaration** | Sau alert/triệu chứng đáng tin hoặc phản ánh người dùng | Primary on-call, người tuyên bố incident |
| **Incident Command activation** | Khi chính sách yêu cầu điều phối liên đội/major incident | IC/duty coordinator |
| **Technical mitigation** | Trước khi thực hiện thay đổi có tác động production | Technical Lead/owner thao tác |
| **Communications** | Trước mỗi bản cập nhật nội bộ/bên ngoài | Communications Lead |
| **Recovery verification** | Khi tác động dường như đã giảm và cần xác nhận khôi phục | IC + các owner bị ảnh hưởng |
| **Handoff** | Đổi ca, đổi IC/owner hoặc chuyển từ điều tra sang xử lý hậu quả | Người bàn giao và người nhận |
| **Closure & learning** | Khi cân nhắc đóng incident và chuẩn bị hậu kiểm | IC/Scribe/owner |

Checklist theo giai đoạn bổ sung cho nhau; **không đồng nghĩa một người tự thực hiện mọi dòng**.

## 12. Checklist dành cho người trực trong những phút đầu

**Trigger:** Nhận alert có khả năng ảnh hưởng người dùng, phát hiện sai lệch dữ liệu hoặc nhận phản ánh đáng tin cậy.

- [ ] Xác nhận **service_id, environment, region và hành trình**; không điều tra nhầm staging/canary.
- [ ] Kiểm tra nguồn dữ liệu còn mới, traffic đủ đại diện và dấu hiệu ảnh hưởng **người dùng/nghiệp vụ**.
- [ ] Ghi **first impact ước lượng, detected_at** và điều đang biết/chưa biết.
- [ ] Xem có dấu hiệu **mất/sai dữ liệu, rò rỉ, giao dịch trùng, an toàn hoặc ảnh hưởng lan nhanh** cần kích hoạt ngay không.
- [ ] Xem chính sách tuyên bố incident, phân cấp severity **theo tác động hiện tại**, không theo nhãn alert đơn lẻ.
- [ ] Tuyên bố incident/tạm thời nếu đủ căn cứ; ghi **incident_id, declared_at, mức và lý do**.
- [ ] Gọi owner chính/phụ thuộc; nếu không ACK, thực hiện tuyến chuyển cấp, không để incident vô chủ.
- [ ] Mở incident record/kênh phối hợp; chỉ định người tạm điều phối và lần cập nhật kế tiếp.
- [ ] Gắn runbook symptom, dashboard và bản đồ phụ thuộc; chưa thao tác thay đổi khi thiếu tiền điều kiện quan trọng.
- [ ] Nếu runbook không đúng hoặc hệ thống quan sát bị lỗi, **ghi giới hạn và gọi đúng chuyên môn**.

**Không cần hoàn thành mọi phép kiểm chứng trước khi tuyên bố** nếu rủi ro lớn đã có cơ sở đáng tin. Mục tiêu checklist là giúp người trực nhanh chóng nhận ra lúc cần huy động thay vì chờ tìm root cause.

## 13. Checklist kích hoạt Incident Command

**Trigger:** Major incident, nhiều đội cùng bị ảnh hưởng hoặc incident policy yêu cầu có IC.

- [ ] Có **IC chính/backup** xác nhận đã nhận trách nhiệm, không chỉ được tag trong chat.
- [ ] Có **Technical Lead**, Communications, Scribe và owner của những workstream chủ yếu; một người kiêm vai trò phải rõ.
- [ ] Kênh điều phối chính/bridge hoạt động; link tới record được ghim, quyền truy cập được kiểm tra.
- [ ] Mô tả **mục tiêu giảm tác động ngay** và tiêu chí người dùng cần khôi phục.
- [ ] Ghi severity/tác động theo phân đoạn, nguồn dữ kiện và **mức độ chắc chắn**.
- [ ] Phân công những giả thuyết chính, người chịu trách nhiệm, thời điểm báo lại; tránh hai đội cùng thay đổi không phối hợp.
- [ ] Lập nhịp check-in và thông tin nội bộ/khách hàng theo chính sách.
- [ ] Xác định quyền phê duyệt **rollback, failover, sửa dữ liệu và thông báo bên ngoài**.
- [ ] Đánh dấu những rủi ro **dữ liệu, an ninh, retry storm, phụ thuộc chung** cần theo dõi.
- [ ] Nếu chat/SSO/tracker lỗi, kích hoạt đường dự phòng được phê duyệt và giữ **một timeline chuẩn**.

IC nên giao hành động cụ thể và ghi người nhận. Không tự thay vai trò người có thẩm quyền kỹ thuật chỉ vì đang điều phối cuộc họp.

## 14. Checklist trước, trong và sau thao tác giảm thiểu

### 14.1. Trước thao tác

- [ ] Vấn đề và **mục tiêu tác động** được phát biểu rõ: muốn giảm lỗi của hành trình nào?
- [ ] Có đủ bằng chứng cho giả thuyết/biện pháp; đã cân nhắc lựa chọn ít rủi ro hơn?
- [ ] Đã xác minh **đúng service, environment, account, region, version và traffic cohort**.
- [ ] Thao tác thuộc phạm vi runbook/script được quản lý và đúng **phiên bản** đã kiểm thử?
- [ ] Có người thực hiện, người phê duyệt và điều kiện **JIT/break-glass** nếu cần?
- [ ] Đã kiểm tra **data consistency, idempotency, replication, backup/snapshot**, khi có liên quan?
- [ ] Có metric/SLI và tín hiệu quan sát đủ mới để biết tác động sau thay đổi?
- [ ] Có **stop conditions, điều kiện hoàn tác an toàn và rủi ro không thể đảo ngược** được ghi?
- [ ] IC và các đội có thể bị ảnh hưởng đã biết thời điểm/phạm vi thao tác?
- [ ] Có nơi ghi **change ID, timestamp, actor, approver** và kết quả?

### 14.2. Trong thao tác

- [ ] Thực hiện **đúng phạm vi**, từng bước và ưu tiên canary khi phù hợp.
- [ ] Không có thao tác xung đột đang chạy trên cùng thành phần/dữ liệu.
- [ ] Theo dõi tác động người dùng và các chỉ số an toàn; dừng nếu chạm điều kiện đã định.
- [ ] Thông báo thay đổi quan trọng và **trạng thái thực hiện** vào kênh chung.

### 14.3. Sau thao tác

- [ ] Đo thay đổi trước/sau trên khoảng thời gian có ý nghĩa; không chỉ kiểm tra một request.
- [ ] Kiểm tra hành trình của vùng, cohort, payment method hoặc tenant trước đó bị ảnh hưởng.
- [ ] Kiểm tra **dữ liệu chưa rõ trạng thái, queue, retry, DLQ, webhook** khi liên quan.
- [ ] Nếu thất bại, thực hiện phương án dừng/hoàn tác **chỉ khi an toàn và có quyền**; nếu không, chuyển cấp.
- [ ] Ghi kết quả và quyết định tiếp tục/theo dõi, cập nhật IC và Communications.
- [ ] Thu hồi quyền tạm, đóng phiên đặc quyền khi không còn cần và ghi chứng cứ.

## 15. Checklist truyền thông và xác nhận khôi phục

### 15.1. Kiểm tra trước khi gửi thông báo

- [ ] Người nhận và **kênh** đúng: nội bộ, CS, khách hàng, vendor, security/privacy.
- [ ] Nội dung nêu **tác động người dùng** trước, có phạm vi và timestamp khi đã xác minh.
- [ ] Facts, giả thuyết và điều chưa rõ được phân biệt; không đổ lỗi cho vendor/đội/người.
- [ ] Không có dữ liệu cá nhân, log nhạy cảm, token, tài khoản hoặc chi tiết nội bộ không được phép.
- [ ] Có hướng dẫn an toàn cho khách hàng **nếu đã được duyệt**; tránh yêu cầu retry thanh toán thiếu kiểm soát.
- [ ] Không hứa ETA khi chưa có dự báo đủ tin cậy; có **lần cập nhật kế tiếp**.
- [ ] Nội dung được Communications/role có thẩm quyền duyệt; security/privacy/legal tham gia khi phù hợp.
- [ ] Bản đã gửi có phiên bản, thời điểm, người duyệt và đường dẫn được lưu vào incident record.

### 15.2. Kiểm tra trước khi tuyên bố recovered

- [ ] **SLI đầu-cuối** của những hành trình ảnh hưởng đạt mức chấp nhận được theo chính sách.
- [ ] Không chỉ endpoint 200/pod Running; synthetic hoặc giao dịch hợp lệ chứng minh kết quả người dùng.
- [ ] Đã kiểm tra **đúng các region/tenant/cohort/phương thức** bị ảnh hưởng, không chỉ một mẫu nhỏ.
- [ ] Dữ liệu/tiền/trạng thái giao dịch đã được đối soát hoặc còn việc tồn có kiểm soát theo policy.
- [ ] Queue lag, DLQ, webhook, retry storm và tác vụ nền không còn gây tác động không được kiểm soát.
- [ ] Không có rủi ro mới từ biện pháp giảm thiểu; trạng thái ổn định đủ để tránh tuyên bố sớm.
- [ ] Owner kỹ thuật cung cấp bằng chứng, IC xác nhận theo chính sách và Communications cập nhật phần còn lại.
- [ ] Nếu chỉ khôi phục một phần, thông báo **partial recovery** và giữ những công việc/tác động còn mở rõ ràng.

### 15.3. Kiểm tra trước khi đóng incident

- [ ] Thời điểm **first impact, detected, declared, mitigated, recovered, closed** được ghi/ước lượng có nguồn.
- [ ] Các hành động giảm thiểu và quyền đặc biệt còn hiệu lực đã được chuyển giao hoặc thu hồi phù hợp.
- [ ] Công việc tồn đọng có **owner, hạn, mức ảnh hưởng còn lại và đường theo dõi**.
- [ ] Các bên cần biết nhận được bản cập nhật kết thúc/phục hồi đúng phạm vi.
- [ ] Timeline có đủ quyết định và bằng chứng để thực hiện postmortem không đổ lỗi.
- [ ] Đã xác định ai chủ trì hậu kiểm, runbook gap và action items; không chờ sửa xong mọi thứ mới được đóng nếu policy cho phép.

**Kết thúc incident khác kết thúc cải tiến.** Postmortem và kiểm thử runbook thường được thực hiện sau đóng với trách nhiệm rõ, còn các hậu quả khách hàng chưa xử lý phải tiếp tục được quản lý.

## 16. Mẫu checklist dưới dạng dữ liệu có cấu trúc

Một số tổ chức cần sinh checklist tự động theo severity và vai trò. Ví dụ YAML dưới đây chỉ minh họa **schema thiết kế**, không phải cấu hình dùng trực tiếp trong một hệ thống incident:

~~~yaml
checklist_id: checkout-recovery-review
version: "example-1.0"
applies_to:
  journey_id: paid-checkout
  environment: production
owner_team: commerce-reliability
trigger: before_declaring_recovered

items:
  - id: journey-success
    task: Verify legitimate paid-checkout completion for affected segments
    responsible_role: checkout-technical-lead
    evidence_required: true
    evidence_type: dashboard_and_safe_end_to_end_test
    required: true
  - id: pending-payment-reconciliation
    task: Confirm pending payment states are reconciled or controlled
    responsible_role: payments-owner
    evidence_required: true
    required: true
  - id: order-consistency
    task: Confirm order records and payment references are consistent
    responsible_role: data-platform-owner
    evidence_required: true
    required: true
  - id: async-backlog
    task: Review queue age, webhook retries, and DLQ
    responsible_role: messaging-owner
    evidence_required: true
    required: true
  - id: customer-update
    task: Publish verified recovery status with remaining impact
    responsible_role: communications-lead
    evidence_required: true
    required: true

response_options: [DONE, BLOCKED, NOT_APPLICABLE, NOT_DONE]
not_applicable_requires_reason: true
completion:
  reviewed_by: incident-commander
  record_timestamp_with_timezone: true
  store_evidence_in_canonical_incident_record: true
~~~

Không tạo động lực để người trực **đánh dấu DONE cho đủ**. Những mục **BLOCKED/NOT_DONE** cần được hiển thị và dẫn tới quyết định rõ: tiếp tục incident, chấp nhận rủi ro có thẩm quyền, hoặc chuyển việc tồn theo chính sách.

## 17. Kết nối ba bộ tài sản vào luồng ứng phó

### 17.1. Từ alert tới một điểm bắt đầu rõ

~~~mermaid
flowchart LR
    A["Alert / customer report"] --> B["Service catalog + incident policy"]
    B --> C["Runbook theo symptom/journey"]
    C --> D["Checklist triage / declare"]
    D --> E["Incident Command và timeline"]
    E --> F["Runbook mitigation + guardrails"]
    E --> G["Mẫu thông báo + approval"]
    F --> H["Checklist recovery"]
    G --> I["Bản cập nhật đã phát hành"]
    H --> J["Recovered / closed theo bằng chứng"]
    J --> K["Postmortem + sửa runbook/templates/checklists"]
~~~

Sơ đồ là **luồng sử dụng thông tin**, không yêu cầu tất cả bước diễn ra tuần tự. Trong major incident, điều tra, giảm thiểu, phối hợp và truyền thông thường diễn ra **song song**.

### 17.2. Dữ liệu dùng chung để tránh mâu thuẫn

| Trường | Nguồn chuẩn nên dùng | Những tài sản tham chiếu |
| --- | --- | --- |
| **service_id và owner** | Service catalog | Runbook, checklist, alert |
| **On-call hiện tại** | Công cụ paging/on-call | Runbook, playbook, checklist |
| **Incident ID, severity, impact, trạng thái** | Incident tracker | Mẫu thông báo, checklist, kênh điều phối |
| **Dashboard/trace** | Hệ thống observability | Runbook, checklist recovery |
| **Quyền thao tác** | IAM/PAM và access policy | Runbook, checklist mitigation |
| **Chính sách công bố** | Communications policy | Mẫu thông báo, checklist duyệt |
| **Phiên bản thao tác** | Repository/script được duyệt | Runbook, hậu kiểm |

Nếu phải sao chép một giá trị, ghi rõ **nguồn, thời điểm và khả năng lỗi thời**. Tên người đang trực không nên được hardcode trong runbook; đây là loại dữ liệu biến động theo ca.

### 17.3. Truy cập khi chính công cụ tài liệu gặp sự cố

Một runbook rất tốt nhưng chỉ tồn tại trong wiki sau SSO đang lỗi sẽ không giúp người trực. Cần:

- Đường đọc tài liệu dự phòng được phê duyệt và kiểm soát quyền;
- Snapshot tối thiểu cho những runbook/phone routes quan trọng, có **phiên bản và cơ chế cập nhật**;
- Mẫu thông báo/nhật ký có thể sử dụng khi chat/tracker gián đoạn;
- Quy trình truy cập quyền khẩn riêng, **không nhúng secrets vào snapshot**;
- Diễn tập người trực mới không có phiên đăng nhập cũ.

Đường dự phòng phải được kiểm chứng về **tính độc lập với SSO/DNS/region**, không chỉ là một URL khác dùng cùng backend.

## 18. Quản trị phiên bản, rà soát và chất lượng

### 18.1. Vòng đời runbook và mẫu

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
| --- | --- | --- |
| **Draft** | Nội dung đang soạn, chưa được xác minh | Có reviewer và phạm vi thử nghiệm |
| **Reviewed** | Owner và chuyên môn liên quan đã đọc, kiểm tra logic | Còn phải chứng minh thực thi được |
| **Tested / Verified** | Đã thử theo kịch bản, vai trò, quyền và phiên bản nêu rõ | Có bằng chứng và giới hạn kiểm thử |
| **Partially verified** | Một số nhánh hoặc môi trường được thử | Gắn nhãn rõ các bước NOT TESTED |
| **Stale** | Có thay đổi ảnh hưởng hoặc quá kỳ review, cần xác minh lại | Không dùng như bảo đảm khôi phục an toàn |
| **Retired** | Không còn thuộc kiến trúc hiện tại | Giữ lịch sử cho postmortem nếu cần |

**Ngày cập nhật gần nhất không đủ chứng minh đã kiểm thử.** Cần lưu dấu **ai đã thử**, với vai trò và quyền gì, hệ thống ở phiên bản nào, tác vụ nào hoàn thành và giới hạn nào còn mở.

### 18.2. Những thay đổi buộc xem lại

- Thay đổi API, logic retry, idempotency, feature flag, luồng giao dịch.
- Tách/gộp dịch vụ, chuyển region/cloud/cluster, thay nguồn data hoặc replication.
- Thay công cụ quan sát, alert label, tuyến on-call, quyền IAM/PAM hoặc cấu hình SSO.
- Thay vendor, phương thức thanh toán, bảo mật, hợp đồng/điều kiện truyền thông.
- Incident thật cho thấy runbook thiếu bước, dữ liệu sai, checklist bị bỏ qua hoặc mẫu thông báo gây hiểu nhầm.
- Game day thất bại, người trực mới không tìm được tài liệu hoặc thao tác không an toàn.

**Quy trình review** nên gắn với thay đổi kiến trúc và triển khai, không chỉ dựa vào lịch nhắc mỗi quý. Một runbook lỗi thời cần cảnh báo và owner sửa trước khi được dùng cho thao tác rủi ro cao.

### 18.3. Trách nhiệm duy trì

| Tài sản | Người chịu trách nhiệm nội dung | Người nên review |
| --- | --- | --- |
| Runbook dịch vụ | Service owner / on-call rotation | Platform, data/security nếu liên quan |
| SOP thay đổi nhạy cảm | Owner chuyên môn của tài nguyên | IAM/security, data owner hoặc approver phù hợp |
| Playbook major incident | Incident management/SRE | IC, kỹ thuật, communications, CS/Business |
| Mẫu thông báo | Communications / Customer Operations | IC, pháp lý/privacy/security khi cần |
| Checklist theo giai đoạn | Incident management phối hợp các đội | Người trực thực tế, IC dự phòng và Scribe |
| Bộ kiểm thử tài liệu | Owner tài sản + người phụ trách diễn tập | Người mới trực hoặc nhóm không phải tác giả |

Người duy trì nên có **đường nhận feedback ngay sau incident**. Chẳng hạn một checkbox thiếu hoặc một URL lỗi cần tạo task sửa nhanh, không chờ postmortem lớn.

## 19. Kiểm thử tài liệu bằng tabletop và game day

### 19.1. Vì sao chỉ đọc duyệt là chưa đủ?

Người review có thể hiểu hết tài liệu vì đã thiết kế hệ thống, trong khi người trực mới không biết tên cluster cũ, thiếu quyền dashboard hoặc không hiểu từ “rollback an toàn”. Cần dùng người tham gia **không phải tác giả** và cho họ tiếp cận tài liệu như ca thật.

| Cấp kiểm thử | Mục tiêu | Bằng chứng |
| --- | --- | --- |
| **Static review** | Các mục bắt buộc, link, metadata và quyền đều có | Checklist review, owner ký xác nhận |
| **Walkthrough** | Người trực tìm đúng runbook và chọn nhánh theo symptom | Thời gian tìm, câu hỏi phát sinh, link lỗi |
| **Tabletop** | IC/Technical Lead/Communications hiểu điểm quyết định và thông điệp | Quyết định, draft mẫu, checklist có bằng chứng |
| **Safe technical test** | Phép quan sát, dry-run, quyền và script hoạt động trong phạm vi đã duyệt | Log test, thay đổi vô hại hoặc sandbox |
| **Controlled game day** | Công cụ và vai trò phối hợp khi có lỗi giả lập | Timeline, stop conditions, kết quả end-to-end |
| **Incident feedback** | Runbook/mẫu/checklist hữu ích dưới áp lực thật | Action item từ hậu kiểm không đổ lỗi |

Không cần làm gián đoạn production để chứng minh mọi thứ. **Không cố ý xóa dữ liệu, tắt audit hoặc gây lỗi SSO/PSP production** chỉ vì bài test. Với nhánh rủi ro cao, tabletop + sandbox và review phê duyệt có thể là bước phù hợp; ghi **chưa kiểm thử production** thay vì đánh dấu verified tuyệt đối.

### 19.2. Phiếu đánh giá runbook

1. Người mới trực có tìm được tài liệu từ alert trong thời gian mục tiêu không?
2. Title/triggers có khớp dấu hiệu hay dẫn nhầm người đọc tới root cause giả định?
3. Dashboard/trace có đúng vùng, đúng phiên bản và đủ mới?
4. Bước nào thiếu quyền, chứa thuật ngữ mơ hồ hoặc yêu cầu trí nhớ người viết?
5. Có **điểm dừng rõ** khi dữ liệu sai, mất audit, thiếu quan sát hoặc không đủ thẩm quyền?
6. Cách rollback có được kiểm chứng; có trường hợp **không thể hoàn tác** chưa được ghi?
7. Có thể chứng minh biện pháp đã giảm tác động người dùng, dữ liệu đúng, backlog được xử lý?
8. Người tham gia có ghi đầy đủ quyết định, change ID và việc tồn không?

Nếu một dòng không thể thực hiện, **đánh dấu FAIL hoặc PARTIALLY VERIFIED** và ghi owner sửa. Không hợp thức hóa bằng việc tác giả đứng cạnh hướng dẫn bằng lời.

### 19.3. Phiếu đánh giá mẫu thông báo và checklist

- Mẫu giúp Communications gửi một bản cập nhật **khi chưa biết root cause** không?
- Người thực hiện có điền được **phạm vi, thời điểm, next update** mà không bịa ETA?
- Mẫu có vô tình phơi lộ internal ID, số cá nhân, dữ liệu giao dịch hoặc token không?
- Có quy định rõ **người duyệt và kênh công bố**?
- Checklist có đúng người chịu trách nhiệm và điểm kích hoạt; mục không áp dụng có cách ghi N/A?
- Người dùng có hiểu **mitigated khác recovered/closed**?
- Có thể ghi bằng chứng DONE/BLOCKED và chuyển việc tồn có owner không?

## 20. Một kịch bản tích hợp: 09:05 đến hậu kiểm

### 20.1. Dữ kiện ban đầu

Hệ thống giả định bán sản phẩm trực tuyến có Checkout API, Payment Adapter, Order Database và Notification Worker. Lúc **09:05**, tỷ lệ hoàn tất trả trước ở region A giảm từ 98% xuống 79% trong cửa sổ đo; phản ánh khách hàng cho thấy một số người đã thấy giao dịch được chấp thuận nhưng chưa nhận mã đơn. Lúc 09:04 có thay đổi cấu hình routing, tuy nhiên **chưa chứng minh thay đổi là nguyên nhân**. Tỷ lệ hoàn tất trả sau vẫn tương đối bình thường.

**Mục tiêu ứng phó:** Giảm lỗi trả trước mà không gây thu tiền trùng, giữ trạng thái đơn hàng đúng và thông báo trung thực cho khách hàng.

### 20.2. Tài sản nào dùng ở từng bước?

| Mốc giả định | Hành động | Tài sản ứng phó | Bằng chứng và đầu ra |
| --- | --- | --- | --- |
| **09:06** | On-call xác minh ảnh hưởng và quyết định tuyên bố incident | Triage checklist + runbook checkout symptom | SLI theo phương thức và region, incident ID |
| **09:08** | IC huy động Payments/Data Platform, mở kênh | IC checklist + playbook điều phối | Vai trò và workstreams có owner |
| **09:10** | Communications gửi bản tin ban đầu | Mẫu nội bộ và thông báo khách hàng | Phạm vi đã biết, điều chưa rõ, lịch cập nhật |
| **09:12** | Payments phân biệt timeout PSP với lỗi commit | Nhánh diagnose của runbook | Trace, DB evidence, giả thuyết có trạng thái |
| **09:15** | Đề xuất rollback routing | Mitigation checklist + SOP phê duyệt | Quyền, version, data integrity, stop conditions |
| **09:18** | Biện pháp được phép có hiệu lực trong phạm vi giới hạn | Runbook thao tác, change record | Change ID, actor, p95/error/journey sau thao tác |
| **09:25** | Giao dịch mới tốt lên, còn pending transactions | Mẫu mitigated + recovery checklist | Cập nhật trung thực: tác động giảm, chưa xong đối soát |
| **09:40** | Đối soát giao dịch và queue, xác nhận hành trình | Recovery checklist và owner dữ liệu | Bằng chứng khôi phục đúng phân đoạn |
| **Sau sự cố** | Tổng hợp timeline và cải tiến | Closure checklist, postmortem template | Action items có owner, hạn và phép thử lại |

Các con số và mốc là **ví dụ đào tạo**, không quy định SLO, severity hoặc ETA. Quyền phê duyệt phải dựa trên chính sách tổ chức và tính an toàn của thao tác cụ thể.

### 20.3. Ba đoạn thông tin nhất quán

**Cập nhật cho IC (09:12):**

> “Paid-checkout success ở region A giảm từ khoảng 98% xuống 79% theo dashboard hành trình. Đang xác minh giao dịch PSP đã chấp thuận nhưng Order Database chưa có bản ghi tương ứng. Thay đổi routing lúc 09:04 đang được kiểm tra, chưa xác nhận là nguyên nhân. Payments chịu trách nhiệm tra PSP, Data Platform tra commit. Báo lại 09:20.”

**Cập nhật cho khách hàng (09:12):**

> “Một phần khách hàng thanh toán trả trước có thể gặp khó khăn khi hoàn tất đơn hàng. Nhóm kỹ thuật đang xử lý và kiểm tra các giao dịch có kết quả chưa rõ. Nếu đã thanh toán nhưng chưa thấy mã đơn, vui lòng kiểm tra trạng thái qua kênh hỗ trợ trước khi thử lại. Chúng tôi sẽ cập nhật tiếp vào thời điểm đã công bố.”

**Cập nhật sau giảm thiểu (09:25):**

> “Tỷ lệ hoàn tất giao dịch mới đã cải thiện ở khu vực bị ảnh hưởng. Chúng tôi tiếp tục theo dõi và đối soát những giao dịch phát sinh trước đó có trạng thái chưa rõ. Chưa có kết luận cuối cùng về toàn bộ hậu quả; cập nhật tiếp theo sau mốc kiểm tra đã hẹn.”

Ba thông điệp khác nhau về chi tiết nhưng **không mâu thuẫn**: đều phân biệt điều đã đo, điều chưa rõ và hậu quả cần xử lý. Tránh hứa “không mất đơn/không thu trùng” khi kiểm tra chưa hoàn tất.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| **Runbook chỉ ghi “kiểm tra log”** | Không biết log nào, phạm vi hay tín hiệu xác nhận | Chỉ rõ nguồn, bộ lọc, kết quả kỳ vọng và nhánh kế |
| **Runbook chỉ dựa vào nguyên nhân đã đoán** | Người trực đi sai đường lúc chưa biết root cause | Lập index theo symptom/journey, có nhánh kiểm chứng |
| **Không có tiền điều kiện/điểm dừng** | Thao tác khi thiếu quyền, thiếu dữ liệu hoặc quan sát | Ghi guardrails, stop, escalation và phương án thay |
| **Copy lệnh từ blog vào production** | Sai phiên bản, môi trường hoặc tạo tác động phá hủy | Review script theo repo, dry-run/sandbox, quyền và change ID |
| **“Rollback” được coi là luôn an toàn** | Migration/replication có thể làm dữ liệu không tương thích | Kiểm tra trạng thái dữ liệu và điều kiện hoàn tác thực |
| **Mẫu thông báo quy lỗi cho vendor** | Một giả thuyết trở thành tuyên bố công khai sai | Viết theo bằng chứng và độ chắc chắn |
| **Mẫu nào cũng có ô ETA bắt buộc** | Buộc người trực dự đoán khi chưa đủ dữ kiện | Cho phép “chưa có ETA đáng tin”; hẹn next update |
| **Gửi bản cập nhật chưa duyệt** | Lộ dữ liệu hoặc vi phạm quy trình | Phân tách thu thập, soạn, duyệt và phát hành |
| **Checklist quá dài, không có trigger** | Người trực bỏ qua khi khẩn | Checklist ngắn theo giai đoạn/vai trò; chi tiết ở runbook |
| **Đánh dấu DONE mà không có evidence** | Tạo cảm giác recovered giả | Ghi nguồn chứng cứ, N/A và BLOCKED có lý do |
| **Chỉ xem API khỏe để đóng incident** | Bỏ sót giao dịch pending, DLQ, dữ liệu sai | Recovery dựa trên hành trình và tính đúng đắn |
| **Runbook chứa số cá nhân/secret** | Dễ lỗi thời và rò rỉ | Link tới nguồn on-call và hệ thống IAM có kiểm soát |
| **Không thử với người trực mới** | Tác giả hiểu ngầm nhưng ca thật không dùng được | Tabletop với người không tham gia viết |
| **Tài liệu chỉ ở wiki sau SSO lỗi** | Không mở được khi cần nhất | Bản dự phòng có phiên bản, quyền và diễn tập |
| **Không cập nhật sau incident** | Điểm thiếu lặp lại trong sự cố sau | Action item có owner/hạn và phép kiểm tra lại |

## 22. Bài tập áp dụng

**Bối cảnh:** Nền tảng đặt lịch khám có Appointment API, Identity, Slot Database, Payment Adapter, Event Bus và Notification Worker. Một lịch đã thanh toán được coi là hoàn tất khi **giữ được khung giờ, ghi dữ liệu đặt lịch đúng và có xác nhận thanh toán hợp lệ**. Tin nhắn SMS gửi bất đồng bộ sau khi đặt lịch được xác nhận. Vào cuối tuần, người dùng phản ánh “đã thanh toán nhưng không có mã lịch”; đồng thời Notification Worker có backlog và Identity xảy ra lỗi với một nhóm người dùng.

**Yêu cầu thực hành:**

1. Tạo **chỉ mục ba runbook** theo symptom: đăng nhập lỗi, thanh toán có trạng thái chưa rõ, thông báo trễ. Với mỗi runbook ghi owner, trigger, nguồn chứng cứ và điều kiện chuyển nhánh.
2. Viết **một runbook** cho tình huống thanh toán đã xác nhận nhưng lịch chưa tạo, gồm metadata, triage, ít nhất ba giả thuyết, tiền điều kiện, stop conditions, quyền phê duyệt, biện pháp giảm thiểu, rollback/đánh giá không thể hoàn tác và tiêu chí verification.
3. Giải thích vì sao **Notification Worker backlog** có thể không là nguyên nhân trực tiếp khiến API đặt lịch thất bại, nhưng vẫn cần ghi như hậu quả có ảnh hưởng khách hàng.
4. Viết **mẫu tuyên bố nội bộ** có severity tạm thời, IC, owner, impact, điều chưa rõ, mục tiêu và mốc cập nhật.
5. Viết **mẫu thông báo khách hàng** khi chưa biết root cause; nêu cách tránh tạo giao dịch trùng mà không khẳng định lỗi do PSP.
6. Viết **mẫu thông báo sau giảm thiểu** khi lịch mới đã tạo được nhưng còn các giao dịch cũ pending.
7. Tạo **checklist trước thao tác** chuyển payment provider hoặc rollback Appointment API, có điều kiện an toàn dữ liệu và thẩm quyền.
8. Tạo **checklist recovery** bao gồm đặt lịch trả trước/trả tại cơ sở, tính đúng đắn slot/payment, webhook, queue backlog và cohort từng vùng.
9. Mô phỏng tình huống wiki/runbook chính không truy cập được vì SSO lỗi: người trực lấy bản dự phòng ở đâu, bằng cách nào biết phiên bản, và ai được dùng quyền khẩn?
10. Lên buổi tabletop với người trực mới, IC, Technical Lead, Communications và Scribe; nêu bốn inject, kết quả PASS/FAIL và ba action item có owner/hạn/chứng cứ hoàn thành.

**Gợi ý tự đối chiếu:**

- Runbook cần dẫn từ **dấu hiệu** tới **giả thuyết được kiểm chứng**, không khóa sẵn ở “PSP lỗi”.
- Khi tình trạng giao dịch chưa rõ, **không retry thanh toán mù quáng** hoặc sửa bản ghi production không có kiểm soát.
- Tin nhắn SMS gửi trễ có thể là vấn đề riêng nếu kết quả đặt lịch không phụ thuộc vào SMS, nhưng khách hàng vẫn có thể bị ảnh hưởng.
- Không ghi “đã recovered” chỉ vì API trả 200; cần kiểm chứng slot, tiền, mã lịch, dữ liệu và backlog.
- Một mẫu thông báo tốt có thể sử dụng **khi chưa biết nguyên nhân và ETA**, với lịch cập nhật rõ.
- Các bước checklist quan trọng cần **owner, bằng chứng, trạng thái DONE/BLOCKED/N/A**, không đánh dấu theo cảm giác.

## 23. Checklist nghiệm thu bộ tài sản ứng phó

- [ ] Có **index runbook theo triệu chứng/hành trình**, không chỉ theo root cause.
- [ ] Mỗi runbook có **service_id, phạm vi, owner, phiên bản, lần kiểm chứng và nguồn liên kết**.
- [ ] Trình tự **triage → diagnose → decide → mitigate → verify/rollback → escalate/handoff** có điều kiện rõ.
- [ ] Bước thay đổi production ghi **mục tiêu, tiền điều kiện, thẩm quyền, stop conditions, cách kiểm tra và rủi ro dữ liệu**.
- [ ] Không có password/token/khóa bí mật hoặc số liên hệ cá nhân thiếu kiểm soát trong tài liệu.
- [ ] Runbook liên kết dashboard, trace, service catalog, dependency map, IAM/SOP và tuyến on-call hiện tại.
- [ ] Có mẫu **initial, periodic update, mitigated/monitoring, recovered/resolved và vendor escalation**.
- [ ] Mẫu thông báo phân biệt **facts/hypotheses/unknowns**, phạm vi ảnh hưởng, hướng dẫn an toàn và next update.
- [ ] Quyền **soạn/duyệt/công bố** được phân định; có luồng đặc biệt khi bảo mật, dữ liệu hoặc pháp lý liên quan.
- [ ] Có checklist **triage/declaration, IC activation, mitigation, communications, recovery, handoff, closure** theo vai trò.
- [ ] Checklist có trigger rõ, nội dung hành động ngắn, cách đánh dấu **DONE/BLOCKED/N/A** và chứng cứ.
- [ ] Recovery checklist kiểm tra **SLI đầu-cuối, dữ liệu, các phân đoạn ảnh hưởng và backlog**, không chỉ sức khỏe thành phần.
- [ ] Khi SSO/wiki/công cụ ghi nhật ký gặp sự cố, đội vẫn có đường truy cập tài sản **được phê duyệt, có phiên bản và bảo vệ dữ liệu**.
- [ ] Đã review và thử bằng **người trực không phải tác giả**, trên môi trường/phạm vi được chấp thuận.
- [ ] Những nhánh không thử được ghi **PARTIAL/NOT TESTED**, không tự đánh dấu verified.
- [ ] Có owner cập nhật sau thay đổi kiến trúc, quyền, vendor, alert và sau sự cố.
- [ ] Bộ tài sản hỗ trợ **timeline, quyết định, giao việc tồn, postmortem không đổ lỗi** và hành động kiểm thử lại.

**Ghi nhớ:** Runbook giúp biết **nên kiểm tra và thao tác an toàn thế nào**; mẫu thông báo giúp biết **nói gì, với ai, bằng mức chắc chắn nào**; checklist bảo đảm **không bỏ qua điểm quyết định và bằng chứng quan trọng**. Một bộ tài sản thật sự sẵn sàng phải **tìm được, làm theo được, dùng được khi công cụ chính suy giảm, xác minh được kết quả và được cập nhật sau thay đổi/incident**. Nó giúp Incident Command điều phối hiệu quả mà không buộc mọi người phải dựa vào trí nhớ trong tình huống áp lực.
