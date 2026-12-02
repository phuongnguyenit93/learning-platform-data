# Điểm có thể gây tác động trong bề mặt tấn công

Bề mặt tấn công (*attack surface*) là tập hợp những tài sản, giao diện, danh tính, cấu hình và luồng kết nối mà qua đó một tác nhân có thể tương tác với hệ thống và tạo ra ảnh hưởng. Khi phân tích bề mặt tấn công, câu hỏi quan trọng không chỉ là “hệ thống có những cổng nào đang mở?” mà còn là “điểm nào có thể bị tác động, tác động đó lan đến đâu và hậu quả đối với dữ liệu hoặc hoạt động kinh doanh là gì?”.

Trong thiết kế bảo mật, **điểm có thể gây tác động** là một vị trí hoặc bước trong hệ thống mà việc truy cập, gửi dữ liệu, thay đổi cấu hình hay sử dụng quyền tại đó có thể làm thay đổi trạng thái hoặc hành vi của tài sản. Điểm này có thể là một API công khai, một tài khoản quản trị, một quyền IAM, một máy chủ build, một webhook của đối tác hoặc một quy tắc mạng. Nó không nhất thiết phải là một lỗ hổng đã được xác nhận. Một điểm có thể gây tác động vẫn cần được quản lý ngay cả khi hiện tại nó được bảo vệ tốt.

Phạm vi của bài học bao gồm ứng dụng, API, hạ tầng cloud, danh tính, mạng và chuỗi cung ứng phần mềm. Mục tiêu là nhận diện được các điểm tương tác và đường đi có ý nghĩa, hiểu ranh giới tin cậy, rồi ưu tiên biện pháp giảm thiểu dựa trên khả năng bị tiếp cận và hậu quả có thể xảy ra.

## 1. Phân biệt tài sản, điểm vào, điểm yếu và đường tấn công

Các khái niệm này liên quan với nhau nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tài sản (*asset*) | Thành phần có giá trị cần bảo vệ | Dịch vụ thanh toán, cơ sở dữ liệu khách hàng, tài khoản cloud |
| Điểm vào (*entry point*) | Nơi dữ liệu, yêu cầu hoặc quyền truy cập đi vào một thành phần | `POST /v1/refunds`, cổng VPN, webhook, trang đăng nhập |
| Điểm có thể gây tác động | Vị trí mà tương tác hoặc thay đổi tại đó có thể ảnh hưởng đến tài sản | API hoàn tiền, quyền `iam:PassRole`, cấu hình bucket, pipeline phát hành |
| Điểm yếu (*weakness*) | Lỗi thiết kế, triển khai hoặc cấu hình làm giảm hiệu lực kiểm soát | Kiểm tra quyền thiếu ở API, secret dài hạn, bucket công khai ngoài ý muốn |
| Đường tấn công (*attack path*) | Chuỗi bước có thể kết hợp để đi từ điểm tiếp cận đến tài sản hoặc tác động cuối | API bị lạm dụng → danh tính dịch vụ có quyền rộng → dữ liệu bị truy cập |

Một điểm vào có thể được kiểm soát tốt và không tạo ra rủi ro đáng kể. Ngược lại, một điểm không trực tiếp nhận kết nối từ Internet vẫn có thể quan trọng nếu nó nằm trên đường quản trị, triển khai hoặc truy cập dữ liệu. Vì vậy, cần đánh giá cả khả năng tiếp cận lẫn quyền và tài sản nằm phía sau điểm đó.

Ví dụ, một API quản lý đơn hàng có thể yêu cầu xác thực hợp lệ. Tuy nhiên, nếu API chỉ kiểm tra người gọi đã đăng nhập mà không kiểm tra người đó có quyền trên đơn hàng cụ thể hay không, điểm có thể gây tác động nằm ở bước kiểm tra quyền đối với từng đối tượng. Hậu quả có thể là người dùng đọc hoặc sửa đơn hàng của người khác. Việc chỉ ghi nhận “API đã bật xác thực” sẽ bỏ sót rủi ro này.

## 2. Những nhóm điểm có thể gây tác động

### 2.1. Ứng dụng và giao diện người dùng

Các điểm thường gặp gồm trang đăng nhập, biểu mẫu, chức năng tải tệp, chức năng tìm kiếm, xử lý phiên, chức năng quản trị và các thao tác làm thay đổi dữ liệu. Ứng dụng web và di động còn có thể chứa cấu hình client, deep link, cơ chế cập nhật và luồng khôi phục tài khoản.

Khi kiểm kê, hãy xác định:

- Chức năng nào nhận dữ liệu từ người dùng hoặc hệ thống bên ngoài?
- Chức năng nào đọc, tạo, sửa hoặc xóa dữ liệu quan trọng?
- Quyền được kiểm tra ở cấp chức năng và cấp từng bản ghi như thế nào?
- Có luồng đặc biệt nào như khôi phục mật khẩu, tải tệp, xuất dữ liệu hoặc hỗ trợ khách hàng không?

### 2.2. API và kết nối giữa các dịch vụ

API công khai, API nội bộ, GraphQL endpoint, webhook, hàng đợi thông điệp và giao tiếp dịch vụ với dịch vụ đều có thể tạo ra điểm tác động. Một API được gọi là “nội bộ” không có nghĩa là nó tự động an toàn: nó có thể được tiếp cận từ mạng đối tác, VPN, workload cloud hoặc một dịch vụ khác có cấu hình sai.

Ngoài đường dẫn API, cần ghi nhận phương thức, loại dữ liệu, cơ chế xác thực, kiểm tra quyền, giới hạn tốc độ, phiên bản và chủ sở hữu. Với webhook, cần biết cách xác minh nguồn gửi, chống phát lại và xử lý sự kiện trùng lặp.

### 2.3. Hạ tầng và dịch vụ cloud

Điểm có thể gây tác động có thể nằm ở máy ảo, container, Kubernetes control plane, serverless function, object storage, cơ sở dữ liệu được quản lý, load balancer, cổng quản trị hoặc cấu hình mạng. Cần phân biệt tài nguyên có địa chỉ công khai với tài nguyên chỉ có thể truy cập qua mạng riêng, đồng thời xem xét các đường kết nối bắc cầu giữa chúng.

Các cấu hình đáng chú ý gồm quy tắc ingress/egress, quyền truy cập bucket, security group, endpoint quản trị, metadata service, role gắn với workload, bản sao lưu và môi trường thử nghiệm. Một tài nguyên không công khai vẫn có thể chịu ảnh hưởng nếu workload được phép truy cập nó có quyền quá rộng.

### 2.4. Danh tính, quyền và bí mật

Danh tính con người, tài khoản dịch vụ, workload identity, khóa API, token, chứng thư và secret đều có thể mở ra đường truy cập. Những điểm cần xem xét gồm đăng nhập, xác thực đa yếu tố, cấp và thu hồi quyền, liên kết danh tính liên tổ chức, quyền kế thừa, phiên đặc quyền và cơ chế lưu trữ bí mật.

Hãy truy vết quyền từ danh tính đến tài sản: danh tính có thể gọi dịch vụ nào, đọc dữ liệu nào, tạo hoặc gán role nào, và có thể chuyển quyền cho thành phần khác hay không? Một tài khoản dịch vụ không có giao diện đăng nhập vẫn có thể là điểm tác động lớn nếu token của nó được dùng trong nhiều môi trường.

### 2.5. Mạng và ranh giới kết nối

Các điểm mạng bao gồm DNS, cổng và giao thức, VPN, peering, kết nối riêng, proxy, thiết bị biên, quy tắc định tuyến và hệ thống quản trị mạng. Mạng phân đoạn tốt giúp giới hạn phạm vi ảnh hưởng, nhưng chỉ có ý nghĩa khi quy tắc cho phép kết nối phản ánh đúng nhu cầu nghiệp vụ.

Đánh giá cả chiều vào và chiều ra. Một máy chủ không nhận kết nối từ Internet vẫn có thể gửi dữ liệu đến dịch vụ bên ngoài hoặc tải thành phần không đáng tin cậy. Đường ra quá rộng có thể làm tăng khả năng rò rỉ dữ liệu hoặc liên lạc với hạ tầng không được phê duyệt.

### 2.6. Chuỗi cung ứng phần mềm và bên thứ ba

Mã nguồn, thư viện, package registry, hệ thống CI/CD, build runner, kho artifact, công cụ ký, quy trình phát hành và tích hợp của nhà cung cấp đều nằm trong bề mặt tấn công. Một thay đổi ở pipeline có thể ảnh hưởng đến nhiều dịch vụ sản xuất dù pipeline không phục vụ yêu cầu người dùng cuối.

Hãy xác định ai có quyền sửa mã hoặc cấu hình build, nguồn package nào được tin cậy, artifact được xác minh ra sao, secret nào có mặt trong lúc build và danh tính triển khai được cấp quyền đến đâu. Với nhà cung cấp, cần ghi nhận dữ liệu được chia sẻ, quyền tích hợp, phương thức xác thực và cách thu hồi quyền khi kết thúc hợp tác.

## 3. Nhận diện điểm tác động qua tài sản và luồng dữ liệu

Một danh sách hostname hoặc địa chỉ IP đơn lẻ thường không đủ để mô tả bề mặt tấn công. Cần nối mỗi điểm vào với tài sản, dữ liệu, danh tính và ranh giới tin cậy mà nó liên quan.

### 3.1. Lập kiểm kê tài sản có chủ sở hữu

Bắt đầu từ các nguồn được tổ chức quản lý: sơ đồ kiến trúc, danh mục cloud, DNS và chứng thư, API gateway, cấu hình hạ tầng dưới dạng mã, danh mục ứng dụng, hệ thống IAM, pipeline CI/CD, SBOM, nhật ký vận hành và danh sách tích hợp nhà cung cấp. Có thể đối chiếu các nguồn này với kết quả quan sát mạng hoặc kiểm thử đã được phê duyệt.

Với mỗi tài sản, ghi lại tối thiểu:

| Trường thông tin | Câu hỏi cần trả lời |
|---|---|
| Định danh và loại tài sản | Đây là ứng dụng, API, workload, dữ liệu, danh tính hay thành phần build? |
| Chủ sở hữu | Nhóm hoặc cá nhân nào chịu trách nhiệm vận hành và xử lý rủi ro? |
| Môi trường | Sản xuất, thử nghiệm, phát triển hay môi trường dùng chung? |
| Khả năng tiếp cận | Công khai, qua mạng riêng, qua đối tác hay chỉ từ workload cụ thể? |
| Điểm vào | Những giao diện, giao thức hoặc sự kiện nào có thể tương tác với tài sản? |
| Danh tính và quyền | Ai hoặc workload nào có thể truy cập, và với quyền gì? |
| Dữ liệu và mức độ quan trọng | Dữ liệu nhạy cảm hoặc quy trình kinh doanh nào có liên quan? |
| Ranh giới tin cậy | Thành phần nào nằm ngoài vùng kiểm soát hoặc thuộc miền quản trị khác? |
| Kiểm soát hiện có | Xác thực, phân quyền, phân đoạn, mã hóa, giám sát và sao lưu được áp dụng ra sao? |
| Thời điểm xác minh | Thông tin được kiểm tra lần cuối khi nào và từ nguồn nào? |

Mỗi bản ghi cần có chủ sở hữu và thời điểm xác minh. Nếu không xác định được chủ sở hữu, hãy ghi rõ trạng thái chưa phân công để đưa vào xử lý; không tự xem tài sản đó là đã được quản lý.

### 3.2. Theo dõi luồng dữ liệu và quyền

Vẽ luồng từ nguồn đến đích, bao gồm các bước trung gian xử lý, lưu trữ và chuyển tiếp. Trên mỗi bước, đánh dấu dữ liệu được sử dụng, danh tính thực hiện thao tác và kiểm soát quyết định việc truy cập. Đặc biệt chú ý dữ liệu đi qua ranh giới tổ chức, tài khoản cloud, môi trường hoặc nhà cung cấp.

Sơ đồ khái quát dưới đây minh họa một ứng dụng đặt hàng. Các mũi tên thể hiện đường tương tác cần kiểm kê; chúng không hàm ý mọi kết nối đều được phép hoặc đều có cùng mức độ tin cậy.

```mermaid
flowchart LR
    U[Người dùng / Internet] --> E[CDN và cổng biên]
    E --> F[Ứng dụng frontend]
    F --> G[API Gateway]
    G --> A[Dịch vụ đơn hàng]
    A --> D[(Cơ sở dữ liệu đơn hàng)]
    I[Nhà cung cấp danh tính] --> F
    I --> G
    P[Pipeline CI/CD] --> R[Kho artifact]
    R --> A
    V[Webhook đối tác] --> G
```

Khi xem sơ đồ, hãy hỏi: ai kiểm soát từng thành phần; dữ liệu nào đi qua; danh tính nào được dùng; và một điểm bị chiếm quyền có thể tiếp cận thành phần kế tiếp nào? Nếu sơ đồ không thể hiện quyền hoặc loại dữ liệu, hãy bổ sung chúng vào chú giải hay danh mục tài sản.

### 3.3. Đánh dấu ranh giới tin cậy

Ranh giới tin cậy (*trust boundary*) là nơi dữ liệu, danh tính hoặc quyền đi từ miền có mức tin cậy hay quyền quản trị này sang miền khác. Ví dụ gồm Internet vào mạng ứng dụng, frontend vào API, workload vào dịch vụ dữ liệu, tài khoản cloud của công ty sang tài khoản đối tác, hoặc pipeline build sang môi trường sản xuất.

Tại mỗi ranh giới, xác định kiểm soát nào xác minh nguồn gửi, tính toàn vẹn dữ liệu, danh tính, quyền và ngữ cảnh. Không dựa vào vị trí mạng để suy ra một yêu cầu là đáng tin cậy. Một dịch vụ nội bộ vẫn cần xác thực và phân quyền phù hợp với tác động mà nó có thể tạo ra.

## 4. Từ điểm vào đến đường tấn công

Đánh giá từng điểm riêng lẻ có thể bỏ sót rủi ro do nhiều quyền hoặc thành phần kết hợp với nhau. Đường tấn công mô tả cách một tác nhân có thể đi qua các bước liên tiếp để đạt đến tài sản hoặc hậu quả cuối cùng.

Ví dụ giả định: một API công khai nhận yêu cầu từ người dùng; dịch vụ xử lý API dùng tài khoản workload có quyền đọc một vùng lưu trữ rộng; dữ liệu trong vùng đó chứa bản xuất khách hàng. Nếu kiểm tra quyền ở API không đủ chặt và quyền workload quá rộng, hai vấn đề kết hợp có thể tạo ra đường dẫn từ yêu cầu bên ngoài đến dữ liệu nhạy cảm. Việc phân tích cần xem xét đồng thời kiểm soát tại API, quyền của workload và chính sách truy cập dữ liệu.

Một ví dụ khác nằm trong chuỗi cung ứng: người có quyền thay đổi pipeline có thể ảnh hưởng đến bước tạo artifact; artifact được pipeline ký hoặc phát hành; danh tính triển khai sau đó đưa artifact vào môi trường sản xuất. Vì vậy, quyền sửa pipeline, tính toàn vẹn artifact và quyền triển khai đều là các điểm cần kiểm soát.

Để mô tả một đường tấn công, ghi lại:

1. Điểm bắt đầu và điều kiện để tiếp cận điểm đó.
2. Các bước chuyển tiếp, bao gồm giao diện, danh tính và quyền được sử dụng.
3. Ranh giới tin cậy bị đi qua ở từng bước.
4. Tài sản, dữ liệu hoặc chức năng có thể bị ảnh hưởng.
5. Kiểm soát đang ngăn chặn, phát hiện hoặc giới hạn từng bước.
6. Giả định chưa được xác minh và bằng chứng cần thu thập.

Phân tích đường tấn công là cách đánh giá thiết kế và kiểm soát. Việc xác minh trong môi trường thật phải tuân theo phạm vi, quyền hạn và quy trình kiểm thử đã được phê duyệt.

## 5. Ưu tiên điểm cần gia cố

Không phải mọi điểm vào đều có mức rủi ro như nhau. Một điểm được ưu tiên cao khi dễ tiếp cận, có kiểm soát yếu hoặc có thể dẫn đến quyền rộng, dữ liệu nhạy cảm hay chức năng quan trọng. Việc xếp hạng nên kết hợp ít nhất bốn góc nhìn:

- **Mức độ phơi lộ:** điểm có thể được tiếp cận từ Internet, mạng đối tác, mạng nội bộ rộng hay chỉ từ một workload giới hạn?
- **Khả năng bị lạm dụng:** có lỗi đã biết, xác thực yếu, kiểm tra quyền thiếu, cấu hình sai hoặc đường cập nhật không đáng tin cậy không?
- **Mức tác động:** điểm đó có thể ảnh hưởng đến tính bí mật, toàn vẹn, khả dụng, quyền quản trị hoặc hoạt động kinh doanh đến mức nào?
- **Khả năng lan rộng:** danh tính hoặc thành phần liên quan có quyền trên nhiều tài sản, môi trường hay miền quản trị khác không?

Có thể dùng mức Thấp, Trung bình và Cao cho từng góc nhìn để hỗ trợ thảo luận. Điểm công khai xử lý dữ liệu nhạy cảm bằng quyền rộng, thiếu kiểm tra quyền ở cấp đối tượng và không có giám sát thường cần được xử lý trước một giao diện thử nghiệm ít quyền, có kiểm soát và không chứa dữ liệu quan trọng. Tuy nhiên, quyết định cuối cùng cần xét bối cảnh kinh doanh, bằng chứng, biện pháp bù trừ và khả năng khắc phục.

Một bảng ưu tiên hữu ích nên nêu rõ tài sản, điểm tác động, đường dẫn liên quan, hậu quả, kiểm soát hiện có, chủ sở hữu, hành động tiếp theo và thời hạn. Tránh dùng một điểm số duy nhất mà không giải thích giả định; con số không thay thế được lý do tại sao một rủi ro cần được xử lý.

## 6. Giảm bề mặt tấn công

Biện pháp phù hợp phụ thuộc vào nguyên nhân và vị trí của điểm tác động. Các hướng xử lý phổ biến gồm:

### Loại bỏ những gì không còn cần thiết

Ngừng dịch vụ, endpoint, tài khoản, khóa, cổng mạng, môi trường thử nghiệm và tích hợp không còn mục đích sử dụng. Trước khi loại bỏ, xác nhận chủ sở hữu và phụ thuộc để tránh làm gián đoạn hoạt động hợp lệ. Tài sản đã ngừng sử dụng cần được thu hồi DNS, chứng thư, secret, quyền và bản sao cấu hình liên quan.

### Hạn chế khả năng tiếp cận

Chỉ công khai giao diện thực sự cần thiết. Giới hạn đường quản trị qua kênh được kiểm soát, phân đoạn mạng theo nhu cầu, giới hạn lưu lượng ra và thu hẹp nguồn có thể gọi API hoặc webhook. Không xem tường lửa hay API gateway là biện pháp thay thế cho xác thực và phân quyền ở lớp ứng dụng.

### Thu hẹp quyền và vòng đời danh tính

Áp dụng quyền tối thiểu cho người dùng và workload; tách quyền đọc, ghi, quản trị và triển khai; ưu tiên danh tính workload ngắn hạn khi nền tảng hỗ trợ; xoay vòng và thu hồi secret; bật xác thực đa yếu tố cho truy cập phù hợp; rà soát quyền kế thừa và quyền liên tài khoản. Khi một danh tính bị lộ, phạm vi quyền nhỏ giúp hạn chế tác động.

### Bảo vệ dữ liệu và giao diện

Kiểm tra xác thực và phân quyền ở phía máy chủ cho từng chức năng và đối tượng; xác thực dữ liệu đầu vào; giới hạn kích thước và loại tệp; bảo vệ phiên và token; mã hóa dữ liệu phù hợp; giới hạn tốc độ và chống lạm dụng theo ngữ cảnh. Ghi nhật ký các thao tác nhạy cảm, nhưng không ghi token, mật khẩu hoặc dữ liệu bí mật vào log.

### Gia cố chuỗi cung ứng

Giới hạn người có thể sửa pipeline và cấu hình phát hành; cô lập build runner; quản lý secret theo từng công việc; xác minh nguồn và tính toàn vẹn của dependency, artifact; duy trì SBOM; rà soát và cập nhật thành phần dễ bị tổn thương; bảo vệ quy trình ký và triển khai. Quyền của pipeline nên chỉ đủ để hoàn thành công việc cụ thể.

### Theo dõi thay đổi và phát hiện bất thường

Ghi nhận thay đổi về tài sản công khai, endpoint, quyền IAM, cấu hình mạng, secret, dependency và tích hợp bên thứ ba. Kết hợp nhật ký ứng dụng, cloud, danh tính và pipeline để phát hiện truy cập bất thường hoặc thay đổi ngoài quy trình. Cảnh báo cần gắn với người chịu trách nhiệm và quy trình xử lý rõ ràng.

## 7. Kiểm thử và duy trì bản đồ bề mặt tấn công

Bản đồ bề mặt tấn công chỉ hữu ích khi được cập nhật theo thay đổi thực tế. Mỗi lần thêm API, mở kết nối, tạo role, đưa thư viện mới vào sử dụng, thay đổi pipeline hoặc kết nối nhà cung cấp đều có thể làm xuất hiện điểm tác động mới.

Một quy trình duy trì có thể thực hiện theo chu kỳ sau:

1. **Thu thập:** cập nhật tài sản và điểm vào từ danh mục, cấu hình, kiến trúc và nguồn quan sát được phê duyệt.
2. **Liên kết:** gắn điểm vào với chủ sở hữu, danh tính, dữ liệu, ranh giới tin cậy và tài sản phía sau.
3. **Đánh giá:** xác định đường tấn công có ý nghĩa, kiểm soát hiện có và hậu quả tiềm tàng.
4. **Ưu tiên:** xếp hạng theo mức phơi lộ, khả năng bị lạm dụng, tác động và khả năng lan rộng.
5. **Gia cố:** giao việc xử lý cho chủ sở hữu, theo dõi thời hạn và bằng chứng hoàn thành.
6. **Xác minh:** kiểm thử lại trong phạm vi được cho phép và cập nhật trạng thái kiểm soát.

Trước khi quét hoặc kiểm thử chủ động, cần xác nhận tài sản thuộc phạm vi, người phê duyệt, thời gian, phương pháp, giới hạn tải và đầu mối ứng phó. Ưu tiên thu thập thụ động và kiểm tra cấu hình khi phù hợp; dùng môi trường thử nghiệm hoặc tài khoản kiểm thử cho các thao tác có thể làm thay đổi dữ liệu. Không thực hiện kiểm thử phá hoại hoặc mở rộng sang tài sản của bên thứ ba khi chưa có quyền rõ ràng.

Một số chỉ số có thể giúp theo dõi tiến độ:

- Tỷ lệ tài sản quan trọng có chủ sở hữu và thời điểm xác minh gần nhất.
- Số điểm quản trị hoặc dịch vụ nhạy cảm đang phơi lộ ngoài dự kiến.
- Số danh tính có quyền vượt quá nhu cầu đã xác định.
- Số API quan trọng chưa có bằng chứng kiểm tra phân quyền.
- Số dependency hoặc artifact chưa được xác minh nguồn gốc theo chính sách.
- Thời gian xử lý điểm rủi ro cao và số phát hiện tái diễn.

Các chỉ số cần có phạm vi và mẫu số rõ ràng. Ví dụ, “100 tài sản đã kiểm kê” không cho biết mức bao phủ nếu chưa biết tổng số tài sản dự kiến. Hãy kết hợp số lượng với xu hướng, mức độ quan trọng và bằng chứng chất lượng.

## 8. Ví dụ về một bản ghi điểm tác động

Giả sử nhóm vận hành một API hoàn tiền. Bản ghi sau minh họa cách nối điểm vào với quyền và hậu quả; đây là dữ liệu giả định để học cách kiểm kê.

```yaml
asset: refund-api
environment: production
owner: payments-team
entry_point:
  interface: "POST /v1/refunds"
  exposure: internet
identity:
  caller: customer-session
  workload: refund-service-role
data:
  - refund-request
  - payment-reference
trust_boundaries:
  - internet-to-api-gateway
  - api-service-to-payment-provider
potential_impact:
  - unauthorized-refund
  - exposure-of-payment-metadata
controls_to_verify:
  - authentication-and-object-level-authorization
  - refund-limit-and-approval-policy
  - workload-least-privilege
  - audit-log-and-alerting
last_verified: "2026-11-28"
```

Từ bản ghi này, người đánh giá có thể xác minh phiên người dùng được kiểm tra ra sao, quyền hoàn tiền có gắn với đơn hàng và giới hạn nghiệp vụ hay không, role của dịch vụ chỉ có quyền cần thiết hay không, và thao tác hoàn tiền có nhật ký phục vụ điều tra hay không. Nếu phát hiện một kiểm soát thiếu, hãy mô tả bằng chứng, hậu quả, chủ sở hữu và biện pháp xử lý cụ thể.

## 9. Checklist rà soát

- [ ] Các ứng dụng, API, workload cloud, danh tính, mạng và thành phần chuỗi cung ứng quan trọng đã được kiểm kê.
- [ ] Mỗi tài sản quan trọng có chủ sở hữu, môi trường và thời điểm xác minh.
- [ ] Các điểm vào công khai, nội bộ, quản trị và của bên thứ ba đã được nhận diện.
- [ ] Luồng dữ liệu và quyền truy cập được nối với tài sản đích.
- [ ] Ranh giới tin cậy và kiểm soát tại mỗi ranh giới đã được ghi nhận.
- [ ] Các đường tấn công có thể dẫn đến dữ liệu nhạy cảm hoặc quyền đặc quyền đã được đánh giá.
- [ ] Điểm rủi ro cao có hành động, người phụ trách và thời hạn xử lý.
- [ ] Việc kiểm thử có phạm vi và phê duyệt phù hợp.
- [ ] Thay đổi về tài sản, quyền, cấu hình và dependency được cập nhật vào bản đồ.

## Kết luận

Điểm có thể gây tác động là nơi một tương tác, quyền truy cập hoặc thay đổi có thể ảnh hưởng đến tài sản và hoạt động của hệ thống. Muốn hiểu đúng bề mặt tấn công, cần kết nối điểm vào với tài sản, dữ liệu, danh tính, ranh giới tin cậy và các bước tiếp theo trong đường tấn công. Kiểm kê có chủ sở hữu, đánh giá theo mức phơi lộ và hậu quả, giảm quyền, thu hẹp giao diện và theo dõi thay đổi sẽ giúp đội ngũ tập trung gia cố vào những vị trí có khả năng tạo ra tác động lớn nhất.
