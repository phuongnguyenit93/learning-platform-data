# Failover, failback và vai trò của từng quá trình

Trong một hệ thống phân tán, một thành phần hoặc một vùng hạ tầng có thể ngừng hoạt động trong khi người dùng vẫn cần tiếp tục sử dụng dịch vụ. Failover là quá trình chuyển workload từ thành phần đang gặp sự cố sang thành phần dự phòng có khả năng phục vụ. Khi thành phần hoặc vùng ưu tiên đã được khôi phục, failback là quá trình chuyển workload và quyền xử lý trở lại vị trí ưu tiên theo một kế hoạch có kiểm soát.

Hai quá trình có liên quan nhưng giải quyết hai thời điểm khác nhau. Failover tập trung duy trì dịch vụ khi đường chạy hiện tại không còn đáp ứng yêu cầu. Failback tập trung đưa hệ thống về trạng thái vận hành mong muốn sau khi sự cố đã được xử lý, đồng thời bảo toàn dữ liệu phát sinh trong thời gian chạy dự phòng. Failback không đơn giản là đảo ngược các bước failover: trong thời gian dự phòng hoạt động, dữ liệu có thể đã thay đổi, replication có thể chạy theo chiều khác và thành phần ban đầu có thể chưa an toàn để nhận lại traffic.

Kiểm thử độ tin cậy cần xác minh cả hai quá trình. Một failover nhanh nhưng tạo split-brain hoặc mất giao dịch đã xác nhận là không đạt. Một failover thành công nhưng failback làm mất cập nhật mới hoặc gây gián đoạn kéo dài cũng chưa chứng minh được khả năng phục hồi toàn diện. Bài học này trình bày mục tiêu, vai trò, cơ chế dữ liệu, trình tự chuyển đổi, kịch bản kiểm thử và bằng chứng cần thu thập để đánh giá failover và failback theo SLI/SLO, RTO và RPO.

## 1. Phân biệt failover và failback

| Khía cạnh | Failover | Failback |
|---|---|---|
| Thời điểm | Khi thành phần/vùng đang phục vụ bị lỗi hoặc không đáp ứng tiêu chí | Sau khi thành phần/vùng ưu tiên đã được sửa chữa và xác minh |
| Hướng chuyển | Từ primary/active hiện tại sang standby/secondary hoặc vùng còn khả năng phục vụ | Từ vị trí đang hoạt động dự phòng về vị trí ưu tiên hoặc cấu hình vận hành đã chọn |
| Mục tiêu | Duy trì hoặc khôi phục dịch vụ trong sự cố | Khôi phục topology và vai trò vận hành mong muốn |
| Rủi ro chính | Chuyển đổi chậm, promote sai, split-brain, dữ liệu thiếu hoặc định tuyến sai | Đồng bộ ngược thiếu dữ liệu, ghi đồng thời, chuyển traffic quá sớm, gián đoạn lần hai |
| Điều kiện kết thúc | Dịch vụ trên đích failover đạt tiêu chí phục vụ | Vị trí đích failback đồng bộ, nhận quyền ghi an toàn và SLI ổn định |
| Bằng chứng | Timeline phát hiện, fencing, promote, routing và dữ liệu sau chuyển | Replication catch-up, kiểm tra dữ liệu, chuyển quyền, routing và hậu kiểm |

Ví dụ, một dịch vụ đặt hàng đang chạy tại vùng A và có bản sao tại vùng B. Khi vùng A không còn phục vụ được, hệ thống chuyển quyền ghi và traffic sang B: đó là failover. Sau khi A được khôi phục, dữ liệu mới ở B phải được đồng bộ về A và quyền xử lý được chuyển lại theo kế hoạch: đó là failback.

Có thể chọn giữ B làm vùng chính lâu dài sau sự cố. Khi đó dịch vụ đã failover thành công nhưng chưa thực hiện failback. Đây có thể là quyết định vận hành hợp lệ nếu vùng B đáp ứng yêu cầu và kế hoạch thay đổi topology được phê duyệt. Không nên coi việc phải quay về vùng ban đầu là điều kiện bắt buộc trong mọi kiến trúc.

## 2. Vai trò của từng quá trình trong vòng đời sự cố

Một vòng đời có thể gồm các giai đoạn:

1. Vận hành bình thường với primary và standby theo topology đã định.
2. Phát hiện lỗi hoặc suy giảm vượt ngưỡng.
3. Đánh giá phạm vi và quyết định có failover hay không.
4. Ngăn thành phần lỗi tiếp tục ghi hoặc phục vụ traffic (fencing).
5. Promote đích dự phòng và xác minh dữ liệu, dependency.
6. Chuyển traffic và xác nhận chức năng cốt lõi hoạt động.
7. Duy trì vận hành trên đích failover, theo dõi và xử lý nguyên nhân.
8. Khôi phục vị trí ưu tiên và đồng bộ dữ liệu về vị trí đó.
9. Thực hiện failback có kiểm soát nếu quyết định quay về.
10. Theo dõi hậu chuyển đổi và xác nhận topology ổn định.

~~~mermaid
flowchart TD
    A[Vận hành bình thường] --> B[Phát hiện sự cố]
    B --> C{Đạt điều kiện failover?}
    C -->|Không| D[Giảm thiểu tại vị trí hiện tại]
    D --> B
    C -->|Có| E[Fence primary lỗi]
    E --> F[Promote standby]
    F --> G[Kiểm tra dữ liệu và dependency]
    G --> H[Chuyển traffic]
    H --> I[Phục vụ tại đích failover]
    I --> J[Khôi phục vị trí ưu tiên]
    J --> K[Đồng bộ dữ liệu về vị trí ưu tiên]
    K --> L{Đủ điều kiện failback?}
    L -->|Chưa| I
    L -->|Đủ| M[Chuyển quyền và traffic có kiểm soát]
    M --> N[Hậu kiểm và xác nhận ổn định]
~~~

Sơ đồ là mô hình khái niệm. Một số hệ thống tự động hóa nhiều bước; hệ thống khác cần người vận hành phê duyệt. Dù tự động hay thủ công, mỗi bước phải có điều kiện vào, điều kiện thành công, timeout và bằng chứng.

## 3. Các vai trò trong topology failover

Các thuật ngữ primary, standby, active và passive mô tả vai trò tại một thời điểm; chúng không nhất thiết là tên cố định của máy chủ.

| Vai trò | Trách nhiệm | Điều cần xác minh |
|---|---|---|
| Primary/active | Nhận workload chính, thường nắm quyền ghi hoặc điều phối | Đang là chủ sở hữu hợp lệ và có thể phục vụ |
| Standby/secondary | Duy trì khả năng tiếp quản khi primary lỗi | Dữ liệu đủ mới, cấu hình tương thích, đủ capacity |
| Witness/quorum member | Hỗ trợ quyết định thành viên/quyền lãnh đạo trong một số kiến trúc | Không tạo quyết định promote mâu thuẫn khi mất kết nối |
| Load balancer/DNS/router | Định tuyến client đến đích đang hoạt động | Không gửi traffic đến node đã bị fence hoặc chưa ready |
| Replication channel | Truyền thay đổi giữa các bản sao | Lag, lỗi đồng bộ và khả năng catch-up được quan sát |
| Control plane/orchestrator | Điều phối health, election, promotion hoặc routing | Trạng thái điều phối nhất quán và không tạo vòng lặp |
| Application/client | Kết nối lại, retry và xử lý kết quả chưa rõ | Retry an toàn, timeout hợp lý và không tạo side effect trùng |

Một node có thể giữ vai trò primary ở một shard và standby ở shard khác. Trong active-active, nhiều node có thể cùng phục vụ traffic nhưng mỗi dữ liệu hoặc partition vẫn cần quy tắc ownership rõ ràng. Vì vậy, không nên suy luận quyền ghi chỉ từ tên node hoặc trạng thái process.

## 4. Các mô hình triển khai phổ biến

### 4.1. Active-passive

Một thành phần phục vụ traffic chính; thành phần dự phòng đồng bộ dữ liệu hoặc duy trì trạng thái sẵn sàng để tiếp quản. Khi failover, standby được promote và nhận workload.

Ưu điểm là ownership và đường chuyển đổi tương đối rõ. Rủi ro gồm standby chưa đủ capacity, dữ liệu chưa bắt kịp, cấu hình khác primary hoặc quy trình promote chưa được thử nghiệm.

### 4.2. Active-active

Nhiều thành phần cùng phục vụ traffic. Failover có thể là chuyển traffic khỏi một thành phần lỗi sang các thành phần còn lại hoặc thay đổi phân vùng/ownership.

Cần kiểm tra capacity còn lại, session affinity, phân phối traffic, xung đột ghi và tính nhất quán. Active-active không tự động có nghĩa mọi node đều có thể ghi mọi dữ liệu mà không có xung đột.

### 4.3. Hot, warm và cold standby

| Kiểu standby | Trạng thái trước sự cố | Đặc điểm failover |
|---|---|---|
| Hot | Đang chạy, thường đồng bộ liên tục và có thể tiếp quản nhanh | RTO có thể thấp; cần bảo đảm replication và capacity |
| Warm | Đã chuẩn bị nhưng có thể cần thêm bước khởi động hoặc scale | RTO dài hơn; cần đo startup, catch-up và readiness |
| Cold | Tài nguyên chưa chạy hoặc chỉ có backup/configuration | RTO phụ thuộc thời gian tạo tài nguyên, restore và xác minh |

Tên gọi có thể khác giữa các nền tảng. Hãy mô tả trạng thái thực tế của tài nguyên, dữ liệu và quy trình khởi động thay vì chỉ ghi hot/warm/cold.

## 5. Điều kiện kích hoạt failover

Failover có thể được kích hoạt tự động hoặc theo quyết định của người vận hành. Một tín hiệu đơn lẻ như ping thất bại không phải lúc nào cũng đủ để kết luận primary đã mất khả năng phục vụ. Lỗi mạng giữa monitor và primary có thể khiến hai phía vẫn hoạt động nhưng không nhìn thấy nhau.

Điều kiện kích hoạt nên dựa trên nhiều bằng chứng phù hợp:

- Health check ở nhiều điểm quan sát.
- SLI đầu cuối như tỷ lệ giao dịch thành công và latency.
- Khả năng ghi/đọc dữ liệu theo hợp đồng.
- Tình trạng replication và quorum.
- Tính sẵn sàng của dependency bắt buộc.
- Thời gian duy trì lỗi và mức độ ảnh hưởng.
- Khả năng fence primary cũ trước khi promote đích mới.

### 5.1. Tự động hay thủ công

Failover tự động giảm thời gian phản ứng khi điều kiện được đo chính xác và fencing đáng tin cậy. Tuy nhiên, false positive hoặc phân vùng mạng có thể kích hoạt promote sai. Failover thủ công cho phép đánh giá bối cảnh nhưng phụ thuộc vào thời gian phát hiện, con người và quy trình ra quyết định.

Một số kiến trúc kết hợp: tự động phát hiện và chuẩn bị, nhưng yêu cầu phê duyệt trước khi chuyển quyền ghi. Dù chọn cách nào, cần đo thời gian từ impact đến detection, decision, fencing, promotion và service restored.

### 5.2. Hysteresis và chống dao động

Nếu trạng thái health dao động quanh ngưỡng, hệ thống có thể liên tục failover/failback. Có thể dùng thời gian duy trì, nhiều lần kiểm tra liên tiếp, ngưỡng phục hồi khác ngưỡng suy giảm và thời gian cooldown. Kiểm thử cần tạo lỗi chập chờn để xác minh không xảy ra chuyển đổi qua lại ngoài ý muốn.

## 6. Fencing và ngăn split-brain

Split-brain xảy ra khi hai thành phần cùng tin rằng mình có quyền primary hoặc quyền ghi cho cùng một dữ liệu. Điều này có thể tạo xung đột, mất cập nhật hoặc hai nhánh dữ liệu không thể tự động hợp nhất.

Trước khi promote standby, hệ thống cần bảo đảm primary cũ không thể tiếp tục ghi. Các cơ chế có thể gồm:

- Fencing token hoặc epoch tăng dần được storage kiểm tra.
- Quorum/consensus để chỉ một leader được bầu.
- Thu hồi quyền ghi hoặc credential của node cũ.
- Cô lập node cũ khỏi network hoặc storage theo cơ chế được thiết kế.
- Lease có thời hạn cùng quy tắc từ chối writer đã hết quyền.

Chỉ đổi DNS hoặc load balancer không nhất thiết fence được primary cũ. Client cũ, kết nối đang mở hoặc worker nền có thể vẫn gửi lệnh đến node đó.

### 6.1. Fencing token

Fencing token là giá trị tăng dần đại diện cho thế hệ quyền sở hữu. Khi một node mới được promote, nó nhận token mới. Storage hoặc hệ thống ghi từ chối thao tác mang token cũ. Cách này giúp ngăn một node cũ tiếp tục ghi sau khi lease của nó đã hết hiệu lực.

Kiểm thử cần mô phỏng node cũ bị cô lập tạm thời, node mới được promote, rồi node cũ kết nối lại. Xác minh storage từ chối ghi từ token cũ và không có hai writer đồng thời.

### 6.2. Quorum và witness

Một số hệ thống dùng quorum để quyết định leader hoặc thành viên có quyền hoạt động. Khi kiểm thử, cần xem xét mất một node, mất liên lạc giữa các nhóm node và mất witness. Không tự giả định đa số luôn đủ nếu topology hoặc chính sách quorum có điều kiện khác.

## 7. Replication, độ trễ dữ liệu và RPO

Failover chỉ an toàn khi hiểu rõ dữ liệu nào đã được sao chép đến đích. Replication có thể đồng bộ hoặc bất đồng bộ:

- **Synchronous replication:** thao tác ghi chỉ được xác nhận sau khi đáp ứng điều kiện đồng bộ đã cấu hình. Có thể giảm nguy cơ mất dữ liệu đã xác nhận, nhưng tăng latency và phụ thuộc vào khả năng liên lạc giữa các bản sao.
- **Asynchronous replication:** primary có thể xác nhận trước khi bản sao nhận đủ thay đổi. Khi failover, một số cập nhật gần nhất có thể chưa có ở đích.

Replication lag cần được đo bằng sequence, commit timestamp hoặc chỉ số tương đương. Một metric lag trung bình có thể che partition hoặc shard bị tụt xa.

### 7.1. RPO thực tế

RPO (Recovery Point Objective) là khoảng dữ liệu tối đa có thể chấp nhận mất sau khôi phục. Trong thử nghiệm, ghi lại các transaction hoặc event đã được xác nhận trước sự cố, rồi đối chiếu những ID/sequence còn tồn tại trên đích failover.

Không chỉ dùng thời điểm backup hoặc giá trị lag tại một thời điểm để kết luận RPO. Cần kiểm tra dữ liệu thực tế sau promote, bao gồm transaction đã được client xác nhận và các side effect liên quan.

### 7.2. Trạng thái chưa rõ kết quả

Một request có thể đã commit ở primary nhưng response không đến client. Nếu đích failover không có bản ghi đó, client có thể retry và tạo side effect khác. Cần xác định chính sách xử lý giao dịch chưa rõ, idempotency key, transaction ID và quy trình đối soát.

### 7.3. Ranh giới nhất quán

Database, queue, outbox, cache và object storage có thể có replication hoặc backup ở các mốc khác nhau. Phục hồi database mà không khôi phục offset/queue tương ứng có thể làm message bị bỏ qua hoặc phát lại. Cần xác định tập trạng thái nhất quán cần phục hồi cùng nhau và các bước replay/đối soát.

## 8. Quy trình failover có kiểm soát

Một quy trình tổng quát có thể gồm:

1. Phát hiện sự cố và xác định phạm vi ảnh hưởng.
2. Xác nhận tiêu chí kích hoạt failover đã đạt.
3. Ngăn primary lỗi tiếp tục ghi bằng fencing/quorum.
4. Xác minh standby có dữ liệu và cấu hình đủ điều kiện.
5. Promote standby hoặc kích hoạt vai trò phục vụ.
6. Kiểm tra database, queue, cache và dependency bắt buộc.
7. Chuyển traffic theo chiến lược định tuyến.
8. Chạy smoke test và giao dịch đầu cuối có kiểm soát.
9. Theo dõi SLI/SLO, error rate, latency và capacity.
10. Đối soát dữ liệu và xác định RPO thực tế.

Không chuyển traffic chỉ vì promotion command trả thành công. Đích mới phải sẵn sàng ở mức nghiệp vụ, không có writer cũ hoạt động và có đủ capacity cho workload dự kiến.

### 8.1. Chuyển traffic

Traffic có thể được chuyển bằng load balancer, service discovery, DNS, routing policy hoặc cơ chế client-side discovery. Cần hiểu thời gian cache DNS, connection pool, keep-alive và client retry. Một số client có thể tiếp tục dùng endpoint cũ sau khi routing đã thay đổi.

Có thể chuyển theo từng bước hoặc toàn bộ tùy kiến trúc. Chuyển từng phần giúp quan sát sớm nhưng yêu cầu dữ liệu và ownership tương thích giữa các đích. Với hệ thống có quyền ghi tập trung, phải bảo đảm chỉ một đích nhận ghi tại một thời điểm.

### 8.2. Dependency order

Một dịch vụ có thể phụ thuộc database, broker, cache, secrets, DNS và dịch vụ xác thực. Thứ tự khởi động và kiểm tra phải dựa trên dependency graph. Ví dụ, worker không nên nhận message nếu state store chưa sẵn sàng; API có thể chưa nhận traffic ghi nếu database chưa được promote và kiểm tra.

## 9. Vai trò và trách nhiệm trong failover

Trong một bài kiểm thử hoặc sự cố thật, phân công rõ người chịu trách nhiệm giúp tránh nhiều thao tác đồng thời gây xung đột.

| Vai trò | Trách nhiệm chính |
|---|---|
| Incident commander / test lead | Điều phối, xác nhận điều kiện bắt đầu/dừng, duyệt quyết định chuyển đổi |
| Detection/observability owner | Theo dõi alert, SLI/SLO, timeline và độ đầy đủ telemetry |
| Infrastructure/operator | Thực hiện fencing, promote, routing và kiểm tra hạ tầng |
| Data owner/DBA | Theo dõi replication, quyền ghi, consistency, RPO và đối soát |
| Application owner | Xác minh request, retry, readiness, degraded mode và nghiệp vụ |
| Messaging owner | Kiểm tra broker, consumer, offset, backlog và redelivery |
| Evidence recorder | Ghi timestamp, command result, correlation ID và artifact |
| Communications owner | Cập nhật trạng thái và phạm vi ảnh hưởng cho các bên liên quan |

Trong nhóm nhỏ, một người có thể giữ nhiều vai trò. Tuy nhiên, quyết định promote, xác nhận dữ liệu và kết luận phục hồi cần có bằng chứng rõ và người chịu trách nhiệm.

## 10. Failback bắt đầu từ việc khôi phục vị trí ưu tiên

Sau failover, vị trí ban đầu có thể vẫn lỗi, cấu hình sai hoặc chứa dữ liệu cũ. Việc process hoặc node khởi động lại không có nghĩa nó đã đủ điều kiện nhận traffic.

Trước failback, cần:

- Xác định nguyên nhân sự cố đã được xử lý hoặc có biện pháp ngăn tái diễn.
- Kiểm tra sức khỏe phần cứng, network, storage và control plane.
- Xác minh phiên bản phần mềm, schema và cấu hình tương thích.
- Bảo đảm vị trí ưu tiên không còn writer cũ hoặc state không nhất quán.
- Xác định vai trò nguồn dữ liệu chuẩn hiện tại.
- Thiết lập replication từ vị trí đang hoạt động về vị trí ưu tiên.
- Chờ replication catch-up đến tiêu chí đã định.
- Kiểm tra dữ liệu, dependency và readiness trước khi chuyển traffic.

Điểm quan trọng: sau failover, dữ liệu mới có thể chỉ được ghi ở vị trí dự phòng. Vì vậy, không được đưa vị trí cũ trở lại làm primary rồi nhận traffic ghi trước khi đồng bộ các thay đổi phát sinh trong thời gian failover.

## 11. Quy trình failback có kiểm soát

Một quy trình tham khảo:

1. Giữ vị trí failover làm nguồn dữ liệu chuẩn và tiếp tục phục vụ.
2. Khôi phục vị trí ưu tiên trong vai trò secondary/standby.
3. Đồng bộ dữ liệu từ active hiện tại về vị trí ưu tiên.
4. Theo dõi replication lag và xử lý lỗi đồng bộ.
5. Đối soát transaction, sequence, queue offset và các bản sao dẫn xuất.
6. Xác nhận vị trí ưu tiên đủ capacity và readiness.
7. Lập kế hoạch cửa sổ chuyển đổi và tiêu chí abort.
8. Giảm hoặc tạm dừng ghi theo cơ chế đã thiết kế nếu cần để đạt mốc nhất quán.
9. Fence writer cũ hoặc chuyển quyền bằng cơ chế ownership nhất quán.
10. Chuyển một phần hoặc toàn bộ traffic về vị trí ưu tiên.
11. Chạy smoke test và kiểm tra SLI/SLO.
12. Theo dõi hậu chuyển đổi, backlog, replication và dữ liệu.
13. Giữ vị trí trước failback ở vai trò standby mới và xác minh replication theo chiều mới.

~~~mermaid
flowchart TD
    A[Đang phục vụ tại đích failover] --> B[Khôi phục vị trí ưu tiên]
    B --> C[Đưa vị trí ưu tiên vào standby]
    C --> D[Replicate từ active về standby]
    D --> E{Đã catch-up và đối soát?}
    E -->|Chưa| D
    E -->|Đã| F[Kiểm tra capacity và readiness]
    F --> G{Đủ điều kiện chuyển?}
    G -->|Không| A
    G -->|Có| H[Chuyển quyền và traffic]
    H --> I[Smoke test và theo dõi SLI]
    I --> J[Thiết lập lại replication]
    J --> K[Hoàn tất failback]
~~~

Trình tự cụ thể phụ thuộc công nghệ. Một số nền tảng hỗ trợ switchover gần như không gián đoạn; một số cần dừng ghi ngắn để bảo đảm dữ liệu nhất quán. Phải dùng quy trình được hỗ trợ của nền tảng và đo tác động thực tế.

### 11.1. Replication catch-up

Khi vị trí ưu tiên trở lại, nó có thể tụt sau active hiện tại. Theo dõi lag theo sequence hoặc commit timestamp. Đừng chỉ chờ metric lag bằng 0 nếu hệ thống dùng replication có độ trễ tự nhiên; đặt ngưỡng đủ cho nghiệp vụ và xác minh dữ liệu quan trọng.

Nếu replication bị lỗi do schema, version hoặc network, không chuyển traffic. Cần giải quyết sai lệch hoặc dựng lại bản sao theo quy trình có thể kiểm chứng.

### 11.2. Chuyển quyền ghi

Chuyển quyền ghi cần có một thời điểm ownership rõ. Nếu cả hai vị trí nhận ghi trong thời gian chuyển, có thể phát sinh xung đột. Dùng fencing token, quorum, transaction barrier hoặc cơ chế chuyển quyền được nền tảng hỗ trợ.

### 11.3. Chuyển traffic theo giai đoạn

Có thể chuyển traffic theo phần trăm hoặc theo nhóm client nếu kiến trúc cho phép. Theo dõi error rate, latency, connection reset, session và consistency ở từng giai đoạn. Nếu tiêu chí abort bị vi phạm, phải có cách chuyển traffic trở lại active trước đó mà không tạo hai writer.

## 12. Khi nào không nên failback ngay?

Failback không phải mục tiêu cần hoàn thành càng sớm càng tốt. Có thể tiếp tục chạy tại vị trí failover khi:

- Vị trí ưu tiên chưa ổn định hoặc nguyên nhân lỗi chưa được xử lý.
- Replication catch-up chưa hoàn tất.
- Dữ liệu có sai lệch chưa được giải thích.
- Phiên bản ứng dụng hoặc schema không tương thích.
- Capacity hoặc dependency tại vị trí ưu tiên chưa đủ.
- Thời điểm chuyển đổi có rủi ro cao hơn lợi ích vận hành.
- Chưa có kế hoạch rollback hoặc abort an toàn.

Trong trường hợp đó, cần duy trì dự phòng ở mức phù hợp, theo dõi rủi ro khi tiếp tục chạy tại vùng hiện tại và thống nhất thời điểm đánh giá lại. Quyết định giữ vị trí failover làm primary lâu dài cần được phản ánh trong cấu hình và tài liệu vận hành để tránh hai bên cùng giả định vai trò khác nhau.

## 13. RTO, RPO và tiêu chí kết thúc

RTO và RPO phải được đo riêng cho failover và failback nếu cả hai đều nằm trong yêu cầu dịch vụ.

- **RTO:** thời gian tối đa để khôi phục chức năng theo phạm vi được định nghĩa.
- **RPO:** khoảng dữ liệu tối đa có thể mất sau phục hồi.

Các mốc có thể cần ghi:

| Mốc | Ý nghĩa |
|---|---|
| T_impact | Tác động đầu tiên ở ranh giới người dùng hoặc nghiệp vụ |
| T_detect | Sự cố được phát hiện |
| T_decision | Quyết định failover được đưa ra |
| T_fence | Primary cũ không còn quyền phục vụ/ghi |
| T_promote | Đích dự phòng được promote |
| T_route | Traffic bắt đầu chuyển sang đích mới |
| T_service | Chức năng cốt lõi phục hồi theo SLI |
| T_data | Dữ liệu được đối soát theo tiêu chí |
| T_ready_old | Vị trí ưu tiên được khôi phục và sẵn sàng làm standby |
| T_catchup | Replication catch-up đạt ngưỡng |
| T_failback | Quyền và traffic được chuyển về vị trí ưu tiên |
| T_stable | SLI/SLO ổn định sau chuyển đổi |

Có thể tính thời gian phục hồi dịch vụ:

\[
\text{Failover RTO} = T_{service} - T_{impact}
\]

Thời gian failback nên được báo cáo riêng, ví dụ từ lúc bắt đầu quy trình failback đến khi traffic và SLI ổn định ở vị trí ưu tiên. Không cộng hoặc thay đổi các mốc sau khi đã thấy kết quả.

Để xác minh RPO, đối chiếu transaction ID, event ID, sequence hoặc commit timestamp đã được xác nhận trước sự cố với dữ liệu tại đích. Với failback, đối chiếu toàn bộ thay đổi được tạo trong thời gian chạy failover trước khi chuyển quyền trở lại.

## 14. Thiết kế kịch bản kiểm thử failover

Mỗi kịch bản cần có giả thuyết, phạm vi, fault, workload, tiêu chí kích hoạt, cách fencing, tiêu chí promote và điều kiện kết thúc.

| Kịch bản | Fault hoặc điều kiện | Kết quả cần xác minh |
|---|---|---|
| Primary mất process | Primary dừng hoặc không phản hồi | Detection, fencing, promote và routing |
| Mất network một chiều | Primary và một phần hệ thống không liên lạc được | Không có split-brain; quorum và ownership đúng |
| Replication lag tăng | Bản sao tụt sau primary | RPO thực tế và quyết định có promote hay không |
| Standby thiếu capacity | Đích dự phòng có giới hạn tài nguyên | Capacity check, scale và SLI sau chuyển |
| Dependency vùng lỗi | Database hoặc broker tại vùng chính mất khả năng phục vụ | Thứ tự phục hồi dependency và ứng dụng |
| Traffic routing chậm | DNS/LB/client giữ endpoint cũ | Thời gian hội tụ và request lỗi trong chuyển đổi |
| Lỗi chập chờn | Primary phục hồi rồi lại suy giảm | Hysteresis, cooldown và chống failover dao động |

### 14.1. Kiểm thử split-brain

Trong môi trường được cô lập, tạo tình huống primary cũ bị mất liên lạc với control plane nhưng vẫn có thể truy cập storage hoặc một nhóm client. Kích hoạt failover theo cơ chế thử nghiệm, sau đó cho node cũ kết nối lại. Xác minh fencing hoặc token ngăn node cũ ghi tiếp và chỉ có một owner hợp lệ.

### 14.2. Kiểm thử dữ liệu chưa sao chép

Tạo các transaction có sequence tăng dần, ghi nhận transaction đã được xác nhận, rồi tạo fault khi replication có lag. Sau failover, đối chiếu những transaction còn tồn tại và tính RPO thực tế. Xác minh quy trình xử lý giao dịch chưa rõ, không giả định client timeout có nghĩa dữ liệu chưa commit.

### 14.3. Kiểm thử tải trong lúc failover

Giữ workload đại diện khi chuyển đổi. Theo dõi request rate, error rate, p95/p99, queue age, connection reset và capacity. Một failover chỉ đạt khi đích mới xử lý được workload trong giới hạn đã đặt, không chỉ khi promotion hoàn tất.

## 15. Thiết kế kịch bản kiểm thử failback

Failback cần kiểm tra riêng vì dữ liệu và vai trò đã thay đổi trong thời gian failover.

| Kịch bản | Cách thực hiện | Kết quả cần xác minh |
|---|---|---|
| Failback sau khi catch-up | Khôi phục vị trí ưu tiên và đồng bộ từ active hiện tại | Không mất cập nhật, chuyển quyền an toàn |
| Replication catch-up chậm | Giới hạn băng thông hoặc tạo backlog dữ liệu thử | Không chuyển trước khi đạt điều kiện |
| Sai lệch dữ liệu | Tạo một tập bản ghi/version cần đối soát | Phát hiện và xử lý sai lệch trước chuyển |
| Vị trí ưu tiên không ready | Dependency hoặc capacity chưa đạt | Quy trình dừng/hoãn failback an toàn |
| Traffic chuyển một phần | Chuyển từng nhóm client hoặc phần trăm traffic | SLI, consistency và abort hoạt động đúng |
| Failback bị gián đoạn | Dừng thao tác giữa các bước | Hệ thống giữ một active owner và có thể tiếp tục |
| Lỗi tái diễn sau chuyển | Tạo lỗi trong cửa sổ hậu chuyển | Có thể dừng hoặc quay lại theo quy trình an toàn |

### 15.1. Kiểm tra trạng thái trước và sau

Ghi lại:

- Node/vùng nào đang là nguồn dữ liệu chuẩn.
- Owner/epoch/fencing token hiện tại.
- Replication direction và lag.
- Transaction/sequence cuối đã đồng bộ.
- Queue offset, outbox và trạng thái consumer.
- Cache version và trạng thái invalidation.
- Traffic split và số kết nối đang mở.

Sau failback, xác minh ownership, replication direction và routing đã được cập nhật. Một lỗi phổ biến là traffic đã quay về vị trí ưu tiên nhưng replication vẫn chạy theo chiều cũ hoặc standby mới không nhận đủ thay đổi.

### 15.2. Abort và quay lại trạng thái an toàn

Trước khi chuyển, xác định điều kiện abort như replication lag tăng, data check thất bại, error rate vượt ngưỡng hoặc capacity không đủ. Cần biết cách dừng chuyển traffic và giữ active hiện tại làm nguồn chuẩn.

Không khởi động một failback thứ hai hoặc promote vị trí khác trong khi trạng thái ownership của lần chuyển trước chưa rõ. Trước tiên phải xác định writer hợp lệ và đồng bộ dữ liệu.

## 16. Ví dụ xuyên suốt: failover và failback của dịch vụ đơn hàng

Giả sử dịch vụ đơn hàng chạy tại vùng A, vùng B là standby. Database ở A nhận ghi; B nhận replication bất đồng bộ. Queue và cache có bản sao hoặc cơ chế phục hồi riêng.

### 16.1. Failover

1. Tạo workload gồm đọc sản phẩm, tạo đơn và tra cứu trạng thái.
2. Ghi transaction ID và event sequence cho các giao dịch đã xác nhận.
3. Tạo fault làm vùng A không còn đáp ứng tiêu chí phục vụ.
4. Xác nhận detection và quyết định failover.
5. Fence quyền ghi của A.
6. Kiểm tra replication lag và promote database ở B theo chính sách RPO.
7. Khôi phục queue/consumer và kiểm tra cache theo freshness policy.
8. Chuyển traffic sang B.
9. Chạy giao dịch đầu cuối và đo SLI, latency, error rate.
10. Đối soát transaction/event ID để tính RPO thực tế.

### 16.2. Vận hành tại vùng B

Trong thời gian B là active, tất cả thay đổi mới phải có nguồn chuẩn rõ ràng. Ghi nhận replication/backup, queue offset và dữ liệu cache. Không cho A tự nhận lại quyền ghi chỉ vì node đã khởi động.

### 16.3. Failback về A

1. Khôi phục A và kiểm tra network, storage, database version, schema và capacity.
2. Đưa A vào vai trò standby.
3. Đồng bộ thay đổi từ B về A.
4. Theo dõi lag và đối soát transaction, event, queue offset.
5. Xác minh A đạt readiness và có đủ capacity.
6. Thực hiện fencing/chuyển ownership theo cơ chế nhất quán.
7. Chuyển traffic về A theo chiến lược đã chọn.
8. Chạy smoke test và workload đại diện.
9. Thiết lập B thành standby theo chiều replication mới.
10. Theo dõi SLI/SLO, lag và dữ liệu trong cửa sổ ổn định.

### 16.4. Tiêu chí đạt minh họa

- Chỉ có một vùng có quyền ghi hợp lệ tại mỗi thời điểm.
- Failover đạt RTO đã đặt và RPO thực tế nằm trong giới hạn.
- Giao dịch đã xác nhận được đối soát; giao dịch chưa rõ được xử lý theo quy trình.
- Đích failover có đủ capacity và dependency sẵn sàng.
- Failback không làm mất thay đổi phát sinh trong thời gian chạy tại B.
- Replication direction và role sau failback đúng với topology dự kiến.
- Traffic, queue, cache và SLI ổn định sau cả hai lần chuyển đổi.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi failback là đảo ngược failover | Bỏ qua dữ liệu mới tại active hiện tại | Đồng bộ ngược và đối soát trước khi chuyển |
| Promote standby trước khi fence primary cũ | Split-brain và xung đột ghi | Xác minh fencing/quorum trước promote |
| Chỉ dựa vào health check một node | False positive hoặc bỏ sót lỗi nghiệp vụ | Kết hợp SLI, quorum và nhiều điểm quan sát |
| Chỉ nhìn replication lag trung bình | Bỏ sót shard/partition bị tụt xa | Kiểm tra sequence và lag theo phạm vi |
| Chuyển traffic khi standby chưa ready | Request lỗi ngay sau promote | Smoke test và readiness đầu cuối |
| Giả định client chuyển endpoint ngay | Kết nối cũ tiếp tục gửi traffic | Đo DNS/LB/client convergence và xử lý connection |
| Failback quá sớm | Vị trí ưu tiên chưa ổn định hoặc chưa catch-up | Đặt gate và điều kiện abort |
| Không kiểm tra queue/cache cùng database | Dữ liệu dẫn xuất hoặc công việc bị lệch | Đối soát toàn bộ state liên quan |
| Không ghi RPO từ transaction thực tế | Báo cáo dựa trên ước lượng sai | Dùng ID/sequence đã xác nhận |
| Không duy trì standby sau failback | Hệ thống mất khả năng dự phòng | Xác minh replication và readiness theo chiều mới |

## 18. Bằng chứng và timeline cần lưu

Một báo cáo failover/failback nên lưu:

- Experiment ID, giả thuyết, phạm vi và điều kiện dừng.
- Topology, role, phiên bản và cấu hình replication.
- Health/SLI trước, trong và sau sự cố.
- Timestamp detection, decision, fencing, promote, route, service restored.
- Replication lag, sequence, transaction ID và event ID.
- Quorum, leader/owner, fencing token hoặc epoch.
- Queue offset, backlog, retry và dead-letter.
- Cache freshness, version và invalidation.
- Traffic split, connection reset và thời gian client hội tụ.
- Timeline khôi phục vị trí ưu tiên, catch-up, failback và hậu kiểm.
- RTO/RPO thực tế, sai lệch dữ liệu và kết quả đối soát.
- Log, metrics, traces, audit event và thao tác vận hành.

Timestamp nên được ghi theo UTC hoặc có quy tắc múi giờ rõ ràng. Phân biệt event time với ingestion time. Nếu một mốc được ghi thủ công, đánh dấu nguồn và sai số ước tính. Không chỉ lưu ảnh dashboard; lưu truy vấn hoặc dữ liệu cần thiết để tái tạo kết quả.

## 19. Checklist trước khi kết luận

- [ ] Đã định nghĩa rõ primary, standby, active, owner và nguồn dữ liệu chuẩn.
- [ ] Đã phân biệt mục tiêu failover và failback.
- [ ] Điều kiện kích hoạt và quyết định chuyển đổi được đặt trước.
- [ ] Fencing/quorum ngăn primary cũ tiếp tục ghi.
- [ ] Replication lag và dữ liệu thực tế được kiểm tra trước promote.
- [ ] Đích failover đủ capacity, dependency và readiness.
- [ ] Traffic routing và client reconnection được xác minh.
- [ ] Transaction chưa rõ, queue offset, cache và side effect được đối soát.
- [ ] RTO/RPO được tính từ các mốc và dữ liệu thực tế.
- [ ] Vị trí ưu tiên được khôi phục trong vai trò standby trước failback.
- [ ] Dữ liệu từ active hiện tại được đồng bộ về vị trí ưu tiên.
- [ ] Catch-up, consistency và capacity đạt gate trước chuyển quyền.
- [ ] Failback có điều kiện abort và một active owner rõ ràng.
- [ ] Traffic, replication direction và vai trò standby được xác minh sau failback.
- [ ] SLI/SLO ổn định trong cửa sổ hậu kiểm và bằng chứng đã được lưu.

Failover giúp dịch vụ tiếp tục hoạt động khi vị trí hiện tại không còn đáp ứng yêu cầu; failback đưa hệ thống về topology ưu tiên sau khi vị trí đó được khôi phục và đồng bộ. Cả hai đều cần ownership rõ, fencing chống split-brain, replication có thể đo, routing có kiểm soát và đối soát dữ liệu. Chỉ khi đo được tác động, RTO/RPO, trạng thái giao dịch và kết quả hậu chuyển đổi, nhóm mới có thể chứng minh hệ thống vừa chuyển đổi dự phòng an toàn vừa quay lại vận hành ổn định.
