# Ưu tiên cảnh báo ảnh hưởng lớn trong sự cố diện rộng

Khi một sự cố diện rộng xảy ra, hệ thống giám sát có thể phát ra hàng trăm hoặc hàng nghìn cảnh báo trong vài phút. Một database không phản hồi có thể khiến API timeout, worker retry, queue backlog tăng, health check thất bại và nhiều dịch vụ phụ thuộc cùng báo lỗi. Người trực lúc này phải xử lý hai vấn đề đồng thời: khôi phục dịch vụ và giữ cho luồng thông tin đủ rõ để đội ngũ biết việc nào cần làm trước.

Số lượng cảnh báo không phản ánh trực tiếp mức độ nghiêm trọng. Mười cảnh báo về cùng một triệu chứng có thể bắt nguồn từ một lỗi duy nhất; một cảnh báo về luồng thanh toán hoặc đăng nhập có thể đại diện cho tác động rất lớn dù chỉ xuất hiện một lần. Ưu tiên đúng đòi hỏi kết hợp phạm vi ảnh hưởng, mức độ nghiêm trọng, tốc độ diễn biến, SLO, độ tin cậy của tín hiệu và khả năng hành động.

Bài học này thuộc phạm vi **DEVOPS_ALERTING_STRATEGY**: thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Người học sẽ thực hành phân loại cảnh báo trong bão, nhận diện tín hiệu gốc và triệu chứng dây chuyền, dùng grouping và inhibition để giảm nhiễu, định tuyến tới đội trực, điều phối phản ứng và kiểm thử toàn bộ đường truyền cảnh báo.

Sau bài học, người học có thể:

- Xác định cảnh báo đại diện cho ảnh hưởng người dùng lớn nhất trong một đợt alert storm.
- Phân biệt cảnh báo nguyên nhân, cảnh báo triệu chứng, cảnh báo mất quan sát và cảnh báo trùng lặp.
- Xếp thứ tự ưu tiên theo phạm vi, mức độ, tốc độ vi phạm SLO và thời gian còn lại trước khi tác động lan rộng.
- Gom nhóm, ức chế và định tuyến cảnh báo mà không che khuất tín hiệu quan trọng.
- Tổ chức vai trò điều phối, mitigation, điều tra và liên lạc trong sự cố diện rộng.
- Viết runbook và kiểm thử tình huống bão cảnh báo từ lúc metric phát sinh tới khi dịch vụ phục hồi.

## 1. Bão cảnh báo là gì?

Bão cảnh báo (*alert storm*) là tình trạng nhiều cảnh báo phát sinh dồn dập trong một khoảng thời gian ngắn, thường do một sự cố chung, một thay đổi lưu lượng hoặc lỗi trong chính hệ thống giám sát. Bão có thể làm quá tải người trực, che khuất cảnh báo quan trọng, tạo nhiều công việc trùng lặp và làm chậm quyết định giảm tác động.

Một chuỗi sự cố thường gặp:

1. Database chính bắt đầu phản hồi chậm.
2. API chờ database lâu hơn, latency và timeout tăng.
3. Worker không hoàn tất job đúng hạn, retry làm số request tăng.
4. Queue backlog và tuổi message cũ nhất tăng.
5. Health check của nhiều service thất bại, autoscaler tạo thêm replica.
6. Nhiều alert theo từng service, pod, endpoint và queue cùng firing.

Nếu xử lý từng alert như một incident độc lập, đội trực có thể khởi động lại nhiều service trong khi database vẫn đang quá tải. Việc restart đồng loạt còn tạo connection storm, khiến nguyên nhân ban đầu nặng hơn.

### Các nguồn tạo ra bão cảnh báo

- **Một lỗi lan qua dependency:** một thành phần nền lỗi khiến nhiều dịch vụ phụ thuộc cùng phát cảnh báo.
- **Tải tăng đột biến:** lưu lượng, batch hoặc sự kiện đến vượt năng lực xử lý.
- **Thay đổi triển khai:** release hoặc cấu hình mới tạo lỗi trên nhiều instance.
- **Mất một failure domain:** một vùng, cluster, network path hoặc availability zone gặp sự cố.
- **Cảnh báo thiết kế kém:** ngưỡng quá nhạy, thiếu thời gian duy trì, label không phù hợp, alert theo từng instance hoặc retry thông báo quá thường xuyên.
- **Mất telemetry:** exporter, collector hoặc pipeline giám sát bị lỗi, tạo cảnh báo thiếu dữ liệu và làm người trực mất khả năng quan sát.

Không phải mọi bão đều có một nguyên nhân duy nhất. Một sự cố hạ tầng có thể đồng thời kích hoạt lỗi ứng dụng và làm hỏng một phần hệ thống giám sát. Vì vậy, cần xác định cả trạng thái dịch vụ lẫn độ tin cậy của dữ liệu quan sát.

## 2. Nguyên tắc ưu tiên: tác động trước, số lượng sau

Khi nhiều cảnh báo cùng xuất hiện, hãy bắt đầu bằng câu hỏi: **Người dùng hoặc hoạt động kinh doanh nào đang bị tổn hại nhiều nhất ngay lúc này?** Sau đó mới xem cảnh báo nào giúp giải thích hoặc giảm tác động đó.

Một cảnh báo quan trọng thường có các thuộc tính:

- Liên quan tới hành trình nghiệp vụ thiết yếu như đăng nhập, tìm kiếm, thanh toán, tạo đơn hoặc truy cập dữ liệu.
- Ảnh hưởng tới nhiều người dùng, nhiều tenant, nhiều vùng hoặc một nhóm khách hàng có mức độ quan trọng cao.
- Tỷ lệ lỗi, latency hoặc availability đang vượt SLO.
- Error budget đang bị tiêu thụ nhanh hoặc thời gian còn lại trước khi vi phạm SLA rất ngắn.
- Tác động đang lan rộng hoặc có nguy cơ không thể phục hồi tự động.
- Có hành động cụ thể mà đội trực có thể thực hiện hoặc chuyển cấp ngay.

Một cảnh báo CPU cao ở một pod có thể chỉ là tín hiệu điều tra. Một cảnh báo tỷ lệ thanh toán thất bại tăng trên toàn vùng thường cần ưu tiên cao hơn vì nó trực tiếp phản ánh kết quả người dùng. Nếu CPU cao là nguyên nhân khiến thanh toán thất bại, cảnh báo CPU vẫn có giá trị chẩn đoán nhưng không nên chiếm vị trí ưu tiên cao hơn cảnh báo tác động.

### Phân biệt mức độ nghiêm trọng và độ ưu tiên

**Severity** mô tả mức độ nghiêm trọng của điều kiện được phát hiện theo chính sách cảnh báo. **Priority** là thứ tự công việc cần xử lý trong bối cảnh hiện tại, có xét đến nhiều incident và nguồn lực đang có.

Ví dụ, hai cảnh báo đều có severity page. Một cảnh báo ảnh hưởng toàn bộ luồng đăng nhập ở nhiều vùng; cảnh báo còn lại ảnh hưởng một job báo cáo nội bộ có thể chạy lại sau. Khi nguồn lực hạn chế, incident đăng nhập được ưu tiên trước, dù cả hai đều cần được tiếp nhận.

Không hạ severity chỉ để làm dashboard bớt đỏ. Hãy giữ phân loại kỹ thuật chính xác và dùng incident priority để điều phối công việc. Việc giảm thông báo trùng lặp cần dựa trên grouping/inhibition có chủ đích.

## 3. Đánh giá tác động theo nhiều chiều

Không có một con số duy nhất mô tả đầy đủ tác động. Người trực nên đánh giá ít nhất các chiều sau:

| Chiều đánh giá | Câu hỏi | Ví dụ tín hiệu |
|---|---|---|
| Phạm vi người dùng | Bao nhiêu người dùng, tenant hoặc tổ chức bị ảnh hưởng? | Tỷ lệ request lỗi, số tenant lỗi, số phiên hoạt động |
| Hành trình nghiệp vụ | Chức năng nào bị gián đoạn? Có đường thay thế không? | Login success, checkout success, đơn hàng hoàn tất |
| Mức độ lỗi | Người dùng bị chậm, thất bại một phần hay không thể sử dụng? | Availability, error rate, latency p95/p99 |
| Phạm vi địa lý/hạ tầng | Một instance, một vùng hay toàn hệ thống? | Region, cluster, zone, shard |
| Thời gian | Sự cố kéo dài bao lâu và đang tăng nhanh không? | Duration, rate of change, incident timeline |
| SLO/SLA | Ngân sách lỗi đang bị tiêu thụ thế nào? | Burn rate, error budget remaining |
| Khả năng phục hồi | Có failover, retry an toàn hoặc biện pháp giảm tải đã kiểm chứng không? | Health của replica, queue drain rate, runbook |
| Độ tin cậy tín hiệu | Alert có được xác nhận bởi nguồn độc lập không? | Synthetic check, business metric, logs/traces |

Phạm vi lớn không phải lúc nào cũng đồng nghĩa severity cao nhất. Một lỗi trên toàn bộ dashboard nội bộ có thể ít nghiêm trọng hơn lỗi chỉ ảnh hưởng một nhóm nhỏ nhưng làm mất dữ liệu hoặc chặn giao dịch không thể khôi phục. Hãy xét cả mức độ tổn hại và khả năng phục hồi.

### Xác định blast radius

Blast radius là phạm vi mà một lỗi có thể ảnh hưởng. Để ước lượng nhanh:

1. Xác định service hoặc dependency đầu tiên có tín hiệu bất thường.
2. Xem các service downstream và luồng nghiệp vụ phụ thuộc.
3. So sánh theo region, zone, cluster, tenant, phiên bản và loại request.
4. Tìm vùng hoặc nhóm người dùng vẫn hoạt động bình thường làm đối chứng.
5. Kiểm tra xem lỗi có lan rộng theo thời gian hay tập trung ở một failure domain.

Không suy ra blast radius chỉ từ số pod hoặc số alert. Một pod có thể xử lý phần lớn lưu lượng của một tenant; nhiều pod có thể cùng báo lỗi do một probe sai trong khi request thật vẫn hoạt động.

### Dùng tín hiệu người dùng và SLI

Ưu tiên các chỉ số phản ánh kết quả:

- Availability hoặc tỷ lệ request thành công của endpoint quan trọng.
- Tỷ lệ giao dịch hoàn tất, thanh toán thành công hoặc đăng nhập thành công.
- Latency ở percentile phù hợp với trải nghiệm người dùng.
- Tỷ lệ job hoàn tất đúng hạn và tuổi của công việc tồn đọng.
- Tỷ lệ dữ liệu được xử lý đúng, không trùng lặp và không thất lạc.

Các chỉ số hạ tầng như CPU, memory, connection count, queue depth và network errors giúp giải thích cơ chế. Chúng cần được ghép với SLI để xác định ưu tiên. Một queue depth tăng có thể chưa phải sự cố nếu tốc độ xử lý vẫn cao hơn tốc độ đến và tuổi message còn nằm trong SLA; ngược lại, queue depth nhỏ nhưng message quan trọng đã quá hạn có thể gây tác động lớn.

## 4. Sử dụng SLO và error budget để xếp thứ tự

SLO định nghĩa mục tiêu độ tin cậy trong một cửa sổ thời gian. Error budget là tỷ lệ lỗi được phép trong cửa sổ đó. Burn rate cho biết hệ thống đang tiêu thụ ngân sách lỗi nhanh hơn tốc độ cho phép bao nhiêu lần.

Với SLO availability 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát được là 1%, burn rate xấp xỉ 10 lần tốc độ ngân sách. Đây là dấu hiệu cần đánh giá khẩn cấp, nhưng vẫn cần kiểm tra cửa sổ thời gian, số lượng request và luồng nghiệp vụ có liên quan.

### Không chỉ nhìn burn rate tức thời

- Cửa sổ ngắn phát hiện sự cố đang tăng nhanh và cần phản ứng ngay.
- Cửa sổ dài xác nhận tác động có kéo dài đủ lâu để tiêu thụ đáng kể error budget không.
- Traffic volume giúp tránh kết luận quá mức từ vài request lỗi trong thời điểm lưu lượng thấp.
- Các SLO khác nhau có thể có mức ưu tiên khác nhau; SLO của thanh toán hoặc đăng nhập có thể quan trọng hơn một tác vụ nội bộ có thể chạy bù.

Ví dụ cách đọc:

| Tín hiệu | Diễn giải | Phản ứng |
|---|---|---|
| Burn rate tăng mạnh trên cửa sổ ngắn, tỷ lệ request đủ lớn, luồng thiết yếu lỗi | Sự cố đang diễn ra và tiêu thụ nhanh ngân sách | Page, xác nhận blast radius và chọn mitigation |
| Burn rate trung bình kéo dài, backlog tăng nhưng chưa có lỗi trực tiếp | Rủi ro vi phạm SLO/SLA trong tương lai gần | Tạo incident hoặc cảnh báo ưu tiên cao tùy chính sách, điều tra capacity |
| Burn rate cao nhưng chỉ có vài request trong traffic rất thấp | Có thể là mẫu nhỏ hoặc vấn đề thật trên luồng ít lưu lượng | Xác minh bằng synthetic check và business event; không bỏ qua chỉ vì mẫu nhỏ |
| Burn rate thấp nhưng một thao tác dữ liệu quan trọng bị mất hoặc sai | Tỷ lệ lỗi tổng thể không thể hiện mức tổn hại | Nâng ưu tiên theo tác động dữ liệu và khả năng khôi phục |

Ngưỡng burn rate phải được thiết kế theo SLO và cửa sổ đánh giá của dịch vụ. Không sao chép một bộ ngưỡng duy nhất cho mọi service.

## 5. Phân loại cảnh báo trong một alert storm

Trong bão cảnh báo, hãy gom cảnh báo thành các nhóm có ý nghĩa vận hành:

1. **Cảnh báo tác động trực tiếp:** user journey thất bại, availability giảm, latency vượt SLO hoặc dữ liệu không thể truy cập.
2. **Cảnh báo dependency/nguồn gốc:** database, network, queue, identity provider hoặc dịch vụ nền đang lỗi.
3. **Cảnh báo triệu chứng dây chuyền:** nhiều API timeout, worker retry, pod restart, queue backlog tăng.
4. **Cảnh báo năng lực và xu hướng:** saturation, pool gần đầy, disk sắp cạn hoặc replication lag tăng.
5. **Cảnh báo mất quan sát:** exporter down, scrape failure, log pipeline hoặc alert delivery gặp lỗi.
6. **Cảnh báo trùng lặp hoặc nhiễu:** cùng fingerprint lặp lại, nhiều instance báo cùng một điều kiện hoặc ngưỡng không còn phù hợp.

### Tìm tín hiệu nguyên nhân và tín hiệu hậu quả

Một cảnh báo nguyên nhân thường có thể giải thích nhiều triệu chứng downstream, nhưng không phải lúc nào alert xuất hiện sớm nhất cũng là nguyên nhân. Hãy kết hợp:

- Thứ tự thời gian: tín hiệu nào bắt đầu trước?
- Quan hệ phụ thuộc: thành phần nào nằm upstream của các service lỗi?
- Phạm vi: những service nào cùng lỗi trong một vùng hoặc cluster?
- Bằng chứng độc lập: synthetic test, business metric, trace và database telemetry có cùng chỉ về một hướng không?
- Phép kiểm chứng: nếu giả thuyết đúng, thay đổi hoặc failover có kiểm soát sẽ làm những chỉ số nào cải thiện?

Đừng tự động coi alert đầu tiên là root cause. Một probe có thể báo lỗi sớm vì cấu hình sai; một lỗi dữ liệu có thể xuất hiện trước khi metric hạ tầng thay đổi. Kết luận cần bằng chứng.

### Xác nhận tín hiệu mất quan sát

Khi telemetry bị mất, trạng thái không xác định không đồng nghĩa với khỏe mạnh. Hãy có alert riêng cho:

- Target scrape down hoặc exporter không phản hồi.
- Khoảng trống dữ liệu bất thường ở metric thiết yếu.
- Pipeline log/trace bị trễ hoặc không nhận dữ liệu.
- Alertmanager hoặc notification receiver không gửi được thông báo.
- Synthetic check không chạy hoặc kết quả không được cập nhật.

Nếu không thể xác nhận tình trạng dịch vụ, hãy thông báo rõ mức độ bất định và kiểm tra qua nguồn độc lập như health endpoint, synthetic transaction hoặc hệ thống của dependency.

## 6. Ma trận ưu tiên cho sự cố diện rộng

Ma trận sau là hướng dẫn ra quyết định. Severity và priority thực tế cần được điều chỉnh theo chính sách incident của tổ chức.

| Priority | Dấu hiệu điển hình | Hành động |
|---|---|---|
| P0 – Khẩn cấp diện rộng | Luồng nghiệp vụ cốt lõi ngừng hoạt động trên nhiều vùng; nguy cơ mất dữ liệu hoặc ảnh hưởng an toàn; SLO burn rất nhanh | Kích hoạt incident command, page đội liên quan, mitigation ngay và cập nhật trạng thái liên tục |
| P1 – Ảnh hưởng lớn | Một vùng hoặc nhóm người dùng lớn bị lỗi; chức năng quan trọng suy giảm; backlog có nguy cơ vượt SLA | Giao owner rõ ràng, xử lý ưu tiên cao, theo dõi SLO và escalation nếu không giảm |
| P2 – Ảnh hưởng giới hạn | Một nhóm workload hoặc tenant bị ảnh hưởng, có workaround; chưa có dấu hiệu lan rộng | Tạo việc xử lý có thời hạn, điều tra và theo dõi ngưỡng nâng cấp |
| P3 – Bất thường cần theo dõi | Chỉ số lệch baseline nhưng chưa thấy ảnh hưởng hoặc có thể là nhiễu | Ghi nhận, kiểm tra chất lượng tín hiệu và cải thiện rule nếu cần |

P0/P1 không được quyết định chỉ bằng số lượng alert. Một lỗi nhỏ về phạm vi nhưng không thể khôi phục dữ liệu có thể cần ưu tiên cao hơn một lỗi rộng nhưng có fallback an toàn. Khi có nhiều P0/P1 đồng thời, incident commander cần phân bổ nguồn lực dựa trên tác động, thời gian và khả năng giảm thiểu.

### Bảng so sánh ví dụ

| Cảnh báo | Phạm vi và tác động | Ưu tiên tương đối |
|---|---|---|
| Tỷ lệ thanh toán thất bại tăng trên toàn vùng chính | Nhiều người dùng không hoàn tất giao dịch, SLO burn nhanh | Rất cao |
| Database replica báo CPU cao nhưng read traffic vẫn đáp ứng SLO | Tín hiệu hạ tầng, chưa có tác động xác nhận | Theo dõi/điều tra |
| Một queue xử lý email nội bộ tồn đọng nhưng còn trong SLA | Tác vụ có thể trễ nhưng chưa ảnh hưởng luồng cốt lõi | Trung bình hoặc thấp |
| Dịch vụ đăng nhập lỗi ở một tenant lớn nhưng có đường dự phòng | Phạm vi hẹp hơn nhưng ảnh hưởng trực tiếp tới nhóm người dùng lớn | Cao, tùy workaround và cam kết |
| Exporter của một cluster mất dữ liệu | Không xác định được tình trạng cluster | Cần khôi phục quan sát và xác minh độc lập |

### Ghi rõ lý do ưu tiên

Mỗi incident ưu tiên cao nên có một câu tóm tắt có thể kiểm chứng:

> P1: Checkout tại region-a có 18% request thất bại trong 10 phút, ảnh hưởng nhiều tenant; burn rate SLO thanh toán vượt ngưỡng page. Database payment đang tăng lock wait. Owner: đội Payments; cần xác nhận failover trước khi chuyển traffic.

Thông tin này giúp người nhận hiểu tác động, bằng chứng, thành phần liên quan và hành động tiếp theo. Tránh mô tả chỉ bằng tên alert như “HighCPU” hoặc “ServiceDown”.

## 7. Quy trình triage khi hàng trăm cảnh báo cùng firing

### Bước 1: Xác nhận có sự cố thật

Kiểm tra một số tín hiệu độc lập: SLI, synthetic check, business event và metric nguồn. Xác định khoảng thời gian bắt đầu, vùng và luồng nghiệp vụ bị ảnh hưởng. Nếu chỉ có một cảnh báo từ một exporter, kiểm tra khả năng lỗi telemetry trước khi kết luận dịch vụ ngừng hoạt động.

### Bước 2: Tạo một incident chính và chọn người điều phối

Nếu nhiều alert có cùng thời điểm, dependency và phạm vi, hãy gom vào một incident chính. Chỉ định incident commander hoặc người điều phối. Người này giữ timeline, xác định ưu tiên, phân công và quyết định lúc nào cần escalation. Không để mọi người tự xử lý từng alert mà không chia sẻ trạng thái.

### Bước 3: Lập danh sách ảnh hưởng và nhóm cảnh báo

Nhóm alert theo service, dependency, region, cluster, tenant hoặc luồng nghiệp vụ tùy cách chúng phản ánh cùng một failure domain. Tạo một danh sách ngắn:

- Hành trình người dùng bị ảnh hưởng.
- SLI/SLO đang vi phạm.
- Dependency nghi ngờ và bằng chứng hiện có.
- Alert gốc, alert triệu chứng và alert mất quan sát.
- Đội sở hữu và người đang xử lý.

### Bước 4: Chọn việc cần làm ngay

Ưu tiên theo thứ tự:

1. Ngăn tác động nghiêm trọng hoặc không thể đảo ngược như mất dữ liệu, giao dịch sai hoặc gián đoạn toàn bộ luồng cốt lõi.
2. Khôi phục một hành trình thiết yếu có phạm vi ảnh hưởng lớn và SLO burn nhanh.
3. Ngăn lỗi lan sang service hoặc region khác.
4. Giảm backlog có thể vượt SLA hoặc gây hiệu ứng dây chuyền.
5. Điều tra các bất thường chưa có tác động xác nhận và xử lý alert nhiễu sau khi có kiểm soát.

Thứ tự này có thể thay đổi nếu một sự cố có nguy cơ mất dữ liệu hoặc an toàn cao hơn. Hãy ghi lại lý do khi đổi ưu tiên.

### Bước 5: Phân công song song

Không giao cho nhiều người cùng thực hiện một thay đổi production. Chia vai trò để tránh xung đột:

| Vai trò | Công việc |
|---|---|
| Incident commander | Giữ mục tiêu chung, ưu tiên, owner, timeline và escalation |
| Triage lead | Gom alert, dựng dependency map và tổng hợp bằng chứng |
| Mitigation owner | Thực hiện một thay đổi có kiểm soát, đo kết quả và báo trạng thái |
| Investigation owner | Kiểm tra giả thuyết, log, trace, metric và thay đổi gần đây |
| Communications lead | Cập nhật cho nhóm liên quan và người dùng theo quy trình |

Ở đội nhỏ, một người có thể kiêm nhiệm. Tuy nhiên, phải nói rõ ai đang sở hữu hành động production và ai có quyền quyết định thay đổi tiếp theo.

### Bước 6: Đo tác động sau mỗi hành động

Chọn trước các chỉ số xác nhận phục hồi: tỷ lệ thành công, latency, error budget burn, queue age, throughput, số tenant bị ảnh hưởng và trạng thái dữ liệu. So sánh trước/sau trên cùng cửa sổ và kiểm tra dependency. Nếu một metric cải thiện nhưng SLI người dùng chưa phục hồi, incident vẫn đang mở.

### Bước 7: Duy trì nhịp cập nhật

Thông báo ngắn nên nêu: tình trạng hiện tại, phạm vi ảnh hưởng, việc đang làm, rủi ro hoặc điều chưa biết, người phụ trách và thời điểm cập nhật tiếp theo. Không phát tán mọi alert thô vào kênh thông báo chung. Dùng một bản tóm tắt incident đã được điều phối.

## 8. Grouping, deduplication và inhibition

### Grouping

Grouping gom nhiều alert liên quan thành một nhóm thông báo. Khóa nhóm phải phản ánh một sự cố mà cùng một người hoặc đội có thể xử lý. Ví dụ:

- Nhóm theo cluster và service khi nhiều replica của cùng service lỗi.
- Nhóm theo database khi nhiều ứng dụng cùng chờ một database.
- Nhóm theo region và user journey khi ảnh hưởng tập trung theo vùng.
- Nhóm theo incident key khi hệ thống upstream cung cấp mã sự cố chung.

Nếu group chỉ theo severity, các service không liên quan có thể bị gom vào một thông báo quá rộng. Nếu group theo instance, người trực có thể nhận hàng trăm thông báo cho cùng một lỗi. Hãy thử nghiệm khóa nhóm với các mẫu alert thực tế.

### Deduplication

Deduplication nhận diện những alert có cùng fingerprint hoặc cùng nhãn định danh. Nó ngăn thông báo lặp lại cho cùng một trạng thái đang firing. Dedup không thay thế grouping: nhiều alert khác fingerprint vẫn có thể thuộc cùng một incident.

### Inhibition

Inhibition tạm ức chế thông báo của một alert khi một alert khác có quan hệ nguyên nhân và mức độ ưu tiên cao hơn đang firing. Ví dụ, cảnh báo nhiều API không kết nối được database có thể bị ức chế khi cảnh báo database-unreachable đã xác nhận cùng cluster.

Điều kiện inhibition cần chặt chẽ:

- Phải có nhãn chung đủ chính xác như cluster, database hoặc region.
- Alert nguồn phải đại diện cho tình trạng đã được xác nhận.
- Không ức chế cảnh báo user impact hoặc data integrity nếu chúng cung cấp thông tin cần thiết.
- Phải kiểm tra hành vi khi alert nguồn resolve, mất dữ liệu hoặc chỉ còn một phần failure domain.
- Người trực vẫn có thể tra cứu các alert bị ức chế trong hệ thống giám sát.

Inhibition chỉ giảm thông báo; nó không sửa trạng thái service và không xóa alert khỏi dữ liệu quan sát.

### Ví dụ cấu hình Alertmanager

Đoạn cấu hình minh họa cách gom theo cluster và service, sau đó ức chế alert cấp thấp khi alert cấp cao hơn cùng database và cluster đã firing. Tên label và receiver phải được thay bằng quy ước thật của tổ chức.

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, cluster, service]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
    - matchers:
        - severity="ticket"
      receiver: team-ticket

inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
    target_matchers:
      - category="database-dependent"
      - severity="warning"
    equal: [cluster, database]
~~~

Đây là ví dụ khởi điểm, không phải cấu hình dùng trực tiếp. Cần xác nhận phiên bản Alertmanager, matcher syntax, nhãn thực tế và thứ tự route. Nếu alert database không có label cluster/database chính xác, inhibition có thể không hoạt động hoặc che nhầm một failure domain khác.

## 9. Định tuyến và nội dung cảnh báo

Một cảnh báo ưu tiên cao phải tới đúng đội trực và giúp họ bắt đầu công việc mà không phải đoán.

Thông tin nên có:

- Tên service, môi trường, region/cluster và hành trình nghiệp vụ.
- Mô tả triệu chứng cùng thời điểm bắt đầu.
- Tỷ lệ lỗi, latency, phạm vi người dùng hoặc tenant bị ảnh hưởng.
- SLO liên quan và burn rate/cửa sổ đo nếu có.
- Dependency nghi ngờ và mức độ chắc chắn của giả thuyết.
- Dashboard, truy vấn hoặc trace để xác minh.
- Runbook và đội sở hữu.
- Hành động đầu tiên an toàn hoặc điều kiện escalation.

Ví dụ annotation:

~~~yaml
labels:
  service: checkout
  team: payments-oncall
  severity: page
  category: user-impact
  region: region-a
annotations:
  summary: "Tỷ lệ checkout thất bại tăng tại region-a"
  impact: "18% request checkout thất bại trong 10 phút; nhiều tenant bị ảnh hưởng"
  slo: "checkout-availability"
  dashboard_url: "https://monitoring.example/d/checkout"
  runbook_url: "https://runbooks.example/checkout-region-impact"
~~~

Ví dụ trên dùng dữ liệu giả định. Không đưa URL mẫu vào cấu hình production. Nội dung alert phải được cập nhật từ metric hoặc hệ thống incident thực tế; không hardcode một tỷ lệ ảnh hưởng thay đổi theo thời gian.

### Routing theo ownership và impact

Routing nên dựa trên service/team owner đã được quản lý tập trung. Một sự cố có thể cần page đội database và đội ứng dụng, nhưng phải xác định ai điều phối và ai thực hiện mitigation. Nếu đội nhận cảnh báo không sở hữu dependency hoặc không có quyền hành động, cần có escalation rõ ràng.

Phân biệt các kênh:

- Page cho sự cố cần phản ứng ngay ngoài giờ hoặc có tác động lớn đang diễn ra.
- Ticket cho vấn đề cần xử lý trong giờ làm việc hoặc chưa cần phản ứng tức thời.
- Chat/notification để chia sẻ trạng thái và phối hợp, không thay thế page khi cần xác nhận tiếp nhận.
- Dashboard để xem xu hướng và điều tra; nó không tự đảm bảo có người chịu trách nhiệm.

## 10. Runbook ưu tiên cảnh báo diện rộng

Runbook phải có các bước rõ ràng, tiêu chí dừng, cách xác nhận phục hồi và điều kiện chuyển cấp.

### Trong 5 phút đầu

1. Xác nhận tác động bằng SLI, synthetic check hoặc business event.
2. Tạo incident chính và chỉ định incident commander.
3. Xác định user journey, region, tenant và dependency đang lỗi.
4. Gom alert trùng lặp; giữ các cảnh báo tác động trực tiếp và cảnh báo mất telemetry.
5. Chọn một hành động giảm tác động có thể kiểm chứng, phân công owner.
6. Thông báo phạm vi ảnh hưởng và thời điểm cập nhật tiếp theo.

### Khi sự cố lan rộng

1. So sánh các region/failure domain để xác định phạm vi và vùng còn khỏe.
2. Kiểm tra dependency graph, thay đổi gần đây và lưu lượng bất thường.
3. Tránh restart hoặc scale hàng loạt khi chưa hiểu tác động lên dependency.
4. Nếu failover hoặc chuyển traffic, xác minh capacity, dữ liệu và khả năng quay lui.
5. Hạn chế retry hoặc admission nếu chúng đang khuếch đại tải.
6. Cập nhật incident priority khi blast radius hoặc SLO thay đổi.

### Khi bão cảnh báo do một dependency

1. Xác nhận dependency bằng tín hiệu độc lập và kiểm tra owner.
2. Nhóm các triệu chứng theo dependency và failure domain.
3. Dùng inhibition cho alert thứ cấp đã được giải thích, nhưng giữ tín hiệu user impact.
4. Định tuyến một incident chính tới đội dependency và đội dịch vụ bị ảnh hưởng.
5. Đo các SLI downstream sau từng hành động; không đóng incident chỉ vì dependency đã healthy.

### Khi telemetry không đáng tin cậy

1. Xác nhận collector/exporter và notification pipeline.
2. Dùng synthetic transaction, health endpoint hoặc nguồn quan sát độc lập.
3. Đánh dấu rõ trạng thái dịch vụ là chưa xác định nếu thiếu bằng chứng.
4. Khôi phục telemetry quan trọng và kiểm tra alert delivery end-to-end.
5. Không tắt cảnh báo chỉ vì chúng đang tạo nhiều thông báo; thay đổi phải có owner và điều kiện quay lại.

## 11. Ví dụ: database lỗi gây bão cảnh báo nhiều dịch vụ

Một database dùng chung cho checkout, inventory và order processing bắt đầu tăng lock wait. Trong ba phút, hệ thống nhận được:

- Checkout latency p99 vượt SLO và tỷ lệ thanh toán thất bại tăng.
- Inventory API timeout ở một số request.
- Worker order processing retry liên tục.
- Queue age tăng và job SLA bị đe dọa.
- Nhiều pod báo readiness failure.
- Database active sessions và lock wait tăng.

Nếu ưu tiên theo số alert, người trực có thể bắt đầu restart pod vì đây là nhóm cảnh báo nhiều nhất. Tuy nhiên, tín hiệu user impact cho thấy checkout đang thất bại, còn lock telemetry chỉ ra database là dependency chung.

**Triage:** incident commander tạo một incident chính, gắn các alert theo database và failure domain. Đội Payments kiểm tra checkout SLI; đội Database tìm blocker và lock graph; đội Data kiểm tra batch và retry. Alert readiness lặp lại được gom nhóm. Các cảnh báo downstream warning có thể bị inhibition khi database blocker đã được xác nhận, nhưng cảnh báo checkout user impact vẫn được giữ.

**Mitigation:** đội dữ liệu tạm dừng nhận batch không thiết yếu theo runbook; đội database phối hợp chủ sở hữu transaction để giải phóng blocker an toàn. Đội ứng dụng giới hạn retry để tránh tăng tải. Sau từng hành động, kiểm tra checkout success rate, inventory latency, queue age và database lock wait.

**Xác nhận phục hồi:** database không còn blocker, checkout success rate trở về baseline, queue age bắt đầu giảm và job SLA được đáp ứng. Readiness alert tự resolve nhưng incident chỉ đóng sau khi các luồng nghiệp vụ và dữ liệu được xác minh.

**Điều tra sau sự cố:** xác định transaction nào giữ lock, vì sao batch giữ transaction lâu, tại sao retry không có giới hạn và vì sao cảnh báo user impact tới sau cảnh báo hạ tầng. Tạo hành động cụ thể cho query/transaction, retry policy, SLO alert và diễn tập runbook.

## 12. Ví dụ: một vùng lỗi nhưng các vùng khác vẫn hoạt động

Một network path tại region-a gặp sự cố. Các service trong vùng này báo timeout, trong khi region-b và region-c vẫn khỏe. Tổng tỷ lệ lỗi toàn hệ thống chỉ tăng nhẹ vì phần lớn traffic vẫn được phục vụ.

Nếu chỉ xem aggregate availability, cảnh báo có thể không page. Người trực cần xem SLI theo region và phân khúc người dùng. Nếu một nhóm tenant lớn hoặc luồng thiết yếu bị ảnh hưởng, incident có thể cần P1 dù tỷ lệ lỗi toàn cầu thấp.

Đội trực xác nhận region-a có synthetic check thất bại và business transaction không hoàn tất. Họ đánh giá capacity còn lại trước khi chuyển traffic sang region khác, kiểm tra dữ liệu và dependency liên vùng, sau đó chuyển một phần lưu lượng theo từng bước. Sau mỗi bước, theo dõi saturation tại region nhận traffic và tỷ lệ thành công theo tenant.

Bài học: aggregate có thể che khuất một failure domain. Cảnh báo và dashboard cần hỗ trợ phân rã theo region, tenant hoặc user journey khi các phân khúc có ý nghĩa vận hành khác nhau.

## 13. Kiểm thử khả năng chịu bão cảnh báo

Kiểm thử không chỉ xác nhận một rule firing. Nó phải xác nhận đội trực nhận đúng thông tin, cảnh báo được nhóm hợp lý, inhibition không che mất tín hiệu quan trọng và runbook có thể dùng được.

### Kịch bản kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Một dependency lỗi làm 50 service downstream phát alert | Các alert được gom theo dependency/failure domain; có incident chính và owner |
| Một user journey cốt lõi lỗi nhưng chỉ có một alert | Alert vẫn có priority cao dựa trên user impact và SLO |
| Nhiều instance cùng firing cùng một fingerprint | Dedup ngăn gửi thông báo lặp không cần thiết |
| Database unavailable và các API downstream timeout | Inhibition giảm alert thứ cấp nhưng giữ cảnh báo tác động người dùng |
| Một region lỗi, các region khác khỏe | Dashboard và alert thể hiện rõ blast radius theo region |
| Exporter ngừng scrape | Alert mất telemetry phát hiện được; trạng thái service không bị coi là healthy |
| Alert page không được ack | Escalation chuyển tới đội/người dự phòng theo chính sách |
| Mitigation đã chạy nhưng queue backlog chưa giảm | Incident vẫn mở; cảnh báo phục hồi chưa được xác nhận |
| Một alert bị silence trong thời gian sự cố | Silence có owner, lý do, thời hạn và không làm mất theo dõi user impact |

### Đo chất lượng phản ứng

Theo dõi:

- Thời gian từ tín hiệu đầu tiên tới lúc xác nhận incident.
- Thời gian từ incident tới lúc có owner và người điều phối.
- Thời gian tới mitigation đầu tiên.
- Thời gian phục hồi SLI/SLO và thời gian backlog trở lại SLA.
- Số thông báo trùng lặp trên mỗi incident.
- Tỷ lệ alert page không có hành động rõ ràng hoặc không có owner.
- Số lần inhibition/silence làm chậm phát hiện tác động độc lập.
- Tỷ lệ kiểm thử runbook thành công và thời gian thực hiện.

Không dùng số alert bị giảm làm thước đo duy nhất. Một hệ thống có thể ít thông báo hơn vì đã ức chế quá rộng, khiến đội trực không thấy sự cố quan trọng.

## 14. Những sai lầm thường gặp

- **Ưu tiên alert có số lượng lớn nhất:** một nhóm alert lặp lại có thể chỉ là triệu chứng của một dependency; xem user impact và blast radius trước.
- **Ưu tiên theo severity tĩnh:** severity không phản ánh bối cảnh khi nhiều incident xảy ra cùng lúc; dùng incident priority và ghi rõ lý do.
- **Chỉ nhìn metric tổng hợp:** lỗi ở một region hoặc tenant có thể bị che khuất; phân rã theo failure domain có ý nghĩa.
- **Coi alert đầu tiên là nguyên nhân gốc:** xác minh bằng timeline, dependency graph và dữ liệu độc lập.
- **Inhibit quá rộng:** có thể che mất lỗi độc lập hoặc cảnh báo user impact; giới hạn theo nhãn và kiểm thử.
- **Silence không thời hạn:** làm mất cảnh báo sau sự cố; mọi silence cần owner, lý do và thời hạn.
- **Restart hoặc scale mọi thứ cùng lúc:** có thể tạo tải mới lên dependency đang lỗi và làm mất khả năng xác định thay đổi có hiệu quả.
- **Không có incident commander:** nhiều đội thực hiện các thay đổi xung đột, timeline và thông tin bị phân mảnh.
- **Thông báo quá nhiều chi tiết thô:** kênh incident bị ngập alert; dùng một bản tóm tắt có trạng thái, tác động, owner và bước tiếp theo.
- **Đóng incident khi alert resolve:** điều kiện rule hết firing không chứng minh người dùng đã phục hồi hoặc backlog đã được xử lý.
- **Không kiểm thử đường truyền:** alert có thể firing nhưng receiver, escalation hoặc runbook không hoạt động.

## 15. Checklist cho incident commander và người trực

### Khi bắt đầu alert storm

- [ ] Xác nhận sự cố bằng ít nhất một tín hiệu tác động hoặc nguồn quan sát độc lập.
- [ ] Xác định user journey, region, tenant và failure domain bị ảnh hưởng.
- [ ] Tạo incident chính và chỉ định incident commander.
- [ ] Xác định SLO, burn rate, backlog và tốc độ lan rộng.
- [ ] Gom alert nguyên nhân, triệu chứng, mất telemetry và alert trùng lặp.
- [ ] Chọn owner cho mitigation, investigation và communications.

### Khi ưu tiên và giảm tác động

- [ ] Ưu tiên theo tác động, mức độ, urgency và khả năng phục hồi.
- [ ] Giữ cảnh báo user impact và data integrity cần thiết.
- [ ] Kiểm tra capacity trước failover, scale hoặc chuyển traffic.
- [ ] Kiểm soát retry, batch và admission nếu chúng khuếch đại tải.
- [ ] Mỗi thay đổi có owner, phạm vi, tiêu chí thành công và điều kiện dừng.
- [ ] Đo lại SLI/SLO, backlog và trạng thái dữ liệu sau hành động.

### Khi kết thúc

- [ ] Các hành trình người dùng quan trọng đã được xác minh phục hồi.
- [ ] Backlog và job SLA trở lại mức chấp nhận được.
- [ ] Telemetry và notification pipeline hoạt động bình thường.
- [ ] Silence/inhibition tạm thời đã được rà soát và hết hạn đúng lúc.
- [ ] Timeline, quyết định ưu tiên và tác động đã được ghi lại.
- [ ] Hành động phòng ngừa có owner và thời hạn.

## 16. Tự kiểm tra

**Tình huống A:** có 80 alert readiness failure từ nhiều pod, nhưng một alert checkout cho biết tỷ lệ giao dịch thất bại 15% trên toàn vùng. Bạn ưu tiên việc nào?

Trả lời mong đợi: ưu tiên incident checkout vì đây là tín hiệu user impact trực tiếp; gom readiness alert theo service/cluster và điều tra dependency chung. Không để số lượng readiness alert lấn át tín hiệu nghiệp vụ.

**Tình huống B:** DatabaseUnavailable đang firing, nhiều alert API timeout xuất hiện. Có nên ức chế tất cả alert API không?

Trả lời mong đợi: chỉ ức chế các cảnh báo thứ cấp đã được giải thích trong cùng cluster/database và vẫn giữ tín hiệu user impact, data integrity hoặc failure domain độc lập.

**Tình huống C:** SLO availability toàn cầu vẫn đạt, nhưng một region có synthetic check thất bại và tenant lớn không thể đăng nhập. Có nên chờ global SLO vi phạm?

Trả lời mong đợi: không. Phân tích theo region và tenant, xác định cam kết nghiệp vụ và blast radius. Aggregate toàn cầu không được che giấu tác động nghiêm trọng ở một phân khúc.

**Tình huống D:** sau failover, alert database đã resolve nhưng latency ở region nhận traffic tăng và queue age vẫn cao. Incident có thể đóng không?

Trả lời mong đợi: chưa. Xác minh capacity của vùng nhận traffic, SLI người dùng, backlog và SLA. Alert nguồn resolve không đồng nghĩa toàn bộ tác động đã được khắc phục.

## Kết luận

Trong sự cố diện rộng, ưu tiên đúng giúp đội trực tập trung vào những hành động giảm thiệt hại lớn nhất. Hãy bắt đầu từ user impact, blast radius và SLO; phân biệt tín hiệu nguyên nhân với triệu chứng; gom và ức chế cảnh báo có kiểm soát; chỉ định người điều phối và owner cho từng hành động. Sau mỗi mitigation, đo lại trải nghiệm người dùng, backlog và tính toàn vẹn dữ liệu. Một chiến lược cảnh báo tốt không chỉ phát hiện nhiều điều bất thường, mà còn giúp con người nhận ra điều gì quan trọng nhất và hành động có trật tự khi áp lực tăng cao.
