# Acr và amr theo hợp đồng của provider

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, OpenID Connect (OIDC) có thể cung cấp thêm thông tin về ngữ cảnh và phương thức mà OpenID Provider (OP) đã sử dụng để xác thực người dùng. Hai claim thường được nhắc đến là **acr** (Authentication Context Class Reference) và **amr** (Authentication Methods References). Chúng giúp ứng dụng đánh giá kết quả xác thực theo policy, nhưng chỉ có ý nghĩa khi client hiểu đúng hợp đồng mà provider công bố.

**acr** mô tả lớp hoặc ngữ cảnh xác thực mà OP khẳng định đã đáp ứng. **amr** mô tả các phương thức xác thực được sử dụng. Hai claim liên quan nhưng không đồng nghĩa: một claim về mức/ngữ cảnh bảo đảm, claim còn lại về phương thức. Không thể tự suy ra rằng một giá trị acr cao hơn về mặt chữ hoặc một danh sách amr dài hơn luôn có mức bảo đảm cao hơn.

OAuth 2.0 là framework ủy quyền; OIDC bổ sung xác thực danh tính. Ứng dụng vẫn phải xác minh chữ ký và claim của ID token, hiểu ngữ nghĩa provider đã cam kết, ánh xạ kết quả sang policy nội bộ và kiểm soát hành động nhạy cảm. Bài học áp dụng cho web, SPA, mobile và dịch vụ nói chung, không phụ thuộc Java hoặc Spring Security.

## 1. Vì sao cần acr và amr?

Một ứng dụng có thể chấp nhận nhiều cách đăng nhập: mật khẩu, passkey, khóa bảo mật, OTP, thẻ thông minh hoặc xác thực tích hợp của tổ chức. Nhưng không phải hành động nào cũng nên được phép chỉ dựa trên việc người dùng đã đăng nhập thành công.

Ví dụ, cổng nhân viên có thể cho phép xem lịch làm việc sau khi xác thực thông thường. Khi người dùng thay đổi thông tin nhận lương hoặc phê duyệt khoản chi lớn, ứng dụng có thể yêu cầu một mức bảo đảm cao hơn, chẳng hạn xác thực đa yếu tố hoặc phương thức chống phishing.

Ứng dụng cần trả lời hai câu hỏi:

- **Kết quả xác thực đạt ngữ cảnh nào?** Đây là thông tin mà acr có thể biểu đạt.
- **Người dùng đã được xác thực bằng phương thức nào?** Đây là thông tin mà amr có thể biểu đạt.

Nếu provider chỉ trả về subject và thời điểm xác thực, client biết người dùng đã được xác thực nhưng có thể không đủ thông tin để áp dụng policy về mức bảo đảm. acr và amr bổ sung ngữ cảnh này theo hợp đồng đã thống nhất giữa ứng dụng và provider.

## 2. Phân biệt acr và amr

| Claim | Tên đầy đủ | Thông tin biểu đạt | Câu hỏi mà ứng dụng có thể đặt ra |
|---|---|---|---|
| acr | Authentication Context Class Reference | Lớp/ngữ cảnh xác thực được OP khẳng định | Kết quả xác thực đáp ứng lớp bảo đảm nào? |
| amr | Authentication Methods References | Các phương thức xác thực đã được sử dụng | Người dùng đã xác thực bằng phương thức nào? |

Ví dụ payload ID token minh họa:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "employee-482",
  "aud": "employee-portal",
  "exp": 1800004500,
  "iat": 1800000900,
  "auth_time": 1800000300,
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
~~~

Các giá trị trên chỉ minh họa. Provider phải định nghĩa ý nghĩa của urn:example:assurance:high và bảo đảm cách phát hành claim đó nhất quán. amr cho biết provider báo cáo đã dùng password và OTP; điều này không tự chứng minh OTP được gửi qua kênh an toàn, yếu tố độc lập ra sao hoặc toàn bộ quy trình đáp ứng một tiêu chuẩn assurance cụ thể.

**acr là kết quả/ngữ cảnh được khẳng định; amr là mô tả phương thức.** Ứng dụng không nên tự tạo một bảng xếp hạng chung dựa trên tên claim hoặc số lượng phần tử trong amr.

## 3. acr: lớp ngữ cảnh xác thực

acr thường là một chuỗi định danh của lớp xác thực, thường được biểu diễn bằng URI hoặc URN. Ý nghĩa của từng giá trị phụ thuộc profile, hệ thống liên kết hoặc hợp đồng giữa client và OP.

Ví dụ minh họa:

~~~text
urn:example:assurance:basic
urn:example:assurance:strong
urn:example:assurance:high
~~~

Các tên này không phải thang đo OIDC toàn cầu. Không thể mặc định high luôn mạnh hơn strong hoặc basic theo một chuẩn chung nếu provider chưa định nghĩa quan hệ đó. Hai provider khác nhau có thể dùng cùng một chuỗi nhưng gán ý nghĩa khác nhau; ngược lại, hai chuỗi khác nhau có thể biểu đạt mức bảo đảm tương đương theo policy nội bộ.

Một hợp đồng acr cần nêu rõ:

- Định danh chính xác của từng giá trị.
- Quy trình xác thực nào đáp ứng giá trị đó.
- Có yêu cầu MFA, user verification hoặc phương thức chống phishing hay không.
- Yếu tố nào được coi là độc lập và cách xử lý yếu tố dự phòng.
- Cách provider xử lý đăng nhập qua phiên SSO đã có.
- Điều kiện để giá trị được trả trong ID token.
- Cách thay đổi phiên bản hoặc ngừng hỗ trợ một giá trị.

Không suy luận mức bảo đảm từ tên hiển thị, tiền tố URI hoặc thứ tự chữ cái. Client nên ánh xạ các giá trị được provider xác nhận sang các policy nội bộ có tên rõ ràng.

## 4. amr: các phương thức xác thực được sử dụng

amr là một mảng các chuỗi tham chiếu phương thức xác thực. OIDC Core định nghĩa claim này; RFC 8176 đăng ký một tập giá trị tham chiếu phương thức xác thực thường dùng. Một số ví dụ:

| Giá trị amr | Ý nghĩa thường gặp |
|---|---|
| pwd | Xác thực bằng mật khẩu |
| otp | Mã xác thực dùng một lần |
| sms | Mã hoặc xác thực qua SMS |
| hwk | Khóa được bảo vệ bằng phần cứng |
| swk | Khóa được bảo vệ bằng phần mềm |
| mfa | Xác thực đa yếu tố |
| fpt | Nhận diện dấu vân tay |
| face | Nhận diện khuôn mặt |
| iris | Nhận diện mống mắt |
| sc | Thẻ thông minh |
| pin | Mã PIN |
| rba | Xác thực dựa trên rủi ro |
| pop | Proof of possession |

Đây là các giá trị tham chiếu, không phải danh sách đầy đủ và không có nghĩa mọi OP đều hỗ trợ hoặc phát hành chúng. Provider có thể dùng giá trị khác theo profile riêng. Client cần biết provider dùng giá trị nào, ý nghĩa cụ thể, cách ghi nhận nhiều phương thức và thời điểm claim phản ánh.

amr thường mô tả các phương thức đã tham gia vào quy trình xác thực, nhưng không nhất thiết cho biết thứ tự, mức độc lập, chất lượng triển khai hoặc phương thức nào là yếu tố quyết định. Ví dụ, amr chứa pwd và otp không tự cho biết OTP được gửi qua SMS, ứng dụng tạo mã hay thiết bị phần cứng nếu provider không phân biệt thêm. Không nên suy ra một yếu tố chống phishing chỉ từ một nhãn chung.

## 5. Quan hệ giữa acr, amr và auth_time

Ba claim này trả lời ba câu hỏi khác nhau:

| Claim | Ý nghĩa |
|---|---|
| acr | Ngữ cảnh/lớp xác thực nào được đáp ứng? |
| amr | Những phương thức nào đã được sử dụng? |
| auth_time | Người dùng được xác thực vào thời điểm nào? |

Ví dụ, ID token được phát hành lúc 15:00 nhưng auth_time là 09:00. Token mới không có nghĩa lần xác thực mới. acr có thể vẫn là một lớp xác thực mạnh mà người dùng đã đạt từ 09:00; amr mô tả phương thức trong lần xác thực đó. Nếu hành động yêu cầu xác thực trong vòng năm phút, client cần kiểm tra auth_time hoặc yêu cầu max_age phù hợp. acr và amr không thay thế kiểm tra độ mới.

Khi đánh giá thao tác nhạy cảm, ứng dụng có thể cần cả ba điều kiện: ngữ cảnh đủ mạnh, phương thức đáp ứng policy và thời điểm xác thực đủ gần. Việc chỉ kiểm tra acr có thể bỏ qua độ cũ của phiên; chỉ kiểm tra amr có thể không biết provider bảo đảm quy trình tổng thể đến mức nào.

## 6. Yêu cầu acr từ OP bằng acr_values

OIDC Authentication Request có thể dùng tham số **acr_values** để yêu cầu OP xử lý xác thực theo một hoặc nhiều ngữ cảnh mong muốn. Giá trị là danh sách các chuỗi acr được phân cách bằng khoảng trắng; thứ tự biểu thị mức ưu tiên mà client mong muốn.

Ví dụ:

~~~text
scope=openid
acr_values=urn:example:assurance:high%20urn:example:assurance:strong
~~~

Client đang đề nghị OP ưu tiên ngữ cảnh high rồi đến strong. Tuy nhiên, acr_values là một yêu cầu theo cơ chế OIDC, không tự biến giá trị được yêu cầu thành kết quả đã đạt. OP có thể có policy, phiên SSO hoặc khả năng riêng; client phải kiểm tra claim acr trong ID token nhận được.

Nếu policy yêu cầu một giá trị cụ thể, client cần dùng cơ chế yêu cầu claim bắt buộc phù hợp thay vì chỉ gửi một gợi ý. OIDC hỗ trợ Claims Request Parameter để yêu cầu claim acr là essential.

Ví dụ JSON claims request minh họa:

~~~json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": [
        "urn:example:assurance:high"
      ]
    }
  }
}
~~~

Claims request được truyền qua tham số claims theo quy tắc OIDC và phải được URL-encode khi đặt trong authorization request. Client cần xác nhận provider hỗ trợ yêu cầu claim và hiểu cách provider xử lý khi không thể đáp ứng. Nếu kết quả không thỏa policy, client phải từ chối hành động nhạy cảm.

## 7. Yêu cầu amr và kiểm soát việc provider trả claim

Client có thể yêu cầu claim amr qua Claims Request Parameter nếu provider hỗ trợ. Ví dụ yêu cầu claim amr theo dạng voluntary:

~~~json
{
  "id_token": {
    "amr": {
      "essential": false
    }
  }
}
~~~

Nếu client yêu cầu claim là essential, đó là yêu cầu mạnh hơn về việc claim phải được cung cấp để đáp ứng request. Tuy vậy, client vẫn cần kiểm tra nội dung amr trả về và đối chiếu với hợp đồng provider. Việc claim có mặt nhưng chứa giá trị không đủ cho policy không có nghĩa request đã được đáp ứng về mặt nghiệp vụ.

Không phải provider nào cũng phát hành đầy đủ amr hoặc hỗ trợ mọi cách yêu cầu claim. Một số OP chỉ trả claim khi có cấu hình riêng, profile liên kết hoặc quyền truy cập phù hợp. Client nên kiểm tra tài liệu provider, metadata và kết quả thực tế trong môi trường kiểm thử trước khi phụ thuộc vào claim.

Nếu provider không cung cấp amr, không tự suy ra phương thức từ giao diện đăng nhập, tên nút, email hoặc loại thiết bị. Khi policy cần dữ liệu này, phải có hợp đồng và cơ chế cung cấp đáng tin cậy hoặc không cho phép hành động yêu cầu dữ liệu đó.

## 8. Hợp đồng provider phải mô tả điều gì?

Khi tích hợp OP, nhóm ứng dụng và nhóm quản lý danh tính cần thống nhất hợp đồng cho acr và amr. Hợp đồng này nên được quản lý cùng cấu hình issuer và phiên bản tích hợp.

| Nội dung hợp đồng | Câu hỏi cần trả lời |
|---|---|
| Danh sách acr | Provider có thể trả những giá trị nào? |
| Ngữ nghĩa acr | Mỗi giá trị bảo đảm quy trình hoặc mức xác thực nào? |
| Quan hệ giữa các acr | Có thứ tự hoặc quan hệ bao hàm nào được cam kết không? |
| Danh sách amr | Provider dùng những mã phương thức nào và theo định nghĩa nào? |
| Thời điểm amr | Claim phản ánh phương thức của lần xác thực hiện tại hay có thể gồm dữ liệu từ phiên trước? |
| Phương thức SSO | Khi dùng phiên SSO cũ, acr/amr được giữ lại, cập nhật hay bị giới hạn ra sao? |
| Yêu cầu acr_values | Provider hỗ trợ những giá trị nào và xử lý khi không thể đáp ứng thế nào? |
| Claims request | Có hỗ trợ essential acr/amr không? |
| Lỗi và fallback | Request không đáp ứng được trả lỗi hay trả kết quả thấp hơn? |
| Phiên bản | Thay đổi semantics hoặc giá trị claim được thông báo và chuyển đổi thế nào? |

Hợp đồng nên có ví dụ ID token cho từng kịch bản, định nghĩa chính xác claim, điều kiện phát hành và các trường hợp lỗi. Không chỉ ghi một câu như “high nghĩa là MFA”; cần nêu phương thức nào được chấp nhận, yếu tố nào độc lập, yêu cầu user verification, cách xử lý recovery và ngoại lệ.

Nếu nhiều provider được hỗ trợ, mỗi issuer có hợp đồng riêng. Không tái sử dụng bảng ánh xạ acr/amr của provider A cho provider B chỉ vì tên claim giống nhau.

## 9. Ánh xạ acr/amr sang policy nội bộ

Ứng dụng nên tạo một lớp ánh xạ từ claim đã xác minh sang policy nội bộ. Ví dụ:

| Policy nội bộ | Điều kiện từ provider minh họa | Hành động được phép |
|---|---|---|
| STANDARD | acr tương ứng lớp cơ bản theo hợp đồng | Xem dữ liệu thông thường |
| STRONG | acr được hợp đồng xác định là xác thực mạnh | Thay đổi một số thông tin cá nhân |
| HIGH_RISK | acr đạt profile assurance cao và auth_time còn mới | Phê duyệt giao dịch nhạy cảm |

Các tên STANDARD, STRONG và HIGH_RISK là nhãn policy nội bộ, không phải giá trị chuẩn của OIDC. Mỗi ánh xạ phải được chủ sở hữu bảo mật phê duyệt và kiểm thử.

Ví dụ logic khái niệm:

~~~text
1. Xác minh chữ ký và claim ID token.
2. Xác nhận iss, aud, exp, nonce và các điều kiện bắt buộc.
3. Đọc acr và amr đã được provider xác nhận.
4. Đọc auth_time nếu hành động có yêu cầu độ mới.
5. Ánh xạ kết quả theo hợp đồng của issuer.
6. Kiểm tra policy của hành động và tài nguyên.
7. Cho phép, yêu cầu step-up hoặc từ chối.
~~~

Không so sánh chuỗi acr theo thứ tự từ điển hoặc số thứ tự tự đặt nếu provider chưa cam kết quan hệ thứ bậc. Không đếm số phần tử amr để kết luận mức assurance. Nếu claim thiếu, không rõ nghĩa hoặc không khớp hợp đồng, policy nên xử lý theo hướng không đủ điều kiện cho hành động nhạy cảm.

## 10. Xác minh ID token trước khi tin acr/amr

acr và amr là claim trong ID token; client chỉ được tin chúng sau khi xác minh token theo OIDC. Một quy trình cơ bản gồm:

1. Xác minh chữ ký bằng khóa tin cậy của issuer, dùng thuật toán được cho phép.
2. Kiểm tra iss khớp chính xác issuer đã cấu hình.
3. Kiểm tra aud chứa client_id; xử lý azp khi áp dụng.
4. Kiểm tra exp, iat và các điều kiện thời gian.
5. Kiểm tra nonce khớp giao dịch đăng nhập nếu đã gửi nonce.
6. Kiểm tra auth_time khi request có max_age hoặc policy yêu cầu độ mới.
7. Sau đó mới đọc acr/amr và ánh xạ theo hợp đồng provider.

Không tin claim lấy từ query string, response không được xác minh, UserInfo không gắn với subject đã xác thực hoặc dữ liệu frontend tự khai báo. Không dùng access token thay ID token để đánh giá acr/amr của lần đăng nhập nếu API token không có hợp đồng claim riêng cho mục đích đó.

Nếu dùng UserInfo endpoint để lấy thêm dữ liệu, client cần kiểm tra subject trong UserInfo khớp với sub của ID token. Không để thông tin từ một nguồn khác ghi đè claim xác thực đã được xác minh.

## 11. Step-up authentication dựa trên hợp đồng

Khi một hành động yêu cầu mức xác thực cao hơn phiên hiện tại, ứng dụng có thể khởi tạo một OIDC Authentication Request mới với acr_values hoặc Claims Request Parameter để yêu cầu ngữ cảnh cần thiết. Có thể kết hợp prompt=login hoặc max_age nếu cần xác thực mới, nhưng các tham số này có mục đích riêng.

Ví dụ một hành động yêu cầu ngữ cảnh high:

~~~text
response_type=code
scope=openid
prompt=login
max_age=300
acr_values=urn:example:assurance:high
state=TRANSACTION_STATE
nonce=TRANSACTION_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
~~~

Nếu cần bảo đảm acr phải có giá trị cụ thể, client có thể yêu cầu claim acr essential qua claims parameter theo hợp đồng provider. Sau callback, client xác minh ID token và kiểm tra acr thực tế, auth_time và các claim cần thiết trước khi cho phép hành động.

Nếu provider trả acr thấp hơn yêu cầu, không trả acr, hoặc không thể xác thực lại, ứng dụng không nên âm thầm hạ policy. Có thể yêu cầu người dùng chọn phương thức khác, chuyển sang luồng hỗ trợ hoặc từ chối thao tác. Quyết định fallback phải được thiết kế trước và không được làm yếu policy một cách vô tình.

## 12. Những giới hạn khi diễn giải amr

amr là thông tin mô tả phương thức, không phải báo cáo kiểm toán chi tiết về toàn bộ quy trình. Cần lưu ý:

- amr có thể không mô tả thứ tự hoặc vai trò của từng phương thức.
- Một giá trị như mfa không tự cho biết những yếu tố nào được dùng hoặc chúng có độc lập hay không.
- otp không nói rõ mã đến qua SMS, ứng dụng tạo mã hay thiết bị phần cứng nếu provider không phân biệt.
- hwk hoặc swk không tự chứng minh phương thức chống phishing hoặc có user verification.
- Một số phương thức sinh trắc học có thể chỉ mở khóa khóa trên thiết bị; không có nghĩa dữ liệu sinh trắc học được gửi đến OP.
- Claim có thể phản ánh quy trình xác thực gần nhất của phiên SSO, không nhất thiết là một lần xác thực mới trong giao dịch hiện tại.

Nếu policy yêu cầu yếu tố chống phishing, xác thực đa yếu tố độc lập hoặc xác thực bằng thiết bị được quản lý, phải có ngữ nghĩa rõ trong hợp đồng acr hoặc một claim/profile khác đã được provider cam kết. Không tự suy ra từ một chuỗi amr đơn lẻ.

## 13. Áp dụng cho Web, SPA, Mobile và dịch vụ

### Web backend

Backend thực hiện Authorization Code Flow, giữ transaction state và xác minh ID token tại server. Khi nhận acr/amr, backend ánh xạ theo hợp đồng issuer và lưu kết quả assurance cùng thời điểm xác thực trong phiên có thời hạn phù hợp. Các hành động nhạy cảm phải được kiểm tra lại ở backend.

### SPA

SPA nhận ID token qua Authorization Code Flow + PKCE. Vì mã chạy trong trình duyệt có thể bị quan sát hoặc tác động bởi XSS, không nên để JavaScript tự quyết định cuối cùng rằng người dùng đủ assurance cho giao dịch nhạy cảm. Backend/API cần xác minh token hoặc nhận kết quả đã xác minh từ một thành phần tin cậy rồi thực thi policy.

### Mobile

Ứng dụng mobile dùng trình duyệt hệ thống và Authorization Code + PKCE. Sau callback, ứng dụng xác minh ID token theo cấu hình issuer hoặc gửi kết quả đến backend để kiểm tra. Không suy ra amr từ loại thiết bị, cảm biến sinh trắc học hoặc màn hình đăng nhập; chỉ dùng claim được provider phát hành và hợp đồng xác nhận.

### Service-to-service

Client credentials thường đại diện cho workload, không có người dùng cuối đang xác thực qua OIDC. Vì vậy, acr/amr của người dùng không phải claim mặc định cho luồng này. Nếu service thực hiện thao tác thay mặt người dùng, cần giữ ngữ cảnh delegated identity và xác định thành phần nào chịu trách nhiệm đánh giá assurance của người dùng. Không gán claim xác thực người dùng cho workload chỉ vì workload có credential mạnh.

## 14. Lỗi thường gặp và cách phòng tránh

| Lỗi | Rủi ro | Cách phòng tránh |
|---|---|---|
| Coi acr là thang điểm toàn cầu | Ánh xạ sai mức bảo đảm giữa các provider | Dùng semantics theo hợp đồng issuer |
| Coi amr có mfa là đủ cho mọi hành động | Không biết yếu tố nào và quy trình nào đã được dùng | Xác định policy và bảo đảm cụ thể trong hợp đồng |
| Đếm số giá trị amr | Số phương thức không phản ánh mức assurance | Đánh giá ngữ nghĩa từng giá trị và acr |
| Tin acr/amr trước khi xác minh ID token | Claim có thể bị giả mạo hoặc tráo | Xác minh chữ ký và claim OIDC trước |
| Dùng hợp đồng provider A cho provider B | Cùng chuỗi có thể mang nghĩa khác nhau | Ánh xạ theo issuer và phiên bản |
| Bỏ qua auth_time | Phiên mạnh nhưng quá cũ vẫn được dùng | Kết hợp max_age và kiểm tra auth_time |
| Chấp nhận acr thấp hơn mà không báo | Policy bị hạ cấp âm thầm | Từ chối hoặc step-up theo fallback đã duyệt |
| Dựa vào UI hoặc thiết bị để suy ra amr | Thông tin không được xác minh | Chỉ dựa vào claim từ provider đã xác thực |

## 15. Ví dụ tổng hợp: phê duyệt khoản chi

Một doanh nghiệp dùng OP nội bộ để đăng nhập vào cổng phê duyệt. Hợp đồng provider định nghĩa acr urn:corp:assurance:standard cho đăng nhập thông thường và urn:corp:assurance:transaction-approval cho quy trình xác thực được chấp thuận dành cho phê duyệt khoản chi. Provider cũng công bố các giá trị amr theo RFC 8176 hoặc profile nội bộ đã thống nhất.

Khi người dùng mở bảng điều khiển, ứng dụng chấp nhận policy STANDARD. Khi người dùng phê duyệt khoản chi lớn, backend yêu cầu ngữ cảnh transaction-approval và xác thực mới trong giới hạn thời gian. OP thực hiện quy trình phù hợp, sau đó trả ID token đã ký có acr, amr và auth_time.

Backend xác minh chữ ký, iss, aud, exp, nonce và auth_time. Sau đó backend đối chiếu acr với hợp đồng issuer, kiểm tra amr nếu policy yêu cầu một phương thức cụ thể và xác nhận lần xác thực đủ mới. Nếu mọi điều kiện thỏa mãn, backend cho phép phê duyệt. Nếu acr không khớp hoặc auth_time quá cũ, backend yêu cầu step-up lại hoặc từ chối.

Ứng dụng không suy luận rằng khoản chi đã được bảo vệ chỉ vì amr chứa hai giá trị. Quyết định dựa trên semantics provider cam kết, policy nội bộ và trạng thái giao dịch cụ thể.

## 16. Checklist tích hợp provider

Trước khi sử dụng acr/amr để bảo vệ chức năng, hãy xác nhận:

- [ ] Đã xác định issuer và phiên bản hợp đồng provider.
- [ ] Provider công bố danh sách acr và ý nghĩa bảo đảm của từng giá trị.
- [ ] Provider công bố danh sách amr, định nghĩa và điều kiện phát hành.
- [ ] Đã xác định quan hệ giữa acr nếu policy cần phân cấp; không tự suy ra thứ bậc.
- [ ] Đã thống nhất cách yêu cầu acr_values và Claims Request Parameter.
- [ ] Đã biết provider xử lý request không đáp ứng được, claim thiếu hoặc essential claim không thể trả như thế nào.
- [ ] ID token được xác minh chữ ký, iss, aud, exp, nonce và auth_time trước khi tin acr/amr.
- [ ] Policy nội bộ ánh xạ claim theo issuer, không dùng chung mặc định cho mọi provider.
- [ ] Có kiểm tra độ mới xác thực khi hành động yêu cầu.
- [ ] Không suy ra MFA, chống phishing hoặc yếu tố độc lập chỉ từ số lượng amr.
- [ ] Backend/API thực thi policy cho hành động nhạy cảm.
- [ ] Có test cho acr không khớp, amr thiếu, provider đổi semantics, token cũ và step-up thất bại.

## 17. Những điểm cần ghi nhớ

- acr mô tả lớp/ngữ cảnh xác thực; amr mô tả phương thức đã sử dụng.
- auth_time cho biết thời điểm xác thực; không thay thế acr hoặc amr.
- Ý nghĩa acr thường phụ thuộc OP, profile hoặc hợp đồng liên kết; không có thang thứ bậc toàn cầu cho mọi chuỗi.
- amr có các giá trị tham chiếu trong RFC 8176, nhưng provider có thể hỗ trợ tập giá trị và ngữ nghĩa cụ thể.
- acr_values là cách yêu cầu ngữ cảnh; claim acr trong ID token mới cho biết OP báo cáo kết quả nào.
- Có thể yêu cầu acr là essential qua Claims Request Parameter nếu provider hỗ trợ; client vẫn phải kiểm tra kết quả.
- Chỉ tin acr/amr sau khi xác minh ID token và đối chiếu issuer với hợp đồng tương ứng.
- Không đếm giá trị amr hoặc dựa vào tên claim để kết luận MFA, chống phishing hay assurance.
- Step-up cần policy rõ, yêu cầu phù hợp và xác minh claim sau xác thực; không âm thầm hạ cấp khi provider không đáp ứng.

Khi tích hợp acr và amr, hãy thống nhất với provider chính xác từng giá trị có nghĩa gì, quy trình nào tạo ra giá trị đó, claim được phát hành trong trường hợp nào và ứng dụng sẽ ánh xạ nó sang policy nào. Hợp đồng rõ ràng giúp ứng dụng đánh giá mức xác thực nhất quán thay vì suy diễn từ những chuỗi claim không có ngữ nghĩa chung.

