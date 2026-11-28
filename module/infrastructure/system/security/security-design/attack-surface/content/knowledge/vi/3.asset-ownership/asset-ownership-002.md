# Application asset

## Mục tiêu bài học

Sau bài này, bạn có thể xác định tài sản của một ứng dụng, phân biệt các nhóm tài sản cần quản lý, xây dựng hồ sơ kiểm kê có chủ sở hữu, phân loại theo giá trị và mức độ phơi lộ, đồng thời duy trì mối liên hệ giữa tài sản, dữ liệu, danh tính, dịch vụ phụ thuộc và điểm vào. Bạn sẽ biết cách tìm tài sản từ nhiều nguồn, xử lý tài sản chưa rõ chủ sở hữu và ưu tiên bảo vệ những thành phần có ảnh hưởng lớn đến hoạt động của ứng dụng.

## 1. Application asset là gì?

**Application asset** là bất kỳ thành phần, tài nguyên, dữ liệu hoặc năng lực nào được ứng dụng sử dụng, tạo ra, xử lý hay phụ thuộc vào, và nếu bị truy cập, thay đổi, gián đoạn hoặc lạm dụng có thể ảnh hưởng đến tính bảo mật hoặc hoạt động của ứng dụng.

Tài sản ứng dụng không chỉ là mã nguồn hay máy chủ đang chạy chương trình. Một ứng dụng hiện đại có thể phụ thuộc vào API, danh tính, cơ sở dữ liệu, dịch vụ cloud, hàng đợi, kho tệp, pipeline triển khai, thư viện bên thứ ba và nhà cung cấp. Những thành phần này đều có thể tạo điểm vào hoặc mở đường đến dữ liệu và chức năng quan trọng.

Ví dụ về các nhóm tài sản:

- **Thành phần ứng dụng:** website, ứng dụng di động, backend, microservice, worker, serverless function, thư viện nội bộ và giao diện quản trị.
- **API và giao diện tích hợp:** endpoint công khai, API nội bộ, webhook, API gateway, OAuth client, kết nối đối tác và giao diện quản trị.
- **Dữ liệu:** dữ liệu khách hàng, hồ sơ giao dịch, tệp tải lên, dữ liệu phân tích, bản sao lưu, log và dữ liệu cấu hình.
- **Danh tính và bí mật:** tài khoản người dùng, tài khoản quản trị, service account, workload identity, token, khóa API, chứng thư và secret.
- **Hạ tầng chạy ứng dụng:** máy ảo, container, Kubernetes cluster, database service, object storage, DNS, load balancer, network rule và môi trường cloud.
- **Chuỗi cung ứng và triển khai:** repository, dependency, container image, artifact registry, build runner, pipeline CI/CD, hệ thống ký mã và cấu hình IaC.
- **Dịch vụ và nhà cung cấp:** dịch vụ thanh toán, gửi email, xác thực, phân tích, lưu trữ hoặc hỗ trợ vận hành mà ứng dụng phụ thuộc.

Một thành phần có thể vừa là tài sản độc lập vừa là một phần của tài sản lớn hơn. Chẳng hạn, một API có thể được xem là tài sản vì nó cung cấp chức năng và xử lý dữ liệu; đồng thời nó cũng là một điểm vào của ứng dụng. Một service account là tài sản danh tính và là điều kiện để workload truy cập database hoặc dịch vụ cloud.

Khi kiểm kê, hãy nhìn tài sản theo vai trò và tác động của nó. Một thư viện có thể không chạy như một dịch vụ riêng nhưng vẫn có ảnh hưởng lớn nếu được đóng gói vào mọi bản phát hành. Một pipeline CI/CD không phục vụ người dùng trực tiếp nhưng có thể thay đổi mã chạy trên production, vì vậy nó có mức độ quan trọng cao.

## 2. Vì sao phải kiểm kê và gán chủ sở hữu?

Không thể bảo vệ có hệ thống những thành phần mà tổ chức không biết mình đang sử dụng. Kiểm kê tài sản giúp trả lời ứng dụng gồm những gì, nằm ở đâu, ai chịu trách nhiệm, dữ liệu nào được xử lý, kết nối đến đâu và điều gì sẽ xảy ra nếu một thành phần bị xâm nhập hoặc ngừng hoạt động.

Một danh mục tài sản có chất lượng hỗ trợ nhiều hoạt động bảo mật:

- **Xác định bề mặt tấn công:** tìm các tài sản có thể tiếp cận từ Internet, đối tác, mạng nội bộ hoặc danh tính workload.
- **Ưu tiên xử lý lỗ hổng:** biết thành phần bị ảnh hưởng có đang hoạt động, xử lý dữ liệu nhạy cảm hay có quyền đến tài sản quan trọng không.
- **Kiểm soát quyền:** tìm tài khoản, token, khóa và dịch vụ có quyền rộng hoặc không còn người chịu trách nhiệm.
- **Đánh giá thay đổi:** biết một API mới, bucket mới hoặc dependency mới tác động đến ứng dụng và đường dữ liệu nào.
- **Phản ứng sự cố:** xác định chủ sở hữu, phụ thuộc, môi trường và tài sản cần cô lập, thu hồi credential hoặc khôi phục.
- **Quản lý vòng đời:** loại bỏ tài nguyên không còn dùng, tránh để lại endpoint, tài khoản, DNS, bản sao dữ liệu hoặc secret mồ côi.

Nếu không có chủ sở hữu, phát hiện bảo mật có thể không được xử lý, quyền có thể tồn tại vô thời hạn và tài nguyên không còn cần thiết có thể tiếp tục bị phơi lộ. Gán chủ sở hữu giúp một người hoặc một nhóm có trách nhiệm xác nhận thông tin, quyết định cách xử lý và duy trì kiểm soát trong suốt vòng đời tài sản.

## 3. Phân biệt các vai trò sở hữu

Trong một tổ chức, một tài sản có thể liên quan đến nhiều vai trò. Không nên gom tất cả trách nhiệm vào một nhãn “owner” mà không giải thích người đó phải làm gì.

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Chủ sở hữu nghiệp vụ (*business owner*) | Chịu trách nhiệm về mục đích, giá trị, mức độ quan trọng và tác động kinh doanh | Chủ sản phẩm thanh toán |
| Chủ sở hữu kỹ thuật/dịch vụ (*technical or service owner*) | Duy trì vận hành, cấu hình, cập nhật, xử lý lỗi và kiểm soát kỹ thuật | Nhóm vận hành Orders API |
| Chủ sở hữu dữ liệu (*data owner*) | Xác định phân loại, mục đích sử dụng, quyền truy cập và yêu cầu lưu giữ dữ liệu | Người phụ trách dữ liệu khách hàng |
| Người quản lý/vận hành tài sản (*custodian/operator*) | Thực hiện các thao tác vận hành theo chính sách và hướng dẫn của chủ sở hữu | Nhóm cloud platform quản lý database |
| Nhóm bảo mật (*security*) | Đưa ra tiêu chuẩn, tư vấn rủi ro, rà soát kiểm soát và hỗ trợ xử lý sự cố | Security engineering |

Với tài sản nhỏ, một người có thể đảm nhiệm nhiều vai trò. Với tài sản quan trọng, nên tách người quyết định mục đích và quyền sử dụng dữ liệu khỏi người trực tiếp vận hành hạ tầng khi phù hợp. Dù tổ chức dùng mô hình nào, mỗi tài sản cần có một đầu mối chịu trách nhiệm cuối cùng và một nhóm kỹ thuật có thể xử lý vấn đề.

Chủ sở hữu không nhất thiết là người có quyền quản trị hệ thống. Người chịu trách nhiệm có thể phân công thao tác cho nhóm vận hành, nhưng vẫn cần xác nhận rằng tài sản có mục đích rõ ràng, mức phân loại phù hợp, quyền truy cập hợp lệ và kế hoạch vòng đời.

### 3.1. Trách nhiệm tối thiểu của chủ sở hữu

Chủ sở hữu tài sản cần:

1. Xác nhận tài sản tồn tại, phục vụ ứng dụng hoặc mục đích nào và đang ở môi trường nào.
2. Xác định mức độ quan trọng, loại dữ liệu và hậu quả nếu tài sản bị lộ, sửa đổi hoặc gián đoạn.
3. Duy trì danh sách người dùng, danh tính dịch vụ và quyền truy cập phù hợp.
4. Xác nhận các kết nối, phụ thuộc và điểm phơi lộ cần thiết.
5. Theo dõi lỗ hổng, cấu hình sai, bản vá và phát hiện bảo mật liên quan.
6. Rà soát tài sản định kỳ và khi có thay đổi lớn.
7. Phê duyệt hoặc phối hợp thu hồi, chuyển giao và ngừng sử dụng tài sản.

Nếu chủ sở hữu rời nhóm hoặc thay đổi nhiệm vụ, trách nhiệm phải được chuyển giao. Tài sản không nên tiếp tục mang tên một cá nhân không còn khả năng xử lý hoặc phê duyệt.

## 4. Hồ sơ kiểm kê tài sản cần có gì?

Hồ sơ cần đủ thông tin để nhận diện, định vị, liên hệ người chịu trách nhiệm và đánh giá rủi ro. Không phải mọi tài sản đều cần mọi trường dữ liệu, nhưng các trường quan trọng phải có quy ước thống nhất.

| Trường thông tin | Mục đích |
|---|---|
| Asset ID | Định danh ổn định để tham chiếu tài sản qua các hệ thống và lần thay đổi |
| Tên và loại tài sản | Nhận diện thành phần, ví dụ Orders API, database hoặc CI pipeline |
| Ứng dụng/dịch vụ liên quan | Biết tài sản phục vụ sản phẩm hoặc chức năng nào |
| Môi trường và vị trí | Phân biệt development, staging, production; tài khoản, project, region hoặc cluster |
| Trạng thái vòng đời | Đang dùng, đang triển khai, tạm dừng, cần loại bỏ hoặc đã ngừng |
| Chủ sở hữu | Đầu mối nghiệp vụ, kỹ thuật và dữ liệu khi phù hợp |
| Phân loại dữ liệu | Xác định loại dữ liệu được lưu trữ hoặc xử lý |
| Mức độ quan trọng | Mô tả tác động nếu tài sản mất bí mật, toàn vẹn hoặc sẵn sàng |
| Khả năng tiếp cận | Internet, đối tác, nội bộ, private hoặc chỉ workload cụ thể |
| Danh tính và quyền | Tài khoản, role, service account hoặc nhóm có thể truy cập |
| Phụ thuộc và kết nối | Dịch vụ gọi đến, dịch vụ gọi nó, dữ liệu trao đổi và nhà cung cấp liên quan |
| Kiểm soát chính | Xác thực, phân quyền, mã hóa, sao lưu, giám sát và quy trình vận hành |
| Nguồn và thời điểm xác minh | Hệ thống phát hiện, người xác nhận và ngày kiểm tra gần nhất |

Ví dụ một bản ghi minh họa:

```yaml
asset_id: APP-PROD-API-014
name: Orders API
type: application_service
application: Commerce Platform
environment: production
location: cloud-project-commerce-prod
lifecycle: active
business_owner: Commerce Product
technical_owner: Orders Service Team
data_classification: confidential
business_criticality: high
exposure: internet_via_api_gateway
identities:
  - orders-api-workload
dependencies:
  - customer-database
  - payment-service
controls:
  - token_validation
  - object_level_authorization
  - audit_logging
last_verified: 2026-11-01
```

Đây là dữ liệu giả lập để minh họa cấu trúc. Không lưu secret, token, mật khẩu hoặc khóa riêng trong hồ sơ tài sản. Chỉ ghi tên tham chiếu đến hệ thống quản lý secret và nhóm có quyền sử dụng.

### 4.1. Định danh ổn định và dữ liệu chính xác

Tên hiển thị có thể thay đổi, nhưng Asset ID nên ổn định để kết nối phát hiện lỗ hổng, thay đổi cấu hình, sự cố và lịch sử chuyển giao. Nếu tài nguyên cloud bị tạo lại, cần có quy tắc xác định đó là cùng một tài sản logic hay một tài sản mới. Không nên dùng riêng địa chỉ IP hoặc hostname làm định danh vì chúng có thể thay đổi hoặc được tái sử dụng.

Hãy chuẩn hóa tên môi trường, loại tài sản, chủ sở hữu, mức phân loại và trạng thái vòng đời. Dữ liệu không nhất quán như `prod`, `production`, `prd` hoặc nhiều cách viết tên nhóm sẽ làm khó việc lọc, tổng hợp và tự động hóa.

## 5. Phân loại tài sản theo giá trị và rủi ro

Phân loại giúp xác định mức bảo vệ cần thiết. Có thể dùng nhiều chiều đánh giá thay vì chỉ một nhãn “critical”.

### 5.1. Mức độ quan trọng đối với hoạt động

Đánh giá hậu quả nếu tài sản:

- **Mất tính bí mật:** dữ liệu hoặc thông tin cấu hình bị lộ.
- **Mất tính toàn vẹn:** dữ liệu, giao dịch, mã hoặc cấu hình bị thay đổi trái phép.
- **Mất tính sẵn sàng:** ứng dụng hoặc chức năng kinh doanh không thể hoạt động.

Một database giao dịch có thể quan trọng ở cả ba thuộc tính. Một bản sao dữ liệu công khai có thể ít nhạy cảm về bí mật nhưng vẫn quan trọng nếu cần để khôi phục hệ thống. Một pipeline triển khai có thể không chứa dữ liệu khách hàng nhưng có ảnh hưởng rất cao đến tính toàn vẹn của production.

### 5.2. Phân loại dữ liệu

Tổ chức nên có quy tắc phân loại dữ liệu rõ ràng, ví dụ công khai, nội bộ, mật và hạn chế. Tên cấp độ có thể khác nhau giữa các tổ chức; điều cần thiết là mỗi cấp phải gắn với yêu cầu xử lý cụ thể như ai được truy cập, có được chia sẻ ra ngoài không, cần mã hóa ở đâu, lưu bao lâu và log được phép chứa trường nào.

Một tài sản có thể xử lý nhiều loại dữ liệu. Khi đó, cần xác định loại nhạy cảm nhất và xem xét liệu có thể tách luồng, tách kho hoặc giảm trường dữ liệu để áp dụng kiểm soát chính xác hơn.

### 5.3. Mức phơi lộ và quyền

Mức phơi lộ cho biết tài sản có thể được tiếp cận từ đâu: Internet, đối tác, mạng nội bộ, tài khoản quản trị hay chỉ từ workload cụ thể. Quyền cho biết một danh tính hoặc thành phần có thể làm gì khi truy cập được tài sản.

Tài sản có endpoint công khai không tự động có rủi ro cao nhất; cần xem xác thực, phân quyền, điểm yếu và dữ liệu phía sau. Một service account không có endpoint công khai vẫn có thể rất quan trọng nếu nó có quyền quản trị rộng hoặc đọc được nhiều kho dữ liệu.

### 5.4. Phụ thuộc và khả năng phục hồi

Đánh giá tài sản trong bối cảnh phụ thuộc. Một dịch vụ nhỏ có thể là điểm lỗi duy nhất của quy trình thanh toán. Một identity provider hoặc DNS service có thể ảnh hưởng đến nhiều ứng dụng. Cần ghi nhận khả năng sao lưu, phục hồi, chuyển vùng, thay thế nhà cung cấp và thời gian gián đoạn chấp nhận được.

Để ưu tiên, hãy kết hợp giá trị kinh doanh, độ nhạy cảm dữ liệu, mức phơi lộ, quyền, điểm yếu đã biết, khả năng lan rộng và khả năng phát hiện. Không nên dùng một điểm số duy nhất mà không lưu lại lý do và giả định đằng sau đánh giá.

## 6. Khám phá tài sản từ nhiều nguồn

Không có một công cụ nào luôn biết đầy đủ mọi tài sản. Danh mục tốt thường được tạo bằng cách đối chiếu nhiều nguồn có mục đích khác nhau.

| Nguồn phát hiện | Tài sản có thể tìm thấy | Giới hạn cần lưu ý |
|---|---|---|
| Repository và cấu hình mã nguồn | Service, API, dependency, IaC, pipeline và cấu hình triển khai | Có thể chứa mã cũ hoặc cấu hình chưa được triển khai |
| Cloud inventory và API quản trị cloud | VM, container, database, bucket, role, network, serverless và tài nguyên cloud | Có thể thiếu tài nguyên SaaS hoặc tài sản ngoài tài khoản được quản lý |
| DNS, certificate và API gateway | Hostname, endpoint, chứng thư, API và điểm tiếp cận | Có thể còn bản ghi cũ hoặc không cho biết đầy đủ chủ sở hữu |
| CMDB và service catalog | Tài sản đã đăng ký, dịch vụ và nhóm phụ trách | Có thể không theo kịp tài nguyên động hoặc thay đổi nhanh |
| Container registry và SBOM | Image, package, dependency và quan hệ thành phần | Cần đối chiếu image với workload thực sự đang chạy |
| Identity provider và IAM | Người dùng, nhóm, role, service account và quan hệ quyền | Không tự cho biết đầy đủ mục đích nghiệp vụ của từng quyền |
| Log và hệ thống quan sát | Dịch vụ đang hoạt động, kết nối, lưu lượng và danh tính được sử dụng | Phản ánh hoạt động đã quan sát trong một khoảng thời gian |
| Hợp đồng và danh mục nhà cung cấp | Dịch vụ bên thứ ba và trách nhiệm liên quan | Cần xác minh tích hợp thực tế và dữ liệu đang được chia sẻ |

Quy trình khám phá nên kết hợp dữ liệu khai báo như IaC và service catalog với dữ liệu quan sát từ cloud, DNS, gateway và log. Khi có chênh lệch, cần xác minh nguyên nhân: tài nguyên được tạo ngoài quy trình, dữ liệu danh mục cũ, tài nguyên tạm thời hay một hệ thống chưa được quản lý.

Với tài sản động như container, function và môi trường tạm, không nhất thiết phải duy trì một bản ghi thủ công cho mọi instance tồn tại vài phút. Có thể quản lý theo workload, service, template triển khai hoặc nhóm tài nguyên, nhưng vẫn phải truy vết được instance đang chạy đến chủ sở hữu và chính sách áp dụng.

## 7. Quản lý phụ thuộc và quan hệ giữa tài sản

Danh sách phẳng cho biết tài sản tồn tại, nhưng không cho biết chúng liên hệ với nhau ra sao. Để hiểu bề mặt tấn công và tác động sự cố, hãy lập bản đồ quan hệ giữa các tài sản.

Các quan hệ thường gặp:

- Một frontend gọi nhiều API backend.
- Một API đọc hoặc ghi vào database và object storage.
- Một workload sử dụng service account để gọi dịch vụ cloud.
- Một dịch vụ nhận sự kiện từ webhook rồi đưa vào hàng đợi.
- Một pipeline lấy dependency, tạo image và triển khai workload.
- Một ứng dụng gửi dữ liệu đến nhà cung cấp phân tích hoặc thanh toán.
- Một identity provider cấp danh tính cho nhiều dịch vụ.

Sơ đồ phụ thuộc giúp tìm điểm tập trung rủi ro. Nếu nhiều dịch vụ dùng chung một secret hoặc một role có quyền rộng, sự cố ở một thành phần có thể ảnh hưởng đến nhiều tài sản. Nếu một nhà cung cấp quan trọng bị gián đoạn, nhiều chức năng của ứng dụng có thể cùng bị ảnh hưởng.

```mermaid
flowchart TD
    FE[Web frontend] --> API[Orders API]
    API --> DB[(Customer / Orders DB)]
    API --> PAY[Payment service]
    API --> IDP[Identity provider]
    PIPE[CI/CD pipeline] --> REG[Artifact registry]
    REG --> API
    API --> LOG[Central logging]
    V[External analytics provider] <-->|Data integration| API
```

Mỗi mũi tên cần có ý nghĩa rõ: gọi API, đọc dữ liệu, phát hành artifact, cấp token hay gửi dữ liệu ra ngoài. Ghi nhận giao thức, danh tính và loại dữ liệu trên các luồng quan trọng. Sơ đồ cần đủ chi tiết để phân tích quyền và đường tấn công, nhưng tránh biến thành bản vẽ mọi kết nối kỹ thuật không có giá trị đánh giá.

### 7.1. Xác định tài sản trọng yếu và điểm tập trung

Hãy tìm những tài sản mà nhiều thành phần phụ thuộc vào, tài sản có quyền rộng hoặc tài sản có thể làm thay đổi nhiều thành phần khác. Ví dụ gồm identity provider, secret manager, artifact registry, pipeline triển khai, DNS, API gateway và kho dữ liệu dùng chung.

Một điểm tập trung không nhất thiết là điểm yếu. Nó trở thành rủi ro đáng chú ý khi quyền truy cập quá rộng, thiếu dự phòng, thiếu giám sát hoặc không có phương án phục hồi. Ưu tiên rà soát cả quyền quản trị lẫn các luồng phụ thuộc đến những tài sản này.

## 8. Vòng đời quản lý tài sản

Quản lý tài sản là một quy trình liên tục. Một tài sản cần được phát hiện, xác nhận, phân loại, gán chủ sở hữu, bảo vệ, theo dõi thay đổi và ngừng sử dụng có kiểm soát.

```mermaid
flowchart TD
    A[Phát hiện hoặc yêu cầu tạo tài sản] --> B[Đăng ký và định danh]
    B --> C[Xác nhận chủ sở hữu và mục đích]
    C --> D[Phân loại dữ liệu, mức quan trọng, mức phơi lộ]
    D --> E[Áp dụng kiểm soát và ghi nhận phụ thuộc]
    E --> F[Giám sát, rà soát và cập nhật]
    F -->|Thay đổi| B
    F -->|Ngừng sử dụng| G[Thu hồi quyền và kết nối]
    G --> H[Xử lý dữ liệu, secret, DNS và bản sao]
    H --> I[Đóng hồ sơ và lưu bằng chứng]
```

### 8.1. Trước khi đưa tài sản vào sử dụng

Khi yêu cầu tạo ứng dụng, API, database, bucket hoặc workload mới, cần xác định mục đích, chủ sở hữu, môi trường, dữ liệu dự kiến, mức phơi lộ, danh tính sử dụng và các phụ thuộc. Áp dụng tiêu chuẩn đặt tên, tag và cấu hình bảo mật ngay từ đầu. Tài sản quan trọng nên có bước rà soát quyền và luồng dữ liệu trước khi phát hành.

### 8.2. Trong khi vận hành

Đồng bộ tài sản từ nguồn phát hiện, cập nhật khi đổi chủ sở hữu hoặc kiến trúc, rà soát quyền và kiểm soát, theo dõi lỗ hổng và cấu hình sai. Ghi nhận ngày xác minh gần nhất và trạng thái của thông tin. Với tài sản quan trọng, nên có chu kỳ rà soát rõ ràng và rà soát bổ sung khi có thay đổi lớn hoặc sự cố.

### 8.3. Khi ngừng sử dụng

Ngừng một ứng dụng không chỉ là tắt máy chủ. Cần xác định và xử lý các phần liên quan:

- Thu hồi tài khoản, role, token, khóa API, chứng thư và quyền của nhà cung cấp.
- Gỡ endpoint, DNS, route, firewall rule, webhook và tích hợp không còn cần thiết.
- Xử lý dữ liệu theo chính sách lưu giữ, xóa, lưu trữ hoặc chuyển giao.
- Kiểm tra bản sao lưu, cache, log, bản xuất và dữ liệu thử nghiệm.
- Gỡ dependency, image, artifact và pipeline cũ nếu không còn được sử dụng.
- Cập nhật service catalog, sơ đồ phụ thuộc và hồ sơ chủ sở hữu.

Trước khi xóa tài nguyên, cần xác minh không còn dịch vụ hoặc quy trình nào phụ thuộc vào nó. Việc loại bỏ phải có bằng chứng và người chịu trách nhiệm để tránh gián đoạn ngoài dự kiến.

## 9. Xử lý tài sản không rõ chủ sở hữu

Tài sản không có owner, thiếu thông tin hoặc không xuất hiện trong danh mục chính thức là dấu hiệu cần điều tra. Không nên tự động coi tài sản đó là vô dụng hoặc xóa ngay, vì nó có thể đang phục vụ một quy trình nghiệp vụ chưa được ghi nhận.

Một quy trình xử lý thực tế:

1. Ghi nhận tài sản, nguồn phát hiện, vị trí, trạng thái hoạt động và khả năng tiếp cận.
2. Tra cứu tag, repository, cấu hình triển khai, log, DNS, chứng thư và quan hệ phụ thuộc để tìm nhóm liên quan.
3. Liên hệ nhóm nền tảng hoặc nhóm ứng dụng có khả năng chịu trách nhiệm để xác minh mục đích.
4. Đánh giá rủi ro tạm thời theo dữ liệu, quyền, mức phơi lộ và khả năng ảnh hưởng.
5. Gán owner hoặc lập kế hoạch chuyển giao; nếu không có nhu cầu hợp lệ, lên lịch ngừng sử dụng có kiểm soát.
6. Theo dõi đến khi tài sản được xác nhận, bảo vệ hoặc loại bỏ và hồ sơ được cập nhật.

Trong thời gian chờ xác minh, có thể áp dụng biện pháp giảm rủi ro phù hợp như hạn chế nguồn truy cập, thu hẹp quyền, giám sát tăng cường hoặc tạm ngừng chức năng nếu đã đánh giá được tác động. Quyết định phải dựa trên mức độ rủi ro và thẩm quyền vận hành của tổ chức.

## 10. Ví dụ: kiểm kê tài sản của ứng dụng thương mại điện tử

Giả sử ứng dụng có website, Orders API, dịch vụ thanh toán, database đơn hàng, kho hóa đơn, identity provider và pipeline CI/CD. Một phần danh mục có thể được trình bày như sau:

| Tài sản | Loại | Chủ sở hữu kỹ thuật | Dữ liệu/quyền chính | Phơi lộ | Ưu tiên rà soát |
|---|---|---|---|---|---|
| Web frontend | Ứng dụng | Web team | Phiên người dùng, dữ liệu hiển thị | Internet | Cao nếu xử lý phiên hoặc dữ liệu nhạy cảm |
| Orders API | API/service | Orders team | Đơn hàng, thông tin khách hàng | Qua API gateway | Cao do xử lý dữ liệu khách hàng |
| Orders database | Dữ liệu | Data platform | Hồ sơ đơn hàng và giao dịch | Private network | Cao do giá trị dữ liệu và tác động toàn vẹn |
| Payment integration | Tích hợp | Payments team | Mã tham chiếu giao dịch, webhook | Kết nối đối tác | Cao do ảnh hưởng trạng thái thanh toán |
| Invoice storage | Object storage | Cloud platform | Tệp hóa đơn | Private hoặc signed URL | Cao nếu chứa dữ liệu cá nhân |
| Identity provider | Dịch vụ danh tính | Identity team | Danh tính và token | Dùng chung nhiều dịch vụ | Cao do phạm vi ảnh hưởng rộng |
| CI/CD pipeline | Chuỗi cung ứng | Developer platform | Quyền build và deploy | Tài khoản nhà phát triển/runner | Cao do có thể thay đổi production |

Từ danh mục này, nhóm có thể thấy Orders API phụ thuộc vào database, payment integration và identity provider. Pipeline có thể phát hành mã lên API; do đó quyền sửa pipeline và quyền deploy cũng thuộc phạm vi bảo vệ của ứng dụng. Nếu chỉ kiểm kê frontend và database, nhóm sẽ bỏ sót những đường có thể tác động đến production.

Khi một lỗ hổng được phát hiện trong thư viện dùng bởi Orders API, Asset ID và hồ sơ phụ thuộc giúp xác định phiên bản triển khai, môi trường bị ảnh hưởng, owner xử lý và tài sản dữ liệu có thể bị tác động. Khi identity provider gặp sự cố, sơ đồ phụ thuộc giúp tìm những dịch vụ cần đánh giá hoặc chuyển sang phương án vận hành dự phòng.

## 11. Duy trì chất lượng danh mục tài sản

Danh mục cần được kiểm tra về độ đầy đủ, chính xác, mới và khả năng truy vết. Một số chỉ số có thể theo dõi:

- Tỷ lệ tài sản đang hoạt động có Asset ID và owner hợp lệ.
- Tỷ lệ tài sản quan trọng có phân loại dữ liệu, mức độ quan trọng và mức phơi lộ.
- Số tài sản phát hiện từ cloud hoặc DNS nhưng chưa có trong service catalog.
- Số tài sản không có owner hoặc có owner đã rời nhóm.
- Tỷ lệ tài sản quan trọng được xác minh trong chu kỳ quy định.
- Số quyền, secret, endpoint và tích hợp còn tồn tại sau khi tài sản ngừng sử dụng.
- Thời gian trung bình từ khi phát hiện tài sản mới đến khi được đăng ký và gán owner.

Chỉ số cần có định nghĩa rõ ràng. Ví dụ, “owner hợp lệ” cần xác định là nhóm đang hoạt động hay cá nhân cụ thể; “tài sản đã xác minh” cần có bằng chứng và thời điểm. Không nên tối ưu tỷ lệ bằng cách loại tài sản khó quản lý khỏi danh mục.

Có thể tự động hóa việc thu thập, đối chiếu và cảnh báo bằng tag bắt buộc trong IaC, đồng bộ cloud inventory, phát hiện endpoint mới, quét dependency và kiểm tra quyền. Tự động hóa giúp giảm thao tác thủ công, nhưng vẫn cần chủ sở hữu xác nhận mục đích nghiệp vụ, mức quan trọng và quyết định vòng đời.

## 12. Những sai lầm thường gặp

- **Chỉ kiểm kê máy chủ:** bỏ qua API, danh tính, dữ liệu, pipeline, dependency, SaaS và tích hợp.
- **Coi tag là bằng chứng ownership:** tag có thể sai hoặc cũ. Cần xác minh nhóm chịu trách nhiệm và khả năng tiếp nhận công việc.
- **Chỉ gán owner cho ứng dụng tổng thể:** từng dịch vụ, kho dữ liệu, tài khoản và pipeline có thể thuộc các nhóm khác nhau.
- **Không ghi phụ thuộc:** khó đánh giá đường tấn công, tác động lan rộng và phạm vi sự cố.
- **Chỉ ghi tài sản tĩnh:** bỏ qua container, function, workload ngắn hạn và tài nguyên được tạo tự động.
- **Lưu secret trong hồ sơ:** biến danh mục thành một kho thông tin xác thực có giá trị cao. Chỉ lưu tham chiếu đến secret manager.
- **Không cập nhật khi thay đổi:** owner, quyền, endpoint và dữ liệu có thể đã khác so với hồ sơ.
- **Tắt tài sản mà không xử lý phần còn lại:** DNS, token, bản sao dữ liệu, webhook và quyền của nhà cung cấp vẫn có thể tồn tại.

## 13. Checklist kiểm kê application asset

- [ ] Đã liệt kê ứng dụng, API, dịch vụ, dữ liệu, danh tính, hạ tầng và thành phần chuỗi cung ứng chưa?
- [ ] Mỗi tài sản có định danh ổn định, loại, môi trường và trạng thái vòng đời chưa?
- [ ] Đã gán chủ sở hữu nghiệp vụ, kỹ thuật và dữ liệu phù hợp chưa?
- [ ] Đã ghi mức độ quan trọng, phân loại dữ liệu và hậu quả nếu tài sản bị xâm phạm chưa?
- [ ] Đã xác định điểm tiếp cận, danh tính, quyền và các kết nối chính chưa?
- [ ] Đã ghi phụ thuộc đến dịch vụ nội bộ, cloud và nhà cung cấp bên ngoài chưa?
- [ ] Đã đối chiếu danh mục với repository, cloud inventory, DNS, IAM, registry và log chưa?
- [ ] Đã có quy trình xử lý tài sản chưa rõ owner hoặc không còn sử dụng chưa?
- [ ] Đã rà soát tài sản khi phát hành, thay đổi kiến trúc và thay đổi chủ sở hữu chưa?
- [ ] Đã có bằng chứng và thời điểm xác minh gần nhất cho tài sản quan trọng chưa?

## Kết luận

Application asset bao gồm mọi thành phần, dữ liệu, danh tính, hạ tầng và phụ thuộc có thể ảnh hưởng đến bảo mật hoặc hoạt động của ứng dụng. Khi kiểm kê đầy đủ, gán chủ sở hữu rõ ràng, phân loại theo giá trị và mức phơi lộ, đồng thời duy trì quan hệ phụ thuộc và vòng đời, đội ngũ có thể xác định bề mặt tấn công chính xác hơn, xử lý rủi ro đúng trách nhiệm và tránh để lại tài sản mồ côi sau thay đổi hoặc ngừng sử dụng.
