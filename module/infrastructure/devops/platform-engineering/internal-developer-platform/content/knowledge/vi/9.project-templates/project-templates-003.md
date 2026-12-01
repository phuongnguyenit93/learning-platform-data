# Sinh pipeline, tài liệu, thông tin catalog và cấu hình quan sát mặc định

## 1. Template dự án cần tạo ra một điểm khởi đầu có thể vận hành

Trong Internal Developer Platform (IDP), template dự án giúp lập trình viên khởi tạo dịch vụ theo một lộ trình đã được tổ chức kiểm chứng. Một template hữu ích không chỉ sinh vài tệp mã nguồn. Nó nên tạo ra bộ khung đủ để nhóm phát triển hiểu cách chạy ứng dụng, kiểm tra thay đổi, triển khai, đăng ký dịch vụ và quan sát hoạt động sau khi đưa vào môi trường.

Vì vậy, ngoài mã nguồn và cấu trúc thư mục, template có thể sinh đồng thời bốn nhóm đầu ra:

- **Pipeline:** cấu hình build, kiểm thử, kiểm tra bảo mật, đóng gói và triển khai.
- **Tài liệu:** README, hướng dẫn phát triển, thông tin cấu hình và runbook ban đầu.
- **Thông tin catalog:** metadata định danh dịch vụ, owner, loại workload, dependency và liên kết repository.
- **Cấu hình observability mặc định:** logging, metric, trace, health check, dashboard và cảnh báo cơ bản.

Các đầu ra này liên kết với nhau. Pipeline cần biết service ID và môi trường đích; catalog cần liên kết repository, owner và dashboard; tài liệu cần chỉ ra cách đọc log và xử lý lỗi; cấu hình observability cần gắn với tên dịch vụ và metadata nhất quán.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, template là một thành phần của golden path. Nó chuyển các quyết định nền tảng đã được chuẩn hóa thành một repository có thể bắt đầu sử dụng ngay, đồng thời tạo metadata để IDP tiếp tục quản lý dịch vụ qua vòng đời.

## 2. Xác định đầu vào và hợp đồng của template

Trước khi sinh tệp, template cần biết người dùng đang tạo loại workload nào và những thông tin nào được phép lựa chọn. Đầu vào nên có cấu trúc, được kiểm tra và có giá trị mặc định rõ ràng.

| Nhóm đầu vào | Ví dụ | Cách sử dụng |
|---|---|---|
| Định danh | Tên dịch vụ, mô tả, owner | Đặt tên repository, package, catalog entity và nhãn telemetry |
| Loại workload | HTTP API, worker, scheduled job | Chọn bộ tệp, pipeline và health check phù hợp |
| Runtime | Java, Node.js, Go và phiên bản được hỗ trợ | Sinh build step, dependency manifest và Dockerfile nếu cần |
| Môi trường | Development, staging, production | Chọn cấu hình triển khai và policy tương ứng |
| Resource profile | Small, standard, large | Tạo tham chiếu tới profile do nền tảng quản lý |
| Dependency | Database, queue, object storage | Sinh phần khai báo dependency và hướng dẫn kết nối |
| Quan sát | Mức telemetry hoặc dashboard mẫu | Chọn cấu hình logging, metric, trace và cảnh báo |

Không nên yêu cầu người dùng nhập lại thông tin IDP đã biết, chẳng hạn danh tính người đang đăng nhập hoặc nhóm mà họ được phép chọn. Nền tảng có thể điền từ identity provider hoặc ngữ cảnh project. Những trường như owner, loại dữ liệu hoặc mức độ quan trọng cần được xác thực ở server, kể cả khi biểu mẫu đã kiểm tra phía client.

Một hợp đồng đầu vào cần quy định:

- Tên trường, kiểu dữ liệu, trường bắt buộc và giới hạn giá trị.
- Giá trị mặc định và cách xử lý khi người dùng bỏ trống.
- Trường nào có thể chỉnh sửa sau khi tạo repository.
- Trường nào do nền tảng quản lý hoặc cần phê duyệt.
- Phiên bản schema đầu vào mà template hỗ trợ.

Giá trị do người dùng nhập phải được xử lý như dữ liệu không đáng tin cậy. Khi chèn vào tệp, cần escape theo định dạng đích; không ghép trực tiếp dữ liệu vào shell command hoặc biểu thức có thể thực thi.

## 3. Cấu trúc đầu ra của một project template

Một template dịch vụ HTTP có thể tạo ra cấu trúc minh họa như sau:

```text
order-status-api/
├── src/
├── tests/
├── deploy/
│   ├── base/
│   └── overlays/
│       ├── development/
│       └── production/
├── .platform/
│   ├── catalog-info.yaml
│   └── resource-profile.yaml
├── .ci/
│   └── pipeline.yaml
├── observability/
│   ├── dashboard.json
│   ├── alerts.yaml
│   └── instrumentation.yaml
├── docs/
│   ├── architecture.md
│   └── runbook.md
├── README.md
├── CONTRIBUTING.md
├── Dockerfile
└── .gitignore
```

Tên thư mục và định dạng thực tế phụ thuộc vào công cụ của tổ chức. Điều quan trọng là mỗi tệp có chủ đích, được liên kết với quy trình và có owner duy trì. Không nên sinh sẵn một số lượng lớn tệp chỉ để tạo cảm giác đầy đủ; mỗi thành phần cần có nội dung dùng được hoặc chỉ dẫn rõ ràng.

## 4. Sinh pipeline CI/CD ngay từ template

Pipeline đưa các bước kiểm tra và phát hành vào repository ngay khi được tạo. Người dùng không phải tự tìm một pipeline khác rồi ghép vào dự án.

### 4.1. Các giai đoạn thường có

Một pipeline cơ bản cho dịch vụ có thể gồm:

1. **Validate:** kiểm tra định dạng, cấu hình, manifest và metadata cần thiết.
2. **Build:** cài dependency và biên dịch hoặc đóng gói ứng dụng.
3. **Test:** chạy unit test, integration test phù hợp và tạo báo cáo.
4. **Security checks:** quét dependency, mã nguồn, secret và container image theo policy.
5. **Package:** tạo artifact bất biến, gắn version hoặc commit SHA.
6. **Publish:** lưu artifact vào registry được tổ chức quản lý.
7. **Deploy:** triển khai artifact vào môi trường được phép theo workflow chuẩn.
8. **Verify:** kiểm tra rollout, health endpoint và kết quả sau triển khai.

Không phải mọi workload cần tất cả các bước giống nhau. Worker xử lý nền có thể không có HTTP health endpoint; scheduled job có thể cần kiểm tra lịch chạy và quyền truy cập queue. Template nên chọn pipeline theo loại workload và cung cấp các bước phù hợp.

### 4.2. Ví dụ pipeline khái niệm

Đoạn YAML dưới đây minh họa thứ tự và mục đích các bước. Cú pháp cụ thể cần được chuyển sang CI/CD engine mà tổ chức đang sử dụng.

```yaml
pipeline:
  name: service-ci-cd
  triggers:
    - pull_request
    - push_to_default_branch
  stages:
    - name: validate
      steps:
        - validate-catalog-metadata
        - validate-deployment-manifests
    - name: build-and-test
      steps:
        - install-dependencies
        - build-application
        - run-unit-tests
        - publish-test-report
    - name: security
      steps:
        - scan-dependencies
        - scan-source
        - scan-container-image
    - name: package
      steps:
        - build-container
        - tag-with-commit-sha
        - push-to-approved-registry
    - name: deploy-development
      condition: default_branch_and_checks_passed
      steps:
        - deploy-immutable-artifact
        - verify-rollout
        - run-smoke-tests
```

Pipeline cần dùng artifact bất biến để cùng một bản build có thể được promotion qua các môi trường. Nếu mỗi môi trường build lại từ mã nguồn, artifact ở production có thể khác artifact đã kiểm thử ở staging.

### 4.3. Tích hợp với IDP và quyền triển khai

Template nên tạo pipeline gọi các API hoặc workflow chuẩn của IDP khi cần cấp tài nguyên và triển khai. Quyền không nên được nhúng bằng credential cá nhân trong repository. CI runner cần dùng workload identity hoặc service identity có quyền tối thiểu, giới hạn theo project, môi trường và hành động.

Các thay đổi nhạy cảm như triển khai production có thể yêu cầu approval, kiểm tra policy hoặc điều kiện release. Pipeline cần hiển thị rõ đang chờ ai phê duyệt và liên kết tới operation trong IDP. Template không nên tạo một đường triển khai vòng qua các guardrails của nền tảng.

### 4.4. Làm cho lỗi pipeline dễ hiểu

Các bước cần có tên rõ, log có thể truy cập và kết quả kiểm tra dễ đọc. Khi validation metadata thất bại, pipeline nên chỉ ra trường hoặc tệp liên quan. Khi quét dependency phát hiện rủi ro, báo cáo cần liên kết tới package, phiên bản và hướng cập nhật. Khi deploy thất bại, người dùng cần biết rollout, môi trường và liên kết log tương ứng.

## 5. Sinh tài liệu phát triển và vận hành

Tài liệu được sinh cùng repository giúp nhóm bắt đầu nhanh và giảm phụ thuộc vào kiến thức truyền miệng. Template nên cung cấp nội dung ban đầu có thể sử dụng, không chỉ một loạt heading trống.

### 5.1. README cho người bắt đầu

README nên trả lời các câu hỏi cơ bản:

- Dịch vụ làm gì và ai sở hữu?
- Cần cài công cụ hoặc dependency nào để chạy local?
- Lệnh build, test và chạy ứng dụng là gì?
- Cấu hình nào cần thiết và lấy từ đâu?
- Cách tạo thay đổi và gửi pull request?
- Pipeline chạy khi nào và xem kết quả ở đâu?
- Dịch vụ được triển khai vào môi trường nào?
- Dashboard, log, cảnh báo và runbook ở đâu?

Các giá trị như tên dịch vụ, owner, runtime, repository URL và liên kết catalog nên được điền từ đầu vào template để tránh nội dung mẫu sai hoặc bị quên thay thế.

### 5.2. CONTRIBUTING và quy ước cộng tác

Tệp CONTRIBUTING có thể mô tả cách tạo nhánh, quy tắc commit, kiểm tra trước khi gửi pull request, review bắt buộc và cách xử lý thay đổi cấu hình. Nếu tổ chức dùng CODEOWNERS hoặc branch protection, template nên tạo tệp tương ứng hoặc kích hoạt cấu hình qua source control API.

### 5.3. Tài liệu kiến trúc và cấu hình

Tài liệu kiến trúc ban đầu nên mô tả thành phần chính, luồng request hoặc event, dependency và các điểm tích hợp. Tài liệu cấu hình cần giải thích biến môi trường, giá trị mặc định, nguồn lấy secret và cách phân biệt cấu hình local với môi trường dùng chung.

Không ghi giá trị bí mật vào README hoặc tệp ví dụ. Dùng tên tham chiếu như `DATABASE_URL` hoặc secret reference, rồi giải thích cách lấy giá trị từ secret manager.

### 5.4. Runbook ban đầu

Runbook nên giúp service owner xử lý các tình huống phổ biến:

- Cách kiểm tra sức khỏe dịch vụ và trạng thái deployment.
- Nơi tìm log, metric và trace.
- Cách xử lý lỗi khởi động hoặc dependency không sẵn sàng.
- Cách rollback hoặc dừng rollout theo quy trình được phép.
- Ai cần liên hệ khi sự cố vượt phạm vi nhóm.
- Những hành động không được thực hiện trực tiếp trên production.

Runbook được sinh từ template cần ghi rõ nội dung nào là mặc định và phần nào service owner phải bổ sung sau khi hiểu đặc tính ứng dụng. Không nên tạo một hướng dẫn giả định có endpoint hoặc quy trình chưa tồn tại.

## 6. Sinh metadata để đăng ký vào service catalog

Metadata giúp IDP liên kết repository với owner, service, môi trường, dependency và thông tin vận hành. Template nên tạo tệp catalog ngay từ đầu để dịch vụ có danh tính nhất quán.

Ví dụ:

```yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: order-status-api
  description: API tra cứu trạng thái đơn hàng
  owner: team-commerce
spec:
  type: http-service
  lifecycle: experimental
  repository: https://git.example/commerce/order-status-api
  runtime: java
  dependsOn:
    - resource:database-orders
  links:
    - title: Documentation
      url: ./README.md
    - title: Runbook
      url: ./docs/runbook.md
```

Đây là ví dụ schema khái niệm. Catalog của tổ chức có thể dùng tên trường và loại entity khác. Template cần sinh đúng schema được IDP hỗ trợ và kiểm tra tệp trước khi tạo repository.

Các metadata tối thiểu thường gồm:

- Định danh và mô tả dịch vụ.
- Owner hoặc nhóm chịu trách nhiệm.
- Loại component và vòng đời.
- Repository và tài liệu.
- Runtime hoặc loại workload.
- Dependency đã biết.
- Liên kết tới pipeline, dashboard, cảnh báo và runbook khi đã có.

Không nên coi mọi thông tin triển khai là metadata do template quyết định. Template khai báo dịch vụ và liên kết ban đầu; trạng thái deployment, phiên bản đang chạy và health nên được đồng bộ từ nền tảng triển khai. Tương tự, owner cần được resolve với identity provider để xác nhận nhóm tồn tại và hoạt động.

## 7. Sinh cấu hình observability mặc định

Observability nên được đưa vào dự án từ đầu để nhóm có thể hiểu ứng dụng đang hoạt động ra sao ngay sau lần triển khai đầu tiên. Cấu hình mặc định cần vừa đủ dùng, an toàn và có thể mở rộng.

### 7.1. Logging

Template nên hướng dẫn hoặc cấu hình logging có cấu trúc, ưu tiên các trường như:

- Timestamp và severity.
- Service name, version và environment.
- Request hoặc trace correlation ID nếu có.
- Event name và thông tin ngữ cảnh cần thiết.

Không ghi password, token, secret, dữ liệu cá nhân hoặc payload nhạy cảm vào log. Cấu hình log cần tuân thủ retention và quyền truy cập do nền tảng quy định. Người dùng nên biết log được gửi tới đâu và cách truy vấn.

### 7.2. Metrics và health checks

Với HTTP service, template có thể tích hợp metric cơ bản như request count, error count, latency và saturation. Health endpoint nên phân biệt:

- **Liveness:** tiến trình còn hoạt động và có thể tiếp tục chạy không.
- **Readiness:** dịch vụ đã sẵn sàng nhận traffic chưa.
- **Startup:** ứng dụng đã hoàn thành khởi động chưa, nếu runtime cần kiểm tra riêng.

Không nên để liveness phụ thuộc vào mọi dịch vụ bên ngoài vì một database tạm thời chậm có thể khiến hệ thống liên tục khởi động lại ứng dụng. Readiness có thể kiểm tra dependency cần thiết để quyết định nhận traffic.

Với worker hoặc scheduled job, health model cần phù hợp hơn: trạng thái consumer, độ trễ xử lý, số message lỗi hoặc lần chạy gần nhất có thể hữu ích hơn HTTP request metrics.

### 7.3. Distributed tracing

Nếu dịch vụ giao tiếp qua nhiều thành phần, template có thể bật instrumentation theo chuẩn telemetry của tổ chức để truyền trace context qua request hoặc message. Hướng dẫn cần chỉ ra cách tìm trace theo request ID và cách tránh ghi dữ liệu nhạy cảm vào span attribute.

### 7.4. Dashboard và cảnh báo

Dashboard mẫu nên trình bày tín hiệu quan trọng với loại workload. Với HTTP API, có thể gồm traffic, error rate, latency và saturation. Cảnh báo nên dựa trên ngưỡng hoặc SLI có ý nghĩa, có owner và liên kết runbook.

Không nên sinh quá nhiều cảnh báo mặc định. Cảnh báo không có người chịu trách nhiệm, không có hành động rõ hoặc thường xuyên nhiễu sẽ làm giảm niềm tin vào observability.

### 7.5. Ví dụ cấu hình telemetry

```yaml
service:
  name: order-status-api
  environment: development
  version_source: build_metadata

logging:
  format: structured
  include_trace_id: true
  redact_fields:
    - authorization
    - password
    - access_token

metrics:
  enabled: true
  http:
    request_count: true
    error_rate: true
    latency_histogram: true

tracing:
  enabled: true
  propagation: w3c-trace-context

health:
  liveness_path: /health/live
  readiness_path: /health/ready
```

Đây là cấu hình minh họa. Tên trường, exporter và backend cần theo chuẩn của nền tảng. Nếu template tạo dashboard hoặc alert rule, các tài nguyên đó cũng cần gắn với service ID và owner tương ứng.

## 8. Kết nối các đầu ra thành một hành trình thống nhất

Pipeline, tài liệu, catalog metadata và observability defaults không nên được sinh như bốn phần độc lập. Chúng cần chia sẻ cùng dữ liệu đầu vào và quy ước định danh.

Ví dụ, từ `serviceName=order-status-api` và `owner=team-commerce`, template có thể:

- Điền tên và owner vào catalog metadata.
- Đặt tên artifact, image và pipeline theo service ID.
- Tạo README với lệnh chạy và liên kết catalog.
- Gắn `service.name` và `service.version` vào telemetry.
- Tạo dashboard và alert rule theo service ID.
- Thêm liên kết tới runbook trong catalog sau khi tài liệu được tạo.

```mermaid
flowchart TD
    A[Developer chọn template] --> B[Thu thập và validate inputs]
    B --> C[Scaffolding engine]
    C --> D[Source code và build files]
    C --> E[CI/CD pipeline]
    C --> F[README và runbook]
    C --> G[Catalog metadata]
    C --> H[Observability defaults]
    D --> I[Repository được tạo]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[IDP đăng ký và liên kết service]
    J --> K[Build, deploy và quan sát]
```

Sau khi repository được tạo, IDP có thể gọi source control API để cấu hình branch protection, gọi CI/CD API để đăng ký pipeline và gửi metadata tới catalog. Khi workload được triển khai, deployment platform cung cấp trạng thái thực tế; catalog cập nhật liên kết dashboard và phiên bản đang chạy.

## 9. Thiết kế template để có thể tùy chỉnh mà vẫn giữ chuẩn

Template cần có phần mặc định ổn định và điểm mở rộng rõ ràng. Nếu mọi tệp đều bị sinh cứng, nhóm khó điều chỉnh cho nhu cầu riêng. Nếu mọi thứ đều tùy chọn, các dịch vụ sẽ mất tính nhất quán.

Có thể phân chia:

- **Bắt buộc:** metadata owner, pipeline tối thiểu, kiểm tra bảo mật nền và cấu hình log an toàn.
- **Tùy chọn có hỗ trợ:** database, queue, tracing, dashboard mở rộng hoặc deployment strategy.
- **Do nền tảng quản lý:** credential, network boundary, policy, resource quota và các cấu hình dùng chung.
- **Ngoại lệ:** thay đổi vượt chuẩn cần lý do, người phê duyệt và thời hạn.

Các hook sau khi scaffolding có thể tạo repository, thiết lập quyền, đăng ký catalog hoặc khởi chạy workflow. Hook phải có timeout, log, retry phù hợp và cơ chế chống tạo trùng. Một bước thất bại cần để lại trạng thái dễ hiểu và chỉ rõ tài nguyên nào đã được tạo.

Template cũng cần tránh phụ thuộc vào đường dẫn hoặc tên tổ chức cố định. Dùng biến đầu vào, cấu hình môi trường và adapter của IDP để có thể tái sử dụng giữa nhóm hoặc nền tảng khác nhau.

## 10. Bảo mật trong các tệp được sinh

Template là điểm khởi đầu của nhiều repository, nên một sai sót nhỏ có thể được nhân rộng. Các nguyên tắc cần tuân thủ:

- Không sinh secret thật, token, private key hoặc mật khẩu vào repository.
- Dùng secret reference và hướng dẫn lấy secret từ hệ thống được quản lý.
- Giới hạn quyền của pipeline identity theo từng hành động và môi trường.
- Bảo vệ nhánh, yêu cầu review và kiểm tra bắt buộc theo policy.
- Quét dependency và image; dùng base image hoặc runtime còn được hỗ trợ.
- Không đưa dữ liệu nhạy cảm vào log, metric label hoặc trace attribute.
- Kiểm tra và escape đầu vào khi sinh YAML, JSON, Markdown hoặc shell script.
- Không chạy hook tùy ý với quyền rộng chỉ vì người dùng chọn một template.
- Ghi rõ owner chịu trách nhiệm cập nhật các tệp được sinh.

Pipeline mẫu nên thất bại an toàn khi thiếu cấu hình bắt buộc. Không nên tự chuyển sang credential cá nhân hoặc tắt kiểm tra bảo mật để giúp build vượt qua lỗi.

## 11. Kiểm thử template trước khi công bố

Một template chỉ nên được công bố trong catalog khi đầu ra đã được kiểm thử như một dự án thực tế.

Các bước kiểm tra có thể gồm:

1. Kiểm tra schema và giá trị đầu vào hợp lệ/không hợp lệ.
2. Sinh dự án với dữ liệu mẫu và xác nhận placeholder đã được thay thế đúng.
3. Kiểm tra cú pháp YAML, JSON, pipeline và deployment manifest.
4. Chạy build và test trong môi trường sạch.
5. Kiểm tra pipeline có thể tạo artifact và xử lý lỗi theo dự kiến.
6. Kiểm tra catalog metadata được đăng ký và owner được resolve.
7. Kiểm tra log, metric, trace, dashboard và alert rule có gắn đúng service ID.
8. Quét secret, dependency, image và cấu hình hạ tầng.
9. Thử các trường hợp hook thất bại giữa chừng và chạy lại an toàn.
10. Kiểm tra README và runbook theo một người dùng chưa biết template.

Nên tạo một repository mẫu từ template trong CI của chính template. Cách này phát hiện sớm việc template bị hỏng khi nâng cấp runtime, thay đổi pipeline hoặc đổi schema catalog.

## 12. Quản lý phiên bản và nâng cấp template

Template là sản phẩm nội bộ cần owner, phiên bản và chính sách hỗ trợ. Mỗi lần thay đổi pipeline, runtime, catalog schema hoặc observability defaults đều có thể ảnh hưởng đến repository đã được tạo.

- Gắn version cho template và ghi version vào metadata sinh ra.
- Mô tả thay đổi tương thích và thay đổi phá vỡ tương thích.
- Công bố runtime, pipeline action hoặc dependency nào đã deprecated.
- Cung cấp hướng dẫn hoặc công cụ cập nhật repository hiện hữu.
- Không tự động ghi đè thay đổi riêng của nhóm khi template mới được phát hành.
- Theo dõi repository còn dùng phiên bản cũ và owner cần được thông báo.

Template mới chỉ ảnh hưởng tới dự án tạo sau đó. Để cập nhật dự án cũ, cần migration có kiểm soát: so sánh tệp, áp dụng thay đổi an toàn, cho owner review và kiểm tra pipeline sau cập nhật.

## 13. Đo lường chất lượng template

Đội nền tảng nên đo kết quả mà template tạo ra thay vì chỉ đếm số template được công bố.

| Nhóm đo lường | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Khởi tạo | Thời gian từ chọn template đến repository sẵn sàng | Người dùng bắt đầu phát triển nhanh hơn không? |
| Chất lượng đầu ra | Tỷ lệ repository mới build/test thành công | Template có tạo dự án chạy được không? |
| Pipeline | Tỷ lệ pipeline pass, thời gian build, lỗi theo stage | Quy trình mặc định có ổn định và dễ hiểu không? |
| Catalog | Tỷ lệ service có owner, metadata hợp lệ và dependency được resolve | Dịch vụ có được đăng ký đầy đủ không? |
| Observability | Tỷ lệ workload có log, metric, trace và dashboard hữu ích | Nhóm có thể vận hành sau triển khai không? |
| Bảo mật | Tỷ lệ template pass scan, secret leak và policy violation | Mặc định có an toàn không? |
| Adoption | Tỷ lệ dùng template, số lần cần hỗ trợ, mức hài lòng | Template có giải quyết nhu cầu thật không? |
| Vòng đời | Số repository ở phiên bản cũ, thời gian migration | Template có dễ duy trì và nâng cấp không? |

Nếu nhiều nhóm bỏ qua một template, hãy tìm hiểu nguyên nhân: runtime không phù hợp, pipeline quá chậm, tài liệu khó hiểu hay đầu vào quá phức tạp. Nếu pipeline pass nhưng service không có dashboard hoặc owner, cần kiểm tra chất lượng tích hợp giữa các đầu ra.

## 14. Những sai lầm thường gặp

- **Chỉ sinh mã nguồn:** nhóm vẫn phải tự cấu hình pipeline, catalog và telemetry. Hãy tạo điểm khởi đầu đủ để build, triển khai và vận hành.
- **Sinh pipeline sao chép cấu hình riêng của từng nhóm:** khó nâng cấp và không nhất quán. Hãy dùng workflow hoặc action dùng chung có phiên bản.
- **README chỉ chứa placeholder:** người dùng không biết cách bắt đầu. Hãy sinh lệnh và liên kết thực tế từ đầu vào.
- **Metadata catalog thiếu owner hoặc sai schema:** service khó tìm và workflow không xác định được người chịu trách nhiệm. Hãy validate trước khi đăng ký.
- **Dashboard không gắn service identity:** người dùng không biết dashboard thuộc workload nào. Hãy dùng cùng service ID và environment metadata.
- **Tạo quá nhiều alert mặc định:** gây nhiễu và giảm niềm tin. Hãy chọn cảnh báo gắn với tín hiệu và hành động rõ.
- **Đưa secret vào tệp mẫu:** rủi ro bị commit hoặc sao chép rộng. Hãy dùng secret manager và reference.
- **Không kiểm thử hook và retry:** lỗi giữa chừng có thể tạo repository hoặc tài nguyên trùng. Hãy thiết kế thao tác idempotent và kiểm tra phục hồi.
- **Không có đường nâng cấp:** repository cũ giữ pipeline và runtime lỗi thời. Hãy quản lý version, deprecation và migration.

## 15. Kết luận

Project template của IDP nên sinh đồng bộ pipeline, tài liệu, catalog metadata và cấu hình observability mặc định từ cùng một hợp đồng đầu vào. Pipeline cung cấp quy trình kiểm tra và phát hành; tài liệu hướng dẫn phát triển và vận hành; catalog metadata xác định owner, dependency và liên kết dịch vụ; observability giúp nhóm hiểu trạng thái ứng dụng sau triển khai.

Để template tạo giá trị lâu dài, đội nền tảng cần kiểm tra đầu vào, dùng các thành phần pipeline có thể tái sử dụng, bảo vệ secrets và quyền, kiểm thử toàn bộ repository được sinh, quản lý phiên bản và cung cấp cách nâng cấp. Khi các đầu ra chia sẻ cùng service identity và được kiểm chứng như một sản phẩm, lập trình viên có thể bắt đầu nhanh hơn và duy trì dịch vụ theo các chuẩn chung của tổ chức.
