# Thiết kế định danh ổn định và quan hệ giữa các đối tượng nền tảng

Internal Developer Platform (IDP) quản lý nhiều loại đối tượng: hệ thống, dịch vụ, thành phần, môi trường, tài nguyên, yêu cầu cấp phát, template và nhóm sở hữu. Những đối tượng này được tạo ở các thời điểm khác nhau, có thể đổi tên, di chuyển giữa môi trường hoặc được cung cấp từ nhiều hệ thống bên ngoài. Để service catalog, self-service API và resource inventory cùng hiểu một đối tượng theo một cách nhất quán, IDP cần định danh ổn định và mô hình hóa rõ quan hệ giữa các đối tượng.

Nếu dùng tên hiển thị làm định danh, việc đổi tên dịch vụ có thể làm đứt liên kết tới dashboard, quyền truy cập, pipeline hoặc tài nguyên. Nếu chỉ lưu ID của nhà cung cấp cloud, nền tảng sẽ khó duy trì cùng một mô hình khi tài nguyên được chuyển vùng, thay thế hoặc cung cấp bởi nhà cung cấp khác. Nếu quan hệ chỉ được ghi trong mô tả tự do, hệ thống không thể truy vấn đáng tin cậy dịch vụ nào đang dùng tài nguyên nào hoặc nhóm nào chịu trách nhiệm khi một thành phần gặp sự cố.

Một mô hình tốt tách biệt định danh của đối tượng với tên gọi, tách định danh logic của IDP với định danh ở hệ thống đích, đồng thời biểu diễn quan hệ bằng loại, hướng, phạm vi và vòng đời cụ thể. Nhờ đó, nền tảng có thể tra cứu, tự động hóa, phân quyền, kiểm toán và thay đổi kiến trúc mà vẫn giữ được tính liên tục của dữ liệu.

## 1. Định danh trong mô hình tài nguyên là gì?

Định danh (identifier) là giá trị dùng để phân biệt một đối tượng với các đối tượng khác trong một phạm vi xác định. Định danh cho phép hệ thống tham chiếu đúng đối tượng ngay cả khi tên hiển thị hoặc một số thuộc tính mô tả thay đổi.

Ví dụ, dịch vụ quản lý đơn hàng có thể có tên hiển thị là Order Service và tên kỹ thuật là order-service. IDP có thể gán cho nó một ID ổn định như svc-01J8M7K4Q2. Khi nhóm sở hữu đổi tên, dịch vụ được đổi tên hiển thị hoặc repository được chuyển sang tổ chức khác, các liên kết nội bộ vẫn tham chiếu đến cùng ID.

Một đối tượng thường có nhiều giá trị định danh phục vụ những mục đích khác nhau:

- **ID nội bộ (platform ID):** định danh chính mà IDP dùng để tham chiếu đối tượng.
- **Tên kỹ thuật (slug):** tên dễ đọc, thường được dùng trong URL, lệnh CLI hoặc tên tài nguyên.
- **Tên hiển thị (display name):** tên thân thiện với người dùng, có thể chứa dấu cách và thay đổi theo nhu cầu.
- **ID bên ngoài (external ID):** định danh do hệ thống khác cấp, chẳng hạn cloud resource ID, Kubernetes UID hoặc ID trong hệ thống quản lý mã nguồn.
- **Alias:** tên cũ hoặc tên thay thế được giữ để tra cứu và tương thích trong một khoảng thời gian.

Các giá trị này có thể cùng tồn tại nhưng không nên được dùng thay thế tùy tiện. ID nội bộ xác định đối tượng trong mô hình của nền tảng; tên kỹ thuật giúp người dùng nhận biết và thao tác; ID bên ngoài dùng để liên kết với hệ thống sở hữu tài nguyên thực tế.

## 2. Thuộc tính của một định danh ổn định

Một định danh dùng làm khóa tham chiếu lâu dài nên đáp ứng những đặc tính sau:

### Duy nhất trong phạm vi đã định

Hai đối tượng khác nhau không được nhận cùng một ID trong phạm vi mà ID đó được dùng. Phạm vi có thể là toàn bộ tổ chức, một tenant, một loại đối tượng hoặc một kho dữ liệu. Phạm vi duy nhất phải được xác định rõ để các dịch vụ tích hợp không hiểu khác nhau.

Ví dụ, nếu ID chỉ duy nhất trong từng tenant thì một bản ghi có thể được xác định bằng cặp tenant ID và object ID. Nếu cần tham chiếu xuyên tenant, nền tảng phải dùng định danh có phạm vi toàn cục hoặc kết hợp đủ thông tin phạm vi.

### Không phụ thuộc thuộc tính dễ thay đổi

Không nên tạo ID chính từ tên hiển thị, email của người sở hữu, tên repository hoặc vị trí triển khai. Những thuộc tính này có thể đổi khi tổ chức tái cấu trúc hoặc hệ thống được di chuyển.

Một slug như order-service có thể phù hợp làm tên kỹ thuật, nhưng không phải khóa tham chiếu bền vững nếu quy tắc cho phép đổi slug. Khi đổi tên, ID ổn định giữ nguyên còn slug được cập nhật.

### Không tái sử dụng sau khi xóa

Nếu một đối tượng đã bị xóa, ID cũ không nên được gán cho một đối tượng mới. Tái sử dụng ID có thể khiến sự kiện lịch sử, log, quyền hoặc tham chiếu cũ bị hiểu nhầm là thuộc đối tượng mới.

Ví dụ, dịch vụ order-service được xóa rồi tạo lại. Dịch vụ mới nên có ID mới, dù tên và repository có thể giống trước. Các liên kết lịch sử tiếp tục trỏ tới đối tượng cũ hoặc bản ghi tombstone của nó.

### Có thể truyền qua các hệ thống

ID cần có biểu diễn ổn định, không mơ hồ và phù hợp với API, log, event, database và URL. Tránh dùng giá trị có thể bị chuẩn hóa khác nhau giữa hệ thống, chẳng hạn chuỗi tên không phân biệt hoa thường ở nơi này nhưng lại phân biệt ở nơi khác.

### Có thể tạo mà không cần biết trước vị trí vật lý

ID logic của IDP nên được tạo độc lập với cloud account, cluster, region hoặc provider cụ thể. Điều này giúp nền tảng có thể di chuyển hoặc thay thế tài nguyên ở hệ thống đích mà không phải đổi danh tính của dịch vụ logic.

## 3. Chọn chiến lược tạo ID

Không có một thuật toán ID duy nhất phù hợp cho mọi loại đối tượng. Lựa chọn phụ thuộc phạm vi duy nhất, nhu cầu tạo phân tán, khả năng đọc, thứ tự thời gian và yêu cầu tương thích.

| Chiến lược | Đặc điểm | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| Số tăng tuần tự | Ngắn, dễ đọc, dễ sắp xếp | Một hệ thống trung tâm tạo ID và không cần công khai ID | Có thể lộ quy mô hoặc thứ tự; khó tạo độc lập ở nhiều nơi |
| UUID | Định danh dài, có thể tạo phân tán với xác suất trùng rất thấp | Nhiều dịch vụ tạo đối tượng độc lập | Khó đọc bằng mắt; cần thống nhất biểu diễn và kiểm tra va chạm theo chính sách |
| ULID hoặc ID có thành phần thời gian | Có thể sắp xếp gần theo thời điểm tạo, thuận tiện cho log | Cần tạo phân tán và truy vấn theo thời gian | Không nên coi thứ tự là bằng chứng tuyệt đối về thứ tự nghiệp vụ |
| ID theo namespace | Kết hợp namespace và giá trị cục bộ | Tài nguyên thuộc tenant, project hoặc loại đối tượng | Cần giữ namespace ổn định và truyền đủ thành phần khi tham chiếu |
| ID do hệ thống ngoài cấp | Tương ứng trực tiếp với đối tượng ở hệ thống đích | Đồng bộ inventory từ provider hoặc cluster | Có thể thay đổi khi di chuyển, tái tạo hoặc thay provider |

Trong nhiều IDP, lựa chọn thực tế là tạo một ID logic ổn định ở lớp quản lý nền tảng và lưu riêng ID của đối tượng vật lý ở provider. Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: Resource
metadata:
  id: res-01J8M7K4Q2
  name: order-db-production
  displayName: Order database - Production
spec:
  type: managed-postgresql
  provider: cloud-a
  externalId: projects/shop-prod/instances/order-db-01
~~~

Đây là schema minh họa. ID logic res-01J8M7K4Q2 thuộc mô hình IDP; externalId là tham chiếu do provider quy định. Nếu database được chuyển sang provider khác, ID logic có thể giữ nguyên trong khi externalId thay đổi và lịch sử chuyển đổi được ghi lại.

### 3.1. Không mã hóa quá nhiều ý nghĩa vào ID

Một ID như prod-commerce-order-db-01 có vẻ dễ đọc, nhưng chứa môi trường, nhóm, dịch vụ và loại tài nguyên. Nếu dịch vụ đổi nhóm hoặc tài nguyên chuyển từ production sang môi trường khác, ID trở nên sai ngữ nghĩa hoặc phải đổi theo.

Định danh nên đóng vai trò khóa tham chiếu. Các thông tin như môi trường, nhóm sở hữu, vùng, loại tài nguyên và trạng thái nên là thuộc tính riêng có thể cập nhật và truy vấn. Có thể dùng prefix ngắn để nhận biết loại đối tượng, nhưng không nên dựa vào prefix để thay thế metadata có cấu trúc.

### 3.2. Phân biệt ID với tên kỹ thuật và tên hiển thị

| Trường | Ví dụ | Có thể thay đổi? | Mục đích |
|---|---|---|---|
| Platform ID | svc-01J8M7K4Q2 | Không đổi trong vòng đời đối tượng | Tham chiếu ổn định |
| Slug | order-service | Có thể đổi theo quy trình | URL, CLI, tên kỹ thuật |
| Display name | Order Service | Có thể đổi | Hiển thị trong portal |
| External ID | projects/shop-prod/instances/order-db-01 | Có thể đổi khi provider thay đổi | Ánh xạ đối tượng hệ thống đích |
| Alias | orders-api | Có thể thêm hoặc hết hiệu lực | Tìm kiếm tên cũ và tương thích |

Nếu slug được dùng trong URL, việc đổi slug có thể cần redirect hoặc alias trong thời gian chuyển đổi. Nếu API dùng slug trong đường dẫn, nên cân nhắc endpoint hỗ trợ platform ID hoặc một khóa tham chiếu không đổi để tích hợp bên ngoài không bị hỏng.

## 4. Xác định phạm vi và namespace

Một ID chỉ có ý nghĩa khi biết phạm vi duy nhất của nó. Trong IDP đa tenant, cùng một tên cục bộ có thể xuất hiện ở nhiều nhóm hoặc project. Nền tảng cần quyết định khóa chính là duy nhất toàn cục hay duy nhất trong namespace.

Ví dụ, các team khác nhau đều có thể có một service tên api. Nếu slug chỉ duy nhất trong team, tham chiếu cần bao gồm namespace:

~~~text
team-commerce / api
team-identity / api
~~~

Nếu dùng ID toàn cục, hai service sẽ có ID khác nhau và có thể vẫn giữ cùng slug nếu quy tắc hiển thị cho phép. Namespace có thể biểu diễn tenant, organization, project, environment hoặc một miền quản trị khác. Cần tránh ghép các phạm vi không tương đương thành một khái niệm mơ hồ.

Một mô hình tham chiếu có thể dùng:

~~~json
{
  "tenantId": "tenant-retail",
  "objectId": "svc-01J8M7K4Q2",
  "kind": "service"
}
~~~

Khi objectId đã duy nhất toàn cục, tenantId vẫn có thể cần thiết để kiểm tra quyền và ranh giới dữ liệu. Định danh không thay thế authorization: biết ID của đối tượng không có nghĩa người gọi được phép đọc hoặc thay đổi đối tượng đó.

## 5. Mô hình quan hệ giữa các đối tượng nền tảng

Một IDP không chỉ lưu các bản ghi riêng lẻ. Giá trị của catalog và resource inventory đến từ khả năng hiểu các đối tượng liên hệ với nhau như thế nào.

Ví dụ, một hệ thống chứa nhiều dịch vụ; một dịch vụ có nhiều thành phần; một thành phần được triển khai trong nhiều môi trường; mỗi triển khai sử dụng một tập tài nguyên; tài nguyên có thể phụ thuộc vào tài nguyên khác; và một nhóm sở hữu nhiều dịch vụ.

Quan hệ (relationship) là liên kết có ý nghĩa giữa hai đối tượng. Mỗi quan hệ nên có:

- Đối tượng nguồn (source).
- Loại quan hệ (relationship type).
- Đối tượng đích (target).
- Phạm vi hoặc ngữ cảnh nếu cần, chẳng hạn environment hoặc tenant.
- Metadata của liên kết như thời điểm bắt đầu, nguồn phát hiện, vai trò hoặc trạng thái.

Một số loại quan hệ phổ biến:

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| contains / member-of | Thành viên hoặc thuộc về một tập hợp | System contains service |
| owns / owned-by | Quyền sở hữu và trách nhiệm | Team owns service |
| consists-of | Thành phần cấu tạo nên đối tượng lớn hơn | Service consists of component |
| deployed-to | Đối tượng được triển khai vào ngữ cảnh | Component deployed-to environment |
| uses | Đối tượng sử dụng đối tượng khác | Service uses database |
| depends-on | Phụ thuộc về chức năng hoặc vận hành | Order service depends-on payment service |
| exposes / consumes | Cung cấp hoặc tiêu thụ giao diện | Service exposes API; another service consumes API |
| provisions / provisioned-by | Quan hệ cấp phát | Platform provisions resource |
| backed-by | Đối tượng logic được hỗ trợ bởi đối tượng vật lý | Logical database backed-by provider instance |
| managed-by | Đơn vị chịu trách nhiệm quản lý | Resource managed-by platform team |

Tên quan hệ cần có định nghĩa thống nhất. Ví dụ, uses và depends-on có thể gần nghĩa nhưng không nhất thiết tương đương: một dịch vụ có thể sử dụng một thư viện tùy chọn mà không phụ thuộc vào nó trong vận hành; ngược lại, depends-on thường biểu thị tác động khi đối tượng đích không khả dụng.

## 6. Quan hệ một-một, một-nhiều và nhiều-nhiều

Cardinality mô tả số lượng đối tượng có thể tham gia một quan hệ. Xác định đúng cardinality giúp tránh thiết kế schema quá cứng hoặc tạo liên kết sai.

### Một-một

Một đối tượng chỉ có một đối tượng liên kết ở phía bên kia trong phạm vi xác định. Ví dụ, một bản ghi deployment có thể trỏ tới đúng một phiên bản artifact được triển khai. Tuy nhiên, quan hệ một-một thường cần nêu rõ phạm vi và thời gian; qua nhiều lần phát hành, một service có nhiều deployment record.

### Một-nhiều

Một hệ thống có thể chứa nhiều dịch vụ; một dịch vụ có thể gồm nhiều thành phần. Nếu mỗi component chỉ thuộc một service trong mô hình đã chọn, component có thể lưu service ID làm khóa ngoại. Nếu component có thể được chia sẻ hoặc tái sử dụng giữa các dịch vụ, cần mô hình hóa theo quan hệ nhiều-nhiều.

### Nhiều-nhiều

Một nhóm có thể sở hữu nhiều dịch vụ và một dịch vụ có thể có nhiều nhóm chịu trách nhiệm theo vai trò khác nhau. Một tài nguyên dùng chung có thể phục vụ nhiều dịch vụ. Những trường hợp này nên được biểu diễn bằng bảng liên kết hoặc đối tượng relationship riêng thay vì lặp danh sách tên trong từng bản ghi.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: Relationship
metadata:
  id: rel-01J8M8N9T1
spec:
  source:
    kind: service
    id: svc-order
  type: uses
  target:
    kind: resource
    id: res-order-db
  context:
    environmentId: env-production
  attributes:
    accessMode: read-write
~~~

Một đối tượng Relationship có định danh riêng hữu ích khi liên kết mang metadata, có thời hạn, cần phê duyệt hoặc cần lưu lịch sử. Với liên kết đơn giản, khóa ngoại hoặc bảng join có thể đủ; không cần tạo một đối tượng phức tạp cho mọi cạnh trong đồ thị.

## 7. Quan hệ có hướng và đồ thị phụ thuộc

Nhiều quan hệ có hướng rõ ràng. Nếu service A depends-on service B, điều đó không có nghĩa B phụ thuộc A. Nếu component C deployed-to environment E, chiều ngược lại chỉ cho biết E có một deployment của C.

Đồ thị quan hệ giúp IDP trả lời các câu hỏi vận hành:

- Nếu database này gặp sự cố, những dịch vụ nào bị ảnh hưởng?
- Dịch vụ này đang phụ thuộc vào API hoặc tài nguyên nào?
- Một nhóm đang sở hữu những dịch vụ và tài nguyên nào?
- Khi thu hồi một tài nguyên, những đối tượng nào cần được kiểm tra trước?
- Một thay đổi trong template sẽ ảnh hưởng đến những component nào?

~~~mermaid
flowchart TD
    TEAM["Team Commerce"] -->|owns| SYS["Order Platform"]
    SYS -->|contains| SVC["order-service"]
    SVC -->|consists-of| API["API component"]
    SVC -->|consists-of| WORKER["Worker component"]
    API -->|deployed-to| PROD["Production"]
    API -->|uses| DB["Order database"]
    WORKER -->|uses| QUEUE["Message queue"]
    SVC -->|depends-on| PAY["payment-service"]
    DB -->|backed-by| CLOUD["Cloud database instance"]
~~~

Đồ thị này là ví dụ khái niệm. Trong thực tế, cùng một service có thể có nhiều deployment ở nhiều môi trường; database có thể được dùng chung; và một service có thể phụ thuộc vào nhiều service khác. Hệ thống cần lưu cạnh với ngữ cảnh phù hợp để truy vấn không nhầm quan hệ giữa staging và production.

### 7.1. Phân biệt phụ thuộc kỹ thuật và quyền sở hữu

Một nhóm sở hữu dịch vụ không nhất thiết là nhóm sở hữu mọi tài nguyên mà dịch vụ sử dụng. Đội nền tảng có thể quản lý cluster hoặc database service; đội Commerce sở hữu order-service và dữ liệu nghiệp vụ. Mô hình nên phân biệt:

- Owner: nhóm chịu trách nhiệm về đối tượng.
- Operator / managed-by: nhóm hoặc hệ thống vận hành đối tượng.
- Consumer: đối tượng sử dụng tài nguyên hoặc giao diện.
- Approver: vai trò có quyền chấp thuận thay đổi hoặc cấp quyền.

Các vai trò này có thể cùng trỏ đến một nhóm, nhưng không nên mặc định như vậy. Phân biệt giúp điều phối sự cố và thay đổi đúng người.

### 7.2. Tránh tạo chu trình phụ thuộc không hợp lệ

Một đồ thị depends-on có thể cần kiểm tra chu trình. Nếu service A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A, thứ tự triển khai và phân tích tác động trở nên khó xác định; trong một số kiến trúc, chu trình còn cho thấy ranh giới dịch vụ chưa hợp lý.

Không phải mọi loại quan hệ đều phải là đồ thị không chu trình. Quan hệ uses hoặc member-of có thể tạo cấu trúc phức tạp hợp lệ. Quy tắc kiểm tra chu trình nên áp dụng theo từng loại quan hệ, đặc biệt với quan hệ phụ thuộc cần tính thứ tự hoặc lan truyền trạng thái.

## 8. Định danh logic và định danh tài nguyên vật lý

IDP quản lý góc nhìn logic của dịch vụ trong khi tài nguyên thực tế có thể nằm ở nhiều hệ thống. Một database logic có thể được ánh xạ tới một managed instance của cloud provider; một workload logic có thể được triển khai thành nhiều Kubernetes object; một service có thể có nhiều replica.

Vì vậy nên phân biệt:

- **Logical object:** đối tượng trong mô hình IDP, gắn với mục đích, chủ sở hữu và vòng đời sản phẩm.
- **Physical/provider object:** đối tượng thực tế ở cloud, cluster, registry hoặc công cụ bên ngoài.
- **Binding / mapping:** quan hệ ánh xạ giữa đối tượng logic và một hoặc nhiều đối tượng vật lý.

Ví dụ, database logic có thể giữ ID db-01J8M9A3, trong khi instance vật lý có ID provider-specific. Khi đổi nhà cung cấp, ID logic không đổi nhưng binding cũ được đóng và binding mới được tạo.

~~~yaml
apiVersion: platform.example/v1
kind: ResourceBinding
metadata:
  id: binding-01J8M9B4
spec:
  logicalResourceId: db-01J8M9A3
  provider: cloud-b
  externalId: accounts/retail-prod/regions/asia/instances/order-db
  status: active
  validFrom: "2026-10-01T00:00:00Z"
~~~

Nếu một logical resource được triển khai thành nhiều đối tượng vật lý, mô hình cần hỗ trợ nhiều binding và vai trò của từng binding, chẳng hạn primary, replica, shard hoặc deployment target. Không nên giả định một ID logic luôn ánh xạ một-một với một ID provider.

## 9. Toàn vẹn tham chiếu và vòng đời quan hệ

Một quan hệ chỉ hữu ích khi cả hai đầu mút có thể được xác định và quy tắc vòng đời rõ ràng. IDP cần bảo vệ tính toàn vẹn tham chiếu (referential integrity) để không tạo liên kết đến đối tượng không tồn tại hoặc đã bị thu hồi ngoài ý muốn.

Các quy tắc thường cần có:

- Không tạo quan hệ nếu source hoặc target không tồn tại trong phạm vi được phép.
- Kiểm tra loại đối tượng hợp lệ cho từng relationship type.
- Xác thực tenant, quyền đọc và quyền tạo liên kết.
- Xác định quan hệ bắt buộc và tùy chọn.
- Khi xóa đối tượng, kiểm tra các quan hệ đang hoạt động và tác động tới consumer.
- Giữ lịch sử liên kết đã kết thúc để phục vụ kiểm toán và điều tra.
- Xử lý cập nhật đồng thời để không ghi đè thay đổi hợp lệ của hệ thống khác.

### 9.1. Xóa, ngừng hoạt động và tombstone

Xóa một service hoặc resource không nhất thiết phải xóa ngay mọi dấu vết. Với dữ liệu catalog, log, event và audit, có thể cần giữ bản ghi đã ngừng hoạt động hoặc tombstone chứa ID, thời điểm xóa, nguyên nhân và tham chiếu lịch sử.

Trước khi xóa tài nguyên, nền tảng nên xác định:

1. Tài nguyên có đang được service hoặc component nào sử dụng không?
2. Có consumer production hoặc phụ thuộc quan trọng nào không?
3. Có yêu cầu backup, lưu giữ dữ liệu hoặc phê duyệt xóa không?
4. Liên kết nào cần được chuyển sang tài nguyên thay thế?
5. Các bản ghi catalog và inventory sẽ chuyển sang trạng thái nào?

Nếu tài nguyên dùng chung, việc xóa cần xác minh tất cả consumer và quyền sở hữu. Không nên suy ra rằng xóa service sẽ tự động xóa mọi resource mà service từng sử dụng.

### 9.2. Quan hệ có thời hạn

Một số quan hệ chỉ đúng trong một khoảng thời gian. Ví dụ, component phiên bản v1 được triển khai vào staging từ ngày A đến ngày B; service tạm thời sử dụng database trong thời gian kiểm thử; hoặc một nhóm được cấp quyền quản lý tài nguyên trong một thời hạn.

Trong những trường hợp này, relationship có thể lưu validFrom, validUntil, status và nguồn tạo. Điều đó cho phép truy vấn quan hệ hiện tại và khôi phục bối cảnh lịch sử khi cần.

## 10. Đổi tên, di chuyển và hợp nhất đối tượng

Định danh ổn định giúp IDP thay đổi metadata mà không làm mất liên kết. Tuy nhiên, các thao tác đổi tên, chuyển nhóm hoặc hợp nhất dịch vụ vẫn cần quy trình rõ ràng.

### Đổi tên

Khi đổi display name hoặc slug:

1. Xác nhận đối tượng được đổi tên vẫn là cùng một năng lực và cùng vòng đời.
2. Giữ nguyên platform ID.
3. Cập nhật tên mới và ghi alias cho tên cũ nếu cần.
4. Cập nhật URL, tài liệu, dashboard và tích hợp phụ thuộc.
5. Thông báo thời hạn alias hoặc redirect nếu có.

Nếu việc đổi tên thực chất là tạo một dịch vụ mới với trách nhiệm hoặc hợp đồng khác, nên tạo ID mới và liên kết quan hệ successor thay vì giữ ID cũ.

### Di chuyển

Khi tài nguyên chuyển provider, region hoặc cluster, ID logic có thể giữ nguyên nếu đối tượng vẫn đại diện cho cùng một tài nguyên nghiệp vụ. Binding cũ được đánh dấu inactive, binding mới được tạo, và thời điểm chuyển đổi được ghi nhận. Nếu việc di chuyển tạo ra tài nguyên mới có dữ liệu hoặc vòng đời độc lập, cần xác định rõ quan hệ replaces hoặc migrated-from.

### Hợp nhất hoặc tách

Khi hai service được hợp nhất, không nên âm thầm gán ID của một service cho service mới rồi xóa service còn lại. Có thể tạo đối tượng đích mới và ghi quan hệ successor, merged-into hoặc retired-with. Khi một service tách thành nhiều service, ghi quan hệ derived-from để người dùng và công cụ truy vết được lịch sử.

## 11. Lưu trữ và truy vấn quan hệ

Không có một kiểu lưu trữ bắt buộc cho mọi IDP. Lựa chọn phụ thuộc quy mô, kiểu truy vấn và mức độ phức tạp của quan hệ.

| Cách lưu trữ | Điểm mạnh | Cân nhắc |
|---|---|---|
| Quan hệ trong cơ sở dữ liệu quan hệ | Khóa ngoại, transaction và ràng buộc dữ liệu rõ | Truy vấn đồ thị nhiều bước có thể cần join phức tạp |
| Bảng relationship riêng | Linh hoạt với quan hệ nhiều-nhiều và metadata trên cạnh | Cần định nghĩa type, index và quy tắc toàn vẹn |
| Graph database | Truy vấn đường đi và tác động phụ thuộc thuận tiện | Thêm vận hành và đồng bộ với nguồn dữ liệu chính |
| Event stream kết hợp read model | Theo dõi thay đổi và xây dựng nhiều góc nhìn | Cần xử lý thứ tự, lặp event, eventual consistency và replay |
| Search index | Tìm kiếm nhanh theo tên, alias và thuộc tính | Không nên là nguồn dữ liệu có thẩm quyền cho transaction và quyền sở hữu |

Một kiến trúc có thể dùng database quan hệ làm nguồn dữ liệu chính, bảng relationship để lưu liên kết, event để truyền thay đổi và search index để hỗ trợ khám phá. Nếu dùng graph database, cần xác định rõ nguồn dữ liệu nào là authoritative và cách đồng bộ khi có lỗi.

### 11.1. Ví dụ schema quan hệ

Một mô hình đơn giản có thể gồm bảng đối tượng và bảng liên kết:

~~~sql
CREATE TABLE platform_object (
    object_id       VARCHAR(64) PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL,
    object_kind     VARCHAR(32) NOT NULL,
    slug            VARCHAR(128) NOT NULL,
    display_name    VARCHAR(256) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    UNIQUE (tenant_id, object_kind, slug)
);

CREATE TABLE platform_relationship (
    relationship_id VARCHAR(64) PRIMARY KEY,
    tenant_id        VARCHAR(64) NOT NULL,
    source_id        VARCHAR(64) NOT NULL,
    relationship_type VARCHAR(48) NOT NULL,
    target_id        VARCHAR(64) NOT NULL,
    environment_id   VARCHAR(64),
    relationship_state VARCHAR(24) NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    FOREIGN KEY (source_id) REFERENCES platform_object(object_id),
    FOREIGN KEY (target_id) REFERENCES platform_object(object_id)
);

CREATE INDEX relationship_source_idx
    ON platform_relationship(source_id, relationship_type);

CREATE INDEX relationship_target_idx
    ON platform_relationship(target_id, relationship_type);
~~~

Schema chỉ minh họa cấu trúc. Trong hệ thống thực tế, cần bổ sung unique constraint phù hợp cho tenant và relationship, kiểm tra loại đối tượng theo quan hệ, chính sách xóa, thời gian hiệu lực, concurrency và cơ chế lưu external ID. Nếu object ID không duy nhất toàn cục, khóa ngoại cần bao gồm tenant hoặc namespace tương ứng.

### 11.2. Truy vấn tác động phụ thuộc

Với bảng relationship, có thể truy vấn các đối tượng phụ thuộc trực tiếp vào một resource:

~~~sql
SELECT source.object_id, source.slug, source.object_kind
FROM platform_relationship AS rel
JOIN platform_object AS source
  ON source.object_id = rel.source_id
WHERE rel.target_id = 'res-order-db'
  AND rel.relationship_type IN ('uses', 'depends-on')
  AND rel.relationship_state = 'active';
~~~

Truy vấn này chỉ tìm quan hệ trực tiếp. Để phân tích tác động nhiều cấp, cần truy vấn đệ quy hoặc công cụ đồ thị, đồng thời giới hạn độ sâu và xử lý chu trình theo quy tắc của từng relationship type.

## 12. Đồng bộ định danh và quan hệ với hệ thống bên ngoài

IDP thường nhận dữ liệu từ Git, CI/CD, cloud provider, Kubernetes, hệ thống danh tính và công cụ quan sát. Mỗi hệ thống có cách đặt ID riêng và có thể phát sinh sự kiện theo thời điểm khác nhau.

Một quy trình đồng bộ đáng tin cậy cần:

- Duy trì bảng ánh xạ giữa platform ID và external ID.
- Ghi provider, account, region, cluster hoặc namespace tạo nên phạm vi của external ID.
- Xác định nguồn dữ liệu có thẩm quyền cho từng thuộc tính.
- Dùng event ID hoặc request ID để nhận biết sự kiện lặp.
- Xử lý sự kiện đến sai thứ tự và cập nhật chậm.
- Đối chiếu định kỳ giữa trạng thái mong muốn trong IDP và trạng thái quan sát ở hệ thống đích.
- Ghi lại nguồn phát hiện, thời điểm quan sát và lịch sử thay đổi.

Ví dụ, Kubernetes object có metadata name có thể bị xóa rồi tạo lại với cùng namespace và tên nhưng UID khác. Tên cho biết vị trí logic trong cluster; UID phân biệt lần tạo cụ thể. Inventory nên lưu cả thông tin namespace/name để tra cứu và UID để xác định instance thực tế.

Tương tự, một resource cloud có thể bị thay thế dù tên hiển thị giữ nguyên. Nếu IDP chỉ lưu tên, nền tảng có thể nhầm instance mới với instance cũ và gắn sai lịch sử hoặc quyền. External ID và metadata phạm vi giúp phát hiện sự thay thế đó.

### 12.1. Tránh đồng bộ hai chiều không có quy tắc

Nếu nhiều hệ thống cùng được phép cập nhật mọi thuộc tính, xung đột sẽ khó giải quyết. Nên xác định nguồn có thẩm quyền cho từng trường:

| Thuộc tính | Nguồn có thể là nguồn chính | Ví dụ |
|---|---|---|
| Platform ID | IDP | ID dịch vụ và tài nguyên logic |
| Nhóm sở hữu | Service catalog hoặc hệ thống quản lý tổ chức đã chọn | owner team |
| External ID | Provider hoặc bộ điều khiển cấp phát | Cloud instance ID |
| Trạng thái triển khai | Hệ thống triển khai hoặc cluster | Deployment readiness |
| Mô tả dịch vụ | Service owner qua catalog | Mục đích và tài liệu |
| Trạng thái workflow | Orchestrator của IDP | Requested, Provisioning, Failed |

IDP có thể nhận dữ liệu quan sát từ hệ thống đích nhưng không nên ghi đè metadata sở hữu hoặc mô tả do service owner quản lý nếu không có quy tắc rõ. Khi phát hiện sai lệch, hệ thống nên phân loại đó là drift, xác định nguồn chuẩn và áp dụng chính sách sửa hoặc yêu cầu người có trách nhiệm xác nhận.

## 13. Bảo mật khi tham chiếu đối tượng

Định danh không phải bí mật và không phải bằng chứng quyền truy cập. Một URL hoặc ID khó đoán không thể thay thế xác thực và phân quyền. Mọi API đọc, cập nhật, liên kết hoặc xóa đối tượng phải kiểm tra:

- Danh tính người gọi hoặc workload.
- Tenant và phạm vi quản lý.
- Quyền đối với cả source và target của quan hệ.
- Loại thao tác được phép và trạng thái vòng đời.
- Điều kiện policy, môi trường và mức độ nhạy cảm của dữ liệu.

Không nên để việc biết resource ID cho phép người dùng tự gắn dịch vụ của mình vào tài nguyên thuộc nhóm khác. Tạo relationship cũng là một hành động có thể thay đổi quyền truy cập, tác động vận hành hoặc phạm vi chi phí, vì vậy cần authorization tương ứng.

Log và event nên lưu ID để truy vết, nhưng không nên đưa secret, token hoặc dữ liệu nhạy cảm vào ID, slug hay relationship metadata. Nếu ID xuất hiện trong URL hoặc log công khai, vẫn cần áp dụng quyền truy cập đối với bản ghi được tham chiếu.

## 14. Quan sát chất lượng của mô hình định danh và quan hệ

Mô hình dữ liệu cần được đo lường như một năng lực nền tảng. Một catalog có nhiều bản ghi nhưng ID trùng, owner thiếu hoặc quan hệ lỗi thời sẽ làm giảm độ tin cậy của self-service và điều tra sự cố.

Các chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ đối tượng có platform ID hợp lệ | Đánh giá độ đầy đủ định danh |
| Số lần va chạm ID hoặc slug | Phát hiện lỗi tạo và phạm vi duy nhất |
| Tỷ lệ bản ghi có owner hợp lệ | Đánh giá khả năng xác định trách nhiệm |
| Tỷ lệ external ID được ánh xạ | Đo mức độ liên kết catalog với hệ thống thực tế |
| Tỷ lệ relationship có source/target hợp lệ | Đánh giá toàn vẹn tham chiếu |
| Tỷ lệ relationship đã lỗi thời | Phát hiện liên kết không còn đúng |
| Số đối tượng không có quan hệ sở hữu hoặc môi trường cần thiết | Tìm bản ghi mồ côi hoặc metadata thiếu |
| Thời gian cập nhật inventory sau thay đổi ở provider | Đo độ trễ đồng bộ |
| Số lần drift chưa được xử lý | Theo dõi chênh lệch giữa trạng thái mong muốn và thực tế |

Không phải mọi đối tượng đều cần cùng một quan hệ. Ví dụ, một template chưa được triển khai có thể chưa có environment; một tài nguyên dùng chung có thể có nhiều owner theo vai trò. Chỉ số chất lượng cần áp dụng theo loại đối tượng và quy tắc dữ liệu đã định nghĩa.

## 15. Các lỗi thiết kế thường gặp

- **Dùng slug làm khóa chính lâu dài:** đổi tên có thể phá vỡ tham chiếu. Hãy tách platform ID khỏi tên kỹ thuật.
- **Dùng external ID làm định danh logic duy nhất:** di chuyển provider hoặc tái tạo tài nguyên làm mất tính liên tục. Hãy lưu mapping giữa logical ID và external ID.
- **Tạo ID chứa quá nhiều metadata:** thay đổi nhóm, môi trường hoặc vị trí làm ID sai nghĩa. Lưu các thuộc tính đó thành trường riêng.
- **Không xác định phạm vi duy nhất:** cùng ID có thể trỏ tới hai đối tượng ở tenant khác nhau. Ghi rõ namespace hoặc dùng ID toàn cục.
- **Lưu quan hệ bằng tên tự do:** lỗi chính tả, đổi tên và trùng tên khiến truy vấn không đáng tin. Dùng ID và relationship type đã chuẩn hóa.
- **Gộp owner với operator:** không xác định được ai chịu trách nhiệm nghiệp vụ và ai vận hành hạ tầng.
- **Không lưu lịch sử quan hệ:** khó điều tra tác động của thay đổi đã xảy ra hoặc xác định dịch vụ nào từng sử dụng tài nguyên.
- **Xóa theo cascade thiếu kiểm soát:** xóa một service có thể kéo theo resource dùng chung. Cần đánh giá consumer và chính sách vòng đời.
- **Coi ID khó đoán là cơ chế bảo mật:** vẫn phải kiểm tra quyền trên từng thao tác.
- **Đồng bộ hai chiều tùy tiện:** nhiều nguồn ghi cùng thuộc tính gây xung đột và drift kéo dài.

## 16. Quy trình thiết kế mô hình định danh và quan hệ

Khi xây dựng hoặc mở rộng resource model, có thể thực hiện theo các bước:

1. **Liệt kê loại đối tượng:** system, service, component, environment, resource, deployment, team và request.
2. **Xác định vòng đời:** đối tượng được tạo bởi ai, khi nào đổi trạng thái, khi nào ngừng hoạt động và dữ liệu lịch sử cần giữ bao lâu.
3. **Chọn phạm vi ID:** quyết định ID toàn cục hay theo namespace; xác định cách tạo, kiểm tra duy nhất và không tái sử dụng.
4. **Tách các loại tên và ID:** định nghĩa platform ID, slug, display name, external ID và alias.
5. **Liệt kê quan hệ:** xác định source, target, type, chiều, cardinality, metadata và ngữ cảnh.
6. **Định nghĩa ràng buộc:** quy tắc toàn vẹn tham chiếu, tenant, owner, xóa, thay thế và quan hệ có thời hạn.
7. **Chỉ định nguồn dữ liệu có thẩm quyền:** quyết định hệ thống nào quản lý từng thuộc tính và cách xử lý drift.
8. **Thiết kế API và sự kiện:** định nghĩa schema, versioning, idempotency, authorization và cách thông báo thay đổi.
9. **Kiểm thử tình huống thay đổi:** đổi tên, chuyển provider, xóa và tạo lại, hợp nhất, tách, đồng bộ chậm và quan hệ nhiều-nhiều.
10. **Theo dõi chất lượng dữ liệu:** đo ID thiếu, liên kết lỗi, owner không hợp lệ, external mapping thiếu và drift.

Một mô hình nên bắt đầu với những loại đối tượng và quan hệ cần thiết cho các hành trình self-service thực tế. Có thể bổ sung quan hệ mới khi xuất hiện nhu cầu truy vấn hoặc quản trị rõ ràng, nhưng mỗi quan hệ mới cần có định nghĩa, chủ sở hữu và quy tắc vòng đời.

## 17. Kết luận

Định danh ổn định giúp IDP nhận diện một đối tượng xuyên suốt vòng đời, ngay cả khi tên, vị trí triển khai hoặc nhà cung cấp thay đổi. Việc tách platform ID, slug, display name, alias và external ID bảo vệ tính liên tục của tham chiếu. Phạm vi namespace làm rõ quy tắc duy nhất, còn relationship type, cardinality và hướng quan hệ giúp mô tả chính xác cách hệ thống, dịch vụ, thành phần, môi trường và tài nguyên kết nối với nhau.

Khi IDP duy trì toàn vẹn tham chiếu, lịch sử quan hệ, ánh xạ provider và nguồn dữ liệu có thẩm quyền, service catalog và resource inventory có thể hỗ trợ truy vấn tác động, tự động hóa vòng đời, phân quyền và điều tra sự cố. Đây là nền tảng dữ liệu cần thiết để self-service hoạt động đáng tin cậy khi số lượng dịch vụ và tài nguyên tăng lên.
