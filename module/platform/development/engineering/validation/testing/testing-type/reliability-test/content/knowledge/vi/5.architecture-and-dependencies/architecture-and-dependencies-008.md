# Đánh giá giả định độc lập khi có nhiều bản sao

Triển khai nhiều bản sao (*replicas*) thường được dùng để tăng khả năng sẵn sàng và chịu lỗi. Tuy nhiên, số lượng bản sao chỉ có ý nghĩa khi chúng có thể tiếp tục hoạt động khi một bản sao hoặc một miền lỗi gặp sự cố. Nếu các bản sao cùng dùng một nguồn điện, tuyến mạng, vùng triển khai, hệ thống danh tính, cấu hình, control plane hoặc phụ thuộc dữ liệu, chúng có thể hỏng đồng thời. Khi đó, phép tính độ tin cậy dựa trên giả định các bản sao độc lập sẽ đánh giá quá cao khả năng bảo vệ của kiến trúc.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khôi phục sau sự cố. Mục tiêu là giúp người kiểm thử xác định ý nghĩa của tính độc lập, tìm các nguyên nhân có thể làm nhiều bản sao cùng lỗi, kiểm tra giả định bằng bằng chứng kiến trúc và thực nghiệm, rồi đánh giá tác động đến availability, tính nhất quán dữ liệu và khả năng phục hồi.

## 1. Tính độc lập của bản sao có nghĩa gì?

Trong một kiến trúc dự phòng, **tính độc lập** là mức độ mà sự cố của một bản sao hoặc một miền lỗi không làm các bản sao còn lại mất khả năng cung cấp chức năng cần thiết. Đây là một giả định về quan hệ giữa các sự kiện lỗi. Giả định đó phải được đánh giá theo một phạm vi cụ thể, chẳng hạn độc lập về nguồn điện, mạng, storage, vùng triển khai, cấu hình, dữ liệu hoặc quyền quản trị.

Hai bản sao không nhất thiết phải độc lập tuyệt đối. Chúng có thể chia sẻ một số thành phần mà vẫn chịu được những loại sự cố nhất định. Ví dụ, hai application instance có thể dùng chung một database cluster nhưng độc lập về máy chủ và tiến trình ứng dụng. Thiết kế đó có thể chịu được lỗi một instance, nhưng chưa chắc chịu được lỗi database cluster. Vì vậy, kết luận phải nói rõ độc lập trước loại sự cố nào và ở cấp nào.

Một số câu hỏi cần đặt ra:

- Khi một instance dừng, bản sao khác có tiếp nhận được request không?
- Khi mất một máy chủ, rack, zone hoặc region, còn bản sao nào nằm ngoài miền lỗi đó không?
- Các bản sao có dùng chung dịch vụ xác thực, DNS, secret manager, KMS, registry hoặc control plane không?
- Một cấu hình sai, bản phát hành lỗi hoặc credential hết hạn có thể tác động đến tất cả bản sao không?
- Dữ liệu được nhân bản có thể mang theo lỗi logic, thao tác xóa nhầm hoặc dữ liệu hỏng sang các bản sao khác không?
- Hệ thống điều phối failover có còn hoạt động khi thành phần chính hoặc control plane gặp sự cố không?

Điều cần chứng minh là khả năng tiếp tục phục vụ trong những tình huống đã xác định, chứ không phải chỉ chứng minh có nhiều tiến trình hoặc nhiều máy chủ đang chạy.

## 2. Vì sao số lượng bản sao không đủ để kết luận?

Giả sử một dịch vụ có ba instance ứng dụng. Nếu cả ba instance cùng nằm trên một máy chủ vật lý, sự cố máy chủ có thể làm cả ba ngừng. Nếu chúng nằm trên ba máy chủ nhưng cùng một rack, sự cố nguồn điện của rack vẫn có thể ảnh hưởng cả ba. Nếu chúng được phân tán qua nhiều zone nhưng cùng phụ thuộc một DNS resolver duy nhất, lỗi DNS có thể làm tất cả mất kết nối tới database hoặc dịch vụ thanh toán.

Ví dụ kiến trúc dưới đây có ba bản sao ứng dụng nhưng vẫn có các điểm phụ thuộc chung:

```mermaid
flowchart TD
    U[Người dùng] --> LB[Load balancer]
    LB --> A[Replica A - Zone 1]
    LB --> B[Replica B - Zone 2]
    LB --> C[Replica C - Zone 3]
    A --> DB[(Database dùng chung)]
    B --> DB
    C --> DB
    A --> DNS[DNS resolver dùng chung]
    B --> DNS
    C --> DNS
    A --> IDP[Identity provider dùng chung]
    B --> IDP
    C --> IDP
```

Trong mô hình này, ba replica ứng dụng có thể chịu được lỗi riêng lẻ của một instance. Tuy nhiên, database, DNS và identity provider vẫn có thể là các phụ thuộc chung. Nếu một trong các thành phần này là bắt buộc và không có đường dự phòng đủ độc lập, khả năng sẵn sàng của dịch vụ vẫn bị giới hạn bởi thành phần đó.

Phân tán bản sao qua nhiều máy chủ hoặc zone làm giảm một số rủi ro, nhưng không tự chứng minh các failure domain độc lập. Cần tìm các tài nguyên chung ở cả đường phục vụ request lẫn đường khởi động, chuyển đổi, giám sát và khôi phục.

## 3. Các kiểu phụ thuộc làm mất tính độc lập

### 3.1. Phụ thuộc vật lý và hạ tầng

Các bản sao có thể cùng chịu ảnh hưởng bởi:

- Nguồn điện, UPS, máy phát hoặc hệ thống làm mát của cùng một phòng máy.
- Cùng rack, switch, router, firewall, đường truyền hoặc nhà mạng.
- Cùng storage array, SAN, object storage account hoặc cụm lưu trữ.
- Cùng zone, trung tâm dữ liệu, region hoặc tài khoản hạ tầng.

Ví dụ, hai database node ở hai máy chủ khác nhau nhưng dùng chung storage volume. Nếu volume bị lỗi hoặc mất kết nối, cả hai node có thể không phục vụ được. Hai đường mạng vật lý cũng chưa chắc độc lập nếu cùng đi qua một router hoặc một nhà cung cấp ở đoạn cuối.

### 3.2. Phụ thuộc dịch vụ nền tảng

Các dịch vụ nền tảng thường được dùng chung để đơn giản hóa vận hành:

- DNS, service discovery và load balancer.
- Identity provider, hệ thống cấp token và dịch vụ quản lý quyền.
- Secret manager, KMS, chứng thư và hệ thống quản lý khóa.
- Container registry, artifact repository và hệ thống phân phối cấu hình.
- Orchestrator, control plane, scheduler và hệ thống giám sát.

Một hệ thống có thể tiếp tục chạy khi identity provider tạm thời không sẵn sàng nhờ token còn hiệu lực, nhưng không thể cấp token mới hoặc operator không thể truy cập công cụ khôi phục. Tương tự, ứng dụng đang chạy có thể đã nạp secret vào bộ nhớ, trong khi instance mới không thể khởi động vì secret manager bị lỗi. Do đó, cần kiểm tra riêng đường đang phục vụ và đường phục hồi.

### 3.3. Phụ thuộc phần mềm, cấu hình và quy trình triển khai

Nhiều bản sao có thể chạy cùng một phiên bản, cùng cấu hình hoặc cùng chính sách triển khai. Một lỗi phần mềm, migration dữ liệu không tương thích, cấu hình sai hoặc chứng thư hết hạn có thể tác động đồng thời đến mọi bản sao.

Ví dụ:

- Một bản phát hành mới chứa lỗi khiến tất cả instance crash khi nhận một loại request.
- Một cấu hình timeout được cập nhật đồng loạt khiến mọi instance retry quá nhanh và tạo tải dây chuyền.
- Một migration thay đổi schema khiến bản sao cũ không còn đọc được dữ liệu.
- Một credential dùng chung bị thu hồi hoặc xoay vòng sai làm mọi instance mất quyền truy cập dependency.
- Một lỗi trong automation triển khai cập nhật sai cấu hình lên cả primary và standby.

Rolling deployment, canary, staged rollout và khả năng rollback có thể giảm phạm vi ảnh hưởng, nhưng cần kiểm tra tương thích giữa các phiên bản, trạng thái dữ liệu và đường quay lui.

### 3.4. Phụ thuộc dữ liệu và hành vi đồng bộ

Replication giúp nhiều bản sao có dữ liệu gần giống nhau, nhưng cũng có thể truyền lỗi. Nếu ứng dụng ghi dữ liệu sai, thao tác xóa nhầm hoặc malware sửa dữ liệu được nhân bản, các bản sao có thể cùng chứa trạng thái hỏng. Replication không tự tạo ra một bản sao lịch sử sạch để khôi phục.

Các vấn đề cần đánh giá:

- Replica lag và dữ liệu chưa được truyền đến bản sao dự phòng.
- Write acknowledgement có thực sự bảo đảm dữ liệu đã bền vững ở số bản sao được yêu cầu không?
- Dữ liệu được đồng bộ theo thứ tự nào và có thể đọc dữ liệu cũ sau khi ghi thành công không?
- Lỗi logic, xóa nhầm hoặc mã hóa dữ liệu có được truyền sang replica không?
- Có backup bất biến, point-in-time recovery hoặc bản sao tách khỏi miền lỗi không?
- Khi failover, node cũ có thể quay lại với dữ liệu cũ và ghi đè trạng thái mới không?

### 3.5. Phụ thuộc vận hành và con người

Tính độc lập còn liên quan đến khả năng con người thực hiện phục hồi. Nếu chỉ một tài khoản quản trị có quyền truy cập, một người duy nhất biết runbook hoặc một công cụ điều khiển duy nhất có thể ra lệnh failover, quy trình dự phòng vẫn có thể thất bại khi chính người hoặc công cụ đó không sẵn sàng.

Kiểm tra quyền truy cập khẩn cấp, cơ chế phê duyệt, tài liệu vận hành, người thay thế, thông tin liên hệ, thời gian phản hồi và khả năng thực hiện thao tác trong điều kiện hệ thống chính bị lỗi. Đường khôi phục cần được thử từ một môi trường độc lập với miền lỗi đang được mô phỏng.

## 4. Phân biệt độc lập lỗi và độc lập dữ liệu

Một bản sao có thể độc lập về hạ tầng nhưng không độc lập về dữ liệu. Ví dụ, hai database replica nằm ở hai region có thể chịu được mất một region, nhưng thao tác xóa nhầm được replication sang cả hai. Ngược lại, một backup tách biệt có thể giữ dữ liệu lịch sử sạch nhưng mất nhiều thời gian để restore, nên không giúp giảm thời gian failover ngay lập tức.

| Khía cạnh | Câu hỏi đánh giá | Ví dụ bằng chứng |
|---|---|---|
| Hạ tầng | Một sự cố vật lý có làm tất cả bản sao mất khả năng phục vụ không? | Sơ đồ zone/rack/network/storage, kết quả mất một miền |
| Dịch vụ nền tảng | Các bản sao có cùng phụ thuộc DNS, identity, KMS hoặc control plane không? | Dependency map, thử lỗi dependency, kết quả khởi động instance mới |
| Phần mềm/cấu hình | Một lỗi phát hành hoặc cấu hình có thể lan đến tất cả không? | Lịch sử rollout, canary, kiểm thử rollback, phân tích phiên bản |
| Dữ liệu | Lỗi hoặc thao tác sai có được nhân bản sang mọi bản sao không? | Transaction marker, checksum, backup bất biến, restore và đối soát |
| Vận hành | Có thể khôi phục khi hệ thống điều khiển hoặc người vận hành chính không sẵn sàng không? | Runbook, quyền break-glass, diễn tập độc lập, log thao tác |

Khi lập kết luận, không gộp các khía cạnh này thành một nhãn “các bản sao độc lập”. Có thể kết luận bản sao độc lập trước lỗi instance nhưng vẫn chia sẻ miền lỗi DNS; dữ liệu được nhân bản đồng bộ nhưng backup chưa tách biệt; hoặc failover tự động được nhưng đường quản trị khẩn cấp chưa được kiểm chứng.

## 5. Mô hình xác suất và giới hạn của giả định độc lập

Giả sử mỗi bản sao có xác suất hỏng trong một khoảng quan sát là `q`, các bản sao có cùng xác suất hỏng và sự kiện hỏng của chúng độc lập. Nếu dịch vụ chỉ cần ít nhất một trong `n` bản sao hoạt động, xác suất tất cả bản sao cùng hỏng là:

\[
P(\text{dịch vụ hỏng}) = q^n
\]

Vì vậy, xác suất dịch vụ còn khả năng phục vụ trong mô hình đơn giản là:

\[
A = 1 - q^n
\]

Ví dụ, nếu mỗi bản sao có xác suất hỏng 0,02 trong cửa sổ quan sát và có ba bản sao độc lập, xác suất tất cả cùng hỏng theo mô hình là:

\[
0.02^3 = 0.000008
\]

Kết quả rất nhỏ này thường là lý do người thiết kế muốn có nhiều bản sao. Nhưng phép tính chỉ hợp lệ khi sự kiện hỏng được định nghĩa nhất quán, các bản sao có thể thay thế nhau, còn đủ năng lực tiếp nhận tải và các lỗi thực sự độc lập trong phạm vi đang xét.

Nếu có một nguyên nhân chung với xác suất `c` làm tất cả bản sao cùng mất khả năng phục vụ, một mô hình minh họa đơn giản có thể viết:

\[
P(\text{dịch vụ hỏng}) = c + (1-c)q^n
\]

Trong mô hình này, `c` đại diện cho xác suất xảy ra lỗi chung; khi không có lỗi chung, phần còn lại được giả định độc lập. Nếu `q = 0.02`, `n = 3`, nhưng `c = 0.005`, xác suất dịch vụ hỏng xấp xỉ 0,005008, lớn hơn nhiều so với 0,000008 khi chỉ xét lỗi độc lập. Ví dụ cho thấy một rủi ro chung nhỏ cũng có thể chi phối độ tin cậy của hệ thống nhiều bản sao.

Đây chỉ là mô hình giản lược để minh họa ảnh hưởng của lỗi chung, không phải phương pháp ước lượng đầy đủ cho mọi kiến trúc. Thực tế có thể có nhiều nhóm lỗi tương quan, xác suất thay đổi theo tải và thời gian, hoặc xác suất lỗi của các bản sao không giống nhau. Không nên đưa các giá trị giả định vào cam kết SLO nếu chưa có dữ liệu và mô hình phù hợp.

### 5.1. Khi cần quorum hoặc nhiều bản sao cùng tham gia

Không phải hệ thống nào cũng hoạt động chỉ cần một bản sao. Một số hệ thống yêu cầu quorum, chẳng hạn ít nhất `k` trong `n` node phải hoạt động để bầu leader hoặc xác nhận ghi. Nếu các node độc lập và có cùng xác suất hoạt động `p`, xác suất có đủ quorum theo mô hình nhị thức là:

\[
P(\text{đủ quorum}) = \sum_{i=k}^{n} \binom{n}{i} p^i (1-p)^{n-i}
\]

Ví dụ, cụm 3 node cần ít nhất 2 node hoạt động. Công thức có thể ước lượng xác suất đủ quorum nếu xác suất hoạt động của từng node giống nhau và độc lập. Tuy nhiên, một lỗi mạng phân vùng có thể khiến các node không nhìn thấy nhau dù tất cả vẫn chạy. Khi đó, “node còn sống” không đồng nghĩa “quorum có thể giao tiếp và quyết định an toàn”.

Vì vậy, khi kiểm thử quorum, cần gây lỗi cả node và kết nối giữa các node, quan sát leader election, fencing, split-brain, quyền ghi và khả năng phục hồi sau khi mạng trở lại. Cần xác định rõ hệ thống ưu tiên consistency hay availability trong từng tình huống phân vùng.

## 6. Cách kiểm tra giả định độc lập từ kiến trúc

Trước khi gây lỗi, hãy lập bản đồ những yếu tố có thể làm các bản sao cùng chịu tác động. Không chỉ kiểm tra vị trí máy chủ; cần xem cả các dịch vụ, cấu hình và quy trình mà bản sao dựa vào.

### 6.1. Xác định failure domain

Ghi nhận bản sao nằm ở đâu và những tài nguyên nào có thể tác động đến nhiều bản sao cùng lúc:

- Process/container, máy chủ, rack, zone, region và nhà cung cấp.
- Nguồn điện, mạng, DNS, gateway, load balancer và storage.
- Database, broker, cache, identity provider, KMS và secret manager.
- Control plane, orchestrator, registry, cấu hình và hệ thống triển khai.
- Tài khoản quản trị, quyền truy cập, runbook và công cụ phục hồi.

Với từng failure domain, xác định sự cố đại diện và những bản sao bị ảnh hưởng. Nếu sơ đồ không cho biết tuyến mạng, storage hoặc dependency quản trị nằm ở đâu, ghi nhận đó là khoảng trống thông tin cần xác minh với owner.

### 6.2. Kiểm tra đường phục vụ và đường điều khiển

Đường phục vụ (*data plane*) xử lý request và dữ liệu của người dùng. Đường điều khiển (*control plane*) triển khai, cấu hình, giám sát hoặc điều phối các thành phần. Một hệ thống có thể tiếp tục phục vụ khi control plane ngừng trong một khoảng thời gian, nhưng không thể tạo replica mới, thay đổi định tuyến hoặc thực hiện một số thao tác failover.

Kiểm tra:

- Bản sao đang hoạt động có tiếp tục xử lý request khi control plane không sẵn sàng không?
- Cơ chế failover tự động nằm ở data plane hay cần control plane?
- Có thể truy cập monitoring và log khi hệ thống chính hoặc mạng quản trị bị lỗi không?
- Có thể cấp phát hoặc khôi phục instance trong một miền lỗi khác không?
- Secret, khóa mã hóa, image và cấu hình cần thiết có sẵn ngoài miền lỗi không?

### 6.3. Kiểm tra khả năng tiếp nhận tải

Một replica có thể còn sống nhưng không đủ capacity để tiếp nhận toàn bộ tải khi các replica khác hỏng. Khi đánh giá độc lập, cần kiểm tra CPU, RAM, connection pool, throughput, IOPS, network, quota và giới hạn của dependency dùng chung.

Nếu ba bản sao mỗi bản xử lý một phần ba tải, một bản còn lại có thể không chịu được toàn bộ lưu lượng khi hai bản khác ngừng. Hãy xác định tải cần duy trì trong từng kịch bản, bao gồm tải nền, retry và backlog phát sinh khi chuyển đổi. Kiểm tra cả tình huống tải tăng sau failover vì người dùng thử lại request hoặc hàng đợi được phát lại.

### 6.4. Kiểm tra sự tương thích và khả năng rollback

Các bản sao có thể chạy nhiều phiên bản trong rolling deployment. Kiểm tra schema, message format, API contract, cache key, session và cấu hình có tương thích trong giai đoạn chuyển tiếp không. Nếu một bản phát hành gây lỗi, cần xác minh rollback không làm mất dữ liệu hoặc khiến phiên bản cũ không đọc được trạng thái đã được phiên bản mới ghi.

## 7. Thiết kế kiểm thử để phát hiện lỗi tương quan

Kiểm thử nên bắt đầu bằng một giả thuyết có thể bác bỏ. Ví dụ: “Khi mất một zone, các replica ở zone còn lại vẫn xử lý luồng tạo đơn trong SLO, không mất giao dịch đã xác nhận và không cần truy cập control plane của zone bị mất.”

Với mỗi kịch bản, ghi rõ:

1. Giả định độc lập đang được kiểm tra.
2. Thành phần hoặc failure domain được tác động.
3. Luồng nghiệp vụ và SLI/SLO cần bảo vệ.
4. Phản ứng mong đợi của bản sao còn lại.
5. Metric, log, trace và dữ liệu đối chiếu cần thu thập.
6. Điều kiện dừng, giới hạn tác động và cách hoàn tác.
7. Tiêu chí phục hồi, bao gồm RTO/RPO nếu kịch bản có khôi phục.

### 7.1. Kiểm thử lỗi riêng lẻ

Lần lượt dừng một instance, máy chủ hoặc node để xác minh bản sao khác nhận tải. Đo thời gian phát hiện, chuyển traffic, error rate, latency, số request bị từ chối và trạng thái dữ liệu. Nếu một bản sao hỏng mà các bản sao khác vẫn phục vụ, điều đó hỗ trợ giả thuyết độc lập ở cấp thành phần đã thử.

Không nên kết luận độc lập toàn diện từ một thử nghiệm này. Nó chưa kiểm tra lỗi rack, zone, DNS, KMS, cấu hình chung hoặc dữ liệu hỏng được nhân bản.

### 7.2. Kiểm thử lỗi miền hạ tầng

Thử nghiệm mất kết nối mạng, mất một zone hoặc làm một storage endpoint không sẵn sàng trong môi trường phù hợp. Xác minh bản sao ngoài miền lỗi có thể giao tiếp với người dùng và các dependency cần thiết. Đo tác động đến request, replication lag, thời gian chuyển đổi, quorum và dữ liệu.

Nếu các bản sao ở nhiều zone cùng mất khả năng phục vụ, tìm nguyên nhân chung như DNS, tuyến mạng, identity hoặc load balancer. Một bài thử cần ghi nhận rõ ranh giới của lỗi được mô phỏng để tránh suy diễn sang sự cố region hoặc provider.

### 7.3. Kiểm thử lỗi chung ở phần mềm và cấu hình

Kiểm tra tác động của bản phát hành, cấu hình, certificate hoặc credential chung. Dùng canary/staged rollout để xác minh lỗi có được giới hạn ở một nhóm bản sao không. Thử rollback và xác minh dữ liệu tương thích. Với cấu hình được phân phối tập trung, kiểm tra khả năng dừng rollout, khôi phục phiên bản trước và tránh tự động áp dụng lại cấu hình lỗi.

### 7.4. Kiểm thử dữ liệu và replication

Ghi các transaction marker có mã định danh duy nhất và lưu danh sách kỳ vọng ở nguồn đối chiếu độc lập. Sau khi gây lỗi hoặc failover, so sánh bản ghi đã xác nhận, bản ghi đang xử lý và trạng thái message. Tìm dữ liệu mất, trùng, sai thứ tự, stale read và trạng thái nửa hoàn tất giữa các dịch vụ.

Thử riêng lỗi logic hoặc thao tác xóa nhầm trong môi trường kiểm thử để xác minh backup và point-in-time recovery có thể khôi phục trạng thái trước lỗi. Không dùng replication làm bằng chứng duy nhất cho khả năng phục hồi dữ liệu.

### 7.5. Kiểm thử đồng thời có kiểm soát

Sau khi hiểu phản ứng với từng lỗi đơn lẻ, có thể kết hợp các lỗi có cơ sở rủi ro, ví dụ mất một zone trong khi DNS resolver chậm, hoặc database failover trong lúc broker backlog tăng. Mục tiêu là kiểm tra các giả định có thể tương tác, không phải tạo thật nhiều lỗi cùng lúc.

Trước khi chạy, xác định rõ điều kiện dừng và phương án khôi phục. Ghi lại lỗi nào được kích hoạt trước, lỗi nào phát sinh sau, và quan hệ nhân quả có thể xác minh. Nếu không phân biệt được thứ tự hoặc phạm vi tác động, kết quả sẽ khó dùng để xác định nguyên nhân.

## 8. Ma trận kịch bản và bằng chứng

| Giả định cần kiểm tra | Kịch bản | Bằng chứng chính |
|---|---|---|
| Replica ứng dụng độc lập ở cấp instance | Dừng một instance | Load balancer chuyển traffic, SLI, latency, error rate, request hoàn tất |
| Replica độc lập ở cấp máy chủ/rack | Làm mất một máy chủ hoặc miền rack trong môi trường thử | Vị trí bản sao, trạng thái còn lại, tác động tới luồng nghiệp vụ |
| Replica độc lập ở cấp zone | Mô phỏng mất kết nối hoặc mất một zone | Traffic shift, dependency reachability, capacity, quorum, RTO |
| DNS không phải phụ thuộc chung không có dự phòng | Làm resolver chậm hoặc không phản hồi | DNS latency/error, cache/TTL, resolver dự phòng và lỗi kết nối |
| Identity/KMS không chặn đường phục hồi | Làm dịch vụ nền tảng không sẵn sàng theo kịch bản | Token/secret/key access, khả năng khởi động instance và restore backup |
| Lỗi cấu hình không lan đến mọi replica | Triển khai cấu hình lỗi có kiểm soát trên nhóm canary | Phạm vi rollout, khả năng dừng, rollback, SLI của nhóm còn lại |
| Replication không che giấu mất dữ liệu | Gây failover khi có giao dịch đang ghi | Transaction marker, commit acknowledgement, replica lag, missing/duplicate record |
| Backup độc lập với lỗi dữ liệu được nhân bản | Tạo lỗi logic hoặc xóa dữ liệu trong môi trường thử, sau đó restore | Bản backup sạch, điểm phục hồi, checksum, đối soát và RPO thực tế |
| Replica còn lại đủ capacity | Dừng một hoặc nhiều replica và tăng tải trong giới hạn | CPU, memory, pool, throughput, latency, queue depth, rejection |
| Quorum duy trì an toàn khi phân vùng mạng | Chia cắt kết nối giữa nhóm node theo kịch bản | Leader election, quorum, fencing, split-brain và quyền ghi |

## 9. Chỉ số và tín hiệu quan sát

Đánh giá độc lập cần kết hợp chỉ số ở cấp dịch vụ, bản sao, miền lỗi và dữ liệu.

| Nhóm | Metric hoặc bằng chứng | Ý nghĩa |
|---|---|---|
| SLI dịch vụ | Request success, error rate, latency p95/p99, availability | Người dùng có còn hoàn thành chức năng quan trọng không? |
| Tình trạng replica | Health, restart, CPU, memory, connection pool, readiness | Bản sao còn lại có thực sự sẵn sàng nhận tải không? |
| Phụ thuộc chung | DNS error, dependency timeout, KMS/identity failure, network loss | Nhiều replica có đang bị tác động bởi cùng một dependency không? |
| Replication | Replica lag, commit latency, quorum, log position | Dữ liệu có được chuyển và xác nhận đúng mức cam kết không? |
| Tính toàn vẹn | Missing/duplicate record, checksum, transaction marker, stale read | Dữ liệu sau failover có đầy đủ và nhất quán không? |
| Tài nguyên | CPU, RAM, IOPS, bandwidth, quota, queue depth | Bản sao còn lại có đủ capacity khi tải chuyển sang không? |
| Phục hồi | Detection time, failover time, RTO/RPO, restore result | Hệ thống có quay lại trạng thái đáp ứng yêu cầu không? |

Metric cần được phân rã theo instance, zone, region, tenant và dependency khi phù hợp. Chỉ nhìn trung bình toàn cụm có thể che mất việc một zone đã lỗi hoặc một tenant bị ảnh hưởng. Kết hợp metric với log và trace để liên kết request lỗi với dependency hoặc bản sao cụ thể.

## 10. Ví dụ: đánh giá ba replica cho dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng có ba application replica ở ba zone. Mỗi replica dùng cùng database cluster, DNS resolver, identity provider và KMS. Database có primary và hai replica dữ liệu; backup được lưu ở object storage. Chủ sở hữu dịch vụ yêu cầu luồng tạo đơn duy trì SLO đã định khi mất một zone và phục hồi dữ liệu trong giới hạn RPO/RTO của nghiệp vụ.

Nhóm không kết luận ba application replica độc lập chỉ vì chúng nằm ở ba zone. Họ lập dependency map và phát hiện:

- Các zone có tuyến mạng riêng ở phần lớn đường đi nhưng cùng sử dụng một DNS resolver được triển khai trong zone 1.
- Database có node ở nhiều zone, nhưng quyền promote phụ thuộc một control plane và một cơ chế quorum.
- KMS có một endpoint truy cập chung; instance đang chạy có thể dùng key đã nạp, nhưng instance mới và thao tác restore cần truy cập KMS.
- Backup ở object storage tách khỏi database, nhưng việc giải mã backup vẫn phụ thuộc KMS.

Nhóm thiết kế các bài thử theo thứ tự:

**Bài A — mất một application replica:** dừng replica ở zone 1. Hai replica còn lại phải nhận tải, request success và latency phải nằm trong SLO. Đối chiếu transaction marker để xác minh không có giao dịch bị mất hoặc tạo trùng do retry.

**Bài B — mất DNS resolver chung:** làm resolver không phản hồi trong môi trường thử. Quan sát cache và TTL, kiểm tra các replica ở zone khác có thể dùng resolver thay thế hay không. Nếu cả ba cùng mất khả năng tìm dependency sau khi cache hết hạn, giả định độc lập giữa các zone chưa được chứng minh.

**Bài C — database failover:** làm primary mất kết nối và quan sát quorum, promote, fencing và quyền ghi. Kiểm tra node cũ không thể tiếp tục nhận ghi khi node mới đã được promote. So sánh giao dịch đã xác nhận trước và trong chuyển đổi, đo replica lag, RTO và RPO.

**Bài D — KMS không sẵn sàng:** xác minh dịch vụ đang chạy, khởi động một replica mới và restore backup trong từng điều kiện. Nếu ứng dụng hiện tại tiếp tục chạy nhưng không thể khởi động replica hoặc giải mã backup, đây là một phụ thuộc chung của đường phục hồi cần có phương án xử lý.

**Bài E — lỗi cấu hình được phát hành:** triển khai cấu hình thử nghiệm sai lên một nhóm canary. Xác minh rollout dừng trước khi ảnh hưởng đến các zone còn lại, rollback hoạt động và dữ liệu vẫn tương thích giữa các phiên bản.

Sau các bài thử, báo cáo theo từng loại độc lập: độc lập instance đã đạt trong tình huống A; DNS, KMS, control plane và quy trình rollout còn các rủi ro cần xử lý theo kết quả B, C, D và E. Nếu chưa có bằng chứng về lỗi zone hoặc lỗi region, không mở rộng kết luận rằng kiến trúc đã chịu được mọi sự cố vùng.

## 11. Quy trình đánh giá giả định độc lập

1. **Xác định yêu cầu dịch vụ:** chọn luồng nghiệp vụ, SLI/SLO, mức suy giảm được chấp nhận và mục tiêu RTO/RPO nếu có.
2. **Liệt kê các bản sao:** ghi số lượng, vai trò, vị trí, phiên bản, dữ liệu và cách bản sao nhận tải.
3. **Lập bản đồ phụ thuộc:** theo dõi hạ tầng, mạng, storage, DNS, identity, KMS, control plane, cấu hình và quy trình vận hành.
4. **Phân nhóm failure domain:** xác định thành phần nào có thể cùng bị tác động bởi một sự kiện vật lý, logic hoặc vận hành.
5. **Nêu giả định độc lập:** mô tả cụ thể bản sao được cho là độc lập trước loại lỗi nào và điều kiện nào chưa được chứng minh.
6. **Thiết kế kịch bản:** chọn lỗi đơn lẻ trước, sau đó chọn lỗi tương quan có cơ sở; xác định baseline, metric, dữ liệu đối chiếu và điều kiện dừng.
7. **Thực thi có kiểm soát:** ghi lại thời gian, cấu hình, tải, phạm vi lỗi và hành vi của các replica còn lại.
8. **Đối soát và khôi phục:** xác minh request, dữ liệu, failover/failback, RTO/RPO và trạng thái ổn định sau thử nghiệm.
9. **Kết luận theo phạm vi:** ghi giả định nào được hỗ trợ, giả định nào bị bác bỏ, bằng chứng còn thiếu và hành động khắc phục có owner.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn luồng nghiệp vụ và SLI/SLO] --> B[Liệt kê replica và dependency]
    B --> C[Phân nhóm failure domain]
    C --> D[Nêu giả định độc lập cần kiểm chứng]
    D --> E[Thiết kế lỗi đơn lẻ và lỗi tương quan]
    E --> F[Fault injection và đo hành vi]
    F --> G[Đối soát dữ liệu, failover và phục hồi]
    G --> H[Kết luận theo phạm vi và theo dõi khắc phục]
```

## 12. Những sai lầm thường gặp

- **Đồng nhất nhiều bản sao với tính độc lập:** nhiều instance có thể cùng chia sẻ một miền lỗi hoặc dependency bắt buộc.
- **Chỉ kiểm tra lỗi từng máy:** lỗi chung ở DNS, mạng, identity, KMS, cấu hình hoặc control plane có thể tác động đồng thời.
- **Coi nhiều zone là độc lập tuyệt đối:** cần kiểm tra tuyến mạng, dịch vụ nền tảng, tài khoản, nhà cung cấp và vận hành chung.
- **Coi replication là backup:** lỗi logic và thao tác xóa nhầm có thể được nhân bản; cần bản sao lịch sử tách biệt và kiểm thử restore.
- **Bỏ qua capacity của replica dự phòng:** bản sao còn sống nhưng quá tải vẫn không bảo vệ được SLO.
- **Không kiểm tra quorum và split-brain:** các node còn chạy không bảo đảm có thể giao tiếp hoặc có đúng một node được quyền ghi.
- **Chỉ nhìn health check:** health check xanh không chứng minh giao dịch hoàn tất đúng hoặc dữ liệu nhất quán.
- **Gộp kết quả nhiều loại lỗi:** một bài thử mất instance không chứng minh khả năng chịu lỗi zone, lỗi dữ liệu hoặc lỗi control plane.
- **Kết luận quá rộng từ một lần diễn tập:** kết quả chỉ có giá trị trong điều kiện, cấu hình, tải, thời lượng và failure domain đã thử.

## 13. Tiêu chí hoàn tất và báo cáo

Một đợt đánh giá giả định độc lập chỉ nên kết thúc khi:

1. Danh sách replica, vai trò và failure domain được ghi rõ.
2. Dependency chung của đường phục vụ, đường điều khiển và đường khôi phục được nhận diện.
3. Các giả định độc lập được mô tả theo loại lỗi và phạm vi cụ thể.
4. Kịch bản lỗi đơn lẻ và lỗi tương quan phù hợp đã được chạy có kiểm soát.
5. SLI/SLO, capacity, failover, quorum và tính nhất quán dữ liệu được xác minh bằng bằng chứng.
6. RTO/RPO được đo nếu nằm trong phạm vi; backup/restore được kiểm tra riêng với replication.
7. Các giới hạn, rủi ro còn lại, bằng chứng thiếu và hành động khắc phục có owner được ghi lại.

Trong báo cáo, tránh viết chung chung “ba replica độc lập”. Hãy mô tả cụ thể, chẳng hạn: “Ba application replica được đặt ở ba zone và thử nghiệm mất một instance cho thấy hai replica còn lại tiếp tục đáp ứng SLO. Tuy nhiên, cả ba vẫn phụ thuộc DNS resolver và KMS dùng chung; các tình huống lỗi chung này chưa đạt hoặc chưa được kiểm chứng. Khả năng khôi phục backup khi KMS không sẵn sàng cần một bài thử riêng.” Cách diễn giải này giúp người đọc hiểu bằng chứng hiện có và giới hạn của kết luận.

Đánh giá tính độc lập là quá trình kiểm chứng mối quan hệ giữa các bản sao, không phải đếm số lượng triển khai. Khi lần theo dependency, phân tích failure domain, xem xét lỗi tương quan và kiểm thử cả đường phục vụ lẫn đường khôi phục, nhóm có thể xác định kiến trúc dự phòng bảo vệ được loại sự cố nào, còn phụ thuộc chung nào và cần bổ sung bằng chứng gì để tin cậy vào mục tiêu SLI/SLO, RTO/RPO.
