# Attack surface và vulnerability

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích attack surface, vulnerability, attack vector, exposure và attack path; phân biệt các khái niệm này khi đánh giá rủi ro.
- Liệt kê các thành phần tạo nên bề mặt tấn công của ứng dụng, API, hạ tầng cloud, danh tính, mạng và chuỗi cung ứng phần mềm.
- Lập bản đồ tài sản, điểm vào, luồng dữ liệu, ranh giới tin cậy và các đường tấn công có thể xảy ra.
- Ưu tiên giảm thiểu dựa trên khả năng tiếp cận, mức độ khai thác, quyền mà điểm yếu có thể đem lại và tác động nghiệp vụ.
- Xác định phạm vi kiểm thử phù hợp và theo dõi thay đổi của bề mặt tấn công theo thời gian.

## 1. Attack surface là gì?

**Attack surface (bề mặt tấn công)** là tập hợp các điểm, giao diện, thành phần và luồng mà qua đó một tác nhân bên ngoài hoặc bên trong có thể tương tác với hệ thống, gửi dữ liệu vào, lấy dữ liệu ra hoặc tác động đến hành vi của hệ thống. Những điểm này có thể bị khai thác trực tiếp, bị lạm dụng bằng quyền hợp lệ hoặc trở thành mắt xích trong một chuỗi tấn công.

Với một ứng dụng web, attack surface có thể bao gồm tên miền công khai, trang đăng nhập, endpoint API, chức năng tải tệp, cookie phiên, máy chủ ứng dụng, cơ sở dữ liệu, kho lưu trữ tệp, tài khoản dịch vụ, pipeline triển khai và dịch vụ của nhà cung cấp bên ngoài. Với một nền tảng cloud, bề mặt còn bao gồm cấu hình mạng, cổng quản trị, role và policy IAM, storage bucket, workload, metadata service, secret store và các kết nối giữa tài khoản hoặc project.

Attack surface không phải một danh sách cố định. Nó thay đổi khi đội ngũ thêm endpoint, mở một cổng mạng, cấp quyền mới, kết nối SaaS, triển khai phiên bản mới, thay đổi cấu hình cloud hoặc đưa thư viện mới vào sản phẩm. Một tài sản đã ngừng sử dụng nhưng vẫn có DNS trỏ tới, chứng thư còn hiệu lực hoặc dịch vụ vẫn chạy cũng có thể tiếp tục tạo ra điểm phơi lộ.

Có thể hình dung attack surface qua ba câu hỏi:

1. **Có gì cần bảo vệ?** Tài sản, dữ liệu, danh tính, dịch vụ và quy trình nào có giá trị?
2. **Có thể tương tác bằng cách nào?** Những điểm vào, giao diện, giao thức, tài khoản và luồng nào kết nối tới tài sản đó?
3. **Từ một điểm tương tác, có thể đi tới đâu?** Các quyền, phụ thuộc và ranh giới tin cậy nào có thể cho phép một tác nhân tiến sâu hơn?

## 2. Phân biệt attack surface với vulnerability và các khái niệm liên quan

Các khái niệm này liên quan chặt chẽ nhưng mô tả những khía cạnh khác nhau của rủi ro.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Attack surface | Tổng thể các điểm và đường tương tác có thể bị tác động | Một API công khai, trang quản trị, role IAM, pipeline CI/CD và kho lưu trữ tệp |
| Vulnerability (lỗ hổng) | Điểm yếu trong thiết kế, mã, cấu hình hoặc quy trình có thể bị khai thác để ảnh hưởng tới tính bảo mật | API kiểm tra quyền truy cập không đầy đủ; storage bucket cấu hình công khai ngoài ý muốn |
| Attack vector (vector tấn công) | Cách hoặc phương tiện được dùng để tiếp cận hay khai thác điểm yếu | Gửi yêu cầu qua API, sử dụng thông tin đăng nhập bị lộ, lợi dụng dependency dễ bị tổn thương |
| Exposure (mức phơi lộ) | Mức độ một tài sản hoặc điểm yếu có thể được tiếp cận trong điều kiện thực tế | Endpoint truy cập được từ Internet; cổng quản trị chỉ truy cập qua VPN; dịch vụ nội bộ không có đường truy cập từ vùng không tin cậy |
| Threat (mối đe dọa) | Tác nhân hoặc sự kiện có khả năng gây ảnh hưởng tới hệ thống | Kẻ tấn công bên ngoài, tài khoản nội bộ bị chiếm quyền, nhà cung cấp bị xâm nhập |
| Attack path (đường tấn công) | Chuỗi điểm và quan hệ mà qua đó tác nhân có thể đi từ điểm tiếp cận tới tài sản hoặc mục tiêu | Endpoint tải tệp → dịch vụ xử lý tệp → tài khoản dịch vụ có quyền rộng → kho dữ liệu |
| Risk (rủi ro) | Khả năng xảy ra và mức độ hậu quả của một tình huống gây hại | Một API công khai có lỗi phân quyền cho phép đọc dữ liệu khách hàng |

Một **vulnerability** có thể tồn tại mà chưa thể bị khai thác từ bên ngoài, chẳng hạn một thành phần dễ bị tổn thương nằm trong mạng cô lập và không có đường gọi tới. Ngược lại, một điểm trong **attack surface** có thể không chứa lỗ hổng đã biết nhưng vẫn cần được quản lý: endpoint đăng nhập là điểm tương tác hợp lệ, song có thể bị dò mật khẩu, lạm dụng quy trình khôi phục tài khoản hoặc khai thác cấu hình giới hạn yêu cầu yếu.

Vì vậy, số lượng lỗ hổng không đại diện đầy đủ cho độ lớn hay mức nguy hiểm của attack surface. Một lỗi phân quyền nghiêm trọng trên API công khai có thể quan trọng hơn nhiều lỗi cấu hình ít tác động trong môi trường không thể tiếp cận. Đánh giá đúng cần kết hợp điểm yếu với khả năng tiếp cận, quan hệ phụ thuộc, quyền có thể đạt được và giá trị của tài sản.

## 3. Những nhóm thành phần tạo nên attack surface

### 3.1. Ứng dụng và giao diện người dùng

Các điểm thường gặp gồm trang đăng nhập, đăng ký, đặt lại mật khẩu, biểu mẫu, chức năng tìm kiếm, tải lên và tải xuống tệp, webhook, giao diện quản trị, chức năng xuất dữ liệu và các endpoint dành cho ứng dụng di động. Đầu vào có thể đến từ trình duyệt, ứng dụng di động, tích hợp đối tác hoặc một dịch vụ khác.

Khi lập danh sách, cần ghi nhận cả giao diện ít được sử dụng, endpoint cũ, phiên bản API còn hoạt động và chức năng chỉ hiển thị với một nhóm người dùng. Việc một liên kết không xuất hiện trên giao diện không có nghĩa endpoint tương ứng không thể được gọi.

### 3.2. API và tích hợp

API mở rộng attack surface thông qua endpoint, phương thức HTTP, tham số, schema, cơ chế xác thực, phân quyền theo đối tượng, giới hạn lưu lượng và webhook. Các API nội bộ cũng cần được xem xét nếu chúng có thể được gọi qua workload khác hoặc qua một kết nối mạng dùng chung.

Tích hợp với hệ thống thanh toán, định danh, CRM, phân tích dữ liệu hoặc đối tác tạo thêm luồng dữ liệu và thông tin xác thực. Cần xác định ai có thể gọi tích hợp, dữ liệu nào được gửi đi, token có phạm vi quyền gì, cách thu hồi quyền và hành vi của hệ thống khi nhà cung cấp gặp sự cố.

### 3.3. Hạ tầng mạng và cloud

Các thành phần cần kiểm kê gồm tên miền và DNS, địa chỉ IP, load balancer, CDN, firewall, security group, VPN, cổng quản trị, container, Kubernetes cluster, máy ảo, serverless function, database, message broker và storage. Cấu hình định tuyến, kết nối ngang giữa các mạng và quyền truy cập từ Internet đều ảnh hưởng đến khả năng tiếp cận.

Một tài nguyên không có địa chỉ công khai vẫn có thể nằm trên đường tấn công nếu workload công khai được phép gọi nó. Ngược lại, một tài nguyên có địa chỉ công khai nhưng được giới hạn truy cập chặt chẽ có mức phơi lộ khác với tài nguyên mở cho mọi nguồn. Cần đánh giá đường kết nối thực tế thay vì chỉ dựa vào nhãn “public” hoặc “private”.

### 3.4. Danh tính và quyền truy cập

Danh tính là một phần quan trọng của attack surface vì quyền hợp lệ có thể được dùng để truy cập dữ liệu hoặc thực hiện hành động nhạy cảm. Phạm vi này bao gồm tài khoản người dùng, tài khoản quản trị, tài khoản dịch vụ, workload identity, khóa API, token, chứng thư, cơ chế đăng nhập một lần, MFA, quy trình cấp và thu hồi quyền, cũng như quan hệ tin cậy giữa các tenant hoặc tài khoản cloud.

Hãy xem xét cả quyền trực tiếp lẫn quyền kế thừa, quyền tạm thời, quyền của ứng dụng bên thứ ba và các credential không có người sở hữu rõ ràng. Một tài khoản dịch vụ có quyền quá rộng có thể biến một lỗi nhỏ ở workload thành sự cố ảnh hưởng nhiều hệ thống.

### 3.5. Dữ liệu và luồng dữ liệu

Dữ liệu có thể đi qua trình duyệt, API gateway, dịch vụ nghiệp vụ, hàng đợi, database, kho tệp, hệ thống phân tích, bản sao lưu và nhà cung cấp. Mỗi lần dữ liệu chuyển qua một thành phần hoặc ranh giới quản trị đều cần được xem xét.

Ghi lại loại dữ liệu, mức nhạy cảm, nơi lưu trữ, nơi xử lý, nơi truyền tới, thời gian lưu giữ và danh tính có quyền đọc hoặc sửa. Luồng xuất dữ liệu thường bị bỏ sót: báo cáo tải xuống, log, bản sao lưu, telemetry và bản sao dữ liệu gửi cho bên thứ ba cũng có thể chứa thông tin nhạy cảm.

### 3.6. Chuỗi cung ứng phần mềm và quy trình vận hành

Attack surface còn nằm trong mã nguồn, package và container image, registry, công cụ build, runner CI/CD, artifact, kho secret, tài khoản nhà phát triển, hệ thống quản lý cấu hình và quy trình phát hành. Một pipeline có quyền triển khai production là tài sản có giá trị cao, ngay cả khi nó không phục vụ yêu cầu trực tiếp từ người dùng.

Các phụ thuộc bên ngoài, action hoặc plugin của pipeline, image nền và công cụ của nhà cung cấp đều có thể ảnh hưởng tới độ tin cậy của phần mềm được phát hành. Cần theo dõi nguồn gốc artifact, quyền của runner, cách bảo vệ secret và khả năng xác minh thay đổi trước khi triển khai.

## 4. Điểm vào, ranh giới tin cậy và đường tấn công

### 4.1. Điểm vào (entry point)

Điểm vào là nơi một tác nhân hoặc hệ thống khác có thể bắt đầu tương tác với phạm vi đang đánh giá. Ví dụ: một hostname công khai, endpoint API, cổng VPN, trang quản trị, webhook, tài khoản liên kết, kênh hỗ trợ khách hàng hoặc pipeline nhận thay đổi mã nguồn.

Với mỗi điểm vào, hãy xác định:

- Ai hoặc thành phần nào có thể sử dụng điểm vào: Internet, nhân viên, đối tác, workload nội bộ hay quản trị viên.
- Giao thức và phương thức tương tác: HTTPS, SSH, giao thức cơ sở dữ liệu, thông điệp hàng đợi, giao diện quản trị hoặc API.
- Cơ chế xác thực và phân quyền: có yêu cầu đăng nhập không, danh tính được xác minh ra sao, quyền được kiểm tra ở cấp chức năng hay cấp từng đối tượng.
- Loại dữ liệu có thể gửi vào hoặc nhận ra, giới hạn kích thước và tần suất, cũng như cách xử lý lỗi.
- Chủ sở hữu, môi trường, mức độ quan trọng và trạng thái sử dụng của điểm vào.

### 4.2. Ranh giới tin cậy (trust boundary)

Ranh giới tin cậy là nơi dữ liệu, lệnh hoặc danh tính đi từ một miền có mức tin cậy, quyền kiểm soát hoặc chính sách bảo mật sang một miền khác. Ví dụ: từ Internet vào mạng ứng dụng, từ frontend vào backend, từ workload sang dịch vụ cloud, từ tenant này sang tenant khác hoặc từ pipeline build sang môi trường production.

Ranh giới không nhất thiết trùng với ranh giới mạng. Hai dịch vụ trong cùng một VPC vẫn có thể thuộc hai miền quyền khác nhau. Một request đi qua API gateway cũng không tự động trở nên đáng tin cậy; backend vẫn phải xác thực danh tính, kiểm tra quyền và xác thực dữ liệu theo ngữ cảnh của chính nó.

Khi vẽ ranh giới, ghi rõ điều kiện để vượt qua ranh giới: xác thực, phê duyệt, kiểm tra schema, kiểm tra quyền, mã hóa, chính sách mạng, xác minh chữ ký hoặc kiểm soát thay đổi. Chỉ đánh dấu “trusted” mà không nêu cơ chế bảo vệ sẽ tạo cảm giác an toàn giả.

### 4.3. Đường tấn công (attack path)

Attack path là chuỗi các điểm tiếp cận và quan hệ cho phép một tác nhân tiến từ vị trí ban đầu tới một tài sản hoặc mục tiêu. Một đường có thể đi qua nhiều dịch vụ, danh tính và ranh giới tin cậy. Đường tấn công thường hình thành từ sự kết hợp của nhiều điểm yếu hoặc cấu hình riêng lẻ.

Ví dụ ở mức kiến trúc:

~~~text
Người dùng bên ngoài
       |
       v
API tải tệp công khai
       |
       v
Dịch vụ xử lý tệp
       |
       v
Tài khoản dịch vụ có quyền đọc rộng
       |
       v
Kho lưu trữ dữ liệu khách hàng
~~~

Trong ví dụ này, cần đánh giá riêng khả năng kiểm soát đầu vào của API, cách dịch vụ xử lý tệp, quyền của tài khoản dịch vụ và chính sách truy cập kho dữ liệu. Nếu tài khoản dịch vụ chỉ có quyền ghi vào một vùng lưu trữ tạm thời, tác động của sự cố tại dịch vụ xử lý có thể được giới hạn đáng kể.

Khi phân tích một đường tấn công, không chỉ hỏi “có lỗ hổng nào?” mà còn hỏi “điểm này kết nối tới đâu?”, “danh tính nào được sử dụng?”, “quyền nào được kế thừa?” và “có kiểm soát nào ngăn bước tiếp theo?”. Điều này giúp tìm ra các đường dẫn rủi ro cao mà việc rà từng tài sản riêng lẻ có thể bỏ sót.

## 5. Lập bản đồ attack surface

Một bản đồ có ích phải liên kết tài sản với điểm vào, chủ sở hữu, luồng dữ liệu, danh tính, ranh giới tin cậy và các kiểm soát. Danh sách tài sản đơn thuần là điểm bắt đầu; nó chưa cho biết một tài sản có thể bị tiếp cận hoặc gây ảnh hưởng đến đâu.

### Bước 1: Xác định phạm vi và mục tiêu

Chốt hệ thống, môi trường, tenant, tài khoản cloud, miền DNS, nhóm API và quy trình triển khai thuộc phạm vi. Ghi rõ những thành phần được quản lý bởi đối tác hoặc nhà cung cấp, những vùng không thuộc phạm vi và đầu mối chịu trách nhiệm. Xác định tài sản nghiệp vụ quan trọng như dữ liệu khách hàng, thông tin xác thực, giao dịch, dịch vụ định danh hoặc chức năng quản trị.

### Bước 2: Kiểm kê tài sản từ nguồn có thẩm quyền

Đối chiếu nhiều nguồn để giảm khả năng bỏ sót:

- Danh mục tài sản và chủ sở hữu nội bộ, nếu có.
- Cloud inventory, cấu hình hạ tầng dưới dạng mã (IaC), tài khoản và project cloud.
- DNS, chứng thư TLS, load balancer, CDN, firewall và cấu hình mạng.
- API gateway, tài liệu API, cấu hình webhook và log định tuyến.
- Repository, manifest dependency, container registry và pipeline CI/CD.
- Identity provider, danh sách role, service account, khóa và ứng dụng OAuth.
- Kết quả kiểm kê hoặc quét bảo mật đã được phê duyệt.

Gắn mỗi tài sản với chủ sở hữu, môi trường, mức quan trọng, trạng thái hoạt động, vị trí quản lý và ngày xác minh gần nhất. Đặc biệt rà soát tài sản không còn chủ, hostname cũ, môi trường thử nghiệm bị bỏ quên và dịch vụ do nhóm khác tạo.

### Bước 3: Liệt kê điểm vào và khả năng tiếp cận

Với từng tài sản, xác định các giao diện có thể tương tác và nguồn có thể truy cập chúng. Phân loại rõ Internet, mạng doanh nghiệp, VPN, mạng workload, tenant hoặc đối tác. Ghi nhận yêu cầu xác thực, cơ chế phân quyền và giới hạn truy cập. Không suy luận rằng một endpoint không tồn tại chỉ vì nó không xuất hiện trong tài liệu giao diện.

### Bước 4: Vẽ luồng dữ liệu và ranh giới tin cậy

Theo dấu dữ liệu từ nơi phát sinh đến nơi lưu trữ, xử lý, chia sẻ và xóa. Với mỗi mũi tên, ghi nguồn, đích, giao thức, loại dữ liệu, danh tính sử dụng và kiểm soát áp dụng. Đánh dấu nơi dữ liệu đi qua miền quản trị khác, nơi quyền được nâng lên hoặc nơi dữ liệu nhạy cảm được giải mã.

### Bước 5: Xác định các đường tấn công đáng chú ý

Kết nối điểm vào với các dịch vụ, danh tính và kho dữ liệu mà nó có thể tác động. Tìm các quan hệ quyền quá rộng, đường đi không cần xác thực, kết nối ngang không cần thiết, secret dùng chung và phụ thuộc bên ngoài có quyền triển khai. Đánh giá cả kịch bản lạm dụng tài khoản hợp lệ, không chỉ kịch bản khai thác từ Internet.

### Bước 6: Xác minh và duy trì bản đồ

Đối chiếu bản đồ với cấu hình thực tế và người sở hữu tài sản. Ghi thời điểm, nguồn dữ liệu và mức độ tin cậy của từng phát hiện. Thiết lập quy trình cập nhật khi có thay đổi kiến trúc, triển khai, DNS, quyền IAM, tích hợp hoặc dependency. Một bản đồ cũ không được xác minh có thể nguy hiểm vì tạo ra giả định sai về phạm vi.

### Ví dụ bảng kiểm kê tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Asset ID và tên | Định danh ổn định, tên dịch vụ hoặc tài nguyên |
| Loại tài sản | API, workload, database, identity, storage, pipeline, SaaS… |
| Chủ sở hữu | Nhóm hoặc vai trò chịu trách nhiệm |
| Môi trường | Production, staging, development hoặc môi trường khác |
| Điểm vào | Hostname, endpoint, cổng, webhook, tài khoản hoặc trigger |
| Khả năng tiếp cận | Internet, VPN, mạng nội bộ, workload cụ thể, đối tác |
| Dữ liệu và quyền | Dữ liệu xử lý, danh tính gọi và phạm vi quyền |
| Ranh giới tin cậy | Các miền mà tài sản giao tiếp hoặc chuyển dữ liệu qua |
| Kiểm soát | Xác thực, phân quyền, network policy, mã hóa, logging… |
| Trạng thái | Đang dùng, sắp ngừng, đã ngừng; ngày xác minh gần nhất |

Ví dụ một bản ghi rút gọn:

| Tài sản | Điểm vào và khả năng tiếp cận | Quyền / dữ liệu | Kiểm soát cần xác minh |
|---|---|---|---|
| Customer API | api.example.test, HTTPS, Internet | Token khách hàng; dữ liệu hồ sơ | Xác thực token, phân quyền theo từng hồ sơ, rate limit, audit log |
| File worker | Hàng đợi nội bộ; chỉ workload được phép gửi | Đọc tệp tạm; ghi object storage | Quyền service account tối thiểu, kiểm tra loại tệp, giới hạn tài nguyên |
| Deployment pipeline | Trigger từ repository và phê duyệt phát hành | Quyền triển khai production | Bảo vệ nhánh, phê duyệt, secret ngắn hạn, kiểm soát runner |

Tên miền .test trong ví dụ chỉ là tên minh họa, không phải hệ thống thật.

## 6. Đánh giá và ưu tiên rủi ro

Không phải mọi điểm trong attack surface đều có mức rủi ro như nhau. Hãy đánh giá ít nhất năm yếu tố:

1. **Mức độ nghiêm trọng của điểm yếu:** lỗi có thể làm lộ dữ liệu, sửa dữ liệu, chiếm tài khoản, thực thi hành động trái phép hay gây gián đoạn không?
2. **Khả năng tiếp cận:** điểm yếu có thể được tiếp cận từ Internet, từ mạng nội bộ, từ một tenant khác hay chỉ từ một workload rất hạn chế?
3. **Khả năng khai thác:** cần quyền hoặc điều kiện đặc biệt nào, có biện pháp bảo vệ đang hoạt động không, và có bằng chứng khai thác thực tế hay không?
4. **Quyền và phạm vi ảnh hưởng:** nếu bị khai thác, tác nhân có thể truy cập dữ liệu nào, nâng quyền tới đâu, di chuyển sang dịch vụ nào hoặc ảnh hưởng bao nhiêu khách hàng?
5. **Giá trị nghiệp vụ và khả năng phục hồi:** tài sản có quan trọng với hoạt động, nghĩa vụ bảo vệ dữ liệu hoặc khả năng khôi phục dịch vụ không?

Có thể dùng công thức định hướng sau để thảo luận và xếp hạng:

~~~text
Ưu tiên xử lý ≈ Khả năng khai thác × Mức phơi lộ × Tác động nghiệp vụ
~~~

Đây là mô hình định tính để hỗ trợ quyết định, không phải phép tính xác suất chính xác. Nhóm bảo mật cần ghi rõ giả định và bằng chứng. Điểm CVSS hoặc nhãn severity của scanner là đầu vào hữu ích, nhưng không thay thế việc xác minh đường tiếp cận, quyền thực tế và tác động trong kiến trúc cụ thể.

Ví dụ: một thư viện có cảnh báo mức nghiêm trọng cao nhưng chỉ được dùng trong công cụ build cô lập, không đưa vào artifact production và không có đường gọi từ hệ thống đang chạy có thể được xếp sau một lỗi phân quyền mức trung bình trên API công khai đang xử lý hồ sơ khách hàng. Nếu thư viện đó nằm trong runner có quyền phát hành production hoặc có thể bị kích hoạt qua pipeline, mức ưu tiên cần được đánh giá lại.

Khi sắp xếp công việc, nên tách ba nhóm:

- **Xử lý ngay:** điểm yếu đang bị khai thác, tài sản công khai có rủi ro nghiêm trọng, credential bị lộ hoặc đường đi trực tiếp tới dữ liệu/tài khoản đặc quyền.
- **Lập kế hoạch có thời hạn:** điểm yếu đã xác minh nhưng có điều kiện khai thác hạn chế, tài sản quan trọng có kiểm soát bù trừ hoặc cấu hình cần thay đổi qua quy trình phát hành.
- **Theo dõi và giảm dần:** điểm yếu tác động thấp, tài sản sắp ngừng hoặc vấn đề cần thêm bằng chứng; vẫn phải có chủ sở hữu và ngày xem xét lại.

Mỗi quyết định chấp nhận rủi ro cần có người chịu trách nhiệm, lý do, phạm vi ảnh hưởng, kiểm soát bù trừ và thời hạn xem xét. “Không thấy cảnh báo” không phải bằng chứng rằng tài sản an toàn.

## 7. Giảm attack surface và xử lý vulnerability

Giảm attack surface là làm cho hệ thống có ít điểm tương tác không cần thiết hơn, giới hạn khả năng tiếp cận và giảm quyền mà một điểm bị xâm nhập có thể đạt được. Xử lý vulnerability là sửa hoặc giảm tác động của một điểm yếu cụ thể. Hai hoạt động bổ trợ cho nhau.

### 7.1. Loại bỏ hoặc thu hẹp điểm vào không cần thiết

- Ngừng dịch vụ, endpoint, tài khoản và môi trường không còn sử dụng; thu hồi DNS, chứng thư, khóa và quyền liên quan theo quy trình.
- Đưa giao diện quản trị vào mạng quản trị hoặc cơ chế truy cập có kiểm soát; giới hạn nguồn truy cập và yêu cầu xác thực mạnh.
- Tắt cổng, giao thức, chức năng debug và endpoint cũ không cần cho vận hành.
- Giới hạn API theo client, tenant, chức năng và mục đích sử dụng; loại bỏ phiên bản API hết vòng đời theo kế hoạch có thông báo.
- Rà soát kết nối ra ngoài để workload chỉ gọi được những dịch vụ thực sự cần thiết.

### 7.2. Củng cố xác thực và phân quyền

- Áp dụng MFA cho tài khoản có quyền cao và các luồng truy cập nhạy cảm.
- Dùng quyền tối thiểu cho người dùng, service account, workload identity và pipeline.
- Kiểm tra quyền ở phía máy chủ cho từng chức năng và từng đối tượng; không chỉ dựa vào việc giao diện đã ẩn nút.
- Dùng credential có thời hạn phù hợp, hỗ trợ thu hồi và luân chuyển; tránh khóa dài hạn dùng chung giữa nhiều dịch vụ.
- Rà soát role kế thừa, trust policy, quyền liên tài khoản và quyền của ứng dụng bên thứ ba.

### 7.3. Bảo vệ dữ liệu và luồng xử lý

- Xác thực dữ liệu ở ranh giới tin cậy; kiểm tra schema, kích thước, định dạng và ngữ cảnh sử dụng.
- Mã hóa dữ liệu khi truyền và khi lưu; quản lý khóa riêng biệt với dữ liệu được bảo vệ.
- Giảm dữ liệu thu thập và lưu giữ; giới hạn quyền đọc, xuất, chia sẻ và sao lưu.
- Tránh ghi token, mật khẩu, khóa hoặc dữ liệu nhạy cảm vào log, thông báo lỗi và artifact.
- Tách vùng tải tệp, vùng xử lý và kho dữ liệu chính; giới hạn quyền và tài nguyên của từng bước.

### 7.4. Gia cố cloud, mạng và workload

- Dùng security group, firewall và network policy theo nguyên tắc chỉ cho phép luồng cần thiết.
- Tách môi trường development, staging và production; kiểm soát đường truy cập và danh tính giữa các môi trường.
- Bật cấu hình bảo vệ phù hợp cho storage, database, container, cluster và dịch vụ quản trị.
- Cập nhật hệ điều hành, runtime, container image và thành phần phụ thuộc theo mức độ rủi ro.
- Giới hạn quyền của workload và khả năng truy cập metadata hoặc secret; không cấp quyền quản trị toàn tài khoản cho một dịch vụ nghiệp vụ thông thường.

### 7.5. Bảo vệ chuỗi cung ứng và quy trình phát hành

- Theo dõi dependency trực tiếp và gián tiếp; đánh giá nguồn, phiên bản, giấy phép và cảnh báo bảo mật.
- Bảo vệ repository, nhánh phát hành, tài khoản nhà phát triển và cấu hình CI/CD.
- Giới hạn quyền của runner, tách runner theo mức độ tin cậy và không để secret production xuất hiện trong job không cần chúng.
- Xác minh artifact và nguồn gốc build; yêu cầu phê duyệt phù hợp trước khi triển khai thay đổi nhạy cảm.
- Có quy trình thu hồi token, khóa và artifact khi phát hiện sự cố chuỗi cung ứng.

WAF, API gateway, scanner và hệ thống phát hiện xâm nhập có thể bổ sung lớp bảo vệ, nhưng không thay thế sửa lỗi gốc, phân quyền đúng và giảm quyền. Một bộ lọc ở phía trước không thể bảo đảm mọi đường gọi nội bộ đều an toàn.

## 8. Kiểm thử attack surface có phạm vi

Kiểm thử cần dựa trên bản đồ tài sản và mục tiêu rủi ro. Trước khi thực hiện, xác định bằng văn bản hệ thống, hostname, IP, API, tenant, môi trường, thời gian, loại kiểm thử, giới hạn lưu lượng, dữ liệu được phép sử dụng và đầu mối liên hệ khi có sự cố. Chỉ kiểm thử tài sản thuộc phạm vi được phê duyệt.

Các hoạt động có thể phối hợp gồm:

| Hoạt động | Câu hỏi cần trả lời | Phạm vi thường phù hợp |
|---|---|---|
| Kiểm kê và rà soát cấu hình | Có tài sản, cổng, dịch vụ hoặc quyền nào bị phơi lộ ngoài dự kiến? | DNS, cloud inventory, network policy, IAM, storage và cấu hình IaC |
| SAST và rà soát mã | Mã có lỗi xử lý đầu vào, xác thực, phân quyền hoặc quản lý secret không? | Repository và phần mã liên quan tới luồng nhạy cảm |
| DAST / API testing | Ứng dụng đang chạy có phản hồi không an toàn hoặc kiểm tra quyền thiếu không? | Endpoint và môi trường được chỉ định; tài khoản thử nghiệm phù hợp |
| SCA và kiểm tra image | Thành phần phụ thuộc hoặc image có vulnerability đã biết không? | Manifest, lockfile, artifact và container image được phát hành |
| Kiểm tra IaC và cloud posture | Cấu hình triển khai có mở quyền hoặc tạo tài nguyên công khai ngoài ý muốn không? | Module IaC, tài khoản và project cloud thuộc phạm vi |
| Kiểm thử xâm nhập | Có thể kết hợp các điểm yếu thành đường tấn công có tác động không? | Kịch bản, mục tiêu và giới hạn được phê duyệt trước |
| Kiểm thử quyền và luồng nghiệp vụ | Người dùng hoặc tenant có thể thao tác trên dữ liệu ngoài quyền của mình không? | Vai trò, tenant và đối tượng thử nghiệm đã xác định |

Ưu tiên kiểm thử các điểm vào công khai, luồng dữ liệu nhạy cảm, chức năng quản trị, danh tính đặc quyền, tích hợp có quyền rộng và đường kết nối giữa các vùng tin cậy. Với production, cần có giới hạn tốc độ, tài khoản thử nghiệm, kế hoạch khôi phục và cơ chế dừng kiểm thử khi có ảnh hưởng ngoài dự kiến.

Kết quả kiểm thử nên liên kết tới asset ID, điểm vào, vulnerability, attack path, bằng chứng, mức độ ảnh hưởng, chủ sở hữu, biện pháp khắc phục và trạng thái xác minh lại. Báo cáo chỉ có danh sách CVE mà không nêu tài sản hoặc đường tiếp cận sẽ khó hỗ trợ ưu tiên.

## 9. Theo dõi thay đổi của attack surface

Vì attack surface thay đổi liên tục, việc kiểm kê định kỳ cần kết hợp với phát hiện thay đổi theo sự kiện. Các sự kiện đáng theo dõi gồm:

- Hostname, IP, chứng thư, cổng hoặc endpoint mới xuất hiện.
- API mới, phiên bản API mới, webhook hoặc tích hợp mới được bật.
- Tài nguyên cloud chuyển từ private sang public hoặc thay đổi security group, route và storage policy.
- Role, trust policy, service account, token hoặc quyền ứng dụng được mở rộng.
- Dependency, container image, build action, runner hoặc pipeline thay đổi.
- Luồng dữ liệu mới, loại dữ liệu mới hoặc nhà cung cấp mới được thêm vào.
- Tài sản không còn người sở hữu, không được cập nhật hoặc không có hoạt động trong thời gian dài.

Có thể đưa các kiểm tra vào quy trình phát triển và vận hành:

1. Khi tạo hoặc thay đổi hạ tầng, so sánh cấu hình trước và sau; yêu cầu phê duyệt khi mở truy cập công khai hoặc cấp quyền nhạy cảm.
2. Trong CI/CD, kiểm tra dependency, image, IaC, secret và cấu hình phát hành theo chính sách của tổ chức.
3. Định kỳ đối chiếu DNS, cloud inventory, API gateway, IdP và danh mục tài sản để phát hiện chênh lệch.
4. Gắn mỗi phát hiện với chủ sở hữu và thời hạn xử lý; xác minh lại sau khi thay đổi được triển khai.
5. Cập nhật bản đồ và kịch bản kiểm thử khi kiến trúc hoặc luồng dữ liệu thay đổi.

Một số chỉ số có thể giúp theo dõi xu hướng:

- Tỷ lệ tài sản có chủ sở hữu và ngày xác minh gần nhất.
- Số điểm vào công khai mới, đã được phê duyệt và chưa được phân loại.
- Số tài khoản hoặc workload có quyền vượt quá nhu cầu đã xác định.
- Thời gian trung bình từ khi phát hiện tới khi đóng hoặc giảm thiểu vulnerability ưu tiên cao.
- Tỷ lệ phát hiện được xác minh lại sau khắc phục.
- Số tài sản cũ, không rõ chủ hoặc không còn cần thiết vẫn có thể truy cập.

Chỉ số cần có định nghĩa và phạm vi ổn định. Ví dụ, số endpoint giảm không nhất thiết đồng nghĩa rủi ro giảm nếu các endpoint còn lại có quyền rộng hơn hoặc tập trung nhiều dữ liệu hơn.

## 10. Ví dụ tổng hợp: ứng dụng SaaS quản lý hồ sơ khách hàng

Giả sử một ứng dụng SaaS có kiến trúc: người dùng truy cập frontend qua CDN; frontend gọi API gateway; API sử dụng dịch vụ định danh; dịch vụ nghiệp vụ đọc và ghi database, object storage; worker xử lý tệp từ hàng đợi; pipeline CI/CD triển khai các dịch vụ; một nhà cung cấp bên ngoài nhận sự kiện thanh toán.

| Thành phần | Điểm tương tác | Tài sản hoặc quyền quan trọng | Việc cần xác minh |
|---|---|---|---|
| CDN và frontend | Hostname công khai, nội dung tĩnh | Phiên người dùng và luồng gọi API | TLS, header bảo mật, cache dữ liệu riêng tư, cấu hình origin |
| API gateway | Endpoint HTTPS | Token, chức năng và dữ liệu hồ sơ | Xác thực, phân quyền theo tenant, giới hạn yêu cầu và log |
| Identity provider | Đăng nhập, callback, khôi phục tài khoản | Danh tính và phiên | MFA, redirect URI, thời hạn token, thu hồi phiên |
| Dịch vụ nghiệp vụ | Request từ gateway và workload nội bộ | Quyền đọc/ghi hồ sơ | Kiểm tra quyền ở phía máy chủ, phân tách tenant, xác thực đầu vào |
| Database | Kết nối từ dịch vụ được phép | Hồ sơ và dữ liệu giao dịch | Network policy, quyền theo dịch vụ, mã hóa và backup |
| File worker và object storage | Hàng đợi, API lưu trữ | Tệp khách hàng và quyền service account | Cách ly tệp, quyền tối thiểu, thời hạn lưu và kiểm tra nội dung |
| CI/CD | Trigger từ repository, phê duyệt release | Quyền triển khai production và secret | Bảo vệ nhánh, runner, secret ngắn hạn, provenance và phê duyệt |
| Nhà cung cấp thanh toán | Webhook và API tích hợp | Sự kiện giao dịch, credential tích hợp | Xác minh chữ ký webhook, chống xử lý lặp, phạm vi token và quy trình thu hồi |

Một số đường cần xem xét:

- Request từ Internet đi qua CDN và API gateway tới dịch vụ nghiệp vụ; cần xác minh quyền trên từng hồ sơ để ngăn truy cập chéo tenant.
- Tệp được gửi tới API, đưa vào hàng đợi và xử lý bởi worker; cần giới hạn định dạng, tài nguyên, quyền của worker và nơi tệp có thể được ghi.
- Thay đổi mã đi qua repository và pipeline tới production; cần bảo vệ nguồn thay đổi, runner, secret và quyền triển khai.
- Webhook từ nhà cung cấp đi vào hệ thống; cần xác minh nguồn, chữ ký, thời điểm và tính duy nhất của sự kiện trước khi cập nhật trạng thái giao dịch.

Giả sử quá trình rà soát phát hiện worker có quyền đọc toàn bộ object storage dù chỉ cần ghi vào một vùng cách ly. Việc thu hẹp quyền này có thể giảm đáng kể phạm vi ảnh hưởng nếu worker gặp sự cố. Nếu đồng thời API công khai thiếu kiểm tra quyền theo tenant, lỗi API cần được ưu tiên cao vì nó có đường tiếp cận trực tiếp tới dữ liệu khách hàng. Hai phát hiện cần được xử lý theo bằng chứng và tác động, không chỉ theo số lượng cảnh báo.

## 11. Những sai lầm thường gặp

- **Chỉ kiểm kê tài sản công khai:** bỏ qua danh tính, pipeline, dịch vụ nội bộ, SaaS, luồng xuất dữ liệu và quan hệ tin cậy.
- **Đồng nhất attack surface với danh sách CVE:** bỏ sót điểm vào hợp lệ, cấu hình quyền và đường tấn công hình thành từ nhiều thành phần.
- **Coi mạng nội bộ là đáng tin cậy:** không xác minh danh tính và quyền ở từng dịch vụ, dẫn đến di chuyển ngang khi một workload bị xâm nhập.
- **Chỉ kiểm tra giao diện:** bỏ sót endpoint cũ, API không được liên kết trên giao diện và chức năng chỉ gọi được bằng request trực tiếp.
- **Dựa hoàn toàn vào công cụ quét:** scanner có thể bỏ sót luồng nghiệp vụ, quyền theo tenant, tài sản không được đưa vào phạm vi hoặc cấu hình chỉ thể hiện khi chạy thực tế.
- **Không gắn chủ sở hữu:** phát hiện tồn tại lâu nhưng không có người chịu trách nhiệm và thời hạn xử lý.
- **Không cập nhật sau triển khai:** bản đồ nhanh chóng lỗi thời khi thêm cloud resource, endpoint, quyền hoặc tích hợp.
- **Dùng một biện pháp bảo vệ cho mọi ranh giới:** gateway hoặc WAF không thay thế kiểm tra quyền ở backend, kiểm soát workload và bảo vệ dữ liệu.

## 12. Checklist rà soát

- [ ] Phạm vi hệ thống, môi trường, tenant và chủ sở hữu đã được xác định.
- [ ] Tài sản ứng dụng, API, cloud, mạng, danh tính, dữ liệu và chuỗi cung ứng đã được kiểm kê.
- [ ] Mỗi tài sản quan trọng có điểm vào, khả năng tiếp cận và trạng thái hoạt động rõ ràng.
- [ ] Luồng dữ liệu nhạy cảm và ranh giới tin cậy đã được ghi lại.
- [ ] Các tài khoản, service account, token và quyền liên quan đã được rà soát.
- [ ] Những đường tấn công đáng chú ý đã được phân tích theo quyền và tác động.
- [ ] Vulnerability được ưu tiên theo khả năng khai thác, mức phơi lộ và tác động nghiệp vụ.
- [ ] Điểm vào và quyền không cần thiết đã được thu hẹp hoặc có kế hoạch xử lý.
- [ ] Phạm vi, giới hạn và bằng chứng của hoạt động kiểm thử đã được ghi nhận.
- [ ] Thay đổi DNS, API, cloud, IAM, dependency và pipeline có cơ chế theo dõi.
- [ ] Phát hiện có chủ sở hữu, thời hạn, trạng thái khắc phục và kết quả xác minh lại.

## Kết luận

Attack surface mô tả nơi hệ thống có thể bị tương tác; vulnerability mô tả điểm yếu có thể bị lợi dụng tại một thành phần hoặc quy trình. Đánh giá bảo mật hiệu quả cần nối hai góc nhìn này với exposure, trust boundary, danh tính, luồng dữ liệu và attack path. Khi bản đồ tài sản được duy trì cùng quy trình ưu tiên rủi ro, kiểm thử có phạm vi và theo dõi thay đổi, đội ngũ có thể tập trung gia cố những điểm có khả năng dẫn tới tác động lớn nhất.

