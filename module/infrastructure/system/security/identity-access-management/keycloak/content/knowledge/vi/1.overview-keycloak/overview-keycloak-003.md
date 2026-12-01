# Đăng nhập một lần, xác thực và phân quyền trong hệ thống

Một nhân viên mở cổng nhân sự, xem hóa đơn rồi truy cập hệ thống hỗ trợ khách hàng. Cả ba ứng dụng có thể dùng Keycloak làm điểm đăng nhập tập trung. Người dùng thường chỉ nhập thông tin xác thực ở lần đầu, nhưng quyền xem hồ sơ nhân sự, duyệt hóa đơn hay xử lý yêu cầu hỗ trợ vẫn phải được xét riêng trong từng ứng dụng.

Để thiết kế đúng, cần tách ba câu hỏi: **người gọi là ai**, **có cần xác thực lại hay không** và **người gọi được thực hiện thao tác nào trên tài nguyên nào**. Keycloak giúp tập trung danh tính và chính sách đăng nhập; các ứng dụng và API tiếp tục chịu trách nhiệm thực thi quyền truy cập của chúng.

## 1. Ba khái niệm có quan hệ nhưng khác trách nhiệm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong hệ thống |
| --- | --- | --- |
| Xác thực — authentication | Người dùng hoặc dịch vụ có chứng minh được danh tính không? | Nhân viên đăng nhập bằng mật khẩu và OTP tại Keycloak |
| Đăng nhập một lần — Single Sign-On, SSO | Kết quả xác thực trước có thể được dùng cho một ứng dụng khác trong phạm vi tin cậy không? | Mở ứng dụng hóa đơn sau khi đã đăng nhập cổng nhân sự |
| Phân quyền — authorization | Danh tính này có được phép làm thao tác hiện tại trên tài nguyên cụ thể không? | Chỉ người có quyền duyệt và đúng đơn vị mới được duyệt hóa đơn |

Xác thực thành công không tạo ra quyền truy cập mọi nơi. SSO cũng không có nghĩa là tất cả ứng dụng dùng một cookie, một token hay một tập quyền giống nhau.

Ví dụ, Lan đã đăng nhập thành công và có quyền `invoice-view`. Khi Lan gọi thao tác duyệt hóa đơn, API vẫn phải từ chối nếu thiếu `invoice-approve`, dù phiên SSO còn hiệu lực.

## 2. Keycloak đứng ở đâu trong kiến trúc?

Trong một tích hợp OIDC thông thường, Keycloak đóng vai trò OpenID Provider và authorization server. Ứng dụng tương tác với Keycloak dưới danh tính client đã đăng ký. API bảo vệ tài nguyên nhận access token và thực hiện kiểm tra phù hợp trước khi cho truy cập. Với SAML, ứng dụng tích hợp như một Service Provider và nhận assertion theo giao thức tương ứng.

Keycloak hỗ trợ OAuth 2.0, OpenID Connect và SAML để tích hợp ứng dụng thuộc nhiều nền tảng. Việc đăng ký client và bật hỗ trợ giao thức trong ứng dụng là hai phần riêng của tích hợp. Xem [hướng dẫn tích hợp ứng dụng và dịch vụ của Keycloak](https://www.keycloak.org/securing-apps/overview).

```mermaid
flowchart LR
    U[Người dùng và trình duyệt] --> A[Ứng dụng nhân sự]
    U --> B[Ứng dụng hóa đơn]
    A <-->|OIDC hoặc SAML| K[Keycloak]
    B <-->|OIDC hoặc SAML| K
    B -->|Access token| R[API hóa đơn]
    R --> P[Kiểm tra quyền và dữ liệu nghiệp vụ]
```

Một hệ thống có thể dùng ứng dụng web, ứng dụng di động, công cụ dòng lệnh và các dịch vụ tự động cùng kết nối tới nền tảng danh tính. Mỗi loại client có khả năng bảo vệ credential và cách tương tác khác nhau; không sao chép cấu hình một client sang tất cả loại ứng dụng.

Các thành phần cần phân biệt:

- **Realm**: phạm vi quản lý người dùng, client, role và nhiều chính sách xác thực của Keycloak. SSO giữa các ứng dụng thông thường được thiết kế trong cùng realm; không mặc định lan sang realm khác.
- **Client**: đăng ký của ứng dụng hoặc dịch vụ với Keycloak, gồm các thông tin như giao thức và địa chỉ chuyển hướng hợp lệ.
- **Người dùng**: danh tính có thể được quản lý trực tiếp hoặc liên kết với nguồn danh tính khác.
- **Resource server/API**: nơi giữ dữ liệu và thực thi chính sách truy cập tài nguyên.

## 3. Xác thực: chứng minh danh tính theo chính sách

Một lần đăng nhập có thể gồm nhiều bước, chẳng hạn nhập mật khẩu, xác nhận OTP, dùng WebAuthn hoặc chuyển tới nhà cung cấp danh tính bên ngoài. Cấu hình cụ thể phụ thuộc chính sách và khả năng được bật trên môi trường đang dùng.

Keycloak điều phối luồng xác thực và quản lý kết quả theo phiên. Ứng dụng không cần tự thu mật khẩu Keycloak trong một form riêng khi sử dụng luồng chuyển hướng tiêu chuẩn. Điều này giúp giảm số nơi tiếp xúc với credential, nhưng ứng dụng vẫn phải xử lý callback và phiên của chính nó an toàn.

Phải phân biệt hai đối tượng được xác thực:

| Đối tượng | Bằng chứng điển hình | Ý nghĩa |
| --- | --- | --- |
| Người dùng | Mật khẩu, OTP, WebAuthn hoặc kết quả từ IdP liên kết | Xác định người đang sử dụng ứng dụng |
| Client | Client secret hoặc phương thức xác thực client phù hợp | Xác định ứng dụng đang trao đổi với server |

Client được xác thực thành công không đồng nghĩa có một người dùng vừa đăng nhập. Tác vụ máy với máy có thể sử dụng danh tính dịch vụ và quyền được cấp cho chính dịch vụ đó, không có phiên trình duyệt của con người.

Đồng thời, một phiên đã xác thực bằng mật khẩu chưa chắc đáp ứng yêu cầu của thao tác nhạy cảm. Ví dụ chuyển tiền có thể cần xác thực mới hoặc mức xác thực cao hơn. Khi thiết kế cơ chế step-up, phải gắn yêu cầu của thao tác với bằng chứng mà ứng dụng kiểm chứng được; không chỉ kiểm tra rằng người dùng từng bật MFA.

## 4. SSO hoạt động qua phiên tập trung như thế nào?

Giả sử cổng nhân sự và ứng dụng hóa đơn cùng tin cậy một realm Keycloak.

### Lần đầu mở cổng nhân sự

1. Người dùng truy cập cổng nhân sự và chưa có phiên ứng dụng.
2. Cổng chuyển trình duyệt tới endpoint đăng nhập của Keycloak theo giao thức được cấu hình.
3. Keycloak yêu cầu người dùng hoàn thành xác thực.
4. Sau khi xác thực thành công, Keycloak thiết lập trạng thái phiên SSO và trả kết quả về client.
5. Client kiểm chứng phản hồi, hoàn tất trao đổi cần thiết và tạo phiên cục bộ của cổng nhân sự.

Với Authorization Code Flow, kết quả trả về trình duyệt là authorization code. Client trao đổi code tại token endpoint; access token và ID token không phải là một giá trị duy nhất dùng thay thế cho nhau.

### Sau đó mở ứng dụng hóa đơn

1. Ứng dụng hóa đơn chưa có phiên cục bộ nên vẫn bắt đầu yêu cầu đăng nhập riêng tới Keycloak.
2. Khi trình duyệt tới Keycloak, server có thể nhận ra phiên SSO còn hợp lệ.
3. Nếu chính sách và yêu cầu hiện tại cho phép, Keycloak hoàn tất đăng nhập mà không yêu cầu nhập lại credential.
4. Ứng dụng hóa đơn kiểm chứng kết quả rồi thiết lập phiên cục bộ của chính nó.

**SSO tái sử dụng trạng thái xác thực tại điểm danh tính trung tâm.** Ứng dụng thứ hai vẫn tham gia giao thức và có phiên riêng. Không cần chia sẻ cookie phiên của cổng nhân sự cho ứng dụng hóa đơn.

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant A as Cổng nhân sự
    participant K as Keycloak
    participant B as Ứng dụng hóa đơn
    U->>A: Truy cập lần đầu
    A-->>U: Chuyển tới Keycloak
    U->>K: Yêu cầu đăng nhập
    K-->>U: Yêu cầu xác thực
    U->>K: Hoàn tất xác thực
    K-->>U: Kết quả về client A
    U->>A: Callback
    A-->>U: Phiên ứng dụng A
    U->>B: Mở ứng dụng B
    B-->>U: Chuyển tới Keycloak
    U->>K: Yêu cầu đăng nhập, có phiên SSO
    K-->>U: Kết quả về client B nếu chính sách cho phép
    U->>B: Callback
    B-->>U: Phiên ứng dụng B
```

Có phiên SSO không bảo đảm luôn bỏ qua mọi tương tác. Người dùng có thể phải xác thực lại, chấp thuận yêu cầu, thực hiện required action hoặc đáp ứng mức xác thực mới. Phiên hết hạn và các hạn chế của trình duyệt cũng ảnh hưởng trải nghiệm; đặc biệt, không đánh đồng chuyển hướng đăng nhập thông thường với silent SSO trong iframe.

## 5. Ba vòng đời cần quản lý riêng

| Thành phần | Vai trò | Điều không nên suy ra |
| --- | --- | --- |
| Phiên SSO tại Keycloak | Giữ trạng thái đăng nhập trung tâm và quan hệ với các client | Phiên này còn thì mọi API đều cho phép truy cập |
| Phiên cục bộ của ứng dụng | Ghi nhận trạng thái của người dùng trong một ứng dụng | Xóa cookie ứng dụng chắc chắn đã kết thúc SSO |
| Token | Mang bằng chứng danh tính hoặc quyền truy cập theo loại token | Token hết hạn đồng nghĩa người dùng phải nhập lại mật khẩu ngay |

Phiên SSO có thể còn trong khi access token đã hết hạn. Tùy luồng và cấu hình, client có thể lấy token mới bằng cơ chế thích hợp. Ngược lại, một JWT access token đã phát hành có thể vẫn được API chấp nhận đến khi hết hạn nếu API chỉ xác minh cục bộ và không có cơ chế vô hiệu hóa bổ sung.

Vì vậy, thiết kế logout phải trả lời rõ: kết thúc phiên ứng dụng nào, phiên Keycloak nào và các client khác được thông báo bằng cách nào. Việc đổi mật khẩu, thu hồi phiên và tác động tới token đã phát hành cần được kiểm chứng theo loại token, chính sách và cách API xác minh.

Keycloak có cơ chế quản lý phiên, thời hạn phiên/token, cùng role và group. Các cấu hình này phải được đối chiếu với cách ứng dụng sử dụng chúng thay vì coi mọi vòng đời là một. Tham khảo các phần quản lý phiên và role trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

## 6. Phân quyền: từ role đến quyết định trên tài nguyên

Keycloak có thể quản lý role cấp realm, role của từng client và group. Các thông tin được đưa vào token phụ thuộc cấu hình và phạm vi được cấp. API phải biết chính xác claim nào mang ý nghĩa gì trong hợp đồng tích hợp của mình.

Ví dụ đơn giản:

| Chủ thể | Quyền | Phạm vi dữ liệu | Hành vi được phép |
| --- | --- | --- | --- |
| Nhân viên kế toán | `invoice-view` | Đơn vị được phân công | Đọc hóa đơn của đơn vị |
| Người duyệt | `invoice-approve` | Đơn vị được phân công, dưới hạn mức | Duyệt hóa đơn phù hợp |
| Dịch vụ báo cáo | `report-read` | Dữ liệu tổng hợp được cấp | Đọc dữ liệu phục vụ báo cáo |

Một role thường chỉ là một phần của quyết định. API còn phải kiểm tra chủ sở hữu, tenant, hạn mức và trạng thái nghiệp vụ. Người có `invoice-approve` của đơn vị A không được duyệt hóa đơn đơn vị B chỉ vì URL chứa một ID hợp lệ.

```text
approveInvoice(caller, invoice):
    yêu cầu access token hợp lệ cho API hóa đơn
    yêu cầu caller có quyền invoice-approve
    yêu cầu caller được truy cập đơn vị sở hữu invoice
    yêu cầu invoice đang ở trạng thái chờ duyệt
    yêu cầu số tiền nằm trong hạn mức caller
    cho phép thao tác và ghi audit event phù hợp
```

Đây là mã giả mô tả chính sách, không phải mã xác minh token để sao chép trực tiếp vào production. Các điều kiện phải được thực thi tại phía server cho mọi đường truy cập liên quan.

Nếu dùng Keycloak Authorization Services, hệ thống có thêm mô hình tài nguyên, phạm vi và chính sách để tổ chức quyết định quyền. Tuy nhiên, ứng dụng/API vẫn phải tích hợp việc đánh giá và thực thi; bật tính năng tại Keycloak không tự bảo vệ các endpoint chưa được nối vào cơ chế đó.

## 7. Token và phiên không thay thế việc kiểm tra tại API

Trong tích hợp OIDC, cần giữ đúng mục đích của mỗi bằng chứng:

- **ID token** hướng tới client để cung cấp kết quả xác thực người dùng. Không sử dụng mặc định như access token để gọi mọi API.
- **Access token** phục vụ truy cập resource server trong phạm vi được cấp. API phải kiểm tra token theo hợp đồng của mình.
- **Refresh token**, nếu được cấp cho luồng đó, dùng tại token endpoint để lấy token mới. Không đưa refresh token tới API nghiệp vụ.

Với access token dạng JWT, việc giải mã payload chỉ giúp đọc dữ liệu; chưa chứng minh token đáng tin. API cần xác minh chữ ký bằng khóa tin cậy, issuer, audience mong đợi, thời hạn và những ràng buộc liên quan của hồ sơ giao thức. Sau đó mới dùng claim đáng tin làm đầu vào cho quyết định phân quyền.

Token hợp lệ về mặt mật mã vẫn có thể không đủ quyền cho thao tác. Token được phát hành cho API A cũng không mặc nhiên hợp lệ tại API B. Không dùng một `client_id` xuất hiện trong payload làm bằng chứng rằng audience đã đúng.

Trường hợp token thiếu, hết hạn hoặc không hợp lệ thường tương ứng lỗi xác thực như HTTP 401. Trường hợp đã xác định danh tính hợp lệ nhưng không đủ quyền thường tương ứng HTTP 403. Cách trả lỗi cuối cùng còn phụ thuộc giao thức và thiết kế API; thông điệp không nên làm lộ token hoặc dữ liệu nhạy cảm.

## 8. Tình huống xuyên suốt: cổng nhân sự và ứng dụng hóa đơn

Giả sử Lan thuộc phòng kinh doanh, có quyền xem hồ sơ cá nhân và xem hóa đơn của nhóm. Minh thuộc kế toán và có thêm quyền duyệt hóa đơn trong hạn mức.

| Tình huống | Xác thực/SSO | Kết quả phân quyền mong đợi |
| --- | --- | --- |
| Lan mở cổng nhân sự lần đầu | Hoàn tất xác thực theo chính sách | Đọc hồ sơ được phép |
| Lan mở ứng dụng hóa đơn ngay sau đó | Có thể dùng phiên SSO, không nhập lại credential | Chỉ đọc hóa đơn thuộc phạm vi của Lan |
| Lan gọi API duyệt hóa đơn | Phiên hoặc token vẫn có thể hợp lệ | Từ chối vì thiếu quyền duyệt |
| Minh duyệt hóa đơn đơn vị khác | Đã đăng nhập và có role duyệt | Từ chối vì sai phạm vi dữ liệu |
| Minh duyệt khoản vượt hạn mức | Đã đăng nhập | Yêu cầu quy trình phù hợp hoặc từ chối theo nghiệp vụ |
| Một token có chữ ký đúng nhưng sai audience gọi API | Có token từ Keycloak | Từ chối ngay ở bước xác minh token |

Bảng này thể hiện lợi ích của việc tách lớp: thay đổi trải nghiệm SSO không làm mất kiểm soát truy cập, còn thay đổi quy tắc duyệt hóa đơn không buộc từng ứng dụng xây lại hệ thống mật khẩu.

## 9. Những nhầm lẫn dễ làm hỏng thiết kế

### Chỉ ẩn nút trên giao diện là đã phân quyền

Ẩn nút giúp trải nghiệm rõ hơn, nhưng người gọi vẫn có thể gửi HTTP request trực tiếp. API phải kiểm tra quyền độc lập với giao diện.

### SSO có nghĩa là chia sẻ một access token giữa mọi ứng dụng

Mỗi client có cấu hình và phạm vi riêng. Token phải phù hợp đối tượng nhận và mục đích sử dụng. Việc tái sử dụng token rộng hơn thiết kế làm tăng phạm vi ảnh hưởng khi token bị lộ.

### Đăng nhập thành công thì được tin mọi claim trong mọi token

Phải kiểm chứng token đúng loại, đúng issuer và đúng nơi nhận trước khi sử dụng claim. Không tin token lấy từ URL tùy ý hoặc chỉ vì payload trông giống dữ liệu của Keycloak.

### Xóa phiên ở Keycloak làm mọi JWT lập tức biến mất

Token đã phát hành là dữ liệu mà client có thể còn giữ. Hiệu lực thực tế phụ thuộc thời hạn và cơ chế xác minh/thu hồi. Các thao tác đặc quyền cần thiết kế riêng mức độ cập nhật quyền có thể chấp nhận.

### Mọi hệ thống dùng Keycloak đều tự có cùng SSO

Realm, client, trust relationship, luồng đăng nhập và môi trường trình duyệt đều phải khớp thiết kế. Các realm độc lập không tự chia sẻ phiên chỉ vì chạy trên cùng cụm server.

## 10. Tự kiểm tra mô hình trước khi cấu hình

Với một ứng dụng bất kỳ, hãy trả lời các câu hỏi sau:

1. Ai là người dùng, client và API giữ tài nguyên?
2. Keycloak xác thực người dùng trực tiếp hay liên kết tới IdP khác?
3. Các ứng dụng nào cùng tham gia phạm vi SSO và bằng chứng tin cậy của chúng là gì?
4. Ứng dụng tạo phiên cục bộ ở đâu, thời hạn bao lâu và logout tác động tới những phiên nào?
5. API kỳ vọng issuer, audience và loại token nào?
6. Quyền nào đến từ role/claim, điều kiện nào chỉ có trong dữ liệu nghiệp vụ?
7. Quyết định truy cập được thực thi tại vị trí nào ở phía server?
8. Khi người dùng bị khóa, role bị thu hồi hoặc token bị lộ, mất bao lâu để yêu cầu mới bị từ chối?

Một mô hình đạt yêu cầu phải giải thích được cả trường hợp được phép và bị từ chối. Đặc biệt, cần kiểm chứng tình huống người dùng đã đăng nhập, token còn hợp lệ nhưng truy cập sai tài nguyên: đó là nơi ranh giới giữa xác thực, SSO và phân quyền bộc lộ rõ nhất.