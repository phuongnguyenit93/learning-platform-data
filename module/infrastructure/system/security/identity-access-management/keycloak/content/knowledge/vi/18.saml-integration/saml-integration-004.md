# NameID cùng ánh xạ thuộc tính

Một tích hợp SAML có thể đăng nhập thành công nhưng vẫn nhận sai tài khoản hoặc cấp sai quyền nếu hai bên không thống nhất cách nhận diện người dùng. NameID trả lời câu hỏi chủ thể đang được xác thực là ai trong ngữ cảnh tích hợp. Các thuộc tính SAML bổ sung thông tin như họ tên, email, mã nhân sự hoặc quyền mà ứng dụng được phép nhận.

Trong bài này, luồng chính là Keycloak đóng vai trò Identity Provider, viết tắt IdP, và ứng dụng đóng vai trò Service Provider, viết tắt SP. Cuối bài sẽ phân biệt với trường hợp Keycloak nhận SAML từ một IdP bên ngoài. Nội dung áp dụng độc lập với ngôn ngữ hoặc framework triển khai ứng dụng.

## 1. Phân biệt định danh chủ thể và thuộc tính hồ sơ

Một assertion SAML thường có các phần mang ý nghĩa khác nhau:

| Thành phần | Mục đích |
|---|---|
| `Issuer` | Xác định bên phát hành assertion |
| `Subject/NameID` | Biểu diễn định danh chủ thể theo format và phạm vi đã thống nhất |
| `SubjectConfirmation` | Đặt các điều kiện liên quan đến cách assertion được trình bày cho bên nhận |
| `Conditions` | Giới hạn hiệu lực, ví dụ thời gian và audience |
| `AuthnStatement` | Mô tả sự kiện xác thực |
| `AttributeStatement` | Chứa các thuộc tính được cấp cho SP |

Một địa chỉ email có thể xuất hiện trong `NameID`, trong một `Attribute`, hoặc ở cả hai vị trí. Việc cùng chứa một chuỗi không làm hai thành phần có cùng vai trò.

Ví dụ:

```text
NameID:       p_7m9K2vQx
Email:        mai.nguyen@corp.example
Display name: Nguyễn Thị Mai
Department:   finance
```

Trong thiết kế này, SP dùng một định danh opaque để liên kết tài khoản, còn email dùng cho liên lạc hoặc hiển thị. Khi email thay đổi, tài khoản ứng dụng không cần đổi chủ thể.

Ngược lại, nếu SP dùng email làm khóa tài khoản, thay đổi email sẽ trở thành một sự kiện di chuyển danh tính cần được xử lý có chủ đích.

## 2. NameID có cả giá trị lẫn format

Một NameID không chỉ là nội dung văn bản. Thuộc tính `Format` cho SP biết cách hiểu định danh đó; các qualifier có thể bổ sung phạm vi theo hợp đồng tích hợp.

Các format thường gặp:

| Format | URI | Ý nghĩa và lưu ý |
|---|---|---|
| Unspecified | `urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified` | Không quy định ngữ nghĩa chi tiết; hai bên phải tự thống nhất nội dung |
| Email address | `urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress` | Giá trị biểu diễn địa chỉ email; không tự chứng minh hộp thư đã được xác minh |
| Persistent | `urn:oasis:names:tc:SAML:2.0:nameid-format:persistent` | Phù hợp cho định danh bền vững trong phạm vi quan hệ đã thiết kế |
| Transient | `urn:oasis:names:tc:SAML:2.0:nameid-format:transient` | Định danh tạm thời; không phù hợp làm khóa tài khoản ổn định qua nhiều lần đăng nhập |

Các URI chứa `SAML:1.1` ở hai dòng đầu vẫn có thể xuất hiện trong tích hợp SAML 2.0. Không tự thay mọi URI thành `SAML:2.0` chỉ để trông đồng nhất.

### 2.1. Format không tự tạo tính chất cho dữ liệu

Đặt format là persistent trong khi giá trị lấy từ một username có thể đổi chưa đảm bảo định danh bền vững theo nhu cầu ứng dụng.

Tương tự, gắn format emailAddress lên một chuỗi tùy ý không làm chuỗi đó trở thành email hợp lệ. Tên format, nguồn giá trị và vòng đời dữ liệu phải phù hợp với nhau.

Với format persistent, cần kiểm chứng tính ổn định khi đăng nhập lại, đổi hồ sơ và thay đổi hệ thống. Nếu yêu cầu định danh khác nhau cho từng SP nhằm hạn chế liên kết chéo người dùng, phải kiểm tra giá trị thực tế giữa các client; không suy ra đặc tính đó chỉ từ việc đã chọn một nhãn format.

### 2.2. Transient dành cho nhu cầu không cần liên kết lâu dài

Một SP chỉ cần biết người truy cập đã được xác thực trong lần tương tác hiện tại có thể chấp nhận transient. Nhưng nếu SP tự tạo tài khoản nội bộ bằng NameID, format này có thể khiến mỗi lần đăng nhập xuất hiện như một người mới.

Nếu SP vẫn cần một khóa liên kết lâu dài trong thuộc tính riêng, phải đánh giá lại mục tiêu riêng tư của việc dùng transient. Một thuộc tính định danh ổn định được gửi kèm vẫn có thể cho phép liên kết các lần đăng nhập.

## 3. Chọn khóa liên kết tài khoản tại SP

Một giá trị NameID chỉ có ý nghĩa trong ngữ cảnh của bên phát hành và quan hệ tích hợp. Hai IdP khác nhau có thể phát hành cùng một chuỗi cho hai người khác nhau.

Về mặt thiết kế, SP cần quản lý khóa liên kết với phạm vi thích hợp, chẳng hạn:

```text
IdP đã được tin cậy
+ Quan hệ SP / client
+ NameID format
+ NameID value
+ Qualifier liên quan nếu hợp đồng sử dụng chúng
```

Không phải mọi cơ sở dữ liệu đều cần lưu các phần trên thành từng cột. Điều quan trọng là hệ thống không vô tình coi một chuỗi giống nhau từ nguồn khác là cùng người.

### 3.1. Username và email là lựa chọn dễ hiểu nhưng có rủi ro vòng đời

Ví dụ một người có email:

```text
ban đầu: mai.tran@corp.example
sau đó:  mai.nguyen@corp.example
```

Nếu SP dùng email làm khóa nhưng không có quy trình cập nhật liên kết, người này có thể nhận một tài khoản mới và không thấy dữ liệu cũ. Nguy hiểm hơn, khi email cũ được cấp lại cho nhân viên khác, tài khoản mới có thể bị gắn vào hồ sơ của chủ cũ.

Với username, các rủi ro tương tự xuất hiện khi đổi tên, gộp miền hoặc tái sử dụng tài khoản.

Nếu SP bắt buộc dùng email làm NameID, cần thỏa thuận rõ:

- Ai có quyền sửa email ở nguồn.
- Email có được xác minh theo quy trình nào.
- Có cho tái sử dụng địa chỉ hay không.
- Cách chuyển liên kết khi email đổi.
- Cách xử lý giá trị trùng hoặc thiếu.

### 3.2. ID nội bộ cũng có vòng đời

Một ID do Keycloak quản lý có thể ổn định trong khi tài khoản tồn tại, nhưng việc xóa rồi tạo lại người dùng hoặc di chuyển realm có thể ảnh hưởng đến danh tính mà SP nhận.

Không coi một UUID bất kỳ là cam kết vĩnh viễn. Cần hiểu nó được sinh ở đâu, có được giữ khi di chuyển không và chuyện gì xảy ra khi đối tượng nguồn bị xóa rồi tạo lại.

Nếu tổ chức dùng mã nhân sự làm định danh, kiểm tra tính duy nhất, quyền sửa và chính sách tái sử dụng mã. Việc một thuộc tính có tên `employeeId` không tự đảm bảo nó thích hợp làm khóa bảo mật.

## 4. NameIDPolicy trong yêu cầu đăng nhập

Trong luồng SP khởi tạo đăng nhập, `AuthnRequest` có thể chứa `NameIDPolicy` để thể hiện format mà SP yêu cầu cùng các thông tin liên quan.

Ví dụ rút gọn:

```xml
<samlp:NameIDPolicy
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
    AllowCreate="true" />
```

Đây là một phần của request, không phải tài liệu XML hoàn chỉnh để gửi trực tiếp.

`AllowCreate` không có nghĩa cho phép tùy ý tạo tài khoản người dùng trong Keycloak hoặc tự đăng ký vào SP. Nó liên quan đến việc thiết lập định danh theo chính sách NameID trong ngữ cảnh giao thức.

### 4.1. Cấu hình client và yêu cầu của SP cần thống nhất

Keycloak có cấu hình format NameID ở SAML client và có thể có tùy chọn buộc sử dụng format theo cấu hình client. Tên hiển thị và hành vi chi tiết cần được kiểm tra trên phiên bản triển khai.

Cần xác nhận:

1. SP thực sự gửi format nào trong request.
2. Client Keycloak được cấu hình format nào.
3. Có chính sách buộc format hay chấp nhận yêu cầu từ SP không.
4. Response thực tế phát hành format và giá trị nào.
5. SP có chấp nhận và liên kết đúng tài khoản không.

Không âm thầm đổi sang format khác ở một phía rồi cho rằng SP sẽ tự hiểu. Nếu yêu cầu không được hỗ trợ, cần xử lý lỗi tương thích thay vì tạo một định danh mới thiếu hợp đồng.

Đối với IdP-initiated SSO, không có cùng một `AuthnRequest` từ SP để dựa vào. Vì vậy, cần kiểm thử luồng này riêng nếu hệ thống hỗ trợ.

## 5. Ánh xạ thuộc tính trong Keycloak

Trong vai trò IdP, Keycloak sử dụng SAML protocol mapper để chuyển dữ liệu đã có trong mô hình người dùng và quyền của Keycloak thành nội dung assertion.

```mermaid
flowchart LR
    S[LDAP, IdP bên ngoài hoặc dữ liệu cục bộ] -->|Import hoặc cập nhật theo cơ chế nguồn| U[Hồ sơ và quyền trong Keycloak]
    U -->|SAML protocol mapper| X[NameID và AttributeStatement theo cấu hình]
    X -->|SP xác minh assertion| P[Hồ sơ và quyền ứng dụng]
```

Nếu dữ liệu đến từ LDAP, có ít nhất hai quyết định ánh xạ khác nhau:

```text
Thuộc tính LDAP
  → LDAP federation mapper
  → Thuộc tính người dùng trong Keycloak
  → SAML protocol mapper
  → Thuộc tính mà SP nhận
```

Tạo một mapper LDAP chưa tự làm thuộc tính đó xuất hiện trong assertion. Tạo một SAML mapper cũng chưa đảm bảo dữ liệu nguồn đã được nhập hoặc cập nhật đúng.

### 5.1. Thuộc tính chuẩn và thuộc tính tùy chỉnh

Ví dụ:

| Dữ liệu trong Keycloak | Ý nghĩa | Thuộc tính SAML minh họa |
|---|---|---|
| Thuộc tính hồ sơ `firstName` | Tên hoặc phần tên theo mô hình đã chọn | `urn:corp:iam:given-name` |
| Thuộc tính hồ sơ `lastName` | Họ hoặc phần họ theo mô hình đã chọn | `urn:corp:iam:family-name` |
| Email | Địa chỉ email | `urn:corp:iam:email` |
| Thuộc tính tùy chỉnh `employeeNumber` | Mã nhân sự | `urn:corp:iam:employee-number` |
| Thuộc tính tùy chỉnh `department` | Phòng ban | `urn:corp:iam:department` |
| Role được phép phát hành | Quyền phục vụ tích hợp | `urn:corp:iam:roles` |

Các URI trong bảng là ví dụ do hai bên tự thỏa thuận, không phải bộ tên thuộc tính bắt buộc của SAML.

Chọn loại mapper phù hợp với dữ liệu. Một property chuẩn của người dùng và một user attribute tùy chỉnh có thể cần cách cấu hình khác nhau. Không tạo một thuộc tính tùy chỉnh trùng tên chỉ để bù cho việc chọn sai nguồn trong mapper.

### 5.2. Mỗi thuộc tính cần một hợp đồng

Với mỗi thuộc tính gửi đi, ghi rõ:

- `Name` chính xác.
- `NameFormat` nếu sử dụng.
- Một hay nhiều giá trị.
- Kiểu dữ liệu hoặc cách biểu diễn mà SP chấp nhận.
- Có bắt buộc không.
- Giá trị lấy từ đâu và ai có quyền sửa.
- Cách xử lý khi thiếu, trống hoặc không hợp lệ.
- Mục đích sử dụng: hiển thị, liên kết hay cấp quyền.

Một thuộc tính chỉ dùng để hiển thị có thể cho phép vắng mặt. Một thuộc tính dùng để gắn tài khoản hoặc cấp đặc quyền cần quy tắc chặt chẽ hơn.

## 6. Name, FriendlyName và NameFormat không thay thế cho nhau

SAML cho phép một `Attribute` có các trường mang ý nghĩa riêng.

Ví dụ:

```xml
<saml:Attribute
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Name="urn:corp:iam:department"
    NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri"
    FriendlyName="Department">
  <saml:AttributeValue>finance</saml:AttributeValue>
</saml:Attribute>
```

Trong ví dụ:

- `Name` là tên định danh thuộc tính trong hợp đồng.
- `NameFormat` cho biết cách hiểu tên thuộc tính.
- `FriendlyName` là tên thuận tiện cho con người đọc.

Không giả định SP sẽ dùng `FriendlyName` thay cho `Name`. Một SP có thể cấu hình theo cặp tên và format; một SP khác có quy tắc riêng. Cần kiểm tra đúng thư viện và cấu hình của bên nhận.

Cũng không nhầm `NameFormat` của `Attribute` với `Format` của `NameID`. Hai trường thuộc hai thành phần khác nhau và dùng các URI khác nhau.

Việc SP công bố các thuộc tính mong muốn trong metadata là thông tin để thống nhất hợp đồng. Nó không có nghĩa SP được tự yêu cầu bất kỳ thuộc tính nhạy cảm nào rồi Keycloak mặc nhiên phải phát hành.

## 7. Thuộc tính đa trị và quyền

Một người có thể có nhiều role hoặc thuộc nhiều đơn vị. Cần thống nhất cách biểu diễn trước khi cấu hình mapper.

Ví dụ một thuộc tính có nhiều giá trị:

```xml
<saml:Attribute
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Name="urn:corp:iam:roles"
    NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
  <saml:AttributeValue>invoice-viewer</saml:AttributeValue>
  <saml:AttributeValue>invoice-approver</saml:AttributeValue>
</saml:Attribute>
```

Một SP khác có thể yêu cầu nhiều phần tử `Attribute` hoặc một cấu trúc khác mà nó hỗ trợ. Cần đối chiếu khả năng của mapper và bên nhận. Không chuyển sang chuỗi phân tách bằng dấu phẩy nếu SP không có hợp đồng phân tích chuỗi đó.

### 7.1. Role gửi đi không tự trở thành quyền ứng dụng

SP phải quyết định thuộc tính nào được tin, giá trị nào tương ứng với quyền nào và phạm vi áp dụng ra sao.

Không ánh xạ mọi realm role hoặc mọi group trong Keycloak sang quyền quản trị của SP. Chỉ phát hành các giá trị liên quan đến client và nhu cầu sử dụng.

Ví dụ:

| Giá trị SAML | Quyền tại ứng dụng hóa đơn |
|---|---|
| `invoice-viewer` | Xem hóa đơn trong phạm vi nghiệp vụ được phép |
| `invoice-approver` | Thực hiện bước phê duyệt đã quy định |
| Giá trị không được nhận diện | Không tự cấp thêm quyền |

Quyền trên một tài nguyên cụ thể vẫn có thể cần điều kiện nghiệp vụ khác. Một role tổng quát không tự chứng minh người dùng được phê duyệt mọi hóa đơn của mọi tenant.

### 7.2. Không để dữ liệu tự sửa trở thành đặc quyền

Nếu người dùng có thể sửa `department` trong hồ sơ, việc ứng dụng tự cấp quyền quản trị cho `department=security` tạo ra đường tăng quyền.

Cần kiểm tra quyền sửa ở toàn bộ đường dữ liệu: nguồn thư mục, hồ sơ Keycloak, API quản trị, User Profile và mapper. Chữ ký SAML chứng minh dữ liệu được IdP phát hành theo cơ chế tin cậy; nó không sửa được chính sách cho phép người dùng tự đặt một thuộc tính nhạy cảm.

## 8. Ví dụ phối hợp NameID và thuộc tính

Đoạn assertion rút gọn sau minh họa cấu trúc dữ liệu. Nó cố ý lược bỏ chữ ký, điều kiện, subject confirmation và authn statement; không phải assertion hợp lệ để triển khai hoặc một mẫu thay thế bước xác minh bảo mật.

```xml
<saml:Assertion
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_illustration-only"
    Version="2.0"
    IssueInstant="2026-11-30T02:00:00Z">
  <saml:Issuer>https://sso.corp.example/realms/workforce</saml:Issuer>

  <saml:Subject>
    <saml:NameID
        Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">p_7m9K2vQx</saml:NameID>
  </saml:Subject>

  <saml:AttributeStatement>
    <saml:Attribute
        Name="urn:corp:iam:email"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
      <saml:AttributeValue>mai.nguyen@corp.example</saml:AttributeValue>
    </saml:Attribute>

    <saml:Attribute
        Name="urn:corp:iam:employee-number"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
      <saml:AttributeValue>E-04218</saml:AttributeValue>
    </saml:Attribute>

    <saml:Attribute
        Name="urn:corp:iam:roles"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
      <saml:AttributeValue>invoice-viewer</saml:AttributeValue>
      <saml:AttributeValue>invoice-approver</saml:AttributeValue>
    </saml:Attribute>
  </saml:AttributeStatement>
</saml:Assertion>
```

Hợp đồng của ví dụ là:

1. SP liên kết tài khoản theo chủ thể từ IdP đã cấu hình, không theo email.
2. Email được dùng cho hồ sơ và có thể thay đổi.
3. Mã nhân sự phục vụ nhu cầu nghiệp vụ cụ thể, không tự ghi đè liên kết chủ thể.
4. Role được ánh xạ qua danh sách quyền đã phê duyệt.
5. SP chỉ dùng dữ liệu sau khi xác minh response hoặc assertion theo cấu hình tin cậy và ràng buộc giao thức.

Trong triển khai thật, dùng thư viện SAML được duy trì để xử lý chữ ký và XML. Không tự tìm một phần tử `NameID` bất kỳ trong tài liệu rồi tin nó chỉ vì một phần khác của response có chữ ký.

Các kiểm tra về issuer, audience, destination hoặc recipient, thời hạn, tương quan request khi áp dụng và chống replay vẫn cần được thực hiện. Một NameID đúng format không thay thế các kiểm tra này.

## 9. Quy trình cấu hình một SAML client

### Bước 1: Thu thập hợp đồng từ SP

Ngoài entity ID và ACS URL, cần xác định:

- SP dùng NameID hay thuộc tính riêng để liên kết tài khoản.
- Các NameID format được hỗ trợ.
- Request thực tế có gửi `NameIDPolicy` hay không.
- Bộ thuộc tính bắt buộc và tùy chọn.
- Cách SP xử lý thuộc tính đa trị.
- Quy tắc tạo tài khoản lần đầu, cập nhật và khóa tài khoản.

Không suy ra các thông tin này chỉ từ một màn hình báo “SAML supported”. Hai sản phẩm hỗ trợ SAML có thể yêu cầu cách đặt tên thuộc tính khác nhau.

### Bước 2: Chọn định danh và nguồn giá trị

Ưu tiên một định danh đáp ứng vòng đời tài khoản mà SP cần. Ghi lại tác động của việc đổi email, đổi username, xóa rồi tạo lại người dùng và di chuyển realm.

Nếu yêu cầu sử dụng một thuộc tính riêng làm NameID, cần kiểm tra khả năng ánh xạ phù hợp của phiên bản Keycloak cùng format đã chọn. Không cho rằng mọi giá trị tùy chỉnh đều được hỗ trợ theo cùng một cách hoặc có thể thay bằng một mapper thuộc tính thông thường.

### Bước 3: Cấu hình các protocol mapper

Tạo mapper cho đúng property, user attribute hoặc role. Chọn chính xác tên đích, format và biểu diễn nhiều giá trị theo hợp đồng SP.

Nếu dùng client scope hoặc cấu hình mapper dùng chung, đánh giá những client nào sẽ nhận dữ liệu. Một mã nhân sự cần cho một SP không nên tự xuất hiện trong assertion của mọi ứng dụng.

### Bước 4: Kiểm tra assertion thực tế

Dùng tài khoản thử nghiệm để thu response trong môi trường kiểm soát. Kiểm tra format NameID, giá trị, các tên thuộc tính và số lượng giá trị.

Response có thể chứa dữ liệu cá nhân cùng bằng chứng đăng nhập có thể bị lạm dụng trong thời gian hiệu lực. Không tải response thật lên công cụ giải mã công khai; loại bỏ dữ liệu nhạy cảm trước khi đính kèm báo cáo.

### Bước 5: Xác nhận hành vi tại SP

Kiểm tra tài khoản được nối đúng, không tạo bản ghi ngoài ý muốn và nhận đúng quyền. Việc nhìn thấy một thuộc tính trong XML chưa chứng minh SP đã dùng nó đúng.

Với just-in-time provisioning, cần xác định chính sách tạo mới và cập nhật hồ sơ ở SP. JIT không tự thay thế một quy trình provisioning hoặc deprovisioning đầy đủ.

## 10. Kiểm thử vòng đời định danh

| Kịch bản | Kết quả mong đợi theo thiết kế dùng NameID ổn định |
|---|---|
| Đăng nhập lại cùng một người | SP nối đúng tài khoản hiện hữu |
| Đổi họ tên | Hồ sơ cập nhật theo chính sách, liên kết không đổi |
| Đổi email | Không tạo người dùng mới chỉ vì email thay đổi |
| Đổi username | Không chuyển sang tài khoản khác ngoài ý muốn |
| Xóa rồi tạo lại đối tượng nguồn | Được xử lý như một sự kiện danh tính mới hoặc di chuyển có kiểm soát |
| Hai nguồn có cùng username | Không bị gộp chỉ vì chuỗi tên giống nhau |
| Email thiếu hoặc trùng | Không tự nối nhầm tài khoản có email tương ứng |
| Thuộc tính cấp quyền bị thiếu | Không cấp thêm quyền mặc định quá rộng |
| Nhiều role hoặc giá trị Unicode | SP phân tích và ánh xạ đúng hợp đồng |
| SP yêu cầu format không hỗ trợ | Có lỗi tương thích rõ ràng, không âm thầm đổi liên kết |

Cần kiểm thử cả SP-initiated và IdP-initiated nếu được hỗ trợ. Thử thêm với tài khoản chưa từng đăng nhập và tài khoản đã có dữ liệu nghiệp vụ để phát hiện khác biệt giữa tạo mới và liên kết lại.

## 11. Thay đổi NameID sau khi đã vận hành

Đổi NameID có thể tương đương đổi khóa tài khoản ở SP. Ví dụ, chuyển từ email sang persistent không chỉ là sửa một tùy chọn giao diện; ứng dụng có thể coi toàn bộ người dùng là chủ thể mới.

Một quy trình di chuyển cần gồm:

1. Xác định chính xác khóa liên kết cũ mà SP đang dùng.
2. Thu thập ánh xạ cũ sang mới qua cơ chế quản trị được hỗ trợ và có kiểm soát dữ liệu cá nhân.
3. Đánh giá xung đột, tài khoản bị thiếu và khả năng quay lui.
4. Thử trên tập người dùng đại diện.
5. Phối hợp cập nhật liên kết tại SP cùng thời điểm phù hợp.
6. Kiểm tra tài khoản, quyền, dữ liệu nghiệp vụ và các luồng đăng xuất liên quan.

Không xóa hàng loạt tài khoản ứng dụng rồi để JIT tạo lại chỉ để áp dụng format mới. Cách đó có thể làm mất liên kết dữ liệu và lịch sử kiểm toán.

Cũng không tự gộp tài khoản mới với tài khoản cũ theo email trong giai đoạn chuyển đổi. Việc đó cần một quy trình chứng minh danh tính và kiểm tra xung đột đã được phê duyệt.

## 12. Thuộc tính thay đổi nhưng phiên ứng dụng vẫn giữ dữ liệu cũ

Assertion thể hiện dữ liệu tại thời điểm được phát hành. Sau khi SP tạo session riêng, ứng dụng có thể tiếp tục sử dụng hồ sơ hoặc quyền từ lần đăng nhập đó.

Ví dụ:

```text
09:00: Assertion chứa invoice-approver; SP tạo session.
09:10: Quyền bị gỡ tại nguồn.
09:15: Keycloak đã phản ánh thay đổi.
09:20: Session SP cũ vẫn có thể giữ quyền từ 09:00 nếu ứng dụng thiết kế như vậy.
```

Mapper đúng không tự bảo đảm thu hồi quyền tức thời. Cần thống nhất vòng đời session, cách cập nhật thuộc tính, cơ chế thu hồi và kiểm tra quyền tại ứng dụng đối với thao tác nhạy cảm.

Không coi Single Logout là lời hứa mọi ứng dụng và mọi session đều được thu hồi ngay trong mọi trường hợp. Phải kiểm thử các binding, endpoint, trạng thái phiên và khả năng thực thi của SP liên quan.

## 13. Khi Keycloak nhận SAML từ IdP bên ngoài

Ở trường hợp này, Keycloak là bên nhận SAML trong quan hệ với IdP bên ngoài, rồi có thể tiếp tục làm IdP đối với ứng dụng khác.

```mermaid
flowchart LR
    E[IdP SAML bên ngoài] -->|NameID và thuộc tính nguồn| B[Keycloak identity broker]
    B -->|Liên kết danh tính và mapper đầu vào| U[Người dùng Keycloak]
    U -->|Mapper đầu ra riêng| A[Ứng dụng dùng SAML hoặc OIDC]
```

Cần phân biệt:

- Mapper đầu vào lấy NameID và thuộc tính nguồn để tạo, cập nhật hoặc liên kết người dùng Keycloak theo luồng broker.
- Mapper đầu ra phát hành dữ liệu cho client của Keycloak.
- NameID từ IdP bên ngoài không mặc nhiên được chuyển nguyên vẹn thành NameID của mọi SP phía sau.

Cách cập nhật thuộc tính đầu vào phụ thuộc chế độ đồng bộ mapper và cấu hình broker. Kiểm tra dữ liệu chỉ được nhập lần đầu hay được cập nhật vào các lần đăng nhập tiếp theo.

Đặc biệt, không tự động nối tài khoản cục bộ theo email chỉ vì assertion từ một IdP có chứa email giống nhau. Cần chính sách tin cậy nguồn email và luồng liên kết tài khoản phù hợp. Một cấu hình phù hợp với IdP nội bộ đã được kiểm soát không nhất thiết phù hợp với đối tác bên ngoài.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| SP dùng email làm khóa nhưng nhóm triển khai nghĩ SP dùng NameID | Đổi email gây tạo hoặc nối sai tài khoản | Xác nhận cơ chế liên kết thật tại SP |
| Format persistent nhưng giá trị thay đổi theo hồ sơ | Mất tính liên tục của tài khoản | Chọn nguồn ổn định và thử các biến cố vòng đời |
| Chỉ cấu hình FriendlyName | SP không tìm thấy thuộc tính mong muốn | Thống nhất `Name` và `NameFormat` chính xác |
| Mapper LDAP có dữ liệu nhưng chưa có SAML mapper | Assertion thiếu thuộc tính | Kiểm tra riêng hai tầng ánh xạ |
| Gửi role dưới dạng chuỗi nhưng SP chờ đa trị | Không có quyền hoặc phân tích sai | Thống nhất cấu trúc XML và giá trị |
| Gửi mọi group, role cho mọi SP | Lộ dữ liệu và mở rộng bề mặt cấp quyền | Giới hạn theo client và mục đích |
| Tin một NameID chỉ vì response có một chữ ký ở đâu đó | Có thể dùng dữ liệu không được bảo vệ đúng | Dùng thư viện xác minh và trích xuất đúng phần tử đã xác thực |
| Đổi mapper nhưng session SP vẫn cũ | Nhận định sai rằng Keycloak chưa cập nhật | Kiểm tra assertion mới và vòng đời session riêng |
| Chuyển IdP hoặc realm mà không di chuyển liên kết | Tài khoản mới ngoài ý muốn | Lập kế hoạch ánh xạ định danh và kiểm thử trước |

## 15. Tình huống thực tế

Một ứng dụng quản lý nhân sự đang dùng email làm khóa tài khoản. Keycloak được cấu hình phát hành NameID emailAddress và các thuộc tính họ tên, mã nhân sự. Khi tổ chức đổi miền email, một số người đăng nhập vào hồ sơ mới thay vì hồ sơ đang chứa dữ liệu cũ.

Nhóm tích hợp xác nhận đây là vấn đề hợp đồng định danh, không phải lỗi xác thực. Họ thống nhất một NameID ổn định phù hợp với khả năng của SP, giữ email làm thuộc tính hồ sơ và lập bảng ánh xạ tài khoản cũ sang chủ thể mới.

Trong môi trường thử nghiệm, họ kiểm tra đổi email, đổi username và hai người có tên tương tự. Họ chỉ phát hành mã nhân sự cho SP cần nó, đồng thời giới hạn role được gửi trong assertion.

Khi chuyển đổi, liên kết tại SP được cập nhật theo quy trình đã thử. Nhóm xác nhận cùng một người vẫn truy cập đúng lịch sử của mình, người dùng mới không nhận hồ sơ của người cũ và việc gỡ quyền có hiệu lực theo vòng đời session đã thống nhất.

## 16. Tiêu chí hoàn thành

Một cấu hình NameID và thuộc tính sẵn sàng vận hành cần có:

- Hợp đồng rõ ràng về NameID format, nguồn giá trị và phạm vi định danh.
- Bằng chứng SP dùng đúng khóa để liên kết tài khoản.
- Bảng ánh xạ với tên, format, số lượng giá trị, nguồn và quyền sửa cho từng thuộc tính.
- Giới hạn dữ liệu cùng role phát hành theo client.
- Kiểm thử đổi hồ sơ, trùng dữ liệu và xóa rồi tạo lại tài khoản.
- Xác minh assertion đúng ràng buộc bảo mật trước khi dùng danh tính hoặc quyền.
- Quy trình di chuyển nếu đổi NameID hoặc nguồn IdP.
- Hiểu rõ độ trễ giữa thay đổi ở nguồn, assertion mới và session tại SP.

NameID và các thuộc tính tạo nên hợp đồng danh tính giữa Keycloak và ứng dụng. Khi hợp đồng này rõ ràng, hệ thống vừa giữ được liên kết tài khoản ổn định, vừa phát hành đúng dữ liệu mà từng ứng dụng cần để vận hành và cấp quyền.