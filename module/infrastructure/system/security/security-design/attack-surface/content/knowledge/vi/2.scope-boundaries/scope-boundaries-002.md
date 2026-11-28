# Ranh giới ứng dụng (Application boundary)

Ranh giới ứng dụng xác định hệ thống nào, thành phần nào, dữ liệu nào và danh tính nào thuộc phạm vi cần bảo vệ khi thiết kế bảo mật. Ranh giới này giúp nhóm trả lời ba câu hỏi nền tảng: ứng dụng gồm những gì, điều gì có thể tương tác với nó, và ở đâu các giả định về độ tin cậy hoặc quyền kiểm soát thay đổi.

Trong thiết kế bảo mật, phạm vi không dừng ở giao diện web hay mã nguồn của một dịch vụ. Một ứng dụng có thể phụ thuộc vào API, cơ sở dữ liệu, dịch vụ định danh, tài khoản cloud, mạng, pipeline CI/CD, kho mã nguồn, image registry, nhà cung cấp SaaS và các tích hợp bên ngoài. Những thành phần đó có thể mở ra đường truy cập tới dữ liệu hoặc quyền vận hành ứng dụng. Vì vậy, cần lập bản đồ cả tài sản trực tiếp lẫn phụ thuộc có ảnh hưởng đến bảo mật.

Bài học này trình bày cách xác định ranh giới ứng dụng, kiểm kê tài sản và điểm vào, mô tả luồng dữ liệu, nhận diện ranh giới tin cậy, phân tích đường tấn công, khoanh vùng kiểm thử và theo dõi thay đổi của bề mặt tấn công.

## 1. Ranh giới ứng dụng và bề mặt tấn công

**Ranh giới ứng dụng (application boundary)** là phạm vi logic và vận hành của một ứng dụng hoặc một dịch vụ. Nó bao gồm các thành phần mà tổ chức sở hữu, quản lý hoặc chịu trách nhiệm bảo vệ, cùng các phụ thuộc bên ngoài có thể ảnh hưởng đến tính bảo mật của hệ thống.

**Bề mặt tấn công (attack surface)** là tập hợp các điểm, giao diện, cấu hình, danh tính và đường tương tác mà qua đó một tác nhân có thể tác động đến hệ thống. Điểm vào trực tiếp có thể là endpoint API, trang đăng nhập, webhook hoặc cổng quản trị. Tài khoản dịch vụ, quyền IAM, cổng mạng và quy trình triển khai có thể mở rộng bề mặt tấn công hoặc tạo đường đi giữa các tài sản. Dependency và thư viện được đưa vào bản dựng cũng có thể tạo rủi ro cho ứng dụng, dù chúng không phải điểm vào trực tiếp.

Hai khái niệm liên quan nhưng không đồng nhất:

- Ranh giới cho biết điều gì thuộc phạm vi hệ thống và các vùng tin cậy liên quan.
- Bề mặt tấn công cho biết hệ thống có thể bị tác động qua những con đường nào.
- Đường tấn công (attack path) mô tả chuỗi bước mà tác nhân có thể đi qua để đạt một mục tiêu, chẳng hạn đọc dữ liệu nhạy cảm hoặc chiếm quyền triển khai.

Không nên đồng nhất ranh giới ứng dụng với một VPC, một subnet, một repository hay một tiến trình. Một hệ thống có thể trải trên nhiều tài khoản cloud, vùng mạng, cluster, dịch vụ định danh và nhà cung cấp. Ngược lại, một tài khoản cloud có thể chứa nhiều ứng dụng với chủ sở hữu và mức độ nhạy cảm khác nhau.

Khi xác định phạm vi, hãy xem xét ít nhất các lớp sau:

| Lớp | Thành phần cần nhận diện | Câu hỏi bảo mật |
|---|---|---|
| Dịch vụ và nghiệp vụ | Ứng dụng, chức năng, tenant, luồng nghiệp vụ quan trọng | Chức năng nào cần được bảo vệ và ai chịu trách nhiệm? |
| Thực thi | Web server, API, worker, container, serverless function, job nền | Mã nào xử lý yêu cầu và chạy với quyền gì? |
| Mạng | DNS, CDN, WAF, load balancer, subnet, firewall, VPN, service mesh | Thành phần nào có thể kết nối tới thành phần nào? |
| Danh tính | Người dùng, nhóm, role, service account, workload identity, nhà cung cấp danh tính | Ai hoặc điều gì được xác thực, và được phép làm gì? |
| Dữ liệu | Database, object storage, cache, log, backup, bản xuất dữ liệu | Dữ liệu nào được lưu, truyền, biến đổi và chia sẻ? |
| Cloud và vận hành | Account, subscription, project, control plane, secret store, console quản trị | Ai có quyền thay đổi cấu hình hoặc tài nguyên? |
| Chuỗi cung ứng | Repository, dependency, build runner, artifact, image registry, pipeline | Thành phần nào có thể đưa mã hoặc cấu hình vào môi trường chạy? |
| Phụ thuộc bên ngoài | IdP, email, thanh toán, phân tích, API đối tác, dịch vụ hỗ trợ | Nếu phụ thuộc bị xâm nhập hoặc ngừng hoạt động, tác động là gì? |

Một phụ thuộc nằm ngoài quyền quản trị trực tiếp vẫn cần xuất hiện trong sơ đồ. Nhóm có thể không kiểm soát hạ tầng của nhà cung cấp, nhưng vẫn phải xác định dữ liệu được gửi tới đó, quyền truy cập được cấp, cơ chế xác thực và tác động nếu tài khoản tích hợp bị chiếm.

## 2. Cách xác định phạm vi

Bắt đầu từ dịch vụ và các luồng nghiệp vụ cần bảo vệ, sau đó lần theo các thành phần thực hiện chúng. Cách làm này hạn chế việc bỏ sót worker nền, tài khoản dịch vụ, bản sao dữ liệu hoặc quy trình triển khai chỉ vì chúng không xuất hiện trên sơ đồ giao diện.

### Bước 1: Xác định mục tiêu và chủ sở hữu

Ghi rõ ứng dụng phục vụ ai, xử lý nghiệp vụ nào, môi trường nào đang được sử dụng và nhóm nào chịu trách nhiệm vận hành. Xác định chủ sở hữu kỹ thuật và chủ sở hữu dữ liệu nếu hai vai trò khác nhau.

Cần làm rõ:

- Tên dịch vụ và chức năng chính.
- Các môi trường: development, test, staging, production.
- Các tenant hoặc nhóm người dùng được phục vụ.
- Dữ liệu và nghiệp vụ có mức độ quan trọng cao.
- Nhóm sở hữu ứng dụng, cloud, danh tính, mạng và tích hợp.
- Kênh hỗ trợ hoặc quản trị có thể truy cập hệ thống.

### Bước 2: Lần theo đường thực thi

Theo dõi một yêu cầu thực tế từ lúc đi vào hệ thống đến khi hoàn tất. Với một thao tác đăng nhập, chẳng hạn, hãy xác định trình duyệt gọi endpoint nào, gateway chuyển tiếp tới dịch vụ nào, ứng dụng trao đổi với IdP ra sao, session hoặc token được lưu ở đâu và log được gửi đến hệ thống nào.

Lặp lại với các luồng quan trọng khác: đọc dữ liệu, tải tệp lên, xuất báo cáo, xử lý webhook, tác vụ nền và thao tác quản trị. Các đường thực thi khác nhau có thể đi qua những thành phần hoặc quyền khác nhau.

### Bước 3: Xác định ranh giới quyền kiểm soát

Với mỗi thành phần, xác định ai có thể:

- Triển khai hoặc thay đổi mã và cấu hình.
- Tạo, sửa hoặc xóa tài nguyên.
- Cấp quyền cho người dùng hoặc workload.
- Đọc secret, dữ liệu hoặc log.
- Thay đổi DNS, chứng chỉ, firewall hoặc chính sách mạng.
- Phê duyệt và phát hành artifact.
- Quản trị tài khoản tích hợp với bên thứ ba.

Một ranh giới quan trọng thường xuất hiện khi quyền quản trị chuyển từ nhóm này sang nhóm khác, từ tài khoản cloud này sang tài khoản khác, hoặc từ hệ thống do tổ chức quản lý sang dịch vụ của nhà cung cấp.

### Bước 4: Viết tuyên bố phạm vi

Tuyên bố phạm vi nên đủ cụ thể để một người khác hiểu ứng dụng bao gồm những gì và các phụ thuộc nào phải được xem xét. Ví dụ:

> Cổng khách hàng gồm frontend web, API gateway, các dịch vụ tài khoản và đơn hàng, worker xử lý tác vụ nền, cơ sở dữ liệu giao dịch, object storage, hệ thống đăng nhập liên kết, tài khoản cloud production và pipeline phát hành. Dịch vụ thanh toán và email do nhà cung cấp vận hành nằm ngoài quyền quản trị của nhóm nhưng thuộc sơ đồ phụ thuộc vì nhận dữ liệu và thông điệp từ ứng dụng. Các môi trường staging và production được quản lý riêng và phải được kiểm kê độc lập.

Tuyên bố này cần được điều chỉnh theo kiến trúc thật. Không đưa một thành phần vào phạm vi chỉ vì tên gọi của nó giống ứng dụng; cũng không bỏ qua thành phần chỉ vì nó do nhóm khác hoặc nhà cung cấp vận hành.

## 3. Kiểm kê tài sản

Kiểm kê tài sản là nền tảng để biết hệ thống đang có gì và ai chịu trách nhiệm bảo vệ. Danh sách tài sản nên được đối chiếu từ nhiều nguồn: cloud inventory, cấu hình IaC, API gateway, DNS, nền tảng container, hệ thống IAM, repository, CI/CD, CMDB và danh sách tích hợp. Một nguồn duy nhất thường không phản ánh đầy đủ tài sản đang hoạt động.

Mỗi bản ghi tài sản nên có các thuộc tính phù hợp với loại tài sản:

| Thuộc tính | Ý nghĩa |
|---|---|
| Định danh và loại | Tên duy nhất, loại tài sản như API, database, bucket, role hoặc pipeline |
| Chủ sở hữu | Nhóm hoặc cá nhân chịu trách nhiệm vận hành và xử lý sự cố |
| Môi trường và vị trí | Development, staging, production; account, project, region hoặc cluster |
| Mức độ quan trọng | Tác động nếu tài sản bị lộ, sửa đổi, gián đoạn hoặc mất |
| Dữ liệu | Loại dữ liệu được lưu hoặc xử lý, mức phân loại và yêu cầu lưu giữ |
| Mức phơi lộ | Public, private, chỉ nội bộ, qua đối tác hoặc chỉ qua control plane |
| Danh tính và quyền | Người dùng, role, service account và quyền có thể truy cập |
| Phụ thuộc | Thành phần gọi tới, thành phần được gọi và dịch vụ bên ngoài liên quan |
| Biện pháp bảo vệ | Xác thực, phân quyền, mã hóa, ghi log, sao lưu, giới hạn mạng |
| Nguồn xác minh | Công cụ hoặc hệ thống cung cấp dữ liệu kiểm kê |
| Thời điểm xác minh | Lần cuối kiểm tra tính chính xác và trạng thái hoạt động |

Ví dụ về một bản ghi rút gọn:

| Tài sản | Chủ sở hữu | Môi trường | Phơi lộ | Dữ liệu hoặc quyền quan trọng |
|---|---|---|---|---|
| API đơn hàng | Nhóm Commerce | Production | Internet qua gateway | Thông tin đơn hàng; quyền đọc và cập nhật đơn |
| Database giao dịch | Nhóm Data Platform | Production | Private network | Dữ liệu khách hàng và giao dịch |
| Role triển khai | Nhóm Platform | Production | Cloud control plane | Quyền cập nhật workload |
| Object storage hóa đơn | Nhóm Commerce | Production | Private, truy cập qua ứng dụng | Tệp hóa đơn và thông tin cá nhân |
| Build runner | Nhóm Developer Platform | CI | Kết nối repository và registry | Token build, artifact và quyền phát hành |

Không phải tài sản nào cũng có endpoint công khai. Một role có quyền triển khai, một runner có token dài hạn hoặc một bucket chứa bản sao dữ liệu đều có thể tạo ra rủi ro lớn dù không nhận kết nối trực tiếp từ Internet.

Cần phân biệt tài sản với bản sao hoặc biểu diễn của tài sản. Một API có thể xuất hiện trong API gateway, service catalog và tài liệu kiến trúc; hãy liên kết các bản ghi đó bằng một định danh nhất quán để tránh đếm trùng hoặc bỏ sót.

## 4. Nhận diện điểm vào

Điểm vào là nơi dữ liệu, lệnh, danh tính hoặc cấu hình đi vào hệ thống. Điểm vào có thể công khai, nội bộ, chỉ dành cho quản trị hoặc được kích hoạt tự động bởi một hệ thống khác.

| Nhóm điểm vào | Ví dụ | Câu hỏi cần kiểm tra |
|---|---|---|
| Giao diện người dùng | Website, mobile app, trang đăng nhập | Đầu vào có được xác thực, kiểm tra và giới hạn tần suất không? |
| API | REST, GraphQL, gRPC, endpoint nội bộ | Có xác thực, phân quyền theo đối tượng và kiểm tra schema không? |
| Tích hợp sự kiện | Webhook, message queue, event bus | Có xác minh nguồn gửi, chống phát lại và xử lý thông điệp lỗi không? |
| Tệp và dữ liệu nhập | Upload, import CSV, batch job | Loại tệp, kích thước, nội dung và quyền truy cập có được kiểm tra không? |
| Quản trị | Admin console, SSH, bastion, cloud console | Ai được truy cập, qua thiết bị hoặc mạng nào, và hoạt động có được ghi lại không? |
| Danh tính | SSO, OAuth/OIDC callback, SCIM, reset mật khẩu | Redirect URI, token, session và vòng đời tài khoản có được kiểm soát không? |
| Hạ tầng | DNS, load balancer, firewall, Kubernetes API | Ai có thể thay đổi cấu hình hoặc mở thêm đường truy cập? |
| Chuỗi cung ứng | Git push, pull request, build runner, registry | Ai có thể đưa mã hoặc artifact vào bản phát hành? |
| Kết nối dịch vụ | Service-to-service, VPN, peering, private endpoint | Danh tính workload và quyền giữa các dịch vụ được xác minh thế nào? |

Với mỗi điểm vào, ghi nhận ít nhất:

1. Ai hoặc hệ thống nào có thể gọi điểm vào?
2. Điểm vào có thể truy cập từ đâu và qua giao thức nào?
3. Cơ chế xác thực và phân quyền là gì?
4. Dữ liệu hoặc lệnh nào được chấp nhận?
5. Thành phần nào xử lý tiếp theo?
6. Có giới hạn tần suất, kích thước, thời gian và số lần thử không?
7. Lỗi và hoạt động nhạy cảm được ghi log ở đâu?
8. Ai sở hữu điểm vào và ai được phép thay đổi nó?

Đặc biệt chú ý các điểm vào ít được sử dụng. Endpoint quản trị cũ, webhook của đối tác, cổng debug, API phiên bản cũ hoặc job nhập dữ liệu có thể vẫn hoạt động dù không còn xuất hiện trong tài liệu sản phẩm. Việc không thấy lưu lượng gần đây không chứng minh một điểm vào đã được loại bỏ an toàn.

## 5. Mô tả luồng dữ liệu

Sơ đồ luồng dữ liệu (data flow diagram) cho biết dữ liệu đi từ đâu, qua thành phần nào, tới đâu và đi qua ranh giới tin cậy nào. Sơ đồ này giúp xác định vị trí cần kiểm tra xác thực, phân quyền, mã hóa, lọc dữ liệu và ghi log.

Với mỗi luồng, ghi lại:

- **Nguồn:** người dùng, hệ thống, dịch vụ hoặc kho dữ liệu gửi dữ liệu.
- **Đích:** thành phần nhận hoặc lưu dữ liệu.
- **Dữ liệu:** loại dữ liệu, độ nhạy cảm và khối lượng dự kiến.
- **Giao thức:** HTTPS, gRPC, message queue, kết nối database hoặc giao thức quản trị.
- **Danh tính:** principal được sử dụng và cách xác minh danh tính.
- **Quyền:** hành động được phép trên đích.
- **Biến đổi:** dữ liệu được kiểm tra, chuẩn hóa, mã hóa, giải mã hoặc kết hợp ra sao.
- **Lưu giữ và xóa:** dữ liệu tồn tại bao lâu, có bản sao ở log, cache, backup hay không.
- **Ranh giới:** luồng có đi qua vùng tin cậy hoặc nhà cung cấp khác không.

Một luồng dữ liệu có thể được biểu diễn ngắn gọn như sau:

~~~text
Người dùng
  -> HTTPS
  -> API Gateway
  -> Dịch vụ đơn hàng
  -> Kết nối database bằng workload identity
  -> Database giao dịch

Dịch vụ đơn hàng
  -> API tạo giao dịch
  -> Nhà cung cấp thanh toán

Nhà cung cấp thanh toán
  -> Webhook đã ký
  -> API Gateway
~~~

Sơ đồ cần thể hiện cả luồng dữ liệu đi ra ngoài. Rủi ro rò rỉ thường xuất hiện khi ứng dụng gửi dữ liệu tới công cụ phân tích, hệ thống hỗ trợ, dịch vụ email, kho log hoặc API đối tác mà không có quy tắc rõ ràng về mục đích và phạm vi dữ liệu.

Không đưa secret, token thật, thông tin cá nhân hoặc dữ liệu production vào sơ đồ hay ví dụ. Chỉ mô tả loại dữ liệu và cơ chế truy cập ở mức cần thiết.

## 6. Xác định ranh giới tin cậy

**Ranh giới tin cậy (trust boundary)** là điểm mà dữ liệu, lệnh hoặc danh tính đi từ một vùng có giả định bảo mật này sang vùng có giả định khác. Khi vượt qua ranh giới, hệ thống nhận dữ liệu cần xác minh lại các điều kiện bảo mật phù hợp.

Ranh giới tin cậy không nhất thiết là ranh giới mạng. Hai workload trong cùng subnet vẫn có thể thuộc hai miền quyền khác nhau. Một dịch vụ bên ngoài có thể kết nối qua private endpoint nhưng vẫn là bên độc lập về quản trị. Một tài khoản nội bộ đã đăng nhập cũng không mặc nhiên được phép đọc mọi dữ liệu.

Ví dụ về các vùng tin cậy:

| Vùng | Ví dụ | Điều cần xác minh khi đi qua ranh giới |
|---|---|---|
| Không tin cậy | Internet, thiết bị người dùng, mạng công cộng | Xác thực, kiểm tra đầu vào, giới hạn lưu lượng và chống lạm dụng |
| Vùng biên | CDN, WAF, API gateway, reverse proxy | Header đáng tin cậy, TLS, route, giới hạn kích thước và tần suất |
| Vùng ứng dụng | Frontend, API, worker | Danh tính người dùng, quyền theo chức năng và quyền theo đối tượng |
| Vùng dữ liệu | Database, cache, object storage, backup | Quyền tối thiểu, mã hóa, phân tách tenant và kiểm soát xuất dữ liệu |
| Vùng quản trị | Cloud console, IAM, Kubernetes control plane | MFA, quyền tạm thời, phê duyệt và audit log |
| Vùng chuỗi cung ứng | Repository, build runner, registry, hệ thống ký artifact | Quyền ghi, kiểm tra dependency, tính toàn vẹn artifact và nguồn phát hành |
| Vùng nhà cung cấp | IdP, thanh toán, email, SaaS | Phạm vi token, xác minh thông điệp, dữ liệu chia sẻ và trách nhiệm hợp đồng |

Tại mỗi ranh giới, áp dụng các kiểm soát phù hợp:

- Xác thực danh tính và nguồn gửi bằng cơ chế có thể kiểm chứng.
- Phân quyền ở phía thành phần nhận; không chỉ dựa vào việc yêu cầu đã đi qua mạng nội bộ.
- Kiểm tra dữ liệu theo schema, kiểu, kích thước, định dạng và ngữ cảnh sử dụng.
- Mã hóa dữ liệu khi truyền và khi lưu theo mức độ nhạy cảm.
- Giới hạn tần suất, số lượng, thời gian xử lý và tài nguyên tiêu thụ.
- Tách quyền giữa người dùng, dịch vụ, môi trường và tenant.
- Ghi log đủ để điều tra nhưng tránh ghi token, secret hoặc dữ liệu nhạy cảm không cần thiết.
- Xử lý lỗi theo hướng an toàn, tránh để lộ thông tin nội bộ hoặc chuyển sang trạng thái cho phép quá mức.

Một nguyên tắc hữu ích là không chuyển tiếp sự tin cậy chỉ vì một thành phần nằm phía sau firewall. Mỗi dịch vụ cần xác minh danh tính của bên gọi và quyền đối với hành động cụ thể. Điều này đặc biệt quan trọng trong kiến trúc microservices, nơi nhiều dịch vụ cùng dùng một mạng nhưng có quyền truy cập dữ liệu khác nhau.

## 7. Phân tích đường tấn công

Sơ đồ tài sản và điểm vào cho biết các thành phần tồn tại; phân tích đường tấn công cho biết chúng có thể kết hợp thành chuỗi rủi ro như thế nào.

Có thể mô hình hóa hệ thống như một đồ thị:

- **Nút:** tài sản, danh tính, điểm vào, dữ liệu hoặc vùng tin cậy.
- **Cạnh:** kết nối mạng, quyền gọi API, quyền IAM, luồng dữ liệu, khả năng triển khai hoặc quan hệ phụ thuộc.
- **Điểm bắt đầu:** vị trí mà tác nhân có thể tiếp cận, ví dụ tài khoản người dùng, endpoint công khai hoặc dependency bị xâm nhập.
- **Mục tiêu:** tài sản hoặc hành động cần bảo vệ, ví dụ dữ liệu khách hàng, secret production hay quyền quản trị cloud.

Ví dụ một đường tấn công có thể là:

1. Kẻ tấn công chiếm tài khoản nhà phát triển qua thông tin đăng nhập bị lộ.
2. Tài khoản có quyền ghi vào repository hoặc sửa cấu hình pipeline.
3. Pipeline sử dụng runner có quyền phát hành artifact production.
4. Artifact độc hại được đưa vào image registry và triển khai.
5. Workload chạy với quyền đọc secret không cần thiết.
6. Secret cho phép truy cập database chứa dữ liệu khách hàng.

Không phải mọi bước đều dễ thực hiện. Mục đích của mô hình là tìm các quan hệ quyền và phụ thuộc khiến một điểm yếu ban đầu có thể dẫn tới tác động lớn. Cần xác minh từng cạnh bằng cấu hình và bằng chứng thực tế, thay vì giả định rằng hai thành phần có thể truy cập nhau chỉ vì chúng xuất hiện cạnh nhau trên sơ đồ.

### Ưu tiên đường tấn công

Đánh giá một đường tấn công theo các yếu tố:

| Yếu tố | Câu hỏi |
|---|---|
| Khả năng tiếp cận | Tác nhân có thể bắt đầu từ Internet, tài khoản thường, mạng nội bộ hay cần quyền quản trị? |
| Khả năng khai thác | Có điểm yếu đã biết, cấu hình sai hoặc quy trình dễ bị lạm dụng không? |
| Quyền đạt được | Bước tiếp theo cho phép đọc, sửa, triển khai hay cấp thêm quyền gì? |
| Độ nhạy cảm của mục tiêu | Tài sản cuối cùng chứa dữ liệu hoặc quyền quan trọng đến mức nào? |
| Khả năng lan rộng | Một tài khoản hoặc workload có thể tác động bao nhiêu hệ thống, tenant hoặc môi trường? |
| Khả năng phát hiện | Hoạt động có được ghi nhận, cảnh báo và điều tra kịp thời không? |
| Biện pháp hiện có | Kiểm soát nào đang ngăn chặn hoặc giới hạn đường đi? |

Có thể dùng thang điểm định tính từ 1 đến 5 cho khả năng xảy ra và mức tác động. Điểm số chỉ giúp sắp xếp thảo luận; cần ghi rõ giả định và bằng chứng, không xem kết quả như xác suất chính xác. Một đường tấn công có thể được ưu tiên cao nếu nó dẫn tới dữ liệu rất nhạy cảm hoặc quyền quản trị diện rộng, ngay cả khi điểm bắt đầu không dễ tiếp cận.

Khi xử lý rủi ro, hãy tìm cách cắt đường tấn công tại một hoặc nhiều cạnh:

- Loại bỏ điểm vào không còn cần thiết.
- Thu hẹp quyền ghi repository và quyền sửa pipeline.
- Dùng runner dùng một lần, tách biệt theo dự án và môi trường.
- Dùng danh tính workload và token ngắn hạn thay cho secret dài hạn.
- Ký artifact và xác minh nguồn gốc trước khi triển khai.
- Giới hạn quyền đọc secret theo từng workload.
- Phân đoạn mạng và áp dụng chính sách truy cập giữa các dịch vụ.
- Tăng khả năng phát hiện thay đổi quyền, triển khai và truy cập dữ liệu.

Ưu tiên kiểm soát có thể chặn nhiều đường tấn công hoặc giảm mạnh phạm vi ảnh hưởng. Tuy nhiên, không nên chỉ dựa vào một kiểm soát duy nhất; các lớp xác thực, phân quyền, phân đoạn, bảo vệ dữ liệu và giám sát cần hỗ trợ lẫn nhau.

## 8. Khoanh vùng kiểm thử bảo mật

Một bản đồ ranh giới tốt giúp xác định phạm vi kiểm thử có thể thực hiện an toàn và có giá trị. Phạm vi kiểm thử cần được ghi thành văn bản trước khi bắt đầu, đặc biệt khi có production, dữ liệu thật hoặc hệ thống của bên thứ ba.

Một mô tả phạm vi nên nêu:

| Nội dung | Điều cần ghi rõ |
|---|---|
| Mục tiêu | Ứng dụng, API, account, domain, tenant hoặc môi trường được phép kiểm thử |
| Điểm vào | Hostname, endpoint, giao diện, webhook hoặc luồng xác thực nằm trong phạm vi |
| Danh tính kiểm thử | Tài khoản, role, quyền và tenant được cấp để kiểm tra |
| Kỹ thuật được phép | Kiểm tra cấu hình, phân quyền, xác thực, fuzzing có kiểm soát hoặc kiểm thử xâm nhập |
| Giới hạn | Tốc độ gửi yêu cầu, kích thước dữ liệu, thời gian chạy và giới hạn tài nguyên |
| Dữ liệu | Dữ liệu thử nghiệm được phép sử dụng và quy tắc xử lý dữ liệu nhạy cảm |
| Hành động bị loại trừ | Xóa dữ liệu, mã hóa tống tiền mô phỏng, gây gián đoạn, truy cập dữ liệu ngoài phạm vi hoặc thay đổi production nếu chưa được cho phép |
| Bên thứ ba | Hệ thống nhà cung cấp cần có sự cho phép riêng trước khi kiểm thử |
| Điều phối | Thời gian kiểm thử, đầu mối liên hệ, quy trình dừng khẩn cấp và cách báo cáo phát hiện |

Không suy ra quyền kiểm thử chỉ từ việc một endpoint có thể truy cập được. Quyền sở hữu domain, quyền quản trị cloud và quyền kiểm thử hệ thống của nhà cung cấp có thể thuộc các tổ chức hoặc nhóm khác nhau.

Khi phát hiện một đường đi vượt khỏi phạm vi đã thống nhất, dừng ở mức cần thiết để bảo toàn bằng chứng, không tiếp tục truy cập dữ liệu hoặc tài sản chưa được cho phép, rồi thông báo theo quy trình điều phối. Báo cáo nên mô tả điều kiện tái hiện an toàn, tác động có thể có, tài sản liên quan và biện pháp khắc phục.

## 9. Theo dõi thay đổi của bề mặt tấn công

Bề mặt tấn công thay đổi khi ứng dụng được phát hành, thêm API, mở cổng mạng, cấp quyền mới, thay đổi nhà cung cấp hoặc đưa dependency mới vào bản dựng. Một bản kiểm kê chỉ chính xác tại thời điểm được tạo; cần có quy trình cập nhật để giữ cho bản đồ phản ánh hệ thống đang chạy.

Các nguồn tín hiệu hữu ích gồm:

- Cloud inventory và audit log để phát hiện tài nguyên mới, thay đổi quyền và cấu hình công khai.
- IaC và kết quả triển khai để đối chiếu trạng thái mong muốn với trạng thái thực tế.
- API gateway, DNS, certificate inventory và WAF để phát hiện endpoint hoặc hostname mới.
- IAM và hệ thống SSO để phát hiện role, service account, token và liên kết danh tính mới.
- Kubernetes, container platform và runtime inventory để phát hiện workload hoặc service mới.
- CI/CD, repository, package registry và SBOM để theo dõi thay đổi trong chuỗi cung ứng.
- Hệ thống dữ liệu và log để nhận diện kho dữ liệu mới, luồng xuất dữ liệu hoặc bản sao dữ liệu.
- Danh sách nhà cung cấp và tích hợp để theo dõi token, quyền và phạm vi dữ liệu được chia sẻ.

Nên cập nhật bản đồ khi xảy ra các sự kiện như:

1. Tạo hoặc xóa dịch vụ, API, bucket, database, cluster hay tài khoản cloud.
2. Thêm hostname, endpoint công khai, cổng mạng hoặc kết nối đối tác.
3. Thay đổi role, policy, service account, secret hoặc cơ chế đăng nhập.
4. Thêm dependency, image nền, build runner hoặc bước phát hành.
5. Thay đổi loại dữ liệu, mục đích xử lý, nơi lưu trữ hoặc thời hạn lưu giữ.
6. Chuyển môi trường, region, nhà cung cấp hoặc chủ sở hữu.
7. Phát hiện tài sản không có chủ sở hữu, cấu hình lệch hoặc hoạt động bất thường.

Tự động hóa việc thu thập giúp giảm độ trễ, nhưng cần có người chịu trách nhiệm xử lý sai lệch. Ví dụ, khi phát hiện một bucket mới, quy trình nên xác định chủ sở hữu, dữ liệu, quyền truy cập và lý do tạo bucket; chỉ ghi nhận tên tài nguyên là chưa đủ.

Có thể theo dõi một số chỉ số vận hành:

- Tỷ lệ tài sản quan trọng có chủ sở hữu và môi trường được xác định.
- Số điểm vào công khai chưa có người phụ trách hoặc chưa có kiểm soát xác thực phù hợp.
- Số quyền đặc biệt không có lý do nghiệp vụ hoặc đã quá hạn.
- Thời gian từ khi tài sản thay đổi đến khi bản đồ được cập nhật.
- Số tài sản không rõ nguồn gốc hoặc lệch khỏi cấu hình được phê duyệt.
- Số đường tấn công ưu tiên cao còn tồn tại và thời gian xử lý.

Chỉ số cần phản ánh chất lượng quản lý, không khuyến khích nhóm che giấu tài sản hoặc đóng điểm vào một cách vội vàng để đạt mục tiêu số lượng. Một endpoint được loại bỏ phải được xác minh rằng không còn phụ thuộc hợp lệ nào sử dụng nó.

## 10. Ví dụ: xác định ranh giới cho cổng khách hàng

Giả sử một cổng khách hàng cho phép đăng nhập, xem đơn hàng, tải hóa đơn và nhận trạng thái thanh toán. Hệ thống sử dụng frontend web, API gateway, dịch vụ đơn hàng, database, object storage, IdP, pipeline triển khai và nhà cung cấp thanh toán.

Sơ đồ khái quát:

~~~mermaid
flowchart LR
    U[Người dùng Internet] -->|HTTPS| EDGE[CDN / WAF]
    EDGE --> GW[API Gateway]
    GW --> APP[Dịch vụ đơn hàng]
    APP -->|Workload identity| DB[(Database giao dịch)]
    APP -->|Quyền đọc có giới hạn| OBJ[(Object storage hóa đơn)]
    U -->|Đăng nhập| IDP[Nhà cung cấp danh tính]
    IDP -->|Token / assertion| APP
    APP -->|API tạo giao dịch| PAY[Nhà cung cấp thanh toán]
    PAY -->|Webhook đã xác minh chữ ký| GW
    DEV[Nhà phát triển] --> REPO[Repository]
    REPO --> CI[CI/CD runner]
    CI --> REG[Image registry]
    REG -->|Artifact đã xác minh| APP
    CI --> CLOUD[Cloud control plane]
    CLOUD --> APP
~~~

Sơ đồ cho thấy nhiều ranh giới cần được xem xét:

- Người dùng Internet đi vào vùng biên qua CDN/WAF và API gateway.
- Token từ IdP đi vào ứng dụng; ứng dụng phải kiểm tra issuer, audience, thời hạn và quyền phù hợp.
- Dịch vụ đơn hàng truy cập database và object storage bằng danh tính workload riêng.
- Sự kiện từ nhà cung cấp thanh toán đi vào qua webhook; cần xác minh chữ ký, thời gian và khả năng phát lại.
- Repository, runner, registry và cloud control plane tạo thành chuỗi cung ứng có thể thay đổi mã chạy trong production.

Một đường tấn công đáng quan tâm là tài khoản nhà phát triển bị chiếm, sau đó bị dùng để thay đổi pipeline và phát hành image không mong muốn. Nếu runner có quyền rộng, token dài hạn hoặc workload có thể đọc mọi secret, tác động có thể lan tới database giao dịch.

Các biện pháp cắt giảm rủi ro gồm yêu cầu MFA và quyền ghi tối thiểu cho repository, phê duyệt thay đổi pipeline nhạy cảm, cô lập runner, sử dụng token ngắn hạn, ký và xác minh image, phân quyền secret theo workload, cùng audit log cho thay đổi triển khai. Cần kiểm thử cả đường truy cập trực tiếp vào API và đường quản trị có thể thay đổi ứng dụng.

Kết quả kiểm kê cho ví dụ này nên liên kết mỗi tài sản với chủ sở hữu, môi trường, dữ liệu, điểm vào, danh tính có quyền truy cập và các thành phần phụ thuộc. Khi thêm một API mới hoặc cấp quyền mới cho runner, nhóm có thể xác định ngay những phần của sơ đồ và đánh giá rủi ro cần cập nhật.

## 11. Checklist xác minh ranh giới ứng dụng

Trước khi dùng bản đồ để ra quyết định thiết kế hoặc kiểm thử, hãy xác nhận:

- [ ] Phạm vi nêu rõ chức năng, môi trường, chủ sở hữu và dữ liệu quan trọng.
- [ ] Tài sản ứng dụng, hạ tầng, danh tính, dữ liệu và chuỗi cung ứng đã được kiểm kê.
- [ ] Các phụ thuộc bên ngoài được ghi nhận cùng dữ liệu và quyền được chia sẻ.
- [ ] Điểm vào công khai, nội bộ, quản trị và tự động đã được xác định.
- [ ] Luồng dữ liệu thể hiện nguồn, đích, loại dữ liệu, giao thức và danh tính.
- [ ] Các ranh giới tin cậy được đánh dấu tại điểm thay đổi quyền kiểm soát hoặc giả định bảo mật.
- [ ] Quyền giữa người dùng, workload, môi trường và tenant được mô tả.
- [ ] Đường tấn công tới dữ liệu và quyền quan trọng đã được phân tích.
- [ ] Rủi ro được xếp hạng dựa trên khả năng tiếp cận, tác động và bằng chứng.
- [ ] Phạm vi, giới hạn và đầu mối kiểm thử đã được thống nhất.
- [ ] Có nguồn dữ liệu và quy trình để phát hiện tài sản hoặc quyền mới.
- [ ] Mỗi tài sản quan trọng có chủ sở hữu và thời điểm xác minh gần nhất.

## 12. Sai lầm thường gặp

**Chỉ vẽ ranh giới mạng.** Firewall và subnet không mô tả đầy đủ quyền IAM, danh tính workload, dữ liệu gửi tới SaaS hoặc khả năng thay đổi pipeline. Hãy kết hợp sơ đồ mạng với sơ đồ danh tính, dữ liệu và vận hành.

**Chỉ kiểm kê thành phần đang chạy.** Repository, build runner, registry, IaC, tài khoản quản trị và backup có thể ảnh hưởng tới production dù không trực tiếp phục vụ yêu cầu của người dùng. Hãy đưa chúng vào bản đồ phụ thuộc.

**Coi mạng nội bộ là đáng tin cậy.** Một workload nội bộ có thể bị xâm nhập hoặc cấu hình sai. Dịch vụ nhận yêu cầu vẫn phải xác minh danh tính và quyền của bên gọi.

**Bỏ qua dữ liệu đi ra ngoài.** Luồng gửi tới hệ thống phân tích, hỗ trợ, email hoặc đối tác có thể tạo thêm bản sao dữ liệu và thêm nơi cần kiểm soát truy cập.

**Gộp mọi môi trường vào một phạm vi.** Staging có thể dùng dữ liệu sao chép, secret khác hoặc quyền triển khai khác production. Hãy kiểm kê và đánh giá từng môi trường.

**Chỉ ghi nhận điểm vào đã biết.** API cũ, hostname phụ, webhook, endpoint quản trị và cổng debug có thể vẫn hoạt động. Đối chiếu tài liệu với dữ liệu DNS, gateway, cloud và runtime.

**Không gắn chủ sở hữu cho tài sản.** Khi không rõ ai chịu trách nhiệm, phát hiện bảo mật dễ bị bỏ qua. Mỗi tài sản quan trọng cần có nhóm tiếp nhận và xử lý thay đổi.

**Xem sơ đồ là tài liệu tĩnh.** Kiến trúc và quyền thay đổi liên tục. Cần gắn việc cập nhật bản đồ với quy trình phát hành, thay đổi hạ tầng và cấp quyền.

## 13. Đầu ra cần có

Một lần xác định ranh giới ứng dụng có chất lượng nên tạo ra các đầu ra có thể sử dụng trong thiết kế và vận hành:

1. **Tuyên bố phạm vi:** mục tiêu, chức năng, môi trường, chủ sở hữu và các phụ thuộc liên quan.
2. **Danh mục tài sản:** tài sản, vị trí, dữ liệu, mức phơi lộ, danh tính và người chịu trách nhiệm.
3. **Danh sách điểm vào:** giao diện, API, webhook, cổng quản trị, kênh triển khai và kết nối dịch vụ.
4. **Sơ đồ luồng dữ liệu:** nguồn, đích, loại dữ liệu, giao thức và nơi lưu giữ.
5. **Bản đồ ranh giới tin cậy:** vùng tin cậy, điểm chuyển giao và kiểm soát tại mỗi ranh giới.
6. **Danh sách đường tấn công ưu tiên:** điểm bắt đầu, các bước trung gian, mục tiêu, bằng chứng và biện pháp giảm thiểu.
7. **Phạm vi kiểm thử:** mục tiêu được phép, giới hạn, dữ liệu thử nghiệm và đầu mối điều phối.
8. **Quy trình theo dõi thay đổi:** nguồn tín hiệu, người xử lý, chu kỳ rà soát và cách xác minh trạng thái.

Các đầu ra này cần có liên kết với nhau. Một điểm vào nên dẫn tới tài sản xử lý nó; tài sản nên liên kết với luồng dữ liệu và danh tính có quyền; ranh giới tin cậy nên chỉ ra kiểm soát tương ứng; đường tấn công nên tham chiếu các tài sản và quyền liên quan. Khi các liên kết được duy trì, nhóm có thể đánh giá tác động bảo mật của một thay đổi kiến trúc hoặc quyền truy cập mà không phải dựng lại toàn bộ hiểu biết về hệ thống.

Xác định ranh giới ứng dụng là công việc liên tục. Khi tài sản, điểm vào, luồng dữ liệu, danh tính hoặc phụ thuộc thay đổi, bản đồ cần được cập nhật và các đường tấn công liên quan cần được đánh giá lại. Đây là cơ sở để ưu tiên gia cố, thực hiện kiểm thử có phạm vi và theo dõi bề mặt tấn công theo thời gian.

