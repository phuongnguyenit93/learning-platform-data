# Xác định nguồn đo, giới hạn đo và người sở hữu mục tiêu

Một mục tiêu chất lượng như “dịch vụ phải sẵn sàng 99,9%” chỉ có ý nghĩa khi mọi người biết tỷ lệ đó được tính từ dữ liệu nào, yêu cầu nào được tính vào mẫu số, đo trong khoảng thời gian nào và ai chịu trách nhiệm khi kết quả lệch mục tiêu. Nếu dashboard ở đội phát triển báo đạt nhưng báo cáo từ cổng API lại báo không đạt, tổ chức cần biết hai nguồn đang đo những phạm vi khác nhau hay một nguồn đang sai.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, mục tiêu chất lượng là cơ sở để đánh giá dịch vụ có đáp ứng kỳ vọng người dùng và có thể được vận hành an toàn hay không. Việc xác định nguồn đo, giới hạn đo và người sở hữu mục tiêu giúp SLI/SLO có thể kiểm chứng, cảnh báo có thể hành động và quyết định Operational Readiness Review (ORR) dựa trên bằng chứng nhất quán.

Một mục tiêu chỉ có thể quản lý được khi ba phần khớp nhau:

1. **Nguồn đo:** dữ liệu đến từ đâu, được tạo ra và xử lý như thế nào, có phản ánh đúng hành vi người dùng không?
2. **Giới hạn đo:** đối tượng, sự kiện, điều kiện, cửa sổ thời gian và quy tắc tính toán nào nằm trong phép đo?
3. **Người sở hữu:** ai chịu trách nhiệm về ý nghĩa của mục tiêu, chất lượng dữ liệu, theo dõi kết quả và hành động khi mục tiêu không đạt?

## 1. Từ kỳ vọng chất lượng đến chỉ số có thể đo

Trước khi chọn công cụ hoặc viết truy vấn dashboard, cần xác định người dùng cần điều gì từ dịch vụ. Một hệ thống có CPU thấp nhưng người dùng không thể hoàn tất thanh toán vẫn là một dịch vụ có chất lượng kém. Ngược lại, một thành phần có độ trễ cao hơn dự kiến chưa chắc ảnh hưởng đến người dùng nếu nó không nằm trên luồng quan trọng và có đủ khả năng hấp thụ tải.

Nên bắt đầu bằng các câu hỏi:

- Người dùng đang cố hoàn thành công việc gì?
- Khi nào họ xem một thao tác là thành công?
- Lỗi hoặc chậm ở bước nào gây ảnh hưởng đáng kể?
- Mức chất lượng nào phù hợp với nhu cầu, mức độ quan trọng và chi phí vận hành?
- Có thể quan sát kết quả bằng dữ liệu nào mà không làm sai lệch trải nghiệm hoặc vi phạm quyền riêng tư?

Ví dụ, với dịch vụ checkout, “API trả HTTP 200” không nhất thiết đồng nghĩa đơn hàng đã được tạo và thanh toán hợp lệ. Chỉ số phù hợp có thể cần xác nhận giao dịch hoàn tất ở mức nghiệp vụ, đồng thời đo độ trễ mà người mua phải chờ. Với một worker xử lý hàng đợi, thời gian từ lúc thông điệp được nhận đến lúc kết quả sẵn sàng có thể quan trọng hơn thời gian phản hồi HTTP.

### Phân biệt chất lượng, SLI, SLO và SLA

- **Thuộc tính chất lượng** mô tả điều cần đạt, chẳng hạn tính sẵn sàng, độ trễ, độ chính xác, khả năng xử lý hoặc tính bền vững của dữ liệu.
- **SLI (Service Level Indicator)** là chỉ số định lượng một khía cạnh của chất lượng dịch vụ, được tính theo một định nghĩa và phạm vi cụ thể.
- **SLO (Service Level Objective)** là mục tiêu nội bộ đặt cho một SLI trong một cửa sổ đánh giá, ví dụ một tỷ lệ thành công tối thiểu trong 30 ngày.
- **SLA (Service Level Agreement)** là cam kết dịch vụ với khách hàng hoặc bên liên quan, có thể kèm điều khoản và hệ quả hợp đồng. SLA có thể dựa trên SLI/SLO nhưng không nên mặc định giống hoàn toàn mục tiêu nội bộ.

Một SLI tốt có định nghĩa rõ tử số, mẫu số hoặc cách tổng hợp; có nguồn dữ liệu; có quy tắc xử lý dữ liệu thiếu; có phạm vi và đơn vị đo. Một SLO tốt có thêm mục tiêu, cửa sổ thời gian, chủ sở hữu và hành động khi kết quả đi lệch mục tiêu.

## 2. Chọn nguồn đo phù hợp với điều cần biết

Không có một nguồn dữ liệu duy nhất phù hợp cho mọi SLI. Nguồn đo phải nằm đủ gần hành vi cần quan sát để phản ánh đúng câu hỏi, đồng thời có chất lượng, độ bao phủ và độ tin cậy cần thiết.

### 2.1. Các nhóm nguồn đo thường gặp

| Nguồn đo | Phản ánh tốt điều gì | Điểm cần chú ý |
|---|---|---|
| Instrumentation trong ứng dụng | Kết quả nghiệp vụ, lỗi theo loại, thời gian xử lý bên trong và trạng thái phụ thuộc | Mã đo có thể thiếu nhánh, bị thay đổi cùng ứng dụng hoặc vô tình ghi nhận thành công trước khi nghiệp vụ hoàn tất |
| API gateway, load balancer hoặc ingress | Tỷ lệ request đến dịch vụ, mã phản hồi, độ trễ tại ranh giới mạng | Có thể không biết kết quả nghiệp vụ cuối cùng; cần xử lý retry, health check và traffic không phải người dùng |
| Telemetry phía client hoặc trình duyệt | Trải nghiệm thực tế, thời gian tải, lỗi giao diện và khác biệt theo thiết bị hoặc mạng | Bị ảnh hưởng bởi lấy mẫu, chặn telemetry, phiên bản client và dữ liệu cá nhân; cần thiết kế bảo vệ quyền riêng tư |
| Synthetic monitoring | Khả năng truy cập và hoàn tất một hành trình thử nghiệm từ điểm quan sát đã định | Chỉ đại diện cho kịch bản, tài khoản, vị trí và tần suất chạy được cấu hình; không thay thế hoàn toàn traffic thật |
| Hệ thống nghiệp vụ hoặc ledger | Trạng thái cuối cùng như đơn hàng được tạo, thanh toán được xác nhận hoặc dữ liệu được ghi nhận | Có thể trễ, bất đồng bộ hoặc khó liên kết với request gốc; cần xử lý giao dịch đang chờ và đối soát |
| Hàng đợi và worker | Backlog, tuổi thông điệp, tỷ lệ xử lý, thời gian chờ và lỗi xử lý | Độ sâu hàng đợi tại một thời điểm không thể hiện đầy đủ tuổi của thông điệp hoặc tốc độ hoàn tất |
| Hạ tầng và nền tảng | CPU, bộ nhớ, kết nối, dung lượng, quota, trạng thái node và vùng | Giúp giải thích nguyên nhân và dự báo năng lực nhưng thường không đủ để đo trải nghiệm người dùng |
| Hệ thống hỗ trợ và phản hồi khách hàng | Khiếu nại, lỗi được người dùng báo, mức ảnh hưởng và xu hướng trải nghiệm | Dữ liệu không đầy đủ, phụ thuộc cách phân loại và có độ trễ; nên bổ sung cho telemetry thay vì dùng đơn độc |

### 2.2. Chọn nguồn theo câu hỏi và ranh giới dịch vụ

Hãy xác định điểm mà người dùng hoặc hệ thống phụ thuộc xem là kết quả cuối cùng. Với request đồng bộ, ranh giới ở gateway hoặc ứng dụng có thể đủ nếu phản hồi phản ánh kết quả người dùng nhận được. Với quy trình bất đồng bộ, phản hồi “đã nhận yêu cầu” chỉ chứng minh thông điệp đã được tiếp nhận; cần đo tiếp thời gian xử lý và kết quả hoàn tất.

Ví dụ:

- Đo tỷ lệ yêu cầu tìm kiếm thành công: nguồn tại gateway có thể phù hợp nếu mã phản hồi và lỗi đã được phân loại đúng.
- Đo tỷ lệ đơn hàng hoàn tất: cần nguồn nghiệp vụ xác nhận trạng thái đơn hàng, có thể kết hợp với trace hoặc correlation ID để điều tra.
- Đo độ trễ trang checkout: dữ liệu client có thể phản ánh trải nghiệm tốt hơn thời gian xử lý nội bộ của API.
- Đo thời gian xử lý thông điệp: cần timestamp nhận và hoàn tất tại worker hoặc event store, cùng quy tắc xử lý thông điệp retry.

Một nguồn đo có thể kết hợp nhiều lớp dữ liệu. Chẳng hạn, SLI giao dịch thành công lấy kết quả cuối từ hệ thống đơn hàng, còn trace và metrics từ ứng dụng dùng để phân tích nguyên nhân. Cần phân biệt nguồn quyết định giá trị SLI với nguồn hỗ trợ chẩn đoán; nếu không, các dashboard có thể vô tình trở thành những định nghĩa cạnh tranh.

### 2.3. Tiêu chí đánh giá nguồn dữ liệu

Trước khi chọn một nguồn làm căn cứ SLO, hãy kiểm tra:

- **Tính liên quan:** dữ liệu có đo trực tiếp điều người dùng hoặc chủ sở hữu dịch vụ quan tâm không?
- **Độ bao phủ:** nguồn có ghi nhận mọi request, giao dịch hoặc nhóm người dùng trong phạm vi đã chọn không? Nếu lấy mẫu, tỷ lệ và sai số có được hiểu rõ không?
- **Tính chính xác:** sự kiện thành công, thất bại, timeout, hủy và xử lý lại có được phân loại nhất quán không?
- **Tính nhất quán:** các phiên bản ứng dụng, vùng triển khai và thành phần có phát cùng định dạng và ý nghĩa dữ liệu không?
- **Độ trễ dữ liệu:** dữ liệu xuất hiện sau bao lâu, có đủ nhanh để cảnh báo và ra quyết định không?
- **Khả năng truy vết:** có thể liên kết một chỉ số bất thường với request, phiên bản, vùng hoặc phụ thuộc liên quan mà không làm lộ dữ liệu nhạy cảm không?
- **Độ bền và khả năng truy cập:** pipeline, lưu trữ và quyền truy cập có đáp ứng nhu cầu đánh giá theo cửa sổ thời gian không?
- **Chi phí và tác động:** mức thu thập, lưu trữ và truy vấn có phù hợp; instrumentation có gây tải hoặc chi phí không cần thiết không?

Nguồn đo cũng là một phần của hệ thống production. Nếu pipeline telemetry bị lỗi, tổ chức có thể mất khả năng chứng minh SLO ngay cả khi dịch vụ vẫn hoạt động. Cần theo dõi độ trễ, tỷ lệ mất dữ liệu, trạng thái exporter, collector và backend lưu trữ. Khi nguồn đo không đáng tin cậy, phải thể hiện rõ trạng thái dữ liệu thay vì mặc định dịch vụ đạt mục tiêu.

## 3. Xác định giới hạn đo trước khi tính SLI

Giới hạn đo xác định điều gì được tính và điều gì nằm ngoài phạm vi. Hai đội có thể dùng cùng một metric nhưng ra kết quả khác nhau vì một đội tính tất cả request, đội kia loại health check hoặc traffic nội bộ. Nếu không ghi rõ ranh giới, con số SLO không thể so sánh hoặc kiểm toán.

Một định nghĩa SLI nên làm rõ ít nhất các phần sau.

### 3.1. Đối tượng và phạm vi dịch vụ

Nêu rõ dịch vụ, endpoint, hành trình nghiệp vụ, tenant, vùng, môi trường và phiên bản được đo. Nếu SLO chỉ áp dụng cho API tạo đơn hàng, không nên dùng tên chung “checkout availability” mà không chỉ ra API hoặc luồng liên quan.

Phạm vi cần trả lời:

- Đo production hay bao gồm cả staging và môi trường thử nghiệm?
- Đo tất cả vùng hay chỉ một vùng? Nếu một vùng ngừng hoạt động, kết quả toàn dịch vụ được tính thế nào?
- Đo mọi tenant hay một nhóm khách hàng? Có phân biệt gói dịch vụ hoặc tier không?
- Có bao gồm các phiên bản cũ trong quá trình rollout không?
- Có bao gồm traffic nội bộ, bot, health check, synthetic probe và request quản trị không?

Nếu SLO được cam kết ở cấp dịch vụ, việc loại bỏ một vùng hoặc nhóm khách hàng đang gặp lỗi có thể che khuất trải nghiệm xấu. Mọi ngoại lệ về phạm vi phải có lý do rõ ràng, được thống nhất và được truyền đạt đúng với đối tượng sử dụng SLO.

### 3.2. Định nghĩa sự kiện hợp lệ và kết quả tốt

Với SLI dạng tỷ lệ, cần định nghĩa rõ mẫu số và tử số. Mẫu số là tập sự kiện đủ điều kiện để đo; tử số là phần sự kiện trong tập đó đáp ứng điều kiện tốt.

Ví dụ về tính sẵn sàng theo request:

\[
SLI_{availability}=\frac{\text{số request hợp lệ thành công}}{\text{tổng số request hợp lệ}}
\]

“Request thành công” phải được định nghĩa theo nghiệp vụ và hợp đồng API. Có thể yêu cầu phản hồi đúng, hoàn tất trong giới hạn thời gian và không bị lỗi nghiệp vụ. Không nên mặc định mọi HTTP 2xx đều là thành công nếu response có thể chứa kết quả từ chối hoặc trạng thái chưa hoàn tất.

Với SLI độ trễ dạng tỷ lệ:

\[
SLI_{latency}=\frac{\text{số request hợp lệ hoàn tất trong ngưỡng } T}{\text{tổng số request hợp lệ}}
\]

Định nghĩa phải nói rõ thời điểm bắt đầu và kết thúc phép đo, ví dụ từ khi gateway nhận request đến khi response được gửi, hoặc từ lúc người dùng bắt đầu thao tác đến khi kết quả nghiệp vụ hiển thị. Hai cách đo này phản ánh các phần khác nhau của hành trình.

### 3.3. Quy tắc cho lỗi, timeout, retry và hủy

Đây là các trường hợp dễ làm thay đổi mẫu số:

- **Timeout:** nếu người dùng không nhận được kết quả trong giới hạn đã định, sự kiện thường phải được tính là không tốt đối với SLI trải nghiệm tương ứng, kể cả khi backend hoàn tất sau đó.
- **Retry:** cần xác định đo mỗi lần thử hay một thao tác logic của người dùng. Nếu một thao tác thử ba lần mới thành công, chỉ tính lần cuối có thể che giấu trải nghiệm chậm và tải phát sinh.
- **Request trùng lặp:** cần phân biệt retry kỹ thuật với các thao tác độc lập để tránh đếm đôi hoặc bỏ sót.
- **Hủy bởi người dùng:** cần quy định khi nào hủy là một kết quả hợp lệ, khi nào là dấu hiệu timeout hoặc lỗi. Không nên tự động loại tất cả thao tác hủy khỏi mẫu số.
- **Lỗi phía client hoặc mạng:** nếu SLO nhằm đo trải nghiệm người dùng, cần xác định có bao gồm lỗi xảy ra trước khi request đến server hay không. Nguồn gateway đơn thuần có thể không nhìn thấy chúng.
- **Lỗi phụ thuộc:** nếu phụ thuộc khiến dịch vụ không hoàn thành luồng nghiệp vụ, lỗi đó thường vẫn thuộc trải nghiệm của dịch vụ tổng thể, dù nguyên nhân nằm ngoài đội sở hữu ứng dụng.
- **Traffic thử nghiệm và health check:** chỉ loại khi định nghĩa SLI nêu rõ và việc loại không che giấu một phần lưu lượng thật.

Quy tắc cần được áp dụng nhất quán qua các phiên bản. Khi thay đổi logic phân loại sự kiện, hãy ghi nhận thời điểm, tác động đến chuỗi dữ liệu và việc so sánh SLO trước/sau thay đổi.

### 3.4. Cửa sổ thời gian và cách tổng hợp

SLO cần nêu cửa sổ đánh giá: ví dụ 7 ngày, 28 ngày hoặc 30 ngày liên tục. Cửa sổ ngắn giúp phát hiện thay đổi nhanh nhưng biến động hơn; cửa sổ dài ổn định hơn nhưng có thể làm một đợt suy giảm ngắn bị pha loãng. Cửa sổ phải phù hợp với mục đích quản lý và cách tổ chức phản ứng.

Ngoài cửa sổ, hãy định nghĩa:

- Múi giờ hoặc quy ước timestamp, thường nên chuẩn hóa timestamp lưu trữ theo UTC.
- Cách xử lý ranh giới đầu và cuối cửa sổ, dữ liệu đến muộn và sự kiện được ghi nhận sau khi xử lý.
- Cách tổng hợp theo request, giao dịch, người dùng, tenant hoặc vùng.
- Có dùng rolling window hay calendar window và thời điểm báo cáo được chốt.
- Mức tối thiểu của mẫu số để công bố tỷ lệ; cách thể hiện khi traffic quá thấp.
- Quy tắc cho khoảng thời gian không có dữ liệu: thiếu dữ liệu không tự động được coi là 100% thành công.

Không nên lấy trung bình các tỷ lệ theo phút nếu số request mỗi phút khác nhau. Ví dụ, phút có 10 request và phút có 10.000 request không nên có trọng số bằng nhau khi tính tỷ lệ trên toàn cửa sổ. Hãy tổng hợp tử số và mẫu số phù hợp rồi tính tỷ lệ, hoặc dùng phương pháp tổng hợp đã được định nghĩa cho loại SLI đó.

### 3.5. Ngưỡng, đơn vị và thống kê

Mỗi phép đo cần nêu đơn vị và độ chính xác: mili giây hay giây, byte hay MiB, số giao dịch hay tỷ lệ phần trăm. Với latency, cần xác định dùng trung bình, phân vị hay tỷ lệ request dưới một ngưỡng. Trung bình có thể che khuất đuôi phân phối; p95 hoặc p99 cho thấy trải nghiệm ở nhóm request chậm hơn nhưng có thể dao động khi mẫu nhỏ.

Histogram thường phù hợp để tổng hợp latency qua nhiều instance vì giữ được phân phối theo bucket. Nếu chỉ lấy trung bình các p99 của từng instance, kết quả toàn dịch vụ có thể sai. Với SLO dạng “99% request hoàn tất dưới 300 ms”, có thể tính số request trong bucket phù hợp chia cho tổng request đủ điều kiện, miễn là histogram có độ phân giải và quy tắc biên ngưỡng phù hợp.

Ngưỡng nên được chọn dựa trên nhu cầu người dùng, hành vi nghiệp vụ, khả năng kỹ thuật và chi phí đạt được. Không nên chọn một con số chỉ vì công cụ giám sát có sẵn ngưỡng đó. Cần ghi rõ ngưỡng là bao gồm hay loại trừ giá trị đúng bằng ranh giới, và xử lý số liệu không hợp lệ như âm, null hoặc timestamp sai.

## 4. Đặt mục tiêu và ngân sách lỗi có ý nghĩa

Khi SLI và giới hạn đo đã rõ, nhóm mới chọn mức SLO. Mục tiêu phải cân bằng kỳ vọng người dùng, mức độ quan trọng của dịch vụ, năng lực hiện tại, chi phí dự phòng và khả năng hỗ trợ. SLO quá thấp có thể không bảo vệ trải nghiệm; SLO quá cao có thể tạo chi phí lớn hoặc khiến đội không còn không gian phát hành thay đổi.

Một cách bắt đầu là xem dữ liệu production trong một khoảng đủ đại diện, xác định mức chất lượng hiện tại và phân tích các sự cố từng ảnh hưởng đến người dùng. Sau đó, đối chiếu với yêu cầu kinh doanh và đặt mục tiêu có thể kiểm chứng. Mức hiện tại không tự động trở thành mức nên cam kết; nó chỉ là dữ liệu đầu vào.

### Ví dụ về ngân sách lỗi

Giả sử một dịch vụ có SLO tính sẵn sàng là 99,9% trong cửa sổ 30 ngày, với mẫu số là request hợp lệ. Tỷ lệ không đạt mục tiêu là 0,1%, tức phần ngân sách lỗi tương ứng bằng 0,001 lần số request đủ điều kiện trong cửa sổ đó.

Nếu trong 30 ngày có 10.000.000 request hợp lệ, ngân sách lỗi theo cách tính request là:

\[
10.000.000 \times (1-0,999)=10.000\text{ request}
\]

Đây là ví dụ số học để giải thích khái niệm. Cách áp dụng thực tế phụ thuộc định nghĩa SLI, cửa sổ, mức độ nghiêm trọng của từng lỗi và chính sách error budget của tổ chức. Một lỗi ảnh hưởng toàn bộ khách hàng trong vài phút có thể nghiêm trọng hơn nhiều lỗi nhỏ rải rác dù tổng số request lỗi giống nhau.

Ngân sách lỗi giúp đưa chất lượng vào quyết định phát hành. Khi ngân sách bị tiêu thụ nhanh, nhóm có thể tạm giảm thay đổi rủi ro cao, tập trung sửa nguyên nhân, tăng kiểm thử hoặc bổ sung năng lực. Cần xác định trước ai theo dõi ngân sách, ngưỡng nào kích hoạt hành động và ai có quyền quyết định ngoại lệ.

## 5. Xác định người sở hữu mục tiêu và trách nhiệm dữ liệu

Một mục tiêu chất lượng không nên thuộc sở hữu mơ hồ của “cả đội”. Cần phân biệt người chịu trách nhiệm cuối cùng về mục tiêu, người duy trì phép đo và người thực hiện hành động kỹ thuật.

### 5.1. Các lớp sở hữu

| Vai trò sở hữu | Trách nhiệm chính | Ví dụ đầu ra |
|---|---|---|
| **Service Owner / SLO Owner** | Chịu trách nhiệm cuối cùng về ý nghĩa, phạm vi, mức mục tiêu và việc rà soát SLO của dịch vụ | Định nghĩa SLI/SLO đã được thống nhất, quyết định khi mục tiêu không đạt |
| **Product Owner hoặc đại diện nghiệp vụ** | Xác nhận hành trình quan trọng, tác động người dùng và mức chất lượng cần thiết | Yêu cầu trải nghiệm, ưu tiên nghiệp vụ, quyết định tác động kinh doanh |
| **Application Owner / Development** | Duy trì instrumentation và logic nghiệp vụ cần thiết để đo kết quả ứng dụng | Metrics nghiệp vụ, phân loại kết quả, trace và kiểm thử instrumentation |
| **Observability / Platform Owner** | Duy trì pipeline telemetry, backend, dashboard nền tảng và chất lượng thu thập | Độ trễ pipeline, tỷ lệ mất dữ liệu, khả năng truy vấn và lưu trữ |
| **Operations / SRE** | Theo dõi SLO, cảnh báo, ngân sách lỗi và điều phối phản ứng | Dashboard vận hành, alert, báo cáo xu hướng và hành động xử lý |
| **Data Owner hoặc Security** | Xác định quy tắc truy cập, bảo vệ, lưu trữ và sử dụng dữ liệu đo | Chính sách dữ liệu, quyền truy cập, thời hạn lưu và kiểm soát thông tin nhạy cảm |

Ở đội nhỏ, một người có thể đảm nhiệm nhiều vai trò. Dù vậy, hồ sơ vẫn cần chỉ ra trách nhiệm nào người đó đang nắm và ai thay thế khi vắng mặt. Việc sở hữu SLO không có nghĩa người đó phải tự xây toàn bộ pipeline; nhưng họ phải bảo đảm có người chịu trách nhiệm cho từng phần và kết quả cuối cùng đáng tin cậy.

### 5.2. Phân biệt trách nhiệm về mục tiêu và trách nhiệm về nguồn đo

Service Owner chịu trách nhiệm về câu hỏi “mục tiêu này có phản ánh điều dịch vụ cần cung cấp không?”. Application Owner chịu trách nhiệm về việc ứng dụng phát ra sự kiện đúng nghĩa. Platform Owner chịu trách nhiệm về khả năng thu thập và lưu trữ telemetry. Operations chịu trách nhiệm theo dõi và kích hoạt phản ứng theo thỏa thuận. Product giúp xác định mức chất lượng cần thiết từ góc nhìn người dùng.

Ví dụ, nếu SLI giao dịch thành công giảm vì ứng dụng phát nhãn `success` quá sớm, Application Owner cần sửa instrumentation hoặc luồng nghiệp vụ. Nếu sự kiện không đến backend vì collector mất dữ liệu, Platform Owner cần xử lý pipeline. Nếu dữ liệu đúng nhưng cảnh báo không đến người trực, Operations cần sửa routing hoặc quy trình trực. Service Owner điều phối các bên và quyết định cách cập nhật mục tiêu hoặc đánh giá readiness khi khoảng trống được xử lý.

### 5.3. Ma trận trách nhiệm tham khảo

| Hoạt động | Product | Service Owner | Development | Platform | Operations | Security/Data |
|---|---:|---:|---:|---:|---:|---:|
| Xác định hành trình và tác động người dùng | A/R | C | C | I | C | C |
| Phê duyệt định nghĩa SLI/SLO của dịch vụ | C | A | R | C | R | C |
| Instrumentation kết quả nghiệp vụ | I | C | A/R | C | C | C |
| Duy trì pipeline telemetry dùng chung | I | C | C | A/R | C | C |
| Dashboard và cảnh báo SLO | I | C | R | R | A | I |
| Rà soát ngân sách lỗi và hành động vận hành | C | A | R | C | R | I |
| Chính sách truy cập và lưu trữ dữ liệu đo | I | C | R | R | C | A |
| Rà soát SLO sau thay đổi lớn | C | A | R | R | R | C |

Đây là ma trận tham khảo, cần điều chỉnh theo tổ chức. Mỗi hoạt động nên có một A rõ ràng. Nếu vai trò hoặc quyền hạn không khớp với thực tế, phải cập nhật trước khi dùng ma trận làm căn cứ bàn giao.

## 6. Đưa định nghĩa SLI/SLO vào tài liệu có thể kiểm chứng

Một SLO cần đủ thông tin để một người khác có thể tính lại kết quả mà không phải đoán ý người viết. Nên lưu ít nhất các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Tên và mục đích | Mục tiêu đang bảo vệ trải nghiệm hoặc năng lực nào |
| Service và scope | Dịch vụ, môi trường, vùng, endpoint, luồng hoặc tenant được đo |
| SLI | Công thức, tử số, mẫu số hoặc cách tổng hợp |
| Nguồn đo | Hệ thống tạo dữ liệu, metric/event, pipeline và liên kết dashboard |
| Quy tắc sự kiện | Định nghĩa thành công, lỗi, timeout, retry, hủy và loại trừ |
| Cửa sổ | Độ dài cửa sổ, kiểu rolling/calendar, múi giờ và quy tắc dữ liệu đến muộn |
| Mục tiêu và ngưỡng | Giá trị, đơn vị, quy tắc so sánh và mức tối thiểu của mẫu |
| Chủ sở hữu | Service Owner, owner nguồn dữ liệu, owner pipeline và người trực theo dõi |
| Hành động | Cảnh báo, escalation, quy trình khi ngân sách lỗi suy giảm hoặc cạn |
| Phiên bản và lịch sử | Ngày hiệu lực, thay đổi định nghĩa, người phê duyệt và lý do |

Ví dụ dưới đây minh họa cách ghi một mục tiêu; các con số và tên metric không phải chuẩn áp dụng cho mọi dịch vụ:

```yaml
service: checkout
environment: production
objective:
  name: checkout_transaction_success
  purpose: "Đo khả năng hoàn tất giao dịch mua hàng của người dùng"
  sli:
    type: ratio
    numerator: "Giao dịch hợp lệ đạt trạng thái confirmed"
    denominator: "Tất cả giao dịch hợp lệ được bắt đầu trong phạm vi đo"
    source: "Order service business events"
    metric_pipeline: "production-telemetry"
    exclusions:
      - "Giao dịch sandbox được gắn nhãn riêng"
    failure_rules:
      - "Timeout trước khi có kết quả confirmed"
      - "Giao dịch bị từ chối do lỗi hệ thống"
      - "Giao dịch bị xử lý trùng hoặc sai trạng thái"
  slo:
    target: 0.999
    comparison: greater_than_or_equal
    window: 30d
  measurement:
    timestamp: "UTC event completion time"
    minimum_sample: "Được định nghĩa trong chính sách SLO của dịch vụ"
    missing_data: "Hiển thị unknown và cảnh báo chất lượng pipeline"
  ownership:
    service_owner: checkout-service-owner
    business_owner: checkout-product-owner
    instrumentation_owner: checkout-development
    pipeline_owner: observability-platform
    operational_owner: checkout-operations
  review:
    effective_from: "2026-12-01"
    reassess_on:
      - "Thay đổi định nghĩa giao dịch confirmed"
      - "Thay đổi event schema hoặc telemetry pipeline"
      - "Thay đổi phạm vi vùng hoặc nhóm người dùng"
```

Trong ví dụ, `target: 0.999` biểu diễn mục tiêu 99,9% khi tỷ lệ được tính theo định nghĩa đã ghi. Cấu hình thật cần dùng cú pháp và kiểu dữ liệu mà hệ thống quản lý SLO hỗ trợ. Không nên sao chép nguyên ví dụ nếu sự kiện nghiệp vụ, phạm vi hoặc chính sách của dịch vụ khác.

## 7. Kiểm tra chất lượng phép đo trước khi tin vào dashboard

Dashboard hiển thị một con số không có nghĩa con số đó đã đúng. Trước khi dùng nó làm căn cứ ORR hoặc quyết định phát hành, cần xác minh đường đi từ sự kiện gốc đến SLI.

### 7.1. Đối chiếu với dữ liệu độc lập

Chọn một khoảng thời gian và tập giao dịch có thể kiểm tra. So sánh số lượng sự kiện trong ứng dụng, gateway, hệ thống nghiệp vụ và kết quả trên dashboard. Chênh lệch có thể xuất phát từ thời điểm ghi nhận, retry, lọc traffic, mất telemetry hoặc khác biệt định nghĩa. Hãy giải thích được chênh lệch trước khi chốt SLO.

### 7.2. Thử các tình huống biên

Kiểm tra phép đo khi:

- Có request thành công và request thất bại.
- Request timeout ở gateway nhưng backend hoàn tất muộn.
- Một thao tác có nhiều lần retry.
- Người dùng hủy giữa chừng.
- Có traffic health check hoặc synthetic probe.
- Một vùng hoặc một tenant bị lỗi trong khi phần còn lại vẫn hoạt động.
- Không có traffic trong một khoảng thời gian.
- Collector hoặc backend telemetry tạm ngừng nhận dữ liệu.
- Sự kiện đến muộn hoặc timestamp bị lệch.

Kết quả thử cần cho thấy sự kiện được tính hoặc loại như thế nào. Nếu một trường hợp không có quy tắc, định nghĩa SLI chưa đủ rõ.

### 7.3. Theo dõi chất lượng nguồn đo

Ngoài SLI của dịch vụ, cần có tín hiệu cho pipeline đo lường:

- Tỷ lệ event bị drop hoặc bị từ chối.
- Độ trễ từ lúc sự kiện phát sinh đến khi xuất hiện trên dashboard.
- Số instance hoặc phiên bản không phát telemetry như kỳ vọng.
- Sự thay đổi bất thường của cardinality hoặc nhãn metric.
- Trạng thái scrape, collector, exporter, queue và backend lưu trữ.
- Tình trạng quyền truy cập, retention và khả năng truy vấn lịch sử.

Không dùng việc pipeline không có dữ liệu làm bằng chứng dịch vụ không có lỗi. Khi không đủ dữ liệu, cần biểu diễn trạng thái đo lường là unknown hoặc data unavailable, đồng thời cảnh báo cho owner của nguồn đo.

### 7.4. Kiểm soát thay đổi định nghĩa

Thay đổi tên metric, nhãn, event schema, cách phân loại lỗi hoặc nguồn dữ liệu có thể làm chuỗi SLI bị đứt hoặc thay đổi ý nghĩa. Mỗi thay đổi cần có:

- Lý do và phạm vi thay đổi.
- Người sở hữu và người phê duyệt định nghĩa mới.
- Thời điểm bắt đầu áp dụng và cách xử lý dữ liệu cũ.
- Kiểm tra đối chiếu trước và sau thay đổi.
- Cập nhật dashboard, cảnh báo, runbook và tài liệu ORR có liên quan.

Không ghép hai chuỗi số liệu có định nghĩa khác nhau thành một xu hướng liên tục mà không ghi chú. Nếu không thể so sánh trực tiếp, hãy đánh dấu điểm thay đổi và giải thích trong báo cáo.

## 8. Từ SLI/SLO đến cảnh báo và hành động

Mục tiêu chất lượng có ích khi kết quả đo dẫn đến quyết định. Cảnh báo nên tập trung vào nguy cơ ảnh hưởng đến người dùng hoặc tiêu thụ ngân sách lỗi nhanh, có owner nhận và hành động tiếp theo.

Với SLO theo cửa sổ dài, chỉ cảnh báo khi tỷ lệ hiện tại vượt ngưỡng trong một phút có thể tạo nhiều cảnh báo nhiễu. Một số tổ chức dùng cảnh báo theo tốc độ tiêu thụ ngân sách lỗi (burn rate), kết hợp cửa sổ ngắn và dài để phân biệt suy giảm nghiêm trọng với biến động nhỏ. Cách tính cần khớp với SLI và cửa sổ SLO; không áp dụng máy móc cùng một ngưỡng cho mọi dịch vụ.

Mỗi cảnh báo cần nêu:

- SLI/SLO liên quan và phạm vi đang bị ảnh hưởng.
- Điều kiện kích hoạt, cửa sổ và mức độ nghiêm trọng.
- Người hoặc đội nhận, kênh thông báo và đường chuyển cấp.
- Dashboard, runbook và các bước kiểm tra ban đầu.
- Điều kiện xác nhận cảnh báo đã hết và ai có quyền đóng sự cố.

Người sở hữu mục tiêu cần xem xét cả số liệu lẫn hành động: SLO không đạt có dẫn đến việc điều tra và ưu tiên khắc phục không? Ngân sách lỗi suy giảm có làm thay đổi quyết định phát hành không? Nếu cảnh báo liên tục bị bỏ qua, cần xem lại ngưỡng, chất lượng phép đo, trách nhiệm nhận và khả năng hành động.

## 9. Duy trì mục tiêu khi dịch vụ thay đổi

Định nghĩa SLI/SLO có thể mất hiệu lực khi hành trình người dùng, kiến trúc, traffic, phụ thuộc hoặc cách thu thập dữ liệu thay đổi. Cần đánh giá lại khi:

- Thêm endpoint, luồng nghiệp vụ hoặc nhóm người dùng mới.
- Thay đổi định nghĩa thành công, trạng thái giao dịch hoặc cách retry.
- Tách/gộp dịch vụ, đổi gateway, chuyển vùng hoặc thay đổi topology.
- Thêm nhà cung cấp, hàng đợi, database hoặc phụ thuộc quan trọng.
- Thay đổi metric, event schema, sampling, pipeline hoặc retention.
- SLO liên tục không đạt hoặc luôn đạt với biên quá lớn khiến mục tiêu không còn hữu ích.
- Có sự cố cho thấy chỉ số hiện tại bỏ sót tác động người dùng.
- Thay đổi người sở hữu, đội trực hoặc mô hình hỗ trợ.

Vòng rà soát nên gồm các bước:

1. Xác định thay đổi ảnh hưởng đến hành trình, nguồn dữ liệu hay giới hạn đo nào.
2. Kiểm tra định nghĩa hiện tại có còn đại diện cho trải nghiệm và phạm vi dịch vụ không.
3. Chạy đối chiếu hoặc thử instrumentation nếu nguồn đo thay đổi.
4. Cập nhật SLI/SLO, owner, dashboard, cảnh báo và runbook liên quan.
5. Ghi ngày hiệu lực, lý do và tác động đến khả năng so sánh lịch sử.
6. Xác nhận kết quả trong ORR hoặc quy trình quản lý thay đổi phù hợp với mức rủi ro.

```mermaid
flowchart TD
    A[Kỳ vọng người dùng và nghiệp vụ] --> B[Chọn thuộc tính chất lượng]
    B --> C[Định nghĩa SLI và ranh giới đo]
    C --> D[Chọn nguồn dữ liệu và kiểm tra chất lượng]
    D --> E[Chỉ định SLO Owner và data owners]
    E --> F[Đối chiếu, thử tình huống biên]
    F --> G{Phép đo đáng tin cậy?}
    G -->|Chưa| H[Sửa instrumentation hoặc pipeline]
    H --> D
    G -->|Có| I[Đặt SLO và cấu hình cảnh báo]
    I --> J[Theo dõi production và ngân sách lỗi]
    J --> K{Có thay đổi hoặc tín hiệu bất thường?}
    K -->|Không| J
    K -->|Có| L[Rà soát nguồn, phạm vi, owner và mục tiêu]
    L --> C
```

## 10. Ví dụ thực tế: đo chất lượng luồng checkout

Một cửa hàng trực tuyến muốn bảo đảm người mua có thể hoàn tất giao dịch. Nhóm bắt đầu bằng hai câu hỏi: giao dịch có được xác nhận đúng không, và người mua phải chờ bao lâu để nhận kết quả?

**Nguồn đo:** Order service phát sự kiện khi giao dịch chuyển sang trạng thái `confirmed`; gateway và ứng dụng cung cấp metrics, trace để chẩn đoán request; dữ liệu client bổ sung thời gian người mua chờ trên giao diện. Hệ thống đơn hàng là nguồn quyết định trạng thái nghiệp vụ cuối cùng. Gateway không được dùng một mình để kết luận giao dịch thành công.

**Giới hạn đo:** chỉ tính giao dịch production do người mua khởi tạo trong các luồng checkout được hỗ trợ; định nghĩa rõ giao dịch hợp lệ, giao dịch sandbox, hủy chủ động, timeout và lỗi hệ thống. SLI thành công tính theo giao dịch logic, không tính mỗi lần retry như một giao dịch mới. SLI độ trễ đo từ khi người mua xác nhận thanh toán đến khi giao diện nhận được kết quả cuối cùng; các giao dịch đang chờ được theo dõi riêng để tránh biến mất khỏi mẫu số.

**Mục tiêu:** Product và Service Owner thống nhất mục tiêu theo mức ảnh hưởng kinh doanh; ví dụ minh họa có thể đặt tỷ lệ giao dịch hợp lệ được xác nhận thành công tối thiểu 99,9% trong cửa sổ 30 ngày và một mục tiêu riêng cho tỷ lệ giao dịch hoàn tất dưới ngưỡng thời gian đã chọn. Các giá trị cuối cùng cần dựa trên dữ liệu, kỳ vọng người dùng và khả năng vận hành thực tế.

**Người sở hữu:** Service Owner chịu trách nhiệm cuối cùng về mục tiêu checkout; Product xác nhận ý nghĩa nghiệp vụ; Development duy trì sự kiện `confirmed` và instrumentation; Platform duy trì pipeline telemetry; Operations theo dõi SLO, cảnh báo và ngân sách lỗi; Security/Data kiểm soát quyền truy cập và thời gian lưu dữ liệu.

Khi dashboard báo tỷ lệ thành công tăng bất thường lên 100% ngay sau khi thay đổi mã nguồn, nhóm không nên lập tức kết luận chất lượng đã tốt hơn. Có thể instrumentation mới đang phát `success` khi request được nhận thay vì khi đơn hàng được xác nhận. Đối chiếu với order ledger sẽ phát hiện chênh lệch. Development sửa sự kiện, Platform xác minh pipeline, Service Owner phê duyệt định nghĩa đã sửa và Operations cập nhật dashboard/cảnh báo. Nếu sự thay đổi làm mất khả năng so sánh chuỗi lịch sử, báo cáo cần ghi rõ thời điểm chuyển định nghĩa.

Ví dụ này cho thấy nguồn đo, ranh giới và người sở hữu tạo thành một hợp đồng vận hành. Nếu thiếu một phần, con số SLO có thể đúng về mặt tính toán nhưng sai về ý nghĩa.

## 11. Những sai lầm thường gặp

- **Chọn metric vì công cụ có sẵn:** CPU hoặc số HTTP 200 dễ lấy nhưng có thể không phản ánh điều người dùng cần. Hãy bắt đầu từ hành trình và kết quả nghiệp vụ.
- **Không định nghĩa mẫu số:** tỷ lệ thành công thay đổi khi nhóm lọc request khác nhau. Ghi rõ sự kiện đủ điều kiện và lý do loại trừ.
- **Đo ở sai ranh giới:** gateway có thể không biết giao dịch bất đồng bộ đã hoàn tất; client có thể không biết trạng thái ghi dữ liệu cuối cùng. Chọn điểm đo phù hợp câu hỏi.
- **Đếm retry như những giao dịch độc lập:** điều này có thể làm tăng mẫu số hoặc che khuất trải nghiệm của một thao tác logic. Quy định rõ đơn vị đếm.
- **Coi thiếu dữ liệu là thành công:** telemetry bị mất không chứng minh dịch vụ hoạt động tốt. Cần trạng thái unknown và cảnh báo pipeline.
- **Dùng trung bình để che giấu đuôi latency:** xem phân vị hoặc tỷ lệ request dưới ngưỡng khi trải nghiệm ở nhóm chậm quan trọng.
- **Đặt mục tiêu không có căn cứ:** mục tiêu cần dựa trên kỳ vọng người dùng, dữ liệu và mức đầu tư có thể duy trì.
- **Không chỉ định owner:** dashboard có thể tồn tại nhưng không ai chịu trách nhiệm rà soát, sửa nguồn đo hoặc phản ứng khi SLO vi phạm.
- **Không quản lý thay đổi định nghĩa:** metric mới có thể không còn so sánh được với dữ liệu cũ. Ghi lịch sử và ngày hiệu lực.
- **Đưa SLO vào ORR mà không thử phép đo:** trước khi dùng làm bằng chứng readiness, phải kiểm tra nguồn, ranh giới, cảnh báo và người nhận.

Trước khi chốt một mục tiêu chất lượng, hãy bảo đảm người đọc có thể trả lời: đo điều gì, đo ở đâu, tính những sự kiện nào, trong khoảng thời gian nào, dữ liệu thiếu được xử lý ra sao, ai sở hữu mục tiêu và ai hành động khi mục tiêu không đạt. Khi những câu trả lời này được ghi rõ và kiểm chứng trong production, SLI/SLO trở thành công cụ điều hành đáng tin cậy để đánh giá readiness, ưu tiên cải thiện và bàn giao dịch vụ an toàn.
