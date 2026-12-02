# Verifiable credentials và ranh giới với token truy cập

## 1. Mục tiêu và phạm vi

Trong một nền tảng quản lý danh tính tập trung, Keycloak quản lý realm, tài khoản, phiên đăng nhập, client, role và các luồng xác thực. Khi hệ thống cần tiếp nhận bằng chứng từ tổ chức bên ngoài, chẳng hạn chứng chỉ nghề nghiệp, tư cách thành viên hoặc quyền đại diện doanh nghiệp, mô hình tài khoản và token của một realm có thể chưa diễn đạt hết yêu cầu.

**Verifiable credential (VC)** là một cách biểu diễn các khẳng định có thể kiểm chứng bằng mật mã và gắn với bên phát hành. Nó giúp trả lời câu hỏi: “Tổ chức nào xác nhận thông tin này, và bằng chứng có đáp ứng điều kiện chấp nhận hay không?”. **Access token** phục vụ một câu hỏi khác: “Yêu cầu gọi tài nguyên này được cấp quyền gì trong ngữ cảnh hiện tại?”.

Sau bài học, người học có thể:

- Phân biệt issuer, holder, subject, verifier và authorization server.
- Giải thích vì sao một credential hợp lệ chưa đủ để cấp quyền truy cập API.
- Xác định chỗ đặt VC trong kiến trúc sử dụng Keycloak.
- Thiết kế bước chuyển từ kết quả kiểm chứng credential sang chính sách cấp quyền có giới hạn.
- Đánh giá replay, liên kết người giữ, trạng thái credential, quyền riêng tư và sự khác biệt giữa các tenant.

Bài tập trung vào kiến trúc IAM và giao thức chung; các ví dụ không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

## 2. Credential là bằng chứng về khẳng định

Giả sử một tổ chức đào tạo cấp cho An credential chứa khẳng định rằng An đã hoàn thành khóa “Vận hành hệ thống định danh”. An lưu credential trong ví. Sau đó, một đơn vị tuyển dụng yêu cầu An chứng minh có chứng chỉ tương ứng.

Trong tình huống này:

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Issuer | Phát hành credential và bảo vệ khóa ký | Tổ chức đào tạo |
| Holder | Giữ credential và trình bày bằng chứng khi cần | An hoặc ví được An sử dụng |
| Subject | Thực thể mà các khẳng định nói đến | Người học có chứng chỉ |
| Verifier | Kiểm tra bằng chứng và quyết định có chấp nhận cho một mục đích hay không | Đơn vị tuyển dụng |
| Trust authority hoặc cơ chế quản trị niềm tin | Xác định issuer nào được tin cho từng loại khẳng định | Danh sách tổ chức đào tạo được công nhận |

Holder và subject có thể là cùng một người, nhưng không phải lúc nào cũng vậy. Một người có thể giữ credential đại diện cho tổ chức; một người giám hộ có thể trình bày bằng chứng liên quan đến người được đại diện. Hệ thống phải xác định quan hệ này theo mô hình credential và chính sách của mình.

Credential có thể mô tả con người, tổ chức, thiết bị hoặc tài sản. Chữ ký hợp lệ bảo vệ tính toàn vẹn và giúp xác thực nguồn phát hành theo cơ chế khóa được sử dụng. Nó không tự chứng minh thông tin là đúng trong thế giới thực, issuer đủ thẩm quyền, hoặc người đang gửi yêu cầu chính là subject.

Một issuer không được công nhận vẫn có thể tạo credential có chữ ký hoàn toàn đúng. Vì vậy, **kiểm tra mật mã và quyết định tin cậy là hai bước riêng biệt**.

## 3. Credential, presentation và access token

### 3.1. Credential

Credential chứa các khẳng định do issuer phát hành cùng thông tin và cơ chế bảo vệ cần thiết để kiểm chứng. Tùy mô hình và định dạng, credential có thể mô tả loại credential, issuer, subject, thời gian hiệu lực, trạng thái và bằng chứng mật mã.

Một credential có thể được phát hành trước khi bên kiểm chứng cuối cùng tồn tại. Ví dụ, một chứng chỉ nghề nghiệp được cấp hôm nay có thể được trình cho nhiều nhà tuyển dụng trong thời gian hiệu lực.

### 3.2. Presentation

Presentation là bằng chứng mà holder cung cấp trong một lần trình bày. Tùy định dạng và giao thức, nó có thể chứa một hoặc nhiều credential, một phần thuộc tính được tiết lộ, cùng bằng chứng liên kết với holder hoặc ngữ cảnh phiên hiện tại.

Presentation giúp đáp ứng một yêu cầu cụ thể, chẳng hạn: chứng minh đủ 18 tuổi mà không gửi toàn bộ địa chỉ và ngày sinh, nếu loại credential và cơ chế mật mã hỗ trợ điều đó.

Không phải mọi định dạng VC đều có tiết lộ chọn lọc. Không được tự xóa vài thuộc tính khỏi một credential đã ký rồi kỳ vọng chữ ký vẫn hợp lệ.

### 3.3. Access token

Access token được authorization server cấp cho client nhằm truy cập resource server. Resource server đánh giá token cùng chính sách tài nguyên, thường liên quan đến issuer, audience, thời hạn, scope hoặc quyền được biểu diễn theo cấu hình của hệ thống.

Access token có thể là chuỗi opaque hoặc JWT. Vì vậy, “trông giống JWT” không xác định mục đích của một đối tượng. Một credential dùng định dạng JWT và một access token dùng JWT vẫn có kiểu dữ liệu, quy tắc kiểm chứng và mục đích bảo mật khác nhau.

| Tiêu chí | Verifiable credential / presentation | Access token |
|---|---|---|
| Mục đích chính | Cung cấp bằng chứng về khẳng định và nguồn phát hành | Chứng minh quyền truy cập tài nguyên đã được cấp |
| Câu hỏi trung tâm | Ai xác nhận điều gì, cho subject nào, bằng chứng có được chấp nhận không? | Yêu cầu này được gọi API nào và làm gì? |
| Nơi lưu giữ thường gặp | Ví hoặc nơi lưu credential của holder | Client hoặc thành phần trung gian theo kiến trúc ứng dụng |
| Đối tượng sử dụng | Verifier có chính sách chấp nhận phù hợp | Resource server có cấu hình chấp nhận token |
| Thời hạn | Có thể dài, ngắn hoặc không có thời điểm kết thúc được khai báo; verifier cần chính sách riêng | Thường ngắn để giới hạn cửa sổ sử dụng |
| Liên kết với giao dịch | Presentation có thể được ràng buộc với challenge, bên nhận và phiên kiểm chứng | Token được ràng buộc theo mô hình OAuth và loại token triển khai |
| Cấp quyền API | Cần một quyết định cấp quyền riêng | Là đầu vào trực tiếp cho quyết định của resource server |
| Trạng thái | Có thể có cơ chế đình chỉ, thu hồi hoặc kiểm tra trạng thái theo loại credential | Phụ thuộc thời hạn token, introspection, phiên và cơ chế thu hồi được triển khai |

Không dùng VC thay cho refresh token. Cũng không suy ra rằng credential bị thu hồi sẽ tự động vô hiệu hóa mọi access token đã được cấp từ trước.

## 4. Vị trí của Keycloak trong hệ thống VC

Keycloak thường giữ vai trò authorization server và OpenID Provider cho các ứng dụng. Các vai trò issuer credential, ví và verifier là những năng lực riêng cần được xác định rõ trong thiết kế.

Một triển khai có thể chọn một trong các mô hình sau:

1. **Dịch vụ issuer riêng:** Keycloak xác thực người dùng và cấp token cho API phát hành credential; dịch vụ issuer quản lý schema, bằng chứng và vòng đời credential.
2. **Verifier riêng:** Một dịch vụ tiếp nhận presentation, kiểm chứng và trả kết quả cho quy trình đăng nhập hoặc cấp quyền tích hợp với Keycloak.
3. **Thành phần mở rộng hoặc tính năng bổ sung của bản triển khai:** Một số năng lực có thể được cung cấp bởi feature, extension hoặc sản phẩm tích hợp, với mức độ hỗ trợ khác nhau.

Không suy ra rằng mọi phiên bản Keycloak đều có sẵn một bộ issuer, verifier và ví đầy đủ, hoặc có cùng khả năng tương tác với mọi hồ sơ VC. Trước khi thiết kế triển khai thực tế, cần xác nhận trên đúng phiên bản và thành phần đang sử dụng:

- Vai trò nào được hỗ trợ: phát hành, trình bày, kiểm chứng hay chỉ hỗ trợ một phần giao thức.
- Tính năng thuộc phạm vi ổn định, thử nghiệm hay do extension cung cấp.
- Định dạng credential, thuật toán, kiểu khóa, giao thức và hồ sơ nào được hỗ trợ.
- Cơ chế phân tách tenant, quản lý khóa, trạng thái credential và tương thích ví.
- Khả năng nâng cấp, vận hành nhiều nút và giới hạn hỗ trợ của nhà cung cấp.

Việc thêm một Identity Provider trong Keycloak không tự biến nhà cung cấp đó thành VC issuer hoặc verifier. Tương tự, một protocol mapper thêm claim vào JWT không tự tạo thành quy trình phát hành credential hoàn chỉnh.

## 5. Luồng phát hành và luồng trình bày

### 5.1. Phát hành credential

Một luồng phát hành thường bao gồm:

1. Holder chọn loại credential được phép nhận.
2. Issuer xác thực và kiểm tra điều kiện phát hành theo nghiệp vụ.
3. Ví hoặc client cung cấp bằng chứng cần thiết, bao gồm bằng chứng sở hữu khóa nếu hồ sơ yêu cầu.
4. Issuer phát hành credential theo định dạng đã thỏa thuận.
5. Holder lưu credential và quản lý việc sử dụng sau đó.

OpenID for Verifiable Credential Issuance (OpenID4VCI) mô tả các cơ chế giao thức để ví nhận credential từ issuer. Trong hệ thống phát hành, OAuth access token có thể dùng để gọi credential endpoint. Access token đó cho phép thực hiện thao tác phát hành; nó không phải chính credential được trả về.

Ví dụ quan hệ giữa các đối tượng:

```text
Đăng nhập / ủy quyền
        ↓
Access token dành cho dịch vụ phát hành
        ↓
Yêu cầu credential + bằng chứng theo hồ sơ
        ↓
Credential được issuer cấp cho holder
```

API phát hành phải kiểm tra điều kiện nghiệp vụ. Một tài khoản đã đăng nhập không mặc nhiên có quyền nhận chứng chỉ tốt nghiệp, giấy phép nghề nghiệp hoặc quyền đại diện tổ chức.

### 5.2. Trình bày và kiểm chứng

OpenID for Verifiable Presentations (OpenID4VP) phục vụ trao đổi yêu cầu và phản hồi trình bày credential giữa verifier và ví. Giao thức trao đổi presentation không thay thế chính sách tin cậy issuer hoặc chính sách cấp quyền API.

```mermaid
sequenceDiagram
    participant U as Người dùng và ví
    participant V as Verifier
    participant K as Keycloak
    participant C as Ứng dụng
    participant A as API nghiệp vụ
    C->>K: Bắt đầu luồng đăng nhập hoặc cấp quyền
    K->>V: Khởi tạo kiểm chứng theo chính sách
    V->>U: Yêu cầu bằng chứng và challenge
    U->>V: Presentation theo giao thức được hỗ trợ
    V->>V: Kiểm tra mật mã, trust, binding, trạng thái
    V-->>K: Kết quả có xác thực và gắn với phiên
    K->>K: Ánh xạ subject và đánh giá quyền
    K-->>C: Hoàn tất luồng cấp token được hỗ trợ
    C->>A: Access token dành cho API
    A->>A: Kiểm tra token và quyền tài nguyên
```

Sơ đồ thể hiện một kiến trúc tích hợp, không khẳng định Keycloak cung cấp sẵn toàn bộ các bước. Cách nối verifier với Keycloak phải dựa trên luồng được triển khai và hỗ trợ, ví dụ một tích hợp đăng nhập hoặc một cơ chế cấp token đã được thiết kế rõ.

Không giả định có thể gửi credential vào token endpoint OAuth theo bất kỳ trường nào và nhận access token. Token exchange, nếu được sử dụng, cũng cần xác nhận loại token đầu vào và trust relationship mà hệ thống thực sự hỗ trợ.

## 6. Từ bằng chứng sang quyền truy cập

Giả sử cổng đối tác cho phép một người tạo yêu cầu mua hàng khi họ chứng minh được vai trò đại diện mua sắm của công ty. Credential có thể mô tả:

```json
{
  "credential_kind": "OrganizationRepresentative",
  "issuer": "https://issuer.partner.example",
  "subject_ref": "pairwise-subject-reference",
  "organization_id": "ORG-042",
  "capacity": "procurement_requester",
  "valid_until": "2027-03-31T23:59:59Z"
}
```

Đây là dữ liệu minh họa khẳng định nghiệp vụ, **không phải một VC hợp lệ theo định dạng cụ thể**. Một credential thực cần cấu trúc và cơ chế bảo vệ theo hồ sơ đã chọn.

Verifier kiểm chứng credential và presentation, sau đó tạo kết quả nghiệp vụ như:

```json
{
  "verification_id": "verification-8d42",
  "policy_id": "partner-procurement-v3",
  "accepted": true,
  "organization_id": "ORG-042",
  "accepted_capacity": "procurement_requester",
  "verified_at": "2026-11-30T08:30:00Z",
  "usable_until": "2026-11-30T08:35:00Z"
}
```

Đối tượng này cũng là ví dụ nội bộ. Nó chỉ đáng tin khi được truyền qua kênh xác thực, có bảo vệ toàn vẹn và gắn với đúng giao dịch. Giá trị `accepted: true` do trình duyệt tự gửi lên không phải bằng chứng hợp lệ.

Chính sách cấp quyền có thể quyết định:

- Issuer được tin để xác nhận quyền đại diện cho `ORG-042`.
- Capacity này chỉ cho phép tạo yêu cầu mua hàng, không cho phép phê duyệt thanh toán.
- Access token chỉ có audience của API mua sắm và quyền `purchase-request:create`.
- Mỗi yêu cầu phải bị giới hạn trong tổ chức tương ứng.
- Quyền phê duyệt hoặc thay đổi thông tin ngân hàng vẫn yêu cầu kiểm soát khác.

Quyết định nên là một phép ánh xạ có giới hạn:

```text
Credential đã kiểm chứng
+ issuer được tin cho loại khẳng định
+ holder/subject phù hợp
+ yêu cầu nghiệp vụ hiện tại
+ tenant hiện tại
+ chính sách đang có hiệu lực
→ tập quyền tối thiểu được cấp
```

Không sao chép tùy ý một claim như `role: admin` từ credential sang realm role `admin`. Issuer bên ngoài không được quyền tự chọn tên quyền quản trị trong hệ thống nội bộ.

## 7. Những kiểm tra cần tách riêng

### 7.1. Định dạng và kiểu đối tượng

Chấp nhận đúng định dạng, phiên bản và kiểu credential/presentation mà hồ sơ hỗ trợ. Trình phân tích phải phân biệt credential với access token, ID token và các JWT khác.

Cần giới hạn kích thước, số lượng credential, độ sâu cấu trúc và loại bằng chứng trước khi thực hiện các thao tác tốn tài nguyên. Tránh để verifier tự tải tùy ý URL do người gửi cung cấp mà không có kiểm soát mạng và chính sách tin cậy.

### 7.2. Mật mã và nguồn khóa

Kiểm tra chữ ký hoặc bằng chứng theo định dạng được chọn, thuật toán được cho phép và quy tắc xác định khóa của issuer. Không tin khóa chỉ vì khóa được đính kèm trong dữ liệu đầu vào.

Nguồn khóa phải gắn với issuer thông qua cơ chế tin cậy đã quy định. Một định danh phi tập trung có thể là một lựa chọn trong một số hệ sinh thái; VC không mặc nhiên yêu cầu blockchain hoặc một phương thức DID cụ thể.

### 7.3. Trust của issuer

Xác định issuer được phép xác nhận điều gì. Một trường đại học có thể được tin để cấp bằng học thuật nhưng không có thẩm quyền cấp quyền đại diện cho mọi doanh nghiệp.

Trust policy nên có ít nhất phạm vi loại credential, nghiệp vụ, tổ chức hoặc khu vực áp dụng, quy trình đưa issuer vào danh sách và quy trình loại bỏ issuer.

### 7.4. Thời gian và trạng thái

Kiểm tra các ràng buộc thời gian theo định dạng, sai lệch đồng hồ được chấp nhận và chính sách độ mới của bằng chứng. Với credential có cơ chế trạng thái, kiểm tra theo đúng hồ sơ: chưa bị thu hồi, chưa đình chỉ hoặc điều kiện tương ứng.

Không phải credential nào cũng có status endpoint. Việc thiếu cơ chế trạng thái phải được xử lý như một đặc tính của loại credential và chính sách chấp nhận, không được tự coi là “đang hoạt động”.

Khi không truy cập được nguồn trạng thái, hệ thống cần quyết định rõ có từ chối, tạm dừng hay chấp nhận kết quả cache trong giới hạn nào. Hành động có rủi ro cao thường cần chính sách nghiêm hơn một thao tác xem nội dung công khai.

### 7.5. Holder binding và chống replay

Chữ ký của issuer trên credential chưa chắc chứng minh người trình bày sở hữu khóa được liên kết với credential. Việc holder binding có tồn tại và được bảo đảm như thế nào phụ thuộc định dạng và giao thức.

Khi hồ sơ hỗ trợ bằng chứng từ holder, verifier cần kiểm tra đúng khóa liên kết, challenge hoặc nonce, bên nhận dự kiến và ngữ cảnh phiên. Challenge phải khó đoán, có thời hạn ngắn, được tiêu thụ theo quy tắc của giao thức và không dùng lại cho giao dịch khác.

Một ảnh chụp credential hoặc một presentation từng hợp lệ không nên được chấp nhận lại chỉ vì chữ ký issuer vẫn đúng. Ngược lại, một credential có thể được trình nhiều lần hợp lệ nếu mỗi lần tạo presentation mới theo đúng cơ chế chống replay.

### 7.6. Subject và tài khoản cục bộ

Khi cần liên kết với tài khoản Keycloak, dùng quy tắc định danh rõ ràng. Không tự gộp tài khoản chỉ vì hai hệ thống cung cấp cùng một địa chỉ email, tên hiển thị hoặc số điện thoại.

Một định danh subject chỉ có ý nghĩa trong namespace của nó. Cần xét issuer, phạm vi identifier, bằng chứng liên kết và quy trình xử lý xung đột. Với nghiệp vụ đại diện, còn phải xác minh người giữ được quyền hành động cho subject hoặc tổ chức liên quan.

## 8. Tiết lộ chọn lọc và quyền riêng tư

Mục tiêu thường là chứng minh điều kiện đủ, thay vì thu thập toàn bộ hồ sơ cá nhân. Ví dụ:

| Nhu cầu ứng dụng | Dữ liệu nên yêu cầu | Dữ liệu thường không cần |
|---|---|---|
| Cho phép tham gia khóa học nâng cao | Chứng minh đã đạt chứng chỉ đầu vào | Toàn bộ bảng điểm và địa chỉ nhà |
| Xác nhận đại diện mua hàng | Tổ chức và capacity được chấp nhận | Hồ sơ nhân sự đầy đủ |
| Giới hạn nội dung theo tuổi | Bằng chứng đáp ứng ngưỡng tuổi nếu hồ sơ hỗ trợ | Ngày sinh chính xác |

SD-JWT là một cơ chế liên quan đến tiết lộ chọn lọc cho dữ liệu dựa trên JWT; các hồ sơ credential cụ thể quy định cách sử dụng nó. Các mô hình VC khác có thể dùng cơ chế khác. Không gộp mọi kỹ thuật này thành một định dạng duy nhất.

Tiết lộ chọn lọc không tự bảo đảm không thể liên kết nhiều lần sử dụng. Một identifier ổn định, khóa, chữ ký, thông tin trạng thái hoặc tổ hợp thuộc tính hiếm vẫn có thể giúp các bên đối chiếu người dùng giữa nhiều giao dịch. Mức độ chống liên kết phụ thuộc cả thiết kế mật mã, định dạng, giao thức và hành vi vận hành.

Trong triển khai Keycloak và các dịch vụ tích hợp:

- Chỉ ánh xạ vào token những thuộc tính API thực sự cần.
- Tránh lưu toàn bộ credential trong user attributes hoặc session notes nếu không có nhu cầu rõ ràng.
- Không ghi presentation, token, thông tin cá nhân đầy đủ hoặc khóa bí mật vào log.
- Giới hạn thời gian lưu kết quả kiểm chứng và dữ liệu nhận dạng.
- Đánh giá việc truy vấn trạng thái có tiết lộ thời điểm và nơi sử dụng credential cho issuer hoặc dịch vụ khác hay không.

Token càng chứa nhiều dữ liệu cá nhân, mỗi thành phần nhận hoặc ghi log token càng trở thành một điểm xử lý dữ liệu cần quản trị.

## 9. Vòng đời quyền và độ mới của bằng chứng

Credential có thể còn hiệu lực nhiều tháng, trong khi quyền truy cập một API thay đổi theo phút hoặc theo giao dịch. Đây là lý do không nên biến một lần kiểm chứng thành role vĩnh viễn mà không có chính sách duy trì.

Ví dụ:

```text
08:30  Presentation được chấp nhận
08:31  Access token được cấp, hết hạn sau 5 phút
08:32  Credential bị đình chỉ
08:33  API nhận access token còn hiệu lực
```

Ở bước cuối, API có thể vẫn chấp nhận token nếu nó chỉ kiểm tra token cục bộ và không có tín hiệu mới. Việc đình chỉ credential không tự truyền ngược vào token đã phát hành.

Kiến trúc cần lựa chọn cơ chế phù hợp:

- Token ngắn hạn để giới hạn thời gian quyền cũ còn sử dụng được.
- Kiểm chứng lại khi cấp hoặc làm mới quyền nhạy cảm.
- Kiểm tra trạng thái quyền ở thời điểm giao dịch đối với thao tác cần độ mới cao.
- Cơ chế thu hồi phiên hoặc quyền được triển khai và kiểm thử khi có sự kiện thay đổi đáng tin.
- Giới hạn thời gian sử dụng kết quả verifier và lưu provenance cho thuộc tính được dẫn xuất.

Refresh token chỉ cho phép yêu cầu token mới theo chính sách máy chủ. Nếu quy trình làm mới không kiểm tra lại điều kiện credential khi cần, quyền được dẫn xuất có thể tiếp tục tồn tại lâu hơn dự kiến.

Khi ánh xạ thành group hoặc role trong Keycloak, cần có quy trình xóa hoặc cập nhật quyền. Một role được thêm trong lần đăng nhập trước có thể vẫn tồn tại sau khi credential hết hạn nếu không có cơ chế quản lý vòng đời tương ứng.

## 10. Ranh giới tenant và quản trị khóa

Một nền tảng có nhiều tenant phải xác định phạm vi niềm tin của từng tenant. Issuer được tenant A chấp nhận không tự động được tenant B tin cậy.

Các thành phần cần ràng buộc với tenant hoặc phạm vi chính sách tương ứng:

- Danh sách issuer và loại khẳng định được tin.
- Yêu cầu presentation, callback và trạng thái giao dịch.
- Khóa ký, nguồn khóa, bản ghi trạng thái và cache kiểm chứng.
- Ánh xạ subject, tổ chức, role, group và audience API.
- Nhật ký kiểm toán và quyền quản trị cấu hình verifier.

Nếu nhiều tenant dùng chung một realm, ứng dụng và dịch vụ tích hợp vẫn cần cơ chế phân tách rõ ràng. Nếu dùng nhiều realm, cũng cần kiểm tra toàn bộ dịch vụ ngoài Keycloak; sự phân tách realm không tự bảo đảm mọi cache hoặc cơ sở dữ liệu verifier đã được phân tách đúng.

Không dùng cùng một chính sách chấp nhận cho mọi loại bằng chứng chỉ để đơn giản hóa cấu hình. Credential dùng cho truy cập phòng học và credential dùng cho phê duyệt giao dịch tài chính có yêu cầu tin cậy khác nhau.

Đối với issuer, quản lý khóa ký credential có vòng đời riêng. Việc xoay khóa ký token Keycloak không mặc nhiên xoay khóa credential của một issuer độc lập. Credential dài hạn còn cần chiến lược xác minh với khóa cũ, xử lý sự cố lộ khóa và duy trì dữ liệu cần thiết theo hồ sơ sử dụng.

## 11. Vận hành verifier trong hệ thống sẵn sàng cao

Verifier là một phần của đường đi đăng nhập hoặc cấp quyền, nên lỗi của nó có thể ảnh hưởng trực tiếp đến người dùng.

Một thiết kế nhiều nút cần chia sẻ hoặc đồng bộ trạng thái giao dịch đủ để bảo đảm:

- Nonce và giao dịch không bị dùng lại khi yêu cầu chuyển sang nút khác.
- Kết quả kiểm chứng chỉ hoàn tất đúng phiên và đúng client.
- Retry không tạo ra nhiều lần cấp quyền trái với ý nghĩa nghiệp vụ.
- Cache trạng thái và trust policy có giới hạn tuổi, phiên bản và phạm vi rõ ràng.
- Việc cập nhật issuer bị nghi ngờ hoặc chính sách khẩn cấp có hiệu lực theo thời gian dự kiến.

Giám sát nên phản ánh kết quả nghiệp vụ và nguyên nhân thất bại: issuer không được tin, credential sai kiểu, bằng chứng holder không hợp lệ, nonce hết hạn, trạng thái không kiểm tra được hoặc lỗi dịch vụ phụ thuộc.

Nhật ký có thể lưu mã giao dịch, tenant, phiên bản chính sách, thời điểm và mã kết quả đã được làm sạch. Chỉ lưu dấu vết nhận dạng issuer hoặc subject khi có nhu cầu và quy định dữ liệu phù hợp.

Không có quyền quản trị cấu hình verifier thì một người không nên có khả năng thêm issuer mới, đổi ánh xạ thành role quản trị hoặc tắt kiểm tra trạng thái. Những thay đổi này cần được coi là thay đổi chính sách cấp quyền quan trọng.

## 12. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng xử lý |
|---|---|---|
| API chấp nhận mọi JWT ký bởi một issuer quen thuộc | Nhầm credential hoặc token khác thành access token | Dùng bộ quy tắc riêng theo loại đối tượng, issuer, audience và mục đích |
| Chữ ký đúng thì cấp role ngay | Bỏ qua phạm vi trust và chính sách nghiệp vụ | Tách kiểm chứng bằng chứng khỏi quyết định cấp quyền |
| Dùng email trong VC để tự động nối tài khoản | Chiếm hoặc gộp nhầm tài khoản | Thiết kế account linking có xác minh và xử lý xung đột |
| Bỏ qua holder binding khi hồ sơ yêu cầu | Người khác có thể dùng credential bị sao chép | Kiểm tra bằng chứng holder và ràng buộc giao dịch |
| Credential bị thu hồi thì tin rằng token cũ cũng hết hiệu lực | Quyền cũ còn tiếp tục được sử dụng | Xác định rõ cửa sổ hiệu lực và cơ chế cập nhật quyền |
| Lưu toàn bộ credential vào access token | Lộ dữ liệu và tăng kích thước token | Chỉ cấp claim cần thiết cho API |
| Cho issuer bên ngoài tự đặt tên realm role | Mở rộng quyền ngoài ý muốn | Dùng bảng ánh xạ được quản trị và giới hạn theo tenant |
| Coi hỗ trợ một giao thức là hỗ trợ mọi ví | Lỗi tương tác khi chạy thực tế | Thỏa thuận hồ sơ và kiểm thử cùng ví, định dạng thực tế |
| Biến bằng chứng tạm thời thành group vĩnh viễn | Quyền tồn tại sau khi điều kiện ban đầu mất | Quản lý thời hạn, nguồn gốc và quy trình thu hồi quyền |

## 13. Bài tập thiết kế

Một cổng hỗ trợ doanh nghiệp dùng Keycloak cho đăng nhập. Người dùng có credential xác nhận là nhân viên hỗ trợ của một nhà phân phối. Cổng cho phép xem ticket của tổ chức, nhưng chỉ trưởng nhóm được phê duyệt hoàn tiền.

Hãy xây dựng thiết kế trả lời các yêu cầu sau:

1. Ai được tin để xác nhận quan hệ nhân viên và tổ chức? Issuer đó có được xác nhận quyền phê duyệt hoàn tiền không?
2. Credential cần tiết lộ những thuộc tính nào để xem ticket?
3. Presentation được gắn với phiên đăng nhập và người giữ như thế nào?
4. Làm sao liên kết subject với tài khoản Keycloak mà không dùng email làm bằng chứng duy nhất?
5. Access token có audience, quyền và phạm vi tổ chức nào?
6. Nếu nhân viên nghỉ việc ngay sau lần kiểm chứng, quyền cũ có thể tồn tại bao lâu?
7. Khi dịch vụ trạng thái không hoạt động, thao tác xem ticket và phê duyệt hoàn tiền có dùng cùng chính sách không?
8. Nhật ký nào đủ để điều tra một lần cấp quyền mà không lưu toàn bộ credential?

Một phương án hợp lý là chỉ dẫn xuất quyền xem ticket từ issuer đã được công nhận, ràng buộc quyền đó với tổ chức, dùng thời hạn ngắn và kiểm tra lại theo chính sách. Quyền hoàn tiền cần nguồn thẩm quyền và kiểm soát riêng; không suy rộng từ tư cách nhân viên.

## 14. Các nguyên tắc cần ghi nhớ

VC mang khẳng định có thể kiểm chứng. Presentation đưa bằng chứng vào một giao dịch. Access token thể hiện quyền đã được cấp cho việc truy cập tài nguyên. Các đối tượng này có thể cùng xuất hiện trong một luồng nhưng không hoán đổi vai trò cho nhau.

Trong kiến trúc sử dụng Keycloak, hãy xác định rõ thành phần nào phát hành credential, thành phần nào kiểm chứng, chính sách nào chuyển bằng chứng thành quyền và thành phần nào thực thi quyền ở API. Giữ quyền tối thiểu, phạm vi tenant, độ mới bằng chứng và quyền riêng tư xuyên suốt toàn bộ chuỗi đó.