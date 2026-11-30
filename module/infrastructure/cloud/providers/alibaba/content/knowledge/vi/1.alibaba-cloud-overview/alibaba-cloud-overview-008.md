# Mô hình triển khai public cloud, hybrid cloud và multicloud trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Khi xây dựng ứng dụng trên Alibaba Cloud, quyết định đầu tiên không chỉ là chọn ECS, ACK hay cơ sở dữ liệu. Nhóm kiến trúc còn phải xác định **ứng dụng và dữ liệu sẽ chạy ở đâu, những môi trường nào cần kết nối, ai vận hành từng phần và hệ thống phục hồi ra sao khi một thành phần gặp sự cố**. Đó là quyết định về mô hình triển khai đám mây.

Trong phạm vi học phần **CLOUD_PROVIDERS_ALIBABA**, ba mô hình cần phân biệt là:

- **Public cloud:** sử dụng tài nguyên và dịch vụ do nhà cung cấp đám mây công cộng vận hành; ví dụ triển khai ứng dụng, mạng và dữ liệu trên Alibaba Cloud.
- **Hybrid cloud:** kết hợp hạ tầng riêng (trung tâm dữ liệu tại doanh nghiệp hoặc private cloud) với public cloud và thiết lập cơ chế kết nối, quản trị, trao đổi dữ liệu giữa các môi trường.
- **Multicloud:** sử dụng dịch vụ của từ hai nhà cung cấp public cloud trở lên, chẳng hạn Alibaba Cloud và một nhà cung cấp khác, cho các phần khác nhau hoặc cùng một hệ thống.

Sau bài học, người học có thể phân biệt ba mô hình; chọn phương án phù hợp với yêu cầu về độ trễ, dữ liệu, khả năng mở rộng, vận hành và chi phí; phác thảo kiến trúc bằng các dịch vụ cốt lõi của Alibaba Cloud; và lập kế hoạch kiểm thử kết nối, bảo mật, khả năng chịu lỗi.

## 2. Hiểu đúng các khái niệm nền tảng

### 2.1. Mô hình triển khai khác mô hình dịch vụ

**Mô hình triển khai** trả lời câu hỏi tài nguyên nằm trong môi trường nào và các môi trường liên kết thế nào. **Mô hình dịch vụ** trả lời câu hỏi nhà cung cấp quản lý đến tầng nào.

| Góc nhìn | Câu hỏi chính | Ví dụ trên Alibaba Cloud |
| --- | --- | --- |
| Public / hybrid / multicloud | Hệ thống chạy ở những môi trường, nhà cung cấp nào? | Một VPC trên Alibaba Cloud; VPC kết nối trung tâm dữ liệu; Alibaba Cloud kết hợp cloud khác |
| IaaS | Ai quản lý máy ảo, hệ điều hành, ứng dụng? | Elastic Compute Service (ECS) |
| Nền tảng container / ứng dụng được quản lý | Ai quản lý hạ tầng triển khai và điều phối? | Container Service for Kubernetes (ACK), Serverless App Engine (SAE) |
| Dịch vụ cơ sở dữ liệu được quản lý | Ai quản lý các tác vụ nền tảng của cơ sở dữ liệu? | ApsaraDB RDS, PolarDB tùy lựa chọn |
| Serverless | Mã xử lý được kích hoạt và co giãn theo mô hình nào? | Function Compute |

Một hệ thống **public cloud** vẫn có thể dùng máy ảo IaaS, dịch vụ quản lý hoặc serverless. Tương tự, **hybrid** và **multicloud** mô tả cách kết hợp môi trường, không bắt buộc dùng một công nghệ chạy ứng dụng cụ thể.

### 2.2. Region, zone và ranh giới hệ thống

Alibaba Cloud tổ chức nhiều tài nguyên theo **region** (vùng địa lý) và **zone** (miền khả dụng trong region). Phân bố thành phần trên nhiều zone có thể giảm rủi ro khi một zone gặp sự cố, nhưng **đa zone không đồng nghĩa đa cloud**; cả hai vẫn thuộc cùng một nhà cung cấp. Phân bố qua nhiều region cũng chưa phải multicloud.

Các khái niệm dễ nhầm lẫn:

- **Private cloud** là môi trường đám mây được dành riêng theo mô hình sở hữu, kiểm soát hoặc triển khai nhất định; **on-premises** là hạ tầng đặt tại cơ sở doanh nghiệp. Hai khái niệm có thể giao nhau nhưng không hoàn toàn đồng nhất.
- **Hybrid cloud** nhấn mạnh kết nối và phối hợp giữa môi trường riêng với public cloud.
- **Multicloud** nhấn mạnh có nhiều nhà cung cấp public cloud. Một kiến trúc vừa có trung tâm dữ liệu riêng vừa dùng Alibaba Cloud và cloud khác có thể **đồng thời là hybrid và multicloud**.
- Tài nguyên bên trong **public cloud** vẫn có thể được cô lập bằng VPC, mạng riêng và kiểm soát truy cập. Tên gọi public cloud **không có nghĩa mọi ECS hoặc cơ sở dữ liệu đều phải có IP công cộng**.

## 3. Mô hình public cloud

### 3.1. Cách hoạt động

Ở mô hình này, doanh nghiệp triển khai khối lượng công việc chủ yếu trên Alibaba Cloud, dùng các dịch vụ theo nhu cầu và trả phí theo hình thức tính phí áp dụng cho từng tài nguyên. Nhà cung cấp chịu trách nhiệm vận hành cơ sở hạ tầng nền; khách hàng vẫn phải cấu hình đúng mạng, danh tính, dữ liệu, hệ điều hành và ứng dụng trong phạm vi mình quản lý.

Một ứng dụng web Java/Spring Boot điển hình gồm:

1. Người dùng truy cập tên miền qua HTTPS.
2. Bộ cân bằng tải phân phối lưu lượng đến dịch vụ chạy trên ECS, ACK hoặc nền tảng ứng dụng phù hợp.
3. Ứng dụng truy cập cơ sở dữ liệu được quản lý bằng địa chỉ mạng riêng.
4. Tệp tĩnh và đối tượng được lưu ở Object Storage Service (OSS) với quyền truy cập thích hợp.
5. Nhật ký, số liệu vận hành và cảnh báo được tập trung phục vụ giám sát.

~~~mermaid
flowchart TB
    U[Người dùng] --> DNS[DNS và HTTPS]
    DNS --> LB[Load Balancer]
    subgraph VPC["Alibaba Cloud - VPC"]
        LB --> APP1[Ứng dụng - Zone A]
        LB --> APP2[Ứng dụng - Zone B]
        APP1 --> DB[(RDS / PolarDB)]
        APP2 --> DB
    end
    APP1 --> OSS[(OSS)]
    APP2 --> OSS
    APP1 -. Nhật ký / chỉ số .-> OBS[CloudMonitor / Simple Log Service]
    APP2 -. Nhật ký / chỉ số .-> OBS
~~~

*Đây là sơ đồ logic. Cấu hình thực tế về khả năng đa zone, endpoint riêng, TLS và mức sẵn sàng phụ thuộc từng sản phẩm, region và gói dịch vụ.*

### 3.2. Nhóm dịch vụ liên quan trên Alibaba Cloud

| Nhu cầu | Dịch vụ hoặc cơ chế tiêu biểu | Điểm thiết kế cần chú ý |
| --- | --- | --- |
| Mạng riêng | Virtual Private Cloud (VPC), vSwitch, route table, security group | Chia mạng theo chức năng, đặt chính sách mặc định hạn chế |
| Máy chủ ứng dụng | ECS, Auto Scaling | Cập nhật bản vá, cấu hình image, health check và co giãn |
| Container / nền tảng ứng dụng | ACK, SAE | Phiên bản runtime, phân quyền workload, triển khai nhiều bản sao |
| Điều phối lưu lượng | Các dịch vụ Server Load Balancer phù hợp | TLS, kiểm tra sức khỏe, đường vào công cộng hoặc nội bộ |
| Dữ liệu quan hệ | ApsaraDB RDS, PolarDB | Sao lưu, phục hồi, độ sẵn sàng, kết nối riêng và quyền truy cập |
| Lưu trữ đối tượng | OSS | Chính sách bucket, mã hóa, vòng đời dữ liệu, quyền truy cập tối thiểu |
| Danh tính và khóa | Resource Access Management (RAM), Key Management Service (KMS) | Vai trò, khóa, rotation và tách quyền vận hành |
| Quan sát | CloudMonitor, Simple Log Service | Thu thập, lưu giữ, cảnh báo và quyền truy cập log |

### 3.3. Khi nào phù hợp?

Public cloud thường phù hợp khi tạo sản phẩm mới, cần mở rộng theo lưu lượng, muốn rút ngắn thời gian cấp phát hạ tầng hoặc không có ràng buộc phải giữ hệ thống lõi trong trung tâm dữ liệu riêng. Ví dụ, nền tảng học trực tuyến có thể chạy API trên ACK, dùng RDS cho dữ liệu nghiệp vụ và OSS cho tài liệu học.

Các đánh đổi cần tính đến gồm phụ thuộc vào nhà cung cấp, cấu hình bảo mật sai, giới hạn dịch vụ theo region, chi phí truyền dữ liệu ra ngoài và khó khăn khi di chuyển khỏi API/dịch vụ đặc thù. Thiết kế tốt phải dựa trên nhu cầu thực tế; **đưa mọi thành phần lên cloud không tự động tạo ra hệ thống an toàn hoặc chịu lỗi**.

## 4. Mô hình hybrid cloud

### 4.1. Cách hoạt động

Hybrid cloud phù hợp khi doanh nghiệp có hệ thống tại chỗ cần tiếp tục vận hành, nhưng muốn sử dụng khả năng mở rộng và dịch vụ trên Alibaba Cloud. Ví dụ, dữ liệu giao dịch chính vẫn nằm trong trung tâm dữ liệu doanh nghiệp, còn cổng học tập, API hoặc xử lý theo đợt chạy trên Alibaba Cloud.

Một yêu cầu cốt lõi là **kết nối có kiểm soát** giữa hai miền mạng:

- **VPN Gateway**: tạo kết nối VPN phù hợp giữa mạng doanh nghiệp và VPC qua hạ tầng mạng bên dưới. Cần thiết kế bảo mật, dự phòng và băng thông theo nhu cầu.
- **Express Connect**: lựa chọn kết nối chuyên dụng hoặc kết nối thông qua đối tác theo điều kiện sản phẩm và địa điểm, thường được xem xét khi cần kết nối ổn định, dung lượng lớn.
- **Cloud Enterprise Network (CEN)** và các thành phần định tuyến liên quan: dùng để tổ chức kết nối nhiều mạng/VPC theo mô hình sản phẩm được hỗ trợ.

Tên sản phẩm chỉ mô tả nhóm khả năng; không nên mặc định một kết nối có đủ dự phòng, độ trễ thấp hay mã hóa đầu cuối nếu chưa kiểm tra cấu hình và hợp đồng dịch vụ.

~~~mermaid
flowchart LR
    subgraph DC["Trung tâm dữ liệu doanh nghiệp"]
        LEGACY[Hệ thống nghiệp vụ cũ]
        DB0[(CSDL nội bộ)]
        EDGE[Thiết bị biên / VPN]
        LEGACY --> DB0
        LEGACY --> EDGE
    end
    EDGE <-->|"VPN / Express Connect"| GATE[Điểm kết nối cloud]
    subgraph ALI["Alibaba Cloud - VPC"]
        GATE --> APP[Spring Boot API]
        APP --> CACHE[Cache / dịch vụ hỗ trợ]
        APP --> OSS[(OSS)]
    end
    APP -. Gọi nghiệp vụ cần thiết .-> LEGACY
~~~

*Luồng ứng dụng về hệ thống cũ là ví dụ logic. Khi triển khai phải xác định đường định tuyến hai chiều, nơi kết thúc TLS, cơ chế xác thực và đường đi của phản hồi.*

### 4.2. Các quyết định kỹ thuật quan trọng

**Địa chỉ và định tuyến.** Quy hoạch dải CIDR không chồng lấn giữa mạng doanh nghiệp và VPC; xác nhận route table, đường trả về, NAT khi thực sự cần, giới hạn MTU và thiết bị trung gian. Chồng dải IP có thể khiến một kết nối được thiết lập nhưng ứng dụng vẫn không truy cập được dịch vụ.

**DNS và khám phá dịch vụ.** Quy định dịch vụ nào dùng tên nội bộ, tên công cộng, DNS riêng hoặc conditional forwarding. Tránh để tên dịch vụ nội bộ vô tình phân giải ra endpoint công cộng. Kiểm thử cả hai chiều phân giải và cả hai chiều kết nối nếu nghiệp vụ yêu cầu.

**Bảo mật và danh tính.** Dùng security group, ACL và tường lửa theo nguyên tắc quyền tối thiểu; xác thực người dùng và workload xuyên môi trường, mã hóa dữ liệu trên đường truyền khi cần; quản lý bí mật bằng cơ chế phù hợp. Không coi đường riêng là lý do để bỏ qua xác thực ứng dụng.

**Dữ liệu và tính nhất quán.** Chọn rõ nơi ghi dữ liệu chính. Với tác vụ cần phản hồi nhanh, gọi cơ sở dữ liệu xuyên mạng cho từng request có thể làm tăng độ trễ và tạo điểm lỗi. Có thể dùng API nghiệp vụ, đồng bộ có kiểm soát hoặc xử lý bất đồng bộ thay vì phụ thuộc vào nhiều truy vấn từ xa.

**Khả dụng.** Kết nối hybrid trở thành thành phần trọng yếu. Cần thiết kế đường dự phòng, health check, cảnh báo, cách ứng dụng hoạt động khi mất kết nối và quy trình khôi phục. Hai đường kết nối chỉ có ý nghĩa dự phòng khi không cùng một điểm lỗi quan trọng.

### 4.3. Ví dụ: hiện đại hóa từng phần

Một hệ thống đào tạo có cơ sở dữ liệu học viên và thanh toán tại trung tâm dữ liệu, trong khi dịch vụ phục vụ bài học cần co giãn theo kỳ tuyển sinh. Nhóm kỹ thuật có thể:

1. Giữ dữ liệu nhạy cảm và hệ thống thanh toán tại chỗ trong giai đoạn đầu.
2. Đưa API phục vụ bài giảng, giao diện và nội dung tĩnh lên Alibaba Cloud.
3. Thiết lập VPN hoặc kết nối phù hợp, giới hạn ứng dụng chỉ gọi các API nội bộ được cấp quyền.
4. Đo độ trễ và tỷ lệ lỗi của lời gọi xuyên môi trường; bổ sung cache, queue hoặc cơ chế retry có giới hạn nơi thích hợp.
5. Chuyển dần chức năng khi đã có kế hoạch đồng bộ dữ liệu, phục hồi và rollback được kiểm thử.

Lợi ích là giảm phạm vi thay đổi cùng lúc; thách thức là phải vận hành thêm một ranh giới mạng, danh tính và dữ liệu.

## 5. Mô hình multicloud

### 5.1. Cách hoạt động

Trong multicloud, doanh nghiệp sử dụng Alibaba Cloud cùng ít nhất một nhà cung cấp public cloud khác. Có hai kiểu thường gặp:

- **Phân chia khối lượng công việc:** ví dụ ứng dụng khách hàng chạy trên Alibaba Cloud, phân tích dữ liệu ở cloud khác. Các hệ thống cần trao đổi dữ liệu qua API hoặc pipeline được kiểm soát.
- **Dự phòng hoặc phục vụ cùng một sản phẩm qua nhiều cloud:** triển khai thành phần tương ứng trên nhiều nền tảng, kết hợp chiến lược điều phối lưu lượng, đồng bộ dữ liệu và phục hồi.

Sử dụng hai nhà cung cấp không mặc nhiên đem lại tính sẵn sàng cao: nếu cả hai ứng dụng cùng phụ thuộc một cơ sở dữ liệu đơn lẻ, điểm lỗi chung vẫn còn nguyên.

~~~mermaid
flowchart TB
    CLIENT[Người dùng / client] --> ROUTE[DNS / điều phối truy cập có kiểm tra sức khỏe]
    ROUTE --> ALB[Alibaba Cloud: Load Balancer]
    ROUTE --> OLB[Cloud B: Điểm vào ứng dụng]
    subgraph A["Alibaba Cloud"]
        ALB --> AAPP[API / dịch vụ stateless]
        AAPP --> ADB[(Dữ liệu chính)]
    end
    subgraph B["Nhà cung cấp B"]
        OLB --> BAPP[API / dịch vụ dự phòng]
        BAPP --> BDATA[(Bản sao / dữ liệu phục hồi)]
    end
    ADB -. "Đồng bộ / sao lưu được kiểm chứng" .-> BDATA
~~~

*Sơ đồ thể hiện phương án dự phòng. Công nghệ đồng bộ, độ trễ nhân bản, tính tương thích dữ liệu và khả năng chuyển vai trò phải được xác nhận cho từng công cụ, engine cơ sở dữ liệu và nhà cung cấp. Điều phối DNS không đảm bảo mọi kết nối đang mở sẽ chuyển ngay tức thì.*

### 5.2. Những lớp cần thiết kế để tránh phụ thuộc ngầm

| Lớp | Câu hỏi thiết kế |
| --- | --- |
| Ứng dụng | Có thể đóng gói cùng phiên bản và cấu hình theo môi trường? Có lưu session hoặc file cục bộ gây phụ thuộc? |
| Hạ tầng | IaC có thể tái tạo từng môi trường? Các khái niệm mạng, load balancer và identity khác nhau được ánh xạ ra sao? |
| Danh tính và bí mật | Có danh tính người dùng thống nhất? Quyền workload, secret, khóa mã hóa và audit được quản lý thế nào ở mỗi cloud? |
| Dữ liệu | Nguồn dữ liệu chính ở đâu? Đồng bộ bằng CDC, sự kiện, snapshot hay kỹ thuật khác? Có xử lý trùng lặp và thứ tự sự kiện? |
| Kết nối | Lưu lượng đi qua Internet, VPN hay kết nối chuyên dụng? Độ trễ, băng thông, TLS và chi phí egress thế nào? |
| Quan sát | Log, trace, metric và cảnh báo có tương quan qua hai nhà cung cấp? |
| Khôi phục | Ai ra quyết định failover/failback? Có quy trình xử lý dữ liệu ghi trong thời gian chuyển đổi? |

Công cụ container và Kubernetes có thể giúp chuẩn hóa **cách đóng gói ứng dụng**, nhưng không đảm bảo tính di động hoàn toàn của cơ sở dữ liệu, IAM, mạng, object storage hay dịch vụ quản lý. Một kiến trúc đa cloud nên chọn có chủ đích những điểm cần chuẩn hóa và những dịch vụ chuyên biệt được chấp nhận sử dụng.

### 5.3. Active-passive và active-active

**Active-passive**: cloud chính phục vụ lưu lượng; cloud dự phòng giữ ứng dụng, dữ liệu hoặc khả năng khởi tạo cần thiết để tiếp quản khi có sự cố. Cách này thường dễ kiểm soát giao dịch hơn, nhưng phải kiểm tra độ mới dữ liệu, thời gian khởi động và quá trình chuyển đổi.

**Active-active**: nhiều cloud cùng xử lý lưu lượng sản xuất. Kiểu này tăng độ phức tạp đáng kể, nhất là khi có ghi dữ liệu ở nhiều nơi. Nhóm kỹ thuật phải giải quyết nhất quán dữ liệu, xung đột ghi, định tuyến phiên, idempotency và phân tách mạng. Không nên tuyên bố hệ thống active-active chỉ vì có hai cụm Kubernetes đang chạy.

Đặc biệt, một ứng dụng có thể active-active ở **tầng đọc/stateless** nhưng vẫn dùng một **primary database**. Trong trường hợp đó, quyền ghi và khả năng chịu lỗi của toàn hệ thống bị giới hạn bởi thiết kế dữ liệu.

## 6. So sánh và chọn mô hình

| Tiêu chí | Public cloud | Hybrid cloud | Multicloud |
| --- | --- | --- | --- |
| Môi trường vận hành | Một nhà cung cấp public cloud là trọng tâm | Hạ tầng riêng + public cloud | Từ hai nhà cung cấp public cloud |
| Độ phức tạp ban đầu | Thường thấp hơn hai mô hình còn lại | Tăng do kết nối và vận hành hai môi trường | Cao vì khác biệt công cụ, IAM, API và dữ liệu |
| Hệ thống cũ ở tại chỗ | Thường cần di chuyển hoặc tích hợp riêng | Phù hợp với chuyển đổi từng phần | Không trực tiếp giải quyết nhu cầu on-prem, trừ khi kết hợp hybrid |
| Chống phụ thuộc nhà cung cấp | Cần chủ động thiết kế lối thoát | Phụ thuộc vào dịch vụ và kết nối đã chọn | Có thể phân tán phụ thuộc, nhưng vận hành phức tạp hơn |
| Độ trễ | Tốt khi thành phần gần nhau; vẫn phụ thuộc người dùng và region | Nhạy cảm với đường truyền cloud - on-prem | Nhạy cảm với lưu lượng và đồng bộ xuyên cloud |
| Khả năng chịu lỗi | Có thể xây dựng đa zone/region | Phải xử lý sự cố cả ứng dụng lẫn đường kết nối | Có thể đa dạng miền lỗi nhưng không tự động |
| Chi phí dễ bỏ sót | Egress, tài nguyên nhàn rỗi, log, backup | Kết nối riêng, vận hành hai nơi, truyền dữ liệu | Egress xuyên cloud, sao chép dữ liệu, vận hành hai nền tảng |
| Tình huống tiêu biểu | Dịch vụ mới, web/API, workload co giãn | Di chuyển từng giai đoạn, tích hợp hệ thống nội bộ | Tận dụng năng lực nhiều cloud, dự phòng có yêu cầu rõ |

Bảng trên là **đánh giá định tính**. Chi phí và độ tin cậy thực tế phải dựa trên kiến trúc, region, thỏa thuận dịch vụ, khối lượng sử dụng và kết quả kiểm thử.

### 6.1. Quy trình ra quyết định

Hãy bắt đầu từ yêu cầu có thể đo được, thay vì chọn multicloud vì muốn có nhiều biểu tượng nhà cung cấp trong sơ đồ:

1. **Ràng buộc dữ liệu:** hệ thống nào bắt buộc ở tại chỗ? Quy định lưu trữ, xử lý, sao lưu và chuyển dữ liệu xuyên biên giới áp dụng ra sao?
2. **Đặc điểm ứng dụng:** stateless hay stateful, tốc độ tăng tải, xử lý theo lô hay thời gian thực, phụ thuộc vào hệ thống cũ?
3. **Mục tiêu khôi phục:** RTO (thời gian mục tiêu phục hồi) và RPO (mức mất dữ liệu tối đa có thể chấp nhận) là bao nhiêu? Sự cố nào cần chịu được: instance, zone, region, kết nối hay cả nhà cung cấp?
4. **Năng lực đội ngũ:** có khả năng vận hành mạng, CI/CD, IAM, database, observability và ứng cứu sự cố trên bao nhiêu môi trường?
5. **Tổng chi phí sở hữu:** tính tài nguyên, kết nối, egress, bản quyền, vận hành, lưu trữ bản sao, backup, diễn tập phục hồi và chi phí chuyển đổi.

Khi **không có ràng buộc phải giữ hạ tầng tại chỗ** và một nhà cung cấp đáp ứng yêu cầu kỹ thuật, public cloud thường là điểm xuất phát hợp lý. Khi **hệ thống lõi chưa thể chuyển đi**, cân nhắc hybrid. Chỉ chọn multicloud khi có **lợi ích hoặc yêu cầu cụ thể** như phạm vi thị trường, năng lực dịch vụ hoặc chiến lược phục hồi, đồng thời có khả năng vận hành tương ứng.

### 6.2. Ba tình huống và lựa chọn minh họa

**Tình huống A — nền tảng học trực tuyến mới.** Nhóm phát triển cần phát hành nhanh API, lưu tệp bài giảng và mở rộng khi nhiều học viên truy cập cùng lúc. Không có cơ sở dữ liệu nội bộ cần giữ lại. Chọn **public cloud trên Alibaba Cloud**, triển khai API và database trong VPC, cân nhắc nhiều zone theo mục tiêu sẵn sàng, bảo vệ OSS và theo dõi chi phí.

**Tình huống B — hiện đại hóa hệ thống đào tạo doanh nghiệp.** Danh tính học viên và giao dịch nội bộ đang nằm ở trung tâm dữ liệu; cổng học tập cần mở rộng trên cloud. Chọn **hybrid**, cung cấp API kết nối có xác thực, phân tách CIDR và quy định cơ chế xử lý khi đường cloud - on-prem đứt.

**Tình huống C — yêu cầu dự phòng mức nhà cung cấp.** Một dịch vụ có nhu cầu khôi phục trên cloud thứ hai đã được phê duyệt và có đội ngũ kiểm soát dữ liệu, quy trình chuyển đổi. Chọn **multicloud active-passive** với ứng dụng tái triển khai được, cơ chế sao chép hoặc phục hồi đã kiểm chứng, runbook và bài diễn tập định kỳ. Nếu không thể đạt RPO/RTO dự kiến, cần điều chỉnh yêu cầu hoặc thiết kế thay vì mặc định cấu hình hai cloud là đủ.

## 7. Thiết kế các mối quan tâm xuyên suốt

### 7.1. Bảo mật theo trách nhiệm được chia sẻ

Bất kể mô hình, cần xác định ai chịu trách nhiệm cho từng tầng. Trên Alibaba Cloud, khách hàng vẫn phải quản lý cấu hình RAM, quyền bucket OSS, security group, cấu hình hệ điều hành/ứng dụng thuộc phạm vi tự vận hành và bảo vệ dữ liệu; trách nhiệm cụ thể thay đổi theo loại dịch vụ.

Nên áp dụng:

- Tách quyền người dùng, tài khoản vận hành và workload; tránh sử dụng khóa truy cập lâu dài khi có cơ chế vai trò ngắn hạn phù hợp.
- Chỉ mở các cổng và nguồn mạng thực sự cần; giữ database và giao diện quản trị trên đường truy cập riêng khi khả thi.
- Mã hóa dữ liệu trên đường truyền và lưu trữ theo yêu cầu, đồng thời quản lý vòng đời khóa và bí mật.
- Tập trung audit log, kiểm tra cấu hình và cảnh báo; quy định quyền đọc log chứa dữ liệu nhạy cảm.
- Rà soát ranh giới trách nhiệm khi dữ liệu, tài khoản hoặc API đi qua nhiều môi trường.

### 7.2. Kế hoạch RTO, RPO và kiểm thử phục hồi

Ví dụ một ứng dụng đặt mục tiêu **RPO 15 phút** và **RTO 60 phút** khi mất toàn bộ môi trường chính. Đây chỉ là **giả định bài tập**, không phải năng lực được cam kết của dịch vụ nào. Thiết kế phải chứng minh được:

- Dữ liệu khôi phục được đến thời điểm nằm trong RPO.
- Hạ tầng, ứng dụng, quyền truy cập, DNS, chứng chỉ và phụ thuộc bên ngoài có thể hoạt động trong RTO.
- Có runbook xác định người quyết định chuyển đổi, trình tự thao tác, tiêu chí xác nhận dữ liệu và phương án chuyển về.
- Có diễn tập lỗi thực tế và ghi nhận kết quả, thay vì chỉ xem cấu hình backup là bằng chứng đủ.

### 7.3. Chi phí toàn hệ thống

Một cách tư duy ngân sách:

**Tổng chi phí = compute + storage + database + mạng/kết nối + dữ liệu truyền ra + bảo mật/quan sát + backup/DR + vận hành/giấy phép.**

Public cloud có thể phát sinh egress khi đưa dữ liệu ra Internet hoặc ra môi trường khác. Hybrid thêm chi phí kết nối và vận hành tại chỗ. Multicloud có thể phát sinh cả phí truyền dữ liệu từ cloud nguồn lẫn phí dịch vụ, lưu trữ và vận hành cloud đích. Vì vậy cần kiểm tra bảng giá, cách tính lưu lượng và giới hạn thực tế của từng sản phẩm, region trước khi chốt thiết kế.

## 8. Bài thực hành kiến trúc: từ yêu cầu đến sơ đồ

### Đề bài

Một doanh nghiệp vận hành nền tảng học tập Java/Spring Boot có các yêu cầu sau:

- Cổng học viên phải mở rộng theo nhu cầu, phục vụ truy cập HTTPS.
- Thông tin giao dịch nội bộ hiện nằm trên máy chủ tại trụ sở.
- Hệ thống cần lưu tài liệu bài học và giám sát lỗi.
- Ban vận hành muốn đánh giá phương án dự phòng trên một cloud thứ hai trong tương lai.

### Bước 1 — Phân rã workload

| Thành phần | Trạng thái dữ liệu | Vị trí dự kiến trong giai đoạn đầu | Lý do |
| --- | --- | --- | --- |
| Web và API bài học | Chủ yếu stateless | Alibaba Cloud | Dễ co giãn và triển khai nhiều bản sao |
| File bài giảng | Object | OSS với chính sách riêng | Không gắn file với vòng đời instance |
| Dữ liệu ứng dụng mới | Stateful | RDS/PolarDB nếu phù hợp | Cần backup, phục hồi và phân quyền DB |
| Giao dịch nội bộ cũ | Stateful | Trung tâm dữ liệu | Chưa sẵn sàng di chuyển |
| Thu thập telemetry | Event/log/metric | Hệ thống quan sát được chọn | Theo dõi xuyên biên giới |

Đây là **kiến trúc hybrid** vì vẫn tồn tại phụ thuộc nghiệp vụ đến trung tâm dữ liệu. Giai đoạn sau có thể thêm cloud thứ hai, khi đó kiến trúc mang cả đặc điểm multicloud.

### Bước 2 — Quy hoạch mạng và luồng dữ liệu

Dùng các CIDR **minh họa** không chồng lấn:

| Miền | CIDR ví dụ | Chức năng |
| --- | --- | --- |
| Trung tâm dữ liệu | 10.10.0.0/16 | Hệ thống giao dịch cũ |
| Alibaba Cloud VPC | 10.20.0.0/16 | Web/API, cache và DB |
| Mạng cloud dự phòng sau này | 10.30.0.0/16 | Chỉ dùng khi triển khai multicloud |

Trên thực tế cần kiểm tra cả dải mạng của đối tác, VPC khác, mạng container và các tuyến đã tồn tại; chỉ kiểm tra ba dòng trên là chưa đủ. Xác định luồng người dùng → điểm vào công cộng → API; API → database qua mạng riêng; API → API nghiệp vụ nội bộ qua đường hybrid. Mọi luồng phải có chủ thể, cổng, giao thức, cơ chế xác thực và quy tắc logging rõ ràng.

### Bước 3 — Lập ma trận kiểm thử

| Kiểm thử | Cách thực hiện | Dấu hiệu đạt |
| --- | --- | --- |
| Cô lập mạng | Thử kết nối đến database từ nguồn không được cấp quyền | Kết nối bị chặn |
| Đường hybrid | Gọi API nội bộ hợp lệ từ ứng dụng cloud và kiểm tra chiều phản hồi | Gọi thành công qua tuyến mong muốn, có audit |
| Mất kết nối | Ngắt đường hybrid trong môi trường thử nghiệm | Timeout có giới hạn, cảnh báo phát ra, hành vi giảm cấp đúng thiết kế |
| Co giãn | Tạo tải, đo p95 và số lỗi trong ngưỡng đã định | Mục tiêu hiệu năng được đáp ứng |
| Khôi phục | Phục hồi từ bản sao lưu hoặc chuyển sang môi trường dự phòng thử nghiệm | Đo thực tế RTO/RPO đáp ứng mục tiêu |
| Quan sát | Truy vết một request qua các thành phần | Tìm được log/trace/metric liên quan và người chịu trách nhiệm xử lý |
| Chi phí | Phân tích tài nguyên theo nhãn, lưu lượng egress và backup | Có ước tính tháng và ngưỡng cảnh báo |

Nếu triển khai một endpoint sức khỏe cho Spring Boot, có thể kiểm thử ở mức HTTP từ **mạng được cấp quyền**:

~~~bash
curl --fail --silent --show-error --max-time 5 \
  https://app.example.com/actuator/health/readiness
~~~

Lệnh chỉ là ví dụ: endpoint readiness cần được bật và cấu hình đúng, chứng chỉ phải hợp lệ, quyền truy cập phải phù hợp. **HTTP 200 đơn lẻ không chứng minh toàn bộ hệ thống hybrid hay multicloud đã an toàn và chịu lỗi.**

### Bước 4 — Đánh giá quyết định mở rộng sang multicloud

Trước khi bổ sung cloud thứ hai, trả lời bằng số liệu đo được:

1. Sự cố nào trong mô hình hybrid hiện tại chưa được xử lý bằng multi-zone hoặc multi-region trên Alibaba Cloud?
2. Cloud thứ hai giữ **dữ liệu gì**, nhân bản bằng cơ chế nào và ai sở hữu logic xử lý xung đột?
3. Ứng dụng có thể được tạo mới từ mã nguồn, image và IaC mà không cần thao tác thủ công phụ thuộc môi trường cũ?
4. Có thể chuyển và trả lại lưu lượng trong mục tiêu RTO/RPO? DNS cache, session đang mở, webhook và job chạy dở được giải quyết ra sao?
5. Phần lợi ích tăng thêm có tương xứng với chi phí vận hành, truyền dữ liệu và diễn tập khôi phục?

## 9. Các sai lầm thường gặp

**Nhầm đa zone với multicloud.** Hai zone trong cùng một region cải thiện khả năng chịu lỗi theo một số tình huống, nhưng vẫn thuộc cùng nhà cung cấp.

**Cho rằng VPN đã kết nối là ứng dụng hoạt động.** Đường hầm chỉ là một thành phần; DNS, route trả về, firewall, chứng chỉ, xác thực và hiệu năng phải được xác minh riêng.

**Đưa truy vấn database xuyên cloud vào đường xử lý chính.** Độ trễ và gián đoạn mạng có thể lan rộng thành lỗi ứng dụng. Nên đánh giá ranh giới giao dịch, nguồn ghi chính và cơ chế xử lý bất đồng bộ.

**Đồng nhất backup với disaster recovery.** Một bản backup tồn tại chưa chứng minh có thể phục hồi ứng dụng, quyền truy cập và dữ liệu trong mục tiêu đã đề ra.

**Tưởng Kubernetes loại bỏ phụ thuộc nhà cung cấp.** Kubernetes hỗ trợ đóng gói và quản lý workload, nhưng storage class, load balancer, IAM, database và dịch vụ khác vẫn cần xử lý theo môi trường.

**Chọn multicloud trước khi xác định mục tiêu.** Hai môi trường không bảo đảm an toàn hay rẻ hơn. Cần nêu rõ failure mode, RTO/RPO, dữ liệu và người vận hành.

## 10. Checklist thiết kế và câu hỏi ôn tập

Trước khi phê duyệt sơ đồ triển khai, nhóm cần có bằng chứng cho các nội dung:

- [ ] Mỗi workload có môi trường triển khai, chủ sở hữu và lý do đặt tại đó.
- [ ] Vùng địa lý, vùng khả dụng, yêu cầu lưu trú dữ liệu và phương án khôi phục được xác định.
- [ ] CIDR, tuyến mạng, DNS, endpoint riêng/công cộng và ranh giới firewall được kiểm chứng.
- [ ] Quyền RAM/IAM, quản lý bí mật, mã hóa và truy vết hoạt động có trách nhiệm rõ.
- [ ] Có sơ đồ luồng ghi/đọc dữ liệu, nguồn dữ liệu chính và chính sách đồng bộ.
- [ ] RTO/RPO được định nghĩa theo tình huống sự cố và được kiểm tra qua diễn tập.
- [ ] Có ước lượng chi phí vận hành, backup và dữ liệu truyền ra giữa các môi trường.
- [ ] Quy trình triển khai, rollback, ứng cứu và phân công nhân sự đã được thực hành.

**Câu hỏi tự đánh giá**

1. Vì sao hệ thống Alibaba Cloud chạy trên nhiều zone vẫn được gọi là public cloud, chưa đủ để gọi là multicloud?
2. Trong mô hình hybrid, tại sao cần kiểm tra cả chiều đi và chiều về của kết nối, đồng thời kiểm tra DNS?
3. Nếu ứng dụng chạy trên hai cloud nhưng cùng ghi vào một cơ sở dữ liệu duy nhất, rủi ro chung còn lại là gì?
4. So sánh RTO và RPO; vì sao backup tồn tại không có nghĩa hai mục tiêu đều đạt?
5. Với một hệ thống học trực tuyến mới không có hạ tầng riêng, điều kiện nào có thể khiến multicloud đáng cân nhắc hơn public cloud một nhà cung cấp?

**Gợi ý trả lời:** (1) Zone không phải nhà cung cấp khác. (2) Đường trả về, phân giải tên và chính sách mạng có thể gây lỗi dù đường hầm đang hoạt động. (3) Cơ sở dữ liệu và mạng truy cập dữ liệu là điểm lỗi chung, có thể thành nút thắt cổ chai. (4) RPO đo mức dữ liệu có thể mất; RTO đo thời gian khôi phục, cả hai phải kiểm nghiệm. (5) Khi có yêu cầu rõ về chống sự cố mức nhà cung cấp, khả năng dịch vụ/địa lý chuyên biệt hoặc ràng buộc kinh doanh và có đội ngũ vận hành, kế hoạch đồng bộ dữ liệu phù hợp.

Kiến thức về ba mô hình triển khai là nền tảng để tiếp tục học cách thiết kế VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, bảo mật, quan sát và tối ưu chi phí trên Alibaba Cloud.
