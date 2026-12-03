# Metric definition

## Mở đầu: một con số chỉ hữu ích khi mọi người hiểu giống nhau

Một tổ chức báo cáo rằng “95% kiểm soát trọng yếu đang hiệu lực”. Ban điều hành xem đây là tín hiệu tích cực, nhưng khi hỏi sâu hơn, các đơn vị giải thích khác nhau: nơi tính theo số kiểm soát đã được thực hiện, nơi tính theo số kiểm soát có bằng chứng, nơi chỉ tính những kiểm soát không có finding. Một số kiểm soát tự động được tính mỗi ngày, trong khi kiểm soát thủ công chỉ được kiểm tra theo quý. Cùng một nhãn chỉ số nhưng phạm vi, cách tính và thời điểm cập nhật không thống nhất. Con số 95% vì vậy không đủ tin cậy để cho biết tổ chức đang được bảo vệ đến mức nào.

**Metric definition (định nghĩa chỉ số)** là việc mô tả chính xác một chỉ số đo lường: chỉ số dùng để trả lời câu hỏi nào, đo đối tượng gì, được tính bằng dữ liệu nào, theo công thức và phạm vi nào, cập nhật khi nào, ai chịu trách nhiệm, ngưỡng nào cần hành động và giới hạn diễn giải ra sao. Một metric tốt cho phép những người khác nhau tính lại hoặc kiểm tra kết quả theo cùng một quy tắc.

Trong module **SECURITY_GOVERNANCE_RISK**, metric definition là nền tảng để đo lường và báo cáo rủi ro, kiểm soát, tuân thủ, quyền riêng tư và khả năng chống chịu. Chỉ số cần giúp người quản lý nhận biết thay đổi về mức phơi nhiễm, xác định kiểm soát có vận hành không, ưu tiên nguồn lực và theo dõi hành động. Định nghĩa rõ cũng giúp liên kết dashboard với risk register, control register, audit finding và quyết định chấp nhận rủi ro.

Một metric không tự nói lên toàn bộ tình trạng quản trị. Số lượng sự cố tăng có thể phản ánh rủi ro tăng, nhưng cũng có thể do khả năng phát hiện và văn hóa báo cáo được cải thiện. Tỷ lệ hoàn thành đào tạo cao không chứng minh nhân viên biết áp dụng. Vì vậy, định nghĩa chỉ số phải nêu mục đích sử dụng, cách tính, bối cảnh, giới hạn và hành động dự kiến.

## 1. Metric là gì?

Metric là một phép đo được xác định để định lượng một thuộc tính, hoạt động, trạng thái hoặc kết quả. Trong quản trị rủi ro, metric có thể đo mức phơi nhiễm, tần suất sự kiện, mức độ tác động, hiệu lực kiểm soát, thời gian xử lý, mức tuân thủ hoặc tiến độ khắc phục.

Ví dụ:

- Số tài khoản đặc quyền chưa được rà soát đúng hạn.
- Tỷ lệ lỗ hổng nghiêm trọng được xử lý trong SLA.
- Thời gian trung vị từ lúc phát hiện đến khi cô lập sự cố.
- Tỷ lệ nhà cung cấp trọng yếu có đánh giá còn hiệu lực.
- Số rủi ro vượt khẩu vị chưa có quyết định xử lý.
- Tỷ lệ hoạt động xử lý dữ liệu cá nhân có mục đích và owner được ghi nhận.
- Tỷ lệ bản sao lưu được khôi phục thử thành công.
- Số hành động audit quá hạn và mức độ rủi ro liên quan.

Metric cần có đơn vị đo, phạm vi, thời điểm và phương pháp. “Nhiều lỗ hổng” không phải định nghĩa đủ rõ. “Số lỗ hổng Critical đang mở trên tài sản Internet-facing tại thời điểm cuối ngày, theo nguồn quét đã xác định” là mô tả có thể thực hiện và kiểm tra.

### 1.1. Phân biệt metric, measure, indicator và target

Các thuật ngữ có thể được dùng khác nhau giữa tổ chức. Một cách phân biệt thực hành:

| Thuật ngữ | Ý nghĩa sử dụng | Ví dụ |
| --- | --- | --- |
| Measure | Giá trị đo được của một thuộc tính | 18 lỗ hổng Critical |
| Metric | Phép đo có định nghĩa, quy tắc và phạm vi | Số lỗ hổng Critical đang mở trên tài sản trọng yếu |
| Indicator | Chỉ số được dùng để báo hiệu trạng thái hoặc xu hướng | KRI về lỗ hổng nghiêm trọng quá hạn |
| KPI | Chỉ số đánh giá hiệu suất so với mục tiêu | Tỷ lệ bản vá hoàn tất đúng SLA |
| KRI | Chỉ số báo hiệu mức độ hoặc xu hướng rủi ro | Số tài sản trọng yếu có lỗ hổng Critical quá hạn |
| KCI | Chỉ số theo dõi hoạt động hoặc hiệu lực kiểm soát | Tỷ lệ rà soát quyền đặc quyền hoàn tất đúng hạn |
| Target | Mức kết quả mong muốn | Ít nhất 98% bản vá Critical hoàn tất trong SLA |
| Threshold | Ngưỡng cần cảnh báo hoặc hành động | Trên 5 tài sản trọng yếu có lỗ hổng Critical quá hạn |

Một metric có thể được dùng làm KPI, KRI hoặc KCI tùy mục đích. Điều quan trọng là phải xác định nó được dùng để đánh giá điều gì và người nhận cần làm gì khi giá trị thay đổi.

### 1.2. Metric khác với báo cáo

Báo cáo là cách trình bày thông tin; metric là phép đo có định nghĩa. Một báo cáo có thể chứa nhiều metric, diễn giải, xu hướng, finding và quyết định. Một biểu đồ đẹp không làm cho metric trở nên đáng tin cậy nếu công thức hoặc nguồn dữ liệu không rõ.

### 1.3. Metric khác với mục tiêu

Metric cho biết điều gì đang được đo; target mô tả kết quả mong muốn. Ví dụ, “thời gian xử lý finding” là metric; “90% finding mức High được xử lý trong 30 ngày” là target gắn với metric. Không nên đưa target vào tên metric vì target có thể thay đổi trong khi phép đo vẫn giữ nguyên.

## 2. Vì sao cần định nghĩa metric rõ ràng?

**Tạo cách hiểu thống nhất.** Các đơn vị sử dụng cùng phạm vi, công thức và quy tắc phân loại, nhờ đó kết quả có thể so sánh.

**Hỗ trợ quyết định.** Người quản lý biết chỉ số phản ánh vấn đề gì, có thể hành động nào và khi nào cần chuyển cấp.

**Tăng khả năng kiểm chứng.** Người khác có thể truy xuất nguồn, tính lại, kiểm tra mẫu và xác nhận kết quả.

**Theo dõi xu hướng.** Định nghĩa ổn định giúp so sánh theo thời gian và nhận biết thay đổi thực chất.

**Phân bổ nguồn lực.** Chỉ số cho thấy nơi có rủi ro cao, kiểm soát yếu hoặc hành động chậm để ưu tiên đầu tư.

**Giảm tranh luận về số liệu.** Các đơn vị không phải mất thời gian thống nhất lại cách đếm mỗi kỳ báo cáo.

**Hỗ trợ kiểm toán và trách nhiệm giải trình.** Metric có owner, nguồn và bằng chứng giúp giải thích cách tổ chức theo dõi rủi ro.

**Hạn chế hành vi tối ưu sai.** Khi phạm vi và giới hạn được mô tả, người dùng ít có khả năng diễn giải một chỉ số thuận lợi vượt quá ý nghĩa thực tế của nó.

Nếu không có định nghĩa, cùng một metric có thể được tính theo số lượng tài sản, số lượng lỗ hổng, số ticket hoặc số hệ thống. Các kết quả không thể so sánh, và quyết định dựa trên chúng có thể sai.

## 3. Chọn câu hỏi quản trị trước khi chọn metric

Metric nên bắt đầu từ câu hỏi mà người dùng cần trả lời. Không nên bắt đầu bằng việc lấy dữ liệu sẵn có rồi cố gắng tạo ra một chỉ số có vẻ hữu ích.

### 3.1. Câu hỏi về mức phơi nhiễm

- Những rủi ro nào đang vượt khẩu vị?
- Tài sản trọng yếu nào đang có lỗ hổng nghiêm trọng?
- Dữ liệu nhạy cảm đang được chia sẻ với bao nhiêu bên?
- Nhà cung cấp nào có rủi ro cao hoặc đánh giá đã quá hạn?
- Rủi ro nào tăng nhanh trong kỳ?

### 3.2. Câu hỏi về kiểm soát

- Kiểm soát trọng yếu có được thực hiện đúng hạn không?
- Có bao nhiêu ngoại lệ đang còn hiệu lực?
- Kiểm soát nào thường xuyên thất bại?
- Bằng chứng vận hành có đầy đủ và đáng tin cậy không?
- Các quyền truy cập có được rà soát theo chu kỳ?

### 3.3. Câu hỏi về xử lý và khắc phục

- Finding nào quá hạn và có tác động lớn?
- Thời gian xử lý lỗ hổng có đáp ứng SLA không?
- Hành động khắc phục đã được xác minh hiệu lực chưa?
- Có vấn đề nào tái diễn sau khi đóng không?
- Đơn vị nào cần hỗ trợ hoặc quyết định?

### 3.4. Câu hỏi về khả năng chống chịu

- Dịch vụ trọng yếu có đạt RTO và RPO trong diễn tập không?
- Bao nhiêu kế hoạch phục hồi đã được kiểm thử?
- Nhà cung cấp trọng yếu có đáp ứng cam kết phục hồi không?
- Có phụ thuộc đơn lẻ chưa có phương án thay thế không?

### 3.5. Câu hỏi về tuân thủ và quyền riêng tư

- Hoạt động xử lý dữ liệu cá nhân nào chưa có owner hoặc mục đích rõ?
- Yêu cầu của cá nhân có được xử lý đúng hạn?
- Có dữ liệu nào lưu quá hạn?
- Các nghĩa vụ hợp đồng hoặc pháp lý trọng yếu có bằng chứng thực hiện không?

Một câu hỏi quản trị tốt thường dẫn đến một hoặc vài metric. Không nên dùng một metric duy nhất để trả lời những câu hỏi có bản chất khác nhau.

## 4. Phân loại metric trong governance-risk

Phân loại giúp người đọc hiểu chỉ số đang phản ánh hiệu suất, mức rủi ro hay hoạt động kiểm soát.

### 4.1. KPI — Key Performance Indicator

KPI đo kết quả hoặc hiệu suất so với mục tiêu. Trong governance-risk, KPI có thể theo dõi tốc độ xử lý, mức hoàn thành, chất lượng dịch vụ hoặc tiến độ chương trình.

Ví dụ:

- Tỷ lệ hành động khắc phục hoàn tất đúng hạn.
- Tỷ lệ yêu cầu truy cập được xử lý trong SLA.
- Tỷ lệ kế hoạch diễn tập hoàn thành theo lịch.
- Thời gian trung vị xử lý yêu cầu quyền của cá nhân.

KPI tốt phải gắn với kết quả cần đạt. Tỷ lệ hoàn thành một hoạt động không nhất thiết chứng minh rủi ro đã giảm.

### 4.2. KRI — Key Risk Indicator

KRI báo hiệu mức độ hoặc xu hướng phơi nhiễm rủi ro. KRI có thể là chỉ báo dẫn dắt để cảnh báo trước khi tổn thất xảy ra hoặc chỉ báo trễ phản ánh sự kiện đã xảy ra.

Ví dụ:

- Số tài sản trọng yếu có lỗ hổng Critical quá hạn.
- Số nhà cung cấp trọng yếu có đánh giá bảo mật quá hạn.
- Số tài khoản đặc quyền không có owner.
- Số sự cố nghiêm trọng lặp lại trong kỳ.
- Tỷ lệ dịch vụ trọng yếu có một điểm lỗi đơn.

KRI cần có ngưỡng và hành động. Nếu một KRI tăng nhưng không ai biết phải làm gì, giá trị quản trị của nó bị hạn chế.

### 4.3. KCI — Key Control Indicator

KCI theo dõi việc thực hiện hoặc hiệu lực của kiểm soát. Nó có thể đo phạm vi, tần suất, kết quả hoặc ngoại lệ.

Ví dụ:

- Tỷ lệ tài khoản đặc quyền được rà soát đúng hạn.
- Tỷ lệ bản sao lưu được kiểm tra khôi phục thành công.
- Tỷ lệ thay đổi trọng yếu có phê duyệt và kiểm thử.
- Tỷ lệ nguồn log trọng yếu gửi dữ liệu đầy đủ.

KCI không nên chỉ đo việc kiểm soát được thực hiện. Cần xem kiểm soát có đạt mục tiêu hay không.

### 4.4. Leading và lagging indicators

**Leading indicator** là chỉ báo sớm về điều kiện có thể dẫn đến rủi ro hoặc kết quả trong tương lai. Ví dụ: tỷ lệ tài khoản đặc quyền chưa được rà soát, số lỗ hổng quá hạn hoặc tỷ lệ nhân viên chưa hoàn thành đào tạo theo vai trò.

**Lagging indicator** phản ánh kết quả hoặc sự kiện đã xảy ra. Ví dụ: số vụ rò rỉ dữ liệu, số giờ gián đoạn, tổn thất đã ghi nhận hoặc số sự cố tái diễn.

Cần kết hợp cả hai. Leading indicator giúp hành động sớm nhưng có thể chỉ là tín hiệu gián tiếp; lagging indicator phản ánh hậu quả thực tế nhưng thường đến muộn.

### 4.5. Input, process, output và outcome metrics

| Nhóm | Đo lường | Ví dụ |
| --- | --- | --- |
| Input | Nguồn lực đầu vào | Ngân sách dành cho kiểm thử phục hồi |
| Process | Hoạt động thực hiện | Tỷ lệ rà soát quyền hoàn thành |
| Output | Sản phẩm trực tiếp | Số hệ thống được kiểm thử |
| Outcome | Kết quả hoặc tác động | Tỷ lệ dịch vụ trọng yếu phục hồi trong RTO |

Nếu chỉ đo input hoặc process, tổ chức có thể biết mình đã bỏ công sức nhưng chưa biết kết quả có cải thiện hay không. Outcome thường có ý nghĩa quản trị cao hơn nhưng cần kiểm soát nhiều yếu tố ảnh hưởng.

## 5. Các thuộc tính của một metric tốt

Một metric phù hợp cần đáp ứng các thuộc tính sau:

- **Relevant:** liên quan trực tiếp đến câu hỏi quản trị.
- **Defined:** có định nghĩa và phạm vi rõ.
- **Measurable:** có thể tính từ dữ liệu sẵn có hoặc có kế hoạch thu thập.
- **Reliable:** kết quả ổn định khi áp dụng cùng phương pháp.
- **Traceable:** có thể truy xuất nguồn và phép biến đổi.
- **Timely:** được cập nhật đủ nhanh cho quyết định.
- **Comparable:** có thể so sánh trong phạm vi và phương pháp nhất quán.
- **Actionable:** có người nhận, ngưỡng và hành động phù hợp.
- **Proportionate:** chi phí thu thập và báo cáo tương xứng giá trị.
- **Understandable:** người dùng hiểu ý nghĩa và giới hạn.

Không phải mọi metric đều cần hoàn hảo ở tất cả thuộc tính ngay từ đầu. Nếu dữ liệu chưa đủ, cần ghi rõ mức tin cậy và kế hoạch cải thiện thay vì trình bày chỉ số như một sự thật chính xác tuyệt đối.

## 6. Cấu trúc chuẩn của Metric Definition

Một metric dictionary hoặc metric register giúp lưu định nghĩa tập trung. Mỗi chỉ số nên có một mã định danh duy nhất và các trường metadata tối thiểu.

### 6.1. Trường định danh

- **Metric ID:** mã duy nhất, ổn định.
- **Metric name:** tên ngắn, không mơ hồ.
- **Definition:** mô tả chính xác chỉ số đo gì.
- **Purpose:** câu hỏi hoặc mục tiêu quản trị.
- **Category:** KPI, KRI, KCI hoặc loại khác.
- **Domain:** security, privacy, compliance, resilience, vendor risk hoặc domain phù hợp.
- **Owner:** người chịu trách nhiệm về định nghĩa và kết quả.
- **Data steward/custodian:** người duy trì dữ liệu hoặc nguồn.

### 6.2. Trường tính toán

- **Formula:** công thức tính.
- **Numerator:** tử số, nếu là tỷ lệ.
- **Denominator:** mẫu số, nếu là tỷ lệ.
- **Unit:** đơn vị như %, số lượng, giờ, ngày, tiền tệ.
- **Aggregation:** tổng, trung bình, trung vị, percentile, tỷ lệ hoặc giá trị tại thời điểm.
- **Rounding:** quy tắc làm tròn.
- **Inclusion/exclusion:** điều kiện đưa vào hoặc loại khỏi phép tính.
- **Deduplication:** cách xử lý bản ghi trùng.
- **Time basis:** thời điểm hoặc kỳ dữ liệu được tính.

### 6.3. Trường dữ liệu và cập nhật

- **Source system:** hệ thống nguồn.
- **Source field/query:** trường, báo cáo hoặc truy vấn dùng để lấy dữ liệu.
- **Collection method:** cách thu thập.
- **Refresh frequency:** tần suất cập nhật.
- **Data latency:** độ trễ dữ liệu dự kiến.
- **Data quality rule:** kiểm tra chất lượng.
- **Evidence reference:** vị trí bằng chứng hoặc truy vấn có thể tái lập.

### 6.4. Trường diễn giải và hành động

- **Baseline:** giá trị nền tại thời điểm hoặc kỳ xác định.
- **Target:** mục tiêu mong muốn.
- **Threshold:** ngưỡng cảnh báo hoặc hành động.
- **Directionality:** tốt lên khi tăng hay khi giảm.
- **Segmentation:** cách phân nhóm.
- **Escalation rule:** điều kiện chuyển cấp.
- **Action owner:** người nhận hành động khi vượt ngưỡng.
- **Limitations:** giới hạn và giả định.
- **Review date/version:** ngày rà soát và phiên bản định nghĩa.

### 6.5. Mẫu Metric Definition

| Trường | Ví dụ minh họa |
| --- | --- |
| Metric ID | KRI-VULN-001 |
| Metric name | Tài sản trọng yếu có lỗ hổng Critical quá hạn |
| Definition | Số tài sản trọng yếu đang có ít nhất một lỗ hổng Critical chưa được xử lý sau hạn SLA |
| Purpose | Nhận biết phơi nhiễm lỗ hổng nghiêm trọng cần chuyển cấp |
| Category | KRI |
| Owner | Vulnerability Management Owner |
| Formula | Đếm tài sản duy nhất thỏa điều kiện |
| Unit | Tài sản |
| Source | CMDB và vulnerability management platform |
| Frequency | Hằng ngày |
| Baseline | Giá trị tại ngày bắt đầu kỳ đo |
| Threshold | Trên 0 tài sản cần đánh giá và chuyển cấp theo chính sách |
| Directionality | Thấp hơn thường tốt hơn |
| Segmentation | Mức độ trọng yếu, môi trường, đơn vị |
| Limitation | Phụ thuộc độ bao phủ quét và độ chính xác của CMDB |

Đây là ví dụ về cấu trúc, không phải ngưỡng mặc định cho mọi tổ chức. Ngưỡng phải phù hợp risk appetite và yêu cầu nội bộ.

## 7. Định nghĩa công thức và quy tắc tính

Công thức là phần cốt lõi để các đơn vị tính cùng một metric theo cùng cách.

### 7.1. Đếm số lượng

Ví dụ: số finding High đang mở tại ngày chốt báo cáo.

Cần xác định:
- Finding nào thuộc phạm vi?
- Trạng thái nào được xem là đang mở?
- Finding bị tạm dừng hoặc chờ xác minh có được tính không?
- Một finding liên quan nhiều hệ thống được đếm một hay nhiều lần?
- Ngày chốt dữ liệu là thời điểm nào?

Công thức khái quát:

\[
\text{Open High Findings} =
\text{Count of unique findings where severity = High and status is open}
\]

### 7.2. Tỷ lệ phần trăm

Ví dụ: tỷ lệ kiểm soát được thực hiện đúng hạn.

\[
\text{On-time Control Execution Rate} =
\frac{\text{Số lần thực hiện đúng hạn}}{\text{Tổng số lần thực hiện đến hạn}}
\times 100\%
\]

Phải xác định:
- “Đúng hạn” được tính theo ngày nào?
- Lần thực hiện bị hủy hợp lệ có nằm trong mẫu số?
- Kiểm soát không áp dụng được xử lý thế nào?
- Một lần thực hiện có nhiều bằng chứng thì đếm một hay nhiều?
- Dữ liệu đến hạn nhưng chưa được cập nhật được tính ra sao?

Không nên tự động loại các trường hợp thất bại hoặc thiếu bằng chứng khỏi mẫu số, vì điều đó có thể làm tỷ lệ trông tốt hơn thực tế.

### 7.3. Thời gian xử lý

Ví dụ: thời gian xử lý finding.

\[
\text{Resolution Time} =
\text{Verified Closure Timestamp} -
\text{Finding Open Timestamp}
\]

Cần xác định:
- Đồng hồ bắt đầu từ lúc audit phát hành hay lúc đơn vị tiếp nhận?
- Kết thúc khi action owner báo hoàn tất hay khi hiệu lực được xác minh?
- Thời gian chờ bên thứ ba có được tính không?
- Dùng trung bình, trung vị hay percentile?
- Finding mở chưa đóng được xử lý trong thống kê thế nào?

Với phân phối có một số trường hợp kéo dài rất lâu, trung vị và percentile có thể mô tả tốt hơn giá trị trung bình.

### 7.4. Giá trị tại thời điểm và giá trị trong kỳ

Một số metric đo trạng thái tại một thời điểm, ví dụ số ngoại lệ còn hiệu lực cuối tháng. Một số metric đo hoạt động trong cả kỳ, ví dụ số sự cố phát sinh trong tháng. Không được trộn hai cách đo trong cùng một chuỗi thời gian mà không giải thích.

### 7.5. Trung bình, trung vị và percentile

- **Mean (trung bình):** tổng giá trị chia cho số quan sát; nhạy với giá trị cực lớn.
- **Median (trung vị):** giá trị ở giữa khi sắp xếp; ít bị ảnh hưởng bởi ngoại lệ.
- **Percentile:** ngưỡng mà một tỷ lệ quan sát nằm ở hoặc dưới giá trị đó; hữu ích khi theo dõi thời gian xử lý hoặc độ trễ.

Ví dụ, P95 của thời gian phản hồi cho biết 95% quan sát có thời gian không vượt quá giá trị P95 theo cách tính đã chọn. Cần nêu rõ cách xử lý quan sát thiếu và kỳ đo.

### 7.6. Tỷ lệ có trọng số

Khi các đơn vị có quy mô khác nhau, tỷ lệ tổng có thể cần tính bằng tổng tử số chia tổng mẫu số thay vì lấy trung bình đơn giản các tỷ lệ đơn vị.

Ví dụ:
- Đơn vị A hoàn thành 90/100 lượt rà soát = 90%.
- Đơn vị B hoàn thành 1/2 lượt rà soát = 50%.

Trung bình đơn giản là 70%, nhưng tỷ lệ gộp là 91/102, xấp xỉ 89,2%. Cả hai đều có thể trả lời câu hỏi khác nhau; định nghĩa phải nêu cách tổng hợp.

## 8. Xác định tử số, mẫu số và phạm vi

Sai lệch thường xuất phát từ mẫu số không nhất quán. Mẫu số phải phản ánh đúng tập đối tượng mà tổ chức muốn đo.

### 8.1. Định nghĩa tập đối tượng

Ví dụ với tỷ lệ tài sản được quét lỗ hổng:
- Tài sản nào được tính?
- Có bao gồm tài sản tạm ngừng, tài sản cloud động hoặc thiết bị OT không?
- Tài sản không thể quét có được loại không?
- Tài sản mới đưa vào sử dụng có thời gian ân hạn không?
- Danh mục tài sản được lấy tại thời điểm nào?

### 8.2. Xử lý trường hợp không áp dụng

Trường hợp N/A cần có tiêu chí và bằng chứng. Không nên loại đối tượng chỉ vì chưa có dữ liệu hoặc kiểm soát chưa được triển khai. “Không áp dụng”, “chưa biết” và “không đạt” là ba trạng thái khác nhau.

### 8.3. Xử lý dữ liệu thiếu

Nếu nguồn dữ liệu không đầy đủ:
- Ghi số lượng hoặc tỷ lệ bản ghi thiếu.
- Xác định ảnh hưởng đến tử số và mẫu số.
- Không tự coi bản ghi thiếu là đạt.
- Nêu mức độ tin cậy của kết quả.
- Giao owner và thời hạn cải thiện nguồn.

### 8.4. Quy tắc trùng lặp

Cần xác định đơn vị đếm là người dùng, tài khoản, tài sản, lỗ hổng, ticket, sự kiện hay lần thực hiện. Một tài sản có 10 lỗ hổng có thể được tính là một tài sản phơi nhiễm hoặc 10 lỗ hổng tùy câu hỏi. Tên metric phải phản ánh đơn vị đếm.

### 8.5. Phạm vi và ranh giới

Mỗi metric nên xác định rõ tổ chức, đơn vị, hệ thống, môi trường, địa điểm và thời gian được bao phủ. Nếu phạm vi thay đổi, cần ghi lại để tránh hiểu nhầm xu hướng.

## 9. Nguồn dữ liệu và truy xuất

Một metric đáng tin cậy cần có nguồn dữ liệu có thẩm quyền và cách truy xuất có thể lặp lại.

### 9.1. Các nguồn thường gặp

| Domain | Nguồn dữ liệu ví dụ |
| --- | --- |
| Asset management | CMDB, inventory cloud, danh mục thiết bị |
| Identity and access | IAM, PAM, directory service, access review workflow |
| Vulnerability | Scanner, ticket remediation, patch management |
| Security operations | SIEM, SOAR, incident management |
| Governance and audit | GRC platform, audit issue tracker, risk register |
| Privacy | Data inventory, request management, incident log |
| Vendor risk | Supplier register, due diligence, contract repository |
| Resilience | Monitoring, backup platform, DR test records |
| Training | LMS, competency assessment, phishing simulation |
| Change management | ITSM, deployment pipeline, change records |

### 9.2. Nguồn có thẩm quyền

Nếu nhiều hệ thống chứa cùng dữ liệu, cần xác định nguồn chính cho từng thuộc tính. Ví dụ, CMDB có thể là nguồn chuẩn về owner tài sản; scanner là nguồn phát hiện lỗ hổng; ticketing là nguồn trạng thái khắc phục. Metric có thể cần kết hợp các nguồn, nhưng phải nêu quy tắc nối dữ liệu và xử lý xung đột.

### 9.3. Data lineage của metric

Cần truy xuất:
1. Hệ thống nguồn.
2. Trường hoặc bảng được sử dụng.
3. Điều kiện lọc.
4. Phép nối và biến đổi.
5. Quy tắc loại trùng.
6. Công thức tính.
7. Kết quả được đưa vào báo cáo nào.

Sơ đồ đơn giản:

~~~text
CMDB inventory
   + Vulnerability scanner
   + Remediation tickets
          |
          v
Asset and vulnerability matching
          |
          v
Scope and SLA filtering
          |
          v
Unique affected asset count
          |
          v
KRI dashboard and escalation
~~~

### 9.4. Kiểm soát truy cập nguồn dữ liệu

Nguồn có thể chứa dữ liệu cá nhân, thông tin lỗ hổng hoặc chi tiết hệ thống. Quyền truy cập cần theo nhu cầu công việc. Truy vấn, trích xuất và dashboard cần được bảo vệ, ghi log và lưu theo chính sách.

### 9.5. Thay đổi nguồn dữ liệu

Khi hệ thống nguồn, schema, API hoặc quy tắc trạng thái thay đổi, metric owner cần đánh giá tác động. Nếu thay đổi làm chuỗi số liệu không còn so sánh được, cần ghi nhận điểm chuyển phiên bản và giải thích trong báo cáo.

## 10. Baseline, target, threshold và tolerance

Các khái niệm này liên quan nhưng không đồng nghĩa.

### 10.1. Baseline

Baseline là giá trị nền dùng để so sánh. Nó cần gắn với:
- Kỳ hoặc thời điểm xác định.
- Phạm vi dữ liệu.
- Công thức và nguồn.
- Điều kiện hoạt động lúc đo.
- Các giới hạn hoặc sự kiện bất thường.

Baseline có thể thay đổi khi phạm vi hoặc phương pháp thay đổi. Không nên so sánh trực tiếp hai baseline được tính theo cách khác nhau.

### 10.2. Target

Target là mức kết quả tổ chức muốn đạt trong một thời hạn. Ví dụ: 95% tài khoản đặc quyền được rà soát đúng hạn trong quý.

Target cần thực tế, có owner, có thời hạn và phù hợp với risk appetite. Target không nên được chọn chỉ vì dễ đạt hoặc vì một đơn vị khác đang dùng cùng con số.

### 10.3. Threshold

Threshold là ngưỡng kích hoạt cảnh báo, xem xét hoặc hành động. Ví dụ: bất kỳ tài khoản đặc quyền không có owner nào cũng cần được xử lý ngay theo quy trình.

Một metric có thể có nhiều ngưỡng:
- Ngưỡng cảnh báo sớm.
- Ngưỡng hành động của đơn vị.
- Ngưỡng chuyển cấp lên lãnh đạo.

### 10.4. Tolerance và appetite

Risk appetite mô tả mức và loại rủi ro tổ chức sẵn sàng chấp nhận. Tolerance cụ thể hóa giới hạn biến động hoặc mức sai lệch có thể chấp nhận trong một phạm vi. Threshold của metric là tín hiệu vận hành để nhận biết khi nào cần hành động. Ba khái niệm cần liên kết nhưng không thể dùng thay thế cho nhau.

### 10.5. Ví dụ thang ngưỡng

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Xanh | Trong ngưỡng mục tiêu | Theo dõi định kỳ |
| Vàng | Vượt ngưỡng cảnh báo sớm | Owner phân tích nguyên nhân và lập hành động |
| Cam | Vượt ngưỡng hành động | Quản lý đơn vị xem xét và bố trí nguồn lực |
| Đỏ | Vượt khẩu vị hoặc ngưỡng nghiêm trọng | Chuyển cấp theo thẩm quyền, xem xét biện pháp khẩn cấp |

Màu sắc chỉ là cách trình bày. Tổ chức cần định nghĩa điều kiện định lượng và hành động cho từng mức; không nên dùng màu mà không có quy tắc.

## 11. Tần suất đo và độ trễ dữ liệu

Tần suất cần phù hợp với tốc độ thay đổi của rủi ro và thời gian cần để ra quyết định.

### 11.1. Tần suất thường gặp

- Gần thời gian thực: cảnh báo truy cập bất thường hoặc trạng thái dịch vụ.
- Hằng ngày: lỗ hổng nghiêm trọng, nguồn log và sự cố.
- Hằng tuần: tiến độ xử lý finding và hành động trọng yếu.
- Hằng tháng: KRI, KCI, ngoại lệ và hiệu lực kiểm soát.
- Hằng quý: xu hướng rủi ro, nhà cung cấp và đào tạo theo vai trò.
- Hằng năm hoặc theo thay đổi: rà soát mục tiêu, định nghĩa và cấu trúc chỉ số.

Tần suất này chỉ là ví dụ. Một chỉ số chỉ được cập nhật hằng tháng có thể không phù hợp để quản lý rủi ro thay đổi theo giờ.

### 11.2. Data latency

Data latency là khoảng thời gian từ khi sự kiện xảy ra đến khi dữ liệu sẵn sàng cho phép đo. Một dashboard cập nhật mỗi giờ nhưng nguồn chỉ đồng bộ mỗi ngày không thể phản ánh trạng thái thời gian thực.

Cần nêu:
- Thời điểm dữ liệu được tạo.
- Thời điểm dữ liệu đến hệ thống báo cáo.
- Thời điểm metric được tính.
- Khoảng trễ chấp nhận được.
- Cách xử lý dữ liệu đến muộn hoặc điều chỉnh lại.

### 11.3. Kỳ đo và ngày chốt

Cần xác định kỳ là ngày lịch, tuần, tháng, quý hay rolling window. Với metric trạng thái, cần nêu snapshot time. Với metric sự kiện, cần nêu sự kiện được gán vào kỳ theo thời điểm nào.

### 11.4. So sánh theo thời gian

Nếu công thức, nguồn hoặc phạm vi thay đổi, cần đánh dấu phiên bản và giải thích. Có thể tính lại dữ liệu lịch sử nếu nguồn cho phép; nếu không, cần chỉ rõ chuỗi trước và sau thay đổi không hoàn toàn tương đương.

## 12. Phân khúc và tổng hợp metric

Một giá trị tổng có thể che khuất khu vực rủi ro cao. Phân khúc giúp xác định nơi cần hành động.

### 12.1. Chiều phân khúc phổ biến

- Mức độ quan trọng của tài sản.
- Mức độ nghiêm trọng của rủi ro.
- Đơn vị hoặc chủ sở hữu.
- Loại hệ thống và môi trường.
- Khu vực địa lý.
- Nhóm nhà cung cấp.
- Loại dữ liệu.
- Quy trình nghiệp vụ.
- Trạng thái hành động.
- Tuổi của finding hoặc lỗ hổng.

### 12.2. Tránh tổng hợp gây hiểu nhầm

Ví dụ, tỷ lệ tuân thủ bản vá toàn tổ chức có thể đạt 98%, nhưng nhóm máy chủ Internet-facing chỉ đạt 70%. Báo cáo tổng thể cần cho phép nhìn thấy phân khúc trọng yếu, nếu không người ra quyết định có thể bỏ qua rủi ro tập trung.

### 12.3. Tránh so sánh không công bằng

Các đơn vị khác nhau về quy mô, loại tài sản và mức độ phơi nhiễm. So sánh số lượng tuyệt đối có thể không công bằng. Có thể dùng tỷ lệ trên tổng tài sản, trên số tài khoản, trên số giao dịch hoặc trên thời gian hoạt động, nhưng mẫu số phải phù hợp và ổn định.

### 12.4. Giữ lại thông tin phân phối

Với thời gian xử lý hoặc mức độ tổn thất, chỉ báo cáo trung bình có thể che giấu nhóm trường hợp kéo dài. Nên xem xét trung vị, percentile, min/max hoặc phân bố theo mức độ khi phù hợp.

## 13. Metric về rủi ro, kiểm soát và tuân thủ

### 13.1. Risk metrics

Risk metric theo dõi mức phơi nhiễm, khả năng, tác động, xu hướng hoặc phần rủi ro còn lại. Ví dụ:
- Số rủi ro High/Very High đang mở.
- Giá trị rủi ro vượt khẩu vị.
- Tỷ lệ rủi ro trọng yếu chưa có treatment plan.
- Số rủi ro tái diễn trong kỳ.
- Tỷ lệ risk owner cập nhật đánh giá đúng hạn.

Khi đo số rủi ro theo mức, cần xác định thang đánh giá, ngày chốt, cách xử lý rủi ro trùng và tiêu chí thay đổi mức.

### 13.2. Control metrics

Control metric theo dõi hoạt động hoặc hiệu lực kiểm soát. Ví dụ:
- Tỷ lệ rà soát quyền hoàn thành đúng hạn.
- Tỷ lệ nguồn log trọng yếu hoạt động.
- Tỷ lệ bản sao lưu có kiểm thử khôi phục đạt.
- Tỷ lệ thay đổi trọng yếu có kiểm thử bảo mật.
- Số ngoại lệ kiểm soát quá hạn.

Cần phân biệt “kiểm soát đã thực hiện” với “kiểm soát đạt mục tiêu”. Một lần rà soát quyền có thể hoàn tất nhưng vẫn phát hiện nhiều quyền không phù hợp.

### 13.3. Compliance metrics

Compliance metric theo dõi mức đáp ứng nghĩa vụ, chính sách hoặc cam kết. Ví dụ:
- Tỷ lệ nghĩa vụ có owner và bằng chứng cập nhật.
- Số finding quá hạn theo mức độ.
- Tỷ lệ yêu cầu hợp đồng được đánh giá.
- Tỷ lệ hoạt động xử lý dữ liệu có hồ sơ phù hợp.

Không nên dùng một tỷ lệ tuân thủ chung để đại diện cho mọi nghĩa vụ. Cần xác định tập yêu cầu, mức trọng yếu và cách đánh giá từng yêu cầu.

### 13.4. Privacy metrics

Ví dụ:
- Tỷ lệ hoạt động xử lý dữ liệu cá nhân có inventory và owner.
- Số yêu cầu của cá nhân quá hạn.
- Số tập dữ liệu lưu quá hạn.
- Tỷ lệ nhà cung cấp xử lý dữ liệu đã được đánh giá.
- Số sự kiện privacy theo mức tác động.

Cần tránh thu thập thêm dữ liệu cá nhân chỉ để đo metric. Báo cáo nên dùng dữ liệu tổng hợp hoặc giảm định danh khi có thể.

### 13.5. Resilience metrics

Ví dụ:
- Tỷ lệ dịch vụ trọng yếu đạt RTO trong diễn tập.
- Tỷ lệ kiểm thử khôi phục đạt RPO.
- Số phụ thuộc trọng yếu chưa có phương án thay thế.
- Tỷ lệ kế hoạch BCP/DRP được rà soát đúng hạn.
- Thời gian phục hồi thực tế theo loại sự kiện.

Phải nêu rõ tiêu chí xác nhận dịch vụ đã phục hồi; trạng thái máy chủ hoạt động không nhất thiết đồng nghĩa quy trình nghiệp vụ đã sẵn sàng.

## 14. Chất lượng dữ liệu và độ tin cậy của metric

Metric chỉ đáng tin khi dữ liệu đầu vào đủ chính xác, đầy đủ, nhất quán và kịp thời.

### 14.1. Các chiều chất lượng

- **Accuracy:** dữ liệu phản ánh đúng đối tượng hoặc sự kiện.
- **Completeness:** đủ bản ghi và trường cần thiết.
- **Consistency:** thống nhất giữa nguồn và quy tắc.
- **Validity:** tuân thủ định dạng và miền giá trị.
- **Timeliness:** có sẵn đúng thời điểm.
- **Uniqueness:** tránh đếm trùng.
- **Traceability:** có thể truy xuất nguồn và phép biến đổi.

### 14.2. Data quality checks

Có thể thực hiện:
- Kiểm tra bản ghi thiếu trường bắt buộc.
- Kiểm tra khóa trùng.
- Đối chiếu tổng số giữa nguồn và báo cáo.
- Kiểm tra giá trị ngoài miền.
- Kiểm tra dữ liệu đến muộn.
- Kiểm tra thay đổi schema.
- So sánh mẫu với hồ sơ nguồn.

### 14.3. Mức độ tin cậy

Nếu nguồn không bao phủ toàn bộ tài sản hoặc log bị thiếu, metric cần được đánh dấu có giới hạn. Có thể ghi mức tin cậy hoặc data quality status cùng với giá trị. Không nên báo cáo một con số chính xác đến nhiều chữ số khi dữ liệu nguồn chỉ là ước lượng.

### 14.4. Điều chỉnh số liệu

Nếu dữ liệu lịch sử được sửa, cần lưu:
- Giá trị đã báo cáo.
- Giá trị điều chỉnh.
- Lý do.
- Thời điểm và người thực hiện.
- Kỳ bị ảnh hưởng.
- Ảnh hưởng đến quyết định trước đó nếu có.

Không nên âm thầm ghi đè số liệu đã phát hành.

## 15. Metric ownership và quản trị thay đổi

Một metric cần có người chịu trách nhiệm về định nghĩa, nguồn và cách diễn giải.

### 15.1. Metric Owner

Metric Owner:
- Phê duyệt định nghĩa và mục đích.
- Bảo đảm metric phù hợp với câu hỏi quản trị.
- Xác định target, threshold và hành động.
- Xem xét thay đổi công thức hoặc phạm vi.
- Giải thích kết quả và giới hạn.
- Theo dõi vấn đề chất lượng dữ liệu.
- Phê duyệt phiên bản định nghĩa.

### 15.2. Data Owner và Data Steward

Data Owner chịu trách nhiệm nghiệp vụ về dữ liệu nguồn. Data Steward hỗ trợ duy trì metadata và chất lượng. Data Custodian hoặc IT chịu trách nhiệm vận hành hệ thống, pipeline và quyền truy cập kỹ thuật. Metric Owner cần phối hợp với các vai trò này để bảo đảm nguồn dữ liệu đáng tin.

### 15.3. Người tính và người xác minh

Người vận hành báo cáo có thể tính metric theo định nghĩa. Với metric trọng yếu, nên có kiểm tra độc lập hoặc đối chiếu mẫu. Người tạo dữ liệu, người phê duyệt và người xác minh không nhất thiết phải là cùng một người.

### 15.4. Quy trình thay đổi metric

Thay đổi cần được quản lý khi:
- Định nghĩa hoặc công thức thay đổi.
- Nguồn dữ liệu hoặc schema thay đổi.
- Phạm vi hoặc mẫu số thay đổi.
- Tần suất hoặc độ trễ thay đổi.
- Target hoặc threshold thay đổi.
- Metric được dùng cho quyết định mới.
- Phát hiện lỗi tính toán hoặc dữ liệu.

Mỗi thay đổi cần có lý do, tác động, người phê duyệt, phiên bản và ngày hiệu lực. Nếu thay đổi làm chuỗi số liệu không so sánh được, báo cáo cần đánh dấu rõ.

## 16. Ngưỡng, cảnh báo và hành động

Một metric có ý nghĩa quản trị khi kết quả có thể dẫn đến hành động phù hợp.

### 16.1. Thiết kế ngưỡng

Ngưỡng có thể dựa trên:
- Risk appetite và tolerance.
- Nghĩa vụ pháp lý hoặc hợp đồng.
- Mục tiêu dịch vụ.
- Baseline và xu hướng.
- Khả năng phát hiện và xử lý.
- Mức độ trọng yếu của tài sản hoặc dữ liệu.

Ngưỡng không nên được đặt chỉ dựa trên giá trị lịch sử nếu trạng thái lịch sử vốn đã không chấp nhận được.

### 16.2. Cảnh báo sớm và cảnh báo nghiêm trọng

Một ngưỡng cảnh báo sớm có thể được đặt thấp hơn ngưỡng chuyển cấp để người owner có thời gian xử lý. Với rủi ro không thể chấp nhận, có thể cần hành động ngay khi phát sinh, không chờ vượt một tỷ lệ tổng hợp.

### 16.3. Gắn ngưỡng với hành động

Mỗi threshold nên xác định:
- Ai nhận cảnh báo?
- Trong bao lâu phải xác nhận?
- Ai phân tích nguyên nhân?
- Hành động tạm thời nào cần thực hiện?
- Khi nào chuyển cấp?
- Bằng chứng nào chứng minh đã xử lý?

### 16.4. Tránh cảnh báo quá nhiều

Nếu metric liên tục vượt ngưỡng nhưng không có hành động, người nhận có thể bỏ qua cảnh báo. Cần rà soát chất lượng ngưỡng, độ nhạy, tần suất, người nhận và khả năng xử lý. Không nên hạ ngưỡng chỉ để giảm số cảnh báo nếu rủi ro thực tế chưa thay đổi.

## 17. Thiết kế dashboard và báo cáo

Dashboard là giao diện giúp người dùng theo dõi metric; nó cần phản ánh nhu cầu của từng cấp quản lý.

### 17.1. Dashboard điều hành

Nên tập trung vào:
- Rủi ro vượt khẩu vị.
- Xu hướng KRI trọng yếu.
- Sự cố và tác động đáng kể.
- Finding hoặc hành động quá hạn.
- Quyết định cần lãnh đạo.
- Nguồn lực hoặc phụ thuộc đang cản trở.

### 17.2. Dashboard quản lý đơn vị

Có thể hiển thị:
- KRI/KCI của đơn vị.
- Tài sản và dữ liệu trọng yếu.
- Kiểm soát đến hạn hoặc thất bại.
- Hành động khắc phục.
- Ngoại lệ sắp hết hạn.
- Nhà cung cấp và dịch vụ phụ thuộc.
- Cảnh báo cần xác nhận.

### 17.3. Dashboard vận hành

Cần có chi tiết đủ để hành động:
- Bản ghi hoặc đối tượng bị ảnh hưởng.
- Thời điểm và nguồn.
- Mức độ và trạng thái.
- Owner và ticket liên quan.
- SLA và hạn xử lý.
- Lịch sử thay đổi.
- Liên kết đến bằng chứng.

### 17.4. Nguyên tắc trình bày

- Đặt câu hỏi quản trị và thông điệp chính lên trước.
- Hiển thị kỳ dữ liệu và thời điểm cập nhật.
- Dùng đơn vị và định dạng thống nhất.
- Phân biệt giá trị hiện tại, baseline, target và threshold.
- Cho phép phân khúc theo mức độ trọng yếu.
- Hiển thị dữ liệu thiếu hoặc độ tin cậy.
- Không dùng màu sắc thay cho định nghĩa.
- Cung cấp đường truy xuất đến chi tiết và bằng chứng.
- Tránh quá nhiều metric khiến người đọc không biết ưu tiên.

### 17.5. Báo cáo cần có diễn giải

Một báo cáo tốt không chỉ liệt kê số. Nó cần giải thích:
- Điều gì thay đổi?
- Vì sao thay đổi?
- Thay đổi có ý nghĩa gì đối với rủi ro?
- Có giới hạn dữ liệu nào?
- Hành động nào đang diễn ra?
- Quyết định nào cần được đưa ra?

## 18. Tránh gaming và hệ quả ngoài dự kiến

Khi metric gắn với thưởng, phạt hoặc đánh giá hiệu suất, người thực hiện có thể tối ưu con số thay vì cải thiện kết quả.

### 18.1. Các dạng gaming phổ biến

- Loại bản ghi khó xử lý khỏi mẫu số.
- Đổi phân loại severity để giảm số lượng High.
- Đóng ticket trước khi xác minh hiệu lực.
- Chia nhỏ finding để giảm tuổi tồn tại.
- Tính đào tạo đã hoàn thành nhưng không kiểm tra năng lực.
- Báo cáo tỷ lệ tổng đẹp trong khi nhóm trọng yếu yếu.
- Đổi nguồn dữ liệu hoặc công thức mà không ghi phiên bản.
- Chỉ đo kiểm soát có bằng chứng dễ thu thập.

### 18.2. Biện pháp giảm gaming

- Định nghĩa rõ inclusion/exclusion.
- Kiểm tra mẫu và đối chiếu nguồn.
- Theo dõi thay đổi phân loại.
- Kết hợp leading và lagging indicators.
- Đo cả tốc độ và chất lượng.
- Theo dõi ngoại lệ và bản ghi bị loại.
- Tách người thực hiện và người xác minh khi phù hợp.
- Dùng metric bổ trợ để phát hiện hành vi tối ưu sai.

### 18.3. Không biến metric thành mục tiêu duy nhất

Khi một chỉ số trở thành mục tiêu duy nhất, nó có thể làm sai lệch hành vi. Ví dụ, đặt mục tiêu “không có sự cố” có thể làm giảm báo cáo. Nên kết hợp số sự cố với thời gian phát hiện, chất lượng phân loại, mức độ tác động, near miss và độ đầy đủ báo cáo.

## 19. Ví dụ xây dựng một metric hoàn chỉnh

### 19.1. Câu hỏi quản trị

Quản lý cần biết liệu các lỗ hổng nghiêm trọng trên tài sản trọng yếu có được xử lý đúng hạn hay không và nơi nào cần chuyển cấp.

### 19.2. Metric đề xuất

**Tên:** Tỷ lệ lỗ hổng Critical trên tài sản trọng yếu được khắc phục đúng SLA.

**Mục đích:** Đánh giá hiệu suất xử lý và hỗ trợ nhận biết phơi nhiễm kéo dài.

**Loại:** KPI; có thể kết hợp với KRI về số lỗ hổng Critical quá hạn.

**Định nghĩa:** Tỷ lệ lỗ hổng Critical thuộc phạm vi tài sản trọng yếu được khắc phục và xác minh trong thời hạn SLA áp dụng trong kỳ.

### 19.3. Công thức

\[
\text{On-time Critical Remediation Rate} =
\frac{\text{Số lỗ hổng Critical được xác minh khắc phục đúng SLA}}
{\text{Tổng số lỗ hổng Critical đến hạn trong kỳ}}
\times 100\%
\]

### 19.4. Quy tắc tính

- Đơn vị đếm là lỗ hổng duy nhất theo định danh và tài sản.
- Tử số chỉ gồm lỗ hổng đã được xác minh khắc phục trước hoặc tại hạn.
- Mẫu số gồm các lỗ hổng Critical đến hạn trong kỳ.
- Lỗ hổng có ngoại lệ được phê duyệt vẫn được báo cáo riêng, không tự động tính là đã khắc phục.
- Lỗ hổng chưa có bằng chứng xác minh không được tính vào tử số.
- Bản ghi trùng được hợp nhất theo quy tắc định danh đã phê duyệt.
- Tài sản ngoài phạm vi phải có lý do và được báo cáo riêng.

### 19.5. Nguồn và tần suất

- Scanner/vulnerability platform: phát hiện, severity và trạng thái.
- CMDB: tài sản và mức độ trọng yếu.
- Ticketing: owner, hạn và trạng thái xử lý.
- Verification record: bằng chứng xác minh.
- Tần suất: tính hằng tuần, báo cáo theo tháng.

### 19.6. Target và threshold

Target minh họa: ít nhất 95% lỗ hổng Critical đến hạn được xác minh khắc phục đúng SLA.

KRI bổ trợ: số tài sản trọng yếu còn lỗ hổng Critical quá hạn. Ngưỡng cần được xác định theo risk appetite và chính sách; không nên dùng tỷ lệ 95% để che khuất một lỗ hổng đặc biệt nghiêm trọng.

### 19.7. Giới hạn

- Kết quả phụ thuộc độ bao phủ scanner.
- Severity có thể thay đổi khi có thông tin mới.
- Tài sản mới hoặc thay đổi owner có thể làm dữ liệu chậm cập nhật.
- Một lỗ hổng đã vá nhưng chưa quét xác minh có thể chưa được phản ánh.
- Việc đạt SLA không đồng nghĩa rủi ro đã biến mất hoàn toàn.

### 19.8. Hành động khi vượt ngưỡng

Owner phân tích theo tài sản, đơn vị và nguyên nhân chậm; xác định biện pháp bù đắp; chuyển cấp nếu rủi ro vượt ngưỡng; cập nhật risk register và theo dõi đến khi xác minh.

## 20. Quy trình vòng đời của một metric

Metric cần được quản lý từ lúc đề xuất đến khi ngừng sử dụng.

1. **Đề xuất:** xác định câu hỏi quản trị và người dùng.
2. **Thiết kế:** xác định loại, định nghĩa, công thức, phạm vi và nguồn.
3. **Thẩm định:** kiểm tra dữ liệu, khả năng tính, rủi ro gaming và chi phí.
4. **Phê duyệt:** Metric Owner và bên có thẩm quyền phê duyệt.
5. **Triển khai:** xây truy vấn, pipeline, dashboard và kiểm soát truy cập.
6. **Xác minh:** tính thử, đối chiếu mẫu và xác nhận kết quả.
7. **Vận hành:** cập nhật theo lịch, báo cáo và xử lý cảnh báo.
8. **Rà soát:** đánh giá tính phù hợp, chất lượng và hành động.
9. **Thay đổi:** quản lý phiên bản khi công thức, nguồn hoặc phạm vi đổi.
10. **Ngừng sử dụng:** ghi lý do, ngày kết thúc và metric thay thế nếu có.

~~~mermaid
flowchart TD
    A[Câu hỏi quản trị] --> B[Đề xuất metric]
    B --> C[Định nghĩa và công thức]
    C --> D[Kiểm tra nguồn và chất lượng dữ liệu]
    D --> E{Có thể đo và kiểm chứng?}
    E -->|Chưa| F[Điều chỉnh phạm vi hoặc nguồn]
    F --> C
    E -->|Có| G[Phê duyệt metric]
    G --> H[Triển khai và xác minh]
    H --> I[Theo dõi, báo cáo và hành động]
    I --> J[Rà soát định kỳ]
    J -->|Giữ| I
    J -->|Thay đổi| C
    J -->|Ngừng| K[Lưu lịch sử và đóng metric]
~~~

### 20.1. Tiêu chí ngừng metric

Có thể ngừng metric khi:
- Không còn phục vụ quyết định.
- Dữ liệu nguồn không còn khả dụng.
- Đã được thay thế bằng phép đo phù hợp hơn.
- Chi phí duy trì vượt giá trị.
- Mục tiêu hoặc quy trình đã thay đổi.

Trước khi ngừng, cần xác định báo cáo nào đang dùng metric, người dùng bị ảnh hưởng, dữ liệu lịch sử cần lưu và metric thay thế.

## 21. Tích hợp metric với risk register và control register

Metric không nên tồn tại như một danh sách số liệu tách biệt khỏi quản trị rủi ro.

### 21.1. Liên kết với Risk Register

Một KRI cần liên kết với:
- Risk ID.
- Risk Owner.
- Kịch bản và nguyên nhân.
- Mức inherent/residual risk.
- Risk appetite hoặc threshold.
- Treatment plan.
- Quyết định và ngày đánh giá.

Khi KRI vượt ngưỡng, người dùng cần biết rủi ro nào bị ảnh hưởng và ai phải hành động.

### 21.2. Liên kết với Control Register

KCI nên liên kết với:
- Control ID.
- Control objective.
- Control Owner.
- Tần suất và phạm vi vận hành.
- Tiêu chí hiệu lực.
- Evidence reference.
- Finding hoặc action liên quan.

Ví dụ, tỷ lệ rà soát quyền đúng hạn cần liên kết với kiểm soát rà soát quyền, danh sách tài khoản thuộc phạm vi và bằng chứng phê duyệt hoặc thu hồi.

### 21.3. Liên kết với Audit Finding

Metric có thể theo dõi:
- Số finding mở theo mức độ.
- Tuổi finding.
- Tỷ lệ hành động quá hạn.
- Tỷ lệ closure được xác minh.
- Tỷ lệ finding tái diễn.

Cần phân biệt finding được đánh dấu hoàn thành với finding đã được xác minh hiệu lực.

### 21.4. Liên kết với quyết định quản trị

Báo cáo metric cần chỉ ra:
- Quyết định cần đưa ra.
- Người có thẩm quyền.
- Phương án và đánh đổi.
- Rủi ro còn lại.
- Hành động và thời hạn.
- Bằng chứng cần có.

Metric là đầu vào cho quyết định, không thay thế trách nhiệm phán đoán và phê duyệt của quản lý.

## 22. Báo cáo metric và lưu bằng chứng

Bằng chứng cho phép kiểm tra cách metric được tính và liệu quyết định có dựa trên thông tin phù hợp.

### 22.1. Hồ sơ cần lưu

- Metric dictionary hoặc metric register.
- Phiên bản định nghĩa và lịch sử thay đổi.
- Công thức, truy vấn hoặc logic tính.
- Nguồn dữ liệu và lineage.
- Kết quả kiểm tra chất lượng.
- Baseline, target và threshold được phê duyệt.
- Báo cáo hoặc snapshot theo kỳ.
- Danh sách ngoại lệ và bản ghi bị loại.
- Cảnh báo, quyết định và hành động.
- Biên bản rà soát và xác minh.

### 22.2. Metadata báo cáo

| Trường | Nội dung |
| --- | --- |
| Reporting period | Kỳ báo cáo |
| Metric ID/version | Mã và phiên bản metric |
| Data as-of | Thời điểm dữ liệu được chốt |
| Calculation time | Thời điểm tính |
| Scope | Phạm vi tổ chức/hệ thống |
| Result | Giá trị đo |
| Baseline/target/threshold | Giá trị so sánh |
| Data quality status | Trạng thái chất lượng |
| Owner/commentary | Owner và diễn giải |
| Action/escalation | Hành động hoặc chuyển cấp |
| Evidence reference | Nguồn bằng chứng |

### 22.3. Bảo vệ dữ liệu báo cáo

Báo cáo có thể chứa dữ liệu cá nhân, chi tiết lỗ hổng hoặc cấu hình nhạy cảm. Cần phân loại, giới hạn quyền, giảm dữ liệu không cần thiết và bảo vệ bản xuất. Không nên đưa toàn bộ bản ghi nhạy cảm lên dashboard điều hành nếu chỉ cần số liệu tổng hợp.

## 23. Những sai lầm thường gặp

- **Tên metric mơ hồ.** Người dùng không biết đang đếm tài sản, sự kiện hay ticket.
- **Không nêu câu hỏi quản trị.** Chỉ số được thu thập nhưng không dẫn đến quyết định.
- **Thiếu mẫu số.** Tỷ lệ không thể tái lập hoặc so sánh.
- **Không định nghĩa trạng thái.** “Đã xử lý”, “đang mở” và “đúng hạn” được hiểu khác nhau.
- **Trộn snapshot với flow.** Giá trị tại thời điểm bị so sánh với số phát sinh trong kỳ.
- **Dùng trung bình không phù hợp.** Một vài trường hợp cực đoan che khuất phần lớn quan sát.
- **Bỏ qua dữ liệu thiếu.** Chỉ số trông tốt hơn vì bản ghi khó xử lý không được tính.
- **Không kiểm soát thay đổi.** Công thức đổi nhưng chuỗi lịch sử vẫn được so sánh như nhau.
- **Chỉ đo hoạt động.** Hoàn thành kiểm soát được xem là bằng chứng hiệu lực.
- **Chỉ dùng lagging indicator.** Tổ chức chỉ biết vấn đề sau khi hậu quả xảy ra.
- **Chỉ dùng leading indicator.** Tín hiệu sớm bị xem như kết quả thực tế.
- **Không có owner.** Không ai chịu trách nhiệm giải thích hoặc cải thiện metric.
- **Không gắn threshold với hành động.** Cảnh báo được tạo nhưng không có người xử lý.
- **Để metric bị gaming.** Người thực hiện tối ưu số liệu thay vì giảm rủi ro.
- **Quá tải dashboard.** Người đọc không xác định được chỉ số trọng yếu.
- **Bỏ qua giới hạn.** Một con số được diễn giải vượt quá khả năng của dữ liệu.

## 24. Tự kiểm tra một Metric Definition

Trước khi đưa metric vào báo cáo chính thức, hãy tự hỏi:

1. Metric trả lời câu hỏi quản trị nào?
2. Tên và định nghĩa có xác định rõ đối tượng được đo không?
3. Metric là KPI, KRI, KCI hay một loại khác?
4. Đơn vị đo, phạm vi và kỳ đo có rõ không?
5. Công thức, tử số và mẫu số có thể tính lại không?
6. Inclusion, exclusion và deduplication có được quy định không?
7. Nguồn dữ liệu có thẩm quyền và truy xuất được không?
8. Độ trễ và tần suất cập nhật có phù hợp không?
9. Dữ liệu thiếu hoặc sai được xử lý thế nào?
10. Baseline, target, threshold và directionality có được phân biệt không?
11. Có phân khúc để nhận biết rủi ro tập trung không?
12. Owner và người xác minh có được chỉ định không?
13. Khi vượt ngưỡng, ai phải hành động và trong thời hạn nào?
14. Giới hạn, giả định và nguy cơ gaming có được ghi nhận không?
15. Metric có liên kết với Risk Register, Control Register hoặc finding liên quan không?
16. Thay đổi công thức và nguồn có được quản lý phiên bản không?
17. Bằng chứng có đủ để tái lập và kiểm tra kết quả không?

Nếu chưa trả lời được, metric chưa nên được dùng làm căn cứ duy nhất cho quyết định trọng yếu. Cần ghi rõ khoảng trống và hoàn thiện định nghĩa hoặc nguồn dữ liệu.

## Kết luận

Metric definition là việc mô tả có cấu trúc về mục đích, đối tượng, công thức, phạm vi, nguồn dữ liệu, tần suất, owner, baseline, target, threshold, giới hạn và hành động của một chỉ số. Định nghĩa rõ giúp các đơn vị tính cùng một cách, cho phép truy xuất và kiểm chứng kết quả, đồng thời làm rõ chỉ số đang phản ánh hiệu suất, mức rủi ro hay hoạt động kiểm soát.

Trong governance-risk, KPI, KRI và KCI cần được kết hợp với leading và lagging indicators để vừa theo dõi điều kiện cảnh báo sớm vừa đánh giá kết quả thực tế. Metric phải gắn với câu hỏi quản trị, risk appetite, risk register, control register và người chịu trách nhiệm. Khi dữ liệu nguồn được kiểm soát, công thức có phiên bản, ngưỡng gắn với hành động và bằng chứng được lưu đầy đủ, hệ thống metrics và reporting có thể hỗ trợ quyết định minh bạch, nhất quán và cải thiện quản trị rủi ro theo thời gian.
