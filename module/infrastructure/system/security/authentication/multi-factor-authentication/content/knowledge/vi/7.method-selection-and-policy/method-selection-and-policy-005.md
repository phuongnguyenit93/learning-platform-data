# Ranh giới áp dụng MFA cho người dùng và danh tính máy

## 1. Vì sao không thể dùng cùng một chính sách MFA cho mọi danh tính?

Một công ty có hai tình huống: kế toán đăng nhập để duyệt chi và một dịch vụ chạy hằng đêm để đối soát dữ liệu. Kế toán là **con người**: có thể xác minh bằng passkey, khóa bảo mật hoặc nhiều yếu tố khi đăng nhập. Dịch vụ đối soát là **workload tự động**: không có người luôn hiện diện để quét vân tay, chạm khóa hoặc đọc OTP mỗi đêm.

Nếu áp cùng yêu cầu “nhập mã OTP sau mật khẩu” cho mọi tài khoản, tác vụ tự động có thể ngừng hoạt động. Nguy hiểm hơn, đội vận hành có thể **nhúng seed TOTP vào script** hoặc tạo một tài khoản người dùng được miễn MFA để chương trình chạy. Cả hai đều làm suy yếu mục tiêu xác thực.

**Nguyên tắc của bài:** **Bắt buộc MFA phù hợp đối với con người ở các điểm xác thực có tương tác; xác thực danh tính máy bằng cơ chế mật mã và chính sách dành cho workload.** Hai loại danh tính đều cần bảo vệ mạnh, nhưng không nên đánh đồng **MFA của người dùng** với **việc máy sử dụng hai loại token hoặc hai lớp mạng**.

Bài học thuộc chương **Lựa chọn phương thức và chính sách** của lĩnh vực xác thực đa yếu tố. Đây là kiến thức **bảo mật chung**, áp dụng cho doanh nghiệp, dịch vụ đám mây, thiết bị, hệ thống thanh toán và các hệ thống nội bộ; không phụ thuộc ngôn ngữ lập trình.

Sau bài học, bạn có thể phân loại human identity và machine/workload identity; xác định nơi cần MFA, nơi cần chứng thực workload; chọn giữa managed identity, chứng chỉ, mTLS hoặc token ngắn hạn; quản lý ngoại lệ, đặc quyền, vòng đời credential và phương án khôi phục.

## 2. Định nghĩa: ai đang chứng minh danh tính?

| Thuật ngữ | Bản chất | Ví dụ | Lưu ý |
|---|---|---|---|
| **Danh tính người dùng (human identity)** | Chủ thể là con người, có thể tương tác với yêu cầu xác thực | Nhân viên, quản trị viên, khách hàng | Cần MFA theo chính sách; vẫn phải phân quyền |
| **Danh tính máy/workload (machine identity)** | Chủ thể không phải con người được cấp quyền thực hiện công việc | Dịch vụ web, tác vụ theo lịch, ứng dụng tích hợp, robot phần mềm | Cần chứng minh chính workload được phép truy cập |
| **Service account/service principal** | Bản ghi danh tính dùng cho ứng dụng/tác vụ; tên và đặc tính tùy hệ thống | `svc-reporting`, ứng dụng đã đăng ký tại IdP | Không phải một người chỉ vì có username |
| **Authenticator/credential** | Cơ chế và vật liệu chứng minh quyền kiểm soát danh tính | Passkey, khóa riêng, chứng chỉ, secret, token | Khác với tên tài khoản |
| **Access token/session token** | Giá trị đã cấp cho phép truy cập trong phạm vi và thời hạn nhất định | OAuth access token, cookie phiên | Token hợp lệ không tự chứng minh có MFA người dùng mới |
| **Phân quyền (authorization)** | Quyết định chủ thể được làm gì trên tài nguyên nào | Quyền đọc báo cáo, triển khai phiên bản | Cần cho cả người và máy |

**Danh tính máy không nhất thiết là “một chiếc máy vật lý”.** Một workload có thể là container, tác vụ CI, dịch vụ trong cluster hoặc function tồn tại vài phút. Ngược lại, một laptop của nhân viên là một **thiết bị** nhưng người đăng nhập vẫn là **human identity**. Phân loại theo **chủ thể và cách thức được ủy quyền**, không chỉ theo loại phần cứng.

### 2.1. Ba câu hỏi xác định ranh giới

1. **Ai ra quyết định truy cập?** Một người chủ động đăng nhập hay tiến trình tự vận hành?
2. **Ai giữ và sử dụng credential?** Con người sử dụng authenticator có xác minh người dùng, hay runtime tự giữ khóa/token?
3. **Quyền được cấp cho ai và kéo dài bao lâu?** Quyền phiên người dùng, quyền dịch vụ cố định hay quyền tạm thời phát sinh từ một hành động được phê duyệt?

Một hệ thống có thể gồm **cả hai loại danh tính**: người quản trị đăng nhập bằng MFA để phê duyệt, sau đó dịch vụ triển khai sử dụng credential của workload. Cần bảo vệ **từng ranh giới** thay vì coi MFA ở đầu quy trình bao phủ mọi thao tác về sau.

## 3. MFA dành cho người dùng: áp dụng ở đâu?

MFA là việc sử dụng bằng chứng từ **ít nhất hai loại yếu tố xác thực phù hợp**: điều người dùng biết, thứ họ sở hữu/kiểm soát và/hoặc đặc điểm sinh trắc. Một authenticator mật mã đa yếu tố cũng có thể kết hợp quyền kiểm soát khóa với PIN/sinh trắc cục bộ theo chính sách.

### Những điểm thường cần áp dụng

- **Đăng nhập tương tác** vào email, IdP/SSO, VPN, thiết bị quản trị, hệ thống có dữ liệu nhạy cảm.
- **Tài khoản đặc quyền**: quản trị viên, người phê duyệt thanh toán, người thay đổi cấu hình xác thực hoặc cấp quyền.
- **Step-up/reauthentication** khi thay credential, thêm phương tiện MFA, thay địa chỉ khôi phục, truy xuất dữ liệu nhạy cảm hoặc thực hiện giao dịch giá trị cao.
- **Khôi phục quyền truy cập**: quy trình phải xác minh tương xứng rủi ro, không cho phép một đường email yếu tùy ý bỏ qua MFA chính.

### Chọn phương thức theo rủi ro

Ưu tiên **FIDO2/WebAuthn, passkey hoặc khóa bảo mật chống phishing** cho tài khoản quan trọng khi được hỗ trợ và triển khai đúng. Password + TOTP vẫn giúp giảm rủi ro nếu password đơn lẻ bị lộ, nhưng mã OTP có thể bị **chuyển tiếp thời gian thực**. SMS OTP có thêm rủi ro SIM swap và phụ thuộc kênh liên lạc. Chỉ dựa vào số bước hoặc thiết bị không đủ xác định mức bảo đảm.

**MFA không thay thế phân quyền hay kiểm soát phiên.** Sau khi đăng nhập, phiên/cookie có thể cho phép truy cập mà không quét sinh trắc mỗi request; cần giới hạn thời hạn, thu hồi phiên và yêu cầu xác thực lại khi thích hợp.

## 4. Danh tính máy: xác thực mạnh nhưng không “bắt nhập OTP”

Workload cần chứng minh **nó là tiến trình/dịch vụ được phép**, thường bằng khóa mật mã, danh tính được cấp qua môi trường chạy hoặc bằng chứng từ một hệ thống tin cậy. Nó không thể hoàn thành thao tác của con người một cách thực chất khi không có người hiện diện.

| Cách xác thực máy | Cơ chế | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| **Managed/workload identity** | Nền tảng phát token cho workload dựa trên identity và ranh giới runtime được kiểm soát | Ứng dụng trong cloud/cluster hoặc môi trường hỗ trợ | Gán nhầm identity, chiếm runtime, cấu hình trust quá rộng |
| **Federation của workload** | Hệ thống tin vào bằng chứng danh tính của CI/cluster để cấp token giới hạn | CI/CD, workload giữa các hệ thống có liên kết tin cậy | Kiểm tra sai issuer, subject, audience hoặc điều kiện repository/job |
| **mTLS với chứng chỉ client** | Máy chứng minh sở hữu private key qua TLS và kiểm tra chain/identity | Service-to-service, kết nối quản trị được kiểm soát | Rò khóa, chứng chỉ hết hạn, sai kiểm tra danh tính/CA |
| **OAuth 2.0 client credentials** | Client đã đăng ký xác thực để nhận access token cho **chính nó** | API máy–máy không cần phiên người dùng | Client secret lâu dài, quyền token rộng, thiếu giới hạn audience/scope |
| **Khóa SSH/chứng chỉ SSH của automation** | Chứng minh sở hữu khóa khi kết nối máy được phép | Quản trị máy tự động trong phạm vi chính sách | Khóa chia sẻ, quyền lớn, thiếu giới hạn host/command |
| **Secret tĩnh/API key** | Một bí mật được trình khi gọi API | Chỉ khi thiếu phương án tốt hơn và rủi ro cho phép | Lộ do lưu trong mã nguồn, log, artifact; khó thu hồi/luân chuyển |

**Tên công nghệ không đủ bảo đảm an toàn.** Một chứng chỉ client có thể hợp lệ về cú pháp nhưng được chia sẻ giữa hàng trăm máy; một token OIDC có thể bị chấp nhận sai đối tượng nếu dịch vụ không kiểm tra đúng `audience`. Mức bảo đảm phụ thuộc **quá trình cấp phát danh tính, ràng buộc với runtime, bảo vệ credential, kiểm tra verifier và vòng đời thu hồi**.

### 4.1. Vì sao hai credential của máy không tự thành hai yếu tố MFA?

Giả sử một script có **API key và client certificate** trên cùng máy chủ. Nếu kẻ tấn công chiếm máy chủ và đọc/sử dụng cả hai, hai credential có thể cùng nằm trong **một ranh giới bị xâm nhập**. Đây có thể là xác thực máy nhiều lớp, nhưng **không đồng nghĩa có hai yếu tố độc lập của một con người**.

Tương tự, IP allowlist, VPN, TLS, thông tin vùng cloud hoặc device posture có thể là **kiểm soát bổ sung**, chứ không mặc định là yếu tố MFA thứ hai. Nếu một chính sách dùng thuật ngữ “multi-factor” cho thiết bị/workload, phải định nghĩa rõ yêu cầu và tiêu chuẩn riêng thay vì suy diễn từ MFA dành cho người dùng.

### 4.2. Không nhúng TOTP của người vào tác vụ tự động

Đặt seed TOTP, recovery code hoặc cookie phiên của nhân viên trong script để tự điền mã là **cách dùng sai mục đích**: chương trình nắm luôn những bằng chứng lẽ ra thuộc quyền kiểm soát của người. Quy trình đó có thể phá ranh giới độc lập và khiến việc thu hồi, audit, thay nhân sự rất khó.

Giải pháp phù hợp là cấp **machine identity riêng** có quyền tối thiểu và phương thức xác thực không tương tác được kiểm soát. Không tắt MFA của toàn bộ IdP chỉ để một ứng dụng chạy được.

## 5. Hai luồng truy cập khác nhau

```mermaid
flowchart TD
    U[Người dùng] --> M[MFA tương tác tại IdP]
    M --> S[Phiên người dùng có phân quyền]
    S --> A[Ứng dụng kiểm tra quyền người dùng]
    W[Workload theo lịch / dịch vụ] --> I[Xác thực workload]
    I --> T[Token hoặc kết nối có danh tính máy]
    T --> P[API kiểm tra quyền máy]
    A --> Z[Tài nguyên được phép]
    P --> Z
```

Hai luồng có thể chạm cùng API nhưng **không nên dùng chung credential hoặc chính sách nhận dạng**. Một API cần phân biệt `subject` là user hay service, phạm vi được cấp, mục đích sử dụng và bản ghi audit tương ứng.

**Ví dụ:** Nhân viên xem báo cáo từ trình duyệt sau MFA, còn tác vụ tổng hợp đêm dùng workload identity để đọc dữ liệu nguồn. Tác vụ tổng hợp không cần nhận OTP của nhân viên. Nếu nhân viên phê duyệt một lần chạy đặc biệt, hệ thống cần lưu **bằng chứng phê duyệt gắn với job/phạm vi/thời hạn**, chứ không chép session của nhân viên vào job.

## 6. Ma trận lựa chọn chính sách theo chủ thể và ngữ cảnh

| Tình huống | Chủ thể cần xác thực | Phương thức ưu tiên | Quy tắc không được bỏ qua |
|---|---|---|---|
| Nhân viên đăng nhập email hoặc SSO | **Người dùng** | MFA; ưu tiên chống phishing khi phù hợp | Kiểm tra phiên, vị trí truy cập và quyền theo chính sách |
| Quản trị viên thay chính sách quyền | **Người dùng có đặc quyền** | Phishing-resistant MFA và step-up khi cần | Không dùng cùng phương thức recovery yếu để gỡ kiểm soát |
| Máy chủ gọi API của máy chủ khác | **Workload** | Workload identity, mTLS, token ngắn hạn | Kiểm tra danh tính client và quyền đối với API đích |
| Tác vụ cron chạy không có người | **Workload** | Danh tính máy riêng, secret/khóa được quản lý | Không nhúng password/OTP người dùng hoặc vô hiệu hóa MFA |
| CI triển khai lên cloud | **Workload trong CI**, cộng với người phê duyệt nếu cần | Federation theo job/repository + token giới hạn, approval có audit | Ràng buộc đúng nguồn phát hành, nhánh/ môi trường, không cấp quyền rộng |
| Người dùng bấm “Chạy báo cáo” và server làm nền | **Người dùng khi yêu cầu**, **workload khi thực thi** | Phiên người dùng được xác thực + danh tính dịch vụ | Kiểm tra quyền người dùng và phạm vi job; không tráo hai danh tính |
| Thiết bị IoT gửi telemetry | **Thiết bị/workload** | Khóa/chứng chỉ theo thiết bị, onboarding và thu hồi | Không dùng một khóa chung toàn đội thiết bị |
| Tài khoản ứng cứu khẩn cấp | **Người ứng cứu**, quy trình đặc biệt | Phương án MFA/credential dự phòng độc lập đã phê duyệt | Cất giữ, giám sát, kiểm soát sử dụng và kiểm tra định kỳ |

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[Ai cần truy cập?] --> B{Có con người tương tác?}
    B -- Có --> C[Danh tính người dùng]
    C --> D[MFA theo mức rủi ro và chính sách]
    D --> E[Kiểm tra quyền + phiên + step-up khi cần]
    B -- Không --> F[Danh tính workload riêng]
    F --> G[Xác thực mật mã hoặc danh tính nền tảng]
    G --> H[Giới hạn đối tượng, scope, thời hạn và môi trường]
    B -- Người khởi tạo, máy thực hiện --> I[Tách thành hai ranh giới]
    I --> J[Người: MFA/approval]
    I --> K[Máy: workload identity]
    J --> L[Giới hạn lệnh được phép và lưu dấu]
    K --> L
```

**Không lấy việc hệ thống có màn hình đăng nhập làm tiêu chí duy nhất.** Một ứng dụng desktop có thể dùng service principal phía sau; một service account có thể bị người quản trị dùng để đăng nhập qua giao diện. Phải kiểm soát **cách danh tính thực sự được sử dụng**, không chỉ nhãn tài khoản.

## 7. Hoạt động kết hợp: một người phê duyệt, máy thực thi

Đây là điểm ranh giới dễ bị nhầm nhất: một thao tác có thể được **khởi xướng bởi con người nhưng thực hiện bởi một tiến trình tự động**.

### 7.1. Quy trình triển khai phần mềm

Một quy trình hợp lý cho hệ thống nhạy cảm:

1. **Nhà phát triển** đăng nhập vào hệ thống quản lý mã nguồn bằng danh tính người dùng và MFA.
2. **Người phê duyệt** xác nhận release, artifact, môi trường và phạm vi triển khai sau khi đã qua xác thực phù hợp.
3. **Runner CI** chứng minh danh tính workload với nhà cung cấp tài nguyên, chẳng hạn token được cấp từ federation của job với điều kiện trust chặt.
4. Nền tảng cấp **token thời hạn ngắn** cho quyền triển khai tối thiểu, chỉ tới môi trường đích.
5. Runner thực hiện công việc, lưu audit liên kết **ai phê duyệt, job nào, artifact nào và danh tính máy nào đã thao tác**.

```mermaid
sequenceDiagram
    actor H as Người phê duyệt
    participant CI as Hệ thống CI
    participant ID as Bộ cấp danh tính workload
    participant API as API triển khai
    H->>CI: Phê duyệt release bằng phiên được bảo vệ MFA
    CI->>CI: Kiểm tra policy, artifact và môi trường
    CI->>ID: Job chứng minh danh tính và ngữ cảnh
    ID-->>CI: Credential/token giới hạn cho workload
    CI->>API: Yêu cầu triển khai kèm danh tính máy
    API->>API: Xác thực token, kiểm tra quyền/môi trường
    API-->>CI: Kết quả có thể kiểm toán
```

**Không kết luận “API đã được MFA” chỉ vì người bấm nút trước đó đã MFA.** Thực tế có **hai ranh giới**: người được xác thực khi phê duyệt và workload được xác thực khi gọi API. Nếu ý định của con người cần được thực thi chính xác, phải **ràng buộc approval với nội dung job** (artifact digest, phạm vi, thời hạn, người phê duyệt), không chỉ dùng một cờ `approved=true` thiếu kiểm tra.

### 7.2. Trường hợp “chạy thay mặt người dùng”

Một dịch vụ có thể cần gọi API khác **thay mặt một người dùng đang đăng nhập**. Đây không giống quyền thường trực của chính dịch vụ. Thiết kế nên thể hiện rõ:

- **Ai là người dùng gốc**, đã được xác thực ở mức nào và quyền nào đã được chấp thuận?
- **Workload nào** đang thực hiện yêu cầu và nó có quyền nhận hoặc trao đổi token đại diện không?
- **Đối tượng nhận, phạm vi và thời hạn** token được cấp là gì?
- Phía tài nguyên có kiểm tra **cả ngữ cảnh người dùng và ứng dụng** khi mô hình yêu cầu không?

Các cơ chế ủy quyền hoặc token exchange theo giao thức thích hợp có thể bảo toàn ngữ cảnh đó. Không sao chép **cookie trình duyệt hoặc refresh token cá nhân** vào hàng đợi, script hay biến môi trường của dịch vụ để “làm thay” vô thời hạn.

### 7.3. Phê duyệt thủ công không phải luôn là yếu tố xác thực

“Hai người cùng bấm duyệt” có thể là **kiểm soát phân nhiệm (dual control)** rất hữu ích, nhưng không tự biến thành **MFA** nếu hai người không được xác thực theo phương thức đạt chính sách. Ngược lại, một người có MFA cũng không tự đáp ứng yêu cầu **hai người phê duyệt độc lập**. Xác thực, phân quyền và phê duyệt là ba lớp khác nhau.

## 8. Chu trình sống của machine identity

Máy không đọc OTP mỗi khi chạy; sự tin cậy cần được xây từ **cấp phát danh tính** đến **thu hồi quyền**.

| Giai đoạn | Câu hỏi kiểm soát | Thực hành ưu tiên |
|---|---|---|
| **Cấp phát (provisioning)** | Workload nào được nhận identity này? | Mỗi workload/môi trường có identity riêng; người chịu trách nhiệm rõ ràng |
| **Bootstrap niềm tin** | Lần đầu máy chứng minh chính nó bằng gì? | Danh tính nền tảng, attestation hoặc kênh cấp phát được kiểm soát; không chia sẻ bí mật gốc |
| **Cấp credential** | Token/khóa được phát hành cho đối tượng nào? | Giới hạn audience, scope, môi trường, thời hạn; ưu tiên ngắn hạn |
| **Sử dụng** | API kiểm tra những thuộc tính nào? | Chữ ký/chứng chỉ, issuer, subject, audience, expiry và chính sách quyền thích hợp |
| **Giám sát** | Có truy vết được lần truy cập bất thường không? | Log identity, job, tài nguyên, hành động và kết quả; không ghi secret |
| **Luân chuyển** | Khóa/chứng chỉ/token cũ có hết hiệu lực không? | Rotation tự động, xử lý overlap được kiểm soát, kiểm tra triển khai |
| **Thu hồi/hủy** | Khi job/kho ứng dụng dừng, quyền còn tồn tại? | Xóa trust/role, vô hiệu hóa credential, gỡ secret, kiểm tra token/phiên còn hiệu lực |

### 8.1. Workload identity federation không có nghĩa “tin mọi token OIDC”

Ví dụ một job CI nhận một token định danh từ nền tảng CI rồi trao đổi để lấy token truy cập cloud. Bên cấp quyền phải xác minh **nguồn phát hành (issuer)**, **đối tượng nhận (audience)**, **danh tính/ngữ cảnh job (subject)**, chữ ký, hạn sử dụng và điều kiện cụ thể như repository, nhánh, môi trường đã được tin cậy.

Một cấu hình tin mọi job của một tổ chức hoặc mọi nhánh có thể cấp quyền production cho code không đáng tin cậy. **Không có bí mật tĩnh trong repo** là một cải thiện lớn, nhưng token federation vẫn cần trust policy chặt và quyền tối thiểu.

### 8.2. Chứng chỉ và mTLS

Trong **mutual TLS**, client có thể chứng minh quyền kiểm soát private key tương ứng với chứng chỉ client, trong khi client cũng xác minh máy chủ TLS. Để dùng mTLS cho machine identity, bên nhận còn phải kiểm tra **chuỗi tin cậy, danh tính được phép, thời hạn/thu hồi khi thích hợp và mapping quyền của client**.

**Mã hóa đường truyền không đồng nghĩa xác thực danh tính workload.** TLS thông thường chủ yếu xác minh server; mTLS bổ sung xác thực client. Nhưng nếu mọi máy dùng cùng chứng chỉ, rất khó quy trách nhiệm và thu hồi riêng một máy bị chiếm.

### 8.3. Token và khóa ngắn hạn

Credential ngắn hạn giảm **thời gian lộ diện** nếu bị sao chép, nhưng không tự vô hiệu hóa một token đang còn hiệu lực hoặc ngăn workload bị chiếm tiếp tục xin token mới. Cần bảo vệ **điểm cấp danh tính**, khả năng **thu hồi trust**, giám sát runtime và hạn chế quyền.

Thay khóa mã hóa secret store, thay mật khẩu ứng dụng và **thu hồi quyền của machine identity** là các thao tác khác nhau; khi xử lý sự cố phải xác định đúng loại credential bị ảnh hưởng.

## 9. Xây chính sách mà không tạo “ngoại lệ miễn MFA” tràn lan

Một chính sách truy cập rõ ràng không nên chỉ ghi “mọi account phải bật MFA”. Nó cần phân loại **chủ thể, luồng tương tác, tài nguyên, mức rủi ro và cách chứng minh danh tính**:

| Nhóm chính sách | Điều kiện nhận diện | Yêu cầu xác thực | Kiểm soát kèm theo |
|---|---|---|---|
| **HUMAN-INTERACTIVE** | Người dùng qua trình duyệt, ứng dụng hoặc kết nối quản trị tương tác | MFA phù hợp; ưu tiên chống phishing cho quyền nhạy cảm | Quản lý phiên, step-up, recovery và thiết bị |
| **WORKLOAD-NONINTERACTIVE** | Tác vụ/dịch vụ có identity chuyên dụng, được chạy tự động | Credential máy ngắn hạn hoặc xác thực mật mã đã được duyệt; **không dùng OTP của người** | Quyền tối thiểu, trust binding, rotation, audit, hạn chế kết nối |
| **DELEGATED-OPERATION** | Người khởi tạo một tác vụ do máy chạy sau đó | MFA/approval cho người **và** identity riêng cho workload | Liên kết approval với artifact, job, phạm vi, thời hạn |
| **EMERGENCY-ACCESS** | Con người dùng đường truy cập dự phòng khi hệ thống chính sự cố | Phương thức dự phòng được phê duyệt, độc lập và bảo quản nghiêm ngặt | Cảnh báo tức thì, ghi audit, rà soát sau sự kiện |
| **UNKNOWN/UNMANAGED** | Không xác định được chủ thể, người sở hữu hoặc mục đích | **Từ chối mặc định** hoặc đưa vào quy trình phân loại | Không tự cấp quyền chỉ vì account có tên `svc-*` |

### 9.1. Quy tắc minh họa (không phải cú pháp cấu hình sản phẩm)

```text
NẾU chủ thể = người dùng và truy cập tương tác:
    yêu cầu MFA đáp ứng mức rủi ro
    nếu tác vụ nhạy cảm: yêu cầu xác thực lại / step-up khi phù hợp

NẾU chủ thể = workload và truy cập không tương tác:
    không yêu cầu OTP/push dành cho con người
    yêu cầu machine identity đã đăng ký, bằng chứng mật mã hợp lệ
    kiểm tra issuer, audience, subject, thời hạn, scope và ngữ cảnh
    cho phép đúng tài nguyên và hành động đã cấp

NẾU có người phê duyệt và workload thực thi:
    xác thực người tại bước phê duyệt
    xác thực workload riêng ở bước thực thi
    kiểm tra sự ràng buộc giữa approval, job, tài nguyên và thời hạn

NẾU không phân loại được danh tính hoặc không có chủ sở hữu:
    từ chối truy cập; không tự miễn trừ MFA
```

Khi hiện thực chính sách, cần xét **công nghệ IdP**: một số sản phẩm phân loại theo interactive sign-in và non-interactive token flow; một số yêu cầu cấu hình workload identity ở một mục riêng. Đừng giả định một rule dành cho **user sign-in** tự bảo vệ toàn bộ service principals, API keys hoặc kết nối service-to-service.

### 9.2. Ngoại lệ phải có ranh giới và thời hạn

Nếu hệ thống cũ chỉ hỗ trợ password/API key tĩnh và chưa có workload federation, ngoại lệ cần được:

- Gắn với một workload/tài nguyên cụ thể, có **người sở hữu** và lý do nghiệp vụ.
- Giới hạn **scope, mạng, môi trường, thời hạn và quyền**, không miễn MFA cho cả nhóm người dùng.
- Bảo vệ credential bằng secret manager/đường cấp phát được duyệt, không nhúng vào mã nguồn.
- Ghi nhận rủi ro tồn đọng, thời hạn rà soát và **kế hoạch chuyển sang cơ chế tốt hơn**.

Ngoại lệ cho workload không phải giấy phép tạo một tài khoản con người có password dùng chung và không có MFA. Nếu account dùng để đăng nhập tương tác, nó cần được đánh giá theo rủi ro của **con người và đặc quyền**, dù tên có bắt đầu bằng `service`.

## 10. Mô hình đe dọa: điều gì xảy ra nếu credential bị chiếm?

| Tình huống | Sai lầm thường thấy | Thiết kế phòng vệ |
|---|---|---|
| Script dùng mật khẩu nhân viên + seed TOTP | Tưởng có MFA vì script tự nhập hai mã | Thay bằng workload identity độc lập, thu hồi bí mật cá nhân đã lưu |
| Một API key dùng chung cho mọi môi trường | Không xác định được job/thiết bị nào bị lộ | Cấp identity theo dịch vụ và môi trường, scope riêng, rotation |
| CI nhận quyền production từ mọi nhánh | Tin quá rộng vào danh tính nền tảng CI | Ràng buộc trust theo issuer, subject, repository/ref, environment và approval |
| Service certificate bị sao chép | Dùng một cert cho nhiều service hoặc không kiểm tra client identity | mTLS đúng cấu hình, cert/identity riêng, bảo vệ khóa, thu hồi và phát hành lại |
| Token máy có quyền quản trị quá rộng | Coi token hợp lệ là đủ cho mọi API | Kiểm tra audience/scope/resource, principle of least privilege, giám sát |
| Workload bị xâm phạm ở runtime | Chỉ dựa vào token ngắn hạn | Cô lập workload, giới hạn quyền cấp token, phát hiện bất thường, thu hồi trust |
| Email recovery của quản trị viên bị chiếm | Cho phép gỡ MFA bằng một link | Recovery có xác minh tương xứng, cảnh báo, quy trình khẩn cấp đã duyệt |
| Thiết bị nhân viên và workload dùng cùng session | Automation dùng cookie của trình duyệt | Tách danh tính, không lưu phiên cá nhân làm credential dịch vụ |
| Nhân viên nghỉ việc nhưng bot còn quyền | Tài khoản automation phụ thuộc chủ sở hữu duy nhất | Chủ sở hữu theo nhóm, rà soát quyền, thu hồi/cập nhật workload credentials |
| Break-glass account bị dùng mà không ai biết | Ngoại lệ tồn tại vĩnh viễn không giám sát | Bảo quản độc lập, cảnh báo sử dụng, giới hạn quyền và kiểm tra định kỳ |

### 10.1. “Có khóa phần cứng” không chứng minh máy đang chạy code đúng

Một private key lưu trong TPM/HSM hoặc phần cứng chuyên dụng có thể khó bị **trích xuất**, nhưng một tiến trình độc hại trên máy đã bị chiếm **vẫn có thể yêu cầu hệ thống sử dụng khóa** nếu chính sách cho phép. Vì vậy, xác thực máy bằng khóa phần cứng không thay thế cô lập runtime, kiểm tra nguồn phát hành phần mềm, patching, phân quyền và giám sát.

Các cơ chế **workload attestation** hoặc xác minh ngữ cảnh thực thi có thể nâng mức tin cậy khi phù hợp, nhưng đó là lớp kiểm chứng của nền tảng, **không phải thao tác sinh trắc của một con người**.

### 10.2. Không gộp danh tính người dùng với danh tính máy trong log

Khi một người phê duyệt công việc rồi một máy thực thi, audit nên phân biệt:

- **Ai phê duyệt:** danh tính con người, thời gian, phiên và chính sách đã áp dụng.
- **Máy nào thực thi:** identity của workload, job ID, môi trường, artifact/đối tượng liên quan.
- **Hành động nào được phép:** scope và tài nguyên được thay đổi, kết quả và thời điểm.

Ghi “admin thực hiện” cho mọi thay đổi do bot thực thi có thể che giấu việc credential của bot bị lạm dụng. Ngược lại, chỉ ghi `svc-deploy` không cho biết **ai đã phê duyệt** deployment.

## 11. Bốn tình huống thực tế và cách chọn chính sách

### Tình huống A — Báo cáo tài chính chạy lúc 02:00

**Yêu cầu:** Dịch vụ tạo báo cáo hằng đêm, không có nhân viên trực. Bộ phận bảo mật yêu cầu mọi tài khoản phải có MFA.

**Không nên:** dùng tài khoản kế toán với password và mã TOTP được lưu trong file; hoặc tắt MFA của toàn doanh nghiệp để job chạy.

**Nên:** tạo **workload identity dành riêng** cho báo cáo, chỉ có quyền đọc nguồn cần thiết và ghi kết quả vào nơi được phép. Dùng token ngắn hạn/credential máy được quản lý, hạn chế lịch và môi trường thực thi, audit kết quả. Kế toán **vẫn dùng MFA** khi truy cập giao diện hoặc thay chính sách/job.

**Bài học:** MFA bảo vệ **con người**, còn danh tính máy bảo vệ **tác vụ tự động**. Một quy trình có thể cần cả hai tại hai thời điểm khác nhau.

### Tình huống B — CI/CD triển khai vào production

**Yêu cầu:** Dev đẩy code; release production phải có người phê duyệt.

**Nên:** yêu cầu developer/approver dùng MFA trên hệ thống mã nguồn, áp dụng branch/environment protection và approvals; job chỉ được cấp **workload credential** sau khi điều kiện đã đạt. Token phải ràng buộc với đúng workflow/job/môi trường và có quyền triển khai giới hạn. Ghi lại **người duyệt + job ID + phiên bản artifact**.

**Không nên:** lưu access token toàn quyền của trưởng nhóm vào secret chung để mọi nhánh có thể deploy. Đăng nhập MFA của trưởng nhóm không làm token cá nhân đó an toàn khi bị dùng ngoài ngữ cảnh.

### Tình huống C — Dịch vụ A gọi dịch vụ B

**Yêu cầu:** A gửi dữ liệu đến B mỗi phút.

**Nên:** dùng mTLS hoặc token machine-to-machine được kiểm chứng theo chính sách; B xác định đúng identity của A và chỉ cho phép API/phạm vi cần thiết. Chứng chỉ/khóa/token được cấp riêng, bảo vệ, luân chuyển và thu hồi.

**Không nên:** để B chấp nhận request chỉ vì địa chỉ IP thuộc mạng nội bộ, hoặc gọi API bằng cookie của một nhân viên đã đăng nhập.

**Bài học:** Kiểm tra mạng là lớp bổ sung; **machine identity và authorization** mới xác định quyền của dịch vụ.

### Tình huống D — Khôi phục truy cập khi IdP chính gặp sự cố

**Yêu cầu:** Đội vận hành phải có thể ứng cứu khi hệ thống MFA/SSO chính không khả dụng.

**Nên:** thiết kế trước một đường **emergency access** với credential/authenticator dự phòng được bảo vệ độc lập, quyền giới hạn theo khả năng, số ít người được phép, cảnh báo ngay khi sử dụng và rà soát sau sự cố. Kiểm tra định kỳ quy trình khôi phục.

**Không nên:** tạo một password chung “dùng lúc khẩn cấp” được mọi người biết, không bao giờ đổi và không có giám sát. Đường dự phòng phải vừa **khả dụng khi hệ thống chính lỗi** vừa hạn chế nguy cơ bị lạm dụng.

## 12. Khi danh tính máy bị lộ hoặc bị lạm dụng

**Tình huống:** Nhật ký cho thấy một workload chỉ có nhiệm vụ đọc dữ liệu đã sử dụng token để truy cập API quản trị từ một môi trường không được phép. Không thể kết luận nguyên nhân chỉ bằng IP lạ, nhưng cần ứng phó như nghi credential hoặc runtime bị chiếm.

Quy trình phòng vệ:

1. **Xác định phạm vi:** workload identity, ứng dụng, môi trường, token/khóa liên quan, quyền đang có và hoạt động bất thường.
2. **Chặn quyền theo mức khẩn cấp:** thu hồi credential, hủy trust/federation hoặc vô hiệu hóa identity khi thích hợp. Lưu ý **token đã cấp có thể tiếp tục hợp lệ đến khi hết hạn** nếu hệ thống không hỗ trợ thu hồi ngay.
3. **Cô lập và điều tra runtime:** rà soát job, cấu hình CI, container/host, đường cấp token và khả năng kẻ tấn công xin token mới.
4. **Phát hành danh tính hoặc credential thay thế có kiểm soát:** giới hạn scope, audience và môi trường; không chỉ chép secret cũ sang chỗ khác.
5. **Đánh giá hậu quả:** xem dữ liệu đã truy cập, thay đổi cấu hình, những danh tính khác bị cấp thêm quyền và thời điểm bắt đầu sự cố.
6. **Khôi phục và cải thiện:** vá điểm vào, kiểm tra policy, cập nhật rotation, cảnh báo và owner chịu trách nhiệm.

Nếu rò rỉ là **token cá nhân**, cần xử lý cả **danh tính và phiên người dùng**. Nếu rò rỉ là **khóa máy**, phải xử lý identity/runtime của workload; không yêu cầu mọi nhân viên đổi TOTP khi chưa có bằng chứng tài khoản người dùng bị ảnh hưởng.

**Lưu ý về chứng cứ:** Không đưa nguyên API keys, bearer tokens, khóa riêng hoặc cookie vào ticket hay chat. Ghi định danh đã được làm sạch, thời điểm, nguồn, hành động và dấu vết phù hợp chính sách điều tra.

## 13. Những nhầm lẫn cần tránh

| Nhận định sai | Phân biệt đúng |
|---|---|
| “Mọi danh tính, kể cả cron job, phải quét vân tay hoặc nhập OTP” | Human interactive MFA và machine authentication là các cơ chế cho **chủ thể khác nhau** |
| “Script tự tạo TOTP chứng minh con người đã hiện diện” | Script đang giữ seed; không có bằng chứng người dùng thực hiện thao tác tương tác |
| “Dịch vụ có API key và VPN tức là hai yếu tố MFA” | Đó có thể là nhiều lớp kiểm soát máy/mạng, không tự thành hai yếu tố của người |
| “Client certificate chỉ cần hợp lệ là được truy cập mọi API” | Phải xác minh danh tính client, chain/trust và **quyền đối với tài nguyên** |
| “Token CI có chữ ký là đủ, không cần xem job nào” | Bắt buộc kiểm tra issuer/audience/subject/ngữ cảnh theo trust policy |
| “Token sống vài phút thì runtime bị chiếm không nguy hiểm” | Runtime có thể xin token mới khi còn được tin cậy |
| “MFA của người duyệt có nghĩa mọi API do bot gọi đều đã MFA” | Người phê duyệt và workload là **hai ranh giới xác thực** |
| “Phê duyệt hai người thay cho MFA” | Dual control và MFA giải quyết hai yêu cầu khác nhau |
| “Tài khoản tên `service-admin` luôn là danh tính máy” | Phải xét **cách account được sử dụng**; đăng nhập tương tác có rủi ro của người dùng |
| “Bật MFA ở IdP là đã bảo vệ mọi API keys và service principals” | Cần chính sách riêng cho non-interactive workload/token flows |
| “Một chứng chỉ dùng chung cho mọi dịch vụ vẫn dễ kiểm soát” | Mất khả năng quy trách nhiệm và thu hồi theo workload riêng |
| “Khóa đã thu hồi thì mọi access token cũ lập tức vô hiệu” | Tùy cơ chế kiểm tra/thu hồi, token đã phát hành có thể còn thời hạn |
| “Managed identity tự bảo đảm code workload không độc hại” | Xác thực danh tính không thay cho bảo vệ runtime và quyền tối thiểu |
| “Emergency account luôn phải miễn mọi kiểm soát” | Cần thiết kế đường dự phòng được bảo vệ, giám sát và giới hạn rõ |

## 14. Bài tập tình huống có hướng giải

### Bài 1 — Máy tự điền OTP

**Đề:** Một tác vụ sao lưu dùng username/password của nhân viên và tự tạo TOTP từ seed lưu cùng file cấu hình. Có thể nói tác vụ thực hiện MFA không?

**Hướng giải:** Không nên coi đó là xác thực đa yếu tố của người. Cả hai bí mật nằm trong cùng ranh giới automation, người dùng không xác thực tương tác lúc tác vụ chạy. Cần chuyển sang **workload identity riêng**, thu hồi bí mật đã lưu và quản lý quyền sao lưu theo dịch vụ.

### Bài 2 — Hai phương tiện của máy

**Đề:** Một API yêu cầu client certificate và access token. Đây có chắc là “MFA cho máy”?

**Hướng giải:** Không đủ cơ sở. Đó có thể là xác thực client và phân quyền nhiều lớp; hai credential có thể cùng do một runtime kiểm soát. Muốn đánh giá độ mạnh, kiểm tra cơ chế cấp phát/bảo vệ khóa, liên kết token với client và quyền truy cập. Không áp ngôn ngữ **hai yếu tố của con người** một cách máy móc.

### Bài 3 — Token federation quá rộng

**Đề:** Mọi pull request trong repo có thể nhận token triển khai production vì trust chỉ kiểm tra tên tổ chức. Vấn đề ở đâu?

**Hướng giải:** Trust policy quá rộng: một workflow không đáng tin cậy có thể xin quyền cao. Giới hạn issuer, subject, repository, nhánh/environment, audience và approval; cấp quyền tối thiểu cho job thực sự được phê duyệt.

### Bài 4 — Người duyệt và runner

**Đề:** Nhân viên đã MFA rồi duyệt deploy. Runner dùng access token riêng để thay đổi production. Ai cần được lưu trong audit?

**Hướng giải:** **Cả hai**: danh tính người đã phê duyệt và **danh tính workload** thực thi, kèm job, artifact và quyền được cấp. MFA của người duyệt không thay thế kiểm tra token của runner.

### Bài 5 — Service account đăng nhập vào giao diện

**Đề:** Tài khoản `svc-ops` thường dùng cho API, nhưng nhân viên cũng đăng nhập trực tiếp vào dashboard bằng tài khoản đó. Có nên miễn MFA vì tên bắt đầu bằng `svc`?

**Hướng giải:** Không. Cần tách công việc máy–máy sang identity chuyên dụng và dùng **tài khoản cá nhân có MFA** cho truy cập tương tác, tránh shared interactive account mất trách nhiệm cá nhân.

### Bài 6 — Token ngắn hạn bị lộ

**Đề:** Access token cho workload chỉ sống 10 phút nhưng kẻ tấn công kiểm soát container có quyền xin token mới. Chỉ giảm TTL có đủ không?

**Hướng giải:** Không. TTL chỉ giảm cửa sổ sử dụng token đã cấp; cần cô lập runtime, giới hạn quyền cấp token, thu hồi trust/identity khi cần và rà soát hoạt động đã diễn ra.

### Bài 7 — Tài khoản khẩn cấp

**Đề:** IdP chính không sẵn sàng. Tổ chức muốn giữ password quản trị chung không có audit để đăng nhập khẩn cấp.

**Hướng giải:** Không nên. Thiết kế trước phương thức truy cập dự phòng độc lập, có kiểm soát và giám sát, giới hạn người sử dụng, kiểm tra định kỳ và rà soát sau mỗi lần kích hoạt.

### Bài 8 — Nhân viên nghỉ việc, bot còn chạy

**Đề:** Một bot đang dùng personal access token của người tạo nó, nhân viên ấy đã nghỉ việc.

**Hướng giải:** Chuyển bot sang machine/workload identity có owner theo nhóm và quyền được quản lý; thu hồi token cá nhân cũ, rà soát hành động của bot, thiết kế rotation và deprovisioning khi dự án kết thúc.

## 15. Checklist rà soát chính sách

- [ ] Đã **phân loại chủ thể**: con người, máy/workload hay thao tác kết hợp.
- [ ] Mọi truy cập tương tác nhạy cảm của **người dùng** có MFA phù hợp; ưu tiên chống phishing theo rủi ro.
- [ ] Không cho phép account chung hoặc service account là đường vòng để người đăng nhập tránh MFA.
- [ ] Job không tương tác dùng **machine identity riêng**, không giữ password/OTP/session của nhân viên.
- [ ] Các token, khóa, chứng chỉ có **owner, mục đích, môi trường và vòng đời** xác định.
- [ ] Bên nhận kiểm tra đúng danh tính, chữ ký/trust, audience, subject, thời hạn và scope theo cơ chế sử dụng.
- [ ] Ưu tiên **credential ngắn hạn**, quyền tối thiểu và ràng buộc với môi trường thực thi.
- [ ] Secret tĩnh nếu còn phải được quản lý tập trung, hạn chế lộ và có lộ trình loại bỏ.
- [ ] Không dùng một credential máy cho nhiều workload hoặc tất cả môi trường nếu có thể tách.
- [ ] CI/deployment có kiểm soát **người phê duyệt** và **workload thực thi** riêng, audit liên kết được hai bên.
- [ ] Chính sách cấp/gỡ quyền, thêm thiết bị và recovery được rà soát theo rủi ro.
- [ ] Có khả năng **thu hồi trust/credential, giám sát token đã cấp** và kiểm tra runtime khi nghi sự cố.
- [ ] Tài khoản khẩn cấp có quy trình bảo quản, thử nghiệm, cảnh báo và rà soát riêng.
- [ ] Các ngoại lệ có phạm vi, chủ sở hữu, ngày rà soát và kế hoạch thay thế.

## 16. Tài liệu chính thức và hướng học tiếp

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator, MFA, vòng đời và mức bảo đảm của **định danh người dùng**.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): kiểm tra liên tục danh tính, ngữ cảnh và quyền truy cập, không mặc định tin cậy mạng nội bộ.
- [OAuth 2.0 — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749): mô hình authorization và **client credentials grant** cho ứng dụng xác thực nhân danh chính nó.
- [OAuth 2.0 Mutual-TLS Client Authentication — RFC 8705](https://www.rfc-editor.org/rfc/rfc8705): xác thực client bằng chứng chỉ và cơ chế token ràng buộc chứng chỉ khi được triển khai.
- [OAuth 2.0 Token Exchange — RFC 8693](https://www.rfc-editor.org/rfc/rfc8693): cơ sở cho một số thiết kế trao đổi token và ủy quyền theo ngữ cảnh.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): nhận dạng, ID token và thông tin claims; không coi mọi ID token là access token.
- [SPIFFE — Workload Identity](https://spiffe.io/docs/latest/spiffe-about/overview/): mô hình danh tính workload và tài liệu tham khảo về chứng thực giữa dịch vụ.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): cấp phát, bảo vệ, luân chuyển, thu hồi secrets.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn phương pháp MFA, recovery và quản lý người dùng.

**Kết luận:** Ranh giới hợp lý không phải “tài khoản nào cũng nhập OTP”, mà là **người dùng xác thực bằng MFA phù hợp, còn workload chứng minh danh tính máy bằng cơ chế chuyên dụng**. Khi người dùng phê duyệt và máy thực thi, phải xác thực và phân quyền **cả hai** tại đúng điểm tin cậy. Kết hợp chính sách đó với credential ngắn hạn, cấp quyền tối thiểu, audit và thu hồi sẽ giúp tự động hóa vận hành mà không tạo đường vòng làm suy yếu MFA.
