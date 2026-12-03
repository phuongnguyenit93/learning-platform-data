# Version hóa policy

## 1. Vì sao policy phải tiến hóa có kiểm soát?

Trong hệ thống có nhiều dịch vụ, **policy** là tập quy tắc quyết định một hành động có được phép hay không, điều kiện bảo vệ nào phải áp dụng, hoặc một tài nguyên được xử lý như thế nào. Policy có thể quy định quyền đọc hóa đơn, thời gian sống của phiên, mức độ truy cập dữ liệu, quy tắc kết nối mạng hoặc yêu cầu mã hóa. Dù được viết thành mã, YAML, JSON hay cấu hình quản trị, một thay đổi nhỏ của policy có thể tác động tới hàng triệu quyết định.

Ví dụ, ứng dụng quản lý hóa đơn có quy tắc:

> Người dùng được đọc hóa đơn nếu thuộc đúng tenant và có quyền **invoice:read** với hóa đơn đó.

Một lần sửa policy vô tình thay phép **AND** thành **OR** sẽ cho phép người dùng đọc hóa đơn của tenant khác nếu họ có một trong hai điều kiện. Hệ thống vẫn có thể trả HTTP 200, latency không đổi và CPU ổn định. Đây là lỗi **toàn vẹn của quyết định phân quyền**, không nhất thiết biểu hiện thành lỗi hạ tầng.

**Version hóa policy** là việc quản lý có hệ thống các phiên bản quy tắc, lược đồ đầu vào, bộ thực thi, quá trình phê duyệt, triển khai và lịch sử quyết định. Mục tiêu là biết chính xác **quy tắc nào đang được áp dụng, ai thay đổi, vì sao thay đổi, hệ thống nào đang chạy phiên bản nào và cách khôi phục an toàn khi có vấn đề**.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, chủ đề này gắn với:

- **Đặc quyền tối thiểu:** thay đổi policy không được âm thầm mở rộng quyền vượt nhu cầu đã phê duyệt.
- **Mặc định an toàn:** phiên bản thiếu, không hợp lệ hoặc chưa được tin cậy không được tự động dẫn tới quyết định cho phép.
- **Phòng vệ chiều sâu:** bảo vệ cả quy trình viết, kiểm thử, ký, phân phối và thực thi policy.
- **Xử lý lỗi theo hướng bảo vệ:** khi không xác minh được policy hoặc thiếu dữ liệu đầu vào, cơ chế xử lý phải có trạng thái an toàn đã định nghĩa.
- **Ranh giới tin cậy:** policy di chuyển từ kho mã, CI/CD, registry đến điểm thực thi; mỗi ranh giới đều cần kiểm tra tính xác thực và quyền hạn.
- **Giảm bề mặt tấn công:** giảm quyền chỉnh policy, số đường phân phối và số trường hợp ngoại lệ khó kiểm soát.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt phiên bản nội dung policy, schema, runtime và cấu hình triển khai.
2. Thiết kế một **policy artifact bất biến** với định danh, checksum, nguồn gốc và bằng chứng phê duyệt.
3. Tổ chức quy trình đề xuất, kiểm thử, phê duyệt, phát hành và thu hồi thay đổi policy.
4. Đánh giá tương thích giữa policy và các dịch vụ tiêu thụ; xử lý trạng thái thiếu phiên bản theo hướng an toàn.
5. Xây dựng rollout, canary, shadow evaluation, rollback và emergency override có giới hạn.
6. Ghi lại chính xác phiên bản tạo ra mỗi quyết định quan trọng để điều tra và kiểm toán.

## 2. Policy version là phiên bản của cái gì?

Một **quyết định thực tế** không chỉ phụ thuộc nội dung một file policy. Nó thường phụ thuộc thêm lược đồ dữ liệu, quyền của chủ thể, thuộc tính tài nguyên, ngữ cảnh yêu cầu và phiên bản bộ thực thi.

~~~text
Decision = Evaluate(
    policy artifact + policy engine,
    subject attributes + resource attributes + request context
)
~~~

Ví dụ cùng rule "cho phép khi thuộc tenant":

- Input schema v1 đặt trường ở `user.tenant`, còn v2 dùng `subject.tenant_id`.
- Engine v1 coi trường bị thiếu là chuỗi rỗng, engine v2 coi là lỗi.
- Dịch vụ A đã dùng policy mới, nhưng dịch vụ B vẫn cache policy cũ.
- Kho thuộc tính quyền đã thay đổi `invoice:read` thành `billing.invoice.read`.

Do đó, chỉ ghi `policy_version=3` là chưa đủ cho khả năng tái hiện. Phải xác định **mỗi lớp phiên bản** và mối quan hệ giữa chúng.

| Lớp | Ý nghĩa | Ví dụ | Nếu thay đổi thiếu kiểm soát |
| --- | --- | --- | --- |
| Policy source revision | Phiên bản nội dung quy tắc trong kho mã | Commit `f19c...` | Quyền được cấp hoặc từ chối khác trước |
| Policy artifact digest | Dấu vân tay byte của gói chính xác được phát hành | `sha256:...` | Không chắc runtime dùng đúng bản đã duyệt |
| Policy interface/schema | Cấu trúc input/output được policy tiêu thụ | `schema_version: 2` | Trường thiếu, sai tên hoặc hiểu sai kiểu |
| Policy engine/runtime | Phiên bản và ngữ nghĩa evaluator | `engine: 1.8.2` | Cùng nguồn nhưng diễn giải khác |
| Policy bundle/release | Nhóm policy phát hành đồng bộ | `release: 2026-12-03.2` | Các rule phụ thuộc không đồng nhất |
| Deployment assignment | Môi trường/nhóm máy đang dùng release nào | Production canary 5% | Canary và stable đánh giá khác nhau |
| Attribute snapshot/version | Trạng thái dữ liệu danh tính, quyền và resource | `entitlement_epoch: 42` | Không tái dựng được căn cứ quyết định |

**Version là định danh, không phải chứng cứ tin cậy.** Kẻ tấn công có thể đặt tên file `policy-v100-approved.json`. Cần kiểm tra nguồn phát hành, quyền ký, checksum hoặc chữ ký theo mô hình tin cậy của hệ thống.

### 2.1. Tên thân thiện và định danh bất biến

Nên phân biệt:

- **Logical ID:** tên ổn định của chính sách, ví dụ `billing.invoice.read`.
- **Revision:** nhãn con người đọc được, ví dụ `2026.12.03-r2` hoặc `v2.4.1`.
- **Content digest:** hash của đúng bytes trong artifact, dùng để phân biệt hai gói có thể trùng nhãn.
- **Release ID:** nhóm nhiều policy và schema đã được kiểm thử cùng nhau.
- **Channel:** `candidate`, `stable`, `canary`; channel là con trỏ có thể thay đổi, còn artifact phải bất biến.

Ví dụ: `billing.invoice.read@2.4.1` có thể là nhãn tiện dụng, nhưng hệ thống runtime nên nhận chính xác **artifact digest** đã được ký/phê duyệt và kiểm tra xem digest đó được phép chạy trong môi trường hiện tại hay không.

Không thay bytes của bản `2.4.1` sau khi phát hành. Nếu phải sửa một ký tự, hãy tạo artifact mới với digest mới và thông tin phát hành mới; nếu không, các hệ thống cache và bản ghi audit sẽ trở nên không đáng tin.

## 3. Thiết kế một policy artifact có thể kiểm chứng

Một policy artifact tốt gồm nội dung quy tắc và metadata tối thiểu cần cho việc đánh giá, phân phối, tương thích và quản trị.

Ví dụ manifest YAML **mang tính minh họa, không phải định dạng chuẩn của một sản phẩm cụ thể**:

~~~yaml
policy_id: billing.invoice.read
revision: "2.4.1"
bundle_id: billing-authz-2026-12-03-r2
schema_version: 2
decision_contract_version: 1
engine:
  name: policy-evaluator
  supported_range: ">=1.8 <2.0"
security_defaults:
  missing_input: deny
  invalid_artifact: deny
  evaluator_error: deny
owner_team: identity-platform
review:
  change_request: "SEC-4281"
  security_approved: true
metadata:
  purpose: "Phân quyền đọc hóa đơn"
  change_type: "permission-restricting"
  test_suite_ref: "billing-authz-tests/2026-12-03"
~~~

Các trường `security_approved: true` và `test_suite_ref` **không tự chứng minh** đã được phê duyệt hoặc kiểm thử. Trong triển khai thật, pipeline phải liên kết chúng với hệ thống danh tính, lịch sử review, kết quả kiểm tra và chứng thực phát hành từ nguồn đáng tin.

Một gói phát hành thường có:

~~~text
policy-bundle/
  manifest.yaml          # logical ID, schema, engine, owner
  policies/              # rule được đóng gói theo mục đích
  schema/                # input, decision-output contracts
  test-results/          # bằng chứng chạy test và kiểm tra diff
  provenance/            # nguồn build và xác nhận phát hành
  signatures/            # chữ ký/bằng chứng xác thực ở cấp artifact
~~~

**Lưu ý về checksum:** muốn kiểm tra nội dung policy thực sự được thực thi, phải hash các bytes của **payload đóng gói** theo một quy ước rõ ràng. Không tính hash cho một manifest rồi cho phép runtime tải phần rule bất kỳ từ URL không kiểm soát. Chữ ký xác thực cần bao phủ đúng tập bytes và metadata ràng buộc được gói.

### 3.1. Chính sách bất biến và provenance

Chuỗi tin cậy mong muốn:

~~~text
Approved source change
         |
         v
Reproducible / traceable build
         |
         v
Immutable bundle + digest
         |
         v
Authorized signing / attestation
         |
         v
Registry with access control
         |
         v
Runtime verifies origin + digest + compatibility
         |
         v
Policy decision with policy digest in audit
~~~

Nhóm giữ khóa ký hoặc quyền phát hành phải khác với quyền tùy ý thay nội dung runtime. Không để mọi developer hoặc dịch vụ ứng dụng có quyền cập nhật policy production. Cần ghi ai tạo thay đổi, ai review, ai phê duyệt, workflow nào phát hành và ai thay đổi con trỏ channel.

### 3.2. Semantic versioning và giới hạn của nó

Có thể dùng semantic versioning để quản lý mức độ thay đổi, nhưng ý nghĩa **major/minor/patch** phải được tổ chức quy định rõ.

Ví dụ một quy ước khả dĩ:

| Loại đổi | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Breaking input schema** | Bỏ `subject.tenant_id` hoặc đổi kiểu của nó | Cần tăng major schema, kiểm tra mọi consumer |
| **Thay đổi mở rộng quyền** | Role mới được đọc hóa đơn ngoài tập cũ | Review bảo mật bắt buộc, dù chỉ đổi “một dòng” |
| **Thay đổi thu hẹp quyền** | Giới hạn read cho tenant đang hoạt động | Thường an toàn hơn về confidentiality nhưng có thể gây lỗi nghiệp vụ |
| **Bản sửa không đổi ngữ nghĩa** | Chú thích, định dạng, cải thiện hiệu năng đã kiểm chứng | Vẫn tạo artifact mới và chạy test hồi quy |
| **Engine upgrade** | Thay evaluator hoặc thư viện biểu thức | Cần test lại ngữ nghĩa, kể cả policy source không đổi |

**Không suy severity của một thay đổi từ tên `patch` hay `minor`.** Một thay đổi có vẻ nhỏ trong điều kiện boolean có thể mở rộng toàn bộ phạm vi truy cập. Hệ thống review nên phân loại độc lập: `permission-expanding`, `permission-restricting`, `schema-breaking`, `operational-only`, `unknown`.

## 4. Xác định bất biến bảo mật trước khi phát triển policy

Nếu không có tiêu chí đúng/sai, diff policy chỉ cho biết dòng nào khác, không cho biết quyền nào đã thay đổi. Mỗi policy cần một hoặc vài **bất biến** đủ cụ thể để kiểm thử.

Ví dụ cho `billing.invoice.read`:

1. Một chủ thể thuộc tenant A không được đọc hóa đơn của tenant B chỉ vì biết ID.
2. Chỉ chủ thể có quyền đọc được xác minh tại thời điểm đánh giá mới có thể đọc.
3. Quyền đọc không suy ra quyền sửa hoặc xuất dữ liệu.
4. Thiếu tenant, scope hoặc tình trạng xác thực phải dẫn tới **deny**.
5. Quyền hỗ trợ khẩn cấp nếu được cho phép phải có phạm vi, thời hạn và audit riêng.

Mô hình yêu cầu và quyết định:

~~~text
request:
  subject: {id, tenant_id, permissions, assurance}
  resource: {id, tenant_id, classification, state}
  action: "invoice.read"
  context: {environment, request_time, channel}

decision:
  effect: "allow" | "deny"
  reason_code: known_enum
  policy_id: stable_id
  policy_digest: immutable_digest
  evaluation_id: unique_ref
~~~

Các giá trị `subject` và `resource` phải đến từ nguồn phù hợp: token/danh tính đã xác thực, kho dữ liệu có kiểm tra tenant hoặc dịch vụ thuộc tính đáng tin. Không được dùng `subject.tenant_id` hay `permissions` do client tự khai làm căn cứ cấp quyền.

### 4.1. Đánh giá theo nguyên tắc mặc định an toàn

Ví dụ TypeScript mô phỏng một phần chính sách; chương trình đầy đủ cần có xác thực, truy xuất thuộc tính và kiểm soát race condition ở tầng thực thi:

~~~typescript
type Subject = {
  id: string;
  tenantId: string;
  permissions: ReadonlySet<string>;
};

type Invoice = {
  id: string;
  tenantId: string;
  state: "active" | "archived";
};

type Decision = {
  effect: "allow" | "deny";
  reason: string;
};

function canReadInvoice(
  subject: Subject | null,
  invoice: Invoice | null
): Decision {
  if (!subject || !invoice) {
    return { effect: "deny", reason: "MISSING_TRUSTED_INPUT" };
  }

  if (!subject.tenantId || !invoice.tenantId) {
    return { effect: "deny", reason: "INVALID_TENANT_CONTEXT" };
  }

  if (subject.tenantId !== invoice.tenantId) {
    return { effect: "deny", reason: "CROSS_TENANT_ACCESS" };
  }

  if (!subject.permissions.has("invoice:read")) {
    return { effect: "deny", reason: "INSUFFICIENT_PRIVILEGE" };
  }

  if (invoice.state !== "active") {
    return { effect: "deny", reason: "INVALID_RESOURCE_STATE" };
  }

  return { effect: "allow", reason: "REQUIREMENTS_MET" };
}
~~~

Đoạn code minh họa semantics của một policy, không mô tả cách triển khai mọi hệ thống. Điểm cần kiểm chứng khi version hóa là phiên bản mới **không vô tình bỏ mất** những điều kiện bất biến. Một rule có nhiều tầng không tự an toàn nếu các nhánh ngoại lệ cho phép bypass.

## 5. Quy trình thay đổi policy từ đề xuất đến phê duyệt

Policy-as-code đưa các quy tắc vào luồng kiểm soát thay đổi như mã nguồn: phiên bản hóa, review, kiểm thử, build artifact và triển khai qua pipeline. Nếu policy được sửa qua giao diện quản trị, vẫn cần phiên bản bất biến, nhật ký thay đổi và xác minh tương đương.

~~~text
Propose -> Classify impact -> Peer/Security review
   |                                  |
   v                                  v
Tests and semantic diff <---- Rework / reject
   |
   v
Build + sign + publish candidate
   |
   v
Shadow evaluation -> Canary -> Stable
   |
   v
Observe -> Accept or contain/rollback
~~~

Một change request nên mô tả:

- **Vấn đề cần giải quyết:** business case, lỗ hổng hoặc yêu cầu vận hành; không chỉ ghi “update rule”.
- **Policy và scope bị tác động:** ID, actions, resource types, tenants, endpoints, environments, trusted inputs.
- **Phạm vi quyền thay đổi:** nhóm nào **mới được allow**, nhóm nào **mới bị deny**, các exception thay đổi thế nào.
- **Bất biến và mô hình đe dọa:** tấn công nào vẫn phải bị chặn sau thay đổi.
- **Tương thích:** phiên bản schema, engine, consumer, dữ liệu thuộc tính và khả năng cache.
- **Đường triển khai:** thứ tự cập nhật, canary, điều kiện dừng, rollback hoặc chuyển sang deny an toàn.
- **Bằng chứng:** test, kết quả diff, reviewer, owner và người phê duyệt.

### 5.1. Phân quyền trong quy trình thay đổi

| Vai trò | Trách nhiệm | Quyền cần giới hạn |
| --- | --- | --- |
| Policy author | Đề xuất và viết test | Không tự phát hành thẳng vào production |
| Domain owner | Xác nhận yêu cầu nghiệp vụ và quyền dự kiến | Không bỏ qua kiểm tra bảo mật |
| Security reviewer | Kiểm tra trust boundary và mở rộng quyền | Không là người duy nhất tạo và tự phê duyệt cùng thay đổi nhạy cảm |
| CI/CD identity | Build, chạy test, đóng gói | Quyền phát hành chỉ trong pipeline được kiểm soát |
| Release controller | Gán artifact tới môi trường/nhóm máy | Không được sửa bytes artifact đã ký |
| Policy runtime | Chỉ đọc đúng gói được phép và đánh giá yêu cầu | Không có quyền sửa policy registry hoặc cấp quyền phát hành |

Tùy tổ chức, một người có thể kiêm nhiều vai trò, nhưng thay đổi làm rộng quyền với hệ thống nhạy cảm nên có cơ chế review độc lập và bằng chứng truy vết.

### 5.2. Quy định cho thay đổi khẩn cấp

Sự cố production có thể yêu cầu chặn quyền ngay, chẳng hạn tạm thời **deny** một endpoint bị lạm dụng. Quy trình khẩn cấp có thể giảm thời gian chờ nhưng vẫn cần:

1. Chỉ định người chịu trách nhiệm và mục tiêu bảo vệ cụ thể.
2. Ghi lý do, thay đổi dự kiến, vùng ảnh hưởng và thời hạn.
3. Sử dụng kênh quản lý phiên bản được xác thực; không sửa tay một file không có provenance.
4. Thử tối thiểu các bất biến bảo mật cốt lõi và chuẩn bị khả năng khôi phục.
5. Theo dõi hậu quả, thực hiện review sau sự cố và thu hồi exception đúng hạn.

**Break-glass** không nên trở thành cơ chế “allow all” lâu dài. Nếu hệ thống bắt buộc có quyền khẩn cấp, nó cần phạm vi quyền hẹp, danh tính riêng, thời hạn tự hết, giám sát, audit và bước phê duyệt phù hợp.

## 6. Phân phối policy qua trust boundary

Policy thường được viết ở repository, build trong CI/CD, đặt ở registry, truyền tới điểm thực thi và được cache tại node. Đây là **chuỗi cung ứng quyết định bảo mật**: nếu kẻ tấn công thay thế policy ở bất kỳ khâu nào, chúng có thể chuyển `deny` thành `allow` mà không cần xâm nhập ứng dụng.

~~~text
   [Git / change review]
             |
             v
      [Trusted builder]
       tests + digest
             |
             v
    [Signing / Release]
             |
             v
      [Artifact registry] -----> [Release controller]
             |                           |
             +---------------------------+
                         |
                 authenticated fetch
                         v
              [Policy decision point]
                verify before activate
                         |
                         v
              [Policy enforcement point]
                         |
                         v
                    Resource
~~~

Các điểm bảo vệ:

1. **Xác thực nguồn và kênh:** runtime chỉ lấy artifact từ nguồn và channel được quản trị.
2. **Kiểm tra chữ ký/digest:** xác nhận artifact nhận đúng bytes được phát hành; có cơ chế quản lý tin cậy của khóa ký, thay khóa và thu hồi.
3. **Kiểm tra tương thích:** schema, engine, dependency và các feature bắt buộc đã được hỗ trợ.
4. **Kiểm tra phạm vi:** policy được phép áp dụng cho đúng tenant/service/environment; không nhầm candidate của staging vào production.
5. **Kích hoạt nguyên tử:** download, xác minh và compile hoàn chỉnh trước khi thay tập policy đang dùng; không để runtime nhìn thấy nửa bundle.
6. **Audit:** ghi version/digest đã nhận, đã kích hoạt, nguồn phát hành, lý do từ chối và trạng thái rollout.
7. **Chống hạ cấp trái phép:** node không chấp nhận bản cũ chỉ vì registry hoặc endpoint trả về bản cũ, trừ khi release controller đã phê duyệt chuyển phiên bản.

**TLS bảo vệ kênh truyền**, nhưng nếu nguồn phát hành bị chiếm quyền hoặc kẻ tấn công điều khiển registry, chỉ TLS không đủ. Bằng chứng provenance và các khóa tin cậy giúp giảm rủi ro; cần thiết kế cách phát hiện khóa bị lộ và thu hồi bản đã ký bị lỗi.

### 6.1. Không lấy “mới nhất” trong đường ra quyết định

Mỗi request không nên tự hỏi registry “policy mới nhất là gì?” rồi dùng kết quả tùy thời điểm. Điều đó dễ dẫn đến:

- hai request liên tiếp chạy hai bộ quy tắc khác nhau mà không được ghi lại;
- registry lỗi làm luồng cấp quyền lỗi dây chuyền;
- kẻ tấn công ép node dùng một bản cũ hoặc khác phạm vi;
- không thể tái hiện quyết định từ audit.

Một mô hình dễ kiểm soát hơn là release controller chỉ định **digest bất biến**, runtime xác minh rồi **ghim** bản đó cho một lần đánh giá. Khi cập nhật, chuyển phiên bản qua thao tác rõ ràng và ghi mốc kích hoạt.

## 7. Tương thích giữa schema, evaluator và policy

“Policy cùng tên” chưa chắc tương thích. Một bản policy mới có thể yêu cầu trường mới, thay ngữ nghĩa `role` hoặc dùng operator mà engine cũ không hiểu.

### 7.1. Ma trận tương thích

| Thành phần | Trạng thái | Quyết định triển khai |
| --- | --- | --- |
| Client/PEP cũ, policy nhận cả schema v1 và v2 | Có adapter được kiểm thử | Cho phép chuyển tiếp có thời hạn và đo số request theo schema |
| Client/PEP cũ, policy chỉ nhận schema v2 | Không tương thích | Không phát hành policy v2 đến node cũ |
| Engine cũ thiếu toán tử mới | Không đánh giá được | Chặn kích hoạt hoặc nâng engine trước |
| Attribute service chưa cung cấp trường bắt buộc | Input thiếu | Không tự mặc định trường theo hướng cho phép; chuẩn bị dữ liệu trước |
| Một policy cần hai rule mới đồng thời | Bundle phụ thuộc | Phát hành nguyên tử cả nhóm hoặc thiết kế tương thích tạm |
| Consumer dùng cached entitlement có hiệu lực dài | Dữ liệu quyền có thể cũ | Giới hạn TTL, invalidation và xác định yêu cầu về tính nhất quán |

### 7.2. Expand–migrate–contract

Với thay đổi schema có nhiều service:

1. **Expand:** thêm hỗ trợ trường mới ở producer và engine nhưng vẫn chấp nhận input cũ trong phạm vi an toàn đã xác định.
2. **Migrate:** cập nhật từng consumer để gửi và xác minh trường mới; đo mức sử dụng schema v1/v2.
3. **Contract:** sau khi không còn consumer cũ, bỏ tương thích, cập nhật policy và xóa đường xử lý lỗi thời.

Ví dụ `tenant` được đổi thành `tenant_id`. Không nên viết:

~~~text
tenant_value = input.tenant_id OR input.tenant OR "public"
~~~

Vì trường mặc định `"public"` có thể làm sai phân tách tenant. Cách an toàn hơn là adapter đã được kiểm thử **chuyển đổi trường từ nguồn tin cậy**, từ chối trường mâu thuẫn và từ chối nếu không có giá trị có thể xác thực.

### 7.3. Khi nào dùng được nhiều phiên bản đồng thời?

Trong hệ phân tán, rolling deployment có thể khiến v1 và v2 tồn tại cùng lúc. Đây là trạng thái có chủ đích, cần:

- Giới hạn thời gian chuyển đổi và ghi rõ nhóm máy/tenant đang chạy mỗi bản.
- Cùng bảo vệ các bất biến bắt buộc, kể cả khi business logic thay đổi.
- Phân phối phiên bản gắn với capability của evaluator.
- Không để một lối truy cập yếu hơn tồn tại chỉ vì node cũ chưa nâng cấp.
- Định nghĩa khi nào bắt buộc **đồng bộ chặt** (ví dụ thu hồi quyền truy cập khẩn cấp).

**Chấp nhận nhiều phiên bản không có nghĩa chấp nhận nhiều mức bảo vệ.** Nếu v1 cho phép hành động mà v2 vừa thu hồi để xử lý sự cố, tiếp tục phục vụ v1 có thể duy trì lỗ hổng.

## 8. Rollout policy có kiểm soát

Triển khai policy nên được coi là thay đổi hành vi bảo mật, dù không phát hành ứng dụng mới. Quy trình cần đo **tập quyết định thay đổi** và **tác động đến nghiệp vụ**.

### 8.1. Shadow evaluation

Trong giai đoạn shadow, runtime đánh giá **candidate policy** trên một tập input thực tế hoặc dữ liệu thử nghiệm phù hợp, nhưng **không dùng kết quả shadow để cấp quyền**. Policy stable vẫn quyết định.

~~~text
             Request + trusted attributes
                         |
                 +-------+-------+
                 |               |
                 v               v
           Stable policy    Candidate policy
                 |               |
                 v               v
         Decision enforced  Shadow decision only
                 |               |
                 +-------+-------+
                         |
                  Compare outcomes
                         |
           Review newly-allowed / denied
~~~

Khi so sánh, phân thành các nhóm:

| Stable | Candidate | Ý nghĩa |
| --- | --- | --- |
| deny | deny | Giữ nguyên từ chối |
| allow | allow | Giữ nguyên cho phép |
| deny | allow | **Mở rộng quyền**; phải giải thích từng nhóm |
| allow | deny | **Thu hẹp quyền**; cần kiểm tra tác động nghiệp vụ |
| error | bất kỳ | Vấn đề schema/evaluator/telemetry, không được tự suy là thành công |

Shadow evaluation **không được phát sinh tác dụng phụ**: không ghi dữ liệu nghiệp vụ, không gửi lệnh hay thực thi tác vụ thật. Dữ liệu shadow phải tuân thủ giới hạn thu thập, quyền riêng tư, retention và phân quyền điều tra.

### 8.2. Canary release

Sau khi vượt kiểm tra shadow và các test bắt buộc, đưa candidate đến một nhóm máy, tenant thử nghiệm hoặc luồng đã chọn.

Một kế hoạch giả định:

~~~text
0% production (preflight)
       |
       v
5% canary -> kiểm tra quyết định và error budget
       |
       v
25% rollout -> đối chiếu tiêu chí an toàn
       |
       v
100% stable -> theo dõi hậu triển khai
~~~

Các tỷ lệ chỉ để minh họa; **không áp canary xác suất cho một thay đổi vá lỗ hổng đòi hỏi thu hồi quyền tức thời** nếu phần traffic còn lại tiếp tục bị khai thác. Khi cần chặn ngay, có thể sử dụng cơ chế deny khẩn cấp ở điểm thực thi với phạm vi phù hợp, sau đó đồng bộ policy chính thức.

Các **điều kiện dừng** nên gồm:

- Có request vượt trust boundary được **allow trái chính sách**.
- Số lượng `deny -> allow` không nằm trong danh sách thay đổi được phê duyệt.
- Tỷ lệ lỗi evaluator, thiếu dữ liệu hoặc lệch schema tăng đáng kể.
- Không xác nhận được provenance/digest trên một nhóm runtime.
- Quy tắc nghiệp vụ trọng yếu bị từ chối với phạm vi không mong muốn.
- Audit thiếu policy digest hoặc không còn đủ chứng cứ giải thích quyết định.

Không tăng rollout chỉ vì HTTP 5xx không đổi; một policy bị lỗi có thể tạo **HTTP 200 nhưng sai phân quyền**.

### 8.3. Gắn trách nhiệm rollout với bản phát hành

Mỗi rollout cần một record chứa `release_id`, `artifact_digest`, `owner`, `approved_by`, `start_time`, `target_population`, `current_stage`, `stop_conditions`, `rollback_plan`. Chỉ một nguồn điều phối được phép thay đổi gán release, có audit cho mỗi lần chuyển trạng thái.

## 9. Rollback, thu hồi và giới hạn của việc quay lại bản cũ

Rollback policy là đổi runtime từ artifact đang dùng sang **một artifact khác đã được phê duyệt**. Nó không thể thu hồi dữ liệu đã bị lộ, hoàn tác giao dịch đã thực hiện hoặc xóa quyền mà hệ thống khác đã cache.

Có ba tình huống cần phân biệt:

| Tình huống | Hành động có thể phù hợp | Điều phải kiểm tra |
| --- | --- | --- |
| Candidate làm từ chối quá rộng | Quay về bản trước nếu bản đó vẫn an toàn | Quyền được cho phép bởi bản cũ có còn hợp lệ không? |
| Candidate gây **allow trái phép** | Chặn đường truy cập, kích hoạt deny guardrail, cô lập và điều tra | Rollback có chặn được mọi đường/phiên bản đang hoạt động không? |
| Bản cũ có lỗ hổng đã biết | Không rollback về bản dễ bị khai thác | Cần bản sửa mới hoặc cấu hình deny khẩn cấp |

### 9.1. Rollback an toàn là một release mới có chủ đích

Ngay cả khi quay về bytes của `v2.4.0`, lệnh rollback nên có **sự kiện phát hành riêng** gồm lý do, phạm vi, người phê duyệt và mốc thời gian. Runtime cần kiểm tra được đây là quyết định hạ cấp **được ủy quyền**, không phải phản hồi registry cũ bị phát lại.

Điều này đặc biệt quan trọng với chính sách quyền và khóa: sau khi đã thu hồi một quyền hoặc một chứng chỉ bị lộ, rollback vô điều kiện có thể mở lại đường truy cập.

### 9.2. Cache và revocation

Một policy mới có hiệu lực ở trung tâm chưa chắc đã được mọi node áp dụng:

~~~text
Central policy v4  -- published at T0
    |       |       |
 Node A   Node B   Node C
   v4       v3       v3 (offline)
~~~

Cần định nghĩa rõ **độ trễ cập nhật tối đa**, TTL cache, điều kiện dùng bản cũ và yêu cầu nhất quán cho từng nhóm quyết định. Với quyền nhạy cảm, phương án có thể gồm:

- Policy epoch/authorization version tăng khi thu hồi, được kiểm tra ở đường thực thi.
- Cache ngắn hạn hoặc invalidation có xác nhận; giám sát số node chưa nhận bản mới.
- Không dùng quyết định `allow` đã cache nếu không còn đáp ứng điều kiện hiệu lực.
- Chuyển về deny hoặc chặn giao dịch nhạy cảm khi không xác minh được chính sách đang có hiệu lực.
- Kiểm tra quyền ở nơi thực thi, không chỉ tại bước tạo token đầu tiên.

**Stale-but-signed không có nghĩa còn được phép sử dụng.** Một artifact có chữ ký hợp lệ nhưng đã bị thu hồi vẫn phải bị từ chối theo trạng thái release/revocation. Cần thiết kế cách đưa thông tin thu hồi đến node bị phân vùng mạng; nếu không thể bảo đảm cập nhật tức thời, phải chấp nhận và quản lý rõ khoảng rủi ro hoặc ngừng cho phép các thao tác nhạy cảm.

### 9.3. Không nhầm rollback với khôi phục an toàn

Sau khi rollback:

1. Xác nhận tất cả điểm thực thi dùng phiên bản cho phép.
2. Kiểm tra những quyết định bất thường trong khoảng thời gian phiên bản lỗi hoạt động.
3. Thu hồi session/token/quyền đã cấp ngoài ý muốn nếu có và theo khả năng hệ thống.
4. Bảo toàn log quyết định và bằng chứng phục vụ điều tra.
5. Kiểm tra trạng thái dữ liệu và khắc phục hậu quả theo quy trình incident.
6. Chỉ đóng incident khi tiêu chí khôi phục và xử lý ảnh hưởng đã được xác nhận.

## 10. Kiểm thử policy như một hợp đồng bảo mật

Unit test kiểm tra từng rule là cần thiết nhưng chưa đủ. Version hóa có giá trị khi mỗi release có **bộ bằng chứng về ngữ nghĩa** của thay đổi.

### 10.1. Ma trận ca kiểm thử

Ví dụ cho `billing.invoice.read`:

| Trường hợp | Subject | Resource | Kết quả mong muốn |
| --- | --- | --- | --- |
| Người hợp lệ | Đã xác thực, đúng tenant, có `invoice:read` | Hóa đơn active, cùng tenant | Allow |
| Thiếu quyền | Đúng tenant nhưng không có scope | Hóa đơn active | Deny |
| Vượt tenant | Có quyền đọc ở tenant A | Hóa đơn tenant B | Deny |
| Thiếu tenant | Không có tenant đáng tin | Hóa đơn active | Deny |
| Input sai kiểu | `permissions` không phải tập quyền hợp lệ | Hóa đơn active | Deny/error được ánh xạ deny |
| Hóa đơn archived | Đúng tenant, có scope | Hóa đơn archived | Deny theo ví dụ policy này |
| Engine lỗi | Không compile/đánh giá được | Bất kỳ | Deny và phát tín hiệu vận hành |
| Cache quyền cũ | Scope vừa bị thu hồi | Hóa đơn active | Không tiếp tục allow sau giới hạn thu hồi đã quy định |

Trong hệ thống thực, `archived` có thể cho phép truy cập theo quyền khác; bảng minh họa một **chính sách cụ thể** chứ không phải quy tắc chung cho mọi hóa đơn.

### 10.2. Kiểm thử tính chất (property-based tests)

Thay vì chỉ thử một vài user ID cố định, kiểm thử bất biến trên nhiều bộ dữ liệu:

~~~text
For every subject s and resource r:
    if s.tenant_id != r.tenant_id:
        evaluate(invoice.read, s, r).effect == deny

For every request x:
    if required_trusted_attribute_missing(x):
        evaluate(invoice.read, x).effect == deny

For every decision d:
    d.policy_digest exists
    d.effect is one of allow | deny
~~~

Các tính chất trên là **mục tiêu kiểm thử**, không đảm bảo ngôn ngữ policy cụ thể có cú pháp tương tự. Ngoài property-based tests, nên có **negative tests**, test dữ liệu sai kiểu, fuzzing an toàn trên input, kiểm thử boundary và test cả phiên bản engine dự kiến triển khai.

### 10.3. Semantic diff thay vì chỉ text diff

Text diff có thể cho thấy:

~~~diff
- return subject.tenant_id == resource.tenant_id
-     && hasPermission(subject, "invoice:read");
+ return subject.tenant_id == resource.tenant_id
+     || hasPermission(subject, "invoice:read");
~~~

Hai ký tự `&&` và `||` khác nhau nhưng tạo ra thay đổi quyền rất lớn. Semantic diff cần thống kê **đầu vào nào đổi từ deny sang allow** và **đầu vào nào đổi từ allow sang deny** trên bộ test đại diện, đồng thời đối chiếu các bất biến bắt buộc.

Không chỉ dựa vào tập traffic lịch sử: trường hợp tấn công hiếm có thể chưa từng xuất hiện. Sử dụng test ma trận, property-based và threat modeling để bổ sung những đầu vào đối kháng.

### 10.4. Test compatibility và quá trình triển khai

Đừng chỉ test một phiên bản policy trong bộ nhớ:

- Kiểm tra artifact được ký và xác minh giống runtime production.
- Thử compile trên mọi phiên bản engine đang hỗ trợ.
- Thử schema v1/v2, các trường thiếu/mâu thuẫn và tình huống dữ liệu tới muộn.
- Thử đồng thời hai nhóm node sử dụng hai release trong giai đoạn canary.
- Mô phỏng registry lỗi, download không đầy đủ, chữ ký sai, artifact bị thu hồi.
- Mô phỏng rollback khi release cũ không còn được phép sử dụng.
- Thử cache expiry, policy refresh, node offline và sự kiện thu hồi quyền.

## 11. Quan sát quyết định và truy vết phiên bản

Khi có incident, câu hỏi thường là: **“Vì sao lúc 10:15 API lại cho phép request này?”** Không thể trả lời nếu chỉ biết hệ thống “đang có policy v4” ở thời điểm điều tra; policy có thể đã đổi kể từ lúc yêu cầu được xử lý.

Với mỗi quyết định quan trọng, log tối thiểu nên có:

| Nhóm | Trường minh họa | Ý nghĩa |
| --- | --- | --- |
| Định danh quyết định | `decision_id`, `trace_id`, `timestamp` | Tìm đúng lần đánh giá |
| Policy | `policy_id`, `policy_digest`, `bundle_id` | Xác định bản chính xác đã dùng |
| Thực thi | `engine_version`, `schema_version` | Tái hiện ngữ nghĩa |
| Phạm vi | `service`, `environment`, `boundary_id` | Xác định trust boundary |
| Kết quả | `effect`, `reason_code`, `evaluation_status` | Hiểu vì sao allow/deny/error |
| Ngữ cảnh kiểm toán | Tham chiếu đã bảo vệ đến subject/resource hoặc snapshot phù hợp | Hỗ trợ điều tra theo quyền |
| Release | `deployment_id`, `rollout_stage` | Đối chiếu thời điểm thay đổi |

Ví dụ bản ghi JSON đã tối giản:

~~~json
{
  "decision_id": "dec-7d2f",
  "trace_id": "tr-85cf",
  "timestamp": "2026-12-03T10:15:24Z",
  "policy_id": "billing.invoice.read",
  "policy_digest": "sha256:EXAMPLE_REPLACE_WITH_REAL_DIGEST",
  "bundle_id": "billing-authz-2026-12-03-r2",
  "engine_version": "1.8.2",
  "schema_version": 2,
  "service": "invoice-api",
  "environment": "production",
  "boundary_id": "invoice-api-to-invoice-store",
  "effect": "deny",
  "reason_code": "CROSS_TENANT_ACCESS",
  "evaluation_status": "success",
  "rollout_stage": "canary"
}
~~~

Các ID và digest là giá trị minh họa. Không đưa token, email, địa chỉ, toàn bộ request, thông tin bí mật hoặc thuộc tính nhạy cảm vào log mặc định. Cần cơ chế truy vấn chứng cứ có kiểm soát truy cập, retention rõ ràng và khả năng đối chiếu đúng snapshot thuộc tính nếu điều tra yêu cầu.

### 11.1. Các metric để phát hiện phát hành lỗi

- Tỷ lệ `allow`, `deny`, `error` theo policy ID và rollout stage.
- Số trường hợp `deny -> allow` và `allow -> deny` khi so candidate với stable.
- Tỷ lệ compile/verify thất bại; tải gói không thành công.
- Thời gian đánh giá và tỷ lệ timeout của evaluator.
- Số runtime chưa nhận policy hiện hành; phân bố version theo môi trường.
- Tuổi của cache policy, số lượng dùng artifact đã bị thu hồi.
- Số lần rollback/override, thời gian tồn tại của exception và số request bị ảnh hưởng.

Không dùng `subject_id`, `resource_id`, token hay trace ID làm **metric label**: chúng có cardinality cao và có thể lộ thông tin. Những định danh chi tiết nên nằm ở hệ thống truy vấn log có quyền hạn và thời gian lưu phù hợp.

### 11.2. Alert theo rủi ro thực

| Tín hiệu | Cách phân loại ban đầu | Bước xử lý đầu tiên |
| --- | --- | --- |
| Đã xác nhận một `allow` vượt tenant | Sự cố security có thể nghiêm trọng | Chặn/giới hạn đường truy cập, bảo toàn chứng cứ, điều tra |
| Bundle không xác minh được chữ ký | Rủi ro supply chain/policy integrity | Không kích hoạt gói; điều tra registry và đường phát hành |
| Runtime không nhận bản thu hồi đúng hạn | Rủi ro duy trì quyền lỗi thời | Xác định nhóm node, áp guardrail và cơ chế nhất quán |
| Candidate tăng `deny` ngoài dự kiến | Có thể là suy giảm khả dụng/nghiệp vụ | Dừng rollout, đối chiếu semantic diff và điều kiện nghiệp vụ |
| Audit thiếu digest dù API trả lời bình thường | Thiếu chứng cứ truy vết | Sửa instrumentation và đánh giá phạm vi bị mù |

Mức độ P0/P1/P2 cụ thể phải dựa trên **mức tác động, độ lan rộng và chính sách phân loại incident** của tổ chức. Không kết luận nghiêm trọng từ một biểu đồ thiếu ngữ cảnh hoặc hạ severity vì HTTP 5xx chưa tăng.

## 12. Tình huống xuyên suốt: đổi quyền đọc hóa đơn theo tenant

### 12.1. Bối cảnh

Một nền tảng SaaS nhiều tenant đang dùng:

~~~text
Policy v1:
ALLOW if subject has invoice:read
DENY otherwise
~~~

Thiết kế này thiếu kiểm tra quan hệ **subject.tenant_id == resource.tenant_id**. Nhóm Security quyết định phát hành policy v2 bổ sung ranh giới tenant. Hệ thống gồm API Gateway, Invoice Service, một policy decision point (PDP) và kho dữ liệu nhiều tenant.

### 12.2. Phân tích thay đổi

| Bước | Câu hỏi | Kết quả kỳ vọng |
| --- | --- | --- |
| Xác định bất biến | User có quyền `invoice:read` ở tenant A có đọc invoice B không? | Không |
| Contract | PDP có nhận được tenant từ nguồn tin cậy không? | Có, được kiểm tra từ principal và resource store |
| Semantic diff | v1 allow, v2 deny với nhóm nào? | Chủ yếu các request vượt tenant hoặc thiếu context |
| Runtime compatibility | Các node có hiểu schema mới không? | Được chứng minh bằng test và đo deployment |
| Tác động nghiệp vụ | Hỗ trợ khách hàng dùng quyền xuyên tenant hợp pháp thế nào? | Quyền được thiết kế riêng, được audit và không dùng bypass chung |
| Rollout | Có thể để node v1 tiếp tục cho phép vượt tenant không? | Không khi nguy cơ đang hiện hữu |
| Audit | Mỗi quyết định có policy digest không? | Có, đủ đối chiếu sau triển khai |

### 12.3. Kế hoạch giảm rủi ro

1. **Bảo vệ ngay:** nếu có bằng chứng v1 đang bị khai thác, chặn truy cập vượt tenant tại điểm thực thi hoặc guardrail trung tâm; không chờ một canary kéo dài.
2. **Chuẩn hóa đầu vào:** định danh subject/tenant qua nguồn xác thực; tải tenant của invoice từ kho dữ liệu đúng quyền; từ chối khi thiếu hoặc mâu thuẫn.
3. **Viết v2:** điều kiện tenant **AND** quyền `invoice:read`; mặc định deny cho input thiếu và evaluator lỗi.
4. **Chạy test bất biến:** trường hợp hợp lệ, thiếu quyền, vượt tenant, đối tượng sai tenant, schema cũ và engine khác nhau.
5. **Đóng gói ký phát hành:** bundle v2 có digest, review, changelog và release record.
6. **Triển khai theo yêu cầu an toàn:** nếu phải thu hồi quyền tức thời, bảo đảm mọi điểm thực thi có guardrail hoặc dừng đường yếu; sau đó cập nhật từng node theo chiến lược an toàn.
7. **Xác minh:** kiểm tra phân bố version, không còn quyết định allow trái tenant, không phát sinh từ chối sai diện rộng.
8. **Hậu kiểm:** rà soát lịch sử request v1, bảo toàn chứng cứ, xử lý tác động dữ liệu và đóng những đường tương thích cũ.

### 12.4. Một tình huống rollback khó

Sau khi triển khai v2, một số tài khoản hỗ trợ mất khả năng xem hóa đơn cần xử lý. Rollback toàn bộ về v1 sẽ mở lại lỗi vượt tenant. Cách tiếp cận phù hợp là **thiết kế quyền hỗ trợ riêng**: gắn ticket hỗ trợ, danh tính nhân viên, phạm vi tenant cụ thể, thời hạn và audit; release policy v3 sau kiểm thử.

Trường hợp này minh họa vì sao **khôi phục dịch vụ không được làm mất bất biến bảo mật**. Đích của rollback không luôn là bản có số phiên bản nhỏ hơn; đôi khi cần một bản sửa mới hoặc phương án hạn chế chức năng tạm thời.

## 13. Lỗi thiết kế phổ biến

| Lỗi | Hệ quả | Cải thiện |
| --- | --- | --- |
| Sửa trực tiếp bản `stable` mà không tạo artifact mới | Audit không thể tái hiện, cache không đồng nhất | Artifact bất biến, release ID và digest |
| Dùng nhãn `latest` khi ra quyết định | Cùng request có thể chạy với policy khác nhau | Pin artifact đã được xác minh cho từng lượt đánh giá |
| SemVer `patch` được mặc định an toàn | Một thay đổi boolean có thể mở rộng quyền mạnh | Review semantic diff và bất biến |
| Không version hóa schema hoặc engine | Runtime hiểu sai input hoặc rule | Compatibility contract và test liên phiên bản |
| Thiếu input thì coi là thuộc tenant mặc định | Có thể vượt ranh giới quyền | Deny, phân loại lỗi và cảnh báo |
| Registry lỗi thì chuyển sang `allow all` | Mất kiểm soát trong lúc sự cố | Fail closed cho hành động nhạy cảm, phương án availability riêng |
| Canary chỉ xem CPU/HTTP 5xx | Allow trái phép không bị phát hiện | Theo dõi quyết định và semantic diff |
| Ký manifest nhưng tải rule không kiểm chứng | Thay thế payload sau phát hành | Xác thực đầy đủ payload và metadata liên quan |
| Rollback tự động về bất kỳ phiên bản cũ | Khôi phục lỗ hổng đã bị chặn | Kiểm tra danh sách bản được phép và mốc thu hồi |
| Cache `allow` dài hạn không invalidation | Quyền bị thu hồi vẫn có hiệu lực | Chính sách TTL/epoch và giới hạn độ trễ thu hồi |
| Audit chỉ ghi `policy=v2` | Không xác định được bytes thật | Ghi digest, engine và schema |
| Giữ ngoại lệ emergency vô thời hạn | Bypass trở thành hành vi thường trực | Quyền hẹp, TTL, owner, review và audit |

## 14. Quy trình kiểm chứng trước khi phát hành

### 14.1. Checklist kỹ thuật

- [ ] Mỗi policy có logical ID, owner, mục đích và các hành động/tài nguyên liên quan.
- [ ] Bất biến về phân quyền, tenant và trust boundary được mô tả thành test.
- [ ] Thay đổi mở rộng/thu hẹp quyền được phân tích độc lập với số phiên bản.
- [ ] Schema và engine version tương thích với toàn bộ consumer được định phát hành.
- [ ] Artifact bất biến; digest và nguồn phát hành được xác thực tại runtime.
- [ ] Có review độc lập cho thay đổi quyền nhạy cảm; có log phê duyệt và build.
- [ ] Có test negative, boundary, input thiếu/sai, lỗi evaluator và compatibility.
- [ ] Có báo cáo `deny -> allow`, `allow -> deny` và đánh giá tác động.
- [ ] Chiến lược canary/shadow không làm duy trì lỗ hổng đã biết.
- [ ] Đã xác định cách xử lý node cũ, cache, revocation và phân vùng mạng.
- [ ] Có rollback/release mới với điều kiện an toàn rõ ràng.
- [ ] Audit quyết định chứa policy digest, engine/schema và correlation ID phù hợp.
- [ ] Alert có owner, runbook và điều kiện dừng rollout.
- [ ] Dữ liệu trong log, trace và test được giảm thiểu theo mục đích điều tra.

### 14.2. Định nghĩa hoàn thành

Một thay đổi policy chỉ nên được coi là **đã triển khai an toàn** khi:

1. Tất cả điểm thực thi trong phạm vi chạy artifact được phê duyệt hoặc một bản khác **còn được phép** theo kế hoạch chuyển đổi.
2. Không còn đường được biết là cho phép vượt bất biến bắt buộc.
3. Các quyết định mới có thể truy vết về digest và phiên bản engine/schema.
4. Tác động nghiệp vụ và bảo mật nằm trong ngưỡng chấp nhận đã thống nhất.
5. Các exception, guardrail tạm và phiên bản cũ có owner, thời hạn xử lý rõ ràng.

## 15. Bài tập thực hành

### Bài tập A — Thiết kế artifact version hóa

Một nhóm đang dùng policy `document.export`. Hiện file `policy.json` nằm trong kho dùng chung; mỗi node tải URL `/policy/latest` khi khởi động. Một số node có thể giữ bản cũ trong nhiều ngày.

Hãy thiết kế:

1. Logical ID, revision, digest, schema version và engine compatibility.
2. Artifact registry và cơ chế xác minh nguồn phát hành.
3. Release controller cho canary/stable.
4. Cơ chế phát hiện node chạy bản quá cũ và cách xử lý thao tác nhạy cảm.
5. Audit fields để tái hiện lý do allow/deny.

**Tiêu chí đạt:** không còn sửa bytes cùng một revision, không dùng `latest` không kiểm soát ở đường ra quyết định, có cách từ chối artifact sai chữ ký hoặc đã thu hồi.

### Bài tập B — Phân tích semantic diff

Cho hai rule giả định:

~~~text
v1:
ALLOW if owner == subject
     AND tenant_of_document == tenant_of_subject

v2:
ALLOW if owner == subject
     OR subject_has_role("reviewer")
~~~

Hãy lập bảng các trường hợp sau: owner cùng tenant, owner khác tenant, reviewer cùng tenant và reviewer khác tenant. Xác định những đầu vào chuyển từ **deny -> allow**, bất biến bị mất và cách viết lại rule để có vai trò reviewer mà vẫn bảo vệ phân tách tenant.

*Gợi ý:* kiểm tra tenant ở điều kiện bắt buộc bên ngoài nhánh role:

~~~text
ALLOW if same_tenant
     AND (is_owner OR has_approved_reviewer_scope)
DENY otherwise
~~~

### Bài tập C — Tình huống rollback

Production phát hành v3 để từ chối truy cập token đã hết hạn. Sau triển khai, một ứng dụng cũ lỗi do token không được refresh đúng cách. v2 vẫn cho phép token đã hết hạn trong một số trường hợp.

Trả lời:

- Có nên rollback về v2 ngay để khôi phục chức năng không? Vì sao?
- Có thể chặn token hết hạn tại gateway và tạm sửa dịch vụ refresh như thế nào?
- Làm sao xác nhận mọi điểm thực thi đều đang dùng rule an toàn?
- Các thông tin nào phải lưu trong record phát hành và incident?
- Điều kiện nào cho phép dừng guardrail tạm mà không mở lại lỗi?

### Bài tập D — Viết chính sách chuyển tiếp

Một hệ thống cần đổi `subject.tenant` (v1) sang `subject.tenant_id` (v2), đồng thời nâng engine. Hãy đề xuất bảng compatibility giữa app, schema và engine; quy tắc xử lý input thiếu hoặc mâu thuẫn; thứ tự rollout; test; và thời điểm xóa adapter v1.

**Gợi ý tự kiểm:** không đặt giá trị tenant mặc định để allow; adapter chỉ đọc thuộc tính từ nguồn đã xác minh; engine thiếu tính năng phải từ chối kích hoạt; log phải ghi version thật đã thực thi.

## 16. Tổng kết

Version hóa policy cho phép hệ thống **thay đổi quy tắc mà vẫn biết chính xác hành vi nào đã được phê duyệt và đang có hiệu lực**. Để làm được điều đó, cần phối hợp artifact bất biến, schema và engine compatibility, kiểm thử bất biến, review quyền, ký/phân phối đáng tin, rollout có quan sát, thu hồi và rollback an toàn.

Một thay đổi policy chỉ thật sự an toàn khi trả lời được ba câu hỏi: **Phiên bản nào tạo ra quyết định? Vì sao quyết định khác trước? Nếu phiên bản đó sai, hệ thống sẽ chặn tác động và khôi phục như thế nào mà vẫn giữ ranh giới tin cậy?**
