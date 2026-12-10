# Điểm lỗi đơn và tài nguyên dùng chung

Một hệ thống có nhiều máy chủ hoặc nhiều instance chưa chắc đã có khả năng chịu lỗi tốt. Nếu tất cả instance cùng phụ thuộc vào một DNS resolver, một kho bí mật, một cụm cơ sở dữ liệu, một đường mạng hoặc một tài nguyên có giới hạn chung, sự cố tại điểm đó vẫn có thể làm toàn bộ dịch vụ ngừng hoạt động. Những thành phần và tài nguyên như vậy cần được nhận diện trong kiểm thử độ tin cậy vì chúng có thể tạo ra **điểm lỗi đơn (Single Point of Failure — SPOF)** hoặc **lỗi có nguyên nhân chung (common-cause failure)**.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là giúp người kiểm thử đọc kiến trúc theo đường phụ thuộc, tìm tài nguyên dùng chung có thể làm tăng phạm vi ảnh hưởng, thiết kế kịch bản gây lỗi có kiểm soát và thu thập bằng chứng cho thấy hệ thống vẫn đáp ứng yêu cầu khi một thành phần hoặc tài nguyên quan trọng gặp sự cố.

## 1. Điểm lỗi đơn (SPOF) là gì?

**Điểm lỗi đơn** là một thành phần, tài nguyên hoặc cơ chế mà khi nó hỏng, bị mất khả năng phục vụ hoặc không thể truy cập, một chức năng quan trọng của hệ thống cũng không thể tiếp tục hoạt động theo yêu cầu. Điểm lỗi có thể là phần cứng, phần mềm, kết nối mạng, dịch vụ nền tảng, cấu hình, quyền truy cập hoặc một bước thủ công trong quy trình vận hành.

Ví dụ:

- Một dịch vụ chỉ chạy trên một máy chủ. Máy chủ hỏng thì dịch vụ ngừng.
- Nhiều instance ứng dụng chạy dự phòng nhưng tất cả cùng ghi vào một cơ sở dữ liệu không có replica có thể tiếp quản. Cơ sở dữ liệu hỏng thì chức năng ghi dừng.
- Các node được phân bố ở nhiều vùng nhưng đều dùng một DNS resolver duy nhất. Resolver lỗi khiến ứng dụng không phân giải được tên dịch vụ.
- Có hai vùng dữ liệu, nhưng khóa mã hóa cần thiết chỉ tồn tại trong một dịch vụ quản lý khóa không có phương án truy cập dự phòng. Dữ liệu còn nguyên nhưng ứng dụng không thể giải mã để phục vụ.
- Một quy trình failover đòi hỏi duy nhất một người có quyền truy cập hoặc phải thao tác thủ công qua một hệ thống điều khiển đang nằm trong vùng lỗi.

SPOF được xác định theo **chức năng và yêu cầu dịch vụ**. Một thành phần có thể là điểm lỗi đơn đối với luồng thanh toán nhưng không ảnh hưởng đến trang tra cứu sản phẩm. Vì vậy, khi đánh giá, cần ghi rõ luồng nghiệp vụ nào bị ảnh hưởng và mức suy giảm nào được chấp nhận.

Một thành phần dùng chung không tự động là SPOF. Nếu thành phần đó được triển khai dự phòng, các bản sao nằm trong những miền lỗi độc lập, có đủ năng lực tiếp nhận tải và cơ chế chuyển đổi đã được kiểm chứng, nó có thể không còn là điểm lỗi đơn. Ngược lại, hai bản sao cùng phụ thuộc một nguồn điện, một tuyến mạng hoặc một cấu hình sai chung vẫn có thể hỏng đồng thời.

## 2. Tài nguyên dùng chung và rủi ro phụ thuộc chung

**Tài nguyên dùng chung** là thành phần, dịch vụ hoặc giới hạn năng lực được nhiều instance, dịch vụ, tenant hay luồng nghiệp vụ cùng sử dụng. Chia sẻ tài nguyên giúp giảm chi phí và đơn giản hóa vận hành, nhưng cũng tạo ra phạm vi ảnh hưởng rộng nếu tài nguyên đó bị lỗi, cạn dung lượng hoặc bị một bên sử dụng quá mức.

Các nhóm tài nguyên thường cần kiểm tra gồm:

| Nhóm | Ví dụ | Rủi ro khi gặp lỗi hoặc quá tải |
|---|---|---|
| Mạng và phân giải tên | DNS, load balancer, gateway, NAT, tuyến mạng, firewall | Không kết nối được dependency, timeout hàng loạt hoặc mất đường truy cập dự phòng |
| Danh tính và bảo mật | Identity provider, dịch vụ cấp token, secret manager, KMS, chứng thư | Không đăng nhập, không lấy được secret, không giải mã hoặc không thể khởi động thành phần mới |
| Lưu trữ và dữ liệu | Cụm database, storage volume, object storage, hệ thống backup | Mất khả năng đọc/ghi, hết dung lượng, replica lag hoặc không khôi phục được dữ liệu |
| Xử lý bất đồng bộ | Message broker, queue, stream platform, scheduler | Hàng đợi tăng, message bị trễ, tác vụ không được xử lý hoặc phát lại nhiều lần |
| Tài nguyên tính toán | CPU, RAM, thread pool, connection pool, file descriptor | Cạn tài nguyên, tăng latency, từ chối request hoặc lỗi dây chuyền |
| Nền tảng điều khiển | Orchestrator, control plane, cấu hình trung tâm, registry | Không triển khai được instance mới, không cập nhật cấu hình hoặc không thực hiện được failover |
| Vận hành và con người | Tài khoản quản trị, runbook, người phê duyệt, công cụ trực ca | Chậm phát hiện, không thể ra quyết định hoặc không có quyền khôi phục |

Tài nguyên có thể là điểm lỗi đơn theo hai cách. Thứ nhất, nó là thành phần bắt buộc và chỉ có một bản sao. Thứ hai, nó có nhiều bản sao nhưng các bản sao cùng bị ảnh hưởng bởi một nguyên nhân chung, chẳng hạn lỗi cấu hình đồng loạt, hết hạn chứng thư cùng lúc hoặc mất kết nối đến cùng một hệ thống quản lý danh tính.

Ngoài lỗi hoàn toàn, cần quan sát cả tình trạng **suy giảm một phần**. DNS phản hồi chậm, broker vẫn nhận message nhưng không tiêu thụ kịp, database còn đọc được nhưng không ghi được, hoặc KMS bị giới hạn tốc độ đều có thể khiến hệ thống vượt SLO trước khi thành phần được xem là “down”.

## 3. Đọc kiến trúc theo đường phụ thuộc

Muốn tìm SPOF, không chỉ nhìn sơ đồ máy chủ. Cần lần theo đường đi của một giao dịch từ người dùng qua các dịch vụ, tài nguyên và thao tác vận hành cho đến khi hoàn tất.

Ví dụ, một yêu cầu tạo đơn hàng có thể đi qua:

1. DNS phân giải tên API và load balancer định tuyến request.
2. API gateway xác thực token thông qua identity provider.
3. Dịch vụ đơn hàng lấy cấu hình và secret từ hệ thống quản lý bí mật.
4. Dịch vụ ghi đơn vào database và phát message sang broker.
5. Consumer xử lý tồn kho và gọi dịch vụ thanh toán.
6. Log, metric và trace được gửi đến nền tảng quan sát để phát hiện lỗi.

Ở mỗi bước, hãy xác định thành phần nào bắt buộc, thành phần nào có thể bỏ qua tạm thời, cơ chế timeout/retry ra sao và nếu dependency không phản hồi thì giao dịch sẽ ở trạng thái nào. Cũng cần xem đường khôi phục: instance mới được tạo ở đâu, lấy cấu hình từ đâu, xác thực bằng tài khoản nào, truy cập backup và khóa mã hóa bằng cách nào.

Sơ đồ dưới đây minh họa một dịch vụ có nhiều instance nhưng vẫn phụ thuộc các tài nguyên dùng chung. Các đường phụ thuộc chung cần được xem xét như những miền lỗi có khả năng ảnh hưởng đến nhiều instance cùng lúc.

```mermaid
flowchart TD
    U[Người dùng] --> LB[Load balancer]
    LB --> A1[Application instance A]
    LB --> A2[Application instance B]
    A1 --> DB[(Database dùng chung)]
    A2 --> DB
    A1 --> DNS[DNS resolver dùng chung]
    A2 --> DNS
    A1 --> IDP[Identity provider dùng chung]
    A2 --> IDP
    A1 --> KMS[Key management dùng chung]
    A2 --> KMS
```

Trong sơ đồ, có hai instance ứng dụng nhưng database, DNS, identity provider và KMS đều là phụ thuộc chung. Nếu database không có cơ chế tiếp quản, chức năng ghi có thể dừng. Nếu DNS lỗi, các instance có thể cùng mất khả năng tìm dependency. Nếu KMS không truy cập được, dịch vụ có thể không giải mã được secret hoặc dữ liệu. Số lượng instance ứng dụng không thể tự loại bỏ các rủi ro này.

### 3.1. Xây dựng bản đồ phụ thuộc

Một bản đồ phụ thuộc hữu ích nên có các thông tin:

- Tên thành phần/tài nguyên và owner chịu trách nhiệm.
- Luồng nghiệp vụ sử dụng nó và mức độ bắt buộc.
- Vị trí triển khai, vùng lỗi và các tài nguyên vật lý/logical dùng chung.
- Giới hạn năng lực, quota, connection, throughput và chính sách rate limit.
- Cơ chế dự phòng, failover, retry, timeout, cache hoặc fallback.
- Cách giám sát, cảnh báo và khôi phục.
- Các phụ thuộc của chính đường dự phòng và công cụ vận hành.

Nên lập bản đồ theo cả chiều xuôi và chiều ngược. Chiều xuôi trả lời một request cần những gì để hoàn tất. Chiều ngược trả lời nếu một thành phần hỏng thì những luồng nào, tenant nào và vùng nào bị ảnh hưởng. Bản đồ cần được cập nhật khi kiến trúc, cấu hình hoặc nhà cung cấp thay đổi.

## 4. Phân biệt SPOF, nút thắt cổ chai và lỗi có nguyên nhân chung

Ba khái niệm này có liên quan nhưng không đồng nghĩa.

- **SPOF:** một điểm hỏng có thể làm chức năng quan trọng mất khả năng phục vụ theo yêu cầu.
- **Nút thắt cổ chai (bottleneck):** thành phần hoặc tài nguyên giới hạn throughput hay độ trễ của toàn luồng. Nó có thể chưa hỏng nhưng làm hệ thống không đáp ứng SLO khi tải tăng.
- **Lỗi có nguyên nhân chung (common-cause failure):** nhiều thành phần được cho là dự phòng cùng hỏng do một nguyên nhân hoặc một miền lỗi chung.

Ví dụ, một database đơn lẻ có thể vừa là SPOF vừa là bottleneck. Một cụm database có nhiều node nhưng tất cả nằm trong cùng một vùng có thể không phải SPOF khi một node hỏng, nhưng vẫn dễ bị lỗi có nguyên nhân chung khi mất vùng. Một DNS resolver có hai replica nhưng cả hai cùng dùng một tuyến mạng duy nhất vẫn có thể bị mất kết nối đồng thời.

| Dấu hiệu | Câu hỏi cần đặt ra | Bằng chứng nên tìm |
|---|---|---|
| Một thành phần duy nhất | Nếu thành phần này dừng, chức năng nào dừng theo? | Dependency map, trạng thái dự phòng, kết quả tắt thành phần trong thử nghiệm |
| Tài nguyên đạt giới hạn | Khi tải tăng, tài nguyên nào chạm ngưỡng trước? | CPU, memory, pool usage, queue depth, throughput, latency và rejection |
| Nhiều bản sao cùng hỏng | Các bản sao có chung nguồn điện, mạng, cấu hình, danh tính hoặc control plane không? | Sơ đồ failure domain, lịch sử sự cố, fault injection và kết quả failover |

Không nên chỉ gắn nhãn SPOF theo danh sách công nghệ. Một dịch vụ có thể dùng nhiều database nhưng vẫn có một schema, credential, storage account hoặc hệ thống quản lý khóa dùng chung. Rủi ro thường nằm ở mối quan hệ giữa các thành phần.

## 5. Miền lỗi và mức độc lập của dự phòng

**Miền lỗi (failure domain)** là phạm vi thành phần có thể bị ảnh hưởng cùng lúc bởi một sự kiện. Các miền có thể nằm ở nhiều cấp:

- Một tiến trình hoặc container.
- Một máy chủ hoặc rack.
- Một zone hoặc trung tâm dữ liệu.
- Một region hoặc mạng diện rộng.
- Một tài khoản cloud, control plane hoặc nhà cung cấp.
- Một cấu hình, credential, chứng thư hoặc bản phát hành được áp dụng đồng loạt.

Đặt hai instance trên hai máy chủ khác nhau chưa đủ nếu cả hai cùng nằm trong một rack mất nguồn. Đặt database replica ở hai zone có thể tăng khả năng chịu lỗi zone, nhưng vẫn có thể cùng bị ảnh hưởng bởi credential bị thu hồi, thao tác xóa nhầm được replication hoặc lỗi ứng dụng ghi dữ liệu sai.

Khi đánh giá tính độc lập của dự phòng, kiểm tra các câu hỏi:

1. Các bản sao có khác miền nguồn điện, mạng, storage và zone không?
2. Có dùng chung DNS, identity provider, secret manager, KMS, registry hoặc control plane không?
3. Cấu hình và bản phát hành có được triển khai đồng thời khiến lỗi lan sang mọi bản sao không?
4. Hệ thống dự phòng có đủ CPU, RAM, kết nối và throughput để nhận toàn bộ tải cần thiết không?
5. Khi thành phần chính hỏng, cơ chế phát hiện và điều phối failover có phụ thuộc chính thành phần đang hỏng không?
6. Có cơ chế chống split-brain và xác định duy nhất node có quyền ghi không?

Một kiến trúc dự phòng chỉ có giá trị khi đường dự phòng thực sự độc lập đủ với đường chính, có năng lực tiếp quản và đã được diễn tập trong điều kiện phù hợp.

## 6. Tài nguyên dùng chung có thể làm suy giảm độ tin cậy như thế nào?

### 6.1. Cạn connection pool và thread pool

Nhiều instance cùng dùng một database hoặc dịch vụ ngoài. Mỗi instance có pool riêng, nhưng tổng số kết nối có thể vượt giới hạn của dependency. Khi một instance retry liên tục hoặc request bị treo, pool bị giữ hết; request mới phải chờ, timeout tăng và lỗi lan rộng.

Kiểm thử cần đo số kết nối đang dùng, số kết nối chờ, thời gian chờ pool, timeout, retry và số request hoàn tất. Thử tăng tải, làm chậm dependency và dừng một consumer để xác minh timeout, giới hạn pool, backpressure và circuit breaker hoạt động như thiết kế.

### 6.2. Hết dung lượng lưu trữ hoặc inode

Log, file tạm, dữ liệu hàng đợi hoặc snapshot có thể dùng chung volume. Khi dung lượng hoặc inode cạn, ứng dụng có thể không ghi được dữ liệu, không tạo file tạm hoặc không khởi động. Một dịch vụ log đầy có thể làm các thành phần khác bị lỗi nếu chúng ghi đồng bộ vào cùng volume.

Theo dõi dung lượng, tốc độ tăng, ngưỡng cảnh báo, hành vi khi đạt quota và quy trình dọn dẹp. Kiểm tra cả tình huống dung lượng phục hồi nhưng ứng dụng chưa tự hoạt động lại, hoặc việc xóa log làm mất bằng chứng điều tra.

### 6.3. Quá tải broker và hàng đợi

Một broker dùng chung phục vụ nhiều producer và consumer. Một nhóm producer có thể chiếm tài nguyên, làm tăng latency hoặc khiến consumer của luồng quan trọng bị đói tài nguyên. Khi broker ngừng tiêu thụ, hàng đợi tăng và có thể gây áp lực ngược lên database hoặc storage.

Đo queue depth, oldest message age, consumer lag, publish/consume rate, retry, dead-letter queue và dung lượng đĩa. Kiểm thử một tenant hoặc luồng tạo tải lớn để xem giới hạn quota, phân vùng, ưu tiên và backpressure có bảo vệ các luồng khác không.

### 6.4. DNS, identity và dịch vụ quản lý khóa

Các dịch vụ nền tảng này thường ít được nhìn thấy trong sơ đồ nghiệp vụ nhưng có phạm vi ảnh hưởng lớn. DNS lỗi hoặc cache hết hạn có thể làm ứng dụng không tìm được dependency. Identity provider lỗi có thể ngăn request mới được xác thực hoặc ngăn operator truy cập công cụ phục hồi. KMS/secret manager không sẵn sàng có thể khiến instance mới không khởi động, dữ liệu không giải mã được hoặc backup không thể restore.

Kiểm tra cache và TTL, cơ chế resolver dự phòng, token đã cấp, thời hạn credential, quyền truy cập khẩn cấp, khả năng giải mã backup và các phụ thuộc của control plane. Không giả định các phiên làm việc đang tồn tại sẽ tiếp tục an toàn hoặc hoạt động vô thời hạn khi dịch vụ danh tính ngừng.

### 6.5. Noisy neighbor và tranh chấp tài nguyên

Một tenant, job nền hoặc dịch vụ có thể sử dụng quá nhiều CPU, I/O, băng thông, connection hoặc quota dùng chung. Các luồng khác bị chậm dù không có lỗi trực tiếp trong code của chúng. Đây là rủi ro reliability vì dịch vụ có thể vi phạm SLO trong khi từng thành phần vẫn báo trạng thái khỏe.

Kiểm thử bằng tải không đồng đều: tăng tải ở một tenant, chạy job nền hoặc tạo I/O lớn trong giới hạn thử nghiệm. Quan sát độ trễ và error rate của tenant khác, đồng thời xác minh quota, rate limit, scheduling, bulkhead và ưu tiên tài nguyên.

## 7. Cách giảm rủi ro SPOF và tài nguyên dùng chung

Không phải mọi tài nguyên dùng chung đều cần loại bỏ. Có thể giảm rủi ro bằng cách thiết kế dự phòng, cô lập phạm vi ảnh hưởng và đảm bảo phương án khôi phục không phụ thuộc vào cùng điểm lỗi.

### 7.1. Loại bỏ hoặc thay đổi điểm lỗi đơn

- Triển khai nhiều instance ở các failure domain khác nhau.
- Dùng database replication hoặc cluster có cơ chế bầu chọn và chuyển quyền ghi rõ ràng.
- Dự phòng DNS, mạng, gateway, identity và các dịch vụ nền tảng quan trọng theo khả năng của hệ thống.
- Có bản backup tách biệt với môi trường chính và kiểm thử restore định kỳ.
- Chuẩn bị quyền truy cập khẩn cấp, credential dự phòng và runbook có thể thực hiện bởi nhiều người.

### 7.2. Cô lập tài nguyên và giới hạn phạm vi ảnh hưởng

Bulkhead, quota, pool riêng, rate limit, phân vùng dữ liệu, queue riêng hoặc ưu tiên theo luồng nghiệp vụ giúp một tenant hoặc dependency không chiếm hết tài nguyên của mọi người. Cần xác định giới hạn phù hợp để tránh chia nhỏ tài nguyên quá mức làm tăng chi phí hoặc gây mất cân bằng tải.

Timeout, retry có backoff và jitter, circuit breaker, bounded queue và backpressure giúp hệ thống phản ứng có kiểm soát khi dependency chậm. Retry phải có giới hạn và xem xét tính idempotent của thao tác; retry một lệnh thanh toán không an toàn có thể tạo giao dịch trùng.

### 7.3. Thiết kế chế độ suy giảm và fallback

Nếu một dependency không bắt buộc cho luồng cốt lõi, hệ thống có thể tạm bỏ qua chức năng phụ, dùng cache có giới hạn độ cũ hoặc xếp hàng xử lý sau. Cần nêu rõ dữ liệu nào được phép cũ, trong bao lâu, ai được dùng fallback và cách đồng bộ khi dependency trở lại.

Fallback không phù hợp nếu nó làm sai tính toàn vẹn, bảo mật hoặc nghĩa vụ nghiệp vụ. Ví dụ, cache có thể dùng để hiển thị thông tin sản phẩm trong thời gian ngắn, nhưng không nên tự động coi dữ liệu tồn kho cũ là số lượng chắc chắn có thể bán.

### 7.4. Kiểm tra đường dự phòng và năng lực tiếp quản

Failover không chỉ là chuyển địa chỉ traffic. Cần xác minh replica đã đồng bộ đến mức chấp nhận được, node mới có quyền ghi đúng, chứng thư và secret còn hợp lệ, DNS/route cập nhật được, và capacity đủ nhận tải. Cũng cần có cơ chế quay lại trạng thái bình thường mà không tạo split-brain hoặc ghi đè dữ liệu mới.

## 8. Thiết kế kiểm thử SPOF và tài nguyên dùng chung

Một kịch bản tốt nêu rõ giả thuyết, thành phần được tác động, luồng nghiệp vụ cần bảo vệ, phản ứng mong đợi, chỉ số quan sát, điều kiện dừng và cách hoàn tác. Thử nghiệm nên bắt đầu trong môi trường kiểm thử phù hợp; nếu thử ở môi trường thật, phải có phạm vi tác động và cơ chế kiểm soát được phê duyệt.

### 8.1. Xây dựng danh sách ưu tiên

Ưu tiên các dependency thỏa một hoặc nhiều điều kiện:

- Được nhiều dịch vụ hoặc luồng quan trọng cùng sử dụng.
- Không có bản sao dự phòng hoặc đường truy cập thay thế.
- Có quota thấp, ít headroom hoặc thường xuyên gần bão hòa.
- Có quyền điều khiển, danh tính, khóa hoặc cấu hình mà nhiều thành phần phụ thuộc.
- Có lịch sử sự cố chung hoặc cùng nằm trong một failure domain.
- Nằm trên đường khởi động, failover, backup hoặc restore.

Xếp hạng theo mức tác động nghiệp vụ, phạm vi ảnh hưởng, khả năng phát hiện, thời gian phục hồi và độ khó khôi phục dữ liệu. Không chỉ ưu tiên thành phần có tần suất lỗi cao; một điểm ít khi hỏng nhưng có thể làm mọi luồng quan trọng ngừng trong nhiều giờ cũng cần được kiểm thử.

### 8.2. Ma trận tình huống thử nghiệm

| Tình huống | Mục tiêu | Tín hiệu và bằng chứng |
|---|---|---|
| Dừng một instance ứng dụng | Xác minh load balancer và instance còn lại tiếp nhận tải | Request success, latency, thời gian phát hiện/chuyển traffic, error rate |
| Làm mất database primary | Kiểm tra failover và tính đúng đắn dữ liệu | Replica lag, thời gian promote, quyền ghi, giao dịch mất/trùng, SLI |
| Làm DNS không phản hồi hoặc trả lời chậm | Tìm phụ thuộc phân giải tên và cache | DNS error/latency, cache hit, connection error, tác động tới từng dependency |
| Identity provider hoặc KMS không sẵn sàng | Kiểm tra quyền truy cập và khả năng tiếp tục/khôi phục | Token failure, secret/key access, hành vi instance mới và restore backup |
| Giới hạn connection pool hoặc quota | Tìm ngưỡng bão hòa và kiểm tra backpressure | Pool wait, rejected request, timeout, retry, queue depth, saturation |
| Tăng tải một tenant | Kiểm tra noisy neighbor và cô lập | Latency/error rate giữa tenant, CPU/I/O/network, quota và fairness |
| Dừng consumer của broker | Kiểm tra hàng đợi và khả năng xử lý lại | Consumer lag, oldest message age, dead-letter, message mất/trùng sau phục hồi |
| Mất một zone hoặc đường mạng | Kiểm tra độc lập failure domain và failover | Traffic shift, dependency reachability, capacity vùng dự phòng, SLI và RTO |
| Hết dung lượng volume trong môi trường thử | Kiểm tra hành vi khi storage cạn | Disk/inode usage, write error, cảnh báo, dọn dẹp và khả năng hoạt động lại |

Không nên gây nhiều lỗi cùng lúc ngay từ đầu nếu chưa hiểu phản ứng với từng lỗi đơn lẻ. Bắt đầu bằng một biến cố, xác minh kết quả, sau đó mới kết hợp lỗi có lý do để tìm tương tác và lỗi có nguyên nhân chung.

### 8.3. Kiểm thử chạy dài hạn

Tài nguyên dùng chung có thể suy giảm dần trước khi hỏng. Trong soak test, giữ tải ổn định hoặc biến thiên trong thời gian đủ dài để quan sát connection leak, queue tăng không giảm, file descriptor cạn, log đầy, cache phình hoặc memory tăng. Theo dõi cả từng instance và tổng tài nguyên của dependency dùng chung.

Ghi lại baseline, xu hướng theo thời gian và thời điểm vượt ngưỡng. Nếu chỉ nhìn metric trung bình toàn cụm, một instance hoặc tenant bị đói tài nguyên có thể bị che khuất. Nên phân rã theo instance, tenant, endpoint và dependency khi dữ liệu cho phép.

### 8.4. Fault injection và kiểm thử quá tải

Fault injection có thể làm dependency chậm, từ chối kết nối, mất mạng hoặc ngừng phản hồi. Overload test có thể tăng request, message hoặc I/O để xác định ngưỡng bão hòa. Với từng thử nghiệm, quan sát xem timeout, retry, circuit breaker, backpressure và giới hạn tài nguyên có tạo hành vi dự kiến không.

Đánh giá cả lúc lỗi bắt đầu và khi lỗi kết thúc. Sau khi dependency hoạt động lại, hệ thống có xả retry cùng lúc, làm hàng đợi tăng đột biến hoặc tạo tải phục hồi vượt khả năng không? Một dependency khỏe trở lại chưa đảm bảo toàn bộ dịch vụ đã ổn định.

### 8.5. Kiểm thử failover và khôi phục

Khi dừng một thành phần hoặc làm mất một failure domain, ghi lại mốc phát hiện, quyết định, chuyển đổi và thời điểm luồng nghiệp vụ đáp ứng lại SLI. Đối chiếu các giao dịch đã xác nhận trước và trong failover để phát hiện mất, trùng hoặc sai thứ tự dữ liệu.

Tiếp tục thử đường khôi phục: node cũ quay lại có được đồng bộ trước khi nhận traffic không; backup có thể restore khi KMS/identity hoặc control plane gặp sự cố không; operator có thể truy cập runbook và credential khẩn cấp không. Tính RTO/RPO dựa trên kết quả thực tế và tiêu chí đã thống nhất.

## 9. Chỉ số cần quan sát

Không có một metric duy nhất chứng minh hệ thống đã loại bỏ SPOF. Kết hợp chỉ số ở cấp người dùng, dịch vụ, dependency và tài nguyên.

| Nhóm đo | Ví dụ tín hiệu | Câu hỏi cần trả lời |
|---|---|---|
| SLI dịch vụ | Request success, error rate, latency p95/p99, availability | Người dùng có tiếp tục hoàn thành chức năng quan trọng không? |
| Dependency | Availability, timeout, error, connection success, DNS latency | Thành phần dùng chung có đang làm nhiều luồng cùng lỗi không? |
| Saturation | CPU, memory, disk, inode, network, pool utilization, quota | Tài nguyên có gần giới hạn hoặc bị một bên chiếm dụng không? |
| Hàng đợi | Queue depth, consumer lag, oldest message age, retry, dead-letter | Công việc có bị dồn lại và phục hồi được sau lỗi không? |
| Failover | Detection time, promotion time, traffic shift, failback | Đường dự phòng có hoạt động trong thời gian cam kết không? |
| Dữ liệu | Replica lag, transaction marker, checksum, duplicate/missing record | Dữ liệu sau chuyển đổi hoặc restore có đầy đủ và nhất quán không? |
| Phục hồi | RTO thực tế, RPO thực tế, thời gian restore và đối soát | Dịch vụ và dữ liệu có trở lại trong giới hạn đã chấp nhận không? |

Metric cần có nhãn hoặc chiều phân rã phù hợp để xác định tenant, vùng, instance và dependency bị ảnh hưởng. Tránh cardinality quá lớn hoặc thu thập dữ liệu nhạy cảm không cần thiết. Kết hợp metric với log và trace để liên kết một request lỗi với dependency gây ra lỗi.

## 10. Ví dụ: tìm SPOF trong dịch vụ đặt hàng

Giả sử nền tảng đặt hàng có ba instance API ở hai zone, một cụm database, broker và các dịch vụ nền tảng dùng chung. Nhóm lập bản đồ thấy:

- API được phân tán nhưng cả ba instance dùng chung DNS resolver của một zone.
- Database có primary và replica, nhưng backup được mã hóa bằng khóa chỉ truy cập qua một KMS endpoint.
- Broker dùng chung cho đơn hàng, email và báo cáo; một consumer báo cáo bị lỗi có thể chiếm nhiều partition và tăng lag.
- Quy trình failover database cần operator đăng nhập qua một identity provider duy nhất.

Các phát hiện này chưa đủ để kết luận tất cả đều là SPOF. Nhóm cần xác minh mức dự phòng và hành vi thực tế.

**Kịch bản A — DNS resolver lỗi:** làm resolver không phản hồi trong môi trường thử. Quan sát API có tiếp tục gọi dependency qua cache hay không, thời điểm cache hết hạn, DNS retry và tác động đến các instance. Nếu cả ba instance cùng mất khả năng kết nối khi cache hết hạn, DNS là dependency chung có phạm vi ảnh hưởng lớn. Kiểm tra resolver dự phòng có nằm trong miền lỗi khác và có thực sự được sử dụng không.

**Kịch bản B — database primary dừng:** xác minh replica được promote, quyền ghi chuyển duy nhất sang node mới, API không tạo đơn trùng khi retry và giao dịch đã xác nhận vẫn tồn tại. Đo thời gian phục hồi SLI, replica lag và RPO thực tế. Sau đó cho node cũ quay lại và xác minh nó đồng bộ an toàn trước khi tham gia cụm.

**Kịch bản C — KMS không truy cập được:** thử đọc dữ liệu đang hoạt động, khởi động instance mới và restore backup trong điều kiện KMS bị gián đoạn. Một hệ thống có thể tiếp tục phục vụ nhờ khóa đã cache nhưng không thể tạo instance hoặc restore. Kết quả cho thấy cần đánh giá riêng đường hoạt động hiện tại và đường phục hồi sau sự cố.

**Kịch bản D — consumer báo cáo chiếm tài nguyên broker:** tăng tải báo cáo có kiểm soát và quan sát consumer xử lý đơn. Nếu queue đơn hàng bị trễ, cần kiểm tra partition, quota, giới hạn consumer và ưu tiên tài nguyên. Mục tiêu là cô lập luồng báo cáo để sự cố của nó không làm chậm nghiệp vụ cốt lõi.

Sau mỗi kịch bản, ghi rõ giả thuyết, biến cố, phạm vi ảnh hưởng, SLI/SLO, thời gian chuyển đổi, dữ liệu đối soát và giới hạn môi trường. Nếu phát hiện một điểm lỗi đơn, tạo hành động khắc phục có owner và xác minh lại bằng chính kịch bản đã thất bại.

## 11. Quy trình đánh giá và báo cáo

1. **Chọn luồng nghiệp vụ:** xác định chức năng cốt lõi, mức dịch vụ tối thiểu và SLI/SLO liên quan.
2. **Lập bản đồ phụ thuộc:** theo request, dữ liệu, cấu hình, danh tính, mạng và đường khôi phục.
3. **Nhận diện điểm dùng chung:** đánh dấu SPOF, bottleneck, miền lỗi chung, quota và tài nguyên có ít headroom.
4. **Xếp hạng rủi ro:** đánh giá mức tác động, phạm vi ảnh hưởng, khả năng phát hiện và thời gian phục hồi.
5. **Thiết kế giả thuyết:** chọn một lỗi hoặc tình huống quá tải; mô tả phản ứng mong đợi, chỉ số và điều kiện dừng.
6. **Thiết lập baseline và chạy thử:** ghi phiên bản, cấu hình, tải, dữ liệu, thời điểm và metric ban đầu.
7. **Gây lỗi và quan sát:** đo tác động đến luồng cốt lõi, tenant khác, dependency, hàng đợi và tài nguyên.
8. **Khôi phục và đối soát:** xác minh failover/failback, dữ liệu, RTO/RPO và trạng thái ổn định sau thử nghiệm.
9. **Báo cáo và theo dõi khắc phục:** ghi bằng chứng, giới hạn, owner, thời hạn và kết quả chạy lại.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn luồng nghiệp vụ và SLI/SLO] --> B[Lập bản đồ dependency và tài nguyên chung]
    B --> C[Đánh dấu SPOF, bottleneck và failure domain]
    C --> D[Xếp hạng rủi ro và chọn kịch bản]
    D --> E[Đo baseline và gây lỗi có kiểm soát]
    E --> F[Đo tác động, failover và dữ liệu]
    F --> G[Khôi phục, đối soát, tính RTO/RPO]
    G --> H[Báo cáo bằng chứng và hành động khắc phục]
```

Một báo cáo có thể kiểm tra lại cần có:

- Luồng nghiệp vụ, SLI/SLO và tiêu chí suy giảm được chấp nhận.
- Sơ đồ phụ thuộc, tài nguyên dùng chung và failure domain liên quan.
- SPOF/bottleneck được xác định cùng đường tác động đến chức năng.
- Kịch bản, giả thuyết, biến cố, phạm vi thử và điều kiện dừng.
- Metric, log, trace, mốc thời gian, dữ liệu đối chiếu và kết quả failover.
- RTO/RPO thực tế nếu có thử khôi phục; sai lệch so với mục tiêu.
- Giới hạn môi trường, giả định, rủi ro còn lại, owner và hành động tiếp theo.

## 12. Những sai lầm thường gặp

- **Đếm số instance rồi kết luận không có SPOF:** các instance có thể cùng phụ thuộc một tài nguyên chung hoặc một miền lỗi.
- **Coi hai bản sao là độc lập:** cần kiểm tra nguồn điện, mạng, zone, credential, cấu hình và control plane dùng chung.
- **Chỉ kiểm tra thành phần đã down:** tài nguyên gần bão hòa hoặc dependency phản hồi chậm cũng có thể vi phạm SLO.
- **Chỉ đo health check:** tiến trình có thể khỏe trong khi request nghiệp vụ timeout hoặc dữ liệu sai.
- **Cho rằng failover tự động luôn thành công:** cần xác minh quyền ghi, replica lag, capacity, routing, DNS và khả năng failback.
- **Dùng cache/fallback mà không quy định độ cũ:** dữ liệu cũ có thể làm sai quyết định nghiệp vụ hoặc tạo giao dịch không hợp lệ.
- **Không kiểm thử đường phục hồi:** backup có thể tồn tại nhưng không restore được khi identity, KMS hoặc control plane gặp lỗi.
- **Không kiểm tra tác động chéo tenant:** tài nguyên dùng chung có thể làm một workload gây suy giảm cho workload khác.
- **Gây nhiều lỗi cùng lúc mà không có giả thuyết:** khó xác định nguyên nhân và khó kết luận bằng chứng nào xác nhận giả thuyết.

## 13. Tiêu chí hoàn tất

Một đợt kiểm thử SPOF và tài nguyên dùng chung chỉ nên đóng khi:

1. Bản đồ dependency thể hiện các thành phần bắt buộc, tài nguyên dùng chung và failure domain có liên quan.
2. Các điểm lỗi đơn và nút thắt quan trọng được xếp hạng theo tác động nghiệp vụ.
3. Kịch bản đã kiểm tra phản ứng khi thành phần lỗi, chậm hoặc quá tải; phạm vi ảnh hưởng được đo bằng SLI/SLO.
4. Đường dự phòng có đủ năng lực, được kích hoạt đúng và không tạo split-brain hoặc lỗi dữ liệu.
5. Hàng đợi, retry, pool và tài nguyên trở lại trạng thái ổn định sau khi dependency phục hồi.
6. Dữ liệu được đối soát; RTO/RPO đạt mục tiêu nếu nằm trong phạm vi thử nghiệm.
7. Bằng chứng, giới hạn, rủi ro còn lại và hành động khắc phục có owner được ghi lại.

Kiểm thử điểm lỗi đơn và tài nguyên dùng chung giúp nhìn thấy rủi ro nằm giữa các thành phần, nơi sơ đồ triển khai nhiều instance có thể tạo cảm giác dự phòng nhưng chưa bảo đảm độc lập. Khi lần theo dependency, phân tích failure domain và thử nghiệm có kiểm soát, nhóm có thể xác định điểm nào làm phạm vi ảnh hưởng lan rộng, tài nguyên nào dễ bão hòa và liệu phương án failover/khôi phục có thực sự bảo vệ được chức năng nghiệp vụ.
