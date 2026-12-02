# Xác thực thích ứng: tín hiệu rủi ro không đồng nghĩa với yếu tố xác thực

## 1. Bài toán: đăng nhập từ thiết bị quen thuộc có phải đã xác thực thêm một yếu tố?

Một ứng dụng quan sát người dùng đăng nhập từ **địa chỉ IP quen thuộc**, trên **trình duyệt đã từng sử dụng**, vào **giờ thường ngày**. Hệ thống đánh giá rủi ro thấp nên không hiển thị thêm màn hình xác minh. Hôm sau, cùng tài khoản đăng nhập từ thiết bị mới, mạng khác và vị trí bất thường; ứng dụng yêu cầu khóa bảo mật hoặc mã OTP.

Đó là một ví dụ của **xác thực thích ứng (adaptive authentication)**, còn gọi là **xác thực dựa trên rủi ro (risk-based authentication)**: hệ thống dùng thông tin ngữ cảnh để quyết định có cần kiểm tra thêm, hạn chế quyền, xác thực lại hoặc từ chối yêu cầu hay không.

**Nhưng IP quen, vị trí quen, thiết bị quen và hành vi giống thường ngày không tự là những yếu tố xác thực.** Chúng không chứng minh người đăng nhập **biết một bí mật**, **kiểm soát authenticator đã đăng ký**, hoặc đã hoàn tất **kiểm tra sinh trắc được chấp nhận**.

Phân biệt hai câu hỏi:

1. **Xác thực:** Người đang yêu cầu truy cập đã xuất trình những *bằng chứng xác thực* nào và chúng đáp ứng mức bảo đảm nào?
2. **Đánh giá rủi ro:** Yêu cầu này có dấu hiệu bất thường đến mức cần thêm kiểm soát hay không?

Hai câu hỏi bổ sung cho nhau nhưng không thay thế nhau. Một yêu cầu có **rủi ro ước lượng thấp** vẫn có thể **chưa đáp ứng mức xác thực bắt buộc**. Một yêu cầu có **rủi ro cao** không nhất thiết đến từ kẻ tấn công; có thể người dùng hợp lệ đang đi công tác, đổi điện thoại hoặc dùng công nghệ hỗ trợ.

Bài học thuộc chương **Lựa chọn phương thức và chính sách** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là **bảo mật xác thực nói chung**, không phụ thuộc vào ngôn ngữ lập trình, hệ điều hành, framework hay dịch vụ định danh cụ thể.

Sau bài học, bạn có thể:

- Phân biệt **authentication factor**, **authenticator**, **tín hiệu rủi ro** và **trạng thái phiên**.
- Nhận diện tín hiệu IP, vị trí, thiết bị, thời gian, hành vi và lịch sử truy cập cùng độ tin cậy của chúng.
- Thiết kế chính sách **risk-based step-up** mà không làm yếu mức xác thực tối thiểu.
- Giải thích quan hệ giữa **AAL**, MFA, xác thực chống phishing và điểm rủi ro.
- Đánh giá **false positive**, **false negative**, giả mạo tín hiệu, quyền riêng tư và khả năng tiếp cận.
- Xây dựng ma trận quyết định, kiểm thử và quy trình vận hành khi tín hiệu thay đổi.

> **Nguyên tắc nền tảng:** Rủi ro thấp có thể làm giảm nhu cầu **hỏi lại** khi đã có một phiên xác thực đủ mạnh và còn hiệu lực; rủi ro thấp **không biến** IP, cookie thiết bị hay hành vi thành yếu tố xác thực và **không được bỏ qua** mức bảo đảm tối thiểu của tài nguyên.

## 2. Đặt đúng tên cho bốn loại thông tin

### 2.1. Yếu tố xác thực là loại bằng chứng, không phải dấu hiệu quen thuộc

Các loại yếu tố xác thực thường được phân thành:

| Loại yếu tố | Câu hỏi xác minh | Ví dụ |
| --- | --- | --- |
| **Kiến thức — something you know** | Có biết bí mật đã đăng ký? | Mật khẩu, PIN được kiểm tra phù hợp |
| **Sở hữu/kiểm soát — something you have** | Có quyền sử dụng authenticator đã ràng buộc? | Khóa FIDO2, thiết bị OTP đã đăng ký, thẻ thông minh |
| **Sinh trắc — something you are** | Có đặc điểm sinh trắc được xác minh trong quy trình phù hợp? | Vân tay/khuôn mặt kích hoạt authenticator |

Trong mô hình của NIST, **sinh trắc không tự là authenticator độc lập**: nó cần được kết hợp với authenticator vật lý và cơ chế bảo vệ thích hợp. Một số thiết bị thực hiện xác minh PIN/sinh trắc cục bộ rồi tạo bằng chứng mật mã; verifier phải kiểm tra bằng chứng đó, không chỉ tin lời giao diện.

Ví dụ, mật khẩu cộng một **chữ ký challenge từ khóa FIDO đã đăng ký** có thể cung cấp hai yếu tố **kiến thức + sở hữu**. Ngược lại, mật khẩu cộng PIN tĩnh được máy chủ so sánh chỉ là **kiến thức + kiến thức**.

### 2.2. Bốn khái niệm trong một yêu cầu đăng nhập

| Khái niệm | Câu hỏi | Ví dụ | Có thể dùng thay yếu tố không? |
| --- | --- | --- | --- |
| **Authentication factor** | Loại bằng chứng nào đã được kiểm tra? | Mật khẩu, quyền kiểm soát khóa mật mã | Chính nó là yếu tố khi được xác minh đúng |
| **Authenticator** | Phương tiện nào tạo bằng chứng? | Khóa bảo mật, ứng dụng OTP đã ràng buộc | Chỉ khi giao thức xác minh quyền kiểm soát nó |
| **Risk signal** | Ngữ cảnh có bất thường không? | IP, vị trí, thời gian, dấu hiệu thiết bị | **Không** |
| **Session state** | Yêu cầu có đang dùng phiên đã xác thực hợp lệ? | Cookie phiên, thời điểm xác thực, AAL đã đạt | Không phải yếu tố mới; là trạng thái sau một lần xác thực |

**Ví dụ dễ nhầm:** Website thấy cookie `known_device=true` hoặc một device fingerprint trùng lần trước. Đó là **dấu hiệu nhận diện/ngữ cảnh**, không chứng minh người dùng có private key của một authenticator đã đăng ký. Nếu thiết bị **ký challenge bằng khóa được ràng buộc**, việc xác minh chữ ký mới có thể tạo **bằng chứng sở hữu**.

Một session cookie hợp lệ có thể cho phép tiếp tục **phiên đã được xác thực**, nhưng bản thân cookie không tự thêm một yếu tố vào lần xác thực gốc. Cần phân biệt **duy trì phiên phù hợp chính sách** với **cấp phiên mới không đủ mức bảo đảm**.

## 3. Tín hiệu rủi ro: nguồn, giá trị và giới hạn

| Tín hiệu | Có thể giúp phát hiện | Hạn chế / nguyên nhân báo sai |
| --- | --- | --- |
| **IP và uy tín mạng** | Mạng bị lạm dụng, địa chỉ từ hạ tầng ẩn danh hoặc thay đổi lớn | IP chia sẻ, NAT, VPN, mạng di động; IP không định danh người |
| **Địa lý suy ra từ IP** | Đăng nhập xa vị trí gần đây hoặc từ nơi mới | Geolocation có sai số; VPN/du lịch có thể làm sai |
| **“Impossible travel”** | Hai sự kiện địa lý cách xa trong khoảng ngắn | Cần xác thực chất lượng timestamp, IP, proxy và phiên |
| **Dấu vân tay thiết bị/trình duyệt** | Thay đổi cấu hình hoặc nghi thiết bị lạ | Có thể trùng, bị thay đổi hoặc giả mạo; có tác động quyền riêng tư |
| **Cookie thiết bị quen thuộc** | Nhận biết trình duyệt từng được dịch vụ ghi nhớ | Có thể bị xóa, sao chép hoặc lộ; không tự là proof of possession |
| **Thời gian và mẫu truy cập** | Giờ truy cập khác thường, tốc độ thử đăng nhập cao | Người làm ca đêm, đổi múi giờ hoặc lịch sinh hoạt |
| **Nhịp gõ phím/chuyển động chuột** | Thay đổi mẫu hành vi, tự động hóa đáng ngờ | Dễ biến đổi theo hoàn cảnh, thiết bị hỗ trợ; không tự là xác minh sinh trắc đạt chuẩn |
| **Tài khoản/credential bị cảnh báo lộ** | Mật khẩu có thể đã bị xâm phạm | Cần xác minh nguồn cảnh báo, không suy một người là kẻ tấn công |
| **Dấu hiệu thiết bị bị xâm nhập / posture** | Thiết bị không cập nhật, thiếu quản lý hoặc có cảnh báo | Tín hiệu từ thiết bị có thể bị giả mạo nếu không có cơ chế tin cậy |
| **Hành động đang yêu cầu** | Thay MFA, chuyển khoản, cấp đặc quyền có tác động cao | Đây là **độ nhạy cảm của tài nguyên/hành động**, không phải yếu tố xác thực |

### 3.1. Không biến một phép suy luận thành sự thật xác thực

Ví dụ: IP quen thuộc có thể đại diện cho **hàng trăm người sau một NAT của văn phòng**. Trình duyệt giống lần trước có thể dùng trên máy chung. Một người dùng hợp lệ ở nước ngoài không phải tự nhiên trở thành kẻ gian.

Các tín hiệu đều có thể hữu ích **ở mức xác suất/ngữ cảnh**, nhưng không phải bằng chứng mật mã rằng người đó đang kiểm soát authenticator. Đừng diễn đạt “thiết bị quen = sở hữu” hoặc “đúng vị trí = đã xác minh”.

### 3.2. Trường hợp dễ nhầm: behavioral biometrics

**Mẫu hành vi** như tốc độ gõ, nhịp di chuột hoặc cách cầm điện thoại có thể được gọi là *behavioral biometrics* trong một số hệ thống. Tuy nhiên:

- Nếu chỉ dùng để tính **điểm bất thường**, nó là **risk signal**, không phải một yếu tố MFA tự động.
- Việc gọi tên “biometric” không chứng minh hệ thống đã có quy trình **đăng ký mẫu, so khớp, bảo vệ dữ liệu, giới hạn sai số và ràng buộc authenticator** cần thiết.
- Cần xem thiết kế xác thực và tiêu chuẩn assurance áp dụng trước khi tuyên bố một yếu tố sinh trắc đã được xác minh.

**Kết luận:** nguồn tín hiệu có thể liên quan tới cơ thể hoặc hành vi con người, nhưng **vai trò trong giao thức** mới quyết định nó đang là tín hiệu hay bằng chứng xác thực.

## 4. Kiến trúc xác thực thích ứng: phân tách “đánh giá” và “chứng minh”

Một thiết kế rõ ràng có ít nhất ba khối quyết định:

1. **Risk engine:** tổng hợp tín hiệu ngữ cảnh thành phân loại rủi ro và lý do.
2. **Authentication verifier/IdP:** xác minh authenticator, bằng chứng và mức bảo đảm thực sự đạt được.
3. **Policy/authorization enforcement:** quyết định có cấp phiên, đòi step-up, hạn chế quyền hay từ chối truy cập dựa trên **cả hai loại kết quả**.

```mermaid
flowchart TD
    A["Yêu cầu đăng nhập hoặc truy cập tài nguyên"] --> B["Xác định tài khoản, phiên và hành động"]
    B --> C["Risk engine: IP, thiết bị, hành vi, bối cảnh"]
    B --> D["Policy: mức bảo đảm tối thiểu của tài nguyên"]
    C --> E["Chọn kiểm soát theo rủi ro"]
    D --> E
    E --> F{"Đã có phiên hợp lệ và đủ mức bảo đảm?"}
    F -- "Chưa đủ" --> G["Yêu cầu xác thực/step-up phù hợp"]
    G --> H["Verifier kiểm tra yếu tố và bằng chứng"]
    H --> I{"Đạt yêu cầu?"}
    I -- Không --> X["Từ chối hoặc chuyển quy trình an toàn"]
    I -- Có --> J["Ghi nhận mức xác thực thực tế"]
    F -- "Đã đủ, rủi ro chấp nhận được" --> J
    J --> K{"Phù hợp chính sách và quyền?"}
    K -- Không --> X
    K -- Có --> L["Cấp/duy trì phiên và quyền trong phạm vi được phép"]
```

Sơ đồ là **mô hình logic**, không khẳng định có thể duy trì một phiên bất chấp rủi ro mới. Nếu tín hiệu rủi ro cao, chính sách có thể buộc xác thực lại ngay cả khi phiên hiện tại từng đạt mức bảo đảm cần thiết.

### 4.1. Trạng thái mà policy engine nên biết

| Nhóm thông tin | Cần biểu diễn |
| --- | --- |
| **Identity/account** | Tài khoản đang được yêu cầu, trạng thái khóa và mức đặc quyền |
| **Authentication evidence** | Phương thức/yếu tố đã được verifier chấp nhận, thời điểm xác thực |
| **Session** | Có hợp lệ không, tuổi phiên, đã thu hồi chưa, mức bảo đảm được duy trì |
| **Resource/action** | Mức assurance tối thiểu, độ nhạy cảm và quyền của hành động |
| **Risk assessment** | Phân loại rủi ro, tín hiệu chính, độ tin cậy và thời điểm đo |
| **Policy decision** | Cho tiếp tục, yêu cầu step-up, hạn chế, chặn hoặc chuyển hỗ trợ |

Không nên chỉ lưu `mfa_enabled=true` rồi suy mọi phiên đều đạt MFA. **Đăng ký yếu tố MFA** không đồng nghĩa **đã xác minh MFA trong phiên hiện tại**.

### 4.2. Quy tắc an toàn về mức tối thiểu

Hãy định nghĩa:

- `assurance_floor`: mức xác thực **bắt buộc theo chính sách của tài nguyên/tác vụ**.
- `risk_response`: kiểm soát **bổ sung** do rủi ro hiện tại, ví dụ step-up hoặc chặn.
- `achieved_assurance`: mức bảo đảm **đã được chứng minh** bởi quá trình xác thực thực tế.

Quy tắc:

```text
Không cấp quyền nếu achieved_assurance chưa đạt assurance_floor.

Nếu risk_response yêu cầu thêm xác minh:
    chỉ cho tiếp tục khi verifier xác minh xong các bằng chứng phù hợp.

Nếu risk_response = deny:
    từ chối hoặc chuyển quy trình phục hồi/điều tra được phê duyệt.

Không dùng "risk thấp" để gán achieved_assurance = AAL2.
Không dùng IP/thiết bị/vị trí làm yếu tố thay thế.
```

Ở đây `assurance_floor` và `achieved_assurance` là **khái niệm thiết kế**, không nhất thiết là trường dữ liệu có đúng tên như vậy trong sản phẩm thực tế.

## 5. Ma trận chính sách: thích ứng nhưng không hạ mức bảo đảm

Bảng sau là **ví dụ chính sách cho hệ thống giả định**, không phải ngưỡng do NIST ấn định. Giả sử chức năng thông thường yêu cầu AAL1 và tài nguyên nhạy cảm yêu cầu AAL2 theo đánh giá rủi ro của tổ chức.

| Ngữ cảnh | Bằng chứng/phiên hiện có | Rủi ro | Quyết định phù hợp |
| --- | --- | --- | --- |
| Xem dữ liệu thông thường | Phiên AAL1 hợp lệ, còn hạn | Thấp | Có thể tiếp tục nếu chính sách tài nguyên chỉ cần AAL1 |
| Xem dữ liệu nhạy cảm | Chỉ có mật khẩu/AAL1 | Thấp, IP quen | **Step-up đạt AAL2**; IP quen không thay thế MFA |
| Xem dữ liệu nhạy cảm | Phiên AAL2 hợp lệ, đủ mới | Thấp | Có thể tiếp tục mà không hỏi lại MFA ở mỗi request |
| Đổi yếu tố MFA hoặc cấp quyền admin | Phiên AAL2 nhưng xác thực đã cũ so với yêu cầu hành động | Trung bình | **Reauthentication/step-up** trước thao tác |
| Đăng nhập từ thiết bị lạ | Mới cung cấp mật khẩu | Trung bình/cao | Yêu cầu authenticator độc lập, ưu tiên chống phishing |
| Có dấu hiệu credential bị lộ | Phiên hoặc yêu cầu bất thường | Cao | Step-up, hạn chế hoặc khóa tạm theo quy trình an toàn; điều tra |
| Hành vi rõ ràng vi phạm chính sách hoặc tài khoản bị thu hồi | Dù có phiên từng hợp lệ | Rất cao / bị chặn | Từ chối, thu hồi phiên và kích hoạt ứng phó |
| Người dùng hợp lệ đổi quốc gia khi đi công tác | Authenticator hợp lệ, bằng chứng mạnh | Tín hiệu địa lý bất thường | Có thể step-up hợp lý; không tự động kết luận gian lận |

**Cùng một tín hiệu không có nghĩa cùng một quyết định.** Hành động quản trị nhạy cảm cần bảo vệ cao hơn việc xem trang công khai, ngay cả khi IP/thiết bị trông bình thường.

### 5.1. Risk-based step-up là gì?

**Step-up authentication** là yêu cầu thêm bằng chứng xác thực phù hợp khi hành động hoặc rủi ro cần độ bảo đảm cao hơn. Ví dụ:

- Một phiên AAL1 đang xem thông tin cơ bản; trước khi tải dữ liệu nhạy cảm, dịch vụ yêu cầu MFA phù hợp để đạt AAL2.
- Một phiên AAL2 đã quá lâu; trước khi thay phương thức khôi phục tài khoản, dịch vụ yêu cầu xác thực lại với phương thức đã phê duyệt.
- Một đăng nhập từ thiết bị bất thường được yêu cầu khóa mật mã chống phishing thay vì chỉ nhập mã dễ bị chuyển tiếp.

Step-up **phải là một kiểm tra xác thực thực** của verifier. Hiển thị CAPTCHA, hỏi “Bạn có chắc không?” hay kiểm tra IP lần nữa chỉ là kiểm soát bổ sung, **không tăng số yếu tố xác thực**.

### 5.2. Chặn cũng là kết quả hợp lệ

Không phải mọi tín hiệu rủi ro cao đều nên dẫn đến “thêm một OTP rồi cho qua”. Nếu hệ thống phát hiện tài khoản bị thu hồi, hành vi tấn công rõ, authenticator bị mất hoặc có yêu cầu thuộc trường hợp phải chặn theo chính sách, **deny/hold/investigate** có thể phù hợp hơn.

Chính sách cần có **đường khôi phục an toàn** cho người dùng hợp lệ bị chặn nhầm, nhưng không được biến đường này thành cách tắt MFA bằng một cuộc gọi hoặc email chưa đủ xác minh.

## 6. Risk score không phải Authentication Assurance Level (AAL)

Theo **NIST SP 800-63B-4**, các tín hiệu nghi ngờ gian lận có thể được sử dụng để giảm rủi ro xác thực; tuy nhiên chúng **không thay đổi AAL của giao dịch và không thay thế một yếu tố xác thực**.

| Khái niệm | Được quyết định bởi | Ví dụ kết luận |
| --- | --- | --- |
| **Risk score/risk tier** | Tín hiệu ngữ cảnh, hành vi, mức nhạy cảm và mô hình đánh giá | “Yêu cầu có dấu hiệu bất thường” |
| **AAL / assurance đạt được** | Authenticator, số loại yếu tố được chứng minh, giao thức và yêu cầu tương ứng | “Phiên đã đáp ứng yêu cầu AAL2” |
| **Authorization** | Quyền tài khoản, chính sách tài nguyên, trạng thái phiên và rủi ro hiện tại | “Cho phép xem, nhưng chưa cho phép thay yếu tố” |

NIST phân biệt các mức:

- **AAL1:** mức cơ bản, có thể sử dụng một yếu tố theo yêu cầu áp dụng.
- **AAL2:** đòi bằng chứng kiểm soát **hai loại yếu tố khác nhau**, có thể qua các authenticators phù hợp hoặc một multi-factor authenticator.
- **AAL3:** mức cao hơn với các yêu cầu chặt về mật mã, khóa không thể xuất, chống phishing và những điều kiện khác.

Một tài khoản chỉ dùng mật khẩu trên IP quen **không đạt AAL2** nhờ điểm rủi ro thấp. Một passkey có **UV thực sự được xác minh** có thể tham gia vào MFA theo cách triển khai phù hợp, nhưng riêng tên “passkey” hoặc cờ giao diện không đủ kết luận mọi yêu cầu AAL.

### 6.1. Chống phishing là đặc tính khác với “ít rủi ro”

TOTP có thể là yếu tố sở hữu khi đến từ authenticator đã ràng buộc, nhưng mã vẫn có thể bị **phishing/relay thời gian thực**. WebAuthn/FIDO đúng cách ràng buộc bằng chứng mật mã với **RP ID/origin và challenge**, giúp chống kiểu tấn công đó.

Đối với chức năng đặc quyền, tổ chức có thể yêu cầu **phishing-resistant MFA** bất kể risk score đang thấp. Không nên dùng một tín hiệu “thiết bị đáng tin” để hợp thức hóa một phương thức không đáp ứng mức bảo vệ bắt buộc.

### 6.2. “Thiết bị quản lý” có phải yếu tố sở hữu không?

Không tự động. Một hệ thống quản trị thiết bị có thể xác nhận thiết bị đang tuân thủ chính sách, nhưng đó thường là **device posture/conditional access signal**.

Nếu thiết bị giữ **private key đã ràng buộc** và ký challenge được verifier kiểm tra, quyền kiểm soát credential đó **có thể là yếu tố sở hữu**. Phải phân biệt kết luận “thiết bị có nhãn compliant” với bằng chứng mật mã “đang kiểm soát authenticator”.

## 7. Các kịch bản thực tế và quyết định đúng

### Kịch bản A — IP công ty nhưng tài khoản chỉ nhập mật khẩu

Nhân viên đăng nhập từ văn phòng, IP từng xuất hiện hàng nghìn lần. Hệ thống có yêu cầu **AAL2 cho quản trị tài khoản**.

**Sai:** “IP nội bộ là yếu tố sở hữu nên mật khẩu + IP đủ hai yếu tố.”

**Đúng:** IP chỉ là tín hiệu ngữ cảnh. Nếu phiên chưa đạt AAL2, cần xác thực bằng authenticator bổ sung phù hợp trước khi cấp quyền quản trị.

### Kịch bản B — Thiết bị mới nhưng người dùng có khóa bảo mật

Người dùng chuyển máy tính, IP và fingerprint khác hẳn. Verifier xác minh **WebAuthn assertion hợp lệ**, ràng buộc đúng RP/tài khoản, và kiểm tra UV theo chính sách.

**Đúng:** Có thể chấp nhận sau bước kiểm tra phù hợp dù risk score ban đầu cao, hoặc áp dụng biện pháp giám sát bổ sung. Tín hiệu “thiết bị mới” không tự làm chữ ký sai; cũng không phải lý do tự tắt bảo vệ cho lần sau.

### Kịch bản C — Thiết bị quen bị chiếm quyền

Một người khác kiểm soát máy đã lưu cookie phiên và có fingerprint quen thuộc.

**Sai:** “Thiết bị và IP giống trước nên chắc chắn chủ tài khoản đang dùng.”

**Đúng:** Risk engine có thể **không phát hiện** khi kẻ tấn công ở ngay thiết bị quen. Cần bảo vệ phiên, endpoint, tái xác thực cho tác vụ nhạy cảm, giới hạn quyền và phản ứng với bất thường khác. Một điểm rủi ro thấp có thể là **false negative**.

### Kịch bản D — Đăng nhập sau chuyến bay

Một người dùng hợp lệ vừa đến nước khác; IP khác và hệ thống gắn nhãn “impossible travel”.

**Đúng:** Kiểm tra chất lượng tín hiệu (VPN, proxy, thời điểm, độ chính xác địa lý), yêu cầu step-up nếu cần; không khóa tài khoản vô thời hạn chỉ dựa vào suy đoán vị trí. Cần có phương án phục hồi an toàn và khả năng tiếp cận.

### Kịch bản E — Chấm điểm thấp nhưng thao tác rất nhạy cảm

Tài khoản đang có phiên hợp lệ trên thiết bị quen. Người dùng yêu cầu **xóa tất cả khóa MFA hoặc đổi kênh recovery**.

**Đúng:** Xem đây là **hành động nhạy cảm**; yêu cầu reauthentication/step-up tương xứng, thông báo và nhật ký. “Thiết bị quen” không phải giấy phép tự đổi cơ chế bảo vệ tài khoản.

### Kịch bản F — Đăng nhập liên kết danh tính (SSO)

Ứng dụng nhận một token từ IdP có phiên đăng nhập thành công nhưng không biết **phương thức xác thực hoặc thời gian xác thực gần nhất**.

**Đúng:** RP phải xác minh token và áp dụng chính sách riêng. Trong OIDC, các thông tin như `auth_time`, `amr` và `acr` có thể hỗ trợ quyết định khi **được các bên định nghĩa, phát hành và xác minh đúng**. Một token “SSO thành công” không tự chứng minh MFA đạt AAL2 cho thao tác nhạy cảm.

## 8. Thiết kế chấm rủi ro và chính sách có thể kiểm toán

### 8.1. Tách dữ liệu quan sát, suy luận và hành động

Đừng ghi một nhãn `risk=high` mà không biết tại sao. Một quyết định cần tách:

```text
SỰ KIỆN QUAN SÁT:
    IP mới; loại mạng mới; device cookie không tồn tại

SUY LUẬN RỦI RO:
    Độ tin cậy tín hiệu và mẫu lịch sử => cần kiểm tra bổ sung

CHÍNH SÁCH:
    Hành động đòi AAL2, phiên hiện tại mới AAL1

KIỂM SOÁT:
    Yêu cầu MFA chống phishing hoặc phương thức được chấp nhận

BẰNG CHỨNG:
    Verifier kiểm tra yếu tố thực và lưu thời điểm/mức đã đạt

KẾT QUẢ:
    Cho truy cập theo quyền nếu cả authentication và policy đều đạt
```

Đây là **mô hình quyết định**, không phải thuật toán điểm số bắt buộc. Điểm số tuyệt đối và ngưỡng phải được đo lường, hiệu chỉnh theo hệ thống thực tế; không có một ngưỡng IP, khoảng cách địa lý hay tốc độ gõ dùng đúng cho mọi tổ chức.

### 8.2. Tín hiệu có thể bị giả mạo hoặc làm nhiễm bẩn

Đối tượng tấn công có thể cố thay User-Agent, dùng proxy/VPN, giữ cookie từ thiết bị cũ, thay đổi hành vi cho giống người dùng hoặc lạm dụng môi trường đã bị chiếm. Vì thế:

- Kiểm tra **nguồn và tính toàn vẹn** của tín hiệu khi có thể.
- Không dựa vào một dấu hiệu client tự khai là điều kiện duy nhất để bỏ xác thực.
- Kết hợp các nguồn phù hợp nhưng tránh **đếm nhiều lần những tín hiệu có tương quan** như IP, quốc gia suy ra từ IP và ASN.
- Xác định cách xử lý **thiếu dữ liệu** hoặc dữ liệu không đáng tin; không mặc định `unknown = trusted`.
- Đánh giá **mô hình trôi dạt** khi người dùng đổi thiết bị, đi công tác hoặc có tác động từ sản phẩm mới.

**Điểm rủi ro là một suy luận có độ bất định**, không phải bằng chứng xác thực mạnh theo nghĩa mật mã.

### 8.3. Fail-safe khi risk engine bị lỗi

Nếu hệ thống chấm điểm không hoạt động:

- **Không** được tự hạ mọi yêu cầu xuống “rủi ro thấp” để cấp truy cập.
- Luôn giữ **mức xác thực tối thiểu** của tài nguyên và các chính sách bảo mật bắt buộc.
- Dùng **quy tắc dự phòng được phê duyệt trước**: yêu cầu phương thức xác thực mạnh hơn, giới hạn thao tác hoặc từ chối có giải thích khi không thể xác minh an toàn.
- Giám sát lỗi và khôi phục dịch vụ, tránh tình trạng fail-open hoặc khóa hàng loạt người dùng mà không có quy trình ứng phó.

Không có lời giải duy nhất cho mọi cấp độ rủi ro: hệ thống ngân hàng và ứng dụng đọc tin có thể xử lý việc thiếu risk signal khác nhau, nhưng đều không được biến một tín hiệu chưa có thành **yếu tố xác thực giả**.

## 9. Phiên đăng nhập, step-up và giám sát liên tục

### 9.1. Không bắt nhập MFA ở mọi request nếu phiên đủ điều kiện

Một phiên **đã xác thực phù hợp**, còn trong thời hạn và không bị thu hồi có thể được tiếp tục sử dụng theo chính sách. Điều này không có nghĩa đã “bỏ qua MFA”: bằng chứng MFA đã được kiểm tra trong lần xác thực trước đó và trạng thái phiên được quản lý.

Tuy nhiên, cần xét:

- Thời điểm xác thực gần nhất so với độ nhạy cảm của hành động.
- **Idle/overall timeout**, session rotation, revocation và các sự kiện thay đổi yếu tố.
- Bất thường mới làm tăng rủi ro trong quá trình dùng phiên.
- Step-up khi chuyển sang thao tác hoặc phạm vi quyền cao hơn.

### 9.2. Session monitoring không phải “liên tục xác thực bằng IP”

NIST gọi việc đánh giá liên tục các đặc điểm của phiên để phát hiện gian lận là **session monitoring**, đôi khi được gọi là *continuous authentication*. Các tín hiệu có thể gồm hành vi sử dụng, nhịp gõ, đặc điểm thiết bị, geolocation và IP.

**Nhưng theo dõi phiên không tự thay thế reauthentication hoặc một authenticator.** Khi phát hiện nghi ngờ, RP có thể yêu cầu xác thực lại, giảm quyền, kết thúc phiên hoặc báo bộ phận hỗ trợ theo chính sách.

### 9.3. Nhận diện hành động cần step-up

Các hành động thường cần kiểm tra cao hơn đăng nhập thường:

- Thay mật khẩu, khóa bảo mật, passkey hoặc thông tin khôi phục.
- Tạo API key, token lâu dài hoặc cấp quyền quản trị.
- Chuyển tiền, đổi người nhận, thay phương thức thanh toán.
- Xem/xuất dữ liệu nhạy cảm hoặc thay đổi cấu hình bảo mật quan trọng.
- Xóa thiết bị/phiên khác hoặc vô hiệu MFA.

Không chỉ dựa vào một prompt giao diện: **backend phải kiểm tra trạng thái xác thực, mức bảo đảm, thời gian và quyền trước khi thực hiện hành động**.

## 10. Các đường vòng thường bị bỏ sót

### 10.1. Remembered device và cookie “tin cậy”

Một cookie nhận diện trình duyệt đã từng được dùng có thể giúp giảm thách thức lặp lại. Tuy nhiên, nếu dùng cookie đó để **cấp phiên mới chỉ bằng mật khẩu** trong khi tài nguyên vẫn yêu cầu AAL2 mà không có cơ chế phù hợp, tổ chức có thể vô tình hạ yêu cầu MFA.

Kiểm tra thời hạn, khả năng thu hồi, cách cookie được phát hành, phạm vi quyền, chính sách đăng nhập lại và yêu cầu step-up. **Cookie thiết bị quen không tự chứng minh quyền sở hữu một authenticator.**

### 10.2. Recovery và đăng ký authenticator mới

Rủi ro có thể bị lợi dụng khi một yêu cầu bị đánh giá “quen thuộc” được phép **reset MFA, thêm thiết bị mới hoặc đổi recovery** chỉ nhờ IP/cookie. Đường thay yếu tố phải có mức bảo vệ phù hợp với quyền mà nó mở ra.

Không nên dùng chính sách “nếu risk score thấp thì bỏ bước kiểm tra chủ thể” để cho phép thay authenticator, vì attacker trên thiết bị đã bị chiếm có thể mang đầy đủ các tín hiệu quen thuộc.

### 10.3. API, mobile, legacy và SSO

Chính sách áp dụng theo **quyền truy cập và loại tài khoản**, không chỉ trên giao diện website. Một API quản trị cấp token qua giao thức cũ mà không thực thi yêu cầu xác thực tương xứng có thể trở thành đường vòng.

Với tài khoản máy-máy, thường cần **workload identity, credential mật mã và giới hạn quyền riêng** thay vì cố gán MFA tương tác của con người. Nhưng không được để đường máy-máy cấp **quyền người dùng tương đương** qua kiểm soát yếu hơn.

## 11. Quyền riêng tư, công bằng và khả năng tiếp cận

Risk-based authentication có thể xử lý nhiều dữ liệu ngữ cảnh hơn xác thực truyền thống. Các dữ liệu như vị trí, fingerprint, nhịp gõ hoặc mẫu truy cập có thể tiết lộ thói quen cá nhân; việc thu thập quá mức cũng tạo thêm rủi ro an ninh.

### 11.1. Nguyên tắc xử lý dữ liệu

1. **Mục đích rõ:** chỉ thu thập dữ liệu cần thiết để giảm rủi ro xác thực.
2. **Giảm tối đa dữ liệu:** ưu tiên thuộc tính đã tổng hợp hoặc chỉ báo có ý nghĩa thay vì lưu dấu vết hành vi thô dài hạn.
3. **Minh bạch và lưu giữ:** xác định thời hạn, quyền truy cập, cơ chế xử lý phù hợp luật/chính sách và hướng dẫn cho người dùng.
4. **Bảo vệ dữ liệu:** mã hóa/khoanh vùng truy cập, giám sát truy vấn và tránh đưa dữ liệu rủi ro nhạy cảm vào log công khai.
5. **Thẩm định tác động:** đánh giá tác động quyền riêng tư, sai số, khả năng bị suy diễn thông tin và nguy cơ phân biệt đối xử.

NIST SP 800-63B-4 yêu cầu các tổ chức áp dụng tín hiệu nghi ngờ gian lận phải **đánh giá hiệu quả và tác động tiêu cực có thể xảy ra**, đồng thời đưa tín hiệu vào đánh giá rủi ro quyền riêng tư.

### 11.2. Tránh làm khó không cân xứng người dùng hợp lệ

| Nhóm hoàn cảnh | Tín hiệu dễ bị đánh nhầm | Hướng giảm tác động |
| --- | --- | --- |
| Người thường xuyên đi công tác | Vị trí, IP, múi giờ thay đổi | Thử thách bằng authenticator mạnh thay vì chặn cứng theo vị trí |
| Người dùng VPN/công nghệ bảo vệ riêng tư | IP thuộc mạng trung gian, fingerprint thay đổi | Không coi VPN là bằng chứng gian lận duy nhất |
| Người dùng công nghệ hỗ trợ | Nhịp gõ và chuyển động khác mẫu chung | Không áp một mô hình hành vi độc nhất; có phương thức xác thực thay thế |
| Người dùng thiết bị dùng chung | Cookie/fingerprint trùng | Đừng coi thiết bị quen là xác minh đúng con người |
| Người dùng ở vùng mạng không ổn định | IP thay đổi và yêu cầu lặp | UX retry phù hợp, không tạo khóa tài khoản vô cớ |

**Khả năng tiếp cận là yêu cầu an ninh:** người dùng bị chặn bất hợp lý có thể bị buộc tìm đường recovery yếu, làm giảm bảo vệ của toàn hệ thống.

## 12. Kiểm thử chính sách thích ứng trong môi trường được phép

Các ca dưới đây dành cho **tài khoản thử nghiệm hoặc staging có quyền**, dùng dữ liệu giả và tránh thu thập thông tin riêng tư không cần thiết. Mục tiêu là xác nhận **policy và verifier**, không thử xâm nhập tài khoản của người khác.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **P1** | Tài nguyên AAL2, chỉ mật khẩu đúng, IP quen | **Không cấp quyền AAL2**; yêu cầu yếu tố phù hợp |
| **P2** | Tài nguyên AAL2, phiên AAL2 hợp lệ, rủi ro thấp | Có thể tiếp tục theo tuổi phiên và chính sách, không hỏi MFA mỗi request |
| **P3** | Tài nguyên AAL2, phiên AAL1, risk score thấp | **Step-up**; risk thấp không nâng AAL |
| **P4** | Đăng nhập từ thiết bị/vị trí mới, authenticator mạnh hợp lệ | Áp chính sách tăng cường hợp lý; không tự coi thiết bị mới là tấn công |
| **P5** | Tín hiệu IP quen nhưng session bị thu hồi | Từ chối phiên; IP không thay thế session validity |
| **P6** | Cookie remembered-device bị xóa hoặc sao chép trong lab | Không tự coi cookie là bằng chứng sở hữu authenticator |
| **P7** | Risk engine không phản hồi | Giữ assurance floor; áp fallback an toàn, không mặc định allow |
| **P8** | User-Agent/fingerprint thay đổi nhưng yếu tố hợp lệ | Quyết định theo policy, không tự kết luận lừa đảo |
| **P9** | Tài khoản yêu cầu đổi MFA/recovery trong phiên cũ | Bắt reauthentication/step-up phù hợp |
| **P10** | SSO token không thể chứng minh mức xác thực bắt buộc | RP từ chối hoặc yêu cầu IdP thực hiện step-up |
| **P11** | Risk high và OTP dễ phishing được đề nghị thay khóa chống phishing bắt buộc | Không chấp nhận fallback yếu hơn policy |
| **P12** | Login qua API/mobile/legacy | Không cấp cùng quyền bằng luồng bỏ qua chính sách |
| **P13** | Người dùng hợp lệ qua VPN hoặc du lịch | Kiểm tra false positive; có phương thức xác thực thay thế an toàn |
| **P14** | Thiết bị đã bị xâm nhập nhưng fingerprint quen | Kiểm tra step-up, session controls và các tín hiệu khác; không mặc định an toàn |
| **P15** | Truy cập nhạy cảm sau thời hạn reauthentication | Không cấp quyền khi tuổi xác thực vượt giới hạn |
| **P16** | Thêm authenticator mới qua recovery | Yêu cầu kiểm soát đủ mạnh, ghi log và thông báo sự kiện |

### 12.1. Bằng chứng kiểm thử cần lưu

Ghi **policy version**, tài nguyên/hành động, assurance tối thiểu, phương thức/yếu tố được xác minh, loại tín hiệu và độ tin cậy, quyết định step-up/deny, kết quả cuối cùng và nguyên nhân có thể kiểm toán.

**Không ghi** mật khẩu, OTP còn hạn, seed, private key, cookie phiên hoặc fingerprint thô có thể định danh quá mức vào báo cáo công khai. Khi lưu log, dùng mã tham chiếu phiên/tài khoản ở mức tối thiểu cần thiết.

### 12.2. Chỉ số để đánh giá hiệu quả

| Chỉ số | Giúp trả lời |
| --- | --- |
| **False positive rate** | Bao nhiêu yêu cầu hợp lệ bị đánh là đáng ngờ hoặc bị làm khó quá mức? |
| **False negative / missed attack signals** | Bao nhiêu hành vi độc hại không được phát hiện? |
| **Step-up completion / abandonment** | Người dùng hợp lệ có hoàn tất xác minh tăng cường không? |
| **Account takeover / fraud incidents** | Chỉ số hậu quả thực tế có giảm không? |
| **Help-desk và recovery requests** | Chính sách có gây tăng khôi phục tài khoản hoặc đường vòng yếu không? |
| **Policy-bypass findings** | API, remembered-device, SSO, các luồng phụ có đang hạ mức bảo vệ không? |
| **Tác động theo hoàn cảnh sử dụng** | Người dùng VPN, di chuyển, thiết bị hỗ trợ có bị ảnh hưởng bất cân xứng? |

Không nên tối ưu duy nhất “giảm số lần hỏi MFA” hoặc “giảm false positive” nếu điều đó làm tăng bỏ sót xâm nhập. Hiệu quả thực tế cần được theo dõi **cùng mức assurance đã thực thi** và tác động tới người dùng.

## 13. Giám sát và xử lý khi tín hiệu thay đổi

### 13.1. Trước, trong và sau xác thực

| Thời điểm | Việc cần làm |
| --- | --- |
| **Trước xác thực** | Thu tín hiệu cần thiết, áp mức tối thiểu và chính sách chặn, giới hạn thử sai |
| **Trong xác thực** | Chọn phương thức phù hợp, xác minh chứng cứ thực tế, bảo vệ chống phishing/replay |
| **Khi cấp phiên** | Ghi trạng thái assurance, thời điểm xác thực, quyền và tuổi phiên; không tin claim do client tự khai |
| **Trong phiên** | Theo dõi rủi ro mới, thực thi quyền từng request, yêu cầu step-up hoặc thu hồi khi cần |
| **Khi recovery/thay yếu tố** | Yêu cầu kiểm tra tương xứng; cảnh báo và audit; vô hiệu phiên/credential nghi ngờ |

### 13.2. Khi risk engine gặp sự cố hoặc gây báo sai hàng loạt

1. Xác định phạm vi: hệ thống nào, loại người dùng nào, tín hiệu nào bị sai.
2. Giữ **mức xác thực bắt buộc và quyền truy cập**; không tắt MFA như một biện pháp khắc phục tạm mặc định.
3. Kích hoạt chính sách dự phòng đã phê duyệt hoặc kênh hỗ trợ có kiểm soát.
4. Xử lý nguồn dữ liệu, mô hình, đồng bộ thời gian và thay đổi gần đây.
5. Kiểm tra xem có truy cập nhầm, cấp quyền sai hoặc người dùng bị khóa bất hợp lý không.
6. Ghi nhận sự cố, đánh giá tác động quyền riêng tư và theo dõi sau khắc phục.

Một hệ thống đánh giá rủi ro tốt phải có **giải thích được quyết định**, khả năng rollback policy/model và quy trình phê duyệt thay đổi rõ ràng.

## 14. Bài tập tình huống

### Bài tập 1 — Chọn yếu tố hay tín hiệu

Phân loại: (a) mật khẩu, (b) IP công ty, (c) chữ ký FIDO2 từ credential đã đăng ký, (d) cookie known-device, (e) mã TOTP từ authenticator đã ràng buộc, (f) quốc gia suy từ IP, (g) nhịp gõ phím được mô hình chấm bất thường. Với mỗi mục, ghi nó là **yếu tố/bằng chứng xác thực**, **risk signal**, hay **trạng thái phiên**, và giải thích căn cứ.

### Bài tập 2 — Risk thấp nhưng chưa đủ AAL

Hệ thống tài chính quy định chức năng đổi người nhận thanh toán cần AAL2. Người dùng nhập mật khẩu từ IP/thiết bị quen, risk score rất thấp. Thiết kế quyết định đúng và chỉ ra kết luận sai nếu website coi IP là yếu tố sở hữu.

### Bài tập 3 — Thiết bị mới, người dùng hợp lệ

Nhân viên dùng laptop mới khi đi công tác; fingerprint, IP và múi giờ đổi. Người dùng có khóa bảo mật đã đăng ký. Hãy thiết kế luồng step-up phù hợp mà không dựa vào việc người dùng phải trở về văn phòng.

### Bài tập 4 — Credential mạnh nhưng session yếu

Người dùng có phiên AAL2 vừa đăng nhập bằng phương thức chống phishing; sau đó một session token bị lộ trên thiết bị quen. Giải thích vì sao chấm risk thấp theo thiết bị không giải quyết session theft và đề xuất kiểm soát bổ sung.

### Bài tập 5 — Recovery là đường vòng

Luồng chính dùng MFA nhưng chức năng đổi số điện thoại recovery cho phép thực hiện khi IP quen và chỉ nhập mật khẩu. Xác định ranh giới tin cậy bị hạ thấp và đề xuất policy thay thế.

### Bài tập 6 — Công bằng và quyền riêng tư

Một mô hình liên tục chặn người dùng VPN và người dùng công nghệ hỗ trợ vì fingerprint/nhịp gõ khác lịch sử. Hãy nêu cách đánh giá false positive, giảm dữ liệu thu thập và bổ sung đường xác thực thay thế vẫn giữ mức assurance.

### Bài tập 7 — SSO và step-up

Một ứng dụng nhận token IdP nhưng không có bằng chứng người dùng vừa xác thực bằng MFA ở mức được yêu cầu. Thiết kế cách RP quyết định truy cập bình thường và truy cập chức năng quản trị; chỉ ra thông tin hoặc quy trình cần thêm.

### Bài tập 8 — Kiểm thử khi risk engine ngừng hoạt động

Thiết kế ba ca kiểm thử cho risk engine timeout: (1) tài nguyên AAL1 không nhạy cảm, (2) hành động đòi AAL2, (3) chức năng thêm authenticator. Mỗi ca phải giữ mức assurance tối thiểu và có phản hồi phù hợp, không tự động đánh dấu “trusted”.

### Câu hỏi tự đánh giá

1. Phân biệt risk signal và authentication factor bằng một câu.
2. Vì sao IP quen không chứng minh sở hữu thiết bị?
3. Cookie nhận diện thiết bị khác gì bằng chứng chữ ký challenge từ private key?
4. Risk score thấp có nâng một phiên chỉ dùng mật khẩu lên AAL2 không?
5. Step-up authentication là gì và khi nào cần?
6. Vì sao thiết bị mới không đủ để kết luận gian lận?
7. Behavioral biometrics dùng để chấm rủi ro có tự là yếu tố sinh trắc đạt chuẩn không?
8. Trong SSO, vì sao “đã đăng nhập tại IdP” chưa đủ cho mọi hành động của RP?
9. Khi risk engine lỗi, điều gì không được phép bị hạ?
10. Tại sao phải đánh giá false positive và tác động quyền riêng tư cùng hiệu quả phát hiện?

## 15. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** Mật khẩu là bằng chứng kiến thức; chữ ký FIDO2 đã xác minh là bằng chứng kiểm soát authenticator; TOTP từ authenticator đã đăng ký là bằng chứng liên quan yếu tố sở hữu. IP, geolocation, cookie known-device và nhịp gõ dùng cho chấm bất thường là **risk signals**, không tự thành yếu tố mới.

**Bài 2:** Risk thấp **không** cho phép cấp quyền AAL2 khi mới chỉ có mật khẩu. Yêu cầu xác minh thêm một yếu tố khác phù hợp hoặc dùng authenticator đa yếu tố; kiểm tra bằng chứng ở phía verifier.

**Bài 3:** Đừng chặn cứng vì quốc gia/thiết bị lạ. Yêu cầu FIDO2/WebAuthn đã ràng buộc tài khoản, áp chính sách chống phishing và quan sát rủi ro còn lại; cung cấp hỗ trợ phù hợp nếu người dùng hợp lệ gặp khó khăn.

**Bài 4:** Token phiên bị đánh cắp là vấn đề **sau xác thực**. Device fingerprint quen không chứng minh người đang sử dụng session là chủ tài khoản. Cần session lifetime/revocation, bảo vệ cookie, step-up trước thao tác nhạy cảm và giám sát.

**Bài 5:** Hành động đổi recovery có thể mở đường thay yếu tố và chiếm tài khoản. IP quen chỉ là ngữ cảnh; cần reauthentication/step-up, thông báo, audit và quy trình thu hồi thích hợp.

**Bài 7:** RP phải phân biệt **token hợp lệ** với **mức assurance phù hợp**. Khi chính sách yêu cầu mức xác thực cao hơn hoặc mới hơn, RP phải nhận được và xác minh thông tin đáng tin từ IdP hoặc yêu cầu step-up.

**Bài 8:** Khi risk engine mất kết nối, hệ thống không được mặc định rủi ro thấp để bỏ yếu tố bắt buộc. Có thể áp dụng fallback đã phê duyệt, yêu cầu xác thực mạnh hoặc tạm từ chối thao tác nhạy cảm, tùy loại tài nguyên.

Một câu trả lời đạt yêu cầu phải:

- Phân loại đúng **yếu tố, tín hiệu, phiên và độ nhạy cảm của hành động**.
- Giữ **mức xác thực tối thiểu** độc lập với risk score.
- Chọn step-up/deny dựa trên policy và bằng chứng được xác minh.
- Đề cập **false positives, spoofing, quyền riêng tư, recovery và khả năng tiếp cận**.
- Kiểm thử cả **backend và các đường đăng nhập phụ**, không chỉ giao diện hiển thị challenge.

## 16. Tổng kết

**Xác thực thích ứng** dùng dữ liệu như IP, vị trí, dấu hiệu thiết bị, thời gian và hành vi để điều chỉnh cách kiểm soát một yêu cầu đăng nhập hoặc phiên truy cập. Những dữ liệu này rất hữu ích cho **phát hiện bất thường**, nhưng **không phải yếu tố xác thực** và **không tự thay đổi AAL**.

Thiết kế tốt phải luôn tách: **(1) mức assurance tối thiểu của tài nguyên; (2) bằng chứng xác thực người dùng thật sự đã cung cấp; (3) rủi ro của ngữ cảnh hiện tại; (4) quyền và tuổi phiên**. Rủi ro cao có thể kích hoạt step-up, hạn chế, thu hồi hoặc từ chối. Rủi ro thấp chỉ có thể giảm những thách thức **không cần thiết** khi phiên và bằng chứng sẵn có **đã đủ theo chính sách**.

Hãy nhớ công thức tư duy: **tín hiệu rủi ro điều chỉnh quyết định; authenticator và giao thức xác thực tạo bằng chứng**. Không thay thế hai vai trò này cho nhau — dù giao diện đăng nhập trông thuận tiện đến đâu.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL, tín hiệu gian lận, xác thực lại, các yêu cầu verifier.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): tín hiệu gian lận không thay AAL hoặc thay yếu tố, điều kiện AAL1–3.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session monitoring, các tín hiệu ngữ cảnh, timeout và kiểm soát quyền riêng tư.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): adaptive/risk-based authentication, reauthentication và bảo vệ đăng nhập.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn yếu tố, risk-based MFA, phishing và recovery.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời session, cookie và thu hồi.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): bằng chứng mật mã, RP ID, origin, challenge và user verification.
