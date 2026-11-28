# Attack surface và attack vector

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích được bề mặt tấn công (*attack surface*) và vector tấn công (*attack vector*), phân biệt chúng với điểm yếu và đường tấn công, đồng thời phác họa những điểm phơi lộ quan trọng của một hệ thống gồm ứng dụng, API, danh tính, mạng, hạ tầng cloud và chuỗi cung ứng phần mềm. Bạn cũng sẽ biết cách dùng bản đồ tài sản, điểm vào, luồng dữ liệu và ranh giới tin cậy để ưu tiên giảm rủi ro.

## 1. Bề mặt tấn công là gì?

**Bề mặt tấn công** là tập hợp những điểm mà qua đó một tác nhân có thể tương tác với hệ thống và có khả năng làm ảnh hưởng đến tính bảo mật của hệ thống. Các điểm này có thể cho phép gửi dữ liệu, gọi chức năng, đăng nhập, thay đổi cấu hình, triển khai mã hoặc truy cập tài nguyên. Chúng có thể được tiếp cận từ Internet, từ mạng nội bộ, từ đối tác, từ một tài khoản người dùng hoặc thông qua thành phần trong chuỗi cung ứng.

Bề mặt tấn công không chỉ là danh sách máy chủ hay cổng mạng đang mở. Nó bao gồm cả:

- **Tài sản có thể tiếp cận:** website, API, máy chủ, container, workload cloud, cơ sở dữ liệu, kho lưu trữ, thiết bị mạng và dịch vụ quản trị.
- **Danh tính và quyền:** tài khoản người dùng, tài khoản quản trị, service account, workload identity, khóa API, token, quyền liên kết giữa các tài khoản cloud.
- **Giao diện và điểm vào:** biểu mẫu, endpoint, webhook, cổng VPN, giao diện quản trị, luồng OAuth, kênh hỗ trợ và giao diện của pipeline triển khai.
- **Luồng dữ liệu và tích hợp:** dữ liệu đi vào, đi ra, được xử lý hoặc truyền giữa các dịch vụ; kết nối đến nhà cung cấp và hệ thống bên thứ ba.
- **Ranh giới tin cậy:** nơi dữ liệu, danh tính hoặc quyền đi qua một miền có mức tin cậy khác, chẳng hạn từ Internet vào mạng riêng, từ tenant này sang tenant khác hoặc từ pipeline build sang môi trường production.

Một hệ thống có thể có ít máy chủ nhưng vẫn có bề mặt tấn công lớn nếu nhiều API được công khai, nhiều danh tính có quyền rộng, nhiều tích hợp bên ngoài và nhiều đường triển khai có thể thay đổi production. Ngược lại, một dịch vụ có nhiều thành phần vẫn có thể giảm mức phơi lộ nếu các điểm vào được giới hạn, quyền được thu hẹp và các miền được phân tách tốt.

Vì vậy, khi đánh giá bề mặt tấn công, câu hỏi hữu ích không chỉ là “Có bao nhiêu điểm?” mà còn là “Ai có thể tiếp cận từng điểm, điểm đó cho phép làm gì, nó kết nối đến tài sản nào và hậu quả sẽ ra sao nếu bị lạm dụng?”.

## 2. Vector tấn công là gì?

**Vector tấn công** là cách thức hoặc phương tiện mà tác nhân sử dụng để tiếp cận, khai thác điểm yếu hoặc đạt được quyền truy cập trái phép. Vector mô tả con đường hay kỹ thuật được dùng trong một tình huống tấn công cụ thể.

Một số ví dụ:

- **Lừa đảo và đánh cắp thông tin xác thực:** dụ người dùng nhập mật khẩu hoặc phê duyệt đăng nhập, sau đó sử dụng tài khoản bị chiếm đoạt.
- **Credential stuffing:** thử thông tin đăng nhập bị lộ từ dịch vụ khác trên một cổng đăng nhập không có biện pháp hạn chế phù hợp.
- **Injection:** gửi dữ liệu được tạo có chủ đích đến một endpoint để làm sai lệch câu truy vấn hoặc lệnh mà ứng dụng thực thi.
- **SSRF:** khiến một dịch vụ phía máy chủ gửi yêu cầu đến đích mà người dùng thông thường không thể truy cập, có thể bao gồm dịch vụ nội bộ hoặc metadata của cloud.
- **Lạm dụng API hoặc token:** sử dụng token bị lộ, scope quá rộng hoặc kiểm tra quyền không đầy đủ để gọi chức năng hay đọc dữ liệu ngoài phạm vi được phép.
- **Khai thác chuỗi cung ứng:** đưa thành phần độc hại vào dependency, image, artifact hoặc quy trình build/deploy mà hệ thống tin cậy.
- **Di chuyển ngang:** sau khi có được một foothold, tận dụng kết nối và quyền giữa các máy hoặc dịch vụ để tiến đến tài sản quan trọng hơn.

Một vector có thể đi qua nhiều điểm thuộc bề mặt tấn công. Ngược lại, cùng một điểm vào có thể bị khai thác bằng nhiều vector khác nhau. Ví dụ, một API đăng nhập có thể bị nhắm đến bằng credential stuffing, lạm dụng quy trình khôi phục tài khoản hoặc khai thác lỗi xác thực. Vì thế, kiểm kê bề mặt tấn công và phân tích vector tấn công là hai hoạt động liên quan nhưng trả lời hai câu hỏi khác nhau.

## 3. Phân biệt các khái niệm liên quan

Các thuật ngữ dưới đây thường xuất hiện cùng nhau trong threat modeling và đánh giá bảo mật:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tài sản (*asset*) | Thành phần hoặc dữ liệu cần bảo vệ | API thanh toán, cơ sở dữ liệu khách hàng, tài khoản cloud |
| Bề mặt tấn công (*attack surface*) | Tập hợp điểm có thể bị tiếp cận hoặc bị tác động | Endpoint API công khai, cổng quản trị, role của workload, pipeline CI/CD |
| Điểm vào (*entry point*) | Một điểm cụ thể cho phép tương tác với hệ thống | Endpoint `/login`, webhook nhận sự kiện, cổng VPN |
| Điểm yếu (*weakness/vulnerability*) | Lỗi thiết kế, triển khai hoặc cấu hình có thể bị khai thác | Thiếu kiểm tra quyền theo đối tượng, thư viện lỗi thời, bucket công khai ngoài ý muốn |
| Vector tấn công (*attack vector*) | Cách thức được dùng để khai thác hoặc xâm nhập | Token theft, injection, phishing, dependency compromise |
| Đường tấn công (*attack path*) | Chuỗi bước nối từ điểm khởi đầu đến mục tiêu | Chiếm tài khoản → lấy token → gọi API nội bộ → truy cập dữ liệu |
| Mối đe dọa (*threat*) | Tác nhân hoặc tình huống có khả năng gây hại | Kẻ tấn công bên ngoài, tài khoản nội bộ bị chiếm, nhà cung cấp bị xâm nhập |

Có thể hình dung quan hệ giữa chúng như sau: tài sản cần bảo vệ có các điểm tiếp cận; tập hợp những điểm này tạo nên bề mặt tấn công. Một điểm có thể tồn tại điểm yếu. Tác nhân chọn vector để khai thác điểm yếu và kết hợp nhiều bước thành một đường tấn công nhằm đạt mục tiêu.

```mermaid
flowchart LR
    A[Asset cần bảo vệ] --> B[Attack surface]
    B --> C[Entry point]
    C --> D[Weakness]
    D --> E[Attack vector]
    E --> F[Attack path]
    F --> G[Impact]
    H[Controls: xác thực, phân quyền, phân đoạn, giám sát] -. giảm khả năng hoặc tác động .-> C
    H -.-> D
    H -.-> F
```

Sơ đồ này là cách diễn giải đơn giản. Trong thực tế, một tài sản có nhiều điểm vào, một vector có thể tận dụng nhiều điểm yếu và một đường tấn công có thể rẽ nhánh hoặc kết hợp nhiều danh tính, dịch vụ và miền tin cậy.

## 4. Những miền thường tạo nên bề mặt tấn công

### 4.1. Ứng dụng và giao diện người dùng

Bề mặt tấn công của ứng dụng gồm trang web, ứng dụng di động, biểu mẫu, chức năng tải tệp, luồng đăng nhập, chức năng quản trị và các giao thức kết nối như WebSocket. Cần kiểm kê cả chức năng ít được sử dụng, endpoint cũ, môi trường thử nghiệm còn truy cập được và giao diện chỉ được ẩn trên giao diện người dùng.

Các câu hỏi cần đặt ra:

- Người dùng chưa đăng nhập có thể gọi những chức năng nào?
- Có kiểm tra quyền ở phía máy chủ cho từng thao tác và từng đối tượng dữ liệu không?
- Dữ liệu tải lên có giới hạn loại, kích thước và được xử lý trong môi trường phù hợp không?
- Chức năng debug, admin hoặc thử nghiệm có bị công khai ngoài dự kiến không?
- Dữ liệu đầu vào có được xác thực theo ngữ cảnh và đầu ra có được mã hóa phù hợp không?

### 4.2. API và tích hợp

API mở rộng khả năng kết nối giữa ứng dụng, đối tác và dịch vụ nội bộ. Mỗi API cần được xem xét theo endpoint, HTTP method, phiên bản, cơ chế xác thực, scope, giới hạn lưu lượng và loại dữ liệu được trả về. Không nên coi API là an toàn chỉ vì nó không có giao diện trình duyệt.

Các điểm thường bị bỏ sót gồm API phiên bản cũ, endpoint nội bộ bị công khai qua gateway, webhook không xác minh chữ ký, khóa API nằm trong mã nguồn, OAuth redirect URI quá rộng và quyền truy cập không được giới hạn theo tenant hoặc đối tượng. Cần ghi rõ bên gọi, bên nhận, dữ liệu truyền đi và cách thu hồi credential khi tích hợp kết thúc.

### 4.3. Danh tính và quyền truy cập

Danh tính là một phần quan trọng của bề mặt tấn công vì một thông tin xác thực hợp lệ có thể mở ra nhiều tài nguyên. Phạm vi kiểm kê nên bao gồm tài khoản người dùng, tài khoản đặc quyền, tài khoản dịch vụ, workload identity, khóa truy cập, token phiên, tài khoản nhà cung cấp và quan hệ liên kết danh tính.

Rủi ro tăng khi tài khoản không có chủ sở hữu rõ ràng, quyền tồn tại lâu hơn nhu cầu, token có thời hạn dài, quyền quản trị được cấp rộng hoặc xác thực đa yếu tố không được áp dụng cho luồng nhạy cảm. Khi đánh giá, hãy xem cả cách cấp quyền, cách sử dụng, cách xoay vòng và cách thu hồi danh tính.

### 4.4. Hạ tầng cloud và nền tảng chạy ứng dụng

Trong cloud, bề mặt tấn công bao gồm tài nguyên công khai, bảng điều khiển quản trị, cấu hình mạng, object storage, cơ sở dữ liệu, máy ảo, container, Kubernetes, serverless function, secret store và các dịch vụ metadata. Một cấu hình sai có thể làm lộ dữ liệu hoặc tạo đường đi từ workload ít quan trọng đến tài nguyên có quyền cao.

Nên rà soát quyền truy cập công khai, security group, firewall rule, IAM policy, service account, quyền giữa các tài khoản hoặc project, cấu hình lưu trữ, secret được gắn vào workload và khả năng truy cập control plane. Với container và Kubernetes, cần xét cả API server, registry, image, admission policy, service account và kết nối giữa các namespace.

### 4.5. Mạng và kết nối giữa các miền

Bề mặt mạng gồm DNS, địa chỉ và dịch vụ hướng Internet, cổng quản trị, VPN, kết nối site-to-site, peering, ingress/egress, service mesh và lưu lượng east-west giữa các workload. Một dịch vụ không công khai Internet vẫn có thể bị tiếp cận từ mạng nội bộ hoặc từ workload đã bị xâm nhập.

Phân tích mạng cần làm rõ nguồn nào có thể kết nối đến đích nào, qua giao thức và cổng nào, có kiểm tra danh tính ở cấp dịch vụ hay chỉ dựa vào vị trí mạng, và một điểm bị chiếm có thể di chuyển đến đâu. Phân đoạn mạng giúp giới hạn đường đi, nhưng phải được kết hợp với xác thực và phân quyền ở từng dịch vụ.

### 4.6. Chuỗi cung ứng phần mềm

Chuỗi cung ứng bao gồm kho mã nguồn, tài khoản nhà phát triển, hệ thống quản lý dependency, registry, quy trình build, artifact, hệ thống ký mã, pipeline CI/CD và nhà cung cấp phần mềm. Một pipeline có quyền triển khai production là một điểm có tác động lớn, kể cả khi bản thân nó không phục vụ người dùng cuối.

Hãy xác định ai có thể sửa mã hoặc cấu hình pipeline, dependency được lấy từ đâu, artifact có được kiểm tra nguồn gốc và tính toàn vẹn không, secret có bị lộ trong log hay biến môi trường không, và quyền deploy có được giới hạn theo repository, môi trường và người phê duyệt không. Kiểm kê SBOM, khóa phiên bản dependency, xác minh chữ ký và bảo vệ nhánh phát hành giúp giảm rủi ro từ miền này.

## 5. Dùng luồng dữ liệu và ranh giới tin cậy để tìm điểm phơi lộ

Danh sách tài sản đơn thuần chưa cho biết dữ liệu đi qua hệ thống như thế nào. Hãy vẽ luồng dữ liệu từ nguồn đến đích, đánh dấu nơi dữ liệu được nhận, xác thực, biến đổi, lưu trữ, chia sẻ và xóa. Với mỗi luồng, ghi nhận:

1. **Nguồn và đích:** người dùng, đối tác, thiết bị, dịch vụ hoặc kho dữ liệu nào gửi và nhận thông tin?
2. **Loại dữ liệu:** dữ liệu công khai, dữ liệu nội bộ, dữ liệu cá nhân, bí mật kinh doanh hay thông tin xác thực?
3. **Giao thức và cơ chế bảo vệ:** dữ liệu đi qua kênh nào, có mã hóa, xác thực và kiểm tra tính toàn vẹn không?
4. **Danh tính và quyền:** thành phần nào thực hiện thao tác, quyền được cấp ở phạm vi nào và có thể thay mặt ai?
5. **Ranh giới tin cậy:** ở điểm nào dữ liệu hoặc quyền đi từ miền này sang miền khác, chẳng hạn từ Internet vào backend hoặc từ tenant khách hàng vào dịch vụ dùng chung?

**Ranh giới tin cậy** là nơi hệ thống phải kiểm tra lại giả định về nguồn gốc, danh tính, quyền hoặc độ tin cậy của dữ liệu. Không nên mặc định dữ liệu an toàn chỉ vì nó đến từ mạng nội bộ, từ một dịch vụ cùng tổ chức hoặc từ nhà cung cấp đã được phê duyệt. Mỗi lần đi qua ranh giới cần có kiểm soát phù hợp, như xác thực, phân quyền, xác thực schema, giới hạn kích thước, mã hóa và ghi log.

Ví dụ, một ứng dụng nhận webhook từ đối tác rồi ghi dữ liệu vào hệ thống nội bộ có ít nhất hai ranh giới đáng chú ý: từ đối tác vào endpoint công khai và từ endpoint vào hàng đợi hoặc dịch vụ xử lý nội bộ. Nếu webhook chỉ kiểm tra địa chỉ IP mà không xác minh chữ ký và chống phát lại, dữ liệu giả mạo có thể đi sâu vào luồng xử lý. Nếu worker xử lý webhook có quyền ghi vào mọi bảng dữ liệu, một lỗi ở bước đầu có thể tạo tác động lớn hơn cần thiết.

## 6. Lập bản đồ bề mặt tấn công

Một bản đồ hữu ích phải kết nối tài sản với điểm vào, danh tính, luồng dữ liệu, ranh giới tin cậy và chủ sở hữu. Có thể triển khai theo các bước sau:

### Bước 1: Kiểm kê tài sản và chủ sở hữu

Thu thập dữ liệu từ CMDB, DNS, cloud inventory, cấu hình IaC, API gateway, hệ thống quản lý mã nguồn, registry, SBOM và log vận hành. Đối chiếu dữ liệu cấu hình với tài sản thực sự đang hoạt động để tìm tài nguyên mồ côi hoặc không được quản lý.

Với mỗi tài sản, ghi tối thiểu tên định danh, loại tài sản, môi trường, chủ sở hữu, mức độ quan trọng, loại dữ liệu xử lý, vị trí triển khai, trạng thái hoạt động và các phụ thuộc chính. Gắn nhãn rõ tài sản hướng Internet, chỉ nội bộ, dành cho đối tác hoặc chỉ dùng trong build/deploy.

### Bước 2: Xác định điểm vào và khả năng tiếp cận

Liệt kê endpoint, cổng mạng, giao diện quản trị, cơ chế đăng nhập, webhook, kết nối đối tác, API, trigger của serverless và các đường triển khai. Với mỗi điểm, ghi ai có thể tiếp cận, từ mạng nào, cần danh tính gì, được phép thực hiện thao tác nào và có giới hạn lưu lượng hay không.

Việc khám phá chủ động như quét cổng hoặc kiểm thử endpoint phải nằm trong phạm vi được phê duyệt, có giới hạn về mục tiêu, thời gian và cường độ. Có thể bắt đầu bằng nguồn dữ liệu cấu hình và quan sát thụ động trước khi thực hiện kiểm tra chủ động.

### Bước 3: Vẽ luồng dữ liệu và ranh giới tin cậy

Kết nối các điểm vào với dịch vụ xử lý, kho dữ liệu và hệ thống bên ngoài. Đánh dấu nơi xác thực và phân quyền diễn ra, nơi dữ liệu nhạy cảm đi qua, nơi quyền được nâng lên và nơi có thể chuyển từ một miền sang miền khác. Kiểm tra xem mô hình trên giấy có khớp với cấu hình và lưu lượng thực tế không.

### Bước 4: Mô hình hóa đường tấn công

Thử đặt mình vào vị trí một tác nhân có năng lực cụ thể: người ngoài chưa có tài khoản, người dùng thông thường, tài khoản nhà cung cấp hoặc workload đã bị xâm nhập. Từ điểm khởi đầu đó, lần theo những bước khả thi để đến tài sản quan trọng. Mỗi bước cần có điều kiện rõ ràng, chẳng hạn cần credential, cần một lỗi phân quyền hay cần kết nối mạng.

Ví dụ về một đường tấn công giả định:

```text
Endpoint API công khai
    → lỗ hổng kiểm tra quyền theo đối tượng
    → đọc được thông tin của tenant khác
    → lấy được thông tin tích hợp lưu trong dữ liệu trả về
    → truy cập dịch vụ nội bộ bằng quyền của tích hợp
    → tiếp cận kho dữ liệu nhạy cảm
```

Đường đi này cho thấy rủi ro có thể phát sinh từ sự kết hợp của nhiều điểm yếu và quyền liên kết. Vá riêng endpoint ban đầu có thể chưa đủ nếu token tích hợp vẫn quá rộng hoặc dịch vụ nội bộ không kiểm tra danh tính và quyền độc lập.

### Bước 5: Xác minh và duy trì bản đồ

Đối chiếu bản đồ với cấu hình cloud, rule mạng, danh sách API, quyền IAM, log xác thực và dữ liệu triển khai. Ghi rõ nguồn dữ liệu, thời điểm kiểm tra, người xác nhận và mức độ tin cậy của từng phát hiện. Đánh dấu tài sản chưa xác định chủ sở hữu hoặc chưa xác minh được khả năng tiếp cận để xử lý tiếp.

## 7. Ưu tiên giảm bề mặt tấn công

Không phải mọi điểm phơi lộ đều có mức rủi ro như nhau. Một cổng dịch vụ công khai đã được bảo vệ tốt có thể ít rủi ro hơn một tài khoản dịch vụ có quyền quản trị rộng nhưng ít được giám sát. Nên ưu tiên theo khả năng bị tiếp cận, khả năng khai thác, quyền mà điểm đó cung cấp, độ nhạy cảm của tài sản phía sau và tác động đến hoạt động kinh doanh.

| Yếu tố ưu tiên | Câu hỏi đánh giá |
|---|---|
| Mức phơi lộ | Điểm này có thể được truy cập từ Internet, đối tác, mạng nội bộ hay chỉ từ một workload cụ thể? |
| Khả năng khai thác | Có điểm yếu đã biết, cấu hình sai, credential dễ bị lạm dụng hoặc kiểm soát thiếu hiệu lực không? |
| Quyền và phạm vi | Nếu bị chiếm, điểm này cho phép đọc, sửa, xóa, triển khai hay cấp thêm quyền đến đâu? |
| Giá trị tài sản | Tài sản phía sau có dữ liệu nhạy cảm, chức năng trọng yếu hoặc ảnh hưởng lớn đến khách hàng không? |
| Khả năng lan rộng | Điểm này có kết nối hoặc quyền để đi tiếp sang hệ thống, tenant hay môi trường khác không? |
| Khả năng phát hiện | Hoạt động bất thường có được ghi log, cảnh báo và điều tra kịp thời không? |

Có thể dùng thang định tính thấp, trung bình, cao cho từng yếu tố để lập thứ tự xử lý. Nếu tổ chức dùng điểm số, cần công bố cách tính và kiểm tra kết quả bằng đánh giá chuyên môn; một con số tổng hợp không thay thế việc hiểu đường tấn công thực tế. CVSS có ích khi đánh giá mức độ nghiêm trọng của lỗ hổng, nhưng không tự phản ánh đầy đủ mức phơi lộ, quyền liên kết và tầm quan trọng của tài sản trong môi trường cụ thể.

Các biện pháp giảm bề mặt tấn công thường gồm:

- **Loại bỏ điểm không cần thiết:** tắt endpoint, cổng, tài khoản, môi trường thử nghiệm và tích hợp không còn sử dụng; xóa tài nguyên mồ côi sau khi xác nhận phụ thuộc.
- **Giới hạn khả năng tiếp cận:** thu hẹp rule mạng, dùng private endpoint khi phù hợp, giới hạn nguồn gọi webhook và chỉ công khai chức năng thực sự cần thiết.
- **Gia cố danh tính:** bật MFA cho truy cập nhạy cảm, ưu tiên danh tính workload ngắn hạn, xoay vòng và thu hồi token, áp dụng least privilege và rà soát quyền định kỳ.
- **Bảo vệ ứng dụng và API:** kiểm tra quyền ở phía máy chủ cho từng đối tượng và thao tác, xác thực dữ liệu đầu vào, giới hạn lưu lượng, quản lý phiên và xử lý lỗi an toàn.
- **Phân đoạn và giới hạn quyền lan rộng:** tách môi trường, tenant và workload; giới hạn quyền của service account; yêu cầu xác thực giữa các dịch vụ.
- **Bảo vệ chuỗi cung ứng:** kiểm soát quyền sửa pipeline, quản lý secret, khóa và xác minh dependency, kiểm tra artifact, bảo vệ nhánh và quy trình phát hành.
- **Tăng khả năng phát hiện:** ghi log truy cập và thay đổi quyền, theo dõi hành vi bất thường, đồng bộ thời gian và bảo đảm log được bảo vệ khỏi sửa đổi trái phép.

WAF, firewall hoặc công cụ quét lỗ hổng có thể hỗ trợ giảm rủi ro, nhưng không thay thế việc sửa lỗi phân quyền, thu hẹp quyền danh tính hay loại bỏ đường kết nối không cần thiết. Mỗi biện pháp nên gắn với một điểm phơi lộ hoặc một bước cụ thể trong đường tấn công.

## 8. Ví dụ tổng hợp: một ứng dụng thương mại điện tử

Giả sử hệ thống gồm website, API backend, dịch vụ thanh toán, cơ sở dữ liệu đơn hàng, cloud storage và pipeline CI/CD. Bảng dưới đây minh họa cách nối bề mặt tấn công với vector, hậu quả và biện pháp kiểm soát.

| Tài sản / điểm vào | Vector có thể gặp | Hậu quả tiềm tàng | Hướng giảm thiểu |
|---|---|---|---|
| API tra cứu đơn hàng | Lạm dụng lỗi kiểm tra quyền theo đối tượng | Xem đơn hàng của khách hàng khác | Kiểm tra quyền ở từng đối tượng; kiểm thử cách ly tenant |
| Cổng đăng nhập | Credential stuffing hoặc phishing | Chiếm tài khoản khách hàng hoặc nhân viên | MFA phù hợp, giới hạn thử đăng nhập, phát hiện hành vi bất thường |
| Webhook thanh toán | Giả mạo hoặc phát lại sự kiện | Cập nhật trạng thái thanh toán sai | Xác minh chữ ký, timestamp và nonce; xử lý idempotent |
| Cloud storage | Lạm dụng cấu hình truy cập công khai | Lộ hóa đơn hoặc tệp khách hàng | Chặn public access theo mặc định; kiểm tra quyền và log truy cập |
| Service account của backend | Token bị lộ hoặc quyền quá rộng | Truy cập dữ liệu ngoài chức năng cần thiết | Thu hẹp scope, dùng credential ngắn hạn, xoay vòng và giám sát |
| Pipeline CI/CD | Chiếm tài khoản hoặc sửa pipeline | Phát hành mã độc lên production | MFA, bảo vệ nhánh, kiểm soát phê duyệt và xác minh artifact |

Từ bảng này, nhóm bảo mật có thể dựng một đường tấn công cụ thể thay vì xử lý từng mục rời rạc. Ví dụ, nếu API có lỗi phân quyền và backend dùng service account có quyền đọc toàn bộ dữ liệu đơn hàng, mức độ ưu tiên cần xét cả hai điểm cùng lúc. Sửa kiểm tra quyền ở API, thu hẹp quyền của service account và bổ sung cảnh báo truy cập bất thường sẽ cắt đường đi ở nhiều lớp.

## 9. Kiểm thử có phạm vi và theo dõi thay đổi

Bản đồ bề mặt tấn công chỉ có giá trị khi được kiểm chứng và cập nhật. Với mỗi đợt kiểm thử, cần xác định trước tài sản nằm trong phạm vi, môi trường, tài khoản thử nghiệm, kỹ thuật được phép, giới hạn lưu lượng, thời gian thực hiện và đầu mối xử lý sự cố. Kiểm thử nên chứng minh được kiểm soát có hiệu lực hay không, đồng thời tránh truy cập hoặc tác động đến dữ liệu và hệ thống ngoài phạm vi.

Một chu trình kiểm thử hữu ích là:

1. Chọn điểm phơi lộ hoặc đường tấn công dựa trên mức ưu tiên và xác định giả thuyết cần kiểm chứng.
2. Chọn kỹ thuật kiểm tra phù hợp với phạm vi đã được phê duyệt, ưu tiên dữ liệu thử nghiệm và thao tác ít tác động.
3. Thu thập bằng chứng về điều kiện khai thác, quyền đạt được và kiểm soát đã chặn hoặc phát hiện hành vi.
4. Ghi nhận mức độ ảnh hưởng, chủ sở hữu, biện pháp khắc phục và cách xác minh sau sửa lỗi.
5. Kiểm thử lại để xác nhận đường tấn công đã bị chặn và không tạo ra điểm phơi lộ mới.

Hãy cập nhật bản đồ khi có thay đổi tạo ra hoặc loại bỏ điểm tiếp cận: phát hành API mới, thay đổi DNS hoặc ingress, thêm tài khoản và role, mở kết nối mạng, tạo bucket, thay đổi pipeline, thêm dependency, tích hợp nhà cung cấp, chuyển môi trường hoặc thay đổi luồng dữ liệu. Có thể đưa kiểm tra cấu hình IaC, quyền cloud, secret, dependency và endpoint mới vào CI/CD để phát hiện sớm thay đổi ngoài dự kiến.

Một số chỉ số có thể giúp theo dõi xu hướng:

- Số tài sản hướng Internet chưa có chủ sở hữu hoặc chưa được xác minh.
- Số endpoint, cổng quản trị và tích hợp không còn cần thiết.
- Số danh tính đặc quyền, token dài hạn hoặc quyền vượt quá nhu cầu công việc.
- Số phát hiện cấu hình công khai ngoài chính sách và thời gian xử lý trung bình.
- Tỷ lệ tài sản trọng yếu có luồng dữ liệu, ranh giới tin cậy và chủ sở hữu được ghi nhận.
- Thời gian từ khi một điểm phơi lộ mới xuất hiện đến khi được phát hiện và đánh giá.

Không nên tối ưu chỉ số bằng cách giảm số lượng điểm một cách máy móc. Mục tiêu là giảm khả năng bị xâm nhập và giới hạn tác động nếu một điểm bị khai thác, trong khi vẫn duy trì các chức năng kinh doanh cần thiết.

## 10. Những hiểu lầm thường gặp

- **“Chỉ cần quét cổng là biết attack surface.”** Quét cổng chỉ nhìn thấy một phần bề mặt mạng tại thời điểm kiểm tra. Nó không tự phát hiện đầy đủ quyền danh tính, API logic, luồng dữ liệu, pipeline hay tích hợp bên thứ ba.
- **“Không công khai Internet nghĩa là an toàn.”** Tài khoản nội bộ, workload, VPN và dịch vụ đối tác vẫn có thể bị chiếm hoặc bị lạm dụng. Cần xác thực và phân quyền ở từng ranh giới.
- **“Attack surface và attack vector là một.”** Bề mặt mô tả những điểm có thể bị tiếp cận; vector mô tả cách thức được dùng để khai thác hoặc xâm nhập qua các điểm đó.
- **“Ẩn endpoint là đã bảo vệ endpoint.”** Không hiển thị nút hoặc đường dẫn trên giao diện không ngăn người khác gọi trực tiếp API. Quyền phải được kiểm tra ở phía máy chủ.
- **“Một bản kiểm kê là đủ.”** Tài sản, quyền và kết nối thay đổi theo từng lần triển khai. Bản đồ cần có chủ sở hữu, nguồn dữ liệu và lịch cập nhật.
- **“Có công cụ bảo vệ là không cần giảm quyền.”** Công cụ phát hiện và chặn chỉ là một lớp kiểm soát. Quyền tối thiểu và giới hạn kết nối giúp giảm khả năng lan rộng khi một lớp khác thất bại.

## 11. Checklist rà soát nhanh

Khi đánh giá một hệ thống, hãy kiểm tra xem nhóm đã có thể trả lời các câu hỏi sau chưa:

- [ ] Đã có danh sách tài sản đang hoạt động, môi trường, chủ sở hữu và mức độ quan trọng chưa?
- [ ] Đã xác định điểm vào từ Internet, mạng nội bộ, đối tác, danh tính và pipeline chưa?
- [ ] Đã biết ai hoặc thành phần nào có thể tiếp cận từng điểm và họ được phép làm gì chưa?
- [ ] Đã lập luồng dữ liệu, phân loại dữ liệu và đánh dấu ranh giới tin cậy chưa?
- [ ] Đã kiểm tra quyền IAM, service account, token, secret và tài khoản đặc quyền chưa?
- [ ] Đã xem xét API cũ, webhook, tài nguyên cloud công khai và kết nối east-west chưa?
- [ ] Đã mô hình hóa các đường đi từ điểm khởi đầu đến tài sản quan trọng chưa?
- [ ] Đã ưu tiên xử lý theo khả năng tiếp cận, khả năng khai thác, quyền và tác động chưa?
- [ ] Đã xác định phạm vi, giới hạn và bằng chứng cho các bài kiểm thử chưa?
- [ ] Đã có cơ chế phát hiện thay đổi và cập nhật bản đồ sau mỗi lần triển khai chưa?

## Kết luận

Bề mặt tấn công cho biết hệ thống có những điểm nào có thể bị tiếp cận hoặc tác động; vector tấn công cho biết tác nhân có thể sử dụng cách nào để khai thác các điểm đó. Khi kết hợp kiểm kê tài sản với điểm vào, danh tính, luồng dữ liệu, ranh giới tin cậy và đường tấn công, đội ngũ có thể nhận diện rủi ro theo ngữ cảnh, ưu tiên gia cố đúng chỗ, kiểm thử trong phạm vi rõ ràng và phát hiện sớm những thay đổi làm mở rộng mức phơi lộ của hệ thống.
