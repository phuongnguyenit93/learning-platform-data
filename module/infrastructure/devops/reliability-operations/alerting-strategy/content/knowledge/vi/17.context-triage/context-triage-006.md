# Quy định điều kiện an toàn trước khi khởi động lại hoặc mở rộng

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo vận hành được thiết kế để phản ánh sức khỏe dịch vụ, mức tiêu thụ ngân sách lỗi SLO và ảnh hưởng tới người dùng. Khi cảnh báo kích hoạt, người trực có thể cân nhắc khởi động lại một thành phần hoặc mở rộng số lượng instance để khôi phục năng lực phục vụ. Tuy nhiên, cảnh báo chỉ là tín hiệu cần điều tra; nó không tự động chứng minh rằng restart hay scale là hành động đúng.

Một thao tác có vẻ đơn giản vẫn có thể làm gián đoạn thêm người dùng, xóa dấu vết chẩn đoán, làm mất quorum, tăng tải lên cơ sở dữ liệu hoặc khiến sự cố lan rộng. Vì vậy, mỗi hành động phải đi qua các điều kiện an toàn có thể kiểm chứng, có giới hạn phạm vi và có tiêu chí dừng rõ ràng. Mục tiêu là giảm tác động tới người dùng trong khi giữ cho hệ thống có thể quan sát, kiểm soát và phục hồi.

## 1. Nguyên tắc ra quyết định

- **Bắt đầu từ ảnh hưởng tới người dùng.** Xác định chức năng nào đang lỗi, nhóm người dùng hoặc khu vực nào bị ảnh hưởng, mức độ nghiêm trọng và tốc độ tiêu hao error budget. Một pod không khỏe chưa chắc đồng nghĩa dịch vụ đang mất khả năng phục vụ; ngược lại, mọi pod đều `Ready` cũng không chứng minh trải nghiệm người dùng đang tốt.
- **Chẩn đoán trước khi can thiệp.** Phải có giả thuyết nguyên nhân được hỗ trợ bởi ít nhất một nhóm tín hiệu phù hợp, chẳng hạn độ trễ, tỷ lệ lỗi, lưu lượng, mức bão hòa, tuổi hàng đợi, log và trace. Nếu chưa biết nút thắt nằm ở đâu, hãy thu thập thêm dữ liệu hoặc thực hiện biện pháp giảm tác động ít rủi ro hơn.
- **Chọn thay đổi nhỏ nhất có thể đảo ngược.** Thử trên một instance hoặc một phần lưu lượng trước. Không restart hàng loạt hay tăng replica không giới hạn chỉ vì một cảnh báo đang ở mức nghiêm trọng.
- **Bảo toàn dữ liệu và bằng chứng.** Ghi nhận thời điểm, trạng thái, log, trace, metric, phiên bản triển khai và thao tác gần nhất trước khi thay đổi. Với thành phần có trạng thái, phải xác minh quy trình bảo vệ dữ liệu và tính nhất quán.
- **Một người chịu trách nhiệm điều phối.** Trong sự cố production, người chỉ huy sự cố hoặc người trực có thẩm quyền xác nhận hành động, phạm vi, người thực hiện và điều kiện dừng. Các thay đổi đồng thời phải được phối hợp để tránh hai người cùng tác động lên một hệ thống.

## 2. Xác minh ngữ cảnh của cảnh báo

Trước khi quyết định restart hoặc scale, người trực cần trả lời được các câu hỏi sau.

1. **Cảnh báo còn đúng không?** Kiểm tra thời điểm bắt đầu, thời lượng duy trì, ngưỡng, cửa sổ đánh giá và dữ liệu mới nhất. Loại trừ dữ liệu trễ, thiếu metric, lỗi scrape hoặc cảnh báo đã hết điều kiện nhưng chưa được resolve.
2. **Người dùng đang chịu tác động gì?** Đối chiếu tỷ lệ request thành công, độ trễ ở percentile phù hợp, lỗi theo endpoint hoặc tenant, tính sẵn sàng và SLO. Phân biệt lỗi nội bộ với lỗi thực sự nhìn thấy từ phía người dùng.
3. **Phạm vi ảnh hưởng ở đâu?** Xác định instance, zone, region, phiên bản, nhóm worker, tuyến request và dependency liên quan. Một zone lỗi có thể cần chuyển lưu lượng; một dịch vụ dùng chung bị nghẽn có thể ảnh hưởng nhiều sản phẩm.
4. **Các cảnh báo có cùng nguyên nhân không?** Dùng grouping để xem các tín hiệu cùng dịch vụ hoặc cùng sự cố trong một nhóm. Kiểm tra inhibition để nhận biết cảnh báo phụ thuộc đã được làm im khi cảnh báo nguyên nhân gốc kích hoạt. Không bỏ qua cảnh báo độc lập chỉ vì chúng xuất hiện cùng lúc.
5. **Điều gì vừa thay đổi?** Kiểm tra release, cấu hình, migration, thay đổi hạ tầng, lưu lượng bất thường và thao tác vận hành gần nhất. Nếu sự cố bắt đầu ngay sau một thay đổi, rollback hoặc dừng rollout có thể an toàn hơn restart.

| Tín hiệu cần xem | Câu hỏi chẩn đoán | Rủi ro nếu diễn giải sai |
|---|---|---|
| Tỷ lệ lỗi và độ trễ | Request nào lỗi, ở bước nào, có vượt SLO không? | Restart instance khỏe có thể không tác động tới nguyên nhân ở dependency. |
| CPU, bộ nhớ, I/O, network | Tài nguyên nào thực sự bão hòa và trên phạm vi nào? | CPU thấp không loại trừ nghẽn lock, I/O hoặc chờ dịch vụ bên ngoài. |
| Hàng đợi và thời gian chờ | Backlog tăng do thiếu worker hay do consumer bị dependency chặn? | Thêm worker có thể làm quá tải hệ thống phía sau. |
| Replica và readiness | Có đủ instance khỏe ở từng zone để chịu tải không? | Tổng replica đủ nhưng tập trung ở một zone vẫn có thể tạo điểm lỗi đơn. |
| Dependency | Database, cache, broker và API bên ngoài còn đủ năng lực không? | Scale phía gọi có thể khuếch đại tải lên dependency đang suy yếu. |

Không dùng một ngưỡng CPU, bộ nhớ hay độ trễ chung cho mọi dịch vụ. Ngưỡng cần gắn với đặc tính tải, giới hạn tài nguyên, SLO và hành vi đã quan sát của chính dịch vụ. Nếu cảnh báo chỉ cho biết triệu chứng mà chưa đủ ngữ cảnh, runbook phải hướng dẫn người trực kiểm tra dashboard, log hoặc trace trước khi thay đổi hệ thống.

## 3. Cổng an toàn áp dụng cho cả restart và scale

Chỉ tiếp tục khi các điều kiện liên quan đều đạt. Nếu một điều kiện trọng yếu chưa xác minh được, hãy dừng thao tác và chuyển sang bước thu thập thông tin, giảm lưu lượng hoặc gọi đội sở hữu dịch vụ.

| Điều kiện | Bằng chứng cần có | Khi không đạt |
|---|---|---|
| Có thẩm quyền và phạm vi rõ ràng | Incident ID hoặc ticket, người điều phối, dịch vụ và môi trường đích, số instance hoặc mức scale dự kiến | Không thực hiện thay đổi production ngoài quyền hạn; yêu cầu người có thẩm quyền xác nhận. |
| Có baseline trước thay đổi | Metric, log, trace, replica, phiên bản và thời điểm ghi nhận | Lưu lại dữ liệu chẩn đoán trước; tránh xóa dấu vết khi restart. |
| Đủ năng lực dự phòng | Số instance khỏe, phân bố zone, capacity còn lại và khả năng nhận tải | Không làm giảm thêm số instance phục vụ; khôi phục dự phòng hoặc chuyển tải trước. |
| Dependency có thể chịu thay đổi | Trạng thái database, cache, broker, API, connection pool, quota và giới hạn downstream | Không scale theo chiều làm tăng tải dependency; xử lý hoặc bảo vệ dependency trước. |
| Dữ liệu và trạng thái được bảo vệ | Quy trình drain, checkpoint, replication, quorum, khóa và xử lý giao dịch đang chạy | Dừng; nhờ đội sở hữu thành phần có trạng thái đánh giá quy trình an toàn. |
| Có đường lui và tiêu chí dừng | Ngưỡng dừng, cách ngừng rollout, khôi phục replica hoặc chuyển lưu lượng, người quyết định | Không bắt đầu nếu không thể giới hạn hoặc kiểm soát hậu quả. |
| Có quan sát sau thao tác | Dashboard, cảnh báo, log và người theo dõi trong thời gian đánh giá | Thiết lập quan sát và người trực trước khi thực hiện. |

Các điều kiện phải được đánh giá theo từng dịch vụ. Ví dụ, một API stateless có nhiều replica và readiness probe đáng tin cậy có thể cho phép restart từng instance. Một database có quorum, một broker đang giữ partition hoặc một worker xử lý giao dịch dài cần quy trình chuyên biệt; không được áp dụng máy móc quy trình của API stateless.

## 4. Điều kiện an toàn trước khi khởi động lại

Restart phù hợp khi có bằng chứng một instance hoặc tiến trình bị kẹt, rò rỉ tài nguyên, mất khả năng phục hồi tại chỗ hoặc ở trạng thái lỗi có thể được giải quyết bằng khởi tạo lại. Restart không phải biện pháp mặc định cho mọi cảnh báo.

### 4.1. Các điều kiện phải kiểm tra

- **Xác định đúng đối tượng lỗi.** Có bằng chứng lỗi tập trung ở tiến trình hoặc instance dự kiến restart. So sánh với instance khỏe cùng phiên bản và cùng zone; kiểm tra log, trace, thời điểm bắt đầu lỗi và các lần restart trước đó.
- **Dịch vụ còn đủ dự phòng.** Sau khi loại một instance khỏi phục vụ, số instance khỏe còn lại phải đáp ứng tải dự kiến và chính sách sẵn sàng. Kiểm tra phân bố theo zone, replica tối thiểu, PodDisruptionBudget (nếu chạy Kubernetes) và các thao tác bảo trì đang diễn ra.
- **Có thể ngừng nhận tải một cách có kiểm soát.** Xác minh load balancer hoặc service mesh ngừng gửi request mới tới instance, readiness chuyển trạng thái phù hợp, kết nối đang mở được drain và thời gian graceful shutdown đủ cho request hoặc job đang chạy.
- **Không làm hỏng trạng thái.** Với worker, xác minh job có thể retry an toàn, có cơ chế acknowledgement hoặc checkpoint và thao tác xử lý trùng lặp được kiểm soát. Với database, broker hoặc hệ thống có quorum, tuân thủ thứ tự failover và quy trình của đội sở hữu; không tự ý kill tiến trình hay xóa pod.
- **Không che mất bằng chứng cần thiết.** Thu thập log, trace, heap/thread dump hoặc thông tin chẩn đoán khi cần và khi được phép. Nếu nghi ngờ lỗi dữ liệu hoặc lỗi bảo mật, bảo toàn bằng chứng theo quy trình ứng phó tương ứng.
- **Không có thay đổi khác xung đột.** Kiểm tra rollout, migration, autoscaling, failover và thao tác trực khác. Không đồng thời restart nhiều instance hoặc đổi cấu hình nếu chưa đánh giá tác động kết hợp.

### 4.2. Cách thực hiện có giới hạn

1. Chọn một instance có mức ảnh hưởng thấp, còn đủ replica khỏe và không giữ vai trò đặc biệt như leader hoặc thành viên quorum cần ưu tiên.
2. Ghi lại trạng thái trước thao tác, sau đó drain hoặc chuyển lưu lượng theo runbook. Xác nhận instance đã ngừng nhận tải mới trước khi restart.
3. Restart đúng đối tượng bằng cơ chế chuẩn của nền tảng và đội sở hữu. Với workload được quản lý bởi Kubernetes, phải hiểu `strategy`, `maxUnavailable`, `maxSurge`, readiness probe và PDB trước khi dùng thao tác rollout; lệnh restart rollout không tự đảm bảo mọi cấu hình đều an toàn.
4. Chờ instance khởi động, vượt qua readiness và phục vụ request thực tế. Kiểm tra log khởi động, lỗi, độ trễ, tỷ lệ thành công và tải của dependency.
5. Chỉ tiếp tục với instance kế tiếp khi instance thử nghiệm ổn định trong khoảng quan sát đã quy định cho dịch vụ. Nếu có dấu hiệu xấu đi, dừng phần còn lại và chuyển sang quy trình xử lý sự cố.

### 4.3. Không restart khi

- Chưa xác định được instance hoặc tiến trình gây lỗi, hoặc cảnh báo chủ yếu phản ánh lỗi ở database, broker, DNS, mạng hay API bên ngoài.
- Dịch vụ chỉ còn một instance khỏe, không có khả năng chuyển tải hoặc không có phương án duy trì quorum.
- Instance đang xử lý giao dịch không thể retry, job không có checkpoint, hoặc dữ liệu đang trong quá trình ghi mà quy trình chưa bảo đảm tính nhất quán.
- Tất cả instance cùng lỗi sau một release hoặc cấu hình sai. Restart có thể chỉ làm lỗi lặp lại; cần dừng rollout hoặc rollback thay đổi gây lỗi.
- Có nguy cơ mất bằng chứng quan trọng, hoặc người trực chưa có quyền và chưa liên hệ được người chịu trách nhiệm.

## 5. Điều kiện an toàn trước khi mở rộng năng lực

Scale out phù hợp khi nhu cầu hợp lệ tăng hoặc năng lực xử lý hiện tại không đủ, và nút thắt nằm ở thành phần có thể mở rộng theo chiều ngang. Mục tiêu là tăng thông lượng mà vẫn giữ độ trễ, tỷ lệ lỗi và dependency trong giới hạn an toàn.

### 5.1. Xác nhận đúng nút thắt

- Tải vào tăng hoặc backlog tăng trong khi CPU, bộ nhớ, worker concurrency hay throughput của thành phần xử lý cho thấy thiếu năng lực.
- Các instance hiện tại tương đối đồng nhất về sức khỏe; không phải một instance lỗi đơn lẻ làm sai lệch metric tổng.
- Dependency phía sau còn headroom. Kiểm tra số kết nối database, connection pool, truy vấn chậm, cache hit ratio, broker throughput, quota API và giới hạn rate.
- Tăng replica thực sự tăng năng lực. Nếu bottleneck là lock toàn cục, một shard duy nhất, một volume I/O hoặc một API bên ngoài có quota cố định, thêm replica có thể không giúp.

### 5.2. Xác nhận hạ tầng và cấu hình cho phép scale

- Cluster hoặc nền tảng còn CPU, bộ nhớ, node, địa chỉ IP, volume, network bandwidth và quota cần thiết. Replica mới phải có khả năng được schedule và khởi động.
- Load balancer, service discovery và autoscaler nhận diện instance mới đúng cách. Readiness probe phải chỉ đánh dấu sẵn sàng khi instance thực sự có thể phục vụ.
- Có cấu hình giới hạn dưới và trên, bước tăng, cooldown và cách xử lý khi scale thất bại. Không đặt mục tiêu vượt quá giới hạn đã được kiểm thử hoặc quota của nền tảng.
- Thời gian khởi động, nạp cache, đồng bộ dữ liệu và warm-up được tính vào kế hoạch. Replica mới chưa sẵn sàng không được tính như capacity đang phục vụ.
- Với worker hoặc consumer, tăng số tiến trình phải tương thích với partition, concurrency, thứ tự xử lý và khả năng chống xử lý trùng lặp.

### 5.3. Tăng theo từng bước và đánh giá lại

Ước lượng số replica dựa trên tải đo được và năng lực bền vững của một replica ở mức SLO chấp nhận được. Có thể dùng quan hệ khởi đầu:

\[
N_{\text{target}}=\left\lceil\frac{L_{\text{forecast}}}{C_{\text{safe per replica}}}\right\rceil
\]

Trong đó, \(L_{\text{forecast}}\) là tải cần xử lý trong khoảng thời gian lập kế hoạch; \(C_{\text{safe per replica}}\) là năng lực đã đo hoặc kiểm thử mà vẫn giữ được độ trễ và tỷ lệ lỗi mục tiêu. Đây là ước lượng để lập kế hoạch, không phải lệnh scale tự động. Cần tính thêm dự phòng, phân bố zone, thời gian warm-up và giới hạn dependency theo đặc tính hệ thống.

1. Đặt mức tăng nhỏ trong giới hạn đã phê duyệt, sau đó quan sát số replica thực sự sẵn sàng.
2. Kiểm tra lưu lượng có được phân phối đều không; CPU, bộ nhớ, độ trễ, tỷ lệ lỗi và backlog có cải thiện không.
3. Theo dõi tải downstream, đặc biệt là kết nối database, truy vấn, broker và quota bên ngoài. Chỉ tăng tiếp nếu các thành phần này vẫn trong vùng an toàn.
4. Nếu metric xấu đi, dừng tăng. Giảm về mức ổn định trước đó khi việc giảm replica an toàn, hoặc áp dụng backpressure, rate limit, queueing hay giảm tải theo runbook.

Không scale out chỉ để che lỗi do release, memory leak, retry storm, truy vấn kém hiệu quả hoặc dependency đã quá tải. Trong các trường hợp đó, tăng instance có thể nhân bản lỗi và khuếch đại lưu lượng.

## 6. Chọn hành động theo bằng chứng

| Tình huống đã xác minh | Hướng xử lý ưu tiên | Điều kiện trước khi làm |
|---|---|---|
| Một instance lỗi, các instance khác khỏe và còn đủ capacity | Drain rồi restart riêng instance lỗi | Có thể drain an toàn, không giữ trạng thái độc quyền, còn dự phòng theo zone. |
| Nhu cầu tăng, thành phần xử lý bão hòa, dependency còn headroom | Scale out từng bước | Có quota và hạ tầng, readiness đáng tin cậy, giới hạn scale và stop condition. |
| Độ trễ tăng cùng lúc với database quá tải | Bảo vệ hoặc khôi phục database; giới hạn tải đầu vào nếu cần | Không tăng replica phía gọi nếu điều đó làm tăng kết nối hoặc truy vấn. |
| Nhiều instance lỗi ngay sau release | Dừng rollout hoặc rollback theo quy trình | Xác nhận phiên bản gây lỗi và khả năng rollback an toàn. |
| Metric thiếu, cảnh báo mâu thuẫn hoặc chưa rõ nguyên nhân | Tiếp tục triage, bổ sung quan sát | Không dùng restart/scale như một phép thử mù. |
| Hệ thống có trạng thái, quorum hoặc giao dịch dài | Gọi runbook chuyên biệt và đội sở hữu | Xác minh quorum, replication, checkpoint và thứ tự thao tác. |

## 7. Luồng quyết định và điều kiện dừng

```mermaid
flowchart TD
    A[Cảnh báo kích hoạt] --> B[Xác minh tín hiệu và ảnh hưởng người dùng]
    B --> C[Đối chiếu cảnh báo liên quan, thay đổi gần đây và dependency]
    C --> D{Đã xác định nút thắt và phạm vi?}
    D -- Chưa --> E[Thu thập metric, log, trace; giảm tác động nếu cần]
    E --> B
    D -- Rồi --> F{Restart hay scale giải quyết đúng nguyên nhân?}
    F -- Không --> G[Chọn runbook khác hoặc chuyển cấp]
    F -- Có --> H[Kiểm tra cổng an toàn và quyền thực hiện]
    H --> I{Tất cả điều kiện đạt?}
    I -- Không --> G
    I -- Có --> J[Thực hiện trên phạm vi nhỏ]
    J --> K[Đánh giá SLO, sức khỏe và dependency]
    K --> L{Ổn định trong cửa sổ quan sát?}
    L -- Không --> M[Dừng, khôi phục trạng thái an toàn, chuyển cấp]
    L -- Có --> N[Tiếp tục có kiểm soát và ghi nhận kết quả]
```

**Dừng ngay và đánh giá lại** nếu xuất hiện một trong các dấu hiệu sau:

- Tỷ lệ lỗi, độ trễ hoặc SLO burn tăng rõ rệt sau thay đổi.
- Số instance `Ready` giảm dưới mức dự phòng tối thiểu hoặc một zone mất khả năng phục vụ.
- Database, broker, cache hay API downstream tiến gần giới hạn, tăng lỗi hoặc tăng thời gian chờ.
- Backlog, tuổi message hoặc số request đang chờ tăng nhanh dù đã thêm capacity.
- Replica mới không schedule được, liên tục crash, không vượt readiness hoặc không nhận được lưu lượng đúng cách.
- Có dấu hiệu mất dữ liệu, xử lý trùng lặp, mất quorum hoặc trạng thái không nhất quán.
- Người điều phối yêu cầu dừng, phạm vi thực tế vượt phạm vi được phê duyệt hoặc không còn khả năng quan sát kết quả.

Khi dừng, không tiếp tục lặp lại cùng thao tác với hy vọng kết quả sẽ khác. Giữ nguyên bằng chứng, ngăn thay đổi tiếp theo, đưa hệ thống về trạng thái an toàn theo runbook và chuyển cấp cho đội sở hữu.

## 8. Runbook phải biến điều kiện an toàn thành thao tác kiểm chứng được

Mỗi cảnh báo có thể dẫn tới restart hoặc scale cần liên kết tới runbook cụ thể. Runbook nên có các mục sau:

| Mục | Nội dung cần ghi |
|---|---|
| Nhận diện cảnh báo | Tên alert, severity, service, môi trường, thời lượng, ngưỡng và dashboard. |
| Ý nghĩa đối với người dùng | Chức năng bị ảnh hưởng, SLO liên quan, phạm vi và mức độ tác động. |
| Bằng chứng cần kiểm tra | Query metric, log/trace, replica, dependency, release và thay đổi gần đây. |
| Điều kiện restart | Loại workload, replica tối thiểu, drain, graceful shutdown, bảo vệ trạng thái và thứ tự thao tác. |
| Điều kiện scale | Bottleneck được xác nhận, capacity downstream, quota, giới hạn replica, bước tăng và cooldown. |
| Điều kiện dừng | Ngưỡng lỗi/độ trễ, replica tối thiểu, dependency saturation, backlog và dấu hiệu mất dữ liệu. |
| Khôi phục và chuyển cấp | Cách dừng rollout, khôi phục mức replica hoặc lưu lượng, đội chịu trách nhiệm và kênh liên hệ. |
| Ghi nhận | Người phê duyệt, người thực hiện, thời điểm, phạm vi, trạng thái trước/sau và kết quả đối với SLO. |

Thông tin trong alert nên đủ để người trực bắt đầu triage mà không phải đoán: service, môi trường, severity, tín hiệu vi phạm, cửa sổ thời gian, liên kết dashboard và runbook, cùng nhãn dùng để group theo dịch vụ hoặc sự cố. Inhibition có thể giảm cảnh báo thứ cấp khi nguyên nhân gốc đã được xác định, nhưng không được che các tín hiệu an toàn độc lập như mất quorum, lỗi dữ liệu hoặc cạn capacity.

Nếu tự động hóa restart hoặc scale, chỉ bật khi hành động có giới hạn rõ ràng, idempotent, có cooldown, có giới hạn số lần thử, có kiểm tra dependency và có circuit breaker. Tự động hóa phải từ chối hành động khi không đọc được metric quan trọng, không xác định được trạng thái hiện tại hoặc vượt giới hạn đã phê duyệt. Mọi lần tự động thay đổi phải phát ra sự kiện có thể truy vết và cảnh báo cho đội chịu trách nhiệm.

## 9. Ví dụ: độ trễ API tăng và backlog worker tích tụ

Một cảnh báo page báo p99 của API vượt SLO trong nhiều cửa sổ liên tiếp. Cùng thời điểm, cảnh báo database connection saturation và tuổi message của worker tăng. Alert grouping giúp người trực xem các tín hiệu trong cùng ngữ cảnh; inhibition có thể làm im một số cảnh báo phụ thuộc đã biết, nhưng cảnh báo database vẫn là tín hiệu nguyên nhân cần điều tra.

Người trực kiểm tra trace và thấy request chờ truy vấn database lâu; connection pool gần cạn và truy vấn chậm tăng. CPU của API chưa bão hòa. Trong trường hợp này, restart API có thể chỉ làm mất kết nối đang mở rồi tạo lại một đợt kết nối đồng loạt. Scale API hoặc worker có thể tạo thêm kết nối và truy vấn, khiến database quá tải hơn. Cổng an toàn vì vậy không cho phép hai hành động đó.

Đội trực chuyển sang runbook database: xác định truy vấn hoặc thay đổi gần đây, bảo vệ database bằng giới hạn tải phù hợp, kiểm tra khả năng rollback thay đổi truy vấn và áp dụng backpressure hoặc giảm lưu lượng theo chính sách. Sau khi database phục hồi và còn headroom, nếu metric chứng minh worker vẫn là nút thắt độc lập, đội có thể tăng worker từng bước, theo dõi connection pool và tuổi message sau mỗi bước. Chỉ kết thúc xử lý khi SLO và trải nghiệm người dùng trở lại vùng mục tiêu trong cửa sổ xác nhận đã quy định.

Ví dụ này cho thấy quyết định phải dựa trên quan hệ giữa các thành phần. Một hành động làm giảm tải cục bộ nhưng tăng tải lên dependency có thể khiến sự cố nghiêm trọng hơn.

## 10. Checklist trước khi bấm thực hiện

- [ ] Tôi đã xác minh cảnh báo, SLO và ảnh hưởng thực tế tới người dùng.
- [ ] Tôi hiểu phạm vi, nguyên nhân có khả năng nhất và dependency liên quan.
- [ ] Tôi có bằng chứng rằng restart hoặc scale giải quyết đúng nút thắt.
- [ ] Tôi đã kiểm tra replica khỏe, phân bố zone, capacity dự phòng và các thao tác đang chạy.
- [ ] Tôi đã xác minh an toàn dữ liệu, drain, quorum hoặc checkpoint nếu workload có trạng thái.
- [ ] Tôi đã kiểm tra quota, hạ tầng và headroom của downstream trước khi scale.
- [ ] Phạm vi, mức thay đổi, người chịu trách nhiệm và quyền thực hiện đã rõ.
- [ ] Tôi có dashboard, cửa sổ quan sát, tiêu chí dừng và cách khôi phục.
- [ ] Tôi đã ghi lại trạng thái trước thay đổi và sẽ ghi nhận kết quả sau thay đổi.

Nếu bất kỳ mục trọng yếu nào chưa thể xác minh, chưa thực hiện restart hoặc scale. Hãy tiếp tục triage, giảm tác động theo runbook hoặc chuyển cấp. Chất lượng của chiến lược cảnh báo được thể hiện ở việc người trực nhận ra đúng vấn đề và chọn được hành động an toàn, có thể kiểm chứng, chứ không phải ở số thao tác được thực hiện sau khi alert kích hoạt.
