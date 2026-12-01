# Vai trò của software catalog trong tìm kiếm và hiểu hệ thống

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích software catalog là gì và vì sao nó là thành phần nền tảng của **Internal Developer Platform (IDP)**.
2. Dùng catalog để trả lời ba nhóm câu hỏi: **tìm ở đâu**, **hệ thống hoạt động như thế nào** và **cần liên hệ hoặc thực hiện hành động gì**.
3. Phân biệt software catalog với service registry, CMDB, kho mã nguồn và cổng tài liệu.
4. Xác định các loại thực thể, quan hệ và metadata cần thiết để một catalog hữu ích, đáng tin cậy.
5. Mô tả cách đưa catalog vào quy trình phát triển, vận hành và đo lường trải nghiệm nhà phát triển.

## 1. Vấn đề: hệ thống có nhiều dịch vụ nhưng thiếu bản đồ chung

Một tổ chức có hàng trăm repository, workload Kubernetes, API, cơ sở dữ liệu, pipeline và dashboard. Dữ liệu về chúng thường nằm rải rác ở Git, wiki, hệ thống CI/CD, công cụ giám sát, hạ tầng đám mây và trong trí nhớ của các nhóm.

Khi tiếp nhận một yêu cầu, lập trình viên thường phải tự tìm câu trả lời:

- Dịch vụ nào xử lý chức năng này? Tên repository có giống tên dịch vụ đang chạy không?
- Ai sở hữu dịch vụ? Tìm ai khi có sự cố hoặc cần thay đổi hợp đồng API?
- Dịch vụ thuộc hệ thống nghiệp vụ nào, phụ thuộc vào API hoặc tài nguyên nào?
- Tài liệu kiến trúc, runbook, dashboard, pipeline triển khai nằm ở đâu?
- Dịch vụ đang trong giai đoạn thử nghiệm, production hay đã ngừng sử dụng?

Nếu mỗi câu hỏi dẫn đến một lần hỏi đồng nghiệp, tra nhiều công cụ hoặc đọc mã nguồn từ đầu, chi phí hiểu hệ thống tăng theo số lượng dịch vụ và số lượng nhóm. Điều này đặc biệt rõ khi onboarding, xử lý sự cố, thay đổi hệ thống hoặc chuyển giao trách nhiệm.

**Software catalog** giải quyết vấn đề bằng cách cung cấp **một điểm tra cứu thống nhất về các thành phần phần mềm, metadata và mối quan hệ giữa chúng**. Catalog giúp con người và công cụ tìm đúng thực thể, hiểu ngữ cảnh và đi tới công cụ hành động tương ứng.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, catalog là một phần của tư duy **thiết kế IDP như sản phẩm nội bộ**: lập trình viên cần tự tìm hiểu dịch vụ, tự tạo dịch vụ mới, yêu cầu tài nguyên và triển khai theo các lộ trình chuẩn với chính sách bảo vệ rõ ràng. Catalog là nền tảng thông tin để những khả năng self-service đó dễ tìm, dễ dùng và an toàn hơn.

## 2. Software catalog là gì?

Software catalog là **danh mục có cấu trúc** của các thực thể phần mềm mà tổ chức cần quản lý và khám phá. Mỗi thực thể có danh tính ổn định, loại, mô tả, chủ sở hữu, trạng thái vòng đời, liên kết vận hành và quan hệ với các thực thể khác.

Không nên hiểu catalog chỉ là một danh sách tên service. Một bản ghi có giá trị phải đặt service vào bối cảnh: nó phục vụ hệ thống nào, cung cấp API nào, sử dụng tài nguyên nào, ai chịu trách nhiệm và tìm bằng chứng ở đâu.

| Khái niệm | Trả lời câu hỏi nào? | Vai trò điển hình |
|---|---|---|
| **Software catalog** | Có những thành phần nào, ai sở hữu, chúng liên quan nhau ra sao? | Tra cứu thực thể, liên kết và ngữ cảnh kỹ thuật |
| **Service registry / service discovery** | Instance/endpoint nào hiện có để ứng dụng gọi tới? | Khám phá địa chỉ dịch vụ khi chạy; thường cập nhật theo runtime |
| **CMDB / asset inventory** | Có những tài sản hoặc configuration item nào, quan hệ quản lý ra sao? | Kiểm kê, kiểm soát thay đổi, phục vụ IT operations |
| **Kho mã nguồn (Git)** | Mã nguồn và lịch sử thay đổi ở đâu? | Nguồn mã, phiên bản, review; không tự diễn đạt toàn bộ topology |
| **Cổng tài liệu (wiki/docs)** | Quy trình, thiết kế, hướng dẫn được viết ở đâu? | Nội dung giải thích; thường thiếu mô hình thực thể và quan hệ chuẩn hóa |

Các hệ thống này **bổ sung** cho nhau. Catalog thường hiển thị liên kết tới Git, dashboard, CMDB, tài liệu, pipeline và công cụ runtime; nó không cần sao chép toàn bộ dữ liệu từ các nguồn đó.

### Software catalog và service catalog trong IDP

Hai thuật ngữ đôi khi được dùng gần nghĩa, nhưng có thể có trọng tâm khác nhau:

- **Software catalog** lập bản đồ những thứ tổ chức đang xây dựng và vận hành: component, API, system, resource, team, dependency.
- **Service catalog của nền tảng** mô tả những khả năng nền tảng cung cấp cho người dùng: tạo service từ template, cấp database, tạo môi trường, yêu cầu quyền truy cập, cấu hình pipeline.

Trong một IDP hoàn chỉnh, người dùng có thể **tìm một service đã tồn tại** trong software catalog, hoặc **chọn một khả năng self-service** để tạo service mới. Service mới sau khi được tạo nên được đăng ký vào software catalog bằng luồng tự động.

## 3. Ba giá trị chính: tìm kiếm, hiểu hệ thống, thực hiện hành động

| Nhu cầu | Câu hỏi của người dùng | Catalog cần cung cấp |
|---|---|---|
| **Tìm kiếm (discoverability)** | “Service nào xử lý đơn hàng?” | Tên, mô tả, từ khóa, miền nghiệp vụ, bộ lọc, API cung cấp |
| **Hiểu hệ thống (comprehension)** | “Service này là gì, phụ thuộc vào đâu, có ảnh hưởng tới ai?” | System, owner, vòng đời, dependency, sơ đồ quan hệ, docs, runbook |
| **Định hướng hành động (navigation)** | “Tôi triển khai, kiểm tra lỗi hoặc yêu cầu thay đổi ở đâu?” | Liên kết đến repository, CI/CD, dashboard, runbook, API spec, workflow IDP |

### 3.1. Tìm kiếm: từ tên kỹ thuật tới mục đích nghiệp vụ

Một developer mới có thể biết thuật ngữ nghiệp vụ “checkout” nhưng không biết repository có tên “order-command-svc”. Catalog tốt cho phép tìm theo **mô tả, tên gần đúng, tag, hệ thống nghiệp vụ, team sở hữu hoặc API**. Trải nghiệm tìm kiếm thường gồm:

- Kết quả theo tên và mô tả; hỗ trợ từ khóa liên quan, bí danh hoặc thuật ngữ nghiệp vụ nếu có cấu hình.
- Bộ lọc theo loại thực thể, team, domain/system, vòng đời, môi trường hoặc công nghệ.
- Kết quả có ngữ cảnh ngắn: thực thể làm gì, do ai sở hữu, đang ở vòng đời nào.
- Trang chi tiết có đường dẫn rõ ràng tới tài liệu và công cụ liên quan.

Ví dụ, truy vấn “thanh toán” có thể dẫn tới system thương mại, API checkout, service xử lý giao dịch và nhóm phụ trách. Khả năng tìm kiếm phụ thuộc mạnh vào **chất lượng mô tả và quy ước metadata**, không chỉ vào bộ máy search.

### 3.2. Hiểu hệ thống: chuyển danh sách thành bản đồ quan hệ

Một catalog cần biểu diễn hệ thống thành **đồ thị thực thể**: một system chứa nhiều component, component cung cấp/tiêu thụ API, phụ thuộc vào component hoặc resource khác, và được một nhóm sở hữu.

~~~mermaid
flowchart LR
    D[Developer] -->|Tìm kiếm| C[Software catalog]
    C --> S[System: Commerce]
    S --> A[Component: checkout-api]
    A -->|dependsOn| P[Component: pricing-api]
    A -->|dependsOn| R[Resource: orders-db]
    A -->|providesApi| API[API: checkout]
    A -->|ownedBy| T[Team: checkout-team]
    A -->|liên kết| O[Docs / Runbook / CI-CD / Dashboard]
~~~

Sơ đồ là ví dụ đơn giản hóa. Trong thực tế, quan hệ có thể được khai báo từ metadata, suy ra từ nguồn tích hợp hoặc tổng hợp từ nhiều nguồn. Chúng cần được kiểm chứng, nhất là khi dùng cho phân tích tác động.

**Tình huống vận hành:** dashboard báo tỷ lệ lỗi HTTP 5xx tăng ở checkout-api. Từ trang component trong catalog, người trực ca có thể:

1. Xác định nhóm sở hữu và kênh liên lạc trực ca.
2. Mở runbook, dashboard và log đã gắn với component.
3. Xem các dependency như pricing-api và orders-db để khoanh vùng nguyên nhân.
4. Tìm API do component cung cấp và những consumer đã được ghi nhận nhằm ước lượng phạm vi ảnh hưởng.
5. Mở repository và pipeline liên quan để xem thay đổi gần đây hoặc thực hiện rollback theo quy trình được cấp quyền.

Catalog giúp rút ngắn thời gian **định vị thông tin và người chịu trách nhiệm**. Nó không tự bảo đảm rằng mọi dependency đã được khai báo hoặc mọi liên kết đều còn đúng.

### 3.3. Định hướng hành động: điểm vào của trải nghiệm IDP

Từ một trang service, developer có thể chuyển tới:

- **Tạo mới:** template chuẩn đã được nền tảng duyệt (golden path), tự tạo repository, CI/CD và catalog descriptor.
- **Thay đổi:** pull request, tài liệu hợp đồng API, quy trình review, hướng dẫn migration.
- **Triển khai:** pipeline hoặc workflow triển khai tương ứng môi trường; kiểm tra chính sách và quyền truy cập.
- **Vận hành:** logs, traces, metrics, alert, SLO, runbook, kênh hỗ trợ.
- **Cấp tài nguyên:** workflow yêu cầu database, queue, secret hoặc môi trường theo guardrail của nền tảng.

Catalog **chỉ là điểm định hướng và nguồn ngữ cảnh**; việc cấp quyền hay thực thi deploy vẫn phải do hệ thống identity, policy và workflow có thẩm quyền kiểm soát. Việc nhìn thấy một nút hành động không mặc nhiên cấp phép thực hiện nút đó.

## 4. Mô hình dữ liệu làm nên giá trị của catalog

Mô hình có thể khác nhau giữa các sản phẩm. Ví dụ, Backstage mô tả các entity như Component, API, Resource, System, Domain, Group và User. Giá trị cốt lõi nằm ở việc **mỗi entity có định danh rõ và quan hệ có ngữ nghĩa**, không phụ thuộc tên công cụ.

| Thực thể | Ý nghĩa | Ví dụ |
|---|---|---|
| **Component** | Đơn vị phần mềm phát triển/triển khai độc lập hoặc có trách nhiệm kỹ thuật riêng | checkout-api, pricing-worker |
| **API** | Hợp đồng giao tiếp được cung cấp hoặc tiêu thụ | checkout-public-api |
| **Resource** | Tài nguyên hạ tầng được phần mềm dùng | orders-db, payment-queue |
| **System** | Tập hợp component/resource tạo thành một khả năng lớn | commerce |
| **Domain** | Phạm vi nghiệp vụ hoặc kỹ thuật bao gồm nhiều system | retail |
| **Group / User** | Nhóm hoặc cá nhân được gắn vai trò sở hữu | checkout-team |
| **Template** | Khuôn tạo thành phần mới qua self-service | nodejs-service-template |

Các quan hệ thường gặp:

- **partOf / hasPart:** component thuộc system nào.
- **ownedBy / ownerOf:** ai có trách nhiệm duy trì metadata, hỗ trợ thay đổi và xử lý sự cố.
- **providesApi / apiProvidedBy; consumesApi / apiConsumedBy:** ranh giới hợp đồng giữa các hệ thống.
- **dependsOn / dependencyOf:** component phụ thuộc vào component hoặc resource nào.

Nên phân biệt **owner** với “người commit gần nhất”. Owner là đầu mối chịu trách nhiệm được tổ chức xác nhận, lý tưởng là một nhóm ổn định. Ngoài owner, tổ chức có thể duy trì các vai trò khác như reviewer bảo mật, on-call hoặc business contact.

### Bộ metadata tối thiểu cho một component

| Trường | Vì sao cần? | Quy tắc chất lượng đề xuất |
|---|---|---|
| ID ổn định, loại, namespace | Tránh nhầm hai thực thể cùng tên | Duy nhất theo loại/namespace; chuẩn hóa chữ và ký tự |
| Tên hiển thị, mô tả, từ khóa | Giúp tìm theo mục đích chứ không chỉ theo mã | Mô tả rõ component phục vụ việc gì |
| Owner | Người dùng biết hỏi ai | Tham chiếu đến nhóm có thật; không để owner “unknown” lâu dài |
| System/domain | Đặt component vào ngữ cảnh | Tham chiếu đúng system; có quy tắc khi chưa phân loại |
| Lifecycle | Phân biệt experimental, production, deprecated | Giá trị có bộ từ vựng thống nhất |
| Repository và tài liệu | Điều hướng tới bằng chứng, hướng dẫn | URL hợp lệ, được kiểm tra định kỳ |
| Runbook, dashboard, pipeline | Hỗ trợ xử lý sự cố và triển khai | Bắt buộc theo mức độ quan trọng, ví dụ service production |
| API và dependency | Hiểu quan hệ, phân tích tác động | Quan hệ có nguồn gốc và được cập nhật |
| Thời điểm/nguồn đồng bộ | Đánh giá độ tin cậy | Hiển thị nguồn và độ mới phù hợp với từng trường |

Không phải mọi tổ chức đều cần tất cả metadata ngay từ đầu. Nên bắt đầu với **ít trường nhưng chính xác và được sử dụng thật**, rồi thêm các trường theo câu hỏi thực tế của người dùng.

## 5. Ví dụ khai báo thực thể theo mô hình Backstage

Ví dụ dưới đây minh họa cách một catalog có thể mô hình hóa một system, một component và API mà component cung cấp. Đây là dữ liệu mẫu; tên nhóm, link và dependency phải được thay bằng dữ liệu thực khi áp dụng.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: Hệ thống phục vụ hành trình đặt hàng
spec:
  owner: group:default/commerce-team
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Xác thực giỏ hàng và tạo đơn đặt hàng
  tags: [checkout, commerce]
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/runbooks/checkout-api
      title: Runbook checkout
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
  description: Hợp đồng API công khai cho checkout
spec:
  type: openapi
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  definition:
    $text: https://example.org/openapi/checkout.yaml
~~~

Khi ingest các khai báo tương thích, catalog có thể dựng các trang thực thể và quan hệ:

- Component **checkout-api** thuộc system **commerce**, có owner là **checkout-team**.
- Component cung cấp **checkout-public-api** và khai báo phụ thuộc vào **pricing-api** cùng **orders-db**.
- Người dùng có thể mở runbook, tìm mã nguồn hoặc theo quan hệ để khám phá các thực thể khác.

Trong cú pháp tham chiếu thực thể kiểu Backstage, một ref có thể gồm **kind:namespace/name**. Các giá trị rút gọn như **commerce** hoặc **checkout-public-api** được giải quyết theo quy tắc mặc định của trường tương ứng. Những thực thể được tham chiếu (group, pricing-api, orders-db, v.v.) cần được đăng ký hoặc được nguồn tích hợp tạo ra thì trang liên kết mới đầy đủ.

**Lưu ý:** Việc khai báo một dependency trong YAML chỉ thể hiện điều người duy trì khai báo. Nó không thay thế kiểm chứng bằng telemetry, discovery thực tế hoặc phân tích luồng gọi. Một dependency không xuất hiện trong catalog chưa có nghĩa là nó không tồn tại.

### Metadata đến từ đâu?

Có hai cách thường được kết hợp:

**Khai báo cùng mã nguồn (catalog-as-code).** File descriptor nằm trong repository, thay đổi qua pull request, được review cùng với thay đổi service. Cách này phù hợp với owner, mô tả, tài liệu và quan hệ do nhóm phát triển hiểu rõ.

**Đồng bộ tự động (discovery / ingestion).** Bộ tích hợp đọc thông tin từ Git, Kubernetes, cloud, IaC, CI/CD, API registry hoặc monitoring rồi ánh xạ thành entity và metadata. Cách này phù hợp với thông tin được công cụ khác quản lý và thay đổi thường xuyên.

Trong cả hai trường hợp cần quyết định **nguồn nào có thẩm quyền cho từng trường**. Ví dụ, owner có thể được khai báo và duyệt trong Git; trạng thái workload được lấy từ Kubernetes; thông tin lịch trực ca được lấy từ hệ thống on-call. Nếu hai nguồn mâu thuẫn, quy tắc ưu tiên cần rõ ràng, có thể truy vết và hiển thị thời điểm cập nhật.

## 6. Từ dữ liệu thô tới trải nghiệm tìm kiếm đáng tin

Một catalog vận hành tốt thường có luồng:

~~~mermaid
flowchart LR
    A[Git / IaC / Cloud / K8s / CI-CD] --> B[Ingest & đồng bộ]
    B --> C[Chuẩn hóa định danh & metadata]
    C --> D[Kiểm tra schema / owner / liên kết]
    D --> E[Đồ thị entity và chỉ mục tìm kiếm]
    E --> F[Trang catalog / API]
    F --> G[Developer / SRE / Template / Workflow]
    G -. Phản hồi dữ liệu sai .-> C
~~~

### 6.1. Chuẩn hóa danh tính

Đặt quy ước tên cho component, system, namespace và team. Liên kết nhiều alias về cùng một thực thể khi cần. Không đồng nhất repository, workload và component một cách máy móc: một repo có thể chứa nhiều service; một service có thể có nhiều deployment hoặc nhiều repo.

### 6.2. Kiểm tra chất lượng tại nguồn

Có thể kiểm tra descriptor trong CI: đúng schema, owner tồn tại, system hợp lệ, URL đúng định dạng, lifecycle nằm trong tập giá trị cho phép. Với service production, có thể áp dụng quy tắc yêu cầu runbook và dashboard. Nên phân biệt **lỗi chặn đăng ký** với **cảnh báo chất lượng** để quá trình áp dụng không bị bế tắc.

### 6.3. Tìm kiếm có ngữ cảnh

Chỉ mục nên bao phủ tên, mô tả, tag, alias và quan hệ đã được phép hiển thị. Xếp hạng có thể ưu tiên khớp tên chính xác, sau đó tới mô tả và tag. Bộ lọc giúp người dùng thu hẹp kết quả theo team, system hoặc lifecycle. Trên trang kết quả, hiển thị ngắn gọn owner, mô tả và trạng thái là cách giảm số lần nhấp vô ích.

### 6.4. Làm mới và xử lý thực thể biến mất

Theo dõi thời điểm đồng bộ, lỗi ingestion và đường dẫn hỏng. Khi repository bị xóa hoặc workload biến mất, không nên xóa entity ngay nếu điều đó làm mất lịch sử ownership, tài liệu và quan hệ. Có thể dùng trạng thái deprecated/archived, thời gian chờ hoặc quy trình xác nhận trước khi retire thực thể.

### 6.5. Quyền truy cập

Catalog có thể chứa metadata nhạy cảm về kiến trúc, vị trí tài nguyên và đường dẫn vận hành. Cần áp dụng quyền đọc theo vai trò và phân loại dữ liệu, đồng thời giữ bí mật, khóa API, mật khẩu và token ở hệ thống quản lý secret chuyên dụng. Kết quả tìm kiếm, API catalog và plugin tích hợp phải tuân theo cùng chính sách hiển thị. Các hành động tạo tài nguyên hoặc triển khai phải được kiểm tra quyền riêng ở hệ thống thực thi.

## 7. Catalog trong hành trình của developer

Hãy xét một developer được giao thêm chức năng khuyến mãi cho checkout:

| Bước | Tương tác với catalog | Giá trị |
|---|---|---|
| 1. Khám phá | Tìm “checkout”, lọc theo system commerce | Không cần biết tên repository trước |
| 2. Xác định đầu mối | Xem owner và nhóm phụ trách | Hỏi đúng người khi cần làm rõ |
| 3. Hiểu ranh giới | Xem API, pricing-api, orders-db và tài liệu kiến trúc | Biết nơi cần sửa và ảnh hưởng có thể có |
| 4. Thực hiện | Mở repository, tài liệu contributor và pipeline phù hợp | Giảm thời gian chuyển qua nhiều hệ thống |
| 5. Vận hành | Mở SLO, dashboard, runbook khi kiểm thử và triển khai | Có ngữ cảnh để đánh giá thay đổi |
| 6. Duy trì tri thức | Cập nhật metadata/API/dependency qua PR hoặc integration | Người đến sau tiếp cận thông tin mới |

Khi developer cần **tạo một service hoàn toàn mới**, hành trình có thể bắt đầu từ template chuẩn của IDP. Quy trình scaffold tạo repository, pipeline, policy mặc định và catalog descriptor. Sau đó entity được ingest và xuất hiện trong tìm kiếm. Nhờ vậy catalog trở thành một phần của **vòng đời service**, không chỉ là công việc nhập liệu thủ công sau khi triển khai.

Một trải nghiệm tốt cần cho phép developer phát hiện metadata sai, biết ai có quyền sửa và có lối đi ngắn để đóng góp bản sửa. Nếu họ gặp thông tin lỗi thời nhưng không biết cách sửa, độ tin cậy của catalog sẽ nhanh chóng giảm.

## 8. Những sai lầm thường gặp và cách xử lý

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ liệt kê tên service | Tìm được tên nhưng không hiểu hệ thống | Bổ sung owner, mô tả, system, lifecycle và liên kết |
| Nhập liệu một lần rồi bỏ mặc | Owner, URL, dependency nhanh chóng lỗi thời | Catalog-as-code, ingestion định kỳ, cảnh báo dữ liệu cũ |
| Mỗi hệ thống đặt tên một kiểu | Trùng entity, tìm kiếm khó, quan hệ đứt | Quy tắc identity và canonical reference |
| Cố gắng bao phủ mọi thứ ngay từ đầu | Metadata nhiều nhưng thiếu chính xác | Bắt đầu từ service quan trọng và câu hỏi cần trả lời |
| Xem quan hệ khai báo như topology thời gian thực | Phân tích tác động có thể thiếu chính xác | Hiển thị provenance và đối chiếu với telemetry |
| Không có owner cho chính catalog | Không ai chịu trách nhiệm về chất lượng và tích hợp | Giao product owner/platform team, quy định hỗ trợ và SLA |
| Dùng quyền xem catalog làm quyền thao tác production | Có nguy cơ vượt quyền | Tách policy đọc metadata và policy thực thi hành động |
| Đo số entity mà bỏ qua trải nghiệm | Catalog lớn nhưng developer vẫn không tìm được gì | Đo thành công tác vụ, thời gian tìm owner, liên kết hữu ích |

## 9. Đo hiệu quả dưới góc nhìn sản phẩm IDP

Vì IDP là **sản phẩm nội bộ**, chỉ số cần phản ánh khả năng giải quyết công việc của developer. Một số thước đo hữu ích:

| Chỉ số | Cách định nghĩa thực tế | Ý nghĩa |
|---|---|---|
| **Độ bao phủ catalog** | Số service đang hoạt động trong phạm vi đã đăng ký / tổng số service đang hoạt động đã xác định từ inventory gốc | Catalog đã phản ánh bao nhiêu hệ thống thực tế? |
| **Độ đầy đủ metadata** | Tỷ lệ entity có owner, mô tả, lifecycle và liên kết bắt buộc theo loại | Người dùng có đủ thông tin để hiểu và hành động? |
| **Độ mới của dữ liệu** | Tỷ lệ entity được xác minh/đồng bộ trong khoảng thời gian quy định theo loại nguồn | Mức đáng tin của thông tin |
| **Thời gian tìm owner** | Trung vị thời gian từ lúc bắt đầu tìm đến khi xác định được nhóm chịu trách nhiệm | Hiệu quả tình huống onboarding/sự cố |
| **Tỷ lệ hoàn thành tìm kiếm** | Tỷ lệ phiên tìm kiếm dẫn tới thực thể hoặc hành động có ích, đo qua tác vụ và phản hồi người dùng | Chất lượng tìm kiếm thực tế |
| **Liên kết lỗi và ref không giải quyết được** | Tỷ lệ URL hỏng hoặc reference không tìm thấy đích | Mức toàn vẹn của catalog |
| **Mức sử dụng và hài lòng** | Người dùng hoạt động, phản hồi của developer, khảo sát theo tác vụ | Catalog có giúp ích cho người dùng hay không? |

**Ví dụ tính độ bao phủ:** nếu inventory độc lập xác định 120 service production đang hoạt động và catalog có 102 service tương ứng, độ bao phủ là **102 / 120 = 85%**. Mẫu số phải có quy tắc rõ: định nghĩa thế nào là “service đang hoạt động”, có tính job/batch, shared library hoặc môi trường thử nghiệm hay không. Nếu chỉ lấy mẫu số từ chính catalog, tỷ lệ có thể đẹp nhưng vô nghĩa.

Không nên dùng số lượt xem trang hay số entity làm KPI duy nhất. Nhiều lượt xem có thể là dấu hiệu người dùng phải tìm lại nhiều lần. Kết hợp telemetry sản phẩm với khảo sát ngắn theo tác vụ, chẳng hạn: “Bạn đã xác định đúng owner chưa?” hoặc “Thông tin dependency có giúp giải quyết yêu cầu không?”.

## 10. Lộ trình triển khai vừa đủ trong một tổ chức

Một cách tiếp cận thực dụng:

1. **Chọn nhóm người dùng và tình huống ưu tiên.** Ví dụ: developer mới tìm service và SRE tìm owner khi có sự cố.
2. **Xác lập mô hình dữ liệu cốt lõi.** Bắt đầu từ Component, System, Group, API và Resource; quy định identity, owner và lifecycle.
3. **Chọn nguồn và trách nhiệm quản trị từng trường.** Ưu tiên dữ liệu có sẵn từ SCM, CI/CD hoặc nền tảng hạ tầng; dùng khai báo trong repo cho dữ liệu do team sở hữu.
4. **Triển khai pilot trên một vài system có nhu cầu cao.** Kiểm tra tìm kiếm, navigation, quyền truy cập, metadata và phản hồi người dùng trong tình huống thật.
5. **Tích hợp golden path.** Service mới từ template tự có descriptor, owner, liên kết pipeline và tài liệu mặc định; quy trình CI kiểm tra hợp lệ.
6. **Đo chất lượng và mở rộng.** Theo dõi coverage, thời gian tìm owner, lỗi ingestion, ref hỏng và mức hoàn thành tác vụ trước khi mở rộng toàn tổ chức.

Đội platform cần có người chịu trách nhiệm sản phẩm catalog: nghiên cứu nhu cầu, thiết kế quy ước, vận hành pipeline dữ liệu, hỗ trợ nhóm phát triển và quyết định trade-off giữa chất lượng, chi phí duy trì và mức độ tự động hóa.

## 11. Bài tập thực hành

**Bối cảnh:** Tổ chức có ba component: web-checkout, checkout-api và pricing-api; một resource orders-db; hai nhóm web-team và commerce-team. Người mới chỉ biết từ khóa “đặt hàng”.

**Yêu cầu:**

1. Đề xuất metadata tối thiểu để developer tìm đúng checkout-api qua từ khóa nghiệp vụ.
2. Vẽ hoặc liệt kê các quan hệ để thể hiện web-checkout sử dụng API của checkout-api; checkout-api phụ thuộc pricing-api và orders-db.
3. Xác định những liên kết cần có để người trực ca xử lý lỗi 5xx của checkout-api.
4. Nêu cách kiểm tra metadata không bị lỗi thời sau khi checkout-api đổi nhóm sở hữu.
5. Chọn hai chỉ số giúp xác minh catalog thực sự giảm công sức tìm kiếm.

**Gợi ý lời giải:** Mô tả checkout-api có từ “đặt hàng” và “checkout”, gắn system commerce, owner commerce-team, lifecycle và link repo/docs. Khai báo API do checkout-api cung cấp và web-checkout tiêu thụ; dùng quan hệ dependsOn cho pricing-api và orders-db. Trang service nên có dashboard, log, runbook, on-call và pipeline. Owner nên có nguồn chuẩn, kiểm tra CI hoặc đồng bộ tổ chức; đo thời gian tìm owner cùng tỷ lệ hoàn thành tác vụ tìm kiếm.

## 12. Câu hỏi tự kiểm tra

1. Vì sao một danh sách repository có thể chưa đủ để gọi là software catalog hữu ích?
2. Phân biệt một dependency được khai báo trong catalog với một kết nối thực tế quan sát từ telemetry.
3. Nếu owner trong Git khác owner trong hệ thống on-call, catalog cần có cơ chế gì để xử lý?
4. Tại sao hành động “Deploy” hiển thị trong IDP vẫn phải kiểm tra quyền ở hệ thống CI/CD hoặc deployment?
5. Nếu độ bao phủ catalog đạt 100% nhưng developer vẫn mất nhiều thời gian tìm service, bạn nên kiểm tra những yếu tố nào?

## Kết luận

Software catalog giúp biến tập hợp service, API, tài nguyên và nhóm vốn phân tán thành một **bản đồ có thể tìm kiếm, có người chịu trách nhiệm và có liên kết hành động**. Giá trị lớn nhất không nằm ở số bản ghi, mà ở khả năng giúp developer tìm đúng thành phần, hiểu quan hệ hệ thống và tiếp tục công việc một cách thuận tiện.

Trong Internal Developer Platform, catalog là lớp tri thức liên kết **service catalog, template, self-service API, policy và vận hành nền tảng**. Để giữ giá trị lâu dài, tổ chức phải xem metadata là dữ liệu sản phẩm có owner, nguồn chuẩn, vòng đời cập nhật và chỉ số trải nghiệm người dùng rõ ràng.
