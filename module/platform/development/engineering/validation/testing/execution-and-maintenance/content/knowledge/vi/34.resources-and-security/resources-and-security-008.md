# Kiểm tra test không vô tình thao tác sai endpoint hoặc môi trường

Một test có thể được viết đúng nhưng vẫn gây hậu quả nếu kết nối nhầm endpoint. Ví dụ, test xóa dữ liệu dùng base URL của production, script cleanup nhận nhầm database thật, browser automation đăng nhập vào tenant khách hàng hoặc job CI lấy nhầm credential triển khai. Những sự cố này thường bắt nguồn từ cấu hình môi trường thiếu rõ ràng, fallback tiện lợi, URL được ghép động hoặc quyền truy cập quá rộng.

Kiểm tra endpoint và môi trường là lớp bảo vệ bắt buộc trước khi test tạo, sửa, xóa hoặc gửi dữ liệu. Mục tiêu là xác định đích đến một cách tường minh, chỉ cho phép các đích được phê duyệt, dùng credential có phạm vi hẹp và chặn ở nhiều lớp nếu cấu hình sai. Không dựa vào một biến như `NODE_ENV=test` để kết luận request sẽ đi tới hệ thống test; biến đó thường chỉ mô tả chế độ chạy của ứng dụng, không xác nhận máy chủ đích.

## 1. Những endpoint cần kiểm soát

Một test run có thể giao tiếp với nhiều hệ thống, không chỉ API chính:

| Endpoint/tài nguyên | Ví dụ | Rủi ro khi cấu hình nhầm |
|---|---|---|
| Web/API base URL | Ứng dụng web, REST hoặc GraphQL API | Đăng nhập, tạo đơn, cập nhật hoặc xóa dữ liệu thật |
| Database | JDBC URL, connection string, schema | Migration, truncate hoặc cleanup nhầm database |
| Identity provider | OAuth/OIDC issuer, SSO, token endpoint | Tạo session hoặc tác động tài khoản thật |
| Message broker | Queue, topic, event bus | Phát message vào luồng xử lý production |
| Object storage | Bucket, container, blob endpoint | Ghi đè hoặc xóa tệp thật |
| Email/SMS/payment | SMTP, notification, payment gateway | Gửi thông báo hoặc giao dịch thật |
| Webhook/callback | URL nhận event hoặc callback | Gọi nhầm dịch vụ bên ngoài hoặc endpoint production |
| Browser/Grid | Selenium Grid, Playwright browser service | Tạo session trên hạ tầng không dành cho test |
| Cloud control plane | Region, project, subscription, account | Tạo hoặc xóa tài nguyên ngoài phạm vi test |

Lập danh mục endpoint theo môi trường và ghi rõ owner, hostname, port, giao thức, tenant/project, loại dữ liệu và quyền được phép. Một môi trường “staging” vẫn có thể kết nối tới payment thật hoặc dùng dữ liệu gần production; tên môi trường không tự chứng minh mọi dependency đều an toàn.

## 2. Phân biệt chế độ chạy với môi trường đích

Các biến sau có ý nghĩa khác nhau:

- `NODE_ENV=test`, `SPRING_PROFILES_ACTIVE=test` hoặc profile tương tự thường chọn cấu hình ứng dụng/test framework.
- `TEST_TARGET_ENV` mô tả môi trường đích mà test được phép thao tác, ví dụ `local`, `qa` hoặc `staging-test`.
- `API_BASE_URL`, `DB_URL`, `OIDC_ISSUER` và `STORAGE_ENDPOINT` xác định địa chỉ thực tế của từng dependency.
- Credential và tenant/project xác định danh tính cùng phạm vi quyền của request.

Không suy ra `TEST_TARGET_ENV` từ `NODE_ENV`. Cũng không tự chuyển sang `localhost`, staging hoặc production khi biến URL bị thiếu. Nếu một cấu hình bắt buộc chưa được cung cấp, test phải dừng trước khi thực hiện request.

Môi trường đích nên là enum có danh sách cho phép. Ví dụ, test runner có thể hỗ trợ `local`, `qa` và `staging-test`; không khai báo `production` như một giá trị hợp lệ. Với mỗi môi trường, cung cấp một bộ endpoint và credential riêng, không trộn từng phần từ nhiều profile.

## 3. Khai báo cấu hình tường minh và fail closed

Fail closed nghĩa là khi không xác minh được endpoint hoặc môi trường, hệ thống từ chối thao tác. Cách làm này quan trọng với test có side effect vì một giá trị mặc định tiện lợi có thể dẫn tới hệ thống thật.

Ví dụ cấu hình khai báo rõ môi trường và endpoint:

```yaml
testTarget:
  environment: qa
  apiBaseUrl: https://api.qa.example.test
  webBaseUrl: https://web.qa.example.test
  oidcIssuer: https://identity.qa.example.test
  databaseName: app_test_qa
  tenantId: qa-automation
  allowedHosts:
    - api.qa.example.test
    - web.qa.example.test
    - identity.qa.example.test
```

Đây là cấu hình minh họa. Tên miền `.example.test` được dùng làm ví dụ, cần thay bằng hostname test đã được tổ chức phê duyệt. Không đặt production URL làm fallback. Nếu endpoint cần lấy từ secret/config store, vẫn phải kiểm tra nó với policy đã version control.

Các quy tắc cấu hình nên gồm:

- Môi trường đích phải được cung cấp rõ ràng và nằm trong enum cho phép.
- Mọi endpoint bắt buộc phải có giá trị; thiếu một endpoint thì fail preflight.
- Hostname và port phải khớp allowlist cụ thể.
- Giao thức phải đúng chính sách, thường là HTTPS ngoài localhost.
- Không chấp nhận URL chứa username/password, fragment hoặc query không được dự kiến.
- Không tự động fallback sang cấu hình mặc định của ứng dụng.
- Ghi nhận cấu hình đã xác minh trong metadata run, nhưng che credential và dữ liệu nhạy cảm.

## 4. Kiểm tra URL bằng parser và allowlist chính xác

Không kiểm tra hostname bằng phép so chuỗi tùy tiện như `host.includes("qa.example.test")` hoặc `endsWith("example.test")` mà thiếu ranh giới. Một hostname giả có thể chứa chuỗi được phép nhưng vẫn thuộc domain khác, ví dụ `api.qa.example.test.attacker.invalid`.

Một validator nên phân tích URL bằng thư viện chuẩn, sau đó so sánh hostname đã chuẩn hóa với allowlist. Ví dụ TypeScript:

```ts
type TestEnvironment = 'local' | 'qa' | 'staging-test';

type EndpointPolicy = {
  environment: TestEnvironment;
  allowedHosts: string[];
  allowedPorts: number[];
  allowedHttpHosts: string[];
};

function validateTestEndpoint(raw: string, policy: EndpointPolicy): URL {
  if (!raw) throw new Error('TEST_ENDPOINT_REQUIRED');

  const url = new URL(raw);
  const hostname = url.hostname.toLowerCase().replace(/\.$/, '');
  const port = Number(url.port || (url.protocol === 'https:' ? 443 : 80));
  const allowedHosts = new Set(
    policy.allowedHosts.map((host) => host.toLowerCase().replace(/\.$/, '')),
  );

  if (!['local', 'qa', 'staging-test'].includes(policy.environment)) {
    throw new Error('TEST_ENVIRONMENT_NOT_ALLOWED');
  }
  if (!allowedHosts.has(hostname)) throw new Error('TEST_HOST_NOT_ALLOWED');
  if (!policy.allowedPorts.includes(port)) throw new Error('TEST_PORT_NOT_ALLOWED');
  if (url.protocol !== 'https:' && !(
    policy.environment === 'local' &&
    url.protocol === 'http:' &&
    policy.allowedHttpHosts.includes(hostname)
  )) {
    throw new Error('TEST_PROTOCOL_NOT_ALLOWED');
  }
  if (url.username || url.password || url.hash || url.search) {
    throw new Error('TEST_URL_CONTAINS_UNEXPECTED_COMPONENTS');
  }

  return url;
}
```

Ví dụ chỉ cho phép hostname chính xác. Nếu cần nhiều hostname, liệt kê từng host thay vì dùng wildcard rộng. Validator cũng cần được điều chỉnh cho port mặc định, IPv6, proxy và các URL có base path theo thiết kế của hệ thống. Không đưa password vào URL.

Nếu cần cho phép subdomain, kiểm tra suffix có ranh giới domain, ví dụ `hostname === base || hostname.endsWith('.' + base)`, và chỉ áp dụng với domain do tổ chức kiểm soát. Không dùng `endsWith(base)` đơn thuần. Tốt nhất vẫn là allowlist host chính xác cho các endpoint có quyền ghi/xóa.

## 5. Xác minh cả hostname, port, scheme và đường dẫn

Chỉ kiểm tra hostname có thể chưa đủ. Một host hợp lệ có thể chạy nhiều service trên các port khác nhau; reverse proxy có thể định tuyến path tới hệ thống khác; HTTP có thể làm lộ token trên mạng.

Hãy xác minh:

- Scheme: `https` theo mặc định; chỉ cho phép `http` trong local loopback được kiểm soát.
- Hostname: khớp allowlist chính xác.
- Port: nằm trong danh sách được phê duyệt, không nhận port tùy ý.
- Base path: chỉ cho phép prefix API dự kiến nếu hệ thống dùng chung host.
- URL component: từ chối userinfo, query hoặc fragment ngoài dự kiến.
- TLS: xác minh certificate; không tắt kiểm tra certificate để “sửa” test.
- Redirect: không tự động đi theo redirect sang host chưa được xác minh.

Với endpoint có quyền ghi hoặc xóa, cân nhắc giới hạn thêm method và route. Ví dụ, một test chỉ cần đọc health endpoint không nên được cấp client có quyền gọi DELETE trên toàn API. Kiểm tra route ở client là lớp hỗ trợ; quyền thực tế vẫn phải được giới hạn ở server.

## 6. Kiểm tra redirect và DNS

Một URL ban đầu hợp lệ có thể trả redirect sang host khác. Nếu HTTP client tự động follow redirect, request tiếp theo có thể rời khỏi allowlist. Với client có side effect, tắt auto-follow hoặc kiểm tra lại từng `Location` trước khi tiếp tục. Không chuyển header `Authorization` sang host khác.

DNS cũng là một phần của đích đến. Hostname allowlist không bảo vệ hoàn toàn khỏi DNS bị cấu hình sai, DNS rebinding hoặc proxy định tuyến sai. Với môi trường nhạy cảm:

- Dùng DNS zone nội bộ được quản lý và kiểm tra resolver của runner.
- Giới hạn outbound network ở firewall, proxy hoặc network policy.
- Chặn route tới production subnet/account từ runner kiểm thử nếu không có nhu cầu được phê duyệt.
- Với endpoint nội bộ, xác minh hostname và địa chỉ IP theo chính sách mạng; không hardcode IP nếu hệ thống dùng service discovery động.
- Kiểm tra redirect và proxy configuration trước khi gửi credential.

Không chỉ dựa vào DNS lookup ở thời điểm preflight rồi cho phép mọi kết nối về sau. Network egress control là lớp bảo vệ mạnh hơn vì nó áp dụng tại đường truyền thực tế.

## 7. Xác nhận danh tính môi trường ở phía server

Sau khi kiểm tra URL, có thể gọi một endpoint nhận diện không gây side effect, ví dụ `/health/identity` hoặc metadata endpoint được thiết kế cho automation. Response có thể trả về environment ID, project ID, tenant hoặc deployment identity.

Trước khi chạy test có thao tác ghi:

1. Gọi identity endpoint bằng credential test.
2. Xác nhận environment ID khớp với `TEST_TARGET_ENV`.
3. Xác nhận tenant/project đúng namespace automation.
4. Xác nhận phiên bản service hoặc build nếu test cần đối chiếu.
5. Dừng nếu identity không khớp hoặc endpoint không trả lời.

Identity response là lớp xác minh bổ sung, không thay thế allowlist và network restriction. Một production service có thể trả về header hoặc body sai do cấu hình; không coi một chuỗi `environment=qa` là bằng chứng duy nhất.

Ví dụ metadata cần ghi trong run:

```json
{
  "target_environment": "qa",
  "api_host": "api.qa.example.test",
  "environment_id": "qa-cluster-2",
  "tenant_id": "qa-automation",
  "identity_verified": true
}
```

Không ghi access token, password, cookie hoặc connection string có credential vào metadata. Chỉ ghi các định danh không nhạy cảm cần cho truy vết.

## 8. Credential riêng và least privilege

Ngay cả khi test kết nối nhầm endpoint, credential bị giới hạn có thể giảm tác động. Mỗi môi trường nên có service account riêng cho automation, quyền chỉ trong tenant/schema/project test và thời hạn token ngắn.

Thực hành:

- Không dùng credential production trong pull request, nightly hoặc test runner.
- Tách secret store theo môi trường và pipeline trust level.
- Dùng role chỉ có quyền cần thiết, ví dụ CRUD trong tenant test riêng.
- Với test đọc, dùng read-only role.
- Với test migration, cấp quyền DDL trên database/schema test riêng.
- Giới hạn quyền xóa theo namespace hoặc tenant nếu ứng dụng hỗ trợ.
- Dùng token ngắn hạn, revoke khi run kết thúc và rotate khi nghi ngờ lộ.
- Không in secret trong exception, debug log, URL hoặc command line.
- Không cấp quyền quản trị cloud, database hoặc identity provider chỉ vì test setup cần tiện lợi.

Credential staging có thể vẫn có quyền tới dữ liệu nhạy cảm hoặc tích hợp với dịch vụ thật. Review quyền theo từng dependency, không chỉ dựa vào tên secret.

## 9. Bảo vệ database và migration

Database test cần được xác minh riêng vì connection string thường chứa hostname, database name, schema, user và SSL mode. Chỉ kiểm tra `DB_URL` có chữ `test` trong tên database là chưa đủ.

Trước khi chạy migration, seed hoặc cleanup:

- Xác minh hostname/port theo database allowlist.
- Xác minh database name và schema nằm trong danh sách test được cấp.
- Xác minh user là service account test, không phải tài khoản production.
- Xác minh role và grants chỉ cho phép phạm vi dự kiến.
- Kiểm tra tenant/project và marker môi trường từ metadata phía server nếu có.
- Từ chối database URL thiếu hoặc lấy từ fallback.
- Chạy destructive test trên database/schema ephemeral được tạo riêng cho run.

Với thao tác nguy hiểm như `DROP`, `TRUNCATE`, migration phá hủy hoặc cleanup diện rộng, nên có guard ở tầng migration/cleanup và giới hạn quyền DB để lệnh không thể tác động ngoài schema test. Không dựa vào việc developer “nhớ chọn đúng database”.

Ví dụ guard logic trước khi chạy migration:

```ts
type DatabaseTarget = {
  host: string;
  database: string;
  username: string;
  environment: string;
};

function assertSafeDatabase(target: DatabaseTarget): void {
  const allowedHosts = new Set(['db.qa.example.test', '127.0.0.1']);
  const allowedDatabases = new Set(['app_test_qa', 'app_test_local']);

  if (!allowedHosts.has(target.host)) throw new Error('DB_HOST_NOT_ALLOWED');
  if (!allowedDatabases.has(target.database)) throw new Error('DB_NAME_NOT_ALLOWED');
  if (!['qa', 'local'].includes(target.environment)) {
    throw new Error('DB_ENVIRONMENT_NOT_ALLOWED');
  }
  if (!target.username.startsWith('test_')) throw new Error('DB_USER_NOT_ALLOWED');
}
```

Đây là guard mẫu, không thay thế xác thực TLS, grants phía database hoặc kiểm tra identity server. Không dùng quy tắc prefix username làm cơ chế bảo mật duy nhất; DB role phải thực sự bị giới hạn quyền.

## 10. Bảo vệ account, tenant và dữ liệu nghiệp vụ

Test tạo hoặc xóa account cần xác định namespace riêng. Tài khoản test nên có marker rõ ràng, ví dụ `automation_run_id`, và được tạo trong tenant dành cho automation. Cleanup chỉ xóa account có ID được đăng ký bởi chính run đó.

Không nên:

- Dùng email của nhân viên hoặc khách hàng làm fixture.
- Dùng admin account dùng chung cho tất cả test.
- Tìm user theo tên gần đúng rồi xóa bản ghi đầu tiên.
- Xóa toàn bộ user có email chứa chuỗi `test` trên shared staging.
- Dùng tenant production để kiểm tra quyền hoặc cleanup.

Nên:

- Tạo account với ID ngẫu nhiên và run tag.
- Lưu danh sách ID đã tạo trong resource registry.
- Kiểm tra tenant ID trước khi update/delete.
- Dùng dữ liệu giả lập và quyền tối thiểu.
- Có API cleanup giới hạn theo `run_id` hoặc namespace.
- Xác minh kết quả xóa và ghi lại resource còn sót.

## 11. Bảo vệ email, SMS, payment và webhook

Các integration này có thể gây tác động bên ngoài ngay cả khi API chính trỏ đúng staging.

- Email/SMS: dùng sink/mail catcher hoặc sandbox provider; chỉ gửi tới domain/địa chỉ test được phép.
- Payment: dùng sandbox merchant, test card/token và endpoint sandbox; chặn production payment host ở network layer.
- Webhook: dùng receiver riêng cho test, xác minh hostname/port và không follow redirect tùy tiện.
- Push notification: dùng project/app sandbox và token thiết bị test.
- Cloud storage: dùng bucket/prefix riêng, policy không cho phép truy cập bucket production.

Không cho test dùng production integration chỉ vì muốn kiểm tra end-to-end. Nếu cần xác minh một luồng tích hợp production, đó phải là hoạt động riêng có phạm vi, credential, dữ liệu và phê duyệt phù hợp; không được kế thừa ngầm từ test suite thông thường.

## 12. Kiểm soát endpoint trong browser automation

Browser test có thể mở URL từ cấu hình, link trong ứng dụng, redirect đăng nhập hoặc popup. Kiểm tra base URL ban đầu chưa đủ nếu trang có thể điều hướng sang domain khác.

Các biện pháp:

- Chỉ cấu hình base URL đã xác minh trong test runner.
- Kiểm tra URL cuối sau login, redirect và navigation quan trọng.
- Chặn hoặc cảnh báo request tới host ngoài allowlist bằng route/interception khi phù hợp.
- Không tắt certificate validation hoặc browser security để làm test pass.
- Dùng profile/context riêng, không tái sử dụng cookie của tài khoản thật.
- Kiểm tra OAuth issuer, redirect URI và callback domain.
- Hạn chế download/upload đến thư mục test riêng.

Nếu test cần truy cập một dịch vụ ngoài allowlist, khai báo host đó trong policy riêng với lý do, owner và phạm vi route. Không mở wildcard `*` chỉ để xử lý một test bị chặn.

## 13. Áp dụng guard trong HTTP client

Mọi request test nên đi qua một client được cấu hình từ endpoint đã xác minh. Tránh mỗi test tự ghép URL hoặc tự đọc biến môi trường vì sẽ tạo nhiều đường đi không được bảo vệ.

Ví dụ dùng Node `fetch` với redirect bị chặn:

```ts
const baseUrl = validateTestEndpoint(process.env.API_BASE_URL ?? '', policy);

async function testFetch(path: string, init: RequestInit = {}) {
  const url = new URL(path, baseUrl);

  if (url.origin !== baseUrl.origin) {
    throw new Error('REQUEST_ORIGIN_NOT_ALLOWED');
  }

  return fetch(url, {
    ...init,
    redirect: 'manual',
  });
}
```

Ví dụ từ chối origin khác và không tự động follow redirect. Trong thực tế, cần chuẩn hóa path để ngăn path traversal hoặc path tuyệt đối ghi đè origin; kiểm tra redirect `Location` theo allowlist nếu test cần follow; không forward authorization sang host khác. Không cho caller truyền `RequestInit` ghi đè `redirect` sau guard, hoặc tạo wrapper chỉ expose các option đã được kiểm soát.

Đối với HTTP client khác, cấu hình tương đương: redirect policy, TLS verification, proxy, timeout và host validation. Không tạo client thứ hai không qua guard cho một test đặc biệt mà không review.

## 14. Chặn ở tầng network và cloud

Application guard giúp phát hiện lỗi cấu hình sớm, nhưng network policy mới có thể chặn request khi code có đường đi khác hoặc guard bị bỏ qua.

Ở CI runner hoặc test subnet:

- Chỉ cho outbound tới endpoint test, artifact store và dependency được phê duyệt.
- Chặn production CIDR, production DNS zone hoặc production cloud project nếu không cần.
- Dùng proxy/egress gateway có log để truy vết host và destination.
- Tách runner test khỏi runner deploy production.
- Dùng cloud role riêng cho project/subscription test.
- Không cấp route hoặc credential production cho pull request từ fork.
- Kiểm tra firewall rule khi thêm dependency mới.

Với cloud, project/account/region cũng là một phần của endpoint. Một bucket tên `qa-artifacts` trong production account vẫn là tài nguyên production. Xác minh account ID, project ID, subscription và region bằng metadata API/credential identity; không chỉ kiểm tra tên resource.

## 15. Kiểm tra trước khi chạy và trước thao tác phá hủy

Nên có hai lớp preflight:

**Preflight đầu run** xác minh tất cả endpoint, environment, credential identity và dependency health trước khi test bắt đầu.

**Guard tại thời điểm thao tác** kiểm tra lại target ngay trước lệnh ghi/xóa/migration hoặc trước khi gửi request nhạy cảm. Điều này giúp phát hiện config bị thay đổi sau preflight hoặc code đi qua client khác.

Một preflight có thể kiểm tra:

1. `TEST_TARGET_ENV` có nằm trong enum cho phép không?
2. API, web, identity, DB, queue và storage endpoint có đầy đủ không?
3. Hostname/port/scheme có khớp allowlist không?
4. TLS certificate có hợp lệ không?
5. Identity endpoint trả đúng environment/project/tenant không?
6. Credential có đúng service account và scope không?
7. Database role và schema có đúng phạm vi không?
8. Network egress có cho phép đúng dependency và chặn production không?
9. Tài nguyên destructive có nằm trong namespace do run sở hữu không?

Nếu bất kỳ điều kiện bắt buộc nào không đạt, dừng trước khi gửi request có side effect. Báo rõ mã lỗi cấu hình, endpoint đã che thông tin nhạy cảm và hướng khắc phục.

## 16. Phân loại lỗi endpoint và môi trường

| Dấu hiệu | Nguyên nhân có thể | Hành động |
|---|---|---|
| Host không nằm trong allowlist | Sai profile, typo hoặc URL bị ghi đè | Dừng test, kiểm tra config source và owner |
| Environment ID không khớp | Endpoint trỏ nhầm cluster/account | Không chạy test; sửa profile và xác minh lại |
| TLS certificate fail | Sai host, CA hoặc proxy | Kiểm tra certificate chain; không tắt TLS validation |
| Redirect sang host lạ | SSO/proxy/app redirect sai | Chặn redirect và kiểm tra issuer/callback |
| DB name hoặc role không hợp lệ | Dùng nhầm connection string/secret | Dừng migration/cleanup và kiểm tra grants |
| HTTP 401/403 | Credential hết hạn hoặc thiếu scope | Cấp credential test đúng quyền, không dùng secret production |
| Request tới host production bị firewall chặn | Code/config có đường gọi sai | Giữ chặn, sửa endpoint và thêm regression test cho guard |
| Queue nhận message ở project khác | Broker/namespace sai | Dừng producer, xác minh project/topic và cleanup message test nếu an toàn |

Không retry vô hạn lỗi endpoint bị policy từ chối. Đây là lỗi cấu hình hoặc vi phạm guard, không phải lỗi mạng tạm thời. Retry có thể làm tăng nguy cơ lặp side effect nếu request trước đã tới đích.

## 17. Kiểm thử chính guard bảo vệ endpoint

Guard cũng là code cần được kiểm thử. Dùng unit test và mock server để xác minh trường hợp hợp lệ lẫn trường hợp phải bị từ chối.

Các trường hợp cần có:

- URL test hợp lệ được chấp nhận.
- Thiếu environment hoặc endpoint bị từ chối.
- Environment `production` không được chấp nhận trong test runner.
- Host production bị từ chối.
- Host lookalike như `api.qa.example.test.attacker.invalid` bị từ chối.
- Scheme HTTP ngoài local bị từ chối.
- Port không được khai báo bị từ chối.
- URL có username/password, fragment hoặc query ngoài dự kiến bị từ chối.
- Redirect sang host ngoài allowlist bị chặn.
- Environment ID, tenant hoặc cloud project không khớp làm preflight fail.
- Database name/schema hoặc role ngoài allowlist bị từ chối.
- Guard được áp dụng cho mọi client có quyền ghi/xóa, không chỉ API client chính.

Ví dụ Jest:

```ts
describe('validateTestEndpoint', () => {
  const policy = {
    environment: 'qa' as const,
    allowedHosts: ['api.qa.example.test'],
    allowedPorts: [443],
    allowedHttpHosts: [],
  };

  it('accepts the approved QA endpoint', () => {
    expect(() => validateTestEndpoint(
      'https://api.qa.example.test',
      policy,
    )).not.toThrow();
  });

  it('rejects a production or lookalike hostname', () => {
    expect(() => validateTestEndpoint(
      'https://api.qa.example.test.attacker.invalid',
      policy,
    )).toThrow('TEST_HOST_NOT_ALLOWED');
  });

  it('rejects an unexpected port', () => {
    expect(() => validateTestEndpoint(
      'https://api.qa.example.test:8443',
      policy,
    )).toThrow('TEST_PORT_NOT_ALLOWED');
  });
});
```

Đây là test mẫu cho validator ở phần trước. Bổ sung các trường hợp URL malformed, credential trong URL, protocol, redirect và environment mismatch. Không gọi production để chứng minh guard chặn production; dùng URL giả trong unit test và network policy ở CI để xác minh outbound bị chặn.

## 18. Cấu hình CI để ngăn test dùng secret hoặc endpoint production

Pipeline test nên có bộ secret và quyền độc lập với pipeline deploy:

- Pull request từ nhánh nội bộ chỉ nhận secret test cần thiết.
- Pull request từ fork không nhận secret có quyền ghi vào môi trường.
- Production credential chỉ được cấp cho workflow deploy được bảo vệ và có approval.
- Test workflow không được kế thừa environment production.
- `TEST_TARGET_ENV` và allowlist được cấu hình từ nguồn được review, không lấy tùy ý từ nội dung PR.
- Job test chạy trong runner/subnet bị chặn outbound tới production.
- Artifact log được scan hoặc redact secret trước khi upload.
- Thay đổi allowlist/egress policy cần review của owner platform/security.

Không coi việc ẩn secret trong giao diện CI là đủ. Nếu process có quyền đọc secret, test code hoặc dependency độc hại cũng có thể gửi secret ra ngoài. Giảm quyền và giới hạn network egress là các lớp kiểm soát quan trọng.

## 19. Ghi metadata an toàn để truy vết

Khi một test bị từ chối do sai endpoint, cần đủ thông tin để sửa cấu hình mà không lộ secret. Có thể ghi:

- `run_id`, commit SHA, workflow/job ID.
- `TEST_TARGET_ENV` đã xác minh.
- Hostname, port và scheme sau khi loại bỏ userinfo/query.
- Environment/project/tenant ID nhận từ identity endpoint.
- Policy version hoặc commit chứa allowlist.
- Mã lỗi guard, thời điểm và bước preflight.
- Credential principal/service account ID không nhạy cảm.

Không ghi password, bearer token, cookie, full connection string, signed URL hoặc payload có dữ liệu cá nhân. Nếu cần hiển thị endpoint, chỉ log origin đã làm sạch và che path/query có thể chứa ID nhạy cảm.

## 20. Quy trình triển khai guard theo từng bước

1. **Inventory:** lập danh sách API, DB, identity, queue, storage, webhook, email/payment và cloud target.
2. **Phân loại:** xác định endpoint nào chỉ đọc, endpoint nào có side effect và endpoint nào bị cấm trong test.
3. **Allowlist:** khai báo host, port, scheme, path, project/tenant và owner cho từng môi trường.
4. **Credential:** tạo service account test với scope tối thiểu và token ngắn hạn.
5. **Client wrapper:** đưa request qua client đã xác minh; kiểm soát redirect, TLS và proxy.
6. **Preflight:** xác nhận environment identity và endpoint trước khi chạy suite.
7. **Destructive guard:** kiểm tra namespace/tenant/schema ngay trước thao tác ghi/xóa/migration.
8. **Network egress:** chặn production ở firewall/proxy/runner network.
9. **Guard tests:** kiểm thử URL sai, host lookalike, redirect và environment mismatch.
10. **Observability:** ghi metadata đã làm sạch và cảnh báo mọi lần guard từ chối.
11. **Review:** thay đổi allowlist, credential scope và network policy qua quy trình review.

## 21. Checklist trước khi chạy test

- [ ] Môi trường đích được khai báo rõ, không suy ra từ `NODE_ENV`.
- [ ] Không có fallback endpoint hoặc credential production.
- [ ] Mọi endpoint cần dùng đều có hostname/port/scheme trong allowlist.
- [ ] URL được parse và kiểm tra chính xác; không dùng substring match.
- [ ] Redirect, TLS, proxy và DNS được kiểm soát.
- [ ] Identity endpoint xác nhận đúng environment, project và tenant.
- [ ] Credential là service account test, least privilege và có TTL.
- [ ] Database host/name/schema/role nằm trong phạm vi test.
- [ ] Email/SMS/payment/webhook/storage dùng sandbox hoặc sink test.
- [ ] Browser automation chỉ điều hướng tới host được phép.
- [ ] Runner bị chặn network tới production khi không cần truy cập.
- [ ] Destructive operation kiểm tra ownership ngay trước khi chạy.
- [ ] Guard có unit test cho URL hợp lệ và các trường hợp bị từ chối.
- [ ] Metadata đủ truy vết nhưng không chứa secret hoặc dữ liệu nhạy cảm.

## 22. Checklist khi thêm endpoint mới

Khi một test cần thêm dependency, owner phải cung cấp:

| Thông tin | Nội dung cần xác nhận |
|---|---|
| Mục đích | Test cần endpoint để kiểm tra hành vi nào? |
| Owner | Nhóm nào sở hữu service và allowlist? |
| Environment | Endpoint thuộc local, QA, staging-test hay sandbox? |
| Host/port/scheme | Địa chỉ chính xác và giao thức được phép |
| Identity | Project, account, tenant hoặc namespace tương ứng |
| Credential | Service account, scope, TTL và nơi lưu secret |
| Side effect | Có tạo, sửa, xóa, gửi message hoặc phát sinh chi phí không? |
| Network | Runner nào được phép truy cập và production route nào phải chặn? |
| Cleanup | Resource được tạo sẽ được thu hồi bằng cách nào? |
| Evidence | Metadata nào cần lưu để truy vết mà không lộ secret? |

Không thêm wildcard host hoặc mở toàn bộ outbound chỉ để làm một test chạy được. Nếu dependency thật sự cần một endpoint bên ngoài, hãy khai báo chính xác đích đến, quyền, lý do và owner; sau đó cập nhật test guard và network policy tương ứng.

Kiểm tra test không vô tình thao tác sai endpoint hoặc môi trường giúp ngăn test tác động tới dữ liệu, tài khoản và dịch vụ thật. Khi môi trường đích được khai báo tường minh, URL và identity được xác minh, credential bị giới hạn, client/runner áp dụng allowlist và network egress chặn production, sai cấu hình sẽ bị phát hiện trước khi test tạo side effect.
