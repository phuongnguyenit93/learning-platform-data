# Quản lý thay đổi lịch trực và thông tin liên hệ

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao thay đổi **lịch trực (on-call schedule)** và **thông tin liên hệ (contact methods)** là thay đổi có ảnh hưởng trực tiếp đến độ tin cậy của hệ thống ứng phó sự cố.
- Phân biệt **đổi ca một lần, đổi ca qua lại (swap), override tạm thời, điều chỉnh vòng trực dài hạn, thay đổi đội sở hữu và thay đổi kênh liên hệ**; biết sự khác nhau giữa cập nhật lịch và chuyển giao incident đang mở.
- Thiết kế quy trình **đề nghị → kiểm tra coverage/năng lực → xác nhận/phê duyệt → cập nhật nguồn chính thức → kiểm thử → thông báo/bàn giao → lưu dấu vết**.
- Kiểm tra đúng người nhận cảnh báo ở thời điểm hiệu lực, bao gồm primary, backup, escalation, múi giờ, ngày lễ, kênh dự phòng và trường hợp một tích hợp không đồng bộ.
- Xử lý an toàn tình huống đổi ca gấp, mất điện thoại, tài khoản/MFA lỗi, nhân sự rời nhóm, người nhận không ACK hoặc pager service bị gián đoạn.
- Quản lý thông tin liên hệ theo nguyên tắc **chính xác, riêng tư, có kiểm soát truy cập và có phương án xác minh**; đánh giá chất lượng thay đổi bằng test case và chỉ số vận hành.

Bài thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu module là xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời học **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Khi lịch trực hoặc đường liên hệ sai, toàn bộ chuỗi đó có thể chậm lại dù hệ thống giám sát phát hiện sự cố rất nhanh.

> **Nguyên tắc vận hành:** “Đã đổi tên trong bảng lịch” không đồng nghĩa “cảnh báo thực sự sẽ tới đúng người có năng lực và đang sẵn sàng”. Một thay đổi chỉ đạt yêu cầu khi **phạm vi trách nhiệm, thời điểm có hiệu lực, khả năng liên hệ, đường dự phòng và bằng chứng kiểm tra** đều rõ ràng.

## 1. Lịch trực và thông tin liên hệ là hai lớp khác nhau

### 1.1. Bốn câu hỏi phải trả lời

Trong một dịch vụ cần ứng phó 24×7, hệ thống cần phân biệt bốn bước:

1. **Dịch vụ nào và đội nào?** Service catalog cùng chính sách routing xác định đội tiếp nhận.
2. **Ai đang có trách nhiệm?** Lịch trực và override xác định primary, backup theo thời điểm.
3. **Liên lạc với người đó bằng cách nào?** Hệ thống paging lấy kênh liên hệ đang hoạt động, thứ tự ưu tiên và cơ chế dự phòng.
4. **Người đó có thể thực sự xử lý không?** Người nhận phải đủ kỹ năng, có quyền, công cụ, phương tiện và khả năng theo dõi; ACK và hoạt động triage được xác nhận.

~~~mermaid
flowchart LR
    A["Alert + service_id + severity"] --> B["Policy routing / service owner"]
    B --> C["Lịch primary/backup có hiệu lực"]
    C --> D["Hồ sơ liên hệ của từng responder"]
    D --> E["Provider gửi notification"]
    E --> F{"Có ACK hợp lệ?"}
    F -- "Có" --> G["Triage / incident response"]
    F -- "Không" --> H["Backup / escalation / fallback"]
    H --> G
~~~

Nếu sửa **số điện thoại** mà không thay lịch, người đang trực vẫn là người cũ nhưng hệ thống có thêm kênh mới. Nếu đổi **người trực** mà không kiểm tra contact methods của người mới, routing có thể chọn đúng tên nhưng notification không đến nơi. Nếu đổi **owner của dịch vụ**, cả routing policy, lịch, runbook và quyền sản xuất đều cần rà soát.

### 1.2. Những khái niệm liên quan

| Đối tượng | Vai trò | Nguồn thông tin nên được quản lý |
| --- | --- | --- |
| **Service ownership** | Đội chịu trách nhiệm với dịch vụ/môi trường | Service catalog được phê duyệt |
| **Routing policy** | Chọn đội/lịch, page hay ticket, tuyến no-ACK | Nền tảng alerting/paging, cấu hình có kiểm soát thay đổi |
| **On-call schedule** | Primary/backup theo giờ, ngày, người, vùng | Lịch trực chính thức có lịch sử/override |
| **Escalation policy** | Người/tuyến tiếp theo nếu không phản hồi | Policy vận hành gắn với lịch và mức tác động |
| **Contact profile** | Kênh gửi tới một responder đã xác thực | Hồ sơ cá nhân trong công cụ paging/nhận dạng có phân quyền |
| **Contact verification** | Bằng chứng kênh thực sự nhận và ACK được | Test notification hoặc sự kiện xác minh có kiểm soát |
| **Incident assignment** | Người đang làm IC, technical lead, SME, communications | Bản ghi incident/timeline chính thức |
| **Handover** | Trạng thái, rủi ro, thay đổi và việc mở từ ca trước | Bản bàn giao liên kết tới incident/change/ticket |

**Lịch cho cảnh báo mới** và **phân công trong incident đã mở** là hai loại trạng thái riêng. Việc chuyển ca không mặc nhiên chuyển toàn bộ vai trò IC hoặc technical responder của sự cố đang diễn ra.

## 2. Nhận diện các kiểu thay đổi cần quản lý

### 2.1. Bảng phân loại

| Kiểu thay đổi | Ví dụ | Rủi ro chính | Phạm vi cần kiểm tra |
| --- | --- | --- | --- |
| **Đổi ca một lần (one-off override)** | An bận tối thứ ba, Chi thay 18:00–23:00 | Override không hết hạn, mất backup | Mốc hiệu lực, lịch đích, thời hạn kết thúc, người nhận |
| **Hoán đổi hai ca (swap)** | An và Bình đổi ca tuần 2 ↔ tuần 4 | Một người bị xếp hai ca, đội không đủ coverage | Cả hai ca, ngày nghỉ, vai trò và xác nhận hai bên |
| **Thay thế khẩn cấp** | Primary ốm, thiết bị mất hoặc mạng gián đoạn | Khoảng trống không có responder | Backup/tuyến cuối, thời điểm kích hoạt, ACK thực tế |
| **Đổi luân phiên dài hạn** | Thêm người mới vào rotation từ tháng tới | Sai chu kỳ, người mới chưa đủ năng lực | Toàn bộ khoảng thời gian dự kiến, ngày lễ, công bằng tải |
| **Điều chỉnh primary/backup** | Chi chuyển thành primary, An thành backup | Trùng người, backup thiếu quyền | Hai vai trò, escalation, thử notification |
| **Chuyển ownership dịch vụ** | Payment API từ Core Payment sang Payment Platform | Policy cũ vẫn page đội cũ | Catalog, alert labels, schedule, runbook, quyền, handover |
| **Cập nhật contact methods** | Đổi điện thoại, thêm SMS/gọi thoại, đổi email định danh | Kênh chưa xác minh, push token cũ | Hồ sơ contact, thứ tự ưu tiên, test delivery và ACK |
| **Cập nhật danh bạ khẩn cấp** | Thay đầu mối tuyến cuối hoặc vendor | Call tree trỏ người không còn trách nhiệm | Quyền truy cập, người trực, phương án dự phòng |
| **Nhân sự gia nhập/rời đội** | Onboarding/offboarding | Người đã rời nhóm vẫn nhận page; người mới thiếu quyền | Lịch, policy, contact, access, ownership và tài liệu |

Không nên đồng nhất **một thay đổi liên hệ cá nhân** với **một thay đổi thẩm quyền sở hữu dịch vụ**. Phạm vi xét duyệt phải tương ứng mức rủi ro.

### 2.2. Thay đổi đã lên kế hoạch và thay đổi khẩn cấp

**Thay đổi đã lên kế hoạch**: xin trước, đánh giá coverage, người thay nhận và phê duyệt, cập nhật trước mốc bắt đầu, thử tuyến nhận cảnh báo, sau đó đóng yêu cầu.

**Thay đổi khẩn cấp**: cần khôi phục coverage ngay khi người trực không sẵn sàng. Có thể dùng cơ chế **emergency override** theo policy được ủy quyền, sau đó rà soát và lưu hồ sơ bổ sung. Quy trình khẩn cấp không cho phép tùy tiện xóa lịch sử, dùng tài khoản chung hoặc bỏ qua nguyên tắc có người thực sự ACK.

## 3. Điều kiện không được phá vỡ khi đổi lịch

Một lịch có thể hợp lệ về cú pháp nhưng vô dụng về vận hành. Trước khi chấp thuận phải kiểm tra các **bất biến coverage**.

### 3.1. Coverage và người có năng lực

- Mọi thời điểm trong **giờ cam kết hỗ trợ** có primary hợp lệ.
- Có backup/tuyến escalation phù hợp với loại dịch vụ và policy; không vô tình xếp cùng một người làm cả primary lẫn backup nếu điều đó làm mất dự phòng.
- Người được xếp ca **biết phạm vi dịch vụ**, có runbook, quyền truy cập production cần thiết và kênh liên lạc hoạt động.
- Người đó **đồng ý nhận ca hoặc được phân công theo cơ chế có xác nhận**; không suy ra “có tên” là có khả năng trực.
- Không có hai lịch hoặc nhiều dịch vụ critical xếp chồng khiến một người không thể thực hiện trách nhiệm cùng lúc mà không có cách phân tải.
- Các khoảng nghỉ, lịch ngày lễ, ca đêm và giới hạn sức khỏe/khối lượng trực phải được đội quản lý theo chính sách áp dụng.
- Đội giữ tuyến dự phòng khi primary không ACK, khi đồng thời nhiều incident hoặc khi người nhận mất kết nối.

Ví dụ: Bình đủ kiến thức về Payment API nhưng không có quyền xem log production, còn An là backup nhưng đang đi công tác không thể nhận pager. Sửa lịch để “có hai tên” không giải quyết được **năng lực ứng phó**. Cần chọn người đủ điều kiện hoặc bố trí người kèm/đầu mối hợp lệ.

### 3.2. Mốc hiệu lực và múi giờ

Thay đổi phải nêu rõ:

- **Start time** và **end time** kèm timezone, ví dụ `2026-12-04 18:00 +07:00`.
- Loại trách nhiệm: primary, backup, tuyến cuối hay một phần của đội.
- Dịch vụ, môi trường, region/khung giờ mà thay đổi áp dụng.
- Mối quan hệ với rotation gốc: override tạm hay sửa lịch dài hạn.
- Khi hết override, lịch nào có hiệu lực và có cần kiểm tra lại không.

Không dùng những mô tả mơ hồ như “tối mai”, “thứ hai ca sáng” hoặc “đến hết tuần này” trong cấu hình chính thức. Tại các vùng có daylight saving time (DST), giờ địa phương có thể lặp hoặc không tồn tại. Dùng **timestamp có offset/UTC hoặc quy tắc timezone rõ** và kiểm thử đúng mốc giao ca.

### 3.3. Bảng kiểm tra bất biến

| Điều kiện | Ví dụ lỗi | Xử lý trước khi áp dụng |
| --- | --- | --- |
| **Primary luôn tồn tại** | Override kết thúc 22:00, rotation mới bắt đầu 23:00 | Điều chỉnh mốc hoặc bố trí người trực bổ sung |
| **Backup thực sự độc lập** | An vừa primary vừa backup vì một lần swap | Chọn backup khác có quyền và năng lực |
| **Không có ca bất khả thi** | Chi được giao hai Sev1-critical services cùng giờ không có hỗ trợ | Phân tải, bổ sung backup, điều chỉnh kế hoạch |
| **Người nhận có quyền** | Người mới chưa truy cập dashboard/cluster | Hoàn tất onboarding hoặc xếp ca kèm |
| **Thiết bị liên hệ hoạt động** | Push chưa đăng nhập trên máy mới | Test push, SMS/gọi thoại và ACK |
| **Lịch và policy đồng bộ** | Router vẫn dùng schedule cũ | Cập nhật tham chiếu, thử đúng route |
| **Thông tin khẩn cấp bảo vệ được** | Danh bạ cá nhân bị đưa vào repository công khai | Chuyển sang kho có phân quyền và audit |
| **Việc mở có người phụ trách** | Incident Sev1 đang mở nhưng không ai giữ technical lead sau đổi ca | Bàn giao riêng theo IC, ghi xác nhận |

## 4. Vai trò và quyền thay đổi

Không phải ai muốn đổi ca cũng nên có quyền trực tiếp chỉnh mọi policy hoặc danh sách liên hệ của người khác.

| Vai trò | Quyền/trách nhiệm điển hình | Bằng chứng |
| --- | --- | --- |
| **Người đề nghị đổi ca** | Nêu lý do ở mức cần thiết, thời gian, người thay và phạm vi | Yêu cầu có ID và thời gian |
| **Người thay ca** | Xác nhận có thể trực, sẵn sàng pager, đủ kỹ năng/quyền | Chấp nhận yêu cầu hoặc ACK trong quy trình |
| **Schedule owner/on-call lead** | Kiểm tra coverage, xung đột, tải trực và phê duyệt trong phạm vi | Approval và kiểm tra lịch |
| **Người quản trị paging** | Triển khai thay đổi có kiểm soát khi cần đặc quyền | Audit event/version cấu hình |
| **Service owner/SRE lead** | Bảo đảm chính sách hỗ trợ, backup, runbook và trách nhiệm dịch vụ | Rà soát thay đổi phạm vi lớn |
| **Incident Commander** | Quyết định phân vai trong incident đang mở và bàn giao xuyên ca | Timeline/assignment của incident |
| **Người sở hữu contact profile** | Cập nhật kênh của mình qua quy trình xác thực | Dấu vết thay đổi, test contact |
| **Security/IT/Identity** | Quản lý xác thực, thiết bị, offboarding, quyền và dữ liệu nhạy cảm | Kết quả kiểm soát bảo mật |

Bảng chỉ là mô hình phân công tham khảo. Tổ chức cần xác định ai được **đề nghị, chấp thuận, sửa trực tiếp và kiểm toán**. Một quản lý có quyền phê duyệt thay ca không mặc định được đọc toàn bộ số điện thoại cá nhân; quản trị viên paging không mặc định được phép tự phân bổ ca khi chưa có quyền quyết định.

### 4.1. Những thay đổi nên cần kiểm tra bổ sung

- Chuyển toàn bộ lịch của một dịch vụ critical sang đội mới.
- Xóa người cuối cùng có quyền nhận Sev1 trong ca.
- Đổi escalation policy hoặc tuyến cuối.
- Thay đổi coverage nhiều tuần/ca, tác động ngày lễ và timezone.
- Thêm người chưa qua kiểm tra năng lực để trực độc lập.
- Thay đổi khẩn cấp trong lúc đang có incident nghiêm trọng.

Nên dùng cơ chế phê duyệt tương ứng mức rủi ro. Không biến việc tự đổi số liên hệ hợp lệ thành quy trình quá nặng; thay vào đó yêu cầu **xác thực và thử kênh liên hệ**.

## 5. Quy trình thay đổi đã lên kế hoạch

Một quy trình rõ ràng giúp giảm “đổi ca trong chat nhưng không sửa lịch chính thức”.

### 5.1. Vòng đời đề nghị → đóng yêu cầu

~~~mermaid
flowchart TD
    A["Gửi đề nghị / ghi phạm vi và mốc"] --> B["Kiểm tra năng lực và coverage"]
    B --> C{"Có xung đột hoặc thiếu điều kiện?"}
    C -- "Có" --> D["Sửa lịch đề xuất / tìm người đủ điều kiện"]
    D --> B
    C -- "Không" --> E["Người thay xác nhận và approver phê duyệt"]
    E --> F["Áp dụng vào nguồn lịch chính thức"]
    F --> G["Kiểm tra resolver và các hệ thống liên quan"]
    G --> H{"Kết quả đúng?"}
    H -- "Không" --> I["Rollback / kích hoạt fallback và sửa lỗi"]
    I --> G
    H -- "Đúng" --> J["Thông báo + bàn giao việc/rủi ro"]
    J --> K["Xác nhận nhận ca và đóng change có audit"]
~~~

### 5.2. Từng bước cụ thể

**Bước 1 – Ghi yêu cầu chính xác.** Có ID, dịch vụ, lý do nghiệp vụ cần thiết (không yêu cầu công bố thông tin riêng tư không liên quan), primary/backup trước và sau, thời gian bắt đầu/kết thúc, timezone, loại thay đổi, người đề nghị và cách liên hệ khi khẩn cấp.

**Bước 2 – Kiểm tra trước khi chấp thuận.** Mô phỏng lịch trước/trong/sau thời gian thay đổi; xem khoảng hở, ca trùng, cả primary và backup, năng lực, quyền, nghĩa vụ trực và các incident đang mở. Nếu có rủi ro cao phải có kế hoạch xử lý trước.

**Bước 3 – Xác nhận người nhận và phê duyệt.** Người được giao đồng ý hoặc xác nhận theo cơ chế được công bố; schedule owner chấp thuận theo mức rủi ro. Đừng nhầm một emoji trong nhóm chat với việc người mới đã sẵn sàng nhận pager nếu quy trình yêu cầu xác nhận cụ thể.

**Bước 4 – Cập nhật nguồn chính thức.** Dùng chức năng swap/override hoặc cấu hình được kiểm soát để tạo một thay đổi có mốc hiệu lực. Tránh tự sửa cả nhiều lịch/policy khi chỉ cần override một ca.

**Bước 5 – Xác minh phân giải lịch.** Kiểm tra người được chọn **trước mốc, trong mốc và sau khi override hết hạn**. Nếu routing, schedule và contact profile nằm ở các hệ thống khác nhau, phải xác nhận chúng thực sự đồng bộ.

**Bước 6 – Thử đường liên hệ có kiểm soát.** Với thay đổi đáng kể, dùng test notification/sandbox hoặc kênh thử được phê duyệt để kiểm tra đúng tài khoản/thiết bị và hành vi ACK, kể cả backup. Không tạo sự cố production hoặc đánh thức người không tham gia diễn tập.

**Bước 7 – Bàn giao.** Gửi bản tóm tắt tình trạng hệ thống, rủi ro, alert silence, thay đổi tạm, incident và việc mở. Phân biệt ownership của **alert mới** với incident đang được IC điều phối.

**Bước 8 – Xác nhận và đóng.** Người nhận xác nhận phạm vi, thời gian và kênh liên lạc; change có trạng thái hoàn thành, bằng chứng test, người phê duyệt và đường rollback hoặc kế hoạch sửa nếu bất thường.

### 5.3. Khi phải dừng thay đổi

Không tiếp tục chuyển ca độc lập nếu:

- Người thay chưa xác nhận hoặc đang không thể liên hệ.
- Không đủ primary/backup/coverage theo policy.
- Người mới thiếu quyền/kỹ năng bắt buộc và không có phương án trực có giám sát.
- Pager hoặc thiết bị chưa thể nhận thông báo, không có kênh dự phòng.
- Lịch mới không hiển thị đúng người ở mốc hiệu lực.
- Đang thực hiện thao tác incident rủi ro cao mà chuyển vai trò sẽ làm mất kiểm soát.

Khi dừng, dùng **lịch hợp lệ gần nhất hoặc tuyến fallback đã được duyệt**, ghi rõ ai giữ trách nhiệm. Không “cứ cập nhật rồi sửa sau” khi điều đó khiến Sev1 có thể không tới ai.

## 6. Cập nhật kênh liên hệ an toàn và đáng tin cậy

Kênh liên hệ là thành phần quan trọng ngang lịch trực. Có người trong lịch nhưng điện thoại không rung hoặc tài khoản không còn đăng nhập có thể dẫn đến không ACK.

### 6.1. Phân biệt các kênh

| Kênh | Ưu điểm | Rủi ro và điều cần thử |
| --- | --- | --- |
| **Push của ứng dụng paging** | Có thể ACK và xem alert nhanh | Thiết bị đăng xuất, thông báo bị chặn, Do Not Disturb, mất mạng |
| **Cuộc gọi thoại** | Có thể đánh thức người trực khi push không đủ | Số không đúng, chặn cuộc gọi không quen, vùng phủ sóng, roaming |
| **SMS** | Có ích khi dữ liệu di động yếu | Trễ giao, nhà mạng lọc, không bảo đảm người đọc/ACK |
| **Email** | Phù hợp lưu thông tin không khẩn cấp và chi tiết | Lọc spam, không thích hợp làm tuyến duy nhất cho Sev1 nếu không được bảo đảm |
| **Chat/incident bridge** | Tốt cho phối hợp và truyền bối cảnh | Chưa chứng minh người trực nhận page; công cụ có thể cùng điểm lỗi |
| **Kênh khẩn cấp độc lập** | Dùng khi provider paging hoặc tài khoản chính lỗi | Danh bạ phải được duy trì, giới hạn quyền xem, diễn tập và xác nhận người nhận |

**Delivery success ≠ human acknowledgment.** Provider báo “sent” hay “delivered” không bảo đảm người trực đã nghe và nhận trách nhiệm. Cần test hoặc ACK có định danh theo cơ chế của tổ chức.

### 6.2. Các bước khi đổi điện thoại hoặc số liên hệ

1. **Xác thực chủ sở hữu** qua phương thức hợp lệ; cập nhật hồ sơ của đúng người.
2. **Thêm/đăng ký kênh mới** theo quy trình: ứng dụng, số thoại, SMS hoặc thiết bị được quản lý.
3. **Xác minh kênh mới:** gọi thử/nhận push/SMS hoặc yêu cầu xác minh mà nền tảng hỗ trợ; thử ACK nếu có môi trường test.
4. **Kiểm tra thứ tự ưu tiên và fallback:** ví dụ push trước, gọi thoại sau nếu chưa ACK, nhưng phải theo policy thực.
5. **Thử khả năng hoạt động trong điều kiện thực tế:** quyền thông báo, chế độ yên lặng, mạng, MFA và nguồn điện theo chính sách thiết bị.
6. **Chỉ gỡ kênh cũ sau khi kênh mới đã hoạt động** và việc sử dụng kênh cũ được xử lý an toàn. Nếu thiết bị cũ mất/bị đánh cắp, phải vô hiệu hóa phiên hoặc quyền bị ảnh hưởng **ngay theo quy trình an ninh**, không chờ test hoàn tất.
7. **Xác nhận và ghi log** thay đổi: ai thay, khi nào, kết quả thử, phần nào còn hạn chế và ai theo dõi.
8. **Nếu đang trực mà không thể hoàn tất:** gọi backup để tiếp nhận tạm, cập nhật lịch/override và chỉ nhận lại khi kênh mới được kiểm chứng.

Đừng yêu cầu gửi số điện thoại cá nhân, mã OTP hay token MFA vào kênh chat chung để “nhờ người khác cài hộ”. Thông tin định danh và phương thức xác thực phải qua công cụ chính thức có kiểm soát truy cập.

### 6.3. Thông tin cần quản lý và thông tin không nên sao chép

| Nên quản lý trong hệ thống được phê duyệt | Không nên đưa vào runbook/ticket rộng quyền |
| --- | --- |
| Định danh responder ổn định, vai trò, lịch có hiệu lực | Mật khẩu cá nhân, recovery codes, token MFA |
| Kênh gửi đã xác minh và trạng thái sử dụng | Danh sách đầy đủ số điện thoại cá nhân không được phép phổ biến |
| Kênh dự phòng, mức sẵn sàng và đường hỗ trợ | Địa chỉ nhà, dữ liệu gia đình hoặc thông tin riêng tư không cần cho ứng phó |
| Ai có quyền cập nhật, lịch sử thay đổi | Khóa API cho nền tảng paging |
| Mốc kiểm tra lại, kết quả test và chủ sở hữu | Log chứa thông tin khách hàng hoặc bí mật sản xuất |

Thông tin liên hệ phải theo nguyên tắc **thu thập tối thiểu, giới hạn mục đích, truy cập theo vai trò, lưu giữ theo chính sách và có quy trình xóa/điều chỉnh khi không còn cần**. Nhóm vận hành cần biết **làm sao gọi người đúng**, không nhất thiết phải nhìn thấy dữ liệu cá nhân thô.

## 7. Hoán đổi ca và override tạm thời

### 7.1. Swap cần kiểm tra cả hai phía

Ví dụ An và Bình muốn đổi hai ca nguyên tuần:

- Ca A: An primary, Chi backup.
- Ca B: Bình primary, Dũng backup.
- Sau đổi: Bình nhận ca A, An nhận ca B; backup có thể giữ nguyên nếu phù hợp.

Không chỉ đổi một trường tên. Cần xem **cả hai khoảng thời gian**, lịch nghỉ, khoảng cách giữa các ca, độ tải, năng lực, quyền, trùng trách nhiệm và xác nhận của hai người. Nếu một người không thể tham gia một trong hai ca, swap phải được điều chỉnh hoặc không chấp nhận.

### 7.2. Override một phần ca

Giả sử An có việc đột xuất từ 18:00 đến 22:00 ngày 4/12, Chi nhận thay trong khoảng đó.

| Mốc (ICT, minh họa) | Primary đúng | Backup cần kiểm tra | Điều cần xác minh |
| --- | --- | --- | --- |
| Trước **18:00** | An | Chi | Lịch cơ sở vẫn áp dụng |
| **18:00–22:00** | Chi | Một backup đủ điều kiện **khác Chi** | Override không làm mất backup |
| Sau **22:00** | An, nếu vẫn sẵn sàng | Chi | Override hết hạn, không còn route tới người thay |
| Đang có incident lúc **21:59** | Theo người đã ACK và IC phân công | Theo điều phối | Không đổi responder incident chỉ do hết override |

Cần phân biệt **người hiện trực thay** với **backup được dùng khi primary không ACK**. Nếu Chi chuyển từ backup lên primary, phải đặt backup khác hoặc áp dụng một cơ chế đã được phê duyệt để không mất lớp dự phòng.

### 7.3. Nên dùng override hay sửa vòng trực?

- **Override:** thay một khoảng ngắn hoặc trường hợp ngoại lệ; có thời điểm kết thúc rõ, không thay cấu trúc rotation gốc.
- **Swap:** trao đổi trách nhiệm giữa các khoảng cụ thể; hai bên đều phải xác nhận.
- **Sửa rotation:** thay đổi quy luật dài hạn, đội hình hoặc chu kỳ; cần đánh giá ảnh hưởng nhiều tuần và truyền thông đến toàn đội.
- **Đổi service ownership:** ngoài lịch trực còn phải thay catalog, routing, runbook, quyền và các liên kết vận hành.

Mọi thay đổi cần có **nguồn lịch duy nhất**. Đừng duy trì một bảng bên ngoài và lịch paging độc lập mà không đồng bộ, vì hai hệ thống có thể đưa ra kết quả khác nhau đúng lúc Sev1.

## 8. Thay đổi lịch khẩn cấp khi người trực không thể đáp ứng

Tình huống khẩn cấp có thể gồm ốm đột ngột, mất điện thoại, mất mạng, bị khóa MFA, sự cố đồng thời hoặc người trực kiệt sức sau incident kéo dài.

### 8.1. Quy trình khẩn cấp an toàn

1. **Phát hiện sự thiếu khả dụng:** người trực báo trước nếu có thể; nếu đang có page không ACK, escalation tự động phải tiếp tục theo policy.
2. **Giữ trách nhiệm ứng phó:** backup hoặc tuyến cuối được gọi và **xác nhận tiếp nhận**; với incident mở, IC quyết định thay người xử lý.
3. **Chỉ định người thay đủ điều kiện:** có quyền, năng lực, công cụ và không tạo khoảng trống backup.
4. **Áp dụng emergency override có mốc bắt đầu/kết thúc**, ghi lý do vận hành cần thiết, người phê duyệt theo chính sách và người thực hiện.
5. **Xác nhận hiệu lực ngay:** resolver chọn đúng primary/backup, người thay nhận được thông báo và có thể ACK.
6. **Thông báo đội liên quan và cập nhật bàn giao:** alert mới, incident đang chạy, việc rủi ro cao và mốc tiếp theo.
7. **Rà soát sau khi ổn định:** chuẩn hóa ghi nhận, sửa thông tin thiết bị/quyền, điều chỉnh lịch nghỉ nếu cần, rút kinh nghiệm bằng cách không đổ lỗi.

Không áp đặt cho người vừa báo không đủ điều kiện sức khỏe phải tiếp tục trực “cho đến khi tìm được người”. Đội cần có phương án dự phòng về staffing và quản lý khối lượng để xử lý trường hợp này.

### 8.2. Sự cố không có primary và backup hợp lệ

Khi hai người dự kiến đều không khả dụng, một alert critical đang ở tình trạng **chưa có người nhận hợp lệ** cho đến khi một responder được xác nhận. Không xem việc gửi email cho quản lý là giải quyết xong. Cần dùng **tuyến intake/đội phản hồi khẩn cấp có người trực**, tiếp tục leo thang và công bố ai chịu trách nhiệm tạm thời theo policy.

Nếu không đủ người đủ năng lực để hỗ trợ 24×7, đây là **rủi ro hệ thống** cần báo người sở hữu dịch vụ/quản lý vận hành để lựa chọn biện pháp phù hợp với cam kết, không che bằng lịch có tên người không thực sự sẵn sàng.

## 9. Thay đổi nhân sự, quyền và service ownership

### 9.1. Onboarding người mới vào rotation

Trước khi cho kỹ sư mới trực độc lập:

- Hiểu kiến trúc dịch vụ, phụ thuộc, SLI/SLO và severity policy.
- Có quyền đọc monitoring/log/trace, runbook, service catalog và các công cụ incident cần thiết.
- Biết ranh giới quyền thao tác, quy trình phê duyệt, rollback và tuyến SME.
- Đã tham gia shadow/paired rotation hoặc diễn tập theo chương trình của đội.
- Đã xác minh contact methods, pager, MFA, thiết bị và kênh dự phòng.
- Đã qua bài thử **page → ACK → triage → escalation → handover** phù hợp phạm vi.
- Có backup và mentor trong ca đầu nếu chính sách yêu cầu.

Không dùng quyền truy cập production rộng để bù việc chưa có chương trình đào tạo; quyền phải đủ nhiệm vụ và có kiểm soát.

### 9.2. Offboarding và chuyển đội

Khi người trực rời đội hoặc chấm dứt vai trò:

1. Xác định ca đang diễn ra và ca tương lai có tên người đó.
2. Bố trí người thay đủ điều kiện, backup và lịch có hiệu lực; xác minh không còn lỗ hổng.
3. Chuyển giao incident/ticket/việc mở với người nhận xác nhận.
4. Loại khỏi routing/schedule và các danh sách liên hệ vận hành tương ứng.
5. Thu hồi quyền truy cập theo quy trình Identity/Security; xử lý thiết bị/kênh xác thực theo chính sách.
6. Kiểm tra route test và danh bạ khẩn cấp không trỏ người đã rời vai trò.
7. Áp dụng chính sách bảo vệ, lưu giữ và xóa thông tin liên hệ cá nhân phù hợp.

**Không để hệ thống pager phụ thuộc tài khoản của người đã offboard** hoặc API token cá nhân không có chủ sở hữu; tích hợp cần dùng cơ chế danh tính dịch vụ được phê duyệt.

### 9.3. Đổi owner của toàn bộ dịch vụ

Đổi người trực trong một team là việc khác với đổi **đội chịu trách nhiệm**. Khi Payment API chuyển từ đội cũ sang đội mới, phải kiểm tra:

| Thành phần | Yêu cầu |
| --- | --- |
| Service catalog | Owner mới, đầu mối phụ thuộc, phạm vi môi trường được ghi rõ |
| Alert routing | Rule chọn đúng đội mới; không còn điều kiện gắn cứng tên đội cũ |
| Schedule/escalation | Primary, backup, tuyến cuối của đội mới đủ người và được thử |
| Runbook/monitoring | Dashboard, alert IDs, trạng thái và thao tác an toàn có thể truy cập |
| Production access | Cấp/thu hồi quyền theo vai trò và thời điểm hiệu lực |
| Incident/ticket đang mở | Có handover rõ ai tiếp tục, ai là IC, ai cập nhật |
| Contact/call tree | Kênh và đầu mối khẩn cấp phù hợp, được xác minh |
| Cutover/rollback | Mốc có timezone, tiêu chí thành công và fallback có người trực |

Không nên đổi catalog ngay rồi “hy vọng lịch đội mới tự nhận”. Một **đợt chuyển owner** cần kế hoạch cutover và test end-to-end.

## 10. Trạng thái hiệu lực và đồng bộ giữa các hệ thống

Trong thực tế có thể có **HR/calendar**, **công cụ quản lý lịch**, **pager provider**, **alert router**, **service catalog** và **incident system**. Khi thay đổi, các hệ thống có thể đồng bộ chậm hoặc dùng cache.

### 10.1. Nguồn sự thật và luồng đồng bộ

~~~mermaid
flowchart LR
    R["Yêu cầu thay đổi + approval"] --> S["Nguồn lịch trực chính thức"]
    S --> P["Paging schedule / override resolver"]
    C["Service catalog / routing policy"] --> P
    I["Contact profile đã xác minh"] --> P
    P --> A["Alert mới: chọn người trực tại mốc hiệu lực"]
    P --> T["Test route + ACK"]
    A --> L["Audit / incident response"]
    T --> L
~~~

**Đồng bộ chỉ là thành công khi kết quả quan sát đúng.** Một API trả HTTP 200 cho lệnh cập nhật không bảo đảm cache của routing đã thay đổi hoặc provider đã nhận hồ sơ liên hệ mới.

### 10.2. Chỉ số thời điểm dễ gây hiểu nhầm

- **Request time:** lúc yêu cầu đổi ca được gửi.
- **Approval time:** lúc người có thẩm quyền chấp thuận.
- **Configuration updated time:** lúc công cụ ghi lịch/override mới.
- **Effective time:** lúc người mới thực sự chịu trách nhiệm theo lịch.
- **Notification event time:** alert tạo/sent trước hay sau mốc hiệu lực.
- **ACK time:** người được chọn thực sự nhận trách nhiệm.

Nếu alert được tạo lúc 08:59, nhưng provider gửi lại vào 09:01 khi đổi ca ở 09:00, không được suy luận rằng đó chắc chắn là alert mới thuộc ca sau. Cần đọc ID, mốc phát page và trạng thái incident để phân biệt retry với sự kiện mới. **Tuyến nhận alert mới** và **responder của incident đang chạy** được quyết định theo hai cơ chế khác nhau.

### 10.3. Khi update đã lưu nhưng hệ thống paging chưa đồng bộ

- Đừng công bố “đã đổi ca hoàn tất” chỉ dựa trên giao diện lịch.
- Kiểm tra schedule resolver/preview tại ba mốc **trước, trong và sau** override.
- Xác nhận alert route đúng từ policy tới schedule; nếu khả thi, thử notification có kiểm soát.
- Nếu tích hợp lỗi, **giữ một tuyến được xác minh có người nhận** và ghi rõ fallback/owner tạm.
- Nếu cần rollback, khôi phục cấu hình hợp lệ đã kiểm chứng, kiểm tra lại hiện trạng; tránh rollback về người đã nghỉ hoặc không còn quyền.
- Tạo ticket xử lý độ trễ đồng bộ, kiểm tra tích hợp/credential/caching theo quyền hạn.

Không nên sửa thủ công nhiều nơi để “chữa cháy” mà không ghi lại, vì sau khi đồng bộ hoàn tất dữ liệu có thể bị ghi đè và đảo ngược ngoài dự tính.

## 11. Mẫu thay đổi lịch trực và liên hệ

### 11.1. Biểu mẫu yêu cầu thay đổi (dữ liệu giả định)

~~~yaml
# PSEUDO-DATA: bản ghi change minh họa, không phải cấu hình chạy trực tiếp.
change_id: "ONCALL-CHG-2026-042"
change_type: temporary_primary_override
service_id: payment-api
environment: prod
team: core-payment

window:
  start: "2026-12-04T18:00:00+07:00"
  end: "2026-12-04T22:00:00+07:00"
  time_zone: Asia/Ho_Chi_Minh

before:
  primary: engineer-an
  backup: engineer-chi

after:
  primary: engineer-chi
  backup: engineer-binh

request:
  requested_by: engineer-an
  replacement_accepted_by: [engineer-chi, engineer-binh]
  approval_role: core-payment-oncall-lead
  approved: true
  reason_category: planned_unavailability

validation:
  coverage_no_gaps: true
  primary_backup_distinct: true
  responders_capable_and_authorized: true
  schedule_resolution_checked: true
  test_notification_ack_checked: true
  after_override_reverts_as_expected: true

communication:
  handover_required: true
  active_incident_owner_changed: false
  notify: [core-payment-oncall, incident-intake]

audit:
  keep_previous_and_new_assignment: true
  keep_timestamp_and_approver: true
  retain_test_evidence_in_approved_system: true
~~~

Tên `engineer-an`, `engineer-chi` và `engineer-binh` là **định danh giả định**. Hồ sơ thay đổi không cần ghi số điện thoại riêng; hệ thống paging tự tra phương thức liên hệ của người đó từ nơi có quyền truy cập thích hợp.

### 11.2. Mẫu đề nghị bằng Markdown

~~~markdown
# ON-CALL CHANGE REQUEST — <change ID>

- Service / environment / team:
- Loại: override / swap / rotation / contact / owner migration / emergency
- Phạm vi primary/backup và tuyến escalation liên quan:
- Hiệu lực: <YYYY-MM-DD HH:mm UTC offset> → <YYYY-MM-DD HH:mm UTC offset>
- Người trực trước / sau (theo định danh chính thức):
- Lý do vận hành phù hợp; độ khẩn cấp:
- Trạng thái xác nhận của người thay:
- Kiểm tra coverage: primary, backup, ca trùng, kỹ năng, quyền:
- Incident/rủi ro/công việc đang mở cần bàn giao:
- Người chấp thuận và thời điểm chấp thuận:
- Link thay đổi trong hệ thống chính thức:
- Kết quả kiểm tra lịch trước/trong/sau:
- Kết quả test notification/ACK hoặc lý do chưa test:
- Kênh liên lạc dự phòng và người chịu trách nhiệm nếu test lỗi:
- Xác nhận người nhận và thời điểm:
- Kế hoạch rollback/hết hiệu lực:
- Kết quả kiểm tra sau đổi và trạng thái đóng change:
~~~

### 11.3. Mẫu xác nhận nhận thay ca

> **Xác nhận ONCALL-CHG-2026-042 – Payment API production.** Tôi nhận primary từ **18:00 đến 22:00 ICT ngày 04/12/2026**, đã kiểm tra thiết bị paging, quyền dashboard, runbook và lịch có hiệu lực. Backup trong khoảng này là Bình, đã xác nhận. Tôi nhận các alert mới thuộc khung giờ này; các incident đang mở vẫn theo phân công IC cho đến khi có handover riêng. Nếu mất khả năng nhận page, tôi sẽ kích hoạt tuyến backup ngay theo policy.

Thông điệp xác nhận chỉ nên chứa **thông tin cần thiết về trách nhiệm**, không yêu cầu công khai số điện thoại cá nhân.

## 12. Case study: đổi ca sát mốc có Sev1 đang mở

**Bối cảnh giả định:** Core Payment vận hành Payment API 24×7. Ca cũ kết thúc **09:00 ICT**, primary **An**, backup **Chi**. Ca mới có primary **Bình**, backup **Dũng**. Một Sev1 đang diễn ra do tỷ lệ thanh toán thành công suy giảm; **Hà là IC**, còn **An đang là technical lead**. Người phụ trách lịch vừa nhận được đề nghị An phải rời ca đúng 09:00.

### 12.1. Dòng thời gian

| Giờ ICT | Diễn biến | Quyết định/kiểm tra |
| --- | --- | --- |
| **08:40** | An thông báo không thể tiếp tục sau 09:00 | Xác minh Bình/Dũng sẵn sàng, đủ quyền và có kênh hoạt động |
| **08:45** | Schedule owner kiểm tra lịch tương lai và phê duyệt đúng người nhận | Không để primary/backup trùng; rà soát người đang tham gia incident |
| **08:50** | Kiểm tra resolver tại 08:59/09:00/09:01 và contact profile | Bảo đảm alert mới sẽ đi đúng người |
| **08:53** | IC Hà yêu cầu An bàn giao trạng thái kỹ thuật | Mô tả SLI, hành động, feature flag, rủi ro dữ liệu, giả thuyết |
| **08:57** | Bình xác nhận đã nhận nội dung kỹ thuật; Dũng xác nhận backup | Đủ điều kiện nhận alert mới, tiếp tục theo dõi incident theo phân vai |
| **09:00** | Lịch ca mới có hiệu lực, Bình nhận alert mới | Pager routing đúng người, change có bằng chứng |
| **09:02** | Hà công bố technical lead chuyển từ An sang Bình, sau khi Bình ACK nhận nhiệm vụ | **Chuyển vai trò incident riêng**; không chỉ dựa thay lịch |
| **09:08** | Tỷ lệ lỗi giảm sau workaround, nhưng backlog giao dịch vẫn tồn | Chưa đóng incident khi chưa xác minh dữ liệu |
| **09:15** | Bình và SME cập nhật tiến độ, kế hoạch đối soát | IC giữ nhịp truyền thông, owner phần tồn rõ |

Nếu alert Sev1 mới được tạo lúc **09:01**, phải đến Bình theo lịch hiệu lực; nếu là retry của alert 08:58, người xử lý thực tế phụ thuộc trạng thái ACK/incident đã có. Không được máy móc chuyển mọi notification tới An hoặc Bình mà thiếu kiểm tra ID và trách nhiệm hiện hữu.

### 12.2. Nhánh A: Bình chưa đủ quyền production

Không thể coi thay lịch là thành công. Nhóm phải bố trí một responder đủ quyền hoặc hình thức trực có giám sát đã được chấp thuận, ghi rõ ai giữ technical lead, ai nhận pager, ai có quyền thao tác và tuyến phê duyệt khi cần. Bình không được mượn tài khoản An để rollback.

### 12.3. Nhánh B: Chi cũng bị xếp ca primary khác

Schedule owner phải kiểm tra tải và **backup của ca mới**. Không dùng một người trong hai vai trò quan trọng nếu không thể duy trì đáp ứng. Điều chỉnh người hỗ trợ hoặc kích hoạt tuyến dự phòng; thử lại resolver trước khi coi change đã hoàn tất.

### 12.4. Nhánh C: điện thoại của Bình bị mất lúc 08:58

Bình báo không thể nhận page; vô hiệu hóa kênh/phiên rủi ro theo chính sách bảo mật. Nhóm kích hoạt người thay đủ điều kiện hoặc kênh độc lập, cập nhật emergency override và xác nhận có người thật nhận trách nhiệm. Không chỉ nhắn “cố dùng máy khác” mà không kiểm tra.

### 12.5. Nhánh D: lịch đúng nhưng page vẫn đến An

Phải kiểm tra routing policy, schedule reference, override, cache/synchronization, notification retry và thời điểm alert. Tạm sử dụng tuyến được xác minh, ghi sai lệch, sửa nguyên nhân và test end-to-end. **Không chỉ xóa An khỏi mọi lịch** khi người đó còn có thể là technical lead của incident cũ.

Tình huống và mốc thời gian là **dữ liệu minh họa**, không mô tả hệ thống thực.

## 13. Thử nghiệm thay đổi lịch và contact end-to-end

### 13.1. Mô phỏng trước, gửi thử có kiểm soát sau

**Kiểm thử logic:** sử dụng lịch và mốc thời gian giả để xác nhận primary/backup, route, override và điểm hết hạn. Không phát page thật.

**Kiểm thử end-to-end:** dùng chức năng test notification hoặc luồng thử được đánh dấu, có sự đồng ý của người tham gia. Theo dõi từ alert/router tới schedule, contact method, kênh gửi và **ACK hợp lệ**. Kiểm tra fallback nhưng tránh đánh thức sai người hoặc tạo tải sản xuất không cần thiết.

### 13.2. Ma trận kiểm thử

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **C01** | Override đổi primary trong khung giờ cụ thể | Trước/during/sau mốc có đúng người và backup |
| **C02** | Override hết hạn | Tự trở về rotation hợp lệ, không kéo dài ngoài ý muốn |
| **C03** | Swap hai ca giữa hai người | Cả hai ca được cập nhật, không gây xung đột hay trùng người |
| **C04** | Primary và backup vô tình là cùng một người | Validation chặn hoặc yêu cầu phương án thay thế |
| **C05** | Người thay không đủ quyền production | Không phê duyệt trực độc lập; bố trí người đủ điều kiện |
| **C06** | Người nhận chưa xác nhận thay ca | Yêu cầu chưa được coi là hoàn tất, có owner giữ coverage |
| **C07** | Đổi số điện thoại và thiết bị push | Kênh mới được xác minh; contact cũ được xử lý an toàn |
| **C08** | Mất điện thoại khi đang trực | Emergency coverage kích hoạt, tài khoản/thiết bị cũ bị xử lý theo security |
| **C09** | Người trực nghỉ đột xuất, backup nhận tạm | Có ACK thực tế và override có mốc hiệu lực/expiry |
| **C10** | Alert phát ngay sát lúc đổi ca | Có quy tắc xác định người nhận cho alert mới và incident cũ |
| **C11** | Lịch đã đổi nhưng router vẫn cache schedule cũ | Phát hiện sai lệch, dùng fallback, sửa và kiểm tra lại |
| **C12** | Provider paging không gửi được notification | Kênh độc lập/fallback có người nhận, không chỉ báo “sent” |
| **C13** | Ca qua hai timezone có DST | Không có giờ trống/lặp không chủ ý; timestamp được giải quyết đúng |
| **C14** | Person rời đội nhưng còn trong tuyến cuối | Cập nhật schedule/contact/access và kiểm tra không còn route tới người đó |
| **C15** | Chuyển service ownership sang đội mới | Catalog, policy, lịch, quyền, runbook và handover đều khớp |
| **C16** | Hai Sev1 đang mở lúc chuyển ca | IC và technical responder có xác nhận bàn giao riêng; không mất owner |
| **C17** | Contact profile thay đổi nhưng chưa test | Change chưa được đánh dấu fully verified; có phương án giám sát/fallback |
| **C18** | Retry notification cũ sau mốc đổi ca | Không nhầm sự kiện cũ thành alert mới, timeline vẫn đầy đủ |
| **C19** | Danh bạ khẩn cấp bị mất quyền truy cập | Người đúng vai trò dùng được kênh dự phòng, không lộ dữ liệu |
| **C20** | Thực hiện rollback lịch sai | Khôi phục coverage tới người thực sự sẵn sàng; test lại |

### 13.3. Lưu bằng chứng thế nào?

Một thay đổi đạt cần có:

- Change ID, service/team/môi trường, mốc có timezone, loại thay đổi và phạm vi.
- Người trước/sau, primary/backup/tuyến cuối và trạng thái đồng ý/approval.
- Bằng chứng kiểm tra coverage/năng lực/quyền.
- ID bản cấu hình/override trong hệ thống chính thức và phiên bản liên quan.
- Kết quả resolver ở **trước, trong, sau** thời điểm hiệu lực.
- Test notification/ACK nếu thực hiện; người thử, thời gian, kết quả và dấu hiệu không thành công.
- Link handover và ownership incident đang mở nếu có.
- Kết quả theo dõi sau đổi, phương án fallback/rollback và người đóng change.

Chỉ lưu thông tin liên hệ thô trong hệ thống có quyền thích hợp. Báo cáo test có thể dùng **ID kênh, trạng thái delivered/ACK và thời gian**, không cần lộ số điện thoại.

## 14. Theo dõi sức khỏe lịch và kênh liên hệ

Đừng chỉ chờ incident mới kiểm tra kênh trực. Có thể chủ động phát hiện:

- **Khoảng hở lịch:** không có primary/backup hợp lệ ở thời điểm cam kết.
- **Coverage không đủ năng lực:** người mới chưa qua kiểm tra hoặc quyền truy cập đã hết.
- **Contact chưa xác minh:** thiếu phương thức cần thiết, test lỗi hoặc tài khoản đăng xuất.
- **Thay đổi chưa phê duyệt:** override được tạo mà thiếu xác nhận người nhận hoặc không rõ mốc hết hạn.
- **Lệch giữa catalog/routing/schedule:** đội hoặc tham chiếu lịch không còn tồn tại.
- **Chờ đồng bộ kéo dài:** cập nhật đã lưu nhưng resolver chưa chọn lịch mới.
- **Tỷ lệ chuyển cấp do no-ACK tăng:** có thể do contact lỗi, người trực quá tải, thiết bị hỏng hoặc alert nhiễu.
- **Emergency override lặp lại:** cần xem lại staffing, khối lượng ca và phương án dự phòng.
- **Contact/danh bạ đã lỗi thời:** nhân sự rời đội hoặc kênh chưa được kiểm tra trong chu kỳ được quy định.

### 14.1. Chỉ số tham khảo

| Chỉ số | Cách đo | Hành động khi xấu |
| --- | --- | --- |
| **Coverage health** | Phút trong khung hỗ trợ có primary/backup hợp lệ / tổng phút cam kết | Sửa rotation/override, bố trí dự phòng |
| **Schedule-change verification rate** | Thay đổi cần test có bằng chứng test đạt / tổng thay đổi thuộc phạm vi | Bổ sung kiểm soát trước khi đóng change |
| **Contact verification freshness** | Tỷ lệ responder có kênh được xác minh trong thời hạn chính sách | Chạy test có kiểm soát, xử lý thiết bị hoặc hồ sơ cũ |
| **First-correct-recipient rate** | Page đến đúng người hiện trực ngay lần đầu / số page được đánh giá | Kiểm tra routing, lịch, cache, timezone |
| **Wrong-recipient pages** | Số page tới người không có trách nhiệm ở mốc phát sinh | Rà soát override, swap, retry và ownership |
| **Change propagation latency** | Thời gian từ cập nhật được chấp thuận/lưu đến khi resolver phản ánh đúng | Kiểm tra tích hợp và cache |
| **No-ACK escalation rate** | Tỷ lệ page phải gọi backup/tuyến cuối | Đánh giá tải, contact và khả năng nhận page |
| **Emergency replacement rate** | Tỷ lệ ca thay khẩn cấp theo kỳ | Xem staffing, nghỉ ngơi, lịch và công cụ |
| **Handover acknowledgment** | Tỷ lệ ca đổi có người nhận xác nhận trong khung quy định | Sửa yêu cầu bàn giao và thông báo |
| **Aging overrides** | Override quá hạn, thiếu owner hoặc chưa được rà soát | Dọn cấu hình cũ và phục hồi policy |

Ví dụ:

~~~text
Coverage health (%) =
    Tổng phút có đủ primary và backup hợp lệ trong giờ cam kết
    ---------------------------------------------------------- × 100
                  Tổng phút hỗ trợ đã cam kết

Schedule-change verification rate (%) =
    Số thay đổi thuộc phạm vi có bằng chứng kiểm thử đạt
    --------------------------------------------------- × 100
            Tổng số thay đổi cần kiểm thử theo policy
~~~

**Cần định nghĩa mẫu số rõ**: không bỏ qua ca nghỉ lễ, đêm hoặc thay đổi khẩn cấp chỉ vì khó kiểm tra. Đồng thời không đánh giá cá nhân chỉ dựa vào tần suất đổi ca; nhu cầu nghỉ, bệnh, tải trực và chất lượng công cụ là yếu tố hệ thống.

### 14.2. Postmortem không đổ lỗi khi lịch/liên hệ gây chậm phản hồi

Sau một incident bị page nhầm hoặc không ai ACK, nên hỏi:

- Quy tắc routing, catalog và schedule đã chọn ai theo timestamp thực tế?
- Mốc hiệu lực/UTC offset/override có rõ và chính xác không?
- Người thay đã xác nhận có quyền và thiết bị hoạt động chưa?
- Có kiểm thử ở ranh giới ca và kiểm tra cache sau cập nhật không?
- Provider báo gửi thành công nhưng người trực có thật sự nhận không?
- Backup/tuyến cuối có được kích hoạt, ACK và bàn giao rõ không?
- Đổi liên hệ đã được xác thực và kiểm tra kênh dự phòng chưa?
- Có phải quá tải pager hoặc thiếu người khiến người trực không thể theo dõi?
- Những test/alert về chính hệ thống trực nào có thể phát hiện lỗi sớm hơn?

Đầu ra phải là **hành động có owner, hạn và tiêu chí hoàn thành**, ví dụ sửa policy, bổ sung validator, tự động cảnh báo coverage gap, cải thiện quy trình contact hoặc diễn tập emergency replacement. Không dùng postmortem để quy lỗi cho người bị mất thiết bị hay phải nghỉ đột xuất.

## 15. Bài thực hành tổng hợp

### 15.1. Bối cảnh

Đội Core Payment có lịch trực cố định cho Payment API production: **An primary và Chi backup** trong khung 18:00–22:00 thứ sáu; **Bình primary và Dũng backup** từ 22:00 về sau. An thông báo có việc không thể trực từ 19:00 đến 22:00. Chi đồng ý nhận primary trong khoảng đó, nhưng không thể cùng làm backup. Đồng thời:

- Một Sev2 đang mở; IC hiện tại là Hà, technical responder là An.
- Chi vừa đổi thiết bị, ứng dụng paging chưa được test nhận notification.
- Bình có lịch của dịch vụ critical khác từ 20:00 đến 21:00.
- Dũng có đủ quyền và có thể thay backup nếu đã xác nhận.
- Hệ thống lịch và router có thể đồng bộ chậm.

### 15.2. Câu hỏi

1. Từ **19:00–22:00**, primary và backup nên được xếp như thế nào?
2. Ai cần xác nhận thay ca và ai có quyền phê duyệt?
3. Điều gì phải kiểm tra với contact profile của Chi trước khi giao primary?
4. Những thời điểm nào cần test schedule resolver?
5. Sev2 đang mở có tự chuyển technical responder từ An sang Chi không?
6. Nếu router vẫn page An lúc 19:05, phải làm gì để bảo đảm có người xử lý?
7. Nếu Chi mất điện thoại lúc 20:30, quy trình emergency replacement cần những bước nào?
8. Thông tin gì được lưu trong change record mà không làm lộ dữ liệu cá nhân?

### 15.3. Gợi ý đáp án

**1.** Chi có thể là primary 19:00–22:00 **chỉ khi contact hoạt động và đủ quyền**. Chọn backup **khác Chi**, chẳng hạn Dũng nếu xác nhận sẵn sàng và không bị xếp chồng trách nhiệm không khả thi. Bình có xung đột 20:00–21:00 nên cần xem xét rất thận trọng thay vì mặc định giao backup.

**2.** An đề nghị, Chi và người nhận backup xác nhận, schedule owner hoặc vai trò được ủy quyền kiểm tra/phê duyệt. Nếu dùng emergency override cần ghi loại ngoại lệ và cơ chế rà soát sau.

**3.** Kiểm tra thiết bị mới, MFA/SSO, push, SMS/voice theo policy, kênh fallback và ACK bằng test có kiểm soát. Nếu chưa thể xác minh, không giao Chi trực độc lập; cần người đủ điều kiện thay.

**4.** Kiểm tra ít nhất trước **19:00**, trong **19:00–22:00**, sau **22:00**; thêm mốc 20:00/21:00 nếu có điều chỉnh backup theo xung đột. Dùng timestamp có timezone và xác minh cả router/pager thực tế.

**5.** Không. Phân công responder của incident đang mở cần **IC Hà điều phối và người nhận nhiệm vụ xác nhận**. Việc đổi người nhận alert mới không mặc nhiên chuyển technical lead.

**6.** Kiểm tra nguồn lịch/override, tham chiếu policy, cache và mốc alert; tạm dùng tuyến được xác minh có responder nhận, test lại khi sửa. Ghi sự cố routing, không âm thầm bỏ qua page.

**7.** Chi báo không khả dụng, xử lý thiết bị mất theo Security, gọi backup/tuyến cuối và cập nhật emergency override có người đủ năng lực. Xác nhận notification/ACK thực tế, bàn giao incident và ghi log trước khi đóng thay đổi.

**8.** Lưu change ID, định danh vai trò, mốc thời gian, người xác nhận/phê duyệt, coverage checks, test status và liên kết ticket. Không đưa số điện thoại riêng, OTP, token, địa chỉ nhà hoặc bí mật vào bản công khai.

### 15.4. Tiêu chí đánh giá đạt

Một bài làm đạt cần chứng minh:

- Không tạo **khoảng trống primary hoặc backup** trong giờ cam kết.
- Người nhận có **quyền, kỹ năng, kênh liên hệ được kiểm chứng và xác nhận trách nhiệm**.
- Đúng nguồn lịch, mốc hiệu lực và kiểm tra ở các điểm ranh giới.
- Phân biệt việc **đổi người nhận page** với **bàn giao incident đang mở**.
- Có phương án khi provider/thiết bị lỗi và khi thay đổi chưa đồng bộ.
- Có audit, khả năng trở về cấu hình hợp lệ và bảo vệ dữ liệu cá nhân.
- Không tự ý thao tác production vượt quyền và không đóng incident chỉ vì đã đổi ca.

## 16. Checklist trước khi đóng một thay đổi

### Yêu cầu và xét duyệt

- [ ] Có change ID, loại thay đổi, service/team, vai trò, mốc bắt đầu/kết thúc với timezone.
- [ ] Người thay và người nhận backup đã xác nhận; có người duyệt theo policy.
- [ ] Phạm vi ảnh hưởng alert routing, escalation, incident đang mở đã được rà soát.
- [ ] Đã kiểm tra lịch trùng, giờ nghỉ, ngày lễ và workload của người trực.
- [ ] Không có khoảng trống coverage hoặc người không đủ năng lực/quyền.

### Lịch và thông tin liên hệ

- [ ] Đã cập nhật **nguồn lịch chính thức**, không chỉ thông báo trong chat.
- [ ] Primary/backup đúng trước, trong và sau mốc override.
- [ ] Contact profile của người mới đã xác minh phương thức cần thiết.
- [ ] Kênh dự phòng hoạt động; không dựa độc nhất vào một thiết bị/provider chưa thử.
- [ ] Không lưu số điện thoại riêng, OTP hay token vào nơi không được phép.
- [ ] Đã kiểm tra router/pager đồng bộ và kết quả test notification/ACK nếu thuộc phạm vi.
- [ ] Nếu không đạt, đã rollback/fallback tới người sẵn sàng với trách nhiệm rõ ràng.

### Bàn giao và sau thay đổi

- [ ] Người nhận nắm snapshot hệ thống, rủi ro, việc mở và kênh escalation.
- [ ] Incident đang mở có IC/technical responder/communication owner rõ, bàn giao riêng nếu cần.
- [ ] Alert mới sau cutover được xác định là thuộc đúng người theo lịch.
- [ ] Có bằng chứng audit: ai đổi, ai duyệt, khi nào, đã test gì, kết quả ra sao.
- [ ] Override tạm có expiry và người kiểm tra sau khi hết hiệu lực.
- [ ] Các lỗi phát hiện có ticket và người chịu trách nhiệm sửa.
- [ ] Sau sự cố/diễn tập, cập nhật runbook và cải tiến theo postmortem không đổ lỗi.

## Tổng kết

Quản lý thay đổi lịch trực và thông tin liên hệ là bảo đảm **không có khoảng trống giữa hệ thống phát cảnh báo và con người có thể tiếp nhận trách nhiệm**. Lịch phải phản ánh **đúng primary/backup tại thời điểm có hiệu lực**; hồ sơ liên hệ phải có kênh **thực sự nhận và ACK được**; cả hai phải được duy trì với năng lực, quyền, backup và tuyến escalation phù hợp.

Quy trình tin cậy gồm **yêu cầu rõ → kiểm tra coverage và sẵn sàng → xác nhận/phê duyệt → cập nhật nguồn chính thức → kiểm thử trước/trong/sau mốc → bàn giao có xác nhận → lưu audit và theo dõi**. Khi có thay đổi khẩn cấp, cần ưu tiên khôi phục coverage có người nhận, rồi rà soát sau. Từ các sự cố page sai, no-ACK, override lỗi hoặc liên hệ không hoạt động, đội vận hành có thể cải tiến routing, runbook, lịch, quyền và diễn tập để duy trì Incident Command, giảm thiểu và xác minh khôi phục an toàn.
