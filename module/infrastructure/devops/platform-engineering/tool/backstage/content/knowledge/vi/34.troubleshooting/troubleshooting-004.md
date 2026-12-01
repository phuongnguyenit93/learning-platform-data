# Phân biệt lỗi 401, 403 và quyền của dịch vụ tích hợp

**Chương: Xử lý sự cố**

Bài học thuộc dịch vụ DEVOPS_BACKSTAGE. Backstage kết hợp Software Catalog, metadata ownership, Software Templates, TechDocs và plugin để cung cấp trải nghiệm tự phục vụ cho developer. Một thao tác trên portal có thể đi qua nhiều lớp xác thực và phân quyền: trình duyệt gọi Backstage backend, backend gọi plugin khác, rồi plugin gọi hệ thống bên ngoài như GitHub, Kubernetes, cloud storage hoặc CI/CD.

Khi gặp lỗi 401 hoặc 403, không nên vội cấp thêm quyền quản trị hay thay token ngẫu nhiên. Trước hết phải xác định **lớp nào trả lỗi**, danh tính nào đang được sử dụng và quyền nào đang được kiểm tra. HTTP 401 thường chỉ ra vấn đề xác thực; HTTP 403 thường chỉ ra yêu cầu đã bị từ chối theo chính sách truy cập. Tuy nhiên, proxy, WAF và nhà cung cấp bên ngoài có thể dùng mã trạng thái khác nhau, vì vậy cần đối chiếu response, log và request ID ở đúng tầng.

Bài thực hành này hướng dẫn phân biệt lỗi authentication và authorization, chẩn đoán danh tính người dùng với danh tính dịch vụ, kiểm tra permission policy/RBAC và khắc phục quyền tích hợp theo nguyên tắc least privilege.

## 1. Mô hình request và các trust boundary

Một thao tác trên Backstage có thể đi qua nhiều chặng:

~~~mermaid
flowchart LR
    U["Browser / User"] -->|"Session or user token"| B["Backstage backend"]
    B -->|"Plugin service token"| P["Backstage plugin API"]
    P -->|"Provider credential"| E["External system"]
    E --> P
    P --> B
    B --> U
    B -.-> A["Auth / Permission policy"]
    P -.-> A
    E -.-> I["External IAM / RBAC / scopes"]
~~~

Ví dụ người dùng mở TechDocs:

1. Browser gửi request đến Backstage backend.
2. Backend xác định user credentials hoặc session.
3. TechDocs backend tìm site trong publisher.
4. Backend gọi object storage bằng identity của backend.
5. Storage kiểm tra IAM policy và trả object.
6. Backstage trả nội dung cho browser.

Một lỗi 403 ở bước 4 có thể là quyền S3 của backend; lỗi 403 ở bước 2 có thể là permission policy của Backstage. Cùng mã HTTP nhưng cách sửa hoàn toàn khác.

Hãy phân biệt ba loại credential:

- **User credential:** đại diện người dùng đã đăng nhập.
- **Backstage service credential:** đại diện một plugin/backend service khi gọi plugin khác.
- **External integration credential:** token, app installation credential, cloud role hoặc service account dùng để gọi hệ thống bên ngoài.

Không dùng một loại token thay thế cho loại khác.

## 2. Ý nghĩa của HTTP 401 và 403

| Mã | Ý nghĩa thông thường | Câu hỏi chẩn đoán đầu tiên |
|---|---|---|
| 401 Unauthorized | Request thiếu credential hợp lệ hoặc credential không được chấp nhận | Token/session có được gửi, còn hạn và đúng issuer/audience không? |
| 403 Forbidden | Server hiểu request nhưng từ chối quyền truy cập | Identity đã được xác định chưa và policy/scope/role nào từ chối? |

Tên Unauthorized của HTTP 401 dễ gây nhầm. Trong thực tế, 401 thường là lỗi authentication. HTTP 403 thường là lỗi authorization.

Các nguyên nhân 401 thường gặp:

- Không gửi Authorization header hoặc cookie session.
- Token hết hạn, bị revoke hoặc sai định dạng.
- Chữ ký token không hợp lệ.
- Issuer hoặc audience không đúng.
- Token được phát hành cho môi trường/host khác.
- Clock skew khiến token chưa hợp lệ hoặc đã hết hạn.
- Backend không tin cậy identity provider hoặc không tìm được signing key.
- Proxy loại bỏ header khi chuyển tiếp request.

Các nguyên nhân 403 thường gặp:

- User đã đăng nhập nhưng không có permission cần thiết.
- Permission policy hoặc RBAC role từ chối thao tác.
- Plugin service identity không có quyền gọi plugin đích.
- External token hợp lệ nhưng thiếu scope hoặc quyền trên repository/resource.
- Cloud IAM role không có action/resource cần thiết.
- Kubernetes service account thiếu verb, resource hoặc namespace scope.
- Resource tồn tại nhưng policy không cho identity hiện tại truy cập.

Một số proxy/WAF hoặc external provider có thể trả 403 cho request chưa xác thực, hoặc trả 404 để che sự tồn tại của resource. Vì vậy không kết luận chỉ từ status code.

## 3. Xác định chính xác tầng trả lỗi

Trước khi đổi cấu hình, thu thập bằng chứng:

- HTTP method, path và host.
- Status code và response body đã loại bỏ dữ liệu nhạy cảm.
- Response header như WWW-Authenticate, request ID, trace ID và provider error code.
- Timestamp có timezone.
- Plugin/service đang xử lý request.
- Identity type: user, Backstage plugin service hay external integration.
- Resource/operation bị từ chối.
- Request ID tương ứng trong backend log và external provider audit log.

Luồng kiểm tra:

~~~mermaid
flowchart TD
    A["Nhận 401 hoặc 403"] --> B["Xác định response issuer"]
    B --> C{"Lỗi ở browser → Backstage?"}
    C -->|Có| D["Kiểm tra session/user token"]
    C -->|Không| E{"Lỗi giữa Backstage plugins?"}
    E -->|Có| F["Kiểm tra plugin service token và target plugin"]
    E -->|Không| G["Kiểm tra external provider credential"]
    D --> H{"Identity hợp lệ?"}
    F --> H
    G --> H
    H -->|Không| I["Sửa authentication"]
    H -->|Có| J["Kiểm tra permission / RBAC / scope"]
    J --> K["Sửa quyền tối thiểu cần thiết"]
    I --> L["Retry và xác minh"]
    K --> L
~~~

Nếu request đi qua gateway, ingress hoặc service mesh, kiểm tra access log ở các lớp đó. Một proxy có thể từ chối request trước khi Backstage nhận được; khi đó không có permission decision tương ứng trong plugin log.

## 4. Chẩn đoán 401: session và user token

Với request từ browser tới Backstage:

1. Xác nhận người dùng đã đăng nhập đúng Backstage instance.
2. Kiểm tra cookie/session còn hiệu lực.
3. Nếu API dùng bearer token, xác minh header có được gửi không.
4. Kiểm tra token expiry (exp), issuer (iss) và audience (aud) theo cấu hình identity provider.
5. Kiểm tra browser có gọi nhầm host, protocol hoặc environment không.
6. Kiểm tra reverse proxy có forward Authorization/Cookie không.
7. Kiểm tra clock synchronization giữa issuer và backend.
8. Xác minh signing key/JWKS rotation đã được backend cập nhật.

Không dán token thật vào ticket, chat, shell history hoặc JWT decoder công khai. Nếu cần xem claim, dùng công cụ nội bộ được phê duyệt và chỉ hiển thị metadata không nhạy cảm.

Một user có thể đăng nhập thành công nhưng một API request vẫn nhận 401 nếu frontend không gửi credential đúng cách hoặc endpoint yêu cầu loại credential khác. Kiểm tra chính request bị lỗi, không chỉ nhìn trạng thái avatar đã đăng nhập.

## 5. Chẩn đoán 403: user đã xác thực nhưng thiếu quyền

Khi identity đã được nhận diện, xác định chính xác permission bị từ chối:

- Đọc entity hay sửa entity?
- Tạo component bằng Software Templates hay xem template?
- Đọc TechDocs hay truy cập một tài liệu hạn chế?
- Chạy Scaffolder action hay xem task log?
- Xem Kubernetes resource hay thực hiện thao tác thay đổi?
- Gọi plugin API hay gọi external provider?

Trong Backstage, permission framework có thể đánh giá quyền theo user identity, ownership, resource type và policy tùy chỉnh. Kiểm tra policy implementation, role mapping và decision log thay vì cấp quyền admin để thử.

Ví dụ: user thuộc nhóm catalog-platform có thể được phép đọc entity thuộc owner đó nếu policy được cấu hình như vậy. Metadata spec.owner tự nó chỉ mô tả ownership trong Catalog; nó không tự động cấp quyền nếu permission policy không dùng metadata này.

## 6. Authentication và authorization trong Backstage

Phân biệt hai câu hỏi:

- **Authentication:** request này đại diện cho ai? Backstage có tin cậy identity đó không?
- **Authorization:** identity này được phép thực hiện hành động nào trên resource nào?

Các dịch vụ và cơ chế liên quan trong Backstage có thể gồm:

| Thành phần | Trách nhiệm |
|---|---|
| Identity provider / sign-in resolver | Xác thực người dùng và ánh xạ identity |
| Auth service | Quản lý credential và token cho các luồng backend |
| HTTP auth service | Đọc và xác minh credential từ request |
| Permission service | Đánh giá quyền cho action/resource |
| Permission policy | Quyết định ALLOW/DENY theo rule |
| Catalog | Cung cấp entity và metadata như owner |
| Plugin backend | Bảo vệ route và gọi dịch vụ khác |
| External provider | Áp dụng scope, IAM hoặc RBAC riêng |

Một request có thể vượt qua authentication nhưng bị permission policy từ chối. Ngược lại, policy có thể không được gọi nếu request chưa qua bước xác thực.

## 7. Phân biệt user identity và plugin service identity

Plugin backend có thể gọi plugin backend khác. Khi đó request cần service-to-service credential phù hợp.

Ví dụ luồng:

- TechDocs backend gọi Catalog để lấy entity metadata.
- Scaffolder backend gọi Catalog để đăng ký entity mới.
- Một plugin nội bộ gọi API của plugin khác để lấy dữ liệu.
- Backend gọi một service nội bộ bằng danh tính workload.

Không mặc định dùng user token của người đang mở browser cho mọi lời gọi backend. Cần chọn rõ ngữ nghĩa:

- Gọi thay mặt user khi downstream cần giữ nguyên quyền của user.
- Gọi bằng service identity khi thao tác là trách nhiệm của backend và được policy cho phép.
- Không dùng external GitHub PAT hoặc cloud access key làm Backstage plugin service token.

## 8. Tạo token cho lời gọi giữa các Backstage plugin

Với backend system dùng auth service, một plugin có thể yêu cầu token hướng đến plugin đích. Ví dụ minh họa:

~~~typescript
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});

const response = await fetch(catalogUrl, {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

Đoạn code minh họa service-to-service call từ một plugin đến plugin catalog. API cụ thể cần đối chiếu với phiên bản Backstage và cách khởi tạo backend plugin của dự án.

Nếu cần gọi thay mặt user, lấy credentials đã được HTTP auth service xác minh từ request và truyền chúng làm onBehalfOf theo API của phiên bản đang dùng. Điều này giữ ngữ cảnh user khi downstream thực hiện authorization.

Khi nhận 401 ở plugin đích, kiểm tra:

- targetPluginId có đúng plugin ID không.
- Token được tạo bởi auth service mà backend đích tin cậy không.
- Token có bị thay đổi, cắt hoặc hết hạn trước khi gửi không.
- Request có đi qua proxy làm mất Authorization header không.
- Hai backend có cấu hình auth tương thích không.

Khi nhận 403, xác minh plugin đích có cho phép service identity đó gọi route/action tương ứng không. Một service token hợp lệ không có nghĩa được phép gọi mọi endpoint.

## 9. Bảo vệ backend route và gọi permission service

Backend route nên thực hiện hai bước riêng: xác thực credential và kiểm tra permission phù hợp với resource/action.

Ví dụ pseudo-code theo pattern của Backstage permission framework:

~~~typescript
const credentials = await httpAuth.credentials(req);

const [decision] = await permissions.authorize(
  [
    {
      permission: catalogEntityReadPermission,
      resourceRef: 'default/component/catalog-api',
    },
  ],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('Not allowed to read this entity');
}
~~~

Tên permission, resource reference và cách lấy permission service phụ thuộc plugin/API đang dùng. Đây là ví dụ mô tả luồng, không phải đoạn route hoàn chỉnh có thể copy nguyên trạng vào mọi Backstage version.

Với resource permission, kết quả có thể là ALLOW, DENY hoặc CONDITIONAL. Đoạn pseudo-code trên minh họa trường hợp chỉ chấp nhận ALLOW cho một thao tác đọc đơn giản. Nếu policy trả CONDITIONAL, plugin phải áp dụng điều kiện trả về lên resource trước khi gửi dữ liệu; không được coi CONDITIONAL là quyền truy cập toàn phần, cũng không nên biến mọi trường hợp thành DENY nếu nghiệp vụ cần lọc resource theo điều kiện.

Không chỉ ẩn nút trên frontend. Backend phải enforce quyền vì client có thể gọi trực tiếp API. Nếu permission framework trả DENY, frontend có thể hiển thị thông báo phù hợp nhưng không được tự nâng quyền.

## 10. Phân biệt 401/403 từ external integration

Sau khi Backstage backend gọi ra ngoài, hệ thống đích áp dụng cơ chế auth riêng.

| Hệ thống | Authentication | Authorization |
|---|---|---|
| GitHub/GitLab | PAT, OAuth token hoặc App installation token | Repo access, organization membership, API permissions/scopes |
| Kubernetes API | Kubeconfig, client certificate hoặc service account token | Kubernetes RBAC: verb, resource, namespace |
| AWS S3 | Workload role, OIDC role hoặc credential provider | IAM action/resource, bucket policy, KMS key policy |
| CI/CD platform | Service token/OIDC identity | Project, pipeline, environment và deployment permissions |
| Internal API | Service token/mTLS | Route-level permission, role hoặc policy |

Một external token có thể hợp lệ nhưng chỉ có quyền đọc một repository; gọi API ghi file sẽ bị từ chối. Đừng giải quyết bằng cách thay token có quyền rộng nếu chỉ thiếu một permission cụ thể.

## 11. GitHub/GitLab: token hợp lệ nhưng không đọc được repository

Với GitHub, phân biệt:

- Personal access token classic và fine-grained token.
- GitHub App installation token.
- Repository được cấp quyền cho installation.
- Organization policy và SSO authorization.
- Token expiration/revocation.
- Permission cụ thể như Contents read, Metadata read hoặc Pull Requests read/write.

Với GitLab, kiểm tra:

- Token type: personal, project, group hoặc job token.
- Scope như read_api, read_repository, write_repository.
- Project membership và role.
- Protected branch/environment policy.
- Token expiry và group policy.

Cách xử lý:

1. Xác định API endpoint và thao tác thực tế.
2. Đọc provider error body và audit log.
3. Xác minh token identity và resource access.
4. So sánh permission cần thiết với scope/installation permission hiện tại.
5. Cấp đúng quyền trên đúng repository/project.
6. Rotate/reissue token qua secret manager nếu token hết hạn hoặc bị revoke.
7. Kiểm thử lại bằng cùng endpoint và identity.

Không log token hoặc URL có credential. Không dùng token của developer cá nhân làm credential dài hạn cho Backstage production nếu có thể dùng GitHub App, project token hoặc workload identity được quản lý.

## 12. Kubernetes plugin: phân biệt token và RBAC

Kubernetes API thường trả 401 khi credential/service account token không hợp lệ hoặc không được chấp nhận. 403 thường xuất hiện khi identity đã xác thực nhưng RBAC không cho phép verb/resource/namespace.

Ví dụ Role tối thiểu để đọc Pod và Deployment trong namespace catalog:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: backstage-read-workloads
  namespace: catalog
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
~~~

Role cần được bind cho đúng ServiceAccount bằng RoleBinding trong cùng namespace. Nếu plugin cần nhiều namespace, đánh giá RoleBinding riêng từng namespace hoặc ClusterRole với scope rõ ràng. Không cấp cluster-admin chỉ để làm hết lỗi 403.

Có thể kiểm tra quyền bằng:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-readonly \
  --namespace=catalog

kubectl auth can-i get deployments.apps \
  --as=system:serviceaccount:backstage:backstage-readonly \
  --namespace=catalog
~~~

Lệnh --as yêu cầu người chạy có quyền impersonate identity đó. Nếu không có, dùng administrator hoặc quy trình kiểm tra RBAC được tổ chức phê duyệt.

## 13. TechDocs và object storage: phân biệt quyền đọc với quyền publish

Trong mô hình external builder:

- CI build và publish TechDocs vào shared storage.
- Backstage TechDocs backend đọc object để phục vụ người dùng.
- Browser nhận nội dung qua Backstage backend theo access model của portal.

Tách quyền:

| Identity | Quyền ví dụ trên S3 |
|---|---|
| CI publisher | PutObject vào prefix entity được phép; các action bổ sung nếu publisher cần |
| Backstage backend | GetObject và các quyền list cần thiết trên prefix |
| Developer | Thay đổi docs qua Git review, không cần quyền ghi bucket |
| Storage administrator | Quản lý bucket policy, lifecycle, encryption và audit |

Nếu publish gặp 403, kiểm tra CI role, bucket policy, prefix và KMS key policy. Nếu portal đọc TechDocs gặp 403, kiểm tra backend workload identity và quyền đọc object. Cấp quyền write cho backend chỉ để khắc phục lỗi read là sai hướng.

Với AWS, lỗi AccessDenied có thể đến từ identity policy, bucket policy, service control policy, permissions boundary hoặc KMS key policy. Phải xem provider error/audit event và request context trước khi thay policy.

## 14. Permission framework, ownership và role mapping

Software Catalog có thể lưu owner metadata như:

~~~yaml
spec:
  owner: group:default/catalog-platform
~~~

Trường owner giúp xác định trách nhiệm của entity. Việc nó có được dùng để quyết định quyền hay không phụ thuộc permission policy và cách tổ chức ánh xạ user/group/role.

Kiểm tra:

- Sign-in resolver ánh xạ user identity có đúng namespace và entity reference không.
- Catalog có entity user/group tương ứng không.
- Group membership được đồng bộ đúng chưa.
- Permission policy có dùng ownership relationship không.
- Resource permission có truyền đúng entity reference không.
- Cache của identity/catalog có còn dữ liệu cũ không.
- Có rule deny ưu tiên hơn rule allow không.

Một user hiển thị tên đúng trên avatar nhưng identity reference sai có thể không được ánh xạ vào group mà policy mong đợi. Hãy kiểm tra entity reference thực tế thay vì chỉ nhìn display name.

## 15. Scaffolder: quyền chạy template và quyền của action

Software Templates và Scaffolder có nhiều lớp permission:

- User có được xem template hay không.
- User có được tạo task không.
- Task có được chạy action cụ thể không.
- Backend action có được dùng credential external không.
- Git provider có cho phép tạo repository/branch/PR không.
- Target environment có cho phép deploy không.

Một task có thể được tạo thành công nhưng action bên trong nhận 403 từ GitHub hoặc CI/CD. Khi đó cần phân biệt:

1. Permission policy của Backstage có cho phép user tạo task không?
2. Scaffolder backend có cho phép action đó chạy không?
3. External integration token có quyền trên repository/project không?
4. Branch protection hoặc environment approval có chặn thao tác không?

Không cấp quyền admin cho Scaffolder để sửa một action thiếu repo scope. Tách credential theo action/environment và giới hạn repository được phép thao tác.

## 16. Các nguyên nhân gây lỗi dễ bị bỏ sót

| Triệu chứng | Nguyên nhân tiềm ẩn | Cách kiểm tra |
|---|---|---|
| 401 chỉ xảy ra ở một replica | Secret/config hoặc signing key không đồng nhất | So sánh config version, pod identity và key refresh |
| 401 sau khi rotate token | Backend vẫn dùng credential cũ hoặc cache | Kiểm tra secret version và restart/reload procedure |
| 401 chỉ qua ingress | Header/cookie bị strip hoặc host/proto sai | So sánh request tại ingress và backend |
| 403 chỉ với một entity | Ownership/resource policy khác nhau | Kiểm tra entityRef và permission decision |
| 403 sau khi thêm user vào group | Group sync/cache chưa cập nhật | Kiểm tra catalog membership và refresh |
| 403 từ Kubernetes | RBAC thiếu verb/resource/namespace | kubectl auth can-i và RoleBinding |
| 403 từ S3 | IAM/bucket/KMS policy | Cloud audit event và effective policy |
| 403 từ Git provider | Token thiếu repo permission hoặc SSO chưa authorize | Provider token details và audit log |
| Chỉ lỗi khi backend gọi plugin khác | Plugin service token sai target hoặc auth policy | Kiểm tra targetPluginId và backend logs |
| Một số request thành công, số khác thất bại | Token rotation, cache hoặc replica config lệch | Correlate request ID với pod/replica |

## 17. Quy trình kiểm tra credential an toàn

Khi cần xác minh token:

- Kiểm tra nguồn cấp token và owner.
- Kiểm tra expiry, rotation date và revoke status.
- Kiểm tra issuer, audience, subject và target plugin/provider.
- Kiểm tra token được inject vào đúng process/Pod/job.
- Kiểm tra credential có bị quote, newline hoặc whitespace khi lưu secret không.
- Xác minh clock sync.
- Dùng secret manager hoặc workload identity.
- Chỉ log token fingerprint ngắn hoặc secret version nếu policy cho phép; không log raw token.
- Không gửi credential qua chat, ticket hoặc command-line argument có thể bị lưu history.

Với JWT, decode claim không chứng minh chữ ký hợp lệ. Backend/provider phải xác minh chữ ký và claim theo trust configuration. Không chấp nhận token chỉ vì payload decode được.

## 18. Quy trình khắc phục theo nguyên tắc least privilege

Khi đã xác định đúng nguyên nhân:

1. Xác định principal chính xác đang thực hiện request.
2. Xác định resource và action cụ thể bị từ chối.
3. Xác định policy layer chịu trách nhiệm.
4. Đọc decision log/provider audit và effective permission.
5. So sánh với một request tương đương đang hoạt động.
6. Cấp permission nhỏ nhất trên resource cần thiết.
7. Dùng role/scope riêng cho từng service hoặc environment.
8. Ghi change, owner, expiry và lý do.
9. Kiểm thử positive case và negative case.
10. Thu hồi quyền tạm sau khi hoàn thành.

Tránh các cách sửa sau:

- Cấp admin, cluster-admin hoặc wildcard * chỉ để hết lỗi.
- Tắt permission policy trong production.
- Tắt authentication ở backend route.
- Dùng chung một PAT hoặc access key cho nhiều plugin.
- Ghi token vào log để tìm nguyên nhân.
- Bỏ qua 403 bằng cách gọi endpoint khác không được phê duyệt.
- Cấp quyền write cho một service chỉ cần read.

## 19. Kiểm thử sau khi sửa

Mỗi thay đổi permission cần kiểm tra cả trường hợp được phép và bị từ chối.

| Test | Kết quả mong đợi |
|---|---|
| User hợp lệ, có permission, gọi đúng resource | Thành công |
| User hợp lệ nhưng không có permission | 403 hoặc decision DENY theo API |
| Không có token/session trên route yêu cầu auth | 401 |
| Token hết hạn hoặc sai audience | Authentication fail |
| Plugin A gọi plugin B bằng token đúng target | Thành công nếu policy cho phép |
| Plugin A dùng token hướng đến plugin C gọi B | Bị từ chối |
| CI role publish vào prefix được cấp | Thành công |
| CI role publish sang prefix khác | Bị từ chối |
| Backend role đọc TechDocs object được cấp | Thành công |
| Backend role cố ghi object | Bị từ chối nếu không cần write |
| Kubernetes service account list Pod đúng namespace | Thành công |
| Cùng service account list resource ngoài scope | 403/forbidden |

Kiểm tra negative case giúp chứng minh policy không cấp quá rộng. Không chỉ xác minh thao tác mong muốn thành công.

## 20. Runbook xử lý 401/403 trong Backstage

**Bước 1 – Ghi nhận request**

- Lấy timestamp, request ID/trace ID, method, path và status.
- Xác định response đến từ ingress, Backstage backend hay external provider.
- Loại bỏ token, cookie và dữ liệu nhạy cảm khỏi evidence.

**Bước 2 – Xác định identity**

- User identity, plugin service identity hay external integration identity?
- Token/session được phát hành bởi ai?
- Principal/subject thực tế là gì?
- Request có đi qua đúng environment và target không?

**Bước 3 – Nếu là 401**

- Kiểm tra credential có được gửi.
- Kiểm tra expiry, issuer, audience, signature và clock.
- Kiểm tra proxy/header forwarding.
- Kiểm tra secret version và token rotation.
- Kiểm tra backend trust/JWKS hoặc session configuration.

**Bước 4 – Nếu là 403**

- Kiểm tra permission decision của Backstage.
- Kiểm tra role/group/ownership mapping.
- Nếu plugin-to-plugin, kiểm tra target plugin và service identity.
- Nếu external provider, kiểm tra scope/IAM/RBAC/resource policy.
- Kiểm tra branch protection, environment approval hoặc resource boundary.

**Bước 5 – Sửa quyền**

- Cấp đúng action trên đúng resource.
- Dùng identity riêng cho từng integration.
- Không nâng quyền rộng để thử.
- Ghi owner, lý do và thời hạn.

**Bước 6 – Xác minh và đóng sự cố**

- Chạy positive và negative tests.
- Kiểm tra log/audit ở cả hai đầu request.
- Xác nhận không có credential bị lộ.
- Thu hồi quyền tạm hoặc token cũ.
- Ghi nguyên nhân gốc, thay đổi và evidence.

## 21. Bài thực hành: chẩn đoán ba tầng tích hợp

Thực hiện trong Backstage staging với user test, plugin test và sandbox provider. Không dùng token production.

### Tình huống A – User request nhận 401

1. Đăng nhập bằng user test.
2. Gọi một backend route yêu cầu authentication.
3. Tạo tình huống thiếu token hoặc dùng token test đã hết hạn.
4. Quan sát status, response header và backend log.
5. Xác minh identity không được chấp nhận.
6. Khôi phục credential hợp lệ và gọi lại.

Kết quả mong đợi: phân biệt được lỗi session/token với lỗi permission.

### Tình huống B – User request nhận 403

1. Dùng user test đã đăng nhập.
2. Gọi route yêu cầu permission mà user chưa có.
3. Kiểm tra permission decision và entity reference.
4. Cấp đúng role/permission trong staging.
5. Gọi lại endpoint.
6. Thử một resource ngoài scope để xác minh vẫn bị từ chối.

Kết quả mong đợi: user được phép đúng phạm vi và vẫn bị chặn ngoài phạm vi.

### Tình huống C – Plugin gọi external provider bị từ chối

1. Cấu hình plugin test dùng external credential trong secret manager.
2. Gọi endpoint provider yêu cầu quyền đọc repository hoặc object.
3. Dùng token thiếu scope hoặc role thiếu permission trong sandbox.
4. Đọc provider error và audit log để xác định principal/resource/action.
5. Cấp quyền nhỏ nhất cần thiết.
6. Gọi lại và kiểm tra negative case với resource khác.

Kết quả mong đợi: phân biệt lỗi token provider với quyền resource của provider.

### Tình huống D – Plugin-to-plugin service token sai target

1. Plugin A tạo request token hướng đến plugin B.
2. Gọi route được phép của B.
3. Tạo token hướng đến plugin C rồi thử gọi B.
4. So sánh status và log ở plugin B.
5. Sửa target plugin và xác minh lại.

Kết quả mong đợi: hiểu audience/target plugin và service identity khác external provider credential.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Request | Method, path, host, timestamp, request ID |
| Error source | Browser, ingress, Backstage plugin hay provider |
| Status | 401 / 403 / provider-specific code |
| Identity | User, plugin service, CI role hoặc external principal |
| Credential | Type, issuer, audience, expiry/secret version (không ghi giá trị) |
| Resource | Entity/repository/namespace/bucket/action |
| Policy | Permission, role, scope, IAM hoặc RBAC rule |
| Root cause | Authentication hay authorization |
| Fix | Quyền/credential thay đổi và owner |
| Verification | Positive test và negative test |
| Result | PASS / FAIL / INCONCLUSIVE và action item |

## 22. Tiêu chí hoàn thành

Người học hoàn thành bài khi chứng minh được:

- Phân biệt đúng ý nghĩa thông thường của HTTP 401 và 403.
- Xác định được tầng trả lỗi trong chuỗi Browser → Backstage → plugin → external provider.
- Phân biệt user credential, Backstage service credential và external integration credential.
- Kiểm tra session, token expiry, issuer, audience, signature và clock.
- Kiểm tra permission policy, identity mapping, ownership và group membership.
- Hiểu rằng Catalog owner metadata không tự cấp quyền nếu policy không sử dụng.
- Kiểm tra plugin-to-plugin token và target plugin.
- Chẩn đoán quyền GitHub/GitLab, Kubernetes RBAC, cloud IAM và TechDocs storage.
- Tách quyền publish của CI khỏi quyền read của Backstage backend.
- Khắc phục bằng least privilege, không cấp quyền admin để thử.
- Thực hiện positive và negative tests sau thay đổi.
- Lưu request ID, audit evidence và root cause mà không làm lộ credential.

Khi xử lý 401/403 trong Backstage, bước quan trọng nhất là xác định đúng identity và trust boundary đã từ chối request. 401 thường yêu cầu sửa credential hoặc trust configuration; 403 thường yêu cầu xem permission policy, scope, IAM hoặc RBAC. Một thao tác portal có thể đi qua nhiều lớp nên phải truy vết request đến đúng nơi phát lỗi. Sau khi sửa, kiểm tra cả trường hợp được phép và bị từ chối để bảo đảm tích hợp hoạt động đúng mà không mở rộng quyền quá mức.
