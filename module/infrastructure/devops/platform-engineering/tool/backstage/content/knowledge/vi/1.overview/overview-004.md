# Phân biệt developer portal, internal developer platform và hệ thống thực thi

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **developer portal**, **internal developer platform (IDP)** và **hệ thống thực thi** bằng trách nhiệm thực tế của từng lớp.
2. Xác định Backstage đóng vai trò gì trong một kiến trúc platform engineering, bao gồm Software Catalog, Software Templates, TechDocs và plugin.
3. Truy vết một yêu cầu tự phục vụ từ giao diện người dùng đến các công cụ thực sự tạo tài nguyên, chạy pipeline và vận hành ứng dụng.
4. Phân biệt metadata sở hữu trong Catalog với quyền truy cập, và phân biệt thông tin hiển thị trên portal với trạng thái thực tế của hệ thống.
5. Thiết kế ranh giới tích hợp, phân quyền và quan sát phù hợp khi xây dựng cổng thông tin lập trình viên an toàn.

## 1. Vấn đề: một trải nghiệm, nhiều trách nhiệm

Giả sử một lập trình viên mới gia nhập nhóm và cần tạo dịch vụ thanh toán. Người đó muốn biết tiêu chuẩn kiến trúc, ai sở hữu dịch vụ liên quan, mẫu dự án nào được hỗ trợ, cách cấp môi trường thử nghiệm, cách triển khai và nơi xem trạng thái triển khai. Nếu mỗi hoạt động yêu cầu tìm một wiki, hỏi một nhóm vận hành hoặc mở một công cụ riêng, thời gian chờ và sai sót sẽ tăng.

Platform engineering hướng đến biến các khả năng chung thành **sản phẩm nội bộ có thể tự phục vụ**. Backstage giúp tập hợp nhiều khả năng ấy vào một trải nghiệm nhất quán. Tuy nhiên, để hiểu kiến trúc, phải phân biệt ba câu hỏi:

- **Tìm ở đâu và tương tác thế nào?** → Developer portal.
- **Tổ chức cung cấp những khả năng tự phục vụ, tiêu chuẩn và hợp đồng sử dụng nào?** → Internal developer platform.
- **Ai thực sự chạy công việc và làm thay đổi mã nguồn, hạ tầng hoặc workload?** → Hệ thống thực thi.

Ba khái niệm có thể nằm trong cùng một sản phẩm hoặc một nhóm dịch vụ; đây là cách phân loại **trách nhiệm**, không phải quy định rằng phải triển khai ba ứng dụng riêng biệt.

## 2. Ba khái niệm cốt lõi

### 2.1. Developer portal: điểm vào dành cho người phát triển

**Developer portal** là giao diện tập trung để lập trình viên tìm, hiểu và sử dụng những năng lực phát triển phần mềm của tổ chức. Portal có thể cung cấp giao diện web, tìm kiếm, tài liệu, biểu mẫu tự phục vụ, trang chi tiết dịch vụ, liên kết vận hành và các thao tác được phân quyền.

Với **Backstage**, các thành phần phổ biến là:

- **Software Catalog:** biểu diễn và tra cứu thực thể như Component, API, System, Resource, Group; cho biết metadata, quan hệ, người chịu trách nhiệm và liên kết.
- **Software Templates (Scaffolder):** cung cấp biểu mẫu và quy trình khởi tạo dự án hoặc công việc chuẩn hóa; các action có thể tạo mã nguồn, tạo repository, đăng ký Catalog hoặc gọi dịch vụ bên ngoài.
- **TechDocs:** giúp viết, xuất bản và tìm tài liệu kỹ thuật theo cách *docs as code*.
- **Plugins và trang tích hợp:** đưa thông tin từ CI/CD, Kubernetes, quan sát hệ thống, quản lý sự cố hay công cụ nội bộ vào cùng trải nghiệm.

Giá trị cốt lõi của portal là **khả năng khám phá và sử dụng thuận tiện**. Portal có thể bao gồm backend và thực thi một số thao tác; việc có giao diện đẹp, Catalog phong phú hoặc nút “Deploy” tự nó chưa chứng minh rằng tổ chức đã có một nền tảng tự phục vụ hoàn chỉnh.

### 2.2. Internal developer platform: sản phẩm năng lực nội bộ

**Internal developer platform (IDP)** là tập hợp năng lực, công cụ, tài liệu, giao diện và quy trình được thiết kế, vận hành như một sản phẩm cho các nhóm phát triển trong tổ chức. Theo cách hiểu của CNCF TAG App Delivery, platform có thể cung cấp portal, API, CLI, tiêu chuẩn, template và những “golden paths” — đường đi được hỗ trợ để giải quyết nhu cầu thường gặp.

Một IDP điển hình có thể cung cấp:

- Khởi tạo dịch vụ với cấu trúc mã nguồn, kiểm thử, pipeline và chính sách mặc định.
- Cấp môi trường, cấu hình secrets, quyền truy cập và những tài nguyên được chấp thuận.
- Con đường triển khai chuẩn, quản lý cấu hình, rollback và quan sát.
- API hoặc CLI tự phục vụ; kiểm soát quota, policy, phê duyệt, audit và vòng đời tài nguyên.
- Đội platform chịu trách nhiệm về chất lượng dịch vụ, trải nghiệm người dùng, hỗ trợ và cải tiến sản phẩm.

Một IDP **có thể hoạt động không cần giao diện portal**: nhóm phát triển vẫn có thể dùng API, CLI hoặc GitOps workflow. Ngược lại, một portal chỉ có danh mục liên kết và tài liệu chưa đủ để bảo đảm có IDP với năng lực tự phục vụ ổn định.

Chữ viết tắt **IDP** đôi khi được dùng không nhất quán cho *internal developer portal*. Trong bài này, **IDP luôn có nghĩa là internal developer platform**; khi đọc tài liệu của nhà cung cấp, cần kiểm tra định nghĩa cụ thể.

### 2.3. Hệ thống thực thi: nơi công việc thực sự diễn ra

**Hệ thống thực thi** là các dịch vụ, engine, controller, agent hoặc môi trường chịu trách nhiệm xử lý yêu cầu cụ thể và làm thay đổi trạng thái thực tế. Tùy công việc, đó có thể là:

| Loại công việc | Ví dụ hệ thống thực thi | Kết quả quan sát được |
| --- | --- | --- |
| Build, test, đóng gói | GitHub Actions runner, GitLab Runner, Jenkins agent | Test result, artifact hoặc image |
| Phát hành, đồng bộ triển khai | Argo CD, Flux, hệ thống release nội bộ | Đã đồng bộ phiên bản, trạng thái rollout |
| Khởi tạo và thay đổi hạ tầng | Terraform/OpenTofu chạy trong pipeline; API của cloud provider | Tài nguyên được tạo, sửa hoặc hủy |
| Điều phối và chạy workload | Kubernetes API, controllers, scheduler, kubelet | Pod, Deployment, Service và tình trạng runtime |
| Công việc nghiệp vụ nền | Queue worker, workflow engine hoặc job runner | Task hoàn tất, thất bại hoặc cần retry |

Không có một “execution system” duy nhất cho mọi thứ. Ví dụ, GitHub Actions có thể chạy Terraform; Terraform gọi API cloud; Argo CD đối chiếu trạng thái mong muốn; Kubernetes tiếp tục điều khiển workload. Mỗi công cụ chịu trách nhiệm một phần của chuỗi thực thi.

### 2.4. Bảng so sánh nhanh

| Tiêu chí | Developer portal | Internal developer platform | Hệ thống thực thi |
| --- | --- | --- | --- |
| Câu hỏi chính | “Tôi tìm và yêu cầu điều gì ở đâu?” | “Tôi được cung cấp năng lực nào, theo hợp đồng và tiêu chuẩn nào?” | “Ai chạy thao tác và phản ánh kết quả thật?” |
| Người dùng chủ yếu | Lập trình viên, tech lead, nhóm vận hành | Nhóm phát triển là khách hàng nội bộ; nhóm platform xây và vận hành | Pipeline, controller, operator, job và quản trị viên |
| Giao diện thường gặp | UI, tìm kiếm, Catalog, biểu mẫu, trang tổng quan | API, CLI, template, golden path, policy, portal | Runner, API, agent, controller, runtime |
| Trách nhiệm trọng tâm | Khám phá, hướng dẫn, yêu cầu, hiển thị | Thiết kế và cung cấp năng lực tự phục vụ đáng tin cậy | Thực hiện công việc, ghi nhận trạng thái, retry hoặc đối soát |
| Bằng chứng hoạt động | Tìm được dịch vụ, tài liệu, luồng yêu cầu | Quy trình tự phục vụ chạy được từ đầu đến cuối theo tiêu chuẩn | Có log, artifact, tài nguyên và trạng thái từ hệ thống đích |
| Ví dụ | Backstage | Nền tảng nội bộ gồm Backstage, các API/provisioner, CI/CD, policy | Jenkins, GitHub Actions, Argo CD, Kubernetes, cloud APIs |

Một cách kiểm tra đơn giản: **portal là cách tiếp cận, platform là năng lực được cung cấp, execution là công việc được thực hiện**. Cách nói này giúp phân định trách nhiệm, nhưng trong triển khai thực tế ranh giới kỹ thuật có thể chồng lên nhau.

## 3. Sơ đồ kiến trúc tham chiếu

~~~mermaid
flowchart TB
    D["Lập trình viên"] --> P["Developer portal<br/>Backstage UI + backend"]
    P --> C["Software Catalog / TechDocs<br/>Tra cứu metadata và tài liệu"]
    P --> T["Software Templates / plugin<br/>Gửi yêu cầu tự phục vụ"]
    T --> A["Năng lực IDP<br/>API, policy, golden path, kiểm soát truy cập"]
    A --> E["Các hệ thống thực thi<br/>SCM, CI, CD, IaC, cloud APIs"]
    E --> R["Tài nguyên / workload thực<br/>Repo, artifact, môi trường, Kubernetes"]
    E -. "Trạng thái, sự kiện, log, liên kết" .-> P
    R -. "Metrics và sức khỏe" .-> P
~~~

Sơ đồ biểu diễn **luồng trách nhiệm**, không áp đặt một “IDP API” tập trung. Trong tổ chức nhỏ, Scaffolder action có thể gọi thẳng API GitHub hoặc pipeline. Khi quy mô tăng, nhóm platform thường bổ sung dịch vụ provisioning, policy và workflow để tái sử dụng qua portal, CLI hoặc API. Bất kể đường đi nào, phải biết hệ thống nào xác thực, cấp quyền, thực thi, lưu trạng thái và xử lý lỗi.

## 4. Ví dụ từ đầu đến cuối: tạo và triển khai một dịch vụ

Xét yêu cầu: “Tạo dịch vụ Spring Boot tên *payment-api* với repository, pipeline, TechDocs và môi trường thử nghiệm.”

**Bước 1 — Khám phá và gửi yêu cầu qua portal.** Lập trình viên đăng nhập Backstage, đọc quy chuẩn trên TechDocs, kiểm tra các dịch vụ hiện có trong Software Catalog và chọn template “Spring Boot Service”. Form thu thập tên dịch vụ, đội sở hữu và môi trường mục tiêu. Portal có thể kiểm tra định dạng và cho xem trước yêu cầu.

**Bước 2 — Áp dụng hợp đồng platform.** Năng lực tự phục vụ kiểm tra quyền, hạn mức, quy tắc đặt tên, nhóm sở hữu, khả năng cấp môi trường và yêu cầu phê duyệt nếu có. Các kiểm tra này có thể nằm trong Backstage backend, service platform chuyên dụng hoặc từng API đích. Tên hiển thị trong form không được xem là bằng chứng người gọi có quyền tạo tài nguyên.

**Bước 3 — Chuẩn bị repository.** Scaffolder có thể dùng skeleton mã nguồn, điền tham số, tạo repository trên GitHub/GitLab, thêm cấu hình build, kiểm thử và tệp mô tả Catalog. Nếu thao tác chạy ở backend Backstage, phần backend ấy đang **thực thi action của template**; Git provider vẫn là nơi tạo và lưu repository.

**Bước 4 — Build và kiểm thử.** Sự kiện push hoặc workflow trigger khởi động CI. Runner tải mã, chạy kiểm thử, tạo container image, ghi log và lưu artifact. Trạng thái job có thẩm quyền ở CI system, không phải ở Catalog.

**Bước 5 — Cấp hạ tầng và triển khai.** Một pipeline hoặc provisioner có thể chạy IaC để cấp database hay namespace. Với cách triển khai GitOps, quy trình cập nhật cấu hình mong muốn trong repository; Argo CD hoặc Flux đồng bộ xuống cluster; Kubernetes controllers tiếp tục thực thi rollout và duy trì workload. Thao tác “Deploy” trong portal chỉ là **đầu vào của chuỗi này**.

**Bước 6 — Quan sát và phản hồi.** Backstage hiển thị liên kết tới repository, CI runs, trạng thái CD, dashboard metrics và tài liệu. Khi cần xác định triển khai đã thành công chưa, phải đối chiếu trạng thái từ công cụ phù hợp: pipeline hoàn tất không đồng nghĩa Pod đã sẵn sàng; Pod đang chạy cũng chưa đủ chứng minh API đáp ứng yêu cầu nghiệp vụ.

**Bước 7 — Quản lý vòng đời.** Khi đổi owner, thay API, ngừng dịch vụ hoặc xóa môi trường, quy trình cập nhật metadata lẫn tài nguyên thực theo chính sách. Việc xóa một mục khỏi Catalog **không tự động xóa** repository, môi trường hoặc workload tương ứng.

### Đầu ra và trách nhiệm trong cùng yêu cầu

| Đầu ra | Nơi người dùng tiếp cận | Nơi chịu trách nhiệm chính |
| --- | --- | --- |
| Template và tiêu chuẩn Spring Boot | Backstage Templates, TechDocs | Nhóm platform quản lý template và quy tắc |
| Hồ sơ *payment-api*, team owner, tài liệu | Backstage Catalog, TechDocs | Nguồn metadata đã đăng ký; đội sở hữu nội dung |
| Repository và quyền truy cập mã | Liên kết từ Backstage | Git provider cùng chính sách repository |
| Test và container image | Plugin hoặc liên kết trong portal | CI runner và artifact registry |
| Tài nguyên cloud | Form hoặc dashboard platform | Provisioner/IaC và cloud API |
| Phiên bản đang triển khai | Plugin CD hoặc dashboard | CD controller và hạ tầng đích |
| Pod, lỗi runtime, SLO | Plugin Kubernetes/observability | Kubernetes cùng hệ thống logs, metrics, tracing |

## 5. Backstage nằm ở đâu trong kiến trúc?

Backstage là **framework mã nguồn mở để xây dựng developer portal**, không phải một bộ CI/CD, orchestrator hay IDP đầy đủ đóng gói sẵn. Nó có frontend, backend, plugin system và những tính năng gốc giúp tích hợp nhiều nguồn dữ liệu cũng như quy trình.

### Software Catalog: bản đồ phần mềm và quan hệ sở hữu

Catalog ghi nhận các thực thể phần mềm, liên kết và metadata. Ví dụ tệp **catalog-info.yaml** cho một Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý thanh toán của hệ thống thương mại
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: commerce
~~~

Ví dụ giả định đã có Group **payments**, System **commerce**, repository chứa tệp cấu hình tài liệu tương ứng, và location được đăng ký để Catalog nạp entity. Trường **spec.owner** mô tả đội chịu trách nhiệm cho dịch vụ; Backstage có thể tạo quan hệ **ownedBy** để người đọc biết liên hệ ai.

Hãy phân biệt:

- **Catalog metadata:** tên, loại, vòng đời, owner, quan hệ, annotations, link.
- **Deployment specification:** image, replica, resource limit, môi trường, chiến lược rollout, chính sách runtime.
- **Runtime state:** phiên bản thực tế, Pod có sẵn sàng hay không, job nào thất bại, log và chỉ số.

Ba tập dữ liệu có thể được kết nối qua plugin nhưng không hoán đổi cho nhau. Đặc biệt, **spec.owner không phải chính sách RBAC**: một team được khai là owner không có nghĩa mọi thành viên đều mặc nhiên có quyền deploy hoặc truy cập production.

### Software Templates: chuẩn hóa yêu cầu và điều phối thao tác

Template mô tả các đầu vào cần hỏi và các bước cần thực hiện. Một template có thể tạo bộ khung dự án, commit cấu hình, publish lên Git provider và đăng ký kết quả vào Catalog. Nút “Create” khởi chạy **task Scaffolder**; backend thực hiện các action được cấu hình. Khi action gọi CI, API cấp môi trường hoặc hệ thống quản lý nguồn, trách nhiệm ở phía dịch vụ đó vẫn tồn tại.

Tính năng template đem lại trải nghiệm tốt khi mỗi thành phần có hợp đồng rõ: tham số hợp lệ, quyền cần thiết, lỗi trả về, kết quả đầu ra và các bước khôi phục. Muốn tự phục vụ ở quy mô lớn cần thêm quản trị vòng đời, ownership, khả năng lặp lại có kiểm soát và xử lý tạo tài nguyên dở dang.

### TechDocs: kiến thức ở gần mã nguồn

TechDocs biến tài liệu Markdown được quản lý cùng code thành trang tài liệu có thể tìm trong Backstage. Tài liệu có thể mô tả cách vận hành, hợp đồng API, quy trình xử lý sự cố và golden paths. Bản thân TechDocs không thực thi pipeline; tài liệu có ích khi được duy trì và liên kết với dịch vụ đúng chủ sở hữu.

### Plugins: hợp nhất trải nghiệm, không thay thế hệ thống nguồn

Plugin có thể trình bày trạng thái CI, Kubernetes, cảnh báo hoặc sự cố ngay trong trang Catalog. Một plugin khác có thể cho phép phát lệnh có kiểm soát. Dù dữ liệu hiện trên portal, **nguồn đáng tin cậy cho kết quả** thường vẫn là hệ thống đã thực hiện công việc. Khi thiết kế plugin cần chỉ rõ quyền truy cập, nguồn dữ liệu, độ trễ đồng bộ, xử lý lỗi và đường dẫn để xem chi tiết ở hệ thống nguồn.

## 6. Ranh giới tin cậy và phân quyền

Portal làm giảm số bước thao tác, đồng thời tập trung nhiều quyền năng vào một điểm tiếp cận. Vì vậy cần bảo đảm quyền được kiểm tra tại nơi thao tác thật sự diễn ra.

1. **Xác thực danh tính:** xác định người dùng và ánh xạ danh tính/nhóm thông qua cơ chế của tổ chức. Đăng nhập vào Backstage không tự động đồng nghĩa đã được cấp quyền trên cloud hoặc cluster.
2. **Ủy quyền theo hành động và tài nguyên:** kiểm tra người dùng có được tạo repository, triển khai vào production hay xem secrets hay không. Sử dụng Backstage permission framework ở chức năng được hỗ trợ và kiểm tra tiếp tại API đích.
3. **Đặc quyền tối thiểu:** token của action, runner và service account chỉ có quyền phù hợp; tránh token dùng chung có toàn quyền cloud. Secrets đặt ở secret manager hoặc cơ chế bí mật được hỗ trợ, không đưa vào Catalog annotations hay log.
4. **Dấu vết kiểm toán:** liên kết request, người yêu cầu, phê duyệt, task ID, CI run, deployment revision và tài nguyên được thay đổi để truy vết sự cố.
5. **Thao tác lâu và thất bại một phần:** thiết kế trạng thái *queued/running/succeeded/failed*, timeout, retry có kiểm soát, idempotency và hướng dẫn khắc phục. Tạo repository thành công nhưng cấp database thất bại là kết quả **một phần**, không thể báo “đã tạo dịch vụ đầy đủ”.
6. **Luồng thay đổi quan trọng:** dùng policy, review, approvals hoặc GitOps khi phù hợp; tránh thiết kế nút trên portal có thể bỏ qua các kiểm soát của pipeline và hạ tầng.

Ví dụ: Một lập trình viên có thể xem dịch vụ *payment-api* trong Catalog nhưng chưa có quyền triển khai production. Portal có thể hiện nút yêu cầu triển khai, song Backend Scaffolder/platform API và CD system phải từ chối thao tác khi thiếu quyền phù hợp. Không nên chỉ ẩn nút ở frontend rồi coi đó là bảo mật.

## 7. Ai sở hữu nguồn sự thật?

Thuật ngữ *source of truth* phải đi cùng **loại thông tin** được hỏi. Portal thường tổng hợp dữ liệu, có cache hoặc đồng bộ theo chu kỳ; dữ liệu hiển thị có thể trễ.

| Câu hỏi | Nguồn cần kiểm tra | Vai trò của Backstage |
| --- | --- | --- |
| Dịch vụ này được đăng ký với tên và owner nào? | Nguồn định nghĩa entity, quy trình xử lý Catalog | Index, hiển thị metadata và quan hệ |
| Mã đang nằm ở commit nào? | Git repository | Mở liên kết và hiển thị thông tin tích hợp |
| Build nào đã tạo image? | CI system, artifact registry | Dẫn đến log và artifact |
| Cluster đang chạy phiên bản nào? | CD system, Kubernetes API | Hiển thị tình trạng do plugin lấy về |
| Ai được quyền deploy production? | IAM, policy engine và hệ thống triển khai | Thể hiện hoặc thực thi các kiểm tra đã tích hợp |
| Sự cố ảnh hưởng người dùng đến đâu? | Observability, alerting, incident system | Cung cấp cửa sổ quan sát, liên kết và bối cảnh |

Do đó, thiết kế tốt cần chỉ ra nguồn dữ liệu, chu kỳ cập nhật và trạng thái “không xác định”. Một trang màu xanh trong portal không thay thế được phép kiểm tra deployment revision, readiness hoặc chỉ số sức khỏe thích hợp.

## 8. Nhận diện ranh giới qua các tình huống

**Tình huống A — “Chúng tôi đã cài Backstage, vậy đã có IDP chưa?”**

Chưa thể kết luận. Nếu Backstage chỉ liệt kê repository và wiki, tổ chức đã có developer portal hữu ích. Để có IDP, cần xác định những khả năng tự phục vụ nào được cung cấp thực chất, tiêu chuẩn được tự động áp dụng ra sao, ai vận hành chúng và người dùng nhận được kết quả theo hợp đồng nào.

**Tình huống B — “Nhấn Deploy trên Backstage thì Backstage là công cụ triển khai?”**

Không nhất thiết. Plugin có thể gửi request đến hệ thống release; Scaffolder có thể chạy action ở backend; Argo CD hoặc một pipeline sau đó điều khiển triển khai. Muốn biết ai thực thi, hãy theo request ID đến log, tài nguyên và trạng thái ở từng hệ thống.

**Tình huống C — “Đã khai spec.owner trong Catalog thì đã phân quyền xong?”**

Không. Owner là quan hệ chịu trách nhiệm. Phân quyền cần danh tính, policy và kiểm tra ở backend/đích. Thay đổi metadata không được dùng như con đường tự cấp quyền nhạy cảm.

**Tình huống D — “Đã thấy pipeline thành công là ứng dụng chạy ổn?”**

Chưa đủ. CI thành công có thể chỉ chứng minh build/test đạt. CD đã sync có thể chưa chứng minh readiness; readiness tốt chưa bảo đảm các chỉ số nghiệp vụ đạt kỳ vọng. Đối chiếu kết quả ở từng lớp.

**Tình huống E — “Có thể xây IDP mà không dùng Backstage?”**

Có. Nền tảng có thể cung cấp CLI, API, GitOps và tài liệu với trải nghiệm tự phục vụ riêng. Backstage là một lựa chọn mạnh để xây portal thống nhất bên trên các năng lực này, không phải điều kiện bắt buộc cho platform engineering.

**Tình huống F — “Portal có cần kết nối trực tiếp tới mọi hệ thống?”**

Không nhất thiết. Nhiều tổ chức chọn platform APIs hoặc backend tích hợp chuyên trách để gom policy, kiểm soát credentials và chuẩn hóa lỗi; các tích hợp khác có thể gọi API nguồn trực tiếp. Quyết định phụ thuộc mức độ tái sử dụng, bảo mật, vận hành và độ phức tạp.

## 9. Cách phân rã khi thiết kế một năng lực tự phục vụ mới

Khi nhận yêu cầu “tự cấp môi trường preview cho pull request”, hãy trả lời lần lượt:

| Câu hỏi thiết kế | Ví dụ câu trả lời |
| --- | --- |
| Người dùng khám phá ở đâu? | Backstage, mục môi trường tạm; tài liệu trong TechDocs |
| Hợp đồng platform là gì? | Nhận repository/PR, chọn loại môi trường, TTL tối đa, hạn mức chi phí |
| Ai có quyền yêu cầu? | Nhóm sở hữu repo, theo chính sách IAM và hạn mức |
| Công cụ nào thực thi? | CI tạo image, provisioner cấp tài nguyên, CD controller triển khai |
| Thành công được xác định thế nào? | URL trả về; workload ready; smoke test đạt |
| Trạng thái và log nằm ở đâu? | Workflow ID, CI run, deployment và dashboard observability |
| Thu hồi diễn ra thế nào? | Job/controller dọn tài nguyên khi PR đóng hoặc TTL hết |
| Xử lý lỗi giữa chừng ra sao? | Request có trạng thái rõ, hỗ trợ retry an toàn và cleanup |

Đây là cách chuyển một nút bấm thành **sản phẩm platform có thể vận hành**. Portal mang lại trải nghiệm; IDP định nghĩa và duy trì dịch vụ; hệ thống thực thi triển khai và thu hồi tài nguyên.

## 10. Kiểm tra thiết kế và tiêu chí thành công

Không nên đánh giá toàn bộ kiến trúc chỉ bằng số plugin đã cài hoặc số trang tài liệu. Các thước đo hữu ích gồm:

- **Portal:** tỷ lệ dịch vụ có owner hợp lệ và tài liệu tìm được; số lần người dùng tìm đến đúng tài nguyên; tỷ lệ hoàn thành biểu mẫu; mức độ hài lòng với trải nghiệm.
- **Platform:** thời gian từ yêu cầu đến môi trường dùng được; tỷ lệ luồng tự phục vụ thành công; số yêu cầu cần can thiệp thủ công; mức độ sử dụng golden paths; khả năng xử lý sự cố và chi phí.
- **Execution:** pipeline thành công/thất bại; thời gian build và rollout; độ tin cậy của controller; trạng thái tài nguyên; lỗi runtime và thời gian khôi phục.

Cùng một sự cố có thể làm giảm nhiều chỉ số, nhưng cần xác định đúng chủ sở hữu để sửa. Ví dụ, người dùng không tìm thấy template là vấn đề trải nghiệm/khám phá; template gọi API bị từ chối do quota là vấn đề hợp đồng platform hoặc policy; runner ngừng hoạt động là vấn đề tầng thực thi.

## 11. Bài tập ứng dụng

Một doanh nghiệp có Backstage với Catalog, TechDocs và trang “Create Service”. Nút tạo dịch vụ tạo thành công repository trên GitHub, nhưng nhóm phát triển phải tự viết pipeline, xin database qua ticket, gửi tin nhắn nhờ triển khai và không thể theo dõi kết quả từ portal.

Hãy xác định:

1. Những năng lực developer portal nào đã có?
2. Những khả năng nào còn thiếu để hành trình “tạo một dịch vụ chạy được” trở thành tự phục vụ?
3. Từng bước mới sẽ dùng hệ thống thực thi nào và lấy trạng thái từ đâu?
4. Các điểm cần kiểm tra quyền, secrets, phê duyệt và cleanup là gì?

**Gợi ý đối chiếu:** Portal đã có khả năng khám phá, tài liệu và khởi tạo repository. IDP còn cần hợp đồng tạo pipeline/môi trường, provisioning, chính sách, lifecycle và hỗ trợ vận hành. CI/CD, IaC, cloud API và runtime sẽ tạo ra kết quả thực tế; portal cần hiển thị các kết quả ấy qua request ID hoặc liên kết có thể truy vết.

## 12. Ghi nhớ để sử dụng đúng thuật ngữ

- **Developer portal** trả lời người phát triển sẽ tìm hiểu, yêu cầu và theo dõi công việc ở đâu.
- **Internal developer platform** là sản phẩm năng lực chung giúp các nhóm phát triển tự phục vụ theo tiêu chuẩn rõ ràng; portal có thể là một cửa vào của nó.
- **Hệ thống thực thi** là các công cụ và môi trường làm công việc thật, từ build, provisioning đến rollout và chạy workload.
- **Backstage** là framework xây developer portal. Catalog, Templates, TechDocs và plugins giúp kết nối trải nghiệm, nhưng phải thiết kế cả policy, hệ thống thực thi và vòng đời mới có được hành trình tự phục vụ tin cậy.
- **Metadata sở hữu, quyền thao tác và trạng thái runtime** là ba nhóm thông tin khác nhau. Phân biệt đúng giúp kiến trúc rõ trách nhiệm và an toàn hơn.

## Tài liệu tham khảo

1. [Backstage — What is Backstage?](https://backstage.io/docs/overview/what-is-backstage/) — chức năng và mục đích của Backstage.
2. [Backstage — Software Catalog descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — cấu trúc entity và trường owner.
3. [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/) — hành trình template và Scaffolder.
4. [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/) — tài liệu docs as code.
5. [Backstage — Permission framework](https://backstage.io/docs/permissions/overview/) — phân quyền với dữ liệu và hành động.
6. [CNCF TAG App Delivery — Platforms Glossary](https://tag-app-delivery.cncf.io/wgs/platforms/glossary/) — định nghĩa platform, platform engineering và platform team.
