# MFA có điều kiện và bước xác thực tăng cường

Không phải mọi hành động trong một hệ thống đều cần cùng mức xác thực. Người dùng có thể xem danh sách khóa học bằng phiên thông thường, nhưng khi xuất dữ liệu cá nhân, đổi phương thức khôi phục hoặc thực hiện thao tác quản trị, hệ thống cần bằng chứng mạnh hơn hoặc mới hơn.

**MFA có điều kiện** quyết định khi nào yêu cầu thêm yếu tố. **Step-up authentication**, hay xác thực tăng cường, đưa một phiên hoặc một yêu cầu đang có tới mức xác thực phù hợp hơn với tài nguyên và hành động sắp thực hiện.

Hai cơ chế có thể phối hợp, nhưng không đồng nhất. Một nhóm OTP có điều kiện trong flow không tự tạo ra hợp đồng để API biết người dùng đã đạt mức nào. Ngược lại, thêm tham số yêu cầu mức xác thực không bảo vệ được API nếu API vẫn chấp nhận token chưa đủ điều kiện.

Bài học trình bày cách thiết kế cả chính sách lẫn đường thực thi trong Keycloak, áp dụng cho ứng dụng ở nhiều ngôn ngữ và giao thức tích hợp phù hợp.

## 1. Tách điều kiện kích hoạt, bằng chứng và quyết định truy cập

Một thiết kế hoàn chỉnh cần trả lời ba câu hỏi:

| Câu hỏi | Ví dụ |
|---|---|
| Khi nào cần tăng cường? | Người dùng thực hiện xuất bảng điểm toàn trường |
| Bằng chứng nào đáp ứng? | Mật khẩu và OTP đã được cấp, hoặc phương thức khác theo profile đã thống nhất |
| Ai từ chối nếu chưa đạt? | Backend/API của chức năng xuất dữ liệu |

Nếu chỉ có điều kiện ở giao diện, người gửi request trực tiếp có thể đi vòng. Nếu chỉ có API từ chối mà client không biết khởi tạo xác thực tăng cường, người dùng hợp lệ không có đường tiếp tục rõ ràng.

Ví dụ chính sách dùng trong bài:

```text
Xem khóa học: chấp nhận ngữ cảnh xác thực cơ bản.
Xuất dữ liệu nhạy cảm: yêu cầu ngữ cảnh xác thực nâng cao còn mới.
Thay yếu tố MFA: yêu cầu chính sách xác thực lại riêng cho thao tác credential.
Không đủ bằng chứng: chưa cho thực hiện thao tác, có thể khởi tạo step-up.
```

Đây là chính sách minh họa. Tên mức, phương thức chấp nhận và thời hạn phải do tổ chức định nghĩa theo rủi ro và khả năng triển khai.

## 2. MFA có điều kiện là cổng áp dụng một nhóm bước

Trong một authentication flow, subflow Conditional có thể dùng điều kiện để xác định nhóm bước có được áp dụng hay không. Các tín hiệu có thể liên quan đến role, thuộc tính người dùng, credential đã cấu hình hoặc ngữ cảnh được cơ chế tương ứng hỗ trợ.

Ví dụ khái niệm:

```text
Interactive Login
├── Xác thực yếu tố đầu tiên             REQUIRED
└── Extra Factor for Operators          CONDITIONAL
    ├── Điều kiện role operator         REQUIRED
    └── Xác thực yếu tố thứ hai          REQUIRED
```

Cây này nói rằng nhóm yếu tố thứ hai được áp dụng khi điều kiện thỏa. Nó không tự nói người thiếu role bị cấm đăng nhập. Một điều kiện sai có thể làm cả nhóm bị bỏ qua.

Tương tự, Condition - User Configured có thể tạo hành vi “hỏi yếu tố nếu người dùng đã cấu hình”. Điều đó khác với chính sách “ai chưa có yếu tố phải bị từ chối hoặc hoàn tất onboarding”.

Tài liệu Keycloak mô tả các conditional flow và minh họa rằng một nhóm 2FA có điều kiện có thể không chạy khi chưa có credential phù hợp. [Conditional flows trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### Điều kiện không phải bằng chứng xác thực

Role operator quyết định có cần hỏi thêm hay không; nó không chứng minh người dùng sở hữu yếu tố thứ hai. Một attribute `mfa_required=true` cũng là dữ liệu điều khiển chính sách, không phải kết quả đã hoàn tất MFA.

Do đó, cần tách dữ liệu đầu vào của quyết định khỏi kết quả xác thực được nhà cung cấp danh tính phát hành sau khi các nghĩa vụ đã hoàn tất.

## 3. Chỉ dùng tín hiệu có nguồn tin cậy phù hợp

Một điều kiện có giá trị bảo mật khi người dùng không thể tùy ý sửa nó để tránh thử thách.

| Tín hiệu | Điều cần kiểm soát |
|---|---|
| Role hoặc group | Ai được gán, kế thừa và ánh xạ từ nguồn ngoài? |
| Thuộc tính người dùng | Có cho người dùng tự sửa giá trị làm bỏ MFA không? |
| Client và scope | Client nào được yêu cầu, scope nào được cấp và ai kiểm tra? |
| Địa chỉ mạng | Có đi qua proxy tin cậy và header được xử lý đúng không? |
| Thông tin thiết bị | Có bằng chứng được xác minh hay chỉ là chuỗi do trình duyệt tự báo? |
| Ngữ cảnh rủi ro | Ai tính, bảo vệ tính toàn vẹn và quyết định khi không tính được? |

Không coi User-Agent hoặc một cờ JavaScript như bằng chứng thiết bị đáng tin. Cũng không tin một header “bỏ OTP” nếu người dùng có thể gửi trực tiếp header đó đến hệ thống.

Nếu dùng thuộc tính hồ sơ để kích hoạt hoặc bỏ qua MFA, kiểm tra quyền chỉnh sửa thuộc tính ở User Profile và các đường cập nhật tài khoản. Một chính sách đúng trên sơ đồ vẫn có thể yếu nếu người dùng tự đặt `skip_mfa=true` qua một API khác.

Keycloak có những điều kiện và điểm tích hợp cụ thể, nhưng không nên suy rằng mọi realm tự có một bộ đánh giá rủi ro hoàn chỉnh. Các điều kiện dựa trên thiết bị, hành vi hoặc thông tin ngoài cần có nguồn dữ liệu và cơ chế hỗ trợ được triển khai rõ ràng.

## 4. Step-up giải quyết yêu cầu mới của một phiên đang có

Người dùng đã đăng nhập chưa có nghĩa mọi hành động tiếp theo đều đáp ứng điều kiện. Step-up thường bắt đầu khi một tài nguyên hoặc hành động cần mức xác thực khác với mức hiện tại.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Ứng dụng
    participant A as API nhạy cảm
    participant K as Keycloak
    U->>C: Yêu cầu xuất dữ liệu
    C->>A: Gửi request với token hiện có
    A->>A: Kiểm tra quyền và ngữ cảnh xác thực
    A-->>C: Chưa đủ điều kiện, cần step-up
    C-->>U: Điều hướng tới yêu cầu xác thực tăng cường
    U->>K: Yêu cầu mức/ngữ cảnh cần thiết
    K-->>U: Thử thách bổ sung nếu còn thiếu
    U->>K: Hoàn tất bằng chứng
    K-->>C: Kết quả giao thức và token mới nếu hợp lệ
    C->>A: Gửi lại request với kết quả phù hợp
    A->>A: Kiểm tra lại quyền, mức và độ mới
    A-->>C: Thực hiện thao tác nếu mọi điều kiện đạt
```

Quy trình có hai điểm quyết định ở API: trước và sau step-up. API không nên tin một thông báo từ client như “MFA đã xong” mà không kiểm tra bằng chứng đáng tin cậy.

Một phiên có thể chỉ cần bổ sung OTP nếu yếu tố đầu tiên vẫn được chấp nhận theo chính sách. Trong trường hợp khác, cần xác thực lại cả một phần hoặc toàn bộ quy trình vì trạng thái trước đó đã quá cũ.

## 5. Phân biệt ACR, LoA, AMR và thời gian xác thực

| Khái niệm | Ý nghĩa |
|---|---|
| ACR | Tham chiếu tới một lớp/ngữ cảnh xác thực theo hợp đồng của hệ thống |
| LoA trong Keycloak | Giá trị mức dạng số dùng trong cơ chế điều kiện và ánh xạ của Keycloak |
| AMR | Tham chiếu các phương thức xác thực đã thực hiện theo cấu hình phát hành |
| `auth_time` | Thời điểm xác thực được biểu diễn theo profile và kết quả giao thức |
| `iat` | Thời điểm phát hành token, không đồng nghĩa vừa có tương tác xác thực |

Trong Keycloak, ACR có thể được ánh xạ sang LoA để điều khiển flow. Quản trị viên phải giữ ý nghĩa của ánh xạ nhất quán giữa các client và đường xác thực. [ACR và step-up của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html).

Ví dụ hợp đồng nội bộ:

| ACR minh họa | LoA nội bộ | Ý nghĩa do tổ chức định nghĩa |
|---|---:|---|
| `urn:academy:basic` | 1 | Xác thực cơ bản theo flow đã thống nhất |
| `urn:academy:elevated` | 2 | Bổ sung bằng chứng bắt buộc cho ngữ cảnh nâng cao |

Các chuỗi và số trong bảng là ví dụ. LoA 2 nội bộ không tự đồng nghĩa NIST AAL2 hoặc một mức pháp lý/chứng nhận khác. Cũng không có quy tắc chung rằng chuỗi ACR nhìn “cao hơn” luôn có bảo đảm mạnh hơn ở mọi tổ chức.

AMR giúp mô tả phương thức khi đã được cấu hình phù hợp, nhưng một ứng dụng không nên tự suy mức bảo đảm chỉ bằng việc đếm số phần tử AMR. Hai phương thức có thể cùng một loại yếu tố hoặc không đáp ứng yêu cầu của hành động.

### Phát hành token mới không làm xác thực mới hơn

Một token mới do refresh có thể có `iat` mới mà người dùng chưa nhập thêm bất kỳ yếu tố nào. Không dùng `iat` như đồng hồ cho “OTP vừa được xác minh”.

Nếu API yêu cầu một yếu tố cụ thể còn mới, cần một hợp đồng về thông tin thời gian hoặc cơ chế xác minh trạng thái đủ đáp ứng yêu cầu đó. `auth_time` cũng không nên bị diễn giải tùy ý thành thời điểm của từng yếu tố nếu triển khai chưa có cam kết và kiểm thử tương ứng.

## 6. Tổ chức flow theo mức xác thực

Một mô hình ý định đơn giản:

```text
Ngữ cảnh mức 1
  → hoàn tất những phương thức tối thiểu cho xác thực cơ bản

Ngữ cảnh mức 2
  → đáp ứng mức 1
  → hoàn tất bằng chứng bổ sung theo chính sách
```

Keycloak hỗ trợ Conditional - Level Of Authentication trong cấu hình step-up. Cơ chế xem mức được yêu cầu, mức đã đạt và thời hạn liên quan để quyết định bước còn cần thực hiện.

Với mô hình mức lũy tiến, cần sắp xếp và cấu hình để mức cao giữ các nghĩa vụ của mức thấp. Tài liệu Keycloak lưu ý cơ chế LoA condition phù hợp với kiểu mỗi mức bao gồm yêu cầu trước đó; khi các ngữ cảnh dùng những phương thức khác nhau, có thể cần cách chọn flow theo ACR thay vì ép chúng vào một thang số đơn giản. [Thiết kế mức step-up Keycloak](https://www.keycloak.org/docs/26.7.0/server_admin/).

### Không chỉ đặt Cookie và OTP tùy ý

Một Cookie execution có thể cho phép dùng lại SSO. Nếu chỉ thêm một OTP Form trong nhánh không được đi qua, yêu cầu cao hơn chưa chắc được thực thi.

Cần dùng cấu trúc step-up được hỗ trợ, ánh xạ mức và cơ chế chọn flow phù hợp. Đồng thời xác nhận request thật sự yêu cầu mức cần thiết và token trả về phản ánh kết quả đúng.

Không trộn Required và Alternative ngang cấp rồi đọc nó thành “thử SSO, sau đó thêm OTP nếu cần”. Requirement và cấu trúc subflow phải thể hiện đúng quan hệ.

### Credential thiếu cần chính sách rõ ràng

Người chưa có yếu tố thứ hai có thể được đưa sang đăng ký trong một số cấu hình. Nếu ngữ cảnh nâng cao yêu cầu credential đã được cấp từ trước, không coi tự đăng ký ngay trong lượt đó là bằng chứng tương đương.

Cần định nghĩa riêng đường onboarding, đường xác thực bằng credential đã có và đường khôi phục khi mất yếu tố.

## 7. Yêu cầu ACR bằng OIDC và kiểm tra kết quả

Có hai ý nghĩa thường bị nhầm:

- `acr_values` thông thường thể hiện các ACR mà client yêu cầu theo thứ tự ưu tiên.
- Một yêu cầu `acr` là Essential Claim trong `claims`, với giá trị cụ thể và được nhà cung cấp hỗ trợ, thể hiện điều kiện bắt buộc theo cơ chế đó.

OIDC quy định nếu yêu cầu ACR essential cụ thể không thể được đáp ứng thì không được coi đó là một xác thực thành công theo yêu cầu này. Chỉ gửi một giá trị ưu tiên rồi bỏ qua ACR trả về không tạo ra bảo đảm tương đương. [Yêu cầu ACR trong OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html).

Ví dụ phần `claims` minh họa:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:academy:elevated"]
    }
  }
}
```

Đây chỉ là một phần của request. Thư viện OIDC vẫn cần tạo và kiểm tra giao dịch hợp lệ, gồm redirect URI, state, nonce khi sử dụng và PKCE theo loại client/profile.

### ID token không phải access token gọi API

Ví dụ JSON yêu cầu claim trong ID token. API được bảo vệ thường nhận access token, nên phải xác định thông tin ngữ cảnh nào được phát hành hoặc tham chiếu trong access token và được API tin cậy.

Trong Keycloak, kiểm tra protocol mapper/client scope liên quan đến ACR và cấu hình phát hành claims. Không giả định thông tin trong ID token tự xuất hiện giống hệt trong access token của mọi client.

Sau khi nhận kết quả, client và API phải kiểm tra giá trị thực tế theo hợp đồng, không lấy giá trị mà client từng yêu cầu làm bằng chứng rằng hệ thống đã cấp đúng.

## 8. Độ mạnh và độ mới là hai chiều độc lập

Một người dùng có thể đã hoàn tất MFA từ nhiều giờ trước. Tùy thao tác, mức đó có thể đủ về loại bằng chứng nhưng quá cũ về thời gian.

Ngược lại, người vừa nhập lại mật khẩu có bằng chứng mới nhưng vẫn chưa đủ loại yếu tố cho chính sách yêu cầu MFA.

| Tình trạng | Điều có thể còn thiếu |
|---|---|
| Mức cơ bản, mới | Bằng chứng bổ sung |
| Mức nâng cao, còn mới | Có thể đáp ứng nếu quyền và điều kiện khác hợp lệ |
| Mức nâng cao, quá cũ | Xác thực lại theo chính sách độ mới |
| Token vừa refresh nhưng không có tương tác mới | Không được suy là bằng chứng người dùng mới |

Keycloak có Max Age trong điều kiện mức xác thực để giới hạn thời gian mức đó còn được dùng lại trong các yêu cầu tương ứng. Cần phân biệt cấu hình này với `max_age` của request OIDC, hạn token, hạn SSO và hạn giao dịch ứng dụng.

`prompt=login` yêu cầu tương tác xác thực lại theo cơ chế OIDC; bản thân nó không nói chính xác loại yếu tố nào phải được dùng. Nếu cần MFA hoặc một phương thức cụ thể, chính sách flow và ngữ cảnh vẫn phải diễn đạt điều đó.

### Hết hạn mức ở Keycloak không tự sửa token cũ

Một access token đã được phát hành vẫn là dữ liệu có nội dung cũ. Nếu API xác minh token cục bộ, cần biết làm thế nào giới hạn thời gian của ngữ cảnh được áp dụng ở API: claim thời gian theo hợp đồng, kiểm tra trạng thái phù hợp, hạn token hoặc một cơ chế được thiết kế khác.

Không mặc định mức trong phiên Keycloak hết hiệu lực là mọi bản sao token cũ lập tức tự thay đổi ACR. Đây là phần cần kiểm thử đầu cuối, đặc biệt với thao tác yêu cầu độ mới ngắn.

## 9. API có thể phát tín hiệu cần step-up

RFC 9470 mô tả cách resource server báo token chưa đáp ứng điều kiện xác thực bằng lỗi `insufficient_user_authentication`, kèm `acr_values` hoặc `max_age` trong challenge phù hợp. Client dùng thông tin đó để khởi tạo yêu cầu mới và sau đó API kiểm tra lại. [OAuth Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html).

Ví dụ tự tạo theo cơ chế này:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:academy:elevated", max_age="300"
Cache-Control: no-store
```

Không mặc định mọi adapter hoặc API tích hợp Keycloak tự động thực hiện đầy đủ RFC này. Cần xác nhận resource server, client và nhà cung cấp danh tính hỗ trợ hợp đồng đã chọn.

Ở tầng quyết định truy cập, có thể mô tả trách nhiệm như sau:

```text
kiểm tra token hợp lệ và dành cho API này
kiểm tra quyền thực hiện hành động trên đối tượng
kiểm tra ngữ cảnh xác thực được chấp nhận
kiểm tra độ mới theo hợp đồng đã thống nhất
nếu thiếu điều kiện xác thực:
    chưa thực hiện thao tác
    trả yêu cầu step-up theo giao thức tích hợp
nếu mọi điều kiện đều đạt:
    thực hiện thao tác theo chính sách nghiệp vụ
```

Step-up không cấp role hoặc quyền sở hữu đối tượng còn thiếu. Người dùng đạt MFA nhưng không có quyền xuất dữ liệu vẫn phải bị từ chối.

## 10. Bảo vệ hành động sau khi người dùng quay về

Hoàn tất một ngữ cảnh xác thực mạnh hơn không tự chứng minh người dùng đã phê duyệt chính xác mọi giao dịch mà client có thể gửi sau đó.

Ví dụ, người dùng bấm xuất báo cáo của lớp A, hoàn tất step-up, rồi client gửi yêu cầu xuất toàn trường. API vẫn phải kiểm tra quyền, tham số và chính sách của thao tác thực sự.

Ứng dụng cần quản lý hành động chờ theo cách phù hợp:

- Giữ thông tin đích quay về và thao tác chờ trong ngữ cảnh được kiểm soát.
- Không tin một URL tùy ý hoặc dữ liệu nhạy cảm không được bảo vệ trong state.
- Kiểm tra lại tham số và quyền tại thời điểm thực hiện.
- Tránh tự gửi lặp thao tác có tác dụng khi callback bị tải lại.
- Phân biệt callback của các giao dịch step-up đồng thời ở nhiều tab.

Nếu cần xác nhận nội dung giao dịch cụ thể, phải thiết kế cơ chế phù hợp cho mục đích đó. Không quảng bá một lần MFA chung là chữ ký ràng buộc với số tiền, tập dữ liệu hoặc đối tượng mà giao thức chưa hề gắn vào bằng chứng.

Token mức thấp đã phát hành cũng không tự biến thành token mức cao. Client phải sử dụng kết quả mới hợp lệ đúng ngữ cảnh; các đường còn giữ token cũ vẫn phải chịu kiểm tra ở API.

## 11. IdP bên ngoài và đường khôi phục

Nếu Keycloak liên kết một IdP, việc IdP trả đăng nhập thành công không tự chứng minh ngữ cảnh đó tương đương mức MFA nội bộ.

Cần xác định:

- Có tin những giá trị ngữ cảnh do IdP phát hành không?
- Nguồn đó có được xác minh theo giao thức và cấu hình tin cậy không?
- Ý nghĩa của ngữ cảnh upstream có khớp chính sách nội bộ không?
- Keycloak cần yêu cầu bổ sung sau broker ở flow nào?
- Giá trị được phát hành xuống client có phản ánh bằng chứng thực sự không?

Không gán mọi đăng nhập từ IdP thành mức cao nhất chỉ vì dùng SSO liên kết.

Đường khôi phục cũng cần giữ ý nghĩa các mức. Nếu fallback chỉ có bằng chứng yếu hơn nhưng token vẫn được gắn ACR của mức nâng cao như bình thường, API không còn cách phân biệt.

Đăng ký yếu tố mới, đặt lại OTP hoặc dùng quy trình hỗ trợ phải được bảo vệ theo chính sách credential. Không hạ requirement hoặc bỏ điều kiện trên toàn realm để giúp một trường hợp mất thiết bị vượt qua step-up.

## 12. Ma trận kiểm thử tránh hạ mức ngoài ý định

| Kịch bản | Điều cần chứng minh |
|---|---|
| Người dùng mức cơ bản truy cập chức năng cơ bản | Hoạt động theo chính sách, không tăng cường thừa |
| Token mức cơ bản gọi thẳng API nhạy cảm | API từ chối dù không đi qua giao diện |
| Step-up từ mức cơ bản | Bổ sung đúng nghĩa vụ và phát kết quả đúng |
| Mức nâng cao còn mới | Được dùng lại chỉ trong phạm vi cho phép |
| Mức nâng cao quá cũ | Có yêu cầu xác thực lại phù hợp |
| Token vừa refresh | Không dùng iat mới để giả bằng chứng mới |
| Yêu cầu ACR không hỗ trợ | Không coi kết quả mức thấp là đã đáp ứng điều kiện bắt buộc |
| Chỉ gửi acr_values ưu tiên | Client/API vẫn kiểm tra kết quả thực tế |
| Người dùng chưa có yếu tố | Không skip nhóm hoặc tự enrollment trái chính sách |
| Điều kiện dựa vào attribute | Người dùng không tự sửa dữ liệu để bỏ MFA |
| Client khác có mapping khác | Cùng mức không mang ý nghĩa yếu hơn ngoài hợp đồng |
| IdP ngoài chỉ có xác thực cơ bản | Không tự được gắn mức nâng cao |
| Hủy hoặc lỗi step-up | Không thực hiện thao tác nhạy cảm |
| Callback cũ hoặc nhiều tab | Không ghi đè nhầm kết quả, danh tính hoặc hành động chờ |
| Fallback và recovery | Mức được phát hành phản ánh đúng bằng chứng |
| Người đủ MFA nhưng thiếu quyền | Vẫn bị từ chối về phân quyền |

Khi đo độ mới, dùng thời gian có kiểm soát hoặc ghi nhận các mốc đủ chính xác. Cần phân biệt thời điểm đạt yếu tố, thời điểm phát token và thời điểm API đưa ra quyết định.

Bằng chứng kiểm thử nên gồm request yêu cầu ngữ cảnh đã làm sạch, flow thực tế, trạng thái credential/SSO ban đầu, claims được phát hành và quyết định của API. Không ghi OTP, token hoặc secret thô vào log.

## 13. Chẩn đoán theo điểm thiếu trong hợp đồng

| Triệu chứng | Câu hỏi cần kiểm tra |
|---|---|
| Không hỏi thêm yếu tố | Request có yêu cầu đúng ACR và flow có xử lý mức đó không? |
| Hỏi MFA xong API vẫn từ chối | Access token có ngữ cảnh mà API kỳ vọng và đúng audience không? |
| Chỉ UI chặn, gọi API trực tiếp vẫn được | API đã thực thi yêu cầu mức/độ mới chưa? |
| Người chưa có OTP vẫn thành công | Condition hoặc enrollment đang tạo đường khác với chính sách không? |
| Refresh làm cửa sổ mới lại ngoài ý muốn | Có nhầm iat với thời điểm xác thực không? |
| Một client ít yêu cầu hơn nhưng đạt cùng mức | Mapping và ý nghĩa LoA giữa client có nhất quán không? |
| Retry step-up lặp vô hạn | Client có kiểm tra mức thực tế và dừng khi không đáp ứng được không? |
| Recovery xong có mọi quyền nâng cao | Đường khôi phục có phát hành ngữ cảnh mạnh hơn bằng chứng không? |

MFA có điều kiện giúp áp dụng thử thách đúng đối tượng và ngữ cảnh. Step-up giúp một yêu cầu đang có đạt loại bằng chứng và độ mới cần thiết. Để chúng bảo vệ được thao tác nhạy cảm, Keycloak, client và API phải cùng thực hiện một hợp đồng rõ ràng về điều kiện kích hoạt, nghĩa vụ xác thực, thông tin kết quả và quyết định truy cập.