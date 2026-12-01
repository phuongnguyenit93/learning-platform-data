# SP-initiated và IdP-initiated login

Trong SAML, SP-initiated và IdP-initiated mô tả bên khởi tạo giao dịch đăng nhập, không chỉ mô tả người dùng đang bấm vào màn hình của hệ thống nào. Điểm khác biệt quan trọng nhất là SP có tạo một `AuthnRequest` và lưu giao dịch đang chờ trước khi nhận kết quả hay không.

Keycloak có thể hỗ trợ cả hai mô hình khi làm Identity Provider cho ứng dụng SAML. Khi làm broker tới một IdP bên ngoài, cần phân tích riêng từng chặng vì phía ứng dụng và phía nguồn đăng nhập có thể khởi tạo giao dịch theo những cách khác nhau.

Bài học này giúp chọn mô hình phù hợp, cấu hình đường khởi chạy, hiểu vai trò của `InResponseTo` và `RelayState`, đồng thời xác định các kiểm tra bảo mật phải giữ trong mỗi luồng.

## 1. Phân biệt bằng thông điệp đầu tiên

| Tiêu chí | SP-initiated | IdP-initiated |
|---|---|---|
| Bên tạo giao dịch SAML ban đầu | SP | IdP |
| SP gửi AuthnRequest trước khi nhận Response | Có | Không có request tương ứng trong luồng unsolicited |
| SP có giao dịch đăng nhập đang chờ để đối chiếu | Có | Không theo cách tương quan request thông thường |
| InResponseTo | Tham chiếu request của SP theo profile | Không tạo một request giả để điền vào response |
| Điểm vào thường gặp | Trang đăng nhập hoặc tài nguyên được bảo vệ của ứng dụng | Cổng ứng dụng hoặc URL khởi chạy tại IdP |
| Hỗ trợ cần có tại SP | Xử lý phản hồi cho request đã gửi | Chủ động hỗ trợ và cho phép unsolicited response |
| Ràng buộc bảo mật nổi bật | Tương quan request–response | Chính sách tiếp nhận không có request và kiểm soát ngữ cảnh chặt chẽ |

`Unsolicited response` là response mà SP nhận được khi không có AuthnRequest tương ứng đang chờ. Đây là đặc điểm giao thức cần được hỗ trợ rõ ràng, không phải một lỗi mà SP nên bỏ qua bằng cách tắt kiểm tra trên toàn bộ tích hợp.

### Vị trí nút bấm không quyết định loại luồng

Một cổng ứng dụng có thể đặt liên kết đến:

```text
https://reports.example.org/login
```

Ứng dụng nhận truy cập rồi tạo AuthnRequest. Dù người dùng bấm liên kết trong cổng của IdP, đây vẫn là SP-initiated.

Ngược lại, nếu cổng yêu cầu IdP trực tiếp phát hành response cho ứng dụng mà không có AuthnRequest, đó là IdP-initiated.

Muốn xác định đúng, hãy quan sát chuỗi thông điệp thay vì suy từ logo hoặc nơi đặt nút “Đăng nhập”.

## 2. SP-initiated: ứng dụng yêu cầu đăng nhập

Giả sử ứng dụng báo cáo dùng Keycloak làm IdP:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Ứng dụng SP
    participant K as Keycloak IdP
    B->>S: Mở báo cáo cần xác thực
    S->>S: Tạo request ID và trạng thái đăng nhập
    S-->>B: Chuyển hướng với AuthnRequest
    B->>K: Gửi AuthnRequest
    K->>K: Kiểm tra SP, ACS và chính sách request
    K->>B: Xác thực hoặc dùng phiên SSO phù hợp
    K-->>B: Response có tương quan request
    B->>S: Gửi Response đến ACS
    S->>S: Xác minh chữ ký, điều kiện và InResponseTo
    S->>S: Tiêu thụ giao dịch, tạo phiên
    S-->>B: Trở về báo cáo được phép
```

### 2.1. SP cần lưu điều gì?

SP thường lưu trạng thái phục vụ giao dịch, chẳng hạn:

- Request ID.
- Thời điểm tạo và hạn sử dụng.
- IdP hoặc cấu hình tin cậy được chọn.
- Ngữ cảnh trình duyệt/phiên đăng nhập theo thiết kế.
- Đích nội bộ sau khi đăng nhập thành công.

Response không được coi là hợp lệ chỉ vì có `InResponseTo`. SP phải tìm thấy request đó trong trạng thái đang chờ phù hợp, kiểm tra các ràng buộc và tiêu thụ giao dịch theo quy tắc để tránh sử dụng lại.

### 2.2. Tương quan request–response

Ví dụ khái niệm:

```text
SP tạo:
  AuthnRequest.ID = _request_6271

IdP trả:
  Response.InResponseTo = _request_6271
  SubjectConfirmationData.InResponseTo = _request_6271

SP kiểm tra:
  _request_6271 còn là giao dịch hợp lệ đang chờ
  response đến đúng endpoint và đúng ngữ cảnh
  sau thành công, giao dịch được tiêu thụ
```

Tương quan này là một ràng buộc bổ sung quan trọng bên cạnh chữ ký. Chữ ký chứng minh nguồn và tính toàn vẹn theo phạm vi ký; nó không tự chứng minh SP đang chờ kết quả này trong phiên trình duyệt hiện tại.

### 2.3. Điều hướng đến tài nguyên ban đầu

Nếu người dùng mở một báo cáo cụ thể, SP có thể ghi nhớ đích đó trong trạng thái phía máy chủ hoặc sử dụng RelayState theo thiết kế.

Đích sau đăng nhập phải thuộc phạm vi được phép. Không lưu hoặc chuyển hướng tùy ý đến URL từ một tham số không được kiểm tra.

SP-initiated thường thuận lợi cho các liên kết sâu đến tài nguyên vì ứng dụng biết chính xác người dùng muốn mở gì trước khi bắt đầu đăng nhập.

## 3. IdP-initiated: IdP trực tiếp phát hành kết quả cho SP

Trong mô hình này, người dùng chọn ứng dụng từ cổng IdP hoặc mở URL khởi chạy do IdP cung cấp. IdP xác định SP đích, xác thực người dùng nếu cần rồi gửi response đến ACS đã đăng ký.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant K as Keycloak IdP
    participant S as Ứng dụng SP
    B->>K: Mở liên kết khởi chạy ứng dụng
    K->>K: Xác định SAML client được phép
    K->>B: Xác thực hoặc dùng phiên SSO phù hợp
    K-->>B: Response dành cho SP, không có request của SP
    B->>S: Gửi Response đến ACS
    S->>S: Áp dụng chính sách unsolicited response
    S->>S: Kiểm tra tin cậy, điều kiện, chống replay
    S->>S: Tạo hoặc xử lý phiên theo chính sách
    S-->>B: Mở trang đích được phép
```

IdP-initiated không có nghĩa người dùng được bỏ qua xác thực. Nếu chưa có phiên hợp lệ, Keycloak vẫn thực hiện luồng xác thực và chính sách của realm/client theo cấu hình.

### 3.1. Không có request để tham chiếu

Response không được điền một ID tùy ý vào `InResponseTo` rồi coi như đã có tương quan. Trong luồng unsolicited được hỗ trợ, các trường gắn với request phải được xử lý đúng profile và chính sách của SP.

Ví dụ khái niệm:

```text
IdP biết SP đích từ cấu hình khởi chạy.
SP không có AuthnRequest đang chờ cho lần đăng nhập này.

Response/Assertion vẫn phải ràng buộc:
  issuer tin cậy
  audience là đúng SP
  destination/recipient là ACS được phép
  cửa sổ thời gian hợp lệ
  chữ ký đáp ứng hợp đồng
  chống sử dụng lại theo chính sách
```

Không tắt kiểm tra `InResponseTo` cho mọi response để làm luồng IdP-initiated hoạt động. Nếu ứng dụng hỗ trợ cả hai, cần phân biệt đúng chính sách của từng trường hợp.

### 3.2. SP có thể từ chối hoàn toàn luồng này

Một SP chỉ hỗ trợ response trả lời request đang chờ có thể từ chối IdP-initiated bằng lỗi “không tìm thấy request” hoặc lỗi tương tự. Đây có thể là giới hạn hoặc chủ trương bảo mật của SP, không phải bằng chứng rằng chữ ký Keycloak bị sai.

Nếu SP không hỗ trợ unsolicited response, giải pháp thường là đặt liên kết đến trang khởi tạo đăng nhập của ứng dụng để giữ SP-initiated, thay vì nới lỏng các kiểm tra ở SP.

## 4. Cấu hình điểm khởi chạy IdP-initiated trong Keycloak

Khi Keycloak làm IdP, SAML client có thể cấu hình tên URL cho đăng nhập IdP-initiated. Nhãn thường gặp là **IDP Initiated SSO URL Name**.

Ví dụ:

```text
Realm: workforce
SAML Client ID / SP Entity ID:
  https://reports.example.org/saml/metadata

IDP Initiated SSO URL Name:
  reports
```

Đường khởi chạy tương ứng thường có dạng:

```text
https://sso.example.org/realms/workforce/protocol/saml/clients/reports
```

Dùng URL được sinh hoặc xác nhận theo triển khai thực tế nếu hệ thống có đường dẫn gốc hay hostname khác.

Các giá trị này có vai trò khác nhau:

| Giá trị | Chức năng |
|---|---|
| Client ID/SP Entity ID | Định danh SP trong hợp đồng SAML |
| Tên URL IdP-initiated | Chọn client qua đường khởi chạy của Keycloak |
| ACS URL | Nơi ứng dụng nhận response |
| RelayState mặc định, nếu cấu hình | Trạng thái/đích mà SP diễn giải theo hợp đồng |

Tên URL khởi chạy không thay thế entity ID và không phải bí mật xác thực. Biết đường dẫn đó không được cấp quyền dùng ứng dụng.

### 4.1. Các bước cấu hình

1. Tạo SAML client với đúng SP Entity ID và thông tin endpoint.
2. Giới hạn ACS và các URL liên quan theo hợp đồng ứng dụng.
3. Cấu hình chữ ký, NameID và thuộc tính như với một tích hợp SAML đầy đủ.
4. Xác nhận SP có hỗ trợ và cho phép IdP-initiated.
5. Chọn tên URL khởi chạy ổn định cho client.
6. Nếu có RelayState mặc định, thống nhất giá trị và quy tắc kiểm tra ở SP.
7. Kiểm thử cả khi chưa có phiên Keycloak, đã có phiên và đã có phiên ứng dụng.

Không dùng wildcard rộng cho ACS để thay cho việc xác định đúng endpoint nhận assertion.

## 5. RelayState: giữ trạng thái, không tạo ra xác thực

RelayState là dữ liệu ngoài nội dung XML SAML trong các binding hỗ trợ. Nó có thể là một mã tham chiếu trạng thái hoặc một giá trị mà SP dùng để chọn trang sau đăng nhập.

### Trong SP-initiated

SP có thể tạo một mã ngẫu nhiên trỏ đến trạng thái phía máy chủ:

```text
RelayState = opaque-state-93af

Tại SP:
  opaque-state-93af → giao dịch đăng nhập và đích /reports/monthly
```

SP phải kiểm tra nó theo cơ chế được triển khai. RelayState không thay thế việc kiểm tra request ID, chữ ký hoặc điều kiện assertion.

### Trong IdP-initiated

Có thể không tồn tại trạng thái do SP tạo trước đó. SP có thể dùng một RelayState mặc định được thống nhất với IdP, nhưng phải xác định rõ ngữ nghĩa và phạm vi chấp nhận.

Ví dụ hợp đồng có phạm vi hẹp:

```text
Giá trị nhận từ IdP: monthly-report
SP diễn giải thành: /reports/monthly
SP không coi giá trị này là URL tùy ý để chuyển hướng.
```

### Những điều không nên làm

- Dùng RelayState làm bằng chứng người dùng đã được xác thực.
- Chọn tenant hoặc tài khoản chỉ dựa vào một chuỗi RelayState chưa được ràng buộc với cấu hình tin cậy.
- Cho phép một URL bên ngoài tùy ý trở thành đích sau đăng nhập.
- Giả định RelayState luôn được bảo vệ bởi chữ ký XML của assertion.

Phạm vi bảo vệ RelayState phụ thuộc binding và cơ chế triển khai. Cần kiểm tra riêng thay vì suy từ việc assertion có chữ ký.

## 6. Rủi ro đặc trưng của IdP-initiated

### 6.1. Thiếu tương quan với hành động tại SP

SP không có một yêu cầu đăng nhập đã tạo trước để ràng buộc kết quả với ý định của trình duyệt hiện tại theo cách SP-initiated. Điều này làm các tình huống login CSRF hoặc nhầm ngữ cảnh tài khoản cần được đánh giá cẩn thận.

Một assertion ký hợp lệ có thể vẫn không phải kết quả mà người đang dùng trình duyệt mong muốn nhận. Kiểm tra chữ ký và audience là cần thiết nhưng không tự phục hồi tương quan request vốn không tồn tại.

### 6.2. Ghi đè phiên đang có

Giả sử trình duyệt đã đăng nhập ứng dụng với tài khoản A, sau đó nhận response IdP-initiated cho tài khoản B. Ứng dụng cần có chính sách rõ ràng:

- Từ chối chuyển tài khoản tự động.
- Yêu cầu xác nhận hoặc bắt đầu một luồng chuyển tài khoản riêng.
- Hoặc xử lý theo một quy trình khác đã được đánh giá và công bố.

Không âm thầm gộp tài khoản chỉ vì email giống nhau. Cần dùng định danh và issuer theo hợp đồng liên kết danh tính.

### 6.3. Phát lại kết quả

Do response không gắn với một request đang chờ, chống replay và cửa sổ hiệu lực cần được kiểm chứng theo chính sách SP. Tuy vậy, chống replay không thay thế mọi kiểm soát về ngữ cảnh đăng nhập hoặc ý định người dùng.

### 6.4. Nhiều IdP hoặc nhiều tenant

Nếu SP nhận response từ nhiều IdP, phải gắn issuer với đúng cấu hình tin cậy và phạm vi tenant. Không chọn khóa hoặc tenant chỉ từ dữ liệu chưa được xác minh rồi cấp quyền theo kết quả đó.

Một entity ID, alias hoặc tên ứng dụng trong URL chỉ giúp định tuyến cấu hình; nó không tự chứng minh người dùng thuộc tổ chức nào.

## 7. Các kiểm tra phải giữ ở cả hai mô hình

| Nhóm kiểm tra | Yêu cầu chung |
|---|---|
| Issuer | Chỉ chấp nhận nguồn đã đăng ký và đúng kết nối |
| Chữ ký | Xác minh đúng phần dữ liệu bằng khóa tin cậy |
| Audience | Assertion dành cho đúng SP |
| Destination và Recipient | Thông điệp đến đúng endpoint theo profile |
| Thời gian | NotBefore/NotOnOrAfter và clock skew có giới hạn |
| Subject confirmation | Đáp ứng điều kiện sử dụng assertion |
| Replay | Không dùng lại thông điệp ngoài chính sách |
| NameID và thuộc tính | Đúng định dạng, ý nghĩa và nguồn dữ liệu |
| Phân quyền | Chỉ cấp quyền theo chính sách ứng dụng |

Khác biệt chính nằm ở cách kiểm tra tương quan request và ngữ cảnh tiếp nhận unsolicited response. IdP-initiated không phải một phiên bản “bỏ bớt các bước xác minh” của SAML.

## 8. Cổng ứng dụng vẫn có thể giữ SP-initiated

Nhu cầu “người dùng bấm ứng dụng trong một cổng chung” không bắt buộc dùng IdP-initiated.

Hai cách triển khai:

| Cách đặt liên kết | Luồng thực tế | Đặc điểm |
|---|---|---|
| Cổng → URL đăng nhập ứng dụng → AuthnRequest → Keycloak | SP-initiated | SP có giao dịch chờ và tự quản lý đích |
| Cổng → URL khởi chạy IdP → Response đến ứng dụng | IdP-initiated | SP phải hỗ trợ unsolicited response |

Nếu người dùng đã có phiên Keycloak, SP-initiated vẫn có thể diễn ra nhanh mà không yêu cầu nhập lại mật khẩu, tùy chính sách. Tồn tại AuthnRequest không đồng nghĩa người dùng phải thấy thêm một màn hình đăng nhập.

Đây thường là cách đáp ứng trải nghiệm cổng ứng dụng trong khi giữ cơ chế tương quan của SP.

## 9. Chọn mô hình theo tình huống

### 9.1. Ứng dụng nội bộ mới, có kiểm soát tích hợp

Ưu tiên SP-initiated nếu nó đáp ứng yêu cầu. Ứng dụng tự lưu trạng thái, hỗ trợ liên kết sâu và kiểm tra request–response rõ ràng.

Nếu cần một mục trong cổng SSO, dùng liên kết đến endpoint khởi tạo của ứng dụng.

### 9.2. Ứng dụng SaaS chỉ định một luồng từ cổng IdP

Kiểm tra hướng dẫn và khả năng thực tế của sản phẩm. Nếu yêu cầu IdP-initiated, thống nhất rõ metadata, ACS, NameID, chữ ký, RelayState và hành vi khi có phiên ứng dụng khác.

Không giả định mọi gói dịch vụ hoặc mọi cấu hình của cùng một sản phẩm đều có hành vi giống nhau.

### 9.3. Ứng dụng quyền cao hoặc thao tác nhạy cảm

Đánh giá chặt việc chấp nhận unsolicited response và ngữ cảnh tài khoản. Có thể cần SP-initiated, xác thực mới hoặc bước xác nhận riêng cho thao tác nhạy cảm theo chính sách.

Không coi việc người dùng mở một URL khởi chạy là bằng chứng của MFA hoặc đồng ý thực hiện một giao dịch nghiệp vụ.

### 9.4. Nhu cầu mở một tài nguyên cụ thể

SP-initiated thường dễ quản lý trạng thái đích hơn vì ứng dụng nhận yêu cầu tài nguyên ban đầu. Với IdP-initiated, cần một hợp đồng điều hướng có phạm vi rõ thay vì truyền URL tùy ý qua RelayState.

## 10. Keycloak làm broker: phân tích từng chặng

Giả sử ứng dụng SAML dùng Keycloak, còn Keycloak sử dụng IdP doanh nghiệp:

```text
Chặng ứng dụng:
  Ứng dụng SP ⇄ Keycloak IdP

Chặng nguồn ngoài:
  Keycloak SP ⇄ IdP doanh nghiệp
```

Một lần đăng nhập có thể bắt đầu SP-initiated ở ứng dụng, rồi Keycloak tiếp tục tạo AuthnRequest riêng đến IdP doanh nghiệp. Có hai giao dịch với request ID và đối tượng tin cậy riêng.

Nếu IdP doanh nghiệp chủ động gửi unsolicited response đến Keycloak, Keycloak phải được cấu hình và hỗ trợ đúng kiểu khởi tạo đó. Đồng thời cần xác định kết quả sẽ đi đến client nào và theo giao thức nào.

Không suy rằng bật IdP-initiated cho một SAML client tự động làm mọi nguồn broker chấp nhận unsolicited response. Cũng không tự ghép URL broker hoặc dùng RelayState tùy ý để chọn client phía sau. Hãy dùng khả năng và metadata/đường khởi chạy được hỗ trợ trong phiên bản đang triển khai.

Nếu ứng dụng phía sau dùng OIDC, nó vẫn phải hoàn tất giao dịch OIDC hợp lệ theo thiết kế. Assertion SAML nguồn ngoài không được dùng trực tiếp như một access token của ứng dụng.

## 11. MFA, xác thực mới và phiên hiện có

SP-initiated hoặc IdP-initiated không tự quyết định người dùng có phải nhập mật khẩu hay thực hiện MFA hay không.

Hành vi phụ thuộc:

- Phiên SSO hiện tại có đáp ứng chính sách không.
- Luồng xác thực của realm và các yêu cầu client.
- Các yêu cầu SAML như ForceAuthn hoặc RequestedAuthnContext trong luồng có request.
- Chính sách của nguồn ngoài nếu Keycloak làm broker.
- Khả năng diễn giải và thực thi ngữ cảnh xác thực của hai bên.

Cần kiểm chứng với cả người dùng chưa có phiên và người dùng đã có phiên từ trước. Một lần thử chỉ dùng cửa sổ trình duyệt đang đăng nhập không chứng minh toàn bộ chính sách xác thực.

Logout cũng là vấn đề riêng: đăng xuất ứng dụng không mặc nhiên xóa phiên Keycloak hoặc phiên IdP nguồn ngoài. Người dùng có thể đăng nhập lại nhanh do phiên SSO còn hợp lệ; đó phải là hành vi đã được xác định, không phải kết luận dựa vào loại khởi tạo.

## 12. Ma trận kiểm chứng

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| SP-initiated, chưa có phiên | Đúng luồng xác thực, response khớp request |
| SP-initiated, đã có phiên Keycloak | Chính sách tái sử dụng phiên hoặc xác thực mới đúng yêu cầu |
| SP-initiated, InResponseTo sai | Không tạo phiên hợp lệ |
| Response trả về khi request đã hết hạn | Bị từ chối hoặc xử lý theo chính sách giao dịch rõ ràng |
| IdP-initiated được SP cho phép | Đúng client, đúng chủ thể, đúng trang đích |
| IdP-initiated gửi tới SP không hỗ trợ | Bị từ chối rõ ràng, không tắt kiểm tra để che lỗi |
| IdP-initiated trong trình duyệt đang là tài khoản khác | Không âm thầm ghép hoặc chuyển tài khoản trái chính sách |
| RelayState chứa đích ngoài phạm vi | Không chuyển hướng tùy ý |
| Assertion sai audience/recipient | Bị từ chối ở cả hai mô hình |
| Response ký bằng khóa không tin cậy | Bị từ chối ở cả hai mô hình |
| Dùng lại response đã xử lý | Không cấp truy cập ngoài chính sách |
| Request/response qua nhiều nút SP | Trạng thái tương quan và chống replay vẫn nhất quán |
| Đăng nhập qua broker | Mỗi chặng có đúng vai trò và giao dịch riêng |

Nên quan sát cả trạng thái SAML và kết quả ứng dụng. Việc ACS trả HTTP thành công chưa chứng minh ứng dụng tạo đúng phiên hoặc gán đúng quyền.

## 13. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| Từ cổng IdP bấm vào thì lỗi, từ ứng dụng thì được | SP có chấp nhận unsolicited response không; hai liên kết có khởi tạo cùng kiểu luồng không |
| “Không tìm thấy request” | Đây là IdP-initiated hay request SP đã hết hạn/mất trạng thái? |
| Request ID đúng nhưng vẫn không nhận | Ngữ cảnh phiên, cookie trình duyệt, trạng thái nhiều nút và thời hạn giao dịch |
| URL khởi chạy không xác định được client | Tên URL IdP-initiated, realm, hostname và đường dẫn triển khai |
| Đến sai trang sau đăng nhập | RelayState, trạng thái phía SP và cách diễn giải đích |
| Chuyển sang tài khoản không mong muốn | Phiên Keycloak/IdP, phiên SP và chính sách chuyển tài khoản |
| Assertion hợp lệ nhưng thiếu quyền | Mapper thuộc tính/role và quyết định phân quyền tại SP |
| Đăng xuất rồi quay lại tự đăng nhập | Phiên SSO ở Keycloak hoặc IdP ngoài vẫn còn hiệu lực |

Không giải quyết lỗi tương quan bằng cách chấp nhận mọi response. Trước tiên phải phân biệt một luồng unsolicited được cho phép với một phản hồi SP-initiated đã mất hoặc sai trạng thái.

## 14. Hợp đồng tích hợp nên ghi lại những gì?

Một bản mô tả ngắn có thể như sau:

```text
Ứng dụng: reports
SP Entity ID: https://reports.example.org/saml/metadata
IdP: Keycloak realm workforce
Luồng chính: SP-initiated
Liên kết từ cổng: https://reports.example.org/login
IdP-initiated: không dùng
ACS và binding: theo metadata SP đã xác nhận
Tương quan request: bắt buộc cho luồng chính
Đích sau đăng nhập: lưu trong trạng thái SP, giới hạn đường dẫn nội bộ
Chính sách phiên/tài khoản: không tự ghép tài khoản khác
```

Nếu dùng IdP-initiated, bổ sung tên URL khởi chạy, phạm vi chấp nhận unsolicited response, RelayState được phép, chính sách khi có phiên khác và bằng chứng kiểm thử về rủi ro ngữ cảnh đăng nhập.

Lựa chọn tốt là lựa chọn có thể giải thích rõ từ thông điệp đến trải nghiệm người dùng: ai tạo giao dịch, bên nhận đối chiếu kết quả với điều gì và ứng dụng sẽ làm gì khi kết quả không thuộc ngữ cảnh dự kiến. SP-initiated cung cấp tương quan request rõ ràng; IdP-initiated cần sự hỗ trợ chủ động và một chính sách tiếp nhận riêng cho việc không có request đó.