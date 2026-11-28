# Điểm kẻ tấn công có thể đi vào

Một hệ thống có thể có nhiều điểm mà người dùng, dịch vụ hoặc hệ thống bên ngoài tương tác với nó. Mỗi điểm như vậy có thể trở thành nơi kẻ tấn công gửi dữ liệu, kích hoạt chức năng, sử dụng danh tính hoặc tìm cách vượt qua một ranh giới tin cậy. Những điểm này tạo nên phần bề mặt mà hệ thống cần bảo vệ.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, việc nhận diện điểm vào là nền tảng để kiểm kê tài sản, hiểu luồng dữ liệu, xác định ranh giới tin cậy và lần theo đường tấn công. Phạm vi bao gồm ứng dụng, API, hạ tầng cloud, danh tính, mạng và chuỗi cung ứng phần mềm. Mục tiêu là biết hệ thống đang mở ra những khả năng tương tác nào, ai có thể sử dụng chúng, chúng dẫn tới tài nguyên nào và cần ưu tiên gia cố ở đâu.

## 1. Điểm vào, bề mặt tấn công và đường tấn công

**Điểm vào (entry point)** là một giao diện, giao thức, tài khoản, quy trình hoặc cơ chế tích hợp mà qua đó một tác nhân có thể đưa dữ liệu, yêu cầu, mã, thông tin xác thực hoặc hành động vào hệ thống. Điểm vào có thể được truy cập trực tiếp từ Internet, qua mạng đối tác, từ mạng nội bộ hoặc thông qua một danh tính hay dịch vụ đã được cấp quyền.

**Bề mặt tấn công (attack surface)** là tập hợp các điểm tương tác có thể bị khai thác cùng với chức năng, tài nguyên và quyền hạn mà các điểm đó làm cho có thể tiếp cận. Bề mặt này không chỉ gồm máy chủ có cổng Internet. Một API nội bộ, tài khoản dịch vụ, tác vụ CI/CD, webhook của đối tác hay luồng khôi phục tài khoản cũng có thể mở đường tới dữ liệu và chức năng quan trọng.

**Đường tấn công (attack path)** là chuỗi bước liên kết nhiều điểm vào, quyền hạn và điểm yếu để đi từ vị trí ban đầu tới mục tiêu. Chẳng hạn, một webhook nhận dữ liệu từ đối tác có thể kích hoạt một tác vụ xử lý; tác vụ dùng danh tính cloud có quyền đọc quá rộng; từ đó dữ liệu nhạy cảm có thể bị truy cập. Từng thành phần riêng lẻ có thể trông ít rủi ro, nhưng chuỗi liên kết lại tạo thành đường tấn công đáng kể.

Ba khái niệm này có liên hệ nhưng không đồng nhất:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Điểm vào | Tác nhân có thể tương tác với hệ thống ở đâu? | Endpoint đăng nhập, cổng VPN, webhook |
| Bề mặt tấn công | Những tương tác và khả năng nào đang được phơi bày? | Các API công khai cùng quyền truy cập và dữ liệu chúng có thể chạm tới |
| Đường tấn công | Có thể kết hợp các điểm và quyền nào để tới mục tiêu? | Webhook → worker → danh tính cloud → kho dữ liệu |

Điểm vào thay đổi theo thời gian. Một bản phát hành có thể thêm route API; một quy tắc firewall có thể mở thêm cổng; một ứng dụng SaaS mới có thể được cấp quyền truy cập dữ liệu; một pipeline mới có thể cho phép mã từ nhánh hoặc pull request kích hoạt quy trình triển khai. Vì vậy, danh sách điểm vào phải được cập nhật cùng thay đổi của hệ thống.

## 2. Những nhóm điểm vào thường gặp

Không nên giới hạn việc tìm kiếm ở lớp ứng dụng. Cần rà soát từng lớp và ghi nhận cả điểm vào trực tiếp lẫn điểm vào chỉ có thể tiếp cận sau khi đã có một danh tính hoặc quyền nhất định.

| Lớp hệ thống | Điểm vào cần kiểm kê | Điều cần xác định |
|---|---|---|
| Ứng dụng web và mobile | Đăng nhập, đăng ký, đặt lại mật khẩu, biểu mẫu, tìm kiếm, tải tệp lên/xuống, trang quản trị, chức năng hỗ trợ | Ai truy cập được, dữ liệu nào được nhận, phiên và quyền được kiểm tra ra sao |
| API và giao tiếp dịch vụ | REST, GraphQL, gRPC, WebSocket, RPC, webhook, callback OAuth, endpoint health/debug | Route và phương thức được bật, cơ chế xác thực, giới hạn tốc độ, kiểm tra đầu vào và dịch vụ đích |
| Cloud và hạ tầng | Load balancer, địa chỉ IP công khai, bucket, cơ sở dữ liệu, cổng quản trị, Kubernetes API, dashboard, hàm serverless, metadata endpoint | Tài nguyên có thể truy cập từ đâu, chính sách mạng và IAM nào áp dụng, dữ liệu hoặc workload nào bị ảnh hưởng |
| Danh tính và quyền truy cập | Tài khoản nhân viên, tài khoản quản trị, tài khoản dịch vụ, workload identity, SSO, MFA, luồng cấp quyền, khôi phục tài khoản, khóa và token | Ai có thể đăng nhập hoặc cấp quyền, quyền có giới hạn theo nhiệm vụ không, thông tin xác thực được lưu và thu hồi thế nào |
| Mạng | VPN, bastion, SSH/RDP, cổng mạng, DNS, peering, kết nối site-to-site, giao diện quản trị thiết bị | Vùng mạng nào được kết nối, đường đi giữa các vùng, nguồn nào được phép truy cập và có giám sát hay không |
| Chuỗi cung ứng phần mềm | Kho mã nguồn, pull request, runner CI, pipeline build/deploy, package registry, dependency, container image, artifact, IaC, tích hợp SaaS | Ai hoặc điều gì có thể kích hoạt pipeline, mã và artifact đến từ đâu, danh tính pipeline có quyền gì, tính toàn vẹn được xác minh ra sao |
| Quy trình vận hành và bên thứ ba | Cổng hỗ trợ, công cụ quản trị, tài khoản nhà cung cấp, tích hợp đồng bộ dữ liệu, quy trình cấp quyền thủ công | Bên nào có quyền, quyền tồn tại bao lâu, thao tác được phê duyệt và ghi nhận thế nào |

Một điểm vào có thể nằm ở nhiều lớp cùng lúc. Ví dụ, endpoint tải hóa đơn là điểm vào ở lớp ứng dụng; nó có thể gọi API lưu trữ, sử dụng danh tính workload và ghi dữ liệu vào bucket cloud. Khi lập bản đồ, hãy ghi nhận từng thành phần và mối liên hệ giữa chúng thay vì gộp tất cả thành một mục “ứng dụng”.

## 3. Cách tìm và ghi nhận điểm vào

### Bước 1: Xác định phạm vi và ranh giới hệ thống

Ghi rõ môi trường cần khảo sát, chẳng hạn production, staging, môi trường phát triển, tài khoản cloud, vùng mạng, sản phẩm và các nhà cung cấp liên quan. Xác định hệ thống nào nằm trong phạm vi, hệ thống nào là phụ thuộc bên ngoài và ai chịu trách nhiệm cho từng phần.

Phân loại nguồn truy cập theo ngữ cảnh:

- **Công khai:** bất kỳ người dùng Internet nào cũng có thể tiếp cận, kể cả khi chức năng yêu cầu đăng nhập.
- **Đối tác:** chỉ các hệ thống, tài khoản hoặc mạng được tích hợp mới được phép truy cập.
- **Nội bộ:** chỉ có thể truy cập từ mạng hoặc thiết bị thuộc tổ chức.
- **Quản trị:** dành cho vận hành, triển khai, cấu hình hoặc xử lý sự cố.
- **Đầu ra và tích hợp:** hệ thống chủ động gọi dịch vụ khác, gửi webhook hoặc chuyển dữ liệu ra ngoài.

Phân loại này mô tả cách tiếp cận, không phải kết luận rằng một nhóm an toàn hơn nhóm khác. Điểm vào nội bộ vẫn có thể bị tiếp cận sau khi tài khoản, thiết bị hoặc dịch vụ nội bộ bị xâm nhập.

### Bước 2: Thu thập từ nhiều nguồn có thẩm quyền

Không có một công cụ đơn lẻ nào nhìn thấy toàn bộ bề mặt tấn công. Hãy đối chiếu các nguồn phù hợp với từng lớp:

- Danh mục tài sản, cấu hình cloud, DNS, load balancer, firewall và hệ thống quản lý mạng để tìm máy chủ, địa chỉ, cổng và tài nguyên đang hoạt động.
- API gateway, reverse proxy, service mesh và cấu hình ứng dụng để tìm route, phương thức, webhook và dịch vụ nhận lưu lượng.
- Mã nguồn, cấu hình triển khai và hạ tầng dưới dạng mã (IaC) để phát hiện endpoint hoặc tài nguyên được khai báo nhưng chưa xuất hiện trong danh mục vận hành.
- Hệ thống IAM, SSO, kho secrets và nhật ký xác thực để lập danh sách danh tính người dùng, danh tính workload, vai trò và luồng cấp quyền.
- Kho mã, CI/CD, package registry, SBOM và danh mục tích hợp để nhận diện điểm có thể đưa mã, dependency hoặc artifact vào quy trình phát hành.
- Nhật ký truy cập, WAF, API gateway và giám sát mạng để kiểm chứng điểm nào thực sự được sử dụng, từ nguồn nào và vào thời điểm nào.

Đối chiếu cấu hình mong muốn với trạng thái đang chạy. Tài nguyên có trong IaC nhưng chưa triển khai, endpoint còn hoạt động nhưng đã bị xóa khỏi tài liệu, hoặc tài khoản dịch vụ không còn chủ sở hữu đều là những sai lệch cần điều tra. Một kết quả quét không tìm thấy tài sản không chứng minh rằng tài sản đó không tồn tại.

### Bước 3: Ghi đủ thông tin để đánh giá

Mỗi điểm vào nên có mã định danh ổn định và tối thiểu các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Tài sản và điểm vào | Tên dịch vụ, hostname, route, cổng, tài khoản hoặc trigger |
| Chủ sở hữu | Nhóm chịu trách nhiệm và đầu mối vận hành |
| Môi trường | Production, staging, development hoặc môi trường khác |
| Mức phơi bày | Công khai, đối tác, nội bộ, quản trị hoặc đầu ra |
| Giao thức và chức năng | HTTP method, giao thức mạng, sự kiện kích hoạt hoặc thao tác được cung cấp |
| Xác thực và quyền | Có yêu cầu xác thực không, danh tính nào được chấp nhận, quyền tối đa là gì |
| Dữ liệu | Loại dữ liệu đi vào, đi ra hoặc có thể được truy cập |
| Phụ thuộc và đích đến | Dịch vụ, hàng đợi, kho dữ liệu, API hoặc nhà cung cấp được gọi tiếp |
| Kiểm soát | Kiểm tra đầu vào, phân quyền, giới hạn tốc độ, phân đoạn mạng, logging và cảnh báo |
| Nguồn và thời điểm xác minh | Nguồn phát hiện, lần kiểm tra gần nhất và trạng thái hiện tại |

Thông tin cần đủ cụ thể để một nhóm khác có thể tìm lại và xác minh. Ví dụ, “API thanh toán” quá rộng; “POST /v1/payment-callback trên production, nhận webhook từ nhà cung cấp A, xác thực chữ ký, ghi sự kiện vào hàng đợi payment-events” mô tả một điểm vào có thể kiểm tra được.

### Bước 4: Theo luồng dữ liệu và ranh giới tin cậy

Một điểm vào chỉ cho biết nơi tương tác bắt đầu. Để hiểu tác động, cần theo dữ liệu và quyền từ điểm đó đến các thành phần tiếp theo.

Ranh giới tin cậy (trust boundary) là nơi dữ liệu, danh tính hoặc quyền đi qua giữa hai miền có mức tin cậy khác nhau. Ví dụ: Internet sang mạng doanh nghiệp, người dùng sang API, API sang dịch vụ nội bộ, workload sang cloud control plane, hoặc pipeline build sang môi trường production.

Ở mỗi ranh giới, hãy hỏi:

1. Tác nhân nào kiểm soát dữ liệu hoặc yêu cầu trước khi nó đi qua ranh giới?
2. Hệ thống xác minh danh tính và quyền bằng cơ chế nào?
3. Dữ liệu được kiểm tra, chuẩn hóa và giới hạn kích thước ra sao?
4. Thành phần tiếp theo nhận dữ liệu với quyền nào?
5. Có thể ghi nhận, phát hiện và truy vết thao tác qua ranh giới không?

Ví dụ, một cổng tải hóa đơn có thể nhận tệp từ người dùng, chuyển tệp tới dịch vụ xử lý, rồi lưu kết quả vào kho đối tượng. Cần đánh dấu ranh giới giữa người dùng và ứng dụng, ứng dụng và worker, worker và kho lưu trữ. Nếu worker có quyền đọc toàn bộ bucket hoặc ghi sang nhiều dịch vụ khác, một lỗi ở điểm tải tệp có thể dẫn tới tác động lớn hơn phạm vi chức năng ban đầu.

Sơ đồ dưới đây minh họa cách một yêu cầu đi qua nhiều ranh giới:

```mermaid
flowchart LR
    U["Người dùng Internet"] --> B["CDN / WAF"]
    B --> G["API Gateway"]
    G --> A["Ứng dụng: endpoint tải tệp"]
    A --> Q["Hàng đợi xử lý"]
    Q --> W["Worker với workload identity"]
    W --> S["Kho đối tượng riêng tư"]
    W --> D["Cơ sở dữ liệu"]
    P["Nhà cung cấp"] --> H["Webhook"]
    H --> G
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U,P external
    class B,G,A,Q,W,S,D,H internal
```

Sơ đồ là ví dụ khái niệm. Khi áp dụng vào hệ thống thật, cần thay bằng tài sản, luồng và ranh giới đã xác minh; không suy ra rằng mọi hệ thống đều có các thành phần này.

### Bước 5: Liên kết các điểm thành đường tấn công có thể xảy ra

Sau khi có danh sách điểm vào và luồng dữ liệu, tìm các chuỗi kết nối có thể làm tăng quyền hoặc mở rộng phạm vi truy cập. Một cách thực hiện là bắt đầu từ điểm có thể tiếp cận, lần theo:

- Chức năng hoặc dịch vụ được kích hoạt.
- Danh tính và quyền mà thành phần đó sử dụng.
- Tài nguyên dữ liệu hoặc hệ thống quản trị mà danh tính có thể truy cập.
- Kết nối tiếp theo tới mạng, cloud, nhà cung cấp hoặc pipeline khác.
- Kiểm soát ngăn chặn, phát hiện và giới hạn tác động ở từng bước.

Ví dụ: webhook của đối tác → bộ xử lý sự kiện → tài khoản dịch vụ có quyền đọc nhiều bucket → kho chứa dữ liệu khách hàng. Đây là một giả thuyết đường tấn công cần được xác minh bằng cấu hình, quyền và luồng thực tế. Việc ghi nhận đường đi giúp nhóm bảo mật thấy được rủi ro tích lũy từ nhiều thành phần, thay vì chỉ đánh giá từng endpoint riêng lẻ.

## 4. Ưu tiên điểm vào cần gia cố

Không phải mọi điểm vào đều có mức rủi ro như nhau. Ưu tiên dựa trên khả năng tiếp cận, mức độ quan trọng của tài sản phía sau và hiệu quả của các kiểm soát đang có.

Các yếu tố nên xem xét:

- **Khả năng tiếp cận:** điểm vào công khai, có thể truy cập từ mạng đối tác hay chỉ từ vùng nội bộ được kiểm soát.
- **Danh tính và quyền:** có xác thực hay không, quyền có rộng hơn chức năng cần thiết không, có dùng tài khoản dùng chung hoặc thông tin xác thực dài hạn không.
- **Dữ liệu và tác động:** dữ liệu nhạy cảm, chức năng tài chính, hệ thống điều khiển hoặc khả năng ảnh hưởng tới tính sẵn sàng.
- **Mức kết nối:** điểm vào có thể gọi dịch vụ nào, dùng secrets nào và đi qua bao nhiêu ranh giới tin cậy.
- **Khả năng khai thác và kiểm soát:** dữ liệu có được xác thực, phân quyền và giới hạn không; có log, cảnh báo và khả năng cô lập không.
- **Độ chắc chắn của thông tin:** điểm vào đã được xác minh trực tiếp hay chỉ được suy ra từ tài liệu cũ.

Có thể dùng thang định tính Cao / Trung bình / Thấp cho từng yếu tố, kèm lý do và bằng chứng. Tránh tạo điểm số chính xác giả tạo khi dữ liệu đầu vào chưa đáng tin cậy. Những điểm vào công khai, không yêu cầu xác thực, xử lý dữ liệu nhạy cảm hoặc kích hoạt thành phần có quyền cao thường cần được xem xét trước.

Ví dụ về thứ tự xử lý:

| Điểm vào | Nhận định | Hành động ưu tiên |
|---|---|---|
| Endpoint tải tệp công khai, chuyển tệp tới worker có quyền rộng | Khả năng tiếp cận cao; có đường tới dữ liệu và danh tính cloud | Kiểm tra xác thực/phân quyền, giới hạn loại và kích thước tệp, cách ly xử lý, thu hẹp quyền worker |
| Cổng quản trị chỉ dành cho VPN nhưng dùng tài khoản quản trị lâu ngày không rà soát | Không công khai trực tiếp nhưng có quyền tác động lớn | Bắt buộc MFA, rà soát nhóm được cấp quyền, giới hạn nguồn truy cập và ghi log thao tác |
| Endpoint health công khai chỉ trả trạng thái sống, không lộ thông tin hệ thống | Có thể truy cập rộng nhưng chức năng và dữ liệu trả về hạn chế | Xác minh nội dung phản hồi, giữ giám sát và đánh giá lại khi endpoint thay đổi |
| Runner CI nhận mã từ pull request và có quyền triển khai production | Trigger từ mã bên ngoài có thể nối tới quyền triển khai | Tách runner không tin cậy, giới hạn secrets, yêu cầu phê duyệt và xác minh artifact trước phát hành |

Thứ tự ưu tiên cần được cập nhật khi mức phơi bày, quyền, dữ liệu hoặc kiểm soát thay đổi. Một điểm vào từng được đánh giá thấp có thể trở nên quan trọng sau khi nó được nối với dịch vụ mới hoặc được cấp thêm quyền.

## 5. Giảm bề mặt tấn công tại từng lớp

Giảm bề mặt tấn công là giảm số điểm vào không cần thiết, thu hẹp khả năng mà mỗi điểm cung cấp và giới hạn tác động nếu một điểm bị lạm dụng.

| Lớp | Biện pháp gia cố thực tế |
|---|---|
| Ứng dụng và API | Gỡ route, phương thức và chức năng không dùng; yêu cầu xác thực phù hợp; kiểm tra quyền ở từng đối tượng; xác thực dữ liệu đầu vào; giới hạn kích thước và tốc độ; tắt debug và tài liệu API nội bộ khỏi môi trường công khai |
| Cloud và hạ tầng | Đóng tài nguyên công khai không cần thiết; dùng private endpoint khi phù hợp; giới hạn ingress/egress; thu hẹp quyền IAM; tách môi trường; bảo vệ control plane và quản lý cấu hình bằng IaC có rà soát |
| Danh tính | Bật MFA cho truy cập nhạy cảm; dùng danh tính riêng cho workload; cấp quyền tối thiểu và có thời hạn; xoay vòng, thu hồi secrets; rà soát tài khoản không hoạt động và quy trình khôi phục |
| Mạng | Phân đoạn vùng mạng; chỉ mở cổng và nguồn cần thiết; giới hạn đường quản trị; kiểm soát kết nối giữa các dịch vụ; ghi nhận lưu lượng qua ranh giới |
| Chuỗi cung ứng | Bảo vệ nhánh và pipeline; giới hạn quyền runner; ghim và kiểm tra dependency; quản lý secrets; tạo và xác minh SBOM, chữ ký hoặc provenance của artifact; kiểm soát quyền ghi vào registry |
| Bên thứ ba và vận hành | Rà soát quyền tích hợp; giới hạn dữ liệu chia sẻ; đặt thời hạn cho quyền nhà cung cấp; ghi nhận phê duyệt và thao tác quản trị; thu hồi kết nối khi hết nhu cầu |

Trước khi đóng một điểm vào, xác minh chủ sở hữu và các phụ thuộc đang sử dụng nó để tránh làm gián đoạn nghiệp vụ. Sau khi thay đổi, kiểm tra lại từ góc nhìn nguồn truy cập phù hợp và xác nhận rằng chức năng hợp lệ vẫn hoạt động. Mọi ngoại lệ nên có chủ sở hữu, lý do, biện pháp bù trừ và ngày xem xét lại.

## 6. Duy trì bản đồ điểm vào theo thay đổi

Bản đồ bề mặt tấn công nhanh chóng lỗi thời nếu chỉ được lập một lần. Nên gắn việc cập nhật với các sự kiện làm thay đổi khả năng truy cập hoặc quyền hạn:

- Tạo dịch vụ, hostname, API route, tài khoản cloud hoặc vùng mạng mới.
- Thay đổi firewall, ingress, IAM role, cấu hình SSO hoặc quyền tích hợp.
- Thêm webhook, nhà cung cấp, package, container image hoặc pipeline.
- Phát hành chức năng mới, chuyển dữ liệu sang kho khác hoặc thay đổi luồng xử lý.
- Thu hồi dịch vụ, tài khoản, chứng thư, token hoặc kết nối đã hết nhu cầu.

Định kỳ đối chiếu danh mục với trạng thái đang chạy và nhật ký truy cập. Với mỗi sai lệch, xác định đó là tài sản mới chưa được ghi nhận, tài sản cũ chưa được thu hồi, cấu hình ngoài quy trình hay dữ liệu kiểm kê đã lỗi thời. Theo dõi các chỉ số như số điểm vào chưa có chủ sở hữu, số tài nguyên công khai chưa được phê duyệt, số danh tính có quyền rộng, số ngoại lệ quá hạn và thời gian từ lúc phát hiện tới lúc xử lý.

Một bản ghi chỉ nên chuyển sang trạng thái đã xử lý khi có bằng chứng: cấu hình đã thay đổi, quyền đã thu hẹp, điểm vào đã được đóng hoặc kiểm soát bù trừ đã được xác minh. Việc xóa một dòng khỏi bảng kiểm kê mà không kiểm tra trạng thái thực tế không làm giảm bề mặt tấn công.

## 7. Ví dụ áp dụng: rà soát cổng đặt hàng

Giả sử một dịch vụ đặt hàng có trang web công khai, API cho ứng dụng mobile, webhook thanh toán, cổng quản trị, worker xử lý hóa đơn và pipeline triển khai. Một lượt rà soát ban đầu có thể ghi nhận:

| Điểm vào | Nguồn truy cập | Luồng tiếp theo cần kiểm tra |
|---|---|---|
| Đăng nhập và đặt lại mật khẩu | Internet | Dịch vụ danh tính, phiên đăng nhập, quy trình khôi phục |
| API tạo đơn hàng | Internet qua API gateway | Kiểm tra quyền sở hữu đơn, dịch vụ đơn hàng, cơ sở dữ liệu |
| Webhook thanh toán | Nhà cung cấp thanh toán | Xác minh chữ ký, chống xử lý lặp, hàng đợi sự kiện |
| Tải hóa đơn | Người dùng đã đăng nhập | Kiểm tra tệp, worker, kho đối tượng |
| Cổng quản trị | VPN và nhóm quản trị | SSO, MFA, quyền quản trị và nhật ký thao tác |
| Pipeline triển khai | Kho mã và CI/CD | Quyền runner, secrets, artifact và quyền triển khai production |

Nhóm rà soát không dừng ở việc xác nhận sáu điểm vào tồn tại. Với API tạo đơn hàng, nhóm kiểm tra xem người dùng có thể đọc hoặc sửa đơn của người khác hay không. Với webhook, nhóm xác minh nguồn gửi và cách chống phát lại sự kiện. Với worker xử lý hóa đơn, nhóm kiểm tra danh tính cloud chỉ có quyền trên vùng lưu trữ cần thiết hay không. Với pipeline, nhóm xác định pull request từ nguồn không tin cậy có thể truy cập secrets hoặc kích hoạt triển khai hay không.

Kết quả là một danh sách có chủ sở hữu, ranh giới tin cậy, dữ liệu và quyền liên quan, đường tấn công giả định, bằng chứng xác minh và hành động xử lý. Danh sách này giúp nhóm chọn đúng điểm cần gia cố và xác định phạm vi kiểm thử tiếp theo.

## 8. Tự kiểm tra

Khi hoàn thành việc nhận diện điểm vào, hãy tự trả lời:

1. Những điểm nào cho phép tác nhân bên ngoài, đối tác, người dùng nội bộ hoặc workload tương tác với hệ thống?
2. Mỗi điểm vào dùng giao thức, danh tính và quyền nào; có chủ sở hữu rõ ràng không?
3. Dữ liệu đi qua những ranh giới tin cậy nào trước khi tới dịch vụ hoặc kho dữ liệu?
4. Một điểm vào có thể kích hoạt thành phần nào và thành phần đó có quyền gì?
5. Những điểm nào đang công khai hoặc có quyền cao nhưng không còn cần thiết?
6. Bằng chứng nào xác nhận một điểm vào đã được đóng hoặc gia cố?
7. Sự kiện thay đổi nào sẽ khiến bản đồ cần được cập nhật?

Nếu chưa thể trả lời một câu hỏi, hãy ghi rõ phần thông tin còn thiếu, nguồn cần kiểm chứng và người chịu trách nhiệm. Một bản đồ điểm vào hữu ích phải phản ánh được hệ thống đang chạy, chỉ ra được đường tới tài sản quan trọng và hỗ trợ quyết định gia cố có thể kiểm chứng.
# Điểm kẻ tấn công có thể đi vào

Bề mặt tấn công (*attack surface*) là tập hợp các tài sản, giao diện và điểm tương tác mà qua đó một tác nhân có thể tiếp cận, gửi dữ liệu, yêu cầu thao tác hoặc tác động đến hệ thống. Mỗi điểm vào có thể tạo cơ hội để truy cập trái phép, làm lộ dữ liệu, thay đổi cấu hình, gián đoạn dịch vụ hoặc di chuyển sang thành phần khác.

Bề mặt tấn công không chỉ là những cổng mạng đang mở. Nó bao gồm trang đăng nhập, API, chức năng tải tệp, tài khoản quản trị, danh tính dịch vụ, quyền trên cloud, kết nối của đối tác, pipeline triển khai, thư viện phần mềm và cả những tài nguyên cũ vẫn còn truy cập được. Một điểm vào có thể nằm trực tiếp trên Internet hoặc chỉ có thể tiếp cận sau khi một tài khoản, máy trạm hay dịch vụ trung gian bị chiếm quyền.

Trong thiết kế bảo mật, xác định bề mặt tấn công giúp trả lời ba câu hỏi thực tế: hệ thống có những gì, ai hoặc thành phần nào có thể tiếp cận chúng, và từ một điểm vào có thể đi đến tài sản hay dữ liệu nào. Khi có câu trả lời, nhóm phát triển và vận hành mới có thể ưu tiên gia cố đúng chỗ, kiểm thử trong phạm vi được phép và nhận biết khi bề mặt thay đổi.

## Phân biệt các khái niệm liên quan

Các thuật ngữ dưới đây có liên quan nhưng mô tả những phần khác nhau của một vấn đề bảo mật:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tài sản (*asset*) | Thành phần có giá trị cần bảo vệ hoặc duy trì hoạt động | API thanh toán, cơ sở dữ liệu khách hàng, tài khoản cloud, kho mã nguồn |
| Điểm vào (*entry point*) | Giao diện hoặc cơ chế cho phép một tác nhân tương tác với tài sản | Endpoint đăng nhập, webhook, cổng VPN, giao diện quản trị cloud |
| Vectơ tấn công (*attack vector*) | Cách một tác nhân lợi dụng điểm vào hoặc một điều kiện để thực hiện hành vi tấn công | Lạm dụng phiên đăng nhập bị đánh cắp, gửi dữ liệu không hợp lệ qua API |
| Lỗ hổng (*vulnerability*) | Điểm yếu trong thiết kế, mã, cấu hình hoặc vận hành có thể bị khai thác | API thiếu kiểm tra quyền trên từng bản ghi, dịch vụ dùng phiên bản thư viện lỗi thời |
| Đường tấn công (*attack path*) | Chuỗi bước nối nhiều điểm vào, quyền và thành phần để đạt mục tiêu | Tài khoản nhà cung cấp bị chiếm quyền → pipeline triển khai → môi trường chạy ứng dụng → dữ liệu khách hàng |
| Bề mặt tấn công | Toàn bộ phạm vi tài sản và điểm tương tác có thể bị tác động | Tập hợp các ứng dụng, API, danh tính, hạ tầng, tích hợp và pipeline của một dịch vụ |

Một điểm vào không nhất thiết là lỗ hổng. Chẳng hạn, endpoint đăng nhập là điểm vào hợp lệ và cần thiết; nó trở thành rủi ro cao nếu cơ chế xác thực, giới hạn thử đăng nhập, quản lý phiên hoặc quy trình khôi phục tài khoản có điểm yếu. Ngược lại, một lỗ hổng ở thành phần không thể tiếp cận từ bất kỳ đường nào trong mô hình đe dọa có thể có mức ưu tiên khác với lỗ hổng tương tự ở dịch vụ công khai.

## Những khu vực tạo nên bề mặt tấn công

Một hệ thống hiện đại thường có nhiều lớp. Kiểm kê chỉ máy chủ và địa chỉ IP sẽ bỏ sót các giao diện logic, danh tính và đường triển khai có thể dẫn đến cùng một tài sản.

| Khu vực | Điểm vào thường gặp | Nội dung cần kiểm kê |
|---|---|---|
| Ứng dụng web và di động | Đăng nhập, đăng ký, đặt lại mật khẩu, tải tệp, tìm kiếm, nhập/xuất dữ liệu, chức năng quản trị, kết nối WebSocket | Luồng nghiệp vụ, loại dữ liệu nhận vào, kiểm tra đầu vào, phân quyền, quản lý phiên, phiên bản ứng dụng |
| API và tích hợp | REST, GraphQL, API nội bộ, webhook, callback OAuth, endpoint dành cho đối tác | Đường dẫn và phương thức, cơ chế xác thực, phạm vi token, quyền trên từng đối tượng, giới hạn tốc độ, xác minh chữ ký webhook |
| Danh tính và quyền truy cập | Tài khoản người dùng, tài khoản quản trị, tài khoản dịch vụ, SSO, OAuth/OIDC, SCIM, VPN, khóa truy cập | Chủ sở hữu, vòng đời tài khoản, MFA, quyền được cấp, thời hạn thông tin xác thực, quy trình thu hồi và khôi phục |
| Cloud và nền tảng chạy | Load balancer, máy ảo, container, Kubernetes API, kho lưu trữ, cơ sở dữ liệu, bảng điều khiển quản trị, dịch vụ quản lý bí mật | Tài nguyên công khai, chính sách IAM, cấu hình mạng, quyền workload, mã hóa, cấu hình sao lưu và nhật ký |
| Mạng | DNS, địa chỉ IP, cổng dịch vụ, ingress/egress, VPN, bastion, mạng quản trị, kết nối giữa các vùng | Phạm vi có thể định tuyến, quy tắc tường lửa, phân đoạn mạng, giao thức quản trị và đường kết nối ra ngoài |
| Chuỗi cung ứng phần mềm | Kho mã nguồn, CI/CD runner, registry gói, image container, hệ thống build, nhà cung cấp và công cụ bên thứ ba | Quyền ghi và phê duyệt, nguồn gốc artifact, dependency, secret trong pipeline, chữ ký và quy trình cập nhật |
| Vận hành và hỗ trợ | Cổng hỗ trợ, công cụ quan sát, hệ thống quản lý thiết bị, tài khoản nhà thầu, giao diện xử lý sự cố | Vai trò vận hành, quyền truy cập từ xa, dữ liệu được xem hoặc xuất, cách ghi nhận và phê duyệt thao tác |

Các điểm vào có thể được phân loại theo khả năng tiếp cận:

- **Bên ngoài:** có thể truy cập từ Internet, chẳng hạn trang web công khai, API đối tác, cổng VPN hoặc DNS trỏ đến dịch vụ.
- **Nội bộ:** chỉ có thể truy cập từ mạng, thiết bị hoặc danh tính đã được cấp quyền. “Nội bộ” không đồng nghĩa với an toàn; một máy trạm hoặc tài khoản nội bộ bị chiếm quyền có thể mở ra các điểm vào này.
- **Đối tác và bên thứ ba:** được tiếp cận thông qua kết nối liên tổ chức, tài khoản nhà cung cấp, ứng dụng SaaS, webhook hoặc thành phần phần mềm dùng chung.
- **Quản trị và triển khai:** thường có quyền tác động rộng đến cấu hình, mã nguồn hoặc môi trường chạy, vì vậy cần được xem như một phần quan trọng của bề mặt tấn công.

## Bề mặt tấn công, luồng dữ liệu và ranh giới tin cậy

Điểm vào chỉ cho biết nơi một tương tác bắt đầu. Để hiểu tác động, cần lần theo dữ liệu và quyền từ điểm đó đến các thành phần phía sau.

**Luồng dữ liệu** mô tả dữ liệu đi từ đâu, qua thành phần nào, được xử lý hoặc lưu ở đâu và được gửi cho ai. **Ranh giới tin cậy** là nơi dữ liệu, danh tính hoặc quyền đi qua một miền có mức độ tin cậy khác, ví dụ từ trình duyệt của khách hàng vào API, từ dịch vụ ứng dụng sang nhà cung cấp thanh toán, hoặc từ pipeline build sang môi trường production.

Sơ đồ khái quát dưới đây minh họa một ứng dụng SaaS. Mũi tên biểu diễn luồng tương tác hoặc dữ liệu; các khung biểu diễn những miền cần xem xét về quyền và mức độ tin cậy.

```mermaid
flowchart LR
    U[Người dùng Internet] --> EDGE[WAF / Load balancer]
    EDGE --> WEB[Ứng dụng web]
    EDGE --> API[API công khai]
    IDP[Nhà cung cấp danh tính] <--> WEB
    IDP <--> API
    WEB --> SVC[Dịch vụ nghiệp vụ]
    API --> SVC
    SVC --> DB[(Cơ sở dữ liệu)]
    SVC <--> PAY[Đối tác thanh toán]
    DEV[Kho mã nguồn và CI/CD] --> DEPLOY[Môi trường triển khai]
    DEPLOY --> WEB
    DEPLOY --> API
```

Khi đọc sơ đồ, hãy đặt câu hỏi ở từng ranh giới:

1. Tác nhân nào có thể gửi yêu cầu hoặc dữ liệu qua ranh giới này?
2. Danh tính nào được xác minh, và quyền nào được kiểm tra trước khi thao tác được thực hiện?
3. Dữ liệu nhạy cảm nào đi qua, được lưu lại hoặc được chuyển tiếp?
4. Thành phần nhận dữ liệu có kiểm tra định dạng, kích thước, nguồn gửi và ngữ cảnh nghiệp vụ không?
5. Nếu thành phần này bị chiếm quyền, nó có thể truy cập tiếp tài sản nào?

Ví dụ, một webhook thanh toán có thể là điểm vào của đối tác. Việc xác minh nguồn gửi và chữ ký giúp kiểm tra tính xác thực của thông điệp; kiểm tra mã giao dịch, trạng thái và tính lặp giúp tránh xử lý sai nghiệp vụ. Sau đó, quyền của dịch vụ xử lý webhook cần được giới hạn để một sự cố ở điểm vào này không tự động cho phép đọc toàn bộ dữ liệu hoặc thay đổi cấu hình hệ thống.

## Cách lập bản đồ bề mặt tấn công

Việc lập bản đồ nên bắt đầu từ phạm vi dịch vụ và được cập nhật khi kiến trúc thay đổi. Có thể thực hiện theo quy trình sau:

### 1. Xác định phạm vi và mục tiêu bảo vệ

Ghi rõ hệ thống nào thuộc phạm vi, môi trường nào được xem xét (development, staging, production), vùng mạng, tài khoản cloud, miền DNS, ứng dụng SaaS, nhà cung cấp và nhóm chịu trách nhiệm. Xác định dữ liệu hoặc hoạt động quan trọng cần bảo vệ, chẳng hạn dữ liệu khách hàng, giao dịch, thông tin xác thực, tính sẵn sàng của API và khả năng triển khai phần mềm.

Phạm vi phải đủ cụ thể để nhóm có thể kiểm kê và kiểm thử. Nếu một thành phần do bên thứ ba quản lý, hãy ghi nhận mối phụ thuộc và quyền quan sát hiện có; không mặc định rằng quyền kiểm thử của tổ chức bao gồm hạ tầng của nhà cung cấp.

### 2. Kiểm kê tài sản

Thu thập tài sản từ nhiều nguồn phù hợp với hệ thống: danh mục dịch vụ, cấu hình cloud, DNS và chứng thư, bộ định tuyến hoặc firewall, API gateway, hệ thống danh tính, kho mã nguồn, pipeline, registry, công cụ quan sát và danh sách nhà cung cấp.

Mỗi bản ghi nên có tối thiểu các trường sau:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Tên và loại tài sản | Đây là ứng dụng, API, tài khoản, workload, dữ liệu hay công cụ nào? |
| Chủ sở hữu | Nhóm hoặc cá nhân nào chịu trách nhiệm? |
| Môi trường và vị trí | Tài sản nằm ở đâu, thuộc môi trường nào? |
| Mức độ tiếp cận | Công khai, nội bộ, chỉ dành cho đối tác hay chỉ dùng quản trị? |
| Dữ liệu và mức quan trọng | Tài sản xử lý dữ liệu gì, ảnh hưởng thế nào nếu mất tính bí mật, toàn vẹn hoặc sẵn sàng? |
| Danh tính và quyền | Tài khoản hoặc dịch vụ nào có thể truy cập, với quyền gì? |
| Phụ thuộc | Tài sản gọi đến hoặc nhận dữ liệu từ thành phần nào? |
| Trạng thái | Đang hoạt động, tạm thời, sắp ngừng hay chưa rõ chủ sở hữu? |

Đối chiếu nhiều nguồn giúp phát hiện tài sản bị bỏ quên, tài nguyên thử nghiệm còn công khai, tài khoản dịch vụ không còn chủ sở hữu và các tên miền hoặc endpoint cũ vẫn hoạt động.

### 3. Liệt kê điểm vào cho từng tài sản

Với mỗi ứng dụng hoặc dịch vụ, liệt kê các giao diện mà tác nhân có thể tương tác. Đừng chỉ ghi tên sản phẩm. Hãy ghi rõ endpoint, luồng đăng nhập, chức năng, giao thức, nhóm người dùng, loại token, quyền cần có và cách giới hạn truy cập.

Ví dụ, một API có thể có endpoint dành cho khách hàng, endpoint quản trị, webhook và API nội bộ. Chúng có thể chạy trên cùng một nền tảng nhưng có mức độ tiếp cận, dữ liệu và yêu cầu phân quyền khác nhau. Tách chúng thành các điểm vào riêng sẽ giúp kiểm tra quyền và ưu tiên chính xác hơn.

### 4. Vẽ luồng dữ liệu và ranh giới tin cậy

Nối các điểm vào với dịch vụ xử lý, kho dữ liệu, hệ thống danh tính và bên thứ ba. Đánh dấu nơi dữ liệu đi qua ranh giới, nơi quyền được nâng lên hoặc chuyển đổi, và nơi một thành phần có thể gọi thành phần khác. Với luồng quan trọng, ghi rõ dữ liệu nhạy cảm, giao thức, cơ chế xác thực và mục đích xử lý.

### 5. Xác định đường tấn công có thể xảy ra

Tìm các chuỗi liên kết giữa điểm vào và mục tiêu có giá trị. Ví dụ:

- Một tài khoản người dùng bị chiếm quyền có thể truy cập chức năng xuất dữ liệu nếu phân quyền nghiệp vụ không được kiểm tra đầy đủ.
- Một khóa của tài khoản dịch vụ có phạm vi quá rộng có thể cho phép truy cập nhiều tài nguyên cloud hơn mức cần thiết.
- Quyền ghi vào kho mã nguồn hoặc pipeline có thể ảnh hưởng đến artifact được triển khai lên production.
- Một tài khoản hỗ trợ của nhà cung cấp có thể mở đường vào công cụ vận hành nếu quyền truy cập từ xa không được giới hạn.

Đây là các giả thuyết để đánh giá và kiểm thử có kiểm soát, không phải kết luận rằng hệ thống chắc chắn có lỗ hổng. Cần xác minh từng mắt xích: khả năng tiếp cận, xác thực, phân quyền, cấu hình, kiểm soát và khả năng phát hiện.

### 6. Xác minh và duy trì bản đồ

Đối chiếu bản đồ với cấu hình thực tế và chủ sở hữu tài sản. Ghi lại nguồn dữ liệu, thời điểm kiểm tra, trạng thái xác minh và phần còn chưa rõ. Tự động hóa việc phát hiện thay đổi nếu có thể, nhưng vẫn cần người chịu trách nhiệm xác nhận tài sản, mục đích và mức độ quan trọng.

## Ví dụ: lập bản đồ cho một dịch vụ SaaS

Giả sử một dịch vụ quản lý đơn hàng có giao diện web, API cho ứng dụng di động, đăng nhập qua nhà cung cấp danh tính, cơ sở dữ liệu trên cloud, tích hợp thanh toán và pipeline CI/CD.

| Tài sản | Điểm vào | Quyền hoặc dữ liệu liên quan | Câu hỏi ưu tiên |
|---|---|---|---|
| Giao diện web | Đăng nhập, đặt lại mật khẩu, tải hóa đơn | Phiên người dùng, dữ liệu đơn hàng | Có MFA cho tài khoản đặc quyền không? Phiên có được thu hồi khi đăng xuất hoặc khóa tài khoản không? |
| API đơn hàng | Endpoint đọc, tạo và cập nhật đơn | Token người dùng, dữ liệu khách hàng | Mỗi thao tác có kiểm tra quyền trên đúng đơn hàng không? |
| Tích hợp thanh toán | Webhook từ đối tác | Trạng thái giao dịch, mã đơn hàng | Thông điệp có được xác minh và xử lý lặp an toàn không? |
| Cloud | Bảng điều khiển, IAM, workload và kho dữ liệu | Quyền quản trị, khóa dịch vụ, dữ liệu lưu trữ | Tài nguyên nào công khai? Vai trò workload có quyền tối thiểu không? |
| CI/CD | Kho mã nguồn, runner, registry và bước triển khai | Mã nguồn, secret, artifact production | Ai có quyền thay đổi pipeline và phê duyệt triển khai? Artifact có thể truy xuất nguồn gốc không? |

Từ bảng này, nhóm có thể nối các đường truy cập. Chẳng hạn, API nhận token từ nhà cung cấp danh tính, kiểm tra quyền rồi gọi dịch vụ đơn hàng để đọc cơ sở dữ liệu. Pipeline lại có quyền triển khai API lên cloud. Hai đường này có mục tiêu và kiểm soát khác nhau: đường API tập trung vào xác thực, phân quyền và dữ liệu; đường triển khai tập trung vào quyền kho mã nguồn, secret, phê duyệt build và quyền của workload.

## Ưu tiên giảm bề mặt tấn công

Không phải mọi điểm vào đều có mức rủi ro như nhau. Ưu tiên nên dựa trên khả năng tiếp cận, mức quan trọng của tài sản, độ nhạy của dữ liệu, quyền mà điểm vào có thể đạt được, mức độ yếu của kiểm soát hiện tại và khả năng phát hiện sự cố.

Những trường hợp thường cần được xem xét sớm gồm:

- Giao diện quản trị hoặc dịch vụ nhạy cảm có thể truy cập từ Internet.
- Luồng đăng nhập, khôi phục tài khoản, cấp token và quản lý phiên.
- API xử lý dữ liệu nhạy cảm hoặc thực hiện thao tác có tác động lớn.
- Danh tính dịch vụ, khóa truy cập và vai trò cloud có quyền rộng.
- Kho mã nguồn, runner, registry và pipeline có thể tác động đến production.
- Tài nguyên công khai, dịch vụ cũ, endpoint không có chủ sở hữu hoặc tích hợp không còn sử dụng.

Để giảm rủi ro, có thể áp dụng các biện pháp theo từng lớp:

1. **Loại bỏ điểm vào không cần thiết:** ngừng dịch vụ cũ, xóa endpoint và tài khoản không dùng, thu hồi khóa hết mục đích, đóng cổng quản trị không cần công khai.
2. **Giới hạn khả năng tiếp cận:** đặt dịch vụ sau gateway phù hợp, giới hạn nguồn truy cập, phân đoạn mạng và tách mặt phẳng quản trị khỏi luồng người dùng.
3. **Bảo vệ danh tính:** bật MFA cho tài khoản quan trọng, dùng danh tính riêng cho workload, giới hạn phạm vi và thời hạn token, rà soát quyền định kỳ, thu hồi quyền khi không còn nhu cầu.
4. **Kiểm soát dữ liệu và thao tác:** xác thực mọi yêu cầu, kiểm tra quyền ở phía máy chủ cho từng tài nguyên và hành động, xác minh webhook, kiểm tra dữ liệu đầu vào và giới hạn kích thước hoặc tần suất phù hợp.
5. **Gia cố cloud và mạng:** dùng cấu hình an toàn, quyền tối thiểu, mã hóa, quản lý secret tập trung, quy tắc ingress/egress rõ ràng và nhật ký cho các thao tác quản trị.
6. **Bảo vệ chuỗi cung ứng:** giới hạn quyền ghi và phê duyệt, kiểm soát dependency, bảo vệ runner và secret, xác minh nguồn gốc artifact, ký và kiểm tra artifact trước khi triển khai.
7. **Tăng khả năng phát hiện:** ghi nhật ký xác thực và thao tác đặc quyền, theo dõi thay đổi cấu hình và quyền, cảnh báo truy cập bất thường, bảo đảm log có thể được đối chiếu khi điều tra.

Giảm bề mặt tấn công không có nghĩa là xóa mọi giao diện. Một sản phẩm cần API và tích hợp để hoạt động. Mục tiêu là chỉ giữ những điểm vào có lý do nghiệp vụ rõ ràng, có chủ sở hữu, có kiểm soát tương xứng và có thể quan sát.

## Kiểm thử bề mặt tấn công trong phạm vi được phép

Kiểm thử cần dựa trên bản đồ và phạm vi đã được phê duyệt. Trước khi thực hiện, xác định rõ tài sản, môi trường, khoảng thời gian, nguồn kiểm thử, loại hoạt động được phép, giới hạn tải và đầu mối xử lý khi có sự cố. Với dịch vụ của đối tác hoặc bên thứ ba, cần xác nhận quyền kiểm thử tương ứng.

Một vòng kiểm thử có thể gồm:

- Xác nhận tài sản và điểm vào thực tế có khớp với danh mục hay không.
- Kiểm tra cơ chế xác thực, phân quyền, cấu hình mạng và khả năng tiếp cận theo vai trò đã định.
- Rà soát các endpoint cũ, tài khoản không còn chủ sở hữu, quyền dư thừa và tài nguyên cloud công khai.
- Kiểm tra luồng dữ liệu nhạy cảm, nhật ký, cảnh báo và khả năng thu hồi quyền.
- Ghi nhận bằng chứng, mức ảnh hưởng, điều kiện tái hiện an toàn, chủ sở hữu khắc phục và thời hạn xử lý.

Kết quả kiểm thử nên phân biệt rõ phát hiện đã xác minh, giả thuyết cần kiểm tra thêm và giới hạn của phạm vi. Một kết quả “không phát hiện” chỉ phản ánh những tài sản, thời điểm và kỹ thuật đã được kiểm tra.

## Theo dõi thay đổi của bề mặt tấn công

Bề mặt tấn công thay đổi cùng sản phẩm và môi trường vận hành. Một bản phát hành có thể thêm endpoint; một thay đổi DNS có thể đưa dịch vụ ra Internet; một vai trò IAM mới có thể mở rộng quyền; một nhà cung cấp mới có thể tạo kết nối dữ liệu; một pipeline mới có thể thêm đường triển khai.

Những thay đổi nên được theo dõi gồm:

- Tên miền, chứng thư, địa chỉ IP, cổng và endpoint mới hoặc biến mất.
- Tài nguyên cloud được tạo, chuyển vùng, đổi trạng thái công khai hoặc thay chính sách IAM.
- Tài khoản người dùng, tài khoản dịch vụ, ứng dụng OAuth và quyền đặc biệt được cấp hoặc thu hồi.
- API, webhook, tích hợp đối tác và luồng dữ liệu mới.
- Thay đổi kho mã nguồn, runner, dependency, image và quyền triển khai.
- Tài sản không có chủ sở hữu, tài nguyên tồn tại lâu hơn dự kiến hoặc dịch vụ không còn được sử dụng.

Mỗi thay đổi quan trọng cần được gắn với người phê duyệt, chủ sở hữu, mục đích, thời điểm và biện pháp kiểm soát. Khi một điểm vào được thêm mới, hãy cập nhật bản đồ và đánh giá lại đường đi đến dữ liệu hoặc quyền quan trọng. Khi một điểm vào bị loại bỏ, xác minh rằng DNS, khóa, tài khoản, quyền và tài nguyên liên quan cũng đã được thu hồi.

Một số chỉ số hữu ích để theo dõi xu hướng gồm số tài sản chưa có chủ sở hữu, số endpoint công khai chưa được xác nhận, số tài khoản đặc quyền không dùng MFA, số quyền có phạm vi rộng, số tài nguyên cũ chưa xử lý và thời gian trung bình từ khi phát hiện thay đổi đến khi được đánh giá. Chỉ số cần gắn với mục tiêu và phạm vi rõ ràng; giảm số lượng điểm vào không tự động chứng minh hệ thống an toàn hơn nếu các điểm vào còn lại vẫn có quyền quá rộng.

## Những nhầm lẫn thường gặp

- **Chỉ quét cổng mạng là đã kiểm kê đầy đủ.** Cách này có thể bỏ sót API logic, quyền danh tính, ứng dụng SaaS, pipeline, webhook và các giao diện chỉ truy cập được sau xác thực.
- **Dịch vụ nội bộ không thuộc bề mặt tấn công.** Một dịch vụ nội bộ vẫn có thể bị tiếp cận sau khi thiết bị, tài khoản hoặc workload khác bị chiếm quyền.
- **Có xác thực nghĩa là đã an toàn.** Xác thực trả lời “ai đang truy cập”; phân quyền phải tiếp tục trả lời “được phép làm gì trên tài nguyên nào”.
- **Tài sản không có lỗ hổng đã biết thì không cần quản lý.** Tài sản vẫn có thể bị cấu hình sai, bị cấp quyền quá rộng hoặc trở thành đường nối đến thành phần khác.
- **Bản đồ lập một lần là đủ.** Bề mặt thay đổi theo mã nguồn, cấu hình, danh tính, nhà cung cấp và môi trường chạy; danh mục cũ có thể gây cảm giác an toàn sai lệch.
- **Mọi điểm vào có cùng mức ưu tiên.** Cần xét khả năng tiếp cận, quyền, dữ liệu, tác động và kiểm soát hiện có để phân bổ nguồn lực hợp lý.

## Tự kiểm tra

1. Một endpoint đăng nhập hợp lệ có phải tự thân là lỗ hổng không? Vì sao?
2. Vì sao một API chỉ dành cho mạng nội bộ vẫn cần được đưa vào bản đồ bề mặt tấn công?
3. Khi một webhook nhận thông điệp từ đối tác, cần xem xét những ranh giới tin cậy và kiểm soát nào?
4. Vì sao quyền ghi vào pipeline CI/CD có thể tạo đường đến môi trường production?
5. Những thay đổi nào trong DNS, IAM, cloud hoặc tích hợp cần kích hoạt việc đánh giá lại bản đồ?

## Kết luận

Bề mặt tấn công là bức tranh về tài sản và mọi điểm mà tác nhân có thể tương tác với hệ thống. Bức tranh này chỉ có giá trị khi nối được điểm vào với danh tính, quyền, luồng dữ liệu, ranh giới tin cậy và các đường dẫn đến tài sản quan trọng. Một quy trình tốt bắt đầu bằng phạm vi rõ ràng, kiểm kê có chủ sở hữu, xác minh điểm vào, ưu tiên theo rủi ro, giảm quyền và giao diện không cần thiết, rồi cập nhật liên tục khi hệ thống thay đổi.
