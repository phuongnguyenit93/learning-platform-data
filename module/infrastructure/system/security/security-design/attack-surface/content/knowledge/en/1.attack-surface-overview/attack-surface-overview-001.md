# Attack surface là gì?

Bất kỳ ứng dụng nào cũng có những nơi người dùng, hệ thống khác hoặc người quản trị có thể tương tác với nó. Đó có thể là một trang đăng nhập, API, cổng quản trị, máy chủ cloud, tài khoản dịch vụ, webhook hay quy trình đưa mã nguồn lên môi trường chạy. Mỗi nơi như vậy tạo ra một cơ hội để một tác nhân bên ngoài hoặc bên trong hệ thống gửi yêu cầu, cung cấp dữ liệu, sử dụng quyền hoặc làm thay đổi trạng thái.

**Attack surface (bề mặt tấn công)** là tập hợp các tài sản, điểm tiếp xúc, giao diện, danh tính, luồng dữ liệu và mối quan hệ tin cậy mà qua đó một tác nhân có thể tương tác với hệ thống và tìm cách làm ảnh hưởng đến tính bảo mật, tính toàn vẹn hoặc tính sẵn sàng của hệ thống. Bề mặt này bao gồm cả những gì được công khai trên Internet lẫn những gì chỉ có thể tiếp cận từ mạng nội bộ, tài khoản đã xác thực, môi trường cloud hoặc chuỗi cung ứng phần mềm.

Hiểu bề mặt tấn công giúp đội ngũ bảo mật trả lời ba câu hỏi nền tảng: hệ thống đang có những gì, ai hoặc điều gì có thể tiếp cận từng thành phần, và từ một điểm tiếp xúc thì có thể đi đến tài sản hay dữ liệu nào. Đây là cơ sở để ưu tiên gia cố, thiết kế kiểm thử có phạm vi và nhận biết khi hệ thống thay đổi.

## 1. Phân biệt attack surface với các khái niệm liên quan

Các thuật ngữ bảo mật sau thường xuất hiện cùng nhau nhưng mô tả những khía cạnh khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Attack surface** | Toàn bộ phạm vi tài sản và điểm tương tác có thể bị tác nhân sử dụng để tác động đến hệ thống | Website, API, tài khoản cloud, cổng quản trị, pipeline triển khai và các tích hợp |
| **Entry point (điểm vào)** | Một vị trí cụ thể nơi tác nhân có thể gửi yêu cầu, dữ liệu hoặc lệnh vào hệ thống | Endpoint đăng nhập, API nhận đơn hàng, SSH, webhook |
| **Attack vector (vector tấn công)** | Cách thức hoặc phương tiện được dùng để khai thác một điểm tiếp xúc hay điểm yếu | Lạm dụng phiên đăng nhập, gửi tệp độc hại, khai thác API thiếu kiểm tra quyền |
| **Vulnerability (lỗ hổng)** | Điểm yếu trong thiết kế, mã nguồn, cấu hình hoặc vận hành có thể bị khai thác | Kiểm tra quyền truy cập sai, thư viện lỗi thời, bucket lưu trữ công khai |
| **Attack path (đường tấn công)** | Chuỗi bước liên kết nhiều điểm yếu, quyền hoặc thành phần để đạt mục tiêu | Tài khoản nhân viên bị chiếm → truy cập kho mã → sửa artifact → triển khai mã độc |
| **Exposure (mức phơi lộ)** | Mức độ một tài sản hoặc giao diện có thể được tiếp cận trong một bối cảnh cụ thể | Dịch vụ quản trị mở ra Internet hoặc chỉ cho phép truy cập qua VPN |

Một điểm vào không nhất thiết chứa lỗ hổng. Một API được thiết kế tốt vẫn thuộc bề mặt tấn công vì nó nhận yêu cầu từ bên ngoài và phải xử lý dữ liệu, danh tính, quyền truy cập. Ngược lại, một lỗ hổng trong thành phần không thể tiếp cận từ bất kỳ đường đi nào có thể có khả năng bị khai thác thấp hơn, dù vẫn cần được quản lý.

Vì vậy, **bề mặt tấn công không phải là danh sách lỗ hổng** và cũng không đơn giản là số lượng cổng mạng đang mở. Nó mô tả phạm vi tương tác và những con đường có thể dẫn đến tác động. Việc đánh giá rủi ro cần kết hợp bề mặt này với điểm yếu, khả năng tiếp cận, quyền của tác nhân và mức độ quan trọng của tài sản đích.

## 2. Những thành phần tạo nên bề mặt tấn công

Trong một hệ thống hiện đại, bề mặt tấn công trải rộng qua ứng dụng, API, hạ tầng, danh tính, mạng và chuỗi cung ứng. Một bản kiểm kê chỉ có máy chủ và địa chỉ IP sẽ bỏ sót nhiều đường tiếp cận quan trọng.

### 2.1. Tài sản và dịch vụ

Tài sản là những thành phần cần được bảo vệ hoặc có thể ảnh hưởng đến hoạt động của hệ thống. Ví dụ:

- Ứng dụng web, ứng dụng di động, dịch vụ backend và microservice.
- API gateway, endpoint REST hoặc GraphQL, dịch vụ gRPC và webhook.
- Máy chủ, máy ảo, container, cluster Kubernetes, serverless function và tài nguyên cloud.
- Cơ sở dữ liệu, kho đối tượng, hàng đợi thông điệp, bộ nhớ đệm, bản sao lưu và hệ thống ghi log.
- Tên miền, bản ghi DNS, chứng thư số, địa chỉ IP và các điểm kết nối mạng.
- Kho mã nguồn, hệ thống build, runner CI/CD, kho package và registry lưu artifact.
- Tài khoản người dùng, tài khoản quản trị, tài khoản dịch vụ, khóa truy cập và token.

Tài sản có thể tồn tại trong nhiều môi trường như phát triển, kiểm thử, staging và production. Một tài nguyên thử nghiệm bị bỏ quên vẫn có thể tạo đường vào hệ thống thật nếu dùng chung danh tính, mạng, bí mật hoặc dữ liệu.

### 2.2. Điểm vào và giao diện

Điểm vào là nơi dữ liệu, yêu cầu hoặc lệnh đi vào một thành phần. Các ví dụ phổ biến gồm:

- Biểu mẫu đăng nhập, đăng ký, đặt lại mật khẩu, tải tệp và tìm kiếm.
- Endpoint API, tham số URL, header, cookie, nội dung request và giao thức truyền thông.
- Cổng quản trị, giao diện vận hành, SSH, RDP, bảng điều khiển cloud và giao diện Kubernetes.
- Webhook, hàng đợi, bộ nhận sự kiện, kết nối đối tác và giao diện nhập dữ liệu hàng loạt.
- Luồng cấp token, đăng nhập một lần (SSO), OAuth, liên kết tài khoản và chức năng hỗ trợ khách hàng.
- Trigger của pipeline, quy trình duyệt mã, script triển khai và cơ chế cập nhật phần mềm.

Một giao diện có thể có nhiều điểm vào. Chẳng hạn, API tạo đơn hàng có thể nhận dữ liệu từ ứng dụng web, ứng dụng di động, đối tác thanh toán và tác vụ nền. Mỗi nguồn có danh tính, quyền, định dạng dữ liệu và mức độ tin cậy khác nhau; vì thế cần ghi nhận từng luồng thay vì xem chúng là một kết nối duy nhất.

### 2.3. Danh tính và quyền

Danh tính quyết định ai hoặc thành phần nào được phép thực hiện hành động. Bề mặt tấn công liên quan đến:

- Tài khoản người dùng, nhân viên, nhà cung cấp và quản trị viên.
- Tài khoản dịch vụ, workload identity, role và cơ chế ủy quyền giữa các tài khoản cloud.
- Mật khẩu, khóa API, access token, refresh token, cookie phiên và chứng thư máy.
- Quy trình đăng nhập, khôi phục tài khoản, cấp quyền, nâng quyền và thu hồi quyền.
- Quyền của pipeline, bot, ứng dụng bên thứ ba và các tích hợp tự động.

Một dịch vụ không mở cổng trực tiếp ra Internet vẫn có thể bị tác động nếu kẻ tấn công chiếm được tài khoản có quyền truy cập. Do đó, cần xem danh tính và quyền như những đường tiếp cận thực sự, không chỉ là cấu hình phụ trợ.

### 2.4. Luồng dữ liệu và ranh giới tin cậy

Luồng dữ liệu cho biết dữ liệu đi từ đâu, qua thành phần nào, được xử lý ở đâu và cuối cùng được lưu hoặc gửi đến đâu. Ranh giới tin cậy là nơi dữ liệu, danh tính hoặc quyền đi từ một vùng có mức tin cậy này sang vùng khác.

Ví dụ về ranh giới tin cậy:

- Từ Internet vào mạng ứng dụng.
- Từ frontend vào API backend.
- Từ dịch vụ của tổ chức sang API của đối tác.
- Từ tài khoản cloud của nhóm phát triển sang tài khoản production.
- Từ runner CI/CD sang kho artifact và môi trường triển khai.
- Từ một workload sang dịch vụ quản lý bí mật hoặc metadata của cloud.

Tại mỗi ranh giới, cần xác định dữ liệu nào được chấp nhận, danh tính nào được tin cậy, quyền nào được chuyển tiếp và kiểm soát nào xác minh yêu cầu. Nếu một thành phần nhận dữ liệu từ vùng ít tin cậy nhưng xử lý nó như dữ liệu nội bộ đáng tin cậy, ranh giới đó có thể trở thành vị trí rủi ro.

### 2.5. Cấu hình, vận hành và chuỗi cung ứng

Bề mặt tấn công còn hình thành từ cách hệ thống được cấu hình và duy trì. Các ví dụ gồm cổng quản trị không cần thiết, dịch vụ debug, kho lưu trữ công khai, rule mạng quá rộng, secret nằm trong cấu hình, image container cũ, package không được kiểm soát hoặc runner CI dùng chung quyền quá lớn.

Chuỗi cung ứng phần mềm cũng là một phần của bề mặt tấn công. Mã nguồn, thư viện, công cụ build, package registry, artifact và quy trình phát hành có thể ảnh hưởng trực tiếp đến phần mềm đang chạy. Nếu một mắt xích bị xâm phạm, tác động có thể lan đến nhiều môi trường mà không cần khai thác giao diện công khai của ứng dụng.

## 3. Nhìn bề mặt tấn công qua một ví dụ

Giả sử một cửa hàng trực tuyến có website, ứng dụng di động, API, dịch vụ thanh toán, cơ sở dữ liệu, kho lưu trữ hóa đơn và pipeline CI/CD. Những thành phần này tạo thành nhiều điểm tiếp xúc:

| Thành phần | Điểm tiếp xúc hoặc quyền cần xem xét | Câu hỏi bảo mật |
|---|---|---|
| Website | Đăng nhập, tìm kiếm, giỏ hàng, tải hóa đơn | Dữ liệu đầu vào có được xác thực và xử lý an toàn không? |
| API | Endpoint xem đơn, tạo đơn, hủy đơn | Mỗi yêu cầu có kiểm tra danh tính và quyền trên đúng đối tượng không? |
| Dịch vụ thanh toán | Webhook và khóa tích hợp | Chữ ký webhook có được xác minh và secret có được bảo vệ không? |
| Kho lưu trữ | URL tải hóa đơn và quyền đọc object | Người dùng có thể truy cập hóa đơn của người khác không? |
| Cloud | Role, security group, control plane | Quyền quản trị có bị cấp quá rộng hoặc để lộ ra ngoài không? |
| CI/CD | Kho mã, runner, artifact và quyền triển khai | Ai có thể thay đổi mã hoặc artifact được đưa lên production? |

Sơ đồ dưới đây minh họa các luồng chính. Nó không phải sơ đồ triển khai đầy đủ; mục đích là chỉ ra rằng một ứng dụng có nhiều đường tương tác và nhiều ranh giới tin cậy.

~~~mermaid
flowchart LR
  internet["Internet / người dùng"] --> edge["CDN / WAF"]
  edge --> web["Web frontend"]
  edge --> api["API gateway"]
  web --> api
  partner["Đối tác"] --> hook["Webhook"] --> api
  api --> identity["Dịch vụ định danh"]
  api --> service["Dịch vụ nghiệp vụ"]
  service --> data["CSDL / object storage"]
  developer["Nhà phát triển / CI/CD"] --> registry["Kho artifact"]
  registry --> runtime["Môi trường chạy trên cloud"]
  runtime --> service
  admin["Quản trị viên"] --> control["Cloud control plane"]
  control --> runtime
~~~

Hãy xét hai đường tấn công giả định:

1. Kẻ tấn công gửi yêu cầu đến API xem đơn hàng. API xác thực người dùng nhưng chỉ kiểm tra người dùng đã đăng nhập, không kiểm tra đơn hàng có thuộc về người đó hay không. Điểm vào là API; điểm yếu nằm ở kiểm soát quyền trên từng đối tượng; tài sản bị ảnh hưởng là dữ liệu đơn hàng.
2. Kẻ tấn công chiếm tài khoản nhà phát triển có quyền sửa pipeline. Từ pipeline, kẻ đó thay đổi artifact rồi sử dụng quyền triển khai để đưa phiên bản bị sửa lên production. Đường tấn công đi qua danh tính, kho mã, hệ thống build, kho artifact và môi trường chạy.

Hai ví dụ cho thấy việc chỉ kiểm tra website công khai sẽ không phát hiện đầy đủ rủi ro. Bề mặt tấn công phải bao gồm cả giao diện ứng dụng và những quyền, dịch vụ, quy trình có thể tác động đến ứng dụng.

## 4. Bề mặt tấn công thay đổi theo tác nhân và bối cảnh

Không có một danh sách bề mặt tấn công duy nhất đúng cho mọi tình huống. Phạm vi quan sát phụ thuộc vào tác nhân, quyền và vị trí truy cập:

- **Tác nhân bên ngoài chưa xác thực:** thường chỉ tiếp cận được tài nguyên công khai, endpoint Internet, DNS, website và API cho phép truy cập ẩn danh.
- **Người dùng đã xác thực:** có thể tiếp cận thêm dữ liệu cá nhân, chức năng theo vai trò, API nội bộ dành cho người dùng và các luồng quản lý phiên.
- **Nhân viên hoặc nhà cung cấp:** có thể truy cập VPN, công cụ vận hành, kho mã, hệ thống hỗ trợ hoặc dữ liệu theo quyền được cấp.
- **Tài khoản dịch vụ bị xâm phạm:** có thể gọi API nội bộ, đọc secret hoặc truy cập tài nguyên cloud tùy theo quyền của workload.
- **Quản trị viên hoặc tài khoản cloud có đặc quyền:** có thể tác động đến cấu hình mạng, danh tính, lưu trữ, log và môi trường triển khai.

Khi xác định phạm vi, hãy nêu rõ hệ thống, môi trường, loại tác nhân và giả định về quyền truy cập. Một dịch vụ được đánh giá là “nội bộ” vẫn có thể nằm trong phạm vi nếu tác nhân đã chiếm một máy nội bộ, một tài khoản VPN hoặc một workload có quyền gọi dịch vụ đó.

## 5. Vì sao cần xác định bề mặt tấn công?

Kiểm kê và hiểu bề mặt tấn công mang lại một số lợi ích trực tiếp:

1. **Tìm tài sản bị bỏ sót:** phát hiện subdomain, API, môi trường thử nghiệm, tài khoản dịch vụ, bucket hoặc tích hợp không còn được nhóm vận hành nhận biết.
2. **Hiểu đường tiếp cận:** biết một tác nhân có thể đi từ điểm vào nào đến dữ liệu, hệ thống hoặc quyền quan trọng nào.
3. **Ưu tiên đúng việc:** tập trung vào điểm tiếp xúc có thể dẫn đến tác động lớn, thay vì xử lý mọi phát hiện với mức ưu tiên như nhau.
4. **Xác định phạm vi kiểm thử:** giúp kiểm thử bảo mật có mục tiêu, có chủ sở hữu và giới hạn rõ ràng.
5. **Giảm rủi ro khi thay đổi:** nhận biết API mới, cổng mới, quyền mới, dịch vụ mới hoặc tích hợp mới làm mở rộng phạm vi tiếp xúc.
6. **Hỗ trợ ứng phó sự cố:** khi một tài khoản, thành phần hoặc nhà cung cấp bị xâm phạm, bản đồ tài sản và luồng tin cậy giúp xác định vùng có thể bị ảnh hưởng.

Nếu không có kiểm kê đáng tin cậy, tổ chức khó biết mình cần bảo vệ những gì và khó chứng minh một thay đổi đã thực sự thu hẹp rủi ro.

## 6. Cách tiếp cận để xác định bề mặt tấn công

Ở mức tổng quan, quá trình xác định bề mặt tấn công có thể thực hiện theo các bước sau:

### Bước 1: Xác định phạm vi và mục tiêu

Ghi rõ ứng dụng, dịch vụ, tài khoản cloud, mạng, môi trường và tổ chức sở hữu. Xác định loại tác nhân cần xem xét, chẳng hạn người dùng Internet, người dùng nội bộ, nhà cung cấp hoặc tài khoản dịch vụ. Làm rõ mục tiêu bảo vệ như dữ liệu khách hàng, chức năng thanh toán, quyền quản trị hay tính sẵn sàng của dịch vụ.

### Bước 2: Lập danh mục tài sản

Kết hợp các nguồn kiểm kê phù hợp như danh mục tài sản, nền tảng cloud, DNS, API gateway, hệ thống quản lý danh tính, cấu hình mạng, kho mã, container registry và danh sách tích hợp. Ghi nhận cả môi trường production lẫn các môi trường liên quan có quyền hoặc dữ liệu kết nối đến production.

Mỗi bản ghi nên có tối thiểu: tên hoặc định danh tài sản, loại tài sản, môi trường, chủ sở hữu, vị trí triển khai, mức độ quan trọng, trạng thái hoạt động và thời điểm xác minh gần nhất.

### Bước 3: Ghi nhận điểm vào và điều kiện truy cập

Với từng tài sản, ghi lại giao diện, giao thức, nguồn kết nối, yêu cầu xác thực, cơ chế phân quyền và nhóm người hoặc hệ thống được phép truy cập. Phân biệt điểm tiếp xúc công khai, điểm tiếp xúc chỉ dành cho mạng nội bộ và điểm tiếp xúc yêu cầu danh tính hoặc quyền đặc biệt.

### Bước 4: Vẽ luồng dữ liệu và ranh giới tin cậy

Theo dõi dữ liệu quan trọng từ nơi phát sinh đến nơi xử lý, lưu trữ và chia sẻ. Đánh dấu các bước chuyển vùng tin cậy, chuyển tài khoản, trao đổi token và gọi dịch vụ bên thứ ba. Tại mỗi bước, xác định kiểm soát xác thực, phân quyền, xác minh dữ liệu và ghi log.

### Bước 5: Liên kết tài sản với chủ sở hữu và rủi ro

Gắn mỗi tài sản và điểm vào với nhóm chịu trách nhiệm, dữ liệu có thể truy cập, quyền có thể sử dụng, phụ thuộc kỹ thuật và kiểm soát hiện có. Bản kiểm kê không có chủ sở hữu hoặc không có ngày xác minh sẽ nhanh chóng mất độ tin cậy.

### Bước 6: Xác minh trong phạm vi được phép

Đối chiếu danh mục với cấu hình và trạng thái thực tế bằng các phương pháp được tổ chức cho phép. Kiểm tra xem endpoint còn hoạt động không, quyền có đúng như tài liệu không, tài nguyên có bị công khai ngoài dự kiến không và luồng dữ liệu có khớp với thiết kế không. Mọi hoạt động kiểm thử chủ động cần có phạm vi, thời gian và quyền thực hiện rõ ràng.

## 7. Đánh giá và ưu tiên rủi ro

Không phải mọi điểm tiếp xúc đều có mức rủi ro như nhau. Khi ưu tiên, cần xem xét đồng thời:

- **Khả năng tiếp cận:** tài sản có công khai trên Internet, chỉ mở trong mạng nội bộ hay cần quyền đặc biệt?
- **Điều kiện khai thác:** tác nhân cần tài khoản, token, vị trí mạng hoặc tương tác của người dùng nào?
- **Mức đặc quyền:** điểm vào có thể thực hiện hành động với quyền người dùng, quyền dịch vụ hay quyền quản trị?
- **Giá trị tài sản:** dữ liệu hoặc chức năng phía sau có nhạy cảm hay quan trọng với hoạt động không?
- **Điểm yếu đã biết:** có lỗi phần mềm, cấu hình sai, quyền quá rộng hoặc kiểm soát bị thiếu không?
- **Khả năng lan rộng:** từ thành phần này có thể di chuyển sang hệ thống, tài khoản hoặc môi trường khác không?
- **Kiểm soát giảm thiểu:** xác thực mạnh, phân đoạn mạng, giới hạn quyền, giám sát và cơ chế phát hiện có làm giảm khả năng hoặc tác động không?

Ví dụ, một API công khai cho phép thay đổi thông tin thanh toán mà thiếu kiểm tra quyền thường cần được xử lý trước một giao diện thử nghiệm ít dữ liệu, chỉ truy cập được trong môi trường cô lập. Tuy nhiên, một cổng quản trị nội bộ có quyền cao vẫn có thể có mức ưu tiên lớn nếu nhiều tài khoản hoặc workload có khả năng tiếp cận nó.

Không nên gộp mọi yếu tố thành một điểm số duy nhất rồi xem đó là kết luận tuyệt đối. Điểm số chỉ hỗ trợ sắp xếp; quyết định cuối cùng cần xét bối cảnh, tác động kinh doanh, khả năng khai thác và mức độ tin cậy của dữ liệu kiểm kê.

## 8. Những cách phổ biến để thu hẹp bề mặt tấn công

Sau khi xác định và ưu tiên, tổ chức có thể giảm số điểm tiếp xúc hoặc giảm khả năng một điểm tiếp xúc bị lạm dụng:

- Gỡ bỏ dịch vụ, endpoint, tài khoản, cổng mạng và môi trường không còn cần thiết.
- Giới hạn nguồn truy cập bằng firewall, security group, private endpoint, VPN hoặc phân đoạn mạng phù hợp.
- Yêu cầu xác thực mạnh và kiểm tra quyền trên từng tài nguyên, đối tượng và hành động.
- Áp dụng nguyên tắc đặc quyền tối thiểu cho người dùng, tài khoản dịch vụ, workload và pipeline.
- Bảo vệ token, khóa API, chứng thư và secret; giới hạn phạm vi, thời hạn và khả năng sử dụng của chúng.
- Xác thực dữ liệu đầu vào, kiểm soát tải tệp, giới hạn kích thước và loại nội dung, đồng thời xử lý lỗi an toàn.
- Cập nhật hệ điều hành, framework, thư viện, image container và công cụ build theo quy trình quản lý lỗ hổng.
- Bảo vệ kho mã, quy trình review, runner CI/CD, artifact và quyền triển khai; xác minh nguồn gốc của thành phần được phát hành.
- Tắt debug và giao diện quản trị không cần thiết; loại bỏ cấu hình mặc định, dữ liệu mẫu và thông tin nhạy cảm khỏi môi trường chạy.
- Ghi log, giám sát truy cập bất thường và cảnh báo khi tài sản, quyền hoặc cấu hình thay đổi ngoài dự kiến.

Giảm bề mặt tấn công không có nghĩa là loại bỏ mọi giao diện. Một ứng dụng vẫn cần API để phục vụ khách hàng. Mục tiêu là chỉ giữ những điểm tiếp xúc có lý do nghiệp vụ rõ ràng, giới hạn đối tượng có thể truy cập, giảm quyền của chúng và kiểm soát dữ liệu đi qua.

## 9. Theo dõi bề mặt tấn công theo thời gian

Bề mặt tấn công thay đổi khi nhóm phát triển thêm API, mở môi trường mới, thay đổi rule mạng, cấp quyền cho đối tác, cập nhật pipeline hoặc triển khai dịch vụ cloud. Vì vậy, kiểm kê một lần không đủ.

Nên gắn việc cập nhật bề mặt tấn công với các hoạt động thay đổi như:

- Tạo hoặc xóa tài nguyên cloud, máy chủ, container và endpoint.
- Thêm subdomain, chứng thư, API, webhook hoặc tích hợp bên thứ ba.
- Thay đổi role, policy, nhóm quyền, secret và cơ chế xác thực.
- Thay đổi repository, dependency, runner, artifact hoặc quyền triển khai.
- Mở cổng, thay đổi định tuyến, security group, firewall hoặc cấu hình public access.
- Chuyển dữ liệu sang hệ thống mới hoặc thay đổi nơi lưu trữ và chia sẻ dữ liệu.

Một số chỉ số có thể giúp theo dõi chất lượng quản lý gồm tỷ lệ tài sản có chủ sở hữu, tỷ lệ tài sản được xác minh gần đây, số endpoint công khai chưa được phê duyệt, số quyền đặc biệt không còn cần thiết, số tài nguyên không rõ nguồn gốc và thời gian xử lý một điểm phơi lộ có rủi ro cao. Cần đọc các chỉ số trong bối cảnh: số endpoint giảm không tự động chứng minh rủi ro giảm nếu những endpoint còn lại có quyền rộng hơn hoặc truy cập dữ liệu nhạy cảm hơn.

Khi phát hiện thay đổi, đội ngũ phụ trách cần xác định thay đổi có hợp lệ không, chủ sở hữu là ai, ranh giới tin cậy nào bị ảnh hưởng và có cần cập nhật kiểm thử hay kiểm soát hay không. Bản đồ bề mặt tấn công nên phản ánh trạng thái hiện tại có thể xác minh, đồng thời lưu dấu thời điểm và nguồn dữ liệu.

## 10. Những sai lầm thường gặp

- **Chỉ kiểm kê tài sản công khai:** bỏ qua tài khoản nội bộ, quyền cloud, pipeline, workload identity và tích hợp đối tác.
- **Chỉ đếm cổng hoặc lỗ hổng:** không thể hiện được ai truy cập được, dữ liệu nào bị ảnh hưởng và đường đi đến tài sản quan trọng.
- **Coi “nội bộ” là an toàn:** mạng nội bộ hoặc tài khoản đã xác thực vẫn có thể bị xâm phạm; quyền cần được giới hạn và kiểm tra.
- **Không gắn chủ sở hữu:** phát hiện có thể tồn tại lâu vì không có nhóm chịu trách nhiệm xử lý.
- **Bỏ qua tài nguyên tạm thời:** môi trường thử nghiệm, bản sao, endpoint cũ và tài nguyên tự động tạo có thể bị quên sau khi công việc kết thúc.
- **Không theo dõi thay đổi:** danh mục nhanh chóng lỗi thời khi kiến trúc, cấu hình hoặc tích hợp thay đổi.
- **Kiểm thử vượt phạm vi:** hoạt động xác minh không có phê duyệt hoặc giới hạn rõ ràng có thể gây gián đoạn và tạo rủi ro mới.

## 11. Tự kiểm tra mức độ hiểu

Trước khi chuyển sang các chủ đề chi tiết hơn, hãy thử trả lời:

1. Vì sao một API không có lỗ hổng đã biết vẫn thuộc bề mặt tấn công?
2. Một tài khoản dịch vụ có quyền đọc dữ liệu production tạo ra đường tiếp cận nào, dù dịch vụ đó không công khai trên Internet?
3. Khi một webhook mới được thêm vào, những thông tin nào cần cập nhật trong bản đồ bề mặt tấn công?
4. Vì sao danh sách tài sản cần có chủ sở hữu và thời điểm xác minh gần nhất?

Nếu trả lời được, bạn đã nắm được điểm cốt lõi: bề mặt tấn công là phạm vi tương tác thực tế của hệ thống, được hình thành bởi tài sản, giao diện, danh tính, luồng dữ liệu và ranh giới tin cậy. Việc quản lý hiệu quả bắt đầu bằng kiểm kê có thể xác minh, tiếp tục bằng đánh giá đường tiếp cận và ưu tiên theo tác động, rồi duy trì bằng gia cố và theo dõi thay đổi liên tục.
