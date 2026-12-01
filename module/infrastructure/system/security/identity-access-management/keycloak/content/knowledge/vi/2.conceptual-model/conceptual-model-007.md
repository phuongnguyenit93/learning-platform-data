# User session, client session và token

Một người dùng mở hai ứng dụng qua Keycloak, sau đó đóng một tab. Ứng dụng còn lại vẫn hoạt động. Vài phút sau access token hết hạn, nhưng ứng dụng lấy được token mới mà không yêu cầu nhập mật khẩu. Những hành vi này dễ hiểu khi tách rõ **user session**, **client session**, **phiên cục bộ của ứng dụng** và **token**.

Session là trạng thái được một hệ thống quản lý theo vòng đời. Token là bằng chứng được phát hành và được bên nhận kiểm chứng cho một mục đích. Chúng liên quan nhưng không phải một đối tượng duy nhất, không có cùng thời hạn và không kết thúc theo một thao tác trong mọi kiến trúc.

## 1. Bốn lớp cần phân biệt

| Thành phần | Được quản lý ở đâu? | Vai trò |
| --- | --- | --- |
| User session/SSO session | Keycloak | Trạng thái đăng nhập người dùng tại realm, phục vụ SSO |
| Client session tại Keycloak | Keycloak, gắn với user session và client | Trạng thái người dùng tham gia một client trong phiên đó |
| Phiên ứng dụng | Ứng dụng, backend hoặc cơ chế client tương ứng | Trạng thái đăng nhập cục bộ và trải nghiệm trong ứng dụng |
| Token | Được phát hành rồi lưu/trao đổi theo thiết kế client | Mang bằng chứng truy cập, kết quả xác thực hoặc khả năng xin token mới |

“Client session” trong mô hình Keycloak không đồng nghĩa cookie phiên của backend ứng dụng. Hai thành phần có thể cùng liên quan tới một lần đăng nhập, nhưng nằm ở những hệ thống khác nhau.

Tương tự, user session không phải bản ghi tài khoản người dùng. Một tài khoản có thể có nhiều phiên đồng thời trên các thiết bị hoặc ngữ cảnh trình duyệt khác nhau.

## 2. Quan hệ giữa user session và client session

Một phiên đăng nhập người dùng có thể gắn với nhiều client. Mô hình đơn giản:

```mermaid
flowchart TD
    U[Tài khoản Lan] --> S1[User session trên trình duyệt máy tính]
    U --> S2[User session khác trên thiết bị khác]
    S1 --> C1[Client session: cổng nhân sự]
    S1 --> C2[Client session: ứng dụng hóa đơn]
    C1 --> A1[Phiên cục bộ của cổng nhân sự]
    C2 --> A2[Phiên cục bộ của ứng dụng hóa đơn]
    C1 --> T1[Token được cấp cho luồng client tương ứng]
    C2 --> T2[Token được cấp cho luồng client tương ứng]
```

Sơ đồ là mô hình quan hệ, không có nghĩa Keycloak trực tiếp lưu cookie ứng dụng hoặc mọi loại token theo cùng một cách.

Trong SSO, Lan đăng nhập cổng nhân sự trước. Khi ứng dụng hóa đơn bắt đầu giao dịch đăng nhập riêng, Keycloak có thể dùng user session hiện có nếu nó đáp ứng yêu cầu. Ứng dụng hóa đơn vẫn phải hoàn tất giao thức và có trạng thái client/ứng dụng tương ứng.

Nhiều tab dùng cùng ngữ cảnh cookie có thể dùng chung trạng thái đăng nhập. Không nên đếm số tab rồi suy ra số user session hoặc client session; luồng, loại client và cách lưu trạng thái mới quyết định quan hệ thực tế.

## 3. Token có mục đích riêng

| Loại | Đối tượng sử dụng chính | Mục đích | Không dùng để |
| --- | --- | --- | --- |
| Access token | Resource server/API, do client gửi tới | Chứng minh khả năng truy cập tài nguyên theo phạm vi được cấp | Thay mọi loại phiên hoặc bỏ qua kiểm tra quyền tài nguyên |
| ID token | Client OIDC | Cung cấp kết quả xác thực và claim danh tính | Mặc định gọi mọi API nghiệp vụ |
| Refresh token, khi được cấp | Client tại token endpoint | Yêu cầu token mới theo điều kiện của phiên và chính sách | Gửi tới API nghiệp vụ thay access token |

Một access token có thể tồn tại dưới dạng JWT mà API xác minh cục bộ. Khi đó API cần kiểm tra chữ ký, issuer, audience, thời hạn và các ràng buộc liên quan trước khi dùng claim. Giải mã payload không đồng nghĩa xác minh.

ID token hết hạn cũng không tự động quyết định mọi phiên ứng dụng phải kết thúc ngay theo đúng thời điểm đó. Ứng dụng cần thiết kế vòng đời phiên và yêu cầu xác thực lại theo chính sách, trong khi sử dụng ID token đúng mục đích giao thức.

Token không phải “ảnh trực tiếp” luôn cập nhật theo tài khoản. Ví dụ access token đã cấp có thể chứa role tại thời điểm phát hành. Nếu role thay đổi, dữ liệu trong chuỗi token cũ không tự được sửa lại.

## 4. Tạo phiên và phát hành token trong một lần đăng nhập

Một luồng OIDC Authorization Code thông thường có thể được đọc như sau:

1. Client bắt đầu giao dịch đăng nhập.
2. Keycloak xác thực người dùng hoặc sử dụng phiên SSO phù hợp.
3. Keycloak quản lý user session và trạng thái client theo luồng áp dụng.
4. Client nhận authorization code và đổi code tại token endpoint.
5. Client kiểm chứng kết quả rồi tạo trạng thái ứng dụng của nó.
6. Access token được gửi tới API có liên quan; refresh token được giữ theo thiết kế nếu luồng cấp nó.

Phiên đăng nhập đang thực hiện dở còn có trạng thái phục vụ quá trình xác thực. Không coi việc đã mở trang login là đã có user session đăng nhập thành công, và không đánh đồng timeout của trang login với thời hạn SSO sau đăng nhập.

## 5. Idle timeout, maximum lifespan và token expiry

Ba loại thời gian trả lời ba câu hỏi khác nhau:

- **Idle timeout**: phiên được phép không có hoạt động liên quan trong bao lâu?
- **Maximum lifespan**: phiên được phép tồn tại tối đa bao lâu, kể cả có hoạt động?
- **Token expiry**: token cụ thể này được chấp nhận tới thời điểm nào theo contract kiểm chứng?

Với các phiên OIDC trong Keycloak, SSO có idle/max riêng; client session có thể có idle/max riêng và cấu hình theo client. Tài liệu chính thức giải thích các quan hệ và trường hợp kế thừa giá trị tại [Session and token timeouts](https://www.keycloak.org/docs/latest/server_admin/index.html#_timeouts).

Ví dụ chính sách lab, không phải giá trị mặc định hay khuyến nghị áp dụng chung:

```text
User session:
    idle = 30 phút
    max  = 8 giờ

Client session ứng dụng nhạy cảm:
    idle = 10 phút
    max  = 1 giờ

Access token:
    lifespan = 5 phút
```

Ứng dụng nhạy cảm có thể không refresh được nữa khi client session của nó kết thúc, trong khi user session SSO vẫn còn. Khi bắt đầu một yêu cầu đăng nhập mới, Keycloak có thể dùng phiên SSO còn hợp lệ nếu chính sách cho phép; điều đó khác với việc refresh phiên client đã hết hạn.

Các con số cần được đo và thử trong phiên bản đang triển khai. Không suy ra ranh giới chính xác chỉ từ phép cộng trên giấy vì còn có cấu hình áp dụng, đồng bộ thời gian và cơ chế quản lý trạng thái của môi trường.

## 6. “Có hoạt động” tại đâu?

Một hiểu lầm phổ biến là mọi request tới API nghiệp vụ đều tự kéo dài idle timeout tại Keycloak. API có thể đang xác minh JWT cục bộ mà không trao đổi gì với Keycloak; server danh tính không nhìn thấy từng cú bấm trong ứng dụng.

Cần phân biệt:

| Hoạt động | Hệ thống trực tiếp nhìn thấy |
| --- | --- |
| Người dùng gõ văn bản trên form chưa gửi | Trình duyệt/ứng dụng |
| Gọi API bằng access token, API xác minh cục bộ | Ứng dụng và API |
| Client gửi refresh request | Keycloak |
| Bắt đầu yêu cầu đăng nhập mới tới Keycloak | Keycloak |

Một cơ chế refresh nền có thể duy trì hoạt động theo cách khác với kỳ vọng “không thao tác bàn phím thì hết phiên”. Nếu yêu cầu nghiệp vụ là khóa ứng dụng sau thời gian người dùng không tương tác, ứng dụng cần thiết kế chính sách đó và gắn nó với phiên/token một cách nhất quán.

Maximum lifespan giúp đặt giới hạn tồn tại tổng thể, nhưng không thay thế yêu cầu xác thực mới cho một hành động nhạy cảm. Thời điểm xác thực người dùng, mức xác thực và thời điểm refresh token là các khái niệm khác nhau.

## 7. Refresh là giao dịch với token endpoint

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Keycloak
    participant A as API
    C->>A: Gọi API bằng access token
    A-->>C: Kết quả khi token và quyền hợp lệ
    C->>C: Phát hiện token sắp hết hạn hoặc cần token mới
    C->>K: Refresh request với token hợp lệ và xác thực client khi áp dụng
    K->>K: Kiểm tra token, client, phiên và chính sách
    alt Còn đủ điều kiện
        K-->>C: Token response mới
        C->>C: Cập nhật dữ liệu token theo chính sách
    else Không còn đủ điều kiện
        K-->>C: Lỗi giao thức
        C->>C: Kết thúc hoặc bắt đầu lại đăng nhập phù hợp
    end
```

Refresh thất bại có thể do token không còn dùng được, phiên hết hạn hoặc bị thu hồi, client không hợp lệ và các điều kiện khác. Client phải xử lý mã lỗi theo contract, không lặp vô hạn hoặc cố dùng refresh token như access token.

Nếu bật chính sách thay refresh token sau khi sử dụng, client phải cập nhật token mới và quản lý các request đồng thời. Hai tiến trình cùng dùng token cũ có thể gây lỗi theo chính sách reuse; cần điều phối refresh thay vì coi mọi lỗi là người dùng nhập sai mật khẩu.

Không phải mọi luồng đều được cấp refresh token. Đặc biệt, không áp mô hình phiên trình duyệt của người dùng lên một tiến trình máy với máy mà chưa xem luồng và cấu hình thực tế.

## 8. Điều gì xảy ra khi một lớp kết thúc?

| Sự kiện | Tác động cần hiểu | Điều không nên mặc định |
| --- | --- | --- |
| Đóng tab | Mất giao diện đang mở; trạng thái lưu còn tùy thiết kế | Toàn bộ phiên Keycloak đã bị xóa |
| Access token hết hạn | API cần từ chối token đó theo kiểm chứng thời hạn | Người dùng bắt buộc nhập mật khẩu lại ngay |
| Phiên ứng dụng kết thúc | Ứng dụng không còn chấp nhận phiên cục bộ đó | Phiên SSO cũng đã kết thúc |
| Client session hết hạn | Luồng duy trì token của client bị giới hạn theo chính sách | Tất cả client khác trong user session đều hết hạn |
| User session kết thúc | Các liên hệ client và khả năng tiếp tục phiên bị tác động | Mọi JWT đã cấp lập tức bị mọi API từ chối |
| Role người dùng bị thu hồi | Cấu hình quyền hiện tại thay đổi | Payload token cũ tự được cập nhật |

Bảng này giúp đọc đúng báo cáo lỗi “logout rồi vẫn vào được”. Cần xác định vào bằng phiên ứng dụng, đăng nhập lại nhờ SSO hay gọi API bằng token đã cấp; ba hiện tượng có nguyên nhân khác nhau.

## 9. Logout phải nối được các hệ thống giữ trạng thái

Một thiết kế logout nên mô tả:

1. Ứng dụng xóa hoặc vô hiệu hóa phiên cục bộ nào.
2. Có khởi tạo logout tại Keycloak theo giao thức không.
3. Client khác được thông báo và xử lý kết thúc phiên bằng cơ chế nào.
4. API chấp nhận token đã phát hành tới khi nào.
5. IdP ngoài, nếu có, còn giữ phiên riêng hay không.

Back-channel logout dùng giao tiếp trực tiếp từ bên cung cấp danh tính tới ứng dụng tham gia logout. Ứng dụng phải xác minh thông báo và ánh xạ nó tới trạng thái cần kết thúc; không chỉ đăng ký URL rồi giả định phiên backend tự biến mất. Cơ chế được định nghĩa tại [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Đối với JWT access token được kiểm chứng hoàn toàn cục bộ, chữ ký và thời hạn có thể vẫn hợp lệ sau khi phiên trung tâm kết thúc. Nếu yêu cầu thu hồi nhanh hơn thời hạn token, hệ thống cần cơ chế đáp ứng yêu cầu đó và kiểm tra tác động tới độ trễ, tải và khả năng sẵn sàng.

## 10. Offline session là nhánh vòng đời riêng

Offline access phục vụ trường hợp ứng dụng cần làm việc thay người dùng khi người dùng không còn trực tuyến. Khi được cấp và cấu hình thích hợp, offline token có vòng đời theo chính sách offline, không đơn giản phụ thuộc các timeout SSO trực tuyến.

Do đó không nên diễn giải offline token là “refresh token không bao giờ hết hạn”. Nó có chính sách idle/max, điều kiện sử dụng, khả năng thu hồi và yêu cầu bảo vệ dữ liệu tương ứng cấu hình. Logout thông thường cũng không nên được coi là bằng chứng mọi quyền offline đã bị thu hồi.

Nếu ứng dụng không có yêu cầu tác vụ offline, không xin thêm khả năng này chỉ để tránh xử lý hết phiên. Mọi khả năng kéo dài truy cập cần có chủ sở hữu, nơi lưu an toàn và quy trình thu hồi rõ ràng.

## 11. Kịch bản thời gian minh họa

Giả sử Lan đăng nhập ứng dụng A lúc 09:00, rồi dùng SSO vào B lúc 09:05. Hai ứng dụng có client session riêng. Các mốc sau chỉ mô tả logic, không dự đoán cấu hình mặc định:

| Thời điểm | Sự kiện | Điều cần quan sát |
| --- | --- | --- |
| 09:00 | A hoàn tất đăng nhập | User session và trạng thái client A |
| 09:05 | B hoàn tất đăng nhập qua SSO | Trạng thái client B gắn với phiên thích hợp |
| 09:10 | Access token A hết hạn | A có refresh hợp lệ không; không suy từ phiên B |
| 09:15 | Lan đóng tab B | Phiên B còn tại ứng dụng/Keycloak hay đã có cơ chế kết thúc? |
| 09:20 | Quản trị viên kết thúc user session | Refresh mới được xử lý thế nào; ứng dụng có nhận logout không? |
| 09:21 | Thử token A đã phát hành | API kiểm chứng cục bộ hay có kiểm tra trạng thái bổ sung? |

Một báo cáo kiểm thử đúng phải ghi riêng các kết quả này. Chỉ chụp màn hình “đã đăng xuất” ở một ứng dụng chưa chứng minh trạng thái của mọi client và API.

## 12. Cách chẩn đoán lỗi phiên mà không lộ bí mật

Thu thập tối thiểu:

- Realm, client và môi trường liên quan.
- Thời điểm đăng nhập, refresh, logout và thời điểm lỗi.
- Loại phiên đang kiểm tra: user session, client session hay phiên ứng dụng.
- Issuer/audience mong đợi và lý do kiểm chứng token thất bại đã được kiểm soát.
- Chính sách idle/max và thời hạn token áp dụng cho luồng.
- Mã giao dịch hoặc mã tương quan phù hợp; tránh đưa token và credential vào log.

Với lỗi refresh sau một khoảng thời gian cố định, kiểm tra client max và SSO max. Với lỗi chỉ xuất hiện khi mở nhiều tab, kiểm tra điều phối refresh và dữ liệu giao dịch. Với logout không đồng bộ, kiểm tra thông báo logout và cách ứng dụng ánh xạ phiên.

## 13. Thực hành kiểm chứng mô hình

Trong lab có hai client và một API:

1. Đăng nhập client A rồi vào client B bằng cùng ngữ cảnh trình duyệt.
2. Ghi nhận các phiên liên quan mà không sao chép token thô.
3. Dùng thời hạn lab ngắn để quan sát access token hết hạn và refresh thành công.
4. Đặt chính sách client B chặt hơn và quan sát tác động tới A.
5. Thử logout cục bộ, sau đó thử logout qua Keycloak; phân biệt kết quả.
6. Thử token cũ tại API trước và sau thời hạn theo cơ chế kiểm chứng đã thiết kế.
7. Thay đổi một role rồi so sánh token mới với quyền trong token đã phát hành.
8. Kiểm tra đường offline riêng nếu môi trường có yêu cầu và đã bật tính năng đó.

Sau thực hành, người học cần giải thích được: **phiên nào còn, token nào còn hiệu lực, hệ thống nào biết về thay đổi và điểm nào thực thi quyền của request hiện tại**. Đây là cơ sở để thiết kế SSO và logout nhất quán khi số lượng ứng dụng tăng lên.