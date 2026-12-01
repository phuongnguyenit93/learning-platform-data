# Chính sách ngoại lệ, phương thức dự phòng và nguy cơ hạ cấp bảo vệ

Một tổ chức yêu cầu quản trị viên đăng nhập bằng khóa bảo mật FIDO2 chống phishing. Khi mất khóa, quản trị viên gọi bộ phận hỗ trợ và được cấp quyền đăng nhập chỉ bằng mã SMS. Kẻ tấn công không cần vượt qua FIDO2: họ chỉ cần mạo danh người mất khóa, chiếm số điện thoại hoặc khai thác quy trình hỗ trợ. **Đường dự phòng yếu hơn có thể trở thành đường tấn công chính**, dù đăng nhập thông thường được bảo vệ rất tốt.

Mặt khác, chính sách không cho phép bất kỳ phương án dự phòng nào cũng có vấn đề: người mất thiết bị, người không thể dùng sinh trắc học hoặc nhân viên xử lý sự cố hạ tầng có thể bị khóa khỏi hệ thống. Chính sách tốt phải giải quyết đồng thời **tính sẵn sàng, khả năng tiếp cận và mức bảo đảm xác thực**, chứ không chỉ ép mọi người dùng một phương thức.

Bài học thuộc chương **Lựa chọn phương thức và chính sách**, trong mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` với mục tiêu hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Nội dung là bảo mật tổng quát, **không phụ thuộc ngôn ngữ lập trình, phần mềm hay nhà cung cấp cụ thể**.

Sau bài này, bạn có thể:

- Phân biệt **fallback**, **ngoại lệ**, **khôi phục tài khoản**, **xác thực nâng mức** và **truy cập khẩn cấp**.
- Phát hiện đường hạ cấp bảo vệ từ FIDO2/passkey sang OTP, email, SMS hoặc thao tác hỗ trợ không đủ chặt chẽ.
- Chọn phương thức thay thế dựa trên rủi ro tài khoản, quyền truy cập, mức xác thực và khả năng tiếp cận.
- Xây dựng quy trình ngoại lệ có xác minh, phê duyệt, phạm vi giới hạn, thời hạn, ghi nhận và thu hồi.
- Thiết kế phương án mất thiết bị và truy cập khẩn cấp mà không tạo cửa hậu thường trực.
- Kiểm thử các đường đăng nhập, đăng ký lại MFA, phiên đang tồn tại và hoạt động khi nhà cung cấp danh tính gặp sự cố.

## 1. Bài toán cần giải: không chỉ có một đường đăng nhập

Một tài khoản thường có nhiều đường dẫn tới quyền truy cập:

```mermaid
flowchart TD
    A["Yêu cầu truy cập tài khoản"] --> B{"Đường nào được sử dụng?"}
    B --> C["Đăng nhập chính: FIDO2/passkey"]
    B --> D["Phương thức dự phòng đã đăng ký"]
    B --> E["Quên/mất mọi trình xác thực"]
    B --> F["Ngoại lệ hoặc truy cập khẩn cấp"]
    C --> G["Kiểm tra điều kiện chính sách"]
    D --> G
    E --> G
    F --> G
    G --> H{"Mức bảo đảm, quyền và rủi ro phù hợp?"}
    H -->|Có| I["Cấp đúng phạm vi truy cập"]
    H -->|Không| J["Từ chối hoặc chỉ cho phép quy trình phục hồi hạn chế"]
```

Đánh giá bảo mật chỉ ở nhánh đăng nhập chính là chưa đủ. Một người tấn công thường lựa chọn **nhánh dễ vượt qua nhất mà vẫn đạt được mục tiêu**. Nếu đăng nhập bằng passkey yêu cầu thiết bị đáng tin nhưng quy trình “Tôi mất passkey” chỉ hỏi ngày sinh, giá trị phòng vệ của passkey bị suy giảm đáng kể.

Điều này không có nghĩa hệ thống phải cấm mọi phương án yếu hơn trong mọi hoàn cảnh. Nghĩa là **mỗi nhánh phải có chính sách quyền, kiểm tra và giới hạn riêng**, không tự động nhận toàn bộ đặc quyền của nhánh mạnh nhất.

## 2. Năm khái niệm không được đánh đồng

| Khái niệm | Khi nào xảy ra? | Mục tiêu | Câu hỏi kiểm soát |
| --- | --- | --- | --- |
| **Phương thức dự phòng (*fallback*)** | Người dùng không thể hoặc không muốn dùng phương thức chính | Xác thực bằng trình xác thực khác đã được chấp nhận | Phương thức đó có đủ bảo đảm cho hành động yêu cầu không? |
| **Ngoại lệ chính sách (*exception*)** | Trường hợp được phép tạm khác chính sách chuẩn | Duy trì công việc trong giới hạn đã phê duyệt | Ai duyệt, phạm vi nào, trong bao lâu và ai giám sát? |
| **Khôi phục tài khoản (*account recovery*)** | Người dùng mất quyền kiểm soát các trình xác thực cần thiết | Thiết lập lại quyền sử dụng tài khoản và đăng ký yếu tố mới | Làm sao xác định người yêu cầu thực sự có quyền khôi phục? |
| **Xác thực nâng mức (*step-up*)** | Phiên hiện tại chưa đủ mạnh hoặc chưa đủ mới cho thao tác nhạy cảm | Yêu cầu bằng chứng mạnh hơn hoặc xác thực lại | Yếu tố nào đã được kiểm tra, lúc nào, cho hành động gì? |
| **Truy cập khẩn cấp (*break-glass*)** | Sự cố nghiêm trọng khiến luồng bình thường không khả dụng | Phục hồi dịch vụ thiết yếu trong điều kiện kiểm soát | Cơ chế khẩn cấp có hoạt động độc lập và được kiểm toán không? |

**Fallback không đồng nghĩa ngoại lệ.** Một khóa bảo mật dự phòng đã đăng ký và đáp ứng cùng yêu cầu chống phishing có thể là phương thức bình thường, không cần nới chính sách. Ngược lại, việc tạm chấp nhận SMS để thay thế yêu cầu FIDO2 là **thay đổi mức bảo vệ** và phải được quyết định theo rủi ro, không âm thầm coi là tương đương.

**Recovery không đồng nghĩa cấp ngay một phiên đầy đủ.** Hệ thống có thể chỉ cho phép thực hiện bước **đăng ký lại trình xác thực**, rồi bắt buộc đăng nhập lại với mức bảo đảm yêu cầu trước khi truy cập tài nguyên.

## 3. Nhận diện nguy cơ hạ cấp bảo vệ

*Authentication downgrade* trong bài này là tình huống một yêu cầu đáng lẽ phải đáp ứng điều kiện xác thực mạnh lại được chấp nhận qua **một đường yếu hơn**, chẳng hạn do fallback, ngoại lệ, cấu hình không nhất quán hoặc quy trình khôi phục.

Hạ cấp có thể là quyết định vận hành có kiểm soát trong tình huống đặc biệt; rủi ro xuất hiện khi hệ thống **không nhận biết, không giới hạn hoặc không giám sát** việc hạ mức bảo vệ.

### Ba dạng hạ cấp hay gặp

**1. Hạ cấp phương thức.** Dịch vụ yêu cầu xác thực chống phishing bằng FIDO2/WebAuthn, nhưng cho phép thay bằng mã email hoặc SMS mà vẫn cấp quyền tương đương. Mã OTP có thể bị phishing hoặc chiếm qua hộp thư/SIM.

**2. Hạ cấp quy trình.** Luồng đăng nhập chính được bảo vệ tốt, nhưng helpdesk có thể xóa MFA sau khi kiểm tra tên, ngày sinh hoặc thông tin hồ sơ dễ tìm. Kẻ tấn công không cần kiểm soát thiết bị xác thực đã đăng ký.

**3. Hạ cấp phạm vi.** Ngoại lệ được cấp để khôi phục truy cập trong một phiên hỗ trợ, nhưng lại vô hiệu MFA cho toàn tài khoản, mọi thiết bị hoặc cả nhóm người dùng, thậm chí không có ngày hết hạn.

Một dạng khác là **hạ cấp theo kênh**: trang web yêu cầu MFA, nhưng một giao thức cũ, ứng dụng di động, API hoặc cửa đăng nhập quản trị vẫn cho phép mật khẩu đơn thuần. Chính sách phải đánh giá **mọi kênh đi vào cùng tài nguyên**.

### Mô hình đường yếu nhất

```mermaid
flowchart LR
    ATT["Kẻ tấn công muốn chiếm tài khoản"] --> STRONG["Đăng nhập chính có FIDO2"]
    ATT --> SUPPORT["Mạo danh để yêu cầu reset MFA"]
    ATT --> EMAIL["Chiếm hộp thư khôi phục"]
    ATT --> LEGACY["Tìm kênh đăng nhập cũ"]
    STRONG --> GOOD["Khó dùng phishing thông thường"]
    SUPPORT --> BYPASS["Nếu hỗ trợ thiếu kiểm soát"]
    EMAIL --> BYPASS
    LEGACY --> BYPASS
    BYPASS --> RISK["Có thể vượt qua chính sách mạnh"]
```

Đây là **mô hình đường tấn công**, không phải công thức xác suất. Mức bảo đảm thực tế còn phụ thuộc cách xác minh danh tính khi đăng ký, quyền của phiên được cấp, bảo vệ token và khả năng phát hiện/thu hồi sau đó.

## 4. Mức bảo đảm của các phương thức dự phòng

Các phương thức khác nhau không có cùng khả năng chống phishing, chống sao chép và chống mất thiết bị.

| Phương thức | Giá trị sử dụng làm dự phòng | Hạn chế cần ghi trong chính sách |
| --- | --- | --- |
| **Khóa bảo mật FIDO2 thứ hai đã đăng ký** | Có thể duy trì xác thực chống phishing cho người mất khóa chính | Cần đăng ký trước, lưu an toàn và thu hồi khi bị mất |
| **Passkey trên thiết bị tin cậy khác** | Cho phép tiếp tục đăng nhập mà không cần phương thức yếu hơn | Đánh giá user verification, bảo vệ thiết bị, đồng bộ và quy trình recovery |
| **TOTP từ ứng dụng đã đăng ký** | Hữu ích khi không có khóa FIDO2 và vẫn cần yếu tố thứ hai | Mã có thể bị chuyển tiếp trong phishing; không tương đương phishing-resistant MFA |
| **Push qua ứng dụng đã đăng ký** | Dễ dùng, có thể thêm number matching/ngữ cảnh | Nguy cơ MFA fatigue, phê duyệt nhầm hoặc đánh cắp thiết bị |
| **SMS OTP** | Có thể phù hợp một số nhóm người dùng khi không có lựa chọn tốt hơn | SIM swap, phishing, chuyển số, vùng không có sóng; không tự đáp ứng chính sách chống phishing |
| **Mã/link qua email** | Có ích trong một số luồng xác nhận hoặc recovery | Hộp thư có thể đã bị chiếm hoặc phụ thuộc cùng mật khẩu/phiên; không tự chứng minh yếu tố độc lập |
| **Mã khôi phục một lần** | Cứu tài khoản khi mất thiết bị | Là bằng chứng nhạy cảm, có thể bị sao chép; bảo vệ và giới hạn như một đường phục hồi |
| **Kiểm tra qua bộ phận hỗ trợ** | Xử lý trường hợp không còn phương thức tự phục vụ | Dễ bị social engineering; yêu cầu quy trình xác minh, phê duyệt, audit riêng |

**Một mã khôi phục không tự động là MFA.** Nó có thể là công cụ để mở một luồng phục hồi có giới hạn, nhưng không nhất thiết thay thế được hai loại yếu tố độc lập hoặc một trình xác thực chống phishing. Cách dùng phải do chính sách quy định rõ.

### Đánh giá “đủ mạnh” không chỉ đếm yếu tố

Một quyết định nên xét đồng thời:

- **Loại yếu tố:** kiến thức, sở hữu/kiểm soát, sinh trắc; có đủ độc lập theo thiết kế không?
- **Chống phishing:** có ràng buộc bằng chứng với dịch vụ hợp lệ, như WebAuthn/FIDO2 triển khai đúng, hay mã có thể bị chuyển tiếp?
- **Trạng thái trình xác thực:** đã đăng ký từ trước, còn được tin cậy, có dấu hiệu mất hoặc bị sao chép không?
- **Mức tin cậy của việc khôi phục:** bằng chứng nào chứng minh người yêu cầu có quyền, có phụ thuộc cùng tài khoản đang bị nghi xâm phạm không?
- **Quyền và tài nguyên:** đang truy cập dữ liệu thông thường, thao tác tài chính hay quyền quản trị?
- **Độ mới của xác thực:** người dùng mới xác thực hay chỉ dùng một phiên cũ?

Các mức bảo đảm theo NIST hoặc quy định ngành cần được áp dụng **đúng phiên bản tiêu chuẩn và hồ sơ tuân thủ cụ thể**. Không thể gắn nhãn “AAL2” hoặc “AAL3” cho cả tài khoản chỉ từ việc nhà cung cấp bật tùy chọn MFA.

## 5. Bắt đầu chính sách bằng dữ liệu và rủi ro

Thay vì quyết định “mọi người được dùng SMS khi mất khóa”, hãy lập **bảng chính sách theo nhóm tài khoản và hành động**.

| Nhóm rủi ro | Ví dụ | Đăng nhập thường lệ | Khi mất phương thức chính |
| --- | --- | --- | --- |
| **Thông thường** | Người dùng đọc thông tin ít nhạy cảm | MFA phù hợp theo chính sách dịch vụ | Có thể dùng phương thức đã đăng ký khác hoặc recovery có kiểm soát |
| **Nhạy cảm** | Hồ sơ cá nhân, tài chính, dữ liệu khách hàng | MFA mạnh, ưu tiên chống phishing nếu phù hợp rủi ro | Fallback có đánh giá; hạn chế thao tác nhạy cảm cho đến khi khôi phục bảo đảm |
| **Đặc quyền** | Quản trị IAM, hệ thống, dữ liệu trọng yếu | Xác thực chống phishing và kiểm soát phiên tương ứng | Ưu tiên trình xác thực dự phòng cùng mức; nếu không có thì quy trình khẩn cấp/khôi phục riêng, không tự hạ xuống SMS |

Bảng là **khung đánh giá**, không phải phân loại bắt buộc của một tiêu chuẩn. Những hệ thống có quy định pháp lý, yêu cầu khách hàng hoặc chuẩn ngành phải dùng tiêu chí cụ thể của họ.

### Giữ riêng “được xác minh” và “được phép”

Trong một luồng ngoại lệ, có thể người dùng được xác định là có quyền sở hữu tài khoản, nhưng **chưa có đủ mức xác thực** để truy cập tất cả tài nguyên.

Ví dụ:

```text
Yêu cầu: mất khóa bảo mật, cần đăng ký lại khóa.
Bằng chứng hiện có: đã qua quy trình recovery được phê duyệt.
Quyền cấp tạm: chỉ vào trang quản lý trình xác thực.
Không cấp tạm: truy xuất dữ liệu nhạy cảm, tạo API key, thay quyền người khác.
Sau khi đăng ký khóa mới: yêu cầu xác thực lại theo chính sách chính.
```

Đây là cách **khôi phục khả năng truy cập** mà không biến bằng chứng phục hồi thành phiên quản trị đầy đủ.

## 6. Thiết kế quy trình ngoại lệ có thể kiểm toán

Ngoại lệ là một **quyết định rủi ro có thời hạn**, không phải nút bật/tắt MFA theo yêu cầu của bất kỳ nhân viên hỗ trợ nào.

### 6.1. Các trường cần có trong yêu cầu

| Trường | Mục đích |
| --- | --- |
| Người/tài khoản cần ngoại lệ | Xác định đúng đối tượng, tránh áp dụng cho nhóm rộng |
| Lý do | Mất thiết bị, lỗi kỹ thuật, hạn chế khả năng tiếp cận, sự cố hệ thống |
| Phương thức chính không sử dụng được | Để phân biệt lỗi tạm với trình xác thực bị mất/đánh cắp |
| Tài nguyên và thao tác cần thực hiện | Giới hạn mức đặc quyền thực tế |
| Bằng chứng đã xác minh quyền yêu cầu | Không tin dữ liệu do người yêu cầu tự khai báo một mình |
| Phương thức thay thế được đề xuất | Đánh giá nguy cơ hạ cấp và độc lập yếu tố |
| Người phê duyệt và người thực hiện | Phân tách trách nhiệm nếu mức rủi ro yêu cầu |
| Thời điểm bắt đầu, hết hạn, điều kiện thu hồi | Tránh ngoại lệ tồn tại vô thời hạn |
| Kế hoạch khôi phục chuẩn | Xác định khi nào phải đăng ký lại MFA và đóng ngoại lệ |
| Log, cảnh báo và người theo dõi | Có bằng chứng thực hiện và khả năng ứng cứu |

Không ghi **mã OTP, recovery code, seed, private key hoặc mật khẩu** vào ticket để “làm bằng chứng”. Ticket nên chứa mã sự kiện, kết quả kiểm tra và tham chiếu được bảo vệ, không chứa chính bí mật xác thực.

### 6.2. Quy trình ra quyết định

```mermaid
flowchart TD
    A["Người dùng yêu cầu ngoại lệ"] --> B["Xác định danh tính/tài khoản và nguyên nhân"]
    B --> C{"Có phương thức dự phòng đủ mạnh đã đăng ký?"}
    C -->|Có| D["Dùng fallback bình thường, không tạo ngoại lệ"]
    C -->|Không| E["Đánh giá rủi ro tài khoản và tài nguyên"]
    E --> F{"Có thể phục hồi an toàn theo quy trình chuẩn?"}
    F -->|Có| G["Recovery với quyền hạn chế"]
    F -->|Không| H["Đề xuất ngoại lệ có scope, thời hạn, owner"]
    H --> I{"Được người có thẩm quyền phê duyệt?"}
    I -->|Không| X["Từ chối / nâng cấp xử lý sự cố"]
    I -->|Có| J["Cấp quyền tạm tối thiểu, ghi audit và cảnh báo"]
    J --> K["Đăng ký lại phương thức mạnh và xác minh"]
    K --> L["Thu hồi ngoại lệ và phiên tạm, đóng hồ sơ"]
    G --> K
```

Các bước xác minh và phê duyệt cần **độc lập với kênh có thể đang bị tấn công**. Chẳng hạn không nên chỉ dựa vào email “Tôi mất điện thoại” gửi từ hộp thư có dấu hiệu bị chiếm, rồi cho đặt lại OTP qua chính email đó.

### 6.3. Nguyên tắc hạn chế quyền

- **Theo cá nhân:** cấp cho tài khoản cụ thể, không miễn MFA cho một nhóm nếu chỉ một người gặp lỗi.
- **Theo mục đích:** chỉ những hành động cần để giải quyết sự cố hoặc đăng ký trình xác thực mới.
- **Theo thời gian:** ngoại lệ có ngày/giờ hết hạn hoặc điều kiện kết thúc rõ ràng; không mặc định gia hạn.
- **Theo phạm vi:** nếu chỉ cần truy cập một ứng dụng, không mở toàn bộ hệ thống SSO hoặc mọi API.
- **Theo giám sát:** ghi lại hoạt động, cảnh báo tới bên chịu trách nhiệm và có đường vô hiệu hóa ngay.

Ngưỡng thời gian không có một giá trị phù hợp cho mọi tổ chức. Một cửa sổ vài phút có thể hợp lý với cấp lại yếu tố; một sự cố diện rộng có thể cần cơ chế khác. **Chọn thời hạn theo rủi ro và nhu cầu đã xác minh**, không sao chép một con số từ ví dụ.

### 6.4. Hết hạn ngoại lệ phải có hiệu lực thực sự

Xóa cờ `exempt_from_mfa` sau khi hết hạn **chưa đủ** nếu người dùng vẫn đang giữ một cookie hoặc access token cấp trong lúc ngoại lệ còn hiệu lực.

Cần định nghĩa rõ:

1. Khi hết hạn, **không được phát thêm phiên mới** dựa trên ngoại lệ.
2. Những phiên/token được cấp với mức xác thực hạ cấp phải được **hết hạn, thu hồi hoặc bị hạn chế** theo chính sách.
3. Trước hành động đặc quyền, hệ thống phải kiểm tra **mức/độ mới xác thực** chứ không chỉ nhìn trạng thái đã đăng nhập.
4. Ghi được bằng chứng ngoại lệ đã được đóng và người dùng đã trở lại chính sách chuẩn.

Điều này đặc biệt quan trọng khi các ứng dụng liên kết SSO có vòng đời phiên riêng với nhà cung cấp danh tính.

## 7. Bảo vệ luồng mất thiết bị và khôi phục tài khoản

Đây là điểm kẻ tấn công thường nhắm vào vì người dùng hợp lệ cũng cần được giúp đỡ.

### 7.1. Khi người dùng vẫn có trình xác thực dự phòng

Quy trình nên ưu tiên:

1. Người dùng dùng **khóa FIDO2 thứ hai hoặc passkey trên thiết bị tin cậy khác** đã đăng ký.
2. Dịch vụ kiểm tra chính sách xác thực và quyền của người yêu cầu.
3. Người dùng gỡ/thu hồi trình xác thực đã mất nếu cần; đăng ký phương thức thay thế mới.
4. Dịch vụ thông báo các thay đổi bảo mật và xem xét phiên hiện có nếu thiết bị bị đánh cắp.

Nếu fallback có cùng mức bảo đảm, không nhất thiết có ngoại lệ. Nhưng phải xác định **thiết bị dự phòng có còn an toàn và thuộc đúng người không**, nhất là khi cùng hệ sinh thái đồng bộ đã bị nghi xâm phạm.

### 7.2. Khi mất mọi trình xác thực

Đây là **account recovery** với rủi ro cao hơn đăng nhập thường lệ. Hệ thống phải có quy trình xác minh quyền sở hữu tài khoản phù hợp mức rủi ro, không chỉ hỏi thông tin hồ sơ.

Những biện pháp có thể kết hợp:

- Sử dụng recovery code đã phát hành trước và được bảo vệ, với giới hạn thử, dùng một lần theo chính sách.
- Kiểm tra những yếu tố hoặc kênh liên lạc **đã xác lập từ trước** mà chưa bị nghi chiếm.
- Xác minh theo quy trình tổ chức có kiểm soát (ví dụ đối chiếu trực tiếp tại nơi làm việc), phù hợp quyền riêng tư và yêu cầu danh tính.
- Áp dụng phê duyệt độc lập, thời gian chờ và thông báo qua kênh hiện có cho thay đổi có rủi ro cao.
- Cấp **quyền phục hồi giới hạn** để đăng ký một trình xác thực mạnh mới, thay vì toàn quyền truy cập.

Không biện pháp đơn lẻ nào luôn đủ. Việc có một quản lý xác nhận danh tính qua chat, một bức ảnh giấy tờ hoặc câu hỏi cá nhân **không mặc nhiên** đáp ứng mức bảo đảm mà chính sách yêu cầu.

### 7.3. Nếu thiết bị bị đánh cắp chứ không chỉ bị mất

Ngoài đăng ký lại, cần đánh giá:

- Người khác có thể mở khóa thiết bị hoặc dùng trình xác thực đã đăng ký không?
- Các phiên ứng dụng đã đăng nhập trên thiết bị còn hiệu lực không?
- Có dấu hiệu thêm một trình xác thực khác, đổi email hoặc tạo API key không?
- Có cần thu hồi phiên, refresh token, credential cũ và thông báo sự cố không?

**Thu hồi một passkey hoặc OTP seed không tự chấm dứt mọi phiên đã được cấp trước đó.** Vòng đời phiên là một phần của kế hoạch xử lý.

## 8. Ngoại lệ khẩn cấp (*break-glass*) khác với hỗ trợ hằng ngày

Truy cập khẩn cấp tồn tại để xử lý tình huống nghiêm trọng như hệ thống xác thực tập trung bị gián đoạn, nhà cung cấp MFA không sẵn sàng hoặc một sự cố yêu cầu khôi phục quyền vận hành thiết yếu.

**Không dùng break-glass như phương thức dự phòng tiện lợi mỗi khi người dùng làm thất lạc điện thoại.** Nó cần quy trình và mức giám sát riêng.

### Thiết kế một đường khẩn cấp có kiểm soát

| Khía cạnh | Câu hỏi và nguyên tắc |
| --- | --- |
| **Độc lập hạ tầng** | Nếu IdP/MFA chính bị lỗi, đường khẩn cấp có phụ thuộc hoàn toàn vào chính hệ thống đang lỗi không? |
| **Phạm vi quyền** | Chỉ cấp quyền cần để phục hồi, không biến thành tài khoản chia sẻ dùng hàng ngày |
| **Lưu giữ bí mật** | Thông tin khẩn cấp được bảo vệ, kiểm kê và truy cập theo quy trình đã duyệt như thế nào? |
| **Điều kiện kích hoạt** | Sự cố nào đủ điều kiện; ai xác nhận và ai phê duyệt? |
| **Giám sát và cảnh báo** | Mọi lần sử dụng có thông báo, audit và được rà soát sau sự kiện không? |
| **Khôi phục sau dùng** | Có thay/thu hồi credential, kết thúc phiên, rà soát thay đổi và đóng incident không? |
| **Diễn tập** | Đường truy cập có được thử an toàn định kỳ mà không làm lộ credential không? |

Trong một số kiến trúc, tài khoản khẩn cấp có thể không dùng cùng yếu tố hoặc cùng nhà cung cấp MFA như tài khoản thông thường để tránh **phụ thuộc chung**. Nhưng điều đó **không có nghĩa bỏ mọi yếu tố bảo vệ**: phải có kiểm soát thay thế mạnh và phù hợp mô hình rủi ro, như phương thức xác thực độc lập, bảo quản an toàn, phê duyệt và giám sát.

### Nguy cơ tài khoản khẩn cấp trở thành cửa hậu

Một tài khoản break-glass không được giám sát có thể bị lạm dụng lâu dài. Cần phát hiện các dấu hiệu:

- Đăng nhập khi không có sự cố hợp lệ.
- Sử dụng ngoài cửa sổ được phê duyệt.
- Tạo thêm tài khoản, credential hoặc quyền truy cập vĩnh viễn.
- Không thu hồi phiên/khóa sau khi hoàn tất phục hồi.
- Tài khoản khẩn cấp được dùng cho công việc hằng ngày để tránh MFA.

Sau mỗi lần sử dụng, phải rà soát **hành động thực hiện, ảnh hưởng, phiên còn tồn tại và trạng thái bảo vệ trở lại**.

## 9. Phương thức thay thế cho khả năng tiếp cận

Không phải mọi người đều có thể dùng sinh trắc học, nhận SMS, mang điện thoại thông minh hoặc chạm một loại khóa bảo mật. Nếu ép một phương thức duy nhất, người dùng hợp lệ có thể bị loại trừ hoặc tìm cách dùng chung tài khoản.

**Khả năng tiếp cận cần được thiết kế từ đầu**, không nên xem là “ngoại lệ bảo mật” vô thời hạn chỉ vì người dùng có hạn chế về thiết bị hoặc thao tác.

Ví dụ lựa chọn:

- Trình xác thực FIDO2 có **PIN** thay cho vân tay nếu phù hợp.
- Khóa bảo mật với hình thức kết nối và thao tác tương thích khả năng của người dùng.
- Passkey trên thiết bị khác đã đăng ký, với bảo vệ người dùng và thiết bị phù hợp.
- Phương thức dự phòng được tổ chức đánh giá và đáp ứng yêu cầu công việc, cùng các kiểm soát bù khi cần.

Một hệ thống tốt cung cấp **nhiều con đường đủ bảo đảm** thay vì một đường mạnh và một “cửa hậu” yếu. Người dùng không nên buộc phải tiết lộ tình trạng sức khỏe hoặc đặc điểm nhạy cảm cho nhiều bên để xin một phương thức tương đương đã được chính sách cho phép.

## 10. Chính sách dưới dạng hợp đồng quyết định

Một nhóm bảo mật có thể mô tả yêu cầu ở mức khái niệm, độc lập sản phẩm:

```yaml
# Ví dụ chính sách minh họa, KHÔNG phải cấu hình mặc định của IdP
policy: privileged-operations
protected_actions:
  - manage_identity_providers
  - change_mfa_settings
  - create_privileged_api_keys
normal_authentication:
  phishing_resistant: true
  user_verification: required
  freshness: organization_defined
accepted_fallback:
  - second_registered_phishing_resistant_authenticator
recovery:
  mode: restricted_reenrollment_only
  independent_review: required
exception:
  default: deny
  require_approval: true
  require_expiration: true
  scope: single_account_and_approved_actions
  revoke_exception_sessions_on_expiration: true
audit:
  record_request_approval_use_and_closure: true
  never_record_otp_or_recovery_secrets: true
```

Ví dụ trên là **tài liệu chính sách**, không phải cú pháp có thể nhập nguyên vào một sản phẩm IAM bất kỳ. Những từ như `organization_defined` đòi hỏi tổ chức xác định điều kiện cụ thể trước khi thực thi.

### Quy tắc quyết định có thể đọc được

```text
Nếu phương thức hiện tại đáp ứng yêu cầu bảo đảm của hành động:
    Cho phép nếu tài khoản cũng có đúng quyền truy cập.
Ngược lại, nếu có fallback đã đăng ký đáp ứng cùng yêu cầu:
    Yêu cầu xác thực bằng fallback đó.
Ngược lại, nếu người dùng cần recovery:
    Chỉ cho phép luồng khôi phục có xác minh, phạm vi hạn chế.
Ngược lại, nếu có ngoại lệ đã được duyệt và còn hiệu lực:
    Chỉ cấp quyền đúng scope/thời hạn của ngoại lệ.
Ngược lại:
    Từ chối và cung cấp đường hỗ trợ chính thức.
```

Một hệ thống triển khai cần bảo đảm **quyết định này được kiểm tra ở nơi bảo vệ tài nguyên**, không chỉ bằng việc ẩn nút trên giao diện. Nếu UI chặn mà API vẫn cho hành động đặc quyền, chính sách chưa được cưỡng chế.

### Phân biệt xác thực lại với đổi phương thức

Khi thao tác nhạy cảm đòi **xác thực mới hơn**, cần dùng thông tin thời điểm và phương thức xác thực thực sự được IdP/RP xác minh. Một phiên mở từ hôm trước không trở nên “mới” chỉ nhờ tải lại trang.

Nếu dùng SSO/OIDC, có thể có những thông tin như `auth_time`, `acr`, `amr` tùy giao thức và thỏa thuận giữa các bên. **Không tin giá trị do client tự khai báo**, và đừng cho rằng tên claim hiện diện đồng nghĩa đã đáp ứng chính sách nếu chưa kiểm tra issuer, audience và ngữ nghĩa được cam kết.

## 11. Kiểm thử để phát hiện hạ cấp không chủ ý

Kiểm thử ngoại lệ không chỉ kiểm tra người hợp lệ có lấy lại tài khoản được hay không; cần xác minh **người không đủ điều kiện không nhận được quyền cao hơn**. Dùng tài khoản thử và môi trường được cấp phép, không giả mạo yêu cầu hỗ trợ thực của người khác.

| Tình huống thử | Kết quả cần có |
| --- | --- |
| Người dùng có khóa dự phòng đã đăng ký | Có thể dùng fallback phù hợp mà không tắt yêu cầu MFA của tài khoản |
| Người mất mọi yếu tố, chưa qua recovery | Không cấp phiên đầy đủ chỉ qua một mã email hoặc lời tự khai |
| Người dùng hoàn thành recovery hạn chế | Chỉ được đăng ký lại trình xác thực, chưa được dùng chức năng đặc quyền nếu thiếu xác thực chính |
| Nhân viên hỗ trợ không có quyền duyệt | Không thể tự tạo ngoại lệ hoặc xóa MFA bằng thao tác đơn lẻ |
| Ngoại lệ chỉ cho một ứng dụng | API/ứng dụng khác không tự chấp nhận ngoại lệ |
| Ngoại lệ đã hết hạn | Không phát sinh phiên mới dựa vào ngoại lệ; phiên tạm cũ được xử lý theo chính sách |
| Một phương thức kém chống phishing được dùng | Không qua được gate bắt buộc phishing-resistant cho hành động đặc quyền |
| Phương thức chính bị mất và có dấu hiệu đánh cắp thiết bị | Kiểm tra credential/phiên bị ảnh hưởng và các thay đổi bảo mật đáng ngờ |
| IdP hoặc MFA chính bị gián đoạn | Quy trình khẩn cấp hoạt động theo thiết kế và có audit, không mở cửa mặc định cho mọi tài khoản |
| Giao diện chặn nhưng API được gọi trực tiếp | API thực thi cùng chính sách, không cấp quyền vượt qua |
| Người dùng dùng công cụ hỗ trợ tiếp cận | Có phương thức an toàn khả dụng, không buộc rơi vào cửa hậu yếu |

### Bằng chứng nên lưu

Giữ mã yêu cầu, tài khoản/phạm vi đã che thông tin không cần thiết, lý do, kết quả xác minh quyền, người duyệt, thời gian, thao tác được cấp, sự kiện sử dụng, thời điểm đóng và kết quả thu hồi. Không lưu mã OTP, QR cấp phát, recovery code hoặc token phiên trong báo cáo.

Theo dõi thêm **số ngoại lệ còn hoạt động, ngoại lệ quá hạn, tần suất recovery, phương thức dự phòng được dùng, số phiên đặc quyền phát sinh từ ngoại lệ và tỷ lệ sự cố liên quan helpdesk**. Chỉ số cần được diễn giải cẩn trọng để không biến nhu cầu hỗ trợ hợp lệ thành dấu hiệu gian lận mặc định.

## 12. Tình huống thực tế: mất khóa FIDO2 trong ca trực

### Bối cảnh

Một quản trị viên chịu trách nhiệm khắc phục gián đoạn dịch vụ nhưng mất khóa bảo mật chính. Tài khoản có quyền thay đổi cấu hình hệ thống và chính sách yêu cầu xác thực chống phishing.

### Phương án A — Có khóa dự phòng

Quản trị viên sử dụng khóa dự phòng đã đăng ký và đáp ứng chính sách; hệ thống cho đăng nhập bình thường, sau đó thu hồi khóa bị mất và đăng ký khóa mới với xác thực lại phù hợp.

**Đánh giá:** đây là fallback được thiết kế tốt, không cần hạ yêu cầu chống phishing.

### Phương án B — Không còn phương thức tương đương

Nhóm vận hành cân nhắc:

1. Xác minh sự cố và quyền của người yêu cầu qua **quy trình độc lập**, không chỉ qua email hoặc câu trả lời thông tin hồ sơ.
2. Xem có thể sử dụng tài khoản khẩn cấp **đã chuẩn bị và kiểm soát riêng** để phục hồi dịch vụ hay không.
3. Nếu bắt buộc cấp ngoại lệ, xác định chính xác **tài nguyên, thao tác, thời hạn và người phê duyệt**; không biến cả tài khoản thành “không cần MFA”.
4. Giám sát mọi thao tác trong thời gian ngoại lệ; hạn chế tạo credential/quyền vĩnh viễn nếu không cần thiết.
5. Khôi phục trình xác thực mạnh, thu hồi ngoại lệ và phiên liên quan, rà soát hành động sau sự cố.

**Đánh giá:** đây là quyết định rủi ro khẩn cấp, không phải phương thức đăng nhập thường lệ. Nếu chính sách hoặc quy định **không cho phép hạ mức xác thực** cho tài nguyên đó, phải dùng một con đường khẩn cấp đáp ứng kiểm soát tương ứng hoặc từ chối đến khi có phương án hợp lệ.

### Phương án C — Helpdesk gửi SMS để “thay FIDO2”

Nếu SMS được chấp nhận như điều kiện duy nhất để có lại quyền quản trị, kẻ tấn công có thể nhắm vào việc chiếm số hoặc mạo danh chủ tài khoản. Không nên xem đây là giải pháp tương đương chỉ vì SMS cũng là một loại OTP. **Tính chống phishing và ràng buộc với trình xác thực đã đăng ký là những thuộc tính khác nhau.**

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Hướng khắc phục |
| --- | --- | --- |
| “Có MFA ở luồng chính là đủ” | Recovery hoặc API cũ vẫn cho vào | Kiểm kê mọi đường truy cập và các mức bảo đảm |
| Cho SMS/email thay thế FIDO2 cho mọi tài khoản | Mất thuộc tính chống phishing của chính sách | Ưu tiên fallback cùng mức hoặc recovery hạn chế |
| Dùng câu hỏi bí mật/ngày sinh để gỡ MFA | Dễ bị mạo danh qua thông tin công khai | Xác minh quyền phục hồi theo quy trình độc lập |
| Xem recovery code là phiên quản trị đầy đủ | Bằng chứng dự phòng bị nâng quyền không cần thiết | Giới hạn quyền phục hồi và xác thực lại |
| Ngoại lệ không có ngày hết hạn | Trở thành bypass thường trực | Thời hạn, owner và kiểm tra tự động |
| Tắt MFA cho nhóm để hỗ trợ một cá nhân | Mở rộng phạm vi rủi ro | Ngoại lệ đúng tài khoản và hành động |
| Chỉ đổi cờ chính sách, không xử lý phiên tạm | Token hạ cấp có thể tiếp tục hoạt động | Thu hồi/giới hạn các phiên và token liên quan |
| Đăng ký khóa mới không yêu cầu xác minh | Kẻ chiếm phiên có thể gắn khóa của họ | Step-up, kiểm soát thay đổi và thông báo |
| Break-glass dùng hằng ngày | Mất giám sát, dễ lạm dụng | Cơ chế riêng, chỉ khi có sự cố và kiểm toán sau dùng |
| Đường khẩn cấp phụ thuộc hoàn toàn IdP đang lỗi | Khi có sự cố thì không truy cập được | Thiết kế và diễn tập theo kịch bản gián đoạn |
| Chỉ ẩn nút chức năng trong UI | API vẫn có thể bị gọi trực tiếp | Cưỡng chế chính sách tại điểm cấp quyền |
| Bắt buộc sinh trắc mà không có lựa chọn tương đương | Loại trừ người dùng, gây chia sẻ tài khoản | Phương thức thay thế đủ bảo đảm và tiếp cận được |

## 14. Bài tập tình huống

**Câu 1.** Một tổ chức yêu cầu khóa FIDO2 cho quản trị viên nhưng cho phép mã SMS khi người dùng bấm “Tôi quên khóa”. Vì sao đây là nguy cơ hạ cấp?

**Gợi ý đáp án:** SMS không có cùng khả năng chống phishing và có nguy cơ SIM swap. Nếu vẫn cấp toàn quyền quản trị, kẻ tấn công có thể bỏ qua FIDO2 bằng con đường yếu hơn.

**Câu 2.** Người dùng mất khóa chính nhưng có một khóa FIDO2 dự phòng đã đăng ký. Có nhất thiết phải tạo ngoại lệ chính sách không?

**Gợi ý đáp án:** Không. Nếu khóa dự phòng đáp ứng các yêu cầu xác thực và còn đáng tin, đó là fallback bình thường, không cần hạ mức bảo vệ.

**Câu 3.** Người dùng cung cấp recovery code hợp lệ. Hệ thống có thể mặc định cấp toàn bộ quyền quản trị không?

**Gợi ý đáp án:** Không. Quyền được cấp phụ thuộc chính sách; recovery code có thể chỉ cho phép đăng ký lại yếu tố mạnh và yêu cầu xác thực lại trước thao tác đặc quyền.

**Câu 4.** Ngoại lệ MFA hết hạn nhưng access token phát trong thời gian ngoại lệ vẫn còn được API chấp nhận. Chính sách đã hết hiệu lực thật chưa?

**Gợi ý đáp án:** Chưa hoàn toàn. Cần xử lý các phiên/token đã cấp và thực thi mức bảo đảm tại API hoặc tài nguyên bảo vệ.

**Câu 5.** Nhân viên hỗ trợ nhận email từ tài khoản đã bị nghi xâm phạm, yêu cầu xóa MFA ngay. Email có phải bằng chứng đủ không?

**Gợi ý đáp án:** Không. Kênh có thể đang bị chiếm; cần quy trình xác minh quyền độc lập với chính kênh ấy và kiểm soát phê duyệt theo rủi ro.

**Câu 6.** Một tổ chức có tài khoản break-glass duy nhất nhưng nó cũng phụ thuộc hoàn toàn vào nhà cung cấp MFA đang bị lỗi. Vấn đề là gì?

**Gợi ý đáp án:** Phụ thuộc chung khiến đường khẩn cấp không thực hiện được nhiệm vụ. Cần phương án độc lập được bảo vệ, giám sát và diễn tập phù hợp.

**Câu 7.** Một người không thể dùng vân tay do điều kiện công việc. Họ có phải xin ngoại lệ vĩnh viễn bỏ MFA không?

**Gợi ý đáp án:** Không. Nên cung cấp phương thức phù hợp như trình xác thực dùng PIN hoặc khóa bảo mật khác, đáp ứng cùng yêu cầu bảo đảm nếu khả thi.

**Câu 8.** UI yêu cầu step-up trước khi tạo API key, nhưng gọi API trực tiếp với phiên cũ vẫn tạo được. Đây là lỗi gì?

**Gợi ý đáp án:** Chính sách chỉ tồn tại ở giao diện; điểm cấp quyền phía API chưa kiểm tra mức/độ mới xác thực và quyền thao tác.

**Câu 9.** Một ngoại lệ chỉ được duyệt cho người A, ứng dụng X, trong một cửa sổ sự cố. Người B có thể đăng nhập ứng dụng Y mà không cần MFA. Cần điều tra gì?

**Gợi ý đáp án:** Kiểm tra phạm vi áp dụng và cơ chế cưỡng chế ngoại lệ; có thể cấp quá rộng cho nhóm hoặc toàn hệ thống.

**Câu 10.** Sau khi hỗ trợ người dùng đăng ký khóa mới, hệ thống chỉ xóa ticket mà không thu hồi quyền/phiên tạm. Quy trình còn thiếu gì?

**Gợi ý đáp án:** Cần thu hồi ngoại lệ và phiên liên quan, xác minh phương thức chuẩn hoạt động, thông báo thay đổi và ghi audit trước khi đóng hồ sơ.

## 15. Checklist rà soát chính sách

| Mục | Tiêu chí đạt |
| --- | --- |
| **Đường truy cập** | Đã kiểm kê đăng nhập chính, fallback, recovery, SSO, API, kênh cũ và break-glass |
| **Mức bảo đảm** | Mỗi tài khoản/hành động có yêu cầu rõ, gồm chống phishing khi cần |
| **Fallback** | Phương thức được đăng ký trước và đủ mức bảo vệ hoặc bị giới hạn quyền rõ ràng |
| **Recovery** | Xác minh quyền sở hữu độc lập, không chỉ dựa vào thông tin dễ tìm hoặc kênh nghi bị chiếm |
| **Ngoại lệ** | Có owner, lý do, scope, phê duyệt, thời hạn và kế hoạch kết thúc |
| **Quyền tạm** | Tối thiểu cần thiết; không tự cho phép mọi thao tác nhạy cảm |
| **Phiên/token** | Thu hồi hoặc hạn chế khi ngoại lệ hết hạn, đổi yếu tố hoặc phát hiện thiết bị bị chiếm |
| **Khẩn cấp** | Đường break-glass độc lập phù hợp, được bảo vệ, giám sát và diễn tập |
| **Khả năng tiếp cận** | Có lựa chọn an toàn cho người không thể dùng phương thức chính |
| **Thực thi** | Cùng chính sách được kiểm tra tại backend/API, không chỉ UI |
| **Nhật ký** | Có bằng chứng phê duyệt/sử dụng/thu hồi, không chứa OTP hoặc bí mật |
| **Kiểm thử** | Đã thử hết hạn, vượt scope, chặn hạ cấp và khôi phục sau sự cố |

## 16. Ghi nhớ

1. **Chính sách MFA mạnh đến đâu còn phụ thuộc vào các đường thay thế.** Một recovery yếu có thể làm mất lợi ích của phương thức đăng nhập chống phishing.
2. **Fallback, ngoại lệ, recovery và break-glass không phải một.** Mỗi loại có điều kiện, quyền và giám sát khác nhau.
3. **Không đánh đồng các phương thức MFA.** FIDO2/WebAuthn, TOTP, push, SMS và email khác nhau về tính độc lập và chống phishing.
4. **Ưu tiên phương thức dự phòng đã đăng ký cùng mức bảo đảm.** Khi phải phục hồi bằng đường yếu hơn, hạn chế quyền và yêu cầu quay lại phương thức chuẩn.
5. **Ngoại lệ phải có lý do, người duyệt, phạm vi, thời hạn và thu hồi.** Không biến sự cố tạm thời thành miễn MFA thường trực.
6. **Hết hạn ngoại lệ phải ảnh hưởng cả phiên/token đã cấp.** Không chỉ gỡ một checkbox chính sách.
7. **Đường khẩn cấp phải thật sự hoạt động khi hệ thống chính gặp lỗi**, đồng thời được bảo vệ và giám sát chặt.
8. **Khả năng tiếp cận là một yêu cầu thiết kế**, không phải lý do mặc định để hạ cấp xác thực.
9. **Thực thi tại điểm cấp quyền**, kiểm tra mọi giao diện/API và bảo vệ cả đăng ký mới, thay yếu tố lẫn khôi phục tài khoản.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): trình xác thực, mức bảo đảm, phục hồi tài khoản và quản lý phiên.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): yếu tố MFA, thay đổi yếu tố, recovery và chính sách dự phòng.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa): lợi ích MFA và hướng tới các phương thức có khả năng chống phishing.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey, các mô hình trình xác thực và cách bảo vệ truy cập.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, quy trình đổi thông tin đăng nhập và phòng lạm dụng.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời và thu hồi phiên, đặc biệt khi mức xác thực thay đổi.

Các ví dụ chính sách trong bài **không phải cấu hình chuẩn dùng nguyên trạng**. Khi triển khai, phải đối chiếu hệ thống danh tính, rủi ro tài nguyên, yêu cầu khả năng tiếp cận và phiên bản tiêu chuẩn/quy định đang áp dụng.
