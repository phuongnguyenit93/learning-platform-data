# Thứ tự thay thế để tránh mất toàn bộ bản sao phục vụ

## 1. Vì sao thứ tự thay thế quyết định tính sẵn sàng?

Khi nâng cấp ứng dụng, thay máy chủ, khởi động lại tiến trình hoặc thay một node trong cụm, nhóm vận hành thường phải dừng một số bản sao cũ và đưa bản sao mới vào hoạt động. Nếu dừng quá nhiều bản sao cùng lúc, dịch vụ có thể không còn đủ năng lực nhận yêu cầu, mất quorum hoặc ngừng phục vụ hoàn toàn.

Thứ tự thay thế (replacement sequence) là trình tự phối hợp việc rút một bản sao khỏi phục vụ, dừng nó, tạo hoặc khởi chạy bản thay thế, xác minh trạng thái mới rồi mới chuyển sang bản tiếp theo. Mục tiêu là duy trì đủ bản sao khỏe trong suốt quá trình, phân bố chúng qua các miền lỗi và giữ năng lực xử lý đáp ứng tải.

Một bản sao chỉ được xem là sẵn sàng khi đã khởi tạo xong, vượt qua readiness check và có thể xử lý loại yêu cầu được định tuyến đến nó. Trạng thái tiến trình đang chạy hoặc máy chủ đang bật không đủ để chứng minh dịch vụ vẫn phục vụ được.

Ví dụ, một API có năm replica. Nếu dừng cả năm để cập nhật rồi mới khởi chạy lại, dịch vụ sẽ có khoảng gián đoạn. Nếu thay từng replica, chờ bản thay thế đạt readiness rồi mới chuyển sang replica tiếp theo, bốn replica còn lại vẫn có thể phục vụ trong khi một replica được thay. Tuy nhiên, cách thay từng bản chỉ an toàn khi bốn bản còn lại đủ capacity, không cùng nằm trong một miền lỗi đang gặp sự cố và không phụ thuộc vào một thành phần dùng chung đã mất khả năng phục vụ.

Thứ tự thay thế cần trả lời các câu hỏi:

- Dịch vụ phải duy trì tối thiểu bao nhiêu bản sao sẵn sàng?
- Có thể cho phép bao nhiêu bản sao ngừng phục vụ đồng thời?
- Có đủ tài nguyên để tạo bản sao mới trước khi dừng bản cũ không?
- Bản sao nào được chọn trước để tránh tập trung rủi ro vào một zone hoặc host?
- Khi nào phải ngừng gửi yêu cầu mới và chờ yêu cầu đang chạy hoàn tất?
- Điều kiện nào chứng minh bản thay thế đủ khỏe để tiếp tục?
- Nếu một bước thất bại, cần dừng ở đâu và khôi phục theo trình tự nào?

## 2. Xác định ngân sách khả dụng trước khi thay thế

Trước khi chọn thứ tự, cần xác định mức sẵn sàng tối thiểu của dịch vụ. Có thể bắt đầu bằng số bản sao hiện khỏe, số bản sao tối thiểu phải giữ và số bản sao dự kiến rút khỏi phục vụ trong một đợt.

Gọi:

- H là số replica hiện đang khỏe và sẵn sàng.
- M là số replica tối thiểu cần duy trì để đáp ứng chính sách phục vụ.
- B là số replica dự kiến tạm ngừng phục vụ cùng lúc.

Điều kiện cơ bản là:

\[
H - B \ge M
\]

Số replica có thể tạm ngừng đồng thời theo phép tính đơn giản là:

\[
B_{\text{safe}} \le H - M
\]

Đây chỉ là giới hạn đếm bản sao. Nó chưa tính năng lực xử lý tải, vị trí theo fault domain, dependency dùng chung hoặc quorum. Nếu một replica còn lại phải gánh lưu lượng của toàn bộ các replica đã rút, CPU, RAM, connection pool và giới hạn downstream cũng phải đủ.

Ví dụ, dịch vụ có 6 replica khỏe và cần tối thiểu 4 replica sẵn sàng. Theo phép tính, chỉ nên có tối đa 2 replica ngừng cùng lúc. Nếu mỗi replica còn lại chỉ đủ xử lý 20% tải đỉnh, việc giữ 4 replica có thể vẫn không đủ capacity. Chính sách vận hành nên đặt M theo cả số lượng và năng lực phục vụ, không chỉ theo số tiến trình.

### Xác định minimum healthy capacity

Mức tối thiểu cần giữ có thể được xác định từ:

- SLO về availability và latency.
- Tải đỉnh dự kiến trong thời gian bảo trì.
- Công suất xử lý an toàn của từng replica.
- Yêu cầu phân bố replica qua zone, rack hoặc host.
- Khả năng chịu lỗi của database, cache, broker và dịch vụ phụ thuộc.
- Số lượng thành viên cần thiết để duy trì quorum.
- Yêu cầu nghiệp vụ như không gián đoạn giao dịch hoặc không mất tác vụ đang xử lý.

Nên tính theo kịch bản xấu hợp lý: một replica đang thay thế, một replica khác có thể gặp lỗi độc lập và lưu lượng tăng trong khoảng rollout. Nếu kế hoạch chỉ vừa đủ trong điều kiện mọi thành phần đều hoàn hảo, một lỗi nhỏ có thể làm mất toàn bộ dự phòng.

### Phân biệt replica khỏe và replica đang chạy

Replica có thể ở trạng thái running nhưng chưa ready, bị loại khỏi load balancer, không kết nối được dependency hoặc đang drain. Khi tính H, chỉ tính những bản sao thực sự có thể nhận loại traffic cần phục vụ. Một replica đang khởi động không được tính là capacity sẵn có; một replica báo ready nhưng liên tục lỗi dưới tải cũng cần được đánh giá lại.

## 3. Chọn chiến lược thay thế phù hợp

Có ba mẫu phổ biến: tạo bản mới trước, thay từng bản theo giới hạn unavailable, hoặc chuyển giữa hai nhóm môi trường.

| Chiến lược | Trình tự cơ bản | Ưu điểm | Điều kiện và rủi ro |
|---|---|---|---|
| Create-before-stop (surge) | Tạo bản mới, chờ ready, rồi rút bản cũ | Duy trì số bản sao phục vụ trong lúc chuyển | Cần capacity tạm thời cho cả bản cũ và mới |
| Stop-before-create (bounded unavailable) | Rút một bản cũ, tạo bản thay thế, chờ ready rồi tiếp tục | Dùng ít capacity bổ sung hơn | Số bản sao khỏe giảm tạm thời; phải giới hạn số bản rút |
| Blue-green | Chuẩn bị nhóm mới song song với nhóm hiện tại, xác minh rồi chuyển traffic | Có thể chuyển traffic nhanh và giữ nhóm cũ để quay lại | Cần capacity gần gấp đôi và kiểm tra dữ liệu/cấu hình tương thích |

### Create-before-stop

Đây thường là cách ưu tiên khi có đủ tài nguyên. Bản mới được tạo từ artifact và cấu hình đã chọn trong khi bản cũ vẫn phục vụ. Sau khi bản mới đạt readiness và được đưa vào backend, hệ thống mới drain rồi dừng bản cũ.

Mẫu này giảm khoảng thời gian thiếu replica. Tuy nhiên, không nên đưa bản mới vào phục vụ chỉ vì tiến trình đã chạy. Cần xác minh kết nối, readiness, health check và khả năng xử lý yêu cầu thực tế.

### Stop-before-create có giới hạn

Khi không đủ capacity cho surge, có thể rút một bản cũ trước, sau đó tạo bản thay thế. Phương án này làm số replica sẵn sàng giảm tạm thời nên cần giới hạn số lượng đang unavailable và theo dõi chặt chẽ.

Không được rút batch tiếp theo cho tới khi bản thay thế của batch trước đã sẵn sàng và mức phục vụ đã trở về ngưỡng yêu cầu. Nếu bản mới không thể khởi động, giữ các bản cũ còn lại và dừng rollout để chẩn đoán.

### Blue-green

Blue-green tạo nhóm phiên bản mới độc lập với nhóm hiện tại. Nhóm mới được kiểm tra trước khi chuyển routing. Sau khi chuyển, nhóm cũ có thể được giữ lại trong thời gian quan sát để hỗ trợ quay lại.

Cần kiểm tra capacity, cấu hình, quyền, kết nối dữ liệu và khả năng tương thích giữa hai nhóm. Nếu cả hai nhóm cùng ghi vào database, schema và quy tắc xử lý dữ liệu phải hỗ trợ việc cùng tồn tại. Giữ nhóm cũ không có nghĩa rollback luôn an toàn nếu phiên bản mới đã tạo thay đổi dữ liệu không tương thích.

## 4. Trình tự thay một replica an toàn

Một lần thay thế có thể chia thành các bước sau. Mỗi bước cần có điều kiện bắt đầu, kết quả mong đợi và bằng chứng xác minh.

1. **Preflight:** xác nhận change record, artifact, cấu hình, capacity, dependency và số replica khỏe.
2. **Chọn mục tiêu:** chọn một replica trong batch, kiểm tra zone/host và tránh rút đồng thời các bản sao cùng miền lỗi.
3. **Chuẩn bị bản thay thế:** với chiến lược surge, tạo bản mới trước; với chiến lược bounded unavailable, chuẩn bị khả năng cấp phát và cấu hình trước khi rút bản cũ.
4. **Xác minh bản mới:** chờ startup, readiness, kết nối dependency và kiểm tra chức năng cần thiết.
5. **Đưa bản mới vào phục vụ:** đăng ký endpoint hoặc backend, xác minh traffic thực tế đến đúng bản mới.
6. **Drain bản cũ:** ngừng nhận request mới, chờ request và tác vụ đang chạy hoàn tất hoặc được bàn giao an toàn.
7. **Dừng bản cũ:** gửi tín hiệu kết thúc có kiểm soát, chờ tiến trình thoát trong giới hạn đã định.
8. **Đối soát:** xác nhận bản cũ đã dừng, bản mới đang ready, số replica khỏe và traffic đúng kế hoạch.
9. **Checkpoint:** chỉ khi mọi điều kiện đạt mới chọn replica tiếp theo.
10. **Kết thúc:** xác minh toàn bộ nhóm, theo dõi sau thay thế và lưu bằng chứng.

~~~mermaid
flowchart TD
    A[Kiểm tra health, capacity và availability budget] --> B[Chọn một replica theo fault domain]
    B --> C[Tạo hoặc khởi chạy bản thay thế]
    C --> D[Chờ startup và readiness]
    D --> E{Bản mới đủ điều kiện?}
    E -->|Không| X[Dừng rollout và chẩn đoán]
    E -->|Có| F[Đưa bản mới vào backend]
    F --> G[Xác minh traffic và service health]
    G --> H[Drain bản cũ]
    H --> I[Graceful shutdown bản cũ]
    I --> J[Đối soát số replica khỏe]
    J --> K{Đạt minimum và checkpoint?}
    K -->|Không| X
    K -->|Có| L[Có thể thay replica tiếp theo]
    L --> B
~~~

Trong chiến lược surge, bản mới được xác minh và nhận traffic trước khi bản cũ dừng. Trong chiến lược stop-before-create, các bước rút và dừng bản cũ xảy ra trước bước tạo bản mới; khi đó checkpoint phải bảo đảm số replica còn lại vẫn trên ngưỡng M.

## 5. Rút traffic trước khi dừng tiến trình

Dừng một replica đang nhận traffic mà không drain có thể làm gián đoạn request, mất kết nối hoặc khiến client phải retry. Drain là quá trình ngừng nhận công việc mới và cho công việc đang chạy kết thúc theo chính sách.

Trình tự drain thường gồm:

- Đánh dấu replica không còn nhận request mới hoặc đặt readiness thành not ready.
- Chờ service discovery, ingress và load balancer cập nhật danh sách backend.
- Xác nhận request mới không còn được định tuyến đến replica.
- Chờ request đang xử lý hoàn tất trong giới hạn thời gian.
- Dừng nhận job mới nếu replica là worker.
- Hoàn tất hoặc bàn giao công việc nền theo cơ chế queue.
- Đóng connection pool và tài nguyên theo trình tự.

Thời gian propagation của endpoint và load balancer có thể khác nhau. Chỉ đổi readiness không có nghĩa mọi router lập tức ngừng gửi traffic. Với hệ thống có kết nối dài như WebSocket, streaming hoặc gRPC, cần chính sách riêng để thông báo drain, chờ client reconnect hoặc chuyển session.

### Xử lý request dài và tác vụ nền

Một request có thể kéo dài lâu hơn thời gian drain mặc định. Cần xác định deadline tối đa, cách thông báo client, khả năng retry và tính idempotent của thao tác. Không nên cắt request ghi dữ liệu khi chưa biết transaction đã commit hay chưa.

Với worker xử lý queue:

- Ngừng nhận message mới trước khi dừng.
- Hoàn tất công việc đang xử lý hoặc trả message về queue theo cơ chế an toàn.
- Chỉ acknowledge message sau khi kết quả đã được ghi nhận bền vững.
- Dùng idempotency hoặc deduplication để xử lý trường hợp message được giao lại.
- Đảm bảo visibility timeout hoặc lease không hết hạn trong khi worker vẫn đang xử lý.

Nếu worker bị dừng giữa một tác vụ, hệ thống cần biết công việc sẽ được retry, tiếp tục từ checkpoint hay chuyển vào dead-letter queue. Mục tiêu là tránh mất công việc và tránh xử lý trùng gây tác dụng phụ.

## 6. Graceful shutdown và giới hạn thời gian kết thúc

Graceful shutdown cho phép ứng dụng kết thúc có kiểm soát. Khi nhận tín hiệu dừng, ứng dụng nên ngừng nhận request hoặc job mới, hoàn tất công việc đang chạy, flush dữ liệu cần thiết, đóng kết nối và kết thúc tiến trình.

Các thành phần cần thống nhất:

- **Termination signal:** tín hiệu mà nền tảng gửi để yêu cầu tiến trình dừng.
- **Readiness transition:** thời điểm instance ngừng nhận traffic mới.
- **Drain period:** thời gian chờ routing cập nhật và công việc đang chạy kết thúc.
- **Shutdown timeout:** thời gian tối đa dành cho ứng dụng tự kết thúc.
- **Force termination:** hành động cuối cùng nếu tiến trình không thoát trong giới hạn.

Shutdown timeout phải lớn hơn thời gian drain và xử lý công việc bình thường nhưng vẫn có giới hạn để không treo rollout vô thời hạn. Nếu timeout quá ngắn, request và job có thể bị ngắt. Nếu quá dài, node hoặc batch tiếp theo có thể bị giữ lại lâu và làm chậm thay thế.

Không nên dựa vào force kill như cơ chế dừng thông thường. Nó có thể để lại transaction chưa hoàn tất, file tạm, lock hoặc công việc chưa được acknowledge. Nếu buộc phải dùng, cần kiểm tra khả năng phục hồi và đối soát dữ liệu sau đó.

## 7. Bảo đảm phân bố qua fault domain

Một dịch vụ có nhiều replica nhưng tất cả nằm trên cùng host, rack hoặc availability zone vẫn có thể mất toàn bộ khi miền lỗi đó gặp sự cố. Khi thay thế, cần chọn thứ tự sao cho không làm giảm dự phòng ở cùng một fault domain.

Các miền lỗi có thể gồm:

- Host hoặc hypervisor.
- Rack, nguồn điện hoặc switch mạng.
- Availability zone hoặc region.
- Node pool hoặc cụm Kubernetes.
- Storage system hoặc mạng dùng chung.
- Site chính và site dự phòng.

Một số nguyên tắc:

1. Xác định vị trí thực tế của từng replica trước khi chọn mục tiêu.
2. Tránh drain đồng thời nhiều replica cùng host, rack hoặc zone nếu chúng là phần lớn capacity của miền đó.
3. Giữ đủ replica ở các miền lỗi còn lại để chịu được một sự cố độc lập.
4. Chờ replica mới được xác nhận ở miền lỗi mong muốn trước khi thay bản tiếp theo.
5. Xác minh anti-affinity hoặc topology spread vẫn được giữ sau mỗi batch.

Ví dụ, dịch vụ có sáu replica phân bố đều qua ba zone, mỗi zone hai replica. Nếu lần lượt thay cả hai replica trong zone A trước khi tạo bản mới, một sự cố khác tại zone A trong thời gian đó sẽ làm dịch vụ mất toàn bộ capacity của zone này. Có thể thay một replica ở zone A, chờ nó ready và xác nhận phân bố, rồi mới thay replica còn lại hoặc chuyển sang zone khác theo kế hoạch.

Cần lưu ý rằng phân bố theo zone không tự bảo vệ dependency dùng chung. Nếu tất cả replica đều phụ thuộc vào một database đơn hoặc một load balancer đơn, sự cố của dependency đó vẫn có thể làm toàn dịch vụ ngừng hoạt động.

## 8. Thay thế hệ thống stateful và cụm có quorum

Thay replica stateless thường đơn giản hơn vì tiến trình có thể được tạo lại từ artifact và cấu hình. Với workload stateful, thứ tự thay thế còn phải bảo vệ dữ liệu, replication, vai trò leader/follower và quorum.

### Quorum

Một cụm phân tán có thể cần đa số thành viên bỏ phiếu để tiếp tục ra quyết định. Với cụm có N voting members, quorum đa số thường là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Số thành viên có thể mất đồng thời về mặt số học tối đa là N - Q, nhưng thực tế còn phụ thuộc thành viên đang lỗi, witness, topology và thuật toán consensus. Không nên chỉ áp dụng công thức mà bỏ qua trạng thái cụm tại thời điểm thay thế.

Ví dụ, cụm ba thành viên cần quorum hai. Khi thay một node, hai thành viên còn lại phải khỏe và liên lạc được. Chỉ sau khi node mới gia nhập, đồng bộ và trở thành thành viên hợp lệ mới nên thay node tiếp theo. Cụm hai thành viên không có witness thường không chịu được việc mất một thành viên mà vẫn giữ majority.

### Leader và follower

Với cụm có leader, cần chuyển vai trò leader sang thành viên khỏe khác trước khi dừng node hiện tại. Sau khi leader mới được bầu, xác minh replication và khả năng ghi/đọc rồi mới thay node cũ. Không nên dừng nhiều node hoặc thực hiện nhiều lần leadership transfer đồng thời nếu điều đó làm cụm mất quorum.

### Replication và dữ liệu

Trước khi thay stateful replica, kiểm tra:

- Replication lag và trạng thái đồng bộ.
- Snapshot hoặc backup gần nhất, cùng khả năng restore đã kiểm chứng.
- Volume có thể detach/attach an toàn và đúng node.
- Quy trình fencing để node cũ không tiếp tục ghi sau khi quyền sở hữu đã chuyển.
- Khả năng khôi phục transaction hoặc log sau khi node mới khởi chạy.
- Tương thích phiên bản protocol và format dữ liệu giữa node cũ, mới.

Fencing đặc biệt quan trọng khi node cũ mất liên lạc nhưng vẫn có thể truy cập storage. Nếu node mới được cấp quyền ghi trong khi node cũ vẫn hoạt động, có thể xảy ra split-brain hoặc ghi đồng thời. Cần cơ chế bảo đảm chỉ một chủ thể có quyền ghi tại một thời điểm.

### Database và migration

Thay database node không chỉ là thay tiến trình. Cần xét primary/replica role, failover, replication lag, transaction đang chạy và tương thích schema. Nếu rollout ứng dụng cũng thay schema, nên tách các thay đổi và dùng migration tương thích với cả phiên bản cũ lẫn mới trong giai đoạn chuyển tiếp.

## 9. Điều phối thay thế và tránh thao tác đồng thời

Hai pipeline hoặc hai nhóm vận hành có thể cùng thay replica trong một dịch vụ. Nếu không có điều phối, mỗi nhóm có thể rút một bản sao mà không biết nhóm kia cũng đang làm như vậy. Kết quả là số replica khỏe giảm dưới ngưỡng.

Cần dùng một hoặc nhiều cơ chế:

- Lock theo service, cluster, namespace hoặc stateful group.
- Hàng đợi bảo trì để chỉ cho phép một replacement batch tác động cùng nhóm.
- Lease có thời hạn để phục hồi khi runner mất kết nối.
- Kiểm tra lại số replica khỏe ngay trước mỗi lần drain.
- Optimistic concurrency hoặc generation check để phát hiện trạng thái đã đổi.
- Giới hạn số node/replica đồng thời trong mỗi fault domain.

Autoscaler cũng có thể thay đổi số replica trong khi rollout đang diễn ra. Cần xác định ai là bên sở hữu desired replica count, cách phối hợp HPA với deployment controller và cách ngăn scale-down xóa nhầm capacity cần giữ. Tránh tắt autoscaling tùy tiện; nếu cần đóng băng một phạm vi, phải có thời hạn và điều kiện mở lại rõ ràng.

Trong Kubernetes, PodDisruptionBudget (PDB) giới hạn một số gián đoạn tự nguyện được thực hiện qua Eviction API, chẳng hạn drain node. PDB không thay thế chiến lược rolling update của Deployment hoặc StatefulSet: controller rollout dùng các tham số cập nhật như maxUnavailable và maxSurge để điều khiển số Pod thay đổi trong quá trình phát hành. Cần cấu hình và kiểm tra cả hai cơ chế theo đúng loại thao tác, vì PDB không tự bảo đảm một rollout có đủ capacity hoặc không làm giảm số replica ready.

Trước khi bắt đầu batch mới, kiểm tra trạng thái thực tế thay vì chỉ dựa vào log của pipeline. Có thể có replica bị lỗi, node đang drain hoặc thay đổi thủ công xảy ra sau lần kiểm tra trước.

## 10. Xử lý khi bản thay thế không đạt readiness

Nếu bản mới không khởi động, không kết nối được dependency hoặc không đạt readiness, cần dừng thay thế tiếp theo. Không tiếp tục drain bản cũ chỉ để giữ tiến độ pipeline.

Hướng xử lý phụ thuộc chiến lược:

- **Với surge:** giữ các bản cũ đang khỏe, ngừng chuyển traffic sang bản mới, chẩn đoán hoặc xóa bản mới lỗi theo chính sách.
- **Với stop-before-create:** giữ nguyên các replica cũ còn lại, khôi phục bản đã rút bằng phiên bản ổn định nếu có thể và không giảm thêm capacity.
- **Với blue-green:** giữ traffic ở nhóm cũ nếu nhóm mới chưa đạt điều kiện; chỉ chuyển khi checkpoint đã qua.

Cần kiểm tra nguyên nhân theo lớp: artifact và digest, cấu hình/secret, tài nguyên, scheduler, mạng, volume, startup, dependency, readiness và routing. Nếu lỗi đến từ dependency dùng chung, việc restart hàng loạt replica thường không giúp giải quyết nguyên nhân.

### Tiêu chí dừng

Có thể định nghĩa trước các điều kiện buộc dừng:

- Số replica ready thấp hơn minimum healthy.
- Bản mới không đạt readiness trong startup timeout.
- Tỷ lệ lỗi hoặc latency vượt ngưỡng.
- Một fault domain không còn đủ dự phòng.
- Quorum hoặc replication không còn trạng thái an toàn.
- Dependency vượt connection, rate hoặc capacity limit.
- Drain không hoàn tất hoặc tiến trình cũ không thoát trong giới hạn.

Khi dừng, ghi nhận replica đã thay, replica còn lại, traffic đang hướng đến đâu và thao tác nào có thể đã xảy ra. Không chạy lại toàn bộ workflow một cách mù quáng.

## 11. Ví dụ: thay sáu replica API theo từng bước

Một API có sáu replica, phân bố hai replica ở mỗi zone A, B và C. Chính sách yêu cầu tối thiểu bốn replica ready. Mỗi replica có thể xử lý đủ tải bình thường khi còn ít nhất năm replica khỏe; ở mức bốn replica, dịch vụ vẫn hoạt động nhưng không còn nhiều headroom.

Nhóm chọn create-before-stop với max surge bằng một. Trình tự:

| Bước | Hành động | Checkpoint trước khi tiếp tục |
|---|---|---|
| 1 | Ghi baseline và xác minh sáu replica ready | Dependency và service health đạt |
| 2 | Tạo bản mới ở zone A | Bản mới startup và readiness thành công |
| 3 | Xác minh traffic đến bản mới | Error rate và latency trong ngưỡng |
| 4 | Drain và dừng một bản cũ ở zone A | Sáu bản ready, zone A vẫn có hai replica |
| 5 | Lặp lại ở zone B | Bản mới ready trước khi dừng bản cũ |
| 6 | Lặp lại ở zone C | Không zone nào mất toàn bộ replica |
| 7 | Hoàn tất các replica còn lại theo batch | Luôn giữ tối thiểu bốn bản ready |
| 8 | Theo dõi và đối soát | Sáu bản mới ready, traffic và metric ổn định |

Nếu bản mới ở zone B không đạt readiness, nhóm dừng tại checkpoint đó. Sáu replica cũ hoặc mới đang khỏe tiếp tục phục vụ vì bản cũ ở zone B chưa bị drain; không rút thêm replica ở zone C. Nhóm điều tra lỗi và quyết định retry bản mới, phục hồi bản đã thay hoặc tiếp tục bằng một artifact đã sửa.

Trong ví dụ này, minimum healthy là bốn, nhưng nhóm chủ động giữ năm hoặc sáu replica ready trong phần lớn quá trình để còn dự phòng cho một lỗi độc lập. Điều đó giảm nguy cơ vừa thay một replica vừa gặp sự cố ở zone khác.

## 12. Checklist trước, trong và sau thay thế

**Trước khi thay:**

- [ ] Xác định số replica ready thực tế và minimum healthy capacity.
- [ ] Tính max unavailable, max surge và batch size.
- [ ] Xác nhận capacity cho bản cũ và mới cùng tồn tại nếu dùng surge.
- [ ] Kiểm tra tải mà các replica còn lại phải gánh.
- [ ] Xác định zone, rack, host và fault domain của từng replica.
- [ ] Kiểm tra dependency, quorum, replication lag và trạng thái dữ liệu nếu có.
- [ ] Xác định drain timeout, graceful shutdown timeout và điều kiện force termination.
- [ ] Xác nhận không có workflow khác đang thay cùng mục tiêu.
- [ ] Chuẩn bị artifact, cấu hình, secret và phương án rollback.

**Trong khi thay:**

- [ ] Chọn một replica theo thứ tự và giới hạn fault domain.
- [ ] Tạo bản mới trước nếu capacity cho phép.
- [ ] Chờ startup và readiness trước khi chuyển traffic.
- [ ] Xác minh traffic thực tế đến bản mới.
- [ ] Drain request và job trước khi dừng bản cũ.
- [ ] Chỉ tiếp tục khi số replica ready vẫn trên ngưỡng.
- [ ] Theo dõi error rate, latency, saturation và dependency health.
- [ ] Dừng ngay khi quorum, replication hoặc minimum healthy bị đe dọa.

**Sau khi thay:**

- [ ] Xác nhận replica cũ đã dừng và tài nguyên được giải phóng.
- [ ] Xác nhận số replica mới ready và phân bố đúng fault domain.
- [ ] Xác minh routing, service discovery và luồng nghiệp vụ.
- [ ] Kiểm tra connection, queue, replication và dữ liệu nếu có stateful workload.
- [ ] Theo dõi hệ thống trong observation window.
- [ ] Giải phóng lock/lease và khôi phục chính sách autoscaling nếu đã điều chỉnh.
- [ ] Lưu Change ID, artifact digest, thứ tự thay thế và bằng chứng từng checkpoint.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dừng nhiều replica cùng lúc | Số bản sao ready giảm dưới ngưỡng | Giới hạn max unavailable và kiểm tra trước từng batch |
| Chỉ kiểm tra tiến trình đang chạy | Traffic đến replica chưa sẵn sàng | Dùng readiness và kiểm tra chức năng |
| Tạo bản mới nhưng không có surge capacity | Pod/VM mới không thể cấp phát, rollout bị kẹt | Kiểm tra capacity, quota và placement trước |
| Thay toàn bộ replica trong một zone | Mất dự phòng khi zone gặp sự cố | Thay theo fault domain và xác minh topology |
| Drain không chờ routing cập nhật | Request mới vẫn đến replica đang dừng | Chờ propagation và xác minh backend |
| Force kill tiến trình đang xử lý | Mất request, job hoặc transaction | Graceful shutdown, deadline và cơ chế bàn giao |
| Thay nhiều node có quorum đồng thời | Mất majority và ngừng ghi/đọc | Thay từng node, chờ rejoin và catch-up |
| Không fencing node cũ | Split-brain hoặc ghi đồng thời | Đảm bảo quyền sở hữu tài nguyên đơn nhất |
| Hai pipeline cùng thay một dịch vụ | Vượt availability budget | Lock, lease hoặc queue theo mục tiêu |
| Không đối soát sau mỗi batch | Tiếp tục từ trạng thái sai | Kiểm tra trạng thái thực tế trước khi chọn batch kế tiếp |

## 14. Kết nối với rollout và độ tin cậy

Thứ tự thay thế là điểm giao giữa chiến lược rollout, health check, điều phối lưu lượng và vòng đời tiến trình. Readiness xác nhận bản mới có thể nhận traffic; drain bảo đảm bản cũ ngừng nhận công việc mới; graceful shutdown giúp hoàn tất công việc đang chạy; availability budget giới hạn số bản sao có thể ngừng cùng lúc. Với workload stateful, quorum, replication và fencing bổ sung các điều kiện bảo vệ dữ liệu.

Một quy trình thay thế đáng tin cậy luôn kiểm tra trạng thái thật sau mỗi bước. Chỉ thay replica tiếp theo khi bản trước đã được thay thành công, số bản sao phục vụ vẫn trên ngưỡng và các miền lỗi còn đủ dự phòng. Khi bản mới không đạt điều kiện, dừng tại checkpoint, giữ capacity còn khỏe và xử lý nguyên nhân trước khi tiếp tục.

Thay từng bản theo trình tự có kiểm soát giúp tránh việc toàn bộ replica cùng ngừng phục vụ, đồng thời tạo bằng chứng rõ ràng để vận hành, điều tra và khôi phục khi triển khai gặp lỗi.
