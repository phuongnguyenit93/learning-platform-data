# Ưu tiên phát triển theo tác động, tần suất sử dụng và chi phí duy trì

Một Internal Developer Platform (IDP) thường nhận được nhiều yêu cầu hơn khả năng thực hiện của đội ngũ nền tảng: tạo thêm template, hỗ trợ loại database mới, cải thiện pipeline, bổ sung dashboard, tự động hóa cấp quyền hoặc xử lý một điểm nghẽn trong quy trình triển khai. Nếu ưu tiên chỉ dựa trên người yêu cầu lớn tiếng nhất hoặc tính năng mới nhất, roadmap dễ bị phân mảnh và đội ngũ có thể đầu tư vào những năng lực ít người dùng trong khi các vấn đề gây tốn thời gian hàng ngày vẫn tồn tại.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, nền tảng được xem như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Vì vậy, quyết định ưu tiên cần dựa trên giá trị mà năng lực mang lại cho các nhóm phát triển và tổ chức, tần suất họ cần năng lực đó, cùng chi phí để xây dựng và duy trì nó theo thời gian.

## 1. Vì sao cần một cách ưu tiên rõ ràng?

Platform team thường phục vụ nhiều nhóm có nhu cầu khác nhau. Một nhóm muốn hỗ trợ runtime mới; nhóm khác muốn giảm thời gian chờ database; bộ phận bảo mật yêu cầu thêm kiểm soát; nhóm vận hành muốn cải thiện cảnh báo; lãnh đạo muốn giảm chi phí hạ tầng. Mỗi yêu cầu đều có thể hợp lý trong phạm vi của người đề xuất, nhưng tổng nguồn lực của platform team có giới hạn.

Không có nguyên tắc ưu tiên, một số tình huống thường xuất hiện:

- Roadmap bị chi phối bởi yêu cầu khẩn cấp của một nhóm, trong khi vấn đề lặp lại của nhiều nhóm bị trì hoãn.
- Đội ngũ liên tục bổ sung tính năng nhưng không đo được thời gian hoặc công sức mà lập trình viên tiết kiệm được.
- Các tích hợp ít được sử dụng vẫn phải nâng cấp, vá lỗi, hỗ trợ và duy trì tương thích.
- Nhiều cách làm riêng được thêm vào platform, khiến sản phẩm phức tạp và khó vận hành.
- Nợ kỹ thuật, bảo mật và độ tin cậy bị đẩy xuống cuối backlog vì lợi ích của chúng khó nhìn thấy ngay.
- Nhóm phát triển không hiểu vì sao yêu cầu của mình được chọn hoặc bị hoãn.

Một mô hình ưu tiên tốt giúp trả lời ba câu hỏi: vấn đề nào đáng giải quyết nhất, có bao nhiêu người và công việc bị ảnh hưởng, và tổng chi phí sở hữu năng lực đó là bao nhiêu. Kết quả không phải một con số tự động quyết định roadmap; đó là cơ sở để các bên thảo luận và đưa ra quyết định có thể giải thích.

## 2. Bắt đầu từ tác động đối với người dùng và tổ chức

Tác động (impact) là mức thay đổi có ý nghĩa mà một cải tiến tạo ra khi giải quyết một vấn đề. Với platform, tác động thường thể hiện qua trải nghiệm lập trình viên, tốc độ đưa thay đổi đến production, độ tin cậy, an toàn và hiệu quả sử dụng tài nguyên.

Không nên đánh đồng tác động với số lượng tính năng hoặc mức độ phức tạp kỹ thuật. Một thay đổi nhỏ trong quy trình cấp môi trường có thể loại bỏ nhiều giờ chờ đợi của hàng chục nhóm. Ngược lại, một tích hợp công nghệ mới có thể rất thú vị nhưng chỉ phục vụ một workload thử nghiệm.

### 2.1. Các loại tác động thường gặp

| Loại tác động | Ví dụ kết quả cần cải thiện | Cách quan sát |
|---|---|---|
| Năng suất lập trình viên | Giảm thời gian tạo service, cấu hình môi trường hoặc triển khai | Thời gian hoàn thành tác vụ, số bước thủ công |
| Tốc độ phân phối | Giảm thời gian từ commit đến production | Lead time for changes, thời gian chờ pipeline |
| Độ tin cậy | Giảm lỗi triển khai, giảm thời gian khôi phục | Change failure rate, MTTR, SLO |
| Bảo mật và tuân thủ | Giảm cấu hình sai, tăng tỷ lệ kiểm soát được thực thi | Tỷ lệ vi phạm, thời gian xử lý phát hiện |
| Chi phí | Giảm tài nguyên nhàn rỗi, giảm công sức vận hành | Chi phí trên workload, giờ hỗ trợ |
| Khả năng tự phục vụ | Giảm phụ thuộc vào ticket và thao tác của platform team | Tỷ lệ workflow tự hoàn tất, thời gian chờ |
| Khả năng mở rộng tổ chức | Onboard nhóm mới nhanh hơn, giảm công việc lặp lại | Thời gian onboarding, số nhóm áp dụng |

Một yêu cầu có thể tạo ra nhiều loại tác động. Ví dụ, template service mới có thể rút ngắn thời gian khởi tạo, đưa kiểm tra bảo mật vào sớm và giảm số lỗi cấu hình. Khi đánh giá, hãy xác định kết quả chính và các lợi ích phụ để tránh đếm cùng một lợi ích nhiều lần.

### 2.2. Phân biệt tác động trực tiếp và gián tiếp

Tác động trực tiếp có thể đo ngay tại tác vụ được cải thiện. Ví dụ, thời gian tạo một service giảm từ hai ngày xuống một giờ. Tác động gián tiếp có thể xuất hiện ở bước sau: nhóm phát triển bắt đầu thử nghiệm nhiều ý tưởng hơn vì việc tạo môi trường dễ dàng, hoặc sự cố giảm nhờ cấu hình chuẩn.

Cần tránh khẳng định lợi ích gián tiếp khi chưa có bằng chứng. Có thể ghi chúng như giả thuyết cần kiểm chứng, sau đó theo dõi dữ liệu sử dụng và phản hồi sau khi phát hành.

### 2.3. Xác định baseline trước khi chọn giải pháp

Trước khi ưu tiên một cải tiến, hãy đo trạng thái hiện tại:

- Người dùng thực hiện tác vụ nào và mất bao lâu?
- Họ phải chờ ở bước nào?
- Có bao nhiêu lần thao tác thủ công hoặc yêu cầu hỗ trợ?
- Tỷ lệ thất bại và nguyên nhân phổ biến là gì?
- Tác động đến nhóm nào, workload nào và kết quả kinh doanh nào?

Nếu chưa có dữ liệu, có thể phỏng vấn người dùng, quan sát một số lần thực hiện tác vụ, phân tích ticket hoặc lấy mẫu log. Cần ghi rõ mức độ tin cậy của ước lượng để không tạo cảm giác chính xác giả.

## 3. Tần suất sử dụng và phạm vi người dùng

Tần suất sử dụng (usage frequency) cho biết một năng lực được sử dụng thường xuyên đến mức nào trong công việc thực tế. Một tính năng được dùng nhiều lần mỗi ngày có thể tạo ra lợi ích tích lũy lớn. Tuy nhiên, tần suất cao không tự động đồng nghĩa với tác động cao; một tác vụ thường xuyên nhưng chỉ tiết kiệm vài giây có thể kém quan trọng hơn một tác vụ hiếm gặp nhưng ngăn ngừa sự cố nghiêm trọng.

Cần tách hai khái niệm:

- **Tần suất:** mỗi người hoặc mỗi workload sử dụng năng lực bao nhiêu lần trong một khoảng thời gian.
- **Phạm vi tiếp cận:** có bao nhiêu người, nhóm hoặc service thực sự bị ảnh hưởng.

Ví dụ, một tính năng có thể được một nhóm sử dụng hàng trăm lần mỗi ngày, trong khi một template được hàng chục nhóm dùng vài lần mỗi tháng. Cả hai đều có giá trị, nhưng cách tính tổng lợi ích khác nhau.

### 3.1. Đo tần suất phù hợp với loại năng lực

| Loại năng lực | Đơn vị tần suất có thể dùng |
|---|---|
| Template tạo service | Số service mới được tạo mỗi tháng |
| Self-service API cấp tài nguyên | Số yêu cầu cấp phát hoặc thay đổi mỗi tuần |
| Pipeline triển khai | Số lần chạy pipeline hoặc deployment mỗi ngày |
| Secret và chứng thư | Số workload hoặc lần luân chuyển được hỗ trợ |
| Service catalog | Số người dùng hoạt động, lượt tìm kiếm và lượt mở trang service |
| Công cụ xử lý sự cố | Số phiên điều tra hoặc sự cố có sử dụng |
| Backup và phục hồi | Số workload được bảo vệ, số lần kiểm tra restore |
| Onboarding | Số lập trình viên hoặc nhóm mới trong một quý |

Đối với một số năng lực, người dùng không cần tương tác trực tiếp để nhận được giá trị. Ví dụ, guardrail bảo mật chạy tự động trong mỗi pipeline có thể có giá trị lớn dù người dùng ít khi mở giao diện của nó. Khi đó cần đo số lần kiểm tra được thực thi, số workload được bảo vệ và số vấn đề được phát hiện.

### 3.2. Không để tần suất làm lu mờ năng lực quan trọng nhưng ít dùng

Một cơ chế khôi phục dữ liệu có thể chỉ được dùng khi có sự cố, nhưng hậu quả nếu không có nó rất lớn. Một kiểm soát tuân thủ có thể chạy định kỳ hoặc chỉ được kiểm tra trong một đợt đánh giá. Những năng lực này không nên bị xếp hạng thấp chỉ vì số lượt sử dụng ít.

Với năng lực hiếm khi dùng nhưng ảnh hưởng lớn, hãy đánh giá theo mức độ rủi ro được giảm thiểu, mức độ nghiêm trọng của hậu quả và yêu cầu bắt buộc. Có thể đưa chúng vào nhóm ưu tiên riêng về reliability, security hoặc compliance thay vì so sánh thuần túy với tính năng tiện ích hàng ngày.

### 3.3. Phân biệt người dùng đăng ký và người dùng thực sự đạt giá trị

Số tài khoản có quyền truy cập không phản ánh mức sử dụng thực. Một template có thể được công bố cho toàn tổ chức nhưng chỉ một nhóm dùng. Một trang catalog có nhiều lượt xem nhưng không giúp người dùng tìm đúng owner. Hãy đo hành động hoàn tất: service được tạo, tài nguyên được cấp, pipeline được triển khai thành công hoặc người dùng tìm được thông tin cần thiết.

## 4. Chi phí duy trì và tổng chi phí sở hữu

Chi phí duy trì (maintenance cost) là công sức và nguồn lực phải bỏ ra liên tục để một năng lực tiếp tục hoạt động, an toàn và hữu ích. Với platform, chi phí này thường kéo dài qua nhiều năm và có thể lớn hơn chi phí phát triển ban đầu.

Một tích hợp có vẻ rẻ khi triển khai có thể tạo ra gánh nặng lâu dài nếu phải hỗ trợ nhiều phiên bản, xử lý sự cố thường xuyên hoặc phụ thuộc vào một dịch vụ bên ngoài thay đổi liên tục.

### 4.1. Những thành phần của chi phí duy trì

| Thành phần | Ví dụ |
|---|---|
| Nâng cấp và tương thích | Nâng version runtime, SDK, plugin, API hoặc template |
| Hỗ trợ người dùng | Giải đáp ticket, xử lý yêu cầu cấu hình và hướng dẫn sử dụng |
| Vận hành | Theo dõi availability, xử lý alert, backup và phục hồi |
| Bảo mật | Vá lỗ hổng, xoay vòng secret, cập nhật chứng thư, xử lý phát hiện |
| Tích hợp | Theo dõi thay đổi từ cloud provider, identity provider hoặc công cụ CI/CD |
| Tài liệu và onboarding | Cập nhật hướng dẫn, ví dụ, runbook và khóa đào tạo |
| Hạ tầng | Chi phí compute, storage, license, network và telemetry |
| Độ phức tạp | Số nhánh cấu hình, ngoại lệ, phiên bản và thành phần phải hỗ trợ |

Chi phí duy trì cần được ước lượng theo vòng đời dự kiến. Một tính năng chỉ dùng trong thử nghiệm vài tuần có thể chấp nhận mức bảo trì khác với một API cốt lõi sẽ được hàng trăm service phụ thuộc trong nhiều năm.

### 4.2. Tách chi phí xây dựng khỏi chi phí duy trì

Hai loại chi phí này cần được nhìn riêng:

- **Chi phí xây dựng:** thiết kế, phát triển, kiểm thử, tích hợp, di chuyển dữ liệu và triển khai ban đầu.
- **Chi phí duy trì:** nâng cấp, hỗ trợ, xử lý sự cố, kiểm soát bảo mật, hạ tầng và tương thích trong suốt vòng đời.

Một năng lực có chi phí xây dựng thấp nhưng bảo trì cao có thể làm giảm năng lực thực hiện roadmap trong tương lai. Ngược lại, một khoản đầu tư ban đầu lớn để tạo API ổn định hoặc tự động hóa có thể giảm nhiều công việc thủ công về sau.

### 4.3. Chi phí cơ hội và độ phức tạp tích lũy

Mỗi tính năng mới tạo thêm một phần bề mặt cần kiểm thử, tài liệu hóa và hỗ trợ. Khi số template, plugin, loại runtime và ngoại lệ tăng, platform team phải duy trì nhiều tổ hợp cấu hình. Chi phí này không chỉ là số giờ sửa lỗi mà còn là thời gian người dùng phải học, lựa chọn và xử lý khác biệt.

Hãy đánh giá liệu năng lực mới có thể thay thế một giải pháp cũ, hợp nhất nhiều cách làm hay chỉ thêm một lựa chọn nữa. Một cải tiến tốt đôi khi là loại bỏ đường đi không còn cần thiết và giảm số biến thể mà tổ chức phải hỗ trợ.

## 5. Một mô hình chấm điểm để so sánh yêu cầu

Có thể dùng một mô hình đơn giản để sắp xếp các yêu cầu trong cùng một nhóm đầu tư. Mô hình dưới đây sử dụng tác động, tần suất, phạm vi người dùng và độ tin cậy của ước lượng ở phía lợi ích; chi phí xây dựng và duy trì ở phía chi phí.

Định nghĩa các biến trên thang điểm từ 1 đến 5:

| Biến | Ý nghĩa | Điểm cao thể hiện |
|---|---|---|
| I — Impact | Mức tác động trên mỗi người dùng hoặc quy trình bị ảnh hưởng | Cải thiện lớn về năng suất, độ tin cậy, an toàn hoặc kết quả |
| F — Frequency | Mức thường xuyên sử dụng trong khoảng thời gian đã chọn | Năng lực được dùng thường xuyên |
| R — Reach | Phạm vi người dùng, nhóm hoặc workload hưởng lợi | Nhiều đối tượng được hưởng lợi |
| C — Confidence | Độ tin cậy của dữ liệu và giả thuyết | Có bằng chứng tốt; quy đổi từ 0,5 đến 1,0 |
| E — Effort | Công sức xây dựng ban đầu | Điểm cao cần nhiều công sức |
| M — Maintenance | Gánh nặng duy trì hàng năm | Điểm cao cần nhiều công sức hoặc chi phí định kỳ |

Một chỉ số sàng lọc có thể tính như sau:

\[
Priority = \frac{I \times F \times R \times C}{E + 2M}
\]

Trong công thức này, chi phí duy trì được tính với hệ số 2 để phản ánh một giai đoạn kế hoạch hai năm. Tổ chức có thể thay đổi thời hạn hoặc hệ số theo vòng đời thực tế của năng lực. Điểm C dùng giá trị từ 0,5 đến 1,0; nếu chưa có dữ liệu, nên dùng mức thận trọng và ghi rõ giả định.

Công thức giúp so sánh tương đối các đề xuất được chấm theo cùng quy tắc. Nó không phải công thức tài chính chính xác và không thay thế đánh giá rủi ro, phụ thuộc hay yêu cầu bắt buộc. Không nên dùng điểm số để tự động từ chối một công việc bảo mật hoặc tuân thủ.

### 5.1. Quy ước thang điểm

Có thể thống nhất quy ước như sau:

| Điểm | Impact | Frequency | Reach | Effort hoặc Maintenance |
|---|---|---|---|---|
| 1 | Cải thiện nhỏ, ít ảnh hưởng | Hiếm, vài lần mỗi năm | Một người hoặc một workload | Rất thấp |
| 2 | Cải thiện trong một bước nhỏ | Vài lần mỗi tháng | Một nhóm nhỏ | Thấp |
| 3 | Cải thiện rõ một quy trình | Hàng tuần | Một số nhóm | Trung bình |
| 4 | Cải thiện lớn trong công việc thường xuyên | Hàng ngày | Nhiều nhóm | Cao |
| 5 | Tác động lớn đến năng lực hoặc rủi ro trọng yếu | Nhiều lần mỗi ngày hoặc liên tục | Phần lớn tổ chức hoặc nhiều workload trọng yếu | Rất cao |

Đối với Effort và Maintenance, điểm càng cao nghĩa là chi phí càng lớn. Với Impact, Frequency và Reach, điểm càng cao nghĩa là lợi ích tiềm năng càng lớn. Cần ghi thêm mô tả thực tế cho từng điểm để người chấm không chỉ chọn số theo cảm tính.

### 5.2. Ví dụ so sánh hai đề xuất

Giả sử platform team đang cân nhắc hai việc:

- **Đề xuất A:** cải thiện template và quy trình tạo service để nhiều nhóm có thể khởi tạo repository, pipeline và metadata nhanh hơn.
- **Đề xuất B:** xây một dashboard chuyên biệt cho một loại workload được một nhóm sử dụng không thường xuyên.

| Tiêu chí | A: Cải thiện template | B: Dashboard chuyên biệt |
|---|---:|---:|
| Impact (I) | 4 | 3 |
| Frequency (F) | 5 | 2 |
| Reach (R) | 5 | 2 |
| Confidence (C) | 0,8 | 0,9 |
| Effort (E) | 3 | 2 |
| Maintenance (M) | 2 | 1 |
| Priority | 11,43 | 2,70 |

Với đề xuất A:

\[
\frac{4 \times 5 \times 5 \times 0,8}{3 + 2 \times 2}
= \frac{80}{7} \approx 11,43
\]

Với đề xuất B:

\[
\frac{3 \times 2 \times 2 \times 0,9}{2 + 2 \times 1}
= \frac{10,8}{4} = 2,70
\]

Theo các giả định này, A có mức ưu tiên cao hơn vì cải thiện một công việc thường xuyên cho nhiều nhóm. B có thể vẫn đáng làm nếu workload đó có yêu cầu đặc biệt hoặc dashboard giúp giảm một rủi ro lớn chưa được phản ánh trong điểm tác động. Nhóm cần kiểm chứng dữ liệu trước khi chốt thứ tự.

### 5.3. Kiểm tra độ nhạy của kết quả

Điểm số có thể thay đổi đáng kể nếu giả định thay đổi. Hãy thử tăng chi phí duy trì, giảm số nhóm hưởng lợi hoặc thay đổi tần suất để xem đề xuất có còn đứng đầu hay không. Nếu một thay đổi nhỏ làm thứ hạng đảo ngược, cần thu thập thêm dữ liệu trước khi cam kết nguồn lực.

## 6. Những yếu tố cần xem ngoài điểm số

Một chỉ số duy nhất không thể diễn đạt toàn bộ bối cảnh của roadmap. Trước khi quyết định, cần kiểm tra các yếu tố sau:

### 6.1. Yêu cầu bắt buộc và rủi ro

Công việc bắt buộc theo chính sách bảo mật, pháp lý, tuân thủ hoặc cam kết SLO có thể cần được thực hiện dù tần suất sử dụng thấp. Hãy phân loại chúng riêng và xác định deadline, mức độ nghiêm trọng, phạm vi ảnh hưởng và hậu quả nếu trì hoãn.

### 6.2. Sự phụ thuộc giữa các công việc

Một hạng mục có thể có điểm ưu tiên thấp nhưng là điều kiện để nhiều năng lực khác được triển khai. Ví dụ, chuẩn hóa service identity có thể mở đường cho secret rotation, policy enforcement và audit. Ghi nhận dependency và đánh giá cả giá trị mở khóa của công việc nền tảng.

### 6.3. Chiến lược sản phẩm và hướng phát triển tổ chức

Nền tảng có thể cần đầu tư vào năng lực mới để hỗ trợ một hướng phát triển đã được xác định, như chuyển sang workload container, tăng mức tự phục vụ hoặc hợp nhất công cụ triển khai. Tác động dài hạn này cần được nêu rõ bằng mục tiêu và giả thuyết, thay vì gắn nhãn chiến lược chung chung cho mọi đề xuất.

### 6.4. Tính cấp thiết và thời điểm

Một vấn đề có thể có tác động vừa phải nhưng cần xử lý trước một đợt di chuyển, kỳ đánh giá hoặc ngày hết hạn chứng thư. Thời điểm làm thay đổi chi phí trì hoãn. Cần ghi rõ deadline thực sự và nguồn phát sinh deadline.

### 6.5. Khả năng đảo ngược

Một thử nghiệm nhỏ, dễ hoàn tác có thể được triển khai để kiểm chứng giả thuyết trước khi đầu tư lớn. Một thay đổi kiến trúc có ảnh hưởng đến nhiều consumer cần kế hoạch chuyển đổi, tương thích và rollback. Mức độ khó đảo ngược nên ảnh hưởng đến cách chia nhỏ và thời điểm thực hiện.

## 7. Phân nhóm backlog và cân bằng danh mục đầu tư

Sau khi đánh giá, không nên chỉ sắp xếp mọi đề xuất thành một danh sách duy nhất. Một roadmap platform cần cân bằng giữa việc cải thiện trải nghiệm hàng ngày, giảm rủi ro, duy trì hệ thống và mở rộng năng lực mới.

Có thể phân nhóm backlog thành:

- **Reliability và security:** xử lý lỗ hổng, sự cố lặp lại, backup, phục hồi và kiểm soát bắt buộc.
- **Developer productivity:** giảm bước thủ công, thời gian chờ, lỗi cấu hình và công sức onboarding.
- **Adoption và usability:** cải thiện tài liệu, tìm kiếm, service catalog, template và khả năng khám phá.
- **Platform evolution:** nâng cấp kiến trúc, loại bỏ công nghệ cũ, cải thiện API và giảm độ phức tạp duy trì.
- **Strategic capabilities:** năng lực mới mở ra hướng phát triển hoặc hỗ trợ một nhóm workload quan trọng.

Một phân bổ tham khảo có thể dành phần lớn năng lực cho độ tin cậy và nhu cầu phổ biến, giữ một phần cho nợ kỹ thuật và nâng cấp, đồng thời dành một phần nhỏ để thử nghiệm. Tỷ lệ cụ thể phải dựa trên trạng thái platform, rủi ro hiện tại và mục tiêu tổ chức; không có tỷ lệ cố định phù hợp với mọi đội ngũ.

~~~mermaid
flowchart TD
    A[Thu thập yêu cầu và vấn đề] --> B[Phân loại: bắt buộc hay tùy chọn]
    B --> C[Đo tác động và baseline]
    C --> D[Đánh giá tần suất và phạm vi]
    D --> E[Ước lượng effort và maintenance]
    E --> F[Chấm điểm và rà soát dependency]
    F --> G{Có yêu cầu bắt buộc hoặc rủi ro nghiêm trọng?}
    G -->|Có| H[Đặt vào luồng ưu tiên theo deadline và rủi ro]
    G -->|Không| I[So sánh trong danh mục đầu tư]
    H --> J[Chọn phạm vi và đưa vào roadmap]
    I --> J
    J --> K[Phát hành và đo kết quả]
    K --> L[Cập nhật giả định và thứ tự ưu tiên]
    L --> A
~~~

## 8. Quy trình ưu tiên từ yêu cầu đến roadmap

Một quy trình có thể lặp lại hàng tháng hoặc theo chu kỳ planning:

1. **Thu thập vấn đề:** ghi nhận từ ticket, phỏng vấn, dữ liệu sử dụng, sự cố, khảo sát và quan sát quy trình.
2. **Viết lại dưới góc nhìn người dùng:** mô tả ai gặp vấn đề, trong tình huống nào và họ đang phải làm gì để vượt qua.
3. **Xác định kết quả mong muốn:** đặt mục tiêu đo được như giảm thời gian tạo service, giảm tỷ lệ pipeline thất bại hoặc giảm số ticket cấp tài nguyên.
4. **Thiết lập baseline:** thu thập số liệu hiện tại và phân biệt dữ liệu thực với ước lượng.
5. **Ước lượng lợi ích:** chấm impact, frequency, reach và confidence theo quy ước chung.
6. **Ước lượng chi phí:** tính effort ban đầu, maintenance định kỳ, chi phí hạ tầng và hỗ trợ.
7. **Kiểm tra rủi ro và dependency:** xác định yêu cầu bắt buộc, thời hạn, tác động nếu trì hoãn và các hạng mục mở khóa.
8. **So sánh và chọn:** thảo luận điểm số, cân bằng danh mục đầu tư và quyết định phạm vi thực hiện.
9. **Phát hành và đo lại:** so sánh kết quả với baseline, cập nhật giả định và quyết định tiếp tục, mở rộng hoặc dừng.

Yêu cầu nên được mô tả theo vấn đề và kết quả, không chỉ theo giải pháp. Ví dụ, “cần thêm một nút tạo database” chưa giải thích được người dùng đang gặp khó khăn gì. Một mô tả tốt hơn là: “Nhóm phát triển phải mở ticket và chờ trung bình hai ngày để có database thử nghiệm; mục tiêu là cho phép họ tự cấp một database có giới hạn trong vài phút và tuân thủ chính sách dữ liệu.”

## 9. Đo lường sau khi phát hành

Ưu tiên không kết thúc khi tính năng được đưa vào production. Sau khi phát hành, platform team cần xác minh năng lực có được sử dụng và tạo ra kết quả như dự kiến hay không.

| Chỉ số sau phát hành | Câu hỏi cần trả lời |
|---|---|
| Adoption rate | Bao nhiêu nhóm hoặc workload mục tiêu đã áp dụng? |
| Task completion rate | Người dùng có hoàn tất tác vụ mà không cần trợ giúp không? |
| Time to complete | Thời gian thực hiện có giảm so với baseline không? |
| Failure rate | Workflow có thất bại hoặc cần chạy lại nhiều không? |
| Support burden | Số ticket và thời gian hỗ trợ tăng hay giảm? |
| Maintenance hours | Đội ngũ cần bao nhiêu công sức để giữ năng lực hoạt động? |
| Reliability | SLO, lỗi và thời gian khôi phục có cải thiện không? |
| User feedback | Lập trình viên có thấy tác vụ dễ hiểu và hữu ích hơn không? |

Cần quan sát trong khoảng thời gian đủ dài để tránh kết luận từ một đợt sử dụng ngắn. Một template có thể có tỷ lệ áp dụng cao ngay sau khi ra mắt nhưng tạo ra nhiều lỗi khi nâng cấp sau vài tháng. Một API self-service có thể giảm ticket nhưng lại tạo tài nguyên dư thừa nếu quota và quy trình thu hồi chưa tốt.

Nếu kết quả thấp hơn kỳ vọng, hãy tìm nguyên nhân trước khi thêm tính năng. Có thể người dùng không biết năng lực tồn tại, giao diện khó hiểu, template thiếu một bước quan trọng, quyền truy cập chưa đúng hoặc năng lực không giải quyết đúng vấn đề ban đầu.

## 10. Quản lý chi phí duy trì qua vòng đời

Mỗi năng lực platform cần có owner, vòng đời và kế hoạch duy trì. Điều này giúp tổ chức tránh tích lũy các tích hợp không còn người chăm sóc.

Một vòng đời đơn giản có thể gồm:

- **Đề xuất:** xác định vấn đề, người dùng mục tiêu, giá trị kỳ vọng và chi phí dự kiến.
- **Thử nghiệm:** kiểm chứng nhu cầu với phạm vi nhỏ, đo mức sử dụng và thu thập phản hồi.
- **Được hỗ trợ:** công bố hợp đồng, owner, SLO, tài liệu, quy trình hỗ trợ và lộ trình nâng cấp.
- **Duy trì và cải tiến:** theo dõi adoption, lỗi, chi phí và khả năng tương thích.
- **Ngừng phát triển:** thông báo rõ thời hạn, consumer bị ảnh hưởng và giải pháp thay thế.
- **Loại bỏ:** di chuyển consumer, thu hồi tài nguyên và xóa các thành phần không còn cần thiết.

Trước khi đưa một năng lực vào trạng thái được hỗ trợ chính thức, hãy xác định ai trực vận hành, ai cập nhật dependency, ai trả lời ticket và ai thông báo thay đổi. Một tính năng không có nguồn lực duy trì sẽ chuyển chi phí sang các nhóm khác hoặc trở thành rủi ro tiềm ẩn.

Khi muốn loại bỏ một năng lực, service catalog và dữ liệu dependency có thể giúp tìm consumer. Platform team cần phối hợp với các owner để đánh giá mức sử dụng thực, công bố lịch deprecation, hỗ trợ di chuyển và chỉ thu hồi sau khi các phụ thuộc đã được xử lý.

## 11. Những sai lầm thường gặp khi ưu tiên

### 11.1. Chọn theo số lượng yêu cầu

Nhiều ticket có thể cùng xuất phát từ một nguyên nhân, trong khi một vấn đề nghiêm trọng có thể chỉ được báo một lần. Hãy nhóm yêu cầu theo vấn đề gốc và đo phạm vi ảnh hưởng thay vì đếm ticket đơn thuần.

### 11.2. Chọn theo người đề xuất

Yêu cầu từ một nhóm có ảnh hưởng lớn không tự động có giá trị cao hơn nhu cầu phổ biến của các nhóm khác. Cần áp dụng cùng tiêu chí và ghi rõ ngoại lệ khi có deadline hoặc rủi ro đặc biệt.

### 11.3. Chỉ đo số lượt sử dụng

Lượt gọi API cao có thể phản ánh workflow kém hiệu quả phải chạy đi chạy lại. Hãy kết hợp tần suất với tỷ lệ thành công, thời gian hoàn thành và kết quả đạt được.

### 11.4. Bỏ qua chi phí duy trì

Một plugin hoặc tích hợp mới có thể nhanh chóng được phát triển nhưng cần nhiều công sức để theo kịp thay đổi upstream. Ước lượng chi phí định kỳ trước khi cam kết hỗ trợ dài hạn.

### 11.5. Tối ưu điểm số một cách máy móc

Điểm số phụ thuộc vào giả định, chất lượng dữ liệu và cách chọn thang đo. Hãy dùng nó để tạo cuộc thảo luận minh bạch, sau đó xem xét rủi ro, dependency, chiến lược và năng lực thực hiện.

### 11.6. Không dành chỗ cho công việc duy trì

Nếu toàn bộ roadmap dành cho tính năng mới, platform sẽ tích lũy nợ kỹ thuật, dependency lỗi thời và chi phí hỗ trợ. Công việc bảo trì cần được đưa vào kế hoạch như một phần thường xuyên của sản phẩm.

## 12. Ví dụ áp dụng trong một chu kỳ planning

Giả sử platform team có bốn đề xuất:

- Rút ngắn thời gian tạo service bằng cách cập nhật template và tự động đăng ký catalog.
- Thêm runtime mới chỉ được một nhóm thử nghiệm yêu cầu.
- Cải thiện quy trình rotate secret vì nhiều service đang thực hiện thủ công.
- Xây dashboard riêng cho một workload có số người dùng hạn chế.

Nhóm bắt đầu bằng việc đo số lần tạo service, thời gian chờ cấp quyền, số lần rotate secret thủ công, số workload liên quan và số giờ hỗ trợ. Sau đó, nhóm ước lượng effort và maintenance của từng đề xuất.

Kết quả có thể cho thấy template ảnh hưởng đến hầu hết nhóm và được sử dụng mỗi khi tạo service; secret rotation ít được người dùng yêu cầu trực tiếp nhưng rủi ro nếu bỏ qua rất cao; runtime mới có tác động giới hạn và chi phí duy trì lớn; dashboard chuyên biệt có thể hoãn cho đến khi nhóm chứng minh được nhu cầu.

Quyết định hợp lý có thể là:

1. Đưa secret rotation vào luồng ưu tiên theo rủi ro và deadline bảo mật.
2. Thực hiện cải thiện template trong roadmap năng suất vì phạm vi sử dụng rộng và lợi ích lặp lại.
3. Thử nghiệm runtime mới trong phạm vi nhỏ, với owner và điều kiện dừng rõ ràng.
4. Hoãn dashboard chuyên biệt, đồng thời ghi lại điều kiện khiến đề xuất được xem xét lại.

Ví dụ này cho thấy ưu tiên không chỉ là xếp hạng các tính năng. Nhóm cần cân bằng công việc bắt buộc, cải tiến phổ biến, thử nghiệm có kiểm soát và chi phí vận hành dài hạn.

## 13. Nguyên tắc thực hành

- Bắt đầu từ vấn đề của lập trình viên và kết quả cần cải thiện, sau đó mới chọn giải pháp.
- Đo impact bằng thay đổi có ý nghĩa về năng suất, tốc độ, độ tin cậy, an toàn hoặc chi phí.
- Đo cả tần suất sử dụng và phạm vi người dùng; không nhầm lượt truy cập với giá trị đạt được.
- Ước lượng effort xây dựng và maintenance riêng biệt, tính cả hỗ trợ, bảo mật, tương thích và hạ tầng.
- Ghi rõ baseline, giả định và độ tin cậy của dữ liệu.
- Dùng điểm số để so sánh tương đối trong cùng bối cảnh, đồng thời giữ luồng ưu tiên riêng cho rủi ro và yêu cầu bắt buộc.
- Cân bằng roadmap giữa năng suất lập trình viên, reliability, security, cải tiến kiến trúc và thử nghiệm.
- Sau phát hành, đo adoption, mức hoàn tất tác vụ, kết quả và chi phí duy trì để cập nhật quyết định.

Ưu tiên phát triển platform là quyết định đầu tư vào năng lực mà nhiều nhóm sẽ phụ thuộc trong công việc hàng ngày và trong dài hạn. Khi tác động, tần suất sử dụng và chi phí duy trì được đánh giá cùng nhau, platform team có thể tập trung vào những cải tiến tạo ra giá trị lặp lại, giữ cho sản phẩm dễ vận hành và giải thích rõ vì sao một hạng mục được thực hiện trước. Roadmap nhờ đó gắn với trải nghiệm nhà phát triển và kết quả của tổ chức, thay vì chỉ phản ánh danh sách tính năng được yêu cầu.

