# Phân chia chức năng giữa IDP và các hệ thống CI/CD, IaC, GitOps

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, yêu cầu tài nguyên và triển khai theo những lộ trình chuẩn. Để sản phẩm này hoạt động tốt, IDP cần kết nối với các hệ thống CI/CD, Infrastructure as Code (IaC) và GitOps. Mỗi hệ thống giải quyết một phần khác nhau của hành trình phát triển và vận hành phần mềm. Kiến trúc cần phân định rõ trách nhiệm, dữ liệu sở hữu và giao diện tích hợp để tránh nhiều hệ thống cùng điều khiển một tài nguyên hoặc người dùng phải phối hợp thủ công giữa các công cụ.

IDP cung cấp trải nghiệm và hợp đồng self-service ở mức sản phẩm nền tảng. CI/CD tự động hóa việc xây dựng, kiểm thử và phát hành phần mềm. IaC mô tả và quản lý hạ tầng bằng mã. GitOps dùng trạng thái khai báo trong Git làm nguồn mong muốn để bộ điều khiển đồng bộ môi trường chạy. IDP kết nối các năng lực này thành một hành trình có thể khám phá, sử dụng và quan sát; nó không cần thay thế toàn bộ công cụ chuyên biệt đang thực hiện từng công việc.

## Vì sao cần phân chia chức năng?

Một yêu cầu “tạo dịch vụ mới và đưa lên production” thường bao gồm nhiều hoạt động: khởi tạo repository, cấu hình quyền, tạo pipeline, kiểm thử mã, đóng gói image, cấp compute, thiết lập mạng, tạo storage, cập nhật cấu hình triển khai, đồng bộ workload và theo dõi trạng thái. Nếu mọi hoạt động được đặt vào một hệ thống duy nhất, hệ thống đó dễ trở thành một khối điều phối khó thay đổi và khó mở rộng. Nếu mỗi công cụ tự quyết định mọi thứ, trách nhiệm bị phân tán, chính sách không nhất quán và trạng thái khó truy vết.

Phân chia chức năng giúp trả lời bốn câu hỏi kiến trúc:

- **Ai định nghĩa trải nghiệm cho developer?** IDP công bố service catalog, template, API, tài liệu, lộ trình chuẩn và trạng thái yêu cầu.
- **Ai xây dựng và kiểm chứng phần mềm?** CI/CD thực hiện build, test, scan, đóng gói, ký và phát hành artifact theo quy trình được kiểm soát.
- **Ai tạo và thay đổi hạ tầng?** IaC mô tả tài nguyên, phụ thuộc và cấu hình hạ tầng; công cụ thực thi IaC áp dụng thay đổi theo quyền hạn được cấp.
- **Ai đồng bộ cấu hình triển khai vào môi trường?** GitOps controller theo dõi nguồn cấu hình được chỉ định và liên tục đưa môi trường chạy về trạng thái mong muốn.

Ranh giới rõ ràng giúp mỗi thành phần có một trách nhiệm chính, một nguồn dữ liệu có thẩm quyền và cách báo trạng thái nhất quán. Khi một pipeline lỗi, đội vận hành có thể xác định lỗi nằm ở kiểm thử, provisioning hay đồng bộ triển khai thay vì nhận một trạng thái chung chung như “deployment failed”.

## Bốn vai trò trong kiến trúc

### Internal Developer Platform: sản phẩm và lớp điều phối trải nghiệm

IDP là điểm vào thống nhất để developer khám phá và sử dụng năng lực nội bộ. Nó cung cấp service catalog, template, golden path, self-service API, quy tắc và tài liệu. Người dùng có thể yêu cầu tạo một dịch vụ, chọn profile compute, khai báo mức truy cập mạng, yêu cầu storage hoặc khởi tạo quy trình triển khai.

IDP chịu trách nhiệm về:

- Mô tả năng lực được hỗ trợ, đầu vào, mặc định, giới hạn, điều kiện sử dụng và chủ sở hữu.
- Cung cấp template khởi tạo repository, cấu trúc dự án, cấu hình pipeline và cấu hình vận hành ban đầu.
- Xác thực danh tính, kiểm tra quyền, quota và chính sách ở ranh giới self-service.
- Tạo yêu cầu có định danh, điều phối đến API hoặc workflow phù hợp và theo dõi trạng thái xuyên suốt.
- Kết nối các hệ thống CI/CD, IaC, GitOps, service catalog, secrets, observability và hệ thống quản lý thay đổi.
- Trả lại thông tin developer cần như repository, pipeline, endpoint, trạng thái môi trường, hướng dẫn và owner.

IDP có thể điều phối một workflow nhiều bước, nhưng không nên tự nhúng toàn bộ logic build, Terraform plan, kiểm thử hay GitOps reconciliation vào một ứng dụng trung tâm. Các hệ thống chuyên biệt vẫn thực thi phần việc mà chúng được thiết kế để làm. IDP giữ hợp đồng sản phẩm, xác định bước nào cần chạy và tổng hợp trạng thái cho người dùng.

### CI/CD: xây dựng, kiểm thử và phát hành phần mềm

CI (Continuous Integration) tự động tích hợp thay đổi mã nguồn và kiểm tra chất lượng. CD có thể chỉ việc phân phối artifact hoặc tự động triển khai; trong kiến trúc này cần nói rõ ý nghĩa được sử dụng. Pipeline CI/CD thường thực hiện:

- Lấy mã nguồn và xác định commit, branch, tag hoặc pull request.
- Cài phụ thuộc, biên dịch, đóng gói và chạy unit test, integration test hoặc contract test.
- Kiểm tra chất lượng mã, lỗ hổng dependency, cấu hình và license theo chính sách.
- Tạo artifact bất biến như container image, package hoặc binary.
- Gắn metadata, provenance, chữ ký và kết quả kiểm tra vào artifact.
- Đẩy artifact đến registry hoặc kho lưu trữ được quản lý.
- Kích hoạt bước phát hành tiếp theo, ví dụ cập nhật một tham chiếu image trong GitOps repository hoặc gửi yêu cầu triển khai đến hệ thống có thẩm quyền.

CI/CD sở hữu vòng đời build và kiểm chứng artifact. Nó cần biết commit nào đã tạo artifact nào, kết quả kiểm tra ra sao và artifact được phát hành ở môi trường nào. Pipeline không nên tự trở thành nơi lưu trạng thái lâu dài của mọi tài nguyên hạ tầng hay nơi duy nhất biết dịch vụ thuộc nhóm nào.

### Infrastructure as Code: mô tả và quản lý hạ tầng

IaC biểu diễn hạ tầng dưới dạng mã hoặc cấu hình khai báo có thể xem xét, kiểm tra, phiên bản hóa và áp dụng lặp lại. Công cụ IaC có thể là Terraform, OpenTofu, Pulumi, Ansible, CloudFormation hoặc một cơ chế controller tương đương. Công cụ cụ thể phụ thuộc môi trường và yêu cầu của tổ chức.

IaC thường chịu trách nhiệm:

- Mô tả tài nguyên như network, subnet, load balancer, database, bucket, cluster, policy và quyền truy cập.
- Khai báo quan hệ phụ thuộc và các thuộc tính cần quản lý.
- Tạo plan hoặc preview để người có thẩm quyền xem thay đổi trước khi áp dụng.
- Áp dụng thay đổi bằng danh tính máy có quyền giới hạn và ghi lại kết quả.
- Quản lý state hoặc trạng thái tài nguyên theo cơ chế của công cụ.
- Phát hiện sai lệch giữa cấu hình mong muốn và tài nguyên thực tế trong phạm vi mà công cụ quản lý.

IaC sở hữu mô tả và quy trình thay đổi hạ tầng. Nó không quyết định trải nghiệm khám phá của developer, không thay thế pipeline build ứng dụng và không phải lúc nào cũng là cơ chế triển khai workload vào cluster. Một module IaC có thể được IDP đưa vào catalog như một năng lực được hỗ trợ, với các tham số đã được chuẩn hóa và kiểm soát.

### GitOps: đồng bộ trạng thái mong muốn từ Git

GitOps áp dụng mô hình khai báo: trạng thái mong muốn của môi trường được lưu trong Git, còn controller trong môi trường theo dõi repository và đối chiếu trạng thái thực tế với trạng thái được khai báo. Khi có thay đổi hợp lệ, controller đồng bộ môi trường theo chính sách.

GitOps thường chịu trách nhiệm:

- Theo dõi một hoặc nhiều repository, branch, path hoặc revision được cấu hình.
- Đọc manifest, Helm chart, Kustomize overlay hoặc định nghĩa tương đương.
- Kiểm tra quyền và policy trước hoặc trong quá trình đồng bộ.
- Áp dụng cấu hình workload vào cluster hoặc môi trường đích.
- Liên tục đối chiếu desired state với live state và xử lý drift theo chế độ được cấu hình.
- Báo trạng thái sync, health, revision và lỗi reconciliation.

GitOps phù hợp với triển khai khai báo vào Kubernetes và các môi trường có controller tương ứng. Không phải mọi thao tác hạ tầng đều nên được đẩy vào GitOps; thay đổi mạng cloud hoặc tài khoản có thể do workflow IaC quản lý. Điều quan trọng là chỉ định rõ hệ thống nào có thẩm quyền đối với từng loại tài nguyên.

## Bảng phân chia trách nhiệm

| Hoạt động | IDP | CI/CD | IaC | GitOps |
| --- | --- | --- | --- | --- |
| Khám phá năng lực và chọn template | Chủ trì | Cung cấp thông tin tích hợp | Cung cấp module/năng lực | Cung cấp mẫu cấu hình triển khai |
| Khởi tạo repository và service metadata | Điều phối và cung cấp template | Thực thi workflow tạo hoặc cấu hình pipeline khi cần | Không phải trách nhiệm chính | Có thể tạo cấu trúc repo cấu hình qua template |
| Build và test ứng dụng | Hiển thị trạng thái, áp dụng chuẩn nền tảng | Chủ trì | Không phải trách nhiệm chính | Không phải trách nhiệm chính |
| Tạo artifact và provenance | Đặt yêu cầu chuẩn, hiển thị kết quả | Chủ trì | Có thể đóng gói module IaC riêng | Tiêu thụ artifact đã được chọn |
| Cấp network, database, storage hoặc cluster | Cung cấp hợp đồng self-service và điều phối | Có thể kích hoạt workflow được ủy quyền | Chủ trì mô tả và áp dụng hạ tầng | Chỉ quản lý nếu tài nguyên nằm trong phạm vi GitOps được thiết kế |
| Cập nhật workload vào môi trường | Cung cấp lộ trình và trạng thái tổng hợp | Tạo artifact, có thể cập nhật release reference | Không mặc định quản lý bước này | Chủ trì reconciliation khi dùng mô hình GitOps |
| Policy và quyền | Định nghĩa guardrail sản phẩm, kiểm tra ở điểm vào | Thực thi kiểm tra build/release | Áp dụng quyền và policy hạ tầng | Áp dụng policy cấu hình và quyền đồng bộ |
| Theo dõi vòng đời | Tổng hợp owner, trạng thái và thao tác self-service | Lưu lịch sử build/release | Theo dõi state tài nguyên IaC | Theo dõi sync/health và drift workload |

Bảng này mô tả trách nhiệm điển hình, không phải ranh giới bắt buộc cho mọi sản phẩm. Một nền tảng có thể dùng GitOps để quản lý một số tài nguyên hạ tầng hoặc dùng pipeline để chạy IaC. Dù triển khai theo cách nào, cần chỉ rõ chủ sở hữu cuối cùng của mỗi tài nguyên và nơi lưu trạng thái có thẩm quyền.

## Luồng tích hợp điển hình từ yêu cầu đến vận hành

Hãy xét trường hợp developer tạo một dịch vụ web mới. Họ chọn template trong IDP, cung cấp tên dịch vụ, nhóm sở hữu, môi trường và nhu cầu tài nguyên. IDP tạo repository từ template, đăng ký service metadata, gắn quyền, thiết lập pipeline và khởi tạo các yêu cầu hạ tầng phù hợp.

Một luồng tổng quát:

```mermaid
flowchart TD
    D[Developer] --> P[IDP: catalog, template, self-service API]
    P --> R[Repository và service metadata]
    R --> C[CI/CD: build, test, scan, package]
    C --> A[Artifact registry]
    P --> I[IaC workflow: plan, approve, apply]
    I --> H[Cloud và hạ tầng dùng chung]
    C --> G[GitOps config repository]
    A --> G
    G --> K[GitOps controller]
    H --> K
    K --> W[Workload trong môi trường chạy]
    C --> O[Trạng thái pipeline]
    I --> O
    K --> O
    O --> P
    P --> D
```

Các bước có thể diễn ra theo thứ tự hoặc song song tùy phụ thuộc. Ví dụ, repository và pipeline có thể được tạo trước khi hạ tầng production được cấp. Một số tài nguyên dùng chung có thể đã tồn tại. IDP nên thể hiện các dependency và chỉ báo hoàn tất khi những điều kiện cần thiết cho kết quả người dùng yêu cầu đã đạt.

Luồng có thể được chia thành các giai đoạn:

1. **Yêu cầu và kiểm tra:** IDP xác thực danh tính, kiểm tra schema, owner, quota, policy và tính hợp lệ của lựa chọn.
2. **Khởi tạo phần mềm:** template tạo repository, cấu trúc dự án, metadata, pipeline và hướng dẫn.
3. **Xây dựng artifact:** CI/CD chạy kiểm thử và scan, tạo artifact bất biến, ghi lại commit và provenance.
4. **Cấp phát hạ tầng:** workflow IaC tạo hoặc cập nhật tài nguyên theo hợp đồng và chính sách; kết quả được ghi vào state của công cụ.
5. **Yêu cầu triển khai:** pipeline hoặc IDP cập nhật tham chiếu artifact đã xác minh vào cấu hình môi trường trong Git.
6. **Đồng bộ:** GitOps controller phát hiện revision mới, kiểm tra và reconcile workload.
7. **Xác minh:** health check, smoke test và telemetry xác nhận dịch vụ hoạt động theo tiêu chí.
8. **Phản hồi:** IDP tổng hợp liên kết repository, pipeline, revision, tài nguyên, endpoint và trạng thái để developer tiếp tục công việc.

## Ví dụ cấu trúc repository và hợp đồng

Một dự án có thể tách mã ứng dụng, cấu hình hạ tầng và cấu hình triển khai thành các phần rõ ràng. Cách bố trí thực tế tùy mô hình quản lý repository, nhưng cần dễ xác định chủ sở hữu và quyền ghi:

```text
order-api/
  app/                         # Mã nguồn ứng dụng
  tests/                       # Unit/integration tests
  .ci/
    pipeline.yml               # Build, test, scan, publish artifact
  infra/
    modules/                   # Module IaC được phê duyệt
    environments/
      staging/                 # Tham số hạ tầng staging
      production/              # Tham số hạ tầng production
  deploy/
    base/                      # Cấu hình workload dùng chung
    overlays/
      staging/                 # Cấu hình môi trường staging
      production/              # Cấu hình môi trường production
  service.yaml                 # Metadata theo hợp đồng IDP
```

Ví dụ metadata dịch vụ do template tạo. Đây là cấu trúc minh họa, không phải schema bắt buộc của một sản phẩm cụ thể:

```yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: order-api
  owner: team-commerce
spec:
  lifecycle: production
  runtime:
    type: kubernetes
    profile: standard
  infrastructure:
    network: internal
    database: managed-postgresql
  delivery:
    pipeline: standard-container
    deployment: gitops
    environments:
      - staging
      - production
```

Metadata này cho IDP biết dịch vụ thuộc ai, cần năng lực nào và dùng lộ trình phân phối nào. Nó không chứa secret, token hoặc thông tin xác thực. IDP có thể dùng nó để liên kết catalog, IaC module, pipeline template và GitOps application.

Pipeline build minh họa:

```yaml
stages:
  - test
  - security
  - package
  - publish

publish:
  needs: [test, security, package]
  script:
    - build-container
    - push-image "registry.example/order-api:${GIT_COMMIT_SHA}"
    - sign-image "registry.example/order-api:${GIT_COMMIT_SHA}"
    - publish-provenance
```

Ở ví dụ này, image được gắn với commit bất biến. Bước publish tạo artifact có thể xác minh; pipeline không ghi một tag thay đổi như `latest` vào production mà không có cơ chế xác định chính xác nội dung đã được kiểm thử.

GitOps overlay có thể tham chiếu image theo digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example/order-api@sha256:EXAMPLE_DIGEST
```

Digest trong ví dụ chỉ là chỗ giữ chỗ. Khi phát hành thật, pipeline promotion hoặc công cụ release phải ghi digest thực của artifact đã được kiểm tra. GitOps controller quan sát thay đổi trong repository cấu hình và đồng bộ deployment tương ứng.

## Ai sở hữu trạng thái và nguồn sự thật?

Một vấn đề kiến trúc thường gặp là cùng một tài nguyên được mô tả ở nhiều nơi. Ví dụ, số replica được đặt trong pipeline, một file Helm values, một dashboard IDP và một lệnh `kubectl` thủ công. Khi các giá trị khác nhau, hệ thống nào có quyền quyết định? Nếu không có câu trả lời rõ, drift và thay đổi ngoài quy trình sẽ xuất hiện.

Nên phân biệt các loại trạng thái:

| Loại trạng thái | Nơi có thẩm quyền điển hình | Ví dụ |
| --- | --- | --- |
| Ý định và quyền sở hữu dịch vụ | Metadata/service catalog do IDP quản lý hoặc liên kết đến nguồn được chỉ định | Tên dịch vụ, owner, lifecycle, tier |
| Mã nguồn và lịch sử thay đổi | Source control repository | Commit, branch, pull request |
| Kết quả build và kiểm thử | CI/CD system và artifact/provenance store | Build ID, test result, image digest, signature |
| Trạng thái tài nguyên IaC | State backend hoặc control plane của công cụ IaC | Resource identity, dependency, applied revision |
| Trạng thái triển khai mong muốn | GitOps configuration repository | Image digest, replicas, resource limits, routing config |
| Trạng thái thực tế của workload | Cluster/API và GitOps controller | Pod health, sync state, rollout status |
| Trạng thái hành trình self-service | IDP hoặc workflow engine liên kết các hệ thống | Request ID, bước hiện tại, kết quả và lỗi |

IDP thường giữ bản tổng hợp và liên kết đến trạng thái chi tiết, không sao chép mọi dữ liệu chuyên biệt thành nguồn có thẩm quyền thứ hai. Dashboard có thể cache để hiển thị nhanh, nhưng cần ghi nhận thời điểm cập nhật và nguồn phát sinh. Khi người dùng mở chi tiết, nên dẫn đến đúng pipeline run, IaC plan/apply hoặc GitOps reconciliation.

Đối với mỗi loại tài nguyên, hãy xác định một chủ sở hữu trạng thái mong muốn. Nếu Terraform quản lý một security group, GitOps không nên đồng thời sửa cùng security group đó. Nếu GitOps quản lý replica của một Deployment, pipeline không nên chạy lệnh trực tiếp để thay replica sau khi Git đã xác định trạng thái. Nếu có ngoại lệ khẩn cấp, cần quy trình ghi nhận, đánh giá drift và đưa thay đổi trở lại nguồn có thẩm quyền.

## Hợp đồng tích hợp giữa các hệ thống

Để kết nối bền vững, các hệ thống nên trao đổi qua hợp đồng rõ ràng thay vì phụ thuộc vào tên job hoặc thao tác giao diện không ổn định.

**API và sự kiện.** IDP có thể gọi API để tạo pipeline, khởi chạy workflow IaC hoặc đăng ký GitOps application. Các hệ thống gửi sự kiện trạng thái kèm request ID, service ID, environment, revision và correlation ID. API cần định nghĩa xác thực, quyền, schema, idempotency, timeout, retry và lỗi có thể hành động.

**Artifact và metadata.** Pipeline chuyển artifact bằng reference bất biến, ví dụ image digest, cùng chữ ký, SBOM và provenance nếu tổ chức yêu cầu. GitOps repository tiêu thụ reference này. Không nên truyền image bằng cách build lại độc lập ở mỗi môi trường vì các môi trường có thể nhận các binary khác nhau dù cùng tên phiên bản.

**Module và profile được hỗ trợ.** IDP công bố các module IaC và profile đã được kiểm thử, với đầu vào có giới hạn và phiên bản rõ ràng. Người dùng có thể chọn `managed-postgresql` hoặc `internal-service-network` mà không cần tự biết mọi tham số provider. Module phải công bố đầu ra, quyền cần có, chi phí tương đối, vùng hỗ trợ và hành vi khi xóa.

**Trạng thái bất đồng bộ.** Provisioning hoặc rollout có thể kéo dài. API không nên giữ kết nối đồng bộ đến khi mọi việc xong. Thay vào đó, trả operation ID và cung cấp endpoint truy vấn trạng thái hoặc sự kiện hoàn tất. IDP tổng hợp tiến độ nhưng phải giữ được trạng thái từng bước để người dùng biết chính xác đang chờ build, approval, IaC apply hay GitOps health.

**Tương thích phiên bản.** Schema IDP, template, pipeline template, IaC module và cấu hình GitOps đều cần versioning. Nâng cấp phải có quy tắc tương thích, thời gian chuyển đổi, changelog và cách phát hiện dịch vụ còn dùng phiên bản cũ. Không nên âm thầm đổi ý nghĩa của một profile đã được nhiều nhóm sử dụng.

## Bảo mật và ranh giới quyền hạn

Mỗi hệ thống cần có danh tính máy riêng và quyền tối thiểu theo nhiệm vụ. Pipeline build chỉ cần quyền đọc mã nguồn, ghi artifact và phát hành metadata theo phạm vi được phép. Workflow IaC cần quyền tạo hoặc sửa đúng loại tài nguyên và môi trường. GitOps controller cần quyền đồng bộ vào đúng cluster, namespace và resource scope. IDP kiểm tra danh tính người dùng và quyết định họ được yêu cầu năng lực nào.

Các nguyên tắc nên áp dụng:

- Không dùng một credential quản trị toàn cục cho tất cả pipeline, runner, controller và môi trường.
- Ưu tiên workload identity hoặc cơ chế cấp credential ngắn hạn thay cho secret dài hạn được sao chép giữa repository.
- Tách quyền staging và production; kiểm soát việc phê duyệt và promotion theo rủi ro.
- Lưu secret trong hệ thống quản lý secret chuyên dụng; chỉ truyền tham chiếu hoặc cấp quyền truy cập lúc chạy.
- Bảo vệ nhánh, yêu cầu review và kiểm tra chữ ký/provenance trước khi thay đổi cấu hình production.
- Ghi audit event cho người yêu cầu, workflow, danh tính máy, revision và tài nguyên bị thay đổi.
- Kiểm tra policy ở cả điểm vào IDP và điểm thực thi; không dựa vào một biểu mẫu giao diện như hàng rào bảo mật duy nhất.

Tách hệ thống không có nghĩa là tách rời kiểm soát. Ví dụ, IDP có thể kiểm tra người dùng có quyền yêu cầu database production hay không; IaC runner kiểm tra quyền thực thi thực tế; policy engine của cloud hoặc cluster tiếp tục chặn cấu hình vi phạm. Các lớp này bổ trợ nhau và cần trả mã lỗi đủ rõ để người dùng biết bước nào từ chối yêu cầu.

## Promotion giữa các môi trường

Một quy trình phát hành đáng tin cậy nên xây dựng artifact một lần rồi promotion cùng artifact qua các môi trường. CI/CD xác định artifact đã qua kiểm thử; thay đổi môi trường được thể hiện bằng cấu hình và phê duyệt phù hợp. GitOps controller đồng bộ cấu hình của môi trường đích.

Ví dụ:

1. Commit được merge vào nhánh tích hợp; CI chạy test và scan.
2. Pipeline tạo image digest, ký và lưu provenance.
3. Pipeline hoặc release workflow cập nhật digest vào cấu hình staging.
4. GitOps controller đồng bộ staging; smoke test và kiểm tra health chạy sau rollout.
5. Khi điều kiện promotion đạt, pull request cập nhật cùng digest vào cấu hình production.
6. Sau khi được phê duyệt, GitOps controller đồng bộ production và báo trạng thái.

Promotion cần giữ được liên kết giữa source commit, artifact digest, test result, approval, Git revision và môi trường. Khi có sự cố, đội vận hành phải xác định được phiên bản nào đang chạy và đường lui là gì. Rollback có thể là revert commit cấu hình về digest trước đó hoặc dùng cơ chế release đã được định nghĩa; không nên tùy tiện sửa trực tiếp cluster mà không cập nhật nguồn mong muốn.

IaC cũng có quy trình thay đổi riêng. Một thay đổi network hoặc database production có thể cần plan review và approval độc lập với phê duyệt phát hành ứng dụng. Không phải mỗi lần deploy ứng dụng đều cần chạy toàn bộ IaC; chỉ chạy khi có thay đổi hạ tầng hoặc theo chu kỳ kiểm tra drift được thiết kế.

## Lỗi tích hợp và cách xử lý

Khi một hành trình đi qua nhiều hệ thống, lỗi có thể xuất hiện ở ranh giới. Cần theo dõi trạng thái từng bước và quy định hành vi retry, tiếp tục hoặc bù trừ.

| Tình huống | Nguyên nhân có thể | Cách thiết kế xử lý |
| --- | --- | --- |
| IDP gửi yêu cầu nhưng không nhận phản hồi | Timeout hoặc lỗi mạng sau khi hệ thống đích đã nhận yêu cầu | Dùng idempotency key, request ID và truy vấn operation trước khi gửi lại |
| CI build thành công nhưng publish thất bại | Registry lỗi, quyền ghi hoặc quota | Giữ log và artifact trung gian nếu an toàn; retry có giới hạn và báo trạng thái riêng |
| IaC apply thất bại một phần | Provider timeout, dependency hoặc quota | Lưu state, kiểm tra trạng thái thực tế, chạy plan mới trước khi tiếp tục |
| Hạ tầng sẵn sàng nhưng GitOps chưa sync | Sai repository/path, quyền controller hoặc manifest không hợp lệ | Hiển thị trạng thái IaC và GitOps riêng; không báo dịch vụ Ready quá sớm |
| GitOps sync thành công nhưng workload unhealthy | Lỗi ứng dụng, config hoặc dependency runtime | Tách `Synced` khỏi `Healthy`; chạy health check và đưa ra thông tin chẩn đoán |
| Dashboard IDP khác trạng thái hệ thống đích | Sự kiện trễ, mất webhook hoặc cache chưa cập nhật | Reconcile trạng thái, hiển thị thời điểm đồng bộ và liên kết nguồn gốc |
| Hai công cụ cùng sửa một tài nguyên | Không xác định owner hoặc phạm vi quản lý | Gán ownership theo resource boundary, phát hiện drift và chặn thao tác xung đột |

Một trạng thái tổng hợp nên thể hiện tiến trình chứ không chỉ `Success` hoặc `Failed`. Ví dụ: `RequestAccepted`, `RepositoryReady`, `BuildPassed`, `InfrastructureReady`, `DeploymentSynced`, `WorkloadHealthy`. Những trạng thái này cần có điều kiện chuyển đổi rõ ràng và liên kết đến bằng chứng của hệ thống sở hữu bước đó.

Khi một bước thất bại, IDP có thể cho phép người dùng retry bước an toàn, mở log liên quan hoặc yêu cầu hỗ trợ. Với thao tác không thể retry mù quáng như tạo database hoặc thay đổi network, workflow cần kiểm tra trạng thái trước khi thử lại. Khi hủy yêu cầu, cần xác định tài nguyên đã tạo có được giữ lại, thu hồi hay chuyển sang trạng thái chờ xử lý.

## Những anti-pattern cần tránh

- **IDP trở thành CI server thứ hai:** logic build và test bị sao chép vào backend IDP, khiến việc nâng cấp pipeline phụ thuộc vào release của portal.
- **Pipeline sở hữu mọi thứ:** pipeline có quyền quản trị cloud, tự tạo tài nguyên và triển khai trực tiếp mà không có catalog, ownership hay lifecycle tracking.
- **Dùng Git như một hàng đợi lệnh:** commit được tạo chỉ để kích hoạt script không có trạng thái mong muốn rõ ràng, khiến GitOps mất khả năng giải thích desired state.
- **Hai nguồn cùng quản lý một tài nguyên:** Terraform và controller GitOps hoặc script thủ công cùng sửa một đối tượng mà không có ranh giới ownership.
- **Trộn build với promotion:** mỗi môi trường build lại image khác nhau, làm mất bảo đảm artifact đã kiểm thử chính là artifact production đang chạy.
- **Chỉ có một trạng thái tổng hợp:** IDP báo `Failed` nhưng không chỉ ra pipeline, IaC hay GitOps gây lỗi.
- **Credential dùng chung và quyền quá rộng:** một lỗi trong pipeline có thể ảnh hưởng nhiều môi trường và tài nguyên không liên quan.
- **Template đóng cứng:** IDP sinh cấu hình phụ thuộc vào một runner hoặc provider cụ thể, khiến nhóm phát triển không thể nâng cấp thành phần độc lập.
- **Không có quy trình drift và rollback:** thay đổi ngoài Git hoặc thay đổi hạ tầng khẩn cấp không được đưa trở lại nguồn có thẩm quyền.

## Cách quyết định ranh giới trong một tổ chức

Không có một sơ đồ duy nhất phù hợp với mọi tổ chức. Hãy xác định ranh giới theo loại công việc, năng lực chuyên môn, mức rủi ro và hệ thống hiện có.

1. **Liệt kê kết quả developer cần:** tạo dịch vụ, có môi trường, phát hành phiên bản, mở rộng tài nguyên hoặc khôi phục dịch vụ.
2. **Chia thành năng lực và thao tác:** khám phá, xác thực, build, kiểm thử, cấp hạ tầng, triển khai, quan sát và thu hồi.
3. **Chỉ định owner cho từng loại trạng thái:** service metadata, source code, artifact, IaC state, GitOps desired state và runtime health.
4. **Xác định giao diện:** API, event, repository, artifact registry, state backend và liên kết trạng thái.
5. **Đặt ranh giới quyền:** danh tính máy, quyền người dùng, quyền runner và quyền controller theo môi trường.
6. **Kiểm tra đường lỗi:** timeout sau khi yêu cầu đã được nhận, provisioning một phần, sync thất bại, drift và rollback.
7. **Đo toàn bộ hành trình:** thời gian từ yêu cầu đến dịch vụ khỏe mạnh, tỷ lệ tự phục vụ thành công, số lần can thiệp thủ công và thời gian khôi phục.

Một nguyên tắc hữu ích là IDP quản lý hợp đồng và trải nghiệm; hệ thống chuyên biệt quản lý việc thực thi và trạng thái chi tiết của lĩnh vực mình phụ trách. Các thành phần phối hợp qua API, event và artifact có định danh. Nếu một tổ chức chọn cách triển khai khác, quyết định đó vẫn cần xác định rõ owner, nguồn sự thật và đường xử lý lỗi.

## Kết luận

IDP, CI/CD, IaC và GitOps bổ sung cho nhau trong một nền tảng phát triển nội bộ. IDP giúp developer khám phá và yêu cầu năng lực theo hợp đồng chuẩn; CI/CD xây dựng, kiểm thử và phát hành artifact; IaC mô tả và thay đổi tài nguyên hạ tầng; GitOps đồng bộ trạng thái triển khai mong muốn vào môi trường chạy. Ranh giới này giúp các công cụ phát huy thế mạnh riêng, trong khi IDP kết nối chúng thành một hành trình có trạng thái và trách nhiệm rõ ràng.

Kiến trúc tốt cần xác định ai sở hữu từng loại trạng thái, tài nguyên nào do công cụ nào quản lý, giao diện tích hợp có phiên bản ra sao và cách xử lý lỗi ở mỗi ranh giới. Khi developer có một điểm vào nhất quán nhưng các hệ thống thực thi vẫn có trách nhiệm chuyên biệt, tổ chức có thể cải thiện tốc độ self-service mà vẫn duy trì khả năng kiểm soát, truy vết và vận hành an toàn.
