# Keycloak là gì và các bài toán quản lý truy cập, danh tính

## 1. Từ màn hình đăng nhập đến quản lý danh tính tập trung

Một doanh nghiệp có cổng nhân viên, ứng dụng bán hàng, hệ thống báo cáo và ứng dụng di động. Nếu mỗi ứng dụng tự quản lý tài khoản, một nhân viên có thể có bốn mật khẩu, bốn quy trình đặt lại mật khẩu và bốn nơi cần khóa khi nghỉ việc. Khi doanh nghiệp bổ sung xác thực nhiều yếu tố, từng nhóm phát triển phải sửa ứng dụng của mình. Những chính sách giống nhau dễ bị triển khai khác nhau.

**Keycloak là nền tảng Identity and Access Management — IAM — mã nguồn mở**, cung cấp các khả năng quản lý danh tính, xác thực và thông tin phục vụ kiểm soát truy cập. Keycloak hỗ trợ đăng nhập một lần, kết nối nhà cung cấp danh tính bên ngoài, liên kết kho người dùng và các giao thức OpenID Connect, OAuth 2.0, SAML. Các năng lực này được giới thiệu trên [trang chính thức Keycloak](https://www.keycloak.org/).

Trong kiến trúc sử dụng Keycloak, ứng dụng có thể chuyển việc đăng nhập cho một hệ thống danh tính chung. Ứng dụng nhận kết quả theo giao thức đã thống nhất rồi áp dụng quy tắc nghiệp vụ của mình. Cách tích hợp dựa trên giao thức cho phép các hệ thống dùng công nghệ khác nhau cùng sử dụng một nền tảng IAM; [hướng dẫn tích hợp chính thức](https://www.keycloak.org/securing-apps/overview) mô tả việc bảo vệ ứng dụng và dịch vụ thông qua các giao thức chuẩn.

Ví dụ xuyên suốt bài học là một nền tảng thương mại gồm:

- Cổng khách hàng để xem và tạo đơn hàng.
- Cổng nhân viên để hỗ trợ khách hàng.
- API đơn hàng để xử lý yêu cầu.
- Tác vụ nền để đồng bộ trạng thái vận chuyển.

Bài toán danh tính chung là xác định chủ thể đang truy cập, chủ thể đã xác thực như thế nào và thông tin nào đáng tin để ứng dụng đưa ra quyết định.

## 2. Phân biệt danh tính, xác thực và phân quyền

Ba khái niệm liên quan nhưng trả lời các câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Ví dụ trên nền tảng thương mại |
|---|---|---|
| Danh tính — identity | Chủ thể là ai trong hệ thống? | Khách hàng có mã định danh ổn định; tác vụ đồng bộ có danh tính dịch vụ |
| Xác thực — authentication | Chủ thể chứng minh danh tính bằng cách nào? | Nhân viên dùng mật khẩu và yếu tố bổ sung |
| Phân quyền — authorization | Chủ thể được thực hiện thao tác nào trên tài nguyên nào? | Nhân viên hỗ trợ được xem đơn hàng nhưng không được duyệt hoàn tiền |

Email, tên hiển thị và mã định danh không có cùng vai trò. Email có thể thay đổi; tên hiển thị có thể trùng. Trong thiết kế ứng dụng, khóa liên kết tài khoản nên dựa trên định danh ổn định theo nhà phát hành danh tính, thay vì mặc định email là khóa duy nhất vĩnh viễn.

Xác thực thành công cũng chưa đủ để cho phép một thao tác. Người dùng có thể đăng nhập hợp lệ nhưng vẫn không được xem đơn hàng của người khác. Một quyết định truy cập thường cần cả hai nhóm thông tin:

```text
Thông tin danh tính: người gọi là customer-17, đã đăng nhập, có role customer
Thông tin nghiệp vụ: đơn hàng order-92 thuộc customer-23
Kết quả: từ chối truy cập vì người gọi không sở hữu đơn hàng
```

Keycloak tham gia cung cấp và quản trị thông tin danh tính. Nơi bảo vệ tài nguyên phải thực thi quyết định phân quyền tương ứng; việc giao diện ẩn một nút không thay thế được kiểm tra ở API.

## 3. Keycloak đứng ở đâu trong kiến trúc?

Sơ đồ dưới đây là một kiến trúc minh họa, không phải cấu hình bắt buộc cho mọi hệ thống:

```mermaid
flowchart LR
    U[Người dùng] --> W[Cổng khách hàng hoặc nhân viên]
    W -->|Chuyển trình duyệt đến đăng nhập| K[Keycloak]
    K -->|Có thể ủy thác xác thực| I[Nhà cung cấp danh tính bên ngoài]
    K -->|Có thể liên kết người dùng| L[LDAP hoặc Active Directory]
    K -->|Kết quả theo giao thức| W
    W -->|Yêu cầu có thông tin xác thực truy cập| A[API đơn hàng]
    A --> P[Kiểm tra quyền và dữ liệu nghiệp vụ]
```

Các bên có trách nhiệm khác nhau:

- **Keycloak:** xử lý luồng đăng nhập đã cấu hình, quản lý danh tính và phiên, phát hành thông tin theo giao thức.
- **Ứng dụng:** khởi tạo đúng luồng, kiểm tra kết quả đăng nhập và quản lý trạng thái ứng dụng phù hợp.
- **API:** xác minh thông tin xác thực dành cho mình và kiểm tra quyền trên từng yêu cầu cần bảo vệ.
- **Kho dữ liệu nghiệp vụ:** lưu đơn hàng, giao dịch và các quan hệ sở hữu phục vụ kiểm tra quyền.

Keycloak không cần nằm giữa mọi gói tin gửi tới API. Chẳng hạn, với access token dạng JWT và cơ chế xác minh chữ ký cục bộ, API có thể kiểm tra token bằng khóa công khai phù hợp. Cách này kéo theo yêu cầu xử lý thời hạn token, cập nhật khóa và thay đổi quyền; đây là các quyết định kiến trúc cần được làm rõ khi thiết kế.

## 4. Những đối tượng cần hiểu ngay từ đầu

Một mô hình khái niệm ngắn giúp đọc cấu hình mà không nhầm phạm vi:

| Đối tượng | Ý nghĩa | Cách hiểu trong ví dụ |
|---|---|---|
| Realm | Miền quản lý người dùng, client, vai trò và chính sách xác thực | Miền danh tính cho một hệ thống hoặc một ranh giới quản trị đã chọn |
| User | Tài khoản người dùng | Khách hàng hoặc nhân viên |
| Client | Ứng dụng hay dịch vụ đăng ký tương tác với Keycloak | Cổng nhân viên, ứng dụng di động, API tùy thiết kế |
| Role | Vai trò dùng để biểu diễn quyền hoặc trách nhiệm | `customer`, `support-agent`, `refund-approver` |
| Group | Nhóm tổ chức người dùng | Nhóm hỗ trợ khu vực miền Nam |
| Session | Trạng thái liên quan một lần đăng nhập và các ứng dụng tham gia | Phiên SSO của nhân viên trên trình duyệt |
| Identity provider | Hệ thống có thể xác thực danh tính | Nhà cung cấp danh tính của đối tác |

Các thuật ngữ này được mô tả chi tiết trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html). Bảng trên chỉ đặt chúng vào một ví dụ học tập.

Một role không nên được hiểu đơn giản là tên màn hình được phép mở. Với `refund-approver`, yêu cầu thật có thể là duyệt hoàn tiền trong đúng đơn vị, dưới một hạn mức và không được tự duyệt yêu cầu do mình tạo. Role biểu diễn một phần thông tin; các điều kiện còn lại cần mô hình quyền và dữ liệu phù hợp.

Một group cũng không tự động tạo ranh giới tenant an toàn. Nếu dùng nhóm để tổ chức người dùng của các khách hàng doanh nghiệp, ứng dụng vẫn phải xác định tenant của tài nguyên và kiểm tra người gọi được phép hoạt động trong tenant đó.

## 5. Các bài toán Keycloak giúp giải quyết

### 5.1. Đăng nhập một lần cho nhiều ứng dụng

Nhân viên đăng nhập cổng hỗ trợ rồi mở hệ thống báo cáo. Khi các ứng dụng cùng tham gia miền SSO phù hợp và phiên còn hiệu lực, lần chuyển đến hệ thống danh tính có thể hoàn tất mà không yêu cầu nhập lại thông tin đăng nhập.

SSO giúp giảm số lần nhập mật khẩu, nhưng mỗi ứng dụng vẫn có thể giữ phiên riêng. Vì vậy, khi thiết kế đăng xuất cần phân biệt phiên tại Keycloak, phiên của ứng dụng và các token đã phát hành. Không nên suy luận rằng một thao tác đăng xuất luôn làm mọi bản sao access token mất hiệu lực ngay lập tức.

### 5.2. Chính sách xác thực chung

Thay vì để từng ứng dụng tự đặt quy trình đăng nhập, hệ thống có thể quản trị tập trung các yêu cầu xác thực. Ví dụ học tập: nhân viên thông thường dùng một chính sách, còn thao tác quản trị nhạy cảm yêu cầu mức xác thực cao hơn.

Điểm quan trọng khi phân tích yêu cầu là xác định **ai cần xác thực mạnh hơn, khi nào và với bằng chứng nào**. Chỉ ghi “bật MFA” chưa diễn tả đủ trải nghiệm đăng ký yếu tố, khôi phục truy cập và quy trình hỗ trợ tài khoản mất yếu tố.

### 5.3. Kết nối nguồn danh tính hiện có

Hai nhu cầu dễ bị gọi chung là “đăng nhập bằng hệ thống khác”:

- **Identity brokering:** Keycloak chuyển quá trình xác thực sang một nhà cung cấp danh tính bên ngoài rồi tiếp nhận kết quả.
- **User federation:** Keycloak kết nối với nguồn người dùng như LDAP hoặc Active Directory để sử dụng danh tính hiện có.

Keycloak hỗ trợ hai hướng này; phần giới thiệu của [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) phân biệt các năng lực brokering và federation.

Ví dụ, doanh nghiệp đã quản lý nhân viên trong thư mục tập trung có thể muốn giữ nguồn đó làm nơi quản trị chính. Một đối tác đã có nhà cung cấp OIDC riêng lại cần một quan hệ tin cậy giữa hai hệ thống. Lựa chọn phải bắt đầu từ nguồn danh tính và chủ sở hữu vòng đời tài khoản.

### 5.4. Quản trị vai trò và nhóm nhất quán

Một nhóm hỗ trợ có thể được gán vai trò chung thay vì gán từng quyền lặp lại cho từng thành viên. Khi nhân viên chuyển bộ phận, thay đổi quan hệ nhóm giúp giảm thao tác thủ công.

Tuy nhiên, cần phân biệt trạng thái cấu hình hiện tại với thông tin đã nằm trong token được phát hành trước đó. Nếu API chỉ đọc quyền từ token còn hạn, việc đổi role trong hệ thống danh tính chưa chắc lập tức thay đổi kết quả của mọi yêu cầu. Yêu cầu thu hồi quyền nhanh cần được thiết kế cùng chiến lược phiên và token.

### 5.5. Quản lý vòng đời tài khoản và phiên

Danh tính có vòng đời: được tạo, được cấp quyền, thay đổi trách nhiệm, bị tạm khóa hoặc ngừng hoạt động. Với ví dụ nhân viên nghỉ việc, quy trình cần trả lời:

1. Nguồn nào phát sinh sự kiện nghỉ việc?
2. Tài khoản được khóa ở đâu và đồng bộ theo cơ chế nào?
3. Phiên hiện tại được xử lý thế nào?
4. Các dịch vụ đang chấp nhận token cũ trong bao lâu?
5. Có bằng chứng nào chứng minh việc thu hồi truy cập đã hoàn tất?

Một nền tảng IAM tập trung giúp tổ chức các thao tác này, nhưng tính đầy đủ vẫn phụ thuộc vào quy trình và cách các ứng dụng tích hợp.

### 5.6. Danh tính cho dịch vụ tự động

Không phải mọi chủ thể đều là người dùng trên trình duyệt. Tác vụ đồng bộ vận chuyển cần truy cập API bằng danh tính dịch vụ và quyền giới hạn theo công việc của nó.

Trong mô hình này cần phân biệt quyền của dịch vụ với quyền của người dùng mà dịch vụ có thể thay mặt. Tài khoản quản trị dùng chung cho mọi tác vụ sẽ làm mất khả năng giới hạn phạm vi và truy vết trách nhiệm.

## 6. OIDC, OAuth 2.0 và SAML liên quan thế nào?

| Giao thức | Trọng tâm cần nhớ khi nhập môn |
|---|---|
| OAuth 2.0 | Khuôn khổ ủy quyền truy cập tài nguyên; access token được dùng để truy cập tài nguyên phù hợp |
| OpenID Connect — OIDC | Lớp danh tính xây dựng trên OAuth 2.0, cho phép client xác minh thông tin xác thực người dùng |
| SAML 2.0 | Trao đổi thông tin xác thực và thuộc tính bằng assertion theo giao thức SAML |

OIDC định nghĩa ID token cho thông tin về quá trình xác thực và danh tính người dùng. Access token có mục đích truy cập tài nguyên. Hai loại token có đối tượng nhận và quy tắc kiểm tra khác nhau; API không nên mặc định nhận ID token thay cho access token. Đây là sự phân biệt cốt lõi trong [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

Một luồng đăng nhập OIDC minh họa ở mức khái niệm:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Ứng dụng
    participant K as Keycloak
    participant A as API
    U->>C: Mở trang cần đăng nhập
    C->>K: Khởi tạo yêu cầu xác thực qua trình duyệt
    K->>U: Thực hiện xác thực theo chính sách
    K-->>C: Trả authorization code qua trình duyệt
    C->>K: Đổi code lấy token theo cấu hình client
    K-->>C: Trả token
    C->>A: Gọi API kèm access token
    A->>A: Kiểm tra token và quyền trên tài nguyên
    A-->>C: Kết quả được phép hoặc từ chối
```

Sơ đồ lược bỏ các tham số và kiểm tra giao thức để tập trung vào trách nhiệm. Khi triển khai, ứng dụng phải dùng thư viện giao thức phù hợp và thực hiện đầy đủ các kiểm tra cần thiết. Việc chọn loại ứng dụng, cách bảo vệ code, nơi lưu token và cách xác minh token là nội dung thiết kế tiếp theo, không thể suy ra chỉ từ tên giao thức.

## 7. Phân chia trách nhiệm qua một yêu cầu cụ thể

Giả sử nhân viên Lan có vai trò `support-agent` và gửi yêu cầu đọc đơn hàng `order-92`.

| Bước | Câu hỏi phải trả lời | Nơi có thông tin phù hợp |
|---|---|---|
| Xác thực | Người dùng đã chứng minh danh tính theo chính sách chưa? | Hệ thống danh tính và luồng xác thực |
| Kiểm tra thông tin truy cập | Token hợp lệ, còn hạn và dành cho API này không? | Bộ phận bảo vệ API |
| Quyền chức năng | `support-agent` có được đọc đơn hàng không? | Chính sách quyền đã định nghĩa |
| Quyền dữ liệu | Lan có được xem đơn hàng thuộc đơn vị này không? | Dữ liệu nghiệp vụ và ngữ cảnh truy cập |
| Ghi nhận | Có thể truy vết ai đã xem dữ liệu và khi nào không? | Nhật ký ứng dụng kết hợp sự kiện danh tính |

Ví dụ giả mã độc lập ngôn ngữ:

```text
readOrder(request):
    identity = validateAccessToken(request.authorization)
    requirePermission(identity, "order:read")
    order = loadOrder(request.orderId)
    requireAllowedOrganization(identity, order.organizationId)
    recordAccess(identity.subject, order.id)
    return allowedOrderFields(order, identity)
```

Giả mã cho thấy kiểm tra danh tính là một mắt xích trong kiểm soát truy cập. Trường hợp Lan đăng nhập thành công nhưng thuộc đơn vị khác vẫn phải bị từ chối nếu chính sách không cho phép.

## 8. Khi nào mô hình tập trung đem lại giá trị?

Trong ví dụ thương mại, lợi ích rõ hơn khi có nhiều ứng dụng, nhiều nhóm phát triển hoặc nhiều nguồn danh tính. Chính sách dùng chung và khả năng tích hợp theo giao thức giúp giảm việc giải quyết lặp lại một bài toán ở nhiều nơi.

Đổi lại, nền tảng danh tính trở thành thành phần hạ tầng quan trọng. Nhóm triển khai phải tính đến vận hành, sao lưu, nâng cấp, giám sát và khả năng phục hồi. Việc một API kiểm tra JWT cục bộ tiếp tục phục vụ được trong một khoảng thời gian không có nghĩa toàn hệ thống không phụ thuộc vào Keycloak: đăng nhập mới, cấp token mới hoặc thao tác quản trị vẫn có thể cần dịch vụ này.

Khi đánh giá một dự án, có thể bắt đầu bằng các câu hỏi cụ thể:

- Có bao nhiêu ứng dụng cùng dùng danh tính và chính sách?
- Ai sở hữu dữ liệu người dùng và quyết định khóa tài khoản?
- Có cần tích hợp danh tính đối tác, thư mục nhân viên hay tài khoản khách hàng?
- Quyền nằm ở cấp chức năng, tài nguyên, tenant hay kết hợp nhiều cấp?
- Sau khi khóa tài khoản, thời gian chấp nhận truy cập còn lại được phép là bao lâu?
- Ai chịu trách nhiệm vận hành hệ thống danh tính và xử lý sự cố đăng nhập?

Câu trả lời xác định phạm vi IAM cần thiết và ranh giới trách nhiệm của các hệ thống liên quan.

## 9. Tự kiểm tra sự hiểu biết

**Tình huống 1:** Khách hàng A đăng nhập hợp lệ và đổi URL để xem đơn của khách hàng B. Keycloak đã xác thực A; API vẫn cần kiểm tra quan hệ sở hữu đơn hàng và từ chối nếu không đủ quyền.

**Tình huống 2:** Tổ chức đã có nhà cung cấp OIDC cho nhân viên và muốn các ứng dụng mới dùng chung danh tính. Cần phân tích quan hệ brokering, ánh xạ tài khoản và chính sách tin cậy; không mặc định phải sao chép mật khẩu sang một cơ sở dữ liệu mới.

**Tình huống 3:** Quản trị viên bỏ role của một nhân viên, nhưng API vẫn chấp nhận access token cũ. Cần xem cách API lấy quyền, thời hạn token và cơ chế thu hồi; việc đổi role và hiệu lực của token đã phát hành là hai thời điểm khác nhau.

**Tình huống 4:** Một tác vụ đêm cần cập nhật vận chuyển. Chủ thể thích hợp là danh tính dịch vụ với quyền theo tác vụ; không nên đồng nhất tác vụ này với phiên đăng nhập của một nhân viên.

Sau bài học, người học cần giải thích được Keycloak đóng vai trò gì, phân biệt được xác thực với phân quyền và chỉ ra ứng dụng còn phải kiểm tra điều gì sau khi nhận kết quả từ nền tảng danh tính.