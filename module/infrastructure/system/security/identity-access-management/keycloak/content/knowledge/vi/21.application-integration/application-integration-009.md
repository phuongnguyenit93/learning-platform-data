# Refresh token, retry và tránh vòng lặp đăng nhập

## 1. Ba hành động khác nhau thường bị trộn lẫn

Khi một lời gọi API thất bại, ứng dụng có thể cần lấy access token mới, thử lại request hoặc yêu cầu người dùng đăng nhập lại. Đây là ba hành động khác nhau, không nên nối chúng thành một vòng lặp tự động không có giới hạn.

| Hành động | Mục đích | Điều kiện điển hình |
| --- | --- | --- |
| Refresh token | Xin access token mới trong phạm vi phiên và quyền được cấp | Có refresh token còn dùng được theo chính sách |
| Retry request | Thực hiện lại một thao tác bị gián đoạn hoặc từ chối tạm thời | Có căn cứ việc thử lại là phù hợp và an toàn |
| Đăng nhập lại | Khôi phục hoặc nâng mức xác thực bằng luồng tương tác | Phiên không thể tiếp tục hoặc nghiệp vụ yêu cầu tương tác mới |

Một API trả `403` vì thiếu quyền không được sửa bằng cách refresh liên tục. Mất mạng trong vài giây cũng không tự chứng minh người dùng đã bị logout. Ngược lại, refresh bị từ chối dứt khoát không nên bị thử lại mãi.

Bài học sử dụng Keycloak làm authorization server và tập trung vào cách điều phối vòng đời token ở ứng dụng web, backend hoặc ứng dụng native, không phụ thuộc ngôn ngữ hay framework.

## 2. Refresh token có thể làm gì?

Access token dùng để truy cập API. Refresh token dùng tại token endpoint để xin access token mới theo grant được hỗ trợ.

Một yêu cầu minh họa cho public client:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=training-mobile&refresh_token=<current-refresh-token>
```

Confidential client phải xác thực theo phương thức đã cấu hình. Không đưa secret của backend xuống trình duyệt hoặc gói cài ứng dụng native.

PKCE verifier của bước đổi authorization code không phải một secret dùng lại cho mọi lần refresh. Mỗi bước phải tuân thủ hợp đồng grant tương ứng.

Refresh không tự mở rộng quyền tùy ý và không có nghĩa người dùng vừa nhập lại mật khẩu hoặc hoàn thành MFA mới. Nếu một thao tác cần xác thực mới, phải dùng luồng tương tác và kiểm tra ngữ cảnh xác thực phù hợp.

Trong Keycloak, khả năng tiếp tục refresh chịu ảnh hưởng của các giới hạn phiên và cấu hình client, realm, token hoặc cơ chế thu hồi liên quan. Refresh token không phải bảo đảm đăng nhập vô hạn.

Luồng `client_credentials` của service account thường lấy access token mới bằng thông tin xác thực client thay vì dựa vào refresh token. Không áp dụng máy móc cách quản lý phiên người dùng cho mọi token máy với máy.

## 3. Quản lý phiên bằng trạng thái rõ ràng

Một state machine giúp tránh việc mỗi request tự quyết định redirect hoặc refresh theo cách khác nhau.

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Authenticating: Người dùng bắt đầu đăng nhập
    Authenticating --> Active: Kết quả OIDC hợp lệ
    Authenticating --> SignedOut: Hủy hoặc lỗi kết thúc
    Active --> Refreshing: Cần access token mới
    Refreshing --> Active: Refresh thành công
    Refreshing --> TemporarilyUnavailable: Không thể tiếp tục tạm thời
    TemporarilyUnavailable --> Refreshing: Thử lại có kiểm soát khi phù hợp
    Refreshing --> ReauthenticationRequired: Không thể tiếp tục phiên
    Active --> ReauthenticationRequired: Phiên bị thu hồi hoặc yêu cầu mới
    ReauthenticationRequired --> Authenticating: Bắt đầu một luồng tương tác
    Active --> SignedOut: Logout
    Refreshing --> SignedOut: Logout hoặc thu hồi cục bộ
```

`TemporarilyUnavailable` không cho phép gửi token hết hạn để bỏ qua lỗi. Nó thể hiện ứng dụng chưa có bằng chứng rằng cần kết thúc danh tính, nhưng cũng chưa thể thực hiện một số lời gọi cần token mới.

Một lỗi `403` ở một tài nguyên thường là kết quả phân quyền của request đó, không phải lý do chuyển toàn bộ ứng dụng sang đăng nhập lại.

Trạng thái phiên cần được quản lý tập trung theo từng phiên thực tế. Không dùng một cờ refresh chung cho mọi người dùng trên một backend nhiều người dùng.

## 4. Chủ động refresh gần hết hạn, tránh tự tạo tải

Ứng dụng có thể refresh trước khi access token hết hạn một khoảng nhỏ để giảm request bị từ chối do thời gian truyền và xử lý.

Khoảng này khác với clock tolerance của API. Clock tolerance là dung sai khi API xác thực thời gian; khoảng refresh sớm là quyết định lập lịch của client.

Cần xác định thời hạn dựa trên phản hồi token và dữ liệu đã được xử lý đúng qua thư viện. `expires_in` là khoảng thời gian, còn `exp` là thời điểm; không trộn giây với mili giây.

Một lỗi thường gặp:

```text
Access token sống 60 giây
Ứng dụng refresh sớm 120 giây
Mọi token mới đều bị xem là sắp hết hạn ngay
Ứng dụng refresh liên tục
```

Chọn khoảng dự phòng nhỏ hơn vòng đời token và kiểm tra các cấu hình thời hạn ngắn. Tránh để mỗi lần mở một thành phần giao diện tự khởi tạo một timer refresh riêng.

Ứng dụng chạy nền hoặc bị tạm dừng không thể bảo đảm timer luôn thực thi đúng thời điểm. Khi quay lại hoạt động, kiểm tra trạng thái token và điều phối refresh thay vì tin rằng timer đã chạy.

Không dùng đồng hồ thiết bị để quyết định API phải chấp nhận token; API vẫn kiểm tra thời gian bằng đồng hồ phía server. Client chỉ lập lịch và xử lý kết quả theo hợp đồng.

## 5. Single-flight: một lần refresh cho một phiên tại một thời điểm

Giả sử ba request cùng phát hiện token gần hết hạn. Nếu cả ba đều dùng refresh token hiện tại để refresh, chúng có thể xung đột khi server áp dụng rotation hoặc giới hạn tái sử dụng.

Mẫu single-flight:

```text
Request A -> bắt đầu refresh
Request B -> đợi kết quả refresh của A
Request C -> đợi kết quả refresh của A

Refresh thành công -> A, B, C dùng trạng thái token mới
Refresh thất bại   -> A, B, C nhận cùng kết quả đã phân loại
```

Mã giả:

```text
function getUsableAccessToken(session):
    if session is signed out or revoked:
        fail with reauthentication required

    if current access token is sufficiently valid:
        return current access token

    if refresh is already in progress for this session:
        return await that refresh result

    start one coordinated refresh attempt
    try:
        result = await refreshCurrentSession(session)
        return result.accessToken
    finally:
        release refresh coordination and wake waiting callers
```

`finally` phải giải phóng trạng thái điều phối ngay cả khi mạng lỗi hoặc người dùng logout. Một promise hoặc khóa không được giải phóng có thể khiến mọi request tiếp theo chờ mãi.

Phạm vi khóa phải theo đúng phiên. Chỉ dùng subject làm khóa có thể trộn hai phiên, hai client hoặc hai issuer của cùng người dùng. Cần định danh phiên nội bộ và ngữ cảnh phù hợp.

Trên backend nhiều node, khóa trong bộ nhớ của một node chưa đủ. Cần điều phối dùng chung, cập nhật có điều kiện hoặc cơ chế tương đương phù hợp với kho phiên. Trên ứng dụng có nhiều worker hoặc nhiều tab cùng dùng một trạng thái phiên, cũng phải xét phạm vi cạnh tranh thực tế.

## 6. Rotation và cập nhật trạng thái token nhất quán

Tùy cấu hình Keycloak, refresh có thể trả refresh token mới và áp dụng giới hạn tái sử dụng. Không giả định token cũ luôn dùng lại được.

Một cuộc đua điển hình:

| Thời điểm | Request A | Request B |
| --- | --- | --- |
| 1 | Đọc refresh token `R0` | Đọc refresh token `R0` |
| 2 | Refresh thành công, nhận `R1` | Chưa gửi hoặc vẫn đang xử lý |
| 3 | Lưu `R1` | Gửi `R0` và có thể bị từ chối |
| 4 | Phiên đã có dữ liệu mới | Tự logout toàn bộ phiên nếu xử lý lỗi thiếu điều phối |

Kết quả cụ thể phụ thuộc chính sách server, nhưng ví dụ cho thấy không nên coi mỗi request là chủ sở hữu độc lập của refresh token.

Sau một refresh thành công:

- Lưu access token mới và thông tin thời hạn tương ứng.
- Nếu có refresh token mới, thay token hiện tại theo hợp đồng giao thức.
- Nếu không có token mới, giữ hoặc xử lý token hiện tại đúng theo hợp đồng, không tự xóa chỉ vì thiếu trường tùy chọn.
- Cập nhật trạng thái bằng thao tác nhất quán, tránh ghi đè dữ liệu mới bằng một bản sao phiên cũ.
- Đảm bảo phiên chưa bị logout hoặc thu hồi trong lúc chờ phản hồi.

Có thể dùng số phiên bản hoặc thế hệ phiên để ngăn một phản hồi refresh muộn hồi sinh phiên đã kết thúc.

Việc gọi Keycloak và ghi kho phiên không tự tạo thành một giao dịch nguyên tử xuyên hai hệ thống. Nếu server đã xoay token nhưng ứng dụng mất phản hồi hoặc lỗi khi lưu, trạng thái có thể không còn rõ. Thiết kế phải xác định cách khôi phục hoặc yêu cầu đăng nhập lại; không hứa rằng khóa phân tán sẽ loại bỏ mọi trường hợp bất định này.

## 7. Phân loại lỗi trước khi quyết định retry

| Lỗi hoặc tín hiệu | Cách hiểu | Hướng xử lý |
| --- | --- | --- |
| Không có refresh token phù hợp | Không có cách tiếp tục grant hiện tại bằng refresh | Chuyển tới yêu cầu tương tác khi cần |
| `invalid_grant` tại token endpoint | Refresh token hoặc grant không còn được chấp nhận, hoặc có vấn đề ràng buộc liên quan | Kết thúc khả năng tiếp tục phiên theo chính sách; không retry vô hạn cùng dữ liệu |
| `invalid_client` | Cấu hình hoặc thông tin xác thực client không được chấp nhận | Điều tra cấu hình hoặc secret; đăng nhập người dùng lặp lại thường không sửa được |
| `invalid_scope`, grant không hỗ trợ | Request hoặc cấu hình giao thức không phù hợp | Sửa tích hợp, không chạy vòng đăng nhập liên tục |
| Timeout hoặc mất kết nối | Có thể chưa gửi được request hoặc server đã xử lý nhưng phản hồi bị mất | Xử lý tính bất định và retry theo khả năng an toàn thực tế |
| HTTP `429` | Đang bị giới hạn tần suất | Tôn trọng chỉ dẫn phù hợp như Retry-After, giới hạn tổng nỗ lực |
| HTTP `5xx` | Lỗi phía dịch vụ hoặc hạ tầng | Có thể chờ hoặc thử lại có giới hạn nếu ngữ nghĩa request cho phép |
| API trả `403` | Thường là đã xác thực nhưng thiếu quyền | Hiển thị hoặc xử lý từ chối quyền; không tự refresh lặp lại |

Mã HTTP và lỗi OAuth cần được đọc cùng nhau theo endpoint. Không gán một ý nghĩa chung cho mọi `400` hoặc mọi `401` từ mọi máy chủ.

Không suy rằng mọi lỗi tạm thời đều cho phép gửi lại refresh token cũ. Với rotation, timeout sau khi server đã xử lý có thể khác hoàn toàn lỗi kết nối xảy ra trước khi request được gửi.

Nếu triển khai có cửa sổ tái sử dụng hoặc cơ chế khôi phục, phải hiểu và kiểm thử nó. Không nới chính sách rotation chỉ để che một cuộc đua trong ứng dụng.

## 8. Retry phải có ngân sách và điều kiện dừng

Một chính sách retry cần giới hạn:

1. Số lần thử.
2. Tổng thời gian chờ của request hoặc phiên xử lý.
3. Khoảng backoff tối đa.
4. Điều kiện nào được phép thử lại.
5. Điều kiện nào kết thúc và trả quyền điều khiển cho người dùng hoặc caller.

Exponential backoff và jitter có thể giảm các đợt request đồng loạt, nhưng không biến một thao tác không an toàn thành an toàn. Cũng không nên chờ lâu đến mức mọi request giao diện bị treo mà không có trạng thái rõ ràng.

Tôn trọng deadline của caller và hủy chờ khi caller không còn cần kết quả. Việc một request bị hủy không nhất thiết phải hủy một refresh dùng chung mà các request khác vẫn đang đợi; cơ chế điều phối cần phân biệt hai phạm vi đó.

Không để retry ở nhiều tầng nhân lên ngoài dự kiến:

```text
HTTP client thử 3 lần
Middleware thử 3 lần
Job runner thử 3 lần
=> một nhu cầu có thể tạo nhiều hơn 3 lời gọi thực tế
```

Xác định tầng nào sở hữu retry và quan sát tổng số lần gửi. Với lỗi cấu hình dứt khoát, trả lỗi rõ ràng và dừng.

## 9. Không refresh với mọi `401`, không đăng nhập lại với mọi `403`

Khi API trả `401`, cần biết đó có phải API được tin cậy và lỗi có liên quan tới access token hiện tại hay không. Sai issuer, sai audience hoặc sai cấu hình chữ ký không tự được sửa bằng refresh cùng một cấu hình.

Một mẫu cho API nghiệp vụ:

```text
Gửi request bằng token đã lấy qua bộ quản lý phiên
Nếu thành công:
    trả kết quả
Nếu bị từ chối vì token theo hợp đồng có thể khôi phục:
    chỉ thực hiện một lần phối hợp refresh hoặc lấy token mới
    chỉ gửi lại request nếu việc gửi lại an toàn
Nếu vẫn thất bại:
    trả lỗi đã phân loại, không lặp tiếp
Nếu thiếu quyền:
    trả kết quả từ chối quyền
```

Đánh dấu số lần khôi phục ở ngữ cảnh request để interceptor không gọi lại chính nó vô hạn. Token endpoint và những endpoint quản lý đăng nhập không được đi qua cùng một nhánh “gặp lỗi thì refresh” theo cách gây đệ quy.

Không gửi token tới một origin tùy ý rồi diễn giải `401` của origin đó như lệnh xin token mới. Danh sách API đích nhận cần được kiểm soát.

Nếu token mới vẫn thiếu audience hoặc quyền, ứng dụng phải báo lỗi cấu hình hoặc phân quyền phù hợp. Không tiếp tục refresh cho đến khi người dùng đóng trình duyệt.

## 10. Gửi lại request ghi cần kiểm tra tác dụng phụ

Lấy được token mới chưa đủ để kết luận có thể phát lại mọi request.

| Request | Điều cần cân nhắc |
| --- | --- |
| Đọc dữ liệu theo hợp đồng không tạo tác dụng phụ | Thường dễ retry hơn, vẫn cần giới hạn |
| Tạo đơn hàng hoặc thanh toán | Có thể đã được xử lý dù phản hồi bị mất |
| Gửi email hoặc tạo job | Retry có thể tạo nhiều tác dụng phụ |
| Upload luồng dữ liệu | Body có thể không còn phát lại được hoặc đã được nhận một phần |

Nếu API từ chối xác thực trước mọi tác dụng phụ theo hợp đồng và client nhận được kết quả đó rõ ràng, gửi lại sau khi có token mới có thể phù hợp. Nhưng timeout hoặc mất phản hồi sau khi gửi request là trạng thái khác: server có thể đã thực hiện thao tác.

Với thao tác cần chống trùng, dùng cơ chế idempotency do API hỗ trợ và thực thi đúng ở phía server. Một idempotency key chỉ có ý nghĩa nếu server ràng buộc nó với caller, thao tác và dữ liệu phù hợp, đồng thời xử lý nhất quán.

Không tự tạo request mới với dữ liệu khác dưới cùng key, cũng không suy rằng HTTP method bất kỳ luôn an toàn chỉ vì thư viện có nút retry.

## 11. Những nguyên nhân phổ biến tạo vòng lặp đăng nhập

### Phiên không còn dùng được nhưng cookie hoặc trạng thái cũ vẫn tồn tại

Ứng dụng nhận `invalid_grant`, chuyển hướng tới trang đăng nhập rồi lại đánh giá cookie cũ là đã đăng nhập. Nó quay về trang cần token, refresh thất bại và lặp lại.

Cần đánh dấu hoặc thu hồi trạng thái phiên không còn tiếp tục được trước khi bắt đầu luồng tương tác mới. Dọn các dữ liệu liên quan theo chính sách.

### Callback bị áp dụng middleware yêu cầu đăng nhập

Một callback chưa hoàn tất OIDC nhưng bị middleware chặn và chuyển tới login mới sẽ không bao giờ hoàn thành giao dịch cũ.

Thiết kế route login, callback, logout và trang lỗi phù hợp với vai trò của chúng. Chúng vẫn cần kiểm tra giao thức và dữ liệu đầu vào, nhưng không đi vào vòng bảo vệ sai thời điểm.

### Thiếu quyền bị hiểu thành chưa đăng nhập

Người dùng đăng nhập thành công nhưng không có role được yêu cầu. Ứng dụng lại redirect về Keycloak; SSO lập tức trả cùng người dùng; quyền vẫn thiếu.

Đây là từ chối phân quyền. Cần hiển thị trạng thái phù hợp hoặc quy trình xin quyền, thay vì yêu cầu đăng nhập lại vô hạn.

### Lỗi audience hoặc issuer

Token mới nào cũng có cùng cấu hình sai, nên đăng nhập lại không thay đổi kết quả API. Dừng vòng khôi phục và điều tra hợp đồng token.

### Callback lỗi tự khởi tạo lại ngay

Sai state, nonce, PKCE hoặc redirect URI phải kết thúc giao dịch lỗi có kiểm soát. Nếu callback lỗi luôn mở login mới, người dùng chỉ thấy trình duyệt nhảy qua lại.

Cho người dùng một điểm dừng và hành động rõ ràng. Không tự lặp vô hạn dưới danh nghĩa “tự sửa phiên”.

## 12. Request nền không nên nhận redirect HTML ngoài ý muốn

Một web backend có thể redirect khi người dùng điều hướng tới trang yêu cầu đăng nhập. Nhưng request API từ giao diện thường cần phản hồi có cấu trúc.

Ví dụ:

```json
{
  "code": "reauthentication_required"
}
```

Đây là mã ứng dụng minh họa. Client nên hiểu rằng phiên cần tương tác, dừng các request tiếp theo và điều phối một hành động đăng nhập, thay vì để mỗi request mở một cửa sổ.

Nếu API redirect tới HTML đăng nhập và HTTP client tự theo redirect, giao diện có thể nhận `200` chứa HTML rồi báo lỗi phân tích JSON. Lỗi đó không phải refresh thất bại theo nghĩa giao thức nhưng dễ tạo một vòng khôi phục sai.

Đích quay về sau đăng nhập cần được kiểm tra và không trỏ vòng tới chính login hoặc callback theo cách không có điểm dừng. Không nhận một URL ngoài allowlist chỉ vì nó đi kèm trạng thái hết phiên.

## 13. Logout và phản hồi refresh đến muộn

Một cuộc đua quan trọng:

```text
1. Refresh bắt đầu
2. Người dùng logout hoặc chuyển tài khoản
3. Ứng dụng xóa phiên cũ
4. Refresh cũ trả token mới
```

Nếu bước 4 tự lưu token vào trạng thái hiện tại, phiên đã logout có thể bị hồi sinh hoặc token của tài khoản cũ có thể lẫn vào tài khoản mới.

Cần có thế hệ phiên hoặc định danh giao dịch để kiểm tra trước khi chấp nhận phản hồi. Khi logout, đánh dấu phiên cũ không còn khả năng cập nhật; các request đang đợi phải nhận kết quả tương ứng.

Khi nhiều tab chia sẻ trạng thái đăng nhập, đồng bộ thông báo logout hoặc thay đổi phiên bằng cơ chế phù hợp. Không phát tán token thật qua các kênh thông báo chỉ để báo rằng phiên đã thay đổi.

Nếu logout cần thu hồi ở Keycloak, thực hiện theo cơ chế giao thức và cấu hình được hỗ trợ. Xóa token cục bộ vẫn là việc riêng cần hoàn thành; kết quả gọi từ xa không nên khiến token cũ tiếp tục được dùng tùy tiện.

## 14. Quan sát vận hành mà không lộ thông tin xác thực

Các chỉ số có ích gồm:

- Số lần refresh theo kết quả và nhóm nguyên nhân.
- Độ trễ token endpoint.
- Số request đang chờ cùng một refresh.
- Số lần retry và số lần chạm giới hạn.
- Số phiên chuyển sang yêu cầu đăng nhập lại.
- Chuỗi redirect hoặc callback thất bại bất thường.

Không dùng access token, refresh token hoặc session ID thật làm nhãn chỉ số hay nội dung log. Tránh nhãn có cardinality quá lớn; dùng mã liên kết riêng cho điều tra khi cần.

Một đợt tăng `invalid_client` thường cần nhìn cấu hình client hoặc luân chuyển secret. Một đợt nhiều refresh đồng thời có thể chỉ ra thiếu điều phối. Nhiều vòng đăng nhập thành công rồi API từ chối có thể chỉ ra lỗi audience hoặc quyền, không phải lỗi mật khẩu.

Ghi nhận phiên bản ứng dụng, cấu hình liên quan và thời điểm thay đổi Keycloak để đối chiếu. Không ghi toàn bộ token response để “dễ debug”.

## 15. Ma trận kiểm thử vòng đời và retry

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Token sắp hết hạn, một request cần dùng | Refresh đúng một lần cần thiết |
| Nhiều request cùng cần token mới | Chia sẻ một lần refresh theo phiên |
| Hai người dùng refresh đồng thời | Không trộn token hoặc khóa giữa hai phiên |
| Server trả refresh token mới | Trạng thái mới được lưu nhất quán |
| Phản hồi refresh bị mất hoặc lưu token thất bại | Xử lý trạng thái bất định theo thiết kế, không lặp vô hạn |
| Refresh bị từ chối dứt khoát | Chuyển trạng thái phù hợp và dừng dùng dữ liệu cũ |
| Secret client sai | Không mở vòng đăng nhập người dùng để che lỗi cấu hình |
| API trả `403` vì thiếu quyền | Không refresh hoặc redirect liên tục |
| API trả `401` sau một lần khôi phục | Dừng theo ngân sách request, trả lỗi rõ |
| Token endpoint tự trả lỗi | Không bị interceptor gọi refresh đệ quy |
| Request ghi đã có thể được xử lý rồi mất phản hồi | Không tạo tác dụng phụ trùng ngoài hợp đồng idempotency |
| Logout trong lúc refresh | Phản hồi muộn không hồi sinh phiên |
| Đổi tài khoản trong lúc có request cũ | Không lưu token cũ vào phiên mới |
| Callback lỗi hoặc middleware cấu hình sai | Có điểm dừng, không nhảy vòng vô hạn |
| Keycloak tạm không sẵn sàng | Backoff có giới hạn, không bỏ qua xác thực |
| Thời hạn token ngắn hơn margin refresh | Không tạo vòng refresh ngay lập tức |

Refresh giúp ứng dụng tiếp tục một phiên hợp lệ; retry giúp xử lý những thất bại phù hợp để thử lại; đăng nhập lại khôi phục ngữ cảnh tương tác khi cần. Giữ ba quyết định này tách bạch, có điều phối và có điểm dừng sẽ làm hệ thống ổn định hơn mà vẫn giữ đúng ranh giới xác thực và phân quyền.