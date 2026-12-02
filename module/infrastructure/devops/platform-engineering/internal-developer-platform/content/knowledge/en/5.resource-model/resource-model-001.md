# Định nghĩa dịch vụ, thành phần, hệ thống, tài nguyên và môi trường

Trong một **Internal Developer Platform (IDP)**, lập trình viên cần trả lời được những câu hỏi rất thực tế: “Tôi đang phát triển phần nào của sản phẩm?”, “Ai chịu trách nhiệm vận hành?”, “Ứng dụng này cần cơ sở dữ liệu gì?”, “Phiên bản nào đang chạy ở production?” và “Tôi có thể tự tạo môi trường thử nghiệm mà vẫn tuân thủ chính sách của tổ chức không?”. Một mô hình tài nguyên thống nhất giúp nền tảng trả lời những câu hỏi ấy bằng dữ liệu có cấu trúc, thay vì ghép nối thủ công thông tin từ repository, pipeline, Kubernetes, tài khoản đám mây và tài liệu rời rạc.

Bài học này tập trung vào năm khái niệm nền tảng của **mô hình tài nguyên**: **hệ thống (system)**, **dịch vụ (service)**, **thành phần (component)**, **tài nguyên (resource)** và **môi trường (environment)**. Đây là phần lõi để thiết kế service catalog, template và các API tự phục vụ cho việc tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn (golden path). Tên gọi và ranh giới cụ thể có thể khác nhau giữa các tổ chức; điều quan trọng là thống nhất định nghĩa, quan hệ và vòng đời cho chính IDP đang xây dựng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt năm đối tượng và giải thích vì sao chúng không nên bị gộp thành một loại bản ghi “ứng dụng”.
2. Mô hình hóa một chức năng nghiệp vụ thành hệ thống, dịch vụ, thành phần, các phụ thuộc tài nguyên và các môi trường thực thi.
3. Phân biệt **định nghĩa logic** với **thể hiện thực tế** đã được cấp phát hoặc triển khai.
4. Phác thảo cách service catalog, self-service API, quy trình cấp hạ tầng và hệ thống triển khai cùng dùng một mô hình dữ liệu.
5. Nhận diện những lỗi thiết kế thường gặp: trùng lặp đối tượng, thiếu owner, nhầm tên môi trường với cụm hạ tầng, hoặc nhầm trạng thái đã tạo với trạng thái sẵn sàng.

## 2. Vì sao IDP cần mô hình chung?

Giả sử nhóm phát triển sản phẩm cho thuê có một repository chứa API đặt chỗ và một worker gửi thông báo. Nhóm dùng PostgreSQL để lưu đơn đặt chỗ, một hàng đợi cho tác vụ bất đồng bộ và chạy hệ thống trên ba môi trường dev, staging, production.

Nếu mỗi công cụ có cách gọi khác nhau, một thao tác đơn giản như “triển khai API đặt chỗ lên staging” có thể đòi hỏi lập trình viên tự suy ra:

- Repository nào chứa mã của API, mã nào thuộc worker?
- API và worker nằm trong cùng một dịch vụ nghiệp vụ hay là hai dịch vụ độc lập?
- Cơ sở dữ liệu staging nằm ở đâu, ai có quyền tạo và quản trị nó?
- Cấu hình và quyền truy cập nào được phép dùng ở staging?
- Sau khi triển khai, tìm phiên bản, endpoint, log và người hỗ trợ ở đâu?

IDP đóng vai trò **sản phẩm nội bộ** khi cho phép nhóm phát triển diễn đạt *ý định* theo ngôn ngữ thống nhất, còn nền tảng chuyển ý định đó thành thao tác có kiểm soát. Mô hình chung đóng vai trò “hợp đồng dữ liệu” cho các giao diện và bộ điều khiển phía sau.

Sự phân biệt quan trọng:

- **Mô hình logic** mô tả sản phẩm có những đối tượng nào, ý nghĩa của chúng và quan hệ giữa chúng.
- **Trạng thái mong muốn** mô tả tổ chức muốn đối tượng tồn tại với cấu hình gì.
- **Trạng thái thực tế** phản ánh những gì các hệ thống hạ tầng và triển khai đã tạo được, cùng tình trạng hoạt động tại thời điểm quan sát.

Chẳng hạn, “dịch vụ booking cần PostgreSQL ở staging” là ý định. “Database instance đã tạo nhưng chưa cấp quyền truy cập” là trạng thái thực tế chưa đạt yêu cầu. Một IDP tốt hiển thị được cả hai.

## 3. Năm đối tượng cốt lõi

| Đối tượng | Câu hỏi mà nó trả lời | Ví dụ trong sản phẩm cho thuê | Không nên nhầm với |
| --- | --- | --- | --- |
| **Hệ thống (System)** | Năng lực hoặc ranh giới nghiệp vụ nào đang được quản lý? | Hệ thống quản lý đặt chỗ | Một cluster, một repository hoặc một môi trường |
| **Dịch vụ (Service)** | Năng lực phần mềm nào được cung cấp cho đối tượng sử dụng khác? | Dịch vụ đặt chỗ, cung cấp HTTP API và phát sự kiện | Một tiến trình/container riêng lẻ |
| **Thành phần (Component)** | Đơn vị mã nguồn/tạo tác nào tạo nên dịch vụ và có thể xây dựng, phát hành hoặc triển khai? | <code>booking-api</code>, <code>booking-worker</code> | Toàn bộ dịch vụ nghiệp vụ |
| **Tài nguyên (Resource)** | Phụ thuộc kỹ thuật hoặc năng lực hạ tầng nào cần được cung cấp/quản lý? | PostgreSQL, hàng đợi sự kiện, object storage | Dịch vụ nghiệp vụ sử dụng nó |
| **Môi trường (Environment)** | Phạm vi thực thi có cấu hình, quyền và chính sách nào? | <code>dev</code>, <code>staging</code>, <code>production</code> | Region, namespace hoặc cluster cụ thể |

Bảng trên là **quy ước đề xuất** cho một IDP hướng tới self-service. Một số catalog hiện có dùng từ “component” cho thứ mà nhóm khác gọi là “service”; Kubernetes còn có đối tượng riêng tên <code>Service</code>. Khi tích hợp, cần xác định rõ **nghĩa của thực thể trong IDP**, không suy luận từ việc hai công cụ dùng cùng một từ.

### 3.1. Hệ thống (System): ranh giới năng lực

**System** là nhóm năng lực phần mềm phục vụ một mục tiêu nghiệp vụ hoặc một phạm vi sản phẩm tương đối ổn định. Nó giúp người dùng điều hướng catalog theo mục đích: đặt chỗ, quản lý thanh toán, tìm kiếm tài sản, quản trị tài khoản.

Ví dụ, hệ thống **Quản lý đặt chỗ** có thể chứa:

- Dịch vụ tiếp nhận và kiểm tra yêu cầu đặt chỗ.
- Dịch vụ quản lý trạng thái thanh toán.
- Dịch vụ thông báo về lịch thuê.

System hữu ích cho việc tập hợp tài liệu kiến trúc, người chịu trách nhiệm, dịch vụ liên quan, rủi ro và trạng thái vận hành ở cấp năng lực. Nó thường tồn tại lâu hơn một repository hoặc một lần triển khai.

**Ranh giới cần làm rõ:** system có thể phụ thuộc system khác, nhưng việc gọi API của dịch vụ thuộc system khác **không tự động biến** dịch vụ đó thành thành viên của system hiện tại. Quan hệ **thuộc về** và **phụ thuộc vào** là hai loại quan hệ khác nhau.

**Dấu hiệu nên tạo system riêng:** có phạm vi nghiệp vụ rõ ràng, người chịu trách nhiệm ở cấp năng lực, tập dịch vụ liên kết và nhu cầu quản trị vòng đời riêng. Không nên tạo một system mới chỉ vì có thêm một namespace.

### 3.2. Dịch vụ (Service): năng lực phần mềm có hợp đồng sử dụng

**Service** biểu diễn một năng lực phần mềm mà hệ thống khác, người dùng hoặc thành phần nội bộ có thể sử dụng thông qua một **hợp đồng** tương đối ổn định: HTTP API, RPC, thông điệp sự kiện, tác vụ theo lịch hoặc giao diện chức năng.

Đối với service, catalog nên trả lời:

- Nó làm gì, ai sử dụng và thuộc system nào?
- Nhóm nào chịu trách nhiệm thay đổi và vận hành?
- Hợp đồng tương tác, tài liệu, phụ thuộc và kỳ vọng hoạt động là gì?
- Service đang được triển khai ở những môi trường nào và tình trạng ra sao?

Một service **không bắt buộc** phải có địa chỉ HTTP. Ví dụ, dịch vụ phân phối thông báo có thể nhận sự kiện và phát email mà không cung cấp API công khai. Ngược lại, một hệ thống lớn không nên được xem là một service duy nhất chỉ vì toàn bộ mã nằm trong một repository.

**Tiêu chí tách service:** cân nhắc trách nhiệm nghiệp vụ, giao diện tiêu thụ độc lập, khả năng phát hành/vận hành độc lập và quyền sở hữu. Không nên tách chỉ vì muốn “mỗi container là một microservice”.

Trong ví dụ xuyên suốt, **booking** là service chịu trách nhiệm nhận yêu cầu, kiểm tra điều kiện và ghi nhận đơn đặt chỗ.

### 3.3. Thành phần (Component): đơn vị thực thi công việc kỹ thuật

**Component** là một đơn vị phần mềm có nguồn gốc và vòng đời kỹ thuật nhận diện được: mã nguồn, quá trình build, tạo tác, kiểm thử hoặc phương thức triển khai. Tuỳ chuẩn của tổ chức, component có thể là API, worker, web frontend, job định kỳ hay thư viện dùng chung.

Service **booking** có thể được thực hiện bởi:

- **booking-api**: tiếp nhận yêu cầu HTTP, xác thực đầu vào và tạo đơn.
- **booking-worker**: xử lý sự kiện đặt chỗ, phát thông báo và cập nhật tác vụ bất đồng bộ.

Hai component trên có thể ở chung hoặc khác repository, dùng cùng hoặc khác pipeline, phát hành cùng hoặc khác nhịp. Việc xác định component cho phép catalog nối từ một chức năng nghiệp vụ đến đúng tạo tác chạy thực tế, mã nguồn, pipeline và thông tin triển khai.

Đừng mặc định quan hệ service–component luôn là một-một. Một service có thể gồm nhiều component; ngược lại, một thư viện dùng chung không nên được gán thành “dịch vụ đang chạy” chỉ vì nhiều service phụ thuộc nó. Với thành phần dùng chung, nên mô tả rõ nó là **package/library** và thể hiện quan hệ phụ thuộc với các service sử dụng.

**Phân biệt nhanh:** thay đổi *hợp đồng nghiệp vụ* thường được nói ở cấp service; thay đổi *mã nguồn, image hoặc job* thường được thực hiện ở cấp component. Hai thay đổi có thể xảy ra cùng lúc nhưng không phải cùng một đối tượng.

### 3.4. Tài nguyên (Resource): phụ thuộc cần được cung cấp và quản lý

**Resource** là một năng lực hạ tầng hoặc dịch vụ kỹ thuật mà workload sử dụng: cơ sở dữ liệu, hàng đợi, bucket lưu trữ, cache, tài khoản dịch vụ, chứng chỉ, quota, hoặc một dịch vụ managed bên ngoài. Trong IDP, “resource” ở đây là **khái niệm mô hình hóa phụ thuộc**, không nhất thiết là một loại tài nguyên cụ thể của Kubernetes hay nhà cung cấp cloud.

Nên phân biệt hai lớp:

1. **Nhu cầu/tài nguyên logic**: “booking cần một PostgreSQL với lớp dịch vụ phù hợp và bộ quy tắc backup”.
2. **Thể hiện tài nguyên được cấp phát**: database cụ thể, định danh do nhà cung cấp cấp, vùng triển khai, endpoint, trạng thái, thời hạn và cấu hình đã áp dụng.

Sự phân biệt này giúp developer yêu cầu “database cho staging” mà không cần tự chọn toàn bộ lệnh tạo database, subnet, backup hoặc thủ tục truy cập. Platform có thể dùng template, policy và bộ điều khiển cấp phát để thực hiện.

Resource có thể:

- **Dedicated**: một instance riêng cho service hoặc team.
- **Shared**: nhiều service cùng sử dụng một instance, nhưng có quota, isolation và trách nhiệm quản lý rõ.
- **Managed external**: nền tảng không trực tiếp tạo, nhưng quản lý liên kết, chính sách truy cập và trạng thái tích hợp.

**Không ghi secrets trực tiếp vào catalog.** Catalog có thể chứa tham chiếu đến cơ chế cấp secret hoặc một binding đã được cho phép; giá trị mật khẩu/token nằm trong hệ thống quản lý bí mật phù hợp.

### 3.5. Môi trường (Environment): ranh giới chạy và chính sách

**Environment** là một phạm vi triển khai có mục đích, cấu hình, quyền truy cập và quy tắc vận hành xác định. Ví dụ:

| Môi trường | Mục đích | Đặc trưng thường gặp |
| --- | --- | --- |
| **dev** | Thử nghiệm nhanh khi phát triển | Dữ liệu giả lập, chi phí thấp, có thể tự tạo/hủy |
| **staging** | Kiểm chứng tích hợp và quá trình phát hành | Cấu hình gần production, kiểm thử hợp đồng và migration |
| **production** | Phục vụ người dùng thực | Quyền chặt chẽ, giám sát, backup, quy trình thay đổi được kiểm soát |

Đây là quy ước thường gặp, **không phải định nghĩa bất biến**. Tổ chức có thể thêm preview, sandbox, performance-test hoặc môi trường riêng theo khách hàng.

Một môi trường **không đồng nghĩa** một cluster, namespace, tài khoản cloud hay region. Production có thể trải trên nhiều cluster; một cluster dùng chung có thể chứa nhiều môi trường logic nếu isolation đáp ứng chính sách. Mô hình môi trường nên mô tả **ranh giới về mục đích và quản trị**, còn ánh xạ sang hạ tầng vật lý thuộc lớp triển khai.

Environment tạo ngữ cảnh để trả lời: *component phiên bản nào được chạy ở đây, nó được liên kết với resource instance nào, quy tắc nào đang áp dụng?*

## 4. Các quan hệ kết nối năm đối tượng

Năm loại đối tượng không phải năm danh sách độc lập. Giá trị của mô hình đến từ **quan hệ có kiểu và có ý nghĩa**.

~~~mermaid
flowchart TD
    SYS["Hệ thống: Quản lý đặt chỗ"] -->|"bao gồm"| SVC["Dịch vụ: booking"]
    SVC -->|"được hiện thực bởi"| API["Thành phần: booking-api"]
    SVC -->|"được hiện thực bởi"| WORKER["Thành phần: booking-worker"]
    SVC -->|"cần"| DB["Tài nguyên logic: booking-data"]
    SVC -->|"cần"| MQ["Tài nguyên logic: booking-events"]
    API -->|"có bản triển khai tại"| DEP["Deployment: booking-api / staging"]
    STAGE["Môi trường: staging"] -->|"chứa"| DEP
    DB -.->|"cấp phát thành"| DBI["DB instance: booking-data / staging"]
    STAGE -->|"quản lý trong phạm vi"| DBI
    DEP -->|"được liên kết tới"| DBI
~~~

*Deployment* và *resource instance* trong sơ đồ là **đối tượng bổ trợ** để mô tả phần đang chạy. Chúng không thay thế năm khái niệm chính; chúng kết nối định nghĩa logic với hạ tầng và trạng thái thực tế.

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| System **contains** Service | Dịch vụ thuộc phạm vi năng lực nghiệp vụ nào | <code>booking</code> thuộc <code>rental-core</code> |
| Service **implementedBy** Component | Thành phần kỹ thuật hiện thực năng lực nào | <code>booking</code> gồm <code>booking-api</code> và <code>booking-worker</code> |
| Service **requires** Resource | Service cần phụ thuộc kỹ thuật nào | <code>booking</code> cần database và queue |
| Component **deployedTo** Environment | Tạo tác cụ thể được chạy trong phạm vi nào | <code>booking-api</code> chạy ở <code>staging</code> |
| Resource **provisionedIn** Environment | Instance tài nguyên tồn tại trong phạm vi nào | database staging tách database production |
| Deployment **boundTo** Resource instance | Bản triển khai sử dụng instance nào | API staging được cấp quyền vào database staging |

### 4.1. Quan hệ thuộc về khác với quan hệ phụ thuộc

Một dịch vụ có thể thuộc **System A** nhưng gọi dịch vụ của **System B**. Catalog cần lưu cả hai:

- **Member/ownership**: đối tượng được quản lý trong phạm vi nào, ai nhận trách nhiệm.
- **Dependency**: đối tượng cần dịch vụ hoặc tài nguyên nào để thực hiện công việc.

Nếu coi mọi dependency là quan hệ sở hữu, catalog sẽ vô tình có nhiều owner cho cùng một dịch vụ, gây khó khăn trong phân quyền, điều phối sự cố và tính chi phí.

### 4.2. Quan hệ logic khác với binding theo môi trường

Khai báo “booking cần database” chưa nói booking staging sẽ dùng **database instance nào**. Kết nối này được giải quyết khi cấp tài nguyên và triển khai:

- **Logic**: <code>booking → booking-data</code>.
- **Staging**: <code>booking-api@staging → booking-data@staging</code>.
- **Production**: <code>booking-api@production → booking-data@production</code>.

Tách hai lớp giúp cùng một định nghĩa service được dùng nhất quán qua nhiều môi trường, đồng thời tránh việc cấu hình staging vô tình trỏ vào dữ liệu production.

## 5. Ví dụ đặc tả catalog cho một dịch vụ đặt chỗ

Dưới đây là **mã YAML minh họa cho mô hình tự thiết kế**, không phải schema chính thức của Backstage, Kubernetes hay sản phẩm IDP cụ thể. Dùng các đối tượng và tham chiếu này để thảo luận thiết kế; trước khi áp dụng thực tế cần định nghĩa schema, validation, quyền ghi và bộ điều khiển tương ứng.

~~~yaml
apiVersion: idp.example/v1
kind: System
metadata:
  name: rental-core
spec:
  displayName: Quan ly dat cho
  description: Nang luc xu ly yeu cau dat cho
  owner: team-rentals
---
apiVersion: idp.example/v1
kind: Service
metadata:
  name: booking
spec:
  system: rental-core
  owner: team-rentals
  description: Tiep nhan va xu ly don dat cho
  interface:
    type: http-api
    path: /bookings
  components:
    - booking-api
    - booking-worker
  requires:
    - booking-data
    - booking-events
---
apiVersion: idp.example/v1
kind: Component
metadata:
  name: booking-api
spec:
  service: booking
  type: api
  sourceRef: repo:booking/source/api
  artifactType: container-image
---
apiVersion: idp.example/v1
kind: Component
metadata:
  name: booking-worker
spec:
  service: booking
  type: worker
  sourceRef: repo:booking/source/worker
  artifactType: container-image
---
apiVersion: idp.example/v1
kind: Resource
metadata:
  name: booking-data
spec:
  type: relational-database
  engine: postgresql
  owner: team-rentals
  service: booking
  environmentScoped: true
---
apiVersion: idp.example/v1
kind: Resource
metadata:
  name: booking-events
spec:
  type: message-queue
  owner: team-rentals
  service: booking
  environmentScoped: true
---
apiVersion: idp.example/v1
kind: Environment
metadata:
  name: staging
spec:
  purpose: integration-validation
  classification: non-production
  policyProfile: staging-default
~~~

Trong ví dụ:

- **System** nêu nhóm năng lực quản lý đặt chỗ.
- **Service** định nghĩa chức năng và các tham chiếu đến component, resource; nó chưa gắn với một cluster cụ thể.
- **Component** cho biết mã nguồn hoặc tạo tác kỹ thuật cần build/triển khai.
- **Resource** nêu loại phụ thuộc mong muốn, chưa chứa thông tin đăng nhập database.
- **Environment** mô tả chính sách cho staging; việc chọn hạ tầng nào được quyết định qua cơ chế ánh xạ môi trường của platform.

Cần triển khai thêm đối tượng thể hiện, ví dụ:

~~~yaml
# Minh hoa ban ghi do he thong trien khai tao/quan ly
apiVersion: idp.example/v1
kind: Deployment
metadata:
  name: booking-api-staging
spec:
  componentRef: booking-api
  environmentRef: staging
  revision: a1b2c3d
  resourceBindings:
    booking-data: resource-instance:staging/booking-data
status:
  phase: Ready
  observedRevision: a1b2c3d
~~~

Ví dụ này thể hiện một **ảnh chụp trạng thái giả định** sau khi hệ thống triển khai đã đối soát thành công. Ở hệ thống thật, các trường <code>status</code> phải được cập nhật từ nguồn quan sát có thẩm quyền; không cho developer tự đánh dấu <code>Ready</code> bằng cách sửa file. Với dữ liệu thực tế, <code>revision</code> nên là định danh tạo tác bất biến đã được hệ thống build xác thực.

### 5.1. Quy tắc đọc bản ghi cho developer

Khi xem trang service <code>booking</code>, một lập trình viên lý tưởng sẽ truy cập được từ cùng một điểm:

1. **Mục đích**: service làm gì, hợp đồng truy cập và tài liệu ở đâu.
2. **Chủ sở hữu**: nhóm nào nhận yêu cầu hỗ trợ hoặc phối hợp thay đổi.
3. **Mã nguồn và CI**: component nào liên quan, build nào tạo ra tạo tác đang chạy.
4. **Phụ thuộc**: database, queue và service ngoài nào được dùng.
5. **Theo môi trường**: revision, endpoint, resource binding, trạng thái và liên kết quan sát.
6. **Thao tác tự phục vụ**: tạo môi trường, xin tài nguyên, triển khai hoặc thay đổi cấu hình trong quyền cho phép.

Trang catalog có thể chỉ là **một góc nhìn** tổng hợp từ nhiều hệ thống nguồn. Không nên coi mọi trường dữ liệu đều được nhập tay hoặc lưu trùng ở catalog.

## 6. Vòng đời: từ yêu cầu logic đến tài nguyên đang chạy

Mô hình hữu ích khi hỗ trợ được hành động. Một luồng tự phục vụ điển hình:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Portal/API
    participant Catalog as Catalog
    participant Controller as Platform Controller
    participant Infra as Hạ tầng
    participant Delivery as CI/CD
    Dev->>Portal: Tạo service booking từ template
    Portal->>Catalog: Đăng ký system, service, component, owner
    Dev->>Portal: Yêu cầu database trên staging
    Portal->>Controller: Yêu cầu resource theo policy
    Controller->>Infra: Cấp phát và cấu hình database
    Infra-->>Controller: Instance ID và trạng thái
    Controller-->>Catalog: Cập nhật binding và trạng thái
    Dev->>Portal: Triển khai booking-api lên staging
    Portal->>Delivery: Build/triển khai revision đã chọn
    Delivery-->>Catalog: Deployment, revision, kết quả kiểm tra
    Portal-->>Dev: Hiển thị kết quả và đường dẫn quan sát
~~~

**Bước 1 — Khai báo:** template tạo repository và định nghĩa system/service/component với tên hợp lệ, owner và các tham chiếu cần thiết. Catalog kiểm tra sự tồn tại của system và tính nhất quán của quan hệ.

**Bước 2 — Yêu cầu tài nguyên:** developer chọn loại phụ thuộc và environment. Nền tảng kiểm tra quyền, quota, cấu hình được phép và mức dịch vụ.

**Bước 3 — Cấp phát:** bộ điều khiển hoặc workflow tự động thực hiện Infrastructure as Code/API hạ tầng. Kết quả tạo ra một resource instance có ID riêng. Nếu hệ thống bên ngoài phản hồi chậm, bản ghi có thể ở trạng thái <code>Provisioning</code> cho đến khi kiểm tra xong.

**Bước 4 — Liên kết:** nền tảng thiết lập binding hợp lệ giữa workload và resource instance, ví dụ đưa tham chiếu secret hoặc endpoint qua cơ chế cấu hình được kiểm soát.

**Bước 5 — Triển khai:** pipeline build component thành tạo tác có định danh bất biến và triển khai lên environment được chọn. Deployment ghi lại revision, thời điểm, người yêu cầu, kết quả đối soát và trạng thái sức khỏe.

**Bước 6 — Quan sát và vận hành:** catalog/portal liên kết sang log, metrics, traces, tài liệu, dashboard chi phí và runbook. Khi yêu cầu thay đổi hoặc hủy dịch vụ, platform dùng quan hệ và owner để xác định ảnh hưởng trước khi thao tác.

Một yêu cầu thành công về mặt API chỉ xác nhận **đã được tiếp nhận**; việc cấp phát và triển khai có thể là bất đồng bộ. Vì vậy, IDP cần trạng thái rõ ràng như <code>Requested</code>, <code>Provisioning</code>, <code>Ready</code>, <code>Failed</code>, <code>Deleting</code> thay vì chỉ trả về “thành công” ngay khi tạo yêu cầu.

## 7. Những quyết định thiết kế phải chốt từ đầu

### 7.1. Định danh logic và định danh thể hiện

Định danh logic cho phép một đối tượng được tham chiếu ổn định qua thay đổi repository, vùng triển khai hoặc tạo tác. Định danh thể hiện phải phân biệt được các bản chạy hoặc tài nguyên thực tế giữa môi trường và phạm vi quản trị.

Ví dụ quy ước minh họa:

| Vai trò | Ví dụ định danh | Ý nghĩa |
| --- | --- | --- |
| System logic | <code>system:rental-core</code> | Một năng lực nghiệp vụ |
| Service logic | <code>service:rental-core/booking</code> | Một dịch vụ thuộc system |
| Component logic | <code>component:rental-core/booking/booking-api</code> | Đơn vị phần mềm của service |
| Resource logic | <code>resource:rental-core/booking/booking-data</code> | Nhu cầu database của service |
| Deployment instance | <code>deployment:staging/booking-api</code> | Bản chạy trong staging |
| Resource instance | <code>resource-instance:staging/booking-data</code> | Database đã cấp cho staging |

Định dạng trên là **ví dụ**, không phải tiêu chuẩn chung. Khi tự thiết kế, cần thêm namespace/tenant/organization nếu tên có thể trùng giữa các nhóm, quy tắc không tái sử dụng ID đã xóa, và cách xử lý đổi tên hiển thị. Tham chiếu nên dùng ID ổn định thay vì dựa vào mô tả hoặc tiêu đề dễ thay đổi.

### 7.2. Quyền sở hữu và trách nhiệm

Nên trả lời được ai chịu trách nhiệm với từng loại đối tượng:

- **System owner**: chịu trách nhiệm ranh giới sản phẩm và phối hợp giữa các service.
- **Service owner**: chịu trách nhiệm hợp đồng, chất lượng và vận hành của dịch vụ.
- **Component maintainer**: chịu trách nhiệm mã nguồn, build, dependencies và phát hành.
- **Resource owner/custodian**: chịu trách nhiệm dữ liệu, chi phí, mức dịch vụ; platform có thể vận hành hạ tầng thay cho team sử dụng.
- **Environment operator**: chịu trách nhiệm chính sách, khả năng vận hành và isolation của phạm vi chạy.

Các vai trò có thể do cùng một nhóm đảm nhận nhưng **trách nhiệm không đồng nhất**. Ví dụ, platform team quản lý PostgreSQL managed service, còn nhóm booking chịu trách nhiệm schema dữ liệu, yêu cầu backup và tính đúng đắn nghiệp vụ.

### 7.3. Thông tin nào là nguồn chân lý?

Không nên tạo nhiều bản sao thông tin rồi cho chúng được sửa độc lập. Một hướng phân chia thường hiệu quả:

| Loại thông tin | Nguồn có thẩm quyền thường phù hợp |
| --- | --- |
| Mục đích, quan hệ nghiệp vụ, owner, tài liệu | Catalog và các manifest đã được xét duyệt |
| Mã nguồn, nhánh/revision, build artifact | Git và hệ thống build |
| Trạng thái database, cluster, quota cấp phát | Bộ điều khiển hạ tầng/provider |
| Revision đang triển khai, kết quả rollout | Hệ thống delivery/runtime |
| Sức khỏe, lỗi, độ trễ, mức tiêu thụ | Hệ thống observability và đo chi phí |
| Bí mật và thông tin xác thực | Secret manager/IAM thích hợp |

Catalog có thể tổng hợp để tiện tìm kiếm, nhưng cần nêu rõ nguồn nào được phép **ghi** từng trường và cơ chế đồng bộ khi nguồn có độ trễ hoặc mất kết nối.

### 7.4. Môi trường quyết định chính sách, không quyết định chức năng

Cùng một service có thể hoạt động qua nhiều môi trường. Những biến thể hợp lý gồm số bản sao, mức tài nguyên, endpoint, cờ tính năng và chính sách phát hành. Thay đổi môi trường **không nên làm biến dạng hợp đồng cơ bản** của service.

Ví dụ, booking staging có thể dùng dữ liệu kiểm thử, ít replica và database cỡ nhỏ; booking production dùng dữ liệu thực, backup nghiêm ngặt và phương án phục hồi. Cả hai vẫn là cùng **service logic**, nhưng có hai nhóm **thể hiện** riêng.

### 7.5. Xác định vòng đời và điều kiện xóa

Đối tượng logic và thể hiện có vòng đời khác nhau:

| Đối tượng | Khi tạo | Khi thay đổi | Khi xóa |
| --- | --- | --- | --- |
| System | Khi hình thành phạm vi sản phẩm | Khi chuyển trách nhiệm/phạm vi | Khi đã di chuyển hoặc ngừng các service liên quan |
| Service | Khi có năng lực cần quản lý | Hợp đồng, owner, phụ thuộc | Sau khi xử lý người tiêu thụ và dữ liệu |
| Component | Khi có đơn vị phần mềm riêng | Build, source, cách chạy | Khi không còn được service nào dùng |
| Resource logic | Khi khai báo nhu cầu | Loại, tier, policy | Khi không còn yêu cầu phụ thuộc |
| Resource instance | Khi provision trong phạm vi cụ thể | Cấu hình, dung lượng, backup | Theo quy trình an toàn dữ liệu và phụ thuộc |
| Environment | Khi tạo phạm vi vận hành | Policy, quota, ánh xạ hạ tầng | Sau khi kiểm kê deployment/resource instance |

Xóa manifest resource logic **không nên mặc định** xóa ngay cơ sở dữ liệu chứa dữ liệu sản xuất. Cần xác định retention, backup, phụ thuộc, phê duyệt và quy trình deprovision cho từng lớp tài nguyên.

## 8. Kiểm tra mô hình bằng các câu hỏi thực tế

Một mô hình có thể trông đẹp trong sơ đồ nhưng thất bại trong thao tác. Hãy thử trả lời những yêu cầu sau từ catalog/API:

| Yêu cầu của người dùng | IDP cần truy xuất được |
| --- | --- |
| “Ai phụ trách API đặt chỗ?” | Component → Service → owner và maintainer |
| “Tôi muốn triển khai revision mới lên staging” | Component + revision + Environment + policy triển khai |
| “Đặt chỗ đang phụ thuộc tài nguyên nào?” | Service → Resource logic → Resource instance theo môi trường |
| “Production hiện chạy phiên bản gì?” | Service/Component → Deployment trong production → observed revision |
| “Có thể xóa database staging không?” | Resource instance → bindings → owner → retention/policy |
| “Service này thuộc sản phẩm nào?” | Service → System và quan hệ phụ thuộc tới các system khác |

Nếu một câu hỏi không thể trả lời bằng dữ liệu hoặc phải đối chiếu thủ công nhiều tên khác nhau, đó là tín hiệu mô hình thiếu thực thể, quan hệ hoặc nguồn trạng thái phù hợp.

### 8.1. Một số sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Dùng tên repository làm ID của service | Di chuyển/tách repository gây mất liên kết với service | Giữ ID service ổn định và lưu repository ở component |
| Xem container hoặc pod là service | Một service nhiều tiến trình bị tách sai; mất góc nhìn hợp đồng | Tách service logic khỏi component và deployment |
| Xem cluster/namespace là environment | Mở rộng sang nhiều cluster làm mô hình vỡ | Mô hình environment logic và ánh xạ hạ tầng riêng |
| Dùng một resource ID cho cả staging và production mà không có instance ID | Khó truy vết, dễ kết nối chéo dữ liệu | Tách resource logic và các instance/binding theo environment |
| Chỉ lưu “database đã tạo” mà không lưu dependency/binding | Không biết workload nào sử dụng; xóa dễ gây sự cố | Lưu quan hệ và kiểm tra tác động trước khi xóa |
| Gán mọi đối tượng cho platform team | Mờ trách nhiệm nghiệp vụ và vận hành | Tách owner nghiệp vụ khỏi operator/custodian hạ tầng |
| Để người dùng tự cập nhật trạng thái <code>Ready</code> | Catalog hiển thị thông tin sai với thực tế | Bộ điều khiển cập nhật observed status từ hạ tầng |
| Lưu mật khẩu trực tiếp trong YAML catalog | Rò rỉ bí mật qua Git, API, log | Lưu tham chiếu và sử dụng cơ chế cấp quyền/secret manager |

## 9. Bài thực hành ngắn: mô hình hóa một chức năng mới

**Bối cảnh:** đội sản phẩm muốn thêm chức năng **nhắc lịch trả tài sản**. Chức năng nhận sự kiện khi đơn thuê gần tới hạn, lên lịch và gửi thông báo. Hệ thống cần hàng đợi và một nơi lưu trạng thái xử lý.

Hãy phác thảo:

1. Chức năng này nằm trong system nào? Có lý do đủ mạnh để tạo system mới không?
2. Đây là một service mới hay một phần của service booking hiện có? Dựa vào hợp đồng, owner và khả năng phát hành độc lập để giải thích.
3. Cần bao nhiêu component (ví dụ worker và scheduler), nguồn build/triển khai của từng component là gì?
4. Những resource logic nào cần khai báo? Resource nào dùng chung và resource nào phải tách theo môi trường?
5. Khi triển khai lên staging, cần thêm deployment, resource instance và binding nào?
6. Catalog phải hiển thị những trường nào để hỗ trợ vận hành và xóa tài nguyên an toàn?

**Một phương án hợp lý để đối chiếu:** giữ chức năng trong system **Quản lý đặt chỗ**, tạo service **rental-reminder** nếu chức năng có trách nhiệm và vòng đời độc lập; gồm component **reminder-scheduler** và **reminder-worker**; yêu cầu **reminder-queue** và **reminder-state** dưới dạng resource logic. Triển khai từng component lên staging, liên kết chúng với resource instance staging. Nếu phạm vi nhỏ và phụ thuộc chặt vào booking, có thể giữ trong service booking hiện có và bổ sung component; lựa chọn nào cũng cần mô tả nhất quán quyền sở hữu và quan hệ.

## 10. Tự kiểm tra

**Câu 1.** Một API và một worker triển khai từ hai container nhưng cùng thực hiện chức năng đặt chỗ. Có bắt buộc phải tạo hai service?  
**Gợi ý:** Không. Chúng có thể là hai component của một service nếu cùng hợp đồng và phạm vi trách nhiệm. Chỉ tách service khi có ranh giới năng lực/vòng đời phù hợp.

**Câu 2.** Vì sao không dùng tên cluster production làm ID của environment?  
**Gợi ý:** Vì environment mô tả phạm vi vận hành và chính sách, còn cluster là lựa chọn hạ tầng có thể thay đổi hoặc có nhiều bản.

**Câu 3.** Yêu cầu database đã được API tiếp nhận nhưng chưa tạo xong. Trạng thái nào đúng?  
**Gợi ý:** <code>Requested</code> hoặc <code>Provisioning</code> tùy tiến trình; không được coi là <code>Ready</code> cho đến khi trạng thái quan sát xác nhận.

**Câu 4.** Khi database staging dùng chung cho hai service, ai cần biết điều này?  
**Gợi ý:** Mô hình dependency/binding, owner và quy trình thay đổi/xóa phải thể hiện cả hai người tiêu thụ; một yêu cầu xóa của service A không được làm hỏng service B.

**Câu 5.** Repository có phải là System?  
**Gợi ý:** Không. Repository là nơi lưu mã nguồn; một system có thể gồm nhiều service và nhiều repository, trong khi một repository cũng có thể chứa nhiều component.

## 11. Ghi nhớ để áp dụng vào IDP

Một **System** đặt bối cảnh nghiệp vụ; một **Service** cung cấp năng lực có hợp đồng sử dụng; các **Component** hiện thực năng lực đó; các **Resource** đáp ứng phụ thuộc kỹ thuật; và **Environment** quyết định ngữ cảnh thực thi, cách ly và chính sách. Những khái niệm này trở nên có ích khi có **ID ổn định, owner rõ ràng, quan hệ có kiểu, trạng thái quan sát được và vòng đời quản lý nhất quán**.

Với nền tảng được thiết kế như một sản phẩm nội bộ, developer nên khai báo ý định theo năm khái niệm trên và sử dụng giao diện tự phục vụ để đi từ tạo dịch vụ đến cấp tài nguyên rồi triển khai. Platform chịu trách nhiệm tự động hóa các bước kỹ thuật, áp dụng chính sách bảo vệ và trả lại bằng chứng trạng thái. Đây là nền tảng dữ liệu để phát triển service catalog, golden path, self-service API và đo trải nghiệm nhà phát triển ở các phần tiếp theo.
