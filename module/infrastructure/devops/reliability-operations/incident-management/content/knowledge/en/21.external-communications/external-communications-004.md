# Công bố thông tin trên status page và kênh hỗ trợ được chọn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **status page** trong Incident Management; phân biệt trang công khai, trang riêng cho khách hàng, trang trạng thái nội bộ và kênh hỗ trợ.
2. Thiết kế cấu trúc status page theo **dịch vụ, thành phần, hành trình người dùng và khu vực**, tránh một trạng thái tổng quát che khuất tác động ở một phân đoạn.
3. Chọn **kênh công bố và hỗ trợ** phù hợp với mục tiêu, nhóm người nhận, khả năng tiếp cận và rủi ro; hiểu status page bổ sung cho email, in-app, help center, hotline, partner portal và social channels như thế nào.
4. Chuẩn hóa trạng thái, nội dung incident update, timestamp, thời điểm cập nhật tiếp, lịch sử, component và điều kiện chuyển trạng thái.
5. Tổ chức quy trình từ SITREP/impact evidence đến soạn, kiểm chứng, phê duyệt, phát hành, kiểm tra hiển thị và đồng bộ với Customer Support.
6. Thiết kế liên kết giữa status page, incident tooling, monitoring và support workflow nhưng vẫn giữ **quyền xuất bản, phân quyền, audit và kiểm soát dữ liệu**.
7. Xử lý status page/kênh hỗ trợ bị gián đoạn, nội dung sai hoặc stale, thông tin mâu thuẫn, sự cố đa vùng và phục hồi từng phần.
8. Đánh giá chất lượng công bố bằng độ chính xác, tính kịp thời, mức dễ hiểu, khả năng tiếp cận, tính sẵn sàng của kênh và hiệu quả hỗ trợ người dùng.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực chung của module bao gồm phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **cách đưa thông tin đã được phê duyệt lên status page và các kênh hỗ trợ được chọn**, để người dùng biết tình trạng dịch vụ và tìm được trợ giúp phù hợp.

> **Nguyên tắc:** Status page là một kênh công bố có kiểm soát, không phải bằng chứng tự thân rằng dịch vụ đang khỏe. Kênh hỗ trợ giúp giải quyết tình huống cụ thể của người dùng, không thay thế nguồn trạng thái chung. Mọi kênh phải phản ánh cùng một tập sự thật có thời điểm, đúng phạm vi, đúng quyền và có người chịu trách nhiệm.

Các tên dịch vụ, trạng thái, mốc thời gian, số liệu, ID và mẫu trong bài là **ví dụ giả định phục vụ đào tạo**. Chính sách severity, quyền xuất bản, SLA, nghĩa vụ hợp đồng/pháp lý, thời hạn thông báo và tiêu chí recovery thực tế phải theo quy trình của tổ chức; không lấy ví dụ làm chuẩn mặc định.

---

## 1. Vì sao cần status page và nhiều kênh hỗ trợ?

Khi một dịch vụ gặp sự cố, người dùng thường tìm câu trả lời ở nhiều nơi: trang trạng thái, ứng dụng, trung tâm trợ giúp, email, hotline hoặc tài khoản mạng xã hội chính thức. Nếu mỗi nơi đưa ra một trạng thái khác nhau, người dùng không biết nên tin nguồn nào. Nếu chỉ có một status page nhưng họ không thể đăng nhập hoặc không biết trang đó tồn tại, thông tin có thể không đến được người cần.

### 1.1. Status page giải quyết bài toán nào?

Một status page được thiết kế tốt giúp:

- Cung cấp **một địa chỉ ổn định** để xem trạng thái dịch vụ và lịch sử cập nhật.
- Cho người dùng biết **thành phần hoặc hành trình nào bị ảnh hưởng**, trong vùng nào và từ thời điểm nào.
- Phân biệt sự cố đang điều tra, đang giảm ảnh hưởng, đang xác minh và đã phục hồi.
- Công bố các thay đổi có ý nghĩa mà không yêu cầu người dùng theo dõi chat hoặc gọi CS.
- Giảm câu hỏi lặp lại cho đội hỗ trợ khi nhiều người gặp cùng một vấn đề.
- Tạo lịch sử thông tin có timestamp để người dùng, khách hàng doanh nghiệp và đối tác tham chiếu.

Status page **không** tự trả lời được trạng thái của từng giao dịch, tài khoản hay đơn hàng. Nếu người dùng cần kiểm tra một transaction cụ thể, phải dùng kênh hỗ trợ có xác thực và quyền truy cập phù hợp.

### 1.2. Vì sao một kênh là chưa đủ?

| Kênh | Vai trò chính | Giới hạn |
| --- | --- | --- |
| **Public status page** | Thông tin tổng quan cho người dùng/công chúng | Người dùng phải biết địa chỉ; không phù hợp xử lý dữ liệu riêng từng khách hàng. |
| **Customer-specific status page** | Trạng thái theo tenant, sản phẩm hoặc hợp đồng | Cần xác thực, mapping đúng tenant và phân quyền. |
| **In-app banner** | Đưa thông tin ngay trong hành trình đang bị ảnh hưởng | Ứng dụng/login có thể chính là phần bị lỗi. |
| **Help center / support article** | Hướng dẫn thao tác và câu hỏi thường gặp | Nội dung có thể stale nếu không gắn owner và lịch cập nhật. |
| **Email / notification** | Chủ động thông báo tới contact hoặc subscriber phù hợp | Delivery có thể chậm, bounce hoặc gửi sai đối tượng. |
| **Hotline / live support** | Giải quyết trường hợp cá biệt, hỗ trợ người cần trợ giúp | Năng lực có giới hạn, dễ quá tải khi không có thông tin chuẩn. |
| **Partner portal / developer channel** | Hướng dẫn kỹ thuật và phối hợp với đối tác | Cần phân biệt trạng thái API với trải nghiệm người dùng cuối. |
| **Social / public announcements** | Đưa người dùng tới nguồn chính thức khi có sự chú ý rộng | Không phù hợp chia sẻ dữ liệu cá nhân hoặc hỗ trợ transaction riêng. |

Status page là **nguồn tham chiếu công khai hoặc theo quyền**; các kênh khác giúp thông tin đến đúng người và cung cấp hành động tiếp theo.

### 1.3. Không đồng nhất “status page xanh” với “incident đã kết thúc”

Status page có thể chỉ hiển thị một số component. Trang tổng thể màu xanh không chứng minh tất cả hành trình, tenant hoặc dữ liệu đã phục hồi. Ngược lại, một component màu vàng không nhất thiết có nghĩa mọi người dùng đều bị ảnh hưởng.

Phải xem **scope, component, region, user journey, thời điểm và bằng chứng** trước khi diễn giải trạng thái.

## 2. Phân biệt các loại status page

Trước khi thiết kế nội dung, xác định status page phục vụ ai và chứa dữ liệu nào.

### 2.1. Bốn loại phổ biến

| Loại | Người đọc | Nội dung phù hợp | Kiểm soát |
| --- | --- | --- | --- |
| **Public status page** | Người dùng, khách hàng tiềm năng, công chúng | Trạng thái dịch vụ tổng quan, incident công khai, maintenance, lịch sử | Công bố được phê duyệt; tránh tenant/PII/secrets. |
| **Private/customer status page** | Khách hàng doanh nghiệp/tenant đã xác thực | Thành phần và vùng theo hợp đồng, lịch sử riêng, thông báo theo tenant | Authentication, tenant isolation, contact/permission mapping. |
| **Internal operational status** | IC, SRE, CS, Product, Support, lãnh đạo theo quyền | Severity, giả thuyết, workstream, owner, job, rủi ro, decision, restricted links | RBAC, audit, phân loại dữ liệu và need-to-know. |
| **Partner/developer status** | API consumers, integrators, vendors/partners | Endpoint, API version, webhook, maintenance, retry guidance đã duyệt | Phân quyền partner, technical review, contract scope. |

Một tổ chức có thể dùng một nền tảng cho nhiều loại trang nhưng **không nên để quyền truy cập và nội dung tự động lẫn nhau**. Thông tin nội bộ như tên operator, nghi vấn nguyên nhân, lệnh NO-GO hoặc dữ liệu khách hàng không mặc nhiên được đưa lên public page.

### 2.2. Chọn public hay private?

Cân nhắc:

- Người dùng có cần biết tình trạng chung để tự quyết định hay không?
- Tác động có đủ rộng để một trang công khai là hữu ích?
- Có nội dung hoặc phạm vi chỉ được chia sẻ theo hợp đồng/tenant?
- Khách hàng cần nhìn thấy thành phần riêng của họ hay chỉ trạng thái toàn dịch vụ?
- Có thể xác thực người đọc mà không phụ thuộc chính chức năng đang hỏng?
- Status page có khả năng phục vụ khi hệ thống chính gặp sự cố không?

Nếu không rõ, dùng chính sách công bố và người có thẩm quyền để chốt. Không tự đưa dữ liệu riêng lên public vì “nhiều người cần biết”.

### 2.3. Trang trạng thái nội bộ và bên ngoài phải có ranh giới

Internal incident record có thể ghi severity, giả thuyết root cause, job ID, revision, change approval, operator, rủi ro dữ liệu, Security/Privacy, owner, task, blocker, decision và link hạn chế quyền.

Public status page thường chỉ cần dịch vụ/hành trình bị ảnh hưởng, vùng/phạm vi có thể công bố, tình trạng đã xác minh, tiến độ thực tế, hướng dẫn người dùng đã duyệt, thời điểm cập nhật tiếp và lịch sử.

Không copy nguyên SITREP nội bộ lên status page.

## 3. Thiết kế cấu trúc status page theo dịch vụ và hành trình

Một trang chỉ có dòng “All systems operational” không giúp người dùng biết họ có thể gặp lỗi ở đâu. Một trang liệt kê hàng trăm service name nội bộ lại quá khó hiểu.

### 3.1. Component nên phản ánh điều người dùng nhận diện

Có thể tổ chức theo sản phẩm (Merchant Portal, Checkout, Identity, Reporting), hành trình (đăng nhập, đặt hàng, thanh toán, nhận thông báo, xuất báo cáo), kênh (Web, Mobile, Public API, Webhook), khu vực (APAC, EU, Americas) hoặc phụ thuộc quan trọng nếu việc công bố giúp người dùng hiểu tác động.

Tên component nên dễ hiểu, nhất quán với giao diện và tài liệu sản phẩm. Có thể liên kết tên thân thiện với service nội bộ trong công cụ điều phối, nhưng không cần phơi bày topology.

### 3.2. Ví dụ component map

| Component hiển thị | Hành trình người dùng | Thành phần kỹ thuật liên quan (nội bộ) |
| --- | --- | --- |
| **Đăng nhập và truy cập tài khoản** | Login, refresh session | Identity API, token service, auth gateway |
| **Đặt hàng và thanh toán** | Checkout, xác nhận giao dịch | Checkout API, Payments, transaction store |
| **Cập nhật trạng thái đơn** | Xem order status, webhook/callback | Event queue, notification worker, partner integration |
| **Báo cáo và xuất dữ liệu** | Dashboard, export job | Reporting API, warehouse, export worker |
| **Public API** | Tích hợp API | API gateway, service endpoints, rate limiting |

Không hiển thị component “Database Primary 03” cho người dùng phổ thông nếu họ không có lý do hiểu tên đó. Component map phải **đủ chi tiết để xác định ảnh hưởng nhưng không quá chi tiết để làm lộ kiến trúc**.

### 3.3. Component status không phải severity

Một status page có thể dùng Operational, Degraded Performance, Partial Outage, Major Outage hoặc Maintenance. Incident management có thể dùng severity theo policy riêng như SEV-1/SEV-2.

- **Severity** giúp tổ chức ứng phó và phân bổ nguồn lực.
- **Component status** giúp người đọc hiểu mức khả dụng của dịch vụ.

Không tự động map SEV-2 thành Partial Outage nếu impact thực tế khác. Quy tắc map phải do tổ chức định nghĩa và có người chịu trách nhiệm.

### 3.4. Tránh trạng thái tổng thể che mất một phân đoạn

Ví dụ: Web Checkout APAC hoạt động, nhưng Mobile v5.x ở APAC vẫn lỗi. Nếu status page chỉ có một component Checkout và đặt Operational, người dùng mobile có thể bị đánh lừa. Có thể dùng subcomponent/kênh nếu nền tảng hỗ trợ, nêu rõ phạm vi mobile/version trong incident update, cập nhật component tổng thể theo chính sách và giữ lịch sử riêng.

Không tạo component quá nhỏ tới mức người dùng không hiểu hoặc khó duy trì; chọn mức phân rã có ý nghĩa vận hành và truyền thông.

## 4. Chuẩn hóa trạng thái và vòng đời incident trên status page

Nền tảng status page có thể dùng nhãn khác nhau. Tổ chức cần một từ điển thống nhất giữa incident record, Comms, CS và public page.

### 4.1. Trạng thái incident thường dùng

| Trạng thái | Ý nghĩa điều phối | Cách diễn đạt bên ngoài |
| --- | --- | --- |
| **Investigating** | Đang xác minh tác động/giả thuyết | “Chúng tôi đang điều tra tình trạng…” |
| **Identified** | Đã xác định một nguyên nhân hoặc yếu tố liên quan ở mức đủ công bố | “Chúng tôi đã xác định vấn đề liên quan tới…” nếu được duyệt. |
| **Monitoring** | Đã thực hiện biện pháp, theo dõi hiệu quả/ổn định | “Chúng tôi đã triển khai biện pháp và đang theo dõi…” |
| **Resolved** | Điều kiện kết thúc theo policy đã được người có quyền xác nhận | “Dịch vụ đã phục hồi trong phạm vi…” |
| **Post-incident follow-up** | Incident đã kết thúc ứng phó nhưng còn nội dung theo dõi/hậu kiểm phù hợp | “Chúng tôi tiếp tục xử lý các công việc còn lại…” nếu cần công bố. |

Một số nền tảng có trạng thái “Update”, “Scheduled Maintenance” hoặc “Under Review”. Điều quan trọng là **ý nghĩa thực tế và điều kiện chuyển trạng thái**, không chỉ nhãn.

### 4.2. Status page incident và component status

Incident có thể ở Monitoring trong khi component đã Degraded Performance; hoặc incident đã Resolved nhưng một component khác có maintenance. Cần định nghĩa cách thể hiện để tránh người đọc suy ra toàn hệ thống đã khỏe.

Ví dụ:

```text
Incident: Checkout tại APAC
Incident state: Monitoring
Component: Checkout — Degraded Performance
Scope: Một số yêu cầu từ Mobile v5.x vẫn được xác minh.
Last update: 2026-04-16T03:00:00Z
```

Đây là trạng thái minh họa. Status page có thể không hỗ trợ trường scope/component chi tiết như vậy; nếu thiếu, dùng nội dung update để giải thích.

### 4.3. Không dùng màu thay cho trạng thái chữ

Nếu nền tảng dùng màu, vẫn phải có nhãn và mô tả bằng văn bản. Người dùng đọc bằng screen reader hoặc không phân biệt màu phải hiểu component nào bị ảnh hưởng, mức suy giảm, trạng thái hiện tại, lần cập nhật gần nhất và link chi tiết/hỗ trợ. Màu xanh/đỏ không thể thay cho nội dung.

## 5. Status page update cần những trường gì?

Một incident update nên trả lời câu hỏi của người đọc, không phải ghi lại toàn bộ nội dung của bridge.

### 5.1. Các trường tối thiểu

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| **Incident title** | Nhận diện vấn đề theo hành trình | “Gián đoạn một phần yêu cầu Checkout tại APAC” |
| **Status** | Giai đoạn ứng phó công bố | Investigating / Identified / Monitoring / Resolved |
| **Affected components** | Thành phần người dùng có thể gặp | Checkout, Mobile Checkout |
| **Impact summary** | Triệu chứng và phạm vi đã xác minh | “Một số yêu cầu hoàn tất thanh toán không thành công.” |
| **Started/first observed** | Thời điểm đầu tiên có bằng chứng | Mốc có UTC/timezone, nếu đủ tin cậy. |
| **Update body** | Điều đã biết, hành động và phần chưa rõ | “Đang xác minh trạng thái giao dịch…” |
| **As of / published at** | Phân biệt dữ kiện và thời điểm đăng | As of 02:55Z; published 03:00Z. |
| **Next update** | Cam kết lần thông tin tiếp theo | 03:20Z (10:20 ICT). |
| **History** | Các update theo thời gian | v1, v2, v3… |
| **Support path** | Kênh trợ giúp cá biệt | Link help center/contact support đã duyệt. |

Không phải status page nào cũng có trường riêng cho mọi mục. Có thể đặt thông tin trong body hoặc metadata nội bộ, miễn là người biên tập và người đọc không nhầm.

### 5.2. Phân biệt các timestamp

- `occurred_at`: sự kiện xảy ra, nếu biết.
- `first_observed_at`: lần đầu hệ thống/đội quan sát được.
- `as_of`: dữ kiện trong update phản ánh tới thời điểm nào.
- `published_at`: nội dung thực sự được đăng.
- `next_update_at`: mốc thông tin tiếp theo, không phải ETA phục hồi.

Dùng UTC làm mốc chuẩn, hiển thị giờ địa phương khi cần. Ví dụ `2026-04-16T03:00:00Z` là `10:00 ICT` ngày 16/04/2026 tại Việt Nam. Với nhiều vùng, ghi rõ ngày và múi giờ; tránh “cập nhật lúc 10 giờ” không có ngữ cảnh.

### 5.3. Không hứa ETA bằng cách ghi next update

Câu “chúng tôi sẽ cập nhật tiếp lúc 10:30 ICT” là cam kết thông tin. Câu “dịch vụ sẽ khôi phục lúc 10:30 ICT” là cam kết về kết quả kỹ thuật. Hai câu có ý nghĩa khác nhau.

Nếu chưa có ETA đáng tin, hãy giữ next update và nói rõ chưa có thời điểm phục hồi được xác nhận. Không đổi mốc Comms thành ETA chỉ để câu văn nghe chắc chắn.

## 6. Chọn status page và kênh hỗ trợ theo nhu cầu người dùng

Không có kênh nào phù hợp mọi tình huống. Chọn kênh theo **hành trình, người đọc, độ khẩn, khả năng truy cập, mức riêng tư và mục tiêu**.

### 6.1. Ma trận lựa chọn kênh

| Kênh | Khi phù hợp | Khi cần kênh bổ sung |
| --- | --- | --- |
| **Public status page** | Nhiều người cần cùng một trạng thái chung, có thể truy cập độc lập | Người dùng cần hướng dẫn cá biệt, contact trực tiếp hoặc status page không truy cập được. |
| **Private status page** | Khách hàng cần trạng thái theo tenant/hợp đồng | Contact cần được báo chủ động hoặc trang private phụ thuộc SSO đang lỗi. |
| **In-app notice** | Người dùng đang ở ứng dụng và có thể thấy banner | Login/app không hoạt động, push/in-app delivery không đảm bảo. |
| **Help center** | Có hướng dẫn cụ thể, câu hỏi lặp lại, workaround đã được duyệt | Người dùng cần người xử lý trường hợp cá biệt hoặc nội dung thay đổi quá nhanh. |
| **Support ticket/chat** | Cần kiểm tra đơn/tài khoản/transaction đã xác thực | Ticket backlog quá tải; cần status chung để giảm câu hỏi trùng. |
| **Email/SMS/push** | Chủ động thông báo cho subscriber/contact đã chọn | Cần status page làm nguồn cập nhật liên tục và delivery fallback. |
| **Partner/developer portal** | API/SDK/webhook/maintenance cần thông tin kỹ thuật | Cần bridge hoặc escalation cho sự cố ảnh hưởng vận hành trực tiếp. |
| **Phone/hotline** | Người dùng cần hỗ trợ trực tiếp, có nhu cầu tiếp cận hoặc rủi ro nghiệp vụ cao | Cần script/macro chuẩn và cơ chế tăng năng lực khi volume tăng. |
| **Social channels** | Người dùng tìm tin công khai, cần dẫn về nguồn chính thức | Không dùng xử lý thông tin cá nhân, transaction hoặc case riêng. |

### 6.2. Cây quyết định đơn giản

```mermaid
flowchart TD
    A["Có incident update đã được duyệt"] --> B{"Nhiều người cần cùng một trạng thái chung?"}
    B -- "Có" --> C["Công bố trên status page phù hợp"]
    B -- "Không" --> D["Xác định nhóm/contact cần thông báo trực tiếp"]
    C --> E{"Người dùng cần hành động hoặc hỗ trợ cá biệt?"}
    D --> E
    E -- "Có" --> F["Help center / in-app / email / support / partner portal"]
    E -- "Không" --> G["Status page + subscription nếu phù hợp"]
    F --> H["Đảm bảo CS có macro, scope và nguồn chuẩn"]
    G --> H
    H --> I{"Kênh chính có thể truy cập và hoạt động?"}
    I -- "Không" --> J["Kích hoạt kênh dự phòng đã phê duyệt"]
    I -- "Có" --> K["Phát, kiểm tra delivery và hiển thị"]
    J --> L["Ghi fallback, đồng bộ và thông báo khi kênh chính phục hồi"]
    K --> M["Theo dõi phản hồi, impact và update tiếp"]
    L --> M
    M --> A
```

Đây là khung ra quyết định; policy, hợp đồng và nhu cầu người nhận có thể yêu cầu kênh cụ thể.

### 6.3. Kênh không được phụ thuộc hoàn toàn vào thành phần đang lỗi

Nếu login bị lỗi, private status page bắt buộc SSO có thể không giúp được người dùng. Nếu ứng dụng mobile không khởi động, in-app banner không thể tiếp cận họ. Nếu DNS hoặc CDN gặp sự cố, status page nằm cùng hạ tầng có thể mất khả năng truy cập.

Khi thiết kế, xem xét **đường độc lập**: hosting, DNS, CDN, identity, email delivery, contact registry và quyền xuất bản. Tính độc lập cần được kiểm tra thực tế, không chỉ ghi trong sơ đồ.

## 7. Quy trình công bố từ incident record tới status page

Một status page update là một đầu ra có kiểm soát. Nó phải bắt đầu từ nguồn trạng thái chuẩn và kết thúc bằng kiểm tra nội dung thực sự hiển thị.

### 7.1. Quy trình tám bước

1. **Trigger:** IC/Comms xác định cần tạo incident, progress, mitigation, recovery hoặc correction update.
2. **Brief:** chốt incident ID, component, scope, audience, channel, `as_of`, mục tiêu và mốc tiếp.
3. **Draft:** Writer chuyển SITREP/impact evidence thành ngôn ngữ người dùng.
4. **Verify:** technical/business owner kiểm tra claims; Comms kiểm tra rõ ràng; specialist review nếu có dữ liệu/an ninh/hợp đồng.
5. **Approve:** người có thẩm quyền duyệt đúng phiên bản, component, phạm vi và kênh.
6. **Publish:** Publisher kiểm tra freshness và đăng bản được duyệt.
7. **Verify display:** mở status page ở góc nhìn người dùng, kiểm tra title, component, trạng thái, timestamp, link, mobile/accessibility.
8. **Maintain:** theo dõi phản hồi, update theo event/cadence, chuyển trạng thái, correction và resolved theo tiêu chí.

### 7.2. Phân vai tối thiểu

| Vai trò | Trách nhiệm |
| --- | --- |
| **IC** | Chốt incident state/impact theo policy, ưu tiên và người điều phối. |
| **Comms Lead** | DRI cho status page và các kênh liên quan, lịch update, version và review. |
| **Writer** | Soạn nội dung theo impact và người đọc. |
| **Technical/Business Verifier** | Xác nhận component, user journey, số liệu, mitigation, data/recovery. |
| **Approver** | Chốt nội dung và phạm vi công bố theo thẩm quyền. |
| **Publisher** | Đăng đúng version trên đúng trang/kênh. |
| **Scribe/Audit owner** | Lưu timestamp, approval, message ID, delivery và lịch sử. |
| **Support Lead** | Đồng bộ macro, hướng dẫn và escalation cho CS. |

Có thể kiêm vai nếu policy cho phép nhưng phải có một owner rõ cho từng đầu ra và reviewer/approver cần thiết.

### 7.3. Sơ đồ luồng xuất bản

```mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant C as Comms Lead
    participant V as Technical/Business Verifier
    participant A as Authorized Approver
    participant P as Publisher
    participant S as Support Lead
    IC->>C: SITREP/impact delta + next update
    C->>V: Gửi claim và scope cần xác minh
    V-->>C: PASS / REVISE / UNKNOWN, kèm nguồn
    C->>A: Gửi bản, component, audience, channel, version
    A-->>C: APPROVED / REVISE / DEFER
    C->>P: Giao publish manifest đúng version
    P->>P: Freshness check, publish, verify display
    P-->>C: URL/message ID, timestamp, publish result
    C->>S: Đồng bộ macro/support update
    S-->>C: ACK, volume/feedback/escalation
    C-->>IC: Báo kết quả và trigger update tiếp
```

Approval trong sơ đồ phải được hiểu theo quyền thực tế. Không dùng lời nhắn “looks good” từ reviewer làm approval nếu người đó không có quyền.

## 8. Viết nội dung status page theo giai đoạn

Một incident có thể có nhiều update; mỗi update phải mang lại thông tin mới hoặc giữ đúng cam kết. Không cần cố viết một đoạn dài chứa mọi điều.

### 8.1. Initial update — ghi nhận vấn đề

Mục tiêu: xác nhận tác động đang được điều tra, nêu scope đã biết và mốc tiếp theo.

```text
[INITIAL UPDATE — DRAFT]
Title: Gián đoạn một phần yêu cầu Checkout tại APAC
Status: Investigating
Chúng tôi đang điều tra tình trạng một số yêu cầu hoàn tất thanh toán
tại APAC không hoạt động như mong đợi. Nhóm đang xác định phạm vi
ảnh hưởng và kiểm tra trạng thái các giao dịch có kết quả chưa rõ.
Bản cập nhật tiếp theo: 2026-04-16T03:20:00Z (10:20 ICT).
```

Không đợi root cause nếu người dùng đã có triệu chứng cần biết. Không nói “toàn bộ APAC” nếu evidence chỉ xác định một route/client.

### 8.2. Identified — chỉ công bố nguyên nhân đã được phép

```text
[IDENTIFIED UPDATE — DRAFT]
Chúng tôi đã xác định vấn đề liên quan đến một thành phần xử lý
yêu cầu Checkout tại APAC. Nhóm đang triển khai biện pháp khắc phục
và tiếp tục kiểm tra ảnh hưởng tới trạng thái giao dịch.
Bản cập nhật tiếp theo: <mốc UTC và giờ địa phương>.
```

Không buộc phải nêu tên nhà cung cấp, hệ thống nội bộ hoặc root cause đầy đủ. Chỉ nói chi tiết khi facts và quyền công bố cho phép.

### 8.3. Monitoring — đã triển khai biện pháp và đang theo dõi

```text
[MONITORING UPDATE — DRAFT]
Chúng tôi đã triển khai biện pháp nhằm giảm gián đoạn Checkout tại APAC.
Các kiểm tra gần đây cho thấy một số chỉ số đã cải thiện; nhóm vẫn
theo dõi trải nghiệm hoàn tất thanh toán và các giao dịch chưa có kết quả rõ.
Bản cập nhật tiếp theo: <mốc đã cam kết>.
```

Nếu job chỉ mới bắt đầu hoặc chưa có evidence cải thiện, sửa câu cho đúng: “đang triển khai” hoặc “đang đánh giá biện pháp”.

### 8.4. Resolved — chỉ sau xác minh

```text
[RESOLVED UPDATE — DRAFT]
Chúng tôi đã xác minh chức năng hoàn tất thanh toán tại APAC
hoạt động trở lại trong phạm vi kiểm tra hiện tại. Những giao dịch
phát sinh trong thời gian gián đoạn tiếp tục được xử lý theo quy trình
đối soát. Nếu bạn vẫn gặp vấn đề với đơn hàng cụ thể, vui lòng liên hệ
kênh hỗ trợ chính thức để được kiểm tra.
```

Đoạn này cần được điều chỉnh theo dữ kiện thực. Nếu backlog, dữ liệu hoặc một phân đoạn vẫn chưa đạt tiêu chí, không tuyên bố resolved cho toàn bộ component.

### 8.5. Scheduled maintenance — thông báo khác incident

Maintenance có kế hoạch cần thông tin trước, trong và sau cửa sổ thay đổi; không gắn nhãn incident chỉ vì có downtime đã dự kiến. Cần nêu dịch vụ/component và phạm vi người dùng, thời điểm bắt đầu/kết thúc theo timezone, hành động cần chuẩn bị, mức suy giảm dự kiến, kênh cập nhật khi kéo dài và người owner/approver.

Nếu maintenance vượt scope hoặc gây ảnh hưởng ngoài dự kiến, xử lý theo incident process và đổi trạng thái công bố phù hợp.

### 8.6. No material change — vẫn giữ lời hứa cập nhật

```text
[NO MATERIAL CHANGE — DRAFT]
Tình trạng gián đoạn Checkout tại APAC vẫn đang được xử lý.
Nhóm tiếp tục xác minh các giao dịch có kết quả chưa rõ và đánh giá
các biện pháp an toàn. Hiện chưa có thay đổi mới được xác nhận
để công bố. Chúng tôi sẽ cập nhật tiếp vào <mốc có timezone>.
```

Không biến “chưa có dữ kiện mới” thành “không có thêm ảnh hưởng” nếu nguồn quan sát đang thiếu.

## 9. Đồng bộ status page với Customer Support

Status page và Customer Support có hai nhiệm vụ khác nhau nhưng cần cùng một nguồn sự thật:

- Status page trả lời **tình trạng chung**.
- Support trả lời **trường hợp cụ thể đã xác thực** và hướng dẫn người dùng.
- Support feedback giúp phát hiện tác động mà monitoring chưa nhìn thấy.
- Comms/Scribe bảo đảm thông tin hỗ trợ không mâu thuẫn với status page.

### 9.1. Bộ tài liệu tối thiểu cho Support

Khi có incident, Support Lead nên nhận incident ID và link status page chính thức, user journey/component/vùng bị ảnh hưởng, trạng thái và `as_of`, hướng dẫn được duyệt, điều không được hứa/khuyên, câu trả lời về ETA, cách chuyển case riêng sang kênh xác thực, trigger escalate, mốc cập nhật tiếp và owner của macro.

### 9.2. Mẫu macro cho nhân viên hỗ trợ

```text
[SUPPORT MACRO — CHECKOUT APAC]
Chúng tôi đang ghi nhận gián đoạn ảnh hưởng một số yêu cầu
hoàn tất thanh toán tại APAC. Nhóm kỹ thuật đang xử lý và kiểm tra
các giao dịch có kết quả chưa rõ.
Hiện chúng tôi chưa có thời điểm khôi phục được xác nhận.
Bạn có thể theo dõi cập nhật tại <status-page-link>.
Nếu cần kiểm tra một đơn hàng cụ thể, vui lòng dùng kênh hỗ trợ
xác thực <secure-support-path>. Không gửi thông tin thẻ/mật khẩu
trong phản hồi công khai.
Lần cập nhật tiếp theo: <mốc đã được Comms xác nhận>.
```

Macro phải gắn version/owner, ngày review và điều kiện hết hiệu lực. Không để CS tiếp tục dùng macro cũ sau khi status page đã chuyển Resolved hoặc xuất hiện hướng dẫn mới.

### 9.3. Khi khách hàng báo tình huống khác với status page

Không trả lời “status page xanh nên hệ thống của bạn bình thường”. Hãy xác minh người dùng, hành trình, vùng và thời điểm qua kênh có quyền; ghi nhận triệu chứng mà không yêu cầu secrets; so sánh với phạm vi monitoring; chuyển tới Impact/IC/Comms nếu có dấu hiệu mở rộng; cập nhật người dùng về bước kiểm tra và mốc phản hồi. Không hứa lỗi cá nhân sẽ được xử lý xong theo ETA incident chung.

Feedback CS là một nguồn quan sát bổ sung, không tự thay thế bằng chứng kỹ thuật.

### 9.4. Đồng bộ khi status page thay đổi

```text
[SUPPORT DELTA] INC-20260416-0042 | 03:20Z
Status page: Checkout APAC — Monitoring (update v4).
New: Một số chỉ số cải thiện; mobile v5.x vẫn đang được kiểm tra.
Do not say: "Đã khôi phục toàn bộ" hoặc "mọi giao dịch đều thành công".
Customer action: Dùng kênh xác thực để kiểm tra giao dịch chưa rõ;
                không hướng dẫn retry hàng loạt.
Macro: checkout-apac-v4, thay macro v3.
Next update: 03:40Z (10:40 ICT).
Owner: @support-lead (ACK); source: <approved-status-update>.
```

## 10. Kênh hỗ trợ được chọn: mỗi kênh cần một mục đích rõ

Không cần phát cùng một đoạn văn nguyên xi trên mọi kênh. Cần **một tập sự thật chung**, sau đó điều chỉnh độ dài và hành động cho phù hợp.

### 10.1. Help center / knowledge base

Dùng khi người dùng cần cách kiểm tra trạng thái dịch vụ, xác định đơn/giao dịch qua tài khoản đã xác thực, xử lý khi thông tin chưa cập nhật, biết thao tác cần tránh và tìm kênh hỗ trợ. Mỗi bài cần owner, ngày review, incident/version liên quan và điều kiện archive. Không biến workaround tạm thời thành hướng dẫn thường trực nếu không ghi rõ phạm vi/thời hạn.

### 10.2. In-app banner

Phù hợp khi người dùng đang ở trong ứng dụng và chức năng vẫn hiển thị. Cần tiêu đề dễ hiểu, mô tả tác động ngắn, link tới status/help page, ngôn ngữ phù hợp, khả năng hiển thị khi component bị lỗi và cơ chế ẩn/đổi banner khi incident kết thúc.

Với login outage, banner sau login không thể tiếp cận người chưa đăng nhập. Cần kênh ngoài ứng dụng nếu policy yêu cầu.

### 10.3. Email, push và subscription

Kênh chủ động phù hợp khi người dùng đã đăng ký hoặc contact được quản lý hợp lệ. Cần kiểm tra subscriber/service/region, ngôn ngữ và timezone, chống duplicate, bounce/delivery failure, tần suất và chính sách liên hệ, link status page chính thức và owner cập nhật khi audience/scope thay đổi.

Không dùng mailing list marketing thay cho contact sự cố nếu quyền/mục đích không phù hợp.

### 10.4. Hotline, live chat và social

Hotline/live chat cần script ngắn, đường xác thực và escalation; chuẩn bị năng lực khi volume tăng. Social channel nên dẫn người dùng về status page hoặc support chính thức; không yêu cầu họ đăng thông tin cá nhân/transaction công khai.

Không dùng social reply như nơi phê duyệt root cause, hứa bồi thường hoặc tranh luận chi tiết kỹ thuật. Người trực social cần macro và người chuyển cấp rõ.

### 10.5. Partner/developer channel

Đối tác cần thông tin interface-specific: API version, endpoint, webhook, latency, event delay, retry semantics và kênh phối hợp. Những chi tiết này phải được technical/partner owner xác minh và chỉ gửi tới đúng nhóm được phép.

Một status page public có thể nêu “API đang suy giảm”, còn partner portal mới có chi tiết kỹ thuật theo quyền. Không phơi bày tên khách hàng hoặc credential trên trang công khai.

## 11. Thiết kế status page sẵn sàng khi hệ thống chính gặp sự cố

Một status page không hữu ích nếu chính nó không thể truy cập khi sản phẩm gặp lỗi.

### 11.1. Phụ thuộc cần đánh giá

- DNS và domain.
- Hosting/origin.
- CDN và cache.
- Identity/SSO nếu trang yêu cầu đăng nhập.
- Email/push/subscription provider.
- Hệ thống quản lý incident và publish API.
- Contact registry và danh sách publisher.
- Analytics/monitoring của chính status page.

Có thể tách status page khỏi hạ tầng sản phẩm để giảm phụ thuộc chung, nhưng **không giả định điều đó tự động đúng**. Cần kiểm tra kiến trúc, nhà cung cấp, quyền DNS và khả năng vận hành độc lập.

### 11.2. Câu hỏi resilience

1. Nếu DNS của sản phẩm lỗi, người dùng có biết URL status page không?
2. Nếu SSO hỏng, private status page có cơ chế truy cập dự phòng an toàn?
3. Nếu status page provider không hoạt động, kênh backup đã được phê duyệt là gì?
4. Ai có quyền publish khi Comms Lead mất kết nối?
5. Nếu publish API timeout, làm sao biết update đã được đăng hay chưa để tránh đăng trùng?
6. Có bản ghi/đường link status page dự phòng trong help center và support macro không?
7. Kênh backup có thể tiếp cận người dùng mà không dựa vào component đang lỗi không?
8. Khi status page chính phục hồi, ai đồng bộ lại lịch sử và thông báo rằng kênh chuẩn đã hoạt động?

### 11.3. Fallback thông tin

```text
[STATUS PAGE FALLBACK — INTERNAL]
Incident: INC-20260416-0042
Primary status provider unavailable at 03:25Z; publish state uncertain.
Interim channel: <approved alternate channel>.
Interim message version: fallback-v2, approved by <authority>.
Owner: @comms-lead; publisher: @backup-operator.
Do not retry primary publish until provider state is checked.
When restored:
  1. Verify which updates were actually published.
  2. Reconcile timestamps and incident history.
  3. Publish only missing/new updates with correct as_of.
  4. Notify Support and link to canonical status page.
Audit: <incident-record> <provider-status>.
```

Không gửi hai lần cùng một update chỉ vì dashboard publish bị timeout. Tra provider message ID/audit hoặc xác minh hiển thị trước khi retry.

## 12. Kiểm soát xuất bản, phiên bản và freshness

Một bản đã duyệt có thể trở nên stale trước khi đăng. Status page cũng có thể chứa component sai hoặc lịch sử nhầm incident.

### 12.1. Send/publish gate

Ngay trước khi publish, kiểm tra incident ID/component đúng; status/scope khớp incident record/SITREP; `as_of` rõ; message version/approval đúng; public/private page và audience đúng; không có PII, secrets, tenant khác hoặc internal-only links; next update có owner/mốc/timezone; link hỗ trợ hoạt động; publisher có quyền; trạng thái publish trước đó rõ để tránh duplicate; có kế hoạch verify nội dung sau đăng.

### 12.2. Publish manifest minh họa

```yaml
incident_id: INC-20260416-0042
status_page: public
incident_slug: checkout-apac-degradation
component_ids:
  - checkout
  - mobile-checkout
message_version: 4
status: monitoring
as_of: "2026-04-16T03:20:00Z"
content_artifact: "<approved-message-v4>"
approval:
  decision: APPROVED
  approver: "<authorized-comms-approver>"
  approval_id: "<approval-record>"
  approved_at: "2026-04-16T03:18:00Z"
  scope: "Checkout APAC, public status page"
publisher:
  owner: "<status-page-operator>"
  acknowledged: true
  planned_at: "2026-04-16T03:22:00Z"
  published_at: null
  provider_update_id: null
verification:
  source_sitrep: "<sitrep-v9>"
  audience_plan: "<audience-v3>"
  no_sensitive_content: true
  freshness_checked_at: "2026-04-16T03:21:00Z"
next_update_at: "2026-04-16T03:40:00Z"
support_macro_version: checkout-apac-v4
```

Ví dụ đang ở trạng thái **chưa publish** vì `published_at: null`. Không đổi thành published khi chỉ có lịch gửi hoặc publisher đã mở màn hình.

### 12.3. Status page history phải có thể truy vết

Mỗi update nên giữ nội dung/version đã đăng, status/component, `as_of` và `published_at`, approval record, incident ID/source reference nội bộ, publisher/provider ID, correction/superseded relation và người phụ trách lần cập nhật tiếp.

Không xóa lịch sử chỉ vì một câu cũ đã lỗi thời. Nếu cần sửa thông tin sai, đăng correction theo policy và giữ audit.

### 12.4. Cập nhật mới không tự làm bản cũ “chưa từng tồn tại”

Một incident có thể chuyển từ Investigating sang Monitoring. History phải phản ánh quá trình. Người đọc cần hiểu bản trước đúng tại thời điểm nào và bản mới thay đổi điều gì. Không sửa timestamp cũ thành giờ mới hoặc thay nội dung cũ để tạo cảm giác chưa từng có sự thay đổi.

## 13. Đối chiếu status page với monitoring và incident record

Status page là kênh công bố; nguồn xác minh phải đến từ hệ thống có thẩm quyền. Tự động hóa có thể giảm thao tác nhưng không nên tự suy ra mọi thứ.

### 13.1. Nguồn nào xác minh điều gì?

| Nguồn | Xác minh được | Không tự chứng minh |
| --- | --- | --- |
| Incident record | Incident ID, state/severity, IC, lifecycle | Người dùng có trải nghiệm tốt. |
| Metrics/APM | Request errors, latency, throughput theo scope | Unique users hoặc transaction outcome. |
| Synthetic | Hành trình thử nghiệm với cấu hình/vùng cụ thể | Toàn bộ user base đã phục hồi. |
| Transaction/audit data | Trạng thái giao dịch theo định nghĩa nghiệp vụ và phạm vi | Tất cả giao dịch liên quan nếu sample chưa đủ. |
| Change/control plane | Job/revision/operation đã thực hiện | Recovery hoặc an toàn dữ liệu. |
| Customer Support signals | Triệu chứng người dùng báo, nhóm có thể thiếu telemetry | Tỷ lệ tác động toàn hệ thống. |
| Status page provider | Bản tin có đăng, provider update ID, delivery status | Người đọc đã hiểu hoặc dịch vụ đã khỏe. |
| Email/push provider | Trạng thái gửi theo hệ thống | Người nhận đã đọc hoặc đã hành động. |

### 13.2. Tự động hóa nên có human gate

Có thể tự động tạo draft khi incident được declared, đưa component/region ứng viên từ impact mapping, điền timestamp từ SITREP, nhắc lịch update và stale source, đồng bộ support macro version, cảnh báo publish artifact không khớp approval, thu thập provider update ID và delivery result.

Cần người có quyền xác nhận tác động/scope công bố, root cause/ETA/claim nhạy cảm, hướng dẫn hành động, status transition sang Resolved, audience/nghĩa vụ riêng, correction sau thông tin sai và công bố Security/Privacy/Legal.

Không để automation đổi component thành Operational chỉ vì một dashboard vượt threshold trong vài phút nếu recovery policy đòi hỏi end-to-end/data checks.

## 14. Khi có nhiều vùng, tenant hoặc thành phần phục hồi khác nhau

Sự cố phân tán hiếm khi thay đổi đồng đều. Status page cần nói rõ phân đoạn thay vì ép một trạng thái toàn cầu.

### 14.1. Ví dụ cùng incident, trạng thái theo vùng

| Phạm vi | Quan sát | Status phù hợp trong ví dụ |
| --- | --- | --- |
| Checkout Web APAC | End-to-end đạt trong cửa sổ kiểm tra | Monitoring hoặc Operational theo tiêu chí nội bộ. |
| Checkout Mobile APAC v5.x | Một số test vẫn thất bại | Degraded/Partial Outage. |
| Checkout EU | Chưa quan sát thấy cùng lỗi, nhưng coverage còn giới hạn | Không tuyên bố “không ảnh hưởng” quá mức. |
| Callback Partner P1 | Queue backlog còn | Component/API update riêng nếu người nhận cần biết. |

Nếu nền tảng không hỗ trợ component theo vùng/phiên bản, nội dung incident update phải ghi scope. Không dùng status tổng thể gây hiểu lầm.

### 14.2. Cùng incident ID nhưng nhiều update theo component

Có thể có một incident chính với nhiều affected components. Hãy giữ một incident ID, gắn đúng component, chỉ nêu component thay đổi, định nghĩa status tổng thể rõ ràng và khi một component hồi phục thì nêu phần nào còn mở.

### 14.3. Không để public page tiết lộ tenant cụ thể

Trang công khai nên dùng mô tả phạm vi tổng hợp. Chi tiết tenant, contract hoặc giao dịch riêng đi qua private status/support đã xác thực. Việc status page public có một incident ID không có nghĩa mọi dữ liệu liên quan incident được công khai.

## 15. Bản địa hóa, khả năng tiếp cận và tính nhất quán đa kênh

Người dùng có thể đọc status page bằng ngôn ngữ khác, trên thiết bị nhỏ hoặc với công nghệ hỗ trợ. Một bản cập nhật đúng kỹ thuật nhưng khó hiểu vẫn không đạt mục đích.

### 15.1. Plain language

Dùng tên chức năng như người dùng thấy trên giao diện; đưa triệu chứng và tác động lên trước; giải thích từ kỹ thuật nếu thực sự cần cho partner/developer; dùng câu ngắn, đoạn ngắn, tiêu đề có nghĩa; tránh chỉ viết “Degraded Performance” mà không mô tả điều người dùng gặp; nêu rõ điều đã xác minh và điều chưa biết; không lạm dụng viết hoa, dấu chấm than hoặc từ gây hoảng loạn.

### 15.2. Accessibility

- Có nhãn chữ cho trạng thái, không dựa vào màu.
- Status update đọc được bằng screen reader.
- Link có tên mô tả, không chỉ “click here”.
- Không đặt thông tin quan trọng chỉ trong ảnh/biểu đồ.
- Tiêu đề incident rõ, cấu trúc heading hợp lý.
- Kiểm tra hiển thị trên mobile và zoom.
- Nếu dùng thông báo tự động, đảm bảo người dùng có thể tìm lại lịch sử.
- Có kênh hỗ trợ thay thế nếu người dùng không thể truy cập trang/app chính.

### 15.3. Dịch và đồng bộ nhiều ngôn ngữ

Mỗi bản dịch gắn với message version và `as_of`; reviewer hiểu cả ngôn ngữ lẫn thuật ngữ sản phẩm; kiểm tra phủ định, mức chắc chắn, scope, thời gian và hành động; khi bản gốc thay đổi, xác định bản dịch cần cập nhật; không để trang tiếng Anh hiển thị Resolved trong khi tiếng Việt còn Monitoring chỉ vì quên publish; dùng UTC làm nguồn chuẩn và hiển thị local time rõ ngày/zone.

### 15.4. Đồng bộ nội dung giữa các kênh

Cùng một sự thật có thể được rút gọn cho banner, chi tiết hơn cho help center và chuyên môn hơn cho partner portal. Nhưng tất cả cần cùng incident reference, trạng thái và `as_of` phù hợp, scope/component, hướng dẫn an toàn, mốc cập nhật tiếp theo, link nguồn chính thức, version và owner.

Nếu một kênh không thể cập nhật cùng lúc, ghi rõ trạng thái stale và ưu tiên kênh có ảnh hưởng/hành động quan trọng.

## 16. Khi status page hoặc kênh hỗ trợ bị gián đoạn

Kênh thông báo cũng là một hệ thống cần resilience. Khi chính status page hỏng, không thể giả định người dùng sẽ tự tìm được status.

### 16.1. Tình huống cần fallback

- Status page provider lỗi hoặc publish API không phản hồi.
- DNS/CDN/domain của status page không truy cập được.
- Private status page yêu cầu SSO đang lỗi.
- Email/push provider chậm hoặc bounce diện rộng.
- Help center bị lỗi cùng ứng dụng.
- Hotline quá tải hoặc IVR phụ thuộc Auth.
- Social channel bị giới hạn hoặc mất quyền truy cập.
- Kênh dự phòng có nguy cơ chứa thông tin nhạy cảm hoặc không có audit.

### 16.2. Quy trình fallback

1. Xác minh **kênh chính thực sự không hoạt động** và trạng thái publish trước đó (để tránh gửi trùng).
2. Comms/IC kích hoạt phương án đã được duyệt, xác định audience và nội dung.
3. Dùng publisher/approver backup có quyền; ghi lý do chuyển kênh.
4. Đưa link/địa chỉ fallback vào các kênh còn truy cập được.
5. Đồng bộ Support/Account/Partner và hotline script.
6. Khi kênh chính phục hồi, đối chiếu update đã phát, timestamps và version.
7. Công bố nguồn chuẩn đã hoạt động lại, giữ lịch sử fallback và không tạo bản duplicate.

### 16.3. Mẫu fallback

```text
[STATUS PAGE FALLBACK — INTERNAL]
Incident: INC-20260416-0042
Primary status provider unavailable at 03:25Z; publish state uncertain.
Interim channel: <approved alternate channel>.
Interim message version: fallback-v2, approved by <authority>.
Owner: @comms-lead; publisher: @backup-operator.
Do not retry primary publish until provider state is checked.
When restored:
  1. Verify which updates were actually published.
  2. Reconcile timestamps and incident history.
  3. Publish only missing/new updates with correct as_of.
  4. Notify Support and link to canonical status page.
Audit: <incident-record> <provider-status>.
```

Không tự đăng qua tài khoản cá nhân hoặc kênh chưa được duyệt chỉ vì khẩn cấp. Nếu policy có emergency authority, dùng đúng người và ghi audit.

## 17. Sửa sai, xóa nhầm hoặc cập nhật stale

Status page là lịch sử công bố. Cần phân biệt:

- **Stale:** nội dung từng đúng nhưng không còn phản ánh trạng thái mới.
- **Incorrect:** claim đã phát không đúng với bằng chứng.
- **Wrong component/scope:** trạng thái gắn nhầm dịch vụ/vùng.
- **Wrong channel/audience:** tin gửi nhầm trang, tenant hoặc nhóm.
- **Duplicate:** cùng update bị đăng lặp.
- **Missing update:** một kênh không nhận được thay đổi đã công bố ở kênh chuẩn.

### 17.1. Xử lý update sai

Dừng scheduled/pending publish có liên quan nếu có quyền; ghi message/provider ID, version, kênh, component, thời điểm; đánh giá người dùng có thể đã hành động dựa trên thông tin sai; báo IC/Comms và Security/Privacy/Legal nếu có rủi ro; chuẩn bị correction có facts mới; xin approval; phát qua kênh/audience phù hợp; giữ history/audit; cập nhật support macro và cải tiến send gate.

### 17.2. Mẫu correction

```text
[CORRECTION — DRAFT]
Trong bản cập nhật lúc <published_at>, chúng tôi đã mô tả
<thông tin cần sửa>. Sau khi kiểm tra thêm, thông tin được xác nhận
tại <as_of> là <mô tả chính xác và phạm vi>.
Chúng tôi xin lỗi vì sự nhầm lẫn này. Nếu bạn đã thực hiện
<hành động có liên quan>, vui lòng dùng <kênh hỗ trợ xác thực>
để được kiểm tra theo quy trình.
Thông tin cập nhật tiếp theo: <mốc đã duyệt>.
```

Không xóa lịch sử để che bản cũ. Nếu nền tảng hỗ trợ sửa text, cần giữ audit và correction marker theo policy.

### 17.3. Đã publish nhưng provider báo timeout

Đừng bấm publish lại ngay. Kiểm tra provider update ID, public page hiển thị, audit/log và lịch sử. Nếu chưa xác định publish đã xảy ra, giao một owner xác minh. Retry thiếu kiểm soát có thể tạo duplicate.

## 18. Tình huống xuyên suốt: Checkout APAC trên status page và kênh hỗ trợ

Tình huống **mô phỏng**: Checkout API ở APAC tăng timeout. Người dùng web/mobile có thể không thấy kết quả thanh toán rõ ràng. Một số yêu cầu có thể đã commit ở backend. Status page public và support center đều hoạt động ban đầu.

### 18.1. Dữ kiện và mục tiêu

- Gateway 5xx tăng trên route A trong một cửa sổ quan sát.
- Synthetic Checkout Singapore thất bại một phần.
- DB tìm thấy một số timeout đã commit; chưa đối soát hết.
- Traffic shift đang được đánh giá, chưa được coi là recovery.
- Người dùng hỏi có nên thanh toán lại.
- Support bắt đầu nhận nhiều yêu cầu trùng.

Mục tiêu công bố:

1. Người dùng hiểu Checkout APAC đang có gián đoạn một phần.
2. Người dùng không bị hướng dẫn retry thiếu an toàn.
3. Họ biết status page là nơi xem cập nhật chung.
4. Người cần kiểm tra đơn riêng có kênh xác thực.
5. Support sử dụng cùng facts và không hứa ETA.

### 18.2. Status page update đầu

```text
[PUBLIC STATUS — DRAFT]
Title: Gián đoạn một phần yêu cầu hoàn tất thanh toán tại APAC
Status: Investigating
Chúng tôi đang điều tra tình trạng một số yêu cầu hoàn tất thanh toán
tại APAC không hoạt động như mong đợi. Nhóm đang xác định phạm vi
ảnh hưởng và kiểm tra các giao dịch có kết quả chưa rõ.
Nếu bạn cần kiểm tra một đơn hàng cụ thể, vui lòng dùng kênh hỗ trợ
xác thực <support-link>. Chúng tôi sẽ cập nhật tiếp lúc 03:20 UTC
(10:20 ICT).
```

### 18.3. Support macro đồng bộ

```text
[SUPPORT MACRO v1]
Checkout tại APAC đang gặp gián đoạn một phần.
Chúng tôi đang kiểm tra tình trạng các yêu cầu thanh toán có kết quả
chưa rõ. Hiện chưa có ETA khôi phục được xác nhận.
Vui lòng theo dõi <status-page-link> để xem cập nhật chung.
Nếu cần kiểm tra đơn hàng, chúng tôi có thể hỗ trợ qua kênh xác thực.
Không gửi thông tin thẻ hoặc mật khẩu qua phản hồi công khai.
Lần cập nhật tiếp theo: <mốc đã được Comms xác nhận>.
```

### 18.4. Sau mitigation

Giả sử traffic shift đã thực thi và một số metric cải thiện, nhưng synthetic mobile còn lỗi và backlog chưa xử lý xong.

```text
[STATUS PAGE UPDATE v2 — DRAFT]
Status: Monitoring
Một biện pháp giảm ảnh hưởng đã được triển khai và một số chỉ số
Checkout đang cải thiện. Chúng tôi vẫn tiếp tục kiểm tra hành trình
trên ứng dụng di động và các giao dịch có kết quả chưa rõ.
Dịch vụ chưa được xác nhận phục hồi hoàn toàn.
Cập nhật tiếp theo: 03:40 UTC (10:40 ICT).
```

Status page không cần nêu pool/route cụ thể nếu không giúp người dùng. Support nhận delta, thay macro version và biết điều không được nói.

### 18.5. Kênh status page hỏng giữa incident

Lúc 03:42Z provider status page timeout. Comms không biết bản v2 có publish thành công không. Cần tra provider update ID và kiểm tra public page; không publish v2 lần nữa trước khi biết kết quả; nếu trang unavailable, dùng kênh fallback đã duyệt; Support thông báo link fallback; khi status page phục hồi, đối chiếu lịch sử và chỉ đăng delta còn thiếu; lưu timestamps theo sự kiện thực tế, không sửa lùi.

### 18.6. Khi Checkout web đã phục hồi nhưng Mobile còn lỗi

Không đổi toàn bộ component thành Operational nếu status page policy đòi component scope chính xác. Có thể đăng:

```text
[PARTIAL RECOVERY — DRAFT]
Khả năng hoàn tất thanh toán trên web tại APAC đã đạt các phép
kiểm tra hiện tại. Một số yêu cầu từ ứng dụng di động vẫn đang
được xác minh. Chúng tôi tiếp tục theo dõi giao dịch liên quan
và sẽ cập nhật khi phạm vi còn lại thay đổi.
```

Nếu platform chỉ cho một trạng thái Checkout tổng thể, body cần giải thích phần nào đã đạt, phần nào còn mở. Không để nhãn xanh tạo ấn tượng sai.

## 19. Tình huống đối trọng: Login outage làm kênh in-app không tiếp cận được

Một lỗi Auth khiến người dùng không thể đăng nhập. Đội truyền thông định hiển thị banner trong ứng dụng sau login, nhưng người gặp lỗi không vào được ứng dụng. Help center và public status page vẫn truy cập được.

### 19.1. Chọn kênh theo hành trình

- **Public status page:** công bố login đang bị ảnh hưởng.
- **Help center:** hướng dẫn kênh hỗ trợ thay thế và điều người dùng nên tránh.
- **Email/push:** chỉ tới subscriber/contact phù hợp theo policy.
- **In-app banner:** có thể hữu ích với người đang giữ session, nhưng không đủ.
- **Hotline/support:** xử lý tài khoản cá biệt qua xác thực.
- **Social official:** dẫn tới status page; không xử lý thông tin tài khoản công khai.

### 19.2. Thông điệp mẫu

```text
[LOGIN STATUS — DRAFT]
Chúng tôi đang ghi nhận tình trạng một số người dùng tại EU
gặp lỗi khi đăng nhập. Nhóm đang điều tra và sẽ cập nhật
trên <public-status-link>. Nếu bạn cần hỗ trợ với tài khoản,
vui lòng dùng <secure-support-channel>.
Hiện chưa có thông tin xác nhận cần thay đổi mật khẩu.
Cập nhật tiếp theo: <mốc UTC và giờ địa phương>.
```

Câu về mật khẩu chỉ sử dụng khi Security/Auth owner xác nhận phù hợp; không dùng nó như lời đảm bảo an ninh. Nếu xuất hiện sự kiện Security, kích hoạt quy trình thông báo chuyên biệt.

### 19.3. Bài học về dependency

Kênh thông tin phải có đường truy cập không phụ thuộc duy nhất vào chức năng đang lỗi. Đây là một phần của thiết kế continuity, không phải quyết định ứng biến tại thời điểm outage.

## 20. Đo chất lượng status page và kênh hỗ trợ

Không chỉ đếm số update hoặc số kênh được bật. Đánh giá liệu người dùng có tìm được thông tin, hiểu đúng trạng thái và được hỗ trợ khi cần.

| Chỉ số / câu hỏi | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **Status page availability** | Người dùng có truy cập được kênh khi cần | Đo từ nhiều vùng/đường mạng; status page có thể lỗi riêng. |
| **Time to first useful update** | Tốc độ đưa thông tin tác động đã xác minh | Không khuyến khích phát câu sai để nhanh. |
| **Update freshness** | `as_of` có phù hợp với tình hình tại thời điểm publish | Timestamp mới không đảm bảo dữ kiện mới. |
| **Component mapping accuracy** | Trạng thái gắn đúng sản phẩm/hành trình/vùng | Component quá thô che impact; quá nhỏ gây khó duy trì. |
| **Cross-channel consistency** | Status, help center, macro, email có cùng facts | Nội dung có thể khác độ dài nhưng không mâu thuẫn. |
| **Support deflection** | Status page/help giảm câu hỏi lặp phù hợp | Không coi giảm ticket là tốt nếu người dùng không thể liên hệ. |
| **Support resolution quality** | Người dùng được hướng dẫn đúng và an toàn | Kiểm tra sample, không chỉ đếm macro được dùng. |
| **Delivery success / bounce** | Kênh chủ động có đến được contact không | Delivered không bằng read/understood. |
| **Accessibility checks** | Người dùng với thiết bị/công nghệ hỗ trợ đọc được | Kiểm tra thực tế, không chỉ checklist tự đánh dấu. |
| **Correction/duplicate rate** | Chất lượng publish, version và provider integration | Phân biệt correction do facts mới và lỗi ban đầu. |
| **Partial recovery accuracy** | Trang phản ánh đúng component/region còn mở | Không đánh đồng một component với toàn dịch vụ. |
| **Fallback exercise success** | Có thể thông báo khi kênh chính lỗi | Cần diễn tập provider outage và identity/DNS dependency. |

### 20.1. Câu hỏi hậu kiểm không đổ lỗi

- Status page có được truy cập khi chính ứng dụng/login lỗi không?
- Component map có làm người dùng hiểu nhầm phạm vi không?
- Vì sao Support dùng macro cũ sau khi status page đổi?
- Provider timeout có làm publish duplicate không?
- Có kênh nào thiếu owner hoặc backup ngoài giờ?
- Người dùng có phải hỏi CS điều mà status page đáng lẽ đã trả lời?
- Có nhóm người dùng không thể truy cập kênh công bố không?
- Lịch update có được giữ và dữ liệu có đủ mới không?
- Vì sao component được đánh dấu Operational khi một hành trình vẫn lỗi?
- Fallback có được phê duyệt, truy cập được và giữ audit không?

Tạo action item có owner, tiêu chí nghiệm thu và thời điểm review: ví dụ kiểm tra status page độc lập khỏi SSO, thêm version vào macro, cảnh báo stale publish, hoặc diễn tập fallback provider.

## 21. Checklist công bố status page và kênh hỗ trợ

**Trước khi tạo incident update:**

- [ ] Incident ID, state, impact và SITREP có nguồn chuẩn.
- [ ] Component, region, user journey và audience được xác định đủ.
- [ ] Public/private/internal/partner page được chọn đúng.
- [ ] Trạng thái component không bị nhầm với severity.
- [ ] `as_of`, `published_at` và `next_update_at` được phân biệt.
- [ ] Claim, số liệu, hướng dẫn người dùng có reviewer phù hợp.

**Trước khi publish:**

- [ ] Message version và approval đúng scope/component/channel.
- [ ] Nội dung dễ hiểu, không có PII, secrets, internal links hoặc tenant khác.
- [ ] Không suy root cause, ETA, transaction result hay recovery vượt evidence.
- [ ] Hướng dẫn thao tác đã được xác nhận an toàn.
- [ ] Publisher có quyền và trạng thái publish trước đó rõ.
- [ ] Link help/support hoạt động; kênh không phụ thuộc duy nhất vào thành phần đang lỗi.
- [ ] Nội dung đọc được trên mobile/screen reader, trạng thái có nhãn chữ.
- [ ] Có mốc cập nhật tiếp và owner.

**Sau khi publish:**

- [ ] Kiểm tra public/private view, component, title, status, body và timestamp.
- [ ] Lưu provider update ID, published time, approval và version.
- [ ] Support macro/agent brief đồng bộ.
- [ ] Theo dõi phản hồi, bounce, volume và báo tác động mới.
- [ ] Sửa stale/incorrect update bằng version/correction và audit.
- [ ] Khi phục hồi, kiểm chứng theo journey/region/component/data.
- [ ] Khi status page hỏng, dùng fallback đã duyệt và reconcile sau.
- [ ] Bàn giao owner/lịch update khi đổi ca.

## 22. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Chọn component status page

Sản phẩm có Login, Checkout, Reporting và Webhook. Một incident làm Webhook APAC trễ; Checkout vẫn tạo đơn thành công nhưng trạng thái đơn cập nhật chậm.

**Yêu cầu:** Chọn component nên gắn incident và viết một câu impact summary.

*Gợi ý đáp án:* Gắn component Cập nhật trạng thái đơn/Webhook, có thể liên kết Checkout nếu hành trình người dùng bị ảnh hưởng. Nêu callback/status update có thể đến trễ tại APAC; không viết “Checkout ngừng hoạt động” khi tạo đơn vẫn thành công.

### Bài tập B — Component xanh nhưng người dùng còn lỗi

Status page đánh dấu Checkout Operational vì Gateway 5xx thấp; synthetic Mobile v5.x vẫn thất bại và DB backlog chưa đối soát.

**Yêu cầu:** Xác định điều cần sửa và thông điệp phù hợp.

*Gợi ý đáp án:* Kiểm tra component mapping và recovery criteria; không để Operational gây hiểu nhầm. Dùng Degraded/Monitoring hoặc status phù hợp policy, giải thích web/mobile và backlog còn mở. Không tuyên bố toàn bộ Checkout recovered.

### Bài tập C — Login outage và in-app banner

Login không hoạt động với một nhóm người dùng; đề xuất duy nhất là in-app banner sau khi login.

**Yêu cầu:** Chọn thêm hai kênh và giải thích vì sao.

*Gợi ý đáp án:* Public status page/help center có thể truy cập độc lập; email/push/hotline theo audience/policy nếu cần. In-app banner không tới được người không thể login. Cần kiểm tra kênh fallback không phụ thuộc Auth.

### Bài tập D — Publish API timeout

Publisher gửi update, giao diện trả timeout, không biết provider đã tạo incident update hay chưa. Một operator khác định bấm Publish lại.

**Yêu cầu:** Viết quy trình kiểm tra để tránh duplicate.

*Gợi ý đáp án:* Tra provider update ID, public page history, API/job audit và trạng thái request; giữ một owner kiểm tra. Chỉ retry khi đã xác định chưa publish và policy cho phép; ghi event/timestamp. Nếu chưa chắc, không tạo bản thứ hai.

### Bài tập E — Status page và Support macro mâu thuẫn

Status page vừa đổi sang Monitoring, nhưng Support vẫn dùng macro “đang điều tra, chưa có biện pháp nào”.

**Yêu cầu:** Đưa ra các bước đồng bộ và kiểm tra sau.

*Gợi ý đáp án:* Comms phát delta có source/version, Support Lead thay macro, kiểm tra agent brief, help article và kênh khác; đánh dấu macro cũ superseded, thông báo owner/next update. Không sửa lịch sử ticket đã gửi.

### Bài tập F — Public status và customer-specific status

Một enterprise tenant bị ảnh hưởng riêng; public metrics chưa cho thấy tác động rộng. Hợp đồng yêu cầu kênh contact riêng.

**Yêu cầu:** Chọn nơi công bố, audience và giới hạn nội dung.

*Gợi ý đáp án:* Dùng private status/enterprise contact theo hợp đồng và quyền; public page chỉ cập nhật nếu policy và scope công bố phù hợp. Không đưa tenant identity hoặc dữ liệu giao dịch lên public. Legal/Account owner xác nhận nghĩa vụ.

### Bài tập G — Phục hồi từng phần

Web Checkout APAC đã đạt end-to-end; Mobile v5.x còn lỗi, Callback Partner P1 còn backlog.

**Yêu cầu:** Viết một status update phân biệt ba phạm vi và chọn component/status.

*Gợi ý đáp án:* Nêu Web Checkout đạt kiểm tra hiện tại, Mobile tiếp tục bị ảnh hưởng, callback backlog còn đang xử lý. Dùng subcomponent hoặc incident body nếu platform không hỗ trợ granular status. Không đặt toàn bộ hệ thống Operational/Resolved.

### Bài tập H — Status page provider mất kết nối

Provider timeout ngay sau khi publish; public page có thể đã cập nhật, support không nhận được link mới.

**Yêu cầu:** Đưa ra thứ tự fallback và reconcile.

*Gợi ý đáp án:* Xác minh provider history/public page trước khi retry; nếu unavailable, dùng alternate channel đã được duyệt, đồng bộ Support, ghi owner/version/timestamp. Khi provider hồi phục, kiểm tra update đã tồn tại, publish delta thiếu, reconcile history và dẫn về canonical page.

### Bài tập I — Diễn tập end-to-end

Chia nhóm thành IC, Comms Lead, Status Page Publisher, Support Lead, Technical Verifier, Business/Payments Owner và Scribe. Người hướng dẫn cung cấp lần lượt:

1. Checkout APAC tăng timeout, chưa biết unique users.
2. Status page public tạo incident nhưng component map chỉ có Checkout tổng thể.
3. Support nhận nhiều câu hỏi về giao dịch timeout; DB xác nhận một số đã commit.
4. Traffic shift thực thi; Gateway cải thiện nhưng Mobile synthetic còn lỗi.
5. Status page provider timeout sau lệnh publish, kết quả chưa rõ.
6. Web Checkout phục hồi, callback partner backlog còn.
7. Một support macro cũ tiếp tục hướng dẫn retry.
8. Status page đánh dấu Resolved nhầm toàn bộ component; cần correction.

Ở mỗi vòng, nhóm phải chọn component/status theo impact evidence, soạn status update có `as_of`/scope/next update, đồng bộ macro/help center/kênh phù hợp, kiểm chứng lời khuyên retry và transaction claims, phân biệt publish request/published/delivery/display verification, dùng fallback tránh duplicate, phát recovery theo phân đoạn, lưu correction/audit và action item cải tiến.

**Tiêu chí đánh giá:** Người dùng có thể tìm thấy status page, hiểu hành trình nào bị ảnh hưởng, biết nơi nhận hỗ trợ riêng và không bị hướng dẫn thao tác nguy hiểm. Người vận hành truy được ai duyệt, ai publish, version nào, kênh nào, thời điểm nào và phần nào còn mở.

## 23. Câu hỏi ôn tập

1. Status page khác incident record nội bộ ở mục đích và mức chi tiết nào?
2. Vì sao status page không thay thế kênh hỗ trợ cá biệt?
3. Public, private, internal và partner status page khác nhau về audience và quyền ra sao?
4. Làm thế nào chọn component dựa trên hành trình người dùng mà không phơi bày topology nội bộ?
5. Severity và component status khác nhau thế nào?
6. Vì sao màu xanh không chứng minh mọi hành trình đã phục hồi?
7. Các timestamp `occurred_at`, `as_of`, `published_at`, `next_update_at` có ý nghĩa gì?
8. Tại sao next update không phải ETA recovery?
9. Khi login outage, vì sao in-app banner đơn lẻ không đủ?
10. Status page và Support macro cần đồng bộ ra sao?
11. Nếu người dùng báo lỗi trong khi status page Operational, đội hỗ trợ nên làm gì?
12. Vì sao publish API timeout không đồng nghĩa update chưa được đăng?
13. Các bước nào giúp tránh gửi duplicate khi provider không phản hồi?
14. Khi nào dùng customer-specific status thay vì public page?
15. Những yếu tố nào cần kiểm tra trước khi đánh dấu Resolved?
16. Làm thế nào thông báo phục hồi từng phần khi web, mobile và callback khác trạng thái?
17. Tại sao status page cần được kiểm tra accessibility và localization?
18. Những phụ thuộc nào có thể khiến status page hỏng cùng dịch vụ chính?
19. Cách xử lý stale/incorrect/wrong-component update khác nhau ra sao?
20. Những chỉ số nào đánh giá status page và kênh hỗ trợ có thực sự hữu ích?
21. Khi status page provider phục hồi, làm thế nào reconcile fallback updates?
22. Postmortem không đổ lỗi nên tìm lỗ hổng hệ thống nào trong publish workflow?

**Kết quả mong đợi:** Người học có thể **công bố thông tin trên status page và kênh hỗ trợ được chọn** theo một quy trình có nguồn sự thật, component/scope rõ, trạng thái đúng, nội dung dễ hiểu và người chịu trách nhiệm. Status page, support macro, help center, partner channel và kênh dự phòng phản ánh cùng một tình trạng theo thời điểm; người dùng biết điều gì đang xảy ra và tìm được trợ giúp phù hợp. Việc kiểm tra sau publish, correction có audit, xác minh recovery theo từng hành trình và diễn tập fallback giúp duy trì thông tin đáng tin cậy trong suốt vòng đời incident.
