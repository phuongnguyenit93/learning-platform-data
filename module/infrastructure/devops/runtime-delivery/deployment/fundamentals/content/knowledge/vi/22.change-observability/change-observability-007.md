# Mục tiêu mức dịch vụ và điều kiện chấp nhận rủi ro

Một bản triển khai có thể hoàn tất mà dịch vụ vẫn trở nên chậm hơn, lỗi nhiều hơn hoặc không còn đáp ứng nhu cầu của người dùng. Vì vậy, trạng thái “deploy thành công” không đủ để quyết định một thay đổi có an toàn hay không. Đội vận hành cần đo chất lượng dịch vụ bằng các chỉ số gắn với trải nghiệm người dùng, đặt mục tiêu mức dịch vụ rõ ràng và dùng các mục tiêu đó làm điều kiện để tiếp tục, tạm dừng hoặc chấp nhận rủi ro của một lần phát hành.

Service Level Indicator (SLI) là cách đo một khía cạnh chất lượng dịch vụ. Service Level Objective (SLO) là mục tiêu nội bộ đặt cho SLI trong một khoảng thời gian. Service Level Agreement (SLA) là cam kết dịch vụ với khách hàng hoặc đối tác, thường đi kèm điều khoản và hệ quả khi không đạt. Error budget biểu diễn mức lỗi còn có thể chấp nhận trong phạm vi SLO. Những khái niệm này giúp chuyển quyết định phát hành từ cảm nhận chủ quan sang bằng chứng định lượng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, SLO và điều kiện chấp nhận rủi ro kết nối quan sát sau triển khai với quyết định rollout. Một thay đổi chỉ nên mở rộng khi các tín hiệu quan trọng nằm trong ngưỡng đã định, hoặc khi ngoại lệ được người có thẩm quyền chấp nhận với phạm vi, biện pháp giảm thiểu và thời hạn rõ ràng.

## 1. Phân biệt SLI, SLO và SLA

Ba khái niệm liên quan nhưng có vai trò khác nhau:

- **SLI (Service Level Indicator):** chỉ số phản ánh một khía cạnh dịch vụ mà người dùng quan tâm, được tính từ dữ liệu quan sát cụ thể.
- **SLO (Service Level Objective):** mục tiêu cần đạt cho SLI trong một cửa sổ đo, ví dụ 99,9% request hợp lệ thành công trong 30 ngày.
- **SLA (Service Level Agreement):** cam kết chính thức với khách hàng hoặc đối tác, có thể quy định service credit, nghĩa vụ thông báo hoặc biện pháp khắc phục khi không đạt.

Ví dụ, một API có SLI là tỷ lệ request hợp lệ trả kết quả thành công trong thời gian dưới 500 ms. Nhóm đặt SLO 99,9% trong cửa sổ 30 ngày. Hợp đồng với khách hàng có thể quy định SLA availability 99,5% mỗi tháng. SLO nội bộ thường được đặt nghiêm hơn SLA để nhóm có cơ hội phát hiện và xử lý vấn đề trước khi vi phạm cam kết bên ngoài.

SLO không nên được chọn chỉ vì một con số phổ biến trên Internet. Nó cần phản ánh nhu cầu người dùng, mức độ quan trọng của dịch vụ, kiến trúc, chi phí và khả năng đo lường. Mục tiêu quá thấp không bảo vệ trải nghiệm; mục tiêu quá cao có thể làm chi phí vận hành tăng mạnh mà không đem lại giá trị tương xứng.

## 2. Chọn SLI gắn với trải nghiệm người dùng

SLI cần trả lời một câu hỏi cụ thể về chất lượng mà người dùng nhận được. Một số nhóm SLI thường dùng:

| Nhóm SLI | Cách đo minh họa | Câu hỏi người dùng |
| --- | --- | --- |
| Availability | Request hợp lệ thành công / tổng request hợp lệ | Tôi có sử dụng được dịch vụ không? |
| Latency | Tỷ lệ request hoàn tất dưới ngưỡng thời gian | Dịch vụ phản hồi đủ nhanh không? |
| Correctness | Kết quả đúng theo hợp đồng / tổng kết quả được kiểm tra | Dữ liệu và kết quả có chính xác không? |
| Freshness | Dữ liệu được cập nhật trong giới hạn tuổi | Thông tin có đủ mới không? |
| Durability | Dữ liệu đã xác nhận ghi vẫn tồn tại và đọc được | Dữ liệu của tôi có được giữ an toàn không? |
| Throughput/capacity | Tỷ lệ nhu cầu được xử lý trong thời gian yêu cầu | Dịch vụ có xử lý được khối lượng công việc không? |

Không cần tạo SLO cho mọi metric kỹ thuật. CPU, memory, số Pod hoặc số lần restart thường là tín hiệu chẩn đoán; chúng chỉ nên trở thành SLI khi có mối liên hệ rõ với chất lượng mà người dùng nhận được.

### Availability SLI theo request

Một cách đo phổ biến:

\[
\text{Availability SLI} =
\frac{\text{Số request hợp lệ thành công}}
{\text{Tổng số request hợp lệ}}
\times 100\%
\]

Nhóm cần định nghĩa “request hợp lệ” và “thành công”. Ví dụ, có thể loại trừ request sai cú pháp hoặc bị từ chối vì người dùng không có quyền; nhưng không nên loại trừ 5xx, timeout hoặc lỗi nội bộ chỉ để làm tỷ lệ đẹp hơn. Quy tắc phân loại phải nhất quán và được công bố cho các bên liên quan.

### Latency SLI theo ngưỡng

Thay vì lấy trung bình latency, có thể đo tỷ lệ request hoàn tất trong một ngưỡng:

\[
\text{Good latency ratio} =
\frac{\text{Request hoàn tất dưới ngưỡng}}
{\text{Tổng request hợp lệ}}
\times 100\%
\]

Ví dụ: 99% request đọc đơn hàng hoàn tất trong 400 ms. Cách đo này thể hiện tỷ lệ người dùng nhận phản hồi đủ nhanh. p50, p95 và p99 vẫn hữu ích để chẩn đoán phân phối latency, nhưng SLO nên xác định rõ phép tính và ngưỡng dùng để đánh giá.

### SLI theo user journey

Một request đơn lẻ thành công không đảm bảo người dùng hoàn tất được công việc. Với hành trình nhiều bước, có thể đo tỷ lệ journey hoàn tất:

- Đăng nhập thành công.
- Tải trang và dữ liệu cần thiết.
- Tìm được mặt hàng hoặc hồ sơ.
- Tính được báo giá.
- Hoàn thành thao tác cuối cùng theo điều kiện nghiệp vụ.

Nếu mục tiêu là tỷ lệ checkout thành công, không nên chỉ đo health endpoint của API. SLI phải đại diện cho kết quả cuối cùng mà người dùng cần.

## 3. Viết định nghĩa SLI đủ rõ để đo lặp lại

Một SLI cần có định nghĩa vận hành cụ thể:

- **Đối tượng đo:** service, endpoint, tenant, region hoặc user journey.
- **Sự kiện đủ điều kiện:** request hoặc giao dịch nào được đưa vào mẫu số.
- **Sự kiện tốt:** điều kiện để một sự kiện được tính là thành công.
- **Nguồn dữ liệu:** metric, log, trace, event hoặc synthetic monitor.
- **Cửa sổ đo:** thời gian tính toán, ví dụ rolling 28 ngày.
- **Cách xử lý thiếu dữ liệu:** không có telemetry được xem là unknown, bad hay được loại trừ theo quy tắc nào.
- **Phân vùng:** cách xem theo region, client, endpoint hoặc loại người dùng.

Nếu các nhóm dùng cách tính khác nhau, cùng một dịch vụ có thể có nhiều con số “availability” mâu thuẫn. Cần lưu định nghĩa SLI trong tài liệu có version và thay đổi nó qua review.

### Tránh mẫu số sai

Mẫu số quá rộng có thể làm SLO bị ảnh hưởng bởi request không thuộc phạm vi dịch vụ. Mẫu số quá hẹp có thể bỏ qua những lỗi mà người dùng thật gặp phải. Cần xác định rõ:

- Request từ người dùng hay cả health check nội bộ.
- Retry có được tính là nhiều request riêng không.
- Request bị hủy bởi client có được tính không.
- Lỗi dependency được quy về service nào.
- Synthetic traffic được báo cáo riêng hay đưa vào SLI.
- Lưu lượng theo region hoặc tenant có cần SLO riêng không.

Không loại bỏ các request thất bại chỉ vì chúng làm giảm SLO. Mọi ngoại lệ phải có lý do kỹ thuật và được áp dụng nhất quán.

## 4. Đặt SLO và cửa sổ đo

Một SLO cần có target, cửa sổ thời gian và phạm vi rõ ràng. Ví dụ:

> 99,9% request đọc đơn hàng hợp lệ phải trả response thành công trong 500 ms, tính trên cửa sổ rolling 30 ngày cho production.

Một định nghĩa khác có thể là:

> 99,5% checkout journey bắt đầu từ production web phải hoàn tất trong 3 giây và không gặp lỗi nghiệp vụ trong cửa sổ rolling 28 ngày.

Cửa sổ rolling thường giúp phản ánh tình trạng gần đây hơn cửa sổ theo tháng lịch. Tuy nhiên, cách chọn phụ thuộc quy trình quản trị và SLA. Cần tránh thay đổi cửa sổ liên tục để làm kết quả trông tốt hơn.

### Không đặt SLO 100% một cách tùy tiện

Mục tiêu 100% thường không thực tế với hệ thống phân tán có dependency, mạng, client và hạ tầng thay đổi. Một SLO có error budget bằng 0 khiến mọi lỗi đều là vi phạm, không tạo không gian có chủ đích cho thay đổi và học hỏi. Có thể có yêu cầu pháp lý hoặc an toàn đặc biệt, nhưng khi đó cần nêu rõ cơ sở và thiết kế kiểm soát tương ứng.

### Chọn mức mục tiêu theo giá trị và chi phí

Khi chọn SLO, cân nhắc:

- Mức gián đoạn mà người dùng có thể chấp nhận.
- Tác động của lỗi đến doanh thu, dữ liệu hoặc hoạt động.
- Khả năng chịu lỗi của dependency.
- Chi phí để tăng redundancy, capacity và trực vận hành.
- Mức đo lường hiện tại và chất lượng telemetry.
- Cam kết SLA hoặc yêu cầu pháp lý.
- Khả năng phục hồi và thời gian khắc phục.

SLO nên đủ tham vọng để thúc đẩy cải thiện, nhưng không cao đến mức mọi thay đổi có ích đều bị chặn mà không có bằng chứng về giá trị cho người dùng.

## 5. Error budget là gì?

Error budget là phần chất lượng dịch vụ còn được phép không đạt trong một cửa sổ SLO. Với SLO dựa trên tỷ lệ sự kiện tốt:

\[
\text{Error budget} = 1 - \text{SLO target}
\]

Nếu SLO availability là 99,9%, error budget là 0,1% sự kiện hợp lệ trong cửa sổ đo. Với 10 triệu request hợp lệ trong cửa sổ đó, ngân sách lỗi tương ứng là 10.000 request không tốt, theo đúng định nghĩa SLI đã chọn.

Với SLO dựa trên thời gian availability, cách diễn giải khác. Trong cửa sổ 30 ngày có 43.200 phút, 0,1% tương đương 43,2 phút. Không được lấy cách tính theo thời gian áp dụng cho SLO request-based nếu SLI thực tế đo số request.

### Error budget không phải mục tiêu để tiêu hết

Error budget là giới hạn rủi ro có thể chấp nhận, không phải quota lỗi cần sử dụng. Khi dịch vụ ổn định, nhóm không cần tạo lỗi để “dùng ngân sách”. Khi ngân sách đã tiêu thụ nhanh, nhóm cần xem lại chất lượng thay đổi, nguyên nhân lỗi và kế hoạch giảm rủi ro.

### Mức tiêu thụ ngân sách

Có thể theo dõi:

- Error budget còn lại.
- Tỷ lệ ngân sách đã tiêu thụ.
- Burn rate: tốc độ tiêu thụ so với tốc độ tương ứng với SLO.
- Phần lỗi do release mới so với baseline.
- Phân bố lỗi theo endpoint, region, tenant hoặc dependency.

Burn rate bằng 1 nghĩa là ngân sách đang được tiêu thụ đúng tốc độ trung bình cho phép trong cửa sổ SLO. Burn rate lớn hơn 1 nghĩa là ngân sách sẽ cạn trước khi kết thúc cửa sổ nếu tốc độ đó kéo dài.

## 6. Dùng burn rate để phát hiện suy giảm sớm

Burn rate là tỷ lệ giữa error rate quan sát được và error rate được phép theo SLO:

\[
\text{Burn rate} =
\frac{\text{Observed error rate}}
{\text{Allowed error rate}}
\]

Ví dụ, SLO cho phép 0,1% request lỗi. Nếu trong một cửa sổ ngắn quan sát thấy 1% request lỗi, burn rate là 10 lần tốc độ ngân sách cho phép.

Một cửa sổ dài giúp phát hiện xu hướng kéo dài; cửa sổ ngắn giúp phát hiện sự cố mới. Có thể dùng cảnh báo multi-window, kết hợp cửa sổ ngắn và dài để giảm cảnh báo giả từ một spike rất ngắn hoặc một mẫu traffic nhỏ.

Không có một ngưỡng burn rate duy nhất phù hợp mọi dịch vụ. Ngưỡng cần được chọn theo SLO, lưu lượng, mức độ quan trọng và thời gian phản ứng mà đội vận hành có thể đáp ứng. Cảnh báo chỉ hữu ích nếu có người chịu trách nhiệm và hành động được định nghĩa.

### Cảnh báo cần dẫn đến hành động

Một alert burn rate cao có thể yêu cầu:

- Dừng mở rộng canary.
- Giữ traffic ở mức hiện tại.
- Dừng rollout mới.
- Tắt feature flag hoặc chuyển traffic về phiên bản ổn định.
- Mở incident và phân công người xử lý.
- Kiểm tra dependency, region hoặc cohort bị ảnh hưởng.

Alert không nên chỉ thông báo “SLO đang xấu” mà không cho biết service, SLI, cửa sổ đo, release ID và runbook liên quan.

## 7. Dùng SLO làm điều kiện cho rollout

Trước triển khai, xác định baseline và guardrail. Trong rollout, so sánh tín hiệu của phiên bản mới với mục tiêu SLO và baseline tương ứng.

Các điều kiện thường xem xét:

- Error rate không vượt ngưỡng tuyệt đối đã định.
- Latency p95/p99 không tăng quá mức chấp nhận.
- Tỷ lệ user journey thành công không suy giảm.
- Không có lỗi correctness hoặc sai lệch dữ liệu.
- Dependency và queue không có dấu hiệu quá tải.
- Burn rate không tăng bất thường.
- Canary cohort không có mức lỗi cao hơn nhóm đối chứng ngoài ngưỡng.

Không nên dựa vào một metric duy nhất. Một release có thể giữ availability nhưng làm latency tăng mạnh; hoặc trả HTTP 200 nhưng kết quả nghiệp vụ sai. Guardrail phải bao phủ các thuộc tính quan trọng của dịch vụ.

### Điều kiện tiếp tục, giữ hoặc dừng

| Trạng thái quan sát | Quyết định rollout gợi ý |
| --- | --- |
| Các SLI trong ngưỡng, không có tín hiệu xấu mới | Tiếp tục theo kế hoạch |
| Dữ liệu chưa đủ, traffic quá thấp hoặc telemetry thiếu | Giữ ở mức hiện tại và thu thập thêm bằng chứng |
| Một chỉ số tiến gần ngưỡng cảnh báo | Giảm tốc độ mở rộng, kiểm tra cohort và dependency |
| Guardrail vượt ngưỡng hoặc burn rate tăng nhanh | Dừng mở rộng, điều tra và cân nhắc rollback/disable flag |
| Có lỗi correctness, mất dữ liệu hoặc rủi ro bảo mật nghiêm trọng | Dừng rollout và kích hoạt quy trình ứng phó tương ứng |

Đây là mẫu quyết định; ngưỡng cụ thể phải được ghi trong release plan và runbook của từng dịch vụ.

## 8. Đo canary so với baseline

Canary chỉ có giá trị khi nhóm biết traffic nào đi đến phiên bản mới và có nhóm so sánh phù hợp.

Nên theo dõi:

- Release ID hoặc version của từng request.
- Tỷ lệ traffic thực tế đến canary.
- Error rate và latency theo phiên bản.
- Kết quả nghiệp vụ theo cohort.
- Region, tenant hoặc client bị ảnh hưởng.
- Thời gian quan sát và số lượng sự kiện đủ mẫu.

Nếu canary chỉ nhận rất ít request, không có đủ mẫu để kết luận chắc chắn. Khi đó, cần kéo dài thời gian quan sát, tăng cohort có kiểm soát hoặc bổ sung synthetic test. Không được xem “chưa thấy lỗi” trong một mẫu rất nhỏ là bằng chứng không có rủi ro.

### So sánh tương đối và tuyệt đối

Một phiên bản mới có thể tệ hơn baseline nhưng vẫn nằm trong SLO; hoặc cả hai phiên bản đều nằm trong ngưỡng lỗi nghiêm trọng. Vì vậy, cần dùng cả:

- **Guardrail tuyệt đối:** SLI phải nằm trong ngưỡng dịch vụ đã cam kết.
- **So sánh tương đối:** phiên bản mới không được suy giảm quá mức so với baseline/control.

Nếu traffic, loại request hoặc thời điểm giữa hai nhóm khác nhau, so sánh cần phân tầng hoặc chuẩn hóa để tránh kết luận sai.

## 9. Tách SLO dịch vụ khỏi metric hạ tầng

Metric hạ tầng giải thích nguyên nhân, nhưng SLO nên đo điều người dùng nhận được.

Ví dụ:

- CPU cao có thể chưa ảnh hưởng người dùng nếu còn capacity dự phòng.
- CPU bình thường nhưng dependency timeout vẫn làm request thất bại.
- Pod Ready nhưng API trả dữ liệu sai.
- Network throughput tốt nhưng một region không phân giải được DNS.

Nên kết hợp SLI người dùng với metric kỹ thuật để chẩn đoán. Không nên đặt SLO “CPU dưới 70%” thay cho mục tiêu availability hoặc latency nếu người dùng quan tâm kết quả request.

## 10. Phân vùng SLO và tránh che giấu lỗi

Một SLO tổng thể có thể che giấu lỗi cục bộ. Ví dụ, 99,99% request toàn hệ thống thành công nhưng một region hoặc một nhóm khách hàng có tỷ lệ lỗi cao.

Có thể cần phân vùng theo:

- Region hoặc availability zone.
- Endpoint hoặc nhóm API.
- Tenant hoặc nhóm khách hàng có mức dịch vụ khác nhau.
- Loại client: web, mobile, partner hoặc internal.
- Loại giao dịch: đọc, ghi, thanh toán hoặc báo cáo.
- Phiên bản ứng dụng hoặc release cohort.

Không nên tạo quá nhiều SLO nhỏ đến mức khó quản trị. Chỉ tách khi có khác biệt thực sự về nhu cầu, cam kết hoặc tác động. Dùng dashboard và alert để phát hiện cohort bị ảnh hưởng ngay cả khi SLO tổng thể vẫn đạt.

## 11. Điều kiện chấp nhận rủi ro cho một thay đổi

Risk acceptance là quyết định có chủ đích cho phép một thay đổi tiếp tục dù còn rủi ro đã biết hoặc một guardrail chưa đạt đầy đủ. Đây không phải cách đổi tên cho việc bỏ qua cảnh báo.

Một đề xuất chấp nhận rủi ro nên mô tả:

- **Thay đổi:** release ID, artifact digest, config revision và môi trường.
- **Rủi ro:** điều gì có thể xảy ra, nguyên nhân và xác suất ước lượng.
- **Tác động:** người dùng, dữ liệu, bảo mật, doanh thu, compliance và dependency nào có thể bị ảnh hưởng.
- **SLO liên quan:** SLI nào có thể suy giảm và mức error budget có thể tiêu thụ.
- **Phạm vi:** region, tenant, cohort hoặc tỷ lệ traffic.
- **Bằng chứng:** test, scan, canary result, baseline và giới hạn còn chưa chắc chắn.
- **Biện pháp giảm thiểu:** rate limit, feature flag, traffic cap, backup, monitoring hoặc nhân sự trực.
- **Điều kiện dừng:** ngưỡng metric, sự kiện hoặc thời điểm buộc phải dừng.
- **Phương án khôi phục:** rollback, roll-forward, disable flag hoặc quy trình dữ liệu.
- **Owner và approver:** người chịu trách nhiệm rủi ro và người có thẩm quyền chấp nhận.
- **Thời hạn:** thời điểm hết hiệu lực và thời điểm review lại.

Chấp nhận rủi ro phải có phạm vi và thời hạn. Một ngoại lệ không nên trở thành quyền bỏ qua policy vĩnh viễn.

## 12. Khi nào có thể chấp nhận rủi ro?

Một số tình huống có thể cần chấp nhận rủi ro có kiểm soát:

- Sửa lỗi bảo mật khẩn cấp dù cửa sổ kiểm thử đầy đủ chưa thể hoàn tất.
- Triển khai bản sửa lỗi để khôi phục dịch vụ đang vi phạm SLO.
- Phát hành thay đổi bắt buộc theo thời hạn pháp lý hoặc hợp đồng.
- Tiến hành thử nghiệm giới hạn để thu thập dữ liệu còn thiếu.
- Tiếp tục rollout với một metric không trọng yếu bị thiếu, khi có tín hiệu thay thế đủ tin cậy và phạm vi được giới hạn.

Trước khi chấp nhận, cần cân nhắc hậu quả của việc không triển khai. Rủi ro giữ nguyên phiên bản cũ cũng có thể lớn hơn rủi ro của bản sửa mới, ví dụ khi phiên bản cũ đang bị khai thác lỗ hổng.

Không nên chấp nhận rủi ro nếu chưa biết phạm vi tác động, không có người chịu trách nhiệm, không có cách phát hiện sự cố hoặc không có phương án dừng/khôi phục phù hợp với mức độ ảnh hưởng.

### Rủi ro được chấp nhận không làm thay đổi SLO

Một approver có thể chấp nhận triển khai trong điều kiện ngoại lệ, nhưng quyết định đó không tự động sửa SLO hoặc làm cho kết quả đo trở thành đạt. SLI/SLO vẫn phải được ghi nhận trung thực. Nếu tổ chức muốn thay đổi SLO dài hạn, đó là một quyết định quản trị riêng, cần review nhu cầu người dùng, dữ liệu lịch sử và cam kết SLA.

## 13. Quy trình phê duyệt ngoại lệ

Một luồng risk acceptance có thể gồm:

1. Người đề xuất ghi release, rủi ro, SLO liên quan và lý do cần tiếp tục.
2. Người phụ trách dịch vụ xác minh dữ liệu và đánh giá phạm vi tác động.
3. Security, data owner hoặc compliance tham gia nếu thay đổi chạm đến phạm vi của họ.
4. Người có thẩm quyền quyết định chấp nhận, từ chối hoặc yêu cầu giảm phạm vi.
5. Release operator ghi approval ID và các điều kiện vào release record.
6. Pipeline thực thi chỉ trong phạm vi đã phê duyệt.
7. On-call theo dõi guardrail trong cửa sổ đã định.
8. Ngoại lệ hết hạn tự động hoặc được đóng sau khi điều kiện được giải quyết.
9. Nhóm review kết quả và cập nhật policy nếu cần.

Không dùng một approval chung cho nhiều artifact hoặc nhiều môi trường khác nhau. Nếu digest, config revision, target hoặc phạm vi traffic thay đổi đáng kể, cần đánh giá lại quyết định.

~~~mermaid
flowchart TD
    A["Đánh giá baseline, SLI và error budget"] --> B["Triển khai canary có giới hạn"]
    B --> C["Đo SLI, burn rate và kết quả nghiệp vụ"]
    C --> D{"Guardrail đạt và đủ dữ liệu?"}
    D -- "Có" --> E["Tiếp tục mở rộng rollout"]
    D -- "Chưa đủ dữ liệu" --> F["Giữ nguyên tỷ lệ và quan sát thêm"]
    D -- "Không đạt" --> G{"Có đề xuất ngoại lệ hợp lệ?"}
    G -- "Không" --> H["Dừng rollout / khôi phục"]
    G -- "Có" --> I["Review rủi ro, phạm vi và biện pháp giảm thiểu"]
    I --> J{"Được approver chấp nhận?"}
    J -- "Không" --> H
    J -- "Có" --> K["Triển khai giới hạn với expiry và stop condition"]
    K --> C
~~~

## 14. Ví dụ risk acceptance record

~~~yaml
riskAcceptance:
  id: RA-2026-041
  releaseId: orders-api-prod-2026-12-02-021
  artifactDigest: sha256:4d3f...full-digest
  environment: production
  change:
    summary: "Hotfix for order submission timeout"
    configRevision: 8f31a2c
  risk:
    description: "Load test coverage for peak partner traffic is incomplete"
    affectedSli:
      - orders-api-availability
      - order-submit-latency
    impact: "Partner submissions may experience elevated latency"
  scope:
    trafficCap: "5%"
    regions:
      - ap-southeast-1
  mitigations:
    - "Canary with dedicated partner cohort"
    - "On-call engineer present during rollout"
    - "Automatic stop on error-rate threshold"
  stopConditions:
    errorRateAbove: "1% for 5 minutes"
    p95LatencyAbove: "800ms for 10 minutes"
  rollbackPlan: "Revert deployment to previous digest"
  owner: "orders-service-owner"
  approver: "production-change-approver"
  approvalId: "CHG-9032"
  expiresAt: "2026-12-02T18:00:00Z"
~~~

Đây là ví dụ minh họa, không phải ngưỡng mặc định. Các trường và đơn vị đo cần được định nghĩa trong hệ thống change management thực tế. Approval phải gắn với danh tính và bằng chứng được lưu trong hệ thống có audit.

## 15. Quyết định phát hành khi error budget thấp hoặc đã cạn

Nhiều tổ chức đặt policy hạn chế thay đổi rủi ro cao khi error budget gần cạn hoặc đã cạn. Mục tiêu là dành năng lực cho việc khôi phục độ tin cậy thay vì tiếp tục đưa thêm rủi ro vào hệ thống.

Một policy minh họa:

| Tình trạng budget | Cách xử lý có thể áp dụng |
| --- | --- |
| Còn nhiều và burn rate bình thường | Rollout theo quy trình chuẩn |
| Đang tiêu thụ nhanh | Giảm tốc độ rollout, tăng quan sát và review thay đổi |
| Gần cạn | Chỉ ưu tiên thay đổi ít rủi ro hoặc thay đổi giảm sự cố |
| Đã cạn | Tạm dừng thay đổi rủi ro cao; ưu tiên reliability work |
| Có hotfix bảo mật hoặc phục hồi khẩn cấp | Có thể dùng ngoại lệ được phê duyệt, giới hạn phạm vi và theo dõi sát |

Đây là ví dụ chính sách; tổ chức cần quy định cụ thể thế nào là gần cạn, thay đổi nào được miễn và ai có thẩm quyền. Không nên tự động chặn mọi thay đổi khi budget cạn: một bản sửa lỗi có thể là cách duy nhất để khôi phục SLO hoặc xử lý lỗ hổng nghiêm trọng.

## 16. Quan sát trước, trong và sau triển khai

Để dùng SLO làm gate, cần đo cùng một SLI trước và sau thay đổi.

**Trước triển khai**

- Chụp baseline trong khoảng thời gian đủ đại diện.
- Kiểm tra telemetry có đầy đủ và không bị mất dữ liệu.
- Ghi release ID, digest, config revision và cohort dự kiến.
- Xác định SLO, error budget còn lại và guardrail.
- Xác nhận rollback/stop condition và người trực.

**Trong rollout**

- Gắn metric/log/trace với release ID.
- Theo dõi canary và control theo cùng định nghĩa SLI.
- Quan sát error rate, latency, correctness và dependency.
- Theo dõi burn rate ở cửa sổ phù hợp.
- Giữ, mở rộng hoặc dừng theo tiêu chí đã công bố.

**Sau triển khai**

- Xác minh workload và đường truy cập thực.
- Tiếp tục quan sát đủ thời gian để phát hiện lỗi chậm hoặc theo chu kỳ.
- Đối chiếu SLO và error budget.
- Ghi kết quả vào release record.
- Đóng risk acceptance hoặc lên kế hoạch xử lý phần rủi ro còn tồn tại.

Không nên kết luận một release an toàn chỉ vì vài phút đầu không có lỗi. Một số vấn đề chỉ xuất hiện khi tải tăng, batch chạy hoặc dữ liệu tích lũy.

## 17. Ví dụ: quyết định mở rộng canary cho orders API

Orders API có SLO availability 99,9% theo request hợp lệ trong rolling 30 ngày và SLO latency: 99% request đọc đơn hàng hoàn tất dưới 500 ms. Nhóm triển khai phiên bản mới với 5% traffic canary.

Sau cửa sổ quan sát:

- Availability của canary vẫn trên guardrail tuyệt đối.
- p95 latency tăng nhẹ nhưng nằm trong ngưỡng đã định.
- Tỷ lệ lỗi canary cao hơn control một mức nhỏ, chưa vượt ngưỡng dừng.
- Không có sai lệch dữ liệu hoặc giao dịch trùng.
- Burn rate tổng thể ổn định; sample size của canary đủ để đánh giá.

Nhóm có thể tiếp tục mở rộng theo kế hoạch, giữ nguyên thời gian quan sát ở mốc tiếp theo và tiếp tục so sánh canary với control.

Nếu latency vượt ngưỡng hoặc burn rate tăng nhanh, nhóm dừng mở rộng. Nếu lỗi chỉ xuất hiện ở một partner cohort, nhóm giữ cohort đó ở mức hiện tại hoặc loại khỏi canary trong khi điều tra. Nếu cần tiếp tục vì hotfix bảo mật khẩn cấp, nhóm lập risk acceptance giới hạn traffic, có approver, on-call và thời hạn cụ thể.

Ví dụ này cho thấy SLO không chỉ là báo cáo hàng tháng; nó có thể trở thành điều kiện ra quyết định trong từng bước rollout.

## 18. Những sai lầm thường gặp

**Chọn SLO theo con số phổ biến:** target không gắn với nhu cầu người dùng hoặc chi phí thực tế. Xây dựng SLI từ journey và dữ liệu của dịch vụ.

**Dùng CPU hoặc số Pod làm SLO:** đó là metric hạ tầng, không trực tiếp thể hiện kết quả người dùng. Dùng chúng để chẩn đoán nguyên nhân.

**Không định nghĩa request hợp lệ:** nhóm có thể vô tình loại lỗi khỏi mẫu số. Ghi rõ good event, bad event và ngoại lệ.

**Dùng latency trung bình:** trung bình có thể che giấu tail latency. Đo tỷ lệ dưới ngưỡng hoặc percentile phù hợp.

**Coi error budget là số phút downtime cho mọi SLI:** request-based và time-based SLO có đơn vị khác nhau. Tính budget theo đúng loại SLI.

**Chỉ nhìn SLO tổng thể:** lỗi ở một region, tenant hoặc endpoint có thể bị che. Phân vùng khi có lý do nghiệp vụ.

**Mở rộng canary khi sample quá nhỏ:** chưa thấy lỗi không có nghĩa là không có lỗi. Đặt yêu cầu tối thiểu về số mẫu và thời gian.

**Dừng mọi thay đổi khi budget cạn mà không xét bối cảnh:** hotfix bảo mật hoặc thay đổi phục hồi có thể giảm rủi ro tổng thể. Dùng ngoại lệ có kiểm soát.

**Chấp nhận rủi ro không có thời hạn:** ngoại lệ trở thành chính sách ngầm. Gắn owner, expiry, stop condition và review.

**Ghi risk acceptance rồi coi SLO vẫn đạt:** ngoại lệ chỉ cho phép hành động trong điều kiện đã nêu; nó không sửa số liệu hoặc thay đổi cam kết.

**Không gắn telemetry với release ID:** khó xác định phiên bản nào gây ra suy giảm. Gắn metric, trace và deployment metadata với release.

## 19. Checklist SLO và chấp nhận rủi ro khi phát hành

- [ ] SLI phản ánh trải nghiệm hoặc kết quả người dùng quan tâm.
- [ ] Good event, bad event, mẫu số và ngoại lệ được định nghĩa.
- [ ] Nguồn dữ liệu và cửa sổ đo được ghi rõ.
- [ ] SLO có target, phạm vi và lý do lựa chọn.
- [ ] SLO được phân biệt với SLA và metric hạ tầng.
- [ ] Error budget được tính theo đúng loại SLI.
- [ ] Burn rate và cảnh báo có ngưỡng, owner và runbook.
- [ ] Baseline trước release đủ đại diện.
- [ ] Canary được so sánh với control bằng cả guardrail tuyệt đối và tương đối.
- [ ] Có yêu cầu về sample size và thời gian quan sát.
- [ ] Release ID, artifact digest và config revision được liên kết với telemetry.
- [ ] Điều kiện tiếp tục, giữ, dừng và khôi phục được định nghĩa trước.
- [ ] Risk acceptance có mô tả rủi ro, phạm vi, SLO, budget impact và bằng chứng.
- [ ] Mitigation, stop condition, rollback plan, owner, approver và expiry được ghi.
- [ ] Ngoại lệ được audit và review sau khi hết hạn.
- [ ] SLO vẫn được báo cáo trung thực dù có risk acceptance.

## Kết luận

SLI đo chất lượng người dùng nhận được, SLO đặt mục tiêu cho chỉ số đó và SLA ghi nhận cam kết với khách hàng hoặc đối tác. Error budget và burn rate giúp nhóm hiểu mức rủi ro còn lại và tốc độ suy giảm. Khi dùng SLO làm guardrail cho canary và rollout, quyết định phát hành có thể dựa trên baseline, sample size, tín hiệu theo release và điều kiện dừng rõ ràng. Nếu cần chấp nhận rủi ro, quyết định phải có owner, approver, phạm vi, biện pháp giảm thiểu, rollback, thời hạn và audit; nó không làm thay đổi kết quả SLO đã đo.
