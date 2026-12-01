# Ủy quyền quản trị theo người dùng, nhóm, client hoặc tài nguyên

## Mục tiêu và tình huống xuyên suốt

Một đội hỗ trợ cần xem và xử lý một tập tài khoản khách hàng. Đội ứng dụng cần quản lý client `billing-portal`. Một dịch vụ tự động cần cấp một số role nghiệp vụ được duyệt. Cả ba đều cần quyền quản trị, nhưng không cần quyền quản trị toàn realm.

Keycloak có role quản trị theo phạm vi rộng và Fine-Grained Admin Permissions – FGAP để giới hạn thao tác trên các tài nguyên quản trị. Thiết kế đúng phải xác định ai đang quản trị, được thao tác gì và trên đối tượng nào.

Sau bài học, người học có thể:

- Phân biệt principal quản trị với tài nguyên được quản trị.
- Chọn giữa role quản trị rộng và permission chi tiết.
- Thiết kế quyền theo người dùng, nhóm quản trị, client và tập tài nguyên.
- Tránh leo thang quyền qua role mapping, group membership hoặc sửa cấu hình client.
- Kiểm chứng giới hạn bằng Admin Console và Admin REST API.

Nội dung độc lập với ngôn ngữ/framework. Tên scope, giao diện và khả năng FGAP cần đối chiếu đúng phiên bản Keycloak triển khai.

## 1. Quyền quản trị Keycloak khác quyền nghiệp vụ của ứng dụng

Có hai lớp cần tách:

| Lớp quyền | Đối tượng được bảo vệ | Ví dụ |
|---|---|---|
| Quyền quản trị Keycloak | User, group, client, role, organization và thao tác quản trị được hỗ trợ | Được reset mật khẩu một tài khoản |
| Quyền API nghiệp vụ | Dữ liệu/hành động của ứng dụng | Được duyệt hóa đơn của tenant Acme |

Cấu hình FGAP giới hạn truy cập qua Admin Console và Admin API. Nó không tự giới hạn truy vấn hóa đơn trong database của SaaS. Ngược lại, role `invoice-admin` của ứng dụng không tự có quyền chỉnh client hay tài khoản trong Keycloak.

Một đặc tả ủy quyền nên có dạng:

```text
Principal quản trị S
được thực hiện operation O
trên resource R
trong realm và điều kiện C đã xác định.
```

Ví dụ:

```text
Thành viên nhóm support-acme
được xem những tài khoản trong tập khách hàng Acme,
được thực hiện các thao tác hỗ trợ đã được duyệt,
không được sửa tài khoản quản trị hoặc gán role đặc quyền.
```

Không diễn đạt yêu cầu chỉ bằng “cấp quyền quản lý user”, vì cụm đó chưa xác định được tập đối tượng và các thao tác nhạy cảm.

## 2. Chốt mô hình và phiên bản FGAP trước khi cấu hình

Keycloak 26.2 giới thiệu FGAP V2 ở trạng thái được hỗ trợ, với mô hình quản lý permission tập trung và scope thao tác tường minh. Xem [Keycloak 26.2 release](https://www.keycloak.org/2025/04/keycloak-2620-released).

V1 và V2 có khác biệt mô hình; không nên trộn hướng dẫn Permissions tab của một tài nguyên ở V1 với giao diện Permissions tập trung của V2. Hướng dẫn nâng cấp nêu rằng không có migration tự động từ V1 sang V2 do khác biệt nền tảng. Xem [FGAP trong Upgrading Guide](https://www.keycloak.org/docs/26.2.5/upgrading/index.html).

Trước khi triển khai, ghi:

```text
Phiên bản Keycloak và bản phân phối
FGAP V1 hay V2, trạng thái feature ở server
Realm được bật Admin Permissions
Những resource type và scope cần dùng
Các tài khoản/nhóm/service account nhận ủy quyền
Role quản trị rộng đang được gán trực tiếp hoặc kế thừa
```

Các chức năng tiếp tục phát triển theo phiên bản. Chẳng hạn quyền quản trị chi tiết Organizations và các scope liên quan group được bổ sung ở các mốc sau. Không giả định mọi bản có V2 đều hỗ trợ đầy đủ giao diện của tài liệu mới nhất.

## 3. Không dùng permission chi tiết để cố thu hẹp một role toàn quyền

Các role như `realm-admin`, `manage-users`, `view-users` hoặc `manage-clients` có phạm vi rộng theo ý nghĩa của chúng. FGAP không phải một lớp phủ bảo đảm cắt bớt quyền đã được cấp qua role quản trị tương ứng.

Tài liệu Keycloak nêu rằng role quản trị rộng có thể làm bỏ qua đánh giá fine-grained permissions; server admin và realm admin không bị giới hạn bởi các permission đó. Xem [Delegating realm administration using permissions](https://www.keycloak.org/docs/latest/server_admin/#_fine_grained_admin_permissions).

Ví dụ sai:

```text
Gán manage-users cho support-acme.
Tạo permission chỉ cho support-acme quản lý user Acme.
Kỳ vọng user Globex sẽ bị chặn bởi permission chi tiết.
```

Nếu role rộng đã cho quản lý mọi user, kỳ vọng trên không đạt mục tiêu. Cần thiết kế lại tập role và permission của principal được ủy quyền.

Rà soát cả đường kế thừa:

- Role gán trực tiếp.
- Role từ group.
- Composite role.
- Quyền từ một tài khoản/service account khác đang được script sử dụng.
- Các cấu hình và luồng đăng nhập làm thay đổi role có hiệu lực.

Đừng kiểm thử bằng tài khoản bootstrap/super admin rồi kết luận permission bị bỏ qua do lỗi. Đó có thể chính là hành vi dự kiến của tài khoản toàn quyền.

## 4. Phân biệt người được ủy quyền với tài nguyên mục tiêu

Một user hoặc group có thể xuất hiện ở hai phía của chính sách:

| Thành phần | Vai trò trong ví dụ |
|---|---|
| User `helpdesk-minh` | Principal đang thực hiện quản trị |
| Group `support-acme` | Tập người quản trị được nhận cùng gói quyền |
| User `customer-lan` | Tài khoản bị xem/sửa |
| Group `customers-acme` | Tập tài khoản mục tiêu cần quản lý |
| Client `billing-portal` | Tài nguyên client mà đội ứng dụng được chỉnh |
| Service account `provisioning-worker` | Principal tự động gọi Admin API |

Hai group `support-acme` và `customers-acme` không có cùng mục đích. Nếu chọn nhầm group trong policy, có thể cấp quyền quản trị cho chính khách hàng thay vì cấp cho đội hỗ trợ.

```mermaid
flowchart LR
    A[User quản trị hoặc service account] --> P[Policy xác định ai được ủy quyền]
    G[Nhóm hoặc role của quản trị viên] --> P
    P --> M[Permission]
    R[User, group, client, role hoặc organization mục tiêu] --> M
    O[Scope thao tác quản trị] --> M
    M --> E[Keycloak kiểm tra trên Admin Console và Admin API]
```

Sơ đồ là mô hình khái niệm, không phải cấu trúc request API. Một policy chỉ xác định điều kiện; permission gắn điều kiện đó với resource và scope cụ thể.

## 5. Chọn cách nhận diện principal quản trị

### 5.1. Theo người dùng cụ thể

User policy thích hợp cho một danh sách quản trị viên nhỏ hoặc ngoại lệ tạm thời. Ví dụ chỉ `helpdesk-minh` được xử lý một tập user trong thời gian hỗ trợ chuyển đổi.

Cần có người chịu trách nhiệm, lý do và mốc rà soát. Nếu chức năng thường xuyên được giao cho cả đội, liệt kê từng user trong nhiều permission sẽ khó bảo trì và thu hồi nhất quán.

### 5.2. Theo group hoặc role quản trị

Group policy có thể biểu diễn đội hỗ trợ; Role policy có thể biểu diễn chức trách đã được quản trị, chẳng hạn `delegated-support-operator`.

Một gói quyền được gắn với nhóm quản trị giúp thêm/gỡ nhân sự ở một nơi. Nhưng người có quyền quản lý membership của chính nhóm đó có thể ảnh hưởng tập người nhận ủy quyền; cần giới hạn và audit thao tác này.

Đừng cho nhóm được ủy quyền tự sửa cấu hình permission hoặc tự thêm mình vào nhóm cấp cao hơn. Các quan hệ này phải được kiểm tra cả ở giao diện lẫn Admin API.

### 5.3. Theo client và service account

Client có thể là tài nguyên được quản lý, ứng dụng dùng để đăng nhập hoặc workload đang xác thực. Ba ý nghĩa này cần tách riêng.

Với tự động hóa, service account của client có thể là principal gọi Admin API và được cấp quyền quản trị phù hợp. Một chuỗi `client_id` trong request không tự trao quyền quản trị; phải xác thực client, xác định principal và áp dụng permission tương ứng.

Nếu sử dụng Client policy để biểu diễn điều kiện ứng dụng, cần kiểm tra khả năng hỗ trợ của operation và phiên bản. Đặc biệt, không giả định mọi policy type đều tham gia được cơ chế lọc danh sách tài nguyên.

Một cách thiết kế dễ kiểm chứng là nhận diện service account bằng principal cụ thể hoặc chức trách được gán hợp lệ, sau đó giới hạn resource và scope của tác vụ. Không dùng token máy có `realm-admin` làm credential chung cho mọi job.

## 6. Phạm vi tài nguyên và thao tác phải được chọn riêng

Một mô hình theo tài liệu hiện hành gồm các loại resource quản trị như Users, Groups, Clients, Roles và Organizations ở những phiên bản hỗ trợ.

Bảng định hướng thao tác:

| Tài nguyên | Ví dụ operation/scope cần khảo sát | Điểm cần phân biệt |
|---|---|---|
| Users | `view`, `manage`, `map-roles`, `manage-group-membership`, `impersonate`, `reset-password` | Xem tài khoản, sửa tài khoản và gán đặc quyền là những nhu cầu khác nhau |
| Groups | `view`, `manage`, `view-members`, `manage-members`, `manage-membership` | Sửa cấu hình group khác quản lý user nằm trong group |
| Clients | `view`, `manage`, các scope role mapping liên quan | Quản lý một client khác quản lý mọi client |
| Roles | `map-role`, thao tác composite/client-scope nếu hỗ trợ | Được gán role nào cần giới hạn rõ |
| Organizations | `view`, `manage` theo khả năng phiên bản | Quản lý một organization khác tạo/quản lý toàn bộ tổ chức |

Các tên là ví dụ từ mô hình hiện hành, không phải danh sách bất biến cho mọi bản Keycloak. Phải đối chiếu phạm vi đầy đủ của từng scope trước khi cấp.

### 6.1. `manage` không phải một nhãn vô hại

Quản lý user hoặc client có thể tác động danh tính và đường đi token. Không nên chọn `manage` chỉ vì muốn sửa một field nhỏ mà chưa xem các thao tác scope đó bao phủ.

Trong V2, các scope được thiết kế tường minh; không mặc định `manage` tự cấp `view`. Có thao tác còn có quan hệ hoặc fallback riêng giữa các scope. Ví dụ semantics reset mật khẩu và quản lý user cần đọc đúng phiên bản, thay vì suy từ tên.

Nếu yêu cầu nghiệp vụ hẹp hơn khả năng chia nhỏ của phiên bản, cần chọn cách tích hợp/quy trình đáp ứng yêu cầu và kiểm thử rủi ro còn lại. Không bịa một scope không tồn tại để làm thiết kế trông đúng.

### 6.2. Chọn tài nguyên cụ thể khi mục tiêu là quyền cục bộ

Cho phép đội Billing quản lý client `billing-portal` khác với permission áp dụng cho tất cả Clients. Một lựa chọn “all resources” có thể làm phạm vi mở rộng cả tới client được tạo trong tương lai.

Khi dùng tập tài nguyên theo group, cần xét nhóm con, user có nhiều membership và thay đổi cây nhóm. Tạo thêm subgroup có thể thay đổi tập người dùng mục tiêu nếu policy/scope kế thừa theo mô hình đó.

## 7. Thao tác gán role hoặc đổi membership cần kiểm tra hai phía

Một quyền “được thay role của user Lan” chưa trả lời quản trị viên được gán những role nào. Nếu không giới hạn role đích, quản trị viên hỗ trợ có thể tự cấp quyền quản trị cao hơn thông qua một user được phép quản lý.

Mẫu tư duy:

```text
Cho phép gán role khi:
- Được thực hiện role mapping trên tài khoản mục tiêu.
- Được phép gán chính role đích đó.
- Không vi phạm các giới hạn quản trị đặc quyền của hệ thống.
```

Tương tự, chuyển một user vào group cần xét quyền trên user và quyền thay membership của group đích. Các scope quan hệ được mô tả trong [Users, Groups, Clients và Roles resource types](https://www.keycloak.org/docs/latest/server_admin/#_fine_grained_admin_permissions).

Ví dụ kiểm chứng:

| Hành động của support-acme | Kỳ vọng thiết kế |
|---|---|
| Gán `invoice-reader` đã được phép cho user Acme | Có thể được phép nếu đủ quyền ở cả hai phía |
| Gán role quản trị realm | Bị chặn |
| Thêm user vào `customers-acme` | Theo permission trên user và group đích |
| Thêm chính mình vào nhóm toàn quyền | Bị chặn |
| Dùng composite role để kéo thêm role đặc quyền | Bị chặn hoặc nằm ngoài gói quyền được ủy quyền |
| Chuyển nhóm khách hàng dưới một nhóm cha đặc quyền | Không được dùng như đường vòng mở quyền |

Không chỉ kiểm tra endpoint gán role trực tiếp. Group role mapping, composite role và nguồn đồng bộ membership cũng là đường thay đổi quyền.

## 8. Quyền quản lý client cần xét tác động lên danh tính và token

Client `billing-portal` có thể chứa redirect URI, phương thức xác thực client, credential, mapper và cấu hình scope. Thay đổi các phần này có thể ảnh hưởng bảo mật của cả luồng đăng nhập.

Một đặc tả cho đội Billing nên nêu rõ:

```text
Client nào được quản lý?
Những thay đổi nào nằm trong trách nhiệm đội?
Có được xem/xoay credential không?
Có được thay redirect URI hoặc web origin không?
Có được chỉnh mapper/client scope không, theo khả năng phiên bản?
Có được sửa role/composite hoặc gán quyền cho service account không?
```

Không xem permission trên một client là quyền mặc định đối với mọi tài nguyên liên quan. Những thao tác như quản lý protocol mapper có kiểm soát riêng và có thể thay đổi theo phiên bản/cấu hình realm; cần xác minh đúng hành vi.

Với client ID thân thiện và ID nội bộ, phải dùng đúng định danh mà Admin API yêu cầu. Nhiều route `/clients/{id}` dùng ID tài nguyên nội bộ, không phải chuỗi client ID hiển thị như `billing-portal`.

Ví dụ các đường đọc để kiểm chứng, với placeholder đúng đối tượng:

```http
GET /admin/realms/workforce/users/{user-id}
Authorization: Bearer <admin-access-token-cua-principal-duoc-uy-quyen>
```

```http
GET /admin/realms/workforce/clients/{client-internal-id}
Authorization: Bearer <admin-access-token-cua-principal-duoc-uy-quyen>
```

Các request chỉ minh họa tài nguyên mục tiêu. Token phải được lấy qua luồng và cấu hình client dành cho quản trị phù hợp; không dùng bất kỳ access token của ứng dụng nào rồi giả định Admin API sẽ chấp nhận.

## 9. Quyền truy vấn và lọc danh sách cần được kiểm chứng riêng

Một delegated admin có thể cần truy cập phần Users hoặc Clients trên console nhưng chỉ được thấy một tập tài nguyên. Role `query-*` phục vụ khả năng truy vấn/khu vực giao diện theo mô hình; nó không tự cấp toàn bộ quyền xem và sửa mọi đối tượng.

V2 có cơ chế partial evaluation để tính các tài nguyên được xem khi truy vấn. Tài liệu hiện hành nêu các policy type hỗ trợ cho quyền view như User, Group, Role và Aggregated với các thành phần phù hợp. Không mặc định một điều kiện thời gian, script hoặc Client policy sẽ lọc danh sách giống một User policy.

Nếu user được sửa trực tiếp qua một ID nhưng không thấy khi tìm kiếm, cần điều tra quyền view, query và policy dùng cho lọc. Không sửa bằng cách cấp `view-users` toàn realm nếu mục tiêu vẫn là xem một tập user nhỏ.

Những ca cần phân biệt:

- Liệt kê/search tập tài nguyên.
- Đọc trực tiếp đối tượng được phép.
- Đọc trực tiếp đối tượng bị cấm.
- Phân trang, filter và count.
- User thuộc nhiều group/tổ chức.
- Tài nguyên từ nguồn federation có giới hạn riêng của phiên bản.

Không kết luận từ danh sách đã lọc rằng mọi endpoint chi tiết hoặc thay đổi cũng bị giới hạn đúng.

## 10. Quy trình triển khai một gói ủy quyền có thể rà soát

Một quy trình khái niệm cho V2:

1. Viết ma trận principal–resource–operation và các trường hợp phải bị từ chối.
2. Rà soát, loại bỏ đường cấp role quản trị rộng trái mục tiêu ở principal nhận ủy quyền.
3. Bật Admin Permissions cho realm theo khả năng bản triển khai.
4. Tạo policy nhận diện đúng người/nhóm/service account quản trị.
5. Tạo permission với resource type, đối tượng cụ thể và scope cần thiết.
6. Cấp quyền query/menu tối thiểu nếu cần dùng Admin Console.
7. Đánh giá với user, resource type, resource selector và scope.
8. Đăng nhập bằng chính tài khoản delegated admin để kiểm tra UI và Admin API.
9. Lưu cấu hình, kết quả kiểm chứng và người chịu trách nhiệm.

Ví dụ ma trận đặc tả, không phải cấu hình import Keycloak:

```yaml
package: support-acme-v1
subjects:
  administratorGroup: support-acme
targets:
  customerGroup: customers-acme
  excludedReferences:
    - break-glass-administrators
intendedOperations:
  - view-approved-customer-accounts
  - approved-account-support-actions
mustDeny:
  - manage-globex-accounts
  - assign-administrative-roles
  - modify-delegation-policies
  - impersonate-without-separate-approval
```

Tên `intendedOperations` là yêu cầu nghiệp vụ, không phải scope có sẵn. Bước thiết kế phải ánh xạ từng yêu cầu sang scope thật và ghi giới hạn còn lại.

Đừng chuyển nguyên semantics kết hợp policy từ Authorization Services của API sang FGAP. Cách xử lý permission cụ thể, permission toàn loại tài nguyên và xung đột phải theo mô hình FGAP/phiên bản. Công cụ Evaluate giúp giải thích quyết định, nhưng không thay cho kiểm chứng request thật.

## 11. Ma trận kiểm chứng để phát hiện mở quyền và leo thang

Các ca dưới đây là tiêu chí triển khai, chưa được chạy trên hệ thống cụ thể trong bài học.

| Ca | Kết quả mong đợi |
|---|---|
| User support thuộc nhóm được giao xem user Acme | Được xem đúng phạm vi |
| Cùng principal xem user Globex | Bị từ chối hoặc không xuất hiện theo hợp đồng view |
| Query/search/phân trang | Không lộ đối tượng hoặc dữ liệu ngoài quyền |
| Có manage nhưng không có view theo cấu hình | Hành vi đúng semantics phiên bản, không tự cấp view |
| Gán role nghiệp vụ được phép | Chỉ thành công khi đủ quyền trên user và role đích |
| Gán role đặc quyền trực tiếp hoặc qua group/composite | Bị chặn ngoài gói ủy quyền |
| Sửa client được giao | Chỉ thao tác nằm trong permission thật sự được cấp |
| Đổi sang client ID/UUID của đội khác | Bị chặn |
| Sửa mapper hoặc redirect ngoài mục tiêu | Theo kiểm soát đã thiết kế, không mặc định được phép |
| Tài khoản vẫn kế thừa manage-users/realm-admin | Phát hiện phạm vi quyền rộng và sửa mô hình trước khi kết luận đạt |
| Gỡ user khỏi nhóm quản trị | Quyền quản trị bị thu hồi theo vòng đời token/phiên được công bố |
| Service account gọi Admin API | Chỉ có resource/scope của tác vụ được giao |
| Giao diện ẩn chức năng nhưng gọi API trực tiếp | API vẫn chặn thao tác trái quyền |
| Thay group hierarchy hoặc nâng Keycloak | Bộ hồi quy giữ đúng phạm vi ủy quyền |

Kiểm tra cả kết quả request và hậu trạng thái. Một phản hồi lỗi sau khi tài khoản đã bị sửa không đạt mục tiêu bảo vệ.

## 12. Vận hành và rà soát quyền được ủy quyền

Với quản trị viên con người, dùng chính sách xác thực phù hợp như MFA và kiểm soát phiên theo mức nhạy cảm. Với tự động hóa, dùng service account riêng, credential được quản lý và quyền có mục đích rõ ràng.

Gói ủy quyền nên có:

- Chủ sở hữu và lý do nghiệp vụ.
- Danh sách principal/nhóm nhận quyền.
- Resource, scope và các ngoại lệ đặc quyền.
- Mốc rà soát hoặc hết nhu cầu.
- Audit thay đổi role, membership, client và permission.
- Kế hoạch thu hồi cùng xử lý token/phiên/cache liên quan.

Không ghi client secret hoặc bearer token vào log. Audit cần biết ai thực thi, qua client nào theo ngữ cảnh đáng tin cậy, tài nguyên bị tác động, operation và kết quả.

Khi nhiều người cần cùng gói quyền, tái sử dụng policy theo nhóm/chức trách có thể dễ rà soát hơn tạo hàng nghìn ngoại lệ riêng. Nhưng vẫn cần giới hạn người được thay membership nhóm cấp quyền, vì thao tác đó chính là một đường quản trị đặc quyền.

Ủy quyền hiệu quả khi một principal thực hiện được công việc đã giao mà không mở được các đường tự tăng quyền hoặc tác động tài nguyên khác. User, group và client giúp biểu diễn người nhận hoặc đối tượng của quyền; resource cùng operation cụ thể tạo phạm vi cần được Keycloak thực thi và bộ kiểm chứng xác nhận.