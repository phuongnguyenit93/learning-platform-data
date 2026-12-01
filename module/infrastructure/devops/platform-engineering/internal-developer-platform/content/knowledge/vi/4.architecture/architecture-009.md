# Đánh giá điểm lỗi tập trung và phạm vi ảnh hưởng của nền tảng

Internal Developer Platform (IDP) kết nối nhiều khả năng dùng chung để lập trình viên có thể tạo dịch vụ, yêu cầu tài nguyên và triển khai theo những lộ trình chuẩn. Một portal có thể gọi service catalog, API điều phối, hệ thống danh tính, kho mã nguồn, pipeline, bộ máy policy, nền tảng hạ tầng và hệ thống quan sát. Sự tích hợp này tạo trải nghiệm thống nhất, nhưng cũng tạo ra các phụ thuộc chung: một thành phần gặp sự cố có thể làm gián đoạn nhiều hành trình hoặc nhiều nhóm cùng lúc.

Khi thiết kế kiến trúc IDP, cần nhận diện **điểm lỗi tập trung** (single point of failure, SPOF) và đánh giá **phạm vi ảnh hưởng** (blast radius) nếu thành phần hoặc phụ thuộc đó ngừng hoạt động, hoạt động sai hoặc bị xâm phạm. Mục tiêu là hiểu điều gì có thể hỏng, bao nhiêu người dùng và dịch vụ bị ảnh hưởng, khả năng nào vẫn hoạt động, và tổ chức cần cơ chế phục hồi nào. Đây là cơ sở để quyết định nơi cần dự phòng, cách cô lập lỗi và mức độ sẵn sàng phù hợp với vai trò của từng thành phần.

## 1. Phân biệt điểm lỗi tập trung và phạm vi ảnh hưởng

SPOF là một thành phần hoặc phụ thuộc mà nếu nó thất bại thì một chức năng quan trọng không thể tiếp tục, trong khi chưa có phương án dự phòng đủ khả năng đảm nhận. Thành phần đó có thể là một máy chủ, một cơ sở dữ liệu, một vùng mạng, một tài khoản dịch vụ, một cụm điều khiển hoặc một nhà cung cấp bên ngoài.

Blast radius mô tả phạm vi hệ thống, người dùng, dữ liệu hoặc hoạt động bị ảnh hưởng khi một lỗi xảy ra. Một thành phần có thể là SPOF đối với một chức năng nhưng phạm vi ảnh hưởng chỉ giới hạn ở một nhóm nhỏ. Ngược lại, một thành phần không hoàn toàn là SPOF vẫn có thể tạo blast radius lớn nếu nó được nhiều dịch vụ cùng phụ thuộc hoặc lỗi lan truyền qua các kết nối.

Ví dụ:

- Một instance của workflow engine không có bản dự phòng có thể là SPOF đối với các yêu cầu cấp phát mới.
- Một hệ thống danh tính dùng chung có thể khiến người dùng không đăng nhập được vào portal, API và một số công cụ triển khai cùng lúc.
- Một lỗi cấu hình policy dùng chung có thể từ chối hàng loạt yêu cầu hợp lệ hoặc cho phép cấu hình không an toàn trên nhiều nhóm.
- Một dịch vụ catalog gặp sự cố có thể làm mất khả năng tra cứu chủ sở hữu và phụ thuộc, nhưng các ứng dụng đã triển khai vẫn có thể tiếp tục phục vụ người dùng.

Khi đánh giá kiến trúc, không nên chỉ hỏi “thành phần này có dự phòng không?”. Cần hỏi thêm: dự phòng có độc lập với lỗi ban đầu không, có tự chuyển đổi được không, trạng thái có được đồng bộ không, và khi lỗi xảy ra thì chức năng nào thực sự dừng lại.

## 2. Xác định các vùng lỗi trong kiến trúc IDP

Vùng lỗi (failure domain) là phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một nguyên nhân chung. Các vùng lỗi thường gặp gồm tiến trình, máy chủ, rack, vùng khả dụng, vùng địa lý, mạng, tài khoản hoặc subscription cloud, cụm Kubernetes, dịch vụ quản lý danh tính và nhà cung cấp bên ngoài.

Một IDP điển hình có thể được phân rã thành các nhóm thành phần sau:

| Nhóm thành phần | Ví dụ | Rủi ro phụ thuộc cần xem xét |
|---|---|---|
| Giao diện và API | Developer portal, API gateway, endpoint self-service | Một điểm truy cập duy nhất, lỗi DNS, chứng thư, gateway hoặc xác thực |
| Danh mục và metadata | Service catalog, cơ sở dữ liệu metadata, tìm kiếm | Mất dữ liệu ownership, phụ thuộc vào một database hoặc index |
| Điều phối | Workflow engine, queue, event bus, worker | Hàng đợi bị nghẽn, worker cạn tài nguyên, trạng thái workflow không nhất quán |
| Danh tính và quyền | Identity provider, nhóm, role, policy decision point | Lỗi đăng nhập, quyền bị cấp sai hoặc phụ thuộc vào một tenant |
| Template và mã nguồn | Template repository, Git provider, artifact registry | Không thể tạo dự án mới, tải dependency hoặc lấy artifact |
| CI/CD và triển khai | Pipeline controller, runner, deployment controller | Không thể build hoặc triển khai; runner dùng chung bị quá tải |
| Cấp phát hạ tầng | Cloud API, Kubernetes control plane, network, storage | Không thể tạo tài nguyên hoặc sự cố lan sang workload |
| Bảo mật | Secret manager, policy engine, certificate authority | Không thể lấy secret, xác thực dịch vụ hoặc đánh giá policy |
| Quan sát và vận hành | Metrics, logs, traces, alerting, incident tooling | Mất khả năng phát hiện hoặc điều tra sự cố |

Danh sách này là điểm bắt đầu. Mỗi tổ chức cần bổ sung hệ thống thực tế, vùng triển khai, nhà cung cấp và các kết nối mà IDP đang sử dụng. Đặc biệt, cần ghi nhận cả phụ thuộc gián tiếp: portal gọi API gateway, gateway gọi identity provider, workflow gọi secret manager và cloud API. Một sơ đồ chỉ có các thành phần nội bộ sẽ bỏ sót nhiều điểm lỗi quan trọng.

## 3. Lập bản đồ phụ thuộc và đường đi của một hành trình

Đánh giá nên bắt đầu từ hành trình người dùng thay vì chỉ nhìn sơ đồ hạ tầng. Với hành trình tạo dịch vụ, hãy lần theo từng lời gọi và trạng thái từ portal đến khi repository, pipeline, tài nguyên và catalog sẵn sàng. Với hành trình triển khai, cần lần theo đường đi từ commit đến build, kiểm tra, phê duyệt và rollout.

Sơ đồ khái quát một luồng tạo dịch vụ:

```mermaid
flowchart TD
    U[Developer] --> P[Developer portal]
    P --> I[Identity provider]
    P --> A[Self-service API]
    A --> W[Workflow engine]
    W --> G[Policy engine]
    W --> S[Secret manager]
    W --> R[Git provider]
    W --> C[Cloud API hoặc Kubernetes]
    W --> D[Service catalog]
    W --> E[Event và observability]
```

Với mỗi cạnh trong sơ đồ, ghi lại giao thức, danh tính được dùng, timeout, retry, giới hạn tốc độ, cách xác thực và hành vi khi phụ thuộc không sẵn sàng. Một kết nối đồng bộ có thể khiến yêu cầu chờ theo thời gian phản hồi của hệ thống phía sau; một kết nối bất đồng bộ có thể giảm phụ thuộc thời gian thực nhưng cần cơ chế lưu sự kiện, retry và xử lý sự kiện trùng.

Một bản đồ phụ thuộc hữu ích cần thể hiện:

- Thành phần gọi và thành phần được gọi.
- Hành trình hoặc chức năng phụ thuộc vào kết nối.
- Phụ thuộc đồng bộ hay bất đồng bộ.
- Dữ liệu hoặc trạng thái nào được truyền qua.
- Hành vi khi timeout, mất kết nối hoặc nhận phản hồi lỗi.
- Có phương án thay thế, cache, queue hoặc chế độ hoạt động suy giảm hay không.

Đường đi này giúp phát hiện phụ thuộc chung. Chẳng hạn, nhiều workflow có thể dùng các worker riêng nhưng tất cả đều ghi trạng thái vào cùng một database. Nhìn riêng từng worker sẽ tạo cảm giác có dự phòng, trong khi database vẫn là điểm lỗi tập trung.

## 4. Phân biệt control plane và workload plane

Một nguyên tắc quan trọng của kiến trúc IDP là giới hạn tác động của lỗi nền tảng đến các dịch vụ mà nền tảng đã tạo ra. Có thể phân biệt:

- **Control plane của IDP:** portal, API, catalog, workflow, policy và các thành phần điều phối việc tạo hoặc thay đổi tài nguyên.
- **Workload plane:** các ứng dụng, dịch vụ, dữ liệu và tài nguyên đang chạy để phục vụ người dùng cuối.

Nếu portal hoặc workflow engine tạm thời không hoạt động, lập trình viên có thể không tạo được dịch vụ mới hoặc không gửi được một lần triển khai mới. Tuy nhiên, các ứng dụng đang chạy nên tiếp tục phục vụ nếu chúng không cần gọi control plane trong đường xử lý request thông thường.

Thiết kế cần tránh để workload phụ thuộc thời gian thực vào portal, catalog hoặc workflow engine cho mọi request. Ví dụ, ứng dụng đang chạy không nên phải truy vấn service catalog mỗi lần xử lý yêu cầu của người dùng. Cấu hình cần thiết cho runtime nên được phân phối và lưu ở nơi phù hợp với workload, có cơ chế cập nhật và rollback riêng.

Tương tự, khi IDP điều khiển Kubernetes hoặc cloud account, cần hiểu ranh giới giữa control plane của IDP và control plane của hạ tầng. Một sự cố ở hệ thống điều phối IDP không nhất thiết phải làm mất khả năng hoạt động của cluster hoặc ứng dụng. Ngược lại, nếu tất cả dịch vụ đều chạy trong cùng một cluster mà IDP quản lý, sự cố cluster có thể đồng thời ảnh hưởng cả nền tảng và workload. Khi mức độ quan trọng yêu cầu, nên xem xét tách biệt miền triển khai hoặc ít nhất tách tài nguyên, quyền và giới hạn năng lực.

## 5. Đánh giá SPOF trong từng thành phần

Một thành phần chỉ thực sự có tính sẵn sàng cao khi các lớp phụ thuộc của nó cũng được xem xét. Hai replica ứng dụng cùng nằm trên một node, cùng dùng một volume hoặc cùng truy cập một endpoint database đơn lẻ không tạo ra khả năng chịu lỗi đầy đủ.

| Thành phần | Câu hỏi để phát hiện SPOF | Biện pháp thường dùng |
|---|---|---|
| Portal và API | Có nhiều instance ở các vùng lỗi độc lập không? DNS, gateway và chứng thư có dự phòng không? | Nhiều replica, load balancer, health check, triển khai đa vùng phù hợp |
| Database catalog | Có node dự phòng, backup đã kiểm chứng và quy trình failover không? | Replication, backup, phục hồi theo thời điểm, kiểm tra failover |
| Workflow engine | Worker, scheduler và kho trạng thái có thể tiếp tục khi một instance mất không? | Nhiều worker, scheduler dự phòng, lưu trạng thái bền vững, queue có HA |
| Event bus | Một broker hoặc một partition lỗi có làm dừng mọi workflow không? | Replication, phân vùng hợp lý, consumer retry và dead-letter queue |
| Identity provider | Có phương án khi nhà cung cấp hoặc tenant không sẵn sàng không? | Nhiều endpoint hoặc phương án khôi phục được hỗ trợ; cache token trong giới hạn an toàn |
| Secret manager | Các workload và workflow có cùng phụ thuộc một endpoint hoặc một vùng không? | Khả năng sẵn sàng theo vùng, cache secret có kiểm soát, kế hoạch xoay vòng và phục hồi |
| Git và artifact | Một nhà cung cấp hoặc registry có làm dừng mọi hoạt động build không? | Mirror phù hợp, cache artifact, quy trình chuyển đổi và lưu giữ nguồn cần thiết |
| Hạ tầng runtime | Toàn bộ dịch vụ có cùng cluster, zone hoặc network không? | Phân tán workload theo failure domain và thiết kế phục hồi phù hợp |

Không phải mọi thành phần đều cần triển khai đa vùng. Một service catalog chỉ phục vụ tra cứu nội bộ có thể chấp nhận thời gian gián đoạn dài hơn hệ thống cấp phát production. Cần căn cứ vào mức độ quan trọng, yêu cầu phục hồi, chi phí và khả năng vận hành để lựa chọn mức dự phòng.

## 6. Ước lượng phạm vi ảnh hưởng khi một phụ thuộc hỏng

Blast radius không chỉ là số máy chủ bị mất. Với IDP, có thể đánh giá trên nhiều chiều:

1. **Người dùng:** một cá nhân, một nhóm, một đơn vị hay toàn bộ lập trình viên.
2. **Hành trình:** tra cứu catalog, tạo dịch vụ, cấp tài nguyên, build, triển khai hay tất cả.
3. **Workload:** chỉ control plane, một nhóm dịch vụ hay ứng dụng production của nhiều đơn vị.
4. **Dữ liệu:** chỉ mất khả năng đọc tạm thời, mất cập nhật mới, sai metadata hay mất dữ liệu không thể phục hồi.
5. **Thời gian:** gián đoạn vài phút, nhiều giờ hay kéo dài đến khi nhà cung cấp khôi phục.
6. **Bảo mật và tuân thủ:** quyền bị mở rộng, secret lộ, policy bị bỏ qua hoặc audit log không đầy đủ.

Có thể dùng bảng đánh giá định tính sau để so sánh các kịch bản:

| Kịch bản lỗi | Chức năng trực tiếp bị ảnh hưởng | Phạm vi có thể lan tới | Khả năng tiếp tục hoạt động |
|---|---|---|---|
| Portal ngừng hoạt động | Người dùng không mở được giao diện self-service | Các nhóm cần tạo yêu cầu mới | API có thể còn hoạt động qua kênh khác; workload đang chạy tiếp tục nếu tách biệt |
| Workflow engine hoặc queue lỗi | Yêu cầu mới không được điều phối hoặc bị tồn đọng | Nhiều hành trình cấp phát và triển khai | Các ứng dụng đã triển khai tiếp tục chạy; request cần được lưu và xử lý lại |
| Catalog database lỗi | Không tra cứu hoặc cập nhật metadata | Onboarding, khám phá dịch vụ, một số policy phụ thuộc ownership | Các workload không truy vấn catalog ở runtime vẫn tiếp tục hoạt động |
| Identity provider lỗi | Đăng nhập hoặc lấy token mới thất bại | Portal, API và công cụ tích hợp dùng chung danh tính | Token còn hiệu lực có thể tiếp tục được dùng theo chính sách; không được bỏ qua xác thực |
| Policy engine lỗi | Không đánh giá được yêu cầu mới | Cấp phát và triển khai cần quyết định policy | Hành động rủi ro cao nên dừng an toàn; chức năng không cần quyết định mới có thể tiếp tục |
| Cloud API lỗi | Không tạo hoặc thay đổi được tài nguyên | Workflow cấp phát ở vùng hoặc tài khoản phụ thuộc | Workload hiện có thường tiếp tục chạy; yêu cầu mới cần retry có kiểm soát |
| Cấu hình secret sai | Workflow hoặc workload không lấy được thông tin xác thực | Nhiều dịch vụ dùng chung secret hoặc cùng một phiên bản cấu hình | Cần khoanh vùng theo secret, phiên bản và nhóm phụ thuộc; xoay vòng khi cần |

Khi một thành phần có nhiều người dùng, hãy ước lượng số lượng hành trình, nhóm và workload phụ thuộc trực tiếp lẫn gián tiếp. Đừng giả định rằng tất cả người dùng đều bị ảnh hưởng giống nhau: một số nhóm có thể dùng template hoặc vùng triển khai khác, trong khi nhóm khác phụ thuộc hoàn toàn vào thành phần lỗi.

## 7. Phân tích kịch bản lỗi và đường lan truyền

Một lỗi thường lan rộng qua chuỗi phụ thuộc. Ví dụ, identity provider chậm khiến API gateway chờ xác thực; request tồn đọng làm tăng số kết nối và tiêu thụ worker; workflow bắt đầu timeout; retry đồng loạt tiếp tục tạo tải lên identity provider. Một lỗi ban đầu ở bên ngoài có thể trở thành sự cố dây chuyền trong IDP.

Sơ đồ minh họa đường lan truyền:

```mermaid
flowchart TD
    A[Identity provider phản hồi chậm] --> B[API gateway giữ request lâu]
    B --> C[Connection pool và worker cạn]
    C --> D[Workflow timeout]
    D --> E[Retry đồng loạt]
    E --> A
    C --> F[Portal và API khó phục vụ yêu cầu khác]
```

Để giảm lan truyền, cần đặt timeout có giới hạn, retry có exponential backoff và jitter, giới hạn số lần thử, circuit breaker và bulkhead khi phù hợp. Mỗi cơ chế giải quyết một vấn đề khác nhau:

- **Timeout:** giới hạn thời gian một request chờ phụ thuộc.
- **Retry có kiểm soát:** thử lại lỗi tạm thời với khoảng chờ tăng dần và giới hạn tổng số lần.
- **Circuit breaker:** tạm ngừng gọi phụ thuộc đang lỗi để tránh làm cạn tài nguyên phía gọi.
- **Bulkhead:** giới hạn tài nguyên theo nhóm hoặc loại hành trình để một luồng không chiếm hết năng lực dùng chung.
- **Rate limit và queue:** điều tiết lưu lượng, hấp thụ đợt tăng tải và bảo vệ hệ thống phía sau.
- **Dead-letter queue:** giữ các sự kiện không thể xử lý sau số lần thử quy định để điều tra và xử lý có kiểm soát.

Retry chỉ an toàn khi thao tác có tính idempotent hoặc có cơ chế chống tạo trùng. Nếu một lần cấp phát đã tạo tài nguyên nhưng phản hồi bị mất, retry mù có thể tạo thêm tài nguyên và phát sinh chi phí. Workflow cần lưu trạng thái bước, request ID và khóa idempotency phù hợp.

## 8. Giảm blast radius bằng cô lập và giới hạn tài nguyên

Các thành phần dùng chung giúp giảm chi phí và tạo chuẩn thống nhất, nhưng nếu mọi nhóm cùng dùng một worker pool, một queue hoặc một credential, sự cố có thể ảnh hưởng đồng thời đến tất cả. Cần thiết kế ranh giới cô lập phù hợp với mức độ quan trọng và đặc tính tải.

Một số biện pháp thường dùng:

- **Phân vùng theo tenant hoặc nhóm:** tách queue, quota, namespace hoặc worker pool để một nhóm không chiếm hết tài nguyên của nhóm khác.
- **Phân tách môi trường:** giới hạn quyền và tài nguyên giữa development, staging và production.
- **Giới hạn đồng thời:** đặt concurrency limit cho từng hành trình hoặc loại tác vụ có chi phí cao.
- **Tách control plane khỏi workload:** lỗi portal hoặc workflow không làm ứng dụng đang chạy phụ thuộc vào chúng trong đường xử lý chính.
- **Tách quyền và credential:** mỗi workflow hoặc nhóm chức năng dùng danh tính có phạm vi quyền tối thiểu.
- **Triển khai theo đợt:** cập nhật template, policy hoặc thành phần điều phối theo nhóm nhỏ trước khi mở rộng.
- **Giới hạn phụ thuộc chung:** tránh để tất cả thành phần quan trọng cùng phụ thuộc một vùng, một tài khoản hoặc một dịch vụ quản lý đơn lẻ.

Cô lập cần cân bằng với chi phí và độ phức tạp. Tách riêng mọi thành phần cho từng nhóm có thể làm tăng chi phí vận hành, trong khi chia sẻ hoàn toàn có thể tăng blast radius. Hãy chọn ranh giới dựa trên mức độ quan trọng, yêu cầu tuân thủ, mô hình tải và hậu quả khi xảy ra lỗi.

## 9. Thiết kế dự phòng và chuyển đổi khi lỗi

Dự phòng (redundancy) chỉ có tác dụng khi bản dự phòng không cùng chịu lỗi với thành phần chính. Hai replica chạy trên cùng node hoặc hai database đặt trong cùng một vùng lỗi có thể cùng mất khi node hoặc vùng đó gặp sự cố. Cần phân bố theo failure domain và xác minh đường mạng, quyền truy cập, cấu hình, dữ liệu và khả năng chuyển đổi.

Các kiểu dự phòng thường gặp:

- **Active-active:** nhiều instance cùng phục vụ lưu lượng. Cần xử lý nhất quán dữ liệu, session, phân phối tải và hành vi khi một vùng mất.
- **Active-passive:** một thành phần chính phục vụ, thành phần dự phòng tiếp quản khi phát hiện lỗi. Cần xác định cách phát hiện, thời gian chuyển đổi và tránh split-brain.
- **Warm standby:** môi trường dự phòng được duy trì ở trạng thái sẵn sàng một phần và cần mở rộng hoặc khôi phục khi có sự cố.
- **Backup và restore:** phù hợp để phục hồi dữ liệu hoặc cấu hình khi replication không đủ hoặc khi xảy ra lỗi logic, xóa nhầm hay mã hóa dữ liệu.

Không có mô hình nào thay thế được việc kiểm thử. Failover có thể thất bại do DNS cache, chứng thư hết hạn, quyền chưa được đồng bộ, dữ liệu trễ hoặc cấu hình dự phòng đã lỗi thời. Cần chạy diễn tập định kỳ và ghi nhận thời gian phục hồi thực tế.

## 10. Xác định RTO, RPO và mức độ sẵn sàng phù hợp

Hai mục tiêu phục hồi thường dùng là:

- **RTO (Recovery Time Objective):** thời gian gián đoạn tối đa mà tổ chức đặt mục tiêu trước khi dịch vụ được khôi phục.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, biểu diễn bằng khoảng thời gian dữ liệu.

Ví dụ, nếu catalog có RTO là 1 giờ và RPO là 15 phút, kế hoạch phục hồi cần hướng tới việc khôi phục khả năng truy cập catalog trong vòng một giờ và giới hạn mất dữ liệu cập nhật trong khoảng 15 phút. Đây là mục tiêu thiết kế; chỉ có diễn tập mới cho biết khả năng thực tế có đáp ứng hay không.

Không phải mọi thành phần IDP đều cần cùng một mục tiêu. Workflow đang xử lý yêu cầu cấp tài nguyên production có thể cần lưu trạng thái bền vững và phục hồi nhanh. Một dashboard phân tích ít quan trọng có thể chấp nhận RTO dài hơn. Cần xác định mục tiêu theo tác động kinh doanh và hành trình phụ thuộc.

Độ sẵn sàng của một chuỗi phụ thuộc nối tiếp thường thấp hơn độ sẵn sàng của từng thành phần riêng lẻ. Nếu tất cả thành phần đều bắt buộc phải hoạt động và giả định độc lập, độ sẵn sàng tổng thể xấp xỉ tích độ sẵn sàng của từng thành phần. Ví dụ hai phụ thuộc nối tiếp, mỗi phụ thuộc đạt 99,9%, có độ sẵn sàng kết hợp xấp xỉ 99,8%. Trong thực tế, lỗi có thể tương quan nên phép tính này chỉ là ước lượng ban đầu; cần đánh giá cả vùng lỗi và nguyên nhân chung.

## 11. Chuẩn bị chế độ suy giảm có kiểm soát

Khi một phụ thuộc không sẵn sàng, không phải chức năng nào cũng cần dừng. Chế độ suy giảm (graceful degradation) cho phép giữ lại những khả năng an toàn và có ích trong khi giới hạn các hành động cần phụ thuộc đang lỗi.

| Thành phần lỗi | Hành vi suy giảm có thể cân nhắc |
|---|---|
| Service catalog | Hiển thị bản cache có ghi rõ thời điểm cập nhật; tạm khóa thao tác cần metadata mới nếu không thể xác minh |
| Workflow engine | Tiếp nhận và lưu yêu cầu vào hàng đợi bền vững nếu có thể; hiển thị trạng thái đang chờ xử lý |
| Policy engine | Từ chối an toàn các thao tác rủi ro cao; không mặc định cho phép khi không đánh giá được policy |
| Observability | Tiếp tục hoạt động trong giới hạn, lưu log cục bộ hoặc buffer có kiểm soát; cảnh báo rõ khả năng quan sát đang suy giảm |
| Git provider | Cho phép tra cứu dữ liệu cache phù hợp; tạm dừng tạo repository mới nếu không thể bảo đảm kết quả |
| Cloud API | Giữ yêu cầu ở trạng thái chờ và retry theo chính sách; tránh tạo tài nguyên một phần không được quản lý |

Chế độ suy giảm cần được thiết kế theo rủi ro. Cache metadata cũ có thể hữu ích cho tra cứu, nhưng dữ liệu quyền hoặc policy cũ có thể dẫn đến quyết định sai. Không nên dùng dữ liệu stale để cấp quyền hoặc cấp tài nguyên nhạy cảm nếu không có quy tắc rõ ràng về tính hợp lệ.

## 12. Kiểm thử khả năng chịu lỗi và kế hoạch phục hồi

Sơ đồ kiến trúc và tài liệu vận hành chỉ mô tả dự định. Khả năng chịu lỗi phải được kiểm chứng qua thử nghiệm có kiểm soát.

Các hình thức kiểm thử có thể bao gồm:

- Tắt một instance hoặc worker để xác nhận lưu lượng được chuyển sang instance còn lại.
- Làm chậm hoặc ngắt kết nối đến dịch vụ phụ thuộc để kiểm tra timeout, retry và circuit breaker.
- Tạo tải tăng đột biến để kiểm tra queue, rate limit và bulkhead.
- Mô phỏng mất một vùng khả dụng để xác minh khả năng tiếp tục hoặc phục hồi.
- Khôi phục database từ backup và kiểm tra tính toàn vẹn của catalog, workflow state và cấu hình.
- Diễn tập sự cố identity provider, secret manager hoặc Git provider.
- Kiểm tra việc triển khai policy hoặc template lỗi có thể rollback và khoanh vùng theo đợt hay không.

Mỗi thử nghiệm cần có giả thuyết, phạm vi, điều kiện dừng, người chịu trách nhiệm và cách khôi phục. Bắt đầu ở môi trường thử nghiệm hoặc một nhóm pilot; chỉ mở rộng khi rủi ro được kiểm soát. Sau thử nghiệm, ghi nhận kết quả thực tế, thời gian phát hiện, thời gian phục hồi, dữ liệu bị ảnh hưởng và các giả định sai.

Runbook nên nêu dấu hiệu nhận biết, cách xác định blast radius, hành động cô lập, phương án failover, cách thông báo, bước khôi phục và tiêu chí đóng sự cố. Runbook cũng cần có người sở hữu và được cập nhật sau diễn tập hoặc sự cố thực tế.

## 13. Ví dụ đánh giá: workflow engine dùng chung

Giả sử một IDP có một workflow engine điều phối các hành trình tạo dịch vụ, cấp cơ sở dữ liệu và triển khai. Tất cả yêu cầu được ghi vào một queue và xử lý bởi một nhóm worker dùng chung. Nếu worker pool bị quá tải hoặc queue không sẵn sàng, nhiều hành trình sẽ cùng bị đình trệ.

Đánh giá ban đầu có thể như sau:

| Hạng mục | Nhận định |
|---|---|
| Chức năng phụ thuộc | Tạo dịch vụ, cấp tài nguyên, triển khai và một số tác vụ bảo trì |
| SPOF tiềm ẩn | Queue đơn lẻ, database trạng thái, scheduler hoặc worker pool dùng chung |
| Blast radius | Nhiều nhóm không thể khởi tạo hoặc thay đổi tài nguyên; workload hiện có có thể vẫn chạy |
| Dấu hiệu phát hiện | Queue depth tăng, tuổi message lớn nhất tăng, workflow timeout, worker saturation |
| Kiểm soát hiện có cần xác minh | Replication, durable message, retry có giới hạn, idempotency, quota và cảnh báo |
| Phục hồi | Khôi phục queue hoặc worker, tiếp tục xử lý trạng thái còn tồn đọng, kiểm tra yêu cầu trùng và sai lệch |

Thiết kế cải thiện có thể dùng queue bền vững có khả năng sẵn sàng cao, nhiều worker phân bố qua các vùng lỗi, giới hạn concurrency theo hành trình và dead-letter queue cho yêu cầu không thể xử lý. Workflow lưu trạng thái bước và dùng idempotency để tránh cấp phát trùng khi worker khởi động lại. Các workload đã triển khai được tách khỏi đường phụ thuộc thời gian thực vào workflow engine.

Sau thay đổi, nhóm cần thử nghiệm mất một worker, mất kết nối database, queue backlog và khôi phục từ sự cố. Tiêu chí đạt có thể gồm: yêu cầu không mất, không tạo tài nguyên trùng, các hành trình ưu tiên tiếp tục trong RTO đã đặt, và các workload đang chạy không bị gián đoạn bởi sự cố control plane.

## 14. Mẫu đánh giá điểm lỗi tập trung và blast radius

Khi rà soát một thành phần hoặc phụ thuộc, nhóm kiến trúc và vận hành có thể dùng mẫu sau:

| Trường | Nội dung cần ghi |
|---|---|
| Thành phần | Tên dịch vụ, phiên bản, vị trí và nhóm sở hữu |
| Chức năng | Hành trình hoặc khả năng IDP phụ thuộc vào thành phần |
| Failure domain | Tiến trình, node, zone, region, network, account hoặc nhà cung cấp |
| Phụ thuộc trực tiếp và gián tiếp | Thành phần gọi, thành phần được gọi và đường truyền trạng thái |
| SPOF | Có thành phần đơn lẻ nào khiến chức năng quan trọng dừng không? |
| Blast radius | Nhóm người dùng, hành trình, workload, dữ liệu và môi trường có thể bị ảnh hưởng |
| Phát hiện | Metric, log, trace, health check và cảnh báo nào báo hiệu lỗi? |
| Cô lập | Timeout, retry, bulkhead, quota, phân vùng hoặc chế độ suy giảm nào áp dụng? |
| Dự phòng | Mô hình active-active, active-passive, warm standby hoặc backup/restore |
| Phục hồi | RTO, RPO, runbook, người chịu trách nhiệm và phương án truyền thông |
| Kiểm chứng | Kịch bản thử nghiệm, kết quả gần nhất và vấn đề còn tồn tại |

Việc đánh giá SPOF và blast radius nên được cập nhật khi thêm phụ thuộc mới, thay đổi ranh giới triển khai hoặc mở rộng IDP cho nhiều nhóm hơn. Một kiến trúc từng phù hợp với vài nhóm pilot có thể tạo ra phạm vi ảnh hưởng lớn khi trở thành đường đi mặc định của toàn tổ chức. Khi nhận diện rõ vùng lỗi, phụ thuộc chung và hành vi suy giảm, nhóm nền tảng có thể đầu tư dự phòng đúng chỗ, cô lập sự cố và bảo vệ các workload đang hoạt động.
