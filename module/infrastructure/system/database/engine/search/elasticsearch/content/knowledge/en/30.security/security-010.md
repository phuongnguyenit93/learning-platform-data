# Kiểm tra tính năng bảo mật theo phiên bản, giấy phép và loại triển khai

Elasticsearch có nhiều khả năng bảo mật, nhưng không phải mọi khả năng đều xuất hiện trong mọi phiên bản, gói thuê bao hoặc mô hình triển khai. Một cấu hình có thể hợp lệ trên cluster self-managed nhưng không áp dụng được trên Elastic Cloud Serverless; một API có thể tồn tại trong phiên bản đang chạy nhưng bị giới hạn bởi license; một hướng dẫn TLS của ECK có thể yêu cầu phiên bản operator mới hơn phiên bản Elasticsearch mà người vận hành quen dùng.

Vì vậy, trước khi thiết kế hoặc bật một tính năng bảo mật, cần xác minh đồng thời bốn yếu tố: phiên bản Elasticsearch và các thành phần liên quan, license hoặc feature tier hiện tại, loại triển khai, và quyền của tài khoản thực hiện thao tác. Bài học này hướng dẫn cách lập ma trận tương thích, kiểm tra bằng API, đọc đúng tài liệu theo phiên bản và xử lý những khác biệt giữa self-managed, ECK, Elastic Cloud Hosted và Elastic Cloud Serverless.

## 1. Vì sao phải kiểm tra nhiều điều kiện?

Một tính năng bảo mật có thể bị chi phối bởi nhiều lớp:

- **Phiên bản sản phẩm:** API, setting, cơ chế xác thực hoặc cách cấu hình có thể được thêm mới, đổi tên, thay đổi mặc định hoặc bị loại bỏ qua các bản phát hành.
- **License/subscription:** một số tính năng có sẵn trong Basic, một số yêu cầu gói cao hơn hoặc trial đang hoạt động. Tên gói và quyền lợi cũng có thể thay đổi theo thời gian.
- **Loại triển khai:** self-managed cho phép quản trị node và file cấu hình; ECK để Kubernetes operator quản lý một số tài nguyên; Elastic Cloud Hosted giới hạn một phần cấu hình; Serverless quản lý hạ tầng và một số cơ chế xác thực ở cấp organization/project.
- **Quyền của principal:** tính năng có thể được hỗ trợ và license hợp lệ nhưng user hoặc API key đang dùng không có cluster privilege, index privilege hay quyền quản trị tương ứng.
- **Thành phần tích hợp:** Kibana, ECK, Elastic Agent, Logstash, Beats, Java API Client và các integration có thể có yêu cầu phiên bản riêng.

Do đó, câu hỏi “Elasticsearch có hỗ trợ tính năng này không?” chưa đủ. Cần trả lời rõ: tính năng nào, trên phiên bản nào, license nào, loại triển khai nào, qua API hay giao diện nào, và tài khoản nào được phép cấu hình hoặc sử dụng.

## 2. Phân biệt các lớp phiên bản, license và deployment

### 2.1. Phiên bản Elasticsearch và phiên bản thành phần

Phiên bản Elasticsearch quyết định API và setting mà cluster hiểu. Tuy nhiên, khi một tính năng đi qua nhiều thành phần, cần kiểm tra thêm phiên bản của các thành phần đó:

- Elasticsearch và Kibana nên được triển khai theo ma trận tương thích của Elastic.
- ECK có vòng đời phiên bản riêng. Phiên bản operator quyết định những trường trong Custom Resource, cách tạo Secret và khả năng tự động cấu hình certificate.
- Elastic Agent, Fleet Server, Beats, Logstash và APM Server có thể cần phiên bản tối thiểu để hỗ trợ một cơ chế xác thực hoặc TLS mới.
- Java API Client có phiên bản phát hành riêng. Cần xác nhận API mà client sinh mã hỗ trợ và khả năng tương thích với cluster đích.

Kiểm tra phiên bản cluster:

```http
GET /
```

Response có các trường như `version.number`, `version.build_flavor` và `version.build_type`. Ghi lại chính xác phiên bản đang chạy, không chỉ ghi “8.x” hoặc “9.x”. Khi làm việc với ECK, kiểm tra riêng phiên bản operator và trường `spec.version` của resource Elasticsearch. Với Elastic Cloud, xem phiên bản stack/project trong Cloud Console hoặc API quản trị tương ứng.

### 2.2. License và subscription

License quyết định một số tính năng nào được phép sử dụng và mức hỗ trợ đi kèm. Trong self-managed Elasticsearch, license được áp dụng ở cấp cluster. Với Elastic Cloud, Elastic Cloud Enterprise (ECE) và Elastic Cloud on Kubernetes (ECK), subscription được quản lý ở cấp organization hoặc orchestrator theo mô hình sản phẩm. Với Serverless, subscription của organization chủ yếu xác định mức hỗ trợ; tính năng của project phụ thuộc feature tier và add-on của từng project.

Các tên thường gặp trong hệ sinh thái self-managed gồm Basic, Gold, Platinum và Enterprise; có thể có trial. Một số gói cũ đã ngừng bán hoặc chỉ còn áp dụng cho khách hàng hiện hữu. Không nên dùng một bảng giá hoặc ma trận tính năng cũ để kết luận cho cluster hiện tại.

Kiểm tra license của cluster self-managed:

```http
GET _license
```

Các trường thường cần ghi nhận gồm `type`, `status`, `issued_to`, `expiry_date` và `max_nodes` nếu response có cung cấp. `status` cho biết license đang ở trạng thái hợp lệ hay đã hết hạn. API này không thay thế việc đối chiếu ma trận subscription hiện hành và không tự chứng minh rằng mọi tính năng mong muốn đều dùng được.

Nếu đang dùng trial, ghi rõ ngày hết hạn và kế hoạch sau khi trial kết thúc. Không thiết kế quy trình production dựa trên một tính năng chỉ hoạt động trong giai đoạn trial mà chưa có subscription phù hợp.

### 2.3. Loại triển khai

| Loại triển khai | Quyền kiểm soát | Cách quản lý bảo mật cần chú ý |
|---|---|---|
| Self-managed | Tự quản lý node, file cấu hình, certificate, network và nâng cấp | Tự thiết kế TLS, realm, role, audit, secret storage và quy trình xoay vòng certificate |
| ECK trên Kubernetes | Quản lý Elasticsearch bằng Custom Resource và Kubernetes; operator điều phối lifecycle | ECK tự tạo TLS và Secret mặc định; thay đổi cấu hình theo trường ECK hỗ trợ, tránh ghi đè tài nguyên do operator quản lý |
| Elastic Cloud Hosted (ECH) | Elastic quản lý hạ tầng; người dùng quản lý deployment trong giới hạn dịch vụ | Security và TLS được cấu hình mặc định; một số cấu hình node/certificate bị giới hạn; kiểm tra khả năng theo deployment và region |
| Elastic Cloud Enterprise (ECE) | Orchestrator quản lý deployment trên hạ tầng do tổ chức vận hành | Tách bảo mật của deployment khỏi bảo mật của chính ECE orchestrator; license và cấu hình được quản lý theo ECE |
| Elastic Cloud Serverless | Elastic quản lý hạ tầng, node, shard và nâng cấp | Quản lý người dùng ở organization/project; không có cấu hình realm Elasticsearch ở cấp deployment và không truy cập node để chỉnh setting |

Một số khả năng bảo mật được nhà cung cấp quản lý tự động. Điều đó không có nghĩa ứng dụng được miễn kiểm tra xác thực, quyền truy cập, network policy, secret, log hoặc quy trình quản trị danh tính.

## 3. Đọc ma trận tính năng bảo mật theo license

Không nên học thuộc một danh sách tính năng gắn cố định với một tên license. Elastic có thể điều chỉnh tên gói, quyền lợi và phạm vi sản phẩm theo thời gian. Hãy dùng trang Elastic subscriptions và tài liệu đúng phiên bản làm nguồn quyết định cuối cùng.

Bảng dưới đây là cách phân nhóm để bắt đầu kiểm tra; đây không phải bảng cấp quyền thay thế subscription matrix chính thức:

| Nhóm tính năng | Nội dung cần kiểm tra | Câu hỏi khi xác minh |
|---|---|---|
| Bảo vệ nền tảng | TLS, authentication, RBAC, native/file user, API keys | Cluster có security enabled không? Tính năng nền có nằm trong license/deployment hiện tại không? |
| Tích hợp danh tính | LDAP, Active Directory, PKI, SAML, OIDC, Kerberos, JWT, custom realms | Cơ chế realm hoặc SSO có yêu cầu subscription cụ thể không? Deployment có cho cấu hình realm đó không? |
| Giới hạn dữ liệu | Document-level security (DLS), field-level security (FLS), attribute-based access control (ABAC) | Feature có trong subscription và được hỗ trợ trên loại triển khai này không? |
| Kiểm toán | Elasticsearch audit logging, Kibana audit logging, audit trail của Cloud | Đang cần audit sự kiện ở cluster, Kibana, organization hay project? Gói nào cung cấp đúng loại log đó? |
| Bảo vệ mạng | IP filtering, private connectivity, mTLS | Đây là tính năng ở Elasticsearch, Cloud network layer hay Kubernetes ingress? Có phụ thuộc region hoặc phiên bản operator không? |
| Bảo vệ dữ liệu lưu trữ | Encryption at rest, customer-managed encryption key, FIPS mode | Nhà cung cấp mã hóa mặc định hay khách hàng cần bật? Có yêu cầu gói, phần cứng hoặc chứng nhận cụ thể không? |
| Liên cụm | Advanced security cho remote cluster, API-key-based cross-cluster access | Cả hai cluster có hỗ trợ security model tương thích và subscription phù hợp không? |

### 3.1. Một số điểm thường bị nhầm

- TLS, authentication và role-based access control là nhóm khả năng nền tảng của Elastic Stack. Với các phiên bản hiện đại, security thường được bật và cấu hình tự động khi điều kiện khởi tạo đáp ứng; vẫn cần xác minh thực tế trên cluster.
- Audit logging của Elasticsearch là tính năng có điều kiện subscription. Audit trail của Elastic Cloud organization/project là một nguồn log khác, không thể mặc định coi hai loại log là tương đương.
- DLS/FLS, ABAC, external realms và SSO có điều kiện subscription hoặc feature tier. Cần kiểm tra từng cơ chế cụ thể thay vì suy từ việc native user và RBAC đang hoạt động.
- API keys có thể được hỗ trợ trong nhiều loại license/deployment, nhưng loại API key, phạm vi quyền và endpoint quản lý khác nhau giữa Elasticsearch API key và Elastic Cloud API key.
- Encryption at rest có thể do hạ tầng Cloud cung cấp tự động; khả năng dùng customer-managed key hoặc cấu hình FIPS có điều kiện riêng.

Nếu trang subscription hiển thị một tính năng có trong gói cao hơn, cần xác minh gói đó đang áp dụng cho đúng cluster hoặc project. Một license hợp lệ ở organization không có nghĩa mọi project Serverless đều tự động có mọi add-on.

## 4. Khác biệt bảo mật giữa các loại triển khai

### 4.1. Self-managed Elasticsearch

Self-managed cung cấp quyền kiểm soát sâu nhất. Người vận hành chịu trách nhiệm bật và cấu hình security, tạo CA/certificate, bảo vệ transport và HTTP, quản lý realm, role, user, API key, secure settings, audit log, firewall, backup và nâng cấp.

Từ Elasticsearch 8.x, quá trình khởi tạo bảo mật được tự động hóa trong nhiều tình huống cài đặt mới: security được bật, mật khẩu `elastic` được tạo và TLS có thể được cấu hình tự động. Tuy nhiên, không phải mọi cách cài đặt hoặc nâng cấp đều chạy cùng luồng tự động. Cần kiểm tra log khởi động và trạng thái thực tế, đặc biệt với cluster nhiều node, cluster nâng cấp từ phiên bản cũ, cài đặt package/container tùy chỉnh hoặc cấu hình certificate riêng.

Kiểm tra trạng thái danh tính hiện tại:

```http
GET _security/_authenticate
```

Response giúp xác nhận principal đang được xác thực, realm hoặc cơ chế xác thực nếu được cung cấp, cùng role liên quan. Nó không chứng minh rằng TLS đã được xác minh đúng ở phía client; TLS cần được kiểm tra riêng bằng endpoint, CA và cấu hình client.

### 4.2. Elastic Cloud on Kubernetes (ECK)

ECK triển khai Elasticsearch trên Kubernetes và tự động cấu hình basic authentication cùng TLS cho các tài nguyên do operator quản lý. Operator tạo certificate và Kubernetes Secret, cấu hình Kibana kết nối an toàn, đồng thời có thể tự xoay vòng certificate do ECK tạo.

Khi tùy chỉnh bảo mật trên ECK:

- Đọc tài liệu ECK đúng phiên bản trước khi thêm trường vào Custom Resource.
- Dùng Kubernetes Secret cho secure settings và certificate; không commit private key hoặc password vào Git.
- Kiểm tra resource nào do operator quản lý. Sửa trực tiếp file trong Pod thường không bền vững vì operator có thể tái tạo Pod hoặc reconcile cấu hình.
- Nếu dùng CA riêng hoặc `cert-manager`, xác định rõ ai chịu trách nhiệm cấp phát, phân phối, trust và xoay vòng certificate.
- Kiểm tra compatibility giữa ECK, Elasticsearch, Kibana và các workload kết nối.

Ví dụ cấu hình ECK hiện đại có thể tự bật TLS qua trường `spec.http.tls`; cấu trúc chính xác phải theo CRD của phiên bản operator đang cài. Một số tính năng mới chỉ xuất hiện ở ECK release cụ thể. Chẳng hạn, tài liệu ECK hiện hành ghi nhận cấu hình Elasticsearch yêu cầu HTTP client certificate (mTLS) từ ECK 3.4 trở lên và yêu cầu Enterprise license hoặc Enterprise trial. Hỗ trợ tự động tạo client certificate cho các thành phần Elastic kết nối cũng có khác biệt giữa ECK 3.4 và 3.5+. Đây là ví dụ điển hình cho việc phải kiểm tra cả operator version, component version và license.

### 4.3. Elastic Cloud Hosted (ECH)

Elastic Cloud Hosted quản lý hạ tầng và bảo vệ các kênh liên lạc mặc định. Người dùng vẫn cần cấu hình user, role, API key, SSO, IP filter và private connectivity theo kiến trúc ứng dụng. Cloud Console cung cấp các điểm quản lý phù hợp với dịch vụ.

Không nên áp dụng hướng dẫn self-managed yêu cầu chỉnh `elasticsearch.yml`, truy cập node filesystem hoặc cài plugin tùy chỉnh nếu ECH không hỗ trợ thao tác đó. Một số cấu hình TLS do Elastic quản lý; ví dụ endpoint ECH không hỗ trợ tùy chỉnh SSL certificate theo cách self-managed. Cần kiểm tra giới hạn deployment và tính năng của region/plan trước khi thiết kế custom domain hoặc certificate.

### 4.4. Elastic Cloud Serverless

Serverless có mô hình danh tính khác cluster self-managed hoặc ECH. Người dùng được quản lý ở cấp Elastic Cloud organization; Serverless không cung cấp Elasticsearch authentication realms. Quyền được điều khiển qua organization roles và project-level custom roles. Ứng dụng có thể dùng Serverless project API key cho quyền trong project; Elastic Cloud API key dùng cho tác vụ quản trị organization hoặc project tùy phạm vi được cấp.

Serverless quản lý node, shard, nâng cấp và nhiều hoạt động vận hành. Vì vậy:

- Không tìm cách chỉnh `elasticsearch.yml`, node setting hoặc realm trên project.
- Không giả định có thể tạo native user hay LDAP realm như ECH/self-managed.
- Phân biệt project API key với Cloud API key; chọn quyền API access đúng nhu cầu.
- Kiểm tra feature tier và add-on của project thay vì chỉ xem subscription organization.
- Dùng audit trail phù hợp của Serverless/Cloud; không giả định có Elasticsearch audit logging giống cluster tự quản lý.

## 5. Quy trình xác minh một tính năng bảo mật

Áp dụng quy trình sau trước khi đưa tính năng vào thiết kế, tài liệu triển khai hoặc tiêu chí nghiệm thu.

### Bước 1: Mô tả yêu cầu thật cụ thể

Ví dụ, “cần SSO” chưa đủ. Hãy xác định:

- Người dùng đăng nhập Kibana, Elasticsearch API hay cả hai?
- Nhà cung cấp danh tính là SAML, OpenID Connect, Kerberos, LDAP hay JWT?
- Cần đồng bộ group/attribute nào sang role?
- Có cần service account hoặc API key cho ứng dụng không?
- Cần audit login, thay đổi role, truy cập dữ liệu hay hành động ở Cloud Console?

Tương tự, “cần mã hóa” phải phân biệt TLS trên HTTP, TLS giữa node, mã hóa snapshot, mã hóa ổ đĩa và customer-managed key.

### Bước 2: Thu thập thông tin môi trường

Ghi lại phiên bản Elasticsearch, Kibana, ECK hoặc agent liên quan; loại triển khai; region/project; license/subscription và ngày hết hạn nếu có. Không đưa password, API key hoặc private key vào báo cáo.

### Bước 3: Đọc đúng tài liệu phiên bản

Chọn documentation version tương ứng với cluster. Đọc phần feature availability, prerequisites, license, deployment limitations, API reference, breaking changes và deprecation notes. Nếu tính năng cần Kibana hoặc ECK, đọc tài liệu của chính thành phần đó.

Không dùng trang `/current/` như bằng chứng duy nhất cho cluster cũ. Trang current mô tả phiên bản mới nhất và có thể chứa setting hoặc API mà cluster cũ chưa hỗ trợ.

### Bước 4: Đối chiếu subscription và deployment

Tra ma trận subscription chính thức. Sau đó mở bảng so sánh deployment để xác định dịch vụ có cho phép cấu hình tính năng hay không. Nếu dùng Serverless, kiểm tra feature tier/add-on của project. Nếu dùng ECK, kiểm tra operator version và các trường CRD được hỗ trợ.

### Bước 5: Kiểm tra quyền của tài khoản

Xác định user/API key đang gọi API có đủ quyền hay không. Một lỗi `403` có thể do thiếu privilege, không phải license. Kiểm tra principal, role và effective privileges trước khi kết luận feature không được hỗ trợ.

### Bước 6: Thử trên môi trường kiểm thử

Tạo một kiểm thử nhỏ có thể lặp lại: cấu hình tính năng, gọi API tương ứng, xác minh hành vi được mong đợi, kiểm tra log và thử bằng một principal không có quyền. Ghi nhận lỗi chính xác cùng response body. Không thử bật tính năng mới trực tiếp trên production nếu thao tác có thể làm gián đoạn xác thực hoặc khóa quyền quản trị.

### Bước 7: Lưu kết luận có thể kiểm chứng

Ghi rõ phiên bản, loại triển khai, license/tier, tài liệu tham chiếu, API hoặc cấu hình đã thử, kết quả, ngày kiểm tra và giới hạn còn lại. Khi nâng cấp hoặc thay subscription, chạy lại ma trận.

## 6. Các API hữu ích khi kiểm tra

| API | Mục đích | Giới hạn cần nhớ |
|---|---|---|
| `GET /` | Xác nhận phiên bản và build Elasticsearch | Không cho biết license hoặc deployment feature tier |
| `GET /_license` | Xem loại và trạng thái license cluster self-managed | Không thay thế subscription matrix hoặc Cloud project tier |
| `GET /_security/_authenticate` | Xem principal hiện tại đã được xác thực như thế nào | Không xác nhận đầy đủ quyền trên mọi index |
| `GET /_security/user/_privileges` | Xem effective privileges của principal hiện tại | Chỉ phản ánh principal thực hiện request |
| `GET /_security/role` | Kiểm tra các role mà principal có quyền xem | Không tự chứng minh role mapping từ IdP đang hoạt động đúng |
| `GET /_nodes/settings?include_defaults=true` | Kiểm tra setting node có thể đọc qua API | Một số secure setting không được trả về; managed deployment có thể giới hạn |
| Cloud Console / Cloud API | Xác nhận deployment, project, region, subscription hoặc feature tier | Cloud API key cần đúng API access level và role |

Ví dụ kiểm tra principal và quyền hiện tại:

```http
GET _security/_authenticate
GET _security/user/_privileges
```

Nếu một API trả `403`, kiểm tra user đang gọi, role mapping và privilege cần thiết. Nếu API trả lỗi liên quan license hoặc tính năng không được phép, đối chiếu thông báo với subscription hiện tại. Không coi mọi lỗi `403`, `400` hoặc `404` là bằng chứng license không hợp lệ.

## 7. Đọc lỗi để phân biệt version, license, deployment và privilege

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| `unknown setting` hoặc `unknown field` | Setting/CRD field không tồn tại ở phiên bản đó, sai tên hoặc không được hỗ trợ trong deployment | Đối chiếu versioned docs, release notes và CRD schema |
| API trả `404` | Endpoint chưa tồn tại, sai route, API không được expose hoặc tài nguyên không tồn tại | Kiểm tra API reference và loại deployment; thử đúng endpoint theo phiên bản |
| `403 security_exception` | Thiếu cluster/index/application privilege hoặc policy từ chối | Kiểm tra `_authenticate`, effective privileges và role mapping |
| Thông báo feature/license operation không được phép | License hết hạn hoặc không bao gồm tính năng | Kiểm tra `GET _license`, subscription matrix và trạng thái trial |
| ECK từ chối resource hoặc không reconcile | CRD/operator chưa hỗ trợ field, resource không hợp lệ hoặc cấu hình xung đột với operator | Kiểm tra ECK release notes, events, status và CRD version |
| Cloud Console không có tùy chọn cấu hình | Tính năng bị managed service quản lý hoặc không được hỗ trợ ở deployment/region/plan đó | Đọc deployment comparison, restrictions và Cloud feature docs |
| Tính năng xuất hiện trong tài liệu nhưng API không có trên cluster | Đọc nhầm `/current/`, sai version, API ở thành phần khác hoặc tính năng thuộc add-on | Chọn đúng version docs và kiểm tra thành phần sở hữu API |

Thông báo lỗi chỉ là một phần bằng chứng. Kết luận nên dựa trên ít nhất ba nguồn: thông tin phiên bản/deployment, license hoặc feature tier, và response/log của thao tác kiểm thử.

## 8. Ví dụ: chọn phương án bảo mật cho ba môi trường

Một nhóm phát triển cần đáp ứng ba yêu cầu: người dùng đăng nhập tập trung, giới hạn dữ liệu theo tenant và lưu lại sự kiện quản trị.

### Phương án A: self-managed cluster

Nhóm có thể thiết kế realm phù hợp với subscription, ánh xạ danh tính vào role, dùng DLS/FLS nếu license cho phép, và bật audit logging nếu gói hiện tại bao gồm. Nhóm tự vận hành TLS, network boundary, lưu trữ log audit và xoay vòng certificate. Trước khi cam kết DLS/FLS hoặc audit, cần xác minh license trên cluster và kiểm thử API.

### Phương án B: ECK

Nhóm dùng ECK để quản lý certificate và Secret, cấu hình HTTP/transport TLS qua Custom Resource và dùng cơ chế xác thực được phiên bản ECK/Elasticsearch hỗ trợ. Nếu cần mTLS cho HTTP client, kiểm tra ECK 3.4+ và điều kiện Enterprise license trong tài liệu tương ứng. DLS/FLS và audit vẫn cần kiểm tra subscription của Elastic Stack; ECK không tự cấp quyền cho những tính năng license-gated.

### Phương án C: Serverless

Nhóm dùng organization SSO và project custom roles để quản lý người dùng, tạo project API key với quyền tối thiểu cho service. Vì Serverless không có Elasticsearch realms, không thể bê nguyên thiết kế LDAP/native realm từ self-managed sang. Với yêu cầu audit, cần xác định đúng Serverless audit trail hoặc Cloud audit trail được cung cấp cho project/organization; không giả định Elasticsearch audit logging cấu hình ở node có sẵn.

### Ma trận quyết định mẫu

| Yêu cầu | Self-managed | ECK | Serverless |
|---|---|---|---|
| TLS HTTP và transport | Tự cấu hình và xoay vòng | ECK quản lý mặc định, có tùy chọn tùy chỉnh được hỗ trợ | Elastic quản lý |
| Native/LDAP realm | Kiểm tra license và cấu hình realm | Tương tự Elasticsearch, nhưng cấu hình qua operator/Secret theo hướng dẫn | Không có Elasticsearch realms; dùng organization SSO |
| Project-level custom role | Role Elasticsearch theo cluster/index | Role Elasticsearch theo cluster/index | Có project custom roles |
| DLS/FLS | Kiểm tra subscription và version | Kiểm tra subscription và version | Kiểm tra project feature tier và khả năng cụ thể |
| Audit | Elasticsearch audit logging nếu subscription cho phép | Elasticsearch audit logging nếu subscription cho phép | Dùng audit trail của Serverless/Cloud phù hợp |
| mTLS HTTP client | Theo khả năng Elasticsearch version/license | Kiểm tra phiên bản ECK và Enterprise license | Kiểm tra khả năng được dịch vụ quản lý công bố |

Đây là ma trận hướng dẫn câu hỏi cần xác minh. Không triển khai dựa trên dấu check chung; luôn đối chiếu tài liệu và subscription hiện hành của môi trường thật.

## 9. Quản lý thay đổi khi nâng cấp hoặc đổi license

Một tính năng hoạt động hôm nay có thể thay đổi hành vi sau nâng cấp hoặc khi trial hết hạn. Trước mỗi lần nâng cấp:

1. Lập danh sách setting và API bảo mật đang dùng.
2. Đọc release notes, deprecation logs và breaking changes của từng phiên bản đi qua.
3. Kiểm tra compatibility giữa Elasticsearch, Kibana, ECK và agent/client.
4. Kiểm tra license hiện tại và license sau khi chuyển môi trường.
5. Kiểm thử login, role mapping, API key, DLS/FLS, audit, TLS trust và certificate rotation trong staging.
6. Chuẩn bị tài khoản quản trị dự phòng và quy trình rollback đã kiểm chứng.
7. Sau nâng cấp, chạy lại API kiểm tra và lưu bằng chứng.

Khi đổi license hoặc subscription, xác minh trạng thái license sau khi áp dụng, theo dõi log cảnh báo và kiểm tra lại những tính năng phụ thuộc gói. Không xóa cấu hình cũ chỉ vì giao diện không còn hiển thị tùy chọn; trước tiên xác định cấu hình đó còn được hỗ trợ, có hiệu lực và có cần migration hay không.

## 10. Checklist kiểm tra tính năng trước khi triển khai

**Thông tin môi trường**

- [ ] Đã ghi phiên bản Elasticsearch và build chính xác.
- [ ] Đã ghi phiên bản Kibana, ECK, Elastic Agent hoặc thành phần liên quan.
- [ ] Đã xác định self-managed, ECK, ECH, ECE hay Serverless.
- [ ] Đã xác nhận license/subscription, feature tier, add-on và ngày hết hạn nếu có.

**Tính năng**

- [ ] Đã mô tả yêu cầu bảo mật cụ thể và xác định thành phần sở hữu tính năng.
- [ ] Đã đọc documentation đúng phiên bản.
- [ ] Đã đối chiếu subscription matrix và deployment comparison.
- [ ] Đã kiểm tra prerequisites, region, managed-service limitations và API availability.
- [ ] Đã xác minh user/API key có quyền cần thiết.

**Kiểm thử và vận hành**

- [ ] Đã thử API/configuration trong staging và lưu response.
- [ ] Đã kiểm tra cả trường hợp có quyền và không có quyền.
- [ ] Đã xác minh TLS trust, certificate rotation và secret storage khi có liên quan.
- [ ] Đã có kế hoạch nâng cấp, gia hạn license và chạy lại ma trận.
- [ ] Đã ghi lại nguồn tài liệu, ngày xác minh và người chịu trách nhiệm.

## 11. Kết luận

Tính năng bảo mật của Elasticsearch được quyết định bởi phiên bản, license/subscription, loại triển khai và quyền của principal. Self-managed cung cấp quyền kiểm soát sâu nhưng yêu cầu đội vận hành tự chịu trách nhiệm cấu hình. ECK thêm lớp quản lý của Kubernetes operator; Elastic Cloud Hosted quản lý hạ tầng và giới hạn một số cấu hình; Serverless dùng mô hình organization/project và không cung cấp Elasticsearch realms.

Hãy bắt đầu từ yêu cầu cụ thể, thu thập version và deployment, kiểm tra license hoặc project tier, đọc tài liệu đúng phiên bản rồi thử bằng API trong staging. Lưu lại kết luận cùng bằng chứng để việc nâng cấp, đổi subscription hoặc chuyển deployment không làm mất những giả định bảo mật quan trọng.

## Tài liệu tham khảo chính thức

- [Security in the Elastic Stack](https://www.elastic.co/docs/deploy-manage/security)
- [Detailed deployment comparison](https://www.elastic.co/docs/deploy-manage/deploy/deployment-comparison)
- [Licenses and subscriptions](https://www.elastic.co/docs/deploy-manage/license)
- [Elastic Stack subscriptions](https://www.elastic.co/subscriptions)
- [Compare Elastic Cloud Hosted and Serverless](https://www.elastic.co/docs/deploy-manage/deploy/elastic-cloud/differences-from-other-elasticsearch-offerings)
- [ECK TLS certificates](https://www.elastic.co/docs/deploy-manage/security/eck-tls)
- [Elasticsearch client certificate authentication on ECK](https://www.elastic.co/docs/deploy-manage/security/k8s-es-client-certificate-auth)
- [Security settings in Elasticsearch](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings)
- [Elasticsearch license API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-license-get)
