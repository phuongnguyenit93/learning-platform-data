# Backstage là gì và vai trò trong kỹ thuật nền tảng

## 1. Bối cảnh: vì sao cần một cổng thông tin dành cho lập trình viên?

Khi hệ thống chỉ có vài ứng dụng, lập trình viên thường có thể tìm mã nguồn, tài liệu, quy trình triển khai và người phụ trách bằng cách hỏi đồng nghiệp. Nhưng khi tổ chức có hàng chục hoặc hàng trăm dịch vụ, thông tin bị phân tán ở nhiều nơi: GitHub/GitLab lưu mã nguồn; Jenkins, GitHub Actions hoặc GitLab CI chạy pipeline; Kubernetes vận hành workload; công cụ quan sát giữ log và metric; wiki chứa tài liệu; hệ thống quản lý danh tính lưu nhóm người dùng.

Để thay đổi một dịch vụ, kỹ sư có thể phải lần lượt trả lời:

- **Dịch vụ này là gì, đang ở giai đoạn nào và thuộc hệ thống nào?**
- **Đội nào chịu trách nhiệm?** Tìm ai khi có sự cố hoặc cần thay đổi API?
- **Mã nguồn, tài liệu, pipeline, dashboard và môi trường chạy ở đâu?**
- **Muốn tạo một dịch vụ mới đúng tiêu chuẩn công ty thì bắt đầu từ đâu?**
- **Làm thế nào để tiếp cận công cụ mà không cần thuộc lòng cấu trúc hạ tầng?**

Việc tự tìm đáp án cho những câu hỏi trên tạo ra *cognitive load* (gánh nặng nhận thức) và kéo dài thời gian từ ý tưởng đến khi phần mềm sẵn sàng sử dụng. Kỹ thuật nền tảng (*platform engineering*) tìm cách giải quyết vấn đề này bằng một nền tảng nội bộ có giao diện, quy ước và quy trình tự phục vụ thống nhất.

**Backstage** là một framework mã nguồn mở để xây dựng **developer portal** (cổng thông tin lập trình viên) và thường được dùng làm lớp trải nghiệm của **Internal Developer Platform (IDP)**. Backstage khởi nguồn từ Spotify và được phát triển như một dự án mã nguồn mở. Thay vì buộc người dùng mở từng hệ thống rời rạc, Backstage cung cấp một điểm vào để tìm phần mềm, hiểu quyền sở hữu, tạo dự án theo mẫu, đọc tài liệu và đi tới các công cụ vận hành.

> **Ý chính:** Backstage là khung xây dựng cổng thông tin và trải nghiệm tự phục vụ cho đội phát triển. Nó kết nối thông tin và quy trình của các công cụ sẵn có; việc cấp phát hạ tầng, triển khai ứng dụng hoặc cấp quyền thật sự vẫn do những hệ thống được tích hợp thực hiện theo cấu hình và chính sách của tổ chức.

Trong phạm vi module **DEVOPS_BACKSTAGE**, chúng ta sẽ dùng Backstage để tìm hiểu cách kết hợp Software Catalog, metadata về quyền sở hữu, Software Templates và TechDocs; sau đó mở rộng bằng plugin, tích hợp DevOps, quản lý danh tính và vận hành portal an toàn.

## 2. Backstage nằm ở đâu trong hệ thống platform engineering?

Một IDP thường bao gồm nhiều thành phần: các mẫu dự án chuẩn, dịch vụ CI/CD, Infrastructure as Code (IaC), Kubernetes hoặc nền tảng runtime, hệ thống quản lý bí mật, quan sát, chính sách bảo mật và giao diện dành cho người phát triển. Backstage phù hợp với vai trò **lớp tương tác và khám phá** của IDP.

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| Developer portal | Đưa ra giao diện thống nhất để tìm kiếm, xem thông tin và bắt đầu thao tác | Backstage |
| Software catalog | Mô tả phần mềm, nhóm sở hữu và quan hệ giữa các thực thể | Component, API, System, Group |
| Tự động hóa nền tảng | Thực hiện thao tác kỹ thuật theo quy trình đã chuẩn hóa | CI/CD, Terraform, Kubernetes, API nội bộ |
| Hạ tầng/runtime | Lưu trữ, triển khai và vận hành ứng dụng | Cloud, cluster, database |
| Danh tính và kiểm soát truy cập | Xác thực người dùng, cấp quyền và thực thi chính sách | SSO/OIDC, permission policy, quyền tại hệ thống đích |
| Quan sát | Cung cấp trạng thái hệ thống và bằng chứng vận hành | Metrics, logs, traces, cảnh báo |

Ví dụ, nút “Tạo dịch vụ Spring Boot” trên Backstage có thể kích hoạt một Software Template. Template gọi các action để tạo repository, đưa mã nguồn mẫu vào Git, đăng ký dịch vụ vào Catalog và kích hoạt pipeline; hệ thống Git/CI/CD và công cụ hạ tầng thực hiện các công việc tương ứng. Backstage **điều phối điểm bắt đầu và hiển thị kết quả**, không tự thay thế toàn bộ các hệ thống phía sau.

### Vai trò của ba nhóm người dùng

| Nhóm | Backstage giúp gì? | Họ vẫn chịu trách nhiệm điều gì? |
| --- | --- | --- |
| Lập trình viên ứng dụng | Tìm dịch vụ, tra owner, xem tài liệu, dùng template, theo dõi liên kết tới pipeline hoặc workload | Thiết kế, viết, kiểm thử và vận hành phần mềm của nhóm |
| Đội platform engineering | Cung cấp “đường đi chuẩn” (*golden path*), tích hợp công cụ, định nghĩa metadata, xây dựng plugin và template | Duy trì nền tảng, tiêu chuẩn kỹ thuật, khả năng tự phục vụ |
| SRE/DevOps/bảo mật | Dễ khám phá mối liên hệ giữa dịch vụ, nhóm, triển khai, dashboard và quy trình | Thiết lập và thực thi chính sách ở công cụ đích, giám sát và ứng phó sự cố |

Một golden path có thể là: “Tạo service Java/Spring Boot với cấu trúc thư mục chuẩn, pipeline kiểm thử, Dockerfile, cấu hình triển khai, tài liệu ban đầu và metadata sở hữu”. Backstage biến con đường đó thành một quy trình mà lập trình viên có thể khởi tạo qua biểu mẫu.

## 3. Bốn năng lực nền tảng của Backstage

### 3.1. Software Catalog: biết tổ chức đang sở hữu những gì

**Software Catalog** quản lý bản ghi mô tả các tài sản phần mềm và quan hệ giữa chúng. Backstage gọi mỗi bản ghi là một **entity**. Các loại thường gặp gồm:

| Kind | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `Component` | Đơn vị phần mềm có thể phát triển, triển khai hoặc phát hành | `payment-api`, ứng dụng web, thư viện |
| `API` | Giao diện mà hệ thống cung cấp hoặc sử dụng | REST/OpenAPI, GraphQL, gRPC |
| `Resource` | Tài nguyên hạ tầng liên quan đến phần mềm | Database, bucket, queue |
| `System` | Tập hợp component và resource cùng phục vụ một khả năng | `payment-platform` |
| `Domain` | Miền nghiệp vụ nhóm các system | `commerce` |
| `Group` / `User` | Đơn vị tổ chức và người dùng | `team-payments`, tài khoản nhân sự |
| `Template` | Mẫu tạo thành phần mới qua Scaffolder | `spring-service-template` |

Metadata phổ biến bao gồm tên, mô tả, nhãn, loại, vòng đời, owner, system và liên kết. Các quan hệ như “component thuộc system”, “nhóm sở hữu component”, “component cung cấp API” giúp việc khám phá có ngữ cảnh hơn một danh sách repository đơn thuần.

Backstage thường nhận metadata từ các tệp YAML được lưu cùng mã nguồn và được đăng ký hoặc khám phá qua tích hợp với kho Git. Tên tệp khuyến nghị là `catalog-info.yaml`. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Dịch vụ xử lý thanh toán
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://git.example.com/acme/payment-api
      title: Source repository
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: payment-platform
  providesApis:
    - api:default/payment-api
~~~

**Đọc ví dụ theo từng phần:**

1. `apiVersion` và `kind` xác định đây là thực thể Component theo định dạng của Backstage.
2. `metadata.name` là tên nhận diện component; `description`, `tags` và `links` hỗ trợ tìm kiếm và dẫn tới tài nguyên liên quan.
3. `spec.type: service` cho biết đơn vị phần mềm là dịch vụ; `lifecycle: production` mô tả vòng đời. Các giá trị lifecycle/type cần được tổ chức quy ước nhất quán.
4. `spec.owner` trỏ tới nhóm phụ trách; `spec.system` liên kết đến system; `providesApis` biểu diễn API mà component cung cấp.
5. Annotation `backstage.io/techdocs-ref: dir:.` cho phép TechDocs xác định vị trí nguồn tài liệu, nhưng còn cần cấu hình và dữ liệu tài liệu tương ứng mới hiển thị được.

Để quan hệ owner/system/API được giải quyết đầy đủ, các entity tương ứng phải tồn tại hoặc được nạp vào Catalog. Metadata này được dùng để **mô tả và khám phá**. Ví dụ, owner trong Catalog không mặc nhiên cấp quyền truy cập repository, cluster hay tài khoản cloud; các hệ thống đó có cơ chế phân quyền riêng.

Catalog cũng không tự biết chính xác mọi tài nguyên đang chạy trong toàn bộ môi trường. Chất lượng thông tin phụ thuộc vào nguồn metadata, cơ chế đồng bộ, quy trình đăng ký và cách đội phát triển cập nhật bản ghi khi hệ thống thay đổi.

### 3.2. Software Templates: tạo dịch vụ qua quy trình tự phục vụ

**Software Templates**, được hiện thực qua **Scaffolder**, cho phép đội platform cung cấp biểu mẫu tạo phần mềm mới. Người dùng nhập thông tin như tên dịch vụ, nhóm sở hữu, vị trí repository hoặc loại runtime; Backstage chạy một chuỗi **action** được khai báo trong template.

Một template tối giản có thể bắt đầu như sau:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-service
  title: Tạo dịch vụ Spring Boot
  description: Khởi tạo mã nguồn theo chuẩn đội platform
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin dịch vụ
      required:
        - name
      properties:
        name:
          title: Tên dịch vụ
          type: string
  steps:
    - id: generate
      name: Sinh bộ khung
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
~~~

Đây là **đoạn minh họa** cho cấu trúc template: biểu mẫu nhập dữ liệu và một action lấy bộ khung mã nguồn. Để thành quy trình sử dụng được, tổ chức cần cung cấp thư mục `skeleton`, các action/tích hợp tương ứng và thường bổ sung bước xuất bản repository (`publish:*`), đăng ký Catalog (`catalog:register`), cùng chính sách cấp quyền và xử lý lỗi.

Lợi ích của Software Templates là đưa quy ước vào trải nghiệm thực hành: tên repository, cấu trúc project, unit test, dependency chuẩn, kiểm tra bảo mật, README, `catalog-info.yaml`, tài liệu ban đầu và pipeline có thể được chuẩn hóa ngay khi khởi tạo. **Template chỉ tự động hóa những bước đã được cấu hình và cho phép thực hiện**; nó không bảo đảm mọi môi trường hoặc resource sẽ tự xuất hiện.

### 3.3. TechDocs: tài liệu nằm cùng vòng đời mã nguồn

**TechDocs** cung cấp cách xuất bản và đọc tài liệu kỹ thuật theo mô hình *docs like code*. Nhóm phát triển viết Markdown trong repository, quản lý thay đổi qua commit và pull request giống như code, sau đó quá trình sinh/xuất bản tài liệu đưa nội dung vào Backstage.

Một repository có thể chứa:

~~~text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   └── runbook.md
└── src/
~~~

- `catalog-info.yaml` khai báo thực thể và tham chiếu nguồn TechDocs.
- `mkdocs.yml` xác định cấu hình trang tài liệu; thư mục `docs/` giữ nội dung Markdown.
- Pipeline hoặc cơ chế được tổ chức cấu hình sẽ build và xuất bản site TechDocs; Backstage hiển thị trang khi nguồn và nơi lưu trữ tài liệu sẵn sàng.

Người dùng có thể đi từ một component trong Catalog sang tài liệu kiến trúc, hướng dẫn chạy local, hợp đồng API và runbook. Cách này giúp mã nguồn, tài liệu và lịch sử thay đổi được xem xét trong cùng quy trình review. Tuy nhiên, **TechDocs không tự viết hoặc bảo đảm tài liệu luôn đúng**: vẫn cần owner và quy trình cập nhật khi kiến trúc hoặc vận hành thay đổi.

### 3.4. Plugin: mở rộng portal bằng công cụ của tổ chức

Backstage có kiến trúc plugin để bổ sung màn hình và chức năng mà từng tổ chức cần. Ví dụ:

- Plugin CI/CD có thể hiển thị pipeline, build, lần chạy gần đây hoặc liên kết tới công cụ CI.
- Plugin Kubernetes có thể cho thấy các đối tượng hoặc workload liên quan đến component nếu đã cấu hình kết nối và ánh xạ metadata.
- Plugin quan sát hoặc quản lý sự cố có thể liên kết đến dashboard, cảnh báo hay ticket tương ứng.
- Plugin nội bộ có thể trình bày lịch sử triển khai, kiểm tra tuân thủ, yêu cầu tài nguyên hoặc quy trình phê duyệt chuyên biệt.

Ở mức kiến trúc, **frontend plugin** cung cấp trải nghiệm trên trình duyệt; **backend plugin** xử lý API, tích hợp và tác vụ phía server. Trong backend system hiện đại, **backend module** có thể mở rộng plugin qua *extension point*, còn các **core service** cung cấp những năng lực dùng chung như cấu hình, logging hoặc database.

Khả năng thực tế của từng plugin phụ thuộc vào phiên bản, cấu hình và tích hợp đã cài. Chỉ cài giao diện plugin chưa đủ để xem hoặc thay đổi dữ liệu hệ thống ngoài: cần endpoint, credential, quyền truy cập và ánh xạ phù hợp.

## 4. Luồng thông tin trong Backstage

Sơ đồ sau mô tả mối quan hệ ở mức khái niệm:

~~~mermaid
flowchart LR
    DEV["Lập trình viên"] --> UI["Backstage portal<br/>Giao diện và frontend plugins"]
    UI --> BE["Backstage backend<br/>Catalog, Scaffolder, Auth, TechDocs, plugins"]
    BE --> GIT["Git/SCM<br/>Mã nguồn, metadata, tài liệu"]
    BE --> AUTO["CI/CD và tự động hóa<br/>IaC, workflow, API nội bộ"]
    BE --> OPS["Hệ thống vận hành<br/>Kubernetes, log, metric, incident"]
    BE --> IAM["SSO/Identity provider<br/>Danh tính và token"]
    AUTO --> RUN["Hạ tầng/runtime<br/>Cloud, cluster, tài nguyên"]
~~~

Backstage có thể đọc dữ liệu từ Git và các hệ thống khác, tạo tác vụ Scaffolder hoặc hiển thị kết quả qua plugin. Không phải mọi kết nối trong sơ đồ đều tự có ngay sau khi cài đặt; đội platform quyết định tích hợp nào cần thiết, cách xác thực, cách cập nhật dữ liệu và trách nhiệm vận hành của từng thành phần.

Một ví dụ thực tế với dịch vụ `payment-api`:

1. **Khám phá:** một lập trình viên tìm `payment-api` trong Catalog, biết dịch vụ thuộc `payment-platform`, owner là `team-payments` và có API liên quan.
2. **Tìm tri thức:** từ trang component, người đó mở TechDocs để đọc kiến trúc và runbook, hoặc mở liên kết tới repository.
3. **Xem vận hành:** nếu đã tích hợp, trang component hiển thị hoặc dẫn tới pipeline, dashboard và các workload Kubernetes liên quan.
4. **Tạo thành phần mới:** khi cần `refund-api`, nhóm chọn Software Template Spring Boot, nhập tên và nhóm sở hữu.
5. **Thực thi:** Scaffolder gọi các action được cài đặt để tạo skeleton, đưa repository lên Git, kích hoạt những workflow cần thiết và đăng ký metadata vào Catalog.
6. **Tiếp tục vòng đời:** nhóm phát triển sửa code, tài liệu và metadata trong Git; CI/CD, runtime và những hệ thống vận hành cập nhật trạng thái theo trách nhiệm riêng của chúng.

Điểm quan trọng là người dùng thao tác qua một luồng dễ khám phá trong khi đội platform vẫn duy trì công cụ chuyên dụng cho build, deploy, cấu hình và quan sát.

## 5. Backstage đem lại giá trị gì cho platform engineering?

### 5.1. Giảm thời gian tìm hiểu và đưa kỹ sư mới vào dự án

Một nhân sự mới có thể bắt đầu từ Catalog để biết hệ thống gồm những phần nào, đội nào sở hữu, nơi nào chứa code và tài liệu, thay vì phụ thuộc vào việc truyền miệng. Điều này đặc biệt hữu ích khi nhiều nhóm cùng xây dựng một sản phẩm hoặc khi kiến trúc theo microservices thay đổi thường xuyên.

### 5.2. Biến tiêu chuẩn thành “đường đi thuận tiện”

Chỉ ban hành tài liệu “hãy tạo service đúng chuẩn” thường chưa đủ. Khi mẫu khởi tạo đã chứa kiểm thử, CI, metadata, bố cục tài liệu và các hook bảo mật, lập trình viên dễ đi theo chuẩn hơn vì công việc thông dụng đã được tự động hóa. Đội platform có thể cập nhật golden path theo nhu cầu tổ chức.

### 5.3. Củng cố trách nhiệm sở hữu

Trường `spec.owner`, quan hệ Group/User và liên kết runbook giúp trả lời ai chịu trách nhiệm về một component. Đây là tiền đề để quản lý chất lượng catalog, quy trình bàn giao, phản ứng sự cố và các hoạt động cải tiến kiến trúc. Tuy nhiên, metadata owner chỉ có giá trị khi được cập nhật và xác minh theo quy trình thực tế.

### 5.4. Cung cấp giao diện thống nhất nhưng giữ công cụ chuyên môn

Backstage có thể đặt ngữ cảnh từ source control, CI/CD, Kubernetes và monitoring cạnh thông tin dịch vụ. Nhóm phát triển không cần ghi nhớ vị trí mọi dashboard. Đội vận hành vẫn có thể sử dụng công cụ chuyên dụng để điều tra sâu, thực thi triển khai hoặc xử lý sự cố.

### 5.5. Tạo nền tảng để mở rộng năng lực tự phục vụ

Sau khi có Catalog và mẫu dự án đáng tin cậy, tổ chức có thể mở rộng các workflow có kiểm soát: yêu cầu database, tạo môi trường thử nghiệm, xin quyền truy cập, đăng ký API hoặc kiểm tra tuân thủ. Với mỗi workflow, phải xác định rõ API thực thi, phân quyền, thời hạn, trách nhiệm phê duyệt và cách xử lý khi thao tác thất bại.

## 6. Danh tính, phân quyền và vận hành an toàn

Một developer portal có thể liên kết với nhiều hệ thống nhạy cảm, vì vậy trải nghiệm thuận tiện phải đi cùng kiểm soát truy cập. Cần phân biệt ba khái niệm:

- **Authentication (xác thực):** xác định người dùng đang đăng nhập; Backstage có thể tích hợp nhà cung cấp danh tính và cấu hình sign-in resolver để ánh xạ danh tính bên ngoài thành thực thể User trong Backstage.
- **Authorization (phân quyền):** quyết định ai được xem hoặc gọi chức năng nào trong Backstage, qua permission framework/policy và khả năng hỗ trợ của các plugin.
- **Quyền tại hệ thống đích:** repository, CI/CD, Kubernetes, cloud và secret store vẫn cần xác thực/phân quyền của riêng chúng; một quyền hiển thị trong Backstage không mặc định chuyển thành quyền ở các hệ thống đó.

Đặc biệt, `spec.owner` trong Catalog mô tả trách nhiệm sở hữu; **không nên dùng riêng trường này làm bằng chứng đủ để cho phép thao tác nhạy cảm**. Một thao tác như tạo repository hoặc truy xuất secret phải đi qua chính sách và credential được kiểm soát ở mọi điểm thực thi liên quan.

Các quyết định thiết kế quan trọng khi đưa portal vào môi trường thực tế:

| Chủ đề | Hướng triển khai |
| --- | --- |
| Đăng nhập | Kết nối SSO/OIDC phù hợp; cấu hình sign-in resolver chính xác, tránh coi cơ chế guest để thử local là giải pháp production |
| Phân quyền | Xác định vai trò, policy, phạm vi hành động Scaffolder và quyền của mỗi plugin/API |
| Secrets và tích hợp | Cất credential ở nơi quản lý bí mật phù hợp, dùng quyền tối thiểu, không đưa token vào code hoặc log |
| Kết nối mạng | Sử dụng HTTPS, giới hạn endpoint và nguồn được backend truy cập, kiểm soát egress và proxy |
| Dữ liệu và tài liệu | Chọn database và nơi lưu TechDocs thích hợp cho production; có backup, phục hồi và lịch đồng bộ |
| Vận hành | Theo dõi lỗi đăng nhập, tình trạng backend, tác vụ template, kết nối ngoài, độ mới metadata và cập nhật phụ thuộc/plugin |
| Quản trị thay đổi | Review template và plugin trước khi đưa vào dùng chung; kiểm thử action có tác động đến tài nguyên thật |

Một Software Template có thể được gọi bởi nhiều người và có quyền thực hiện nhiều tác vụ bên ngoài portal. Cần kiểm tra đầu vào, giới hạn hành động được phép, tránh lộ bí mật qua biến/đầu ra và cân nhắc xử lý bù trừ khi quy trình tạo resource dở dang. Công cụ bên ngoài phải xác thực và phân quyền request theo chính sách tương ứng.

## 7. Khi nào Backstage phù hợp và những hiểu lầm cần tránh

Backstage thường phù hợp khi tổ chức có nhiều repository/dịch vụ, nhiều nhóm phụ trách, bộ công cụ DevOps phân tán và nhu cầu tiêu chuẩn hóa trải nghiệm phát triển. Với nhóm chỉ có một vài dịch vụ và quy trình đơn giản, chi phí duy trì portal, tích hợp plugin và metadata có thể lớn hơn lợi ích ban đầu; nên bắt đầu từ một bài toán cụ thể thay vì triển khai mọi tính năng ngay.

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Cài Backstage là có sẵn toàn bộ inventory hệ thống.” | Catalog cần nguồn metadata, entity provider/đăng ký và quy trình đồng bộ phù hợp. |
| “Có trường owner là đã phân quyền xong.” | Owner là metadata trách nhiệm; authorization cần policy và kiểm tra ở hệ thống thực thi. |
| “Bấm tạo service là Backstage tự cấp phát cloud.” | Template phải gọi action/tích hợp được cấu hình; nền tảng ngoài mới thực hiện việc cấp phát. |
| “Có TechDocs là tài liệu luôn cập nhật.” | Nội dung, quy trình review, build/publish và trách nhiệm bảo trì vẫn do đội sở hữu quyết định. |
| “Plugin nào cũng có quyền và dữ liệu ngay sau cài đặt.” | Plugin cần cấu hình, kết nối, xác thực, phân quyền và thường cần metadata để ánh xạ tài nguyên. |
| “Backstage thay thế Git, CI/CD, Kubernetes và monitoring.” | Backstage kết nối chúng trong một trải nghiệm; công cụ chuyên biệt vẫn thực hiện chức năng cốt lõi. |

Thành công của portal phụ thuộc đồng thời vào **trải nghiệm dễ dùng**, **metadata đáng tin cậy**, **tự động hóa an toàn** và **đội ngũ thực sự sử dụng**. Một Catalog nhiều mục nhưng thiếu owner, liên kết hỏng hoặc tài liệu cũ sẽ làm giảm niềm tin vào cổng thông tin.

## 8. Cách bắt đầu triển khai trong tổ chức

Một lộ trình nhỏ, có thể kiểm chứng, thường hiệu quả hơn việc cố tích hợp toàn bộ công cụ ngay từ đầu:

1. **Chọn tình huống ưu tiên:** ví dụ “kỹ sư mới tìm được owner và tài liệu của service trong vài phút” hoặc “tạo service Spring Boot nhất quán”.
2. **Chuẩn hóa metadata:** thống nhất quy ước đặt tên, owner, system, type, lifecycle và đường dẫn tài liệu; đăng ký một nhóm component mẫu vào Catalog.
3. **Tạo golden path đầu tiên:** một Software Template có mã nguồn mẫu, unit test, pipeline, `catalog-info.yaml` và TechDocs cơ bản.
4. **Tích hợp vừa đủ:** bắt đầu với Git và một pipeline/observability plugin có tác dụng rõ rệt cho nhóm thử nghiệm.
5. **Hoàn thiện kiểm soát:** thiết lập đăng nhập thật, authorization, cách quản lý credential, kiểm toán hành động và quy trình cập nhật plugin/template trước khi mở rộng.
6. **Đo hiệu quả và điều chỉnh:** lấy phản hồi người dùng, sửa các bước gây lỗi, rồi mở rộng cho các nhóm và loại dịch vụ khác.

Một số chỉ số có thể theo dõi là tỷ lệ component có owner hợp lệ, tỷ lệ có tài liệu còn được duy trì, thời gian khởi tạo một service từ template, số lần template thất bại, tỷ lệ đăng ký Catalog, mức độ sử dụng hàng tháng và thời gian nhân sự mới tìm được thông tin cần thiết. Đây là các **chỉ số đề xuất**, cần chọn theo mục tiêu thực của tổ chức; số lượng entity hoặc plugin tự nó không phản ánh chất lượng trải nghiệm.

### Bài thực hành định hướng

Giả sử nhóm đang xây dựng nền tảng thanh toán gồm `payment-api`, `refund-api` và một PostgreSQL database. Hãy phác thảo:

1. Các entity Component, System, Resource, API và Group cần có; chỉ rõ quan hệ owner, system và phụ thuộc giữa chúng.
2. Một `catalog-info.yaml` cho `payment-api` với `spec.owner`, `spec.lifecycle`, `spec.system` và liên kết TechDocs phù hợp.
3. Các trường mà template “Tạo Spring Boot Service” cần hỏi, những action cần tích hợp và điểm nào cần kiểm tra quyền.
4. Các tài liệu kỹ thuật tối thiểu: tổng quan, cách chạy local, API contract và runbook.
5. Hai kết quả đo được để biết portal thực sự giúp nhóm phát triển làm việc nhanh hơn hoặc dễ tìm thông tin hơn.

**Kết quả mong đợi:** người học có thể giải thích Backstage là gì, phân biệt Catalog – Software Templates – TechDocs – plugin, mô tả cách Backstage phối hợp với công cụ DevOps và chỉ ra trách nhiệm bảo mật/vận hành khi đưa cổng thông tin lập trình viên vào thực tế.

## Tài liệu tham khảo

- [Backstage – What is Backstage?](https://backstage.io/docs/overview/what-is-backstage/)
- [Backstage – Technical overview](https://backstage.io/docs/overview/technical-overview/)
- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage – Catalog entity descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/) và [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – TechDocs](https://backstage.io/docs/features/techdocs/)
- [Backstage – Backend System](https://backstage.io/docs/backend-system/)
- [Backstage – Sign-in identities and resolvers](https://backstage.io/docs/auth/identity-resolver/)
