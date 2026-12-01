# Lập ma trận quyết định và ghi rõ giả định cùng điều kiện loại trừ

> **Chương:** Tiêu chí lựa chọn  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh và thực hành Recreate, Rolling Update, Blue-Green, Canary theo downtime, tài nguyên và rủi ro trên Kubernetes hoặc cloud.

Không có một chiến lược triển khai tốt nhất cho mọi dịch vụ. Recreate có thể là lựa chọn hợp lý khi cửa sổ bảo trì được chấp nhận và hệ thống không thể chạy hai phiên bản cùng lúc. Canary phù hợp khi cần giới hạn lưu lượng ban đầu, nhưng sẽ không giúp ích nếu nhóm không định tuyến được traffic theo trọng số hoặc không quan sát được lỗi theo phiên bản. Blue-Green hỗ trợ chuyển đổi nhanh, song đòi hỏi đủ tài nguyên để duy trì hai môi trường. Rolling Update thường cân bằng tốt giữa mức sẵn sàng và chi phí, với điều kiện hai phiên bản có thể cùng hoạt động trong thời gian chuyển tiếp.

Bài học này xây dựng một ma trận để chọn chiến lược từ các ràng buộc có thể kiểm chứng. Mỗi quyết định phải nêu rõ **giả định đang dựa vào**, **điều kiện khiến một phương án bị loại**, và **bằng chứng cần có trước khi phát hành**.

Sau bài học, người học có thể:

- Chuyển yêu cầu về downtime, tài nguyên và rủi ro thành tiêu chí lựa chọn cụ thể.
- So sánh bốn chiến lược trên cùng một bộ tiêu chí và nhận diện các đánh đổi.
- Lọc phương án bằng điều kiện bắt buộc trước khi chấm điểm ưu tiên.
- Ghi rõ giả định về workload, routing, sức khỏe ứng dụng, dữ liệu và năng lực vận hành.
- Đề xuất chiến lược, phương án dự phòng, cổng kiểm tra và đường rollback có thể diễn tập.

## 1. Xác định đầu vào cho ma trận

Trước khi so sánh, hãy ghi lại yêu cầu của dịch vụ. Tránh dùng các mô tả không đo được như “downtime thấp”, “ít tốn tài nguyên” hoặc “rollback nhanh”.

| Nhóm tiêu chí | Câu hỏi cần trả lời | Ví dụ đầu vào có thể kiểm chứng |
|---|---|---|
| Downtime | Dịch vụ được phép ngừng nhận request trong bao lâu? | Không downtime theo kế hoạch; hoặc cửa sổ bảo trì tối đa 5 phút |
| Tính sẵn sàng | Cần bao nhiêu replica/endpoint khỏe trong suốt rollout? | Luôn duy trì ít nhất 6 endpoint ready |
| Tài nguyên | Có bao nhiêu CPU, memory, node, quota và capacity dự phòng? | Có thể cấp thêm tối đa 20% CPU và memory cho workload |
| Khả năng chạy song song | Phiên bản cũ và mới có thể cùng chạy không? | Cùng đọc được schema và xử lý event trong ít nhất 30 phút |
| Phạm vi phơi nhiễm | Có cần giới hạn nhóm người dùng hoặc tỷ lệ request vào bản mới? | Bắt đầu ở nhóm nội bộ hoặc tối đa 5% request |
| Điều khiển lưu lượng | Nền tảng có hỗ trợ chuyển toàn bộ tuyến, chia traffic theo trọng số hay chọn cohort? | Load balancer hoặc service mesh hỗ trợ route 95/5 |
| Quan sát | Có tách được lỗi và latency theo version không? | Dashboard có nhãn `version`, cảnh báo 5xx, p95 và lỗi nghiệp vụ |
| Khôi phục | Mục tiêu khôi phục là bao lâu và dữ liệu được phép mất bao nhiêu? | RTO 10 phút; RPO theo chính sách dữ liệu của dịch vụ |
| Vận hành | Có người trực, runbook và quyền thay đổi tuyến khi phát hành không? | Có người phê duyệt go/no-go và người thực hiện rollback |

Các con số trong bảng chỉ là ví dụ. Nhóm phát hành phải lấy ngưỡng từ SLO, yêu cầu sản phẩm, năng lực hạ tầng và mức độ quan trọng của dữ liệu.

### 1.1. Phân biệt điều kiện bắt buộc và tiêu chí ưu tiên

**Điều kiện bắt buộc (hard constraint)** là yêu cầu mà phương án phải đáp ứng. Nếu không đáp ứng, loại phương án đó dù điểm tổng có cao đến đâu. Ví dụ: dịch vụ thanh toán không được gián đoạn theo kế hoạch; Blue-Green cần hai môi trường đầy đủ nhưng quota chỉ đủ cho một môi trường; Canary cần chia traffic theo trọng số nhưng gateway hiện tại không hỗ trợ.

**Tiêu chí ưu tiên (preference)** dùng để xếp hạng các phương án còn hợp lệ. Ví dụ: muốn rollback nhanh hơn, giảm chi phí tạm thời, đơn giản hóa thao tác hoặc giảm lượng request tiếp xúc với bản mới.

Không nên cộng điểm để bù cho một điều kiện bắt buộc bị vi phạm. Một phương án không đáp ứng yêu cầu downtime bằng 0 không thể trở thành hợp lệ chỉ vì nó rẻ và dễ vận hành.

## 2. Ma trận so sánh bốn chiến lược

Bảng dưới đây là ma trận định hướng ban đầu. Các nhận định giả định ứng dụng có thể khởi chạy bằng artifact đã đóng gói, có cơ chế kiểm tra sức khỏe và được quản lý bởi nền tảng triển khai phù hợp. Kết quả thực tế phụ thuộc cấu hình, số replica, loại workload, routing và khả năng tương thích dữ liệu.

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Cách chuyển đổi | Dừng bản cũ rồi khởi chạy bản mới | Thay Pod/instance theo từng đợt | Chuẩn bị môi trường mới rồi chuyển tuyến sang đó | Chuyển một phần traffic sang bản mới, tăng dần |
| Downtime | Thường có; phụ thuộc thời gian dừng, khởi động và kiểm tra | Có thể gần bằng 0 nếu còn endpoint khỏe và Pod mới chỉ nhận traffic khi ready | Có thể rất thấp khi tuyến mới sẵn sàng; vẫn có thời gian cập nhật route và xử lý kết nối | Có thể gần bằng 0 nếu stable luôn phục vụ và tuyến canary hoạt động đúng |
| Tài nguyên ứng dụng trong lúc chuyển đổi | Thường không cần giữ đủ hai bộ phiên bản cùng lúc; đổi lại có khoảng không phục vụ | Cần capacity cho Pod mới tăng thêm theo `maxSurge`, trong khi Pod cũ vẫn tồn tại | Thường cần gần hai bộ môi trường ứng dụng đầy đủ trong thời gian giữ cả hai | Cần thêm capacity cho nhóm canary; mức thêm tùy số replica tối thiểu và tải được chuyển |
| Phạm vi tiếp xúc ban đầu | Gần như toàn bộ dịch vụ sau khi bản mới khởi động | Theo số Pod mới được đưa vào Service; không đồng nghĩa tỷ lệ request chính xác | Thường chuyển phần lớn hoặc toàn bộ traffic tại thời điểm cutover | Có thể giới hạn theo trọng số request, nhóm người dùng hoặc cohort |
| Khả năng kiểm soát traffic | Thấp | Trung bình ở cấp Pod; phụ thuộc cách cân bằng tải | Cao với chuyển tuyến toàn bộ; không tự tạo weighted split | Cao nếu có gateway, ingress, service mesh hoặc rollout controller hỗ trợ |
| Điều kiện tương thích phiên bản | Có thể tránh chạy đồng thời nhưng vẫn cần dữ liệu mới tương thích với bản rollback | Bắt buộc xem xét tương thích khi bản cũ và mới cùng phục vụ | Cần tương thích giữa môi trường mới, dữ liệu và đường quay về môi trường cũ | Cần tương thích trong thời gian stable và canary cùng xử lý request, dữ liệu hoặc event |
| Rollback điển hình | Khởi chạy lại artifact cũ; thường có thêm downtime | Đảo rollout về ReplicaSet/Pod template trước | Chuyển route về môi trường cũ còn khỏe | Đưa trọng số canary về 0 hoặc ngừng cohort canary |
| Độ phức tạp vận hành | Thấp đến trung bình | Trung bình | Trung bình đến cao do phải quản lý hai môi trường và cutover | Cao hơn khi cần phân tích metric, quản lý cohort và nhiều bước tăng traffic |
| Phù hợp khi | Chấp nhận cửa sổ bảo trì; khó hoặc không thể chạy song song | Muốn cập nhật tuần tự, có capacity surge và hai phiên bản tương thích | Cần kiểm thử môi trường mới đầy đủ và giữ đường quay về nhanh | Cần giới hạn mức phơi nhiễm và có đủ dữ liệu để đánh giá từng bước |

### 2.1. Cách đọc các đánh đổi

- **Downtime bằng 0 là mục tiêu kiến trúc, không phải lời hứa của tên chiến lược.** Rolling Update vẫn có thể làm gián đoạn nếu readiness sai, mọi Pod cùng lỗi, capacity thiếu hoặc phụ thuộc chung gặp sự cố. Blue-Green và Canary vẫn chịu ảnh hưởng của DNS, load balancer, connection draining, session và các dịch vụ dùng chung.
- **Tài nguyên phải tính cả phần phụ trợ.** Ngoài CPU và memory của Pod, hãy tính quota, node capacity, IP, storage, database connection, cache, queue consumer, license và giới hạn của dịch vụ cloud. Blue-Green có thể gần gấp đôi tài nguyên ứng dụng nhưng không nhất thiết nhân đôi database nếu hai phiên bản dùng chung database.
- **Phần trăm traffic không giới hạn mọi tác động.** Canary 5% request vẫn có thể gây ảnh hưởng lớn nếu bản mới chạy migration, ghi dữ liệu dùng chung, phát event không tương thích hoặc tạo tải bất thường lên database.
- **Rollback mã không đồng nghĩa rollback dữ liệu.** Nếu bản mới đã thay đổi schema, ghi dữ liệu theo định dạng mới hoặc tạo tác dụng phụ bên ngoài, cần kế hoạch tương thích, đối soát, bù trừ hoặc phục hồi dữ liệu riêng.
- **Rolling Update không phải Canary theo trọng số.** Controller thay Pod dần; request được phân phối theo endpoint sẵn sàng và cơ chế cân bằng tải. Muốn bảo đảm tỷ lệ request hoặc cohort cụ thể, cần lớp routing hỗ trợ.

## 3. Giả định và điều kiện loại trừ theo từng chiến lược

Các điều kiện dưới đây giúp nhóm kiểm tra tính khả thi trước khi chọn. “Loại trừ” có nghĩa là phương án không đáp ứng ràng buộc hiện tại; nếu kiến trúc hoặc điều kiện vận hành thay đổi, có thể đánh giá lại.

### 3.1. Recreate

**Giả định cần xác nhận**

- Chủ dịch vụ chấp nhận downtime trong cửa sổ bảo trì đã thông báo.
- Có artifact và cấu hình của phiên bản mới; phiên bản cũ vẫn có thể triển khai lại nếu cần.
- Workload có thể dừng rồi khởi chạy mà không làm mất trạng thái chưa lưu hoặc gây hỏng dữ liệu.
- Thời gian dừng, khởi động, readiness và xác minh sau phát hành nằm trong cửa sổ được phép.
- Migration dữ liệu có kế hoạch phục hồi hoặc bảo đảm phiên bản cũ vẫn chạy được sau thay đổi.

**Loại trừ khi**

- SLO hoặc hợp đồng dịch vụ không cho phép downtime theo kế hoạch.
- Dịch vụ không có phương án xếp hàng request, chuyển sang chế độ bảo trì hoặc thông báo gián đoạn phù hợp.
- Thời gian khởi động, đồng bộ dữ liệu hoặc kiểm tra sức khỏe không thể đáp ứng cửa sổ bảo trì.
- Một lần dừng toàn bộ instance có thể làm mất trạng thái quan trọng mà không có cơ chế lưu hoặc phục hồi.

Recreate thường tiết kiệm tài nguyên chạy song song, nhưng chi phí đó được đổi bằng thời gian ngừng phục vụ. Không chọn chỉ vì cấu hình triển khai đơn giản nếu tác động downtime không được chấp nhận.

### 3.2. Rolling Update

**Giả định cần xác nhận**

- Có đủ replica hoặc capacity để duy trì số endpoint phục vụ tối thiểu trong suốt rollout.
- Phiên bản cũ và mới có thể cùng hoạt động trong giai đoạn chuyển tiếp.
- Readiness probe phản ánh đúng khả năng nhận request; ứng dụng xử lý graceful shutdown và request đang chạy.
- `maxSurge` và `maxUnavailable` được chọn theo capacity, SLO và tốc độ khởi động thực tế.
- Có thể theo dõi tiến độ rollout, dừng khi không đạt điều kiện và đưa template về phiên bản trước.

**Loại trừ khi**

- Hai phiên bản không thể cùng truy cập schema, API, event, lock hoặc tài nguyên độc quyền trong thời gian rollout.
- Không có capacity cho Pod mới và cũng không thể chấp nhận giảm số endpoint phục vụ.
- Workload chỉ có một instance, không thể chạy thêm instance và không có khoảng gián đoạn được phép.
- Readiness không đáng tin cậy hoặc không có cách nhận biết lỗi nghiệp vụ sau khi Pod chuyển sang Ready.

Rolling Update phù hợp với nhiều Deployment stateless. Tuy nhiên, rollout theo Pod không giới hạn chính xác số request đi vào bản mới. Nếu yêu cầu bắt buộc là “không quá 2% request trong 10 phút đầu”, cần cơ chế routing hoặc cohort khác.

### 3.3. Blue-Green

**Giả định cần xác nhận**

- Có thể chạy môi trường blue và green cùng lúc với capacity đủ để phục vụ tải cần thiết.
- Môi trường green có thể được kiểm tra trước khi nhận traffic thật.
- Có cơ chế chuyển tuyến rõ ràng, quan sát được và có thể đưa về blue.
- Blue được giữ hoạt động đủ lâu; dữ liệu, session, cache và kết nối không khiến việc quay lại trở nên không an toàn.
- Hai môi trường có cấu hình, secret, quyền truy cập và phụ thuộc tương đương theo mục tiêu phát hành.

**Loại trừ khi**

- Quota hoặc ngân sách không đủ để duy trì hai bộ ứng dụng cần thiết.
- Một tài nguyên độc quyền chỉ cho phép một phiên bản hoạt động và không thể chuyển quyền an toàn.
- Việc chuyển route không thể thực hiện hoặc không thể xác minh trong thời gian mục tiêu.
- Bản mới tạo dữ liệu mà blue không thể đọc hoặc xử lý, trong khi rollback nhanh là yêu cầu bắt buộc.

Blue-Green cho phép thử green trước khi cutover và có đường quay về tương đối nhanh nếu blue còn khỏe. Tuy nhiên, cutover toàn bộ traffic vẫn có thể làm toàn bộ người dùng gặp lỗi. Muốn chuyển từng phần, phải bổ sung routing theo trọng số hoặc chọn Canary.

### 3.4. Canary

**Giả định cần xác nhận**

- Có thể định tuyến theo trọng số request, nhóm người dùng, header, cookie hoặc cohort.
- Có metric đủ tin cậy và phân biệt stable với canary; metric bao gồm lỗi kỹ thuật và kết quả nghiệp vụ.
- Lưu lượng đủ lớn hoặc thời gian quan sát đủ dài để đánh giá; có quy tắc xử lý khi số mẫu quá ít.
- Có capacity cho canary và có giới hạn để tránh làm quá tải database, queue hoặc phụ thuộc dùng chung.
- Nhóm phát hành có người theo dõi từng cổng, có quyền dừng tăng traffic và đưa canary về 0.

**Loại trừ khi**

- Nền tảng không thể chia traffic hoặc không thể xác định nhóm request thuộc canary.
- Không thể tách metric theo version, hoặc không có chỉ số phản ánh lỗi quan trọng của sản phẩm.
- Lưu lượng quá thấp để phát hiện lỗi trong thời gian cho phép và không có kiểm thử/cohort bổ sung.
- Canary có thể gây tác dụng phụ không thể đảo ngược lên dữ liệu hoặc hệ thống dùng chung trước khi lỗi được phát hiện.
- Không có người hoặc cơ chế tự động đánh giá và dừng rollout trong các bước tăng traffic.

Canary làm giảm lượng request tiếp xúc ban đầu khi các giả định trên đúng. Nó không tự động cô lập database, queue, cache hay các side effect; cần đánh giá phạm vi ảnh hưởng của các thành phần này riêng.

## 4. Quy trình lọc và xếp hạng phương án

Áp dụng theo thứ tự dưới đây để tránh chọn một phương án có điểm số cao nhưng vi phạm ràng buộc bắt buộc.

1. **Ghi yêu cầu không thể thỏa hiệp.** Chốt downtime tối đa, số endpoint tối thiểu, capacity trần, yêu cầu giới hạn traffic, yêu cầu tương thích dữ liệu và RTO/RPO.
2. **Ghi giả định của hệ thống.** Xác nhận loại workload, số replica, cách định tuyến, readiness, trạng thái lưu trong bộ nhớ, schema/API/event và phụ thuộc dùng chung.
3. **Loại phương án vi phạm hard constraint.** Ghi rõ tiêu chí nào bị vi phạm và bằng chứng. Không chấm điểm tiếp cho phương án đã bị loại.
4. **Chấm điểm các phương án còn lại.** Dùng cùng một thang điểm và trọng số cho tất cả; ghi lý do cho từng điểm.
5. **Kiểm tra phương án đứng đầu.** Diễn tập traffic shift, health check, quan sát release, rollback và tình huống dữ liệu không tương thích.
6. **Chốt phương án dự phòng và điều kiện đổi chiến lược.** Ví dụ: nếu gateway chưa hỗ trợ weighted routing, Canary bị loại; có thể dùng Rolling Update nếu yêu cầu chỉ là duy trì availability và chấp nhận phân phối theo Pod.

### 4.1. Mẫu ma trận chấm điểm

Chỉ chấm các phương án đã vượt qua hard constraint. Có thể dùng thang điểm **1–5**, trong đó 1 là rất kém phù hợp và 5 là rất phù hợp với yêu cầu của release. Trọng số là ví dụ để khởi đầu; nhóm cần điều chỉnh theo hệ thống.

| Tiêu chí ưu tiên | Trọng số ví dụ | Điểm 1 | Điểm 3 | Điểm 5 |
|---|---:|---|---|---|
| Đáp ứng downtime | 30% | Không đạt mục tiêu | Đạt với điều kiện vận hành chặt | Đạt ổn định với bằng chứng thử nghiệm |
| Phù hợp capacity | 20% | Vượt quota/capacity | Cần điều chỉnh hoặc giảm tải | Nằm trong headroom đã xác nhận |
| Giới hạn phơi nhiễm | 20% | Khó giới hạn | Giới hạn một phần | Kiểm soát được theo request/cohort cần thiết |
| Khả năng rollback | 20% | Chậm hoặc chưa diễn tập | Có runbook nhưng còn phụ thuộc | Đã diễn tập và đạt RTO, dữ liệu vẫn an toàn |
| Độ đơn giản vận hành | 10% | Vượt năng lực trực vận hành | Cần chuyên gia hoặc thao tác bổ sung | Nhóm hiện tại vận hành thành thạo |

Công thức điểm có trọng số:

```text
Điểm phương án = Σ (trọng số tiêu chí × điểm phù hợp) / Σ trọng số
```

Nếu dùng trọng số theo phần trăm, có thể chia tổng điểm cho 100 để đưa kết quả về thang 1–5. Điểm tổng giúp so sánh các phương án hợp lệ; nó không thay thế phê duyệt rủi ro hoặc bằng chứng kỹ thuật.

### 4.2. Ví dụ minh họa cách lọc

Một API checkout có các yêu cầu sau:

- Không được có downtime theo kế hoạch.
- Capacity dự phòng tối đa khoảng 20% so với tải bình thường.
- Bản mới phải bắt đầu ở mức không quá 5% request trong giai đoạn quan sát đầu.
- Gateway hỗ trợ weighted routing; dashboard có metric theo version và tỷ lệ thanh toán thành công.
- Schema được mở rộng theo cách v1 và v2 cùng đọc được trong giai đoạn rollout.
- Canary có thể chạy với số replica tối thiểu đã được kiểm thử trong giới hạn 20% capacity.

| Phương án | Kết quả lọc | Lý do |
|---|---|---|
| Recreate | Loại | Không đáp ứng yêu cầu không downtime |
| Rolling Update | Chưa đáp ứng đầy đủ | Có thể duy trì availability nhưng không bảo đảm giới hạn 5% request đầu vào bản mới |
| Blue-Green | Loại trong giả định này | Hai môi trường đầy đủ vượt capacity dự phòng 20% |
| Canary | Giữ lại để đánh giá | Có weighted routing, metric theo version, schema tương thích và đủ capacity cho canary nhỏ |

Canary là phương án phù hợp nhất trong các giả định đã nêu. Trước khi go-live, nhóm vẫn phải kiểm tra rằng 5% request không gây tải vượt mức lên database và các tác dụng phụ của giao dịch có thể được đối soát. Nếu gateway mất khả năng weighted routing hoặc metric nghiệp vụ không đáng tin cậy, giả định lựa chọn không còn đúng và phải đánh giá lại.

## 5. Điều kiện loại trừ cần kiểm tra xuyên suốt

Một số vấn đề không thuộc riêng chiến lược nào. Chúng có thể khiến cả bốn phương án chưa đủ an toàn để phát hành.

### 5.1. Tương thích dữ liệu và hợp đồng giữa phiên bản

Trước rollout, lập danh sách thay đổi đối với database schema, API, message/event, cache key và cấu hình. Nếu bản cũ và mới cùng tồn tại, cả hai phải xử lý được dữ liệu hoặc message phát sinh trong giai đoạn đó.

Với schema, cân nhắc quy trình **expand–migrate–contract**:

1. **Expand:** thêm cấu trúc mới theo cách tương thích ngược; giữ trường cũ trong giai đoạn chuyển tiếp.
2. **Migrate:** triển khai code hiểu định dạng cũ và mới; backfill theo lô, kiểm tra kết quả và đối soát khi cần.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn phiên bản hoặc consumer nào cần dùng và cửa sổ rollback đã kết thúc.

Nếu v2 ngừng ghi cột mà v1 cần đọc, rollback ứng dụng về v1 có thể hiển thị dữ liệu sai. Trong tình huống đó, “có lệnh rollback” không phải bằng chứng phục hồi. Cần giữ tương thích, chuẩn bị chuyển đổi ngược, hoặc chọn kế hoạch phục hồi dữ liệu riêng.

### 5.2. Health check và quan sát release

Mỗi chiến lược cần có tín hiệu để biết bản mới thực sự phục vụ đúng:

- **Startup probe:** cho phép ứng dụng có thời gian khởi động; tránh liveness/readiness đánh giá quá sớm.
- **Readiness probe:** chỉ đưa Pod vào endpoint phục vụ khi ứng dụng sẵn sàng nhận request.
- **Liveness probe:** phát hiện tiến trình cần khởi động lại; không dùng nó để thay thế kiểm tra nghiệp vụ.
- **Metric theo version:** tách request, 5xx, timeout và latency p95/p99 giữa stable và bản mới.
- **Metric nghiệp vụ:** tỷ lệ thanh toán thành công, đơn hàng trùng, số giao dịch bị từ chối hoặc sai lệch đối soát.
- **Metric phụ thuộc:** database connection/lock, queue lag, cache error, upstream latency và saturation.

Đặt sẵn ngưỡng tiếp tục, dừng và rollback. Nếu chưa đủ số mẫu hoặc metric không thể phân biệt phiên bản, giữ nguyên giai đoạn hiện tại và thu thập thêm bằng chứng; không tự động tăng traffic chỉ vì đã hết thời gian chờ.

### 5.3. Capacity và giới hạn nền tảng

Capacity phải được tính tại thời điểm tải cao, không chỉ theo mức trung bình. Kiểm tra:

- CPU, memory, node allocatable, pod quota, autoscaling limit và khả năng schedule Pod mới.
- Storage, IP, load balancer target, connection pool, database throughput và queue consumer.
- Tải tăng thêm khi hai phiên bản cùng chạy hoặc khi canary nhận traffic.
- Thời gian scale-up và khả năng capacity thực sự sẵn sàng trước khi rollout cần dùng.

Nếu Blue-Green vượt quota hoặc Rolling Update không thể tạo Pod surge, phương án đó không khả thi với cấu hình hiện tại. Có thể thay đổi quota, tăng capacity, giảm số replica tạm thời nếu SLO cho phép, hoặc chọn chiến lược khác; mọi thay đổi phải được đánh giá lại với ràng buộc availability.

## 6. Áp dụng trên Kubernetes và cloud

Các đoạn cấu hình dưới đây minh họa cơ chế cần có để lựa chọn được thực thi. Chúng không phải manifest hoàn chỉnh cho production; cần thay tên, image, namespace, probe và chính sách theo hệ thống thực tế.

### 6.1. Recreate và Rolling Update trong Deployment

Recreate dừng các Pod thuộc phiên bản cũ trước khi tạo Pod mới:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v2
```

Chỉ dùng cấu hình này khi downtime được chấp nhận. Recreate không tạo ra một khoảng chuyển đổi không gián đoạn.

Rolling Update cho phép giới hạn Pod được thêm và Pod có thể unavailable:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Ví dụ này yêu cầu capacity cho thêm một Pod và cố giữ đủ số Pod available theo replica mong muốn. `maxUnavailable: 0` không bảo đảm ứng dụng không lỗi; Pod mới phải trở nên Ready, node phải có tài nguyên và các phụ thuộc phải hoạt động.

Theo dõi và rollback Deployment:

```bash
kubectl -n prod rollout status deployment/api --timeout=5m
kubectl -n prod get deployment api
kubectl -n prod get pods -l app=api
kubectl -n prod rollout history deployment/api
kubectl -n prod rollout undo deployment/api
kubectl -n prod rollout status deployment/api --timeout=5m
```

`rollout undo` khởi tạo rollout về template trước đó. Sau lệnh vẫn phải xác nhận Pod, endpoint, metric và dữ liệu; đây không phải thao tác hoàn tác mọi thay đổi bên ngoài Deployment.

### 6.2. Blue-Green bằng Service selector

Giả sử hai Deployment có cùng nhãn `app: api` và nhãn track khác nhau. Service ban đầu chọn blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Sau khi kiểm tra green bằng route nội bộ hoặc endpoint thử nghiệm, đổi `track: blue` thành `track: green` để chuyển tuyến. Nếu cần quay lại và blue vẫn tương thích dữ liệu, đổi selector về `track: blue`.

Service selector chọn tập endpoint phù hợp; nó không phân phối theo tỷ lệ 95/5. Thời gian cutover còn phụ thuộc cập nhật EndpointSlice, load balancer, connection draining, session và cache DNS.

### 6.3. Canary bằng weighted routing

Kubernetes Service thông thường không cung cấp weighted routing theo request. Cần ingress controller, API gateway, service mesh hoặc rollout controller có hỗ trợ. Ví dụ Istio VirtualService chuyển 95% request đến stable và 5% đến canary:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: api-rollout
spec:
  hosts:
    - api.example.com
  http:
    - route:
        - destination:
            host: api-stable
          weight: 95
        - destination:
            host: api-canary
          weight: 5
```

Cấu hình giả định cluster đã cài Istio và có các Service đích. Trọng số là mục tiêu phân phối trên request được route; không đồng nghĩa đúng 5% người dùng riêng biệt trong mọi khoảng thời gian ngắn.

Quy trình tăng traffic mẫu: 1% → 5% → 20% → 50% → 100%. Mỗi bước chỉ tăng khi đủ số mẫu, metric kỹ thuật và nghiệp vụ nằm trong ngưỡng, không có cảnh báo chưa giải thích và capacity vẫn an toàn. Khi cần dừng, đưa trọng số canary về 0, xác nhận stable nhận traffic, sau đó kiểm tra dữ liệu hoặc giao dịch canary đã xử lý.

### 6.4. Ánh xạ sang cloud

Trên nền tảng cloud, cùng nguyên tắc có thể được thực hiện bằng các thành phần tương ứng:

| Mục tiêu | Cơ chế cloud thường gặp | Điều cần xác minh |
|---|---|---|
| Recreate | Dừng task/instance cũ rồi khởi chạy task/instance mới | Thời gian không có backend khỏe và cơ chế bảo trì |
| Rolling Update | Rolling deployment của container service hoặc instance group | Minimum healthy capacity, surge, health check và rollback |
| Blue-Green | Hai target group/backend pool hoặc hai environment, sau đó chuyển listener/route | Health check, connection draining, giữ môi trường cũ và thời gian chuyển tuyến |
| Canary | Weighted target, traffic splitting, progressive delivery hoặc cohort routing | Tỷ lệ thực tế, metric theo version, điều kiện dừng và khả năng đưa weight về 0 |

Tên dịch vụ và hành vi chi tiết khác nhau theo nhà cung cấp. Khi lập ma trận, ghi tên cơ chế thực tế và giới hạn cấu hình của nền tảng đang dùng; không suy ra khả năng weighted routing chỉ từ việc có load balancer.

## 7. Mẫu quyết định để đưa vào release plan

Ghi lại quyết định trong một bản ngắn có thể được người trực và người phê duyệt sử dụng khi phát hành.

| Trường | Nội dung cần điền |
|---|---|
| Dịch vụ và phiên bản | Tên dịch vụ, version hiện tại và version mới |
| Mục tiêu release | Thay đổi chức năng, schema, API, event hoặc cấu hình |
| Downtime tối đa | Số giây/phút được phép và nguồn yêu cầu |
| Capacity | Headroom CPU/memory, replica, quota và phụ thuộc |
| Điều kiện tương thích | Bản cũ/mới cùng chạy được với dữ liệu và contract nào |
| Hard constraint | Các yêu cầu bắt buộc và phương án bị loại |
| Chiến lược được chọn | Recreate, Rolling Update, Blue-Green hoặc Canary |
| Giả định | Các điều kiện cần đúng để quyết định còn hợp lệ |
| Release gate | Readiness, metric, số mẫu, thời gian quan sát và ngưỡng dừng |
| Rollback | Người quyết định, thao tác, thời gian mục tiêu và xác minh sau rollback |
| Dữ liệu | Cách xử lý write đã phát sinh, migration, đối soát hoặc bù trừ |
| Phương án dự phòng | Cách triển khai khác nếu một giả định không còn đúng |

Ví dụ điều kiện đổi quyết định: “Chọn Canary với bước đầu 5% vì gateway hỗ trợ weighted routing và dashboard phân tách metric theo version. Nếu không thể xác nhận routing weight hoặc metric nghiệp vụ checkout bị thiếu, dừng tăng traffic; chuyển sang kiểm thử nội bộ và đánh giá lại Rolling Update hoặc Blue-Green theo capacity.”

## 8. Bài thực hành: lập và kiểm chứng ma trận

Thực hành trên staging hoặc môi trường lab có traffic giả lập. Không dùng lỗi cố ý gây mất dữ liệu thật.

1. **Mô tả workload:** chọn một API stateless, một worker xử lý queue hoặc một dịch vụ có trạng thái. Ghi số replica, peak traffic, phụ thuộc và cách lưu trạng thái.
2. **Đặt ràng buộc:** ghi downtime tối đa, capacity dự phòng, mức phơi nhiễm ban đầu, RTO/RPO và các thay đổi dữ liệu.
3. **Lập ma trận:** điền mức đáp ứng của bốn chiến lược; tách hard constraint khỏi tiêu chí ưu tiên.
4. **Ghi giả định và loại trừ:** với từng phương án, ghi ít nhất hai giả định cần xác minh và một điều kiện khiến phương án bị loại.
5. **Chọn phương án:** chấm điểm các phương án còn hợp lệ; giải thích vì sao phương án đứng đầu phù hợp với yêu cầu release.
6. **Thực thi thử:** cấu hình health check, chuyển traffic hoặc rollout theo chiến lược đã chọn; quan sát request, Pod, metric version và phụ thuộc.
7. **Diễn tập rollback:** tạo tín hiệu lỗi có kiểm soát, dừng rollout hoặc chuyển traffic về stable; đo thời gian thực tế và xác minh dữ liệu.
8. **Cập nhật quyết định:** nếu một giả định sai, cập nhật ma trận và nêu phương án thay thế.

Bảng kết quả lab:

| Nội dung | Kết quả ghi nhận |
|---|---|
| Downtime mục tiêu / thực đo | … |
| Capacity dự phòng / đỉnh sử dụng | … |
| Tỷ lệ request vào bản mới | … |
| Số request lỗi và latency theo version | … |
| Tín hiệu nghiệp vụ được kiểm tra | … |
| Giả định đã xác minh | … |
| Điều kiện loại trừ đã gặp | … |
| Thời gian từ phát hiện đến dừng rollout | … |
| Thời gian rollback và xác nhận ổn định | … |
| Tác động dữ liệu còn cần xử lý | … |

**Tiêu chí hoàn thành:** người học giải thích được phương án được chọn và các phương án bị loại bằng ràng buộc đo được; nêu rõ giả định về capacity, routing, health check và dữ liệu; trình bày được bằng chứng quan sát release; và chứng minh đường rollback đã được kiểm thử hoặc chỉ ra phần chưa thể khôi phục.

## 9. Checklist trước khi chốt chiến lược

- [ ] Downtime tối đa và yêu cầu availability đã được xác nhận với chủ dịch vụ.
- [ ] Capacity đã tính cả surge, hai môi trường, database, queue và quota liên quan.
- [ ] Đã xác định có cần chạy đồng thời phiên bản cũ và mới hay không.
- [ ] API, schema, event, cache và dữ liệu ghi mới đã được kiểm tra tương thích.
- [ ] Đã xác nhận nền tảng hỗ trợ kiểu traffic shift mà chiến lược yêu cầu.
- [ ] Readiness, liveness, startup probe và graceful shutdown phù hợp với workload.
- [ ] Metric kỹ thuật và nghiệp vụ có thể phân biệt bản phát hành mới.
- [ ] Hard constraint và điều kiện loại trừ đã được ghi rõ.
- [ ] Các phương án còn hợp lệ đã được chấm trên cùng tiêu chí và trọng số.
- [ ] Đã có release gate, người trực, runbook và điều kiện dừng.
- [ ] Rollback đã được diễn tập; dữ liệu và side effect có phương án xử lý riêng.
- [ ] Giả định và phương án dự phòng được ghi trong release plan.

**Nguyên tắc quyết định:** trước hết chọn phương án đáp ứng tất cả điều kiện bắt buộc; sau đó mới tối ưu downtime, tài nguyên, mức phơi nhiễm và độ phức tạp vận hành. Một ma trận tốt phải cho người khác biết quyết định dựa trên giả định nào, điều gì sẽ làm quyết định mất hiệu lực và bằng chứng nào cho phép tiếp tục phát hành.
