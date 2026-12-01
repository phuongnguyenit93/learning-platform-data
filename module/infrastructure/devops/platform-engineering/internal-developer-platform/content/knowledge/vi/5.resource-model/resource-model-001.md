# Định nghĩa dịch vụ, thành phần, hệ thống, tài nguyên và môi trường

Khi một lập trình viên yêu cầu tạo dịch vụ trên Internal Developer Platform (IDP), nền tảng cần hiểu chính xác họ đang tạo gì, dịch vụ đó thuộc hệ thống nào, được cấu thành từ những phần nào, cần những tài nguyên gì và sẽ chạy trong môi trường nào. Nếu mỗi nhóm dùng một cách hiểu khác nhau cho các khái niệm này, service catalog sẽ khó phản ánh đúng kiến trúc, quy trình self-service dễ cấp nhầm tài nguyên và đội vận hành khó xác định trách nhiệm khi có sự cố.

Trong mô hình tài nguyên của IDP, năm khái niệm có vai trò khác nhau:

- **Dịch vụ (service)** mô tả một năng lực mà hệ thống cung cấp cho người dùng hoặc hệ thống khác.
- **Thành phần (component)** là một bộ phận cấu tạo nên dịch vụ hoặc hệ thống.
- **Hệ thống (system)** là tập hợp các dịch vụ và thành phần phối hợp để tạo ra một kết quả đầu cuối.
- **Tài nguyên (resource)** là đối tượng có thể được nền tảng hoặc đội phát triển yêu cầu, cấp phát, cấu hình, quản lý và theo dõi.
- **Môi trường (environment)** xác định ngữ cảnh triển khai và vận hành, bao gồm cấu hình, quyền truy cập, chính sách và mức độ cô lập.

Các khái niệm này liên kết với nhau nhưng không đồng nghĩa. Phân biệt được chúng giúp IDP xây dựng service catalog, template, self-service API và cơ chế quản trị tài nguyên nhất quán.

## 1. Dịch vụ là năng lực được cung cấp

Dịch vụ là một đơn vị năng lực có mục đích rõ ràng, được cung cấp cho một nhóm người dùng hoặc hệ thống tiêu thụ thông qua một giao diện hay hợp đồng. Giao diện đó có thể là HTTP API, giao thức gRPC, luồng sự kiện, giao diện người dùng hoặc một cơ chế tích hợp khác. Hợp đồng mô tả cách sử dụng, dữ liệu đầu vào và đầu ra, hành vi lỗi, yêu cầu bảo mật và những cam kết vận hành có liên quan.

Ví dụ, `order-service` cung cấp năng lực tiếp nhận và quản lý đơn hàng. Các hệ thống khác có thể gọi API để tạo đơn, truy vấn trạng thái hoặc nhận sự kiện khi đơn hàng thay đổi. Người sử dụng dịch vụ không cần biết bên trong dịch vụ có bao nhiêu tiến trình hay máy chủ; họ cần biết hợp đồng sử dụng và mức độ tin cậy mà dịch vụ cam kết.

Trong môi trường phát triển nền tảng, một dịch vụ thường cần có thông tin quản trị đi kèm:

- Tên định danh và mô tả năng lực.
- Nhóm hoặc cá nhân chịu trách nhiệm sở hữu.
- Hệ thống mà dịch vụ phục vụ.
- Giao diện, tài liệu sử dụng và các phụ thuộc.
- Mức độ quan trọng, yêu cầu bảo mật và cam kết độ tin cậy nếu có.
- Vòng đời, trạng thái vận hành và kênh hỗ trợ.

Những thông tin này cho phép service catalog trả lời các câu hỏi như: dịch vụ làm gì, ai chịu trách nhiệm, dịch vụ phụ thuộc vào đâu và cần liên hệ ai khi gặp sự cố.

Một dịch vụ không nhất thiết tương ứng với một container, một tiến trình hay một máy chủ. Một dịch vụ có thể gồm nhiều thành phần được triển khai riêng; ngược lại, một thành phần có thể chạy cùng tiến trình với thành phần khác. Ranh giới dịch vụ nên được xác định theo năng lực, hợp đồng, quyền sở hữu và cách thay đổi, thay vì chỉ dựa vào số lượng đơn vị triển khai.

IDP cũng có thể cung cấp **dịch vụ nền tảng** như tạo cơ sở dữ liệu, cấp chứng thư, triển khai ứng dụng hoặc thu thập telemetry. Đây là những năng lực mà đội phát triển sử dụng để xây dựng và vận hành dịch vụ sản phẩm. Cần ghi rõ ngữ cảnh khi dùng từ “dịch vụ” để tránh nhầm dịch vụ ứng dụng với dịch vụ do chính nền tảng cung cấp.

## 2. Thành phần là bộ phận cấu tạo

Thành phần là một phần có trách nhiệm xác định trong một dịch vụ hoặc hệ thống. Thành phần có thể là một ứng dụng, tiến trình, worker xử lý nền, thư viện, mô-đun nghiệp vụ, tác vụ định kỳ, giao diện web hoặc một bộ phận hạ tầng được quản lý riêng.

Ví dụ, `order-service` có thể gồm:

- **API component** tiếp nhận yêu cầu tạo và truy vấn đơn hàng.
- **Worker component** xử lý các công việc bất đồng bộ như xác nhận đơn hoặc phát sự kiện.
- **Migration component** thực hiện thay đổi cấu trúc cơ sở dữ liệu khi phát hành phiên bản.

Ba thành phần có thể được đóng gói hoặc triển khai theo cách khác nhau, nhưng cùng góp phần cung cấp năng lực quản lý đơn hàng. Thành phần API và worker có thể chạy độc lập để mở rộng theo tải; migration có thể chỉ chạy trong một bước của quy trình phát hành.

Một thành phần thường có các thuộc tính như:

- Tên và loại thành phần, chẳng hạn `application`, `worker`, `web`, `job` hoặc `library`.
- Dịch vụ hay hệ thống mà nó thuộc về.
- Mã nguồn, kho lưu trữ, cách build và cách triển khai.
- Giao diện mà nó cung cấp hoặc phụ thuộc.
- Tài nguyên cần sử dụng và môi trường được phép chạy.
- Nhóm sở hữu, trạng thái và vòng đời.

Thành phần có thể được quản lý độc lập nếu nó có vòng đời, cấu hình hoặc cách triển khai riêng. Tuy nhiên, không phải mọi mô-đun trong mã nguồn đều cần trở thành một đối tượng trong service catalog. Một lớp hoặc hàm nội bộ thường chỉ là chi tiết triển khai; đưa tất cả chi tiết đó vào catalog sẽ làm mô hình phức tạp mà không giúp ích cho việc tự phục vụ hay vận hành.

## 3. Hệ thống kết nối các dịch vụ thành một kết quả đầu cuối

Hệ thống là tập hợp có ranh giới và mục đích xác định, trong đó nhiều dịch vụ, thành phần và tài nguyên phối hợp để tạo ra một khả năng lớn hơn. Ranh giới hệ thống giúp xác định phạm vi kiến trúc, các phụ thuộc quan trọng và trách nhiệm quản lý ở cấp tổng thể.

Ví dụ, hệ thống xử lý đơn hàng của một cửa hàng trực tuyến có thể bao gồm:

- `order-service` quản lý vòng đời đơn hàng.
- `payment-service` xử lý thanh toán.
- `inventory-service` kiểm tra và giữ hàng.
- `notification-service` gửi email hoặc thông báo trạng thái.

Khi khách hàng đặt hàng, các dịch vụ phối hợp để kiểm tra hàng tồn, thu tiền, ghi nhận đơn và gửi thông báo. Không dịch vụ riêng lẻ nào đại diện cho toàn bộ quy trình. Hệ thống mô tả mối liên hệ và kết quả đầu cuối đó.

Một hệ thống có thể chứa nhiều dịch vụ và mỗi dịch vụ lại có nhiều thành phần. Một dịch vụ cũng có thể được dùng bởi nhiều hệ thống. Vì vậy, quan hệ giữa hệ thống và dịch vụ không phải lúc nào cũng là cây phân cấp đơn giản; mô hình cần hỗ trợ quan hệ tham chiếu và phụ thuộc khi thực tế yêu cầu.

Ở cấp hệ thống, IDP hoặc service catalog có thể lưu:

- Mục tiêu và phạm vi nghiệp vụ hoặc kỹ thuật.
- Các dịch vụ thành viên và các phụ thuộc bên ngoài.
- Nhóm chịu trách nhiệm tổng thể.
- Mức độ quan trọng và các yêu cầu vận hành liên hệ giữa nhiều dịch vụ.
- Tài liệu kiến trúc, sơ đồ luồng dữ liệu và hướng dẫn xử lý sự cố.

Ranh giới hệ thống nên dựa trên cách tổ chức quản lý và cách các năng lực phối hợp. Không nên mặc định một cụm Kubernetes, một tài khoản cloud hoặc một repository chính là một hệ thống. Chúng có thể là nơi triển khai hay nơi lưu mã của nhiều hệ thống khác nhau.

## 4. Tài nguyên là đối tượng được quản lý

Tài nguyên là đối tượng mà một bên có thể yêu cầu, tạo, cấu hình, kết nối, quan sát, thay đổi hoặc thu hồi trong quá trình phát triển và vận hành phần mềm. Trong IDP, tài nguyên thường là đơn vị mà self-service API và các bộ điều khiển nền tảng thao tác.

Các nhóm tài nguyên phổ biến gồm:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Tính toán | Máy ảo, container, workload, Kubernetes namespace | Cung cấp nơi chạy ứng dụng và tiến trình |
| Lưu trữ | Cơ sở dữ liệu, bucket đối tượng, volume | Lưu dữ liệu có vòng đời và yêu cầu truy cập xác định |
| Mạng | DNS record, load balancer, network policy, route | Kết nối dịch vụ và kiểm soát luồng truy cập |
| Danh tính và bảo mật | Service account, role, secret, certificate | Xác thực, phân quyền và bảo vệ thông tin |
| Phát hành phần mềm | Repository, pipeline, artifact registry | Build, kiểm tra, lưu trữ và phân phối phiên bản |
| Vận hành | Dashboard, alert rule, log sink, tracing configuration | Theo dõi sức khỏe và điều tra sự cố |

Tài nguyên có thể là đối tượng vật lý, dịch vụ cloud, đối tượng Kubernetes hoặc đối tượng logic do nền tảng quản lý. Ví dụ, một cơ sở dữ liệu được cung cấp từ dịch vụ quản trị của nhà cung cấp cloud là tài nguyên; một cấu hình dashboard cũng có thể là tài nguyên dù không phải máy móc hay thiết bị.

### 4.1. Dịch vụ và tài nguyên khác nhau thế nào?

Dịch vụ mô tả năng lực được cung cấp và hợp đồng sử dụng. Tài nguyên mô tả đối tượng cụ thể được quản lý để tạo ra hoặc hỗ trợ năng lực đó.

Với `order-service`, API quản lý đơn hàng là một phần của năng lực dịch vụ. Cơ sở dữ liệu PostgreSQL, hàng đợi thông điệp, namespace, tài khoản dịch vụ và chứng thư TLS là những tài nguyên mà dịch vụ có thể cần. Một số nền tảng biểu diễn chính dịch vụ như một loại resource trong API quản trị. Cách biểu diễn đó không làm mất khác biệt về ý nghĩa: đối tượng service vẫn mô tả năng lực và quyền sở hữu, còn các resource liên kết mô tả những đối tượng vận hành cụ thể.

Một tài nguyên cũng có thể được dùng chung bởi nhiều dịch vụ. Chẳng hạn, một cụm Kubernetes có thể chạy nhiều workload. Khi dùng chung, mô hình cần thể hiện phạm vi chia sẻ, quyền sở hữu, hạn mức và trách nhiệm vận hành. Nếu không, việc xóa một dịch vụ có thể vô tình ảnh hưởng đến tài nguyên mà dịch vụ khác đang sử dụng.

### 4.2. Thuộc tính cần có của một tài nguyên

Một mô hình tài nguyên hữu ích thường lưu các nhóm thông tin sau:

- **Định danh:** ID ổn định, tên hiển thị, loại tài nguyên và phiên bản mô hình.
- **Phạm vi:** tài khoản hoặc dự án cloud, vùng, cụm, namespace hay phạm vi quản lý tương ứng.
- **Quan hệ:** dịch vụ, thành phần và môi trường liên quan; các tài nguyên phụ thuộc hoặc dùng chung.
- **Quyền sở hữu:** nhóm yêu cầu, nhóm vận hành và bên chịu trách nhiệm khi có sự cố.
- **Cấu hình:** kích thước, phiên bản, tham số kết nối và các lựa chọn được phép.
- **Chính sách:** quyền truy cập, mã hóa, sao lưu, lưu giữ dữ liệu, hạn mức và yêu cầu phê duyệt.
- **Vòng đời và trạng thái:** yêu cầu, cấp phát, sẵn sàng, suy giảm, cập nhật, thu hồi hoặc lỗi.
- **Dấu vết vận hành:** thời điểm tạo, lần cập nhật gần nhất, nguồn tạo và liên kết đến log hoặc sự kiện quản trị.

Không phải tài nguyên nào cũng cần mọi thuộc tính. Một DNS record và một cơ sở dữ liệu có vòng đời, cấu hình và chính sách khác nhau. Mô hình nên có phần thuộc tính chung cùng phần mở rộng theo loại tài nguyên, thay vì ép mọi loại vào một bộ trường không phù hợp.

### 4.3. Vòng đời tài nguyên

Một quy trình self-service thường đi qua các trạng thái như sau:

1. **Requested:** yêu cầu đã được gửi và có định danh để theo dõi.
2. **Provisioning:** nền tảng kiểm tra chính sách và đang tạo tài nguyên ở hệ thống đích.
3. **Ready:** tài nguyên đã sẵn sàng và thông tin kết nối hoặc tham chiếu cần thiết đã được công bố cho bên được phép.
4. **Updating hoặc Degraded:** tài nguyên đang thay đổi hoặc không đáp ứng đầy đủ trạng thái mong muốn.
5. **Deleting:** nền tảng đang thu hồi tài nguyên theo chính sách vòng đời.
6. **Deleted hoặc Failed:** thao tác đã kết thúc; kết quả và nguyên nhân lỗi được lưu để tra cứu.

Tên trạng thái cụ thể tùy cách triển khai, nhưng trạng thái cần phản ánh điều đã xảy ra ở hệ thống đích. Một yêu cầu được chấp nhận không có nghĩa tài nguyên đã sẵn sàng. IDP cần phân biệt trạng thái của yêu cầu với trạng thái thực tế của tài nguyên để người dùng biết khi nào có thể sử dụng.

## 5. Môi trường xác định ngữ cảnh triển khai

Môi trường là một ngữ cảnh có tên và các quy tắc riêng để xây dựng, kiểm thử hoặc vận hành phần mềm. Những tên thường gặp là `development`, `test`, `staging` và `production`. Môi trường quy định phiên bản cấu hình, danh tính, quyền truy cập, dữ liệu, kết nối mạng, hạn mức và chính sách được áp dụng cho workload cùng tài nguyên liên quan.

Ví dụ, `order-service` có thể được triển khai ở ba môi trường:

- **Development:** phục vụ phát triển hằng ngày, cho phép tạo dữ liệu thử nghiệm và thường có hạn mức thấp.
- **Staging:** mô phỏng gần với cấu hình production để kiểm tra tích hợp, hiệu năng và quy trình phát hành.
- **Production:** phục vụ người dùng thật, có yêu cầu chặt chẽ hơn về quyền truy cập, sao lưu, giám sát, khả năng phục hồi và thay đổi.

Mỗi môi trường có thể có cơ sở dữ liệu, hàng đợi, secret, danh tính và cấu hình riêng. Việc tách biệt này giảm nguy cơ dữ liệu thử nghiệm ảnh hưởng đến dữ liệu thật, đồng thời cho phép áp dụng chính sách phù hợp với mức độ rủi ro.

Môi trường là khái niệm logic; nó không nhất thiết bằng một cụm máy hay một tài khoản cloud. Một cụm có thể chứa nhiều môi trường nếu cơ chế cô lập đủ chặt chẽ. Ngược lại, một môi trường production có thể trải trên nhiều cụm, vùng hoặc tài khoản để đáp ứng yêu cầu sẵn sàng và phục hồi. Ranh giới môi trường cần được xác định bởi chính sách, quyền truy cập, dữ liệu và mục đích vận hành, sau đó mới ánh xạ vào hạ tầng thực tế.

Ngoài các môi trường dài hạn, IDP có thể tạo **môi trường tạm thời (ephemeral environment)** cho mỗi nhánh hoặc pull request. Nền tảng cấp các tài nguyên cần thiết, triển khai phiên bản cần kiểm tra và thu hồi môi trường sau khi công việc kết thúc hoặc hết thời hạn. Loại môi trường này giúp kiểm thử tích hợp sớm nhưng cần giới hạn chi phí, dữ liệu và quyền truy cập.

## 6. Cách các khái niệm liên kết trong mô hình IDP

Một mô hình thường gặp là hệ thống nhóm các dịch vụ; mỗi dịch vụ được tạo từ một hay nhiều thành phần; các thành phần sử dụng tài nguyên; và môi trường cung cấp ngữ cảnh để triển khai, cấu hình, bảo vệ và quan sát các đối tượng đó.

```mermaid
flowchart TB
    SYS["Hệ thống xử lý đơn hàng"]
    S1["order-service"]
    S2["payment-service"]
    S3["notification-service"]
    C1["API component"]
    C2["Worker component"]
    R1["Database"]
    R2["Message queue"]
    R3["Service identity"]
    E1["Development"]
    E2["Staging"]
    E3["Production"]

    SYS --> S1
    SYS --> S2
    SYS --> S3
    S1 --> C1
    S1 --> C2
    C1 --> R1
    C2 --> R2
    C1 --> R3
    E1 -. "ngữ cảnh triển khai" .-> C1
    E2 -. "ngữ cảnh triển khai" .-> C1
    E3 -. "ngữ cảnh triển khai" .-> C1
    E1 -. "phạm vi tài nguyên" .-> R1
    E2 -. "phạm vi tài nguyên" .-> R1
    E3 -. "phạm vi tài nguyên" .-> R1
```

Sơ đồ thể hiện quan hệ khái niệm, không phải cấu trúc bắt buộc cho mọi kiến trúc. Trong thực tế, một thành phần có thể dùng nhiều tài nguyên, một tài nguyên có thể được chia sẻ và một dịch vụ có thể tham gia nhiều luồng nghiệp vụ. Môi trường áp dụng cho nhiều thành phần và tài nguyên cùng lúc; không nên hiểu rằng mỗi thành phần chỉ có một môi trường hoặc mỗi môi trường phải có một cụm riêng.

Có thể kiểm tra cách phân loại bằng năm câu hỏi:

| Câu hỏi | Khái niệm cần mô tả |
|---|---|
| Năng lực nào được cung cấp và ai sử dụng nó? | Dịch vụ |
| Bộ phận nào thực hiện một phần trách nhiệm? | Thành phần |
| Những năng lực nào phối hợp để tạo kết quả đầu cuối? | Hệ thống |
| Đối tượng nào cần được tạo, cấu hình, cấp quyền hoặc thu hồi? | Tài nguyên |
| Đối tượng chạy trong ngữ cảnh nào và chịu chính sách gì? | Môi trường |

## 7. Ví dụ mô hình hóa một dịch vụ trong IDP

Giả sử đội Commerce muốn tạo `order-service`. Họ chọn template dịch vụ từ service catalog. Template thu thập thông tin cần thiết như tên, nhóm sở hữu, hệ thống, loại workload và các môi trường mục tiêu. IDP dùng thông tin đó để tạo repository, pipeline, bản ghi catalog và yêu cầu cấp tài nguyên theo chính sách.

Một bản mô tả rút gọn có thể trông như sau. Đây là ví dụ minh họa cách biểu diễn quan hệ, không phải schema cấu hình bắt buộc của một sản phẩm cụ thể:

```yaml
apiVersion: platform.example/v1alpha1
kind: Service
metadata:
  name: order-service
  owner: team-commerce
  system: order-platform
spec:
  description: Quan ly vong doi don hang
  components:
    - name: api
      type: application
    - name: worker
      type: background-worker
  environments:
    - development
    - staging
    - production
```

Các tài nguyên có thể được liên kết với dịch vụ và môi trường bằng những bản ghi riêng:

```yaml
apiVersion: platform.example/v1alpha1
kind: ResourceBinding
metadata:
  name: order-service-production-database
spec:
  serviceRef: order-service
  environmentRef: production
  resourceType: managed-postgresql
  ownership: platform-managed
  policies:
    encryption: required
    backup: required
```

Ví dụ trên cho thấy một dịch vụ có thể có nhiều thành phần và nhiều môi trường; mỗi môi trường lại liên kết với các tài nguyên cụ thể. Khi đội phát triển yêu cầu tạo cơ sở dữ liệu production, IDP kiểm tra quyền của nhóm, giới hạn tài nguyên, chính sách dữ liệu và quy trình phê duyệt trước khi gọi nhà cung cấp để cấp phát. Sau khi cấp phát, nền tảng cập nhật trạng thái, lưu quan hệ giữa tài nguyên với dịch vụ và môi trường, rồi công bố thông tin kết nối qua kênh an toàn.

Luồng self-service có thể diễn ra theo các bước:

1. Lập trình viên chọn template và khai báo chủ sở hữu, hệ thống, thành phần cùng môi trường cần tạo.
2. IDP xác thực đầu vào, kiểm tra quyền và áp dụng các chính sách mặc định.
3. Nền tảng tạo hoặc cập nhật các tài nguyên cần thiết thông qua API hay bộ điều khiển tương ứng.
4. IDP ghi nhận định danh, trạng thái, quan hệ phụ thuộc và dấu vết thay đổi vào resource inventory.
5. Pipeline triển khai thành phần vào môi trường được chọn và kết nối với tài nguyên qua danh tính, cấu hình hoặc secret được quản lý.
6. Công cụ quan sát thu thập trạng thái vận hành; catalog liên kết đến dashboard, cảnh báo, tài liệu và nhóm chịu trách nhiệm.

Nhờ mô hình thống nhất, lập trình viên có thể tự phục vụ theo một lộ trình chuẩn, còn đội nền tảng duy trì được khả năng kiểm soát quyền, chi phí, bảo mật và vòng đời.

## 8. Vai trò của service catalog và resource inventory

Service catalog và resource inventory thường liên quan chặt chẽ nhưng trả lời những câu hỏi khác nhau.

**Service catalog** tập trung vào năng lực và quyền sở hữu: dịch vụ nào tồn tại, phục vụ mục đích gì, thuộc hệ thống nào, do nhóm nào quản lý, có giao diện và phụ thuộc nào. Đây là nơi lập trình viên tìm hiểu cách sử dụng hoặc vận hành một dịch vụ.

**Resource inventory** tập trung vào đối tượng được quản lý: tài nguyên nào đã được yêu cầu hoặc cấp phát, nằm ở phạm vi nào, đang có trạng thái gì, áp dụng chính sách nào và được liên kết với dịch vụ hay môi trường nào. Đây là cơ sở để nền tảng theo dõi vòng đời, kiểm soát quyền và đối soát trạng thái mong muốn với trạng thái thực tế.

Hai danh mục cần tham chiếu qua định danh ổn định. Ví dụ, catalog lưu `order-service` và các thành phần của nó; inventory lưu cơ sở dữ liệu, hàng đợi, danh tính và namespace mà dịch vụ sử dụng. Khi tài nguyên thay đổi hoặc bị thu hồi, các liên kết cần được cập nhật để người vận hành không dựa vào thông tin cũ.

## 9. Những sai lệch thường gặp khi thiết kế mô hình

- **Coi mỗi container là một dịch vụ:** container thường là đơn vị đóng gói hoặc chạy workload. Một dịch vụ có thể gồm nhiều container, và một container chưa chắc cung cấp một năng lực độc lập.
- **Đồng nhất hệ thống với cụm hạ tầng:** một cụm có thể phục vụ nhiều hệ thống; một hệ thống cũng có thể chạy trên nhiều cụm. Hãy xác định ranh giới theo mục đích và trách nhiệm.
- **Coi môi trường chỉ là tên cụm:** tên `production` không tự tạo ra cô lập. Cần xác định rõ quyền, dữ liệu, cấu hình, mạng và chính sách của môi trường.
- **Chỉ lưu tài nguyên mà không lưu chủ sở hữu:** khi có sự cố hoặc cần thu hồi, không rõ ai chịu trách nhiệm và dịch vụ nào bị ảnh hưởng.
- **Không biểu diễn phụ thuộc:** việc thay đổi hoặc xóa một tài nguyên có thể gây tác động ngoài dự kiến nếu inventory không lưu quan hệ sử dụng.
- **Đưa bí mật vào metadata:** catalog và inventory nên lưu tham chiếu hoặc thông tin mô tả cần thiết; secret và dữ liệu nhạy cảm phải được quản lý qua cơ chế bảo mật phù hợp.
- **Nhầm trạng thái yêu cầu với trạng thái tài nguyên:** API trả về yêu cầu đã nhận không chứng minh tài nguyên đã sẵn sàng. Cần theo dõi tiến trình cấp phát và kết quả ở hệ thống đích.

Khi thiết kế, nên ưu tiên một mô hình đủ rõ để trả lời được ai sở hữu đối tượng, đối tượng phục vụ mục đích gì, liên kết với những gì, tồn tại ở môi trường nào và được quản lý theo chính sách nào. Có thể mở rộng thuộc tính theo từng loại tài nguyên khi nhu cầu thực tế xuất hiện.

## 10. Kết luận

Dịch vụ mô tả năng lực được cung cấp; thành phần mô tả bộ phận thực hiện năng lực; hệ thống mô tả tập hợp phối hợp để tạo kết quả đầu cuối; tài nguyên là đối tượng được cấp phát và quản lý; môi trường xác định ngữ cảnh triển khai cùng các chính sách áp dụng. Năm khái niệm tạo thành nền tảng ngữ nghĩa cho mô hình tài nguyên của Internal Developer Platform.

Khi chúng được biểu diễn nhất quán và liên kết bằng định danh rõ ràng, service catalog giúp lập trình viên tìm và hiểu dịch vụ, resource inventory giúp nền tảng quản lý vòng đời tài nguyên, còn self-service API có thể biến yêu cầu của lập trình viên thành các thao tác có kiểm soát, có thể quan sát và có thể truy vết.
