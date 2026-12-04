# Người dùng, ứng dụng và tài khoản dịch vụ

Trong một hệ thống OAuth 2.0 và OpenID Connect (OIDC), người dùng, ứng dụng và tài khoản dịch vụ là những chủ thể khác nhau. Người dùng là một con người có thể đăng nhập và chấp thuận quyền; ứng dụng là phần mềm yêu cầu quyền và gọi API; tài khoản dịch vụ hoặc danh tính workload đại diện cho một thành phần phần mềm hoạt động tự động. Nếu gộp các danh tính này thành một khái niệm, hệ thống dễ cấp nhầm quyền, ghi nhận sai ai đã thực hiện hành động và để lộ thông tin xác thực có phạm vi quá rộng.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, đồng thời tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ. Nội dung ở đây áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Vì sao phải phân biệt người dùng, ứng dụng và tài khoản dịch vụ?

Hãy xét một ứng dụng quản lý công việc. Nhân viên đăng nhập vào ứng dụng bằng tài khoản công ty, kết nối lịch cá nhân để ứng dụng đọc thời gian bận, còn một tiến trình nền định kỳ gửi thông báo đến hệ thống nhắn tin.

Trong tình huống này có ít nhất ba danh tính:

- **Người dùng** là nhân viên đang sử dụng ứng dụng. Danh tính của người dùng cho biết ai đăng nhập và ai có thể chấp thuận quyền truy cập dữ liệu của mình.
- **Ứng dụng** là phần mềm quản lý công việc đã đăng ký với Authorization Server. `client_id` xác định ứng dụng trong giao thức OAuth.
- **Tài khoản dịch vụ hoặc danh tính workload** đại diện cho tiến trình nền gửi thông báo. Danh tính này cho phép hệ thống nhận diện và giới hạn quyền của một thành phần tự động.

Các danh tính có thể cùng xuất hiện trong một yêu cầu, nhưng chúng trả lời những câu hỏi khác nhau: ai đang sử dụng sản phẩm, phần mềm nào đang yêu cầu quyền, và thành phần máy chủ nào đang thực hiện công việc tự động. Khi API nhận một access token, nó cần biết token đại diện cho quyền của người dùng, của ứng dụng hay một ngữ cảnh kết hợp theo hợp đồng của hệ thống.

Một nguyên tắc nền tảng là **mỗi danh tính có vòng đời, thông tin xác thực và quyền riêng**. Mật khẩu người dùng không phải client secret; `client_id` không phải user ID; khóa của một workload không phải thông tin đăng nhập của nhân viên. Tách biệt các danh tính giúp thu hồi hoặc thay thế một danh tính mà không buộc phải vô hiệu hóa các danh tính khác.

## 2. Các khái niệm danh tính và vai trò OAuth

### Người dùng và tài khoản người dùng

**Người dùng (user)** là con người hoặc chủ thể cuối cùng tương tác với ứng dụng. **Tài khoản người dùng (user account)** là bản ghi mà một hệ thống dùng để quản lý người đó: thông tin đăng nhập, trạng thái, thuộc tính hồ sơ, tổ chức, vai trò và các thiết lập bảo mật.

Một người có thể có nhiều tài khoản ở các hệ thống khác nhau. Tài khoản trong hệ thống nhân sự, tài khoản tại nhà cung cấp danh tính và hồ sơ trong một ứng dụng có thể liên kết với cùng một người nhưng có ID và quy tắc vòng đời khác nhau. Vì vậy, không nên giả định email, tên hiển thị hoặc một ID nội bộ ở hệ thống này là định danh toàn cục cho người đó.

Trong OAuth, người dùng thường đóng vai trò **Resource Owner** (chủ sở hữu tài nguyên) khi họ có quyền cấp cho client quyền truy cập dữ liệu của mình. Resource Owner là vai trò trong giao thức, không nhất thiết luôn là một cá nhân; tài nguyên có thể thuộc một tổ chức hoặc chủ thể khác tùy mô hình của hệ thống.

### Ứng dụng khách (client application)

**Client** là phần mềm khởi tạo yêu cầu cấp quyền và sử dụng token để gọi tài nguyên được bảo vệ. Client được đăng ký với Authorization Server và có một `client_id` để server nhận diện cấu hình của ứng dụng, chẳng hạn redirect URI, loại client và chính sách cấp quyền.

`client_id` định danh ứng dụng, không định danh người dùng đang mở ứng dụng. Nếu một nghìn nhân viên dùng cùng một ứng dụng SaaS, họ thường cùng đi qua một client registration, dù mỗi người có tài khoản và quyền trên dữ liệu riêng. Ngược lại, cùng một người có thể dùng nhiều client khác nhau để truy cập cùng một dịch vụ.

OAuth phân loại client theo khả năng giữ bí mật thông tin xác thực của client:

- **Public client** không thể giữ bí mật cố định trước người sử dụng hoặc bên có thể kiểm tra chương trình. Ứng dụng chạy trong trình duyệt và ứng dụng native trên thiết bị người dùng thường thuộc nhóm này. Không nhúng một `client_secret` rồi coi nó là bí mật được bảo vệ.
- **Confidential client** có môi trường có thể bảo vệ thông tin xác thực, thường là backend do tổ chức vận hành. Client có thể xác thực với Authorization Server bằng phương thức được hỗ trợ, chẳng hạn client secret được lưu an toàn, chứng thư hoặc cơ chế xác thực client mạnh hơn.

Phân loại này nói về khả năng bảo vệ thông tin xác thực của ứng dụng, không nói ứng dụng có đáng tin hay người dùng có quyền gì. Một confidential client vẫn có thể yêu cầu scope quá rộng; một public client vẫn có thể triển khai Authorization Code với PKCE an toàn nếu tuân thủ các yêu cầu của giao thức.

### Tài khoản dịch vụ và danh tính workload

**Tài khoản dịch vụ (service account)** là một danh tính không đại diện trực tiếp cho con người, được cấp cho một ứng dụng backend, tiến trình, tác vụ định kỳ hoặc workload cần truy cập tài nguyên. Một số nền tảng gọi danh tính này là service principal, machine identity hoặc workload identity. Tên gọi và cách lưu trữ phụ thuộc nền tảng, nhưng mục đích chung là nhận diện một thành phần tự động và giới hạn quyền của nó.

Ví dụ, một tiến trình tổng hợp báo cáo có thể cần đọc dữ liệu từ kho báo cáo mỗi đêm. Tiến trình nên có danh tính riêng với quyền đọc đúng tập dữ liệu cần thiết. Không nên dùng tài khoản cá nhân của quản trị viên để chạy tác vụ nền, vì khi nhân viên đổi vị trí hoặc nghỉ việc, hoạt động tự động có thể bị gián đoạn hoặc tiếp tục với quyền không còn phù hợp.

Tài khoản dịch vụ và OAuth client có liên quan nhưng không phải lúc nào cũng là một đối tượng. `client_id` xác định một client registration trong Authorization Server; service account là danh tính workload hoặc chủ thể mà hệ thống gắn quyền. Một nhà cung cấp có thể ánh xạ chúng trực tiếp, hoặc yêu cầu client xác thực rồi phát hành token với subject đại diện cho service account. Cần đọc hợp đồng của nhà cung cấp để biết token đang đại diện cho đối tượng nào.

### Authorization Server, Resource Server và Identity Provider

**Authorization Server (AS)** tiếp nhận yêu cầu cấp quyền, áp dụng chính sách, xác thực client và phát hành token. Khi có người dùng tương tác, hệ thống này thường phối hợp với cơ chế đăng nhập và consent.

**Resource Server (RS)** là API hoặc dịch vụ bảo vệ tài nguyên. Nó nhận access token, xác minh token theo hợp đồng tin cậy và quyết định có cho phép thao tác được yêu cầu hay không.

**Identity Provider (IdP)** là hệ thống xác thực và cung cấp thông tin danh tính. Trong nhiều triển khai, IdP và Authorization Server được tích hợp hoặc do cùng một nhà cung cấp vận hành. Tuy vậy, đây là hai trách nhiệm logic khác nhau: IdP xác thực chủ thể, còn Authorization Server quyết định có cấp token với quyền nào cho client. OIDC chuẩn hóa lớp xác thực người dùng trên OAuth 2.0.

## 3. Bản đồ vai trò: ai là ai trong một yêu cầu?

| Thành phần | Câu hỏi cần trả lời | Định danh thường gặp | Trách nhiệm chính |
|---|---|---|---|
| Người dùng | Ai đang tương tác? | ID tài khoản; trong OIDC là `sub` trong phạm vi issuer | Đăng nhập, chấp thuận hoặc từ chối quyền khi được yêu cầu. |
| Client application | Phần mềm nào yêu cầu quyền? | `client_id` | Khởi tạo luồng OAuth, bảo vệ thông tin xác thực của client và sử dụng token đúng mục đích. |
| Service account/workload | Thành phần tự động nào đang chạy? | ID service principal, workload hoặc subject theo nền tảng | Xác thực workload và thực hiện tác vụ với quyền giới hạn. |
| Authorization Server | Ai quyết định phát hành token? | Issuer (`iss`) và cấu hình client | Xác minh yêu cầu, áp dụng chính sách, phát hành hoặc thu hồi token. |
| Resource Server | Ai bảo vệ API/tài nguyên? | Audience hoặc resource identifier | Xác minh access token và kiểm tra quyền đối với tài nguyên cụ thể. |

Không phải token nào cũng chứa tất cả các định danh trên. Một access token có thể là chuỗi opaque, hoặc có cấu trúc với các claim theo profile của nhà cung cấp. Cần dựa vào đặc tả token và cấu hình tin cậy thay vì đoán danh tính từ tên trường hoặc nội dung có vẻ dễ hiểu.

## 4. Hai mô hình cấp quyền: delegated và app-only

Một trong những ranh giới quan trọng nhất là phân biệt quyền được cấp thay mặt người dùng với quyền của chính ứng dụng/dịch vụ.

### Quyền được ủy quyền bởi người dùng (delegated access)

Trong mô hình delegated, người dùng đăng nhập và cho phép client truy cập tài nguyên trong phạm vi được chấp thuận. Client là ứng dụng đang thực hiện lời gọi, còn người dùng là chủ thể mà quyền truy cập được ủy quyền thay mặt. Authorization Server có thể cấp scope tương ứng với quyền mà người dùng và chính sách cho phép.

Ví dụ: nhân viên kết nối lịch với ứng dụng quản lý công việc. Ứng dụng cần đọc thời gian bận để đề xuất lịch họp. Nhân viên chấp thuận scope chỉ đọc; ứng dụng gọi API lịch bằng access token được cấp. API phải kiểm tra cả quyền được thể hiện trong token và quyền của nhân viên đối với lịch cụ thể.

Authorization Code thường được dùng cho luồng tương tác này. Client tạo `state` và PKCE verifier/challenge, đưa người dùng đến authorization endpoint, nhận authorization code tại redirect URI rồi đổi code tại token endpoint. Với public client, PKCE đặc biệt quan trọng vì ứng dụng không thể giữ một client secret cố định an toàn.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client application
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Chọn kết nối dữ liệu
    C->>AS: Yêu cầu quyền với scope và PKCE
    AS->>U: Đăng nhập và consent nếu cần
    AS-->>C: Authorization code qua redirect
    C->>AS: Đổi code kèm code_verifier
    AS-->>C: Access token được cấp
    C->>RS: Gọi API với access token
    RS->>RS: Xác minh token và quyền của người dùng
    RS-->>C: Trả dữ liệu được phép
```

Trong mô hình này, không nên mô tả hành động đơn giản là “người dùng gọi API” nếu trên thực tế client gửi HTTP request. Chính xác hơn: client gọi API bằng token được cấp trong ngữ cảnh ủy quyền của người dùng. Nhật ký nên ghi nhận đủ thông tin để phân biệt ứng dụng gọi, người dùng được đại diện và tài nguyên bị tác động, trong phạm vi dữ liệu token cho phép.

### Quyền của chính ứng dụng hoặc dịch vụ (app-only access)

Trong mô hình app-only, không có người dùng cuối tham gia vào yêu cầu cấp quyền. Một dịch vụ xác thực với Authorization Server bằng danh tính của chính nó và nhận access token đại diện cho client hoặc workload theo hợp đồng của nhà cung cấp. OAuth định nghĩa **Client Credentials Grant** cho trường hợp client hành động thay mặt chính mình hoặc dựa trên thỏa thuận đã thiết lập với Authorization Server.

Ví dụ: tiến trình tổng hợp báo cáo cần đọc dữ liệu tổng hợp mỗi đêm. Nó dùng danh tính workload đã đăng ký để lấy token, rồi gọi API báo cáo với quyền đọc tập dữ liệu được chỉ định. Không cần giả lập một nhân viên đang đăng nhập, và cũng không nên gắn hành động này vào tài khoản cá nhân của người vận hành.

```mermaid
sequenceDiagram
    participant W as Workload / service
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>AS: Xác thực client và yêu cầu token
    AS->>AS: Kiểm tra danh tính và quyền ứng dụng
    AS-->>W: Access token app-only
    W->>RS: Gọi API với access token
    RS->>RS: Xác minh token và quyền của workload
    RS-->>W: Trả kết quả được phép
```

Client Credentials phù hợp cho giao tiếp máy-với-máy khi quyền thuộc về ứng dụng/dịch vụ. Luồng này không phải cách đăng nhập một người dùng. Nếu một tác vụ cần hành động thay mặt một nhân viên, cần dùng mô hình delegated hoặc một cơ chế ủy quyền phù hợp được nhà cung cấp hỗ trợ, thay vì tự gắn tên người dùng vào yêu cầu app-only.

### So sánh hai mô hình

| Tiêu chí | Delegated access | App-only access |
|---|---|---|
| Chủ thể cấp ngữ cảnh quyền | Người dùng cùng chính sách của Authorization Server | Client/workload theo cấu hình và thỏa thuận với Authorization Server |
| Có người dùng cuối trong luồng cấp quyền? | Thường có; có thể dùng phiên đăng nhập sẵn có | Không |
| Danh tính thực hiện lời gọi HTTP | Client application | Workload/client application |
| Quyền đại diện | Quyền được ủy quyền thay mặt người dùng, kết hợp chính sách client/API | Quyền của chính ứng dụng hoặc workload |
| Luồng OAuth thường gặp | Authorization Code + PKCE | Client Credentials |
| Ví dụ | Ứng dụng đọc lịch của nhân viên đã consent | Tác vụ nền đọc kho báo cáo |
| Kiểm tra quan trọng tại API | Token hợp lệ, scope và quyền của người dùng trên tài nguyên | Token hợp lệ, quyền ứng dụng/workload và phạm vi tài nguyên |

Không nên suy luận chỉ từ tên grant rằng mọi token của một nhà cung cấp có cùng cấu trúc. Một số nền tảng biểu diễn delegated permission và application permission bằng các claim khác nhau; nền tảng khác dùng token opaque hoặc profile riêng. Resource Server phải tuân theo hợp đồng đã cấu hình.

## 5. Đọc đúng ý nghĩa của ID token và access token

OIDC bổ sung xác thực danh tính vào OAuth 2.0. Khi client yêu cầu scope `openid`, Authorization Server có thể phát hành **ID token** để client biết kết quả xác thực của người dùng. ID token được phát hành cho OIDC client (Relying Party), không phải token chung để mọi API chấp nhận.

ID token thường là JWT với một số claim quan trọng:

| Claim | Ý nghĩa | Cách hiểu an toàn |
|---|---|---|
| `iss` | Issuer đã phát hành token | Phải khớp issuer mà client tin cậy. |
| `sub` | Định danh chủ thể trong phạm vi issuer | Dùng kết hợp với `iss`; không mặc định là ID toàn cục hoặc email. |
| `aud` | Đối tượng nhận token | Phải bao gồm client OIDC dự kiến nhận ID token. |
| `azp` | Authorized party trong các trường hợp OIDC quy định | Kiểm tra khi được yêu cầu, nhất là khi audience có nhiều giá trị. |
| `iat`, `exp` | Thời điểm phát hành và hết hạn | Kiểm tra tính hợp lệ theo thời gian và chính sách. |
| `nonce` | Giá trị liên kết phản hồi với yêu cầu xác thực ban đầu | So khớp với nonce client đã gửi khi luồng yêu cầu nonce. |

Giá trị `sub` thường ổn định trong phạm vi issuer và có thể được thiết kế theo dạng public hoặc pairwise để hạn chế khả năng liên kết hoạt động của cùng người dùng giữa các client. Vì vậy, hai client có thể nhận subject khác nhau cho cùng một người theo chính sách của nhà cung cấp. Ứng dụng nên lưu cặp `(iss, sub)` làm khóa liên kết danh tính OIDC trong phạm vi phù hợp, không dùng email làm khóa chính mặc định.

**Access token** được client gửi đến Resource Server để truy cập API. Nó có thể chứa hoặc đại diện cho quyền của người dùng, của ứng dụng, hoặc một ngữ cảnh được xác định bởi profile của nhà cung cấp. Access token có thể là JWT hoặc opaque. Resource Server phải xác minh chữ ký hoặc trạng thái token, issuer, audience/resource, thời hạn và quyền cần thiết trước khi xử lý yêu cầu.

Không được coi ID token là access token, hoặc lấy access token bất kỳ để đăng nhập người dùng. ID token chứng minh thông tin xác thực trong ngữ cảnh client OIDC; access token là thông tin cấp quyền cho API. Một token có claim `sub` không tự động cho biết đó là người dùng hay service account nếu không xét loại grant và hợp đồng phát hành token.

## 6. Phân biệt các loại phiên và trạng thái quyền

Trong hệ thống có OAuth/OIDC, từ “phiên” thường được dùng cho nhiều trạng thái khác nhau. Cần tách ít nhất ba lớp:

1. **Phiên đăng nhập tại Identity Provider/Authorization Server:** cho biết người dùng đã xác thực với nhà cung cấp danh tính hay chưa. Cookie hoặc trạng thái phiên của nhà cung cấp có thể giúp người dùng không phải nhập lại mật khẩu khi quay lại.
2. **Phiên ứng dụng (application session):** cho biết trình duyệt hoặc ứng dụng đã được ứng dụng của bạn nhận diện là một phiên sử dụng hợp lệ hay chưa. Ứng dụng có thể tạo cookie phiên riêng sau khi hoàn tất OIDC.
3. **Quyền truy cập API:** được thể hiện qua access token và chính sách của Resource Server. Access token có thời hạn riêng; phiên đăng nhập ở IdP còn tồn tại không có nghĩa mọi access token vẫn còn hiệu lực.

Tương tự, danh tính workload có thể có trạng thái xác thực riêng, chẳng hạn credential hoặc chứng thư còn hiệu lực. Trạng thái của workload không phải phiên đăng nhập của người dùng. Khi người dùng đăng xuất khỏi ứng dụng, hệ thống cần xử lý phiên ứng dụng và token theo chính sách; thao tác đó không nhất thiết đăng xuất người dùng khỏi IdP hoặc chấm dứt các tác vụ nền có danh tính dịch vụ riêng.

Một số hệ thống dùng refresh token để duy trì quyền truy cập API sau khi access token hết hạn. Refresh token gắn với client và grant đã cấp; nó không đồng nghĩa với cookie đăng nhập tại IdP. Việc thu hồi refresh token, xóa phiên ứng dụng và kết thúc phiên IdP là các thao tác khác nhau, có thể được phối hợp theo chính sách đăng xuất toàn cục nhưng không nên xem là cùng một trạng thái.

## 7. Ranh giới tin cậy cần giữ

### Ranh giới giữa người dùng và client

Người dùng xác thực bằng cơ chế của nhà cung cấp danh tính. Client được nhận diện bằng `client_id` và, nếu là confidential client, bằng phương thức xác thực client. Xác thực client không thay thế xác thực người dùng; xác thực người dùng cũng không chứng minh rằng mọi yêu cầu từ một client đều hợp lệ.

Client phải chỉ nhận redirect URI đã đăng ký, dùng `state` để liên kết phản hồi và dùng PKCE cho Authorization Code. Các biện pháp này bảo vệ giao dịch cấp quyền và chống một số kiểu giả mạo hoặc đánh cắp authorization code; chúng không thay thế việc xác minh token khi gọi API.

### Ranh giới giữa client và Resource Server

Client không tự quyết định token của mình có quyền gì. Resource Server xác minh token theo issuer và audience tin cậy, kiểm tra scope hoặc quyền ứng dụng, rồi áp dụng chính sách nghiệp vụ. Không chấp nhận một token chỉ vì nó có cấu trúc JWT hoặc được ký bởi một khóa bất kỳ.

Token phải được gửi qua TLS và không đặt trong URL, log hoặc nơi có thể bị thu thập ngoài ý muốn. API chỉ nên chấp nhận token được phát hành cho chính API đó; audience của token dành cho một client hoặc API khác không tự động hợp lệ.

### Ranh giới giữa người dùng và workload

Tài khoản dịch vụ nên có chủ sở hữu vận hành rõ ràng, mục đích sử dụng, quyền tối thiểu và quy trình thu hồi. Không dùng tài khoản nhân viên cho cron job, worker, pipeline hoặc dịch vụ chạy liên tục. Khi nhân viên rời tổ chức, tài khoản cá nhân có thể bị khóa mà không làm mất danh tính của workload.

Thông tin xác thực workload cần được lưu trong hệ thống quản lý bí mật hoặc cơ chế danh tính workload phù hợp; ưu tiên credential ngắn hạn hoặc chứng minh danh tính dựa trên môi trường khi nền tảng hỗ trợ. Nếu dùng khóa hoặc secret dài hạn, phải có quy trình xoay vòng, giới hạn quyền truy cập và giám sát việc sử dụng.

### Ranh giới giữa dịch vụ gọi và dịch vụ đích

Một dịch vụ nhận yêu cầu từ client rồi gọi tiếp dịch vụ khác phải xác định rõ nó đang hành động thay mặt người dùng hay bằng danh tính của chính nó. Không chuyển tiếp access token đến một API khác nếu audience và quyền của token không được thiết kế cho API đó. Nếu cần giữ ngữ cảnh người dùng qua nhiều dịch vụ, dùng cơ chế ủy quyền hoặc token exchange được hệ thống hỗ trợ, đồng thời giới hạn audience và scope cho từng chặng.

## 8. Quyết định quyền ở Resource Server

Access token hợp lệ chỉ cho biết yêu cầu có một thông tin xác thực được chấp nhận theo hợp đồng. API vẫn cần kiểm tra quyền cụ thể. Một quyết định truy cập thường cần xét:

- **Danh tính bên gọi:** client, người dùng được đại diện hoặc workload, theo loại token và grant.
- **Tài nguyên đích:** API, tenant, hồ sơ, tệp, lịch hoặc bản ghi đang được truy cập.
- **Hành động:** đọc, tạo, sửa, xóa, phê duyệt hay thực hiện tác vụ quản trị.
- **Quyền được cấp:** scope hoặc application permission trong token, cùng các chính sách bổ sung.
- **Ngữ cảnh:** trạng thái tài khoản, quan hệ sở hữu/chia sẻ, môi trường, rủi ro và quy tắc nghiệp vụ.

Ví dụ, token có scope `calendar.events.read` có thể cho phép đọc sự kiện nói chung, nhưng không có nghĩa người dùng được đọc lịch của mọi nhân viên. API phải xác nhận lịch thuộc người dùng hoặc được chia sẻ hợp lệ. Với app-only token, API cần kiểm tra ứng dụng có được cấp quyền đọc đúng tenant hoặc tập tài nguyên đó hay không.

Đây là lý do cần ghi nhận riêng **ai là người dùng**, **ứng dụng nào gọi**, và **tài nguyên nào bị tác động**. Nhật ký kiểm toán tốt giúp truy nguyên hành động mà không làm lộ token hoặc dữ liệu nhạy cảm. Không ghi access token, refresh token, client secret hoặc mã xác thực vào log.

## 9. Ví dụ áp dụng theo nền tảng

| Bối cảnh | Danh tính cần phân biệt | Mô hình thường phù hợp |
|---|---|---|
| Ứng dụng web có backend | Người dùng, client web, backend và API đích | OIDC để xác thực người dùng; Authorization Code cho delegated access. Backend có thể là confidential client nếu bảo vệ được credential. |
| Ứng dụng mobile | Người dùng, public client cài trên thiết bị và API | Authorization Code + PKCE; không nhúng client secret cố định trong ứng dụng. |
| Ứng dụng chạy trong trình duyệt | Người dùng và public client; môi trường trình duyệt không giữ được bí mật client | Dùng luồng phù hợp cho public client, PKCE và thiết kế lưu token/phiên theo mô hình đe dọa của ứng dụng. |
| Dịch vụ nền hoặc worker | Workload identity và API đích; có thể không có người dùng | Client Credentials hoặc cơ chế workload identity được nhà cung cấp hỗ trợ. |
| Dịch vụ xử lý hành động thay người dùng | Danh tính client và ngữ cảnh người dùng được ủy quyền | Delegated token hoặc cơ chế token exchange/ủy quyền phù hợp; giới hạn audience và scope. |

Các mô hình trên là định hướng kiến trúc. Một nền tảng cụ thể có thể có quy tắc riêng về loại client, credential, audience, claim và cách lưu token. Luôn kiểm tra tài liệu giao thức và hợp đồng token của Authorization Server cùng Resource Server đang sử dụng.

## 10. Những lỗi thiết kế thường gặp

- **Dùng một tài khoản quản trị chung cho mọi tác vụ tự động.** Khi thông tin xác thực bị lộ, phạm vi ảnh hưởng rất lớn và khó xác định tiến trình nào đã sử dụng tài khoản. Mỗi workload nên có danh tính riêng và quyền tối thiểu.
- **Coi `client_id` là ID người dùng.** `client_id` nhận diện phần mềm. Nhiều người dùng có thể dùng cùng client và một người dùng có thể dùng nhiều client.
- **Coi client secret là mật khẩu người dùng.** Client secret xác thực confidential client với Authorization Server; nó không xác thực người dùng cuối.
- **Dùng Client Credentials để giả lập đăng nhập người dùng.** Grant này thể hiện quyền của client/workload. Nếu cần quyền thay mặt người dùng, phải dùng luồng delegated phù hợp.
- **Dùng ID token gọi API.** ID token dành cho OIDC client; API cần access token có audience và quyền phù hợp.
- **Tin rằng mọi `sub` đều là user ID.** `sub` mang ý nghĩa theo issuer và loại token/profile. Cần xét grant, issuer và hợp đồng phát hành trước khi diễn giải.
- **Chỉ kiểm tra scope rồi bỏ qua quyền trên tài nguyên.** Scope không thay thế kiểm tra tenant, chủ sở hữu, chia sẻ và quy tắc nghiệp vụ.
- **Chuyển tiếp token đến mọi dịch vụ phía sau.** Token có thể sai audience hoặc cấp quyền quá rộng cho dịch vụ nhận tiếp. Mỗi chặng cần token và quyền đúng mục đích.
- **Cho rằng đăng xuất ứng dụng sẽ tự thu hồi mọi quyền.** Phiên ứng dụng, phiên IdP, access token, refresh token và credential workload có vòng đời riêng; cần phối hợp chúng theo chính sách rõ ràng.

## 11. Quy trình thiết kế và kiểm tra

Khi thiết kế tích hợp OAuth/OIDC, hãy trả lời các câu hỏi sau trước khi triển khai:

1. Chủ thể nào đang cần truy cập: người dùng, ứng dụng hay workload?
2. Yêu cầu có cần đại diện cho một người dùng cụ thể không, hay dịch vụ chỉ cần quyền của chính nó?
3. Client là public hay confidential? Nó có thể bảo vệ credential bằng cách nào?
4. Authorization Server phát hành loại token nào, token dành cho audience nào và claim nào được định nghĩa trong hợp đồng?
5. Resource Server kiểm tra chữ ký/trạng thái, issuer, audience, thời hạn, scope và quyền trên từng tài nguyên ra sao?
6. Consent, refresh, thu hồi, đăng xuất và khóa tài khoản ảnh hưởng đến từng phiên hoặc danh tính như thế nào?
7. Credential của workload được cấp, lưu, xoay vòng, giám sát và thu hồi bởi ai?
8. Nhật ký có phân biệt được client, người dùng được đại diện và workload mà không ghi lộ token hay bí mật không?

Với mỗi luồng, nên thử cả trường hợp thành công và bị từ chối: người dùng không consent, client không hợp lệ, token hết hạn, token sai audience, scope thiếu, người dùng mất quyền với tài nguyên, workload bị khóa hoặc refresh token đã bị thu hồi. Việc kiểm tra này giúp xác nhận ranh giới quyền được thực thi ở đúng nơi.

## 12. Ghi nhớ

Người dùng, ứng dụng và tài khoản dịch vụ là ba danh tính có mục đích và vòng đời khác nhau. Người dùng thường là Resource Owner và có thể cấp quyền theo mô hình delegated; client là phần mềm được nhận diện bằng `client_id`; service account hoặc workload identity đại diện cho thành phần tự động và thường dùng quyền app-only. Authorization Code + PKCE thường phục vụ luồng có người dùng, còn Client Credentials phục vụ quyền của chính ứng dụng/dịch vụ. OIDC ID token xác nhận danh tính cho client; access token cấp quyền truy cập API và phải được Resource Server xác minh. Khi thiết kế hệ thống, luôn phân biệt ai đang sử dụng, phần mềm nào đang gọi, token đại diện cho chủ thể nào và API được phép truy cập tài nguyên nào.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, đặc biệt các vai trò và Client Credentials Grant.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — đặc tả ID token, subject identifier và xác thực người dùng trên OAuth 2.0.
- RFC 8693 — *OAuth 2.0 Token Exchange*, tham khảo khi cần truyền ngữ cảnh ủy quyền giữa các dịch vụ.
