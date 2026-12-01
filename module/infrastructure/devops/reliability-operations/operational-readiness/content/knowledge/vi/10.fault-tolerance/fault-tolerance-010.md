# Đánh giá trường hợp cơ chế dự phòng cũng thất bại

Một dịch vụ có thể có nhiều replica, database standby, vùng triển khai dự phòng, bản sao lưu và tuyến mạng thay thế nhưng vẫn không khôi phục được khi sự cố xảy ra. Cơ chế dự phòng có thể không hoạt động đúng lúc cần, không đủ năng lực tiếp nhận tải, dùng chung nguyên nhân lỗi với hệ thống chính hoặc phụ thuộc vào một thành phần khác cũng đang hỏng. Vì vậy, Operational Readiness Review (ORR) phải xem xét cả tình huống **cơ chế dự phòng cũng thất bại**.

Rà soát này đi xa hơn câu hỏi “có failover hay chưa?”. Nhóm cần chứng minh đường dự phòng thực sự độc lập ở những failure domain quan trọng, được kiểm tra thường xuyên, có đủ dữ liệu và năng lực, có thể được kích hoạt khi control plane hoặc công cụ quản trị gặp lỗi, và có phương án tiếp theo khi lần chuyển đổi đầu tiên không thành công.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, khả năng chịu lỗi phải gắn với hành trình người dùng, mức độ ảnh hưởng, RTO/RPO, SLI/SLO, owner, runbook và bằng chứng diễn tập. Mục tiêu là hiểu dịch vụ sẽ duy trì chức năng cốt lõi, suy giảm an toàn hoặc phục hồi ra sao khi cả đường chính lẫn một hoặc nhiều lớp bảo vệ bị ảnh hưởng.

## 1. Vì sao phải đánh giá cả cơ chế dự phòng?

Thiết kế chịu lỗi thường dựa trên giả định rằng một thành phần có thể hỏng trong khi thành phần dự phòng vẫn hoạt động. Giả định này chỉ có giá trị khi các lỗi đủ độc lập và hệ thống dự phòng thực sự có thể thay thế vai trò cần thiết.

Ví dụ:

- Hai replica cùng chạy trong một node pool; node pool lỗi thì cả hai cùng mất.
- Primary database và standby database cùng phụ thuộc vào một vùng lưu trữ hoặc một tài khoản cloud bị khóa.
- Bản sao dữ liệu đồng bộ mọi thao tác xóa nhầm hoặc corruption từ primary sang standby.
- DNS failover cần một control plane hoặc credential đang không thể truy cập trong sự cố.
- Backup được mã hóa nhưng khóa giải mã chỉ nằm trong hệ thống identity đã mất khả năng phục vụ.
- Worker dự phòng tồn tại nhưng không có đủ quota, connection hoặc quyền để xử lý tải.
- Runbook yêu cầu truy cập VPN, bastion hoặc secret manager đang bị lỗi cùng với hệ thống chính.

Một cơ chế dự phòng không được kiểm chứng có thể chỉ là một giả định trong sơ đồ kiến trúc. Nó cũng có thể tạo thêm độ phức tạp và điểm lỗi mà không cải thiện khả năng phục hồi thực tế.

### Câu hỏi cốt lõi

Với mỗi hành trình trọng yếu, hãy hỏi:

1. Thành phần hoặc đường đi chính có thể thất bại theo những cách nào?
2. Cơ chế dự phòng nào được kỳ vọng tiếp quản?
3. Cơ chế dự phòng có phụ thuộc vào cùng dữ liệu, mạng, danh tính, cấu hình, control plane hoặc nhân sự không?
4. Điều gì xảy ra nếu cơ chế dự phòng không sẵn sàng, kích hoạt sai hoặc cũng thất bại giữa chừng?
5. Hệ thống còn lựa chọn nào: một lớp dự phòng tiếp theo, degraded mode, thao tác thủ công hay dừng an toàn?
6. Ai phát hiện, ai quyết định chuyển đổi và ai có quyền thực hiện?
7. Bằng chứng gần nhất nào chứng minh toàn bộ đường phục hồi hoạt động?

## 2. Phân biệt dự phòng, failover, fallback và degraded mode

Các thuật ngữ này có quan hệ nhưng không đồng nghĩa:

- **Redundancy (dự phòng):** có thêm thành phần hoặc đường đi để giảm phụ thuộc vào một điểm duy nhất.
- **Failover:** chuyển vai trò hoặc lưu lượng từ thành phần chính sang thành phần thay thế khi điều kiện được đáp ứng.
- **Fallback:** cách xử lý thay thế khi thao tác hoặc phụ thuộc chính không thể hoàn tất. Fallback có thể là nguồn dữ liệu khác, queue, cache, chế độ đọc, quy trình thủ công hoặc phản hồi có kiểm soát.
- **Degraded mode:** hệ thống tiếp tục cung cấp một tập chức năng giới hạn để bảo vệ hành trình quan trọng khi không thể duy trì đầy đủ dịch vụ.
- **Recovery:** đưa dữ liệu, thành phần và dịch vụ trở lại trạng thái hoạt động đúng sau sự cố, bao gồm kiểm chứng tính toàn vẹn.

Một dịch vụ có hai replica là có redundancy. Khi một replica lỗi và load balancer gửi request đến replica còn lại, đó là một dạng failover tự động. Nếu cả hai replica đều không thể truy cập database, một cache chỉ đọc có thể là fallback cho một số truy vấn. Nếu giao dịch mới không thể xử lý an toàn, dịch vụ có thể chuyển sang degraded mode và tạm dừng chức năng ghi.

Không nên coi fallback là thành phần thay thế tương đương trong mọi tình huống. Một cache có thể hỗ trợ đọc thông tin tham khảo nhưng không thể thay thế nguồn dữ liệu có thẩm quyền cho thanh toán. Một quy trình thủ công có thể xử lý số lượng nhỏ giao dịch nhưng không thể duy trì throughput production trong nhiều giờ.

## 3. Lập bản đồ đường chính và đường dự phòng

Với mỗi hành trình trọng yếu, vẽ riêng:

- Đường xử lý bình thường.
- Đường failover tự động.
- Đường fallback hoặc degraded mode.
- Đường phục hồi dữ liệu và đưa dịch vụ trở lại.
- Các thành phần dùng chung giữa những đường này.

Ví dụ:

~~~mermaid
flowchart TD
    U["Người dùng"] --> LB["Load balancer"]
    LB --> P["Primary service"]
    P --> DBP["Primary database"]
    P -. "Primary lỗi" .-> F["Failover controller"]
    F --> S["Standby service"]
    S --> DBS["Standby database"]
    S -. "Standby không phục vụ được" .-> D["Degraded mode"]
    D --> R["Read-only / tiếp nhận có giới hạn"]
    DBP -. "Replication / backup" .-> DBS
    O["On-call / incident commander"] --> F
    O --> D
    K["Control plane / identity / network"] -. "Phụ thuộc chung" .-> F
    K -. "Phụ thuộc chung" .-> S
~~~

Sơ đồ phải thể hiện các phụ thuộc chung, không chỉ các mũi tên giữa primary và standby. Ví dụ, cả hai database có thể dùng cùng key management service, cùng private DNS, cùng network gateway hoặc cùng tài khoản quản trị.

### Bản đồ failure domain

Một failure domain là phạm vi mà một lỗi có thể ảnh hưởng đến nhiều thành phần cùng lúc. Các chiều cần kiểm tra gồm:

| Failure domain | Ví dụ lỗi chung | Câu hỏi về tính độc lập |
|---|---|---|
| Process/container | Runtime bug, memory exhaustion, image lỗi | Các replica có cùng binary hoặc cấu hình lỗi không? |
| Node/host | Kernel, hypervisor, disk hoặc NIC lỗi | Replica có được phân tán qua node độc lập không? |
| Rack/zone | Mất điện, mạng hoặc storage trong zone | Primary và standby có nằm khác zone không? |
| Region | Mất vùng, lỗi dịch vụ nền tảng hoặc kết nối liên vùng | Vùng dự phòng có độc lập đủ và có thể nhận tải không? |
| Network/DNS | Routing, firewall, resolver hoặc gateway lỗi | Đường chính và dự phòng có dùng cùng điểm mạng không? |
| Identity/secrets | IAM, token issuer, KMS hoặc secret manager lỗi | Workload và operator có thể xác thực trong tình huống đó không? |
| Data/control plane | Control plane, API quản trị hoặc datastore dùng chung lỗi | Data plane còn hoạt động và có thể điều khiển thủ công không? |
| Software/configuration | Bug, migration, policy hoặc rollout sai | Phiên bản dự phòng có cùng lỗi hoặc nhận cùng cấu hình không? |
| People/process | Thiếu người trực, quyền phê duyệt hoặc runbook sai | Có người thay thế và đường escalation không? |
| Provider/account | Khóa tài khoản, quota, billing hoặc sự cố nhà cung cấp | Có phụ thuộc chung ở cấp tổ chức hoặc tài khoản không? |

Tính độc lập không chỉ là khác máy hoặc khác vùng. Nếu cả hai vùng dùng cùng một danh tính có thể bị thu hồi, cùng một pipeline triển khai cấu hình sai hoặc cùng một nhà cung cấp DNS, lỗi ở các lớp đó vẫn có thể làm hỏng cả hai đường.

## 4. Nhận diện lỗi tương quan và lỗi nguyên nhân chung

**Correlated failure** xảy ra khi các thành phần được kỳ vọng độc lập lại thất bại cùng lúc hoặc lỗi của một thành phần làm tăng xác suất lỗi của thành phần kia. **Common-cause failure** là trường hợp nhiều thành phần bị ảnh hưởng bởi cùng một nguyên nhân gốc.

Các nguyên nhân thường gặp:

- Cùng triển khai một phiên bản có lỗi vào primary và standby.
- Cùng nhận một cấu hình, certificate hoặc policy sai.
- Cùng phụ thuộc một DNS provider, identity provider, KMS hoặc network gateway.
- Cùng dùng một storage backend, quota, tài khoản cloud hoặc control plane.
- Replication truyền corruption, thao tác xóa hoặc dữ liệu sai sang bản sao.
- Một sự cố làm tăng tải lên đường dự phòng đến mức đường đó cũng quá tải.
- Retry từ primary làm tăng tải lên dependency và fallback cùng lúc.
- Một lỗi bảo mật hoặc credential compromise ảnh hưởng cả hai vùng.

### Minh họa về giả định độc lập

Nếu hai hệ thống đều có xác suất không sẵn sàng là q và lỗi của chúng thực sự độc lập, xác suất cả hai cùng không sẵn sàng có thể xấp xỉ q × q = q². Nhưng nếu chúng cùng phụ thuộc một dịch vụ identity hoặc một cấu hình sai, xác suất lỗi chung không còn được mô tả bằng phép nhân đơn giản đó.

Vì vậy, không nên dùng số replica hoặc số vùng làm bằng chứng duy nhất cho availability. Cần phân tích các nguyên nhân chung, xác suất phụ thuộc và bằng chứng thử nghiệm. Với những failure domain không thể tách rời hoàn toàn, ghi rõ giới hạn và cách giảm thiểu.

### Câu hỏi tìm common cause

- Thành phần nào có thể làm primary và standby cùng mất kết nối?
- Ai hoặc hệ thống nào có thể thay đổi đồng thời cấu hình của cả hai?
- Có credential, certificate, key hoặc token nào được dùng chung không?
- Backup và replica có nằm trong cùng tài khoản, vùng hoặc quyền quản trị không?
- Một đợt tăng tải hoặc retry có thể làm hỏng cả đường chính lẫn đường dự phòng không?
- Một lỗi dữ liệu có thể được replication hoặc restore propagation nhân rộng không?
- Có dependency nào không có phương án thay thế nhưng chưa được thể hiện trong sơ đồ không?

## 5. Phân loại cách cơ chế dự phòng có thể thất bại

Đừng chỉ ghi “standby down”. Cần phân loại chính xác để thiết kế cách phát hiện và xử lý.

| Dạng thất bại | Ví dụ | Tác động |
|---|---|---|
| Không sẵn sàng trước sự cố | Standby chưa khởi động, certificate hết hạn, replica lag quá lớn | Không thể tiếp quản khi primary lỗi |
| Không phát hiện được lỗi chính | Health check vẫn xanh dù nghiệp vụ không hoạt động | Failover không được kích hoạt |
| Kích hoạt quá sớm hoặc sai | Probe chập chờn, network partition bị hiểu nhầm là primary chết | Split-brain hoặc chuyển đổi không cần thiết |
| Không đủ năng lực | Standby nhỏ hơn, quota thấp, pool hoặc worker thiếu | Failover thành công về mặt kỹ thuật nhưng dịch vụ vẫn quá tải |
| Không đủ dữ liệu | Replication lag, backup thiếu log hoặc dữ liệu không nhất quán | Mất giao dịch hoặc không thể tiếp tục nghiệp vụ |
| Không truy cập được dependency | DNS, KMS, identity, secret manager hoặc network path lỗi | Standby chạy nhưng không thể phục vụ |
| Không có quyền điều khiển | Operator không đăng nhập được hoặc role bị thu hồi | Không thể kích hoạt thủ công |
| Không thể xác minh | Dashboard, telemetry hoặc synthetic probe dùng cùng đường lỗi | Không biết failover đã thành công hay chưa |
| Lỗi khi chuyển đổi | Connection cũ, lease hoặc routing chưa được cập nhật | Request đến sai đích hoặc ghi vào primary cũ |
| Lỗi khi quay lại | Failback không đồng bộ dữ liệu hoặc không dừng writer cũ | Mất dữ liệu, split-brain hoặc lỗi lặp lại |

Mỗi dạng cần có điều kiện kích hoạt, tín hiệu phát hiện, tác động, phương án xử lý và owner. Một bài ORR tốt phải nêu rõ cơ chế dự phòng có thể thất bại như thế nào, không chỉ liệt kê tên sản phẩm hoặc công nghệ.

## 6. Phân tích chuỗi sự cố và failure tree

Hãy mô tả một chuỗi lỗi có thể dẫn đến mất chức năng cốt lõi. Có thể dùng fault tree hoặc bảng phân tích kịch bản.

Ví dụ: primary database mất khả năng ghi:

1. Monitoring phát hiện lỗi ghi hoặc latency vượt ngưỡng.
2. Failover controller yêu cầu standby tiếp quản.
3. Standby không thể promote vì replication lag hoặc thiếu quorum.
4. Operator cần can thiệp nhưng identity provider không khả dụng.
5. Runbook yêu cầu truy cập một dashboard chỉ nằm trong vùng lỗi.
6. Không thể xác minh trạng thái cuối cùng của giao dịch.
7. Dịch vụ phải dừng ghi và chuyển sang trạng thái an toàn cho đến khi dữ liệu được đối soát.

Một cách mô hình hóa:

~~~text
Mất khả năng hoàn tất giao dịch
  OR
  +-- Primary không phục vụ
  |     OR
  |     +-- Database/storage failure
  |     +-- Network partition
  |     +-- Software/configuration defect
  |
  +-- Failover không thành công
  |     OR
  |     +-- Standby không khỏe hoặc replication lag
  |     +-- Không đủ quorum / fencing
  |     +-- Identity, DNS, KMS hoặc control plane lỗi
  |     +-- Standby không đủ capacity
  |
  +-- Fallback cũng không đáp ứng
        OR
        +-- Read-only/degraded path lỗi
        +-- Backup không restore được
        +-- Operator không có quyền hoặc runbook không dùng được
~~~

Với mỗi nhánh, ghi:

- Trigger hoặc nguyên nhân.
- Khả năng xảy ra và mức độ ảnh hưởng.
- Cách phát hiện và thời gian phát hiện.
- Cơ chế ngăn chặn hoặc giảm xác suất.
- Phương án thay thế nếu biện pháp đầu tiên thất bại.
- Dữ liệu hoặc chức năng có thể mất.
- Người ra quyết định và bằng chứng kiểm chứng.

Không cần gán xác suất số học khi không có dữ liệu đáng tin cậy. Phân loại định tính có căn cứ và ghi rõ giả định tốt hơn một con số chính xác giả tạo.

## 7. Khi standby hoặc replica cũng không thể tiếp quản

Standby có thể lỗi theo nhiều cách khác nhau:

### Standby không đồng bộ hoặc dữ liệu quá cũ

Replica lag có thể vượt RPO đã thống nhất. Nếu promote ngay, các giao dịch gần nhất có thể mất hoặc dữ liệu không khớp. Cần:

- Theo dõi replication lag và cảnh báo trước ngưỡng RPO.
- Xác định điều kiện promote và quyền chấp nhận mất dữ liệu.
- Ghi nhận watermark hoặc log position cuối cùng được xác nhận.
- Đối soát các giao dịch đang bay hoặc chưa có kết quả rõ ràng.
- Chỉ mở lại thao tác ghi sau khi xác nhận writer duy nhất và dữ liệu nhất quán.

### Standby không đủ năng lực

Standby thường chạy ở cấu hình nhỏ hơn để tiết kiệm chi phí. Khi nhận toàn bộ tải, nó có thể quá tải. Capacity test cần đo tải sau failover, bao gồm cache cold start, connection pool, worker, network và quota.

### Standby không thể được promote

Promotion có thể phụ thuộc quorum, lease, fencing token, control plane hoặc thao tác quản trị. Cần kiểm tra:

- Điều kiện xác định primary cũ đã dừng ghi.
- Cách ngăn hai node cùng nhận quyền writer.
- Hành vi khi network partition làm primary và standby không liên lạc được.
- Cách xử lý khi quorum không đủ.
- Quy trình fencing hoặc cách vô hiệu hóa writer cũ.
- Ai có quyền override và bằng chứng cần có trước khi override.

Không promote standby chỉ vì không liên lạc được với primary. Primary có thể vẫn đang hoạt động ở phía bên kia của network partition. Split-brain có thể tạo ra hai tập dữ liệu khác nhau và làm phục hồi phức tạp hơn nhiều.

## 8. Khi bản sao lưu hoặc quy trình restore cũng thất bại

Replication, backup và restore giải quyết những vấn đề khác nhau:

- Replication giúp duy trì bản sao hoặc tăng khả năng sẵn sàng, nhưng có thể sao chép thao tác xóa nhầm và corruption.
- Backup tạo điểm khôi phục, nhưng backup có thể thiếu dữ liệu, không truy cập được hoặc bị mã hóa bởi khóa không còn sẵn.
- Restore là quy trình khôi phục thực tế; trạng thái backup job thành công không chứng minh dữ liệu có thể dùng được.

### Các cách backup/restore có thể thất bại

- Backup không chạy hoặc bỏ sót một database, bucket, schema hoặc transaction log.
- Backup bị corruption, cắt cụt hoặc không thể giải nén/đọc.
- Backup và encryption key nằm cùng failure domain hoặc cùng quyền quản trị.
- Retention quá ngắn để phát hiện lỗi dữ liệu âm thầm.
- Backup bị xóa hoặc mã hóa bởi cùng tài khoản đã bị xâm nhập.
- Restore cần phiên bản phần mềm hoặc schema không còn tương thích.
- Restore mất nhiều thời gian hơn RTO vì dữ liệu lớn hoặc thiếu tài nguyên.
- Không có đủ network bandwidth, quota hoặc storage để khôi phục.
- Không có quy trình xác minh tính toàn vẹn và đối soát sau restore.

### Bảo vệ backup

- Tách quyền ghi backup, đọc backup và xóa backup.
- Dùng immutability, retention lock hoặc bản sao offline/isolated khi phù hợp.
- Lưu bản sao trong failure domain khác với hệ thống nguồn.
- Bảo vệ encryption key, recovery key và quy trình truy cập khẩn cấp.
- Kiểm tra backup catalog, metadata, log chain và tính đầy đủ.
- Theo dõi tuổi của bản backup hợp lệ gần nhất so với RPO.
- Thực hiện restore test định kỳ vào môi trường cô lập.
- Ghi lại thời gian thực tế, dung lượng, lỗi và bước xác minh dữ liệu.

### Restore test cần kiểm tra cả ứng dụng

Không dừng ở việc database khởi động. Phải xác nhận:

- Ứng dụng tương thích với schema được phục hồi.
- Các bảng, object, index và transaction cần thiết có mặt.
- Ràng buộc và dữ liệu nghiệp vụ quan trọng hợp lệ.
- Tích hợp, credential và certificate có thể sử dụng.
- Các job, queue và consumer không phát lại giao dịch gây tác động trùng.
- Người dùng hoặc hệ thống bên ngoài có thể hoàn thành hành trình kiểm thử.

RPO/RTO cần được đo bằng kết quả phục hồi thực tế. Nếu restore test mất 8 giờ nhưng RTO cam kết là 2 giờ, đây là khoảng trống cần được giải quyết trước khi chấp nhận readiness.

## 9. Khi đường mạng, DNS hoặc routing dự phòng cũng lỗi

Đường dự phòng có thể được đặt ở vùng khác nhưng vẫn dùng chung một số dịch vụ mạng.

Các trường hợp cần xem xét:

- DNS chính và DNS failover cùng phụ thuộc một provider hoặc một tài khoản.
- Resolver nội bộ ở vùng chính không thể phân giải hostname của vùng dự phòng.
- Certificate hoặc private key dùng chung bị hết hạn hoặc bị thu hồi.
- Firewall, route table hoặc network policy sai ở cả hai vùng do cùng một template.
- Global load balancer hoặc control plane không thể cập nhật record khi sự cố xảy ra.
- NAT, gateway hoặc private connectivity dùng chung bị bão hòa.
- Health check đi qua cùng đường mạng lỗi nên không phân biệt được target down với probe path down.

Phương án đánh giá:

1. Lập sơ đồ network path riêng cho primary và fallback.
2. Đánh dấu DNS, resolver, gateway, firewall, certificate và control plane dùng chung.
3. Kiểm tra khả năng truy cập vùng dự phòng từ client, operator và workload.
4. Đo TTL và thời gian chuyển hướng thực tế, kể cả cache ở client và resolver.
5. Xác minh thao tác chuyển hướng có thể thực hiện bằng kênh quản trị độc lập khi control plane chính lỗi.
6. Kiểm tra failback để tránh route chập chờn hoặc chuyển về vùng chưa đồng bộ.

Nếu không thể chuyển vùng tự động vì control plane bị lỗi, cần có quy trình thủ công đã được thử nghiệm, quyền truy cập khẩn cấp và cách xác minh độc lập.

## 10. Khi identity, secret hoặc key management trở thành điểm lỗi chung

Một hệ thống dự phòng có thể đang chạy nhưng không thể xác thực với database, object storage, DNS hoặc nhà cung cấp vì không lấy được credential.

Các tình huống:

- Identity provider hoặc token issuer không sẵn sàng.
- Workload identity federation cấu hình sai cho vùng dự phòng.
- Secret manager bị lỗi hoặc không thể truy cập từ subnet dự phòng.
- Credential hết hạn đúng lúc failover.
- Key management service không thể giải mã backup hoặc volume.
- Quyền break-glass bị thu hồi, hết hạn hoặc chưa được thử.
- Rotation cập nhật primary nhưng bỏ sót standby.

Biện pháp:

- Xác minh danh tính và quyền của workload ở từng vùng, không chỉ primary.
- Kiểm tra secret/certificate expiration và lịch rotation.
- Tách quyền quản trị secret khỏi quyền runtime; audit mọi truy cập khẩn cấp.
- Có quy trình khôi phục quyền và key được bảo vệ độc lập, có kiểm soát.
- Không lưu credential dài hạn dạng plaintext trong runbook hoặc tài liệu.
- Kiểm tra khả năng xác thực từ môi trường DR trong diễn tập.
- Xác định rõ điều gì được cache tạm thời và thời hạn sử dụng tối đa khi identity provider gián đoạn.

Break-glass access phải có người được chỉ định, cách xác minh danh tính, phạm vi quyền, thời hạn, audit và quy trình thu hồi sau sự cố. Nó không nên trở thành tài khoản dùng chung không được giám sát.

## 11. Khi control plane hoặc công cụ điều phối cũng thất bại

Nhiều nền tảng có sự phân biệt giữa data plane (nơi xử lý lưu lượng hoặc dữ liệu) và control plane (nơi cấu hình, quản lý hoặc điều phối). Control plane lỗi không nhất thiết làm data plane dừng ngay, nhưng có thể khiến nhóm không tạo được tài nguyên, thay đổi route, promote replica hoặc cập nhật policy.

Ví dụ:

- Kubernetes API server không truy cập được nhưng pod đang chạy vẫn xử lý request.
- Cloud management API lỗi nên không thể tạo instance mới hoặc thay đổi load balancer.
- Hệ thống orchestration mất kết nối nên không thể kích hoạt workflow phục hồi tự động.
- Monitoring control plane lỗi nên nhóm không thể xem dashboard hoặc tạo alert mới.

Đánh giá:

- Data plane tiếp tục hoạt động bao lâu khi control plane không sẵn sàng?
- Có thể truy cập log, metric và trạng thái từ kênh độc lập không?
- Có thao tác phục hồi nào bắt buộc phải gọi control plane?
- Có thể chuyển sang quy trình thủ công an toàn không?
- Cấu hình hiện tại có được lưu và khôi phục khi control plane trở lại không?
- Có nguy cơ thao tác lặp hoặc drift khi automation chạy lại sau outage không?

Không giả định control plane luôn sẵn sàng trong chính sự cố mà nó cần điều phối. Những thao tác quan trọng cần được diễn tập với điều kiện quản trị bị giới hạn.

## 12. Khi fallback gây cascading failure

Fallback có thể làm giảm lỗi ở một điểm nhưng tạo tải hoặc rủi ro mới ở điểm khác. Đây là nguyên nhân phổ biến khiến sự cố nhỏ lan rộng.

### Cache fallback làm quá tải database

Khi cache không sẵn sàng, mọi request chuyển sang database. Nếu database không đủ capacity, lỗi lan sang toàn bộ API. Cần giới hạn concurrency, request coalescing, stale data có giới hạn, rate limit và degraded mode.

### Retry làm quá tải dependency

Client, gateway và service cùng retry có thể nhân số lần gọi. Khi dependency đã chậm, retry storm làm nó càng khó phục hồi. Dùng retry budget, exponential backoff, jitter, deadline và circuit breaker.

### Failover dồn tải vào vùng dự phòng

Vùng dự phòng có thể chỉ đủ xử lý tải bình thường của chính nó. Khi nhận thêm toàn bộ traffic, CPU, connection, quota hoặc network đều bão hòa. Cần test N-1 hoặc mất vùng theo tải mục tiêu, không chỉ test thao tác chuyển route.

### Circuit breaker chuyển sang fallback nhưng fallback dùng cùng dependency

Nếu primary và fallback cùng gọi một database hoặc provider, circuit breaker không cô lập được failure domain. Xác định dependency graph của cả hai đường.

### Queue hấp thụ quá nhiều công việc

Queue có thể giữ request trong thời gian ngắn nhưng backlog lớn sẽ tiêu thụ storage, tăng tuổi công việc và tạo đợt tải replay sau phục hồi. Cần giới hạn queue, chính sách expiry, ưu tiên và tốc độ drain.

### Điều kiện bảo vệ

- Mỗi fallback có capacity budget và giới hạn đồng thời.
- Có ngưỡng kích hoạt và ngưỡng dừng rõ.
- Không retry vô hạn hoặc replay toàn bộ backlog cùng lúc.
- Có rate limit và backpressure giữa các lớp.
- Có thể tắt fallback khi nó làm tăng phạm vi sự cố.
- Theo dõi metric riêng cho primary và fallback.
- Xác định hành động khi cả hai cùng lỗi.

## 13. Chọn hành vi an toàn khi mọi đường dự phòng đều thất bại

Khi không còn đường phục vụ đầy đủ, hệ thống cần chọn hành vi dựa trên hậu quả nghiệp vụ. Hai cách tiếp cận quan trọng:

- **Fail closed:** từ chối thao tác khi không thể xác minh điều kiện an toàn. Phù hợp với quyền truy cập, giao dịch tài chính hoặc thao tác có thể gây mất dữ liệu.
- **Fail open:** tiếp tục một phần hoạt động khi không thể kiểm tra đầy đủ. Chỉ phù hợp khi rủi ro đã được đánh giá và có giới hạn rõ, ví dụ hiển thị dữ liệu công khai cũ trong thời gian ngắn.

Không có một lựa chọn đúng cho mọi chức năng. Với hệ thống đặt hàng:

| Chức năng | Hành vi suy giảm có thể xem xét | Điều cần bảo vệ |
|---|---|---|
| Tra cứu danh mục | Trả cache cũ trong TTL cho phép | Không hiển thị dữ liệu vượt giới hạn stale |
| Tạo đơn | Tạm từ chối hoặc tiếp nhận vào queue bền vững nếu còn đủ điều kiện | Không tạo đơn mất dấu hoặc trùng |
| Thanh toán | Giữ trạng thái chưa xác định và đối soát trước khi retry | Không thu tiền hai lần |
| Đăng nhập | Từ chối xác thực mới nếu không thể xác minh an toàn | Không cấp quyền không hợp lệ |
| Gợi ý sản phẩm | Tắt chức năng | Giữ tài nguyên cho hành trình cốt lõi |
| Gửi thông báo | Trì hoãn có giới hạn và theo dõi backlog | Không mất sự kiện đã xác nhận |

Một degraded mode cần có điều kiện vào, tập chức năng còn lại, giới hạn thời gian, giới hạn tải, thông báo cho người dùng, owner và điều kiện thoát. Nếu degraded mode chỉ tồn tại trong tài liệu nhưng không có cách bật hoặc kiểm chứng, chưa thể xem đó là phương án sẵn sàng.

## 14. Thiết kế recovery path nhiều lớp

Một kế hoạch phục hồi nên có nhiều lựa chọn theo mức độ nghiêm trọng, không giả định một thao tác failover sẽ luôn thành công.

Ví dụ thứ tự:

1. Khôi phục hoặc loại bỏ instance lỗi trong cùng failure domain.
2. Chuyển sang replica hoặc target khỏe khác trong cùng vùng.
3. Chuyển sang vùng dự phòng nếu dữ liệu, network và capacity cho phép.
4. Chuyển hành trình sang degraded mode hoặc read-only.
5. Khôi phục từ backup hoặc point-in-time recovery nếu dữ liệu chính bị hỏng.
6. Dùng quy trình thủ công có kiểm soát cho một tập thao tác giới hạn.
7. Dừng an toàn và giữ dữ liệu cần đối soát nếu không còn phương án bảo đảm tính đúng đắn.

Thứ tự này chỉ là ví dụ. Có sự cố cần dừng ghi ngay để tránh corruption; có sự cố khác có thể tiếp tục đọc trong khi chuẩn bị restore. Incident commander và service owner cần quyết định dựa trên runbook, blast radius và hậu quả.

### Mỗi lớp recovery phải trả lời

- Điều kiện kích hoạt và tín hiệu xác nhận.
- Người hoặc automation có quyền thực hiện.
- Phụ thuộc cần thiết để thực hiện.
- Thời gian dự kiến và giới hạn RTO/RPO.
- Rủi ro mất dữ liệu hoặc tạo tác động lặp.
- Cách kiểm chứng thành công.
- Cách quay lại trạng thái ổn định hoặc chuyển sang lớp kế tiếp.

Không chạy nhiều cơ chế phục hồi đồng thời nếu chúng có thể ghi vào cùng dữ liệu hoặc thay đổi cùng routing. Cần một người điều phối và trạng thái rõ để tránh thao tác chồng lấn.

## 15. Quyền quyết định và vai trò trong sự cố kép

Khi cả primary và fallback đều lỗi, nhiều nhóm có thể cùng tham gia: service owner, SRE, database, network, security, cloud/platform và nhà cung cấp. Cần xác định trước:

| Vai trò | Trách nhiệm trong tình huống |
|---|---|
| Incident commander | Điều phối, đặt ưu tiên, quyết định chuyển cấp và giữ một nguồn thông tin sự cố |
| Service owner | Xác định hành trình nghiệp vụ, mức suy giảm chấp nhận được và điều kiện mở lại |
| SRE/on-call | Đánh giá trạng thái, thực hiện thao tác theo runbook và theo dõi SLI/SLO |
| Database/data owner | Quyết định promote, restore, đối soát và xác minh tính toàn vẹn dữ liệu |
| Network/platform owner | Xử lý routing, DNS, identity, control plane và năng lực hạ tầng |
| Security owner | Hỗ trợ revoke, break-glass, key recovery và điều tra truy cập |
| Business/operations owner | Quyết định ưu tiên giao dịch, thông báo và quy trình thủ công |
| Vendor/provider contact | Xác nhận trạng thái, quota, hỗ trợ kỹ thuật và thời gian phục hồi bên ngoài |

Runbook phải nêu ai có quyền dừng ghi, promote standby, chuyển vùng, kích hoạt degraded mode, revoke credential và cho phép failback. Với thao tác có rủi ro mất dữ liệu hoặc split-brain, cần cơ chế xác nhận và ghi nhận quyết định theo chính sách của tổ chức.

## 16. Runbook khi primary và cơ chế dự phòng cùng thất bại

Runbook cần hướng dẫn hành động theo thứ tự và có điều kiện dừng. Một cấu trúc tham khảo:

### A. Xác nhận phạm vi

- Xác định hành trình và nhóm người dùng bị ảnh hưởng.
- Phân biệt lỗi primary, lỗi fallback hay lỗi phụ thuộc chung.
- Kiểm tra vùng, phiên bản, route, dữ liệu và thời điểm bắt đầu.
- Chỉ định incident commander và các owner cần tham gia.

### B. Bảo vệ trạng thái và ngăn lỗi lan rộng

- Dừng retry hoặc replay không kiểm soát.
- Chặn writer cũ nếu có nguy cơ split-brain.
- Giới hạn tải vào fallback và dependency còn hoạt động.
- Tạm dừng thao tác không an toàn hoặc chuyển sang degraded mode.
- Bảo toàn log, audit, checkpoint và dữ liệu cần điều tra.

### C. Chọn phương án phục hồi

- Xác minh standby, replication lag, quorum và fencing.
- Nếu standby không an toàn, đánh giá restore hoặc vùng khác.
- Kiểm tra quyền, secret, key, network và capacity trước khi chuyển.
- Nếu không còn phương án tự động, kích hoạt quy trình thủ công hoặc dừng an toàn.

### D. Xác minh trước khi mở lại

- Kiểm tra một writer duy nhất và trạng thái dữ liệu.
- Đối soát giao dịch trong khoảng thời gian sự cố.
- Chạy synthetic journey hoặc kiểm thử nghiệp vụ có kiểm soát.
- Kiểm tra latency, error rate, backlog và dependency.
- Mở lưu lượng theo từng bước, theo dõi dấu hiệu tái phát.

### E. Khôi phục và kết thúc

- Drain backlog theo tốc độ giới hạn.
- Khôi phục các chức năng đã tắt theo thứ tự ưu tiên.
- Xác minh backup, replication và alert đã trở lại bình thường.
- Ghi nhận thời gian, quyết định, dữ liệu mất hoặc sai lệch và hành động tiếp theo.
- Tạo follow-up cho nguyên nhân chung và lỗ hổng trong recovery path.

Runbook cần có lệnh hoặc thao tác phù hợp với môi trường thực tế, quyền truy cập, kết quả mong đợi, cách rollback và người liên hệ. Không đưa secret hoặc token vào tài liệu.

## 17. Quan sát tình trạng của chính cơ chế dự phòng

Không chờ đến khi primary lỗi mới kiểm tra standby. Cần giám sát liên tục tình trạng sẵn sàng của đường dự phòng.

| Thành phần dự phòng | Tín hiệu cần theo dõi | Cảnh báo khi |
|---|---|---|
| Standby database | Replication lag, health, storage, version, promotion readiness | Lag vượt RPO, replication dừng hoặc standby không thể promote |
| Backup | Tuổi backup hợp lệ gần nhất, job result, catalog và integrity check | Không có bản backup phù hợp hoặc backup job thất bại |
| Restore capability | Restore test duration, checksum, validation result | RTO thực tế vượt mục tiêu hoặc dữ liệu không xác minh được |
| DR region | Capacity, quota, dependency reachability, certificate và secret | Không đủ tài nguyên hoặc thiếu dependency cần thiết |
| DNS/routing failover | Probe độc lập, record state, TTL và chuyển hướng | Không cập nhật được route hoặc client không chuyển trong thời gian mục tiêu |
| Identity/secret | Token issuance, policy, secret version, expiry và KMS access | Workload/operator không thể xác thực hoặc credential sắp hết hạn |
| Queue/fallback | Backlog, oldest age, retry, DLQ và drain rate | Fallback tích tụ công việc hoặc không thể xử lý |
| Manual recovery | Access test, runbook review, owner coverage | Quyền khẩn cấp không dùng được hoặc thiếu người chịu trách nhiệm |

Health check của standby cần kiểm tra khả năng tiếp quản, không chỉ kiểm tra process đang chạy. Ví dụ, database standby có thể báo alive nhưng không đủ WAL, không có quyền promote hoặc không thể mở kết nối từ ứng dụng.

### Kiểm tra độc lập

Khi có thể, dùng đường giám sát hoặc synthetic probe độc lập với đường phục vụ chính. Nếu monitoring chỉ truy cập qua cùng DNS, identity hoặc network gateway đang lỗi, nhóm có thể mất khả năng quan sát đúng lúc cần nhất.

Tuy nhiên, không tạo thêm một hệ thống giám sát quá phức tạp mà không có owner. Đường độc lập cần được bảo vệ, kiểm thử và có cảnh báo riêng.

## 18. Kiểm thử cơ chế dự phòng và tình huống thất bại kép

Kiểm thử phải xác minh cả chuyển đổi thành công lẫn hành vi khi chuyển đổi không thành công.

### Các cấp độ kiểm thử

- **Configuration review:** kiểm tra topology, policy, identity, network, replication và quyền.
- **Health validation:** xác nhận standby và dependency có thể tiếp quản ở thời điểm hiện tại.
- **Failover test:** chủ động chuyển vai trò hoặc lưu lượng theo kế hoạch và đo thời gian thực tế.
- **Failback test:** đưa dịch vụ về trạng thái chính sau khi đồng bộ và xác minh dữ liệu.
- **Restore test:** phục hồi từ backup vào môi trường cô lập, xác minh tính toàn vẹn và đo RTO/RPO.
- **Game day:** diễn tập sự cố có người điều phối, các nhóm trực và quyết định theo runbook.
- **Fault injection/chaos experiment:** tạo lỗi có kiểm soát ở một hoặc nhiều failure domain để quan sát phản ứng.
- **Capacity-under-failure test:** đo năng lực khi một replica, zone hoặc region không còn.

### Kịch bản cần có

| Kịch bản | Mục tiêu kiểm chứng |
|---|---|
| Primary lỗi, standby khỏe | Failover hoạt động và đáp ứng RTO/RPO |
| Primary và standby cùng mất network | Hệ thống không tạo split-brain; có degraded hoặc manual path |
| Standby khỏe nhưng lag vượt RPO | Không promote mù quáng; có quyết định và đối soát |
| Standby không đủ capacity | Cảnh báo, giới hạn tải và kế hoạch mở rộng hoạt động |
| Backup job thành công giả nhưng file hỏng | Integrity check và restore test phát hiện lỗi |
| Backup có nhưng KMS/identity không truy cập được | Quy trình key recovery và quyền khẩn cấp hoạt động |
| Control plane không truy cập được | Data plane, quan sát và thao tác thủ công có giới hạn |
| DNS failover không cập nhật | Có phương án xác minh và chuyển hướng độc lập |
| Retry làm quá tải fallback | Retry budget, backpressure và circuit breaker giới hạn được tải |
| Operator không dùng được VPN/bastion chính | Có kênh truy cập khẩn cấp đã kiểm soát |
| Cấu hình sai được triển khai đồng thời hai vùng | Rollback, config validation và change control ngăn lỗi lan rộng |
| Failback khi có giao dịch đang xử lý | Không mất giao dịch, ghi kép hoặc chuyển route chập chờn |

### Quy tắc an toàn cho diễn tập

- Xác định mục tiêu, phạm vi, người điều phối và điều kiện dừng.
- Thực hiện trong môi trường phù hợp hoặc theo kế hoạch production đã phê duyệt.
- Có thể khôi phục trạng thái ban đầu và bảo toàn dữ liệu.
- Không tạo tải hoặc lỗi vượt khỏi giới hạn blast radius đã thống nhất.
- Ghi nhận metric, log, quyết định, thời gian và các bước thủ công.
- Dừng thử nghiệm khi hành trình cốt lõi hoặc dữ liệu thật có nguy cơ bị ảnh hưởng ngoài dự kiến.
- Sau diễn tập, xử lý finding và lặp lại phần kiểm thử thất bại.

Chaos testing không phải mục tiêu tự thân. Một thử nghiệm chỉ có giá trị khi giả thuyết rõ, phạm vi an toàn và kết quả dẫn đến thay đổi hoặc bằng chứng vận hành.

## 19. Ví dụ: dịch vụ đặt hàng khi cả database standby cũng không thể tiếp quản

Giả sử Order API ghi dữ liệu vào PostgreSQL primary và có standby ở vùng khác. Message broker giữ sự kiện thanh toán; ứng dụng có Redis cache để tra cứu thông tin danh mục.

Tình huống:

1. Primary database mất kết nối sau sự cố storage ở vùng chính.
2. Failover controller phát hiện primary không phản hồi và kiểm tra standby.
3. Standby có replication lag vượt RPO do kết nối liên vùng đã gián đoạn trước đó.
4. Network partition khiến không xác định chắc primary cũ đã dừng ghi hay chưa.
5. Operator không thể truy cập control plane quản trị vùng chính.
6. Nếu promote standby ngay, có nguy cơ mất giao dịch gần nhất hoặc tạo split-brain.

Hành động an toàn:

- Tạm dừng thao tác ghi mới hoặc chuyển Order API sang chế độ chỉ đọc theo policy.
- Không tự động promote khi chưa xác minh fencing và trạng thái writer cũ.
- Giữ nguyên queue và checkpoint; không replay thanh toán khi chưa xác định giao dịch nào đã được xử lý.
- Dùng kênh truy cập khẩn cấp để xác minh trạng thái primary và quyền trên standby.
- Đánh giá lựa chọn restore từ backup nếu standby không đáp ứng RPO.
- Khôi phục database trong vùng an toàn, kiểm tra WAL/log và đối soát đơn, thanh toán trong khoảng thời gian có nguy cơ mất.
- Chỉ mở lại ghi khi có một writer duy nhất, dữ liệu được xác minh và capacity đủ.
- Drain queue theo tốc độ giới hạn, theo dõi lỗi và trạng thái nghiệp vụ.

Trong suốt sự cố, cache danh mục có thể tiếp tục phục vụ dữ liệu đọc nếu còn trong giới hạn stale. Gợi ý sản phẩm có thể bị tắt. Thông báo có thể trì hoãn nếu sự kiện được lưu bền vững. Thanh toán không được thử lại tự động chỉ vì database tạm thời không truy cập được; cần đối soát với provider để tránh thu tiền trùng.

Kịch bản này cho thấy mục tiêu readiness không phải luôn duy trì toàn bộ chức năng. Khi không thể bảo đảm tính đúng đắn, hệ thống cần dừng đúng phần nguy hiểm, giữ bằng chứng và có đường phục hồi rõ ràng.

## 20. Đánh giá blast radius và ưu tiên phục hồi

Khi nhiều cơ chế cùng thất bại, không phải mọi chức năng đều có thể phục hồi cùng lúc. Xác định:

- Hành trình nào ảnh hưởng trực tiếp đến an toàn, dữ liệu, tài chính hoặc cam kết quan trọng.
- Thành phần nào dùng chung và có thể gây ảnh hưởng lan rộng.
- Chức năng nào có thể tắt để giải phóng tài nguyên.
- Dữ liệu nào cần bảo toàn trước khi khôi phục.
- Hành động nào có thể đảo ngược và hành động nào không.
- Mốc nào cần thông báo cho người dùng, đối tác hoặc bên liên quan.

Ưu tiên phục hồi cần dựa trên business impact analysis và mục tiêu RTO/RPO. Không mặc định phục hồi theo thứ tự kỹ thuật dễ nhất. Một dashboard có thể phục hồi trước nhưng thanh toán và đối soát mới là chức năng cần được xác minh trước khi nhận giao dịch mới.

## 21. Các quyết định cần ghi rõ trong ORR

ORR cần phân biệt:

- **Đạt:** đường chính và cơ chế dự phòng đã được kiểm chứng theo kịch bản đã thống nhất.
- **Đạt có điều kiện:** còn rủi ro nhưng có degraded mode, biện pháp giảm thiểu, owner và thời hạn được chấp nhận.
- **Chưa đạt:** không có phương án an toàn khi primary và fallback cùng lỗi, hoặc không có bằng chứng phục hồi cho dữ liệu/chức năng trọng yếu.
- **Chấp nhận rủi ro:** người có thẩm quyền hiểu tác động, giới hạn và nghĩa vụ còn lại rồi ghi nhận quyết định.

Không dùng một trạng thái xanh tổng hợp để che giấu blocker. Nếu backup restore chưa được thử hoặc standby không đủ capacity, phải ghi rõ điều kiện và phạm vi ảnh hưởng.

## 22. Hồ sơ và bằng chứng cần có

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Failure-domain map | Primary, standby, region, network, identity, control plane và dependency dùng chung |
| Failure scenario register | Trigger, nguyên nhân chung, tác động, khả năng phát hiện và owner |
| Failover/failback design | Điều kiện kích hoạt, fencing, quorum, routing và điều kiện quay lại |
| Capacity evidence | Tải thực tế khi mất primary hoặc một failure domain |
| Replication evidence | Lag, watermark, RPO và trạng thái standby |
| Backup/restore evidence | Backup integrity, restore test, key access và RTO thực tế |
| Identity/key recovery | Workload identity, break-glass, KMS, secret và certificate recovery |
| Degraded-mode specification | Chức năng còn lại, giới hạn, thời gian và điều kiện thoát |
| Monitoring/alert | Tình trạng standby, backup, lag, quota, route và dependency |
| Runbook | Điều phối, dừng an toàn, promote, restore, đối soát, failback và escalation |
| Test record | Kịch bản, môi trường, thời gian, kết quả, finding và hành động sửa |
| Ownership/RACI | Incident commander, service owner, platform, data, security và provider contact |
| Risk acceptance | Rủi ro còn lại, người chấp nhận, điều kiện và ngày hết hạn |

Mỗi bằng chứng nên có ngày kiểm tra, phiên bản cấu hình, môi trường, người thực hiện, kết quả và liên kết đến nguồn. Một sơ đồ kiến trúc hoặc tài liệu runbook chưa được diễn tập không chứng minh cơ chế dự phòng hoạt động.

## 23. Checklist readiness

| Câu hỏi | Bằng chứng mong đợi |
|---|---|
| Primary và fallback đã được mô tả đầy đủ chưa? | Sơ đồ đường chính, failover, degraded mode và recovery |
| Failure domain dùng chung đã được nhận diện chưa? | Bản đồ zone/region/network/identity/data/control plane |
| Có phân tích correlated/common-cause failure không? | Failure scenario register và giả định độc lập |
| Standby có thực sự sẵn sàng tiếp quản không? | Health, lag, quorum, fencing và capacity test |
| Backup có thể phục hồi khi primary và standby cùng lỗi không? | Backup isolation, key recovery và restore evidence |
| DNS/network/identity/control plane có đường thay thế không? | Kiểm tra truy cập độc lập và manual procedure |
| Fallback có thể gây cascading failure không? | Retry budget, queue bounds, capacity và backpressure |
| Degraded mode có giữ tính đúng đắn không? | Hành vi fail-open/fail-closed và điều kiện vào/ra |
| Có phương án khi nhiều lớp recovery thất bại không? | Recovery path nhiều lớp và điều kiện dừng an toàn |
| Runbook có thể thực hiện trong sự cố kép không? | Quyền khẩn cấp, owner, escalation và diễn tập |
| Có giám sát chính cơ chế dự phòng không? | Alert về lag, backup age, restore, capacity và credential |
| Rủi ro còn lại có người chấp nhận không? | Risk register, owner, thời hạn và quyết định ORR |

## 24. Những sai lầm thường gặp

**Đếm replica như bằng chứng chịu lỗi.** Nhiều replica trong cùng node, zone hoặc failure domain vẫn có thể cùng mất. Cần bản đồ nguyên nhân chung và thử nghiệm.

**Cho rằng standby luôn khỏe vì chưa có cảnh báo.** Standby có thể lag, thiếu quyền, hết hạn certificate hoặc không đủ capacity. Kiểm tra khả năng tiếp quản liên tục.

**Coi replication là backup.** Corruption và thao tác xóa có thể được sao chép. Cần backup tách biệt và restore test.

**Promote standby khi chưa fencing primary cũ.** Network partition có thể khiến hai writer cùng tồn tại. Phải xác minh quyền sở hữu và cơ chế ngăn split-brain.

**Không kiểm tra dependency chung.** Hai vùng có thể cùng phụ thuộc DNS, identity, KMS, quota hoặc control plane. Phân tích toàn bộ chuỗi.

**Chỉ thử failover thành công.** Cần thử cả trường hợp standby không đủ điều kiện, route không cập nhật, quyền quản trị mất hoặc restore thất bại.

**Không đo capacity sau failover.** Vùng dự phòng có thể nhận traffic nhưng quá tải. Test theo tải đỉnh và tình huống mất một phần năng lực.

**Để fallback gây retry storm.** Retry nhiều lớp có thể làm dependency còn lại sụp đổ. Dùng retry budget, backoff, jitter và giới hạn đồng thời.

**Runbook phụ thuộc vào hệ thống đang lỗi.** Nếu tài liệu, VPN, dashboard hoặc secret đều ở cùng failure domain, operator có thể không thực hiện được. Chuẩn bị kênh truy cập và bằng chứng độc lập có kiểm soát.

**Không xác minh dữ liệu trước khi mở lại.** API trả thành công không chứng minh giao dịch được phục hồi đúng. Cần đối soát và kiểm thử hành trình.

## 25. Tiêu chí hoàn tất đánh giá cơ chế dự phòng

Bước đánh giá có thể được xem là hoàn tất khi:

- Đường chính, standby, fallback, degraded mode và recovery path được mô tả cho các hành trình trọng yếu.
- Failure domain và dependency dùng chung được nhận diện, bao gồm network, identity, secret, key management, data và control plane.
- Các kịch bản correlated/common-cause failure và chuỗi thất bại nhiều lớp đã được phân tích.
- Standby được kiểm tra về health, replication lag, quorum, fencing, quyền truy cập và capacity.
- Backup được tách biệt phù hợp; restore test chứng minh khả năng khôi phục và xác minh dữ liệu.
- DNS, network, identity, key và công cụ quản trị có phương án khi đường chính không truy cập được.
- Fallback có giới hạn tải, retry budget, backpressure và cơ chế tránh cascading failure.
- Degraded mode xác định rõ chức năng còn lại, fail-open/fail-closed, giới hạn và điều kiện thoát.
- Runbook có owner, quyền thực hiện, escalation, điều kiện dừng và quy trình đối soát.
- Diễn tập đã kiểm tra cả trường hợp failover/fallback thành công lẫn thất bại; finding có hành động khắc phục.
- Dashboard và cảnh báo theo dõi tình trạng của chính cơ chế dự phòng.
- Rủi ro chưa giải quyết có owner, thời hạn và người có thẩm quyền chấp nhận.

Khi nhóm có thể chứng minh điều gì xảy ra nếu primary lỗi, standby cũng không thể tiếp quản, backup hoặc công cụ quản trị không dùng được, và hệ thống vẫn có thể dừng an toàn hoặc phục hồi theo một đường đã kiểm chứng, ORR mới có cơ sở đánh giá đầy đủ khả năng chịu lỗi của dịch vụ.
