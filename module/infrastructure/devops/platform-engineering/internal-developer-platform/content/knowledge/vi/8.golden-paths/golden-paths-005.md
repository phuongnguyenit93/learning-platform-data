# Xác định mức tùy biến mà vẫn giữ cam kết hỗ trợ của nền tảng

## Mục tiêu bài học

Trong học phần **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta thiết kế **Internal Developer Platform (IDP)** như một sản phẩm nội bộ để lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai và vận hành qua những **lộ trình chuẩn (golden paths)**. Sản phẩm này kết nối service catalog, template, self-service API, chính sách bảo vệ, khả năng vận hành và cách đo trải nghiệm nhà phát triển.

Một câu hỏi quyết định mức độ thành công của golden path là: **Đội phát triển được thay đổi những gì mà đội nền tảng vẫn có thể cam kết chất lượng, vận hành và hỗ trợ?**

Khóa chặt mọi quyết định sẽ khiến các nhóm tìm đường vòng. Cho phép sửa mọi thứ mà không giới hạn sẽ làm template, pipeline, runtime và hỗ trợ biến thành nhiều cấu hình không thể kiểm chứng. Thiết kế đúng là **cho phép tùy biến có chủ đích, với hợp đồng và ranh giới trách nhiệm minh bạch**.

Sau bài học, bạn có thể:

1. Phân biệt chuẩn mặc định, tham số tùy biến được hỗ trợ, điểm mở rộng, ngoại lệ và cấu hình ngoài phạm vi hỗ trợ.
2. Xây một **support contract** nêu năng lực, phạm vi hỗ trợ, trách nhiệm, SLO/SLA nội bộ khi có, phiên bản và cách xử lý sự cố.
3. Dùng **capability catalog, profiles, schema, policy và API** để công khai các mức tùy biến thay vì để người dùng sửa trực tiếp hạ tầng tùy ý.
4. Thiết kế các **extension points** có thể kiểm thử, nâng cấp và thu hồi mà không làm hỏng đường chuẩn.
5. Đưa ra quyết định khi một yêu cầu đặc thù cần trở thành tính năng chung, cần ngoại lệ có thời hạn hay cần một giải pháp riêng.
6. Đo tỷ lệ áp dụng, mức độ phân mảnh, chi phí hỗ trợ và trải nghiệm thực tế để điều chỉnh ranh giới tùy biến.

**Tình huống xuyên suốt:** Golden path tạo HTTP API mặc định cung cấp cho đội **team-inventory** dịch vụ **inventory-api** có repository, CI/CD, môi trường container, catalog, bảo mật và quan sát. Nhóm muốn thay đổi kích thước tài nguyên, dùng chiến lược canary, thêm một sidecar và tự chọn công cụ triển khai. Những yêu cầu này có tác động hỗ trợ khác nhau.

## 1. Tại sao mức tùy biến là quyết định sản phẩm?

Một nền tảng chỉ có một cấu hình cố định rất dễ kiểm thử nhưng không phục vụ đủ nhu cầu. Ngược lại, một nền tảng cho phép tự sửa từng manifest, thay mọi CI job, cấp mọi quyền và chọn mọi runtime có thể tạo cảm giác linh hoạt nhưng phải gánh vô số tổ hợp hệ thống. Càng nhiều biến thể không được quản lý, đội nền tảng càng khó:

- Tái lập lỗi và cung cấp tài liệu khắc phục chính xác.
- Bảo đảm an toàn của đường triển khai và chuỗi cung ứng phần mềm.
- Kiểm tra khả năng tương thích khi nâng cấp runtime hoặc API.
- Giữ một chuẩn service catalog, logs, metrics, traces và ownership.
- Đo mức tin cậy của năng lực được cung cấp và phân định người chịu trách nhiệm.
- Dự báo khối lượng hỗ trợ và chi phí duy trì nhiều cấu hình.

**Tùy biến là một tính năng của sản phẩm nền tảng**, nên mỗi tùy chọn cần trả lời được: ai dùng, để làm gì, rủi ro gì, có kiểm thử không, ai xử lý khi lỗi và khi nào phiên bản cũ hết hỗ trợ.

### 1.1. Một “đường chuẩn” không có nghĩa tất cả dịch vụ giống nhau

Golden path thường chuẩn hóa những phần lặp lại và khó: tạo repo, metadata, IAM, CI/CD, policy, deploy, observability. Đội phát triển vẫn sở hữu các quyết định nghiệp vụ: mô hình dữ liệu, logic API, kiểm thử nghiệp vụ, cách sử dụng các thư viện và SLO phù hợp.

Ví dụ, đội inventory có thể dùng framework web khác nhưng vẫn tuân thủ hợp đồng về HTTP health, log/trace metadata, artifact, secret reference và deployment. Khi có điểm nối hợp lệ, nền tảng không cần hiểu toàn bộ framework. Nếu framework yêu cầu thay cơ chế runtime ngoài năng lực nền tảng, ranh giới hỗ trợ cần được đánh giá lại.

### 1.2. Tùy biến khác với ngoại lệ

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Mặc định (default)** | Được tự động áp dụng nếu người dùng không chỉ định | Profile CPU/memory nhỏ, network nội bộ |
| **Tùy chọn được hỗ trợ (supported option)** | Có trong hợp đồng công khai, được kiểm thử và vận hành | Chọn small/medium; rolling/canary ở runtime đủ năng lực |
| **Điểm mở rộng (extension point)** | Giao diện ổn định để gắn logic bổ sung mà giữ lõi nền tảng | Thêm kiểm thử nghiệp vụ hoặc bước post-deploy theo interface |
| **Ngoại lệ được quản lý (managed exception)** | Khác đường chuẩn vì lý do hợp lệ, có đánh giá rủi ro và trách nhiệm | Workload cần cấu hình kernel đặc thù trong thời gian chuyển đổi |
| **Ngoài phạm vi hỗ trợ (unsupported)** | Nền tảng không bảo đảm hoạt động hoặc vận hành theo cam kết hiện tại | Pipeline tự chế thay toàn bộ CD/controller mà không tích hợp hợp đồng |
| **Bị cấm bởi policy (prohibited)** | Không được triển khai do yêu cầu bắt buộc | Lưu secret plaintext trong repo hoặc quyền admin không được phép |

**Unsupported không đồng nghĩa với prohibited.** Một dự án thử nghiệm có thể được phép dùng công nghệ chưa được nền tảng hỗ trợ nhưng nhóm phải tự sở hữu vận hành. Ngược lại, nếu một cấu hình bị policy cấm thì không thể đổi nhãn thành “tự chịu trách nhiệm” để vượt kiểm soát bắt buộc.

## 2. Mô hình nhiều cấp tùy biến

Có thể thiết kế các cấp nhằm giải quyết yêu cầu theo cách ít ảnh hưởng nhất tới cam kết hỗ trợ.

| Cấp | Loại thay đổi | Giao diện đề xuất | Phạm vi cam kết |
|---|---|---|---|
| **0 — Đường chuẩn** | Dùng nguyên mặc định của golden path | Chọn template, nhập owner/tên | Hỗ trợ theo tiêu chuẩn đầy đủ |
| **1 — Tham số** | Chọn giá trị trong danh sách cho phép | API schema, profile, portal form | Hỗ trợ đầy đủ với các tổ hợp đã công bố |
| **2 — Điểm mở rộng** | Thêm chức năng qua interface được định nghĩa | Plugin/hook, policy-constrained manifest overlay | Hỗ trợ platform contract; nhóm sở hữu mã mở rộng |
| **3 — Ngoại lệ** | Sai khác đáng kể, có lý do nghiệp vụ và chấp thuận | RFC/exception request, phạm vi & thời hạn | Hỗ trợ có điều kiện, ghi rõ những phần không bảo đảm |
| **4 — Tự quản lý ngoài đường chuẩn** | Đội sản phẩm dùng giải pháp khác đủ quyền | Quy trình đăng ký và ranh giới tích hợp khi được phép | Đội sản phẩm tự chịu trách nhiệm phần nằm ngoài hợp đồng |

Đây là **mô hình thiết kế gợi ý**, không phải phân hạng chính thức của một framework IDP. Một tổ chức có thể dùng ít cấp hơn nếu phù hợp. Điều quan trọng là người dùng hiểu **giới hạn nào tồn tại** và việc chuyển cấp làm thay đổi trách nhiệm vận hành ra sao.

### 2.1. Ví dụ phân loại yêu cầu từ inventory-api

| Nhu cầu | Cấp gợi ý | Giải thích |
|---|---|---|
| Tăng profile từ small lên medium | 1 | Đã được mô tả và kiểm tra quota/cost; không đổi runtime |
| Bật autoscaling trong các ngưỡng đã hỗ trợ | 1 | Có schema, policy, metrics và giới hạn đã kiểm thử |
| Chọn rolling hoặc canary | 1 nếu canary được hỗ trợ | Có điều kiện rollout, giám sát và rollback rõ |
| Bổ sung unit/integration test nghiệp vụ | 2 | Pipeline giữ gate chuẩn, nhóm phát triển quản lý test |
| Thêm custom metric và dashboard | 2 | Dùng telemetry contract; kiểm soát cardinality/quyền |
| Thêm sidecar từ registry được phép | 2 hoặc 3 | Tùy policy, tài nguyên, lifecycle và khả năng gỡ lỗi |
| Thay toàn bộ CI/CD bằng hệ thống riêng | 3 hoặc 4 | Nguy cơ phá vỡ artifact provenance, deploy history và support |
| Vô hiệu hóa kiểm tra secret ở production | Bị cấm nếu policy bắt buộc | Không được giải quyết bằng “chọn cấu hình khác” |
| Chạy workload cần quyền privileged đặc thù | 3 hoặc bị cấm | Phụ thuộc mức rủi ro, môi trường, ngoại lệ được phép hay không |

Mức phân loại không chỉ dựa vào thay đổi “lớn hay nhỏ” theo số dòng YAML. Chỉ một thay đổi nhỏ như đặt quyền wildcard có thể phá vỡ ranh giới bảo mật nhiều hơn việc thêm cả một thư viện nghiệp vụ.

## 3. Xác định phần nào là “lõi bất biến”

Đội nền tảng cần nêu rõ những **invariant** phải đúng trong mọi cấu hình được hỗ trợ. Đây là các điều kiện để service catalog, provisioning, CI/CD, bảo mật và observability tiếp tục làm việc được với nhau.

### 3.1. Nhóm invariant thường gặp

**Định danh và ownership**

- Mỗi dịch vụ có định danh duy nhất, team owner đang tồn tại và kênh liên hệ vận hành.
- Metadata về môi trường, phiên bản và chủ sở hữu phải đồng nhất trong catalog, deployment và telemetry.
- Resource có nhãn/phạm vi để biết ai sở hữu, ai trả chi phí và ai có quyền thay đổi.

**Bảo mật**

- Danh tính người dùng và workload được xác thực; quyền truy cập theo chính sách.
- Không đưa plaintext secret vào Git, logs hoặc API output.
- Manifest/deployment đi qua các policy gate bắt buộc.
- Không thể nâng quyền vượt giới hạn được ủy quyền chỉ bằng cách đổi tham số template.

**Phân phối phần mềm**

- Artifact được xác định rõ và truy vết được về build/commit.
- Deployment gắn với artifact, môi trường, thời điểm và kết quả phát hành.
- Có khả năng xác minh sức khỏe sau triển khai và đường xử lý sự cố.

**Vận hành**

- Có tín hiệu quan sát tối thiểu phù hợp workload: logs, metrics, traces hoặc tương đương.
- Alert và runbook quan trọng có owner.
- Có cách phát hiện rủi ro từ quota, lỗi khởi động, thay đổi cấu hình và drift.

Các invariant cụ thể phải dựa trên yêu cầu kỹ thuật và chính sách của tổ chức. Chúng có thể được xác minh ở API, provisioning, CI, admission và runtime. **Một quy tắc chỉ nằm trong form của portal không phải cơ chế bảo vệ đáng tin**, vì còn có CLI, API trực tiếp và các automation khác.

### 3.2. Biên giới tùy biến bằng hợp đồng rõ ràng

Ví dụ, thay vì cho developer chỉnh mọi trường Kubernetes Deployment tùy ý, platform API công khai các tham số:

~~~yaml
# Schema ý định do IDP định nghĩa, chỉ để minh họa.
apiVersion: platform.example/v1
kind: ServiceSpec
metadata:
  name: inventory-api
spec:
  owner: team-inventory
  template:
    id: java-http-api
    version: "2.2"
  runtime:
    profile: medium
    replicas:
      min: 2
      max: 6
  network:
    exposure: internal
  delivery:
    rollout: canary
    canaryMaxTrafficPercent: 20
  observability:
    profile: standard
    additionalMetrics: true
  extensions:
    integrationTests:
      path: tests/integration
~~~

Giá trị này mô tả **ý định**, không phải API chính thức của Kubernetes, Backstage hay một IDP cụ thể. Nền tảng ánh xạ thành hạ tầng và automation thực tế. Một schema kiểm tra đầu vào nên thể hiện:

- **Kiểu dữ liệu và danh sách hợp lệ:** profile, strategy, workload.
- **Khoảng giá trị:** replica, CPU/memory, timeout, mức traffic.
- **Ràng buộc kết hợp:** canary chỉ dùng được nếu service có signal/route phù hợp; public exposure có điều kiện.
- **Điều kiện theo môi trường:** production cần quy tắc khác dev khi rủi ro cao hơn.
- **Mặc định và version:** cùng đầu vào với cùng phiên bản contract tạo ra hành vi có thể dự đoán.
- **Thông báo lỗi và quyền yêu cầu ngoại lệ:** người dùng tự hiểu phải sửa gì.

### 3.3. API nên trả cấu hình có hiệu lực

Khi người dùng chọn profile medium và canary, portal cần cho thấy **effective configuration** (kết quả sau khi áp mặc định/policy) trước khi tạo hoặc thay đổi tài nguyên.

~~~json
{
  "service": "inventory-api",
  "templateVersion": "2.2",
  "requested": {
    "runtimeProfile": "medium",
    "rollout": "canary",
    "canaryMaxTrafficPercent": 20
  },
  "resolved": {
    "cpuRequest": "250m",
    "memoryRequest": "512Mi",
    "replicaMin": 2,
    "replicaMax": 6,
    "networkExposure": "internal",
    "rollout": "canary"
  },
  "policyResults": [
    {"id": "owner-valid", "result": "PASS"},
    {"id": "quota-team-inventory", "result": "PASS"},
    {"id": "canary-observability-ready", "result": "PASS"}
  ]
}
~~~

Mọi con số trên là **giả định để giải thích hợp đồng**. Khi xây thực tế, profile và giới hạn phải dựa trên runtime, quota và khả năng quan sát đã kiểm tra. Nếu yêu cầu vượt giới hạn, API cần trả mã lỗi chính xác, giá trị hợp lệ, link tài liệu và hướng xin ngoại lệ khi được phép.

## 4. Tùy biến có ranh giới: chọn “núm chỉnh” thay vì mở toàn bộ cấu hình

### 4.1. Những loại tham số nên mở trước

Nhóm nền tảng nên ưu tiên các thay đổi **hay gặp, có thể xác thực bằng schema, ít làm thay đổi kiến trúc và có thể quan sát tác động**.

| Loại | Ví dụ | Kiểm tra cần đi kèm |
|---|---|---|
| **Capacity** | small/medium/large, min/max replicas | Quota, cost, autoscaling signals, resource ceiling |
| **Release behavior** | rolling/canary, thời gian chờ | Runtime có hỗ trợ, test readiness, rollout guardrail |
| **Environment settings** | biến cấu hình không bí mật, feature flags | Schema, type, giá trị cho phép, môi trường |
| **Dependencies** | chọn database/queue capability | Class dữ liệu, quota, quyền, backup và network |
| **Observability** | bật tracing, thêm custom metrics | Metadata, quyền, giới hạn chi phí/cardinality |
| **Build variations** | JDK version được hỗ trợ, build profile | Version matrix, dependency lock, build/test report |

Mở ít tham số nhưng đúng với nhu cầu thực tế tốt hơn mở hàng trăm biến không ai có thể giải thích hậu quả. Một tham số mới chỉ thực sự “được hỗ trợ” khi có tài liệu, validation, test, người phụ trách và chiến lược versioning.

### 4.2. Những phần thường nên giấu sau abstraction

Ví dụ tên node pool, chi tiết VLAN, cấu hình service account thực tế, đường dẫn registry, credential, controller và plugin triển khai thường là **chi tiết thực thi**. Developer chỉ nên chọn nhu cầu được platform API bảo đảm: yêu cầu CPU, exposure, kiểu dependency, mức tin cậy, môi trường.

Nếu phải expose một chi tiết vốn thuộc nền tảng, cần ghi rõ:

- Đây là trường hợp thường dùng hay đặc biệt?
- Người dùng có đủ thông tin để chọn an toàn không?
- Giá trị này có bị thay khi hạ tầng được di chuyển/nâng cấp không?
- Nếu người dùng chọn sai, đội nền tảng phải hỗ trợ tới đâu?

Mỗi chi tiết hạ tầng lộ ra công khai có thể trở thành một **cam kết tương thích** khó thay đổi về sau. Vì thế, thiết kế self-service API nên hướng tới biểu đạt mục tiêu thay vì áp đặt topology/hệ quản trị cụ thể.

### 4.3. Phân tách capability và implementation

Nên mô hình hóa một capability như **managed relational database** với các thuộc tính được hỗ trợ (capacity, class dữ liệu, backup profile, môi trường), thay vì hứa người dùng luôn nhận chính xác một phiên bản dịch vụ cloud hay bộ điều khiển cụ thể.

Khả năng này vẫn cần công bố những thuộc tính có ảnh hưởng đến ứng dụng như tính tương thích protocol, chức năng SQL, version major được hỗ trợ, hạn mức và SLO. **Không nên che những đặc tính kỹ thuật mà ứng dụng cần phụ thuộc**; chỉ che những chi tiết vận hành không thuộc hợp đồng.

## 5. Extension point: mở rộng đúng chỗ mà không phá lõi

Có những yêu cầu không thể giải quyết bằng một profile. Chẳng hạn, team muốn chạy contract test riêng, thêm một HTTP middleware, xuất custom metric hoặc gọi một hệ thống phê duyệt đã có. Nếu tất cả phải sửa trực tiếp template lõi, mọi lần nâng phiên bản đều có thể xung đột.

Một **extension point** là giao diện cho phép nhóm thêm hành vi trong phạm vi được nền tảng kiểm soát, có đầu vào/đầu ra, quyền, timeout, validation và phiên bản rõ ràng.

### 5.1. Các điểm mở rộng thường có ích

| Giai đoạn | Điểm mở rộng | Ranh giới cần bảo vệ |
|---|---|---|
| Scaffolding | Thêm module nghiệp vụ hoặc file từ danh mục đã kiểm tra | Không bỏ owner, CI, policy manifest |
| Build/test | Thêm bước test sau gate nền tảng | Không thay hoặc bypass các bước kiểm tra bắt buộc |
| Deployment | Custom health check / hook có interface rõ | Timeout, quyền, exit status và không làm mất deployment audit |
| Runtime | Biến config, feature flags, sidecar theo profile | Quota, identity, network, artifact nguồn tin cậy |
| Observability | Custom metric, trace attribute, dashboard | Chính sách dữ liệu, cardinality, quyền, retention |
| Portal/catalog | Component hiển thị metadata hoặc link nghiệp vụ | Giữ schema lõi và trách nhiệm owner |

Càng gần lớp identity, privilege, network và production deployment, điểm mở rộng càng cần kiểm tra nghiêm ngặt. Một hook chạy trong pipeline có quyền triển khai production có bề mặt rủi ro lớn hơn một hook chỉ chạy unit test trên môi trường cô lập.

### 5.2. Hợp đồng cho một extension point

Một extension point tốt mô tả:

- **Mục đích:** dùng cho bài toán nào; việc nào không được hỗ trợ.
- **Interface:** input/output, schema, version và các biến môi trường được phép.
- **Thứ tự chạy:** trước/sau bước nào, có thể chạy lại không.
- **Ràng buộc:** timeout, CPU/memory, network, quyền truy cập và secret reference.
- **Kết quả:** mã thành công/lỗi, logs, artifact và ý nghĩa đối với trạng thái pipeline.
- **Ổn định:** chính sách tương thích version, deprecation và migration.
- **Trách nhiệm:** nền tảng hỗ trợ framework/hook runner, đội sản phẩm hỗ trợ mã của hook.

Ví dụ một extension contract cho **integration test**:

~~~yaml
# Pseudoconfiguration của IDP, không phải cú pháp CI vendor.
extension:
  id: integration-tests
  contractVersion: "1"
  execution:
    phase: after-build-before-publish
    command: "./ci/run-integration-tests.sh"
    workingDirectory: repository
    timeoutSeconds: 600
    networkProfile: isolated-test
    secretReferences: []
  results:
    passExitCode: 0
    reportPath: artifacts/integration-test-report.xml
  policy:
    maySkipRequiredSecurityStages: false
    mayRequestProductionCredentials: false
~~~

Hợp đồng này cần được hiện thực bằng runner cụ thể. Nền tảng bảo đảm **khi điều kiện hợp lệ thì runner thực thi hook và thu report đúng giao thức**; team-inventory bảo đảm script của mình có ý nghĩa, chạy được và kiểm thử hành vi nghiệp vụ.

### 5.3. Tùy biến bằng overlay không đồng nghĩa chỉnh mọi thứ

Có thể cho nhóm điều chỉnh declarative overlay cho vài trường của manifest, nhưng cần dùng **schema allowlist** hoặc policy dựa trên trạng thái hiệu lực, không chỉ cho họ sửa tùy ý. Ví dụ có thể cho đổi replicas và cấu hình môi trường không nhạy cảm; không cho tắt audit hoặc tăng quyền container ngoài policy.

Nếu overlay chỉnh trực tiếp phần do nền tảng quản lý, cần xác định ai sẽ khắc phục drift, ai được ghi vào trường đó và cơ chế hòa giải khi platform controller cập nhật. **Hai bộ điều khiển cùng sở hữu một trường mà không có hợp đồng** rất dễ tạo vòng lặp ghi đè và sự cố khó hỗ trợ.

## 6. Thiết kế cam kết hỗ trợ (support contract)

**Support contract** là lời hứa có thể kiểm chứng về năng lực được nền tảng cung cấp và trách nhiệm khi có vấn đề. Nó cần rõ ràng hơn một câu quảng bá như “chúng tôi hỗ trợ mọi dịch vụ Java”.

Nội dung tối thiểu gồm:

1. **Phạm vi:** template/runtime/capability/môi trường nào đang hỗ trợ, với phiên bản nào.
2. **Điều kiện:** cấu hình và extension point nào vẫn được tính trong đường chuẩn.
3. **Đầu ra:** provisioning thành công được định nghĩa ra sao, khi nào first deploy được gọi healthy.
4. **Trách nhiệm:** ai phụ trách code nghiệp vụ, image, CI runner, platform API, runtime, telemetry và sự cố giao thoa.
5. **Mức phục vụ:** kênh hỗ trợ, thời gian mục tiêu phản hồi hoặc SLO/SLA nội bộ nếu tổ chức có cam kết.
6. **Giới hạn:** điều gì nằm ngoài bảo đảm; chính sách và ngoại lệ.
7. **Vòng đời:** version support, thời hạn deprecation, cách migration và thông báo thay đổi.
8. **Bằng chứng:** log operation, policy result, deployment record, artifact và dashboard cần có để điều tra.

### 6.1. Ma trận phạm vi hỗ trợ

Ví dụ công bố cho golden path **java-http-api phiên bản 2.2**:

| Thành phần | Được hỗ trợ đầy đủ | Có điều kiện | Ngoài cam kết |
|---|---|---|---|
| Java runtime | Các phiên bản LTS liệt kê trong support matrix | Phiên bản mới trong giai đoạn kiểm chứng | Runtime tự build nằm ngoài danh mục |
| Build | Wrapper/runner và pipeline chuẩn | Hook integration test theo contract | Thay runner có quyền production bằng công cụ riêng |
| Tài nguyên | Profile small/medium/large có quota | Profile đặc thù đã duyệt | Thay trực tiếp node/cấu hình cluster |
| Deploy | Rolling; canary khi môi trường đáp ứng | Custom pre/post hook theo giới hạn | Bỏ CD integration và tự ghi vào runtime |
| Network | Internal và các exposure có policy | Public exposure sau kiểm soát bổ sung | Bỏ kiểm soát truy cập bắt buộc |
| Observability | Telemetry baseline/labels/dashboard | Custom metrics/traces đúng interface | Tắt toàn bộ telemetry tối thiểu |
| Support | Lỗi template, API, provisioning và controller | Phối hợp debug interface của hook | Debug chi tiết code plugin nghiệp vụ không thuộc nền tảng |

**Ma trận chỉ có giá trị khi gắn với phiên bản và môi trường.** Nếu canary chưa hỗ trợ trên runtime hiện tại, không nên để portal hiển thị lựa chọn đó như tính năng chung. Một capability tương lai có thể là trạng thái **planned/beta**, nhưng không được trình bày tương đương **generally supported**.

### 6.2. Định nghĩa hỗ trợ và SLO cho đúng tầng

Có thể phân biệt:

- **Availability/SLO của platform API:** tỷ lệ request hợp lệ được xử lý, mức độ sẵn sàng của control plane.
- **Provisioning reliability:** tỷ lệ operation hoàn tất theo đầu vào hợp lệ và thời gian cấp phát.
- **Deployment orchestration reliability:** ability to reconcile, báo đúng trạng thái và phản hồi lỗi.
- **Application reliability:** SLI/SLO của inventory-api do team-inventory sở hữu, phụ thuộc cả logic và các dịch vụ nền tảng.

Nền tảng cam kết **các năng lực mà nó kiểm soát**, không thể hứa mọi ứng dụng tùy biến luôn đạt SLO nghiệp vụ. Khi công bố SLO/SLA nội bộ, cần nêu phạm vi đo, điều kiện loại trừ hợp lý, đầu mối hỗ trợ và cách kiểm chứng. **Không tự đặt con số 99,9% cho mọi capability** nếu tổ chức chưa có dữ liệu và trách nhiệm để đạt mức đó.

### 6.3. RACI ở điểm giao giữa hai đội

| Tình huống | Đội nền tảng | Team phát triển |
|---|---|---|
| API tạo database lỗi do orchestrator | Chịu trách nhiệm sửa automation và sự cố hệ nền tảng | Cung cấp operation ID và yêu cầu đã gửi |
| Template chuẩn sinh mã không build được | Chịu trách nhiệm sửa template/phiên bản bị lỗi | Báo lỗi và chỉ rõ phiên bản |
| Integration hook chạy lỗi do script tùy biến | Kiểm tra runner và hợp đồng hook | Sửa script và test nghiệp vụ |
| Pipeline bỏ mất policy gate sau nâng cấp nền tảng | Chịu trách nhiệm về gate platform quản lý | Hỗ trợ xác minh tác động với service |
| API trả dữ liệu nghiệp vụ sai dù runtime khỏe | Cung cấp công cụ điều tra nếu cần | Chịu trách nhiệm sửa logic và phát hành |
| Chậm request do cả mạng nền tảng và truy vấn database | Cùng điều tra theo ranh giới với telemetry chung | Cùng điều tra và xử lý phần ứng dụng |
| Custom sidecar làm tăng memory vượt quota | Chỉ rõ giới hạn/quota và runtime signal | Sửa sidecar/profile hoặc xin ngoại lệ hợp lệ |

Bảng trách nhiệm cần xuất hiện ngay trong tài liệu golden path, trang catalog và runbook. Nếu lỗi không rõ thuộc bên nào, nên có **đầu mối nhận và phối hợp điều tra** thay vì yêu cầu developer tự chuyển qua nhiều nhóm.

## 7. Quy trình ra quyết định cho một yêu cầu tùy biến

Không nên biến mọi yêu cầu thành một tính năng mới của platform API. Cũng không nên đẩy tất cả nhu cầu lạ thành trách nhiệm của developer. Cần một quy trình đánh giá ngắn và minh bạch.

### 7.1. Sáu câu hỏi trước khi mở tùy chọn

1. **Nhu cầu và tác động:** nhóm cần giải quyết vấn đề nào, có giải pháp đã được hỗ trợ hay không, giá trị kinh doanh là gì?
2. **Tần suất:** bao nhiêu đội hoặc loại workload có cùng nhu cầu? Đây là nhu cầu lặp lại hay một trường hợp cá biệt?
3. **Ranh giới:** thay đổi có phá invariant bảo mật, ownership, artifact provenance, triển khai hay observability không?
4. **Khả năng kiểm chứng:** có thể viết schema, negative test, integration test và quan sát lỗi của lựa chọn này không?
5. **Chi phí dài hạn:** ai duy trì, nâng cấp, viết tài liệu, hỗ trợ và kiểm tra tổ hợp mới khi nền tảng thay đổi?
6. **Đường thoát:** có cách tắt, migration, rollback hoặc kết thúc hỗ trợ mà không khiến ứng dụng mắc kẹt không?

Một yêu cầu thường gặp, tác động giới hạn và có thể kiểm chứng phù hợp để trở thành **supported option**. Yêu cầu phức tạp nhưng có interface ổn định phù hợp với **extension point**. Yêu cầu hiếm, rủi ro đáng kể có thể đi qua **ngoại lệ có kiểm soát**. Trường hợp không thể đáp ứng policy bắt buộc phải bị từ chối với lý do rõ.

### 7.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Nhận yêu cầu tùy biến"] --> B{"Có năng lực hoặc profile được hỗ trợ?"}
    B -- "Có" --> C["Dùng supported option và cập nhật tài liệu nếu cần"]
    B -- "Không" --> D{"Vi phạm policy bắt buộc?"}
    D -- "Có" --> E["Từ chối; nêu policy và hướng thay thế"]
    D -- "Không" --> F{"Có thể biểu đạt qua extension point ổn định?"}
    F -- "Có" --> G["Dùng extension contract và kiểm thử interface"]
    F -- "Không" --> H{"Nhu cầu lặp lại, có giá trị chung và hỗ trợ được?"}
    H -- "Có" --> I["Đưa vào backlog capability mới; thiết kế profile/version"]
    H -- "Chưa" --> J{"Chấp nhận rủi ro ngoại lệ với owner/timebox?"}
    J -- "Có" --> K["Quy trình ngoại lệ; ghi giới hạn hỗ trợ"]
    J -- "Không" --> L["Giải pháp nhóm tự sở hữu hoặc từ chối nếu không được phép"]
~~~

Sơ đồ là quy trình gợi ý, không tự động thay thẩm quyền của bộ phận bảo mật hoặc chủ sở hữu hạ tầng. Trong mỗi nhánh cần giữ quyền phê duyệt phù hợp và thông báo kết quả cho người yêu cầu.

### 7.3. Mẫu ghi nhận quyết định

Để review nhất quán, mỗi yêu cầu có thể ghi:

~~~yaml
# Hồ sơ đề xuất, không phải định dạng bắt buộc của công cụ nào.
request:
  id: custom-2026-017
  service: inventory-api
  owner: team-inventory
  requestedChange: "Add audit sidecar"
  justification: "Publish structured audit events to existing internal sink"
  proposedLevel: extension
  environment: production
assessment:
  invariantsAffected:
    - workload-identity
    - resource-quota
    - telemetry-data-classification
  securityReview: required
  supportImpact: "Platform supports hook/sidecar admission; team owns audit agent"
  expectedLifetime: "Until platform audit capability is generally available"
  evidence:
    - admission-policy-pass
    - integration-test-pass
    - resource-budget-reviewed
  rollbackPlan: "Disable extension configuration and redeploy previous manifest"
decision:
  status: pending
  approver: "Assigned by organization policy"
  reviewDate: "To be set by approver"
~~~

Điểm quan trọng của hồ sơ là **tác động, bằng chứng, trách nhiệm và thời hạn**, không phải cú pháp YAML. Với thay đổi liên quan dữ liệu/secret, cần xử lý thông tin trong ticket theo quy định bảo mật; không dán credentials hay dữ liệu khách hàng vào hồ sơ.

## 8. Kiểm thử mức tùy biến và ma trận tương thích

Khi cho phép nhiều tham số, không thể mặc định rằng từng tham số chạy tốt riêng lẻ thì **mọi tổ hợp** đều chạy tốt. Ví dụ canary trên một môi trường chưa có traffic router hoặc tracing không có metadata phiên bản sẽ không đạt hợp đồng; profile quá nhỏ cùng sidecar mới có thể gây OOM.

### 8.1. Tách tổ hợp “được hỗ trợ” và “được nhập”

Ma trận tương thích cần định nghĩa:

| Chiều thay đổi | Giá trị ví dụ | Quan hệ cần kiểm tra |
|---|---|---|
| Template/runtime | Java LTS A/B, Node.js LTS | Toolchain build, image policy, instrumentation |
| Resource profile | small, medium, high-memory | Quota, limits và runtime availability |
| Deployment strategy | rolling, canary | Ingress/traffic control, SLI, rollback |
| Environment | dev, staging, production | Quyền, policy, quota và approval |
| Capability | database, queue, cache | Identity, network, data class và lifecycle |
| Extension | integration test hook, custom metrics, sidecar | Quyền, resource budget, timeout và interface version |

Nếu có 3 runtime × 3 profile × 2 chiến lược rollout × 3 môi trường đã là 54 tổ hợp lý thuyết, chưa tính capability và extension. Không cần chạy mọi test end-to-end với mọi tổ hợp trong mọi commit, nhưng **phải có chiến lược kiểm chứng có chủ đích**.

### 8.2. Chiến lược test nhiều lớp

- **Schema and policy tests:** mỗi giá trị hợp lệ/bất hợp lệ được xác minh; các ràng buộc chéo được thử bằng test dương tính và âm tính.
- **Contract tests:** mỗi extension point chứng minh input/output, timeout, mã lỗi và cách xử lý version.
- **Template smoke tests:** tạo dịch vụ mới theo những profile đại diện, build, chạy test và xác minh catalog metadata.
- **Pairwise/risk-based combinations:** chọn các cặp giá trị thường tương tác, cộng thêm tình huống rủi ro cao đã được nhận diện.
- **End-to-end reference services:** chọn các cấu hình tiêu biểu để chạy xuyên suốt provisioning → CI → deploy → observe.
- **Upgrade/migration tests:** kiểm tra dịch vụ từ phiên bản cũ nâng lên mà vẫn giữ hợp đồng và dữ liệu.
- **Fault tests:** timeout, thiếu quota, policy deny, hook fail, mất telemetry, rollouts lỗi và rollback.

**Pairwise** giúp giảm số tổ hợp cần thử nhưng không bảo đảm tìm mọi lỗi tương tác bậc cao. Vì vậy phải kết hợp risk analysis và lịch sử sự cố.

### 8.3. Hợp đồng kiểm thử một tùy chọn canary

Một khi portal cho phép chọn canary, cần đủ bằng chứng:

1. **Precondition:** environment có traffic router/rollout controller hỗ trợ; ứng dụng có metadata phiên bản và signal đáng tin.
2. **Policy:** traffic tối đa ở bước đầu, thời gian quan sát, quyền promotion, điều kiện abort.
3. **Positive test:** tạo release, chuyển một phần traffic, giữ health và SLI hợp lệ, promote thành công.
4. **Negative test:** tạo lỗi được kiểm soát trong môi trường thử; kiểm tra abort hoặc rollback xảy ra như thiết kế.
5. **Observability:** dashboard tách được phiên bản mới/cũ và hiển thị deployment event.
6. **Support:** runbook nêu lỗi ở controller, routing và lỗi nghiệp vụ do ai chịu trách nhiệm.

Nếu không có đủ năng lực ở một môi trường, **không nên cho chọn canary chỉ vì API enum đã có giá trị đó**.

### 8.4. Không để điểm mở rộng che khuất kết quả kiểm tra

Một hook thất bại không được làm mất test report hoặc sửa trạng thái pipeline thành xanh giả. Hợp đồng nên định nghĩa rõ khi nào lỗi hook chặn release, có được bỏ qua hay không, và nếu được bỏ qua thì ai có quyền.

Tương tự, code tùy biến chạy trong sandbox giới hạn phải được gắn quyền riêng, có log/audit và không tiếp cận credentials production nếu không thật sự cần. **Khả năng gắn hook phải đi kèm giới hạn quyền và chi phí**; nếu không, mỗi hook trở thành đường tắt phá policy.

## 9. Vòng đời phiên bản và cam kết tương thích

Mức tùy biến cao làm phiên bản trở nên quan trọng hơn. Một service tạo ở template 2.1 với extension API 1 có thể cần nâng lên template 3.0 sau một năm. Nếu không có hợp đồng vòng đời, các nhóm sẽ cố định ở phiên bản cũ và nền tảng phải duy trì vô hạn.

### 9.1. Những thứ cần version độc lập khi phù hợp

- **Template:** mã nguồn, pipeline, cấu trúc repository, mặc định khởi tạo.
- **Platform API:** input/output schema, lỗi, authentication/authorization contract.
- **Capability:** database/queue class, version runtime được hỗ trợ, hành vi provisioning.
- **Extension interface:** hook schema, event payload, contract version và giới hạn.
- **Runtime và policies:** những thay đổi ảnh hưởng đến khả năng triển khai, quyền, network, telemetry.
- **Documentation:** quickstart/reference/troubleshooting tương ứng với phiên bản được hỗ trợ.

Không cần đặt version riêng cho mọi tham số nhỏ, nhưng khi hành vi người dùng dựa vào có thể thay đổi, cần có cách truy vết tương thích.

### 9.2. Support window và trạng thái vòng đời

Một chính sách phiên bản có thể công bố:

| Trạng thái | Ý nghĩa | Kỳ vọng hỗ trợ |
|---|---|---|
| **Preview / experimental** | Đang thử nghiệm, interface có thể thay đổi | Phạm vi hỗ trợ hạn chế, chỉ dùng trong môi trường đã cho phép |
| **Supported** | Có hợp đồng, tài liệu, kiểm thử và owner | Được xử lý sự cố theo quy trình công bố |
| **Deprecated** | Vẫn hoạt động nhưng sẽ hết hỗ trợ | Có thông báo, deadline nếu xác định được và đường migration |
| **End of support** | Không còn cam kết sửa lỗi/nâng cấp | Cần chuyển sang version hỗ trợ hoặc giải pháp khác |
| **Retired** | Tính năng đã bị gỡ hoặc không tiếp nhận yêu cầu mới | Phải có phương án xử lý phụ thuộc còn tồn tại |

Đây là các trạng thái gợi ý; tổ chức phải tự công bố thời gian và phạm vi cụ thể. Không được tự suy đoán rằng “supported” đồng nghĩa bảo đảm một SLA thời gian cụ thể nếu chưa có cam kết.

### 9.3. Thay đổi không phá vỡ tương thích và thay đổi có rủi ro

Thay đổi tương thích thường là thêm một optional field với default giữ hành vi cũ, hoặc cải thiện log mà không thay cách các consumer hiểu schema. Thay đổi có thể phá vỡ là xóa field, đổi ý nghĩa profile, buộc hook trả format khác hoặc đổi default exposure từ internal thành public.

Đối với thay đổi có tác động:

1. Đánh giá nhóm sử dụng dựa trên catalog/telemetry, không dựa vào suy đoán.
2. Công bố changelog và tài liệu migration.
3. Nếu cần, chạy song song contract version cũ/mới trong giai đoạn chuyển đổi.
4. Cung cấp validator, diff hoặc PR nâng cấp tự động khi có thể.
5. Theo dõi tiến độ di chuyển và xác định cách xử lý dịch vụ chưa nâng cấp.
6. Sau khi kiểm chứng, deprecate và retire theo chính sách đã công bố.

**Nâng template không tự nâng mọi repo đã sinh.** Đội nền tảng cần phân biệt update của control plane với migration repository/workload của từng nhóm. Tự động thay đổi file ứng dụng mà không có quy trình review có thể phá vỡ logic nghiệp vụ.

## 10. Ngoại lệ có kiểm soát và “escape hatch”

Một escape hatch là đường cho nhu cầu hợp lệ chưa được golden path hỗ trợ. Thiết kế escape hatch tốt phải tránh hai cực: khóa mọi sáng tạo, hoặc biến mọi ngoại lệ thành bypass policy.

### 10.1. Ngoại lệ cần những thông tin nào?

| Nội dung | Ví dụ |
|---|---|
| Dịch vụ, owner và môi trường | inventory-api / team-inventory / production |
| Quy tắc hoặc giả định cần khác | Sidecar yêu cầu quyền network bổ sung |
| Lý do kỹ thuật/nghiệp vụ | Tích hợp audit sink hiện hành chưa có adapter chuẩn |
| Rủi ro và đánh giá tác động | Memory tăng, dữ liệu audit nhạy cảm, phụ thuộc bên ngoài |
| Biện pháp giảm thiểu | Resource budget, quyền giới hạn, scan image, telemetry |
| Thời hạn xem lại | Đánh giá khi platform có capability audit chính thức |
| Người phê duyệt | Chủ sở hữu policy/rủi ro theo cơ cấu tổ chức |
| Trách nhiệm hỗ trợ | Platform hỗ trợ orchestration; team sở hữu sidecar logic |
| Kế hoạch quay về chuẩn | Gỡ sidecar sau khi di chuyển sang capability được hỗ trợ |

Một ngoại lệ có thể là **chấp thuận một cách triển khai khác bên trong chính sách cho phép**. Nó không mặc nhiên cho phép bỏ các yêu cầu pháp lý, bảo mật hoặc phân quyền bắt buộc.

### 10.2. Trạng thái ngoại lệ nên truy vết được

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> TRIAGED
    TRIAGED --> REJECTED: Không đủ căn cứ hoặc trái policy
    TRIAGED --> REVIEWING: Có thể đánh giá
    REVIEWING --> APPROVED: Có điều kiện và owner
    REVIEWING --> REJECTED
    APPROVED --> ACTIVE: Đã kiểm tra điều kiện triển khai
    ACTIVE --> REVIEW_DUE: Tới thời điểm xem lại
    REVIEW_DUE --> EXTENDED: Chấp thuận gia hạn
    REVIEW_DUE --> MIGRATED: Quay về đường chuẩn
    REVIEW_DUE --> EXPIRED: Không còn hợp lệ
    EXTENDED --> ACTIVE
    REJECTED --> [*]
    MIGRATED --> [*]
    EXPIRED --> [*]
~~~

Các sự kiện phê duyệt, phạm vi, thời hạn và chủ sở hữu nên được lưu trong hệ thống có audit. Trên portal, nhà phát triển cần nhìn thấy ngoại lệ còn hiệu lực và ảnh hưởng tới support contract của dịch vụ.

### 10.3. Khi nào nên biến ngoại lệ thành capability chuẩn?

Một ngoại lệ lặp lại là tín hiệu sản phẩm. Nếu nhiều đội phải bổ sung cùng sidecar để thu thập audit event, đội nền tảng nên cân nhắc capability audit được quản lý, với API, mặc định an toàn, telemetry và SLO riêng.

Trước khi chuẩn hóa, hãy xác minh:

- Dùng chung có đủ rộng để đáng đầu tư?
- Có thể tạo abstraction ổn định hay mỗi nhóm vẫn có nhu cầu riêng?
- Có thể kiểm thử và vận hành với chi phí hợp lý?
- Liệu hỗ trợ capability này có làm giảm ticket và rủi ro so với giữ ngoại lệ?
- Có kế hoạch migration các cấu hình cũ và cách retire ngoại lệ không?

Không nên biến mọi ngoại lệ thành một tham số mới chỉ để giảm số ticket hiện thời: API công khai quá nhiều cấu hình sẽ thành gánh nặng tương thích lâu dài.

## 11. Ví dụ end-to-end: ba yêu cầu từ đội inventory

Giả sử inventory-api đã được tạo qua golden path Java HTTP API, chạy trên dev và staging, có CI, policy, catalog và dashboard chuẩn. Đội team-inventory lần lượt yêu cầu ba thay đổi.

### Trường hợp A — Tăng tài nguyên vì độ trễ tăng

**Nhu cầu:** khi thử tải staging, p95 latency tăng do CPU gần bão hòa. Đội muốn tăng profile từ small lên medium.

**Phân loại:** mức 1, supported parameter.

**Các bước thiết kế:**

1. Developer sửa resource profile thông qua portal hoặc bản khai báo có version control.
2. API kiểm tra quyền, quota và giá trị profile.
3. Preview thể hiện CPU/memory mới và tác động chi phí dự kiến khi nền tảng có khả năng tính.
4. Provisioner/deployer cập nhật trạng thái mong muốn qua pipeline được quản lý.
5. Runtime kiểm tra rollout/health, dashboard đối chiếu latency và CPU trước/sau.

**Hợp đồng hỗ trợ:** đội nền tảng bảo đảm profile hợp lệ được áp đúng, quota và rollout được theo dõi; đội inventory chịu trách nhiệm đo tải và xác nhận mức profile mới giải quyết vấn đề nghiệp vụ.

**Bằng chứng pass:** effective configuration = medium, runtime đạt desired replicas, không vượt quota, deployment healthy và tín hiệu hoạt động được ghi lại. Nếu p95 vẫn cao, đây là dấu hiệu cần điều tra thêm, không nhất thiết là lỗi provisioning.

### Trường hợp B — Thêm integration test đặc thù

**Nhu cầu:** trước khi publish artifact, đội muốn xác minh inventory-api không phá hợp đồng với downstream.

**Phân loại:** mức 2, extension point qua hook kiểm thử.

**Các bước thiết kế:**

1. Đội đặt test trong đường dẫn được contract hỗ trợ.
2. Hook runner chạy bằng identity giới hạn và kết nối tới dependency thử nghiệm.
3. Test report và exit code được lưu trong pipeline cùng commit.
4. Nếu test fail, release không được publish theo policy của hook.
5. Runner ghi rõ lỗi do interface/hạ tầng hay do script nghiệp vụ.

**Hợp đồng hỗ trợ:** nền tảng chịu trách nhiệm runner, môi trường thực thi và publish report; đội inventory chịu trách nhiệm logic của script, dữ liệu thử và trường hợp flaky. Các security gates nền tảng vẫn được áp dụng như cũ.

**Bằng chứng pass:** hook nhận đúng input, kết thúc trong timeout, report có thể truy vấn, kết quả gate đúng. Một negative test cố ý trả non-zero trong môi trường thử nên khiến pipeline chặn phát hành như đã công bố.

### Trường hợp C — Thay toàn bộ công cụ triển khai

**Nhu cầu:** team-inventory muốn sử dụng một controller riêng thay hệ CD của golden path để hỗ trợ mô hình routing đặc biệt.

**Phân loại:** mức 3 hoặc 4 tùy khả năng tích hợp, có thể trở thành capability mới nếu nhu cầu lặp lại.

**Đánh giá tác động:** controller mới có thể khiến portal mất deployment status, không có rollout event/digest, không giữ policy gate, phá ranh giới IAM và không hiển thị dashboard annotations.

**Hướng xử lý:**

1. Tìm hiểu thực sự cần routing đặc biệt hay chỉ cần một extension của chiến lược canary hiện có.
2. Nếu có interface triển khai được hỗ trợ, ưu tiên dùng nó và kiểm thử contract.
3. Nếu phải thay công cụ, lập RFC với scope, policy, owner, phân định hỗ trợ, SLI và rollback.
4. Chỉ triển khai khi có đánh giá cho phép, bảo đảm các invariant bắt buộc vẫn được giữ.
5. Công bố rõ phạm vi hỗ trợ: nhóm có thể phải tự vận hành controller riêng, còn nền tảng chỉ hỗ trợ những tích hợp đã được chấp thuận.

**Bằng chứng pass:** deployment traceability, policy enforcement, health/rollback và quyền hạn vẫn kiểm chứng được theo quyết định; nếu không đáp ứng, yêu cầu không được coi là golden path được hỗ trợ.

## 12. Đo mức tùy biến, chi phí hỗ trợ và trải nghiệm lập trình viên

Golden path là một sản phẩm nội bộ, do đó **không thể chỉ tối đa số lượng knobs/options**. Cần theo dõi mức độ hữu ích và hậu quả của từng lựa chọn.

### 12.1. Bộ chỉ số đề xuất

| Chỉ số | Định nghĩa gợi ý | Cách dùng |
|---|---|---|
| **Golden-path adoption** | Số dịch vụ mới phù hợp use case dùng đường chuẩn / tổng số dịch vụ mới phù hợp | Biết lộ trình có đáp ứng phần lớn nhu cầu không |
| **Default adoption rate** | Tỷ lệ dịch vụ giữ mặc định đối với từng tham số | Phát hiện mặc định hữu ích hay không |
| **Customization frequency** | Tần suất chọn mỗi profile/extension | Biết tùy chọn nào thật sự cần hỗ trợ |
| **Exception rate** | Tỷ lệ yêu cầu cần ngoại lệ, phân loại theo lý do | Tìm khoảng trống capability |
| **Support tickets per configuration** | Số ticket theo template/runtime/profile/extension, có điều chỉnh theo mức sử dụng | Phát hiện tổ hợp quá khó vận hành |
| **Time to first healthy deployment** | Thời gian từ yêu cầu hợp lệ tới deploy đầu tiên đạt DoD | So sánh trải nghiệm giữa mặc định và tùy biến |
| **Provisioning and rollout success** | Tỷ lệ operation/deployment thành công theo profile | Xác định vấn đề về chất lượng tích hợp |
| **Upgrade lag** | Khoảng cách giữa phiên bản được hỗ trợ và phiên bản dịch vụ đang dùng | Ưu tiên migration, deprecation |
| **Policy violations/drift** | Tỷ lệ cấu hình bị chặn/lệch chuẩn và thời gian sửa | Đánh giá guardrail và độ rõ của tài liệu |
| **Developer satisfaction** | Khảo sát về dễ chọn, dễ hiểu support boundary và xử lý lỗi | Cải thiện thiết kế sản phẩm |

### 12.2. Đọc số liệu đúng cách

Nếu 80% đội đổi profile small thành medium sau tuần đầu, mặc định small có thể thiếu phù hợp **cho phân khúc đó**. Nhưng trước khi thay default, cần xem workload, chi phí, quota, CPU saturation và đặc điểm traffic. Một số đội chỉ chọn medium theo thói quen.

Nếu mọi lần bật custom hook đều tạo nhiều ticket, cần phân loại: interface thiếu tài liệu, timeout không rõ, quyền không đủ, hoặc code của hook thường lỗi. Có thể giải quyết bằng cải thiện contract hoặc công cụ chẩn đoán thay vì bỏ hẳn tính năng.

Nếu một ngoại lệ xuất hiện nhiều lần và có cùng nguyên nhân, đó là dữ liệu ưu tiên backlog. Nếu chỉ một team dùng công nghệ đặc biệt nhưng rất quan trọng, vẫn có thể cần hỗ trợ có điều kiện: quyết định sản phẩm không chỉ dựa vào số lượt sử dụng.

**So sánh chỉ số giữa các nhóm cần điều chỉnh theo độ phức tạp và mức rủi ro.** Không thể kết luận golden path xấu chỉ vì các workload tùy biến phức tạp mất thời gian hơn dịch vụ demo đơn giản.

## 13. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Bắt mọi dịch vụ dùng một cấu hình cố định | Developer tạo shadow platform hoặc copy hạ tầng thủ công | Mở profile phù hợp với nhu cầu phổ biến |
| Cho override mọi field của manifest | Không còn invariant, khó kiểm thử và hỗ trợ | Dùng schema allowlist, policy và extension points |
| Chỉ kiểm tra policy trên portal | CLI/API có thể đi đường khác | Kiểm tra ở API và lớp thực thi có thẩm quyền |
| Bán mọi tính năng preview như supported | Người dùng kỳ vọng SLO không tồn tại | Công bố trạng thái hỗ trợ và giới hạn theo version |
| Không phân định code hook và hook runner | Ticket bị chuyển qua lại | Viết rõ ranh giới trách nhiệm, log và report |
| Gộp “unsupported” với “prohibited” | Cản use case hợp lệ hoặc vô tình bypass policy | Tách phạm vi hỗ trợ khỏi quy tắc bắt buộc |
| Mỗi ngoại lệ trở thành một option mới | API phình to, tổ hợp khó kiểm chứng | Ưu tiên theo tần suất, giá trị và chi phí vận hành |
| Không có thời hạn/owner cho ngoại lệ | Rủi ro và cấu hình khác chuẩn tồn tại vĩnh viễn | Gắn review date, trách nhiệm và kế hoạch quay về chuẩn |
| Không version extension interface | Mỗi nâng cấp phá plugin của developer | Contract version, deprecation và migration |
| Template thay đổi mà repo cũ không được cập nhật | Chênh lệch chính sách và kỹ thuật giữa các dịch vụ | Migration PR, inventory version và kế hoạch hỗ trợ |
| Cam kết SLO ứng dụng từ phía platform | Quy trách nhiệm sai khi logic nghiệp vụ lỗi | Chỉ hứa trong phạm vi năng lực platform kiểm soát |
| Không thử các tổ hợp tùy chọn | Lỗi xuất hiện ở production dù từng trường hợp đơn lẻ pass | Test chéo theo rủi ro và dịch vụ tham chiếu |

## 14. Quy trình xây một support contract cho golden path mới

Một đội nền tảng chuẩn bị phát hành golden path cho **background worker** có thể làm theo quy trình:

1. **Chọn nhu cầu chuẩn:** queue consumer phổ biến, runtime hỗ trợ, các dependency có thể quản lý.
2. **Định nghĩa DoD:** worker nhận và xử lý message thử, metadata/catalog đủ, có log, metrics và cách theo dõi queue lag.
3. **Ghi invariant:** owner, workload identity, secret reference, artifact provenance, giới hạn retry/dead-letter và quan sát.
4. **Chọn default/profile:** worker concurrency, CPU/memory, max retry, backoff, dữ liệu thử và TTL cho môi trường dev.
5. **Chọn supported knobs:** queue capability, concurrency trong giới hạn, max replicas, alert profile.
6. **Thiết kế extension points:** custom message validation, handler nghiệp vụ, test hook, metrics theo contract.
7. **Viết ma trận hỗ trợ:** environment/runtime/version nào được hỗ trợ; ai sở hữu lỗi runner vs handler.
8. **Viết schema/policy:** validate trước khi cấp; kiểm tra lại ở IaC/admission/CI và runtime.
9. **Kiểm thử:** dùng worker mẫu chạy đường thành công và các lỗi quota, policy, retry, dead-letter, mất dependency.
10. **Công bố tài liệu:** quickstart, reference, effective config, troubleshooting, phiên bản và kênh hỗ trợ.
11. **Theo dõi thực tế:** tỷ lệ tùy biến, ticket, thời gian đạt first healthy run và phản hồi.
12. **Cải tiến hợp đồng:** nâng default, version hoặc capability khi có bằng chứng, tránh thay đổi âm thầm.

Mỗi bước nên có người chịu trách nhiệm và kết quả kiểm chứng, thay vì chỉ ghi “đã thiết kế”.

## 15. Checklist đánh giá mức tùy biến và cam kết hỗ trợ

### Phạm vi và hợp đồng

- [ ] Golden path mô tả use case, giới hạn, môi trường và phiên bản hỗ trợ.
- [ ] Có phân loại rõ mặc định, supported options, extension points, ngoại lệ, ngoài hỗ trợ và bị cấm.
- [ ] Những invariant bắt buộc về owner, quyền, artifact, deploy và telemetry được công bố.
- [ ] API/portal hiển thị effective configuration và chính sách áp dụng trước khi tạo hoặc thay đổi.
- [ ] Mỗi trường tùy biến có kiểu, giới hạn, tương quan giữa các trường và thông báo lỗi rõ.
- [ ] Support contract nêu owner, ranh giới xử lý sự cố, khả năng hỗ trợ và điều kiện loại trừ.
- [ ] Preview/beta được phân biệt rõ với tính năng supported.
- [ ] Người dùng biết extension nào có thể được bật, ai duy trì code và ai duy trì runner.
- [ ] Có kênh hỗ trợ và cách báo lỗi với operation/deployment ID.

### Khả năng thực thi và kiểm chứng

- [ ] Policy được kiểm tra tại API, provisioning, CI/admission hoặc runtime theo đúng thẩm quyền.
- [ ] Có test dương tính/âm tính cho giá trị và tổ hợp rủi ro.
- [ ] Các extension point có contract version, timeout, quyền, kết quả và logs.
- [ ] Có dịch vụ mẫu kiểm thử end-to-end cho các profile quan trọng.
- [ ] Có phương án rollback/migration khi thay tham số hoặc nâng contract.
- [ ] Mỗi thay đổi có thể truy ngược tới owner, commit, artifact, deployment và policy result.
- [ ] Ngoại lệ có đánh giá, owner, phạm vi, thời hạn, audit và đường quay lại chuẩn.
- [ ] Có kế hoạch deprecation/end-of-support, không duy trì vô thời hạn vô số phiên bản.
- [ ] Có telemetry về tỷ lệ tùy biến, lỗi, ticket và trải nghiệm developer.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

### Tình huống A — Phân loại tùy biến

Một golden path tạo API mặc định cung cấp container runtime được quản lý, rolling rollout, internal exposure, telemetry chuẩn. Bốn đội đưa ra yêu cầu:

- Đội A muốn tăng replica từ 2 lên 4 vì traffic tăng.
- Đội B muốn thêm một bước contract test cho ứng dụng của họ.
- Đội C muốn triển khai image khác qua controller tự viết, không ghi deployment event.
- Đội D muốn ghi access token trực tiếp trong repository để không phải cấu hình secret store.

**Yêu cầu:** gán mức tùy biến phù hợp cho từng nhu cầu; nêu invariant nào bị ảnh hưởng; mô tả cách platform API phản hồi; xác định đội nào phải hỗ trợ khi lỗi. Với trường hợp không đáp ứng policy bắt buộc, giải thích cách từ chối và thay thế an toàn.

### Tình huống B — Thiết kế contract cho worker

Bạn phụ trách một golden path tạo worker đọc queue và cập nhật database. Đội phát triển muốn tùy chọn:

- Số worker concurrency trong khoảng giới hạn.
- Retry và dead-letter theo profile.
- Tích hợp custom message validation hook.
- Truy cập một queue ở môi trường khác.
- Tắt mọi log để giảm chi phí.

**Yêu cầu:** lập bảng supported/default/extension/exception/prohibited; viết input schema khái niệm cho ba tùy chọn hợp lệ; nêu điều kiện check theo môi trường, telemetry tối thiểu, test âm tính và trách nhiệm của platform so với team dịch vụ.

### Tình huống C — Đánh giá một ngoại lệ có nên thành sản phẩm

Trong ba tháng, nhiều team xin cùng một ngoại lệ cho custom audit sidecar. Có đội gặp lỗi OOM và đội khác báo thiếu traces.

**Yêu cầu:** thiết kế một quy trình thu thập bằng chứng, đánh giá nhu cầu chung, mô hình support nếu biến sidecar thành capability platform, cách test nhiều profile và chiến lược migration từ các ngoại lệ cũ.

### Câu hỏi tự kiểm tra

1. Vì sao một field có thể nhập trong YAML chưa chắc là một **tùy chọn được hỗ trợ**?
2. Khác nhau giữa **unsupported** và **prohibited** là gì? Cho một ví dụ cho mỗi trường hợp.
3. Những invariant nào giúp một dịch vụ vẫn được quan sát và truy vết sau khi team tùy biến pipeline?
4. Khi extension hook thất bại, điều gì thuộc trách nhiệm nền tảng và điều gì thuộc team phát triển?
5. Tại sao số lượng tổ hợp cấu hình tăng nhanh, và pairwise testing có giới hạn gì?
6. Một support contract cần nêu gì để có thể xử lý sự cố giao thoa mà không đùn đẩy trách nhiệm?
7. Khi default hiện tại khiến nhiều đội phải điều chỉnh, bạn cần bằng chứng nào trước khi đổi default?
8. Ngoại lệ có thời hạn cần được quản lý như thế nào để không tạo nền tảng song song tồn tại vĩnh viễn?

**Tiêu chí đánh giá bài thực hành:** phương án đưa ra phải cho phép developer tự chọn các biến thể được hỗ trợ, bảo vệ invariant, có test và bằng chứng hoạt động, công bố trách nhiệm rõ, đồng thời có cách xử lý nhu cầu khác biệt và vòng đời nâng cấp.

## Kết luận

Golden path hiệu quả không khóa mọi quyết định của developer, cũng không mở mọi chi tiết hạ tầng để tùy chỉnh vô hạn. **IDP như một sản phẩm nội bộ** cần cung cấp các mặc định hợp lý, tham số được hỗ trợ, điểm mở rộng có hợp đồng và quy trình ngoại lệ minh bạch. Trong mọi con đường hợp lệ, service catalog, self-service API, template, provisioning, chính sách bảo vệ, CI/CD và observability phải giữ được những invariant quan trọng.

Cam kết hỗ trợ chỉ đáng tin khi đi kèm **phạm vi cụ thể, owner, phiên bản, test, telemetry, quy trình sự cố và đường nâng cấp**. Đo nhu cầu tùy biến, chất lượng vận hành và trải nghiệm nhà phát triển giúp đội nền tảng biết khi nào nên mở thêm lựa chọn, khi nào nên chuẩn hóa một capability mới và khi nào cần giữ giới hạn để bảo đảm chất lượng sản phẩm.


