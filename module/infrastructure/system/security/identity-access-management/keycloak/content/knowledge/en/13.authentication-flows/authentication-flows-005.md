# Điều kiện xác thực dựa trên người dùng hoặc ngữ cảnh

Một hệ thống có thể cần yêu cầu xác thực khác nhau cho người quản trị, nhân viên thông thường, ứng dụng nhạy cảm hoặc một lần truy cập có dấu hiệu bất thường. Keycloak hỗ trợ các điều kiện trong authentication flow để lựa chọn bước tiếp theo. Tuy nhiên, chất lượng của chính sách phụ thuộc cả dữ liệu đầu vào, vị trí điều kiện và hành vi khi không đủ thông tin.

Câu hỏi cần giải quyết không chỉ là “điều kiện có trả về đúng không”, mà còn là “ai có quyền làm dữ liệu đó trở thành đúng” và “đường đăng nhập nào có thể không đi qua điều kiện”. Bài này hướng dẫn thiết kế và kiểm chứng các quyết định đó ở cấp nền tảng quản lý danh tính, áp dụng cho ứng dụng ở mọi ngôn ngữ và framework.

## 1. Mô tả một điều kiện bằng đủ năm thành phần

Một chính sách dễ kiểm tra cần nêu rõ:

```text
Đối tượng → Dữ liệu đầu vào → Nguồn có thẩm quyền
          → Thời điểm đánh giá → Hành động khi khớp hoặc không khớp
```

Ví dụ:

```text
Đối tượng:
  Người dùng truy cập cổng quản trị của nền tảng học tập

Dữ liệu:
  Role security-sensitive và mức xác thực còn hiệu lực

Nguồn:
  Role do quản trị viên được ủy quyền quản lý;
  mức xác thực do Keycloak xác lập theo flow đã kiểm chứng

Thời điểm:
  Sau khi đã nhận diện người dùng, trước khi hoàn tất
  yêu cầu xác thực cần bảo vệ

Hành động:
  Yêu cầu phương thức bổ sung nếu chưa đủ bảo đảm;
  không cho hoàn tất nếu yêu cầu bắt buộc chưa được đáp ứng
```

So sánh với câu “người có role thì hiện OTP”: câu ngắn này chưa nói role ở realm nào, được gán bởi ai, người chưa đăng ký OTP xử lý ra sao và phiên SSO cũ có được dùng để bỏ qua bước đó không.

## 2. Tách dữ liệu người dùng khỏi ngữ cảnh yêu cầu

| Nhóm đầu vào | Ví dụ | Điều cần xác minh |
|---|---|---|
| Hồ sơ danh tính | Role, thuộc tính chính sách, dữ liệu nhóm | Ai có quyền ghi, cập nhật từ nguồn nào? |
| Trạng thái credential | Đã đăng ký OTP, có khóa bảo mật | Có đang xét khả năng dùng hay bằng chứng đã sử dụng? |
| Kết quả xác thực | Credential đã dùng, subflow trước thành công | Kết quả thuộc lần xác thực và phạm vi nào? |
| Ngữ cảnh client | Client, client scope, mức xác thực được yêu cầu | Phần nào cố định trong cấu hình, phần nào do caller chọn? |
| Ngữ cảnh kết nối | Địa chỉ mạng, header do proxy cung cấp | Có bảo vệ đường truyền và nguồn tạo dữ liệu không? |
| Phiên hiện có | SSO, mức bảo đảm và độ mới của lần xác thực | Có còn đáp ứng chính sách của lần truy cập này không? |

Không có một thang điểm tin cậy chung chỉ dựa vào tên trường. Một thuộc tính nằm trong database Keycloak vẫn có thể do người dùng tự sửa. Một header mang tên “trusted” vẫn có thể do client gửi nếu proxy không kiểm soát nó.

Trong hệ thống nhiều tenant, định danh đầu vào cần có phạm vi. Role cùng tên ở hai realm không tự đại diện cho cùng một chính sách; email giống nhau cũng không phải cơ sở để trộn trạng thái xác thực của hai danh tính.

## 3. Những điều kiện Keycloak cung cấp

Các điều kiện được tài liệu quản trị mô tả gồm:

| Điều kiện | Loại thông tin xét |
|---|---|
| `Condition - User Role` | Role của người dùng |
| `Condition - User Attribute` | Thuộc tính người dùng; có tùy chọn xét thuộc tính nhóm |
| `Condition - User Configured` | Việc cấu hình các authenticator liên quan cho người dùng |
| `Condition - client scope` | Client scope hiệu lực của yêu cầu |
| `Condition - sub-flow executed` | Kết quả của một subflow trước |
| `Condition - credential` | Loại credential đã hoặc chưa được dùng |
| `Conditional - Level Of Authentication` | Mức xác thực và khả năng dùng lại theo chính sách step-up |

Danh sách và tùy chọn phải đối chiếu bản Keycloak đang dùng. Xem [Conditions in conditional flows](https://www.keycloak.org/docs/latest/server_admin/).

Các condition không thay cho authenticator thực hiện xác thực. Trong một conditional subflow, các condition cùng tham gia quyết định có bật phần thực thi hay không. Vì vậy, việc kiểm tra “có role” không tự chứng minh người dùng đã đáp ứng mật khẩu, OTP hay passkey.

## 4. “Không khớp” có thể là bỏ qua bước, không phải từ chối

Một conditional subflow hoạt động như REQUIRED khi tất cả condition đúng; nếu có condition sai thì cả subflow bị bỏ qua như DISABLED. Đây là ngữ nghĩa cần nhớ khi xây dựng chính sách. Xem [quy tắc xử lý điều kiện của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ:

```text
MFA cho tài khoản nhạy cảm                      CONDITIONAL
├─ Condition - User Role                       REQUIRED
│  role = security-sensitive
└─ Bước xác thực bổ sung                        REQUIRED
```

Nếu tài khoản không có role, cấu trúc này bỏ bước xác thực bổ sung. Nó không tự từ chối tài khoản đó đăng nhập.

Vì vậy, hai ý định sau phải được thiết kế khác nhau:

- Người có role A cần MFA; người khác dùng chính sách cơ bản.
- Chỉ người có role A mới được tiếp tục đăng nhập trong phạm vi này.

Nếu cần từ chối, phải có hành vi từ chối rõ ràng và kiểm thử nó. Không dựa vào một condition điều khiển MFA để thay kiểm tra quyền tại ứng dụng hoặc API.

## 5. Điều kiện theo role: bảo đảm nguồn gán role

Role phù hợp để thể hiện một phân loại chính sách khi quyền quản lý role được kiểm soát. Ví dụ, đội vận hành tạo role `security-sensitive` cho người có thể xuất dữ liệu diện rộng hoặc cấu hình tenant.

Trước khi dùng role để bật yêu cầu xác thực, hãy xác định:

1. Role là realm role hay client role; đang tham chiếu đúng phạm vi chưa?
2. Role được gán trực tiếp, qua nhóm hoặc từ một nguồn danh tính khác?
3. Ai có quyền thêm, gỡ hoặc thay đổi đường gán role?
4. Khi điều chỉnh role, phiên cũ và yêu cầu đang diễn ra được xử lý thế nào?
5. Điều kiện được chạy sau bước đã xác định đúng user chưa?

Một tài khoản thiếu role do lỗi đồng bộ có thể bỏ qua MFA dù flow hoạt động đúng theo dữ liệu đang có. Vì vậy, cần kiểm thử cả tính đúng của dữ liệu phân loại, không chỉ của cây flow.

### Đừng dùng việc chưa đăng ký làm miễn trừ

Nếu chính sách yêu cầu MFA cho mọi tài khoản có role `security-sensitive`, thêm điều kiện “đã cấu hình OTP” vào cùng conditional subflow có thể gây sai ý định:

```text
role nhạy cảm = đúng
đã đăng ký OTP = sai
→ không phải mọi condition đều đúng
→ subflow bị bỏ qua
```

Đường chưa có credential cần đưa người dùng đến quy trình đăng ký hoặc một kết quả từ chối theo chính sách. Nó không nên trở thành đường đăng nhập chỉ với yếu tố cơ bản khi MFA là bắt buộc.

## 6. Điều kiện theo thuộc tính: ai ghi được dữ liệu quyết định?

Giả sử một tổ chức dùng thuộc tính `auth_policy`:

```text
standard
strong
restricted
```

Đây là ví dụ thiết kế dữ liệu, không phải thuộc tính đặc biệt có sẵn mà Keycloak tự hiểu.

Nếu người dùng có thể sửa `auth_policy` qua trang hồ sơ, họ có thể tác động vào quyết định xác thực. Lưu trường đó trong Keycloak chưa đủ; cần kiểm tra quyền chỉnh sửa, registration, required action, đồng bộ thư mục và mapper từ IdP.

Một hợp đồng dữ liệu nên có dạng:

| Thuộc tính hợp đồng | Ví dụ chính sách |
|---|---|
| Chủ sở hữu dữ liệu | Bộ phận quản lý danh tính |
| Bên được ghi | Quản trị viên được ủy quyền hoặc nguồn đồng bộ đã xác thực |
| Giá trị hợp lệ | Danh sách giá trị rõ ràng |
| Thiếu hoặc không hợp lệ | Áp dụng kết quả dự phòng đã quy định |
| Kiểm toán | Lưu ai thay đổi, thời điểm và lý do |
| Phạm vi | Realm và đối tượng người dùng tương ứng |

Cần phân biệt “không phải strong” với “đã được xác nhận là standard”. Một giá trị bị thiếu có thể do sự cố đồng bộ, không phải một miễn trừ đã được phê duyệt.

Nếu bật xét thuộc tính nhóm, phải kiểm tra người dùng thuộc nhiều nhóm và các giá trị có thể xung đột. Không tự giả định luôn có một nhóm thắng theo thứ tự mong muốn; đối chiếu đúng hành vi của condition và cấu hình thực tế.

## 7. Điều kiện theo client scope: yêu cầu thêm bảo đảm hay tự chọn bỏ bảo đảm?

Keycloak phân biệt scope mặc định và scope tùy chọn. Với `Condition - client scope`, một optional scope phải được client yêu cầu thì điều kiện tương ứng mới khớp; default scope được áp dụng theo cấu hình. Xem [mô tả điều kiện client scope](https://www.keycloak.org/docs/latest/server_admin/).

Giả sử ứng dụng cho phép yêu cầu:

```text
scope=openid sensitive-operation
```

Điều kiện có thể dùng scope `sensitive-operation` để chọn đường xác thực mạnh hơn. Nhưng nếu cùng client còn có thể đăng nhập mà bỏ scope này, cần trả lời: kết quả xác thực yếu hơn có được phép gọi thao tác nhạy cảm không?

Một thiết kế sai là:

```text
Có scope → yêu cầu MFA
Không scope → không yêu cầu MFA
API nhạy cảm → chấp nhận mọi token của client
```

Trong thiết kế đó, caller có thể không xin scope mà vẫn lấy token được API chấp nhận. Điều kiện đã hoạt động đúng nhưng chính sách đầu cuối bị thiếu bước kiểm tra.

Một thiết kế đầy đủ cần nối hai trách nhiệm:

```text
Keycloak:
  thực hiện và ghi nhận mức xác thực đáp ứng chính sách

Ứng dụng hoặc API:
  chỉ cho thao tác nhạy cảm khi bằng chứng và quyền thích hợp
  thật sự có trong ngữ cảnh đã được xác minh
```

Scope request có thể là tín hiệu để yêu cầu bảo đảm cao hơn, không nên tự nó là chứng nhận rằng bảo đảm đã đạt. Với yêu cầu bắt buộc cho toàn bộ một client, cân nhắc cấu hình hoặc chính sách cố định cho client thay vì chỉ dựa vào một tham số tùy chọn mà caller có thể bỏ.

## 8. Ngữ cảnh kết nối: chỉ tin dữ liệu có đường đi được bảo vệ

Một chính sách có thể muốn tăng yêu cầu khi truy cập từ ngoài mạng doanh nghiệp. Tuy nhiên, IP, header, user-agent hoặc tên thiết bị không có cùng mức độ tin cậy.

```mermaid
flowchart LR
    C[Browser hoặc client] --> P[Reverse proxy kiểm soát đầu vào]
    P --> K[Keycloak]
    C -. đường đi trực tiếp cần được kiểm soát .-> K
    P --> H[Đặt hoặc ghi đè header ngữ cảnh]
    H --> K
```

Để dùng header do hạ tầng cung cấp, cần bảo đảm client không giữ quyền tự khai báo cùng header. Proxy phải kiểm soát dữ liệu đi vào, và đường truy cập trực tiếp tới Keycloak không được làm mất giả định tin cậy của chính sách. Tham khảo [cấu hình reverse proxy của Keycloak](https://www.keycloak.org/server/reverseproxy).

Một ví dụ rủi ro về mặt thiết kế là miễn OTP nếu request có:

```http
X-Company-Trusted: true
```

Nếu client tự gửi được giá trị đó và nó được chuyển nguyên đến Keycloak, điều kiện đang xét lời khai của client chứ không phải kết quả kiểm tra của hạ tầng.

### Phân biệt condition subflow với Conditional OTP authenticator

Một authenticator có thể tự cung cấp quy tắc yêu cầu hoặc bỏ OTP dựa trên dữ liệu hỗ trợ. Nó không phải cùng một đối tượng với conditional subflow chứa các condition execution. Khi cấu hình, kiểm tra đúng loại thành phần, thứ tự quy tắc và hành vi dự phòng.

Hướng dẫn nâng cấp Keycloak 26.8.1 mô tả việc quy tắc **Skip OTP for Header** kiểm tra reverse proxy mode và nguồn proxy tin cậy; quy tắc **Force OTP for Header** có hướng xử lý khác. Đây là ví dụ cụ thể cho thấy cần đọc hành vi của đúng phiên bản, không dựa vào cấu hình từ bản cũ. Xem [thay đổi Conditional OTP theo header](https://www.keycloak.org/docs/26.8.1/upgrading/).

Không suy ra mọi loại header đều đã được làm sạch chỉ vì bật `proxy-headers`. Phải xác định header nào do thành phần nào tạo, ghi đè ra sao và Keycloak thực sự nhận giá trị gì.

### IP chỉ là một tín hiệu

NAT, VPN hoặc thay đổi mạng có thể làm địa chỉ quan sát khác với vị trí hay thiết bị thực. “Từ mạng nội bộ” không tự chứng minh người dùng đã dùng yếu tố chống giả mạo tốt hơn. Nếu dùng tín hiệu mạng để giảm yêu cầu, cần có tiêu chí và kiểm chứng cụ thể; nếu không đủ tin cậy, dùng nó để yêu cầu thêm xác minh thường dễ bảo vệ hơn việc miễn bước bắt buộc.

Không mặc định Keycloak có sẵn mọi phép tính rủi ro, nhận diện thiết bị hay kiểm tra địa lý. Trước khi thiết kế một điều kiện, kiểm kê đúng tính năng được hỗ trợ và hệ thống cung cấp dữ liệu tương ứng.

## 9. Phân biệt “đã đăng ký”, “đã dùng” và “vẫn còn đủ mới”

Ba câu hỏi này có thể cho ba câu trả lời khác nhau:

| Câu hỏi | Ví dụ |
|---|---|
| Người dùng có credential không? | Đã đăng ký một khóa bảo mật |
| Lần xác thực này dùng credential nào? | Đăng nhập bằng mật khẩu thay vì khóa đó |
| Bằng chứng còn đáp ứng độ mới không? | Đã dùng MFA nhưng cách đây quá lâu cho thao tác hiện tại |

`Condition - User Configured` thuộc loại kiểm tra khả năng được cấu hình; `Condition - credential` thuộc loại kiểm tra credential đã dùng trong quá trình xác thực. `Condition - sub-flow executed` xét kết quả subflow trước. Không thay thế ba loại dữ kiện này bằng nhau.

Nếu dùng kết quả subflow trước, việc đổi tên hoặc tái cấu trúc flow có thể làm thay đổi liên kết mà chính sách đang dựa vào. Cần cập nhật và kiểm thử các điều kiện phụ thuộc cùng với thay đổi cây.

Trong hệ thống có broker, việc người dùng chọn “đăng nhập doanh nghiệp” chưa đủ để kết luận họ đã dùng MFA ở IdP. Cần hợp đồng về mức bảo đảm, kiểm tra thông điệp và ánh xạ kết quả phù hợp. Tên provider là thông tin định tuyến, không tự là bằng chứng phương thức xác thực.

## 10. SSO và step-up: điều kiện phải nằm trên đường thực thi phù hợp

Một người có phiên SSO hợp lệ có thể đi qua đường khác với người vừa mở browser mới. Nếu condition nằm trong một nhánh biểu mẫu bị Cookie thành công bỏ qua, condition đó có thể không được đánh giá trong lần truy cập này.

Mô hình suy nghĩ nên là:

```mermaid
flowchart TD
    A[Yêu cầu xác thực] --> B[Nhận diện người dùng từ SSO hoặc cách tương tác]
    B --> C[Đọc dữ liệu và ngữ cảnh được tin cậy]
    C --> D{Đủ dữ liệu và đủ bảo đảm?}
    D -->|Cần thêm bằng chứng| E[Thực hiện bước xác thực bổ sung]
    D -->|Không thể đáp ứng chính sách| F[Từ chối theo quy tắc đã định]
    D -->|Đã đáp ứng| G[Hoàn tất và ghi nhận kết quả]
    E --> G
    G --> H[Ứng dụng xác minh và kiểm tra quyền]
```

Sơ đồ này mô tả ý định, không phải cây flow để import nguyên văn. Cần chuyển nó sang cấu trúc được Keycloak hỗ trợ, gồm cách dùng lại phiên và điều kiện mức xác thực thích hợp.

OIDC định nghĩa `acr` cho lớp ngữ cảnh xác thực, `amr` cho các phương thức đã dùng và `auth_time` cho thời điểm xác thực. Không tự coi các giá trị là có mặt hoặc mang cùng nghĩa ở mọi triển khai; hai phía phải thống nhất hợp đồng và xác minh token. Xem [các claim ngữ cảnh trong OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Một nhãn LoA không tự tạo bảo đảm. Flow, cấu hình ánh xạ và việc ứng dụng kiểm tra kết quả phải cùng thể hiện ý nghĩa của mức đó. Token mới phát hành cũng không tự chứng minh người dùng vừa thực hiện lại một yếu tố; cần phân biệt thời điểm phát hành với thời điểm và ngữ cảnh xác thực.

## 11. Kết hợp nhiều điều kiện và xử lý dữ liệu không xác định

Trong một conditional subflow, nhiều condition cùng khớp mới bật phần thực thi. Do đó, yêu cầu:

```text
Có role nhạy cảm VÀ đang yêu cầu thao tác đặc biệt
```

khác với:

```text
Có role nhạy cảm HOẶC đang yêu cầu thao tác đặc biệt
```

Viết bảng quyết định trước khi cấu hình giúp phát hiện nhầm lẫn:

| Role nhạy cảm | Thao tác đặc biệt | Chính sách AND | Chính sách OR |
|---|---|---|---|
| Không | Không | Không bật bước bổ sung | Không bật bước bổ sung |
| Có | Không | Không bật | Bật |
| Không | Có | Không bật | Bật |
| Có | Có | Bật | Bật |

Nếu các yêu cầu là độc lập, hai subflow thực thi cùng một yếu tố có thể làm người dùng bị hỏi lặp. Nếu cố gộp chúng sai cách, một trường hợp cần bảo vệ lại bị bỏ qua. Hãy thiết kế đúng phép kết hợp bằng các thành phần hỗ trợ, rồi kiểm thử cả ngữ nghĩa bảo mật lẫn trải nghiệm.

### Dữ liệu không có khác dữ liệu cho kết quả an toàn

Một bộ đánh giá chính sách có thể cần phân biệt ba trạng thái khái niệm:

```text
khớp
không khớp
không xác định hoặc dữ liệu lỗi
```

Đây là mô hình thiết kế, không khẳng định mọi condition Keycloak có giao diện ba trạng thái. Nếu thành phần chỉ trả về đúng/sai, phải biết dữ liệu thiếu hoặc lỗi được chuyển thành trạng thái nào và điều đó có vô tình tắt bước bắt buộc không.

Ví dụ, dịch vụ ngữ cảnh không phản hồi không nên tự được hiểu là “thiết bị đã được quản lý”. Chính sách có thể yêu cầu thêm xác minh hoặc từ chối; lựa chọn nào cũng cần được quyết định trước theo phạm vi sử dụng.

## 12. Chính sách mẫu cho nền tảng học tập

Giả sử nền tảng có cổng học viên và cổng quản trị. Đội thiết kế chọn những quy tắc minh họa:

| Đầu vào | Nguồn quản lý | Hành vi chính sách |
|---|---|---|
| Người có role quản trị dữ liệu | Quản trị danh tính được ủy quyền | Yêu cầu mức xác thực mạnh trước thao tác quản trị |
| Truy cập chức năng xuất dữ liệu diện rộng | Cấu hình ứng dụng/API và yêu cầu xác thực liên quan | Bảo đảm điều kiện mạnh không thể bị bỏ bằng cách xóa optional scope |
| Người dùng có phương thức mạnh đã đăng ký | Kho credential | Cho phép dùng phương thức nếu phù hợp; không coi việc đăng ký là đã dùng |
| Thuộc tính chính sách bị thiếu | Nguồn đồng bộ hoặc hồ sơ | Không suy ra miễn xác thực; dùng kết quả dự phòng |
| Header ngữ cảnh không xác minh được nguồn | Đường hạ tầng | Không sử dụng để giảm yêu cầu |
| Phiên SSO chưa đủ mức hoặc quá cũ | Trạng thái xác thực đã kiểm chứng | Thực hiện step-up theo chính sách |

Các quy tắc là quyết định sản phẩm và kiến trúc, không phải mặc định có sẵn. Đội triển khai cần ghi rõ từng quy tắc được thực hiện bằng flow, client policy, cấu hình ứng dụng hay kiểm tra ở API.

Một bản ghi quyết định có thể chứa:

```text
Mã chính sách: data-export-auth-v1
Đối tượng: thao tác xuất dữ liệu diện rộng của tenant
Đầu vào tin cậy: issuer, client, user phân loại, mức xác thực
Không dùng làm miễn trừ: thuộc tính do user sửa, header client tự gửi
Dữ liệu thiếu: yêu cầu thêm xác minh hoặc từ chối theo ca đã định
Kết quả cần kiểm chứng: ứng dụng chỉ chấp nhận ngữ cảnh đáp ứng chính sách
```

Giữ định danh tenant trong việc quyết định quyền dữ liệu. Đạt mức xác thực mạnh chứng minh thêm về lần xác thực, không cấp quyền đọc dữ liệu của tenant khác.

## 13. Triển khai và quan sát quyết định

Trước khi áp dụng, sao chép hoặc tạo flow thử nghiệm theo quy trình quản lý cấu hình của hệ thống. Xác nhận đúng binding, override của client và các đường login qua IdP; một condition đúng ở flow chưa được chọn sẽ không tác động đến yêu cầu thực tế.

Mỗi thay đổi nên có:

- Chính sách bằng ngôn ngữ nghiệp vụ và bảng quyết định.
- Cây flow có cấp cha, requirement và cấu hình condition.
- Hợp đồng nguồn dữ liệu và quyền ghi từng trường.
- Danh sách client, realm, provider và loại phiên thuộc phạm vi.
- Kết quả kiểm thử dương, âm và các ca dữ liệu thiếu.
- Cách quay về cấu hình trước nếu đường đăng nhập thiết yếu bị gián đoạn.

Log cần cho biết chính sách nào được áp dụng, điều kiện nào khớp, bước nào được yêu cầu và kết quả cuối. Chỉ lưu dữ liệu đủ phục vụ điều tra; không ghi OTP, cookie, token hoặc toàn bộ hồ sơ người dùng vào log quyết định.

Khi một điều kiện dựa vào dữ liệu được đồng bộ, ghi thêm độ mới hoặc phiên bản dữ liệu thích hợp. Điều đó giúp phân biệt “flow dùng sai logic” với “flow dùng đúng logic trên dữ liệu chưa được cập nhật”.

## 14. Ma trận kiểm thử cần bao phủ khả năng né điều kiện

| Ca thử | Điều phải chứng minh |
|---|---|
| User có và không có role | Hai nhánh đáp ứng đúng bảng quyết định |
| Role gán qua các đường quản lý khác nhau | Dữ liệu hiệu lực đúng phạm vi và chủ thể |
| Thuộc tính đúng, sai, thiếu, nhiều giá trị | Không tạo miễn trừ ngoài ý định |
| User thử sửa thuộc tính chính sách | Quyền ghi không cho tự giảm yêu cầu |
| Optional scope có và không có | Không bỏ qua bảo vệ thao tác nhạy cảm bằng cách bỏ scope |
| Header hợp lệ qua proxy | Quyết định dựa vào nguồn hạ tầng được kiểm soát |
| Client tự chèn header hoặc đi đường khác | Không được miễn xác thực nhờ giá trị tự khai báo |
| Có credential nhưng không dùng trong lần này | Không nhầm enrollment với bằng chứng xác thực |
| Phiên SSO hợp lệ nhưng mức chưa đủ | Step-up vẫn xảy ra đúng phạm vi |
| Phiên có mức đủ nhưng quá độ mới cho phép | Không tái sử dụng vượt chính sách |
| Login trực tiếp và login qua broker | Cùng yêu cầu bảo đảm được đáp ứng theo thiết kế |
| Dữ liệu hoặc hệ thống ngữ cảnh lỗi | Kết quả dự phòng không vô tình tắt bảo vệ |

Với ca quan trọng, kiểm tra tới ứng dụng hoặc API được bảo vệ. Việc đã nhìn thấy challenge chỉ xác nhận một phần luồng; cần xác minh kết quả phát hành, ngữ cảnh mà ứng dụng chấp nhận và quyền tài nguyên sau đó.

## 15. Bài tập tình huống

Cổng quản trị bỏ OTP khi thuộc tính `managed_device=true` hoặc khi có header `X-Company-Trusted: true`. Người dùng có thể sửa thuộc tính qua hồ sơ. Reverse proxy chuyển nguyên header do browser gửi. Ngoài ra, nhánh conditional chỉ nằm trong biểu mẫu nên một phiên SSO hợp lệ có thể không đi qua nhánh đó.

Hãy xác định ba vấn đề độc lập.

Một lời giải phù hợp là:

1. Thuộc tính miễn xác thực do người dùng tự sửa không phải bằng chứng thiết bị được quản lý. Cần xác định nguồn có thẩm quyền và bảo vệ quyền ghi.
2. Header được chuyển nguyên từ caller không chứng minh đã qua một bước kiểm tra của hạ tầng. Cần kiểm soát nguồn, ghi đè và các đường truy cập tương ứng.
3. Điều kiện chỉ có hiệu lực trên đường thực sự đi qua nó. Cần đặt chính sách ở cấu trúc phù hợp với việc dùng lại SSO và kiểm tra cả trường hợp có cookie.

Sau khi sửa, vẫn phải thử yêu cầu có và không có dữ liệu ngữ cảnh, thử dữ liệu bị giả mạo và kiểm tra quyền tại cổng quản trị. Một điều kiện có cú pháp đúng chỉ trở thành kiểm soát hữu ích khi nguồn dữ liệu và toàn bộ đường thực thi cùng đáp ứng ý định chính sách.