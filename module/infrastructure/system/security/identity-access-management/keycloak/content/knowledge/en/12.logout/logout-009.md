# Phiên ngoại tuyến và chính sách chấm dứt liên quan

Một người dùng có thể đăng xuất khỏi giao diện trong khi tác vụ sao lưu hoặc xuất báo cáo vẫn tiếp tục hoạt động thay mặt họ. Trong Keycloak, offline access phục vụ chính nhu cầu đó. Vì vậy, thiết kế “bấm đăng xuất là mọi tác vụ nền mất quyền ngay” sẽ không tự đúng nếu ứng dụng đã được cấp offline token.

Bài này giải thích vòng đời offline session, các điểm chấm dứt và cách phối hợp Keycloak với ứng dụng chạy nền. Nội dung áp dụng ở cấp giao thức và kiến trúc hệ thống, không phụ thuộc ngôn ngữ hay framework.

## 1. “Ngoại tuyến” là người dùng không hiện diện

OIDC định nghĩa `offline_access` là scope yêu cầu refresh token có thể dùng để lấy access token khi người dùng không hiện diện hoặc không còn đăng nhập. Cơ chế này vẫn cần kết nối đến token endpoint lúc lấy token mới. Xem [OpenID Connect Core, Offline Access](https://openid.net/specs/openid-connect-core-1_0.html#OfflineAccess).

Ví dụ phù hợp là người dùng cho phép một dịch vụ lấy dữ liệu và tạo báo cáo định kỳ. Sau khi họ đóng browser, dịch vụ giữ thông tin ủy quyền và tiếp tục xử lý theo phạm vi đã được cấp.

Offline access không có nghĩa:

- API có thể xác thực một yêu cầu mới mà không tuân theo chính sách của nó.
- Ứng dụng được mở rộng role hoặc phạm vi dữ liệu của người dùng.
- Offline token không thể hết hiệu lực hoặc bị thu hồi.
- Người dùng đã cấp quyền vô điều kiện cho mọi tác vụ trong tương lai.

Cần phân biệt ba đối tượng:

| Đối tượng | Chức năng |
|---|---|
| Access token | Mang quyền truy cập API trong thời gian và phạm vi được cấp |
| Offline token | Thông tin dùng trong refresh grant để xin access token mới |
| Offline session | Trạng thái phía Keycloak hỗ trợ và kiểm soát offline access |

Ứng dụng gửi access token đến API, không dùng offline token thay cho access token. Offline token thuộc đường cấp token và cần được giữ ở nơi kiểm soát thông tin ủy quyền dài hạn.

## 2. Quan hệ với phiên SSO thông thường

Keycloak cho phép offline token tiếp tục được dùng sau logout browser; vòng đời này không chịu `SSO Session Idle` và `SSO Session Max` như phiên online. Nó có các giới hạn offline riêng. Xem [Offline access trong hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_offline-access).

```mermaid
flowchart TD
    U[Người dùng cấp quyền] --> O[Phiên SSO online]
    U --> F[Offline access được cấp cho client]
    O --> L[Đăng xuất browser]
    F --> W[Worker lưu offline token an toàn]
    W --> T[Refresh tại Keycloak]
    T --> A[Access token mới]
    A --> P[API được phép truy cập]
    L -. không mặc nhiên kết thúc .-> F
    R[Thu hồi hoặc hết giới hạn offline] --> X[Không được cấp token mới]
    F --> R
```

Sơ đồ nhấn mạnh tính độc lập về mục đích. Khi đánh giá kết quả logout, luôn hỏi đang kiểm tra phiên online, offline grant hay access token đã phát hành.

Một ứng dụng có thể cần hai thao tác khác nhau:

```text
Đăng xuất giao diện:
  kết thúc việc sử dụng phiên tương tác

Ngắt kết nối tác vụ nền:
  dừng tác vụ và chấm dứt quyền offline tương ứng
```

Nếu sản phẩm cố ý gộp hai thao tác, phải triển khai và kiểm thử cả hai. Đổi nhãn nút đăng xuất không làm Keycloak tự thu hồi mọi quyền offline.

## 3. Cấp offline access là một quyết định ủy quyền

Một luồng xin quyền theo thiết kế có thể như sau:

1. Người dùng chọn bật tác vụ định kỳ với mục đích rõ ràng.
2. Client khởi tạo authorization request có scope phù hợp, trong đó có `openid offline_access` khi cần.
3. Keycloak kiểm tra cấu hình, quyền và chính sách áp dụng.
4. Sau luồng cấp quyền thành công, ứng dụng nhận thông tin token và lưu offline token bằng cơ chế bảo vệ thích hợp.
5. Ứng dụng tạo lịch chạy gắn với đúng người dùng, realm và client.

Trong Keycloak, việc cấp offline token còn liên quan realm role `offline_access` của người dùng, phạm vi role của client và client scope tương ứng. Không chỉ thêm một chuỗi scope vào URL rồi giả định đã được cấp. Xem [điều kiện offline access của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_offline-access).

OIDC có quy định riêng về việc lấy consent cho offline access, bao gồm các trường hợp có điều kiện xử lý khác. Không suy ra rằng một lần login thông thường là sự chấp thuận cho mọi xử lý nền; hãy kiểm tra chính sách cấp quyền và luồng consent thực tế. Tham khảo [quy định offline consent](https://openid.net/specs/openid-connect-core-1_0.html#OfflineAccess).

Không dùng offline token của một quản trị viên như thông tin xác thực chung cho toàn bộ hệ thống. Nếu tác vụ chạy với danh tính dịch vụ và không cần đại diện một người dùng, cần đánh giá mô hình service account phù hợp. Hai mô hình có chủ thể quyền và trách nhiệm thu hồi khác nhau.

## 4. Những giới hạn thời gian cần phân biệt

Các thiết lập chính có ý nghĩa sau:

| Thiết lập | Loại giới hạn |
|---|---|
| Offline Session Idle | Giới hạn thời gian không sử dụng offline session |
| Offline Session Max Limited | Bật áp dụng giới hạn tuổi tối đa |
| Offline Session Max | Tuổi tối đa khi giới hạn được bật |
| Client Offline Session Idle | Giới hạn idle ngắn hơn cho client cụ thể |
| Client Offline Session Max | Giới hạn tuổi tối đa của client, phụ thuộc việc bật giới hạn tại realm |

Refresh thành công duy trì hoạt động theo chính sách idle, nhưng không làm mất ý nghĩa của giới hạn tuổi tối đa. Thiết lập client không được dùng để suy luận rằng offline user session toàn cục đã thay đổi. Xem [Session and token timeouts](https://www.keycloak.org/docs/latest/server_admin/#_timeouts).

Không dùng các giá trị mặc định nhớ được từ một phiên bản khác để thiết kế lịch tác vụ. Hồ sơ triển khai cần ghi giá trị hiệu lực tại realm và các override của client.

### Ví dụ với một người dùng và một client

Giả sử đội vận hành cố ý chọn các giá trị minh họa sau:

```text
Idle offline tại realm:       7 ngày
Idle offline tại client:      2 ngày
Max offline tại realm:       30 ngày
Max offline tại client:      14 ngày
Giới hạn max tại realm:       bật
```

Nếu tác vụ refresh thành công mỗi 12 giờ, nó chưa chạm giới hạn idle 2 ngày nhưng vẫn cần được cấp quyền lại khi đến giới hạn tuổi tối đa hiệu lực. Một lần refresh gần ngày cuối không biến quyền 14 ngày thành quyền vô thời hạn.

Nếu tác vụ dừng sau ngày thứ tư và không còn refresh, giới hạn idle có thể kết thúc khả năng dùng offline token trước giới hạn tuổi tối đa. Chỉ nhìn thời điểm cấp ban đầu rồi cộng 14 ngày sẽ bỏ sót điều kiện này.

Đây là mô hình tư duy cho ví dụ đơn giản, không phải công thức tái hiện mọi chi tiết của server. Hệ thống nhiều client có các session và thời điểm hoạt động liên quan; kiểm tra giá trị thực tế và hành vi của phiên bản đang dùng. Khi thử sát biên thời gian, tính đến cơ chế đồng bộ và dung sai mà bản triển khai áp dụng.

### Hoạt động API không thay cho refresh

Một worker liên tục gọi API bằng access token đã có chưa chắc đang cập nhật thời điểm sử dụng offline session. Khi điều tra idle, cần ghi nhận lần refresh thành công, không chỉ lần xử lý công việc cuối cùng.

Ngược lại, một worker refresh định kỳ dù không có công việc có thể giữ quyền tồn tại lâu hơn ý định ban đầu. Chính sách nên mô tả vì sao cần duy trì quyền, thời điểm phải ngừng và khi nào yêu cầu người dùng cấp lại.

## 5. Không đồng nhất offline token với “token vĩnh viễn”

Một số tài liệu hoặc ứng dụng cũ dựa vào việc offline token không có `exp` hoặc response có `refresh_expires_in: 0`. Những dấu hiệu đó không chứng minh offline session không chịu idle, thu hồi hay giới hạn server.

Hướng dẫn nâng cấp Keycloak mô tả thay đổi để offline refresh token luôn có `exp` và thời hạn phản ánh giới hạn idle liên quan. Vì vậy, cách diễn giải claim và response cần gắn với phiên bản triển khai. Xem [Upgrading Guide, thay đổi thời hạn refresh token](https://www.keycloak.org/docs/latest/upgrading/).

Trong thiết kế client:

- Dùng metadata thời hạn để lên lịch hợp lý, nhưng vẫn xử lý việc server từ chối trước thời điểm dự tính.
- Không tự giải mã token rồi coi kết quả là nguồn quyết định duy nhất về quyền còn hiệu lực.
- Không hardcode rằng offline token luôn thiếu `exp`, luôn có `exp` ở mọi bản cũ hoặc luôn sống đủ một số ngày cố định.
- Phân biệt thông tin hết hạn của token đang giữ với tuổi tối đa của chuỗi ủy quyền đang được duy trì qua refresh.

Một token có thể còn thời hạn biểu diễn nhưng bị server từ chối vì quyền đã bị thu hồi. Ngược lại, một quyền offline còn được phép tồn tại không có nghĩa mọi bản token cũ đều được dùng lại sau rotation.

## 6. Refresh và rotation trong ứng dụng nền

Ứng dụng dùng offline token tại token endpoint theo refresh grant. Hình dạng request khái niệm:

```http
POST /realms/employees/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=report-worker&refresh_token=<offline-token-da-luu>
```

Client confidential còn phải dùng phương thức xác thực client đã cấu hình. Không đặt token hoặc client secret vào URL, log hay lịch sử lệnh. Các endpoint OIDC của Keycloak được mô tả trong [Securing applications with OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

Khi rotation có hiệu lực, ứng dụng cần cập nhật token mới theo response; không tiếp tục sử dụng bản đã bị vô hiệu hóa. Hãy phân biệt rotation với thu hồi toàn bộ quyền: thay một token sau mỗi refresh không nhất thiết kết thúc offline grant.

OAuth Security BCP phân tích nguy cơ refresh token bị đánh cắp và các biện pháp như rotation hoặc ràng buộc token với bên gửi theo khả năng hỗ trợ. Xem [RFC 9700, bảo vệ refresh token](https://datatracker.ietf.org/doc/html/rfc9700#section-4.14).

### Một lỗi kiến trúc thường gặp

```text
Worker A đọc token R1
Worker B đọc token R1
Worker A refresh thành công và lưu R2
Worker B vẫn gửi R1
```

Nếu chính sách không cho tái sử dụng R1, worker B thất bại. Tăng số lần retry bằng cùng R1 không sửa được nguyên nhân đồng thời.

Một thiết kế triển khai có thể quy định một chủ sở hữu refresh cho mỗi grant, dùng khóa hoặc cơ chế cập nhật có kiểm tra phiên bản. Bản ghi nên bao gồm realm/issuer, user, client, định danh grant và phiên bản lưu trữ, thay vì chỉ dùng email làm khóa.

Pseudocode minh họa:

```text
lấy quyền xử lý độc quyền cho grant
đọc token và phiên bản bản ghi hiện tại
nếu grant đã bị đánh dấu dừng: không refresh
thực hiện refresh với xác thực client phù hợp
nếu thành công:
    lưu token mới khi response có token thay thế
    cập nhật metadata thời hạn và phiên bản bản ghi
    chỉ phát token cho tác vụ vẫn còn được phép chạy
nếu lỗi cho thấy quyền không còn hợp lệ:
    đánh dấu cần cấp quyền lại
    dừng các tác vụ phụ thuộc grant
thả quyền xử lý
```

Nếu request timeout sau khi server có thể đã xử lý, ứng dụng chưa chắc biết token cũ còn dùng được. Cần có chiến lược phục hồi theo chính sách rotation thực tế, thay vì giả định refresh là một thao tác có thể retry vô hạn mà không đổi trạng thái.

## 7. Những sự kiện nào chấm dứt offline access?

Cần tách thao tác rõ ràng khỏi suy đoán theo tên nút:

| Sự kiện | Cách đánh giá |
|---|---|
| Logout browser thông thường | Không mặc định thu hồi offline access |
| Hết idle hoặc tuổi tối đa offline hiệu lực | Server có thể từ chối refresh theo chính sách |
| Người dùng thu hồi quyền của ứng dụng | Xác minh grant/session offline liên quan không còn refresh được |
| Quản trị viên thu hồi theo phạm vi | Kiểm tra đúng user, client, realm và loại session |
| Sign out all active sessions | Hành vi cần đối chiếu phiên bản; không gộp với logout browser |
| Đổi mật khẩu hoặc yếu tố xác thực | Kiểm tra lựa chọn đăng xuất thiết bị khác và hành vi phiên bản |
| Xóa token khỏi kho của ứng dụng | Chỉ chặn bản sao ứng dụng đã xóa, chưa chứng minh bản bị đánh cắp mất hiệu lực |
| Dừng scheduler | Ngừng chạy tác vụ, chưa chứng minh quyền ở Keycloak đã bị thu hồi |

Keycloak cho phép người dùng và quản trị viên xem hoặc thu hồi offline access qua các công cụ quản trị phù hợp. Vị trí giao diện và phạm vi hành động phải được xác minh trên bản đang triển khai; không lấy việc session online biến mất làm bằng chứng duy nhất.

### Những khác biệt theo phiên bản đáng chú ý

Release notes Keycloak ghi nhận thay đổi của hành động quản trị **Sign out all active sessions** để loại bỏ cả regular session và offline session. Đây là lý do cần kiểm thử chính hành động được dùng trong quy trình ứng phó, thay vì dựa vào tên gọi hoặc kinh nghiệm từ bản cũ. Xem [ghi chú phát hành Keycloak](https://www.keycloak.org/docs/26.5.7/release_notes/).

Hướng dẫn nâng cấp cũng mô tả thay đổi của lựa chọn **Sign out from other devices**: trạng thái chọn mặc định và việc bao phủ offline session thay đổi theo bản phát hành. Vì vậy “đã đổi mật khẩu” chưa phải mô tả đủ của một hành động thu hồi. Ghi rõ thao tác, lựa chọn, phiên bản và kết quả kiểm chứng. Xem [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/).

Không cần biến bài học thành danh sách nút theo từng phiên bản. Điều cần duy trì trong vận hành là bảng sự kiện–phạm vi–kết quả được kiểm thử trên đúng bản triển khai.

## 8. Thu hồi token, kết thúc session và thu hồi consent

Đây là những khái niệm liên quan nhưng không hoàn toàn đồng nhất:

| Khái niệm | Câu hỏi vận hành |
|---|---|
| Thu hồi một token | Token cụ thể còn được server chấp nhận không? |
| Kết thúc offline session | Các token phụ thuộc session đó còn refresh được không? |
| Thu hồi consent hoặc grant | Ứng dụng còn quyền offline đã được cấp không? |
| Áp dụng chính sách thu hồi diện rộng | Những user/client/session nào bị tác động? |

Keycloak có endpoint `/realms/{realm}/protocol/openid-connect/revoke`. Tài liệu nêu rằng khi thu hồi refresh token, consent của người dùng đối với client tương ứng cũng bị thu hồi. Vì vậy cần kiểm tra phạm vi tác động trước khi dùng như một thao tác “xóa một chuỗi token” đơn giản. Xem [Token Revocation endpoint của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers#_token_revocation_endpoint).

Theo RFC 7009, một request thu hồi có thể trả HTTP 200 cả khi token không hợp lệ hoặc đã bị thu hồi. Do đó, response 200 không phải bằng chứng có một token đang sống vừa được thu hồi trong đúng phạm vi mong muốn. Xem [OAuth 2.0 Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009#section-2.2).

Bằng chứng hữu ích hơn là thử refresh có kiểm soát bằng grant mục tiêu, quan sát kết quả quản trị và xác nhận các grant ngoài phạm vi vẫn hoạt động nếu chính sách yêu cầu giữ chúng.

Không tự động áp dụng chính sách thu hồi cả realm để xử lý một tác vụ cá nhân. Chọn phạm vi nhỏ nhất đáp ứng mục tiêu, đồng thời dùng quy trình có thể kiểm toán khi cần thu hồi diện rộng.

## 9. Logout thông báo qua backchannel và offline access

Đặc tả OIDC Back-Channel Logout phân biệt refresh token có `offline_access` với refresh token thông thường: offline access thường không bị thu hồi chỉ vì thông báo logout phiên online. Xem [Back-Channel Logout Actions](https://openid.net/specs/openid-connect-backchannel-1_0.html#BCLogoutActions).

Keycloak có thiết lập **Backchannel logout revoke offline sessions** liên quan sự kiện `revoke_offline_access`. Đây là phần mở rộng cần kiểm tra khả năng xử lý của hai phía; không giả định mọi RP hoặc IdP hiểu sự kiện đó. Mô tả thiết lập có trong [Logout settings của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Nếu kiến trúc có broker, phải làm rõ chiều truyền thông báo, issuer của token, client nhận và offline session thuộc hệ thống nào. Một thông báo logout phiên từ IdP ngoài không tự chứng minh tất cả quyền offline tại mọi tầng đã được thu hồi.

Chỉ bật một cờ cấu hình là chưa đủ để kết luận ứng dụng đã dừng xử lý. Cần kiểm chứng cả trạng thái tại Keycloak và cơ chế tiếp nhận, vô hiệu hóa hoặc dừng công việc ở ứng dụng liên quan.

## 10. Dừng tác vụ là một phần của chính sách chấm dứt

Giả sử người dùng chọn “Ngắt tác vụ báo cáo định kỳ”. Một quy trình ở cấp ứng dụng có thể gồm:

```mermaid
flowchart LR
    A[Nhận yêu cầu ngắt] --> B[Đánh dấu grant không còn được chạy]
    B --> C[Chặn lịch chạy mới và refresh mới]
    C --> D[Thu hồi offline access theo phạm vi]
    D --> E[Xác minh không cấp token mới]
    E --> F[Xử lý token và dữ liệu cục bộ theo chính sách]
    F --> G[Ghi nhận kết quả hoặc việc còn phải xử lý]
```

Đây là thiết kế quy trình, không phải thứ tự bắt buộc của giao thức Keycloak. Trong ứng phó sự cố, thao tác thu hồi trung tâm có thể cần được thực hiện ngay; ứng dụng vẫn phải giải quyết các tác vụ đang chạy và bản sao thông tin xác thực.

### Khoảng đua giữa refresh và thu hồi

Một worker có thể vừa nhận access token mới ngay trước thời điểm thu hồi. Nếu API chỉ kiểm tra JWT cục bộ, token đó có thể tiếp tục được chấp nhận đến hết hạn theo cơ chế của API.

Do đó có ít nhất ba thời điểm:

```text
T_stop_jobs:     không tạo tác vụ mới
T_stop_refresh:  không lấy thêm access token
T_stop_api:      API không còn chấp nhận quyền liên quan
```

Ba thời điểm không tự trùng nhau. Nếu nghiệp vụ yêu cầu dừng ngay, phải có cơ chế kiểm tra quyền và chặn tại điểm thực thi phù hợp, không chỉ trông chờ lần refresh tiếp theo.

Một cách thiết kế ứng dụng là gắn grant với trạng thái hoặc thế hệ ủy quyền. Worker kiểm tra thế hệ trước khi bắt đầu phần việc nhạy cảm và trước khi sử dụng kết quả refresh. Điều này giúp một response đến muộn không vô tình kích hoạt lại tác vụ đã bị người dùng ngắt.

### Đừng hoàn thành bằng cách chỉ xóa secret local

Xóa offline token khỏi database ứng dụng khiến ứng dụng mất bản đang giữ. Nếu trước đó token bị sao chép, bản sao không biến mất. Việc thu hồi cần được xử lý tại nơi cấp quyền, cùng với điều tra và dừng các đường sử dụng liên quan.

Ngược lại, khi Keycloak đã thu hồi, ứng dụng vẫn cần dọn thông tin không còn dùng và phản ánh trạng thái “cần cấp quyền lại” thay vì tiếp tục báo tác vụ đang hoạt động.

## 11. Lưu trữ và quan sát có chủ đích

Offline token có giá trị sử dụng dài hơn một phiên tương tác nên cần quản lý như thông tin xác thực nhạy cảm. Kho lưu trữ phải có kiểm soát truy cập, mã hóa phù hợp và khả năng kiểm toán; không phát token sang browser nếu tác vụ thực sự chạy ở backend và browser không cần sở hữu nó.

Bản ghi quản lý có thể lưu:

```text
issuer / realm
user ID ổn định trong phạm vi issuer
client ID
định danh grant hoặc tham chiếu secret
trạng thái chạy và thế hệ ủy quyền
thời điểm cấp, refresh thành công gần nhất
metadata hết hạn từ server
thời điểm và lý do ngừng hoặc thu hồi
```

Không ghi token thô vào log, metric, URL, trace hoặc ticket. Dùng correlation ID và tham chiếu kho secret để nối sự kiện.

Các tín hiệu vận hành hữu ích gồm số grant đang hoạt động, số refresh lỗi theo nhóm nguyên nhân, thời gian từ yêu cầu ngắt đến khi worker dừng và tỷ lệ tác vụ bị yêu cầu cấp quyền lại. Không dùng một metric chứa user ID hoặc token làm nhãn không giới hạn.

Lỗi mạng tạm thời và lỗi quyền không còn hợp lệ cần được xử lý khác nhau. Retry có backoff có thể phù hợp với lỗi tạm thời; `invalid_grant` cần được phân tích theo vòng đời và rotation, không tạo vòng lặp refresh vô hạn.

## 12. Chính sách mẫu cho tác vụ xuất báo cáo

Bảng dưới là ví dụ do đội thiết kế quyết định, không phải cấu hình mặc định Keycloak:

| Sự kiện | Chính sách sản phẩm |
|---|---|
| Người dùng logout giao diện | Báo cáo định kỳ tiếp tục nếu quyền offline còn hiệu lực |
| Người dùng chọn ngắt báo cáo | Dừng lịch, thu hồi grant liên quan, dọn thông tin đã lưu |
| Offline access hết idle hoặc max | Chuyển tác vụ sang cần cấp quyền lại |
| Người dùng đổi mật khẩu | Áp dụng quy trình đã quy định; không suy đoán phạm vi thu hồi |
| Tài khoản bị xử lý vì sự cố | Thu hồi theo quy trình trung tâm, chặn công việc và kiểm tra token còn hiệu lực |
| Thay đổi role hoặc phạm vi dữ liệu | Đánh giá lại quyền lúc thực thi; không coi offline access là quyền giữ nguyên mãi |
| Người dùng đăng nhập lại | Không tự bật lại tác vụ đã bị ngắt nếu chưa có hành động cấp quyền phù hợp |

Chính sách cần được thể hiện trên giao diện: người dùng thấy những tác vụ nào còn chạy sau logout và có cách ngắt chúng. Sự rõ ràng này tránh việc một tính năng offline hợp lệ bị hiểu là logout thất bại.

## 13. Kiểm thử chính sách chấm dứt

Dùng client và người dùng kiểm thử riêng; có thể rút ngắn timeout trong môi trường thử nghiệm để quan sát vòng đời. Không thay timeout production chỉ để làm bài kiểm tra nhanh.

### Bộ ca tối thiểu

| Ca | Kết quả cần xác nhận |
|---|---|
| Cấp offline access hợp lệ | Nhận đúng loại quyền và metadata, ứng dụng lưu an toàn |
| Logout browser thông thường | Kết quả online và offline đúng chính sách đã công bố |
| Không refresh quá idle | Refresh bị từ chối theo cấu hình hiệu lực |
| Refresh đều nhưng chạm max | Hoạt động không kéo dài vượt giới hạn tuổi tối đa |
| Thu hồi grant mục tiêu | Refresh mục tiêu không thành công; phạm vi khác đúng kỳ vọng |
| Rotation và hai worker cùng chạy | Không dùng token cũ ngoài chính sách, không mất bản mới |
| Timeout sau request refresh | Có chiến lược phục hồi, không retry mù vô hạn |
| Thu hồi trong khi worker refresh | Response đến muộn không bật lại grant đã ngừng |
| Access token cấp trước thu hồi | API thể hiện đúng giới hạn thời gian chặn đã cam kết |
| Hành động quản trị diện rộng | Bao phủ offline session đúng phiên bản và quy trình |

Với mỗi ca, ghi rõ phiên bản Keycloak, thiết lập realm/client, thời điểm, đối tượng grant và hai kết quả độc lập: token endpoint còn cấp token mới không, và tác vụ/API còn được thực thi không.

Không kết luận thu hồi thất bại chỉ vì một bản ghi lịch sử vẫn hiển thị. Cũng không kết luận đã thu hồi chỉ vì bảng session online trống. Kết hợp trạng thái quản trị, thử refresh có kiểm soát và hành vi ứng dụng.

## 14. Bài tập tình huống

Dịch vụ báo cáo giữ offline token và refresh mỗi giờ. Người dùng logout khỏi browser lúc 17:00. Báo cáo 18:00 vẫn được tạo. Đội vận hành cho rằng Keycloak bỏ qua logout và đề nghị giảm SSO Session Max xuống 5 phút.

Hãy xác định vấn đề trong suy luận này và đề xuất tiêu chí xử lý phù hợp.

Một lời giải hợp lý là offline access được thiết kế để tồn tại độc lập với logout browser thông thường; giảm giới hạn phiên online không trực tiếp giải quyết quyền offline. Trước tiên cần xác định báo cáo có được phép tiếp tục sau logout hay không. Nếu không, thao tác sản phẩm phải dừng tác vụ và thu hồi quyền offline đúng phạm vi, rồi kiểm chứng refresh bị từ chối.

Nếu yêu cầu là “không xử lý dữ liệu sau 17:00”, còn phải xử lý worker đang chạy và access token đã phát hành trước lúc thu hồi. Chỉ thay một timeout hoặc chỉ xóa token trong kho ứng dụng không đủ chứng minh yêu cầu đó đã được đáp ứng.