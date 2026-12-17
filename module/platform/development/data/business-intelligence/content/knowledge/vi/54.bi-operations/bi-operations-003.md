# Tiếp nhận sự cố và phân loại mức ảnh hưởng đến quyết định kinh doanh

> **Chương:** Vận hành  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt sự cố BI với yêu cầu dịch vụ, yêu cầu thay đổi và vấn đề chất lượng dữ liệu đã biết.
- Tiếp nhận sự cố từ người dùng, hệ thống giám sát hoặc pipeline theo một mẫu thống nhất.
- Xác định báo cáo, KPI, nguồn dữ liệu, nhóm người dùng và quyết định kinh doanh bị ảnh hưởng.
- Phân loại mức độ nghiêm trọng (severity) dựa trên tác động thực tế và mức khẩn cấp.
- Phân biệt severity với priority, SLA và mức độ phức tạp kỹ thuật.
- Nhận diện sự cố về tính sẵn sàng, độ chính xác, độ mới, bảo mật và quyền truy cập.
- Thiết lập quy trình triage, escalation, xử lý, khôi phục và xác nhận.
- Truyền thông trạng thái và hướng dẫn người dùng ra quyết định an toàn khi số liệu chưa đáng tin cậy.
- Đo lường hiệu quả xử lý qua thời gian phản hồi, thời gian khôi phục và sự cố tái diễn.
- Viết incident record và post-incident review có bằng chứng.

## 2. Sự cố BI là gì?

Sự cố BI (BI incident) là một sự kiện làm giảm hoặc làm mất khả năng sử dụng báo cáo, dữ liệu, KPI hay dịch vụ phân tích theo mục đích đã cam kết. Sự cố có thể làm người dùng không truy cập được báo cáo, nhận số liệu sai, xem dữ liệu cũ, bị cấp quyền sai hoặc không thể hoàn thành quyết định đúng thời điểm.

Một dashboard tải bình thường vẫn có thể đang gặp sự cố. Ví dụ, báo cáo doanh thu hiển thị đầy đủ nhưng pipeline bỏ sót dữ liệu của một khu vực. Người dùng vẫn nhìn thấy biểu đồ và KPI, nhưng số liệu không đầy đủ và có thể dẫn đến quyết định sai.

Vì vậy, trạng thái kỹ thuật “service up” không đồng nghĩa với “business information is correct”.

### 2.1. Các nhóm sự cố BI thường gặp

| Nhóm | Ví dụ | Rủi ro kinh doanh |
|---|---|---|
| Availability | Dashboard không mở, gateway/API ngừng hoạt động | Người dùng không thể ra quyết định đúng hạn |
| Data accuracy | Join sai làm doanh thu bị nhân đôi | Quyết định dựa trên số liệu sai |
| Data completeness | Thiếu file của một Region | So sánh khu vực không đầy đủ |
| Data freshness | Refresh trễ, dữ liệu chưa đến kỳ mới | Dùng thông tin cũ để điều hành |
| Security/privacy | Người dùng thấy dữ liệu ngoài quyền | Rò rỉ dữ liệu và vi phạm chính sách |
| Performance | Truy vấn quá chậm hoặc timeout | Không thể phân tích trong cửa sổ quyết định |
| Distribution | Subscription không gửi hoặc gửi nhầm người | Người nhận thiếu hoặc nhận sai báo cáo |
| Semantic/model | Measure, relationship hoặc filter sai | KPI và phân tích không còn cùng ý nghĩa |
| Integration | API, connector hoặc nguồn upstream lỗi | Dữ liệu không được nạp hoặc đồng bộ |

### 2.2. Sự cố khác với yêu cầu dịch vụ và thay đổi

| Loại yêu cầu | Bản chất | Ví dụ |
|---|---|---|
| Incident | Dịch vụ đã hoạt động nhưng bị gián đoạn hoặc suy giảm ngoài dự kiến | Dashboard hôm nay không hiển thị dữ liệu mới |
| Service request | Yêu cầu hỗ trợ hoặc cấp dịch vụ theo quy trình | Xin quyền xem report đã được phê duyệt |
| Change request | Đề xuất thay đổi có kế hoạch | Thêm KPI Net Sales vào dashboard |
| Problem | Nguyên nhân gốc hoặc nhóm sự cố lặp lại cần xử lý lâu dài | Refresh thường xuyên timeout do thiết kế query |
| Data issue | Bất thường dữ liệu cần xác minh; có thể trở thành incident | Tổng Sales thấp bất thường so với nguồn |

Một data issue chưa chắc là incident nếu chưa ảnh hưởng dịch vụ hoặc người dùng. Khi dữ liệu sai đã được công bố hoặc ảnh hưởng quyết định, cần quản lý như incident và mở problem record nếu nguyên nhân có tính hệ thống.

## 3. Tác động kinh doanh là cơ sở phân loại

Không phân loại sự cố chỉ dựa trên số lượng lỗi kỹ thuật, số dòng log hoặc mức khó sửa. Cần trả lời: người dùng nào bị ảnh hưởng, thông tin nào không đáng tin cậy và quyết định nào bị trì hoãn hoặc có nguy cơ sai.

### 3.1. Sáu chiều đánh giá tác động

1. **Mức quan trọng của quyết định:** quyết định vận hành theo ca, phân bổ hàng, giá bán, ngân sách, hoa hồng, báo cáo tài chính hay điều hành cấp cao.
2. **Phạm vi người dùng:** một cá nhân, một cửa hàng, một phòng ban, nhiều khu vực hay toàn doanh nghiệp.
3. **Phạm vi dữ liệu:** một chart, một KPI, một dataset, nhiều report hay nhiều tenant.
4. **Tính đúng đắn:** dữ liệu sai, thiếu, trùng, cũ hay không thể xác minh.
5. **Thời điểm:** có đang trong giờ chốt sổ, họp điều hành, chốt đơn, lập kế hoạch hoặc thời hạn báo cáo không.
6. **Khả năng thay thế:** có nguồn kiểm soát khác, bản báo cáo đã xác minh hoặc quy trình thủ công an toàn không.

### 3.2. Tác động không chỉ là số người dùng

Một lỗi ảnh hưởng một người có thể rất nghiêm trọng nếu người đó chịu trách nhiệm phê duyệt giao dịch tài chính hoặc phân bổ nguồn lực lớn. Ngược lại, một lỗi giao diện ảnh hưởng nhiều người nhưng không làm sai số liệu hoặc cản trở công việc có thể có severity thấp hơn.

Đánh giá cần xét cả phạm vi và hậu quả của quyết định.

### 3.3. Câu hỏi triage ban đầu

- Báo cáo hoặc KPI nào bị ảnh hưởng?
- Dữ liệu sai, thiếu, cũ hay không truy cập được?
- Số liệu cuối cùng đã được publish hoặc gửi cho ai?
- Quyết định nào đang chờ dữ liệu này?
- Có thời hạn cụ thể trong hôm nay hoặc kỳ hiện tại không?
- Có nguồn độc lập để đối soát không?
- Có nguy cơ lộ dữ liệu hoặc truy cập vượt quyền không?
- Có thể tạm dừng report, đánh dấu stale hoặc dùng phương án thay thế đã xác minh không?

Nếu chưa biết số liệu có đúng hay không, phải đánh dấu trạng thái chưa xác minh; không suy luận rằng báo cáo đúng chỉ vì dashboard vẫn tải được.

## 4. Severity, priority, urgency và SLA

Các khái niệm này liên quan nhưng không giống nhau.

- **Severity:** mức độ nghiêm trọng của tác động mà sự cố gây ra.
- **Priority:** thứ tự xử lý so với các công việc khác, có xét severity, thời hạn, nguồn lực và cam kết.
- **Urgency:** mức nhanh chóng cần xử lý để tránh hoặc giảm hậu quả.
- **SLA:** cam kết dịch vụ, ví dụ thời gian phản hồi hoặc khôi phục theo hợp đồng/chính sách.
- **Technical complexity:** độ khó kỹ thuật để khắc phục; không quyết định severity.

Một lỗi có thể khó sửa nhưng ít ảnh hưởng người dùng; một lỗi chỉ cần đổi cấu hình nhưng đang làm lộ dữ liệu có thể là sự cố nghiêm trọng.

### 4.1. Thang severity minh họa

Các mức dưới đây là mô hình nội bộ tham khảo. Tổ chức phải phê duyệt định nghĩa, ngưỡng và SLA phù hợp với dịch vụ của mình.

| Mức | Tên | Tác động điển hình | Ví dụ |
|---|---|---|---|
| SEV-1 | Critical | Quyết định trọng yếu bị ảnh hưởng diện rộng; dữ liệu sai nghiêm trọng; lộ dữ liệu hoặc mất kiểm soát quyền | Dashboard tài chính toàn công ty sai trong kỳ chốt; tenant xem được dữ liệu tenant khác |
| SEV-2 | High | Một dịch vụ/KPI quan trọng suy giảm; nhiều nhóm bị ảnh hưởng; workaround hạn chế | Sales mart thiếu một Region trong kỳ điều hành |
| SEV-3 | Medium | Ảnh hưởng nhóm nhỏ hoặc một report; có workaround đã xác minh | Một dashboard cửa hàng tải chậm nhưng có report dự phòng |
| SEV-4 | Low | Ảnh hưởng nhỏ, không cản trở quyết định chính | Nhãn biểu đồ sai hoặc lỗi định dạng không đổi số liệu |

Nếu phát hiện nghi ngờ rò rỉ dữ liệu, truy cập trái phép hoặc mất tính toàn vẹn, phải báo ngay Security/Privacy theo quy trình incident response; không hạ mức chỉ vì số người bị ảnh hưởng hiện biết được còn ít.

### 4.2. Ma trận tác động và khẩn cấp

| Tác động kinh doanh | Khẩn cấp cao | Khẩn cấp trung bình | Khẩn cấp thấp |
|---|---|---|---|
| Rất cao | SEV-1 | SEV-1/2 theo thời hạn | SEV-2 nếu có biện pháp kiểm soát |
| Cao | SEV-2 | SEV-2/3 | SEV-3 |
| Trung bình | SEV-2/3 | SEV-3 | SEV-3/4 |
| Thấp | SEV-3 | SEV-4 | SEV-4 |

Ma trận chỉ là điểm khởi đầu. Security/privacy incident, dữ liệu tài chính trọng yếu hoặc dữ liệu đã phát hành sai có thể cần mức tối thiểu được quy định riêng.

### 4.3. Severity có thể thay đổi

Severity là đánh giá hiện tại dựa trên bằng chứng. Khi phát hiện thêm report bị ảnh hưởng, số liệu sai đã được gửi ra ngoài hoặc workaround không an toàn, cần nâng severity. Khi đã cô lập được tác động và xác minh phương án thay thế, có thể hạ mức theo quyền quyết định đã quy định.

Mọi lần thay đổi severity phải ghi thời điểm, người quyết định và lý do.

## 5. Tiếp nhận sự cố và tạo incident record

Mọi sự cố cần có một record thống nhất để không phụ thuộc vào việc trao đổi rời rạc qua chat hoặc email.

### 5.1. Kênh tiếp nhận

- Monitoring/alert của pipeline, warehouse, semantic model hoặc dashboard.
- Service desk/ticketing system.
- Kênh hỗ trợ BI đã được công bố.
- Email hoặc cuộc gọi từ business owner.
- Báo cáo của người dùng hoặc khách hàng.
- Phát hiện từ đối soát dữ liệu, audit hoặc security monitoring.

Khi nhận qua chat hoặc điện thoại, người tiếp nhận cần tạo incident record và ghi lại thời điểm, người báo và nội dung đã xác minh.

### 5.2. Mẫu incident record

| Trường | Nội dung cần ghi |
|---|---|
| Incident ID | Mã duy nhất |
| Detected at | Thời điểm phát hiện, kèm timezone |
| Reported by | Người/hệ thống báo |
| Service/asset | Dataset, report, dashboard, API hoặc workspace |
| Environment | Production, staging hoặc môi trường khác |
| Symptom | Triệu chứng quan sát được |
| Business impact | Quyết định/KPI/quy trình bị ảnh hưởng |
| Scope | Người dùng, tenant, Region, kỳ dữ liệu |
| Data status | Correct, stale, incomplete, incorrect hoặc unknown |
| Severity/priority | Mức hiện tại và lý do |
| Workaround | Phương án tạm thời đã xác minh |
| Owner/assignee | Người điều phối và người xử lý |
| Timeline | Các mốc phát hiện, phản hồi, cập nhật, khôi phục |
| Evidence | Log, query ID, screenshot đã loại bỏ thông tin nhạy cảm |
| Resolution | Nguyên nhân, hành động và kết quả |
| Validation | Người xác nhận số liệu/dịch vụ đã đúng |
| Closed at | Thời điểm đóng |

### 5.3. Mô tả triệu chứng theo bằng chứng

Mô tả tốt: “Sales dashboard của Region South hiển thị dữ liệu đến 08:00 ngày 14/06; source manifest có file ngày 15/06 nhưng pipeline run R123 bị fail ở bước load. Dashboard vẫn mở và không có thông báo stale.”

Mô tả chưa đủ: “Dashboard sai, sửa gấp.”

Không yêu cầu người dùng tự chẩn đoán nguyên nhân. Họ chỉ cần cung cấp điều quan sát được, thời điểm và quyết định bị ảnh hưởng.

## 6. Quy trình triage ban đầu

Triage là bước xác định phạm vi, mức ảnh hưởng, người cần tham gia và hành động an toàn đầu tiên.

### 6.1. Trình tự triage

1. Xác nhận incident đã được ghi nhận và cấp Incident ID.
2. Xác định report/dataset/KPI và môi trường liên quan.
3. Kiểm tra thời điểm dữ liệu, trạng thái refresh và nguồn upstream.
4. Đối chiếu với nguồn kiểm soát hoặc báo cáo độc lập nếu có.
5. Xác định người dùng, tenant, Region và quyết định bị ảnh hưởng.
6. Kiểm tra khả năng lộ dữ liệu hoặc quyền truy cập sai.
7. Đánh giá severity, urgency và priority.
8. Chọn hành động containment để ngăn tác động lan rộng.
9. Chỉ định incident owner và nhóm xử lý.
10. Gửi thông báo ban đầu cho nhóm bị ảnh hưởng.

### 6.2. Phân biệt dữ liệu sai và dữ liệu cũ

- **Stale:** dữ liệu hợp lệ tại một thời điểm trước đó nhưng chưa được cập nhật theo SLA.
- **Incomplete:** thiếu một phần nguồn, partition hoặc bản ghi bắt buộc.
- **Incorrect:** giá trị hoặc logic không đúng định nghĩa.
- **Unavailable:** không thể truy cập hoặc truy vấn dữ liệu.
- **Unknown/unverified:** chưa có đủ bằng chứng để xác nhận đúng hay sai.

Không thay nhãn stale bằng “updated” chỉ vì cache hoặc dashboard vừa tải lại.

### 6.3. Containment trước khi tìm root cause

Mục tiêu ban đầu là ngăn người dùng tiếp tục ra quyết định từ thông tin không đáng tin cậy.

Có thể:

- Gắn cảnh báo “Dữ liệu đang được xác minh” hoặc “Dữ liệu cũ đến thời điểm…”.
- Tạm dừng subscription hoặc scheduled export có thể phát tán số liệu sai.
- Tạm ẩn hoặc khóa report có nguy cơ gây quyết định sai.
- Tạm thu hồi quyền nếu nghi ngờ truy cập vượt phạm vi.
- Dừng pipeline hoặc job đang ghi dữ liệu lỗi.
- Chuyển sang nguồn dự phòng đã được xác minh và được owner chấp thuận.

Không xóa dữ liệu, sửa số liệu production thủ công hoặc chạy lại toàn bộ pipeline khi chưa hiểu tác động và chưa bảo toàn bằng chứng cần thiết.

## 7. Đánh giá ảnh hưởng đến quyết định kinh doanh

Tác động cần mô tả bằng ngôn ngữ nghiệp vụ, không chỉ thuật ngữ kỹ thuật.

### 7.1. Bản đồ quyết định

| Quyết định | Thông tin BI phụ thuộc | Hậu quả khi sai/trễ |
|---|---|---|
| Phân bổ hàng tồn | Sales velocity, stock cover, forecast | Thiếu hàng hoặc tồn kho dư |
| Điều chỉnh giá/khuyến mãi | Margin, conversion, price performance | Giảm lợi nhuận hoặc sai chiến lược |
| Phê duyệt ngân sách | Actual vs budget, forecast | Phân bổ sai nguồn lực |
| Tính hoa hồng | Net Sales, eligible orders | Chi trả sai |
| Chốt kỳ tài chính | Revenue, cost, reconciliation | Báo cáo quản trị/tài chính không đáng tin |
| Điều hành theo ca | Orders, backlog, SLA | Chậm xử lý vận hành |
| Quản lý khách hàng | Retention, churn, customer value | Ưu tiên sai khách hàng |

### 7.2. Đánh giá quy mô

Không chỉ đếm số report. Ghi rõ:

- Bao nhiêu người dùng/nhóm/tenant bị ảnh hưởng.
- Bao nhiêu quyết định hoặc quy trình phụ thuộc.
- Kỳ dữ liệu nào bị ảnh hưởng.
- Số liệu đã được xem, tải xuống, gửi email hoặc dùng trong cuộc họp chưa.
- Có tác động tài chính, hợp đồng, pháp lý hoặc bảo mật không.
- Workaround có thể thực hiện trong thời gian còn lại trước deadline không.

### 7.3. Đánh giá mức tin cậy dữ liệu

Nếu KPI chưa được đối soát, không ghi rằng dữ liệu “gần đúng” chỉ vì chênh lệch nhỏ. Phải nêu nguồn đối chiếu, tolerance đã được owner phê duyệt và phạm vi chưa xác minh.

Nếu chỉ một Region bị thiếu, tổng công ty có thể vẫn bị ảnh hưởng vì báo cáo tổng đang không đầy đủ. Không mặc định phần còn lại đúng nếu pipeline hoặc model dùng chung có thể làm sai toàn bộ.

## 8. Phân loại sự cố theo tình huống

### 8.1. Availability incident

Triệu chứng: người dùng không mở được dashboard hoặc API.

Kiểm tra:

- Phạm vi lỗi là một user, một workspace hay toàn dịch vụ.
- Authentication/authorization và license/capacity.
- Gateway, connector, network, service health.
- Query timeout, resource exhaustion hoặc deployment gần nhất.
- Có report khác thay thế đã xác minh không.

Nếu report điều hành trọng yếu không thể truy cập trong cửa sổ quyết định, severity có thể cao dù dữ liệu bên dưới vẫn đúng.

### 8.2. Accuracy incident

Triệu chứng: KPI khác nguồn kiểm soát hoặc biến động bất thường.

Kiểm tra:

- Định nghĩa measure và filter context.
- Grain, join cardinality và duplicate.
- Currency conversion, timezone và date basis.
- Dữ liệu trả hàng, hủy đơn, late-arriving data.
- Thay đổi schema, pipeline hoặc semantic model gần đây.
- Tổng theo dimension và grand total.

Nếu số liệu sai đã được dùng để phê duyệt ngân sách, trả hoa hồng hoặc gửi báo cáo ra ngoài, đánh giá tác động theo quyết định đã xảy ra và yêu cầu corrective action.

### 8.3. Completeness incident

Triệu chứng: thiếu file, partition, ngày hoặc nhóm giao dịch.

Kiểm tra manifest, source watermark, batch status, row count, key coverage và nguồn bị trễ. Không chỉ kiểm tra tổng dòng; một tập dữ liệu có thể đủ số dòng nhưng thiếu một nhóm và thừa nhóm khác.

### 8.4. Freshness incident

Triệu chứng: báo cáo chưa phản ánh dữ liệu mới theo SLA.

Kiểm tra source_as_of, ingested_at, published_at, refresh history, cache và dependency. Xác định dữ liệu cũ có còn phù hợp cho quyết định hiện tại không. Nếu không, đánh dấu stale và thông báo thời điểm dữ liệu gần nhất đã xác minh.

### 8.5. Security/privacy incident

Triệu chứng: user xem được tenant/Region không thuộc quyền, report công khai ngoài ý muốn hoặc export chứa dữ liệu nhạy cảm.

Hành động:

1. Kích hoạt quy trình Security/Privacy incident.
2. Hạn chế hoặc thu hồi quyền/token có nguy cơ.
3. Bảo toàn audit log và bằng chứng.
4. Xác định phạm vi user, dữ liệu, thời gian và bản sao.
5. Không tự gửi dữ liệu nhạy cảm qua kênh không được phê duyệt.
6. Tuân thủ quy trình thông báo và xử lý sự cố của tổ chức.

Không hạ mức severity vì đã tạm ẩn dashboard nếu dữ liệu có thể đã được tải xuống hoặc chia sẻ.

## 9. Mô hình severity và ví dụ phân loại

### 9.1. Bảng quyết định minh họa

| Tình huống | Tác động | Severity tham khảo | Lý do |
|---|---|---|---|
| Dashboard điều hành toàn công ty không mở trước cuộc họp ngân sách | Rất cao, thời hạn gần | SEV-1/2 | Quyết định quan trọng không có nguồn thay thế |
| Net Sales bị tính trùng trên mọi Region | Rất cao, độ chính xác sai | SEV-1 | Có thể làm sai target và quyết định tài chính |
| Một Store không xem được báo cáo, có bản đối soát khác | Hạn chế, có workaround | SEV-3 | Phạm vi nhỏ và quyết định vẫn thực hiện được |
| Một chart có màu sai nhưng KPI đúng | Thấp | SEV-4 | Không thay đổi nội dung quyết định |
| User Tenant A xem được dữ liệu Tenant B | Critical về bảo mật | SEV-1 | Vi phạm phân quyền và có thể lộ dữ liệu |
| Subscription gửi chậm 20 phút nhưng dashboard đúng và còn kịp deadline | Thấp/trung bình | SEV-3/4 | Đánh giá theo cam kết và thời hạn thực tế |

Mức cụ thể cần đối chiếu policy nội bộ. Nếu có nghi ngờ an ninh hoặc quyền riêng tư, chuyển ngay Security để phân loại theo quy trình chuyên biệt.

### 9.2. Severity không dựa vào người báo

Không tự động ưu tiên cao hơn chỉ vì người báo là lãnh đạo, cũng không hạ mức vì người báo là nhân viên tuyến đầu. Dùng tác động và quyết định bị ảnh hưởng làm căn cứ. Vai trò người dùng có thể làm thay đổi phạm vi quyền hoặc trách nhiệm quyết định, nhưng không thay thế tiêu chí severity.

## 10. Ưu tiên xử lý, SLA và escalation

### 10.1. Ví dụ mục tiêu vận hành

Bảng dưới là mục tiêu minh họa để tổ chức xây SLA/OLA nội bộ; không phải cam kết chung của sản phẩm hoặc hợp đồng.

| Severity | Acknowledge mục tiêu | Cập nhật trạng thái | Mục tiêu workaround/khôi phục ban đầu |
|---|---:|---:|---:|
| SEV-1 | 15 phút | Mỗi 30 phút | 2 giờ |
| SEV-2 | 30 phút | Mỗi 60 phút | 4 giờ |
| SEV-3 | 4 giờ làm việc | Mỗi ngày làm việc | 2 ngày làm việc |
| SEV-4 | 1 ngày làm việc | Theo tiến độ | Theo backlog |

Tổ chức phải điều chỉnh theo giờ hỗ trợ, mức dịch vụ, timezone, capacity đội ngũ và cam kết khách hàng. Phân biệt thời gian acknowledge, thời gian có workaround, thời gian khôi phục và thời gian giải quyết triệt để.

### 10.2. Escalation theo loại sự cố

- **Data Engineering:** nguồn, ingestion, warehouse, pipeline, schema.
- **BI Engineering:** semantic model, measure, dashboard, filter, cache.
- **Platform/IT:** network, gateway, identity, capacity, service availability.
- **Security/Privacy:** truy cập trái phép, rò rỉ dữ liệu, token, RLS.
- **Business Owner/KPI Owner:** xác nhận định nghĩa, tolerance và tác động quyết định.
- **Vendor Support:** sự cố nền tảng bên ngoài khi đã thu thập đủ thông tin cần thiết.

### 10.3. Khi nào cần major incident coordination?

Cân nhắc kích hoạt major incident khi:

- Nhiều dịch vụ hoặc nhiều nhóm người dùng bị ảnh hưởng.
- Số liệu tài chính/KPI trọng yếu sai trên diện rộng.
- Có nguy cơ dữ liệu nhạy cảm bị truy cập trái phép.
- Không có workaround an toàn.
- Thời hạn quyết định hoặc nghĩa vụ báo cáo sắp đến.
- Cần phối hợp nhiều đội hoặc nhà cung cấp.

Major incident cần một incident commander điều phối, một technical lead điều tra và một communication lead cập nhật người dùng. Một người có thể kiêm nhiệm ở đội nhỏ, nhưng trách nhiệm phải rõ.

## 11. Quy trình xử lý sự cố từ phát hiện đến đóng

~~~text
DETECTED / REPORTED
        |
        v
   LOG INCIDENT
        |
        v
      TRIAGE
        |
        v
 CLASSIFY IMPACT / SEVERITY
        |
        v
 CONTAIN / COMMUNICATE
        |
        v
 INVESTIGATE / DIAGNOSE
        |
        v
 RESTORE SERVICE OR DATA
        |
        v
 VALIDATE BUSINESS RESULTS
        |
        v
 MONITOR / CLOSE
        |
        v
 POST-INCIDENT REVIEW
~~~

### 11.1. Detect và log

Ghi thời điểm phát hiện, nguồn báo, asset, triệu chứng và bằng chứng ban đầu. Không trì hoãn việc tạo record chỉ vì chưa biết root cause.

### 11.2. Triage và classify

Xác định business impact, scope, severity, priority và owner. Nếu chưa đủ dữ kiện, ghi mức tạm thời và thời điểm đánh giá lại.

### 11.3. Contain và communicate

Ngăn người dùng tiếp tục dùng số liệu không đáng tin. Cập nhật trạng thái, phạm vi, workaround và thời điểm cập nhật tiếp theo.

### 11.4. Investigate và diagnose

Dùng log, run history, query ID, lineage, deployment history và so sánh nguồn. Ghi giả thuyết và bằng chứng để tránh sửa thử trên production.

### 11.5. Restore

Khôi phục dịch vụ hoặc dữ liệu theo runbook. Có thể là sửa connector, chạy lại batch idempotent, chuyển model version, refresh extract hoặc thu hồi quyền.

### 11.6. Validate business results

Không đóng sự cố ngay khi job báo success. Business/KPI Owner hoặc người được ủy quyền cần xác nhận số liệu, freshness, filter, quyền và report consumer đã hoạt động đúng.

### 11.7. Close và review

Ghi nguyên nhân, phạm vi, thời gian, hành động, bằng chứng, residual risk và follow-up problem/change record. Sự cố nghiêm trọng hoặc tái diễn cần post-incident review.

## 12. Truyền thông trong thời gian xử lý

Thông báo tốt phải rõ, đúng mức chắc chắn và giúp người dùng biết nên làm gì.

### 12.1. Thông báo ban đầu

Nên có:

- Incident ID.
- Dịch vụ/report/KPI bị ảnh hưởng.
- Thời điểm bắt đầu hoặc thời điểm phát hiện.
- Phạm vi đã xác minh và phần chưa rõ.
- Tác động đến quyết định.
- Hành động tạm thời người dùng cần thực hiện.
- Kênh theo dõi và thời điểm cập nhật tiếp theo.

Không đưa phỏng đoán root cause thành kết luận. Không công bố thông tin nhạy cảm hoặc dữ liệu của người dùng khác.

### 12.2. Thông báo dữ liệu chưa đáng tin

Ví dụ:

“BI-2026-0412: Dashboard Sales khu vực South đang hiển thị dữ liệu đến 08:00 ngày 14/06. Batch ngày 15/06 chưa được xác nhận đầy đủ. Vui lòng chưa dùng KPI Sales South cho quyết định phân bổ hàng hôm nay. Các khu vực khác đang được kiểm tra; chúng tôi sẽ cập nhật trạng thái tiếp theo lúc 10:30.”

Thông báo cần phân biệt rõ dữ liệu đã xác minh và dữ liệu đang điều tra. Nếu không biết khu vực khác có bị ảnh hưởng hay không, đừng khẳng định chúng bình thường.

### 12.3. Tần suất cập nhật

Dùng tần suất phù hợp severity và mức thay đổi. Khi chưa có tiến triển, vẫn cập nhật rằng đang điều tra, nêu bước tiếp theo và thời điểm cập nhật tiếp. Không im lặng trong một major incident.

## 13. Khôi phục và xác nhận chất lượng thông tin

Khôi phục dịch vụ kỹ thuật không đồng nghĩa khôi phục khả năng ra quyết định. Cần xác nhận dữ liệu mới đáng tin cậy và có thể sử dụng.

### 13.1. Các kiểm tra sau khôi phục

- Pipeline đã hoàn tất đúng batch và source watermark.
- Không thiếu hoặc trùng khóa.
- Row count và control totals đạt tolerance.
- KPI khớp metric contract.
- Filter, date range và timezone đúng.
- Grand total và subtotal nhất quán.
- RLS và tenant isolation vẫn hoạt động.
- Dashboard, export, subscription và embedded report đọc đúng phiên bản.
- Timestamp freshness phản ánh đúng dữ liệu.
- Cache không giữ kết quả lỗi.

### 13.2. Khôi phục bằng bản dữ liệu trước

Nếu dùng last known good data:

- Gắn nhãn rõ dữ liệu đang dùng đến thời điểm nào.
- Xác nhận nó còn phù hợp với quyết định hiện tại.
- Không gọi là “đã cập nhật” nếu dữ liệu chưa mới.
- Nêu KPI hoặc phạm vi chưa có dữ liệu.
- Chỉ dùng khi Business Owner chấp thuận nếu quyết định có rủi ro đáng kể.

### 13.3. Corrective data action

Nếu số liệu sai đã được publish:

1. Xác định kỳ, report và người nhận bị ảnh hưởng.
2. Ngăn tiếp tục phân phối bản sai.
3. Tính lại hoặc sửa dữ liệu theo quy trình có kiểm soát.
4. Đối soát với nguồn và owner.
5. Phát hành bản sửa có version/time rõ.
6. Thông báo người đã nhận hoặc sử dụng bản cũ.
7. Đánh giá các quyết định đã thực hiện dựa trên số liệu sai.

Không âm thầm ghi đè số liệu cũ nếu nó đã được sử dụng trong quyết định hoặc báo cáo chính thức.

## 14. Quản lý nguyên nhân gốc và sự cố tái diễn

Incident management khôi phục dịch vụ; problem management giảm khả năng sự cố lặp lại.

### 14.1. Phân tích nguyên nhân

Có thể dùng 5 Whys, fishbone hoặc timeline analysis. Tách:

- Trigger: sự kiện làm sự cố xuất hiện.
- Root cause: điểm yếu hệ thống khiến sự cố có thể xảy ra.
- Contributing factors: yếu tố làm tác động rộng hơn.
- Detection gap: vì sao monitoring không phát hiện sớm.
- Recovery gap: vì sao khôi phục kéo dài.

Ví dụ: dashboard thiếu dữ liệu South không chỉ do file nguồn đến trễ. Root cause có thể là pipeline không kiểm tra manifest completeness trước publish; contributing factor là dashboard không hiển thị source_as_of; detection gap là alert chỉ kiểm tra job success.

### 14.2. Hành động khắc phục

Mỗi action cần owner, due date, priority, expected result và cách xác minh.

- **Corrective:** sửa lỗi hiện tại.
- **Preventive:** ngăn nguyên nhân tái diễn.
- **Detective:** cải thiện cảnh báo và phát hiện sớm.
- **Resilience:** tăng khả năng phục hồi hoặc cung cấp workaround.

Không kết thúc post-incident review bằng “nhắc mọi người cẩn thận”. Cần thay đổi kiểm soát, tự động hóa hoặc quy trình có thể kiểm chứng.

## 15. Theo dõi vận hành và chỉ số incident management

| Chỉ số | Cách hiểu | Mục đích |
|---|---|---|
| Incident volume | Số incident theo kỳ và nhóm | Nhận diện xu hướng |
| MTTA | Mean Time to Acknowledge | Đo thời gian xác nhận tiếp nhận |
| MTTD | Mean Time to Detect | Đo khả năng phát hiện |
| MTTR | Mean Time to Restore/Resolve theo định nghĩa nội bộ | Đo thời gian phục hồi |
| Reopen rate | Tỷ lệ incident mở lại | Đánh giá chất lượng khôi phục |
| Recurrence rate | Tỷ lệ sự cố lặp lại cùng nguyên nhân | Đánh giá hiệu quả phòng ngừa |
| SLA attainment | Tỷ lệ đạt mục tiêu phản hồi/khôi phục | Theo dõi cam kết |
| Data incident rate | Sự cố accuracy/completeness/freshness | Đánh giá độ tin cậy thông tin |
| Business impact duration | Thời gian quyết định bị ảnh hưởng | Gắn vận hành với kết quả nghiệp vụ |
| False alert rate | Tỷ lệ cảnh báo không cần xử lý | Cải thiện monitoring |

MTTR có nhiều cách định nghĩa: restore service, resolve incident hoặc đóng ticket. Tổ chức phải chọn một định nghĩa và ghi rõ để so sánh nhất quán.

Không tối ưu MTTR bằng cách đóng ticket sớm khi dữ liệu chưa được xác minh. Chất lượng khôi phục và mức độ tác động còn lại quan trọng hơn chỉ số thời gian đơn lẻ.

## 16. Áp dụng theo nền tảng BI

Tên menu và log cụ thể thay đổi theo phiên bản, license, connector và kiến trúc. Các mục dưới đây là điểm kiểm tra vận hành.

### 16.1. Power BI

- Kiểm tra refresh history, semantic model status và gateway.
- Dùng Performance Analyzer hoặc query diagnostics khi report chậm.
- Kiểm tra workspace/app audience, RLS và tenant access.
- Xác định report/model nào dùng chung semantic model bị lỗi.
- Kiểm tra incremental refresh partition, capacity và refresh schedule.
- Khi có số liệu sai, xác định bản export/subscription đã gửi chưa.
- Sau khôi phục, kiểm tra model refresh, visual, RLS và timestamp.

### 16.2. Tableau

- Kiểm tra job/extract refresh history và trạng thái Tableau Server/Cloud.
- Dùng Performance Recording khi dashboard chậm.
- Kiểm tra published data source, workbook dependency và user filter.
- Xác định subscription hoặc export đã phát hành trong thời gian lỗi.
- Sau khôi phục, refresh extract và kiểm tra view, filter, permission.

### 16.3. Looker

- Kiểm tra query history/System Activity nếu có quyền.
- Kiểm tra LookML deployment, Explore, PDT và aggregate table.
- Xác định datagroup/cache và scheduled delivery.
- Kiểm tra access filters, user attributes và model permissions.
- Sau khi sửa, rebuild PDT cần thiết, xác minh query và dashboard.

### 16.4. Looker Studio

- Kiểm tra connector, data freshness, Extract Data và blend.
- Xác định report dùng chung data source nào.
- Kiểm tra owner/viewer credentials và quyền truy cập nguồn.
- Xác định subscription, file export hoặc report chia sẻ bị ảnh hưởng.
- Sau khôi phục, xác nhận nguồn, cache và timestamp.

### 16.5. Excel và Power Query

- Kiểm tra Refresh All, query status, connection và credential.
- Xác định workbook mẫu hay bản người dùng tự tạo.
- Kiểm tra Data Model, PivotTable, formula và named range.
- Kiểm tra file chia sẻ có bị ghi đè hoặc người dùng giữ bản cũ.
- Sau khôi phục, xác nhận refresh, tổng kiểm soát và phiên bản file.

## 17. Ví dụ thực hành: Sales Dashboard thiếu dữ liệu một Region

Doanh nghiệp dùng Sales Dashboard để quyết định phân bổ hàng cho ngày tiếp theo. Dashboard có doanh thu, số đơn và tồn kho theo Region. Lịch refresh hàng ngày phải hoàn tất trước cuộc họp vận hành lúc 09:00.

### 17.1. Dữ kiện ban đầu

- Thời điểm phát hiện: 08:20 ngày 15/06.
- Dashboard vẫn mở và hiển thị dữ liệu.
- Sales North và Central đã cập nhật đến ngày 15/06.
- Sales South chỉ đến ngày 14/06.
- Manifest nguồn dự kiến có ba file Region; batch hiện chỉ ghi nhận hai file.
- Job refresh có trạng thái failed ở bước kiểm tra file South.
- Người dùng điều hành cần quyết định phân bổ hàng trước 09:00.
- Chưa có bằng chứng cho thấy dữ liệu North/Central sai; phạm vi South chưa đầy đủ.
- Có báo cáo nguồn dự phòng nhưng chưa được đối soát cho kỳ hiện tại.

### 17.2. Yêu cầu thực hành

1. Tạo incident record với thời điểm, report, nguồn, triệu chứng và bằng chứng.
2. Phân biệt trạng thái dữ liệu South là stale hay incomplete.
3. Xác định quyết định kinh doanh bị ảnh hưởng và thời hạn.
4. Đánh giá phạm vi người dùng, Region và KPI.
5. Chọn severity tạm thời và nêu căn cứ.
6. Xác định nhóm cần escalation.
7. Đề xuất containment để người dùng không hiểu nhầm dashboard là đầy đủ.
8. Xác định nguồn dự phòng có thể dùng hay cần đối soát trước.
9. Viết thông báo ban đầu cho Operations.
10. Nêu các kiểm tra cần đạt trước khi khôi phục và đóng incident.

### 17.3. Kết quả tự đối chiếu

Một phương án hợp lý:

- Tạo record và đánh dấu dữ liệu South là incomplete; dashboard không được coi là đầy đủ.
- Severity ban đầu có thể là SEV-2 vì quyết định phân bổ hàng sắp diễn ra và một Region bị thiếu; Incident Owner đánh giá lại khi biết thêm scope hoặc workaround.
- Escalate Data Engineering để kiểm tra manifest, file nguồn và batch; BI Engineering xác nhận dashboard và freshness label; Operations/Business Owner xác nhận tác động và phương án quyết định.
- Gắn cảnh báo South chưa cập nhật đến ngày 15/06 và khuyến nghị chưa dùng số liệu South cho quyết định phân bổ.
- Không khẳng định North/Central hoàn toàn đúng trước khi kiểm tra dependency dùng chung.
- Chỉ dùng báo cáo dự phòng nếu nguồn, kỳ, định nghĩa KPI và tổng kiểm soát đã được xác minh.
- Sau khi file South được nhận, chạy lại batch an toàn, kiểm tra row count/key/control total và publish.
- Xác nhận cả ba Region cùng đạt mốc dữ liệu, timestamp đúng và dashboard hiển thị đầy đủ trước khi đóng.

Mục tiêu không phải chỉ làm cho job chuyển sang Success; phải phục hồi được thông tin mà Operations có thể dùng cho quyết định.

## 18. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Người dùng báo dashboard lỗi | Tạo Incident ID và ghi thời điểm |
| **AC-02** | Alert pipeline phát sinh | Tạo hoặc liên kết incident tự động |
| **AC-03** | Mô tả incident thiếu thông tin | Có bước bổ sung scope/evidence |
| **AC-04** | Dashboard mở nhưng dữ liệu cũ | Phân loại stale, không đánh dấu healthy |
| **AC-05** | Thiếu một source partition | Phân loại incomplete |
| **AC-06** | KPI khác nguồn kiểm soát | Mở accuracy investigation |
| **AC-07** | Report không truy cập được | Xác định phạm vi user/service |
| **AC-08** | Nghi ngờ user xem sai tenant | Escalate Security và containment |
| **AC-09** | Phân loại severity | Có impact, urgency và rationale |
| **AC-10** | Severity thay đổi | Lưu thời điểm, người và lý do |
| **AC-11** | Incident có workaround | Workaround được owner xác nhận |
| **AC-12** | Không có workaround an toàn | Escalate theo severity |
| **AC-13** | Report sai đã được gửi | Xác định người nhận và corrective communication |
| **AC-14** | Job đang ghi dữ liệu lỗi | Có containment/dừng job phù hợp |
| **AC-15** | Triage hoàn tất | Có incident owner và resolver group |
| **AC-16** | SEV-1/major incident | Có incident commander và nhịp cập nhật |
| **AC-17** | Người dùng cần thông báo | Nội dung nêu scope, trạng thái và hành động |
| **AC-18** | Khôi phục pipeline | Batch, watermark và validation đạt |
| **AC-19** | Khôi phục semantic model | KPI, filter và total đúng |
| **AC-20** | Khôi phục quyền | RLS/tenant isolation đạt |
| **AC-21** | Cache còn dữ liệu lỗi | Invalidate/refresh theo runbook |
| **AC-22** | Subscription/export bị ảnh hưởng | Xác định bản đã gửi và xử lý |
| **AC-23** | Dùng nguồn dự phòng | Định nghĩa, kỳ và tổng kiểm soát đã xác minh |
| **AC-24** | Business validation | Owner xác nhận có thể dùng cho quyết định |
| **AC-25** | Đóng incident | Có resolution, evidence và thời điểm |
| **AC-26** | Sự cố nghiêm trọng | Có post-incident review |
| **AC-27** | Sự cố tái diễn | Tạo problem record và preventive action |
| **AC-28** | Theo dõi MTTA/MTTR | Định nghĩa metric nhất quán |
| **AC-29** | SLA breach | Escalation và thông báo theo policy |
| **AC-30** | Incident hoàn tất | Có timeline, impact, root cause/status và owner follow-up |

Mỗi test lưu Incident ID, asset, môi trường, severity, thời điểm, người thực hiện, expected result, actual result, evidence và PASS/FAIL. Không đưa token, password hoặc dữ liệu cá nhân không cần thiết vào bằng chứng.

## 19. Checklist trước khi đóng sự cố và ghi nhớ

### 19.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Incident record** | Có ID, thời điểm, reporter, asset và triệu chứng |
| **Business impact** | Xác định KPI, quyết định, người dùng và thời hạn |
| **Data status** | Phân biệt correct, stale, incomplete, incorrect hoặc unknown |
| **Severity** | Có căn cứ và người chịu trách nhiệm |
| **Priority/SLA** | Có mục tiêu phản hồi và escalation |
| **Containment** | Đã ngăn tác động tiếp diễn |
| **Communication** | Người dùng biết phạm vi và hành động cần làm |
| **Investigation** | Có log, lineage, run history và bằng chứng |
| **Resolution** | Có hành động sửa/khôi phục được ghi nhận |
| **Validation** | KPI, freshness, filter, RLS và consumer đạt |
| **Distribution** | Đã rà soát subscription/export/bản gửi sai |
| **Closure** | Có owner xác nhận và thời điểm đóng |
| **Problem follow-up** | Sự cố tái diễn có root cause/action |
| **Metrics** | MTTA, MTTD, MTTR và business impact duration được ghi |
| **Evidence** | Bằng chứng không chứa secret/PII thừa |

### 19.2. Ghi nhớ

Sự cố BI cần được phân loại theo ảnh hưởng đến thông tin và quyết định kinh doanh, không chỉ theo trạng thái kỹ thuật. Dashboard vẫn mở có thể đang hiển thị dữ liệu cũ, thiếu hoặc sai. Severity phản ánh mức nghiêm trọng; priority xác định thứ tự xử lý; SLA quy định cam kết phản hồi và khôi phục.

Quy trình tốt gồm tiếp nhận, ghi record, triage, phân loại tác động, containment, điều tra, khôi phục, xác nhận nghiệp vụ, truyền thông và post-incident review. Khi nghi ngờ dữ liệu sai hoặc lộ quyền, phải ngăn tác động tiếp diễn và escalation đúng nhóm. Không đóng incident chỉ vì job đã chạy thành công; cần xác minh KPI, freshness, quyền và báo cáo downstream.

**Chỉ đóng sự cố khi dịch vụ đã được khôi phục, dữ liệu liên quan đã được xác minh, người dùng hiểu trạng thái và các hành động theo dõi còn lại có owner cùng thời hạn.**