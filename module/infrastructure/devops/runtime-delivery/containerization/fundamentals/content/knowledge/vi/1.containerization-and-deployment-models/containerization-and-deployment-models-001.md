# Bài toán đóng gói ứng dụng và sự khác biệt giữa các môi trường

Một ứng dụng có thể chạy ổn định trên máy của lập trình viên nhưng lại lỗi khi chuyển sang máy kiểm thử hoặc máy chủ production. Nguyên nhân thường không nằm riêng trong mã nguồn. Mỗi môi trường có thể dùng phiên bản runtime, thư viện hệ thống, biến cấu hình, quyền truy cập, kiến trúc CPU, mạng và cách lưu trữ khác nhau. Nếu chỉ chuyển mã nguồn hoặc một tệp thực thi sang máy đích, nhóm triển khai vẫn phải tái tạo đúng những điều kiện mà ứng dụng cần.

Đóng gói ứng dụng giải quyết bài toán này bằng cách mô tả và gom các thành phần cần thiết thành một tạo phẩm có thể phân phối. Container image là một cách đóng gói phổ biến: image chứa filesystem và cấu hình cần để khởi chạy ứng dụng, còn container là một tiến trình đang chạy từ image đó. Khi học module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học sẽ tìm hiểu cách image, layers và runtime phối hợp với namespaces và cgroups để đóng gói, cô lập ứng dụng; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Vì sao ứng dụng chạy khác nhau giữa các môi trường?

Hãy hình dung một dịch vụ chạy tốt trên máy phát triển. Khi triển khai lên máy chủ, ứng dụng không khởi động được vì máy chủ có Java phiên bản cũ hơn. Sau khi nâng Java, ứng dụng khởi động nhưng không kết nối được cơ sở dữ liệu vì địa chỉ máy chủ khác. Khi sửa địa chỉ, ứng dụng lại không ghi được tệp vì thư mục trên máy chủ có quyền truy cập khác.

Đây là biểu hiện của sự khác biệt môi trường. Một môi trường chạy ứng dụng bao gồm nhiều yếu tố:

| Yếu tố | Ví dụ khác biệt | Hậu quả có thể gặp |
|---|---|---|
| Hệ điều hành và thư viện hệ thống | Phiên bản Linux, thư viện native, chứng chỉ CA | Thiếu thư viện, lỗi nạp tệp hoặc lỗi TLS |
| Runtime và ngôn ngữ | Java, Node.js, Python hoặc .NET khác phiên bản | Không tương thích bytecode, API hoặc cú pháp |
| Dependency của ứng dụng | Phiên bản thư viện khác nhau | Hành vi thay đổi hoặc lỗi khi chạy |
| Cấu hình | URL dịch vụ, cổng, profile, locale, múi giờ | Kết nối nhầm dịch vụ hoặc xử lý dữ liệu sai |
| Hệ thống tệp và quyền | Đường dẫn, phân biệt chữ hoa/chữ thường, UID/GID | Không tìm thấy tệp hoặc không có quyền đọc/ghi |
| Mạng và dịch vụ bên ngoài | DNS, firewall, proxy, database, API | Timeout, từ chối kết nối hoặc lỗi xác thực |
| Phần cứng và kiến trúc | CPU x86-64 so với ARM64, dung lượng RAM | Image không tương thích hoặc ứng dụng thiếu tài nguyên |
| Kernel và chính sách bảo mật | Phiên bản kernel, giới hạn tiến trình, quyền hệ thống | Hành vi runtime khác nhau hoặc thao tác bị chặn |

Các môi trường thường gặp có mục đích khác nhau:

- **Development (dev):** ưu tiên tốc độ phản hồi và khả năng gỡ lỗi. Nhà phát triển có thể dùng dữ liệu giả, bật log chi tiết và chạy các dịch vụ phụ trợ trên máy cá nhân.
- **Testing/QA:** kiểm tra chức năng và tích hợp trong điều kiện gần với triển khai thật. Môi trường này cần dữ liệu và cấu hình kiểm thử được kiểm soát.
- **Staging:** mô phỏng production để kiểm tra lần cuối, chẳng hạn cấu hình mạng, TLS, migration và quy trình phát hành.
- **Production (prod):** phục vụ người dùng thật. Tính sẵn sàng, bảo mật, khả năng quan sát, sao lưu và phục hồi được đặt lên hàng đầu.

Không nhất thiết mọi môi trường phải có cấu hình giống hệt nhau. Dev có thể dùng database riêng và prod dùng cụm database được quản lý. Điều cần kiểm soát là phần mềm được triển khai phải có thể dự đoán được, còn khác biệt cấu hình phải được khai báo rõ ràng và quản lý có chủ đích.

## 2. Đóng gói ứng dụng cần bao gồm những gì?

Mã nguồn chỉ là đầu vào để tạo ra ứng dụng. Để khởi chạy được trên một máy khác, thường cần xác định ít nhất các thành phần sau:

1. **Tạo phẩm ứng dụng:** tệp JAR, binary, gói web, hoặc mã nguồn đã biên dịch.
2. **Runtime:** môi trường thực thi phù hợp, ví dụ JRE, Node.js runtime hoặc Python interpreter.
3. **Dependency:** thư viện mà ứng dụng sử dụng, bao gồm cả dependency ở cấp hệ điều hành nếu có.
4. **Cấu trúc và lệnh khởi chạy:** thư mục làm việc, đường dẫn tệp, cổng, tham số và tiến trình chính.
5. **Cấu hình triển khai:** tên môi trường, endpoint, feature flag và các giá trị thay đổi theo môi trường.
6. **Quyền và danh tính tiến trình:** người dùng hệ điều hành, quyền đọc/ghi và quyền truy cập tài nguyên.
7. **Dữ liệu và dịch vụ bên ngoài:** database, object storage, message broker, DNS và các API mà ứng dụng cần gọi.

Không phải tất cả các thành phần này đều nên nằm trong cùng một gói. Mã ứng dụng, runtime và thư viện phù hợp để đóng gói cùng nhau. Mật khẩu, khóa API, dữ liệu người dùng và cấu hình riêng của từng môi trường cần được cấp vào lúc chạy từ hệ thống quản lý cấu hình hoặc secret. Database và dữ liệu bền vững thường được vận hành bên ngoài vòng đời của container.

Một gói triển khai tốt cần có các đặc tính:

- **Có thể tái tạo:** cùng một đầu vào và quy trình build tạo ra tạo phẩm có thể kiểm tra và truy vết.
- **Có phiên bản:** mỗi bản phát hành có tag hoặc digest xác định, không phụ thuộc vào một tên tag có thể bị ghi đè.
- **Có thể phân phối:** tạo phẩm được lưu trong kho phù hợp và máy đích có thể tải về.
- **Có thể cấu hình khi chạy:** cùng một tạo phẩm có thể hoạt động ở nhiều môi trường với cấu hình tương ứng.
- **Có thể quan sát và phục hồi:** biết phiên bản nào đang chạy, đọc được log/health status và có cách quay về phiên bản trước.

## 3. Các mô hình triển khai phổ biến

Đóng gói và triển khai là hai quyết định liên quan nhưng khác nhau. Đóng gói xác định ứng dụng cùng những gì nó cần để chạy. Mô hình triển khai xác định ứng dụng chạy ở đâu, được cô lập và cấp tài nguyên như thế nào.

| Mô hình | Cách hoạt động | Ưu điểm | Điểm cần cân nhắc |
|---|---|---|---|
| Máy vật lý (bare metal) | Ứng dụng chạy trực tiếp trên hệ điều hành của máy chủ | Truy cập phần cứng trực tiếp, ít lớp ảo hóa | Cấp phát và cô lập ứng dụng khó linh hoạt; các ứng dụng có thể xung đột dependency |
| Máy ảo (VM) | Hypervisor cung cấp máy tính ảo với hệ điều hành khách riêng | Cô lập mạnh ở cấp máy, có kernel riêng, hỗ trợ nhiều hệ điều hành | Tốn tài nguyên cho mỗi hệ điều hành khách; khởi động và quản lý thường nặng hơn |
| Container | Runtime khởi chạy tiến trình được cô lập trên kernel của host | Nhẹ, khởi chạy nhanh, thuận tiện đóng gói và mở rộng | Chia sẻ kernel host; cần cấu hình quyền và ranh giới bảo mật cẩn thận |
| Nền tảng điều phối container | Hệ thống như Kubernetes quản lý nhiều container trên một cụm máy | Tự động triển khai, phục hồi, mở rộng và phân phối tải | Cần vận hành thêm control plane, networking, storage và chính sách cụm |
| Serverless/container platform được quản lý | Nhà cung cấp quản lý phần lớn hạ tầng chạy; người dùng cung cấp code hoặc image | Giảm công việc quản lý máy chủ, có thể tự động co giãn | Phụ thuộc giới hạn nền tảng, mô hình tính phí và cách tích hợp của nhà cung cấp |

Các mô hình này có thể kết hợp. Một container thường chạy bên trong VM trên nền tảng cloud. VM cung cấp ranh giới máy ảo và kernel; container runtime bên trong VM tiếp tục cô lập từng tiến trình ứng dụng. Vì vậy, lựa chọn container không đồng nghĩa phải bỏ VM.

## 4. Container image giải quyết bài toán đóng gói như thế nào?

Container image là một gói bất biến dùng làm khuôn để tạo container. Image thường chứa:

- filesystem cơ sở, chẳng hạn một base image tối giản;
- runtime và thư viện cần thiết;
- mã hoặc binary của ứng dụng;
- metadata như lệnh mặc định, thư mục làm việc và cổng dự kiến.

Image thường được tổ chức thành nhiều **layer**. Một layer biểu diễn phần thay đổi của filesystem. Các image có thể dùng chung layer nền, giúp giảm lượng dữ liệu cần lưu và truyền tải. Khi build lại, hệ thống có thể tái sử dụng những layer không thay đổi để tăng tốc quá trình build.

Ví dụ, một ứng dụng Java đã được build thành **app.jar** có thể được đóng gói bằng Dockerfile sau:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong ví dụ này:

- **FROM** chọn image nền có Java Runtime Environment phù hợp.
- **WORKDIR** đặt thư mục làm việc bên trong image.
- **COPY** đưa tạo phẩm ứng dụng vào image.
- **EXPOSE** khai báo cổng mà ứng dụng dự kiến lắng nghe; chỉ thị này không tự mở cổng ra máy host.
- **ENTRYPOINT** xác định tiến trình chính được chạy khi tạo container.

Có thể build và chạy image bằng các lệnh:

~~~bash
docker build -t orders-api:1.0.0 .
docker run --rm -p 8080:8080 orders-api:1.0.0
~~~

Lệnh **docker build** tạo image có tag **orders-api:1.0.0**. Lệnh **docker run** tạo và khởi chạy container từ image đó; **-p 8080:8080** ánh xạ cổng 8080 của máy host tới cổng 8080 trong container. Nếu ứng dụng cần URL database hoặc cấu hình khác, có thể truyền giá trị phù hợp lúc chạy, ví dụ qua biến môi trường. Không nên đưa mật khẩu hay khóa bí mật vào Dockerfile hoặc image.

Một container đang chạy là một instance được tạo từ image. Có thể tạo nhiều container từ cùng một image, mỗi container có trạng thái tiến trình và lớp ghi riêng. Khi container bị xóa, dữ liệu chỉ tồn tại trong lớp ghi của nó có thể mất; dữ liệu cần giữ lâu dài nên được đặt trên volume hoặc dịch vụ lưu trữ bên ngoài.

## 5. Container cô lập ứng dụng bằng cách nào?

Container không phải là một máy ảo đầy đủ. Trên Linux, container dựa vào các cơ chế của kernel để giới hạn những gì một tiến trình nhìn thấy và sử dụng:

- **Namespaces** tạo các góc nhìn được cô lập cho tiến trình, mạng, mount, hostname, IPC và user. Ví dụ, process namespace giúp tiến trình trong container có không gian PID riêng; network namespace cung cấp ngăn xếp mạng riêng.
- **cgroups (control groups)** nhóm tiến trình và theo dõi hoặc giới hạn việc sử dụng tài nguyên như CPU, bộ nhớ và I/O.
- **Capabilities, seccomp và cơ chế kiểm soát truy cập** có thể thu hẹp các thao tác hệ thống mà tiến trình được phép thực hiện.
- **Container runtime** chịu trách nhiệm tạo và quản lý môi trường chạy container từ image, phối hợp với kernel và các thành phần hệ thống liên quan.

Do container dùng chung kernel với host, nó không mang theo một kernel riêng như VM. Điều này giúp container nhẹ và khởi động nhanh. Đổi lại, kernel và cấu hình bảo mật của host trở thành một phần quan trọng của ranh giới an toàn. Container cần chạy với quyền tối thiểu, tránh mount socket quản trị hoặc thư mục nhạy cảm nếu không có lý do rõ ràng, và cần cập nhật runtime cùng host.

## 6. Container và máy ảo khác nhau ở đâu?

| Tiêu chí | Container | Máy ảo |
|---|---|---|
| Đơn vị cô lập | Tiến trình và các tài nguyên được kernel giới hạn | Một máy tính ảo với phần cứng ảo |
| Kernel | Dùng chung kernel của host | Mỗi VM có kernel của hệ điều hành khách |
| Nội dung đóng gói | Image chứa filesystem, ứng dụng, runtime và metadata | VM image thường chứa cả hệ điều hành khách và ứng dụng |
| Khởi động | Thường khởi động tiến trình nhanh | Thường cần boot hệ điều hành khách |
| Mật độ triển khai | Thường chạy được nhiều workload hơn trên cùng tài nguyên | Mỗi VM cần tài nguyên cho hệ điều hành khách |
| Khả năng chạy hệ điều hành | Bị ràng buộc bởi kernel và nền tảng host | Có thể chạy hệ điều hành khách khác với host nếu hypervisor hỗ trợ |
| Ranh giới bảo mật | Dựa trên cơ chế cô lập của kernel và cấu hình runtime | Có ranh giới hypervisor và kernel riêng của VM |
| Trường hợp phù hợp | Dịch vụ cần đóng gói nhất quán, triển khai nhanh, mở rộng linh hoạt | Workload cần kernel riêng, hệ điều hành riêng hoặc ranh giới VM |

Không nên xem container là VM nhỏ. Container chủ yếu đóng gói và cô lập tiến trình; VM ảo hóa một máy tính. Trong hệ thống thực tế, hai công nghệ thường bổ trợ nhau: VM cô lập nhóm workload ở cấp máy, còn container chuẩn hóa cách đóng gói và chạy từng ứng dụng.

## 7. Giữ nhất quán giữa dev, staging và production

Một quy trình triển khai container đáng tin cậy thường áp dụng nguyên tắc **build một lần, triển khai nhiều môi trường**:

1. Lấy mã nguồn từ một revision xác định và chạy kiểm thử.
2. Build image trong pipeline với dependency và base image có phiên bản rõ ràng.
3. Quét image để phát hiện lỗ hổng, tạo thông tin nguồn gốc hoặc SBOM nếu quy trình yêu cầu, rồi đẩy image lên registry.
4. Triển khai image vào dev hoặc testing và kiểm tra hành vi tích hợp.
5. Đưa chính image đã kiểm tra sang staging rồi production. Dùng digest để xác định chính xác nội dung image, tránh việc một tag bị cập nhật âm thầm giữa các lần triển khai.
6. Cấp cấu hình và secret riêng cho từng môi trường khi container khởi chạy.
7. Theo dõi health check, log, metrics và cảnh báo; nếu bản phát hành có vấn đề, triển khai lại phiên bản image trước đó.

Để quy trình này hiệu quả, cần quản lý rõ các khác biệt còn lại:

- **Cấu hình:** tách endpoint, tên môi trường, feature flag và tham số vận hành khỏi image. Dùng cơ chế cấu hình phù hợp với nền tảng triển khai.
- **Secret:** lấy mật khẩu, token và chứng thư từ secret manager hoặc cơ chế secret của nền tảng. Không commit vào repository, không ghi vào image và tránh in ra log.
- **Dependency:** khóa phiên bản thư viện và base image; cập nhật có chủ đích, kiểm thử trước khi phát hành.
- **Kiến trúc:** xác định image hỗ trợ **amd64**, **arm64** hay nhiều nền tảng. Kiểm tra image và ứng dụng trên kiến trúc mục tiêu.
- **Dữ liệu:** lưu dữ liệu bền vững bên ngoài vòng đời container; quản lý backup, restore và migration độc lập với việc thay container.
- **Tài nguyên:** đặt giới hạn và yêu cầu CPU/bộ nhớ phù hợp để một container không chiếm hết tài nguyên host.
- **Quyền:** ưu tiên chạy bằng user không phải root, cấp quyền tối thiểu và chỉ mở cổng cần thiết.
- **Mạng:** xác định rõ cổng lắng nghe, cổng được publish, DNS, network policy và quyền truy cập giữa các dịch vụ.

Image giống nhau giúp giảm khác biệt do quá trình cài đặt ứng dụng, nhưng không tự làm cho mọi môi trường giống hệt nhau. Kernel, kiến trúc CPU, cấu hình mạng, quyền của nền tảng, dữ liệu và các dịch vụ bên ngoài vẫn có thể khác. Vì vậy, cần kiểm thử trên môi trường đại diện cho production và quan sát ứng dụng sau khi triển khai.

## 8. Chọn mô hình phù hợp với bài toán

Khi chọn cách triển khai, hãy bắt đầu từ yêu cầu vận hành:

- Nếu cần kiểm soát trực tiếp phần cứng hoặc chạy workload đặc thù, máy vật lý có thể phù hợp.
- Nếu cần kernel riêng, hệ điều hành khách khác biệt hoặc ranh giới máy ảo rõ ràng, cân nhắc VM.
- Nếu cần đóng gói ứng dụng nhất quán, khởi chạy nhanh và mở rộng theo dịch vụ, container thường là lựa chọn phù hợp.
- Nếu có nhiều container cần lịch chạy, tự phục hồi, cân bằng tải và rollout có kiểm soát, cân nhắc nền tảng điều phối.
- Nếu muốn giảm công việc quản lý cụm và workload phù hợp với giới hạn dịch vụ, có thể dùng nền tảng container hoặc serverless được quản lý.

Quyết định còn phụ thuộc vào năng lực vận hành, chi phí, yêu cầu tuân thủ, mức độ nhạy cảm của workload và hệ sinh thái hiện có. Không có một mô hình tối ưu cho mọi ứng dụng. Một hệ thống có thể dùng VM cho thành phần cần kernel riêng, container cho các dịch vụ ứng dụng và dịch vụ managed cho database.

## 9. Checklist trước khi phát hành

Trước khi đưa một ứng dụng đã container hóa vào môi trường dùng thật, hãy kiểm tra:

- Image có tag phiên bản rõ ràng và có thể truy xuất chính xác bằng digest.
- Runtime, dependency và base image có phiên bản được kiểm soát.
- Lệnh khởi chạy, thư mục làm việc, cổng và health check phù hợp.
- Cấu hình theo môi trường được cấp lúc chạy; image không chứa secret.
- Container chạy với quyền tối thiểu và giới hạn tài nguyên phù hợp.
- Dữ liệu cần lưu lâu dài nằm trên volume hoặc dịch vụ lưu trữ bền vững.
- Quy tắc mạng chỉ cho phép các kết nối cần thiết.
- Image đã được kiểm tra lỗ hổng theo quy trình của nhóm.
- Có log, metrics, cảnh báo và hướng dẫn xử lý khi tiến trình lỗi.
- Có thể quay lại image đã phát hành trước đó và có quy trình phục hồi dữ liệu tương ứng.

## Kết luận

Bài toán đóng gói xuất hiện vì mã nguồn không mô tả đầy đủ môi trường mà ứng dụng cần để chạy. Các mô hình như máy vật lý, VM, container và nền tảng được quản lý cung cấp những mức trừu tượng, cô lập và trách nhiệm vận hành khác nhau. Container image giúp chuẩn hóa filesystem, runtime, dependency và lệnh khởi chạy thành một tạo phẩm có thể phân phối; container runtime dùng cơ chế kernel như namespaces và cgroups để chạy tiến trình trong giới hạn xác định. Khi kết hợp image bất biến với cấu hình ngoài, quản lý secret, lưu trữ bền vững, kiểm thử và quy trình phát hành có thể truy vết, nhóm phát triển giảm được lỗi do khác biệt môi trường và triển khai ứng dụng ổn định hơn.
