# Thiết kế mục đích, mức độ ưu tiên và hành động từ thông báo

## Mục tiêu học tập

Sau bài này, người học có thể:

- Trả lời câu hỏi **“Vì sao phải gửi thông báo, gửi cho ai, khi nào và người nhận cần làm gì?”** trước khi gọi Android/iOS notification API.
- Phân biệt **thông báo trong ứng dụng (in-app)**, **local notification**, **remote push**, email/SMS và trạng thái nghiệp vụ trong database.
- Xây dựng **notification taxonomy** theo mục đích: cảnh báo có hành động, nhắc việc, kết quả giao dịch, trạng thái đồng bộ và nội dung tùy chọn.
- Phân biệt **mức độ nghiêm trọng của sự kiện, mức độ cần ngắt quãng người dùng, mức ưu tiên hiển thị và ưu tiên vận chuyển** trên Android, iOS, FCM/APNs.
- Thiết kế **Android notification channels**, xử lý runtime permission, actions, grouping và deep links mà vẫn tôn trọng thiết lập của người dùng.
- Chọn **iOS interruption level** (passive, active, timeSensitive, critical) theo ý nghĩa thực, biết điều kiện entitlement và quyền kiểm soát Focus của người dùng.
- Gắn actions như **Mở phiếu, Nhắc lại, Đánh dấu đã xem** với các command có **ủy quyền, idempotency, chống thao tác trùng và xử lý offline**.
- Hạn chế thông báo thừa bằng **quiet hours, deduplication, cooldown, batch/digest, preference, TTL, collapse và kiểm tra tính còn hiệu lực**.
- Bảo vệ nội dung trên **lock screen**, tránh phát tán dữ liệu nhạy cảm qua payload, logs hoặc notification history.
- Kiểm thử trải nghiệm nhận/nhấn notification qua **foreground, background, app terminated, chưa đăng nhập, mất mạng, quyền bị tắt, nhiều thiết bị**, không coi push delivery là bảo đảm tuyệt đối.

## 1. Tình huống xuyên suốt: thông báo trong ứng dụng Field Inspection

Trong phạm vi học phần **MOBILE_APPLICATION_DEVELOPMENT**, ta xây ứng dụng Android/iOS cho kỹ thuật viên kiểm tra thiết bị. Ứng dụng quản lý phiếu, hỗ trợ lưu ngoại tuyến, đồng bộ khi có mạng, mở camera/vị trí theo quyền và nhận sự kiện từ backend.

Các mã, người dùng, thời điểm và SLA sau là **dữ liệu tình huống giả định**, không biểu thị sự cố ngoài đời hoặc yêu cầu của một tổ chức thực.

| Sự kiện | Dữ kiện giả định | Mong muốn |
| --- | --- | --- |
| EV-01 | Phiếu **INSP-204**, thiết bị EQ-204, đến hạn sau 24 giờ | Nhắc người được phân công |
| EV-02 | Phiếu **INSP-204** được người quản lý gán lại | Người nhận mới biết việc |
| EV-03 | Cảm biến thiết bị **EQ-710** báo vượt ngưỡng do hệ thống xác minh | Người trực ca cần xử lý sớm |
| EV-04 | Người dùng vừa lưu phiếu offline thành công | Phản hồi trong màn hình, không cần làm phiền bằng push |
| EV-05 | Đồng bộ ảnh của INSP-204 thất bại, vẫn có bản sao local | Báo trong app; chỉ thông báo chủ động khi user thực sự cần can thiệp |
| EV-06 | Báo cáo tuần đã hoàn thành | Có thể gộp vào bản tổng hợp tùy chọn |

**Business policy ví dụ:** EV-03 chỉ được coi là cần người trực ca xử lý sớm nếu backend đã xác minh điều kiện, người nhận đang được phân công trực và sự kiện còn hiệu lực. Việc đánh giá an toàn vận hành vẫn phải có **quy trình cảnh báo độc lập được tổ chức phê duyệt**, không dựa duy nhất vào push của điện thoại.

### 1.1. Tại sao không gửi tất cả dưới dạng “ưu tiên cao”?

Nếu mỗi thao tác lưu bản nháp, cập nhật tiến độ hoặc tin tổng hợp đều rung chuông, người dùng sẽ tắt quyền thông báo. Khi EV-03 thực sự quan trọng xuất hiện, ứng dụng mất một kênh liên lạc hữu ích. **Khẩn cấp chỉ có ý nghĩa khi có tiêu chí rõ và được dùng tiết chế**.

### 1.2. Một thông báo thành công phải dẫn đến kết quả

~~~text
Event: INSP-204 sắp tới hạn.
Audience: kỹ thuật viên đang được giao phiếu.
Purpose: nhắc hoàn thành kiểm tra.
Time: khi công việc còn cần làm.
Visible content: "Phiếu INSP-204 cần kiểm tra trong hôm nay."
Primary action: "Mở phiếu".
Secondary action: "Nhắc sau" nếu sản phẩm có snooze.
On tap: xác thực phiên đăng nhập, tải phiếu mới nhất,
        mở đúng route, xử lý nếu phiếu đã hoàn tất/thu hồi quyền.
Measurement: tỷ lệ mở/hoàn thành hợp lệ, không chỉ tỷ lệ gửi.
~~~

**Không kết luận thành công chỉ từ FCM/APNs đã nhận payload.** Người dùng có thể tắt thông báo, thiết bị không nhận, phiếu đã bị xử lý trên thiết bị khác, hoặc action bị từ chối do quyền.

### 1.3. Tiêu chí nghiệm thu xuyên suốt

1. EV-04 hiển thị **“Đã lưu trên thiết bị, chờ đồng bộ”** trong ứng dụng, không tạo push gây nhiễu.
2. EV-01 chỉ gửi cho **người đang được phân công và đã đồng ý loại nhắc phù hợp**, tránh nhắc lại phiếu đã hoàn thành.
3. EV-03 dùng mức ngắt quãng tương xứng, không tự yêu cầu iOS Critical Alert nếu không có entitlement được duyệt.
4. Chạm “Mở phiếu” từ màn khóa/terminated app đến đúng INSP-204 **sau khi xác thực và kiểm quyền**.
5. Chạm “Nhắc sau” hai lần hoặc trên hai thiết bị không tạo hai lịch nhắc không mong muốn.
6. Nếu user đã tắt channel/category hoặc OS từ chối quyền, app vẫn có **in-app inbox**/trạng thái dữ liệu nghiệp vụ.
7. Mọi payload chứa **ID tham chiếu và dữ liệu hiển thị tối thiểu**, không chứa token, nội dung bí mật hay quyền ủy nhiệm.

## 2. Thông báo là một phần của sản phẩm, không chỉ của SDK

### 2.1. Phân loại theo nơi hiển thị

| Hình thức | Lúc nào phù hợp? | Ví dụ |
| --- | --- | --- |
| **Inline feedback** | User đang ở đúng màn, kết quả trực tiếp từ thao tác | “Đã lưu bản nháp offline” |
| **In-app inbox/activity feed** | Nội dung cần xem lại, không nhất thiết làm phiền | Lịch sử giao việc |
| **Local notification** | Ứng dụng có đủ dữ liệu để lập lịch ngay trên thiết bị | Nhắc một mốc đã đăng ký |
| **Remote push** | Sự kiện từ backend/người khác/đồng bộ nhiều thiết bị | Phiếu mới được phân công |
| **Email/SMS/cuộc gọi** | Nghiệp vụ yêu cầu kênh khác, có consent/policy riêng | Quy trình escalation chính thức |

Không cố dùng push làm database: **thông báo có thể mất, trễ, bị gộp hoặc bị tắt**. Trạng thái chính thức phải nằm ở backend/repository và màn hình người dùng có thể truy vấn.

### 2.2. In-app inbox là điểm tựa bền vững

Nếu phiếu mới được giao vào lúc điện thoại tắt mạng, app có thể không nhận push ngay. Khi mở app:

~~~text
Authentication
 -> load assigned inspections / notification inbox
 -> reconcile versions
 -> show current data from repository
 -> not rely on last push payload as source of truth
~~~

Một inbox có pagination, read/unread, filter và retention policy giúp người dùng tìm lại thông tin ngay cả khi banner đã bị vuốt đi.

### 2.3. Local notification không thay remote event

App có thể lên lịch nhắc phiếu sau 24 giờ nếu mốc được biết. Nhưng nếu phiếu bị gán cho người khác hoặc hoàn tất trên web, lịch local có thể **trở nên lỗi thời**; phải có cơ chế hủy/cập nhật khi đồng bộ, và khi người dùng bấm vẫn kiểm trạng thái mới nhất.

### 2.4. Remote push không thay hành động người dùng

Thông báo “Có phiếu mới” không có quyền tự mở camera/GPS, ký biên bản hay sửa phiếu chỉ vì payload chứa `action=approve`. **User intent + authentication + authorization + command validation** là các bước độc lập.

## 3. Thiết kế từ “mục đích” thay vì từ mức âm thanh

### 3.1. Năm câu hỏi trước khi tạo notification type

1. **Sự kiện xảy ra điều gì?** Có ID/version/timestamp và nguồn đáng tin không?
2. **Ai có trách nhiệm biết?** Người được giao, người trực ca, admin, hay tất cả subscriber?
3. **Tại sao người đó phải biết lúc này?** Tránh lý do “backend đã gửi event nên phải thông báo”.
4. **Người dùng cần làm gì tiếp?** Đọc, mở phiếu, phản hồi, sửa lỗi hoặc không cần làm gì?
5. **Nếu họ không xem thì sao?** Không sao, trễ vài giờ, vi phạm SLA hay cần escalation được phê duyệt?

Nếu không trả lời được, nhiều khả năng nên dùng **in-app feed hoặc bản tổng hợp**, không đẩy banner gây gián đoạn.

### 3.2. Notification decision record (NDR)

~~~text
type: inspection_due
trigger: phiếu còn Open và đến hạn trong 24h
audience: assignee hiện hành, cùng tenant/team
purpose: nhắc hoàn thành việc được giao
businessSeverity: routine
interruption: normal
delivery: push optional + durable in-app inbox
action: open_inspection
entityId: INSP-204
dedupKey: inspection_due:INSP-204:2026-12-16
expiry: khi phiếu hoàn thành/đổi người hoặc quá hạn nội dung
preferences: operational_reminders
privacy: generic lock-screen preview
measurement: valid open, completion / user opt-out rate
~~~

**NDR** là cấu trúc thiết kế của bài học, không phải API framework. Có thể quản lý dưới dạng product spec/test fixture và version khi chính sách đổi.

### 3.3. Khi nào không gửi?

- Người dùng vừa nhìn thấy thông tin trên màn hình và đã xác nhận.
- Trạng thái vừa thay đổi nhiều lần trong vài giây, chỉ trạng thái cuối có ý nghĩa.
- Event không còn đúng (phiếu đã đóng hoặc người khác nhận).
- User từ chối loại thông báo có thể tùy chọn.
- Quiet hours/policy chặn nội dung không khẩn cấp.
- Thiết bị được đăng ký cho tài khoản đã logout hoặc bị thu hồi quyền.
- Không có action hữu ích và nội dung chỉ lặp lại một badge trong app.

### 3.4. Chọn mục đích từ bản chất sự kiện

| Loại | Cần người dùng biết ngay? | Kênh mặc định phù hợp |
| --- | --- | --- |
| Transaction confirmation khi user còn trên màn | Không | Inline |
| New assignment | Tùy giờ làm/độ gấp | Push bình thường + inbox |
| Scheduled due reminder | Trước deadline theo preference | Local/remote tùy source of truth |
| Verified operational incident | Có thể cần sớm | Push nổi bật tương xứng + escalation khác nếu được phê duyệt |
| Background sync status | Thường không | In-app state; chỉ alert khi cần user action |
| Product tips/marketing | Không khẩn cấp | Opt-in digest/low-interruption |

Không đưa marketing vào cùng channel với operational alert để “mượn” mức gây chú ý hoặc vượt lựa chọn của người dùng.

## 4. Bốn trục ưu tiên thường bị trộn lẫn

### 4.1. Đặt tên chính xác

| Trục | Do ai định nghĩa? | Ví dụ |
| --- | --- | --- |
| **Business severity** | Domain/product policy | informational, routine, urgent, safety-critical |
| **User interruption policy** | UX + lựa chọn user + OS | im lặng, thường, time sensitive |
| **Presentation importance/level** | Android channel / iOS interruption level | Android IMPORTANCE_HIGH; iOS active |
| **Transport delivery priority** | FCM/APNs gửi message | FCM normal/high; APNs priority headers |

**Một event business urgent không tự cấp entitlement iOS Critical.** **FCM high transport priority không tự biến một Android channel LOW thành heads-up.** **Đặt iOS timeSensitive không bảo đảm người dùng nhận hoặc đọc ngay**.

### 4.2. Ma trận định hướng UX

| Business event | Business urgency | User interruption đề xuất | Ghi chú |
| --- | --- | --- | --- |
| Save draft succeeded | Informational | Không OS notification | User vừa nhận inline feedback |
| Weekly report ready | Informational | Passive/digest | User có thể xem sau |
| Assigned a routine inspection | Routine | Normal/active | Tôn trọng giờ làm/notification preferences |
| Due in 24 hours | Routine + deadline | Normal/active | Group/dedup tránh nhắc quá nhiều |
| Device alert verified, needs operator now | Urgent, có trách nhiệm rõ | Cân nhắc nổi bật/timeSensitive khi đáp ứng điều kiện | Có ACK/escalation ngoài push |
| Verified immediate threat to life/safety | Safety critical | Theo hệ thống an toàn và entitlement được phê duyệt | Không tự bật iOS critical trong app thông thường |

### 4.3. Thứ tự ra quyết định

~~~mermaid
flowchart TD
    EV["Business event with id/version"] --> VALID{"Event còn hiệu lực và có authority?"}
    VALID -->|Không| DROP["Không gửi; lưu audit hợp lệ"]
    VALID -->|Có| AUD{"Người nhận đúng quyền/trách nhiệm?"}
    AUD -->|Không| DROP
    AUD -->|Có| NEED{"Có giá trị thông báo ngay?"}
    NEED -->|Không| INBOX["In-app inbox hoặc digest"]
    NEED -->|Có| PREF{"Preferences / quiet-hours cho phép?"}
    PREF -->|Không| DEFER["Delay/digest, trừ escalation chính thức"]
    PREF -->|Có| POLICY["Chọn channel/level và transport urgency"]
    POLICY --> SEND["Push/local notification + durable event"]
    SEND --> ACTION["User tap/action -> authZ, fetch current state"]
~~~

**OS và người dùng vẫn có quyền quyết định hiển thị cuối cùng**. NDR không phải công cụ “vượt” Focus, Do Not Disturb hay channel settings.

### 4.4. “High” không đồng nghĩa “bảo đảm phát”

Push được thiết kế **best effort** và chịu hạn chế pin, mạng, quyền, Focus, chính sách hệ điều hành, proxy/delegation, token hỏng, TTL và quota. Nếu quy trình vận hành đòi một sự cố phải được **xác nhận đã đọc/xử lý**, cần một **ACK channel/dispatcher/escalation** riêng, không coi FCM message ID hay APNs accepted response là read receipt.

## 5. Thiết kế nội dung: một banner là một yêu cầu chú ý

### 5.1. Cấu trúc thông điệp

Một notification tốt trả lời ngắn gọn:

- **Ai/cái gì?** “Phiếu INSP-204”, “Thiết bị EQ-710”.
- **Có chuyện gì?** “Sắp đến hạn”, “Cần người trực ca kiểm tra”.
- **Hành động tiếp theo?** “Mở phiếu”, “Xem cảnh báo”.
- **Mức chắc chắn?** Không dùng từ “nguy hiểm nghiêm trọng” nếu backend chỉ nhận telemetry chưa xác minh.
- **Còn đúng lúc nhận hay không?** Nếu event hết hạn, không đưa người dùng tới màn trạng thái cũ.

### 5.2. Viết lại nội dung gây hiểu lầm

| Chưa tốt | Cải tiến |
| --- | --- |
| “URGENT!!! Click NOW!” | “Thiết bị EQ-710 cần người trực ca kiểm tra” |
| “Bạn có 19 thông báo mới” | “Có 3 phiếu được giao cho ca hôm nay” |
| “Lỗi!” | “Ảnh của INSP-204 chưa đồng bộ; bản sao vẫn ở thiết bị” |
| “Đã hoàn thành” khi server chưa ACK | “Đã lưu trên thiết bị, chờ đồng bộ” |
| “Mời xem app” | Không gửi nếu không có giá trị rõ |
| “Nhiệm vụ đã bị hủy” sau khi user hoàn tất | Kiểm lại trạng thái trước khi gửi |

Không sử dụng màu đỏ, dấu chấm than, vibration hay từ “khẩn cấp” để tăng tương tác cho thông điệp thông thường.

### 5.3. Lock screen là môi trường công khai tiềm tàng

Điện thoại có thể nằm trên bàn, bị người khác nhìn hoặc đọc bởi trợ lý giọng nói/thiết bị kết nối. Nội dung an toàn hơn:

~~~text
Title: Có một phiếu cần xem
Body: Mở ứng dụng để xem chi tiết nhiệm vụ.
~~~

thay vì:

~~~text
Title: Thiết bị an ninh EQ-710 ở khu vực bí mật ...
Body: Vị trí GPS chính xác, tên khách hàng,
      số serial và nội dung sự cố ...
~~~

Ngay cả khi OS hỗ trợ ẩn preview trên lock screen, **server payload và notification history vẫn cần tối thiểu hóa dữ liệu**. Không gửi credentials, access tokens, ảnh hiện trường, vị trí riêng tư, thông tin y tế hoặc dữ liệu doanh nghiệp nhạy cảm qua notification body.

### 5.4. Localization

Thông báo cần ngắn nhưng không cắt bỏ nghĩa:

- Tách **title/body/action labels**; không gộp một chuỗi hard-coded.
- Dùng localization resources hoặc server templates có version.
- Không tự nối số/ngày bằng chuỗi theo locale mặc định của server.
- Dùng thời điểm/địa điểm/timezone có nghĩa: “Hôm nay” theo múi giờ nào?
- Kiểm text dài, ký tự dấu tiếng Việt, RTL và ngôn ngữ hỗn hợp.
- Không dịch stable IDs như `INSP-204`.

### 5.5. Accessibility

Người dùng có thể nhận thông báo qua TalkBack, VoiceOver, đồng hồ, màn hình xe và nhiều kiểu giao diện khác. Hành động cần nhãn rõ:

~~~text
[Mở phiếu] [Nhắc sau]
~~~

Tránh:

~~~text
[OK] [Có] [...]
~~~

Không yêu cầu user phải nhận biết màu icon hay chỉ nghe một âm đặc trưng. Nếu thông báo cần lựa chọn phức tạp, mở màn hình trong ứng dụng với giao diện accessible thay vì quá nhiều nút trong banner.

### 5.6. Tránh các thông báo “không thể hành động”

Sự kiện `sync_failed` có thể là lỗi mạng tự phục hồi. Đừng đánh thức kỹ thuật viên chỉ để thông báo “Có lỗi, thử lại” khi hệ thống đang retry. Chỉ nhắc khi:

1. Có **tác động đến công việc** hoặc yêu cầu user can thiệp.
2. Đã thử tự phục hồi theo chính sách.
3. User có thể thực hiện một hành động hữu ích.
4. Nội dung không gây hiểu lầm về dữ liệu đã lưu.

### 5.7. Nội dung cần chịu giới hạn hệ thống

OS có thể cắt title/body trên màn khóa, banner hoặc đồng hồ. Không đưa toàn bộ điều kiện xử lý vào câu thứ hai mà người dùng có thể không thấy. Hành động “Mở phiếu” phải dẫn đến màn hình có đầy đủ bối cảnh và trạng thái mới nhất, không phụ thuộc người dùng đã đọc toàn bộ banner.

## 6. Chọn hành động: ưu tiên một bước có nghĩa

### 6.1. Một action có phải command không?

| Action | Loại | Chính sách |
| --- | --- | --- |
| **Mở phiếu** | Navigation intent | Fetch mới, authN/authZ; không sửa dữ liệu |
| **Xem cảnh báo** | Navigation intent | Mở detail/sự kiện hiện hành |
| **Đánh dấu đã xem** | Command không phá hủy | Idempotent; xử lý khi phiên hợp lệ |
| **Nhắc sau 30 phút** | Command điều chỉnh reminder | Phải có target, deadline, idempotency |
| **Xác nhận nhận việc** | Command ảnh hưởng phân công | Xác thực quyền, version/conflict, cân nhắc mở app |
| **Xóa phiếu** | Destructive command | **Không thực hiện một chạm từ banner**; yêu cầu xác nhận/ủy quyền phù hợp |

Không nên đưa quá nhiều actions. Một **primary action** và tối đa một–hai secondary actions rõ ràng thường dễ hiểu hơn một menu dài, nhưng khả năng hiển thị thực tế do OS quyết định.

### 6.2. Quy tắc cho hành động thay đổi dữ liệu

Trước khi cho phép command chạy:

~~~text
Validate notification action identity
  -> Resolve current authenticated account
  -> Fetch entity current status/version
  -> Check authorization
  -> Check command preconditions
  -> Use idempotency key / expected revision
  -> Apply server or durable offline operation
  -> Update in-app state and notification lifecycle
~~~

**Payload push không phải chứng thực quyền.** Nếu người dùng logout hoặc account đổi từ lúc notification được tạo, action phải chặn hoặc yêu cầu đăng nhập lại và xác thực tenant.

### 6.3. Bấm “Mở phiếu” khi phiếu đã hoàn tất

~~~text
T0 notification: INSP-204 sắp đến hạn
T1 user hoàn thành trên tablet
T2 điện thoại nhận push trễ
T3 user tap "Mở phiếu"
~~~

Đích hợp lý: mở **trang chi tiết phiếu đã hoàn tất** hoặc hiển thị “Phiếu này đã được hoàn thành”, chứ không tái tạo một nhiệm vụ đang mở từ dữ liệu push. Có thể xóa/cập nhật notification cũ khi app biết thay đổi.

### 6.4. Đánh dấu đã xem ≠ hoàn tất công việc

Nếu user chọn “Đã xem”:

- Ghi **read/acknowledged** theo ý nghĩa đã định.
- Không tự chuyển phiếu thành Completed.
- Không coi dismiss/swipe banner là user xác nhận nghiệp vụ.
- Không dùng “delivered/read/opened” đồng nghĩa.

### 6.5. Nhắc sau cần một quy tắc

~~~text
Current reminder: INSP-204, due 16:00.
User chọn: "Nhắc sau 30 phút" lúc 14:00.
New reminder: 14:30, nếu phiếu vẫn Open.
~~~

Nên giới hạn số lần nhắc lại, không vượt deadline theo policy, tôn trọng quiet hours và cập nhật/hủy lịch cũ khi phiếu hoàn thành. Bấm lại cùng action không tạo hai reminder; backend lưu **snoozeUntil/version** theo ID.

### 6.6. Action có tính phá hủy

Không đưa “Xóa toàn bộ dữ liệu ngoại tuyến” hoặc “Phê duyệt an toàn vận hành” vào notification như một thao tác không cần xác nhận. Nếu hệ điều hành hiển thị action trên lock screen, phải xét yêu cầu mở khóa, quyền và xác thực lại với lệnh có rủi ro cao.

## 7. Vòng đời notification và trạng thái nghiệp vụ

### 7.1. State machine theo từng message

~~~mermaid
stateDiagram-v2
    [*] --> Candidate: Domain event
    Candidate --> Suppressed: invalid / no audience / preferences
    Candidate --> Scheduled: eligible
    Scheduled --> Cancelled: event resolved / target changed
    Scheduled --> Submitted: provider API accepted
    Submitted --> UnknownDelivery: delivery outcome not guaranteed
    UnknownDelivery --> Presented: device/client observed
    Presented --> Opened: user tapped
    Presented --> Dismissed: user dismissed
    Presented --> Actioned: user chose an action
    Opened --> DomainChecked: fetch state + auth
    Actioned --> DomainChecked: validate command
    DomainChecked --> Completed: navigation/command handled
    DomainChecked --> FailedOrExpired: unauthorized / obsolete / error
    Suppressed --> [*]
    Cancelled --> [*]
    Completed --> [*]
    FailedOrExpired --> [*]
~~~

**Submitted không đồng nghĩa Delivered, Presented, Opened hoặc Actioned.** Nhiều hệ thống không cung cấp đủ tín hiệu để đi qua toàn bộ các trạng thái; đừng tạo các event suy đoán rồi báo metric là sự thật.

### 7.2. Bản ghi nghiệp vụ khác notification instance

~~~text
Domain event: inspection_due (entity INSP-204, version 7)
Notification decision: user U1 eligible
Delivery attempt: android device D1
Delivery attempt: ios device D2
Notification instance on D1: notification ID/tag
Notification instance on D2: request identifier
Action command: snooze INSP-204 by 30 min
~~~

Một domain event có thể tạo nhiều attempt cho các thiết bị được phép; một action phải giải quyết ở **domain cấp người dùng/phiếu**, không giả định mỗi thiết bị có state riêng vĩnh viễn.

### 7.3. Trạng thái có thể bị xóa không cùng lúc

User swipe notification trên điện thoại không nhất thiết đánh dấu thông báo đã đọc trong inbox, và chưa chắc xóa notification trên tablet. Nếu sản phẩm muốn sync trạng thái, phải xây contract rõ, không coi OS dismiss tự động là server ACK.

### 7.4. Nhóm thông báo và summary

Nếu có 12 phiếu mới trong cùng ca:

- Cân nhắc một summary “Có 12 phiếu mới được giao” hoặc inbox/digest.
- Không phát 12 âm thanh liên tiếp.
- Khi click summary, mở **danh sách đã được lọc/authorized**, không mở ngẫu nhiên phiếu đầu.
- Khi một phiếu được xử lý, cập nhật count/state đúng.

### 7.5. Delivery không bảo đảm exactly-once

Một event có thể được gửi lại vì backend retry hoặc người dùng có nhiều tokens. Thiết kế:

~~~text
eventId stable
recipientId + tenantId
notificationType
entityId + revision
dedupKey
expiresAt
action idempotencyKey
~~~

Để khử lặp, dùng **khóa nghiệp vụ phù hợp**, không chỉ device token hoặc thời điểm nhận. Không biến message ID từ provider thành ID nguồn sự thật.

## 8. Android: Notification Channel là quyết định sản phẩm

### 8.1. Android 8.0+ dùng channel importance

Từ **Android 8.0 (API 26)**, notification phải được đưa vào một **channel** để có hành vi hệ thống tương ứng. Channel có ID bền, tên dễ hiểu và importance ban đầu; sau khi tạo, app **không thể tùy ý thay đổi hành vi importance/sound của channel đã tồn tại**, và người dùng có thể thay đổi trong Settings.

Trên Android 7.1 (API 25) trở xuống, thuộc tính `NotificationCompat.PRIORITY_*` của từng notification có tác dụng tới mức trình bày. Trên Android 8+, **channel importance** mới là cơ chế quan trọng quyết định mức gián đoạn; set priority cao trong builder **không vượt được** channel user đã hạ xuống Low.

### 8.2. Channel taxonomy của Field Inspection

| Channel ID | Tên người dùng nhìn thấy | Importance đề xuất ban đầu | Mục đích |
| --- | --- | --- | --- |
| `ops_alerts_v1` | Cảnh báo vận hành | `IMPORTANCE_HIGH` nếu thật sự cần chú ý ngay | EV-03 đã xác minh |
| `assignments_v1` | Phiếu được giao | `IMPORTANCE_DEFAULT` | EV-02 |
| `due_reminders_v1` | Nhắc hạn công việc | `IMPORTANCE_DEFAULT` | EV-01 |
| `sync_status_v1` | Trạng thái đồng bộ cần xử lý | `IMPORTANCE_LOW` | EV-05 có can thiệp |
| `weekly_digest_v1` | Tổng hợp tùy chọn | `IMPORTANCE_LOW` | EV-06 |

**Không tạo một channel cho từng phiếu/thiết bị** nếu mục tiêu chỉ là user thay đổi từng loại thông báo. Số lượng channel quá lớn làm Settings khó quản lý; channel nên tương ứng **nhóm hành vi người dùng muốn kiểm soát**.

### 8.3. Ý nghĩa các mức Android

| Importance | Ý nghĩa khái quát |
| --- | --- |
| `IMPORTANCE_HIGH` | Có thể gây gián đoạn nổi bật, âm thanh/heads-up tùy OS/user |
| `IMPORTANCE_DEFAULT` | Thông báo thông thường, có thể có âm thanh |
| `IMPORTANCE_LOW` | Ít gián đoạn, thường không có âm thanh |
| `IMPORTANCE_MIN` | Rất ít gây chú ý |
| `IMPORTANCE_NONE` | Channel bị chặn/không hiển thị |

**Hiển thị thực tế còn phụ thuộc** notification permission, channel settings, DND, OS version, thiết bị và hoàn cảnh. Không tuyên bố `IMPORTANCE_HIGH` chắc chắn tạo heads-up 100%.

### 8.4. Kotlin: đăng ký channels

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

object NotificationChannels {
    const val OPS = "ops_alerts_v1"
    const val ASSIGNMENTS = "assignments_v1"
    const val DUE = "due_reminders_v1"
    const val SYNC = "sync_status_v1"
    const val DIGEST = "weekly_digest_v1"
}

fun createInspectionNotificationChannels(
    context: Context
) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return

    val manager = context.getSystemService(
        NotificationManager::class.java
    )

    val channels = listOf(
        NotificationChannel(
            NotificationChannels.OPS,
            "Cảnh báo vận hành",
            NotificationManager.IMPORTANCE_HIGH
        ),
        NotificationChannel(
            NotificationChannels.ASSIGNMENTS,
            "Phiếu được giao",
            NotificationManager.IMPORTANCE_DEFAULT
        ),
        NotificationChannel(
            NotificationChannels.DUE,
            "Nhắc hạn công việc",
            NotificationManager.IMPORTANCE_DEFAULT
        ),
        NotificationChannel(
            NotificationChannels.SYNC,
            "Trạng thái đồng bộ cần xử lý",
            NotificationManager.IMPORTANCE_LOW
        ),
        NotificationChannel(
            NotificationChannels.DIGEST,
            "Tổng hợp tùy chọn",
            NotificationManager.IMPORTANCE_LOW
        )
    )

    manager.createNotificationChannels(channels)
}
~~~

Đây là mẫu cấu hình **minSdk/API 26+ tại thời điểm tạo channel**; app thực cần đưa channel names/descriptions vào resources đa ngôn ngữ, chọn đúng channel options, tạo channels ở lifecycle phù hợp và kiểm thử cập nhật locale. `createNotificationChannels` an toàn khi gọi lại cho ID đã có, nhưng **không dùng gọi lại để cưỡng ép đổi importance do user chỉnh**.

### 8.5. Đặt tên channel theo lựa chọn mà người dùng hiểu

Tốt:

~~~text
Cảnh báo vận hành
Phiếu được giao
Nhắc hạn công việc
Tổng hợp tùy chọn
~~~

Khó hiểu:

~~~text
high
default
background
push_v1
~~~

Tên “High” không cho user hiểu nó phục vụ việc gì. Channel taxonomy tốt cũng làm analytics về opt-out theo mục đích có ý nghĩa hơn.

### 8.6. Khi muốn thay chính sách importance

App không tự “nâng lại” một channel đã bị user chỉnh. Nếu thay đổi ý nghĩa cơ bản của loại thông báo, cân nhắc channel **ID mới có migration/communication hợp lý**, không tạo ID mới mỗi bản cập nhật để vòng qua lựa chọn người dùng. Nếu user đã tắt alert, cần tôn trọng và cung cấp UI giải thích/phục hồi theo intent, không lén đưa cùng message sang channel khác.

### 8.7. Group ID khác channel ID

Một user có 5 phiếu:

~~~text
Channel: due_reminders_v1
Group key: due_reminders:today
Notifications: INSP-204, INSP-205, ...
Summary: 5 phiếu sắp đến hạn
~~~

**Channel** định nghĩa loại trải nghiệm và quyền điều chỉnh; **group** giúp hệ thống gom nhiều thông báo. Không dùng group như cơ chế auth hoặc dedup nghiệp vụ.

## 9. Android 13+: POST_NOTIFICATIONS và quyền của người dùng

### 9.1. Xin khi user hiểu giá trị

Android 13 (API 33) có runtime permission `POST_NOTIFICATIONS` đối với phần lớn thông báo không thuộc ngoại lệ hệ thống. Với app target version phù hợp, nên hỏi lúc có **ngữ cảnh rõ**: sau khi user đăng ký nhận nhắc hạn hoặc khi app giới thiệu chức năng cảnh báo, không tự bật prompt tại splash chỉ vì cần đo tỷ lệ opt-in.

Các ngoại lệ, hành vi với target SDK cũ và migration qua OS updates có quy định riêng; kiểm thử theo target SDK và Android version, không áp cùng logic mọi trường hợp.

### 9.2. Manifest

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Chỉ thêm vào **manifest của app Android thật**, không tạo file phụ trong nhiệm vụ tài liệu này. Permission kiểm soát khả năng hiển thị nhiều OS notifications, nhưng **không thay app-level preferences**: nếu user từ chối nhắc marketing trong app, kể cả OS permission Granted, vẫn không nên gửi loại đó.

### 9.3. Kotlin Compose: xin quyền theo hành động

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun EnableDueRemindersButton(
    onPermissionDecision: (Boolean) -> Unit
) {
    val context = LocalContext.current
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        onPermissionDecision(granted)
    }

    Button(onClick = {
        if (Build.VERSION.SDK_INT < 33) {
            onPermissionDecision(true)
            return@Button
        }
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            onPermissionDecision(true)
        } else {
            launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }) {
        Text("Bật nhắc hạn công việc")
    }
}
~~~

`onPermissionDecision(true)` trên Android dưới API 33 **chỉ có nghĩa không cần runtime POST_NOTIFICATIONS theo cơ chế này**, **không phải thông báo chắc chắn hiển thị**: app/channel vẫn có thể bị chặn trong system Settings. Sau callback cần kiểm `NotificationManagerCompat.areNotificationsEnabled()` và channel importance nếu UX muốn hiển thị trạng thái thực.

### 9.4. Không lặp prompt vô hạn

Nếu user Denied:

- Giữ nút/màn quản lý preferences trong app.
- Giải thích “Có thể xem nhắc hạn trong tab Công việc”.
- Khi user chủ động muốn đổi, có thể dẫn tới Settings phù hợp.
- Không bật một foreground service/notification hack để tránh quyền.
- Không bắt user cấp quyền OS để dùng chức năng core vốn không phụ thuộc push.

### 9.5. Channel có thể bị tắt dù app được cấp quyền

~~~text
App POST_NOTIFICATIONS: granted
due_reminders_v1: blocked by user
ops_alerts_v1: allowed
~~~

Kết quả đúng: nhắc hạn qua channel đã tắt **không hiển thị theo ý user**, còn loại cảnh báo được phép có thể hoạt động. Không chuyển nhắc hạn sang `ops_alerts_v1` để vượt channel disabled.

### 9.6. Không dựa vào permission snapshot lưu trong database

User có thể vào Settings tắt thông báo giữa hai phiên app. Khi user mở màn preferences hoặc thực hiện action liên quan, đọc trạng thái OS hiện tại và hiển thị mô tả đúng; không lưu một Boolean `osNotificationPermissionGranted=true` rồi tin vĩnh viễn.

## 10. Android: tạo thông báo có nội dung và hành động rõ

### 10.1. NotificationCompat và small icon

Ứng dụng có thể dùng `NotificationCompat.Builder`, gán **đúng channel ID**, small icon, title/body và content intent. Đối với thông báo nghiệp vụ cần mở phiếu:

~~~kotlin
import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun postDueReminder(
    context: Context,
    notificationId: Int,
    openIntent: PendingIntent,
    snoozeIntent: PendingIntent
) {
    val manager = NotificationManagerCompat.from(context)
    if (!manager.areNotificationsEnabled()) return

    if (Build.VERSION.SDK_INT >= 33 &&
        ContextCompat.checkSelfPermission(
            context, Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
    ) return

    val notification = NotificationCompat.Builder(
        context,
        NotificationChannels.DUE
    )
        .setSmallIcon(R.drawable.ic_notification)
        .setContentTitle("Phiếu sắp đến hạn")
        .setContentText(
            "Mở ứng dụng để xem nhiệm vụ cần xử lý."
        )
        .setContentIntent(openIntent)
        .setAutoCancel(true)
        .setPriority(NotificationCompat.PRIORITY_DEFAULT)
        .addAction(
            R.drawable.ic_schedule,
            "Nhắc sau",
            snoozeIntent
        )
        .build()

    manager.notify(notificationId, notification)
}
~~~

**Đây là function ví dụ nằm trong Android app project**: resource `R.drawable.ic_notification`/`ic_schedule` phải tồn tại và icon nhỏ phù hợp hướng dẫn OS; `openIntent` và `snoozeIntent` phải được tạo an toàn. `setPriority` hữu ích cho Android 7.1 trở xuống; trên Android 8+ **importance của `DUE` channel** quyết định mức gián đoạn chính. Code không tạo channel; phải gọi `createInspectionNotificationChannels` trước.

### 10.2. Content PendingIntent mở Activity trực tiếp

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent

fun openInspectionPendingIntent(
    context: Context,
    notificationId: Int,
    inspectionId: String
): PendingIntent {
    val intent = Intent(
        context,
        MainActivity::class.java
    ).apply {
        action = "com.example.fieldinspection.OPEN_INSPECTION"
        putExtra("inspection_id", inspectionId)
        flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or
                Intent.FLAG_ACTIVITY_SINGLE_TOP
    }
    return PendingIntent.getActivity(
        context,
        notificationId,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
~~~

`MainActivity` là Activity của project cần tự khai báo; chuỗi action là ví dụ. Trong ứng dụng có nhiều task/deep link, phải thiết kế **task/back stack** theo kiến trúc Navigation và Android guidance; `CLEAR_TOP|SINGLE_TOP` không tự bảo đảm mọi navigation model đều đúng.

**Bảo mật:** app vẫn phải parse/validate `inspection_id`, kiểm account và quyền hiện tại trước khi đi tới màn chi tiết. Không đưa auth token/server credentials vào Intent extras từ payload push.

### 10.3. Phân biệt content tap và action tap

~~~text
Tap body:
  -> MainActivity
  -> navigate INSP-204 after auth

Tap "Nhắc sau":
  -> SnoozeReceiver
  -> enqueue domain command, update reminder
  -> show result in app / update notification
~~~

Không thiết kế mọi nút đều mở Activity rồi tự động chạy command trong `onCreate` mà không có kiểm tra. Với action nhạy cảm, UI xác nhận trong Activity có thể là lựa chọn an toàn hơn.

### 10.4. PendingIntent có identity và mutability

Android PendingIntent là một capability để hệ thống thay mặt app thực hiện action khi user nhấn. Các điểm cần lưu ý:

- Dùng **explicit Intent** tới component thuộc app.
- Dùng `FLAG_IMMUTABLE` khi OS/user không cần chỉnh nội dung PendingIntent.
- `FLAG_MUTABLE` chỉ khi API thật sự cần, ví dụ một số trường hợp direct reply `RemoteInput`; khi đó phải thiết kế chống intent spoofing và giảm bề mặt.
- Dùng requestCode/action/data/identity **phân biệt theo notification/action**; PendingIntent có thể bị OS tái sử dụng nếu identity của các intents giống nhau.
- Không dùng một PendingIntent chung rồi `FLAG_UPDATE_CURRENT` ghi đè extras của phiếu trước bằng phiếu sau.
- Không coi người kích hoạt action từ notification là đã được backend xác thực.

### 10.5. Notification ID và cập nhật tại chỗ

~~~text
NotificationId = stable mapping
  inspection_due:INSP-204 -> 2204 (giả định)
~~~

Khi một reminder thay đổi/được hủy, app có thể cập nhật hoặc cancel đúng notification ID. Nếu dùng random ID mỗi lần nhận cùng event, có thể tạo 20 bản trùng trong shade. **Chỉ dùng số 2204 trong ví dụ**; production cần stable collision-safe mapping theo tenant/event type, không đơn giản cắt phần số ID và hy vọng không trùng.

### 10.6. Grouping/summaries

Android hỗ trợ `setGroup(...)` và `setGroupSummary(true)` với chiến lược group notifications. Grouping giúp giảm nhiễu nhưng không thay dedup:

- Một entity chỉ có một reminder hiệu lực theo key.
- Nhiều entities trong cùng ngày có thể hiện summary.
- Summary click mở danh sách phiếu, không ngẫu nhiên chọn một ID.
- Khi từng phiếu hoàn tất, cập nhật count và cancel item tương ứng.

## 11. Android: xử lý action an toàn và không dựa vào process còn sống

### 11.1. Receiver chỉ làm công việc ngắn

Một notification action có thể đến khi app process không còn. Nếu nó cần network/db processing lâu, **không giữ callback sống trong BroadcastReceiver vô thời hạn**. Nhận event, validate sơ bộ và enqueue một đơn vị công việc bền vững khi phù hợp.

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

class SnoozeReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != ACTION_SNOOZE) return
        val inspectionId =
            intent.getStringExtra("inspection_id") ?: return
        val eventId =
            intent.getStringExtra("event_id") ?: return

        if (inspectionId.length > 128 ||
            eventId.length > 128
        ) return

        val request = OneTimeWorkRequestBuilder<SnoozeWorker>()
            .setInputData(
                workDataOf(
                    "inspection_id" to inspectionId,
                    "event_id" to eventId
                )
            )
            .build()

        val uniqueName = "snooze:" + eventId
        WorkManager.getInstance(context).enqueueUniqueWork(
            uniqueName,
            ExistingWorkPolicy.KEEP,
            request
        )
    }

    companion object {
        const val ACTION_SNOOZE =
            "com.example.fieldinspection.SNOOZE"
    }
}
~~~

**`SnoozeWorker` là class thuộc ứng dụng phải tự triển khai.** Worker phải đọc authenticated user/tenant, kiểm event/inspection version và gửi idempotent command; **`ExistingWorkPolicy.KEEP` chỉ tránh một số job trùng local, không thay idempotency trên backend**. Hạn chế/validate độ dài không thay việc xác minh ID chính xác và quyền truy cập.

### 11.2. Đặt Receiver không exported nếu không cần

Ví dụ manifest trong Android app:

~~~xml
<receiver
    android:name=".SnoozeReceiver"
    android:exported="false" />
~~~

Dùng **explicit PendingIntent.getBroadcast** với action và extras đã kiểm. Nếu ứng dụng thực sự cần exported receiver cho inter-app feature khác, phải có permission/validation riêng, không tái sử dụng receiver xử lý lệnh notification nhạy cảm một cách tùy tiện.

### 11.3. Tạo action PendingIntent

~~~kotlin
fun snoozePendingIntent(
    context: Context,
    requestCode: Int,
    inspectionId: String,
    eventId: String
): PendingIntent {
    val intent = Intent(
        context,
        SnoozeReceiver::class.java
    ).apply {
        action = SnoozeReceiver.ACTION_SNOOZE
        putExtra("inspection_id", inspectionId)
        putExtra("event_id", eventId)
    }
    return PendingIntent.getBroadcast(
        context,
        requestCode,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
~~~

Với `notificationId` của content tap và requestCode của snooze, cần đảm bảo identity không vô tình trùng giữa notifications (ví dụ dùng dải requestCodes được quản lý riêng hoặc Intent data URI nội bộ ổn định). Không truyền một ID sự kiện tùy ý từ nguồn mạng trực tiếp vào uniqueWorkName nếu chưa giới hạn/sanitize.

### 11.4. Worker không được mặc định người dùng còn đăng nhập

Khi action đến:

~~~text
Notification created under account A
User logs out, signs in account B
User taps old "Nhắc sau"
~~~

**Kỳ vọng:** không snooze phiếu A bằng credential B. Worker phải kiểm target tenant/account và policy; nếu không hợp lệ, bỏ command/hiển thị thông điệp thích hợp, không âm thầm gán lại.

### 11.5. Receiver không được mở Activity như “notification trampoline”

Trên **Android 12+**, các notification trampolines (bấm notification → BroadcastReceiver/Service → start Activity) bị hạn chế. **Content tap** nên dùng `PendingIntent.getActivity` trực tiếp; **non-navigation action** được xử lý như command riêng. Nếu action cần mở UI xác nhận, tạo Activity PendingIntent phù hợp thay vì gián tiếp bật Activity từ receiver.

### 11.6. Phản hồi nhanh không có nghĩa làm job trên main thread

Không gọi API network trong `onReceive` và block receiver vài chục giây. WorkManager thích hợp cho nhiều công việc bền vững có điều kiện mạng, nhưng **không cam kết chạy chính xác ngay sau khi user nhấn** trong mọi trạng thái. Nếu user cần feedback tức thì, UI có thể ghi “Đang gửi yêu cầu” và xác nhận sau khi có result thật.

### 11.7. Hành động phá hủy nên mở UI

“Xóa phiếu”, “Duyệt thanh toán”, “Đóng cảnh báo nghiêm trọng” không nên là một broadcast đơn giản có thể dẫn đến thay đổi không thể hoàn tác. Dùng màn hình xác nhận, re-authentication/step-up nếu thích hợp, ghi audit và kiểm server revision.

## 12. Android: deep link từ notification phải đến đúng màn hình

### 12.1. Bốn trạng thái mở ứng dụng

| App state | Khi user tap | Điều cần đảm bảo |
| --- | --- | --- |
| Foreground | App đã ở màn khác | Điều hướng một lần, giữ data chưa lưu |
| Background | Activity/task đã có | Tránh tạo hai bản của cùng màn hình |
| Process terminated | OS tạo lại Activity | Parse route, đợi auth/session init |
| User logged out | Không có phiên hợp lệ | Login trước; chỉ mở detail sau authZ |

Ngoài ra, thiết bị có thể có **nhiều tài khoản** hoặc user vừa chuyển tenant. Phải tách intent raw từ notification khỏi navigation command được phép.

### 12.2. Notification payload là tham chiếu, không phải detail hoàn chỉnh

~~~json
{
  "type": "inspection_due",
  "eventId": "EV-01",
  "inspectionId": "INSP-204",
  "revision": "7"
}
~~~

**Không dùng payload này để bỏ qua màn đăng nhập**, và không coi nó là giấy phép truy cập INSP-204. App phải fetch bản ghi theo credential hiện tại, xử lý `404/403` hoặc phiếu đã Completed.

### 12.3. Event one-shot và navigation owner

~~~text
PendingIntent -> MainActivity receives Intent
  -> NotificationRouteParser validates format
  -> NavigationCoordinator stores a pending target
  -> Auth/session init completes
  -> Repository fetches entity + checks current role
  -> NavHost navigates once
  -> pending target is consumed
~~~

Nếu route được xử lý cả ở `onCreate` lẫn `onNewIntent`/state restoration, cần **dedup navigation event ID** để không mở hai màn. Khi màn detail đang mở, chỉ refresh từ repository, không đẩy route trùng lên back stack.

### 12.4. Không gửi private URLs trong notification

Một `inspectionId` ngắn với app-defined route tốt hơn URL chứa session token hoặc signed attachment link có thể lộ trong history/logs. Nếu dùng app links, cần validate scheme/host/path và domain verification, không tự mở bất kỳ URI do message cung cấp.

### 12.5. Xử lý khi entity không còn

Nếu INSP-204 đã xóa hoặc user không còn quyền:

~~~text
User taps old notification
 -> open app
 -> check account/tenant
 -> fetch INSP-204
 -> 403 Forbidden / 404 NotFound
 -> show "Phiếu không còn khả dụng"
 -> clear pending navigation
 -> do not show cached private details from old account
~~~

Đây là outcome hợp lệ, không phải lỗi notification system.

## 13. Android: FCM transport priority không phải channel importance

### 13.1. Hai tầng hoàn toàn khác nhau

| Thuộc tính | Tầng | Quyết định |
| --- | --- | --- |
| `AndroidConfig.priority` normal/high hoặc cấu hình thế hệ API phù hợp | FCM transport | Mức ưu tiên **thử chuyển message** tới thiết bị |
| `NotificationChannel.importance` | Android OS presentation | Người dùng bị gián đoạn đến đâu |
| `NotificationCompat.PRIORITY_*` | Android trước API 26 / compatibility | Mức presentation trên thiết bị cũ |
| Domain `businessSeverity` | Backend/app | Event có thật sự khẩn cấp không |

Theo tài liệu FCM hiện hành, **normal** có thể bị trì hoãn trong Doze; **high** được dùng tiết chế cho message time-sensitive/user-visible, có thể được cấp thời gian xử lý hạn chế. FCM có thể **deprioritize** hành vi lạm dụng high. Với một số API gửi mới như `AndroidConfigV2`, Google có cơ chế chọn delivery urgency theo loại message; khi áp dụng phải đọc chính xác version và hợp đồng hiện hành, không copy payload cũ một cách mù quáng.

### 13.2. Nhắc hạn bình thường

~~~text
Domain: routine reminder
Transport: normal/OS delivery per contract
Android Channel: due_reminders_v1 (DEFAULT)
User config: maybe channel muted
Fallback: in-app inbox / next sync
~~~

Không đặt mọi reminder là high chỉ để đẩy tương tác. Nếu một deadline rất gần và user đang thực sự chịu trách nhiệm, cân nhắc policy time sensitivity có justification, chứ không mặc định mọi phiếu quan trọng ngang báo động.

### 13.3. Sự cố vận hành đã xác minh

~~~text
Domain: verified incident EQ-710
Audience: on-call operator
Transport: higher urgency where policy/provider permits
Android Channel: ops_alerts_v1 (importance chosen as HIGH initially)
Fallback: approved escalation + server-owned incident inbox
Acknowledgment: explicit user/server action, not push delivery
~~~

**High FCM không đảm bảo real-time.** Hệ thống an toàn cần các kênh, SLA và escalation theo risk assessment; một điện thoại hết pin hoặc Doze/không mạng không thể coi là đã báo xong.

### 13.4. FCM notification vs data payload

Một số message FCM có phần `notification` để OS/SDK hỗ trợ hiển thị trong hoàn cảnh nhất định, và `data` để app xử lý. Hành vi khi app **foreground/background/terminated**, mức tự động hiển thị, delegation/proxy và callback **khác nhau theo message type và SDK/platform**.

Đừng cài đặt cả **server notification payload tự hiện** và **client tự gọi notify() cho cùng message** mà không kiểm đường delivery; có thể tạo banner trùng. Nên quyết định một chính sách hiển thị theo trạng thái, test với app ở foreground/background/terminated trên thiết bị mục tiêu.

### 13.5. onMessageReceived có ngân sách thời gian ngắn

Không coi `FirebaseMessagingService.onMessageReceived` là worker nền không giới hạn. Nếu cần tải ảnh, đồng bộ nhiều bản ghi hoặc xử lý phức tạp, cần cơ chế follow-up phù hợp như WorkManager và chính sách priority/lifecycle; nhưng vẫn không thể cam kết xử lý ngay trong mọi trạng thái OS.

### 13.6. Collapse key và message TTL

Nếu EQ-710 phát 50 cập nhật trạng thái liên tiếp, app có thể muốn **chỉ đưa trạng thái mới nhất**:

~~~text
collapseKey = "device-alert:EQ-710"
TTL = according to event expiry
dedupKey = event/incident ID + recipient
~~~

**Collapse key** dùng để thay thế các messages đang chờ khi transport cho phép; nó **không thay thế dedup database, đã nhận ở thiết bị, hay gỡ banner cũ**. TTL cũng chỉ là thời hạn message còn có ý nghĩa trong transport, không có nghĩa trạng thái nghiệp vụ đã bị xóa khỏi inbox khi TTL hết.

### 13.7. Dùng high priority sai có hậu quả

FCM có thể hạ ưu tiên các high-priority messages không dẫn tới thông báo hiển thị cho người dùng theo quan sát của hệ thống. Nếu app gửi hàng trăm “high” data messages chỉ để sync im lặng, chính sách này mâu thuẫn mục đích high. Dùng đường sync nền được OS hỗ trợ và message types thích hợp.

### 13.8. Không đưa “FCM sent” vào màn hình như “người nhận đã đọc”

Chuỗi sự kiện có thể là:

~~~text
Backend accepts event
FCM accepts message
Device may or may not receive promptly
OS may suppress/hide based on user controls
User may ignore/dismiss
User may open app another way
Domain command may or may not succeed
~~~

Đo các mốc riêng nếu có bằng chứng, không phỏng đoán.

## 14. iOS: xin phép thông báo theo giá trị, không theo kỹ thuật

### 14.1. Các lựa chọn permission

Trên iOS, ứng dụng sử dụng `UNUserNotificationCenter` để request authorization cho alerts, badges và sounds theo nhu cầu. Có thêm các chế độ như **provisional** trên phiên bản hỗ trợ (thường cho phép thông báo ít gây chú ý ban đầu), tùy chọn Time Sensitive và Critical chỉ khi dùng đúng mục đích/quy định.

**Không tự đồng nhất** `requestAuthorization(granted=true)` với việc mọi notification sẽ hiện banner: người dùng có thể chỉnh alert styles, sounds, Focus, Scheduled Summary và app settings.

### 14.2. Swift: request theo ngữ cảnh

~~~swift
import Foundation
import UserNotifications

func requestRoutineNotificationAuthorization() async -> Bool {
    do {
        return try await UNUserNotificationCenter.current()
            .requestAuthorization(
                options: [.alert, .badge, .sound]
            )
    } catch {
        return false
    }
}
~~~

Trong ứng dụng thực, gọi sau khi user đồng ý nhận nhắc công việc, không khi splash screen vừa mở. Kết quả `false` cần UX fallback và không lặp dialog vô hạn. Với môi trường hỗ trợ async API phù hợp, đoạn code có thể đưa vào ViewModel/permission coordinator; không gọi lặp trong SwiftUI `body`.

### 14.3. Kiểm trạng thái thực tế của notification settings

~~~swift
import UserNotifications

func loadNotificationSettings(
    completion: @escaping (UNNotificationSettings) -> Void
) {
    UNUserNotificationCenter.current()
        .getNotificationSettings { settings in
            completion(settings)
        }
}
~~~

`UNNotificationSettings.authorizationStatus` và các settings như sound/alert/timeSensitive có thể ảnh hưởng hành vi. Callback có thể không được gọi trên main thread; khi cập nhật SwiftUI state, chuyển về MainActor/main queue thích hợp. **Không cache authorization một lần rồi không đọc lại sau khi user sửa Settings**.

### 14.4. Provisional không đồng nghĩa consent marketing toàn diện

Provisional authorization hỗ trợ giai đoạn người dùng trải nghiệm thông báo ít gây chú ý theo khả năng OS; không là lý do gửi nội dung marketing hàng loạt hoặc bỏ qua preference opt-in của sản phẩm. User vẫn có quyền đổi mức và tắt thông báo.

### 14.5. Permission không có nghĩa đã đăng ký remote push

Muốn remote push, app cần thiết lập **APNs capabilities/entitlements/environment**, đăng ký remote notifications và quản lý token ở OS/app/backend. `requestAuthorization` chỉ xử lý quyền hiển thị thông báo theo loại cần thiết; không tự tạo backend token mapping.

### 14.6. Không bắt người dùng cấp push để dùng app

Ứng dụng kiểm tra thiết bị vẫn có thể mở danh sách, sửa phiếu offline và đồng bộ bằng API khi user sử dụng. Nếu push là một lựa chọn, Denied phải có fallback hợp lý; nếu tổ chức quy định một vai trò bắt buộc nhận cảnh báo, phải xử lý bằng **quy trình enrollment/đào tạo và kênh đảm bảo** chứ không giả dùng prompt lặp vượt quyết định OS.

## 15. iOS: interruption levels, Focus và Notification Summary

### 15.1. Bốn mức của UserNotifications

| `UNNotificationInterruptionLevel` | Hành vi khái quát | Khi nào dùng |
| --- | --- | --- |
| `.passive` | Ít gây gián đoạn, không cố bật màn/âm thanh | Bản tổng hợp tuần, nội dung xem khi rảnh |
| `.active` | Mức thông thường, có thể phát cảnh báo theo user settings | Giao việc, nhắc hạn routine |
| `.timeSensitive` | Được thiết kế cho việc cần người dùng chú ý sớm, có thể xuyên một số cơ chế Focus/Summary nếu người dùng cho phép | Cảnh báo vận hành thực sự gấp |
| `.critical` | Cấp rất đặc biệt, có thể vượt chế độ im lặng/Focus | Chỉ use case được Apple phê duyệt và có **critical alerts entitlement** |

Phân biệt: **timeSensitive không phải critical**. Người dùng có thể tắt khả năng nhận Time Sensitive interruptions, còn Critical Alert yêu cầu entitlement được phê duyệt. Không dùng critical cho mọi sự cố hoặc deadline để “đảm bảo chắc chắn”.

### 15.2. Mức mặc định phải phù hợp phần lớn thông báo

Ví dụ Field Inspection:

~~~text
weekly_digest       -> passive
inspection_assigned -> active
inspection_due      -> active (hoặc theo policy chặt hơn)
verified_incident   -> timeSensitive nếu đủ điều kiện và user cho phép
life-safety alert   -> ngoài phạm vi app thông thường;
                       critical chỉ khi có entitlement được duyệt
~~~

Chính sách này là **đề xuất minh họa**. Người dùng và OS vẫn kiểm soát Focus, Summary, sound và các dạng hiển thị.

### 15.3. Time Sensitive không phải “một cách nâng CTR”

Đặt Time Sensitive chỉ vì tỷ lệ người dùng mở nhắc việc thấp là lạm dụng mức gián đoạn. Cần chứng minh:

- Thông tin **mất giá trị hoặc gây hậu quả thực sự** nếu chậm.
- Người nhận đúng vai trò/giờ trực.
- Tác vụ đã được xác minh còn hiệu lực.
- Có một action hữu ích ngay.
- User có thể quản lý loại thông báo và OS settings.

### 15.4. Critical Alerts cần entitlement đặc biệt

Không thể chỉ viết:

~~~swift
// Cảnh báo: không có approved entitlement thì không
// được coi đây là critical-notification workflow.
// content.interruptionLevel = .critical
~~~

rồi mong ứng dụng phát được Critical Alert. Apple yêu cầu **entitlement** và chấp thuận cho use case phù hợp. Nếu hệ thống safety-critical cần đảm bảo có người xử lý, hãy thiết kế một **acknowledgment/escalation process** qua kênh được phê duyệt, không dựa duy nhất iOS notification.

### 15.5. Notification Summary và Focus

Người dùng có thể nhận thông báo trễ hơn do Scheduled Summary hoặc Focus. App:

- Không tự báo “đã giao tới màn hình ngay”.
- Định nghĩa TTL/expiry theo giá trị nghiệp vụ, không dựa vào OS presentation.
- Khi user mở sau nhiều giờ, fetch lại trạng thái hiện hành.
- Không gửi một loạt bản lặp chỉ vì notification đầu chưa được nhấn.

### 15.6. Relevance score không là urgency override

`UNMutableNotificationContent.relevanceScore` được dùng trong bối cảnh hệ thống summary/selection theo API, **không phải nút tắt Focus** và không thay `interruptionLevel`. Không dùng relevanceScore cao để giả một sự kiện marketing là emergency.

## 16. iOS: categories và action buttons

### 16.1. Đăng ký category trước khi nhận

Với actionable notifications, ứng dụng phải định nghĩa **category ID** và actions, rồi đăng ký với `UNUserNotificationCenter` từ giai đoạn khởi tạo thích hợp để hệ thống biết cách hiển thị nút.

~~~swift
import Foundation
import UserNotifications

enum InspectionNotificationID {
    static let dueCategory = "INSPECTION_DUE_V1"
    static let openAction = "OPEN_INSPECTION"
    static let snoozeAction = "SNOOZE_30_MIN"
}

func registerInspectionNotificationCategories() {
    let open = UNNotificationAction(
        identifier: InspectionNotificationID.openAction,
        title: "Mở phiếu",
        options: [.foreground]
    )
    let snooze = UNNotificationAction(
        identifier: InspectionNotificationID.snoozeAction,
        title: "Nhắc sau 30 phút",
        options: []
    )
    let category = UNNotificationCategory(
        identifier: InspectionNotificationID.dueCategory,
        actions: [open, snooze],
        intentIdentifiers: [],
        options: []
    )
    UNUserNotificationCenter.current()
        .setNotificationCategories([category])
}
~~~

Category ID phải trùng `categoryIdentifier` của local notification hoặc giá trị tương ứng trong payload remote APNs. **Mọi action đã đăng ký phải có code xử lý**, kể cả khi app đang terminated hoặc user đã đăng xuất.

### 16.2. Nút hiển thị có giới hạn

iOS có thể chỉ hiện một số actions tùy giao diện/bề rộng/banner. Đặt action quan trọng nhất lên trước, giữ nhãn dễ hiểu và đừng xây workflow đòi tất cả các nút đều luôn nhìn thấy. Khi có nhiều bước xác nhận, đưa user vào app.

### 16.3. Dấu `.foreground` là lựa chọn UX

`UNNotificationActionOptions.foreground` yêu cầu mở ứng dụng khi user chọn action; phù hợp “Mở phiếu” hoặc “Xem cảnh báo”. Với `SNOOZE_30_MIN`, action có thể được xử lý không mở UI, nhưng **thời gian xử lý nền bị giới hạn**; nếu cần xác thực, mạng hoặc user confirmation, phải có đường xử lý bền vững/phù hợp lifecycle và có thể yêu cầu mở app thay vì hứa hoàn thành ngay.

### 16.4. Input action

iOS cũng có `UNTextInputNotificationAction` để user nhập phản hồi. Không tự dùng nó cho nội dung nhạy cảm dài hoặc thao tác ký duyệt phức tạp trên màn khóa. Nếu app có reply:

- Xác thực entity/user khi thực hiện.
- Giới hạn độ dài/định dạng input.
- Tránh log nội dung riêng tư.
- Không coi nội dung từ notification action là dữ liệu đã được backend tin cậy.

### 16.5. Action khác Dismiss

User vuốt/xóa notification không tự được coi là “Đã xem”, “Đã nhận việc” hoặc “Đã xử lý”. Các response actions từ notification có identifiers rõ; nếu sản phẩm muốn theo dõi dismiss, dùng cơ chế/category options theo hỗ trợ OS và hiểu tính giới hạn, không giả định luôn có callback.

## 17. iOS: local notification minh họa và mức hiển thị

### 17.1. Lập lịch một reminder

~~~swift
import Foundation
import UserNotifications

func scheduleDueReminder(
    inspectionID: String,
    eventID: String,
    secondsFromNow: TimeInterval
) async throws {
    guard secondsFromNow >= 1 else {
        throw ReminderError.invalidDelay
    }

    let content = UNMutableNotificationContent()
    content.title = "Phiếu sắp đến hạn"
    content.body = "Mở ứng dụng để xem nhiệm vụ cần xử lý."
    content.categoryIdentifier =
        InspectionNotificationID.dueCategory
    content.interruptionLevel = .active
    content.userInfo = [
        "inspection_id": inspectionID,
        "event_id": eventID
    ]

    let trigger = UNTimeIntervalNotificationTrigger(
        timeInterval: secondsFromNow,
        repeats: false
    )
    let request = UNNotificationRequest(
        identifier: "due:" + eventID,
        content: content,
        trigger: trigger
    )
    try await UNUserNotificationCenter.current().add(request)
}

enum ReminderError: Error {
    case invalidDelay
}
~~~

Đoạn code minh họa iOS **15+** cho `interruptionLevel` và async `add`, còn các phiên bản thấp hơn cần API tương ứng. Các IDs phải được validate/sanitize trước khi dùng vào request identifier; đây là **lịch local được OS nhận**, không phải guarantee banner sẽ bật đúng thời điểm trong mọi chế độ.

### 17.2. Lập lịch tương đối hay theo giờ địa phương?

`UNTimeIntervalNotificationTrigger` phù hợp “sau 30 phút”. Với “8 giờ sáng ngày mai theo giờ hiện tại của user”, cần dùng **`UNCalendarNotificationTrigger`** và chính sách calendar/timezone, daylight saving, user di chuyển vùng giờ, không đơn giản `Date()+86400` rồi coi luôn là 8:00 sáng.

### 17.3. Hủy lịch khi phiếu hoàn thành

~~~swift
func cancelDueReminder(eventID: String) {
    UNUserNotificationCenter.current()
        .removePendingNotificationRequests(
            withIdentifiers: ["due:" + eventID]
        )
}
~~~

`removePendingNotificationRequests` xử lý **pending**, không nhất thiết xóa thông báo đã nằm trong notification center; cần xem thêm `removeDeliveredNotifications(withIdentifiers:)` nếu UX/policy yêu cầu dọn delivered notification tương ứng. Không xóa tất cả notifications của app chỉ vì một phiếu hoàn thành.

### 17.4. Local reminder có thể lỗi thời

~~~text
T0: lập lịch INSP-204, 16:00
T1: user hoàn thành INSP-204 trên tablet lúc 15:00
T2: iPhone offline không biết thay đổi
T3: 16:00 local reminder xuất hiện
~~~

Đây là giới hạn **một bản lịch đã được lập offline**. Giảm rủi ro bằng reconciliation khi có mạng/foreground, TTL/expiry và fetch trạng thái mới nhất khi tap; không hứa local notification luôn đồng bộ tuyệt đối giữa thiết bị.

### 17.5. Scheduled Summary không là lỗi app

Nếu iOS gom thông báo routine vào Summary hoặc Focus trì hoãn hiển thị, app không nên gửi lại cùng event bằng một loại khác để ép banner hiện ngay. In-app inbox và trạng thái phiếu giữ thông tin thực.

## 18. iOS: nhận response và điều hướng có kiểm soát

### 18.1. UNUserNotificationCenterDelegate

Hệ thống gửi response tương ứng với user tap body/default hoặc một custom action. Phần xử lý cần:

~~~text
Receive UNNotificationResponse
  -> inspect actionIdentifier
  -> read event ID / entity ID (untrusted input)
  -> route to correct NotificationActionHandler
  -> authenticate/authorize
  -> navigate or execute idempotent command
  -> call completion handler according to API contract
~~~

Không trực tiếp render màn detail dựa vào `content.userInfo["title"]`, bởi payload có thể đã cũ và dữ liệu không qua business validation.

### 18.2. Phân biệt action identifiers

~~~swift
import UserNotifications

enum UserActionIntent {
    case openInspection(id: String)
    case snoozeInspection(id: String, eventID: String)
    case dismiss
    case unsupported
}

func parseNotificationAction(
    _ response: UNNotificationResponse
) -> UserActionIntent {
    let info = response.notification.request.content.userInfo
    let inspectionID = info["inspection_id"] as? String
    let eventID = info["event_id"] as? String

    if response.actionIdentifier ==
        UNNotificationDismissActionIdentifier {
        return .dismiss
    }
    guard let inspectionID,
          !inspectionID.isEmpty,
          inspectionID.count <= 128 else {
        return .unsupported
    }

    switch response.actionIdentifier {
    case UNNotificationDefaultActionIdentifier,
         InspectionNotificationID.openAction:
        return .openInspection(id: inspectionID)

    case InspectionNotificationID.snoozeAction:
        guard let eventID, eventID.count <= 128 else {
            return .unsupported
        }
        return .snoozeInspection(
            id: inspectionID,
            eventID: eventID
        )

    default:
        return .unsupported
    }
}
~~~

Đây là **pure mapping function**, không tự xử lý network/UI hay xác thực; các caller cần giữ `UNUserNotificationCenterDelegate` sống từ lúc app init, đăng ký category sớm và chuyển intent vào coordinator được giữ bền vững. Dismiss callback chỉ có khi cấu hình/category và OS hỗ trợ việc quan sát dismiss, không phải mọi swipe.

### 18.3. Delegate completion và background time

Handler của `userNotificationCenter(_:didReceive:withCompletionHandler:)` cần gọi completion handler theo contract và không giữ vô thời hạn đợi network. Với action có thể xử lý offline, ghi nhận command bền vững trong thời gian được OS cho phép, rồi thực thi khi có mạng. Nếu không thể đảm bảo hoàn thành trong execution budget, app nên mở màn hình foreground hoặc báo pending, không khai “Đã nhắc sau” khi DB/server chưa xác nhận.

### 18.4. Foreground presentation có policy riêng

Khi app đang foreground, bạn có thể chọn hiển thị banner/sound cho notification qua `willPresent` delegate hoặc chỉ cập nhật UI in-app. Nếu người dùng đang xem chính INSP-204, thường có thể **không phát banner lặp**, nhưng phải cân nhắc trường hợp cảnh báo vận hành khác thực sự cần chú ý.

### 18.5. Scene lifecycle và deep link sau login

Với SwiftUI nhiều scene:

- Notification action có **target ID và operation ID**, không phải references tới một View instance.
- App/scene coordinator nhận pending route, chờ account initialization.
- Nếu user chưa đăng nhập, hoàn tất login trước khi fetch detail.
- Nếu phiếu không còn quyền, hiện NotAvailable/Forbidden.
- Không điều hướng hai lần khi cả notification delegate và scene restoration cùng xử lý.

### 18.6. Không dựa vào một global Boolean `isFromNotification`

Hai notifications có thể được nhấn gần nhau, hoặc app có nhiều windows. Dùng **intent queue/ID/consumed flag** theo lifecycle đúng; một Boolean có thể làm mất target thứ hai hoặc mở sai phiếu.

## 19. APNs: transport headers khác interruption level

### 19.1. Ba thuộc tính dễ nhầm

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `apns-priority` | 5, 10 (tùy push type) | Mức ưu tiên **vận chuyển** tại APNs |
| `aps.interruption-level` | passive, active, time-sensitive, critical | Mức **gián đoạn khi hiển thị** trên iOS |
| `apns-push-type` | alert, background... | Loại push, ảnh hưởng yêu cầu APNs headers |

**Một notification active không cần APNs priority 10 trong mọi hoàn cảnh**; mức transport phải theo loại message/API và ý nghĩa độ trễ. **apns-priority=10 không tự nâng thông báo thành Time Sensitive/Critical**.

### 19.2. Cấu trúc APNs minh họa

Đây là ví dụ payload **giản lược** cho một alert thông thường qua backend được cấu hình APNs đúng:

~~~json
{
  "aps": {
    "alert": {
      "title": "Có phiếu mới",
      "body": "Mở ứng dụng để xem nhiệm vụ được giao."
    },
    "category": "INSPECTION_DUE_V1",
    "interruption-level": "active"
  },
  "type": "inspection_assigned",
  "inspection_id": "INSP-204",
  "event_id": "EV-02"
}
~~~

JSON này là **payload body**, còn APNs headers như `apns-push-type`, `apns-topic`, `apns-priority` được cấu hình ở transport request tương ứng. Category ở ví dụ cần khớp ý nghĩa category đã đăng ký; nếu app có loại “assigned” riêng nên tạo category riêng, không dùng category nhắc hạn chỉ vì code ví dụ có sẵn.

### 19.3. iOS không có “channel” giống Android

Trên iOS, notification **categories** chủ yếu định nghĩa **các hành động có thể làm**, không tương đương Android channel với importance người dùng tùy chỉnh. iOS có hệ thống permission, Focus, interruption levels và app notification settings riêng. Backend cần ánh xạ **business notification type → Android channel** và **→ iOS interruption/category** theo policy nền tảng, không cố dùng một field `priority=HIGH` cho tất cả.

### 19.4. Background/silent pushes không thay scheduler

Một background update push có thể được dùng như tín hiệu **nên đồng bộ lại** nếu OS cho phép, nhưng không đảm bảo chạy đúng từng phút, đặc biệt khi user force quits, app bị hạn chế nền, pin yếu hoặc mạng không ổn. Nếu inbox/phiếu phải chính xác, đồng bộ khi app mở và dùng persistence/repository làm nguồn tin cậy.

### 19.5. APNs token không là user ID

Device token có thể đổi trong lifecycle. App phải cập nhật token mapping khi OS báo mới; backend quản lý:

~~~text
platform: iOS
app bundle/environment
device token (secret-ish delivery address)
authenticated account/tenant association
last seen/consent status
revoked/unregistered state
~~~

Không log token đầy đủ, không dùng token như cơ chế xác thực người dùng, và không gửi push của account A tới token đã chuyển sang account B.

### 19.6. Provider “accepted” không là user acknowledgment

APNs nhận request không chứng minh thiết bị hiển thị banner, user đọc, hay command hoàn tất. Quá trình nhận/hiển thị còn phụ thuộc quyền OS/Focus/network/device. Với incident cần ACK, phải xây domain state và escalation riêng.

## 20. Kiến trúc backend: từ domain event đến notification decision

### 20.1. Đừng gọi FCM/APNs trực tiếp từ transaction nghiệp vụ

Ví dụ phân công phiếu:

~~~text
DB transaction: assign INSP-204 to user U7
  -> domain event persisted / outbox record
  -> transaction commits
  -> notification policy worker loads event
  -> checks current assignee, preferences, dedup/expiry
  -> creates in-app inbox row
  -> sends to registered eligible devices (best effort)
~~~

Nếu server gửi push **trước khi DB commit** rồi transaction rollback, người dùng nhận thông báo cho phiếu không hề tồn tại. Nếu DB commit nhưng server process chết trước gửi, **transactional outbox** giúp retry mà không phải lặp business action.

### 20.2. Sơ đồ xử lý

~~~mermaid
flowchart TD
    DOMAIN["Business transaction"] --> OUTBOX[("Transactional outbox")]
    OUTBOX --> POLICY["Notification policy engine"]
    PREF[("User preferences / on-call schedule")] --> POLICY
    ENTITY[("Current entity state + permissions")] --> POLICY
    POLICY --> SUPPRESS["Suppress / delay / digest"]
    POLICY --> INBOX[("Durable in-app inbox")]
    POLICY --> DELIVERY[("Delivery attempts")]
    DELIVERY --> FCM["FCM / Android"]
    DELIVERY --> APNS["APNs / iOS"]
    DELIVERY --> METRICS["Provider acceptance / errors"]
    FCM --> CLIENT["App action / deep link"]
    APNS --> CLIENT
    CLIENT --> AUTH["Authentication + authorization"]
    AUTH --> CMD["Idempotent domain command"]
    CMD --> DOMAIN
~~~

**Notification policy worker** phải chống concurrent processing của cùng event, có unique business keys, retry/backoff và dead-letter/diagnostics phù hợp. Đừng để việc gửi notification thất bại làm rollback phiếu đã phân công nếu business contract không yêu cầu điều đó.

### 20.3. Model event có thể kiểm thử

~~~json
{
  "eventId": "EV-02",
  "type": "inspection_assigned",
  "tenantId": "TEAM-DEMO",
  "entityType": "inspection",
  "entityId": "INSP-204",
  "revision": 7,
  "occurredAt": "2026-12-15T03:00:00Z",
  "expiresAt": "2026-12-16T03:00:00Z",
  "recipientPolicy": "current_assignee",
  "payloadSchemaVersion": 1
}
~~~

**Ví dụ synthetic.** `recipientPolicy` chỉ là một mô tả; **backend phải thực sự resolve người nhận từ quyền/trách nhiệm hiện hành**. Không tin recipient list do client gửi khi phát event.

### 20.4. Template theo version và ngôn ngữ

~~~text
Template inspection_assigned@v3
  vi: "Bạn có một phiếu mới được giao."
  en: "A new inspection is assigned to you."
  type: operational
  primaryAction: OPEN_INSPECTION
  defaultInterruption: normal
  privacy: generic
~~~

Ở backend cần biết user locale/preferences theo quy định. Nếu push được hiển thị trực tiếp bởi OS, nội dung đã chọn locale có thể bị cũ khi user đổi ngôn ngữ; app phải có chiến lược fallback và không lưu nội dung dịch thành business state duy nhất.

### 20.5. Template changes và migration

Nếu action `SNOOZE_30_MIN` đổi thành `SNOOZE_UNTIL_SHIFT`, những notifications cũ có thể vẫn tồn tại trên điện thoại. Action parser nên version/compatibility có thời hạn hoặc xử lý unknown action an toàn. Không để unknown ID tự thực hiện một command khác.

### 20.6. Single source of truth

~~~text
InspectionRepository:
  INSP-204 status=Completed, revision=8

Old notification:
  INSP-204 status=Open, revision=7
~~~

Khi user mở, revision 8 thắng. Notification là **gợi ý đến thông tin**, không là dữ liệu authoritative. Nên dọn/cập nhật banner cũ khi biết state mới, và hiển thị rõ nếu push stale.

### 20.7. Nhiều thiết bị, một ý định

Người dùng có Android phone và iPad, mỗi thiết bị có token riêng. Backend có thể phát cùng event ra cả hai. Nếu người dùng bấm “Nhắc sau” ở iPad, domain command snooze có **idempotency key** và app Android sau khi sync phải cập nhật reminder. Không coi mỗi notification instance là một công việc độc lập.

## 21. Deduplication, TTL và cập nhật thay vì spam

### 21.1. Bốn khái niệm cần tách

| Cơ chế | Mục đích | Không làm được |
| --- | --- | --- |
| **Dedup business key** | Không xử lý lặp cùng notification decision | Không tự xóa banner đã hiện trên OS |
| **Transport collapse** | Gộp/thay message đang đợi delivery theo provider | Không bảo đảm exactly-once |
| **OS notification ID/group** | Cập nhật/gom notifications trên thiết bị | Không đồng bộ domain ACK |
| **TTL/expiry** | Ngăn đưa thông tin quá cũ | Không xóa historical record đúng nghĩa |

### 21.2. Ví dụ 30 thay đổi trạng thái trong 1 phút

~~~text
EQ-710 telemetry:
  t=00: normal
  t=05: alert
  t=10: normal
  t=15: alert
  ...
  t=60: alert
~~~

Không nên gửi một banner mỗi lần threshold đổi. Backend incident engine cần **hysteresis/debounce/verification**, rồi quyết định event nghiệp vụ duy nhất:

~~~text
Incident INC-710-01 created
  -> notify on-call operator once
  -> update the same incident if severity changes
  -> send meaningful escalation only by policy
  -> resolve when confirmed, cancel outdated reminder
~~~

### 21.3. Dedup key ví dụ

~~~text
inspection_due:
  recipientId + inspectionId + dueDateVersion

assignment:
  recipientId + entityId + assignmentRevision

incident:
  recipientId + incidentId + escalationStage
~~~

**Không dùng chỉ `inspectionId` làm dedup vĩnh viễn**: một phiếu có thể hợp lệ để nhắc lại ở một deadline mới. Nhưng cũng không dùng random UUID cho mọi retry, vì như vậy dedup không nhận ra bản lặp.

### 21.4. Expiry kiểm lại trước gửi

~~~text
Queued due notification at 08:00
Worker begins send at 10:00
Inspection completed at 09:00
~~~

Policy worker phải query/cross-check state hoặc dùng version/expiry để loại message lỗi thời trước khi gửi. Dù có race sau lần kiểm, client vẫn phải fetch current status khi user tap.

### 21.5. TTL cần dựa vào ý nghĩa

Một thông báo “Ca trực bắt đầu trong 10 phút” hết giá trị sau ca trực; không nên xếp hàng 28 ngày rồi gửi khi user bật máy. Một “Báo cáo tuần đã sẵn sàng” có thể còn hữu ích nhiều ngày, nhưng thường là passive/digest.

Định nghĩa:

~~~text
expiresAt: business timestamp
transportTTL: interval supported by provider <= policy lifetime
inAppRetention: different policy, maybe longer
~~~

**Không đặt TTL = 0 cho mọi loại**: tùy transport, giá trị 0 có thể có nghĩa bỏ ngay nếu chưa thể giao. Chọn theo API và mục đích thực.

### 21.6. Retry không tạo thêm notification mới

Backend outbox có thể retry khi FCM báo lỗi tạm. Nếu cùng decision, giữ stable dedup key/notification ID và history attempts. Nếu provider đã nhận nhưng response bị mất, retry có thể gây delivery trùng; client dùng stable event ID và OS notification ID để tránh nhân đôi visible instances khi có thể.

### 21.7. Khi user đọc trên thiết bị khác

Nếu notification đã được người dùng xử lý:

- Update server read/ack state.
- Khi thiết bị khác sync, dismiss/update banner phù hợp và inbox.
- Không tự xóa lịch sử khi tổ chức cần audit/retention.
- Nếu offline, hiển thị “chờ đồng bộ” khi action được enqueue, không tuyên bố server accepted.

## 22. Quiet hours, giờ trực và tùy chọn của người dùng

### 22.1. User preference không chỉ có On/Off toàn cục

Ví dụ một màn quản lý:

~~~text
Thông báo
  [x] Phiếu mới được giao
  [x] Nhắc hạn công việc
  [x] Cảnh báo vận hành khi đang trực
  [ ] Tổng hợp hàng tuần

Giờ yên tĩnh cho nhắc thông thường
  22:00 -> 07:00 (múi giờ theo người dùng)

Nhắc trước hạn
  24 giờ | 2 giờ | Tắt
~~~

App preferences **bổ sung** quyền OS, không thay hoặc ghi đè được channel/Focus/permission. Nếu user bật loại cảnh báo trong app nhưng tắt OS notifications, phải giải thích khác nhau, không giả trạng thái “bật xong”.

### 22.2. Quiet hours không thể chỉ so chuỗi thời gian

Một quiet window **22:00–07:00** băng qua nửa đêm. Điều kiện sai:

~~~text
22 <= hour < 7  // không có giờ nào thỏa
~~~

Một policy hợp lý:

~~~text
quiet if localTime >= 22:00 OR localTime < 07:00
~~~

Nhưng cần giải quyết **ngày địa phương, daylight saving, timezone, lịch làm việc** và kỳ vọng khi user đi du lịch. Không giả mọi ngày dài đúng 24 giờ.

### 22.3. Timezone ownership

Các khả năng:

- Quiet hours đi theo **múi giờ hiện tại của người dùng**.
- Quiet hours cố định theo **địa điểm làm việc**.
- Lịch ca trực theo **múi giờ cơ sở**.

Phải chọn một policy có thể giải thích. Nếu user đổi múi giờ, số giờ im lặng có thể thay đổi theo policy. Lưu IANA timezone ID khi cần, không chỉ offset như GMT+7 (không đủ cho DST/vùng thời gian tương lai).

### 22.4. Kịch bản ca trực

~~~text
User U7:
  On-call: 08:00–16:00
  Quiet hours personal: 22:00–07:00
  Assigned routine tasks: yes
  Operational incident notifications: when on-call
~~~

EV-03 xuất hiện 18:00: backend phải resolve **người thực sự đang trực lúc 18:00**, không gửi “cảnh báo high” cho U7 chỉ vì U7 có quyền truy cập thiết bị. Nếu có quy tắc escalation ngoài ca, nó phải được thiết kế/duyệt riêng.

### 22.5. Escalation không phải “gửi lại 100 lần”

Một flow được phê duyệt có thể:

~~~text
INC-710-01 verified
 -> notify primary on-call
 -> await explicit ACK for X minutes
 -> if no ACK, escalate to designated backup through agreed channel
 -> record timestamps/recipients/actions
 -> resolve on backend
~~~

X phút là tham số do tổ chức định nghĩa theo risk; không suy từ tốc độ FCM. **Không coi push delivery receipt là người trực đã ACK**.

### 22.6. Server và OS preferences có thể không đồng bộ

Server có thể biết user đã tắt “weekly digest” trong app nhưng **không thể luôn biết chính xác** trạng thái Focus, channel mute hoặc presentation settings trên OS. Client có thể báo khả năng nhận OS notifications nếu hợp lệ, nhưng đừng giả server kiểm soát hoàn toàn Focus/Notification Summary.

### 22.7. Không làm phiền người dùng khi họ đang thực hiện tác vụ

Nếu user đang hoàn thành INSP-204 và notification vừa đến:

- In-app screen có thể cập nhật trạng thái nhẹ.
- Có thể suppress duplicate banner trong foreground.
- Không đẩy user ra khỏi form hoặc làm mất dữ liệu chưa lưu.
- Với verified operational incident khác, cân nhắc UI in-app alert có mức gián đoạn tương xứng và không phụ thuộc marketing preferences.

### 22.8. Respect notifications disabled

Khi user tắt toàn bộ notifications:

- App vẫn xử lý dữ liệu nghiệp vụ.
- Có thể dùng in-app inbox và trạng thái công việc.
- Chỉ đề xuất enable qua giải thích minh bạch khi user chủ động quản lý notification settings.
- Không lách bằng âm thanh từ app background hoặc spam một kênh khác.

## 23. Local reminders, lịch và múi giờ

### 23.1. “Nhắc sau 30 phút” khác “nhắc 8:00 sáng”

| Ý định | Kiểu thời gian | Hướng xử lý |
| --- | --- | --- |
| Nhắc sau 30 phút | Relative duration | Sau 1.800 giây theo policy |
| Nhắc 08:00 sáng mai | Wall-clock local date/time | Calendar/timezone và DST |
| Nhắc trước deadline 2 giờ | Absolute deadline - duration | Dựa deadline nguồn tin cậy |
| Nhắc đầu ca | Work schedule | Lịch ca, timezone cơ sở và phân công hiện hành |

Không lưu chỉ một trường `time="08:00"` rồi kỳ vọng đủ để lập lịch đúng trên mọi timezone.

### 23.2. Phân biệt deadline và thời điểm gửi

~~~text
dueAtUtc = 2026-12-16T09:00:00Z
remindBefore = 2 hours
remindAtUtc = 2026-12-16T07:00:00Z
~~~

Đây là bài tính thời gian theo UTC với dữ kiện giả định, không phải thời điểm hiện tại của bất kỳ người dùng nào. Nếu app hiển thị theo local timezone, format tại UI với locale/timezone được xác định, không thay đổi `dueAtUtc`.

### 23.3. Deadline thay đổi phải hủy lịch cũ

~~~text
Revision 7: due 16:00 -> reminder 14:00
Revision 8: due 18:00 -> reminder 16:00
~~~

Khi nhận revision 8, phải **cancel/update** reminder 14:00 nếu còn pending và tạo lịch mới. Nếu notification 14:00 đã hiển thị do offline race, khi user mở phải fetch revision 8.

### 23.4. DST, leap day, đổi giờ máy

Khi lập lịch theo ngày/giờ địa phương:

- Có giờ **không tồn tại** trong ngày chuyển sang DST.
- Có giờ **bị lặp** khi chuyển từ DST về standard.
- User có thể đổi timezone hoặc clock thủ công.
- Năm nhuận có ngày 29/2.

Vì vậy cần contract cho ambiguous/nonexistent local times (chọn occurrence nào, chuyển sang giờ nào), test với timezone có DST dù người học hiện đang ở khu vực không có chuyển giờ.

### 23.5. Thời gian chạy không bảo đảm chính xác tuyệt đối

OS có thể trì hoãn local reminder do power management, notification controls hoặc điều kiện hệ thống. Với deadline yêu cầu xử lý an toàn **đúng phút/giây**, không coi một local notification là cơ chế realtime có SLA độc lập; phải có quy trình vận hành.

### 23.6. Lịch offline và thay đổi từ server

Một iPhone offline suốt hai ngày không thể biết phiếu đã được chuyển cho người khác nếu nguồn cập nhật chỉ có trên server. Vì thế:

- Lập lịch có thời gian sống hợp lý.
- Reconcile khi app được mở/có mạng.
- Hủy lịch khi biết domain trạng thái thay đổi.
- Khi tap, tránh thực hiện action dựa vào state cũ.

## 24. An toàn thông tin và lock-screen actions

### 24.1. Những nơi payload có thể xuất hiện

- Màn hình khóa và notification history.
- Đồng hồ/thiết bị đeo và connected device surfaces.
- Bản sao provider logs/analytics nếu nhóm tự gửi.
- Debug console hoặc bug report nếu app log payload.
- Local OS notification store và backup/diagnostics theo nền tảng.

Do đó dữ liệu nên được **minimize ngay khi tạo payload**. Không tự gửi ảnh hiện trường, địa chỉ riêng tư, tên bệnh nhân, access tokens, secret URLs hoặc lý do sự cố bí mật vào title/body.

### 24.2. Android visibility/publicVersion

Android hỗ trợ mức hiển thị và public version cho trường hợp lock screen. Ví dụ định hướng:

~~~kotlin
val notification = NotificationCompat.Builder(
    context, NotificationChannels.ASSIGNMENTS
)
    .setSmallIcon(R.drawable.ic_notification)
    .setContentTitle("Có một phiếu mới")
    .setContentText("Mở ứng dụng để xem chi tiết.")
    .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
    .build()
~~~

**Không dựa duy nhất vào `VISIBILITY_PRIVATE` để bảo vệ nội dung**: OS/user settings và nơi khác hiển thị có thể khác nhau. Dùng generic content ngay trong payload khi dữ liệu nhạy cảm; nếu cần `publicVersion`, phải kiểm trải nghiệm màn khóa trên thiết bị thực.

### 24.3. iOS hidden previews

iOS có notification preview settings và category options hỗ trợ placeholder phù hợp khi previews bị ẩn. Không coi việc user có Face ID/Touch ID là lý do được ghi toàn bộ thông tin mật vào `UNMutableNotificationContent.body`; hãy giữ nội dung ngắn, không tiết lộ danh tính/địa điểm nhạy cảm nếu không cần.

### 24.4. Mở khóa trước hành động nhạy cảm

Trên Android có cơ chế yêu cầu thiết bị được unlock trước khi một notification action thực hiện (API tương ứng, ví dụ action builder authentication required trên bản OS hỗ trợ). Trên iOS có tùy chọn authentication liên quan action, và action có thể mở app để xác thực theo UX. Nhưng **mở khóa thiết bị không thay backend authZ**. Command có hậu quả vẫn phải check account/session/roles và có thể cần xác nhận riêng.

### 24.5. Payload và identifier cần kiểm

~~~text
inspectionId:
  max length / permitted character set
  must resolve under current tenant
  not a raw URL or SQL fragment

eventId:
  valid schema / version
  not proof of authorization

actionIdentifier:
  strict allowlist
  unknown -> ignore / show safe UI
~~~

Không nối raw payload ID vào file path, SQL string hoặc URL không encode. Server cũng phải reject ID không thuộc tài khoản.

### 24.6. OS action không nên auto-accept quyền của user khác

Nếu người dùng nhận được notification trên shared device rồi account thay đổi, phải chặn action của account cũ. Một PendingIntent hoặc iOS action response không tự bảo đảm user hiện tại là người được phân công trong event.

### 24.7. Xóa token và liên kết đăng ký khi logout

Khi logout/chuyển tài khoản:

- Hủy hoặc cập nhật backend association của token theo contract.
- Không hiển thị sensitive notifications của account cũ nếu có thể cleanup.
- Giữ logic auth ở client khi tap notification cũ.
- Xử lý token rotation, uninstall/invalid token và nhiều devices.

Đừng gửi một push test trực tiếp tới tất cả tokens đã từng gắn với user trong nhiều năm.

## 25. Hành động offline, idempotency và sự thật sau retry

### 25.1. Action “Nhắc sau” khi không có mạng

~~~text
User taps snooze on phone while offline.
App stores:
  commandId = CMD-11
  target = INSP-204
  eventId = EV-01
  snoozeUntil = local timestamp + 30min
  status = PendingSync

After network restored:
  worker sends CMD-11
  backend checks auth + current revision + deadline
  backend accepts or rejects
  client shows actual outcome
~~~

Đây là **mô hình offline-first**, chỉ dùng nếu business contract cho phép xử lý trì hoãn. Nếu snooze có giá trị trước một deadline cứng 5 phút, chờ mạng 2 giờ sẽ không còn nghĩa; backend phải trả **Expired/Conflict**, không tự nói đã thành công.

### 25.2. Ba trạng thái khác nhau

| State | Ý nghĩa |
| --- | --- |
| `QueuedLocally` | Thiết bị đã lưu ý định, backend chưa xác nhận |
| `AcceptedByServer` | Server đã áp command hợp lệ |
| `RejectedOrExpired` | Lệnh không còn được phép/không còn ý nghĩa |

Khi user bấm action, không hiển thị “Đã nhắc sau” như một **sự thật server** nếu mới chỉ enqueue. Có thể nói “Đã lưu yêu cầu, sẽ đồng bộ khi có mạng”.

### 25.3. Idempotency key

Một key:

~~~text
tenantId + userId + eventId + actionType + actionOccurrenceId
~~~

Giúp server nhận ra **retry cùng một ý định**. Nhưng user cố ý snooze lần hai sau khi lần đầu có hiệu lực có thể là **hành động mới**; đừng dùng một key vĩnh viễn làm vô hiệu mọi lần snooze sau. Domain policy nên giới hạn số lần/khung thời gian nếu cần.

### 25.4. Expected revision

~~~text
Client observed INSP-204 revision=7.
Client requests snooze based on revision=7.
Server now has revision=8, status=Completed.
~~~

Server phải từ chối hoặc trả outcome “Không còn cần nhắc”, không tạo reminder mới cho phiếu đã hoàn thành. Idempotency xử lý bản lặp; **optimistic concurrency và validation** xử lý trạng thái đã đổi.

### 25.5. Đừng làm action có hậu quả khi user chỉ mở app

Tap body “Xem cảnh báo” chỉ là **navigation intent**, không tự đánh dấu cảnh báo đã được nhận trách nhiệm. Nếu tổ chức cần ACK, có nút **“Tôi đã nhận cảnh báo”** trên màn chi tiết sau khi hiển thị đầy đủ thông tin và kiểm quyền.

### 25.6. Audit log riêng với delivery log

~~~text
Delivery log:
  provider accepted attempt at T1.

Interaction log:
  user tapped at T2 (if instrumented).

Business audit:
  backend accepted "ack incident" at T3,
  user ID, entity revision, action ID.
~~~

Không lấy delivery log làm bằng chứng người dùng chịu trách nhiệm pháp lý hoặc đã xử lý một sự cố.

## 26. Notification Policy Engine có thể kiểm thử độc lập

### 26.1. Phân tách policy khỏi API FCM/APNs

Một reducer thuần có thể nhận:

~~~text
DomainEvent:
  type, entityId, revision, expiresAt

RecipientContext:
  authenticated assignee, tenant
  onCall schedule, user preferences
  OS availability reported by client when available

DeliveryContext:
  now, timezone, quiet hours
  prior dedup keys, recent send counters

Result:
  Suppress(reason)
  InAppOnly
  Defer(until)
  Notify(policyType, urgency, actions)
  EscalateAccordingToApprovedPlan
~~~

Việc ra quyết định không nên bị viết cứng trong `FirebaseMessagingService` hay `UNUserNotificationCenterDelegate`, vì các callback đó nằm ở **thiết bị và thời điểm nhận**, không biết chắc mọi business rules của server.

### 26.2. Kotlin: pure policy minh họa

~~~kotlin
import java.time.Instant

enum class NotificationPurpose {
    DueReminder,
    NewAssignment,
    VerifiedIncident,
    WeeklyDigest
}

enum class PresentationPolicy {
    Passive,
    Normal,
    TimeSensitiveCandidate
}

sealed interface NotifyDecision {
    data class Send(
        val purpose: NotificationPurpose,
        val level: PresentationPolicy
    ) : NotifyDecision

    data class Suppress(val reason: String) : NotifyDecision
    data object InAppOnly : NotifyDecision
}

data class NotifyCandidate(
    val purpose: NotificationPurpose,
    val eventExpiresAt: Instant,
    val isRecipientAuthorized: Boolean,
    val isStillRelevant: Boolean,
    val userEnabledPurpose: Boolean,
    val inQuietHours: Boolean,
    val recipientOnCall: Boolean
)

fun decideNotification(
    c: NotifyCandidate,
    now: Instant
): NotifyDecision {
    if (!c.isRecipientAuthorized) {
        return NotifyDecision.Suppress("not_authorized")
    }
    if (!c.isStillRelevant || !c.eventExpiresAt.isAfter(now)) {
        return NotifyDecision.Suppress("expired")
    }
    if (!c.userEnabledPurpose) {
        return NotifyDecision.InAppOnly
    }

    return when (c.purpose) {
        NotificationPurpose.WeeklyDigest ->
            NotifyDecision.Send(
                c.purpose, PresentationPolicy.Passive
            )

        NotificationPurpose.DueReminder,
        NotificationPurpose.NewAssignment ->
            if (c.inQuietHours) {
                NotifyDecision.InAppOnly
            } else {
                NotifyDecision.Send(
                    c.purpose, PresentationPolicy.Normal
                )
            }

        NotificationPurpose.VerifiedIncident ->
            if (c.recipientOnCall) {
                NotifyDecision.Send(
                    c.purpose,
                    PresentationPolicy.TimeSensitiveCandidate
                )
            } else {
                NotifyDecision.Suppress("not_on_call")
            }
    }
}
~~~

**Cố ý đơn giản:** code không có logic defer qua quiet hours, version/dedup, verified incident validation hoặc chính sách escalation thật. `TimeSensitiveCandidate` là **ý định policy**, **không tự cho phép** app dùng iOS Time Sensitive/Critical hay ép Android channel HIGH. Backend phải bảo đảm input `isRecipientAuthorized` và `recipientOnCall` được tính từ dữ liệu tin cậy, không từ client. Bản production nên dùng enum reasons và versioned rules.

### 26.3. Policy không thực hiện side effects

Một function thuần giúp test:

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import java.time.Instant

class NotifyPolicyTest {
    @Test
    fun routineReminderDuringQuietHoursIsNotPushed() {
        val now = Instant.parse("2026-12-15T12:00:00Z")
        val input = NotifyCandidate(
            purpose = NotificationPurpose.DueReminder,
            eventExpiresAt = now.plusSeconds(3600),
            isRecipientAuthorized = true,
            isStillRelevant = true,
            userEnabledPurpose = true,
            inQuietHours = true,
            recipientOnCall = false
        )
        assertEquals(
            NotifyDecision.InAppOnly,
            decideNotification(input, now)
        )
    }
}
~~~

Test này không đòi OS permission/push network. Integration tests sau đó mới chứng minh decision được **map đúng channel/interruptions/transport** và không bị false positive khi user sửa Settings.

### 26.4. Business severity và on-call phải có nguồn rõ

Với verified incident:

- Backend chấp nhận event sau validation/incident engine.
- Lịch trực lấy từ hệ thống phân công đáng tin.
- Recipient hiện hành đã được kiểm authZ.
- Notification policy chọn mức ứng xử.
- Nếu không thể push, backend theo **escalation flow** được phê duyệt.

Nếu client offline không biết ai đang trực, không được tự gửi high alerts tới tất cả nhân viên có app.

### 26.5. Quy tắc phải có test theo version

Ví dụ `notification-policy-v3` đổi “nhắc trước 24h” sang “nhắc trước 2h”. Các tests phải chứng minh những phiếu/schedules khác nhau vẫn được xử lý đúng. Không chỉ thay expected output để cho test xanh mà không giải thích business policy.

### 26.6. Review tính công bằng và mệt mỏi thông báo

Các nhóm ca trực có cường độ khác nhau, người dùng làm việc ở nhiều múi giờ hoặc nhiều thiết bị. Cần đo **notification volume per recipient per shift**, opt-out, dismiss nhanh, và escalation burden để tránh đưa quá nhiều thông báo cho một người chỉ vì một vai trò được gán rộng.

## 27. Telemetry và độ tin cậy: đo điều có chứng cứ

### 27.1. Các mốc có thể quan sát

| Mốc | Nguồn bằng chứng | Không nên suy ra |
| --- | --- | --- |
| DomainEventCreated | Business DB/outbox | Notification đã gửi |
| PolicySuppressed | Policy engine | Người dùng đã chủ động từ chối OS |
| ProviderAccepted | FCM/APNs response | Device chắc chắn nhận |
| ClientReceived | Client callback khi có | Người dùng đã đọc |
| OSPresented | Chỉ nếu có tín hiệu tương ứng | Người dùng chú ý/hiểu |
| NotificationOpened | User tap event nếu instrumented | Business action hoàn tất |
| ActionQueued | Local DB command | Server đã xác nhận |
| ActionAccepted | Server API/audit | Người dùng sẽ không đổi ý |
| IncidentResolved | Domain incident state | Đơn giản chỉ cần xóa banner |

Không phải OS/provider nào cũng cung cấp telemetry cho mọi mốc. **Không điền giả Delivered/Presented vào dữ liệu báo cáo khi không có tín hiệu**.

### 27.2. Chỉ số sức khỏe của hệ thống

- Messages/candidate events theo notification type và recipient.
- Tỷ lệ Suppress, Digest, Defer, Retry.
- Provider accepted/errors, invalid token, rate limiting.
- Độ trễ từ domain event đến provider acceptance (không phải delivered-to-eyes latency).
- Tỷ lệ open/action theo số gửi hoặc số quan sát được, nêu rõ mẫu số.
- Số action rejected vì expired/conflict/permission.
- Notification volume per user per day/shift.
- Tỷ lệ users/channel opt-out (nếu quan sát được hợp lệ).
- In-app inbox load rate/consistency.
- Incident escalation ACK rate theo backend.

### 27.3. Không tối ưu click-through rate bằng mọi giá

Một reminder tốt có thể khiến user **hoàn thành phiếu trước khi phải nhận notification**, giảm số push và giảm cả CTR. Đánh giá trải nghiệm theo outcome:

~~~text
Fewer unnecessary interruptions
 + tasks completed in time
 + verified incidents acknowledged by correct staff
 + low permission opt-out / user complaints
 + privacy-safe telemetry
~~~

Không định nghĩa thành công là “càng nhiều banner có tiếng càng tốt”.

### 27.4. Privacy by telemetry design

Log:

~~~text
eventType=inspection_due
policyVersion=v3
decision=InAppOnly
reason=quiet_hours
deliveryPlatform=android
latencyBucket=100-500ms
~~~

Tránh log:

~~~text
full push body containing customer info
precise GPS or patient data
device token / auth headers
private image attachment URLs
raw free-text responses
~~~

Nếu audit cần actor/entity ID, áp controls/retention riêng, không đưa toàn bộ vào analytics SaaS không liên quan.

### 27.5. Khi provider outage

~~~text
Outbox records persist.
Provider sends fail/rate-limited.
Worker backoff/retry only while messages still relevant.
Expired events suppressed.
In-app inbox still reflects domain state.
Incident escalation proceeds via approved alternate channel.
~~~

Không retry vô hạn một notification cũ sau khi sự cố đã giải quyết; sẽ làm người dùng hoang mang.

### 27.6. Alerting cho chính hệ thống thông báo

Đội vận hành có thể cần cảnh báo nội bộ khi:

- Tỷ lệ provider errors tăng đột biến.
- Backlog outbox quá cũ.
- Token failures tăng sau release.
- Duplicate send volume bất thường.
- High-priority messages bị hạ ưu tiên do dùng sai.

**Không tạo recursive alert loop**: một outage notification subsystem không nên tự đòi gửi hàng nghìn push trên chính hệ thống đó để báo outage.

## 28. Kiểm thử thông báo bằng fake clock, OS và thiết bị thật

### 28.1. Ba tầng kiểm thử

| Tầng | Chứng minh | Không thể tự chứng minh |
| --- | --- | --- |
| **Pure unit** | Mục đích, severity mapping, quiet hours, dedup, action reducer | OS banner sẽ hiện |
| **Android/iOS integration** | Channel/category registration, permission, Intent/UN response, navigation | Mọi thiết bị/Focus/network đều nhận giống nhau |
| **Physical devices + backend** | Push thật, signed release, APNs/FCM config, lock screen, settings, retry | Exactly-once delivery hoặc người dùng chắc đã đọc |

### 28.2. Fake clock cho scheduler

~~~text
Given now = 2026-12-15T12:00:00Z
DueAt = 2026-12-16T12:00:00Z
Reminder policy = before 2 hours
Expected remindAt = 2026-12-16T10:00:00Z
~~~

Tính này thuần dữ liệu; test với injected clock và UTC Instant, không sleep 22 giờ thật. Nhưng test theo giờ địa phương cần timezone/DST/calendar theo policy riêng.

### 28.3. Kịch bản duplicate delivery

~~~text
Delivery attempt #1: accepted, client shows event EV-01
Delivery attempt #2: retry EV-01, client receives again
User taps "Nhắc sau" twice
~~~

Assertions:

- Không có hai banners cùng event khi app có thể dedup OS notification ID.
- Không tạo hai pending commands cho **một lần nhấn được retry**.
- Server idempotency chỉ áp một command occurrence.
- UI báo đúng Queued/Accepted/Rejected.
- Không xóa notification lịch sử khác ngoài ý muốn.

### 28.4. Kịch bản app terminated

~~~text
T0: user đã đăng nhập U7, app foreground.
T1: app chuyển background, process bị kết thúc.
T2: push đến qua OS khi điều kiện cho phép.
T3: user tap body.
T4: process được khởi tạo lại.
T5: session/auth initialized.
T6: app mở INSP-204 nếu còn quyền.
~~~

Test phải verify **back stack, route event consumed once, đúng account/tenant và không để lộ cached detail của user cũ**. Không chỉ nhìn thấy splash rồi đánh dấu pass.

### 28.5. Kịch bản Settings/Focus

1. User tắt app notifications.
2. User tắt riêng channel “Nhắc hạn”.
3. User bật DND/Focus.
4. iOS cho Time Sensitive hoặc không cho Time Sensitive.
5. iOS Scheduled Summary bật/tắt.
6. Android 13 permission denied/granted.
7. User đổi notification sound/vibration.
8. App resume và refresh trạng thái settings.

Không “chữa” bằng cách gửi qua channel/level khác trái lựa chọn user.

### 28.6. FCM/APNs staging vs production

Test push thật cần phân biệt:

- Android debug vs release signing, package/install source và notification channel đã tạo ở bản cũ.
- iOS development vs production APNs environment, bundle identifier, entitlements/provisioning.
- User token rotation, reinstall, logout, account switch.
- Provider message type/transport headers.
- App foreground/background/terminated và OS/scheduler limitations.

Không lấy **test notification từ console gửi thành công** làm bằng chứng app production có cùng config.

### 28.7. Bằng chứng nghiệm thu mỗi ca

~~~text
Test ID
App build + signed configuration
OS/model + notification settings / Focus state
User/account/tenant + relevant preferences (synthetic)
Domain event ID/type/version
Transport provider attempt (sanitized)
Expected channel/interruption/category
Observed banner/actions/inbox and timing
Tap behavior and authenticated destination
Backend command state / audit
PASS, FAIL, NOT_RUN or BLOCKED
~~~

Không chụp màn khóa có dữ liệu khách hàng thật để đưa vào issue công khai; dùng text/IDs synthetic.

## 29. Ma trận 80 ca kiểm thử nghiệm thu

**Cách áp dụng:** Các mã trong phần này là **cases minh họa** cho Field Inspection. Chính sách `24h`, `30 phút`, tên phiếu và ca trực đều là dữ liệu giả định. Khi chạy test, ghi rõ **unit/integration/emulator/simulator/device/backend**, app build, OS, quyền notification, Focus/DND và actual result. Chỉ đánh dấu PASS nếu có assertion kiểm chứng, không chỉ vì ứng dụng không crash.

### 29.1. Mục đích và chính sách gửi

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-01 | User vừa lưu phiếu offline thành công | Inline “đã lưu”, không tạo push vô ích |
| NT-02 | INSP-204 được giao cho U7 | Chỉ recipient hiện hành/được phép được nhắc |
| NT-03 | Phiếu đã Completed trước khi policy worker gửi | Suppress event không còn ý nghĩa |
| NT-04 | Assignment đổi từ U7 sang U8 | U7 không tiếp tục nhận notification về việc đã chuyển |
| NT-05 | Weekly digest có ba cập nhật | Thông báo tổng hợp ít gián đoạn, không ba banners liên tiếp |
| NT-06 | Sync job retry tự phục hồi trong vài giây | Không bắn alert không có action hữu ích |
| NT-07 | Sync thất bại cần user can thiệp | Có UX/action phù hợp, không nói mất bản sao local |
| NT-08 | Incident EQ-710 chưa được xác minh | Không tự đưa vào mức khẩn cấp vượt policy |
| NT-09 | Incident verified, recipient đang trực | Chọn policy operational alert đã phê duyệt |
| NT-10 | Incident verified nhưng recipient không trực | Không gửi sai người, escalation theo lịch |
| NT-11 | User tắt weekly digest trong app | Không gửi digest dù OS notification permission Granted |
| NT-12 | Không có action/giá trị thực | InAppOnly/Suppress, không push chỉ để tăng opens |

### 29.2. Android channels và quyền

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-13 | Android API 26+ app mới cài | Tạo channels đúng ID/name/importance ban đầu |
| NT-14 | App mở lại sau khi channels tồn tại | Không nhân channels trùng |
| NT-15 | User hạ due channel từ DEFAULT xuống LOW | App không nâng lại bằng create channel |
| NT-16 | User tắt riêng due channel | Reminder không chuyển sang alert channel để bypass |
| NT-17 | Android API ≤25 | Builder priority dùng theo policy compatibility |
| NT-18 | Android 13+ chưa cấp POST_NOTIFICATIONS | Xin khi có ngữ cảnh, không silent bypass |
| NT-19 | Android 13 user Denied | App hoạt động, inbox hiển thị; không spam prompt |
| NT-20 | App permission Granted nhưng channel blocked | Preferences UI phản ánh settings thực |
| NT-21 | Android debug và release sign khác | API/channel config và notification tap vẫn đúng |
| NT-22 | Notification icon thiếu resource | Build/QA phát hiện, không ship placeholder hỏng |
| NT-23 | User đổi locale | Channel names/notification text được localize theo policy |
| NT-24 | Do Not Disturb bật | App tôn trọng OS settings, không ép qua kênh khác |

### 29.3. iOS interruption, Focus, categories

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-25 | iOS user chưa quyết định notification | Request đúng lúc user đăng ký chức năng |
| NT-26 | User Denied notifications | Không crash, có inbox/fallback và không prompt lặp vô hạn |
| NT-27 | Weekly digest | `interruptionLevel=.passive` theo policy |
| NT-28 | Routine assignment | `.active` theo policy, không giả emergency |
| NT-29 | Verified urgent on-call alert | Chỉ dùng `.timeSensitive` khi đáp ứng điều kiện và quyền |
| NT-30 | User tắt Time Sensitive | Không tự nâng sang Critical để vượt user |
| NT-31 | Critical không có approved entitlement | Không quảng bá workflow Critical hoạt động |
| NT-32 | iOS Focus đang bật | Hành vi theo OS/interruption, không hứa bypass tuyệt đối |
| NT-33 | Scheduled Summary đang bật | Routine notification có thể xuất hiện muộn, app vẫn đúng |
| NT-34 | Category ID không khớp payload | Test phát hiện actions không hiện |
| NT-35 | App được khởi tạo lại | Categories được đăng ký trước khi cần xử lý action |
| NT-36 | Notification xuất hiện trên Apple Watch/lock screen | Nội dung/hành động không lộ dữ liệu quá mức |

### 29.4. Tương tác, deep links và action

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-37 | Android tap body INSP-204 | Mở đúng ID sau khi session/auth sẵn |
| NT-38 | Android app process bị kill trước tap | Activity khởi tạo, route xử lý một lần |
| NT-39 | iOS tap body từ terminated app | Scene/coordinator mở đúng detail sau auth |
| NT-40 | User đã ở đúng detail INSP-204 | Không tạo nhiều detail duplicate trên back stack |
| NT-41 | Hai notifications liên tiếp có cùng PendingIntent identity | Không ghi đè extras do thiếu request identity |
| NT-42 | User tap "Nhắc sau" hai lần nhanh | Command có idempotency, không tạo hai lịch vô cớ |
| NT-43 | User "Nhắc sau" lúc offline | Lưu QueuedLocally, không báo server Accepted giả |
| NT-44 | User tap “Mở phiếu” đã Completed | Hiển thị trạng thái mới nhất, không tự mở lại nhiệm vụ |
| NT-45 | Account A logout, account B login, tap notification A | Không xem/sửa phiếu A bằng token B |
| NT-46 | Android action receiver chạy khi app process mới | Enqueue work, không làm network trên main thread |
| NT-47 | iOS unknown action identifier | Bỏ/hiển thị fallback an toàn, không chạy lệnh khác |
| NT-48 | Notification action mang lệnh xóa dữ liệu | Yêu cầu mở app/xác nhận/quyền; không xóa một chạm |

### 29.5. Delivery, TTL, dedup và nhiều thiết bị

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-49 | Outbox worker retry cùng EV-01 | Không tạo nhiều decisions/OS banners ngoài policy |
| NT-50 | Provider accepted nhưng thiết bị offline | Backend không đánh dấu user đã đọc |
| NT-51 | FCM normal message đến khi máy Doze | Không hứa delivery tức thì |
| NT-52 | FCM high gửi cho silent background sync | Policy chặn lạm dụng high, không giả user-facing urgent |
| NT-53 | FCM/APNs token expired/invalid | Cleanup token mapping, retry có giới hạn |
| NT-54 | Android nhận notification+data theo background mode | Không hiển thị cùng message hai lần |
| NT-55 | iOS APNs headers không phù hợp push type | Test phát hiện/reject từ provider, không suy priority |
| NT-56 | Event đã hết hạn trước khi worker send | Không gửi stale reminder |
| NT-57 | Collapse nhiều cập nhật của EQ-710 | Chỉ trạng thái mới có ý nghĩa, không mất incident audit |
| NT-58 | Một user có Android và iPad | Một domain event, nhiều delivery attempts scoped |
| NT-59 | User snooze trên iPad, Android sync sau | Không tạo duplicate domain snooze |
| NT-60 | Backend ACK bị mất sau khi action accepted | Retry cùng idempotency key cho cùng occurrence |

### 29.6. Thời gian, preferences và escalation

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-61 | Quiet hours 22:00–07:00 | Logic băng qua nửa đêm đúng |
| NT-62 | Routine reminder lúc 23:00 | Defer/inbox theo preference, không đánh thức |
| NT-63 | User đổi timezone | Nhắc theo policy timezone đã định nghĩa |
| NT-64 | Deadline kéo từ 16:00 sang 18:00 | Cancel/update lịch cũ, không còn reminder 14:00 sai |
| NT-65 | DST giờ 02:30 không tồn tại | Scheduler có policy, không tạo giờ tùy ý |
| NT-66 | DST giờ 01:30 lặp hai lần | Chọn occurrence theo policy đã test |
| NT-67 | User chuyển ca, không trực nữa | Alert gửi đúng người trực mới |
| NT-68 | Verified incident chưa ACK | Escalation sau ngưỡng được phê duyệt, không spam |
| NT-69 | User tắt digest preferences | Backend không gửi digest nữa |
| NT-70 | OS notification settings thay đổi khi app background | UI kiểm lại khi người dùng quản lý notifications |

### 29.7. Riêng tư, khả năng tiếp cận và vận hành

| Mã | Given–When | Điều kiện PASS |
| --- | --- | --- |
| NT-71 | Notification đến trên lock screen | Không hiển thị dữ liệu khách hàng/GPS nhạy cảm |
| NT-72 | Push chứa malformed entity ID | Parser reject, không path traversal/deep link tùy ý |
| NT-73 | Action đến từ account/tenant sai | Backend 403/blocked, không side effect |
| NT-74 | User ẩn preview OS | Nội dung không lộ qua public version/placeholder |
| NT-75 | TalkBack/VoiceOver đọc notification actions | Nhãn có nghĩa, action rõ và trong app có fallback |
| NT-76 | Localized text dài/Dynamic Type | Không phụ thuộc vào text có thể bị cắt để hiểu an toàn |
| NT-77 | Logs/analytics | Không chứa push body nhạy cảm, raw token, credentials |
| NT-78 | Provider outage kéo dài | Outbox retry/backoff; inbox vẫn là nguồn trạng thái |
| NT-79 | Notification volume tăng đột biến | Có metrics/alerting không tự tạo spam loop |
| NT-80 | Physical-device push/Focus test chưa chạy | Báo NOT_RUN/BLOCKED, không ghi “đã xác minh” |

### 29.8. Kịch bản Given–When–Expect minh họa

~~~text
Case ID: NT-42
Given:
  User U7 được phân INSP-204 revision=7.
  Notification event EV-01 đang hiện.
  Action "Nhắc sau 30 phút" có eventId đúng.
When:
  User chạm action hai lần hoặc client retry cùng command.
  Backend nhận cùng idempotency key hai lần.
Expect:
  Một snooze command occurrence được chấp nhận.
  Có đúng một reminder mới theo policy.
  Server không tạo hai lịch và không tự Completed phiếu.
  Client hiển thị QueuedLocally/Accepted đúng trạng thái thật.
  Không có credential/account cross-over.
Evidence:
  Outbox command count + backend audit + reminders DB
  + UI state và log không có dữ liệu nhạy cảm.
~~~

### 29.9. Test chưa chạy khác PASS

Một unit test `NT-42` với fake backend chứng minh reducer/idempotency key logic trong điều kiện giả. Nó **không thay** integration test với backend persistence, và càng không chứng minh notification action hiển thị đúng trên lock screen của Android/iOS. Khi thiếu máy, thiếu signing entitlements, không có account staging hoặc không thể tạo APNs certificate hợp lệ, phải ghi **NOT_RUN/BLOCKED** cho tầng đó, không đổi fake success thành platform PASS.

## 30. Những sai lầm thường gặp

**“Backend có event nào cũng phải gửi push.”** Sai. Cần biết recipient, mục đích, timing và hành động; nhiều event chỉ cần cập nhật in-app state.

**“Thông báo càng rung, càng nhiều âm thanh càng tốt.”** Sai. Làm user mệt mỏi/opt-out, giảm giá trị cảnh báo thật.

**“Thông báo đã gửi nghĩa là người dùng đã nhận.”** Sai. Provider accepted khác delivered/presented/opened.

**“Thông báo được mở nghĩa là công việc đã hoàn tất.”** Sai. Open/navigation khác domain command completed.

**“Push là nguồn sự thật nên không cần inbox/repository.”** Sai. Push có thể mất, bị trễ hoặc bị tắt.

**“Tất cả push đều có thể cam kết giao đúng giờ.”** Sai. OS/network/provider có những hạn chế.

**“Một sự kiện khẩn cấp nghiệp vụ tự cho phép iOS Critical Alert.”** Sai. Critical cần approved entitlement và use case phù hợp.

**“Time Sensitive iOS chắc chắn xuyên mọi Focus/notification settings.”** Sai. User có thể tắt khả năng Time Sensitive; OS quyết định presentation.

**“iOS .active là critical bình thường.”** Sai. Active là mức thông thường, không bypass system controls.

**“Đặt relevanceScore cao giống đặt interruptionLevel cao.”** Sai. Hai API có mục đích khác.

**“APNs priority=10 nghĩa là notification là Critical.”** Sai. Transport priority khác presentation interruption.

**“FCM high priority tạo Android heads-up bất kể channel.”** Sai. OS channel/permission/user preferences quyết định hiển thị.

**“Trên Android 8+, NotificationCompat.PRIORITY_HIGH ép được channel LOW thành HIGH.”** Sai. Importance của channel là cơ chế chính.

**“Tạo lại channel mỗi lần mở app sẽ ghi đè user settings.”** Không. App không được cưỡng ép importance sau tạo.

**“Nếu user tắt channel Nhắc hạn thì gửi qua channel Cảnh báo để đảm bảo nhận.”** Sai. Trái lựa chọn user và phá mục đích channel.

**“Android 13 POST_NOTIFICATIONS Granted nghĩa là mọi channel đang bật.”** Sai. App permission và channel settings khác nhau.

**“Android 12 notification trampoline qua receiver luôn hoạt động.”** Sai. OS hạn chế; content taps nên dùng Activity PendingIntent trực tiếp.

**“FLAG_MUTABLE luôn tiện và an toàn hơn.”** Sai. Dùng FLAG_IMMUTABLE mặc định trừ khi có lý do API rõ.

**“PendingIntent là bằng chứng user đã được backend xác thực.”** Sai. Vẫn phải authN/authZ, validate command.

**“Một PendingIntent getActivity với requestCode cố định cho mọi phiếu là ổn.”** Có thể khiến extras bị ghi đè, mở sai ID.

**“Mỗi notification cần một channel riêng cho đẹp.”** Không nên. Channel phản ánh nhóm tùy chọn của user, không từng instance.

**“Nhắc việc có thể dùng đúng action của sự cố vận hành.”** Chỉ nếu semantics trùng và được version rõ; không tái sử dụng category không phù hợp.

**“UNNotificationCategory trên iOS chính là Android NotificationChannel.”** Sai. iOS category định nghĩa actions; Android channel kiểm soát hành vi hiển thị.

**“Đăng ký UNNotificationCategory sau khi notification đến cũng tự sửa banner đã có.”** Không nên giả định; đăng ký sớm.

**“Action UI bị user vuốt đi tức là họ đã xác nhận nhận việc.”** Sai. Dismiss khác ACK.

**“Tap ‘Mở phiếu’ có thể tự đổi phiếu sang InProgress.”** Không nếu UX chỉ nói mở; command cần intent rõ.

**“Action ‘Xóa’ có thể được thực thi ngay trên lock screen mà không cần bước nào nữa.”** Không phù hợp với thay đổi phá hủy/có rủi ro.

**“User logout rồi notification cũ vẫn có thể chạy command bằng credentials mới.”** Sai. Phải kiểm tài khoản/tenant hiện hành.

**“FCM topic/token là bằng chứng quyền truy cập entity.”** Sai. Quyền phải ở backend và payload phải scope chính xác.

**“Chỉ cần lưu token là sẽ gửi đúng user suốt đời cài đặt.”** Sai. Token rotate/reinstall/account switch và môi trường APNs khác nhau.

**“FCM high dành cho silent sync cứ dùng nhiều sẽ hiệu quả.”** Có thể bị giảm ưu tiên và trái mục đích high; dùng background sync đúng.

**“Collapse key đảm bảo exactly-once domain action.”** Sai. Collapse chỉ xử lý một phần message đang đợi trong transport.

**“TTL=0 hoặc TTL dài nhất luôn tốt.”** Sai. TTL phải khớp lifetime nghiệp vụ và API semantics.

**“Mỗi retry phải có eventId ngẫu nhiên mới.”** Sai nếu cùng một quyết định gửi; sẽ phá dedup.

**“Dedup theo inspectionId vĩnh viễn là đủ.”** Sai. Một phiếu có thể có due revisions/assignees/reminders khác nhau.

**“Notification còn hiện nghĩa là phiếu chắc còn Open.”** Sai. Nội dung có thể stale; fetch mới khi tap.

**“Server có thể biết chính xác OS Focus của user mọi lúc.”** Không. Nhiều settings do OS/user quản lý, không có telemetry đầy đủ.

**“Quiet hours 22:00–07:00 kiểm bằng 22 <= hour < 7.”** Sai. Khoảng qua nửa đêm cần OR hoặc range logic tương đương.

**“Lấy UTC + 7 là đủ cho mọi giờ trực toàn cầu.”** Sai. Cần timezone ID/DST/calendar rules.

**“Một ngày địa phương luôn đúng 86.400 giây.”** Sai ở các vùng có DST, khi lịch cần đúng wall-clock time.

**“Đã enqueue WorkManager nghĩa là server đã xử lý action.”** Sai. QueuedLocally khác AcceptedByServer.

**“Hủy notification đồng nghĩa xóa domain event/audit.”** Sai. OS notification instance và event nghiệp vụ khác nhau.

**“Tính CTR của tất cả ProviderAccepted messages là tỷ lệ người dùng đã thấy.”** Không. Mẫu số và độ bao phủ telemetry phải được diễn giải cẩn thận.

**“In-app notification cho mọi sự cố vận hành là đủ nếu push bị tắt.”** Chưa chắc. Khi cần safety escalation, phải có quy trình/kênh độc lập được tổ chức phê duyệt.

**“Chỉ dùng màu icon và âm thanh để báo mức độ.”** Sai. Cần title/action labels, screen reader và nội dung rõ.

**“Đã kiểm thử bằng emulator thì push trên bản release APNs/Android chắc chắn tương đương.”** Sai. Signing, entitlements, token, provider headers, lock screen và OS thực cần test.

**“Push payload không nhạy cảm vì nó chỉ ở máy user.”** Sai. Có lock screen, wearables, logs, provider stores, screenshot.

**“Một screenshot thấy banner là đủ nghiệm thu.”** Sai. Phải kiểm domain state, route ID, authZ, action idempotency, privacy và user controls.

## 31. Quy trình triển khai và checklist phát hành

### 31.1. Quy trình 20 bước

1. **Liệt kê domain events** (được phân công, sắp đến hạn, cảnh báo được xác minh, đồng bộ thất bại).
2. **Xác định mục đích** và phân biệt inline/in-app/local/remote, quyết định không gửi khi không có giá trị.
3. **Định nghĩa NDR** cho từng loại: recipient, trigger, urgency, action, expiry, preferences.
4. **Chuẩn hóa business severity** độc lập với transport và OS presentation.
5. **Thiết kế Android channels** với names/descriptions dễ hiểu, importance ban đầu tiết chế.
6. **Thiết kế iOS categories/interruption levels** với Critical chỉ khi có entitlement phù hợp.
7. **Chọn transport/message types** FCM/APNs theo API version, ưu tiên chuyển phát phù hợp.
8. **Tạo backend event/outbox** trong transaction nghiệp vụ, có unique keys.
9. **Giải quyết người nhận theo authZ/lịch trực**, không tin token hay client target list.
10. **Thêm preferences, quiet hours, timezone và digest**, tôn trọng lựa chọn OS.
11. **Thiết kế payload tối thiểu**, không chứa secrets/private data.
12. **Đăng ký quyền và categories/channels** theo đúng thời điểm/lifecycle nền tảng.
13. **Thiết kế content tap/action mapping**, dùng stable entity/event IDs.
14. **Thêm auth/authorization/expected revision/idempotency** cho commands.
15. **Thiết kế offline queue**, phân biệt queued và accepted outcomes.
16. **Thêm TTL/collapse/dedup/snooze/cancel**, cập nhật thông báo khi entity đổi.
17. **Đảm bảo in-app inbox/repository** là nguồn trạng thái khi không có push.
18. **Kiểm thử nhiều trạng thái OS**: foreground/background/terminated, Focus/DND, Denied, multiple devices.
19. **Đo metric có bằng chứng, privacy-safe logs và outage fallback**, không tối ưu click bằng mọi giá.
20. **Đối chiếu release build credentials, platform settings và QA evidence**, ghi NOT_RUN nếu tầng chưa test.

### 31.2. Checklist product policy

- [ ] Mỗi loại thông báo có NDR với mục đích rõ.
- [ ] Sự kiện có business event ID và entity/version.
- [ ] Ai được nhận được xác định từ backend hiện hành.
- [ ] Có quy tắc không gửi nếu user đang xem/đã xử lý.
- [ ] Severity không bị dùng làm transport priority duy nhất.
- [ ] Critical/timeSensitive/High chỉ dùng có lý do kiểm chứng được.
- [ ] Có preferences và quiet hours phù hợp mục đích.
- [ ] Có cách xem lại qua in-app inbox.
- [ ] Không spam trùng, có TTL/expiry/snooze policy.
- [ ] Có người sở hữu và review thay đổi notification policy.

### 31.3. Checklist Android

- [ ] Channels có stable IDs và user-facing names/descriptions.
- [ ] Channel importance ban đầu phù hợp; user edits được tôn trọng.
- [ ] Android 13+ POST_NOTIFICATIONS được xin theo ngữ cảnh.
- [ ] App/global channel disabled được phản ánh trong UI preferences.
- [ ] NotificationCompat builder dùng đúng channel và icon resources.
- [ ] Content tap dùng PendingIntent Activity, không notification trampoline.
- [ ] PendingIntent mutability/identity/requestCode được kiểm.
- [ ] Action receiver không làm network dài trên main thread.
- [ ] WorkManager commands có idempotency/tenant auth.
- [ ] FCM transport priority không bị nhầm channel importance.
- [ ] Signed release build nhận/tap đúng, không chỉ emulator debug.

### 31.4. Checklist iOS

- [ ] `UNUserNotificationCenter` authorization được xin khi có giá trị.
- [ ] Không coi permission granted là guaranteed presentation.
- [ ] Category IDs và registered actions khớp payload thực.
- [ ] `.passive/.active/.timeSensitive` được map theo policy.
- [ ] Không ship Critical workflow không có approved entitlement.
- [ ] Focus/Summary/User settings được tôn trọng.
- [ ] Notification response handler được đăng ký sớm và gọi completion đúng.
- [ ] Local notification identifiers ổn định, cancel/update khi entity thay đổi.
- [ ] APNs environment/entitlements/push types/headers được kiểm bản phát hành.
- [ ] Scene, logged-out state và multiple windows không làm mở sai entity.

### 31.5. Checklist backend, quyền riêng tư và vận hành

- [ ] Transactional outbox và retry/backoff an toàn.
- [ ] Đúng account/tenant/recipient/token lifecycle.
- [ ] Payload dùng ID/metadata tối thiểu, không có credentials/private GPS.
- [ ] Delivery attempt không tự đổi trạng thái domain thành Read/ACK.
- [ ] Device action được authenticate/authorize và validate revision.
- [ ] Dedupe/collapse/TTL có ý nghĩa khác nhau và được test.
- [ ] Quiet hours/local timezone/DST có policy rõ.
- [ ] Metrics không bịa Delivered/Presented và không lộ dữ liệu nhạy cảm.
- [ ] Incident escalation không chỉ dựa một kênh mobile push.
- [ ] QA có unit, platform integration, physical device và server contract results.

### 31.6. Tiêu chí sẵn sàng phát hành

~~~text
Purpose:
  Only valuable events become notifications.

User control:
  App/OS preferences, Focus, quiet hours respected.

Priority:
  Android channel, iOS interruption and transport not mixed.

Actions:
  Correct target, auth, idempotency, offline recovery.

Reliability:
  In-app source of truth, outbox/dedup/TTL/escalation.

Privacy:
  Safe lock-screen content, no credentials in payload.

Evidence:
  App signed build, OS/device/back-end tests and observable results.
~~~

**Không phát hành một cơ chế cảnh báo được quảng bá là bảo đảm an toàn** khi mới chỉ có bằng chứng “FCM/APNs accepted”. Các quy trình có SLA/nhân sự trực cần nghiệm thu riêng với tổ chức, không dựa một push best-effort.

## 32. Bài tập thực hành

Các bài tập sử dụng **dữ liệu giả định**; mã sự kiện/phiếu và thời gian chỉ có ý nghĩa trong từng bài, không phải dữ liệu sản xuất hay thông báo gửi đến người dùng thực. Mỗi bài cần trả lời theo mục đích, trạng thái hiện hành và giới hạn nền tảng, không đoán “càng high càng tốt”.

### Bài tập 1 — Quyết định có cần thông báo không

App Field Inspection nhận sáu sự kiện:

~~~text
A. User vừa bấm "Lưu bản nháp" và local DB commit thành công.
B. Manager giao INSP-204 cho user U7.
C. Báo cáo tuần có ba số liệu mới.
D. Ảnh offline đang retry đồng bộ lần thứ hai, user không cần làm gì.
E. Một cảnh báo cảm biến được backend xác minh cần người trực ca.
F. Một lỗi đăng nhập chưa được user thao tác trên thiết bị.
~~~

Với từng sự kiện, chọn **Inline / In-app inbox / Local / Remote push / Không gửi**, giải thích mục đích và hành động. Có cần tự xem E là iOS Critical không?

### Bài tập 2 — Bốn trục priority

Một developer thiết lập:

~~~text
businessSeverity = urgent
FCM transport priority = high
Android channel importance = LOW (user đã chỉnh)
iOS interruption level = active
~~~

Hãy giải thích mỗi thuộc tính tác động đến tầng nào và những gì **không thể suy ra** về banner, âm thanh, Focus hay việc người dùng đã xem.

### Bài tập 3 — Thiết kế Android channel taxonomy

Ứng dụng có các nhóm: **nhắc hạn**, **phiếu mới**, **sự cố đã xác minh**, **tổng hợp tùy chọn**, **lưu offline thành công**.

Hãy đặt channel ID, user-facing name và importance ban đầu, nêu nhóm nào không cần OS notification. Vì sao không tạo channel ID theo từng `INSP-204`?

### Bài tập 4 — Android 13 permission và lựa chọn của user

~~~text
Device: Android 13+
POST_NOTIFICATIONS: Granted
due_reminders_v1 channel: Blocked
ops_alerts_v1 channel: Enabled
~~~

Backend gửi một due reminder. App có được chuyển reminder sang `ops_alerts_v1` để user vẫn nghe tiếng không? UI preferences nên báo điều gì? Nếu runtime permission Denied thì inbox có còn dùng được không?

### Bài tập 5 — PendingIntent identity

Developer dùng cùng requestCode=1, action giống nhau và `FLAG_UPDATE_CURRENT` cho content taps của INSP-204 và INSP-205.

Hãy giải thích vì sao notification A có thể mở nhầm phiếu B và thiết kế lại identity. Khi action cần direct reply, tại sao không mặc định dùng mutable PendingIntent cho mọi trường hợp?

### Bài tập 6 — Tap từ app bị kết thúc

~~~text
T0: User U7 đăng nhập, notification INSP-204 được phát.
T1: Android process terminated.
T2: User tap notification body.
T3: App process khởi tạo lại, session load.
~~~

Hãy mô tả luồng điều hướng đúng, chống mở hai lần, xử lý khi user đã logout hoặc phiếu đã Completed. Tại sao không dùng payload cũ làm source of truth?

### Bài tập 7 — Chọn iOS interruption level

Gán một mức **passive, active, timeSensitive hoặc critical-if-entitled** theo chính sách phù hợp cho:

~~~text
A. Weekly report ready.
B. New routine inspection assignment.
C. Verified on-call operational incident.
D. Real and immediate life-safety alert from qualified app.
E. Sync job tự retry, không yêu cầu user action.
~~~

Với D, nêu điều kiện bắt buộc trước khi dùng Critical và vì sao E không nên tạo banner.

### Bài tập 8 — iOS category/action

Thiết kế category `INSPECTION_DUE_V1` với hai actions **Mở phiếu** và **Nhắc sau 30 phút**.

Trả lời:

1. Nên đăng ký category khi nào?
2. `.foreground` nên áp vào action nào?
3. Payload cần field gì để route?
4. Vì sao Dismiss không tự đồng nghĩa Mark As Read?
5. Khi user chưa đăng nhập, action phải làm gì?

### Bài tập 9 — Time Sensitive và Focus

Người dùng bật Focus và tắt quyền Time Sensitive interruptions cho ứng dụng. Product manager muốn mọi nhắc hạn routine đều có `.timeSensitive` vì hiện tại mở notification quá ít.

Hãy đánh giá đề xuất, nêu khác biệt giữa **business urgency, Time Sensitive, Critical entitlement và Focus user control**. Có thể xem tỷ lệ mở thấp là lý do hợp lệ để bypass không?

### Bài tập 10 — Quiet hours băng qua nửa đêm

Policy:

~~~text
Quiet hours: 22:00 -> 07:00
Local timezone: timezone của user
Reminder type: routine
~~~

Xét các giờ **21:59, 22:00, 23:30, 06:59, 07:00** theo giờ địa phương. Hãy xác định thời điểm nào nằm trong quiet hours và viết điều kiện Boolean không sai cho khoảng băng qua nửa đêm.

### Bài tập 11 — Tính reminder từ deadline

Trong một bài toán độc lập:

~~~text
dueAtUtc        = 2026-12-16T09:00:00Z
remindBefore    = 2 hours
timezone UI     = Asia/Ho_Chi_Minh (UTC+07 cho ví dụ)
~~~

Tính `remindAtUtc` và thời điểm hiển thị theo giờ địa phương tương ứng. Nếu user đổi timezone sau khi local reminder được lên lịch theo giờ 8:00 sáng, phải kiểm lại policy gì?

### Bài tập 12 — DST và lịch địa phương

Một công ty có người dùng ở vùng có DST; sản phẩm hứa “nhắc lúc 02:30 sáng giờ địa phương”. Ở một ngày chuyển DST, giờ 02:30 **không tồn tại**; ở một ngày chuyển khác, 01:30 có thể **xuất hiện hai lần**.

Hãy định nghĩa hai policy có thể kiểm thử cho nonexistent/ambiguous local times. Tại sao `Date()+86400` không bảo đảm “ngày mai cùng giờ”?

### Bài tập 13 — FCM high priority và Android LOW channel

Thông báo cảnh báo EQ-710 được FCM gửi với high transport priority nhưng trên điện thoại user đã đặt channel `ops_alerts_v1` thành LOW.

1. Có thể kết luận chắc nó heads-up không?
2. App có được tạo channel mới để làm user nghe tiếng không?
3. Nếu backend yêu cầu ACK trước 5 phút, cần thêm cơ chế gì?
4. Nếu push provider accepted, server được đánh dấu user đã ACK chưa?

### Bài tập 14 — Collapse, TTL và trạng thái mới nhất

Thiết bị EQ-710 phát:

~~~text
t=0: incident status "Investigating", version=1
t=10: status "Confirmed", version=2
t=20: status "Resolved", version=3
Phone offline from t=0 to t=25.
~~~

Hãy thiết kế policy collapse/TTL để không đưa nhiều cảnh báo đã cũ khi online lại. Khi thiết bị mở app, nó phải đọc trạng thái nào? Collapse key có thay được domain event/audit không?

### Bài tập 15 — Dedup khi backend retry

Một notification quyết định gửi có:

~~~text
recipient=U7
inspection=INSP-204
dueDateVersion=7
eventId=EV-01
~~~

Backend gửi hai lần vì lần đầu mất ACK từ FCM. Hãy chọn dedup key và OS notification ID policy. Nếu deadline đổi lên revision=8, khi nào nên xem đó là reminder mới?

### Bài tập 16 — Hành động snooze offline

~~~text
User taps "Nhắc sau 30 phút" at 14:00 while offline.
App enqueues command CMD-11.
Network restored at 16:30.
Inspection completed on web at 15:00.
~~~

Hãy mô tả trạng thái UI lúc 14:00, server check lúc 16:30, cách trả kết quả và vì sao không tạo reminder 17:00 cho phiếu đã hoàn thành.

### Bài tập 17 — Đổi tài khoản giữa notification và tap

Thiết bị có notification INSP-204 thuộc user U7/tenant A. Sau đó U7 logout, user U8/tenant B login và nhấn notification cũ.

Hãy thiết kế xử lý tại Android Activity hoặc iOS Scene, kiểm credential/backend và cache; nêu những dữ liệu nào không được hiển thị.

### Bài tập 18 — Lock screen privacy

Một notification có body:

~~~text
"Khách hàng X, địa chỉ Y, cảm biến mật EQ-710
đang ở tọa độ 10.123456, 106.654321;
token truy cập: ...".
~~~

Hãy viết lại title/body theo nguyên tắc tối thiểu dữ liệu, đề xuất hành động khi user tap và những nơi khác ngoài màn khóa có thể rò thông tin.

### Bài tập 19 — Đọc metric đúng nghĩa

Báo cáo ngày giả định:

~~~text
Domain events:       1,000
Policy suppressed:   350
Provider accepted:   600
Provider failed:      50
Client received:     420 (chỉ một nhóm SDK có telemetry)
Recorded opens:      120
Server ACK commands:  35
~~~

1. Có thể nói 600 người đã thấy notification không?
2. Tính tỉ lệ `providerAccepted / (providerAccepted+providerFailed)` và nói rõ ý nghĩa.
3. Có thể suy từ 120 opens rằng 120 phiếu đã hoàn thành không?
4. Những chỉ số nào nên theo dõi thêm để đánh giá notification fatigue và outcome?

### Bài tập 20 — Thiết kế thông báo đầu-cuối

Lập **ít nhất 12 ca Given–When–Expect** cho Field Inspection, bao gồm:

- Nhắc hạn routine và cảnh báo verified incident khác nhau.
- Android channels/user disable, Android 13 runtime permission.
- iOS Focus/Time Sensitive và Critical entitlement.
- Deep link khi foreground/background/terminated.
- AuthZ khi account switch và entity đã Completed.
- Retry/collapse/TTL khi mạng yếu.
- Quiet hours, đổi timezone và DST.
- Offline action idempotency.
- Lock-screen privacy và a11y.
- Backend outbox và ACK/escalation.

Với mỗi ca ghi **tier, fixture, OS/build, expected state, bằng chứng được quan sát, dữ liệu riêng tư phải bảo vệ và điều chưa thể khẳng định**. Không tạo tài khoản/token production hoặc push thật tới người dùng ngoài phạm vi test được cho phép.

<details>
<summary>Gợi ý tự đối chiếu 20 bài tập</summary>

**Bài 1:** A → Inline feedback (không push); B → remote push thông thường + inbox nếu U7 được giao và có preferences phù hợp; C → tùy chọn digest/passive; D → in-app sync status, không OS push nếu tự retry; E → verified incident notification tới người đang trực, có quy trình ACK/escalation; F → nếu chỉ là lỗi chưa có user action thì không nên gửi notification bí ẩn; nếu là security event cần user can thiệp phải thiết kế loại riêng. E **không tự là iOS Critical**; critical cần use case được phê duyệt/entitlement phù hợp.

**Bài 2:** Business urgency là domain, FCM high là transport, Android channel LOW thể hiện lựa chọn OS presentation, iOS active là interruption level thông thường. Không thể suy ra heads-up/âm thanh/Focus bypass hay người dùng đã đọc. Android channel LOW do user chỉnh không bị FCM high “nâng” trở lại.

**Bài 3:** `due_reminders_v1` DEFAULT, `assignments_v1` DEFAULT, `ops_alerts_v1` HIGH chỉ nếu event verified và UX cần sớm, `weekly_digest_v1` LOW. “Lưu offline thành công” dùng inline feedback, không cần OS channel. Không tạo channel cho mỗi phiếu vì channel là **tùy chọn hành vi theo loại**, không phải từng instance.

**Bài 4:** Không chuyển due reminder qua ops channel; phải tôn trọng channel đã chặn. UI báo **nhắc hạn đang tắt ở Settings của hệ thống**, vẫn cho user xem inbox, có thể dẫn tới Settings khi user chủ động. POST_NOTIFICATIONS Denied không làm mất database/inbox công việc.

**Bài 5:** Android PendingIntent identity có thể giống nhau nếu chỉ extras khác; `FLAG_UPDATE_CURRENT` cập nhật extras của token được tái sử dụng, gây mở nhầm. Dùng explicit Intent với identity riêng (requestCode hoặc Intent data/action phù hợp), FLAG_IMMUTABLE mặc định; direct reply có thể cần mutable theo API, không dùng mutable đại trà vì tăng bề mặt thay đổi nội dung intent.

**Bài 6:** Content tap đi thẳng tới Activity qua PendingIntent; parse inspectionId/eventId, chờ session init, kiểm account/tenant, fetch revision mới rồi navigate once. Nếu logout thì login trước, nếu Completed hiện detail read-only hoặc thông báo đã hoàn thành. Payload push không authoritative và không tự cấp authZ.

**Bài 7:** A passive, B active, C timeSensitive **chỉ nếu điều kiện policy/use case và user/OS cho phép**, D critical **chỉ khi có approved entitlement và use case thực sự phù hợp**, E không gửi OS notification nếu chỉ là sync retry. Không dùng critical cho alert vận hành thường.

**Bài 8:** Đăng ký category sớm khi app khởi tạo; OPEN_INSPECTION có thể dùng `.foreground`, SNOOZE_30_MIN xử lý theo policy (cần mở UI nếu không an toàn ở background). Payload gồm inspection ID và event ID tối thiểu, không credential. Dismiss ≠ read/ACK. Nếu chưa login, yêu cầu login/authorization trước khi thực hiện command.

**Bài 9:** Tỷ lệ mở thấp không biến mọi nhắc việc thành Time Sensitive. User đã tắt Time Sensitive nghĩa OS preference cần tôn trọng; không đổi sang Critical. Chọn active/summary/inbox và cải thiện relevance, thời điểm, mục đích thực, dedup, không lạm dụng bypass.

**Bài 10:** Trong quiet hours: **22:00, 23:30, 06:59**; ngoài: **21:59, 07:00**. Điều kiện đúng `localTime >= 22:00 OR localTime < 07:00`, với giờ địa phương/timezone và boundary policy nhất quán.

**Bài 11:** `remindAtUtc = 2026-12-16T07:00:00Z`, tương ứng **14:00 ngày 16/12/2026 ở Asia/Ho_Chi_Minh**; deadline tại **16:00 cùng ngày** theo múi giờ này. Khi user đổi timezone, cần biết lịch theo instant tuyệt đối, “8 giờ sáng ở timezone user hiện hành” hay timezone của cơ sở; không tự biến instant thành nhắc 8 giờ ở múi giờ mới nếu policy khác.

**Bài 12:** Nonexistent local time: có thể **dời tới giờ hợp lệ tiếp theo** hoặc **bỏ lần nhắc với thông báo rõ**, theo policy đã công bố. Ambiguous time: chọn occurrence sớm hoặc muộn (hoặc yêu cầu xác nhận), luôn deterministic. `Date()+86400` đo duration tuyệt đối 24 giờ, trong ngày chuyển DST không tương đương “ngày mai cùng giờ địa phương”.

**Bài 13:** Không thể khẳng định heads-up vì channel LOW/OS settings; không tạo channel mới để bypass. Nếu cần ACK trước 5 phút, dùng server-owned incident, watchdog thời hạn, escalation qua người/kênh được phê duyệt. FCM accepted **không** là user ACK.

**Bài 14:** Có thể gộp các cập nhật đang chờ cùng incident key và expiry ngắn, tránh phát alerts không còn hiệu lực sau Resolved. Khi app mở, **fetch version=3 Resolved** từ repository/backend thay vì tin push version=1/2. Transport collapse không xóa audit/domain history hay banner đã hiển thị.

**Bài 15:** Một dedup key ví dụ `recipientId + inspectionId + dueDateVersion`; giữ stable eventId/OS notification mapping cho cùng quyết định, retry không tạo record mới. Revision=8 có deadline/chu kỳ nhắc mới thì có thể là decision mới; đồng thời cancel/update lịch cũ theo policy, không đơn thuần cả hai cùng hiện.

**Bài 16:** 14:00 UI là “Đã lưu yêu cầu nhắc sau, chờ đồng bộ”, không Accepted. 16:30 server thấy INSP-204 Completed revision mới, trả RejectedOrExpired/AlreadyResolved; client dọn pending/hiển thị phù hợp. Không tạo nhắc 17:00 vì không còn nhiệm vụ cần nhắc.

**Bài 17:** Notification route chỉ mang ID; khi tap kiểm current user U8/tenant B rồi fetch theo B. Nếu không được phép, hiển thị NotAvailable/Forbidden và dọn pending route, không show cached title/details của tenant A, không enqueue action dưới credentials U8 cho phiếu A.

**Bài 18:** Title “Có cảnh báo vận hành cần xem”; body “Mở ứng dụng để xem thông tin được phân quyền.” Khi tap, xác thực, kiểm quyền, fetch incident. Không gửi token, GPS, tên khách hàng/thiết bị nhạy cảm trong payload. Có thể rò qua watch, notification history, crash logs, screenshot, push provider diagnostics và thiết bị được đồng bộ.

**Bài 19:** Không, 600 là **provider accepted events/attempts**, không phải số người đã thấy. Acceptance rate trong tổng 650 attempts = `600/650 ≈ 92,31%`; mẫu số ở đây gồm 600 accepted và 50 failed. 120 opens không có nghĩa 120 phiếu Completed. Nên theo dõi opt-outs, volume per user, suppressed/retries, valid business actions, deadline completion, queue latency và errors; diễn giải giới hạn telemetry 420 client-received samples.

**Bài 20:** Kế hoạch đạt yêu cầu khi mỗi ca Given–When–Expect có domain event/recipient policy, channel/category/permission, foreground/terminated navigation, stale entity/auth, app quiet hours/OS Focus, offline retry/TTL/collapse, privacy và backend action audit. Unit test policy không thay platform device test; provider accepted không thay user ACK; ghi NOT_RUN/BLOCKED cho những tầng chưa có bằng chứng.

</details>

## 33. Tài liệu chính thức và đối chiếu theo phiên bản

Những hướng dẫn notification và push có thể thay đổi theo **Android API/target SDK, AndroidX, Firebase Messaging transport APIs, iOS version, APNs headers, Focus và chính sách App Store/Google Play**. Trước khi áp dụng mã vào release, cần kiểm tài liệu chính thức đúng bản build thay vì coi ví dụ trong bài là bộ quy tắc bất biến.

### 33.1. Android

1. **About notifications (Compose/Android):** https://developer.android.com/develop/ui/compose/notifications
2. **Create and manage notification channels:** https://developer.android.com/develop/ui/compose/notifications/channels
3. **Notification runtime permission (Android 13+):** https://developer.android.com/develop/ui/views/notifications/notification-permission
4. **Create a notification and add actions:** https://developer.android.com/develop/ui/views/notifications/build-notification
5. **Notification.Action.Builder/setAuthenticationRequired:** https://developer.android.com/reference/android/app/Notification.Action.Builder
6. **PendingIntent:** https://developer.android.com/reference/android/app/PendingIntent
7. **Notification trampolines restrictions:** https://developer.android.com/about/versions/12/behavior-changes-12#notification-trampolines
8. **WorkManager:** https://developer.android.com/develop/background-work/background-tasks/persistent

### 33.2. Firebase Cloud Messaging

1. **Android message priority:** https://firebase.google.com/docs/cloud-messaging/android-message-priority
2. **FCM message priority across platforms:** https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-priority
3. **Setting a message lifespan / TTL:** https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-lifespan
4. **Understand message delivery:** https://firebase.google.com/docs/cloud-messaging/understand-delivery
5. **FCM REST API:** https://firebase.google.com/docs/reference/fcm/rest/v1/projects.messages

**Lưu ý phiên bản:** Với payload gửi FCM, cần xác minh cách cấu hình AndroidConfig/AndroidConfigV2 và message type/priority theo API đang sử dụng; không suy từ tên field cũ rằng mọi API mới có cùng cơ chế hoặc hành vi.

### 33.3. Apple UserNotifications và APNs

1. **User Notifications framework:** https://developer.apple.com/documentation/usernotifications
2. **Notification interruption levels:** https://developer.apple.com/documentation/usernotifications/unnotificationinterruptionlevel
3. **Apple Human Interface Guidelines — Managing notifications:** https://developer.apple.com/design/human-interface-guidelines/managing-notifications
4. **Defining actionable notification types:** https://developer.apple.com/documentation/usernotifications/declaring-your-actionable-notification-types
5. **UNNotificationCategory:** https://developer.apple.com/documentation/usernotifications/unnotificationcategory
6. **UNUserNotificationCenter:** https://developer.apple.com/documentation/usernotifications/unusernotificationcenter
7. **UNNotificationRequest:** https://developer.apple.com/documentation/usernotifications/unnotificationrequest
8. **Registering your app with APNs:** https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns
9. **APNs provider API:** https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server
10. **Time Sensitive:** https://developer.apple.com/documentation/usernotifications/unnotificationinterruptionlevel/timesensitive
11. **Critical Alerts:** https://developer.apple.com/documentation/usernotifications/unnotificationinterruptionlevel/critical

### 33.4. Câu hỏi trước buổi review

- **Mục đích:** Có một job rõ ràng cho recipient không? Có trường hợp không gửi?
- **Mức độ:** Business severity đã tách OS interruption và transport priority chưa?
- **Nền tảng:** Android channel/user settings và iOS Focus/interruption/entitlement có được tôn trọng không?
- **Actions:** Tap cần điều hướng hay command? Có auth/authorization/idempotency/expected revision không?
- **Thời gian:** Quiet hours, timezone, DST, expiry, cancel và snooze có được xác định không?
- **Trùng lặp:** Outbox retries, FCM/APNs collapse/TTL, OS IDs và business dedup có chức năng riêng rõ chưa?
- **Tin cậy:** Nếu notification bị trễ/mất, người dùng vẫn tìm được dữ liệu trong app không? Có escalation cho sự cố cần ACK không?
- **Riêng tư:** Title/body/tokens/logs/lock screen đã tối thiểu hóa dữ liệu chưa?
- **Kiểm thử:** Có thực hiện với app foreground/background/terminated, Denied, Focus, nhiều tài khoản, hai thiết bị và signed release build chưa?

## Tổng kết

**Thiết kế mục đích, mức độ ưu tiên và hành động từ thông báo** bắt đầu ở câu hỏi **người nhận cần biết gì, vì sao cần biết lúc này và nên làm gì**, chứ không bắt đầu ở `NotificationCompat` hoặc `UNUserNotificationCenter`. Với ứng dụng Android/iOS như Field Inspection, không phải mọi sự kiện đồng bộ hoặc thay đổi dữ liệu đều cần một banner. **Inline feedback, in-app inbox, local reminder và remote push** phục vụ các mục đích khác nhau; trạng thái nghiệp vụ phải ở repository/backend để không phụ thuộc push best-effort.

**Business severity, OS presentation và transport priority là ba quyết định khác nhau**. Android 8+ dùng **notification channel importance** có thể được user chỉnh; Android 13+ có runtime notification permission. iOS có **passive, active, timeSensitive, critical**, trong đó Critical yêu cầu entitlement được duyệt và người dùng vẫn có quyền kiểm soát Focus/thông báo. FCM high/APNs priority không tự bảo đảm heads-up, đọc hay xác nhận nghiệp vụ. Channel và category phải được thiết kế theo nhóm hành động có nghĩa, không dùng quyền cao để lách lựa chọn người dùng.

Mỗi notification có action cần **stable event/entity IDs, deep link an toàn, authentication, authorization, current-state validation, idempotency và xử lý offline**. Nên dùng **transactional outbox, dedup, TTL, collapse, quiet hours, timezone-aware scheduling và inbox** để thông tin không bị trùng, cũ hay gây phiền. Với sự cố vận hành cần trách nhiệm rõ, **ACK và escalation phải do hệ thống nghiệp vụ/quy trình được phê duyệt quản lý**, không suy từ FCM/APNs accepted. Một notification tốt mang lại hành động đúng lúc, bảo vệ lock-screen privacy, tôn trọng quyền người dùng và có bằng chứng kiểm thử theo từng tầng — không chỉ tạo ra nhiều banner.










