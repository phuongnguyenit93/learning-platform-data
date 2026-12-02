# Client secret, khóa ký hoặc token bị lộ

## 1. Mục tiêu và phạm vi

Một bí mật danh tính bị lộ có thể cho phép kẻ khác xin token, sử dụng phiên hoặc giả mạo thông tin xác thực. Mức ảnh hưởng phụ thuộc loại bí mật, quyền liên quan và cách các hệ thống nhận kiểm tra bằng chứng.

Ba tình huống thường bị xử lý nhầm như nhau:

- **Client secret bị lộ:** Kẻ khác có thể xác thực như client trong những luồng được cấu hình cho client đó.
- **Khóa ký riêng bị lộ:** Kẻ khác có thể tạo chữ ký có thể được bên nhận tin, trong phạm vi khóa và chính sách chấp nhận liên quan.
- **Token bị lộ:** Kẻ khác có thể sử dụng quyền hoặc khả năng làm mới mà token đó mang theo, nếu các ràng buộc bổ sung không ngăn được.

Đổi một client secret không tự thu hồi mọi access token. Chuyển sang khóa ký mới không tự làm các bên ngừng tin khóa cũ đã cache. Logout không bảo đảm mọi API kiểm tra JWT cục bộ lập tức từ chối token đã cấp.

Bài học hướng dẫn phân loại, khoanh vùng, loại bỏ khả năng sử dụng bí mật cũ và phục hồi dịch vụ trong hệ thống sử dụng Keycloak. Nội dung là quy trình IAM chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## 2. Phân loại đúng đối tượng bị lộ

| Đối tượng | Khả năng có thể bị lạm dụng | Phạm vi cần xem xét |
|---|---|---|
| Client secret | Xác thực client, xin token hoặc sử dụng grant được cho phép | Client, service account, luồng cấp token và ứng dụng giữ secret |
| Khóa ký riêng của issuer | Ký token/assertion giả mạo mà bên nhận có thể chấp nhận | Realm/issuer, mọi bên tin khóa và dữ liệu mà họ bảo vệ |
| Access token | Gọi tài nguyên trong quyền và điều kiện token | Audience, scope, role, tenant và thời gian chấp nhận |
| Refresh token | Yêu cầu token mới khi còn đủ điều kiện | Phiên/client/người dùng và chính sách xoay/thu hồi |
| Offline token | Duy trì khả năng cấp token theo chính sách offline | Offline session, client và quyền được cấp |
| ID token | Lộ thuộc tính danh tính; có thể bị lạm dụng trong tích hợp xử lý sai hoặc ngữ cảnh cho phép | Client nhận, phiên liên quan và dữ liệu cá nhân |
| Cookie phiên | Có thể sử dụng phiên theo cơ chế ứng dụng hoặc Keycloak | Phiên, host, ứng dụng và các kiểm soát liên quan |

Public key hoặc chứng chỉ công khai dùng để xác minh chữ ký không phải bí mật cần giữ kín. Phát hiện public key trong JWKS không chứng minh khóa riêng bị lộ.

Cũng cần phân biệt khóa ký token, khóa ký SAML, khóa ký request của client, khóa giải mã và khóa TLS. Chúng có mục đích, bên tin cậy và quy trình thay thế khác nhau, dù đôi khi cùng được một hệ thống quản lý.

## 3. Xác định mức khẩn cấp bằng khả năng bị lạm dụng

Đánh giá theo bằng chứng và giả định bảo thủ phù hợp:

1. Bí mật có thực sự được công bố hay chỉ xuất hiện dạng đã che?
2. Ai hoặc hệ thống nào có thể đã đọc được?
3. Bí mật còn hiệu lực không?
4. Quyền, client, issuer và tenant liên quan là gì?
5. Có thể tạo thêm token hoặc quyền bền vững hơn không?
6. Có bằng chứng sử dụng bất thường hay chưa?
7. Có ràng buộc possession như mTLS hoặc DPoP được triển khai đúng không, và khóa liên quan có còn an toàn không?

Không có dấu hiệu sử dụng chưa đủ chứng minh không có sử dụng. Đặc biệt, token do một kẻ giữ khóa ký bị lộ tự tạo có thể được API chấp nhận mà không xuất hiện trong log cấp token của Keycloak.

Mặt khác, không phải mọi loại token đều cho phép làm mọi việc. Một ID token không tự trở thành access token hợp lệ cho mọi API. Cần xem hợp đồng kiểm tra của từng bên nhận để xác định ảnh hưởng thực tế.

## 4. Tổ chức xử lý và giữ bằng chứng cần thiết

Chỉ định người điều phối và các nhóm phụ trách Keycloak, ứng dụng, API, hạ tầng và điều tra. Xác định kênh làm việc mà người không được phép không thể đọc bí mật mới hoặc kế hoạch phục hồi.

Ghi một timeline tối thiểu:

```text
T0: Thời điểm sớm nhất có thể đã bị lộ
T1: Thời điểm phát hiện
T2: Biện pháp khoanh vùng bắt đầu có hiệu lực
T3: Credential hoặc trust cũ bị vô hiệu hóa ở các bên liên quan
T4: Phục hồi dịch vụ và hoàn tất kiểm chứng
```

Thời điểm phát hiện không nhất thiết là thời điểm bắt đầu bị lộ. Token có timestamp do kẻ giữ khóa ký tạo cũng không phải bằng chứng tin cậy về lúc token thật sự được tạo.

Bằng chứng hữu ích gồm mã định danh credential/khóa, client, realm, nơi phát hiện, người có thể truy cập, log sự kiện, thay đổi cấu hình và các request liên quan. Không sao chép raw secret/token vào ticket, chat hoặc báo cáo để “làm bằng chứng”.

Nếu cần giữ bản gốc phục vụ điều tra, dùng kho bằng chứng có kiểm soát và quy trình truy cập phù hợp. Không trì hoãn khoanh vùng một hành vi đang gây hại chỉ để thu thập mọi chi tiết trước.

## 5. Quy trình tổng thể

```mermaid
flowchart TD
    D[Phát hiện và phân loại] --> S[Xác định phạm vi và giữ bằng chứng cần thiết]
    S --> C[Khoanh vùng khả năng tiếp tục sử dụng]
    C --> R[Thay bí mật hoặc loại trust đã bị xâm phạm]
    R --> E[Loại bỏ nguyên nhân và đường duy trì truy cập]
    E --> V[Kiểm chứng từ phía Keycloak và bên nhận]
    V --> P[Phục hồi theo phạm vi]
    P --> M[Theo dõi và đóng sự cố khi đủ điều kiện]
```

Các bước có thể diễn ra song song theo mức độ khẩn cấp. Điều quan trọng là mỗi biện pháp phải có phạm vi, chủ sở hữu và bằng chứng hiệu lực.

Không đánh dấu hoàn tất chỉ vì đã tạo credential mới. Cần chứng minh credential cũ không còn được dùng để đạt quyền ngoài ý muốn, đồng thời dịch vụ hợp lệ đã được phục hồi.

## 6. Khi client secret bị lộ

### 6.1. Xác định client được phép làm gì

Kiểm tra client type, phương thức client authentication và các grant/luồng được bật. Nếu service account được sử dụng, kiểm tra quyền hiệu lực của nó qua role, group hoặc cơ chế được thiết kế.

Client secret bị lộ không tự cho phép kẻ khác đăng nhập thành mọi người dùng. Tuy nhiên, nó có thể giúp xác thực như client, xin token cho service account nếu luồng đó được phép, hoặc sử dụng các grant/bằng chứng khác mà kẻ đó có.

Đánh giá cả các token đã được cấp cho client trong thời gian bị lộ. Chỉ đổi secret có thể chặn lần xác thực client tiếp theo nhưng không tự làm mọi token trước đó mất hiệu lực tại API.

### 6.2. Khoanh vùng

Tùy mức ảnh hưởng, có thể tạm dừng client, hạn chế luồng cấp token, thu hẹp quyền hoặc chặn truy cập tới tài nguyên liên quan. Chọn phạm vi nhỏ nhất vẫn ngăn được hành vi đã xác định.

Xem xét ảnh hưởng nghiệp vụ trước khi vô hiệu hóa một client dùng chung cho nhiều dịch vụ. Nếu client đang có quyền rộng và bị lạm dụng, việc tiếp tục duy trì toàn bộ khả năng truy cập chỉ để tránh gián đoạn có thể làm tăng thiệt hại.

### 6.3. Thay secret và loại bỏ secret cũ

1. Tạo secret mới trong môi trường quản trị được tin cậy.
2. Phân phối qua secret manager hoặc kênh triển khai đã kiểm soát.
3. Cập nhật mọi instance và job hợp lệ cần sử dụng.
4. Vô hiệu hóa secret cũ theo cơ chế bản triển khai hỗ trợ.
5. Kiểm tra bí mật cũ bị từ chối và bí mật mới hoạt động đúng phạm vi.
6. Xử lý token/phiên có thể đã được tạo bằng secret cũ.

Một số cơ chế xoay cho phép hai credential cùng hiệu lực trong một khoảng chuyển tiếp. Khi credential cũ đã bị lộ, khoảng chồng lấn đó vẫn là thời gian nó có thể bị lạm dụng. Không áp dụng máy móc kế hoạch xoay định kỳ cho một tình huống xâm phạm.

Không gửi secret mới vào cùng repository, log, ticket hoặc kênh đã làm lộ secret cũ. Nếu ứng dụng công khai không thể giữ bí mật, cần sửa mô hình client phù hợp thay vì tiếp tục nhúng secret mới vào mã chạy trên thiết bị người dùng.

## 7. Khi khóa ký riêng bị lộ

### 7.1. Vì sao mức ảnh hưởng có thể rộng hơn token bị lộ?

Kẻ giữ khóa ký có thể tạo bằng chứng mới với các claim tùy ý trong phạm vi bên nhận không có kiểm soát bổ sung. Họ có thể giả mạo subject, role, audience hoặc thời hạn mà các API chỉ kiểm tra chữ ký và claim chấp nhận.

Bởi vậy, không thể chỉ chờ các token hợp lệ cũ hết hạn theo cấu hình hiện tại. Kẻ tấn công có thể tự đặt thời hạn khác, trừ khi bên nhận có các kiểm soát độc lập ngăn được điều đó.

Cần xác định mọi bên tin khóa: API, gateway, ứng dụng SAML, hệ thống liên kết và các bên dùng khóa được ghim cứng trong cấu hình.

### 7.2. Tạo khóa mới chưa đủ

Trong xoay khóa bình thường, một khóa cũ có thể còn được công bố để kiểm tra token đã cấp. Với khóa đã bị xâm phạm, tiếp tục tin khóa cũ đồng nghĩa tiếp tục chấp nhận khả năng giả mạo bằng khóa đó.

Phải phân biệt hai hành động:

```text
Chuyển việc ký mới sang khóa an toàn
                ≠
Mọi bên đã ngừng tin khóa bị lộ
```

Theo khả năng của phiên bản và cơ chế quản lý khóa, cần ngừng sử dụng khóa cũ để ký, loại bỏ hoặc vô hiệu hóa trust đối với khóa đó, và cập nhật toàn bộ các bên nhận.

Không tùy tiện xóa mọi khóa của realm. Xác định đúng khóa, thuật toán, các giao thức và dữ liệu phụ thuộc trước khi thực hiện biện pháp khẩn cấp có kiểm soát.

### 7.3. Cache JWKS và cấu hình ghim khóa

Nhiều API giữ cache public key. Nếu khóa bị lộ đã nằm trong cache, việc xóa khóa khỏi JWKS trên server không bảo đảm API lập tức ngừng sử dụng bản cache.

Một số bên chỉ tải lại JWKS khi gặp `kid` chưa biết. Token giả dùng `kid` cũ đã biết có thể không kích hoạt việc làm mới. Vì vậy cần:

- Kiểm kê nơi cache hoặc ghim khóa.
- Áp dụng cơ chế làm mới/loại bỏ trust được phần mềm hỗ trợ.
- Kiểm chứng từ từng nhóm bên nhận quan trọng.
- Xác nhận khóa mới được tin và khóa cũ bị từ chối.
- Theo dõi việc sử dụng token còn mang khóa đã bị loại.

Không giải quyết bằng cách cho API tải khóa từ URL tùy ý nằm trong token. Nguồn khóa vẫn phải gắn với issuer và trust configuration được quản trị.

### 7.4. Với SAML

Metadata và chứng chỉ ký có thể được import tĩnh ở đối tác. Cần cập nhật trust tại SP/IdP liên quan theo đúng vai trò và chính sách ký Response/Assertion/request.

Thay metadata tại Keycloak chưa chứng minh mọi SP đã nhận bản mới. Xác nhận từng nhóm đối tác và thử message mới theo quy trình được phép. Kế hoạch loại bỏ khóa cũ cũng phải tính đến cache và cấu hình tĩnh bên ngoài quyền quản trị trực tiếp.

## 8. Khi access token bị lộ

Xác định issuer, audience, quyền, tenant, thời hạn và loại ràng buộc của token. Không đưa token vào một công cụ công khai để đọc payload.

Với bearer access token, bên giữ token có thể sử dụng nó trong điều kiện API chấp nhận. Với sender-constrained token, cần đánh giá cả bằng chứng sở hữu khóa và tình trạng khóa liên quan; không chỉ nhìn tên cơ chế rồi coi token chắc chắn vô dụng đối với kẻ khác.

Các biện pháp có thể gồm:

- Chấm dứt phiên hoặc grant liên quan theo khả năng triển khai.
- Chặn quyền hoặc chủ thể ở tầng API/gateway khi cần hiệu lực sớm.
- Dùng cơ chế thu hồi/denylist hoặc kiểm tra trạng thái mà bên nhận thực sự hỗ trợ.
- Giới hạn tác động trong cửa sổ token còn được chấp nhận.
- Thay credential nguồn nếu nó cũng đã bị lộ.

Nếu API chỉ xác thực JWT cục bộ, thao tác logout ở Keycloak có thể không khiến token đó bị từ chối ngay. Phải kiểm tra cơ chế thực tế và ghi nhận rủi ro còn lại, không chỉ quan sát phiên biến mất trong trang quản trị.

Không đổi khóa ký toàn realm như phản ứng mặc định cho mọi access token bị lộ. Đó là biện pháp ảnh hưởng rộng, cần có lý do và kế hoạch cho tất cả bên tin khóa.

## 9. Khi refresh token hoặc offline token bị lộ

Refresh token có thể cho phép duy trì quyền bằng cách xin access token mới. Ngừng sử dụng access token hiện tại chưa đủ nếu kẻ khác vẫn làm mới được.

Cần xác định phiên, client, người dùng và loại token. Thu hồi hoặc chấm dứt đúng trạng thái liên quan theo cơ chế được phiên bản hỗ trợ, rồi kiểm tra refresh bằng credential cũ bị từ chối trong môi trường xác minh được kiểm soát.

Không giả định chính sách xoay luôn tự phát hiện và thu hồi toàn bộ nhánh token trong mọi tình huống. Cách dùng lại token được xử lý phụ thuộc cấu hình và bản triển khai. Việc người dùng hợp lệ vừa refresh thành công không chứng minh kẻ giữ bản sao cũ đã hết mọi khả năng truy cập.

Với offline token, kiểm tra riêng offline session và các tác vụ đang sử dụng. Logout phiên tương tác thông thường có thể không đồng nghĩa loại bỏ toàn bộ khả năng offline; cần hành động và bằng chứng đúng phạm vi.

Nếu client secret và refresh token cùng bị lộ, xử lý cả hai. Chỉ xoay secret có thể chưa chặn token ở mọi loại client, còn chỉ thu hồi một phiên có thể không ngăn kẻ giữ secret tiếp tục sử dụng luồng khác được phép.

## 10. Những biện pháp không có hiệu lực đồng đều

| Biện pháp | Điều cần xác minh thêm |
|---|---|
| Đổi client secret | Token đã cấp còn được API chấp nhận không? Có credential cũ cùng hiệu lực không? |
| Logout phiên | API có kiểm tra trạng thái hay chỉ kiểm tra JWT cục bộ? |
| Gọi cơ chế thu hồi token | Loại token nào được xử lý và bên nhận có quan sát thay đổi không? |
| Thiết lập mốc not-before hoặc tương tự | Bên nhận có thực thi mốc đó không và cập nhật bằng cách nào? |
| Đổi active signing key | Khóa cũ còn được công bố, cache hoặc ghim ở đâu? |
| Xóa khóa khỏi nguồn công bố | Những bên đang giữ cache đã ngừng tin chưa? |
| Giảm tuổi token | Token cũ hoặc token do khóa bị lộ tự ký có bị ảnh hưởng không? |
| Xóa bí mật khỏi repository/log | Có bản sao, lịch sử, artifact hoặc người đã đọc trước đó không? |

Các cơ chế có thể hữu ích, nhưng cần hiểu điều kiện hiệu lực. Một verifier JWT thông thường không tự biết trạng thái not-before hoặc logout của Keycloak nếu không có tích hợp tương ứng.

## 11. Loại bỏ nguyên nhân và đường duy trì truy cập

Xoay credential mà không sửa nguồn lộ có thể làm bí mật mới bị lộ ngay lập tức.

Kiểm tra các nguồn phù hợp với bằng chứng:

- Repository, lịch sử commit, file cấu hình và image layer.
- CI output, artifact, secret injection và quyền runner.
- Log ứng dụng, proxy, APM, HAR và gói hỗ trợ.
- Secret manager, tài khoản quản trị và quyền truy cập máy chủ.
- Backup, snapshot, thư mục làm việc và file tạm.
- Tiện ích, mã ứng dụng hoặc máy trạm có thể thu thập token.

Nếu có dấu hiệu control plane hoặc host bị xâm phạm, không coi việc tạo khóa mới trên cùng môi trường chưa được làm sạch là phục hồi đầy đủ. Cần khôi phục ranh giới tin cậy để người không được phép không tiếp tục đọc credential mới.

Trong Keycloak, kiểm tra các thay đổi bền vững có thể duy trì truy cập: tài khoản quản trị mới, role/group bất thường, client mới, redirect URI, credential, Identity Provider, luồng xác thực và thành phần mở rộng liên quan.

Chỉ thay mật khẩu một tài khoản không loại bỏ một client hoặc nhà cung cấp danh tính trái phép đã được thêm trước đó.

## 12. Phạm vi tenant và cụm sẵn sàng cao

Một secret thường gắn với client, nhưng client có thể dùng cho nhiều tenant. Một khóa ký có thể phục vụ toàn realm, nên phạm vi ảnh hưởng có thể lớn hơn một ứng dụng.

Xác định rõ:

- Tenant nào có thể bị truy cập bằng quyền bị lộ?
- Realm/issuer nào dùng khóa bị xâm phạm?
- Những API dùng chung có phân tách tenant độc lập không?
- Có client hoặc secret được dùng lại giữa môi trường không?
- Có đối tác bên ngoài đang tin cùng khóa không?

Trong cụm nhiều nút, xác nhận mọi nút đã nhận cấu hình và trạng thái thu hồi phù hợp. Một nút cũ, một job chưa cập nhật secret hoặc một gateway giữ khóa cũ có thể làm biện pháp khoanh vùng không hoàn chỉnh.

Không chỉ kiểm tra từ vị trí của quản trị viên. Kiểm chứng từ các đường truy cập mà client, người dùng và API thực sự sử dụng.

## 13. Kiểm chứng trước khi phục hồi rộng

Lập ma trận bằng chứng theo đối tượng bị lộ:

| Phép kiểm tra | Kết quả cần đạt |
|---|---|
| Xác thực client bằng secret cũ | Bị từ chối sau thời điểm loại bỏ đã xác định |
| Xác thực client bằng secret mới | Thành công trong đúng phạm vi cần thiết |
| Làm mới bằng refresh/offline token đã thu hồi | Bị từ chối theo cơ chế và phạm vi đã chọn |
| Sử dụng token còn trong cửa sổ hợp lệ | Kết quả khớp cơ chế khoanh vùng và rủi ro được ghi nhận |
| Kiểm chứng bằng khóa bị loại | Bên nhận quan trọng không còn chấp nhận |
| Kiểm chứng bằng khóa mới | Luồng hợp lệ hoạt động |
| Chuyển request qua các nút/gateway | Không còn điểm cấu hình cũ ngoài chủ đích |
| Tạo token/phiên mới bằng tài khoản hợp lệ | Quyền và tenant đúng với chính sách |
| Log và kênh triển khai | Không tiếp tục làm lộ credential mới |

Thực hiện các phép thử bằng dữ liệu và quyền được kiểm soát. Không tạo token giả có quyền quản trị sản xuất để “thử cho chắc”. Có thể chứng minh loại trust bằng fixture, công cụ kiểm chứng hoặc môi trường đại diện, rồi xác nhận cấu hình và hành vi trên các bên nhận trong phạm vi được phép.

Nếu vẫn có một nhóm đối tác chưa cập nhật khóa, ghi rõ phạm vi chưa được khoanh vùng, biện pháp bổ sung và chủ sở hữu. Không đánh dấu toàn bộ sự cố hoàn tất dựa trên kết quả của một API.

## 14. Theo dõi sau thay đổi

Theo dõi cả dấu hiệu tấn công lẫn lỗi phục hồi:

- Lần sử dụng credential cũ hoặc client bị dừng.
- Lỗi xác thực client từ instance chưa được cập nhật.
- Token dùng khóa đã loại hoặc nguồn issuer ngoài dự kiến.
- Lưu lượng làm mới, cấp token hoặc truy cập API bất thường.
- Thay đổi quyền, thành viên, client hoặc cấu hình danh tính mới.
- Tác vụ nền, đối tác và luồng đăng nhập không phục hồi.

Log cấp token của Keycloak không đủ để đánh giá ảnh hưởng của khóa ký bị lộ. Cần đối chiếu log tại API, gateway, hệ thống dữ liệu và các thay đổi nghiệp vụ, vì token giả có thể được tạo bên ngoài Keycloak.

Không tin mọi claim trong token nghi ngờ như bằng chứng điều tra. Khi khóa ký bị xâm phạm, subject hoặc thời điểm trong token có thể do người tấn công tự đặt; cần đối chiếu với bằng chứng độc lập.

## 15. Hồ sơ quyết định và rủi ro còn lại

Ghi rõ mỗi quyết định quan trọng:

```text
Đối tượng bị lộ:
Phạm vi có thể ảnh hưởng:
Bằng chứng và giả định:
Biện pháp đã áp dụng:
Thời điểm có hiệu lực:
Những bên đã kiểm chứng:
Điểm chưa kiểm chứng hoặc rủi ro còn lại:
Chủ sở hữu và bước tiếp theo:
```

Ví dụ, một API chỉ kiểm tra access token cục bộ và chưa có cơ chế thu hồi tức thì có thể còn chấp nhận token đến giới hạn đã xác định. Đây phải là một phần của đánh giá và biện pháp hạn chế, không được mô tả thành “đã logout nên token vô hiệu”.

Với khóa ký bị lộ, không áp dụng giả định tuổi token thông thường để giới hạn rủi ro nếu bên nhận còn tin khóa đó và không có kiểm soát độc lập. Điều kiện kết thúc cần liên quan đến việc loại trust đã bị xâm phạm.

## 16. Ba tình huống áp dụng

### 16.1. Client secret xuất hiện trong log CI

Client dùng cho tác vụ đồng bộ có quyền ghi vào API A. Secret vẫn hoạt động và artifact log có thể đã được nhiều tài khoản đọc.

Hướng xử lý là xác định phạm vi client, khoanh vùng nếu cần, cấp và phân phối secret mới an toàn, loại bỏ secret cũ, kiểm tra token đã được cấp trong thời gian bị lộ và sửa đường log CI. Xóa dòng log không thay thế việc vô hiệu hóa credential.

### 16.2. Khóa ký bị lộ nhưng API vẫn có cache

Keycloak đã chuyển sang khóa mới. Một API vẫn chấp nhận token ký bằng khóa cũ vì public key còn trong cache.

Sự cố chưa được khoanh vùng tại API đó. Cần loại trust cũ theo cơ chế của API, xác nhận metadata/JWKS và cache, rồi kiểm thử từ bên nhận. Chỉ thấy Keycloak ký token mới bằng khóa mới chưa đáp ứng mục tiêu.

### 16.3. Refresh token bị sao chép từ HAR

Một HAR chia sẻ để hỗ trợ chứa refresh token. Người dùng vẫn đang đăng nhập và có thể tiếp tục làm mới.

Cần xử lý phiên/grant liên quan theo chính sách, kiểm tra offline session nếu có, xác minh khả năng làm mới cũ bị chặn và xử lý bản HAR đã chia sẻ. Người dùng refresh thành công một lần không tự chứng minh bản sao đã vô dụng trong mọi cấu hình.

## 17. Bài tập xây dựng phương án ứng phó

Một realm phục vụ ba tenant và nhiều API. Khóa ký riêng bị nghi ngờ đã được đọc từ máy chủ. Nhóm vận hành chuyển sang khóa mới và xóa khóa cũ khỏi nguồn công bố. Hai API dùng JWKS cache, một SP SAML import chứng chỉ tĩnh, còn một tác vụ nền có thể giữ refresh token của người dùng.

Hãy lập phương án trả lời:

1. Những bên nào cần cập nhật trust và kiểm chứng?
2. Vì sao đợi access token thông thường hết hạn chưa đủ?
3. Cần xử lý thế nào nếu host quản trị vẫn chưa được xác nhận an toàn?
4. Khóa SAML có thực sự là cùng khóa bị lộ không, và làm sao xác định?
5. Có cần thu hồi mọi refresh token không, hay phải đánh giá thêm bằng chứng về phạm vi xâm phạm?
6. Log nào giúp điều tra token giả không qua token endpoint?
7. Điều kiện nào cho phép tuyên bố khả năng giả mạo bằng khóa cũ đã được chặn trong phạm vi hệ thống?

Một phương án tốt kiểm kê đúng khóa và bên tin cậy, khôi phục môi trường tạo bí mật, loại bỏ trust cũ tại mọi bên liên quan và kiểm chứng hành vi. Các quyết định thu hồi rộng hơn dựa trên khả năng truy cập thực tế của người tấn công, thay vì coi mọi loại credential là một đối tượng duy nhất.

## 18. Nguyên tắc ghi nhớ

Ứng phó bí mật bị lộ cần chặn cả việc tiếp tục sử dụng bí mật cũ và việc tạo thêm quyền từ nó. Biện pháp phù hợp phụ thuộc client secret, khóa ký hay token bị lộ.

Hãy xác minh từ phía bên nhận, tính đến cache và phiên, sửa nguồn lộ, rồi phục hồi trên môi trường tin cậy. Credential mới chỉ là một phần của kết quả; bằng chứng loại bỏ khả năng truy cập trái phép mới cho phép đánh giá sự cố đã được kiểm soát đến đâu.