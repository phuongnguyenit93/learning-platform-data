# Chọn risk treatment

Chọn risk treatment (lựa chọn phương án xử lý rủi ro) là quá trình xác định cách tổ chức sẽ ứng phó với một rủi ro đã được nhận diện và đánh giá, nhằm đưa mức rủi ro về trong giới hạn có thể chấp nhận hoặc thay đổi điều kiện hoạt động để bảo vệ mục tiêu. Quyết định cần xem xét risk appetite, nghĩa vụ pháp lý và hợp đồng, hiệu lực kiểm soát hiện tại, chi phí, tính khả thi, thời gian thực hiện, phụ thuộc và phần rủi ro còn lại.

Risk treatment không chỉ là chọn một biện pháp kỹ thuật. Một phương án có thể kết hợp thay đổi quy trình, phân quyền, công nghệ, hợp đồng, đào tạo, giám sát và quyết định kinh doanh. Ví dụ, để giảm nguy cơ nhà cung cấp truy cập trái phép dữ liệu khách hàng, tổ chức có thể giới hạn dữ liệu mà nhà cung cấp nhìn thấy, dùng tài khoản định danh riêng, cấp quyền tạm thời, ghi lại phiên truy cập, rà soát quyền định kỳ và bổ sung điều khoản hợp đồng. Bảo hiểm hoặc điều khoản bồi thường có thể chia sẻ một phần hậu quả tài chính, nhưng không thay thế trách nhiệm bảo vệ dữ liệu.

Trong module **SECURITY_GOVERNANCE_RISK**, bài thực hành này kết nối nhận diện tài sản, risk assessment, risk appetite, lựa chọn treatment, control ownership, risk acceptance, bằng chứng và báo cáo quản trị. Người học sẽ làm việc với một tình huống doanh nghiệp số, so sánh các phương án, đưa ra quyết định có căn cứ và xây kế hoạch triển khai có thể theo dõi.

## 1. Mục tiêu học tập và đầu ra capstone

Sau bài thực hành, người học có thể:

- mô tả rủi ro bằng cấu trúc nguyên nhân, sự kiện và hậu quả;
- xác định tài sản, quy trình, dữ liệu và bên liên quan bị ảnh hưởng;
- phân biệt inherent risk, current risk, residual risk và target risk;
- đối chiếu mức rủi ro với appetite và tolerance;
- đề xuất nhiều phương án treatment phù hợp;
- đánh giá trade-off về hiệu quả, chi phí, thời gian và tính khả thi;
- chọn phương án chính và giải thích vì sao;
- thiết kế hành động, kiểm soát, owner, deadline và bằng chứng;
- xác định residual risk sau khi triển khai;
- xác định thẩm quyền phê duyệt và điều kiện risk acceptance;
- thiết kế KRI, ngưỡng cảnh báo và trigger escalation;
- trình bày quyết định cho quản lý và hội đồng rủi ro.

### 1.1. Đầu ra cần nộp

Một hồ sơ capstone hoàn chỉnh gồm:

1. mô tả bối cảnh, phạm vi và risk statement;
2. bảng đánh giá rủi ro và đối chiếu appetite;
3. ít nhất ba phương án treatment;
4. ma trận so sánh và lý do lựa chọn;
5. treatment plan có owner, deadline và bằng chứng;
6. đánh giá residual risk và quyết định acceptance nếu có;
7. KRI, ngưỡng, trigger và kế hoạch theo dõi;
8. bản ghi quyết định quản trị và thông điệp báo cáo lãnh đạo.

Các số liệu trong tình huống là giả định phục vụ học tập. Khi áp dụng vào tổ chức thực tế, cần thay bằng dữ liệu, thang đo, appetite và ma trận thẩm quyền đã được phê duyệt.

## 2. Bối cảnh tình huống

### 2.1. Doanh nghiệp giả định

Công ty Sao Việt Digital vận hành nền tảng thanh toán trực tuyến và cổng dịch vụ khách hàng. Nền tảng xử lý thông tin định danh, thông tin giao dịch, lịch sử hỗ trợ và một số dữ liệu cá nhân của khách hàng. Công ty sử dụng:

- hạ tầng cloud để chạy ứng dụng và lưu trữ dữ liệu;
- nhà cung cấp contact center để tiếp nhận yêu cầu khách hàng;
- nhà cung cấp định danh để xác thực nhân viên và khách hàng;
- đội vận hành nội bộ để quản lý cloud, mạng và ứng dụng;
- hệ thống ticket để ghi nhận yêu cầu hỗ trợ;
- quy trình cấp quyền cho nhân viên nhà cung cấp khi cần tra cứu giao dịch.

Ban điều hành muốn mở rộng giờ hỗ trợ khách hàng nhưng chưa thể tuyển đủ nhân sự nội bộ. Công ty đang gia hạn hợp đồng với contact center và xem xét tăng phạm vi truy cập dữ liệu để rút ngắn thời gian xử lý.

### 2.2. Tài sản và hoạt động liên quan

| Tài sản/hoạt động | Mô tả | Chủ sở hữu |
|---|---|---|
| Customer profile | Hồ sơ định danh và thông tin liên hệ khách hàng | Data owner |
| Transaction record | Thông tin giao dịch, trạng thái và đối soát | Payment service owner |
| Support portal | Ứng dụng nhân viên contact center dùng để tra cứu | Product owner |
| Identity platform | Xác thực và quản lý danh tính nhân viên | IAM owner |
| Cloud environment | Ứng dụng, database, log và network | Cloud platform owner |
| Support process | Tiếp nhận, xác minh và xử lý yêu cầu | Customer operations |
| Supplier relationship | Hợp đồng, nhân sự, quyền và nghĩa vụ contact center | Vendor owner |

### 2.3. Tình trạng kiểm soát hiện tại

Đánh giá sơ bộ cho thấy:

- một số tài khoản nhà cung cấp đã được đặt tên theo cá nhân, nhưng một số ca trực vẫn dùng tài khoản dùng chung;
- MFA đã bật cho phần lớn tài khoản, nhưng một nhóm tài khoản cũ chưa được chuyển đổi;
- quyền truy cập được cấp theo nhóm công việc nhưng chưa có quy trình tự động hết hạn;
- nhân viên nhà cung cấp có thể xem nhiều trường dữ liệu hơn mức cần thiết;
- log truy cập được lưu 30 ngày và chưa có cảnh báo theo hành vi bất thường;
- việc rà soát quyền diễn ra không đều giữa các nhóm;
- hợp đồng có điều khoản bảo mật chung nhưng chưa mô tả chi tiết thời gian thông báo sự cố và bằng chứng kiểm soát;
- đội vận hành có thể thu hồi quyền nhưng cần yêu cầu thủ công từ vendor owner.

### 2.4. Risk statement

**Do quyền truy cập của nhân viên contact center chưa được giới hạn và giám sát nhất quán, tài khoản nhà cung cấp có thể bị lạm dụng hoặc bị chiếm đoạt để truy cập và tiết lộ dữ liệu khách hàng vượt quá nhu cầu hỗ trợ, dẫn đến vi phạm quyền riêng tư, tổn thất tài chính, gián đoạn dịch vụ và ảnh hưởng uy tín.**

Risk statement này xác định:

- nguyên nhân: quyền truy cập rộng, tài khoản dùng chung, MFA chưa đồng đều, giám sát và rà soát chưa đầy đủ;
- sự kiện: tài khoản nhà cung cấp bị lạm dụng hoặc chiếm đoạt;
- hậu quả: truy cập trái phép và tiết lộ dữ liệu, tác động pháp lý, tài chính, vận hành và uy tín.

## 3. Xác định mục tiêu và tiêu chí quyết định

Trước khi chọn treatment, cần xác định điều gì phải được bảo vệ và điều kiện nào không thể thỏa hiệp.

### 3.1. Mục tiêu kinh doanh

- duy trì hỗ trợ khách hàng trong giờ mở rộng;
- cho phép nhân viên contact center tra cứu đúng thông tin cần thiết;
- bảo vệ dữ liệu khách hàng;
- duy trì khả năng truy vết hoạt động;
- đáp ứng nghĩa vụ pháp lý, hợp đồng và chính sách nội bộ;
- tránh làm gián đoạn dịch vụ do thay đổi kiểm soát không được kiểm thử.

### 3.2. Risk appetite giả định

Sao Việt Digital có appetite thấp đối với truy cập trái phép và tiết lộ dữ liệu cá nhân. Công ty không chấp nhận việc dùng tài khoản dùng chung để truy cập dữ liệu khách hàng trong môi trường production. Rủi ro còn lại liên quan đến dữ liệu nhạy cảm chỉ được xem xét trong phạm vi thẩm quyền và điều kiện được quy định.

### 3.3. Tiêu chí lựa chọn

| Tiêu chí | Câu hỏi |
|---|---|
| Appetite/tolerance | Phương án có đưa rủi ro về trong ngưỡng không? |
| Nghĩa vụ bắt buộc | Có đáp ứng pháp luật, hợp đồng và chính sách không? |
| Hiệu quả | Có giảm likelihood, impact hoặc cả hai không? |
| Tính khả thi | Có thể triển khai với năng lực và công nghệ hiện có không? |
| Thời gian | Có giảm rủi ro kịp trước khi mở rộng dịch vụ không? |
| Chi phí | Tổng chi phí đầu tư và vận hành có hợp lý không? |
| Tác động vận hành | Có làm chậm hoặc gián đoạn hỗ trợ khách hàng không? |
| Phụ thuộc | Có tạo phụ thuộc mới vào công cụ hoặc nhà cung cấp không? |
| Khả năng kiểm chứng | Có bằng chứng để xác minh kiểm soát hoạt động không? |
| Residual risk | Sau xử lý còn rủi ro nào và ai có quyền chấp nhận? |

Nghĩa vụ pháp lý và điều kiện bắt buộc là ràng buộc quyết định. Không thể dùng điểm chi phí thấp hoặc lợi ích kinh doanh cao để hợp thức hóa một phương án vi phạm nghĩa vụ.

## 4. Đánh giá rủi ro trước khi xử lý

### 4.1. Phân biệt các mức rủi ro

- **Inherent risk:** mức rủi ro trước khi tính đến kiểm soát.
- **Current risk:** mức rủi ro trong điều kiện hiện tại, sau khi xem xét các kiểm soát đang tồn tại và hoạt động.
- **Residual risk:** phần rủi ro còn lại sau khi biện pháp treatment đã được triển khai và xác minh.
- **Target risk:** mức rủi ro kỳ vọng sau khi hoàn tất kế hoạch xử lý.

Kế hoạch chưa hoàn thành không làm giảm current risk. Target risk không được ghi thành residual risk chỉ vì đã có người nhận việc hoặc ngân sách đã được duyệt.

### 4.2. Đánh giá minh họa

Sử dụng thang định tính 1–5 cho likelihood và impact. Điểm tổng hợp chỉ hỗ trợ sàng lọc, không thay thế đánh giá chuyên môn.

| Yếu tố | Đánh giá | Căn cứ |
|---|---|---|
| Inherent likelihood | 4 — Cao | Có nhiều tài khoản bên thứ ba và quyền truy cập từ xa |
| Inherent impact | 5 — Rất cao | Dữ liệu khách hàng và giao dịch có thể bị tiết lộ |
| Inherent score | 20/25 | Likelihood × Impact, dùng để sàng lọc |
| Current likelihood | 3 — Trung bình | Có MFA một phần, phân nhóm quyền và log cơ bản |
| Current impact | 5 — Rất cao | Nếu truy cập thành công, dữ liệu có thể bị lộ trên phạm vi đáng kể |
| Current score | 15/25 | Vẫn cao và vượt appetite giả định |

Điểm số trên là giả định. Tổ chức thực tế cần định nghĩa mô tả từng mức và căn cứ chấm điểm. Không nên coi 15/25 là xác suất hoặc tổn thất tiền tệ.

### 4.3. Đánh giá kiểm soát hiện tại

| Kiểm soát | Thiết kế | Vận hành | Khoảng trống |
|---|---|---|---|
| Named account | Một phần đã triển khai | Chưa bao phủ mọi ca trực | Còn tài khoản dùng chung |
| MFA | Đã có | Chưa áp dụng toàn bộ | Tài khoản cũ còn ngoại lệ |
| Role-based access | Có nhóm quyền | Rà soát không đều | Quyền rộng và khó hết hạn |
| Access logging | Có log | Retention ngắn, cảnh báo hạn chế | Chưa phát hiện hành vi bất thường kịp thời |
| Contractual security | Có điều khoản chung | Bằng chứng chưa đầy đủ | SLA thông báo và kiểm soát chưa rõ |
| Access review | Có quy trình | Thực hiện không đều | Thiếu owner và lịch cố định |

### 4.4. Kết luận đánh giá

Rủi ro hiện tại vẫn vượt appetite giả định vì tài khoản dùng chung, MFA chưa bao phủ, quyền truy cập rộng và khả năng phát hiện còn hạn chế. Cần treatment có thể giảm rủi ro trong thời gian ngắn, đồng thời thiết lập kiểm soát bền vững trước khi mở rộng phạm vi dữ liệu.

## 5. Các lựa chọn risk treatment

Các lựa chọn treatment thường được kết hợp. Việc chọn cần phù hợp với nguyên nhân, sự kiện, hậu quả và giới hạn chấp nhận.

### 5.1. Avoid — Tránh rủi ro

Tránh rủi ro bằng cách không bắt đầu, dừng hoặc thay đổi hoạt động tạo ra rủi ro.

Ví dụ:

- không cho nhà cung cấp truy cập dữ liệu production;
- dừng tính năng tra cứu dữ liệu nhạy cảm từ contact center;
- ngừng sử dụng một dịch vụ hoặc nhà cung cấp không đáp ứng yêu cầu bắt buộc;
- chuyển quy trình về đội nội bộ nếu không thể kiểm soát truy cập bên ngoài.

Ưu điểm là loại bỏ hoặc giảm mạnh một nguồn rủi ro. Đổi lại, tổ chức có thể mất lợi ích, giảm năng lực phục vụ hoặc phát sinh rủi ro mới khi thay đổi quy trình.

### 5.2. Modify likelihood — Giảm khả năng xảy ra

Thay đổi điều kiện để sự kiện ít có khả năng xảy ra hơn.

Ví dụ:

- loại bỏ tài khoản dùng chung;
- áp dụng MFA bắt buộc;
- dùng danh tính riêng và quyền tối thiểu;
- cấp quyền just-in-time và tự động hết hạn;
- dùng privileged access management;
- giới hạn truy cập theo thiết bị, địa chỉ mạng hoặc điều kiện phù hợp;
- rà soát quyền và thu hồi tài khoản không còn nhu cầu;
- đào tạo nhân viên nhà cung cấp về quy trình và báo cáo sự cố.

### 5.3. Modify impact — Giảm hậu quả

Giảm mức độ thiệt hại nếu sự kiện xảy ra.

Ví dụ:

- chỉ hiển thị trường dữ liệu tối thiểu;
- che hoặc token hóa thông tin nhạy cảm;
- phân đoạn dữ liệu và quyền;
- áp dụng DLP và kiểm soát xuất dữ liệu;
- mã hóa và quản lý khóa;
- giới hạn số bản ghi có thể tra cứu;
- phát hiện và cô lập phiên truy cập bất thường;
- chuẩn bị quy trình ứng phó và thông báo.

Giảm likelihood và giảm impact thường bổ trợ nhau. Một kiểm soát phòng ngừa có thể thất bại, vì vậy cần lớp kiểm soát hạn chế hậu quả.

### 5.4. Share/Transfer — Chia sẻ hoặc chuyển giao một phần rủi ro

Chuyển hoặc chia sẻ một phần tác động thông qua hợp đồng, nhà cung cấp chuyên môn, cơ chế thuê ngoài hoặc bảo hiểm.

Ví dụ:

- yêu cầu nhà cung cấp chịu nghĩa vụ bảo mật và thông báo sự cố;
- quy định quyền kiểm toán, bằng chứng và hỗ trợ điều tra;
- thỏa thuận bồi thường theo phạm vi hợp đồng;
- mua bảo hiểm an ninh mạng phù hợp;
- thuê dịch vụ giám sát hoặc ứng cứu chuyên môn.

Chuyển giao không loại bỏ trách nhiệm giải trình của tổ chức đối với dữ liệu, khách hàng và nghĩa vụ pháp lý. Bảo hiểm có giới hạn, điều kiện loại trừ và quy trình yêu cầu bồi thường; không thay thế kiểm soát kỹ thuật.

### 5.5. Retain/Accept — Duy trì hoặc chấp nhận rủi ro

Tổ chức quyết định giữ rủi ro còn lại khi mức rủi ro nằm trong giới hạn được phép hoặc khi có căn cứ hợp lệ để chấp nhận trong phạm vi thẩm quyền.

Quyết định cần nêu:

- kịch bản và phạm vi;
- current/residual rating;
- lý do chấp nhận;
- tác động tới appetite;
- kiểm soát bù đắp;
- risk owner;
- người phê duyệt;
- thời hạn và ngày rà soát;
- trigger làm quyết định hết hiệu lực.

Chấp nhận rủi ro không đồng nghĩa không làm gì. Có thể duy trì kiểm soát hiện tại, giám sát chặt hơn hoặc chấp nhận một phần rủi ro trong thời gian ngắn khi có phương án xử lý đang triển khai và được phê duyệt đúng thẩm quyền.

### 5.6. Remove the source — Loại bỏ nguồn rủi ro

Tổ chức có thể loại bỏ nguyên nhân hoặc nguồn gây rủi ro, ví dụ xóa tài khoản dùng chung, loại bỏ dữ liệu không cần thiết, thay thế thư viện lỗi thời hoặc chấm dứt kết nối không còn sử dụng. Cần xác minh việc loại bỏ không làm phát sinh tác động ngoài dự kiến.

### 5.7. Increase risk to pursue an opportunity

Trong một số bối cảnh, tổ chức có thể chủ động tăng mức chấp nhận rủi ro để nắm bắt cơ hội, đồng thời áp dụng điều kiện kiểm soát. Ví dụ, triển khai một kênh dịch vụ mới theo từng nhóm khách hàng để kiểm chứng nhu cầu. Việc tăng rủi ro phải nằm trong appetite, được phê duyệt và có giới hạn thử nghiệm.

### 5.8. So sánh các lựa chọn

| Lựa chọn | Tác động chính | Lợi ích | Hạn chế/câu hỏi cần xem |
|---|---|---|---|
| Avoid | Loại bỏ hoạt động hoặc nguồn rủi ro | Giảm mạnh phơi nhiễm | Mất lợi ích, ảnh hưởng dịch vụ |
| Modify likelihood | Giảm khả năng sự kiện xảy ra | Phòng ngừa chủ động | Kiểm soát có thể bị vượt qua |
| Modify impact | Giảm hậu quả khi sự kiện xảy ra | Hạn chế tổn thất | Không ngăn sự kiện hoàn toàn |
| Share/transfer | Chia sẻ một phần tác động | Tận dụng năng lực hoặc cơ chế tài chính | Không chuyển hết trách nhiệm |
| Retain/accept | Giữ rủi ro trong giới hạn được phép | Tránh chi phí không tương xứng | Cần thẩm quyền, giám sát và review |
| Remove source | Loại bỏ nguyên nhân cụ thể | Xử lý tận gốc một nguồn | Cần kiểm tra phụ thuộc |

## 6. Phát triển phương án cho tình huống Sao Việt Digital

### 6.1. Phương án A — Tránh rủi ro

Tạm dừng quyền tra cứu dữ liệu production của contact center và chuyển các yêu cầu nhạy cảm về đội nội bộ.

**Lợi ích:**

- giảm đáng kể số danh tính bên ngoài có thể truy cập dữ liệu;
- giảm phụ thuộc vào khả năng kiểm soát tài khoản nhà cung cấp;
- có thể triển khai nhanh nếu quy trình nội bộ sẵn sàng.

**Hạn chế:**

- tăng tải cho đội nội bộ;
- có thể kéo dài thời gian hỗ trợ;
- không giải quyết các quyền nhà cung cấp khác còn tồn tại;
- có thể làm giảm mức dịch vụ trong giờ mở rộng.

**Điều kiện:** xác định nhóm dữ liệu/hoạt động bị dừng, quy trình chuyển tiếp, người chịu trách nhiệm và thời điểm xem xét mở lại.

### 6.2. Phương án B — Giảm likelihood và impact bằng kiểm soát nhiều lớp

Triển khai danh tính riêng cho mọi nhân viên nhà cung cấp, MFA bắt buộc, quyền tối thiểu, quyền tạm thời, ghi lại phiên truy cập, giới hạn trường dữ liệu, cảnh báo bất thường và rà soát quyền định kỳ.

**Lợi ích:**

- xử lý trực tiếp các nguyên nhân chính;
- giữ được năng lực hỗ trợ khách hàng;
- tạo bằng chứng truy vết;
- giảm cả khả năng truy cập trái phép và mức dữ liệu có thể bị lộ.

**Hạn chế:**

- cần thay đổi hệ thống và quy trình;
- có chi phí triển khai, giám sát và hỗ trợ;
- cần phối hợp với nhà cung cấp;
- có thể ảnh hưởng năng suất nếu quyền tạm thời và phê duyệt chưa được thiết kế tốt.

**Điều kiện:** triển khai theo giai đoạn, kiểm thử trước production và có phương án hỗ trợ khi cấp quyền bị lỗi.

### 6.3. Phương án C — Chia sẻ một phần rủi ro qua hợp đồng và bảo hiểm

Sửa hợp đồng để quy định trách nhiệm bảo vệ dữ liệu, thông báo sự cố, hỗ trợ điều tra, cung cấp bằng chứng, quyền kiểm toán, quản lý nhà thầu phụ và bồi thường. Xem xét bảo hiểm phù hợp.

**Lợi ích:**

- làm rõ nghĩa vụ của nhà cung cấp;
- tăng khả năng yêu cầu hỗ trợ và bằng chứng;
- có thể chia sẻ một phần tổn thất tài chính.

**Hạn chế:**

- không ngăn truy cập trái phép;
- bồi thường có thể không bao phủ toàn bộ tác động;
- việc yêu cầu bồi thường phụ thuộc điều kiện hợp đồng/bảo hiểm;
- tổ chức vẫn chịu trách nhiệm với khách hàng và nghĩa vụ của mình.

**Điều kiện:** rà soát pháp lý, xác định nhà thầu phụ, giới hạn trách nhiệm và quy trình thông báo.

### 6.4. Phương án D — Chấp nhận tạm thời rủi ro hiện tại

Giữ nguyên quyền truy cập hiện tại trong khi chờ chương trình nâng cấp.

**Lợi ích:**

- không làm gián đoạn hoạt động ngay lập tức;
- tránh chi phí thay đổi ngắn hạn.

**Hạn chế:**

- rủi ro hiện tại vượt appetite giả định;
- tài khoản dùng chung và MFA chưa đầy đủ tiếp tục tồn tại;
- thiếu bằng chứng giám sát;
- khó chứng minh quyết định là hợp lý nếu sự cố xảy ra.

**Điều kiện:** chỉ được xem xét nếu có căn cứ, biện pháp bù đắp tức thời, phạm vi giới hạn, thời hạn ngắn và người có thẩm quyền chấp nhận. Với tình huống này, giữ nguyên toàn bộ trạng thái hiện tại không phải phương án khuyến nghị.

### 6.5. Phương án E — Kết hợp

Trong giai đoạn chuyển đổi:

- tạm ngừng tài khoản dùng chung và truy cập vào trường dữ liệu nhạy cảm;
- chỉ cho phép nhóm nhân viên đã được xác minh, có danh tính riêng và MFA;
- giới hạn quyền và thời gian truy cập;
- bổ sung giám sát và rà soát hàng ngày trong giai đoạn đầu;
- sửa hợp đồng và thiết lập nghĩa vụ thông báo;
- triển khai giải pháp masking và access review tự động.

Phương án kết hợp thường phản ánh thực tế hơn một lựa chọn đơn lẻ. Cần chỉ rõ thành phần nào là biện pháp giảm rủi ro, thành phần nào là chia sẻ, thành phần nào là điều kiện vận hành tạm thời.

## 7. So sánh và lựa chọn phương án

### 7.1. Ma trận đánh giá

Chấm định tính 1–5, trong đó 5 là thuận lợi hơn. Với tiêu chí chi phí, độ phức tạp và tác động vận hành, cần đảo chiều thang đo nếu 5 mang nghĩa tốn kém hoặc bất lợi. Không cộng điểm máy móc nếu các tiêu chí có mức độ quan trọng khác nhau.

| Tiêu chí | A: Avoid | B: Modify | C: Share | D: Accept hiện trạng | E: Kết hợp |
|---|---:|---:|---:|---:|---:|
| Giảm rủi ro trực tiếp | 5 | 5 | 1 | 1 | 5 |
| Duy trì dịch vụ | 2 | 4 | 4 | 5 | 4 |
| Tốc độ giảm phơi nhiễm | 4 | 3 | 2 | 1 | 4 |
| Khả năng kiểm chứng | 4 | 5 | 3 | 1 | 5 |
| Giảm impact | 3 | 5 | 1 | 1 | 5 |
| Khả năng đáp ứng appetite | Có thể | Có thể | Không đủ nếu đứng riêng | Không | Có thể |

Ma trận là công cụ thảo luận. Quyết định cuối cần xem ràng buộc bắt buộc, mức rủi ro, chi phí thực tế và khả năng triển khai. Không nên để điểm tổng hợp che khuất một điều kiện không thể thỏa hiệp.

### 7.2. Lựa chọn khuyến nghị

Đối với tình huống này, chọn **Phương án E — Kết hợp**, trong đó:

1. loại bỏ tài khoản dùng chung ngay;
2. tạm giới hạn truy cập tới dữ liệu nhạy cảm trong giai đoạn chuyển đổi;
3. áp dụng named identity, MFA và quyền tối thiểu;
4. cấp quyền tạm thời có thời hạn và phê duyệt;
5. giảm impact bằng masking, giới hạn truy vấn và kiểm soát xuất dữ liệu;
6. tăng logging, alert và access review;
7. sửa hợp đồng để làm rõ nghĩa vụ và bằng chứng;
8. đánh giá bảo hiểm như biện pháp chia sẻ tổn thất bổ sung, không thay thế kiểm soát.

Lựa chọn này cân bằng nhu cầu duy trì dịch vụ với appetite thấp đối với truy cập trái phép. Nó giảm cả khả năng xảy ra và hậu quả, đồng thời cải thiện khả năng phát hiện và truy vết.

### 7.3. Điều kiện không được bỏ qua

- tài khoản dùng chung không được tiếp tục sử dụng trong production;
- MFA phải áp dụng cho toàn bộ danh tính có quyền truy cập;
- quyền truy cập dữ liệu phải được giới hạn theo nhiệm vụ;
- ngoại lệ phải có thời hạn và đúng thẩm quyền;
- dữ liệu nhạy cảm không được mở rộng trước khi kiểm tra readiness;
- việc chuyển sang trạng thái mới phải có bằng chứng xác minh.

## 8. Thiết kế treatment plan

Treatment plan chuyển quyết định thành hành động cụ thể. Mỗi hành động cần gắn với một nguyên nhân, kiểm soát, owner, thời hạn và bằng chứng.

### 8.1. Kế hoạch hành động mẫu

| ID | Hành động | Loại treatment | Owner | Thời hạn giả định | Bằng chứng hoàn thành |
|---|---|---|---|---|---|
| T-01 | Thu hồi và vô hiệu hóa tài khoản dùng chung | Remove source / Modify likelihood | IAM owner | 7 ngày | Danh sách tài khoản và log thu hồi |
| T-02 | Cấp danh tính riêng cho từng nhân viên nhà cung cấp | Modify likelihood | Vendor owner + IAM | 14 ngày | Danh sách danh tính và xác nhận |
| T-03 | Bật MFA bắt buộc cho mọi tài khoản truy cập | Modify likelihood | IAM owner | 14 ngày | Policy và báo cáo coverage |
| T-04 | Thiết kế role tối thiểu theo nhiệm vụ | Modify likelihood/impact | Data owner + Product owner | 21 ngày | Role matrix và test kết quả |
| T-05 | Cấp quyền JIT, tự động hết hạn | Modify likelihood | Platform team | 30 ngày | Workflow, log cấp/thu hồi |
| T-06 | Masking các trường dữ liệu nhạy cảm | Modify impact | Product owner | 30 ngày | Test case và ảnh chụp cấu hình đã che dữ liệu |
| T-07 | Tập trung log và tạo cảnh báo truy cập bất thường | Modify likelihood/impact | SOC owner | 30 ngày | Log sample, alert test, runbook |
| T-08 | Rà soát quyền nhà cung cấp hàng tháng | Modify likelihood | Vendor owner | Bắt đầu trong 14 ngày | Biên bản access review |
| T-09 | Cập nhật điều khoản hợp đồng và nhà thầu phụ | Share | Procurement + Legal | 45 ngày | Hợp đồng/phụ lục đã duyệt |
| T-10 | Diễn tập thu hồi quyền và xử lý nghi vấn rò rỉ | Modify impact | SOC + Operations | 60 ngày | Biên bản diễn tập và action log |

Thời hạn chỉ mang tính minh họa. Owner cần xác nhận năng lực, phụ thuộc và lịch triển khai trước khi cam kết.

### 8.2. Phân biệt action với control

- **Control:** cơ chế được thiết kế để ngăn ngừa, phát hiện hoặc giảm tác động của rủi ro.
- **Action:** công việc cần thực hiện để triển khai, sửa hoặc cải thiện control.
- **Evidence:** dữ liệu chứng minh action đã hoàn thành và control vận hành.

Ví dụ, “MFA bắt buộc” là control; “cấu hình policy và chuyển đổi tài khoản cũ” là action; “báo cáo coverage và kết quả kiểm tra đăng nhập” là evidence.

### 8.3. Thứ tự triển khai

Ưu tiên xử lý ngay các khoảng trống có thể tạo truy cập trái phép:

1. dừng tài khoản dùng chung và rà soát danh sách tài khoản;
2. thu hồi quyền không cần thiết;
3. bật MFA và xác minh danh tính;
4. giới hạn trường dữ liệu;
5. triển khai JIT và giám sát;
6. hoàn thiện hợp đồng, diễn tập và đánh giá hiệu lực.

Thứ tự có thể thay đổi theo kiến trúc và rủi ro, nhưng không được để một khoảng trống trọng yếu kéo dài chỉ vì dự án dài hạn chưa hoàn tất.

## 9. Đánh giá residual risk và risk acceptance

Sau khi triển khai, tổ chức cần đánh giá lại mức rủi ro dựa trên bằng chứng.

### 9.1. Residual risk giả định

Sau khi:

- tài khoản dùng chung đã bị vô hiệu hóa;
- MFA bao phủ toàn bộ tài khoản;
- role đã được giới hạn;
- quyền JIT có thời hạn;
- masking và giới hạn truy vấn hoạt động;
- log được tập trung và alert được kiểm thử;
- access review có lịch và owner;

đánh giá giả định có thể là:

| Yếu tố | Trước treatment | Sau treatment dự kiến |
|---|---|---|
| Likelihood | 3 — Trung bình | 2 — Thấp |
| Impact | 5 — Rất cao | 4 — Cao |
| Score minh họa | 15/25 | 8/25 |
| Appetite | Vượt | Cần đối chiếu lại với ngưỡng đã duyệt |

Điểm 8/25 chỉ là ví dụ. Không được xác nhận residual risk này cho đến khi các hành động hoàn tất và bằng chứng kiểm soát được kiểm tra.

### 9.2. Điều kiện đánh giá lại

- kiểm tra danh tính và MFA coverage;
- lấy mẫu role và xác minh quyền thực tế;
- thử cấp quyền JIT và xác minh tự hết hạn;
- kiểm tra masking trên các loại dữ liệu;
- tạo tình huống truy cập bất thường để xác minh alert;
- xác minh log đủ nguồn, đúng thời gian và không bị người vận hành thông thường sửa;
- kiểm tra biên bản access review;
- xác minh hợp đồng và đầu mối thông báo.

### 9.3. Khi nào cần risk acceptance?

Nếu sau treatment vẫn còn rủi ro ngoài khả năng loại bỏ, cần xác định:

- mức residual risk;
- phần appetite bị vượt;
- lý do chưa thể xử lý thêm;
- biện pháp bù đắp;
- thời hạn chấp nhận;
- owner và người phê duyệt;
- trigger làm acceptance hết hiệu lực.

Nếu residual risk vượt appetite thấp của tổ chức, cần escalated theo ma trận thẩm quyền. Không được tự động coi một điểm số thấp hơn trước là đã chấp nhận được.

### 9.4. Mẫu risk acceptance

~~~text
Risk ID:
Risk statement:
Scope / affected assets:
Current risk:
Treatment completed:
Evidence reviewed:
Residual risk:
Appetite/tolerance status:
Reason for acceptance:
Compensating controls:
Risk owner:
Approving authority:
Approval date:
Expiry / review date:
Trigger for reassessment:
Conditions:
~~~

### 9.5. Giới hạn của risk acceptance

Risk acceptance là quyết định quản trị đối với rủi ro còn lại trong phạm vi được phép. Nó không miễn trừ nghĩa vụ pháp lý, điều kiện giấy phép hoặc cam kết hợp đồng bắt buộc. Người yêu cầu không nên tự phê duyệt rủi ro của chính mình nếu ma trận thẩm quyền yêu cầu cấp khác quyết định.

## 10. KRI và giám sát sau treatment

Sau khi xử lý, cần theo dõi liệu kiểm soát có duy trì hiệu lực và rủi ro có tăng trở lại không.

### 10.1. KRI đề xuất

| KRI | Định nghĩa | Ngưỡng minh họa | Hành động |
|---|---|---|---|
| Shared account count | Số tài khoản dùng chung còn hoạt động | 0 | Chặn truy cập và escalated |
| MFA coverage | Tỷ lệ danh tính nhà cung cấp có MFA | 100% | Thu hồi quyền tài khoản chưa đạt |
| Excess privilege | Số quyền vượt role được phê duyệt | 0 quyền không có ngoại lệ | Thu hồi và review |
| Expired access | Số phiên/quyền đã hết hạn nhưng còn hoạt động | 0 | Tự động thu hồi và điều tra |
| Access review overdue | Số nhóm quyền quá hạn rà soát | 0 nhóm trọng yếu | Escalate vendor owner |
| Abnormal access alert | Số cảnh báo nghiêm trọng chưa xử lý trong SLA | 0 quá SLA | Kích hoạt SOC playbook |
| Data export anomaly | Số lần xuất dữ liệu vượt baseline | Theo ngưỡng đã hiệu chỉnh | Điều tra và giới hạn phiên |
| Supplier incident notification | Thời gian từ phát hiện đến thông báo theo hợp đồng | Trong SLA | Escalate và đánh giá nghĩa vụ |

Ngưỡng phải được hiệu chỉnh theo dữ liệu thực tế. KRI cần có nguồn, owner, tần suất, quy tắc tính và cách xử lý false positive.

### 10.2. Leading và lagging indicators

- Leading: MFA coverage, quyền quá hạn, access review overdue, cảnh báo bất thường.
- Lagging: sự cố truy cập trái phép, số bản ghi bị tiết lộ, tổn thất và khiếu nại.

Leading indicators giúp phát hiện suy giảm trước khi sự cố xảy ra. Lagging indicators phản ánh hậu quả đã xảy ra. Cần theo dõi cả hai.

### 10.3. Trigger đánh giá lại

- phát hiện tài khoản dùng chung mới;
- thay đổi nhà thầu phụ;
- mở rộng trường dữ liệu hoặc chức năng;
- sự cố hoặc near miss;
- KRI vượt ngưỡng;
- thay đổi pháp luật hoặc hợp đồng;
- công cụ IAM/PAM hoặc log không khả dụng;
- thay đổi mô hình làm việc hoặc khu vực truy cập.

## 11. Governance, vai trò và thẩm quyền

### 11.1. Vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Phê duyệt nguồn lực và quyết định vượt thẩm quyền vận hành |
| Business owner | Xác định tác động kinh doanh và ưu tiên dịch vụ |
| Risk owner | Sở hữu risk statement, đánh giá và treatment plan |
| Control owner | Thiết kế, vận hành và cung cấp bằng chứng kiểm soát |
| CISO/security | Đánh giá rủi ro an ninh và yêu cầu kiểm soát |
| Data owner | Xác định phân loại dữ liệu, quyền truy cập và mức dữ liệu tối thiểu |
| IAM/platform team | Triển khai danh tính, MFA, JIT, logging và guardrails |
| Vendor owner | Quản lý quan hệ, nhân sự và hiệu lực kiểm soát nhà cung cấp |
| Procurement/Legal | Đánh giá hợp đồng, trách nhiệm và nghĩa vụ |
| SOC/Operations | Giám sát, ứng phó và xác minh kiểm soát |
| Internal audit | Đánh giá độc lập thiết kế và hiệu lực governance |

### 11.2. RACI tham khảo

| Hoạt động | Business owner | Risk owner | CISO | IAM/Platform | Vendor owner | Legal |
|---|---|---|---|---|---|---|
| Xác nhận phạm vi và mục tiêu | A | R | C | I | C | I |
| Đánh giá rủi ro | C | A/R | R | C | C | C |
| Đề xuất treatment | C | A/R | R | R | R | C |
| Triển khai IAM/MFA/JIT | I | C | C | A/R | C | I |
| Masking và giới hạn dữ liệu | A | C | C | R | I | C |
| Sửa hợp đồng | C | C | C | I | R | A |
| Xác minh kiểm soát | I | A | R | R | R | C |
| Chấp nhận residual risk | A theo thẩm quyền | R | C | I | C | C |
| Theo dõi KRI | C | A | R | R | R | I |

RACI phải phù hợp với ma trận thẩm quyền của tổ chức. Risk owner chịu trách nhiệm theo dõi rủi ro nhưng không mặc nhiên có quyền chấp nhận mọi mức residual risk.

### 11.3. Phân tách nhiệm vụ

Người yêu cầu quyền không nên tự phê duyệt quyền; người triển khai không nên tự xác nhận độc lập toàn bộ hiệu lực; người có trách nhiệm hợp đồng cần phối hợp legal và security. Với nhóm nhỏ, có thể dùng phê duyệt kép, log bất biến và hậu kiểm độc lập làm kiểm soát bù đắp.

## 12. Báo cáo quyết định treatment cho lãnh đạo

Một báo cáo tốt nêu được vấn đề, phương án, trade-off, quyết định cần xin và hậu quả nếu không hành động.

### 12.1. Cấu trúc executive brief

1. risk statement;
2. tác động tới mục tiêu và dữ liệu;
3. current risk và appetite status;
4. khoảng trống kiểm soát chính;
5. các phương án đã cân nhắc;
6. phương án khuyến nghị và lý do;
7. chi phí, thời gian và tác động vận hành;
8. residual risk dự kiến và điều kiện acceptance;
9. owner, nguồn lực và deadline;
10. quyết định cần lãnh đạo.

### 12.2. Mẫu quyết định

~~~text
Decision ID:
Risk ID:
Decision date:
Decision authority:
Risk statement:
Current risk / appetite status:
Options considered:
Selected treatment:
Reasons and trade-offs:
Actions / owners / due dates:
Required resources:
Expected residual risk:
Acceptance required?:
Conditions / expiry:
KRI / escalation trigger:
Evidence required:
Next review:
~~~

### 12.3. Ví dụ thông điệp cho lãnh đạo

“Rủi ro truy cập dữ liệu khách hàng qua contact center hiện vượt appetite do tài khoản dùng chung, MFA chưa bao phủ và quyền truy cập rộng. Nhóm đề xuất dừng tài khoản dùng chung ngay, triển khai danh tính riêng, MFA, JIT, masking và giám sát bất thường; đồng thời sửa hợp đồng để làm rõ thông báo sự cố và bằng chứng. Phương án duy trì dịch vụ theo nhóm nhân viên đã được xác minh trong giai đoạn chuyển đổi. Lãnh đạo cần phê duyệt nguồn lực IAM/PAM, thời hạn chuyển đổi và cơ chế escalation nếu các điều kiện bắt buộc không đạt.”

## 13. Quy trình chọn risk treatment

~~~mermaid
flowchart TD
    A[Hiểu mục tiêu và phạm vi] --> B[Xác minh risk statement và assessment]
    B --> C[Đối chiếu appetite và nghĩa vụ]
    C --> D[Phát triển nhiều treatment options]
    D --> E[So sánh hiệu quả, chi phí, thời gian và phụ thuộc]
    E --> F[Chọn phương án và kiểm tra feasibility]
    F --> G[Lập treatment plan]
    G --> H[Phê duyệt theo thẩm quyền]
    H --> I[Triển khai và thu thập evidence]
    I --> J[Đánh giá residual risk]
    J --> K{Trong appetite?}
    K -- Có --> L[Theo dõi KRI và review]
    K -- Không --> M[Escalate / bổ sung treatment]
    M --> D
    L --> N[Đánh giá lại khi có trigger]
~~~

### Bước 1. Xác nhận bối cảnh

Xác định mục tiêu, phạm vi, bên liên quan, tài sản, dữ liệu và nghĩa vụ. Nếu bối cảnh thay đổi, cần cập nhật assessment trước khi chọn phương án.

### Bước 2. Xác minh risk statement

Kiểm tra nguyên nhân, sự kiện, hậu quả và mức độ cụ thể. Tránh chọn treatment cho một nhãn chung như “cyber risk” mà chưa biết kịch bản.

### Bước 3. Đánh giá mức rủi ro

Xem inherent/current/residual risk, likelihood, impact, velocity, control effectiveness và appetite.

### Bước 4. Xác định ràng buộc

Kiểm tra yêu cầu pháp lý, hợp đồng, giấy phép, chính sách và giới hạn kỹ thuật. Những điều kiện bắt buộc loại bỏ một số lựa chọn ngay từ đầu.

### Bước 5. Phát triển lựa chọn

Tạo nhiều phương án, gồm avoid, modify likelihood, modify impact, share/transfer và retain/accept. Cân nhắc kết hợp.

### Bước 6. So sánh

Đánh giá hiệu quả, chi phí, thời gian, năng lực, phụ thuộc, tác động kinh doanh và khả năng kiểm chứng.

### Bước 7. Chọn và lập kế hoạch

Chọn phương án chính, ghi trade-off, action, owner, deadline, nguồn lực và evidence.

### Bước 8. Phê duyệt

Trình đúng cấp có thẩm quyền. Rủi ro vượt appetite cần escalated.

### Bước 9. Triển khai và xác minh

Triển khai theo change management, kiểm thử và thu thập bằng chứng. Không giảm rating chỉ vì action được đánh dấu hoàn thành.

### Bước 10. Đánh giá residual risk

Đánh giá lại sau khi control vận hành. Nếu vượt appetite, bổ sung treatment hoặc escalated; nếu trong ngưỡng, tiếp tục theo dõi.

## 14. Các tình huống khác để luyện lựa chọn treatment

### 14.1. Máy chủ legacy có lỗ hổng nghiêm trọng

Một máy chủ cũ không còn được nhà cung cấp hỗ trợ, đang chạy dịch vụ nội bộ và không thể vá ngay vì phụ thuộc ứng dụng.

Phương án:

- Avoid: ngừng dịch vụ hoặc loại bỏ máy chủ;
- Modify likelihood: cô lập mạng, giới hạn truy cập, allowlist và giám sát;
- Modify impact: giảm dữ liệu, backup, phương án phục hồi;
- Share: thuê chuyên gia hỗ trợ migration hoặc mua dịch vụ bảo vệ bổ sung;
- Retain: chỉ xem xét tạm thời với thời hạn, owner và biện pháp bù đắp.

Phương án phù hợp có thể là cô lập ngay, giảm quyền, tăng giám sát và lập kế hoạch thay thế. Nếu rủi ro vẫn vượt appetite, cần quyết định cấp cao về việc dừng dịch vụ hoặc chấp nhận ngoại lệ có giới hạn.

### 14.2. Nhà cung cấp SaaS chưa chứng minh được restore test

Nhà cung cấp xử lý dữ liệu khách hàng nhưng chỉ cung cấp tuyên bố backup, chưa có bằng chứng kiểm thử phục hồi.

Phương án:

- Avoid: không đưa dữ liệu nhạy cảm vào dịch vụ;
- Modify: yêu cầu bằng chứng, kiểm thử export/restore và thiết lập bản sao độc lập nếu khả thi;
- Share: bổ sung quyền kiểm toán, SLA và hỗ trợ phục hồi;
- Retain: giới hạn dữ liệu và phạm vi sử dụng trong thời gian thẩm định.

Không nên coi hợp đồng SLA là bằng chứng kỹ thuật rằng dữ liệu có thể khôi phục.

### 14.3. Nhân viên gửi nhầm dữ liệu qua email

Sự cố lặp lại do quy trình chia sẻ phức tạp và người dùng chọn sai người nhận.

Phương án:

- Modify likelihood: xác nhận người nhận, DLP, cảnh báo external recipient;
- Modify impact: mã hóa, giới hạn dữ liệu và khả năng thu hồi;
- Avoid: ngừng chia sẻ qua email cho loại dữ liệu cụ thể;
- Share: dùng nền tảng chia sẻ được quản lý;
- Retain: chỉ với dữ liệu ít nhạy cảm và trong phạm vi policy cho phép.

Chỉ đào tạo lại người dùng có thể không đủ nếu giao diện và quy trình tiếp tục tạo điều kiện gửi nhầm.

## 15. Những sai lầm thường gặp khi chọn treatment

- **Chọn giải pháp trước khi hiểu rủi ro:** biện pháp không xử lý đúng nguyên nhân hoặc hậu quả. Cần xác minh risk statement.
- **Chỉ có một phương án:** không biết trade-off. Cần phát triển nhiều lựa chọn.
- **Chỉ giảm likelihood:** bỏ qua impact khi kiểm soát phòng ngừa thất bại. Cần xem cả hậu quả.
- **Dùng bảo hiểm thay cho kiểm soát:** hiểu nhầm chuyển giao tài chính là loại bỏ trách nhiệm. Cần duy trì kiểm soát nội bộ.
- **Chọn accept vì thiếu ngân sách:** không đánh giá appetite và thẩm quyền. Cần escalated và ghi rõ điều kiện.
- **Chấp nhận rủi ro không thời hạn:** ngoại lệ trở thành trạng thái vĩnh viễn. Cần expiry và review.
- **Đánh giá residual risk quá sớm:** action chưa hoàn thành nhưng rating đã giảm. Cần evidence vận hành.
- **Không tính chi phí vận hành:** giải pháp có chi phí mua thấp nhưng khó duy trì. Cần tổng chi phí vòng đời.
- **Bỏ qua tác động kinh doanh:** treatment làm dịch vụ không thể vận hành. Cần phối hợp business owner.
- **Không xem phụ thuộc:** một control mới tạo điểm lỗi đơn hoặc phụ thuộc vendor. Cần phân tích dependency.
- **Không xác định owner:** hành động không có người chịu trách nhiệm. Cần owner cụ thể.
- **Không có tiêu chí đóng:** không biết khi nào action đủ hiệu lực. Cần acceptance criteria.
- **Đếm một hợp đồng là chuyển hết rủi ro:** tổ chức vẫn chịu trách nhiệm với dữ liệu và khách hàng. Cần phân biệt trách nhiệm và tổn thất.
- **Không theo dõi sau triển khai:** kiểm soát suy giảm mà không phát hiện. Cần KRI và review.

## 16. Checklist chọn risk treatment

Trước khi chọn:

- risk statement rõ nguyên nhân, sự kiện và hậu quả;
- phạm vi tài sản, dữ liệu, quy trình và bên liên quan đã xác định;
- current risk và appetite status đã được đánh giá;
- kiểm soát hiện tại có bằng chứng;
- nghĩa vụ bắt buộc và hợp đồng đã được xem xét;
- phụ thuộc và tác động liên đơn vị đã được xác định.

Khi so sánh phương án:

- có nhiều lựa chọn treatment;
- xem xét tránh, giảm likelihood, giảm impact, chia sẻ và chấp nhận;
- đánh giá hiệu quả và residual risk;
- xem chi phí đầu tư/vận hành;
- xem thời gian và năng lực triển khai;
- xem tác động kinh doanh và khách hàng;
- xác định phụ thuộc và rủi ro mới;
- ghi rõ lý do chọn và phương án bị loại.

Khi triển khai:

- có treatment plan;
- action có owner và deadline;
- control có tiêu chí hiệu lực;
- change được phê duyệt và kiểm thử;
- evidence được lưu;
- KRI và trigger được thiết lập;
- ngoại lệ có expiry và thẩm quyền.

Sau triển khai:

- kiểm tra action đã hoàn thành;
- xác minh control đang vận hành;
- đánh giá residual risk;
- đối chiếu appetite;
- escalated nếu vượt ngưỡng;
- cập nhật risk register;
- báo cáo quyết định và hành động còn lại.

## 17. Mẫu hồ sơ lựa chọn risk treatment

~~~text
Treatment Decision ID:
Risk ID:
Business objective:
Scope / assets / data:
Risk statement:
Risk owner:
Current risk:
Risk appetite / tolerance:
Current controls and evidence:
Mandatory obligations:

OPTIONS CONSIDERED
Option A:
Treatment type:
Expected likelihood effect:
Expected impact effect:
Cost / time:
Operational impact:
Dependencies / new risks:

Option B:
Treatment type:
Expected likelihood effect:
Expected impact effect:
Cost / time:
Operational impact:
Dependencies / new risks:

Option C:
Treatment type:
Expected likelihood effect:
Expected impact effect:
Cost / time:
Operational impact:
Dependencies / new risks:

SELECTED OPTION
Selected treatment:
Reason and trade-offs:
Actions:
Action owners:
Due dates:
Required resources:
Evidence / acceptance criteria:
Expected target risk:
Residual risk after verification:
Risk acceptance required:
Approving authority:
KRI / thresholds:
Escalation triggers:
Review date:
Decision record:
~~~

## 18. Bài tập capstone cho người học

Hãy đóng vai nhóm GRC của Sao Việt Digital và chuẩn bị đề xuất treatment cho rủi ro truy cập dữ liệu qua contact center.

### Nhiệm vụ 1 — Xác nhận rủi ro

Viết lại risk statement theo cấu trúc nguyên nhân – sự kiện – hậu quả. Xác định ít nhất:

- ba tài sản hoặc hoạt động bị ảnh hưởng;
- hai nhóm bên liên quan;
- hai nghĩa vụ hoặc chính sách cần kiểm tra;
- một phụ thuộc quan trọng.

### Nhiệm vụ 2 — Đánh giá rủi ro

Đánh giá inherent risk và current risk theo thang đo đã cho hoặc thang đo do nhóm định nghĩa. Nêu:

- likelihood;
- impact;
- kiểm soát hiện tại;
- điểm yếu và bằng chứng;
- appetite status;
- mức độ tin cậy của đánh giá.

### Nhiệm vụ 3 — Phát triển phương án

Đề xuất ít nhất ba phương án, trong đó phải có:

- một phương án tránh hoặc loại bỏ nguồn rủi ro;
- một phương án giảm likelihood hoặc impact;
- một phương án chia sẻ hoặc chấp nhận có điều kiện.

Nêu lợi ích, hạn chế, chi phí, thời gian và rủi ro mới của từng phương án.

### Nhiệm vụ 4 — Chọn treatment

Chọn phương án chính hoặc phương án kết hợp. Giải thích:

- vì sao phù hợp appetite;
- vì sao đáp ứng nghĩa vụ;
- vì sao khả thi;
- trade-off được chấp nhận;
- phương án nào bị loại và lý do.

### Nhiệm vụ 5 — Lập treatment plan

Xác định ít nhất năm hành động. Mỗi hành động có:

- control hoặc khoảng trống cần xử lý;
- owner;
- deadline;
- nguồn lực/phụ thuộc;
- bằng chứng;
- tiêu chí hoàn thành.

### Nhiệm vụ 6 — Residual risk và acceptance

Ước lượng target risk, nêu điều kiện cần kiểm chứng trước khi xác nhận residual risk. Nếu còn rủi ro vượt appetite, xác định cấp phê duyệt và điều kiện acceptance hoặc escalation.

### Nhiệm vụ 7 — KRI và giám sát

Thiết kế ít nhất ba KRI, mỗi KRI có định nghĩa, nguồn, owner, tần suất, ngưỡng và hành động khi vượt ngưỡng.

### Nhiệm vụ 8 — Trình bày cho lãnh đạo

Soạn executive brief tối đa một trang, nêu vấn đề, phương án được chọn, nguồn lực, residual risk và quyết định cần phê duyệt.

## 19. Rubric đánh giá capstone

| Tiêu chí | Điểm tối đa | Mức đạt tốt |
|---|---:|---|
| Risk statement và phạm vi | 10 | Nêu rõ nguyên nhân, sự kiện, hậu quả và tài sản |
| Risk assessment và appetite | 15 | Rating có căn cứ, phân biệt current/target/residual |
| Treatment options | 15 | Có nhiều lựa chọn và phân loại đúng |
| So sánh và lựa chọn | 15 | Có trade-off, nghĩa vụ, chi phí và tính khả thi |
| Treatment plan | 15 | Action có owner, deadline, evidence và tiêu chí đóng |
| Residual risk/acceptance | 10 | Đánh giá sau xác minh, đúng thẩm quyền |
| KRI và giám sát | 10 | Chỉ số đo được, có ngưỡng và hành động |
| Báo cáo quản trị | 10 | Ngắn gọn, rõ quyết định và trách nhiệm |
| **Tổng** | **100** | |

### 19.1. Nguyên tắc chấm

- Không cho điểm cao nếu chọn treatment không đáp ứng nghĩa vụ bắt buộc.
- Không coi risk acceptance là cách bỏ qua appetite.
- Không ghi residual risk thấp hơn nếu chưa có bằng chứng hiệu lực.
- Không cho điểm tối đa với action thiếu owner hoặc deadline.
- Đánh giá cao việc nêu rõ giả định, dữ liệu thiếu và rủi ro mới.

## 20. Gợi ý lời giải tham khảo

Lời giải dưới đây minh họa cách lập luận; không phải đáp án duy nhất.

### 20.1. Risk statement

Do quyền truy cập của nhân viên contact center chưa được định danh, giới hạn và giám sát đầy đủ, tài khoản nhà cung cấp có thể bị lạm dụng hoặc chiếm đoạt để truy cập dữ liệu khách hàng vượt nhu cầu hỗ trợ, dẫn đến vi phạm quyền riêng tư, tổn thất và ảnh hưởng uy tín.

### 20.2. Đánh giá

- Inherent risk: likelihood 4, impact 5 — rất cao.
- Current risk: likelihood 3, impact 5 — cao.
- Appetite: thấp đối với truy cập trái phép dữ liệu cá nhân.
- Khoảng trống chính: tài khoản dùng chung, MFA chưa đầy đủ, quyền rộng, log và access review chưa hiệu quả.

### 20.3. Lựa chọn

Chọn phương án kết hợp:

- loại bỏ tài khoản dùng chung;
- named identity và MFA;
- quyền tối thiểu, JIT và tự động hết hạn;
- masking và giới hạn truy vấn;
- logging, alert và access review;
- điều khoản hợp đồng và quy trình thông báo.

Lý do: xử lý cả likelihood và impact, giữ được hoạt động hỗ trợ trong phạm vi kiểm soát, tạo bằng chứng và phù hợp appetite sau khi kiểm chứng.

### 20.4. Residual risk

Chỉ đánh giá residual risk sau khi xác minh mọi hành động trọng yếu. Nếu còn rủi ro vượt appetite, tiếp tục giảm hoặc escalated tới cấp có thẩm quyền. Không dùng điểm target risk làm bằng chứng rằng kiểm soát đã hiệu lực.

### 20.5. KRI

- số tài khoản dùng chung còn hoạt động: mục tiêu bằng 0;
- MFA coverage: 100%;
- số quyền truy cập quá hạn: mục tiêu bằng 0;
- số cảnh báo truy cập nghiêm trọng chưa xử lý trong SLA: mục tiêu bằng 0;
- tỷ lệ access review hoàn thành đúng hạn: theo ngưỡng đã phê duyệt.

### 20.6. Quyết định cần lãnh đạo

- phê duyệt ngân sách và nguồn lực IAM/PAM;
- phê duyệt thời hạn chuyển đổi và giới hạn vận hành tạm thời;
- giao business owner, CISO và vendor owner chịu trách nhiệm;
- xác định cấp escalation nếu điều kiện bắt buộc không đạt;
- yêu cầu báo cáo tiến độ và residual risk tại kỳ họp tiếp theo.

## 21. Câu hỏi phản biện dành cho nhóm

1. Nếu không thể triển khai JIT trong 30 ngày, biện pháp tạm thời nào có thể giảm rủi ro ngay?
2. Nếu MFA làm gián đoạn ca trực của nhà cung cấp, quy trình hỗ trợ khẩn cấp nào vẫn an toàn?
3. Nếu nhà cung cấp từ chối cung cấp log phiên truy cập, điều đó ảnh hưởng lựa chọn treatment thế nào?
4. Nếu masking làm nhân viên không thể xác minh khách hàng, cần thiết kế quy trình ra sao?
5. Nếu một nhân viên cần quyền truy cập ngoài giờ, ai phê duyệt và quyền hết hạn khi nào?
6. Nếu hợp đồng quy định trách nhiệm nhưng nhà cung cấp không có bằng chứng, có thể coi risk đã chuyển giao không?
7. Nếu residual risk vẫn vượt appetite, ai có thẩm quyền quyết định và tổ chức có thể tiếp tục dịch vụ không?
8. Nếu KRI không có dữ liệu đáng tin, cần dùng bằng chứng thay thế nào?
9. Nếu một kiểm soát mới tạo phụ thuộc vào một nhà cung cấp IAM duy nhất, cần đánh giá rủi ro nào?
10. Điều kiện nào làm risk acceptance hết hiệu lực?

## 22. Kết luận

Chọn risk treatment là quyết định quản trị dựa trên bối cảnh, đánh giá rủi ro, appetite, nghĩa vụ, hiệu lực kiểm soát và khả năng triển khai. Người ra quyết định cần so sánh các phương án tránh, giảm likelihood, giảm impact, chia sẻ và chấp nhận; có thể kết hợp nhiều lựa chọn để xử lý cả nguyên nhân lẫn hậu quả. Treatment plan phải có owner, deadline, nguồn lực, bằng chứng và tiêu chí hoàn thành. Residual risk chỉ được xác nhận sau khi kiểm soát được triển khai và kiểm chứng; phần vượt appetite cần được xử lý hoặc escalated đúng thẩm quyền. KRI và review duy trì hiệu lực theo thời gian. Một quyết định treatment tốt vừa bảo vệ mục tiêu kinh doanh, vừa làm rõ trách nhiệm và tạo được bằng chứng để giải trình.
