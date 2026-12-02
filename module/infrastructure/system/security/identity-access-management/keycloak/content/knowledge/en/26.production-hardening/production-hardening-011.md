# Tắt khả năng hoặc luồng không dùng

Một Keycloak production chỉ nên cung cấp những khả năng mà hệ thống thực sự cần, với chủ sở hữu và phạm vi sử dụng rõ ràng. Mỗi grant, client, identity provider hoặc phần mở rộng được bật đều có thể tạo thêm đường xác thực, quyền truy cập, dependency và công việc vận hành.

Tắt khả năng không dùng là quá trình thu hẹp có chứng cứ. Cần biết khả năng phục vụ ai, nằm ở tầng nào, còn token/phiên hay dữ liệu phụ thuộc không và làm thế nào để kiểm tra sau khi tắt. Tắt ngẫu nhiên các tùy chọn hoặc xóa client mặc định có thể gây gián đoạn mà không giảm được đúng rủi ro.

Bài học thuộc chương **Bảo vệ sản xuất**, áp dụng cho Keycloak làm nền tảng danh tính chung cho web, ứng dụng di động, API, dịch vụ nền và tích hợp OIDC/SAML, không phụ thuộc ngôn ngữ hoặc framework.

## 1. “Khả năng không dùng” phải được xác định bằng gì?

Một khả năng có thể ít xuất hiện trong log nhưng vẫn cần cho job cuối tháng, hệ thống dự phòng hoặc luồng khôi phục tài khoản. Ngược lại, một tính năng từng được dùng có thể đã hết nhu cầu từ lâu nhưng vẫn giữ credential và quyền.

Nên xác định trạng thái qua ít nhất ba nguồn:

1. **Thiết kế và chủ sở hữu:** ai cần chức năng, lý do và môi trường nào sử dụng.
2. **Cấu hình thực tế:** client/realm/feature/provider nào cho phép chức năng đó.
3. **Bằng chứng vận hành:** request, sự kiện, job và kiểm thử đại diện cho việc sử dụng.

Không coi thiếu sự kiện trong một khoảng thời gian ngắn là bằng chứng duy nhất để xóa. Cũng không giữ một khả năng vô thời hạn chỉ vì “có thể sau này cần”. Nếu không có chủ sở hữu, phải đưa nó vào quy trình xác minh và xử lý rõ ràng.

### Một bản kê tối thiểu

| Khả năng | Phạm vi | Chủ sở hữu | Nhu cầu hiện tại | Bằng chứng | Quyết định |
|---|---|---|---|---|---|
| Authorization code | Client web | Đội ứng dụng | Đăng nhập người dùng | Flow và lưu lượng hợp lệ | Giữ |
| Direct access grants | Client web | Đội ứng dụng | Không có | Không có thành phần hợp lệ sử dụng | Tắt sau kiểm thử |
| Service account | Client đồng bộ | Đội tích hợp | Đồng bộ nền | Job định kỳ | Giữ, giới hạn quyền |
| Social identity provider cũ | Realm | Chưa rõ | Cần xác minh | Có tài khoản liên kết lịch sử | Điều tra trước khi tắt |
| Provider tùy chỉnh thử nghiệm | Server | Đội nền tảng | Đã kết thúc thử | Không còn dependency | Gỡ theo quy trình |

## 2. Phân biệt các tầng kiểm soát

Một khả năng có thể được mở ở nhiều tầng. Tắt đúng tầng giúp thay đổi có phạm vi rõ ràng.

| Tầng | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Build/server feature | Một tính năng tùy chọn hoặc thử nghiệm | Server có cần cung cấp khả năng này không? |
| Realm | Tự đăng ký, remember me, identity provider, authentication flow | Realm này có cần hành vi đó không? |
| Client | Standard flow, implicit, direct access grants, service account | Client này được phép dùng grant/flow nào? |
| Quyền và scope | Role service account, offline access, quyền exchange | Chủ thể được làm gì sau khi xác thực? |
| Proxy/mạng | Đường admin, listener vận hành, egress tới provider | Ai được tiếp cận điểm phục vụ? |
| Phần mở rộng và artifact | Custom provider, theme, dependency | Mã nào thực sự được triển khai/chạy? |
| Vòng đời | Client đã nghỉ, secret cũ, session cũ | Những dấu vết còn lại đã được thu hồi chưa? |

Một feature được tắt ở phạm vi server có thể ảnh hưởng nhiều realm. Một grant tắt ở client chỉ thu hẹp khả năng của client đó. Cần chọn phạm vi nhỏ nhất phù hợp với mục tiêu, đồng thời kiểm tra không còn một cấu hình khác mở lại cùng đường truy cập.

## 3. Tối thiểu hóa grant và flow của OIDC client

### 3.1. Standard flow / authorization code

Ứng dụng có đăng nhập tương tác thường cần authorization code flow theo kiến trúc được chọn. Khi flow này cần, giữ nó và áp dụng các ràng buộc phù hợp như redirect URI hẹp, kiểm tra giao dịch và PKCE theo loại client/khả năng hỗ trợ.

Một client chỉ dùng `client_credentials` cho tác vụ nền có thể không cần standard flow. Tắt flow không dùng giúp tránh việc một client có mục đích máy-máy lại trở thành một đường đăng nhập tương tác ngoài thiết kế.

Không suy rằng tắt standard flow tự thu hồi mọi token hoặc session đã tạo trước đó. Phải xử lý vòng đời hiện có theo mục tiêu thay đổi.

### 3.2. Implicit flow

Nếu ứng dụng không sử dụng implicit flow, không bật nó để phòng tương thích. Với thiết kế mới, ưu tiên flow phù hợp với yêu cầu bảo mật hiện hành, thường là authorization code với PKCE cho các trường hợp tương ứng.

Nếu còn tích hợp legacy, phải xác định rõ bên sử dụng, rủi ro và kế hoạch chuyển đổi. Việc một nút cấu hình tồn tại không phải lý do giữ nó ở trạng thái bật cho mọi client.

### 3.3. Direct access grants

Direct access grants thường liên quan tới việc ứng dụng gửi credential người dùng trực tiếp tới token endpoint theo kiểu password grant được hỗ trợ. Cách này tạo quan hệ đặc biệt: ứng dụng nhận mật khẩu người dùng và có thể không tương thích với những bước xác thực tương tác như mong muốn.

Nếu không có yêu cầu đã được đánh giá, tắt khả năng này ở client. Đừng bật chỉ để một script thử đăng nhập thuận tiện hoặc để kiểm thử token mà không muốn mở trình duyệt.

Với tích hợp đang dùng, cần kế hoạch thay thế phù hợp. Không chuyển tác vụ máy-máy sang dùng tài khoản người thật và password grant khi service account là mô hình phù hợp hơn.

### 3.4. Service account / client credentials

Chỉ bật service account khi client cần danh tính máy-máy. Service account có credential và quyền riêng; nếu nó không phục vụ nhu cầu nào, credential và role đi kèm là tài sản không cần giữ.

Khi giữ service account:

- Chỉ cấp role và scope cần thiết.
- Kiểm tra các role tổng hợp và role mặc định có làm mở rộng quyền không.
- Quản lý credential và rotation theo đúng chủ sở hữu.
- Không dùng cùng client/secret cho nhiều dịch vụ không cùng ranh giới tin cậy.

Tắt service account không thay thế việc rà soát token đã cấp hoặc credential còn lưu ở hệ thống sử dụng.

### 3.5. Device flow, CIBA và những grant khác

Chỉ bật các flow đặc thù khi có thiết bị/ứng dụng và quy trình vận hành tương ứng. Tùy phiên bản, một số khả năng còn phụ thuộc feature hoặc cấu hình bổ sung.

Một flow cho thiết bị không có trình duyệt không nên được bật cho client web chỉ vì có thể cần trong tương lai. Mỗi đường xác thực cần được kiểm thử cả hành vi cấp quyền, hết hạn, từ chối và xử lý lạm dụng.

### 3.6. Token exchange và các đường ủy quyền

Nếu cấu hình/phiên bản hỗ trợ token exchange hoặc chức năng ủy quyền liên quan, cần giới hạn đúng client, đối tượng, audience và quyền được phép. Một client không có nhu cầu đổi token không nên có thêm quyền này.

Không giả định mọi biến thể exchange, impersonation hoặc delegation có cùng cách cấp quyền. Kiểm tra mô hình đang dùng và không giữ quyền quản trị rộng chỉ để một tích hợp exchange hoạt động.

## 4. Ví dụ cấu hình tối thiểu theo mục đích client

Bảng sau là ý định thiết kế, không phải file import hoặc quy tắc cho mọi built-in client:

| Khả năng | Web có backend OIDC | Ứng dụng trình duyệt public | Dịch vụ đồng bộ máy-máy |
|---|---|---|---|
| Authorization code | Cần theo thiết kế | Cần theo thiết kế | Thường không cần |
| PKCE | Áp dụng theo thiết kế/khả năng | Cần theo mô hình được chọn | Không phải cơ chế của client credentials |
| Implicit | Tắt nếu không có tích hợp hợp lệ | Tắt nếu không có tích hợp hợp lệ | Tắt |
| Direct access grants | Tắt nếu không có yêu cầu riêng | Tắt nếu không có yêu cầu riêng | Tắt |
| Service account | Tắt nếu không có tác vụ máy-máy | Không dùng secret nhúng để giả làm confidential client | Bật với quyền tối thiểu |
| Client authentication | Có, theo phương thức bảo vệ credential | Public client không thể giữ secret nhúng an toàn | Có, theo phương thức được chọn |
| Offline access | Chỉ cấp khi có nhu cầu đã đánh giá | Chỉ cấp khi có nhu cầu đã đánh giá | Không thêm chỉ để kéo dài access token |
| Device flow / flow đặc thù | Tắt nếu không dùng | Tắt nếu không dùng | Chỉ bật khi đúng mô hình thiết bị/tích hợp |

Một client public không có secret không phải là “tắt xác thực để giảm bề mặt”. Đó là loại client với những ràng buộc giao thức phù hợp. Không tắt client authentication của một confidential client để xử lý lỗi secret.

Nếu một client có cả web login và tác vụ đồng bộ, cân nhắc tách danh tính client để quyền, credential, flow và vòng đời dễ quản lý hơn.

## 5. Tắt flow không đồng nghĩa với chặn cả token endpoint

Nhiều grant dùng chung token endpoint. Nếu hệ thống còn cần đổi authorization code, refresh hoặc client credentials, chặn toàn bộ token endpoint tại proxy có thể làm hỏng các flow hợp lệ.

```mermaid
flowchart LR
    CODE[Đổi authorization code] --> TOKEN[Token endpoint]
    REFRESH[Refresh token] --> TOKEN
    MACHINE[Client credentials] --> TOKEN
    UNUSED[Grant không được phép] --> POLICY[Chính sách client / grant]
    POLICY -->|Từ chối| DENY[Không cấp token]
    TOKEN --> CHECK[Kiểm tra client, grant và quyền]
```

Tương tự, chỉ dựa vào WAF để chặn một chuỗi `grant_type` chưa đủ thay thế cấu hình Keycloak. Backend có thể được gọi qua đường khác hoặc request có cách biểu diễn khác mà tầng lọc xử lý không đồng nhất.

Dùng kiểm soát client/realm được hỗ trợ để tắt khả năng. Proxy/mạng bổ sung giới hạn đường truy cập theo kiến trúc, không thay thế quyết định giao thức của máy chủ danh tính.

## 6. Tối thiểu hóa khả năng ở realm

### Tự đăng ký tài khoản

Nếu tài khoản được cấp từ quy trình nội bộ hoặc nguồn danh tính đã xác định, realm có thể không cần tự đăng ký công khai. Tắt khả năng không dùng giúp giảm luồng tạo tài khoản ngoài quy trình.

Nếu cần tự đăng ký, thiết kế các bước xác minh, giới hạn lạm dụng và quản lý vòng đời phù hợp. Không tắt chỉ để tránh phải đánh giá một yêu cầu kinh doanh có thật.

### Remember me

Tính năng ghi nhớ đăng nhập ảnh hưởng thời gian và cách duy trì phiên theo cấu hình. Chỉ giữ khi phù hợp với đối tượng, thiết bị và rủi ro.

Tắt remember me không thay thế việc cấu hình idle/max session hoặc xử lý phiên đã tồn tại. Cần kiểm thử tác động tới người dùng và các policy phiên liên quan.

### Reset mật khẩu và khôi phục tài khoản

Nếu người dùng quản lý mật khẩu ở một hệ thống ngoài hoặc realm không hỗ trợ kiểu tài khoản đó, luồng reset local có thể không cần. Tuy nhiên, khôi phục tài khoản thường là nhu cầu quan trọng; cần có phương án thay thế rõ ràng trước khi tắt.

Không biến nguyên tắc tối thiểu hóa thành việc bỏ mọi cơ chế khôi phục, khiến người dùng phụ thuộc vào thao tác quản trị đặc quyền không được kiểm soát.

### Identity provider và user federation

Loại bỏ hoặc vô hiệu provider không còn cần có thể giảm quan hệ tin cậy và credential phụ thuộc. Trước khi làm, kiểm tra:

- Người dùng nào chỉ đăng nhập được qua provider đó.
- Tài khoản đã liên kết có phương thức đăng nhập/khôi phục phù hợp không.
- First login/broker flow và chính sách liên kết tài khoản có phụ thuộc không.
- Dữ liệu đã import, cache hoặc credential local có thể ảnh hưởng hành vi sau khi tắt không.
- Secret của provider và quyền tại hệ thống ngoài đã được thu hồi chưa.

Vô hiệu provider không mặc nhiên xóa mọi tài khoản đã nhập hoặc mọi phiên đã được tạo từ provider. Phải xác minh hành vi theo cấu hình đang chạy.

### Authentication flow tùy chỉnh

Chỉ giữ các flow và execution đang có mục đích rõ ràng. Một flow không được gắn vào luồng chính vẫn có thể tồn tại trong cấu hình để phục vụ client override hoặc quy trình đặc thù.

Trước khi xóa, tìm mọi liên kết sử dụng trong phạm vi cấu hình được quản lý. Khi thay flow, kiểm thử MFA, required actions, identity brokering, re-authentication và cách xử lý lỗi; không chỉ thử một lần nhập mật khẩu thành công.

## 7. Client, scope và quyền không còn sử dụng

### Client đã nghỉ

Một client không còn ứng dụng sử dụng nhưng còn bật vẫn có thể giữ secret, service account, redirect URI và quyền. Cần có quy trình ngừng hoạt động:

1. Xác nhận với chủ sở hữu và kiểm tra các workload ít chạy.
2. Vô hiệu client theo kế hoạch nếu phù hợp.
3. Xử lý token/session, credential và quyền liên quan theo mục tiêu.
4. Theo dõi tác động trong khoảng đã chọn.
5. Xóa hoặc lưu cấu hình không chứa bí mật theo chính sách khi đủ điều kiện.

Vô hiệu trước khi xóa có thể giúp phát hiện dependency bị bỏ sót, nhưng không nên trở thành trạng thái tạm kéo dài vô hạn.

### Client scope và mapper

Một scope/mapper không cần thiết có thể làm token chứa thêm claim hoặc quyền ngoài nhu cầu. Rà soát cả default và optional scopes, cùng những role làm ảnh hưởng nội dung token.

Loại bỏ claim nhạy cảm không cần thiết giúp giảm dữ liệu được phân phối. Tuy nhiên, scope/mapper cũng có thể phục vụ ứng dụng khác đang dùng chung; cần đánh giá phạm vi trước khi chỉnh.

### Offline access

Offline access là một khả năng riêng cần có lý do. Nếu không còn nhu cầu, xử lý quyền/scope cho việc cấp mới và các offline session/token đã tồn tại theo chính sách.

Chỉ bỏ một scope khỏi cấu hình không đủ để kết luận mọi offline token trước đó không còn dùng được. Cần kiểm thử refresh và trạng thái phiên tương ứng.

### Built-in client và role

Những client hoặc role như thành phần tài khoản, quản trị, broker hoặc automation mặc định có thể có vai trò nội bộ. Không xóa chỉ vì tên không giống ứng dụng nghiệp vụ.

Cần biết chức năng, dependency và phương thức hardening được hỗ trợ. Hạn chế đường quản trị, quyền hoặc flow phù hợp thường có ý nghĩa hơn việc xóa thành phần khi chưa hiểu nó.

## 8. Feature server và phần mở rộng

### Tính năng tùy chọn/thử nghiệm

Tránh bật hàng loạt feature chỉ để một lần thử nghiệm thành công rồi để nguyên sang production. Mỗi feature được bật cần phiên bản hỗ trợ, chủ sở hữu, lý do và quy trình cập nhật.

Một số feature có thể được chọn tại bước build hoặc yêu cầu rebuild/redeploy thay vì chỉ đổi cấu hình runtime. Kiểm tra cách áp dụng của phiên bản đang vận hành và xác nhận artifact cuối cùng có đúng tập tính năng.

Không áp dụng một danh sách feature name lấy từ phiên bản khác mà không xác minh. Việc tùy chọn bị bỏ qua, đổi tên hoặc không còn được hỗ trợ có thể khiến ý định tắt không được thực hiện như mong muốn.

### Custom provider và dependency

Gỡ extension không dùng giúp giảm mã được triển khai và phần cần cập nhật bảo mật. Trước khi gỡ, kiểm tra cấu hình realm/client có tham chiếu không và các migration cần thực hiện.

Chỉ xóa một cấu hình khỏi giao diện không chắc đã loại artifact khỏi image. Ngược lại, xóa artifact trước khi chuyển cấu hình có thể làm hệ thống không khởi động hoặc flow thất bại.

### Theme

Theme cũ, thư viện frontend không cần thiết và tài nguyên bên thứ ba làm tăng công việc bảo trì. Giữ tập theme thực sự dùng và có quy trình kiểm thử sau cập nhật.

Không dùng việc ẩn nút trên giao diện để thay thế tắt capability phía máy chủ. Người gọi vẫn có thể gửi request trực tiếp tới endpoint nếu chức năng còn được cho phép.

## 9. Những thứ không nên tắt chỉ vì ít người nhìn thấy

Tối thiểu hóa chức năng không có nghĩa tắt các lớp bảo vệ hoặc quan sát cần thiết.

| Thành phần | Cách xử lý phù hợp |
|---|---|
| Audit/sự kiện quản trị | Giữ mức quan sát cần thiết, giới hạn dữ liệu nhạy cảm và retention |
| Brute-force protection và kiểm soát lạm dụng | Cấu hình theo mô hình/rủi ro, không tắt để tránh xử lý cảnh báo |
| Health/readiness | Bảo vệ đường truy cập, dùng cho điều phối và phục hồi đúng mục đích |
| Metrics | Giới hạn nguồn truy cập và dữ liệu được xuất bản |
| MFA/xác thực lại | Giữ theo yêu cầu đặc quyền và tác vụ nhạy cảm |
| Kiểm tra TLS, issuer, audience | Sửa nguyên nhân lỗi thay vì vô hiệu kiểm tra |
| CSP, CSRF và ràng buộc flow | Không loại bỏ chỉ để theme hoặc tích hợp lỗi hoạt động lại |

Một endpoint cần cho monitoring có thể không nên công khai, nhưng đó là vấn đề hạn chế đường truy cập. Tắt hoàn toàn nó có thể làm mất tín hiệu vận hành mà không giải quyết đúng kiến trúc.

## 10. Tắt khả năng cấp mới và xử lý tài sản đã tồn tại

Mỗi thay đổi cần trả lời hai câu hỏi riêng:

1. Sau thay đổi, có còn tạo được token, phiên, tài khoản hoặc credential theo đường đó không?
2. Những tài sản được tạo trước thay đổi còn tác dụng gì?

Ví dụ:

| Thay đổi | Phần cấp mới | Phần tồn tại cần đánh giá |
|---|---|---|
| Tắt một grant | Không tiếp tục nhận grant theo cấu hình | Access token, refresh token và session đã cấp |
| Tắt provider liên kết | Không tiếp tục đăng nhập qua provider theo trạng thái mới | Phiên đã có, tài khoản đã import/liên kết |
| Gỡ offline access | Hạn chế việc cấp offline access mới | Offline session và token đã tạo |
| Vô hiệu service account/client | Chặn hoạt động theo hành vi được hỗ trợ | Token còn được API xác thực cục bộ chấp nhận |
| Thu hồi quyền | Token mới có thể phản ánh quyền mới | Token cũ còn mang claim/quyền cũ nếu bên nhận không có kiểm tra bổ sung |

Một API chỉ xác thực JWT cục bộ có thể không biết một thay đổi quản trị vừa xảy ra tại Keycloak. Không báo “đã chặn mọi truy cập” chỉ vì đã tắt nút cấu hình.

Trong sự cố, có thể cần xử lý phiên, credential, lòng tin hoặc chính sách tại API song song. Phạm vi phụ thuộc loại rủi ro thực tế.

## 11. Quy trình thay đổi có kiểm soát

### Bước 1: Chốt phạm vi và chủ sở hữu

Mô tả chính xác capability nào cần tắt, realm/client nào bị ảnh hưởng và lý do. Tránh một yêu cầu mơ hồ như “disable những gì không an toàn” mà không có tiêu chí đánh giá.

### Bước 2: Xác minh dependency

Đối chiếu tài liệu thiết kế, cấu hình ứng dụng, job và bằng chứng vận hành. Bao phủ luồng ít chạy, failover và khôi phục tài khoản phù hợp.

### Bước 3: Chọn tầng thực thi

Dùng cấu hình client/realm/feature được hỗ trợ. Nếu thêm proxy hoặc network rule, ghi rõ đó là lớp bổ sung và kiểm tra backend không có đường bypass.

### Bước 4: Chuẩn bị phương án khôi phục

Lưu cấu hình cần thiết trong hệ thống quản lý thay đổi phù hợp, không đưa secret vào ticket hoặc Git. Biết rõ điều gì có thể bật lại và điều gì đã bị xóa/thu hồi không nên phục hồi tùy tiện.

Nếu khả năng bị tắt vì credential hoặc provider bị lộ, rollback không được đơn giản khôi phục lại đường đã bị khai thác.

### Bước 5: Kiểm thử trước khi áp dụng rộng

Kiểm tra cả flow bị tắt và các flow cần giữ. Với thay đổi server feature hoặc extension, kiểm tra build, startup, các replica và việc khôi phục/failover theo phạm vi.

### Bước 6: Triển khai và quan sát

Áp dụng theo phạm vi phù hợp, theo dõi lỗi và xác nhận cấu hình hiệu lực. Thay đổi một replica trong khi replica khác còn cấu hình cũ có thể tạo hành vi không ổn định.

### Bước 7: Dọn credential và cấu hình phụ thuộc

Sau khi đủ tiêu chí, thu hồi credential không còn cần, dọn pipeline/secret reference cũ và cập nhật bản kê. Đừng chỉ tắt capability rồi để credential toàn quyền trong nhiều kho lưu trữ.

## 12. Ma trận kiểm thử

| Nhóm | Phép thử | Kết quả mong đợi |
|---|---|---|
| Grant bị tắt | Request đúng cú pháp, đúng client nhưng dùng grant không được phép | Bị từ chối vì chính sách tương ứng |
| Grant giữ lại | Request hợp lệ theo flow cần thiết | Thành công với quyền đúng |
| Đăng nhập web | Login, MFA, required actions, callback | Không bị thay đổi ngoài phạm vi |
| Máy-máy | Job xin token mới và gọi API | Hoạt động với service account cần giữ |
| Token cache | Buộc thực hiện token request mới | Không chỉ quan sát access token cũ còn dùng được |
| Federation | Tài khoản có/không có phương thức đăng nhập thay thế | Hành vi đúng kế hoạch khi provider bị tắt |
| Offline access | Kiểm tra cả cấp mới và token/session cũ | Đạt mục tiêu thu hồi đã chọn |
| Admin | Console và automation quản trị hợp lệ | Không bị gỡ nhầm dependency |
| Cụm | Request qua các replica/vùng | Cùng chính sách hiệu lực |
| Phục hồi | Cấu hình dự phòng/backup được áp dụng lại | Không tự bật lại khả năng đã loại bỏ |

Không dùng một request sai mật khẩu hoặc sai cú pháp để chứng minh grant đã bị tắt. Nó có thể bị từ chối trước khi tới kiểm tra mà bạn cần xác nhận.

Tương tự, một trang không còn hiển thị nút không chứng minh endpoint phía sau đã bị vô hiệu. Kiểm thử phải quan sát quyết định của máy chủ và trạng thái tài nguyên.

## 13. Ví dụ thu hẹp một realm học tập

Một realm có ba nhóm tích hợp:

- Cổng học tập dùng authorization code.
- Dịch vụ đồng bộ điểm dùng client credentials.
- Một công cụ cũ dùng password grant nhưng đã được thay thế.

Kết quả rà soát:

| Thành phần | Phát hiện | Thay đổi |
|---|---|---|
| Client cổng học tập | Implicit và direct access grants đang bật nhưng ứng dụng không dùng | Tắt hai khả năng, kiểm thử login/MFA/refresh/logout cần thiết |
| Client đồng bộ điểm | Có standard flow dù chỉ dùng service account | Tắt standard flow, giữ service account với role được thu hẹp |
| Client công cụ cũ | Không còn chủ sở hữu sử dụng; secret vẫn có trong pipeline cũ | Vô hiệu theo kế hoạch, thu hồi/dọn credential và xử lý token/phiên liên quan |
| Social provider thử nghiệm | Có tài khoản từng liên kết | Xác minh phương thức thay thế và phiên trước khi loại bỏ |
| Feature thử nghiệm | Chỉ được dùng ở một lần demo | Gỡ khỏi cấu hình/artifact sau kiểm thử build và startup |

Sau triển khai, nhóm buộc các workload xin token mới. Nếu chỉ quan sát API còn trả thành công, một worker vẫn có thể đang dùng token cache và che giấu việc flow cần thiết đã bị tắt nhầm.

Bản cấu hình chuẩn và quy trình restore cũng được cập nhật. Nếu không, một lần tái tạo môi trường từ template cũ có thể bật lại các grant vừa loại bỏ.

## 14. Duy trì trạng thái tối thiểu theo thời gian

Tập khả năng cần dùng thay đổi cùng sản phẩm. Thiết kế một số điểm kiểm tra thường xuyên:

- Khi tạo client: chọn flow theo mục đích, không bật tất cả.
- Khi cấp quyền: xác định role/scope cần thiết và chủ sở hữu.
- Khi ngừng ứng dụng: vô hiệu/xóa client, credential, URL và dependency theo quy trình.
- Khi cập nhật Keycloak: rà soát feature, mặc định và phần mở rộng liên quan.
- Khi restore/failover: áp dụng lại những thay đổi tắt/thu hồi mới hơn bản sao.
- Khi có sự cố: đánh giá những đường thay thế mà kẻ tấn công có thể dùng.

Có thể kiểm tra cấu hình theo chính sách để phát hiện drift, chẳng hạn client production bất ngờ bật direct access grants hoặc service account không có chủ sở hữu. Cơ chế kiểm tra phải dựa trên ý định đã xác định của từng nhóm client, tránh quy tắc chung làm sai chức năng hợp lệ.

Không đưa secret vào output của công cụ so sánh cấu hình. Reviewer cần biết trạng thái và quyền, không cần thấy giá trị credential để quyết định một grant có cần thiết hay không.

## 15. Tiêu chí hoàn thành

Việc tắt khả năng hoặc luồng không dùng được xem là hoàn tất khi:

- Có bản kê nhu cầu và chủ sở hữu cho tập khả năng còn giữ.
- Những grant, client, provider và extension không cần đã được xử lý ở đúng tầng.
- Flow bị tắt thực sự bị máy chủ từ chối, không chỉ bị ẩn trên giao diện.
- Flow hợp lệ, job ít chạy và đường quản trị cần thiết vẫn hoạt động.
- Token, session, credential và quyền tồn tại trước thay đổi đã được đánh giá.
- Các replica, template triển khai và quy trình phục hồi giữ cùng ý định cấu hình.
- Audit, giám sát và các lớp bảo vệ cần thiết vẫn được duy trì.

Mục tiêu là một hệ thống có ít đường truy cập và quyền không cần thiết, trong khi mỗi khả năng được giữ đều có lý do, được kiểm thử và có người chịu trách nhiệm cho vòng đời của nó.