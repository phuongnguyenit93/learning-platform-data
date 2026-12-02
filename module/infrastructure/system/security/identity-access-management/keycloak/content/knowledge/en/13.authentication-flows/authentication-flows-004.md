# Gắn flow cho browser, registration và reset credentials

Sau khi tạo hoặc sao chép một authentication flow, Keycloak chưa tự sử dụng flow đó. Cần **gắn flow vào đúng loại công việc**, thường gọi là thiết lập **flow binding**. Với các quy trình tương tác phổ biến, ba điểm gắn quan trọng là Browser, Registration và Reset credentials.

Gắn đúng flow quyết định người dùng đi qua những bước nào khi đăng nhập, tạo tài khoản hoặc khôi phục thông tin xác thực. Tuy nhiên, binding không tự bật tính năng đăng ký, không thay thế cấu hình email và cũng không tự áp dụng lại chính sách cho mọi phiên đã đăng nhập.

Bài học trình bày cách cấu hình bằng Admin Console và Admin REST API, xác định flow đang có hiệu lực và kiểm thử ba đường vào này trong một hệ thống Keycloak quản lý danh tính tập trung.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt vai trò của ba binding Browser, Registration và Reset credentials.
- Gắn các bản flow tùy chỉnh vào đúng điểm sử dụng.
- Phân biệt binding cấp realm với các cơ chế chọn flow hoặc override theo client.
- Kiểm tra các điều kiện đi kèm như User registration, Forgot password, email và required actions.
- Thực hiện thay đổi có thể quay lui và xác minh bằng một luồng đầy đủ từ ứng dụng.

Các ví dụ dùng HTTP và cấu hình quản trị chung, không phụ thuộc Java, Spring hoặc framework ứng dụng.

## 2. Flow tồn tại và flow được sử dụng là hai trạng thái khác nhau

Giả sử realm `training` có các flow sau:

```text
browser
browser-training-v1
registration
registration-training-v1
reset credentials
reset-credentials-training-v1
```

Dù các bản `*-training-v1` đã được tạo và chỉnh sửa, chúng chưa thay thế flow hiện tại nếu cấu hình vẫn là:

```text
Browser binding           → browser
Registration binding      → registration
Reset credentials binding → reset credentials
```

Một tên flow dễ nhận biết không có ý nghĩa kích hoạt đặc biệt. Keycloak cần một tham chiếu từ đúng điểm sử dụng đến flow đó.

### 2.1. Mô hình liên kết cần hiểu

```mermaid
flowchart LR
    A[Yêu cầu đăng nhập qua trình duyệt] --> B[Browser flow có hiệu lực]
    B --> C[Nhánh xác thực người dùng]
    B --> D[Chọn Đăng ký nếu được bật]
    B --> E[Chọn Quên mật khẩu nếu được bật]
    D --> R[Registration binding]
    E --> P[Reset credentials binding]
    R --> RF[Flow đăng ký được chọn]
    P --> PF[Flow khôi phục được chọn]
```

Sơ đồ mô tả các đường phổ biến. Ứng dụng cũng có thể yêu cầu mở trực tiếp trang đăng ký hoặc bắt đầu quy trình quên mật khẩu bằng cách được Keycloak hỗ trợ. Những đường đó vẫn cần đúng realm, client và ngữ cảnh giao thức.

### 2.2. Binding không phải yêu cầu HTTP từ trình duyệt

Người dùng không được tự chọn một alias bất kỳ bằng cách thêm `flow=...` vào URL rồi buộc Keycloak dùng nó. Flow thực tế do cấu hình quản trị và cơ chế chọn flow hợp lệ quyết định.

Ứng dụng nên bắt đầu xác thực qua endpoint giao thức và thư viện tích hợp phù hợp. Không lấy một URL `login-actions` từ phiên trình duyệt cũ rồi dùng nó như một endpoint công khai ổn định để gọi flow.

## 3. Vai trò của từng binding

| Binding | Khi nào được sử dụng | Không nên nhầm với |
| --- | --- | --- |
| Browser | Đăng nhập tương tác qua trình duyệt và các nhánh xác thực liên quan | Giao thức OAuth Authorization Code Flow hoặc xác thực client bằng secret |
| Registration | Quy trình self-registration được cho phép trong realm | Tạo user bằng Admin API hoặc tạo/liên kết user qua IdP |
| Reset credentials | Quy trình người dùng khôi phục thông tin xác thực, thường bắt đầu từ Quên mật khẩu | Quản trị viên đặt mật khẩu trực tiếp hoặc mọi required action Update Password |

### 3.1. Browser binding

Browser flow có thể sử dụng cookie SSO, mật khẩu, OTP, passkey, chuyển hướng IdP và những bước khác. Các bước thực tế phụ thuộc cấu trúc flow, trạng thái phiên, credential đã đăng ký và tính năng đang bật.

Một lần đăng nhập dùng cookie SSO có thể không hiển thị form mật khẩu. Do đó, đổi Browser binding rồi thử bằng tab đang có SSO không phải phép kiểm tra đầy đủ cho nhánh nhập credential.

### 3.2. Registration binding

Registration flow xử lý các bước của self-registration như nhập, kiểm tra thông tin và những hành động được cấu hình cho việc tạo tài khoản.

Gắn flow đăng ký không tự bật quyền tự đăng ký. Cần kiểm tra thiết lập **User registration** của realm cùng chính sách hồ sơ người dùng, mật khẩu và xác minh email có liên quan.

Tạo tài khoản qua một IdP hoặc qua Admin REST là đường nghiệp vụ khác. Không dùng việc chúng còn tạo được tài khoản để kết luận Registration binding không hoạt động.

### 3.3. Reset credentials binding

Reset credentials flow điều phối quy trình khôi phục, thường bao gồm xác định user, gửi email và xử lý cập nhật credential. Cây cụ thể có thể khác theo phiên bản và tùy chỉnh.

Tên gọi rộng hơn “đổi mật khẩu” là có chủ đích: một flow có thể xử lý thêm những credential khác. Trước khi bind bản tùy chỉnh, phải xác định chính xác nó thay đổi mật khẩu, OTP hoặc trạng thái liên quan nào.

Một thao tác đặt mật khẩu trực tiếp trong Admin Console không phải phép kiểm tra cho đường Quên mật khẩu của người dùng.

## 4. Ba lớp cấu hình cần kiểm tra cùng nhau

Để một quy trình hoạt động đúng, cần xem ít nhất ba lớp:

| Lớp | Câu hỏi |
| --- | --- |
| Chọn flow | Binding, override hoặc cơ chế chọn flow đang trỏ tới alias nào? |
| Điều kiện cho phép và phụ thuộc | Đăng ký/quên mật khẩu đã bật chưa, email và provider có hoạt động không? |
| Hành vi bên trong | Các execution, requirement, điều kiện và required action có đáp ứng chính sách không? |

Ví dụ, “không thấy liên kết Đăng ký” có thể do User registration đang tắt, không phải do alias flow bị sai. “Không nhận được email khôi phục” có thể do cấu hình email hoặc thông tin tài khoản, không phải do Browser binding.

Cách kiểm tra này tránh việc sửa một lớp không liên quan chỉ để làm giao diện thay đổi.

## 5. Chuẩn bị các flow đích

Ví dụ dùng một realm thử nghiệm `training-lab` và các flow:

```text
browser-training-v1
registration-training-v1
reset-credentials-training-v1
```

Trước khi gắn:

1. Tạo các bản sao từ nguồn phù hợp hoặc chuẩn bị flow tùy chỉnh đã được kiểm thử.
2. Xác nhận từng flow là flow cấp cao nhất có thể dùng cho mục đích tương ứng.
3. Đọc lại cấu trúc, requirement, thứ tự và cấu hình các execution.
4. Xác định các phụ thuộc như IdP, chính sách credential, required actions và email.
5. Ghi lại các binding hiện tại để quay lui.

Không dùng một subflow con như thể nó là toàn bộ Browser flow. Cũng không gắn flow xác thực client vào Browser chỉ vì một ứng dụng cụ thể sẽ sử dụng nó: “client authentication” xác thực danh tính ứng dụng, còn Browser flow thường xác thực con người qua trình duyệt.

Một bảng chuẩn bị có thể như sau:

| Loại binding | Hiện tại | Dự kiến |
| --- | --- | --- |
| Browser | `browser` | `browser-training-v1` |
| Registration | `registration` | `registration-training-v1` |
| Reset credentials | `reset credentials` | `reset-credentials-training-v1` |

Các alias này chỉ là ví dụ. Khi làm thật, cần đọc tên đang có trong realm, không suy ra từ một tài liệu của môi trường khác.

## 6. Gắn bằng Admin Console

### 6.1. Xác nhận đúng realm

Trong Admin Console, chọn `training-lab`, rồi vào **Authentication** và danh sách **Flows**. Thay đổi trong realm này không tự đổi binding của một realm khác.

Nếu các tenant dùng những realm riêng, thao tác cần thực hiện và kiểm tra trong từng realm mục tiêu. Nếu nhiều tenant dùng chung realm, binding cấp realm có thể tác động đến nhiều tenant.

### 6.2. Gắn Browser flow

Mở flow `browser-training-v1`. Trong menu hành động, chọn **Bind flow**, chọn loại **Browser flow** và lưu.

Một số phiên bản có khu vực hoặc tab **Bindings** để chọn flow theo loại thay vì thực hiện từ màn hình chi tiết. Dù giao diện nằm ở đâu, kết quả cần đạt là:

```text
Browser flow = browser-training-v1
```

Sau khi lưu, mở lại khu vực cấu hình và kiểm tra giá trị. Không chỉ dựa vào thông báo thao tác thành công.

### 6.3. Gắn Registration flow

Thực hiện tương tự cho `registration-training-v1`, nhưng chọn loại **Registration flow**. Sau đó xác minh:

```text
Registration flow = registration-training-v1
```

Tiếp tục kiểm tra thiết lập self-registration của realm. Chỉ bật tính năng khi đó là phạm vi nghiệp vụ mong muốn; một bài thử nghiệm flow đăng ký nên diễn ra trên realm thử nghiệm có tài khoản và dữ liệu phù hợp.

### 6.4. Gắn Reset credentials flow

Mở `reset-credentials-training-v1`, chọn Bind flow và chọn **Reset credentials flow**. Xác minh:

```text
Reset credentials flow = reset-credentials-training-v1
```

Tài liệu Keycloak mô tả thao tác Bind flow cho Browser và Reset credentials, đồng thời giải thích việc đăng ký/quên mật khẩu sử dụng các flow tương ứng. Tên và vị trí nút cần đối chiếu đúng phiên bản giao diện. [Hướng dẫn authentication flows của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 6.5. Không đổi cả ba chỉ để thử một thay đổi

Ba binding có liên hệ về trải nghiệm nhưng là ba điểm cấu hình riêng. Nếu chỉ sửa cách đăng nhập, không cần thay Registration hoặc Reset credentials khi chúng không có thay đổi liên quan.

Ngược lại, nếu Browser mới đổi cách xác định username, cần kiểm tra tác động lên đường đăng ký và khôi phục. Một thay đổi có vẻ chỉ ở màn hình đăng nhập có thể làm các giả định của flow khác không còn phù hợp.

## 7. Xác định Browser flow có hiệu lực cho client

Binding cấp realm là mặc định quan trọng, nhưng chưa chắc là toàn bộ quyết định chọn flow.

### 7.1. Client override

Một client có thể có override cho các loại flow được Keycloak hỗ trợ. Nếu client `learning-web` vẫn trỏ Browser override tới `browser-legacy`, việc đổi Browser binding của realm sang `browser-training-v1` không có nghĩa client đó đã chuyển sang bản mới.

Khi chẩn đoán, ghi riêng:

```text
Realm Browser binding: browser-training-v1
Client đang thử: learning-web
Client Browser override: browser-legacy
```

Không giả định mọi loại binding đều có cùng khả năng override theo client. Đặc biệt, không suy ra rằng có Browser override thì chắc chắn có Registration và Reset credentials override ở cùng vị trí.

### 7.2. Các cơ chế chọn flow khác

Tùy phiên bản và tính năng, Client Policies hoặc những cơ chế được hỗ trợ có thể chọn flow theo ngữ cảnh. Khi tổ chức sử dụng chúng, cần kiểm tra điều kiện và flow được chọn trước khi kết luận binding không có hiệu lực.

Các đường brokering cũng có first login/post login flow riêng của IdP. Browser flow chuyển sang IdP không mặc nhiên có nghĩa mọi execution còn lại của nhánh form sẽ tiếp tục chạy sau khi IdP trả về.

### 7.3. Thử nghiệm giới hạn không áp dụng giống nhau cho cả ba binding

Client override phù hợp có thể giúp thử Browser flow trên một client pilot. Tuy nhiên, Registration và Reset credentials thường được quản lý qua điểm chọn của realm; không dựa vào một override không được hỗ trợ để cho rằng phạm vi đã bị giới hạn.

Nếu cần cách ly đầy đủ cả ba quy trình, một realm thử nghiệm riêng là lựa chọn dễ kiểm chứng. Với tenant chung realm, cần thiết kế điều kiện và phạm vi rõ ràng trong các cơ chế được hỗ trợ.

## 8. Gắn bằng Admin REST API

Các ví dụ dưới đây chỉ mô tả yêu cầu, không thực hiện thay đổi lên hệ thống thật. Danh tính gọi API phải có quyền quản trị realm phù hợp, và token quản trị phải được giữ trong backend hoặc công cụ vận hành.

### 8.1. Đọc cấu hình hiện tại

```http
GET /admin/realms/training-lab HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

Một phần phản hồi minh họa:

```json
{
  "realm": "training-lab",
  "browserFlow": "browser",
  "registrationFlow": "registration",
  "resetCredentialsFlow": "reset credentials"
}
```

Các field trong RealmRepresentation dùng để chọn flow gồm `browserFlow`, `registrationFlow` và `resetCredentialsFlow`. Dùng alias tồn tại trong realm cho các giá trị này; không thay bằng ID của execution hoặc một subflow tùy ý.

### 8.2. Cập nhật các binding cần thay

```http
PUT /admin/realms/training-lab HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

{
  "browserFlow": "browser-training-v1",
  "registrationFlow": "registration-training-v1",
  "resetCredentialsFlow": "reset-credentials-training-v1"
}
```

Nếu chỉ thay Browser binding, gửi thay đổi có chủ đích cho field đó thay vì mang theo một bản sao cấu hình realm cũ chứa nhiều field không liên quan.

API cập nhật realm và các thuộc tính flow được mô tả trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html). Mã phản hồi thành công và cơ chế phân quyền cần đối chiếu với bản đang triển khai.

### 8.3. Readback và thử hành vi

Sau khi cập nhật:

1. GET lại realm và so sánh ba giá trị với ý định.
2. Đọc lại danh sách flow nếu cần xác nhận alias và tài nguyên đích.
3. Kiểm tra các override hoặc chính sách chọn flow đang tác động đến client.
4. Thực hiện các yêu cầu mới từ ứng dụng để thử hành vi.

Một response thành công chưa chứng minh các quy trình đăng nhập, email hoặc required action đã hoạt động đầy đủ. Binding đúng là điều kiện cần; kiểm thử người dùng hoàn thành quy trình là bước xác minh tiếp theo.

### 8.4. Tránh ghi đè cấu hình của người khác

Khi nhiều người hoặc công cụ cùng quản lý realm, một file cấu hình cũ có thể ghi đè thay đổi mới. Hệ thống triển khai nên kiểm tra trạng thái hiện tại trước khi thay, giới hạn các field cập nhật và lưu lại giá trị trước/sau.

Nếu giá trị hiện tại khác kế hoạch đã xem xét, cần xác định nguồn thay đổi thay vì tự động ghi lại một snapshot cũ. Đây là kiểm soát cạnh tranh cấu hình, không phải chức năng riêng của một authentication flow.

## 9. Kiểm thử Browser binding

Dùng client thử nghiệm có cấu hình OIDC hợp lệ và bắt đầu đăng nhập theo cách thông thường từ ứng dụng.

Cần có ít nhất:

| Trường hợp | Điều cần quan sát |
| --- | --- |
| Không có SSO | Nhánh nhập credential và các bước bổ sung đúng dự kiến |
| Có SSO | Nhánh Cookie hoặc chính sách tái xác thực hoạt động đúng |
| Credential sai | Không hoàn tất xác thực chỉ vì còn một nhánh thành công không mong muốn |
| User chưa có yếu tố thứ hai | Bỏ qua, yêu cầu thiết lập hoặc từ chối theo đúng chính sách |
| Đăng nhập qua IdP | Kiểm tra flow broker liên quan và đường quay về |
| Client có override | Flow hiệu lực khớp cấu hình override được ghi nhận |

Không dùng một token API lấy từ trước khi đổi binding để xác minh Browser flow. Việc API chấp nhận token đó chủ yếu kiểm tra xác minh token, không chứng minh một luồng xác thực trình duyệt mới đã đi qua flow mới.

## 10. Kiểm thử Registration binding

### 10.1. Kiểm tra điều kiện

Xác nhận User registration đã bật trong môi trường thử nghiệm, thông tin hồ sơ cần nhập đã được cấu hình và các chính sách credential liên quan có thể đáp ứng.

Nếu cần gửi email xác minh, realm phải có cấu hình email hoạt động. Nếu required action yêu cầu thiết lập credential hoặc hoàn thiện hồ sơ, cần kiểm tra cả bước đó.

### 10.2. Thử từ trang đăng nhập và từ ứng dụng

Có hai cách phổ biến:

- Người dùng chọn liên kết Đăng ký trên màn hình đăng nhập.
- Ứng dụng yêu cầu mở màn hình đăng ký bằng `prompt=create` trong yêu cầu đăng nhập OIDC theo hướng dẫn Keycloak.

Ví dụ tham số bổ sung:

```text
prompt=create
```

Tham số này nằm trong một yêu cầu đăng nhập đầy đủ. Các yêu cầu như `client_id`, `redirect_uri`, `response_type`, `scope`, `state` và PKCE vẫn phải được xử lý theo cấu hình client và thư viện tích hợp. Không tạo một URL tối giản thiếu ngữ cảnh rồi coi lỗi trả về là lỗi của Registration binding.

### 10.3. Xác minh kết quả đầy đủ

Kiểm tra:

1. Các trường bắt buộc xuất hiện và được kiểm tra đúng.
2. Dữ liệu hợp lệ tạo ra đúng một tài khoản trong realm mục tiêu.
3. Dữ liệu trùng hoặc không hợp lệ không tạo tài khoản ngoài ý muốn.
4. Các required action và xác minh email cần thiết được hoàn tất.
5. Kết quả giao thức quay về đúng ứng dụng và được ứng dụng kiểm tra.

Thử cả trường hợp self-registration bị tắt để xác minh ứng dụng không dùng tham số mở trang đăng ký như một cách vượt qua chính sách realm.

Tạo tài khoản từ IdP vẫn cần kiểm thử riêng với first broker login. Tắt self-registration không tự mô tả toàn bộ chính sách tạo tài khoản qua mọi nguồn.

## 11. Kiểm thử Reset credentials binding

### 11.1. Các phụ thuộc cần có

| Phụ thuộc | Điều cần kiểm tra |
| --- | --- |
| Thiết lập Forgot password | Đường tự phục vụ khôi phục được cho phép theo chính sách realm |
| Email | Kết nối, người gửi, khả năng chuyển phát và địa chỉ công khai trong liên kết |
| Tài khoản | Có dữ liệu liên hệ và loại user phù hợp để thực hiện quy trình |
| Kho user liên kết | Provider có cho phép cập nhật credential không, hay phải chuyển sang nguồn quản lý khác |
| Required actions | Hành động như Update Password được bật và cấu hình đúng nếu flow cần dùng |
| Chính sách credential | Mật khẩu mới hoặc credential mới đáp ứng chính sách |

Một lỗi gửi email không nên được chữa bằng việc bỏ bước xác minh quyền kiểm soát tài khoản trong flow.

### 11.2. Bắt đầu từ đường được hỗ trợ

Người dùng có thể chọn Quên mật khẩu từ màn hình đăng nhập. Theo tài liệu Keycloak, ứng dụng OIDC cũng có thể dùng đường bắt đầu `forgot-credentials` tương ứng thay cho phần cuối `auth` của endpoint đăng nhập, cùng ngữ cảnh yêu cầu thích hợp.

Ví dụ đường endpoint:

```text
/realms/training-lab/protocol/openid-connect/forgot-credentials
```

Đây là đường tích hợp được mô tả cho Keycloak, không phải một endpoint chuẩn OIDC dùng giống nhau cho mọi nhà cung cấp. Không gọi thẳng các URL nội bộ dưới `login-actions` hoặc endpoint broker để bỏ qua việc tạo ngữ cảnh xác thực. [Hướng dẫn Keycloak về registration và reset credentials do client yêu cầu](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 11.3. Kiểm tra cả email link và tác động lên credential

Một bài thử đầy đủ gồm:

1. Bắt đầu quy trình khôi phục cho user thử nghiệm.
2. Nhận email trong hộp thư thử được kiểm soát.
3. Mở liên kết còn hiệu lực trong ngữ cảnh được hỗ trợ.
4. Hoàn tất việc cập nhật credential theo chính sách.
5. Kiểm tra mật khẩu/credential cũ và mới theo mục tiêu thay đổi.
6. Kiểm tra tác động lên OTP hoặc credential khác nếu flow có xử lý chúng.
7. Kiểm tra hệ thống có yêu cầu đăng nhập lại hay tiếp tục phiên như cấu hình dự kiến.

Không giả định mọi bản Keycloak và mọi cấu hình reset đều giữ nguyên MFA hoặc đều yêu cầu đăng nhập lại theo cùng cách. Cần đọc các execution và cấu hình email/reset của phiên bản thực tế.

### 11.4. Các trường hợp phủ định

- Liên kết đã hết hạn hoặc đã sử dụng không được dùng để cập nhật credential ngoài ý muốn.
- User không tồn tại hoặc dữ liệu không hợp lệ không được gây thay đổi cho tài khoản khác.
- Mật khẩu mới không đạt chính sách phải được xử lý đúng.
- User từ kho chỉ đọc không được âm thầm tạo một đường cập nhật ngoài chính sách nguồn.
- Hủy quy trình giữa chừng không được xem là đã hoàn tất reset.

Thông báo cho người dùng nên phù hợp chính sách chống dò tài khoản; log vận hành có thể cung cấp chi tiết cần thiết với quyền truy cập thích hợp. Không ghi liên kết khôi phục có token nhạy cảm vào báo cáo công khai.

## 12. Required actions là lớp liên quan nhưng không phải binding

Một user có thể được yêu cầu:

```text
VERIFY_EMAIL
UPDATE_PASSWORD
CONFIGURE_TOTP
```

Các required action có thể được kích hoạt sau những bước xác thực hoặc theo chính sách và tình trạng tài khoản. Chúng không phải tên thay thế cho Browser, Registration hay Reset credentials binding.

Ví dụ:

- Gửi một action email yêu cầu Update Password không tự chứng minh Reset credentials flow đang được chọn đúng.
- Tạo user thành công trong Registration flow chưa chắc đã hoàn tất mọi required action cần để người dùng vào ứng dụng.
- Browser flow thành công không có nghĩa người dùng được bỏ qua một required action còn bắt buộc.

Khi kiểm thử, cần xác định rõ đang đo “flow đã chọn đúng”, “credential đã đổi” hay “người dùng đã hoàn thành toàn bộ quy trình để vào ứng dụng”. Tài liệu Keycloak mô tả các required action và điều kiện chúng có thể được kích hoạt ngoài việc gán thủ công cho user. [Hướng dẫn required actions của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_required-actions).

## 13. Ảnh hưởng tới phiên hiện có và quy trình đang chạy

Đổi binding chủ yếu thay đổi việc chọn flow cho các yêu cầu xác thực tương ứng. Nó không tự làm hết hạn tất cả access token, không tự xóa mọi phiên SSO và không buộc tất cả user đã đăng nhập đi lại qua từng màn hình của bản mới.

Với yêu cầu cần mức xác thực mới cho phiên hiện có, phải thiết kế chính sách tái xác thực, mức xác thực hoặc thu hồi phiên theo phạm vi phù hợp.

Các quy trình đang chạy như một trang đăng nhập đã mở hoặc một email khôi phục đã gửi còn có trạng thái và thời hạn riêng. Khi chuyển flow, cần kiểm thử chúng theo đúng phiên bản; không mặc định mọi link đang tồn tại sẽ tiếp tục như cũ hoặc tự động chuyển sang cấu hình mới.

Một kế hoạch phát hành nên có:

```text
Yêu cầu mới sau thời điểm đổi binding
Yêu cầu xác thực đã bắt đầu trước đó
Email link đã phát hành nhưng chưa sử dụng
Phiên SSO còn hiệu lực
```

Đây là bốn nhóm có thể có hành vi khác nhau và cần quan sát riêng.

## 14. Triển khai, ghi nhận và quay lui

Lưu một bản ghi thay đổi ngắn:

```json
{
  "realm": "training-lab",
  "change": "FLOW_BINDINGS",
  "before": {
    "browserFlow": "browser",
    "registrationFlow": "registration",
    "resetCredentialsFlow": "reset credentials"
  },
  "after": {
    "browserFlow": "browser-training-v1",
    "registrationFlow": "registration-training-v1",
    "resetCredentialsFlow": "reset-credentials-training-v1"
  }
}
```

Đây là ví dụ bản ghi của quy trình quản lý cấu hình, không phải loại event bắt buộc do Keycloak tự tạo.

Quy trình đề xuất:

1. Ghi giá trị trước thay đổi và nơi đang override.
2. Kiểm thử các flow đích ở môi trường phù hợp.
3. Cập nhật đúng binding trong phạm vi cần thiết.
4. Readback cấu hình đã lưu.
5. Thực hiện đăng nhập, đăng ký và khôi phục từ ứng dụng theo phạm vi thay đổi.
6. Theo dõi lỗi tại từng quy trình và khả năng chuyển phát email.
7. Nếu cần quay lui, khôi phục binding/override đã thay đổi rồi kiểm thử lại.

Quay lui binding không đảo ngược các tài khoản đã tạo, mật khẩu đã đổi hoặc credential đã đăng ký trong thời gian bản mới hoạt động. Các thay đổi dữ liệu đó cần được xem xét riêng theo kết quả thực tế.

Không xóa flow cũ chỉ vì đã đổi binding thành công. Cần biết nó còn được tham chiếu ở đâu và giữ phương án quay lại trong giai đoạn theo dõi.

## 15. Bảng chẩn đoán nhanh

| Hiện tượng | Những điểm cần kiểm tra |
| --- | --- |
| Đã tạo flow nhưng đăng nhập không đổi | Browser binding và client override thực tế |
| Đã đổi Browser binding nhưng một client vẫn dùng giao diện cũ | Override, Client Policies, realm/issuer và cookie SSO |
| Không có nút Đăng ký | User registration, theme và đường đăng nhập đang dùng |
| Đăng ký dùng nhánh không mong muốn | Registration binding; phân biệt self-registration với broker user creation |
| Không có đường Quên mật khẩu | Thiết lập Forgot password và theme |
| Không nhận email reset | SMTP, địa chỉ email, flow gửi email và log chuyển phát |
| Reset còn hỏi username dù Browser đã hỏi trước | Ngữ cảnh user và cấu trúc Reset credentials flow |
| Reset làm thay đổi thêm OTP | Các execution/reset subflow và cấu hình của bản đang chạy |
| API báo thành công nhưng người dùng không hoàn tất | Binding chỉ là một lớp; kiểm tra executions, required actions và phụ thuộc |
| Rollback xong vẫn có vấn đề ở user đã thử | Tài khoản/credential đã bị thay đổi không tự quay lại theo binding |

## 16. Bài thực hành tổng hợp

Trong realm thử nghiệm, chuẩn bị ba bản flow tùy chỉnh và một client có OIDC login hoạt động.

1. Đọc ba binding hiện tại qua UI hoặc Admin REST và ghi lại.
2. Gắn các flow đích vào đúng Browser, Registration và Reset credentials binding.
3. Readback cả ba giá trị.
4. Thử đăng nhập mới không có SSO rồi thử lại với SSO.
5. Thử self-registration bằng tài khoản mới, bao gồm dữ liệu không hợp lệ.
6. Thử Quên mật khẩu qua email cho user nội bộ và loại user liên kết nếu nằm trong phạm vi.
7. Kiểm tra required actions và tác động lên credential.
8. Thử ít nhất một client có Browser override hoặc xác minh không có override.
9. Khôi phục các binding cũ rồi kiểm tra hành vi mới phát sinh sau khi quay lui.

Kết quả thực hành cần thể hiện được ba việc: flow nào được chọn, các phụ thuộc có cho phép quy trình chạy hay không và người dùng có hoàn thành hành vi nghiệp vụ mong muốn không. Chỉ khi kiểm tra đủ ba lớp này mới có thể đánh giá cấu hình binding đáp ứng mục tiêu của hệ thống.