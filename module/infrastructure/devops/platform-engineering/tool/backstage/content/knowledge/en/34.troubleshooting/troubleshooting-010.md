# Chẩn đoán plugin lỗi do annotation, endpoint hoặc khác phiên bản

## 1. Mục tiêu và cách tiếp cận

Trong module **DEVOPS_BACKSTAGE**, người học xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Portal còn có thể tích hợp plugin cho source control, CI/CD, Kubernetes, cloud, quan sát và các hệ thống nội bộ.

Một plugin hiển thị lỗi có thể do nhiều lớp khác nhau: entity thiếu annotation, Catalog chưa xử lý entity, frontend chưa đăng ký extension, backend plugin chưa được cài hoặc khởi tạo, endpoint sai, quyền truy cập không đủ, TLS/CORS/DNS lỗi, hoặc các package/plugin không tương thích phiên bản. Các triệu chứng trên giao diện đôi khi giống nhau, nhưng cách sửa khác nhau.

Bài này cung cấp một quy trình chẩn đoán có thể lặp lại:

1. Xác định chính xác plugin, entity, route, environment và thời điểm lỗi.
2. Phân loại lỗi thuộc Catalog metadata, frontend, backend, network, authentication/authorization hay dependency version.
3. Kiểm tra annotation đúng schema và đúng entity.
4. Kiểm tra plugin đã được đăng ký ở frontend và backend.
5. Xác minh endpoint từ đúng nơi thực hiện request.
6. Kiểm tra credential, permission, TLS, proxy và CORS.
7. Đối chiếu phiên bản package và backend architecture.
8. Tạo minimal reproduction, sửa một nguyên nhân mỗi lần và xác minh.
9. Ghi bằng chứng, cách khôi phục và biện pháp phòng ngừa.

Sau bài học, người học có thể phân biệt lỗi annotation với lỗi endpoint hoặc version mismatch; đọc Catalog processing status và browser network; xác định request chạy từ browser hay backend; đối chiếu package tree và API compatibility; và lập runbook xử lý plugin trong portal.

## 2. Kiến trúc request của một Backstage plugin

### 2.1. Các lớp chính

Một plugin có thể gồm:

- Frontend extension: route, entity page tab, card, sidebar item hoặc component.
- Frontend API client: gọi backend plugin hoặc proxy.
- Backend plugin: xử lý request, xác thực, authorization và gọi hệ thống downstream.
- Configuration schema: định nghĩa endpoint, credential, feature và behavior.
- Catalog integration: đọc entity metadata và annotation.
- External system: Git provider, Kubernetes API, CI server, TechDocs storage hoặc API nội bộ.

Không phải mọi plugin đều dùng đủ các lớp. Một plugin frontend đơn giản có thể chỉ render dữ liệu có sẵn; plugin tích hợp hệ thống thường cần backend để giữ credential và kiểm soát outbound request.

### 2.2. Sơ đồ luồng

~~~mermaid
flowchart LR
    User["Developer browser"] --> UI["Backstage frontend"]
    UI --> Entity["Catalog entity context"]
    UI --> API["Plugin API client"]
    API --> Backend["Backstage backend plugin / proxy"]
    Backend --> Config["Backend configuration"]
    Backend --> Auth["Identity and authorization"]
    Backend --> External["External endpoint"]
    External --> Backend
    Backend --> API
    API --> UI
    Entity --> Annotation["Entity annotations"]
    Annotation --> API
~~~

### 2.3. Xác định nơi request được thực hiện

Đây là bước quan trọng:

- Request từ browser chịu ảnh hưởng của browser network, CORS, cookie và public DNS.
- Request từ Backstage backend chịu ảnh hưởng của backend DNS, egress firewall, proxy, TLS trust store và service credential.
- Request từ Kubernetes plugin backend cần có quyền tới Kubernetes API và resource được chọn.
- Request từ TechDocs generator có thể chạy trong CI/build environment, trong khi reader chạy ở portal/backend/storage.

Một URL mở được trên laptop không chứng minh backend container cũng truy cập được. Ngược lại, backend gọi được API không chứng minh browser có thể gọi trực tiếp API đó.

### 2.4. Triệu chứng không chỉ ra nguyên nhân duy nhất

Ví dụ:

- Card trống có thể do annotation thiếu, entity chưa được xử lý, frontend extension chưa gắn hoặc backend trả empty result.
- HTTP 404 có thể do sai path, route chưa đăng ký, reverse proxy rewrite sai hoặc plugin backend chưa chạy.
- HTTP 401/403 thường liên quan identity, token hoặc permission, nhưng cũng có thể do proxy không truyền header.
- HTTP 500 có thể do lỗi plugin, config parse, dependency hoặc downstream error.
- TypeScript compile error có thể do import API thay đổi giữa các version hoặc package bị lệch.
- Plugin hiển thị nhưng dữ liệu không có có thể do annotation không khớp resource label hoặc identity filter.

Không sửa annotation chỉ vì card trống. Trước tiên tìm request nào thất bại và lớp nào trả lỗi.

## 3. Bắt đầu bằng một incident record nhỏ

Trước khi thay đổi cấu hình, ghi lại:

| Trường | Nội dung cần ghi |
|---|---|
| Plugin | Tên package và chức năng đang lỗi |
| Entity | Kind, namespace, name và entity reference |
| Environment | Local, dev, staging hay production |
| Version | Backstage app và plugin package versions |
| Symptom | Blank card, 404, 401, 403, 5xx, build error |
| Time | Timestamp và timezone |
| Request | Method, path, status và request ID nếu có |
| Scope | Một entity, một plugin, một cluster hay toàn portal |
| Last change | Commit, config, annotation, endpoint hoặc upgrade gần nhất |

Không ghi token, cookie, Authorization header hoặc payload nhạy cảm vào incident record.

### 3.1. Xác định phạm vi ảnh hưởng

- Chỉ một entity lỗi: ưu tiên kiểm tra metadata, annotation, owner và resource mapping.
- Tất cả entity của một plugin lỗi: kiểm tra backend plugin, config, endpoint, permission và version.
- Chỉ một environment lỗi: so sánh environment config, DNS, certificate, secret injection và network policy.
- Nhiều plugin cùng lỗi sau deploy: kiểm tra backend startup, shared proxy, identity provider và package upgrade.
- Chỉ build/compile lỗi: kiểm tra package compatibility và lockfile trước khi điều tra endpoint runtime.

### 3.2. Ghi trạng thái trước khi sửa

Lưu lại:

- Catalog entity YAML.
- Catalog processing status.
- Frontend browser console và network request đã redacted.
- Backend log liên quan.
- Config key liên quan nhưng không chứa secret.
- Package versions và lockfile diff.
- Deployment revision.
- Endpoint health từ đúng runtime network.

Không thay nhiều biến cùng lúc; nếu annotation, endpoint và package đều bị đổi một lần, rất khó biết sửa đổi nào giải quyết lỗi.

## 4. Kiểm tra Software Catalog entity trước

### 4.1. Xác minh entity reference

Một entity reference có dạng namespace/kind/name. Ví dụ:

~~~text
component:default/payments-api
~~~

Kiểm tra:

- Kind có đúng không: Component, API, System, Resource, Group...
- Namespace có đúng không: default hoặc namespace đã cấu hình.
- Name có khớp với entity mà plugin đang mở không.
- Entity có tồn tại và được Catalog xử lý thành công không.
- Plugin đang đọc đúng entity context hay một entity khác.

Không nhầm display name với entity name. Display name có thể thay đổi nhưng entity reference dùng để liên kết cần ổn định.

### 4.2. Kiểm tra Catalog processing status

Mở Catalog entity page hoặc Catalog API/UI được cấp trong lab. Kiểm tra:

- Entity có được ingest từ location không.
- YAML có parse được không.
- Kind/spec có hợp lệ không.
- Annotation có được lưu trong entity metadata không.
- Relations có unresolved reference không.
- Processor có báo warning/error không.
- Entity có bị orphan hoặc bị loại khỏi catalog không.

Nếu Catalog không ingest entity, plugin không thể lấy annotation từ entity đó. Sửa plugin trước khi sửa ingestion thường đi sai lớp.

### 4.3. Ví dụ Component descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán cho hệ thống commerce
  annotations:
    github.com/project-slug: example-org/payments-api
    backstage.io/techdocs-ref: dir:.
    backstage.io/kubernetes-id: payments-api
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: commerce
~~~

Ví dụ có ba annotation cho ba tích hợp khác nhau. Một plugin chỉ đọc annotation mà nó hỗ trợ; thêm annotation không tự động cài hoặc kích hoạt plugin.

### 4.4. Metadata và annotations khác nhau

- metadata.name: định danh entity.
- metadata.namespace: namespace của entity.
- metadata.annotations: key/value cho tích hợp và tooling.
- metadata.labels: phân loại entity trong Catalog.
- spec.owner: owner chịu trách nhiệm.
- spec.system: hệ thống mà component thuộc về.
- spec.type/lifecycle: loại và giai đoạn vòng đời.

Không đặt owner trong annotation nếu schema yêu cầu spec.owner. Không dùng Catalog label thay annotation plugin nếu plugin chỉ tìm key trong metadata.annotations.

### 4.5. Key và value phải khớp chính xác

Annotation key cần đúng chính tả, dấu chấm, dấu gạch ngang và namespace. Value cần đúng format plugin mong đợi.

Ví dụ:

- github.com/project-slug thường có dạng organization/repository.
- backstage.io/techdocs-ref cần trỏ tới nguồn tài liệu theo convention TechDocs.
- backstage.io/kubernetes-id cần khớp label trên workload được plugin tìm kiếm.

Không tự đặt key như backstage.io/github-repo hoặc backstage.io/k8s-id rồi mong plugin hiểu. Kiểm tra tài liệu của đúng plugin/version đang cài.

### 4.6. Annotation đặt sai entity

Một số plugin đọc annotation trên Component; một số có thể đọc từ API hoặc entity khác tùy plugin. Đưa annotation lên Group hoặc System không đảm bảo Component page sẽ nhận được giá trị.

Kiểm tra plugin documentation để biết:

- Kind nào được hỗ trợ.
- Annotation nào được đọc.
- Có inheritance từ System/Group không.
- Entity page extension nào dùng annotation.
- Annotation có cần kết hợp với label/namespace khác không.

Đừng giả định metadata tự kế thừa qua quan hệ owner hoặc system.

## 5. Phân biệt lỗi annotation với lỗi plugin registration

### 5.1. Kiểm tra frontend plugin đã được thêm chưa

Một package đã có trong dependencies chưa chắc đã được render. App cần đăng ký route, extension hoặc entity tab theo API của phiên bản đó.

Kiểm tra:

- Package frontend có trong package manifest không.
- Plugin có được import ở App.tsx hoặc extension registry không.
- Route path có được gắn không.
- Entity page có extension tương ứng không.
- Component có được render trong đúng entity kind không.
- Feature/permission policy có ẩn extension không.
- Browser bundle có load chunk của plugin không.

### 5.2. Kiểm tra backend plugin đã khởi tạo chưa

Nếu plugin cần backend:

- Package backend đã được cài chưa.
- Backend entry point có đăng ký plugin không.
- Backend log có ghi plugin startup thành công không.
- Config schema có được load không.
- Route có được mount không.
- Dependency injection/service registration có hoàn tất không.
- Plugin có crash trong startup không.

### 5.3. Hai kiến trúc backend phổ biến

Backstage codebase có thể dùng backend architecture kiểu cũ hoặc backend system mới. Các plugin version khác nhau có thể cung cấp entry point và cách đăng ký khác nhau.

- Backend kiểu cũ thường khởi tạo router/plugin và mount vào backend app theo convention cũ.
- Backend system mới dùng backend feature/plugin registration và service APIs tương ứng.

Không trộn code ví dụ từ hai kiến trúc mà không theo migration guide. Nếu package backend mới chỉ cung cấp backend plugin cho backend system mới nhưng app vẫn dùng registration cũ, plugin có thể không khởi tạo hoặc compile fail.

### 5.4. Dấu hiệu route chưa đăng ký

- Frontend gọi endpoint nhưng nhận 404 từ Backstage backend.
- Backend log không có startup record của plugin.
- API route không xuất hiện trong backend route tree/log.
- Package có trong lockfile nhưng backend entry không import/register.
- Plugin hoạt động local ở một branch nhưng không có trong deployed artifact.

Một 404 từ backend không tự chứng minh endpoint downstream sai. Xác định 404 do Backstage route hay external API trả về bằng response body, server log và request correlation.

## 6. Chẩn đoán annotation cho Git provider plugin

### 6.1. GitHub repository annotation

Một annotation phổ biến để liên kết Component với GitHub repository:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: example-org/payments-api
~~~

Kiểm tra:

- Key chính xác là github.com/project-slug.
- Value có organization/repository, không phải URL clone đầy đủ nếu plugin mong slug.
- Repository tồn tại.
- GitHub integration host trùng với host của repository.
- Entity Catalog đã được refresh/processed sau thay đổi.
- Plugin entity card/page có được đăng ký.

### 6.2. Git integration config

Backend integration cần host và credential có scope phù hợp. Ví dụ cấu hình khái niệm:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Token phải được inject từ secret store hoặc environment runtime. Không commit giá trị thật.

Nếu repository ở GitHub Enterprise, host và base URL cần khớp hostname Enterprise. Không dùng github.com token cho Enterprise host trừ khi tổ chức đã cấu hình tương ứng.

### 6.3. Kiểm tra permission và repository visibility

- Token có quyền đọc repository không.
- Repository private hay public.
- App identity có được cài vào organization/repository không.
- Organization policy có chặn app/token không.
- Branch hoặc metadata endpoint có yêu cầu quyền khác không.
- Backend runtime có nhận được secret không.

401/403 từ Git provider thường cần xem token scope, app installation, SSO authorization và repository access. Không giải quyết bằng cách cấp quyền admin cho token.

### 6.4. Phân biệt Catalog provider với entity annotation

GitHub Catalog provider dùng để ingest entity từ repository/organization. GitHub entity plugin có thể dùng annotation để hiển thị thông tin repository trên entity page. Một bên ingest metadata, bên kia đọc metadata để hiển thị tích hợp.

Nếu entity không xuất hiện, kiểm tra provider/location. Nếu entity xuất hiện nhưng card GitHub trống, kiểm tra annotation, frontend extension, backend integration và permission.

## 7. Chẩn đoán annotation và kết nối Kubernetes plugin

### 7.1. Annotation trên Component

Ví dụ Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    backstage.io/kubernetes-id: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
~~~

Plugin dùng annotation này để liên kết entity với workload có label phù hợp. Tên annotation cần theo plugin version và cấu hình hiện tại.

### 7.2. Label trên Kubernetes workload

Deployment/Pod template cần label khớp ID:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: app
          image: example.invalid/payments-api:lab
~~~

Một lỗi thường gặp là annotation trên Catalog là payments-api nhưng label trên Pod là payments, hoặc label chỉ nằm trên Deployment metadata mà không có trên Pod template. Plugin thường truy vấn workload resource theo label; xác minh đúng object mà plugin cần tìm.

### 7.3. Namespace và cluster scope

Nếu workload nằm trong namespace commerce, plugin cần được cấu hình để tìm đúng namespace hoặc annotation/selector theo cách plugin hỗ trợ.

Kiểm tra:

- Namespace có tồn tại.
- Cluster được đăng ký trong Backstage config.
- Cluster name/locator đúng.
- Plugin có quyền list/get resource trong namespace.
- Entity có annotation namespace nếu plugin/version yêu cầu.
- Label selector không loại Pod.
- Resource không nằm ở cluster khác với cluster mà plugin đang query.

Không thêm cluster annotation tùy tiện. Chỉ dùng key được plugin/version hỗ trợ.

### 7.4. Kubernetes backend config minh họa

Cấu hình dưới đây minh họa một cluster được khai báo trong Backstage backend. Các key và auth provider cần đối chiếu với phiên bản plugin Kubernetes đang cài:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: dev-cluster
          url: https://kubernetes-api.example.invalid
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_SERVICE_ACCOUNT_TOKEN}
          skipTLSVerify: false
~~~

Không bật skipTLSVerify trong môi trường thật. CA trust và token cần được inject an toàn. Một số phiên bản/plugin dùng cấu hình auth hoặc cluster locator khác; không sao chép ví dụ nếu schema config của package đang dùng không chấp nhận.

### 7.5. RBAC cho Kubernetes API

Backstage backend cần quyền đọc đúng loại resource. Ví dụ Role read-only trong namespace lab:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: backstage-kubernetes-reader
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
~~~

Role này chỉ là ví dụ theo resource mà plugin cần. Cấp quyền tối thiểu; không cấp secrets hoặc write nếu plugin chỉ hiển thị workload. Binding ServiceAccount phải trỏ đúng namespace và identity mà backend thực sự sử dụng.

### 7.6. Kiểm tra kết nối và quyền

Từ đúng identity/backend context, xác minh:

- API server DNS resolve được.
- TLS certificate được tin cậy.
- Token chưa hết hạn.
- RoleBinding/ClusterRoleBinding trỏ đúng ServiceAccount.
- Có quyền list/get các resource cần thiết.
- Network egress từ backend tới API server được phép.
- Plugin có chọn đúng cluster và namespace.

Lệnh kiểm tra bằng kubectl chỉ có ý nghĩa nếu chạy với identity tương đương backend. Quyền của developer trên laptop không chứng minh quyền của Backstage ServiceAccount.

## 8. Chẩn đoán TechDocs annotation và endpoint

### 8.1. Annotation nguồn tài liệu

Ví dụ:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Giá trị cần khớp vị trí source docs và cách TechDocs builder/publisher của tổ chức hoạt động. Nếu tài liệu ở repository khác hoặc subdirectory, dùng ref theo convention được hỗ trợ, không mặc định dir:. luôn đúng.

### 8.2. Kiểm tra build và publish riêng

TechDocs có nhiều bước:

1. Đọc annotation và xác định source location.
2. Generator tạo site từ Markdown/MkDocs.
3. Publisher lưu site artifact.
4. Backend/reader truy xuất artifact.
5. Frontend render trang docs.

Nếu build thất bại, xem generator log. Nếu build pass nhưng portal không hiển thị, kiểm tra publisher, storage, backend URL và reader. Nếu trang hiển thị nhưng asset lỗi, kiểm tra base path và static asset URLs.

### 8.3. Endpoint storage

Xác minh:

- Storage bucket/path đúng.
- Backend có quyền read.
- Publisher có quyền write.
- URL public/private đúng với kiến trúc.
- Network egress/ingress được phép.
- Object key có khớp entity namespace/kind/name không.
- Cache không giữ artifact cũ sau publish.

Không cấp quyền storage write cho mọi người dùng portal nếu chỉ pipeline cần publish.

## 9. Endpoint và proxy: kiểm tra từ đúng runtime

### 9.1. Phân biệt base URL

Backstage thường có các URL quan trọng:

- app.baseUrl: URL mà browser dùng để truy cập frontend.
- backend.baseUrl: URL browser hoặc client dùng để gọi backend.
- backend.listen.port: cổng process backend lắng nghe.
- Plugin-specific endpoint: URL của hệ thống downstream.
- Proxy target: endpoint backend gọi thay cho browser.

Sai base URL có thể tạo request tới localhost, hostname nội bộ không resolve được hoặc path sai sau reverse proxy.

### 9.2. Kiểm tra browser network

Trong Developer Tools:

- Xác định request URL.
- Xem method và status.
- Xem response body đã loại bỏ dữ liệu nhạy cảm.
- Xem initiator để biết plugin/component gọi request.
- Xem request timing và redirect.
- Kiểm tra preflight OPTIONS nếu có CORS.
- Xem request ID/correlation ID.
- So sánh request thành công và thất bại.

Không chia sẻ HAR file chưa redacted vì có thể chứa cookie, token, query data hoặc response payload nhạy cảm.

### 9.3. Kiểm tra backend outbound

Từ log hoặc môi trường chạy backend, kiểm tra:

- DNS resolution.
- TCP connect.
- TLS handshake và CA chain.
- Proxy environment.
- Firewall/security group/network policy.
- Service credential.
- Endpoint path và API version.
- Timeout và retry.
- Downstream status/body.

Không dùng browser để kiểm tra endpoint thay cho backend nếu request thực sự do backend thực hiện.

### 9.4. Path prefix và reverse proxy

Khi portal được publish dưới path prefix, ví dụ /backstage, reverse proxy phải rewrite và forward đúng frontend/backend paths. Nếu proxy bỏ prefix hoặc thêm prefix hai lần, plugin API có thể trả 404.

Kiểm tra:

- app.baseUrl có đúng scheme/host/path.
- backend.baseUrl có đúng public path.
- Reverse proxy route tới backend.
- X-Forwarded-Proto/Host/Prefix nếu được sử dụng.
- Redirect Location.
- WebSocket hoặc streaming route nếu plugin cần.
- Health endpoint path.

Không hardcode URL localhost trong production config.

### 9.5. CORS

CORS chỉ áp dụng cho request từ browser giữa origin khác nhau. Nếu plugin gọi external API trực tiếp, browser có thể bị chặn dù endpoint hoạt động bằng curl.

Ưu tiên backend proxy khi cần giữ credential và tránh expose secret. Nếu phải cho browser gọi trực tiếp, cấu hình allowlist origin, method và header cụ thể. Không dùng wildcard origin kết hợp credentialed requests.

### 9.6. Proxy cấu hình minh họa

Ví dụ khái niệm về một proxy endpoint trong Backstage:

~~~yaml
proxy:
  endpoints:
    /payments-api:
      target: https://payments.example.invalid
      changeOrigin: true
      headers:
        Authorization: Bearer ${PAYMENTS_API_TOKEN}
~~~

Cú pháp proxy và cách gắn credential có thể khác theo Backstage version. Kiểm tra config schema và plugin API. Token phải được inject từ secret store, không commit vào Git. Chỉ proxy tới endpoint được phê duyệt và áp dụng timeout/egress controls.

## 10. Authentication và authorization khi plugin gọi endpoint

### 10.1. Phân biệt lỗi 401 và 403

- 401 thường có nghĩa request thiếu hoặc có credential không hợp lệ.
- 403 thường có nghĩa identity đã được nhận diện nhưng không có quyền cho hành động/resource.
- Một proxy hoặc external system có thể dùng status khác; đọc response body và server log trước khi kết luận.

### 10.2. Kiểm tra token

- Token được inject vào đúng backend process.
- Token còn hạn.
- Issuer/audience đúng nếu là OIDC/JWT.
- Scope/role đủ cho API.
- Token thuộc đúng environment.
- Token không bị revoke.
- Không có newline/whitespace làm hỏng header.
- Credential không bị ghi log.

### 10.3. User identity và service identity

Người dùng portal có thể đăng nhập thành công nhưng backend plugin vẫn cần service credential riêng để gọi Git/Kubernetes/CI. Ngược lại, service token có quyền đọc repository không đồng nghĩa mọi user được phép xem mọi dữ liệu.

Kiểm tra cả:

- Backstage user identity.
- Permission policy của Backstage.
- Backend service credential.
- Downstream authorization.
- Entity visibility hoặc ownership policy.

### 10.4. Không sửa lỗi bằng cách cấp quyền rộng

Nếu plugin nhận 403:

1. Xác định endpoint và method.
2. Xác định service identity thực tế.
3. Đọc permission error.
4. Xác định resource/action thiếu quyền.
5. Cấp quyền tối thiểu.
6. Kiểm tra lại bằng cùng identity.
7. Ghi lại scope và owner.

Không cấp cluster-admin, organization admin hoặc full repository access để “thử xem có hết lỗi không”.

## 11. TLS, DNS và network

### 11.1. TLS certificate

Backend có thể từ chối endpoint nếu:

- Certificate hết hạn.
- Hostname không khớp SAN.
- CA chưa được trust.
- Certificate chain thiếu intermediate.
- TLS inspection proxy thay certificate.
- Container trust store khác máy local.

Không bật bỏ qua TLS verification như biện pháp khắc phục lâu dài. Cài CA chain đúng hoặc sửa endpoint certificate.

### 11.2. DNS

DNS có thể khác nhau giữa:

- Browser laptop.
- Backstage backend container.
- Kubernetes Pod.
- CI runner.
- VPN network.
- Production VPC.

Chạy kiểm tra từ môi trường thực hiện request. Kiểm tra search domain, split-horizon DNS, private zone và DNS policy.

### 11.3. Network egress

Backend có thể bị chặn outbound bởi:

- Kubernetes NetworkPolicy.
- Cloud firewall/security group.
- NAT gateway.
- Egress proxy.
- Corporate proxy.
- Service mesh egress policy.

Kiểm tra destination host/port và allowlist. Không mở egress toàn internet nếu chỉ cần một API.

### 11.4. Timeout và retry

Một plugin có thể trả lỗi do downstream chậm. Kiểm tra:

- DNS/connect/TLS time.
- Server response time.
- Timeout ở browser, proxy và backend.
- Retry count.
- Circuit breaker.
- Rate limit.
- Request concurrency.

Retry vô hạn hoặc timeout quá dài có thể làm cạn backend connection pool. Dùng retry có giới hạn, backoff và idempotency phù hợp.

## 12. Version mismatch giữa Backstage core và plugin

### 12.1. Những nhóm package cần đối chiếu

Một app có thể chứa package thuộc nhiều nhóm:

- Backstage core packages.
- Frontend plugin.
- Backend plugin.
- Plugin API packages.
- Catalog React/API packages.
- Scaffolder/TechDocs packages.
- Shared UI/component packages.
- Backend service APIs.

Một plugin có thể compile với một API nhưng runtime yêu cầu peer dependency khác. Một package backend mới có thể cần backend system mới. Version mismatch không chỉ là số version khác nhau; cần xem compatibility range, peer dependency và API generation.

### 12.2. Dấu hiệu version mismatch

- Module export không tồn tại.
- TypeScript báo type hoặc symbol không tương thích.
- Plugin import path đã thay đổi.
- Peer dependency warning/error.
- Duplicate package versions trong dependency tree.
- Backend plugin không khởi tạo với API hiện tại.
- Frontend extension không được render do extension API khác.
- Runtime error về service/token/route contract.
- Build pass ở local nhưng deployed artifact dùng lockfile khác.

### 12.3. Kiểm tra package manifest và lockfile

Ghi lại:

- Backstage release/base package version.
- Plugin frontend version.
- Plugin backend version.
- Peer dependency requirements.
- Package manager và version.
- Lockfile revision.
- Node version.
- Build artifact commit.

Không chỉ đọc package.json; lockfile quyết định phiên bản thực sự được cài.

### 12.4. Lệnh điều tra dependency

Các lệnh sau dùng Yarn; cú pháp có thể khác theo Yarn Classic/Berry và project scripts:

~~~bash
yarn why @backstage/core-plugin-api
yarn why @backstage/plugin-catalog-react
yarn why @backstage/backend-plugin-api
yarn backstage-cli versions:check
~~~

Nếu CLI không cung cấp command versions:check, dùng yarn backstage-cli --help và hướng dẫn của release đang cài. Không chạy lệnh bump hàng loạt trước khi hiểu dependency graph và compatibility.

### 12.5. Đối chiếu peer dependency

Với mỗi plugin:

1. Mở package metadata từ package manager cache hoặc registry nội bộ.
2. Xem peerDependencies.
3. So sánh với core package đang cài.
4. Xem release notes/migration guide.
5. Kiểm tra plugin backend có yêu cầu backend system mới không.
6. Kiểm tra plugin frontend yêu cầu extension API nào.
7. Chọn một tập version tương thích.
8. Update lockfile.
9. Chạy typecheck, lint, tests và build.
10. Test local/staging trước promotion.

Không dùng --force hoặc --legacy-peer-deps để che một dependency graph không tương thích nếu chưa hiểu hậu quả.

### 12.6. Tránh duplicate package instances

Nếu nhiều version của shared Backstage package được cài, có thể phát sinh type identity mismatch, context/API instance không đồng nhất hoặc bundle tăng kích thước.

Dùng dependency tree để tìm package bị duplicate. Nâng cấp/dedupe theo quy trình của package manager và kiểm tra peer dependency sau khi thay đổi. Không xóa lockfile tùy tiện để “làm sạch” vì có thể thay đổi hàng loạt dependency ngoài phạm vi.

## 13. Backend architecture mismatch

### 13.1. Legacy backend và new backend system

Một số plugin cung cấp cách tích hợp khác nhau tùy kiến trúc backend. Đọc đúng hướng dẫn tương ứng với app:

- App dùng backend registration kiểu cũ thì plugin cần entry point/API tương thích.
- App dùng backend system mới thì plugin phải cung cấp backend feature phù hợp hoặc có adapter/migration path.
- Một số plugin có package split riêng giữa backend và frontend.
- Một số plugin yêu cầu service API hoặc permission integration bổ sung.

Không copy đoạn import/register từ blog hoặc ví dụ của version khác mà không kiểm tra package hiện tại.

### 13.2. Dấu hiệu

- Backend import không tìm thấy plugin module.
- TypeScript báo plugin type không tương thích.
- Backend start nhưng route không được mount.
- Plugin khởi tạo nhưng dependency service không có.
- Config key bị từ chối do schema khác.
- Legacy router được gọi trong app đã chuyển backend architecture.

### 13.3. Cách xử lý

1. Xác định backend architecture hiện tại.
2. Xác định plugin version và integration guide.
3. Kiểm tra package entry point exports.
4. Dùng example cùng release line nếu có.
5. Chọn migration path hoặc version tương thích.
6. Chạy backend build/typecheck.
7. Kiểm tra plugin startup và route.
8. Smoke test endpoint.
9. Ghi rõ architecture assumption trong README.

## 14. Quy trình chẩn đoán theo thứ tự

Thực hiện từng bước, giữ lại bằng chứng và không thay đổi nhiều lớp cùng lúc.

### Bước 1 — Xác nhận đúng entity

- Xác nhận entity reference.
- Xác nhận Catalog entity tồn tại.
- Kiểm tra processing status.
- Kiểm tra annotation key/value.
- Kiểm tra annotation nằm trên đúng kind/entity.

Nếu entity không tồn tại hoặc chưa xử lý, sửa Catalog source/location trước.

### Bước 2 — Xác nhận plugin được render

- Kiểm tra frontend package.
- Kiểm tra route/entity extension registration.
- Kiểm tra permission/visibility.
- Kiểm tra browser console.
- Xác nhận plugin component đã mount.

Nếu extension không mount, sửa frontend registration/version; endpoint chưa phải nguyên nhân đầu tiên.

### Bước 3 — Xác định request path

- Browser gọi backend hay external API?
- Request path có đúng prefix?
- Response do Backstage hay downstream trả?
- Status code và body là gì?
- Request ID nào liên quan?

Nếu request không được gửi, kiểm tra frontend extension và API client. Nếu request được gửi, tiếp tục.

### Bước 4 — Xác minh backend route

- Backend plugin đã được đăng ký?
- Route được mount?
- Backend startup có lỗi?
- Reverse proxy có rewrite path?
- App đang dùng backend architecture nào?

Nếu route 404 tại Backstage, kiểm tra registration và path trước endpoint downstream.

### Bước 5 — Xác minh endpoint từ runtime thực

- DNS.
- TCP.
- TLS.
- Proxy/firewall.
- URL path/API version.
- Timeout/rate limit.
- Downstream health.

Nếu browser gọi, dùng browser network. Nếu backend gọi, kiểm tra từ backend environment.

### Bước 6 — Xác minh identity và quyền

- User identity.
- Backstage permission.
- Service credential.
- Token scope/expiry.
- Downstream role.
- Resource/namespace scope.

Chỉ cấp đúng quyền cần thiết.

### Bước 7 — Kiểm tra package/version

- package.json.
- lockfile.
- peer dependencies.
- duplicate packages.
- backend architecture.
- migration guide.

Chỉ nâng cấp hoặc hạ phiên bản theo compatibility evidence.

### Bước 8 — Sửa và xác minh

- Tạo thay đổi nhỏ nhất.
- Chạy validation.
- Khởi động/build lại.
- Kiểm tra cùng entity và endpoint.
- Kiểm tra một entity khác để tránh fix riêng một record.
- Kiểm tra log không còn lỗi.
- Ghi commit, release và kết quả.

## 15. Bảng triệu chứng và hướng điều tra

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
|---|---|---|
| Entity page không có plugin tab | Frontend extension chưa đăng ký hoặc permission ẩn | App route/extension và permission |
| Card hiện nhưng trống | Annotation thiếu/sai hoặc backend trả empty | Entity metadata và API response |
| Catalog entity không xuất hiện | Location/descriptor/processor lỗi | Catalog processing status |
| 404 từ Backstage API | Backend plugin route chưa mount hoặc path prefix sai | Backend log và browser request URL |
| 404 từ downstream | Endpoint path/API version sai | Backend outbound log và external API |
| 401 | Token thiếu, sai audience/issuer, hết hạn | Identity/service credential |
| 403 | Permission thiếu hoặc scope không đúng | Backend identity và downstream policy |
| 5xx | Plugin exception, config hoặc downstream error | Backend stack trace đã redacted |
| CORS error | Browser gọi cross-origin không được phép | Browser preflight và CORS config |
| TLS error | CA/hostname/certificate không hợp lệ | Backend trust store và endpoint cert |
| DNS error | Host không resolve trong runtime | DNS từ đúng container/network |
| Kubernetes plugin không thấy Pod | Annotation ID/namespace không khớp label/cluster | Entity annotation, Pod labels và cluster |
| GitHub card trống | project-slug, host integration hoặc token | Annotation và Git provider config |
| TechDocs không tải | ref, generator, publisher hoặc storage | TechDocs build/publish/reader |
| Build không compile | API/export/type mismatch | Package versions và peer dependencies |
| Plugin startup failure | Backend registration/architecture mismatch | Backend entry point và startup log |
| Chỉ staging lỗi | Config/secret/network khác production | Environment diff |
| Plugin lỗi sau upgrade | Package skew hoặc config schema đổi | Lockfile, release notes và config check |

## 16. Ví dụ điều tra end-to-end: Kubernetes plugin không thấy workload

### Tình huống

Component payments-api hiển thị trang Kubernetes nhưng không có Deployment hoặc Pod. Catalog entity vẫn tồn tại và portal frontend không có lỗi JavaScript.

### Điều tra

1. Mở entity YAML, xác nhận backstage.io/kubernetes-id là payments-api.
2. Mở Deployment manifest, xác nhận Pod template label backstage.io/kubernetes-id cũng là payments-api.
3. Xác nhận Pod template label thực sự được gắn vào Pod.
4. Xác nhận namespace commerce.
5. Xác nhận Backstage backend có cluster dev-cluster.
6. Xác nhận cluster locator/service locator tìm đúng cluster.
7. Kiểm tra backend log xem cluster nào được chọn và lỗi nào trả về.
8. Kiểm tra ServiceAccount có quyền list/get pods, deployments, events trong namespace.
9. Kiểm tra DNS/TLS/network từ backend tới Kubernetes API.
10. Kiểm tra plugin package và backend architecture tương thích.

### Các lỗi có thể gặp

| Sai lệch | Triệu chứng | Sửa |
|---|---|---|
| Annotation ID là payments-api nhưng Pod label là payments | Không tìm thấy workload | Đồng bộ ID |
| Label chỉ ở Deployment metadata, không ở Pod template | Không tìm thấy Pod | Thêm label vào template.metadata.labels |
| Namespace sai | Không thấy resource | Sửa namespace selector/annotation |
| Cluster chưa khai báo | Không có cluster data | Thêm cluster config đã được phê duyệt |
| Token hết hạn | 401 từ Kubernetes API | Rotate/renew credential |
| RBAC thiếu list pods | 403 hoặc resource bị ẩn | Cấp Role tối thiểu |
| Backend không reach API server | Timeout/TLS/DNS | Sửa egress/DNS/CA |
| Plugin version không tương thích | Backend không start hoặc runtime error | Align package versions |

### Xác minh sau sửa

- Catalog entity được xử lý lại.
- Plugin query trả resource mong đợi.
- Không có permission rộng ngoài scope.
- Pod/Deployment hiển thị đúng namespace/cluster.
- Một Component khác không bị ảnh hưởng.
- Log không chứa token hoặc secret.
- Thay đổi được ghi vào Git và có owner review.

## 17. Ví dụ điều tra end-to-end: GitHub plugin trả 404

### Tình huống

Entity page có GitHub card nhưng repository không được tìm thấy.

### Điều tra

1. Xác nhận annotation github.com/project-slug.
2. Kiểm tra value theo dạng organization/repository.
3. Xác nhận repository tồn tại trên đúng host.
4. Xác nhận GitHub integration config có cùng host.
5. Kiểm tra backend credential có được inject.
6. Xác định request 404 do Backstage proxy hay GitHub API trả về.
7. Kiểm tra token/app installation có quyền đọc repository.
8. Kiểm tra frontend plugin version và API client.
9. Kiểm tra network/DNS/TLS từ backend.
10. Kiểm tra rate limit và API path.

### Phân biệt 404

- Backstage route 404: frontend đang gọi route chưa được mount hoặc path sai.
- Proxy route 404: proxy config/path rewrite không khớp.
- Git provider 404: repository không tồn tại, host sai hoặc provider ẩn resource không có quyền.
- Entity metadata sai: slug chỉ tới repository khác hoặc thiếu organization.

Một số Git provider trả 404 cho resource private mà caller không có quyền, thay vì trả 403. Cần xác minh bằng service identity có quyền đã biết và audit của provider.

## 18. Ví dụ điều tra end-to-end: plugin hỏng sau nâng cấp

### Tình huống

Sau khi nâng Backstage package, frontend build lỗi và backend plugin không khởi tạo.

### Điều tra

1. So sánh commit trước/sau upgrade.
2. Kiểm tra Node và package manager version.
3. Kiểm tra package.json và lockfile.
4. Liệt kê plugin frontend/backend versions.
5. Đọc peerDependencies và release notes.
6. Kiểm tra package duplicate.
7. Xác định backend architecture.
8. Kiểm tra import/export và config schema thay đổi.
9. Tạo branch thử nghiệm với một nhóm package liên quan.
10. Chạy install immutable, lint, typecheck, tests và build.
11. Khởi động backend, xác minh plugin route.
12. Smoke test plugin trên entity đại diện.
13. Chỉ promotion sau khi staging validation đạt.

### Không nên làm

- Nâng toàn bộ dependency bằng một lệnh mà không xem diff.
- Xóa lockfile rồi cài lại trong production branch.
- Dùng force install để bỏ qua peer dependency.
- Hạ riêng một package shared core khi plugin yêu cầu API mới.
- Copy code đăng ký backend từ ví dụ khác release line.
- Chỉ test compile mà không test runtime endpoint.

## 19. Tạo minimal reproduction

Khi nguyên nhân chưa rõ, thu nhỏ phạm vi:

1. Chọn một entity thử nghiệm.
2. Chỉ giữ annotation liên quan.
3. Chỉ bật một plugin card/tab.
4. Dùng một endpoint hoặc một cluster sandbox.
5. Dùng service credential có quyền tối thiểu.
6. Giữ package set đúng lockfile.
7. Tắt các integration không liên quan trong lab.
8. Ghi request và response đã redacted.
9. Thay một biến mỗi lần.
10. Lưu kết quả thành issue hoặc pull request.

Minimal reproduction giúp phân biệt lỗi plugin với cấu hình của tổ chức. Không dùng production credential hoặc dữ liệu thật trong reproduction.

## 20. Remediation và phòng ngừa tái diễn

### 20.1. Quản lý annotation

- Dùng entity descriptor trong Git.
- Chuẩn hóa key/value qua template.
- Validate YAML và catalog schema trong CI.
- Kiểm tra annotation bắt buộc theo plugin.
- Kiểm tra workload label có khớp annotation.
- Gắn owner cho entity.
- Có catalog lint hoặc custom policy.
- Tránh copy annotation không dùng.

### 20.2. Quản lý endpoint

- Dùng config schema.
- Tách endpoint theo environment.
- Health check downstream.
- Quản lý CA/certificate.
- Kiểm soát egress.
- Dùng proxy backend cho secret-bearing API.
- Cấu hình timeout/retry.
- Monitor request status/latency.
- Không hardcode localhost hoặc endpoint cá nhân.

### 20.3. Quản lý plugin version

- Pin package versions theo release process.
- Giữ lockfile.
- Kiểm tra peer dependency.
- Nâng cấp theo nhóm nhỏ.
- Đọc release notes/migration guide.
- Chạy CI checks.
- Test cả frontend và backend.
- Dùng staging.
- Có rollback commit và artifact.
- Theo dõi deprecation và support policy.

### 20.4. Plugin ownership

Mỗi plugin tích hợp nên có:

- Owner.
- Business purpose.
- Source repository.
- Frontend/backend package list.
- Endpoint/dependency list.
- Auth method và credential owner.
- Required annotations.
- Permission scope.
- Dashboard/alert.
- Upgrade cadence.
- Runbook và recovery path.

## 21. Security khi điều tra plugin

- Redact Authorization header, cookie, token và secret.
- Không paste HAR hoặc backend config thô vào ticket.
- Không bật debug logging toàn bộ payload trong production.
- Không tắt TLS verification để bỏ qua certificate error.
- Không mở CORS wildcard để né preflight.
- Không cấp admin role để thử permission.
- Không đăng ký Catalog location từ nguồn không tin cậy.
- Không để plugin backend proxy tới URL tùy ý do user nhập.
- Giới hạn outbound host và request size.
- Kiểm tra SSRF risk nếu plugin nhận URL từ entity metadata hoặc user input.
- Giữ audit cho thay đổi endpoint, credential và permission.

Nếu annotation có thể trỏ tới URL, coi value là input không tin cậy cho tới khi validate allowlist. Backend plugin không nên fetch URL tùy ý từ entity mà không có policy chống SSRF.

## 22. Runbook xử lý plugin incident

### Khi tiếp nhận

1. Ghi plugin/entity/environment/version/time.
2. Xác định phạm vi ảnh hưởng.
3. Kiểm tra recent changes.
4. Lưu browser request và backend log đã redacted.
5. Xác định severity và user impact.

### Khi điều tra

1. Xác minh Catalog entity và annotation.
2. Xác minh frontend extension.
3. Xác minh backend registration và route.
4. Xác định request origin.
5. Kiểm tra endpoint, DNS, TLS và proxy.
6. Kiểm tra identity, token và permission.
7. Kiểm tra package/version/backend architecture.
8. Tạo minimal reproduction nếu cần.

### Khi khắc phục

1. Chọn một nguyên nhân đã có bằng chứng.
2. Tạo thay đổi nhỏ trong branch.
3. Chạy config/schema/type/build tests.
4. Test trên entity/endpoint lab.
5. Review bởi plugin owner.
6. Deploy staging.
7. Xác minh metric và log.
8. Promotion theo quy trình.
9. Theo dõi regression.

### Khi kết thúc

1. Xác nhận plugin hoạt động.
2. Xác nhận entity khác không bị ảnh hưởng.
3. Xác nhận security controls vẫn bật.
4. Lưu root cause và evidence.
5. Cập nhật docs/annotation schema/config owner.
6. Tạo follow-up cho automation hoặc dependency upgrade.
7. Đóng incident theo policy.

## 23. Bài thực hành: chẩn đoán ba lỗi Backstage plugin

### Mục tiêu

Người học xử lý ba tình huống độc lập trên Backstage lab: annotation không khớp, endpoint không truy cập được và plugin package không tương thích. Mỗi tình huống phải có bằng chứng trước/sau và không thay nhiều biến cùng lúc.

### Chuẩn bị

- Backstage app lab.
- Một Component payments-api trong Catalog.
- GitHub hoặc Git provider sandbox.
- Kubernetes cluster sandbox hoặc mock API.
- Một plugin frontend và backend.
- Browser Developer Tools.
- Backend logs.
- Package manifest và lockfile.
- Không dùng credential production.

### Kịch bản A — Annotation sai

1. Thay project-slug hoặc kubernetes-id bằng giá trị sai.
2. Refresh/reprocess entity.
3. Mở entity page và ghi nhận symptom.
4. Kiểm tra Catalog metadata.
5. Kiểm tra backend request/response.
6. Sửa annotation theo plugin schema.
7. Đồng bộ workload label nếu là Kubernetes plugin.
8. Reprocess entity và xác minh dữ liệu hiển thị.

Kết quả cần ghi: annotation key/value sai, entity nào bị ảnh hưởng, plugin đọc annotation ở đâu và cách xác minh sau sửa.

### Kịch bản B — Endpoint sai

1. Thay endpoint hostname/path trong lab config.
2. Khởi động backend và ghi log.
3. Xác định request được gọi từ browser hay backend.
4. Kiểm tra status, DNS, TLS và proxy.
5. Khôi phục endpoint đúng.
6. Kiểm tra auth/permission.
7. Xác minh request thành công và không có secret trong log.

Kết quả cần ghi: lớp gây lỗi, bằng chứng endpoint và runtime network, status code trước/sau.

### Kịch bản C — Version mismatch

1. Tạo branch lab.
2. Chọn một plugin package có peer dependency không phù hợp trong thử nghiệm có kiểm soát.
3. Cài dependencies và ghi lỗi install/typecheck/build.
4. Đối chiếu package versions và backend architecture.
5. Chọn version tương thích theo release notes.
6. Cập nhật package manifest và lockfile.
7. Chạy lint, typecheck, tests và build.
8. Khởi động backend và kiểm tra route/plugin.
9. Revert branch sau khi lưu evidence hoặc merge fix đã review.

Không cố ý làm hỏng nhánh chính hoặc môi trường dùng chung. Dùng branch riêng và package set có thể phục hồi.

### Bảng kết quả

| Kịch bản | Symptom | Root cause | Bằng chứng | Fix | Regression test |
|---|---|---|---|---|---|
| Annotation |  |  |  |  |  |
| Endpoint |  |  |  |  |  |
| Version |  |  |  |  |  |

### Câu hỏi phân tích

- Vì sao entity có thể tồn tại nhưng plugin card vẫn trống?
- Annotation trên Component có tự kế thừa từ Group hoặc System không?
- Làm sao biết 404 do Backstage route hay downstream endpoint?
- Vì sao curl từ laptop không chứng minh backend container reach được endpoint?
- CORS áp dụng cho request browser hay backend?
- Vì sao GitHub project-slug và GitHub catalog provider có vai trò khác nhau?
- Vì sao Kubernetes annotation và Pod label cần khớp?
- Vì sao quyền kubectl của developer không chứng minh ServiceAccount của Backstage có quyền?
- Package version khác nhau khi nào là hợp lệ và khi nào là mismatch?
- Vì sao backend architecture cũ/mới cần integration code tương thích?
- Vì sao cấp quyền admin không phải cách xử lý 403?
- Cần lưu evidence nào để ngăn lỗi tái diễn?

### Tiêu chí hoàn thành

- Xác định đúng entity và plugin.
- Phân loại đúng lỗi annotation, registration, endpoint, permission hoặc version.
- Có bằng chứng từ Catalog, browser network và backend log.
- Sửa annotation đúng schema và đúng entity.
- Xác minh endpoint từ đúng runtime.
- Cấp permission tối thiểu.
- Align package versions theo compatibility.
- Chạy validation/build/test và smoke test.
- Không lộ secret trong log hoặc evidence.
- Có root cause, fix và regression check.

## 24. Checklist chẩn đoán plugin

### Catalog và annotation

- [ ] Entity reference đúng.
- [ ] Catalog entity đã được ingest/processed.
- [ ] Không có processing error chưa xử lý.
- [ ] Annotation key đúng chính tả.
- [ ] Annotation value đúng format.
- [ ] Annotation đặt trên đúng entity kind.
- [ ] Workload label/namespace khớp annotation nếu plugin yêu cầu.
- [ ] Owner và relation hợp lệ.

### Frontend/backend registration

- [ ] Frontend package được cài.
- [ ] Route/entity extension đã đăng ký.
- [ ] Permission không ẩn plugin ngoài ý muốn.
- [ ] Backend package được cài.
- [ ] Backend plugin khởi tạo thành công.
- [ ] Route được mount.
- [ ] Backend architecture phù hợp plugin version.

### Endpoint và network

- [ ] Request path và base URL đúng.
- [ ] Xác định request chạy từ browser hay backend.
- [ ] DNS resolve từ đúng runtime.
- [ ] TLS certificate và CA chain hợp lệ.
- [ ] Proxy/reverse proxy path đúng.
- [ ] CORS chỉ cấu hình khi browser cần cross-origin.
- [ ] Timeout/retry có giới hạn.
- [ ] Egress allowlist đúng.

### Identity và permission

- [ ] User identity hợp lệ.
- [ ] Backstage permission phù hợp.
- [ ] Service credential được inject.
- [ ] Token còn hạn và đúng scope.
- [ ] Downstream role cho đúng resource.
- [ ] Không cấp quyền admin rộng.
- [ ] Secret đã được redacted khỏi log.

### Version và validation

- [ ] Node/package manager phù hợp.
- [ ] Package manifest và lockfile đồng bộ.
- [ ] Peer dependencies thỏa mãn.
- [ ] Không có duplicate package ngoài ý muốn.
- [ ] Frontend/backend plugin versions tương thích.
- [ ] Config schema check pass.
- [ ] Lint/typecheck/test/build pass.
- [ ] Staging smoke test pass.
- [ ] Rollback path và owner được ghi.

## 25. Tự đánh giá

Người học hoàn thành bài khi có thể xác định plugin đang lỗi ở lớp nào, đưa ra bằng chứng đủ để phân biệt annotation, frontend registration, backend route, endpoint, permission và package compatibility; sau đó sửa đúng nguyên nhân và chứng minh plugin hoạt động trở lại.

**Sai lầm cần tránh:** sửa annotation khi entity chưa được ingest; đặt annotation lên sai entity kind; nhầm 404 từ Backstage với 404 từ downstream; kiểm tra endpoint chỉ từ laptop; mở CORS wildcard; tắt TLS verification; cấp admin để xử lý 403; ép cài dependency không tương thích; trộn legacy backend với new backend registration; và log token để debug.

Kết quả cuối cùng là một quy trình troubleshooting có thể lặp lại: bắt đầu từ entity và request thực tế, kiểm tra từng lớp theo thứ tự, thay đổi có kiểm soát, xác minh bằng cùng điều kiện trước/sau và lưu lại root cause để ngăn sự cố tái diễn.

