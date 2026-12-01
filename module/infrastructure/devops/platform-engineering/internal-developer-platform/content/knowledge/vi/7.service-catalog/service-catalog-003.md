# Lưu thông tin chủ sở hữu, kho mã, tài liệu và môi trường triển khai

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai thông qua những lộ trình chuẩn. Service catalog là nơi tập hợp thông tin có cấu trúc về các dịch vụ và thành phần kỹ thuật mà tổ chức đang xây dựng, cung cấp hoặc vận hành. Khi catalog lưu đúng chủ sở hữu, kho mã, tài liệu và môi trường triển khai, người dùng có thể hiểu một dịch vụ là gì, ai chịu trách nhiệm, mã nguồn nằm ở đâu, cần đọc hướng dẫn nào và dịch vụ đang chạy ở môi trường nào.

Catalog có giá trị khi thông tin đủ tin cậy để hỗ trợ công việc thực tế. Một danh sách tên dịch vụ đơn thuần không giúp lập trình viên tìm đúng repository, không giúp đội vận hành định tuyến sự cố và cũng không giúp đội nền tảng xác định ứng dụng nào đã được tích hợp vào golden path. Vì vậy, catalog cần có mô hình dữ liệu rõ ràng, nguồn dữ liệu được xác định, quy tắc cập nhật và người chịu trách nhiệm cho từng bản ghi.

Trong IDP, service catalog cũng là nền tảng cho các hành trình tự phục vụ khác. Template có thể đăng ký dịch vụ mới vào catalog; portal có thể lấy thông tin owner và tài liệu để hiển thị; công cụ triển khai có thể cập nhật môi trường và phiên bản; hệ thống hỗ trợ có thể định tuyến yêu cầu theo nhóm sở hữu. Một catalog tốt kết nối thông tin từ lúc khởi tạo đến khi vận hành và ngừng hỗ trợ dịch vụ.

## 1. Service catalog giải quyết vấn đề gì?

Trong một tổ chức có nhiều nhóm phát triển, thông tin về dịch vụ thường nằm rải rác trong repository, tài liệu, pipeline, hệ thống quản lý hạ tầng và các kênh trao đổi. Cùng một dịch vụ có thể được gọi bằng nhiều tên; nhóm sở hữu có thể thay đổi; tài liệu có thể nằm ở nhiều kho; môi trường triển khai có thể được quản lý bởi những hệ thống khác nhau.

Khi không có catalog đáng tin cậy, người dùng thường phải tự tìm câu trả lời cho các câu hỏi cơ bản:

- Dịch vụ này phục vụ mục đích gì và ai là người chịu trách nhiệm?
- Repository chính thức nằm ở đâu? Có nhiều repository cho ứng dụng, hạ tầng và cấu hình không?
- Hướng dẫn khởi tạo, triển khai, vận hành và xử lý sự cố nằm ở đâu?
- Dịch vụ có những môi trường nào? Môi trường nào đang được triển khai?
- Phiên bản nào đang chạy ở staging hoặc production?
- Dịch vụ phụ thuộc vào những thành phần nào?
- Khi cần quyền hoặc hỗ trợ, nên liên hệ nhóm nào?

Service catalog cung cấp một điểm tra cứu thống nhất cho những thông tin đó. Nó không nhất thiết lưu toàn bộ mã nguồn, tài liệu, log hay cấu hình môi trường. Thay vào đó, catalog giữ định danh, metadata, quan hệ và liên kết đến những hệ thống có thẩm quyền.

Ví dụ, bản ghi dịch vụ có thể cho biết owner là `team-commerce`, repository ứng dụng là `orders-api`, tài liệu vận hành nằm trong thư mục `docs/runbook`, và các môi trường gồm development, staging, production. Khi người dùng chọn một môi trường, portal có thể mở trang triển khai tương ứng trong hệ thống release.

Catalog tạo ra giá trị ở nhiều cấp:

| Nhóm người dùng | Thông tin họ cần | Giá trị nhận được |
|---|---|---|
| Lập trình viên | Repository, template, tài liệu, môi trường | Bắt đầu và tiếp tục công việc nhanh hơn |
| Tech lead/service owner | Owner, phụ thuộc, trạng thái và tài liệu | Dễ quản lý trách nhiệm và bàn giao |
| SRE/đội vận hành | Môi trường, runbook, deployment, liên hệ | Rút ngắn thời gian định tuyến và xử lý sự cố |
| Bảo mật/tuân thủ | Chủ sở hữu, phân loại, repository, môi trường | Xác định phạm vi kiểm soát và bằng chứng |
| Đội nền tảng | Mức độ tích hợp, chất lượng metadata, mức sử dụng | Ưu tiên cải tiến IDP dựa trên dữ liệu |

## 2. Xác định đối tượng và ranh giới của catalog

Trước khi thiết kế trường dữ liệu, cần xác định catalog quản lý những loại đối tượng nào. Một ứng dụng có thể gồm nhiều thành phần: API, worker, frontend, database, queue, repository hạ tầng và các môi trường chạy. Nếu tất cả được ghi thành một bản ghi không phân biệt, thông tin owner, tài liệu và trạng thái triển khai sẽ khó diễn giải.

Một mô hình thường gặp có thể phân biệt:

- **System:** hệ thống hoặc sản phẩm nghiệp vụ lớn, gồm nhiều thành phần phối hợp để cung cấp một khả năng cho người dùng cuối.
- **Service/component:** một đơn vị phần mềm có chức năng và vòng đời triển khai tương đối rõ, chẳng hạn API hoặc worker.
- **Resource:** tài nguyên kỹ thuật mà dịch vụ sử dụng hoặc phụ thuộc, chẳng hạn database, queue, bucket hoặc cluster namespace.
- **API/interface:** giao diện mà thành phần cung cấp hoặc tiêu thụ.
- **Environment/deployment:** nơi một phiên bản của dịch vụ được triển khai và trạng thái triển khai tương ứng.

Ví dụ, hệ thống thương mại điện tử có thể gồm `orders-api`, `payment-worker` và `web-storefront`. Ba thành phần này có thể có repository, owner kỹ thuật và lịch triển khai riêng nhưng cùng thuộc hệ thống `commerce-platform`. Database đơn hàng là một resource mà API và worker cùng phụ thuộc.

Ranh giới cần đủ rõ để trả lời hai câu hỏi: ai chịu trách nhiệm về thành phần cụ thể và thành phần đó liên quan đến hệ thống nào? Có thể có owner ở cấp system và owner ở cấp component. Khi đó cần mô tả trách nhiệm của từng cấp để tránh hai nhóm cùng nghĩ nhóm còn lại đang xử lý.

Không nên tạo bản ghi cho mọi đối tượng hạ tầng nhỏ nếu người dùng không cần khám phá hoặc quản lý chúng trong catalog. Chọn mức chi tiết theo nhu cầu: tìm kiếm, quyền sở hữu, quan hệ phụ thuộc, vận hành, kiểm toán và các hành trình self-service.

## 3. Lưu thông tin chủ sở hữu rõ ràng

Thông tin owner là một trong những trường quan trọng nhất của catalog. Khi dịch vụ không hoạt động, có thay đổi cần review hoặc có câu hỏi về kiến trúc, người dùng phải biết nhóm nào chịu trách nhiệm. Owner cũng giúp định tuyến cảnh báo, yêu cầu hỗ trợ, phê duyệt và thông báo thay đổi.

### Phân biệt người sở hữu kỹ thuật và các vai trò liên quan

Một dịch vụ có thể có nhiều vai trò:

- **Technical owner:** nhóm chịu trách nhiệm về mã nguồn, kiến trúc và thay đổi kỹ thuật.
- **Service owner:** người hoặc nhóm chịu trách nhiệm tổng thể về chất lượng dịch vụ, ưu tiên và kết quả vận hành.
- **On-call/support team:** nhóm tiếp nhận cảnh báo và sự cố theo lịch trực.
- **Business owner:** bên chịu trách nhiệm về mục tiêu nghiệp vụ hoặc sản phẩm mà dịch vụ hỗ trợ.

Trong nhóm nhỏ, các vai trò có thể thuộc cùng một nhóm. Trong tổ chức lớn, chúng thường khác nhau. Catalog nên thể hiện các quan hệ này riêng biệt khi cần, thay vì chỉ có một trường `owner` không giải thích.

Một bản ghi owner nên tham chiếu tới định danh nhóm hoặc tài khoản tổ chức ổn định, không chỉ lưu tên người dưới dạng văn bản. Tên người có thể thay đổi hoặc nhân sự rời nhóm. Định danh nhóm cho phép liên kết tới danh bạ, kênh hỗ trợ và hệ thống quản lý quyền.

Ví dụ:

~~~yaml
ownership:
  technical_owner: team-commerce
  service_owner: commerce-platform
  support_channel: "#commerce-support"
  escalation_policy: commerce-primary
~~~

Đây là ví dụ minh họa. Schema thực tế cần xác định nhóm nào hợp lệ, kênh hỗ trợ có được phép công khai hay không và cách liên kết với hệ thống quản lý trực ca.

### Owner phải có khả năng hành động

Một trường owner chỉ có ích khi định tuyến được tới một nơi đang hoạt động. Catalog cần xác minh rằng nhóm tồn tại, có thông tin liên hệ hoặc kênh hỗ trợ, và có quy trình tiếp nhận yêu cầu.

Khi nhóm đổi tên hoặc tái cơ cấu, thông tin catalog phải được cập nhật. Nên có cơ chế phát hiện nhóm không còn tồn tại, owner chưa được khai báo hoặc liên kết tới kênh hỗ trợ đã hỏng. Những bản ghi thiếu owner cần được đánh dấu để xử lý, không âm thầm chuyển tới một nhóm ngẫu nhiên.

Cần có quy trình bàn giao khi dịch vụ chuyển nhóm. Bàn giao nên cập nhật owner, người nhận trách nhiệm, tài liệu, quyền cần thiết và lịch trực. Thời điểm thay đổi cần được ghi nhận để có thể truy vết ai chịu trách nhiệm tại một thời điểm nhất định.

## 4. Liên kết tới kho mã nguồn

Repository là điểm bắt đầu quan trọng khi lập trình viên muốn đọc, sửa hoặc review mã nguồn. Catalog cần chỉ ra kho mã chính thức của từng component và phân biệt các kho liên quan.

Một dịch vụ có thể có:

- Repository ứng dụng chứa mã nguồn.
- Repository hạ tầng chứa cấu hình triển khai hoặc khai báo tài nguyên.
- Repository GitOps chứa trạng thái mong muốn của môi trường.
- Repository tài liệu hoặc hợp đồng API.
- Repository dùng chung chứa thư viện hoặc template.

Không nên gom tất cả vào một trường `repo` duy nhất nếu người dùng cần phân biệt vai trò. Có thể mô hình hóa danh sách liên kết với loại repository và mục đích.

~~~yaml
repositories:
  - kind: application
    url: https://git.example.internal/commerce/orders-api
    default_branch: main
  - kind: infrastructure
    url: https://git.example.internal/commerce/orders-infra
    default_branch: main
  - kind: gitops
    url: https://git.example.internal/platform/environments
    path: services/orders-api
~~~

Các URL trên chỉ là ví dụ. Catalog cần xác định hệ thống quản lý mã nguồn được hỗ trợ, quy tắc URL, nhánh mặc định và cách xác minh repository tồn tại. Với repository riêng tư, người dùng vẫn phải được hệ thống Git xác thực và kiểm tra quyền.

### Không nhầm repository với artifact đang chạy

Repository cho biết mã nguồn và lịch sử thay đổi. Artifact như container image hoặc package là sản phẩm build được triển khai. Một phiên bản đang chạy có thể được tạo từ commit cụ thể, pipeline cụ thể và image digest cụ thể. Catalog nên lưu hoặc liên kết metadata phát hành để nối các khái niệm này.

Ví dụ, trang dịch vụ có thể hiển thị repository ứng dụng, commit đang chạy ở production và đường dẫn tới pipeline đã tạo artifact. Khi xảy ra lỗi, người dùng có thể truy ngược từ deployment tới artifact, commit và thay đổi liên quan.

Catalog không nên lưu token truy cập Git hoặc thông tin xác thực trong URL. Quyền đọc và ghi repository do hệ thống quản lý mã nguồn quyết định. IDP chỉ cung cấp liên kết và thông tin điều hướng phù hợp với danh tính người dùng.

## 5. Tổ chức tài liệu theo nhu cầu sử dụng

Tài liệu giúp lập trình viên hiểu cách bắt đầu, phát triển, triển khai và vận hành dịch vụ. Một trường `documentation_url` duy nhất thường không đủ khi một dịch vụ có nhiều tài liệu theo tác vụ.

Các loại tài liệu phổ biến:

| Loại tài liệu | Nội dung | Người dùng chính |
|---|---|---|
| Getting started | Cách lấy mã nguồn, chạy local, cấu hình và kiểm thử | Lập trình viên mới tham gia |
| Architecture | Thành phần, luồng dữ liệu, phụ thuộc và quyết định thiết kế | Tech lead, lập trình viên, SRE |
| API contract | Endpoint, schema, xác thực và ví dụ sử dụng | Nhóm tích hợp và người dùng API |
| Build and release | Pipeline, điều kiện phát hành và rollback | Lập trình viên, release engineer |
| Runbook | Cảnh báo, chẩn đoán, xử lý và phục hồi | SRE, on-call, service owner |
| Security | Phân loại dữ liệu, quyền và yêu cầu kiểm soát | Bảo mật, tuân thủ, owner |
| Support | Kênh hỗ trợ, mức độ ưu tiên và quy trình escalation | Mọi người dùng |

Catalog có thể lưu URL hoặc đường dẫn tới tài liệu cùng loại, nhãn, phiên bản áp dụng và người sở hữu nội dung. Với tài liệu trong repository, liên kết nên trỏ tới nhánh hoặc phiên bản phù hợp. Với tài liệu được xuất bản trên portal nội bộ, cần bảo đảm URL ổn định và có kiểm soát truy cập.

~~~yaml
documentation:
  getting_started:
    url: https://docs.example.internal/orders-api/getting-started
    version: current
  architecture:
    url: https://docs.example.internal/orders-api/architecture
    version: current
  runbook:
    url: https://docs.example.internal/orders-api/runbook
    version: current
  api_reference:
    url: https://docs.example.internal/orders-api/api
    version: v2
~~~

Ví dụ này minh họa cách phân loại tài liệu; tên trường và quy tắc phiên bản phải được chuẩn hóa trong schema catalog. Tài liệu cần có owner, ngày cập nhật và phạm vi áp dụng. Một đường dẫn còn hoạt động nhưng nội dung đã lỗi thời vẫn là dữ liệu catalog kém chất lượng.

### Tài liệu cần gắn với phiên bản và môi trường

Hướng dẫn chạy local có thể dùng cho nhiều phiên bản, nhưng runbook triển khai hoặc hướng dẫn nâng cấp có thể phụ thuộc vào phiên bản runtime. Nếu catalog chỉ lưu một liên kết chung, người dùng có thể đọc nhầm hướng dẫn.

Có thể sử dụng metadata như `applies_to`, `version`, `environment_scope` hoặc `last_verified_at` để giúp portal chọn tài liệu phù hợp. Khi không có tài liệu cho phiên bản cụ thể, giao diện nên thông báo phạm vi của tài liệu chung.

## 6. Lưu thông tin các môi trường triển khai

Môi trường triển khai cho biết dịch vụ được chạy ở đâu và trạng thái vận hành hiện tại. Tên môi trường phổ biến gồm development, test, staging và production, nhưng cách tổ chức có thể khác nhau theo đội hoặc nền tảng.

Catalog cần phân biệt:

- **Environment definition:** thông tin định nghĩa môi trường, mục đích, vùng triển khai, loại cluster hoặc tài khoản cloud.
- **Deployment instance:** lần triển khai cụ thể của một phiên bản dịch vụ vào môi trường.
- **Runtime resource:** workload, namespace, service endpoint hoặc tài nguyên mà deployment sử dụng.

Một bản ghi môi trường có thể chứa định danh ổn định, loại môi trường, vùng, cụm chạy, trạng thái và liên kết tới hệ thống triển khai. Không nên ghi thông tin bí mật như mật khẩu, kubeconfig hay token vào catalog.

Ví dụ:

~~~yaml
environments:
  - id: orders-api-dev
    name: development
    region: region-a
    platform: kubernetes
    namespace: commerce-dev
    deployment_url: https://deploy.example.internal/apps/orders-api/dev
  - id: orders-api-staging
    name: staging
    region: region-a
    platform: kubernetes
    namespace: commerce-staging
    deployment_url: https://deploy.example.internal/apps/orders-api/staging
  - id: orders-api-prod
    name: production
    region: region-b
    platform: kubernetes
    namespace: commerce-prod
    deployment_url: https://deploy.example.internal/apps/orders-api/prod
~~~

Đây là dữ liệu minh họa, không phải cấu hình triển khai thực tế. Các URL chỉ là liên kết điều hướng; hệ thống triển khai vẫn kiểm tra danh tính và quyền. Nếu endpoint hoặc namespace thay đổi, nguồn dữ liệu có thẩm quyền phải cập nhật catalog.

### Không coi tên môi trường là đủ

Hai nhóm có thể cùng dùng tên `staging` nhưng triển khai ở cluster hoặc tài khoản khác nhau. Vì vậy, catalog nên có environment ID hoặc định danh đầy đủ, cùng phạm vi tổ chức và service. Tên thân thiện giúp người dùng hiểu, còn ID giúp hệ thống phân biệt chính xác.

Với môi trường có dữ liệu nhạy cảm, cần thể hiện phân loại và điều kiện truy cập. Ví dụ, production có thể yêu cầu quyền riêng, phê duyệt hoặc quy trình truy cập có thời hạn. Việc hiển thị một liên kết tới production không cấp quyền xem log hay thực hiện triển khai.

### Cập nhật trạng thái deployment

Trạng thái deployment thay đổi thường xuyên. Catalog không nên yêu cầu người dùng cập nhật thủ công sau mỗi lần release. Hệ thống triển khai hoặc sự kiện CI/CD nên cập nhật metadata như:

- Phiên bản hoặc image digest đang chạy.
- Commit SHA và pipeline run tạo ra artifact.
- Thời điểm triển khai gần nhất.
- Trạng thái rollout hoặc kết quả triển khai.
- Người hoặc workload khởi tạo deployment.
- Liên kết tới lịch sử release, log và dashboard.

Cần phân biệt trạng thái của môi trường với trạng thái của lần triển khai. Môi trường có thể đang hoạt động dù lần triển khai mới nhất thất bại; một deployment failed không nhất thiết có nghĩa toàn bộ service đã ngừng hoạt động. Catalog cần diễn đạt trạng thái đủ rõ để tránh gây hiểu nhầm.

## 7. Thiết kế schema metadata nhất quán

Nếu mỗi nhóm tự đặt tên trường và cách biểu diễn, catalog sẽ nhanh chóng trở thành tập hợp bản ghi không đồng nhất. Đội nền tảng cần định nghĩa schema tối thiểu và cho phép mở rộng có kiểm soát.

Một bản ghi service có thể gồm các nhóm trường:

| Nhóm trường | Ví dụ trường | Yêu cầu |
|---|---|---|
| Identity | id, name, description, type | ID ổn định, tên dễ đọc, loại đối tượng rõ |
| Ownership | technical_owner, service_owner, support_channel | Tham chiếu tới nhóm hoặc danh tính hợp lệ |
| Repositories | kind, url, branch, path | Loại repository và liên kết có thể xác minh |
| Documentation | kind, url, version, owner | Tài liệu theo tác vụ và phạm vi áp dụng |
| Environments | environment_id, name, region, platform | Định danh và liên kết tới hệ thống triển khai |
| Lifecycle | lifecycle, created_at, updated_at | Trạng thái vòng đời và thời điểm cập nhật |
| Classification | criticality, data_classification | Mức độ quan trọng và phân loại dữ liệu |
| Relationships | system, depends_on, provides_api | Quan hệ giữa service, system và resource |

Ví dụ bản ghi tổng hợp:

~~~yaml
apiVersion: catalog.example.internal/v1
kind: Service
metadata:
  id: orders-api
  name: Orders API
  description: API quản lý vòng đời đơn hàng
  lifecycle: production
  tags:
    - commerce
    - backend
spec:
  type: api
  ownership:
    technical_owner: team-commerce
    service_owner: commerce-platform
    support_channel: "#commerce-support"
  repositories:
    - kind: application
      url: https://git.example.internal/commerce/orders-api
      default_branch: main
    - kind: infrastructure
      url: https://git.example.internal/commerce/orders-infra
      default_branch: main
  documentation:
    - kind: getting-started
      url: https://docs.example.internal/orders-api/getting-started
    - kind: runbook
      url: https://docs.example.internal/orders-api/runbook
  environments:
    - id: orders-api-staging
      name: staging
      deployment_url: https://deploy.example.internal/apps/orders-api/staging
    - id: orders-api-prod
      name: production
      deployment_url: https://deploy.example.internal/apps/orders-api/prod
~~~

Đây là ví dụ khái niệm để minh họa các nhóm metadata. Một schema triển khai thực tế cần định nghĩa kiểu dữ liệu, trường bắt buộc, trường tùy chọn, quy tắc định danh, kiểm tra URL, phiên bản schema và cơ chế tương thích. Không nên sao chép nguyên ví dụ vào hệ thống mà chưa xác định chuẩn của tổ chức.

### Trường bắt buộc và trường tùy chọn

Các trường bắt buộc nên đủ để định danh và định tuyến: ID, tên, loại đối tượng và owner hợp lệ. Những trường khác có thể bắt buộc theo loại dịch vụ hoặc giai đoạn vòng đời. Ví dụ, service production có thể phải có runbook và kênh hỗ trợ; một dịch vụ mới trong môi trường thử nghiệm có thể chưa có dashboard production.

Quy tắc điều kiện giúp catalog tránh hai cực đoan: chấp nhận mọi bản ghi thiếu thông tin quan trọng hoặc buộc tất cả dịch vụ phải khai báo các trường không liên quan. Có thể định nghĩa profile theo loại component hoặc mức độ quan trọng.

## 8. Xác định nguồn dữ liệu có thẩm quyền

Một trong những thách thức lớn nhất là cùng một thông tin xuất hiện ở nhiều nơi. Owner có thể được khai báo trong catalog và hệ thống quản lý nhóm; repository URL nằm trong file cấu hình; trạng thái deployment nằm trong công cụ release; tài liệu nằm trong Git hoặc hệ thống docs.

Không nên cho phép mọi nguồn ghi đè lẫn nhau. Cần xác định nguồn có thẩm quyền theo từng loại dữ liệu:

| Thông tin | Nguồn có thẩm quyền có thể dùng | Cách catalog nhận dữ liệu |
|---|---|---|
| Service identity và mô tả | Metadata được quản lý trong repository hoặc catalog workflow | Đọc từ file khai báo và kiểm tra schema |
| Owner/team | Danh bạ tổ chức hoặc khai báo owner đã được phê duyệt | Kiểm tra nhóm tồn tại và đồng bộ |
| Repository | Git provider | Xác minh repository và lấy metadata cần thiết |
| Tài liệu | Repository hoặc hệ thống tài liệu | Lưu liên kết, phiên bản và trạng thái kiểm tra |
| Environment | Hệ thống quản lý hạ tầng/deployment | Đồng bộ định danh, vùng và liên kết |
| Deployment/version | CI/CD hoặc release platform | Nhận sự kiện triển khai và cập nhật trạng thái |
| Quan hệ phụ thuộc | Metadata khai báo và dữ liệu phát hiện được | Kết hợp khai báo với xác minh khi có thể |

Catalog có thể là nơi tổng hợp và cung cấp dữ liệu, nhưng không nhất thiết là nguồn gốc của mọi trường. Ví dụ, owner có thể được khai báo trong repository nhưng phải được xác thực với danh bạ nhóm. Deployment status nên đến từ hệ thống triển khai, tránh việc người dùng sửa tay trạng thái thành `healthy`.

Cần xác định chính sách giải quyết xung đột. Nếu file khai báo owner là `team-a` nhưng danh bạ tổ chức không còn nhóm này, bản ghi cần chuyển sang trạng thái cần xử lý. Không nên tự động thay bằng nhóm khác dựa trên tên gần giống. Với dữ liệu không thể xác minh, catalog nên giữ dấu hiệu chưa xác nhận và thông báo cho owner hiện tại hoặc hàng đợi quản trị.

## 9. Cập nhật catalog trong vòng đời dịch vụ

Catalog chỉ hữu ích nếu dữ liệu được cập nhật cùng thay đổi của dịch vụ. Cập nhật thủ công toàn bộ bản ghi sẽ không bền vững khi số lượng service tăng. Nên kết hợp khai báo trong repository, sự kiện từ công cụ triển khai và quy trình quản trị.

### Đăng ký khi tạo dịch vụ

Khi lập trình viên tạo service từ template, quy trình bootstrap có thể:

1. Tạo repository và cấu trúc ban đầu.
2. Sinh file metadata theo schema catalog.
3. Yêu cầu khai báo tên, mô tả, owner và loại dịch vụ.
4. Thêm liên kết tài liệu ban đầu và repository.
5. Kiểm tra metadata và chính sách.
6. Đăng ký service vào catalog.
7. Liên kết môi trường sau khi tài nguyên và pipeline được tạo.

Template cần tạo metadata dễ hiểu và có giá trị mặc định hợp lý. Người dùng phải biết trường nào cần cung cấp và thông tin nào được lấy tự động.

### Đồng bộ khi có thay đổi

Các sự kiện sau có thể kích hoạt cập nhật:

- Repository được đổi tên, chuyển nhóm hoặc lưu trữ.
- Owner thay đổi hoặc nhóm được tái cơ cấu.
- Tài liệu được di chuyển hoặc phát hành phiên bản mới.
- Môi trường được tạo, đổi cấu hình hoặc ngừng sử dụng.
- Deployment mới hoàn tất hoặc thất bại.
- Dịch vụ chuyển trạng thái lifecycle.
- Một dependency được thêm hoặc loại bỏ.

Nên có timestamp, nguồn cập nhật và dấu vết thay đổi. Với trường do hệ thống tự động cập nhật, người dùng không nên sửa trực tiếp ở portal nếu thay đổi đó sẽ bị ghi đè ở lần đồng bộ tiếp theo. Giao diện có thể hướng dẫn họ cập nhật tại nguồn có thẩm quyền.

### Ngừng hỗ trợ và lưu trữ bản ghi

Khi dịch vụ không còn hoạt động, catalog không nên xóa ngay mọi thông tin. Lịch sử owner, repository, tài liệu và deployment có thể cần cho kiểm toán hoặc điều tra. Nên phân biệt trạng thái như experimental, active, deprecated, archived hoặc retired theo quy ước của tổ chức.

Một dịch vụ deprecated cần có owner, thời hạn hỗ trợ và hướng dẫn thay thế. Khi retired, liên kết tới tài nguyên có thể được giữ ở chế độ chỉ đọc hoặc chuyển tới trang thông báo đã ngừng hoạt động. Cách xử lý phải phù hợp với chính sách lưu giữ dữ liệu và yêu cầu tuân thủ.

## 10. Tìm kiếm, lọc và điều hướng trong portal

Catalog cần giúp người dùng tìm đúng dịch vụ bằng những thuộc tính quen thuộc. Tìm theo tên là cần thiết nhưng chưa đủ. Người dùng có thể tìm theo owner, hệ thống, loại component, môi trường, lifecycle, tag hoặc công nghệ.

Các bộ lọc hữu ích gồm:

- Team/owner để tìm dịch vụ của nhóm.
- System để xem các component thuộc một sản phẩm.
- Lifecycle để phân biệt thử nghiệm, đang hoạt động và đã ngừng hỗ trợ.
- Environment để xác định nơi dịch vụ được triển khai.
- Type/tag để tìm API, worker, frontend hoặc resource.
- Criticality/data classification để hiểu yêu cầu vận hành và bảo vệ.

Trang chi tiết dịch vụ nên trình bày thông tin theo thứ tự phục vụ tác vụ:

1. Tên, mô tả, loại và trạng thái lifecycle.
2. Owner kỹ thuật, service owner và kênh hỗ trợ.
3. Repository ứng dụng, hạ tầng và GitOps.
4. Tài liệu bắt đầu, kiến trúc, triển khai và runbook.
5. Môi trường, phiên bản đang chạy và lịch sử deployment.
6. Quan hệ phụ thuộc và API liên quan.
7. Các năng lực IDP đã tích hợp và hành động self-service được phép.

Không nên hiển thị tất cả metadata thô cùng mức ưu tiên. Các trường hiếm dùng có thể nằm trong phần chi tiết mở rộng; thông tin owner, repository, tài liệu và môi trường nên dễ tìm.

## 11. Bảo mật và phân quyền đối với dữ liệu catalog

Catalog thường tổng hợp thông tin về kiến trúc, repository, môi trường và hệ thống nội bộ. Một phần dữ liệu có thể công khai trong tổ chức; phần khác chỉ dành cho nhóm có quyền.

Cần phân biệt quyền đọc metadata với quyền thực hiện hành động. Người dùng có thể xem tên dịch vụ và owner nhưng không có quyền mở repository riêng tư, xem dashboard production hoặc triển khai. Catalog nên hiển thị liên kết phù hợp với quyền hoặc hướng dẫn yêu cầu quyền, trong khi hệ thống đích vẫn xác thực độc lập.

Các nguyên tắc cần áp dụng:

- Không lưu secret, token, mật khẩu, private key hoặc nội dung cấu hình nhạy cảm trong catalog.
- Chỉ lưu endpoint hoặc định danh tài nguyên cần cho điều hướng; bảo vệ thông tin có thể tiết lộ cấu trúc nhạy cảm.
- Kiểm tra quyền tại repository, tài liệu, hệ thống triển khai và công cụ quan sát.
- Giới hạn ai được thay đổi owner, lifecycle, environment metadata và các trường quan trọng.
- Ghi audit cho thay đổi metadata nhạy cảm và thao tác quản trị.
- Dùng danh tính nhóm ổn định và quy trình bàn giao khi owner thay đổi.
- Áp dụng quyền tối thiểu cho service account và tiến trình đồng bộ catalog.

Không nên coi catalog là nơi cấp quyền. Một liên kết tới production deployment không đồng nghĩa người dùng được phép triển khai. Quyền thao tác phải được kiểm tra tại API hoặc hệ thống đích theo chính sách.

## 12. Kiểm tra chất lượng và tính đầy đủ của metadata

Catalog lớn dần sẽ tích lũy dữ liệu thiếu, sai hoặc lỗi thời nếu không có cơ chế kiểm tra. Đội nền tảng cần định nghĩa các quy tắc chất lượng và đo mức tuân thủ.

Một số kiểm tra có thể tự động hóa:

- ID duy nhất và đúng định dạng.
- Tên, mô tả, loại component và owner không rỗng.
- Owner tham chiếu tới nhóm còn hoạt động.
- Repository tồn tại và URL thuộc miền được phép.
- Tài liệu bắt buộc có liên kết và phiên bản áp dụng.
- Môi trường có định danh, loại và nguồn triển khai.
- Service production có runbook, kênh hỗ trợ và mức độ quan trọng.
- Deployment metadata có timestamp và nguồn cập nhật.
- Quan hệ phụ thuộc tham chiếu tới đối tượng hợp lệ.
- Bản ghi không cập nhật quá thời hạn quy định.

Có thể phân loại lỗi thành lỗi chặn đăng ký, cảnh báo cần xử lý và thông tin chưa áp dụng. Ví dụ, service production thiếu owner cần chặn hoặc yêu cầu xử lý trước khi được công nhận hoàn chỉnh. Một dịch vụ thử nghiệm chưa có dashboard production có thể chỉ cần cảnh báo hoặc không áp dụng quy tắc đó.

### Đo độ mới của dữ liệu

Mỗi trường quan trọng có thể lưu nguồn và thời điểm xác minh. Ví dụ, owner được xác minh gần nhất vào ngày nào, repository URL được kiểm tra lần cuối khi nào, deployment status được cập nhật từ sự kiện nào. Điều này giúp người dùng đánh giá độ tin cậy thay vì mặc định mọi thông tin đều mới.

Có thể dùng các trạng thái metadata như verified, stale, missing hoặc conflicting. Portal nên chỉ ra trường nào cần cập nhật và ai chịu trách nhiệm. Nếu thông tin môi trường đã stale, giao diện không nên trình bày nó như trạng thái trực tiếp.

## 13. Ví dụ: catalog cho hệ thống commerce

Giả sử tổ chức có hệ thống `commerce-platform` gồm `orders-api`, `payment-worker` và `web-storefront`. Các thành phần thuộc các nhóm khác nhau nhưng cần liên kết trong cùng hệ thống.

- `orders-api` do `team-commerce` sở hữu, có repository ứng dụng riêng, tài liệu API và runbook, được triển khai lên staging và production.
- `payment-worker` do `team-payments` sở hữu, xử lý tác vụ nền và phụ thuộc vào queue cùng dịch vụ thanh toán.
- `web-storefront` do `team-web` sở hữu, có repository frontend, hướng dẫn build và môi trường triển khai web.

Khi một lập trình viên tìm `commerce-platform`, catalog hiển thị các component và quan hệ của chúng. Khi chọn `orders-api`, người dùng thấy owner, repository, tài liệu và môi trường. Nếu deployment production thất bại, liên kết tới lịch sử release và runbook được hiển thị ngay trong trang dịch vụ.

Khi đội payments đổi owner hoặc repository, thay đổi được cập nhật ở nguồn có thẩm quyền và đồng bộ vào catalog. Khi một môi trường mới được tạo, hệ thống triển khai gửi sự kiện để bổ sung metadata. Người dùng có thể tra cứu trạng thái mới nhất mà không phải nhờ đội nền tảng sửa một bảng tính thủ công.

## 14. Đo hiệu quả của service catalog

Đội nền tảng cần đo chất lượng dữ liệu và tác động của catalog đối với công việc người dùng. Số lượng bản ghi tăng không tự động có nghĩa catalog tốt hơn.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Độ bao phủ | Tỷ lệ service đủ điều kiện đã đăng ký | Catalog có phản ánh phạm vi dịch vụ cần quản lý không? |
| Quyền sở hữu | Tỷ lệ bản ghi có owner hợp lệ và kênh hỗ trợ hoạt động | Người dùng có biết liên hệ ai không? |
| Repository | Tỷ lệ liên kết repository còn hợp lệ | Người dùng có tìm đúng mã nguồn không? |
| Tài liệu | Tỷ lệ service có tài liệu bắt buộc và tài liệu còn hiệu lực | Hướng dẫn có sẵn khi cần không? |
| Môi trường | Tỷ lệ môi trường được đồng bộ và có trạng thái mới | Người dùng có hiểu dịch vụ đang chạy ở đâu không? |
| Độ mới | Tỷ lệ metadata được xác minh trong thời hạn | Dữ liệu có đủ tin cậy không? |
| Trải nghiệm | Thời gian tìm owner/repository/runbook; số yêu cầu hỗ trợ vì thiếu thông tin | Catalog có giảm công việc tìm kiếm không? |
| Quản trị | Số bản ghi trùng, thiếu trường hoặc xung đột | Chất lượng quản lý metadata có cải thiện không? |

Cần xác định mẫu số và phạm vi áp dụng cho từng chỉ số. Ví dụ, tỷ lệ có runbook nên tính trên nhóm dịch vụ production hoặc dịch vụ có yêu cầu vận hành tương ứng, không nhất thiết trên mọi component thử nghiệm. Nên phân đoạn theo lifecycle, loại service và criticality để xác định nơi cần cải thiện.

Ngoài số liệu tự động, có thể hỏi người dùng sau khi họ tìm dịch vụ: họ có tìm đúng owner, repository, tài liệu và môi trường không? Họ có phải mở ticket chỉ để hỏi thông tin đã có thể xuất hiện trong catalog không? Phản hồi giúp phát hiện vấn đề về cách tổ chức và cách trình bày mà kiểm tra schema không thể nhận ra.

## 15. Lộ trình xây dựng và duy trì catalog

Một lộ trình triển khai có thể đi theo các bước:

1. **Xác định đối tượng và người dùng:** quyết định catalog quản lý system, component, resource và environment ở mức nào; xác định các hành trình cần hỗ trợ.
2. **Thiết kế schema tối thiểu:** chuẩn hóa identity, owner, repository, documentation, environment và lifecycle.
3. **Chọn nguồn dữ liệu:** xác định nguồn có thẩm quyền cho từng trường và quy tắc giải quyết xung đột.
4. **Tích hợp với template:** tạo metadata khi bootstrap service và đăng ký vào catalog.
5. **Đồng bộ hệ thống:** kết nối Git provider, tài liệu, CI/CD và hệ thống triển khai để cập nhật dữ liệu.
6. **Thêm kiểm tra chất lượng:** xác thực schema, owner, URL, tài liệu và độ mới.
7. **Cung cấp trải nghiệm tìm kiếm:** xây dựng bộ lọc, trang chi tiết và liên kết tới các hành động self-service.
8. **Đo lường và cải tiến:** theo dõi độ bao phủ, độ mới, tính chính xác và mức giảm công việc tìm kiếm.

Nên bắt đầu với một nhóm dịch vụ đại diện, gồm cả service mới và ứng dụng đang vận hành. Thử nghiệm giúp xác định trường nào thật sự hữu ích, nguồn nào đáng tin cậy và quy trình đồng bộ có xử lý được thay đổi thực tế không. Sau đó mở rộng theo từng nhóm, giữ schema ổn định và quản lý phiên bản khi cần thay đổi.

## 16. Những sai lầm cần tránh

- **Chỉ lưu tên và mô tả:** người dùng vẫn phải tìm owner, repository, tài liệu và môi trường ở nơi khác.
- **Dùng một trường owner chung cho mọi trách nhiệm:** khó phân biệt nhóm phát triển, service owner và on-call.
- **Lưu URL nhưng không xác minh:** liên kết hỏng hoặc sai quyền làm giảm niềm tin vào catalog.
- **Cập nhật trạng thái deployment bằng tay:** dữ liệu nhanh chóng lỗi thời; nên nhận sự kiện từ hệ thống triển khai.
- **Nhúng secret vào metadata:** catalog không phải kho lưu thông tin xác thực.
- **Không xác định nguồn có thẩm quyền:** các hệ thống ghi đè lẫn nhau và tạo xung đột.
- **Bắt buộc mọi service có cùng trường:** schema quá cứng khiến người dùng điền dữ liệu giả hoặc không liên quan.
- **Không quản lý vòng đời:** dịch vụ đã ngừng hoạt động vẫn xuất hiện như đang được hỗ trợ.
- **Đo số lượng bản ghi thay cho chất lượng:** catalog lớn nhưng owner sai hoặc tài liệu lỗi thời không tạo giá trị.

## 17. Tiêu chí của một service catalog đáng tin cậy

Một service catalog hỗ trợ tốt cho IDP thường đáp ứng những tiêu chí sau:

- Mỗi service hoặc component có định danh ổn định, tên, mô tả và loại rõ ràng.
- Owner kỹ thuật, service owner và kênh hỗ trợ được khai báo phù hợp với trách nhiệm.
- Repository được phân loại theo mục đích và liên kết có thể xác minh.
- Tài liệu được tổ chức theo tác vụ, có phiên bản, owner và thời điểm xác minh.
- Môi trường có định danh rõ ràng và liên kết tới hệ thống triển khai.
- Deployment metadata được cập nhật từ CI/CD hoặc hệ thống có thẩm quyền.
- Schema có quy tắc bắt buộc, tùy chọn, kiểm tra và quản lý phiên bản.
- Nguồn dữ liệu và quy trình giải quyết xung đột được xác định.
- Quyền truy cập và audit được áp dụng cho metadata cũng như các hệ thống đích.
- Dữ liệu thiếu, stale hoặc conflicting được phát hiện và có người chịu trách nhiệm xử lý.
- Catalog giúp người dùng tìm thông tin và hoàn thành tác vụ nhanh hơn.

Khi thông tin owner, repository, tài liệu và môi trường được quản lý theo một mô hình thống nhất, service catalog trở thành bản đồ vận hành của hệ sinh thái phần mềm. Lập trình viên biết bắt đầu từ đâu, đội hỗ trợ biết liên hệ ai, đội vận hành biết dịch vụ chạy ở đâu và đội nền tảng có dữ liệu để cải thiện các lộ trình tự phục vụ. Giá trị của catalog đến từ độ tin cậy và khả năng sử dụng của thông tin trong công việc hằng ngày.

