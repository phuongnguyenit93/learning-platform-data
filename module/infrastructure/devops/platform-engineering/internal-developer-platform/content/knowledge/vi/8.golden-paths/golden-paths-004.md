# Cung cấp mặc định an toàn và tài liệu thực hành có thể kiểm chứng

## Mục tiêu bài học

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được xây như **một sản phẩm nội bộ**: lập trình viên có thể tự tạo dịch vụ, yêu cầu tài nguyên, triển khai và vận hành qua **lộ trình chuẩn (golden path)**. Hai yếu tố quyết định một lộ trình có đáng tin hay không là:

- **Mặc định an toàn (secure defaults):** Khi người dùng làm theo luồng chuẩn, hệ thống tự chọn cấu hình được tổ chức kiểm chứng, giảm lỗi bảo mật, vận hành và chi phí do thao tác thủ công.
- **Tài liệu thực hành có thể kiểm chứng (verifiable hands-on documentation):** Tài liệu đưa người dùng từ một tình huống đầu vào đến một kết quả quan sát được, có lệnh hoặc thao tác cụ thể, tiêu chí pass/fail và cách xử lý khi môi trường thực tế khác ví dụ.

Kết thúc bài, bạn có thể:

1. Phân biệt giá trị mặc định, guardrail, policy bắt buộc và ngoại lệ có kiểm soát.
2. Chọn mặc định an toàn phù hợp cho template dịch vụ, self-service API, CI/CD, hạ tầng, secrets và quan sát.
3. Biểu diễn các mặc định thành **hợp đồng khai báo** và các phép kiểm tự động, thay vì chỉ ghi trong tài liệu.
4. Thiết kế quickstart có điều kiện tiên quyết, thao tác thực hành, đầu ra mong đợi và kiểm tra độc lập.
5. Xây quy trình kiểm tra tài liệu khi template, công cụ hoặc chính sách thay đổi.
6. Đo khả năng hoàn tất hành trình, mức độ an toàn và chất lượng tài liệu bằng bằng chứng cụ thể.

**Tình huống xuyên suốt:** Đội **team-inventory** tạo một dịch vụ HTTP nội bộ tên **inventory-api** bằng template Java. Golden path sinh repository, pipeline, cấu hình triển khai và catalog entry. Người viết ứng dụng cần biết các giá trị mặc định nào được bảo vệ và cách chứng minh dịch vụ thực sự tuân thủ chúng.

## 1. Mặc định an toàn là một phần của trải nghiệm sản phẩm

Một lập trình viên mới không nên phải trả lời hàng chục câu hỏi chuyên sâu như “Service account nào có đúng quyền?”, “Có cần giới hạn CPU?”, “Liveness probe dùng thời điểm nào?”, “Image lấy từ registry nào?” nếu nền tảng đã có lựa chọn phổ biến và đã kiểm tra.

**Mặc định an toàn** là giá trị hoặc hành vi được chọn tự động khi người dùng chưa có nhu cầu tùy biến, ví dụ:

- Chỉ expose HTTP API trong mạng nội bộ nếu không có yêu cầu hợp lệ để công khai.
- Cấp quyền theo nguyên tắc tối thiểu, có chủ sở hữu là team được xác thực.
- Không đưa secret vào source code hoặc output của API tạo dịch vụ.
- Chạy workload không có đặc quyền cao, có giới hạn tài nguyên và health check.
- Dùng pipeline kiểm thử và quét artifact theo chính sách trước khi phát hành.
- Tạo sẵn metadata, logs, metrics và đường dẫn runbook để vận hành.

Các mặc định này hỗ trợ người dùng **đi được trên đường chuẩn ngay**, đồng thời giảm cơ hội cấu hình sai. Chúng không thay thế việc đánh giá mối đe dọa, phân loại dữ liệu hay trách nhiệm của đội sở hữu dịch vụ.

### 1.1. Phân biệt bốn loại quyết định

| Loại | Bản chất | Ví dụ | Người dùng có thể thay đổi? |
|---|---|---|---|
| **Giá trị mặc định** | Lựa chọn được điền sẵn khi không có yêu cầu khác | Profile tài nguyên nhỏ, network exposure nội bộ | Có thể, trong phạm vi được hỗ trợ |
| **Khuyến nghị** | Cách làm có lợi nhưng tùy use case | Khuyến nghị dùng rolling rollout cho API stateless | Thường có, sau khi hiểu hệ quả |
| **Guardrail/policy** | Quy tắc kiểm tra và hạn chế những hành vi rủi ro | Không cho deploy workload đặc quyền lên production | Chỉ theo chính sách và quyền phù hợp |
| **Ngoại lệ** | Quyết định cho phép khác chuẩn với lý do, phạm vi và thời hạn | Một workload cần quyền đặc biệt do giới hạn hệ thống cũ | Có phê duyệt, audit, người chịu trách nhiệm |

Nếu mọi tùy chọn đều khóa cứng, nền tảng sẽ không phục vụ được workload hợp lệ khác biệt. Nếu mọi chính sách đều chỉ là lời nhắc, tổ chức khó giữ một chuẩn an toàn. Cần thiết kế **ranh giới tùy biến** rõ ràng và cho thấy lý do khi có lựa chọn bị chặn.

### 1.2. “An toàn” có nhiều chiều

Không chỉ có bảo mật. Golden path tốt nên có các mặc định cân bằng:

- **Security:** identity, authorization, secrets, mạng, runtime, artifact.
- **Reliability:** readiness, timeout, retry hợp lý, rollback, backup/khôi phục theo loại tài nguyên.
- **Operability:** logs, metrics, alerts, service catalog, runbook và team owner.
- **Cost:** quota, resource profile, autoscaling trong giới hạn, hủy môi trường thử khi hết hạn theo chính sách.
- **Developer experience:** ít lựa chọn không cần thiết, phản hồi lỗi dễ hiểu, hoạt động có thể kiểm chứng.

Chẳng hạn, chọn giới hạn bộ nhớ quá thấp để tiết kiệm chi phí có thể làm ứng dụng bị OOM liên tục; đặt liveness probe quá nhạy có thể khiến ứng dụng bị khởi động lại trong lúc đang phục hồi. **Mặc định cần có bằng chứng phù hợp với từng loại workload** và cần được điều chỉnh qua trải nghiệm sử dụng thực tế.

## 2. Chọn mặc định theo use case và phân loại rủi ro

Không nên tạo một cấu hình duy nhất cho mọi loại dịch vụ. API có traffic từ người dùng, worker xử lý queue, cron job và công cụ nội bộ có nhu cầu khác nhau.

### 2.1. Xác định profile của golden path

Một số biến đầu vào ảnh hưởng trực tiếp đến mặc định:

| Biến | Ví dụ | Tác động |
|---|---|---|
| **Loại workload** | HTTP API, worker, batch job | Health check, telemetry, rollout, scaling |
| **Môi trường** | dev, staging, production | Quyền truy cập, phê duyệt, quota, độ tin cậy |
| **Phân loại dữ liệu** | public, internal, confidential | Mạng, mã hóa, quyền và lưu trữ log |
| **Mức quan trọng** | thử nghiệm nội bộ, dịch vụ nghiệp vụ trọng yếu | SLO, on-call, tính sẵn sàng và khôi phục |
| **Network exposure** | nội bộ hoặc công khai | Authentication, ingress, WAF/rate limiting tùy kiến trúc |
| **Tài nguyên phụ thuộc** | database, queue, object storage | Secret, backup, network policy, tích hợp observability |
| **Team owner** | team-inventory | Phân quyền, quota, routing alert, audit |

Trong ví dụ, **inventory-api** là HTTP API nội bộ, lưu dữ liệu nghiệp vụ mức internal, chạy trên nền tảng container được quản lý. Các giá trị mặc định sẽ dựa trên giả định này; chúng không tự động phù hợp cho hệ thống xử lý dữ liệu cực kỳ nhạy cảm hoặc dịch vụ công khai.

### 2.2. Bảng mặc định khởi đầu

| Khu vực | Mặc định đề xuất cho inventory-api | Bằng chứng cần nhìn thấy |
|---|---|---|
| Ownership | Team owner bắt buộc, lấy từ danh mục team hợp lệ | Catalog descriptor và quyền của requester |
| Repository | Quyền truy cập nội bộ, quy định review/branch phù hợp | Cấu hình repo và kiểm tra quyền |
| Template | Phiên bản được hỗ trợ, test mẫu chạy được | Template version, build và test report |
| Network | Chỉ phục vụ nội bộ theo nhu cầu khai báo | Service/ingress và network policy thực tế |
| Identity | Workload identity riêng, không dùng quyền admin mặc định | Service account, role binding được kiểm tra |
| Secrets | Tham chiếu từ secret store, không xuất plaintext trong repo/API | Secret reference và quét repository |
| Container runtime | Không privileged, không root theo khả năng runtime; giảm Linux capabilities | Admission/policy result, manifest và trạng thái workload |
| Resource | Có request/limit và quota phù hợp profile | Manifest và resource quota |
| Health | Readiness đúng ngữ nghĩa, liveness/startup phù hợp | Probe được cấu hình và smoke/health test |
| CI/CD | Test, scan, artifact bất biến, policy gate | Pipeline report, digest, deployment event |
| Observability | Log có cấu trúc, metrics tối thiểu, trace theo nhu cầu | Dashboard và link từ catalog |
| Data/retention | Không ghi dữ liệu nhạy cảm vào log; retention theo policy | Cấu hình pipeline telemetry và quyền đọc |
| Production | Rollout kiểm soát, guardrail mạnh hơn dev nếu cần | Release record, approval và kết quả rollout |

Đây là **điểm xuất phát để thiết kế**, chưa phải bảo chứng an toàn cho mọi hệ thống. Team nền tảng phải kiểm tra từng mặc định theo runtime, hạ tầng và mô hình đe dọa thực tế.

## 3. Thiết kế hợp đồng self-service có mặc định và guardrail rõ ràng

Đặt mặc định chỉ trong giao diện portal là chưa đủ. Nếu người dùng gọi API hoặc CLI trực tiếp, **cùng chính sách** phải được áp dụng.

### 3.1. Yêu cầu dịch vụ ở mức ý định

Ví dụ manifest mô tả mong muốn của developer (đây là **schema minh họa cho IDP**, không phải loại tài nguyên Kubernetes có sẵn):

~~~yaml
apiVersion: idp.example/v1
kind: ServiceRequest
metadata:
  name: inventory-api
spec:
  template: java-http-api
  templateVersion: "1.4"
  owner: team-inventory
  environment: dev
  workload:
    type: http-api
    profile: small
  exposure: internal
  dataClassification: internal
  capabilities:
    observability: standard
    deployment: rolling
~~~

Người dùng chỉ nhập những thông tin có ý nghĩa. Nền tảng sẽ áp các mặc định và kiểm tra policy, ví dụ:

- Nếu không khai báo quyền mạng, profile nội bộ được chọn.
- Nếu thiếu owner, yêu cầu bị từ chối hoặc portal bắt người dùng chọn team hợp lệ.
- Nếu không nêu resource profile, profile nhỏ được chọn trong quota.
- Yêu cầu công khai endpoint hoặc mở quyền truy cập cao cần đi qua kiểm tra theo rủi ro.
- Phân loại dữ liệu và môi trường xác định policy bảo mật, lưu trữ và logging.

**Không nhầm việc im lặng với chấp thuận rủi ro:** những thông tin cần người dùng xác nhận như owner, phạm vi dữ liệu hoặc công khai dịch vụ không nên suy đoán từ tên repository.

### 3.2. Mô tả kết quả sau khi áp mặc định

Portal/API nên hiển thị **effective configuration** (cấu hình thực sự dự kiến áp dụng), không chỉ các trường người dùng đã điền:

~~~json
{
  "service": "inventory-api",
  "owner": "team-inventory",
  "environment": "dev",
  "resolvedConfiguration": {
    "networkExposure": "internal",
    "resourceProfile": "small",
    "serviceAccountMode": "dedicated",
    "secretDelivery": "reference",
    "containerPrivilege": "restricted",
    "telemetryProfile": "standard"
  },
  "policyResults": [
    { "id": "owner-required", "result": "PASS" },
    { "id": "nonprivileged-workload", "result": "PASS" }
  ]
}
~~~

Cấu trúc JSON này cũng là ví dụ minh họa. Bản xem trước giúp người dùng nhận ra những gì nền tảng quyết định hộ; với thay đổi rủi ro, nên cho thấy **diff giữa mong muốn và cấu hình có hiệu lực**, lý do và thao tác cần làm.

### 3.3. Kiểm tra ở nhiều điểm, cùng một ý nghĩa

~~~mermaid
flowchart TD
    Request["Developer khai báo yêu cầu"] --> Schema["Schema + xác thực quyền"]
    Schema --> Defaults["Áp mặc định theo profile"]
    Defaults --> Preflight["Policy check trước provisioning"]
    Preflight --> Scaffold["Sinh repo + template"]
    Preflight --> Provision["Provisioning qua IaC / API"]
    Scaffold --> CI["CI: test + scan + policy"]
    Provision --> Runtime["Runtime / admission controls"]
    CI --> Deploy["CD / GitOps"]
    Runtime --> Deploy
    Deploy --> Observe["Quan sát và drift detection"]
    Observe --> Feedback["Phản hồi + cập nhật phiên bản mặc định"]
    Feedback --> Defaults
~~~

Chính sách cần được kiểm tra tại nơi **có thẩm quyền thực thi**. Portal cảnh báo sớm để cải thiện UX; CI kiểm tra manifest/artifact; admission hoặc bộ điều khiển hạ tầng chặn cấu hình không hợp lệ trước khi áp; monitoring phát hiện lệch chuẩn trong vận hành. Không coi việc chỉ ẩn một tùy chọn trên giao diện là kiểm soát bảo mật.

### 3.4. Thông báo lỗi có thể hành động

Thông báo “Policy denied” không giúp lập trình viên sửa được vấn đề. Thông báo nên có:

1. Quy tắc vi phạm và tài nguyên bị ảnh hưởng.
2. Giá trị thực tế và giá trị được cho phép.
3. Hướng sửa phù hợp với golden path.
4. Link tới tài liệu ngắn có ví dụ và lý do.
5. Cách yêu cầu ngoại lệ nếu policy cho phép, cùng owner quyết định.

**Ví dụ:**

~~~text
Không thể triển khai inventory-api lên production.
Quy tắc: container-requires-nonroot
Trạng thái hiện tại: runAsNonRoot=false
Cách sửa: dùng image hỗ trợ người dùng không phải root;
           đặt securityContext.runAsNonRoot=true.
Tài liệu: /docs/golden-path/java-api/runtime-security
Ngoại lệ: liên hệ đội bảo mật qua quy trình đã công bố.
~~~

Đường dẫn tài liệu ở đây là ví dụ tương đối trong IDP. Lỗi từ CLI, portal và API cần dùng mã/ý nghĩa nhất quán để nhóm phát triển không phải học ba bộ quy tắc khác nhau.

## 4. Mặc định trong template: tạo thứ có thể chạy và an toàn

Một template tốt tạo ra cấu trúc được hỗ trợ, ví dụ:

~~~text
inventory-api/
├── src/
│   ├── main/
│   └── test/
├── deploy/
│   ├── base/
│   │   └── deployment.yaml
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── production/
├── .ci/
│   └── pipeline.yml
├── catalog-info.yaml
├── Dockerfile
├── README.md
└── docs/
    ├── quickstart.md
    ├── troubleshooting.md
    └── runbook.md
~~~

Không cần dùng đúng tên file ở mọi tổ chức. Điều quan trọng là các trách nhiệm dễ tìm: mã nguồn, test, triển khai, ownership, tài liệu bắt đầu và hướng dẫn xử lý sự cố.

### 4.1. Những quyết định nên được nhúng ngay lúc scaffold

- **Repository:** tạo từ template đã được test, có cấu hình review/branch theo quy định và owner rõ ràng.
- **Build:** dùng dependency lock hoặc cơ chế quản lý phiên bản tương đương; tránh tùy tiện tải dependency không kiểm soát.
- **Code quality:** unit test mẫu, format/lint và cách chạy cục bộ.
- **Container:** base image từ nguồn tin cậy, hạn chế quyền, file hệ thống và những thành phần không cần thiết.
- **Deployment:** runtime profile, resource request/limit, health, identity, networking và log integration.
- **CI/CD:** scan secret/dependency/image, test, build artifact và liên kết release.
- **Observability:** metadata như service name, environment, version; dashboard và logs dễ tìm.
- **Documentation:** README dẫn đến quickstart, cách verify, troubleshooting và owner.

**Thử nghiệm quan trọng:** mỗi phiên bản template nên được dùng để **tạo một dịch vụ mẫu từ đầu**, chạy test, build, cấp môi trường thử và xác minh first healthy deployment. Kiểm tra riêng từng file YAML hoặc workflow không bảo đảm đường chuẩn hoàn chỉnh.

### 4.2. Manifest Kubernetes minh họa các mặc định runtime

Ví dụ dưới đây là một phần **Deployment** cho một ứng dụng Java HTTP API. Nó có cấu trúc YAML/Kubernetes phổ biến nhưng **chưa phải manifest triển khai hoàn chỉnh**: đường dẫn image/digest là chỗ giữ chỗ, ứng dụng phải thực sự phục vụ các endpoint health và tổ chức cần bổ sung Service, policy mạng, quyền/secret và cấu hình theo môi trường.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: team-inventory-dev
  labels:
    app.kubernetes.io/name: inventory-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: inventory-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: inventory-api
    spec:
      serviceAccountName: inventory-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.org/team-inventory/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
              name: http
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

**Cần hiểu giới hạn của ví dụ:**

- Image và digest phải được thay bằng artifact thực tế được build/quét. Giá trị giữ chỗ ở trên không chạy được.
- UID 10001, cấu hình filesystem chỉ phù hợp nếu image và ứng dụng có thể chạy với UID đó. Ứng dụng ghi file tạm cần **volume ghi được** theo quyền tối thiểu, thay vì tắt read-only một cách tùy tiện.
- Có thể không cần mount Kubernetes API token; khi workload thực sự truy cập API Kubernetes, cấp service account và RBAC tối thiểu.
- **Readiness** thể hiện khả năng nhận traffic; **liveness** chỉ nên phát hiện tình trạng cần restart; **startup** tránh restart sớm trong giai đoạn khởi động. Không cấu hình liveness phụ thuộc mạnh vào một dịch vụ downstream khiến mọi instance restart khi dependency gặp lỗi.
- Có request/limit là điểm xuất phát; các giá trị phải được đo và điều chỉnh theo load thực tế. Profile dùng chung không chứng minh dịch vụ đủ năng lực phục vụ.
- Các security context giúp giảm rủi ro nhưng không thay thế chính sách mạng, quản lý secret, bảo vệ cluster/node, scan artifact và kiểm soát dữ liệu.
- Cần tạo đủ Service/NetworkPolicy, triển khai bằng tài khoản đã được phân quyền và kiểm tra admission thực tế. Chính sách mạng chỉ có hiệu lực khi môi trường mạng của cluster hỗ trợ thực thi NetworkPolicy.

### 4.3. Mặc định bảo vệ chuỗi cung ứng phần mềm

Một pipeline khởi đầu nên có các tầng:

| Giai đoạn | Mặc định | Bằng chứng |
|---|---|---|
| Pull request | Lint, unit test và scan secret | Report gắn với commit |
| Dependencies | Quản lý phiên bản, kiểm tra rủi ro theo policy | Dependency report và kết quả gate |
| Build | Artifact được tạo từ pipeline được tin cậy | Build ID, commit, artifact digest |
| Publish | Registry được cấp phép, quyền ghi hạn chế | Artifact metadata và event publish |
| Deploy | Tham chiếu artifact bằng digest, manifest qua policy gate | Deployment history và admission result |
| Sau deploy | Readiness/smoke và telemetry | Health result, logs/dashboard |
| Nâng cấp | Changelog, migration và hỗ trợ version | Version hiện tại và trạng thái cập nhật |

**SBOM (software bill of materials)** và metadata nguồn gốc artifact có thể giúp truy vết thành phần/nguồn build. Cách tạo, ký và xác minh cần tuân theo năng lực chuỗi cung ứng phần mềm của tổ chức; chỉ có một file SBOM chưa đồng nghĩa artifact an toàn.

### 4.4. Secrets và quyền truy cập

Golden path nên:

- Chấp nhận **secret reference**, không nhận plaintext secret trong request định nghĩa dịch vụ nếu không cần.
- Sử dụng identity hoặc credential có vòng đời; ưu tiên quyền theo workload khi nền tảng hỗ trợ.
- Phân biệt vai trò người tạo dịch vụ, người xem logs, người triển khai production và robot pipeline.
- Giới hạn phạm vi truy cập secret theo service và environment.
- Không ghi giá trị nhạy cảm vào logs pipeline, kết quả API, catalog hoặc tài liệu ví dụ.
- Cung cấp cách xoay vòng/thu hồi credentials và xử lý nghi ngờ lộ secret.

Trong một số môi trường, secrets được đồng bộ hoặc mount vào runtime. Không có một cách duy nhất đúng cho mọi tổ chức; phải kiểm chứng dữ liệu bí mật có được bảo vệ trong lúc truyền, lưu và sử dụng, cũng như trong bản sao lưu và telemetry.

## 5. Mặc định mạng, tài nguyên, độ tin cậy và chi phí

### 5.1. Mạng nội bộ là mặc định phù hợp cho nhiều service

Với inventory-api nội bộ, nên khởi đầu bằng:

- Endpoint chỉ trong mạng phù hợp, không tự công khai Internet.
- Hạn chế ingress tới những client cần gọi; egress tới dependency cho phép.
- Authentication/authorization tại lớp phù hợp, ngay cả khi dịch vụ nằm trong mạng nội bộ.
- Mọi thay đổi exposure có review/risk check theo chính sách.

**Lưu ý:** “chạy nội bộ” không có nghĩa “mọi lời gọi đều được tin cậy”. Nếu áp chính sách deny-by-default, phải chủ động cho phép DNS và kết nối cần thiết; nếu thiếu, ứng dụng có thể không truy cập database hay service discovery. Một tài liệu thực hành tốt phải chỉ cách phát hiện lỗi mạng này.

### 5.2. Resource profile thay cho hàng loạt tham số

Developer chọn profile như **small**, **medium** hoặc **high-memory**. Nền tảng ánh xạ thành request/limit và quota. Nhưng cần:

1. Giải thích profile có thể đáp ứng loại tải nào, đây chỉ là điểm bắt đầu.
2. Cho xem effective CPU/memory và quota còn lại.
3. Cho phép điều chỉnh trong phạm vi policy.
4. Quan sát CPU throttling, OOM, latency, queue lag và chi phí sau deploy.
5. Khuyến nghị thay đổi khi có bằng chứng tải thực tế.

Các tác vụ thử nghiệm có thể dùng TTL/hạn mức để tránh tồn tài nguyên bỏ quên, nhưng xóa tài nguyên có dữ liệu hoặc phụ thuộc quan trọng phải có kiểm soát.

### 5.3. Chính sách health và retry phải theo đặc điểm workload

- API thường cần **readiness** trước khi nhận traffic và **liveness** đủ thận trọng để không gây vòng restart liên tục.
- Worker thường cần kiểm tra khả năng nhận/xử lý message và tình trạng queue, thay vì chỉ dựa vào HTTP probe.
- Retry cho API/dependency cần timeout, backoff, jitter khi phù hợp, giới hạn số lần và hiểu hành vi idempotency của nghiệp vụ.
- Với thay đổi phá vỡ tương thích hoặc migration database, rollback ứng dụng không tự động rollback dữ liệu; phải có kế hoạch migration và khôi phục riêng.

**Mặc định tin cậy** là giá trị có lý do và có phép kiểm thực tế, không chỉ là chuỗi tham số copy từ dự án cũ.

## 6. Tài liệu thực hành có thể kiểm chứng nghĩa là gì?

Một tài liệu hướng dẫn “tạo repo, chạy pipeline và xem log” nghe có vẻ hữu ích, nhưng người mới vẫn phải đoán: tạo ở đâu, quyền nào cần có, thành công trông như thế nào và thất bại thì tìm gì?

**Tài liệu có thể kiểm chứng** biến lời hướng dẫn thành một **hợp đồng trải nghiệm**:

- **Điều kiện trước khi bắt đầu:** công cụ, phiên bản, quyền, dữ liệu thử, tài nguyên và giới hạn an toàn.
- **Thao tác cụ thể:** dùng giao diện, API hoặc lệnh có tham số thật hoặc placeholder được giải thích.
- **Kết quả dự kiến:** file, trạng thái, HTTP response, pipeline event, endpoint hoặc dashboard có thể quan sát.
- **Phép kiểm độc lập:** lệnh, API, dashboard hoặc trạng thái đủ để xác minh bước vừa làm.
- **Tiêu chí pass/fail:** người đọc tự biết có nên tiếp tục hay phải sửa lỗi.
- **Đường khắc phục:** lỗi thường gặp, nguyên nhân, cách xác minh lại và kênh hỗ trợ.
- **Ngữ cảnh phiên bản:** template, runtime, CLI, API, nền tảng mà hướng dẫn đã được kiểm tra.

Điều cốt lõi là người đọc có thể **làm theo, so sánh thực tế với kết quả mong đợi và sửa lỗi**, thay vì chỉ thấy ảnh chụp một trạng thái từng đúng ở một thời điểm.

### 6.1. Các loại tài liệu phục vụ những câu hỏi khác nhau

| Loại tài liệu | Câu hỏi người dùng | Cách trình bày phù hợp |
|---|---|---|
| **Tutorial/quickstart** | “Tôi chưa biết nền tảng này, tạo dịch vụ đầu tiên thế nào?” | Một hành trình ngắn từ đầu đến kết quả hoạt động |
| **How-to** | “Làm sao thêm database hoặc đổi resource profile?” | Các bước giải quyết một nhiệm vụ cụ thể |
| **Reference** | “Trường API này nhận giá trị gì và mặc định ra sao?” | Schema, điều kiện, ví dụ request/response, mã lỗi |
| **Explanation/architecture** | “Tại sao phải dùng secret reference hoặc image digest?” | Mục đích, nguyên tắc, đánh đổi và giới hạn |
| **Runbook/troubleshooting** | “Dịch vụ không ready hoặc pipeline fail thì làm gì?” | Dấu hiệu, kiểm tra, hành động an toàn và escalation |

Không nhất thiết phải tạo năm trang riêng cho một chức năng nhỏ, nhưng nên phân biệt nhu cầu **học**, **làm**, **tra cứu** và **xử lý sự cố**. Với golden path, quickstart cần link tới reference và troubleshooting ngay tại bước liên quan, không ép người đọc lục tìm trong tài liệu tổng quan.

### 6.2. “Docs as Code” và nguồn sự thật

Tài liệu nên có **owner, version, lịch sử thay đổi và review** tương tự mã nguồn. Ví dụ:

- README và quickstart gần template hoặc trong repository tài liệu được quản lý theo phiên bản.
- API schema được sinh/đồng bộ từ hợp đồng thực tế khi có thể.
- Các ví dụ cấu hình được dùng trong kiểm thử template để tránh drift.
- Link catalog, pipeline, dashboard được tạo từ metadata, tránh copy URL cứng dễ lỗi thời.
- Policy message trỏ tới section giải thích đúng mã lỗi.
- Changelog ghi rõ version nào thay đổi mặc định và có ảnh hưởng migration.

Nếu thay template, đổi tên endpoint health hoặc thay cú pháp CLI, quy trình release phải nhận biết trang tài liệu liên quan và yêu cầu kiểm chứng. **Tài liệu không nên có một vòng đời tách rời hoàn toàn khỏi phiên bản golden path.**

## 7. Thiết kế quickstart có thể tự thực hành

Dưới đây là một **mẫu quickstart có kiểm chứng** dành cho inventory-api. Nó minh họa cấu trúc bài thực hành cần có; tên portal, URL và hợp đồng CLI thực tế của từng tổ chức sẽ khác nhau. Những tên miền **example** là placeholder không truy cập được trong môi trường thực.

### 7.1. Định nghĩa mục tiêu và điều kiện tiên quyết

**Mục tiêu:** Từ tài khoản developer đã có quyền của team-inventory, tạo một HTTP API Java có môi trường dev và xác nhận deployment đầu tiên **healthy**. Bài thực hành kết thúc khi có repo, CI pass, artifact, deployment ready, endpoint health hoạt động và link quan sát.

**Điều kiện tiên quyết:**

1. Có tài khoản SSO của tổ chức và được cấp quyền tạo dịch vụ trong team-inventory.
2. Có quyền truy cập developer portal, Git, pipeline và môi trường dev được hỗ trợ.
3. Có Git, một terminal có khả năng chạy các lệnh minh họa, JDK đúng version mà template yêu cầu; với local build sử dụng Maven Wrapper có trong repository.
4. Có đủ quota để tạo profile small.
5. Hiểu các giá trị sẽ nhập: tên dịch vụ, owner, dữ liệu internal, exposure internal.
6. Không dùng credential hoặc dữ liệu khách hàng thật trong bài thử.

**Giới hạn phạm vi:** bài này sử dụng môi trường dev; production cần quy trình promotion/phê duyệt và kiểm tra riêng. Không yêu cầu người học tự sửa namespace/RBAC hoặc truy cập credentials nhạy cảm.

### 7.2. Bước 1 — Khởi tạo từ portal

1. Mở developer portal do tổ chức cung cấp.
2. Chọn golden path **Java HTTP API**; kiểm tra mô tả và phiên bản template còn được hỗ trợ.
3. Nhập **inventory-api**, owner **team-inventory**, profile **small**, exposure **internal** và phân loại dữ liệu **internal**.
4. Mở phần xem trước cấu hình đã được nền tảng điền. Xác nhận owner, không có public ingress, có identity riêng, resource profile và telemetry mặc định.
5. Bấm tạo; lưu lại **operation ID** hoặc URL trang tiến độ.

**Kết quả mong đợi:** trang tác vụ cho biết các bước **VALIDATING → PROVISIONING → BOOTSTRAPPING → READY**, hoặc các trạng thái tương đương mà nền tảng định nghĩa. Nếu trạng thái lỗi, hiển thị tên bước, mã lỗi và liên kết xử lý. Không lặp thao tác tạo trước khi kiểm tra operation hiện tại.

**Phép kiểm:** tìm service **inventory-api** trong catalog, thấy owner team-inventory, repository link và environment dev. Tài liệu phải chỉ rõ vị trí những liên kết này trong UI của sản phẩm thực tế.

### 7.3. Bước 2 — Kiểm thử mã nguồn cục bộ

Từ repository vừa tạo, dùng lệnh minh họa sau. Cần thay **REPO_URL** bằng URL thực từ catalog; giả sử template sử dụng Maven Wrapper và Spring Boot:

~~~bash
git clone REPO_URL inventory-api
cd inventory-api
./mvnw test
~~~

**Kết quả mong đợi:** Maven chạy unit tests và trả exit code **0**, không có test thất bại. Nếu repo dùng runtime/build tool khác, golden path phải cung cấp lệnh đúng với template đó, không yêu cầu người đọc tự đoán.

Khởi động ứng dụng mẫu khi tài liệu của template xác nhận có thể chạy không cần tài nguyên môi trường đặc biệt:

~~~bash
./mvnw spring-boot:run
~~~

Ở terminal khác, kiểm tra endpoint health mà template đã cam kết:

~~~bash
curl --fail-with-body --show-error http://localhost:8080/readyz
~~~

**Kết quả mong đợi:** HTTP **200** cho endpoint readiness và nội dung body theo hợp đồng mà template định nghĩa. Tùy phiên bản curl, có thể dùng **curl -f -sS** để kiểm tra mã HTTP; nếu dùng Windows PowerShell và alias curl khác nhau, hướng dẫn của tổ chức phải nêu cách gọi đúng executable hoặc sử dụng tính năng HTTP client tương đương.

**Phép kiểm:** lệnh curl trả exit code **0**, ứng dụng đang chạy và test pass. Nếu ứng dụng mẫu cần database mà người dùng chưa có, quickstart phải cung cấp dependency thử nghiệm hoặc cơ chế cấu hình cục bộ tương ứng, thay vì hứa một lệnh chạy được nhưng thực tế không thể khởi động.

### 7.4. Bước 3 — Đưa thay đổi qua CI

Tạo thay đổi nhỏ trong endpoint mẫu và unit test của nó, mở pull request.

**Kết quả mong đợi:**

- PR hiển thị job kiểm thử và kiểm tra policy với trạng thái rõ.
- Job lỗi chỉ ra test/file/điều kiện vi phạm, không chỉ báo “pipeline failed”.
- Khi các gate bắt buộc đã pass và thay đổi được merge theo quyền, pipeline tạo artifact.
- Artifact có **digest**, liên kết với commit SHA và build ID.

**Phép kiểm:** mở pipeline từ service catalog, kiểm tra commit tương ứng với PR và bản ghi artifact. Nếu gate bị chặn, người dùng xem report trước khi thử deploy; không bỏ qua kiểm tra chỉ để kết thúc tutorial.

### 7.5. Bước 4 — Xác minh deployment dev

Sau khi CI/CD hoàn tất, kiểm tra trang deployment của inventory-api.

**Kết quả mong đợi:** trạng thái rollout hoàn tất, image digest khớp artifact đã build, workload ready, smoke test pass và deployment có ID. Trang catalog có link tới endpoint và logs.

Nếu tổ chức cấp quyền đọc Kubernetes, có thể dùng các lệnh minh họa sau. **Không bắt buộc người dùng có quyền kubectl**; portal phải cung cấp cách xác minh tương đương.

~~~bash
kubectl -n team-inventory-dev get deployment inventory-api
kubectl -n team-inventory-dev rollout status deployment/inventory-api --timeout=180s
kubectl -n team-inventory-dev get pods -l app.kubernetes.io/name=inventory-api
~~~

**Tiêu chí đạt:** command rollout status kết thúc thành công; số replica ready theo cấu hình đã áp; pod không lặp crash. Nếu không đạt, kiểm tra deployment events/logs hoặc mở trang tiến độ có liên kết tương đương. Lưu ý: namespace và quyền truy cập là ví dụ; tài liệu triển khai thật cần đưa đúng giá trị sinh ra từ self-service API.

### 7.6. Bước 5 — Xác minh các mặc định an toàn

Đừng chỉ nhìn một biểu tượng “Compliant”. Dùng cả **bằng chứng cấu hình mong muốn** và **trạng thái thực tế**.

Ví dụ, người có quyền đọc cấu hình Kubernetes có thể kiểm tra:

~~~bash
kubectl -n team-inventory-dev get deployment inventory-api -o yaml
kubectl -n team-inventory-dev describe deployment inventory-api
~~~

Đối chiếu với baseline được tổ chức công bố: service account riêng; chính sách quyền phù hợp; security context; request/limit; probes; image digest; labels service/owner/environment; không có plaintext secret trong manifest được tạo.

**Điểm cần thận trọng:** kiểm tra manifest Deployment riêng không chứng minh toàn bộ an toàn. Phải đối chiếu thêm admission/policy results, RBAC, network policy, quyền secret, provenance và trạng thái runtime. Người dùng không có quyền xem cluster nên được xem báo cáo kiểm chứng tổng hợp có truy vết, tránh bị yêu cầu quyền admin chỉ để hoàn thành quickstart.

### 7.7. Bước 6 — Xem telemetry và chứng minh có khả năng quan sát

Từ trang catalog mở dashboard của inventory-api trong môi trường dev. Thực hiện một request thử theo endpoint do service cung cấp.

**Kết quả mong đợi:**

- Dashboard nhận diện đúng service và environment.
- Có tín hiệu request/latency/error hoặc các chỉ số phù hợp.
- Có cách xem logs theo khoảng thời gian vừa thực hành.
- Có liên kết đến trace khi tracing được bật và request được lấy mẫu.
- Có deployment event gắn với artifact/version.
- Owner và runbook được hiển thị.

**Tiêu chí đạt:** người học không chỉ biết dashboard tồn tại mà còn tìm được tín hiệu phát sinh từ hành động vừa làm. Nếu tracing sử dụng sampling và không thấy trace của một request đơn lẻ, tài liệu cần nêu cách tạo request thử phù hợp hoặc cách xác minh instrumentation qua tín hiệu khác.

### 7.8. Bước 7 — Kết thúc và dọn tài nguyên

Quickstart cần nêu rõ tài nguyên đã được tạo, ai chịu chi phí, có TTL hay không, cách ngừng sử dụng và cách hủy **trong phạm vi môi trường dev thử nghiệm**. Không tự động chỉ dẫn xóa namespace hoặc database có thể chứa tài nguyên của đội khác.

**Kết quả mong đợi:** người học biết cách xác nhận trạng thái decommission hoặc ngày tự thu hồi, và biết nơi xem chi phí/quota còn lại. Nếu quickstart tạo dữ liệu thử, tài liệu phải nêu cách dọn đúng phạm vi.

## 8. Viết tiêu chí nghiệm thu kiểm chứng được

Một yêu cầu như “dịch vụ có bảo mật tốt” quá trừu tượng. Nên chuyển thành điều kiện có **phương pháp kiểm tra, bằng chứng, người sở hữu và hành động khi không đạt**.

| Mục tiêu | Tiêu chí pass | Cách xác minh | Khi fail |
|---|---|---|---|
| Ownership | Owner hợp lệ, được liên kết tới team | Catalog descriptor và kiểm tra quyền | Yêu cầu chọn/sửa owner |
| Network | Không tạo public endpoint ngoài ý định và policy | Cấu hình ingress + network policy/effective exposure | Chặn provisioning, chỉ cách chọn exposure |
| Secret | Không có plaintext secret trong Git/template/API output | Scan repo và kiểm tra response | Chặn, xử lý rò rỉ nếu có |
| Runtime | Đáp ứng policy về quyền, security context | Admission report và kiểm tra trạng thái | Giải thích rule và nơi sửa |
| Quota | Tài nguyên trong hạn mức | Kết quả quota/policy và runtime | Chọn profile khác hoặc xin mở rộng |
| Tests | Bộ kiểm thử bắt buộc pass | CI report gắn commit | Không publish release |
| Artifact | Artifact định danh bất biến, truy vết commit | Registry metadata và pipeline | Không promote đến môi trường tiếp |
| First deployment | Ready và smoke test pass | CD record, health/smoke result | Đưa logs/sự kiện, thử lại an toàn |
| Observability | Tín hiệu có đúng service/env/version | Dashboard/log/trace query | Kiểm tra cấu hình export/instrumentation |
| Documentation | Các bước quickstart hoàn tất bằng template hiện hành | CI thực hành tự động và review định kỳ | Chặn release docs/template khi lỗi nghiêm trọng |

**Chọn bằng chứng độc lập nếu có thể.** Ví dụ template kiểm tra rằng runAsNonRoot đã được ghi là true; admission kiểm tra manifest thực sự được phép; runtime và telemetry xác nhận workload chạy. Một ảnh chụp cấu hình mong muốn chưa đủ để khẳng định trạng thái thực tế.

## 9. Làm cho tài liệu kiểm thử được bằng máy

Không phải mọi thao tác UI đều kiểm thử tự động dễ dàng, nhưng phần quan trọng của một quickstart có thể được đưa vào CI của chính golden path.

### 9.1. Những kiểm tra tự động nên có

1. **Kiểm tra cú pháp:** Markdown lint, liên kết nội bộ, cấu trúc heading và code fence.
2. **Kiểm tra snippet:** những lệnh hoặc đoạn mã có thể chạy được kiểm tra trong môi trường phù hợp; không chạy lệnh giả dạng executable nếu chỉ là pseudocode.
3. **Kiểm tra cấu hình:** manifest được validate theo schema, policy tests bao gồm input hợp lệ và trường hợp bị chặn.
4. **Scaffold integration test:** dùng template tạo repository mẫu mới; chạy lệnh build/test của quickstart.
5. **Deployment smoke test:** tạo môi trường thử cô lập theo điều kiện, triển khai, chờ ready và xác minh endpoint.
6. **Observability verification:** xác nhận service/env metadata và tối thiểu một tín hiệu cần thiết đến hệ quan sát.
7. **Link check:** xác minh link do hệ thống có thể truy cập và link nội bộ không bị gãy; với trang cần SSO dùng cơ chế kiểm tra được ủy quyền.
8. **Version compatibility:** quickstart phù hợp với phiên bản CLI/API/template được công bố; thay đổi phá vỡ tương thích phải cập nhật docs cùng lần phát hành.

Tách **kiểm tra chạy nhanh mỗi pull request** với **kiểm tra tích hợp tốn tài nguyên** chạy trên môi trường thử trước phát hành. Các lệnh có thể tạo hoặc xóa tài nguyên cần chạy trong môi trường cô lập, tài khoản có quyền tối thiểu và giới hạn thời gian/chi phí.

### 9.2. Test dương tính và âm tính

Một golden path chỉ kiểm tra “làm đúng thì thành công” chưa đủ. Nên xác minh cả các yêu cầu không an toàn bị từ chối đúng chỗ.

Ví dụ bộ trường hợp theo ý định:

| Test case | Dữ liệu đưa vào | Kết quả mong đợi |
|---|---|---|
| Tạo dịch vụ chuẩn | Owner hợp lệ, internal exposure, small profile | Có repo, catalog, môi trường, first deploy healthy |
| Thiếu owner | Không khai báo chủ sở hữu bắt buộc | Lỗi có mã, nêu trường cần bổ sung |
| Team không được phép | Người dùng không có quyền với owner được chọn | Bị chặn trước khi cấp tài nguyên |
| Resource vượt quota | Profile vượt giới hạn hiện tại | Báo quota và hướng chỉnh sửa |
| Yêu cầu public trái policy | Exposure không được phép theo phân loại dữ liệu | Từ chối có giải thích policy |
| Workload đặc quyền | Manifest chạy privileged trên môi trường bị cấm | Admission/policy từ chối, không deploy |
| CI test fail | Thay đổi khiến unit test thất bại | Không publish artifact phát hành |
| Readiness fail | Ứng dụng không đáp ứng health contract | Không đánh dấu healthy, chỉ đường chẩn đoán |
| Telemetry thiếu metadata | Không có service.name/environment | Kiểm tra quan sát cảnh báo và chỉ ra phần thiếu |

**Thử nghiệm âm tính phải chạy trên sandbox/ môi trường thử**, không cố ý đưa workload nguy hiểm lên production để chứng minh policy.

### 9.3. Pseudo-test cho hợp đồng, không gắn cứng vào vendor

Một kiểm thử tự động có thể mô tả bằng pseudocode:

~~~text
given:
  user = team-inventory-member
  request = java-http-api, exposure=internal, profile=small

when:
  create_service(request)

then:
  operation reaches READY within agreed test timeout
  catalog entry exists with owner=team-inventory
  repository builds and unit tests pass
  effective_policy_results contain no blocking violations
  first_deployment reaches HEALTHY
  deployed_artifact_digest matches CI artifact
  health endpoint returns successful response
  dashboard resolves to the same service/environment

and_when:
  request exposure=public under a forbidden policy

then:
  API rejects request with a specific policy code
  no public ingress is created
  response links to actionable documentation
~~~

Các lời gọi trên chỉ mô tả **hành vi cần thử**, không phải API chính thức. Trong hệ thống thực, chúng được triển khai bằng framework test, CLI và API phù hợp. Điểm mấu chốt là đo được kết quả người dùng mong đợi, không chỉ kiểm tra một hàm sinh template.

## 10. Giải quyết các lỗi thường gặp bằng tài liệu tốt

Một trang troubleshooting nên được viết theo **triệu chứng quan sát được** và cho phép người dùng nhận biết điểm dừng an toàn.

| Triệu chứng | Cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| Không tạo được service | Owner, quyền, tên trùng, quota và policy result | Sửa input hoặc theo hướng dẫn xin quyền |
| Tác vụ tạo treo lâu | Operation ID, bước hiện tại, timeout, provider status | Theo dõi tiến độ và liên hệ owner nếu quá ngưỡng; tránh tạo trùng |
| Repo tạo được nhưng CI fail | Build log, test report, dependency/version JDK | Chạy lệnh test tương ứng ở local, sửa mã hoặc template |
| Build pass nhưng image không được publish | Registry permission, scan gate, artifact metadata | Kiểm tra nguyên nhân gate; không bypass không có phê duyệt |
| Pod không ready | Events, image pull, startup log, readiness probe, dependency | Sửa cấu hình/ứng dụng; điều chỉnh probe dựa trên bằng chứng |
| Dịch vụ không gọi được database | Network policy, identity, DNS, secret reference, endpoint | Kiểm tra quyền/mạng theo lộ trình được cấp; không mở rộng quyền tùy tiện |
| Không thấy logs | Service/env labels, collection agent, quyền xem, thời gian | Kiểm tra nguồn telemetry và quyền, dùng log link từ catalog |
| Không thấy trace | Instrumentation, sampling, collector, đúng time range | Tạo request thử hoặc dùng metric/log để xác minh |
| Rollout lỗi sau deployment | Deployment event, error rate, startup, migration | Dừng rollout/rollback theo runbook và phân vai |
| Tài liệu không khớp CLI mới | Template/version và thời điểm docs được kiểm chứng | Chọn tài liệu đúng version, báo issue và chặn phát hành thiếu docs |

Để tránh “lỗi vòng tròn”, các bước xử lý cần có thứ tự. Ví dụ khi pod không ready: kiểm tra image và events → log startup → probe endpoint → phụ thuộc cần thiết → cấu hình mạng/quyền. Không yêu cầu developer tạo lại toàn bộ dịch vụ từ đầu nếu chưa có bằng chứng provisioning hỏng.

### Mẫu cấu trúc một mục troubleshooting

~~~text
Triệu chứng:
  Deployment inventory-api không đạt trạng thái READY.

Phạm vi:
  Template Java HTTP API, môi trường dev.

Kiểm tra:
  1. Xem deployment status và events.
  2. Xem logs của container đang khởi động.
  3. Đối chiếu port, path và timing của readiness/startup probes.
  4. Kiểm tra image digest và dependency thiết yếu.

Nguyên nhân thường gặp:
  Endpoint /readyz chưa hoạt động, ứng dụng khởi động quá lâu,
  image kéo không được hoặc cấu hình dependency sai.

Hướng sửa:
  Sửa nguyên nhân được xác nhận; retry/redeploy theo thao tác được hỗ trợ.
  Không tắt probe hoặc mở quyền rộng chỉ để chuyển trạng thái sang xanh.

Pass khi:
  Deployment ready, smoke test pass và dashboard có tín hiệu.

Escalation:
  Team sở hữu dịch vụ nếu lỗi ứng dụng;
  đội nền tảng nếu lỗi provisioning/runtime/telemetry.
~~~

Mỗi mục troubleshooting nên link tới **bằng chứng cụ thể** và cơ chế khôi phục, không chỉ đề xuất “liên hệ quản trị viên”.

## 11. Version, ngoại lệ và duy trì lời hứa với người dùng

### 11.1. Version mặc định và quy trình thay đổi

Các mặc định phải được quản trị theo phiên bản; nếu lặng lẽ thay đổi, cùng một thao tác tạo dịch vụ có thể sinh hai cấu hình rất khác nhau.

Với mỗi version của golden path, nên công bố:

- Template version, runtime/base image policy, CI pipeline contract và API schema tương thích.
- Baseline policy và profile tài nguyên được áp dụng.
- Các thay đổi ảnh hưởng đến quyền, network, secret, deployment, observability.
- Phạm vi hỗ trợ, ngày ngừng hỗ trợ nếu có, cách nâng cấp.
- Tài liệu quickstart và ngày/phiên bản đã kiểm chứng.

**Repository đã sinh ra không tự đổi theo template mới.** Đội nền tảng cần cơ chế migration như PR nâng cấp, công cụ đối chiếu cấu hình hoặc tài liệu có version. Nếu một thay đổi vá an toàn cần áp cho dịch vụ cũ, cần có phương án theo dõi và truyền đạt rõ tới owner, không giả định cập nhật template là đủ.

### 11.2. Luồng xin ngoại lệ

Khi nhu cầu thực sự khác tiêu chuẩn, một quyết định ngoại lệ nên chứa:

| Nội dung | Câu hỏi |
|---|---|
| Đối tượng | Dịch vụ, team, môi trường và tài nguyên nào? |
| Quy tắc | Policy nào cần khác chuẩn và vì sao? |
| Rủi ro | Tác động và phương án giảm thiểu là gì? |
| Chủ sở hữu | Ai chịu trách nhiệm và ai được phê duyệt? |
| Thời hạn | Ngoại lệ có ngày xem lại/hết hạn không? |
| Bằng chứng | Audit, theo dõi và thử nghiệm bổ sung ra sao? |
| Khôi phục chuẩn | Khi nào có thể quay lại golden path bình thường? |

Portal có thể dẫn người dùng đến luồng ngoại lệ ngay từ thông báo lỗi. Nền tảng nên theo dõi số ngoại lệ lặp lại: nếu nhiều team có nhu cầu giống nhau, đó có thể là dấu hiệu cần cải tiến lộ trình hoặc thêm một profile hợp lệ.

### 11.3. Trách nhiệm duy trì tài liệu

**Đội nền tảng** chịu trách nhiệm tính đúng của quickstart, template, policy explanation và tích hợp portal/API. **Đội phát triển** chịu trách nhiệm tài liệu nghiệp vụ và runbook của dịch vụ họ sở hữu. **Đội bảo mật/vận hành** hỗ trợ kiểm tra những nội dung thuộc chính sách và ứng cứu.

Một thay đổi mặc định có ảnh hưởng đến hành trình phải kéo theo review tài liệu tương ứng. Mỗi mục quan trọng cần owner, version, lịch sử xác minh và kênh góp ý. Không nên dùng một mốc “cập nhật gần đây” chung chung thay cho bằng chứng tài liệu đã được thử với template hiện hành.

## 12. Đo hiệu quả của mặc định và tài liệu thực hành

Số lần mở tài liệu không đủ để kết luận tài liệu hữu ích. Cần đo **người dùng có hoàn tất được công việc** và **dịch vụ tạo ra có đáp ứng baseline hay không**.

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| **Time to first healthy deployment** | Từ yêu cầu hợp lệ đến deployment đầu tiên đạt health/smoke | Đo thời gian giá trị thực sự đến tay developer |
| **Self-service completion rate** | Số yêu cầu hợp lệ hoàn tất mà không cần ticket / tổng yêu cầu hợp lệ | Đo khả năng tự phục vụ |
| **Quickstart completion rate** | Số lượt thực hành đạt tiêu chí cuối / lượt bắt đầu được ghi nhận phù hợp | Kiểm tra hướng dẫn có dẫn tới kết quả |
| **Documentation failure points** | Bước nào thường fail, phải mở support hoặc bị bỏ dở | Xác định phần cần sửa |
| **Policy violation rate** | Tỷ lệ yêu cầu/manifest bị chặn theo policy và nguyên nhân | Phân biệt UX khó hiểu với nhu cầu ngoại lệ thật |
| **Template conformance** | Tỷ lệ dịch vụ mới đạt baseline và có owner/metadata | Kiểm tra mặc định được thực thi |
| **Drift/remediation time** | Thời gian phát hiện và sửa lệch chuẩn đáng kể | Đo khả năng duy trì an toàn sau khi tạo |
| **Docs freshness** | Tỷ lệ tài liệu quan trọng còn pass với version được hỗ trợ | Giảm hướng dẫn lỗi thời |
| **Developer satisfaction** | Khảo sát và phỏng vấn sau thực hành, cộng với hỗ trợ | Nắm sự rõ ràng, dễ dùng và tin cậy |

Phân đoạn theo runtime, template version, environment, mức độ kinh nghiệm và loại workload. Ví dụ, những lần tạo API nội bộ không nên bị trộn với những lần tạo dịch vụ production có kiểm soát nghiêm ngặt rồi so trung bình thời gian hoàn tất.

**Đừng chỉ tối ưu tỷ lệ “compliant” trên giấy:** nếu mọi team đều phải xin ngoại lệ hoặc sửa nhiều file sau khi scaffold, mặc định có thể đang sai với nhu cầu thực. Cần kết hợp dữ liệu policy, tickets, thời gian hoàn thành và phản hồi trực tiếp.

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Mặc định chỉ nằm trong portal | Người dùng gọi API/CLI có thể vượt qua | Kiểm tra tại API và lớp thực thi có thẩm quyền |
| Chọn một profile cho mọi workload | Thiếu tài nguyên hoặc cấu hình thừa | Phân loại use case và cung cấp profile có giải thích |
| Copy securityContext mà không kiểm tra ứng dụng | Pod lỗi quyền hoặc không ghi được file tạm | Chạy bài thử end-to-end cho template với image thật |
| “Nội bộ” nên không cần auth | Rủi ro truy cập giữa các hệ thống/team | Phân quyền và bảo vệ dữ liệu theo threat model |
| Chỉ có tài liệu dạng hình ảnh | Không thể copy/thử; nhanh lỗi thời | Cung cấp lệnh, đầu ra, kiểm tra và version |
| Dùng placeholder không chú thích | Người học chạy lệnh và fail vô nghĩa | Ghi rõ trường nào cần thay, ví dụ output và điều kiện |
| Tài liệu hứa READY khi mới tạo repo | Người dùng hiểu sai trạng thái | Định nghĩa DoD theo từng giai đoạn |
| Không có negative tests | Policy chỉ được tuyên bố, không được chứng minh | Thử input bất hợp lệ trên môi trường cô lập |
| Tắt policy khi có lỗi | Rủi ro chuyển từ dev sang production | Sửa nguyên nhân; ngoại lệ phải có phê duyệt/audit |
| Không kiểm tra tài liệu khi nâng template | Quickstart trôi xa cấu hình thật | Gắn docs verification vào release pipeline |
| Chỉ đếm lượt tạo repo | Không thấy việc người dùng vẫn mắc kẹt | Đo từ yêu cầu tới first healthy deployment |
| Không có owner của docs và golden path | Không ai sửa nội dung hỏng | Gắn owner, lịch review, backlog và kênh hỗ trợ |

## 14. Checklist công bố golden path với mặc định an toàn

### Kiểm tra mặc định

- [ ] Use case, loại workload, môi trường và mức rủi ro được định nghĩa rõ.
- [ ] Có bảng effective defaults; người dùng biết phần nào được sửa và phần nào bị policy chặn.
- [ ] Owner, quyền người yêu cầu, quota và phân loại dữ liệu được kiểm tra trước provisioning.
- [ ] Template tạo được repo có test, CI/CD, deployment descriptor, catalog và runbook.
- [ ] Mặc định security/runtime đã thử với image và ứng dụng thực, không chỉ xem cấu hình.
- [ ] Secret được cấp qua cơ chế được hỗ trợ; không có plaintext trong Git, API output hay logs.
- [ ] Quyền, network, resource, health và rollout được kiểm tra ở nơi thực thi.
- [ ] CI có report kiểm thử, scan, artifact digest; CD dùng đúng artifact đã được xác minh.
- [ ] Có link tới dashboard, logs, deployment và owner trong catalog.
- [ ] Có cơ chế ngoại lệ với người phê duyệt, audit, phạm vi và thời hạn khi cần.

### Kiểm tra tài liệu thực hành

- [ ] Quickstart có mục tiêu, điều kiện tiên quyết và phiên bản được hỗ trợ.
- [ ] Tất cả placeholder được giải thích; không sử dụng credential thật.
- [ ] Mỗi bước có hành động cụ thể, kết quả mong đợi và cách tự kiểm tra.
- [ ] Có các trường hợp lỗi phổ biến, cách chẩn đoán và đường leo thang.
- [ ] Có cách xác minh cấu hình an toàn và trạng thái deployment thực tế.
- [ ] Có bài thử dương tính và âm tính trong môi trường cô lập.
- [ ] Snippet/lệnh có thể chạy được được kiểm tra tự động khi phù hợp.
- [ ] Tài liệu, template, API/policy và version được phát hành đồng bộ.
- [ ] Có quy trình dọn tài nguyên thử an toàn và kiểm soát chi phí.
- [ ] Có chỉ số hoàn tất và phản hồi người dùng để cải tiến.

## 15. Bài tập thực hành tự kiểm tra

### Tình huống A — Mặc định an toàn

Một nhóm muốn tạo worker xử lý các sự kiện từ queue để cập nhật tồn kho. Họ dùng golden path HTTP API nhưng tự xóa readiness và mở quyền đọc toàn bộ secret store để “chạy cho nhanh”.

Hãy thiết kế lại yêu cầu theo **worker golden path**:

1. Đề xuất input bắt buộc, default và policy về queue, owner, identity, resource profile, secret reference, môi trường.
2. Nêu những tín hiệu sức khỏe phù hợp với worker (queue lag, processing duration, retry/dead-letter, khả năng kết nối) và lý do không dùng máy móc HTTP readiness.
3. Viết ba negative test: thiếu owner, vượt quota, yêu cầu quyền secret quá rộng.
4. Chỉ ra cách thông báo lỗi giúp developer sửa cấu hình mà không cần cấp quyền admin.
5. Nêu bằng chứng dùng để xác nhận worker có thể nhận và xử lý một message thử một cách an toàn.

### Tình huống B — Biến tài liệu thành bằng chứng

Một README hiện chỉ ghi: “Chạy build, triển khai lên dev, kiểm tra dashboard”. Hãy viết lại thành quickstart có:

- Điều kiện tiên quyết và phiên bản template.
- Lệnh hoặc thao tác cụ thể cho build, test và deploy.
- Kết quả mong đợi cho từng bước và điều kiện pass/fail.
- Hai lỗi thường gặp cùng cách xác minh nguyên nhân.
- Một bước kiểm tra runtime policy và một bước kiểm tra telemetry.
- Cơ chế dọn môi trường thử và cách báo tài liệu lỗi thời.

**Tiêu chí đạt:** một người mới có đủ thông tin để đi từ trạng thái ban đầu đến kết quả khỏe, có thể giải thích tại sao cấu hình an toàn, và biết phải làm gì nếu kết quả thực tế khác tài liệu.

## Kết luận

Trong một **Internal Developer Platform** vận hành như sản phẩm nội bộ, golden path phải cung cấp **mặc định an toàn được thực thi và kiểm chứng**, cùng **tài liệu dẫn người dùng đến kết quả tự xác minh được**. Service catalog, template, self-service API, provisioning, CI/CD, chính sách bảo vệ và telemetry đều phải chia sẻ hợp đồng và metadata nhất quán. Mặc định đúng giúp developer tránh quyết định lặp lại không cần thiết; tài liệu đúng giúp họ làm việc độc lập và hiểu cách phục hồi. Cả hai cần có owner, version, kiểm thử và phản hồi để tiếp tục phù hợp khi nhu cầu, công cụ và hệ thống thay đổi.


