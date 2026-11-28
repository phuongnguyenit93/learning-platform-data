# Asset criticality

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích asset criticality (mức độ quan trọng của tài sản) và vai trò của nó trong quản lý attack surface.
- Phân biệt mức độ quan trọng của tài sản với mức độ phơi lộ, mức độ nghiêm trọng của lỗ hổng và khả năng khai thác.
- Đánh giá tài sản theo tác động tới nghiệp vụ, dữ liệu, dịch vụ, danh tính, tuân thủ và các phụ thuộc.
- Xếp loại tài sản theo tiêu chí nhất quán, có bằng chứng và có chủ sở hữu xác nhận.
- Áp dụng mức độ quan trọng để ưu tiên gia cố, kiểm thử có phạm vi, giám sát và khắc phục.
- Rà soát lại mức phân loại khi kiến trúc, dữ liệu hoặc quy trình kinh doanh thay đổi.

## 1. Asset criticality là gì?

**Asset criticality (mức độ quan trọng của tài sản)** mô tả mức độ ảnh hưởng tới tổ chức nếu một tài sản bị mất tính sẵn sàng, bị truy cập trái phép, bị thay đổi, bị phá hủy hoặc không còn đáng tin cậy.

Tài sản ở đây có thể là ứng dụng, API, máy chủ, cơ sở dữ liệu, workload cloud, tài khoản đặc quyền, hệ thống định danh, thiết bị mạng, kho mã nguồn, pipeline CI/CD, dịch vụ SaaS hoặc một thành phần của chuỗi cung ứng phần mềm.

Mức độ quan trọng trả lời câu hỏi: **Nếu tài sản này bị xâm phạm hoặc ngừng hoạt động, tổ chức sẽ chịu hậu quả gì và hậu quả đó nghiêm trọng đến đâu?**

Ví dụ:

- Cổng thông tin nội bộ ít người sử dụng có thể có mức quan trọng trung bình.
- Hệ thống định danh doanh nghiệp có thể có mức quan trọng rất cao vì nhiều ứng dụng phụ thuộc vào nó.
- Cơ sở dữ liệu xử lý giao dịch tài chính có thể rất quan trọng vì ảnh hưởng tới dữ liệu, doanh thu và nghĩa vụ pháp lý.
- Một pipeline phát hành phần mềm có thể rất quan trọng vì kẻ tấn công chiếm được pipeline có thể phát tán mã độc tới nhiều sản phẩm.

Không nên đánh giá tài sản chỉ theo giá mua, kích thước máy chủ, số lượng người dùng hoặc việc tài sản có địa chỉ Internet. Một thành phần nhỏ có thể rất quan trọng nếu nó là điểm kiểm soát danh tính hoặc mắt xích bắt buộc trong một quy trình trọng yếu.

## 2. Phân biệt criticality với các khái niệm bảo mật khác

Criticality là một thuộc tính về tác động đối với tổ chức. Nó cần được kết hợp với những thông tin khác để đánh giá rủi ro.

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Asset criticality | Nếu tài sản bị ảnh hưởng, hậu quả đối với tổ chức lớn đến đâu? | Identity provider hỗ trợ đăng nhập cho nhiều hệ thống |
| Exposure | Ai có thể tiếp cận tài sản và qua đường nào? | API quản trị có thể truy cập từ Internet |
| Vulnerability severity | Điểm yếu kỹ thuật nghiêm trọng tới mức nào? | Lỗ hổng thực thi mã từ xa có điểm CVSS cao |
| Exploitability | Kẻ tấn công có thể khai thác điểm yếu trong điều kiện thực tế dễ đến đâu? | Không cần xác thực và có mã khai thác phổ biến |
| Threat likelihood | Khả năng xảy ra sự kiện đe dọa trong bối cảnh cụ thể ra sao? | Endpoint đang bị nhắm mục tiêu hoặc có dấu hiệu dò quét |
| Business impact | Tác động cụ thể tới hoạt động, tài chính, khách hàng và nghĩa vụ của tổ chức | Giao dịch bị gián đoạn hoặc dữ liệu bị lộ |

Một tài sản có criticality cao không nhất thiết đang có lỗ hổng. Ngược lại, một tài sản ít quan trọng vẫn có thể chứa lỗ hổng nghiêm trọng và cần xử lý.

Ví dụ, một API công khai có lỗ hổng nghiêm trọng nhưng chỉ phục vụ dữ liệu thử nghiệm có thể có tác động thấp hơn một hệ thống định danh không có lỗ hổng đã biết nhưng nếu ngừng hoạt động sẽ khiến toàn doanh nghiệp không thể truy cập các ứng dụng thiết yếu.

Do đó, cần giữ riêng các thuộc tính trong danh mục tài sản: mức quan trọng, trạng thái phơi lộ, lỗ hổng, khả năng khai thác, chủ sở hữu và bằng chứng.

## 3. Vì sao cần phân loại mức độ quan trọng?

### 3.1. Ưu tiên nguồn lực bảo mật

Một tổ chức thường có nhiều tài sản hơn khả năng kiểm tra và gia cố cùng lúc. Phân loại criticality giúp tập trung vào hệ thống có hậu quả lớn nếu bị xâm phạm hoặc gián đoạn.

Điều này hỗ trợ quyết định:

- Tài sản nào cần kiểm kê chi tiết và rà soát thường xuyên hơn.
- Tài sản nào cần kiểm thử bảo mật chuyên sâu.
- Phát hiện nào cần xử lý nhanh và cần cấp quản lý theo dõi.
- Hệ thống nào cần kiểm soát truy cập, phân vùng mạng và giám sát chặt hơn.
- Thay đổi nào cần đánh giá tác động trước khi triển khai.

### 3.2. Hiểu tác động vượt ra ngoài một máy chủ

Tài sản có thể là một mắt xích trong chuỗi phụ thuộc. Nếu một dịch vụ xác thực bị gián đoạn, nhiều ứng dụng phía sau có thể đồng thời không hoạt động. Nếu pipeline CI/CD bị chiếm, tác động có thể lan tới các sản phẩm được phát hành từ pipeline đó.

Criticality cần phản ánh cả vai trò trực tiếp và ảnh hưởng gián tiếp qua các phụ thuộc.

### 3.3. Kết nối bảo mật với nghiệp vụ

Đội kỹ thuật có thể mô tả một máy chủ, API hoặc cluster. Chủ sở hữu nghiệp vụ hiểu dịch vụ đó hỗ trợ quy trình nào, khách hàng nào và thời gian gián đoạn có thể chấp nhận được.

Kết hợp hai góc nhìn giúp mức phân loại có ý nghĩa thực tế, tránh việc mọi tài sản đều bị gán mức cao hoặc mức thấp theo cảm tính.

### 3.4. Hỗ trợ quản lý rủi ro còn lại

Một số rủi ro không thể loại bỏ ngay vì phụ thuộc vào kiến trúc, nhà cung cấp hoặc yêu cầu vận hành. Khi biết criticality, tổ chức có thể quyết định mức kiểm soát tạm thời, người chấp nhận rủi ro và thời hạn xem xét lại phù hợp.

## 4. Các chiều đánh giá mức độ quan trọng

Không nên dùng một tiêu chí đơn lẻ. Một bộ tiêu chí tốt xem xét hậu quả ở nhiều chiều và lựa chọn mức cao nhất hoặc cách tổng hợp đã được tổ chức phê duyệt.

### 4.1. Tác động tới tính sẵn sàng

Đánh giá hậu quả khi tài sản ngừng hoạt động hoặc không thể sử dụng:

- Quy trình kinh doanh nào bị dừng?
- Có bao nhiêu người dùng, khách hàng hoặc hệ thống bị ảnh hưởng?
- Có giải pháp dự phòng hoặc phương án vận hành thủ công không?
- Thời gian gián đoạn tối đa có thể chấp nhận là bao lâu?
- Việc khôi phục có phụ thuộc vào nhà cung cấp hoặc một nhóm nhỏ chuyên gia không?

Một dịch vụ xử lý giao dịch liên tục có thể có mức quan trọng cao hơn một trang thông tin tĩnh có thể phục hồi nhanh từ bản sao lưu.

### 4.2. Tác động tới tính bí mật

Đánh giá hậu quả nếu dữ liệu bị xem hoặc tiết lộ trái phép:

- Tài sản có lưu dữ liệu cá nhân, tài chính, sức khỏe, bí mật kinh doanh hoặc thông tin xác thực không?
- Dữ liệu thuộc khách hàng, nhân viên, đối tác hay tổ chức?
- Số lượng bản ghi và phạm vi người bị ảnh hưởng là bao nhiêu?
- Dữ liệu có thể được dùng để chiếm tài khoản hoặc tiếp cận hệ thống khác không?
- Có nghĩa vụ thông báo, hợp đồng hoặc quy định pháp luật liên quan không?

Một kho lưu trữ nhỏ chứa khóa ký phần mềm có thể quan trọng hơn một kho dữ liệu lớn chỉ chứa thông tin công khai.

### 4.3. Tác động tới tính toàn vẹn

Đánh giá hậu quả nếu dữ liệu, cấu hình hoặc kết quả xử lý bị sửa trái phép:

- Tài sản có quyết định số tiền, quyền truy cập hoặc trạng thái giao dịch không?
- Có thể thay đổi hồ sơ khách hàng, kết quả tính toán hoặc cấu hình bảo mật không?
- Một thay đổi sai có lan sang nhiều hệ thống khác không?
- Có cơ chế kiểm tra, đối soát và khôi phục dữ liệu không?

Ví dụ, hệ thống quản lý quyền IAM có thể không lưu dữ liệu nghiệp vụ lớn nhưng thay đổi trái phép tại đây có thể cấp quyền quản trị cho kẻ tấn công.

### 4.4. Tác động tài chính và vận hành

Xem xét doanh thu bị mất, chi phí khôi phục, chi phí hỗ trợ, phạt hợp đồng, chi phí điều tra và thời gian nhân sự phải dành để khắc phục.

Không nhất thiết phải có con số tài chính chính xác ở bước đầu. Có thể phân loại theo ngưỡng nội bộ như tác động nhỏ, đáng kể, lớn hoặc nghiêm trọng, sau đó gắn bằng chứng và giả định.

### 4.5. Tác động pháp lý, tuân thủ và uy tín

Một tài sản có thể chịu yêu cầu bảo vệ đặc biệt do loại dữ liệu hoặc ngành nghề. Sự cố có thể tạo nghĩa vụ thông báo, điều tra, lưu bằng chứng hoặc báo cáo cơ quan quản lý.

Cần xác định quy định và hợp đồng thực sự áp dụng cho tổ chức. Không tự gán một nghĩa vụ pháp lý chỉ dựa trên loại hệ thống; hãy phối hợp với bộ phận pháp chế hoặc tuân thủ khi cần.

### 4.6. Vai trò trong kiến trúc và mức độ phụ thuộc

Một tài sản có thể có criticality cao vì nhiều hệ thống khác phụ thuộc vào nó:

- Identity provider, DNS, PKI hoặc dịch vụ quản lý khóa.
- API gateway, service mesh, message broker hoặc nền tảng tích hợp.
- Nền tảng cloud control plane hoặc hệ thống quản trị mạng.
- Kho mã nguồn, registry, pipeline build và hệ thống ký artifact.
- Dịch vụ giám sát, logging hoặc backup dùng chung.

Đánh giá cả số lượng phụ thuộc, mức độ quan trọng của các hệ thống phụ thuộc và khả năng chuyển sang phương án thay thế.

### 4.7. Khả năng khôi phục và phương án thay thế

Một tài sản quan trọng có thể được giảm tác động nếu có dự phòng đã kiểm thử, bản sao lưu đáng tin cậy, phương án chuyển vùng hoặc quy trình vận hành thay thế.

Tuy nhiên, không nên hạ criticality chỉ vì có bản sao lưu trên giấy. Cần xác minh bản sao lưu có thể khôi phục, thời gian khôi phục đạt yêu cầu và dữ liệu phục hồi không bị xâm phạm cùng môi trường chính.

## 5. Đánh giá theo CIA và bối cảnh nghiệp vụ

Bộ ba CIA gồm Confidentiality (tính bí mật), Integrity (tính toàn vẹn) và Availability (tính sẵn sàng) là điểm khởi đầu hữu ích để đánh giá tác động bảo mật.

| Thành phần | Tình huống cần đánh giá | Câu hỏi |
|---|---|---|
| Confidentiality | Dữ liệu bị đọc hoặc tiết lộ | Ai bị ảnh hưởng và dữ liệu có nhạy cảm đến đâu? |
| Integrity | Dữ liệu hoặc cấu hình bị sửa | Quyết định hoặc giao dịch nào có thể sai lệch? |
| Availability | Dịch vụ bị ngừng hoặc suy giảm | Quy trình nào dừng và có thể kéo dài bao lâu? |

Có thể dùng thang mức thấp, trung bình, cao và nghiêm trọng cho từng thành phần. Mức tổng thể nên theo chính sách phân loại của tổ chức. Với tài sản mà một chiều có thể gây hậu quả đặc biệt lớn, nên áp dụng quy tắc nâng mức thay vì để điểm trung bình che khuất hậu quả đó.

Ví dụ:

- Một kho dữ liệu khách hàng có thể có Confidentiality rất cao.
- Một hệ thống kế toán chốt sổ có thể có Integrity rất cao.
- Một dịch vụ DNS hoặc định danh dùng chung có thể có Availability rất cao.
- Một hệ thống phát hành phần mềm có thể có cả Integrity và Confidentiality rất cao vì nó kiểm soát mã nguồn, artifact và khóa ký.

## 6. Phân cấp criticality

Tổ chức nên thống nhất một thang phân loại dễ hiểu, có mô tả và ví dụ cho từng mức. Bảng dưới đây là mẫu tham khảo; ngưỡng cụ thể cần được điều chỉnh theo quy mô và khẩu vị rủi ro của tổ chức.

| Mức | Mô tả tác động | Ví dụ điển hình |
|---|---|---|
| C1 - Rất cao | Sự cố có thể làm gián đoạn dịch vụ trọng yếu trên diện rộng, gây lộ dữ liệu đặc biệt nhạy cảm, làm mất kiểm soát danh tính hoặc ảnh hưởng lớn tới nhiều hệ thống | Identity provider trung tâm, hệ thống thanh toán cốt lõi, kho khóa ký phát hành |
| C2 - Cao | Sự cố ảnh hưởng đáng kể tới một quy trình kinh doanh quan trọng, nhóm khách hàng lớn hoặc dữ liệu nhạy cảm | CRM chính, API xử lý đơn hàng, cơ sở dữ liệu nghiệp vụ quan trọng |
| C3 - Trung bình | Sự cố gây gián đoạn hoặc thiệt hại giới hạn, có phương án thay thế hợp lý | Cổng báo cáo nội bộ, ứng dụng hỗ trợ một phòng ban |
| C4 - Thấp | Tác động nhỏ, dễ khôi phục và không ảnh hưởng đáng kể tới dữ liệu hoặc quy trình trọng yếu | Website thông tin công khai, môi trường demo không chứa dữ liệu thật |

Không nên coi ví dụ trong bảng là quy tắc cố định. Một website công khai có thể lên C1 nếu nó là cổng duy nhất cho một dịch vụ khẩn cấp; một máy chủ cơ sở dữ liệu có thể ở mức thấp nếu chỉ chứa dữ liệu giả lập và được cô lập hoàn toàn.

### 6.1. Mô tả ngưỡng bằng hậu quả

Để phân loại nhất quán, tổ chức nên mô tả ngưỡng cụ thể cho từng chiều, chẳng hạn:

- Phạm vi người dùng hoặc khách hàng bị ảnh hưởng.
- Thời gian gián đoạn và mức doanh thu hoặc dịch vụ bị tác động.
- Phân loại dữ liệu và số lượng bản ghi.
- Mức quyền có thể bị chiếm hoặc số hệ thống phụ thuộc.
- Nghĩa vụ hợp đồng, pháp lý hoặc thời hạn báo cáo.
- Thời gian và độ tin cậy của phương án khôi phục.

Các ngưỡng số lượng hoặc thời gian phải lấy từ Business Impact Analysis (BIA), yêu cầu dịch vụ và chính sách nội bộ. Không nên tự tạo một ngưỡng phổ quát cho mọi tổ chức.

### 6.2. Dùng mức cao nhất khi có hậu quả nghiêm trọng

Một cách thận trọng là lấy mức cao nhất trong các chiều CIA và tác động nghiệp vụ làm mức criticality ban đầu. Sau đó, hội đồng hoặc chủ sở hữu có thể điều chỉnh nếu có bằng chứng về phương án giảm tác động đã được kiểm thử.

Cách này giúp tránh việc một chiều rủi ro rất cao bị bù trừ bởi nhiều chiều thấp. Nếu tổ chức dùng mô hình tính điểm tổng hợp, cần có quy tắc nâng mức bắt buộc cho các trường hợp đặc biệt.

## 7. Quy trình phân loại tài sản

### Bước 1: Xác định đúng tài sản

Dùng định danh ổn định và mô tả rõ ranh giới. Một tên sản phẩm có thể bao gồm nhiều ứng dụng, API, database và môi trường với criticality khác nhau.

Không gộp toàn bộ một nền tảng thành một bản ghi nếu các thành phần có owner, dữ liệu hoặc tác động khác nhau. Cũng không chia quá nhỏ tới mức không thể hiểu vai trò nghiệp vụ của chúng.

### Bước 2: Xác định chủ sở hữu nghiệp vụ và kỹ thuật

Chủ sở hữu nghiệp vụ giải thích quy trình và hậu quả. Chủ sở hữu kỹ thuật cung cấp kiến trúc, dữ liệu, phụ thuộc và phương án khôi phục.

Một nhóm vận hành có thể quản lý máy chủ nhưng không phải đơn vị chịu trách nhiệm cuối cùng về quy trình kinh doanh mà máy chủ hỗ trợ. Cần ghi cả hai vai trò khi phù hợp.

### Bước 3: Thu thập bằng chứng

Nguồn thông tin có thể gồm:

- CMDB và danh mục ứng dụng.
- Sơ đồ kiến trúc, luồng dữ liệu và bản đồ phụ thuộc.
- Phân loại dữ liệu và hồ sơ quyền truy cập.
- BIA, SLA, RTO và RPO đã được phê duyệt.
- Cloud inventory, cấu hình mạng và danh tính.
- Hợp đồng nhà cung cấp và yêu cầu dịch vụ.
- Kết quả diễn tập khôi phục và kiểm thử dự phòng.
- Xác nhận của chủ sở hữu nghiệp vụ và kỹ thuật.

Ghi lại nguồn, ngày quan sát và người xác nhận. Nếu bằng chứng chưa đủ, đánh dấu mức phân loại tạm thời và tạo việc cần xác minh.

### Bước 4: Đánh giá từng chiều tác động

Đánh giá CIA, nghiệp vụ, tài chính, tuân thủ, phụ thuộc và khả năng khôi phục. Với mỗi chiều, ghi tình huống cụ thể và hậu quả có thể xảy ra.

Ví dụ, thay vì ghi “ảnh hưởng cao”, hãy ghi “nếu dịch vụ định danh ngừng hoạt động, các ứng dụng bán hàng và hỗ trợ không thể xác thực người dùng; chưa có nhà cung cấp định danh dự phòng đã kiểm thử”.

### Bước 5: Gán mức và giải thích

Áp dụng thang phân loại đã thống nhất. Ghi rõ lý do chọn mức, chiều tác động quyết định và các giả định quan trọng.

Nếu các nguồn bằng chứng mâu thuẫn, không tự chọn con số thuận tiện. Hãy yêu cầu chủ sở hữu xác minh hoặc gán mức tạm thời theo chính sách của tổ chức.

### Bước 6: Xác nhận và phê duyệt

Chủ sở hữu nghiệp vụ xác nhận tác động tới quy trình. Chủ sở hữu kỹ thuật xác nhận kiến trúc, dữ liệu và phụ thuộc. Đơn vị quản lý rủi ro hoặc bảo mật phê duyệt theo ma trận trách nhiệm.

Tài sản criticality cao nên có cấp phê duyệt phù hợp và được rà soát định kỳ.

### Bước 7: Liên kết với kiểm soát bảo mật

Dùng mức criticality để định hướng:

- Tần suất kiểm kê và rà soát cấu hình.
- Mức độ giám sát và cảnh báo.
- Yêu cầu MFA, phân quyền và phân vùng mạng.
- Chu kỳ vá lỗi và thời hạn xử lý phát hiện.
- Phạm vi kiểm thử, kế hoạch khôi phục và diễn tập.
- Yêu cầu đối với nhà cung cấp và tích hợp bên thứ ba.

Criticality là đầu vào cho quyết định bảo mật. Nó không tự động quyết định mọi biện pháp kỹ thuật; cần kết hợp exposure, lỗ hổng, threat intelligence và khả năng khai thác.

## 8. Mô hình chấm điểm tham khảo

Nếu cần so sánh nhiều tài sản, có thể dùng thang điểm định tính từ 1 đến 4 cho từng chiều. Ví dụ:

| Điểm | Mức tác động |
|---|---|
| 1 | Nhỏ, giới hạn và có thể phục hồi dễ dàng |
| 2 | Đáng kể nhưng có phương án thay thế |
| 3 | Lớn, ảnh hưởng quy trình quan trọng hoặc dữ liệu nhạy cảm |
| 4 | Nghiêm trọng, ảnh hưởng dịch vụ trọng yếu, quyền kiểm soát hoặc dữ liệu đặc biệt nhạy cảm |

Một mô hình đơn giản có thể ghi các điểm riêng cho:

- C: tác động tới tính bí mật.
- I: tác động tới tính toàn vẹn.
- A: tác động tới tính sẵn sàng.
- B: tác động nghiệp vụ, tài chính và tuân thủ.
- D: mức phụ thuộc của các hệ thống khác.

Có thể lấy điểm lớn nhất làm mức criticality ban đầu:

~~~text
Criticality = max(C, I, A, B, D)
~~~

Đây là cách phân loại định tính minh bạch, không phải công thức xác suất rủi ro. Nếu tổ chức chọn cách tính trung bình có trọng số, phải công bố trọng số, ngưỡng, quy tắc nâng mức và cách xử lý dữ liệu thiếu.

### Ví dụ tính mức

Giả sử một API xử lý giao dịch có các đánh giá:

- C = 3: xử lý thông tin khách hàng nhạy cảm.
- I = 4: thay đổi trái phép có thể làm sai trạng thái giao dịch.
- A = 3: gián đoạn ảnh hưởng đáng kể tới quy trình bán hàng.
- B = 4: có thể gây tổn thất tài chính và nghĩa vụ đối soát.
- D = 3: nhiều ứng dụng phụ thuộc vào API.

Theo quy tắc lấy mức cao nhất, criticality ban đầu là 4 - nghiêm trọng. Kết quả này cần được chủ sở hữu xác nhận và gắn với bằng chứng cụ thể.

### Không để điểm số tạo cảm giác chính xác giả

Điểm 3,2 không có nghĩa tác động đã được đo chính xác hơn điểm 3. Nếu tiêu chí đầu vào mang tính định tính, kết quả cũng chỉ là công cụ hỗ trợ phân loại.

Hãy lưu cả điểm, mô tả hậu quả, giả định và độ tin cậy của dữ liệu. Với tài sản mới hoặc chưa có owner, nên ghi trạng thái tạm thời thay vì khẳng định một mức đã được xác nhận.

## 9. Criticality trong bối cảnh attack surface

Khi kết hợp criticality với exposure, tổ chức có thể tìm ra tài sản cần chú ý trước.

| Criticality | Exposure | Hướng ưu tiên |
|---|---|---|
| Cao | Công khai rộng | Ưu tiên rà soát ngay, xác minh kiểm soát và đường tấn công |
| Cao | Giới hạn truy cập | Kiểm tra danh tính, quyền, mạng quản trị và phụ thuộc |
| Thấp | Công khai rộng | Xác minh cấu hình, dữ liệu và khả năng bị lạm dụng |
| Thấp | Hạn chế | Duy trì kiểm kê và kiểm soát cơ bản theo chính sách |

Đây là ma trận định hướng, không phải kết luận rủi ro cuối cùng. Một tài sản criticality thấp có thể trở thành đường vào tới tài sản criticality cao. Ví dụ, một máy chủ web ít quan trọng nhưng có thông tin xác thực dùng chung hoặc kết nối quản trị có thể mở đường sang hệ thống trọng yếu.

Do đó, cần đánh giá đường tấn công và quyền có thể đạt được sau khi xâm nhập, không chỉ nhìn vào criticality riêng lẻ của điểm vào.

### 9.1. Ưu tiên theo tổ hợp yếu tố

Một cách thực tế là xem xét đồng thời:

- Mức criticality của tài sản.
- Mức độ phơi lộ và khả năng tiếp cận.
- Mức nghiêm trọng và khả năng khai thác của điểm yếu.
- Bằng chứng về hoạt động đe dọa hoặc khai thác đang diễn ra.
- Quyền và phạm vi hệ thống có thể tiếp cận qua tài sản.
- Hiệu lực của biện pháp kiểm soát hiện có.

Ví dụ, một endpoint quản trị C1 công khai và không có MFA cần được xử lý nhanh. Một API C3 có lỗi cấu hình giới hạn ở dữ liệu thử nghiệm có thể được xử lý theo lịch thông thường, nếu không có đường đi tới hệ thống quan trọng.

## 10. Đánh giá criticality cho từng nhóm tài sản

### 10.1. Ứng dụng và API

Xem xét quy trình nghiệp vụ được hỗ trợ, dữ liệu được xử lý, vai trò người dùng, endpoint quản trị và các dịch vụ phụ thuộc.

Một API có thể không lưu dữ liệu nhưng có quyền gọi database hoặc dịch vụ thanh toán. Criticality cần phản ánh khả năng và hậu quả của các hành động mà API thực hiện.

### 10.2. Cơ sở dữ liệu và kho lưu trữ

Đánh giá phân loại dữ liệu, số lượng bản ghi, khả năng khôi phục, tính toàn vẹn và các ứng dụng phụ thuộc.

Cần phân biệt dữ liệu production, dữ liệu đã ẩn danh và dữ liệu thử nghiệm. Một bản sao lưu cũng có thể có criticality cao nếu nó là nguồn phục hồi duy nhất hoặc chứa dữ liệu nhạy cảm.

### 10.3. Danh tính và quyền đặc biệt

Identity provider, hệ thống IAM, tài khoản quản trị, khóa truy cập và tài khoản dịch vụ có thể kiểm soát nhiều tài sản khác.

Đánh giá phạm vi quyền, số hệ thống phụ thuộc, khả năng cấp quyền mới, khả năng thu hồi và cách phát hiện hành vi bất thường. Tài khoản có quyền rộng cần được phân loại theo tác động tối đa mà quyền đó cho phép.

### 10.4. Mạng và hạ tầng cloud

Đánh giá vai trò của VPC/VNet, firewall, DNS, load balancer, Kubernetes control plane, cloud management plane và hệ thống kết nối.

Một thiết bị mạng hoặc tài khoản cloud quản trị có thể có criticality rất cao dù không xử lý dữ liệu nghiệp vụ trực tiếp, vì nó kiểm soát đường đi hoặc quyền truy cập của nhiều hệ thống.

### 10.5. Chuỗi cung ứng phần mềm

Các thành phần như kho mã nguồn, pipeline CI/CD, package registry, hệ thống ký artifact và kho bí mật có thể ảnh hưởng tới nhiều sản phẩm.

Cần xem xét khả năng một thay đổi trái phép được phát hành tới người dùng, số sản phẩm phụ thuộc và khả năng xác minh nguồn gốc artifact. Pipeline build có quyền ký và phát hành cần được bảo vệ như một tài sản quan trọng.

### 10.6. SaaS và nhà cung cấp

Đánh giá tenant, loại dữ liệu chia sẻ, quyền tích hợp, mức độ phụ thuộc vào dịch vụ và khả năng xuất dữ liệu hoặc chuyển sang nhà cung cấp khác.

Criticality của dịch vụ SaaS có thể cao ngay cả khi tổ chức không quản lý hạ tầng bên dưới. Việc phân loại không cấp quyền kiểm thử hạ tầng nhà cung cấp; quyền và phạm vi đánh giá vẫn phải tuân theo thỏa thuận riêng.

## 11. Liên kết criticality với RTO, RPO và kế hoạch khôi phục

RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn. RPO (Recovery Point Objective) là mức mất dữ liệu theo thời gian mà tổ chức có thể chấp nhận.

Hai chỉ số này hỗ trợ đánh giá tác động sẵn sàng và yêu cầu khôi phục:

- RTO ngắn thường cho thấy dịch vụ cần được khôi phục nhanh.
- RPO thấp thường yêu cầu khả năng phục hồi dữ liệu với mức mất mát rất nhỏ.
- Dịch vụ không có phương án dự phòng có thể có tác động lớn hơn khi gặp sự cố.
- Phương án khôi phục cần được kiểm thử để chứng minh có thể đáp ứng mục tiêu.

RTO và RPO không tự động xác định criticality. Chúng là các yêu cầu phục hồi được xây dựng từ phân tích tác động nghiệp vụ. Cần đối chiếu với BIA và chủ sở hữu dịch vụ.

Ví dụ, hệ thống giao dịch có RTO 30 phút và RPO 5 phút có thể cần hạ tầng dự phòng, sao lưu liên tục và giám sát nghiêm ngặt. Nếu các mục tiêu này chưa được kiểm thử, không nên giả định tác động đã được giảm.

## 12. Quản lý hồ sơ criticality trong danh mục tài sản

Một bản ghi nên đủ thông tin để người khác hiểu vì sao tài sản được xếp loại ở mức đó.

| Trường | Nội dung |
|---|---|
| Asset ID | Mã định danh ổn định |
| Tên và loại | Ứng dụng, API, database, identity, network, cloud hoặc SaaS |
| Owner nghiệp vụ | Đơn vị chịu trách nhiệm về quy trình |
| Owner kỹ thuật | Nhóm quản lý và vận hành |
| Môi trường | Production, staging, development hoặc sandbox |
| Data classification | Phân loại dữ liệu được xử lý |
| Criticality | Mức C1-C4 hoặc thang nội bộ |
| CIA impact | Mức tác động bí mật, toàn vẹn và sẵn sàng |
| Business impact | Hậu quả nghiệp vụ, tài chính, pháp lý và uy tín |
| Dependencies | Tài sản phụ thuộc và tài sản mà nó phụ thuộc |
| RTO/RPO | Mục tiêu phục hồi đã được phê duyệt |
| Exposure | Internet, mạng riêng, VPN, SaaS hoặc giới hạn nguồn |
| Evidence | Nguồn, ngày đánh giá, giả định và người xác nhận |
| Review date | Ngày rà soát tiếp theo |

Ví dụ bản ghi minh họa:

~~~yaml
asset_id: IDP-001
name: enterprise-identity-provider
type: identity_service
environment: production
business_owner: enterprise-it
technical_owner: identity-platform
data_classification: confidential
criticality: C1
impact:
  confidentiality: 3
  integrity: 4
  availability: 4
  business: 4
  dependency: 4
dependencies:
  supports:
    - customer-portal
    - employee-workspace
    - cloud-management
recovery:
  rto: "1 hour"
  rpo: "15 minutes"
exposure: internet-login-and-private-admin
evidence:
  source: business-impact-review
  confidence: high
review_date: "2027-05-01"
status: confirmed
~~~

Các giá trị trong ví dụ chỉ nhằm minh họa cấu trúc. Dữ liệu thật phải được xác nhận với chủ sở hữu và hồ sơ phục hồi của tổ chức. Không ghi mật khẩu, token hoặc khóa bí mật vào danh mục.

## 13. Ví dụ thực tế: đánh giá mức quan trọng của hệ thống định danh

Một tổ chức có cổng nhân viên, cổng khách hàng, hệ thống quản trị cloud và nhiều ứng dụng SaaS cùng sử dụng một identity provider.

Nhóm đánh giá thực hiện:

1. **Xác định vai trò:** identity provider xác thực người dùng và cấp token cho nhiều ứng dụng.
2. **Lập bản đồ phụ thuộc:** ghi nhận cổng nhân viên, ứng dụng khách hàng, bảng điều khiển cloud và các tích hợp SaaS.
3. **Đánh giá CIA:** thay đổi trái phép chính sách hoặc quyền có thể ảnh hưởng tới tính toàn vẹn; lộ thông tin xác thực ảnh hưởng tới tính bí mật; gián đoạn dịch vụ ảnh hưởng tới tính sẵn sàng.
4. **Đánh giá nghiệp vụ:** nhiều nhóm người dùng không thể truy cập ứng dụng thiết yếu nếu hệ thống ngừng hoạt động.
5. **Kiểm tra khôi phục:** xem xét dự phòng, quy trình khôi phục tài khoản quản trị và khả năng chuyển sang phương án xác thực thay thế.
6. **Xếp loại:** đề xuất C1 vì hậu quả có thể lan tới nhiều hệ thống và quyền quản trị.
7. **Liên kết kiểm soát:** ưu tiên MFA mạnh cho tài khoản đặc quyền, bảo vệ quy trình khôi phục, giám sát thay đổi quyền, kiểm thử khôi phục và theo dõi tích hợp.

Điểm quan trọng là mức C1 xuất phát từ tác động và phụ thuộc của hệ thống. Việc hệ thống có giao diện đăng nhập công khai chỉ là một yếu tố exposure cần được đánh giá riêng.

## 14. Rà soát và cập nhật mức criticality

Criticality có thể thay đổi khi:

- Ứng dụng bắt đầu xử lý loại dữ liệu nhạy cảm hơn.
- Một dịch vụ mới phụ thuộc vào tài sản hiện tại.
- Tổ chức thay đổi quy trình kinh doanh hoặc phạm vi khách hàng.
- Hệ thống được chuyển lên cloud hoặc thay đổi kiến trúc.
- Nhà cung cấp ngừng dịch vụ hoặc thay đổi điều khoản.
- Phương án dự phòng được triển khai hoặc không còn hoạt động.
- Quyền của tài khoản dịch vụ hoặc workload được mở rộng.
- Yêu cầu pháp lý, hợp đồng hoặc SLA thay đổi.

Nên rà soát theo lịch và theo sự kiện. Tài sản C1/C2 thường cần tần suất rà soát cao hơn theo chính sách nội bộ. Tài sản có thay đổi lớn về dữ liệu, phụ thuộc hoặc quyền cần được đánh giá lại ngay khi thay đổi được đề xuất.

Mỗi lần cập nhật cần lưu:

- Mức cũ và mức mới.
- Lý do thay đổi.
- Bằng chứng và giả định.
- Người đề xuất, người xác nhận và người phê duyệt.
- Ngày hiệu lực và ngày rà soát tiếp theo.
- Các kiểm soát hoặc kế hoạch xử lý cần điều chỉnh.

Không hạ criticality chỉ để giảm số lượng phát hiện hoặc đáp ứng mục tiêu báo cáo. Mọi điều chỉnh phải dựa trên thay đổi thực tế và bằng chứng có thể kiểm tra.

## 15. Những sai lầm thường gặp

**Đánh đồng criticality với mức độ phơi lộ:** tài sản công khai không mặc nhiên là tài sản quan trọng nhất. Cần đánh giá hậu quả nghiệp vụ và dữ liệu.

**Dựa vào kích thước hoặc giá trị phần cứng:** một tài khoản quản trị hoặc khóa ký có thể quan trọng hơn máy chủ lớn vì nó kiểm soát nhiều hệ thống.

**Chỉ hỏi owner kỹ thuật:** cần có góc nhìn của chủ sở hữu nghiệp vụ về khách hàng, doanh thu, quy trình và nghĩa vụ.

**Cộng điểm để che khuất hậu quả nghiêm trọng:** nếu một chiều CIA có tác động rất lớn, điểm trung bình có thể làm giảm mức phân loại không hợp lý. Cần quy tắc nâng mức.

**Coi bản sao lưu là bảo đảm khôi phục:** phải kiểm thử phục hồi và xác minh bản sao lưu không bị ảnh hưởng cùng môi trường chính.

**Không xem xét phụ thuộc:** một dịch vụ trung tâm có thể có tác động lan rộng dù chức năng trực tiếp đơn giản.

**Không ghi bằng chứng và ngày rà soát:** mức phân loại sẽ nhanh chóng lỗi thời nếu không có owner và chu kỳ cập nhật.

**Dùng criticality thay cho đánh giá rủi ro:** criticality là một đầu vào; cần kết hợp threat, exposure, vulnerability, exploitability và kiểm soát hiện có.

## 16. Checklist đánh giá asset criticality

Dùng checklist sau khi tạo mới hoặc rà soát một tài sản:

- [ ] Tài sản có định danh, loại và ranh giới rõ ràng.
- [ ] Có chủ sở hữu nghiệp vụ và chủ sở hữu kỹ thuật.
- [ ] Đã xác định quy trình và dịch vụ mà tài sản hỗ trợ.
- [ ] Đã phân loại dữ liệu được lưu trữ hoặc xử lý.
- [ ] Đã đánh giá hậu quả về bí mật, toàn vẹn và sẵn sàng.
- [ ] Đã xem xét tác động tài chính, pháp lý, tuân thủ và uy tín.
- [ ] Đã lập bản đồ các hệ thống phụ thuộc và quyền mà tài sản nắm giữ.
- [ ] Đã kiểm tra phương án thay thế, RTO, RPO và kết quả diễn tập phục hồi.
- [ ] Mức criticality có mô tả hậu quả và bằng chứng hỗ trợ.
- [ ] Các giả định và điểm chưa chắc chắn được ghi rõ.
- [ ] Mức phân loại được chủ sở hữu xác nhận và phê duyệt đúng thẩm quyền.
- [ ] Exposure, vulnerability và threat được quản lý thành thuộc tính riêng.
- [ ] Các kiểm soát bảo mật được liên kết với mức criticality.
- [ ] Có ngày rà soát tiếp theo và sự kiện kích hoạt đánh giá lại.

## 17. Kết luận

Asset criticality giúp tổ chức hiểu tài sản nào có hậu quả lớn nhất nếu bị xâm phạm, thay đổi trái phép hoặc ngừng hoạt động. Việc phân loại cần dựa trên tác động CIA, nghiệp vụ, dữ liệu, phụ thuộc, tuân thủ và khả năng khôi phục, với xác nhận của cả chủ sở hữu nghiệp vụ lẫn kỹ thuật.

Khi kết hợp criticality với exposure, vulnerability, exploitability và threat, đội bảo mật có thể ưu tiên kiểm kê, gia cố, giám sát và kiểm thử attack surface theo tác động thực tế. Mức phân loại phải có bằng chứng, người chịu trách nhiệm và lịch rà soát để luôn phản ánh đúng vai trò hiện tại của tài sản.

## Thuật ngữ cần nhớ

- **Asset criticality:** mức độ quan trọng của tài sản dựa trên hậu quả nếu tài sản bị ảnh hưởng.
- **Business impact:** tác động tới quy trình, khách hàng, tài chính, tuân thủ và uy tín.
- **CIA:** ba thuộc tính bảo mật gồm tính bí mật, tính toàn vẹn và tính sẵn sàng.
- **BIA:** phân tích tác động nghiệp vụ để xác định quy trình trọng yếu và yêu cầu phục hồi.
- **RTO:** thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn.
- **RPO:** mức mất dữ liệu tối đa theo thời gian mà tổ chức có thể chấp nhận.
- **Dependency:** quan hệ phụ thuộc giữa tài sản và dịch vụ khác.
- **Exposure:** mức độ và cách thức tài sản có thể được tiếp cận.
- **Residual risk:** rủi ro còn lại sau khi áp dụng các biện pháp kiểm soát.

