# Theo dõi phiên bản và sức khỏe của ứng dụng qua nhiều môi trường

## Cần biết ứng dụng nào đang chạy phiên bản nào và có hoạt động tốt không

Trong một Internal Developer Platform (IDP), cùng một ứng dụng có thể được triển khai ở nhiều môi trường như development, test, staging và production. Mỗi môi trường có thể chạy một phiên bản khác nhau, dùng cấu hình và dependency khác nhau, đồng thời phục vụ một nhóm người dùng khác nhau. Khi xảy ra lỗi, đội phát triển và vận hành cần nhanh chóng trả lời: phiên bản nào đang chạy ở đâu, được tạo từ commit nào, triển khai lúc nào, thay đổi gì so với môi trường trước và tình trạng hiện tại có đáp ứng yêu cầu hay không?

Theo dõi phiên bản và sức khỏe ứng dụng giúp nối thông tin từ quá trình build, phát hành, triển khai tới hoạt động runtime. Đây không chỉ là việc hiển thị tag image hoặc đèn xanh/đỏ trên dashboard. Nền tảng cần liên kết được artifact đã build với lần triển khai, môi trường, cấu hình hiệu lực, tín hiệu vận hành và lịch sử thay đổi.

Khả năng này hỗ trợ nhiều công việc:

- Xác định chính xác phiên bản đang phục vụ ở từng môi trường.
- Kiểm tra một phiên bản có được promote qua các bước kiểm thử theo quy trình hay không.
- Phát hiện môi trường đang chạy artifact hoặc cấu hình lệch với trạng thái mong muốn.
- Nhận biết lỗi sau triển khai và xác định phiên bản hoặc thay đổi liên quan.
- So sánh sức khỏe giữa các môi trường để phát hiện vấn đề chỉ xuất hiện ở staging hoặc production.
- Quyết định tiếp tục rollout, tạm dừng, rollback hoặc chuyển sang điều tra.
- Cung cấp cho lập trình viên một nơi để xem trạng thái release, dashboard, log, trace và hướng dẫn xử lý.

Trong phạm vi DEVOPS_INTERNAL_DEVELOPER_PLATFORM, năng lực theo dõi này là một phần của sản phẩm nội bộ: service catalog cung cấp danh tính dịch vụ và owner; hệ thống triển khai cung cấp lịch sử release; runtime và observability cung cấp trạng thái thực tế; Portal hoặc API trình bày thông tin theo ngữ cảnh người dùng.

## Phân biệt phiên bản ứng dụng, artifact, release và deployment

Các khái niệm này thường bị dùng thay thế cho nhau, nhưng mỗi khái niệm mô tả một phần khác nhau của vòng đời phần mềm.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Source revision | Phiên bản mã nguồn được xác định trong hệ thống quản lý mã | Git commit `a1b2c3d` |
| Build | Một lần thực hiện quy trình tạo artifact từ source và cấu hình build | CI run `build-4812` |
| Artifact | Đầu ra bất biến của build có thể triển khai | Container image digest `sha256:...` |
| Application version | Phiên bản sản phẩm hoặc dịch vụ được công bố theo quy ước | `orders-api 2.8.0` |
| Release | Một tập hợp thay đổi hoặc artifact được chuẩn bị để đưa tới người dùng/môi trường | Release `orders-api-2026.12.01` |
| Deployment | Một lần đưa artifact và cấu hình vào một môi trường cụ thể | Deploy `dep-921` lên production |
| Runtime instance | Workload hoặc tiến trình đang chạy artifact trong môi trường | Kubernetes Deployment/ReplicaSet/Pod |
| Configuration revision | Phiên bản cấu hình áp dụng cho deployment | Config revision `cfg-37` |

Một release có thể chứa nhiều service hoặc artifact. Một artifact có thể được triển khai nhiều lần ở các môi trường khác nhau. Một deployment có thể tạo hoặc cập nhật nhiều runtime instance. Vì vậy, chỉ lưu trường `version: 2.8.0` trên service là chưa đủ để biết môi trường nào đang chạy image nào và lần triển khai nào đã tạo ra trạng thái đó.

Nên lưu các định danh liên kết: service ID, source revision, build ID, artifact digest, release ID, deployment ID, environment ID và configuration revision. Khi có sự cố, những liên kết này giúp lần từ runtime trở lại đúng build và commit.

### Không dùng tag có thể thay đổi làm bằng chứng phiên bản duy nhất

Container image tag như `latest`, `staging` hoặc `release` có thể được trỏ sang image khác theo thời gian. Nếu deployment chỉ ghi tag, việc xác định chính xác artifact đang chạy sẽ khó khăn.

Nên dùng image digest hoặc một định danh artifact bất biến làm tham chiếu thực thi. Tag vẫn hữu ích cho người dùng và quy trình release, nhưng metadata triển khai cần lưu digest thực tế đã được runtime kéo về. Ví dụ:

```text
Image tag: registry.example.com/commerce/orders-api:2.8.0
Image digest: registry.example.com/commerce/orders-api@sha256:8b7f...
Source revision: a1b2c3d4e5f6
Build ID: build-4812
```

Nếu tag `2.8.0` bị ghi đè do lỗi quy trình, digest vẫn giúp xác định image thực sự được triển khai. Chính sách phát hành nên hạn chế ghi đè tag đã công bố và xác minh digest trong quá trình deploy.

## Mô hình theo dõi xuyên suốt các môi trường

### Service là định danh ổn định, deployment là trạng thái theo môi trường

Một service như `orders-api` có thể có deployment riêng trong development, staging và production. Service ID nên ổn định để liên kết catalog, owner, API và dependency. Deployment cần gắn với environment cụ thể và ghi nhận artifact, cấu hình, thời gian cùng kết quả rollout.

Mô hình khái niệm:

```mermaid
flowchart TD
    S[Service: orders-api] --> D1[Deployment: development]
    S --> D2[Deployment: staging]
    S --> D3[Deployment: production]
    B[Build: build-4812] --> A[Artifact digest]
    A --> D1
    A --> D2
    A --> D3
    C1[Config revision dev] --> D1
    C2[Config revision staging] --> D2
    C3[Config revision prod] --> D3
    D1 --> H1[Runtime health]
    D2 --> H2[Runtime health]
    D3 --> H3[Runtime health]
    H1 --> O[Observability và release view]
    H2 --> O
    H3 --> O
```

Sơ đồ thể hiện một artifact có thể được promote qua nhiều môi trường, trong khi cấu hình môi trường có thể khác nhau. Nền tảng cần biết cả artifact và cấu hình hiệu lực để so sánh đúng.

### Phân biệt trạng thái triển khai và sức khỏe ứng dụng

Một deployment có thể hoàn tất về mặt điều phối nhưng ứng dụng vẫn không khỏe. Ví dụ, Kubernetes đã tạo đủ Pod nhưng ứng dụng không kết nối được database. Ngược lại, ứng dụng vẫn có thể trả lời request trong lúc rollout chưa hoàn tất vì các replica cũ còn phục vụ.

Nên theo dõi ít nhất hai nhóm trạng thái:

- **Deployment state**: request triển khai đã được nhận, đang rollout, hoàn tất, thất bại hay bị hủy.
- **Application health**: ứng dụng có sẵn sàng phục vụ, có lỗi, suy giảm hay không khả dụng theo các tín hiệu runtime.

Có thể thêm trạng thái **release decision** để biểu diễn việc một phiên bản được phép tiếp tục qua gate hay cần tạm dừng. Ba nhóm trạng thái này có liên quan nhưng không nên gộp thành một trường `status` duy nhất.

Ví dụ, deployment state là `SUCCEEDED`, application health là `DEGRADED` vì tỷ lệ lỗi tăng sau triển khai. Đây là tình huống cần điều tra hoặc rollback dù hệ thống triển khai đã hoàn thành các bước của nó.

## Ghi nhận phiên bản và nguồn gốc artifact

### Liên kết source, build và artifact

Để truy vết một phiên bản đang chạy, Platform cần thu thập metadata từ hệ thống quản lý mã và CI:

- Repository và service ID.
- Commit SHA hoặc source revision.
- Nhánh hoặc tag dùng để khởi tạo build.
- Build pipeline ID, lần chạy và thời điểm.
- Phiên bản compiler, runtime, dependency và công cụ build quan trọng.
- Artifact name, version, registry và digest.
- Kết quả test, scan và policy gate.
- SBOM hoặc provenance reference nếu quy trình yêu cầu.

Không phải mọi trường đều cần hiển thị cho mọi người dùng, nhưng metadata đủ để điều tra phải được lưu và liên kết với release/deployment.

### Build một lần, promote cùng artifact

Một quy trình đáng tin cậy thường build artifact một lần rồi promote cùng digest qua development, staging và production. Nếu mỗi môi trường tự build lại từ branch, artifact có thể khác nhau do dependency, thời điểm hoặc toolchain thay đổi. Khi production có lỗi, nhóm khó biết khác biệt đến từ mã nguồn hay quá trình build.

Mô hình build once, promote many giúp tách hai loại thay đổi:

- Artifact ứng dụng giữ nguyên giữa các môi trường.
- Cấu hình môi trường, secret reference, endpoint và giới hạn runtime được cung cấp theo môi trường.

Điều này không có nghĩa mọi môi trường phải có cấu hình giống nhau. Development có thể dùng dependency giả lập, staging dùng sandbox và production dùng dịch vụ thật. Điều cần giữ là artifact được xác định rõ, còn cấu hình được quản lý và truy vết riêng.

### Lưu provenance và bằng chứng kiểm tra

Provenance mô tả artifact được tạo ra từ đâu, bằng quy trình nào và dưới điều kiện nào. Nó có thể liên kết source revision, builder identity, pipeline run, dependency metadata và chữ ký artifact.

Khi triển khai, hệ thống có thể kiểm tra:

- Artifact đến từ registry được phép.
- Digest khớp với artifact đã qua build/test gate.
- Chữ ký hoặc provenance hợp lệ nếu policy yêu cầu.
- Scan và policy result còn đáp ứng ngưỡng phát hành.
- Release được phê duyệt cho môi trường đích.

Không nên chỉ tin một nhãn `approved: true` do client gửi. Quyết định phát hành cần được xác minh từ hệ thống có thẩm quyền và ghi lại bằng reference hoặc snapshot có thể truy xuất.

## Mô hình dữ liệu theo dõi phiên bản qua môi trường

Một record deployment có thể chứa những trường như:

```yaml
apiVersion: platform.example.io/v1
kind: DeploymentRecord
metadata:
  id: dep-921
  serviceId: orders-api
  environmentId: production
spec:
  releaseId: orders-api-2026.12.01
  source:
    repository: commerce/orders-api
    commit: a1b2c3d4e5f6
    buildId: build-4812
  artifact:
    image: registry.example.com/commerce/orders-api
    tag: 2.8.0
    digest: sha256:8b7f...
  configuration:
    revision: cfg-37
  rollout:
    strategy: canary
    startedAt: "2026-12-01T03:00:00Z"
    completedAt: null
  status:
    deployment: PROGRESSING
    health: UNKNOWN
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Metadata cần phân biệt dữ liệu mong muốn với dữ liệu quan sát được. `spec` có thể mô tả artifact và cấu hình được yêu cầu; trạng thái thực tế nên được cập nhật từ controller, deployment system hoặc runtime inventory. Không nên để client tự ghi trạng thái sức khỏe thành `HEALTHY`.

### Theo dõi trạng thái mong muốn và trạng thái thực tế

Một deployment controller có thể nhận desired state, áp dụng cấu hình và quan sát actual state. Hai trạng thái có thể tạm thời khác nhau trong lúc rollout hoặc khi có drift.

Ví dụ:

- Desired digest là image `sha256:new`.
- Runtime vẫn có replica chạy `sha256:old`.
- Rollout đang thay thế từng replica.
- Sau khi đủ replica mới Ready và kiểm tra đạt, actual state hội tụ về desired state.

Nếu rollout bị kẹt, Platform cần hiển thị replica nào chưa sẵn sàng, sự kiện gần nhất và lý do có thể xác định. Chỉ báo `Deploying` chung chung mà không có tiến độ sẽ làm tăng thời gian chẩn đoán.

## Theo dõi sức khỏe ứng dụng từ nhiều tín hiệu

### Health không chỉ là Pod Ready

Trạng thái `Ready` của Pod hoặc VM cho biết một số điều kiện ở lớp runtime đã đạt. Nó không chứng minh toàn bộ chức năng nghiệp vụ hoạt động tốt. Ứng dụng có thể trả lời HTTP 200 cho health endpoint nhưng mọi request tạo đơn hàng đều lỗi vì database hết connection.

Đánh giá sức khỏe nên kết hợp nhiều lớp:

| Lớp | Tín hiệu | Ví dụ câu hỏi |
|---|---|---|
| Infrastructure | Node, VM, cluster, network và storage | Runtime có đủ tài nguyên và kết nối không? |
| Workload | Replica, process, container restart, scheduling | Đúng số instance có đang chạy không? |
| Application | Liveness, readiness, startup probe, health endpoint | Ứng dụng có thể nhận request không? |
| Dependency | Database, cache, queue, API bên ngoài | Các phụ thuộc bắt buộc có đáp ứng không? |
| Traffic | Request rate, latency, error rate | Người dùng đang trải nghiệm điều gì? |
| Business | Tỷ lệ hoàn tất giao dịch hoặc tác vụ | Chức năng quan trọng có hoạt động đúng không? |

Một health view hữu ích cho biết tín hiệu nào được dùng, ngưỡng nào áp dụng và thời điểm dữ liệu được cập nhật. Nếu dependency tùy chọn không khả dụng, ứng dụng có thể vẫn ở trạng thái `DEGRADED` thay vì `UNAVAILABLE`, tùy định nghĩa của dịch vụ.

### Liveness, readiness và startup probe

Ba loại probe thường dùng trong Kubernetes có mục đích khác nhau:

- **Startup probe** cho biết ứng dụng đã hoàn tất khởi động chưa. Nó giúp ứng dụng khởi động chậm không bị liveness probe kết luận lỗi quá sớm.
- **Liveness probe** cho biết process có cần được khởi động lại hay không. Liveness không nên thất bại chỉ vì một dependency bên ngoài tạm thời không khả dụng, nếu restart liên tục không giúp phục hồi.
- **Readiness probe** cho biết instance có nên nhận traffic hay chưa. Readiness có thể kiểm tra những dependency bắt buộc cho chức năng phục vụ.

Ví dụ cấu hình giản lược:

```yaml
containers:
  - name: orders-api
    image: registry.example.com/commerce/orders-api@sha256:8b7f...
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
```

Đây là ví dụ; endpoint và ngưỡng phải phù hợp với ứng dụng. Health endpoint không nên thực hiện truy vấn nặng hoặc tạo tải lớn mỗi lần probe. Nếu readiness kiểm tra quá nhiều dependency tùy chọn, một sự cố nhỏ có thể loại toàn bộ instance khỏi traffic và làm vấn đề nghiêm trọng hơn.

### Golden signals và RED/USE

Để theo dõi sức khỏe runtime, có thể kết hợp các phương pháp quan sát:

- **Golden signals**: latency, traffic, errors và saturation.
- **RED** cho service xử lý request: Rate, Errors và Duration.
- **USE** cho tài nguyên: Utilization, Saturation và Errors.

Ví dụ với `orders-api`, cần theo dõi request rate, tỷ lệ HTTP 5xx, p95/p99 latency, số request đang chờ, CPU/memory, connection pool database và consumer lag nếu có xử lý message. Một dashboard chỉ có CPU và memory có thể bỏ sót việc API trả lỗi hoặc latency tăng dù tài nguyên chưa bão hòa.

### Sức khỏe tổng hợp cần có giải thích

Portal có thể hiển thị trạng thái tổng hợp như `HEALTHY`, `DEGRADED`, `UNAVAILABLE` hoặc `UNKNOWN`. Trạng thái tổng hợp phải dựa trên quy tắc được công bố:

- `HEALTHY`: các tín hiệu bắt buộc nằm trong ngưỡng và dữ liệu đủ mới.
- `DEGRADED`: một số tín hiệu hoặc dependency có vấn đề nhưng dịch vụ vẫn cung cấp được một phần chức năng.
- `UNAVAILABLE`: chức năng chính không thể phục vụ theo định nghĩa của service.
- `UNKNOWN`: thiếu dữ liệu, telemetry mất hoặc chưa đủ điều kiện kết luận.

Không nên hiển thị `HEALTHY` chỉ vì chưa có cảnh báo. Thiếu metric hoặc telemetry không gửi về có thể là dấu hiệu hệ thống giám sát đang hỏng. Trạng thái cần kèm timestamp, nguồn dữ liệu và lý do để người dùng đánh giá độ tin cậy.

## Theo dõi telemetry và liên kết với phiên bản

### Gắn metadata nhất quán

Log, metric và trace cần có các thuộc tính giúp lọc theo service và deployment. Những thuộc tính hữu ích gồm:

- `service.name` hoặc service ID ổn định.
- `service.version` hoặc application version.
- `deployment.environment.name`.
- `deployment.id` hoặc release ID.
- `service.instance.id` cho instance cụ thể.
- `git.commit` hoặc source revision khi phù hợp.
- `container.image.digest` hoặc artifact digest.
- `team` hoặc owner reference nếu policy cho phép.

OpenTelemetry Semantic Conventions cung cấp tên thuộc tính chuẩn cho nhiều thông tin resource và service. Dùng convention nhất quán giúp hệ thống observability liên kết trace, log và metric mà không phải viết mapping riêng cho từng service. Những thuộc tính tùy biến cần có quy ước và tránh dùng cardinality quá cao cho metric labels.

Không nên đưa request ID, user ID hoặc commit SHA làm label của mọi metric nếu chúng tạo ra hàng triệu chuỗi thời gian. Những giá trị có cardinality cao phù hợp hơn với log hoặc trace attributes. Metric nên dùng tập nhãn có giới hạn như service, environment, region và deployment channel.

### Kết nối release event với telemetry

Khi một deployment bắt đầu hoặc hoàn tất, hệ thống có thể phát release event chứa service ID, environment, artifact digest, commit, deployment ID và thời gian. Dashboard có thể đánh dấu thời điểm deploy trên biểu đồ latency/error rate.

Nhờ đó, khi tỷ lệ lỗi tăng sau 14:05, người vận hành có thể thấy production vừa chuyển sang digest mới lúc 14:03. Đây là tín hiệu để điều tra, không tự động chứng minh deployment là nguyên nhân. Cần so sánh với thay đổi dependency, traffic, cấu hình và sự kiện hạ tầng cùng thời điểm.

### Liên kết log, metric và trace

Một trace ID trong log giúp chuyển từ lỗi của một request sang trace phân tán. Trace có thể chỉ ra request đi qua `orders-api`, `catalog-api` và database adapter. Kết hợp deployment metadata giúp xác định span nào chạy trên phiên bản mới.

Khi có lỗi, người dùng nên đi từ trang service hoặc deployment tới:

- Dashboard sức khỏe của service trong môi trường.
- Log được lọc theo service, deployment và thời gian.
- Trace của request lỗi nếu có.
- Sự kiện deploy, rollout và policy decision.
- Runbook và owner chịu trách nhiệm.

Không hiển thị dữ liệu nhạy cảm trong dashboard hoặc trace. Quyền truy cập telemetry cần theo cùng ranh giới service, team và environment.

## So sánh phiên bản giữa các môi trường

### Kiểm tra artifact có được promote nhất quán không

Một trang release view nên cho thấy cùng release đang ở đâu:

| Môi trường | Artifact digest | Config revision | Deployment | Health |
|---|---|---|---|---|
| Development | `sha256:8b7f...` | `cfg-dev-12` | `dep-901` | `HEALTHY` |
| Staging | `sha256:8b7f...` | `cfg-stg-18` | `dep-914` | `HEALTHY` |
| Production | `sha256:51aa...` | `cfg-prod-37` | `dep-921` | `DEGRADED` |

Bảng minh họa cho thấy staging và development đang dùng cùng artifact, còn production chạy digest khác và có sức khỏe suy giảm. Đây là dấu hiệu cần kiểm tra release history và kế hoạch promote. Cấu hình khác nhau giữa môi trường là bình thường nếu đã được khai báo và kiểm soát; điều cần phát hiện là khác biệt ngoài dự kiến.

### Phát hiện drift

Drift là sự khác biệt giữa trạng thái mong muốn và trạng thái thực tế hoặc giữa các môi trường mà lẽ ra phải tuân theo cùng một baseline. Ví dụ:

- Production chạy image digest khác với release được phê duyệt.
- Một environment chưa nhận được configuration revision mới.
- Runtime có replica hoặc resource limit khác với khai báo.
- Một dependency đang trỏ tới endpoint không đúng môi trường.
- Một service chưa có version metadata hoặc owner.

Không phải mọi khác biệt đều là lỗi. Production có thể cần số replica, quota hoặc secret khác staging. Nên định nghĩa baseline theo loại môi trường và so sánh các thuộc tính cần nhất quán như artifact, policy version, runtime version hoặc cấu hình bảo mật.

### Theo dõi promotion và release gate

Release có thể đi qua các gate như build/test, security scan, staging verification, approval và production rollout. Mỗi gate cần lưu kết quả, người hoặc hệ thống ra quyết định, thời điểm và bằng chứng.

Ví dụ:

1. Artifact được build từ commit đã review.
2. Unit/integration test và security scan đạt.
3. Artifact được triển khai lên staging.
4. Smoke test, integration check và tiêu chí SLO đạt trong khoảng quan sát.
5. Approver hoặc policy cho phép promote.
6. Cùng digest được triển khai lên production theo chiến lược rollout.
7. Health metrics tiếp tục được theo dõi sau khi rollout hoàn tất.

Một gate đạt ở staging không bảo đảm production chắc chắn khỏe vì traffic, dữ liệu và dependency có thể khác. Tuy vậy, cùng artifact và các kiểm tra có hệ thống giúp giảm biến số và tăng khả năng truy vết.

## Chiến lược rollout và quyết định tiếp tục hay rollback

### Rolling update

Rolling update thay thế instance theo từng phần để duy trì năng lực phục vụ. Cần theo dõi số replica mới sẵn sàng, số replica cũ còn hoạt động, thời gian rollout và lỗi trong quá trình thay thế.

Rolling update phù hợp với nhiều service stateless, nhưng cần tương thích giữa phiên bản cũ và mới trong thời gian chuyển tiếp. Thay đổi schema database hoặc message contract cần chiến lược tương thích để hai phiên bản có thể cùng chạy.

### Blue-green deployment

Blue-green duy trì hai môi trường hoặc nhóm instance, một đang phục vụ và một nhận phiên bản mới. Sau khi kiểm tra, traffic được chuyển sang nhóm mới. Cách này giúp chuyển đổi nhanh và có thể quay lại nhóm cũ nếu điều kiện cho phép, nhưng cần thêm capacity và quản lý trạng thái dữ liệu.

### Canary rollout

Canary đưa phiên bản mới tới một tỷ lệ nhỏ traffic hoặc một nhóm người dùng trước. Hệ thống so sánh latency, error rate, saturation và chỉ số nghiệp vụ giữa canary với baseline. Nếu các tín hiệu nằm trong ngưỡng, rollout tăng dần; nếu vượt ngưỡng, tạm dừng hoặc rollback.

Canary cần kiểm soát traffic split, sample size và khoảng quan sát. Nếu lưu lượng quá thấp, một tỷ lệ lỗi tăng có thể chưa đủ dữ liệu để kết luận. Nếu canary và baseline nhận loại traffic khác nhau, so sánh có thể sai lệch.

### Tự động rollback cần dựa trên tín hiệu có chất lượng

Rollback có thể được kích hoạt bởi:

- Readiness hoặc smoke test thất bại.
- Error rate vượt ngưỡng trong khoảng thời gian đủ dài.
- Latency p95/p99 tăng vượt giới hạn.
- Tỷ lệ giao dịch nghiệp vụ thất bại tăng.
- Saturation hoặc queue lag vượt ngưỡng.
- Policy hoặc security check phát hiện điều kiện nghiêm trọng.

Không nên tự động rollback chỉ vì một metric dao động ngắn hoặc telemetry bị mất. Cần dùng cửa sổ quan sát, ngưỡng và điều kiện xác nhận phù hợp. Nếu không có đủ dữ liệu, trạng thái nên là `UNKNOWN` hoặc `NEEDS_REVIEW`, không giả định khỏe.

Rollback cũng không phải lúc nào cũng an toàn. Database migration có thể không tương thích ngược; message đã phát có thể mang schema mới; dữ liệu có thể đã thay đổi. Cần thiết kế expand-and-contract migration, tương thích schema và phương án phục hồi dữ liệu trước khi dựa vào rollback ứng dụng.

## SLO, cảnh báo và sức khỏe theo môi trường

### Theo dõi mục tiêu dịch vụ thay vì chỉ đếm lỗi

Service Level Indicator (SLI) là phép đo một khía cạnh chất lượng, ví dụ tỷ lệ request thành công hoặc latency. Service Level Objective (SLO) là mục tiêu cho SLI trong một cửa sổ thời gian. Ví dụ, một API có thể đặt mục tiêu 99,9% request thành công trong 30 ngày hoặc p95 latency dưới một ngưỡng đã chọn.

SLO cần phản ánh chức năng quan trọng và đối tượng người dùng. Không phải mọi endpoint đều có cùng yêu cầu. Health endpoint nội bộ có thể không đại diện cho chất lượng giao dịch tạo đơn hàng.

### Phân biệt môi trường và mục đích cảnh báo

Development có thể chấp nhận downtime ngắn trong lúc người dùng thử nghiệm. Production thường cần cảnh báo theo mức ảnh hưởng và SLO. Staging cần cảnh báo giúp xác định release gate nhưng không nhất thiết gửi cùng mức paging như production.

Nên gắn environment vào metric và dashboard, đồng thời định nghĩa routing alert theo môi trường và mức độ nghiêm trọng. Tránh gửi cảnh báo production tới kênh thử nghiệm hoặc tạo quá nhiều alert ít hành động khiến người vận hành bỏ qua.

### Error budget và quyết định phát hành

Error budget biểu diễn phần độ tin cậy còn có thể sử dụng trong một cửa sổ SLO. Nếu service tiêu thụ error budget nhanh, tổ chức có thể giảm tốc độ phát hành tính năng và ưu tiên ổn định. Đây là quyết định sản phẩm/vận hành cần có quy tắc rõ, không nên tự động chặn mọi release chỉ dựa trên một chỉ số đơn lẻ.

Release gate có thể xem xét SLO, error budget, incident đang mở và sức khỏe dependency trước khi promote. Các điều kiện cần công bố để nhóm phát triển hiểu vì sao release được tiếp tục hoặc tạm dừng.

## Dashboard và trải nghiệm theo dõi trong Portal

Một trang theo dõi ứng dụng qua nhiều môi trường nên giúp người dùng bắt đầu từ câu hỏi, không bắt đầu từ danh sách metric thô.

### Trang tổng quan service

Trang service có thể hiển thị:

- Owner, tier, mô tả và liên kết catalog.
- Phiên bản hiện tại ở từng môi trường.
- Artifact digest, commit và release ID.
- Deployment state và application health riêng biệt.
- Thời điểm triển khai gần nhất và người/hệ thống khởi tạo.
- SLO, error budget và cảnh báo quan trọng.
- Dependency và trạng thái sức khỏe liên quan.
- Dashboard, log, trace, runbook và kênh hỗ trợ.

### Trang deployment/release

Trang deployment nên cung cấp timeline gồm request, approval, rollout, verification và kết quả. Người dùng cần biết:

- Artifact và config revision nào được triển khai.
- Môi trường và workload mục tiêu.
- Chiến lược rollout và tiến độ.
- Số instance mới/hiện tại sẵn sàng.
- Các gate đã đạt hoặc chưa đạt.
- Metric trước và sau triển khai.
- Quyết định tiếp tục, pause hoặc rollback.

### Trạng thái cần giải thích được

Không nên chỉ hiển thị một badge `RED` hoặc `GREEN`. Hãy cho biết tín hiệu nào làm trạng thái chuyển đổi, ngưỡng áp dụng, thời điểm cập nhật và hành động gợi ý. Nếu dữ liệu telemetry mất, cần hiển thị `UNKNOWN` hoặc cảnh báo về độ mới thay vì tiếp tục dùng trạng thái cũ mà không giải thích.

## Bảo mật và quyền truy cập thông tin runtime

Thông tin phiên bản và sức khỏe có thể tiết lộ kiến trúc, lỗ hổng, endpoint hoặc trạng thái hệ thống. Portal và API cần áp dụng quyền theo service, team, environment và vai trò.

Các nguyên tắc gồm:

- Người dùng chỉ xem chi tiết service và môi trường trong phạm vi được phép.
- Production log, trace và deployment event có thể cần quyền cao hơn metadata catalog chung.
- Không hiển thị secret, token, connection string hoặc dữ liệu cá nhân trong dashboard.
- Artifact registry và deployment controller cần xác minh nguồn artifact và quyền promote.
- Audit các thao tác deploy, pause, rollback, thay đổi config và override gate.
- Dùng workload identity có quyền tối thiểu cho collector và deployment agent.
- Giới hạn retention và truy cập telemetry theo chính sách dữ liệu.
- Tránh đưa thông tin nhạy cảm vào metric labels hoặc URL dashboard có thể chia sẻ rộng.

Một developer có thể được xem trạng thái tổng quan production của service mình nhưng không nhất thiết có quyền đọc toàn bộ log chứa dữ liệu khách hàng. Phân quyền cần áp dụng xuyên suốt các liên kết từ Portal tới hệ thống observability phía sau.

## Ví dụ xuyên suốt: theo dõi `orders-api` từ staging tới production

Nhóm `team-commerce` chuẩn bị phát hành `orders-api` phiên bản `2.8.0`.

**1. Build:** CI tạo artifact từ commit `a1b2c3d4e5f6`, chạy test và scan, sau đó publish image digest `sha256:8b7f...`. Build record liên kết source revision, pipeline run, SBOM và kết quả gate.

**2. Deploy staging:** Platform tạo deployment `dep-914` dùng digest đó và config revision `cfg-stg-18`. Rollout hoàn tất, readiness đạt và smoke test thành công. Dashboard staging ghi nhận release event để so sánh metric trước/sau.

**3. Đánh giá:** Trong cửa sổ quan sát, error rate, p95 latency và chỉ số tạo đơn hàng nằm trong ngưỡng. Policy gate và approver cho phép promote. Release view xác nhận staging đang chạy đúng digest được kiểm tra.

**4. Deploy production:** Platform tạo deployment `dep-921` dùng cùng digest `sha256:8b7f...` nhưng config revision `cfg-prod-37`. Canary nhận một tỷ lệ traffic nhỏ. Deployment state là `PROGRESSING`; application health ban đầu là `UNKNOWN` vì chưa đủ dữ liệu.

**5. Phát hiện suy giảm:** Sau khi traffic tăng, p95 latency và tỷ lệ lỗi database connection vượt ngưỡng. Portal hiển thị health `DEGRADED`, đánh dấu thời điểm deploy và liên kết trace/log. Nhóm phát hiện cấu hình connection pool trong production không phù hợp với tải.

**6. Quyết định:** Nếu thay đổi cấu hình có thể sửa an toàn, nhóm cập nhật config revision và tiếp tục rollout sau khi kiểm tra. Nếu lỗi gây ảnh hưởng lớn hoặc không thể khắc phục trong thời gian cho phép, rollout được pause và cân nhắc rollback. Quyết định và actor được ghi vào audit.

**7. Xác minh:** Sau khi sửa, hệ thống theo dõi metric, readiness, dependency và SLO trong cửa sổ đã định. Portal hiển thị artifact digest, config revision, deployment state và application health riêng biệt để nhóm xác nhận trạng thái thực tế.

Ví dụ này cho thấy cùng một artifact có thể được promote qua các môi trường, nhưng sức khỏe production vẫn cần được đánh giá từ traffic và dependency thực tế. Việc deploy thành công không đồng nghĩa release đã khỏe.

## Các chỉ số đánh giá chất lượng theo dõi

Đội Platform nên đo cả chất lượng dữ liệu và hiệu quả vận hành của khả năng theo dõi:

| Chỉ số | Ý nghĩa | Câu hỏi giúp trả lời |
|---|---|---|
| Version coverage | Tỷ lệ deployment có artifact digest và source revision | Có xác định được phiên bản đang chạy không? |
| Deployment traceability | Tỷ lệ deployment liên kết được tới build, release và actor | Có truy vết được nguồn gốc thay đổi không? |
| Health telemetry coverage | Tỷ lệ service có tín hiệu sức khỏe tối thiểu | Có đủ dữ liệu để đánh giá service không? |
| Telemetry freshness | Độ trễ từ lúc tín hiệu xảy ra tới lúc hiển thị | Dashboard có phản ánh trạng thái gần hiện tại không? |
| Mean time to detect | Thời gian từ khi sự cố bắt đầu tới khi được phát hiện | Hệ thống quan sát phát hiện vấn đề nhanh đến đâu? |
| Mean time to identify | Thời gian xác định phiên bản/thay đổi liên quan | Có tìm được nguyên nhân khả dĩ nhanh không? |
| Rollout failure rate | Tỷ lệ rollout thất bại hoặc phải pause/rollback | Chất lượng release và gate ra sao? |
| Drift detection coverage | Tỷ lệ drift quan trọng được phát hiện | Có nhìn thấy khác biệt ngoài dự kiến không? |
| Alert actionability | Tỷ lệ cảnh báo dẫn tới hành động hữu ích | Cảnh báo có nhiễu hoặc thiếu ngữ cảnh không? |

Không nên tối ưu MTTR chỉ bằng cách tự động rollback nhiều hơn. Cần xem xét tính chính xác của phát hiện, tác động tới người dùng và khả năng phục hồi thực tế. Tương tự, telemetry coverage cao không đảm bảo dữ liệu hữu ích nếu metric không gắn với service, environment và version.

## Những sai lầm thường gặp

- **Chỉ hiển thị application version**: không biết artifact digest hoặc commit thực tế. Hãy liên kết version với build, artifact và deployment.
- **Dùng tag mutable làm bằng chứng duy nhất**: tag có thể trỏ sang image khác. Hãy lưu digest bất biến.
- **Build lại ở từng môi trường**: artifact có thể khác nhau dù cùng source revision. Hãy build một lần và promote cùng artifact khi quy trình cho phép.
- **Gộp deployment state và health state**: rollout hoàn tất có thể bị hiểu nhầm là ứng dụng khỏe. Hãy theo dõi hai trạng thái riêng.
- **Coi Pod Ready là sức khỏe nghiệp vụ**: request vẫn có thể lỗi do dependency hoặc logic. Hãy kết hợp tín hiệu ứng dụng và business.
- **Không gắn telemetry với deployment/version**: khó xác định thay đổi nào trùng thời điểm sự cố. Hãy thêm metadata chuẩn và release event.
- **Dùng metric label cardinality cao**: commit hoặc request ID có thể làm hệ thống metric tăng chuỗi thời gian quá lớn. Hãy đặt giá trị chi tiết vào log/trace.
- **So sánh môi trường mà không có baseline**: khác biệt cấu hình hợp lệ bị coi là drift. Hãy định nghĩa thuộc tính nào cần giống nhau theo từng environment.
- **Rollback tự động theo một metric nhiễu**: có thể làm gián đoạn thêm. Hãy dùng cửa sổ quan sát và điều kiện có chất lượng.
- **Bỏ qua migration và compatibility**: rollback ứng dụng có thể không tương thích với schema hoặc message đã thay đổi. Hãy thiết kế chuyển đổi dữ liệu theo giai đoạn.
- **Hiển thị trạng thái cũ khi telemetry mất**: người dùng tưởng service vẫn khỏe. Hãy hiển thị độ mới và trạng thái `UNKNOWN` khi thiếu dữ liệu.
- **Công khai log production cho mọi người**: có thể lộ dữ liệu nhạy cảm. Hãy áp dụng quyền ở Portal và hệ thống observability.

## Checklist triển khai khả năng theo dõi phiên bản và sức khỏe

- [ ] Service ID và environment ID ổn định, được dùng nhất quán trong catalog và telemetry.
- [ ] Source revision, build ID, artifact digest, release ID và deployment ID được liên kết.
- [ ] Artifact được xác minh nguồn gốc và dùng digest bất biến khi triển khai.
- [ ] Desired state và actual state được phân biệt.
- [ ] Deployment state và application health được hiển thị riêng.
- [ ] Có health signal ở lớp infrastructure, workload, application, dependency và traffic phù hợp.
- [ ] Liveness, readiness và startup probe có mục đích cùng ngưỡng rõ ràng.
- [ ] Log, metric và trace có service/environment/version metadata nhất quán.
- [ ] Metric labels được kiểm soát cardinality; dữ liệu chi tiết dùng log/trace khi phù hợp.
- [ ] Release event được đánh dấu trên dashboard để đối chiếu với thay đổi telemetry.
- [ ] Có baseline để so sánh artifact và cấu hình giữa các môi trường.
- [ ] Rollout strategy, release gate, pause và rollback có điều kiện rõ ràng.
- [ ] SLO, alert routing và error budget phù hợp với mục đích từng môi trường.
- [ ] Portal cung cấp owner, trạng thái, thời điểm cập nhật, dashboard, log, trace và runbook.
- [ ] Quyền truy cập telemetry và audit phù hợp với độ nhạy của môi trường.
- [ ] Có chỉ số đo version coverage, health coverage, freshness và hiệu quả phát hiện.

Theo dõi phiên bản và sức khỏe qua nhiều môi trường giúp đội phát triển biết chính xác thay đổi nào đang chạy và đội vận hành hiểu hệ thống đang hoạt động ra sao. Khi artifact, deployment, cấu hình và telemetry được liên kết bằng định danh nhất quán, Platform có thể hỗ trợ promote có kiểm soát, phát hiện drift, điều tra sự cố và đưa ra quyết định rollout dựa trên bằng chứng. Người dùng nhận được một bức tranh rõ ràng từ commit tới runtime, thay vì phải ghép thông tin từ nhiều công cụ rời rạc.
