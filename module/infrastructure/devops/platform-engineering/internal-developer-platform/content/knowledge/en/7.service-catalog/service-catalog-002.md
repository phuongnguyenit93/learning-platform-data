# Đăng ký dịch vụ mới và tiếp nhận dịch vụ có sẵn

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tạo dịch vụ mới**, **đăng ký vào software catalog** và **tiếp nhận một dịch vụ đang hoạt động**.
2. Thiết kế luồng đăng ký theo golden path: từ yêu cầu của developer đến khi service có repository, CI/CD, trang catalog và quyền sở hữu rõ ràng.
3. Đưa service hiện hữu vào catalog mà chưa cần viết lại ứng dụng hoặc thay đổi hạ tầng đang chạy.
4. Xác định hợp đồng metadata, nguồn dữ liệu chuẩn, quy tắc định danh, kiểm tra chất lượng và cách xử lý đăng ký trùng.
5. Áp dụng guardrail, vận hành vòng đời đăng ký và đánh giá kết quả bằng chỉ số trải nghiệm nhà phát triển.

## 1. Vì sao đăng ký dịch vụ là một hành trình quan trọng của IDP?

Một developer muốn tạo HTTP service mới có thể phải tạo repository, chọn runtime, cấu hình CI/CD, yêu cầu database, xin quyền truy cập, viết tài liệu, tạo dashboard và liên hệ platform team để triển khai. Nếu mỗi việc là một biểu mẫu rời rạc, developer khó biết lúc nào service thực sự sẵn sàng và ai chịu trách nhiệm các bước còn thiếu.

Trong khi đó, tổ chức thường đã có nhiều service production xuất hiện trước Internal Developer Platform (IDP). Chúng chạy trên Kubernetes, VM hoặc cloud, có pipeline và dashboard riêng nhưng chưa được mô tả nhất quán. Nếu IDP chỉ nhận service sinh từ template mới, phần lớn tri thức và nợ vận hành vẫn bị phân tán.

Vì vậy, chương **Danh mục dịch vụ** cần giải quyết hai hành trình:

- **Dịch vụ mới:** developer tự tạo từ mẫu chuẩn, đi qua các bước cấp tài nguyên, thiết lập pipeline và đăng ký catalog.
- **Dịch vụ có sẵn:** platform và service owner kiểm kê, chuẩn hóa, xác nhận chủ sở hữu rồi đưa service đang vận hành vào catalog, có thể nâng cấp theo chuẩn từng phần.

Đây là một chủ đề thuộc mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: thiết kế IDP như **sản phẩm nội bộ** giúp developer tự tạo service, yêu cầu tài nguyên và triển khai bằng golden path, cùng service catalog, template, self-service API, guardrail, vận hành và đo trải nghiệm. Trọng tâm của bài là thiết kế **onboarding có thể tự phục vụ, đáng tin cậy và duy trì được lâu dài**.

### Ba khái niệm cần phân biệt

| Khái niệm | Điều hệ thống thực hiện | Kết quả |
|---|---|---|
| **Create / scaffold** | Sinh mã nguồn, repository, cấu hình CI/CD hoặc tài nguyên từ template | Thành phần phát triển và tài nguyên khởi đầu |
| **Register** | Đưa mô tả entity vào software catalog qua descriptor, integration hoặc API | Entity có danh tính, owner, liên kết và khả năng tìm kiếm |
| **Onboard / adopt** | Tiếp nhận service đang tồn tại, xác minh metadata và gắn với các chuẩn IDP | Service có ngữ cảnh kỹ thuật, owner và kế hoạch cải thiện |

**Đăng ký không đồng nghĩa với triển khai.** Một service có thể xuất hiện trong catalog trước khi có workload chạy. Ngược lại, một workload production có thể đang phục vụ người dùng mà chưa có trang catalog. Sự xuất hiện của entity cũng không tự chứng minh service đã đạt tiêu chí bảo mật hoặc production readiness.

## 2. Hai hành trình, một mô hình đích

| Tiêu chí | Tạo mới qua golden path | Tiếp nhận service hiện hữu |
|---|---|---|
| Bắt đầu | Người dùng chọn template và tham số | Khảo sát repository, workload, API, pipeline đã có |
| Định danh | Quy ước áp dụng khi tạo | Phải đối chiếu tên, alias và nhiều nguồn |
| Metadata | Sinh từ form và template, bổ sung từ integration | Thu thập, xác minh, chuẩn hóa |
| Owner | Bắt buộc chọn và xác thực | Có thể thiếu hoặc không còn chính xác |
| CI/CD và observability | Có thể tạo theo chuẩn mới | Thường giữ công cụ cũ rồi tích hợp dần |
| Rủi ro chính | Tạo tài nguyên dở dang, retry gây trùng | Nhận diện trùng, sai owner, link lỗi thời |
| Kết quả tối thiểu | Entity tìm được, owner hợp lệ, đường dẫn thao tác rõ | Entity đúng service, owner xác nhận, tài liệu vận hành tìm được |

Hai luồng đều hướng đến một **catalog contract**: định danh ổn định, tên và mô tả có nghĩa, loại, owner, system/domain, lifecycle, nguồn dữ liệu, quan hệ và liên kết tới các công cụ hoạt động.

~~~mermaid
flowchart TD
    A[Developer tạo service mới] --> B[Chọn golden-path template]
    B --> C[Scaffold repository và workflow]
    C --> D[Sinh catalog descriptor]
    E[Tiếp nhận service có sẵn] --> F[Kiểm kê nguồn và xác nhận owner]
    F --> G[Chuẩn hóa descriptor và identity]
    D --> H{Validate và áp policy}
    G --> H
    H -->|Chưa đạt| I[Trả lỗi có hướng sửa]
    I --> D
    I --> G
    H -->|Đạt| J[Đăng ký / Đồng bộ catalog]
    J --> K[Kiểm tra entity và các liên kết]
    K --> L[Developer tìm kiếm và sử dụng]
    L --> M[Duy trì metadata và lifecycle]
~~~

Đây là luồng logic. Tùy công cụ, đăng ký có thể xảy ra thông qua Git discovery, URL descriptor, provider integration hoặc API. Điểm quan trọng là cùng dùng **mô hình dữ liệu và các kiểm tra tối thiểu**, nhưng không ép cả hai luồng đi qua những bước provisioning giống nhau.

## 3. Hợp đồng metadata: phải đăng ký những gì?

Một bản ghi service tốt giúp trả lời: **đây là gì, thuộc hệ thống nào, ai chịu trách nhiệm, mã và tài liệu ở đâu, liên quan đến thành phần nào, còn đang hoạt động không?**

| Metadata | Mục đích | Quy tắc đề xuất |
|---|---|---|
| Kind, namespace, name | Định danh duy nhất entity | Chuẩn hóa tên; tránh thay đổi chỉ vì đổi repo |
| Description và tags | Cho phép tìm theo chức năng nghiệp vụ | Ngắn, rõ, có từ khóa người dùng thực sự tìm |
| Owner | Có đầu mối xử lý sự cố và thay đổi | Tham chiếu group tồn tại; owner xác nhận |
| System và domain | Đặt service trong bản đồ kiến trúc | Dùng taxonomy chung; không tạo tên tùy ý |
| Type và lifecycle | Phân loại service và giai đoạn | Giá trị chuẩn như service, worker; experimental, production, deprecated |
| Repository | Đi tới mã nguồn | URL đúng, không nhầm monorepo với một component |
| Docs, runbook, dashboard | Giúp phát triển và vận hành | Yêu cầu theo độ quan trọng |
| APIs, dependencies | Hiểu hợp đồng và quan hệ | Quan hệ có nguồn và được kiểm chứng |
| Nguồn đồng bộ, thời điểm cập nhật | Đánh giá độ tin cậy metadata | Phân biệt dữ liệu khai báo và quan sát từ runtime |

Các trường như SLO, mức độ quan trọng, on-call, phân loại dữ liệu, khu vực triển khai và policy có thể được bổ sung theo nhu cầu. Không nên khiến developer phải nhập lại thông tin có sẵn ở Git, cloud, identity directory hoặc observability.

### Identity không phải tên deployment

Với mô hình entity kiểu Backstage, định danh đầy đủ thường có dạng:

~~~text
kind:namespace/name

component:default/checkout-api
api:default/checkout-public-api
group:default/checkout-team
~~~

Không đồng nhất một repository, một deployment và một component:

- Repository commerce-services có thể chứa checkout-api và pricing-worker: **hai component** nếu có trách nhiệm riêng.
- Workload checkout-api-prod và checkout-api-staging có thể đại diện cho **một component logic** đang chạy ở hai môi trường.
- Khi đổi tên repository, catalog identity có thể được giữ nguyên nếu không đổi ranh giới trách nhiệm. Nếu phải đổi entity ID, cần cập nhật tham chiếu và hướng dẫn migration.

Trước khi tạo bản ghi, so khớp **canonical ID**, alias, repo và workload để xác định entity đã tồn tại chưa. Đăng ký lặp lại nên cập nhật hoặc hòa giải dữ liệu, không tự động tạo bản sao.

## 4. Hành trình A: tạo dịch vụ mới từ golden path

Giả sử developer cần tạo một HTTP API nội bộ cho hệ thống commerce.

### Bước 1. Chọn template

Trang self-service có thể cung cấp các mẫu như REST API, background worker, scheduled job và event consumer. Mỗi template nêu rõ runtime, đặc điểm vận hành, điều kiện áp dụng, loại tài nguyên hỗ trợ và đầu mối platform.

Developer chọn template phù hợp với tính chất workload. Việc đưa ra một template được chuẩn hóa giúp tránh để từng team tự ghép các thiết lập CI/CD, monitoring và security không nhất quán.

### Bước 2. Nhập tham số cần thiết

Form nên ngắn, gồm tên và mô tả service, owner, system/domain, loại service, lựa chọn môi trường và nhu cầu tài nguyên. Owner chọn từ directory group thay vì nhập text tùy ý. Template điền mặc định tốt cho runtime, logging, CI và bảo mật.

Đối với service mới, lifecycle ban đầu có thể là experimental rồi nâng lên production theo quy trình readiness. Không ghi token, password hay thông tin kết nối có bí mật vào form được lưu thô, source code hoặc descriptor. Secret nên do cơ chế quản lý bí mật của nền tảng cấp và phân phối.

### Bước 3. Kiểm tra trước khi tạo

Kiểm tra tên chưa trùng, owner hợp lệ, người yêu cầu có quyền thuộc team/system, quota và loại tài nguyên được phép, template đang được hỗ trợ. Tài nguyên có chi phí hoặc rủi ro cao có thể cần phê duyệt. Những kiểm tra quan trọng phải thực hiện cả ở backend, không chỉ ở UI.

### Bước 4. Provision và scaffold

Workflow có thể thực hiện:

1. Sinh mã nguồn, cấu trúc dự án, README và bộ test khởi đầu.
2. Tạo repository, gán quyền team và branch protection.
3. Thiết lập pipeline build, test, kiểm tra chất lượng và triển khai.
4. Cấp tài nguyên theo policy qua IaC hoặc self-service API.
5. Sinh descriptor catalog, tài liệu, runbook và liên kết monitoring.

Mỗi bước có thể thất bại độc lập. Cần lưu trạng thái và tài nguyên đã tạo để retry đúng phần thiếu hoặc xử lý bù trừ khi hủy, thay vì giả định mọi bước được thực thi trong một giao dịch atomic.

### Bước 5. Đăng ký vào catalog

Descriptor được commit vào repository hoặc công bố qua nguồn integration được catalog hỗ trợ. Sau khi ingest, entity được lập chỉ mục, có owner và xuất hiện trên trang tìm kiếm. Một số triển khai dùng bước đăng ký URL; số khác tự động phát hiện file qua Git provider.

**Commit descriptor chưa bảo đảm entity xuất hiện ngay.** Ingestion, validation và lập chỉ mục có thể bất đồng bộ. Workflow nên kiểm tra trang entity thực sự có thể truy vấn và giải quyết được các tham chiếu quan trọng trước khi đánh dấu hoàn tất.

### Bước 6. Bàn giao kết quả

Trang kết quả nên hiển thị đường dẫn đến catalog entity, repository, pipeline, hướng dẫn triển khai và tài liệu. Developer cần biết thao tác kế tiếp, team hỗ trợ và điều kiện production readiness còn thiếu. Nếu provisioning còn dở, phải hiển thị lỗi cụ thể và khả năng retry.

Một sơ đồ trạng thái **workflow IDP** minh họa:

~~~text
REQUESTED -> VALIDATING -> PROVISIONING -> REGISTERING -> VERIFYING -> READY
                 |              |              |            |
                 +--------------+--------------+------------+
                                       |
                                       v
                                  NEEDS_ACTION
                                  (fix / retry)
~~~

Các trạng thái trên do workflow nội bộ thiết kế, không phải các field mặc định bắt buộc của mọi phần mềm catalog. Trong việc tạo tài nguyên, nên sử dụng **idempotency key**, checkpoint và phép kiểm tra tồn tại để retry không tạo thêm repo hay database trùng.

## 5. Hành trình B: tiếp nhận một dịch vụ có sẵn

Mục tiêu đầu tiên là **làm cho service đang tồn tại có thể được phát hiện và quản lý**, chứ không nhất thiết thay đổi runtime, CI/CD và hạ tầng ngay lập tức.

### Bước 1. Kiểm kê các ứng viên

Nguồn kiểm kê có thể gồm Git provider, Kubernetes workloads, cloud inventory, IaC, API gateway, CI/CD, monitoring và danh bạ on-call. Cần đối chiếu với thông tin từ team: có những job hoặc service không được tất cả công cụ phát hiện.

Hãy chú ý trường hợp monorepo, service chạy nhiều cluster, job không có HTTP endpoint và SaaS bên ngoài. Một workload không nhất thiết là một component; một repository cũng không nhất thiết là một service.

### Bước 2. Nhận diện service và khử trùng lặp

Map ứng viên sang canonical identity trước khi ghi catalog. Nếu Git discovery đã tạo checkout-api còn người dùng tiếp tục đăng ký URL cùng descriptor, nền tảng cần nhận biết đây là một thực thể và xử lý nguồn đăng ký, không tạo hai bản ghi cạnh tranh.

Nếu hai nguồn mâu thuẫn về owner, đừng mặc định người commit gần nhất là người chịu trách nhiệm. Cần xác nhận với nhóm duy trì, người quản lý system hoặc lịch trực ca và ghi nhận kết quả.

### Bước 3. Thu thập metadata và phân loại thiếu sót

Nhóm sở hữu bổ sung mục đích service, owner, system, lifecycle, repo, docs, API và dependency có cơ sở. Với service production, nên ưu tiên runbook, dashboard và kênh on-call.

Nếu một số thông tin chưa đầy đủ, phân biệt **lỗi chặn** và **cảnh báo**. Ví dụ owner không xác định có thể chặn công bố chính thức, trong khi thiếu một dependency chưa xác minh có thể hiển thị cảnh báo. Cách xử lý phụ thuộc policy và mức độ quan trọng của service.

### Bước 4. Chọn cách nạp dữ liệu

| Phương án | Khi nào phù hợp? | Điều cần quản trị |
|---|---|---|
| Descriptor trong repo và Git discovery | Team có thể thêm file và review bằng pull request | Quy tắc đường dẫn, schema và cập nhật |
| Đăng ký URL descriptor | UI/API catalog hỗ trợ thêm location | URL truy cập được, không tạo nguồn trùng |
| Đồng bộ từ provider/inventory | Nhiều service có metadata trong Kubernetes, cloud, IaC hoặc CMDB | Mapping identity, provenance, xung đột giữa nguồn |
| Repository metadata tập trung | Repo của service cũ chưa sửa được | Owner của metadata, quyền review và lộ trình chuyển giao |

Những phương án này có thể kết hợp, nhưng từng field phải có **source of truth** được chỉ định. Tránh đồng bộ hai chiều không kiểm soát khiến giá trị owner hoặc lifecycle liên tục ghi đè nhau.

### Bước 5. Kiểm tra đăng ký và xác nhận owner

Xác minh entity có trên trang catalog, khớp component thực tế, owner xác nhận, các liên kết quan trọng truy cập được và quan hệ không trỏ sai. Một service mới được tiếp nhận chưa nhất thiết đã đạt toàn bộ chuẩn của IDP; nên thể hiện phần chưa đạt trong scorecard hoặc trạng thái onboarding riêng.

### Bước 6. Duy trì và cải thiện dần

Khi service đổi repo, team, API hoặc trạng thái vòng đời, metadata cần được cập nhật qua PR hoặc đồng bộ. Theo dõi ingestion lỗi, URL hỏng, owner không tồn tại và dữ liệu quá cũ. Khi có dịp thay đổi pipeline hoặc runtime, có thể lựa chọn áp dụng những phần phù hợp của golden path mà không gây gián đoạn không cần thiết.

## 6. Ví dụ descriptor thực tế theo mô hình Backstage

Ví dụ này minh họa cách một team thêm file catalog-info.yaml vào repository checkout-api đang có. Tên team, URL và source chỉ là dữ liệu giả định; phải thay bằng giá trị thực khi triển khai.

~~~yaml
# File: catalog-info.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Kiểm tra giỏ hàng và tạo đơn đặt hàng
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/docs/checkout-api
      title: Tài liệu kỹ thuật
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: checkout-public-api
  description: API công khai cho checkout
spec:
  type: openapi
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  definition:
    $text: https://example.org/openapi/checkout.yaml
~~~

Sau khi catalog ingest thành công:

- Component checkout-api có owner checkout-team và thuộc system commerce.
- Component công bố checkout-public-api và khai báo phụ thuộc pricing-api, orders-db.
- Người dùng truy cập docs và runbook từ trang entity; các entity được tham chiếu cũng cần tồn tại để trang quan hệ đầy đủ.

Điều kiện áp dụng cần kiểm tra: file descriptor đúng schema; URL ở metadata truy cập được; group, system và dependency có định danh hợp lệ; Git integration đã cấu hình discovery hoặc đăng ký location. Một lời khai dependsOn chỉ phản ánh hiểu biết của người duy trì, không thay thế topology quan sát từ traffic và telemetry.

### Validation có thể tự động hóa

1. Kiểm tra YAML hợp lệ và schema tương ứng với loại entity.
2. Kiểm tra canonical identity có bị trùng hay chiếm dụng không.
3. Xác minh owner là group tồn tại, phù hợp với system và có người nhận trách nhiệm.
4. Kiểm tra lifecycle, type, tag và link theo quy tắc tổ chức.
5. Phát hiện secret hoặc dữ liệu nhạy cảm không được lưu trong catalog.
6. Kiểm tra liên kết entity với API, resource, system và các dependency; hiển thị các ref chưa giải quyết.
7. Báo rõ kiểm tra nào lỗi chặn và kiểm tra nào cảnh báo.

Quy tắc nên được công bố trước, chạy trong CI khi metadata nằm trong Git, và trả lỗi có đường dẫn sửa cụ thể. Chỉ thêm càng nhiều validation chưa chắc giúp onboarding tốt hơn; cần cân đối độ tin cậy với chi phí thao tác.

## 7. Tổ chức self-service API và workflow đăng ký

Ở mức kiến trúc, có thể chia thành:

- **Workflow của IDP:** xác thực requester, áp policy, điều phối provisioning, theo dõi trạng thái, phê duyệt, audit và retry.
- **Phần mềm catalog:** ingest metadata, chuẩn hóa entity, dựng quan hệ, lập chỉ mục và cung cấp truy vấn.
- **Nguồn dữ liệu chuyên trách:** Git, cloud, Kubernetes, CI/CD, identity directory, monitoring và on-call.

Ví dụ **API giả định do platform team tự thiết kế** cho tiếp nhận service cũ, không phải endpoint mặc định của Backstage:

~~~http
POST /platform/v1/service-onboardings
Authorization: Bearer <access-token>
Idempotency-Key: <unique-request-id>
Content-Type: application/json

{
  "mode": "existing",
  "source": {
    "type": "git",
    "descriptorUrl": "https://example.org/scm/checkout-api/catalog-info.yaml"
  },
  "expectedOwner": "group:default/checkout-team"
}
~~~

Khi đăng ký có nhiều bước, backend có thể trả HTTP 202 Accepted và operation ID. Người dùng theo dõi kết quả VALIDATING, WAITING_FOR_OWNER, REGISTERING, VERIFYING, READY hoặc FAILED qua trang chi tiết. Nếu thất bại, trả nguyên nhân có thể xử lý, chẳng hạn DUPLICATE_ID, OWNER_NOT_FOUND, SOURCE_UNREACHABLE hoặc BROKEN_REFERENCE.

**Năm tính chất quan trọng:**

1. **Idempotent:** gửi lại cùng yêu cầu không tạo service, database hay entity trùng.
2. **Observable:** các bước có operation ID, log, trạng thái và mã lỗi để hỗ trợ.
3. **Recoverable:** retry được bước an toàn; có khả năng reconcile tài nguyên đã tạo khi lỗi.
4. **Auditable:** lưu ai yêu cầu, ai phê duyệt, policy nào được áp dụng và nguồn metadata.
5. **Secure:** kiểm tra quyền tại backend và hệ thống thực thi; quyền xem catalog không mặc nhiên cho phép deploy.

Đừng báo READY chỉ vì API đăng ký đã trả 200/202. Cần kiểm tra ingestion và trang entity đã có dữ liệu cần thiết. Giao diện nên nói rõ bước nào đang diễn ra, đặc biệt khi catalog sync theo chu kỳ.

## 8. Dữ liệu có nhiều nguồn: quản trị trách nhiệm thế nào?

| Dữ liệu | Nguồn chuẩn có thể chọn | Vấn đề thường gặp |
|---|---|---|
| Owner | Group directory và xác nhận của nhóm duy trì | Git thuộc team A nhưng on-call thuộc team B |
| Repository | SCM provider | Repo đổi tên, URL cũ |
| Workload/môi trường | Kubernetes/cloud inventory | Một service có nhiều deployment |
| CI/CD | CI provider hoặc metadata được xác nhận | Pipeline staging và production khác nhau |
| API | Registry hoặc OpenAPI/AsyncAPI chính thức | Tài liệu khác phiên bản runtime |
| Monitoring/on-call | Observability và hệ thống trực ca | Link hỏng hoặc team không còn trực |
| Lifecycle | Owner và chính sách quản lý service | Không tự đồng nhất “không còn workload” với “đã retire” |

Không có một source of truth duy nhất phù hợp với mọi field. Platform team cần thống nhất trường nào lấy từ Git, trường nào từ inventory runtime, trường nào bắt buộc owner duyệt và quy tắc ưu tiên khi có xung đột.

Khi metadata thay đổi, cần biết ai cập nhật, thay đổi xuất phát từ đâu và khi nào đồng bộ thành công. Một quy trình báo sai đơn giản cho developer sẽ giúp cải thiện chất lượng hơn việc chỉ hiển thị bản ghi lỗi thời.

### Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Requester/developer | Chọn đúng template, owner và system; xác minh kết quả |
| Service owner | Xác nhận ownership, mô tả, tài liệu, thông tin vận hành và cập nhật vòng đời |
| Platform team | Xây template, schema, ingestion, API, guardrail, công cụ sửa lỗi và hỗ trợ |
| Security/governance | Định nghĩa yêu cầu theo mức độ quan trọng, dữ liệu và quyền truy cập |
| SRE/operator | Góp ý chuẩn runbook, dashboard, on-call và triage sự cố |

Platform team sở hữu **trải nghiệm và cơ chế đăng ký**, service owner sở hữu **độ đúng của tri thức về service**.

## 9. Guardrail theo ngữ cảnh

| Guardrail | Dịch vụ mới | Dịch vụ có sẵn |
|---|---|---|
| Định danh và ownership | Kiểm tra trùng, quyền tạo và owner hợp lệ trước scaffold | Reconcile identity, xác minh owner trước khi hoàn tất |
| Bảo mật | Template dùng quyền tối thiểu, scan và secret manager | Kiểm tra hiện trạng, lập backlog khắc phục |
| Chi phí và quota | Chặn hoặc yêu cầu duyệt tài nguyên vượt ngưỡng | Liên kết tài nguyên đang sử dụng để quản trị |
| Vận hành | Tạo mặc định log, metric, tài liệu và pipeline phù hợp | Ghi nhận runbook/dashboard còn thiếu |
| Quyền | Policy thực thi provision/deploy độc lập với quyền đọc catalog | Quyền sửa metadata chỉ cho nhóm được ủy quyền |
| Audit | Ghi requester, policy và provisioning result | Ghi nguồn inventory, quyết định gộp, owner xác nhận |

Guardrail tốt phải nói rõ **vì sao bị chặn, phải sửa gì, ai có thể phê duyệt hoặc hỗ trợ**. Có thể có exception theo thời hạn đối với yêu cầu đặc biệt, nhưng cần lưu lý do, chủ sở hữu và kế hoạch xử lý.

## 10. Các trường hợp góc cạnh cần tính trước

**Thiếu owner:** không chọn tùy tiện người commit gần nhất. Đánh dấu chờ xác nhận; tra thông tin từ team trực ca, người quản lý system hoặc repository permissions. Với service quan trọng, thiếu owner nên là tín hiệu cần xử lý ưu tiên.

**Hai nguồn cùng đăng ký một service:** phát hiện canonical ID trùng, chỉ định nguồn ưu tiên, hòa giải dữ liệu và theo dõi provenance. Không tự xóa một bản ghi nếu chưa xác nhận nó có chứa metadata riêng không.

**Tạo repo thành công nhưng tạo database thất bại:** workflow phải ghi lại repo đã tạo và bước lỗi. Retry từ checkpoint, tránh tạo lại repo; cleanup chỉ theo quy trình an toàn để không mất dữ liệu đã được người dùng tạo.

**Đổi tên hoặc chuyển team:** phân biệt đổi tên hiển thị, repository URL và catalog identity. Nếu đổi identity, cần cập nhật các ref phụ thuộc và có lộ trình chuyển tiếp. Chuyển owner cần có sự tiếp nhận của nhóm mới.

**Ngừng service:** dùng lifecycle và quy trình deprecation; kiểm tra consumer, tài liệu migration và cảnh báo thay vì xóa ngay lịch sử catalog.

**Dịch vụ đối tác/SaaS:** có thể đăng ký entity đại diện cho API hoặc dependency bên ngoài nhưng không yêu cầu repository và CI nội bộ cho một hệ thống tổ chức không vận hành. Cần một owner nội bộ chịu trách nhiệm tích hợp.

**Runtime khác khai báo:** không xem danh sách dependency trong YAML là bản đồ chính xác tuyệt đối. Kết hợp service telemetry hoặc discovery để xác minh khi cần phân tích tác động.

## 11. Đo hiệu quả đăng ký và onboarding

IDP là sản phẩm nội bộ; thành công phải phản ánh developer hoàn thành công việc và catalog duy trì độ tin cậy.

| Chỉ số | Định nghĩa/cách tính | Câu hỏi cần trả lời |
|---|---|---|
| Thời gian tạo service sẵn sàng dùng | Trung vị từ yêu cầu hợp lệ đến repo, pipeline và entity đạt điều kiện tối thiểu | Golden path có nhanh không? |
| Tỷ lệ tự hoàn tất | Yêu cầu hoàn tất không cần platform can thiệp / tổng yêu cầu hợp lệ | Developer có thực sự self-service? |
| Tỷ lệ service được catalog hóa | Service hoạt động có canonical entity / tổng service hoạt động theo inventory độc lập | Onboarding legacy đến đâu? |
| Độ đầy đủ metadata | Entity có đủ trường bắt buộc theo policy / tổng entity trong phạm vi | Người dùng có thể tìm và hiểu service? |
| Tỷ lệ đăng ký trùng/xung đột | Yêu cầu có duplicate/conflict / tổng yêu cầu đăng ký | Identity và reconciliation tốt không? |
| Tỷ lệ entity lỗi đồng bộ | Entity lỗi ingestion hoặc quá ngưỡng stale / tổng entity trong phạm vi | Dữ liệu có đáng tin? |
| Thời gian xác nhận owner | Trung vị từ lúc phát hiện service đến khi xác minh ownership | Nút thắt của legacy onboarding ở đâu? |
| Mức hài lòng theo tác vụ | Phản hồi ngắn sau create/import, số lần phải nhờ hỗ trợ | Trải nghiệm có dễ hiểu? |

Ví dụ, trong một kỳ có **80 yêu cầu tạo service hợp lệ**, trong đó **68 yêu cầu tự hoàn tất**, tỷ lệ tự hoàn tất là **68 / 80 = 85%**. Cần thống nhất định nghĩa yêu cầu hợp lệ và “tự hoàn tất”, đồng thời phân loại lỗi theo validation, policy, SCM, provisioning, ingestion và xác minh để cải thiện đúng bước.

Đo **service mới** riêng với **onboarding service cũ** vì độ phức tạp khác nhau. Không dùng duy nhất số lượng entity được thêm mới làm thước đo thành công: một catalog tăng nhanh nhưng dữ liệu sai owner và URL hỏng sẽ giảm niềm tin của developer.

## 12. Lộ trình triển khai cho platform team

1. **Chọn use case ưu tiên:** ví dụ tạo HTTP API nội bộ và tiếp nhận service production để tìm được owner/runbook.
2. **Chốt contract:** định danh, owner, mô tả, system, lifecycle, repo; phân biệt lỗi chặn và cảnh báo.
3. **Xây một golden path hoàn chỉnh:** scaffold repo, CI, descriptor, liên kết tài liệu; bổ sung tài nguyên theo nhu cầu.
4. **Xây onboarding cho legacy:** inventory, đối chiếu thực thể, owner review, đăng ký descriptor hoặc provider.
5. **Thêm reconciliation và vận hành:** phát hiện trùng, owner không hợp lệ, ingestion lỗi, ref hỏng, metadata cũ.
6. **Pilot và đo lường:** theo dõi thời gian thao tác, tỷ lệ thành công, chất lượng entity và phản hồi trực tiếp của developer.
7. **Mở rộng:** template, công nghệ và nguồn đồng bộ mới trên cơ sở nhu cầu thực tế.

Tránh bắt đầu bằng một form nhiều chục trường khi chưa có cơ chế xác minh và cập nhật. Một số trường ít nhưng chính xác và dễ sửa thường hữu ích hơn một bản ghi rất chi tiết nhưng nhanh chóng lỗi thời.

## 13. Bài tập tình huống

**Bối cảnh:** Một công ty có 50 service: 10 service mới dự kiến tạo từ template chuẩn và 40 service đã chạy trên Kubernetes. Một vài monorepo chứa nhiều ứng dụng, 8 service chưa rõ owner và một số link dashboard không còn hoạt động.

**Yêu cầu:**

1. Thiết kế hai luồng đăng ký và nêu các bước chung.
2. Chọn canonical identity khi một repo có nhiều service hoặc một service có nhiều deployment.
3. Nêu tối thiểu năm metadata cần thiết cùng nguồn thông tin được tin cậy.
4. Đề xuất hai lỗi chặn và hai cảnh báo cho onboarding service production.
5. Xử lý tình huống người dùng gửi một yêu cầu hai lần hoặc catalog đồng bộ chậm.
6. Chọn hai chỉ số trải nghiệm và hai chỉ số độ tin cậy để đánh giá kết quả.

**Gợi ý lời giải:** Luồng mới đi qua template, validation, scaffold/provision, descriptor, ingestion, verification. Luồng cũ đi qua inventory, khử trùng lặp, xác minh owner, metadata, đăng ký, verification. Canonical ID theo component logic thay vì repo/deployment. Có thể chặn thiếu owner hoặc trùng ID, cảnh báo thiếu runbook hoặc dependency chưa xác minh tùy policy. Dùng idempotency key, checkpoint và trạng thái REGISTERING/VERIFYING trước khi READY. Đo thời gian tự hoàn tất, số lần hỗ trợ, độ bao phủ theo inventory độc lập và lỗi đồng bộ.

## 14. Câu hỏi tự kiểm tra

1. Đăng ký một service vào catalog có tự động triển khai và làm nó đạt chuẩn production không? Vì sao?
2. Tại sao nên đưa service hiện hữu vào catalog trước khi yêu cầu chuyển tất cả pipeline sang công cụ mới?
3. Khi monorepo chứa ba workload, làm thế nào xác định số component cần đăng ký?
4. Vì sao người commit gần nhất không nhất thiết là owner?
5. Điều gì xảy ra nếu workflow tạo database được retry mà không có idempotency?
6. Nếu descriptor đã commit nhưng entity chưa xuất hiện, cần kiểm tra những bước nào?
7. Khi Git và Kubernetes báo thông tin mâu thuẫn, bạn cần quy tắc và metadata nào để xử lý?

## Kết luận

Đăng ký dịch vụ hiệu quả cần phục vụ **cả tạo mới lẫn tiếp nhận service có sẵn**. Với service mới, IDP đưa template, provisioning, CI/CD và catalog vào golden path nhất quán. Với service hiện hữu, onboarding giúp chuẩn hóa identity, owner và liên kết trong khi vẫn tôn trọng hệ thống đang vận hành.

Software catalog trở thành lớp tri thức nối **template, self-service API, guardrail, triển khai và vận hành nền tảng**. Kết quả đáng giá nhất là developer có thể tự hoàn thành công việc, tìm đúng người và tài liệu, đồng thời thông tin service tiếp tục chính xác theo thời gian.
