# Giảm claim được thu thập theo nguyên tắc tối thiểu

Trong OpenID Connect (OIDC), claim là một thuộc tính mô tả người dùng hoặc ngữ cảnh xác thực, chẳng hạn `sub`, `name`, `email`, `locale` hay `auth_time`. Ứng dụng thường muốn biết thêm thông tin để cá nhân hóa giao diện, liên hệ người dùng hoặc hỗ trợ nghiệp vụ. Tuy nhiên, mỗi claim được yêu cầu, nhận, lưu và chia sẻ đều làm tăng lượng dữ liệu cá nhân mà hệ thống phải bảo vệ.

Nguyên tắc tối thiểu hóa dữ liệu (data minimization) yêu cầu ứng dụng chỉ yêu cầu và xử lý những claim thật sự cần cho mục đích đã xác định. Với OAuth 2.0/OIDC, điều này có nghĩa là chọn scope phù hợp, chỉ yêu cầu các claim cần thiết, chọn đúng nơi nhận claim (ID token hoặc UserInfo), giới hạn nơi lưu trữ và thời gian lưu giữ, đồng thời tránh đưa dữ liệu hồ sơ vào log hoặc dịch vụ không cần biết.

Nguyên tắc này áp dụng cho ứng dụng web, SPA, mobile và dịch vụ. OIDC cung cấp cơ chế để yêu cầu claim, nhưng ứng dụng vẫn phải tự xác định mục đích sử dụng, đánh giá tính cần thiết và thực thi chính sách bảo vệ dữ liệu trong toàn bộ vòng đời.

## Claim là dữ liệu, không phải một danh sách cần thu thập càng đầy đủ càng tốt

Một claim là một cặp tên và giá trị trong ngữ cảnh OIDC. Ví dụ:

```json
{
  "sub": "user-4821",
  "given_name": "An",
  "email": "an@example.test",
  "email_verified": true,
  "locale": "vi-VN"
}
```

Ví dụ chỉ minh họa cấu trúc. Ứng dụng đăng nhập để tạo phiên thường chỉ cần định danh ổn định `sub` kết hợp với `iss` của OP. Nếu giao diện cần lời chào, ứng dụng có thể cần `given_name` hoặc `name`. Nếu chức năng thực sự cần gửi thông báo qua email, ứng dụng có thể cần `email` và phải hiểu ý nghĩa của `email_verified`. Các claim như ngày sinh, địa chỉ nhà, số điện thoại, giới tính hoặc ảnh đại diện không nên được yêu cầu chỉ vì OP có thể cung cấp.

Trước khi yêu cầu một claim, hãy trả lời ba câu hỏi:

1. **Mục đích cụ thể là gì?** Claim này hỗ trợ chức năng hoặc yêu cầu bảo mật nào?
2. **Có cách ít dữ liệu hơn không?** Có thể dùng định danh nội bộ, lựa chọn do người dùng tự nhập hoặc một kết quả xác nhận thay vì thu thập toàn bộ thuộc tính không?
3. **Ứng dụng cần giữ claim trong bao lâu và ai cần truy cập?** Nếu chỉ cần để hiển thị một lần, có thể xử lý tạm thời và không lưu lâu dài.

Nếu không xác định được mục đích rõ ràng hoặc chức năng vẫn hoạt động khi không có claim, hãy bỏ claim đó khỏi yêu cầu.

## Scope OIDC và lượng claim được yêu cầu

Trong OIDC, scope `openid` là bắt buộc để yêu cầu xác thực OIDC. Các scope chuẩn khác có thể yêu cầu những nhóm claim:

| Scope | Nhóm claim tiêu chuẩn thường liên quan | Cân nhắc tối thiểu hóa |
|---|---|---|
| `openid` | `sub` và kết quả xác thực OIDC | Cần cho OIDC; không tự động yêu cầu thêm hồ sơ cá nhân |
| `profile` | `name`, `given_name`, `family_name`, `middle_name`, `nickname`, `preferred_username`, `profile`, `picture`, `website`, `gender`, `birthdate`, `zoneinfo`, `locale`, `updated_at` | Là nhóm khá rộng; chỉ yêu cầu khi chức năng cần một hoặc nhiều thuộc tính trong nhóm này |
| `email` | `email`, `email_verified` | Chỉ yêu cầu khi email thực sự cần cho liên hệ, hiển thị hoặc quy trình nghiệp vụ |
| `address` | `address` | Chỉ yêu cầu nếu cần địa chỉ bưu chính hoặc chức năng liên quan |
| `phone` | `phone_number`, `phone_number_verified` | Chỉ yêu cầu nếu cần liên hệ hoặc xác minh qua số điện thoại |

Scope thường là cách yêu cầu nhóm claim ở mức khái quát. Scope rộng như `profile` có thể làm người dùng chia sẻ nhiều thuộc tính hơn nhu cầu của một tính năng đơn lẻ. Nếu chỉ cần tên gọi, hãy xem OP có hỗ trợ yêu cầu claim cụ thể qua tham số `claims` hay không, thay vì mặc định xin cả nhóm `profile`.

Scope là yêu cầu cấp quyền, không phải cam kết rằng mọi claim trong nhóm sẽ luôn được trả về. OP có thể không có một thuộc tính, không hỗ trợ claim đó, không cho phép client nhận nó hoặc áp dụng chính sách consent riêng. Ứng dụng phải xử lý trường hợp claim vắng mặt mà không giả định người dùng đã cung cấp dữ liệu.

## Yêu cầu claim cụ thể bằng tham số claims

OIDC định nghĩa tham số `claims` để client nêu rõ claim muốn nhận trong ID token hoặc UserInfo response. Tham số này chứa một đối tượng JSON, có thể giúp yêu cầu dữ liệu chi tiết hơn so với scope nhóm. Hỗ trợ và chính sách xử lý claim phụ thuộc OP; client nên kiểm tra metadata và tài liệu của nhà cung cấp.

Ví dụ, ứng dụng chỉ cần tên gọi để hiển thị và email để gửi thông báo sau khi người dùng đồng ý:

```json
{
  "id_token": {
    "auth_time": {
      "essential": true
    }
  },
  "userinfo": {
    "given_name": null,
    "email": {
      "essential": false
    }
  }
}
```

Trong ví dụ:

- `auth_time` được yêu cầu trong ID token như một claim thiết yếu vì ứng dụng cần kiểm tra độ mới của lần xác thực trong ngữ cảnh đã xác định.
- `given_name` được yêu cầu từ UserInfo để hiển thị tên gọi.
- `email` được yêu cầu tùy chọn; ứng dụng phải hoạt động được nếu OP hoặc người dùng không cung cấp claim này.

Đối tượng `claims` thường được mã hóa khi đưa vào authorization request. Phần JSON trên chỉ là nội dung trước khi mã hóa, không phải URL hoàn chỉnh. Client không nên ghi nguyên request chứa thông tin cá nhân hoặc giá trị nhạy cảm vào log.

Thuộc tính `essential` cho biết claim có ý nghĩa thiết yếu đối với client trong yêu cầu đó. Nó không cho phép client ép OP vượt qua chính sách, không bảo đảm claim luôn có sẵn và không thay thế consent. Nếu claim thiết yếu không được cung cấp, client phải xử lý theo yêu cầu chức năng và chính sách; với thao tác nhạy cảm, có thể cần dừng thao tác hoặc yêu cầu người dùng thực hiện bước khác.

Chỉ đánh dấu `essential: true` khi thật sự cần thiết. Đánh dấu mọi claim là thiết yếu làm mất ý nghĩa của lựa chọn này và có thể gây yêu cầu dữ liệu quá mức.

## Chọn đúng nơi nhận claim: ID token hay UserInfo

OIDC cung cấp hai vị trí thường gặp để nhận claim:

| Nơi nhận | Mục đích phù hợp | Nguyên tắc tối thiểu |
|---|---|---|
| ID token | Claim cần cho client xác minh kết quả xác thực và thiết lập ngữ cảnh đăng nhập | Giữ ID token gọn; chỉ yêu cầu claim thực sự cần trong bước đăng nhập hoặc kiểm soát xác thực |
| UserInfo endpoint | Claim hồ sơ cần lấy riêng sau khi client có access token phù hợp | Chỉ gọi khi có chức năng cần dữ liệu; yêu cầu scope/claim tối thiểu và không tải toàn bộ hồ sơ theo thói quen |

ID token là bằng chứng xác thực dành cho OIDC client, không phải hồ sơ người dùng tổng hợp. Những claim cốt lõi như `iss`, `sub`, `aud`, `exp` và `iat` có vai trò trong xác minh token. Không nên thêm email, địa chỉ, số điện thoại hoặc dữ liệu hồ sơ vào ID token nếu client không cần chúng để thực hiện chức năng xác thực.

UserInfo endpoint được gọi bằng access token dành cho OP/resource tương ứng. Client nên lấy claim từ UserInfo khi có nhu cầu cụ thể, thay vì yêu cầu mọi thuộc tính trong ID token ngay từ đầu. Theo OIDC, client phải kiểm tra claim `sub` trong UserInfo response khớp chính xác với `sub` trong ID token đã xác minh. Nếu không khớp, client không được gộp dữ liệu UserInfo vào danh tính đã xác thực.

Không nên dùng access token để đọc claim bằng cách tự giải mã. Access token dành cho resource server; nếu cần dữ liệu hồ sơ, hãy dùng UserInfo endpoint hoặc API được tài liệu hóa. Cũng không được coi claim trong ID token hoặc UserInfo là bằng chứng về quyền truy cập API; phân quyền vẫn phải dựa trên access token, scope và chính sách resource server.

## Ví dụ authorization request tối thiểu

Giả sử một ứng dụng ghi chú chỉ cần xác thực người dùng và hiển thị tên gọi. Nếu OP hỗ trợ tham số `claims`, client có thể yêu cầu scope OIDC và claim cụ thể:

```text
GET /authorize?
    response_type=code&
    client_id=notes-web&
    redirect_uri=https%3A%2F%2Fnotes.example.test%2Fcallback&
    scope=openid&
    claims=<url-encoded-claims-json>&
    state=<random-state>&
    nonce=<random-nonce>&
    code_challenge=<pkce-challenge>&
    code_challenge_method=S256
```

Đối tượng `claims` được mã hóa URL sẽ yêu cầu `given_name` trong UserInfo, nếu OP hỗ trợ và cho phép. Ứng dụng không yêu cầu `email`, `address`, `phone` hoặc toàn bộ `profile` vì tính năng ghi chú không cần các thuộc tính đó. Nếu OP không hỗ trợ yêu cầu claim cụ thể, client có thể phải dùng scope được tài liệu hóa hoặc bỏ tính năng cá nhân hóa; không nên tự mở rộng scope mà không đánh giá lại mục đích.

Ví dụ khác: một ứng dụng thanh toán cần xác thực gần đây trước khi xác nhận thay đổi phương thức thanh toán. Ứng dụng có thể yêu cầu `max_age` và `auth_time` vì đây là thông tin phục vụ kiểm soát xác thực. Ứng dụng không cần yêu cầu ngày sinh, địa chỉ hoặc ảnh đại diện để thực hiện kiểm soát này.

## Consent phải gắn với mục đích rõ ràng

Consent là quyết định cho phép client nhận hoặc sử dụng một nhóm dữ liệu/quyền theo chính sách của OP. Giao diện consent nên giúp người dùng hiểu ứng dụng yêu cầu dữ liệu nào và vì sao. Yêu cầu càng rộng thì người dùng càng khó đánh giá lợi ích và rủi ro.

Thiết kế yêu cầu và consent nên tuân theo các nguyên tắc:

- Chỉ xin scope và claim phục vụ chức năng đang thực hiện.
- Giải thích mục đích bằng ngôn ngữ dễ hiểu, không chỉ liệt kê tên kỹ thuật như `profile` hoặc `phone`.
- Tách yêu cầu tùy chọn khỏi yêu cầu bắt buộc; không chặn toàn bộ ứng dụng nếu một tính năng phụ không có claim không thiết yếu.
- Xin thêm dữ liệu vào đúng thời điểm tính năng cần, thay vì yêu cầu toàn bộ dữ liệu ngay lần đăng nhập đầu tiên.
- Tôn trọng việc người dùng từ chối hoặc thu hồi consent; không lặp lại yêu cầu theo cách gây áp lực.
- Không coi consent là lý do để thu thập vô hạn hoặc giữ dữ liệu mãi mãi. Ứng dụng vẫn phải tuân thủ chính sách quyền riêng tư, mục đích xử lý và yêu cầu pháp lý áp dụng.

Consent không nhất thiết xuất hiện ở mọi lần đăng nhập. OP có thể ghi nhớ consent trước đó, áp dụng chính sách tổ chức hoặc không cần màn hình tương tác trong một số luồng. Client phải xử lý cả trường hợp được cấp một phần quyền, không được cấp claim tùy chọn hoặc bị từ chối.

## Dùng subject ổn định mà không thu thập thêm định danh

Trong OIDC, `sub` là định danh subject do issuer cấp. Khi liên kết tài khoản, ứng dụng nên dùng cặp `iss` và `sub` làm định danh theo ngữ cảnh issuer, thay vì dựa vào email hoặc tên hiển thị. Email có thể thay đổi, được tái sử dụng hoặc chưa được xác minh; tên hiển thị không phải định danh duy nhất.

Nếu OP hỗ trợ pairwise subject identifier, mỗi client hoặc nhóm client trong cùng sector có thể nhận subject khác nhau cho cùng một người dùng. Điều này hạn chế việc các ứng dụng độc lập dùng cùng một định danh để liên kết hoạt động của người dùng. Pairwise subject cần được cấu hình đúng theo sector identifier và cách client đăng ký; client không tự chuyển đổi hoặc suy ra subject giữa các issuer.

Không nên yêu cầu ngày sinh, số giấy tờ, số điện thoại hoặc địa chỉ chỉ để tạo khóa tài khoản nếu `iss` và `sub` đã đáp ứng nhu cầu liên kết. Nếu nghiệp vụ cần xác minh thêm thuộc tính, hãy xác định rõ mục đích, mức đảm bảo, nguồn xác minh và thời gian lưu giữ.

## Giảm dữ liệu trong lưu trữ, log và dịch vụ phụ trợ

Tối thiểu hóa dữ liệu không kết thúc khi OP trả claim. Ứng dụng cần xem xét các bản sao có thể được tạo ra trong suốt vòng đời:

| Vị trí | Cách giảm dữ liệu |
|---|---|
| Phiên đăng nhập | Chỉ giữ `iss`, `sub` và các trạng thái cần thiết; tránh sao chép toàn bộ ID token hoặc UserInfo vào session |
| Cơ sở dữ liệu hồ sơ | Lưu thuộc tính thực sự cần cho chức năng; xác định chủ sở hữu, mục đích và thời hạn lưu |
| Log và audit | Không log token, toàn bộ claim set, email hoặc số điện thoại; chỉ ghi mã sự kiện và định danh nội bộ phù hợp |
| Analytics và telemetry | Không gửi claim cá nhân đến công cụ phân tích nếu không có nhu cầu và kiểm soát rõ ràng |
| Cache | Đặt thời hạn ngắn, giới hạn người có thể truy cập và xóa khi dữ liệu không còn cần |
| Dịch vụ downstream | Chỉ truyền trường cần thiết cho thao tác; không gửi toàn bộ UserInfo đến mọi dịch vụ |
| Backup và môi trường test | Giới hạn dữ liệu cá nhân trong bản sao; tránh sao chép hồ sơ production vào dev/test |

Nếu ứng dụng chỉ cần biết người dùng đã xác thực, hãy lưu một tham chiếu subject thay vì lưu toàn bộ claim. Nếu chỉ cần kiểm tra email đã xác minh, có thể lưu kết quả và thời điểm kiểm tra theo nhu cầu thay vì giữ mọi thuộc tính hồ sơ. Không lưu token lâu dài chỉ để có thể đọc lại claim về sau.

Xác định thời hạn lưu theo mục đích và chính sách áp dụng. Khi người dùng thu hồi quyền hoặc tài khoản bị đóng, cần xem xét xóa hoặc hạn chế dữ liệu hồ sơ đã thu thập theo quy trình của hệ thống. Việc thu hồi consent ở OP không tự động xóa mọi bản sao dữ liệu mà client đã lưu; client phải có quy trình xử lý dữ liệu riêng.

## Khác biệt theo loại ứng dụng

| Loại ứng dụng | Cách áp dụng tối thiểu hóa claim |
|---|---|
| Web có backend | Backend giữ session reference và chỉ lưu thuộc tính hồ sơ cần cho chức năng; không lưu toàn bộ UserInfo vào cookie hoặc log |
| SPA | Yêu cầu scope tối thiểu; tránh để nhiều claim cá nhân tồn tại lâu trong bộ nhớ trình duyệt, local storage hoặc công cụ phân tích |
| Mobile | Chỉ tải claim khi màn hình/chức năng cần; hạn chế lưu hồ sơ lâu dài trên thiết bị và xóa cache khi đăng xuất hoặc hết nhu cầu |
| Service-to-service | Không chuyển tiếp toàn bộ claim người dùng nếu downstream chỉ cần subject hoặc một quyền; dùng token và context phù hợp với audience, scope và delegation |

Một dịch vụ xử lý hóa đơn có thể chỉ cần subject, mã khách hàng nội bộ và quyền xem hóa đơn. Nó không cần biết ảnh đại diện, ngày sinh hoặc ngôn ngữ giao diện của người dùng. Dịch vụ thông báo có thể cần email đã xác minh nhưng không cần địa chỉ nhà. Phân chia trách nhiệm theo dịch vụ giúp giảm số nơi tiếp cận dữ liệu cá nhân.

## Quy trình rà soát claim trước khi phát hành tính năng

1. Mô tả chức năng và mục đích xử lý dữ liệu.
2. Liệt kê từng claim dự kiến yêu cầu; ghi rõ thành phần nào dùng và ở bước nào.
3. Loại bỏ claim không cần thiết hoặc có thể thay bằng định danh/kết quả ít dữ liệu hơn.
4. Chọn scope hẹp nhất và dùng `claims` để yêu cầu thuộc tính cụ thể nếu OP hỗ trợ.
5. Quyết định claim nào cần trong ID token và claim nào chỉ cần lấy từ UserInfo.
6. Xác định cách xử lý khi claim vắng mặt, người dùng từ chối hoặc OP không hỗ trợ.
7. Xác định nơi lưu, người được truy cập, thời hạn lưu và cách xóa.
8. Rà soát log, analytics, cache, backup và dịch vụ downstream để loại bỏ bản sao không cần.
9. Kiểm tra lại khi thêm chức năng hoặc thay đổi mục đích; quyền đã cấp trước đó không tự động biện minh cho việc thu thập mới.

## Ví dụ tổng hợp: ứng dụng đặt lịch hẹn

Một ứng dụng đặt lịch hẹn cần đăng nhập, hiển thị tên gọi và gửi xác nhận qua email. Ứng dụng không cần ngày sinh, giới tính, địa chỉ nhà hoặc ảnh đại diện.

1. Ứng dụng yêu cầu `openid` để xác thực và yêu cầu `given_name` cùng `email` nếu OP hỗ trợ claim request cụ thể.
2. OP hiển thị yêu cầu dữ liệu theo chính sách consent. Người dùng có thể từ chối email nếu email là tùy chọn; ứng dụng vẫn cho phép xem lịch hẹn và yêu cầu người dùng nhập địa chỉ email trong ứng dụng khi cần gửi xác nhận.
3. Client xác minh ID token, dùng `iss` và `sub` để liên kết tài khoản, rồi lấy UserInfo chỉ khi cần claim hồ sơ.
4. Client xác nhận `sub` trong UserInfo khớp với subject của ID token. Ứng dụng chỉ lưu tên gọi và email đã được xác minh nếu quy trình thông báo cần.
5. Khi gọi dịch vụ lịch hẹn, ứng dụng chỉ truyền mã người dùng nội bộ và dữ liệu lịch cần thiết; không chuyển toàn bộ claim set.
6. Log chỉ ghi mã giao dịch và kết quả xử lý, không ghi email, token hoặc toàn bộ UserInfo. Dữ liệu được giữ theo thời hạn đã xác định và xóa khi không còn mục đích.

Nếu ứng dụng yêu cầu toàn bộ `profile`, `email`, `address` và `phone` ngay khi đăng nhập dù không dùng đến, lượng dữ liệu được thu thập sẽ vượt quá nhu cầu của tính năng. Thiết kế tối thiểu giúp giảm rủi ro khi tài khoản, thiết bị, log hoặc một dịch vụ phụ trợ bị xâm phạm.

## Những lỗi cần tránh

- Yêu cầu `profile`, `email`, `address` và `phone` theo mẫu mặc định mà không xác định chức năng cần từng nhóm claim.
- Đưa nhiều thuộc tính cá nhân vào ID token dù client chỉ cần xác minh danh tính.
- Gọi UserInfo và lưu toàn bộ response dù chỉ dùng một hoặc hai trường.
- Dùng email hoặc tên hiển thị làm khóa định danh chính thay cho `iss` và `sub`.
- Coi `essential: true` là quyền ép OP cung cấp claim hoặc bỏ qua consent.
- Giả định mọi claim được yêu cầu đều sẽ có mặt; không xử lý trường hợp thiếu claim.
- Chuyển toàn bộ UserInfo đến log, analytics hoặc mọi dịch vụ downstream.
- Cho rằng thu hồi consent tại OP tự xóa dữ liệu mà ứng dụng đã lưu.
- Giữ claim vô thời hạn hoặc sao chép dữ liệu production sang môi trường thử nghiệm mà không có kiểm soát.

## Tự kiểm tra

1. Vì sao scope `profile` có thể rộng hơn nhu cầu của một ứng dụng chỉ cần `given_name`?
2. Tham số OIDC `claims` giúp yêu cầu dữ liệu cụ thể như thế nào? `essential: true` có buộc OP phải trả claim không?
3. Khi nào nên đặt claim trong ID token và khi nào nên lấy từ UserInfo?
4. Vì sao ứng dụng nên dùng cặp `iss` và `sub` thay vì email làm định danh liên kết tài khoản?
5. Vì sao thu hồi consent không tự động xóa dữ liệu đã được client lưu trước đó?
6. Hãy nêu ba vị trí ngoài ID token/UserInfo response mà claim cá nhân có thể bị sao chép và cách giảm dữ liệu ở từng vị trí.

Người học nắm vững bài này khi có thể giải thích mục đích của từng claim được yêu cầu, chọn scope và vị trí nhận claim phù hợp, xử lý consent và claim vắng mặt, đồng thời giảm dữ liệu được lưu hoặc chia sẻ trong toàn bộ vòng đời ứng dụng.
