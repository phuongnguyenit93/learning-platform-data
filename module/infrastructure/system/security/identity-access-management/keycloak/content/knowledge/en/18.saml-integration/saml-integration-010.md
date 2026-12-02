# Single Logout và giới hạn liên thông

Single Logout, viết tắt SLO, là cơ chế phối hợp kết thúc các phiên liên quan trong một hệ thống đăng nhập liên kết. Với Keycloak làm Identity Provider, viết tắt IdP, và nhiều ứng dụng làm Service Provider, viết tắt SP, SLO giúp truyền ý định đăng xuất từ một bên đến những bên tham gia phù hợp.

SLO không phải một thao tác xóa cookie duy nhất. Mỗi SP có session riêng, Keycloak có phiên SSO và một số hệ thống còn có IdP ở phía trên hoặc sử dụng nhiều giao thức. Khả năng kết thúc phiên trên toàn chuỗi phụ thuộc vào cấu hình, đường truyền, trạng thái trình duyệt và cách từng ứng dụng thực thi logout.

Bài học trình bày cách hiểu phạm vi của SLO trong Keycloak, thiết kế hợp đồng liên thông và kiểm thử những giới hạn thực tế, độc lập với ngôn ngữ hoặc framework xây dựng ứng dụng.

## 1. Một người dùng có thể có nhiều phiên khác nhau

Sau khi đăng nhập qua Keycloak, trạng thái có thể tồn tại ở nhiều nơi:

```mermaid
flowchart TD
    B[Trình duyệt người dùng] --> K[Phiên SSO tại Keycloak]
    B --> A[Session cục bộ tại SP A]
    B --> C[Session cục bộ tại SP B]
    B --> D[Session cục bộ tại SP C]
    K -.-> U[Phiên tại IdP phía trên nếu dùng broker]
```

Cookie của Keycloak và cookie của SP nằm ở các origin hoặc phạm vi riêng. SP A không thể đơn giản xóa cookie của SP B bằng một lệnh từ trang của mình. Mỗi ứng dụng cần có cách nhận tín hiệu logout và kết thúc session mà nó quản lý.

Cần phân biệt ba mục tiêu:

| Mục tiêu | Phạm vi |
|---|---|
| Đăng xuất cục bộ | Kết thúc session của một ứng dụng |
| Kết thúc phiên SSO liên quan | Người dùng không tiếp tục tái sử dụng phiên Keycloak đó theo chính sách |
| Đăng xuất liên thông | Phối hợp kết thúc các session SP và thành phần liên quan trong phạm vi đã xác định |

Một nút “Đăng xuất” có thể chỉ thực hiện mục tiêu đầu tiên. Nếu phiên Keycloak còn hợp lệ, lần truy cập tiếp theo vào SP có thể đăng nhập lại mà không yêu cầu nhập credential.

### 1.1. Phạm vi phiên không đồng nghĩa mọi thiết bị

Một người có thể đăng nhập trên máy tính, điện thoại và trình duyệt riêng. Logout từ một phiên không mặc nhiên tương đương thu hồi mọi phiên của cùng một người dùng trên mọi thiết bị.

Nếu sản phẩm có chức năng “đăng xuất mọi thiết bị”, cần thiết kế và kiểm thử phạm vi đó riêng bằng khả năng quản trị hoặc thu hồi phiên được hỗ trợ. Không suy ra phạm vi toàn tài khoản chỉ từ tên gọi Single Logout.

## 2. Các thông điệp chính của SAML SLO

SAML sử dụng các thông điệp chuyên biệt để điều phối logout:

| Thông điệp hoặc dữ liệu | Vai trò |
|---|---|
| `LogoutRequest` | Yêu cầu một bên kết thúc phiên theo danh tính và phạm vi được chỉ ra |
| `LogoutResponse` | Trả trạng thái xử lý yêu cầu logout |
| `NameID` | Nhận diện chủ thể trong quan hệ giữa các bên |
| `SessionIndex` | Tham chiếu phiên SAML được biết trong quan hệ tích hợp khi được sử dụng |
| ID và `InResponseTo` | Tương quan response với request đang chờ |
| `RelayState` | Chuyển trạng thái ứng dụng theo binding và chính sách liên quan |

`SessionIndex` không phải cookie session nội bộ của SP. SP cần lưu và ánh xạ thông tin SAML nhận được lúc đăng nhập sang session mà nó tạo.

### 2.1. NameID và SessionIndex phải được giữ nhất quán

Khi assertion đăng nhập có NameID cùng SessionIndex, SP cần giữ dữ liệu cần thiết để xử lý SLO đúng phạm vi. Nếu SP chỉ lưu email hiển thị và bỏ thông tin liên kết phiên, nó có thể đăng nhập được nhưng không xử lý logout đúng.

Ví dụ về mối liên hệ:

```text
Keycloak phát hành:
  NameID = p_7m9K2vQx
  SessionIndex = SAML_SESSION_EXAMPLE

SP lưu liên kết:
  (IdP, NameID, SessionIndex)
       → session cục bộ APP_SESSION_EXAMPLE
```

Các giá trị chỉ minh họa. Không sử dụng chúng như tên trường nội bộ bắt buộc của Keycloak hoặc một thư viện cụ thể.

Việc có hay không có SessionIndex trong request có thể ảnh hưởng đến phạm vi xử lý theo giao thức và khả năng sản phẩm. Hai bên cần thống nhất, thử nhiều session và xác nhận không đăng xuất nhầm người hoặc bỏ sót phiên cần kết thúc.

## 3. Một luồng SP khởi tạo logout

Ví dụ người dùng đã truy cập SP A và SP B qua cùng một phiên SSO Keycloak:

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant A as SP A
    participant K as Keycloak
    participant B as SP B
    U->>A: Chọn đăng xuất liên thông
    A->>K: LogoutRequest theo binding đã thống nhất
    Note over A,K: Trao đổi có thể đi qua trình duyệt
    K->>B: Yêu cầu kết thúc phiên liên quan
    B-->>K: LogoutResponse hoặc kết quả theo cơ chế hỗ trợ
    K-->>A: LogoutResponse của yêu cầu ban đầu
    A-->>U: Hiển thị kết quả phù hợp
```

Đây là sơ đồ khái niệm. Trình tự hủy phiên cụ thể và cách chuyển thông điệp phụ thuộc triển khai; đường gửi giữa Keycloak và SP không nhất thiết là một kết nối trực tiếp giữa hai máy chủ.

Một triển khai cần thực hiện được các việc sau:

1. Xác định đúng session cục bộ đang khởi tạo logout.
2. Tạo và bảo vệ LogoutRequest theo hợp đồng SAML.
3. Keycloak xác minh yêu cầu, xác định phạm vi phiên và điều phối các bên liên quan theo cấu hình.
4. SP nhận thông điệp kết thúc đúng session mà nó quản lý.
5. Các response được xác minh và tương quan đúng.
6. Giao diện kết thúc quy trình mà không tự kích hoạt lại đăng nhập ngoài ý muốn.

Nếu một bước thất bại, hệ thống phải ghi nhận đúng giới hạn, thay vì mặc nhiên báo rằng mọi ứng dụng đều đã đăng xuất.

## 4. Keycloak khởi tạo logout và logout cục bộ

Logout có thể bắt đầu tại Keycloak, chẳng hạn qua một thao tác tài khoản hoặc quản trị được hỗ trợ. Khi đó Keycloak cần liên hệ các client tham gia theo khả năng và cấu hình liên quan.

Cần thử riêng:

- SP khởi tạo SLO.
- Keycloak khởi tạo logout cho phiên đang xét.
- Quản trị viên kết thúc phiên theo phạm vi được hỗ trợ.
- Người dùng chỉ đăng xuất cục bộ tại một SP.

Những đường này không nhất thiết có cùng thông điệp đầu vào, cùng khả năng nhận biết browser hoặc cùng hành vi chuyển trang.

### 4.1. Đăng xuất cục bộ vẫn có thể là hành vi được thiết kế

Một ứng dụng có thể cung cấp hai lựa chọn rõ ràng:

```text
Đăng xuất ứng dụng này
Đăng xuất các ứng dụng được liên kết theo phạm vi hỗ trợ
```

Ngôn từ phải phù hợp với khả năng đã kiểm chứng. Không ghi “đăng xuất khỏi mọi hệ thống” nếu có SP không tham gia SLO hoặc có IdP bên ngoài chưa được tích hợp logout.

Sau logout cục bộ, việc SSO đăng nhập lại tự động có thể là hành vi dự kiến. Nếu sản phẩm muốn buộc nhập credential lại, cần một chính sách xác thực lại phù hợp; không dùng kỳ vọng về SLO thay cho thiết kế đó.

## 5. Binding quyết định đường vận chuyển

SAML có nhiều binding, và các sản phẩm không nhất thiết hỗ trợ cùng một tập. Với logout, thường cần xem xét đường qua trình duyệt và những cơ chế trao đổi phía máy chủ mà hai bên thực sự hỗ trợ.

| Đường trao đổi | Đặc điểm | Giới hạn cần kiểm tra |
|---|---|---|
| HTTP Redirect qua trình duyệt | Chuyển thông điệp qua URL theo binding | Kích thước, cách ký binding và hành vi điều hướng |
| HTTP POST qua trình duyệt | Trình duyệt gửi form tới endpoint nhận | Cookie, state, chính sách trình duyệt và việc người dùng đóng trang |
| Cơ chế phía máy chủ tương thích | Không phụ thuộc hoàn toàn vào điều hướng của browser | Hỗ trợ thực tế, endpoint, xác thực kết nối và mạng giữa các bên |

Không coi việc một SP hỗ trợ SOAP hoặc một cơ chế back-channel ở sản phẩm khác là bằng chứng Keycloak và SP đó sẽ liên thông theo cơ chế ấy. Cũng không nhầm SAML logout với OIDC Back-Channel Logout chỉ vì cùng có từ logout.

Trong Keycloak, tùy chọn liên quan front-channel, binding và URL logout cần được kiểm tra theo phiên bản. Thay một tùy chọn không tự tạo endpoint hoặc khả năng xử lý còn thiếu ở phía SP.

### 5.1. Endpoint SLO khác endpoint ACS

ACS nhận response đăng nhập; SLO endpoint nhận thông điệp logout theo hợp đồng. Một SP có thể có các URL minh họa như:

```text
ACS: https://app.corp.example/saml/acs
SLO: https://app.corp.example/saml/slo
```

Đây là ví dụ, không phải đường dẫn bắt buộc. Không trỏ LogoutRequest vào ACS chỉ vì endpoint đó đang xử lý đăng nhập thành công.

Metadata cần phản ánh đúng `SingleLogoutService`, binding và vị trí endpoint nếu được dùng. Nhập metadata thành công chưa thay thế kiểm thử một chu trình logout hoàn chỉnh.

## 6. Bảo vệ thông điệp logout

Logout thay đổi trạng thái phiên nên không được coi là một thao tác không cần kiểm chứng. Các bên phải xác minh đúng đối tác và thông điệp theo binding cùng chính sách đã thống nhất.

Những điều cần kiểm tra gồm:

- Issuer thuộc đối tác đã đăng ký.
- Chữ ký của thông điệp hoặc chữ ký theo binding đáp ứng hợp đồng.
- Destination và endpoint nhận phù hợp.
- ID request, khoảng hiệu lực và chống phát lại theo khả năng giao thức, sản phẩm.
- Response tương quan đúng request đang chờ khi áp dụng.
- NameID, qualifier và SessionIndex được xử lý trong đúng ngữ cảnh IdP và SP.

Không coi TLS là thay thế cho mọi kiểm tra chữ ký SAML. HTTPS bảo vệ đường kết nối; chữ ký thông điệp có phạm vi cùng cơ chế tin cậy khác.

### 6.1. Không dùng dữ liệu chưa xác thực để chọn người bị đăng xuất

Nếu một endpoint lấy NameID từ request không được xác minh rồi xóa phiên tương ứng, bên ngoài có thể ép đăng xuất người khác. Nếu nó dùng NameID mà bỏ qua issuer hoặc phạm vi đối tác, hai nguồn có giá trị giống nhau có thể ảnh hưởng nhầm phiên.

Dùng thư viện SAML được duy trì để xác minh và xử lý đúng dữ liệu. Không tự phân tích XML rồi thực hiện logout dựa trên một phần tử `NameID` bất kỳ trong tài liệu.

### 6.2. RelayState và trang chuyển hướng cuối

RelayState không tự chứng minh danh tính hoặc quyền thực hiện logout. Nếu dùng nó để giữ đích quay về, cần kiểm soát giá trị theo chính sách ứng dụng, chẳng hạn đích đã đăng ký hoặc giá trị tương quan do hệ thống tạo.

Không cho phép một URL tùy ý trở thành đích chuyển hướng sau logout. Không đặt cookie, session ID hoặc thông tin bí mật trong URL chuyển hướng hay RelayState.

## 7. Vì sao front-channel logout có thể không hoàn tất?

Quy trình đi qua trình duyệt chịu ảnh hưởng của hành vi người dùng và chính sách web:

- Người dùng đóng tab hoặc điều hướng sang trang khác giữa quy trình.
- Một SP không phản hồi hoặc endpoint logout trả lỗi.
- Cookie và trạng thái tương quan không được gửi như ứng dụng dự kiến trong ngữ cảnh cross-site.
- Chính sách trình duyệt, sandbox hoặc cơ chế nhúng trang làm một bước không hoạt động.
- Proxy hoặc thành phần bảo vệ web từ chối URL, form hoặc kích thước thông điệp.
- Một client chưa có endpoint SLO tương thích.

Không có một cấu hình SameSite chung có thể được áp dụng máy móc cho mọi binding và mọi ứng dụng. Cần kiểm thử trên các browser được hỗ trợ, với đúng luồng Redirect hoặc POST và cách quản lý session của SP.

### 7.1. Phản hồi thành công không nên bị diễn giải quá phạm vi

Một LogoutResponse thành công thể hiện kết quả của phần xử lý mà bên phát hành phản hồi chịu trách nhiệm theo giao thức và triển khai. Muốn biết các SP còn truy cập được hay không vẫn cần kiểm tra session thực tế ở các bên liên quan.

SAML có trạng thái liên quan đến logout một phần, thường được nhắc đến là `PartialLogout`. Tuy nhiên, không phải mọi sản phẩm đều thể hiện đầy đủ trạng thái này lên giao diện hoặc hệ thống giám sát theo cùng một cách.

Cần biết Keycloak và SP trả, diễn giải và hiển thị tình trạng không hoàn tất như thế nào. Đừng suy ra rằng một trang báo đăng xuất thành công là bằng chứng độc lập về mọi session ở mọi hệ thống.

## 8. Giới hạn liên thông trong hệ thống hỗn hợp

### 8.1. Nhiều SP SAML với khả năng khác nhau

Một realm có thể phục vụ:

```text
SP A: đăng nhập và SLO đầy đủ
SP B: đăng nhập được, không có endpoint SLO phù hợp
SP C: chỉ hỗ trợ một binding khác cấu hình hiện tại
```

SSO thành công ở cả ba không đồng nghĩa SLO hoàn tất ở cả ba. Cần lập danh mục khả năng cho từng client và chọn cách xử lý những SP chưa tham gia được.

Phương án có thể gồm nâng cấp SP, bổ sung hỗ trợ logout được sản phẩm cho phép hoặc giảm thời hạn session theo chính sách được đánh giá. Không được mô tả giảm thời hạn như đã triển khai được SLO đầy đủ.

### 8.2. SAML và OIDC trong cùng một realm

Keycloak có thể phục vụ client dùng nhiều giao thức. Mỗi loại client có endpoint, cấu hình và khả năng nhận thông báo logout riêng.

Cần kiểm thử chuỗi cụ thể, ví dụ logout từ SP SAML có tác động thế nào đến client OIDC đã tham gia cùng phiên và ngược lại. Không dùng thông điệp SAML gửi thẳng tới một endpoint OIDC hoặc suy ra hỗ trợ liên giao thức chỉ vì các client cùng thuộc realm.

Ngay cả khi một session trung tâm được kết thúc, API đang chấp nhận một access token tự chứa còn hạn vẫn có thể cần cơ chế riêng để biết rằng quyền truy cập phải bị từ chối. Kết quả SLO của SP không tự sửa nội dung token đã phát hành.

### 8.3. Keycloak làm broker với IdP phía trên

Nếu người dùng đăng nhập qua một IdP bên ngoài, còn có một quan hệ logout khác:

```mermaid
flowchart LR
    A[SP ứng dụng] <-->|SAML logout theo cấu hình| K[Keycloak]
    K <-->|Giao thức và khả năng logout phía trên| I[IdP bên ngoài]
```

Logout ở Keycloak có thể chưa kết thúc phiên tại IdP phía trên nếu quan hệ đó không hỗ trợ hoặc chưa cấu hình đúng. Khi người dùng quay lại đăng nhập, IdP bên ngoài có thể xác thực lại bằng phiên còn tồn tại mà không yêu cầu nhập credential.

Cần xác định rõ mong muốn: kết thúc phiên ứng dụng và Keycloak, hay lan truyền lên IdP ngoài nữa. Một số IdP phục vụ nhiều hệ thống độc lập; logout lan truyền lên đó có thể ảnh hưởng rộng hơn phạm vi người dùng dự định.

## 9. SLO không thay thế quy trình khóa tài khoản

Đăng xuất và vô hiệu hóa danh tính có mục tiêu khác nhau. Người dùng sau khi logout vẫn có thể đăng nhập lại nếu tài khoản và credential còn hợp lệ.

Khi xử lý nghỉ việc hoặc tài khoản bị xâm phạm, cần đánh giá:

1. Trạng thái tài khoản tại nguồn danh tính và Keycloak.
2. Phiên SSO và các phiên ứng dụng thuộc phạm vi cần thu hồi.
3. Refresh token, phiên offline hoặc credential khác nếu hệ thống có sử dụng.
4. Các API hoặc hệ thống thực thi quyền ngoài phạm vi SAML session.
5. Độ trễ phản ánh trạng thái ở cache và ứng dụng.

Không coi một chu trình SLO thành công là bằng chứng người dùng không thể truy cập bằng credential hoặc kênh khác. SLO là một phần của xử lý vòng đời truy cập, cần được phối hợp với chính sách thu hồi.

## 10. Thiết kế khi logout một phần là điều có thể xảy ra

Một hệ phân tán không nên phụ thuộc vào giả định mọi SP luôn phản hồi. Cần có hành vi vận hành rõ ràng khi một bên không hoàn tất.

| Vấn đề | Quyết định cần có |
|---|---|
| Một SP không phản hồi | Timeout, cách ghi nhận và trạng thái trả cho người dùng |
| Browser rời quy trình | Những phiên nào đã kết thúc; cách hướng dẫn hoặc khôi phục luồng |
| Một SP không hỗ trợ SLO | Phạm vi cam kết và biện pháp bổ sung |
| LogoutResponse bị mất | Cách tương quan, hết hạn trạng thái chờ và tránh lặp vô hạn |
| Một thông điệp bị phát lại | Xử lý an toàn, không tạo vòng điều hướng hoặc tác động sai phiên |
| Người dùng truy cập lại ngay | Trải nghiệm với phiên còn lại và chính sách đăng nhập lại |

Không retry vô hạn chuỗi logout qua trình duyệt. Không để một SP lỗi làm người dùng bị kẹt trong vòng chuyển hướng liên tục.

### 10.1. Giới hạn thời gian session là lớp bổ sung

Một SP không nhận được logout có thể giữ session đến khi chính nó kết thúc. Absolute session timeout cung cấp một cận trên theo thiết kế; idle timeout có thể tiếp tục được kéo dài nếu người dùng vẫn hoạt động, tùy chính sách.

Ví dụ, “session hết hạn sau 30 phút không hoạt động” không đồng nghĩa quyền truy cập còn tồn tại tối đa 30 phút sau khi SLO thất bại. Người dùng tiếp tục gửi yêu cầu có thể làm mốc idle dịch chuyển.

Với thao tác nhạy cảm, ứng dụng có thể cần kiểm tra trạng thái hoặc quyền hiện hành theo một cơ chế được thiết kế riêng. Phải tính cả cache của cơ chế đó, thay vì chỉ giảm timeout ở Keycloak.

## 11. Quy trình cấu hình có thể kiểm chứng

### Bước 1: Lập bảng các bên tham gia

Với từng SP, ghi nhận:

- Entity ID.
- SLO endpoint và binding nhận request, response.
- Chứng thư và chính sách chữ ký.
- Cách sử dụng NameID và SessionIndex.
- Cách kết thúc session nội bộ.
- Thời hạn session và khả năng xử lý logout một phần.

Thêm IdP bên ngoài hoặc client giao thức khác nếu chúng nằm trong phạm vi cam kết.

### Bước 2: Kiểm tra metadata cùng cấu hình hai chiều

Cả hai bên phải biết đúng endpoint và khóa tin cậy. Keycloak gửi đúng thông điệp chưa đủ nếu SP không biết khóa ký tương ứng; SP gửi LogoutRequest đúng chưa đủ nếu client Keycloak không có cấu hình liên quan phù hợp.

Sau khi nhập metadata, kiểm tra lại giá trị có hiệu lực thay vì giả định mọi tùy chọn đã được bật.

### Bước 3: Đăng nhập vào nhiều SP trong cùng kịch bản

Tạo một phiên SSO và truy cập ít nhất hai SP. Ghi nhận các session thử nghiệm, NameID và SessionIndex qua công cụ quan sát nội bộ an toàn.

Không lưu cookie hoặc thông điệp còn hiệu lực vào báo cáo dùng chung. Chỉ giữ mã tương quan và bằng chứng đã loại dữ liệu nhạy cảm.

### Bước 4: Thực hiện logout theo từng điểm khởi tạo

Thử từ SP A, SP B và Keycloak nếu các đường này được hỗ trợ. Sau mỗi lần, dùng trạng thái mới để tránh kết quả của phép thử trước ảnh hưởng đến phép thử sau.

### Bước 5: Kiểm tra truy cập thật tại mọi SP

Yêu cầu một tài nguyên được bảo vệ hoặc gọi một API dùng session ứng dụng. Kiểm tra xem session cũ còn được chấp nhận không và việc quay về trang đăng nhập có tự dùng lại phiên trung tâm hay IdP phía trên không.

Nút Back hoặc nội dung còn hiển thị từ cache trình duyệt không đủ để kết luận session còn hợp lệ. Cần một yêu cầu mới tới tài nguyên được bảo vệ.

## 12. Ma trận kiểm thử SLO

| Tình huống | Điều cần chứng minh |
|---|---|
| SP A khởi tạo khi A và B cùng có session | Kết thúc đúng các phiên trong phạm vi cam kết |
| Keycloak khởi tạo logout | Các client hỗ trợ nhận thông báo và xử lý đúng |
| Chỉ logout cục bộ ở A | B và SSO có hành vi đúng với thiết kế đã công bố |
| Một người có hai browser độc lập | Không suy diễn phạm vi từ một browser sang mọi thiết bị |
| Một SP không phản hồi | Quy trình kết thúc trong thời gian kiểm soát và ghi nhận thiếu sót |
| Browser bị đóng giữa chừng | Xác định được phần đã hoàn tất và phần còn lại |
| Request có chữ ký sai hoặc issuer sai | Không dùng dữ liệu đó để thay đổi phiên trái chính sách |
| Response sai `InResponseTo` | Không kết thúc nhầm trạng thái đang chờ |
| Phát lại thông điệp cũ | Xử lý an toàn, không gây vòng lặp hoặc tác động sai |
| NameID đúng nhưng SessionIndex khác | Phạm vi xử lý đúng hợp đồng và triển khai |
| Các browser được hỗ trợ với POST hoặc Redirect | Cookie và tương quan hoạt động đúng |
| Có IdP phía trên | Hiểu rõ logout có lan truyền và có tự SSO lại hay không |
| Có client OIDC cùng phiên | Hành vi liên giao thức được xác nhận riêng |
| Chứng thư ký được xoay | Mọi phía vẫn xác minh đúng thông điệp trong giai đoạn chuyển tiếp |

Thử thêm khi có nhiều node SP. Một node có thể đã hủy session trong khi node khác vẫn giữ trạng thái nếu cơ chế session phân tán hoặc thông báo nội bộ không nhất quán.

## 13. Chẩn đoán theo biểu hiện

| Biểu hiện | Khả năng cần kiểm tra |
|---|---|
| Logout ở SP rồi vào lại được ngay | Chỉ xóa session cục bộ; Keycloak hoặc IdP phía trên còn phiên |
| Keycloak đã logout nhưng SP vẫn truy cập được | Session SP chưa bị hủy hoặc thông điệp không tới được |
| Vòng chuyển hướng lặp lại | Tương quan request, RelayState, endpoint hoặc logic tự đăng nhập lại |
| Logout chỉ hoạt động ở một browser | Cookie, cross-site navigation, binding hoặc chính sách browser |
| SP không nhận request | SLO URL, metadata, binding, mạng hoặc cấu hình client |
| Request tới nhưng bị từ chối | Chữ ký, issuer, destination, NameID, SessionIndex hoặc thời gian |
| Chỉ một số node SP còn session | Cơ chế lưu session và vô hiệu hóa giữa các node |
| Có LogoutResponse thành công nhưng app vẫn hoạt động | App dùng session khác hoặc chưa thực thi hủy trạng thái cần thiết |
| Logout nội bộ được nhưng quay lại broker tự đăng nhập | Phiên tại IdP bên ngoài còn tồn tại |

Phân biệt ba loại bằng chứng:

```text
Thông điệp đã được gửi
Thông điệp đã được bên nhận chấp nhận
Session cần kết thúc thực sự không còn được sử dụng
```

Chỉ loại cuối cùng chứng minh hành vi mà người dùng và hệ thống cần.

## 14. Quan sát và thông báo cho người dùng

Log nội bộ nên có mã tương quan giữa request, response và các client liên quan; kết quả xử lý; timeout; cùng nguyên nhân lỗi ở mức phù hợp. Không ghi toàn bộ assertion, cookie hoặc session secret.

Một báo cáo hữu ích có thể mô tả:

```text
Khởi tạo từ SP A
Phiên Keycloak trong phạm vi đã kết thúc
SP A xác nhận hủy session
SP B không phản hồi trước timeout
Không có bằng chứng SP B đã kết thúc session
```

Giao diện cho người dùng cần diễn đạt đúng mức hệ thống biết. Nếu một phần chưa hoàn tất, hướng dẫn thao tác phù hợp theo chính sách sản phẩm, thay vì hứa rằng mọi nơi đều đã đăng xuất.

Sau logout, tránh tự điều hướng tới một trang được bảo vệ lập tức kích hoạt SSO rồi làm người dùng nghĩ rằng thao tác không hoạt động. Trang kết thúc và nút đăng nhập lại nên có hành vi dễ hiểu.

## 15. Tình huống thực tế

Một doanh nghiệp có Keycloak và ba SP. Người dùng chọn “đăng xuất toàn bộ” tại cổng nội bộ. Cổng xóa session của mình và gửi LogoutRequest; Keycloak kết thúc phiên liên quan và điều phối logout cho các client có cấu hình phù hợp.

SP kế toán xử lý được request và xóa session. SP báo cáo không có endpoint SLO tương thích nên vẫn giữ session cục bộ. Ngoài ra, Keycloak đang broker qua một IdP bên ngoài chưa cấu hình logout lan truyền.

Người dùng mở lại cổng và được đăng nhập qua IdP phía trên mà không nhập mật khẩu; đồng thời SP báo cáo vẫn truy cập được bằng session cũ. Đây là hai giới hạn khác nhau: phạm vi lên IdP nguồn và khả năng kết thúc session tại một SP.

Nhóm triển khai lập lại danh mục khả năng, sửa lời hiển thị phù hợp với phạm vi thực tế và bổ sung tích hợp logout khi sản phẩm hỗ trợ. Họ kiểm tra quyền truy cập bằng yêu cầu mới tại từng SP, thử browser bị đóng giữa quy trình và ghi nhận timeout cùng logout một phần.

Với yêu cầu thu hồi khẩn cấp, họ dùng quy trình quản trị danh tính và phiên riêng, đồng thời xử lý các kênh truy cập nằm ngoài phạm vi SAML SLO. Nhờ vậy, logout thông thường và thu hồi bảo mật đều có mục tiêu cùng bằng chứng rõ ràng.

## 16. Tiêu chí hoàn thành

Một thiết kế SLO sẵn sàng vận hành cần có:

- Phạm vi phiên và các ứng dụng tham gia được công bố rõ ràng.
- Endpoint, binding, khóa tin cậy và chính sách chữ ký tương thích hai chiều.
- NameID cùng SessionIndex được lưu và xử lý đúng ngữ cảnh.
- Bằng chứng session thực tế bị kết thúc, không chỉ có thông điệp thành công.
- Hành vi có kiểm soát khi một SP lỗi hoặc browser rời quy trình.
- Kiểm thử qua các browser, nhiều node và các giao thức có trong phạm vi.
- Giới hạn đã biết đối với IdP phía trên, session ứng dụng và token khác.
- Quy trình riêng cho khóa tài khoản hoặc thu hồi truy cập khẩn cấp.

SLO có giá trị khi các bên phối hợp được trong phạm vi đã thống nhất và hệ thống biết cách xử lý phần không hoàn tất. Hiểu rõ giới hạn liên thông giúp Keycloak cung cấp trải nghiệm đăng xuất nhất quán với khả năng thực tế của toàn bộ chuỗi danh tính.