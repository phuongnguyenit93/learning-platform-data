# Tham số yêu cầu xác thực lại, mức xác thực và gợi ý đăng nhập

Một người dùng có phiên SSO không có nghĩa mọi thao tác tiếp theo đều có đủ độ mới hoặc mức xác thực cần thiết. Ứng dụng có thể cần xác thực lại trước khi đổi thông tin quan trọng, yêu cầu mức xác thực cao hơn khi phê duyệt giao dịch hoặc gợi ý đúng tài khoản và nhà cung cấp danh tính để giảm nhầm lẫn.

OIDC và Keycloak có những tham số phục vụ các nhu cầu đó. Điều quan trọng là phân biệt yêu cầu chính sách với gợi ý giao diện, đồng thời kiểm tra kết quả đã xác minh thay vì cho rằng gửi một tham số là chính sách đã được đáp ứng.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt `prompt`, `max_age`, `auth_time`, `acr_values` và các gợi ý đăng nhập.
- Thiết kế yêu cầu xác thực lại theo độ mới hoặc mức xác thực.
- Hiểu quan hệ giữa ACR, AMR và chính sách xác thực thực tế.
- Xử lý xác thực im lặng khi trình duyệt hoặc phiên không đáp ứng điều kiện.
- Dùng `login_hint`, `kc_idp_hint` và những gợi ý khác mà không biến chúng thành bằng chứng danh tính.
- Liên kết step-up với đúng người dùng và thao tác nghiệp vụ.

Bài học tập trung vào Authorization Code Flow của client OIDC tích hợp Keycloak, không phụ thuộc ngôn ngữ hay framework. Tập tham số được hỗ trợ, cách cấu hình mức xác thực và các giới hạn cần được kiểm tra trên phiên bản triển khai.

## 2. Bốn nhu cầu khác nhau

| Nhu cầu | Ví dụ | Cơ chế cần xem xét |
|---|---|---|
| Muốn người dùng tương tác xác thực lại | Trước khi thay đổi thiết lập nhạy cảm | `prompt=login` cùng chính sách xác thực và kiểm tra kết quả |
| Muốn xác thực đủ gần thời điểm hiện tại | Chấp nhận xác thực trong vài phút gần đây | `max_age` và xác minh `auth_time` |
| Muốn mức xác thực phù hợp | Yêu cầu một mức đã định nghĩa có MFA | `acr_values`, yêu cầu claim khi hỗ trợ và cấu hình mức xác thực |
| Muốn giảm thao tác chọn tài khoản/IdP | Điền sẵn tên đăng nhập hoặc chọn broker | `login_hint`, `kc_idp_hint` và gợi ý tương ứng |

Một gợi ý đúng tài khoản không bảo đảm xác thực mới. Xác thực mới không tự bảo đảm MFA. Có MFA không tự cấp quyền phê duyệt nghiệp vụ.

Hãy mô tả chính sách trước khi lựa chọn tham số.

## 3. Prompt: điều khiển yêu cầu tương tác

`prompt` cho phép client thể hiện mong muốn về tương tác tại authorization endpoint theo OIDC. Những giá trị có thể gặp gồm `login`, `none`, `consent` và `select_account`, với mức hỗ trợ cần được kiểm tra ở triển khai thực tế.

| Giá trị | Ý nghĩa giao thức khái quát | Không nên suy ra |
|---|---|---|
| `login` | Yêu cầu xác thực lại thay vì chỉ dựa vào phiên hiện có theo cách thông thường | Luôn nhập password, luôn có MFA hoặc luôn chọn đúng người dùng cũ |
| `none` | Không hiển thị tương tác người dùng | Được phép bỏ qua điều kiện chưa đáp ứng |
| `consent` | Yêu cầu xử lý sự chấp thuận theo ngữ cảnh hỗ trợ | Người dùng được tự cấp quyền nghiệp vụ |
| `select_account` | Yêu cầu trải nghiệm chọn tài khoản khi được hỗ trợ | Chứng minh tài khoản cuối cùng có cùng chủ thể với phiên ứng dụng ban đầu |

Không kết hợp `none` với các giá trị prompt yêu cầu tương tác. Nếu một tổ hợp không hợp lệ hoặc không được hỗ trợ, xử lý lỗi theo giao thức thay vì tự nới chính sách.

### Prompt login không đồng nghĩa hỏi password

Keycloak có thể dùng những phương thức khác như OTP, passkey hoặc broker tùy cấu hình. Mục tiêu là xác thực lại theo chính sách, không nhất thiết là một loại biểu mẫu duy nhất.

Nếu xác thực được chuyển tới IdP bên ngoài, cách yêu cầu được thực thi hoặc chuyển tiếp còn phụ thuộc tích hợp. Không giả định `prompt=login` tại Keycloak luôn buộc nhà cung cấp bên ngoài hỏi lại password nếu chưa kiểm tra đường broker.

## 4. Max age: yêu cầu độ mới của xác thực

`max_age` thể hiện độ tuổi tối đa của lần xác thực người dùng mà client muốn chấp nhận, theo đơn vị giây trong OIDC.

Ví dụ:

```text
max_age=300
```

nghĩa là client yêu cầu lần xác thực phù hợp không cũ hơn khoảng 300 giây theo điều kiện giao thức. Nếu không đáp ứng, nhà cung cấp cần thực hiện xác thực lại hoặc trả lỗi thích hợp với ngữ cảnh.

`max_age=0` thể hiện yêu cầu xác thực mới theo quy tắc OIDC. Không nên chỉ nhìn giao diện để kết luận yêu cầu đã được đáp ứng.

### Auth time mới là dữ liệu cần đối chiếu

Khi sử dụng `max_age`, client cần kiểm tra claim `auth_time` trong ID token theo yêu cầu giao thức. Giá trị này biểu diễn thời điểm xác thực theo NumericDate, tức thời gian dạng số giây theo quy ước của JWT/OIDC.

Mô hình kiểm tra:

```text
Token đã được xác minh
AND auth_time có mặt theo hợp đồng của yêu cầu
AND thời điểm hiện tại - auth_time nằm trong giới hạn cho phép
AND độ lệch đồng hồ được giới hạn hợp lý
```

Thư viện OIDC nên thực hiện các bước phù hợp. Không lấy một `auth_time` từ payload chưa xác minh để quyết định cho phép thao tác nhạy cảm.

### Iat không thay thế auth time

Một token có thể vừa được phát hành từ phiên SSO cũ:

```text
Lần xác thực: 08:00
Token mới được phát: 10:00
```

`iat` gần 10:00 không tự chứng minh người dùng vừa xác thực lúc 10:00. Dùng nhầm thời điểm phát token làm độ mới xác thực có thể khiến chính sách luôn được coi là đạt sau mỗi lần làm mới token.

## 5. ACR: mức xác thực theo hợp đồng đã định nghĩa

ACR là Authentication Context Class Reference. Claim `acr` và tham số `acr_values` mô tả lớp ngữ cảnh xác thực theo những giá trị mà các bên đã thống nhất.

Ví dụ một tổ chức có thể định nghĩa:

```text
urn:company:acr:basic
urn:company:acr:mfa
```

Đây là định danh minh họa do tổ chức đặt. Tên có chữ `mfa` không tự tạo ra MFA và không có nghĩa mọi sản phẩm sẽ hiểu nó giống nhau.

Cần có cấu hình và tài liệu liên kết:

```text
Giá trị ACR
  -> chính sách hoặc mức xác thực
  -> những điều kiện thực tế phải hoàn tất
  -> thời gian và phạm vi được chấp nhận
```

### Acr values là yêu cầu, không phải bằng chứng

Client có thể gửi:

```text
acr_values=urn:company:acr:mfa
```

hoặc một danh sách giá trị theo cú pháp được hỗ trợ. Nhưng không được gán `mfaSatisfied=true` trong phiên chỉ vì URL có tham số này.

Cần kiểm tra kết quả `acr` đã được xác minh và chính sách mà issuer thực sự áp dụng. Một yêu cầu có tính ưu tiên hoặc không được triển khai hỗ trợ đầy đủ không tự bảo đảm mức mong muốn đã được đáp ứng.

Nếu dùng cơ chế yêu cầu claim thiết yếu theo khả năng của OIDC và Keycloak, vẫn phải kiểm tra kết quả và hành vi từ chối khi không thể đáp ứng. Không coi cấu trúc JSON trong tham số `claims` là thay thế cho cấu hình mức xác thực tại máy chủ.

## 6. Cấu hình mức xác thực trong Keycloak

Keycloak có những cơ chế hỗ trợ mô hình mức xác thực và step-up theo phiên bản, cấu hình flow và chính sách client.

Trước khi cho client yêu cầu một ACR, cần xác định:

- Giá trị ACR nào được chấp nhận.
- Chúng ánh xạ tới mức xác thực nào nếu triển khai dùng cơ chế ánh xạ đó.
- Flow nào thực hiện những bước tương ứng.
- Người dùng chưa có credential cần thiết được xử lý ra sao.
- Thời gian mức xác thực được giữ và điều kiện phải thực hiện lại.
- Client nào được phép yêu cầu hoặc có mức tối thiểu nào.
- Kết quả nào được phát vào ID token hoặc access token theo mapper và hồ sơ token.

Không phát một claim `acr` cố định bằng mapper rồi xem đó là bằng chứng rằng người dùng đã hoàn tất những bước tương ứng.

### Mức xác thực không phải quyền nghiệp vụ

Người dùng hoàn tất một mức có MFA chưa chắc được phê duyệt hóa đơn. Họ vẫn cần role, membership tenant và điều kiện tài nguyên.

Một chính sách có thể yêu cầu:

```text
Đúng người dùng và phiên nghiệp vụ
AND đủ quyền phê duyệt
AND mức xác thực đạt hợp đồng
AND độ mới xác thực trong giới hạn
AND hóa đơn thuộc phạm vi được phép
```

ACR giải quyết một phần của biểu thức, không thay mọi phần còn lại.

## 7. AMR khác ACR

AMR là Authentication Methods References, thường dùng để mô tả các phương thức xác thực đã được sử dụng khi triển khai cung cấp claim tương ứng.

| Khái niệm | Câu hỏi |
|---|---|
| ACR | Kết quả thuộc lớp ngữ cảnh xác thực nào theo hợp đồng? |
| AMR | Những phương thức nào được báo cáo là đã dùng? |
| Auth time | Thời điểm xác thực được báo cáo là khi nào? |
| Role/permission | Người dùng được thực hiện hành động nào? |

Không giả định Keycloak luôn phát `amr` trong mọi token hoặc mọi phiên bản. Cần cấu hình và kiểm tra nguồn tạo claim nếu ứng dụng phụ thuộc nó.

Cũng không chỉ đếm số phần tử AMR rồi suy ra một mức bảo đảm. Hai giá trị không tự tương đương hai yếu tố độc lập; ý nghĩa phải được thỏa thuận và thực hiện đúng ở nguồn xác thực.

Ứng dụng nên ưu tiên một hợp đồng mức xác thực rõ ràng, thay vì tự suy diễn từ tên các phương thức không được định nghĩa thống nhất.

## 8. Yêu cầu claim ACR khi cần thiết

Một yêu cầu OIDC có thể sử dụng tham số `claims` theo khả năng của máy chủ và client. Ví dụ khái niệm:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:company:acr:mfa"]
    }
  }
}
```

JSON này phải được mã hóa đúng khi đưa vào yêu cầu, và triển khai phải hỗ trợ ngữ nghĩa tương ứng. Nó không tự tạo một giá trị ACR mới hay tự gắn giá trị đó với một flow.

Trước khi dùng trong chính sách nhạy cảm, thử các trường hợp:

- Người dùng có thể đáp ứng mức yêu cầu.
- Người dùng chưa có phương thức cần thiết.
- Giá trị ACR không được cấu hình.
- Người dùng hủy bước xác thực.
- Máy chủ không thể hoàn tất mà không tương tác.

Client phải từ chối việc tiếp tục nghiệp vụ nếu kết quả không đáp ứng hợp đồng. Không chỉ kiểm tra HTTP cuối cùng đã về callback thành công.

## 9. Prompt none và xác thực im lặng

`prompt=none` yêu cầu xử lý mà không hiển thị tương tác. Nó có thể hữu ích khi client muốn kiểm tra một phiên đã có trong điều kiện phù hợp.

Nếu không thể hoàn tất mà cần đăng nhập, chọn tài khoản, consent hoặc tương tác khác, máy chủ trả lỗi theo ngữ cảnh thay vì tự bỏ điều kiện.

Các tên lỗi như `login_required`, `interaction_required` hoặc lỗi liên quan khác có thể xuất hiện theo giao thức và triển khai. Client cần dùng SDK hoặc xử lý theo hợp đồng, không xem mọi lỗi là mất tài khoản.

### Không lặp vô hạn trong nền

Nếu môi trường trình duyệt chặn cookie ở ngữ cảnh bên thứ ba hoặc iframe, xác thực im lặng có thể thất bại dù người dùng có phiên SSO trong một ngữ cảnh khác.

Không giải quyết bằng cách giảm yêu cầu xác thực hoặc polling authorization endpoint liên tục. Chuyển sang trải nghiệm tương tác được hỗ trợ khi cần, giữ dữ liệu giao dịch mới và thông báo phù hợp.

`prompt=none` đi cùng một yêu cầu mức cao hoặc độ mới mà phiên hiện tại không đáp ứng có thể dẫn đến lỗi. Đây có thể là kết quả đúng của chính sách.

## 10. Login hint: hỗ trợ nhập liệu, không chứng minh danh tính

`login_hint` cung cấp gợi ý về người dùng mà client muốn đăng nhập, chẳng hạn một username hoặc định danh được triển khai hỗ trợ.

Ví dụ:

```text
login_hint=employee-42
```

Gợi ý có thể giúp điền sẵn hoặc định hướng trải nghiệm. Nó không thay password, passkey, MFA hoặc việc xác minh kết quả OIDC.

Người dùng cuối cùng có thể là một tài khoản khác theo flow và lựa chọn được cho phép. Ứng dụng phải dùng kết quả đã xác minh để biết ai đăng nhập.

### Không đặt dữ liệu nhạy cảm trong hint

Tham số authorization có thể xuất hiện trong URL, log hoặc hệ thống quan sát. Không dùng login hint để chuyển mật khẩu, token hoặc dữ liệu hồ sơ không cần thiết.

Nếu hint là email hoặc mã nhân viên, cân nhắc nhu cầu và phạm vi tiết lộ. Chỉ truyền dữ liệu phục vụ trải nghiệm thực tế.

## 11. Kc idp hint: gợi ý tuyến đăng nhập qua broker

`kc_idp_hint` là tham số đặc thù Keycloak thường dùng để gợi ý một identity provider đã được cấu hình, thông qua alias phù hợp.

Ví dụ:

```text
kc_idp_hint=workforce-idp
```

Nó có thể đưa người dùng tới tuyến đăng nhập mong muốn theo flow và cấu hình. Nhưng alias trong yêu cầu không tự chứng minh nguồn xác thực cuối cùng hoặc mức bảo đảm đạt được.

Cần kiểm tra:

- Alias có thuộc danh sách được ứng dụng và realm cho phép không.
- Flow có thực hiện tuyến đó như mong muốn không.
- Phiên tại IdP ngoài được tái sử dụng hay phải xác thực lại theo chính sách nào.
- Những thuộc tính hoặc mức xác thực nào được tin cậy từ nguồn đó.
- Ứng dụng kiểm tra bằng chứng cần thiết ở kết quả nào nếu nghiệp vụ yêu cầu nguồn cụ thể.

Không cho người gọi tùy ý lựa chọn một nguồn ít tin cậy hơn để đáp ứng một nghiệp vụ vốn cần nguồn nội bộ, nếu đó không phải chính sách đã được thiết kế.

Issuer của token Keycloak mà ứng dụng nhận vẫn cần được xác minh đúng. Một gợi ý broker không thay việc xác minh issuer hoặc tạo ra một nguồn trust mới tự động.

## 12. Những gợi ý khác và giới hạn của chúng

Các tích hợp OIDC có thể dùng những tham số như `ui_locales` hoặc `id_token_hint` theo mục đích và khả năng hỗ trợ.

- `ui_locales` gợi ý ngôn ngữ giao diện, không thay chính sách xác thực.
- `id_token_hint` cung cấp ngữ cảnh theo giao thức ở endpoint và luồng thích hợp; không phải một cách bỏ qua việc xác minh phiên ứng dụng.

Không nhầm `id_token_hint` trong yêu cầu xác thực với cách nó được sử dụng ở cơ chế logout. Endpoint và điều kiện xử lý khác nhau.

ID token là dữ liệu nhạy cảm cần được bảo vệ. Không đưa token vào URL hoặc log một cách tùy tiện ngoài cách thư viện và giao thức thực sự yêu cầu.

Mọi tham số chỉ được sử dụng từ cấu hình hoặc đầu vào đã kiểm tra. Không làm một proxy nhận toàn bộ query của người gọi rồi chuyển nguyên tới authorization endpoint bằng client có trust cao.

## 13. Ví dụ yêu cầu xác thực lại cho thao tác nhạy cảm

Giả sử ứng dụng cần người dùng có một mức MFA đã thống nhất và xác thực trong vòng 5 phút để phê duyệt một giao dịch.

Yêu cầu khái niệm:

```text
response_type=code
client_id=finance-portal
redirect_uri=https://finance.example.internal/oidc/callback
scope=openid
state=<gia-tri-moi-rang-buoc-giao-dich>
nonce=<nonce-moi>
code_challenge=<challenge-cua-giao-dich>
code_challenge_method=S256
max_age=300
acr_values=urn:company:acr:mfa
```

Các tham số phải được mã hóa đúng bởi thư viện. Ví dụ không khẳng định chỉ cần gửi `acr_values` là mọi realm sẽ thực hiện MFA; Keycloak phải có chính sách tương ứng và client phải kiểm tra kết quả.

Nếu nghiệp vụ cần chủ động yêu cầu xác thực lại thay vì chấp nhận một lần đủ mới đã có, có thể xem xét `prompt=login` cùng hợp đồng kiểm tra phù hợp. Đừng thêm mọi tham số như một tập công thức mà chưa biết chúng phục vụ điều kiện nào.

### Dữ liệu giao dịch phía ứng dụng

```text
Issuer và subject của người đang thực hiện nghiệp vụ
Giao dịch hoặc tài nguyên cần phê duyệt
Mức xác thực mong đợi
Giới hạn độ mới
State, nonce và PKCE của lần yêu cầu mới
Thời hạn và trạng thái xử lý một lần
```

Callback phải thuộc đúng giao dịch và đúng trình duyệt. Không nâng quyền chỉ từ một query `mfa=success` do người gọi đưa vào.

## 14. Step-up phải gắn với đúng người dùng

Trong lúc xác thực lại, người dùng có thể đổi tài khoản, hoặc flow có thể cho phép chọn tài khoản khác.

Nếu ứng dụng đang phê duyệt giao dịch dưới danh tính A nhưng kết quả mới là B, không tự gán bằng chứng của B cho phiên nghiệp vụ A.

Cần xác định chính sách rõ ràng:

```text
Cùng issuer và subject mong đợi
  -> có thể tiếp tục bước nâng mức nếu các điều kiện khác đạt

Danh tính khác
  -> từ chối bước nâng mức cho giao dịch cũ
  -> hoặc thực hiện quy trình chuyển tài khoản riêng có chủ ý
```

`login_hint` không phải bằng chứng bảo đảm cùng người. Nó chỉ giúp trải nghiệm.

Cũng không dùng email trùng nhau để xem hai subject khác nhau là cùng tài khoản mà không có quy trình liên kết có thẩm quyền.

## 15. Step-up phải gắn với thời gian và thao tác

Không lưu một cờ:

```text
session.mfa = true
```

rồi dùng vô thời hạn cho mọi thao tác của phiên.

Cần lưu hoặc suy ra từ bằng chứng đã xác minh:

- Mức nào đã được đáp ứng theo hợp đồng.
- Đối với chủ thể nào.
- Thời điểm xác thực có liên quan.
- Thời gian có thể sử dụng bằng chứng theo chính sách.
- Giao dịch hoặc phạm vi hành động mà bằng chứng được áp dụng nếu cần.

Một thao tác có giá trị cao có thể cần yêu cầu mới hoặc giới hạn hẹp hơn. Mức xác thực tại Keycloak và cách ứng dụng chấp nhận nó theo thời gian phải nhất quán.

### Không nhầm xác thực lại với xác nhận nội dung giao dịch

Đăng nhập lại chứng minh một điều kiện về người dùng và ngữ cảnh xác thực. Nó không tự chứng minh người dùng đã đọc và đồng ý với số tiền, người nhận hoặc tài nguyên cụ thể.

Nếu cần xác nhận giao dịch, phải có quy trình liên kết nội dung và quyết định phù hợp. Không dùng một lần MFA chung thay cho mọi bằng chứng chấp thuận nghiệp vụ.

## 16. API kiểm tra mức xác thực ở đâu?

ID token phục vụ client OIDC. Nếu API cần tự kiểm tra mức hoặc độ mới, phải có một hợp đồng access token hoặc cơ chế ủy quyền đáng tin cậy cung cấp bằng chứng thích hợp.

Không chuyển ID token tới API như một access token chỉ vì nó có `acr` hoặc `auth_time`.

Các câu hỏi cần giải quyết:

```text
API có nhận claim mức và độ mới trong access token không?
Nguồn phát claim có phản ánh chính sách thật không?
Audience có đúng API không?
API so sánh thời gian và mức theo hợp đồng nào?
Khi bằng chứng thiếu hoặc không đủ mới, API phản hồi thế nào để client step-up?
```

Nếu gateway hoặc backend trung gian thực hiện quyết định thay, cần ranh giới trust và cơ chế chống giả mạo rõ ràng. Một header từ trình duyệt nói `acr=mfa` không phải bằng chứng.

Role vẫn phải được kiểm tra độc lập. Mức xác thực cao không tự làm người dùng thành quản trị viên hoặc mở phạm vi tenant khác.

## 17. Refresh và độ mới xác thực

Làm mới access token không tự tương đương với người dùng vừa xác thực lại. Token mới có thể có thời điểm phát hành mới, trong khi ngữ cảnh xác thực bắt nguồn từ phiên trước đó.

Vì vậy:

- Không dùng `iat` mới để kéo dài độ mới xác thực vô hạn.
- Không tự đặt lại thời điểm xác thực trong phiên ứng dụng sau mỗi refresh.
- Kiểm tra `auth_time`, ACR hoặc bằng chứng tương ứng theo hồ sơ token đang dùng.
- Khi không còn đáp ứng chính sách, khởi tạo giao dịch xác thực phù hợp thay vì chỉ refresh tiếp.

Token đã phát hành cũng không tự đổi khi cấu hình mức xác thực hoặc mapper thay đổi. Những bước giảm quyền hoặc xử lý sự cố cần xem token, phiên và nơi thực thi theo cơ chế thực tế.

## 18. Xử lý lỗi và khả dụng

Những trường hợp cần được coi là kết quả có thể xảy ra:

- Người dùng hủy xác thực lại.
- Người dùng không có phương thức để đáp ứng mức yêu cầu.
- Phiên không đủ mới và `prompt=none` không cho tương tác.
- ACR không được cấu hình hoặc không được hỗ trợ.
- Broker không thực thi yêu cầu như kỳ vọng.
- Cookie hoặc ngữ cảnh iframe không cho phép xác thực im lặng.
- Callback hết hạn hoặc không khớp state/nonce.

Không hạ yêu cầu tự động chỉ vì mức cao thất bại. Ứng dụng có thể cho người dùng quay lại thao tác thông thường, bắt đầu lại giao dịch hoặc liên hệ hỗ trợ theo quy trình, nhưng nghiệp vụ nhạy cảm phải giữ điều kiện đã đặt.

Tránh vòng lặp chuyển hướng: nếu kết quả tiếp tục không đủ mức, dừng có kiểm soát và báo lỗi phù hợp thay vì yêu cầu đăng nhập lại vô hạn.

## 19. Ma trận kiểm tra

| Trường hợp | Điều cần xác minh |
|---|---|
| Phiên cũ và `max_age` ngắn | Không coi token mới là xác thực mới chỉ từ iat |
| `max_age` được yêu cầu | Có và kiểm tra auth_time theo hợp đồng |
| `prompt=login` | Chính sách xác thực lại thực sự được thực hiện, gồm đường broker liên quan |
| `prompt=none`, đủ điều kiện | Hoàn tất không tương tác theo hỗ trợ |
| `prompt=none`, cần tương tác | Trả lỗi phù hợp, không bỏ điều kiện |
| ACR đã cấu hình, người dùng đáp ứng được | Kết quả phản ánh mức đúng |
| ACR không thể đáp ứng | Nghiệp vụ không được cho phép bằng mức thấp hơn ngoài chính sách |
| Người dùng đổi tài khoản giữa step-up | Không gắn bằng chứng của người khác vào giao dịch cũ |
| Login hint sai hoặc bị đổi | Danh tính cuối cùng dựa vào kết quả đã xác minh |
| IdP hint trỏ nguồn không được cho phép | Không mở đường trust ngoài hợp đồng |
| Access token thiếu bằng chứng API yêu cầu | API từ chối hoặc yêu cầu step-up theo hợp đồng |
| Refresh sau một khoảng thời gian | Không tự kéo dài độ mới xác thực |
| Hai tab hoặc hai thao tác nhạy cảm | Bằng chứng và callback được liên kết đúng giao dịch |
| Token cũ sau đổi policy | Hiểu thời gian và phạm vi còn được chấp nhận |

Dùng môi trường và tài khoản thử nghiệm. Đánh giá cả Keycloak, IdP liên kết nếu có, client và API thực thi. Một màn hình OTP đã xuất hiện chưa đủ chứng minh mọi bước liên kết và xác minh đều đúng.

## 20. Quan sát và quản trị cấu hình

Với một yêu cầu nhạy cảm, bằng chứng vận hành nên cho biết:

```text
Client và chính sách nghiệp vụ
Mức cùng giới hạn độ mới được yêu cầu
Kết quả đã xác minh có đáp ứng không
Giai đoạn lỗi nếu bị từ chối
Mã tương quan của giao dịch
```

Không ghi token, nonce, code, credential hoặc login hint có dữ liệu cá nhân vào log nguyên vẹn khi không cần. Hạn chế lưu toàn bộ authorization URL vì nó có thể chứa thông tin nhạy cảm.

Mỗi giá trị ACR và chính sách độ mới cần có chủ sở hữu. Sửa flow, mapper, cấu hình broker hoặc ánh xạ mức phải được review với những client đang phụ thuộc.

Không giữ một claim ACR cũ chỉ vì ứng dụng chưa cập nhật nếu nó không còn phản ánh thực tế xác thực. Cần kế hoạch chuyển đổi hợp đồng rõ ràng.

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| `prompt=login` luôn nghĩa là nhập password và MFA | Kiểm tra chính sách và kết quả thực tế |
| Token có iat mới là xác thực đủ mới | Dùng auth_time hoặc bằng chứng đúng hợp đồng |
| Gửi `acr_values` là đã đạt mức | Kiểm tra cấu hình máy chủ và claim đã xác minh |
| Tên ACR có chữ mfa tự có nghĩa chuẩn chung | Định nghĩa mức và điều kiện thực thi rõ ràng |
| Đếm AMR là biết mức bảo đảm | Dùng hợp đồng về phương thức và ngữ cảnh |
| `login_hint` cố định người dùng cuối cùng | So sánh danh tính đã xác minh khi cần cùng chủ thể |
| `kc_idp_hint` chứng minh nguồn đủ tin cậy | Kiểm tra tuyến, policy và bằng chứng kết quả |
| Prompt none thất bại thì bỏ MFA | Chuyển sang tương tác phù hợp, giữ chính sách |
| Step-up một lần có hiệu lực mãi | Gắn với độ mới, chủ thể và phạm vi thao tác |
| ID token có acr nên dùng gọi API | Thiết kế access token hoặc kênh trust đúng cho API |

## 22. Câu hỏi tự đánh giá

1. Prompt login, max age và ACR giải quyết ba nhu cầu khác nhau thế nào?
2. Vì sao iat không thay thế auth time khi kiểm tra độ mới?
3. Một giá trị ACR cần được liên kết với những cấu hình và chính sách nào?
4. AMR có cho phép tự suy ra mức xác thực chỉ bằng số phần tử không?
5. Khi prompt none không thể đáp ứng, ứng dụng nên xử lý ra sao?
6. Login hint có ngăn người dùng đổi sang tài khoản khác không?
7. Khi step-up trả về subject khác phiên nghiệp vụ ban đầu, cần áp dụng chính sách gì?
8. Tại sao một lần MFA chưa chắc là bằng chứng chấp thuận nội dung một giao dịch?
9. API cần nhận bằng chứng mức xác thực qua loại token hoặc ranh giới trust nào?
10. Làm mới token có tự gia hạn độ mới của lần xác thực không?

Các tham số xác thực giúp ứng dụng diễn đạt yêu cầu và hỗ trợ trải nghiệm, nhưng bằng chứng nằm ở kết quả đã được xác minh cùng chính sách thật sự tại nguồn. Hãy tách độ mới, mức xác thực, danh tính và quyền nghiệp vụ; gắn mỗi yêu cầu với đúng giao dịch, rồi chỉ cho tiếp tục khi mọi điều kiện cần thiết đều đạt.