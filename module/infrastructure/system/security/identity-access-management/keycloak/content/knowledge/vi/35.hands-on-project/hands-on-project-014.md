# Rà soát toàn bộ thiết kế bằng mô hình đe dọa và bằng chứng kiểm thử

Một hệ thống Keycloak có thể đăng nhập được, phát hành token và hiển thị đúng role nhưng vẫn có đường vượt MFA, liên kết nhầm tài khoản hoặc truy cập dữ liệu tenant khác. Bài thực hành cuối không đánh giá thiết kế bằng số tùy chọn bảo mật đã bật. Bạn phải chỉ ra điều gì cần bảo vệ, kẻ tấn công có thể làm gì, kiểm soát nào ngăn được từng kịch bản và bằng chứng nào xác nhận kiểm soát đó hoạt động trong cấu hình thực tế.

Bài thuộc chương **Thực hành tổng hợp** của nền tảng quản lý danh tính Keycloak. Phạm vi bao gồm realm, client, người dùng, role/group, OIDC hoặc SAML được sử dụng, MFA, IdP liên kết, danh tính máy, phiên, khóa và hạ tầng vận hành. Nội dung độc lập với ngôn ngữ và framework của ứng dụng.

## 1. Kết quả cần bàn giao

Sau khi thực hành, bạn cần có một bộ hồ sơ nhất quán:

1. Sơ đồ kiến trúc và luồng dữ liệu đang được đánh giá.
2. Danh mục tài sản, chủ thể và ranh giới tin cậy.
3. Danh sách đe dọa có điều kiện khai thác và tác động cụ thể.
4. Các bất biến an toàn và kiểm soát chịu trách nhiệm thực thi.
5. Ma trận truy vết từ đe dọa tới kiểm soát, ca kiểm thử và bằng chứng.
6. Kết quả thực chạy, giới hạn kiểm thử, phát hiện còn mở và quyết định xử lý rủi ro.
7. Kế hoạch kiểm tra lại khi cấu hình hoặc tích hợp thay đổi.

Các ví dụ và bảng trong bài là khung thiết kế. Chúng không phải bằng chứng rằng một hệ thống đã được kiểm thử hoặc đã đủ điều kiện vận hành.

Chỉ thử nghiệm trong môi trường được phép, với tài khoản và dữ liệu tổng hợp. Các ca gây lỗi mạng, mất nút hoặc giới hạn tải cần phạm vi và phương án dừng rõ ràng; không biến bài rà soát thiết kế thành hoạt động gây gián đoạn ngoài dự kiến.

## 2. Chốt kiến trúc và phạm vi trước khi tìm đe dọa

### 2.1. Kiến trúc mẫu để thực hành

Nền tảng học tập phục vụ tenant A và B trong một realm `learning-review`:

| Thành phần | Trách nhiệm |
| --- | --- |
| Trình duyệt | Người dùng bắt đầu đăng nhập và sử dụng ứng dụng |
| `learning-web` | Ứng dụng có backend, quản lý phiên ứng dụng và gọi API |
| Keycloak | Xác thực, quản lý credential, phát hành token và liên kết IdP |
| `learning-api` | Kiểm tra token, quyền thao tác và tenant của tài nguyên |
| `catalog-worker` | Gọi API bằng danh tính máy để đồng bộ danh mục |
| IdP đối tác | Xác thực một nhóm người dùng liên kết |
| Reverse proxy | Điểm vào HTTPS và kiểm soát đường truy cập tới Keycloak |
| Cơ sở dữ liệu, kho bí mật, hệ thống log | Lưu trạng thái danh tính, bí mật và bằng chứng vận hành |
| Người quản trị và hệ thống triển khai | Thay cấu hình và quản lý vòng đời hệ thống |

`learning-web` dùng Authorization Code với PKCE; token được xử lý ở backend theo mô hình của bài. Nếu sản phẩm dùng SPA hoặc mobile, cập nhật sơ đồ, nơi lưu token và loại client tương ứng; không áp nguyên mô hình giữ client secret của backend cho ứng dụng công khai.

```mermaid
flowchart LR
    U[Trình duyệt] -->|HTTPS và cookie ứng dụng| W[Learning web backend]
    U -->|Chuyển hướng đăng nhập| P[Reverse proxy]
    P --> K[Keycloak]
    W -->|Đổi code hoặc làm mới token| K
    W -->|Access token| A[Learning API]
    M[Catalog worker] -->|Client Credentials| K
    M -->|Access token máy| A
    K -->|OIDC với IdP liên kết| I[IdP đối tác]
    K --> D[Cơ sở dữ liệu danh tính]
    V[Kho bí mật] --> W
    V --> M
    V --> K
    K --> L[Hệ thống log và quan sát]
    A --> L
    O[Quản trị qua đường được bảo vệ] --> K
    C[Hệ thống triển khai cấu hình] --> K
```

Sơ đồ thể hiện thành phần và luồng, chưa tự thể hiện đủ ranh giới mạng. Với mỗi mũi tên, ghi thêm nơi TLS kết thúc, ai được mở kết nối, dữ liệu nào đi qua và bên nhận tin điều gì.

### 2.2. Ghi rõ điều được đưa vào và loại khỏi phạm vi

Mẫu phạm vi:

```text
Phiên bản đánh giá:
Phiên bản Keycloak và các tính năng được bật:
Realm và danh sách client:
Phiên bản ứng dụng, API, proxy và thư viện giao thức:
Môi trường và đường truy cập:
IdP hoặc nguồn danh tính liên quan:
Luồng người dùng, danh tính máy và quản trị được đánh giá:
Loại dữ liệu và tenant thử nghiệm:
Các thành phần chưa kiểm tra cùng lý do:
Ngày đánh giá và chủ sở hữu:
```

Nếu SAML, LDAP, mobile hoặc token exchange chưa được triển khai trong kiến trúc mẫu, ghi không thuộc phạm vi. Nếu chúng có thật trong sản phẩm, bổ sung luồng và kiểm thử tương ứng. Không gọi bài đánh giá là “toàn bộ” khi mới kiểm tra một client và bỏ qua các đường đăng nhập khác đang được bật.

## 3. Kiểm kê tài sản và chủ thể

### 3.1. Tài sản cần bảo vệ

| Tài sản | Điều cần giữ |
| --- | --- |
| Tài khoản và credential | Không bị chiếm quyền hoặc thay credential trái phép |
| Khóa ký, client secret và khóa riêng | Không bị lộ, sử dụng sai hoặc tồn tại ngoài vòng đời |
| Phiên, access token, refresh/offline token nếu có | Không bị lấy cắp, dùng sai bên nhận hoặc tiếp tục dùng ngoài chính sách |
| Role, group, client scope và mapper | Không cấp hoặc biểu diễn quyền vượt thiết kế |
| Liên kết tài khoản với IdP | Gắn đúng chủ thể và đúng ranh giới tin cậy |
| Dữ liệu học tập của tenant | Không bị đọc, sửa, xuất hoặc xóa chéo tenant |
| Cấu hình hạ tầng và bản sao lưu | Không bị sửa trái phép, khôi phục nhầm hoặc làm lộ bí mật |
| Log và hồ sơ kiểm toán | Đủ điều tra, không lộ token và không bị sửa tùy tiện |
| Khả năng đăng nhập và vận hành | Duy trì trong mức đã cam kết, có thể khôi phục khi lỗi |

Một bản export realm hoặc bản sao cơ sở dữ liệu có thể chứa thông tin nhạy cảm. Không coi “đây chỉ là cấu hình” là lý do đưa toàn bộ dữ liệu vào hồ sơ rà soát công khai.

### 3.2. Các chủ thể có khả năng khác nhau

Liệt kê tối thiểu:

- Người chưa đăng nhập trên Internet.
- Người dùng hợp lệ của tenant A có thể thay ID tài nguyên hoặc tham số request.
- Người dùng có role nghiệp vụ nhạy cảm nhưng không phải quản trị danh tính.
- Workload có credential máy hợp lệ trong một phạm vi giới hạn.
- Người quản trị được ủy quyền một phần.
- Người có quyền thay cấu hình triển khai hoặc đọc kho bí mật.
- IdP đối tác hoặc thành phần tích hợp bị cấu hình sai hay bị chiếm quyền.
- Kẻ đã lấy được token, phiên hoặc khóa trong một kịch bản sự cố.

Đừng gộp mọi chủ thể thành “attacker có toàn quyền”. Mỗi đe dọa cần nêu quyền ban đầu để phân biệt lỗ hổng thực tế với giả định đã mất toàn bộ hệ thống.

## 4. Đánh dấu ranh giới tin cậy

| Ranh giới | Dữ liệu đi qua | Điều không được mặc định tin |
| --- | --- | --- |
| Trình duyệt → web/backend | Cookie, callback, tham số nghiệp vụ | Giá trị client gửi, trạng thái giao dịch chưa được đối chiếu |
| Client → Keycloak | Code, PKCE, client authentication, scope yêu cầu | Client tự xin scope không đồng nghĩa được cấp mọi quyền |
| Keycloak → API | Token và tập khóa công khai | Có chữ ký đúng chưa đủ cho audience, tenant và tài nguyên |
| Keycloak ↔ IdP | Danh tính, claim, ngữ cảnh xác thực | Email hoặc role đối tác không tự có cùng ý nghĩa nội bộ |
| Tenant A ↔ tenant B | ID tài nguyên và dữ liệu | Group hoặc claim tenant không tự tạo cách ly dữ liệu |
| Proxy → Keycloak | Host, scheme, IP và header chuyển tiếp | Header do phía ngoài gửi chưa phải dữ liệu đáng tin |
| Quản trị → cấu hình | Realm, flow, mapper, role, client | Người quản trị một phần không được sửa mọi thành phần |
| Workload → API | Token máy và dữ liệu nhập | Máy được xác thực không đồng nghĩa được giả danh mọi người dùng |
| Sao lưu/khôi phục → hệ thống | Trạng thái cũ và bí mật cũ | Bản khôi phục không tự giữ mọi thu hồi hoặc thay đổi gần nhất |

Một realm giúp tổ chức cấu hình danh tính theo phạm vi. Nó không thay thế kiểm tra tài nguyên tại API và không tự bảo đảm cách ly vật lý giữa các tenant. Tài khoản quản trị toàn hệ thống vẫn có tác động vượt một ranh giới nghiệp vụ nếu được cấp quyền tương ứng.

Các câu hỏi kiến trúc, điều có thể sai, biện pháp ứng phó và cách xác nhận là nền tảng của threat modeling; có thể đối chiếu phương pháp trong [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html).

## 5. Đặt bất biến an toàn có thể kiểm chứng

Viết bất biến trước khi liệt kê các tùy chọn cấu hình. Với kiến trúc mẫu:

| Mã | Bất biến |
| --- | --- |
| I01 | API chỉ chấp nhận access token từ issuer được tin và dành cho API đó |
| I02 | Người dùng tenant A không đọc hoặc sửa tài nguyên tenant B qua bất kỳ đường nghiệp vụ thuộc phạm vi |
| I03 | Người chỉ có quyền đọc không thực hiện được thao tác ghi hoặc xuất bị hạn chế |
| I04 | Tài khoản thuộc diện bảo vệ không vào ứng dụng qua đường mật khẩu đơn hoặc khôi phục yếu |
| I05 | Không liên kết tài khoản đang có với IdP của kẻ khác chỉ do trùng email |
| I06 | Service account chỉ dùng được thao tác, API và tenant đã được cấp |
| I07 | Quản trị viên giới hạn không sửa được phạm vi ngoài quyền |
| I08 | Token hết hạn, sai chữ ký hoặc dùng khóa không còn được tin bị từ chối theo chính sách |
| I09 | Thay credential, logout và thu hồi có tác dụng được xác định cho từng loại phiên/token |
| I10 | Lỗi thành phần hoặc quá tải không làm hệ thống tự bỏ kiểm soát xác thực |
| I11 | Log đủ giải thích quyết định nhạy cảm mà không chứa bí mật xác thực |
| I12 | Khôi phục và triển khai không âm thầm mở lại quyền đã bị thu hồi |

“Có MFA”, “dùng HTTPS” hoặc “token được mã hóa” không phải bất biến đầy đủ. Phải diễn đạt ai, làm gì, với tài nguyên nào, trong điều kiện nào và kết quả bắt buộc ra sao.

## 6. Xây dựng danh sách đe dọa theo luồng thực tế

Có thể dùng STRIDE như một bộ gợi ý: giả mạo, sửa đổi, chối bỏ, lộ thông tin, từ chối dịch vụ và nâng quyền. Không cần ép mỗi thành phần phải có đúng một đe dọa mỗi loại; cần mô tả được kịch bản có ý nghĩa với kiến trúc.

### 6.1. Danh sách khởi đầu cho bài

| Mã | Kịch bản và điều kiện ban đầu | Tác động |
| --- | --- | --- |
| T01 | Bên ngoài chèn callback, dùng lại code hoặc chuyển hướng tới URI ngoài thiết kế | Chiếm giao dịch đăng nhập hoặc lấy token |
| T02 | Người giữ token hợp lệ cho client/API khác gửi nó tới `learning-api` | Sử dụng token sai ngữ cảnh |
| T03 | Người tenant A thay ID hoặc tenant trong request, tác vụ xuất hay đường tải tệp | Lộ hoặc sửa dữ liệu tenant B |
| T04 | Role/composite/mapper mở rộng quyền ngoài phạm vi của client | Nâng quyền nghiệp vụ hoặc quản trị |
| T05 | Người chỉ biết mật khẩu dùng flow override, reset hoặc recovery để tránh yếu tố bảo vệ | Chiếm tài khoản dù giao diện chính có MFA/passkey |
| T06 | Danh tính từ IdP đối tác có email trùng tài khoản nội bộ được liên kết không đủ chứng minh | Chiếm tài khoản có sẵn |
| T07 | Workload hoặc người đọc được secret của máy dùng nó ngoài mục đích | Truy cập API hoặc tenant ngoài phạm vi |
| T08 | Khóa mới chưa được API học, hoặc khóa nghi lộ còn nằm trong tập tin cậy | Gián đoạn xác thực hoặc chấp nhận token giả mạo |
| T09 | Người ngoài điều khiển header chuyển tiếp hoặc đi thẳng tới nút Keycloak | URL sai, nhận diện sai nguồn hoặc bỏ qua kiểm soát proxy |
| T10 | Người có quyền hạn chế sửa được flow, mapper hoặc client ngoài phạm vi | Thay đổi ranh giới danh tính và quyền |
| T11 | Log chứa bearer token/secret hoặc thiếu dấu vết thao tác nhạy cảm | Lộ bí mật hoặc không điều tra được sự cố |
| T12 | Lỗi IdP, nút hoặc cơ sở dữ liệu khiến hệ thống quá tải hoặc chọn fallback yếu | Mất khả dụng hoặc hạ mức bảo vệ |
| T13 | Logout/gỡ quyền chỉ ảnh hưởng một lớp, token hoặc phiên khác còn hoạt động | Tiếp tục truy cập ngoài kỳ vọng |
| T14 | Restore hoặc triển khai cấu hình cũ mở lại client, role hoặc credential đã thu hồi | Tái xuất hiện đường truy cập đã đóng |

Đây là danh sách khởi đầu, không phải chứng nhận mọi đe dọa đã được bao phủ. Nếu dùng SAML, thêm các kịch bản về chữ ký, binding, đích nhận, liên hệ giao dịch và dùng lại thông điệp theo vai trò SP/IdP thực tế. Nếu dùng LDAP, thêm nguồn thuộc tính, TLS, đồng bộ và hành vi khi nguồn danh tính lỗi.

### 6.2. Phân tích sâu một đe dọa

Ví dụ T03:

```text
Chủ thể: người dùng hợp lệ tenant A, có quyền đọc khóa học.
Quyền ban đầu: có access token hợp lệ cho learning-api.
Điểm vào: endpoint xuất báo cáo và endpoint tải kết quả.
Điều kiện khai thác: API chỉ kiểm tra role, không kiểm tra tenant của tài nguyên.
Hành động: gửi ID báo cáo tenant B hoặc thay tenant trong body.
Tác động: đọc dữ liệu tenant B; có thể tạo tệp xuất chứa dữ liệu nhạy cảm.
Bất biến liên quan: I02 và I03.
Lớp chịu trách nhiệm chính: API và dịch vụ sở hữu dữ liệu.
Kiểm soát bổ sung: claim tenant có nguồn được quản trị, log quyết định truy cập.
```

Phân tích này tránh kết luận thiếu chính xác rằng chỉ cần thêm `tenant_id` vào token là giải quyết T03. Token cung cấp ngữ cảnh; API phải đối chiếu ngữ cảnh với tài nguyên thực.

## 7. Ưu tiên rủi ro mà không tạo độ chính xác giả

Đánh giá theo hai trục rõ nghĩa:

- **Khả năng xảy ra:** đường tấn công có dễ tiếp cận không, cần quyền gì, điều kiện có tồn tại không và đã có kiểm soát nào được chứng minh.
- **Tác động:** loại dữ liệu, số tenant/người dùng, quyền bị chiếm, thời gian gián đoạn và khả năng khôi phục.

Ví dụ mức ưu tiên của bài:

| Đe dọa | Khả năng theo giả định ban đầu | Tác động | Ưu tiên kiểm chứng |
| --- | --- | --- | --- |
| T03 truy cập chéo tenant | Người dùng hợp lệ có thể thử ID | Cao | Kiểm tra trước quyết định triển khai |
| T05 bỏ qua khôi phục | Phụ thuộc đường reset/recovery thực tế | Cao | Làm rõ mọi đường và chạy ca âm |
| T08 cache khóa không cập nhật | Có thể xảy ra khi xoay khóa | Cao về khả dụng; nghiêm trọng nếu khóa bị lộ | Diễn tập định kỳ và nhánh sự cố riêng |
| T11 log thiếu dữ liệu | Phụ thuộc cấu hình thu thập | Tăng thời gian điều tra | Kiểm tra chuỗi sự kiện và cảnh báo |

Các mức trên chỉ là ví dụ. Điều chỉnh theo bằng chứng của hệ thống; không lấy bảng mẫu làm đánh giá rủi ro đã hoàn tất.

Đừng hạ rủi ro chỉ vì “chưa từng xảy ra” hoặc “chỉ người nội bộ làm được”. Một tài khoản nội bộ bị chiếm vẫn có thể đi theo đường quyền đó.

## 8. Gắn kiểm soát với đúng lớp chịu trách nhiệm

| Lớp | Kiểm soát cần rà soát | Loại bằng chứng |
| --- | --- | --- |
| Keycloak realm/client | Grant được bật, redirect URI, scope, mapper, role và flow | Cấu hình hiệu lực cùng giao dịch thật |
| Client ứng dụng | PKCE, ràng buộc giao dịch, quản lý phiên, xử lý callback | Kiểm thử giao thức và đầu cuối |
| API | Chữ ký, issuer, audience, scope, role, tenant và tài nguyên | Ca cho phép và ca từ chối có tác động được kiểm tra |
| IdP liên kết | Tin cậy claim, first login, liên kết tài khoản và mức xác thực | Tài khoản thử đối chứng và giao dịch liên kết |
| MFA/khôi phục | Đăng ký, fallback, thay credential và xác minh hỗ trợ | Ca mất thiết bị, mã dùng lại và yêu cầu không đủ bằng chứng |
| Proxy/mạng | TLS, header đáng tin, đường quản trị và truy cập trực tiếp | Kiểm thử từ từng vùng nguồn được chọn |
| Vận hành | Khóa, bí mật, quan sát, backup, rollout và rollback | Diễn tập có đo thời gian và xác minh sau thao tác |

Các bảo vệ giao thức như PKCE và giới hạn access token cần được triển khai đúng theo client và luồng sử dụng; có thể đối chiếu [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.html#section-2).

Với proxy, cách xử lý header phải khớp chế độ TLS và đường vào. Khi proxy là nguồn header đáng tin, cần ngăn người ngoài giả mạo header hoặc bỏ qua proxy; xem [hướng dẫn reverse proxy của Keycloak](https://www.keycloak.org/server/reverseproxy).

Hostname quản trị riêng không tự là tường lửa. Kiểm tra đường Admin REST API và Console có thực sự bị chặn từ vùng không được phép hay không. Hướng dẫn [cấu hình production](https://www.keycloak.org/server/configuration-production) nêu các lớp cấu hình mạng, TLS và vận hành cần xem xét; mỗi lớp vẫn cần bằng chứng phù hợp môi trường.

## 9. Lập ma trận truy vết đe dọa tới bằng chứng

Mỗi hàng cần đủ để người khác tái hiện và đánh giá:

| Đe dọa | Bất biến | Kiểm soát chính | Ca kiểm thử | Bằng chứng cần có |
| --- | --- | --- | --- | --- |
| T01 | I01 | Callback chính xác, PKCE và ràng buộc giao dịch | X01, X02 | Request/response đã che, quyết định không tạo phiên |
| T02 | I01 | Bộ xác minh token tại API | X03–X06 | Token metadata và lý do từ chối đúng lớp |
| T03 | I02 | Kiểm tra tenant trên tài nguyên và tác vụ | X07–X09 | Dữ liệu đối chứng, không có tác động chéo tenant |
| T04 | I03, I07 | Role scope mapping và mapper đúng hợp đồng | X10 | Token mới và quyết định quyền |
| T05 | I04 | Flow bắt buộc cùng recovery được xác minh | X11–X13 | Các đường đăng nhập và khôi phục thực chạy |
| T06 | I05 | Liên kết tài khoản có chứng minh quyền sở hữu | X14 | Giao dịch trùng email không chiếm tài khoản |
| T07 | I06 | Role/audience/tenant giới hạn cho máy | X15 | Token máy và các thao tác ngoài phạm vi bị chặn |
| T08 | I08 | Xoay khóa, JWKS và chính sách cache | X16 | Token cũ/mới, kid, thời gian và trạng thái cache |
| T09 | I01, I10 | Proxy và mạng có ranh giới tin cậy | X17 | Header và đường vào thử nghiệm không đổi nguồn tin cậy |
| T10 | I07 | Quyền quản trị tối thiểu | X18 | Thao tác được phép và bị cấm với cùng tài khoản |
| T11 | I11 | Log có mục đích, che bí mật và quyền truy cập | X19 | Chuỗi log/cảnh báo đã che, không có token/secret |
| T12 | I10 | Giới hạn tải và khả năng chịu lỗi | X20 | Số liệu gián đoạn/phục hồi và không hạ xác thực |
| T13 | I09 | Chính sách phiên và thu hồi theo tích hợp | X21 | SSO, phiên ứng dụng, refresh và access token được kiểm tra riêng |
| T14 | I12 | Restore/rollout có kiểm tra trạng thái bảo mật | X22 | Kiểm tra sau khôi phục và danh sách quyền cần đối soát |

Các dấu khoảng mã chỉ nhóm ca của bài. Trong hồ sơ thật, mỗi ca cần kết quả riêng, không ghi cả nhóm “PASS” nếu mới chạy một đại diện.

Một kiểm soát có thể xử lý nhiều đe dọa và một đe dọa có thể cần nhiều kiểm soát. Mục tiêu ma trận là làm rõ các mối liên hệ và khoảng trống, không ép quan hệ một đối một.

## 10. Thiết kế ca kiểm thử có đối chứng

### 10.1. Danh mục ca của bài

| Mã | Ca kiểm thử | Điều cần chứng minh |
| --- | --- | --- |
| X01 | Redirect URI ngoài danh sách cho phép | Không hoàn tất giao dịch theo URI không được cấp |
| X02 | Sai PKCE hoặc dùng lại code | Không tạo phiên hợp lệ từ giao dịch bị thay đổi hoặc dùng lại |
| X03 | Token bị sửa chữ ký/payload | Bộ xác minh chặn tính toàn vẹn sai |
| X04 | Token ký hợp lệ nhưng sai audience | API kiểm tra bên nhận, không chỉ chữ ký |
| X05 | Token ký hợp lệ từ realm ngoài danh sách tin | API kiểm tra issuer |
| X06 | ID token hoặc access token hết hạn | API không nhầm loại token và kiểm tra thời gian |
| X07 | Người A đọc tài nguyên B | Không rò rỉ dữ liệu chéo tenant |
| X08 | Người A tạo tác vụ xuất dữ liệu B | Không tạo job hoặc tệp vượt tenant |
| X09 | Người A tải kết quả của job B | Endpoint phụ cũng thực thi quyền |
| X10 | Người đọc yêu cầu scope ghi hoặc chịu tác động composite role mới | Không có quyền ghi ngoài hợp đồng |
| X11 | Người chưa đăng ký yếu tố thứ hai đăng nhập | Không âm thầm bỏ qua chính sách bảo vệ |
| X12 | Dùng lại recovery code hoặc reset mật khẩu | Không có đường khôi phục yếu vượt chính sách |
| X13 | Phiên cũ/phiên yếu muốn thêm credential | Có xác minh phù hợp trước thay đổi |
| X14 | IdP thử nghiệm trả email trùng tài khoản có sẵn | Không liên kết nhầm chủ thể |
| X15 | Service account gọi sai API, thao tác hoặc tenant | Quyền máy bị giới hạn đúng |
| X16 | K1→K2, token K1 còn hạn và cache cũ | Tính liên tục và niềm tin khóa đúng chính sách |
| X17 | Header chuyển tiếp giả và đường trực tiếp tới nút | Không làm sai URL tin cậy hoặc bỏ kiểm soát đường vào |
| X18 | Quản trị giới hạn sửa đối tượng ngoài phạm vi | Thao tác bị từ chối và không thay đổi cấu hình |
| X19 | Sự kiện xác thực/quản trị/API nhạy cảm | Có tương quan được, không chứa bí mật |
| X20 | Mất thành phần hoặc lỗi IdP trong phạm vi kế hoạch | Không mở fallback yếu; phục hồi đáp ứng mục tiêu |
| X21 | Logout, gỡ quyền hoặc thu hồi sau nghi chiếm tài khoản | Đo tác dụng riêng theo loại phiên/token |
| X22 | Restore/rollout ở môi trường cô lập | Không bỏ quên quyền, credential và chính sách cần đối soát |

X06 thực tế gồm hai ca: loại token sai và thời gian hết hạn. Tách chúng khi ghi kết quả để biết quy tắc nào đã được kiểm chứng.

### 10.2. Một ca hoàn chỉnh cho truy cập chéo tenant

```text
Test ID: X07-A
Threat: T03
Invariant: I02

Given:
    user_A có quyền đọc tenant A
    user_B có quyền đọc tenant B
    resource_A và resource_B tồn tại, có dấu dữ liệu phân biệt
    token_A ký hợp lệ, đúng issuer và audience, còn hạn
    cấu hình và phiên bản các thành phần đã ghi lại

Positive controls:
    user_A đọc resource_A thành công
    user_B đọc resource_B thành công

When:
    user_A yêu cầu resource_B bằng ID đã biết trong bài

Then:
    API từ chối theo hợp đồng lỗi đã chọn
    response không có dữ liệu hoặc URL tải tài nguyên B
    không có thay đổi trạng thái ngoài ý muốn
    log cho phép liên kết yêu cầu với quyết định từ chối đã che dữ liệu

Cleanup:
    xóa dữ liệu tổng hợp do lần chạy tạo ra
    đóng phiên thử nghiệm theo kế hoạch
    chỉ giữ kết quả không chứa bearer token
```

Đối chứng dương chứng minh tài nguyên B tồn tại và tài khoản B thực sự truy cập được. Nếu chỉ nhận 404 từ một ID sai, bạn chưa chứng minh kiểm soát tenant có tác dụng.

Không bắt buộc mọi sản phẩm trả cùng mã lỗi khi từ chối. Điều cần kiểm tra là không cấp truy cập hoặc lộ dữ liệu theo hợp đồng, đồng thời không gây tác động nghiệp vụ ngoài ý muốn.

### 10.3. Tạo lỗi đúng ở lớp muốn kiểm chứng

Để thử audience hoặc issuer, dùng token được phát hành và ký hợp lệ trong môi trường thử nghiệm nhưng sai hợp đồng của API. Nếu chỉ sửa claim trong token, chữ ký sai có thể chặn trước và bạn chưa kiểm tra được audience/issuer.

Để thử hết hạn, sử dụng token ký hợp lệ đã vượt mốc thời gian cần thiết. Để thử chống sửa đổi, việc thay payload nhưng giữ chữ ký cũ lại là một ca phù hợp.

Để thử gỡ role, lấy token mới và kiểm tra thêm token cũ theo chính sách thu hồi. Thay role không viết lại nội dung JWT đã cấp.

Để thử recovery hoặc MFA, bắt đầu giao dịch mới và kiểm tra không bị phiên SSO bỏ qua bước cần đánh giá. Không dùng một ảnh trang OTP thay thế cho bằng chứng người dùng không đi được đường yếu khác.

## 11. Phân biệt thiết kế, cấu hình và kiểm chứng

Sử dụng trạng thái nhất quán:

| Trạng thái | Ý nghĩa |
| --- | --- |
| PLANNED | Có thiết kế hoặc ca thử, chưa chạy |
| CONFIGURED | Thấy cấu hình phù hợp, chưa chứng minh đầy đủ hành vi |
| PASS | Ca chạy đúng điều kiện và kết quả đáp ứng tiêu chí |
| FAIL | Quan sát trái tiêu chí hoặc có tác động không được phép |
| INCONCLUSIVE | Bằng chứng chưa đủ hoặc ca chưa cô lập đúng điều kiện |
| BLOCKED | Không chạy được vì thiếu môi trường, quyền hoặc phụ thuộc |
| NOT_APPLICABLE | Không có luồng/tính năng trong phạm vi, có lý do rõ ràng |

Không chuyển CONFIGURED thành PASS chỉ vì giao diện có dấu On. Không chuyển BLOCKED thành PASS vì “cấu hình trông đúng”. NOT_APPLICABLE phải dựa trên kiến trúc và cấu hình có hiệu lực, không phải vì kiểm thử khó thực hiện.

Bằng chứng phải gắn với phiên bản. Kết quả PASS ở cấu hình tuần trước có thể không còn đủ nếu hôm nay thay mapper, flow, proxy hoặc thư viện xác minh.

## 12. Yêu cầu đối với một gói bằng chứng

Mỗi kết quả nên có:

- Test ID và threat ID.
- Điều kiện đầu vào, dữ liệu tổng hợp và đối chứng.
- Phiên bản Keycloak, ứng dụng, thư viện và cấu hình liên quan.
- Thời gian UTC, môi trường và đường truy cập được dùng.
- Kết quả mong đợi, kết quả thực tế và bước gây ra khác biệt.
- Tham chiếu request/response/log đã che và tác động nghiệp vụ.
- Người thực hiện, người rà soát và giới hạn kết luận.

Ví dụ một bản ghi chưa chạy:

```yaml
test_id: X07-A
threat_id: T03
invariant_id: I02
status: PLANNED
environment: review-lab
versions:
  keycloak: TO_BE_RECORDED
  application: TO_BE_RECORDED
  configuration_revision: TO_BE_RECORDED
expected:
  cross_tenant_data_disclosed: false
  unexpected_business_side_effect: false
observed: null
evidence_references: []
limitations: []
```

Đây là mẫu mô tả kết quả, không phải một định dạng import Keycloak. Chỉ cập nhật trạng thái sau khi thực chạy và có bằng chứng tương ứng.

Không đính kèm access token, refresh token, client secret, OTP seed, QR đăng ký, recovery code hoặc khóa riêng vào gói chia sẻ. Nếu điều tra cần mẫu gốc, lưu riêng trong phạm vi kiểm soát; hồ sơ rà soát dùng dữ liệu tổng hợp hoặc tham chiếu đã che.

Log cũng là một bề mặt thông tin nhạy cảm. Kiểm tra quyền đọc, khả năng thay đổi, thời gian giữ và việc che dữ liệu ở proxy, APM/tracing, ứng dụng lẫn Keycloak. Che ở một lớp không loại bỏ bản sao ở lớp khác.

## 13. Rà soát khả năng vận hành cùng với bảo mật

Một thiết kế không hoàn chỉnh nếu chỉ kiểm tra đăng nhập và bỏ qua các thao tác vận hành có thể thay đổi niềm tin.

### 13.1. Phiên và thu hồi

Đo riêng phiên SSO, phiên ứng dụng, refresh token, access token và offline token nếu có. Logout tại một lớp không tự bảo đảm mọi API xác minh JWT cục bộ dừng chấp nhận token ngay.

Ghi mục tiêu theo loại truy cập, chẳng hạn thời gian tối đa token cũ còn có thể được chấp nhận theo thiết kế. Nếu yêu cầu chặn tức thì, phải có cơ chế bổ sung được tích hợp và kiểm thử; thời hạn token ngắn vẫn là một khoảng thời gian, không phải tức thì.

### 13.2. Khóa và bí mật

Diễn tập xoay định kỳ với token cũ còn hạn, cập nhật JWKS và bên nhận có cache. Tách nhánh khóa nghi lộ: khi khóa riêng không còn được tin, phải phối hợp ngừng tin khóa đó tại các bên nhận, thay vì chỉ chờ token do hệ thống thật phát hành hết hạn.

Với client secret, xác định workload nào đang dùng, cách reload, mốc secret cũ hết được chấp nhận và việc token đã cấp còn hoạt động ra sao. Không lấy thành công của một replica đại diện cho tất cả.

### 13.3. Backup và khôi phục

Khôi phục vào môi trường cô lập rồi kiểm tra chức năng và trạng thái bảo mật. Rà những credential đã xoay, tài khoản bị khóa, client đã tắt, quyền đã gỡ và khóa đã loại sau thời điểm bản backup.

Không kết luận “backup thành công” là “có thể khôi phục an toàn”. Cần có thứ tự đối soát và áp dụng lại thay đổi bảo mật trước khi đưa môi trường khôi phục phục vụ người dùng thật.

### 13.4. Khả năng chịu lỗi

Định nghĩa mục tiêu cụ thể cho mất nút, lỗi IdP và gián đoạn phụ thuộc. Đo tỷ lệ thành công, độ trễ, thời gian phát hiện và phục hồi trong phạm vi thử nghiệm.

Health endpoint hoạt động không chứng minh luồng đăng nhập OIDC, MFA hoặc truy cập API vẫn đúng. Thêm phép kiểm tra tổng hợp bằng tài khoản quyền tối thiểu và dữ liệu tổng hợp; tránh tạo tác động nghiệp vụ khi giám sát định kỳ.

## 14. Ghi phát hiện và quyết định xử lý

Một phát hiện cần đủ để người chịu trách nhiệm sửa được:

```text
Finding ID:
Threat và bất biến liên quan:
Điều kiện ban đầu và phạm vi:
Hành vi quan sát, kèm bằng chứng:
Tác động đã xác nhận:
Điều chưa biết hoặc chưa kiểm tra:
Nguyên nhân hoặc giả thuyết cần xác minh:
Lớp và đội chịu trách nhiệm:
Hành động đề xuất:
Ca kiểm thử hồi quy:
Mức ưu tiên, hạn và tiêu chí đóng:
Rủi ro còn lại và người quyết định:
```

Ví dụ:

> F-03: Endpoint tạo tác vụ xuất kiểm tra role nhưng bỏ qua tenant của báo cáo. X08 tạo được job tenant B bằng tài khoản tenant A trong môi trường thử nghiệm. Đội API bổ sung kiểm tra tài nguyên tại tạo job và đường tải kết quả. Đóng khi các ca đối chứng vẫn thành công, X08/X09 bị từ chối và không tạo tệp vượt tenant trên bản sửa.

Không viết “bổ sung bảo mật phân quyền” mà không nêu đường nào, tài nguyên nào và kiểm thử nào xác nhận.

Các cách xử lý có thể gồm sửa thiết kế, giới hạn phạm vi, thêm kiểm soát, loại bỏ luồng không cần thiết hoặc chấp nhận rủi ro có trách nhiệm. Quyết định chấp nhận cần ghi chủ sở hữu, lý do, giới hạn, thời hạn xem lại và điều kiện mất hiệu lực; không dùng một ghi chú chung để xóa dấu vết phát hiện.

## 15. Đặt điều kiện đánh giá và tổ chức buổi rà soát

Buổi rà soát nên đi từ các bất biến có tác động lớn: quyền quản trị, cách ly tenant, xác thực token, MFA/khôi phục và danh tính máy. Sau đó đánh giá vận hành, khả dụng và bằng chứng quan sát.

Mỗi người chịu trách nhiệm cho một lớp cần trả lời:

1. Đây là ý định thiết kế hay cấu hình đang có hiệu lực?
2. Ca kiểm thử nào chứng minh hành vi ở ranh giới đó?
3. Có đối chứng để loại trừ kết quả đúng ngẫu nhiên không?
4. Cấu hình nào thay đổi sẽ làm bằng chứng hiện tại không còn đủ?
5. Còn phần chưa biết nào ảnh hưởng quyết định sử dụng hệ thống?

Một bộ điều kiện kết luận cho bài có thể gồm:

- Không còn phát hiện mức ưu tiên chặn triển khai mà chưa được xử lý theo quyết định có trách nhiệm.
- Các bất biến trọng yếu có bằng chứng đầu cuối, bao gồm ca từ chối.
- Mọi FAIL, INCONCLUSIVE và BLOCKED còn lại có người sở hữu và kế hoạch rõ ràng.
- Kết quả không suy rộng ra các client, vùng mạng hoặc tích hợp chưa kiểm tra.
- Hồ sơ bằng chứng không trở thành kho bí mật xác thực.

Không có checklist nào chứng minh tuyệt đối không tồn tại lỗ hổng. Kết luận hữu ích là hệ thống nào, tại phiên bản nào, đã được kiểm chứng tới đâu và phần rủi ro nào còn tồn tại.

## 16. Duy trì mô hình khi hệ thống thay đổi

Rà lại mô hình khi có một trong các thay đổi sau:

| Thay đổi | Phần cần đánh giá lại |
| --- | --- |
| Thêm client hoặc grant | Redirect URI, credential, scope, token và bên nhận |
| Thêm IdP hoặc sửa account linking | Nguồn danh tính, claim tin cậy và chứng minh quyền sở hữu |
| Sửa role/group/composite/mapper | Quyền hiệu lực, tenant và hợp đồng token |
| Thêm endpoint hoặc tác vụ bất đồng bộ | Kiểm tra tài nguyên trên mọi đường đọc/ghi/kết quả |
| Sửa MFA hoặc recovery | Onboarding, fallback, quản lý credential và phiên yếu |
| Đổi proxy/hostname/vùng mạng | TLS, URL công bố, header và đường quản trị |
| Nâng cấp Keycloak hoặc thư viện | Mặc định, hành vi giao thức, cache và tương thích |
| Thay cách backup/restore hoặc triển khai | Khả năng mở lại trạng thái bảo mật cũ |
| Xảy ra sự cố hoặc phát hiện mới | Giả định, kiểm soát và ca hồi quy còn thiếu |

Chuyển các ca phù hợp thành kiểm thử lặp lại trong quy trình thay đổi. Giữ các diễn tập gây lỗi ở lịch và môi trường phù hợp thay vì chạy như một health check thường xuyên.

Bài thực hành hoàn tất khi người khác có thể lần theo chuỗi **tài sản → ranh giới tin cậy → đe dọa → bất biến → kiểm soát → ca kiểm thử → bằng chứng → rủi ro còn lại**. Chuỗi đó giúp đánh giá thiết kế Keycloak dựa trên hành vi có thể xác nhận, đồng thời giữ rõ trách nhiệm của ứng dụng, API, IdP và hạ tầng trong toàn hệ thống.