# Asset inventory: kiểm kê tài sản phục vụ quản lý bề mặt tấn công

**Asset inventory** là danh mục có cấu trúc ghi nhận những tài sản công nghệ mà tổ chức sở hữu, quản lý, sử dụng hoặc phụ thuộc vào. Trong quản lý bề mặt tấn công, danh mục này giúp xác định hệ thống có những thành phần nào, chúng nằm ở đâu, ai chịu trách nhiệm, có thể được tiếp cận bằng cách nào và liên quan đến dữ liệu hoặc dịch vụ quan trọng nào.

Một danh mục tài sản hữu ích không chỉ là danh sách máy chủ hay địa chỉ IP. Nó cần bao quát ứng dụng, API, tên miền, tài nguyên cloud, thiết bị, danh tính, tài khoản dịch vụ, mạng, kho dữ liệu, repository, pipeline, artifact và dịch vụ của bên thứ ba. Các tài sản cũng cần được nối với nhau để hiểu một điểm vào có thể dẫn đến thành phần nào và một sự cố có thể lan truyền qua những quan hệ nào.

Mục tiêu của kiểm kê không phải là thu thập càng nhiều bản ghi càng tốt. Mục tiêu là tạo ra một bức tranh đủ chính xác, cập nhật và có chủ sở hữu để hỗ trợ quyết định bảo mật: xác định điểm phơi lộ, đánh giá mức quan trọng, ưu tiên gia cố, lập phạm vi kiểm thử và theo dõi thay đổi. Một tài sản không có chủ sở hữu hoặc không rõ trạng thái sẽ khó được xử lý đúng lúc, ngay cả khi công cụ đã phát hiện nó.

## Asset inventory và các danh mục liên quan

Các hệ thống quản lý thường có nhiều danh mục khác nhau. Chúng bổ sung cho nhau nhưng phục vụ những mục đích riêng.

| Danh mục | Câu hỏi chính | Ví dụ thông tin |
|---|---|---|
| Asset inventory | Tổ chức có những tài sản nào và ai chịu trách nhiệm? | Tên, loại, môi trường, chủ sở hữu, vị trí, trạng thái |
| Attack surface inventory | Tài sản nào có thể bị tiếp cận và qua những điểm vào nào? | Tên miền, endpoint, IP công khai, cổng, giao diện quản trị, kết nối bên thứ ba |
| Vulnerability inventory | Tài sản có điểm yếu đã biết nào? | CVE, cấu hình sai, phiên bản dễ bị tấn công, mức độ nghiêm trọng |
| Configuration inventory | Tài sản đang được cấu hình như thế nào? | Phiên bản, chính sách IAM, quy tắc mạng, trạng thái mã hóa |
| Data inventory | Dữ liệu nào được xử lý, lưu trữ hoặc truyền đi? | Loại dữ liệu, nơi lưu, mục đích, thời hạn lưu, phân loại |
| Service catalog / CMDB | Dịch vụ và thành phần hạ tầng liên hệ với nhau ra sao? | Dịch vụ nghiệp vụ, máy chủ hỗ trợ, quan hệ phụ thuộc, nhóm vận hành |

Ví dụ, một máy ảo có thể xuất hiện trong asset inventory với mã định danh, chủ sở hữu và môi trường; trong attack surface inventory với địa chỉ IP công khai và cổng được công bố; trong vulnerability inventory với các lỗ hổng của hệ điều hành; và trong configuration inventory với trạng thái cập nhật, mã hóa cùng chính sách truy cập. Dùng chung định danh hoặc khóa liên kết giúp các danh mục tham chiếu cùng một tài sản mà không làm mất ngữ cảnh riêng.

## Phạm vi tài sản cần kiểm kê

Phạm vi phụ thuộc kiến trúc và mục tiêu của tổ chức. Với một hệ thống hiện đại, nên xem xét ít nhất các nhóm sau:

| Nhóm tài sản | Thành phần điển hình | Ví dụ điểm cần nhận diện |
|---|---|---|
| Ứng dụng và dịch vụ | Web, mobile backend, dịch vụ nghiệp vụ, ứng dụng SaaS, ứng dụng nội bộ | URL, môi trường, chủ sở hữu, chức năng, dữ liệu xử lý |
| API và giao diện | REST, GraphQL, gRPC, webhook, API gateway, giao diện quản trị | Endpoint, phương thức, cơ chế xác thực, nhóm người dùng, mức công khai |
| Tên miền và DNS | Registered domain, subdomain, zone, bản ghi, nameserver, chứng thư | Đích đến, registrar/DNS provider, thời hạn, dịch vụ phụ thuộc |
| Hạ tầng và cloud | Tài khoản/subscription/project, VM, container, Kubernetes, serverless, storage, database, load balancer | Vùng, mạng, tài nguyên công khai, chính sách IAM, trạng thái hoạt động |
| Thiết bị và máy trạm | Laptop, desktop, mobile, máy chủ vật lý, thiết bị mạng | Người dùng, hệ điều hành, trạng thái quản lý, kết nối và quyền cục bộ |
| Danh tính và quyền | Tài khoản người dùng, tài khoản đặc quyền, service account, workload identity, ứng dụng OAuth, khóa và token | Chủ sở hữu, quyền, phạm vi, thời hạn, MFA, quan hệ với tài sản khác |
| Mạng và kết nối | VPC/VNet, subnet, firewall, VPN, ingress/egress, DNS resolver, bastion | Phạm vi định tuyến, nguồn và đích, giao thức, phân đoạn, kết nối đối tác |
| Dữ liệu và lưu trữ | Database, object storage, file share, backup, data lake, hàng đợi thông điệp | Chủ sở hữu dữ liệu, phân loại, nơi lưu, mã hóa, quyền truy cập |
| Chuỗi cung ứng phần mềm | Repository, CI runner, pipeline, package registry, container image, artifact, dependency | Quyền ghi, nguồn gốc, quy trình build, chữ ký, quyền triển khai |
| Bên thứ ba và tích hợp | Nhà cung cấp cloud/SaaS, đối tác API, cổng thanh toán, nền tảng hỗ trợ | Dữ liệu trao đổi, quyền tích hợp, hợp đồng, đầu mối và trách nhiệm |

Không phải mọi nhóm đều phải được quản lý ở cùng một mức chi tiết. Một dịch vụ trọng yếu cần quan hệ phụ thuộc và quyền truy cập rõ hơn một tài nguyên thử nghiệm tạm thời. Tuy vậy, tài sản tạm thời hoặc ít quan trọng vẫn cần có trạng thái, thời hạn và cơ chế thu hồi để tránh tồn tại ngoài kiểm soát.

## Thiết kế bản ghi tài sản

Trước khi thu thập dữ liệu, cần thống nhất cấu trúc bản ghi. Nếu mỗi nhóm ghi theo cách riêng, danh mục sẽ khó đối soát, khó phát hiện bản ghi trùng và khó tự động hóa.

### Các trường thông tin cốt lõi

| Trường | Nội dung cần ghi | Lý do |
|---|---|---|
| Asset ID | Định danh ổn định trong danh mục hoặc ID gốc của nhà cung cấp | Liên kết bản ghi qua nhiều nguồn và nhiều lần cập nhật |
| Tên và loại | Tên dễ hiểu, loại tài sản và phân loại phụ | Giúp người vận hành nhận biết tài sản |
| Chủ sở hữu | Nhóm nghiệp vụ, nhóm kỹ thuật và đầu mối liên hệ | Xác định người xác minh và xử lý |
| Môi trường | Development, test, staging, production hoặc môi trường khác | Phân biệt mức độ tin cậy và ảnh hưởng |
| Vị trí | Tài khoản cloud, project, region, mạng, văn phòng hoặc nhà cung cấp | Xác định nơi tài sản tồn tại |
| Trạng thái vòng đời | Đề xuất, hoạt động, tạm dừng, ngừng hoặc chờ xóa | Tránh nhầm tài sản cũ với tài sản đang phục vụ |
| Mức độ tiếp cận | Công khai, nội bộ, đối tác, quản trị hoặc cô lập | Đánh giá khả năng bị tiếp cận |
| Dữ liệu và mức quan trọng | Loại dữ liệu, độ nhạy và tác động đến nghiệp vụ | Xác định hậu quả nếu tài sản bị xâm phạm |
| Danh tính và quyền | Tài khoản, vai trò, nhóm và cơ chế xác thực có thể truy cập | Hiểu ai hoặc thành phần nào có quyền |
| Quan hệ phụ thuộc | Dịch vụ gọi đến, dịch vụ phụ thuộc, nguồn dữ liệu và đích dữ liệu | Xây dựng sơ đồ luồng và đường tấn công |
| Nguồn dữ liệu | Hệ thống phát hiện hoặc người xác nhận | Đánh giá độ tin cậy và truy vết |
| Thời điểm | Lần đầu thấy, lần cuối thấy, lần xác minh và lần cập nhật | Đánh giá độ mới của bản ghi |
| Độ tin cậy | Đã xác minh, có bằng chứng một phần hoặc chưa xác minh | Tránh coi dữ liệu suy luận là sự thật |
| Nhãn và phân loại | Nhãn ứng dụng, nhóm hệ thống, mức rủi ro hoặc phạm vi kiểm thử | Lọc và tổng hợp theo mục tiêu |

Không phải trường nào cũng áp dụng cho mọi loại tài sản. Ví dụ, chứng thư có ngày hết hạn, còn tài khoản người dùng có trạng thái MFA và thời điểm đăng nhập gần nhất. Nên dùng các trường chung để tìm kiếm và liên kết, sau đó mở rộng theo từng loại tài sản.

### Phân biệt định danh và tên hiển thị

Tên hiển thị có thể thay đổi hoặc trùng nhau. Nên ưu tiên định danh ổn định do hệ thống nguồn cấp, chẳng hạn resource ID của cloud, device ID, repository ID hoặc định danh nội bộ. Với tài sản không có ID chung, tạo khóa liên kết theo quy tắc đã thống nhất và lưu lại bằng chứng dùng để ghép nối.

Không nên ghép tài sản chỉ dựa vào tên gần giống. Hai máy chủ có thể có cùng hostname ở hai môi trường; một IP có thể được tái sử dụng; một endpoint có thể thay đổi backend. Cần kết hợp loại tài sản, tài khoản, môi trường, nhà cung cấp, thời điểm và quan hệ kỹ thuật để tránh hợp nhất sai.

## Nguồn dữ liệu để xây dựng inventory

Một inventory tốt thường được tổng hợp từ nhiều nguồn. Mỗi nguồn có góc nhìn và giới hạn riêng, vì vậy cần ghi nhận nguồn gốc và thời điểm cập nhật.

| Nguồn | Loại dữ liệu thường cung cấp | Giới hạn cần lưu ý |
|---|---|---|
| CMDB và service catalog | Dịch vụ, chủ sở hữu, quan hệ phụ thuộc đã khai báo | Có thể chậm hơn cấu hình thực tế hoặc thiếu tài sản mới |
| Cloud control plane | Tài nguyên, tài khoản, vùng, cấu hình và tag | Chỉ thấy phạm vi tài khoản/quyền đã kết nối |
| IaC repository | Tài nguyên dự kiến tạo, cấu hình và lịch sử thay đổi | Có thể khác trạng thái đang chạy nếu có thay đổi ngoài IaC |
| DNS và Certificate Transparency | Tên miền, subdomain và dấu vết chứng thư | Không tự chứng minh quyền sở hữu hoặc dịch vụ còn hoạt động |
| EDR/MDM | Thiết bị, trạng thái quản lý, người dùng và hệ điều hành | Có thể thiếu thiết bị chưa đăng ký hoặc đã ngắt kết nối lâu ngày |
| IAM/IdP | Người dùng, nhóm, service principal, vai trò và ứng dụng | Không nhất thiết cho biết tài sản nào đang dùng quyền đó |
| API gateway và service mesh | API, route, dịch vụ gọi nhau và lưu lượng | Có thể bỏ sót API không đi qua gateway hoặc traffic ngoài phạm vi |
| CI/CD và artifact registry | Repository, runner, workflow, image, package và lần triển khai | Cần liên kết với môi trường thực tế và chủ sở hữu |
| Scanner và công cụ giám sát | Tài sản quan sát được, cổng, dịch vụ, phiên bản hoặc dấu hiệu phơi lộ | Kết quả phụ thuộc phạm vi, thời điểm và khả năng quan sát |
| Hồ sơ mua sắm và nhà cung cấp | Hợp đồng, tài khoản dịch vụ, đầu mối và trách nhiệm | Thường không mô tả chi tiết cấu hình kỹ thuật |
| Nhóm sản phẩm và vận hành | Mục đích, mức quan trọng, lịch sử và phụ thuộc nghiệp vụ | Cần xác nhận bằng dữ liệu hoặc bằng chứng vận hành khi phù hợp |

Ưu tiên nguồn có thẩm quyền đối với từng loại dữ liệu. Ví dụ, cloud control plane là nguồn phù hợp để xác nhận trạng thái một VM trong tài khoản cloud đã kết nối; nhóm sản phẩm là nguồn phù hợp để xác nhận mục đích nghiệp vụ; IdP là nguồn phù hợp để xác nhận nhóm và vai trò danh tính. Không nên dùng một nguồn duy nhất để trả lời mọi câu hỏi.

## Quy trình xây dựng và duy trì asset inventory

### 1. Xác định phạm vi kiểm kê

Ghi rõ tổ chức, sản phẩm, môi trường, tài khoản cloud, mạng, tên miền, thiết bị, nhà cung cấp và khoảng thời gian thuộc phạm vi. Xác định những gì nằm ngoài phạm vi cùng lý do. Nếu cần đánh giá bề mặt tấn công bên ngoài, xác định rõ các tên miền, IP, tổ chức pháp lý và tài sản được phép quan sát hoặc kiểm thử.

Phạm vi càng rõ thì kết quả càng có thể giải thích. Một inventory chỉ bao gồm tài khoản cloud production không thể được xem là danh mục đầy đủ của toàn bộ chuỗi phát triển nếu repository, CI/CD và danh tính triển khai nằm ngoài phạm vi.

### 2. Thu thập dữ liệu từ các nguồn phù hợp

Kết nối hoặc xuất dữ liệu từ các nguồn đã chọn. Ghi lại thời điểm thu thập, phạm vi quyền, bộ lọc và trạng thái kết nối. Khi dùng công cụ khám phá chủ động, chỉ thực hiện trong phạm vi được phê duyệt, với giới hạn tốc độ và điều kiện vận hành phù hợp. Dữ liệu thụ động hoặc API quản trị thường là điểm bắt đầu ít gây ảnh hưởng hơn.

### 3. Chuẩn hóa và hợp nhất bản ghi

Chuẩn hóa loại tài sản, môi trường, tên, định dạng địa chỉ, tài khoản và nhãn. Dùng ID ổn định để liên kết bản ghi từ nhiều nguồn. Giữ lại các giá trị gốc, nguồn và thời điểm để có thể điều tra khi dữ liệu mâu thuẫn.

Khi hai nguồn bất đồng, không ghi đè âm thầm. Xác định nguồn nào có thẩm quyền cho trường đó, lưu trạng thái cần xác minh và giao chủ sở hữu xử lý. Ví dụ, một tài nguyên cloud có thể được gắn tag `staging` trong CMDB nhưng nằm trong tài khoản production; đây là bất nhất cần xác minh, không nên tự động chọn một giá trị.

### 4. Gắn chủ sở hữu và ngữ cảnh nghiệp vụ

Tài sản phải có đầu mối chịu trách nhiệm. Nếu chưa tìm được chủ sở hữu, gắn trạng thái “chưa xác định”, ghi nhóm phát hiện và thời hạn xử lý. Bổ sung mức độ quan trọng, loại dữ liệu, môi trường, khả năng tiếp cận và dịch vụ nghiệp vụ liên quan.

### 5. Nối quan hệ giữa các tài sản

Ghi nhận các quan hệ như ứng dụng chạy trên cluster nào, API gọi dịch vụ nào, service account truy cập database nào, domain trỏ đến load balancer nào, pipeline triển khai artifact vào môi trường nào và nhà cung cấp nào xử lý dữ liệu. Quan hệ có thể có hướng và loại cụ thể: “chạy trên”, “gọi”, “xác thực qua”, “lưu dữ liệu tại”, “triển khai tới” hoặc “quản lý bởi”.

### 6. Xác minh và đánh giá độ mới

Đối chiếu mẫu hoặc toàn bộ bản ghi quan trọng với hệ thống nguồn và chủ sở hữu. Kiểm tra tài sản còn hoạt động, có thực sự thuộc phạm vi và thông tin có đủ mới không. Ghi nhận thời điểm xác minh và bằng chứng. Một bản ghi chỉ được nhìn thấy trong quá khứ không đồng nghĩa tài sản vẫn đang tồn tại.

### 7. Phát hiện tài sản mới, thay đổi và tài sản mồ côi

So sánh các lần thu thập để tìm tài sản mới, thay đổi cấu hình, tài sản biến mất và bản ghi không còn được nguồn nào xác nhận. “Không còn nhìn thấy” có thể do lỗi kết nối hoặc quyền truy cập bị thu hồi, vì vậy cần phân biệt tài sản đã ngừng với nguồn dữ liệu đang mất khả năng quan sát.

### 8. Đưa inventory vào quy trình vận hành

Sử dụng inventory trong quản lý thay đổi, rà soát quyền, quản lý lỗ hổng, ứng phó sự cố, đánh giá nhà cung cấp và lập kế hoạch kiểm thử. Mỗi thay đổi kiến trúc hoặc triển khai mới nên cập nhật tài sản và quan hệ liên quan. Định kỳ báo cáo các bản ghi chưa có chủ sở hữu, chưa xác minh hoặc quá hạn rà soát.

## Mô hình quan hệ và sơ đồ tài sản

Danh mục dạng bảng hữu ích để tìm kiếm, nhưng các quan hệ giữa tài sản thường quan trọng hơn khi phân tích đường tấn công. Có thể biểu diễn inventory dưới dạng đồ thị: nút là tài sản hoặc danh tính, cạnh là quan hệ truy cập, vận hành hoặc phụ thuộc.

```mermaid
flowchart TD
    USER[Người dùng] --> IDP[Nhà cung cấp danh tính]
    IDP --> APP[Ứng dụng web]
    APP --> API[API gateway]
    API --> SVC[Dịch vụ đơn hàng]
    SVC --> DB[(Cơ sở dữ liệu)]
    SA[Service account] --> SVC
    DOM[api.example.com] --> API
    PIPE[CI/CD pipeline] --> ART[Container image]
    ART --> CLUSTER[Kubernetes cluster]
    CLUSTER --> SVC
    VENDOR[Nhà cung cấp thanh toán] <--> SVC
```

Trong sơ đồ, một ứng dụng không chỉ liên quan đến máy chủ chạy nó. Nó còn phụ thuộc vào danh tính, API gateway, database, pipeline triển khai, artifact và nhà cung cấp. Khi một tài sản thay đổi, cần đánh giá những nút và quan hệ bị ảnh hưởng.

Một quan hệ nên có các thuộc tính như nguồn, đích, loại quan hệ, quyền hoặc giao thức, nguồn bằng chứng, thời điểm quan sát và trạng thái xác minh. Ví dụ, cạnh “service account truy cập database” cần ghi rõ quyền đọc/ghi, phạm vi database và cách xác thực; chỉ ghi “có kết nối” là chưa đủ để đánh giá rủi ro.

## Ví dụ: inventory cho một dịch vụ thương mại điện tử

Giả sử một dịch vụ thương mại điện tử có website, API di động, Kubernetes trên cloud, cơ sở dữ liệu đơn hàng, hệ thống đăng nhập, pipeline CI/CD và nhà cung cấp thanh toán.

| Asset ID | Tài sản | Loại | Môi trường / tiếp cận | Chủ sở hữu | Quan hệ chính |
|---|---|---|---|---|---|
| APP-01 | Website bán hàng | Ứng dụng | Production / công khai | Nhóm Web | Gọi API-01, xác thực qua ID-01 |
| API-01 | API đơn hàng | API | Production / công khai qua gateway | Nhóm API | Gọi DB-01, dùng SA-01 |
| DB-01 | Cơ sở dữ liệu đơn hàng | Database | Production / nội bộ | Nhóm Data Platform | Nhận truy cập từ API-01 |
| ID-01 | Dịch vụ danh tính | IdP | Dịch vụ dùng chung | Nhóm Identity | Xác thực người dùng và cấp token |
| SA-01 | Service account xử lý đơn | Danh tính workload | Production / quyền máy | Nhóm API | Truy cập DB-01 theo quyền được cấp |
| CL-01 | Kubernetes cluster | Hạ tầng cloud | Production / mặt phẳng quản trị hạn chế | Nhóm Platform | Chạy API-01 và các workload liên quan |
| CI-01 | Pipeline phát hành | Chuỗi cung ứng | Quyền triển khai có kiểm soát | Nhóm DevOps | Tạo artifact và triển khai CL-01 |
| VND-01 | Cổng thanh toán | Bên thứ ba | Tích hợp qua API | Nhóm Payments | Trao đổi trạng thái giao dịch với API-01 |

Từ inventory này, nhóm có thể hỏi: API-01 có đang công khai đúng qua gateway không; SA-01 có quyền vượt quá nhu cầu không; CI-01 có thể triển khai trực tiếp vào production không; DB-01 có bị truy cập từ workload không liên quan không; và VND-01 nhận những dữ liệu nào. Những câu hỏi này kết nối kiểm kê với đánh giá bề mặt tấn công và ưu tiên kiểm soát.

## Ưu tiên tài sản trong inventory

Không nên ưu tiên chỉ theo số lượng hoặc giá trị kỹ thuật đơn lẻ. Một tài sản cần được đánh giá theo nhiều yếu tố:

- **Mức độ quan trọng nghiệp vụ:** dịch vụ có hỗ trợ hoạt động thiết yếu hoặc giao dịch quan trọng không?
- **Độ nhạy dữ liệu:** tài sản có xử lý thông tin cá nhân, tài chính, bí mật kinh doanh hoặc thông tin xác thực không?
- **Khả năng tiếp cận:** có công khai trên Internet, cho đối tác truy cập, hay chỉ nội bộ?
- **Quyền và mức tác động:** tài sản có quyền quản trị, quyền triển khai, quyền truy cập nhiều hệ thống hoặc khả năng thay đổi dữ liệu quan trọng không?
- **Mức phụ thuộc:** bao nhiêu dịch vụ quan trọng phụ thuộc vào tài sản này?
- **Tình trạng kiểm soát:** MFA, phân đoạn mạng, cập nhật, giám sát và sao lưu có được áp dụng không?
- **Độ tin cậy của dữ liệu inventory:** thông tin về chủ sở hữu, cấu hình và trạng thái đã được xác minh gần đây chưa?

Một máy chủ thử nghiệm có IP công khai và chứa dữ liệu thật có thể cần ưu tiên cao hơn một máy chủ production được cô lập tốt. Một service account không có IP công khai nhưng có quyền quản trị rộng cũng có thể là tài sản rủi ro cao. Đánh giá phải xét bối cảnh và đường tác động, không dựa riêng vào nhãn môi trường.

Có thể dùng các mức ưu tiên vận hành như sau:

| Mức | Tiêu chí gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Tài sản trọng yếu đang phơi lộ hoặc có dấu hiệu bị kiểm soát trái phép; quyền có thể gây tác động lớn | Xác minh ngay, giới hạn truy cập hoặc cô lập theo quy trình ứng phó |
| Cao | Công khai, xử lý dữ liệu nhạy cảm, quyền rộng hoặc có phụ thuộc quan trọng; kiểm soát chưa đầy đủ | Gán chủ sở hữu và kế hoạch khắc phục có thời hạn ngắn |
| Trung bình | Tài sản có phạm vi hạn chế, kiểm soát cơ bản hiện diện nhưng còn thiếu sót | Đưa vào kế hoạch cải thiện và rà soát định kỳ |
| Thấp | Tài sản ít quan trọng, giới hạn tiếp cận và có kiểm soát phù hợp | Duy trì giám sát và cập nhật theo vòng đời |

Đây là cách phân nhóm tham khảo. Tổ chức cần định nghĩa tiêu chí, thời hạn và quy trình phản ứng phù hợp với khẩu vị rủi ro và yêu cầu nội bộ.

## Chất lượng dữ liệu và quản trị inventory

Một inventory lớn nhưng lỗi thời có thể gây hiểu nhầm. Chất lượng cần được quản lý như một phần của quy trình bảo mật.

### Trạng thái bản ghi

Nên dùng trạng thái rõ ràng, có định nghĩa nhất quán:

- **Đã xác minh:** có nguồn có thẩm quyền hoặc chủ sở hữu xác nhận trong khoảng thời gian quy định.
- **Quan sát được:** công cụ phát hiện tài sản nhưng chưa xác minh quyền sở hữu hoặc mục đích.
- **Chờ xác minh:** có mâu thuẫn hoặc thiếu thông tin; đã có người xử lý và hạn hoàn tất.
- **Không còn hoạt động:** đã xác nhận ngừng sử dụng và các phụ thuộc đã được xử lý.
- **Không quan sát được:** nguồn dữ liệu hiện không còn trả về bản ghi; chưa đủ bằng chứng để kết luận tài sản đã bị xóa.

Phân biệt “không còn hoạt động” với “không quan sát được” giúp tránh xóa nhầm tài sản khi connector hoặc scanner bị lỗi.

### Độ mới và tần suất cập nhật

Tần suất cập nhật nên phù hợp với tốc độ thay đổi và mức độ quan trọng. Tài nguyên cloud, endpoint công khai, danh tính đặc quyền và thay đổi DNS có thể cần cập nhật thường xuyên hoặc theo sự kiện. Tài sản ít thay đổi có thể được xác nhận theo chu kỳ dài hơn. Mỗi loại tài sản nên có thời hạn tối đa cho lần xác minh gần nhất; quá thời hạn thì đánh dấu cần rà soát.

### Kiểm soát thay đổi và quyền sửa dữ liệu

Ghi lại ai thêm, sửa, hợp nhất hoặc ngừng một bản ghi; nguồn dữ liệu nào tạo thay đổi; thời điểm; lý do; và bằng chứng phê duyệt nếu cần. Giới hạn quyền sửa các trường quan trọng như chủ sở hữu, trạng thái, mức quan trọng và phạm vi tiếp cận. Nếu có thể, đồng bộ tự động các trường kỹ thuật từ nguồn có thẩm quyền và dành bước xác nhận của con người cho ngữ cảnh nghiệp vụ.

### Chỉ số đánh giá chất lượng

Các chỉ số hữu ích gồm:

- Tỷ lệ tài sản có chủ sở hữu đã xác minh.
- Tỷ lệ tài sản có môi trường, mức tiếp cận và mức quan trọng rõ ràng.
- Tỷ lệ bản ghi được xác minh trong thời hạn quy định.
- Số lượng bản ghi trùng, mâu thuẫn hoặc chưa rõ trạng thái.
- Số tài sản quan sát được nhưng chưa có trong danh mục quản lý.
- Số tài sản không còn hoạt động nhưng vẫn còn quyền, bản ghi DNS hoặc tài nguyên phụ thuộc.
- Thời gian từ khi phát hiện tài sản mới đến khi gán chủ sở hữu.
- Tỷ lệ thay đổi quan trọng được cập nhật vào inventory trong thời hạn mục tiêu.

Không nên tối ưu chỉ số bằng cách loại bỏ bản ghi khó xác minh. Bản ghi chưa rõ chủ sở hữu chính là tín hiệu cần xử lý; nên đo cả số lượng và thời gian tồn tại của các trường hợp này.

## Những sai lầm thường gặp

- **Chỉ kiểm kê máy chủ và IP.** Cách này bỏ sót API, danh tính, ứng dụng SaaS, dữ liệu, repository, pipeline và quyền của nhà cung cấp.
- **Dùng CMDB làm nguồn duy nhất.** CMDB có thể chứa thông tin nghiệp vụ tốt nhưng không phải lúc nào cũng phản ánh tài nguyên đang chạy hoặc điểm phơi lộ thực tế.
- **Coi mọi phát hiện tự động là tài sản đã xác minh.** Scanner có thể thấy tài sản của bên thứ ba, bản ghi cũ hoặc địa chỉ được tái sử dụng; cần xác minh quyền sở hữu và trạng thái.
- **Chỉ lưu tên tài sản mà không lưu quan hệ.** Không biết ứng dụng phụ thuộc vào danh tính, database hoặc pipeline nào sẽ làm khó việc phân tích đường tấn công.
- **Không gán chủ sở hữu.** Không có đầu mối đồng nghĩa không ai chịu trách nhiệm xác nhận, gia cố hoặc ngừng tài sản.
- **Xóa tài sản ngay khi không còn thấy trong nguồn dữ liệu.** Mất kết nối hoặc thiếu quyền có thể làm dữ liệu biến mất tạm thời; cần xác minh trước khi đổi trạng thái.
- **Không phân biệt môi trường và mức độ tiếp cận.** Nhãn `development` không làm cho một endpoint công khai hoặc dữ liệu thật trở nên ít rủi ro.
- **Lập danh mục một lần.** Hệ thống thay đổi theo triển khai, thay đổi nhân sự, nhà cung cấp và cấu hình; inventory phải được duy trì liên tục.

## Tự kiểm tra

1. Asset inventory khác attack surface inventory và vulnerability inventory ở điểm nào?
2. Vì sao cần định danh ổn định thay vì chỉ dùng tên hiển thị hoặc hostname?
3. Những nguồn nào phù hợp để xác minh tài nguyên cloud, danh tính, mục đích nghiệp vụ và điểm phơi lộ?
4. Vì sao trạng thái “không quan sát được” không thể tự động chuyển thành “đã ngừng hoạt động”?
5. Những quan hệ nào giữa ứng dụng, service account, database và pipeline cần được lưu để hỗ trợ phân tích đường tấn công?
6. Những yếu tố nào nên được dùng để ưu tiên tài sản cần gia cố trước?

## Kết luận

Asset inventory là nền tảng dữ liệu để hiểu tổ chức đang sở hữu, vận hành và phụ thuộc vào những tài sản nào. Một danh mục có giá trị cần bao quát nhiều lớp, dùng định danh ổn định, ghi nhận chủ sở hữu và ngữ cảnh, nối quan hệ giữa tài sản, lưu nguồn bằng chứng và cập nhật theo vòng đời. Khi được duy trì với chất lượng dữ liệu tốt, inventory giúp xác định bề mặt phơi lộ, ưu tiên kiểm soát, khoanh vùng kiểm thử và phản ứng chính xác hơn khi hệ thống thay đổi hoặc xảy ra sự cố.
