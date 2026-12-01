# Quản lý cập nhật bảo mật cùng phụ thuộc hạ tầng

Keycloak là một thành phần trung tâm của hệ thống danh tính, nhưng mức an toàn của nó không chỉ phụ thuộc vào phiên bản máy chủ. Reverse proxy, hệ điều hành, container image, database, cache, certificate, kho bí mật và các tích hợp bên ngoài cùng tạo nên đường đăng nhập và cấp quyền. Một bản vá chỉ đạt mục tiêu khi đã đến đúng nơi đang chạy, vẫn giữ các luồng cần thiết hoạt động và không để lại node cũ ngoài kiểm soát.

Trong chương **Bảo vệ sản xuất**, bài này xây dựng quy trình quản lý cập nhật bảo mật cho Keycloak và các phụ thuộc hạ tầng. Phạm vi là quản trị nền tảng danh tính tập trung nói chung, không đi vào lập trình Java, Spring hoặc tự thay từng thư viện của một framework.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định thành phần nào nằm trong phạm vi cập nhật của một deployment Keycloak.
- Đánh giá advisory theo artifact thực tế, điều kiện ảnh hưởng và mức phơi bày.
- Chọn đường nâng cấp và chiến lược triển khai được hỗ trợ.
- Chuẩn bị kiểm thử OIDC/SAML, MFA, phiên và tích hợp bên ngoài.
- Lập kế hoạch backup/restore phù hợp khi database schema thay đổi.
- Xác nhận toàn bộ môi trường đã chạy artifact được duyệt và theo dõi kết quả sau cập nhật.

Đây là quy trình có thể lặp lại cho nhiều bản cập nhật, không phải danh sách “phiên bản mới nhất” cố định. Phiên bản được hỗ trợ, ma trận tương thích và nội dung bản vá phải được kiểm tra tại thời điểm thực hiện.

## 2. Phạm vi cập nhật rộng hơn máy chủ Keycloak

| Nhóm thành phần | Ví dụ | Rủi ro nếu bỏ sót |
|---|---|---|
| Keycloak distribution | Bản phát hành, provider tích hợp, tính năng đã bật | Giữ lại lỗi ở luồng danh tính hoặc xử lý request |
| Artifact tùy chỉnh | Theme, provider, entrypoint, cấu hình build | Bản vá không tương thích hoặc dependency cũ vẫn tồn tại |
| Container/OS/runtime | Base image, package được thêm, node/VM | Lỗ hổng ở lớp nền và khác biệt giữa build với runtime |
| Biên mạng | Ingress, reverse proxy, load balancer, WAF | Sai TLS, header, routing hoặc kiểm soát truy cập |
| Lưu trữ trạng thái | Database, cache ngoài nếu có, driver được hỗ trợ | Lỗi tương thích, migration hoặc mất khả năng phục vụ |
| Niềm tin và bí mật | CA bundle, certificate, kho secret, cơ chế cấp credential | Kết nối TLS lỗi hoặc dùng credential không còn được quản trị |
| Hạ tầng điều phối | Kubernetes/Operator, service discovery, DNS, time sync | Rollout sai, probe sai hoặc lệch thời gian xác thực |
| Hệ thống liên kết | LDAP, SMTP, IdP ngoài, ứng dụng OIDC/SAML | Luồng phụ thuộc bị gián đoạn dù Keycloak đã khởi động |
| Công cụ quản trị | Automation dùng Admin API, thư viện client, pipeline triển khai | Quyền hoặc API thay đổi làm tác vụ quản trị thất bại |

Không nhất thiết cập nhật mọi thành phần trong cùng một cửa sổ. Cần biết quan hệ phụ thuộc và thứ tự tương thích, sau đó chia thay đổi thành những đơn vị có thể kiểm chứng và phục hồi.

Với dịch vụ do nhà cung cấp vận hành, nhóm nội bộ vẫn cần theo dõi lịch bảo trì, giao thức hỗ trợ, thay đổi certificate và trách nhiệm phối hợp. Không có quyền vá trực tiếp không có nghĩa phụ thuộc đó nằm ngoài inventory.

## 3. Bắt đầu bằng inventory có thể đối chiếu với thực tế

Một bản ghi inventory nên gắn deployment với:

- Phiên bản và bản phân phối Keycloak.
- Tag và digest của image, hoặc checksum của gói cài đặt.
- Build recipe, revision cấu hình và danh sách artifact tùy chỉnh.
- Tính năng, build options và provider đang dùng.
- Phiên bản Operator và cơ chế cập nhật nếu có.
- Database engine/version và kiến trúc cache.
- Proxy, TLS termination mode, CA và certificate liên quan.
- Realm/tenant, luồng tích hợp và ứng dụng quan trọng.
- Chủ sở hữu, môi trường, thời hạn hỗ trợ và quy trình phục hồi.

Không đưa secret hoặc khóa riêng vào inventory. Dùng định danh secret, đường tham chiếu hoặc phiên bản được quản trị theo mức cho phép.

### Phân biệt phiên bản mong muốn và phiên bản đang chạy

Một manifest đã đổi image không chứng minh mọi Pod đã được thay. Một tag có thể trỏ đến nội dung khác theo thời gian; một VM có thể vẫn chạy tiến trình từ thư mục cũ.

Theo dõi ít nhất hai trạng thái:

```text
Trạng thái mong muốn:
    release được duyệt + digest + cấu hình

Trạng thái thực tế:
    từng instance đang chạy artifact nào,
    được khởi động khi nào,
    có còn node ngoài tập phục vụ hoặc node dự phòng cũ không
```

Với image, có thể khóa version cùng digest đã xác minh:

```text
quay.io/keycloak/keycloak:<approved-version>@sha256:<verified-digest>
```

Đây là mẫu định danh, không phải một image reference có thể chạy nguyên văn. Khóa digest giúp tái lập artifact; vẫn cần quy trình cập nhật digest khi bản vá được duyệt. Đóng băng artifact mãi mãi không phải quản lý cập nhật.

## 4. Thu nhận thông tin từ nguồn có thẩm quyền

Các nguồn cần theo dõi gồm advisory của dự án hoặc nhà cung cấp bản phân phối, release notes, hướng dẫn nâng cấp và thông báo của nhà cung cấp hạ tầng. Với Keycloak upstream, dùng security advisories và release policy chính thức để xác định phạm vi bản vá và nhánh phát hành. [Keycloak Security Advisories](https://github.com/keycloak/keycloak/security/advisories), [Keycloak Release Policy](https://github.com/keycloak/keycloak/blob/main/RELEASES.md).

Một CVE có thể liên quan trực tiếp Keycloak hoặc một thành phần bên trong image. Scanner hữu ích để phát hiện, nhưng kết luận cần gắn với đúng artifact, package và bản phân phối.

Các tình huống cần phân biệt:

| Kết quả phát hiện | Cách xem xét |
|---|---|
| Advisory nêu đúng phiên bản và thành phần đang dùng | Xác định điều kiện ảnh hưởng, bản vá và phạm vi triển khai |
| Scanner nhận diện package bằng tên/version | Đối chiếu package thực tế, nguồn cung cấp và bản vá đã backport nếu có |
| Tên phiên bản giống upstream nhưng là bản phân phối khác | Dùng advisory của nhà cung cấp tương ứng |
| Thành phần không nằm trong artifact runtime | Ghi bằng chứng thay vì kết luận từ một tên dependency đơn lẻ |
| Chức năng bị ảnh hưởng chưa bật | Xác minh điều kiện thực tế và khả năng bật hoặc đi đến đường xử lý đó |
| Nhánh đã hết hỗ trợ | Lập đường chuyển sang nhánh được hỗ trợ; không chờ bản vá sẽ không được cung cấp |

Không tự đánh dấu “không ảnh hưởng” chỉ vì chưa thấy lỗi khi thử một request. Cũng không lấy số lượng finding của scanner làm thước đo duy nhất cho mức rủi ro.

### SBOM gắn với artifact

Nếu có SBOM, lưu cùng digest hoặc checksum của artifact được build. Một SBOM của source branch khác hoặc image trước đó không mô tả chính xác bản đang chạy.

Khi thêm package, provider hoặc công cụ debug vào image, cập nhật inventory và quét artifact cuối cùng. Bản Keycloak chính thức đã vá không bảo đảm phần tùy chỉnh do tổ chức thêm cũng đã vá.

## 5. Đánh giá ưu tiên theo tác động và khả năng tiếp cận

Một đánh giá cần trả lời:

1. Artifact nào trong môi trường đang bị ảnh hưởng?
2. Thành phần hoặc tính năng liên quan có được dùng không?
3. Ai tiếp cận được đường khai thác: Internet, client đã đăng ký, realm admin hay mạng nội bộ?
4. Tác động có thể là gì: vượt xác thực, cấp quyền sai, lộ secret, SSRF, DoS hoặc ảnh hưởng dữ liệu?
5. Có dấu hiệu khai thác hoặc advisory yêu cầu hành động khẩn không?
6. Biện pháp giảm thiểu nào thực sự áp dụng được trong kiến trúc hiện tại?
7. Bản sửa nằm ở phiên bản nào và có điều kiện tương thích gì?

Mức ưu tiên nội bộ có thể kết hợp độ nghiêm trọng của nhà cung cấp với mức phơi bày và mức quan trọng của hệ thống. Thời hạn xử lý phải là chính sách đã thống nhất của tổ chức, không suy ra từ một con số phổ quát cho mọi CVE.

| Tình huống minh họa | Hướng xử lý |
|---|---|
| Đường ảnh hưởng công khai, tác động cao, có bản vá | Chuẩn bị cập nhật khẩn với tập kiểm thử tập trung và biện pháp bảo vệ tạm thời |
| Chỉ ảnh hưởng chức năng có thể tắt an toàn | Áp dụng giảm thiểu đã kiểm chứng, lên lịch vá và đặt hạn kết thúc ngoại lệ |
| Chưa xác định được khả năng ảnh hưởng | Giao người điều tra, ghi thời hạn; chưa đóng finding |
| Cần nâng database hoặc provider trước | Lập chuỗi nâng cấp và giảm phơi bày trong lúc chờ |
| Có bằng chứng không ảnh hưởng với artifact cụ thể | Ghi căn cứ, phạm vi và điều kiện xem xét lại |

Một biện pháp tạm thời có chủ sở hữu, thời hạn và bằng chứng hiệu quả. Không để nhãn “đã giảm thiểu” biến thành lý do trì hoãn bản vá vô thời hạn.

## 6. Chọn release mục tiêu và đường nâng cấp

Đọc release notes và hướng dẫn nâng cấp của toàn bộ khoảng phiên bản đi qua. Một thay đổi bảo mật có thể siết validation, quyền quản trị hoặc hành vi giao thức và làm cấu hình vốn sai trước đó bị từ chối. Keycloak nêu trong release policy rằng một số bản sửa lỗi/bảo mật quan trọng có thể ảnh hưởng tương thích. [Keycloak — Release versioning](https://github.com/keycloak/keycloak/blob/main/RELEASES.md).

Không mặc định chỉ cần đổi patch number là mọi hành vi giữ nguyên. Cũng không mặc định phải nâng mọi thành phần lên bản mới nhất cùng lúc. Release mục tiêu cần có bản sửa cần thiết, còn được hỗ trợ và nằm trong đường nâng cấp đã được đánh giá.

### Ma trận tương thích tối thiểu

| Cặp thành phần | Cần xác nhận |
|---|---|
| Keycloak ↔ database | Engine và phiên bản nằm trong ma trận hỗ trợ, migration và đặc tính kết nối phù hợp |
| Keycloak ↔ cache ngoài | Phiên bản và mô hình cluster được hỗ trợ nếu kiến trúc dùng cache ngoài |
| Keycloak ↔ provider/theme tùy chỉnh | Tương thích cấu hình, runtime và hành vi sau nâng cấp |
| Keycloak ↔ Operator | Phiên bản, CRD, chiến lược cập nhật và quyền của Operator |
| Keycloak ↔ ứng dụng | OIDC/SAML, logout, token exchange hoặc tính năng đang dùng |
| Hệ điều hành/image ↔ TLS/DNS | CA, thuật toán, resolver và policy kết nối còn phù hợp |
| Proxy ↔ Keycloak | Forwarded headers, trusted proxies, hostname, path và giới hạn request |

Keycloak công bố database được hỗ trợ và các giới hạn đối với việc thay driver tích hợp. Không tự thay dependency bên trong bản phân phối chỉ để làm scanner hết cảnh báo nếu cách đó nằm ngoài cấu hình được hỗ trợ. [Keycloak — Supported databases and drivers](https://www.keycloak.org/server/db).

Với provider của bên thứ ba, xác định ai cung cấp bản cập nhật và bằng chứng kiểm thử của phiên bản mục tiêu. Nếu chưa có bản tương thích, đó là một phụ thuộc cần quản lý, không phải chi tiết có thể bỏ qua khi rollout.

## 7. Xây artifact một lần và đưa đúng artifact qua các môi trường

Một quy trình artifact có thể là:

```text
Nguồn Keycloak được duyệt + cấu hình build + provider/theme
    → build có kiểm soát
    → kiểm tra provenance/checksum và quét artifact cuối
    → gắn digest, SBOM và kết quả kiểm thử
    → môi trường thử
    → staging
    → production bằng cùng artifact
```

Keycloak hỗ trợ tạo image tùy chỉnh và thực hiện bước build tối ưu hóa trong quá trình tạo image. Các provider cần được đưa vào đúng thời điểm của quy trình build. [Keycloak — Running in a container](https://www.keycloak.org/server/containers).

Không build lại một artifact khác ở production rồi suy ra nó giống bản đã thử chỉ vì dùng cùng tag source. Base image, dependency tải từ mạng hoặc build options có thể đã thay đổi.

Các kiểm tra cần thiết gồm:

- Nguồn artifact đúng dự án hoặc nhà cung cấp đã chọn.
- Checksum/digest khớp bản được duyệt; chữ ký/provenance được kiểm tra nếu có trong quy trình cung cấp.
- Không có secret môi trường trong layer, log hoặc metadata build.
- Build options, tính năng và provider đúng với deployment.
- Image chạy bằng cơ chế entrypoint chuyển tín hiệu dừng đúng tới Keycloak.
- Artifact cũ vẫn được lưu theo chính sách phục hồi và quyền truy cập phù hợp.

Không sửa nóng từng container đang chạy như phương án vá lâu dài. Việc đó tạo drift, khó tái lập và có thể bị mất ngay khi Pod được tạo lại.

## 8. Chuẩn bị dữ liệu phục hồi trước thay đổi schema

Nâng Keycloak có thể thay đổi database schema khi phiên bản mới khởi động. Keycloak không hỗ trợ tự rollback các thay đổi database; khi cần quay lại bản trước trong tình huống schema đã thay đổi, phải có kế hoạch phục hồi installation và database tương ứng. [Keycloak — Preparing for an upgrade](https://www.keycloak.org/docs/latest/upgrading/).

Trước cửa sổ cập nhật, xác định:

| Hạng mục | Câu hỏi cần trả lời |
|---|---|
| Database backup | Có nhất quán, đầy đủ và khôi phục được bằng công cụ của database không? |
| Artifact cũ | Có chính xác image/package, provider và theme đang chạy không? |
| Cấu hình | Có revision và tham chiếu secret phù hợp thời điểm phục hồi không? |
| Khóa/certificate/secret | Có nguồn cấp và quyền truy cập cần thiết khi phục hồi không? |
| Thời gian phục hồi | Đã đo trong diễn tập thay vì chỉ ước lượng chưa? |
| Dữ liệu phát sinh sau backup | Có chấp nhận mất dữ liệu trong khoảng đó và xử lý tiếp thế nào? |

Realm export có thể hữu ích cho một số mục đích, nhưng không nên thay cho backup database và kế hoạch phục hồi toàn hệ thống. Cần kiểm tra phạm vi dữ liệu được export, tính nhất quán và những trạng thái không được giữ lại.

### Đổi lại image chưa chắc là rollback hợp lệ

Nếu node mới đã migrate database, khởi động image cũ trên cùng database không phải thao tác an toàn mặc định. Kịch bản phục hồi cần khôi phục trạng thái tương thích, kiểm soát các node còn chạy và xác nhận không có hai nhóm instance ghi vào dữ liệu ngoài mô hình được hỗ trợ.

Phục hồi database về thời điểm cũ cũng có thể làm mất người dùng mới, đổi mật khẩu, cấu hình client hoặc thay đổi quyền sau thời điểm backup. Phải xác định RPO, quyết định dừng ghi nếu cần và cách xử lý dữ liệu phát sinh; không coi backup như một nút hoàn tác không có hệ quả.

## 9. Chọn rolling hay recreate bằng bằng chứng tương thích

Không phải mọi cập nhật Keycloak đều được chạy xen kẽ node cũ và mới. Khả năng rolling phụ thuộc phiên bản, cấu hình, provider, tính năng và đường nâng cấp.

Tài liệu hiện hành có công cụ `update-compatibility` để sinh metadata ở deployment cũ và kiểm tra với deployment mới. Các phiên bản hỗ trợ rolling patch update vẫn có điều kiện riêng; cần dùng kết quả công cụ và tài liệu của đúng bản. [Keycloak — Checking update compatibility](https://www.keycloak.org/server/update-compatibility).

Ví dụ các lệnh ở hai artifact tương ứng:

```bash
# Chạy bằng phiên bản cũ với đủ cấu hình của deployment cũ.
bin/kc.sh update-compatibility metadata --file=/secure/update/previous.json

# Chạy bằng phiên bản mới với đủ cấu hình dự kiến của deployment mới.
bin/kc.sh update-compatibility check --file=/secure/update/previous.json
```

Lệnh cần đúng nguồn cấu hình, biến môi trường và build/runtime options liên quan. Thiếu cấu hình có thể làm kết quả không phản ánh deployment thực tế. Tùy artifact, lệnh cũng có thể tác động quy trình build nếu không dùng đúng chế độ tối ưu hóa; thực hiện trong môi trường công cụ được chuẩn bị cho việc kiểm tra.

Không tự phân tích cấu trúc metadata nội bộ như một API ổn định. Dùng hợp đồng kết quả và exit code của công cụ theo tài liệu phiên bản; bảo vệ file metadata theo nội dung cấu hình mà nó có thể tiết lộ.

| Chiến lược | Khi nào cân nhắc? | Điều kiện cốt lõi |
|---|---|---|
| Rolling | Thay đổi được hỗ trợ chạy xen kẽ | Đủ replica/dung lượng, readiness, drain và tương thích thực sự |
| Recreate | Thay đổi không tương thích giữa node cũ/mới | Dừng toàn bộ node cũ trước khi khởi tạo deployment mới theo hướng dẫn |
| Blue/green hoặc canary | Khi kiến trúc dữ liệu và giao thức cho phép | Không được suy ra an toàn chỉ từ việc tách Deployment hoặc hostname |

Một canary dùng chung database với bản cũ vẫn có thể migrate database hoặc thay trạng thái chung. Hai nhóm node ở hai Deployment không tự tách được rủi ro dữ liệu. Canary an toàn cần nằm trong mô hình được hỗ trợ, hoặc thử ở môi trường có dữ liệu biệt lập phù hợp.

### Khi dùng Operator

Keycloak Operator có các chiến lược cập nhật và cơ chế kiểm tra tự động trong những phiên bản hỗ trợ. `Auto` có thể chọn rolling hoặc recreate dựa trên kết quả tương thích; ép chiến lược thủ công chuyển trách nhiệm quyết định sang người vận hành. Readiness của load balancer và graceful shutdown vẫn cần hoạt động đúng. [Keycloak Operator — Rolling updates](https://www.keycloak.org/operator/rolling-updates).

Không ép rolling chỉ để tránh cửa sổ downtime nếu bản nâng cấp không hỗ trợ chạy xen kẽ. Mục tiêu là giữ tính đúng của xác thực và dữ liệu, đồng thời giảm gián đoạn trong phạm vi kiến trúc cho phép.

## 10. Bộ kiểm thử cần bám theo luồng danh tính đang dùng

Môi trường thử nên giống production ở những đặc điểm ảnh hưởng tương thích: database engine, proxy/TLS, feature, provider, cấu trúc realm và topology cần thiết. Dữ liệu thử phải được bảo vệ hoặc tổng hợp phù hợp; không sao chép secret và dữ liệu người dùng production một cách tùy tiện.

| Nhóm kiểm thử | Ví dụ cần kiểm tra |
|---|---|
| Đăng nhập OIDC | Authorization Code với cơ chế bảo vệ đang dùng, callback và trao đổi code |
| Token | Issuer, audience, thuật toán, claim/role và validation ở API |
| Phiên | Phiên đang tồn tại, refresh token, logout, timeout và offline access nếu dùng |
| MFA/passwordless | OTP, WebAuthn/passkey hoặc luồng xác thực tăng cường đang triển khai |
| Liên kết danh tính | Đăng nhập broker, token endpoint, UserInfo/JWKS và liên kết tài khoản |
| SAML | Đăng nhập, chữ ký, metadata, logout và binding đang sử dụng |
| User federation | LDAP bind, tìm kiếm, đồng bộ và quy tắc thuộc tính cần thiết |
| Phân quyền | Realm/client role, group, composite và policy nghiệp vụ quan trọng |
| Quản trị tự động | Tạo/cập nhật client hoặc user bằng các công cụ thực tế |
| Vận hành | Health, metrics, log, backup, graceful shutdown và routing |

Không chỉ kiểm tra trang đăng nhập hoặc token mới. Bản cập nhật có thể tác động các phiên đã có, thao tác refresh, tài khoản đặc quyền hoặc một luồng SAML ít được dùng nhưng quan trọng.

### Kiểm thử thay đổi bảo mật có chủ đích

Nếu advisory nói một giá trị đầu vào nay bị từ chối, kiểm tra cả giá trị bị từ chối và luồng hợp lệ. Khi một automation thiếu quyền theo chính sách mới, sửa mô hình quyền có chủ đích; không cấp quyền quản trị rộng để làm test xanh nhanh.

Không chạy mã khai thác từ nguồn không xác định trên production để “xác nhận đã vá”. Dùng phép thử phòng thủ hoặc tái hiện an toàn trong môi trường kiểm thử được quản trị và phù hợp advisory.

### Kiểm thử dung lượng và thời gian

Đo thời gian startup/migration, sử dụng tài nguyên, độ trễ cấp token, tỷ lệ lỗi và kết nối database. Với rolling, xác nhận cụm còn đủ dung lượng khi mất một node và thời gian ổn định giữa các bước.

Một thay đổi thuật toán, validation hoặc cache có thể làm chi phí xử lý khác trước. Dùng số liệu baseline để phân biệt thay đổi có chủ đích với suy giảm ngoài dự kiến.

## 11. Runbook triển khai cần có điểm dừng rõ

Một runbook có thể tổ chức theo các chặng:

1. Xác nhận artifact, advisory, ma trận tương thích và kết quả kiểm thử.
2. Kiểm tra baseline production, dung lượng và tình trạng các phụ thuộc.
3. Hoàn thành backup và xác nhận điều kiện phục hồi.
4. Kiểm soát các thay đổi đồng thời và thông báo phạm vi ảnh hưởng cần thiết.
5. Áp dụng chiến lược rolling/recreate đã được xác định.
6. Chờ readiness, kiểm tra luồng và theo dõi trước bước tiếp theo.
7. Xác nhận toàn bộ instance đã chuyển phiên bản.
8. Theo dõi sau cập nhật và đóng thay đổi bằng bằng chứng.

Các điểm dừng cần quy định trước, ví dụ:

| Dấu hiệu | Quyết định có thể cần |
|---|---|
| Migration lỗi hoặc vượt cửa sổ cho phép | Ngừng tiến trình triển khai tiếp, đánh giá trạng thái dữ liệu và phương án phục hồi |
| Node mới chưa ready hoặc không vào cluster | Không tiếp tục thay node còn lại |
| Luồng quan trọng thất bại | Dừng mở rộng rollout và điều tra theo bằng chứng |
| Tỷ lệ lỗi/độ trễ vượt ngưỡng đã định | Giữ trạng thái hiện tại, giảm tải hoặc phục hồi theo runbook |
| Không xác minh được backup cần thiết | Chưa bắt đầu bước có thể thay đổi dữ liệu không đảo ngược |

Startup probe thành công chưa đủ để đưa traffic. Cần readiness và kiểm tra chức năng phù hợp. Khi rút node, load balancer phải ngừng gửi request mới và cho phép drain/graceful shutdown theo khả năng triển khai.

Không đồng thời thay schema database, topology mạng và chính sách token nếu không có lý do và phép thử cho tổ hợp đó. Giảm số thay đổi độc lập trong một đợt giúp xác định nguyên nhân và phạm vi phục hồi rõ hơn.

## 12. Quản lý cập nhật các phụ thuộc hạ tầng

### Database và cache

Kiểm tra ma trận được hỗ trợ ở cả trước và sau thay đổi. Xác định liệu phải cập nhật một phụ thuộc trước Keycloak hay giữ phiên bản giao nhau để thực hiện từng bước.

Patch database có thể cần failover hoặc restart. Kiểm thử lại kết nối TLS, giới hạn pool và thời gian reconnect. Với cache/cluster, kiểm tra khả năng kết nối giữa các node, discovery và ảnh hưởng việc thay phiên bản hoặc policy mạng.

### Proxy, DNS và certificate

Một bản cập nhật ingress có thể đổi cách xử lý forwarded headers, source IP, timeout hoặc rewrite. CA bundle mới có thể loại một CA cũ; certificate mới có thể thiếu SAN mà collector hoặc backend đang dùng.

Kiểm thử lại discovery URL, issuer, callback, origin, backend TLS và đường management. Với DNS, xem xét cache, TTL, failover và các allowlist egress phụ thuộc hostname.

### Hệ điều hành và node

Thay node có thể làm mất instance, thay địa chỉ nguồn hoặc tạo thời gian ngừng Pod. Kế hoạch bảo trì cần giữ dung lượng và phân bố phù hợp, cùng chính sách disruption và drain của nền tảng.

Không coi update node hoàn thành là update mọi container, hoặc ngược lại. Hai lớp có inventory và bằng chứng riêng.

### Certificate, secret và hệ thống liên kết

Gia hạn certificate hoặc xoay secret là thay đổi có thể ảnh hưởng kết nối dù không đổi binary. Ghi thời điểm có hiệu lực, thời gian chồng lấn, cách đọc lại và nguồn cấp cho từng instance.

Phối hợp lịch cập nhật với LDAP, SMTP và IdP ngoài. Kiểm tra yêu cầu TLS/giao thức mới của nhà cung cấp bằng môi trường thử hoặc phương án xác minh đã thống nhất, không chờ đến lần đăng nhập lỗi đầu tiên.

## 13. Khi cần vá khẩn nhưng còn phụ thuộc chưa sẵn sàng

Một cập nhật khẩn vẫn cần artifact cụ thể, người chịu trách nhiệm, tập kiểm thử tập trung và phương án phục hồi. Có thể rút ngắn đường đi, nhưng không bỏ qua việc xác định trạng thái database hoặc khả năng chạy xen kẽ.

Biện pháp giảm thiểu tạm thời có thể gồm giới hạn đường truy cập, tắt chức năng không thiết yếu được advisory xác định, hạn chế người được sửa cấu hình hoặc thu hẹp egress. Hiệu quả phải gắn với đường ảnh hưởng thực tế.

Không giảm bảo vệ nền tảng để bù lỗi tương thích: tắt xác minh TLS, bỏ kiểm tra audience/chữ ký, mở toàn bộ proxy trust hoặc cấp quyền admin rộng có thể tạo rủi ro mới lớn hơn.

Nếu phải chấp nhận trì hoãn, ghi rõ:

- Lý do chưa thể cập nhật và phụ thuộc đang chặn.
- Phạm vi ảnh hưởng cùng đánh giá mức phơi bày.
- Biện pháp tạm thời và bằng chứng kiểm chứng.
- Chủ sở hữu, thời hạn và điều kiện kết thúc ngoại lệ.
- Cách giám sát khi điều kiện ảnh hưởng thay đổi.

Ngoại lệ cần được xem xét lại khi mở thêm endpoint, bật feature hoặc thay quyền quản trị. Điều từng làm giảm rủi ro có thể không còn đúng sau một thay đổi khác.

## 14. Xác nhận hoàn thành bằng trạng thái đang chạy

Sau rollout, đối chiếu inventory thực tế với artifact mục tiêu trên mọi instance, replica dự phòng và môi trường có liên quan. Kiểm tra registry, manifest và tiến trình để tránh việc một node cũ được scheduler tạo lại từ cấu hình chưa cập nhật.

Bằng chứng hoàn thành nên gồm:

| Bằng chứng | Mục đích |
|---|---|
| Digest/checksum và revision triển khai | Biết chính xác artifact đã chạy |
| Danh sách instance/phiên bản thực tế | Xác nhận không còn node cũ ngoài dự kiến |
| Kết quả kiểm thử sau rollout | Xác nhận luồng quan trọng còn hoạt động |
| Baseline và số liệu sau thay đổi | Phát hiện suy giảm hoặc lỗi tăng |
| Kết quả quét artifact mới | Xác nhận bản vá hoặc trạng thái finding được cập nhật |
| Log migration/rollout và quyết định ngoại lệ | Có căn cứ điều tra và audit |
| Thời hạn giữ backup/artifact cũ | Phục hồi trong phạm vi cần thiết và quản lý dữ liệu |

Không chỉ nhìn finding biến mất khỏi dashboard. Có thể scanner chưa chạy lại, target không còn được thu thập hoặc finding bị suppress. Cần biết thay đổi nào đã sửa lỗi và artifact nào chứa thay đổi đó.

Thời gian theo dõi phải bao phủ những luồng có chu kỳ khác nhau: refresh token, phiên dài, tác vụ đồng bộ, rotation hoặc tích hợp ít dùng. Chọn khoảng theo dõi dựa trên chức năng thực tế thay vì kết luận ngay sau một lần đăng nhập thành công.

## 15. Duy trì quy trình cập nhật lâu dài

Một chương trình cập nhật có thể quản lý bằng các chỉ số như:

- Thời gian từ khi nhận advisory đến khi xác định phạm vi ảnh hưởng.
- Thời gian triển khai bản sửa theo từng mức ưu tiên nội bộ.
- Số deployment/instance còn artifact ngoài baseline.
- Số ngoại lệ quá hạn và thành phần sắp hết hỗ trợ.
- Tỷ lệ triển khai thành công và thời gian phục hồi đã diễn tập.
- Tỷ lệ artifact có inventory, nguồn cung cấp và bằng chứng kiểm thử đầy đủ.

Các chỉ số cần hỗ trợ xử lý tồn đọng, không khuyến khích đóng finding thiếu bằng chứng. Định kỳ diễn tập nâng cấp và phục hồi trên môi trường đại diện để quy trình không chỉ tồn tại trên tài liệu.

Quản lý cập nhật bảo mật hiệu quả là một vòng lặp: biết mình đang chạy gì, xác định cần thay gì, thử tổ hợp tương thích, triển khai bằng runbook và xác nhận kết quả trên từng instance. Khi Keycloak và các phụ thuộc được quản lý trong cùng bức tranh, nền tảng danh tính có thể nhận bản vá đều đặn mà vẫn giữ tính đúng của đăng nhập, phân quyền và dữ liệu.
