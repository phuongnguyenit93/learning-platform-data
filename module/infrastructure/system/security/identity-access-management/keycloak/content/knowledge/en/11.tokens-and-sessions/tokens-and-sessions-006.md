# Làm mới access token và điều kiện chấp nhận refresh token

Access token thường có thời hạn ngắn để giới hạn thời gian sử dụng khi bị lộ và giúp trạng thái quyền được cập nhật qua những lần phát hành tiếp theo. Refresh token cho phép client xin token mới theo một quyền đã được cấp và trạng thái phiên còn hợp lệ, thay vì yêu cầu người dùng nhập lại credential sau mỗi lần access token hết hạn.

Refresh token không phải giấy phép truy cập vô thời hạn. Keycloak còn kiểm tra client, token, phiên, trạng thái chủ thể và những chính sách liên quan trước khi chấp nhận yêu cầu làm mới.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt access token, refresh token và phiên ứng dụng.
- Mô tả yêu cầu `grant_type=refresh_token` và những điều kiện chấp nhận chính.
- Hiểu tác động của idle/max, trạng thái người dùng, client và phạm vi được cấp.
- Thiết kế lưu trữ và cập nhật token khi có luân chuyển.
- Xử lý refresh đồng thời, timeout và lỗi mà không tạo vòng lặp hoặc làm mất token mới.
- Phối hợp refresh với kiểm tra quyền, đăng nhập lại, logout và thu hồi.

Nội dung sử dụng Keycloak theo cách độc lập với ngôn ngữ và framework. Tùy chọn luân chuyển, giới hạn tái sử dụng cùng hành vi phiên cần được kiểm tra theo phiên bản và cấu hình thực tế.

## 2. Ba đối tượng có mục đích khác nhau

| Đối tượng | Mục đích | Nơi sử dụng chính |
|---|---|---|
| Access token | Truy cập API theo audience và quyền được cấp | Resource server/API |
| Refresh token | Xin token mới theo điều kiện đã được cấp | Token endpoint của authorization server |
| Phiên ứng dụng | Duy trì trạng thái sử dụng của trình duyệt hoặc thiết bị trong ứng dụng | Ứng dụng hoặc backend quản lý phiên |

Không gửi refresh token tới API nghiệp vụ thay cho access token. API không cần đọc một credential có khả năng xin thêm token chỉ để xử lý yêu cầu thông thường.

Không dùng ID token làm refresh token hoặc dùng refresh token để chứng minh người dùng vừa thực hiện MFA. Mỗi loại có một hợp đồng riêng.

### Một access token hết hạn không đồng nghĩa người dùng phải đăng nhập lại ngay

Nếu refresh token còn được chấp nhận, client có thể nhận access token mới. Ngược lại, access token còn hạn không bảo đảm refresh sẽ thành công, vì trạng thái phiên hoặc client có thể đã thay đổi.

## 3. Luồng làm mới cơ bản

```text
Client giữ refresh token R1
  -> gửi yêu cầu tới token endpoint của issuer tin cậy
  -> Keycloak kiểm tra client, R1, phiên và chính sách
  -> trả access token A2 cùng dữ liệu token theo cấu hình
  -> client cập nhật trạng thái an toàn
  -> dùng A2 gọi API phù hợp
```

Yêu cầu minh họa:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
Authorization: <co-che-xac-thuc-client-neu-duoc-yeu-cau>

grant_type=refresh_token&client_id=employee-portal&refresh_token=<gia-tri-da-ma-hoa-form>
```

Confidential client phải xác thực theo phương thức đã đăng ký. Public client không nên được bảo vệ bằng một secret dùng chung nhúng trong phần mềm phân phối tới người dùng.

PKCE bảo vệ việc trao đổi authorization code trong luồng liên quan; không nên suy rằng một yêu cầu refresh tiêu chuẩn phải gửi lại `code_verifier` như đang đổi code. Áp dụng đúng yêu cầu của giao thức và những phần mở rộng được triển khai thực sự.

### Phản hồi minh họa

```json
{
  "access_token": "<access-token-moi>",
  "expires_in": 300,
  "refresh_token": "<refresh-token-duoc-tra-ve>",
  "refresh_expires_in": 1800,
  "token_type": "Bearer",
  "scope": "openid orders-read"
}
```

Phản hồi đã rút gọn. Các giá trị thời gian chỉ minh họa; không phải mặc định bắt buộc của Keycloak. `refresh_expires_in` là thông tin thường gặp trong phản hồi Keycloak, không nên được xem như một cam kết rằng mọi lần refresh sẽ thành công đến đúng giây đó bất kể trạng thái thay đổi.

## 4. Những điều kiện chấp nhận quan trọng

Một mô hình kiểm tra khái niệm:

```text
Client được nhận diện và xác thực đúng khi cần
AND refresh token hợp lệ, đúng mục đích và gắn với client
AND token chưa mất điều kiện về thời gian hoặc sử dụng
AND phiên liên quan còn hợp lệ theo chế độ áp dụng
AND người dùng/danh tính cùng client còn được phép
AND yêu cầu không vượt phạm vi đã được cấp
AND các chính sách hoặc ràng buộc bổ sung được đáp ứng
```

Đây là mô hình giải thích, không phải danh sách đầy đủ mọi nhánh nội bộ của Keycloak.

| Nhóm điều kiện | Ví dụ cần kiểm tra |
|---|---|
| Client | Đúng client, phương thức xác thực và credential hiện tại |
| Token | Token hợp lệ, đúng loại, không bị sửa hoặc bị dùng ngoài điều kiện |
| Thời gian | Hạn token cùng giới hạn phiên có hiệu lực |
| Phiên | Phiên SSO/client online hoặc offline tương ứng |
| Chủ thể | Tài khoản không bị vô hiệu hóa hoặc mất điều kiện liên quan |
| Tái sử dụng | Đáp ứng cấu hình xoay và giới hạn reuse nếu áp dụng |
| Phạm vi | Không tự tăng scope ngoài quyền đã được cấp |
| Ràng buộc khác | Chính sách hoặc cơ chế bảo vệ token được triển khai |

Không đọc payload refresh token rồi tự kết luận nó chắc chắn hợp lệ. Máy chủ có thể từ chối vì trạng thái bên ngoài token đã thay đổi.

## 5. Ràng buộc refresh token với client

Refresh token được phát trong ngữ cảnh một client. Không dùng token của client A để xin token như client B chỉ bằng cách đổi `client_id`.

Với confidential client, cơ chế xác thực client phải phù hợp. Một secret đã bị thu hồi hoặc khóa xác thực sai có thể khiến refresh thất bại dù token ban đầu vẫn còn thời gian.

### Đừng chọn endpoint từ dữ liệu tùy ý

Token endpoint phải đến từ issuer hoặc cấu hình tin cậy của ứng dụng. Không gửi refresh token tới một URL do người gọi hoặc payload chưa xác minh chỉ định.

Nếu hỗ trợ nhiều issuer, trạng thái phiên cần nhớ issuer và client đã cấp token. Không thử gửi một refresh token lần lượt tới nhiều nhà cung cấp để xem nơi nào chấp nhận.

### Dịch vụ dùng client credentials

Một dịch vụ dùng client credentials thường xin access token mới bằng credential client của chính nó. Không giả định mọi grant đều cấp refresh token hoặc mọi service account phải có vòng refresh giống một người dùng đăng nhập tương tác.

Chọn cách lấy token theo loại chủ thể và luồng được hỗ trợ, không dựa vào việc một thư viện có hàm tên `refresh`.

## 6. Phiên SSO, phiên client và giới hạn thời gian

Với phiên online, refresh chịu các điều kiện của phiên SSO và phiên client liên quan.

Cần xem:

- SSO Session Idle và SSO Session Max.
- Client Session Idle và Client Session Max có hiệu lực.
- Các giá trị override hoặc kế thừa.
- Chế độ Remember Me nếu được dùng.
- Thời gian cùng điều kiện của refresh token.

Nếu một giới hạn đã làm phiên mất hiệu lực, việc access token trước đó hết hạn sau hay trước không tự khôi phục quyền refresh.

### Hoạt động refresh có thể duy trì idle

Refresh hợp lệ có thể được tính là hoạt động và cập nhật mốc phù hợp theo cơ chế Keycloak. Nhưng cùng phiên vẫn chịu max timeout; không nên hiểu mỗi lần refresh là bắt đầu lại toàn bộ tuổi thọ tối đa.

Nếu ứng dụng tự refresh trong nền, phiên có thể được duy trì dù người dùng không tương tác. Idle giao thức không tự chứng minh người dùng đang hiện diện.

Nếu chính sách cần hết phiên sau khoảng không tương tác thực tế, ứng dụng phải thiết kế bổ sung tại lớp phiên và nghiệp vụ.

## 7. Offline access và Remember Me

Remember Me và offline access không phải cùng một chế độ.

Remember Me có thể sử dụng thời hạn phiên online tương ứng theo cấu hình. Offline access gắn với offline session và các điều kiện riêng, cho những kịch bản được cho phép.

Với offline token, cần kiểm tra những giới hạn như offline idle, offline max khi áp dụng và điều kiện client liên quan. Không dùng SSO idle thông thường để suy rằng mọi offline token sẽ mất hiệu lực cùng lúc.

### Không xin offline access chỉ để tránh lỗi refresh

Nếu client thường mất phiên do quản lý token sai hoặc refresh đồng thời, cấp quyền offline có thể làm rủi ro kéo dài mà không sửa nguyên nhân.

Cần nhu cầu thực sự, chủ sở hữu, nơi lưu credential an toàn và cách thu hồi khi người dùng, thiết bị hoặc tích hợp ngừng sử dụng.

## 8. Phạm vi làm mới không phải quyền tự nâng cấp

Trong refresh grant, client không được tự mở rộng phạm vi vượt quyền đã được cấp bằng cách thêm một danh sách scope mới tùy ý. Cách máy chủ hỗ trợ yêu cầu phạm vi giữ nguyên hoặc thu hẹp cần được kiểm tra theo giao thức và triển khai.

Không coi:

```text
scope=openid admin offline_access
```

trong một yêu cầu refresh là cách cấp thêm quyền quản trị hoặc chuyển một phiên thông thường thành quyền offline mà chưa có điều kiện tương ứng.

Nếu ứng dụng cần quyền hoặc dữ liệu chưa có, dùng quy trình xin bổ sung được thiết kế và hỗ trợ, gồm consent hoặc phê duyệt nếu áp dụng.

### Role có thể thay đổi trong thời gian phiên tồn tại

Một token mới được tạo theo trạng thái và cấu hình hiện tại có thể phản ánh quyền khác token cũ, tùy cơ chế áp dụng. Không giả định nội dung role luôn giữ nguyên chỉ vì client dùng cùng một refresh token.

Ngược lại, không coi refresh là một cam kết rằng mọi thay đổi quyền đều đã được mọi API áp dụng ngay. Token cũ và cache quyền có thể còn tồn tại.

## 9. Luân chuyển refresh token

Khi cấu hình luân chuyển được áp dụng, một lần refresh có thể trả refresh token mới và làm token trước đó mất khả năng sử dụng theo điều kiện của máy chủ.

```text
R1 -> refresh thành công -> A2 + R2
R2 -> refresh thành công -> A3 + R3
```

Keycloak có những tùy chọn liên quan tới thu hồi/luân chuyển và giới hạn tái sử dụng, như nhóm cấu hình Revoke Refresh Token và reuse theo phiên bản. Cần kiểm tra hành vi thực tế thay vì suy rằng mọi triển khai có cùng chính sách.

### Luôn xử lý giá trị mới được trả về

Nếu phản hồi trả refresh token mới, lưu nó an toàn và dùng nó cho lần tiếp theo theo hợp đồng. Không tiếp tục giữ R1 chỉ vì một lần thử trước đây vẫn được chấp nhận.

Cập nhật access token, refresh token và thông tin thế hệ trong một quy trình nhất quán. Một lần ghi dở dang không nên làm hệ thống giữ access token mới nhưng refresh token đã cũ.

### Không giả định mọi tái sử dụng đều có cùng hậu quả

Một hệ thống có thể có dung sai hoặc giới hạn reuse khác nhau. Phát hiện token cũ được dùng lại cũng có thể liên quan thao tác đồng thời hoặc timeout, không chỉ hành vi tấn công.

Không tự kết luận máy chủ luôn thu hồi toàn bộ mọi phiên hay toàn bộ một họ token trong mọi trường hợp nếu chưa kiểm tra chính sách triển khai. Thiết kế phản ứng dựa trên bằng chứng và hành vi đã được xác nhận.

## 10. Refresh đồng thời là lỗi ứng dụng phổ biến

Giả sử nhiều request thấy access token sắp hết hạn:

```text
Request A dùng R1
Request B cũng dùng R1
```

A có thể nhận R2 và lưu thành công. B có thể thất bại hoặc nhận một kết quả khác theo chính sách tái sử dụng. Nếu B xử lý lỗi bằng cách xóa toàn bộ phiên hoặc ghi lại trạng thái cũ, nó có thể làm hỏng một phiên vốn vừa được A làm mới thành công.

### Gộp một lần refresh cho cùng trạng thái phiên

Một mô hình phù hợp:

```text
Cùng client + phiên + thế hệ token
  -> chỉ một tác vụ refresh đang chạy
  -> các request còn lại chờ kết quả
  -> cùng dùng access token mới khi thành công
```

Nếu ứng dụng có nhiều instance, khóa hoặc cơ chế phối hợp cần có phạm vi phù hợp giữa chúng. Một biến trong bộ nhớ của từng instance không tự ngăn hai máy cùng dùng R1.

Với nhiều tab trình duyệt, cần cơ chế được SDK hoặc kiến trúc hỗ trợ. Không để mỗi tab tự ghi một token vào kho chung mà không kiểm soát xung đột.

## 11. Mô hình cập nhật theo thế hệ

Một bản ghi khái niệm:

```json
{
  "applicationSessionId": "<tham-chieu-phien>",
  "issuer": "https://sso.example.internal/realms/company",
  "clientId": "employee-portal",
  "tokenGeneration": 7,
  "accessTokenReference": "<tham-chieu-an-toan>",
  "refreshTokenReference": "<tham-chieu-an-toan>",
  "refreshStatus": "IDLE"
}
```

Khi refresh:

1. Đọc thế hệ hiện tại và nhận quyền xử lý tương ứng.
2. Gửi yêu cầu bằng refresh token của thế hệ đó.
3. Khi thành công, cập nhật token mới và tăng thế hệ một cách nhất quán.
4. Không cho kết quả cũ ghi đè trạng thái của thế hệ mới.
5. Giải phóng hoặc kết thúc trạng thái chờ theo cơ chế an toàn.

Đây là mô hình thiết kế, không phải representation Keycloak. Không lưu token dạng rõ trong một kho mà mọi thành phần đều được đọc chỉ vì đã có trường tham chiếu.

### Lỗi từ một request cũ không tự hủy kết quả mới

Nếu B thất bại với R1 nhưng bản ghi đã chuyển sang thế hệ R2, ứng dụng cần đối soát trạng thái trước khi quyết định yêu cầu đăng nhập lại. Không lặp sử dụng R1 để thử vận may.

Điều này không có nghĩa bỏ qua mọi dấu hiệu tái sử dụng bất thường. Phân biệt xung đột ứng dụng với sự cố bảo mật bằng dữ liệu tương quan và chính sách đã thiết kế.

## 12. Timeout và kết quả chưa rõ

Một lời gọi refresh có thể timeout sau khi máy chủ đã chấp nhận R1 và phát R2. Client không nhận phản hồi nên không biết giá trị mới.

Nếu R1 đã mất điều kiện sử dụng, gửi lại có thể bị từ chối. Không thể khắc phục bằng cách tự tạo một refresh token mới hoặc sửa payload của token cũ.

Cần có hành vi phục hồi rõ:

- Dừng retry vô hạn bằng cùng giá trị không rõ trạng thái.
- Kiểm tra có tác vụ khác đã lưu kết quả mới cho phiên đó không.
- Tuân thủ khả năng retry và chính sách reuse đã được xác nhận.
- Nếu không thể khôi phục an toàn, kết thúc trạng thái liên quan và yêu cầu một giao dịch xác thực mới phù hợp.

Không tạo phiên đã xác thực từ dữ liệu chưa xác minh chỉ để tránh gián đoạn. Cũng không mặc định logout mọi client của người dùng khi chỉ một refresh request gặp timeout.

## 13. Chọn thời điểm refresh

Client có thể làm mới trước khi access token hết hạn với khoảng dự phòng phù hợp, thay vì đợi mọi request cùng thất bại tại ranh giới.

Cần tính đến:

- Độ trễ mạng và thời gian xử lý.
- Sai lệch đồng hồ trong giới hạn đã thiết kế.
- Trình duyệt ngủ nền hoặc thiết bị tạm mất mạng.
- Nhiều request hoặc nhiều tab cùng chia sẻ trạng thái.
- Idle/max và chính sách không kéo dài phiên ngoài ý định.

Không refresh quá thường xuyên chỉ vì token có thể làm mới. Điều đó tạo lưu lượng, giữ idle và có thể che việc người dùng đã rời ứng dụng.

### Phân tán lịch khi có nhiều client

Nhiều thiết bị đồng loạt refresh theo cùng một mốc có thể tạo tải cao. Một độ phân tán lịch trong giới hạn phù hợp giúp giảm đỉnh tải, nhưng không được làm refresh sau thời điểm cần thiết hoặc vi phạm giới hạn phiên.

Dữ liệu thời hạn dùng để lên lịch không thay thế việc API và Keycloak kiểm tra tính hợp lệ thật sự của token.

## 14. Không phải mọi lỗi API đều cần refresh

Một API có thể từ chối vì token hết hạn, sai audience, thiếu role hoặc tài nguyên ngoài phạm vi. Refresh không giải quyết tất cả.

| Tình huống | Hướng xử lý |
|---|---|
| Access token hết hạn, phiên còn điều kiện | Refresh có thể phù hợp |
| Sai audience | Sửa ngữ cảnh lấy token và cấu hình audience, không lặp refresh mù quáng |
| Thiếu quyền nghiệp vụ | Kiểm tra nguồn quyền và chính sách |
| Khác tenant | Không tự mở quyền bằng refresh |
| Lỗi hạ tầng hoặc nghiệp vụ | Xử lý theo hợp đồng lỗi, không mặc định là lỗi token |

Nếu triển khai retry sau refresh, giới hạn số lần và bảo đảm request nghiệp vụ được gửi lại an toàn. Một thao tác thay đổi dữ liệu có thể cần cơ chế chống thực hiện trùng hoặc idempotency theo thiết kế của API.

Không tạo vòng lặp: API từ chối -> refresh -> gửi lại -> từ chối -> refresh vô hạn.

## 15. Phân loại lỗi token endpoint

Những tên lỗi như `invalid_grant` hoặc `invalid_client` cần được diễn giải cùng giai đoạn và bằng chứng, không chỉ dựa vào một thông điệp hiển thị.

| Nhóm lỗi | Ví dụ nguyên nhân | Hành vi phù hợp |
|---|---|---|
| Client không hợp lệ | Sai credential hoặc phương thức xác thực | Dừng, kiểm tra cấu hình; không retry nhanh vô hạn |
| Grant không hợp lệ | Token cũ, phiên hết điều kiện, sai client hoặc những trạng thái khác | Đối soát trạng thái, xử lý phiên hoặc xác thực mới theo thiết kế |
| Phạm vi không hợp lệ | Yêu cầu scope ngoài điều kiện hỗ trợ | Sửa yêu cầu, không coi là mất password |
| Lỗi tạm thời/mạng | Timeout, máy chủ tạm không khả dụng | Retry có giới hạn và backoff theo khả năng an toàn |
| Giới hạn tốc độ | Quá nhiều lời gọi | Giảm tốc, tìm scheduler hoặc tác vụ trùng |

Một `invalid_grant` không tự chứng minh token đã bị đánh cắp. Cũng không được bỏ qua nó rồi tiếp tục dùng refresh token mãi. Cần có điểm dừng cùng quy trình điều tra nếu có dấu hiệu bất thường.

Thông báo cho người dùng có thể là phiên cần được thiết lập lại, trong khi log vận hành giữ mã tương quan và loại lỗi đã giảm dữ liệu.

## 16. Lưu trữ refresh token

Refresh token có thể cho phép xin nhiều access token trong khoảng còn điều kiện, nên phải được bảo vệ theo mô hình ứng dụng.

### Backend quản lý phiên

Backend có thể giữ token ở kho bảo vệ phù hợp, còn trình duyệt giữ cookie phiên. Cần phân quyền kho, bảo vệ dữ liệu lưu trữ, quản lý backup, CSRF và cookie theo kiến trúc.

Một endpoint refresh của ứng dụng dùng cookie vẫn cần chống các request không được phép; HttpOnly không tự thay mọi biện pháp CSRF.

### Ứng dụng trình duyệt hoặc native

Sử dụng SDK và cơ chế lưu trữ phù hợp nền tảng. Đánh giá XSS, mã phụ thuộc, quyền tiện ích hoặc khả năng trích xuất trên thiết bị.

Không giải quyết bằng cách nhúng một client secret dùng chung. Không gửi refresh token cho mọi API mà frontend gọi.

### Nguyên tắc chung

- Chỉ gửi tới token endpoint tin cậy qua kết nối được xác minh.
- Không đặt token vào query string hoặc repository.
- Không ghi token trong log, tracing, báo lỗi hoặc metric.
- Dọn dữ liệu khi phiên kết thúc theo chính sách.
- Hạn chế bên được quyền đọc hoặc sao chép.

## 17. Refresh không phải xác thực lại hoặc nâng mức

Làm mới token không tự chứng minh người dùng vừa có mặt, nhập password hoặc thực hiện MFA.

Một access token mới có `iat` mới nhưng nguồn xác thực có thể là phiên từ trước đó. Nếu nghiệp vụ cần độ mới hoặc mức xác thực, phải kiểm tra bằng chứng tương ứng và khởi tạo giao dịch xác thực phù hợp khi cần.

Không đặt:

```text
lastUserAuthentication = thời điểm refresh thành công
```

nếu đó không phải ý nghĩa thực tế của chính sách.

Tương tự, refresh không phải màn hình chấp thuận nội dung một giao dịch. Phê duyệt hóa đơn hay thay đổi credential vẫn cần kiểm tra quyền và liên kết nghiệp vụ riêng.

## 18. Thu hồi, logout và access token cũ

Một lần refresh tạo access token mới không nhất thiết làm access token trước đó lập tức bị mọi API từ chối. Các token cũ có thể còn được xác minh theo thời hạn và chính sách tại API.

Khi logout hoặc ngừng sử dụng tài khoản, cần xem cả:

```text
Khả năng tiếp tục refresh
Phiên Keycloak và phiên client
Phiên ứng dụng
Access token đã phát hành
Offline access nếu có
Credential hoặc API key ngoài Keycloak
```

Chặn refresh giúp ngăn việc tiếp tục xin token qua đường đó, nhưng không tự giải quyết mọi truy cập hiện hữu.

Nếu API cần thu hồi nhanh, kiến trúc xác minh và trạng thái cần đáp ứng yêu cầu đó. Không chỉ tăng tần suất refresh rồi giả định API sẽ biết ngay mọi thay đổi tài khoản.

## 19. Ma trận kiểm tra

| Trường hợp | Điều cần xác minh |
|---|---|
| Access token hết hạn, refresh còn điều kiện | Nhận token mới và cập nhật trạng thái đúng |
| Refresh token của client A dùng cho B | Không chấp nhận ngoài ràng buộc client |
| Confidential client sai credential | Không nhận token mới |
| Phiên SSO idle/max mất điều kiện | Refresh bị xử lý theo chính sách phiên |
| Phiên client hết điều kiện, SSO còn | Không suy rằng refresh chắc chắn thành công |
| Người dùng bị vô hiệu hóa | Không tiếp tục phát token ngoài chính sách |
| Scope vượt phạm vi đã cấp | Không tự mở rộng quyền |
| Refresh trả token mới | Lưu và sử dụng giá trị mới nhất đúng thế hệ |
| Hai request cùng refresh | Không ghi đè hoặc mất token mới |
| Timeout sau gửi | Không retry mù quáng hoặc tạo phiên từ kết quả chưa rõ |
| API từ chối vì thiếu quyền | Không lặp refresh vô hạn |
| Offline token | Kiểm tra giới hạn riêng theo chế độ |
| Refresh nền không có tương tác | Hiểu tác động lên idle và chính sách hiện diện |
| Logout/thu hồi | Kiểm tra cả refresh và token cũ tại API |

Với cấu hình luân chuyển và giới hạn reuse, thử chính xác số lần cùng tình huống đồng thời mà ứng dụng có thể tạo ra. Không suy từ một lần thử đơn lẻ rằng mọi token đều được dùng lại hoặc mọi phiên đều bị thu hồi theo cùng cách.

## 20. Quan sát và vận hành

Những số đo hữu ích gồm:

- Tỷ lệ refresh thành công và lỗi theo client hoặc luồng.
- Độ trễ token endpoint.
- Số tác vụ refresh đồng thời cho cùng phiên theo cách đo phù hợp.
- Lỗi theo thế hệ cũ hoặc sau timeout.
- Tần suất người dùng phải bắt đầu xác thực mới.
- Lưu lượng refresh nền và tác động lên idle.

Không đưa access token, refresh token, session cookie hoặc credential client vào nhãn metric. Tránh dữ liệu cá nhân và định danh có độ phân tán cao không cần cho mục đích vận hành.

Một báo cáo lỗi nên cho biết client, issuer dự kiến, giai đoạn, thế hệ trạng thái và mã tương quan. Không cần giữ token nguyên văn để thấy một tác vụ cũ vừa ghi đè kết quả mới.

Khi thay đổi chính sách phiên, reuse hoặc mapper, kiểm tra các client phụ thuộc và cập nhật nguồn cấu hình tự động cùng logic ứng dụng. Một thay đổi nhỏ ở realm có thể ảnh hưởng nhiều scheduler refresh.

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Refresh token là vé dùng vô hạn | Kiểm tra token, client, phiên và chính sách |
| Access token hết hạn thì không thể refresh | Phân biệt thời hạn của hai đối tượng |
| Access token còn hạn thì refresh chắc chắn được | Xem trạng thái phiên và các điều kiện khác |
| Dùng refresh token gọi API | Chỉ gửi tới endpoint và mục đích phù hợp |
| Token mới trả về nhưng vẫn giữ refresh token cũ | Cập nhật nhất quán theo phản hồi |
| Mỗi request tự refresh cùng một lúc | Gộp và phối hợp xử lý cho cùng trạng thái |
| Timeout nghĩa là máy chủ chưa dùng token | Đối soát và có hành vi phục hồi an toàn |
| Mọi 401/403 đều refresh lại | Phân loại lỗi theo hợp đồng API |
| Refresh mới là MFA mới | Dùng bằng chứng độ mới và mức xác thực đúng |
| Chặn refresh là mọi access token cũ ngừng ngay | Kiểm tra cơ chế thu hồi tại API |

## 22. Câu hỏi tự đánh giá

1. Refresh token khác access token về nơi sử dụng và mức độ nhạy cảm thế nào?
2. Những điều kiện nào ngoài thời điểm hết hạn có thể khiến refresh bị từ chối?
3. Vì sao phải gắn token với đúng client và issuer trong trạng thái ứng dụng?
4. Refresh nền có thể ảnh hưởng session idle ra sao?
5. Tại sao offline access không phải cách sửa lỗi quản lý token đồng thời?
6. Khi phản hồi có refresh token mới, ứng dụng cần cập nhật những gì cùng nhau?
7. Hai request cùng dùng R1 có thể làm mất trạng thái mới bằng cách nào?
8. Sau timeout, tại sao không thể tự tin rằng R1 chưa được máy chủ chấp nhận?
9. Vì sao refresh không giải quyết lỗi sai audience hoặc quyền tenant?
10. Khi logout, cần kiểm tra những đường truy cập nào ngoài việc không refresh được nữa?

Refresh an toàn là một quy trình quản lý quyền được cấp và trạng thái phiên. Hãy gửi token tới đúng nguồn, đáp ứng ràng buộc client, lưu kết quả mới một cách nhất quán và kiểm soát thao tác đồng thời. Khi không còn đủ điều kiện, dừng có kiểm soát và xác thực lại theo luồng phù hợp, thay vì kéo dài phiên hoặc mở rộng quyền bằng những lần retry không giới hạn.