# Service account gắn với client và danh tính máy

Một tác vụ chạy theo lịch, một dịch vụ đồng bộ hoặc một tiến trình xử lý nền thường cần gọi API mà không có người dùng đang đăng nhập. Nếu dùng tài khoản cá nhân cùng mật khẩu để thực hiện công việc đó, hệ thống sẽ khó phân biệt hành động của con người với hành động tự động và khó quản lý khi người sở hữu thay đổi.

Trong Keycloak, service account cung cấp một danh tính dành cho client thực hiện các luồng phù hợp, điển hình là OAuth 2.0 Client Credentials. Client chứng minh danh tính của mình với Keycloak, nhận access token mang quyền đã được cấp và dùng token để gọi API.

Bài học giải thích mối liên hệ giữa client, service account và danh tính máy; cách xác định quyền thực tế; cùng những yêu cầu khi vận hành. Các nguyên tắc áp dụng cho dịch vụ ở mọi ngôn ngữ và nền tảng.

## 1. Ba vai trò trong một luồng máy gọi máy

Ví dụ một tác vụ tổng hợp báo cáo hằng ngày cần đọc hóa đơn:

```mermaid
sequenceDiagram
    participant J as daily-report-job
    participant K as Keycloak
    participant A as billing-api
    J->>K: Xác thực client và xin token client_credentials
    K-->>J: Access token với quyền đã được giới hạn
    J->>A: Gọi API kèm Bearer access token
    A->>A: Xác minh token và kiểm tra quyền
    A-->>J: Dữ liệu trong phạm vi được phép
```

Trong ví dụ:

| Thành phần | Vai trò |
|---|---|
| `daily-report-job` | Workload sử dụng danh tính máy |
| Client của job trong Keycloak | Cấu hình cho phép Keycloak nhận diện và xác thực workload |
| Service account gắn với client | Chủ thể máy được cấp các role theo cấu hình |
| Keycloak | Authorization server phát hành token |
| `billing-api` | Resource server xác minh token và thực thi quyền |

Client dùng để xin token và API nhận token là hai vai trò khác nhau. Có thể có những cách tổ chức client khác nhau theo hệ thống, nhưng phải biết rõ client nào là bên gọi và token được cấp cho tài nguyên nào.

## 2. Client và service account liên hệ như thế nào?

Client trong Keycloak mô tả một ứng dụng hoặc thành phần tích hợp. Khi bật khả năng service account cho một client phù hợp, Keycloak quản lý một service-account user liên quan đến client đó để biểu diễn chủ thể và gán quyền.

Có thể hình dung:

```text
Client: daily-report-job
  ├─ Chính sách xác thực client
  ├─ Credential hoặc khóa xác thực
  ├─ Khả năng dùng service account
  ├─ Role scope và mapper liên quan
  └─ Service account
       └─ Các role được cấp cho danh tính máy
```

Service-account user là một đối tượng được Keycloak quản lý trong mô hình danh tính, không có nghĩa cần tạo một người dùng thông thường rồi đặt mật khẩu cho nó.

Trong giao diện hoặc dữ liệu quản trị, có thể gặp tên biểu diễn theo dạng `service-account-<client-id>`. Không dùng tên hiển thị đó làm hợp đồng định danh bất biến cho ứng dụng; đổi tên client hoặc thay đổi triển khai có thể ảnh hưởng cách biểu diễn.

### 2.1. Client ID không phải bí mật

Client ID là định danh mà Keycloak dùng để tra cấu hình. Biết client ID không đồng nghĩa đã được phép xin token.

Client cần chứng minh danh tính bằng cơ chế được cấu hình, chẳng hạn secret, chữ ký bằng khóa riêng hoặc cơ chế xác thực client khác mà phiên bản triển khai hỗ trợ.

Không nhúng credential của service account vào ứng dụng chạy trong trình duyệt, mã frontend hoặc gói phần mềm phát hành cho bên không tin cậy. Danh tính máy cần một môi trường có thể bảo vệ credential của nó.

### 2.2. Danh tính máy không đại diện cho một người dùng đang thao tác

Token của service account biểu diễn workload theo cấu hình, không mặc nhiên mang quyền của nhân viên đã yêu cầu công việc.

Ví dụ, một người dùng bấm “tạo báo cáo”, sau đó job chạy bằng `daily-report-job`. API nhận token máy sẽ thấy danh tính của job. Nếu nghiệp vụ cần biết ai yêu cầu hoặc cần giới hạn theo quyền người đó, phải thiết kế thêm cơ chế ủy quyền và ghi nhận ngữ cảnh phù hợp.

Không tin một header `user-id` tùy ý do bên gọi tự đặt để giả lập sự ủy quyền. Ngữ cảnh tác nhân và quyền thực hiện thay mặt người dùng cần được bảo vệ theo một hợp đồng riêng.

## 3. Khi nào nên dùng service account?

Những trường hợp phù hợp thường gồm:

- Job chạy theo lịch đọc hoặc cập nhật dữ liệu qua API.
- Dịch vụ đồng bộ dữ liệu giữa các hệ thống.
- Tiến trình xử lý hàng đợi cần gọi một dịch vụ khác.
- Tích hợp đối tác được cấp quyền máy rõ ràng.
- Công cụ vận hành tự động cần một tập quyền quản trị có giới hạn.

Cần cân nhắc luồng khác khi yêu cầu thực chất là:

| Nhu cầu | Điều cần làm rõ |
|---|---|
| Người dùng đăng nhập ứng dụng | Sử dụng luồng xác thực người dùng phù hợp |
| Dịch vụ gọi thay mặt một người | Thiết kế quyền được ủy quyền và ngữ cảnh người dùng |
| Truy cập hạ tầng ngoài phạm vi API OAuth | Hệ thống đích có cơ chế danh tính và quyền riêng nào? |
| Truy cập từ thiết bị không bảo vệ được credential | Mô hình phân phối credential và mức tin cậy có phù hợp không? |

Một token Keycloak không tự được mọi cơ sở dữ liệu, máy chủ hay API bên ngoài chấp nhận. Resource server phải hỗ trợ và được cấu hình tin cậy token đó.

## 4. Client Credentials vận hành ra sao?

Workload gọi token endpoint của realm, xác thực client và yêu cầu grant `client_credentials`.

Ví dụ thông điệp HTTP rút gọn khi dùng client secret với HTTP Basic:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.corp.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <gia-tri-credential-client-da-ma-hoa-bieu-dien-base64>

grant_type=client_credentials
```

Đây là ví dụ cấu trúc, không chứa credential thật và không phải yêu cầu có thể dùng nguyên trạng.

Base64 trong Basic Authentication chỉ là cách biểu diễn, không phải mã hóa bảo mật. Kết nối HTTPS cùng việc không ghi lộ Authorization header là những điều kiện thiết yếu.

Keycloak kiểm tra client và cấu hình grant, sau đó phát hành token nếu yêu cầu hợp lệ. Phản hồi có thể có dạng:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

Con số 300 chỉ minh họa. Thời hạn và các trường trả về phụ thuộc cấu hình.

### 4.1. Không dựa vào phiên SSO trình duyệt

Luồng này không yêu cầu người dùng mở trình duyệt, đăng nhập bằng username hoặc nhập MFA tại thời điểm job xin token. Client thực hiện xác thực bằng credential của chính nó.

Điều đó không có nghĩa danh tính máy có mức bảo đảm vô hạn. Mức tin cậy phụ thuộc cách cấp, lưu, sử dụng và xoay credential; nơi workload chạy; cùng quyền mà nó được cấp.

### 4.2. Cách lấy token mới

Trong cấu hình thông dụng, workload sử dụng access token rồi xin token mới bằng client authentication khi cần. Không thiết kế dựa trên giả định rằng mọi token response của client credentials đều có refresh token.

Một số khả năng liên quan đến refresh token hoặc session có thể phụ thuộc phiên bản và cấu hình Keycloak. Chỉ sử dụng khi đã có hợp đồng và kiểm thử cụ thể.

Workload nên tái sử dụng access token còn hợp lệ trong phạm vi an toàn thay vì xin token cho mọi API request. Đồng thời cần làm mới trước khi hết hạn với khoảng dự phòng hợp lý và phối hợp giữa các tiến trình để tránh mọi instance cùng xin token vào một thời điểm.

## 5. Xác thực client và phân quyền là hai quyết định riêng

Một client có credential hợp lệ có thể được xác thực thành công nhưng vẫn không được phép thực hiện thao tác trên API.

```text
Client authentication:
  Đây có đúng là daily-report-job không?

Authorization:
  daily-report-job có được đọc hóa đơn của phạm vi này không?
```

Tạo secret hoặc bật service account không tự cấp quyền nghiệp vụ. Cần gán role phù hợp và giới hạn những role có thể xuất hiện trong token.

### 5.1. Role của service account và role scope

Trong Keycloak, quyền role có thể được phát hành cho service account chịu sự chi phối của cả role đã gán cho service account và role scope của client, bao gồm các cấu hình liên quan như client scope và composite role.

Một mô hình suy nghĩ hữu ích là:

```text
Role có thể xuất hiện
  = Role mà service account thực sự có
    ∩ Role mà phạm vi phát hành của client cho phép
```

Đây là mô hình khái niệm; cần tính đến composite role và cấu hình mapper thực tế. Sau khi cấu hình, token phát hành là bằng chứng cần kiểm tra.

Tùy chọn như Full Scope Allowed có thể làm phạm vi role được đưa vào token rộng hơn mong đợi. Không coi việc tắt hoặc bật một tùy chọn là thay thế cho kiểm tra tập role hiệu lực.

### 5.2. Ví dụ quyền tối thiểu

Job báo cáo chỉ cần:

```text
Resource: billing-api
Role:     invoice-read
```

Nó không cần:

```text
invoice-delete
payment-approve
Quản trị realm hoặc người dùng
```

Không cấp `realm-admin` hoặc một tập quyền quản trị lớn để xử lý lỗi 403 của API nghiệp vụ. Trước hết xác định API thực sự yêu cầu gì, role có trong token không và audience có đúng không.

### 5.3. OAuth scope không tự biến thành quyền

Một workload gửi `scope=billing.read` không có nghĩa được tự cấp quyền đọc. Scope phải có ý nghĩa trong cấu hình authorization server và chính sách của resource server.

Role, client scope và chuỗi `scope` trong token là các khái niệm liên quan nhưng không đồng nhất. Cần định nghĩa rõ API dùng role, scope hay một kết hợp nào để quyết định truy cập.

## 6. Audience: token được cấp để gọi API nào?

Token hợp lệ do Keycloak phát hành chưa chắc hợp lệ cho mọi API cùng tin realm đó. Resource server phải xác minh audience phù hợp với chính nó.

Ví dụ token của `daily-report-job` được thiết kế để gọi `billing-api`:

```json
{
  "iss": "https://sso.corp.example/realms/workforce",
  "sub": "service-account-subject-example",
  "aud": "billing-api",
  "azp": "daily-report-job",
  "preferred_username": "service-account-daily-report-job",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-read"]
    }
  }
}
```

Đây là tập claim minh họa đã lược bỏ thời gian hiệu lực và nhiều trường khác. Không giả định mọi token mặc định có cùng cấu trúc hoặc audience; cần cấu hình mapper cùng phạm vi phù hợp.

Trong ví dụ:

- `iss` xác định realm phát hành.
- `sub` nhận diện chủ thể theo hợp đồng danh tính.
- `aud` chỉ ra tài nguyên dự kiến nhận token.
- `azp`, khi được phát hành theo cấu hình này, cho biết client liên quan đến token.
- `preferred_username` là tên biểu diễn, không phải cơ sở duy nhất để quyết định đây là một danh tính máy được phép.
- `resource_access` chứa role theo cấu trúc Keycloak đã chọn cho tích hợp.

Không dùng `azp` thay cho kiểm tra audience. Một API cũng không được tự nhận token chỉ vì chữ ký hợp lệ và tên client quen thuộc.

### 6.1. Nếu API chỉ cho phép một số workload

API có thể cần kiểm tra thêm bên gọi thuộc danh sách được phép, ngoài role nghiệp vụ. Sử dụng định danh hoặc claim đã được phát hành và xác minh theo hợp đồng, với phạm vi issuer rõ ràng.

Không nhận diện service account chỉ bằng tiền tố chuỗi `service-account-` trong một tên hiển thị. Cũng không cho bên gọi truyền client ID trong header rồi coi đó là bằng chứng đã xác thực.

## 7. Resource server phải kiểm tra những gì?

Một API nhận access token cần sử dụng cơ chế xác minh phù hợp, thông thường bằng thư viện chuẩn được duy trì hoặc thành phần xác thực đã được cấu hình rõ ràng.

Các điều kiện cần kiểm tra gồm:

1. Token thuộc đúng loại và định dạng mà API chấp nhận.
2. Chữ ký hoặc kết quả xác minh token đáp ứng cơ chế tin cậy.
3. Issuer đúng với realm được cho phép.
4. Thời gian hiệu lực hợp lệ, với sai lệch đồng hồ được kiểm soát.
5. Audience có API đích.
6. Role hoặc scope đủ cho thao tác.
7. Ràng buộc tài nguyên, tenant và dữ liệu nghiệp vụ được áp dụng.

Không dùng ID token thay access token cho API chỉ vì cả hai đều có chữ ký. Trong client credentials, mục tiêu là token cấp quyền truy cập tài nguyên, không phải một phiên đăng nhập người dùng trong trình duyệt.

### 7.1. Role không thay thế kiểm tra tenant

Một service account có `invoice-read` có thể vẫn chỉ được đọc hóa đơn của một tenant. Nếu API dùng tenant ID trong URL hoặc payload, nó phải kiểm tra rằng danh tính máy được phép truy cập tenant đó.

Việc tạo client riêng cho từng tenant có thể giúp phân tách danh tính và vòng đời credential, nhưng API vẫn phải áp dụng ràng buộc tài nguyên. Client riêng không tự làm bộ lọc dữ liệu trong API trở nên đúng.

## 8. Các cách xác thực client

Keycloak có thể hỗ trợ nhiều cơ chế client authentication tùy phiên bản và cấu hình triển khai.

| Cách | Điều workload phải bảo vệ | Điểm cần chú ý |
|---|---|---|
| Client secret | Secret dùng chung với authorization server | Dễ triển khai, cần cấp phát, lưu và xoay an toàn |
| Chữ ký bằng khóa riêng, chẳng hạn private key JWT khi được hỗ trợ | Khóa riêng của client | Cần quản lý khóa công khai, thời hạn assertion, audience và chống replay phù hợp |
| Cơ chế dựa trên chứng thư hoặc mTLS khi được hỗ trợ | Khóa riêng và chứng thư tương ứng | Cần PKI, đường TLS cùng cấu hình hai bên chính xác |

Dùng khóa riêng thay secret dùng chung vẫn cần bảo vệ credential. Không gọi một thiết kế là không có bí mật chỉ vì bí mật là private key thay vì một chuỗi password.

### 8.1. Client authentication và ràng buộc token không đồng nhất

Một client dùng mTLS để xin token chưa tự chứng minh access token chỉ có thể được sử dụng bởi đúng client đó ở mọi API. Nếu yêu cầu sender-constrained token, phải cấu hình cùng kiểm tra cơ chế ràng buộc token phù hợp ở cả bên phát hành và resource server.

Với Bearer token thông thường, bên giữ token có thể sử dụng nó trong phạm vi token còn hợp lệ. Vì vậy, bảo vệ access token quan trọng không kém bảo vệ credential xin token.

## 9. Phân chia danh tính máy để dễ kiểm soát

Không nên dùng một client chung cho mọi job và mọi môi trường. Khi nhiều workload chia sẻ cùng credential, hệ thống khó xác định bên nào gây lỗi và việc xoay hoặc thu hồi có thể ảnh hưởng đến tất cả.

Một cách phân chia có thể là:

```text
daily-report-job-dev
 daily-report-job-staging
 daily-report-job-prod
 inventory-sync-prod
 partner-fulfillment-prod
```

Tên chỉ minh họa; khoảng trắng đầu dòng không phải một phần của client ID. Quy tắc đặt tên thực tế cần rõ ràng và nhất quán.

Mỗi danh tính nên có:

- Chủ sở hữu nghiệp vụ và kỹ thuật.
- Mục đích sử dụng.
- Môi trường và phạm vi dữ liệu.
- Các API được phép gọi.
- Role cùng scope được phê duyệt.
- Nơi workload chạy và cơ chế cấp credential.
- Lịch rà soát cùng quy trình thu hồi.

Không cần tạo một client mới cho mỗi lần job chạy nếu chúng có cùng ranh giới tin cậy và quyền. Chọn đơn vị danh tính theo nhu cầu phân tách quyền, sở hữu và ứng cứu sự cố.

## 10. Quy trình cấu hình một service account

### Bước 1: Xác định API và quyền cần thiết

Viết yêu cầu cụ thể, ví dụ:

> Job báo cáo sản xuất chỉ được đọc dữ liệu hóa đơn thuộc phạm vi đã cấp để tạo báo cáo hằng ngày.

Từ yêu cầu này, xác định audience, role, tenant và giới hạn dữ liệu. Đừng bắt đầu bằng việc tạo một client có quyền rộng rồi mới thu hẹp khi có sự cố.

### Bước 2: Tạo client có thể xác thực an toàn

Trong realm phù hợp, cấu hình client theo khả năng OAuth/OIDC cần dùng, bật client authentication và khả năng service account theo giao diện phiên bản triển khai.

Chỉ bật các flow phục vụ nhu cầu thực tế. Một job máy gọi máy thường không cần các flow đăng nhập trình duyệt chỉ để xin token client credentials.

### Bước 3: Gán quyền cho service account

Gán đúng các role nghiệp vụ. Kiểm tra composite role và role scope để tập quyền hiệu lực không rộng hơn ý định.

Với công cụ tự động gọi Keycloak Admin REST API, lựa chọn quyền quản trị theo từng thao tác cần thực hiện. Một service account phục vụ quản trị cũng cần nguyên tắc quyền tối thiểu như service account gọi API nghiệp vụ.

### Bước 4: Cấu hình audience và claim cần thiết

Bảo đảm token hướng tới API đích và chỉ chứa dữ liệu cần dùng. Nếu có tenant, định danh tích hợp hoặc ràng buộc khác, xác định nguồn cùng quyền sửa của chúng.

Không phát hành credential, bí mật nội bộ hoặc dữ liệu cá nhân không cần thiết trong token.

### Bước 5: Cấp credential qua cơ chế quản lý bí mật

Credential được đưa đến workload qua secret manager, kho khóa hoặc cơ chế nền tảng phù hợp. Hạn chế quyền đọc, tránh để xuất hiện trong mã nguồn, lịch sử shell, log build hoặc ảnh container.

Workload cần có khả năng nhận credential mới theo quy trình vận hành đã định, không phụ thuộc vào việc sửa thủ công nhiều nơi khó kiểm soát.

### Bước 6: Xin token và gọi API thử nghiệm

Xác nhận cả hai kết quả:

```text
Token endpoint chấp nhận đúng client
API chỉ chấp nhận đúng quyền và phạm vi tài nguyên
```

Một token response thành công chưa chứng minh API được bảo vệ đúng. Một API trả dữ liệu thành công cũng chưa đủ nếu thử nghiệm chưa có các trường hợp bị từ chối.

## 11. Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả mong đợi |
|---|---|
| Credential đúng, quyền và audience đúng | Nhận token và thực hiện được thao tác đã cấp |
| Secret hoặc chữ ký client sai | Không xin được token |
| Client hoặc service-account capability bị vô hiệu hóa | Không tiếp tục cấp token theo luồng không còn được cho phép |
| Token thiếu role | API từ chối thao tác cần role đó |
| Token có audience khác | API từ chối dù issuer và chữ ký hợp lệ |
| Token hết hạn hoặc issuer sai | API từ chối |
| Token được phát trước khi gỡ role | Hành vi phù hợp chính sách chấp nhận token cũ đã xác định |
| Gọi tài nguyên tenant khác | API từ chối nếu không được cấp quyền |
| Credential mới sau xoay | Workload hoạt động với cấu hình mới |
| Credential cũ sau khi hết giai đoạn chuyển tiếp | Không xin được token mới |
| Nhiều instance đồng thời làm mới token | Không gây đợt xin token quá tải hoặc lỗi phối hợp |

Kiểm tra cả log và dấu vết kiểm toán để xác nhận hành động được ghi dưới đúng danh tính máy. Không dùng một tài khoản thử nghiệm có quyền quản trị quá rộng vì nó sẽ che lỗi role scope và kiểm tra quyền.

## 12. Vòng đời credential và thu hồi

Credential của máy cần được quản lý xuyên suốt vòng đời:

```text
Yêu cầu danh tính
→ Phê duyệt quyền
→ Cấp credential
→ Triển khai workload
→ Giám sát
→ Xoay và rà soát
→ Thu hồi khi không còn dùng
```

### 12.1. Xoay credential

Cơ chế giữ đồng thời credential cũ và mới phụ thuộc phiên bản cùng phương thức xác thực. Không giả định mọi client đều có hai secret hoạt động sẵn hoặc mọi thay đổi khóa công khai được nạp ngay.

Một kế hoạch xoay cần chỉ rõ thứ tự cập nhật, khả năng quay lui, cách kiểm tra các instance workload và thời điểm credential cũ bị từ chối. Với khóa bất đối xứng, còn cần quản lý công bố khóa mới và các cache khóa liên quan.

### 12.2. Credential bị thu hồi không tự xóa mọi access token đã phát hành

Nếu access token tự chứa vẫn còn hạn và API chỉ xác minh cục bộ, API có thể tiếp tục chấp nhận nó theo các kiểm tra hiện có. Đổi secret hoặc chặn xin token mới không làm nội dung token cũ tự thay đổi.

Vì vậy, thiết kế ứng cứu cần phân biệt:

- Ngăn workload xin token mới.
- Giới hạn hoặc thu hồi quyền của token đã phát hành theo cơ chế hệ thống hỗ trợ.
- Vô hiệu hóa đường truy cập workload bị xâm phạm.
- Kiểm tra hành động đã xảy ra trong cửa sổ ảnh hưởng.

Với thao tác nhạy cảm, thời hạn token và cơ chế đánh giá quyền hoặc trạng thái hiện hành tại API phải đáp ứng mục tiêu thu hồi. Không coi logout trình duyệt là biện pháp chung cho danh tính máy.

## 13. Giám sát và kiểm toán danh tính máy

Nên theo dõi:

- Lần xin token thành công và thất bại theo client, qua những dữ liệu quan sát được hệ thống cung cấp.
- Tăng đột biến tốc độ xin token hoặc lỗi client authentication.
- API được gọi, thao tác, tài nguyên và kết quả dưới danh tính máy.
- Sử dụng từ vị trí hoặc workload ngoài phạm vi dự kiến nếu hạ tầng có đủ bằng chứng.
- Credential lâu không xoay, client không còn chủ sở hữu hoặc quyền không còn cần thiết.

Không log secret, private key hoặc toàn bộ access token. Khi cần tương quan, dùng mã request, định danh principal đã xác minh và thông tin giới hạn theo chính sách dữ liệu.

### 13.1. Chứng minh hành động thuộc về workload nào

Nếu nhiều dịch vụ dùng chung một client, log chỉ có thể cho thấy danh tính chung đó. Nó không tự chứng minh một instance cụ thể là bên thực hiện.

Khi cần truy vết chi tiết, kết hợp danh tính máy với thông tin workload được nền tảng bảo vệ và mã tương quan của tác vụ. Không dựa vào một chuỗi tên máy tự khai báo để làm bằng chứng duy nhất.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả |
|---|---|
| Dùng tài khoản cá nhân làm tài khoản máy | Quyền và vòng đời gắn sai với nhân sự |
| Dùng một client cho mọi môi trường | Credential thử nghiệm có thể ảnh hưởng sản xuất |
| Chỉ gán role nhưng không kiểm tra role scope | Token không có quyền như mong đợi hoặc có tập quyền quá rộng |
| Tin mọi token đúng chữ ký | Token cấp cho API khác có thể bị chấp nhận nhầm |
| Nhận diện máy bằng tên hiển thị | Tên có thể thay đổi hoặc không phải thuộc tính bảo mật phù hợp |
| Cấp quyền quản trị để sửa lỗi truy cập | Workload có thể thực hiện thao tác ngoài mục đích |
| Xin token cho mỗi API request | Tăng phụ thuộc và tải không cần thiết lên Keycloak |
| Giữ token quá lâu để giảm tải | Kéo dài cửa sổ sử dụng khi token bị lộ hoặc quyền thay đổi |
| Đổi secret rồi cho rằng mọi truy cập cũ đã dừng | Access token còn hạn có thể vẫn được API chấp nhận |
| Đặt secret trong frontend hoặc log | Bên không được phép có thể giả danh client |

## 15. Tình huống thực tế

Một job báo cáo ban đầu dùng tài khoản của trưởng nhóm kế toán để gọi API. Khi người này chuyển bộ phận, mật khẩu được đổi và job ngừng chạy. Kiểm toán cũng không phân biệt được yêu cầu do người đó thực hiện với yêu cầu của job.

Nhóm hệ thống tạo client `daily-report-job` cùng service account trong realm sản xuất. Service account chỉ có role `invoice-read` cho `billing-api`; token có audience phù hợp. Credential được cấp đến workload qua cơ chế bí mật của nền tảng.

API xác minh issuer, thời hạn, audience và quyền, đồng thời giới hạn dữ liệu theo phạm vi nghiệp vụ đã cấp. Job tái sử dụng token còn hiệu lực và xin token mới theo lịch phù hợp.

Khi kiểm thử, token thiếu role và token dành cho API khác đều bị từ chối. Nhóm vận hành thử xoay credential, xác nhận credential cũ không xin được token mới sau giai đoạn chuyển tiếp và ghi rõ chính sách đối với access token đã phát hành.

Kết quả là job có danh tính cùng vòng đời riêng, quyền tối thiểu và dấu vết kiểm toán có thể giải thích được mà không phụ thuộc tài khoản cá nhân.

## 16. Tiêu chí hoàn thành

Một service account được thiết kế đúng cần có:

- Client cùng chủ sở hữu và mục đích sử dụng rõ ràng.
- Credential được bảo vệ trong môi trường workload phù hợp.
- Role service account và phạm vi phát hành được giới hạn theo nhu cầu.
- Audience cùng claim phù hợp API đích.
- API xác minh token và kiểm tra cả quyền lẫn phạm vi tài nguyên.
- Kiểm thử trường hợp được phép và phải bị từ chối.
- Quy trình xoay, giám sát và thu hồi đã được xác minh.
- Hiểu rõ sự khác nhau giữa chặn cấp token mới và chặn token cũ.

Danh tính máy giúp Keycloak quản lý truy cập tự động theo cùng những nguyên tắc cốt lõi của quản lý danh tính: biết ai đang hành động, vì mục đích gì, có quyền đến đâu và quyền đó được thu hồi như thế nào.