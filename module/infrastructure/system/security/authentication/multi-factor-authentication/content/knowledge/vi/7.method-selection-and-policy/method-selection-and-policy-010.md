# Phương thức dự phòng và nguy cơ làm hạ mức bảo đảm đã yêu cầu

## 1. Tình huống: đăng nhập chính mạnh nhưng đường dự phòng yếu

Một tổ chức yêu cầu quản trị viên đăng nhập bằng khóa bảo mật FIDO2/WebAuthn có xác minh người dùng. Cách này có khả năng chống phishing nhờ ràng buộc bằng chứng với đúng dịch vụ. Tuy nhiên, trên màn hình đăng nhập lại có nút **“Dùng cách khác”** cho phép chuyển sang **mật khẩu + mã SMS**. Người có quyền kiểm soát số điện thoại hoặc lừa được người dùng đưa mã có thể tìm cách đi qua nhánh yếu hơn thay vì tấn công khóa FIDO2.

Vấn đề không nằm ở việc hệ thống hỗ trợ nhiều phương thức. Vấn đề là **một nhánh xác thực thay thế có thể được dùng để cấp cùng quyền truy cập trong khi không đạt những thuộc tính bảo mật mà tài nguyên yêu cầu**.

Điều tương tự xảy ra khi người dùng mất điện thoại: nếu bộ phận hỗ trợ chỉ cần biết ngày sinh hoặc một số thông tin công khai là có thể gỡ MFA, toàn bộ thiết kế đăng nhập mạnh có thể bị vô hiệu hóa qua **quy trình khôi phục**.

Bài này thuộc chương **Lựa chọn phương thức và chính sách** của chủ đề bảo mật xác thực đa yếu tố (MFA) tổng quát. Không phụ thuộc ứng dụng, nhà cung cấp hay ngôn ngữ lập trình.

**Sau bài học, bạn có thể:**

- Phân biệt **phương thức dự phòng**, **đường đăng nhập thay thế**, **khôi phục tài khoản** và **ngoại lệ khẩn cấp**.
- Giải thích nguy cơ *MFA downgrade* khi một nhánh yếu hơn được phép thay thế cơ chế mạnh.
- Phân biệt **mức bảo đảm xác thực (AAL)** với những thuộc tính như **khả năng chống phishing**, **thiết bị được quản lý** và **độ mới của lần xác thực**.
- Thiết kế chính sách chọn phương thức theo **tài nguyên, tác vụ và rủi ro**, không chỉ theo phương thức mạnh nhất mà người dùng từng đăng ký.
- Xây dựng phương án dự phòng khi mất thiết bị hoặc nhà cung cấp MFA ngừng hoạt động mà không tự động bỏ qua yêu cầu an toàn.
- Kiểm thử những đường đi vòng thường bị bỏ sót: hỗ trợ người dùng, đổi số điện thoại, ứng dụng cũ, SSO, phiên tồn tại và tài khoản khẩn cấp.

> **Nguyên tắc chủ đạo:** phương thức dự phòng chỉ được cấp quyền tương đương khi **bằng chứng thực tế của lần xác thực đó** thỏa chính sách cho quyền tương ứng. Có phương thức rất mạnh trong hồ sơ tài khoản không làm mọi cách đăng nhập khác trở nên mạnh theo.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Mục đích | Ví dụ | Rủi ro nếu nhầm |
| --- | --- | --- | --- |
| **Authenticator dự phòng** | Người dùng có phương tiện khác đã đăng ký khi mất hoặc hỏng phương tiện chính. | Khóa FIDO2 thứ hai được cấp, đăng ký và bảo quản riêng. | Nghĩ rằng chỉ cần có hai khóa là mọi lần đăng nhập đều xác minh hai yếu tố. |
| **Phương thức đăng nhập thay thế** | Cho phép chọn một trong các cách xác thực được hỗ trợ. | WebAuthn hoặc mật khẩu + TOTP. | Cách ít bảo vệ hơn được cấp cùng quyền như cách chống phishing. |
| **Khôi phục tài khoản (account recovery)** | Khôi phục quyền kiểm soát khi không còn đủ authenticator để xác thực ở mức mong muốn. | Mã khôi phục, quy trình xác minh danh tính, recovery contact theo chính sách. | Biến thao tác reset thành một đường đăng nhập đơn giản hơn. |
| **Ngoại lệ/break-glass** | Duy trì khả năng ứng cứu trong tình huống đặc biệt, với phạm vi được quản trị. | Danh tính khẩn cấp được cấp phép, giám sát và diễn tập. | Tài khoản dự phòng thành cửa hậu lâu dài không có kiểm soát. |

**Dự phòng không nhất thiết yếu hơn.** Hai khóa FIDO2 riêng biệt, đều yêu cầu xác minh người dùng và được dịch vụ chấp nhận theo cùng chính sách, có thể tăng tính sẵn sàng mà không làm giảm thuộc tính chống phishing.

**Khôi phục cũng không phải đăng nhập thông thường.** Theo NIST SP 800-63B-4, account recovery là một quy trình riêng với các phương pháp và yêu cầu tùy mức bảo đảm/danh tính đã được chứng minh. Khôi phục thành công cho phép **liên kết authenticator mới theo chính sách**; không nên tự động coi một email xác nhận đơn giản là bằng chứng đã xác thực ở mức cao nhất.

## 3. Vì sao đường yếu nhất có thể quyết định rủi ro chiếm tài khoản?

Hãy coi các nhánh có thể đưa người yêu cầu vào cùng một tài khoản là những lối đi:

```mermaid
flowchart TD
    A["Truy cập vào tài khoản nhạy cảm"] --> B{"Chọn đường xác thực"}
    B -->|"Đăng nhập chính"| C["FIDO2 / WebAuthn có xác minh người dùng"]
    B -->|"Phương thức khác"| D["Mật khẩu + OTP có thể bị phishing"]
    B -->|"Mất mọi phương tiện"| E["Account recovery / helpdesk"]
    B -->|"Ứng dụng cũ"| F["Giao thức / token không áp cùng chính sách"]
    C --> G{"Bằng chứng có đạt yêu cầu tài nguyên?"}
    D --> G
    E --> H["Liên kết lại authenticator theo chính sách"]
    F --> G
    G -->|Có| I["Cấp phiên/quyền được yêu cầu"]
    G -->|Không| J["Từ chối hoặc yêu cầu phương thức mạnh hơn"]
    H --> G
```

Kẻ tấn công không nhất thiết chọn đường mà nhà thiết kế mong người dùng chọn. Họ có thể tìm:

1. Nút **“Thử cách khác”** ở màn hình đăng nhập.
2. Phiên đăng nhập cũ từ một thiết bị chưa bị thu hồi.
3. Ứng dụng hoặc giao thức cũ không kiểm tra MFA đúng cách.
4. Quy trình **đổi số điện thoại, thêm khóa mới, gỡ yếu tố**.
5. Tài khoản hỗ trợ hoặc tài khoản khẩn cấp có quyền quá rộng.
6. Đường khôi phục dựa trên thông tin cá nhân dễ tìm hoặc email đã bị chiếm.

Với một tài nguyên có **nhiều đường độc lập có thể cấp cùng quyền**, độ an toàn trước một kiểu tấn công thường bị chi phối bởi **đường chấp nhận dễ bị lợi dụng nhất**. Đây là cách phân tích mối đe dọa, không phải một công thức lấy số AAL thấp nhất rồi suy ra toàn bộ hệ thống luôn ở mức đó: còn phải xét các đường thực sự có thể truy cập, điều kiện bổ sung và cách cấp quyền sau xác thực.

### Ví dụ phân biệt “đã đăng ký mạnh” và “vừa xác thực mạnh”

Tài khoản của một người có cả passkey và SMS OTP. Nếu họ vừa đăng nhập bằng mật khẩu + SMS, dịch vụ **không nên** đánh dấu phiên đó là “đã xác thực chống phishing” chỉ vì tài khoản cũng có passkey.

Để cấp quyền yêu cầu phương thức chống phishing, dịch vụ phải kiểm tra **phương thức thực sự đã dùng trong lần xác thực** hoặc yêu cầu xác thực lại bằng phương thức đáp ứng đúng chính sách.

## 4. AAL và các thuộc tính bổ sung: không dùng một con số thay mọi yêu cầu

NIST SP 800-63B mô tả các **Authentication Assurance Levels (AAL)** với yêu cầu cho authenticator, verifier, khả năng chống phát lại, bảo vệ kênh và vòng đời.

Ở mức khái quát:

| Mức | Ý nghĩa phục vụ bài học | Điều không được tự kết luận |
| --- | --- | --- |
| **AAL1** | Chấp nhận các phương thức phù hợp với mức bảo đảm cơ bản, có thể là đơn yếu tố. | Một phiên AAL1 được phép vào mọi tài nguyên vì tài khoản còn có authenticator AAL2/AAL3. |
| **AAL2** | Đòi bằng chứng từ hai nhóm yếu tố hoặc một authenticator đa yếu tố phù hợp, cùng yêu cầu kỹ thuật tương ứng. | Mọi phương thức hai bước đều chống phishing hoặc tự động tuân thủ AAL2. |
| **AAL3** | Đòi phương thức mật mã mạnh hơn, chống phishing và các điều kiện bảo vệ khóa/phần cứng, xác thực có chủ đích và vận hành theo chuẩn. | Cứ dùng khóa phần cứng hoặc passkey là tự động đạt AAL3. |

Theo **NIST SP 800-63B-4**, bên xác minh ở AAL2 phải **cung cấp ít nhất một lựa chọn chống phishing**; AAL3 **yêu cầu chống phishing**. Tuy nhiên, việc có một lựa chọn chống phishing ở AAL2 không có nghĩa **mỗi phiên AAL2** đều chống phishing. [NIST SP 800-63B-4, AAL2/AAL3](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

Bởi vậy chính sách cho một tài nguyên có thể yêu cầu **đồng thời**:

- **Mức AAL** tối thiểu thích hợp.
- **Phishing resistance**: phải dùng phương thức ràng buộc với đúng dịch vụ, không chấp nhận OTP có thể chuyển tiếp.
- **Authenticator/device policy**: loại phần cứng, khả năng xuất/đồng bộ khóa hoặc thiết bị quản lý, nếu tác động rủi ro yêu cầu.
- **Độ mới của lần xác thực**: sự kiện xác thực lại phải đủ gần thao tác cần bảo vệ.
- **Trạng thái tài khoản và phiên**: quyền có còn hiệu lực, phiên có bị đánh cắp hoặc bị thu hồi không.

Một **mật khẩu + TOTP** có thể là MFA nhưng không cung cấp thuộc tính chống phishing của WebAuthn. Một **passkey có xác minh người dùng** có thể cung cấp MFA mật mã và chống phishing nhưng mức AAL cụ thể vẫn phải xét thiết kế authenticator và các yêu cầu còn lại.

### “Mức bảo đảm yêu cầu” là chính sách của tài nguyên, không phải thuộc tính cố định của mọi phiên

Ví dụ một nhân viên có thể được phép **đọc thông báo nội bộ** sau một sự kiện xác thực phù hợp rủi ro thấp, nhưng khi **đổi cài đặt bảo mật hoặc duyệt thanh toán** phải trình bằng chứng mạnh hơn. Việc chuyển từ thao tác ít rủi ro sang thao tác đặc quyền thường cần **step-up authentication**, thay vì tăng quyền dựa trên phiên cũ không đủ bảo đảm.

## 5. Ma trận phương thức dự phòng và khả năng hạ bảo đảm

Bảng sau phân biệt đặc tính cơ chế và rủi ro. Nó **không chứng nhận AAL** của một dịch vụ cụ thể.

| Phương thức hoặc đường dự phòng | Lợi ích vận hành | Rủi ro làm giảm bảo vệ | Hướng xử lý |
| --- | --- | --- | --- |
| **Khóa FIDO2 thứ hai có UV**, đã đăng ký riêng | Dự phòng khi mất khóa chính, vẫn có ràng buộc website. | Cấp phát/thu hồi yếu, cất cùng một chỗ, khóa không đúng policy. | Phù hợp làm dự phòng cho chính sách chống phishing nếu được xác minh đáp ứng yêu cầu. |
| **Passkey khác có UV** trên thiết bị được phép | Thuận tiện, có thể phục hồi trên nhiều thiết bị. | Đồng bộ/phục hồi và loại thiết bị không khớp chính sách. | Kiểm tra loại credential, UV, ràng buộc RP và yêu cầu thiết bị. |
| **Thẻ thông minh + PIN qua mTLS** | Xác thực mật mã, có thể chống phishing khi giao thức phù hợp. | Hạ tầng PKI, thu hồi chứng thư, reader, client/SSO integration. | Chấp nhận nếu bằng chứng và mức bảo đảm đáp ứng chính sách, không theo nhãn “thẻ”. |
| **Mật khẩu + TOTP** | Dễ triển khai và dùng offline để sinh mã. | OTP có thể bị phishing/relay, seed có thể lộ cùng mật khẩu. | Có thể phù hợp với tài nguyên yêu cầu MFA nhưng **không bắt buộc chống phishing**. |
| **Mật khẩu + SMS/thoại OTP** | Dễ tiếp cận trong một số hoàn cảnh. | SIM swap, chiếm số, chuyển tiếp OTP, nhà mạng bị gián đoạn. | Xem là phương thức có hạn chế, áp chính sách rủi ro; không mặc định thay thế phương thức chống phishing. |
| **Push xác nhận** | Thuận tiện, ít phải nhập mã. | MFA fatigue, duyệt nhầm; có/không số đối chiếu là khác biệt. | Đánh giá giao thức thực tế, ràng buộc challenge và giới hạn yêu cầu; không tự gọi là chống phishing. |
| **Mã khôi phục dùng một lần** | Tránh khóa tài khoản khi mất phương tiện. | Mã bị mất/đánh cắp, sử dụng lại, lưu chung với mật khẩu. | Dùng trong **quy trình recovery** có chính sách, không tự ghi nhận như xác thực chống phishing. |
| **Email link hoặc mã email** | Dễ liên lạc, hỗ trợ quy trình một số dịch vụ. | Hộp thư bị chiếm, trùng kênh khôi phục, không độc lập đáng tin. | Không mặc nhiên công nhận là một out-of-band MFA authenticator theo NIST. |
| **Helpdesk reset MFA** | Hỗ trợ mất toàn bộ phương tiện. | Mạo danh qua điện thoại/chat, lạm dụng quyền hỗ trợ. | Yêu cầu quy trình xác minh danh tính, phân quyền, phê duyệt và audit phù hợp. |
| **Tài khoản break-glass** | Duy trì khả năng xử lý sự cố hiếm gặp. | Thành cửa hậu, credential dùng lâu, không giám sát. | Quản trị riêng, giới hạn quyền/sử dụng và giám sát đặc biệt. |

**Lưu ý:** một phương thức yếu hơn có thể hợp lệ cho một chức năng rủi ro thấp nhưng **không** hợp lệ để cấp quyền ở tác vụ đòi chống phishing. Tránh quy tắc toàn cục “nếu cách chính lỗi, cho dùng SMS để truy cập mọi thứ”.

## 6. Thiết kế chính sách theo tài nguyên và hành động

Thay vì cấu hình một nút **“MFA required”** rồi áp dụng cho mọi thứ, hãy xác định chính sách theo tác động khi tài khoản bị chiếm.

Ví dụ minh họa cho một tổ chức:

| Tài nguyên/hành động | Yêu cầu minh họa | Phương thức dự phòng được phép | Không được tự cấp quyền bằng |
| --- | --- | --- | --- |
| Đọc thông báo nội bộ ít nhạy cảm | Xác thực phù hợp rủi ro thấp, quản lý phiên. | Phương thức thay thế đã được duyệt cho nhóm này. | Phiên bị thu hồi hoặc danh tính không hợp lệ. |
| Xem hồ sơ nhân sự | MFA đáp ứng chính sách của tổ chức; phiên còn hiệu lực. | Authenticator dự phòng có cùng bảo đảm được yêu cầu. | Chỉ mật khẩu hoặc email liên kết chưa kiểm chứng. |
| Quản trị danh tính, khóa API và cấu hình MFA | MFA **chống phishing** và step-up gần thời điểm thao tác. | Khóa/passkey/thẻ mật mã khác đáp ứng cùng yêu cầu. | Mật khẩu + OTP có thể relay, chỉ dùng SMS hoặc helpdesk bypass. |
| Duyệt giao dịch tài chính quan trọng | Xác thực mạnh và kiểm tra/ngữ cảnh giao dịch theo chính sách. | Phương thức dự phòng đạt đúng yêu cầu, có thể thêm phê duyệt. | Phiên cũ từ thao tác khác hoặc một mã không ràng buộc giao dịch. |
| Khôi phục khi mất tất cả authenticator | **Quy trình account recovery** riêng theo mức bảo đảm/tình trạng chứng minh danh tính. | Các recovery methods đã định nghĩa và kiểm toán. | Tự cấp phiên quản trị đầy đủ chỉ sau một email xác nhận. |

**Đây là bảng chính sách mẫu**, không phải quy định NIST bắt buộc cho từng loại ứng dụng. Tổ chức cần xác định mức AAL và thuộc tính bổ sung từ phân tích rủi ro, yêu cầu pháp lý, tính riêng tư và tính liên tục hoạt động.

### 6.1. Policy floor – ngưỡng tối thiểu không được đi vòng

Mỗi tài nguyên hoặc hành động cần có một **ngưỡng xác thực tối thiểu**. Người dùng chỉ được tiếp tục nếu phương thức thực tế đạt ngưỡng đó, hoặc họ thực hiện một sự kiện xác thực bổ sung đáp ứng ngưỡng.

Một chính sách đơn giản có thể mô tả:

```text
Đọc trang công khai:
  Không cần xác thực.

Xem dữ liệu hồ sơ nhân viên:
  Yêu cầu xác thực theo mức bảo đảm đã đánh giá.
  Có thể dùng một trong các phương thức đã được duyệt cho mức đó.

Thay khóa truy cập quản trị:
  Bắt buộc phishing-resistant MFA.
  Yêu cầu reauthentication đủ mới.
  Không chấp nhận nhánh SMS hoặc email để cấp quyền này.

Mất tất cả phương tiện:
  Không tự giảm ngưỡng quản trị.
  Chuyển sang quy trình khôi phục riêng đã được phê duyệt.
```

Điều này cho phép **hỗ trợ nhiều phương thức** mà không nhất thiết **hạ mức bảo đảm**: người dùng có thể chọn đường phù hợp với quyền họ đang yêu cầu.

### 6.2. Quy tắc bất biến cần giữ

Một policy engine có thể áp dụng nguyên tắc:

\[
\text{Cho phép truy cập}
\iff
\text{Bằng chứng thực tế đáp ứng mọi yêu cầu của tài nguyên}
\]

Trong đó “mọi yêu cầu” có thể bao gồm AAL, chống phishing, điều kiện thiết bị, thời điểm xác thực và trạng thái tài khoản. **Không suy luận** rằng vì người dùng từng được cấp phương tiện mạnh nên lần đăng nhập hiện tại được coi là mạnh.

## 7. Mô hình quyết định khi người dùng chọn “Dùng phương thức khác”

Một luồng lựa chọn phương thức an toàn cần quyết định **trước khi cấp phiên/quyền**, không sửa nhãn bảo đảm sau đó.

```mermaid
flowchart TD
    A["Người dùng yêu cầu tài nguyên / thao tác"] --> B["Xác định yêu cầu AAL và thuộc tính bổ sung"]
    B --> C["Liệt kê authenticator đã đăng ký"]
    C --> D{"Có phương thức được phép đáp ứng yêu cầu?"}
    D -->|Có| E["Cho chọn phương thức phù hợp"]
    E --> F["Xác minh bằng chứng và kiểm tra chính sách"]
    F --> G{"Đạt yêu cầu tại thời điểm này?"}
    G -->|Có| H["Cấp quyền và ghi thuộc tính xác thực thực tế"]
    G -->|Không| I["Từ chối hoặc yêu cầu step-up"]
    D -->|Không| J{"Có phiên mức thấp hợp lệ cho quyền ít nhạy cảm?"}
    J -->|Có| K["Chỉ cấp quyền mức thấp; không truy cập tài nguyên đích"]
    J -->|Không| L["Khôi phục tài khoản/đăng ký lại có kiểm soát"]
    K --> L
    I --> L
```

Các nhánh quan trọng:

- **Fallback đạt chính sách:** cho phép đăng nhập/phê duyệt tương ứng; đây là dự phòng, **không phải downgrade**.
- **Fallback không đạt chính sách nhưng phù hợp quyền thấp hơn:** chỉ cấp **quyền thấp hơn**, tuyệt đối không gán phiên như đã đáp ứng yêu cầu cao.
- **Không còn authenticator phù hợp:** điều hướng sang **khôi phục hoặc cấp lại có kiểm soát**, thay vì thêm lựa chọn đăng nhập yếu ngay giữa phiên.
- **Dịch vụ xác minh gặp sự cố:** không mặc định biến trạng thái “chưa kiểm tra được” thành “đã xác thực”.

### Phân biệt nhánh đăng nhập thay thế với khôi phục

Nhánh **“Dùng khóa dự phòng”** được đăng ký trước và đáp ứng policy có thể là đăng nhập bình thường. Nhánh **“Tôi đã mất toàn bộ phương tiện”** không còn đủ bằng chứng xác thực thường phải đi vào **recovery** và có bộ quy tắc riêng.

Đừng làm hai nhánh này thành một form chung “nhập địa chỉ email, nhận liên kết, bỏ MFA” cho tất cả quyền truy cập.

## 8. Đăng ký từ đầu: phòng rủi ro fallback trước khi mất thiết bị

NIST SP 800-63B-4 khuyến nghị duy trì **ít nhất hai cách xác thực tách biệt** để giảm nhu cầu khôi phục, đồng thời yêu cầu CSP cho phép liên kết nhiều authenticator và lưu hồ sơ phương tiện đã liên kết. [NIST SP 800-63B-4 – Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b.html)

Một kế hoạch enrollment tốt:

1. Chọn **phương thức chính** theo mức bảo đảm mục tiêu.
2. Chuẩn bị **phương thức dự phòng trước sự cố**, không chờ tới khi người dùng mất khóa.
3. Đăng ký phương tiện mới qua **quy trình được xác thực phù hợp**, kiểm tra thiết bị/phương tiện hoạt động thật.
4. Ghi nhận các thuộc tính: loại phương tiện, khả năng chống phishing, yêu cầu user verification, ngày liên kết và trạng thái.
5. Gửi **thông báo độc lập** cho chủ tài khoản khi thêm hoặc thay phương tiện.
6. Hướng dẫn bảo quản để không mất đồng thời mọi phương tiện, ví dụ không cất khóa chính và khóa dự phòng trong cùng túi.
7. Diễn tập ngắn việc sử dụng dự phòng trên thiết bị được phép khi điều kiện hỗ trợ.

Với quản trị viên, hai khóa FIDO2 độc lập được quản lý đúng cách có thể tăng khả năng sẵn sàng mà vẫn giữ khả năng chống phishing. Với người dùng phổ thông, thiết bị và khả năng tiếp cận có thể khác nhau; cần cho phép phương thức phù hợp rủi ro, không bắt buộc ai cũng phải mua smartphone cá nhân.

### 8.1. Thêm một phương tiện là thay đổi bảo mật quan trọng

Kẻ tấn công chiếm một phiên đăng nhập có thể cố thêm authenticator của họ, sau đó dùng authenticator đó để tiếp tục truy cập. Vì vậy **không chỉ dựa vào một phiên cũ còn hiệu lực** để cho phép thêm hoặc xóa phương tiện.

Cần có:

- Xác thực lại hoặc step-up trước thay đổi theo chính sách.
- Ghi nhận **ai, khi nào và trong ngữ cảnh nào** đã yêu cầu liên kết.
- Thông báo tới kênh đã biết và có cách báo cáo thay đổi trái phép.
- Giới hạn tốc độ, giám sát thiết bị/vị trí bất thường và phê duyệt bổ sung cho tài khoản đặc quyền.
- Thu hồi những phiên đáng nghi ngờ sau khi phát hiện liên kết trái phép.

NIST có yêu cầu cụ thể cho **mức bảo đảm khi liên kết authenticator mới**, tùy khả năng xác thực hiện có của tài khoản và mức sử dụng của authenticator mới. Không nên biến các điều kiện này thành một quy tắc đơn giản “đã login là cho thêm khóa”.

## 9. Mất phương tiện: xử lý ba tình huống khác nhau

### 9.1. Mất phương tiện chính, vẫn còn phương tiện dự phòng đủ mạnh

Đây là tình huống lý tưởng. Người dùng sử dụng **authenticator dự phòng đã đăng ký**, qua quy trình đăng nhập bình thường nếu nó đáp ứng yêu cầu, sau đó:

- Báo mất và **thu hồi authenticator chính**.
- Kiểm tra phiên/thiết bị bất thường.
- Đăng ký phương tiện thay thế theo quy trình ràng buộc authenticator.
- Xác nhận phương tiện mới hoạt động và thông báo được gửi.

Không cần dùng quy trình recovery yếu hơn nếu vẫn còn cách xác thực tương xứng.

### 9.2. Còn một yếu tố, nhưng không đủ cho tài nguyên yêu cầu

Ví dụ người dùng chỉ còn mật khẩu, trong khi tài khoản quản trị yêu cầu phương thức chống phishing. **Mật khẩu còn dùng được** không có nghĩa cho phép thay đổi MFA hoặc quản trị hệ thống.

Có thể cho phép họ tiếp cận **một khu vực hỗ trợ có chức năng hạn chế**, nhưng việc cấp phương tiện mới hoặc mở quyền cao vẫn cần quy trình xác minh phù hợp. Khu vực hỗ trợ không được tự động cấp phiên quản trị.

### 9.3. Mất toàn bộ authenticator

Đây là **account recovery**: cần xác minh người yêu cầu theo quy trình đã định trước, dựa trên thông tin/tài khoản đã được xác minh, phương thức khôi phục an toàn hoặc việc chứng minh lại danh tính khi phù hợp.

Theo **NIST SP 800-63B-4**, các nhóm phương pháp khôi phục được nhận diện gồm *saved recovery codes*, *issued recovery codes*, *recovery contacts* và *repeated identity proofing*. Các yêu cầu kết hợp cụ thể thay đổi theo **AAL tối đa của tài khoản và tình trạng chứng minh danh tính (IAL)**; không nên nói “một mã recovery bất kỳ luôn đủ để khôi phục tài khoản AAL2/AAL3”. [NIST SP 800-63B-4 – Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html)

Sau recovery cần:

1. Liên kết authenticator mới được chấp thuận.
2. Thu hồi phương tiện bị mất/nghi lộ.
3. Xem xét các phiên/token và quyền có rủi ro.
4. Thông báo việc khôi phục qua kênh được quản lý.
5. Ghi nhận sự kiện và giám sát bất thường trong giai đoạn tiếp theo.

**Recovery không phải “đường tắt không cần kiểm tra”.** Một quá trình khôi phục đủ chặt có thể tốn nhiều bước hơn đăng nhập bình thường; đó là lựa chọn có chủ đích khi không còn authenticator cần thiết.

## 10. Mã khôi phục: dự phòng hữu ích nhưng không được tự xem như đăng nhập mức cao

Mã khôi phục (*recovery code*) là phương tiện xử lý tình huống mất quyền truy cập. Nó thường được cấp **trước khi xảy ra sự cố** hoặc được phát qua quy trình khôi phục đã định nghĩa.

Một chính sách phù hợp cần:

- Dùng mã **ngẫu nhiên có entropy đủ theo chuẩn được áp dụng**, khó đoán, không dựa trên thông tin cá nhân.
- Giới hạn số lần thử, thời gian hiệu lực khi phù hợp và **chỉ cho sử dụng một lần**.
- Lưu mã/bí mật ở nơi bảo vệ thích hợp; không gửi qua chat hoặc chụp ảnh lưu công khai.
- Kiểm tra mã trong **ngữ cảnh đúng tài khoản và thao tác recovery**.
- Thông báo khi mã được dùng, theo dõi việc thu hồi hoặc cấp lại mã.
- Không ghi plaintext mã vào log, ticket hoặc dashboard.
- Khi mất mã dự phòng, dùng quy trình cấp lại có xác minh; không để hỗ trợ đọc mã bí mật cho bất kỳ người gọi nào.

**Phân biệt bản chất:** một **recovery code** có thể dùng trong quy trình khôi phục theo tiêu chuẩn với các yêu cầu bổ sung. Không phải vì mã được gọi là “một lần” thì nó có khả năng **chống phishing**, hoặc có thể dùng thay khóa FIDO2 để vào trang quản trị ngay lập tức.

### Hai lỗi phổ biến

1. Lưu mã khôi phục trong cùng một tệp không được bảo vệ chứa mật khẩu, tạo **điểm thất bại chung**.
2. Cho phép một mã khôi phục dùng mãi hoặc yêu cầu reset vô hạn, khiến kẻ tấn công có nhiều cơ hội dò mã.

## 11. Cơ chế thay đổi phương thức và sự cố hỗ trợ người dùng

Kẻ tấn công thường không cần phá thuật toán; họ có thể yêu cầu:

- **Thay số điện thoại** nhận OTP sang số họ kiểm soát.
- **Gỡ khóa bảo mật** đã đăng ký hoặc thêm thiết bị mới.
- **Đổi email khôi phục** trước khi yêu cầu reset.
- **“Đăng nhập khẩn cấp”** vì mất điện thoại, đang đi công tác hoặc bị khóa ngoài.
- Nhân viên hỗ trợ **bỏ qua thời gian chờ**, giới hạn xác thực hoặc bước phê duyệt.

Các biện pháp:

| Thao tác | Điều kiện nên áp dụng |
| --- | --- |
| Thêm authenticator mới | Xác thực lại phù hợp, kiểm tra phương tiện mới thực sự dùng được và thông báo độc lập. |
| Xóa authenticator cuối đáp ứng mức yêu cầu | Không cho thao tác trực tiếp nếu sẽ làm tài khoản mất khả năng xác thực bắt buộc; chuyển sang quy trình được phê duyệt. |
| Đổi số/email dùng cho recovery | Xác minh sở hữu/quyền thay đổi theo chính sách; xem xét thông báo tới kênh cũ và độ trễ bảo vệ nếu cần. |
| Helpdesk reset | Xác minh danh tính dựa trên bằng chứng phù hợp, giới hạn vai trò nhân viên hỗ trợ, phê duyệt và log. |
| Reset khi đang có dấu hiệu bị tấn công | Tăng mức giám sát, dừng hoặc chuyển cho đội bảo mật; không ép bỏ bước chỉ vì người dùng “rất gấp”. |
| Thu hồi phương tiện bị mất | Vô hiệu đúng credential liên quan, xem xét phiên đã cấp và kiểm tra các phương thức còn lại. |

**Thông báo thay đổi** rất quan trọng để phát hiện hành vi trái phép, nhưng **không phải bằng chứng xác thực**. Một email cảnh báo có thể được gửi sau thay đổi; nó không thay thế bước xác minh người thực sự yêu cầu thay đổi.

OWASP nhấn mạnh rằng thay yếu tố hoặc reset MFA là thao tác rủi ro cao, cần xác thực lại, cảnh báo và kiểm soát theo mức độ nhạy cảm. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)

## 12. SSO, ứng dụng cũ và phiên truy cập: ba đường dễ bỏ sót

### 12.1. SSO không tự truyền đúng mức bảo đảm

Với **Single Sign-On (SSO)**, một nhà cung cấp danh tính (*Identity Provider – IdP*) xác thực người dùng rồi cấp một kết quả xác thực/token cho ứng dụng (*Relying Party – RP*).

Ví dụ, ứng dụng quản trị yêu cầu xác thực **chống phishing**, nhưng IdP cho người dùng chọn mật khẩu + TOTP. Nếu ứng dụng chỉ kiểm tra token “đăng nhập thành công” mà **không xét loại phương thức thực tế đã dùng**, nó có thể cấp quyền quá mức.

Một tích hợp đúng cần:

1. Định nghĩa chính xác những thuộc tính xác thực mà RP yêu cầu.
2. Yêu cầu IdP thực hiện phương thức phù hợp cho hành động/tài nguyên.
3. Kiểm tra assertion/token và ngữ cảnh: bên phát hành, đối tượng nhận, chữ ký, thời hạn, trạng thái phiên và **thông tin về mức/phương thức xác thực** nếu được giao thức hỗ trợ.
4. Chỉ tin các trường khẳng định mức bảo đảm khi có **hợp đồng ngữ nghĩa** giữa IdP và RP.
5. Yêu cầu **step-up** nếu kết quả hiện tại không đủ hoặc quá cũ.

Trong OIDC, `acr` (*Authentication Context Class Reference*), `amr` (*Authentication Methods References*) và `auth_time` có thể giúp trao đổi ngữ cảnh xác thực khi được triển khai đúng. Nhưng **tên giá trị/ý nghĩa không hoàn toàn đồng nhất giữa mọi nhà cung cấp**; một chuỗi `acr` bất kỳ không tự là bằng chứng AAL hoặc chống phishing. Với SAML cũng cần kiểm tra nội dung và profile xác thực được thống nhất.

### 12.2. Legacy authentication và các token dài hạn

Một tổ chức có thể bắt buộc MFA trong web app hiện đại nhưng vẫn chấp nhận đường khác:

- Giao thức client cũ không hỗ trợ chính sách MFA tương tự.
- Application password tạo trước khi tổ chức bật MFA.
- Token API/refresh token tồn tại lâu, không áp kiểm tra thiết bị hoặc step-up.
- Dịch vụ nội bộ chỉ tin vị trí mạng hoặc một header nhận dạng.
- Phiên trình duyệt đã xác thực từ trước, không bị yêu cầu lại khi truy cập tác vụ đặc quyền.

Đây là những đường cần **kiểm tra độc lập**. Giải pháp không phải “gắn màn hình OTP vào mọi tác vụ tự động”, mà là xác định đúng mô hình: giao thức cũ nên bị hạn chế/vô hiệu nếu không đáp ứng chính sách; **tài khoản máy–máy** dùng danh tính workload, khóa/chứng thư, vòng đời và quyền tối thiểu phù hợp thay vì MFA tương tác của con người.

### 12.3. Phiên xác thực có thuộc tính và tuổi đời

Một phiên đã đăng nhập bằng phương thức mạnh có thể vẫn phải **xác thực lại** khi thực hiện hành động nhạy cảm hoặc sau thời hạn. Ngược lại, một phiên chỉ đăng nhập bằng phương thức dự phòng yếu không được “nâng nhãn” cho tới khi có bằng chứng mới.

Chính sách nên ghi nhận được:

| Thuộc tính | Câu hỏi xác minh |
| --- | --- |
| **Phương thức đã dùng** | FIDO2/khóa mật mã, TOTP, SMS hay cách khác? |
| **Yếu tố được xác minh** | Có đủ nhóm yếu tố và thuộc tính của authenticator không? |
| **Khả năng chống phishing** | Có proof được ràng buộc với đúng verifier/origin/channel không? |
| **Thời gian** | Lần xác thực/reauthentication đủ mới cho thao tác không? |
| **Thiết bị/ngữ cảnh** | Có thỏa chính sách thiết bị quản lý hoặc rủi ro không? |
| **Trạng thái phiên** | Phiên/token có bị thu hồi, thay đổi bất thường hay hết hạn không? |

Không dùng việc người dùng **đã từng xác thực mạnh vào tuần trước** để chứng minh yêu cầu step-up tại thời điểm hiện tại.

## 13. Ngoại lệ khẩn cấp và khi nhà cung cấp MFA gặp sự cố

Đường **break-glass** có thể cần thiết cho tính liên tục của vận hành, nhất là khi nhà cung cấp danh tính hoặc dịch vụ MFA bị lỗi. Nhưng **khẩn cấp không có nghĩa bỏ kiểm soát**.

Một thiết kế an toàn hơn cần:

- Danh tính khẩn cấp **được quản trị và phê duyệt trước**, không tạo ngẫu hứng trong lúc outage.
- Mục đích sử dụng, phạm vi quyền, người giữ credential, điều kiện kích hoạt và thời hạn rõ ràng.
- Bảo vệ phương tiện khẩn cấp, có thể là credential/thiết bị được cất giữ và cấp quyền theo quy trình nhiều người kiểm soát khi phù hợp.
- Giám sát mọi lần dùng, cảnh báo ngay, lưu bằng chứng sự kiện và rà soát sau sự cố.
- Thử nghiệm định kỳ để bảo đảm **có thể dùng khi thật sự cần**, nhưng không tạo ngoại lệ thường trực cho hoạt động hằng ngày.
- Thu hồi/luân chuyển credential nếu bị lộ hoặc sau hoạt động khẩn cấp theo chính sách.

**Không dùng break-glass để tự gắn nhãn phiên là đạt MFA/AAL cao** khi không có bằng chứng tương ứng. Nếu tổ chức cho phép truy cập đặc biệt theo quyết định quản trị, đó là **ngoại lệ rủi ro được phê duyệt** với quyền và trách nhiệm riêng, không phải một phiên xác thực bình thường đã vượt các yêu cầu kỹ thuật.

### Khi nào phải từ chối hoặc tạm hoãn?

Ví dụ, người dùng muốn thay chủ sở hữu khóa quản trị nhưng khóa chính bị mất, khóa dự phòng không còn và nhà cung cấp recovery cũng đang ngừng hoạt động. Nếu không thể xác minh danh tính/điều kiện cấp quyền theo chính sách, lựa chọn an toàn có thể là **từ chối hoặc trì hoãn thao tác** và chuyển sang xử lý thủ công có kiểm soát.

**Fail closed** nghĩa là không cấp quyền bằng một bằng chứng không đạt. Nó không đồng nghĩa bỏ mặc người dùng: tổ chức nên chuẩn bị các đường khôi phục đủ mạnh và hỗ trợ tiếp cận trước khi sự cố xảy ra.

## 14. Tính sẵn sàng và khả năng tiếp cận mà không hạ bảo mật

Một chính sách chỉ cho một loại điện thoại hoặc khóa duy nhất có thể khiến người dùng hợp lệ bị khóa khi mất thiết bị. Đặc biệt, không phải ai cũng có smartphone cá nhân, kết nối mạng ổn định hoặc khả năng sử dụng sinh trắc học.

Biện pháp thực tế:

- Cung cấp **lựa chọn tương đương về bảo đảm**, ví dụ khóa bảo mật được tổ chức cấp thay cho yêu cầu có điện thoại riêng.
- Cho đăng ký **nhiều authenticator** độc lập khi quy trình cho phép.
- Hướng dẫn cách bảo quản khóa dự phòng và sử dụng phương thức thay thế trước khi sự cố xảy ra.
- Hỗ trợ thiết bị hỗ trợ tiếp cận và giải pháp phù hợp cho người khuyết tật.
- Tránh bắt người dùng **chia sẻ** khóa/PIN hoặc dùng thiết bị của đồng nghiệp để vượt yêu cầu.
- Theo dõi số người chỉ có một authenticator và xử lý khả năng dự phòng trước hạn nâng cấp chính sách.
- Đánh giá tác động của passkey đồng bộ: tính sẵn sàng tăng nhưng bảo vệ tài khoản đồng bộ và khả năng xuất khóa có thể ảnh hưởng yêu cầu dành cho tài khoản đặc quyền.

Mục tiêu tốt không phải là “càng nhiều bước càng an toàn”, mà là **một hoặc nhiều cách đăng nhập đủ mạnh, dễ sử dụng và phục hồi được**, cùng quy trình recovery phù hợp cho trường hợp hiếm gặp.

## 15. Bộ kiểm thử chống MFA downgrade

Không thể kết luận chính sách thành công chỉ vì **màn hình chính** yêu cầu khóa FIDO2. Cần thử tất cả đường cấp quyền trong môi trường được phép.

| Kịch bản | Thao tác kiểm thử | Kết quả phải có |
| --- | --- | --- |
| **Đường chính** | Xác thực bằng phương thức chống phishing hợp lệ. | Cấp đúng phạm vi quyền và ghi đúng thuộc tính xác thực. |
| **Fallback tương đương** | Dùng khóa dự phòng đã đăng ký cùng mức. | Được dùng khi đáp ứng policy, có log rõ. |
| **Fallback yếu cho thao tác mạnh** | Chọn SMS/TOTP khi đang yêu cầu tác vụ bắt buộc chống phishing. | Không cấp quyền mạnh; yêu cầu phương thức phù hợp hoặc từ chối. |
| **Phiên mức thấp → tác vụ đặc quyền** | Đăng nhập bằng phương thức chỉ đạt mức thấp rồi mở màn quản trị. | Bị chặn và yêu cầu step-up. |
| **Mất khóa chính** | Dùng khóa dự phòng đã đăng ký. | Có thể tiếp tục mà không reset bảo mật; khóa mất được thu hồi. |
| **Mất mọi phương tiện** | Đi qua quy trình recovery giả lập. | Không tự cấp phiên quản trị trước khi recovery đạt chính sách. |
| **Thêm phương tiện khi chỉ có phiên cũ** | Từ một phiên dài hạn, yêu cầu thêm khóa mới. | Xác thực lại theo mức cần thiết, thông báo và audit. |
| **Đổi số điện thoại** | Yêu cầu chuyển OTP sang số mới. | Xác minh sự thay đổi, không cho ngay mọi quyền chỉ từ số mới. |
| **Recovery code dùng lần hai** | Dùng lại một mã đã được tiêu thụ. | Từ chối, giới hạn thử, log an toàn. |
| **Helpdesk bị gây áp lực** | Mô phỏng yêu cầu “bỏ MFA khẩn cấp” không có bằng chứng. | Không có quyền reset nếu chưa qua xác minh/phê duyệt. |
| **Legacy client** | Thử đường đăng nhập/token cũ trong lab. | Không thể bypass mức bắt buộc hoặc đã được hạn chế đúng cách. |
| **SSO assertion thiếu ngữ cảnh** | RP nhận token hợp lệ nhưng không có bằng chứng về phương thức yêu cầu. | Không tự suy ra chống phishing/AAL cao từ token chung. |
| **Session đã quá cũ** | Truy cập hành động cần reauthentication. | Bắt xác thực lại, không dựa vào phương thức đăng nhập lịch sử. |
| **MFA provider outage** | Mô phỏng nhà cung cấp MFA không khả dụng. | Không tự động chuyển sang truy cập đơn yếu tố toàn quyền. |
| **Tài khoản break-glass** | Diễn tập theo quy trình được phê duyệt. | Giới hạn quyền, log, cảnh báo và đóng ngoại lệ theo kế hoạch. |
| **Khóa bị thu hồi** | Thử lại bằng authenticator mất/đã xóa. | Bằng chứng không còn được chấp nhận. |

**Không thử quy trình mạo danh nhân viên hỗ trợ ngoài phạm vi được cấp phép.** Sử dụng người tham gia thử nghiệm và môi trường lab, không gửi email/SMS thật hoặc reset tài khoản người khác để kiểm tra.

## 16. Runbook khi phát hiện fallback không đạt chính sách

Giả sử đội an ninh phát hiện một tài khoản quản trị đã dùng nhánh SMS để vào ứng dụng vốn yêu cầu phishing-resistant MFA.

1. **Ghi nhận phạm vi:** ứng dụng, phương thức thực tế, thời gian, danh tính và quyền được cấp; không đưa OTP/secret vào log.
2. **Kiểm tra khai thác:** xem phiên/token, sự kiện đăng nhập, thay đổi authenticator, thao tác đặc quyền và dấu hiệu SIM swap/phishing theo khả năng có sẵn.
3. **Hạn chế ngay đường yếu:** dừng cấp quyền cao qua fallback đó hoặc giới hạn quyền theo chính sách; tránh vô hiệu toàn bộ đăng nhập hợp lệ khi không cần.
4. **Thu hồi phiên/token rủi ro:** đặc biệt những phiên đã được cấp với nhãn bảo đảm sai.
5. **Xác minh danh tính và bảo vệ lại tài khoản** nếu có dấu hiệu bị chiếm; thu hồi authenticator lạ, đăng ký lại phương tiện đủ mạnh.
6. **Sửa chính sách ở IdP/RP, legacy client, helpdesk và recovery** theo nguồn lỗi, không chỉ đổi nội dung UI.
7. **Kiểm thử lại toàn bộ ma trận** trước khi khôi phục quyền đầy đủ, kể cả đường cấp token/SSO.
8. **Ghi bằng chứng và bổ sung giám sát** để phát hiện phiên đủ quyền nhưng không có phương thức tương ứng trong tương lai.

Nếu sự cố xuất phát từ cấu hình SSO chia sẻ bởi nhiều ứng dụng, cần đánh giá toàn bộ các ứng dụng dựa vào cùng thuộc tính xác thực. Một lỗi logic **ở nhà cung cấp danh tính** có thể lan tới nhiều dịch vụ.

## 17. Những chỉ số vận hành cần theo dõi

Một chính sách vững cần vừa đo **mức bảo đảm** vừa đo **khả năng phục hồi**:

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| **Tỷ lệ tài khoản đặc quyền có phương tiện dự phòng đủ mạnh** | Mất một khóa có dẫn đến phải recovery yếu hoặc gián đoạn vận hành không? |
| **Số đường fallback dưới policy floor còn có thể cấp quyền** | Đã đóng hết nhánh hạ bảo đảm chưa? |
| **Tỷ lệ hành động đặc quyền có xác thực chống phishing và reauthentication phù hợp** | Bằng chứng ở thời điểm thao tác có đúng chính sách không? |
| **Số sự kiện thêm/gỡ/thay phương tiện** | Có tăng đột biến hoặc khác thường theo tài khoản/nhóm không? |
| **Thời gian thu hồi authenticator bị mất** | Khoảng rủi ro sau báo mất kéo dài bao lâu? |
| **Tần suất và kết quả account recovery** | Quy trình có quá dễ bị lạm dụng hoặc gây khóa người dùng hợp lệ không? |
| **Lần dùng break-glass và thời gian đóng ngoại lệ** | Ngoại lệ có trở thành đường truy cập thường xuyên không? |
| **Lỗi từ SSO/legacy clients** | Có phiên được cấp quyền sai khi thiếu thông tin phương thức xác thực không? |

Tránh một chỉ số đánh lừa: **“100% tài khoản đã bật MFA”**. Nó không chỉ ra tài khoản còn được đăng nhập qua phương thức nào, recovery có yếu không, phiên nào bị cấp quyền quá mức hoặc đường cũ có được chặn không.

## 18. Bài tập và câu hỏi tự đánh giá

### Tình huống A – Khóa FIDO2 chính bị mất

Quản trị viên có khóa FIDO2 thứ hai đã đăng ký, yêu cầu user verification và đáp ứng chính sách tổ chức.

**Phân tích:** có nên cho dùng khóa thứ hai mà không hạ bảo đảm? Những bước thu hồi/thông báo nào cần làm sau khi dùng thành công? Nếu khóa dự phòng cũng mất, trường hợp đó khác gì?

**Gợi ý:** dự phòng tương đương có thể duy trì chính sách; mất toàn bộ chuyển sang account recovery.

### Tình huống B – “Thử cách khác” bằng SMS

Một cổng thông tin có lựa chọn WebAuthn và mật khẩu + SMS. Người dùng cần xem trang thông báo nội bộ rồi duyệt thay đổi quyền quản trị.

**Phân tích:** có nên cho SMS truy cập cả hai hành động? Làm sao sử dụng phương thức mức thấp cho chức năng ít rủi ro nhưng không cho nó cấp quyền mạnh? Sự kiện step-up cần được ghi nhận thế nào?

**Gợi ý:** bảo đảm là thuộc tính của **lần xác thực/phiên và quyền được yêu cầu**, không phải nhãn chung của tài khoản.

### Tình huống C – Helpdesk cho phép gỡ MFA

Người gọi cung cấp ngày sinh, tên quản lý và số điện thoại hiện có, rồi yêu cầu reset authenticator vì “sắp hết hạn giao dịch”.

**Phân tích:** vì sao các thông tin đó có thể không đủ? Quy trình nào giúp xác minh danh tính thật? Cần kiểm toán và thông báo gì? Vì sao áp lực thời gian không được biến thành lý do bỏ bước?

### Tình huống D – Ứng dụng SSO hiểu sai mức xác thực

IdP trả token đăng nhập thành công nhưng ứng dụng không phân biệt phương thức FIDO2 với mật khẩu + TOTP. Cả hai được cấp quyền đổi secret.

**Phân tích:** xác định lỗi nằm ở đâu trong hợp đồng IdP–RP. Nếu không thể nhận được ngữ cảnh đáng tin, ứng dụng nên hành xử thế nào? Cần bổ sung test cho những đường nào?

### Bài tập lập chính sách

Với một hệ thống giả định có ba vai trò **người dùng phổ thông, người xử lý hồ sơ nhạy cảm, quản trị viên**, lập bảng cho mỗi vai trò:

- Phương thức chính, phương thức dự phòng đã đăng ký.
- AAL và thuộc tính bổ sung được yêu cầu theo từng nhóm hành động.
- Cơ chế khi chỉ còn phương thức yếu hơn.
- Quy trình khi mất tất cả phương tiện.
- Yêu cầu xác thực lại trước khi thay MFA.
- Một bài kiểm thử chứng minh **đường yếu không cấp được quyền mạnh**.

Không sử dụng dữ liệu tài khoản, mã OTP, khóa riêng hoặc mã khôi phục thật trong bài làm.

### Câu hỏi ôn tập

1. Khác nhau giữa authenticator dự phòng, đường đăng nhập khác và account recovery?
2. Vì sao hai khóa FIDO2 được cấp đúng có thể tăng tính sẵn sàng mà không tạo downgrade?
3. Vì sao “tài khoản có passkey” chưa đủ chứng minh phiên vừa dùng SMS chống phishing?
4. Mức AAL và yêu cầu chống phishing có thể khác nhau theo tác vụ thế nào?
5. Khi nào phải step-up thay vì cấp thêm quyền trên phiên đang có?
6. Một mã khôi phục dùng một lần có mặc nhiên là authenticator chống phishing không?
7. Vì sao thay email/điện thoại nhận recovery là thao tác nhạy cảm?
8. Khi IdP báo “đăng nhập thành công”, RP còn cần biết gì để cấp quyền đặc quyền?
9. Tại sao một giao thức cũ hoặc token lâu hạn có thể phá chính sách MFA mới?
10. Có thể xử lý outage nhà cung cấp MFA mà không bỏ mọi kiểm tra không?
11. Những rủi ro nào phát sinh khi break-glass trở thành tài khoản dùng hằng ngày?
12. Những tiêu chí nào cần có để khẳng định một chính sách **không cho hạ mức bảo đảm**?

## 19. Tài liệu tham khảo và kết luận

Tài liệu đối chiếu cho chính sách thực tế:

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): các mức AAL, loại authenticator, ràng buộc phương tiện, mất/thu hồi, thông báo và account recovery.
- [NIST SP 800-63B-4 – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): yêu cầu cho AAL1–AAL3, tính chống phishing và điều kiện xác minh.
- [NIST SP 800-63B-4 – Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): xác minh phương tiện, bảo vệ bí mật, rate limiting và chống replay.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): downgrade, fallback, reset MFA, recovery và các kiểu tấn công thực tế.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, chính sách phiên, thay thông tin tài khoản và xử lý lỗi.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): cơ chế passkey, ràng buộc website và lựa chọn phương tiện dự phòng chống phishing.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): các trường ngữ cảnh xác thực `acr`, `amr`, `auth_time` và cơ chế yêu cầu xác thực.
- [IETF RFC 9700 – OAuth 2.0 Security Best Current Practice](https://datatracker.ietf.org/doc/html/rfc9700): yêu cầu an toàn giao thức OAuth; không thay thế chính sách AAL/MFA nhưng liên quan tới việc bảo vệ những luồng/token truy cập.

**Kết luận:** phương thức dự phòng là thành phần thiết yếu để tránh người dùng bị khóa ngoài tài khoản khi mất thiết bị, nhưng **không được mặc nhiên trở thành đường bỏ qua mức bảo đảm bắt buộc**. Đăng nhập thay thế, thêm phương tiện, khôi phục tài khoản và truy cập khẩn cấp là các hoạt động **khác nhau**, có điều kiện và hậu quả bảo mật khác nhau.

Một chính sách trưởng thành phải hỏi: **“Bằng chứng thực tế của nhánh đang dùng có đủ cho tài nguyên/hành động này không, và nếu người dùng mất mọi phương tiện thì chúng ta khôi phục quyền hợp pháp bằng cách nào mà không mở đường cho kẻ mạo danh?”**
