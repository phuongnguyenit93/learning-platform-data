# Offline access, offline token và trách nhiệm bảo vệ

Offline access cho phép một client tiếp tục xin token theo chính sách ngoại tuyến sau khi phiên tương tác trực tuyến của người dùng không còn được sử dụng. Khả năng này hữu ích cho đồng bộ, xử lý công việc đã được ủy quyền và những tác vụ cần tiếp tục khi người dùng không mở ứng dụng.

Trong Keycloak, offline token là một loại refresh credential gắn với phiên ngoại tuyến. Nó không phải access token có thể dùng mãi, không đồng nghĩa ứng dụng hoạt động không cần mạng và không nên được lưu như một tùy chọn giao diện thông thường.

Bài học thuộc chương **Token và phiên**, tập trung vào cấp, sử dụng, bảo vệ và thu hồi offline access trong nền tảng danh tính tập trung. Nội dung áp dụng cho nhiều loại ứng dụng và dịch vụ, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Offline có nghĩa gì trong ngữ cảnh này?

Từ `offline` nói rằng client có thể tiếp tục hoạt động theo một sự cấp phép không phụ thuộc hoàn toàn vào phiên tương tác trực tuyến thông thường của người dùng.

Nó không có nghĩa:

- Không cần kết nối tới Keycloak để xin access token mới.
- Có thể bỏ kiểm tra chữ ký/audience tại API.
- Người dùng đã cấp mọi quyền cho client.
- Token không bao giờ hết hạn hoặc không thể thu hồi.
- Ứng dụng được đọc mọi dữ liệu đã lưu trên thiết bị khi không có mạng.

Ví dụ: một dịch vụ đã được học viên cho phép đồng bộ lịch học có thể cần xin access token vào ban đêm. Nếu dùng offline access, nó vẫn cần gọi token endpoint khi cần token mới và chỉ được làm trong quyền được cấp.

## 2. Offline token khác access token và refresh token thông thường

| Thành phần | Mục đích | Vòng đời cần xem |
|---|---|---|
| Access token | Gọi API trong phạm vi được phép | Thời hạn token, audience, quyền và cơ chế thu hồi của tài nguyên |
| Refresh token trực tuyến | Xin token mới theo phiên/luồng thông thường | SSO/client session và chính sách refresh liên quan |
| Offline token | Xin token mới theo phiên ngoại tuyến | Offline session idle/max, client, trạng thái và chính sách thu hồi |

Offline token được sử dụng với refresh grant. Trong phản hồi giao thức, nó thường nằm ở trường `refresh_token`, không phải một field bắt buộc mang tên `offline_token`.

```json
{
  "access_token": "<short-lived-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "<offline-refresh-token>",
  "scope": "openid offline_access"
}
```

Đây là hình dạng minh họa. Giá trị và field thực tế phụ thuộc luồng/cấu hình. Đừng suy ra offline token tồn tại vô hạn chỉ từ một giá trị metadata về refresh expiration; các giới hạn phiên phía máy chủ vẫn cần được kiểm tra.

## 3. Quan hệ với phiên ngoại tuyến

Keycloak quản lý trạng thái ngoại tuyến theo người dùng và client để phục vụ offline access. Cần phân biệt với SSO/client session trực tuyến:

```text
Danh tính người dùng
├── Trạng thái phiên trực tuyến
│   └── Các client đang tham gia theo ngữ cảnh SSO
└── Trạng thái ngoại tuyến được cấp
    └── Client và khả năng xin token theo chính sách offline
```

Một offline token có thể tiếp tục được dùng sau khi người dùng đăng xuất phiên trực tuyến, nếu trạng thái ngoại tuyến và các điều kiện liên quan vẫn hợp lệ. Đây là một khác biệt quan trọng, không phải một lý do để bỏ qua logout.

Chính sách SSO Idle/Max thông thường không nên được dùng để suy ra toàn bộ thời hạn offline access. Phiên ngoại tuyến có các thiết lập riêng.

### 3.1. Không phụ thuộc cookie trình duyệt như cùng một thứ

Cookie SSO giúp trình duyệt tham gia các luồng tương tác. Một backend giữ offline token có thể thực hiện refresh theo thiết kế mà không cần người dùng đang mở trình duyệt đó.

Xóa cookie hoặc đóng cửa sổ không tự thu hồi mọi offline credential đã cấp.

## 4. Khi nào nên dùng offline access?

Có thể phù hợp khi client thật sự cần tiếp tục hành động trong ngữ cảnh được người dùng cấp phép sau tương tác ban đầu, chẳng hạn:

- Đồng bộ dữ liệu theo lịch cho một người dùng.
- Hoàn tất xử lý kéo dài trong phạm vi đã được cho phép.
- Tích hợp cần duy trì kết nối tài khoản và có cơ chế thu hồi rõ ràng.

Không nên yêu cầu mặc định chỉ để làm người dùng ít phải đăng nhập hơn, khi nhu cầu thực chất chỉ là một phiên tương tác thông thường.

### 4.1. Khác Remember Me

Remember Me liên quan trải nghiệm duy trì SSO qua các lần mở trình duyệt theo policy. Nó không tự cấp offline token.

Offline access liên quan một khả năng xin token theo phiên ngoại tuyến. Nó có thể tồn tại ngoài vòng đời phiên tương tác thông thường và cần trách nhiệm bảo vệ riêng.

### 4.2. Khác danh tính máy

Một tác vụ hoàn toàn thuộc hệ thống, không cần hành động theo sự cấp phép của từng người dùng, thường nên được thiết kế với danh tính máy phù hợp như client credentials.

Không xin offline token của một quản trị viên rồi dùng làm danh tính chung cho mọi worker. Cách đó gắn tác vụ máy với quyền cá nhân và làm khó thu hồi, kiểm toán.

Nếu phiên bản/kiến trúc có khả năng refresh cho service account, vẫn cần phân tích nó riêng. Không suy từ tên `offline` rằng mọi luồng đều có cùng ngữ cảnh người dùng.

## 5. Điều kiện cấp offline access trong Keycloak

Cần kiểm tra đồng thời:

1. Client và luồng có được phép yêu cầu khả năng này không?
2. Scope `offline_access` có được cấu hình và áp dụng phù hợp không?
3. Người dùng có role/điều kiện cần thiết, bao gồm role `offline_access` khi cấu hình Keycloak yêu cầu không?
4. Client scope và role scope mapping có cho phép phạm vi tương ứng không?
5. Consent và chính sách của client có được đáp ứng không?
6. Người dùng có quyền nghiệp vụ cần dùng cho tác vụ không?

Các realm có thể có mapping mặc định khác nhau. Không giả định mọi người dùng đều có sẵn điều kiện chỉ vì đã tạo tài khoản.

### 5.1. Yêu cầu trong code flow

Một authorization request có thể yêu cầu:

```text
scope=openid profile offline_access
```

Các phần còn lại của code flow, gồm PKCE, state, nonce, callback và xác thực client theo loại client, vẫn phải được thực hiện đúng.

Thêm chuỗi `offline_access` vào request không tự vượt được policy hoặc tạo quyền nghiệp vụ mà người dùng chưa có.

### 5.2. Consent phải mô tả đúng khả năng

Nếu yêu cầu tương tác chấp thuận, nên mô tả rằng ứng dụng có thể tiếp tục truy cập theo phạm vi và chính sách khi người dùng không còn tương tác thông thường.

Không dùng một nhãn quá nhẹ như `Ghi nhớ giao diện` cho một khả năng chạy tác vụ nền. Cũng không mô tả là truy cập vĩnh viễn khi hệ thống có giới hạn và thu hồi.

## 6. Dùng offline token để xin access token

Hình dạng refresh request của public client:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=learning-mobile&refresh_token=<offline-token>
```

Public client không đưa một shared secret nhúng sẵn vào ứng dụng. Nó vẫn phải bảo vệ token như credential nhạy cảm theo nền tảng.

Với confidential client dùng `client_secret_basic`:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<offline-token>
```

Dùng đúng phương thức xác thực đã cấu hình. Nếu client dùng private key hoặc phương thức khác được hỗ trợ, thực hiện theo phương thức đó.

Không gửi offline token tới API nghiệp vụ. API nhận access token mới, xác minh token và kiểm tra quyền trên tài nguyên.

## 7. Offline Session Idle và Offline Session Max

### 7.1. Offline Session Idle

Giới hạn idle yêu cầu phiên ngoại tuyến còn được sử dụng/cập nhật theo cơ chế hợp lệ trong khoảng thời gian cho phép. Không sử dụng vượt ngưỡng có thể khiến khả năng refresh không còn hợp lệ.

Ứng dụng cần hiểu lịch tác vụ và thời hạn để biết khi nào phải yêu cầu người dùng kết nối/cấp phép lại. Không thiết kế một vòng refresh chỉ để vượt qua ý nghĩa chính sách mà không còn nhu cầu sử dụng được phê duyệt.

### 7.2. Offline Session Max

Nếu giới hạn tối đa được bật và cấu hình, hoạt động đều đặn không làm phiên kéo dài vượt max. Phiên bản Keycloak có thể cung cấp lựa chọn như Offline Session Max Limited và thời hạn max tương ứng.

Nếu không đặt giới hạn max theo cơ chế được hỗ trợ, idle và những điều kiện thu hồi khác vẫn áp dụng. Không được diễn giải thành một token không bao giờ có thể hết hiệu lực.

### 7.3. Giới hạn cấp client

Một số cấu hình cho phép đặt các giá trị offline idle/max liên quan client. Cần kiểm tra cách kế thừa, ghi đè và giới hạn bởi policy realm trên phiên bản đang chạy.

Không chỉ nhìn một con số của client rồi bỏ qua realm hoặc ngược lại.

### 7.4. Ví dụ khái niệm

Giả sử tổ chức chọn idle là một khoảng nhất định và max ngắn hơn vòng đời tích hợp mong muốn. Ứng dụng phải có trải nghiệm yêu cầu cấp phép lại khi đạt max, dù trước đó refresh đều đặn.

Các ngưỡng phải được lựa chọn theo mục đích, quyền và khả năng phục hồi, không sao chép mặc định mà không hiểu hệ quả.

## 8. Lưu trữ offline token như một credential dài hạn

Offline token thường có giá trị vận hành lớn vì hỗ trợ cấp access token mới trong thời gian dài hơn ngữ cảnh tương tác thông thường.

### 8.1. Backend và dịch vụ

Cần có:

- Nơi lưu trữ được bảo vệ và mã hóa theo hạ tầng phù hợp.
- Quyền đọc chỉ cho workload cần dùng.
- Quan hệ rõ giữa token, issuer, client, chủ thể và mục đích tích hợp.
- Cơ chế cập nhật token mới khi rotation xảy ra.
- Khả năng thu hồi, xóa và ghi nhận trạng thái ngắt kết nối.
- Kiểm soát log, backup và công cụ hỗ trợ.

Không đưa token vào repository, file cấu hình công khai hoặc đường dẫn URL. Một secret manager tốt không có tác dụng nếu ứng dụng vẫn in token ra log khi gặp lỗi.

### 8.2. Ứng dụng native

Dùng khả năng lưu trữ bảo mật của nền tảng theo thiết kế. Không coi việc token nằm trong ứng dụng thay vì trình duyệt là tự đủ an toàn.

Cần xử lý mất thiết bị, logout, hủy kết nối tài khoản và xóa dữ liệu cục bộ. Credential đã lộ có thể cần được thu hồi phía máy chủ, không chỉ xóa bản sao trên một thiết bị.

### 8.3. Public không có nghĩa token không cần bảo vệ

Public client không giữ được shared secret dùng chung như bằng chứng bí mật của client. Điều đó không làm refresh/offline token ít nhạy cảm hơn.

Với confidential client, việc kẻ tấn công có cần thêm credential client phụ thuộc cấu hình và endpoint. Không vì có secret mà bỏ bảo vệ offline token, cũng không lưu cả hai ở nơi mọi thành phần đều đọc được.

## 9. Rotation, reuse và cập nhật nguyên tử

Nếu chính sách yêu cầu refresh token dùng một lần hoặc phát token thay thế, client phải lưu token mới theo đúng phản hồi. Điều này có thể áp dụng tới offline token theo cấu hình Keycloak.

```text
Token hiện tại T1
→ refresh hợp lệ
→ nhận token thay thế T2
→ lưu T2 thành phiên bản đang sử dụng
→ không tiếp tục dùng T1 ngoài điều kiện policy cho phép
```

### 9.1. Nhiều worker có thể làm hỏng chuỗi refresh

Hai worker cùng đọc T1 rồi đồng thời refresh có thể tạo lỗi reuse hoặc làm một worker ghi đè phiên bản mới bằng trạng thái cũ.

Cần cơ chế điều phối phù hợp, chẳng hạn một chủ thể refresh cho mỗi kết nối logic, khóa có thời hạn hoặc cập nhật có điều kiện trong kho trạng thái.

Không mặc định mọi phiên bản có cùng cơ chế grace/reuse. Kiểm tra policy thực tế và hành vi khi request đồng thời.

### 9.2. Timeout tạo kết quả chưa biết

Nếu Keycloak đã phát T2 nhưng phản hồi bị mất, kho ứng dụng có thể vẫn chỉ còn T1. Không retry vô hạn hoặc coi mọi `invalid_grant` là lỗi mạng.

Cần quy trình phục hồi theo thư viện/chính sách. Trong một số tình huống, ứng dụng phải yêu cầu người dùng kết nối lại thay vì có thể tự tái tạo offline token.

### 9.3. Không có giao dịch chung tự động

Token endpoint và kho bí mật/trạng thái ứng dụng là hai hệ thống. Lưu token thay thế không tự có chung giao dịch với việc Keycloak chấp nhận refresh. Thiết kế phải nhận diện được lỗi một phần và tránh làm lộ token khi điều tra.

## 10. Thu hồi offline access có chủ đích

Cần quyết định phạm vi thu hồi:

- Một kết nối người dùng–client.
- Một hay nhiều offline session liên quan.
- Mọi khả năng truy cập của tài khoản theo yêu cầu sự cố.
- Dữ liệu đã được ứng dụng nhận và cần xử lý tiếp.

Không chỉ gỡ một scope khỏi request mới hoặc bỏ một role rồi suy ra mọi offline token đã cấp đều bị thu hồi. Hành vi với credential đã phát phải được kiểm chứng và cần thao tác thu hồi phù hợp.

### 10.1. Giao diện quản trị và Account Console

Tùy phiên bản/quyền, có thể quản lý phiên ngoại tuyến hoặc khả năng truy cập ứng dụng bằng giao diện được hỗ trợ. Cần đọc rõ thao tác đang thu hồi token, session, consent hay kết hợp nhiều việc.

Không dùng một nút có nhãn chung rồi hứa nó xóa dữ liệu đã chuyển tới ứng dụng. Xử lý dữ liệu nghiệp vụ là trách nhiệm riêng.

### 10.2. Revocation endpoint

Ví dụ hình dạng yêu cầu cho confidential client dùng Basic:

```http
POST /realms/learning/protocol/openid-connect/revoke HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<offline-token>&token_type_hint=refresh_token
```

Cách xác thực và hành vi cụ thể phải khớp phiên bản, loại client và policy. Thu hồi refresh token có thể có tác động liên quan tới trạng thái/consent của client theo cơ chế triển khai; không mặc định nó chỉ xóa đúng một chuỗi không ảnh hưởng gì khác.

Một response thành công không tự chứng minh token hợp lệ trước đó hoặc mọi token liên quan đã mất hiệu lực ở mọi API. Cần kiểm tra việc refresh sau thu hồi và khả năng dùng access token cũ riêng biệt.

### 10.3. Access token đã cấp trước thu hồi

JWT cũ giữ nguyên claim và chữ ký. Nếu API chỉ xác minh tại chỗ, nó có thể tiếp tục được chấp nhận trong thời gian còn hiệu lực theo thiết kế.

Nếu yêu cầu phải chặn nhanh hơn, cần cơ chế thu hồi/trạng thái tại tài nguyên phù hợp. Offline revocation và chấm dứt mọi truy cập tức thì không được coi là một việc giống nhau.

## 11. Quan sát phiên ngoại tuyến

Ví dụ một endpoint quản trị đọc các offline session của người dùng liên quan tới client:

```http
GET /admin/realms/{realm}/users/{user-id}/offline-sessions/{client-uuid} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Mã client là mã nội bộ theo endpoint, không mặc định là chuỗi Client ID. Kiểm tra representation, phân trang và đơn vị thời gian trên phiên bản thực tế.

Danh sách online session không thay thế truy vấn ngoại tuyến. Cũng không kiểm kê được mọi bản sao token đang được ứng dụng giữ.

Quan sát nên trả lời:

```text
Ai được cấp offline access?
Client nào giữ khả năng đó?
Dùng cho mục đích gì?
Hoạt động gần nhất khi nào?
Có giới hạn idle/max nào?
Ai có thể thu hồi và ứng dụng xử lý ra sao?
```

## 12. Vận hành HA, lưu trữ và khôi phục

Phiên ngoại tuyến có cơ chế lưu trữ/cache theo phiên bản và cấu hình Keycloak. Cần kiểm thử restart, failover và hành vi trên đường truy cập qua load balancer theo mục tiêu triển khai.

Đồng thời, kho token của ứng dụng phải có tính sẵn sàng và nhất quán phù hợp. Keycloak còn offline session không giúp ứng dụng tự lấy lại token đã mất nếu ứng dụng không có quy trình khôi phục.

Backup chứa credential cũng là dữ liệu nhạy cảm. Khi restore, cần đối soát các yêu cầu thu hồi/đóng tài khoản xảy ra sau thời điểm bản sao lưu, tránh đưa một khả năng truy cập cũ trở lại ngoài ý muốn.

Không sửa trực tiếp dữ liệu phiên Keycloak để kéo dài hoặc khôi phục offline access. Dùng cơ chế được hỗ trợ và quản lý lại sự cấp phép khi cần.

## 13. Xử lý khi nghi token bị lộ

Quy trình tham khảo:

1. Xác định issuer, client, chủ thể và mục đích kết nối bị ảnh hưởng.
2. Thu hồi offline capability theo phạm vi đã xác định.
3. Nếu credential client cũng lộ, xử lý cả credential đó.
4. Đánh giá access token đã được cấp và yêu cầu chặn tại API.
5. Kiểm tra lịch sử refresh và thao tác nghiệp vụ trong phạm vi điều tra.
6. Loại bỏ nguyên nhân lộ ở log, storage hoặc đường truyền.
7. Chỉ cấp phép lại qua quy trình đúng và lưu credential mới an toàn.

Thay client secret không tự thay mọi offline token hoặc xóa những access token đã phát. Các credential khác nhau phải được xử lý đúng phạm vi.

## 14. Kiểm thử trước khi mở tính năng

| Tình huống | Điều cần xác nhận |
|---|---|
| Client yêu cầu offline_access đúng điều kiện | Nhận kết quả theo cấu hình, scope và consent |
| Người dùng/client thiếu điều kiện | Không tự được cấp chỉ vì thêm tên scope |
| Người dùng logout phiên trực tuyến | Quan sát riêng offline token theo chính sách |
| Vượt offline idle | Refresh không tiếp tục ngoài giới hạn |
| Đạt offline max khi có giới hạn | Hoạt động không kéo dài vô hạn |
| Rotation phát token thay thế | Consumer lưu và sử dụng đúng thế hệ |
| Hai worker refresh đồng thời | Không làm mất chuỗi token hoặc bỏ qua reuse policy |
| Thu hồi offline access | Token cũ không tiếp tục refresh theo tiêu chí đặt ra |
| Access token đã phát trước thu hồi | Hành vi truy cập khớp thiết kế thời hạn/thu hồi |
| Tài khoản bị đóng hoặc thay policy | Không tiếp tục truy cập ngoài quyết định đã được áp dụng |
| Restart/failover | Trạng thái IAM và kho token ứng dụng hoạt động theo mục tiêu |
| Người dùng ngắt kết nối tích hợp | Credential và tác vụ nền được dừng, dữ liệu xử lý theo trách nhiệm riêng |

Thử nghiệm nên dùng client, dữ liệu và token không thuộc production. Không ghi giá trị thật vào tài liệu kết quả.

## 15. Bài thực hành

Trong realm thử nghiệm, tạo một client có mục đích offline rõ ràng và một người dùng ít quyền:

1. Cấu hình điều kiện offline_access và consent phù hợp.
2. Đăng nhập bằng code flow với PKCE và yêu cầu phạm vi tương ứng.
3. Lưu token trong công cụ kiểm soát, không đưa lên công cụ bên ngoài.
4. Dùng refresh grant để lấy access token mới và gọi một API được phép.
5. Logout phiên trực tuyến rồi quan sát khả năng ngoại tuyến theo cấu hình.
6. Kiểm tra idle/max với thời hạn thực hành ngắn.
7. Thu hồi khả năng ngoại tuyến bằng cơ chế được hỗ trợ.
8. Thử refresh lại và kiểm tra riêng access token cũ.
9. Nếu bật rotation, mô phỏng hai consumer và cách cập nhật token an toàn.

Kết quả cần đạt là hiểu offline token như một khả năng được ủy quyền có vòng đời, không phải tiện ích giữ đăng nhập vô hạn. Đội IAM chịu trách nhiệm chính sách và thu hồi; đội ứng dụng chịu trách nhiệm bảo vệ credential, giới hạn tác vụ và xử lý kết thúc kết nối trong toàn bộ vòng đời tích hợp.