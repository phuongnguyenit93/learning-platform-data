# Yêu cầu MFA cho tài khoản đặc quyền và thao tác nhạy cảm

## 1. Vì sao cần một chính sách khác với đăng nhập thông thường?

Một tài khoản chỉ xem thông báo cá nhân và một tài khoản có thể cấp quyền quản trị cho hàng nghìn người không gây ra cùng mức thiệt hại nếu bị chiếm. Tương tự, việc người dùng đăng nhập để xem số dư không có cùng rủi ro với hành động **đổi người thụ hưởng, thay địa chỉ khôi phục hoặc vô hiệu hóa MFA**. Cả hai có thể diễn ra trong **cùng một phiên**, nhưng không nên được bảo vệ chỉ bằng quyết định xác thực lúc đầu phiên.

Ví dụ: quản trị viên đăng nhập buổi sáng bằng mật khẩu và mã OTP. Buổi chiều, phiên còn hiệu lực nhưng cookie bị đánh cắp. Nếu hệ thống cho phép người giữ cookie cấp thêm tài khoản quản trị mà không kiểm tra lại **danh tính, mức bảo đảm và quyền thực hiện giao dịch**, MFA lúc đăng nhập đã không ngăn được hậu quả.

Chính sách phù hợp phải trả lời bốn câu hỏi:

1. **Ai?** Danh tính, vai trò và quyền hiện có; đó có phải tài khoản đặc quyền không?
2. **Đang làm gì?** Đăng nhập, đọc dữ liệu, thay quyền, xuất dữ liệu hay thay cơ chế bảo mật?
3. **Mức bảo đảm nào?** Người thực hiện cần chứng minh kiểm soát authenticator ở mức nào và thời điểm nào?
4. **Còn điều kiện nào khác?** Phê duyệt bởi người thứ hai, thiết bị tin cậy, giới hạn giao dịch, kiểm tra ủy quyền và ghi audit?

**Mục tiêu học tập:** Nhận diện tài khoản đặc quyền, xây dựng ma trận yêu cầu MFA theo quyền/hành động, hiểu khác nhau giữa MFA khi đăng nhập, *reauthentication*, *step-up authentication* và xác nhận giao dịch, bảo vệ vòng đời tài khoản đặc quyền cùng các đường dự phòng. Đây là **bảo mật xác thực nói chung**, không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm.

## 2. Phân biệt danh tính, xác thực, đặc quyền và phê duyệt

| Khái niệm | Câu hỏi trả lời | Ví dụ | Không nên nhầm với |
|---|---|---|---|
| **Authentication** | Ai đang kiểm soát authenticator gắn với tài khoản? | WebAuthn, mật khẩu + OTP | Quyền được phép làm việc gì |
| **MFA** | Có bằng chứng từ ít nhất hai loại yếu tố khác nhau theo cơ chế hợp lệ không? | Khóa mật mã có PIN kích hoạt, hoặc mật khẩu + token sở hữu | Hai mật khẩu/hai bước giao diện |
| **Authentication Assurance Level (AAL)** | Phiên xác thực đạt mức tin cậy nào theo yêu cầu chuẩn? | AAL2, AAL3 | Nhãn 'đã bật MFA' của tài khoản |
| **Authorization** | Tài khoản này có quyền thực hiện hành động cụ thể không? | Chỉ admin được gán quyền | MFA thành công tự sinh quyền |
| **Reauthentication** | Người dùng có tiếp tục kiểm soát tài khoản trong phiên hiện tại? | Xác thực lại khi phiên cũ hoặc trước hành động nhạy cảm | Luôn là nâng lên AAL3 |
| **Step-up** | Cần xác thực ở mức mạnh hơn phiên hiện tại không? | Từ phiên đủ AAL1 lên yêu cầu AAL2 cho xuất dữ liệu | Nhập thêm một OTP là tự đạt mức cao hơn |
| **Transaction authorization** | Người có quyền có thực sự phê duyệt **đúng nội dung giao dịch**? | Xác nhận người nhận, số tiền, phạm vi quyền | Chỉ chứng minh đã đăng nhập |

**MFA là điều kiện về người thực hiện, không thay cho kiểm tra quyền hoặc nội dung giao dịch.** Cần giữ các ranh giới này xuyên suốt từ giao diện tới máy chủ thực thi.

```mermaid
flowchart TD
  A[Người dùng yêu cầu một hành động] --> B{Có quyền thực hiện?}
  B -->|Không| C[Từ chối, không chỉ yêu cầu MFA]
  B -->|Có| D{Phiên còn đủ AAL và đủ mới?}
  D -->|Không| E[Reauthentication / step-up phù hợp]
  D -->|Có| F{Hành động cần phê duyệt nội dung?}
  E --> F
  F -->|Có| G[Ràng buộc xác nhận với đúng giao dịch]
  F -->|Không| H[Thực thi, ghi audit]
  G --> I{Thông tin/duyệt có hợp lệ và chưa hết hạn?}
  I -->|Không| C
  I -->|Có| H
```

## 3. Xác định tài khoản và quyền nào là đặc quyền

Tài khoản đặc quyền là tài khoản có **khả năng gây ảnh hưởng vượt phạm vi công việc thông thường**, không chỉ tài khoản mang tên `admin` hoặc `root`. Cần phân loại theo **quyền thực sự** và phạm vi ảnh hưởng:

| Nhóm đặc quyền | Ví dụ quyền | Hậu quả nếu bị chiếm |
|---|---|---|
| **Quản trị danh tính/IdP** | Reset MFA, gắn authenticator, tạo tài khoản, cấp role | Mở đường chiếm nhiều tài khoản khác |
| **Quản trị hạ tầng/cloud** | Tạo khóa truy cập, sửa mạng, xóa dữ liệu hoặc backup | Gián đoạn diện rộng, mất bí mật, phá khả năng phục hồi |
| **Quản trị dữ liệu** | Xem/xuất dữ liệu hàng loạt, sửa chính sách dữ liệu | Rò rỉ hoặc thay đổi thông tin nhạy cảm |
| **Quản trị ứng dụng/tài chính** | Chỉnh người thụ hưởng, duyệt thanh toán lớn, thay quy tắc nghiệp vụ | Thất thoát tài chính, gian lận |
| **Nhân viên hỗ trợ có quyền nhạy cảm** | Đổi liên hệ recovery, mạo danh người dùng để hỗ trợ, tắt kiểm soát | Chiếm tài khoản qua helpdesk |
| **Tài khoản dịch vụ hoặc tự động hóa** | Token/API có quyền lớn, chạy tác vụ định kỳ | Chiếm quyền không cần đăng nhập tương tác |

Tài khoản **dịch vụ** không phải người cầm điện thoại để nhấn MFA. Với workload identity phải dùng **xác thực máy với khóa/chứng chỉ hoặc cơ chế được thiết kế cho workload**, cấp quyền tối thiểu, giới hạn vòng đời và bảo vệ người **cấp/đổi credential** bằng MFA. Không gán tùy tiện một yêu cầu OTP tương tác cho máy tự động rồi coi như đã bảo vệ an toàn.

### 3.1. Phân loại theo hậu quả, không theo chức danh

Một nhân viên hỗ trợ cấp thấp nhưng có quyền **gỡ MFA cho giám đốc** có thể là mắt xích rủi ro cao. Người có quyền *đọc riêng một dữ liệu được phép* không nhất thiết có cùng yêu cầu với người có quyền *xuất mọi dữ liệu*. Cần đánh giá cả **quy mô tác động và đường leo thang đặc quyền**.

Nguyên tắc vận hành: tài khoản công việc thường ngày và tài khoản đặc quyền **nên được tách** khi phù hợp; quyền quản trị được cấp **khi cần, trong thời gian ngắn, cho đúng nhiệm vụ**. MFA mạnh không thay thế **least privilege** hoặc **segregation of duties**.

## 4. Mô hình đe dọa đối với quản trị và giao dịch nhạy cảm

| Đường tấn công | Tác động đặc trưng | Kiểm soát cần phối hợp |
|---|---|---|
| Phishing mật khẩu và OTP | Kẻ tấn công đăng nhập tài khoản admin | Phishing-resistant MFA, cảnh báo, hạn chế phiên |
| MFA fatigue/push bombing | Người dùng chấp thuận yêu cầu do kẻ xấu khởi tạo | Chống spam, number matching, ưu tiên khóa mật mã chống phishing |
| Trộm cookie phiên | Kẻ xấu thao tác sau khi người dùng đã xác thực | Bảo vệ session, reauth cho hành động nhạy cảm, thu hồi phiên |
| Chiếm máy trạm admin | Mã độc thao tác khi admin có phiên hợp lệ | Thiết bị quản trị được bảo vệ, EDR, quyền tối thiểu, phê duyệt quan trọng |
| Reset MFA qua helpdesk | Kẻ tấn công đăng ký authenticator mới | Recovery mạnh, phân quyền hỗ trợ, thông báo độc lập, audit |
| Đổi người nhận/số tiền sau khi duyệt | Xác thực đúng người nhưng sai giao dịch | Ràng buộc xác nhận với thông số giao dịch bất biến và kiểm tra phía máy chủ |
| Chiếm IdP hoặc tài khoản có quyền cấp quyền | Cấp quyền sang nhiều tài khoản | MFA mạnh cho IdP admin, phân tách quyền, JIT và giám sát |
| Lạm dụng API/luồng cũ | Bỏ qua prompt trên giao diện nhưng vẫn gọi được chức năng | Kiểm soát quyền và điều kiện MFA ở máy chủ, kể cả API |

**Tín hiệu rủi ro** như IP, vị trí, thiết bị hoặc giờ đăng nhập chỉ giúp quyết định có cần kiểm tra thêm; chúng **không phải yếu tố xác thực**. Người đang ở mạng văn phòng vẫn có thể là kẻ xâm nhập hoặc sử dụng cookie bị đánh cắp.

## 5. Chọn mức bảo đảm phù hợp với quyền đặc biệt

Theo **NIST SP 800-63-4 (2025)**, tổ chức đánh giá tác động khi một người không có quyền giả mạo từng **nhóm người dùng**, rồi chọn AAL **ban đầu**: tác động *thấp → AAL1; trung bình → AAL2; cao → AAL3*. Sau đó thực hiện đánh giá rủi ro chi tiết, ghi nhận quyết định, ngoại lệ và các biện pháp bổ trợ. Đây là khung tham chiếu, **không phải quy định rằng mọi tài khoản mang chữ admin ở mọi tổ chức mặc nhiên phải đạt AAL3**.

| Mức | Điều kiện quan trọng khi xây chính sách | Ý nghĩa cho tài khoản đặc quyền |
|---|---|---|
| **AAL1** | Có thể dùng một yếu tố phù hợp | Thường không phải lựa chọn nên dừng ở đây cho quyền nhạy cảm |
| **AAL2** | Hai loại yếu tố hoặc multi-factor authenticator hợp lệ; cơ chế mật mã và chống phát lại | Verifier **phải cung cấp** ít nhất một lựa chọn chống phishing theo NIST 2025 |
| **AAL3** | Giao thức khóa công khai chống phishing, private key **không xuất được**, bảo vệ phần cứng và các yêu cầu khác | Khi rủi ro được đánh giá cao và áp dụng AAL3, phải kiểm chứng **đầy đủ** việc đáp ứng chuẩn |

**Chi tiết rất quan trọng:** NIST SP 800-63B-4 yêu cầu **cung cấp** lựa chọn chống phishing ở AAL2; riêng **nhân viên, nhà thầu và đối tác truy cập hệ thống liên bang Hoa Kỳ** thuộc các yêu cầu bắt buộc sử dụng chống phishing. Tổ chức khác có thể đặt chính sách nghiêm hơn cho admin. Ở AAL3, xác thực **phải** có chống phishing; chỉ thêm TOTP hoặc SMS vào mật khẩu không tạo AAL3.

Một **passkey đồng bộ** có thể chống phishing và phù hợp AAL2 trong điều kiện đáp ứng các yêu cầu liên quan, nhưng khóa riêng có thể đồng bộ/xuất nên **không phù hợp AAL3 theo NIST 2025**. Khóa vật lý có chữ FIDO2 cũng **không tự được chứng nhận AAL3**: cần kiểm tra non-exportable key, bảo vệ phần cứng, phương thức kích hoạt/yếu tố thứ hai, authentication intent và yêu cầu chuẩn khác.

### 5.1. Phương thức MFA nào nên ưu tiên cho đặc quyền?

| Phương thức | Đặc tính chống phishing | Hướng sử dụng |
|---|---|---|
| **WebAuthn/FIDO2 với user verification phù hợp** | Có khi giao thức và RP ID/origin được triển khai đúng | Ưu tiên cho quyền nhạy cảm; xác minh AAL thực tế |
| Khóa mật mã phần cứng có key không xuất được, đủ điều kiện | Có nếu giao thức và cấu hình đáp ứng | Cân nhắc cho yêu cầu mức rất cao sau khi thẩm định |
| Password + TOTP (app/token) | **Không** chống relay mã thời gian thực | Tốt hơn mật khẩu đơn lẻ trong nhiều trường hợp, nhưng không thay yêu cầu chống phishing |
| Password + SMS/voice | **Không** chống phishing; PSTN restricted theo NIST | Tránh làm đường dự phòng cho quyền cao chỉ vì dễ sử dụng |
| Push Approve hoặc number matching | Không mặc nhiên chống phishing | Number matching giảm phê duyệt mù nhưng vẫn có thể bị xã hội hóa/relay |

Không chỉ đánh giá màn hình đăng nhập; phải đánh giá **đăng ký khóa, mất thiết bị, thay factor, tài khoản hỗ trợ, quyền thu hồi và cách chấm dứt phiên**. Một phương án rất mạnh ở login vẫn có thể bị vô hiệu hóa bởi email reset quá dễ.

## 6. Đặt MFA ở ba điểm khác nhau trong vòng đời hành động

### 6.1. MFA lúc đăng nhập: tạo mức bảo đảm ban đầu

Khi đăng nhập tài khoản có quyền cao, yêu cầu MFA **trước khi cấp phiên đặc quyền**. Một phiên người dùng thông thường không nên tự trở thành phiên quản trị chỉ vì ứng dụng hiện thêm menu admin.

### 6.2. Reauthentication/step-up: xác minh lại trước khi tăng rủi ro

Ví dụ người dùng đang xem dashboard với phiên hợp lệ. Khi yêu cầu **xuất toàn bộ dữ liệu khách hàng**, hệ thống phải kiểm tra mức AAL hiện tại, thời điểm xác thực mạnh gần nhất và dấu hiệu rủi ro. Nếu chưa đủ, yêu cầu **reauthentication/step-up** bằng phương thức đáp ứng ngưỡng của giao dịch. Bước kiểm tra bổ sung chỉ có ý nghĩa nếu **máy chủ xác nhận kết quả và liên hệ với đúng phiên/người dùng**.

Reauth không đồng nghĩa *luôn tăng AAL*: người dùng có thể phải xác thực lại ở **cùng mức** chỉ vì phiên đã quá cũ. Step-up cũng không tự tạo AAL3 bằng cách yêu cầu thêm một mã OTP; chất lượng authenticator và giao thức phải đáp ứng mức đích.

### 6.3. Transaction authorization: xác nhận nội dung sẽ thay đổi

Một giao dịch có thể cần cả **MFA/reauth** và **phê duyệt nội dung cụ thể**. Ví dụ:

- Đổi người nhận thanh toán: xác nhận tên người nhận, định danh đích, số tiền và phạm vi áp dụng.
- Cấp vai trò quản trị: xác nhận **người được cấp**, vai trò, hệ thống, thời hạn và lý do.
- Tắt chính sách bảo mật: xác nhận **chính sách nào**, môi trường nào, hiệu lực và hậu quả.

Máy chủ phải đảm bảo người thực hiện **phê duyệt đúng phiên bản giao dịch** rồi mới thực thi. Nếu một trường nhạy cảm thay đổi sau khi xác nhận, phải yêu cầu kiểm tra/phê duyệt lại. **OTP nhập sau khi xem giao dịch chưa tự bảo đảm transaction binding** nếu máy chủ không liên hệ mã xác nhận với nội dung và nonce cụ thể.

```mermaid
sequenceDiagram
  participant U as Người có quyền
  participant S as Dịch vụ
  participant V as Verifier/IdP
  participant P as Người phê duyệt độc lập (nếu cần)
  U->>S: Yêu cầu thao tác nhạy cảm
  S->>S: Kiểm tra role, phạm vi, AAL, tuổi phiên
  S->>V: Yêu cầu step-up nếu cần
  V-->>S: Kết quả xác thực được kiểm chứng
  S-->>U: Hiện đúng nội dung giao dịch để xác nhận
  U->>S: Xác nhận giao dịch cụ thể
  S->>P: Xin duyệt độc lập nếu chính sách yêu cầu
  P-->>S: Quyết định phê duyệt/từ chối
  S->>S: Kiểm tra lại quyền, nội dung, thời hạn và nonce
  S-->>U: Thực thi hoặc từ chối, lưu audit
```

**Phê duyệt hai người** (*four-eyes principle*) và **MFA** giải quyết hai vấn đề khác nhau: một cái hạn chế lạm dụng hoặc sai sót của cá nhân, một cái tăng niềm tin về người đang sử dụng tài khoản. Với hành động có tác động lớn, thường cần **cả hai** chứ không thay thế cho nhau.

## 7. Ma trận chính sách theo vai trò và thao tác

Một tổ chức nên lập bảng trước khi triển khai, thay vì áp câu *mọi người phải nhập OTP mỗi lần click*. Bảng dưới là **minh họa chính sách**, không phải AAL được NIST mặc định ấn định cho từng nghiệp vụ:

| Nhóm / thao tác | Mức rủi ro ví dụ | MFA/reauth đề xuất | Kiểm soát đi kèm |
|---|---|---|---|
| Người dùng xem thông tin công khai | Thấp | Có thể không cần đăng nhập, theo mục tiêu dịch vụ | Giới hạn dữ liệu công khai |
| Người dùng xem dữ liệu cá nhân | Trung bình tùy dữ liệu | Phiên xác thực ở mức phù hợp, thường cân nhắc AAL2 | Kiểm soát phiên và phân quyền |
| Người dùng **đổi mật khẩu/email khôi phục** | Cao hơn thao tác xem | Reauth gần thời điểm thay; MFA đủ mức | Thông báo độc lập, trì hoãn/kiểm soát khi rủi ro cao |
| Người dùng **thêm/xóa authenticator** | Cao vì có thể chiếm tài khoản về sau | Xác minh lại theo yêu cầu binding/recovery | Lưu lịch sử authenticator, thu hồi, thông báo |
| Nhân viên **xuất dữ liệu hàng loạt** | Trung bình đến cao | MFA/step-up theo đánh giá rủi ro và độ mới phiên | Giới hạn số lượng, DLP, ghi audit |
| Nhân viên hỗ trợ **reset MFA cho người khác** | Cao | MFA chống phishing cho tài khoản hỗ trợ; xác minh đối tượng được reset | Phân quyền riêng, dual control cho trường hợp đặc biệt |
| Admin **cấp/thu hồi quyền đặc biệt** | Cao | Phương thức bảo đảm cao được phê duyệt; xác thực lại khi cần | JIT/PAM, phê duyệt độc lập, audit |
| Admin **tắt logging/MFA hoặc xóa backup** | Rất cao | Step-up đủ mức, kiểm tra quyền mới nhất | Cần phê duyệt và cơ chế chống tự phê duyệt |
| Tài khoản dịch vụ thay khóa/API credential | Cao tùy quyền token | MFA cho người quản lý thay đổi; xác thực workload riêng | Rotation, scope, approval, audit |

Mức *cao* ở đây là **đánh giá định tính của từng thao tác**, không tự suy rằng mọi giao dịch ở dòng đó **bắt buộc AAL3**. NIST lựa chọn AAL ban đầu theo tác động trên **nhóm người dùng**, còn chính sách giao dịch có thể yêu cầu step-up/transaction authorization bổ sung. Mọi ngưỡng phải được tài liệu hóa và nhất quán theo hệ thống.

### 7.1. Chính sách mẫu bằng ngôn ngữ nghiệp vụ

```text
KHI người dùng yêu cầu cấp quyền quản trị:
  - TỪ CHỐI nếu không có role cho phép cấp quyền trong phạm vi tương ứng;
  - YÊU CẦU phiên xác thực đạt mức bảo đảm đã phê duyệt,
    còn đủ mới cho loại hành động này;
  - NẾU thiếu: yêu cầu xác thực lại/step-up bằng phương thức đủ mức;
  - HIỂN THỊ tên đối tượng, role, hệ thống, thời hạn và lý do;
  - YÊU CẦU người phê duyệt độc lập nếu tác động vượt ngưỡng;
  - KIỂM TRA LẠI quyền, nội dung, hiệu lực duyệt và trạng thái phiên;
  - THỰC THI một lần và ghi sự kiện không chứa secret.

Đây là mô tả chính sách, không phải mã thực thi.
```

Điểm quan trọng: toàn bộ các điều kiện phải được **enforce ở phía dịch vụ**, kể cả request qua API, ứng dụng di động hay đường truy cập cũ. Che nút bấm trên giao diện không phải kiểm soát ủy quyền.

## 8. Tuổi phiên, xác thực lại và rủi ro cookie bị chiếm

Một phiên có thể vẫn tồn tại sau khi thiết bị không còn thuộc quyền kiểm soát người dùng. MFA lúc đăng nhập chỉ giảm rủi ro lúc **tạo phiên**, không loại bỏ **session hijacking** hay hành động giả mạo khi phiên đã bị đánh cắp.

Theo **NIST SP 800-63B-4 (2025)**:

| Mức | Quy định/khuyến nghị liên quan thời hạn phiên |
|---|---|
| **AAL2** | Phải có overall timeout và tái xác thực; **khuyến nghị** overall không quá 24 giờ, inactivity không quá 1 giờ; có quy tắc riêng khi chỉ hết inactivity timeout |
| **AAL3** | Overall timeout **bắt buộc không quá 12 giờ**; inactivity **khuyến nghị** không quá 15 phút; tái xác thực phải đáp ứng yêu cầu AAL3 |

Không dùng các con số cũ của **NIST SP 800-63B bản 2017** để trình bày thành quy tắc mới. Những mốc trên cũng **không có nghĩa** một thao tác đặc quyền phải chờ hết phiên mới step-up: chính sách có thể yêu cầu xác thực mới **ngay trước giao dịch**.

Khi dùng SSO/federation, dịch vụ tiếp nhận không nên tin vào một nhãn *MFA enabled* trong hồ sơ người dùng. Nó cần kiểm chứng **bằng chứng phiên vừa thực hiện**, như mức AAL/authentication context tương ứng, thời điểm xác thực, issuer, audience và tính toàn vẹn của assertion/token theo giao thức áp dụng. **`amr`/`acr` hoặc trường tương tự không đáng tin nếu chỉ do phía client tự gửi hoặc bị dịch vụ hiểu sai.**

Sau khi một người bị hạ quyền, khóa tài khoản hoặc báo mất thiết bị, cần xem **các phiên/token đã cấp còn giá trị bao lâu**, khả năng thu hồi, cache phân quyền và việc kiểm tra quyền tại thời điểm hành động. Một phiên còn hợp lệ không cho phép giữ nguyên quyền đã bị thu hồi.

## 9. Thực thi nguyên tắc đặc quyền tối thiểu và phê duyệt độc lập

Các biện pháp sau **bổ sung** cho MFA, không thay thế MFA:

1. **Tách tài khoản thường và tài khoản đặc quyền** khi phù hợp, tránh giữ phiên admin mở cả ngày để đọc email/lướt web.
2. **Least privilege:** role chỉ có quyền cần thiết, giới hạn tài nguyên và môi trường; tránh cấp quyền admin toàn tổ chức vì thuận tiện.
3. **Just-in-time (JIT) / privileged access management (PAM):** cấp quyền khi có yêu cầu hợp lệ, hết hạn sau thời gian ngắn và thu hồi khi kết thúc.
4. **Segregation of duties:** người yêu cầu không tự duyệt thao tác rủi ro cao; kiểm tra xung đột lợi ích và quyền gián tiếp.
5. **Thiết bị quản trị được bảo vệ:** kiểm soát endpoint, cập nhật, phân tách môi trường và giám sát; khóa FIDO không chặn được mã độc điều khiển giao diện khi admin đã đăng nhập.
6. **Audit có giá trị:** lưu ai, hành động nào, phạm vi, thời điểm, quyết định policy/reauth và người phê duyệt; không ghi mật khẩu, OTP, session token hoặc bí mật.

**Không đánh đồng quyền được cấp với quyền đã sử dụng đúng.** Một admin có thể vượt MFA nhưng vẫn làm sai thao tác, bị lừa sửa thông số hoặc lạm dụng quyền. Phân tách phê duyệt và ràng buộc giao dịch giúp giảm các hậu quả đó.

## 10. Bảo vệ việc thêm, thay và khôi phục MFA của tài khoản đặc quyền

Một đường reset yếu có thể làm vô hiệu hóa mọi đầu tư cho khóa bảo mật. Các sự kiện dưới đây cần được coi là **sự kiện rủi ro cao**:

- Thêm authenticator, đổi số điện thoại/email recovery, cấp lại khóa.
- Tắt một hoặc nhiều yếu tố, xóa phương thức dự phòng, thay policy MFA.
- Gỡ thiết bị đã đăng ký hoặc chuyển quyền quản lý authenticator.
- Khôi phục tài khoản khi mất toàn bộ yếu tố.

Theo **NIST SP 800-63B-4**, việc gắn authenticator mới sau khi đăng ký ban đầu phải kiểm tra người dùng ở **mức tối đa hiện có trên tài khoản hoặc mức tối đa mà authenticator mới sẽ dùng — lấy mức thấp hơn**; sau khi gắn phải **thông báo bằng cơ chế độc lập với giao dịch gắn**. Quy trình khôi phục khi mất tất cả authenticator là **account recovery riêng**, có yêu cầu theo IAL/AAL; không được coi một email OTP đơn lẻ là phiên AAL cao.

### 10.1. Thực hành cần có

| Sự kiện | Kiểm soát tối thiểu nên thiết kế |
|---|---|
| Admin thêm khóa mới | Reauth theo chính sách, kiểm tra binding, thông báo độc lập, audit |
| Admin mất khóa chính | Dùng backup **đã đăng ký đủ mức** hoặc recovery chính thức; thu hồi khóa mất |
| Helpdesk nhận yêu cầu bỏ MFA | Xác minh qua quy trình an toàn, giới hạn quyền helpdesk, không tin caller ID/email đơn lẻ |
| Đổi email/số recovery | Xác thực lại, xác minh địa chỉ mới, cảnh báo tới kênh đã đăng ký khác |
| Có dấu hiệu đăng ký authenticator lạ | Đình chỉ/điều tra, đánh giá phiên và quyền, hủy authenticator không hợp lệ |

Phương thức dự phòng **không được biến thành đường cố ý đi vòng chính sách**: khi chính sách yêu cầu chống phishing cho quyền admin, nút *không có khóa, dùng SMS để vào cùng quyền* cần được xem là rủi ro downgrade, không phải cải thiện trải nghiệm đơn thuần. Nếu không có authenticator đủ yêu cầu, có thể cần **giới hạn truy cập và quy trình khôi phục/điều tra** trước khi khôi phục quyền đặc biệt.

## 11. Tài khoản khẩn cấp (break-glass) và khả năng tiếp cận

Tổ chức có thể cần quyền khẩn cấp để khôi phục IdP hoặc hạ tầng khi hệ thống xác thực chính gián đoạn. Nhưng **break-glass không phải tài khoản thường trực bỏ MFA để dễ dùng**.

Một quy trình thích hợp cần xác định:

- **Điều kiện kích hoạt:** sự cố nào thật sự cần truy cập khẩn cấp và ai có quyền ra quyết định.
- **Bảo vệ credential:** phương thức xác thực độc lập với thành phần đang lỗi khi khả thi, credential được giữ bảo mật và chia quyền truy xuất.
- **Quyền và thời hạn:** chỉ phạm vi phục hồi cần thiết, có cơ chế thu hồi/quay lại trạng thái bình thường.
- **Giám sát:** cảnh báo ngay khi tài khoản được sử dụng, ghi audit chống sửa, kiểm tra sau sự cố.
- **Diễn tập:** kiểm thử định kỳ để tài khoản khẩn cấp thực sự dùng được, không âm thầm thành cửa hậu.

Người không dùng được sinh trắc, không có smartphone hoặc không thể thao tác khóa USB cần **lựa chọn đủ mức và tiếp cận được**; không ép họ vào đường reset yếu. Có thể cân nhắc khóa bảo mật có PIN/kiểu kết nối khác, thiết bị được cấp phát hoặc phương thức tương đương đã kiểm thử. Khả năng tiếp cận và bảo đảm là **hai yêu cầu phải giải cùng lúc**.

## 12. Ba kịch bản chính sách có lời giải

### Kịch bản A — Nhân viên hỗ trợ được yêu cầu tắt MFA cho lãnh đạo

Người gọi tự xưng lãnh đạo nói bị mất điện thoại, yêu cầu nhân viên hỗ trợ gỡ MFA ngay vì đang họp. Helpdesk có quyền thay authenticator trên hệ thống.

**Phân tích:** người gọi có thể là kẻ mạo danh; helpdesk là tài khoản đặc quyền thực tế. Chính sách phải yêu cầu nhân viên hỗ trợ tự xác thực mạnh, người yêu cầu được xác minh qua recovery chính thức, thao tác được ghi audit và có phê duyệt bổ sung nếu tác động cao. **Không lấy sự khẩn cấp hoặc số điện thoại hiển thị làm bằng chứng danh tính.**

### Kịch bản B — Admin đang đăng nhập bị chiếm cookie

Một phiên quản trị được tạo đúng cách bằng FIDO2. Sau đó mã độc lấy được session cookie và yêu cầu thêm tài khoản admin mới.

**Phân tích:** MFA đã bảo vệ lúc login nhưng session hijack vẫn xảy ra. Cần kiểm tra quyền, step-up/reauth đủ mới cho hành động nhạy cảm, xác nhận đối tượng/role, phê duyệt độc lập và phát hiện hành vi bất thường. Nếu hệ thống chỉ hỏi *cookie hợp lệ không?* thì kiểm soát chưa đủ.

### Kịch bản C — Đổi tài khoản nhận thanh toán sau khi phê duyệt

Nhân viên đã vượt MFA để duyệt trả tiền cho bên A, nhưng dữ liệu yêu cầu bị thay thành bên B trước khi ghi nhận giao dịch.

**Phân tích:** xác thực người duyệt không tự xác nhận tính toàn vẹn của nội dung. Phải ràng buộc sự phê duyệt với **người nhận, số tiền và định danh giao dịch cụ thể**, kiểm tra lại ngay khi thực thi, ngăn thay đổi sau phê duyệt, ghi nhận lịch sử. Với ngưỡng tác động cao, kết hợp phê duyệt người thứ hai.

## 13. Kiểm thử chính sách trước khi triển khai

Các câu hỏi cần được thử bằng tài khoản và dữ liệu **lab giả**, không thử thay quyền thật trong production:

| Kiểm thử | Kết quả cần đạt |
|---|---|
| Người không có role gọi trực tiếp API cấp admin | **Từ chối**, dù đã vượt MFA |
| Người có role nhưng chỉ có phiên AAL thấp | Yêu cầu step-up đúng mức, không thực thi sớm |
| MFA thành công nhưng phiên đã quá cũ cho giao dịch | Reauthentication theo chính sách; không tin cờ client |
| Mã/challenge phê duyệt bị dùng lại | Từ chối replay, không tạo tác vụ trùng |
| Thay người nhận hoặc role sau khi đã duyệt | Phê duyệt cũ không còn hiệu lực, buộc xác nhận lại |
| Người yêu cầu tự duyệt giao dịch cần hai người | Từ chối self-approval |
| Tài khoản bị thu hồi quyền khi còn phiên | Hành động đặc quyền mới bị từ chối ngay khi policy có hiệu lực |
| Đổi MFA qua đường API hoặc luồng cũ | Kiểm tra giống giao diện chính, không có bypass |
| Mất mọi authenticator | Recovery có xác minh; không cấp lại quyền cao chỉ vì email yêu cầu |
| IdP gián đoạn | Kích hoạt runbook chính thức, không tự tắt MFA trên diện rộng |

### 13.1. Chỉ số vận hành cần theo dõi

- Tỷ lệ admin đăng nhập bằng phương thức **chống phishing** và tỷ lệ còn dùng fallback yếu.
- Số lần yêu cầu cấp quyền, step-up thành công/thất bại, thất bại do phiên hết hạn.
- Thời gian tồn tại quyền JIT, số ngoại lệ đặc quyền và tài khoản đặc quyền không hoạt động.
- Tần suất thay authenticator/khôi phục, số sự kiện đáng ngờ và thời gian thu hồi phiên.
- Số giao dịch bị từ chối vì thiếu quyền, thiếu xác thực lại hoặc không đủ phê duyệt.

Chỉ ghi dữ liệu cần cho **phát hiện và kiểm toán**, có phân quyền, thời hạn lưu và thông tin cho người dùng theo chính sách. Không log password, OTP, token phiên hoặc secret khôi phục.

## 14. Các lỗi chính sách thường gặp

| Cách làm sai | Tác hại | Cách sửa |
|---|---|---|
| 'Mọi tài khoản admin cứ có SMS là an toàn' | Dễ phishing/SIM swap; không đáp ứng chính sách chống phishing | Đánh giá rủi ro, ưu tiên WebAuthn/FIDO2 đủ yêu cầu |
| 'Đăng nhập MFA một lần là đủ cho mọi giao dịch cả ngày' | Phiên bị chiếm hoặc quá cũ vẫn có quyền cao | Reauth/step-up theo tuổi phiên và hành động |
| 'Bật MFA là có quyền thực hiện giao dịch' | Người không có quyền được cấp đặc quyền sai | Phân biệt authentication và authorization, deny by default |
| 'Phê duyệt giao dịch bằng OTP không cần kiểm tra nội dung' | Đối tượng/số tiền có thể bị thay | Xác nhận và ràng buộc thông số giao dịch cụ thể |
| 'Cứ đủ hai OTP thì đạt AAL3' | Thiếu khóa không xuất được, chống phishing và các điều kiện AAL3 | Chọn authenticator/giao thức đúng chuẩn |
| 'Tài khoản hỗ trợ không phải admin' | Helpdesk có thể bỏ MFA cho người khác | Xem quyền reset như đặc quyền nhạy cảm |
| 'Đổi email là tác vụ hồ sơ vô hại' | Thay đường recovery, mở chiếm tài khoản | Reauth và thông báo độc lập |
| 'Tài khoản khẩn cấp cần miễn kiểm soát lâu dài' | Trở thành cửa hậu không giám sát | Bảo vệ, giới hạn, audit và diễn tập break-glass |
| 'Chỉ kiểm tra MFA ở màn hình web' | API/ứng dụng di động có thể bypass | Enforce ở máy chủ trên mọi luồng |

## 15. Bài tập tự đánh giá

### Bài 1 — Tách quyền và mức xác thực

Một nhân viên không có quyền cấp role admin nhưng dùng khóa WebAuthn mạnh để đăng nhập. Người này gửi yêu cầu cấp quyền qua API. Hệ thống nên chấp nhận hay từ chối? Vì sao?

**Đáp án:** từ chối vì thiếu **authorization**. AAL cao chứng minh quyền kiểm soát authenticator, không tạo quyền cấp role.

### Bài 2 — Step-up có thật sự tăng AAL?

Một phiên đã được tạo bằng mật khẩu + TOTP. Hệ thống yêu cầu thêm mã SMS rồi tuyên bố đã nâng lên AAL3. Hãy chỉ ra sai lầm và đặc tính cần có của xác thực AAL3.

**Đáp án:** OTP/SMS nhập tay không chống phishing; không đáp ứng private key không xuất được và các yêu cầu AAL3. Số bước không quyết định AAL.

### Bài 3 — Phê duyệt sai nội dung

Quản lý xác thực bằng MFA để duyệt chuyển tiền, nhưng số tiền được sửa sau khi họ nhấn duyệt. Đề xuất ít nhất ba kiểm soát cần thêm.

**Đáp án:** hiển thị thông tin giao dịch rõ, ràng buộc phê duyệt với nội dung/nonce, kiểm tra lại trước thực thi; thêm phê duyệt độc lập nếu mức tác động yêu cầu.

### Bài 4 — Quy trình mất khóa của admin

Admin mất khóa phần cứng, còn email nhưng không có backup. Helpdesk đề xuất cấp một mã OTP email để vào lại đầy đủ quyền. Rủi ro là gì, cần chuyển sang quy trình nào?

**Đáp án:** email có thể là đường downgrade chiếm tài khoản. Chuyển sang **account recovery được kiểm soát**, xác minh theo yêu cầu IAL/AAL, sau đó gắn authenticator mới, thu hồi khóa cũ và thông báo/audit.

### Bài 5 — Phiên cũ sau khi bị hạ quyền

Một quản trị viên được chuyển về role người dùng thường nhưng vẫn giữ phiên admin đã cấp từ trước. Hãy thiết kế phép thử chứng minh việc hạ quyền có hiệu lực ngay cả khi cookie còn sống.

**Đáp án:** gửi yêu cầu thao tác admin bằng phiên cũ; máy chủ phải kiểm tra quyền hiệu lực hiện tại và từ chối. Đánh giá thêm thu hồi phiên/token, cache quyền và log bất thường.

## 16. Checklist phê duyệt chính sách MFA đặc quyền

- [ ] Tài khoản đặc quyền được nhận diện theo **quyền thực**, kể cả helpdesk, quản trị IdP và quản trị API credential.
- [ ] Mức bảo đảm được chọn theo tác động và chính sách, không suy từ tên chức danh hoặc số bước OTP.
- [ ] Tài khoản đặc quyền phù hợp được bảo vệ bằng **phishing-resistant MFA**; nếu yêu cầu AAL3 đã xác minh đầy đủ điều kiện chuẩn.
- [ ] Quyền thường ngày và quyền admin được phân tách hoặc cấp **just-in-time** khi khả thi.
- [ ] Hành động nhạy cảm có **kiểm tra quyền + phiên + MFA/reauth/step-up** tương ứng, kể cả trên API/ứng dụng di động.
- [ ] Thay mật khẩu, email recovery, authenticator và chính sách MFA được coi là tác vụ nhạy cảm.
- [ ] Giao dịch quan trọng được phê duyệt **đúng nội dung**, có kiểm tra lại và chống replay/thay đổi sau duyệt.
- [ ] Các hành động tác động diện rộng có **phê duyệt độc lập** khi yêu cầu và không cho tự duyệt.
- [ ] Chính sách phiên, thu hồi, timeout và biến động quyền được thực thi ở máy chủ.
- [ ] Có phương án backup/recovery an toàn, không mặc định quay về email/SMS để giữ đầy đủ quyền cao.
- [ ] Break-glass được bảo vệ, cảnh báo, ghi audit, diễn tập và thu hồi sau sự cố.
- [ ] Có kiểm thử bypass/API, giám sát các chỉ số và lịch xem lại rủi ro/ngoại lệ.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63.html): phân tích tác động theo nhóm người dùng và chọn AAL ban đầu.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): các yêu cầu AAL2/AAL3, chống phishing, non-exportable keys và reauthentication.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): giới hạn phiên, hết hạn do không hoạt động và xác thực lại.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): gắn/thay authenticator, recovery, thu hồi và thông báo.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA cho admin, hành động nhạy cảm, recovery và đổi factor.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication sau sự kiện rủi ro.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, kiểm tra quyền ở máy chủ và deny by default.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): ràng buộc phê duyệt với giao dịch, chống thay dữ liệu và kiểm tra phía máy chủ.
