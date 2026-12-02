# Khôi phục khi mất điện thoại, khóa bảo mật hoặc toàn bộ yếu tố

## 1. Tình huống: mất thiết bị không được biến thành mất bảo mật

Một người dùng có mật khẩu, ứng dụng TOTP và thông báo push trên điện thoại. Điện thoại bị mất khi đi công tác. Người đó không còn nhận được mã SMS, cũng không mở được ứng dụng xác thực. Một nhân viên khác làm mất khóa bảo mật FIDO2, nhưng vẫn giữ **khóa dự phòng đã đăng ký**. Tài khoản quản trị của người thứ ba lại mất **tất cả** phương thức đủ mức bảo đảm.

Ba tình huống này không thể xử lý bằng cùng một nút **“Tắt MFA để đăng nhập”**. Người còn authenticator phù hợp có thể xác thực bằng phương thức đã đăng ký. Người mất toàn bộ yếu tố phải trải qua **khôi phục tài khoản (account recovery)**. Nếu có dấu hiệu trộm cắp hoặc lộ bí mật, hệ thống còn phải **đình chỉ hoặc thu hồi authenticator và phiên** nhằm bảo vệ tài khoản trước khi cấp thiết bị mới.

Bài học thuộc chương **Khôi phục quyền truy cập** trong chủ đề **Xác thực đa yếu tố (MFA)**, giúp hiểu bản chất xác thực, quyền kiểm soát thiết bị và các yếu tố liên quan. Đây là **kiến thức an ninh xác thực nói chung**, không liên quan một ngôn ngữ lập trình hay sản phẩm cụ thể.

**Sau bài học, bạn có thể:**

- Phân loại trường hợp mất điện thoại, mất khóa vật lý, mất toàn bộ authenticator và chỉ mất kết nối dịch vụ.
- Chọn đúng giữa **authenticator dự phòng**, **đình chỉ yếu tố bị mất** và **account recovery**.
- Hiểu bốn lớp phương pháp khôi phục cùng yêu cầu IAL/AAL của NIST SP 800-63B-4.
- Thiết kế quy trình helpdesk không bị lợi dụng để gỡ MFA, thay email hoặc gắn thiết bị của kẻ tấn công.
- Lập runbook thu hồi khóa, kiểm tra phiên, thông báo, đăng ký lại và diễn tập với người dùng có điều kiện khác nhau.

## 2. Chẩn đoán trước: mất gì và còn kiểm soát được gì?

“Không đăng nhập được” chỉ là **triệu chứng**. Việc đầu tiên là xác định thứ gì bị mất hoặc lỗi, có còn dấu hiệu kiểm soát nào không và có nghi ngờ tấn công không.

| Tình trạng | Câu hỏi cần làm rõ | Loại xử lý có khả năng phù hợp |
|---|---|---|
| **Điện thoại mất/hỏng** | Các phương thức SMS, push, TOTP, passkey có cùng nằm trên điện thoại không? Còn thiết bị/khóa dự phòng không? | Dùng authenticator còn lại đủ mức; thu hồi thành phần trên thiết bị mất; nếu không còn thì recovery |
| **Mất khóa FIDO2** | Có khóa thứ hai, passkey hoặc authenticator khác đã gắn và được chính sách cho phép không? | Xác thực bằng backup đủ mức, thu hồi credential của khóa mất, gắn khóa mới |
| **Mất tất cả yếu tố đủ mức** | Còn saved recovery code, recovery contact, kênh recovery được xác minh hoặc điều kiện identity proofing không? | Quy trình **account recovery** có kiểm soát |
| **Quên mật khẩu nhưng còn authenticator khác** | Có thể xác thực ở mức cần để thay mật khẩu không? | **Gắn/thay authenticator** theo quy định, không nhất thiết là account recovery |
| **Chỉ không nhận SMS/push** | Authenticator vẫn còn nhưng mất sóng, hết pin, nhà cung cấp thông báo lỗi hay IdP ngừng hoạt động? | Khắc phục kênh hoặc dùng phương thức khác đã đăng ký, không vội thu hồi yếu tố |
| **Có dấu hiệu bị chiếm** | Thấy thông báo MFA lạ, SIM swap, email đổi bất thường, authenticator mới không nhận ra? | Ưu tiên bảo vệ tài khoản, phiên và yếu tố bị nghi lộ; điều tra trước khi cấp lại |

Không yêu cầu người dùng cung cấp **mật khẩu, OTP, seed TOTP, PIN khóa bảo mật, recovery code hay session token** cho nhân viên hỗ trợ. Cũng không gửi liên kết đăng nhập bất ngờ để người dùng “thử xác minh”; hãy dùng giao diện và kênh hỗ trợ tin cậy.

### 2.1. Báo mất không có nghĩa được cấp lại quyền ngay

Theo **NIST SP 800-63B-4 (2025)**, việc **báo mất/đánh cắp/hỏng/compromise** có thể dùng một phương thức báo cáo riêng, nhẹ hơn việc khôi phục quyền đầy đủ; chuẩn cho phép một yếu tố trong các phương án nhất định để **báo sự cố** và đình chỉ authenticator. Điều đó **không có nghĩa** người vừa báo mất được đăng nhập ngay vào tài nguyên AAL2/AAL3.

Hệ thống nên hỗ trợ **đình chỉ/thu hồi nhanh** khi nghi yếu tố bị đánh cắp, nhưng chỉ cho phép **gắn yếu tố mới hoặc phục hồi quyền truy cập** sau khi vượt qua mức xác minh tương ứng. Việc tách hai quyết định giúp tránh tình trạng trì hoãn khóa thiết bị nguy hiểm chỉ vì người dùng chưa đủ bằng chứng để khôi phục.

## 3. Sơ đồ quyết định từ sự cố đến khôi phục

```mermaid
flowchart TD
  A[Người dùng không hoàn tất MFA] --> B{Có dấu hiệu mất cắp / compromise?}
  B -->|Có| C[Ưu tiên đình chỉ yếu tố nghi mất, đánh giá phiên và cảnh báo]
  B -->|Không| D[Kiểm tra kênh, thiết bị, verifier và chính sách]
  C --> D
  D --> E{Verifier / IdP còn hoạt động?}
  E -->|Không| F[Kế hoạch xử lý gián đoạn dịch vụ, không bỏ MFA]
  E -->|Có| G{Còn authenticator đã gắn và đủ AAL?}
  G -->|Có| H[Đăng nhập bằng backup hợp lệ]
  G -->|Không| I[Account recovery riêng]
  I --> J{Đủ bằng chứng theo IAL / AAL?}
  J -->|Không| K[Chưa khôi phục quyền; hướng dẫn hỗ trợ và điều tra]
  J -->|Có| L[Gắn authenticator mới bằng quy trình an toàn]
  H --> L
  L --> M[Thu hồi yếu tố cũ khi cần, xử lý phiên, thông báo và audit]
```

Tại nhánh **backup**, có thể không cần account recovery vì người dùng **đã tự xác thực được**. Tại nhánh **recovery**, không tuyên bố một mã recovery đã hoàn thành một lần MFA bình thường ở AAL cao; nó là bằng chứng cho **quy trình phục hồi**, sau đó mới gắn authenticator để sử dụng lâu dài.

## 4. Khôi phục khi mất điện thoại

Điện thoại thường tập trung nhiều chức năng: nhận SMS, app TOTP, app push, passkey, email recovery và công cụ quản lý mật khẩu. Khi điện thoại bị mất, hãy phân biệt các yếu tố đó thay vì giả định mọi thứ tự biến mất hoặc tự đồng bộ an toàn.

| Phương thức trên điện thoại | Điều xảy ra khi mất điện thoại | Cần kiểm tra trước khi khôi phục |
|---|---|---|
| **SMS/voice OTP** | Không còn nhận mã ở số/SIM cũ; có nguy cơ SIM swap hoặc chuyển số trái phép | Quyền kiểm soát số, thay SIM của nhà mạng, phương thức dự phòng đã đăng ký và rủi ro PSTN |
| **TOTP app** | Không có mã nếu seed chỉ ở thiết bị mất | Có backup/di chuyển seed qua cơ chế được tổ chức cho phép hay không; nếu nghi lộ seed phải tạo seed mới |
| **Push app** | Không nhận được hoặc không thể chấp thuận yêu cầu trên thiết bị cũ | Trạng thái đăng ký, các thiết bị đã gắn và lịch sử phê duyệt bất thường |
| **Passkey gắn thiết bị** | Private key có thể không còn truy cập được nếu mất thiết bị | Có credential khác đã đăng ký hoặc passkey đồng bộ hợp lệ trên thiết bị còn lại không |
| **Passkey đồng bộ** | Có thể dùng từ thiết bị khác được phép trong cùng hệ sinh thái | Rủi ro **tài khoản đồng bộ/recovery của nhà cung cấp** bị chiếm, yêu cầu user verification và AAL |
| **Email và recovery code cùng lưu trên điện thoại** | Kẻ lấy thiết bị có thể có thêm đường truy cập hoặc người dùng mất cả phương tiện dự phòng | Khóa màn hình, trạng thái phiên email, nơi lưu mã, khả năng truy xuất dữ liệu trên thiết bị mất |

### 4.1. Khi còn phương thức độc lập

Người dùng đã đăng ký khóa bảo mật ở nhà, passkey trên máy tính khác hoặc token OTP ngoài điện thoại. Quy trình hợp lý là:

1. **Không dùng đường reset yếu ngay.** Kiểm tra authenticator dự phòng còn hợp lệ và được dùng cho quyền/AAL yêu cầu.
2. Xác thực bằng phương thức đó trên **địa chỉ dịch vụ tin cậy**; nếu tài khoản có đặc quyền, không hạ xuống SMS/email khi chính sách yêu cầu chống phishing.
3. Kiểm tra danh sách authenticator, **đình chỉ/thu hồi các credential gắn với điện thoại bị mất** khi có nguy cơ bị chiếm.
4. Đăng ký thiết bị/authenticator mới, xác minh thử thách đầu tiên, lưu sự kiện và nhận thông báo độc lập.
5. Kiểm tra phiên đáng ngờ, kênh recovery và thông tin liên hệ; thu hồi session/token khi có nguy cơ compromise.

**Khóa điện thoại từ xa hoặc xóa dữ liệu từ xa** có thể giảm rủi ro, nhưng **không thay thế việc thu hồi credential và phiên tại dịch vụ**. Tương tự, việc thay SIM không tự khiến các passkey, seed TOTP hoặc cookie cũ mất hiệu lực.

### 4.2. Khi mọi lựa chọn nằm trên cùng điện thoại

Mật khẩu + SMS + TOTP + push trên cùng một máy tạo ra **nhiều cơ chế nhưng một điểm lỗi vật lý chung**. Nếu không còn backup được chấp nhận, người dùng phải vào **account recovery**. Không nên ép họ khôi phục email hoặc chuyển SIM trước rồi tự cho rằng như vậy đã khôi phục AAL2.

**Điểm phòng ngừa:** tại lúc đăng ký MFA, khuyến khích người dùng giữ thêm **authenticator thứ hai có đường phụ thuộc khác** (ví dụ khóa FIDO2 được cất an toàn) và phương án recovery được chuẩn bị trước. Hai thiết bị dùng chung tài khoản đồng bộ vẫn có thể chia sẻ một điểm lỗi ở hệ sinh thái cloud.

## 5. Khôi phục khi mất khóa bảo mật FIDO2/WebAuthn

Khóa bảo mật FIDO2 có thể chứa private key được dùng để chứng minh quyền kiểm soát một credential; khi sử dụng với WebAuthn đúng cách, xác thực được ràng buộc với bên xác minh, khác với mã OTP nhập tay.

### 5.1. Còn khóa/passkey dự phòng đã đăng ký

Ví dụ, nhân viên dùng khóa A hằng ngày, khóa B được cất trong tủ an toàn và **đã đăng ký với cùng tài khoản**. Khi mất A, có thể dùng B để xác thực **nếu B đáp ứng chính sách hiện hành**. Sau đó thu hồi credential của A, đăng ký khóa thay thế và thử đăng nhập.

Không thể chỉ **mua khóa mới** rồi mang đến đăng nhập ngay: khóa mới chưa có public-key credential được gắn với tài khoản. Việc gắn mới là **sự kiện nhạy cảm** và cần xác thực theo yêu cầu binding, thông báo độc lập và quản lý vòng đời.

### 5.2. Mất khóa duy nhất

Nếu tài khoản không còn authenticator nào đủ yêu cầu, đây là trường hợp **recovery**, không phải cơ hội chuyển mặc định từ FIDO2 sang mã email/SMS để hưởng toàn bộ quyền. Với tài khoản **AAL3 hoặc có chính sách bắt buộc phishing-resistant**, phương thức fallback vào cùng tài nguyên phải được đánh giá đặc biệt cẩn thận để tránh **downgrade**.

Nếu chỉ là khóa vật lý bị thất lạc mà không có bằng chứng lấy cắp private key, vẫn nên **coi yếu tố bị mất có khả năng compromise** theo hướng dẫn NIST và đình chỉ/thu hồi. **Một PIN trên khóa không đủ để trì hoãn vô thời hạn việc thu hồi**. Đồng thời, nếu khóa dùng cho nhiều dịch vụ, việc thu hồi credential cần xem **từng dịch vụ/RP liên quan**; thao tác ở một dịch vụ không nhất thiết vô hiệu hóa mọi credential ở nơi khác.

### 5.3. Tránh nhầm device-bound key với passkey đồng bộ

Một passkey được **đồng bộ** có thể tồn tại trên thiết bị khác, nên mất một điện thoại chưa chắc là mất mọi credential. Tuy nhiên, mất quyền tài khoản đồng bộ hoặc kênh recovery của nhà cung cấp có thể ảnh hưởng nhiều bản sao. Ngược lại, credential **device-bound** thường không có bản sao có thể chuyển sang khóa mới. Cần hỏi **credential nào còn được đăng ký và có thể sử dụng**, không chỉ hỏi người dùng còn nhìn thấy biểu tượng passkey hay không.

## 6. Khi mất toàn bộ yếu tố: đây là account recovery

**Account recovery** là quá trình phục hồi quyền kiểm soát khi người dùng không còn authenticator cần thiết để xác thực ở **mức AAL mong muốn**. Theo **NIST SP 800-63B-4 (2025)**, recovery là quy trình riêng so với đăng nhập hằng ngày; có thể gồm bằng chứng chuẩn bị trước, người liên hệ đáng tin hoặc xác minh lại danh tính. Sau khi hoàn tất mới **gắn một hay nhiều authenticator mới**. Mỗi sự kiện recovery phải được **thông báo** để chủ tài khoản có thể phát hiện việc khôi phục trái phép.

NIST ghi nhận **bốn lớp phương thức chính**:

| Phương thức | Cơ chế | Điểm cần kiểm soát |
|---|---|---|
| **Saved recovery code** | Mã ngẫu nhiên người dùng nhận trước và tự cất giữ an toàn | Bí mật dài hạn, hash khi lưu tại dịch vụ, giới hạn thử, chỉ dùng một lần |
| **Issued recovery code** | Mã được cấp khi cần và gửi tới một địa chỉ recovery **đã đăng ký/xác minh** | Quyền kiểm soát kênh, thời hạn hiệu lực, chống đoán mã, không tự là MFA login |
| **Recovery contact** | Người liên hệ đã được chỉ định trước nhận mã theo quy trình và chuyển cho chủ tài khoản | Mạo danh, cấu kết, số liên hệ đã đổi, cách quản lý liên hệ |
| **Repeated identity proofing** | Lặp một phần xác minh danh tính đã thực hiện trước đó | Chỉ phù hợp khi tài khoản **đã được identity-proofing**; phải đối chiếu danh tính với hồ sơ ban đầu |

NIST cho phép CSP thiết kế thêm phương án ứng dụng cụ thể (ví dụ tương tác với nhân viên hỗ trợ), nhưng **phải đánh giá rủi ro và ghi tài liệu**. Việc một tổ chức dùng NIST làm tham chiếu không có nghĩa mọi sản phẩm phải triển khai cả bốn phương thức; phải xác định **tập phương thức và tổ hợp đủ yêu cầu** cho loại tài khoản đang phục hồi.

### 6.1. Mã lưu sẵn khác mã vừa gửi qua email/SMS

| Đặc tính NIST 2025 | Saved recovery code | Issued recovery code |
|---|---|---|
| Nguồn tạo mã | Bộ sinh ngẫu nhiên được phê duyệt, **ít nhất 64 bit** | Bộ sinh ngẫu nhiên được phê duyệt, **ít nhất sáu chữ số thập phân hoặc tương đương** |
| Cách người dùng nhận | Được cấp trước, lưu ngoại tuyến tại nơi an toàn | Được gửi khi cần tới địa chỉ recovery đã đăng ký/xác minh |
| Lưu/xác minh | Dịch vụ lưu **hash một chiều** và giới hạn lượt thử | Giới hạn lượt thử, hiệu lực theo kênh, bảo vệ trạng thái mã |
| Sau khi sử dụng | **Vô hiệu hóa mã cũ và cấp mã lưu sẵn mới** | Không được dùng như credential vô thời hạn; thực thi đúng hạn và quy trình recovery |
| Thời hạn | Quản lý theo vòng đời và chính sách, không phải OTP vài giây | **SMS/voice tối đa 10 phút**, **email tối đa 24 giờ**; thư bưu chính có mốc riêng |

Một saved recovery code có 64 bit ngẫu nhiên **không đồng nghĩa** gõ 64 chữ số. Độ mạnh được đo bằng **entropy nguồn ngẫu nhiên**; cách biểu diễn có thể là chuỗi có thể in, mã QR hoặc dạng khác. Không tự phát hành chuỗi dễ đoán như ngày sinh, mã nhân viên hay câu trả lời cho câu hỏi bảo mật.

**Lưu ý về email:** NIST **không cho dùng email như out-of-band authenticator cho đăng nhập** theo SP 800-63B-4, nhưng **mã khôi phục được cấp qua email** là một quy trình riêng được chuẩn mô tả. Được phép dùng email cho một bước recovery **không đồng nghĩa** một mã email đơn lẻ đủ phục hồi mọi tài khoản AAL2/AAL3.

### 6.2. Khôi phục theo AAL và IAL: không áp một công thức cho mọi người

**AAL** (*Authentication Assurance Level*) nói về mức bảo đảm xác thực; **IAL** (*Identity Assurance Level*) nói về mức bảo đảm đã xác minh danh tính. Yêu cầu recovery NIST phụ thuộc **AAL tối đa của tài khoản** và **IAL nếu đã có identity proofing**, không chỉ mức AAL cuối cùng được người dùng sử dụng.

| Loại tài khoản theo NIST 2025 | Yêu cầu recovery cần biết |
|---|---|
| **Chưa identity-proofing** | Không thể lấy *repeated identity proofing* làm đường có sẵn; cần saved/issued recovery code hoặc recovery contact theo quy định |
| **AAL tối đa là AAL2** | Phải dùng **(1)** hai recovery code từ **hai phương pháp khác nhau** trong nhóm saved/issued/contact; **hoặc (2)** một recovery code cộng một **single-factor authenticator còn được gắn**; **hoặc (3)** lặp identity proofing khi tài khoản đã proofing |
| **Có thể xác thực AAL3, đã proofing ở IAL1 hoặc IAL2** | Yêu cầu recovery **giống AAL2** theo quy định NIST hiện hành |
| **Có thể xác thực AAL3, đã proofing ở IAL3** | NIST yêu cầu **so khớp sinh trắc thành công** với đặc trưng đã thu trong lần identity proofing **trực tiếp có người giám sát tại chỗ** ban đầu; có thể còn cần xuất trình bằng chứng đã dùng |

**Không tự suy rằng mọi tài khoản AAL3 bắt buộc dùng sinh trắc**. Quy định so khớp đặc biệt ở dòng cuối áp dụng cho trường hợp **AAL3 kết hợp IAL3** được mô tả trong NIST. Khi tổ chức sử dụng khung khác hoặc có yêu cầu bảo vệ dữ liệu sinh trắc, phải đối chiếu nghĩa vụ pháp lý, chính sách và chuẩn áp dụng; không tự thu thập sinh trắc chỉ vì người dùng quên khóa.

**Ví dụ:** tài khoản AAL2 có saved code và một issued code gửi tới địa chỉ recovery đã đăng ký có thể thỏa nhánh **hai phương pháp khác nhau**, nếu toàn bộ điều kiện từng phương thức được đáp ứng. **Hai mã cùng được gửi qua email** không phải hai phương pháp độc lập chỉ vì chúng có hai giá trị. Nếu người dùng còn một single-factor authenticator đã gắn, một recovery code có thể đi cùng authenticator đó theo nhánh riêng. Đây là quy định phục hồi **tài khoản**, không phải lời tuyên bố rằng từng mã đã đạt AAL2 cho phiên đăng nhập.

## 7. Quy trình recovery an toàn từ yêu cầu đến tái đăng ký

```mermaid
sequenceDiagram
  participant U as Người yêu cầu
  participant C as Dịch vụ / CSP
  participant R as Phương thức recovery
  participant N as Kênh thông báo độc lập
  U->>C: Báo mất toàn bộ authenticator cần thiết
  C->>C: Kiểm tra tài khoản, rủi ro và phương pháp đủ IAL/AAL
  C->>R: Phát hành/kiểm chứng bằng chứng recovery theo chính sách
  R-->>C: Kết quả đủ phương pháp, còn hạn, chưa dùng
  C->>C: Xác minh tổ hợp; hạn chế thử và chống dùng lại
  C-->>U: Cho phép bắt đầu binding authenticator mới có kiểm soát
  U->>C: Gắn authenticator mới qua giao thức được bảo vệ
  C->>C: Kiểm tra proof of possession và cập nhật ràng buộc
  C-->>N: Gửi thông báo recovery và thay authenticator
  C-->>U: Hướng dẫn kiểm tra phiên, thiết bị, liên hệ dự phòng
```

Quy trình chi tiết nên đi theo các bước:

1. **Tiếp nhận yêu cầu qua kênh tin cậy.** Không dựa chỉ vào địa chỉ người gửi, caller ID, ảnh giấy tờ không kiểm chứng hoặc cảm giác cấp bách của người gọi.
2. **Phân loại mức AAL/IAL tối đa và nguy cơ chiếm quyền.** Kiểm tra có yêu cầu đổi email, SIM swap, push lạ hoặc thao tác cấp quyền gần đây không.
3. **Chọn phương pháp recovery đủ điều kiện.** Chỉ nhận những bằng chứng đã đăng ký hoặc phương pháp identity proofing đúng mức; không thay đổi yêu cầu để phù hợp thứ người gọi tình cờ có.
4. **Kiểm tra bằng chứng đúng tài khoản, còn hạn, chưa dùng, đủ tổ hợp.** Giới hạn số lần thử, không hiển thị mã trong log/hỗ trợ, không cho một mã hoàn tất nhiều yêu cầu.
5. **Chốt kết quả recovery và mở quy trình binding.** Việc khôi phục chỉ nhằm thiết lập lại quyền kiểm soát; không tự cấp toàn bộ quyền đặc biệt dựa trên một ticket trợ giúp.
6. **Gắn authenticator mới và xác minh sử dụng.** Kiểm tra khóa/WebAuthn, app TOTP hoặc thiết bị theo chính sách, xác nhận đúng tài khoản và thử đăng nhập thực sự.
7. **Đình chỉ/thu hồi authenticator bị mất, xử lý phiên và token.** Nếu nghi bị chiếm, thu hồi phiên cũ, link reset và trạng thái có nguy cơ bị lạm dụng; đối chiếu quyền hiệu lực.
8. **Gửi thông báo và audit.** Cảnh báo trên các kênh thông báo hợp lệ, hướng dẫn báo cáo nếu sự kiện không do chủ tài khoản thực hiện.

**Không tự động đăng nhập bằng quyền đầy đủ chỉ sau khi đổi mật khẩu.** Theo hướng dẫn OWASP, quy trình đặt lại mật khẩu không nên tự đăng nhập người dùng; sau recovery, cần kiểm soát session và credential cũ để kẻ xấu không tiếp tục sử dụng quyền đã chiếm.

## 8. Helpdesk: điểm dễ bị lừa nhất khi người dùng mất mọi yếu tố

Kẻ tấn công có thể cố tình tạo áp lực: *“Tôi là quản trị viên, đã mất điện thoại, hãy gỡ MFA ngay vì hệ thống đang lỗi.”* Một quy trình hỗ trợ dễ dãi biến thao tác **đổi yếu tố xác thực** thành đường tắt chiếm tài khoản.

| Mánh khóe hoặc sai sót | Vì sao nguy hiểm | Kiểm soát phù hợp |
|---|---|---|
| Người gọi biết họ tên, ngày sinh, mã nhân viên | Dữ liệu có thể đã lộ, không chứng minh kiểm soát yếu tố | Sử dụng bằng chứng recovery/identity proofing được phê duyệt |
| Email từ địa chỉ quen thuộc yêu cầu đổi MFA | Email có thể bị chiếm hoặc giả mạo | Không coi email đơn lẻ là lệnh cấp lại quyền cao |
| Tự xưng lãnh đạo/khẩn cấp | Tạo áp lực bỏ bước và làm sai quy trình | Quy trình ngoại lệ được phê duyệt, phân quyền và ghi audit |
| Helpdesk cấp ngay một passkey mới của người gọi | Kẻ xấu có authenticator đăng ký lâu dài | Kiểm chứng recovery **trước binding**, gửi thông báo độc lập |
| Nhân viên hỏi mã OTP/recovery code qua điện thoại | Có thể đánh cắp bí mật hoặc lưu trong ticket | Để người dùng nhập trực tiếp qua giao diện tin cậy; log kết quả, không log mã |
| Thay địa chỉ recovery trước khi xác minh | Chuyển kênh nhận mã về kẻ tấn công | Bảo vệ đổi địa chỉ bằng xác thực tương ứng và cảnh báo liên hệ cũ |

Đối với tài khoản đặc quyền, nên cân nhắc **phê duyệt nhiều người, giới hạn thời gian, giám sát và xác minh tăng cường** theo đánh giá rủi ro. Các kiểm soát này là **biện pháp bổ sung**, không được tuyên bố thay cho yêu cầu recovery cụ thể của chuẩn đang áp dụng.

### 8.1. Mô hình trạng thái riêng cho recovery

```text
NORMAL_AUTH          : Người dùng có authenticator hợp lệ.
LOSS_REPORTED        : Yếu tố nghi mất đã được báo; cần đình chỉ khi phù hợp.
RECOVERY_PENDING     : Đang kiểm tra đủ bằng chứng recovery; CHƯA cấp quyền.
RECOVERY_VERIFIED    : Đủ điều kiện bắt đầu gắn authenticator mới.
AUTHENTICATOR_BOUND  : Đã kiểm chứng authenticator mới, cập nhật vòng đời.
RECOVERY_CLOSED      : Thông báo, xử lý phiên cũ, audit và theo dõi bất thường.

Không được chuyển từ RECOVERY_PENDING thẳng sang full admin session
chỉ vì người dùng gửi email hoặc nhân viên hỗ trợ bấm phê duyệt.
```

Tên trạng thái chỉ là ví dụ thiết kế, không phải field bắt buộc của NIST. Các chuyển trạng thái phải có **điều kiện kiểm tra ở phía hệ thống**, không tin cờ `recovered=true` hoặc `mfa_disabled=true` do client tự gửi.

## 9. Thu hồi authenticator, phiên và token sau sự cố

Sau khi có bằng chứng mất thiết bị hoặc chiếm quyền, mục tiêu không chỉ là **đăng nhập lại được** mà còn phải bảo đảm **kẻ tấn công không tiếp tục truy cập**.

| Đối tượng | Cần xử lý gì? | Vì sao? |
|---|---|---|
| **Authenticator mất/compromise** | Đình chỉ hoặc vô hiệu hóa credential gắn với tài khoản | Ngăn khóa/token/seed cũ tạo bằng chứng mới |
| **OTP seed bị nghi sao chép** | Tạo seed mới, hủy seed cũ; không chỉ chuyển app sang điện thoại mới | Bản sao bị lộ vẫn tạo được OTP hợp lệ |
| **Khóa WebAuthn** | Thu hồi credential ID/public key tương ứng trên các dịch vụ liên quan | Xóa khóa khỏi thiết bị không tự thu hồi credential phía RP |
| **Session cookie, access/refresh token** | Kiểm tra phiên lạ, thu hồi/giảm thời hạn theo nguy cơ và năng lực hệ thống | Kẻ xấu có thể giữ phiên đã lập dù MFA cũ bị xóa |
| **Recovery code/link đang chờ** | Vô hiệu hóa sau dùng và các mã/đường cũ có nguy cơ bị lợi dụng | Ngăn tái khôi phục trái phép |
| **Liên hệ recovery và quyền** | Kiểm tra email, số, người liên hệ, role, thiết bị được tin cậy | Phát hiện thay đổi do kẻ đã chiếm tài khoản thực hiện |

**Đình chỉ** có thể tạm thời và đảo ngược được theo quy trình; **thu hồi/vô hiệu hóa** làm credential không còn dùng để xác thực. Nếu người dùng tìm lại điện thoại, không tự bật lại authenticator đã bị xác định compromise chỉ vì máy vẫn bật được. Cần xác minh lại quyền kiểm soát và đánh giá rủi ro trước khi quyết định.

### 9.1. Account recovery phải có thông báo độc lập

NIST 2025 yêu cầu sự kiện recovery phải tạo thông báo cho chủ tài khoản hoặc người được chỉ định. CSP phải hỗ trợ **ít nhất hai địa chỉ thông báo** trên mỗi tài khoản; thông báo được gửi theo quy tắc của chuẩn, bao gồm những điều kiện đặc biệt về **địa chỉ bưu chính đối với recovery AAL3**. Nếu chỉ có một kênh thông báo trùng kênh nhận recovery code, có rủi ro người dùng không nhận được cảnh báo độc lập — NIST quy định gửi thư bưu chính trong những tình huống nhất định.

Thông báo nên nêu loại thay đổi, thời gian, hành động cần làm khi **không phải do chủ tài khoản khởi tạo** và thông tin liên hệ tin cậy. Không gửi recovery code, seed, session secret hoặc dữ liệu riêng quá mức qua kênh thông báo.

## 10. Khả dụng và khả năng tiếp cận khi khôi phục

Một quy trình khôi phục chỉ hữu ích nếu người dùng hợp pháp **thực sự thực hiện được**. Những người không có smartphone, không thể dùng sinh trắc, gặp khó khăn khi chép mã hoặc không tiếp cận được kênh hỗ trợ phải có lựa chọn phù hợp mà **không cần hạ mức xác minh một cách tùy tiện**.

| Rào cản | Hướng cải thiện |
|---|---|
| Không có smartphone hoặc điện thoại đã mất | Chuẩn bị authenticator dự phòng ngoài điện thoại, recovery code lưu an toàn, kênh liên hệ độc lập |
| Không nghe được mã thoại | Cung cấp phương thức không phụ thuộc nghe âm thanh theo chính sách |
| Khó nhập mã ngắn trong thời gian giới hạn | Hỗ trợ copy/paste, autofill, bàn phím, screen reader và hướng dẫn rõ ràng; vẫn giữ hạn mã đúng chuẩn |
| Không thể dùng một cơ chế sinh trắc | Với **đăng nhập**, cân nhắc PIN/activation secret hoặc authenticator khác đủ mức; **recovery IAL3/AAL3 theo NIST** có yêu cầu riêng cần đánh giá đúng phạm vi và nghĩa vụ |
| Không thể đến điểm hỗ trợ trực tiếp | Chọn phương pháp recovery phù hợp tài khoản và mức bảo đảm, hỗ trợ từ xa khi chuẩn/chính sách cho phép |
| Mất mọi thiết bị khi đi công tác | Có hướng dẫn liên hệ hỗ trợ chính thức, xác minh qua bằng chứng đã chuẩn bị trước và xử lý sự cố theo thời hạn phù hợp |

Đừng yêu cầu người dùng công khai tình trạng sức khỏe hoặc chia sẻ mẫu sinh trắc chỉ để được đưa sang một phương thức giao diện khác. Các kiểm thử theo **WCAG 2.2 Accessible Authentication** cần xem cả **đăng ký, đăng nhập, khôi phục và thông báo**, không chỉ ô nhập mật khẩu.

**Cân bằng đúng:** thời gian khôi phục có thể lâu hơn đăng nhập thường ngày nếu không còn bằng chứng tin cậy. Khả dụng không có nghĩa mọi trường hợp đều được cấp quyền ngay; phải có **quy trình rõ, công bằng, tiếp cận được và an toàn**.

## 11. Chuẩn bị trước sự cố để ít phải recovery

NIST khuyến khích người dùng duy trì **ít nhất hai cách xác thực riêng** và yêu cầu CSP cho phép gắn nhiều authenticator. Khi người dùng còn truy cập, việc chuẩn bị dự phòng thường dễ kiểm soát hơn xác minh lại sau khi mất mọi thứ.

Một danh sách chuẩn bị thực tế:

1. **Gắn phương thức dự phòng đủ AAL** và thử đăng nhập thành công bằng nó, không chỉ ghi nhận đã thêm thiết bị.
2. **Giảm điểm lỗi chung:** không cất khóa chính và khóa dự phòng trong cùng túi, không lưu mọi recovery code trên điện thoại dễ mất, không đặt toàn bộ passkey/seed dưới một tài khoản đồng bộ có recovery yếu.
3. **Cất saved recovery code đúng cách** nếu dịch vụ hỗ trợ; chọn nơi an toàn, riêng với thiết bị chính và dễ tìm khi cần; không chia sẻ với helpdesk.
4. **Duy trì địa chỉ recovery/thông báo còn kiểm soát được** và cập nhật bằng phiên xác thực phù hợp, không thay đổi qua yêu cầu không được kiểm chứng.
5. **Biết đường báo mất và hỗ trợ chính thức.** Cảnh giác với người gọi mạo danh đề nghị “nhập mã để vô hiệu hóa MFA”.
6. **Rà soát định kỳ** danh sách authenticator, phiên, thiết bị đã đăng ký và quyền; thu hồi cái không dùng hoặc không còn tin cậy.

**Hai phương thức dự phòng không nhất thiết độc lập:** SMS, TOTP và push cùng trên một điện thoại đều có thể cùng mất; hai passkey đồng bộ qua cùng tài khoản cloud có thể cùng chịu rủi ro ở hệ sinh thái đồng bộ. Khi chọn backup, đánh giá **điểm lỗi chung** chứ không chỉ số phương thức hiển thị trên màn hình.

## 12. Runbook cho đội hỗ trợ và vận hành

| Giai đoạn | Việc cần làm | Tiêu chí hoàn thành |
|---|---|---|
| **1. Tiếp nhận** | Xác định phạm vi sự cố, liên hệ qua kênh tin cậy, không thu bí mật qua ticket | Không làm lộ credential, có hồ sơ yêu cầu |
| **2. Bảo vệ** | Với nghi mất cắp/compromise: đình chỉ yếu tố, đánh giá phiên và sự kiện bất thường | Credential có nguy cơ không tiếp tục được lạm dụng |
| **3. Phân nhánh** | Có authenticator đã gắn đủ mức hay đã mất mọi yếu tố? | Chọn chính xác *backup authentication* hoặc *account recovery* |
| **4. Kiểm tra** | Xác định AAL tối đa, IAL, bằng chứng recovery được phép; áp dụng chống thử sai | Đáp ứng đúng tổ hợp yêu cầu trước khi gắn mới |
| **5. Cấp lại** | Binding authenticator mới, xác minh quyền kiểm soát, cấp quyền theo chính sách | Thiết bị mới hoạt động, không có đường vào trái phép |
| **6. Dọn trạng thái** | Thu hồi yếu tố mất, phiên/refresh token đáng ngờ, recovery link cũ, thay đổi trái phép | Không còn credential đã xác định nguy hiểm |
| **7. Thông báo** | Gửi cảnh báo và kênh phản hồi theo chính sách, lưu audit không chứa secret | Chủ tài khoản có khả năng phát hiện recovery giả |
| **8. Rà soát** | Kiểm tra nguyên nhân, thời gian xử lý, lỗi tiếp cận và giải pháp phòng ngừa | Giảm lặp sự cố và đường helpdesk yếu |

Nếu **IdP/verifier bị lỗi diện rộng**, việc app TOTP vẫn hiển thị mã hoặc khóa FIDO còn nguyên **không giúp dịch vụ từ xa xác minh hoặc cấp phiên khi verifier không hoạt động**. Đây là **incident hạ tầng xác thực**, cần kế hoạch khôi phục dịch vụ và quyền khẩn cấp được kiểm soát; không tự bỏ MFA trên diện rộng.

## 13. Ma trận kiểm thử phục hồi an toàn

Chỉ dùng **tài khoản thử nghiệm và môi trường được phép**. Các phép thử nhằm chứng minh quy trình không vô tình trở thành đường chiếm tài khoản.

| Ca thử | Kết quả mong đợi |
|---|---|
| Mất điện thoại nhưng còn khóa dự phòng đủ mức | Đăng nhập bằng khóa, thu hồi đúng yếu tố trên điện thoại, đăng ký lại an toàn |
| Mất khóa FIDO2 chính nhưng còn khóa phụ đủ mức | Dùng khóa phụ; không tự chuyển sang SMS yếu |
| Mất hết yếu tố, tài khoản AAL2 chỉ có **một mã email** | Không cho khôi phục bằng một mã email đơn độc theo nhánh AAL2 NIST |
| Recovery AAL2 bằng **saved code + issued code** đúng hai phương pháp | Chỉ thành công khi cả hai hợp lệ, đúng tài khoản, chưa dùng, còn điều kiện khác đạt |
| Recovery AAL2 có một recovery code + single-factor authenticator còn gắn | Xác minh đủ cả hai thành phần theo quy định |
| Tài khoản AAL3/IAL3 thiếu yêu cầu so khớp sinh trắc ban đầu | Không tuyên bố recovery đủ chuẩn theo NIST bằng mã email thay thế |
| Dùng lại saved recovery code đã thành công | Từ chối, mã cũ không dùng được; cấp mã mới theo quy định |
| Nhập sai issued code nhiều lần | Rate limit, không đoán vô hạn hoặc cấp quyền ngầm |
| Helpdesk đổi email recovery theo cuộc gọi không xác minh | Từ chối; không chuyển kênh nhận mã sang người gọi |
| Khôi phục xong nhưng session bị chiếm vẫn hoạt động | Phát hiện và thu hồi phiên/credential nguy hiểm theo policy |
| Người dùng không nhận một kênh thông báo | Có nhiều địa chỉ, quy tắc gửi cảnh báo và lối báo sự kiện giả |
| Hệ thống chấp nhận cờ `recovery_success=true` từ client | Phải từ chối; trạng thái recovery chỉ do server xác minh |
| Cùng một mã recovery gửi đồng thời hai request | Chỉ một lần dùng thành công theo chính sách; không có race tạo hai kết quả |

**Bằng chứng kiểm thử** nên ghi nhận loại phương pháp, quyết định, thời điểm và mã tham chiếu đã ẩn thông tin nhạy cảm; không lưu mã khôi phục thực, token phiên, seed hoặc số giấy tờ cá nhân trong báo cáo.

## 14. Tình huống phân tích

### Tình huống A — Điện thoại mất, vẫn còn khóa dự phòng

Người dùng mất smartphone chứa TOTP và push. Tài khoản đã có **khóa bảo mật thứ hai** đủ mức, được giữ ở nhà.

**Cách xử lý:** dùng khóa dự phòng để đăng nhập, kiểm tra phiên và các authenticator, thu hồi app/credential trên điện thoại mất, đăng ký thiết bị mới qua binding đúng quy trình và nhận thông báo. **Không cần chuyển thẳng sang account recovery** vì vẫn có phương thức xác thực phù hợp.

### Tình huống B — Khóa admin mất, bộ phận hỗ trợ muốn gửi OTP email

Quản trị viên dùng khóa FIDO2 đáp ứng chính sách chống phishing. Khóa duy nhất bị thất lạc; nhân viên hỗ trợ đề xuất gửi một mã email để mở toàn bộ quyền ngay.

**Rủi ro:** đường recovery yếu hơn đăng nhập chính; kẻ tấn công có thể cố tình chọn nó. **Cách xử lý:** đình chỉ/thu hồi khóa mất khi phù hợp, áp dụng đúng recovery theo **AAL tối đa/IAL** và yêu cầu nội bộ, gắn khóa mới đủ điều kiện rồi mới khôi phục quyền quản trị theo quy trình. **Không tuyên bố email code một mình đạt AAL3**.

### Tình huống C — Kẻ xấu chiếm email và làm giả báo mất

Một tài khoản có email recovery đã bị chiếm. Kẻ tấn công gửi yêu cầu thay MFA, biết số điện thoại và một số thông tin nhân sự của nạn nhân.

**Cách xử lý:** đừng tin email/caller ID như bằng chứng độc lập; không cho thay recovery address trước khi xác minh. Dùng các phương pháp đã được đăng ký từ trước và đủ tổ hợp recovery; thông báo qua các kênh liên hệ khác, theo dõi thay đổi authenticator và phiên.

### Tình huống D — Tài khoản bị chiếm trước khi chủ tài khoản báo mất

Người dùng tìm lại quyền vào tài khoản nhờ recovery, nhưng phát hiện có một passkey lạ, email recovery mới và phiên từ thiết bị không quen thuộc.

**Cách xử lý:** khôi phục không kết thúc ở bước đăng nhập lại. Kiểm tra toàn bộ **authenticator, recovery address, quyền, phiên và token**; thu hồi credential trái phép, vô hiệu hóa phiên nghi ngờ, ghi nhận sự cố, thông báo và tăng kiểm soát chống tái chiếm.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Điều đúng cần nhớ |
|---|---|
| “Quên điện thoại thì chỉ việc tắt MFA vài phút” | Cần backup đủ mức hoặc recovery theo chính sách; bypass là lỗ hổng |
| “Có SMS, TOTP, push nghĩa là có ba dự phòng độc lập” | Nếu cùng một điện thoại, cả ba có thể cùng mất |
| “Khóa FIDO2 mới mua dùng được ngay” | Credential phải được gắn và xác minh với đúng tài khoản trước khi dùng |
| “Mã email khôi phục là MFA AAL2/AAL3” | Recovery riêng; email không phải out-of-band authenticator login theo NIST 2025 |
| “Một recovery code đủ khôi phục mọi tài khoản” | Tổ hợp recovery phụ thuộc AAL tối đa và IAL, đặc biệt với AAL2/AAL3 |
| “AAL3 luôn bắt buộc sinh trắc khi recovery” | Quy định NIST đặc biệt về so khớp sinh trắc áp dụng cho AAL3 **kết hợp IAL3** |
| “Chỉ cần thay mật khẩu là an toàn” | Kẻ xấu có thể giữ phiên, passkey lạ hoặc kênh recovery đã bị thay |
| “Tìm lại điện thoại thì bật lại ngay” | Thiết bị/seed có thể đã bị xâm phạm; phải đánh giá trước khi tin cậy |
| “Đã báo mất thì phải được quyền admin ngay” | Báo mất để chặn yếu tố và khôi phục quyền là **hai quyết định khác nhau** |
| “Helpdesk biết tên nhân viên là xác thực được” | Dữ liệu cá nhân phổ biến không thay phương pháp recovery được bảo vệ |

## 16. Bài tập tự đánh giá

### Bài 1 — Chọn giữa backup và recovery

Nhân viên mất điện thoại chứa TOTP/push, nhưng có một khóa FIDO2 đã đăng ký và còn hoạt động. Đây là **account recovery** hay xác thực bằng **authenticator dự phòng**? Cần làm gì sau khi truy cập lại?

**Đáp án định hướng:** dùng backup đủ mức; thu hồi yếu tố gắn với điện thoại bị mất, đăng ký thiết bị mới đúng quy trình, kiểm tra phiên và kênh recovery. Không cần kích hoạt recovery nếu người dùng vẫn xác thực được theo chính sách.

### Bài 2 — Vì sao hai mã email không đủ cho AAL2?

Một tài khoản có AAL tối đa là AAL2, không còn authenticator. Helpdesk gửi hai mã qua cùng một địa chỉ email và gọi đó là “hai yếu tố khôi phục”. Hãy đối chiếu yêu cầu NIST.

**Đáp án:** nhánh recovery AAL2 dùng **hai mã từ hai phương pháp khác nhau**, hoặc một mã cộng một single-factor authenticator vẫn gắn, hoặc reproofing nếu đã proofing. Hai mã cùng phương pháp issued qua email không đáp ứng nhánh **hai phương pháp khác nhau**.

### Bài 3 — Mất khóa ở tài khoản AAL3/IAL3

Một tài khoản được xác minh danh tính ở **IAL3** và có thể xác thực **AAL3**. Người dùng mất toàn bộ khóa. Một nhân viên đề xuất chỉ nhận ảnh giấy tờ qua email. Tại sao quy trình này chưa đáp ứng NIST 2025?

**Đáp án:** trường hợp AAL3/IAL3 có yêu cầu **so khớp sinh trắc với mẫu thu tại lần identity proofing trực tiếp có người giám sát ban đầu** theo NIST; có thể yêu cầu thêm bằng chứng. Ảnh giấy tờ gửi email không thay điều kiện đó.

### Bài 4 — Phản ứng khi mất thiết bị nhưng nghi bị chiếm tài khoản

Người dùng mất điện thoại; sau đó thấy email báo có authenticator mới và nhiều phiên đăng nhập lạ. Hãy liệt kê ít nhất bốn đối tượng cần kiểm tra sau recovery.

**Đáp án:** authenticator đã gắn, phiên và token còn hoạt động, email/số liên hệ recovery, quyền truy cập và lịch sử thay đổi; thu hồi yếu tố hoặc phiên trái phép, gửi cảnh báo và audit.

### Bài 5 — Thiết kế đường báo mất cho người không còn MFA

Một người mất điện thoại không thể hoàn tất AAL2, nhưng cần báo ngay để chặn authenticator. Có nhất thiết đợi phục hồi toàn bộ quyền mới xử lý báo mất không?

**Đáp án:** không. NIST có cơ chế **báo mất/đình chỉ riêng** với điều kiện xác minh phù hợp; việc báo mất **không cấp quyền tài khoản**. Nên chặn rủi ro sớm, sau đó recovery theo IAL/AAL để gắn mới.

### Bài 6 — Chuẩn bị từ trước

Đề xuất phương án cho người dùng thường xuyên đi công tác, có điện thoại thông minh nhưng hay mất sóng và khó chép mã ngắn. Phương án nào vừa giảm mất quyền truy cập vừa giữ bảo đảm?

**Gợi ý:** cân nhắc passkey/WebAuthn với user verification và một khóa/thiết bị dự phòng độc lập phù hợp, kiểm thử khả năng tiếp cận, lưu recovery code an toàn; không phụ thuộc độc nhất SMS/push. Verifier vẫn cần kết nối để hoàn thành xác thực từ xa.

## 17. Checklist triển khai khôi phục quyền truy cập

- [ ] Phân biệt **mất kênh**, **mất authenticator**, **mất toàn bộ yếu tố** và **nghi bị chiếm tài khoản**.
- [ ] Có đường **báo mất để đình chỉ yếu tố** trước khi hoàn tất phục hồi quyền truy cập.
- [ ] Người dùng có backup đã gắn đủ mức thì dùng backup; không tự kích hoạt recovery không cần thiết.
- [ ] Tài khoản thiếu toàn bộ yếu tố chỉ vào **recovery** qua phương pháp và tổ hợp phù hợp IAL/AAL.
- [ ] Saved code có entropy đúng yêu cầu, được hash ở verifier, giới hạn thử, dùng một lần và cấp mã mới sau khi dùng.
- [ ] Issued code có hạn theo kênh, giới hạn thử và được gửi đến địa chỉ recovery đã xác minh.
- [ ] Recovery contact và repeated identity proofing chỉ dùng khi điều kiện áp dụng được đáp ứng.
- [ ] Với AAL2 và AAL3/IAL3, đã kiểm tra **quy định phục hồi cụ thể**, không dùng một mã email chung cho mọi tài khoản.
- [ ] Helpdesk không thu OTP/seed/PIN/recovery code qua ticket hay điện thoại; không đổi liên hệ trước xác minh.
- [ ] Binding thiết bị mới được kiểm chứng đúng người/thiết bị, lưu sự kiện và thông báo độc lập.
- [ ] Authenticator mất hoặc nghi lộ được thu hồi; phiên/token và yếu tố khôi phục cũ được đánh giá lại.
- [ ] Có ít nhất hai địa chỉ thông báo và thực hiện quy tắc thông báo khôi phục theo chuẩn/chính sách áp dụng.
- [ ] Recovery có lối tiếp cận phù hợp cho người không có smartphone hoặc cần công cụ trợ năng.
- [ ] Đã diễn tập các ca mất điện thoại, mất khóa bảo mật, mất tất cả, recovery giả và sự cố IdP trên tài khoản lab.
- [ ] Có ghi audit, giới hạn thử, cảnh báo, theo dõi thời gian phục hồi và quản lý ngoại lệ có thời hạn.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): mất/hỏng/thu hồi authenticator, các phương thức recovery, yêu cầu theo IAL/AAL và thông báo tài khoản.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): khác biệt giữa authenticator, OTP, out-of-band và yêu cầu bảo vệ bí mật.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/AAL2/AAL3 và lựa chọn phương thức đáp ứng mức yêu cầu.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): thiết kế reset/recovery an toàn, tránh tự đăng nhập, xử lý phiên sau nghi chiếm tài khoản.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery codes, backup factors, thay authenticator và tránh bỏ qua MFA.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): khả năng tiếp cận trong các luồng xác thực và khôi phục.
