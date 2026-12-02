# Ràng buộc flow riêng cho client theo khả năng hỗ trợ

Trong cùng một realm Keycloak, cổng học viên và cổng quản trị có thể cần những trải nghiệm đăng nhập khác nhau. Cổng học viên dùng chính sách chung, còn cổng quản trị cần một đường xác thực được kiểm soát chặt hơn. Client flow override cho phép chọn flow riêng ở những điểm Keycloak hỗ trợ mà không phải thay binding mặc định của cả realm.

Tuy nhiên, override không phải một bộ quy tắc bao phủ mọi cách lấy token. Muốn ràng buộc đúng, phải biết ứng dụng dùng giao thức và grant nào, Keycloak chọn flow tại đâu, flow có những đường thành công nào và phiên SSO sẵn có được xử lý ra sao.

Bài này giải thích cách xác định phạm vi hỗ trợ, thiết lập binding có thể kiểm tra và quản lý thay đổi an toàn ở cấp hệ thống, không phụ thuộc ngôn ngữ hay framework ứng dụng.

## 1. Phân biệt ba đối tượng trước khi cấu hình

| Đối tượng | Chức năng |
|---|---|
| Định nghĩa flow | Cây execution, subflow, requirement và cấu hình authenticator |
| Binding của realm | Chọn flow mặc định cho một loại hoạt động của realm |
| Override của client | Chọn flow thay thế cho client tại một loại binding được hỗ trợ |

Một flow được tạo mới chưa tự được sử dụng. Một client có override cũng chưa chắc gọi đúng loại hoạt động mà override đó áp dụng.

Ví dụ thiết kế:

```text
Realm employees

Mặc định Browser:
  browser-standard-v1

Client learning-portal:
  không override Browser

Client platform-admin:
  Browser override → browser-admin-v1
```

Nếu chưa có cơ chế chọn flow động khác tham gia, ý định là yêu cầu browser của `learning-portal` dùng mặc định, còn `platform-admin` dùng flow được chọn riêng.

Việc bind `browser-admin-v1` cho client không tự tạo một bản sao của flow. Nếu nhiều client cùng tham chiếu một flow, sửa định nghĩa flow đó có thể tác động tất cả chúng.

## 2. “Theo khả năng hỗ trợ” phải kiểm tra những gì?

Không suy ra khả năng override từ việc một loại flow xuất hiện trong danh sách Authentication. Cần kiểm tra đồng thời:

1. Bản Keycloak đang triển khai hỗ trợ điểm override nào.
2. Client dùng giao thức gì.
3. Ứng dụng sử dụng đường đăng nhập hoặc grant nào.
4. Flow được chọn có execution phù hợp với đường đó không.
5. Có Client Policies hoặc cấu hình khác ảnh hưởng việc chọn flow không.

Một điểm tham chiếu cụ thể: Admin UI chính thức của Keycloak 26.8.1 có trường override `browser`; trường `direct_grant` chỉ được hiển thị khi client dùng `openid-connect`. UI lưu flow ID và hiển thị alias cho người quản trị. Xem [mã cấu hình Authentication Overrides của Keycloak](https://github.com/keycloak/keycloak/blob/26.8.1/js/apps/admin-ui/src/clients/advanced/AuthenticationOverrides.tsx).

Thông tin này giúp xác định phạm vi cấu hình của bản tham chiếu. Nó không có nghĩa mọi flow trong realm đều có một trường override tương ứng ở client, hoặc có thể tự thêm một khóa tùy ý để tạo chức năng mới.

### Ma trận phạm vi cần hiểu

| Hoạt động | Cách liên hệ với flow riêng |
|---|---|
| Đăng nhập browser OIDC | Kiểm tra Browser override và chính sách chọn flow hiệu lực |
| Đăng nhập SAML qua browser | Kiểm tra Browser override cho client SAML và luồng thực tế |
| OIDC Direct Access Grant | Điểm override Direct Grant riêng nếu được hỗ trợ và đang được dùng |
| Refresh token | Không coi là chạy lại toàn bộ Browser flow |
| Client credentials | Xác thực ứng dụng/service account; không phải browser login của người dùng |
| Reset credential, registration | Không mặc định có client override chỉ vì có flow tương ứng ở realm |
| First broker login, post broker login | Cần kiểm tra điểm cấu hình tại IdP và quan hệ broker |
| Device flow, CIBA, token exchange | Kiểm tra đường xử lý cụ thể; không suy từ việc cùng liên quan token endpoint |

Bảng là hướng phân loại và điều tra. Khi một khả năng chưa được xác minh ở bản triển khai, ghi là chưa được kiểm chứng thay vì coi nó đã được bao phủ bởi Browser override.

## 3. Browser flow và client authentication là hai việc khác nhau

Tên “flow riêng cho client” dễ bị hiểu thành flow xác thực chính client đó. Cần phân biệt:

```text
Xác thực người dùng khi đăng nhập ứng dụng:
  Ai là người dùng? Họ đáp ứng bằng chứng nào?

Xác thực client tại endpoint phù hợp:
  Ứng dụng gọi đến có thật là client đã đăng ký không?
```

Client secret, private key hoặc phương thức xác thực client thuộc trách nhiệm thứ hai. Mật khẩu người dùng, OTP, passkey và sử dụng phiên SSO thuộc trách nhiệm thứ nhất.

Một ứng dụng confidential vẫn có thể dùng Authorization Code Flow với browser. “Confidential” không có nghĩa nó tự động sử dụng Direct Grant, cũng không có nghĩa Browser override vô hiệu.

Tương tự, ứng dụng native/mobile có thể mở system browser để thực hiện Authorization Code Flow với PKCE. Không chọn Direct Grant chỉ vì ứng dụng không phải website truyền thống.

Khi tạo hoặc sao chép flow, chọn đúng loại và các authenticator tương thích với mục đích. Không dùng flow xác thực client làm flow xác thực người dùng chỉ vì cùng xuất hiện dưới khu vực Authentication.

## 4. Cách chọn flow trong mô hình override tĩnh

Với trường hợp đơn giản chỉ dùng binding mặc định và client override tĩnh, có thể hình dung:

```mermaid
flowchart TD
    A[Yêu cầu xác thực hợp lệ] --> B[Xác định realm, client và loại hoạt động]
    B --> C{Loại hoạt động có hỗ trợ override này?}
    C -->|Có| D{Client có override hợp lệ?}
    D -->|Có| E[Chọn flow của client]
    D -->|Không khai báo| F[Chọn binding mặc định của realm]
    C -->|Không| G[Xử lý qua điểm cấu hình của hoạt động tương ứng]
    E --> H[Thực thi flow được chọn]
    F --> H
```

Sơ đồ không mô tả mọi tầng ưu tiên trong một hệ thống có Client Policies hoặc các tính năng chọn flow khác. Nếu có nhiều cơ chế, phải kiểm tra kết quả chọn flow thực tế theo phiên bản, không áp dụng một thứ tự ưu tiên tự suy đoán.

Cũng cần phân biệt “không khai báo override” với “override tham chiếu flow không tồn tại”. Trường hợp đầu là sử dụng cấu hình mặc định theo thiết kế; trường hợp sau là lỗi tham chiếu cần phát hiện. Không trông chờ hệ thống luôn tự quay về flow mặc định một cách an toàn khi cấu hình sai.

## 5. Thiết lập một Browser override có thể kiểm tra

Ví dụ mục tiêu: chỉ client `platform-admin` dùng flow `browser-admin-v1`, còn client học viên giữ mặc định.

### Chuẩn bị flow

Trong Authentication, sao chép một flow phù hợp hoặc tạo flow mới theo khả năng của bản đang dùng. Ghi rõ yêu cầu nghiệp vụ trước khi thay execution: yếu tố xác thực cần đạt, cách dùng lại SSO, đường đăng ký credential và cách xử lý người chưa đáp ứng yêu cầu.

Đừng đặt tên “admin-strong” rồi coi tên đó là bảo đảm. Cần đọc các đường thành công của cây flow. Đặc biệt, một Cookie ALTERNATIVE ở ngoài có thể khiến một nhánh biểu mẫu chứa MFA không được chạy.

### Chọn override tại client

Mở đúng realm và đúng client. Trong khu vực cấu hình nâng cao của client, tìm **Authentication flow overrides**, chọn flow ở trường Browser rồi lưu. Tên tab hoặc cách bố trí có thể khác theo phiên bản; đối chiếu mục đang thao tác với đúng client và giao thức.

Trước khi kết luận đã xong, đọc lại cấu hình vừa lưu và xác nhận:

```text
Realm: employees
Client ID: platform-admin
Loại binding: browser
Flow hiển thị: browser-admin-v1
Flow tham chiếu: ID của flow tại realm này
```

Sau đó thực hiện một yêu cầu đăng nhập thật từ ứng dụng. Chọn flow trong dropdown là bằng chứng cấu hình, chưa phải bằng chứng flow đã chạy đúng hoặc đáp ứng chính sách.

### Kiểm tra ứng dụng dùng đúng client

Một ứng dụng có thể có nhiều client theo môi trường hoặc chức năng. Xác nhận authorization request thật sự dùng `client_id=platform-admin` trong realm dự kiến. Sửa client `platform-admin-dev` không tác động yêu cầu đang gửi đến client production, dù hai ứng dụng hiển thị cùng một tên thương mại.

## 6. Dữ liệu quản trị: ID, alias và client ID không đồng nhất

API quản trị biểu diễn override qua `authenticationFlowBindingOverrides`. Ví dụ sau là một **mảnh biểu diễn minh họa**, không phải một payload đầy đủ để gửi nguyên văn:

```json
{
  "clientId": "platform-admin",
  "authenticationFlowBindingOverrides": {
    "browser": "<flow-id-trong-realm-dich>"
  }
}
```

Alias giúp con người nhận diện flow. Giá trị mà client tham chiếu phải phù hợp cách biểu diễn và API của bản đang dùng. Không chép ID từ realm thử nghiệm rồi giả định realm đích có cùng ID.

Các request đọc phục vụ đối chiếu có thể gồm:

```http
GET /admin/realms/employees/clients?clientId=platform-admin
GET /admin/realms/employees/clients/{client-uuid}
GET /admin/realms/employees/authentication/flows
GET /admin/realms/employees/authentication/flows/{flowAlias}/executions
```

Trong đường dẫn quản trị client, `client-uuid` là ID nội bộ của client, khác `clientId` mà ứng dụng dùng trong yêu cầu OIDC. Endpoint executions ở ví dụ dùng alias của flow; cần mã hóa đường dẫn đúng nếu alias có ký tự đặc biệt. Xem [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Khi tự động triển khai, một quy trình có thể:

1. Tạo hoặc cập nhật định nghĩa flow tại realm đích.
2. Đọc lại và xác nhận flow có nội dung mong muốn.
3. Resolve alias logic sang ID tại môi trường đích.
4. Cập nhật binding của đúng client bằng công cụ quản lý cấu hình phù hợp.
5. Đọc lại cả tham chiếu lẫn định nghĩa và chạy kiểm thử hành vi.

Không cập nhật client từ một bản JSON cũ mà bỏ qua khả năng các trường khác đã thay đổi. Quản lý đúng phạm vi thay đổi và đối chiếu cấu hình trước/sau để tránh ghi đè ngoài ý định.

## 7. Browser override không bao phủ mọi grant của cùng client

Giả sử `platform-admin` được gán Browser flow có MFA, nhưng vẫn bật một đường lấy token khác không đi qua flow đó. Việc MFA xuất hiện khi login browser chưa chứng minh token lấy từ đường khác cũng đáp ứng cùng yêu cầu.

Cần lập bản kiểm kê theo đường cấp token:

| Đường sử dụng | Điều cần kiểm chứng |
|---|---|
| Authorization Code qua browser | Flow được chọn, điều kiện MFA, SSO và kết quả phát hành |
| Refresh | Phiên, thời hạn và chính sách refresh; không tự có challenge browser mới |
| Client credentials | Quyền service account và chính sách xác thực client |
| Direct Grant nếu còn tồn tại | Cấu hình riêng của đường đó, khả năng đáp ứng yêu cầu và kế hoạch xử lý |
| Token exchange nếu sử dụng | Điều kiện được phép exchange và quyền của token kết quả |

Keycloak mô tả các vai trò khác nhau của authorization, token và các endpoint liên quan trong [hướng dẫn OIDC cho ứng dụng](https://www.keycloak.org/securing-apps/oidc-layers).

Đối với hệ thống mới, không chọn Resource Owner Password Credentials Grant như cách thay thế trải nghiệm browser. OAuth Security BCP quy định không sử dụng grant này; nó không phù hợp với nhiều yêu cầu tương tác xác thực hiện đại. Xem [RFC 9700, Resource Owner Password Credentials Grant](https://datatracker.ietf.org/doc/html/rfc9700#section-2.4).

Nếu đang xử lý một hệ thống cũ còn Direct Grant, Browser override và Direct Grant override là hai điểm cấu hình riêng. Không sao chép một flow chứa biểu mẫu browser vào Direct Grant rồi kỳ vọng client nhận được quy trình tương tác tương đương.

## 8. SSO dùng chung có thể làm khác kỳ vọng về flow riêng

Một realm vẫn có thể cung cấp SSO cho nhiều client dù mỗi client có Browser override khác nhau. Override không tạo một realm mới hoặc một vùng phiên riêng cho client.

Tình huống cần kiểm thử:

```text
1. Người dùng đăng nhập learning-portal theo chính sách cơ bản.
2. Browser có phiên SSO trong realm employees.
3. Người dùng mở platform-admin.
4. Browser flow riêng được chọn, nhưng có thể dùng lại phiên
   theo các execution và điều kiện bên trong flow đó.
```

Nếu `browser-admin-v1` chứa Cookie thành công rồi bỏ qua nhánh có OTP, đổi binding đúng vẫn chưa đạt yêu cầu “phải có bảo đảm cao hơn trước khi vào quản trị”. Đây là lỗi thiết kế đường thực thi, không nhất thiết là lỗi client override.

Cần mô tả rõ mục tiêu:

- Dùng lại phiên khi đã đáp ứng mức bảo đảm cần thiết.
- Yêu cầu step-up nếu phiên mới chỉ đáp ứng mức thấp hơn.
- Yêu cầu bằng chứng đủ mới cho thao tác nhạy cảm.
- Hoặc thực hiện lại một bước trong những tình huống được chỉ định.

Các mục tiêu khác nhau cần cấu trúc và cơ chế hỗ trợ tương ứng. Không thay tất cả bằng việc xóa Cookie khỏi flow mà chưa đánh giá tác động SSO và trải nghiệm người dùng.

Ứng dụng cũng cần kiểm tra kết quả xác thực phù hợp với chính sách tài nguyên. Chọn đúng flow chỉ là một phần của bảo đảm đầu cuối; nó không thay việc kiểm tra quyền tenant, role hoặc tài nguyên tại ứng dụng/API.

## 9. Reset credential, required action và broker có điểm cấu hình khác

Một Browser override không phải bản sao toàn bộ hành vi danh tính của realm cho client đó. Các hoạt động sau cần được đánh giá riêng:

| Hoạt động | Điểm phải làm rõ |
|---|---|
| Quên mật khẩu | Flow reset được chọn và đường quay về client |
| Đăng ký người dùng | Chính sách registration và xác minh liên quan |
| Required action | Điều kiện kích hoạt, phạm vi user và khả năng thực hiện |
| First broker login | Tạo/liên kết tài khoản khi lần đầu vào qua IdP |
| Post broker login | Bước kiểm tra bổ sung sau khi IdP xác thực |

Đặc biệt, người đăng nhập qua IdP có thể không thực hiện nhánh mật khẩu cục bộ. Nếu yêu cầu client nhạy cảm phải có một kiểm tra bổ sung, cần kiểm thử đường broker thay vì chỉ tài khoản local.

Không tự thêm các khóa như `reset_credentials` hoặc `registration` vào map override để “ràng buộc cho đủ”. Một trường kiểu map trong API không tự chứng minh server có logic đọc mọi khóa có thể nghĩ ra.

Nếu bản Keycloak không hỗ trợ điểm override mong muốn, chọn một cơ chế được hỗ trợ và có phạm vi phù hợp: chính sách trong flow, điểm cấu hình của IdP, Client Policies hoặc thiết kế ranh giới realm khi thật sự cần. Mỗi lựa chọn có tác động khác nhau; không dùng việc đổi giao diện đăng nhập để thay một ràng buộc server chưa có.

## 10. Override tĩnh và chọn flow bằng Client Policies

Override tĩnh phù hợp khi một client có chính sách xác thực riêng ổn định. Một số nhu cầu lại phụ thuộc scope hoặc mức xác thực được yêu cầu trong từng lần đăng nhập.

Tài liệu Keycloak mô tả việc dùng Client Policies để chọn authentication flow dựa trên các điều kiện như scope hoặc ACR, kết hợp executor chọn flow. Xem [Using Client Policies to Select an Authentication Flow](https://www.keycloak.org/docs/latest/server_admin/).

Cần phân biệt:

| Cách tổ chức | Tình huống phù hợp về mặt ý tưởng |
|---|---|
| Realm binding chung | Chính sách nền cho các client không có ngoại lệ |
| Client override tĩnh | Một client luôn cần một cấu trúc đăng nhập riêng |
| Chính sách chọn flow theo điều kiện | Chọn flow theo yêu cầu hoặc ngữ cảnh được hỗ trợ |
| Một flow có conditional subflow | Điều chỉnh bước bên trong một cấu trúc chung |

Nếu cùng dùng nhiều cơ chế, ghi rõ chính sách nào có thể chọn flow nào và thử các trường hợp giao nhau. Không chỉ xem giá trị Browser override rồi kết luận đó chắc chắn là flow cuối cùng trong mọi yêu cầu.

Với điều kiện do caller có thể lựa chọn, chẳng hạn optional scope, phải tránh tình huống caller bỏ tham số để nhận mức xác thực thấp hơn nhưng vẫn được ứng dụng cho thực hiện thao tác nhạy cảm. Yêu cầu bảo đảm và kiểm tra quyền phải được nối với kết quả xác thực đã được xác minh.

## 11. Quản lý nhiều client mà không làm cấu hình phân nhánh ngoài kiểm soát

Một flow riêng cho mỗi client có thể dễ bắt đầu nhưng khó duy trì khi số lượng tăng. Các bản sao có thể dần khác nhau ở enrollment, recovery, broker hoặc xử lý SSO.

Trước khi tạo bản sao mới, phân loại khác biệt:

```text
Khác trải nghiệm hiển thị?
Khác phương thức xác thực?
Khác mức bảo đảm hoặc độ mới?
Khác IdP được phép sử dụng?
Khác đường cấp token?
```

Không phải mọi khác biệt đều cần một flow mới. Ngược lại, không cố nhét tất cả ngoại lệ vào một cây quá khó kiểm tra.

Một bản kiểm kê có thể như sau:

| Client | Giao thức | Binding riêng | Flow logic | Chủ sở hữu chính sách |
|---|---|---|---|---|
| learning-portal | OIDC | Không | Kế thừa realm | Nhóm nền tảng |
| platform-admin | OIDC | Browser | browser-admin-v1 | Nhóm quản trị dữ liệu |
| reporting-legacy | SAML | Browser nếu được hỗ trợ và kiểm chứng | browser-staff-v1 | Nhóm báo cáo |
| nightly-sync | OIDC service account | Không dùng browser login | Chính sách client/service account | Nhóm tích hợp |

Nếu hai client dùng chung `browser-staff-v1`, coi flow đó là tài nguyên dùng chung. Nếu chỉ muốn thay một client, tạo và kiểm thử phiên bản mới rồi chuyển tham chiếu của client mục tiêu, thay vì sửa flow chung mà quên các bên đang dùng.

## 12. Triển khai, thay phiên bản và quay lui

Một thay đổi có thể kiểm soát theo trình tự:

1. Ghi cấu hình binding hiện tại và phạm vi client bị ảnh hưởng.
2. Chuẩn bị flow mới cùng các dependency cần thiết trong môi trường đích.
3. Kiểm thử bằng client thử nghiệm hoặc phạm vi thử đã chọn.
4. Chuyển override của client mục tiêu sang flow mới.
5. Đọc lại cấu hình và kiểm tra các đường đăng nhập đại diện.
6. Theo dõi lỗi và xác nhận các client ngoài phạm vi vẫn dùng chính sách dự kiến.

Giữ flow cũ trong giai đoạn xác minh nếu quy trình quản lý cấu hình cho phép, để việc quay lui có thể chuyển lại tham chiếu. Không xóa một flow khi chưa kiểm tra các client, binding hoặc chính sách đang tham chiếu nó.

Quay lui binding không tự thu hồi token đã phát hành hay hoàn nguyên mọi phiên đang tồn tại. Nếu thay đổi làm yếu bảo đảm và cần xử lý các phiên đã tạo, lập thao tác quản lý phiên riêng theo phạm vi sự cố.

Cũng không mặc định một lần chuyển binding sẽ thay đổi mọi giao dịch login đang dở theo cùng cách. Thử cả login mới và những trường hợp giao dịch đã bắt đầu trước thay đổi nếu phạm vi triển khai yêu cầu.

## 13. Ma trận kiểm thử ràng buộc client

| Ca thử | Kết quả cần xác nhận |
|---|---|
| Client có override, browser chưa có SSO | Flow riêng được thực thi và đáp ứng chính sách |
| Client không có override | Tiếp tục dùng mặc định theo thiết kế |
| Client có override sau khi đăng nhập client khác | Không dùng lại phiên dưới mức bảo đảm yêu cầu |
| User đã và chưa có credential bắt buộc | Enrollment/recovery đúng chính sách, không có đường rỗng |
| Login local và qua IdP | Đường broker không bỏ mất yêu cầu riêng |
| Thay đổi realm Browser mặc định | Những client có override và không override chịu tác động đúng phạm vi |
| Hai client cùng tham chiếu một flow | Hiểu và kiểm chứng tác động khi flow thay đổi |
| OIDC grant khác browser | Không nhầm là đã được bảo vệ chỉ vì Browser override |
| SAML client nếu nằm trong phạm vi | Kiểm chứng flow và kết quả SAML thực tế |
| Bỏ override có chủ đích | Quay về chính sách mặc định mong muốn |
| Flow ID hoặc dependency sai ở môi trường thử | Lỗi được phát hiện trước khi áp dụng rộng |
| Client Policies cũng tham gia chọn flow | Kết quả chọn flow cuối đúng từng điều kiện |

Mỗi kết quả nên ghi realm, client ID, giao thức/grant, phiên bản flow, trạng thái SSO ban đầu và bằng chứng xác thực cuối. Không ghi mật khẩu, OTP, token hoặc cookie vào báo cáo.

Đối với client nhạy cảm, kiểm tra tới tài nguyên được bảo vệ. Màn hình đúng chỉ cho biết một phần trải nghiệm; kết quả token/assertion và quyết định của ứng dụng mới giúp đánh giá chính sách đầu cuối.

## 14. Chẩn đoán khi “đã bind nhưng không chạy”

| Triệu chứng | Điểm kiểm tra trước |
|---|---|
| Vẫn thấy luồng cũ | Đúng realm/client chưa, override có được lưu không, có cơ chế chọn flow khác không? |
| Browser không hỏi thêm yếu tố | Cookie/SSO hoặc nhánh ALTERNATIVE có bỏ qua phần cần chạy không? |
| Gọi token endpoint không thấy màn hình | Đang dùng grant nào; có thật là browser login không? |
| Chỉ client OIDC có trường Direct Grant | Đây là phạm vi hỗ trợ của loại client, không phải thiếu flow trong realm |
| Staging chạy, production lỗi | Flow ID, định nghĩa, dependency và phiên bản có đúng ở đích không? |
| Client khác bị thay đổi hành vi | Có sửa binding realm hoặc flow được nhiều client dùng chung không? |
| Tài khoản local đúng, broker khác | Kiểm tra đường xác thực IdP và các điểm broker liên quan |
| Flow có tên mạnh nhưng kết quả yếu | Đọc mọi đường thành công và cách dùng lại phiên; không dựa vào alias |

Điều tra theo chuỗi: yêu cầu thực tế → client được xác định → cơ chế chọn flow → flow được chọn → đường execution → kết quả xác thực. Cách này giúp phân biệt lỗi ràng buộc với lỗi thiết kế bên trong flow.

## 15. Bài tập tình huống

Một realm có hai client `learning-portal` và `platform-admin`. Cả hai đang dùng mặc định. Đội vận hành muốn `platform-admin` phải có MFA nên tạo `browser-admin-v1`, trong đó Cookie và một subflow mật khẩu cộng OTP đều là ALTERNATIVE. Họ gán Browser override cho `platform-admin`.

Người dùng đăng nhập `learning-portal`, sau đó mở `platform-admin` và không thấy OTP. Một kỹ sư đề nghị đổi Browser binding của toàn realm sang `browser-admin-v1` để sửa lỗi.

Hãy xác định điều cần kiểm tra và đánh giá đề nghị đó.

Một lời giải phù hợp là trước hết xác nhận override thực sự được lưu trên đúng client và flow đó được chọn. Nếu đã chọn đúng, Cookie có thể thành công và bỏ qua subflow chứa OTP. Khi đó nguyên nhân nằm ở cấu trúc và chính sách dùng lại SSO, không phải thiếu binding realm.

Đổi mặc định của cả realm có thể mở rộng tác động sang `learning-portal` và các client khác, trong khi vẫn giữ đường Cookie bỏ qua OTP trong chính flow đó. Cần sửa thiết kế bảo đảm xác thực, kiểm thử trạng thái đã có SSO và xác minh các grant được bật của client nhạy cảm. Sau đó giữ ràng buộc ở phạm vi phù hợp thay vì mở rộng thay đổi chỉ để làm một màn hình xuất hiện.