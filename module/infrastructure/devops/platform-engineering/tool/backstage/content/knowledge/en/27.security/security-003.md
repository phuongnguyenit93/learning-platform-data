# Giới hạn proxy endpoint, URL reader và địa chỉ đích được phép

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích rủi ro SSRF khi backend nhận URL hoặc chuyển tiếp request ra ngoài.
- Khai báo proxy endpoint với upstream target cố định.
- Giới hạn HTTP methods, request headers và credentials được chuyển tiếp qua proxy.
- Hiểu sự khác nhau giữa các chế độ credentials của proxy.
- Cấu hình backend.reading.allow để giới hạn host và path được phép đọc.
- Phân biệt host thuộc integration đã cấu hình với host cần allowlist tường minh.
- Bảo vệ URL Reader khỏi redirect chain dẫn tới địa chỉ ngoài allowlist.
- Kết hợp allowlist ở ứng dụng với network egress policy.
- Kiểm thử proxy và URL Reader bằng các trường hợp được phép, bị từ chối và chuyển hướng.

## 1. Vì sao cần giới hạn địa chỉ đích?

Backstage backend thường phải gọi các hệ thống khác: Git provider, hệ thống CI/CD, dịch vụ triển khai, tài liệu nội bộ hoặc API của cloud provider. Hai cơ chế phổ biến thực hiện các request này là:

- **Proxy backend:** cho frontend gọi API bên ngoài thông qua một route của Backstage.
- **UrlReaderService:** cho backend plugin đọc file hoặc cây thư mục từ URL, thường là nội dung repository được Catalog và TechDocs sử dụng.

Nếu đích đến có thể bị điều khiển bởi request hoặc dữ liệu do người dùng đăng ký, backend có thể trở thành một điểm trung gian để truy cập dịch vụ nội bộ. Đây là nhóm rủi ro Server-Side Request Forgery (SSRF).

Ví dụ, một người dùng đăng ký URL trỏ tới một dịch vụ có thể truy cập từ mạng backend. Nếu UrlReader hoặc proxy fetch URL đó bằng quyền mạng của Backstage, request có thể chạm tới API quản trị, database gateway hoặc metadata endpoint của cloud provider.

Với **DEVOPS_BACKSTAGE**, proxy có thể phục vụ API deployment hoặc CI/CD, còn UrlReader có thể lấy catalog-info.yaml, TechDocs và các file cấu hình từ SCM. Mỗi luồng cần có danh sách đích được phép và giới hạn rõ ràng về phương thức, đường dẫn và credentials.

## 2. Hai cơ chế allowlist có phạm vi khác nhau

| Cơ chế | Cấu hình | Giới hạn | Nơi sử dụng |
| --- | --- | --- | --- |
| Proxy endpoints | proxy.endpoints | Route proxy và upstream target đã khai báo | Frontend gọi API bên ngoài qua Backstage |
| URL Reader | backend.reading.allow | Host và path được phép đọc | Backend đọc nội dung từ URL |

backend.reading.allow không phải allowlist chung cho mọi HTTP request trong Backstage. Nó kiểm soát UrlReader. Proxy backend có danh sách endpoint và target riêng trong proxy.endpoints.

Không nên tạo một endpoint proxy chung nhận targetUrl từ query string hoặc request body. Hãy khai báo từng upstream cụ thể trong cấu hình để người dùng chỉ có thể gọi những đích mà operator đã duyệt.

~~~mermaid
flowchart TD
    USER[Developer]
    USER --> FRONT[Backstage Frontend]
    FRONT --> PROXY[Proxy Backend]
    PROXY --> P_ALLOW[Configured proxy endpoint]
    P_ALLOW --> API[Approved upstream API]
    USER --> CATALOG[Software Catalog]
    CATALOG --> URLR[UrlReaderService]
    URLR --> R_ALLOW[backend.reading.allow]
    R_ALLOW --> SCM[Approved SCM or documentation host]
    P_ALLOW -. blocked .-> INTERNAL[Internal metadata or admin endpoint]
    R_ALLOW -. blocked .-> INTERNAL
~~~

## 3. Khai báo proxy endpoint với target cố định

Proxy plugin được cấu hình dưới root key proxy trong app-config.yaml. Mỗi key trong proxy.endpoints tạo một route bên dưới prefix mà proxy plugin được mount. Với backend mặc định, route thường có dạng /api/proxy/<endpoint>.

Ví dụ:

~~~yaml
proxy:
  endpoints:
    /deployment-read:
      target: https://deployments-api.internal.example
      credentials: require
      allowedMethods:
        - GET
      allowedHeaders:
        - Accept
      changeOrigin: true
~~~

Frontend có thể gọi:

~~~ts
const response = await fetch('/api/proxy/deployment-read/v1/services/orders-api');
~~~

Proxy chuyển request tới upstream đã khai báo. Phần path phía sau route có thể được chuyển tiếp theo quy tắc rewrite mặc định hoặc theo pathRewrite được cấu hình.

Trong ví dụ, target được cố định là deployments-api.internal.example. Frontend không thể thay target sang host tùy ý bằng cách truyền một URL mới. Tuy nhiên, phần suffix sau route proxy vẫn có thể được chuyển tiếp tới upstream theo path rewrite. Target cố định không tự tạo path allowlist: nếu upstream có nhiều API, caller có thể thử các path khác trong phạm vi được expose.

Nếu chỉ muốn công bố một số thao tác, hãy tạo endpoint riêng cho từng API function hoặc dùng backend plugin để ánh xạ route cố định sang request upstream đã kiểm tra. Không dựa vào allowedMethods để giới hạn path vì thuộc tính này chỉ giới hạn HTTP verb. Upstream vẫn cần authorization cho từng tài nguyên và hành động.

### 3.1. Không nhận target từ input người dùng

Không thiết kế endpoint theo kiểu:

~~~text
/api/proxy?target=https://some-host.example
~~~

Hoặc tạo một route backend tự fetch URL lấy từ query parameter, entity annotation hay form Scaffolder mà không có validation và allowlist độc lập.

Nếu người dùng có thể chọn URL, họ có thể thử:

- localhost hoặc loopback address.
- Địa chỉ private network của tổ chức.
- Cloud instance metadata endpoint.
- Kubernetes API hoặc service quản trị nội bộ.
- Host hợp lệ nhưng có redirect tới một địa chỉ nhạy cảm.

Hãy ánh xạ lựa chọn nghiệp vụ thành một tập target đã cấu hình. Ví dụ environment=staging và environment=production chỉ được chọn giữa hai endpoint đã duyệt trong cấu hình; không cho phép client gửi hostname hoặc scheme tùy ý.

### 3.2. Giới hạn HTTP methods

Proxy endpoint có thể giới hạn method được chuyển tiếp bằng allowedMethods:

~~~yaml
proxy:
  endpoints:
    /deployment-status:
      target: https://deployments-api.internal.example
      credentials: require
      allowedMethods:
        - GET
~~~

Nếu frontend chỉ cần đọc trạng thái, chỉ cho phép GET. Không mở POST, PUT, PATCH hoặc DELETE khi chức năng không cần chúng.

Nếu endpoint thực sự cần thao tác ghi, hãy khai báo đúng tập method cần thiết và kiểm tra authorization ở upstream hoặc trong một backend plugin chuyên biệt. Việc cho phép method ở proxy chỉ giới hạn HTTP verb; nó không tự xác minh người dùng có quyền restart, deploy hoặc xóa workload nào.

### 3.3. Giới hạn request và response headers

Proxy chỉ chuyển tiếp một tập header an toàn mặc định. Muốn chuyển tiếp header khác, chẳng hạn Authorization, cần khai báo rõ trong allowedHeaders.

~~~yaml
proxy:
  endpoints:
    /deployment-read:
      target: https://deployments-api.internal.example
      credentials: require
      allowedMethods:
        - GET
      allowedHeaders:
        - Accept
        - Content-Type
~~~

Không thêm các header nhạy cảm vào danh sách nếu upstream không cần:

- Cookie
- X-Auth-Request-User
- Authorization
- Header nội bộ mang identity hoặc session của reverse proxy

allowedHeaders áp dụng cho header gửi tới upstream và header trả về frontend. Hãy chỉ cho phép các header cần thiết ở cả hai chiều, tránh vô tình chuyển tiếp dữ liệu xác thực hoặc thông tin nội bộ.

## 4. Hiểu credentials policy của proxy

Proxy endpoint có thuộc tính credentials với ba lựa chọn:

| Giá trị | Yêu cầu | Có chuyển Backstage credentials tới upstream? |
| --- | --- | --- |
| require | Caller phải có user hoặc service credentials | Không |
| forward | Caller phải có user hoặc service credentials | Có |
| dangerously-allow-unauthenticated | Không yêu cầu Backstage credentials | Không, trừ trường hợp cho phép chuyển tiếp Authorization |

Nếu không khai báo, proxy dùng require.

### 4.1. Ưu tiên require

~~~yaml
proxy:
  endpoints:
    /build-status:
      target: https://ci.example.internal
      credentials: require
      allowedMethods:
        - GET
~~~

require xác nhận caller có Backstage user hoặc service credentials. Proxy không gửi các credentials này tới upstream. Đây thường là lựa chọn phù hợp khi proxy route cần được bảo vệ bởi authentication của Backstage, còn upstream dùng một cơ chế xác thực riêng.

Lưu ý: require chỉ kiểm tra request có credentials phù hợp. Nó không thay thế permission policy cho từng service, project hoặc hành động.

### 4.2. Chỉ dùng forward khi upstream hiểu Backstage credentials

~~~yaml
proxy:
  endpoints:
    /backstage-aware-api:
      target: https://api.example.internal
      credentials: forward
      allowedMethods:
        - GET
~~~

forward yêu cầu caller đã xác thực và chuyển Backstage credentials tới upstream. Chỉ dùng khi upstream thực sự biết cách xác minh và diễn giải token của Backstage.

Không dùng forward để thay thế OAuth token của GitHub, GitLab hoặc cloud provider. Backstage token không tự động trở thành token của hệ thống bên ngoài.

### 4.3. Hạn chế dangerously-allow-unauthenticated

~~~yaml
proxy:
  endpoints:
    /public-status:
      target: https://status.example.com
      credentials: dangerously-allow-unauthenticated
      allowedMethods:
        - GET
~~~

Lựa chọn này bỏ yêu cầu Backstage credentials cho route. Chỉ sử dụng với dữ liệu thực sự công khai, không có thao tác nhạy cảm và không cần bảo vệ theo user identity.

Nếu cấu hình allowedHeaders: ['Authorization'], Backstage token do caller gửi có thể được chuyển tiếp tới upstream. Vì vậy, không bật header này cho route công khai nếu không có lý do rõ ràng.

**Cảnh báo quan trọng:** nếu backend.auth.dangerouslyDisableDefaultAuthPolicy: true, thuộc tính credentials của proxy không còn tác dụng; proxy sẽ hành xử như thể mọi endpoint dùng dangerously-allow-unauthenticated. Không dùng cấu hình này trong production để xử lý nhanh lỗi authentication. [Proxying](https://backstage.io/docs/plugins/proxying/)

## 5. Cẩn thận khi inject secret vào proxy headers

Proxy hỗ trợ khai báo header cố định từ cấu hình:

~~~yaml
proxy:
  endpoints:
    /pagerduty:
      target: https://api.pagerduty.com
      credentials: require
      allowedMethods:
        - GET
      headers:
        Authorization: Token token=${PAGERDUTY_TOKEN}
~~~

Secret được inject vào request gửi tới upstream. Khi một người dùng có thể gọi route này, họ có thể khiến Backstage sử dụng credential đã inject để thực hiện request.

Điều đó có nghĩa:

- Caller không cần biết secret để sử dụng quyền mà secret đại diện.
- Nếu upstream cho phép thao tác ghi, người dùng có thể thực hiện thao tác đó qua proxy.
- Nếu route chuyển tiếp nhiều path, người dùng có thể gọi nhiều chức năng của upstream bằng cùng credential.

Vì vậy:

1. Dùng token có scope tối thiểu.
2. Giới hạn method bằng allowedMethods.
3. Chỉ expose các path upstream cần thiết.
4. Không dùng token quản trị hoặc token có quyền rộng.
5. Không ghi secret vào log hoặc trả secret về frontend.
6. Với thao tác nhạy cảm, tạo backend plugin riêng để xác thực user, kiểm tra permission và ánh xạ từng hành động sang API upstream.

Backstage Threat Model khuyến nghị tránh inject authentication headers vào proxy nếu có thể. Nếu vẫn cần, hãy giới hạn tối đa phương thức và quyền của token. [Threat Model — Proxy](https://backstage.io/docs/next/overview/threat-model/)

## 6. Giới hạn host và path bằng backend.reading.allow

UrlReaderService cho phép backend plugin đọc file hoặc thư mục từ các URL. Các integration như GitHub, GitLab và Bitbucket có reader riêng, có thể dùng thông tin xác thực integration đã cấu hình.

Đối với các host ngoài integration points thông thường, operator cần khai báo trong backend.reading.allow.

Ví dụ:

~~~yaml
backend:
  reading:
    allow:
      - host: git.example.internal
        paths:
          - /platform/backstage-catalog/
          - /platform/techdocs/
      - host: '*.trusted-docs.example.org'
        paths:
          - /public/
~~~

Mỗi entry có:

| Field | Ý nghĩa |
| --- | --- |
| host | Hostname chính xác hoặc wildcard subdomain được phép |
| paths | Danh sách path được phép; nếu bỏ qua, mọi path trên host đó được cho phép |

Host wildcard như *.trusted-docs.example.org mở rộng phạm vi tới các subdomain phù hợp. Không dùng wildcard rộng nếu chỉ cần một hostname cụ thể. Path restriction giúp thu hẹp vùng dữ liệu UrlReader có thể truy cập trên host đó.

Ví dụ chỉ cần đọc Catalog descriptors ở một repository:

~~~yaml
backend:
  reading:
    allow:
      - host: git.example.internal
        paths:
          - /platform/catalog-descriptors/
~~~

Không thêm *, toàn bộ domain công cộng hoặc một domain do người dùng tự kiểm soát chỉ để làm cho import URL hoạt động. Allowlist là quyết định tin cậy của operator: Backstage backend được phép đọc dữ liệu từ những đích này thay mặt người dùng.

## 7. Dùng UrlReaderService trong backend plugin

Backend plugin nhận UrlReader qua dependency injection:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const repositoryDocsPlugin = createBackendPlugin({
  pluginId: 'repository-docs',
  register(env) {
    env.registerInit({
      deps: {
        urlReader: coreServices.urlReader,
      },
      async init({ urlReader }) {
        const response = await urlReader.read(
          'https://git.example.internal/platform/catalog-descriptors/blob/main/catalog-info.yaml',
        );

        const content = await response.buffer();
        // Parse và xử lý nội dung sau khi reader đã kiểm tra URL.
      },
    });
  },
});
~~~

Hãy dùng coreServices.urlReader thay cho một fetch() tùy ý khi chức năng cần đọc nội dung URL theo cơ chế integration và allowlist của Backstage. Nếu viết custom URL reader, cần triển khai cùng mức kiểm soát host/path và các biện pháp bảo vệ tương đương.

### 7.1. URL Reader hoạt động bằng service context

UrlReader không tự áp dụng Backstage Permission Framework hoặc quyền truy cập cá nhân của người dùng.

Ví dụ Catalog descriptor có thể dùng placeholder:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-platform
  definition:
    $text: https://git.example.internal/platform/private-api/openapi.yaml
~~~

Khi Catalog xử lý placeholder, backend đọc file bằng quyền của integration/service đã cấu hình. Một người dùng có thể gián tiếp đưa nội dung đó vào Catalog dù bản thân họ không có quyền đọc repository trên Git provider.

Nếu yêu cầu bảo mật là mỗi người dùng chỉ được đọc tài liệu mà chính họ có quyền truy cập, không dựa vào UrlReader service context để thực hiện kiểm soát đó. Hãy dùng resolver hoặc backend flow có authorization theo user, hoặc disable/replace placeholder resolvers có thể đọc dữ liệu vượt quá quyền người dùng.

## 8. Phòng chống SSRF ở nhiều lớp

Allowlist ứng dụng là một lớp bảo vệ. Với Backstage production, cần kết hợp kiểm soát ở network và hạ tầng.

### 8.1. Giữ allowlist nhỏ

- Chỉ thêm hostname thực sự cần cho Catalog, TechDocs và plugin.
- Ưu tiên hostname cụ thể thay vì wildcard nhiều cấp.
- Giới hạn paths theo repository hoặc API prefix.
- Không cho phép cloud metadata endpoints hoặc host chứa thông tin quản trị.
- Xóa entry không còn được sử dụng.

### 8.2. Kiểm soát network egress

Network policy hoặc firewall egress nên chặn Backstage truy cập các địa chỉ và port nhạy cảm không phục vụ nghiệp vụ:

- Loopback và link-local ranges.
- Cloud instance metadata endpoints.
- Database management ports.
- Kubernetes control plane hoặc service account endpoints không cần thiết.
- Admin interfaces và internal control APIs.
- Private network segments không nằm trong danh sách tích hợp.

Nếu Backstage cần đọc SCM hoặc gọi API nội bộ, chỉ mở kết nối tới các endpoint đã được duyệt. Kiểm soát egress giúp giảm tác động khi một URL reader, plugin hoặc cấu hình bị lợi dụng.

### 8.3. Chú ý redirect chain

Một URL ban đầu hợp lệ có thể trả HTTP redirect sang host khác. Nếu không kiểm tra từng redirect destination, attacker có thể lợi dụng host được allowlist để chuyển request tới địa chỉ nội bộ không được phép.

Vào ngày 21-01-2026, Backstage công bố advisory GHSA-q2x5-4xjx-c6p9: FetchUrlReader trong một số phiên bản @backstage/backend-defaults tự động theo redirect, khiến redirect có thể vượt qua backend.reading.allow. Các phiên bản đã sửa được công bố gồm:

| Nhánh package | Phiên bản đã sửa |
| --- | --- |
| 0.12.x | 0.12.2 |
| 0.13.x | 0.13.2 |
| 0.14.x | 0.14.1 |
| 0.15.x | 0.15.0 trở lên |

Backstage v1.47.0 cũng ghi nhận thay đổi để coreServices.urlReader kiểm tra redirect chain theo allowlist. Mỗi destination trong chuỗi redirect phải được cho phép. Khi nâng cấp, hãy kiểm tra phiên bản thực tế của @backstage/backend-defaults trong lockfile và dùng bản đã vá phù hợp với release train đang triển khai.

Trong thời gian xử lý nâng cấp:

- Chỉ allowlist host do tổ chức kiểm soát và không có open redirect.
- Chặn egress tới internal sensitive endpoints bằng network policy.
- Kiểm tra các redirect của domain được phép.

Không dựa vào việc URL ban đầu nằm trong allowlist để kết luận toàn bộ redirect chain an toàn. [GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9) · [Backstage v1.47.0 Release Notes](https://backstage.io/docs/releases/v1.47.0/)

## 9. Viết custom URL reader an toàn

Một số tổ chức cần đọc tài liệu từ hệ thống nội bộ không có integration reader sẵn. Backstage cho phép cung cấp custom UrlReaderService qua service factory.

Custom reader cần:

1. Kiểm tra protocol, hostname, port và path trước khi gửi request.
2. Chỉ chấp nhận host được cấu hình hoặc do operator kiểm soát.
3. Kiểm tra mọi redirect destination, không chỉ URL ban đầu.
4. Không cho phép URL trỏ tới loopback, metadata hoặc internal admin endpoint.
5. Áp dụng timeout, giới hạn kích thước response và xử lý lỗi.
6. Không chuyển credentials của integration sang một host khác ngoài ý muốn.
7. Dùng network egress policy như lớp bảo vệ bổ sung.

Ví dụ predicate đơn giản cho reader chỉ phục vụ một hostname:

~~~ts
const predicate = (url: URL) =>
  url.protocol === 'https:' &&
  url.hostname === 'docs.example.internal' &&
  (url.port === '' || url.port === '443');
~~~

Predicate này chỉ minh họa việc kiểm tra host/protocol. Implementation đầy đủ vẫn cần xác thực path, redirect, response size và các yêu cầu riêng của hệ thống tài liệu. Không xem một predicate hostname là giải pháp SSRF hoàn chỉnh.

## 10. Kiểm tra proxy endpoint và URL Reader

Nên kiểm thử cấu hình và hành vi thực tế, không chỉ xác nhận Backstage khởi động thành công.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Gọi proxy route đã khai báo bằng user token | Được xử lý theo credentials policy |
| Gọi proxy route require không có credentials | Bị từ chối |
| Gửi method không nằm trong allowedMethods | Bị proxy từ chối |
| Gửi header không nằm trong allowlist | Header không được chuyển tiếp |
| Gọi endpoint có target cố định với path hợp lệ | Request tới đúng upstream |
| Thử truyền URL đích mới qua query/body | Không thể thay đổi upstream target |
| URL Reader đọc host và path được phép | Thành công |
| URL Reader đọc hostname không được allowlist | Bị từ chối |
| URL Reader đọc path ngoài phạm vi | Bị từ chối |
| URL ban đầu hợp lệ nhưng redirect tới host không được phép | Redirect bị chặn |
| Catalog placeholder đọc repository private | Chỉ hoạt động theo service/integration context đã cấu hình |
| Network egress tới metadata endpoint | Bị firewall/network policy chặn |

### 10.1. Kiểm tra cấu hình proxy

Với mỗi proxy endpoint, ghi nhận:

- Route public mà frontend gọi.
- Upstream target và port.
- HTTP methods cần thiết.
- Request/response headers được phép.
- Credentials policy.
- Secret được inject (nếu có), owner và scope.
- Người chịu trách nhiệm duyệt thay đổi cấu hình.

### 10.2. Kiểm tra URL Reader

Với mỗi allowlist entry, ghi nhận:

- Hostname và chủ sở hữu.
- Integration hoặc plugin sử dụng host đó.
- Path prefix cần đọc.
- Loại dữ liệu có thể truy cập.
- Redirect behavior.
- Network egress rules tương ứng.

## 11. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Proxy trả 404 | Route key không khớp path frontend gọi | Kiểm tra proxy.endpoints và prefix /api/proxy |
| Proxy trả 401 | credentials: require nhưng caller không có Backstage credentials | Kiểm tra sign-in và auth policy |
| Proxy trả 403 hoặc method error | Method không nằm trong allowedMethods | Chỉ thêm method nếu nghiệp vụ thực sự cần |
| Upstream không nhận Authorization | Header chưa được khai báo trong allowedHeaders | Chỉ allow Authorization nếu upstream cần và token phù hợp |
| Upstream nhận cookie ngoài ý muốn | Header forwarding quá rộng hoặc cấu hình proxy tùy chỉnh | Giới hạn allowedHeaders, rà soát response headers |
| Proxy endpoint dùng secret có thể bị lạm dụng | Nhiều người có thể gọi route với credential được inject | Giảm token scope, giới hạn method/path hoặc chuyển sang backend plugin |
| Tất cả proxy route bỗng cho phép anonymous | backend.auth.dangerouslyDisableDefaultAuthPolicy đang bật | Khôi phục default auth policy và kiểm tra từng endpoint |
| UrlReader báo host không được phép | Thiếu entry trong backend.reading.allow hoặc sai hostname | Thêm đúng host và path tối thiểu |
| UrlReader đọc được quá nhiều nội dung | Entry không có paths hoặc wildcard quá rộng | Thu hẹp host/path và xóa entry thừa |
| URL Reader lấy dữ liệu mà user không có quyền xem | Reader dùng service context | Dùng resolver/flow có authorization theo user hoặc tắt resolver |
| Redirect dẫn tới host nội bộ | Dependency chưa vá hoặc custom reader không kiểm tra redirect | Nâng cấp package và kiểm tra từng redirect destination |
| URL Reader vẫn truy cập được private network | Chỉ dựa vào allowlist ứng dụng | Bổ sung firewall hoặc network egress policy |

## 12. Quy trình thiết kế allowlist

1. **Xác định use case:** frontend cần gọi API nào, backend cần đọc repository hoặc tài liệu nào?
2. **Chọn cơ chế:** proxy cho route frontend cần truy cập upstream; UrlReader cho việc đọc file/tree.
3. **Liệt kê destination:** ghi rõ hostname, port, path và owner của upstream.
4. **Giới hạn route proxy:** khai báo target cố định, chỉ expose path cần thiết.
5. **Giới hạn proxy behavior:** chọn credentials require, allowedMethods và allowedHeaders tối thiểu.
6. **Giới hạn URL Reader:** khai báo host chính xác và path prefix cần thiết trong backend.reading.allow.
7. **Kiểm tra redirect:** bảo đảm dependency đã vá và redirect chain tuân theo allowlist.
8. **Bổ sung egress controls:** chặn metadata, loopback và internal control plane không cần thiết.
9. **Kiểm thử:** xác nhận request hợp lệ thành công và các đích/method/header ngoài phạm vi bị từ chối.
10. **Rà soát định kỳ:** loại bỏ endpoint, secret và host không còn được sử dụng.

## 13. Bài tập thực hành

### Bài tập A — Giới hạn proxy cho deployment API

Frontend cần đọc trạng thái deployment của Component. API upstream chỉ cần GET.

Yêu cầu:

1. Khai báo một proxy endpoint có target cố định.
2. Chỉ cho phép GET.
3. Chỉ cho phép các request headers cần thiết.
4. Dùng credentials require.
5. Giải thích vì sao frontend không được chọn hostname upstream.

### Bài tập B — Phân biệt credentials policy

Một endpoint proxy gọi API nội bộ có thể nhận Backstage user token hoặc secret được inject trong cấu hình.

Yêu cầu:

1. So sánh require, forward và dangerously-allow-unauthenticated.
2. Xác định trường hợp upstream có thể xác minh Backstage token.
3. Giải thích rủi ro khi inject Authorization header có quyền rộng.
4. Đề xuất giới hạn method và scope của token.

### Bài tập C — Xây dựng URL Reader allowlist

Catalog cần đọc descriptor từ hai repository trên SCM nội bộ và tài liệu từ một host riêng.

Yêu cầu:

1. Khai báo host cụ thể trong backend.reading.allow.
2. Giới hạn path theo repository hoặc thư mục.
3. Giải thích tác động khi bỏ paths.
4. Xác định vì sao wildcard subdomain quá rộng làm tăng rủi ro.

### Bài tập D — Kiểm tra SSRF và redirects

Một host được allowlist có endpoint redirect tới một IP nội bộ.

Yêu cầu:

1. Mô tả cách redirect chain có thể vượt allowlist nếu reader không kiểm tra từng đích.
2. Kiểm tra phiên bản @backstage/backend-defaults.
3. Xác định bản vá phù hợp với nhánh package đang dùng.
4. Đề xuất network egress policy để chặn metadata endpoint.

### Bài tập E — Rà soát security của portal

Developer portal có proxy tới CI/CD và UrlReader đọc TechDocs.

Yêu cầu:

1. Lập danh sách proxy routes, methods, headers và credentials.
2. Lập danh sách UrlReader hosts và paths.
3. Xác định dữ liệu nào được đọc trong service context.
4. Viết test cho unauthorized proxy request, host bị cấm và redirect ngoài allowlist.
5. Đề xuất lịch rà soát và thu hồi allowlist không còn cần thiết.

## 14. Ghi nhớ

Proxy endpoint phải có upstream target được operator khai báo rõ ràng, giới hạn method, headers và credentials theo chức năng. credentials require là mặc định phù hợp cho phần lớn route cần người dùng đã xác thực; forward chỉ dành cho upstream hiểu Backstage token; anonymous access và secret injection cần phạm vi rất hẹp.

UrlReader cần allowlist host/path tối thiểu qua backend.reading.allow. Reader hoạt động trong service context nên không tự bảo đảm người dùng chỉ đọc dữ liệu mà họ có quyền ở hệ thống nguồn. Luôn kiểm tra redirect chain, cập nhật dependency đã vá SSRF và bổ sung network egress controls để ngăn truy cập tới metadata hoặc internal endpoints.

## Tài liệu chính thức để đối chiếu

- [Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Url Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/)
- [Catalog Descriptor Format — URL allowlist](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md)
- [GHSA-q2x5-4xjx-c6p9 — URL Reader SSRF advisory](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9)
- [Backstage v1.47.0 Release Notes — Redirect validation](https://backstage.io/docs/releases/v1.47.0/)
