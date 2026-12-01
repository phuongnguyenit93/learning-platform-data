# Kiểm thử toàn hành trình từ yêu cầu đến tài nguyên sẵn sàng

Một developer gửi yêu cầu tạo service hoặc database qua Internal Developer Platform (IDP) thường chỉ nhìn thấy một thao tác trên portal. Phía sau thao tác đó có thể là nhiều bước: xác thực danh tính, kiểm tra quyền và quota, tạo operation, đưa message vào queue, gọi cloud/provider API, tạo secret và policy, cập nhật service catalog, cấu hình deployment rồi kiểm tra health. Mỗi bước riêng lẻ có thể chạy đúng nhưng toàn hành trình vẫn thất bại vì contract không khớp, trạng thái bất đồng bộ bị xử lý sai, resource tạo dở hoặc readiness được báo trước khi mọi điều kiện thực sự đạt.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Kiểm thử toàn hành trình phải chứng minh developer có thể đi từ request hợp lệ đến một tài nguyên có thể sử dụng, quan sát được, bảo mật và được quản lý đúng ownership. Bài viết trình bày cách xác định journey, xây dựng test strategy theo tầng, quản lý môi trường và dữ liệu kiểm thử, xác minh asynchronous workflow, kiểm thử provider integration, security, readiness, failure recovery và tự động hóa trong pipeline.

## 1. Xác định journey cần kiểm thử

End-to-end (E2E) journey là chuỗi tương tác mà developer hoặc automation thực hiện để đạt một kết quả có ý nghĩa. Journey nên được mô tả theo mục tiêu người dùng và các trạng thái quan sát được, không chỉ theo danh sách API nội bộ.

Ví dụ journey tạo một service mới:

1. Developer đăng nhập vào IDP.
2. Chọn template hoặc capability cần dùng.
3. Nhập service name, owner, environment và cấu hình cần thiết.
4. IDP kiểm tra identity, entitlement, policy, quota và input schema.
5. IDP tiếp nhận request và trả operation reference.
6. Workflow tạo repository, pipeline, runtime resource và secret reference.
7. Service catalog ghi nhận service cùng resource ownership.
8. Deployment workflow triển khai artifact vào môi trường đích.
9. Health/readiness checks xác nhận resource và ứng dụng sẵn sàng.
10. Developer nhận kết quả cùng endpoint, dashboard, runbook và thông tin vận hành.

### 1.1. Phân biệt request accepted với resource ready

Một API trả `202 Accepted` chỉ cho biết request đã được tiếp nhận theo contract. Nó không chứng minh database đã được tạo, deployment đã thành công hoặc service đã sẵn sàng nhận traffic.

Test phải xác minh từng mốc trạng thái quan trọng:

- `accepted`: request hợp lệ đã được nhận và có operation ID.
- `provisioning`: workflow đang thực hiện các bước cấp phát.
- `configuring`: resource đã có nhưng policy, secret hoặc metadata còn đang được thiết lập.
- `deploying`: artifact đang được triển khai.
- `verifying`: các kiểm tra sau triển khai đang chạy.
- `ready`: mọi điều kiện bắt buộc đã đạt và endpoint có thể sử dụng.
- `failed` hoặc `degraded`: có lỗi hoặc chỉ một phần capability sẵn sàng; response phải chỉ rõ trạng thái và bước tiếp theo.

Tên trạng thái thực tế có thể khác, nhưng semantics phải rõ và được kiểm tra xuyên suốt.

### 1.2. Định nghĩa điểm kết thúc của journey

Không dùng việc “API trả 200” hoặc “resource tồn tại trong provider” làm tiêu chí duy nhất. Journey kết thúc khi người dùng có thể thực hiện mục tiêu đã yêu cầu và nền tảng có bằng chứng cho các điều kiện bắt buộc.

Ví dụ database journey có thể kết thúc khi:

- Database tồn tại và có trạng thái hoạt động.
- Network path và access policy cho phép workload dự kiến kết nối.
- Secret reference và workload identity policy đã được cấu hình.
- Catalog có resource ID, owner, endpoint và lifecycle state.
- Connection check từ đúng workload identity thành công.
- Developer nhận được thông tin và liên kết vận hành cần thiết.

### 1.3. Journey có nhiều nhánh

Một request có thể chọn template, environment, resource profile hoặc approval path khác nhau. Hãy xác định các nhánh quan trọng và điều kiện chuyển nhánh. Không cần chạy mọi tổ hợp trong một E2E test; các tổ hợp ít rủi ro có thể được bao phủ ở contract/component tests, còn E2E tập trung vào các đường đi đại diện và rủi ro cao.

## 2. Xác định ranh giới hệ thống và trách nhiệm kiểm thử

IDP thường tích hợp nhiều hệ thống do các nhóm khác nhau sở hữu. Trước khi viết test, cần lập sơ đồ ranh giới để biết thành phần nào được kiểm tra trực tiếp, thành phần nào dùng sandbox hoặc test double và ai chịu trách nhiệm khi kết quả sai.

### 2.1. Các thành phần trong journey

| Thành phần | Trách nhiệm | Bằng chứng cần kiểm tra |
|---|---|---|
| Portal/UI | Thu thập request và hiển thị trạng thái | Validation, feedback, operation link |
| API gateway | Authentication, routing, rate limit | Identity, authorization, request correlation |
| Policy/quota service | Kiểm tra entitlement và guardrail | Decision, policy version, quota result |
| Workflow engine | Điều phối operation nhiều bước | State transition, retry, compensation |
| Queue/broker | Chuyển message đến worker | Durability, acknowledgement, ordering |
| Provider adapter | Gọi API hệ thống đích | Contract, mapping, idempotency, error handling |
| Cloud/Git/Kubernetes provider | Tạo resource thực tế | Resource ID, actual state, provider status |
| Secrets manager/identity | Cấp secret reference và access policy | Least privilege, retrieval, audit |
| Service catalog | Lưu service và resource metadata | Ownership, reference, lifecycle status |
| Deployment system | Build/promote/deploy artifact | Digest, environment, rollout result |
| Observability/readiness | Xác minh trạng thái sử dụng | Health signals, endpoint, dashboard, alert |

### 2.2. Phân định trách nhiệm

- IDP team chịu trách nhiệm orchestration, API contract, status model và developer experience.
- Plugin/provider adapter owner chịu trách nhiệm mapping, retry và tương thích API.
- Target system owner chịu trách nhiệm sandbox, quota và behavior của hệ thống đích.
- Security team xác nhận policy, identity và test boundary cho dữ liệu nhạy cảm.
- Consumer/service team xác nhận template, application config và tiêu chí readiness nghiệp vụ.

Một E2E test có thể phát hiện lỗi ở nhiều lớp nhưng không nên phụ thuộc vào cách triển khai nội bộ cụ thể. Assertion nên tập trung vào contract và kết quả mà consumer được cam kết.

### 2.3. Xác định dependency và test boundary

Với mỗi dependency, quyết định dùng real service, sandbox, emulator hay mock. Những ranh giới ảnh hưởng đến semantics quan trọng như authentication, provisioning, eventual consistency hoặc provider side effect nên được kiểm tra với sandbox/real implementation ít nhất ở một số test tích hợp. Mock chỉ xác minh hành vi của code khi dependency trả response giả định; nó không chứng minh provider thực tế có cùng semantics.

## 3. Chiến lược kiểm thử theo tầng

E2E test có giá trị cao nhưng thường chậm, tốn tài nguyên và dễ flake. Một chiến lược tốt phân bổ coverage theo tầng để phát hiện lỗi sớm và dùng E2E xác minh các contract xuyên hệ thống.

### 3.1. Các tầng kiểm thử

| Tầng | Phạm vi | Mục tiêu | Tốc độ tương đối |
|---|---|---|---|
| Unit | Hàm, validation, state transition | Kiểm tra logic cục bộ | Nhanh |
| Component | Một service với dependency giả lập | Kiểm tra behavior và error handling | Nhanh/trung bình |
| Contract | Consumer/provider schema và semantics | Phát hiện incompatibility | Trung bình |
| Integration | Nhiều thành phần thật trong môi trường cô lập | Kiểm tra kết nối và protocol | Trung bình/chậm |
| E2E | Toàn bộ journey từ request đến ready | Xác minh outcome người dùng | Chậm |
| Resilience/chaos | Journey khi dependency hoặc worker lỗi | Xác minh recovery và consistency | Có kiểm soát, thường chậm |
| Acceptance | Tiêu chí sản phẩm và developer workflow | Xác nhận capability đáp ứng nhu cầu | Theo release |

### 3.2. Dùng test pyramid có chủ đích

Phần lớn validation logic, schema, policy mapping và state machine nên được kiểm tra ở unit/component level. Contract tests kiểm tra adapter và provider compatibility. Integration/E2E test tập trung vào các điểm dễ sai khi ghép hệ thống: identity propagation, asynchronous state, resource ownership, secret delivery và readiness.

Không nên cố làm một test duy nhất xác minh mọi biến thể của mọi provider. Test quá rộng khó chẩn đoán và có thể gây nhiều resource rác khi thất bại.

### 3.3. Chọn journey đại diện

Một bộ journey tối thiểu có thể gồm:

- Tạo service từ golden path mặc định.
- Tạo resource có approval hoặc quota check.
- Tạo resource có secret/workload identity.
- Deploy artifact và xác minh readiness.
- Retry request sau timeout mà không tạo duplicate.
- Xử lý provider outage hoặc bước provisioning thất bại.
- Hủy request hoặc decommission resource.
- Từ chối request do permission/policy không hợp lệ.

### 3.4. Risk-based coverage

Ưu tiên E2E cho capability có blast radius cao, nhiều dependency, external side effect hoặc ảnh hưởng trực tiếp đến production. Với capability ít rủi ro, contract/component test có thể đủ nếu kết quả và giới hạn được ghi rõ.

## 4. Xây dựng test environment an toàn và có thể tái lập

Test environment cần đủ giống production về contract, identity flow và topology quan trọng, nhưng phải cô lập dữ liệu và quyền truy cập. Một môi trường không ổn định sẽ làm test flake và khiến team mất niềm tin vào kết quả.

### 4.1. Các loại môi trường

- **Local/component environment:** dùng mock hoặc emulator để kiểm tra logic nhanh.
- **Integration environment:** nhiều service thật, database và broker dùng chung hoặc ephemeral.
- **Provider sandbox:** tài khoản/project riêng của cloud, Git provider hoặc SaaS.
- **Preview environment:** tạo theo pull request hoặc branch để kiểm tra thay đổi.
- **Staging/pre-production:** mô phỏng topology và policy production ở mức phù hợp.
- **Production canary:** chỉ dùng cho kiểm tra có phạm vi nhỏ và policy cho phép; không thay thế test an toàn ở môi trường thấp hơn.

### 4.2. Cô lập tenant và resource

Mỗi test run nên có namespace/project/account hoặc tenant riêng nếu provider hỗ trợ. Dùng prefix/tag chứa test run ID để nhận diện resource. Không dùng chung tên database, repository hoặc secret path giữa các test chạy song song.

### 4.3. Quản lý cấu hình môi trường

Endpoint, provider version, quota, policy bundle và feature flag cần được version hóa. Test report nên lưu môi trường và cấu hình được dùng để tái hiện lỗi. Không đọc cấu hình production secret để chạy test thông thường.

### 4.4. Không để test phụ thuộc thứ tự chạy

Test phải tự tạo prerequisite và không giả định một test trước đã tạo resource. Nếu cần seed data, dùng fixture có version và cleanup. Test chạy độc lập và có thể chạy lại sau khi thất bại.

### 4.5. Kiểm soát chi phí và quota

Provider sandbox có thể tính phí hoặc giới hạn resource. Đặt budget, quota theo test suite, giới hạn concurrency và TTL cho resource. Dùng mock cho những test không cần resource thật; dành provider integration tests cho các contract quan trọng.

## 5. Quản lý test data và danh tính kiểm thử

Test data phải đủ thực tế để kiểm tra behavior nhưng không chứa dữ liệu cá nhân hoặc secret production. Identity kiểm thử cũng cần được cấp quyền có phạm vi rõ.

### 5.1. Test fixtures

Fixture có thể bao gồm:

- Service metadata: service ID, owner team, environment và tier.
- Template parameters và resource profile.
- Policy/quota scenario.
- Provider responses và failure scenario.
- Artifact digest, SBOM và provenance test fixture.
- Expected catalog records và resource relationships.
- Health/readiness signals.

Fixture cần version hóa cùng test code hoặc test data repository có owner. Khi schema thay đổi, fixture phải được cập nhật qua review.

### 5.2. Synthetic data

Ưu tiên synthetic service names, fake customer records, generated identifiers và test certificates. Nếu phải dùng dữ liệu gần production, cần masking/anonymization và phê duyệt theo policy. Không copy secret, token hoặc database dump production vào test environment.

### 5.3. Identity theo test run

Test runner nên dùng workload identity hoặc service principal riêng, giới hạn vào test tenant/project. Tránh dùng tài khoản developer cá nhân hoặc credential admin toàn cục. Credential ngắn hạn và secret reference cần được thu hồi khi test kết thúc.

### 5.4. Kiểm tra negative authorization

Không chỉ kiểm tra actor hợp lệ tạo được resource. Cần xác minh actor từ team khác, environment khác hoặc role thiếu quyền bị từ chối. Test phải kiểm tra response không tiết lộ secret hoặc resource metadata ngoài phạm vi.

### 5.5. Clock và expiry

Certificate, token, lease và TTL phụ thuộc thời gian. Test nên dùng clock abstraction hoặc fixture có thời điểm xác định khi phù hợp. Nếu test với thời gian thực, đồng bộ clock và tránh assertion quá sát ranh giới expiry gây flake.

## 6. Kiểm thử request validation, identity và policy

Request boundary là lớp đầu tiên bảo vệ nền tảng khỏi dữ liệu sai hoặc actor không được phép.

### 6.1. Positive validation

Kiểm tra request hợp lệ với:

- Service ID theo naming rule.
- Owner team và environment tồn tại.
- Template version được hỗ trợ.
- Resource profile và quota phù hợp.
- Required fields, enum và format chính xác.
- Dependency và secret reference hợp lệ.
- Idempotency key hoặc request ID theo contract.

### 6.2. Negative validation

Kiểm tra request bị từ chối khi:

- Thiếu field bắt buộc hoặc có field không hỗ trợ.
- Service name trùng trong scope không cho phép.
- Owner không tồn tại hoặc actor không thuộc owner team.
- Environment production không được cấp entitlement.
- Quota vượt ngưỡng.
- Template version đã retired.
- Secret reference trỏ sang environment khác.
- Resource profile vi phạm policy.

### 6.3. Kiểm tra authorization tại server

UI ẩn một nút không đủ để bảo vệ API. Test phải gọi trực tiếp endpoint với identity không đủ quyền và xác nhận server trả lỗi phù hợp. Kiểm tra cả IDOR/BOLA: thay service ID hoặc resource ID trong URL không được phép truy cập dữ liệu của tenant khác.

### 6.4. Policy decision phải giải thích được

Khi request bị từ chối, response nên trả policy decision ID hoặc reason code an toàn, policy version và gợi ý hành động. Không trả rule nội bộ nhạy cảm hoặc thông tin có thể giúp bypass policy.

### 6.5. Test policy drift

Khi policy version thay đổi, test phải xác nhận request được đánh giá theo version mới đúng thời điểm. Cache policy không được giữ decision stale vượt freshness policy. Các operation đang chạy cần có semantics rõ: giữ snapshot policy lúc nhận request hay đánh giá lại trước bước nhạy cảm.

## 7. Kiểm thử asynchronous workflow và operation state

Provisioning thường bất đồng bộ vì provider API có thể mất vài giây đến vài phút. Test cần đợi theo trạng thái có ý nghĩa, không dựa vào sleep cố định.

### 7.1. Operation contract

Một request có thể trả:

```http
POST /api/v1/services
Idempotency-Key: e2e-run-1042-create-orders
Content-Type: application/json
```

```http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-1042
```

```json
{
  "operationId": "op-1042",
  "state": "accepted",
  "serviceId": "orders-api-e2e-1042",
  "statusUrl": "/api/v1/operations/op-1042"
}
```

Test phải poll hoặc subscribe vào operation status theo cơ chế được hỗ trợ cho đến terminal state hoặc timeout test. `202` không được xem là thành công cuối.

### 7.2. Tránh sleep cố định

Không nên viết `sleep(60)` rồi giả định resource đã sẵn sàng. Dùng polling có deadline, interval tăng dần và điều kiện dừng. Khi timeout, report trạng thái cuối, last transition, operation ID và correlation ID.

### 7.3. State transition hợp lệ

Test cần xác minh operation không nhảy qua trạng thái bắt buộc hoặc chuyển từ terminal state về running ngoài semantics cho phép. Ví dụ `succeeded` không được quay về `provisioning` chỉ vì duplicate message.

### 7.4. Partial failure

Giả lập provider tạo resource thành công nhưng catalog update thất bại; secret policy tạo lỗi sau khi database đã tồn tại; hoặc deployment thành công nhưng readiness check timeout. Test phải xác minh operation ở trạng thái partial/retryable/failed phù hợp và có đường tiếp tục hoặc compensation rõ.

### 7.5. Eventual consistency

Provider API, catalog projection và search index có thể cập nhật ở thời điểm khác nhau. Test cần phân biệt độ trễ được chấp nhận với lỗi. Dùng deadline theo contract và kiểm tra authoritative store khi cần, không giả định mọi read model cập nhật tức thời.

## 8. Kiểm thử provider adapter và contract

Adapter biến contract chung của IDP thành API cụ thể của Git/cloud/Kubernetes/provider. Mapping sai hoặc retry sai có thể tạo resource trùng hoặc làm mất thông tin.

### 8.1. Contract tests

Kiểm tra:

- Request schema và required fields.
- Response schema và resource identifier.
- Authentication mechanism và permission scope.
- Error mapping, retryable/non-retryable classification.
- Timeout, pagination, rate limit và quota behavior.
- Idempotency key hoặc deterministic resource naming.
- Version compatibility của target API.
- Side effect và eventual consistency.

### 8.2. Sandbox integration

Chạy một số test với provider sandbox hoặc test account thật để xác minh API semantics. Sandbox cần có resource quota, cleanup và credential riêng. Khi provider không có sandbox, cân nhắc contract verification với mock server kết hợp một smoke test có phê duyệt trên resource scope an toàn.

### 8.3. Không mock chính thứ cần chứng minh

Nếu mục tiêu là kiểm tra cloud API thực sự tạo database và trả endpoint đúng, mock provider chỉ kiểm tra adapter logic. Cần ít nhất một integration test gọi sandbox provider. Ngược lại, không cần gọi provider thật cho mọi unit test validation.

### 8.4. Kiểm tra error mapping

Ví dụ provider trả `429` hoặc quota exceeded, IDP cần phân loại retryable và hiển thị trạng thái chờ phù hợp. `400` do input sai thường không nên retry vô hạn. `401/403` có thể là credential hết hạn hoặc thiếu permission; cần phân biệt để chuyển đúng owner.

### 8.5. Idempotency qua provider boundary

Gửi lại cùng request sau timeout phải không tạo resource thứ hai. Nếu provider hỗ trợ idempotency token, xác minh token được truyền ổn định. Nếu không, kiểm tra resource tag/name hoặc query trạng thái trước khi retry.

## 9. Kiểm thử resource provisioning và ownership

Một tài nguyên chỉ được xem là provisioned khi IDP có thể xác định chính xác resource nào được tạo, ai sở hữu và nó nằm trong environment nào.

### 9.1. Assertions sau provisioning

- Provider resource tồn tại và có ID.
- Resource nằm trong account/project/namespace đúng.
- Name/tag/labels chứa service ID và owner theo policy.
- Network, storage, backup và encryption configuration đạt baseline.
- Quota/cost metadata được gắn đúng.
- Catalog record trỏ đến đúng provider resource ID.
- Lifecycle state và dependency graph được cập nhật.
- Không có resource ngoài dự kiến.

### 9.2. Kiểm tra ownership và tenant isolation

Test nên tạo ít nhất hai service hoặc tenant và xác minh resource mapping không bị lẫn. Service A không được nhìn thấy hoặc xóa resource của service B. Khi transfer ownership, quyền và catalog metadata cần chuyển theo workflow đã định nghĩa.

### 9.3. Kiểm tra desired/actual state

Nếu resource được quản lý qua GitOps hoặc IaC, test cần xác minh desired state đã được ghi nhận và controller reconcile tới actual state. Không chỉ kiểm tra provider resource tồn tại ngay sau API call; cần chờ trạng thái đồng bộ và kiểm tra drift.

### 9.4. Không xóa resource không rõ owner

Cleanup và reconciliation test cần xác minh resource mồ côi được đưa vào review hoặc quarantine theo policy. Không tự động xóa chỉ vì catalog mapping tạm thời bị thiếu.

## 10. Kiểm thử secret, certificate và workload identity

Provisioning thường tạo hoặc tham chiếu credential. Đây là phần cần kiểm thử chặt vì lỗi có thể vừa gây mất kết nối vừa làm lộ bí mật.

### 10.1. Assertions về secret separation

- Catalog lưu secret reference, không lưu secret value.
- API response và operation history không chứa password/token/private key.
- Secret manager có version và policy phù hợp.
- Workload identity chỉ đọc secret của service/environment được phép.
- Identity từ development không đọc được production secret.
- Secret access event được audit mà không ghi plaintext.

### 10.2. Kiểm thử rotation

Test tạo version mới, xác minh workload nhận credential mới và kết nối thành công trước khi credential cũ bị revoke theo policy. Nếu workload không reload được, operation phải báo trạng thái rõ và có runbook.

### 10.3. Kiểm thử certificate

Xác minh SAN, issuer, chain, expiry, key usage và trust bundle. Test handshake với certificate hợp lệ và certificate sai/expired/revoked. Không dùng cách tắt TLS verification để làm test pass.

### 10.4. Không để secret lọt vào test report

Test assertion không được in response body đầy đủ khi lỗi nếu body có thể chứa secret. Dùng redaction và chỉ lưu secret reference/version. Test fixture chỉ dùng secret giả hoặc credential ngắn hạn được cấp riêng.

## 11. Kiểm thử deployment và readiness

Resource đã được cấp chưa chắc service đã hoạt động. Journey cần xác minh deployment và ứng dụng thực sự sẵn sàng theo tiêu chí đã công bố.

### 11.1. Các lớp readiness

| Lớp | Ví dụ kiểm tra |
|---|---|
| Infrastructure | VM/pod/database instance ở trạng thái running/available |
| Configuration | ConfigMap, environment và secret reference đã được gắn đúng |
| Network | DNS, route, firewall, ingress và TLS handshake hoạt động |
| Application | Readiness endpoint, startup checks và dependency connectivity đạt |
| Business capability | Một thao tác đại diện như tạo test record hoặc health transaction thành công |
| Observability | Dashboard, logs, traces và alerts được đăng ký |
| Governance | Owner, support route, lifecycle metadata và policy status đầy đủ |

### 11.2. Readiness khác liveness

Liveness cho biết process có còn sống hay cần restart. Readiness cho biết instance có nên nhận traffic. Một ứng dụng có thể live nhưng chưa ready vì database connection chưa thiết lập hoặc migration chưa hoàn tất.

### 11.3. Health check cần có timeout và dependency semantics

Không nên để readiness endpoint phụ thuộc vào mọi hệ thống ngoài nếu điều đó khiến một dependency không critical làm toàn service mất readiness. Cần phân biệt critical dependency với optional integration. Test xác minh trạng thái đúng khi dependency chậm hoặc unavailable.

### 11.4. Smoke test sau deploy

Smoke test nên thực hiện một request đại diện với test identity và dữ liệu synthetic. Nó xác minh endpoint, authentication, authorization, dependency và response schema. Không dùng thao tác ghi dữ liệu production thật nếu chưa có cleanup/compensation an toàn.

### 11.5. Readiness phải có bằng chứng

IDP nên lưu kết quả check, timestamp, version/configuration và resource reference. Không đánh dấu `ready` chỉ vì deployment controller báo `synced` hoặc pod đã `Running`.

## 12. Kiểm thử failure, retry và compensation

E2E happy path không đủ chứng minh workflow an toàn. Cần kiểm tra lỗi ở các điểm có thể xảy ra side effect và cách hệ thống phục hồi.

### 12.1. Failure injection theo bước

- Policy service từ chối request.
- Queue unavailable sau khi operation được ghi.
- Worker chết trước/sau khi gọi provider.
- Provider timeout sau khi đã tạo resource.
- Secret manager không cấp được credential.
- Catalog update thất bại.
- Deployment rollout bị kẹt.
- Readiness check thất bại.
- Notification provider unavailable.
- User hủy operation khi workflow đang chạy.

### 12.2. Retry behavior

Retry cần phân loại transient/permanent, dùng backoff và giới hạn attempt. Test xác minh retry không tạo duplicate resource, không vượt provider quota và không che lỗi permission/input.

### 12.3. Compensation

Saga workflow có thể cần bù trừ các bước đã hoàn tất. Ví dụ, nếu tạo database xong nhưng cấu hình secret policy thất bại vĩnh viễn, workflow có thể retry policy, giữ resource ở trạng thái partial để manual recovery hoặc xóa database nếu chưa có consumer.

Compensation phải có điều kiện ownership và idempotency. Không xóa resource đã được consumer sử dụng hoặc có dữ liệu chỉ vì một bước tiếp theo thất bại.

### 12.4. Timeout không chứng minh side effect chưa xảy ra

Nếu provider request timeout, resource có thể đã được tạo nhưng response bị mất. Test cần xác minh hệ thống query provider bằng request ID/tag trước khi retry. Đây là một trong những case quan trọng nhất của provisioning E2E.

### 12.5. Cancel semantics

Hủy operation cần định nghĩa bước nào có thể dừng, bước nào đã commit và cần compensation. API không nên trả `cancelled` ngay khi chỉ mới nhận cancel request. Có thể dùng trạng thái `cancelling` cho đến khi workflow đạt terminal state.

## 13. Kiểm thử concurrency, duplicate request và race condition

Developer có thể double-click, client retry sau timeout hoặc nhiều workflow cùng tác động một service. Test phải xác minh concurrency không phá consistency.

### 13.1. Duplicate submission

Gửi hai request có cùng idempotency key và payload phải trả cùng operation hoặc cùng kết quả theo contract. Cùng key nhưng payload khác phải bị từ chối. Hai key khác nhau cho cùng service/resource có thể cần unique constraint hoặc conflict response.

### 13.2. Concurrent updates

Hai request cùng sửa resource profile hoặc owner cần dùng optimistic concurrency/version check. Test xác minh một update không âm thầm ghi đè update kia. Response conflict cần cung cấp version hiện tại hoặc hướng refresh.

### 13.3. Race giữa create và delete

Nếu delete được yêu cầu khi create đang chạy, workflow cần định nghĩa thứ tự và state transition. Không để create hoàn tất sau delete rồi resource xuất hiện trở lại mà catalog ghi `deleted`.

### 13.4. Lease expiration và stale worker

Giả lập worker giữ lease bị pause lâu, lease hết hạn và worker mới tiếp quản. Worker cũ quay lại không được ghi kết quả bằng fencing token cũ hoặc thực hiện side effect trùng.

### 13.5. Test song song và isolation

Chạy nhiều test cùng lúc để phát hiện tên resource trùng, shared fixture bị mutate hoặc cleanup xóa resource của run khác. Test ID cần được đưa vào resource tags, operation ID và log correlation.

## 14. Kiểm thử cleanup và decommission

Test tạo resource phải có kế hoạch dọn dẹp. Nếu không, sandbox sẽ tích lũy resource tốn phí và làm test sau không còn tái lập được.

### 14.1. Cleanup theo ownership tag

Resource nên có test run ID, service ID, owner và expiry tag. Cleanup chỉ xóa resource được tạo bởi test run hiện tại hoặc resource có ownership xác minh được. Không dùng wildcard theo tên chung.

### 14.2. Cleanup khi test thất bại giữa chừng

Cleanup phải chạy cả khi assertion fail hoặc runner bị timeout nếu nền tảng hỗ trợ teardown hook. Bên cạnh đó, cần một janitor job tìm resource test quá TTL để xử lý các trường hợp runner chết đột ngột.

### 14.3. Decommission journey

Kiểm tra:

- Resource owner xác nhận yêu cầu decommission.
- Dependency/consumer được phát hiện và xử lý.
- Traffic hoặc deployment được dừng theo policy.
- Secret, certificate và workload identity được revoke.
- Resource được archive/delete theo retention policy.
- Catalog lifecycle chuyển đúng trạng thái.
- Audit và cost metadata được giữ theo yêu cầu.

### 14.4. Không giả định xóa resource là hoàn tất ngay

Provider có thể thực hiện deletion bất đồng bộ hoặc giữ snapshot/backup theo retention. IDP cần hiển thị `deleting` hoặc `pending_cleanup` cho đến khi xác minh trạng thái cuối. Test không nên chỉ kiểm tra API delete trả `202`.

## 15. Tự động hóa E2E trong CI/CD

E2E test nên được tích hợp theo nhiều điểm của delivery pipeline để cân bằng tốc độ và mức độ tin cậy.

### 15.1. Khi nào chạy test nào?

| Trigger | Bộ test phù hợp | Mục tiêu |
|---|---|---|
| Pull request | Unit, component, schema, contract, policy tests | Phản hồi nhanh và phát hiện breaking change |
| Merge vào main | Integration, provider sandbox smoke | Kiểm tra các thành phần đã tích hợp |
| Nightly/scheduled | Full E2E, concurrency, cleanup, resilience | Phát hiện drift và lỗi phụ thuộc theo thời gian |
| Release candidate | Golden path E2E trên staging, security/readiness tests | Xác nhận khả năng phát hành |
| Sau production rollout | Canary smoke/health verification có scope | Xác minh phiên bản đang phục vụ |

### 15.2. Pipeline minh họa

```mermaid
flowchart TD
    A[Pull request] --> B[Unit and component tests]
    B --> C[Schema and contract tests]
    C --> D[Build immutable IDP/plugin artifacts]
    D --> E[Deploy ephemeral integration environment]
    E --> F[Provider sandbox tests]
    F --> G[End-to-end golden path]
    G --> H[Security, readiness and cleanup assertions]
    H --> I{Required gates pass?}
    I -->|No| J[Block promotion and publish diagnostics]
    I -->|Yes| K[Promote to staging/release candidate]
    K --> L[Staging acceptance and resilience suite]
    L --> M[Release approval]
```

### 15.3. Test artifact và report

Lưu test suite version, IDP build, plugin/provider version, environment config, test run ID, operation IDs, artifact digest, timestamps và kết quả assertions. Không lưu secret value hoặc dữ liệu nhạy cảm trong report.

### 15.4. Chẩn đoán lỗi nhanh

Khi test fail, report nên chỉ ra step cuối cùng thành công, operation state, provider request ID, correlation ID, resource IDs đã tạo và cleanup status. Một dòng “E2E failed” không đủ để owner điều tra.

### 15.5. Quản lý flakiness

Phân loại test flake do timing, environment, dependency outage, race hoặc assertion không ổn định. Retry test chỉ để xác định tính nhất quán; không được biến retry thành cách che lỗi. Theo dõi flake rate và có owner sửa test hoặc môi trường.

## 16. Đo lường chất lượng kiểm thử và developer journey

Coverage code không phản ánh đầy đủ việc developer có thể hoàn thành journey hay không. Cần đo outcome và độ tin cậy của test suite.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Journey success | Tỷ lệ request hợp lệ đi đến ready | Đo kết quả người dùng |
| Provisioning latency | p50/p95 từ accepted đến ready | Đo thời gian tự phục vụ |
| Failure localization | Tỷ lệ lỗi được gán đúng component/owner | Đánh giá diagnostics |
| Duplicate prevention | Số duplicate resource do retry/concurrency | Đánh giá idempotency |
| State consistency | Tỷ lệ operation, catalog và provider state khớp | Đánh giá orchestration |
| Security coverage | Tỷ lệ journey kiểm tra identity, secret và policy | Đánh giá security gates |
| Readiness correctness | False-ready và false-not-ready rate | Đánh giá health semantics |
| Cleanup completeness | Resource test còn sót sau TTL | Đánh giá test hygiene |
| Test reliability | Flake rate, rerun rate và environment failure | Đánh giá chất lượng suite |
| Recovery | Tỷ lệ failure scenario phục hồi trong RTO test | Đánh giá resilience |

### 16.1. Đo false-ready

False-ready xảy ra khi IDP báo service sẵn sàng nhưng một điều kiện bắt buộc chưa đạt, ví dụ endpoint chưa kết nối được hoặc secret policy chưa cấp. Đây là lỗi nghiêm trọng hơn một status cập nhật chậm vì developer có thể bắt đầu phụ thuộc vào resource chưa usable.

### 16.2. Đo provisioning success có điều kiện

Không chỉ đếm operation thành công. Phân loại theo template, provider, environment, resource profile và loại failure. Nếu một provider sandbox thường xuyên chậm, cần phân biệt lỗi provider với lỗi IDP để quyết định nơi cải thiện.

### 16.3. Dùng test feedback để cải thiện golden path

Nếu nhiều test thất bại ở cùng một bước, có thể template thiếu validation, API contract không rõ hoặc provider adapter cần retry tốt hơn. E2E suite nên cung cấp bằng chứng cho product backlog và platform reliability review.

## 17. Ví dụ end-to-end: tạo và triển khai orders-api

Giả sử developer tạo `orders-api` từ golden path production-ready. Journey cần tạo repository, pipeline, runtime namespace, database, secret reference, workload identity, deployment và readiness record.

### 17.1. Request

```yaml
apiVersion: platform.example.io/v1
kind: ServiceRequest
metadata:
  requestId: e2e-orders-1042
spec:
  serviceName: orders-api-e2e-1042
  ownerTeam: team-order-platform
  environment: staging
  template:
    id: service-go-standard
    version: 3.4.1
  resources:
    database: postgresql-small
    runtime: kubernetes-standard
```

Test runner dùng identity có quyền tạo resource trong staging sandbox. Request chứa idempotency key duy nhất cho test run.

### 17.2. Các assertion theo từng giai đoạn

| Giai đoạn | Assertion |
|---|---|
| Request accepted | HTTP 202, operation ID và correlation ID hợp lệ |
| Policy validation | Owner, environment, quota và template version được chấp nhận |
| Repository | Repository tồn tại, branch protection đúng và owner metadata khớp |
| Pipeline | Pipeline được tạo, artifact build có digest và provenance |
| Runtime | Namespace/resource tồn tại với label và quota đúng |
| Database | Provider resource ID hợp lệ, health state available |
| Secret | Catalog chỉ có reference; workload identity đọc được secret theo scope |
| Catalog | Service và resource relationships đầy đủ, không duplicate |
| Deployment | Đúng artifact digest và environment, rollout hoàn tất |
| Readiness | Health endpoint và business smoke test thành công |
| Observability | Dashboard/runbook/alert references được đăng ký |
| Completion | Operation terminal state là ready/succeeded theo contract |

### 17.3. Kiểm tra negative path

Chạy lại request với owner không hợp lệ, quota vượt ngưỡng hoặc environment không được cấp quyền. Xác minh request bị từ chối trước khi tạo external resource. Sau đó gửi request hợp lệ hai lần với cùng idempotency key; cả hai phải trỏ đến cùng operation hoặc cùng kết quả, không tạo repository/database thứ hai.

### 17.4. Kiểm tra provider timeout

Giả lập cloud API tạo database nhưng response timeout. Worker retry phải tìm resource theo idempotency key hoặc tag trước khi tạo mới. Test xác minh chỉ có một database và catalog cuối cùng chứa đúng provider resource ID.

### 17.5. Kiểm tra readiness failure

Giả lập ứng dụng deploy thành công nhưng không kết nối được database. IDP không được báo `ready`; operation cần chuyển sang `verifying`, `degraded` hoặc `failed` theo contract, kèm reason và runbook. Khi policy/secret/network được sửa và workflow retry, service chỉ chuyển ready sau khi smoke test thành công.

### 17.6. Cleanup

Sau khi test hoàn tất, decommission service theo workflow. Xác minh repository test, database, namespace, secret policy và identity được xử lý theo retention policy. Kiểm tra catalog lifecycle và xác nhận không còn resource test không có owner.

## 18. Những sai lầm thường gặp

- **Coi HTTP 202 là provisioning thành công:** operation có thể còn đang chạy. Poll trạng thái đến terminal condition và kiểm tra resource thực tế.
- **Chỉ test happy path:** lỗi thường xuất hiện ở timeout, retry, permission và partial failure. Thêm negative/resilience scenarios.
- **Mock toàn bộ provider trong E2E:** không xác minh semantics thật của hệ thống đích. Dùng sandbox integration cho các contract quan trọng.
- **Dùng sleep cố định:** test chậm và flake khi provider latency thay đổi. Poll theo condition với deadline.
- **Dùng credential cá nhân/admin:** test không tái lập và có quyền quá rộng. Dùng workload identity riêng.
- **Dùng dữ liệu production:** tăng nguy cơ lộ dữ liệu. Dùng synthetic data và test secrets.
- **Không kiểm tra resource ownership:** có thể tạo hoặc xóa nhầm resource của test khác. Dùng test run ID và ownership tags.
- **Retry mà không idempotency:** tạo resource trùng khi response bị mất. Dùng idempotency key và reconciliation.
- **Bỏ qua partial failure:** resource tạo dở có thể bị bỏ quên. Test compensation và manual recovery path.
- **Chỉ kiểm tra pod Running:** ứng dụng có thể chưa kết nối dependency. Kiểm tra readiness và business smoke test.
- **Không kiểm tra secret leakage:** test report hoặc API có thể làm lộ credential. Redact và assert secret separation.
- **Cleanup chỉ chạy khi test pass:** resource rác tồn tại sau failure. Dùng teardown và TTL janitor.
- **Retry test flake vô hạn:** che lỗi thật. Theo dõi flake rate và sửa root cause.
- **Không lưu correlation IDs:** khó điều tra test fail. Đính kèm operation, provider request và trace references.
- **Test không theo dõi decommission:** provisioning có thể đúng nhưng vòng đời tài nguyên không hoàn chỉnh. Kiểm thử cleanup và ownership release.

## 19. Checklist kiểm thử toàn hành trình

Trước khi đưa một golden path hoặc capability vào production, hãy xác nhận:

- [ ] Journey có mục tiêu người dùng và điều kiện kết thúc rõ.
- [ ] Phân biệt accepted, provisioning, configuring, deploying, verifying và ready.
- [ ] Ranh giới hệ thống, dependency và owner được xác định.
- [ ] Unit/component/contract/integration/E2E tests được phân bổ phù hợp.
- [ ] Có positive, negative, retry, concurrency và failure scenarios.
- [ ] Test environment cô lập tenant, account, namespace và quota.
- [ ] Test data là synthetic hoặc đã được xử lý theo policy.
- [ ] Test identity riêng, least privilege và credential ngắn hạn.
- [ ] Request validation, authentication, authorization và policy được kiểm tra phía server.
- [ ] Async operation có operation ID, correlation ID và state transition rõ.
- [ ] Test dùng polling/deadline thay cho sleep cố định.
- [ ] Provider adapter có contract tests và sandbox integration cần thiết.
- [ ] Retry/idempotency ngăn duplicate external resource.
- [ ] Resource có owner, tag, provider ID và catalog mapping đúng.
- [ ] Secret value không xuất hiện trong catalog, API response hoặc test report.
- [ ] Certificate, identity, rotation và access policy được kiểm tra khi journey sử dụng.
- [ ] Deployment xác minh đúng artifact digest và environment.
- [ ] Readiness bao gồm infrastructure, configuration, network, application và business smoke test.
- [ ] Partial failure, compensation, cancellation và manual recovery có test.
- [ ] Cleanup chạy cả khi test fail; TTL janitor xử lý resource còn sót.
- [ ] Pipeline lưu test report, environment, versions và correlation references.
- [ ] Flakiness, false-ready, provisioning latency và duplicate rate được đo.
- [ ] Có E2E smoke sau release và resilience suite theo lịch.
- [ ] Có owner xử lý lỗi test và quy trình cập nhật golden path từ kết quả kiểm thử.

Kiểm thử toàn hành trình từ yêu cầu đến tài nguyên sẵn sàng chứng minh rằng IDP tạo ra kết quả sử dụng được, không chỉ hoàn thành một chuỗi API. Khi request, policy, workflow, provider, secret, catalog, deployment và readiness được kiểm tra bằng bằng chứng xuyên suốt, đội nền tảng có thể phát hiện lỗi tích hợp trước khi developer gặp phải. Một chiến lược phân tầng, môi trường cô lập, identity kiểm thử riêng, idempotency, cleanup và failure testing giúp golden path vừa nhanh để sử dụng vừa đáng tin cậy khi vận hành ở quy mô lớn.
