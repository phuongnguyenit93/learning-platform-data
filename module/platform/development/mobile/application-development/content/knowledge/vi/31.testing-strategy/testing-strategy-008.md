# Đưa accessibility, localization và bảo mật vào phạm vi kiểm thử

Một ứng dụng di động có thể vượt qua hàng trăm unit tests, chạy ổn định trên Android và iOS, nhưng vẫn thất bại khi người dùng dùng **TalkBack hoặc VoiceOver**, tăng cỡ chữ lên mức tối đa, nhập số thập phân theo thiết lập vùng Việt Nam, hoặc đổi tài khoản sau khi lưu dữ liệu offline. Các lỗi này không phải “ngoại lệ thẩm mỹ”. Một nút xác nhận không thể truy cập bằng trình đọc màn hình khiến người dùng không hoàn thành nghiệp vụ. Một số tiền hoặc thời hạn hiển thị sai làm người dùng quyết định sai. Một tệp đính kèm tài khoản A lộ sang tài khoản B là lỗi bảo mật nghiêm trọng, dù mọi màn hình đều đẹp.

Bài **“Đưa accessibility, localization và bảo mật vào phạm vi kiểm thử”** thuộc chương **Chiến lược kiểm thử** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, offline storage, tác vụ nền và đánh giá giải pháp đa nền tảng. Vì vậy bài tập trung vào **cách lập phạm vi, ưu tiên, thực thi, tự động hóa, thu thập bằng chứng và ra quyết định release** trên cả hai hệ điều hành, không chỉ giới thiệu vài thuộc tính giao diện.

Tình huống xuyên suốt là ứng dụng giả định **FieldNotes**: nhân viên kỹ thuật ghi phiếu **N-102** offline, đính ảnh minh chứng, đồng bộ lên API rồi xuất PDF. **USER-A** thuộc tổ chức **ORG-1**, có quyền đọc N-102. **USER-B** thuộc **ORG-2**, không có quyền đọc N-102; họ có thể đăng nhập lần lượt trên cùng một điện thoại. Trong buổi nghiệm thu, một người dùng cần sử dụng TalkBack/VoiceOver, một người dùng đổi ngôn ngữ từ tiếng Việt sang tiếng Anh và đổi locale, còn máy có thể mất mạng hoặc bị hệ điều hành kết thúc tiến trình. Quyền truy cập, nội dung địa phương hóa và trải nghiệm hỗ trợ phải **đúng đồng thời**.

**Mọi ID, số lượng, điểm rủi ro, giờ chạy, thiết bị và kết quả minh họa trong bài đều là dữ liệu giả định để học.** Chúng không phải thống kê thị trường hoặc báo cáo đã chạy trên sản phẩm thật. Chính sách WCAG, Android, iOS, cửa hàng ứng dụng và tiêu chuẩn bảo mật có thể thay đổi: trước phát hành cần kiểm phiên bản yêu cầu đang áp dụng.

> **Nguyên tắc cốt lõi:** chất lượng không được chứng minh bằng việc “đã bật TalkBack một lần”, “đã dịch vài chuỗi” hoặc “đã chạy một security scanner”. Cần có **coverage obligations rõ ràng**, test cases truy vết được tới yêu cầu, test trên đúng môi trường, bằng chứng Expected/Observed và **release gates** không cho phép lỗi nghiêm trọng lọt qua.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Biến ba yêu cầu **accessibility (a11y)**, **localization/internationalization (l10n/i18n)** và **security/privacy** thành những mục kiểm thử có thể quan sát và xác minh.
2. Phân biệt yêu cầu chất lượng, phạm vi hỗ trợ, test case, lần thực thi, kết quả và release gate.
3. Ưu tiên bằng **risk-based testing** và phân tầng unit, integration, UI automation, assistive-technology manual, device lab và security review.
4. Lập ma trận Android/iOS theo **OS version, SDK target, form factor, locale, dynamic type/font scale, accessibility service, account, network và permission state**.
5. Kiểm tra Android với **TalkBack, semantics trong Jetpack Compose/Views, accessibility focus, touch target, text scaling, Switch Access** và các công cụ kiểm tra phù hợp.
6. Kiểm tra iOS với **VoiceOver, SwiftUI/UIKit accessibility APIs, Dynamic Type, Switch Control, Voice Control, Reduce Motion, high contrast** và XCTest/manual audit.
7. Phát hiện lỗi **truncation, hardcoded string, plural/grammatical mismatch, RTL layout, bidi text, format ngày/giờ/tiền tệ/số**, cùng sai lệch server-client.
8. Sử dụng **pseudolocalization** và test fixtures để mở rộng phạm vi trước khi có bản dịch hoàn chỉnh.
9. Lập threat model cho **authentication, authorization, tenant isolation, deep link, local cache, offline outbox, background sync, API transport, notification, logs, backup và secret handling**.
10. Hiểu vai trò của **OWASP MASVS/MASTG, Android security testing, Apple platform security** và giới hạn của các công cụ tự động.
11. Tạo test dữ liệu không nhạy cảm, quản lý evidence, flakiness và security findings có thể xử lý.
12. Đặt **release gates P0/P1** rõ ràng thay vì cho phép một lỗi rò dữ liệu hoặc bế tắc với người dùng hỗ trợ đi kèm bản phát hành.
13. Phân tích bài tập FieldNotes độc lập, tính độ phủ và xác định khi nào có thể phát hành.
14. Tổ chức kiểm thử trong CI/CD và theo dõi kết quả production mà không thu thập thông tin cá nhân quá mức.

## 2. Ba trục chất lượng có liên quan nhưng không thay thế nhau

| Trục | Câu hỏi sản phẩm | Ví dụ FieldNotes | Lỗi thường lọt nếu chỉ test happy path |
|---|---|---|---|
| **Accessibility** | Người dùng có thể hoàn thành cùng nghiệp vụ bằng phương thức hỗ trợ không? | TalkBack đọc được tên nút Lưu và trạng thái lưu | Nút chỉ là biểu tượng, không có nhãn; focus bị kẹt |
| **Localization** | Nội dung và định dạng có đúng theo ngôn ngữ, vùng và chiều viết không? | Thời hạn phiếu hiển thị đúng ngày và múi giờ | Ngày 04/05 bị hiểu sai; text tràn ở font lớn |
| **Security** | Ai có thể xem/sửa dữ liệu nào, ở trạng thái nào? | USER-B không được mở ảnh/phiếu N-102 của USER-A | Cache/notification/deep link lộ dữ liệu A |
| **Giao điểm A11y × L10n** | Screen reader có đọc đúng câu dịch và thứ tự trong RTL không? | TalkBack đọc nhãn tiếng Việt, không đọc raw resource ID | Tên nhãn thay đổi nhưng contentDescription chưa dịch |
| **Giao điểm L10n × Security** | Input đã được chuẩn hóa và kiểm quyền mà không phá Unicode không? | Tên khách có dấu hoặc ký tự RTL được hiển thị an toàn | Bidi spoofing trong file name/log, sanitizer quá tay |
| **Giao điểm A11y × Security** | UI xin quyền, xác thực và lỗi bị từ chối có dùng được bằng AT không? | Người dùng VoiceOver xác thực lại rồi mở phiếu được phép | Modal bảo mật không focus; nút từ chối không tìm thấy |
| **Cả ba** | Một người dùng dùng reader ở locale mới có thể logout và chuyển account mà không rò dữ liệu không? | B đăng nhập sau A, UI đọc đúng “Không có quyền xem phiếu” | Reader vẫn đọc thumbnail/notification A trong cache |

**Không lấy việc đạt một trục bù cho trục khác.** Một màu tương phản tốt không sửa được broken access control. Một server có ACL tốt không sửa được UI không thể sử dụng bằng screen reader. Một chuỗi đã dịch không chứng minh số tiền/định dạng theo locale đúng.

### 2.1. Phân biệt internationalization và localization

- **Internationalization (i18n):** kiến trúc chuẩn bị cho nhiều ngôn ngữ/vùng: resource strings, Unicode, plural handling, date/time/number formatting, layout direction, locale-aware parsing.
- **Localization (l10n):** cung cấp nội dung và trải nghiệm đúng với locale cụ thể: bản dịch, đơn vị, thuật ngữ, thứ tự từ, nội dung pháp lý, tiền tệ và quy ước trình bày.
- **Localization testing:** kiểm bản dịch, tài nguyên, format, hành vi khi đổi locale, dữ liệu động và UI thực.
- **Pseudolocalization:** dùng locale giả để cố tình kéo dài và đảo hướng chuỗi, tìm lỗi kiến trúc trước khi có bản dịch thật.

### 2.2. Accessibility không chỉ là tuân thủ danh mục

WCAG là khung yêu cầu có thể dùng để xây test obligations, nhưng Android/iOS có hành vi native riêng. Không khẳng định “đạt WCAG” chỉ vì công cụ không phát hiện lỗi. Cần test tương tác với TalkBack/VoiceOver, Switch Access, bàn phím, mức phóng chữ và lựa chọn hiển thị của OS trong **những luồng mà người dùng thực sự phải hoàn thành**.

### 2.3. Security testing không chỉ là pentest cuối dự án

Kiểm quyền theo object/tenant, session và offline data là phần của **functional correctness**. Static scanner tìm hardcoded secrets hữu ích, nhưng không biết USER-B có được đọc N-102 hay không. Cần test backend authorization ở từng endpoint, app cache, background jobs, deep link và account switch; kết hợp kiểm mã/thiết kế, API integration và kiểm thử chủ động được cho phép.

## 3. Đưa ba trục vào quy trình thay vì để cuối sprint

~~~mermaid
flowchart TD
    R["Product requirements + threat/accessibility review"] --> O["Coverage obligations"]
    O --> PR["Priority P0 / P1 / P2 theo rủi ro"]
    PR --> UNIT["Unit + component tests"]
    PR --> INT["API/DB integration tests"]
    PR --> UI["Android/iOS UI automation"]
    PR --> MAN["Manual AT, RTL, device security tests"]
    UNIT --> EV["Evidence + failures + traceability"]
    INT --> EV
    UI --> EV
    MAN --> EV
    EV --> G{"Release gates met?"}
    G -- "No" --> FIX["Fix, retest, update coverage"]
    FIX --> EV
    G -- "Yes" --> SHIP["Stage rollout + monitor"]
    SHIP --> R
~~~

| Thời điểm | Việc làm cụ thể | Bằng chứng |
|---|---|---|
| **Discovery/design** | Định nghĩa personas, ngôn ngữ hỗ trợ, đối tượng dữ liệu, threat model, WCAG/platform obligations | Requirements + acceptance criteria |
| **Trước code** | Thiết kế semantic labels, resource strings, ownership của DB/cache, API auth | UI spec, API contract, review checklist |
| **Trong pull request** | Unit assertions, Compose/SwiftUI semantics, l10n resources, static checks, security lint | CI result + diff review |
| **Trong sprint** | Test UI trên OS boundary, TalkBack/VoiceOver manual, pseudo locale, account isolation | Execution evidence + issue tracker |
| **Release candidate** | Full P0/P1 matrix, devices vật lý, permissions, locale, offline, backend staging | Signed release-gate report |
| **Sau rollout** | Theo dõi crash/ANR, errors theo locale/OS, security/UX feedback có privacy guard | Aggregated telemetry + incident review |

Không tự tạo một giai đoạn “Accessibility/Security QA sau khi feature hoàn tất” và coi nó là trách nhiệm của một tester. Developer, designer, localization reviewer, backend engineer và QA đều có việc cụ thể ngay từ lúc viết tiêu chí chấp nhận.

## 4. FieldNotes: hành trình rủi ro để xây ma trận

Một người dùng A thuộc ORG-1 thực hiện:

1. Đăng nhập, xác thực session và tải danh sách phiếu có quyền xem.
2. Tạo/chỉnh ghi chú **N-102** trong tiếng Việt, có text Unicode.
3. Chọn ảnh từ picker hệ thống; nếu từ chối permission phải có fallback.
4. Lưu offline vào database và private attachment storage.
5. Chuyển app sang background, mất mạng, rồi khôi phục sau process death.
6. Reconnect và đồng bộ bằng outbox/idempotency với server.
7. Xuất PDF, kiểm số tiền/ngày giờ/đơn vị phù hợp locale.
8. Logout USER-A; USER-B thuộc ORG-2 login cùng thiết bị.
9. B mở deep link/notification cũ trỏ N-102.
10. App và server phải từ chối B, không hiển thị cache, thumbnail hoặc thông báo của A.

Mỗi bước có ít nhất **một câu hỏi tiếp cận, một câu hỏi locale hoặc một câu hỏi security** khi phù hợp. Không lặp vô nghĩa mọi trục trên mọi button; chọn nơi một rủi ro thật có thể xảy ra.

### 4.1. Acceptance criteria mẫu

~~~text
AC-01 (A11y):
  TalkBack và VoiceOver tìm thấy nút Lưu với tên, vai trò,
  trạng thái enabled/disabled và xác nhận kết quả đọc được.

AC-02 (L10n):
  Thời điểm server lưu UTC được hiển thị theo app/user locale
  và timezone đang chọn, không thay đổi thời điểm thật.

AC-03 (Security):
  Khi USER-B login, mọi GET /notes/N-102 trả denied
  nếu B không có quyền; local cache, previews và deep links
  không thể render dữ liệu A.

AC-04 (Offline):
  USER-A offline lưu được nháp bền vững; retry upload
  không tạo phiếu trùng và không gửi dữ liệu dưới session B.

AC-05 (Release):
  Các P0 AC-01/03/04 cần PASS trên thiết bị/vùng
  được hỗ trợ; không lấy snapshot-only làm bằng chứng.
~~~

### 4.2. Tính chất độc lập của các tài khoản

**A và B không đơn thuần là hai fixture có tên khác nhau.** Họ thuộc hai tenant khác, có dữ liệu và permission tách biệt. Test “B đọc được N-102 của A hay không?” phải chạy **cả client và backend**. Ẩn nút trên màn hình B không đủ nếu API vẫn trả nội dung hoặc file attachment URL còn truy cập được.

## 5. Coverage obligations, độ ưu tiên và release gate

Một **coverage obligation** là điều hệ thống phải chứng minh được trên một tập môi trường phù hợp. Ví dụ: “Nút Lưu phải truy cập được bằng screen reader trên Android và iOS”; “mọi endpoint ghi chú kiểm object-level authorization”; “thời điểm UTC hiển thị không thay đổi giá trị khi đổi timezone”.

### 5.1. Cách đặt mức ưu tiên

| Mức | Hậu quả nếu lỗi | Ví dụ | Gate |
|---|---|---|---|
| **P0 – blocker** | Rò dữ liệu, mất dữ liệu, không thể hoàn thành tác vụ cốt lõi cho nhóm user được hỗ trợ | USER-B xem N-102; offline save mất chứng từ; screen reader không thể bấm xác nhận bắt buộc | **Không release** |
| **P1 – cao** | Đường chính khó dùng hoặc số liệu nghiệp vụ dễ bị hiểu sai | Ngày đến hạn hiển thị sai timezone; đọc nhầm số tiền; form không thể hoàn thành với Dynamic Type đã cam kết | Phải sửa hoặc có ngoại lệ được phê duyệt rất chặt |
| **P2 – trung bình** | Ảnh hưởng trải nghiệm có workaround hợp lý | Một tooltip dịch chưa tự nhiên, spacing lệch ở một locale phụ | Có thể theo dõi nếu phạm vi và workaround rõ |
| **P3 – thấp** | Thẩm mỹ/ít ảnh hưởng | Sai lệch icon vài px không ảnh hưởng thao tác hay ý nghĩa | Có thể backlog theo policy |

**Độ nghiêm trọng khác xác suất gặp.** Lỗi rò dữ liệu 1/10.000 lần vẫn có thể P0. Lỗi text tràn 100% trên một nút thiết yếu trong locale được hỗ trợ cũng không được hạ xuống “cosmetic” chỉ vì người thử đang dùng tiếng Anh.

### 5.2. Risk scoring để ưu tiên, không dùng để hợp thức hóa P0

Có thể đặt công thức minh họa: **risk score = Impact (1–5) × Likelihood (1–5) × Exposure (1–3)**. Điểm lớn hơn được test sớm hơn; tuy nhiên **bất kỳ lỗi P0 về rò dữ liệu hoặc mất tác vụ thiết yếu vẫn block release** theo chính sách, dù điểm số thấp.

| Obligation | Impact | Likelihood | Exposure | Điểm minh họa |
|---|---:|---:|---:|---:|
| A không lộ sang B sau switch | 5 | 3 | 3 | **45** |
| Nút Lưu không có accessibility label | 4 | 4 | 2 | **32** |
| Ngày hết hạn hiển thị sai timezone | 4 | 3 | 2 | **24** |
| Tooltip ở màn cấu hình lệch 1 px | 1 | 3 | 1 | **3** |

Những điểm này là **giả định của bài**, không có dữ liệu hiện trường. Có thể thay thang khi sản phẩm có telemetry/incident. Không coi công thức là tiêu chuẩn OWASP/WCAG hoặc luật bắt buộc.

### 5.3. Độ phủ không bằng số lần test chạy

Giả sử có 20 obligations trọng yếu, 18 đã có test PASS đúng môi trường, 1 FAIL và 1 NOT_RUN: **coverage verified = 18/20 = 90%** nếu mọi obligation cùng trọng số. Nhưng nếu một FAIL là **P0 tenant isolation**, dù độ phủ 90%, release vẫn **NO-GO**.

Một báo cáo tốt có **hai số**:
- *Coverage:* đã có chứng cứ cho bao nhiêu obligations/tổ hợp cần thiết?
- *Release gate:* còn bao nhiêu P0/P1 chưa đạt hoặc không được kiểm theo policy?

Không dùng “90% unit code coverage” thay cho hai kết luận trên.

## 6. Accessibility: biến nguyên tắc thành hành vi có thể kiểm thử

Accessibility không đồng nhất với việc có một nhãn trên mỗi view. Một luồng phải **perceivable, operable, understandable và robust** khi đổi phương thức tương tác. Có thể dùng các nguyên tắc **WCAG** làm khung đối chiếu, kết hợp khuyến nghị Android/Apple về semantics, assistive technologies và native components.

### 6.1. Các câu hỏi cụ thể

| Lĩnh vực | Câu hỏi test | Evidence |
|---|---|---|
| **Tên và vai trò** | Nút Lưu có được đọc là nút “Lưu phiếu” không? | Semantics/accessibility tree, reader announcement |
| **Trạng thái/giá trị** | Checkbox đã chọn, progress đang upload, lỗi form có được thông báo không? | Screen reader manual transcript |
| **Focus và thứ tự** | Focus đi từ tiêu đề → trường nhập → lỗi → nút gửi theo trình tự logic? | Recorded navigation steps |
| **Hành động thay thế** | Có cách thay swipe/long press bằng button/menu/accessibility action? | Switch Access/VoiceOver test |
| **Text scaling** | Với cỡ chữ rất lớn, nút quan trọng còn nhìn/nhấn được? | Screenshots ở scale hỗ trợ |
| **Tương phản và màu** | Thông báo error có icon/text, không chỉ màu đỏ? | Contrast measurements + UI review |
| **Thời gian** | Auto-dismiss, OTP timeout, toast có giải pháp kéo dài hoặc đọc lại? | Timed test, accessibility settings |
| **Chuyển động** | Reduced motion không loại bỏ thông tin cần thiết? | Video/screenshot so sánh |
| **Màn hình hệ thống** | Permission dialogs, biometric fallback và share sheet có luồng dùng được? | Real device manual evidence |
| **Giao tiếp đa phương thức** | Haptic/âm thanh có text/semantics thay thế? | No-haptic/no-sound test |

### 6.2. Nút có nhãn không nhất thiết là luồng hoàn thành được

Một màn có đủ contentDescription nhưng:
- focus nhảy vào biểu tượng trang trí trước trường bắt buộc;
- bàn phím che nút xác nhận;
- error xuất hiện chỉ bằng thay màu, reader không thông báo;
- modal bật lên nhưng focus vẫn ở màn hình phía sau;
- cần kéo-thả một card để hoàn thành mà không có thao tác thay thế;
- nút trong màn scroll bị clipped ở font 200%;
- lời thoại permission không giải thích mục đích và nút từ chối không dùng được.

Tất cả đều có thể gây **blocker**, dù accessibility scanner không báo lỗi. Acceptance criteria nên nói rõ **người dùng hoàn thành nghiệp vụ** bằng AT, không chỉ “button có accessibility label”.

### 6.3. Nghĩa của accessibility tree

UI visuals không phải toàn bộ thông tin công cụ hỗ trợ nhận. **Android semantics/accessibility node tree** và **iOS accessibility elements** chứa label, value, role/traits, state, action, order và grouping. Test semantics tree hữu ích nhưng vẫn cần test **cách TalkBack/VoiceOver thực sự đọc và điều khiển** vì focus, pronunciation, nested semantics và system controls thay đổi theo OS.

### 6.4. Đo độ tương phản đúng ngữ cảnh

Không chọn tỷ lệ màu từ cảm nhận. Với nội dung đáp ứng WCAG tương ứng, kiểm contrast ratio theo tiêu chí về **text, large text, UI components và focus indicators**; điều kiện có ngoại lệ khác nhau. Công cụ đo tự động giúp phát hiện nhiều vấn đề, nhưng màu thực tế có thể thay đổi theo Dark Mode, high contrast, disabled state và dynamic color, nên test các trạng thái hiển thị đã cam kết.

### 6.5. Touch target không là một số dùng cho mọi nền tảng

Android Material thường khuyến nghị touch target **ít nhất khoảng 48 × 48 dp**; Apple Human Interface Guidelines thường khuyến nghị vùng tương tác đủ rộng, phổ biến **44 × 44 pt**. WCAG 2.2 có các success criteria khác và ngoại lệ. Đừng dùng quy tắc Android dp để đo trực tiếp iOS pt hoặc tuyên bố tất cả giao diện pass chỉ vì chiều rộng 48; vẫn cần khoảng cách, zoom và khả năng thao tác chính xác.

## 7. Android: kiểm TalkBack, Compose semantics và Views

### 7.1. Quy trình thử bằng TalkBack trên thiết bị

1. Bật **TalkBack** ở cài đặt trợ năng.
2. Vào màn N-102 bằng cách người dùng thật làm, không bỏ qua login.
3. Duyệt qua từng control bằng cử chỉ focus; ghi thứ tự tên, role, value, state.
4. Thực hiện double tap kích hoạt; kiểm không có control “không tên”.
5. Nhập tiếng Việt có dấu, di chuyển con trỏ, kiểm thông báo lỗi bắt buộc.
6. Bật keyboard/IME và chạm các action Save/Cancel khi font scale cao.
7. Mở system photo picker/permission dialog; xác nhận focus trở lại app hợp lý.
8. Khi save offline xong, kiểm announcement cho **Đã lưu trên thiết bị**, không nói **Đã đồng bộ**.
9. Đăng xuất A, đăng nhập B; reader không được đọc preview/cache A.
10. Test lại với Dark Mode, Switch Access và một số cấu hình OS/OEM đại diện.

**Không chỉ quan sát bằng mắt.** Reviewer ghi lại lời đọc thực tế, thứ tự focus và khả năng hoàn thành tác vụ. Lỗi reader không phải cứ thêm contentDescription là xong; nhiều native controls đã có semantics tự động, thêm nhãn trùng có thể làm lời đọc rối.

### 7.2. Jetpack Compose: dùng semantics có ý nghĩa

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun SaveNoteActions(
    isSaving: Boolean,
    saveStatus: String,
    onSave: () -> Unit
) {
    Column {
        Button(
            enabled = !isSaving,
            onClick = onSave
        ) {
            Text("Lưu phiếu")
        }

        Text(
            text = saveStatus,
            modifier = Modifier.semantics {
                liveRegion = LiveRegionMode.Polite
            }
        )
    }
}
~~~

Đây là **ví dụ cấu trúc**, không phải code production đầy đủ. Text “Lưu phiếu” phải lấy từ **resources** được địa phương hóa; status cũng phải lấy từ state machine đúng. Button native Compose đã cung cấp vai trò/nút trong semantics, không cần tự thêm label trùng. **Live region** phải dùng có chọn lọc, tránh mỗi byte upload đều phát lời đọc làm gián đoạn người dùng.

### 7.3. Kiểm semantics tự động trong Compose UI test

~~~kotlin
// Ví dụ đặt trong Compose UI test, không phải production UI.
composeRule.onNodeWithText("Lưu phiếu")
    .assertExists()
    .assertIsEnabled()

composeRule.onNodeWithText("Đã lưu trên thiết bị")
    .assertExists()
~~~

Test này kiểm **UI state/semantics**, chưa chứng minh TalkBack phát âm đúng, focus đúng hoặc locale en-US/ar đúng. Text matcher theo chuỗi cố định cần chạy trong **locale được chỉ định** hoặc dùng test tags/resource mapping hợp lý; không hardcode tiếng Việt trong test áp dụng toàn bộ locales.

### 7.4. Android Views: nội dung và focus

Views có các thuộc tính accessibility như **contentDescription**, labelFor, importantForAccessibility, accessibilityTraversalBefore/After và hỗ trợ state/roles qua native widgets. Với một **ImageButton chỉ hiển thị icon**, cần tên mô tả hành động, ví dụ “Chụp ảnh biên bản”. Với **TextView hiển thị văn bản**, tránh gắn cùng câu contentDescription vào cả parent lẫn children khiến reader đọc hai lần.

Android native controls và Compose Semantics đều phải được kiểm bằng **Android accessibility tooling và TalkBack thật**. Khi app dùng WebView, HTML semantics và native container ordering có thể ảnh hưởng focus; cần kiểm cả hai lớp.

### 7.5. Bảng lỗi thường gặp

| Dấu hiệu | Giả thuyết | Cách kiểm |
|---|---|---|
| TalkBack đọc “Button, unlabeled” | Icon-only button thiếu tên | Accessibility node + manual traverse |
| Reader đọc một nút hai lần | Parent/child semantics trùng | Semantics merged/unmerged trees |
| Focus không vào dialog | Mở dialog chưa quản focus | Duyệt khi modal xuất hiện |
| Bấm Save không có phản hồi | UI state chỉ đổi màu | Kiểm status text/live region |
| Trường ảnh chỉ có “Image” | Thumbnail thiếu mô tả ý nghĩa | Semantic description và alt text phù hợp |
| Swipe card là cách duy nhất để xóa | Không có action thay thế | Switch Access/keyboard tests |
| Button bị che khi font lớn | Layout fixed height/overflow | Font scale tối đa đã hỗ trợ |
| Reader vẫn đọc dữ liệu A sau logout | Cache/semantics retained | Account switch + re-query |

## 8. iOS/iPadOS: VoiceOver, Dynamic Type và các phương thức điều khiển

### 8.1. Chạy một luồng thực bằng VoiceOver

1. Bật **VoiceOver** trên iPhone/iPad.
2. Dùng swipe qua các elements trên màn đăng nhập và phiếu N-102.
3. Kiểm label, value, traits, hint; không đọc raw icon name hoặc resource key.
4. Dùng rotor/chức năng điều hướng phù hợp; đọc headings và các nhóm thông tin.
5. Mở picker của Files/Photos và trở lại app, kiểm focus khi sheet đóng.
6. Bật cỡ chữ **Accessibility Sizes/Dynamic Type** rất lớn, không bỏ lỡ Save/Cancel.
7. Dùng **Switch Control** hoặc **Voice Control** với các controls và custom gestures.
8. Bật **Reduce Motion**, Differentiate Without Color, Increase Contrast nếu feature phụ thuộc.
9. Mở một notification/deep link cũ sau logout A; màn B không được đọc dữ liệu A.
10. Lưu evidence của iOS version, thiết bị, settings, action sequence và kết quả.

### 8.2. SwiftUI: ưu tiên native semantics, bổ sung khi cần

~~~swift
import SwiftUI

struct SaveNotePanel: View {
    let isSaving: Bool
    let status: String
    let onSave: () -> Void

    var body: some View {
        VStack(alignment: .leading) {
            Button("Lưu phiếu", action: onSave)
                .disabled(isSaving)

            Text(status)
                .accessibilityAddTraits(.updatesFrequently)
        }
    }
}
~~~

**Đoạn mã chỉ minh họa**, cần dùng **LocalizedStringKey/Localization Catalog** thay vì giữ tiếng Việt cố định và kiểm API/trait thực cho phiên bản OS đang dùng. Traits như **updatesFrequently** không có nghĩa mọi thay đổi đều tự được đọc thành lời. Nếu cần thông báo thay đổi trạng thái tại thời điểm phù hợp, cân nhắc **Accessibility notifications/announcement** theo API hiện hành, không spam mọi frame.

### 8.3. UIKit: label, value, traits và custom actions

Một UIKit UIButton có text thường được accessibility tự động. Một UIImageView có nội dung quan trọng có thể cần **isAccessibilityElement, accessibilityLabel, accessibilityTraits** phù hợp. Nếu một thao tác chỉ có swipe action, cung cấp **UIAccessibilityCustomAction** hoặc nút thay thế khi phù hợp. Việc lạm dụng isAccessibilityElement trên cả container và từng con có thể tạo thứ tự focus khó hiểu.

### 8.4. Dynamic Type và màn hình thực

**Text styles** hỗ trợ Dynamic Type theo native APIs; kiểm từ cỡ chuẩn tới Accessibility Sizes lớn trên iPhone nhỏ, iPhone lớn và iPad đa cửa sổ. Các lỗi cần phát hiện:
- text bị cắt trong fixed-height cell;
- nút xác nhận khuất dưới safe area/keyboard;
- PDF preview không có đường truy cập nội dung văn bản;
- modal không scroll được khi chữ lớn;
- lỗi validation chỉ đọc khi mắt nhìn thấy;
- các controls gần nhau gây accidental taps.

**Không tuyên bố pass Dynamic Type vì screenshot ở cỡ mặc định.** Cần thực thi thao tác ở cỡ lớn, cả VoiceOver và không VoiceOver.

### 8.5. iOS localization giao thoa với VoiceOver

Khi đổi locale sang tiếng Việt/Anh/RTL, accessibilityLabel/hint/value cần dùng cùng nguồn dịch đúng. Screen reader pronunciation có thể chọn ngôn ngữ dựa vào nội dung/traits, cần kiểm với bản dịch thật và mixed-language strings. Một câu trong UI hiển thị đúng tiếng Việt nhưng accessibilityLabel vẫn tiếng Anh có thể gây lỗi nghiêm trọng nếu đó là thao tác xác nhận thanh toán hoặc đồng bộ.

## 9. Accessibility trên các hành trình không chỉ có nút

### 9.1. Form và lỗi validation

Một field bắt buộc cần nhãn bền vững, mô tả yêu cầu, error tương ứng và focus hợp lý khi submit thất bại. Placeholder **không thay nhãn** vì biến mất khi nhập. Khi server trả lỗi, reader cần nghe **điều gì sai và cách sửa**, không chỉ rung hoặc tô đỏ viền.

~~~text
User nhập tên phiếu rỗng -> nhấn Lưu.
Expected:
  Không tạo phiếu giả.
  Focus/hướng dẫn lỗi "Nhập tên phiếu".
  TalkBack/VoiceOver có thể tiếp cận và đọc lỗi.
  Có nút hoặc action sửa mà không cần dismiss UI.
~~~

### 9.2. Navigation và modal

Test bottom navigation, back stack, deep links, fullscreen dialogs và permission sheets. Khi modal đóng, focus phải quay về vị trí có nghĩa; khi đăng nhập hết hạn và app yêu cầu login lại, người dùng AT phải hiểu **vì sao bị chuyển màn**. Không để focus vào nội dung màn sau lớp modal.

### 9.3. Gestures, bản đồ và kéo-thả

Một chức năng chỉ thao tác bằng pinch, swipe hoặc drag-drop cần phương án **button/menu/accessibility actions** khi các hướng dẫn/trợ năng áp dụng. Map pin cần list/text alternative nếu nhiệm vụ yêu cầu chọn địa điểm; không bắt người dùng phải đọc tọa độ bằng hình ảnh. Với camera/photo capture, có đường nhập khác nếu hardware/permission không khả dụng.

### 9.4. Progress, lỗi mạng và thông báo

Upload 37% có thể thay đổi nhiều lần mỗi giây; không thông báo bằng screen reader từng phần trăm nếu làm ngắt toàn bộ trải nghiệm. Báo các **mốc có nghĩa**: bắt đầu, có lỗi, lưu cục bộ thành công, đồng bộ thành công. Khi retry, không chuyển “Đã lưu trên thiết bị” thành “Đã đồng bộ” chỉ vì animation kết thúc.

### 9.5. Authentication và privacy

UI nhập OTP, biometrics, password manager/autofill và session-expired phải dùng được bằng reader, có fallback hợp lệ. Nhưng accessibility testing **không được bỏ qua bảo mật**: một screen reader vẫn phải không đọc dữ liệu A sau khi B login. Hãy kiểm **focus cache, notification content, recent previews và labels** sau account switch.

## 10. Font scale, contrast, reduced motion và điều kiện thiết bị

| Điều kiện | Android kiểm gì? | iOS/iPadOS kiểm gì? |
|---|---|---|
| **Cỡ chữ lớn** | Font scale/display size và Compose/Views layout | Dynamic Type/Accessibility Sizes |
| **High contrast** | Tùy OS setting, colors và text contrast | Increase Contrast/Differentiate Without Color |
| **Dark mode** | Dynamic color, system bars, icons, dialogs | Dark appearance, translucent overlays |
| **Reduce motion** | Remove Animations/OS accessibility settings theo version | Reduce Motion và animation alternatives |
| **Screen reader** | TalkBack và semantics | VoiceOver/traits/focus |
| **Switch/voice control** | Switch Access, Voice Access khi khả dụng | Switch Control, Voice Control |
| **External keyboard** | Tab/focus, enter/back/keyboard navigation | Keyboard focus, shortcuts, iPad |
| **One-handed/rotation** | Compact/large/foldable orientation | Small iPhone, iPad multitasking |
| **No audio/haptic** | Meaningful text fallback | Meaningful text fallback |

### 10.1. Biến trải nghiệm thành test scenario

Không viết “test dark mode” chung chung. Viết rõ: “Trên Android API 33, font scale 200%, Dark Mode, TalkBack bật, vào màn N-102 có 5 attachments; người dùng phải tìm được nút Lưu, chạm được và nghe trạng thái SavedLocally, không có clipping hoặc focus trap”.

Một test iOS khác: “iPadOS hỗ trợ, split-view hẹp, Dynamic Type lớn, VoiceOver bật, locale vi-VN; user mở form, sửa tên, xác nhận, đóng popover; focus quay đúng control và không mất bản nháp”.

### 10.2. Đo bằng người dùng thật khi có thể

Accessibility scanner và công cụ đo contrast hỗ trợ kiểm cơ học, nhưng nhiều lỗi về *hiểu câu dịch, thao tác phức tạp, fatigue, feedback quá dày* cần **manual assistive technology testing** và tốt nhất có người dùng công nghệ hỗ trợ trong nghiên cứu phù hợp. Không được tuyên bố “tuân thủ toàn bộ” chỉ bằng một checklist ngắn.

### 10.3. Release gate cho blocker accessibility

Nếu một người dùng trong phạm vi hỗ trợ **không thể hoàn thành một tác vụ thiết yếu bằng phương thức hỗ trợ đã cam kết**, coi đây là P0/P1 theo tác động và support policy, không tự cho ngoại lệ “ít người dùng” mà thiếu quyết định có trách nhiệm. Lỗi màu/trang trí không ảnh hưởng thao tác có thể ưu tiên thấp hơn, nhưng phải có evidence và chủ sở hữu.

## 11. Kết hợp accessibility automation và manual audit

### 11.1. Tầng static và component

- **Android Lint** có thể cảnh báo một số lỗi accessibility trong layout/Views hoặc Compose theo dependency và rule đang dùng.
- **Espresso accessibility checks** (Google Accessibility Test Framework) có thể kiểm một tập heuristics khi UI test chạy; cần dependency tương ứng và cấu hình để không che lấp các lỗi nghiêm trọng.
- **Compose UI tests** đọc merged/unmerged semantics, kiểm text, role, enabled state, stateDescription và actions theo điều kiện; không xác thực trực tiếp lời đọc TalkBack.
- **Xcode Accessibility Inspector** hỗ trợ xem labels, traits, focus và một số audits trên iOS.
- **XCTest accessibility audits** có sẵn với điều kiện Xcode/OS hỗ trợ, giúp phát hiện một tập vấn đề phổ biến; manual VoiceOver vẫn bắt buộc cho những luồng chính.
- **Color contrast tools** tính toán tỷ lệ cho một số cặp màu, nhưng phải kiểm trạng thái dynamic colors, overlays và disabled controls.
- **Snapshot tests** kiểm truncation/overflow ở font scales/locales, nhưng snapshot giống ảnh mẫu không có nghĩa screen reader pass.

### 11.2. Android Espresso accessibility check

~~~kotlin
// Minh họa test setup với dependency Espresso
// và Accessibility Test Framework tương thích.
import androidx.test.espresso.accessibility.AccessibilityChecks

@Before
fun enableChecks() {
    AccessibilityChecks.enable()
}
~~~

Đoạn mã không bao gồm runner/Gradle config và **không chạy thay TalkBack**. Các checks có thể khác theo version và view types, nhất là Compose/complex custom components. Tách failure do scanner với thực tế manual, đồng thời xử lý false positive có tài liệu/exception cụ thể; không disable toàn bộ accessibility checks để CI xanh.

### 11.3. iOS XCTest audit minh họa

~~~swift
import XCTest

final class AccessibilitySmokeTests: XCTestCase {
    func testMainScreenHasNoDetectedAccessibilityIssues() throws {
        let app = XCUIApplication()
        app.launch()

        // Cần Xcode/iOS version hỗ trợ API này.
        try app.performAccessibilityAudit()
    }
}
~~~

API **performAccessibilityAudit()** và các lựa chọn audit cần được đối chiếu theo **Xcode/OS** thực. Một audit PASS không chứng minh user hoàn thành luồng bằng VoiceOver hoặc mọi locale đều đúng; nên có riêng **VoiceOver manual script** và evidence.

### 11.4. Chọn automation theo loại lỗi

| Obligation | Automation phù hợp | Bắt buộc manual ở đâu? |
|---|---|---|
| Label/name của button | Compose/XCTest semantics asserts | Reader pronunciation và grouping |
| Focus thứ tự qua dialog | UI tests trong trường hợp API kiểm được | TalkBack/VoiceOver actual navigation |
| Truncation ở font lớn | Screenshot/layout bounds tests | Scroll, touch, keyboard handling |
| Contrast | Token audit, screenshot analyzer | Dynamic colors/translucency/OS settings |
| Switch Control | Một số UI actions/instrumentation | End-to-end với thiết bị hỗ trợ |
| Câu dịch tự nhiên | Placeholder/resource lint | Native speaker/domain reviewer |
| Authentication a11y | UI smoke | Permission/biometric/OTP real device |

### 11.5. Test scripts có thể lặp lại

Một manual script cần nêu:
1. **Thiết bị và OS:** model, OS patch, app build/release channel.
2. **Settings:** reader, font, locale, dark mode, permissions, keyboard.
3. **Tài khoản/dữ liệu:** fixture không chứa thông tin nhạy cảm.
4. **Chuỗi thao tác:** từng bước chính, các nhánh lỗi.
5. **Expected:** lời đọc/trạng thái/focus và nghiệp vụ.
6. **Observed:** điều người kiểm thực sự nghe/làm được.
7. **Evidence:** video đã được che thông tin, issue ID và severity.
8. **Re-test:** build fix, đúng cùng môi trường.

**Không ghi PASS khi chỉ mở app thấy màn hình hiển thị.** Nếu chưa dùng TalkBack/VoiceOver, outcome nên là **NOT_RUN** cho obligation tương ứng.

## 12. Localization testing bắt đầu từ hợp đồng định dạng dữ liệu

Test dịch thuật không thể bắt đầu và kết thúc ở việc đối chiếu một danh sách resource strings. Cần biết **locale nào được hỗ trợ**, cách app chọn locale, server lưu dữ liệu thế nào, format ngày giờ/tiền tệ/đơn vị ra sao và những màn có dữ liệu người dùng.

### 12.1. Bốn khái niệm cần tách

| Khái niệm | Ví dụ | Test điều gì? |
|---|---|---|
| **Language** | tiếng Việt, tiếng Anh, tiếng Ả Rập | Nội dung, ngữ pháp, pronunciation |
| **Locale** | vi-VN, en-US, en-GB, ar-EG | Date/number/currency conventions |
| **Timezone** | Asia/Ho_Chi_Minh, America/Los_Angeles | Calendar date, due time, daylight saving |
| **Script/direction** | Latin LTR, Arabic RTL | Bidi layout, icon direction, numbers |
| **App language override** | App tiếng Anh khi OS tiếng Việt | Resource resolution/Settings |
| **Content language** | Khách nhập mô tả tiếng Nhật trong UI Việt | Unicode, mixed text, search/export |

Đổi **ngôn ngữ hiển thị** không nhất thiết thay **timezone**. Đổi timezone không được thay **UTC instant** đã lưu server. Đổi **locale** có thể thay định dạng ngày/số mà không làm bản dịch nội dung nghiệp vụ đổi nếu app có language override riêng.

### 12.2. Localization obligations mẫu

- Không có chuỗi UI quan trọng hardcoded trong code production, ngoại trừ dữ liệu cố định có lý do.
- Mỗi resource key có bản dịch/chiến lược fallback đúng trong tất cả supported locales.
- Số lượng được định dạng qua plural/ICU/localization rules; không nối chữ số với danh từ bằng chuỗi cố định.
- Date/time lưu như instant và/hoặc calendar local intent đúng business model, **không parse từ chuỗi đã format để lưu lại**.
- Currency hiển thị với **currency code, locale rules, rounding policy**, không suy VND từ ngôn ngữ Việt.
- RTL/mixed-direction content đọc đúng và các icon mang nghĩa điều hướng được mirror phù hợp.
- Text bị kéo dài vẫn không che action quan trọng.
- Unicode có dấu, emoji, combining marks và tên RTL giữ nguyên ý nghĩa; không tự strip vì sanitizer quá mức.
- PDF export, push, email và màn hệ thống có localization policy nhất quán.
- Screen reader đọc label/value đúng bản dịch trong locale đã chọn.

### 12.3. Tránh hardcode từ vựng nghiệp vụ

**“Phiếu”**, **“Đã lưu trên thiết bị”** và **“Đã đồng bộ”** là ba ý nghĩa khác nhau. Bản dịch phải giữ được **semantic state**, không đơn giản dùng “Done” cho mọi tình huống. Một user có thể quyết định rời công trường vì nghĩ tài liệu đã sync; câu dịch sai ở trạng thái dữ liệu có thể là **P1 hoặc P0 tùy hậu quả**.

### 12.4. Invariant giữa các locales

~~~text
Server:
  noteId = N-102
  state = SavedLocally
  createdAt = UTC instant
  amount = decimal value + currency code

UI vi-VN:
  Localized labels / format theo settings.

UI en-US:
  Labels / format theo settings.

Invariant:
  noteId, quyền truy cập, amount numeric value,
  source instant và server state không đổi.
~~~

Nếu app đổi từ vi-VN sang en-US rồi trường số tiền đổi numeric value từ 1234.50 thành 123450, đó là lỗi **data integrity**, không chỉ lỗi văn bản.

## 13. Pseudolocalization: phát hiện lỗi trước khi có bản dịch thật

Pseudolocalization biến văn bản nhằm phát hiện **hardcoded strings, clipping, layout assumptions và RTL bugs**. Nó là **test technique**, không thay review ngôn ngữ của con người.

### 13.1. Android pseudo locales

Trong môi trường Android hỗ trợ:
- **en-XA:** pseudo-accent/expansion giúp tìm text không dùng resources và layout không chịu nổi chuỗi dài.
- **ar-XB:** pseudo-bidi/RTL để phát hiện layout direction sai, bố cục và icon.
- Có thể cần **Developer Options và locale/pseudolocale settings** phù hợp emulator/device.
- Nếu app hỗ trợ per-app language, kiểm override có tôn trọng pseudo locale khi được test harness chỉ định; không giả mọi OEM có cùng UI cài đặt.

### 13.2. iOS/Xcode pseudolanguages

Xcode có các **pseudolanguage**/scheme/application language options dùng test expansion và right-to-left phù hợp phiên bản công cụ. Tên lựa chọn có thể thay theo Xcode version; chọn **Double-Length/Accented/Right-to-Left** tương ứng khi có. Không bắt buộc một iPhone thật cài locale sản xuất giả để gọi là đã kiểm l10n; cần môi trường test có thể tái lập.

### 13.3. Ví dụ kiểm pseudo text

~~~text
Original:
  "Save"

Pseudo-expanded (minh họa, không phải chuỗi OS trả):
  "[Šåååvvêê — report is being saved]"

Expected:
  Nút có thể mở rộng, wrap hoặc scroll hợp lý.
  Không đè lên Cancel, không mất touch target.
  TalkBack/VoiceOver không bị ẩn control.
  Layout test không trông chờ độ dài 4 ký tự.
~~~

### 13.4. Giới hạn của pseudo locale

Pass en-XA không bảo đảm ngữ pháp tiếng Việt/tiếng Ả Rập, plural forms hay độ tự nhiên. Pass ar-XB không bảo đảm hỗ trợ Arabic thực, mixed names hoặc font shaping. Cần **locale thật + reviewer có năng lực ngôn ngữ** và data fixtures thích hợp.

### 13.5. Quy trình trong CI

1. Resource build/lint kiểm missing/fallback.
2. Screenshot tests trên pseudo-expanded locale ở nhiều form factors.
3. RTL layout smoke tests trên emulator/simulator phù hợp.
4. Localization unit tests về format/plural.
5. Manual linguistic QA trên supported locales.
6. Release gate cho text mất nghĩa/tràn che action và lỗi định dạng dữ liệu.
7. Báo cáo rõ **pseudolocalized PASS** khác **linguistic review PASS**.

## 14. Chuỗi văn bản, số lượng, Unicode và RTL

### 14.1. Không nối câu bằng từng mảnh dịch độc lập

Mẫu sai: nối number + “files uploaded” bằng string cố định. Một số ngôn ngữ có **plural categories** phức tạp và trật tự từ thay đổi. Dùng **Android plurals/resource formatting** hoặc **iOS String Catalog plural variations/LocalizedStringResource** theo SDK và locale, không hardcode điều kiện số lượng chỉ 1 và lớn hơn 1 cho mọi ngôn ngữ.

### 14.2. Android plurals minh họa

~~~xml
<resources>
    <plurals name="attachment_count">
        <item quantity="one">%d attachment</item>
        <item quantity="other">%d attachments</item>
    </plurals>
</resources>
~~~

Đây là **resources tiếng Anh ví dụ**; bản dịch mỗi locale phải dùng quantity categories do hệ thống hỗ trợ tương ứng. Khi test, dùng giá trị **0, 1, 2, 5, 11, 21, 101** theo grammar của locales hỗ trợ, không suy tất cả luôn có cùng quy tắc. Test Android resources được phép dùng một category khác với tiếng Anh; cần kiểm thiết kế chuỗi toàn câu.

### 14.3. RTL và bidirectional content

Các chuỗi như tên file **N-102_فحص.pdf**, email, số serial, địa chỉ và URL có thể nằm lẫn trong câu RTL. Kiểm **bidi isolation/formatter** theo API nền tảng khi chèn content LTR vào UI RTL; không tự đảo thủ công mọi string. Với icon có hướng như back/next, dùng **auto-mirroring** khi ý nghĩa điều hướng cần đổi; icon logo, hình ảnh thật hoặc ký hiệu không có nghĩa hướng thì không mirror tùy tiện.

### 14.4. Unicode normalization và tìm kiếm

Hai tên nhìn giống nhau có thể chứa Unicode composition khác nhau (chữ ghép sẵn và combining marks). Khi cần search/casefold/sort, xác định **normalization, locale-aware collation và key semantics** phù hợp. Không loại dấu tiếng Việt từ tên file bản gốc chỉ để “chuẩn hóa bảo mật”. Tách **display name nguyên nghĩa** khỏi **safe storage key** do app tạo.

### 14.5. Bản dịch của accessibility label

Một icon “Xóa ảnh” có thể có text bên dưới đã dịch nhưng contentDescription/accessibilityLabel vẫn hardcode English. Test nên đối chiếu **visible label và accessible name** cùng semantic intent, không bắt chúng phải giống hệt từng ký tự nếu reader cần mô tả rõ hơn. Một translated UI mà reader đọc raw key là **FAIL**.

## 15. Date, time, timezone, number và currency: test nghĩa dữ liệu

### 15.1. Lưu đúng thời điểm, hiển thị theo user settings

Ví dụ server lưu **2026-12-15T17:30:00Z**. Đó là **một instant**. Ở timezone **Asia/Ho_Chi_Minh (UTC+07:00)**, nó tương ứng **00:30 ngày 16/12/2026**. Ở một timezone UTC−08:00 giả định tại thời điểm đó, nó tương ứng **09:30 ngày 15/12/2026**. Một thay đổi timezone có thể đổi **ngày trên lịch**, nhưng không đổi UTC timestamp được lưu.

**Quan trọng:** timezone có DST; không hardcode UTC−08 cho mọi ngày ở Los Angeles. Khi dùng **America/Los_Angeles** phải dùng timezone database theo ngày cụ thể; phần ví dụ giờ ở đây chỉ là phép offset vào thời điểm đã nêu.

### 15.2. Bốn kiểu dữ liệu cần phân biệt

| Kiểu | Ví dụ | Test đúng |
|---|---|---|
| **Instant** | 2026-12-15T17:30:00Z | Hiển thị local time nhưng giữ cùng instant |
| **Local date** | 2026-12-16, không gắn giờ | Không đổi ngày tùy timezone nếu nghiệp vụ là ngày lịch |
| **Wall-clock appointment** | 09:00 tại Asia/Ho_Chi_Minh | Store timezone + local time + DST policy |
| **Duration** | 90 phút | Không nhầm thành calendar hour qua DST |

Một deadline “ngày 16/12 theo giờ của chi nhánh” không giống một instant “đến 17:30Z”. Nếu schema backend thiếu timezone/business meaning, UI có thể hiện sai dù formatter chạy đúng.

### 15.3. Số thập phân và phân cách

Ở nhiều định dạng:
- **vi-VN:** dấu phẩy có thể là separator thập phân, dấu chấm phân nhóm hàng nghìn tùy formatter/setting.
- **en-US:** dấu chấm thập phân, dấu phẩy nhóm hàng nghìn.
- Locale hoặc user keyboard có thể dùng alternate digits/space separators.

Test input **1234.50** phải được parse thành **giá trị số thập phân thực tương ứng**, không chỉ xoá mọi dấu chấm/phẩy bằng replace. Dùng **locale-aware number formatter/parser** hoặc thiết kế định dạng nhập rõ và validate, không parse currency display string thành số server tùy tiện.

### 15.4. Currency và làm tròn

Tiền tệ có **ISO currency code** và quy tắc chữ số thập phân khác nhau; **không suy VND chỉ vì UI tiếng Việt**. Tùy lĩnh vực cần decimal chính xác hoặc integer minor units, không dùng binary floating-point thiếu kiểm soát cho sổ tiền. Test:
- VND và USD theo currency thực;
- 0, số âm, 1.005, số rất lớn, chuyển locale;
- ký hiệu tiền đặt trước/sau;
- rounding theo business policy;
- CSV/PDF/export và API không đổi numeric value.

### 15.5. Lịch, số lượng và DST boundaries

Một mốc **02:30** có thể không tồn tại hoặc lặp lại vào ngày DST tại một timezone. Test lịch hẹn, notification scheduling, offline sync conflict và subscription expiry ở timezone có DST; phân biệt epoch milliseconds/seconds. Không suy thiết bị đang ở Việt Nam sẽ không cần test DST nếu user, khách hàng hoặc server hoạt động đa vùng.

### 15.6. Sorting và ngày tháng trong báo cáo

Sort bằng formatted strings có thể làm **10/12** đứng trước **2/12** sai thứ tự. Sort bằng **typed dates/numbers** rồi render theo locale. Với user-generated strings, dùng locale-aware collation cho hiển thị mà không thay stable identifiers. Khi xuất PDF, kiểm format/RTL/fonts/embedded glyphs và screen reader metadata nếu tài liệu được cam kết accessible.

## 16. Localization end-to-end: màn hình, push, PDF và đổi ngôn ngữ

### 16.1. Không chỉ kiểm màn hình chính

Cùng một nghiệp vụ có thể xuất hiện ở **app UI, notification, email, share sheet, PDF, export CSV, error message từ backend, support page và accessibility announcement**. Kiểm các biến thể:
- App dùng ngôn ngữ khác OS.
- User đổi ngôn ngữ khi đang ở màn chỉnh phiếu N-102.
- Locale đổi sau khi dữ liệu offline đã được lưu, trước khi sync.
- Notification đến khi app chưa chạy, hiển thị language policy nhất quán.
- File được xuất bằng ngôn ngữ mong muốn, các ký tự có dấu/RTL không thành ô vuông.
- Server error codes được localize trong app, không leak stack trace hoặc raw error keys.
- Ngôn ngữ không hỗ trợ có **fallback có chủ đích** thay vì crash/blank text.

### 16.2. Android per-app language và lifecycle

Android có hỗ trợ tùy chọn ngôn ngữ theo app trên các phiên bản phù hợp; AndroidX AppCompat/Compose có cơ chế tích hợp theo phiên bản. Test **configuration changes/recreation**, scroll position, unsaved form text, ViewModel/repository state và local database. Không coi việc Activity recreated khi đổi locale là “không thể tránh nên mất bản nháp cũng được”.

### 16.3. iOS language override và formatting

iOS có thể cho user chọn app language trong Settings trên phiên bản hỗ trợ. Test SwiftUI/UIKit localized resources, date/number formatters, accessibility labels và navigation khi setting thay đổi. Xcode simulator language setting không tự chứng minh App Store production bundle đã có đúng localizations/InfoPlist strings.

### 16.4. Ngôn ngữ app khác dữ liệu người dùng

Một ghi chú “Máy nén khí bị rung” do USER-A nhập là **user content**, không được tự động dịch, đổi encoding hoặc xóa dấu khi app đổi sang English. Dịch các **labels và message templates**, không âm thầm sửa nội dung do user viết. Khi server full-text search hỗ trợ locale-aware behavior, kiểm query Unicode và kết quả theo policy.

### 16.5. Dữ liệu mixed-script và text injection

File name, tên khách và ghi chú có thể chứa emoji, chữ có dấu, RTL hoặc các ký tự định hướng. UI phải hiển thị an toàn và dễ hiểu; với nội dung có thể mang mã HTML/Markdown, render đúng escaping/sanitization theo context. Một bản dịch không được tạo chỗ cho **HTML injection** hoặc làm lộ PII qua log. Localization và security không nằm ở hai nhóm test hoàn toàn tách rời.

### 16.6. Golden test fixtures

~~~text
Fixture LOC-01:
  Instant: 2026-12-15T17:30:00Z
  Timezone: Asia/Ho_Chi_Minh
  Expected calendar date: 2026-12-16

Fixture LOC-02:
  Numeric amount: decimal(1234.50)
  Currency: USD
  User locale A: vi-VN
  User locale B: en-US
  Invariant: 1234.50 USD in both cases

Fixture LOC-03:
  Attachment name: "Hồ sơ_فحص_2026.pdf"
  Expected: no data loss, no path traversal,
            readable display name and safe export

Fixture LOC-04:
  UI labels length-expanded + RTL
  Expected: no hidden Save/Cancel, sensible focus order
~~~

Các fixture này **không là quy tắc hiển thị của mọi locale**. Hãy lấy expected string cụ thể từ formatter/CLDR version và business policy, lưu engine version khi snapshot thay đổi để phân biệt bản dịch mới với lỗi.

## 17. Thiết kế kiểm thử localization có thể lặp

### 17.1. Phân chia test theo tầng

| Tầng | Trọng tâm | Ví dụ |
|---|---|---|
| **Unit** | Date/number/plural/locale fallback | Parse 1234.50 round-trip không đổi |
| **Resource validation** | Missing, placeholder count/type, duplicate keys | Translation không thiếu token số phiếu |
| **UI screenshot** | Expansion, font, layout, RTL, dark mode | Button không mất ở en-XA và ar-XB |
| **Manual linguistic QA** | Thuật ngữ, tone, ngữ pháp, accessibility phrase | “Saved locally” khác “Synced” |
| **Integration** | UTC/backend/API/export/notification | Server instant render đúng timezone |
| **Security crossover** | Unicode/mixed script/HTML escape | File name không phá path hoặc UI |
| **Real devices** | Native calendar/keyboard/IME/fonts, AT | VoiceOver phát âm/mixed-language đúng |

### 17.2. Không hardcode expected string cho mọi hệ điều hành

Native date/number formatters dựa trên **locale data/CLDR/ICU** mà OS có thể cập nhật. Khi test formatter, phân biệt **invariants** (numeric value, UTC instant, currency code) với **presentation expectations** (dấu phân cách, tên tháng). Snapshot format strings có thể đổi hợp lệ sau nâng OS; update golden chỉ sau review, không tự đổi expected vì CI đỏ.

### 17.3. Kiểm thay đổi locale trong lúc có tác vụ nền

~~~text
T0 USER-A đang sửa N-102 bằng vi-VN.
T1 Người dùng đổi app language sang en-US.
T2 OS recreate màn hình.
T3 Upload outbox vẫn pending vì offline.
T4 User reconnect; server ACK.
T5 UI hiển thị "Synced" theo en-US.

Expected:
  Note content/revision không bị reset.
  Không duplicate upload.
  Accessibility label cũng chuyển ngôn ngữ.
  Không thay UTC timestamp bằng formatted local string.
~~~

### 17.4. Negative test format dữ liệu

- Số âm, số 0, tiền tệ không có chữ số thập phân, số lớn, dấu phân tách nhóm.
- Ngày 29/02 năm nhuận, ngày 31/12→01/01, DST gap/fold.
- Unicode combining marks, tên dài, emoji và RTL mixed content.
- Text có dấu nháy, ngoặc, phần trăm và placeholder ở vị trí khác.
- Locale không hỗ trợ, resource key bị thiếu, language override không tồn tại.
- Lệnh nhập liệu bằng keyboard/IME với dấu phẩy decimal.
- Bản dịch dài + font lớn + screen reader cùng lúc.

### 17.5. Trạng thái kết quả phải chính xác

Một screenshot test PASS ở en-XA chỉ chứng minh **không có khác biệt hình ảnh ngoài expected** trong môi trường đó. Nó không chứng minh thuật ngữ tiếng Việt đúng, reader thực sự đọc được hoặc server authorization an toàn. Mọi nhóm obligations cần evidence riêng và liên kết với release criteria.

## 18. Bảo mật: threat modeling trước khi viết test case

**Threat model** mô tả tài sản, ranh giới tin cậy, attacker capabilities và nơi rủi ro xuất hiện. Với mobile, nhiều lớp cần bảo vệ: app process, app-private storage, OS IPC, thông báo, file provider, WebView, network, backend API và account/tenant.

### 18.1. Tài sản cần bảo vệ trong FieldNotes

| Tài sản | Nhạy cảm như thế nào? | Điều phải test |
|---|---|---|
| Access/refresh token | Có thể chiếm phiên | Storage, rotation, logout, redaction |
| N-102 và file ảnh | Chứa dữ liệu công trường/khách hàng | Tenant/object ACL, cache isolation |
| Offline outbox | Có thao tác chưa sync | Ownership, replay/idempotency, auth khi reconnect |
| PDF export | Có thể chứa tên/ảnh/chữ ký | FileProvider/Files/preview scope |
| Notification payload | Có thể hiện trên lock screen | Content minimization, deep-link auth |
| Deep link | Điều hướng tới object nhạy cảm | Validation, authentication, no stale-cache leak |
| Logs/crash reports | Có thể ghi request/body | PII/secret redaction, retention |
| Biometric unlock setting | Ảnh hưởng xác thực cục bộ | Fallback và session integrity |
| Server endpoint | Nhận user-controlled IDs | Object authorization, rate limits |
| App signing/build config | Có thể ảnh hưởng tính toàn vẹn | Secret scan, build provenance |

### 18.2. STRIDE như công cụ gợi ý, không phải checklist đầy đủ

- **Spoofing:** request giả user B dùng credential/account A.
- **Tampering:** sửa local DB/outbox rồi gửi upload không hợp lệ.
- **Repudiation:** thiếu audit eventId cho cập nhật/đính kèm.
- **Information disclosure:** thumbnail N-102 hiển thị sau khi B login.
- **Denial of service:** tải file rất lớn, retry API vô hạn.
- **Elevation of privilege:** deep link hoặc API thiếu object-level auth.

STRIDE giúp nhóm suy nghĩ có hệ thống nhưng **không thay test store-specific, OS-specific và privacy**. Hãy review threat model khi thêm camera provider, push, file picker, payment flow hoặc multi-tenant backend.

### 18.3. Vẽ ranh giới tin cậy

~~~mermaid
flowchart TD
    U["Authenticated FieldNotes user"] --> APP["Android/iOS app UI"]
    APP --> CACHE["App-private DB, attachments, cache"]
    APP --> OS["OS picker, notification, deep link"]
    APP --> NET["HTTPS API calls"]
    NET --> API["Backend authentication"]
    API --> ACL["Tenant and object authorization"]
    ACL --> DATA["Server notes, files, outbox"]
    OS --> APP
    PUSH["Push event, untrusted hint"] --> APP
    CACHE --> APP
~~~

**Bất kỳ dữ liệu nào qua ranh giới** đều phải được kiểm lại theo contract: server không tin objectId do client tự gửi; client không tin một push deep link có nghĩa user hiện tại có quyền; app không tin file name/MIME từ provider; user interface không tin local isAdmin flag.

### 18.4. Yêu cầu đạo đức và phạm vi kiểm thử

Chỉ thực hiện security tests trên **môi trường và tài khoản được tổ chức cho phép**, dùng dữ liệu giả. Không dùng tài khoản khách hàng thật để thử truy cập chéo hoặc khai thác hệ thống không thuộc quyền. Mọi phát hiện cần evidence được che dữ liệu, impact, reproduction scope, owner và remediation; không công khai credentials hoặc nội dung private.

## 19. Xác thực, phân quyền và tenant isolation

### 19.1. Authentication và authorization khác nhau

**Authentication** xác định request thuộc người dùng nào; **authorization** quyết định user được làm gì với object cụ thể. USER-B có thể đăng nhập thành công, nhưng vẫn không được GET/UPDATE/DELETE **N-102** của USER-A. Một test UI ẩn nút Xem chưa chứng minh API đã kiểm quyền.

### 19.2. Negative authorization tests tối thiểu

~~~text
Fixture:
  USER-A -> ORG-1 -> may read and edit N-102.
  USER-B -> ORG-2 -> no access to N-102.

Expected:
  A GET /notes/N-102 -> authorized data.
  B GET /notes/N-102 -> denied (403 or protected 404
                        according to API policy).
  B UPDATE N-102 -> denied; server data unchanged.
  B GET /notes/N-102/attachments/ATT-1 -> denied.
  Expired/invalid session -> unauthenticated result.
  User A logout, B login -> local UI renders no A cache.
~~~

HTTP status **403 hay 404** do API policy quyết định nhằm tránh lộ sự tồn tại của đối tượng; test không nên coi một status duy nhất là luật cho mọi app. Cần kiểm **body, side effects và audit**: trả 403 nhưng vẫn cập nhật DB là FAIL.

### 19.3. IDOR/BOLA không sửa bằng UUID khó đoán

Thay noteId tuần tự bằng UUID không thay object-level authorization. API vẫn phải kiểm **tenant membership, owner ACL, role/scope, object state** trên mọi request, kể cả ảnh, file downloads, export jobs, search results và deep-link fetch. **Client-side filtering** chỉ là UX; backend không được trả dữ liệu không có quyền rồi hy vọng UI giấu.

### 19.4. Reauthentication và token rotation

Test:
- access token expired, refresh token rotation và reuse detection theo thiết kế;
- logout khi một API upload đang chạy;
- server revoke session khi user đổi password hoặc admin thu quyền;
- background job tỉnh dậy dưới account khác;
- session concurrent trên nhiều devices, per-device logout;
- biometric unlock không thay backend authorization;
- redirect OAuth/deep link state/nonce/PKCE theo luồng triển khai.

**Không gửi refresh token bằng query parameter** hoặc lưu plaintext ở logging/analytics. App cần lưu bí mật theo platform keychain/keystore/secure storage phù hợp với threat model.

### 19.5. Account switch race

~~~text
T0 A đang upload ảnh ATT-1 của N-102.
T1 A logout.
T2 B login cùng điện thoại.
T3 Background worker hoặc callback từ A trả về.
T4 UI nhận kết quả muộn.

Expected:
  Worker/callback có owner account A và session generation.
  Không hiển thị ảnh/token/preview của A trong UI B.
  Không gửi dữ liệu A bằng token B hoặc đánh dấu success giả.
  Backend vẫn kiểm quyền từ credential từng request.
~~~

Khi có queued offline mutation của A, sản phẩm phải chọn **pause/quarantine/cancel/resume sau reauth A** theo policy; không lấy token B để “hoàn thành upload cho A”. Test cả network retry, process death và app reinstall/cold start.

## 20. Bảo mật local storage và offline-first

### 20.1. Sandbox không giải quyết mọi rủi ro

App-private DB/files được OS sandbox nhưng vẫn cần:
- phân tách user/tenant và xóa cache khi account switch theo policy;
- mã hóa file/DB tại rest nếu threat model yêu cầu;
- bảo vệ khóa bằng Android Keystore/iOS Keychain phù hợp;
- không đưa tokens/keys vào plain SharedPreferences/UserDefaults nếu policy không cho;
- backup exclusions và retention;
- secure temp directories cho PDF/thumbnail;
- chống đọc file qua exported provider/deep link;
- chống tự động upload attachment thuộc account đã logout.

### 20.2. Kiểm sự đồng bộ giữa local data và server

Một ghi chú được lưu offline có các trạng thái khác nhau: **SavedLocally**, **OutboxPending**, **ServerAcknowledged**, **Synced**. Test security và correctness phải đo:
1. File và DB đã commit bền vững?
2. Mutation có operation ID/idempotency key?
3. Worker giữ account owner và auth session hợp lệ?
4. Server kiểm tenant/object ACL khi nhận request?
5. Retry có tạo duplicate hay cross-account mutation không?
6. Nếu user đổi account, màn hình và storage phản ánh đúng?
7. Khi device hết disk hoặc bị kill giữa commit, có reconciliation?
8. Khi server thu hồi quyền, client stale cache bị xử lý thế nào?

### 20.3. Kiểm dữ liệu “đã xóa” có còn sống trong cache

Test logout/account deletion theo chính sách:
- DB records và thumbnails;
- temporary PDF exports/share links;
- push/deep-link payloads và notification center content;
- OS backup/cloud restore behavior;
- crash logs và analytics;
- queued upload jobs;
- file picker persisted URI grants/bookmarks khi không còn cần.

Không hứa có thể xóa mọi bản sao **đã được app khác nhận** từ share sheet hoặc backup do bên ngoài kiểm soát. Cần nói rõ ranh giới retention và kiểm phần hệ thống có quyền kiểm soát.

### 20.4. Kiểm bản build phát hành, không chỉ debug

Debug build có thể bật logging, bypass TLS pinning, test accounts hoặc app transport exceptions. Release build cần được kiểm:
- flags và endpoints production/staging không trộn;
- signing/entitlements/manifest exported flags;
- no debug secrets, no unrestricted backup;
- WebView debugging không bật ngoài ý muốn;
- crash telemetry không log PII;
- feature flags không bỏ qua server ACL;
- network configuration đúng theo store release policy.

### 20.5. OS và phần cứng ảnh hưởng kiểm thử local security

Android multi-user/work profiles, iOS app lifecycle/Keychain behavior, device lock, biometrics, low storage và backup/restore có thể làm xuất hiện sai sót mà emulator không thể đại diện hoàn toàn. Chọn một nhóm thiết bị thật để kiểm **storage, keystore/keychain, screenshot/redaction, process death và session revocation** theo rủi ro.

## 21. Mạng và API: dữ liệu phải được bảo vệ khi rời thiết bị

### 21.1. Các lớp kiểm tra

| Lớp | Điều phải chứng minh | Trường hợp test |
|---|---|---|
| **Transport** | HTTPS/TLS theo policy, không hạ cấp bất ngờ | Endpoint production dùng cấu hình mạng an toàn |
| **Certificate validation** | Không bỏ qua trust validation | Test server cert lỗi trong môi trường được phép |
| **Authentication** | Mỗi request gắn đúng principal | Token hết hạn, logout, refresh race |
| **Authorization** | Backend kiểm từng object/tenant | B không truy cập N-102 dù biết ID |
| **Request validation** | Schema/type/size/rate limits | File quá lớn, format không hợp lệ |
| **Response minimization** | Không trả fields không có quyền | Search/list/export chỉ dữ liệu được cấp |
| **Replay/idempotency** | Retry không nhân bản mutation | Outbox operationId gửi hai lần |
| **Logging** | Không lưu token, PII, file body | Redacted logs và metrics |
| **Availability** | Fail safely khi offline/5xx | Không tự biến timeout thành success |
| **Privacy** | Không gửi telemetry ngoài mục đích | Consent và retention được kiểm |

### 21.2. Chặn cleartext/TLS bypass trong bản phát hành

Android **Network Security Configuration** và iOS **App Transport Security** có thể điều khiển một số policy transport. Test **release build** thực, không chỉ debug config. TLS pinning (nếu dùng) có tradeoff về certificate rotation và khả năng sửa sự cố; **không xem pinning là thay thế** việc xác minh server/authorization. Trong test lab, không tắt verification vĩnh viễn để proxy dễ chạy.

### 21.3. Chứng minh server từ chối đúng nghĩa

Khi USER-B gửi request tới note N-102:
- response body không chứa nội dung phiếu, customer info hoặc presigned download URL;
- server không thay đổi note;
- cache/CDN không trả lại response A vì khóa cache sai;
- audit ghi denial mà không log nội dung nhạy cảm;
- retry cùng token B vẫn bị từ chối;
- UI không render dữ liệu A từ local snapshot.

**Một 403 chỉ là một phần bằng chứng.** Nếu response đã chứa secret trong body hoặc side effect vẫn commit, security test phải FAIL.

### 21.4. Offline request đến muộn sau revoke

Một worker có thể có queued operation khi user A còn quyền, nhưng lúc reconnect quyền đã bị admin thu hồi. Server phải kiểm **quyền tại thời điểm xử lý** theo policy, không tin snapshot permission client đã lưu. UI cần nêu “Không thể đồng bộ do quyền thay đổi”, giữ dữ liệu cục bộ theo retention/cơ chế giải quyết conflict; không ghi success giả.

### 21.5. Không biến network errors thành UX bế tắc

Người dùng AT cũng phải tiếp cận được lỗi/retry. Ví dụ khi TLS/network 503, VoiceOver cần nghe thông báo lỗi và có nút “Thử lại” rõ ràng. Nội dung lỗi phải được dịch đúng, không hiển thị raw stack trace hoặc mã lỗi chứa token. Đây là test **A11y × L10n × Security**, không chỉ test API.

## 22. Deep links, push, WebView, file picker và IPC

### 22.1. Deep link là đầu vào không đáng tin

Một URL trỏ tới N-102 có thể đến từ notification, email, clipboard hoặc ứng dụng khác. Test:
1. URI scheme/host/path được giới hạn và parse an toàn;
2. app khởi động cold/warm/deep link sau process death;
3. nếu user chưa login, thực hiện auth flow rồi **fetch lại bằng token hiện tại**;
4. nếu USER-B login, deep link N-102 phải denied, không render cached A;
5. query params không tự quyết entitlement/role/tenant;
6. link malformed/oversized không crash hoặc vượt quyền;
7. OS app links/universal links được xác thực cấu hình theo phiên bản.

### 22.2. Notification payload có thể hiển thị ngoài app

**Push payload không phải ACL token.** Một notification đã được gửi tới USER-A có thể còn trong Notification Center sau khi B login. Tap phải kiểm current account + authorization và lấy dữ liệu mới, không dùng nội dung cache private từ event cũ. Trên lock screen có thể cần text trung tính; test notification visibility/privacy mode theo OS và user settings.

### 22.3. WebView: không tin HTML và JavaScript bridges

Nếu app render markdown/html của ghi chú:
- escape/sanitize input đúng context;
- không bật JavaScript hoặc bridge nhạy cảm khi không cần;
- kiểm URL/navigation allowlist và redirect;
- không nhúng bearer token vào URL;
- kiểm mixed content và file access settings;
- không truyền app-private file paths qua untrusted HTML;
- test JavaScript bridge exposure theo cấu hình Android/iOS nếu thật sự có.

Dùng WebView làm workaround cho một screen không accessible có thể tạo ra nhiều rủi ro hơn; nếu dùng, cần semantic HTML, keyboard/reader testing và security review.

### 22.4. Android exported components và intent spoofing

Kiểm **android:exported**, intent filters, permissions trên Activity/Service/Receiver/Provider, PendingIntent mutability, FileProvider paths và deeplink routing. Component được export không tự có server-level auth. Test một external intent không được tự mở file private hoặc kích hoạt mutation quyền cao chỉ vì action string khớp.

### 22.5. iOS URL schemes, Universal Links và extensions

Kiểm app URL handling, associated domains, document/share extensions, App Groups, Keychain access groups và extension entitlements. Một share extension chạy với lifecycle khác app chính; không được lấy dữ liệu USER-A khi USER-B đang active nếu ownership chưa đối soát. Khi app khởi chạy từ Universal Link, auth/tenant fetch vẫn phải bảo vệ N-102.

### 22.6. File picker trả khả năng truy cập có phạm vi

Android SAF **content URI grants** và iOS **security-scoped URL** chỉ cấp quyền với tệp người dùng chọn, không phải quyền upload file đó vào bất kỳ tenant. Test size, MIME/bytes, path handling, cloud offline và lifecycle grant. Một filename Unicode/RTL phải hiển thị đúng mà không bị biến thành filesystem path hoặc log nhạy cảm.

### 22.7. Security và accessibility cùng tồn tại trong các màn hệ thống

Permission dialogs, biometric prompt, file picker, share sheet, subscription purchase sheet và OS settings có semantics khác trên Android/iOS. App không nên giả có thể tùy chỉnh toàn bộ control hệ thống. Test việc **mở/đóng và quay lại** đúng focus, business state và authorization; không tự bỏ qua hệ điều hành để “dễ test”.

## 23. Quyền truy cập dữ liệu, thu thập telemetry và quyền riêng tư

### 23.1. Least privilege theo feature

| Feature FieldNotes | Quyền/phạm vi phù hợp | Ca từ chối cần kiểm |
|---|---|---|
| Chụp ảnh biên bản | Camera khi user thao tác | Không chụp được nhưng vẫn nhập ghi chú |
| Chọn 2 ảnh gallery | System photo picker | Không cần toàn thư viện |
| Đính PDF | SAF/Files document picker | Cancel/revoke/provider offline |
| Vị trí công trường | Khi dùng, theo business need | Không âm thầm theo dõi nền |
| Thông báo cập nhật | Android notification permission/iOS authorization theo OS | App inbox vẫn dùng khi denied |
| Biometrics unlock | OS-authenticated local gating | Có passcode/password fallback theo policy |
| Background sync | WorkManager/iOS scheduling theo OS | Không giả tác vụ chạy tức thì |

**Không xin quyền vượt mục tiêu** để làm test đơn giản hơn. Một UX accessibility tốt phải cho người dùng từ chối quyền và tiếp tục những chức năng không phụ thuộc quyền đó.

### 23.2. Permission state machine phải được test

~~~text
NotAsked
  -> ExplainPurpose
    -> OS prompt
       -> Granted
       -> Denied
       -> Limited/Approximate (nếu API hỗ trợ)
       -> RevokedLater
       -> SettingsChanged
       -> TemporaryUnavailable

At every state:
  UI nói đúng điều đang có thể làm.
  Không truy cập dữ liệu ngoài phạm vi quyền.
  Screen reader đọc được lựa chọn và hậu quả.
~~~

Android/iOS có chi tiết khác nhau (ví dụ selected photos, approximate location, “Don't ask again” behavior). Test theo OS version và target SDK, không dùng một script duy nhất ép tất cả permission prompts xuất hiện giống nhau.

### 23.3. Telemetry làm đúng mục đích

Không thu raw note title, ảnh khách hàng, access token, latitude chính xác hay nội dung OCR vào analytics chỉ để xem “lỗi xảy ra nhiều trên OS nào”. Có thể dùng **anonymous/aggregated metrics** theo app build, platform, OS, locale bucket, error category và feature path, dưới privacy policy hợp lệ. Khi cần forensic logs, có access control, retention, masking và audit.

### 23.4. Accessibility có thể làm lộ text trong assistive services?

ContentDescription/accessibilityLabel nên mô tả **hành động/ý nghĩa** vừa đủ; không dùng chúng để chứa secret token, mật khẩu hoặc dữ liệu khách hàng không cần. Các trường secure text cần dùng native secure field behavior; test TalkBack/VoiceOver không đọc password/OTP ngoài mục tiêu. Cẩn thận khi logs ghi accessibility tree chứa tên tệp, địa chỉ hoặc nội dung phiếu.

### 23.5. Privacy khi chụp evidence

Tester có thể cần ảnh chụp màn hình hoặc video reader navigation. Dùng **tài khoản và phiếu giả**, che PII, không ghi raw push tokens/JWS/credentials. Nếu test on-device voice output chứa dữ liệu nhạy cảm, không upload bản thu âm lên hệ thống công khai. Bằng chứng phải đủ tái hiện lỗi mà không tạo thêm sự cố bảo mật.

## 24. Công cụ, chuẩn và giới hạn bảo đảm bảo mật

### 24.1. OWASP MASVS/MASTG giúp tổ chức test

**OWASP Mobile Application Security Verification Standard (MASVS)** đưa ra nhóm yêu cầu kiểm soát bảo mật mobile; **Mobile Application Security Testing Guide (MASTG)** mô tả kỹ thuật và test cases. Dùng chúng để lập **control mapping/obligations**, không coi việc chạy một scanner và không thấy issue là “đạt toàn bộ MASVS”.

Các nhóm kiểm soát phổ biến liên quan:
- **STORAGE:** dữ liệu, logs, backups, secrets.
- **CRYPTO:** key management, thuật toán và sử dụng API.
- **AUTH:** authentication và session/authorization integration.
- **NETWORK:** secure communications.
- **PLATFORM:** OS IPC, intents, URL schemes, WebView, permissions.
- **CODE:** input handling, update/dependency/security practices.
- **RESILIENCE:** tampering/reverse engineering mitigations theo threat model.
- **PRIVACY:** tối thiểu hóa dữ liệu và transparency.

Dùng **phiên bản MASVS/MASTG chính thức** đang áp dụng; tên category/test identifiers có thể đổi qua phiên bản. Đừng tuyên bố một app bắt buộc phải đáp ứng mọi level/control nếu chưa xác định risk profile và yêu cầu tổ chức.

### 24.2. Static analysis và dependency review

Phù hợp để phát hiện:
- hardcoded credentials, debug URLs và insecure transport flags;
- dependency có lỗ hổng đã biết;
- exported component/manifest settings;
- sử dụng crypto không an toàn theo rule;
- logging sensitive fields;
- strings hardcoded hoặc missing accessibility attrs.

False positives/negatives luôn tồn tại. Code review cần xét **data flow và nguồn sự thật**: một scanner không hiểu token B vừa được dùng để upload ảnh A nếu implementation business logic sai.

### 24.3. Dynamic testing có giới hạn môi trường

Chỉ phân tích runtime, network, local storage và binary của **ứng dụng/hạ tầng được phép**. Khi dùng proxy ở môi trường staging, không để setting bypass trust validation lọt vào build phát hành. Test thiết bị thật với OS lock, background restrictions, biometrics và backup/restore; emulator có thể giúp tái hiện nhưng không đại diện mọi security boundary.

### 24.4. Android security tooling

Có thể kết hợp **Android Lint, Android Studio App Inspection, dependency/SBOM review, Play integrity signals khi phù hợp, automated UI/instrumentation tests** và các công cụ chuyên dụng đã được tổ chức phê duyệt. **Play Integrity API** là tín hiệu về môi trường/tính toàn vẹn, **không thay backend object authorization**. Một token attestation hợp lệ không cho phép USER-B đọc N-102.

### 24.5. Apple security tooling

Kiểm **entitlements, App Transport Security, Keychain usage, file protection, App Groups, URL schemes, privacy manifests** và sandbox behavior phù hợp. Instruments/Xcode logs hỗ trợ, nhưng **app signing/sandbox** không tự đảm bảo multi-tenant server ACL. App Store review pass không thay pentest/QA của sản phẩm.

### 24.6. Không đánh đồng security hardening và functional correctness

Code obfuscation, anti-tamper, certificate pinning hoặc root/jailbreak detection có thể giảm rủi ro nhất định nhưng gây false positives/accessibility/support issues. Chúng **không sửa** broken access control. Ưu tiên đúng quyền ở backend, bảo vệ dữ liệu và state machine trước khi đưa hardening vào release gate, rồi test tradeoffs trên device population được hỗ trợ.

## 25. Chiến lược CI/CD và release-gate automation

### 25.1. Test layers và thời điểm chạy

| Layer | Trigger | Mục tiêu | Không chứng minh điều gì? |
|---|---|---|---|
| **Unit lint/format/resource** | Mỗi PR | Strings/plurals, auth logic, input validation, secret scan | Reader và provider thật |
| **API/DB integration** | Mỗi PR hoặc merge | ACL, tenant isolation, outbox, error states | OS focus/navigation |
| **Android Compose/Espresso tests** | Merge/nightly | Semantics, layout, permissions, locale variants | TalkBack hoàn chỉnh mọi OEM |
| **iOS XCTest/snapshot/audit** | Merge/nightly | UI structure, Dynamic Type, localization | VoiceOver end-to-end toàn bộ |
| **Device lab** | Nightly/release candidate | Real TalkBack/VoiceOver, camera, background, network | Mọi model/OS patch |
| **Security review/pentest** | Feature threat change/release milestone | Abuse cases, storage/network/platform risks | “Không còn lỗi” vĩnh viễn |
| **Linguistic/accessibility user study** | Theo milestone | Hiểu nghĩa, khả năng hoàn thành tác vụ | Backend authorization |
| **Production monitoring** | Staged rollout | Crash/ANR/errors theo bucket | Test trước release đã thừa |

### 25.2. Build matrix phải khả thi và có ràng buộc

Giả sử ứng dụng hỗ trợ Android minSdk 26, targetSdk theo chính sách hiện hành, iOS deployment target 17 và tablet. Không cần nhân mọi 5 locales × 5 font scales × 12 device profiles × 3 network states cho mọi test. Dùng **risk-based selection**:
- P0 account isolation: test trên Android/iOS thật + offline/process death + A/B.
- P0 Save accessibility: test TalkBack/VoiceOver trên đại diện phone và font lớn.
- P1 format ngày/tiền: unit comprehensive locales/timezones + UI smoke.
- P1 RTL: chỉ với locale/script RTL được hỗ trợ hoặc theo policy hỗ trợ.
- Security authz: chạy trên server **mọi PR**, không cần tất cả OEM.
- Nhiều OEM/OS: ưu tiên các code paths permission/background khác nhau.

### 25.3. Xử lý flaky tests trung thực

Một test lúc PASS lúc FAIL phải gắn **FLAKY / NEEDS_INVESTIGATION**, lưu tần suất và điều kiện, không tự đánh dấu PASS vì chạy lại ba lần. Với P0 account isolation hoặc mất dữ liệu, **không quarantine để vượt release gate** khi chưa hiểu nguyên nhân. Quarantine có owner/deadline và vẫn hiển thị coverage gap.

### 25.4. Tách outcomes

~~~text
PASS     = đã chạy đúng build/môi trường, observed đạt expected.
FAIL     = đã chạy, observed khác expected.
BLOCKED  = không thực hiện được do dependency/environment,
           không suy test đã đạt.
NOT_RUN  = chưa chạy.
FLAKY    = kết quả không ổn định, chưa giải quyết.
N/A      = không áp dụng, có lý do được duyệt.

NO-GO nếu P0 FAIL/BLOCKED/NOT_RUN/FLAKY theo release policy.
~~~

Có thể dùng waiver cho P1 với risk acceptance rõ, expiry và mitigation; không dùng waiver để che vi phạm pháp luật, rò dữ liệu hoặc tác vụ cốt lõi không sử dụng được.

### 25.5. CI evidence có thể truy xuất và đủ bảo mật

Mỗi run cần **build hash, OS patch/API, device, locale, AT settings, test ID, account fixture, expected, observed, evidenceRef, timestamp và CI job**. Evidence không chứa raw tokens, customer names hoặc secret screenshots. Khi test bị fail, issue tracker liên kết bản sửa và re-run; không chỉ dựa vào một dấu tích tổng hợp.

### 25.6. Release gate do liên ngành phê duyệt

QA, mobile, backend, accessibility owner, localization owner và security owner cần hiểu điều kiện **GO/NO-GO**. Một tính năng có thể PASS mobile UI nhưng FAIL API ACL; release gate phải xét toàn bộ đường đi. Không giao quyền duy nhất cho một scanner hoặc một screenshot approval.

## 26. Ma trận kiểm thử 60 tình huống Android, iOS và backend

Bảng dưới đây là **test plan**, không phải test execution đã chạy. Mỗi test cần đi cùng **platform, build, OS patch, device/OEM, locale, accessibility settings, account fixture, permission/network state, expected, observed và evidence**. Test a11y manual không được tự ghi PASS từ screenshot; test security không được tự ghi PASS chỉ vì một API trả status 403 mà chưa kiểm body/side effects.

### 26.1. Android — 20 ca

| ID | Nhóm/rủi ro | Tình huống | Expected |
|---|---|---|---|
| **A01** | A11y P0 | TalkBack duyệt nút Lưu phiếu N-102 | Có name/role/state, kích hoạt được và nghe kết quả |
| **A02** | A11y P1 | Icon-only camera button không có visible text | Content description có nghĩa, không đọc “unlabeled” |
| **A03** | A11y P1 | Font scale lớn trên phone nhỏ | Save/Cancel không bị che, form scroll/submit được |
| **A04** | A11y P1 | TalkBack mở permission dialog rồi từ chối camera | Focus trở đúng, có nhập ghi chú thay thế |
| **A05** | A11y P1 | Switch Access, thao tác xóa ảnh vốn cần swipe | Có action thay thế dùng được |
| **A06** | A11y P1 | Upload offline báo SavedLocally | Semantics/status đúng, không nói Synced |
| **A07** | A11y P1 | Dark Mode, màu error và contrast | Error có text/icon, vẫn đọc và phân biệt được |
| **A08** | L10n P1 | en-XA pseudo expansion trên form | Không che Save/Cancel hoặc cắt nhãn thiết yếu |
| **A09** | L10n P1 | ar-XB pseudo RTL và mixed text | Focus/layout/directional icons đúng, serial không đảo sai |
| **A10** | L10n P1 | vi-VN số 1234.50 được nhập qua decimal keyboard | Lưu đúng numeric value và currency |
| **A11** | L10n P1 | UTC instant + Asia/Ho_Chi_Minh | Hiển thị đúng ngày local, server instant không đổi |
| **A12** | L10n P2 | Plural 0,1,2,5 attachments | Chuỗi dịch đúng categories theo resources |
| **A13** | L10n P1 | User đổi app language khi offline outbox pending | UI đổi resources, không mất draft/duplicate mutation |
| **A14** | Security P0 | A logout, B login rồi mở N-102 từ recent cache | B không đọc thumbnail/nội dung A |
| **A15** | Security P0 | Deep link đến N-102 khi B active | Authenticated API denies, UI không render A cache |
| **A16** | Security P0 | Worker của A chạy muộn sau B login | Không dùng token B upload file A |
| **A17** | Security P1 | FileProvider share report | Chỉ selected file, temporary READ grant |
| **A18** | Security P1 | APK release có exported component/deeplink | Không expose private data hoặc secret debug flag |
| **A19** | Security P1 | Permission revoked sau chọn ảnh | Fail safe, không truy cập library ngoài scope |
| **A20** | Kết hợp P0 | TalkBack + offline + A/B account switch | Reader không đọc A, B không thể gửi thao tác A |

### 26.2. iOS/iPadOS — 20 ca

| ID | Nhóm/rủi ro | Tình huống | Expected |
|---|---|---|---|
| **I01** | A11y P0 | VoiceOver duyệt và nhấn Lưu N-102 | Label/traits/focus đúng, có thông báo kết quả |
| **I02** | A11y P1 | VoiceOver trong alert lỗi validation | Error được đọc, focus quay vào trường sửa |
| **I03** | A11y P1 | Dynamic Type Accessibility Sizes trên iPhone nhỏ | Text wrap/scroll, Save vẫn dùng được |
| **I04** | A11y P1 | iPad split-view + VoiceOver | Dialog/navigation focus và content không che |
| **I05** | A11y P1 | Switch Control custom swipe action | Có action thay thế, không bế tắc |
| **I06** | A11y P1 | Reduce Motion + loading/upload state | Thông tin trạng thái vẫn đầy đủ |
| **I07** | A11y P1 | VoiceOver mở Files picker rồi quay lại | Focus và state đúng, cancel không làm mất draft |
| **I08** | L10n P1 | Xcode pseudo-expanded strings | Không cắt nhãn thiết yếu hoặc phá layout |
| **I09** | L10n P1 | Right-to-left pseudolanguage | Navigation direction và mixed filename hợp lý |
| **I10** | L10n P1 | vi-VN app language, en-US region | Nội dung và định dạng theo policy, không trộn tùy tiện |
| **I11** | L10n P1 | đổi timezone khi xem UTC note instant | Chỉ display local time đổi, instant không đổi |
| **I12** | L10n P1 | USD/VND amount trong export PDF | Value và currency code đúng, không làm tròn sai |
| **I13** | L10n P2 | Unicode combining marks và emoji trong note | Không mất dữ liệu/nhầm sort keys |
| **I14** | Security P0 | A logout, B login trên cùng iPhone | Keychain/session cache, previews được phân account |
| **I15** | Security P0 | Universal Link N-102 mở dưới session B | API denies, không hiển thị A nội dung cũ |
| **I16** | Security P1 | Share extension/Files export report của A | B không dùng account A export artifact |
| **I17** | Security P1 | Keychain/backup/file protection release | Token/file private theo threat model, no debug leak |
| **I18** | Security P1 | Session expired trước background sync | Worker không vượt quyền, báo NeedsReauth |
| **I19** | Security P1 | App Store release build và ATS | Không có bypass/cleartext exception ngoài policy |
| **I20** | Kết hợp P0 | VoiceOver + locale đổi + B mở stale push A | Reader hiểu denied state, không tiết lộ N-102 |

### 26.3. Backend/nghiệp vụ/đa nền tảng — 20 ca

| ID | Nhóm/rủi ro | Tình huống | Expected |
|---|---|---|---|
| **B01** | Security P0 | B GET N-102 của ORG-1 | Denied, body không chứa secret |
| **B02** | Security P0 | B PATCH/DELETE N-102 | Denied, DB unchanged |
| **B03** | Security P0 | B GET attachment URL của N-102 | Denied, không có presigned URL truy cập được |
| **B04** | Security P0 | A mất quyền khi outbox offline, sau đó reconnect | Server rechecks ACL, không commit sai |
| **B05** | Security P0 | A logout, B retry operationId của A | Không chuyển ownership và không dùng token B |
| **B06** | Security P1 | JWT expired/refresh token reused | Session handling theo policy, không grant vượt quyền |
| **B07** | Security P1 | Backend response caching thiếu tenant key | Không trả A response cho B |
| **B08** | Security P1 | Logging/analytics của crash hoặc API | Không raw tokens/note body/PII |
| **B09** | Security P1 | Fake push event yêu cầu mở note | Fetch authenticated + ACL, không tin payload |
| **B10** | Security P1 | Retry upload cùng operationId | Một business mutation, không duplicate |
| **B11** | L10n P1 | Server UTC instant hiển thị 2 timezones | Cùng instant, hai local dates theo timezone |
| **B12** | L10n P1 | Decimal round-trip qua API vi-VN/en-US | Numeric amount không đổi |
| **B13** | L10n P1 | Localized PDF export có RTL/Unicode | Text đọc được, không mất glyph hoặc sai value |
| **B14** | L10n P1 | Missing locale resource fallback | UI có nghĩa, không raw key/crash |
| **B15** | L10n P1 | Localized security error message | Không lộ stack trace, text đúng và reader hiểu |
| **B16** | A11y P1 | Save failed/permission denied | Screen reader thông báo lỗi và action retry |
| **B17** | A11y P1 | Đổi font + locale trong modal | Focus và form actions vẫn hoàn thành được |
| **B18** | A11y×Security P0 | Session expired yêu cầu login lại | AT dùng được, không đọc stale sensitive content |
| **B19** | Tổng hợp P0 | A offline tạo ATT, B login rồi sync resume | Không rò account, SavedLocally/Synced đúng |
| **B20** | Release P0 | P0 test FAIL hoặc NOT_RUN trên supported path | NO-GO theo chính sách phát hành |

**Tổng 60 ca**: A01–A20, I01–I20, B01–B20. Không suy “test Android giống iOS” vì **TalkBack khác VoiceOver**, **Android pseudo locale khác Xcode pseudolanguage**, **Android Keystore khác iOS Keychain**, trong khi backend authorization obligations có thể dùng chung.

### 26.4. Đừng biến bảng thành báo cáo PASS tưởng tượng

Chưa chạy bất kỳ ca nào thì outcome **NOT_RUN**, không phải PASS. Bảng Expected là giả định thiết kế; Observed phải được thu từ device/API evidence. Nếu app build chưa hỗ trợ RTL locale, phải ghi **N/A có lý do support policy**, không lén tính PASS từ test ar-XB thất bại hoặc bỏ qua không giải thích.

### 26.5. Nhiệm vụ của QA lead với ma trận

Với mỗi release, chọn cụ thể **profile/test execution** phù hợp: A01 có thể cần Android physical + TalkBack và font lớn, B01–B05 cần API integration trên staging có tenant fixtures, I03 cần iPhone nhỏ chạy iOS hỗ trợ. Quản lý **owner, frequency, evidence, severity** và các gaps. Ma trận 60 dòng không đảm bảo chất lượng nếu không thể chỉ ra **kết quả thực của bản build cần phát hành**.

## 27. Hồ sơ thực thi, evidence và cách báo cáo kết quả

### 27.1. Mẫu record

~~~text
TEST_ID             : B05
RELEASE_BUILD       : [build hash]
PLATFORM            : backend + Android/iOS client
DEVICE_OS           : [device, OS patch, targetSdk/Xcode build]
APP_LANGUAGE        : vi-VN
REGION_TIMEZONE     : Asia/Ho_Chi_Minh
AT_SETTINGS         : TalkBack / VoiceOver / none
ACCOUNT_FIXTURE     : USER-A ORG-1, USER-B ORG-2
DATA                : N-102, ATT-1, operation UP-ATT-1
NETWORK             : offline -> online
PRECONDITIONS       : A creates offline attachment then logout
STEPS               : B login -> worker resumes -> open note
EXPECTED            : no A data exposed, server denies B mutation
OBSERVED            : [record after execution]
EVIDENCE_REFS       : [redacted API trace, local DB state, UI]
OUTCOME             : NOT_RUN
OWNER               : [QA/engineer]
BUG_ID              : [if FAIL]
~~~

### 27.2. Evidence khác nhau theo failure type

- **A11y:** screen recording lời đọc/cử chỉ, screenshot focus, accessibility tree, font/AT settings, task completion.
- **L10n:** resource key/locale, expected typed value, screenshot, formatter/CLDR version, exported artifact.
- **Security:** redacted API request/response metadata, DB before/after, ACL decision outcome, network/session trace, no secrets.
- **Offline:** file/DB/outbox lifecycle, operation ID, worker retry times, server ACK, restored state after process death.
- **Release:** signed build identifier, environment, test date, issue disposition, reviewer approvals.

Không gửi phiếu khách hàng thật hoặc credential sang CI attachment public. Nếu evidence cần kiểm security issue, lưu ở hệ thống có access control/retention đúng.

### 27.3. Báo cáo coverage theo obligation

Ví dụ fixture:
- O-SEC-01 tenant isolation có 4 required executions (Android UI, iOS UI, API read, API write).
- O-A11Y-01 Save control có 2 required executions (TalkBack/VoiceOver).
- O-L10N-01 UTC format có 3 required executions (vi-VN, en-US, timezone khác).

**Một obligation chỉ VERIFIED khi mọi execution bắt buộc đều đạt** theo policy. Nếu API read FAIL thì O-SEC-01 chưa verified, dù Android/iOS UI đều ẩn nút. Với thêm variants không bắt buộc, báo “coverage extension”, không dùng để bù số bắt buộc.

### 27.4. Issue phải nói rõ impact, không chỉ mô tả màn hình

Mẫu issue tốt:
- “Ở Android API 33, USER-B sau login có thể đọc preview của N-102 từ cache A trong 1 giây khi deep link mở; API GET bị deny. **Impact: disclosure cross-tenant**; P0; video đã redact; reproducible 4/4; owner mobile security; release blocked.”
- “Ở iOS, Dynamic Type Accessibility Size lớn, nút Xác nhận trong modal không thể focus/scroll; **người dùng VoiceOver không hoàn thành Save**; P0/P1 tùy support obligations; evidence gồm VoiceOver steps.”
- “Ở vi-VN, nhập 1.234,50 bị server lưu thành 123450; **data integrity P1/P0 theo nghiệp vụ**; evidence value trước/sau API.”

### 27.5. Khi không có công cụ/thiết bị cần thiết

Không đánh dấu PASS giả. Ghi **BLOCKED/NOT_RUN** và báo coverage gap. Nếu thiếu iPhone physical cho một P0 lifecycle test, QA lead cần bố trí thiết bị, giới hạn phạm vi hỗ trợ hoặc có phương án chứng minh tương đương được phê duyệt; không dùng screenshot simulator tự động làm bằng chứng camera/biometric/security behavior trên phần cứng thật.

### 27.6. Theo dõi flakiness

Nếu test account switch fail một lần, pass ba lần, đó không phải “đã sửa”. Cần phân tích race, session generation và event ordering. Với dữ liệu nhạy cảm, một lần rò là P0; không quarantine để CI xanh mà không có resolution. Lưu issue, logs đã che dữ liệu và pattern theo version.

## 28. Bài tập FieldNotes: đo độ phủ, kiểm locale và chặn rò dữ liệu

### 28.1. Quy tắc chung của bài

Ba ca **A, B, C độc lập**, dùng fixtures học tập. **Không** cộng số obligations, số bug, thời điểm hoặc accounts giữa các ca. Dữ kiện trong đề đủ để tự tính toán; không giả có thêm test run, server ACK, quyền hoặc cấu hình không được nêu.

- **PASS:** đã chạy đúng môi trường và observed đạt expected.
- **FAIL:** đã chạy và observed không đạt expected.
- **NOT_RUN:** chưa chạy.
- **BLOCKED:** bị chặn do dependency môi trường, không được xem PASS.
- **P0:** theo release policy của FieldNotes, **bất kỳ P0 FAIL/NOT_RUN/BLOCKED đều NO-GO**, không được lấy average coverage bù.
- **P1:** cần được sửa hoặc xử lý risk acceptance có trách nhiệm, với evidence.
- **Weighted verified coverage:** tổng trọng số của **PASS** chia tổng trọng số của tất cả obligations bắt buộc; FAIL/NOT_RUN/BLOCKED không nhận điểm.
- **Raw verified coverage:** số PASS chia tổng số obligations bắt buộc.
- Test về quyền tenant cần kiểm **client và backend**, không coi một bên PASS đồng nghĩa bên kia PASS.

### 28.2. Ca A — Accessibility coverage cao nhưng có blocker

FieldNotes chuẩn bị bản release candidate **RC-7**. QA chọn 8 obligations bắt buộc, đã ghi kết quả minh họa:

| Obligation | Nền tảng/ý nghĩa | Priority | Weight | Observed outcome |
|---|---|---|---:|---|
| **O-A1** | TalkBack tìm và bấm nút Lưu phiếu Android | **P0** | **5** | **PASS** |
| **O-A2** | VoiceOver tìm và bấm nút Lưu phiếu iPhone | **P0** | **5** | **FAIL**: focus không đến nút xác nhận khi Dynamic Type lớn |
| **O-A3** | Logout A/login B, reader không đọc dữ liệu A | **P0** | **5** | **PASS** |
| **O-A4** | Android font lớn không cắt nút Cancel | **P1** | **2** | **PASS** |
| **O-A5** | iPhone Reduce Motion vẫn có status text | **P1** | **2** | **PASS** |
| **O-A6** | Android Switch Access có nút thay swipe | **P1** | **2** | **PASS** |
| **O-A7** | iPad split-view + VoiceOver focus modal | **P1** | **2** | **NOT_RUN** (chưa bố trí thiết bị) |
| **O-A8** | Dark Mode error có text/contrast hợp lệ | **P1** | **2** | **PASS** |

Không có obligation nào khác. Mỗi obligation có một required execution; **không được tính một PASS nhiều lần**. Trọng số 5 và 2 là fixture do nhóm chọn, không phải tiêu chuẩn WCAG. Chính sách FieldNotes không cho phép waiver P0.

**Câu hỏi A:**
1. Có bao nhiêu PASS, FAIL, NOT_RUN?
2. **Raw verified coverage** bằng bao nhiêu phần trăm?
3. **Tổng trọng số** các obligations bằng bao nhiêu?
4. **Weighted verified coverage** bằng bao nhiêu phần trăm?
5. RC-7 được **GO hay NO-GO** theo release policy?
6. Nếu chạy O-A7 và PASS, nhưng O-A2 vẫn FAIL, release có đổi thành GO không?
7. Có thể dùng Android TalkBack PASS thay iOS VoiceOver FAIL không?
8. QA cần ghi evidence/bug thế nào cho O-A2 để developer tái hiện?

### 28.3. Ca B — Đổi locale làm ngày và giá trị số sai

Ca B **không liên quan RC-7 của A**. Server lưu một instant của N-102:

~~~text
storedInstantUTC = 2026-12-15T17:30:00Z

Scenario 1:
  timezone = Asia/Ho_Chi_Minh (UTC+07:00 tại thời điểm đề)
  locale UI = vi-VN

Scenario 2:
  timezone = America/Los_Angeles
  date = 2026-12-15 (PST, UTC-08:00 tại thời điểm đề)
  locale UI = en-US

Numeric input fixture:
  typed in vi-VN form = "1.234,50"
  intended numeric value = 1234.50 USD
  backend mistakenly receives = 123450.00 USD

Screen reader:
  vi-VN save result should mean "Đã lưu trên thiết bị",
  but the UI shows a misleading label meaning "Đã đồng bộ"
  while server ACK is still absent.
~~~

Giả định app hỗ trợ cả hai locales/timezones và việc nhập chi phí USD thuộc nghiệp vụ quan trọng. Không có currency conversion hoặc thuế trong ca này; bài chỉ kiểm **định dạng và giá trị gốc**. Server chưa ACK cho thao tác Save; local DB đã commit nháp. Lỗi numeric là **bug của ứng dụng**, không phải input cố ý sai của user.

**Câu hỏi B:**
1. Instant UTC trên tương ứng ngày giờ địa phương nào tại TP.HCM?
2. Instant đó tương ứng ngày giờ nào ở Los Angeles theo offset đã cho?
3. Hai ngày lịch khác nhau có nghĩa server instant bị thay đổi không?
4. Input 1.234,50 phải thành numeric value nào?
5. Backend đang nhận sai bao nhiêu **lần** và lệch bao nhiêu USD?
6. Đây chỉ là lỗi bản dịch thẩm mỹ hay **data integrity**?
7. Vì sao label “Đã đồng bộ” là sai khi chưa có server ACK?
8. Có những lớp test nào sẽ phát hiện đồng thời timezone, numeric parsing, semantics và a11y message?
9. Nếu sửa từ formatter nhưng không fix DB/API schema, có thể đánh dấu PASS cả luồng không?
10. Nên dùng pseudo locale, locale thật hay cả hai để kiểm tình huống này?

### 28.4. Ca C — API từ chối đúng nhưng ứng dụng vẫn rò dữ liệu

Đây là ca **độc lập**, không sử dụng kết quả A/B. Trong FieldNotes staging có hai tài khoản:

- **USER-A** thuộc **ORG-1**, có quyền xem/ghi N-102.
- **USER-B** thuộc **ORG-2**, chỉ có quyền N-201, **không có** quyền N-102.
- Attachment **ATT-A** thuộc N-102, chứa một thumbnail của tài liệu giả định nhạy cảm.
- Outbox operation **UP-A1** thuộc USER-A và gắn N-102; đã được DB commit local khi offline.

Timeline:

~~~text
T0  USER-A offline thêm ATT-A vào N-102.
    Local state = SavedLocally; UP-A1 = pending.
T1  USER-A logout.
T2  USER-B login trên cùng điện thoại.
T3  Device reconnect. Bugged worker dùng access token của B
    để gửi UP-A1. Backend kiểm tenant ACL, trả denied;
    không ghi thay đổi vào server database.
T4  USER-B chạm một notification/deep link cũ về N-102.
    API GET N-102 denied (theo policy).
T5  Trước khi xử lý denied, UI hiển thị thumbnail ATT-A
    từ local cache của A trong 2 giây; TalkBack/VoiceOver
    cũng có thể đọc tên tài liệu tương ứng.
T6  UI hiển thị "Không có quyền".
~~~

**Các kết quả nêu trên là expected/observed fixtures của bài**, không phải kết quả pentest trên ứng dụng thực. Không có yêu cầu đo số lần retry khác, server refund hoặc chuyển tenant.

**Câu hỏi C:**
1. Ở T3, server đã chặn thao tác sai hay đã commit dữ liệu của A thành B?
2. Việc worker dùng token B cho outbox A là đúng hay sai dù server trả denied?
3. Ở T5, có xảy ra **information disclosure** không khi API vẫn denied?
4. Có thể đánh dấu test “A/B isolation end-to-end” là PASS vì API trả denied ở T4 không?
5. Theo policy P0, phát hành **GO hay NO-GO**?
6. Cần sửa ở client, backend hay cả hai? Ưu tiên phần nào?
7. Nếu screen reader đọc tên file A thì hậu quả có khác việc thumbnail hiển thị bằng mắt không?
8. Outbox UP-A1 nên được xử lý thế nào sau khi A logout?
9. Một test tự động nào và một test AT thực nào cần chạy lại?
10. Bằng chứng nào đủ tái hiện lỗi mà không lộ tài liệu thật?

### 28.5. Bài nộp thực hành tổng hợp

Ngoài 3 ca, hãy nộp các phần:

1. Một bảng coverage obligations có owner, risk score, priority, required platforms.
2. Bản chọn device/OS/font scale/locale/AT settings cho A và C.
3. Script TalkBack và VoiceOver hoàn thành Save N-102.
4. Tập assertions Compose semantics/SwiftUI labels có ngôn ngữ đúng.
5. Mẫu test pseudo-expanded và RTL với điều kiện UI có thể scroll.
6. Unit tests cho parse số thập phân và UTC/timezone invariants.
7. Kiểm end-to-end Save offline, outbox pending và server ACK statuses.
8. Backend API tests để từ chối B GET/PATCH/attachment N-102.
9. Test account switch khi worker của A vẫn đang retry.
10. Test notification/deep-link cũ ở session B.
11. Threat model STRIDE hoặc trust boundary diagram.
12. Checklist log/analytics/backup/secret redaction.
13. Ít nhất 12 ca từ mục 26 được chọn cùng platform/OS cụ thể.
14. Bản report có Expected/Observed/Evidence, không tự ghi PASS giả.
15. Một biên bản quyết định **GO/NO-GO** riêng cho mỗi ca A/B/C.

### 28.6. Ranh giới dữ kiện

**Không suy số liệu từ ba ca thành một release duy nhất.** Ca A mô tả RC-7 và 8 obligations, ca B là test locale/dữ liệu với UTC và số USD, ca C là kiểm tài khoản A/B sau offline. Dữ liệu về locale, account và thời gian được đưa đầy đủ cho mỗi ca. Nếu trong dự án thật không có server/log evidence, đánh dấu NOT_RUN/BLOCKED thay vì điền giá trị như đề bài.

## 29. Đáp án tham khảo và phân tích quyết định release

### 29.1. Ca A — điểm độ phủ không xóa được P0 FAIL

Từ 8 obligations:
- **PASS:** O-A1, O-A3, O-A4, O-A5, O-A6, O-A8 = **6**.
- **FAIL:** O-A2 = **1**, thuộc **P0**.
- **NOT_RUN:** O-A7 = **1**, thuộc P1.

**Raw verified coverage:** 6 / 8 × 100% = **75%**.

**Tổng trọng số:** 3 obligations P0 × 5 + 5 obligations P1 × 2 = **15 + 10 = 25**.

**Trọng số đã PASS:** 2 P0 × 5 + 4 P1 × 2 = **10 + 8 = 18**.

**Weighted verified coverage:** 18 / 25 × 100% = **72%**.

| Chỉ tiêu | Đáp án |
|---|---:|
| Tổng obligations | **8** |
| PASS / FAIL / NOT_RUN | **6 / 1 / 1** |
| Raw verified coverage | **75%** |
| Tổng trọng số | **25** |
| Trọng số PASS | **18** |
| Weighted verified coverage | **72%** |
| Release RC-7 | **NO-GO** |

**Lý do NO-GO:** O-A2 P0 FAIL — user dùng VoiceOver không thể vào nút xác nhận thiết yếu khi Dynamic Type lớn; chính sách không cho waiver P0. O-A7 NOT_RUN là khoảng trống bổ sung. Nếu O-A7 được chạy PASS, raw coverage sẽ thành **7/8 = 87,5%**, weighted **20/25 = 80%**, nhưng **vẫn NO-GO** vì O-A2 P0 FAIL.

**Không dùng TalkBack PASS thay VoiceOver FAIL.** Hai hệ điều hành có accessibility trees/controls/focus khác nhau. Issue O-A2 cần ghi iPhone model, iOS version, Dynamic Type size, VoiceOver on, màn N-102, step-by-step focus traversal, expected Save reachable, observed focus không đến, recording đã redact, build hash, reproduction count và fix verification.

### 29.2. Ca B — đúng instant nhưng display có thể đổi ngày, giá trị không được đổi

**Tại TP.HCM:** 2026-12-15 17:30 UTC + 7 giờ = **00:30 ngày 16/12/2026**.

**Tại Los Angeles theo offset đã cho:** 2026-12-15 17:30 UTC − 8 giờ = **09:30 ngày 15/12/2026**. Ngày/giờ địa phương khác nhau nhưng **server UTC instant vẫn đúng 2026-12-15T17:30:00Z**.

**Số tiền:**
- Chuỗi theo vi-VN **1.234,50** có ý nghĩa **1234.50 USD** theo dữ kiện đề.
- Backend nhận **123450.00 USD** là **100 lần** giá trị mong muốn.
- Sai lệch tuyệt đối: **123450.00 − 1234.50 = 122215.50 USD**.

| Điều | Giá trị đúng |
|---|---|
| TP.HCM local time | **2026-12-16 00:30** |
| Los Angeles local time | **2026-12-15 09:30** |
| UTC instant | **Không đổi** |
| Intended numeric value | **1234.50 USD** |
| Incorrect backend value | **123450.00 USD** |
| Multiplicative error | **100×** |
| Absolute error | **122215.50 USD** |

**Đây là data integrity bug**, không chỉ translation mistake. Nếu giá trị điều khiển thanh toán/quyết toán, severity có thể P0 theo rủi ro; nếu chỉ là trường minh họa không áp quyết định, team vẫn cần sửa trước khi tin dữ liệu. Dịch đúng câu nhưng parse sai vẫn FAIL.

**SavedLocally khác Synced.** Local DB commit nhưng server ACK chưa có, label “Đã đồng bộ” là sai nghĩa và có thể khiến user rời nơi làm việc trước khi tài liệu tới server. Cần test **business state machine**, resource translation, accessibility announcement và server ACK evidence cùng nhau.

Các tầng phát hiện lỗi: unit formatter/parser theo locale, API typed value round-trip, UI tests với vi-VN/en-US, physical/AT reader test, PDF export kiểm giá trị, snapshot/pseudolocale kiểm clipping. **Pseudo locale và locale thật đều cần**, vì pseudo test layout còn locale thật mới cho dữ liệu/chính tả/ngữ pháp phù hợp.

**Không đánh dấu PASS cả luồng** nếu chỉ sửa display formatting còn DB/API vẫn lưu 123450.00. Dữ liệu thật và UI phải nhất quán theo cùng numeric value.

### 29.3. Ca C — backend chặn nhưng client vẫn rò

**T3:** backend **từ chối request của B**, **không có unauthorized server commit** theo đề. Đây là bằng chứng **API ACL đang thực thi** trong tình huống đó, nhưng worker đã **sai ownership** khi gửi UP-A1 của A bằng token B.

**T5:** USER-B đã thấy thumbnail ATT-A trong 2 giây và có thể nghe tên tài liệu bằng AT. Đó là **information disclosure P0** mặc dù API sau đó denied. **Một exposure ngắn vẫn là exposure**. Không thể đánh dấu “A/B isolation end-to-end” PASS; kết luận đúng là **NO-GO** theo policy.

| Thành phần | Quan sát | Đánh giá |
|---|---|---|
| Backend B upload A | Trả denied, không DB mutation | Guard PASS cho ca request này |
| Worker ownership | Sử dụng token B cho operation A | **FAIL**, cần pause/quarantine |
| Backend B GET N-102 | Denied | Guard PASS cho ca request này |
| Local cache/UI | Hiển thị thumbnail ATT-A trong session B | **P0 FAIL** |
| Screen reader | Có thể đọc tên ATT-A | **P0 information disclosure** |
| End-to-end account isolation | Có rò tại client | **FAIL / NO-GO** |

**Sửa client** là bắt buộc: cache/preview/accessibility semantics phải được **partition theo account**, invalidate khi logout, kiểm session generation/note ownership trước khi render, không render optimistic sensitive content trước auth. **Sửa worker**: mỗi outbox entry có owner/tenant; khi A logout, pause/quarantine hoặc cần A reauthentication, không sử dụng token của B. **Duy trì và mở rộng backend guard**: kiểm object ACL ở mọi endpoint và attachment URL, từ chối nếu owner khác.

**AT không làm disclosure “ít nghiêm trọng hơn”** — việc VoiceOver/TalkBack đọc tên tài liệu A là thêm kênh lộ nội dung. Test lại một **API integration test** cho B GET/PATCH N-102 và một **manual VoiceOver/TalkBack deep-link walkthrough** sau account switch; thêm UI automation cho cache clearing/race. Evidence dùng **ảnh/ID giả**, video đã che nội dung và redacted API logs.

### 29.4. Ba quyết định độc lập

~~~text
Ca A:
  6 PASS, 1 P0 FAIL, 1 P1 NOT_RUN
  Raw 75%, weighted 72%
  Release = NO-GO

Ca B:
  UTC 2026-12-15T17:30:00Z
  HCMC 2026-12-16 00:30
  LA   2026-12-15 09:30 (PST theo đề)
  1.234,50 -> 1234.50 USD expected
  Server 123450.00 -> 100x, difference 122215.50 USD
  L10n/data integrity FAIL; không được báo Synced khi chưa ACK

Ca C:
  Unauthorized server commits = 0 theo đề
  Worker dùng sai session = FAIL
  Local cache lộ A cho B = P0 FAIL
  End-to-end isolation = NO-GO
~~~

### 29.5. Thang đánh giá bài thực hành

| Tiêu chí | Tỷ trọng | Đạt khi |
|---|---:|---|
| Coverage và gate Ca A | 20% | 6/8, 18/25, 75%, 72%, NO-GO |
| Timezone và số học Ca B | 20% | Đúng 00:30, 09:30, 100×, 122215.50 |
| Security account isolation Ca C | 25% | Không nhầm API deny với end-to-end PASS |
| A11y/RTL/locale methods | 15% | Real AT + pseudo/real locale + API value |
| Evidence và CI strategy | 10% | Expected/Observed, priorities, release gates |
| Privacy và professional ethics | 10% | Fixtures giả, logs redacted, đúng phạm vi test |

Tổng **100%**. Bài **không đạt** nếu coi P0 FAIL được bù bằng coverage, coi ngày local khác nhau là thay UTC instant, hoặc chấp nhận client leak chỉ vì backend đã trả 403.

## 30. Anti-patterns cần tránh trong chiến lược kiểm thử

1. **Chỉ test accessibility ở sprint cuối**, không có acceptance criteria từ thiết kế.
2. **Coi screenshot đẹp là accessibility PASS**, chưa bật TalkBack/VoiceOver.
3. **Coi Android TalkBack PASS chứng minh iOS VoiceOver PASS**, bỏ khác biệt SDK/focus.
4. **Thêm contentDescription cho mọi view**, gây đọc trùng, không có grouping.
5. **Chỉ kiểm labels, không kiểm actions**, người dùng reader vẫn không bấm Save được.
6. **Chỉ test font mặc định**, nút biến mất khi Dynamic Type/Font Scale lớn.
7. **Bắt người dùng kéo-thả hoặc swipe mà không có alternative action** cho tác vụ thiết yếu.
8. **Thay trạng thái bằng màu/haptic/animation duy nhất**, không có text/semantics.
9. **Bật live-region cho progress từng byte**, reader liên tục bị ngắt.
10. **Coi một Accessibility Inspector/scanner không báo lỗi là đạt WCAG hoàn chỉnh**.
11. **Tự gắn một tỷ lệ contrast vào mọi trường hợp** mà không kiểm dynamic colors và state.
12. **Coi Android dp và iOS pt giống hệt nhau**, dùng một kích thước touch target máy móc.
13. **Chỉ kiểm VoiceOver trên Simulator**, không test focus/interaction trên thiết bị thật theo risk.
14. **Không test accessibility của permission, login, file picker và error flows**.
15. **Dùng placeholder thay label của form**, mất mô tả sau khi user nhập.
16. **Đánh dấu accessibility PASS khi không thể hoàn thành tác vụ**, chỉ có đủ tree nodes.
17. **Dịch nhãn nhìn thấy nhưng quên accessibilityLabel/contentDescription**, reader đọc ngôn ngữ cũ.
18. **Hardcode strings trong UI, notification hoặc PDF** dù app tuyên bố đa ngôn ngữ.
19. **Coi en-XA pseudo PASS là ngôn ngữ thật đã được linguistic review**.
20. **Không test RTL vì đang có tiếng Anh**, dù sản phẩm cam kết Arabic/RTL locale.
21. **Tự đảo mọi icon/text khi RTL**, làm đảo logo, số serial và URL sai.
22. **Nối danh từ với số lượng bằng điều kiện một/nhiều cho mọi ngôn ngữ**, sai plural grammar.
23. **Parse số từ chuỗi UI bằng replace dấu chấm/phẩy mù**, sai 100×.
24. **Lưu formatted date string làm dữ liệu backend** rồi parse lại bằng locale khác.
25. **Tự cộng offset cố định cho timezone có DST**, sai lịch hẹn.
26. **Coi ngôn ngữ, locale và timezone là cùng một setting**, phá app language overrides.
27. **Thay nội dung ghi chú người dùng khi đổi UI language**, làm mất dữ liệu Unicode.
28. **Sort numeric/date fields theo formatted string**, thứ tự sai.
29. **Bỏ thiếu glyph/font fallback trong PDF export**, báo cáo mất chữ.
30. **Coi một missing translation là lỗi cosmetic dù nhãn xác nhận bị cắt**, đánh sai severity.
31. **Chỉ test auth login, không test authorization từng object/tenant**, lộ N-102.
32. **Ẩn nút ở client rồi tin API đã an toàn**, không có BOLA/IDOR tests.
33. **Tin UUID khó đoán thay kiểm quyền object**, lộ khi ID bị chia sẻ.
34. **Server trả 403 nhưng body/side effect vẫn lộ dữ liệu**, vẫn báo PASS.
35. **Đổi account mà không xóa/phân vùng local cache/thumbnail**, lộ A cho B.
36. **Dùng token B để retry outbox của A**, tạo cross-account mutation.
37. **Tin deep link/push đến N-102 là quyền đọc N-102**, bỏ reauth/ACL.
38. **Đưa raw access token, customer image hoặc note body vào logs/analytics**.
39. **Lưu credentials server trong binary** rồi xem obfuscation là bảo mật đủ.
40. **Chỉ test debug config, không kiểm manifest/entitlement/ATS/TLS release build**.
41. **Tắt TLS validation cho proxy test rồi quên bật lại**, tạo build không an toàn.
42. **Coi Play Integrity/biometric unlock thay backend object authorization**.
43. **Chỉ chạy static security scan, không threat model/backend integration**.
44. **Coi mọi pentest tool PASS là “không còn lỗ hổng”**, không có scope/limitations.
45. **Chạy security tests lên tài khoản/địa chỉ thật không được phép**, vi phạm phạm vi kiểm thử.
46. **Chụp video evidence chứa PII rồi đưa lên CI public**, tạo sự cố mới.
47. **Tính độ phủ bằng số lần chạy lại cùng test** thay required obligations.
48. **Tự chuyển FAIL thành PASS sau một lần rerun**, che flakiness/race.
49. **Dùng coverage 95% để cho phép P0 rò dữ liệu**, bỏ release gate.
50. **Báo GO khi P0 NOT_RUN/BLOCKED vì thiếu thiết bị**, biến thiếu evidence thành thành công.

## 31. Checklist xây dựng phạm vi, thực thi và phát hành

### 31.1. Trước khi viết mã

- [ ] Liệt kê các tác vụ thiết yếu mà người dùng AT phải hoàn thành.
- [ ] Xác nhận Android/iOS/iPadOS, OS minimum và form factors được hỗ trợ.
- [ ] Liệt kê ngôn ngữ, region/locale, scripts RTL và timezones được hỗ trợ.
- [ ] Có quy tắc app language override và fallback.
- [ ] Chọn chuẩn accessibility tham chiếu và platform-specific obligations.
- [ ] Thiết kế semantic names, roles, state và focus cho controls.
- [ ] Định nghĩa date/time/decimal/currency typed contracts giữa client/server.
- [ ] Tách user content khỏi translated UI text.
- [ ] Threat model tài sản, ranh giới, actor và unauthorized access.
- [ ] Có account/tenant/object authorization acceptance criteria.
- [ ] Định nghĩa offline outbox ownership, ACK và reconciliation.
- [ ] Chọn P0/P1/P2 theo impact, không theo số lượt chạy.
- [ ] Gắn mỗi obligation với test owner, environment và evidence cần có.

### 31.2. Android accessibility và locale

- [ ] Compose semantics hoặc Android Views labels/roles/states rõ.
- [ ] TalkBack hoàn thành Save/Edit/Delete/Cancel và đường lỗi.
- [ ] Switch Access/keyboard có alternative cho gesture bắt buộc.
- [ ] Font scale lớn không che controls thiết yếu.
- [ ] Nút touch target và spacing được đo đúng Android guidance.
- [ ] Dialog/picker/permission focus đúng khi đóng/mở.
- [ ] Trạng thái SavedLocally và Synced được announce khác nhau.
- [ ] No-haptic/no-sound vẫn hiểu được outcome.
- [ ] Android en-XA pseudo expansion smoke.
- [ ] Android ar-XB/RTL theo phạm vi được hỗ trợ.
- [ ] Resource strings/plurals và placeholders được kiểm.
- [ ] Date/number/currency format sử dụng locale APIs.
- [ ] App language switch không xóa draft/outbox.
- [ ] Mixed Unicode/RTL filename an toàn và còn nguyên dữ liệu.
- [ ] Espresso/Compose tests hỗ trợ nhưng không thay manual TalkBack.
- [ ] Permission denied/revoked có fallback được AT đọc.
- [ ] Release build được kiểm thêm exported components và file sharing.

### 31.3. iOS/iPadOS accessibility và locale

- [ ] VoiceOver hoàn thành hành trình N-102 có tên/traits/focus đúng.
- [ ] Dynamic Type Accessibility Sizes được test trên phone nhỏ.
- [ ] iPad multiwindow/split-view được test khi hỗ trợ.
- [ ] Switch Control hoặc Voice Control có phương án thao tác thay thế.
- [ ] Reduce Motion/Increase Contrast có thông tin tương đương.
- [ ] Form errors thông báo bằng text và semantics, không chỉ màu.
- [ ] Modal/picker focus trở đúng, không focus trap.
- [ ] SwiftUI/UIKit native semantics không bị override trùng.
- [ ] Xcode pseudolanguages expansion/RTL được kiểm theo version.
- [ ] Localized String Catalog/strings resources không thiếu bắt buộc.
- [ ] Date/number/currency format theo Region/Time Zone đúng.
- [ ] Apple language override không làm mất draft.
- [ ] VoiceOver labels/hints/value được bản địa hóa cùng UI.
- [ ] XCTest accessibility audits được chạy ở versions hỗ trợ, có manual QA.
- [ ] Keychain/file protection/ATS và extensions được kiểm trong release build.
- [ ] User A logout/B login không lộ cached accessibility elements của A.

### 31.4. Security/privacy và offline

- [ ] Backend authenticate và authorize mọi note/file/object operation.
- [ ] USER-B GET/PATCH/DELETE N-102 đều denied với side effects sạch.
- [ ] File attachment/download/export URLs có object-level ACL.
- [ ] App cache/preview/database được phân account; logout clear/restrict.
- [ ] Background jobs có account owner và session generation.
- [ ] Reconnect outbox kiểm current ACL, không dùng token account khác.
- [ ] Token refresh/logout/reauth races được test.
- [ ] Deep links/universal links/Android intents là untrusted input.
- [ ] Notification cũ không mở private data trong account mới.
- [ ] File picker URI/URL scope, size/type/file names được kiểm.
- [ ] WebView/HTML rendering escape/sanitize và bridge hạn chế.
- [ ] App-private files/DB/key material có protection theo policy.
- [ ] Backups/share temp files và PDF exports có retention rõ.
- [ ] Không log raw tokens, PII, customer image hay private attachments.
- [ ] Security scanner và manual review mapped sang threat model/MASVS.
- [ ] Network trust, ATS, Android network security config kiểm release build.
- [ ] Không dùng attestation/biometrics thay object authorization.
- [ ] Mọi security testing nằm trong scope được phê duyệt với fixtures giả.

### 31.5. CI/CD, test evidence và release gates

- [ ] Ma trận ghi rõ obligations, devices, OS, build, locales, permissions.
- [ ] Có unit/resource/API tests trong PR và UI tests ở CI đúng tầng.
- [ ] Có TalkBack/VoiceOver manual evidence cho luồng trọng yếu.
- [ ] Có pseudo-locale và locale thật, timezone DST và decimal tests.
- [ ] Có P0 end-to-end account isolation tests trên hai nền tảng.
- [ ] Có offline/process death/retry/notification stale tests.
- [ ] Test outcomes chỉ dùng PASS/FAIL/BLOCKED/NOT_RUN/FLAKY/N/A đúng nghĩa.
- [ ] Không cho một rerun PASS tự che một lần FAIL race chưa giải thích.
- [ ] Mỗi evidence/issue có build hash, environment, reproduction và owner.
- [ ] Screenshots/traces được redact, access control và retention.
- [ ] Coverage tính theo required obligations, không theo số test runs.
- [ ] Weighted score không được bù P0 FAIL.
- [ ] **Chặn release** nếu người dùng AT không hoàn thành tác vụ thiết yếu đã cam kết.
- [ ] **Chặn release** nếu giá trị numeric/UTC/business state bị thay đổi do locale.
- [ ] **Chặn release** nếu backend cho phép truy cập/ghi trái tenant ACL.
- [ ] **Chặn release** nếu local cache hoặc AT đọc được dữ liệu A trong session B.
- [ ] **Chặn release** nếu background worker gửi mutation A bằng token B.
- [ ] **Chặn release** nếu raw secret/PII leak qua logs/build/evidence trái chính sách.
- [ ] **Chặn release** nếu P0 chưa chạy hoặc bị block theo support policy.
- [ ] **Chặn release** nếu không có đường restore/sync dữ liệu offline khi lỗi.
- [ ] Chỉ staged rollout khi các gate đủ evidence; tiếp tục monitor theo OS/locale.

## 32. Tài liệu chính thức và kết luận

Tài liệu bên dưới dùng để kiểm **nguyên tắc, platform APIs, test tooling và security controls** trước khi áp dụng vào dự án. Nội dung bài là hướng dẫn xây phạm vi và **không khẳng định test thực tế đã chạy hay có chứng nhận tuân thủ**. Tùy sản phẩm, luật khu vực, store policy, OS và các chuẩn có thể có yêu cầu mới hơn.

### 32.1. Accessibility / WCAG

- [W3C Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)
- [W3C Mobile Accessibility](https://www.w3.org/WAI/standards-guidelines/mobile/)
- [Android accessibility principles](https://developer.android.com/guide/topics/ui/accessibility/principles)
- [Android accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing)
- [Jetpack Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility)
- [Jetpack Compose semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics)
- [Android Accessibility Test Framework](https://github.com/google/Accessibility-Test-Framework-for-Android)
- [Apple Accessibility for developers](https://developer.apple.com/accessibility/)
- [Apple Accessibility — SwiftUI](https://developer.apple.com/documentation/swiftui/accessibility)
- [Apple UIAccessibility](https://developer.apple.com/documentation/uikit/uiaccessibility)
- [Apple XCTest accessibility audits](https://developer.apple.com/documentation/xctest/xcuiapplication/performaccessibilityaudit(for:issuehandler:))

### 32.2. Localization, Unicode và format

- [Android localize your app](https://developer.android.com/guide/topics/resources/localization)
- [Android support different languages and cultures](https://developer.android.com/guide/topics/resources/localization)
- [Android pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales)
- [Android per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages)
- [Apple localization](https://developer.apple.com/localization/)
- [Apple Localizing and varying text with a string catalog](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog)
- [Apple Foundation DateFormatter](https://developer.apple.com/documentation/foundation/dateformatter)
- [Apple Foundation NumberFormatter](https://developer.apple.com/documentation/foundation/numberformatter)
- [Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/)
- [Unicode CLDR project](https://cldr.unicode.org/)

### 32.3. Security, privacy và OS platform

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/)
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/)
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [Android app security best practices](https://developer.android.com/privacy-and-security/security-best-practices)
- [Android security documentation](https://source.android.com/docs/security)
- [Android Network Security Configuration](https://developer.android.com/privacy-and-security/security-config)
- [Android secure file sharing](https://developer.android.com/training/secure-file-sharing)
- [Apple Platform Security](https://support.apple.com/guide/security/welcome/web)
- [Apple App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity)
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain-services)
- [Apple Protecting the user's privacy](https://developer.apple.com/documentation/uikit/protecting-the-user-s-privacy)

### 32.4. Đối chiếu khi chuẩn, SDK và OS thay đổi

1. Xác định **các phiên bản Android/iOS và target SDK** của bản release, không dùng ví dụ API từ bài như bằng chứng đã test.
2. Kiểm WCAG/Android/Apple accessibility guidance phù hợp support policy và yêu cầu pháp lý áp dụng.
3. Kiểm TalkBack/VoiceOver, Compose/SwiftUI semantics, XCTest/ATF tooling theo versions đang dùng.
4. Cập nhật locale/timezone/CLDR data và supported language list; chạy lại pseudo + real locale tests.
5. Rà ngày tháng, DST, currency và Unicode theo business schema.
6. Cập nhật threat model khi thêm payment, media, deep links, background sync hoặc multi-tenant.
7. Cập nhật mapping MASVS/MASTG và API security controls theo phiên bản chính thức.
8. Chạy authorization tests trên backend và UI offline/account switch cùng một release candidate.
9. Lưu Expected/Observed/evidence và P0/P1 disposition, không tuyên bố PASS từ kế hoạch.
10. Kiểm báo cáo privacy/logs/backup cùng dữ liệu giao diện mới trước staged rollout.

**Kết luận:** Đưa **accessibility, localization và bảo mật vào phạm vi kiểm thử** nghĩa là đưa chúng vào **tiêu chí chấp nhận, thiết kế, automation, manual device tests, API verification, evidence và quyết định phát hành**, không phải ba checklist trang trí ở cuối dự án. Với Android, phải thử hành vi thật của **TalkBack/Compose/Views, pseudo locales, quyền và lưu trữ**; với iOS phải thử **VoiceOver/SwiftUI/UIKit, Dynamic Type, localized resources và sandbox/keychain**; với cả hai, cần xác nhận **dữ liệu, account, network và offline work** không rò hoặc sai nghĩa. Ma trận tốt không nhất thiết có mọi tổ hợp, nhưng phải **bao phủ những nghĩa vụ trọng yếu bằng bằng chứng đúng môi trường**, giải thích rõ phần chưa test và **không để một P0 lọt release chỉ vì tỷ lệ PASS trông cao**. Đó là nền tảng để phát hành ứng dụng di động có thể dùng được, chính xác và đáng tin.
