# Bản đồ khái niệm: người dùng, khả năng nền tảng, dịch vụ, môi trường và quy trình

## 1. Vì sao cần một bản đồ khái niệm?

Internal Developer Platform (IDP) tập hợp nhiều năng lực kỹ thuật và quy trình để lập trình viên có thể tạo, triển khai và vận hành phần mềm theo cách nhất quán. Khi nhìn vào một IDP, ta thường gặp các thuật ngữ như người dùng, service catalog, template, API tự phục vụ, dịch vụ, môi trường, pipeline, policy và workflow. Nếu không xác định rõ vai trò của từng khái niệm và mối quan hệ giữa chúng, rất dễ nhầm một công cụ riêng lẻ với toàn bộ sản phẩm nền tảng.

**Bản đồ khái niệm** mô tả những đối tượng chính trong IDP, trách nhiệm của chúng và cách chúng liên kết để hoàn thành công việc. Bản đồ này giúp đội nền tảng thiết kế kiến trúc, tổ chức catalog, xác định quyền sở hữu và giải thích trải nghiệm cho các nhóm phát triển.

Trong phạm vi module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP được xem như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, yêu cầu tài nguyên và triển khai qua các lộ trình chuẩn. Vì vậy, bản đồ cần nối được hai góc nhìn: năng lực mà nền tảng cung cấp và công việc mà người dùng muốn hoàn thành.

## 2. Năm khái niệm trung tâm

### 2.1. Người dùng (users)

Người dùng là cá nhân hoặc nhóm tương tác với IDP để hoàn thành một nhiệm vụ phát triển và vận hành. Các vai trò thường gặp gồm:

| Vai trò | Nhu cầu chính | Trách nhiệm tiêu biểu |
|---|---|---|
| Lập trình viên (developer) | Tạo dự án, dùng tài nguyên, build và triển khai phần mềm | Phát triển mã nguồn, cấu hình dịch vụ, xử lý lỗi ứng dụng |
| Chủ sở hữu dịch vụ (service owner) | Quản lý vòng đời và chất lượng của một dịch vụ | Chịu trách nhiệm về vận hành, độ tin cậy, chi phí và cập nhật |
| Đội nền tảng (platform team) | Cung cấp năng lực dùng chung và trải nghiệm tự phục vụ | Xây dựng, bảo vệ, duy trì và cải tiến IDP |
| Đội vận hành hoặc SRE | Duy trì độ tin cậy và hỗ trợ xử lý sự cố | Xây tiêu chuẩn vận hành, phối hợp ứng cứu và cải thiện độ tin cậy |
| Đội bảo mật hoặc quản trị | Đảm bảo việc sử dụng nền tảng tuân thủ yêu cầu | Xác định chính sách, quyền, quy trình phê duyệt và kiểm soát |

Một người có thể đảm nhiệm nhiều vai trò. Ví dụ, lập trình viên của một nhóm nhỏ cũng có thể là service owner. IDP cần nhận biết danh tính, nhóm và quyền của người đang thực hiện hành động để chỉ cung cấp những thao tác phù hợp.

Người dùng không nhất thiết phải truy cập trực tiếp mọi hệ thống nền. Họ có thể dùng portal, CLI, API hoặc giao diện của công cụ quản lý mã nguồn; IDP điều phối các hệ thống phía sau theo quyền đã được xác thực.

### 2.2. Khả năng nền tảng (platform capabilities)

Khả năng nền tảng là những chức năng dùng chung mà IDP cung cấp để nhiều nhóm có thể tái sử dụng. Một capability giải quyết một loại nhu cầu kỹ thuật hoặc quản trị, chẳng hạn tìm dịch vụ, sinh repository, cấp database hoặc áp dụng policy.

Các nhóm capability phổ biến gồm:

| Nhóm khả năng | Chức năng | Ví dụ đầu ra hoặc kết quả |
|---|---|---|
| Khám phá và danh mục | Công bố dịch vụ, template, tài liệu và owner | Người dùng tìm được lộ trình phù hợp |
| Khởi tạo dự án | Thu thập đầu vào và sinh cấu trúc dự án | Repository có mã nguồn và cấu hình ban đầu |
| Self-service API | Nhận yêu cầu có cấu trúc và trả trạng thái | Yêu cầu tạo database hoặc namespace |
| Điều phối workflow | Kết nối nhiều bước và hệ thống theo thứ tự | Một yêu cầu tạo dịch vụ được thực thi xuyên suốt |
| Provisioning | Tạo và cấu hình tài nguyên hạ tầng | Compute, database, queue, bucket hoặc network |
| CI/CD và artifact | Build, kiểm thử, đóng gói và phát hành | Artifact có phiên bản và kết quả kiểm tra |
| Identity và access | Xác thực, phân quyền và kiểm tra quyền truy cập | Hành động được thực hiện trong phạm vi cho phép |
| Policy và guardrails | Kiểm tra quy định và giới hạn sử dụng | Cấu hình đạt chuẩn hoặc lý do bị từ chối |
| Secrets và cấu hình | Cấp cấu hình theo môi trường và quản lý bí mật | Dịch vụ nhận được cấu hình với quyền tối thiểu |
| Observability | Thu thập và trình bày log, metric, trace, cảnh báo | Người sở hữu có thể theo dõi và chẩn đoán dịch vụ |
| Tài liệu và hỗ trợ | Hướng dẫn, runbook và kênh hỗ trợ | Người dùng biết cách tiếp tục hoặc xử lý lỗi |
| Đo lường trải nghiệm | Thu thập dữ liệu sử dụng và phản hồi | Đội nền tảng biết điểm nghẽn cần cải thiện |

Capability là năng lực có thể được nhiều lộ trình sử dụng. Chẳng hạn, provisioning database có thể phục vụ lộ trình tạo dịch vụ HTTP, lộ trình tạo worker và quy trình mở rộng một dịch vụ hiện có. Một capability không nhất thiết tương ứng với một sản phẩm hoặc máy chủ riêng; nó có thể được thực hiện bằng một API, một workflow hoặc sự kết hợp của nhiều hệ thống.

### 2.3. Dịch vụ (services)

Trong IDP, từ *service* có thể chỉ hai đối tượng khác nhau. Cần phân biệt chúng trong mô hình và tài liệu:

- **Dịch vụ sản phẩm (application service):** phần mềm do một nhóm phát triển sở hữu để cung cấp chức năng cho người dùng hoặc hệ thống khác. Ví dụ: dịch vụ quản lý đơn hàng, API thanh toán hoặc worker xử lý sự kiện.
- **Dịch vụ nền tảng (platform service):** năng lực dùng chung mà đội nền tảng cung cấp cho các nhóm phát triển. Ví dụ: dịch vụ quản lý secrets, hệ thống CI/CD, registry artifact hoặc database-as-a-service.

Service catalog có thể mô tả cả hai loại, nhưng cần thể hiện rõ loại đối tượng, owner, trạng thái, quan hệ phụ thuộc và cách sử dụng. Một application service thường được ghi nhận với các metadata như:

- Tên định danh và mô tả mục đích.
- Nhóm hoặc cá nhân sở hữu.
- Repository mã nguồn và tài liệu vận hành.
- Mức độ quan trọng và phân loại dữ liệu.
- Các API, tài nguyên và platform service mà nó phụ thuộc.
- Các môi trường đang triển khai và trạng thái vòng đời.
- Dashboard, cảnh báo, runbook và thông tin hỗ trợ.

Metadata giúp IDP liên kết mã nguồn với tài nguyên và trách nhiệm vận hành. Khi một cảnh báo phát sinh, người trực có thể tìm owner và runbook; khi một platform service cần bảo trì, đội nền tảng có thể xác định những application service đang phụ thuộc vào nó.

### 2.4. Môi trường (environments)

Môi trường là phạm vi triển khai có cấu hình, quyền truy cập và mục đích sử dụng xác định. Một vòng đời phổ biến có thể gồm local, development, test, staging và production. Tổ chức có thể dùng tên khác hoặc gộp một số môi trường tùy mô hình phát hành.

| Môi trường | Mục đích thường gặp | Đặc điểm cần kiểm soát |
|---|---|---|
| Local | Phát triển và thử nghiệm trên máy lập trình viên | Dễ dựng lại, dữ liệu mẫu, không chứa bí mật production |
| Development | Tích hợp thay đổi thường xuyên | Cấu hình linh hoạt, phản hồi nhanh, tài nguyên có giới hạn |
| Test | Kiểm tra chức năng và tích hợp | Dữ liệu kiểm thử, điều kiện đủ ổn định để tái hiện lỗi |
| Staging | Xác minh gần với điều kiện production | Cấu hình và quy trình phát hành tương đồng production |
| Production | Phục vụ người dùng và hệ thống thật | Quyền chặt chẽ, giám sát đầy đủ, backup và quy trình ứng cứu |

Một dịch vụ có thể có nhiều bản triển khai ở các môi trường khác nhau. Các bản triển khai thường dùng cùng một artifact đã được build, trong khi cấu hình, secrets, endpoint và quyền truy cập được cung cấp riêng cho từng môi trường.

Môi trường cần có ranh giới rõ về danh tính, mạng, dữ liệu và quyền. Ví dụ, tài khoản dịch vụ dùng trong development không nên mặc nhiên có quyền truy cập dữ liệu production. Quy trình promotion phải xác định artifact nào được chuyển tiếp, ai có quyền phê duyệt và những kiểm tra nào cần đạt trước khi phát hành.

### 2.5. Quy trình (workflows)

Workflow là chuỗi bước có thứ tự, điều kiện, trạng thái và kết quả để hoàn thành một nhiệm vụ. Workflow kết nối người dùng với các capability và hệ thống nền tảng. Nó có thể tự động hoàn toàn hoặc có bước cần người dùng xác nhận, phê duyệt.

Ví dụ, workflow tạo dịch vụ mới có thể gồm:

1. Người dùng chọn loại dịch vụ trong catalog.
2. IDP thu thập tên, owner, runtime, phân loại dữ liệu và nhu cầu tài nguyên.
3. Hệ thống xác thực danh tính, kiểm tra quyền và xác thực đầu vào.
4. Template engine sinh repository cùng cấu hình ban đầu.
5. Workflow gọi provisioning API để tạo tài nguyên cần thiết.
6. CI/CD build, kiểm thử và lưu artifact.
7. Policy engine kiểm tra các yêu cầu trước khi triển khai.
8. Pipeline triển khai artifact vào môi trường được phép.
9. Hệ thống đăng ký metadata, bật telemetry và trả liên kết vận hành cho owner.

Workflow cần có trạng thái dễ hiểu như pending, running, waiting for approval, succeeded hoặc failed. Với mỗi lỗi, người dùng cần biết bước nào thất bại, nguyên nhân có thể xác định và hành động tiếp theo. Những workflow có thể chạy lại cần được thiết kế để tránh tạo trùng tài nguyên hoặc thực hiện lặp một thao tác không an toàn.

## 3. Các mối quan hệ giữa năm khái niệm

Năm khái niệm không tồn tại độc lập. Người dùng khởi tạo workflow; workflow sử dụng các capability; capability thao tác với dịch vụ và tài nguyên; dịch vụ được triển khai vào môi trường; kết quả vận hành quay lại phục vụ người dùng và đội nền tảng.

```mermaid
flowchart TD
    U[Người dùng và vai trò] -->|khám phá, yêu cầu, theo dõi| I[IDP: portal, CLI, API]
    I -->|khởi chạy| W[Workflow]
    W -->|gọi và kết hợp| C[Khả năng nền tảng]
    C -->|sinh, cấu hình, cấp phát| S[Dịch vụ sản phẩm]
    C -->|cung cấp phụ thuộc| P[Dịch vụ nền tảng]
    S -->|được triển khai vào| E[Môi trường]
    P -->|phục vụ| S
    E -->|log, metric, trace, trạng thái| O[Quan sát và phản hồi]
    O -->|cải tiến lộ trình và capability| W
    O -->|thông tin vận hành| U
```

Có thể đọc sơ đồ theo các quan hệ chính sau:

- **Người dùng — IDP:** người dùng truy cập qua một hoặc nhiều giao diện, nhưng mọi hành động đều gắn với danh tính và quyền.
- **IDP — workflow:** giao diện nhận yêu cầu và khởi chạy quy trình tương ứng. Một yêu cầu của người dùng có thể kích hoạt nhiều workflow hoặc một workflow có thể được gọi từ nhiều giao diện.
- **Workflow — capability:** workflow điều phối các capability theo thứ tự và điều kiện. Một capability có thể được dùng lại trong nhiều workflow.
- **Capability — service:** capability tạo, cấu hình, kiểm tra hoặc cung cấp phụ thuộc cho dịch vụ. Dịch vụ có thể sử dụng nhiều capability trong suốt vòng đời.
- **Service — environment:** một dịch vụ có thể có nhiều bản triển khai ở các môi trường; mỗi môi trường chứa nhiều dịch vụ.
- **Service — platform service:** application service có thể phụ thuộc vào một hoặc nhiều platform service, chẳng hạn secrets, database, message broker hoặc observability.
- **Environment — observability — user:** dữ liệu vận hành cho biết dịch vụ hoạt động ra sao và giúp owner, đội vận hành, đội nền tảng cải thiện hệ thống.

Quan hệ giữa các đối tượng cần được ghi nhận bằng định danh ổn định và metadata có cấu trúc. Nếu catalog chỉ lưu tên hiển thị mà không lưu owner, môi trường, dependency và liên kết tài liệu, việc tự động hóa vận hành và xử lý sự cố sẽ khó tin cậy.

## 4. Ví dụ xuyên suốt: tạo một dịch vụ API

Giả sử nhóm Commerce cần tạo một dịch vụ API để tra cứu trạng thái đơn hàng. Nhóm sử dụng IDP để khởi tạo và đưa dịch vụ vào production.

**Bước 1 — Người dùng và quyền:** một lập trình viên thuộc nhóm Commerce đăng nhập vào portal. IDP nhận diện người dùng, nhóm và quyền tạo dịch vụ trong phạm vi dự án Commerce.

**Bước 2 — Khám phá và chọn dịch vụ:** lập trình viên tìm trong service catalog và chọn lộ trình API service. Mục catalog giải thích runtime được hỗ trợ, dữ liệu đầu vào, tài nguyên có thể yêu cầu, owner và các giới hạn.

**Bước 3 — Workflow khởi tạo:** người dùng nhập tên `order-status-api`, owner là nhóm Commerce, mức độ quan trọng, phân loại dữ liệu và nhu cầu database. Workflow xác thực tên, kiểm tra quyền và kiểm tra các trường bắt buộc.

**Bước 4 — Sử dụng capability:** template engine tạo repository; source control tạo project và cấu hình quyền; provisioning cấp namespace và database; secrets capability tạo tham chiếu bí mật; CI/CD thiết lập pipeline; policy engine áp dụng các kiểm tra cần thiết.

**Bước 5 — Triển khai theo môi trường:** pipeline build một artifact có định danh phiên bản. Artifact được triển khai vào development để kiểm tra, sau đó promotion sang staging và production theo quy tắc phê duyệt. Mỗi môi trường nhận cấu hình và quyền riêng.

**Bước 6 — Đăng ký và vận hành:** IDP ghi nhận service owner, repository, dependency, môi trường và liên kết dashboard. Owner theo dõi log, metric, trace và cảnh báo; khi có sự cố, đội vận hành tìm được người phụ trách và runbook.

```mermaid
sequenceDiagram
    actor Dev as Lập trình viên
    participant IDP as IDP
    participant WF as Workflow
    participant Cap as Platform capabilities
    participant Env as Environments
    Dev->>IDP: Chọn lộ trình và nhập metadata
    IDP->>WF: Gửi yêu cầu tạo dịch vụ
    WF->>WF: Xác thực đầu vào và quyền
    WF->>Cap: Sinh repository và cấp tài nguyên
    Cap-->>WF: Trả kết quả và định danh tài nguyên
    WF->>Cap: Thiết lập build, kiểm tra policy
    Cap-->>WF: Artifact và kết quả kiểm tra
    WF->>Env: Triển khai theo quyền và chính sách
    Env-->>WF: Trạng thái triển khai
    WF-->>IDP: Cập nhật catalog và liên kết vận hành
    IDP-->>Dev: Trả kết quả và hướng dẫn tiếp theo
```

Ví dụ này cho thấy người dùng không cần tự gọi từng hệ thống hạ tầng. IDP điều phối các capability để tạo ra một application service có metadata, tài nguyên, môi trường và thông tin vận hành đầy đủ. Đội nền tảng chịu trách nhiệm duy trì các năng lực dùng chung; nhóm Commerce vẫn chịu trách nhiệm về mã nguồn và hành vi của dịch vụ API.

## 5. Phân định trách nhiệm và quyền sở hữu

Một bản đồ khái niệm hữu ích phải trả lời được ai sở hữu từng đối tượng và ai có quyền thay đổi nó. Có thể dùng cách phân định sau làm điểm khởi đầu:

| Đối tượng | Chủ sở hữu chính | Trách nhiệm |
|---|---|---|
| IDP và trải nghiệm portal/API | Đội nền tảng | Tính sẵn sàng, khả năng sử dụng, tích hợp và lộ trình sản phẩm |
| Platform capability | Đội cung cấp capability, thường là đội nền tảng hoặc đội chuyên trách | API, SLA/SLO nội bộ, bảo mật, phiên bản và hỗ trợ |
| Application service | Nhóm sản phẩm hoặc service owner | Mã nguồn, cấu hình ứng dụng, độ tin cậy và vòng đời dịch vụ |
| Platform service được dùng làm phụ thuộc | Đội sở hữu platform service | Vận hành dịch vụ dùng chung, công bố giới hạn và thay đổi |
| Environment và policy nền | Đội nền tảng phối hợp với vận hành và bảo mật | Ranh giới, quyền, cấu hình chuẩn, kiểm soát và phê duyệt |
| Workflow | Đội sở hữu quy trình, phối hợp các owner liên quan | Tính đúng đắn, khả năng phục hồi, thông báo và kiểm toán |

Quyền sở hữu có thể được chia sẻ, nhưng phải có một owner chịu trách nhiệm cuối cùng cho từng thành phần. Ví dụ, đội nền tảng duy trì workflow triển khai, trong khi service owner chịu trách nhiệm cung cấp cấu hình ứng dụng hợp lệ và phản hồi khi triển khai thất bại do mã nguồn.

IDP nên biểu diễn quyền theo vai trò và phạm vi. Một lập trình viên có thể được phép tạo dịch vụ trong nhóm của mình nhưng không có quyền thay đổi policy toàn tổ chức. Một workflow có thể tự động cấp tài nguyên development, trong khi production cần phê duyệt theo mức độ quan trọng hoặc phân loại dữ liệu.

## 6. Metadata giúp nối các khái niệm

Metadata là thông tin mô tả các đối tượng và quan hệ giữa chúng. Đây là lớp dữ liệu quan trọng để catalog, workflow, policy và hệ thống quan sát phối hợp được.

Ví dụ, một bản ghi dịch vụ có thể chứa những trường khái niệm sau:

```yaml
service:
  id: order-status-api
  type: application
  owner: team-commerce
  repository: source-control/commerce/order-status-api
  criticality: medium
  data_classification: internal
  platform_dependencies:
    - database-orders
    - secrets-manager
  deployments:
    - environment: development
      status: healthy
    - environment: staging
      status: healthy
  operations:
    dashboard: observability/order-status-api
    runbook: docs/runbooks/order-status-api
```

Đây là ví dụ minh họa cấu trúc thông tin, không phải schema bắt buộc của một công cụ cụ thể. Trong hệ thống thực tế, tên trường, kiểu dữ liệu và quy tắc tham chiếu cần được chuẩn hóa. Các liên kết như `owner`, `platform_dependencies` và `environment` nên trỏ tới định danh đã được quản lý để tránh dữ liệu trùng hoặc sai lệch.

Metadata cần được cập nhật khi dịch vụ đổi owner, thêm dependency, chuyển môi trường hoặc ngừng hoạt động. Nếu metadata không còn đúng, policy có thể áp dụng sai, cảnh báo có thể gửi nhầm nhóm và danh mục không phản ánh được trạng thái thật.

## 7. Những nhầm lẫn cần tránh

- **Coi portal là toàn bộ IDP:** portal chỉ là một giao diện. Phía sau còn có API, workflow, capability, policy, hệ thống tài nguyên và dữ liệu vận hành.
- **Coi capability là workflow:** capability cung cấp một chức năng có thể tái sử dụng; workflow kết hợp nhiều chức năng để hoàn thành một nhiệm vụ.
- **Coi template là dịch vụ đã hoàn chỉnh:** template chỉ tạo điểm bắt đầu. Dịch vụ còn cần owner, tài nguyên, môi trường, pipeline, policy và khả năng vận hành.
- **Dùng từ service cho mọi đối tượng:** cần phân biệt application service với platform service để tránh nhầm owner và trách nhiệm.
- **Coi môi trường chỉ là tên namespace:** môi trường còn có ranh giới quyền, mạng, dữ liệu, cấu hình, mục đích và quy tắc promotion.
- **Cho rằng triển khai thành công là hoàn tất:** sau triển khai vẫn cần quan sát, xử lý sự cố, cập nhật, mở rộng và retire dịch vụ.
- **Bỏ qua metadata và ownership:** thiếu owner hoặc dependency làm giảm khả năng tự động hóa, hỗ trợ và kiểm toán.

## 8. Cách sử dụng bản đồ khi thiết kế IDP

Khi bắt đầu thiết kế một năng lực hoặc lộ trình mới, hãy lần lượt trả lời các câu hỏi:

1. **Người dùng là ai?** Xác định vai trò, nhiệm vụ, quyền và vấn đề họ đang gặp.
2. **Kết quả mong muốn là gì?** Là một repository mới, một application service, một tài nguyên nền tảng hay một lần triển khai?
3. **Capability nào cần có?** Xác định năng lực sẵn có và những khoảng trống cần bổ sung.
4. **Đối tượng dịch vụ nào được tạo hoặc thay đổi?** Ghi rõ loại service, owner, dependency và metadata.
5. **Môi trường nào liên quan?** Xác định ranh giới, cấu hình, dữ liệu, quyền và thứ tự promotion.
6. **Workflow kết nối các bước ra sao?** Mô tả trạng thái, điều kiện, phê duyệt, lỗi và khả năng chạy lại.
7. **Kết quả được quan sát và cải tiến thế nào?** Xác định telemetry, chỉ số trải nghiệm, phản hồi và owner duy trì.

Các câu hỏi này cũng giúp khoanh vùng nguyên nhân khi trải nghiệm không tốt. Nếu người dùng không tìm được lựa chọn phù hợp, vấn đề có thể nằm ở catalog; nếu yêu cầu bị treo, cần xem trạng thái workflow và capability liên quan; nếu dịch vụ chạy nhưng không ai nhận cảnh báo, cần kiểm tra metadata owner và tích hợp observability.

## 9. Kết luận

Bản đồ IDP kết nối năm khái niệm: người dùng xác định ai cần hoàn thành công việc; capability mô tả những năng lực nền tảng có thể tái sử dụng; service biểu diễn phần mềm và dịch vụ dùng chung; environment xác định nơi workload được triển khai cùng các ranh giới; workflow nối các bước thành một hành trình có trạng thái và kết quả.

Khi các đối tượng có metadata, owner và quan hệ rõ ràng, IDP có thể cung cấp trải nghiệm tự phục vụ xuyên suốt từ khám phá, khởi tạo đến triển khai và vận hành. Bản đồ này là nền tảng để hiểu service catalog, template, self-service API, policy, golden path và cách đo trải nghiệm nhà phát triển trong các nội dung tiếp theo.
