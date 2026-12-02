# Đánh cắp cookie hoặc token phiên sau khi người dùng hoàn thành MFA

Người dùng nhập mật khẩu, xác minh bằng ứng dụng TOTP hoặc khóa bảo mật và đăng nhập thành công. Một thời gian sau, tài khoản vẫn bị truy cập trái phép dù người dùng không hề cung cấp thêm mã MFA. Tình huống này không nhất thiết có nghĩa kẻ tấn công đã phá được yếu tố thứ hai. Có thể **bằng chứng của phiên đã được xác thực** — ví dụ session cookie hoặc access token — đã bị lộ, bị chiếm hoặc bị sử dụng thông qua một thiết bị bị xâm phạm.

Đây là bài toán **chiếm phiên sau xác thực (post-authentication session hijacking)**. Xác thực đa yếu tố giúp bảo vệ thời điểm thiết lập quyền truy cập, nhưng sau đó ứng dụng cần duy trì phiên để người dùng không phải xác thực lại ở mỗi yêu cầu. Chính cơ chế duy trì phiên tạo thêm tài sản cần bảo vệ.

Bài học thuộc chương **Mô hình đe dọa** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, có mục tiêu hiểu bản chất xác thực đa yếu tố và những yếu tố liên quan. Phạm vi là **bảo mật nói chung**, độc lập với ngôn ngữ lập trình, framework hoặc nhà cung cấp dịch vụ. Nội dung tập trung vào nhận diện mối đe dọa, kiểm soát phòng vệ, phát hiện và ứng cứu; không phải hướng dẫn đánh cắp phiên.

Sau bài này, bạn có thể:

- Giải thích vì sao một tài khoản **đã bật MFA** vẫn có thể bị sử dụng trái phép qua phiên hợp lệ.
- Phân biệt session cookie, session ID, access token, refresh token, ID token và trạng thái phiên tại nhà cung cấp danh tính.
- Vẽ ranh giới tin cậy từ xác thực ban đầu đến trình duyệt, ứng dụng, API và hệ thống lưu nhật ký.
- Phân tích các đường rủi ro như phishing trung gian, XSS, thiết bị bị chiếm, extension độc hại, logging và token bị đặt sai chỗ.
- Chọn biện pháp đúng phạm vi: thuộc tính cookie, phòng XSS/CSRF, giới hạn thời gian, xoay/thu hồi phiên, xác thực lại, ràng buộc token và cảnh báo.
- Xây dựng quy trình xử lý sự cố chiếm phiên mà không nhầm việc đổi mật khẩu với thu hồi mọi phiên.
- Kiểm chứng các biện pháp bằng tình huống phòng thủ, chỉ số giám sát và checklist.

## 1. Từ xác thực MFA đến phiên làm việc: hai giai đoạn khác nhau

**Xác thực (authentication)** trả lời câu hỏi “Ai đang chứng minh quyền sử dụng tài khoản này, và bằng phương thức có mức bảo đảm nào?”. **Quản lý phiên (session management)** trả lời “Làm sao các yêu cầu tiếp theo tiếp tục được gắn với lần xác thực đã thành công?”.

Một quy trình web điển hình:

1. Người dùng mở dịch vụ và thực hiện xác thực theo chính sách, có thể gồm hai hay nhiều yếu tố.
2. Dịch vụ kiểm tra bằng chứng xác thực và quyết định đăng nhập thành công.
3. Dịch vụ cấp một **định danh phiên hoặc token** cho client; trong web, định danh phiên thường được gửi qua cookie.
4. Trình duyệt gửi bằng chứng phiên ở các yêu cầu tiếp theo, hoặc ứng dụng gửi access token cho API.
5. Máy chủ kiểm tra phiên/token, thời hạn, quyền hạn và chính sách trước khi xử lý yêu cầu.
6. Phiên kết thúc khi hết hạn, bị thu hồi, đăng xuất hoặc không còn đạt điều kiện bảo mật.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt/thiết bị
    participant I as Dịch vụ xác thực
    participant A as Ứng dụng/API
    U->>B: Yêu cầu đăng nhập
    B->>I: Mật khẩu hoặc bằng chứng đầu tiên
    I-->>B: Yêu cầu MFA theo chính sách
    U->>B: Xác nhận yếu tố bổ sung
    B->>I: Bằng chứng MFA
    I-->>B: Thành công; tạo phiên/token
    B->>A: Yêu cầu tiếp theo kèm bằng chứng phiên
    A-->>B: Tài nguyên theo quyền phiên
    Note over B,A: Các yêu cầu tiếp theo không nhất thiết chạy lại MFA
```

MFA thường được kiểm tra **khi thiết lập phiên hoặc khi cần xác thực lại**, chứ không phải ở mỗi trang được mở. Điều này hợp lý về trải nghiệm người dùng; tuy nhiên, một **bearer token** còn hợp lệ thường có tính chất “ai trình ra token hợp lệ thì được xem là chủ phiên” trong phạm vi mà token cho phép.

**Kết luận quan trọng:** đăng nhập ban đầu bằng MFA và yêu cầu tiếp theo được chấp nhận bằng token là **hai quyết định bảo mật liên quan nhưng khác nhau**. Bảo vệ giai đoạn đầu không tự bảo vệ mọi bí mật được tạo sau đó.

## 2. Các loại bằng chứng phiên cần phân biệt

Nhiều hệ thống cùng dùng từ “token”, nhưng các đối tượng sau có mục đích, thời hạn và cơ chế thu hồi khác nhau.

| Thành phần | Vai trò chính | Rủi ro nếu bị chiếm |
| --- | --- | --- |
| **Session ID** | Giá trị khó đoán tham chiếu tới trạng thái phiên lưu ở máy chủ | Người khác có thể được nhận là chủ phiên nếu chỉ cần ID còn hợp lệ |
| **Session cookie** | Cơ chế trình duyệt giữ/gửi dữ liệu phiên, thường chứa session ID hoặc một token | Cookie bị lấy hoặc bị lạm dụng có thể cho phép truy cập dưới phiên đang có |
| **Access token** | Cho client truy cập API trong phạm vi (*scope/audience*) và thời hạn được cấp | Có thể gọi API trong quyền và thời gian token còn hiệu lực |
| **Refresh token** | Dùng để xin access token mới mà không phải xác thực tương tác từ đầu trong mọi lần | Có thể kéo dài khả năng truy cập nếu thiếu bảo vệ, xoay và thu hồi |
| **ID token (OIDC)** | Mang thông tin về sự kiện xác thực và danh tính cho bên nhận phù hợp | Không được mặc định xem là access token để gọi mọi API; lộ dữ liệu danh tính và dùng sai ngữ cảnh cũng gây rủi ro |
| **Phiên tại nhà cung cấp danh tính (IdP)** | Duy trì trạng thái đăng nhập ở hệ thống xác thực tập trung | Có thể cho phép tạo phiên mới ở các ứng dụng liên kết tùy chính sách SSO |
| **Phiên tại ứng dụng (RP)** | Duy trì trạng thái của một ứng dụng nhận xác thực từ IdP | Có thể vẫn còn hoạt động sau khi một phiên IdP bị kết thúc nếu không có cơ chế phối hợp thu hồi |

**Cookie không đồng nghĩa token:** cookie là một cơ chế truyền/lưu dữ liệu của HTTP; cookie có thể chứa session ID hoặc token. **JWT không đồng nghĩa access token:** JWT là một định dạng token, có thể dùng cho nhiều mục đích. Một access token có thể là JWT hoặc một chuỗi opaque; một session có thể dựa vào trạng thái máy chủ thay vì JWT.

### Bearer token và token ràng buộc người gửi

- **Bearer token:** việc xuất trình đúng token thường đủ để chứng minh quyền dùng token, nếu các điều kiện khác của dịch vụ đều đạt. Vì vậy **bảo mật giá trị token** là thiết yếu.
- **Sender-constrained token:** quyền sử dụng token còn gắn với bằng chứng kiểm soát một khóa/đặc tính mật mã bổ sung. Kẻ chỉ sao chép chuỗi token có thể không sử dụng được nó nếu không có bằng chứng ràng buộc tương ứng.

Ràng buộc người gửi có thể dùng cơ chế như **mTLS** hoặc **DPoP** trong một số kiến trúc OAuth. Nó không tự miễn nhiễm với mã độc điều khiển chính client hợp lệ: mã độc vẫn có thể khiến ứng dụng/khóa được phép tạo những yêu cầu có hại trong phiên.

## 3. Vì sao đánh cắp phiên có thể vượt qua yêu cầu MFA?

Giả sử dịch vụ cấp session cookie `S` sau khi người dùng đã hoàn thành MFA. Khi nhận yêu cầu, dịch vụ kiểm tra `S` còn hợp lệ và gắn với tài khoản. Nếu chỉ cần **bằng chứng `S`**, một chủ thể khác có được `S` có thể cố trình nó cho dịch vụ mà không phải thực hiện lại hai yếu tố ban đầu.

```mermaid
flowchart TD
    A["Người dùng hợp lệ hoàn tất MFA"] --> B["Dịch vụ cấp cookie/token phiên S"]
    B --> C["Client giữ S để tiếp tục truy cập"]
    C --> D{"S được bảo vệ trong suốt vòng đời?"}
    D -->|Có| E["Yêu cầu hợp lệ tiếp tục theo chính sách"]
    D -->|Bị lộ, bị chiếm hoặc bị lạm dụng| F["Chủ thể trái phép thử dùng phiên"]
    F --> G{"Token hợp lệ và có kiểm soát bổ sung?"}
    G -->|Chỉ cần bearer token hợp lệ| H["Nguy cơ truy cập trái phép"]
    G -->|Ràng buộc/thu hồi/step-up chặn| I["Yêu cầu bị từ chối hoặc cần xác thực lại"]
```

**Không phải cứ có bản sao cookie là chắc chắn chiếm được tài khoản.** Kết quả còn phụ thuộc token có được ràng buộc với thiết bị/khóa hay không, có bị thu hồi, bị giới hạn quyền, hết hạn, bị phát hiện bất thường hoặc có bắt buộc xác thực lại cho hành động cần thực hiện hay không.

Đây thường được gọi là **chiếm phiên** hơn là “phá mã MFA”: kẻ tấn công không nhất thiết biết mật khẩu, TOTP secret hoặc khóa riêng của trình xác thực. Họ nhắm vào **bằng chứng sau xác thực**. Phân biệt đúng nguồn tấn công quyết định biện pháp khắc phục.

## 4. Dựng mô hình đe dọa: tài sản, tác nhân và ranh giới

Một mô hình đe dọa có ích phải bắt đầu từ hệ thống thực, không phải một danh sách kỹ thuật tấn công chung chung.

### 4.1. Tài sản cần bảo vệ

1. **Bằng chứng phiên:** session IDs, access tokens, refresh tokens và khóa ràng buộc nếu có.
2. **Quyền truy cập của phiên:** dữ liệu cá nhân, tài chính, tài khoản quản trị, thao tác thay đổi cấu hình, API.
3. **Danh tính xác thực:** tài khoản, trình xác thực MFA đã đăng ký, thông tin thời điểm/mức xác thực.
4. **Bề mặt lưu trữ và truyền:** cookie jar, ứng dụng, bộ nhớ, hệ thống lưu phiên, API gateway, reverse proxy.
5. **Nhật ký và tích hợp:** log, tracing, hệ thống giám sát, support tools và dịch vụ bên thứ ba có thể nhìn thấy dữ liệu phiên.
6. **Quy trình khôi phục:** logout, revoke, đổi mật khẩu, thêm/xóa MFA, support và khôi phục tài khoản.

### 4.2. Tác nhân và khả năng

| Tác nhân giả định | Khả năng có thể có | Không nên tự suy diễn |
| --- | --- | --- |
| Kẻ lừa đảo từ xa | Dựng trang giả, dụ người dùng làm theo hướng dẫn, chiếm dữ liệu họ tự cung cấp | Không mặc định có quyền đọc cookie `HttpOnly` trên thiết bị |
| Mã độc/extension độc hại trên thiết bị | Tương tác với trình duyệt hoặc dữ liệu được cấp quyền | Mức quyền cụ thể khác nhau theo OS, browser và cơ chế sandbox |
| Kẻ khai thác lỗ hổng web | Gây XSS hoặc hành động trái phép nếu có lỗ hổng | Không phải mọi XSS đều đọc được session cookie |
| Người có quyền truy cập log/hạ tầng | Xem một số yêu cầu, header, trace hoặc artifact | Không mặc định họ có toàn bộ secret; phụ thuộc cơ chế che dữ liệu và quyền |
| Chủ thể có token bị lộ | Thử dùng token cho API hoặc phiên trong quyền của token | Không mặc định vượt được cơ chế binding, thu hồi hoặc step-up |

Mô hình đe dọa phải ghi rõ **điểm xuất phát**: kẻ tấn công chỉ có mật khẩu, đã có code execution trên client, có token bearer, hay chỉ có access log? Nếu bỏ qua giả định này, đánh giá dễ đưa ra biện pháp không liên quan.

### 4.3. Ranh giới tin cậy

```mermaid
flowchart LR
    U["Người dùng"] --> B["Trình duyệt / ứng dụng"]
    B --> AUTH["Dịch vụ xác thực / IdP"]
    AUTH --> S["Phiên / token được tạo"]
    S --> B
    B --> API["Ứng dụng / API bảo vệ tài nguyên"]
    API --> STORE["Kho dữ liệu"]
    API --> LOG["Logs / monitoring"]
    B --> EXT["Extension, script hoặc thành phần thiết bị"]
    LOG --> OPS["Người hoặc hệ thống vận hành"]
```

Các điểm cần hỏi tại từng ranh giới:

- **Thiết bị → dịch vụ:** bằng chứng xác thực và phiên có được bảo vệ khi truyền không?
- **Trang web → trình duyệt:** cookie/token có được lưu đúng cách, có bị script hoặc extension truy cập không?
- **Trình duyệt → API:** request mang token nào, quyền nào, ai có thể khiến trình duyệt phát request?
- **Ứng dụng → hệ thống giám sát:** token có đi vào log, error report, trace, URL hoặc ticket không?
- **IdP → ứng dụng liên kết:** một phiên bị thu hồi ở đâu và ảnh hưởng tới phiên nào?
- **Thiết bị/ứng dụng → quy trình thay đổi MFA:** ai được cấp phiên mới, thu hồi phiên cũ hoặc đăng ký yếu tố khác?

## 5. Những đường gây lộ hoặc lạm dụng phiên

### 5.1. Phishing trung gian (*adversary-in-the-middle*, AiTM)

Ở mức khái niệm, một trang hoặc luồng đăng nhập giả có thể **chuyển tiếp tương tác** với dịch vụ hợp lệ. Với các cơ chế xác thực dễ bị chuyển tiếp như mật khẩu và nhiều loại OTP, người dùng có thể hoàn thành MFA nhưng kẻ tấn công vẫn tìm cách lấy bằng chứng phiên được tạo sau đó.

MFA đã hoạt động trong lần xác thực, nhưng phiên bị sử dụng sai chủ thể. Biện pháp mạnh là **xác thực chống phishing có ràng buộc với dịch vụ hợp lệ** (ví dụ FIDO2/WebAuthn triển khai đúng), kết hợp bảo vệ phiên. Điều này giảm một lớp tấn công qua website giả; nó **không chống được mọi tình huống máy người dùng bị chiếm hoặc phiên bị lộ từ nơi khác**.

### 5.2. XSS hoặc mã script không đáng tin trong website

Nếu mã JavaScript ngoài ý muốn được thực thi dưới quyền của trang, nó có thể cố đọc dữ liệu mà JavaScript được phép truy cập và **thực hiện các hành động trong ngữ cảnh phiên đang đăng nhập**.

- Token đặt trong `localStorage`, `sessionStorage` hoặc biến JavaScript có thể gặp rủi ro nếu có XSS.
- Cookie có thuộc tính `HttpOnly` **không đọc được trực tiếp bởi JavaScript trang** theo mô hình trình duyệt thông thường.
- Tuy nhiên, `HttpOnly` **không ngăn** mã XSS yêu cầu trình duyệt gửi những request có cookie tự động kèm theo hoặc đọc một số phản hồi cùng nguồn gốc mà script có quyền đọc.

Vì vậy, **XSS gây lạm dụng phiên** không nhất thiết đồng nghĩa **đánh cắp được chuỗi cookie**. Hai trường hợp có hậu quả và cách xử lý khác nhau; cần dùng cả biện pháp chống XSS lẫn bảo vệ phiên.

### 5.3. Thiết bị, trình duyệt hoặc extension bị xâm phạm

Mã độc có quyền đủ cao trên thiết bị có thể tiếp xúc với nhiều tài sản vượt quá phạm vi mà một trang JavaScript bình thường nhìn thấy. Extension có quyền rộng, phần mềm giám sát độc hại hoặc trình duyệt bị can thiệp cũng có thể khiến phiên bị lạm dụng.

Không nên nghĩ `HttpOnly`, `SameSite` hoặc HTTPS sẽ giải quyết hoàn toàn một **endpoint compromise**. Những cơ chế ấy bảo vệ các lớp cụ thể; khi thiết bị bị chiếm, cần quản lý endpoint, cập nhật, hạn chế extension, giám sát và khả năng thu hồi phiên từ phía máy chủ.

### 5.4. Token vô tình rò rỉ qua URL, log hoặc tích hợp

Token đôi khi bị đặt nhầm vào:

- Query string của URL, rồi xuất hiện trong browser history, access logs hoặc công cụ phân tích.
- Thông báo lỗi, debug logs, trace, support ticket hoặc ảnh chụp màn hình.
- Header được reverse proxy/gateway hoặc ứng dụng ghi lại mà không che giá trị.
- Kho cấu hình, file build, artifact hoặc bản sao dữ liệu lưu trữ thiếu quyền bảo vệ.
- Kênh chuyển tiếp không được thiết kế để giữ bí mật.

Đây là đường rò rỉ **không cần người dùng nhập lại mật khẩu/MFA**. Chính sách logging phải che hoặc loại bỏ token, đồng thời bảo vệ nguồn dữ liệu và người có quyền xem.

### 5.5. Session fixation và quản lý định danh phiên sai

*Session fixation* là lớp nguy cơ mà một định danh phiên được giữ nguyên hoặc bị kiểm soát không phù hợp qua quá trình nâng trạng thái xác thực. Nếu hệ thống không thay định danh phiên khi đăng nhập hoặc nâng quyền, có thể tạo đường liên kết ngoài ý muốn giữa trạng thái trước và sau xác thực.

Biện pháp cốt lõi là **tạo định danh phiên mới ở các ranh giới xác thực/quyền quan trọng**, vô hiệu định danh cũ theo chính sách, và không chấp nhận session ID từ nguồn không đáng tin. Việc tạo token khó đoán không thay thế quản lý đúng vòng đời.

### 5.6. Quy trình khôi phục và phương thức đăng nhập yếu hơn

Một hệ thống có thể dùng WebAuthn chống phishing, nhưng cho phép nhân viên hỗ trợ tạo phiên mới chỉ dựa trên thông tin hồ sơ dễ tìm, hoặc không thu hồi phiên cũ khi đổi yếu tố MFA. Khi đó đường recovery có thể làm yếu toàn bộ mô hình.

**Đừng chỉ kiểm tra luồng đăng nhập tốt nhất**. Mô hình đe dọa phải bao gồm đăng ký thiết bị mới, mất điện thoại, reset mật khẩu, thay email, recovery code, đăng xuất mọi thiết bị và thao tác hỗ trợ.

## 6. Phân biệt bốn tình huống dễ bị gom thành “bypass MFA”

| Tình huống | Điểm bị tấn công | MFA có thể đã hoạt động đúng không? | Bảo vệ cần ưu tiên |
| --- | --- | --- | --- |
| Lấy được cookie/session ID còn hiệu lực | Bằng chứng phiên | **Có** | Bảo vệ cookie, thu hồi, hạn dùng, phát hiện bất thường, ràng buộc nếu phù hợp |
| XSS thực hiện thao tác bằng phiên của người dùng | Mã chạy trong ứng dụng/browser | **Có** | Chống XSS, kiểm soát hành động nhạy cảm, session controls |
| Người dùng bị chuyển tiếp mật khẩu + OTP trong phishing | Luồng xác thực ban đầu và cấp phiên | Có thể, nhưng bị lạm dụng trong luồng | Phishing-resistant MFA, giáo dục người dùng, session defense |
| Helpdesk reset MFA sai quy trình | Đăng ký/khôi phục yếu tố | MFA chính có thể rất mạnh | Xác minh recovery, approval, cảnh báo, audit |

Phân biệt này hữu ích khi ứng cứu. Nếu nguồn rò rỉ là session token, **chỉ buộc đổi mật khẩu nhưng giữ token hoạt động** có thể không chấm dứt truy cập trái phép. Ngược lại, nếu thiết bị vẫn nhiễm mã độc, **chỉ thu hồi phiên rồi đăng nhập lại trên cùng thiết bị** có thể khiến sự cố tái diễn.

## 7. Thiết kế session cookie an toàn hơn

Với ứng dụng web dựa vào cookie, các thuộc tính cookie là hàng rào phòng vệ cơ bản:

```http
Set-Cookie: __Host-session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Đây là **cú pháp minh họa**, không phải một cookie có thể dùng trực tiếp. Giá trị thực phải được sinh ngẫu nhiên có độ khó đoán phù hợp và phát qua HTTPS. Với tiền tố `__Host-`, cookie phải có `Secure`, `Path=/` và **không có thuộc tính `Domain`** theo quy tắc của trình duyệt hỗ trợ tiền tố này.

| Thuộc tính hoặc kiểm soát | Giảm rủi ro gì? | Không giải quyết được |
| --- | --- | --- |
| `Secure` | Ngăn cookie được gửi qua kết nối HTTP không an toàn theo hành vi trình duyệt | Mã độc ở endpoint hoặc token xuất hiện trong log |
| `HttpOnly` | Ngăn JavaScript trang đọc cookie trực tiếp | XSS vẫn có thể gửi request cùng nguồn gốc bằng phiên |
| `SameSite=Lax/Strict` | Giảm một số tình huống gửi cookie trong yêu cầu cross-site | Không thay thế đầy đủ biện pháp CSRF hoặc chống XSS |
| `Path=/`, không `Domain`, tiền tố `__Host-` | Giảm phạm vi kiểm soát cookie ngoài ý muốn giữa các path/subdomain | Không ngăn máy chủ hoặc client bị xâm phạm |
| HTTPS/HSTS | Bảo vệ giao tiếp khi truyền, giảm nguy cơ downgrade trong phạm vi hỗ trợ | Không bảo vệ plaintext ở hai đầu hoặc log |
| Session ID ngẫu nhiên, không chứa dữ liệu đoán được | Giảm khả năng đoán hoặc dò ID | Không ngăn ID bị lấy từ kênh khác |
| Thời gian hết hạn trên máy chủ | Giảm thời gian sử dụng phiên bị chiếm | Không ngăn lạm dụng khi phiên còn sống |
| Thu hồi và xoay phiên | Cho phép kết thúc quyền cũ khi có sự kiện rủi ro | Không thay thế xử lý nguồn gây lộ |

**Không dùng các cờ cookie như phép chứng nhận “chống chiếm phiên hoàn toàn”.** Chúng giảm những đường tấn công cụ thể; cần thêm bảo vệ ứng dụng, endpoint và cơ chế máy chủ.

### `SameSite` không phải lớp bảo vệ duy nhất trước CSRF

Cookie có thể được trình duyệt tự động gửi kèm theo yêu cầu phù hợp. Vì vậy ứng dụng có nguy cơ **CSRF (Cross-Site Request Forgery)** nếu chấp nhận các thao tác thay đổi trạng thái mà không có cơ chế phân biệt yêu cầu do người dùng/ứng dụng hợp lệ khởi tạo.

Có thể cần token chống CSRF, kiểm tra `Origin`/`Referer` khi phù hợp, thiết kế API đúng phương thức HTTP và biện pháp tương ứng kiến trúc. `SameSite` là lớp hỗ trợ; **CSRF và đánh cắp cookie là hai vấn đề khác nhau**. Một trang tấn công CSRF thường không cần nhìn thấy giá trị cookie, chỉ cần khiến trình duyệt gửi yêu cầu được xác thực.

## 8. Nên giữ token ở đâu trong ứng dụng web?

Không có một lựa chọn lưu trữ tối ưu tuyệt đối cho mọi kiến trúc, nhưng mỗi lựa chọn có rủi ro cần thừa nhận.

| Cách lưu | Lợi ích | Rủi ro và điều kiện |
| --- | --- | --- |
| Session cookie `HttpOnly` với phiên phía máy chủ | Script trang không đọc trực tiếp token; máy chủ có thể thu hồi session ID | Cookie tự gửi, cần chống CSRF/XSS và kiểm soát trạng thái máy chủ |
| Access token trong bộ nhớ JavaScript | Không duy trì lâu dài ngoài vòng đời ứng dụng theo thiết kế | XSS có thể dùng token hoặc gọi API qua ngữ cảnh hợp lệ |
| Token trong `localStorage` | Dễ duy trì qua lần tải lại trang | JavaScript cùng origin có quyền đọc; tăng nguy cơ bị lấy qua XSS hoặc script độc hại |
| Token trong `sessionStorage` | Giới hạn theo ngữ cảnh tab/session storage | Vẫn có thể bị JavaScript cùng origin truy cập; không tự chống XSS |
| Token trong cookie không `HttpOnly` | Có thể tiện cho script đọc | Mở thêm đường đọc cookie bằng JavaScript |
| Mẫu **Backend for Frontend (BFF)** | Có thể giữ OAuth tokens phía server, browser chỉ giữ session cookie được bảo vệ | BFF vẫn phải chống CSRF, XSS, session theft và kiểm soát backend token store |

**Nguyên tắc:** đừng đặt access/refresh token vào một nơi chỉ vì “dễ lấy ra khi debug”. Giảm số thành phần có thể đọc bí mật, giới hạn thời gian/quyền, tránh token trên URL và cân nhắc mô hình BFF hoặc session phía máy chủ nếu phù hợp.

Đối với ứng dụng native/mobile, có thể có kho khóa bảo mật riêng của nền tảng. Khi đánh giá, cần phân biệt token lưu trong vùng bảo vệ hệ điều hành với token xuất ra file/log hoặc truyền qua các thành phần không được kiểm soát. **Không tự suy rằng mọi token trên thiết bị đều được bảo vệ giống nhau**.

## 9. Kiểm soát vòng đời phiên: từ tạo đến chấm dứt

Một session an toàn cần quy tắc rõ ràng, không chỉ chọn một cookie có tên khó đoán.

### 9.1. Khi tạo và nâng trạng thái xác thực

- Sinh **session ID mới, ngẫu nhiên và đủ entropy** từ nguồn sinh số ngẫu nhiên bảo mật.
- Thay/rotate session ID sau đăng nhập, xác thực lại hoặc nâng đặc quyền khi chính sách yêu cầu; tránh **session fixation**.
- Không cho phép người dùng tự chọn định danh phiên.
- Gắn phiên với tài khoản, thời điểm xác thực, mức bảo đảm, quyền và trạng thái thu hồi cần thiết.
- Khi tích hợp IdP, chỉ tin các thông tin xác thực (*claims*) đã được kiểm tra đúng giao thức và bên phát hành.

### 9.2. Trong quá trình sử dụng

Định nghĩa đồng thời:

- **Idle timeout:** phiên hết hiệu lực sau khoảng không hoạt động theo chính sách.
- **Absolute timeout:** phiên phải kết thúc hoặc yêu cầu xác thực lại sau khoảng thời gian tổng thể, ngay cả khi vẫn hoạt động.
- **Authentication freshness:** thao tác nhạy cảm có thể đòi hỏi người dùng xác thực lại với phương thức đủ mạnh và đủ mới.
- **Scope/permissions:** phiên chỉ được làm những gì tài khoản và trạng thái xác thực cho phép.
- **Anomaly handling:** khi có tín hiệu bất thường, hệ thống có thể chặn, yêu cầu xác thực lại hoặc thu hồi tùy rủi ro.

Cookie không có `Expires`/`Max-Age` không đồng nghĩa máy chủ có thể bỏ kiểm soát hạn dùng. Browser session restore và hành vi lưu trữ khác nhau; **thời hạn có hiệu lực phải được kiểm soát phía dịch vụ**.

### 9.3. Khi logout hoặc phát hiện sự cố

Xóa cookie ở trình duyệt giúp client ngừng gửi cookie, nhưng **không đủ** nếu một bản sao token còn hợp lệ ở nơi khác. Dịch vụ cần có cơ chế thu hồi tương ứng:

- Với **server-side session**, xóa hoặc đánh dấu session ID không còn hợp lệ trong kho phiên và cache liên quan.
- Với **self-contained access token** có xác minh chữ ký độc lập, phải xét thời hạn ngắn, danh sách từ chối, kiểm tra phiên/tài khoản ở máy chủ hoặc cách khác nếu cần thu hồi tức thì.
- Với **refresh token**, thu hồi token hoặc token family; khi có rotation, phát hiện việc sử dụng lại token đã xoay theo thiết kế của hệ thống.
- Với **SSO**, đánh giá cả phiên tại ứng dụng và phiên tại IdP, cùng cơ chế thông báo đăng xuất/thu hồi giữa các bên nếu có.

**Đổi mật khẩu, gỡ yếu tố MFA hoặc đăng xuất ở một tab không mặc nhiên thu hồi tất cả access tokens, refresh tokens và phiên của mọi ứng dụng.** Kết quả phụ thuộc cách hệ thống triển khai.

## 10. OAuth 2.0, OIDC và các token sống lâu

Trong hệ thống dùng OAuth/OIDC, cần phân biệt rõ **đăng nhập** và **ủy quyền API**.

### Access token

Access token được cấp cho **resource server** hoặc phạm vi sử dụng đã xác định. API phải kiểm tra những thuộc tính bắt buộc, chẳng hạn **đơn vị phát hành (`iss`), đối tượng nhận (`aud`), thời gian (`exp`) và quyền (`scope`)** theo định dạng và chính sách đang dùng.

Một JWT có chữ ký hợp lệ **không tự động** là token phù hợp cho API hiện tại. Chữ ký giúp kiểm chứng tính toàn vẹn và nguồn theo khóa đúng, nhưng:

- Không có nghĩa payload được mã hóa bí mật; nhiều JWT chỉ được mã hóa *biểu diễn* dạng Base64URL, không phải encryption.
- Không có nghĩa token chưa hết hạn, đúng audience hoặc được phép làm mọi thao tác.
- Không có nghĩa token có thể bị thu hồi ngay nếu resource server chỉ kiểm tra chữ ký và thời hạn.

### Refresh token

Refresh token có thể cho phép lấy access token mới trong một thời gian dài hơn. Vì vậy rò rỉ refresh token có thể nghiêm trọng hơn rò rỉ access token ngắn hạn, tùy cơ chế ràng buộc, xoay và thu hồi.

Các lớp phòng vệ gồm:

1. Hạn chế phạm vi và vòng đời token.
2. Bảo vệ nơi lưu token; không đặt vào URL hoặc log.
3. **Refresh token rotation** hoặc **sender-constraining** cho client phù hợp theo chính sách.
4. Phát hiện **reuse** của refresh token đã bị thay thế; xử lý theo token family/rủi ro.
5. Thu hồi khi đăng xuất, mất thiết bị, phát hiện rò rỉ hoặc thay đổi bảo mật có ảnh hưởng.

### ID token

ID token trong OIDC giúp client xác định thông tin về lần xác thực từ nhà cung cấp danh tính; **không được lấy ID token rồi dùng tùy tiện như access token** để gọi một resource API. Cần phân biệt chính xác token nào dùng cho API nào, với issuer/audience và validation logic riêng.

### Cơ chế ràng buộc token

**DPoP** hoặc **mTLS-bound access tokens** có thể giảm giá trị của việc chỉ sao chép chuỗi bearer token ở những kiến trúc được hỗ trợ. Tuy nhiên:

- Client và resource server phải cùng triển khai, kiểm tra đúng các bằng chứng ràng buộc.
- Khóa được dùng để tạo bằng chứng cần được bảo vệ.
- Mã độc/XSS chạy trong chính client có thể **gây ra yêu cầu hợp lệ tại nơi giữ khóa** dù không lấy được khóa riêng.
- Việc dùng cơ chế này không thay kiểm soát thời hạn, quyền, revocation và ứng cứu.

Với tài khoản rủi ro cao, các biện pháp này có thể được cân nhắc như một lớp bổ sung, không phải quy tắc “mọi hệ thống cứ bật một header là chống được session theft”.

## 11. MFA chống phishing có giải quyết hoàn toàn session hijacking không?

**Không.** Cần phân biệt hai giai đoạn:

| Giai đoạn | WebAuthn/FIDO2 có thể hỗ trợ gì? | Rủi ro còn lại |
| --- | --- | --- |
| **Đăng nhập ban đầu** | Bằng chứng mật mã ràng buộc với nguồn gốc dịch vụ hợp lệ, giúp chống nhiều dạng phishing chuyển tiếp thông tin xác thực | Thiết bị hoặc dịch vụ bị xâm phạm, recovery yếu, chính sách sai |
| **Cấp phiên** | Chứng minh lần đăng nhập đạt phương thức xác thực được yêu cầu | Cookie/access token có thể cần bảo vệ riêng |
| **Dùng phiên sau đăng nhập** | Dịch vụ có thể nhớ mức bảo đảm của lần xác thực trước | Bearer token bị chiếm, XSS thực hiện request, malware trên client |
| **Thao tác nhạy cảm** | Có thể yêu cầu xác thực lại bằng WebAuthn/step-up và kiểm tra độ mới | Nếu phiên và client bị kiểm soát, vẫn phải cân nhắc xác thực giao dịch/ý định người dùng |

TOTP/SMS mã ngắn có thể bị chuyển tiếp trong một số luồng phishing, còn WebAuthn ràng buộc origin giúp ngăn loại tấn công ấy. Nhưng nếu token phiên đã bị lấy **sau khi đăng nhập hợp lệ** qua đường khác, cơ chế xác thực ban đầu không tự biến một bearer token thành token ràng buộc thiết bị.

**Không xem câu “đã bật MFA chống phishing” là đủ để bỏ qua session hardening, phòng XSS, quản trị endpoint và quy trình thu hồi.**

## 12. Xác thực lại cho hành động nhạy cảm

Một cách hạn chế hậu quả khi phiên bị chiếm là không cho phiên cũ tự động thực hiện mọi hành động có rủi ro cao.

Ví dụ các hành động có thể cần **step-up hoặc reauthentication**:

- Thay đổi mật khẩu, email khôi phục hoặc yếu tố MFA.
- Đăng ký trình xác thực mới và gỡ trình xác thực cũ.
- Tạo API key có đặc quyền, cấp quyền quản trị hoặc thay chính sách bảo mật.
- Xuất dữ liệu nhạy cảm với số lượng lớn.
- Thực hiện giao dịch tài chính hoặc thay người thụ hưởng.
- Vô hiệu nhật ký/cảnh báo hoặc thu hồi thiết bị giám sát.

Yêu cầu xác thực lại cần xem **phương thức, độ mới và ngữ cảnh**. Một phiên được xác thực bằng MFA từ nhiều giờ trước không mặc nhiên đủ cho mọi thao tác. Với hệ thống liên kết danh tính, ứng dụng có thể sử dụng thông tin như `auth_time`, `acr` hoặc `amr` nếu chúng được IdP cung cấp và được kiểm tra đúng thỏa thuận; **không được tin một trường do client tự ghi**.

Step-up vẫn không chữa được mọi mã độc trên endpoint. Với thao tác cực kỳ nhạy cảm, có thể cần xác nhận **ý định/giao dịch** theo dữ liệu cụ thể và dùng quy trình phê duyệt tách biệt.

### “Trusted device” và “remember this browser” có ý nghĩa gì?

Nhiều dịch vụ cho phép tạm không hỏi lại MFA trên thiết bị quen thuộc. Thường đó là một cơ chế ghi nhớ thiết bị hoặc mức xác thực, không phải loại bỏ mọi rủi ro.

Nếu cookie ghi nhớ thiết bị bị lộ hoặc máy bị chiếm, kẻ tấn công có thể hưởng lợi từ sự tin cậy đã cấp, tùy cơ chế. Cần đặt **thời hạn, khả năng thu hồi, điều kiện gắn với thiết bị và chính sách xác thực lại** cho thay đổi nhạy cảm.

Không dùng địa chỉ IP hay chuỗi User-Agent làm “khóa thiết bị bất biến”: IP có thể đổi do mạng di động/VPN, User-Agent có thể bị giả, và ràng buộc cứng có thể khóa nhầm người hợp lệ.

## 13. Phát hiện hành vi chiếm phiên

Phòng vệ mạnh vẫn cần giám sát vì không có biện pháp đơn lẻ bao phủ mọi đường rò rỉ.

### Dấu hiệu đáng điều tra

- Phiên đang hoạt động đồng thời từ các bối cảnh thiết bị hoặc mạng rất khác nhau.
- Có thay đổi vị trí/điều kiện đăng nhập khó giải thích trong khoảng thời gian ngắn.
- Phiên bắt đầu thực hiện thao tác chưa từng có hoặc có độ rủi ro cao.
- Một access/refresh token được dùng sau khi đã bị thu hồi hoặc token refresh đã xoay xuất hiện lại.
- Có yêu cầu thay MFA, đổi email, tạo API key hoặc xuất dữ liệu ngay sau một sự kiện phiên bất thường.
- Nhiều request bị từ chối do sai audience, token hết hạn, chứng minh DPoP không hợp lệ hoặc cơ chế binding thất bại.

Các dấu hiệu này **không tự chứng minh có tấn công**. Người hợp lệ có thể dùng VPN, đi công tác, đổi thiết bị hoặc sử dụng mạng di động. Hãy kết hợp tín hiệu, mức rủi ro và cơ chế phản hồi theo cấp độ để tránh khóa oan.

### Lưu nhật ký thế nào mà không làm lộ token?

Nên ghi:

| Trường nên có | Giá trị phân tích |
| --- | --- |
| Mã sự kiện/phiên **không phải token gốc** | Liên kết các sự kiện cùng một phiên |
| Account ID theo chính sách riêng tư | Xác định phạm vi ảnh hưởng |
| Thời gian tạo, xác thực lại, sử dụng và thu hồi | Xây dựng timeline |
| Loại client, thiết bị, tín hiệu mạng phù hợp | Phát hiện bất thường và hỗ trợ điều tra |
| Trạng thái MFA, mức bảo đảm, thời điểm xác thực | Phân biệt phiên cũ và step-up mới |
| Thao tác nhạy cảm, kết quả kiểm tra quyền | Biết điều gì đã bị tác động |
| Lý do kết thúc/thu hồi phiên | Phân biệt logout thường, timeout và xử lý sự cố |

**Không ghi nguyên cookie, `Authorization` header, access token, refresh token hoặc mã MFA vào log.** Nếu cần tương quan token, dùng một định danh phiên nội bộ, token identifier được thiết kế an toàn hoặc giá trị dẫn xuất có bảo vệ thay vì lưu bí mật gốc. Quyền xem log, retention và tuyến xuất log cũng thuộc mô hình đe dọa.

## 14. Ứng cứu khi nghi ngờ cookie hoặc token đã bị đánh cắp

Mục tiêu ứng cứu gồm **chặn truy cập đang diễn ra**, **xác định phạm vi và tác động**, **xử lý nguồn rò rỉ** và **giúp người dùng phục hồi an toàn**.

### Quy trình 8 bước

1. **Ghi nhận dấu hiệu:** cảnh báo bất thường, báo cáo người dùng, token bị phát hiện trong log hoặc hoạt động nhạy cảm không do người dùng thực hiện.
2. **Xác minh sơ bộ và phân loại mức độ:** tài khoản người dùng thường, tài khoản quản trị, token chỉ đọc hay token có quyền thay đổi; có dữ liệu nhạy cảm không.
3. **Giảm thiểu ngay:** thu hồi phiên nghi vấn và refresh token liên quan; với rủi ro cao cân nhắc thu hồi mọi phiên/thiết bị của tài khoản theo quy trình đã phê duyệt.
4. **Bảo vệ tài khoản:** đánh giá đổi mật khẩu, xác thực lại, kiểm tra MFA đã đăng ký, email khôi phục, API keys và quy tắc chuyển tiếp nếu phù hợp.
5. **Xử lý nguồn rò rỉ:** XSS, endpoint malware, extension, proxy logging, token trong URL, tích hợp bên thứ ba hoặc lỗ hổng session lifecycle.
6. **Điều tra hậu quả:** lập timeline thao tác, dữ liệu truy cập/xuất, thay đổi cấu hình và các phiên mới được tạo; lưu bằng chứng không chứa bí mật gốc.
7. **Khôi phục sử dụng:** sau khi loại bỏ nguồn gây lộ, cấp phiên mới qua xác thực phù hợp, xác minh không còn token cũ hoạt động.
8. **Đóng sự cố và cải tiến:** thông báo cho bên liên quan theo chính sách, cập nhật controls/test và theo dõi tái diễn.

**Lưu ý quan trọng:** thu hồi token hiện có không có tác dụng lâu dài nếu người dùng tiếp tục đăng nhập trên một thiết bị bị chiếm hoặc ứng dụng vẫn làm rò rỉ token qua cùng kênh.

### Thu hồi có cần xoay khóa ký JWT không?

**Không mặc nhiên.** Nếu chỉ một token người dùng bị lộ nhưng khóa ký của dịch vụ vẫn an toàn, việc xoay khóa ký toàn hệ thống có thể không cần thiết và gây ảnh hưởng nhiều dịch vụ. Thay vào đó, xử lý thu hồi phiên/token, TTL, cơ chế kiểm tra trạng thái và nguồn rò rỉ.

Nếu **khóa ký/token-signing key** thực sự bị lộ, phạm vi sự cố lớn hơn nhiều, khi đó cần một kế hoạch xoay khóa và vô hiệu hóa token theo kiến trúc. Hai tình huống phải được phân loại riêng.

### Đăng xuất mọi thiết bị có đủ không?

Chỉ đủ nếu cơ chế “đăng xuất mọi thiết bị” thật sự **thu hồi tất cả loại phiên liên quan** trong phạm vi cần bảo vệ. Trong hệ thống SSO nhiều ứng dụng, có thể cần xử lý:

- Phiên của ứng dụng A, B, C.
- Phiên ở nhà cung cấp danh tính.
- Refresh tokens, access tokens chưa hết hạn và thiết bị đã cấp quyền.
- Các phiên mobile/native không dùng cùng cookie browser.
- Khóa API hoặc long-lived credentials nếu bị ảnh hưởng.

Nhãn giao diện **“Logout all sessions”** không tự chứng minh những thành phần trên đều bị hủy; phải kiểm tra cơ chế và test thực tế.

## 15. Case study: phiên được dùng trái phép sau MFA hợp lệ

Giả sử dịch vụ quản lý tài khoản cho phép người dùng đăng nhập bằng mật khẩu và khóa bảo mật. Sau khi đăng nhập, dịch vụ cấp cookie phiên có thời gian sử dụng nhất định. Người dùng hoàn tất MFA vào buổi sáng; chiều cùng ngày, hệ thống phát hiện yêu cầu xuất dữ liệu với cùng định danh phiên nhưng hành vi khác thường.

### Giả định điều tra

- MFA ban đầu **thành công và hợp lệ**.
- Có bằng chứng cho thấy session cookie bị lộ tại một thành phần log hoặc thiết bị, nhưng chưa xác định chính xác đường lộ.
- Yêu cầu xuất dữ liệu **không cần xác thực lại**.
- Dịch vụ chưa có khả năng thu hồi một phiên cụ thể ngay lập tức.

### Phân tích

| Câu hỏi | Kết luận cần kiểm chứng |
| --- | --- |
| Yếu tố MFA có bị phá không? | Chưa có bằng chứng; sự cố có thể xảy ra ở vòng đời phiên |
| Cookie có phải bearer token không? | Xem implementation; nếu chỉ cần cookie hợp lệ để truy cập, nguy cơ replay hiện hữu |
| `HttpOnly` có bật không? | Cần kiểm tra, nhưng bật không chứng minh không có đường rò rỉ khác |
| Phiên có bị ràng buộc không? | Xác định cơ chế và liệu request bất thường có vượt qua được |
| Có step-up khi xuất dữ liệu không? | Nếu không, một phiên bị chiếm có thể đủ để làm thao tác nhạy cảm |
| Có cơ chế thu hồi ngay không? | Nếu thiếu, exposure kéo dài tới khi token hết hạn hoặc có biện pháp khác |
| Có thêm phiên hoặc API key được tạo không? | Cần tìm để tránh chỉ chặn một token mà bỏ sót quyền mới |

### Phương án cải tiến

1. Ngăn token/cookie vào log và thu hẹp quyền xem log; kiểm tra toàn bộ đường xuất log.
2. Dùng session ID khó đoán và cookie flags phù hợp, nhưng không coi đó là đủ.
3. Thêm **server-side revocation** hoặc một cơ chế tương đương, kiểm tra hiệu lực phiên tại nơi cấp quyền.
4. Giảm thời hạn phiên phù hợp rủi ro; thiết lập idle/absolute timeout.
5. Yêu cầu xác thực lại cho xuất dữ liệu quy mô lớn hoặc thay yếu tố bảo mật.
6. Ghi nhận hoạt động nhạy cảm, phát hiện bất thường nhưng tránh quyết định chỉ bằng IP.
7. Diễn tập tình huống token bị lộ bằng tài khoản test và xác nhận việc thu hồi có hiệu lực.

Kết luận của case study là **phải bảo vệ trạng thái sau khi MFA đã hoàn tất**, không phải “MFA vô dụng”. MFA vẫn cản trở nhiều nỗ lực chiếm tài khoản chỉ từ mật khẩu bị lộ.

## 16. Ma trận biện pháp và giới hạn còn lại

| Biện pháp | Lớp bảo vệ | Rủi ro còn lại |
| --- | --- | --- |
| FIDO2/WebAuthn chống phishing | Đăng nhập và chống chuyển tiếp thông tin xác thực theo origin | Session sau đăng nhập vẫn cần bảo vệ |
| `Secure`, `HttpOnly`, `SameSite` | Một số rủi ro truyền, script đọc cookie và cross-site requests | Endpoint compromise, XSS hành động trong phiên, log leakage |
| Chống XSS và quản trị third-party scripts | Mã chạy trong ngữ cảnh web | Mã độc hệ điều hành hoặc lộ token từ backend |
| Anti-CSRF và kiểm tra Origin phù hợp | Yêu cầu thay đổi trạng thái qua trình duyệt | Không thay chống XSS/session theft |
| Token/session TTL ngắn | Giới hạn cửa sổ sử dụng | Kẻ tấn công vẫn có thể hành động khi token còn hiệu lực |
| Refresh token rotation, reuse detection | Phát hiện/giảm một số đường lạm dụng refresh token | Không loại bỏ mọi access token còn sống |
| Server-side revocation | Chấm dứt quyền phiên cụ thể khi phát hiện sự cố | Không sửa nguyên nhân làm lộ token |
| Sender-constrained tokens | Giảm nguy cơ dùng token bị sao chép đơn lẻ | Mã độc trong client có thể sử dụng cơ chế ký hợp lệ |
| Step-up cho thao tác nhạy cảm | Giới hạn quyền của phiên không đủ mới/mạnh | Không thay phân quyền và bảo vệ giao dịch |
| Giám sát phiên, cảnh báo, audit | Phát hiện và hỗ trợ ứng cứu | Tín hiệu có false positives/false negatives |
| Quản lý endpoint, giới hạn extension | Giảm khả năng chiếm dữ liệu phiên tại thiết bị | Không loại bỏ lỗ hổng phía server |
| Quy trình recovery và đăng ký MFA chặt chẽ | Giảm bypass qua đường dự phòng | Phải kiểm tra cả IdP, ứng dụng và helpdesk |

Mức ưu tiên phụ thuộc dữ liệu và quyền của phiên. Với dịch vụ thông tin công khai, TTL và session hardening có thể là trọng tâm. Với cổng quản trị hạ tầng hoặc tài khoản tài chính, cần cân nhắc cả reauthentication, sự kiện giao dịch, ràng buộc token và khả năng thu hồi nhanh.

## 17. Thiết kế kiểm thử phòng thủ

Kiểm thử nên sử dụng **tài khoản, token và môi trường thử được cấp phép**, không thu thập hoặc tái sử dụng phiên của người khác. Không cần thực hiện hành vi đánh cắp thực tế để kiểm tra nhiều yêu cầu bảo vệ.

### 17.1. Kiểm tra cookie

- Sau đăng nhập, cookie phiên có `Secure` và `HttpOnly` phù hợp không?
- `SameSite` được chọn theo luồng ứng dụng và có kiểm soát CSRF bổ sung không?
- Cookie có dùng `__Host-` khi thích hợp, `Path=/` và không có `Domain` không?
- Session ID có được đổi sau đăng nhập và khi nâng đặc quyền không?
- Trình duyệt có gửi cookie qua các ngữ cảnh/host ngoài dự kiến không?

### 17.2. Kiểm tra vòng đời phiên

- Sau logout, **chính token cũ** còn được máy chủ chấp nhận không?
- Sau khi đổi mật khẩu hoặc gỡ MFA, những phiên nào phải bị thu hồi theo chính sách?
- Idle timeout và absolute timeout có được cưỡng chế phía máy chủ không?
- Khi admin thu hồi một phiên test, các request sau với token đó có bị từ chối không?
- Access token đã hết hạn có bị từ chối ngay cả khi chữ ký hợp lệ không?
- Khi refresh token rotation xảy ra, việc thử dùng lại token đã xoay có được xử lý theo chính sách không?

### 17.3. Kiểm tra thao tác nhạy cảm

- Phiên đã xác thực quá lâu có được phép thay MFA hoặc xuất dữ liệu nhạy cảm không?
- Nếu yêu cầu reauthentication, bằng chứng có thực sự được xác minh ở phía đáng tin không?
- Các API có cùng yêu cầu như giao diện web không, hay giao diện chặn nhưng API không chặn?
- Scope/quyền/token audience có được kiểm tra trước khi thao tác không?
- Khi đăng xuất ứng dụng, IdP và các ứng dụng khác còn phiên nào hoạt động theo chính sách SSO?

### 17.4. Kiểm tra phát hiện và logging

- Có log nguyên cookie, `Authorization` header hoặc refresh token không?
- Có thể xác định phiên nào đã truy cập dữ liệu mà không lưu nguyên secret không?
- Có cảnh báo khi thay MFA, tạo API key hoặc dùng phiên bất thường không?
- Khi phát hiện token rò rỉ, người vận hành có thể thu hồi nhanh và kiểm chứng việc thu hồi không?
- Bằng chứng điều tra có được lưu an toàn và giới hạn quyền/retention không?

### Tiêu chí đạt mẫu

| Kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Logout một phiên test | Request mới dùng session ID cũ bị từ chối |
| Hết hạn phiên test | Không thể tiếp tục chỉ nhờ cookie đã hết hiệu lực phía máy chủ |
| Thu hồi refresh token | Không dùng token đã thu hồi để xin quyền mới |
| Step-up cho thay yếu tố MFA | Phiên cũ không đủ điều kiện nếu chưa xác thực lại đúng chính sách |
| Kiểm tra log | Không có raw session/access/refresh token |
| Cấp phiên sau đăng nhập | Session ID mới, ID cũ không được nâng quyền theo cách không mong muốn |
| Cơ chế chống CSRF | Yêu cầu thay đổi trạng thái không hợp lệ bị từ chối theo thiết kế |
| Phân quyền API | Token không đủ scope/audience không được dùng cho tài nguyên ngoài phạm vi |

Không giả định kiểm thử `HttpOnly` thành công sẽ làm mọi tình huống XSS vô hại. Phải kiểm thử an toàn cả hành vi ứng dụng và phương thức cấp quyền cho các thao tác.

## 18. Những sai lầm phổ biến khi đánh giá sự cố

| Ngộ nhận hoặc sai lầm | Vì sao thiếu chính xác? | Cách hiểu hoặc xử lý đúng |
| --- | --- | --- |
| “Có MFA nên không thể bị chiếm phiên” | MFA thường bảo vệ lúc xác thực, token sống tiếp sau đó | Đánh giá cả vòng đời phiên |
| “Kẻ tấn công phải biết OTP để dùng cookie” | Bearer session có thể đã đại diện cho MFA hoàn tất | Bảo vệ và thu hồi cookie/token |
| “`HttpOnly` ngăn mọi tác động của XSS” | XSS có thể dùng phiên để thực hiện request | Chống XSS và xác minh thao tác nhạy cảm |
| “`SameSite` giải quyết toàn bộ CSRF” | Tùy cookie/luồng và ngữ cảnh request | Thiết kế CSRF defense phù hợp |
| “HTTPS là đủ để token không bị lộ” | Token có thể lộ tại endpoint, JS hoặc logs | Bảo vệ lưu trữ, runtime và log |
| “JWT có chữ ký thì không bị đánh cắp” | Chữ ký không che nội dung hay chống sao chép bearer token | Kiểm soát scope, TTL, storage, revocation |
| “JWT mã hóa sẵn mọi trường payload” | JWT thông thường không nhất thiết được mã hóa | Không lưu bí mật nhạy cảm trong payload dễ đọc |
| “Đổi mật khẩu là đã logout mọi nơi” | Token phiên/refresh có thể vẫn hợp lệ | Thực thi và kiểm tra chính sách thu hồi |
| “Xóa cookie là đã thu hồi bản sao bị mất” | Bản sao ở nơi khác có thể còn dùng được | Vô hiệu hóa phía máy chủ |
| “Đổi khóa ký JWT là bước đầu tiên cho mọi token leak” | Có thể không cần nếu khóa ký vẫn an toàn | Phân loại token leak và signing-key compromise |
| “Gắn IP cố định sẽ chống mọi session theft” | IP đổi hợp lệ, có NAT/VPN, có thể bị giả điều kiện | Xem IP là tín hiệu rủi ro, không phải bằng chứng bất biến |
| “DPoP hoặc mTLS làm client bị nhiễm mã độc an toàn tuyệt đối” | Mã độc có thể gây request từ chính client giữ khóa | Kết hợp endpoint hardening và giới hạn hành động |
| “FIDO2 bảo vệ cả cookie sau đăng nhập” | FIDO2 ràng buộc sự kiện xác thực với origin, không tự ràng buộc mọi bearer token | Bảo vệ phiên và sử dụng step-up khi cần |
| “Đăng xuất IdP tức thì đăng xuất mọi ứng dụng” | RP sessions có thể được quản lý độc lập | Kiểm tra SSO logout/revocation end-to-end |
| “Có cảnh báo IP mới thì chắc chắn có tấn công” | Người dùng có thể di chuyển, dùng VPN, mạng di động | Kết hợp nhiều tín hiệu và giảm false positives |
| “Bật log đầy đủ token để dễ điều tra” | Bản thân log trở thành nguồn rò rỉ | Chỉ lưu định danh/tín hiệu không nhạy cảm |

## 19. Bài tập tình huống

### Câu 1 — MFA hoàn thành nhưng phiên bị truy cập

Một nhân viên dùng mật khẩu và TOTP để đăng nhập. Hai giờ sau xuất hiện thao tác không do nhân viên thực hiện, dùng cùng session ID. Có đủ bằng chứng kết luận TOTP đã bị phá chưa?

**Đáp án gợi ý:** Chưa. Có thể session cookie/token bị chiếm hoặc bị lạm dụng sau xác thực. Cần kiểm tra nguồn phiên, khả năng XSS, thiết bị, log và hành vi token, đồng thời thu hồi phiên nghi vấn.

### Câu 2 — Cookie `HttpOnly`

Một website đã bật `HttpOnly` nhưng vẫn có lỗ hổng XSS. Có thể khẳng định mã độc không làm được gì với tài khoản đang đăng nhập không?

**Đáp án gợi ý:** Không. `HttpOnly` hạn chế JavaScript đọc cookie trực tiếp, nhưng mã XSS vẫn có thể khiến trình duyệt thực hiện các request được xác thực. Cần vá XSS và bảo vệ thao tác nhạy cảm.

### Câu 3 — Đăng xuất ở tab hiện tại

Người dùng nhấn Logout, trình duyệt xóa cookie, nhưng server chưa vô hiệu session ID. Tại sao vẫn nguy hiểm?

**Đáp án gợi ý:** Bản sao session ID ở nơi khác có thể tiếp tục được chấp nhận. Cần thu hồi phía máy chủ và xác minh request dùng ID cũ bị từ chối.

### Câu 4 — Access token hết hạn nhanh

Một API phát access token có thời hạn ngắn nhưng refresh token lưu lâu dài và không có cơ chế thu hồi. Cửa sổ rủi ro có thực sự ngắn không?

**Đáp án gợi ý:** Không nhất thiết. Nếu refresh token bị lộ, kẻ tấn công có thể xin access token mới. Cần bảo vệ refresh token, giới hạn vòng đời, rotation/binding và revocation.

### Câu 5 — Passkey chống phishing

Một tài khoản dùng passkey/WebAuthn có user verification. Sau đó thiết bị bị nhiễm mã độc có quyền cao và phiên ứng dụng bị lạm dụng. Điều này có chứng minh WebAuthn không chống phishing không?

**Đáp án gợi ý:** Không. WebAuthn có thể chống một lớp phishing trong xác thực ban đầu, nhưng không tự ngăn malware hoặc chiếm phiên sau đăng nhập. Cần phân biệt mô hình tấn công.

### Câu 6 — JWT có chữ ký hợp lệ

API chấp nhận mọi JWT có chữ ký đúng, không kiểm tra `aud`, `iss` và `exp`. Có vấn đề gì?

**Đáp án gợi ý:** Chữ ký không đủ để xác minh token phù hợp cho API và còn hiệu lực. API phải kiểm tra claims bắt buộc và chính sách thu hồi/độ mới tương ứng.

### Câu 7 — Token trong log

Một reverse proxy ghi nguyên `Authorization` header vào log để hỗ trợ điều tra. Vì sao đây là ranh giới tin cậy mới?

**Đáp án gợi ý:** Bất kỳ ai hoặc hệ thống nào truy cập log có thể tiếp xúc với bearer token. Cần che header nhạy cảm, giới hạn truy cập và rà soát những token đã bị ghi.

### Câu 8 — Phiên IP thay đổi

Một người dùng đang làm việc trên điện thoại chuyển từ Wi-Fi sang mạng di động. IP thay đổi nhưng phiên vẫn hợp lệ. Hệ thống nên khóa vĩnh viễn tài khoản không?

**Đáp án gợi ý:** Không. IP là tín hiệu rủi ro và có thể thay đổi hợp lệ. Dùng nhiều tín hiệu cùng mức độ rủi ro để quyết định nhắc xác thực lại, cảnh báo hoặc chặn phù hợp.

### Câu 9 — Tài khoản quản trị đổi MFA

Một ứng dụng cho phép phiên đã đăng nhập từ hôm qua thêm khóa bảo mật mới mà không yêu cầu xác thực lại. Rủi ro gì?

**Đáp án gợi ý:** Nếu phiên cũ bị chiếm, kẻ tấn công có thể đăng ký trình xác thực của họ và duy trì quyền truy cập. Cần step-up đủ mạnh, xác minh lại và cảnh báo thay đổi.

### Câu 10 — SSO nhiều ứng dụng

Người dùng logout khỏi cổng danh tính nhưng vẫn truy cập được một ứng dụng đã có phiên riêng. Có nhất thiết là lỗi MFA không?

**Đáp án gợi ý:** Không nhất thiết. Phiên IdP và RP có vòng đời riêng. Cần xem thiết kế single logout, token revocation, thời hạn và yêu cầu của tổ chức.

### Câu 11 — Sender-constrained token

Một API dùng token ràng buộc khóa DPoP. Điều này có làm mọi dạng tấn công XSS vô hại không?

**Đáp án gợi ý:** Không. Token ràng buộc khóa có thể giảm việc dùng token bị sao chép ở bên ngoài, nhưng mã XSS thực thi trong chính client có thể khiến client thực hiện request hợp lệ.

### Câu 12 — Phản ứng sự cố

Đội vận hành thu hồi phiên bị lộ, buộc đăng nhập lại nhưng không khắc phục extension độc hại trên thiết bị. Vì sao sự cố có thể lặp lại?

**Đáp án gợi ý:** Nguồn lộ phiên vẫn tồn tại; token mới có thể lại bị lộ hoặc bị lạm dụng. Cần đồng thời xử lý thiết bị/ứng dụng bị xâm phạm và xác minh các phiên mới an toàn.

## 20. Checklist hoàn thiện mô hình đe dọa

| Hạng mục | Câu hỏi bắt buộc |
| --- | --- |
| **Phạm vi** | Những ứng dụng, API, IdP và thiết bị nào có liên quan? |
| **Dữ liệu phiên** | Session IDs, cookies, access/refresh tokens nằm ở đâu? |
| **Mức xác thực** | Phiên được cấp sau MFA nào, độ mới được lưu/kiểm tra ra sao? |
| **Ranh giới client** | JS, extension, endpoint, storage có thể tiếp cận tài sản gì? |
| **Ranh giới máy chủ** | Token có bị đưa vào URL, logs, tracing hoặc hỗ trợ khách hàng không? |
| **Cookie controls** | `Secure`, `HttpOnly`, `SameSite`, scope, prefix có phù hợp? |
| **XSS/CSRF** | Có phòng ngừa ở cả trình duyệt và phía dịch vụ không? |
| **Token validation** | Issuer, audience, expiry, quyền và token binding có được xác minh? |
| **TTL và rotation** | Idle/absolute timeout, refresh rotation, session regeneration có rõ? |
| **Revocation** | Có thể thu hồi đúng phạm vi và kiểm tra token cũ bị từ chối không? |
| **SSO** | Phiên IdP, RP và mobile clients được quản lý nhất quán không? |
| **Sensitive actions** | Có xác thực lại/step-up và kiểm tra quyền cho thao tác nguy hiểm không? |
| **Phát hiện** | Có tín hiệu bất thường, audit không chứa raw token và cảnh báo không? |
| **Ứng cứu** | Có thể dừng truy cập, điều tra tác động và xử lý nguồn lộ không? |
| **Recovery** | Đường thay mật khẩu, MFA, thiết bị hoặc API key có bị lợi dụng để duy trì phiên không? |
| **Kiểm thử** | Có scenario an toàn chứng minh logout, revoke, expiry và step-up hoạt động không? |

## 21. Ghi nhớ

1. **MFA bảo vệ quyết định xác thực, còn session cookie/token bảo vệ tính liên tục của phiên.** Cả hai phải được thiết kế an toàn.
2. **Đánh cắp phiên không nhất thiết là phá MFA.** Một bearer token còn hiệu lực có thể được chấp nhận mà không yêu cầu lại yếu tố đã dùng khi đăng nhập.
3. **Cookie, session ID, access token và refresh token khác vai trò.** Chính sách lưu trữ, thời hạn, quyền và thu hồi phải phù hợp từng loại.
4. **`HttpOnly`, `Secure`, `SameSite` và HTTPS là các lớp phòng vệ cần thiết nhưng không bao phủ endpoint compromise, XSS hành động trong phiên hay log leakage.**
5. **FIDO2/WebAuthn giúp chống phishing lúc xác thực, không tự miễn nhiễm cho mọi phiên sau đó.** Xem xét bảo vệ phiên, ràng buộc token và step-up theo rủi ro.
6. **Đổi mật khẩu hay xóa cookie không mặc nhiên thu hồi mọi phiên.** Phải có cơ chế vô hiệu hóa phía dịch vụ và kiểm tra hiệu quả thực tế.
7. **Phòng XSS, CSRF, bảo vệ thiết bị và tránh token trong log** quan trọng không kém các bước kiểm tra MFA.
8. **Theo dõi, ứng cứu và phục hồi là một phần của xác thực.** Thu hồi token nhưng không xử lý nguồn gây lộ sẽ để nguy cơ tái diễn.
9. **Bảo vệ thay đổi MFA và thao tác có đặc quyền** bằng xác thực lại đủ mới, đúng phương thức và đúng phạm vi.
10. **Mô hình đe dọa phải ghi rõ tài sản, tác nhân, ranh giới và giả định**, thay vì kết luận “đã có MFA thì không còn nguy cơ”.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): khái niệm xác thực, phiên, xác thực lại và mức bảo đảm theo phiên bản hướng dẫn.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, cookie controls, hết hạn và thu hồi phiên.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): phòng mã script không đáng tin trong website.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): phòng các yêu cầu giả mạo dùng phiên của trình duyệt.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ token và quy trình OAuth.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): cơ chế ràng buộc token với bằng chứng kiểm soát khóa.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): xác thực mật mã theo origin và user verification.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, yêu cầu xác thực lại và bảo vệ recovery.

Khi triển khai thật, đối chiếu với **phiên bản tiêu chuẩn, kiến trúc token, trình duyệt, nhà cung cấp danh tính và mức rủi ro của hệ thống cụ thể**. Không có một thuộc tính cookie hay một cơ chế MFA đơn lẻ bảo vệ được mọi đường chiếm phiên.
