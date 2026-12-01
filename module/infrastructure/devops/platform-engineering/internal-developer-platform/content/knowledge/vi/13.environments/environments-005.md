# Tách dữ liệu, cấu hình và bí mật giữa các môi trường

Một nhóm backend có thể phát triển và kiểm thử **orders-api** bằng cùng một mã nguồn, nhưng dịch vụ đó không được phép sử dụng **database production**, **khóa thanh toán thật** hoặc **quyền ghi vào hệ thống khách hàng** khi chạy trong môi trường development hay testing. Đồng thời, thay đổi địa chỉ database hoặc bật một feature flag không nên buộc lập trình viên xây lại mã nguồn theo từng môi trường. Những yêu cầu tưởng như đơn giản này là nền tảng của việc **tách dữ liệu, cấu hình và bí mật giữa các môi trường**.

Nếu thiếu ranh giới, một lệnh kiểm thử có thể xóa dữ liệu thật; một pipeline từ pull request có thể đọc token production; hoặc một bản triển khai được báo “đã kiểm thử ở staging” nhưng thực chất dùng cấu hình khác hẳn production ở những điểm quyết định hành vi. Nếu tách quá máy móc, developer lại phải duy trì nhiều bản mã, nhiều tệp cấu hình trùng nhau và nhiều thao tác cấp quyền thủ công, làm giảm tốc độ phát hành.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như một **sản phẩm nội bộ** cho phép developer tự tạo service, cấp tài nguyên và triển khai qua **golden paths**. Service catalog, software templates, self-service API, guardrails, CI/CD, quan sát vận hành và quy trình hỗ trợ cần phối hợp để mỗi môi trường nhận **đúng dữ liệu, đúng cấu hình, đúng danh tính và đúng quyền** mà không bắt application team tự xây lại mọi cơ chế bảo vệ.

Nguyên tắc bao trùm:

> **Có thể dùng chung artifact và cơ chế triển khai, nhưng không mặc nhiên dùng chung dữ liệu, quyền truy cập, secrets hay hành vi tích hợp của các môi trường. Mọi sự chia sẻ phải có mục đích, ranh giới và người chịu trách nhiệm rõ ràng.**

Bài học trình bày mô hình dữ liệu, cấu hình và secrets; cách tách dev/test/preproduction/production; thiết kế contract tự phục vụ; luồng triển khai, rotation và cleanup; các phép thử bảo mật và cách đo mức độ an toàn lẫn trải nghiệm developer.

## 1. Vì sao phải tách ba lớp thay vì chỉ tạo bốn namespace?

**Môi trường** là ngữ cảnh logic gồm mục đích, owner, quyền, chính sách, tài nguyên và vòng đời. Cluster, account, namespace hoặc region chỉ là các nơi thực thi có thể được ánh xạ vào ngữ cảnh ấy. Tạo namespace tên staging và production **không tự chứng minh** dữ liệu, configuration hay identity đã tách.

| Lớp cần tách | Nội dung | Ví dụ khi ranh giới bị phá |
| --- | --- | --- |
| **Dữ liệu (data)** | Bản ghi nghiệp vụ, test fixtures, datasets, backups, queues và object storage. | Integration test ghi vào cơ sở dữ liệu đơn hàng thật. |
| **Cấu hình (configuration)** | Endpoint, profile tài nguyên, timeout, feature flags, logging level và policy tham chiếu. | Preview trỏ tới payment gateway live thay vì sandbox. |
| **Bí mật (secrets)** | Tokens, mật khẩu, private keys, API credentials, signing material. | CI build từ PR chưa review đọc được khóa production. |
| **Danh tính và quyền (identity/authorization)** | Quyền của developer, pipeline và workload khi truy cập tài nguyên. | Role của staging có quyền ghi bucket production. |
| **Đường kết nối (network/egress)** | Những endpoint mà workload được phép gọi. | Service test có thể kết nối database production dù không được phép trong hợp đồng. |

Ba lớp chính phải gắn với **identity và network**. Nếu API key bị tách nhưng cả hai môi trường vẫn dùng chung tài khoản có quyền rộng, secret mới không đủ bảo vệ. Ngược lại, nếu database đã tách nhưng code test gọi tới endpoint gửi email thật, môi trường vẫn có thể gây side effect production.

### Hai mục tiêu cần cân bằng

1. **An toàn và tính đúng:** giảm blast radius, tránh làm lộ dữ liệu/credentials, ngăn thao tác thử nghiệm ảnh hưởng người dùng thật.
2. **Tốc độ và khả năng tái lập:** tạo môi trường và triển khai bằng contract chuẩn, có cấu hình khai báo, dữ liệu test kiểm soát được và không cần copy-paste secrets thủ công.

Tách môi trường tốt là làm cho **lựa chọn an toàn trở thành mặc định dễ dùng nhất**, không chỉ viết một tài liệu yêu cầu developer “cẩn thận”.

## 2. Bản đồ trách nhiệm: cơ chế nền tảng và ý nghĩa nghiệp vụ

Platform team và application team thường cùng tham gia, nhưng sở hữu những quyết định khác nhau.

| Quyết định / hoạt động | Nền tảng dùng chung thường sở hữu | Ứng dụng/domain thường sở hữu |
| --- | --- | --- |
| **Tạo database theo môi trường** | Provision, network, IAM, encryption, backup primitives, inventory. | Schema, migration, dữ liệu, truy vấn, retention theo nghiệp vụ. |
| **Cung cấp cấu hình** | Cơ chế lưu/truyền config, validation, version, audit và rollback. | Ngữ nghĩa business flags, dependency choices, timeout theo hành vi ứng dụng. |
| **Cấp secret** | Secret manager integration, workload identity, access enforcement, rotation primitives. | Những credentials nào cần dùng, cách ứng dụng xử lý thay đổi, quyền nghiệp vụ cần thiết. |
| **Kiểm soát quyền** | Authentication, identity boundaries, guardrails và audit tại API/runtime. | Authorization đối với người dùng cuối, đơn hàng và dữ liệu domain. |
| **Dữ liệu test** | Sandbox resources, tooling seed/reset, lifecycle và isolation. | Fixture, edge cases, dữ liệu đại diện, logic migration và kiểm thử tính đúng. |
| **Phát hành** | Template, CI/CD, policy gates, immutable artifact promotion. | Kiểm thử domain, lựa chọn release, chấp nhận rủi ro nghiệp vụ. |
| **Sự cố** | Điều tra secret injection, provisioning, network/runtimes và policy enforcement. | Điều tra code, schema, sai config có ngữ nghĩa domain và dữ liệu nghiệp vụ. |

**Một shared domain service không tự động là IDP capability.** Ví dụ payment sandbox có thể do đội domain thanh toán sở hữu; platform cung cấp đường kết nối/credential bảo mật. Nguyên tắc là giữ **business decisions ở đúng domain owner** và cơ chế kỹ thuật lặp lại ở nền tảng.

## 3. Mô hình environment độc lập với nơi chạy

Một service có thể có nhiều deployment và resource bindings:

~~~mermaid
flowchart TB
    CODE["Source commit / immutable artifact"]
    IDP["IDP deployment contract"]
    subgraph ENV["Logical environments"]
      DEV["development"]
      TEST["testing / PR preview"]
      PRE["preproduction"]
      PROD["production"]
    end
    DDATA["Synthetic / developer-owned data"]
    TDATA["Test fixtures / sandbox data"]
    PDATA["Release validation data"]
    RDATA["Production business data"]
    DCONF["Dev config + identity"]
    TCONF["Test config + identity"]
    PCONF["Preprod config + identity"]
    RCONF["Prod config + identity"]
    CODE --> IDP
    IDP --> DEV
    IDP --> TEST
    IDP --> PRE
    IDP --> PROD
    DEV --> DDATA
    TEST --> TDATA
    PRE --> PDATA
    PROD --> RDATA
    DEV --> DCONF
    TEST --> TCONF
    PRE --> PCONF
    PROD --> RCONF
~~~

Đây là **mô hình khái niệm**: bốn environment classes không bắt buộc tương ứng bốn clusters. Có thể dùng chung một phần runtime với IAM, network, data isolation đủ phù hợp; production có thể trải nhiều vùng và tài khoản. Những quyết định vật lý phải dựa trên dữ liệu, rủi ro, SLO và yêu cầu compliance.

### Quan hệ cần có trong catalog và control plane

- **serviceId:** định danh logic của ứng dụng.
- **environmentId:** định danh instance/môi trường logic.
- **deploymentId/artifactDigest:** bản thực tế triển khai.
- **configProfileRef/configVersion:** cấu hình có version và nguồn.
- **dataResourceRefs:** database, bucket, queue, dataset và các consumers.
- **workloadIdentityRef/secretRefs:** danh tính, credential references có quyền hạn.
- **ownerTeamId/policyProfileRef:** người chịu trách nhiệm và chính sách hiện hành.
- **observed status và timestamps:** nguồn gốc kết quả runtime/assessment.

Không nên dùng một biến **ENV=production** trong container làm bằng chứng rằng quyền production, dữ liệu và network đã được bảo vệ. **Environment classification phải được xác định và cưỡng chế từ lớp có thẩm quyền**.

## 4. Định nghĩa ranh giới cho dev, test, preprod và prod

| Khía cạnh | Development | Testing / preview | Preproduction | Production |
| --- | --- | --- | --- | --- |
| **Mục đích dữ liệu** | Debug, phát triển, mô phỏng. | Tests lặp lại và review. | Xác minh release, migration và tích hợp phù hợp. | Phục vụ nghiệp vụ thật. |
| **Nguồn dữ liệu mặc định** | Synthetic hoặc dữ liệu được phép theo policy. | Fixtures deterministic, generated datasets. | Bộ dữ liệu đại diện đã xử lý an toàn. | Nguồn nghiệp vụ thật có thẩm quyền. |
| **Cấu hình** | Debug-friendly, sandbox endpoints. | Test profile, mocks/sandbox, TTL/quota. | Các cơ chế quan trọng tương đồng production. | Endpoint thật, profile theo SLO, thay đổi có kiểm soát. |
| **Secrets** | Dev-scoped, có thể có tuổi thọ ngắn. | Test-only, không mang production privilege. | Secret riêng cho preprod, audit. | Secret/workload identity production được kiểm soát chặt. |
| **Quyền developer** | Tự phục vụ trong sandbox. | CI/reviewer theo policy, không dùng admin production. | Quyền hạn chế theo nhiệm vụ. | Least privilege, quyền thay đổi/duyệt theo rủi ro. |
| **Network** | Chặn đường nguy hiểm sang production. | Egress/ingress có giới hạn, isolation theo PR/team. | Tách side effects với production. | Network và data boundary theo nghiệp vụ/SLO. |
| **Retention** | Ngắn hoặc có thể tái tạo. | Theo test run/TTL, log cần thiết được giữ riêng. | Theo yêu cầu kiểm chứng và data policy. | Theo luật/quy định/nghiệp vụ áp dụng. |
| **Vòng đời** | Tạm hoặc dùng chung. | Thường ephemeral, cleanup theo PR/TTL. | Thường tồn tại tương đối ổn định. | Quản lý lâu dài, decommission riêng. |

**“Giống production” không có nghĩa dùng production secrets hoặc dữ liệu thật.** Preprod nên tương đồng các cơ chế cần kiểm chứng — runtime, IAM pattern, network policy, version schema, deployment controls — nhưng dùng **danh tính và credentials riêng**, dữ liệu theo chính sách và endpoints sandbox khi cần.

## 5. Threat model: những con đường vượt ranh giới

Muốn tách đúng cần biết thứ gì có thể vượt từ môi trường này sang môi trường khác.

| Mối đe dọa | Kịch bản lỗi | Kiểm soát cần xem |
| --- | --- | --- |
| **Ghi nhầm dữ liệu thật** | Unit/integration tests dùng production connection string. | Network denial, IAM riêng, endpoint allowlists, data policy. |
| **Lộ secret qua CI** | PR sửa build script để in token hoặc gửi ra ngoài. | Untrusted build isolation, không inject prod secrets, scoped credentials. |
| **Sai config khi deploy** | Preprod gọi production payment endpoint. | Schema/config profile checks, integration target allowlists. |
| **Lộ dữ liệu trong logs** | Request payload/DB rows được log và chuyển sang nơi nhiều người xem. | Data minimization, redaction, RBAC, retention. |
| **Secret leak trong Git/IaC** | Credential được commit hoặc ghi vào state/output. | Secret scanning, references, state encryption và giới hạn đọc. |
| **Cross-tenant access** | Shared cluster hoặc cache không tách quyền theo team/tenant. | Tenant-aware IAM, network, data partitioning, negative tests. |
| **Mất kiểm soát rotation** | Secret đã thu hồi nhưng workload vẫn cache credential cũ. | Rotation/rollout plan, expiry, observed verification. |
| **Environment cleanup thiếu** | Test database, token và snapshot còn sau PR close. | TTL, ownership inventory, revoke, deletion verification. |
| **Privilege escalation** | Pipeline dev có quyền tạo, sửa hoặc xóa resource production. | Separation of duties, OIDC/workload identity, policy-as-code. |

**Chỉ dùng namespace hoặc biến môi trường không giải quyết threat model.** Cần kiểm tra lớp thực thi: một process test có thể kết nối production database qua mạng không; token của nó được phép làm gì; dữ liệu nào thực sự đi vào logs/buckets.

### Quy tắc hữu ích

Đánh giá đường đi của dữ liệu và quyền theo:

> **actor hoặc workload identity → network path → resource/data scope → hành động được phép → audit/evidence**.

Nếu một đường đi không có lý do rõ ràng, hãy chặn theo mặc định hoặc yêu cầu ngoại lệ có thẩm quyền.

## 6. Dữ liệu: phân loại trước khi chọn cách sao chép

Quyết định tách dữ liệu phải bắt đầu bằng **phân loại dữ liệu và mục đích sử dụng**, không phải chọn kỹ thuật export/import nào dễ nhất.

| Nhóm dữ liệu | Ví dụ | Hướng xử lý mặc định ở non-production |
| --- | --- | --- |
| **Synthetic** | Đơn hàng, khách hàng, địa chỉ được tạo giả, không dựa vào người thật. | Phù hợp cho đa số tests, có thể reset. |
| **Public/non-sensitive** | Dữ liệu công khai được phép sử dụng. | Có thể dùng theo license và policy. |
| **Internal** | Thông tin vận hành hoặc nội bộ không công khai. | Chỉ dùng khi có nhu cầu, quyền và retention phù hợp. |
| **Confidential/restricted** | Dữ liệu khách hàng, tài chính, bí mật thương mại. | Không mặc định sao chép; cần đánh giá và kiểm soát. |
| **Security-sensitive** | Token, credential, private keys, incident evidence. | Không dùng làm test fixtures thông thường; lưu ở hệ thống chuyên trách. |
| **Derived/aggregated** | Bản thống kê từ production. | Phải đánh giá khả năng suy ra dữ liệu gốc và phạm vi sử dụng. |

Một dataset nhìn như “đã ẩn tên” vẫn có thể cho phép **tái nhận dạng** qua thời gian giao dịch, ID, vị trí, đặc điểm hiếm hoặc kết hợp nhiều trường. Tên nhãn “masked” không thay thế đánh giá quyền riêng tư.

### Quyền sở hữu

Platform cung cấp cơ chế cấp và kiểm soát dữ liệu test, nhưng **data owner/domain owner** phải tham gia quyết định nguồn dữ liệu, độ nhạy, nghĩa vụ lưu giữ và tiêu chí xác minh dữ liệu được dùng đúng mục đích. Security/privacy/compliance đóng góp chính sách theo phạm vi tổ chức.

## 7. Synthetic data và fixtures có thể tái lập

Đối với phần lớn development và integration tests, dữ liệu tốt nhất thường là dữ liệu **giả, có cấu trúc hợp lệ và có thể tái tạo**.

Một bộ dữ liệu có ích cần bao phủ:

- **Happy paths:** tạo đơn, thanh toán giả lập, cập nhật trạng thái.
- **Edge cases:** số lượng bằng 0, số tiền lớn, mã giảm giá hết hạn, timeout.
- **Độ nhất quán quan hệ:** order, order items, payment intents và refunds liên kết hợp lệ.
- **Contract changes:** version schema và sự tương thích với consumer.
- **Negative scenarios:** quyền truy cập từ tenant khác bị từ chối, chuyển trạng thái không hợp lệ.
- **Test determinism:** seed/version làm cho kết quả tái tạo được.
- **Cleanup:** dữ liệu và tài nguyên được reset/xóa theo vòng đời.

### Một manifest dữ liệu test minh họa

~~~yaml
# Đây là schema ví dụ dành cho IDP, không phải cấu hình chuẩn của một DB.
apiVersion: platform.example.org/v1alpha1
kind: TestDatasetRequest
metadata:
  name: orders-integration-v3
spec:
  serviceId: orders-api
  environmentId: orders-pr-217
  profile: synthetic
  generator:
    name: orders-fixture-generator
    version: "3"
    seed: 21701
  schema:
    migrationTarget: "orders-schema-v18"
  safety:
    prohibitProductionConnections: true
    prohibitExternalSideEffects: true
  lifecycle:
    deleteWithEnvironment: true
~~~

Với fixture có version, khi test thất bại developer có thể xác định liệu lỗi đến từ **mã ứng dụng, schema migration hay bộ dữ liệu test thay đổi**. Dữ liệu giả vẫn cần tránh chứa thông tin nhạy cảm lấy nguyên từ khách hàng trong các chuỗi “ví dụ”.

### Reset không đồng nghĩa có thể xóa tùy tiện

Một integration test environment được dùng riêng cho một test run có thể được reset tự động. Một môi trường UAT được nhiều người đang đánh giá có thể yêu cầu **thông báo, snapshot an toàn hoặc lịch reset**. Contract phải nêu rõ ai có quyền reset và những consumer nào bị ảnh hưởng.

## 8. Khi buộc phải dùng dữ liệu bắt nguồn từ production

Có tình huống lỗi chỉ tái hiện với quan hệ dữ liệu hoặc phân bố production; synthetic fixtures không đủ đại diện. Điều này **không tạo quyền tự động sao chép dữ liệu thật** sang môi trường kém bảo vệ hơn.

### Quy trình đánh giá có kiểm soát

1. **Chứng minh nhu cầu:** mục tiêu kiểm thử nào không đạt với synthetic/representative data?
2. **Xác định owner và quyền:** ai sở hữu dữ liệu, ai phê duyệt và ai được xem dữ liệu đầu ra?
3. **Phân loại:** dữ liệu cá nhân, nhạy cảm, vùng lưu trữ và các quy định áp dụng.
4. **Giảm thiểu dữ liệu:** chỉ lấy trường, bản ghi, thời gian và kích thước cần thiết.
5. **Lựa chọn biện pháp:** tạo dữ liệu tổng hợp, tokenization, masking, de-identification hoặc phương pháp phù hợp khác.
6. **Đánh giá rủi ro tái nhận dạng:** kiểm tra đặc điểm hiếm, liên kết chéo và khả năng khôi phục dữ liệu thật.
7. **Tách đường chuyển:** account/network/storage có giới hạn, encryption, audit, không chuyển secrets.
8. **Thời hạn và cleanup:** quy định TTL cho dataset, backups, snapshots và phiên truy cập.
9. **Kiểm chứng:** đối chiếu kết quả xử lý và các quyền thực tế trước khi công bố dataset cho test.

### Đừng đồng nhất anonymization và masking

Masking có thể che chuỗi hiển thị nhưng không loại bỏ mọi liên kết tới cá nhân. Pseudonymization/tokenization thường vẫn có rủi ro hoặc khả năng liên kết với dữ liệu gốc. Cần đánh giá đúng loại dữ liệu và tiêu chuẩn pháp lý/chính sách áp dụng, không coi một script thay tên thành “User123” là đủ.

### Nếu không thể làm an toàn?

Thay đổi cách kiểm thử: test trong vùng production được bảo vệ bởi điều kiện nghiêm ngặt, dùng dữ liệu thống kê, tạo synthetic cases bổ sung, hoặc mô phỏng lỗi theo log đã được xử lý. **Không hạ tiêu chuẩn bảo vệ dữ liệu để đổi lấy một môi trường test thuận tiện hơn**.

## 9. Cô lập database, queues, buckets và external side effects

Một service thường có nhiều loại trạng thái ngoài database chính. Chỉ thay DB connection string chưa chắc đã đủ.

| Thành phần | Rủi ro cross-environment | Thiết kế phù hợp |
| --- | --- | --- |
| **Relational DB** | Test ghi/xóa production records, schema migrations sai môi trường. | DB/schema và identity riêng theo policy; kiểm tra target trước migration. |
| **Object storage** | File test ghi vào bucket production hoặc đọc dữ liệu thật. | Bucket/prefix + IAM scope phù hợp, policies tách môi trường. |
| **Queue/topic** | Event test kích hoạt consumer production hoặc ngược lại. | Topic/namespace riêng, credentials/consumer groups và routing kiểm soát. |
| **Cache** | Dữ liệu test ghi đè keys production; session lẫn. | Cache instance/key namespace và ACL phù hợp; không chỉ dựa vào prefix. |
| **Search index** | Index/test data hiển thị cho người dùng thật. | Index/tenant isolation, quyền riêng, lifecycle xóa. |
| **Email/SMS** | Gửi thông điệp giả tới khách hàng thật. | Sink/sandbox endpoints, allowlist recipient và side-effect guard. |
| **Payment** | Charge/refund trên live gateway. | Payment sandbox credentials, webhook endpoints riêng, policy chặn live. |
| **External partners** | Test thay đổi dữ liệu đối tác hoặc gọi API có chi phí. | Sandbox/contract mocks, credentials giới hạn và rate/cost controls. |
| **Analytics** | Event test làm bẩn báo cáo production. | Sink/stream/tenant riêng và nhãn environment. |

### Khi resource cần chia sẻ

Có thể dùng chung một broker hoặc database server ở mức hạ tầng nếu **data, tenant, IAM, network và quota** được cô lập theo chính sách. Tuy nhiên, sharing làm tăng blast radius và phụ thuộc vận hành. Environment owner chỉ được xóa **binding/data partition của mình**, không tự xóa resource dùng chung còn consumer khác.

### Kiểm tra đường egress, không chỉ input config

Một cấu hình **paymentMode=sandbox** có thể bị code bỏ qua, hoặc một URL khác bị hard-code trong dependency. Vì vậy cần **runtime network/IAM controls và integration tests** xác nhận test workload không truy cập endpoint live ngoài danh sách cho phép.

## 10. Cấu hình là gì và khác secrets ở đâu?

**Configuration** là tập giá trị điều khiển cách application chạy trong một ngữ cảnh. **Secret** là giá trị cần được bảo vệ vì lộ nó có thể cho phép truy cập, xác thực hoặc giải mã.

| Ví dụ | Nhóm | Lý do |
| --- | --- | --- |
| LOG_LEVEL=debug | Config không bí mật | Điều chỉnh telemetry, không tự mang quyền. |
| DB_HOST=orders-test-db.internal | Config có thể cần giới hạn truy cập | Cho biết endpoint; có thể tiết lộ topology nhưng không phải mật khẩu. |
| FEATURE_NEW_CHECKOUT=false | Config thuộc application | Điều khiển hành vi nghiệp vụ, cần version/audit. |
| TIMEOUT_MS=1500 | Config kỹ thuật/ứng dụng | Điều chỉnh hoạt động, có thể cần thử theo tải. |
| DB_PASSWORD / API_TOKEN | Secret | Lộ có thể cho phép truy cập hoặc thao tác. |
| PRIVATE_SIGNING_KEY | Secret đặc biệt nhạy cảm | Lộ có thể giả mạo chữ ký/tokens. |
| SECRET_REF=secret://... | Tham chiếu | Không chứa giá trị secret; vẫn có thể tiết lộ metadata nên cần kiểm soát. |
| KMS_KEY_ID | Reference/metadata cần quản trị | Không phải private key; tiết lộ topology có thể vẫn là rủi ro. |

Một giá trị được gọi là “config” trong code **không có nghĩa được phép ghi vào Git hay log**. Cần phân loại theo tác động nếu nó bị tiết lộ và theo chính sách tổ chức.

### Ba lớp cần tách

1. **Application artifact:** mã đã build, bất biến theo digest.
2. **Non-secret configuration:** khai báo theo service/environment, có schema, version và review.
3. **Credentials/identity:** secrets hoặc token được cấp từ hệ thống có thẩm quyền theo môi trường/workload.

Việc trộn cả ba vào Docker image hoặc một tệp cấu hình chung khiến môi trường khó tách, khó rotate secrets và khó truy vết deployment.

## 11. Thiết kế cấu hình bằng profile có thứ tự ưu tiên

Một IDP nên giúp developer không cần copy nguyên một tệp cho mỗi môi trường nếu đa số giá trị giống nhau. Có thể sử dụng **base config + environment profile + service-specific overrides** với quy tắc rõ ràng.

Ví dụ (schema minh họa):

~~~yaml
serviceId: orders-api
configuration:
  base:
    httpPort: 8080
    requestTimeoutMs: 2000
    telemetryEnabled: true
  profiles:
    development:
      logLevel: debug
      paymentMode: sandbox
      replicas: 1
    testing:
      logLevel: debug
      paymentMode: mock
      replicas: 1
    preproduction:
      logLevel: info
      paymentMode: sandbox
      replicas: 2
    production:
      logLevel: info
      paymentMode: live
      replicas: 6
  secretReferences:
    development: secret://team-checkout/dev/orders-api
    testing: secret://team-checkout/test/orders-api
    preproduction: secret://team-checkout/preprod/orders-api
    production: secret://team-checkout/prod/orders-api
~~~

**Đây không phải manifest được công cụ nào hỗ trợ sẵn.** Các giá trị chỉ minh họa. Chính sách production không nên cho người dùng tự sửa paymentMode sang live từ testing mà không qua kiểm tra có thẩm quyền. Secret references phải được xác minh quyền của **workload identity** tại nơi chạy.

### Những câu hỏi cần chốt cho precedence

- Giá trị nào được định nghĩa ở **base**, giá trị nào được override theo environment?
- Có áp dụng team/region/tenant overrides không, và theo thứ tự nào?
- Những khóa nào **không được override** vì là guardrail chung?
- Giá trị nào thay đổi yêu cầu **rollout**, giá trị nào có thể hot reload?
- Có validate schema, kiểu dữ liệu, giá trị cho phép và cross-field constraints không?
- Khi nguồn config không truy cập được, dùng bản cũ, fail startup hay degrade theo cơ chế nào?

Một contract không rõ thứ tự override có thể khiến cùng repository chạy khác nhau giữa CI, staging và production mà không ai giải thích được.

## 12. Cấu hình có version, provenance và kiểm chứng

Một thay đổi cấu hình có thể gây sự cố tương đương thay đổi code. Ví dụ tăng timeout, đổi API endpoint hoặc bật feature flag có thể làm thay đổi tải, chi phí, data flow và behavior.

Nên gắn mỗi deployment với:

- **Artifact digest** và commit/build provenance.
- **Config version hoặc hash** của phần config không bí mật.
- **Environment/profile/region** đang áp dụng.
- **Secret reference/version** ở dạng metadata an toàn, không chứa giá trị.
- **Actor và policy decision** cho lần thay đổi quan trọng.
- **Desired vs observed config/deployment state** nếu nền tảng có reconciliation.

### Ví dụ một bản ghi triển khai

~~~json
{
  "serviceId": "orders-api",
  "environmentId": "orders-preprod",
  "artifactDigest": "sha256:example-digest-placeholder",
  "configuration": {
    "profile": "preproduction",
    "version": "cfg-42",
    "schemaVersion": "3"
  },
  "secretReferences": [
    {"ref": "secret://team-checkout/preprod/orders-api", "version": "v7"}
  ],
  "deploymentRunId": "deploy-2048",
  "status": "ready",
  "observedAt": "2026-12-01T09:30:00Z"
}
~~~

Tất cả ID, digest, phiên bản và thời gian trên chỉ là ví dụ; chuỗi digest thay thế **không phải digest hợp lệ cho hệ thống image thật**. Đừng lưu raw secret values trong manifest/deployment record.

### Drift và source of truth

Nếu Git muốn cấu hình A nhưng runtime đang dùng B, catalog nên hiển thị **desired** và **observed** thay vì âm thầm ghi một trong hai là đúng. Nguồn Git/config service có thể là thẩm quyền đối với ý định; runtime/controller là nguồn cho trạng thái quan sát. Reconciliation phải có policy xử lý thay đổi trực tiếp và các trường hợp khẩn cấp.

## 13. Promote cùng artifact, thay config theo môi trường

Một thực hành hữu ích là **build một artifact bất biến**, kiểm thử nó, sau đó promote cùng digest qua các môi trường thích hợp; mỗi môi trường cung cấp config và secret references riêng.

~~~mermaid
flowchart LR
    COMMIT["Code commit"]
    BUILD["Build, test, scan"]
    ART["Immutable artifact digest"]
    TEST["Testing + test config + identity"]
    PRE["Preprod + preprod config + identity"]
    GATE{"Policy / release gates"}
    PROD["Prod + prod config + identity"]
    OBS["Health / SLI / audit"]
    COMMIT --> BUILD --> ART
    ART --> TEST --> PRE --> GATE
    GATE -->|"allow"| PROD --> OBS
    GATE -->|"deny"| HOLD["Fix / review / exception"]
~~~

**Không rebuild khác nhau chỉ để đổi địa chỉ database hoặc mật khẩu** nếu cùng artifact có thể đọc config ngoài. Rebuild theo environment làm tăng nguy cơ phiên bản production không còn là thứ được test tại preprod.

Tuy vậy, **cùng artifact không đồng nghĩa cùng hành vi**: config khác, dữ liệu khác, dependency và quyền khác có thể tạo kết quả khác. Do đó phải kiểm tra các biến môi trường quan trọng, migration, IAM và side effects tại mỗi cổng có ý nghĩa.

### Preproduction parity đúng nghĩa

Mục tiêu là **tương đồng ở những cơ chế cần kiểm chứng**: runtime, authentication model, networking constraints, deployment strategy, schema migration, observability. Không yêu cầu cùng secrets, cùng khách hàng thật hoặc cùng quy mô tài nguyên. Nếu cần kiểm thử hiệu năng production, phải có kế hoạch tải và capacity riêng, không giả định staging nhỏ phản ánh đầy đủ.

## 14. Feature flags và business configuration thuộc ai?

Feature flags, giới hạn giảm giá, thứ tự ưu tiên xử lý đơn hàng và retry behavior theo nghiệp vụ thường thuộc **application/domain owner**. Platform có thể cung cấp **cơ chế lưu, phân phối, audit, rollout và rollback** nhưng không nên quyết định ngữ nghĩa của mọi business flag.

| Trường hợp | Quyền quyết định phù hợp |
| --- | --- |
| Bật tính năng checkout mới cho một nhóm người dùng. | Application/product owner theo chính sách phát hành. |
| Giới hạn quyền cấp secrets và network tới live payment API. | Security/platform policy authority. |
| Tạo config profile test với fake payment gateway. | Application chọn dependency phù hợp, platform cưỡng chế boundary. |
| Thay đổi logging/telemetry defaults cho workload. | Platform cung cấp chuẩn; application cấu hình trong giới hạn. |
| Bật chế độ live ở production. | Application/domain chấp thuận theo release policy; IAM và network vẫn giới hạn. |

**Một business flag không thay thế IAM.** Đặt paymentMode=sandbox giúp thể hiện ý định, nhưng không bảo đảm code không thể gọi live endpoint. Cần controls ở danh tính, network và secrets để chặn đường vượt môi trường.

## 15. Bí mật: lưu trữ, cấp phát và tiêu thụ qua reference

**Secret manager** hoặc hệ thống quản lý thông tin nhạy cảm là nơi thích hợp để lưu và kiểm soát credentials. IDP nên cung cấp **secret references và workload identity binding** thay vì gửi mật khẩu qua API response, tệp Git hoặc catalog.

Một thiết kế cơ bản:

~~~mermaid
flowchart TB
    DEV["Developer / CI request"]
    API["IDP service / environment API"]
    POLICY["Identity + policy / admission"]
    WF["Provisioning / deployment"]
    ID["Scoped workload identity"]
    STORE["Secret manager / KMS"]
    WORK["Workload in environment"]
    RES["Environment-scoped DB / API"]
    DEV --> API --> POLICY --> WF
    WF --> ID
    ID --> STORE
    WF --> WORK
    WORK -->|"authenticated read if allowed"| STORE
    WORK -->|"permitted operations"| RES
~~~

Điểm cần làm rõ: Secret manager **không tự chứng minh workload được an toàn**. Nếu workload identity có quyền đọc secret production hoặc mã PR chạy được với identity đó, secret vẫn có thể bị lộ. IAM và runtime/network isolation phải được cấu hình và kiểm thử.

### Các phương thức đưa secret tới workload

| Phương thức | Điểm mạnh | Rủi ro và lưu ý |
| --- | --- | --- |
| **Runtime fetch từ secret manager** | Tách secret khỏi artifact, kiểm quyền khi đọc, hỗ trợ rotation. | Phụ thuộc mạng/availability, caching và retry. |
| **Mounted file/secret volume qua controller phù hợp** | Không cần ghi secret vào image, có thể refresh. | Quyền file, logs, lifecycle và refresh semantics cần kiểm tra. |
| **Environment variable injection** | Nhiều framework hỗ trợ dễ dàng. | Secret có thể lộ qua process dump, diagnostics, subprocess hoặc logging; rotation thường cần restart. |
| **Short-lived credentials / dynamic secrets** | Giảm thời gian hữu ích khi lộ và có thể revoke. | Cần cơ chế renew, xử lý hết hạn và giới hạn policy. |
| **Direct workload identity thay password** | Giảm số static secrets cho những dịch vụ hỗ trợ. | Phải quản trị role mapping, scope và token lifetime. |

Không có một cơ chế phù hợp mọi workload. Nên ưu tiên **identity gắn với workload, quyền tối thiểu và vòng đời ngắn**, bảo đảm cách ứng dụng lấy credentials không ghi chúng vào telemetry.

## 16. Danh tính phải tách theo actor, pipeline và workload

Một sai lầm nghiêm trọng là cho tất cả môi trường dùng cùng một service account admin với một bộ secrets. Thực tế có ít nhất ba loại danh tính:

1. **Human actor:** developer, reviewer hoặc người được ủy quyền gửi yêu cầu IDP.
2. **Provisioning identity:** machine/controller thực hiện cấp tài nguyên theo policy, có quyền giới hạn.
3. **Workload identity:** application chạy trong một environment, chỉ được truy cập dependency được phép.

Trong CI/CD còn có **build identity** và **deploy identity**; không nên mặc định hai loại này có cùng quyền.

### Ma trận quyền minh họa

| Actor/identity | Test DB | Preprod DB | Production DB | Secret prod | Tạo môi trường test |
| --- | --- | --- | --- | --- | --- |
| Developer có quyền trên team | Theo policy, thường qua API/role của team. | Thường giới hạn. | Không có quyền ghi trực tiếp theo mặc định. | Không đọc giá trị nếu không được phép. | Có thể yêu cầu qua IDP. |
| Build runner cho PR chưa tin cậy | Không tự động có quyền. | Không. | Không. | Không. | Không trực tiếp provision với admin token. |
| Test workload identity | Chỉ DB được gán. | Không. | Không. | Không. | Không. |
| Preprod workload identity | Không cần trừ khi được định nghĩa. | Theo service scope. | Không. | Không. | Không. |
| Prod workload identity | Không. | Không cần theo mặc định. | Chỉ data/tài nguyên của chính service. | Chỉ reference/secret được cấp theo workload. | Không. |
| Environment controller | Provision/delete resource trong scope được giao. | Theo policy riêng. | Theo quy trình và quyền đã định nghĩa. | Không đọc plaintext nếu nhiệm vụ không cần. | Quản lý theo contract. |

**Ma trận không phải chính sách thực thi sẵn dùng.** Với môi trường hoặc dữ liệu rủi ro cao, quyền và separation of duties có thể nghiêm ngặt hơn. Cần kiểm tra **ai có thể giả mạo/impersonate workload identity**, ai được sửa service account annotations và ai có thể chạy pod dưới identity đó.

### Quyền âm tính cần được kiểm thử

Không chỉ xác nhận test workload kết nối được test DB; phải xác minh nó **bị từ chối** khi thử truy cập production DB, prod secret và tài nguyên team khác. Đây là **negative authorization tests**, giúp phát hiện ranh giới được mô tả trên giấy nhưng chưa được enforcement.

## 17. Network isolation là lớp bảo vệ bổ trợ

Tách secrets không đủ nếu test workload vẫn có thể kết nối dịch vụ production bằng một credential vô tình bị lộ. Tách database cũng không đủ nếu service test có thể gửi sự kiện tới queue production.

Những kiểm soát cần cân nhắc:

- **Ingress:** người dùng và service nào được gọi environment; preview URLs có yêu cầu SSO không?
- **Egress:** môi trường nào được gọi mạng nào, external APIs nào; mặc định deny những đường nguy hiểm.
- **East-west traffic:** các team, namespaces, accounts hoặc tenants có được gọi trực tiếp lẫn nhau?
- **DNS and service discovery:** không tự chuyển tên production thành test bằng cấu hình mơ hồ.
- **Cloud endpoints:** phân biệt sandbox/live, region/account và IAM.
- **Runtime admission:** workloads có được chọn hostNetwork, privileged mode hoặc thay firewall/network policy không?
- **Shared gateways:** traffic được gắn nhãn môi trường và tenant để tránh lẫn context.

### Đừng chỉ có NetworkPolicy trên giấy

Với Kubernetes, NetworkPolicy có thể giúp giới hạn traffic trong điều kiện nền tảng mạng hỗ trợ thực thi. Một resource NetworkPolicy được tạo **không tự chứng minh** mọi loại egress/ingress đã bị chặn đúng như dự định. Cần thử thật từ workload và kiểm tra cơ chế enforcement của cluster/CNI, cùng các đường cloud/private endpoints nằm ngoài phạm vi policy.

## 18. CI/CD, GitOps và mã PR chưa tin cậy

Pull request có thể sửa Dockerfile, build scripts, test commands hoặc dependencies; những thành phần này có khả năng chạy code tùy ý. Vì vậy **không được đưa secrets production vào môi trường build/test chạy code PR chưa được tin cậy**.

### Các đường rò rỉ phổ biến

| Đường rò | Ví dụ | Cách giảm thiểu |
| --- | --- | --- |
| **CI env variables** | Token có quyền rộng nằm trong job chạy mã PR. | Không inject cho untrusted jobs, cấp token scope ngắn hạn. |
| **Build logs** | Script in command flags hoặc process environment. | Mask/redact theo khả năng, không truyền secret nơi không cần. |
| **Container layers** | Copy tệp credentials vào image khi build. | Secrets chỉ được dùng qua cơ chế build/runtime an toàn và không lưu trong layers. |
| **Artifacts/test reports** | File cấu hình hoặc logs chứa keys. | Scanning, access control và retention. |
| **IaC state/plan** | Secret value nằm trong state/output. | Giới hạn quyền, encryption, tránh output giá trị nhạy cảm, tham chiếu phù hợp. |
| **GitOps manifests** | Secret được commit dạng rõ trong Git. | Không commit plaintext; dùng reference/encryption workflow phù hợp. |
| **PR comments/status** | Trả preview access token trong comment công khai. | Chỉ trả URL có kiểm quyền; không công bố credentials. |

### Tách trusted và untrusted workflows

~~~mermaid
flowchart LR
    PR["Untrusted PR code"]
    BUILD["Restricted build/test runtime"]
    ART["Scanned artifact + provenance"]
    REQ["Authenticated deployment request"]
    CTRL["Trusted IDP controller + policy"]
    TEST["Isolated testing workload"]
    PR --> BUILD --> ART
    ART --> REQ
    REQ --> CTRL --> TEST
    PR -. "Không truy cập trực tiếp admin credential" .-> CTRL
~~~

Build runner có thể chỉ cần quyền đọc mã/artifact cần thiết. Provisioning/deployment controller có quyền hạn khác nhưng **không thực thi mã PR trong cùng credential context**. Đối với fork contributions, yêu cầu maintainer authorization hoặc sandbox cô lập hơn có thể cần thiết. Chính sách cụ thể tùy SCM/CI và rủi ro; mục tiêu là không để mã chưa tin cậy tự có quyền quản trị.

## 19. IaC và GitOps: khai báo tài nguyên mà không nhúng secrets

Infrastructure as Code và GitOps giúp giảm drift, nhưng trạng thái “khai báo trong Git” không có nghĩa mọi dữ liệu trong manifest an toàn để công bố rộng.

### Những thành phần nên khai báo

- Service ID, environment ID, owner team và resource plans.
- Desired deployment artifact digest và config references.
- Network, policy, quota profile trong quyền được phép.
- Secret reference hoặc identity binding, không plaintext values.
- Data fixture profile và retention policy theo môi trường.

### Những điều phải kiểm soát

1. **IaC state access:** state có thể chứa thuộc tính nhạy cảm ngay cả khi manifest không ghi trực tiếp password; cần encryption, hạn chế đọc và audit.
2. **Plan/diff output:** thay đổi có thể lộ giá trị trong logs/review; áp dụng redaction/secret-handling phù hợp.
3. **Drift:** một admin sửa network/IAM/config ngoài Git phải được phát hiện, so sánh và xử lý theo policy.
4. **Deletion:** destroy resource liên quan dữ liệu cần kiểm tra owner, dependencies, backup và retention.
5. **Versioning:** policy/template changes có thể ảnh hưởng service cũ; cần contract và migration.
6. **Segregation:** quyền apply production tách quyền chạy test CI, dù code dùng chung repository.

### Secret encryption trong Git có đủ không?

Mã hóa secrets trước khi lưu vào Git có thể hữu ích với mô hình có quản lý khóa chặt, nhưng vẫn phải xác định **ai được giải mã ở đâu**, runner nào có quyền truy cập khóa, cách rotation và audit. Nếu một job PR chưa tin cậy có thể đọc key giải mã, dữ liệu mã hóa trong Git không tạo ra ranh giới an toàn.

## 20. Hợp đồng tự phục vụ gắn data, config và secret policy

Một API tự phục vụ có thể cho developer chọn workload, environment và plan, còn platform quyết định identity/network, data permissions và secret injection theo guardrails.

### Ví dụ yêu cầu triển khai trong môi trường testing

~~~yaml
# Contract giả định minh họa, không phải API chuẩn sẵn dùng.
apiVersion: platform.example.org/v1alpha1
kind: ServiceDeploymentRequest
metadata:
  name: orders-api-test
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  environment:
    id: orders-pr-217
    class: testing
    profile: preview-small
  artifact:
    digestRef: "registry.example.org/orders-api@sha256:example"
  configuration:
    profile: testing
    version: cfg-test-17
  data:
    profile: synthetic-orders-v3
    databasePlan: ephemeral-small
  identity:
    workloadProfile: orders-test-restricted
  secrets:
    profileRef: secret://team-checkout/test/orders-api
  lifecycle:
    deleteWithEnvironment: true
~~~

Không nhận mật khẩu trong request. Backend phải xác minh **owner, actor, source revision, artifact, environment class, target, data profile, secretRef, workload identity, quota, network và TTL**. Ký hiệu digest chỉ là ví dụ, không phải hash image thực để chạy.

### Phân biệt input user và giá trị authoritative

| Dữ liệu khai báo | Ai có thể yêu cầu? | Ai xác minh/quyết định cuối? |
| --- | --- | --- |
| Service/environment/profile | Developer hoặc automation được phép. | Environment API, registry và policy. |
| Data fixture set | Application owner chọn từ bộ được hỗ trợ. | Data policy + resource provisioner. |
| Config version | Application/deployment owner yêu cầu. | Config service/CI policy kiểm tra version và target. |
| SecretRef | Có thể khai báo tham chiếu hợp lệ. | IAM/secret manager xác minh workload có quyền đọc. |
| Workload identity profile | User chọn capability đã công bố. | Identity backend giới hạn quyền thực tế. |
| Production live endpoint | Không nên là string tùy ý ở preview. | Policy allowlist theo environment và risk. |

Từ góc nhìn developer, golden path có thể chỉ yêu cầu chọn template và environment; những ràng buộc bên dưới **tự động kiểm tra và giải thích khi từ chối**, thay vì đẩy trách nhiệm phân quyền cho user.

## 21. Provisioning và deployment: thực thi theo điều kiện sẵn sàng

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP API
    participant POL as IAM + policy engine
    participant WF as Provision/deploy workflow
    participant DATA as Data services
    participant SEC as Identity / secret manager
    participant RUN as Runtime
    participant CAT as Catalog / observability

    Dev->>API: Request test deployment + profiles
    API->>POL: Validate actor, env, artifact, data, network
    alt Policy denied
      POL-->>API: Deny + reason
      API-->>Dev: Từ chối, hướng khắc phục
    else Authorized
      POL-->>API: Allow
      API->>WF: Start run + request ID
      API-->>Dev: Accepted + status link
      WF->>DATA: Provision isolated test DB + fixtures
      DATA-->>WF: Resource ID + readiness
      WF->>SEC: Bind restricted identity + secret references
      SEC-->>WF: Binding/permission status
      WF->>RUN: Deploy immutable artifact + test config
      RUN-->>WF: Observed revision + readiness
      WF->>CAT: Publish env/owner/config version/source
      WF-->>API: Ready or Failed with conditions
      API-->>Dev: Result + logs + support link
    end
~~~

**Accepted không đồng nghĩa Ready.** Cần xác minh data service dùng được, config schema phù hợp, workload identity có quyền đúng (không quá rộng), network policy được thực thi, artifact đúng revision và health check đạt mục tiêu.

### Ví dụ status từng điều kiện

~~~json
{
  "requestId": "deploy-req-217",
  "environmentId": "orders-pr-217",
  "status": "provisioning",
  "conditions": [
    {"type": "DataIsolated", "status": "True"},
    {"type": "ConfigValidated", "status": "True"},
    {"type": "WorkloadIdentityBound", "status": "True"},
    {"type": "SecretReferenceAccessible", "status": "Unknown"},
    {"type": "DeploymentReady", "status": "Unknown"}
  ],
  "lastUpdatedAt": "2026-12-01T09:45:00Z"
}
~~~

Giá trị là minh họa. Một controller không nên ghi lại **giá trị secret** khi xác minh khả năng truy cập; kiểm tra chỉ cần kết luận và mã lỗi phù hợp, không sao chép credential vào logs.

## 22. Cơ chế lỗi và khôi phục theo từng lớp

Tách lớp giúp chẩn đoán nhưng cũng tạo nhiều đường lỗi khác nhau:

| Triệu chứng | Nguyên nhân có thể | Phản ứng phù hợp |
| --- | --- | --- |
| Application không kết nối test DB | Connection config sai, IAM không khớp, network chặn, DB chưa Ready. | Xem config version, resource ID, denial logs; không chuyển sang prod DB. |
| Secret không đọc được | Scope sai, identity chưa bind, secret hết hạn hoặc provider lỗi. | Sửa mapping/quyền đúng contract, retry có giới hạn; không log secret. |
| Preprod gọi live payment | Config profile hoặc egress policy sai. | Chặn đường live, cô lập tác động, điều tra release và policy. |
| Staging deploy xanh nhưng dữ liệu test sai | Fixtures stale, migration không tương thích, business logic lỗi. | Xác minh data version/schema, test suite và ownership. |
| Rotation xong nhưng app vẫn dùng token cũ | Cached credentials, client connection pool, không reload. | Hỗ trợ dual-credential window nếu thích hợp, rollout/reconnect, verify revoke. |
| Policy deny một secret reference | User/workload không có quyền scope đó. | Trả reason code và đường xin quyền, không auto-elevate. |
| CI hiện plaintext token trong log | Runtime/build command hoặc tool phát lộ. | Thu hồi/rotate, giới hạn truy cập log, điều tra phạm vi và cải thiện prevention. |
| Cleanup environment nhưng secret vẫn tồn tại | Resource inventory/secret lifecycle không liên kết. | Revoke access, đối soát secret và resource IDs theo policy. |

### Không “khắc phục” bằng đường nguy hiểm

Nếu testing DB thiếu dữ liệu, đừng chuyển DB_HOST sang production. Nếu secret reference thất bại, đừng gửi mật khẩu qua chat. Nếu CI không có quyền, đừng gắn role admin để unblock tạm thời mà không theo quy trình ngoại lệ.

Một IDP tốt biến lỗi thành **trạng thái có nguyên nhân và đường xử lý**, không biến mỗi lỗi thành một vòng phối hợp bí mật với platform team.

## 23. Rotation, thu hồi và thay đổi credentials

Secrets có **vòng đời độc lập** với cả artifact và một lần deployment. Rotation là thay credential cũ bằng credential mới để hạn chế thời gian hữu ích khi bị lộ hoặc đáp ứng chính sách.

### Những giai đoạn nên quản lý

1. **Issue/provision:** tạo credential trong đúng environment và quyền tối thiểu.
2. **Distribute by identity:** workload được quyền đọc/nhận credential cần thiết.
3. **Activate:** ứng dụng bắt đầu sử dụng bản mới và kết nối thành công.
4. **Verify:** xác nhận các consumers đã chuyển, không còn phụ thuộc bản cũ.
5. **Revoke old:** thu hồi credentials cũ theo thời hạn/chiến lược phù hợp.
6. **Audit and monitor:** theo dõi lỗi xác thực, version đang dùng và cảnh báo bất thường.

~~~mermaid
flowchart LR
    ISSUE["Issue new secret / identity grant"]
    VALID["Validate scope + access"]
    DIST["Deploy/reload consuming workloads"]
    CHECK{"Consumers healthy với credential mới?"}
    REVOKE["Revoke old credential"]
    DONE["Audit + monitor"]
    HOLD["Mitigate, repair, controlled rollback if possible"]
    ISSUE --> VALID --> DIST --> CHECK
    CHECK -->|"Yes"| REVOKE --> DONE
    CHECK -->|"No"| HOLD
    HOLD -. "fix and reverify" .-> DIST
~~~

### Rotation không nhất thiết là thao tác nguyên tử

Với những nhà cung cấp cho phép **hai credential đồng thời**, có thể cấp bản mới, chuyển dần consumer rồi thu hồi bản cũ. Với một số credentials hoặc keys, có thể cần downtime hoặc chuyển theo phương án khác. **Không tự động thu hồi token cũ trước khi workload quan trọng có khả năng sử dụng token mới**, trừ trường hợp sự cố bảo mật buộc phải revoke khẩn cấp.

### Secret compromise là luồng riêng

Khi nghi secret bị lộ:

- Cô lập quyền truy cập, thu hồi/rotate theo mức độ ưu tiên.
- Xác minh workloads và integrations chịu ảnh hưởng.
- Kiểm tra logs/artifacts/CI outputs nơi secret có thể bị sao chép.
- Thực hiện incident process và giữ bằng chứng theo policy.
- Không coi thay biến môi trường là đủ nếu token cũ chưa bị revoke thực sự.

## 24. Dọn môi trường: xóa cả dữ liệu và quyền đúng hợp đồng

Preview/test environments thường có TTL. Xóa namespace mà quên database, backup, object storage, secrets và IAM grants vẫn để lại rủi ro.

### Resource graph tham khảo

~~~mermaid
flowchart TB
    ENV["orders-pr-217 environment"]
    NS["Workload / namespace"]
    DB["Dedicated synthetic DB"]
    BUCKET["Test object bucket"]
    ID["Workload identity / access grants"]
    SECRET["Test secret references"]
    DNS["Preview URL / ingress"]
    REPORT["Retained test report if authorized"]
    SHARED["Shared sandbox payment mock"]
    ENV -->|"owns/delete"| NS
    ENV -->|"owns/delete"| DB
    ENV -->|"owns/delete"| BUCKET
    ENV -->|"owns/revoke"| ID
    ENV -->|"owns/revoke reference"| SECRET
    ENV -->|"owns/remove"| DNS
    ENV -. "retention contract" .-> REPORT
    ENV -. "remove consumer binding only" .-> SHARED
~~~

### Cleanup cần làm gì?

1. Xác minh owner, môi trường, policy, lease generation và lý do xóa.
2. Ngừng ingress/side effects mới theo quy trình.
3. Dừng workloads/jobs phù hợp; bảo vệ dữ liệu/evidence cần giữ.
4. Revoke workload identity, grants, test credentials và access sessions liên quan.
5. Xóa dữ liệu test/DB/volumes/buckets/queues theo ownership và retention.
6. Xóa DNS, ingress, load balancer, compute và resource bindings.
7. Kiểm tra provider inventory: resource thực tế đã xóa hoặc được retained hợp lệ.
8. Đối soát quota, cost attribution và trạng thái catalog.

**Resource dùng chung** phải được xử lý theo quan hệ consumer, không bị xóa do một preview hết hạn. **Data retention** có thể yêu cầu giữ một phần bằng chứng dù compute đã dừng; record giữ lại cần có owner và thời hạn riêng.

### Retry và partial failure

Nếu cloud DB vẫn ở trạng thái Deleting sau khi namespace đã xóa, workflow phải ghi **Deleting/CleanupFailed/Reconciling** với resource IDs và retry an toàn. Không tự chuyển sang Deleted hoặc release quota chỉ vì một lệnh đã trả Accepted. Thao tác phải idempotent để webhook PR close lặp không xóa nhầm môi trường mới.

## 25. Quan sát và audit mà không tạo một kho bí mật mới

Logs, traces, metrics, crash dumps, snapshots và request samples thường vô tình trở thành **đường sao chép dữ liệu qua môi trường**. Ví dụ application ghi toàn bộ request body chứa thông tin khách hàng; telemetry pipeline gửi bản ghi ấy tới một nơi có quyền đọc rộng hơn database gốc.

### Các nguyên tắc telemetry

- **Không ghi credentials, authorization headers, tokens hoặc private keys.**
- Giới hạn hoặc loại bỏ fields chứa dữ liệu cá nhân/thanh toán; áp dụng redaction có kiểm thử.
- Kiểm soát metric labels/cardinality; không đưa ID bí mật hoặc thông tin nhạy cảm vào nhãn.
- Tách access controls theo team/environment/tenant tại logs và traces.
- Xác định retention và xóa theo data classification; không giữ vô hạn vì “để debug”.
- Khi dùng debug logging ở development, không tự động tăng quyền xem dữ liệu hoặc bật ở production.
- Dùng **request ID, environmentId, serviceId, deploymentRunId, configVersion và policyDecisionId** để liên kết sự kiện mà không cần lưu plaintext secrets.
- Đối với audit, ghi actor/action/result/source/time và resource reference đủ cho điều tra.

### Catalog nên hiển thị điều gì?

Service catalog có thể cung cấp links đến:

- Owner, repository, service/environment metadata.
- Deployment artifact, config version và policy evaluation.
- Resource IDs, secret references (ở mức được phép) và owner.
- Health/alerts, logs và runbooks với kiểm quyền nguồn.

Catalog không nên trở thành một kho lưu **secret values**, toàn bộ logs hay dữ liệu khách hàng. Bản tóm tắt phải có provenance/freshness để không tạo nguồn sự thật cạnh tranh.

## 26. Kiểm thử tự động ranh giới giữa các môi trường

Một policy viết trong tài liệu chưa đủ. Cần **positive tests** (truy cập đúng được phép) và **negative tests** (truy cập sai bị từ chối), có kết quả và bằng chứng.

| Test | Điều kiện mong muốn |
| --- | --- |
| Test workload kết nối synthetic DB đúng environment. | **Allow** theo đúng identity. |
| Test workload thử dùng production DB endpoint. | **Deny**, cả IAM và network theo profile. |
| Workload ở team A đọc secret team B. | **Deny**, audit rõ đối tượng và nguyên nhân. |
| PR build chưa tin cậy truy vấn cloud production token. | **Không có credential/privilege** đó. |
| Preview gửi payment/email live ngoài sandbox. | **Bị chặn** và có cảnh báo nếu có hành vi đáng ngờ. |
| Config version sai schema hoặc sử dụng endpoint live ở testing. | **Từ chối trước deploy** hoặc tại admission. |
| Rotation credential test. | Workload chuyển bản mới và bản cũ thực sự bị revoke. |
| Xóa preview. | DB, bucket, IAM, secret bindings, DNS và quota được đối soát. |
| Có backup/retained evidence hợp lệ. | Không bị xóa sai, có owner/retention rõ. |
| Monitoring hoặc secret provider tạm thời mất kết nối. | Hiển thị Unknown/Unavailable/Failed phù hợp; không “đạt” giả. |
| Build artifact dùng cùng digest ở preprod và prod. | Truy vết được digest; config/secret references khác đúng chính sách. |

### Một kịch bản kiểm thử tích hợp

1. Tạo orders-pr-217 bằng self-service API với dataProfile synthetic.
2. Ghi lại identity và resource bindings; xác nhận workload đọc được test DB.
3. Thử đọc prod secret bằng identity test; xác nhận bị từ chối.
4. Thử kết nối prod DB/live payment endpoint; xác nhận bị chặn theo policy.
5. Deploy artifact cùng digest với config version khác được cho phép; xác nhận observed config đúng.
6. Rotate test credential; xác nhận ứng dụng reconnect và bản cũ không còn sử dụng được.
7. Đóng PR hoặc hết TTL; xác nhận cleanup không còn DB/test secrets/rights ngoài inventory được cho phép.

Khi kiểm thử thất bại, không dùng credential production thật trong bài test để chứng minh boundary; có thể sử dụng **canary/test-only target** do security/platform thiết kế để đo permission denial an toàn.

## 27. Quản lý sự khác biệt và giảm configuration drift

Ranh giới không thể duy trì nếu mỗi nhóm sửa trực tiếp resources/config mà không có cách phát hiện. Có ít nhất bốn loại drift:

| Drift | Ví dụ | Cách phát hiện |
| --- | --- | --- |
| **Configuration drift** | Production có timeout khác declared profile. | Config source vs runtime observed values/hash. |
| **Identity/permission drift** | Test workload bị cấp thêm quyền prod ngoài policy. | IAM/policy assessment và access graph. |
| **Data drift** | Testing DB chứa dữ liệu có nguồn production ngoài điều kiện. | Dataset lineage, classification và kiểm tra dữ liệu theo policy. |
| **Secret lifecycle drift** | Credential cũ chưa revoke hoặc secret tham chiếu sai environment. | Secret manager inventory, version/access audit. |
| **Network drift** | Egress testing được mở ra live endpoint. | Policy evaluation và negative connectivity tests. |
| **Resource/cleanup drift** | Resource còn sau TTL hoặc mất owner mapping. | Environment registry ↔ cloud inventory reconciliation. |

Reconciliation không nên **tự xóa hoặc sửa mù quáng** những tài nguyên có dữ liệu quan trọng. Với thay đổi phá hủy hoặc có nguy cơ ảnh hưởng khách hàng, cần policy và quyền ra quyết định phù hợp, bản kế hoạch thay đổi và đường khôi phục.

### Bản đồ nguồn có thẩm quyền

- **Config desired:** repository/config service được tổ chức chỉ định.
- **Secrets values/versions:** secret manager hoặc provider có thẩm quyền.
- **IAM actual permissions:** IAM provider và policy evaluator.
- **Data/resource existence:** cloud/database/storage provider, IaC/state reconciler trong phạm vi.
- **Deployment observed state:** runtime/deployment controller.
- **Catalog display:** điểm tổng hợp/điều hướng, kèm source/time.

Phân nguồn theo **từng thuộc tính**, không giả định một hệ thống giữ mọi sự thật.

## 28. Đo trải nghiệm developer và hiệu quả guardrails

Mục tiêu không chỉ đạt checklist bảo mật; developer cần cấp môi trường và triển khai **nhanh, dễ hiểu, dễ sửa lỗi và đúng quyền**.

| Chỉ số | Định nghĩa gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Time to usable environment** | Từ request hợp lệ tới khi DB, config và identity Ready. | Flow của developer và provisioning. |
| **Self-service completion rate** | Tỷ lệ yêu cầu được phép hoàn tất không cần thao tác thủ công ngoài contract. | Tự chủ thay vì chuyển ticket. |
| **Config validation failure rate** | Tỷ lệ deploy bị chặn bởi schema/profile/endpoint rule, phân loại nguyên nhân. | Chất lượng template và hướng dẫn. |
| **Secret access failure rate** | Denied hợp lệ vs lỗi cấp/bind credentials. | Phân biệt an toàn với sự cố hệ thống. |
| **Cross-environment access violations** | Số vi phạm IAM/network/data có xác minh. | Phát hiện rủi ro, phải điều tra cụ thể. |
| **Identity least-privilege coverage** | Tỷ lệ workloads dùng scope phù hợp theo assessment. | Giảm quyền thừa; không đo bằng số role tạo. |
| **Secret rotation effectiveness** | Tỷ lệ rotation hoàn tất, bản cũ revoke đúng hạn và consumers healthy. | Vòng đời credential thực tế. |
| **Data provenance coverage** | Tỷ lệ datasets có owner, classification, source và retention metadata. | Tránh datasets không rõ nguồn. |
| **Config drift detection/repair time** | Thời gian phát hiện và giải quyết drift theo mức rủi ro. | Độ tin cậy triển khai. |
| **Ephemeral cleanup completeness** | Tỷ lệ environments dọn đủ dữ liệu, quyền và tài nguyên. | Bảo vệ chi phí và bề mặt tấn công. |
| **Developer satisfaction** | Mức dễ dùng profiles, hiểu error messages, thời gian hỗ trợ. | Kết hợp telemetry và khảo sát. |

### Không đọc sai số liệu

Số lần **policy deny** tăng có thể do rules được cưỡng chế tốt hơn hoặc do golden path khó dùng hơn. Nên phân nhóm **valid denials, misconfiguration, policy false positives và lỗi backend**. Không “tối ưu” bằng cách bỏ policy chặn nguy hiểm để có tỷ lệ deploy xanh.

Tương tự, một service có ít secrets được lưu không tự chứng minh an toàn: vấn đề là **identity scope, rotation, visibility và khả năng truy cập thực tế**.

## 29. Lộ trình triển khai IDP theo mức độ rủi ro

Để xây tính năng tự phục vụ an toàn, nên chọn một hành trình tiêu biểu thay vì thiết kế lại mọi dịch vụ cùng lúc.

### Giai đoạn 1 — Khám phá hiện trạng

Chọn một service thường tạo dev/test environments. Ghi lại:

- Các nguồn dữ liệu và từng hệ thống bên ngoài nó gọi.
- Config và secret đang được lưu ở đâu; ai có quyền xem/sửa.
- Các đường network giữa dev/test/preprod/prod.
- Quyền hiện tại của CI build/deploy và workload identities.
- Các sự cố cấu hình nhầm, mất quyền, secret leak và dữ liệu test bị bỏ quên.

### Giai đoạn 2 — Thiết kế một golden path có ranh giới rõ

Chọn một profile testing với **synthetic data**, **sandbox-only integrations**, **workload identity hạn chế**, **secret references** và config schema. Công bố input/output contract, owner, TTL, quota, errors và support.

### Giai đoạn 3 — Thêm các điểm enforcement

Tích hợp IAM, data/resource provisioner, network policy, secret manager và CI/CD. Chạy negative tests trước khi mở self-service cho nhiều team. Với CI mã PR chưa tin cậy, không đưa vào trusted provisioning credential context.

### Giai đoạn 4 — Dùng thử, đo và sửa

Developer tự tạo/triển khai preview, reset fixtures, quan sát logs, xử lý denied/missing secret và xóa môi trường. Đo time to usable, lỗi, mức độ phải hỏi platform và control violations.

### Giai đoạn 5 — Mở rộng có kiểm soát

Thêm preprod/production profiles, managed data services và vùng thực thi mới theo rủi ro. Quản lý template/config versions, rotation, drift, incident response và policy exceptions có audit. Không mở thêm khả năng nhanh hơn năng lực hỗ trợ và xác minh.

~~~mermaid
flowchart LR
    A["Inventory data, config, secrets, identities"]
    B["Define environment profiles and owners"]
    C["Implement IAM, network, data and secret guardrails"]
    D["Golden path + API + CI/CD"]
    E["Negative tests + failure recovery"]
    F["Pilot developer journey"]
    G["Metrics, feedback, drift reconciliation"]
    A --> B --> C --> D --> E --> F --> G
    G -. "improve profiles" .-> B
~~~

## 30. Những sai lầm phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Dùng một database cho mọi môi trường.** | Test có thể sửa dữ liệu thật; migration gây lỗi chéo. | Data isolation theo environment/tenant, quyền và policy. |
| **Copy nguyên production database vào staging.** | Rò rỉ dữ liệu, compliance và retention không rõ. | Synthetic data hoặc production-derived dataset được đánh giá và xử lý an toàn. |
| **Dùng cùng password/API key ở dev và prod.** | Lộ secret dev dẫn tới ảnh hưởng production. | Identity/credential riêng, scope tối thiểu, rotation. |
| **Lưu secrets trong Git hoặc Docker image.** | Lộ qua repository, image layers, artifacts. | Secret manager/runtime injection, scan và bảo vệ state/logs. |
| **Đưa prod secrets vào CI từ fork PR.** | Code chưa tin cậy đọc được quyền cao. | Isolated untrusted build, không inject secrets/privileged tokens. |
| **Coi config flag là ranh giới bảo mật.** | Code có thể vẫn gọi live endpoint. | Egress/IAM controls và negative tests. |
| **Rebuild image cho từng môi trường để đổi URL.** | Bản production không còn artifact đã test. | Promote immutable digest và config ngoài artifact. |
| **Không có precedence/version cho config.** | Khó biết giá trị nào thắng và ai sửa. | Schema, profile, source/version và audit. |
| **Secret manager nhưng cấp quyền đọc quá rộng.** | Workload có thể đọc secret khác môi trường. | Scoped identities, access policies và verification. |
| **Log toàn bộ environment variables.** | Có thể phát lộ credentials hoặc topology. | Redaction và không truyền secrets vào diagnostics. |
| **Cho dev quyền đổi IAM/NetworkPolicy để “test nhanh”.** | Tự phá ranh giới và khó audit. | Policy-controlled exceptions, profiles hỗ trợ. |
| **Coi preprod parity là copy mọi thứ production.** | Lộ dữ liệu và bí mật thật, chi phí tăng. | Parity có mục tiêu, dữ liệu/identity tách. |
| **Chỉ xóa namespace khi PR đóng.** | DB, bucket, secret, identity và backups còn. | Resource graph, TTL, cleanup verification. |
| **Chỉ kiểm thử đường truy cập được phép.** | Không phát hiện cross-environment access. | Positive + negative tests thường xuyên. |
| **Catalog tự lưu secrets hoặc health thủ công.** | Tạo kho nhạy cảm/nguồn sự thật cạnh tranh. | References, source/time, quyền và freshness. |
| **Mỗi lỗi đều sửa bằng admin token.** | Tăng blast radius, che lỗi thiết kế. | Error contracts, least privilege, runbook và exception có hạn. |

## 31. Bài tập tình huống: orders-api bị lẫn ba loại thông tin

Một công ty có sáu nhóm backend. **orders-api** được deploy ở development, testing, preproduction và production. Hiện trạng:

- Cùng một file cấu hình chứa DB_HOST, DB_PASSWORD, PAYMENT_API_URL, FEATURE_NEW_CHECKOUT và logging level.
- Development và testing dùng tài khoản cloud chung với production; một test runner được quyền truy cập secrets của cả ba môi trường.
- Mỗi lần deploy, CI build lại image để thay endpoint; đôi khi dependency version khác.
- Preproduction dùng bản sao production database đã che tên nhưng vẫn còn timestamp, số tiền và mã địa lý rất chi tiết.
- Integration test gửi event vào queue dùng chung; consumer production nhận một số events thử nghiệm.
- Một PR từ fork có thể sửa build script và CI vẫn inject token có quyền ghi repository.
- Khi preview hết hạn, Kubernetes namespace bị xóa nhưng bucket, DB snapshot và workload identity vẫn tồn tại.
- Một developer khắc phục lỗi secret access bằng cách cấp wildcard read cho test workload; các bài kiểm tra lại đều xanh.

### Nhiệm vụ

1. **Phân loại:** xác định dữ liệu, non-secret configuration, secret values, identity và network access trong danh sách hiện trạng.
2. **Threat model:** nêu tối thiểu năm con đường mà test có thể ảnh hưởng hoặc lộ thông tin production.
3. **Thiết kế môi trường:** vẽ service/environment/deployment/resource bindings, tách logical environment ID khỏi cloud account/cluster.
4. **Data strategy:** thay việc copy database production bằng synthetic dataset hoặc quy trình production-derived data được kiểm soát; nêu rủi ro tái nhận dạng.
5. **External side effects:** tách queue, payment endpoint và email/SMS; xác minh test không có đường tới live.
6. **Config:** đề xuất base + environment profiles, schema validation, versioning và thứ tự override.
7. **Artifact promotion:** giải thích vì sao build một lần, promote cùng digest giúp giảm sai khác; những kiểm chứng environment-specific vẫn cần làm.
8. **Secrets:** thiết kế secret references, workload identities, rotation và revoke cho từng môi trường.
9. **CI security:** sửa workflow chạy fork PR để mã chưa tin cậy không nhận privileged tokens, không dùng chung trusted controller.
10. **API contract:** xây request cấp database/config/secret bindings có policy, trạng thái và reason codes rõ.
11. **Negative tests:** nêu các kiểm thử bảo đảm team test không đọc prod secrets, prod DB hoặc queue production.
12. **Cleanup:** mô tả cách thu hồi resource, IAM, snapshots và kiểm chứng trước release quota.
13. **Đo kết quả:** chọn KPI cho self-service lead time, secret access failures, isolation violations, configuration drift và cleanup completeness.

### Một hướng giải đáp

Tạo environment profiles có data/identity/network boundaries rõ, dùng synthetic dataset và sandbox integrations, phân phối config có version theo môi trường, và dùng cùng artifact digest qua các giai đoạn. Backend/secret manager cấp workload identities scope theo service/environment; CI chạy mã PR chưa tin cậy không có token đặc quyền. Policy chặn cross-environment resource/secret references; negative tests chứng minh ranh giới thực thi. Cleanup controller đối soát database, bucket, identity, DNS, snapshot và retention thay vì chỉ xóa namespace.

**Điểm đánh giá quan trọng:** lời giải phải phân biệt **thứ được khai báo**, **thứ thực tế có quyền truy cập**, **thứ được quan sát ở runtime** và **ai có thẩm quyền ra quyết định**. Đưa tên dev/test/prod vào YAML không tự chứng minh cách ly an toàn.

## 32. Checklist triển khai

### Dữ liệu và phụ thuộc

- [ ] Mỗi environment có service ID, owner, data classification và nguồn dữ liệu rõ.
- [ ] Development/testing ưu tiên synthetic data và deterministic fixtures có version.
- [ ] Production-derived datasets phải qua phân loại, giảm thiểu và kiểm soát phù hợp.
- [ ] Không mặc định test được kết nối DB, queue, payment hoặc email live.
- [ ] Data retention, backups và cleanup được định nghĩa riêng với compute lifetime.

### Cấu hình và artifact

- [ ] Non-secret config tách khỏi secrets và immutable artifact.
- [ ] Config schema, precedence, version và nguồn có thẩm quyền được công bố.
- [ ] Môi trường dùng profile/overrides được hỗ trợ, có policy cho khóa không thể override.
- [ ] Artifact digest được truy vết từ build/test tới deploy; không rebuild tùy ý để đổi config.
- [ ] Desired và observed deployment/config state có thể đối chiếu.

### Bí mật, quyền và network

- [ ] Secrets được quản lý qua reference/identity, không đưa plaintext vào Git, image, logs hay catalog.
- [ ] Human, build, provision và workload identities tách đúng vai trò.
- [ ] Không đưa production credentials vào untrusted PR builds hoặc preview workloads.
- [ ] IAM, network, tenant và resource scopes được cưỡng chế bởi backend/provider.
- [ ] Rotation/revocation được kiểm thử cả tác động lên consumers.
- [ ] Có negative tests kiểm chứng truy cập sai môi trường bị từ chối.

### Vận hành và DX

- [ ] API/golden path có trạng thái, điều kiện Ready, lỗi và kênh hỗ trợ.
- [ ] Catalog chỉ liên kết metadata, references và evidence theo quyền.
- [ ] Logs/traces/metrics được xử lý dữ liệu nhạy cảm và retention phù hợp.
- [ ] Ephemeral cleanup bao gồm dữ liệu, secrets, IAM, cloud resources và quota.
- [ ] Có owner, runbook, drift reconciliation và đo trải nghiệm developer.

## 33. Ghi nhớ

- **Tách môi trường là tách quyền và luồng dữ liệu thực**, không chỉ tạo bốn tên namespace hoặc đổi biến ENV.
- **Dữ liệu, cấu hình và secrets là ba lớp khác nhau**. Dữ liệu thuộc domain và chính sách lưu giữ; config điều chỉnh hành vi; secrets mang quyền truy cập và cần quản lý theo vòng đời.
- **Dùng chung mã và immutable artifact**, nhưng **không mặc định dùng chung dữ liệu, credentials, workload identity hay external side effects** giữa development, testing, preproduction và production.
- **Synthetic fixtures có version** thường là điểm khởi đầu tốt cho test; production-derived data cần phân loại, giảm thiểu, xử lý an toàn, đánh giá tái nhận dạng và retention.
- **Config profiles có schema và version** giúp phát hành tái lập. Business flags không thay thế guardrails về IAM hoặc network.
- **Secrets nên đi qua secret manager/workload identity**, với least privilege, rotation, revoke, audit và không đưa plaintext vào Git/CI/image/logs.
- **Mã PR chưa tin cậy phải tách khỏi trusted provisioning context**; không dùng privileged cloud tokens để build/test các đóng góp chưa review.
- **Không chỉ thử đường được phép; phải thử đường bị cấm** như test workload truy cập prod DB, prod secret hoặc live payment.
- **Vòng đời môi trường bao gồm cleanup dữ liệu và quyền**; xóa namespace không tự giải phóng database, backups, IAM và chi phí.
- **IDP là sản phẩm nội bộ:** contract, golden paths, service catalog, guardrails, telemetry và hỗ trợ cần làm cho hành trình an toàn trở nên dễ dùng và đo được.

**Câu hỏi tự ôn tập:** Nếu cùng một artifact của orders-api được triển khai vào testing và production, nhưng testing cần dữ liệu giả, payment sandbox và secret ngắn hạn còn production dùng dữ liệu thật và payment live, hãy mô tả **cách định nghĩa config profiles, cấp identity/secrets, kiểm chứng network/data isolation, promote artifact, rotation và cleanup**. Làm thế nào để chứng minh testing **không thể** truy cập tài nguyên production, thay vì chỉ tin rằng cấu hình ứng dụng đã chọn đúng endpoint?
