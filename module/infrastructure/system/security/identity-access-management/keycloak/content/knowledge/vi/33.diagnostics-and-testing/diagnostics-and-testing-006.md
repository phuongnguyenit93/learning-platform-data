# Refresh token không hợp lệ, phiên hết hạn hoặc yêu cầu đồng thời

## 1. Tình huống và mục tiêu

Một ứng dụng đang hoạt động bình thường, sau đó nhận lỗi khi làm mới access token. Người dùng có thể bị đăng xuất sau vài phút, chỉ lỗi khi mở nhiều tab, hoặc gặp tình trạng một request làm mới thành công nhưng ngay sau đó ứng dụng vẫn xóa phiên.

Thông báo như `invalid_grant` không đủ để kết luận nguyên nhân. Nó có thể liên quan đến token đã hết hạn, phiên không còn hiệu lực, token thuộc client khác, token cũ bị sử dụng lại hoặc những điều kiện cấp quyền không còn được đáp ứng.

Bài học giúp người học:

- Phân biệt thời hạn access token, refresh token và các loại phiên Keycloak.
- Đọc lỗi token endpoint theo đúng ngữ cảnh.
- Chẩn đoán ảnh hưởng của xoay refresh token và yêu cầu đồng thời.
- Thiết kế cơ chế làm mới có điều phối, lưu trạng thái nhất quán và xử lý lỗi hữu hạn.
- Kiểm thử tình huống mất response, nhiều tab và nhiều instance ứng dụng.

Nội dung tập trung vào cơ chế IAM và OAuth/OIDC chung, không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

## 2. Refresh token làm gì và không làm gì?

Access token cho phép client gọi resource server trong phạm vi được cấp. Refresh token được gửi đến authorization server để yêu cầu token mới theo chính sách còn hiệu lực.

```text
Client ── access token ──> API
Client ── refresh token ──> Token endpoint của Keycloak
```

Không gửi refresh token đến API nghiệp vụ như credential truy cập thông thường. Không dùng ID token thay refresh token.

Client cần xử lý refresh token như một chuỗi bí mật có giá trị cấp quyền, bất kể token có cấu trúc trông giống JWT hay không. Không dựa vào việc tự giải mã payload để quyết định token chắc chắn còn được chấp nhận; authorization server mới biết trạng thái phiên và các điều kiện phía máy chủ.

### 2.1. Access token hết hạn chưa chắc phải đăng nhập lại

Access token ngắn hạn hết hiệu lực là tình huống bình thường. Nếu refresh token và phiên liên quan còn hợp lệ, client có thể yêu cầu token mới mà không cần người dùng nhập lại thông tin xác thực.

Ngược lại, access token hiện tại còn hạn không chứng minh refresh token vẫn dùng được. Phiên có thể đã bị kết thúc hoặc quyền làm mới đã bị thu hồi. API kiểm tra JWT cục bộ có thể chưa nhận biết ngay thay đổi đó; hành vi phụ thuộc cơ chế thực thi đang triển khai.

### 2.2. Refresh không phải quyền gia hạn vô hạn

Làm mới có thể cập nhật thời điểm hoạt động của phiên theo chính sách, nhưng không mặc nhiên vượt qua giới hạn tuổi tối đa. Người dùng hoạt động liên tục vẫn có thể cần xác thực lại khi đạt giới hạn phiên được cấu hình.

Thời hạn lưu cookie ở ứng dụng cũng không quyết định tuổi phiên tại Keycloak. Một cookie còn tồn tại có thể trỏ đến phiên không còn khả năng làm mới.

## 3. Những vòng đời cần đối chiếu

Trong một triển khai Keycloak, khả năng làm mới phụ thuộc nhiều lớp thời gian và trạng thái. Tên mục và khả năng ghi đè cụ thể cần được kiểm tra trên đúng phiên bản.

| Lớp | Ý nghĩa khi chẩn đoán |
|---|---|
| Access token lifespan | Khoảng thời gian access token được sử dụng theo điều kiện token |
| SSO session idle | Giới hạn không hoạt động của phiên SSO theo chính sách |
| SSO session max | Giới hạn tuổi tối đa của phiên SSO |
| Client session idle | Giới hạn không hoạt động của phiên gắn với client |
| Client session max | Giới hạn tuổi tối đa cho phiên client |
| Refresh token | Credential làm mới, chịu thời hạn và trạng thái liên quan |
| Phiên cục bộ ứng dụng | Trạng thái ứng dụng dùng để nhận biết người dùng và giữ token |
| Offline session, nếu được cấp | Vòng đời riêng cho khả năng truy cập offline theo chính sách |

Các quan hệ và giá trị có hiệu lực phải được xác định từ realm, client và các override đang áp dụng. Không chỉ đọc một giá trị ở realm rồi coi đó là toàn bộ chính sách.

Một cách lập luận hữu ích là:

```text
Refresh được chấp nhận khi:
  token được gửi đúng và còn được phép sử dụng
  + client được xác thực theo yêu cầu
  + token thuộc đúng client và ngữ cảnh
  + phiên và các điều kiện liên quan còn hiệu lực
  + chính sách xoay / chống dùng lại được đáp ứng
```

Không coi đây là công thức tính thời hạn bằng cách lấy một trường `exp` duy nhất. Một token có thời gian còn lại vẫn có thể bị từ chối do trạng thái phía máy chủ.

### 3.1. Hoạt động nào giữ phiên sống?

Việc người dùng liên tục gọi API không tự bảo đảm Keycloak nhận được hoạt động để cập nhật phiên. Nếu access token được API kiểm tra cục bộ, các request đó có thể không đi đến Keycloak.

Cần xác định ứng dụng làm mới vào thời điểm nào và những thao tác nào thực sự tác động đến idle timeout trong bản triển khai. Không suy luận rằng “người dùng đang gõ trên màn hình” đồng nghĩa mọi phiên liên quan đều được gia hạn.

### 3.2. Offline token không phải cách sửa mặc định

Offline token phục vụ nhu cầu truy cập khi người dùng không còn phiên tương tác thông thường, với vòng đời và quyền cấp riêng. Nó không đồng nghĩa một token vĩnh viễn hoặc không thể thu hồi.

Không bật hoặc yêu cầu `offline_access` chỉ để che lỗi làm mới thông thường. Cần đánh giá quyền được cấp, nơi lưu token, idle/max của offline session nếu áp dụng và quy trình thu hồi. Chính sách xoay và hành vi cụ thể cũng phải được kiểm tra trên phiên bản sử dụng.

## 4. Đọc lỗi đúng nơi phát sinh

Lỗi API và lỗi token endpoint cần được phân biệt.

| Kết quả | Cách hiểu ban đầu |
|---|---|
| API trả 401 | Token truy cập thiếu, sai hoặc không được chấp nhận theo cơ chế API |
| API trả 403 | Thường liên quan quyền truy cập; không mặc nhiên giải quyết bằng refresh |
| Token endpoint trả `invalid_client` | Kiểm tra client authentication, thông tin bí mật hoặc phương thức xác thực |
| Token endpoint trả `invalid_grant` | Grant hoặc refresh token không được chấp nhận; cần phân loại thêm |
| Token endpoint trả lỗi request | Kiểm tra tham số, encoding, endpoint và loại grant |
| Timeout, 5xx hoặc lỗi mạng | Chưa đủ thông tin để kết luận refresh token hết hạn |
| 429 hoặc tín hiệu giới hạn lưu lượng | Xử lý theo chính sách điều tiết và retry của dịch vụ |

Ví dụ phản hồi minh họa:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "invalid_grant",
  "error_description": "<mô tả phụ thuộc trường hợp và phiên bản>"
}
```

`error_description` có ích cho chẩn đoán nhưng không nên trở thành giao diện ổn định để ứng dụng phân tích bằng các phép so sánh chuỗi tùy tiện. Dùng loại lỗi, ngữ cảnh và trạng thái phía ứng dụng để quyết định hành vi; ghi thông tin phù hợp cho vận hành.

Nếu authorization server từ chối refresh token một cách dứt khoát, việc gửi lại cùng token liên tục thường không phục hồi phiên và có thể tạo tải lớn.

## 5. Kiểm tra request làm mới

Một request minh họa có dạng:

```http
POST /realms/partners/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

 grant_type=refresh_token&refresh_token=<bí-mật>&client_id=<client-id>
```

Dòng body chỉ minh họa các trường; khi thực hiện phải mã hóa form đúng và không thêm khoảng trắng ngoài ý muốn. Client xác thực theo phương thức được cấu hình nếu loại client yêu cầu. Không đặt client secret của confidential client vào ứng dụng công khai chạy trong trình duyệt.

Đối chiếu:

- Token endpoint thuộc đúng issuer và realm.
- `grant_type` chính xác.
- Token được truyền đầy đủ, không bị cắt, thêm dấu nháy, xuống dòng hoặc mã hóa sai.
- Client ID và phương thức client authentication phù hợp.
- Refresh token thực sự thuộc client đang gửi request.
- Client không dùng nhầm access token hoặc ID token.
- Không có dữ liệu cũ từ tenant, người dùng hoặc lần đăng nhập khác.
- Nếu gửi `scope`, nó tuân theo phạm vi được phép của luồng; không dùng refresh để tự mở rộng quyền.

Không khắc phục lỗi bằng cách đổi client ID ngẫu nhiên cho đến khi server nhận request. Refresh token là một phần của quan hệ cấp quyền cụ thể.

Khi dựng lại request để thử nghiệm, sử dụng token và client thử nghiệm trong môi trường được phép. Không đưa token thật vào lịch sử shell, ảnh chụp, ticket hoặc log request toàn phần.

## 6. Thu thập bằng chứng mà không lộ token

Trước khi đổi timeout hoặc chính sách xoay, ghi lại:

1. Phiên bản, realm, client và loại luồng đăng nhập.
2. Chính sách thời hạn có hiệu lực cho SSO session, client session và offline session nếu có.
3. Cấu hình xoay refresh token và mức dùng lại được phép, nếu áp dụng.
4. Thời điểm đăng nhập, lần refresh thành công cuối cùng và lần lỗi đầu tiên.
5. Mã lỗi, HTTP status, instance ứng dụng và mã tương quan phù hợp.
6. Số request refresh đang chạy cho cùng ngữ cảnh phiên/client.
7. Có logout, thu hồi phiên, thay đổi tài khoản hoặc cấu hình gần thời điểm lỗi không.
8. Client đang giữ phiên bản token nào theo số thế hệ nội bộ, không phải giá trị token.

Ví dụ log đã lược bỏ dữ liệu nhạy cảm:

```text
08:30:00 session_ref=local-42 refresh_generation=7 result=started instance=app-a
08:30:00 session_ref=local-42 refresh_generation=7 result=started instance=app-b
08:30:01 session_ref=local-42 refresh_generation=8 result=success instance=app-a
08:30:01 session_ref=local-42 refresh_generation=7 result=invalid_grant instance=app-b
```

`session_ref` ở đây là tham chiếu cục bộ được thiết kế cho quan sát, không phải token hoặc cookie bí mật. Cần giới hạn quyền truy cập và thời gian lưu log theo chính sách dữ liệu.

Dấu vết này mạnh hơn một thông báo chung “người dùng bị logout”: nó cho thấy hai lần làm mới cùng dùng thế hệ cũ.

## 7. Xoay refresh token và sử dụng lại token cũ

Trong chính sách xoay, một lần refresh thành công có thể cấp refresh token mới. Client phải cập nhật trạng thái theo response được chấp nhận, thay vì giữ mãi token ban đầu.

Keycloak có các cấu hình liên quan như thu hồi/xoay refresh token và giới hạn dùng lại. Tên thường gặp trong giao diện là `Revoke Refresh Token` và `Refresh Token Max Reuse`; khả năng hiển thị, phạm vi và ngữ nghĩa chi tiết cần được xác nhận trên phiên bản đang chạy.

Không coi một giá trị dùng lại lớn là giải pháp mặc định cho lỗi cạnh tranh. Nó thay đổi mức độ chống sử dụng lại token bị đánh cắp và có thể chỉ che việc client quản lý trạng thái sai.

### 7.1. Lưu token mới đầy đủ

Sau một response thành công, client cần xử lý các trường theo hợp đồng của thư viện và server:

- Cập nhật access token và thời điểm hết hạn.
- Nếu có refresh token mới, thay thế token đang giữ theo chính sách.
- Cập nhật các dữ liệu phiên liên quan theo cách nhất quán.
- Không để callback hoặc tác vụ cũ ghi đè trạng thái mới hơn.

Theo OAuth, không phải mọi lần refresh ở mọi server đều bắt buộc trả refresh token mới. Nếu response không có refresh token mới, client xử lý theo giao thức và thư viện được hỗ trợ; không tự thay giá trị đang có bằng chuỗi rỗng.

Với triển khai Keycloak cụ thể, hãy kiểm thử response thực tế thay vì suy luận từ server khác.

### 7.2. Token cũ tồn tại ở đâu?

Những vị trí thường bị bỏ sót:

- Một tab khác giữ bản sao trong bộ nhớ.
- Một worker hoặc tác vụ nền giữ snapshot cũ.
- Một instance backend dùng cache chưa cập nhật.
- Kho phiên lưu token mới nhưng request hiện tại vẫn dùng đối tượng cũ.
- Token mới được ghi ra storage nhưng một response đến muộn ghi đè bằng thế hệ cũ hơn.

Vì vậy, “đã cập nhật token ở một chỗ” chưa đủ chứng minh mọi lần refresh sau đó đều dùng token hiện hành.

## 8. Lỗi cạnh tranh khi nhiều yêu cầu làm mới đồng thời

Giả sử access token hết hạn và hai request A, B cùng quyết định refresh bằng `RT0`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Kho phiên ứng dụng
    participant K as Keycloak
    A->>S: Đọc RT0
    B->>S: Đọc RT0
    A->>K: Refresh bằng RT0
    K-->>A: Thành công, trả AT1 và RT1
    A->>S: Lưu thế hệ mới
    B->>K: Refresh bằng RT0
    K-->>B: Có thể bị từ chối theo chính sách dùng lại
    B->>S: Xóa phiên nếu xử lý lỗi không xét thế hệ
```

Dòng cuối có thể phá hủy phiên vừa được A làm mới thành công. Người dùng bị đăng xuất dù hệ thống đã nhận token hợp lệ.

Kết quả chính xác phụ thuộc chính sách và phiên bản server. Không mặc định mọi lần refresh đồng thời luôn cho một thành công và một lỗi. Nếu có mức dùng lại được phép, nhiều request có thể thành công; khi đó thứ tự lưu response vẫn có thể làm client giữ trạng thái không như mong muốn.

Hai bài toán cần giải quyết riêng:

1. Hạn chế nhiều lần refresh cho cùng một ngữ cảnh.
2. Ngăn kết quả cũ hoặc lỗi cũ phá hủy trạng thái mới hơn.

## 9. Điều phối một lần refresh cho nhiều request chờ

Một mẫu phổ biến là cho mọi request trong cùng phiên/client chờ một thao tác refresh đang chạy. Phạm vi khóa phải bao gồm đúng ngữ cảnh người dùng, client và tenant cần thiết.

Không dùng một khóa toàn cục cho mọi người dùng, vì sẽ tuần tự hóa lưu lượng không liên quan. Cũng không chỉ khóa theo URL token endpoint, vì nhiều phiên khác nhau cùng gọi endpoint đó.

Pseudocode minh họa:

```text
getUsableAccessToken(authContext):
    if current access token is sufficiently valid:
        return current access token

    join or acquire refresh coordination for authContext

    reload latest token state
    if another request already refreshed it:
        return latest access token

    remember current generation
    perform one refresh using current refresh token

    if successful:
        atomically store result if generation is still current
        return accepted latest access token

    if definitive refresh rejection:
        reload latest token state
        if generation changed:
            use or re-evaluate the newer state
        else:
            mark this authorization state as requiring reauthentication

    if transport or service failure:
        preserve useful state and apply bounded recovery policy
```

Đây là mô hình tư duy, không phải một thuật toán hoàn chỉnh cho mọi thư viện. Cần xử lý hủy request, timeout, lỗi lưu trạng thái, logout đồng thời và vòng đời khóa theo kiến trúc thực tế.

### 9.1. Một tiến trình, nhiều tab và nhiều instance

| Môi trường | Điều cần chú ý |
|---|---|
| Một tiến trình ứng dụng | Một promise hoặc cơ chế chờ dùng chung có thể điều phối trong tiến trình |
| Nhiều tab trình duyệt | Biến trong bộ nhớ của một tab không khóa được tab khác |
| Nhiều worker | Phải biết các worker chia sẻ và đồng bộ trạng thái như thế nào |
| Nhiều instance backend | Mutex cục bộ không ngăn instance khác refresh cùng phiên |
| Backend giữ token thay trình duyệt | Có thể tập trung quản lý nhưng vẫn cần kho phiên và điều phối nhất quán |

Các cơ chế liên tab hoặc khóa dùng chung cần được đánh giá về hỗ trợ trình duyệt và thiết kế bảo mật. Không phát tán refresh token qua các kênh thông báo chỉ để đồng bộ trạng thái nếu không có thiết kế bảo vệ phù hợp.

Với nhiều backend, có thể cần khóa theo phiên ở kho dùng chung cùng thao tác cập nhật có điều kiện theo thế hệ. Khóa phân tán có thời hạn cũng có thể hết trong khi request còn chạy, nên chỉ có khóa chưa đủ để ngăn ghi đè; cần kiểm soát phiên bản trạng thái và xử lý chủ sở hữu khóa cũ.

## 10. Mất response là trường hợp khó riêng biệt

Giả sử client gửi `RT0`; Keycloak xử lý thành công và tạo `RT1`, nhưng response bị mất trên đường về.

```text
Client biết: chưa nhận được kết quả
Server biết: request đã được xử lý
Client đang giữ: RT0
```

Nếu chính sách không cho dùng lại `RT0`, retry mù cùng token có thể bị từ chối. Vì vậy, timeout không đồng nghĩa “server chưa xử lý gì”.

Cần xác định chính sách phục hồi cho trạng thái không chắc chắn:

- Dùng cơ chế của thư viện/client đã được kiểm thử với chính sách server.
- Chỉ retry theo điều kiện và giới hạn được thiết kế, không lặp vô hạn.
- Phân biệt lỗi trước khi gửi với lỗi sau khi request có thể đã đến server, nếu hạ tầng cung cấp được thông tin đáng tin cậy.
- Khi không thể phục hồi an toàn, yêu cầu đăng nhập lại với trải nghiệm rõ ràng.

Không tự tăng mức dùng lại rất lớn để tránh mọi lần đăng nhập lại. Cần cân bằng chống replay, điều kiện mạng và khả năng phục hồi, rồi kiểm thử cụ thể.

Nếu refresh thành công nhưng ghi kho phiên thất bại, client cũng có thể mất token mới. Điều này cho thấy lưu trạng thái là một phần của giao dịch làm mới, không chỉ là thao tác phụ sau cùng.

## 11. Khi nào cần đăng nhập lại?

Đăng nhập lại thường là kết quả phù hợp khi refresh token hiện hành bị từ chối dứt khoát và không có trạng thái mới hơn để sử dụng.

Hành vi ứng dụng nên rõ ràng:

1. Dừng sử dụng trạng thái cấp quyền đã bị xác định không còn hợp lệ.
2. Không để nhiều request cùng tạo nhiều luồng đăng nhập.
3. Đưa người dùng về luồng xác thực được hỗ trợ khi cần tương tác.
4. Giữ hoặc phục hồi công việc chưa gửi theo chính sách ứng dụng, không lưu bí mật không cần thiết.
5. Nếu đăng nhập tiếp tục thất bại, hiển thị lỗi có thể xử lý thay vì vòng lặp redirect.

Không xóa mọi phiên chỉ vì một request cũ báo lỗi trong khi thế hệ token mới hơn đã được lưu. Cần so sánh đúng ngữ cảnh và thế hệ trước khi thay đổi trạng thái.

Đối với tác vụ không có người dùng tương tác, quy trình phục hồi phụ thuộc loại client và grant. Không tự thay thế một phiên người dùng bằng credential của dịch vụ có quyền rộng hơn.

## 12. Refresh trước hạn và retry request API

Client có thể làm mới trước khi access token hết hạn với một khoảng đệm phù hợp để tránh nhiều request cùng chạm ranh giới thời gian. Khoảng đệm cần dựa trên độ trễ và sai lệch đồng hồ được chấp nhận, không phải một con số tùy ý cho mọi môi trường.

Điều này giảm cạnh tranh nhưng không thay thế điều phối. Nhiều tab vẫn có thể cùng có bộ hẹn giờ và refresh cùng lúc.

Nếu API trả 401, client chỉ nên thử phục hồi theo chính sách có giới hạn và khi nguyên nhân phù hợp. Một token sai audience hoặc issuer không được sửa bằng cách refresh liên tục. API trả 403 do thiếu quyền cũng không phải tín hiệu mặc định để refresh.

Sau khi làm mới, việc gửi lại request nghiệp vụ cần xét tính lặp an toàn. Với thao tác tạo đơn, chuyển tiền hoặc thay đổi dữ liệu, dùng cơ chế idempotency và quy tắc ứng dụng thích hợp; không tự động gửi lại vô hạn chỉ vì đã có token mới.

Lỗi 5xx, 429 hoặc mất kết nối cần cơ chế retry hữu hạn, có backoff và tôn trọng tín hiệu của dịch vụ khi phù hợp. Không biến mọi lỗi làm mới thành “hết phiên” hoặc mọi lỗi hết phiên thành “cứ retry”.

## 13. Cây chẩn đoán thực hành

| Câu hỏi | Nếu có | Nếu không |
|---|---|---|
| Request đến đúng realm/client và mã hóa đúng? | Tiếp tục phân tích vòng đời | Sửa request hoặc nguồn token |
| Lỗi là client authentication? | Kiểm tra cấu hình xác thực client | Tiếp tục phân loại grant |
| Phiên đã logout, bị thu hồi hoặc hết giới hạn? | Xử lý đăng nhập lại theo chính sách | Kiểm tra token và cạnh tranh |
| Có hai request dùng cùng thế hệ refresh token? | Kiểm tra xoay, điều phối và thứ tự ghi | Tìm nguồn token cũ hoặc điều kiện khác |
| Có response refresh thành công trước lỗi? | Đối chiếu token thế hệ mới và trạng thái đã lưu | Kiểm tra request đầu tiên thất bại |
| Cookie/kho phiên có trả lại đúng ngữ cảnh? | Tiếp tục theo dấu token | Sửa quản lý phiên hoặc tenant |
| Có timeout sau khi gửi request? | Xem xét kết quả không chắc chắn | Phân tích lỗi cụ thể được trả về |
| Chỉ lỗi khi chuyển instance/tab? | Kiểm tra chia sẻ trạng thái và khóa | Đối chiếu timeout và thay đổi gần nhất |

Khi chưa có bằng chứng, không tăng toàn bộ timeout của realm. Việc tăng thời hạn có thể làm triệu chứng ít xuất hiện hơn nhưng tăng cửa sổ lạm dụng và vẫn giữ nguyên lỗi quản lý token.

## 14. Ma trận kiểm thử

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Access token hết hạn, phiên còn hợp lệ | Refresh thành công, request được tiếp tục theo chính sách |
| Không hoạt động quá idle timeout | Client xử lý hết phiên rõ ràng, không retry vô hạn |
| Đạt giới hạn tuổi tối đa khi vẫn hoạt động | Không vượt chính sách bằng refresh liên tục |
| Logout hoặc thu hồi phiên | Refresh bị xử lý theo trạng thái server và client phản ứng đúng |
| Gửi refresh token của client khác | Bị từ chối, không tự đổi client để tiếp tục |
| Dùng lại token cũ khi xoay đang áp dụng | Hành vi khớp chính sách đã chọn |
| Nhiều API request cùng cần refresh | Được điều phối, không tạo bão refresh |
| Hai tab hoặc hai instance | Không ghi đè trạng thái mới bằng kết quả cũ |
| Một lỗi cũ đến sau một thành công mới | Không xóa nhầm thế hệ mới |
| Mất response hoặc lỗi lưu token mới | Phục hồi hữu hạn hoặc yêu cầu xác thực lại rõ ràng |
| Token endpoint tạm lỗi/giới hạn lưu lượng | Có backoff phù hợp, không coi ngay là token bị thu hồi |
| Offline token nếu nằm trong phạm vi | Vòng đời, thu hồi và lưu trữ được kiểm tra riêng |
| Tenant hoặc tài khoản thay đổi | Không trộn token, khóa hoặc kết quả giữa các ngữ cảnh |

Dùng thời gian và môi trường thử nghiệm phù hợp để tái hiện timeout. Không giảm thời hạn phiên toàn bộ sản xuất chỉ để kiểm thử nhanh.

## 15. Tình huống phân tích

Một ứng dụng có hai instance dùng chung kho phiên. Cấu hình server xoay refresh token. Sau khi access token hết hạn, người dùng mở một trang tạo nhiều request song song.

Log cho thấy:

```text
10:00:00 app-a đọc refresh_generation=12
10:00:00 app-b đọc refresh_generation=12
10:00:01 app-a refresh thành công, lưu generation=13
10:00:01 app-b refresh bị từ chối, xóa phiên người dùng
10:00:02 request tiếp theo bị chuyển đến trang đăng nhập
```

Hãy trả lời:

1. Vì sao không nên bắt đầu bằng việc tăng SSO Session Max?
2. Vì sao mutex trong `app-a` không đủ ngăn lỗi?
3. Cần kiểm tra điều kiện gì trước khi `app-b` xóa trạng thái?
4. Cách cập nhật có điều kiện theo thế hệ giúp ích thế nào?
5. Nếu app-a nhận response nhưng không ghi được kho phiên, kết quả có thể ra sao?
6. Kiểm thử nào chứng minh giải pháp hoạt động khi response đến đảo thứ tự?

Một phương án hợp lý là điều phối làm mới theo phiên/client trên phạm vi tất cả instance, đọc lại trạng thái sau khi có quyền làm mới và lưu kết quả với kiểm soát thế hệ. Khi lỗi cũ quay về, ứng dụng kiểm tra xem trạng thái đã tiến sang thế hệ mới chưa trước khi yêu cầu đăng nhập lại.

## 16. Nguyên tắc ghi nhớ

Refresh token chỉ còn hữu ích khi cả credential, client, phiên và chính sách sử dụng vẫn hợp lệ. Access token hết hạn, phiên hết hạn và token cũ bị dùng lại là những nguyên nhân khác nhau cần dấu vết khác nhau.

Hãy giữ một nguồn trạng thái nhất quán, cập nhật token mới đúng cách, điều phối các lần refresh và xử lý lỗi theo thế hệ. Khi không thể làm mới an toàn, kết thúc phục hồi có giới hạn và yêu cầu xác thực lại rõ ràng; không dùng retry hoặc kéo dài timeout để che lỗi quản lý phiên.