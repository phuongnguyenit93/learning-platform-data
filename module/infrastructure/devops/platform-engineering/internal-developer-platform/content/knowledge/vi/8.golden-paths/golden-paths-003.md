# Thiết kế luồng tạo, kiểm thử, triển khai và quan sát dịch vụ hoàn chỉnh

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) được xây dựng như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo những lộ trình chuẩn. Một Golden Path có giá trị khi đưa developer từ ý tưởng ban đầu đến một dịch vụ có thể chạy, được kiểm tra, phát hành và quan sát trong môi trường thật. Vì vậy, Golden Path cần bao phủ toàn bộ hành trình: tạo dịch vụ, chuẩn bị repository, kiểm thử mã, tạo artifact, cấp hạ tầng, triển khai, xác minh sức khỏe và tiếp nhận phản hồi vận hành.

Golden Path là luồng được nền tảng thiết kế và hỗ trợ như con đường mặc định cho một loại công việc phổ biến. Nó kết hợp template, cấu hình pipeline, module hạ tầng, policy, hướng dẫn, quan sát và hỗ trợ vận hành thành một trải nghiệm có thể lặp lại. Developer vẫn có thể xử lý nhu cầu đặc thù qua cơ chế mở rộng hoặc ngoại lệ có kiểm soát, nhưng luồng chuẩn giúp phần lớn nhóm bắt đầu nhanh với các lựa chọn đã được kiểm thử.

## Golden Path giải quyết vấn đề gì?

Nếu mỗi nhóm tự khởi tạo repository, viết pipeline, tạo môi trường, cấu hình quyền và thiết lập dashboard, tổ chức sẽ có nhiều cách làm khác nhau. Những khác biệt này làm tăng chi phí bảo trì, tạo lỗ hổng bảo mật và khiến đội vận hành khó hỗ trợ. Một pipeline có thể thiếu kiểm tra dependency, một dịch vụ có thể không khai báo owner, một môi trường có thể không có backup hoặc cảnh báo, và một lần triển khai có thể không truy được artifact nào đang chạy.

Golden Path gom những quyết định phổ biến thành một quy trình được nền tảng duy trì. Nó giúp:

- **Rút ngắn thời gian bắt đầu:** developer chọn template và cung cấp một số thông tin cốt lõi thay vì tự ghép nhiều công cụ.
- **Tạo chuẩn chất lượng:** test, kiểm tra bảo mật, artifact và tiêu chí phát hành được tích hợp ngay trong pipeline.
- **Cấp hạ tầng nhất quán:** profile compute, network, database và storage được tạo từ module đã kiểm thử.
- **Bảo vệ production:** quyền, phê duyệt, policy và kiểm soát phát hành được đặt đúng thời điểm.
- **Tăng khả năng truy vết:** commit, build, artifact, cấu hình triển khai, tài nguyên và operation có liên kết định danh.
- **Cải thiện khả năng vận hành:** dịch vụ có metric, log, trace, dashboard, cảnh báo, owner và hướng dẫn xử lý.
- **Tạo vòng phản hồi:** dữ liệu sử dụng và sự cố giúp đội nền tảng cải thiện template và lộ trình.

Một Golden Path không chỉ là repository mẫu hoặc pipeline mẫu. Nó là hợp đồng sản phẩm cho một hành trình hoàn chỉnh, trong đó người dùng biết đầu vào cần cung cấp, hệ thống thực hiện những gì, điều kiện nào phải đạt và kết quả cuối cùng gồm những gì.

## Phạm vi của một luồng dịch vụ hoàn chỉnh

Trước khi thiết kế, hãy xác định loại dịch vụ mà Golden Path hỗ trợ. Ví dụ: một API nội bộ chạy trên Kubernetes, một worker xử lý hàng đợi, một web service có database được quản lý hoặc một job chạy theo lịch. Mỗi loại có yêu cầu runtime, network, dữ liệu, độ sẵn sàng và quan sát khác nhau.

Một luồng hoàn chỉnh thường có các giai đoạn:

1. Khám phá Golden Path và chọn loại dịch vụ.
2. Khai báo tên, owner, môi trường, dữ liệu và yêu cầu vận hành.
3. Tạo repository, cấu trúc dự án, metadata và tài liệu.
4. Thiết lập môi trường phát triển và kiểm tra cục bộ.
5. Chạy CI để kiểm thử, phân tích chất lượng và kiểm tra bảo mật.
6. Đóng gói artifact bất biến, lưu metadata và provenance.
7. Yêu cầu và cấp phát hạ tầng theo hợp đồng.
8. Triển khai vào môi trường kiểm thử hoặc staging.
9. Xác minh rollout, health check và tiêu chí chấp nhận.
10. Promotion lên production theo policy và chiến lược phát hành.
11. Quan sát dịch vụ, cảnh báo, xử lý sự cố và rollback khi cần.
12. Thu thập phản hồi, quản lý vòng đời và cải tiến Golden Path.

Không phải mọi loại dịch vụ đều cần tất cả bước theo cùng một thứ tự. Chẳng hạn, môi trường development có thể được tạo đồng thời với repository, trong khi production cần phê duyệt và kiểm tra bổ sung. Golden Path cần mô tả các nhánh theo môi trường và mức rủi ro thay vì giả định một luồng duy nhất cho mọi tình huống.

## Vai trò của các thành phần

| Thành phần | Trách nhiệm trong Golden Path |
| --- | --- |
| Service catalog và IDP portal | Giúp khám phá, chọn template, nhập thông tin, xem trạng thái và truy cập tài liệu |
| Template generator | Tạo repository, cấu trúc mã, cấu hình ban đầu, metadata và tài liệu |
| Source control | Lưu mã nguồn, lịch sử thay đổi, pull request và cấu hình khai báo |
| CI pipeline | Build, test, scan, đóng gói và xuất bản artifact |
| Artifact registry | Lưu image/package bất biến cùng digest và metadata |
| IaC workflow | Plan, phê duyệt và cấp network, compute, database, storage hoặc cluster |
| Secrets và identity platform | Cấp danh tính workload và truy cập secret theo quyền tối thiểu |
| CD/GitOps controller | Promotion và đồng bộ trạng thái triển khai vào môi trường |
| Runtime platform | Chạy workload và cung cấp các primitive như service discovery, ingress, autoscaling |
| Observability platform | Thu thập metric, log, trace, dashboard và cảnh báo |
| Incident/change workflow | Hỗ trợ xử lý sự cố, phê duyệt thay đổi và ghi nhận quyết định |

IDP đóng vai trò lớp trải nghiệm và điều phối. Các hệ thống chuyên biệt vẫn thực thi công việc trong phạm vi của chúng: CI xây dựng artifact, IaC quản lý hạ tầng, GitOps đồng bộ cấu hình mong muốn và observability thu thập tín hiệu. IDP kết nối các bước bằng request ID, service ID, owner, environment và liên kết đến trạng thái chi tiết.

## Giai đoạn 1: Khám phá và chọn Golden Path

Developer bắt đầu từ service catalog. Mỗi lựa chọn cần mô tả loại workload, trường hợp sử dụng, runtime được hỗ trợ, năng lực đi kèm, mức vận hành và giới hạn.

Ví dụ, catalog có thể cung cấp:

- Internal API: dịch vụ HTTP nội bộ có health endpoint, ingress nội bộ, CI/CD và dashboard mặc định.
- Public web service: dịch vụ có ingress công khai, TLS, WAF hoặc cơ chế bảo vệ tương ứng và quy trình phê duyệt.
- Background worker: tiến trình xử lý queue, cấu hình concurrency, retry và dead-letter handling.
- Scheduled job: tác vụ chạy theo lịch với giới hạn thời gian, tài nguyên và cơ chế thông báo lỗi.

Tên Golden Path cần nói rõ kết quả. Các tên như “Basic Service” hoặc “Template 3” không giúp developer chọn đúng. Catalog nên công bố điều kiện phù hợp, dữ liệu đầu vào, tài nguyên được tạo, hệ thống tích hợp và trách nhiệm vận hành sau khi khởi tạo.

Một trang chi tiết Golden Path có thể trả lời:

| Câu hỏi | Nội dung cần công bố |
| --- | --- |
| Dùng khi nào? | Loại ứng dụng, workload và trường hợp phù hợp |
| Cần chuẩn bị gì? | Nhóm sở hữu, tên dịch vụ, môi trường, dữ liệu và dependency |
| Nền tảng tạo gì? | Repository, pipeline, hạ tầng, endpoint, dashboard và alert |
| Mặc định là gì? | Profile compute, network exposure, logging, backup và policy |
| Giới hạn ra sao? | Runtime, quota, vùng, kích thước, concurrency và thời gian chạy |
| Ai hỗ trợ? | Owner của Golden Path, nhóm nền tảng và kênh hỗ trợ |
| Có thể mở rộng thế nào? | Extension point, cấu hình nâng cao và quy trình xin ngoại lệ |

## Giai đoạn 2: Thu thập thông tin và kiểm tra đầu vào

Form hoặc API tạo dịch vụ nên hỏi những thông tin cần thiết để nền tảng tạo được cấu hình có trách nhiệm. Không nên bắt developer nhập mọi tham số hạ tầng. Các lựa chọn nên biểu diễn ý định như profile compute, phạm vi truy cập, lớp dữ liệu và mức độ sẵn sàng.

Thông tin thường cần:

- Tên dịch vụ và mô tả ngắn.
- Nhóm sở hữu và người liên hệ vận hành.
- Loại workload và runtime.
- Môi trường cần tạo: development, staging, production.
- Phân loại dữ liệu và yêu cầu residency nếu có.
- Phạm vi network: internal, partner hoặc public.
- Nhu cầu database, storage, queue hoặc dependency khác.
- Profile tài nguyên, khả năng mở rộng và mức phục hồi.
- Yêu cầu backup, retention, RPO/RTO nếu có dữ liệu bền vững.
- Mức độ quan sát, SLO hoặc mức hỗ trợ dự kiến.

Trước khi tạo repository hoặc tài nguyên, IDP cần xác thực danh tính, kiểm tra quyền tạo dịch vụ, kiểm tra tên có bị trùng, xác nhận owner tồn tại và đánh giá quota/policy. Lỗi đầu vào cần chỉ rõ trường nào sai và cách sửa. Nếu một yêu cầu public endpoint cần phê duyệt, giao diện nên thông báo ngay thay vì đợi đến cuối quá trình.

Ví dụ request metadata:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceBootstrap
metadata:
  name: order-api
  owner: team-commerce
spec:
  template: internal-http-service
  runtime: container
  environments:
    - development
    - staging
    - production
  network:
    exposure: internal
  resources:
    computeProfile: standard
    database: managed-relational
  data:
    classification: confidential
  operations:
    tier: standard
    backup: daily
~~~

Đây là schema minh họa, không phải API cụ thể của một nền tảng. Catalog cần định nghĩa rõ giá trị như standard, confidential và daily có ý nghĩa gì, cùng các lựa chọn hợp lệ theo từng môi trường.

## Giai đoạn 3: Tạo repository và cấu trúc dự án

Sau khi yêu cầu vượt qua kiểm tra đầu vào, template generator tạo repository từ phiên bản template đã được quản lý. Template nên tạo một dự án có thể build và chạy ngay, đồng thời bao gồm những thành phần cần thiết để dịch vụ có thể vận hành.

Một cấu trúc tham khảo:

~~~text
order-api/
  src/                         # Mã nguồn ứng dụng
  tests/
    unit/
    integration/
  docs/
    README.md
    runbook.md
    architecture.md
  deploy/
    base/
    overlays/
      development/
      staging/
      production/
  infra/
    modules/
    environments/
  .ci/
    pipeline.yml
  observability/
    dashboards/
    alerts/
  service.yaml
  CODEOWNERS
  Makefile
~~~

Template cần tạo hoặc liên kết:

- README hướng dẫn build, chạy local, test và debug.
- Service metadata có tên, owner, lifecycle, repository và dependency.
- CODEOWNERS hoặc cơ chế review tương đương.
- Pipeline CI ban đầu và quy tắc bảo vệ nhánh.
- Cấu hình triển khai theo môi trường.
- Module IaC hoặc tham chiếu đến module được nền tảng quản lý.
- Health endpoint, cấu hình logging và telemetry mẫu.
- Runbook cho các lỗi thường gặp và hướng dẫn rollback.
- Dashboard và alert mặc định theo loại workload.

Template phải được version hóa. Khi template thay đổi, dịch vụ đã tạo cần có cách xem phiên bản hiện tại, đọc changelog và nâng cấp theo lộ trình. Không nên âm thầm sửa repository của mọi nhóm khi một template được phát hành phiên bản mới.

## Giai đoạn 4: Phát triển và kiểm tra cục bộ

Golden Path nên giúp developer chạy dịch vụ trên máy cá nhân bằng các lệnh quen thuộc và có kết quả dự đoán được. Một môi trường local tốt giảm vòng phản hồi trước khi mã đi vào CI.

Template có thể cung cấp các lệnh chuẩn như:

~~~bash
make setup
make run
make test
make lint
make build
~~~

Các lệnh trên là ví dụ. Dự án thực tế có thể dùng npm, Gradle, Maven, Go, Python hoặc công cụ phù hợp với runtime. Điều quan trọng là README mô tả rõ yêu cầu môi trường, cách cài dependency, biến cấu hình, cách chạy test và cách khởi động dịch vụ.

Developer cần có:

- Cấu hình mẫu không chứa secret thật.
- Cách lấy credential qua cơ chế identity hoặc secret store được hỗ trợ.
- Test fixture và dữ liệu giả lập an toàn.
- Dependency local hoặc mock service khi có thể.
- Quy tắc format, lint và static analysis nhất quán với CI.
- Hướng dẫn kiểm tra health endpoint và log.

Local development không nhất thiết phải mô phỏng toàn bộ production. Nhưng khác biệt giữa local và môi trường chạy cần được ghi rõ, đặc biệt với database, message broker, network policy và identity.

## Giai đoạn 5: CI kiểm thử và kiểm soát chất lượng

CI chạy mỗi khi có pull request hoặc thay đổi theo quy tắc repository. Mục tiêu là phát hiện lỗi sớm và tạo bằng chứng trước khi mã được đóng gói.

Một pipeline phổ biến có các nhóm bước:

1. **Checkout và chuẩn bị:** lấy commit chính xác, cài dependency từ lockfile và xác định phiên bản toolchain.
2. **Kiểm tra cấu trúc:** format, lint, type check và kiểm tra cấu hình.
3. **Unit test:** kiểm tra logic thành phần với tốc độ nhanh.
4. **Integration/contract test:** kiểm tra tương tác với database, API hoặc dependency bằng môi trường test có kiểm soát.
5. **Security scan:** SAST, dependency scan, secret scan và kiểm tra cấu hình.
6. **Build:** biên dịch hoặc đóng gói ứng dụng thành artifact.
7. **Container/image scan:** kiểm tra base image, package và lỗ hổng theo policy.
8. **Publish candidate:** tạo artifact ứng với commit, lưu metadata và kết quả kiểm tra.

Pipeline cần phân biệt kiểm tra bắt buộc và cảnh báo. Một lỗ hổng vượt ngưỡng policy có thể chặn phát hành; một cảnh báo có mức rủi ro thấp có thể được ghi nhận để xử lý theo SLA. Ngoại lệ cần owner, lý do, phạm vi và thời hạn.

Ví dụ pipeline khái quát:

~~~yaml
stages:
  - validate
  - test
  - security
  - build
  - publish

validate:
  script:
    - make format-check
    - make lint
    - make typecheck

unit-tests:
  needs: [validate]
  script:
    - make test-unit

integration-tests:
  needs: [unit-tests]
  script:
    - make test-integration

security:
  needs: [validate]
  script:
    - run-sast
    - scan-dependencies
    - scan-secrets

build:
  needs: [integration-tests, security]
  script:
    - build-application
    - build-container

publish:
  needs: [build]
  script:
    - publish-image-with-commit-digest
    - generate-sbom
    - sign-artifact
    - publish-provenance
~~~

Đây là pseudo configuration để mô tả thứ tự và phụ thuộc, không phải cú pháp hoàn chỉnh của một CI vendor. Pipeline thật cần khóa phiên bản action/plugin, runner image và dependency; bảo vệ secret; giới hạn quyền ghi registry; và lưu log theo chính sách.

## Giai đoạn 6: Tạo artifact bất biến và có thể truy vết

Sau khi test và scan đạt, CI tạo artifact để triển khai. Với container, artifact thường là image được tham chiếu bằng digest. Với ứng dụng khác, có thể là package, binary hoặc bundle được lưu trong artifact repository.

Một artifact phát hành nên liên kết được với:

- Source repository và commit đã tạo artifact.
- Pipeline run và phiên bản cấu hình pipeline.
- Kết quả test và security scan.
- SBOM hoặc metadata dependency khi được yêu cầu.
- Chữ ký và provenance để xác minh nguồn gốc.
- Artifact digest và registry location.
- Thời điểm tạo, người hoặc danh tính máy khởi chạy và trạng thái phê duyệt.

Nên build một lần rồi promotion cùng artifact qua staging và production. Nếu mỗi môi trường build lại từ source, artifact production có thể khác artifact đã được kiểm thử. Tag dễ thay đổi như latest không đủ để chứng minh chính xác phiên bản nào đang chạy; dùng digest hoặc định danh bất biến cho release.

Artifact registry cũng cần lifecycle policy, quyền pull/push, retention và cơ chế xóa an toàn. Không nên để pipeline có quyền quản trị toàn bộ registry nếu chỉ cần ghi vào một namespace của dịch vụ.

## Giai đoạn 7: Cấp phát hạ tầng theo hợp đồng

Sau khi metadata và nhu cầu tài nguyên được xác nhận, IDP gọi workflow provisioning hoặc module IaC đã được phê duyệt. Developer khai báo ý định, chẳng hạn profile compute standard, network internal và database managed-relational. Nền tảng ánh xạ lựa chọn đó sang implementation cụ thể.

Một workflow hạ tầng có thể:

- Kiểm tra quota, vùng, budget và policy.
- Tạo hoặc liên kết network, subnet, route và security policy.
- Cấp compute hoặc namespace/runtime phù hợp.
- Tạo database, storage, queue hoặc dịch vụ phụ trợ.
- Gắn identity và quyền truy cập cho workload.
- Cấu hình backup, mã hóa, tagging và logging.
- Ghi mapping giữa logical resource ID và physical resource ID.
- Xác minh tài nguyên và công bố endpoint hoặc reference cần thiết.

Infrastructure as Code nên quản lý trạng thái hạ tầng. Mọi thay đổi production cần plan, review hoặc approval theo mức rủi ro. Hệ thống phải hỗ trợ idempotency, retry có kiểm soát và xử lý cấp phát một phần. Nếu network đã tạo nhưng database thất bại, operation cần thể hiện rõ tài nguyên nào tồn tại và cách tiếp tục hoặc thu hồi.

Không đưa secret trực tiếp vào manifest, log hoặc output pipeline. Workload nhận quyền truy cập thông qua workload identity hoặc secret reference được cấp theo chính sách.

## Giai đoạn 8: Triển khai vào development và staging

Sau khi artifact và môi trường sẵn sàng, luồng triển khai cập nhật cấu hình workload. Nếu dùng GitOps, pipeline hoặc release workflow tạo pull request hoặc commit vào repository cấu hình với artifact digest đã xác minh. GitOps controller theo dõi revision và đồng bộ desired state vào cluster.

Nếu dùng cơ chế CD khác, hệ thống cần có cùng nguyên tắc: triển khai artifact bất biến, quyền hạn giới hạn, trạng thái có thể truy vấn, audit trail và cơ chế rollback.

Một lộ trình thường gặp:

1. Deploy vào development để kiểm tra tích hợp ban đầu.
2. Deploy vào staging với cấu hình gần production.
3. Chạy smoke test, integration test và kiểm tra dependency.
4. Xác minh cấu hình, quyền, network, secret và telemetry.
5. Đánh giá readiness gate trước khi cho phép promotion.

Staging nên phản ánh những đặc tính quan trọng của production, nhưng có thể khác về quy mô hoặc dữ liệu. Nếu môi trường staging không có khả năng kiểm tra một tính năng production như multi-zone failover, Golden Path phải nêu rõ giới hạn đó.

## Giai đoạn 9: Promotion và triển khai production

Production cần điều kiện phát hành rõ ràng. Các điều kiện có thể gồm:

- CI bắt buộc đã thành công trên đúng commit.
- Artifact digest đã được ký và provenance hợp lệ.
- Security policy đạt hoặc ngoại lệ còn hiệu lực.
- Integration/smoke test staging đạt.
- Owner và approval phù hợp đã xác nhận.
- Thay đổi hạ tầng có plan và phê duyệt riêng nếu cần.
- SLO, rollback và người chịu trách nhiệm được xác định.

Chiến lược rollout phụ thuộc loại dịch vụ và khả năng runtime:

| Chiến lược | Cách hoạt động | Khi phù hợp | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Rolling update | Thay từng nhóm instance/pod theo cấu hình rollout | Dịch vụ stateless, tương thích phiên bản | Có thể tồn tại hai phiên bản đồng thời; cần tương thích API và dữ liệu |
| Canary | Chuyển một tỷ lệ nhỏ traffic sang phiên bản mới rồi tăng dần | Dịch vụ có metric và traffic đủ để so sánh | Cần phân tích tín hiệu và ngưỡng dừng đáng tin cậy |
| Blue-green | Chuẩn bị môi trường mới rồi chuyển traffic | Cần chuyển đổi nhanh và có khả năng duy trì hai môi trường | Tốn thêm tài nguyên; dữ liệu và session cần xử lý |
| Recreate | Dừng phiên bản cũ rồi tạo phiên bản mới | Workload ngắn hạn hoặc không yêu cầu phục vụ liên tục | Có downtime và cần lịch bảo trì phù hợp |

Không có chiến lược rollout nào tự bảo đảm an toàn. Cần readiness/liveness probe, giới hạn tốc độ rollout, timeout, tiêu chí health và hành vi khi vượt ngưỡng. Với canary, hệ thống có thể tự dừng hoặc rollback khi error rate, latency hoặc saturation xấu hơn baseline đã định nghĩa.

Promotion nên dùng cùng artifact digest giữa các môi trường. Cấu hình môi trường có thể khác, nhưng artifact phải truy vết được về cùng một build đã kiểm tra.

## Giai đoạn 10: Quan sát dịch vụ ngay từ đầu

Observability phải là một phần của Golden Path, không phải công việc tùy chọn sau khi xảy ra sự cố. Template nên tích hợp instrumentation, logging convention, metric và trace context ngay từ lúc tạo dự án.

### Metrics

Metric giúp trả lời dịch vụ đang hoạt động tốt đến đâu và có xu hướng suy giảm hay không. Một dịch vụ HTTP thường cần theo dõi:

- Request rate hoặc throughput.
- Error rate theo mã trạng thái và loại lỗi.
- Latency ở các phân vị như P50, P90 và P99.
- Saturation của CPU, memory, connection pool, queue hoặc worker.
- Dependency health và tỷ lệ timeout.
- Các chỉ số nghiệp vụ quan trọng nếu phù hợp.

Không nên chỉ đo CPU và memory. Tài nguyên có thể bình thường trong khi người dùng gặp lỗi do database chậm hoặc dependency timeout.

### Logs

Log cần có cấu trúc, timestamp chuẩn, mức độ nghiêm trọng và correlation ID. Log nên giúp truy vết request qua nhiều thành phần mà không chứa password, token, secret hoặc dữ liệu nhạy cảm không cần thiết. Quy định retention và quyền truy cập cần phù hợp với phân loại dữ liệu.

### Traces

Distributed tracing giúp nối một request qua API gateway, service, database và dependency. Context propagation cần được duy trì qua HTTP, message queue hoặc RPC. Trace giúp nhận diện span chậm và dependency gây lỗi.

### Health và readiness

Readiness cho biết workload có thể nhận traffic hay chưa. Liveness giúp phát hiện tiến trình bị kẹt cần khởi động lại. Hai loại kiểm tra có mục đích khác nhau; liveness không nên phụ thuộc vào một dịch vụ bên ngoài chập chờn nếu điều đó có thể tạo vòng lặp restart.

### Dashboard và alert

Golden Path có thể tạo dashboard mặc định theo service metadata, hiển thị traffic, error, latency, saturation, deployment và dependency. Alert cần gắn với triệu chứng ảnh hưởng người dùng hoặc nguy cơ vi phạm SLO, có owner, mức độ ưu tiên và runbook.

Một cảnh báo tốt cho biết:

- Điều gì đang bất thường và bắt đầu từ khi nào.
- Dịch vụ, môi trường và nhóm chịu trách nhiệm.
- Tác động đến người dùng hoặc SLI nào.
- Dashboard, trace hoặc log nào cần xem.
- Runbook và hành động đầu tiên được khuyến nghị.

## SLI, SLO và tiêu chí vận hành

Golden Path nên giúp developer xác định những chỉ số phản ánh trải nghiệm thực tế. Service Level Indicator (SLI) là phép đo, chẳng hạn tỷ lệ request thành công hoặc latency dưới ngưỡng. Service Level Objective (SLO) là mục tiêu cho SLI trong một cửa sổ thời gian.

Ví dụ minh họa cho một API nội bộ:

| SLI | Định nghĩa ví dụ | SLO minh họa |
| --- | --- | --- |
| Availability | Tỷ lệ request hợp lệ không gặp lỗi dịch vụ | 99,9% trong 30 ngày |
| Latency | Tỷ lệ request hoàn tất dưới ngưỡng đã chọn | 95% dưới 300 ms |
| Error rate | Tỷ lệ request lỗi do dịch vụ | Dưới 0,1% |
| Provisioning time | Thời gian từ request đến khi môi trường Ready | P90 dưới 15 phút cho profile chuẩn |

Các con số trên chỉ là ví dụ, không phải cam kết của module hay tổ chức. SLO thực tế cần dựa trên nhu cầu người dùng, kiến trúc, chi phí và dữ liệu vận hành. Không nên đặt mục tiêu mà hệ thống không có khả năng đo hoặc không có hành động khi vi phạm.

Với dịch vụ có SLO, dashboard nên hiển thị error budget và xu hướng tiêu thụ. Khi error budget giảm nhanh, nhóm có thể giảm tốc độ phát hành hoặc ưu tiên độ ổn định. Golden Path có thể cung cấp mặc định và hướng dẫn, nhưng owner dịch vụ vẫn chịu trách nhiệm xác nhận mục tiêu phù hợp.

## Giai đoạn 11: Xử lý lỗi, rollback và phục hồi

Luồng chuẩn cần mô tả trước cách xử lý khi một giai đoạn thất bại. Những trường hợp phổ biến:

| Sự cố | Phản ứng trong Golden Path |
| --- | --- |
| Template tạo repository thất bại | Ghi trạng thái operation, cho phép retry idempotent và tránh tạo repository trùng |
| CI test thất bại | Chặn artifact release, hiển thị test report và chỉ dẫn sửa lỗi |
| Security gate thất bại | Chặn promotion theo policy, hiển thị finding và quy trình ngoại lệ có owner |
| Artifact publish thất bại | Kiểm tra registry và quyền, retry có giới hạn, giữ liên kết với build |
| IaC apply thất bại một phần | Đọc state và tài nguyên thực tế, tiếp tục an toàn hoặc thực hiện compensation |
| Deployment rollout không khỏe | Dừng rollout, giữ phiên bản đang phục vụ nếu có thể và kích hoạt rollback |
| SLO suy giảm sau phát hành | Đánh giá canary/health signal, rollback hoặc giảm traffic theo quy trình |
| Observability không nhận dữ liệu | Cảnh báo telemetry gap, không kết luận dịch vụ khỏe chỉ vì không có alert |

Rollback ứng dụng thường đưa workload về artifact digest trước đó hoặc revert thay đổi cấu hình GitOps. Rollback hạ tầng phức tạp hơn: một thay đổi database schema hoặc dữ liệu có thể không đảo ngược an toàn. Vì vậy, migration cần chiến lược tương thích ngược, backup và kế hoạch phục hồi dữ liệu.

Mỗi bước dài hạn cần có operation ID, trạng thái, idempotency, retry policy và timeout. Nếu người dùng gửi lại yêu cầu sau khi client timeout, hệ thống phải truy vấn operation cũ hoặc dùng idempotency key để tránh tạo tài nguyên trùng.

## Giai đoạn 12: Bàn giao vận hành và vòng đời dịch vụ

Khi dịch vụ đi vào hoạt động, Golden Path cần để lại thông tin đủ cho owner và đội hỗ trợ:

- Service catalog record và owner hiện tại.
- Repository, pipeline, artifact digest và release history.
- Tài nguyên hạ tầng và dependency.
- Endpoint, môi trường, cấu hình runtime và secret reference.
- Dashboard, SLO, alert và runbook.
- Lịch backup, retention và hướng dẫn phục hồi.
- Quy trình thay đổi, phê duyệt, rollback và escalation.
- Phiên bản template và Golden Path đã dùng.

Service metadata nên là nguồn liên kết giữa các hệ thống. Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: order-api
  owner: team-commerce
  lifecycle: production
spec:
  repository: scm.example/team-commerce/order-api
  runtime: kubernetes
  delivery:
    pipeline: standard-container
    deployment: gitops
  operations:
    tier: standard
    dashboard: observability.example/services/order-api
    runbook: docs/runbook.md
~~~

Đây là metadata minh họa. Catalog cần xác định trường nào do developer khai báo, trường nào do hệ thống đồng bộ và ai có quyền cập nhật. Owner phải được giữ chính xác khi nhóm thay đổi tổ chức hoặc dịch vụ được chuyển giao.

Vòng đời không kết thúc ở lần deploy đầu tiên. Golden Path cần hỗ trợ nâng cấp template, runtime, base image, dependency, module IaC và policy; đồng thời nhắc owner xử lý tài nguyên hết hạn hoặc không còn sử dụng. Khi decommission, cần kiểm tra dependency, backup, retention, DNS, quyền và tài nguyên còn sót trước khi thu hồi.

## Sơ đồ luồng end-to-end

Sơ đồ dưới đây thể hiện các thành phần chính và vòng phản hồi:

~~~mermaid
flowchart TD
    D[Developer] --> C[IDP service catalog]
    C --> F[Chọn Golden Path và khai báo service]
    F --> V[Identity, schema, quota và policy]
    V --> T[Template tạo repository và metadata]
    T --> S[Source control]
    S --> CI[CI: lint, test, scan, build]
    CI --> G{Quality gates đạt?}
    G -- Không --> FB[Feedback cho developer]
    FB --> S
    G -- Có --> A[Artifact registry: digest, SBOM, signature]
    F --> I[IaC provisioning]
    I --> H[Compute, network, storage, database]
    A --> ST[Staging deployment]
    H --> ST
    ST --> Q[Smoke test và readiness checks]
    Q --> R{Promotion gate đạt?}
    R -- Không --> FB
    R -- Có --> P[Production rollout]
    P --> O[Metrics, logs, traces, alerts]
    O --> M{SLO và health đạt?}
    M -- Không --> RB[Rollback hoặc incident workflow]
    M -- Có --> RUN[Service vận hành]
    RB --> O
    RUN --> O
    O --> IDP[Service catalog và platform feedback]
    IDP --> C
~~~

Luồng này là mô hình khái quát. Một số bước có thể song song, ví dụ tạo repository và cấp môi trường development. Production promotion có thể cần phê duyệt riêng. Điểm quan trọng là mọi bước đều có trạng thái, owner và kết quả có thể truy vết.

## Ví dụ: tạo và phát hành order-api

Một nhóm thương mại điện tử cần một API nội bộ để xử lý đơn hàng. Họ chọn Golden Path “Internal HTTP Service” trong IDP và khai báo:

- Tên: order-api.
- Owner: team-commerce.
- Runtime: container trên Kubernetes.
- Network: internal, chỉ cho phép các dịch vụ được chỉ định gọi.
- Database: managed relational.
- Môi trường: development, staging và production.
- Dữ liệu: confidential, mã hóa khi lưu trữ và backup theo policy.
- Quan sát: HTTP metrics, structured logs, traces và dashboard chuẩn.

IDP kiểm tra owner, quyền và quota. Template tạo repository có README, health endpoint, test, pipeline, service metadata, cấu hình deploy và runbook. Developer clone repository, chạy local test rồi tạo pull request. CI chạy lint, unit test, integration test, scan dependency và secret. Khi gate đạt, pipeline tạo container image, gắn digest, SBOM, chữ ký và provenance.

Đồng thời, workflow IaC tạo network nội bộ, database và runtime theo profile đã chọn. Sau khi tài nguyên vượt qua kiểm tra cấu hình, IDP công bố logical resource ID và endpoint cần thiết. Pipeline hoặc release workflow cập nhật image digest vào cấu hình staging. GitOps controller đồng bộ workload, sau đó smoke test kiểm tra endpoint, database connection và health.

Khi staging đạt tiêu chí, owner mở promotion cho production. Policy kiểm tra approval, artifact signature, security findings và thay đổi hạ tầng. Release dùng chiến lược canary; hệ thống theo dõi error rate, latency và saturation. Nếu các tín hiệu giữ trong ngưỡng, rollout tiếp tục; nếu error rate tăng vượt ngưỡng, rollout dừng và phiên bản trước được khôi phục.

Sau phát hành, dashboard và alert được liên kết trong service catalog. Owner nhận runbook và thông tin dependency. Dữ liệu provisioning time, deployment frequency, change failure rate, MTTR và phản hồi developer được dùng để cải thiện Golden Path.

## Quy tắc thiết kế để Golden Path có thể duy trì

**Giữ mặc định an toàn.** Network nội bộ, quyền tối thiểu, secret store, image được kiểm tra, log có cấu trúc và owner rõ ràng nên là baseline cho trường hợp phổ biến.

**Đặt kiểm soát tại đúng bước.** Schema và quota kiểm tra khi tiếp nhận; security scan kiểm tra trước publish; phê duyệt production trước promotion; readiness và SLO kiểm tra sau rollout.

**Tạo artifact một lần.** Cùng artifact digest đi qua các môi trường để bảo đảm phiên bản production chính là phiên bản đã được kiểm tra.

**Giữ trạng thái xuyên suốt.** Dùng request ID, service ID, commit, build ID, artifact digest, IaC operation và deployment revision để liên kết sự kiện.

**Thiết kế cho lỗi và retry.** Mỗi operation cần timeout, idempotency, retry policy, trạng thái một phần và quy trình compensation phù hợp.

**Cho phép mở rộng có kiểm soát.** Golden Path nên có extension point, profile nâng cao và cơ chế ngoại lệ có owner, lý do, phạm vi và thời hạn.

**Version hóa các thành phần.** Template, pipeline, module IaC, policy và schema cần version, changelog, compatibility rule và lộ trình deprecation.

**Đặt observability vào template.** Metric, log, trace, health endpoint, dashboard, alert và runbook cần có ngay khi dịch vụ được tạo.

**Giữ quyền sở hữu ở nhóm ứng dụng.** Đội nền tảng duy trì con đường và năng lực dùng chung; nhóm ứng dụng sở hữu mã, dữ liệu, SLO và vận hành dịch vụ của mình.

## Đo lường hiệu quả của Golden Path

Không nên chỉ đo số lượng repository được tạo. Cần đo cả mức độ sử dụng, chất lượng kỹ thuật và kết quả developer nhận được.

| Nhóm chỉ số | Chỉ số ví dụ | Ý nghĩa |
| --- | --- | --- |
| Adoption | Số nhóm và dịch vụ sử dụng Golden Path; tỷ lệ dịch vụ mới đi theo lộ trình | Mức độ chấp nhận |
| Time to first deploy | Thời gian từ yêu cầu tạo dịch vụ đến lần deploy đầu tiên thành công | Tốc độ bắt đầu |
| Provisioning | P50/P90 thời gian cấp môi trường và tỷ lệ provisioning thành công | Chất lượng self-service |
| CI quality | First-pass CI success, thời gian pipeline, tỷ lệ flaky test | Độ tin cậy của kiểm thử |
| Delivery | Deployment frequency, lead time for changes | Khả năng phát hành |
| Stability | Change failure rate, rollback rate, MTTR | Độ an toàn và phục hồi |
| Operations | SLO attainment, alert noise, telemetry coverage | Khả năng vận hành |
| Security | Tỷ lệ artifact có provenance/signature, policy compliance, thời gian xử lý finding | Mức bảo vệ chuỗi cung ứng |
| Developer experience | Mức hài lòng, số ticket hỗ trợ, tỷ lệ thao tác thủ công | Mức giảm ma sát |

Định nghĩa mẫu số và cửa sổ đo cần nhất quán. Ví dụ, deployment frequency phải tính những lần triển khai có tác động đến môi trường nào; change failure rate cần xác định thế nào là deployment gây suy giảm hoặc rollback; MTTR cần thống nhất thời điểm bắt đầu và kết thúc sự cố. Nên phân đoạn theo loại dịch vụ và môi trường để so sánh công bằng.

Khi một chỉ số xấu đi, cần xem cả hành trình. Pipeline chạy nhanh không bù được thời gian chờ phê duyệt kéo dài. Tạo môi trường nhanh không có ý nghĩa nếu workload thiếu dashboard hoặc không thể rollback. Mục tiêu là rút ngắn thời gian để developer có một dịch vụ hoạt động an toàn và có thể vận hành.

## Anti-pattern cần tránh

- **Golden Path chỉ dừng ở template:** tạo repository nhưng bỏ mặc pipeline, hạ tầng, quan sát và vòng đời.
- **Một luồng áp dụng cho mọi workload:** ép API, worker và batch job dùng cùng cấu hình dù nhu cầu khác nhau.
- **Pipeline quá phức tạp:** một file pipeline duy nhất chứa logic hạ tầng, phát hành, policy và xử lý sự cố khó bảo trì.
- **Build lại ở mỗi môi trường:** artifact production không còn giống artifact đã qua test.
- **Không có readiness gate:** rollout báo thành công dù endpoint hoặc dependency chưa sử dụng được.
- **Observability là phần bổ sung:** dịch vụ được tạo mà thiếu metric, log, trace, alert hoặc runbook.
- **Quyền máy quá rộng:** pipeline hoặc controller dùng credential quản trị cho nhiều môi trường.
- **Không có owner:** catalog không biết ai chịu trách nhiệm khi dịch vụ lỗi hoặc cần thu hồi.
- **Tự động hóa thiếu khả năng phục hồi:** retry tạo tài nguyên trùng hoặc hủy operation để lại tài nguyên mồ côi.
- **Không nâng cấp template:** dịch vụ cũ tiếp tục dùng base image, dependency hoặc policy đã lỗi thời.
- **Đo adoption thay cho kết quả:** số lượng dịch vụ tăng nhưng time to first deploy, failure rate hoặc developer satisfaction không cải thiện.

## Lộ trình xây dựng Golden Path

Đội nền tảng nên bắt đầu với một loại dịch vụ phổ biến và một nhóm ứng dụng sẵn sàng thử nghiệm.

1. **Nghiên cứu hành trình hiện tại:** tìm điểm chờ, thao tác lặp, lỗi và yêu cầu vận hành của nhóm ứng dụng.
2. **Chọn phạm vi pilot:** xác định workload, môi trường, dependency và kết quả cần đạt.
3. **Định nghĩa hợp đồng:** metadata, profile, policy, đầu vào, đầu ra và điều kiện Ready.
4. **Tạo template tối thiểu hoàn chỉnh:** repository, test, pipeline, artifact, cấu hình triển khai và quan sát.
5. **Tích hợp cấp phát:** dùng module IaC và provider adapter đã được kiểm thử.
6. **Thiết lập release gate:** promotion, approval, rollout, health check và rollback.
7. **Chạy thử với developer:** quan sát thao tác, thu thập phản hồi và đo time to first deploy.
8. **Cải thiện và công bố:** sửa lỗi, viết tài liệu, công bố version và hỗ trợ migration.
9. **Mở rộng theo nhu cầu:** thêm Golden Path cho workload khác khi có bằng chứng về nhu cầu và năng lực vận hành.

Golden Path cần có owner sản phẩm và nhịp phát hành. Đội nền tảng nên theo dõi lỗi template, tỷ lệ bỏ dở, thời gian tạo dịch vụ, số lần cần hỗ trợ và phản hồi người dùng. Một lộ trình ít được dùng hoặc liên tục tạo ticket có thể cần thiết kế lại thay vì tiếp tục thêm tính năng.

## Checklist đánh giá một Golden Path

Trước khi công bố, hãy kiểm tra:

1. Developer có tìm thấy và hiểu đúng trường hợp sử dụng của Golden Path không?
2. Form có thu thập đủ owner, môi trường, dữ liệu, network và nhu cầu tài nguyên không?
3. Repository có thể build và chạy local theo hướng dẫn không?
4. CI có test, quality gate và security scan phù hợp không?
5. Artifact có định danh bất biến, SBOM/provenance và chữ ký theo policy không?
6. IaC có plan, quyền giới hạn, state và xử lý lỗi một phần không?
7. Staging có tiêu chí smoke test và readiness rõ ràng không?
8. Production có approval, rollout strategy, health gate và rollback không?
9. Dịch vụ có metric, log, trace, dashboard, alert và runbook không?
10. Service catalog có owner, dependency, endpoint và liên kết đến công cụ vận hành không?
11. Có cách nâng cấp template, runtime, module và policy không?
12. Có chỉ số để đo time to first deploy, reliability, adoption và developer experience không?

## Kết luận

Golden Path biến quy trình tạo, kiểm thử, triển khai và quan sát dịch vụ thành một hành trình self-service có chuẩn và có thể lặp lại. Developer bắt đầu từ catalog, khai báo nhu cầu, nhận repository và cấu hình ban đầu, phát triển mã, chạy CI, tạo artifact bất biến, cấp hạ tầng, triển khai qua staging và production, rồi quan sát dịch vụ bằng metric, log, trace, dashboard và alert.

Một Golden Path hoàn chỉnh kết nối công cụ chuyên biệt bằng hợp đồng và trạng thái có thể truy vết; đặt policy và kiểm tra chất lượng ở đúng giai đoạn; cung cấp cơ chế rollout, rollback và phục hồi; đồng thời giữ owner dịch vụ và đội nền tảng cùng chịu trách nhiệm cho trải nghiệm. Khi được đo lường và cải tiến liên tục, Golden Path giúp developer đưa dịch vụ vào vận hành nhanh hơn mà vẫn duy trì chất lượng, bảo mật và khả năng hỗ trợ lâu dài.
