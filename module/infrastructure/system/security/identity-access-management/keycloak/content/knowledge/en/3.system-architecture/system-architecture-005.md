# Luồng đăng nhập qua nhà cung cấp danh tính bên ngoài

Một nền tảng học tập có thể phục vụ nhân viên đăng nhập bằng danh tính doanh nghiệp, học viên dùng tài khoản mạng xã hội và đối tác dùng hệ thống SSO riêng. Nếu mỗi ứng dụng kết nối trực tiếp với từng nhà cung cấp, cấu hình callback, ánh xạ thuộc tính và xử lý phiên sẽ phân tán ở nhiều nơi.

Keycloak có thể đứng giữa ứng dụng và các nhà cung cấp danh tính, đảm nhiệm vai trò **identity broker**. Ứng dụng tin Keycloak; Keycloak xác minh kết quả xác thực từ nhà cung cấp bên ngoài, liên kết với người dùng trong realm rồi phát hành kết quả đăng nhập cho ứng dụng. Kiến trúc này áp dụng cho mọi nền tảng ứng dụng có hỗ trợ giao thức phù hợp.

Bài học thuộc chương **Kiến trúc hệ thống**, theo dõi một vòng đăng nhập đầy đủ và chỉ ra những quyết định về tài khoản, quyền, MFA và phiên cần có trước khi đưa broker vào sử dụng.

## 1. Mục tiêu và thuật ngữ

Sau bài học, người học cần giải thích được:

- Vì sao đăng nhập qua broker có hai quan hệ tin cậy và hai cấu hình client khác nhau.
- Callback từ nhà cung cấp bên ngoài về Keycloak khác callback từ Keycloak về ứng dụng ở đâu.
- Lần đăng nhập đầu tiên xử lý tạo mới và liên kết tài khoản như thế nào.
- Vì sao email trùng nhau chưa đủ chứng minh hai tài khoản cùng một chủ thể.
- Cách tách claim đầu vào, tài khoản trong realm và token đầu ra cho ứng dụng.
- Các giới hạn của việc tin MFA, đồng bộ thuộc tính và đăng xuất qua nhiều hệ thống.

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| IdP bên ngoài | Hệ thống xác thực mà Keycloak kết nối đến |
| Identity broker | Vai trò trung gian của Keycloak giữa ứng dụng và IdP |
| Realm | Phạm vi chứa cấu hình danh tính, client, người dùng và các IdP được cấu hình |
| Liên kết danh tính | Quan hệ giữa người dùng trong realm và tài khoản tại một IdP |
| First broker login | Luồng xử lý khi danh tính ngoài chưa có liên kết phù hợp trong realm |
| Post login flow | Luồng bổ sung có thể chạy sau đăng nhập qua một IdP |
| Provisioning | Cấp phát hoặc quản lý vòng đời tài khoản và quyền; rộng hơn một lần xác thực |

Không đồng nhất identity brokering với truy vấn trực tiếp một thư mục người dùng. Ví dụ, một ứng dụng danh tính doanh nghiệp có thể xác thực nhân viên bằng LDAP ở phía sau, nhưng đối với Keycloak trong kiến trúc broker, hợp đồng trực tiếp vẫn có thể là OIDC hoặc SAML với IdP đó.

## 2. Hai chặng xác thực độc lập

Xét ví dụ:

```text
Ứng dụng học tập → Keycloak realm acme → IdP doanh nghiệp
```

Trong chặng thứ nhất, Keycloak đóng vai trò nhà cung cấp danh tính cho ứng dụng. Trong chặng thứ hai, Keycloak đóng vai trò client OIDC hoặc Service Provider SAML đối với IdP ngoài.

```mermaid
flowchart LR
    APP[Ứng dụng học tập] -->|Tin issuer hoặc metadata Keycloak| KC[Keycloak / realm acme]
    KC -->|Tin issuer hoặc metadata doanh nghiệp| IDP[IdP bên ngoài]
    U[Người dùng và trình duyệt] --- APP
    U --- KC
    U --- IDP
```

Hai chặng có thể dùng cùng một giao thức hoặc khác nhau. Ví dụ, ứng dụng tích hợp OIDC với Keycloak còn Keycloak kết nối SAML với IdP của đối tác. Điều này không khiến ứng dụng phải nhận trực tiếp assertion SAML của đối tác.

### 2.1. Hai đăng ký client

| Quan hệ | Cấu hình nằm ở đâu? | Callback thuộc bên nào? |
|---|---|---|
| Ứng dụng ↔ Keycloak | Client của ứng dụng trong realm | Ứng dụng |
| Keycloak ↔ IdP ngoài | Identity Provider trong Keycloak và đăng ký tương ứng ở IdP | Keycloak |

Một bộ cấu hình minh họa:

```text
Realm Keycloak: acme
Client ứng dụng trong Keycloak: learning-web
IdP alias trong realm: corporate-oidc
Client của Keycloak được đăng ký tại IdP ngoài: keycloak-acme-broker
```

`learning-web` và `keycloak-acme-broker` không phải một client dùng chung. Chúng có bên phát hành, bên nhận và chính sách credential riêng.

Việc dùng chung tên hiển thị cũng không làm hai client trở thành một đối tượng. Khi điều tra lỗi, luôn nói rõ “client ở Keycloak” hay “client mà Keycloak sử dụng tại IdP ngoài”.

### 2.2. Hai callback

Giả sử Keycloak được công bố tại `https://sso.example.com`, realm là `acme`, IdP alias là `corporate-oidc`. Với tích hợp OIDC broker, URL trở về Keycloak thường có dạng:

```text
https://sso.example.com/realms/acme/broker/corporate-oidc/endpoint
```

Callback về ứng dụng có thể là:

```text
https://learn.example.com/oidc/callback
```

Đăng ký URL thứ nhất tại IdP ngoài; đăng ký URL thứ hai trong cấu hình client ứng dụng tại Keycloak. URL thực tế còn phụ thuộc base path và cấu hình công bố; lấy callback do cấu hình provider hiển thị để đối chiếu, tránh tự đoán.

Keycloak dùng alias để xây dựng redirect URI cho các provider cần callback. Vì vậy, thay alias sau khi triển khai có thể làm thay đổi hợp đồng URL với IdP ngoài. [Cấu hình identity provider](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

## 3. Một vòng đăng nhập OIDC qua broker

Sơ đồ dưới đây chọn Authorization Code Flow ở cả hai chặng. Nó minh họa một ứng dụng web có backend xử lý callback; các loại ứng dụng khác có thể đặt bộ xử lý giao thức ở vị trí khác.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng học tập
    participant K as Keycloak
    participant I as IdP doanh nghiệp
    B->>A: Mở tài nguyên cần đăng nhập
    A-->>B: Chuyển hướng đến Keycloak
    B->>K: Authorization request của learning-web
    K-->>B: Chọn provider hoặc chuyển hướng theo chính sách
    B->>I: Authorization request do Keycloak tạo
    I-->>B: Đăng nhập / MFA / tái sử dụng phiên IdP
    I-->>B: Chuyển hướng về callback broker với code
    B->>K: Callback broker
    K->>I: Đổi code và xác thực phản hồi theo cấu hình
    I-->>K: Token và thông tin danh tính phù hợp
    K->>K: Xác minh IdP, tra liên kết, xử lý tài khoản
    K->>K: Ánh xạ dữ liệu, chạy bước bổ sung theo chính sách
    K-->>B: Chuyển hướng về callback ứng dụng với code
    B->>A: Callback của ứng dụng
    A->>K: Đổi code của chặng ứng dụng
    K-->>A: Token do Keycloak phát hành
    A->>A: Xác minh kết quả OIDC và tạo phiên ứng dụng
    A-->>B: Trả nội dung được phép truy cập
```

Keycloak mô tả broker theo chuỗi: ứng dụng chuyển người dùng đến Keycloak, người dùng được xác thực tại provider, Keycloak kiểm tra phản hồi và xử lý tài khoản rồi trả kết quả cho ứng dụng. [Tổng quan luồng identity broker](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/overview.adoc).

### 3.1. Điều gì đi qua trình duyệt?

Trình duyệt đi qua các trang và lần chuyển hướng. Trong ví dụ dùng code, trình duyệt mang authorization code về callback; việc đổi code thành token diễn ra ở bên có trách nhiệm xử lý giao thức.

Không mô tả luồng code như thể IdP ngoài đặt một access token tùy ý vào URL cuối cùng của ứng dụng. Mỗi chặng có code và ngữ cảnh bảo vệ riêng. `state`, `nonce` và PKCE được dùng theo yêu cầu của giao thức, loại client và hỗ trợ của hai phía; giá trị ở chặng ứng dụng không được tùy tiện thay thế cho ngữ cảnh của chặng broker.

Các kiểm tra này nên được thư viện giao thức và chức năng broker hỗ trợ thực hiện theo cấu hình. Không tự viết một callback chỉ đọc tham số `email` rồi coi người dùng đã xác thực.

### 3.2. Mật khẩu thuộc về nơi nào?

Khi xác thực được ủy quyền cho IdP ngoài, người dùng nhập credential tại IdP, hoặc IdP dùng phương thức khác như passkey. Ứng dụng học tập không cần thu mật khẩu doanh nghiệp.

Keycloak có thể yêu cầu thêm một bước cục bộ theo chính sách, chẳng hạn chứng minh quyền sở hữu tài khoản đã tồn tại để liên kết hoặc thực hiện MFA bổ sung. Cần giải thích rõ mục đích màn hình này cho người dùng; đó không phải lý do để ứng dụng tự thu credential của hệ thống ngoài.

### 3.3. Token nào được ứng dụng tin?

Ứng dụng được cấu hình tin issuer của realm Keycloak. Nó nhận và xác minh token do Keycloak phát hành, với audience và claim phù hợp cho client hoặc API đích.

Ví dụ minh họa hai ID token ở hai chặng, đã lược bỏ các claim khác:

```json
{
  "id_token_tu_IdP_ngoai_gui_den_Keycloak": {
    "iss": "https://identity.corp.example",
    "sub": "corp-subject-742",
    "aud": "keycloak-acme-broker"
  },
  "id_token_tu_Keycloak_gui_den_ung_dung": {
    "iss": "https://sso.example.com/realms/acme",
    "sub": "keycloak-user-319",
    "aud": "learning-web"
  }
}
```

Các chuỗi subject trên chỉ minh họa định danh. Không giả định subject trong Keycloak bằng subject của IdP ngoài. Cũng không dùng ví dụ ID token này làm quy tắc audience cho access token gọi API nghiệp vụ.

Nếu ứng dụng cần gọi API của nhà cung cấp ngoài, đó là một nhu cầu ủy quyền riêng. Không suy ra quyền gọi API ngoài chỉ vì người dùng đã đăng nhập qua provider đó, và không tự bật lưu hoặc đọc token ngoài khi không có nhu cầu cụ thể.

## 4. Chọn provider: định tuyến chưa phải bằng chứng xác thực

Có thể đưa người dùng đến provider bằng cách hiển thị lựa chọn trên trang đăng nhập, cấu hình provider mặc định hoặc dùng gợi ý provider mà luồng hỗ trợ. Keycloak có cơ chế `Identity Provider Redirector`; tham số `kc_idp_hint` có thể tham gia quyết định này theo cấu hình. [Hướng dẫn quản trị về định tuyến identity provider](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ khái niệm cho một authorization request từ ứng dụng:

```text
client_id=learning-web
response_type=code
scope=openid
redirect_uri=https://learn.example.com/oidc/callback
kc_idp_hint=corporate-oidc
```

Đoạn trên chỉ liệt kê một số tham số để minh họa provider hint, chưa phải request đăng nhập hoàn chỉnh.

Một gợi ý provider không phải bằng chứng rằng người dùng là nhân viên của doanh nghiệp. Tương tự, việc người dùng nhập địa chỉ email có đuôi `corp.example` mới chỉ là dữ liệu phục vụ định tuyến. Danh tính và quyền phải được quyết định sau khi đã xác minh phản hồi từ provider được tin cậy và áp dụng chính sách realm.

Với hệ thống nhiều tenant, hãy xác định rõ provider nào được chấp nhận cho tenant nào. Không lấy tham số tenant hoặc provider do trình duyệt gửi lên làm nguồn duy nhất để cấp membership hay quyền truy cập dữ liệu.

## 5. Lần đầu đăng nhập: giải quyết danh tính trong realm

Xác thực thành công tại IdP mới trả lời câu hỏi: “IdP này xác nhận chủ thể nào?” Keycloak vẫn cần xác định chủ thể đó tương ứng với người dùng nào trong realm.

```mermaid
flowchart TD
    R[Phản hồi IdP đã được xác minh] --> L{Đã có liên kết danh tính?}
    L -->|Có| U[Dùng người dùng đã liên kết]
    L -->|Chưa| F[First broker login]
    F --> E{Có tài khoản phù hợp đang tồn tại?}
    E -->|Không| C{Chính sách cho phép tạo mới?}
    C -->|Có| N[Tạo tài khoản và liên kết]
    C -->|Không| D[Từ chối hoặc chuyển quy trình cấp phát]
    E -->|Có| V[Chứng minh quyền sở hữu và liên kết theo chính sách]
    U --> P[Kiểm tra và bước bổ sung]
    N --> P
    V --> P
    P --> O[Hoàn tất đăng nhập nếu đủ điều kiện]
```

Sơ đồ là mô hình quyết định để phân tích, không phải bản sao thứ tự authenticator mặc định của mọi phiên bản.

### 5.1. Danh tính đã được liên kết

Keycloak tìm liên kết của tài khoản tại provider với người dùng trong realm. Nếu liên kết tồn tại và các điều kiện còn lại đều thỏa mãn, hệ thống có thể tiếp tục với tài khoản đó.

Liên kết cần dựa vào định danh ngoài phù hợp giao thức và ngữ cảnh provider, không dựa đơn thuần vào tên hiển thị. Email đổi sau một lần đăng nhập không nên bị hiểu thành một người hoàn toàn mới nếu định danh ngoài vẫn ổn định và cấu hình ánh xạ đúng.

### 5.2. Chưa có liên kết và chưa có tài khoản

Một chính sách có thể cho phép tạo người dùng khi họ đăng nhập lần đầu, thường gọi là cấp phát đúng lúc. Chính sách khác chỉ cho phép những người đã được cấp phát trước.

Cần lựa chọn dựa trên mô hình sử dụng:

| Mô hình | Câu hỏi phải trả lời |
|---|---|
| Học viên tự đăng ký | Provider nào được chấp nhận và người dùng mới nhận quyền tối thiểu nào? |
| Nhân viên doanh nghiệp | Tài khoản hợp lệ tại IdP có luôn đồng nghĩa được vào nền tảng học tập không? |
| Đối tác được mời | Làm sao gắn người đăng nhập với lời mời và đúng tenant? |
| Tài khoản cấp phát trước | Quy tắc nào xác định người dùng nội bộ cần liên kết? |

Không suy ra rằng tắt tự đăng ký trên trang đăng nhập là đã tắt mọi khả năng tạo tài khoản qua broker. Chính sách tạo người dùng trong luồng broker cần được xem xét riêng.

### 5.3. Chưa có liên kết nhưng email hoặc username trùng

Đây là nhánh dễ bị xử lý sai. Một tài khoản nội bộ có email `lan@example.com`; IdP ngoài cũng trả về chuỗi đó. Chưa thể kết luận hai danh tính thuộc cùng một người.

Cần biết:

- Provider có kiểm soát và xác minh email hay chỉ nhận giá trị người dùng khai báo.
- Tổ chức có cho phép chuyển nhượng hoặc tái sử dụng email hay không.
- Người dùng có thể thay email ở provider mà không cần xác minh không.
- Tài khoản cũ có được bảo vệ bằng phương thức xác thực đáng tin cậy không.
- Cơ chế liên kết chứng minh quyền kiểm soát tài khoản hiện có bằng cách nào.

Keycloak cung cấp **First Login Flow** để xử lý trường hợp này; có thể yêu cầu bổ sung hồ sơ hoặc xác minh quyền sở hữu trước khi liên kết. Tài liệu chính thức cảnh báo việc tự liên kết tài khoản chỉ theo thông tin có thể do người dùng tùy ý đăng ký. [Luồng first broker login](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

Ví dụ rủi ro: một provider thử nghiệm cho phép tự khai email bất kỳ. Nếu realm tự liên kết theo email mà không xác minh quyền sở hữu, người đăng ký email của quản trị viên tại provider này có thể bị gắn vào tài khoản đã có quyền cao.

Vì vậy, “bỏ màn hình xác minh để đăng nhập nhanh hơn” là một thay đổi về mô hình tin cậy, không chỉ là sửa trải nghiệm giao diện.

### 5.4. Liên kết nhiều provider với một người dùng

Một người có thể cần đăng nhập cùng tài khoản nền tảng bằng IdP doanh nghiệp và một provider khác. Chỉ liên kết khi quy trình chứng minh họ kiểm soát các tài khoản liên quan.

Khi cho phép gỡ liên kết, cần xem người dùng còn phương thức đăng nhập hợp lệ nào không. Gỡ nhầm liên kết duy nhất có thể khiến người dùng bị khóa ngoài dù tài khoản nghiệp vụ vẫn tồn tại.

Không xóa và tạo lại tài khoản để chữa mọi lỗi liên kết. Làm như vậy có thể làm thay đổi subject mà ứng dụng dùng làm khóa liên kết, tạo tài khoản nghiệp vụ mới hoặc làm mất quan hệ dữ liệu.

## 6. Từ claim của provider đến quyền trong ứng dụng

Dữ liệu đi qua ít nhất ba lớp:

```text
Claim/assertion IdP ngoài
        ↓ Mapper và chính sách broker
Người dùng, thuộc tính, role/group trong realm
        ↓ Cấu hình client scope và protocol mapper
Token/assertion Keycloak gửi đến ứng dụng
```

Hai mũi tên thực hiện hai loại ánh xạ khác nhau. Dữ liệu xuất hiện ở IdP không tự động xuất hiện nguyên vẹn trong token ứng dụng; một role có trong realm cũng không có nghĩa mọi token của mọi client đều chứa role đó.

### 6.1. Xây hợp đồng thuộc tính

Ví dụ hợp đồng minh họa:

| Dữ liệu đầu vào | Cách sử dụng dự kiến | Kiểm tra cần có |
|---|---|---|
| Subject ổn định của provider | Liên kết danh tính ngoài | Đúng provider và ngữ cảnh issuer |
| Email và trạng thái xác minh | Liên lạc hoặc hồ sơ | Nguồn có thẩm quyền và quy tắc tin cậy |
| Mã nhân viên | Thuộc tính liên kết nghiệp vụ | Tính duy nhất và quyền sửa ở nguồn |
| Nhóm nhân sự | Đầu vào cho ánh xạ có giới hạn | Nhóm nào được phép tạo ra quyền nào |
| Tên hiển thị | Trình bày giao diện | Không dùng làm khóa bảo mật |

Không ánh xạ tự do mọi tên nhóm bên ngoài thành role nội bộ. Nếu một nhóm tự tạo tại provider có thể trở thành `platform-admin`, phạm vi tin cậy đã vượt xa mục đích đăng nhập.

Thiết kế ánh xạ nên nêu rõ tập giá trị được chấp nhận và quyền tối đa mà provider đó có thể tác động. Quyền vận hành hệ thống danh tính cần được cân nhắc tách khỏi quyền học tập thông thường.

### 6.2. Import và cập nhật ở lần đăng nhập sau

Identity provider mapper có các chế độ đồng bộ như `import`, `force` hoặc kế thừa cấu hình provider. `import` và `force` khác nhau về việc chỉ nhập ở lần đầu hay cập nhật khi người dùng đăng nhập lại; hành vi cuối cùng còn phụ thuộc loại mapper. [Tài liệu mapper của identity provider](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc).

Từ đặc điểm đó, cần lập ma trận quyền sở hữu dữ liệu:

```text
Email công việc: IdP doanh nghiệp quản lý
Tên hiển thị: chọn một nguồn có thẩm quyền
Tiến độ học: ứng dụng nghiệp vụ quản lý
Role đặc quyền: quy trình quản trị được kiểm soát
```

Nếu một thuộc tính được người dùng sửa trong Keycloak nhưng lần đăng nhập sau lại bị provider ghi đè, đó có thể là kết quả đúng của cấu hình đồng bộ, không nhất thiết là lỗi lưu dữ liệu.

Ngược lại, thuộc tính hoặc nhóm thay đổi ở IdP không đồng nghĩa mọi token và phiên đang tồn tại đã được cập nhật tức thời. Không dùng đồng bộ lúc đăng nhập làm cam kết thu hồi quyền theo thời gian thực.

### 6.3. Trust Email là một quyết định có phạm vi

Không bật tin email chỉ vì provider trả được trường `email`. Cần đánh giá quy tắc xác minh của provider, cách nó trả trạng thái xác minh và cấu hình realm áp dụng cho dữ liệu đó.

Một provider doanh nghiệp được kiểm soát chặt có thể đáp ứng chính sách khác với provider cho người dùng tự khai thông tin. Việc email được xem là xác minh cũng không tự thay thế toàn bộ bước chứng minh quyền sở hữu tài khoản hiện có khi liên kết.

## 7. MFA và mức bảo đảm khi đi qua broker

Có hai vị trí có thể thực hiện MFA:

1. IdP ngoài xác thực mạnh trước khi trả kết quả cho Keycloak.
2. Keycloak yêu cầu một bước bổ sung trước khi hoàn tất đăng nhập cho ứng dụng.

Không suy ra “provider có hỗ trợ MFA” thành “lần đăng nhập này đã dùng MFA”. Người dùng có thể được tái sử dụng phiên cũ, đi qua chính sách khác hoặc thuộc một nhóm được miễn MFA.

Nếu muốn dựa vào mức bảo đảm ở provider ngoài, phải thống nhất cách yêu cầu, cách biểu diễn và cách xác minh mức đó. Claim như `acr` hoặc `amr`, khi có, cần được diễn giải trong hợp đồng cụ thể; tên claim có mặt không đủ chứng minh chính sách đã được đáp ứng.

Keycloak có **Post Login Flow** để thực hiện hành động xác thực bổ sung sau đăng nhập qua một provider, chẳng hạn yêu cầu OTP theo cấu hình. [Tài liệu post login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/post-login-flow.adoc).

Một điểm thiết kế cần kiểm tra kỹ là đường đi thực tế của browser flow. Không đặt thêm bước ở một vị trí rồi giả định mọi đường broker đều tự đi qua bước đó. Hãy kiểm thử với từng provider và các trạng thái: lần đầu, đã liên kết, đã có phiên IdP và đã có phiên Keycloak.

Với thao tác nhạy cảm như thay phương thức đăng nhập hoặc quản trị quyền, yêu cầu xác thực lại còn phải được thiết kế theo thời điểm và mức bảo đảm cần thiết, thay vì chỉ dựa vào việc người dùng từng đăng nhập qua broker.

## 8. Phiên và đăng xuất có nhiều chủ sở hữu

Sau một lần đăng nhập thành công có thể tồn tại:

| Trạng thái | Chủ sở hữu | Ví dụ |
|---|---|---|
| Phiên tại IdP ngoài | IdP | Phiên doanh nghiệp trong trình duyệt |
| Phiên SSO tại realm | Keycloak | Dùng lại khi mở client khác trong realm |
| Phiên ứng dụng | Ứng dụng | Cookie đăng nhập của nền tảng học tập |
| Token đã phát hành | Bên phát hành và bên sử dụng theo giao thức | Access token có thời gian hiệu lực |

### 8.1. Vì sao vừa logout lại vào ngay?

Một tình huống có thể xảy ra:

1. Ứng dụng kết thúc phiên cục bộ và phiên Keycloak theo luồng đã triển khai.
2. Phiên ở IdP ngoài vẫn còn.
3. Người dùng bấm đăng nhập lại.
4. Keycloak chuyển người dùng đến IdP.
5. IdP tái sử dụng phiên và trả kết quả mà không hỏi credential.

Điều này không tự chứng minh Keycloak đã bỏ qua xác thực. Nó cho thấy hệ thống đang tái sử dụng phiên ở một tầng khác.

Cần xác định yêu cầu sản phẩm: logout chỉ khỏi ứng dụng, khỏi SSO của realm hay cả IdP ngoài. Khả năng thực hiện phụ thuộc giao thức, provider và cấu hình logout ở từng chặng. Không hứa “đăng xuất khỏi mọi nơi” khi chưa kiểm chứng đầy đủ.

### 8.2. Vô hiệu hóa ở nguồn chưa chắc dừng mọi phiên hiện có

Khi nhân viên bị vô hiệu hóa ở IdP, một lần xác thực mới có thể bị chặn. Tuy nhiên, token đã phát hành hoặc phiên Keycloak còn hiệu lực không nhất thiết tự được kiểm tra lại ở IdP trong mỗi request.

Cần có chính sách thu hồi phù hợp với rủi ro: vòng đời phiên và token, đường xử lý sự kiện nhân sự, kết thúc phiên, gỡ quyền và kiểm soát quyền ở API. Đăng nhập qua broker là một phần của vòng đời danh tính, không tự thay thế quy trình nghỉ việc.

Tương tự, refresh token ở chặng ứng dụng không nên được hiểu là luôn khiến người dùng xác thực lại tại IdP ngoài. Cần kiểm tra hành vi hỗ trợ và các chính sách phiên thực tế trước khi đưa ra cam kết về độ mới của xác thực.

## 9. Thiết kế độ sẵn sàng và phạm vi tin cậy

Broker tập trung tích hợp nhưng cũng tạo thêm phụ thuộc. Một lần đăng nhập mới có thể cần trình duyệt truy cập cả Keycloak lẫn IdP, đồng thời Keycloak cần kết nối ra endpoint của IdP để hoàn tất giao thức.

Các câu hỏi vận hành cần được trả lời:

- DNS, HTTPS và callback của cả hai chặng có hoạt động từ đúng vùng mạng không?
- Keycloak có quyền kết nối ra các endpoint IdP cần thiết không?
- Đồng hồ của các hệ thống có đủ nhất quán để kiểm tra thời gian token/assertion không?
- Khóa ký hoặc chứng thư IdP thay đổi thì cơ chế cập nhật được kiểm tra như thế nào?
- Credential của client broker được lưu, giới hạn quyền và xoay vòng ra sao?
- Khi IdP ngừng hoạt động, nhóm người dùng nào không thể đăng nhập mới?
- Tài khoản quản trị khẩn cấp có đường truy cập được kiểm soát và đã được kiểm thử không?

Không tự động hạ yêu cầu xác thực khi provider lỗi. Ví dụ, cho phép người dùng chỉ nhập lại email doanh nghiệp để vào hệ thống sẽ làm mất ranh giới tin cậy ban đầu.

Với nhiều tenant, một provider cấu hình nhầm có thể tác động đến cả tập người dùng trong phạm vi nó được sử dụng. Cần xác định giới hạn provider theo thiết kế tenant, kiểm tra ánh xạ membership và ngăn một danh tính hợp lệ của tổ chức A được dùng để truy cập dữ liệu tổ chức B.

## 10. Chẩn đoán theo từng chặng

| Hiện tượng | Chặng cần kiểm tra trước | Các điểm cần đối chiếu |
|---|---|---|
| Không thấy provider mong muốn | Ứng dụng → Keycloak | Realm, trạng thái provider, chính sách hiển thị và định tuyến |
| IdP báo callback không hợp lệ | Keycloak → IdP | Callback broker, alias, hostname và đăng ký client tại IdP |
| IdP đăng nhập xong nhưng Keycloak từ chối | Phản hồi IdP → Keycloak | Issuer/entity ID, chữ ký, audience, thời gian và ngữ cảnh request |
| Luôn được hỏi liên kết tài khoản | Xử lý danh tính trong realm | Định danh ngoài, liên kết đã lưu và first broker login |
| Tên hoặc email bị đổi lại | Mapper đầu vào | Nguồn dữ liệu và sync mode |
| Đăng nhập được nhưng thiếu quyền | Ánh xạ và token đầu ra | Nhóm/role trong realm, client scope, protocol mapper và API policy |
| Chỉ lỗi sau khi đổi alias | Cấu hình chặng broker | Callback và liên kết/cấu hình liên quan đến provider |
| Bấm logout rồi quay lại không hỏi mật khẩu | Chuỗi phiên | Phiên ứng dụng, Keycloak và IdP còn tồn tại ở đâu |
| IdP bị khóa tài khoản nhưng ứng dụng còn dùng được | Vòng đời phiên/token | Phiên hiện có, cách thu hồi và kiểm tra tại API |

Khi đọc log, phân biệt lỗi trước callback broker, lỗi xử lý tài khoản và lỗi trả về ứng dụng. Một thông báo lỗi đăng nhập chung trên ứng dụng chưa cho biết chặng nào thất bại.

Dùng correlation phù hợp để theo dấu các sự kiện mà không ghi code, token, cookie hay credential. Nếu cần chia sẻ trace hoặc ảnh công cụ mạng, làm sạch dữ liệu nhạy cảm trước khi đưa ra ngoài phạm vi vận hành.

## 11. Bài thực hành trong môi trường thử nghiệm

### 11.1. Chuẩn bị hợp đồng hai chặng

Lập bảng cấu hình dự kiến, không điền secret vào tài liệu chia sẻ:

```text
Realm: acme-lab
Client ứng dụng tại Keycloak: learning-web-lab
Callback ứng dụng: https://learn-lab.example.com/oidc/callback
Provider alias: corporate-lab
Issuer hoặc metadata của IdP: nguồn tin cậy của phòng thử nghiệm
Client broker tại IdP: keycloak-acme-lab
Callback broker: lấy từ cấu hình provider của Keycloak
```

Nếu dùng IdP OIDC thử nghiệm, có thể chọn một realm thử nghiệm độc lập làm provider. Phân biệt rõ realm phát hành danh tính ngoài và realm đóng vai trò broker; tránh đặt cùng tên khiến log khó đọc.

### 11.2. Định nghĩa chính sách trước khi thử

Ghi rõ kết quả mong đợi cho mỗi nhóm:

| Trường hợp | Kết quả cần quyết định |
|---|---|
| Người mới, chưa có tài khoản | Tạo mới với quyền tối thiểu hay từ chối |
| Đã có liên kết | Dùng đúng tài khoản đã liên kết |
| Email trùng tài khoản hiện có | Yêu cầu chứng minh quyền sở hữu theo chính sách |
| Thiếu thuộc tính bắt buộc | Hỏi bổ sung hoặc từ chối |
| Nhóm ngoài không nằm trong ánh xạ | Không tạo ra quyền ngoài danh sách cho phép |
| Đăng nhập thành công nhưng chưa đủ quyền nghiệp vụ | Từ chối tài nguyên phù hợp |

Việc viết kết quả mong đợi giúp tách lỗi tích hợp khỏi một chính sách chưa được quyết định.

### 11.3. Theo dõi lần đăng nhập đầu và lần tiếp theo

Thực hiện bằng tài khoản thử nghiệm:

1. Bắt đầu đăng nhập từ ứng dụng, không mở trực tiếp callback.
2. Xác nhận người dùng đi đến đúng provider.
3. Quan sát callback quay về Keycloak rồi mới quay về ứng dụng.
4. Ghi nhận tài khoản trong realm và liên kết ngoài được tạo theo chính sách.
5. Đăng nhập lại, xác nhận cùng người dùng được nhận diện.
6. Thay một thuộc tính được phép ở nguồn và kiểm tra quy tắc cập nhật đã chọn.
7. Kiểm tra token đầu ra bằng công cụ phù hợp, giữ token trong phạm vi thử nghiệm; đối chiếu issuer và claim cần thiết.

Không kết luận thành công chỉ vì màn hình hiển thị tên người dùng. Kết quả phải bao gồm đúng danh tính, đúng tenant và đúng quyền tối thiểu.

### 11.4. Kiểm thử nhánh âm

Dùng dữ liệu thử nghiệm để kiểm tra:

- Provider trả email trùng tài khoản khác nhưng không đủ bằng chứng liên kết.
- Người dùng thuộc tổ chức khác với tenant ứng dụng đang truy cập.
- Nhóm ngoài không được ánh xạ hoặc vừa bị bỏ khỏi nguồn.
- Phiên IdP còn tồn tại sau khi logout ứng dụng.
- Tài khoản bị vô hiệu hóa tại nguồn trong khi phiên ứng dụng vẫn có trước đó.
- Provider không khả dụng hoặc credential broker không hợp lệ.

Với mỗi trường hợp, ghi trạng thái ở cả ba nơi: IdP, Keycloak và ứng dụng. Không dùng thao tác xóa tài khoản hàng loạt để đưa môi trường về trạng thái ban đầu.

## 12. Câu hỏi tự kiểm tra

1. Tại sao ứng dụng chỉ tích hợp Keycloak vẫn có thể cho người dùng đăng nhập bằng SAML tại IdP của doanh nghiệp?
2. Một email giống nhau ở hai hệ thống còn thiếu bằng chứng gì để liên kết tài khoản an toàn?
3. Vì sao provider hint và email domain có thể giúp định tuyến nhưng chưa đủ cấp membership cho tenant?
4. Mapper của provider và protocol mapper của client giải quyết hai bước nào khác nhau?
5. Nếu IdP bắt buộc MFA, cần xác minh điều gì trước khi tuyên bố mọi phiên ứng dụng đều có mức bảo đảm tương ứng?
6. Khi nhân viên nghỉ việc, ngoài việc vô hiệu hóa tài khoản tại IdP còn cần xem những phiên, token và quyền nào?
7. Callback broker sai và callback ứng dụng sai sẽ làm hỏng những chặng nào?

Một thiết kế broker hoàn chỉnh phải mô tả được đường đi của thông điệp và quy tắc xử lý danh tính. Kết nối thành công với IdP là điểm bắt đầu; sự nhất quán của tài khoản, quyền và vòng đời phiên mới quyết định hành vi người dùng thực sự nhận được.