# Điều khoản sử dụng và required actions phù hợp

Trong chương **Đăng ký và khôi phục**, một tài khoản được tạo thành công chưa đủ để kết luận rằng tài khoản đã sẵn sàng sử dụng dịch vụ. Người dùng có thể chưa xác minh hộp thư, chưa thiết lập phương thức xác thực bổ sung hoặc chưa chấp thuận điều khoản đang áp dụng. Keycloak cung cấp **required actions** để đưa những công việc còn thiếu vào hành trình xác thực.

Bài học thuộc phạm vi `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`: thiết kế chính sách danh tính tập trung cho nhiều ứng dụng, nhiều phương thức đăng nhập và nhiều nhóm người dùng. Các ví dụ áp dụng cho ứng dụng web, thiết bị di động, hệ thống dùng OIDC hoặc SAML; chúng không phụ thuộc ngôn ngữ lập trình hay framework của ứng dụng.

Sau bài học, người học cần có thể:

- Phân biệt điều khoản sử dụng, thông báo quyền riêng tư, consent của client và yêu cầu bảo mật tài khoản.
- Chọn required actions dựa trên trạng thái tài khoản và mức độ rủi ro.
- Đặt bước chấp thuận tại đăng ký hoặc đăng nhập mà không tạo luồng lặp vô ích.
- Thiết kế việc chấp thuận lại khi điều khoản thay đổi, bao gồm bằng chứng và phiên đang tồn tại.
- Kiểm tra các đường đi qua IdP, khôi phục tài khoản và môi trường nhiều tenant.

## 1. Bốn quyết định cần tách biệt

Một màn hình có nhiều ô đánh dấu thường che giấu nhiều loại quyết định khác nhau. Trước khi cấu hình Keycloak, hãy xác định ý nghĩa của từng quyết định.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Điều khoản sử dụng | Người dùng có chấp thuận các điều kiện cung cấp dịch vụ không? | Chấp thuận điều khoản của nền tảng học tập phiên bản `2026-11` |
| Thông báo quyền riêng tư | Người dùng được cung cấp thông tin gì về việc xử lý dữ liệu? | Thông báo về mục đích, thời hạn lưu và đầu mối liên hệ |
| Consent đối với client | Client được nhận hoặc sử dụng những thông tin, phạm vi truy cập nào? | Ứng dụng đối tác yêu cầu thông tin hồ sơ |
| Required action bảo mật | Tài khoản cần hoàn thành bước nào trước khi tiếp tục? | Xác minh email, thay mật khẩu tạm thời, đăng ký OTP |

Không suy ra rằng người dùng đã đồng ý nhận quảng cáo chỉ vì họ chấp thuận điều khoản. Tương tự, sự kiện cấp quyền cho một client không tự chứng minh rằng người dùng đã đọc và chấp thuận một bản điều khoản cụ thể.

Một yêu cầu chấp thuận phải gắn với mục đích rõ ràng. Những lựa chọn tùy ý, chẳng hạn nhận bản tin, nên có trạng thái riêng và không trở thành điều kiện bắt buộc chỉ vì chúng xuất hiện cùng trang đăng ký. Việc nội dung nào cần chấp thuận, chỉ cần thông báo hay có quyền rút lại phải được chủ sở hữu chính sách xác định trước; nhóm IAM triển khai đúng quyết định đó.

## 2. Required action nằm ở đâu trong hành trình xác thực?

Hãy coi required action là một công việc đang chờ hoàn thành của tài khoản. Có ba câu hỏi độc lập:

1. **Khả dụng:** loại action đã được bật trong realm chưa?
2. **Áp dụng:** tài khoản này có bị yêu cầu thực hiện action không?
3. **Hoàn tất:** điều kiện thành công của action đã được đáp ứng chưa?

Bật một loại action không đồng nghĩa mọi người dùng sẽ lập tức thấy màn hình đó. Đặt làm mặc định cho người dùng mới cũng không phải kế hoạch cập nhật toàn bộ tài khoản cũ. Trong Keycloak, điểm cấu hình các loại action là **Authentication → Required actions**; giao diện có thể khác đôi chút giữa các phiên bản. Cần kiểm tra bản đang triển khai thay vì sao chép ảnh màn hình của bản khác. [Tài liệu quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Luồng khái niệm cho một người dùng tương tác:

```mermaid
flowchart TD
    A[Ứng dụng bắt đầu đăng nhập] --> B[Xác thực danh tính tại Keycloak hoặc IdP]
    B --> C[Đánh giá chính sách và các bước còn thiếu]
    C --> D{Có action bắt buộc?}
    D -- Có --> E[Hiển thị và xử lý action]
    E --> F{Hoàn thành hợp lệ?}
    F -- Có --> C
    F -- Từ chối hoặc thất bại --> G[Chưa hoàn tất hành trình vào ứng dụng]
    D -- Không --> H[Hoàn tất phản hồi đăng nhập cho ứng dụng]
```

Sơ đồ mô tả quyết định nghiệp vụ, không cố định thứ tự nội bộ của mọi flow. Đăng ký tự phục vụ có thể thu nhận chấp thuận ngay trên biểu mẫu, trong khi tài khoản được cấp sẵn có thể thực hiện action ở lần đăng nhập sau đó.

Required action cũng không phải giấy phép truy cập dữ liệu. Một người dùng đã hoàn tất mọi action vẫn cần role, group hoặc chính sách phân quyền thích hợp. Ngược lại, có role quản trị không phải lý do bỏ qua các bước bảo vệ tài khoản.

## 3. Chọn action từ rủi ro cần xử lý

Tên hiển thị trong bảng là các action thường gặp. Không nên bật toàn bộ chỉ để tạo cảm giác chính sách nghiêm ngặt.

| Action | Khi nào có ích? | Điều cần xác minh trước khi áp dụng |
|---|---|---|
| Terms and Conditions | Cần chấp thuận điều khoản của dịch vụ | Nội dung nào, phiên bản nào và áp dụng cho ai |
| Verify Email | Hộp thư là kênh liên hệ hoặc khôi phục | Khả năng gửi thư và độ tin cậy của nguồn email |
| Update Password | Mật khẩu tạm thời hoặc có lý do phải thay | Mật khẩu thuộc Keycloak hay do IdP khác quản lý |
| Configure OTP | Cần đăng ký OTP làm yếu tố bổ sung | Thiết bị hỗ trợ, hỗ trợ người dùng và đường khôi phục |
| Update Profile / Verify Profile | Hồ sơ thiếu hoặc chưa đáp ứng yêu cầu | Chỉ yêu cầu dữ liệu cần thiết, kiểm tra cấu hình profile |

Bảng là gợi ý thiết kế, không phải một bộ mặc định dùng cho mọi realm. Ví dụ:

- Người học đăng nhập bằng IdP của doanh nghiệp có thể cần chấp thuận điều khoản của nền tảng học tập, dù không cần tạo thêm mật khẩu cục bộ.
- Một quản trị viên cần phương thức xác thực mạnh và quy trình khôi phục tương xứng; chỉ yêu cầu xác minh email chưa giải quyết rủi ro chiếm đoạt tài khoản quản trị.
- Tài khoản dùng passkey không nên bị buộc tạo mật khẩu cục bộ chỉ vì một cấu hình onboarding dùng chung giả định mọi người đều có mật khẩu.
- Người dùng có hồ sơ đầy đủ không nên điền lại toàn bộ biểu mẫu ở mỗi lần đăng nhập.

**Đăng ký phương thức MFA và thực thi MFA là hai việc khác nhau.** Action đăng ký OTP giúp tạo credential. Authentication flow quyết định khi nào credential đó phải được sử dụng. Cần kiểm tra cả hai phía; hoàn tất màn hình đăng ký OTP không tự chứng minh rằng lần đăng nhập sau luôn yêu cầu yếu tố thứ hai.

## 4. Đặt bước chấp thuận ở đăng ký hay đăng nhập

### 4.1. Chấp thuận ngay tại đăng ký

Cách này thích hợp khi người dùng tự tạo tài khoản và điều khoản cần được trình bày trước khi hoàn tất biểu mẫu. Người dùng phải nhận ra rõ hành vi đang thực hiện: tạo tài khoản, chấp thuận điều khoản và tiếp tục.

Đối với cấu hình có execution **Terms and Conditions** trong registration flow, action tương ứng phải được bật, sau đó execution được đặt thành bắt buộc trong flow đăng ký áp dụng cho realm. Nếu cần tùy chỉnh flow, hãy dùng bản sao phù hợp và kiểm tra binding đang có hiệu lực. [Hướng dẫn đăng ký của Keycloak](https://www.keycloak.org/docs/26.8.0/server_admin/).

Một thiết kế biểu mẫu tốt cần:

- Có liên kết đến đúng nội dung đang được yêu cầu chấp thuận.
- Hiển thị phiên bản hoặc ngày hiệu lực theo cách người dùng hiểu được.
- Không đánh dấu chấp thuận sẵn.
- Giữ các lựa chọn tùy ý tách khỏi chấp thuận bắt buộc.
- Cho phép đọc nội dung trên màn hình nhỏ và bằng bàn phím.
- Đưa ra thông báo rõ ràng khi chưa chấp thuận.

Không thu nhận cùng một sự chấp thuận hai lần liên tiếp chỉ vì vừa bật execution ở đăng ký, vừa gán action cho mọi người dùng mới. Hãy kiểm thử trạng thái sau đăng ký để biết cấu hình thực tế có tạo bước trùng không.

### 4.2. Chấp thuận trong lần đăng nhập tiếp theo

Cách này phù hợp với tài khoản được quản trị viên tạo, được nhập từ nguồn khác hoặc được cấp qua quy trình doanh nghiệp. Người dùng chưa có cơ hội tương tác lúc tài khoản được cấp nên bước chấp thuận phải diễn ra khi họ xuất hiện.

Cần kiểm tra riêng người dùng đăng nhập qua IdP bên ngoài. Việc họ đã chấp thuận điều khoản của IdP không tự thay thế điều khoản của dịch vụ hiện tại. Chính sách cần xác định điều kiện nào là của IdP và điều kiện nào thuộc realm hoặc ứng dụng đích.

### 4.3. Người dùng hiện hữu

Đối với một tập người dùng đã tồn tại, hãy triển khai theo chiến dịch có tiêu chí:

```text
đối tượng = người dùng thuộc phạm vi chính sách
còn thiếu = đối tượng chưa có chấp thuận hợp lệ cho phiên bản yêu cầu
hành động = yêu cầu chấp thuận đối với tập còn thiếu
```

Không dùng tuổi tài khoản làm bằng chứng rằng người dùng đã đồng ý. Cũng không coi thao tác quản trị thêm một action là bằng chứng chấp thuận: đó chỉ là trạng thái yêu cầu đang chờ.

## 5. Nội dung điều khoản và giao diện đáng tin cậy

Một màn hình chấp thuận chỉ có giá trị vận hành khi nội dung hiển thị nhất quán với nội dung được ghi nhận.

Với giao diện Keycloak, nên triển khai phần tùy chỉnh bằng login theme do đội vận hành quản lý. Giữ thay đổi trong artifact có phiên bản; hạn chế sao chép toàn bộ template vì việc đó làm tăng phần cần đối chiếu khi nâng cấp. Các template, thông điệp dịch và liên kết phải được kiểm thử cùng phiên bản Keycloak dùng thực tế. [Hướng dẫn theme của Keycloak](https://www.keycloak.org/ui-customization/themes).

Một gói nội dung điều khoản nên có:

| Thuộc tính | Mục đích |
|---|---|
| Mã tài liệu và phiên bản | Xác định chính xác bản đang áp dụng |
| Ngày hiệu lực | Cho biết thời điểm chính sách bắt đầu có tác dụng |
| Nội dung đã lưu | Có thể truy xuất lại bản cũ |
| Các bản dịch được duyệt | Tránh dịch tự động làm đổi nghĩa tại thời điểm đăng nhập |
| Phạm vi áp dụng | Realm, tenant, dịch vụ hoặc nhóm đối tượng |
| Chủ sở hữu nội dung | Có đầu mối quyết định thay đổi và xử lý tranh chấp |

Nếu liên kết `/terms/current` luôn trỏ đến tài liệu mới nhất thì riêng liên kết đó không đủ để chứng minh người dùng trước đây đã nhìn thấy nội dung nào. Có thể cung cấp liên kết ổn định như `/terms/2026-11/vi`, đồng thời giữ bản nội dung tương ứng.

Trong cụm Keycloak nhiều node, cần bảo đảm mọi node hiển thị cùng phiên bản theme và điều khoản. Nếu một node hiển thị bản A nhưng hệ thống ghi nhận bản B, số lượng sự kiện thành công cao vẫn không chứng minh luồng chấp thuận đúng.

Không đưa nội dung do người dùng tự nhập vào HTML điều khoản một cách thiếu kiểm soát. Màn hình trên miền danh tính được người dùng tin cậy; nội dung hoặc liên kết sai có thể biến chính bước bảo vệ thành điểm lừa đảo.

## 6. Chấp thuận một lần và chấp thuận theo phiên bản

Một action đã hoàn thành thường không được hiểu là phải lặp lại ở mọi lần đăng nhập. Tuy nhiên, chính sách có thể yêu cầu action trở lại khi xuất hiện điều kiện mới. Với điều khoản, điều kiện thường là **phiên bản được yêu cầu đã thay đổi**.

Đổi văn bản trên giao diện và triển khai yêu cầu chấp thuận lại là hai công việc khác nhau. Không nên mặc định action tích hợp sẵn cung cấp trọn vẹn sổ lịch sử nhiều phiên bản, nhiều tenant và nhiều loại đồng ý. Hãy xác minh khả năng của phiên bản đang sử dụng và thiết kế bổ sung nếu yêu cầu vượt quá đó.

Một mô hình quyết định có thể là:

```text
required_version = chính sách được công bố cho phạm vi truy cập
acceptance = bằng chứng mới nhất của người dùng trong cùng phạm vi

nếu acceptance không tồn tại
  hoặc acceptance.version khác required_version
  hoặc acceptance không còn hợp lệ theo chính sách:
    yêu cầu chấp thuận
ngược lại:
    không hỏi lại
```

Đây là thuật toán thiết kế, không phải tính năng tự động của một field dựng sẵn trong Keycloak.

### 6.1. Bằng chứng cần ghi nhận

Ví dụ dưới đây mô tả **schema do hệ thống thiết kế thêm**, không phải JSON mặc định của Admin REST API:

```json
{
  "subject": "keycloak-user-id",
  "realm": "learning",
  "tenant": "training-company-a",
  "document": "platform-terms",
  "version": "2026-11",
  "locale": "vi",
  "acceptedAt": "2026-11-30T08:15:00Z",
  "documentDigest": "sha256:<digest-cua-noi-dung-da-duyet>",
  "evidenceId": "acceptance-opaque-id"
}
```

Mã người dùng ổn định phù hợp hơn email làm khóa tham chiếu vì email có thể thay đổi. `documentDigest` giúp đối chiếu nội dung, nhưng hash tự nó không chứng minh danh tính người chấp thuận hoặc thời điểm thao tác. Dấu thời gian nên do máy chủ ghi nhận.

Cần xác định rõ hệ thống nào là nguồn dữ liệu chính: một kho bằng chứng chuyên dụng, dịch vụ chính sách hay giải pháp mở rộng đã được phê duyệt. Một thuộc tính hồ sơ có thể hữu ích để tra cứu nhanh, nhưng nếu người dùng tự sửa được thuộc tính đó thì nó không thể là bằng chứng đáng tin cậy.

Quyền ghi, quyền đọc, thời hạn lưu và cách xử lý yêu cầu xóa dữ liệu phải được thiết kế cùng mô hình bằng chứng. Không thu thập thêm IP, thông tin thiết bị hoặc toàn bộ dữ liệu phiên nếu không có mục đích cụ thể.

### 6.2. Ghi nhận và hoàn tất phải thống nhất

Tình huống nguy hiểm là người dùng bấm đồng ý, action được đánh dấu hoàn tất nhưng kho bằng chứng không ghi được dữ liệu. Lần truy cập sau hệ thống có thể vừa cho qua, vừa không giải thích được vì sao.

Thiết kế cần quy định một trong các cơ chế nhất quán phù hợp, chẳng hạn giao dịch chung nếu khả thi, hoặc cơ chế ghi bền vững và xử lý lặp có kiểm soát. Yêu cầu lặp do người dùng tải lại trang không nên tạo nhiều bản ghi mâu thuẫn. Dùng khóa bao gồm người dùng, phạm vi, tài liệu và phiên bản để nhận diện cùng một quyết định.

Không chuyển trạng thái thành “đã chấp thuận” chỉ vì trang đã được hiển thị, thư đã được gửi hoặc quản trị viên đã gán action.

## 7. Phiên đang tồn tại và ứng dụng không có trình duyệt

Thêm action cho người dùng không nên được coi là đã lập tức chặn mọi truy cập đang hoạt động. Tài khoản có thể có:

- Phiên SSO đã đăng nhập.
- Phiên riêng tại ứng dụng.
- Access token đã phát hành.
- Khả năng lấy token mới theo cấu hình phiên và client.
- Một đường đăng nhập khác chưa được kiểm tra.

Khi phát hành điều khoản mới, chính sách cần nêu rõ thời điểm bắt buộc: lần đăng nhập tương tác tiếp theo, sau thời gian ân hạn hay trước một thao tác cụ thể. Nếu yêu cầu phải có hiệu lực ngay trên API, cần có điểm thực thi kiểm tra phù hợp, phối hợp với quản trị phiên và vòng đời token. Không suy ra rằng token đã phát hành sẽ tự thay đổi vì người dùng có thêm required action.

Ví dụ, dịch vụ học tập có thể cho đọc khóa học trong thời gian ân hạn nhưng yêu cầu chấp thuận trước khi mua khóa mới. Một dịch vụ khác có thể cần dừng truy cập sau hạn cuối. Đây là quyết định chính sách cần được thực thi nhất quán ở ứng dụng và IAM.

Tài khoản máy dùng service account không có con người để đọc màn hình chấp thuận. Thỏa thuận giữa các tổ chức cần nằm trong quy trình quản trị tương ứng. Gán một action tương tác cho tài khoản máy có thể làm hỏng tích hợp mà vẫn không tạo ra sự chấp thuận có ý nghĩa.

## 8. Required actions trong khôi phục tài khoản

Khôi phục nhằm giúp đúng người lấy lại khả năng truy cập. Mỗi bước bổ sung phải có lý do, vì người dùng có thể đang mất điện thoại, không vào được hộp thư hoặc bị lộ mật khẩu.

Một số quyết định điển hình:

| Tình huống | Hướng xử lý cần xem xét |
|---|---|
| Mật khẩu tạm thời do quản trị viên cấp | Yêu cầu đặt mật khẩu riêng trước khi tiếp tục |
| Quên mật khẩu cục bộ | Đi qua quy trình khôi phục đã cấu hình; không gửi mật khẩu mới dưới dạng rõ |
| Mất thiết bị OTP | Kiểm tra bằng chứng khôi phục và quyền hỗ trợ trước khi đăng ký lại yếu tố |
| Tài khoản dùng IdP doanh nghiệp | Khôi phục credential ở nơi quản lý credential đó |
| Điều khoản mới xuất hiện trong lúc khôi phục | Tránh để bước chấp thuận phá vỡ khả năng lấy lại quyền kiểm soát danh tính; xác định đúng điểm chặn vào dịch vụ |

Không làm vòng lặp “muốn khôi phục OTP phải đăng nhập bằng OTP đang mất”. Cũng không giải quyết bằng cách bỏ MFA vô thời hạn. Sau khi xác minh theo chính sách khôi phục, cần có đường đăng ký lại yếu tố và kiểm tra việc thu hồi credential cũ khi phù hợp.

### 8.1. Thư thực hiện action

Admin REST API có endpoint gửi thư chứa liên kết thực hiện một tập action. Ví dụ giao thức sau chỉ minh họa yêu cầu đặt lại mật khẩu cho một người dùng; không phải lệnh đã chạy:

```http
PUT /admin/realms/learning/users/{user-id}/execute-actions-email?client_id=learning-web&lifespan=900&redirect_uri=https%3A%2F%2Flearn.example.com%2Faccount
Authorization: Bearer <admin-token-co-quyen-phu-hop>
Content-Type: application/json

["UPDATE_PASSWORD"]
```

`redirect_uri` phải hợp lệ đối với client đã chỉ định. Tham số thời hạn cần được chọn theo rủi ro và khả năng chuyển phát thư. Phản hồi gửi thư thành công không có nghĩa người dùng đã hoàn thành action. [Tài liệu Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/).

Liên kết action mang khả năng thực hiện thao tác nhạy cảm. Không đưa nó vào log thông thường, hệ thống phân tích lượt truy cập hoặc phiếu hỗ trợ công khai. Kiểm thử liên kết hết hạn, liên kết được mở lại và đường quay về ứng dụng. Đặc tính dùng lại action token có thể thay đổi giữa phiên bản; phải đọc hướng dẫn nâng cấp của bản đích. [Hướng dẫn nâng cấp Keycloak](https://www.keycloak.org/docs/latest/upgrading/index.html).

## 9. Ví dụ: nền tảng học tập có hai tenant

Giả sử realm `learning` phục vụ tenant A và B. Mỗi tenant có điều khoản riêng, trong khi ứng dụng quản trị yêu cầu mức bảo vệ cao hơn ứng dụng học tập.

Thiết kế ban đầu “Terms and Conditions làm mặc định cho mọi người” chưa trả lời được người dùng đã chấp thuận điều khoản của tenant nào. Một người thuộc cả hai tenant có thể cần hai quyết định độc lập.

Một bảng chính sách rõ hơn:

| Phạm vi | Điều kiện vào dịch vụ | Phạm vi ghi bằng chứng |
|---|---|---|
| Học tập tại A | Hồ sơ tối thiểu và điều khoản A hiện hành | Người dùng + A + tài liệu + phiên bản |
| Học tập tại B | Hồ sơ tối thiểu và điều khoản B hiện hành | Người dùng + B + tài liệu + phiên bản |
| Quản trị nền tảng | Quyền quản trị và phương thức xác thực theo chính sách | Quyền hạn, trạng thái credential và kết quả xác thực |
| Tích hợp đồng bộ dữ liệu | Client được cấp quyền theo hợp đồng tích hợp | Hồ sơ quản trị tích hợp, không phải checkbox của người dùng |

Realm là phạm vi cấu hình quan trọng; đừng giả định một default action có thể tự biểu đạt mọi ngoại lệ theo tenant. Nếu dùng chung realm, cần cơ chế đánh giá đúng ngữ cảnh tenant và kiểm soát nguồn của ngữ cảnh đó. Không tin một query parameter `tenant=A` chỉ vì trình duyệt gửi lên.

Nếu mỗi tenant dùng realm riêng, việc cô lập chính sách có thể rõ hơn nhưng số cấu hình, theme, sự kiện và chiến dịch cập nhật cũng tăng. Quyết định này thuộc thiết kế đa tenant; required action không tự quyết định mô hình tenant thay cho kiến trúc hệ thống.

## 10. Kịch bản kiểm tra trước khi triển khai

Các kiểm tra nên dựa trên hành vi cuối cùng của người dùng, không chỉ trạng thái toggle trong Admin Console.

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Người dùng mới từ chối điều khoản bắt buộc | Không hoàn tất quyền vào dịch vụ theo chính sách; có thông báo rõ |
| Người dùng chấp thuận thành công | Đúng phiên bản được ghi nhận và không hỏi lại vô lý |
| Người dùng cũ đã chấp thuận bản trước | Chính sách phiên bản mới được áp dụng đúng thời điểm |
| Người dùng được cấp sẵn hoặc nhập từ nguồn ngoài | Không bỏ sót chỉ vì không đi qua biểu mẫu đăng ký |
| Người dùng qua OIDC IdP hoặc SAML IdP | Hành trình vẫn kiểm tra điều kiện thuộc dịch vụ hiện tại |
| Người dùng mất yếu tố thứ hai | Có đường khôi phục hợp lệ, không tạo vòng lặp |
| Action đang chờ nhưng access token cũ còn hiệu lực | Hành vi API khớp với chính sách phiên và thời hạn áp dụng |
| Người dùng chuyển tenant | Điều khoản của tenant này không được dùng nhầm cho tenant khác |
| Kho bằng chứng tạm lỗi | Không báo hoàn tất khi điều kiện ghi nhận chưa bảo đảm |
| Hai node phục vụ hai lần tải trang liên tiếp | Cùng tài liệu, phiên bản và bản dịch |
| Liên kết thư hết hạn hoặc được dùng lại | Hành vi rõ ràng, không cấp quyền ngoài dự kiến |
| Client không có giao diện trình duyệt | Không bị đưa vào hành trình tương tác không thể hoàn thành |

Khi gặp lỗi, trước hết xác định điểm lỗi: action chưa khả dụng, tài khoản chưa thuộc phạm vi áp dụng, flow sai binding, điều kiện thành công chưa đạt hay ứng dụng vẫn dùng phiên cũ. Năm tình huống này có thể cùng biểu hiện là “không thấy màn hình” nhưng cần cách sửa khác nhau.

Có thể theo dõi tỷ lệ bắt đầu/hoàn tất action, thời gian hoàn thành, lỗi gửi thư và lượng yêu cầu hỗ trợ sau mỗi thay đổi. Tách chỉ số theo loại action và nhóm đối tượng để phát hiện một chính sách đang gây kẹt cho người dùng qua IdP hoặc một tenant cụ thể. Tránh ghi credential, token hoặc nội dung nhạy cảm vào dữ liệu quan sát.

## 11. Bài thực hành thiết kế

Với một realm thử nghiệm, hãy lập bảng cho ba nhóm: người học tự đăng ký, nhân viên được cấp tài khoản qua IdP và quản trị viên nền tảng. Với mỗi nhóm, xác định:

1. Điều khoản nào áp dụng và nơi lưu bản đã công bố.
2. Những action bắt buộc, điều kiện kích hoạt và người chịu trách nhiệm gỡ vướng.
3. Đường khôi phục khi người dùng mất email hoặc phương thức MFA.
4. Cách xử lý tài khoản đã tồn tại và phiên đang mở khi chính sách đổi.
5. Dữ liệu chứng minh đã hoàn thành, bao gồm giới hạn của bằng chứng đó.

Tiếp theo, mô phỏng một đợt nâng phiên bản điều khoản. Kế hoạch đạt yêu cầu khi trả lời được đồng thời: ai phải chấp thuận lại, họ thấy nội dung nào, khi nào bị chặn, bằng chứng nằm ở đâu và cách hỗ trợ khi quy trình thất bại. Một cấu hình required action chỉ nên được đưa vào vận hành sau khi các câu trả lời đó nhất quán với hành trình thực tế.