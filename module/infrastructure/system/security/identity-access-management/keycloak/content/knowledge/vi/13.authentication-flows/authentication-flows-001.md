# Built-in flow và cách sao chép để tùy chỉnh

Keycloak tổ chức quá trình đăng nhập, đăng ký và khôi phục thông tin xác thực thành các **authentication flow**. Một flow mô tả những bước được chạy, thứ tự của chúng và điều kiện để cả quá trình được xem là thành công.

Keycloak cung cấp các flow tích hợp sẵn, gọi là **built-in flow**, để làm nền tảng cho những tình huống phổ biến. Khi cần thay đổi theo chính sách của tổ chức, cách làm có thể kiểm soát là sao chép flow phù hợp, chỉnh sửa bản sao và chỉ gắn bản sao vào điểm sử dụng sau khi kiểm thử.

Bài học tập trung vào thao tác quản trị và thiết kế luồng xác thực chung. Các ví dụ không phụ thuộc ngôn ngữ lập trình hoặc framework của ứng dụng tích hợp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện vai trò của các built-in flow thường gặp.
- Đọc cây execution và subflow trong Admin Console.
- Phân biệt Required, Alternative, Conditional và Disabled.
- Sao chép một flow và biết những gì bản sao không tự thay đổi.
- Xác định binding, client override hoặc cấu hình IdP đang chọn flow thực tế.
- Triển khai thử nghiệm và quay lại cấu hình cũ khi bản tùy chỉnh không đạt yêu cầu.

## 2. Authentication flow khác OAuth/OIDC flow như thế nào?

Từ “flow” xuất hiện ở hai tầng khác nhau:

| Tầng | Ví dụ | Vấn đề được giải quyết |
| --- | --- | --- |
| Giao thức | OIDC Authorization Code Flow | Ứng dụng và nhà cung cấp danh tính trao đổi thông điệp, code và token như thế nào |
| Luồng xác thực nội bộ Keycloak | Browser authentication flow | Keycloak xác thực người dùng bằng cookie, mật khẩu, OTP, passkey hoặc nhà cung cấp danh tính theo cách nào |

Một ứng dụng dùng Authorization Code Flow có thể dẫn người dùng vào Browser authentication flow của Keycloak. Việc sao chép Browser flow không tạo ra một giao thức OIDC mới và không yêu cầu ứng dụng tự thu thập mật khẩu của người dùng.

Tương tự, xác thực client bằng secret hoặc chữ ký JWT là việc chứng minh danh tính ứng dụng. Nó khác việc người dùng nhập mật khẩu hay OTP trong Browser flow.

## 3. Các built-in flow thường gặp

Tên hiển thị, alias, cây bước và trạng thái mặc định có thể khác giữa các phiên bản hoặc theo tính năng được bật. Bảng sau giúp chọn đúng nhóm, không phải danh mục đầy đủ cho mọi bản Keycloak.

| Flow hoặc nhóm flow | Mục đích |
| --- | --- |
| Browser, thường có alias `browser` | Đăng nhập tương tác qua trình duyệt, bao gồm khả năng sử dụng phiên SSO |
| Registration, thường có alias `registration` | Các bước xử lý đăng ký người dùng khi chức năng tương ứng được cho phép |
| Reset credentials, thường có alias `reset credentials` | Quy trình khôi phục hoặc đặt lại thông tin xác thực |
| Direct grant, thường có alias `direct grant` | Xử lý xác thực người dùng trong Direct Access Grants |
| Client authentication, thường có alias `clients` | Xác thực ứng dụng/client theo các cơ chế được cấu hình |
| First broker login, thường có alias `first broker login` | Xử lý lần đăng nhập đầu tiên của một danh tính từ IdP bên ngoài, bao gồm tình huống tạo hoặc liên kết tài khoản |

Một flow đã tồn tại không có nghĩa chức năng đó đang được bật cho mọi ứng dụng. Ví dụ, sự tồn tại của Registration flow không tự bật self-registration. Sự tồn tại của Direct grant flow cũng không có nghĩa mọi client được sử dụng Direct Access Grants.

Direct Access Grants còn có những giới hạn và khuyến cáo bảo mật riêng; không chọn cơ chế này cho ứng dụng mới chỉ vì thấy có một built-in flow. Với ứng dụng trình duyệt, lựa chọn giao thức cần được thiết kế độc lập với việc tùy chỉnh cây Browser flow. [Tài liệu các grant được Keycloak hỗ trợ](https://www.keycloak.org/securing-apps/oidc-layers).

## 4. Đọc một flow: execution, authenticator và subflow

Một flow không chỉ là danh sách các màn hình. Nó chứa cả bước tự động, bước tương tác và các nhóm bước lồng nhau.

| Thành phần | Ý nghĩa |
| --- | --- |
| Flow | Container của các bước và nhóm bước xác thực |
| Execution | Một mục có vị trí và requirement trong cây flow |
| Authenticator | Cơ chế thực hiện một bước xác thực hoặc hành động cụ thể |
| Subflow | Một flow nằm bên trong flow khác, có requirement tại vị trí được nhúng |
| Authenticator configuration | Các tham số cấu hình của bước, nếu authenticator đó hỗ trợ |
| Binding | Điểm chọn flow cho một loại công việc, chẳng hạn Browser flow của realm |

Cây Browser flow rút gọn để đọc khái niệm:

```text
Browser
├── Cookie                                  Alternative
├── Kerberos                                Disabled
├── Identity Provider Redirector            Alternative
└── Forms                                   Alternative
    ├── Username Password Form              Required
    └── Conditional 2FA                     Conditional
        ├── Các bước kiểm tra điều kiện
        └── Các phương thức yếu tố thứ hai
```

Đây là sơ đồ giản lược. Không dùng nó làm bản mô tả chính xác mọi execution mặc định của mọi phiên bản. Một realm có thể có thêm bước cho passkey, recovery code, organizations hoặc tính năng khác.

Keycloak xử lý cấu trúc lồng nhau, requirement và kết quả execution để quyết định bước tiếp theo. Cookie hợp lệ có thể cho phép SSO mà không chạy lại nhánh form. Các bước form là một con đường xác thực trong cây, không nhất thiết được thực thi ở mọi lần đăng nhập. [Hướng dẫn authentication flows của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 4.1. Execution có thể không tạo ra màn hình

- Cookie có thể thành công tự động nếu có phiên phù hợp.
- Một điều kiện có thể kiểm tra thuộc tính hoặc credential của user.
- Một redirector có thể đưa trình duyệt sang IdP.
- Một bước nhập mật khẩu có thể dừng luồng để chờ người dùng.

Vì vậy, không thể kiểm tra toàn bộ logic chỉ bằng cách đếm số màn hình đã xuất hiện.

### 4.2. Thứ tự và vị trí lồng nhau đều quan trọng

Hai bước có cùng tên nhưng đặt ở hai cấp khác nhau có thể có tác động khác nhau. Một OTP Form đặt sau mật khẩu trong một nhánh Required không giống OTP Form đặt cạnh Cookie ở cấp trên cùng.

Một số bước cần biết user là ai trước khi chạy. Nếu di chuyển chúng lên trước bước nhận diện người dùng mà không hiểu ngữ cảnh, flow có thể lỗi hoặc không thực thi như dự kiến.

## 5. Hiểu requirement trước khi chỉnh sửa

| Requirement | Cách đọc |
| --- | --- |
| Required | Các thành phần bắt buộc trong nhóm phải thành công theo logic của flow |
| Alternative | Một con đường thay thế có thể đáp ứng nhóm các lựa chọn ở cùng cấp |
| Disabled | Không tham gia thực thi xác thực ở vị trí đó |
| Conditional | Dùng cho subflow: các điều kiện quyết định nhánh có hoạt động như Required hay bị bỏ qua |

Các requirement phải được đọc trong quan hệ với cha và các phần tử cùng cấp. Không chuyển tất cả sang Required như một cách “tăng bảo mật” chung.

### 5.1. Required và Alternative không phải nhãn mức độ ưu tiên

`Alternative` không có nghĩa “chạy thêm nếu có thời gian”. Nó có thể biểu diễn một cách khác để hoàn tất xác thực. Khi một cấp đã có các thành phần Required, các Alternative cùng cấp không hoạt động như nhiều người kỳ vọng; tài liệu Keycloak mô tả các thành phần Required đủ để đánh giá nhóm và các Alternative có thể không được thực thi.

Nếu muốn “mật khẩu **và** một trong OTP hoặc WebAuthn”, cần biểu diễn đúng bằng cấu trúc lồng nhau, thay vì đặt cả ba bước tùy ý ở cùng một cấp.

Sơ đồ khái niệm:

```text
Đăng nhập bằng mật khẩu                         Required
├── Password                                   Required
└── Yếu tố thứ hai                             Required
    ├── OTP                                    Alternative
    └── WebAuthn                               Alternative
```

Sơ đồ này diễn giải quan hệ logic, không phải công thức hoàn chỉnh để tạo một flow sẵn sàng triển khai. Việc xác định user, đăng ký credential, các đường SSO và đường IdP vẫn cần được thiết kế.

### 5.2. Conditional không đồng nghĩa bắt MFA với mọi người

Một Conditional subflow kiểm tra “user đã cấu hình phương thức thứ hai chưa” có thể bị bỏ qua khi user chưa có phương thức đó. Đây có thể là đúng hành vi của cấu hình gốc, nhưng không đáp ứng mục tiêu “mọi người đều phải có MFA” nếu chưa có chính sách đăng ký bổ sung.

Cần phân biệt ba kết quả:

```text
User đã có OTP → xác thực bằng OTP
User chưa có OTP → bỏ qua nhánh theo điều kiện
User chưa có OTP → phải thực hiện đăng ký OTP theo chính sách
```

Ba kết quả này không thể được suy ra chỉ từ việc trong cây có một dòng OTP Form.

### 5.3. Đăng ký credential khác chứng minh đã sở hữu credential từ trước

Một bước yếu tố thứ hai đặt Required có thể dẫn người chưa có credential sang việc thiết lập credential trong quá trình xác thực, tùy cơ chế và cấu hình. Việc vừa thiết lập một OTP không chứng minh người đó đã sở hữu yếu tố ấy trước khi bắt đầu đăng nhập.

Do đó, cần giữ một cơ chế xác thực đầu tiên phù hợp và kiểm thử tình huống người dùng chưa có hoặc đã bị xóa credential. Không xóa mật khẩu chỉ vì đã thấy OTP Form trong cây.

## 6. Vì sao nên sao chép built-in flow?

Bản built-in là điểm tham chiếu do Keycloak cung cấp. Với một tùy chỉnh thuộc sở hữu tổ chức, sử dụng bản sao giúp:

- Giữ nguồn ban đầu để đối chiếu.
- Thể hiện mục đích và phiên bản của cấu hình tùy chỉnh qua alias riêng.
- Thử nghiệm mà chưa đổi điểm sử dụng đang hoạt động.
- Chuyển binding về flow trước khi cần quay lui.
- Xem xét khác biệt khi nâng cấp Keycloak.

Các thao tác được cho phép trực tiếp trên built-in có thể khác theo loại thay đổi và phiên bản. Để thay cấu trúc theo nhu cầu tổ chức, hãy thực hiện trên bản Duplicate thay vì dựa vào việc sửa flow tích hợp sẵn.

Một bản sao cũng không có nghĩa tự sao chép toàn bộ realm. Nó không tạo thêm người dùng, mật khẩu, OTP, client, phiên SSO hoặc IdP. Nếu flow sử dụng tính năng hay provider cần cấu hình ngoài cây flow, các phụ thuộc đó vẫn phải tồn tại ở nơi triển khai.

## 7. Quy trình sao chép bằng Admin Console

Giả sử có:

```text
Realm thử nghiệm: training-lab
Client thử nghiệm: learning-web-pilot
Flow nguồn: browser
Flow tùy chỉnh mới: browser-training-v1
```

### Bước 1: Xác định đúng realm và flow đang dùng

Mở Admin Console, chọn `training-lab`, rồi vào khu vực **Authentication** và danh sách **Flows**.

Trước khi sao chép, ghi nhận:

- Flow đang được chọn cho Browser binding của realm.
- Client thử nghiệm có flow override hay cơ chế chọn flow riêng không.
- Có đăng nhập qua IdP, passkey hoặc organizations trong phạm vi thử nghiệm không.
- Phiên bản Keycloak và các tính năng liên quan đang bật.

Nếu realm hiện tại đã dùng một flow tùy chỉnh, cần quyết định nguồn sao chép là built-in hay flow đang vận hành. Sao chép built-in có thể bỏ mất các chính sách tổ chức đã được thêm trước đó. Bài thực hành này giả định nguồn `browser` là nền cần khảo sát.

### Bước 2: Duplicate flow

Tại hàng của Browser flow hoặc trong màn hình chi tiết, mở menu hành động và chọn **Duplicate**. Nhập alias mới:

```text
browser-training-v1
```

Sau khi xác nhận, mở flow mới và kiểm tra tên để tránh thao tác nhầm trên nguồn. Vị trí menu có thể khác giữa các bản giao diện; thao tác cốt lõi là tạo bản sao với tên riêng. [Hướng dẫn Keycloak về tạo và sao chép flow](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### Bước 3: Kiểm tra bản sao trước khi thay đổi

Đọc lại cây execution/subflow và ghi nhận requirement, thứ tự cùng các cấu hình của bước có biểu tượng cấu hình.

Một bảng ghi chú hữu ích:

| Mục | Điều cần ghi |
| --- | --- |
| Nguồn | `browser` của bản Keycloak đang thử nghiệm |
| Alias mới | `browser-training-v1` |
| Mục tiêu | Thử nghiệm tùy chỉnh đăng nhập trình duyệt |
| Thay đổi ban đầu | Chưa thay đổi ngữ nghĩa so với bản nguồn |
| Binding hiện tại | Vẫn giữ cấu hình đang vận hành |
| Điều kiện quay lui | Bất kỳ đường đăng nhập quan trọng nào sai kỳ vọng |

Đừng giả định sao chép thành công chỉ từ thông báo giao diện. Cần mở lại cây và kiểm tra các bước cần thiết thực sự tồn tại.

### Bước 4: Thay đổi từng phần trên bản sao

Có thể thêm step, thêm subflow, đổi requirement, điều chỉnh vị trí hoặc cấu hình một execution, tùy nhu cầu và khả năng provider.

Sau mỗi thay đổi:

1. Xác định nhánh nào bị tác động.
2. Giải thích nhánh đó chạy khi nào và bỏ qua khi nào.
3. Kiểm tra requirement ở cả bước con và cha.
4. Ghi rõ hành vi mong đợi với user có và chưa có credential.
5. Chỉ tiếp tục thay đổi khi kết quả thử nghiệm vẫn giải thích được.

Không có yêu cầu phải viết provider mới chỉ để đổi thứ tự hoặc cấu trúc các bước có sẵn. Nếu nhu cầu vượt khả năng các authenticator tích hợp, đó là một quyết định mở rộng riêng, không nằm trong thao tác Duplicate.

## 8. Ví dụ tùy chỉnh có giới hạn: khảo sát nhánh OTP

Mục tiêu của ví dụ là hiểu bản sao và cách thay đổi một nhánh đăng nhập bằng form. Đây chưa phải chính sách MFA toàn realm.

### 8.1. Đọc cấu hình hiện tại

Trong bản `browser-training-v1`, tìm nhánh form và nhánh Conditional 2FA. Ghi nhận cấu hình thực tế của phiên bản đang chạy, đặc biệt:

- Bước nào xác thực yếu tố đầu tiên.
- Điều kiện nào quyết định chạy 2FA.
- Những phương thức nào đang Enabled, Disabled, Required hoặc Alternative.
- Có nhánh passkey/passwordless hay điều kiện tránh yêu cầu thêm yếu tố sau passkey không.

Không chép nguyên tên hay cấu trúc từ một ảnh chụp của phiên bản khác rồi coi đó là trạng thái hiện tại.

### 8.2. Tạo một biến thể trong môi trường thử nghiệm

Nếu mục tiêu thử nghiệm là bắt user đã có OTP nhập OTP trên đường mật khẩu, có thể thiết kế nhánh đó với quan hệ:

```text
Forms                                           Alternative
├── Username Password Form                      Required
└── OTP của nhánh mật khẩu                       Required
    └── OTP Form                                Required
```

Đây là cấu trúc minh họa để đánh giá quan hệ thực thi. Nếu thay một Conditional subflow bằng cấu trúc này, cần loại bỏ hoặc xử lý đúng các điều kiện cũ, không để một điều kiện từ cây trước làm người đọc hiểu nhầm rằng nó vẫn điều khiển nhánh mới.

Các đường khác như Cookie, broker hoặc passwordless phải được xem riêng. Không xóa các đường này chỉ để làm bài thử nghiệm ra kết quả mong muốn.

### 8.3. Dự đoán kết quả trước khi bind

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Không có SSO, dùng mật khẩu, đã có OTP | Nhánh mật khẩu cần chứng minh cả mật khẩu và OTP |
| Không có SSO, dùng mật khẩu, chưa có OTP | Xem chính sách thiết lập credential/required action hoặc lỗi tương ứng |
| Có cookie SSO hợp lệ | Nhánh Cookie có thể đáp ứng flow mà không chạy lại nhánh form |
| Đăng nhập qua IdP bên ngoài | Có thể đi sang quy trình broker; không mặc nhiên đi qua OTP trong Forms |
| Đăng nhập bằng passkey | Đánh giá đúng đường passkey và chính sách mức xác thực |

Nếu yêu cầu thật là “mỗi lần truy cập ứng dụng quan trọng đều phải đạt mức xác thực cao”, cần thiết kế thêm chính sách SSO, mức xác thực và các đường thay thế. Một thay đổi cục bộ trong Forms chưa đủ để chứng minh yêu cầu đó.

## 9. Bản sao chỉ có hiệu lực khi được chọn

Tạo hoặc sửa `browser-training-v1` không tự làm nó trở thành flow được sử dụng. Cần xác định nơi chọn flow.

```mermaid
flowchart TD
    R[Yêu cầu xác thực] --> S[Xác định giao thức, client và ngữ cảnh]
    S --> F[Chọn flow theo cấu hình hiệu lực]
    F --> E[Thực thi cây execution/subflow]
    E --> A[Hoàn tất các hành động và kiểm tra liên quan]
    A --> P[Trả kết quả giao thức cho ứng dụng]
```

### 9.1. Binding cấp realm

Với Browser flow, giao diện có thể cung cấp **Bind flow** trong menu hành động hoặc một khu vực binding tùy phiên bản. Chọn đúng loại Browser và chọn flow tùy chỉnh, rồi lưu.

Binding cấp realm có phạm vi rộng đối với các yêu cầu dùng mặc định đó. Không bind vào Client authentication chỉ vì đang thử cho một client: loại binding này phục vụ việc xác thực ứng dụng, không phải màn hình đăng nhập người dùng.

Các loại binding khác phục vụ đăng ký, reset credentials và những công việc tương ứng. Chọn một flow đúng loại và đúng mục tiêu.

### 9.2. Override hoặc cơ chế chọn flow theo client

Một số cấu hình client cho phép override Browser hoặc Direct grant flow. Khi dùng để thử nghiệm, có thể giới hạn bản mới vào client pilot rồi mới cân nhắc thay mặc định realm.

Tuy nhiên, cần kiểm tra cấu hình hiệu lực: client đang override flow cũ sẽ không nhất thiết dùng Browser binding mới của realm. Các cơ chế như Client Policies cũng có thể chọn flow trong những điều kiện nhất định.

Không đưa ra kết luận “Keycloak không lưu thay đổi” trước khi xác minh yêu cầu thử đang dùng đúng client và không bị chọn sang flow khác.

### 9.3. First broker login và post login của IdP

Đối với đăng nhập liên kết, cấu hình IdP có các điểm chọn luồng riêng. First login flow xử lý lần đầu của danh tính bên ngoài; post login flow có thể thực hiện bước bổ sung sau đăng nhập qua IdP.

Không gắn một Browser flow bất kỳ vào First login flow chỉ vì nó có OTP. Hai nơi có ngữ cảnh và mục đích khác nhau. Đặc biệt, các quy tắc liên kết tài khoản cần được thiết kế đúng để tránh liên kết nhầm danh tính. [Hướng dẫn Keycloak về first broker login và post login flow](https://www.keycloak.org/docs/latest/server_admin/index.html#_identity_broker_first_login).

## 10. Sao chép bằng Admin REST API

Admin REST hữu ích khi cần chuẩn bị cấu hình lặp lại hoặc đưa thay đổi vào quy trình quản lý cấu hình. Các yêu cầu sau chỉ minh họa cấu trúc; không chứa token thật.

### 10.1. Liệt kê flow

```http
GET /admin/realms/training-lab/authentication/flows HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

Phản hồi rút gọn có thể có các thuộc tính như:

```json
[
  {
    "id": "FLOW_ID_NGUON",
    "alias": "browser",
    "providerId": "basic-flow",
    "topLevel": true,
    "builtIn": true
  }
]
```

### 10.2. Copy theo alias nguồn

```http
POST /admin/realms/training-lab/authentication/flows/browser/copy HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

{
  "newName": "browser-training-v1"
}
```

API tài liệu hóa trường `newName` để chọn alias mới. Kết quả thành công là `201 Created`; alias trùng có thể trả `409 Conflict`. Sau đó đọc lại danh sách flow thay vì tự suy ra ID mới từ alias.

### 10.3. Đọc executions của bản sao

```http
GET /admin/realms/training-lab/authentication/flows/browser-training-v1/executions HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

Các endpoint trên dùng alias ở vị trí được ghi `{flowAlias}`. Một số endpoint khác dùng flow ID; không hoán đổi hai loại chỉ vì giá trị nhìn có vẻ giống nhau. Khi alias có ký tự đặc biệt hoặc khoảng trắng, cần mã hóa đúng thành phần đường dẫn.

Cấu trúc API và mã phản hồi cần đối chiếu với tài liệu tương ứng bản Keycloak triển khai. [Keycloak Admin REST API, Authentication Management](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Danh tính gọi API phải có quyền quản lý cấu hình realm phù hợp. Token quản trị thuộc backend hoặc công cụ vận hành, không đưa vào client trình duyệt của người dùng cuối.

## 11. Kiểm thử flow theo các đường vào

Một lần đăng nhập thành công không chứng minh flow đúng. Cần kiểm tra cả đường được phép lẫn đường phải bị chặn.

| Nhóm ca | Ví dụ cần có |
| --- | --- |
| Phiên SSO | Không có cookie, có cookie hợp lệ, cookie hết hiệu lực |
| Credential | Mật khẩu đúng/sai, có OTP, chưa có OTP, OTP sai hoặc đã bị gỡ |
| Phương thức khác | Passkey, WebAuthn second factor, recovery code nếu được hỗ trợ |
| IdP | Đăng nhập broker lần đầu và lần tiếp theo |
| Client | Client pilot, client dùng mặc định realm, client có override riêng |
| Quy trình liên quan | Đăng ký, quên mật khẩu và các required action đang được sử dụng |
| Tài khoản | User bị vô hiệu hóa, user có yêu cầu cập nhật credential |
| Điều hướng | Hủy đăng nhập, quay lại, thử phương thức khác và bắt đầu lại |

Cần thử trong ngữ cảnh trình duyệt sạch để quan sát xác thực đầy đủ, đồng thời thử lại trong phiên có SSO. Nếu chỉ dùng tab đang có cookie, nhánh Cookie có thể che khuất lỗi trong Forms.

### 11.1. Kiểm tra credential chưa tồn tại

Tạo một user thử nghiệm chưa có OTP hoặc WebAuthn, rồi thực hiện đăng nhập. Ghi rõ hệ thống bỏ qua bước, yêu cầu thiết lập hay từ chối. So sánh với chính sách nghiệp vụ đã đặt ra.

Thử tiếp việc gỡ credential khỏi user đã từng đăng nhập. Đây là cách tìm những nhánh mà nhóm thiết kế có thể chưa dự tính.

### 11.2. Kiểm tra flow thực tế được sử dụng

Ghi lại realm, client, binding/override, alias bản tùy chỉnh và đường đăng nhập đã đi qua. Có thể sử dụng sự kiện hoặc log phù hợp của môi trường thử nghiệm để bổ sung bằng chứng, nhưng không ghi mật khẩu, OTP hay token vào báo cáo.

Chỉ nên kết luận một thay đổi đã được thử sau khi chứng minh request thực sự chọn flow đó. Tên flow xuất hiện trong danh sách quản trị chưa đủ.

## 12. Triển khai và quay lui

Flow cấu hình ảnh hưởng trực tiếp khả năng đăng nhập. Trong môi trường thử nghiệm, cần giữ một đường quản trị hợp lệ để có thể đổi binding nếu bản mới gây lỗi.

Quy trình triển khai đề xuất:

1. Ghi lại binding và override hiện tại.
2. Tạo bản sao có alias thể hiện mục đích và phiên bản.
3. Thực hiện một nhóm thay đổi giải thích được.
4. Kiểm thử trên client hoặc realm thử nghiệm phù hợp.
5. Kiểm tra các đường SSO, IdP và khôi phục credential liên quan.
6. Chuyển điểm sử dụng sang bản mới trong phạm vi đã chọn.
7. Theo dõi lỗi đăng nhập và giữ bản trước để quay lại.

Nếu cần quay lui, khôi phục đúng binding hoặc override đã thay đổi. Chỉ sửa binding realm trong khi client vẫn override bản lỗi sẽ không đưa client đó trở lại hành vi cũ.

Không xóa flow đang còn được tham chiếu ở client, IdP hoặc cấu hình khác. Cần kiểm kê nơi sử dụng trước khi dọn các phiên bản cũ.

Việc đổi binding không tự thu hồi access token đã cấp hoặc kết thúc mọi phiên SSO cũ. Nếu chính sách mới phải áp dụng cho những người đang có phiên, cần thiết kế tác động tới phiên và mức xác thực riêng. Đừng coi một lần đổi flow là một chiến dịch logout toàn hệ thống.

## 13. Quản lý bản sao khi nâng cấp hoặc chuyển môi trường

### 13.1. Bản sao không phải liên kết sống tới built-in

`browser-training-v1` là cấu hình riêng. Không giả định nó sẽ tự nhận mọi thay đổi của Browser built-in khi Keycloak nâng cấp.

Trong quá trình nâng cấp:

- Đối chiếu flow mặc định của bản mới với cấu hình tùy chỉnh.
- Xem thay đổi liên quan passkey, 2FA, organizations hoặc credential.
- Xác định những khác biệt nào cần đưa vào bản tùy chỉnh.
- Kiểm thử lại trên dữ liệu và các đường vào đại diện.

Giữ mô tả nguồn và mục tiêu của bản sao giúp phân biệt một thay đổi có chủ đích với việc vô tình bỏ sót bước mới.

### 13.2. Alias và ID khi chuyển môi trường

ID của flow, execution hoặc authenticator configuration không nên được suy đoán là giống giữa các realm. Khi tự động hóa, cần tra cứu và ánh xạ theo đúng tài nguyên, hoặc dùng cơ chế export/import được kiểm soát.

Sao chép một flow qua API trong cùng realm khác việc di chuyển toàn bộ cấu hình sang realm khác. Nơi đích còn cần các provider, IdP, role, điều kiện và thiết lập credential mà flow phụ thuộc.

Một cấu hình flow không sao chép các credential của người dùng. Kiểm thử bằng user chưa có credential ở môi trường đích là cần thiết để phát hiện vấn đề đăng ký/yêu cầu bổ sung.

## 14. Lỗi thường gặp và cách tìm nguyên nhân

| Hiện tượng | Điều nên kiểm tra |
| --- | --- |
| Đã duplicate nhưng đăng nhập không đổi | Bản sao chưa được bind hoặc request dùng client override khác |
| Không thấy màn hình vừa thêm | Cookie SSO thành công, nhánh cha bị bỏ qua hoặc đường IdP không đi qua bước đó |
| Alternative không chạy sau khi thêm Required | Quan hệ Required/Alternative ở cùng cấp và nhu cầu tạo subflow |
| User chưa có OTP vẫn đăng nhập được | Conditional subflow có thể chỉ chạy với user đã cấu hình credential |
| User bị chuyển sang thiết lập OTP | Chính sách đăng ký/required action của credential chưa có |
| Đăng nhập qua IdP bỏ qua bước trong Forms | Kiểm tra first/post broker flow và đường brokering thực tế |
| Client machine-to-machine bị lỗi sau khi chỉnh | Có thể đã thay Client authentication thay vì Browser flow |
| Đổi binding realm nhưng một client vẫn lỗi | Client còn override hoặc cơ chế chọn flow riêng |
| Sau nâng cấp thiếu phương thức mới | Bản sao không tự tương đương built-in của bản mới |
| Quay lui chưa phục hồi hành vi | Cần phục hồi cả binding, override và cấu hình phụ thuộc đã thay đổi |

## 15. Bài thực hành hoàn chỉnh

Dùng realm thử nghiệm và một client pilot có thể đăng nhập bằng trình duyệt.

1. Ghi nhận Browser binding và các override hiện tại.
2. Mở Browser flow nguồn, mô tả Cookie, Forms và nhánh 2FA thực tế.
3. Duplicate thành `browser-training-v1`.
4. Đọc lại các execution/subflow để xác minh bản sao.
5. Gắn bản sao chưa thay đổi ngữ nghĩa vào phạm vi thử nghiệm phù hợp.
6. Xác minh hành vi cơ bản tương đương nguồn.
7. Trên bản sao, thực hiện một thay đổi nhánh đã xác định mục tiêu và dự đoán kết quả.
8. Thử ít nhất các ca không SSO/có SSO và có/chưa có credential liên quan.
9. Nếu dùng IdP, thử cả lần đầu và lần tiếp theo.
10. Quay lại binding hoặc override cũ, rồi xác minh đăng nhập phục hồi.

Kết quả thực hành cần có alias nguồn, alias bản sao, điểm chọn flow, thay đổi đã thực hiện và bảng kết quả từng đường đăng nhập. Một bản sao chỉ trở thành tùy chỉnh đáng tin cậy khi nhóm vận hành giải thích được vì sao mỗi nhánh được chạy hoặc bỏ qua, đồng thời có thể chuyển về cấu hình trước một cách rõ ràng.