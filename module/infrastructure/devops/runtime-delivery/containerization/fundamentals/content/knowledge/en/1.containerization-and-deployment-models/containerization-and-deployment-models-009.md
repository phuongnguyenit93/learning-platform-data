# Trường hợp phù hợp và không phù hợp để sử dụng container

## 1. Mục tiêu và phạm vi

Container phù hợp khi ứng dụng cần được đóng gói nhất quán, triển khai lặp lại được và quản lý như một đơn vị chạy độc lập. Tuy nhiên, container không tự động làm cho mọi ứng dụng dễ triển khai hơn, an toàn hơn hoặc chạy nhanh hơn. Quyết định sử dụng cần dựa trên yêu cầu về hệ điều hành, mức cô lập, dữ liệu, phần cứng, hiệu năng và năng lực vận hành.

Bài học thuộc module DEVOPS_CONTAINERIZATION_FUNDAMENTALS — module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Vì vậy, khi đánh giá một ứng dụng, cần xem xét cả đặc điểm kỹ thuật của workload lẫn khả năng quản lý nó trong toàn bộ vòng đời triển khai.

## 2. Container đem lại lợi ích gì?

Một container được tạo từ image. Image chứa ứng dụng cùng các thư viện, runtime và tệp người dùng cần thiết để chạy ứng dụng. Image thường được tạo theo các layer có thể tái sử dụng và phân phối qua registry. Khi chạy, container là một hoặc nhiều tiến trình được runtime khởi tạo từ image, với cấu hình về filesystem, mạng, người dùng và tài nguyên.

Trên Linux, namespaces cung cấp các góc nhìn được cô lập cho tiến trình, mạng, mount, hostname và những tài nguyên khác. Cgroups giúp giới hạn hoặc theo dõi mức sử dụng CPU, bộ nhớ và một số tài nguyên hệ thống. Container thường dùng chung kernel của máy chủ; image không mang theo một kernel riêng như hệ điều hành khách của máy ảo.

Các đặc điểm đó đem lại một số lợi ích thực tế:

- **Môi trường nhất quán:** nhóm phát triển có thể đóng gói phiên bản runtime và thư viện cần thiết, giảm khác biệt giữa máy cá nhân, môi trường kiểm thử và máy chủ.
- **Triển khai có thể lặp lại:** cùng một phiên bản image có thể được kiểm thử, đưa lên registry và triển khai ở nhiều môi trường tương thích.
- **Quản lý vòng đời rõ ràng:** ứng dụng có thể được khởi tạo, dừng, thay thế, mở rộng hoặc quay lui theo phiên bản image.
- **Đóng gói phụ thuộc:** nhiều ứng dụng có yêu cầu phiên bản thư viện khác nhau có thể chạy trong các container riêng, giảm xung đột ở không gian người dùng.
- **Tự động hóa:** container phù hợp với pipeline CI/CD, môi trường kiểm thử tạm thời và nền tảng điều phối workload.

Những lợi ích này có điều kiện. Khả năng chạy cùng một image ở nhiều nơi vẫn phụ thuộc vào kiến trúc CPU, hệ điều hành và kernel tương thích, runtime, driver, quyền truy cập phần cứng, cấu hình mạng, dịch vụ bên ngoài và dữ liệu. Container cũng không tự thay thế việc quản lý cấu hình, secrets, lưu trữ, sao lưu, giám sát hay bảo mật máy chủ.

## 3. Những trường hợp phù hợp để sử dụng container

### 3.1. Ứng dụng cần chạy nhất quán qua nhiều môi trường

Đây là trường hợp điển hình. Một ứng dụng Java có thể cần một phiên bản JRE cụ thể; ứng dụng Python có thể phụ thuộc vào các package có phiên bản cố định; ứng dụng Node.js có thể cần một phiên bản runtime và thư viện native nhất định. Nếu mỗi môi trường tự cài đặt các thành phần này, khác biệt cấu hình có thể làm ứng dụng chạy tốt trên máy lập trình nhưng lỗi ở máy kiểm thử hoặc production.

Đóng gói runtime và thư viện vào image giúp giảm loại sai khác này. Pipeline có thể build image một lần, kiểm thử image đó rồi phát hành cùng một digest hoặc phiên bản bất biến sang các môi trường. Mỗi môi trường cung cấp cấu hình riêng thông qua biến môi trường, secret store, file cấu hình hoặc cơ chế cấu hình của nền tảng.

Container đặc biệt hữu ích khi:

- Nhiều thành viên cần một môi trường phát triển giống nhau.
- CI cần tạo môi trường sạch cho mỗi lần build hoặc kiểm thử.
- Ứng dụng có nhiều phụ thuộc hệ thống hoặc thư viện native cần cố định phiên bản.
- Nhóm cần truy vết chính xác image nào đã được kiểm thử và triển khai.

### 3.2. Dịch vụ có thể triển khai và mở rộng độc lập

Các API, web service, backend xử lý nghiệp vụ và worker nền thường có thể được đóng gói thành image riêng. Khi một dịch vụ có ranh giới triển khai rõ ràng, nhóm có thể phát hành phiên bản mới mà không cần đóng gói lại toàn bộ hệ thống. Nền tảng điều phối có thể tạo thêm hoặc thay thế các bản chạy theo nhu cầu tải.

Container phù hợp với mô hình này khi ứng dụng:

- Có thể khởi động và dừng theo quy trình xác định.
- Không phụ thuộc vào trạng thái cục bộ của một container cụ thể để duy trì hoạt động.
- Có thể nhận cấu hình và thông tin kết nối từ bên ngoài image.
- Có cơ chế kiểm tra tình trạng, ghi log và xử lý tín hiệu dừng phù hợp.
- Có thể chạy nhiều bản sao mà không gây xung đột dữ liệu hoặc xử lý trùng ngoài ý muốn.

Một ứng dụng không bắt buộc phải được chia thành microservice mới dùng được container. Một monolith vẫn có thể được đóng gói thành một image để chuẩn hóa build và triển khai. Việc tách monolith thành nhiều dịch vụ là quyết định kiến trúc riêng, không phải hệ quả bắt buộc của container hóa.

### 3.3. Workload stateless hoặc có trạng thái được quản lý rõ ràng

Các dịch vụ stateless là đối tượng thuận lợi cho việc thay thế và mở rộng container. Ví dụ, một API nhận yêu cầu, đọc dữ liệu từ cơ sở dữ liệu bên ngoài và trả kết quả có thể chạy trên nhiều bản sao. Nếu một container gặp lỗi, nền tảng có thể tạo bản thay thế mà không cần khôi phục dữ liệu nghiệp vụ từ filesystem tạm của container cũ.

Ứng dụng có trạng thái vẫn có thể chạy trong container, bao gồm cơ sở dữ liệu, hệ thống hàng đợi hoặc dịch vụ lưu trữ. Điều kiện là dữ liệu phải nằm trên volume hoặc hệ thống lưu trữ bền vững được quản lý phù hợp. Thiết kế còn phải giải quyết định danh volume, quyền truy cập, hiệu năng I/O, tính nhất quán, sao lưu, phục hồi, replication và quy trình nâng cấp. Không được coi writable layer của container là nơi lưu dữ liệu duy nhất cần giữ lại.

### 3.4. Pipeline CI/CD và môi trường kiểm thử tạm thời

Container cho phép pipeline tạo nhanh môi trường có phiên bản phụ thuộc xác định, chạy kiểm thử rồi hủy môi trường sau khi hoàn tất. Chẳng hạn, một pipeline có thể khởi động API cùng một cơ sở dữ liệu dùng riêng cho bộ kiểm thử tích hợp, nạp dữ liệu mẫu, chạy test và dọn các container sau đó.

Cách làm này hữu ích khi cần:

- Chạy cùng một bộ test trên nhiều phiên bản runtime hoặc cấu hình.
- Tránh để dữ liệu kiểm thử của lần chạy trước ảnh hưởng lần chạy sau.
- Kiểm thử image gần với image sẽ triển khai thực tế.
- Tạo môi trường review hoặc demo theo từng nhánh phát triển.

### 3.5. Tác vụ batch, worker và tiến trình chạy theo sự kiện

Các tác vụ có điểm bắt đầu và kết thúc rõ ràng thường phù hợp với container. Ví dụ gồm chuyển đổi tệp, xử lý dữ liệu theo lô, gửi thông báo theo hàng đợi, chạy migration có kiểm soát hoặc thực hiện tác vụ định kỳ. Image giúp cố định chương trình và phụ thuộc; nền tảng có thể cấp tài nguyên, khởi chạy tác vụ, thu thập log và kết thúc tiến trình khi hoàn thành.

Cần thiết kế để tác vụ có thể được retry an toàn, xử lý tín hiệu dừng, giới hạn thời gian chạy và tránh thực hiện lặp một thao tác không idempotent. Những yêu cầu này thuộc thiết kế workload và hệ thống phân phối tác vụ, không được giải quyết tự động chỉ bằng container.

### 3.6. Đóng gói ứng dụng cũ có phụ thuộc riêng

Một ứng dụng cũ có thể phụ thuộc vào phiên bản thư viện hoặc runtime khó cài đặt song song với ứng dụng khác trên cùng máy chủ. Container có thể gom các phụ thuộc ở không gian người dùng vào image riêng, giúp cô lập chúng khỏi các ứng dụng khác và tạo quy trình triển khai dễ lặp lại hơn.

Trước khi container hóa, cần kiểm tra ứng dụng có yêu cầu kernel module, quyền quản trị máy chủ, ghi dữ liệu trực tiếp vào các đường dẫn host, truy cập thiết bị đặc biệt hoặc dựa vào cơ chế khởi động của hệ điều hành hay không. Những phụ thuộc ở cấp máy chủ có thể khiến việc chuyển đổi cần thay đổi kiến trúc hoặc giữ workload trong máy ảo.

## 4. Những trường hợp không phù hợp hoặc cần cân nhắc kỹ

### 4.1. Ứng dụng cần kernel riêng hoặc quyền kiểm soát hệ điều hành ở mức máy chủ

Container thông thường dùng chung kernel của host. Vì vậy, nó không phải lựa chọn phù hợp nếu ứng dụng cần:

- Chạy một kernel khác với kernel của máy chủ.
- Tải kernel module riêng hoặc thay đổi kernel của máy.
- Điều khiển trực tiếp các thiết lập kernel mà runtime không cho phép.
- Cần một hệ điều hành khách với cấu hình khởi động và quản trị riêng.

Trong các trường hợp này, máy ảo thường phù hợp hơn vì mỗi VM có kernel và hệ điều hành khách riêng. Nếu ứng dụng cần toàn quyền truy cập phần cứng hoặc độ trễ cực thấp, triển khai trực tiếp trên máy vật lý cũng có thể cần được đánh giá.

### 4.2. Ranh giới tin cậy yêu cầu mức cô lập mạnh hơn

Container tạo ra ranh giới cô lập hữu ích, nhưng các container thông thường vẫn chia sẻ kernel host. Nếu phải chạy mã không đáng tin cậy từ nhiều khách hàng hoặc nhiều bên không cùng mức tin cậy trên một hạ tầng, một lỗ hổng kernel có thể ảnh hưởng đến ranh giới giữa workload và host.

Điều này không có nghĩa container không thể được bảo vệ. Có thể giảm rủi ro bằng cách chạy non-root, bỏ Linux capabilities không cần thiết, giới hạn syscall bằng seccomp, áp dụng SELinux hoặc AppArmor, dùng filesystem chỉ đọc khi có thể, giới hạn tài nguyên và tránh chế độ privileged. Tuy nhiên, nếu yêu cầu cô lập là một ranh giới bảo mật cứng giữa các tenant, nên cân nhắc VM, microVM hoặc runtime sandbox như gVisor hay Kata Containers, tùy nền tảng và mô hình đe dọa.

### 4.3. Ứng dụng có trạng thái nhưng chưa có chiến lược lưu trữ bền vững

Một ứng dụng ghi tệp người dùng, dữ liệu giao dịch hoặc trạng thái xử lý vào filesystem ghi được của container có thể mất dữ liệu khi container bị xóa và tạo lại. Nếu hệ thống chưa có volume, object storage hoặc dịch vụ dữ liệu bên ngoài, container hóa có thể làm lộ rõ rủi ro mất dữ liệu.

Đây là vấn đề thiết kế lưu trữ, không phải lệnh cấm chạy ứng dụng stateful trong container. Chỉ nên triển khai sau khi xác định dữ liệu nào cần tồn tại qua vòng đời container, cách gắn volume, quyền sở hữu tệp, sao lưu, phục hồi, replication và quy trình cập nhật phiên bản. Với hệ thống dữ liệu quan trọng, cần thử nghiệm phục hồi thực tế thay vì chỉ xác nhận rằng volume đã được gắn.

### 4.4. Workload phụ thuộc sâu vào phần cứng hoặc yêu cầu hiệu năng đặc biệt

Một số ứng dụng cần GPU, thiết bị chuyên dụng, driver riêng, truy cập USB, cấu hình NUMA, huge pages, CPU pinning hoặc đặc tính real-time. Container vẫn có thể hỗ trợ một số workload như vậy nếu host, driver, runtime và nền tảng điều phối được cấu hình tương ứng. Tuy nhiên, container không tự cung cấp driver hay loại bỏ chi phí truy cập phần cứng.

Nếu workload nhạy với độ trễ, thông lượng I/O hoặc jitter, cần đo trên cấu hình triển khai thực tế và so sánh với chạy trực tiếp trên host hoặc VM. Khi lợi ích đóng gói không bù được độ phức tạp về thiết bị, driver và hiệu năng, triển khai trên máy vật lý hoặc một nền tảng chuyên dụng có thể hợp lý hơn.

### 4.5. Ứng dụng desktop hoặc phụ thuộc phiên làm việc tương tác

Ứng dụng giao diện đồ họa có thể chạy trong container, nhưng thường cần kết nối display server, âm thanh, thiết bị nhập, session người dùng và cơ chế truyền hình ảnh. Việc cấu hình và hỗ trợ các thành phần này có thể phức tạp hơn cài đặt ứng dụng theo cách thông thường hoặc sử dụng desktop ảo hóa.

Container vẫn có thể hữu ích cho một số tác vụ đồ họa hoặc môi trường phát triển có yêu cầu đặc biệt. Cần xác định rõ mục tiêu là đóng gói tiến trình, phân phối môi trường, hay cung cấp cả một desktop tương tác; ba mục tiêu này có yêu cầu vận hành khác nhau.

### 4.6. Ứng dụng nhỏ, ổn định và không có nhu cầu triển khai lặp lại

Với một chương trình nhỏ chạy trên một máy, ít phụ thuộc, ít thay đổi và đã được vận hành ổn định bằng package hệ điều hành hoặc service manager, việc thêm registry, quy trình build image, runtime container, quét image, giám sát và quản lý lưu trữ có thể tạo thêm chi phí mà không đem lại lợi ích tương xứng.

Nếu nhóm chưa có nhu cầu chuẩn hóa môi trường, cô lập phụ thuộc, mở rộng workload hoặc tự động hóa triển khai, có thể giữ cách triển khai hiện tại. Nên đánh giá lại khi số môi trường, số phiên bản, tần suất phát hành hoặc độ phức tạp phụ thuộc tăng lên.

### 4.7. Phần mềm bị giới hạn bởi hỗ trợ của nhà cung cấp hoặc giấy phép

Một số sản phẩm thương mại chỉ được nhà cung cấp hỗ trợ trên hệ điều hành, máy ảo hoặc cấu hình phần cứng cụ thể. Điều khoản giấy phép cũng có thể tính theo máy chủ, socket, core hoặc instance theo cách khác khi chạy trong container. Trước khi container hóa, cần xác nhận ma trận hỗ trợ, cách cấp phép, yêu cầu audit và quy trình hỗ trợ sự cố. Một giải pháp chạy được về mặt kỹ thuật chưa chắc được nhà cung cấp hỗ trợ trong môi trường production.

## 5. So sánh container, máy ảo và triển khai trực tiếp

| Tiêu chí | Container thông thường | Máy ảo (VM) | Máy vật lý (bare metal) |
|---|---|---|---|
| Kernel | Dùng chung kernel host | Có kernel của hệ điều hành khách | Dùng kernel của hệ điều hành cài trực tiếp |
| Đơn vị đóng gói | Ứng dụng và phụ thuộc ở không gian người dùng | Máy tính ảo với hệ điều hành khách và ứng dụng | Hệ điều hành và ứng dụng trên máy thật |
| Mức cô lập mặc định | Cô lập tiến trình và tài nguyên; chia sẻ kernel | Ranh giới ảo hóa phần cứng và kernel riêng | Phụ thuộc vào cấu hình hệ điều hành và phân quyền |
| Chi phí tài nguyên | Thường thấp, khởi chạy nhanh | Thường cao hơn do cần hệ điều hành khách | Không có lớp hypervisor bắt buộc, nhưng phụ thuộc cách phân chia workload |
| Kiểm soát kernel | Hạn chế bởi kernel host | Có thể chọn và quản trị kernel khách | Kiểm soát kernel đang chạy trên máy |
| Phù hợp khi | Cần đóng gói ứng dụng, lặp lại triển khai và mở rộng workload | Cần hệ điều hành riêng, tương thích cũ hoặc ranh giới cô lập mạnh hơn | Cần kiểm soát phần cứng trực tiếp hoặc đặc tính hiệu năng chuyên biệt |

Không có lựa chọn nào luôn tốt hơn. Một hệ thống có thể kết hợp cả ba: VM cung cấp ranh giới hạ tầng, container đóng gói các dịch vụ bên trong VM, còn một workload chuyên biệt chạy trực tiếp trên máy vật lý. Cần chọn theo yêu cầu của từng workload và chính sách vận hành.

## 6. Ví dụ đánh giá theo tình huống

| Tình huống | Đánh giá | Lý do và điều kiện |
|---|---|---|
| API web stateless, được build và phát hành thường xuyên | Phù hợp | Image giúp chuẩn hóa runtime; có thể chạy nhiều bản sao và thay thế từng bản. Cần đưa cấu hình và dữ liệu ra ngoài container. |
| Pipeline cần chạy test tích hợp với database tạm thời | Phù hợp | Có thể tạo môi trường riêng, lặp lại được và hủy sau khi test. Cần cô lập dữ liệu và cổng mạng giữa các lần chạy. |
| Worker xử lý message từ queue | Phù hợp | Có thể đóng gói phụ thuộc và mở rộng theo tải. Cần xử lý retry, shutdown và message trùng một cách an toàn. |
| Monolith cũ phụ thuộc phiên bản thư viện cố định | Có thể phù hợp | Image giúp đóng gói phụ thuộc. Cần kiểm tra ghi tệp, tiến trình con, quyền host và yêu cầu khởi động hệ điều hành. |
| Database cần lưu dữ liệu lâu dài | Có điều kiện | Chạy được trong container nếu có storage bền vững, backup, restore, giám sát và quy trình nâng cấp đáng tin cậy. |
| Phần mềm cần nạp kernel module riêng | Thường không phù hợp | Container dùng kernel host; cân nhắc VM hoặc máy vật lý theo yêu cầu. |
| Nền tảng chạy mã tùy ý do khách hàng gửi lên | Cần ranh giới bổ sung | Đánh giá VM, microVM hoặc sandbox runtime cùng các biện pháp hardening và cô lập tenant. |
| Một tiện ích nhỏ chạy ổn định trên một máy, ít thay đổi | Lợi ích có thể thấp | Chi phí xây dựng và vận hành chuỗi container có thể lớn hơn lợi ích thu được. |

### Ví dụ: API stateless và dữ liệu nằm ngoài container

Giả sử một nhóm triển khai API quản lý đơn hàng. API được đóng gói cùng runtime vào image; thông tin kết nối database, khóa truy cập và cấu hình môi trường được cấp khi chạy. Database được vận hành như một dịch vụ dữ liệu riêng. Các bản sao API không lưu trạng thái nghiệp vụ trong filesystem cục bộ, vì vậy có thể thay thế hoặc mở rộng mà không làm mất đơn hàng.

Đây là trường hợp phù hợp vì image có thể được kiểm thử và triển khai nhất quán, các bản sao có thể được quản lý độc lập, còn dữ liệu có vòng đời riêng. Nhóm vẫn phải thiết kế migration tương thích, quản lý secrets, health check, giới hạn tài nguyên, log, giám sát và khả năng quay lui.

### Ví dụ: ứng dụng ghi dữ liệu vào thư mục cục bộ

Giả sử một ứng dụng cũ lưu tệp tải lên tại /var/app/uploads bên trong container. Khi container bị thay thế, các tệp trong writable layer có thể biến mất. Trước khi triển khai, nhóm cần chuyển dữ liệu sang object storage hoặc gắn volume bền vững và xác định chính sách backup, restore, quyền truy cập cũng như chia sẻ dữ liệu giữa nhiều bản sao.

Nếu ứng dụng còn giả định rằng chỉ có một tiến trình ghi, việc tăng số bản sao có thể tạo ra xung đột. Container hóa riêng lẻ không giải quyết được giả định đó; cần thay đổi cách lưu trữ hoặc giới hạn mô hình triển khai phù hợp.

## 7. Quy trình ra quyết định

Có thể đánh giá một workload qua các bước sau:

1. **Xác định mục tiêu:** cần môi trường nhất quán, phát hành độc lập, mở rộng, cô lập phụ thuộc hay tạo môi trường CI tạm thời? Nếu không có nhu cầu rõ ràng, lợi ích container có thể không đủ lớn.
2. **Kiểm tra tương thích:** ứng dụng cần kernel, kiến trúc CPU, driver, thiết bị hoặc quyền hệ thống nào? Những yêu cầu đó có được host và runtime hỗ trợ không?
3. **Xác định ranh giới tin cậy:** workload chạy bởi ai, mã có đáng tin cậy không, các tenant có cần cách ly mạnh không? Chọn container thông thường, sandbox hay VM theo mô hình đe dọa.
4. **Thiết kế dữ liệu và cấu hình:** dữ liệu nào phải tồn tại sau khi container bị xóa? Secret được cấp bằng cách nào? Log và file cấu hình được đưa ra ngoài image ra sao?
5. **Đánh giá hiệu năng và tài nguyên:** đo CPU, bộ nhớ, I/O, mạng và độ trễ trên môi trường gần production; đặt giới hạn và quan sát mức sử dụng thực tế.
6. **Tính chi phí vận hành:** nhóm có registry, quy trình build và quét image, cập nhật base image, quản lý runtime, giám sát, backup và xử lý sự cố không?
7. **Thử nghiệm một workload đại diện:** kiểm tra build, deploy, restart, thay thế container, mất kết nối, phục hồi dữ liệu, nâng cấp và rollback trước khi mở rộng áp dụng.

## 8. Điều kiện cần có khi quyết định container hóa

Khi container là lựa chọn phù hợp, cần chuẩn bị các điều kiện vận hành sau:

- **Image có thể truy vết:** cố định phiên bản base image và phụ thuộc; gắn tag có ý nghĩa, lưu digest để xác định chính xác image đã phát hành.
- **Cấu hình tách khỏi image:** không đóng gói secret hoặc dữ liệu môi trường vào layer; cấp cấu hình khi chạy qua cơ chế được quản lý.
- **Quyền tối thiểu:** chạy bằng user không phải root khi có thể, bỏ capability không cần, tránh privileged và chỉ mount những đường dẫn cần thiết.
- **Tài nguyên có giới hạn:** đặt giới hạn CPU và bộ nhớ phù hợp; theo dõi tình trạng throttling, OOM và mức sử dụng thực tế.
- **Dữ liệu có vòng đời riêng:** dùng volume hoặc dịch vụ lưu trữ phù hợp; kiểm thử backup và restore; không phụ thuộc vào writable layer cho dữ liệu quan trọng.
- **Quan sát được:** xuất log theo cách nền tảng thu thập được; cung cấp health check, metrics và thông tin phục vụ truy vết.
- **Vòng đời rõ ràng:** xử lý tín hiệu dừng, đóng kết nối, hoàn tất hoặc hủy tác vụ đúng cách; có chiến lược rollout và rollback.
- **Host được bảo trì:** cập nhật kernel, runtime, driver và cấu hình bảo mật; quét image và cập nhật các phụ thuộc có lỗ hổng.

Những biện pháp này không biến container thành ranh giới bảo mật tuyệt đối. Mức an toàn phụ thuộc vào kernel, runtime, cấu hình host, quyền được cấp, nguồn gốc image và cách workload tương tác với các dịch vụ khác.

## 9. Kết luận

Container thường là lựa chọn tốt cho ứng dụng cần môi trường nhất quán, đóng gói phụ thuộc, triển khai tự động, thay thế nhanh hoặc mở rộng theo tải. Chúng cũng hữu ích cho CI/CD, worker và nhiều ứng dụng cũ có thể chuyển các phụ thuộc hệ thống vào không gian người dùng của image.

Cần cân nhắc VM, máy vật lý hoặc mô hình sandbox khi workload cần kernel riêng, quyền kiểm soát hệ điều hành, truy cập phần cứng đặc biệt hoặc ranh giới tin cậy mạnh. Với ứng dụng stateful, container vẫn có thể phù hợp nếu dữ liệu được lưu trữ bền vững và có quy trình sao lưu, phục hồi rõ ràng. Với ứng dụng nhỏ và ổn định, chi phí vận hành container có thể vượt quá lợi ích.

Quyết định đúng bắt đầu từ yêu cầu của workload và kết thúc bằng một thử nghiệm triển khai có thể kiểm chứng. Container là một cách đóng gói và vận hành ứng dụng; hiệu quả của nó phụ thuộc vào thiết kế dữ liệu, bảo mật, tài nguyên và quy trình triển khai đi kèm.
