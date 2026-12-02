# Ranh giới tin cậy giữa mạng công khai và quản trị

Keycloak cần tiếp nhận đăng nhập từ người dùng và ứng dụng, nhưng các chức năng quản trị danh tính không cần có cùng phạm vi tiếp cận mạng. Ranh giới tin cậy xác định ai được kết nối đến chức năng nào, qua thành phần nào và với bằng chứng nào. Thiết kế ranh giới đúng giúp giới hạn hậu quả khi một thiết bị công khai, một ứng dụng hoặc một tài khoản bị xâm nhập.

Một triển khai an toàn phải kết hợp kiểm soát mạng với xác thực và phân quyền trong Keycloak. Mạng riêng không làm tài khoản quản trị tự trở nên đáng tin cậy; ngược lại, có màn hình đăng nhập quản trị không có nghĩa nên công khai mọi endpoint quản trị ra Internet.

Bài học tập trung vào kiến trúc và vận hành dùng chung cho các loại ứng dụng, không phụ thuộc ngôn ngữ hay framework của hệ thống tích hợp.

## 1. Ranh giới tin cậy là gì?

Ranh giới tin cậy là nơi một yêu cầu chuyển giữa hai vùng có giả định an toàn khác nhau. Ví dụ, request từ trình duyệt trên Internet đi vào reverse proxy của tổ chức đã đi qua một ranh giới. Từ reverse proxy vào tiến trình Keycloak là một ranh giới khác, vì Keycloak có thể tin một số thông tin do proxy cung cấp.

Trong một hệ thống quản lý danh tính, cần xét ít nhất các vùng sau:

| Vùng | Chủ thể điển hình | Dữ liệu hoặc chức năng cần bảo vệ |
| --- | --- | --- |
| Mạng công khai | Trình duyệt, ứng dụng di động, client bên ngoài | Đăng nhập, giao thức OIDC/SAML, token endpoint |
| Vùng quản trị | Quản trị viên, công cụ vận hành được cho phép | Admin Console, Admin REST API, quản trị realm |
| Vùng dịch vụ | Keycloak node, proxy, API và các tích hợp được xác định | Lưu lượng giữa thành phần, xác thực client |
| Vùng dữ liệu và cụm | Database, liên lạc cache/cluster, kho secret | Danh tính, trạng thái phiên, khóa và cấu hình |
| Vùng quan sát hệ thống | Hệ thống giám sát, bộ cân bằng tải, người vận hành | Health, readiness, metrics và nhật ký |

Đây là các vùng logic. Chúng có thể được hiện thực bằng mạng, ingress, chính sách kết nối và định danh workload khác nhau. Không bắt buộc mỗi vùng phải là một mạng vật lý riêng, nhưng cần chỉ ra cơ chế nào thực thi sự phân tách.

## 2. Phân biệt mặt công khai với mặt quản trị

### 2.1. Các chức năng thường cần tiếp cận công khai

Tùy kiến trúc, người dùng và ứng dụng có thể cần truy cập:

- Endpoint đăng nhập, đăng xuất và cấp token của realm.
- OIDC discovery, khóa công khai và các endpoint giao thức cần thiết.
- Endpoint SAML nếu có client SAML.
- Callback cho liên kết identity provider và các luồng xác thực tương ứng.
- Tài nguyên giao diện đăng nhập như trang, stylesheet và script.
- Chức năng tài khoản người dùng nếu tổ chức cho phép người dùng tự quản lý tài khoản.

Các endpoint này vẫn phải xác thực hoặc kiểm tra yêu cầu theo chức năng. “Công khai” ở đây nghĩa là có thể tiếp cận từ phạm vi mạng cần phục vụ, không có nghĩa người gọi được bỏ qua kiểm tra giao thức và chính sách.

Token endpoint thường cần ứng dụng truy cập và không phải là endpoint quản trị chỉ vì nó cấp token. Ngược lại, một access token có quyền quản trị có thể được sử dụng với Admin REST API. Vì vậy, phân vùng mạng phải phối hợp với kiểm soát danh tính và quyền của token.

### 2.2. Các chức năng quản trị cần hạn chế

Admin Console và Admin REST API có thể tạo, sửa hoặc xóa người dùng, client, role, luồng xác thực và cấu hình realm. Với quyền đủ cao, một thay đổi có thể tác động trực tiếp đến mức an toàn của mọi ứng dụng tin realm đó.

Các đường dẫn quản trị thường liên quan đến không gian `/admin/`, nhưng chính sách thực tế phải dựa trên phiên bản, context path và cấu hình đang triển khai. Không dùng một chuỗi ví dụ trong bài học làm danh sách đầy đủ cho mọi môi trường.

Hai sai lầm phổ biến là:

- Chỉ chặn trang giao diện quản trị nhưng vẫn cho phép gọi Admin REST API trực tiếp.
- Chặn một hostname quản trị nhưng để cùng endpoint xuất hiện qua hostname công khai hoặc địa chỉ backend.

Mục tiêu là hạn chế khả năng tiếp cận chức năng quản trị qua mọi đường vào, không chỉ làm cho đường dẫn khó tìm hơn.

## 3. Topology tham khảo

```mermaid
flowchart TB
    Internet[Người dùng và ứng dụng trên Internet]
    Admin[Quản trị viên / Tự động hóa quản trị]
    Access[Cổng truy cập quản trị: VPN hoặc cơ chế truy cập có kiểm soát]
    Public[Ingress công khai: id.example.com]
    Private[Ingress quản trị: id-admin.internal.example.com]
    KC[Keycloak nodes]
    Data[(Database và kho dữ liệu)]
    Monitor[Giám sát nội bộ]
    Management[Health / Metrics phù hợp cấu hình]
    Internet -->|HTTPS và các route được phép| Public
    Admin -->|Xác thực truy cập| Access
    Access -->|HTTPS| Private
    Public -->|Chỉ lưu lượng được phép| KC
    Private -->|Lưu lượng quản trị đã kiểm soát| KC
    KC --> Data
    Monitor --> Management
    Management --- KC
```

Ở topology này, hai ingress có thể chuyển tiếp vào cùng cụm Keycloak. Sự phân tách được thực thi bởi chính sách của ingress và mạng backend. Việc có hai tên miền không tự tạo ra hai vùng an toàn nếu cả hai đều cho phép mọi route từ Internet.

Các thuộc tính cần kiểm chứng:

1. Ingress công khai phục vụ các luồng đăng nhập được yêu cầu nhưng từ chối route quản trị.
2. Ingress quản trị chỉ có thể tiếp cận qua cơ chế truy cập đã được cho phép.
3. Không thể gọi trực tiếp backend để bỏ qua cả hai ingress.
4. Database, giao tiếp cluster và endpoint quan sát không được công khai theo các route thông thường.
5. Keycloak vẫn xác thực và phân quyền quản trị ở tầng ứng dụng sau khi request đã qua cổng mạng.

Có thể chọn mô hình khác, chẳng hạn một tầng proxy dùng chính sách theo đường dẫn hoặc một lớp truy cập quản trị theo danh tính. Dù chọn cách nào, kết quả phải được kiểm chứng từ các vùng mạng thực tế.

## 4. Hostname quản trị không phải tường lửa

Cấu hình một URL quản trị riêng giúp Keycloak tạo URL giao diện và định tuyến quản trị phù hợp. Tuy nhiên, URL được công bố và khả năng endpoint thực sự nhận request là hai vấn đề khác nhau.

Không được giả định rằng đặt hostname quản trị sẽ tự làm các endpoint quản trị ngừng hoạt động qua hostname công khai. Cần áp dụng hạn chế tại reverse proxy, load balancer, firewall hoặc chính sách mạng phù hợp, rồi thử truy cập thực tế.

Ví dụ, nếu cả hai request sau cùng được proxy chuyển tới chức năng quản trị, ranh giới chưa đạt mục tiêu:

```text
https://id-admin.internal.example.com/admin/...
https://id.example.com/admin/...
```

Tương tự, đổi DNS để người dùng không dễ tìm ra tên quản trị không ngăn được người biết địa chỉ IP gửi request đúng `Host`. DNS nội bộ là thành phần hỗ trợ định tuyến, không phải bằng chứng xác thực người gọi.

### 4.1. Context path và chuẩn hóa URL

Giả sử Keycloak được đặt dưới context path `/identity`. Một rule chỉ chặn `/admin/` ở gốc có thể không chặn đường dẫn thực tế `/identity/admin/`.

Proxy và ứng dụng cũng có thể xử lý khác nhau với dấu gạch chéo lặp, URL encoding hoặc các dạng đường dẫn bất thường. Không cần tự viết bộ phân tích URL riêng nếu sản phẩm proxy đã cung cấp cơ chế phù hợp, nhưng phải kiểm tra rule trên cách proxy chuẩn hóa và chuyển tiếp request.

Chính sách nên được kiểm thử cả đường đi được phép lẫn đường đi phải bị từ chối. Chặn quá rộng có thể làm hỏng đăng nhập, callback hoặc tài nguyên giao diện; chặn quá hẹp có thể để lộ chức năng quản trị.

## 5. Thiết kế ma trận truy cập

Một ma trận truy cập giúp chuyển sơ đồ kiến trúc thành chính sách có thể kiểm chứng.

| Nguồn | Đích | Quyền kết nối dự kiến | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| Internet | Ingress đăng nhập công khai | Chỉ chức năng công khai cần dùng | HTTPS, giới hạn tải, xác thực giao thức |
| Internet | Admin Console / Admin REST API | Từ chối | Chặn tại biên và không có đường backend vòng |
| Thiết bị quản trị được cho phép | Ingress quản trị | Cho phép qua cổng truy cập quản trị | MFA, điều kiện thiết bị, phân quyền Keycloak |
| Công cụ quản trị tự động | Endpoint quản trị cần thiết | Cho phép từ định danh và phạm vi mạng xác định | Credential riêng, quyền tối thiểu, truy vết |
| Public ingress | Keycloak HTTP listener phù hợp | Cho phép | Nguồn kết nối được giới hạn, header proxy được kiểm soát |
| Máy bất kỳ trong mạng nội bộ | Backend Keycloak | Từ chối mặc định ngoài các nguồn cần thiết | Chính sách mạng và định danh workload |
| Keycloak nodes | Database | Cho phép theo cấu hình triển khai | Xác thực DB, bảo vệ đường truyền và secret |
| Các node trong cụm | Giao tiếp cluster | Chỉ các thành viên được phép | Phân đoạn mạng, cơ chế bảo vệ cụm được hỗ trợ |
| Hệ thống giám sát | Endpoint quan sát | Cho phép theo nhu cầu | Hạn chế nguồn và thông tin công bố |
| Internet | Database, cluster, health, metrics nội bộ | Từ chối | Không xuất bản cổng hoặc route công khai |

Ma trận này là yêu cầu kiến trúc, không phải cấu hình cú pháp cho một sản phẩm mạng cụ thể. Việc hiện thực phụ thuộc môi trường triển khai và tính năng được hỗ trợ.

## 6. Reverse proxy là một phần của chuỗi tin cậy

Khi đặt Keycloak sau proxy, backend có thể cần biết scheme, hostname hoặc địa chỉ nguồn ban đầu. Thông tin này thường đến từ cấu hình hostname và các header chuyển tiếp mà triển khai đã chọn hỗ trợ.

Nếu Keycloak tin header do người gọi tùy ý cung cấp, kẻ tấn công có thể tác động đến cách hệ thống hiểu request. Hậu quả có thể liên quan đến URL được tạo, kiểm tra nguồn, cookie, log hoặc chính sách dựa trên địa chỉ IP.

### 6.1. Nguyên tắc xử lý header chuyển tiếp

- Chỉ tin thông tin chuyển tiếp từ proxy thuộc chuỗi tin cậy.
- Proxy ở biên cần xóa, ghi đè hoặc xây dựng lại các header liên quan theo chính sách; không chuyển nguyên giá trị không đáng tin từ Internet.
- Cấu hình Keycloak phải phù hợp với loại header thực sự được proxy sử dụng.
- Không cho phép client kết nối thẳng backend rồi tự đóng vai proxy.
- Khi có nhiều proxy, thống nhất proxy nào thêm thông tin nào và cách xác định địa chỉ người gọi ban đầu.

Các header như `Forwarded` hoặc `X-Forwarded-*` không phải bằng chứng an toàn tự thân. Độ tin cậy đến từ việc ai có quyền gửi chúng vào backend và backend được cấu hình hiểu chúng thế nào.

### 6.2. HTTPS kết thúc ở đâu?

Có thể kết thúc TLS tại reverse proxy rồi tiếp tục tới Keycloak bằng một kết nối được bảo vệ theo chính sách nội bộ. Cũng có thể mã hóa lại chặng proxy đến backend.

Điều cần làm rõ là ranh giới nào có nguy cơ nghe lén hoặc giả mạo và biện pháp nào bảo vệ chặng đó. Không dùng nhãn “mạng nội bộ” để mặc định mọi workload đều đáng tin. Khi dùng TLS tới backend, phải xác minh chứng chỉ và tên đích phù hợp thay vì tắt xác minh để bỏ qua lỗi cấu hình.

Đồng thời, cấu hình hostname và scheme công khai cần nhất quán để issuer, redirect URI và cookie không trỏ về địa chỉ backend hoặc giao thức ngoài dự kiến.

## 7. Đóng các đường truy cập vòng

Một chính sách tại ingress sẽ không có tác dụng nếu người gọi có thể đi vòng qua nó. Các đường thường bị bỏ sót gồm:

- Cổng backend được công khai trực tiếp trên máy chủ.
- Một load balancer cũ vẫn trỏ đến cùng cụm.
- Địa chỉ dịch vụ hoặc cổng node có thể tiếp cận từ vùng mạng rộng hơn dự kiến.
- Hostname phụ, route mặc định hoặc wildcard ingress chuyển mọi đường dẫn đến Keycloak.
- IPv6 có chính sách khác với IPv4.
- Môi trường thử nghiệm hoặc cụm dự phòng dùng cùng dữ liệu nhạy cảm nhưng có biên bảo vệ yếu hơn.
- Công cụ chuyển tiếp cổng hoặc tài khoản vận hành có thể mở đường truy cập ngoài quy trình đã kiểm soát.

Không kiểm tra duy nhất URL “chuẩn” trong tài liệu triển khai. Cần kiểm kê các địa chỉ, cổng và route thực sự dẫn vào dịch vụ.

Một bài kiểm tra có giá trị là xuất phát từ một máy chỉ có quyền như người dùng Internet, sau đó thử các đường vào đã biết. Một bài kiểm tra khác xuất phát từ workload nội bộ thông thường để xác nhận nó không tự có quyền truy cập backend hoặc quản trị.

## 8. Bảo vệ danh tính quản trị

Tách mạng làm giảm người có thể tiếp cận endpoint. Xác thực và phân quyền quản trị quyết định người đã tiếp cận được có thể làm gì.

### 8.1. Tài khoản và quyền

Dùng tài khoản quản trị có người sở hữu rõ ràng và quyền phù hợp với trách nhiệm. Không dùng một tài khoản quản trị toàn cục chung cho mọi người hoặc mọi tác vụ tự động.

Các quyền quản trị trong phạm vi realm cần được thiết kế theo nhu cầu. Quản trị danh tính của một ứng dụng không mặc nhiên cần quyền quản trị toàn bộ nền tảng. Các quyền ở phạm vi `master` và quyền có ảnh hưởng nhiều realm cần được bảo vệ đặc biệt theo mô hình triển khai.

Tài khoản quản trị riêng giúp giới hạn việc quyền cao xuất hiện trong các phiên sử dụng thông thường. MFA cho quản trị là một lớp quan trọng; khi điều kiện hỗ trợ, ưu tiên phương thức có khả năng chống giả mạo trang đăng nhập phù hợp với tổ chức.

### 8.2. Thiết bị và phiên quản trị

Nếu tổ chức có cơ chế quản lý thiết bị, cổng truy cập quản trị có thể yêu cầu thiết bị đạt điều kiện an toàn. Quyền truy cập mạng quản trị cũng cần được thu hồi khi nhân sự thay đổi vai trò.

Thời hạn phiên, yêu cầu xác thực lại và cách kết thúc phiên cần cân bằng giữa vận hành và rủi ro. Việc cho phép một phiên quản trị tồn tại lâu trên thiết bị không được quản lý có thể làm suy yếu lợi ích của cổng truy cập riêng.

Một proxy xác thực bên ngoài cũng cần tương thích với redirect, callback và công cụ quản trị. Không đặt thêm lớp chặn rồi mặc định mọi API automation sẽ tiếp tục hoạt động; phải kiểm chứng luồng người dùng và luồng máy riêng.

### 8.3. Quản trị tự động

Công cụ tạo người dùng hoặc cập nhật cấu hình nên có danh tính riêng, quyền tối thiểu và secret được quản lý. Không nhúng credential quản trị vào ứng dụng công khai hoặc mã chạy trong trình duyệt.

Nếu dùng access token quản trị, bảo vệ token như credential có quyền cao. Endpoint quản trị ở mạng riêng không làm token bị đánh cắp trở nên vô hại: kẻ tấn công có thể tìm cách dùng nó từ một workload đã bị xâm nhập trong vùng được phép.

Phải xét cả nơi lấy token và nơi sử dụng token. Chặn Admin REST API từ Internet không tự ngăn một người có credential quản trị tương tác với các endpoint xác thực công khai nếu luồng và chính sách vẫn cho phép.

## 9. Tách mặt quan sát hệ thống và giao tiếp nội bộ

Health, readiness và metrics phục vụ mục đích vận hành. Chúng có thể làm lộ trạng thái triển khai, mẫu tải hoặc thông tin phụ thuộc. Phạm vi công bố nên được giới hạn theo người cần dùng.

Tùy phiên bản và cấu hình, Keycloak có thể phục vụ các endpoint quan sát qua interface hoặc cổng quản lý riêng. Phải xác nhận cấu hình thực tế, không mặc định cổng ứng dụng công khai và cổng quan sát luôn tách biệt hoặc luôn có cùng cơ chế bảo vệ.

Các nguyên tắc thực tế:

- Load balancer chỉ cần tiếp cận endpoint kiểm tra phù hợp, không cần được trao quyền quản trị danh tính.
- Hệ thống giám sát chỉ được tiếp cận nguồn metrics cần thiết.
- Endpoint quan sát không nên được xuất bản ra Internet chỉ để tiện kiểm tra từ máy cá nhân.
- Giao tiếp cluster và database cần chính sách riêng, không gộp vào rule “nội bộ được phép tất cả”.

Nếu cần một trang trạng thái công khai, nên công bố thông tin đã được chọn lọc qua cơ chế phù hợp thay vì chuyển nguyên endpoint vận hành ra biên.

## 10. Tình huống: đã có VPN nhưng Admin API vẫn công khai

Một doanh nghiệp đặt Admin Console tại `id-admin.internal.example.com` và yêu cầu quản trị viên vào VPN. Trang đăng nhập ứng dụng vẫn ở `id.example.com`. Cả hai ingress trỏ tới cùng Keycloak.

Nhóm triển khai kết luận quản trị đã được bảo vệ vì tên miền nội bộ không truy cập được từ Internet. Tuy nhiên, ingress công khai vẫn chuyển tiếp mọi đường dẫn đến Keycloak. Một request tới `/admin/realms/...` qua tên miền công khai vẫn đến được Admin REST API.

### 10.1. Vấn đề thực sự

Ranh giới đang được áp dụng cho một tên miền, còn chức năng quản trị có thêm một đường vào khác. Việc API vẫn yêu cầu token quản trị là cần thiết, nhưng mục tiêu hạn chế tiếp cận mạng chưa đạt.

### 10.2. Cách điều chỉnh

1. Xác định tập route công khai cần phục vụ cho các giao thức và tính năng đang dùng.
2. Thực thi chính sách từ chối quản trị trên ingress công khai, bao gồm giao diện và REST API.
3. Đảm bảo ingress quản trị chỉ tiếp nhận từ cổng truy cập được cho phép.
4. Giới hạn kết nối backend để chỉ các nguồn hợp lệ có thể chuyển tiếp request.
5. Kiểm tra lại public hostname, admin hostname, IP trực tiếp và các route phụ.
6. Kiểm chứng lại đăng nhập, logout, broker callback, tài nguyên giao diện và các tích hợp tự động.

Không cần đổi quyền ứng dụng để sửa lỗi định tuyến này, nhưng vẫn phải giữ đầy đủ xác thực và phân quyền quản trị. Hai lớp giải quyết các phần khác nhau của vấn đề.

## 11. Kiểm chứng ranh giới sau triển khai

Kiểm tra từ nhiều vị trí mạng là cách xác nhận sơ đồ đã trở thành hành vi thực tế.

| Phép kiểm tra | Kết quả mong đợi |
| --- | --- |
| Người dùng Internet mở luồng OIDC đã đăng ký | Hoàn tất đăng nhập theo chính sách |
| Người dùng Internet gọi route Admin Console qua public hostname | Bị chặn bởi chính sách biên |
| Người dùng Internet gọi Admin REST API trực tiếp | Không tiếp cận được chức năng quản trị qua biên công khai |
| Người dùng Internet gửi `Host` của tên quản trị đến IP công khai | Không vượt được chính sách truy cập |
| Client tự gửi header chuyển tiếp giả mạo | Không thay đổi được các thuộc tính đáng tin ngoài chính sách |
| Máy ngoài vùng được phép kết nối IP và cổng backend | Bị từ chối |
| Quản trị viên vào đúng cổng truy cập nhưng không có quyền Keycloak | Không được thực hiện thao tác quản trị |
| Quản trị viên có quyền cần thiết và MFA phù hợp | Thực hiện được đúng thao tác được cấp |
| Công cụ tự động có quyền quản trị hẹp | Làm được tác vụ cần thiết và bị chặn tác vụ ngoài quyền |
| Máy Internet truy cập health, metrics, database hoặc cổng cluster | Bị từ chối |
| Workload nội bộ không liên quan truy cập giao tiếp cụm | Bị từ chối |
| Triển khai mới hoặc scale thêm node | Các node mới kế thừa đúng ranh giới và không mở thêm đường vòng |

Các dạng URL bất thường và phương thức HTTP khác cũng cần được xét khi xác nhận rule proxy. Mục tiêu không phải liệt kê vô hạn biến thể mà là bảo đảm chính sách sử dụng cơ chế định tuyến và chuẩn hóa đáng tin cậy.

Đối với quản trị từ mạng công khai, cần phân biệt lỗi do Keycloak trả về với việc bị chặn ở biên. Một phản hồi `401` từ Admin REST API có thể cho biết request đã đến được chức năng quản trị; đó chưa phải bằng chứng mục tiêu cô lập mạng đã đạt.

## 12. Theo dõi và duy trì ranh giới

Ranh giới có thể bị thay đổi khi thêm hostname, nâng cấp ingress, bật tính năng hoặc triển khai môi trường mới. Cần lưu chính sách cùng cấu hình triển khai và xác nhận lại khi có thay đổi liên quan.

Các dấu hiệu nên theo dõi gồm:

- Yêu cầu tới đường dẫn quản trị trên ingress công khai.
- Nỗ lực truy cập backend từ nguồn không nằm trong chính sách.
- Thay đổi bất thường của hostname, redirect, cấu hình proxy hoặc route.
- Đăng nhập quản trị từ vị trí, thiết bị hoặc thời điểm khác thường.
- Thay đổi quyền quản trị, client có đặc quyền và authentication flow.
- Credential tự động hóa mới được tạo hoặc sử dụng ngoài phạm vi dự kiến.

Log tại proxy và log sự kiện quản trị nên có khả năng liên kết bằng thời gian, chủ thể và mã truy vết phù hợp. Không đưa mật khẩu, mã OTP, authorization code hoặc token đầy đủ vào log để phục vụ điều tra.

Cần có cơ chế truy cập khẩn cấp được bảo vệ và kiểm tra định kỳ. Nếu cổng truy cập quản trị gặp lỗi, không nên phản ứng bằng cách mở toàn bộ Admin API ra Internet rồi quên đóng lại. Phương án khẩn cấp phải có phạm vi, người chịu trách nhiệm và cách thu hồi rõ ràng.

## 13. Các câu hỏi chốt thiết kế

Một thiết kế ranh giới có thể giải thích được bằng các câu trả lời cụ thể:

- Những endpoint nào phải phục vụ người dùng và ứng dụng từ Internet?
- Tất cả đường vào chức năng quản trị đã được hạn chế ở đâu?
- Nếu biết IP backend, người gọi có vượt qua ingress được không?
- Ai được phép cung cấp header chuyển tiếp mà Keycloak tin cậy?
- Quyền truy cập mạng quản trị và quyền quản trị trong Keycloak được thu hồi thế nào?
- Công cụ tự động đang giữ credential nào và có thể tác động đến những realm nào?
- Health, metrics, database và giao tiếp cluster có đang ở đúng vùng được phép không?
- Bằng chứng kiểm thử nào xác nhận những giới hạn này sau lần triển khai gần nhất?

Các câu trả lời giúp biến việc “tách mạng quản trị” thành một hệ thống kiểm soát có thể vận hành: công khai đúng chức năng đăng nhập cần thiết, chỉ cho phép quản trị qua đường được kiểm soát, bảo vệ giao tiếp backend và duy trì xác thực cùng phân quyền ở mọi lớp liên quan.