# Khóa realm, chính sách thời gian và các cấu hình dùng chung

Một realm không chỉ chứa user và client. Nó còn giữ các cấu hình mà nhiều ứng dụng cùng phụ thuộc: khóa dùng trong giao thức, tuổi thọ token, giới hạn phiên, thời hạn hành động tài khoản và các chính sách đăng nhập. Một thay đổi ở đây có thể tác động đồng thời đến nhiều luồng dù chỉ được thực hiện tại một màn hình quản trị.

Bài học tập trung vào khóa mật mã của realm và các nhóm thời hạn cần phân biệt. Đồng thời, bài giải thích cách quản lý cấu hình chung có kiểm soát để ứng dụng web, di động, API và hệ thống liên kết danh tính sử dụng Keycloak nhất quán.

## 1. Realm là nơi tập trung một hợp đồng danh tính

Các client trong cùng realm có thể cùng tin một issuer, dùng chung chính sách SSO và nhận token theo cấu hình của realm. Resource server lại dựa vào những thuộc tính như khóa công khai, issuer, audience và thời hạn để quyết định chấp nhận token.

```mermaid
flowchart TB
    Realm[Realm workforce]
    Keys[Khóa và thuật toán giao thức]
    Time[Thời hạn token, phiên và hành động]
    Shared[Đăng nhập, SMTP, sự kiện và cấu hình chung]
    Web[Ứng dụng web]
    Mobile[Ứng dụng di động]
    API[API tài nguyên]
    Realm --> Keys
    Realm --> Time
    Realm --> Shared
    Keys --> Web
    Keys --> Mobile
    Keys --> API
    Time --> Web
    Time --> Mobile
    Time --> API
    Shared --> Web
    Shared --> Mobile
```

Không phải mọi client bắt buộc có tất cả giá trị giống nhau. Một số khả năng có cấu hình hoặc override theo client và theo luồng. Tuy nhiên, mỗi ngoại lệ cần được xác định rõ; không nên giả định tùy chọn cục bộ đã ghi đè toàn bộ chính sách realm.

## 2. “Khóa realm” là khóa mật mã, khác với tắt realm

Trong ngữ cảnh quản lý khóa, khóa realm là vật liệu mật mã và cấu hình provider phục vụ các chức năng như ký, xác minh hoặc những hoạt động khác được giao thức hỗ trợ.

Nó khác với:

- Mật khẩu của user.
- Client secret dùng để xác thực một client.
- Credential kết nối database.
- Secret gửi thư.
- Việc bật hoặc tắt khả năng hoạt động của realm.

Các loại bí mật này có vòng đời và phạm vi sử dụng riêng. Đổi client secret không tự xoay khóa ký token của realm; đổi khóa ký cũng không tự đổi mật khẩu người dùng.

Nếu mục tiêu là ngừng hoạt động một realm, đó là thao tác vận hành khác và cần đánh giá riêng. Đặc biệt, tắt realm không bảo đảm mọi API xác minh JWT cục bộ lập tức từ chối những token còn hiệu lực đã được phát hành trước đó.

## 3. Vai trò của khóa ký và khóa công khai

Với token dùng chữ ký bất đối xứng, Keycloak giữ khóa riêng để ký, còn bên nhận dùng khóa công khai tương ứng để xác minh.

```text
Khóa riêng:
    Tạo chữ ký trong phạm vi máy chủ cấp token

Khóa công khai:
    Giúp client hoặc API xác minh chữ ký

Chữ ký hợp lệ:
    Chứng minh nội dung chưa bị sửa theo khóa được tin cậy
    nhưng vẫn cần kiểm tra issuer, audience, thời hạn và quyền
```

Khóa công khai không phải client secret. Resource server không cần nhận khóa riêng của realm để xác minh access token.

Keycloak có thể có nhiều loại key provider và thuật toán theo phiên bản, giao thức và cấu hình. Không phải mọi key đều dùng cùng một mục đích, và không phải mọi vật liệu khóa đều được công bố trong JWKS. Các khóa bí mật dùng cho cơ chế đối xứng phải được giữ bí mật theo phạm vi sử dụng.

### 3.1. Không mặc định token đã được mã hóa

Chữ ký và mã hóa có mục tiêu khác nhau. JWT có chữ ký thường vẫn có payload đọc được bởi bên đang giữ token. Không đặt dữ liệu nhạy cảm vào claim với giả định rằng chữ ký làm nội dung trở nên bí mật.

Nếu hệ thống cần mã hóa một loại thông điệp hoặc token, phải thiết kế riêng theo khả năng giao thức và cấu hình được hỗ trợ.

### 3.2. Realm khác nhau và cấu hình khóa

Các realm có cấu hình khóa trong phạm vi riêng. Tuy nhiên, không suy rằng mọi triển khai luôn tạo vật liệu khóa độc lập chỉ từ việc có hai realm; quản trị viên có thể cấu hình provider hoặc nguồn khóa theo những cách khác nhau.

Trong thiết kế cách ly, cần kiểm kê nguồn khóa thực tế, quyền truy cập và khả năng tác động chéo, thay vì chỉ dựa vào tên realm.

## 4. JWKS và `kid` nối máy chủ cấp token với API

OIDC discovery của realm cho biết `jwks_uri`. Endpoint này công bố các khóa công khai phù hợp để bên nhận xác minh.

Ví dụ issuer:

```text
https://identity.example.com/realms/workforce
```

Discovery URL tương ứng:

```text
https://identity.example.com/realms/workforce/.well-known/openid-configuration
```

Một JWT có thể chứa header minh họa:

```json
{
  "alg": "RS256",
  "kid": "realm-key-generation-02",
  "typ": "JWT"
}
```

Đây là ví dụ cấu trúc. Thuật toán thực tế phải theo cấu hình đã được chọn và danh sách thuật toán mà bên nhận cho phép.

- `kid` giúp chọn khóa phù hợp trong tập khóa tin cậy.
- `alg` không được dùng để cho phép token tự quyết định thuật toán bất kỳ.
- Tập khóa phải lấy từ issuer đã được cấu hình tin cậy.
- Không lấy URL khóa tùy ý từ một token chưa xác minh rồi coi khóa ở đó là đáng tin.

API thường cache JWKS. Vì vậy, xoay khóa liên quan cả Keycloak lẫn hành vi tải lại khóa của các bên nhận.

## 5. Hiểu trạng thái và ưu tiên của key provider

Trong phần quản lý key provider của realm, có thể có các thuộc tính như enabled, active và priority tùy loại provider và phiên bản.

Về ý nghĩa kiến trúc:

| Thuộc tính hoặc trạng thái | Câu hỏi cần trả lời |
| --- | --- |
| Enabled | Vật liệu khóa của provider có còn được hệ thống sử dụng theo chức năng hỗ trợ không? |
| Active | Provider có được phép tham gia phát hành bằng khóa tương ứng không? |
| Priority | Khi có nhiều provider phù hợp, hệ thống ưu tiên nguồn nào? |
| Passive hoặc trạng thái tương đương | Khóa có thể còn phục vụ xác minh nhưng không được chọn để phát hành mới không? |

Cần đọc hành vi thực tế của provider đang dùng. Khi có nhiều thuật toán hoặc nhiều mục đích khóa, không nên nói rằng realm chỉ có đúng một khóa active cho tất cả hoạt động.

Điều quan trọng khi xoay khóa là tách hai quyết định:

```text
Ngừng ký thông điệp mới bằng khóa cũ
    khác với
Ngừng chấp nhận mọi thông điệp còn dùng khóa cũ
```

Hai quyết định có thể cần xảy ra ở thời điểm khác nhau.

## 6. Xoay khóa có giai đoạn chồng lấn

Xét một cuộc xoay khóa định kỳ không phải do lộ khóa. Nếu xóa khóa cũ ngay khi có khóa mới, các token hợp lệ đã phát hành bằng khóa cũ có thể không còn được xác minh ở những nơi cần tải khóa.

Một quy trình có thể gồm:

1. Kiểm kê các loại thông điệp hoặc token thực sự dùng khóa cũ.
2. Xác định thời hạn dài nhất còn có ý nghĩa và cách bên nhận cache khóa.
3. Tạo hoặc cung cấp khóa mới bằng provider được hỗ trợ.
4. Chọn khóa mới cho phát hành theo thuật toán và ưu tiên đã thiết kế.
5. Phát hành một token mới, kiểm tra `kid` và xác minh từ phía ứng dụng hoặc API.
6. Giữ khóa cũ ở trạng thái còn phục vụ xác minh phù hợp trong giai đoạn chồng lấn.
7. Kiểm tra token cũ và token mới đều có hành vi đúng chính sách.
8. Chỉ loại bỏ khóa cũ khi các phụ thuộc liên quan đã được xử lý.

Một cách ước lượng ban đầu cho thời gian giữ khả năng xác minh khóa cũ là:

```text
Từ lần phát hành cuối bằng khóa cũ
+ Thời hạn dài nhất của các đối tượng còn cần xác minh bằng khóa đó
+ Dung sai thời gian và thời gian chuyển tiếp cần thiết
```

Đây là mô hình lập kế hoạch, không phải một công thức đủ cho mọi provider và giao thức. Cần xét các loại token, action token hoặc thông điệp được ký bằng chính khóa đó, cùng hành vi của hệ thống liên kết.

### 6.1. Phía API phải chịu được xoay khóa

Kiểm tra các bên nhận có:

- Cache khóa theo đúng issuer.
- Tải lại JWKS khi gặp khóa mới theo cơ chế có giới hạn.
- Không tải lại vô hạn khi gặp `kid` do kẻ tấn công tạo.
- Không bỏ qua xác minh khi endpoint khóa tạm thời lỗi.
- Có timeout và quan sát được lỗi cập nhật khóa.

Một lần đổi key provider thành công trong Admin Console chưa chứng minh mọi API đã nhận khóa mới.

### 6.2. Xử lý lộ khóa khác với xoay khóa định kỳ

Nếu khóa riêng bị lộ, tiếp tục tin khóa cũ chỉ để tránh gián đoạn có thể cho phép đối tượng tấn công tạo bằng chứng giả. Quy trình xử lý phải xét thu hồi tin cậy ở các bên nhận, cập nhật cache, ảnh hưởng token hiện có và phục hồi credential liên quan.

Xóa khóa khỏi JWKS không bảo đảm API đang giữ bản sao khóa lập tức ngừng tin nó. Một kế hoạch ứng phó cần phối hợp cả phía phát hành lẫn phía xác minh.

Khi khôi phục backup, cũng phải tránh đưa một khóa đã bị loại bỏ do sự cố quay lại làm khóa phát hành mà không có đánh giá.

## 7. Các lớp thời gian cần phân biệt

Một hệ thống có nhiều đồng hồ logic. Chúng không phải những tên khác nhau của cùng một tuổi thọ.

| Lớp | Vai trò | Khi hết hạn thường cần gì? |
| --- | --- | --- |
| Access token | Giới hạn thời gian token được dùng tại API | Lấy token mới theo luồng được phép |
| SSO user session | Giữ ngữ cảnh đăng nhập của người dùng ở Keycloak | Có thể phải xác thực lại |
| Client session | Giới hạn quan hệ phiên với client theo chính sách | Xử lý lại quan hệ với client theo luồng |
| Refresh token và chính sách phiên liên quan | Cho phép xin token mới trong điều kiện còn hợp lệ | Không thể refresh theo cùng quyền khi điều kiện hết hiệu lực |
| Authentication session | Giữ trạng thái luồng đăng nhập chưa hoàn tất | Bắt đầu lại hoặc xử lý theo flow |
| Authorization code | Bằng chứng tạm để đổi token | Tạo authorization request mới |
| Action token | Cho phép một hành động như xác minh email theo chính sách | Khởi tạo lại hành động nếu được phép |
| Offline session / offline token | Hỗ trợ một loại truy cập có vòng đời riêng | Theo giới hạn và quy trình offline tương ứng |

Không nên kéo dài mọi thời hạn chỉ vì người dùng phàn nàn phải đăng nhập lại. Trước tiên xác định chính lớp nào đã hết hiệu lực.

## 8. Idle timeout và maximum lifespan

**Idle timeout** là giới hạn về khoảng thời gian không có hoạt động mà hệ thống tính là duy trì phiên. **Maximum lifespan** là trần vòng đời của phiên theo chính sách.

Ví dụ giả định:

```text
SSO idle: 30 phút
SSO max: 8 giờ
```

Một người dùng bỏ không đủ lâu có thể mất phiên trước mốc 8 giờ. Ngược lại, hoạt động liên tục không mặc nhiên kéo phiên vượt qua trần 8 giờ.

Cần kiểm soát các hoạt động nền của ứng dụng khi đo idle. Nếu client vẫn refresh token định kỳ, “người dùng không bấm gì” có thể không tương đương với phiên không có hoạt động được hệ thống tính đến.

### 8.1. Thời hạn của client có thể chặt hơn

Một client nhạy cảm có thể cần thời hạn hoặc yêu cầu xác thực riêng trong phạm vi khả năng được hỗ trợ. Không giả định thời hạn client có thể kéo dài vô hạn qua mọi giới hạn SSO của realm.

Khi tài liệu cấu hình có giá trị để trống, bằng không hoặc một giá trị đặc biệt, phải xác nhận ý nghĩa kế thừa hoặc vô hiệu hóa theo đúng trường và phiên bản. Không suy rằng mọi trường dùng số không đều có cùng nghĩa.

### 8.2. Remember Me có chính sách riêng

Nếu bật Remember Me, kiểm tra các thời hạn idle và max liên quan. Cookie được ghi nhớ không tự thay thế trạng thái phiên ở server, và không làm access token trở thành token không hết hạn.

Tương tự, offline access không phải một cách khác để bật Remember Me. Nó phục vụ nhu cầu và phạm vi quyền riêng.

## 9. Access token, refresh và thu hồi quyền

Access token có thời hạn hữu hạn để hạn chế khoảng thời gian bằng chứng được sử dụng. Nhưng API xác minh JWT cục bộ thường không hỏi Keycloak trên mỗi request.

Do đó:

- Đổi role không tự sửa claim trong access token đã phát hành.
- Kết thúc phiên không tự bảo đảm mọi API biết thay đổi ngay lập tức.
- Tắt realm không tự làm chữ ký của token cũ mất hợp lệ.
- Đổi khóa không nên được dùng như công cụ thường xuyên để giải quyết một yêu cầu thu hồi quyền của một user.

Yêu cầu thu hồi phải được chuyển thành thiết kế cụ thể: thời hạn token, introspection nếu sử dụng, cache trạng thái, kiểm tra nghiệp vụ và cách hệ thống xử lý phiên.

### 9.1. Not Before và trạng thái thu hồi

Keycloak có thể có cơ chế đặt mốc hiệu lực hoặc trạng thái thu hồi theo phạm vi được hỗ trợ. Các cơ chế đó chỉ có tác dụng ở nơi thực sự kiểm tra và thực thi chúng.

Một API chỉ kiểm tra chữ ký, issuer, audience và thời gian có trong token sẽ không tự biết một mốc mới được đặt ở máy chủ nếu không có cách nhận hoặc truy vấn chính sách đó.

Vì vậy, cần kiểm chứng hành vi của toàn bộ đường xác minh. Không coi việc đặt một giá trị ở giao diện quản trị là bằng chứng mọi access token đã bị chặn ở mọi tài nguyên.

### 9.2. Refresh có các điều kiện riêng

Khả năng refresh phụ thuộc loại token, client, phiên và các chính sách như xoay hoặc giới hạn tái sử dụng khi được cấu hình. Không dùng một token refresh cũ để kiểm tra lặp lại vô hạn nếu chính sách chỉ cho phép transaction phù hợp.

Ứng dụng cần phối hợp các lần refresh đồng thời và xử lý trường hợp phiên không còn hợp lệ. Access token hết hạn không có nghĩa mọi trường hợp đều refresh được.

## 10. Authorization code và action token cần ngắn gọn theo mục đích

Authorization code là bằng chứng tạm trong một transaction, không phải credential dài hạn. Nó được đổi theo các ràng buộc như client, redirect URI và PKCE khi áp dụng.

Nếu code hết hạn, bắt đầu transaction mới. Không kéo tuổi thọ code lên nhiều giờ để khắc phục một callback bị lỗi hoặc một bước đổi token đang dùng sai verifier.

Action token, chẳng hạn link xác minh email, có mục đích và thời hạn khác. Cần đủ thời gian cho người dùng nhận thư nhưng không kéo dài tùy tiện.

Các thời hạn của luồng đăng nhập, bước tương tác và link email có thể được cấu hình ở những trường khác nhau. Đọc đúng ý nghĩa của trường đang sửa; đừng nhầm thời gian người dùng hoàn tất màn hình đăng nhập với hiệu lực mọi link khôi phục tài khoản.

## 11. Một bộ thời hạn minh họa để thảo luận

Giả sử một hệ thống nội bộ dùng JWT xác minh cục bộ và cần giới hạn khoảng tác động của token bị lộ. Một bộ giá trị giả định có thể là:

| Thành phần | Giá trị minh họa | Điều cần đánh giá |
| --- | --- | --- |
| Access token | 5 phút | Tải refresh và khoảng hiệu lực của token cũ |
| SSO idle | 30 phút | Hoạt động nền và trải nghiệm quay lại ứng dụng |
| SSO max | 8 giờ | Chính sách xác thực lại trong ngày làm việc |
| Client session idle của ứng dụng nhạy cảm | 15 phút | Tương tác với SSO và hành vi ứng dụng |
| Authorization code | Khoảng ngắn đủ cho việc đổi code | Độ trễ thực tế và kiểm tra transaction |
| Link hành động qua email | Theo tác vụ và đường nhận thư | Độ trễ thư, rủi ro link bị lộ và khả năng gửi lại |

Các con số không phải khuyến nghị cố định cho mọi hệ thống. Chúng là đầu vào để kiểm thử và trao đổi với yêu cầu nghiệp vụ.

Cần đo tải đăng nhập và refresh ở quy mô dự kiến. Giảm access token lifespan có thể giảm thời gian token cũ được API chấp nhận, nhưng cũng có thể tăng số lần tương tác với Keycloak. Không điều chỉnh chỉ dựa vào một tài khoản trong lab.

## 12. Những cấu hình dùng chung cần có chủ sở hữu

Ngoài khóa và thời hạn, realm còn có các nhóm cấu hình tác động rộng:

| Nhóm | Tác động cần kiểm soát |
| --- | --- |
| Đăng nhập và đăng ký | Định danh chấp nhận, đường tạo hoặc khôi phục tài khoản |
| Authentication flow và MFA | Những bước cần hoàn tất và điều kiện thay đổi |
| SMTP và action email | Khả năng gửi thông báo và đường phục hồi tài khoản |
| Identity provider và federation | Nguồn danh tính và mức tin cậy dữ liệu nhập vào |
| Role mặc định, composite role và group | Quyền có thể được cấp gián tiếp cho nhiều user |
| Client scope và mapper dùng chung | Claim nào được đưa vào token của nhiều client |
| Locale và theme | Giao diện và thông điệp ở nhiều luồng |
| Sự kiện và bảo vệ đăng nhập | Khả năng phát hiện lỗi, điều tra và chống lạm dụng |

Một thay đổi mapper dùng chung có thể làm token của nhiều client thay đổi kích thước hoặc nội dung. Một thay đổi authentication flow có thể tác động người dùng không liên quan đến ứng dụng đang được nhóm kiểm tra.

Chủ sở hữu cấu hình cần biết các client phụ thuộc và có cách thông báo hoặc kiểm chứng phù hợp trong quy trình thay đổi của tổ chức.

## 13. Quy trình thay đổi an toàn và có thể đánh giá

Với một thay đổi cấp realm:

1. Xác định mục tiêu hành vi, chẳng hạn giảm thời gian token cũ còn dùng được.
2. Liệt kê các client, user và giao thức chịu tác động.
3. Ghi lại cấu hình trước thay đổi mà không làm lộ secret.
4. Kiểm tra trên môi trường đại diện với phiên mới và phiên đã tồn tại.
5. Quan sát từ phía client và resource server, không chỉ giao diện Keycloak.
6. Áp dụng theo quy trình vận hành được cho phép.
7. Theo dõi lỗi, độ trễ, refresh và hỗ trợ người dùng.
8. Có phương án phục hồi phù hợp với tính chất của thay đổi.

Không phải thay đổi nào cũng đảo ngược chỉ bằng đặt lại một ô. Khóa đã bị lộ không nên được tin lại để giảm lỗi, và dữ liệu hoặc phiên đã bị xóa có thể cần quy trình khác để khôi phục.

### 13.1. Bài tập xoay khóa trong lab

Trên realm chỉ dùng thử nghiệm:

- Lấy một token bằng khóa hiện tại và ghi nhận `kid` theo cách không công bố token.
- Thêm khóa mới theo provider và thuật toán được hỗ trợ.
- Chuyển phát hành mới sang khóa mới nhưng giữ khả năng xác minh khóa cũ theo kế hoạch.
- Lấy token mới và kiểm tra API chấp nhận đúng cả hai nhóm trong giai đoạn hợp lệ.
- Quan sát tải lại JWKS và các lỗi unknown key nếu có.
- Kết thúc giai đoạn chồng lấn theo thời hạn đã thiết kế.

Thử nghiệm này giúp thấy khóa phát hành và tập khóa xác minh là hai trạng thái cần phối hợp.

### 13.2. Bài tập thời hạn phiên

Dùng các giá trị ngắn nhưng đủ quan sát trong lab, sau đó kiểm tra:

- Access token hết hạn trong khi phiên vẫn còn.
- Client lấy được token mới khi còn đủ điều kiện.
- Phiên hết idle khi không có hoạt động duy trì.
- Phiên đạt max dù vẫn có tương tác.
- API xử lý token cũ theo mô hình xác minh đã chọn.

Khôi phục bộ giá trị lab có chủ đích sau bài tập. Không để các thời hạn vài chục giây từ thử nghiệm trở thành cấu hình vô tình của cả nhóm.

## 14. Ma trận kiểm chứng cuối cùng

| Kiểm tra | Kết quả cần có |
| --- | --- |
| Token mới sau xoay khóa | Dùng khóa phát hành dự kiến |
| Token cũ còn hợp lệ trong giai đoạn chồng lấn | Được xử lý đúng chính sách và khả năng xác minh |
| API gặp `kid` không biết | Tải lại có giới hạn hoặc từ chối; không bỏ qua chữ ký |
| Token quá hạn | Không được chấp nhận ngoài dung sai được phép |
| Refresh sau khi phiên không còn hợp lệ | Không vượt qua giới hạn phiên theo chính sách |
| Client có override thời hạn | Áp dụng đúng phạm vi và quan hệ với giới hạn realm |
| Link hành động hết hạn | Không tiếp tục như link còn hiệu lực |
| Tắt realm hoặc thay đổi trạng thái thu hồi | API có hành vi đúng cơ chế thực thi đã thiết kế |
| Thay mapper hoặc flow dùng chung | Những client liên quan đã được kiểm tra |
| Phục hồi backup sau thay đổi khóa | Không vô tình dùng lại trạng thái khóa không còn được tin cậy |

Quản lý realm đòi hỏi nhìn khóa, thời gian và chính sách như một hợp đồng có nhiều bên tham gia. Khi hiểu ai phát hành, ai xác minh, trạng thái nào còn tồn tại và cấu hình nào được dùng chung, người vận hành có thể thay đổi hệ thống với phạm vi tác động rõ ràng và bằng chứng kiểm chứng cụ thể.