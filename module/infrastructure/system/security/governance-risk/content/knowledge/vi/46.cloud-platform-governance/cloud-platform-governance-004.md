# Cloud security baseline

Nền tảng đám mây giúp tổ chức triển khai dịch vụ nhanh, mở rộng linh hoạt và sử dụng hạ tầng theo nhu cầu. Tuy nhiên, việc chuyển hệ thống lên đám mây cũng làm thay đổi cách tổ chức quản lý danh tính, mạng, dữ liệu, cấu hình, nhật ký, nhà cung cấp và trách nhiệm vận hành. Một tài nguyên lưu trữ công khai, một vai trò quản trị cấp quá rộng hoặc một bản sao lưu không thể khôi phục có thể tạo ra rủi ro lớn dù nhà cung cấp đã bảo vệ tốt hạ tầng vật lý.

Cloud security baseline là tập hợp yêu cầu cấu hình và kiểm soát bảo mật tối thiểu mà mọi tài khoản, subscription, project, landing zone, workload hoặc dịch vụ đám mây thuộc phạm vi phải đáp ứng. Baseline chuyển chính sách và khẩu vị rủi ro của tổ chức thành các yêu cầu có thể triển khai, kiểm tra, giám sát và cung cấp bằng chứng. Nó tạo điểm xuất phát thống nhất cho nhóm nền tảng, nhóm phát triển, vận hành, an toàn thông tin và kiểm toán.

Baseline không phải một cấu hình duy nhất áp dụng bất kể bối cảnh. Mức kiểm soát cần dựa trên loại dịch vụ, dữ liệu, mức trọng yếu, mô hình triển khai, nghĩa vụ và trách nhiệm giữa khách hàng với nhà cung cấp. Bài học này trình bày cách xây dựng, triển khai và quản trị cloud security baseline, từ mô hình trách nhiệm chia sẻ và cấu trúc landing zone đến danh tính, mạng, dữ liệu, nhật ký, workload, khả năng phục hồi, giám sát tuân thủ và quản lý ngoại lệ.

## 1. Cloud security baseline là gì?

Cloud security baseline là bộ yêu cầu bảo mật nền tảng được tổ chức phê duyệt cho môi trường đám mây. Mỗi yêu cầu cần mô tả trạng thái mong muốn, phạm vi áp dụng, cách xác minh, người chịu trách nhiệm và cách xử lý khi không đáp ứng.

Một baseline thường bao gồm:

- Nguyên tắc tổ chức tài khoản, subscription, project, tenant và môi trường.
- Yêu cầu quản lý danh tính, xác thực, phân quyền và tài khoản đặc quyền.
- Quy tắc phân đoạn mạng, kết nối từ Internet và kết nối riêng.
- Yêu cầu phân loại, mã hóa, lưu trữ, chia sẻ và xóa dữ liệu.
- Quản lý cấu hình, tài nguyên, image, workload và dịch vụ nền tảng.
- Thu thập nhật ký, giám sát, cảnh báo và bảo toàn bằng chứng.
- Sao lưu, khôi phục, tính sẵn sàng và ứng phó sự cố.
- Quản lý lỗ hổng, bản vá, thay đổi và chuỗi cung ứng phần mềm.
- Quản lý nhà cung cấp, dịch vụ bên thứ ba và vị trí dữ liệu.
- Kiểm tra tuân thủ, xử lý sai lệch và quản lý ngoại lệ.

Baseline cần phân biệt ba lớp:

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Chính sách | Kết quả và nguyên tắc tổ chức yêu cầu | Tài nguyên chứa dữ liệu nhạy cảm phải được bảo vệ bằng kiểm soát truy cập và mã hóa phù hợp |
| Baseline | Trạng thái cấu hình tối thiểu có thể kiểm tra | Storage bucket không được truy cập công khai; mã hóa khi lưu phải được bật |
| Hướng dẫn triển khai | Cách đạt baseline trên nền tảng hoặc dịch vụ cụ thể | Cách dùng policy, role, encryption key và logging trên cloud provider đã chọn |

Baseline phải đủ cụ thể để kiểm tra nhưng không gắn chặt vào một giao diện sản phẩm dễ thay đổi. Khi nền tảng hoặc dịch vụ thay đổi, tổ chức cập nhật hướng dẫn triển khai và đánh giá tác động đến yêu cầu nền tảng.

## 2. Mục tiêu và nguyên tắc thiết kế

Một cloud security baseline có chất lượng cần đạt các mục tiêu sau:

1. **Giảm cấu hình sai:** Ngăn các trạng thái phổ biến như lưu trữ công khai ngoài ý muốn, cổng quản trị mở rộng, logging bị tắt hoặc quyền quá rộng.
2. **Thiết lập trách nhiệm:** Làm rõ nhà cung cấp chịu trách nhiệm phần nào và khách hàng phải cấu hình, giám sát hoặc vận hành phần nào.
3. **Tạo môi trường dùng chung an toàn:** Cung cấp nền tảng chuẩn để các nhóm triển khai workload mà không phải tự phát minh lại các kiểm soát nền tảng.
4. **Hỗ trợ tuân thủ:** Liên kết yêu cầu cấu hình với nghĩa vụ pháp lý, hợp đồng, chính sách và tiêu chuẩn của tổ chức.
5. **Có thể tự động hóa:** Chuyển yêu cầu thành policy, cấu hình mẫu, kiểm tra trong pipeline và giám sát liên tục khi có thể.
6. **Có bằng chứng:** Lưu trạng thái cấu hình, kết quả kiểm tra, ngoại lệ, hành động khắc phục và người phê duyệt.
7. **Phù hợp rủi ro:** Áp dụng mức kiểm soát cao hơn cho dữ liệu nhạy cảm, dịch vụ trọng yếu, tài khoản đặc quyền và luồng dữ liệu có tác động lớn.

Các nguyên tắc thiết kế quan trọng:

- **Secure by default:** Cấu hình ban đầu an toàn; tính năng hoặc đường truy cập không cần thiết được tắt.
- **Least privilege:** Danh tính và workload chỉ có quyền tối thiểu.
- **Defense in depth:** Kết hợp nhiều lớp kiểm soát để một lỗi đơn lẻ không làm mất toàn bộ khả năng bảo vệ.
- **Central guardrails, local accountability:** Nền tảng trung tâm đặt hàng rào bảo vệ; đội sở hữu workload vẫn chịu trách nhiệm với dữ liệu và ứng dụng của mình.
- **Immutable and traceable changes:** Thay đổi cấu hình quan trọng cần được quản lý, ghi nhận và truy vết.
- **Continuous verification:** Kiểm tra trạng thái thực tế, không chỉ dựa trên thiết kế hoặc cam kết ban đầu.
- **Recoverability:** Có thể phát hiện, cô lập và khôi phục khi kiểm soát phòng ngừa thất bại.

## 3. Mô hình trách nhiệm chia sẻ

Trong dịch vụ đám mây, nhà cung cấp và khách hàng cùng chịu trách nhiệm bảo mật, nhưng ranh giới thay đổi theo mô hình dịch vụ và cấu hình triển khai.

### 3.1. IaaS, PaaS và SaaS

| Mô hình | Nhà cung cấp thường quản lý | Khách hàng thường quản lý |
|---|---|---|
| IaaS | Trung tâm dữ liệu, phần cứng, lớp ảo hóa và một phần mạng nền tảng | Hệ điều hành khách, cấu hình mạng ảo, danh tính, ứng dụng, dữ liệu, mã hóa và giám sát theo dịch vụ |
| PaaS | Hạ tầng, hệ điều hành nền, runtime hoặc nền tảng dịch vụ theo phạm vi hợp đồng | Danh tính, cấu hình dịch vụ, dữ liệu, quyền ứng dụng, secret, tích hợp và cách sử dụng nền tảng |
| SaaS | Ứng dụng và hạ tầng dịch vụ theo hợp đồng | Danh tính người dùng, quyền, dữ liệu nhập/xuất, cấu hình tenant, tích hợp, thiết bị đầu cuối và giám sát hoạt động tài khoản |

Bảng này chỉ mang tính khái quát. Ranh giới cụ thể phải được xác minh theo dịch vụ, tính năng, hợp đồng và tài liệu trách nhiệm của nhà cung cấp. Một dịch vụ PaaS có thể cung cấp nhiều chế độ cấu hình khác nhau; khách hàng vẫn có thể phải quản lý quyền, mạng, dữ liệu, khóa và nhật ký.

### 3.2. Ma trận trách nhiệm

Với từng kiểm soát, tổ chức nên xác định:

- Nhà cung cấp chịu trách nhiệm thiết kế hoặc vận hành phần nào.
- Khách hàng phải cấu hình hoặc bật tính năng nào.
- Đội nền tảng nội bộ quản lý hàng rào nào.
- Đội workload phải thực hiện kiểm soát ứng dụng nào.
- Ai kiểm tra và cung cấp bằng chứng.
- Ai xử lý khi có sai lệch hoặc sự cố.

Ví dụ, nhà cung cấp có thể bảo vệ hạ tầng lưu trữ vật lý, nhưng khách hàng chịu trách nhiệm cấu hình quyền truy cập bucket, phân loại dữ liệu, quản lý khóa và kiểm tra chia sẻ công khai. Nếu tổ chức chỉ dựa vào tuyên bố “nhà cung cấp bảo mật dịch vụ”, các trách nhiệm cấu hình phía khách hàng có thể bị bỏ sót.

### 3.3. Gắn trách nhiệm với quyết định rủi ro

Mỗi rủi ro đám mây cần có người chịu trách nhiệm ở phía tổ chức, kể cả khi nguyên nhân nằm trong dịch vụ của nhà cung cấp. Người chịu trách nhiệm rủi ro phải theo dõi tác động đến mục tiêu, bảo đảm hành động được thực hiện và chuyển cấp khi vượt thẩm quyền. Nhà cung cấp có thể là bên thực hiện một kiểm soát, nhưng không tự động thay thế trách nhiệm giải trình của tổ chức đối với dữ liệu và dịch vụ của mình.

## 4. Tổ chức môi trường đám mây và landing zone

Landing zone là nền tảng môi trường đám mây ban đầu được chuẩn hóa để tổ chức có thể triển khai workload theo cách nhất quán. Nó thường bao gồm cấu trúc tài khoản hoặc project, danh tính, mạng, nhật ký, policy, bảo mật nền tảng và quy trình cấp phát.

### 4.1. Phân cấp và tách môi trường

Tổ chức cần quyết định cách tổ chức:

- Organization hoặc tenant cấp cao nhất.
- Management group, folder hoặc nhóm tài khoản.
- Subscription, project, account hoặc workload boundary.
- Môi trường phát triển, kiểm thử, staging và sản xuất.
- Phạm vi dữ liệu, đơn vị, sản phẩm hoặc mức độ trọng yếu.

Việc phân tách giúp giới hạn ảnh hưởng khi một tài khoản hoặc workload bị xâm nhập, đồng thời hỗ trợ áp dụng policy và ngân sách theo phạm vi. Không nên tạo cấu trúc quá phức tạp đến mức không thể quản lý; mỗi ranh giới cần có mục đích rõ ràng về bảo mật, vận hành, chi phí hoặc trách nhiệm.

### 4.2. Tài khoản nền tảng và tài khoản workload

Một mô hình thường tách tài khoản hoặc project nền tảng cho các chức năng dùng chung như:

- Quản lý danh tính và truy cập.
- Kết nối mạng và định tuyến.
- Nhật ký, giám sát và cảnh báo.
- Bảo mật, kiểm tra cấu hình và quản lý khóa.
- Dịch vụ chia sẻ hoặc công cụ vận hành.

Workload được triển khai trong các phạm vi riêng, theo mẫu đã phê duyệt. Cách tách này giúp hạn chế quyền quản trị của đội ứng dụng đối với nền tảng dùng chung và giảm nguy cơ một thay đổi workload làm ảnh hưởng toàn tổ chức.

### 4.3. Guardrails và policy

Guardrail là hàng rào kỹ thuật hoặc quy trình để ngăn hay phát hiện cấu hình vi phạm baseline. Có thể chia thành:

- **Preventive:** Chặn tạo tài nguyên hoặc cấu hình không phù hợp.
- **Detective:** Phát hiện tài nguyên hoặc trạng thái sai lệch.
- **Corrective:** Tự động hoặc theo quy trình đưa trạng thái về mức được phê duyệt.

Không phải mọi sai lệch đều nên tự động sửa. Một hành động sửa cấu hình có thể làm gián đoạn dịch vụ hoặc thay đổi hành vi nghiệp vụ. Tự động khắc phục cần có phạm vi rõ, kiểm thử, khả năng quay lui và điều kiện loại trừ. Với thay đổi có tác động lớn, có thể dùng cơ chế chặn phát hành hoặc yêu cầu phê duyệt.

### 4.4. Quy trình cấp phát chuẩn

Workload nên được tạo từ mẫu đã kiểm tra, thông qua Infrastructure as Code (IaC) hoặc quy trình cấp phát được kiểm soát. Mẫu nền tảng có thể cung cấp mạng, logging, mã hóa, role, policy và cấu hình mặc định. Đội workload bổ sung cấu hình ứng dụng và dữ liệu theo yêu cầu.

Mẫu cần có chủ sở hữu, phiên bản, quy trình thay đổi và bằng chứng kiểm thử. Không nên sao chép thủ công một cấu hình cũ mà không biết nó còn phù hợp hay không.

~~~mermaid
flowchart TD
    A["Yêu cầu workload"] --> B["Phân loại dữ liệu và mức trọng yếu"]
    B --> C["Chọn landing zone / mẫu chuẩn"]
    C --> D["Cấp phát bằng IaC"]
    D --> E["Áp dụng guardrails và baseline"]
    E --> F["Kiểm tra cấu hình và quyền"]
    F --> G{"Đạt baseline?"}
    G -->|Có| H["Bàn giao vận hành workload"]
    G -->|Không| I["Khắc phục hoặc xin ngoại lệ"]
    I --> F
    H --> J["Giám sát liên tục"]
~~~

## 5. Quản trị danh tính và quyền truy cập trên cloud

Danh tính là một trong những mặt phẳng kiểm soát quan trọng nhất của nền tảng đám mây. Quyền quản trị ở phạm vi organization, tenant, subscription hoặc project có thể ảnh hưởng nhiều workload và dữ liệu.

Baseline về danh tính nên bao gồm:

- Sử dụng danh tính tập trung và liên kết với nguồn danh tính doanh nghiệp khi phù hợp.
- Bật MFA cho người dùng và đặc biệt cho tài khoản đặc quyền.
- Hạn chế tài khoản quản trị thường trực; ưu tiên cấp quyền theo thời gian và nhiệm vụ.
- Áp dụng least privilege cho người dùng, nhóm, role và workload identity.
- Tách tài khoản quản trị khỏi tài khoản làm việc hằng ngày.
- Hạn chế tài khoản gốc hoặc tài khoản khẩn cấp; giám sát và kiểm tra định kỳ.
- Rà soát quyền hiệu lực, quyền kế thừa, role tùy chỉnh và tài khoản không sử dụng.
- Thu hồi quyền khi nhân sự, nhà thầu hoặc nhiệm vụ kết thúc.
- Quản lý danh tính workload thay cho khóa tĩnh khi nền tảng hỗ trợ.
- Ghi nhật ký thay đổi role, policy, khóa và cấu hình xác thực.

### 5.1. Phân cấp quyền

Quyền ở phạm vi cao có thể tạo ảnh hưởng trên nhiều tài nguyên. Cần phân biệt quyền quản trị tổ chức, quyền quản lý nền tảng, quyền quản trị bảo mật và quyền vận hành workload. Không cấp quyền quản trị toàn cục chỉ để giải quyết một tác vụ giới hạn.

Vai trò cần được đặt tên theo nhiệm vụ và phạm vi. Quyền tùy chỉnh cần được rà soát để tránh vô tình chứa hành động nhạy cảm như tạo danh tính, gán role, thay đổi logging hoặc vô hiệu hóa policy.

### 5.2. Quyền tạm thời và truy cập khẩn cấp

Quyền tạm thời nên có thời hạn, người phê duyệt, mục đích, phạm vi và bằng chứng sử dụng. Truy cập khẩn cấp cần có quy trình break-glass, giám sát tăng cường, cảnh báo và rà soát sau sự kiện. Sau khi nhu cầu kết thúc, quyền và thông tin xác thực phải được thu hồi hoặc xoay vòng.

### 5.3. Danh tính workload và bí mật

Ứng dụng, function, container và pipeline thường cần gọi API hoặc truy cập tài nguyên. Baseline nên yêu cầu:

- Danh tính riêng cho workload hoặc nhóm chức năng có ranh giới trách nhiệm rõ.
- Quyền chỉ giới hạn vào tài nguyên và hành động cần thiết.
- Ưu tiên token hoặc credential ngắn hạn, liên kết với workload.
- Không nhúng secret dài hạn vào mã nguồn, image hoặc repository.
- Lưu secret trong dịch vụ quản lý bí mật được phê duyệt.
- Có quy trình xoay vòng, thu hồi và điều tra khi nghi ngờ lộ secret.
- Theo dõi việc tạo và sử dụng credential.

## 6. Bảo vệ mạng và ranh giới kết nối

Cloud network cần được thiết kế theo mục đích và mức tin cậy, không dựa trên giả định rằng mọi tài nguyên trong cùng mạng đều đáng tin.

Baseline về mạng nên xem xét:

- Phân đoạn mạng theo workload, môi trường và mức độ nhạy cảm.
- Chỉ công khai endpoint khi có nhu cầu được phê duyệt.
- Hạn chế cổng quản trị và giao thức không cần thiết từ Internet.
- Dùng private connectivity cho dịch vụ nội bộ hoặc dữ liệu nhạy cảm khi phù hợp.
- Kiểm soát ingress và egress theo nguyên tắc cần thiết.
- Quản lý DNS, định tuyến, firewall, security group và network policy.
- Kiểm soát kết nối giữa tenant, tài khoản và vùng mạng.
- Bảo vệ API gateway, load balancer và điểm kết thúc TLS.
- Theo dõi luồng mạng và thay đổi cấu hình quan trọng.

### 6.1. Phân đoạn và giới hạn luồng

Mỗi workload nên chỉ nhận kết nối từ nguồn cần thiết và chỉ kết nối đến đích phục vụ mục đích đã xác định. Cần xem xét cả luồng ngang giữa workload, luồng quản trị, luồng dữ liệu và luồng ra Internet.

Một quy tắc cho phép rộng như “mọi nguồn, mọi cổng” có thể tạo ra bề mặt tấn công lớn. Nếu cần mở rộng tạm thời để xử lý sự cố, phải có thời hạn và bước đóng lại.

### 6.2. Quản lý truy cập quản trị

Đường truy cập quản trị cần tách khỏi truy cập người dùng thông thường. Ưu tiên kênh quản trị riêng, xác thực mạnh, thiết bị đạt yêu cầu, ghi nhật ký và giới hạn nguồn. Tránh mở giao diện quản trị trực tiếp ra Internet nếu có giải pháp truy cập an toàn hơn.

### 6.3. Egress và kết nối bên thứ ba

Kiểm soát egress giúp hạn chế việc workload gửi dữ liệu đến đích không được phép hoặc tải thành phần từ nguồn không đáng tin. Danh sách đích cần dựa trên nhu cầu nghiệp vụ và được rà soát khi tích hợp thay đổi. Kết nối bên thứ ba cần có chủ sở hữu, mục đích, dữ liệu trao đổi, xác thực và giám sát.

## 7. Phân loại, lưu trữ và bảo vệ dữ liệu

Baseline dữ liệu phải dựa trên phân loại và mức tác động nếu dữ liệu bị tiết lộ, sửa đổi, mất hoặc không thể truy cập.

### 7.1. Nhận diện dữ liệu

Tổ chức cần biết dữ liệu nào được lưu ở dịch vụ nào, vùng nào, tài khoản nào và bản sao nào. Cần xem cả:

- Cơ sở dữ liệu và kho đối tượng.
- Snapshot, bản sao lưu và bản sao nhân bản.
- Log, telemetry và dữ liệu phân tích.
- Cache, queue, tệp tạm và tệp xuất.
- Dữ liệu trong môi trường phát triển và kiểm thử.
- Dữ liệu do nhà cung cấp hoặc nhà thầu phụ xử lý.

Không nên dựa vào tên tài nguyên để kết luận dữ liệu không nhạy cảm. Cần có chủ sở hữu dữ liệu, nhãn phân loại và quy tắc sử dụng.

### 7.2. Quyền truy cập dữ liệu

Baseline cần xác định:

- Không cho phép truy cập công khai nếu chưa có phê duyệt và lý do rõ ràng.
- Quyền đọc, ghi, xóa và chia sẻ được tách theo nhiệm vụ.
- Dữ liệu nhạy cảm có kiểm soát truy cập tăng cường và giám sát phù hợp.
- Quyền truy cập của nhà cung cấp được giới hạn, ghi nhận và thu hồi.
- Truy cập chéo tenant hoặc môi trường phải được kiểm soát.
- Các thay đổi chính sách chia sẻ cần được ghi nhật ký.

### 7.3. Mã hóa và quản lý khóa

Mã hóa khi truyền và khi lưu là biện pháp quan trọng, nhưng hiệu quả phụ thuộc vào quản lý khóa và quyền truy cập. Baseline cần nêu:

- Dịch vụ hoặc loại dữ liệu nào bắt buộc mã hóa.
- Thuật toán và cấu hình được phê duyệt theo tiêu chuẩn nội bộ.
- Ai có thể tạo, sử dụng, xoay vòng, vô hiệu hóa hoặc xóa khóa.
- Khóa do khách hàng quản lý hay do nhà cung cấp quản lý.
- Cách phân tách quyền quản trị khóa với quyền truy cập dữ liệu.
- Cách sao lưu, phục hồi và xử lý khi khóa bị lộ hoặc mất.
- Cách ghi nhận và rà soát hoạt động sử dụng khóa.

Mã hóa không thay thế kiểm soát quyền. Một danh tính có quyền đọc dữ liệu và sử dụng khóa hợp lệ vẫn có thể truy cập nội dung. Vì vậy, cần kết hợp quyền dữ liệu, quyền khóa, giám sát và phân tách nhiệm vụ.

### 7.4. Lưu giữ và xóa

Dữ liệu phải có mục đích, thời hạn lưu giữ và quy tắc xóa hoặc ẩn danh. Khi workload hoặc tài khoản kết thúc, cần xử lý dữ liệu chính, snapshot, bản sao lưu, log, bản xuất và dữ liệu tại nhà cung cấp. Nếu dữ liệu không thể xóa ngay khỏi bản sao lưu, cần có quy trình hạn chế truy cập, ghi nhận thời điểm ghi đè và xử lý khi phục hồi.

## 8. Cấu hình workload và quản lý nền tảng

Workload kế thừa một phần bảo vệ từ nền tảng, nhưng vẫn cần đáp ứng yêu cầu riêng về hệ điều hành, runtime, ứng dụng, container và dữ liệu.

Baseline nên quy định:

- Dùng image và artifact từ nguồn được phê duyệt, có phiên bản và nguồn gốc.
- Tắt dịch vụ, cổng và tính năng không cần thiết.
- Áp dụng cấu hình bảo mật hệ điều hành và runtime theo vai trò.
- Quản lý bản vá và lỗ hổng theo mức độ rủi ro.
- Quét image, dependency, IaC và secret trong pipeline.
- Hạn chế quyền chạy container, quyền host và đặc quyền workload.
- Không chạy ứng dụng với quyền cao nếu không cần.
- Quản lý cấu hình và secret ngoài image.
- Ghi nhận phiên bản, owner, môi trường và ngày hết hỗ trợ.
- Kiểm tra cấu hình sau khi triển khai và khi có thay đổi.

### 8.1. Infrastructure as Code

IaC giúp mô tả hạ tầng bằng mã, cho phép review, kiểm thử, tái sử dụng và truy vết. Baseline nên yêu cầu:

- Mã IaC nằm trong repository được quản lý.
- Thay đổi được review và phê duyệt theo mức rủi ro.
- Có kiểm tra policy, secret và cấu hình sai trước khi áp dụng.
- State và credential của pipeline được bảo vệ.
- Quyền pipeline được giới hạn vào môi trường và tài nguyên cần thiết.
- Có kiểm soát drift giữa cấu hình mong muốn và trạng thái thực tế.
- Có quy trình rollback hoặc phục hồi khi thay đổi gây lỗi.

### 8.2. Quản lý lỗ hổng và bản vá

Tổ chức cần có danh mục tài nguyên và thành phần để xác định phạm vi ảnh hưởng của lỗ hổng. Ưu tiên dựa trên mức độ nghiêm trọng, khả năng khai thác, mức phơi bày, tài sản, dữ liệu và kiểm soát hiện có. Với tài nguyên không thể vá ngay, cần biện pháp giảm thiểu, người chịu trách nhiệm, thời hạn và quyết định ngoại lệ.

## 9. Nhật ký, giám sát và phát hiện

Không có nhật ký phù hợp, tổ chức khó phát hiện hành vi bất thường, điều tra sự cố hoặc chứng minh kiểm soát đã hoạt động.

Baseline nên xác định:

- Những nguồn log bắt buộc: control plane, identity, network, workload, data access, key management và security services.
- Sự kiện cần ghi: đăng nhập, thay đổi quyền, tạo/xóa tài nguyên, thay đổi policy, truy cập dữ liệu và hành động quản trị.
- Đồng bộ thời gian và định danh nguồn.
- Gửi log đến nơi lưu trữ tập trung, được bảo vệ khỏi sửa đổi trái phép.
- Phân quyền truy cập log và tách quyền quản trị log với quyền vận hành workload.
- Thời hạn lưu giữ theo yêu cầu pháp lý, điều tra và nghiệp vụ.
- Giám sát việc tắt log, thay đổi cấu hình log và khoảng trống thu thập.
- Cảnh báo cho hành động có tác động lớn và hành vi bất thường.

### 9.1. Use case giám sát

Các tình huống nên được xem xét gồm:

- Tạo hoặc thay đổi tài khoản đặc quyền.
- Tắt logging, policy, cảnh báo hoặc dịch vụ bảo mật.
- Tạo tài nguyên lưu trữ công khai hoặc mở cổng quản trị.
- Truy cập dữ liệu với khối lượng hoặc vị trí bất thường.
- Thay đổi khóa mã hóa hoặc quyền sử dụng khóa.
- Tạo credential mới hoặc sử dụng secret ngoài phạm vi.
- Thay đổi cấu hình mạng làm mở rộng luồng truy cập.
- Tạo workload hoặc tài khoản ở vùng chưa được phê duyệt.
- Tắt backup hoặc thay đổi chính sách lưu giữ.

### 9.2. Đo chất lượng logging

Không chỉ đo số lượng log. Cần theo dõi độ bao phủ nguồn, độ trễ, tính đầy đủ, khả năng truy vấn, đồng bộ thời gian, tỷ lệ cảnh báo được xử lý và thời gian phát hiện. Log có chứa dữ liệu cá nhân hoặc bí mật cũng cần được giảm thiểu, che hoặc kiểm soát truy cập phù hợp.

## 10. Sao lưu, khôi phục và khả năng phục hồi

Cloud security baseline phải bao gồm khả năng khôi phục sau lỗi, tấn công, xóa nhầm hoặc sự cố nhà cung cấp. Có bản sao lưu không đồng nghĩa tổ chức đã chứng minh có thể khôi phục.

Yêu cầu nên xác định:

- Dữ liệu và workload nào bắt buộc sao lưu.
- Tần suất, thời gian lưu giữ và vị trí bản sao.
- Phân tách quyền xóa hoặc sửa bản sao với quyền vận hành hệ thống chính.
- Bảo vệ bản sao khỏi truy cập trái phép và ransomware.
- Mục tiêu thời gian khôi phục (RTO) và điểm khôi phục (RPO).
- Kiểm thử khôi phục theo mức trọng yếu.
- Quy trình phục hồi khóa, cấu hình, danh tính và phụ thuộc.
- Phương án khi vùng, dịch vụ hoặc nhà cung cấp không khả dụng.

Với dịch vụ trọng yếu, nên kiểm tra khả năng khôi phục độc lập với môi trường sản xuất và xác minh dữ liệu sau khôi phục. Kết quả kiểm thử cần lưu thời gian thực tế, lỗi, hành động khắc phục và người xác nhận.

## 11. Quản lý nhà cung cấp và dịch vụ bên thứ ba

Cloud platform thường phụ thuộc vào nhà cung cấp hạ tầng, SaaS, dịch vụ bảo mật, DNS, CDN, giám sát và nhà thầu phụ. Baseline cần liên kết với chương trình quản trị bên thứ ba.

Các yêu cầu thường gồm:

- Đánh giá nhà cung cấp trước khi sử dụng theo mức trọng yếu và dữ liệu.
- Xác định mô hình trách nhiệm và các kiểm soát khách hàng phải thực hiện.
- Xem xét báo cáo assurance, chứng nhận, phạm vi và ngoại lệ.
- Xác định vùng lưu trữ, vùng hỗ trợ và luồng chuyển dữ liệu.
- Kiểm soát nhà thầu phụ và quyền truy cập hỗ trợ.
- Quy định thông báo sự cố, phối hợp điều tra và cung cấp bằng chứng.
- Đánh giá SLA, khả năng phục hồi và điều kiện chấm dứt.
- Theo dõi thay đổi dịch vụ, điều khoản và tình hình rủi ro.
- Có kế hoạch xuất dữ liệu, xóa dữ liệu và chuyển đổi khi kết thúc.

Không nên coi chứng nhận của nhà cung cấp là bằng chứng rằng mọi cấu hình của khách hàng đều an toàn. Cần xác định phạm vi chứng nhận, dịch vụ được bao phủ, thời kỳ, ngoại lệ và các kiểm soát mà khách hàng phải tự thực hiện.

## 12. Tuân thủ, policy-as-code và giám sát liên tục

Baseline nên liên kết từng yêu cầu với nguồn nghĩa vụ hoặc quyết định quản trị. Một yêu cầu có thể bắt nguồn từ chính sách nội bộ, hợp đồng, pháp luật, tiêu chuẩn, mô hình rủi ro hoặc yêu cầu khách hàng.

### 12.1. Chuyển yêu cầu thành kiểm tra

Một yêu cầu baseline tốt cần:

- Có mã và mô tả duy nhất.
- Nêu phạm vi áp dụng và điều kiện loại trừ.
- Mô tả trạng thái cấu hình mong muốn.
- Chỉ ra cách kiểm tra và bằng chứng.
- Có chủ sở hữu và tần suất đánh giá.
- Có mức độ nghiêm trọng khi không đáp ứng.
- Có quy trình xử lý sai lệch và ngoại lệ.

Ví dụ:

| Mã | Yêu cầu | Cách kiểm tra | Hành động khi sai lệch |
|---|---|---|---|
| CLD-IAM-01 | Tài khoản đặc quyền phải bật MFA | Kiểm tra trạng thái xác thực của danh tính đặc quyền | Chặn cấp quyền mới hoặc tạo ticket khắc phục khẩn |
| CLD-DATA-02 | Kho lưu trữ chứa dữ liệu nhạy cảm không được public | Kiểm tra policy và quyền truy cập hiệu lực | Chặn triển khai hoặc cô lập quyền công khai |
| CLD-LOG-03 | Sự kiện quản trị phải được gửi về hệ thống log tập trung | Kiểm tra nguồn log và thời điểm nhận | Cảnh báo, mở sự cố và khôi phục pipeline log |
| CLD-BKP-04 | Workload trọng yếu phải có backup và kiểm thử khôi phục | Kiểm tra chính sách, bản sao và kết quả restore test | Chuyển cấp chủ sở hữu dịch vụ và lập kế hoạch khắc phục |

### 12.2. Policy-as-code

Policy-as-code biểu diễn quy tắc quản trị dưới dạng chính sách máy có thể đánh giá tự động. Nó có thể ngăn cấu hình không được phép, cảnh báo sai lệch hoặc yêu cầu phê duyệt. Cần quản lý phiên bản, review, kiểm thử, phân quyền thay đổi và quy trình phát hành policy như mã nguồn.

Không nên bật chế độ chặn trên diện rộng khi chưa hiểu tác động đến workload hiện có. Có thể bắt đầu ở chế độ audit, đo số sai lệch, phân loại trường hợp hợp lệ và thử nghiệm trong phạm vi nhỏ trước khi áp dụng enforcement.

### 12.3. Drift và kiểm tra liên tục

Configuration drift là sự khác biệt giữa trạng thái được phê duyệt và trạng thái thực tế. Drift có thể phát sinh từ thao tác thủ công, thay đổi khẩn cấp, pipeline khác nhau hoặc dịch vụ tự cập nhật. Hệ thống giám sát cần phát hiện, đánh giá mức ảnh hưởng và khôi phục hoặc ghi nhận ngoại lệ theo quy trình.

## 13. Quản lý ngoại lệ và sai lệch baseline

Không phải mọi workload đều có thể đáp ứng ngay mọi yêu cầu. Tuy nhiên, ngoại lệ phải được quản lý có thời hạn và dựa trên rủi ro.

Một hồ sơ ngoại lệ cần có:

- Mã yêu cầu baseline và tài nguyên bị ảnh hưởng.
- Mô tả sai lệch, phạm vi và lý do.
- Dữ liệu, dịch vụ và mục tiêu có thể bị ảnh hưởng.
- Đánh giá rủi ro còn lại.
- Phương án thay thế hoặc biện pháp bù đắp.
- Chủ sở hữu rủi ro và người phê duyệt đúng thẩm quyền.
- Thời hạn, ngày rà soát và điều kiện hết hiệu lực.
- Kế hoạch khắc phục, người thực hiện và bằng chứng.

Không chấp nhận ngoại lệ vô thời hạn chỉ vì workload cũ hoặc nhà cung cấp chưa hỗ trợ tính năng. Cần xem xét cách cô lập, giảm quyền, tăng giám sát, hạn chế dữ liệu hoặc chuyển dịch vụ. Khi điều kiện thay đổi, ngoại lệ phải được đánh giá lại.

## 14. Quy trình xây dựng và triển khai baseline

Một quy trình có thể gồm:

1. **Xác định phạm vi:** Chọn nền tảng, loại dịch vụ, tài khoản, workload, môi trường và dữ liệu.
2. **Phân loại rủi ro:** Xác định mức trọng yếu, dữ liệu, mức phơi bày và nghĩa vụ.
3. **Xác định mô hình trách nhiệm:** Ghi rõ nhà cung cấp, nền tảng trung tâm và đội workload chịu trách nhiệm gì.
4. **Thu thập yêu cầu:** Liên kết chính sách, nghĩa vụ, hợp đồng và tiêu chuẩn.
5. **Thiết kế baseline:** Xác định yêu cầu, phạm vi, mức ưu tiên, cách kiểm tra và bằng chứng.
6. **Xây dựng landing zone:** Tạo cấu trúc, danh tính, mạng, log, policy và mẫu IaC.
7. **Kiểm thử:** Thử trên môi trường đại diện, xác nhận không gây gián đoạn ngoài dự kiến.
8. **Triển khai theo giai đoạn:** Áp dụng trước cho phạm vi thử nghiệm, sau đó mở rộng.
9. **Đo và xử lý sai lệch:** Phân loại phát hiện, giao chủ sở hữu, thời hạn và biện pháp.
10. **Quản lý ngoại lệ:** Phê duyệt, theo dõi, rà soát và đóng ngoại lệ.
11. **Giám sát liên tục:** Theo dõi cấu hình, policy, log, lỗ hổng và thay đổi.
12. **Rà soát baseline:** Cập nhật theo dịch vụ mới, sự cố, thay đổi nghĩa vụ và bài học vận hành.

## 15. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Ban lãnh đạo / cấp quản trị | Phê duyệt chính sách, khẩu vị rủi ro và nguồn lực |
| Cloud platform owner | Chịu trách nhiệm kiến trúc nền tảng, landing zone và guardrails |
| Cloud security architect | Thiết kế baseline, mô hình kiểm soát và hướng dẫn kỹ thuật |
| IAM / security operations | Quản lý danh tính, giám sát, cảnh báo và xử lý sự cố |
| Network / infrastructure team | Quản lý mạng, kết nối, cấu hình nền tảng và khả năng phục hồi |
| Workload owner | Chịu trách nhiệm dữ liệu, ứng dụng, cấu hình và rủi ro của workload |
| Data owner / privacy | Phân loại dữ liệu, mục đích xử lý, quyền truy cập và yêu cầu lưu giữ |
| Procurement / vendor risk | Đánh giá nhà cung cấp, hợp đồng, assurance và thay đổi dịch vụ |
| Risk / compliance | Theo dõi nghĩa vụ, khẩu vị rủi ro, ngoại lệ và báo cáo |
| Internal audit | Đánh giá độc lập về thiết kế và hiệu quả của baseline |

Một kiểm soát có thể có nhiều bên tham gia, nhưng cần xác định một người chịu trách nhiệm chính và một đầu mối phê duyệt. Ví dụ, đội nền tảng vận hành policy chặn lưu trữ công khai; đội workload phân loại dữ liệu và bảo đảm quyền chia sẻ phù hợp; chủ sở hữu rủi ro quyết định ngoại lệ nếu có thẩm quyền.

## 16. Chỉ số theo dõi baseline

Chỉ số cần phản ánh cả mức tuân thủ và chất lượng kiểm soát:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ workload được triển khai từ mẫu chuẩn | Mức độ sử dụng landing zone và IaC đã được phê duyệt |
| Tỷ lệ tài nguyên đạt baseline | Mức tuân thủ cấu hình trên phạm vi đã xác định |
| Số sai lệch mức nghiêm trọng | Các cấu hình có thể tạo phơi nhiễm lớn |
| Thời gian khắc phục sai lệch | Khả năng đưa cấu hình về trạng thái được phép |
| Tỷ lệ tài khoản đặc quyền bật MFA | Mức bao phủ kiểm soát xác thực mạnh |
| Tỷ lệ tài nguyên có owner và nhãn dữ liệu | Khả năng quy trách nhiệm và phân loại |
| Tỷ lệ nguồn log gửi thành công | Mức bao phủ và liên tục của giám sát |
| Tỷ lệ workload trọng yếu có backup được kiểm thử | Khả năng phục hồi đã được xác minh |
| Số ngoại lệ quá hạn | Rủi ro tồn tại ngoài baseline mà chưa được rà soát |
| Tỷ lệ policy có kiểm thử và phiên bản | Chất lượng quản lý thay đổi policy |
| Số sự cố liên quan cấu hình sai | Kết quả thực tế của chương trình baseline |

Khi báo cáo, cần nêu mẫu số và phạm vi. Ví dụ, tỷ lệ đạt baseline chỉ có ý nghĩa khi biết tài nguyên nào thuộc phạm vi, loại tài nguyên nào được kiểm tra và thời điểm thu thập. Không nên dùng tỷ lệ tổng hợp để che khuất một số ít sai lệch nghiêm trọng ở dịch vụ trọng yếu.

## 17. Ví dụ thực hành: Landing zone cho dịch vụ khách hàng

Một doanh nghiệp triển khai dịch vụ khách hàng trên nền tảng đám mây. Dịch vụ có web frontend, API, cơ sở dữ liệu khách hàng, dịch vụ gửi thông báo và công cụ phân tích. Dữ liệu gồm thông tin định danh, liên hệ, lịch sử yêu cầu hỗ trợ và một số dữ liệu giao dịch. Dịch vụ có môi trường phát triển, kiểm thử và sản xuất.

### 17.1. Phân loại và tổ chức

Nhóm dự án xác định dữ liệu cá nhân và dữ liệu giao dịch cần bảo vệ, mức trọng yếu của dịch vụ, các vùng xử lý và nhà cung cấp tham gia. Môi trường sản xuất được tách khỏi phát triển và kiểm thử; tài khoản nền tảng quản lý danh tính, mạng, log và policy được phân tách khỏi tài khoản workload.

### 17.2. Baseline áp dụng

| Miền kiểm soát | Yêu cầu cho workload | Bằng chứng |
|---|---|---|
| Danh tính | MFA cho quản trị; role theo nhiệm vụ; quyền workload tối thiểu | Danh sách role, kết quả kiểm tra MFA và log cấp quyền |
| Mạng | API công khai qua điểm vào được quản lý; database không nhận kết nối trực tiếp từ Internet | Sơ đồ mạng, rule và kết quả kiểm tra |
| Dữ liệu | Mã hóa khi truyền và lưu; quyền đọc/ghi theo vai trò; không public storage | Cấu hình mã hóa, policy và quyền hiệu lực |
| Secret | Secret nằm trong dịch vụ quản lý bí mật; pipeline không chứa khóa dài hạn | Kết quả quét secret và cấu hình quyền |
| Logging | Log quản trị, truy cập dữ liệu và ứng dụng gửi về hệ thống tập trung | Bảng nguồn log, trạng thái nhận và cảnh báo |
| Workload | Image được kiểm tra; bản vá theo mức rủi ro; cấu hình IaC được review | Kết quả scan, pull request và báo cáo drift |
| Backup | Database có backup, mục tiêu RPO/RTO và kiểm thử khôi phục | Chính sách backup và biên bản restore test |
| Nhà cung cấp | Dịch vụ thông báo được đánh giá; giới hạn dữ liệu và quyền truy cập | Hồ sơ đánh giá, hợp đồng và cấu hình tích hợp |

### 17.3. Phát hiện sai lệch

Trong đợt kiểm tra, nhóm phát hiện một bucket chứa bản xuất dữ liệu hỗ trợ khách hàng có quyền truy cập rộng hơn baseline. Nhóm cần xác định dữ liệu, phạm vi quyền, thời gian tồn tại, khả năng truy cập thực tế và việc có truy cập trái phép hay không. Hành động ban đầu có thể là thu hẹp quyền, ngăn chia sẻ công khai, bảo toàn log và đánh giá tác động. Sau đó, chủ sở hữu workload xác nhận dữ liệu được phân loại, nhóm nền tảng kiểm tra policy ngăn tái diễn và chủ sở hữu rủi ro theo dõi kết quả.

Nếu bucket cần chia sẻ cho một nhà cung cấp hỗ trợ, tổ chức phải xác định mục đích, dữ liệu tối thiểu, danh tính bên nhận, thời hạn và điều kiện hợp đồng. Việc mở quyền không được thực hiện chỉ để giải quyết sự tiện lợi kỹ thuật.

### 17.4. Quyết định ngoại lệ

Giả sử một thành phần cũ chưa hỗ trợ cơ chế danh tính workload ngắn hạn. Đội dự án đề xuất dùng credential tĩnh trong thời gian chuyển đổi. Ngoại lệ cần nêu phạm vi, nơi lưu secret, quyền tối thiểu, cách xoay vòng, giám sát, thời hạn, kế hoạch nâng cấp và người phê duyệt. Nếu không có biện pháp bù đắp đủ mạnh hoặc rủi ro vượt khẩu vị, cần thay đổi thiết kế hoặc giữ triển khai.

## 18. Những sai lầm thường gặp

- **Cho rằng nhà cung cấp chịu trách nhiệm toàn bộ:** Bỏ sót cấu hình và trách nhiệm phía khách hàng.
- **Dùng một baseline cho mọi dịch vụ:** Không phản ánh khác biệt giữa SaaS, PaaS, IaaS và mức trọng yếu.
- **Chỉ kiểm tra khi triển khai:** Cấu hình có thể drift sau khi hệ thống đi vào vận hành.
- **Chỉ dựa vào chứng nhận của nhà cung cấp:** Không kiểm tra phạm vi, ngoại lệ và trách nhiệm khách hàng.
- **Cấp quyền quản trị quá rộng:** Tăng ảnh hưởng khi tài khoản bị chiếm đoạt.
- **Không phân đoạn mạng:** Một workload bị xâm nhập có thể tiếp cận nhiều tài nguyên.
- **Mã hóa nhưng quản lý khóa yếu:** Danh tính có quyền sử dụng khóa vẫn có thể đọc dữ liệu.
- **Bỏ sót log và dữ liệu phụ:** Không ghi nhận bản sao, snapshot, log hoặc môi trường thử nghiệm.
- **Tự động sửa mọi sai lệch:** Có thể gây gián đoạn hoặc làm hỏng cấu hình hợp lệ.
- **Không kiểm thử khôi phục:** Có backup nhưng không thể phục hồi khi cần.
- **Ngoại lệ không có thời hạn:** Sai lệch trở thành cấu hình thường trực.
- **Không xác định owner:** Không ai chịu trách nhiệm khắc phục tài nguyên không tuân thủ.

## 19. Tự kiểm tra

Trước khi đưa workload vào vận hành hoặc rà soát baseline, hãy tự hỏi:

1. Mô hình trách nhiệm giữa nhà cung cấp, đội nền tảng và đội workload đã rõ chưa?
2. Tài khoản, project, subscription và môi trường có được tổ chức theo ranh giới quản trị hợp lý không?
3. Danh tính người dùng, quản trị viên và workload có quyền tối thiểu và chủ sở hữu không?
4. Luồng mạng và điểm công khai có được phê duyệt, phân đoạn và giám sát không?
5. Dữ liệu đã được phân loại, mã hóa, kiểm soát truy cập và gắn thời hạn lưu giữ chưa?
6. IaC, image, secret, dependency và cấu hình workload có được kiểm tra không?
7. Nhật ký quan trọng có được thu thập tập trung, bảo vệ và giám sát không?
8. Backup và khả năng khôi phục đã được kiểm thử theo RTO/RPO chưa?
9. Nhà cung cấp và nhà thầu phụ có được đánh giá theo dữ liệu và mức trọng yếu không?
10. Sai lệch và ngoại lệ có người chịu trách nhiệm, thời hạn, phê duyệt và bằng chứng không?

**Bài tập áp dụng:** Một nhóm chuẩn bị triển khai ứng dụng quản lý hồ sơ nhân viên trên cloud. Ứng dụng dùng web frontend, API, database, object storage, dịch vụ gửi thư và một nhà cung cấp phân tích. Hãy xây dựng baseline tối thiểu cho landing zone và workload: xác định ranh giới tài khoản/môi trường, mô hình trách nhiệm, yêu cầu IAM, mạng, dữ liệu, khóa, logging, backup, IaC và giám sát. Viết ít nhất tám yêu cầu có mã, cách kiểm tra, owner và hành động khi sai lệch. Sau đó phân tích tình huống object storage bị mở quyền ngoài ý muốn và đề xuất quy trình xử lý, bằng chứng cần bảo toàn, cách ngăn tái diễn và điều kiện phải chuyển cấp.

Cloud security baseline có hiệu quả khi yêu cầu được chuyển thành cấu hình chuẩn, kiểm tra tự động, giám sát liên tục và trách nhiệm rõ ràng. Khi baseline được quản trị theo rủi ro và cập nhật cùng thay đổi của nền tảng, tổ chức có thể triển khai workload nhanh hơn trong một môi trường nhất quán, đồng thời kiểm soát được sai lệch và chứng minh trạng thái bảo mật bằng bằng chứng.
