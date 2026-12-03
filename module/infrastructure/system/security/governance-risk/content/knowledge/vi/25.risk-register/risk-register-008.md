# Chất lượng dữ liệu risk register

Risk register (sổ đăng ký rủi ro) là hồ sơ có cấu trúc dùng để ghi nhận, theo dõi và báo cáo các rủi ro có thể ảnh hưởng đến mục tiêu của tổ chức. Chất lượng dữ liệu risk register quyết định liệu lãnh đạo và các đơn vị có thể hiểu đúng rủi ro, xác định người chịu trách nhiệm, ưu tiên xử lý và giải trình các quyết định hay không. Một sổ đăng ký có nhiều bản ghi nhưng thiếu thông tin, sai lệch, trùng lặp hoặc không được cập nhật có thể tạo ra cảm giác kiểm soát trong khi thực tế tổ chức không nhìn thấy đúng mức phơi nhiễm.

Trong chương trình SECURITY_GOVERNANCE_RISK, risk register kết nối tài sản, kịch bản rủi ro, khả năng xảy ra, tác động, kiểm soát, risk owner, phương án xử lý và rủi ro còn lại. Chất lượng dữ liệu vì vậy cần được quản trị như một yêu cầu governance: có định nghĩa trường, quy tắc ghi nhận, nguồn dữ liệu, người chịu trách nhiệm, kiểm tra, lịch sử thay đổi và chỉ số theo dõi. Mục tiêu là bảo đảm mỗi bản ghi đủ rõ, nhất quán và có thể truy vết để hỗ trợ quyết định.

## 1. Risk register và chất lượng dữ liệu là gì?

Risk register là nguồn ghi nhận có kiểm soát về các rủi ro đã được nhận diện và đánh giá. Tùy mô hình, sổ có thể được lưu trong công cụ GRC, hệ thống quản lý công việc hoặc kho dữ liệu có quyền truy cập. Dù dùng công cụ nào, bản ghi cần cho biết:

- Mục tiêu, dịch vụ, quy trình hoặc tài sản có thể bị ảnh hưởng.
- Nguyên nhân, sự kiện không mong muốn và hậu quả có thể xảy ra.
- Cách đánh giá likelihood, impact và mức risk theo phương pháp đã duyệt.
- Kiểm soát hiện có và bằng chứng về hiệu lực.
- Inherent risk, current risk hoặc residual risk theo định nghĩa thống nhất.
- Risk owner, người thực hiện, phương án xử lý và thời hạn.
- Quyết định chấp nhận, chuyển cấp, rà soát và lịch sử thay đổi.

Chất lượng dữ liệu (data quality) là mức độ dữ liệu phù hợp với mục đích sử dụng. Một bản ghi có chất lượng không chỉ đầy đủ trường mà còn phải chính xác, nhất quán, hợp lệ, cập nhật, không trùng lặp và có nguồn gốc rõ ràng. Những thuộc tính này cần được đánh giá theo bối cảnh: thông tin đủ cho báo cáo điều hành có thể chưa đủ cho phân tích kịch bản hoặc kiểm toán.

### 1.1. Phân biệt chất lượng dữ liệu với mức độ rủi ro

Chất lượng dữ liệu risk register và mức risk là hai vấn đề khác nhau:

| Khía cạnh | Chất lượng dữ liệu | Mức độ rủi ro |
|---|---|---|
| Câu hỏi | Bản ghi có đáng tin cậy và đủ dùng không? | Kịch bản có thể ảnh hưởng mục tiêu ở mức nào? |
| Đối tượng đánh giá | Trường dữ liệu, nội dung, nguồn, quan hệ và lịch sử | Likelihood, impact và tiêu chí đánh giá |
| Ví dụ vấn đề | Thiếu risk owner, sai ngày rà soát, mô tả risk mơ hồ | Rủi ro lộ dữ liệu được xếp mức cao theo phương pháp |
| Kết quả | Điểm chất lượng, lỗi dữ liệu, mức tin cậy | Risk rating, xu hướng, trạng thái xử lý |
| Người chịu trách nhiệm | Data steward / quản trị dữ liệu risk register và các owner trường | Risk owner và cấp có thẩm quyền |

Một rủi ro có thể rất cao dù dữ liệu ghi nhận nó rất tốt. Ngược lại, một rủi ro có thể được xếp thấp nhưng dữ liệu kém khiến tổ chức chưa đủ cơ sở tin vào kết luận đó. Không nên nâng hoặc hạ risk rating chỉ để phản ánh chất lượng dữ liệu; cần ghi nhận riêng mức độ bất định và xử lý khoảng trống thông tin.

### 1.2. Tại sao chất lượng dữ liệu quan trọng?

Dữ liệu risk register thường được tổng hợp để xây risk profile, báo cáo cho ban điều hành, ủy ban rủi ro, hội đồng quản trị, kiểm toán hoặc cơ quan quản lý. Nếu mỗi đơn vị ghi nhận theo cách riêng, các báo cáo tổng hợp có thể so sánh sai, đếm trùng hoặc bỏ sót rủi ro trọng yếu.

Chất lượng dữ liệu tốt giúp:

- Ưu tiên nguồn lực theo mức độ phơi nhiễm thực tế.
- Nhìn thấy rủi ro tập trung theo tài sản, dịch vụ, nhà cung cấp hoặc đơn vị.
- Theo dõi việc xử lý và rủi ro còn lại qua thời gian.
- Xác định quyết định nào đã được phê duyệt và bởi ai.
- Phát hiện rủi ro quá hạn, không có owner hoặc thiếu bằng chứng.
- Hỗ trợ kiểm toán và chứng minh trách nhiệm giải trình.
- Giảm thời gian làm sạch dữ liệu thủ công trước mỗi kỳ báo cáo.

## 2. Các chiều chất lượng dữ liệu của risk register

Không có một chỉ số duy nhất thể hiện đầy đủ chất lượng. Tổ chức cần xác định các chiều phù hợp với mục đích sử dụng và thiết lập quy tắc kiểm tra cho từng chiều.

| Chiều chất lượng | Ý nghĩa | Ví dụ lỗi | Cách kiểm tra |
|---|---|---|---|
| Completeness – Tính đầy đủ | Trường bắt buộc và thông tin cần thiết đã có | Risk không có owner hoặc thiếu hậu quả | Kiểm tra trường bắt buộc, điều kiện hoàn tất theo trạng thái |
| Accuracy – Tính chính xác | Dữ liệu phản ánh đúng thực tế và có căn cứ | Ghi sai hệ thống bị ảnh hưởng hoặc sai ngày hết hạn | Đối chiếu nguồn chuẩn, xác nhận của owner, kiểm tra bằng chứng |
| Validity – Tính hợp lệ | Dữ liệu tuân theo định dạng, miền giá trị và quy tắc | Likelihood nhận giá trị ngoài thang được duyệt | Kiểm tra kiểu dữ liệu, danh mục và ràng buộc |
| Consistency – Tính nhất quán | Cùng khái niệm được ghi nhận theo cùng định nghĩa | Cùng mức “High” nhưng các đơn vị dùng tiêu chí khác nhau | So sánh với từ điển dữ liệu, taxonomy và phương pháp đánh giá |
| Timeliness – Tính kịp thời | Dữ liệu được cập nhật đúng thời điểm cần thiết | Risk đã thay đổi nhưng bản ghi vẫn ở trạng thái cũ | Kiểm tra ngày cập nhật, ngày rà soát và sự kiện kích hoạt |
| Uniqueness – Tính duy nhất | Bản ghi đại diện cho một rủi ro riêng, không trùng lặp ngoài ý muốn | Cùng một kịch bản được tạo thành ba risk ID | Phát hiện bản ghi tương đồng, rà soát quan hệ và hợp nhất có kiểm soát |
| Integrity – Tính toàn vẹn | Dữ liệu không bị thay đổi hoặc xóa trái phép, quan hệ không bị phá vỡ | Lịch sử phê duyệt bị sửa hoặc risk mất liên kết control | Phân quyền, audit trail, kiểm tra tham chiếu và sao lưu |
| Traceability – Khả năng truy vết | Có thể xác định nguồn, người tạo, người sửa và căn cứ | Không biết rating dựa trên đánh giá nào | Kiểm tra nguồn, phiên bản, lịch sử và liên kết bằng chứng |
| Relevance – Tính phù hợp | Dữ liệu phục vụ câu hỏi quản trị và phạm vi cần theo dõi | Bản ghi chứa nhiều mô tả kỹ thuật nhưng không nêu mục tiêu bị ảnh hưởng | Rà soát với mục đích báo cáo và quyết định |
| Granularity – Mức độ chi tiết | Mức phân rã đủ để quản lý nhưng không tạo bản ghi vụn hoặc trùng | Gộp nhiều kịch bản khác nhau vào một risk hoặc tách một kịch bản thành nhiều bản sao | Rà soát ranh giới, nguyên nhân, hậu quả và owner |

### 2.1. Tính đầy đủ không có nghĩa là điền mọi trường bằng mọi giá

Một trường có thể không áp dụng cho một số loại risk. Ví dụ, trường nhà cung cấp không cần có giá trị nếu kịch bản không liên quan bên thứ ba. Thay vì điền “N/A” tùy tiện, hệ thống cần định nghĩa khi nào trường được phép bỏ trống và yêu cầu lý do khi không áp dụng.

Tính đầy đủ nên được đánh giá theo loại bản ghi và trạng thái. Bản ghi ở trạng thái “Draft” có thể chưa có rating cuối cùng; bản ghi “Approved” phải có risk owner, căn cứ đánh giá và người phê duyệt theo quy định. Một chỉ số completeness chung cho mọi trạng thái có thể gây hiểu nhầm.

### 2.2. Tính chính xác cần có nguồn xác minh

Một trường được điền không đồng nghĩa với trường đó chính xác. Ví dụ, ô “Risk owner” có thể chứa tên một nhân viên đã chuyển vị trí; ô “Asset” có thể tham chiếu một hệ thống đã ngừng hoạt động. Cần quy định nguồn dữ liệu chuẩn, người xác nhận và cách xử lý khi nguồn mâu thuẫn.

### 2.3. Tính nhất quán không xóa bỏ bối cảnh

Chuẩn hóa giúp so sánh dữ liệu giữa các đơn vị, nhưng không nên ép mọi kịch bản khác nhau vào một mẫu câu máy móc. Tổ chức cần thống nhất định nghĩa và cách đánh giá, đồng thời cho phép phần mô tả thể hiện đặc thù tài sản, quy trình và hậu quả.

## 3. Cấu trúc dữ liệu risk register

Một risk register có thể có nhiều trường, nhưng cấu trúc cần phản ánh vòng đời quản lý rủi ro. Tổ chức nên phân nhóm trường để người nhập hiểu mục đích và để hệ thống có thể kiểm tra theo giai đoạn.

### 3.1. Nhóm nhận diện

| Trường | Yêu cầu chất lượng |
|---|---|
| Risk ID | Duy nhất, ổn định, không tái sử dụng sau khi đóng |
| Risk title | Ngắn, mô tả chủ đề rủi ro, không chỉ là tên một control gap |
| Risk statement / scenario | Nêu nguyên nhân, sự kiện và hậu quả đối với mục tiêu |
| Risk category / taxonomy | Chọn từ danh mục được quản lý, có định nghĩa và owner |
| Business objective | Liên kết với mục tiêu, dịch vụ hoặc quy trình bị ảnh hưởng |
| Asset / service | Tham chiếu tài sản hoặc dịch vụ có định danh hợp lệ |
| Source / trigger | Nguồn nhận diện, sự kiện kích hoạt hoặc tài liệu hỗ trợ |
| Date identified | Ngày nhận diện thực tế, không dùng ngày nhập hệ thống thay thế nếu khác nhau |

### 3.2. Nhóm đánh giá

| Trường | Yêu cầu chất lượng |
|---|---|
| Likelihood | Theo thang đo và khoảng thời gian đã phê duyệt |
| Impact | Nêu chiều tác động, tiêu chí và hậu quả liên quan |
| Inherent rating | Tính theo phương pháp trước khi xem xét tác dụng control |
| Existing controls | Liên kết Control ID và phạm vi bao phủ thực tế |
| Control effectiveness | Ghi kết quả đánh giá thiết kế, triển khai và vận hành; có ngày và bằng chứng |
| Current / residual rating | Theo định nghĩa phương pháp của tổ chức và trạng thái control tại thời điểm đánh giá |
| Risk criteria / rationale | Lưu căn cứ, giả định, dữ liệu và giải thích kết luận |
| Confidence / uncertainty | Ghi độ tin cậy hoặc giới hạn thông tin khi phương pháp yêu cầu |

### 3.3. Nhóm trách nhiệm và xử lý

| Trường | Yêu cầu chất lượng |
|---|---|
| Risk owner | Tham chiếu người hoặc vai trò đang có hiệu lực và chịu trách nhiệm cuối cùng |
| Action owner | Người thực hiện hành động cụ thể; có thể khác risk owner |
| Treatment option | Avoid, mitigate, transfer/share hoặc accept theo phương pháp |
| Treatment plan | Hành động cụ thể, đầu ra, nguồn lực và tiêu chí hoàn thành |
| Due date / milestones | Ngày hợp lệ, có thứ tự và phù hợp phụ thuộc |
| Residual risk acceptance | Quyết định, cấp phê duyệt, điều kiện và thời hạn nếu chấp nhận |
| Status | Chọn từ luồng trạng thái được định nghĩa |
| Escalation | Lý do, cấp nhận và ngày chuyển cấp khi cần |

### 3.4. Nhóm theo dõi và bằng chứng

| Trường | Yêu cầu chất lượng |
|---|---|
| Last reviewed | Ngày rà soát thực tế gần nhất |
| Next review date | Mốc rà soát tiếp theo theo mức rủi ro và sự kiện kích hoạt |
| Evidence references | Liên kết đến bằng chứng có quyền truy cập và phiên bản phù hợp |
| Created / updated by | Định danh người tạo và người cập nhật |
| Change history | Lưu giá trị trước/sau, thời điểm, người sửa và lý do |
| Related records | Liên kết đến incident, audit finding, asset, control, exception hoặc project liên quan |

Không phải mọi tổ chức cần tất cả trường trên trong một biểu mẫu. Có thể tách risk register, action tracker, control register và evidence repository, nhưng phải có ID và liên kết đủ rõ để truy vết toàn bộ quyết định.

## 4. Chuẩn hóa risk statement và phân loại

Risk statement là phần cốt lõi của bản ghi. Nếu mô tả không rõ, các trường rating, control và treatment có thể được điền đầy đủ nhưng vẫn không phục vụ quyết định.

### 4.1. Cấu trúc risk statement

Có thể sử dụng mẫu:

> Do [nguyên nhân hoặc điều kiện], [sự kiện không mong muốn] có thể xảy ra đối với [tài sản, dịch vụ hoặc mục tiêu], dẫn đến [hậu quả].

Ví dụ:

> Do quyền truy cập API của nhà cung cấp được cấp rộng và khóa API không được xoay vòng đúng hạn, đối tượng chiếm được khóa có thể trích xuất dữ liệu khách hàng từ CRM, dẫn đến xâm phạm quyền riêng tư, chi phí ứng phó và ảnh hưởng niềm tin khách hàng.

Mô tả tốt cần đủ cụ thể để người đọc xác định nguyên nhân, sự kiện và hậu quả, nhưng không biến risk statement thành một báo cáo điều tra dài. Chi tiết kỹ thuật, bằng chứng và giả định có thể đặt trong các trường liên quan.

### 4.2. Phân biệt risk với issue và finding

| Khái niệm | Ý nghĩa | Cách ghi nhận |
|---|---|---|
| Risk | Sự kiện chưa chắc chắn có thể ảnh hưởng mục tiêu | Mô tả kịch bản và đánh giá likelihood/impact |
| Issue | Vấn đề hoặc điều kiện bất lợi đã tồn tại và cần xử lý | Ghi trạng thái, tác động hiện tại và hành động khắc phục |
| Audit finding | Phát hiện từ hoạt động kiểm toán hoặc đánh giá so với tiêu chí | Ghi tiêu chí, bằng chứng, nguyên nhân và khuyến nghị |
| Incident | Sự kiện đã xảy ra hoặc đang diễn ra ảnh hưởng đến an toàn thông tin hoặc hoạt động | Ghi hồ sơ sự cố và liên kết risk liên quan |

Một finding hoặc issue có thể làm phát sinh risk mới hoặc cung cấp bằng chứng cho risk hiện có. Không nên sao chép mỗi finding thành một risk độc lập nếu chúng cùng mô tả một kịch bản; cần liên kết bản ghi và xác định ranh giới rõ.

### 4.3. Chuẩn hóa taxonomy

Taxonomy giúp phân nhóm và tổng hợp rủi ro. Danh mục cần có:

- Mã và tên danh mục ổn định.
- Định nghĩa và tiêu chí đưa một risk vào nhóm.
- Ví dụ bao gồm và trường hợp không bao gồm.
- Quan hệ phân cấp giữa nhóm lớn và nhóm con.
- Người chịu trách nhiệm duy trì.
- Quy trình đề xuất, phê duyệt và thay đổi danh mục.

Không nên tạo một nhóm mới chỉ để thuận tiện cho một báo cáo riêng nếu khái niệm đó trùng với nhóm hiện có. Nếu cần nhiều chiều phân loại, hãy dùng các trường độc lập như risk domain, asset type, business unit và threat category thay vì gộp mọi thứ vào một taxonomy quá sâu.

## 5. Chuẩn hóa đánh giá likelihood, impact và rating

Chất lượng dữ liệu rating phụ thuộc vào việc các đơn vị dùng cùng phương pháp, cùng định nghĩa và cùng khoảng thời gian. Một giá trị “High” chỉ có ý nghĩa khi biết nó dựa trên tiêu chí nào.

### 5.1. Định nghĩa thang đo

Mỗi mức likelihood và impact cần mô tả rõ. Ví dụ, likelihood có thể dựa trên tần suất lịch sử, khả năng xảy ra trong một khoảng thời gian hoặc nhận định chuyên gia có căn cứ. Impact có thể xem xét tài chính, hoạt động, khách hàng, pháp lý, uy tín và an toàn con người.

Thang đo cần nêu:

- Tên và mã của từng mức.
- Định nghĩa có thể áp dụng nhất quán.
- Khoảng thời gian hoặc phạm vi đánh giá.
- Nguồn dữ liệu và giả định.
- Cách xử lý trường hợp thiếu dữ liệu hoặc bất định cao.
- Quy tắc kết hợp likelihood và impact thành risk rating.
- Ngưỡng appetite, tolerance và điều kiện chuyển cấp.

### 5.2. Không trộn các trạng thái risk

Inherent risk, current risk, residual risk và target residual risk phải được định nghĩa riêng theo phương pháp của tổ chức. Nếu công cụ chỉ có một trường “Risk score” nhưng người dùng lúc ghi inherent, lúc ghi residual, dữ liệu lịch sử sẽ không thể so sánh.

Nếu tổ chức dùng một trường rating theo thời điểm, cần lưu loại rating, ngày đánh giá và trạng thái control tại thời điểm đó. Nếu dùng các trường riêng, cần mô tả công thức và điều kiện cập nhật để tránh nhầm lẫn.

### 5.3. Kiểm tra tính nhất quán giữa likelihood, impact và rating

Hệ thống có thể kiểm tra rating có phù hợp ma trận được duyệt hay không. Tuy nhiên, kiểm tra tự động chỉ xác nhận phép ánh xạ, không chứng minh điểm likelihood hoặc impact đầu vào đúng. Cần có đánh giá chuyên môn, bằng chứng và hiệu chuẩn giữa các đơn vị.

Ví dụ, nếu ma trận quy định likelihood “Possible” và impact “Major” cho kết quả “High”, bản ghi không được tự chọn “Low”. Nhưng hệ thống vẫn cần kiểm tra liệu các tiêu chí dùng để chọn “Possible” và “Major” có được đáp ứng hay không.

## 6. Quy tắc kiểm tra dữ liệu

Data quality rules biến yêu cầu chung thành phép kiểm tra có thể thực hiện bằng hệ thống hoặc quy trình thủ công. Quy tắc cần có owner, phạm vi, tần suất, mức độ nghiêm trọng và cách xử lý lỗi.

### 6.1. Kiểm tra trường bắt buộc

Ví dụ:

- Bản ghi ở trạng thái “Submitted” phải có risk title, risk statement, category, asset hoặc objective, risk owner và nguồn nhận diện.
- Bản ghi “Assessed” phải có likelihood, impact, rating, ngày đánh giá và rationale.
- Bản ghi “Approved” phải có người phê duyệt, ngày phê duyệt và quyết định.
- Bản ghi “Treatment in progress” phải có treatment plan, action owner và due date.
- Bản ghi “Closed” phải có lý do đóng, bằng chứng và người xác nhận.

### 6.2. Kiểm tra miền giá trị và định dạng

- Risk ID theo định dạng được phê duyệt và không trùng.
- Likelihood, impact, rating thuộc danh mục hợp lệ.
- Ngày tháng theo một chuẩn thống nhất và có múi giờ nếu cần.
- Owner tham chiếu danh mục người dùng hoặc vai trò đang hiệu lực.
- Category và status chọn từ danh mục quản lý, không nhập tự do nếu đã có danh sách chuẩn.
- Trường số có đơn vị đo, miền giá trị và quy tắc làm tròn rõ ràng.

### 6.3. Kiểm tra liên trường

Một trường có thể hợp lệ riêng lẻ nhưng mâu thuẫn với trường khác. Ví dụ:

- Trạng thái “Closed” nhưng vẫn còn action chưa hoàn thành.
- Trạng thái “Accepted” nhưng thiếu quyết định hoặc người phê duyệt.
- Ngày hết hạn sớm hơn ngày bắt đầu.
- Residual rating thấp hơn inherent rating nhưng không có giải thích về control hoặc phương án xử lý.
- Risk có category là “Third-party” nhưng không có bên thứ ba hoặc dịch vụ liên quan.
- Risk được đánh dấu “No impact” nhưng impact rationale lại mô tả thiệt hại đáng kể.
- Due date đã qua nhưng status vẫn là “On track” mà không có cập nhật hoặc lý do.

Kiểm tra liên trường nên dùng quy tắc nghiệp vụ rõ ràng và có cơ chế ngoại lệ khi tình huống đặc biệt được phê duyệt.

### 6.4. Kiểm tra tham chiếu và quan hệ

Risk register thường liên kết với asset register, control register, danh mục tổ chức, incident, audit finding và action tracker. Các tham chiếu cần trỏ đến bản ghi còn hiệu lực hoặc lưu trạng thái lịch sử nếu đối tượng đã ngừng hoạt động. Không nên lưu tên tự do nếu có định danh chuẩn, vì tên có thể thay đổi hoặc trùng nhau.

### 6.5. Kiểm tra ngữ nghĩa

Một số lỗi chỉ phát hiện được khi đọc nội dung. Ví dụ, risk statement ghi “mất dữ liệu do thiếu backup” nhưng hậu quả lại mô tả “tiết lộ dữ liệu”; đây có thể là hai kịch bản khác nhau. Hoặc trường control ghi “đào tạo nhân viên” nhưng risk là lỗi cấu hình API; cần xem biện pháp có tác động trực tiếp đến kịch bản hay không.

Kiểm tra ngữ nghĩa có thể dùng rà soát của chuyên gia, mẫu kiểm tra, hội thảo hiệu chuẩn hoặc hỗ trợ tự động. Kết quả tự động nên được xem là gợi ý để xác minh, không phải quyết định cuối cùng.

## 7. Quy trình quản trị chất lượng dữ liệu risk register

Chất lượng dữ liệu cần được duy trì liên tục trong vòng đời risk, không chỉ làm sạch trước kỳ báo cáo.

```mermaid
flowchart TD
    A[Nhận diện risk và tạo bản ghi] --> B[Kiểm tra trường, định dạng và tham chiếu]
    B --> C{Dữ liệu đạt quy tắc?}
    C -->|Không| D[Trả về owner để bổ sung hoặc sửa]
    D --> B
    C -->|Có| E[Đánh giá và hiệu chuẩn risk]
    E --> F[Phê duyệt và gán trách nhiệm]
    F --> G[Theo dõi action, control và residual risk]
    G --> H[Rà soát định kỳ hoặc theo sự kiện]
    H --> I[Kiểm tra chất lượng và báo cáo]
    I --> J[Khắc phục lỗi dữ liệu và cải tiến quy tắc]
    J --> B
```

### 7.1. Xác định mục đích và tiêu chuẩn dữ liệu

Trước tiên, xác định ai sử dụng risk register và họ cần đưa ra quyết định gì. Báo cáo cho hội đồng quản trị cần dữ liệu tổng hợp về xu hướng, mức rủi ro và vấn đề vượt ngưỡng. Nhóm vận hành cần thông tin chi tiết về kịch bản, tài sản, control, action và hạn xử lý. Kiểm toán cần nguồn, bằng chứng, lịch sử và phê duyệt.

Từ mục đích đó, xây dựng từ điển dữ liệu, định nghĩa trường, danh mục chuẩn, quy tắc validation và tiêu chí hoàn tất theo trạng thái.

### 7.2. Thu thập và tạo bản ghi

Người nhận diện cần dùng mẫu thống nhất, xác định nguồn thông tin và tránh tạo bản ghi trùng. Nếu risk phát sinh từ incident hoặc audit finding, hãy liên kết hồ sơ nguồn. Khi tạo bản ghi từ một rủi ro đã có, cần kiểm tra xem đó là kịch bản mới, nguyên nhân mới hay chỉ là một biểu hiện của risk hiện hữu.

### 7.3. Kiểm tra và xác nhận

Data steward hoặc đầu mối GRC kiểm tra trường bắt buộc, định dạng, tham chiếu và logic. Risk owner xác nhận nội dung nghiệp vụ, phạm vi, rating và kế hoạch xử lý. Chức năng chuyên môn tham vấn khi có vấn đề về an toàn thông tin, quyền riêng tư, pháp lý hoặc nhà cung cấp.

### 7.4. Hiệu chuẩn giữa các đơn vị

Định kỳ tổ chức các phiên hiệu chuẩn để so sánh cách áp dụng thang đo và taxonomy. Có thể dùng một số kịch bản mẫu để các đơn vị độc lập xếp mức rồi thảo luận khác biệt. Mục tiêu là làm rõ tiêu chí và giảm chênh lệch do cách hiểu, không ép mọi đơn vị có cùng phân bố điểm.

### 7.5. Theo dõi và rà soát

Risk owner cập nhật khi có thay đổi về tài sản, threat, vulnerability, control, incident, appetite hoặc treatment. Data steward theo dõi lỗi dữ liệu, bản ghi quá hạn, thiếu owner và các liên kết hỏng. GRC tổng hợp xu hướng và chuyển cấp các vấn đề có thể ảnh hưởng đến quyết định.

### 7.6. Sửa lỗi và lưu lịch sử

Khi phát hiện lỗi, cần ghi nhận loại lỗi, mức độ, owner, thời hạn và cách sửa. Thay đổi nội dung risk, rating, owner hoặc quyết định phải có lý do và audit trail. Không ghi đè lịch sử để làm cho dữ liệu hiện tại trông nhất quán; cần giữ giá trị trước/sau và thời điểm thay đổi.

## 8. Vai trò và trách nhiệm quản trị dữ liệu

Chất lượng dữ liệu risk register là trách nhiệm chung nhưng từng hoạt động phải có owner rõ ràng.

| Vai trò | Trách nhiệm về chất lượng dữ liệu |
|---|---|
| Governing body / ban điều hành | Đặt kỳ vọng về báo cáo, trách nhiệm giải trình và nguồn lực cho quản trị rủi ro |
| GRC / Risk management | Sở hữu phương pháp, từ điển dữ liệu risk, taxonomy, quy tắc đánh giá và báo cáo tổng hợp |
| Risk owner | Bảo đảm nội dung risk, rating, treatment, owner hành động và ngày rà soát chính xác |
| Data steward / register administrator | Duy trì quy tắc dữ liệu, kiểm tra, quản lý danh mục, phát hiện trùng lặp và điều phối sửa lỗi |
| Asset / service owner | Xác nhận tài sản, dịch vụ, mục tiêu và tác động nghiệp vụ |
| Control owner | Cung cấp trạng thái, phạm vi và bằng chứng kiểm soát chính xác |
| Action owner | Cập nhật tiến độ, kết quả và bằng chứng hành động đúng thời điểm |
| Legal / Compliance / Privacy | Xác nhận thông tin nghĩa vụ và điều kiện cần ghi nhận trong risk |
| Internal Audit / Assurance | Đánh giá độc lập độ tin cậy của dữ liệu và cơ chế kiểm soát theo phạm vi được giao |

### 8.1. Ma trận RACI tham khảo

| Hoạt động | Risk owner | Data steward / GRC | Asset / Control owner | Action owner | Lãnh đạo có thẩm quyền |
|---|---|---|---|---|---|
| Định nghĩa trường và taxonomy | C | A/R | C | I | I |
| Tạo risk record | A/R | C | C | I | I |
| Xác nhận tài sản và phạm vi | A | C | R | I | I |
| Đánh giá likelihood / impact | A/R | C | C | I | I |
| Kiểm tra quy tắc dữ liệu | C | A/R | C | I | I |
| Cập nhật tiến độ action | A | C | C | R | I |
| Phê duyệt chấp nhận risk | R (trình) | C | C | I | A |
| Rà soát và khắc phục lỗi dữ liệu | A/R theo nội dung | R theo quy tắc | R theo trường chuyên môn | R theo action | I/A khi cần chuyển cấp |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận cần điều chỉnh theo mô hình tổ chức; mỗi hoạt động phải có một vai trò chịu trách nhiệm cuối cùng rõ ràng.

## 9. Chỉ số đo lường chất lượng dữ liệu

Chỉ số nên phản ánh các chiều chất lượng và khả năng sử dụng dữ liệu, không chỉ đếm số bản ghi. Mỗi chỉ số cần định nghĩa, công thức, phạm vi, nguồn, tần suất, owner và ngưỡng cảnh báo.

| Chỉ số | Cách tính hoặc cách hiểu | Ý nghĩa |
|---|---|---|
| Completeness rate | Số trường bắt buộc hợp lệ / tổng số trường bắt buộc theo trạng thái | Đo mức đầy đủ |
| Owner coverage | Số risk đang mở có owner hợp lệ / tổng số risk đang mở | Phát hiện risk không có trách nhiệm |
| Review timeliness | Số risk được rà soát đúng hạn / số risk đến hạn | Đo tính cập nhật |
| Validation pass rate | Số bản ghi vượt qua validation / số bản ghi được kiểm tra | Theo dõi lỗi định dạng và logic |
| Duplicate rate | Số bản ghi trùng được xác nhận / tổng số bản ghi đang mở | Phát hiện đếm trùng |
| Referential integrity rate | Số liên kết hợp lệ / tổng số liên kết được kiểm tra | Đo độ tin cậy của tham chiếu |
| Evidence coverage | Số risk cần bằng chứng có liên kết bằng chứng hợp lệ / số risk cần bằng chứng | Theo dõi khả năng truy vết |
| Overdue action rate | Số action quá hạn chưa đóng / tổng số action đang mở | Theo dõi thực thi xử lý |
| Rating rationale coverage | Số risk có căn cứ rating / số risk đã đánh giá | Đo khả năng giải thích kết quả |
| Change traceability | Số thay đổi trọng yếu có lịch sử và lý do / tổng số thay đổi trọng yếu được kiểm tra | Đo tính toàn vẹn và truy vết |

### 9.1. Ví dụ công thức completeness theo trạng thái

Giả sử có 100 risk đang ở trạng thái “Assessed”. Theo quy tắc, mỗi bản ghi cần có risk statement, category, asset/objective, risk owner, likelihood, impact, rating rationale và ngày đánh giá. Nếu 92 bản ghi có đủ toàn bộ trường bắt buộc, completeness theo bản ghi là 92%.

Có thể đo theo trường thay vì theo bản ghi, nhưng phải công bố cách tính. Nếu một bản ghi thiếu một trường quan trọng, cách đo theo trường có thể vẫn cho điểm cao dù bản ghi chưa đủ điều kiện ra quyết định. Vì vậy, nên kết hợp chỉ số theo trường và tỷ lệ bản ghi đạt toàn bộ điều kiện.

### 9.2. Không tạo động cơ làm đẹp số liệu

Nếu KPI chỉ đo tỷ lệ bản ghi đầy đủ, người dùng có thể điền giá trị giả như “N/A”, “TBD” hoặc chọn owner bất kỳ để vượt validation. Cần kiểm tra chất lượng ngữ nghĩa, xác minh mẫu và đo tỷ lệ giá trị placeholder. Mục tiêu là dữ liệu đáng tin cậy, không phải đạt một tỷ lệ đẹp trên dashboard.

## 10. Phát hiện trùng lặp và quản lý mức độ chi tiết

Hai bản ghi có thể trông giống nhau nhưng phản ánh rủi ro khác nhau; ngược lại, hai bản ghi có tên khác nhau vẫn có thể mô tả cùng một kịch bản. Phát hiện trùng lặp cần xem xét nguyên nhân, sự kiện, tài sản, hậu quả, owner và phạm vi.

### 10.1. Dấu hiệu có thể trùng

- Cùng tài sản, cùng threat event và cùng hậu quả.
- Cùng nguyên nhân và cùng nhóm mục tiêu bị ảnh hưởng.
- Bản ghi mới chỉ đổi tên hệ thống nhưng thực chất là cùng một dịch vụ hoặc cùng luồng dữ liệu.
- Một risk được tạo từ incident, một risk khác được tạo từ audit finding nhưng mô tả cùng kịch bản.
- Nhiều đơn vị tạo risk cho cùng một nền tảng dùng chung mà không phân biệt phạm vi trách nhiệm.

### 10.2. Khi nào nên tách risk?

Nên tách khi các kịch bản có nguyên nhân, hậu quả, owner, phương án xử lý hoặc tiêu chí đánh giá khác nhau đáng kể. Ví dụ, rủi ro lộ dữ liệu qua API và rủi ro mất dữ liệu do lỗi sao lưu có thể cùng liên quan một cơ sở dữ liệu nhưng cần control và treatment khác nhau.

### 10.3. Khi nào nên liên kết hoặc hợp nhất?

Nếu nhiều bản ghi mô tả cùng một kịch bản ở các đơn vị, có thể có một risk cấp tổ chức và các bản ghi con để theo dõi phạm vi địa phương. Khi hợp nhất, cần giữ ID cũ, lịch sử, owner, action và bằng chứng; không xóa mất nguồn gốc của các quyết định trước đó.

## 11. Quản lý thay đổi và lịch sử dữ liệu

Risk register thay đổi khi bối cảnh, tài sản, threat, control, đánh giá hoặc quyết định thay đổi. Một hệ thống đáng tin cậy cần giữ được ai đã thay đổi điều gì, khi nào, vì sao và ai phê duyệt.

Các thay đổi trọng yếu gồm:

- Tạo, hợp nhất, tách hoặc đóng risk.
- Thay đổi risk statement, phạm vi hoặc taxonomy.
- Thay đổi likelihood, impact, inherent hoặc residual rating.
- Thay đổi risk owner hoặc cấp phê duyệt.
- Thêm, sửa hoặc gỡ control liên quan.
- Thay đổi phương án treatment, due date hoặc trạng thái.
- Chấp nhận, gia hạn hoặc thu hồi quyết định risk acceptance.

Mỗi thay đổi trọng yếu nên lưu giá trị trước và sau, người thực hiện, thời điểm, lý do, bằng chứng và người phê duyệt nếu cần. Quyền sửa và quyền phê duyệt cần được phân tách theo mức độ nhạy cảm. Bản ghi đóng vẫn cần được lưu theo chính sách lưu giữ để phục vụ xu hướng, kiểm toán và bài học sau sự cố.

### 11.1. Quản lý phiên bản phương pháp

Nếu thang likelihood, impact, taxonomy hoặc công thức rating thay đổi, cần lưu phiên bản phương pháp và ngày hiệu lực. Khi so sánh xu hướng qua các phiên bản, tổ chức phải xác định có thể so sánh trực tiếp hay cần ánh xạ lại. Không nên trộn điểm rating được tạo theo hai phương pháp khác nhau mà không ghi rõ.

## 12. Bảo vệ dữ liệu trong risk register

Risk register có thể chứa thông tin nhạy cảm như lỗ hổng, điểm yếu hệ thống, sự cố, tài sản trọng yếu, nhà cung cấp và quyết định chấp nhận rủi ro. Vì vậy, chính sổ đăng ký cũng là tài sản cần bảo vệ.

Các yêu cầu nên gồm:

- Phân loại risk register và các trường nhạy cảm theo chính sách dữ liệu.
- Cấp quyền theo vai trò và nhu cầu công việc; giới hạn quyền xuất hoặc chia sẻ toàn bộ sổ.
- Dùng xác thực phù hợp và rà soát quyền định kỳ.
- Ghi nhật ký truy cập, thay đổi, tải xuống và xuất báo cáo.
- Bảo vệ dữ liệu khi lưu trữ, truyền tải và sao lưu.
- Quản lý bản xuất, bản chụp, tệp đính kèm và báo cáo gửi qua email.
- Quy định thời hạn lưu giữ và hủy dữ liệu theo yêu cầu.
- Kiểm soát truy cập của nhà cung cấp nếu dùng nền tảng GRC bên ngoài.

Chia sẻ báo cáo cho lãnh đạo hoặc đơn vị khác nên theo nguyên tắc cần biết. Có thể tổng hợp hoặc ẩn bớt chi tiết kỹ thuật khi người nhận không cần thông tin đó để đưa ra quyết định.

## 13. Ví dụ thực tế: cải thiện chất lượng bản ghi rủi ro phishing

Một tổ chức ghi nhận risk với tiêu đề “Phishing”. Bản ghi hiện tại chỉ có category “Cyber”, rating “High” và ghi chú “đã đào tạo nhân viên”. Không có asset, owner, mô tả hậu quả, nguồn đánh giá hoặc ngày rà soát. Ban điều hành không thể biết rủi ro ảnh hưởng dịch vụ nào, vì sao được xếp High và ai đang xử lý.

### 13.1. Chẩn đoán chất lượng dữ liệu

| Trường | Hiện trạng | Vấn đề chất lượng |
|---|---|---|
| Risk title | Phishing | Quá chung, chưa thể hiện kịch bản |
| Risk statement | Trống | Không xác định nguyên nhân, sự kiện và hậu quả |
| Asset / objective | Trống | Không biết mục tiêu hoặc tài sản bị ảnh hưởng |
| Category | Cyber | Có thể hợp lệ nhưng cần định nghĩa taxonomy |
| Likelihood / impact | Không có | Không giải thích được rating |
| Risk rating | High | Không có căn cứ hoặc phiên bản phương pháp |
| Existing controls | Đào tạo nhân viên | Không có owner, phạm vi, tần suất hoặc bằng chứng |
| Risk owner | Trống | Không có trách nhiệm cuối cùng |
| Treatment / due date | Trống | Không biết hành động hoặc thời hạn |
| Review date | Trống | Không thể biết dữ liệu còn mới không |

### 13.2. Viết lại risk statement

> Do nhân viên có thể nhận email giả mạo được thiết kế phù hợp với công việc và nhập thông tin xác thực vào trang lừa đảo, đối tượng tấn công có thể chiếm tài khoản email hoặc tài khoản nghiệp vụ, dẫn đến truy cập trái phép dữ liệu, phát tán thư nội bộ và gián đoạn hoạt động.

### 13.3. Hoàn thiện dữ liệu

Nhóm phụ trách xác định tài sản và mục tiêu liên quan, ví dụ nền tảng email, hệ thống định danh và ứng dụng nghiệp vụ. Risk owner được chỉ định theo trách nhiệm về dịch vụ hoặc quy trình. Likelihood và impact được đánh giá theo thang đo đã phê duyệt, có căn cứ từ dữ liệu phishing, kết quả diễn tập, mức độ phơi lộ và hậu quả tiềm tàng.

Các control được ghi riêng: MFA, lọc email, bảo vệ tên miền, báo cáo email đáng ngờ, giám sát đăng nhập và quy trình ứng phó. Mỗi control có control owner, phạm vi, tần suất và bằng chứng. Treatment plan xác định hành động bổ sung, action owner và due date. Ngày rà soát tiếp theo được thiết lập theo mức rủi ro.

### 13.4. Kết quả quản trị

Sau khi hoàn thiện, lãnh đạo có thể hiểu kịch bản, tài sản, hậu quả, căn cứ rating, control nào đang hoạt động, ai chịu trách nhiệm và hành động nào còn mở. Nếu rating thay đổi sau khi kiểm tra hiệu lực MFA hoặc dữ liệu sự cố mới, lịch sử thay đổi cho biết lý do và người phê duyệt. Đây là cải thiện chất lượng dữ liệu vì bản ghi trở nên có thể sử dụng và truy vết, không phải vì risk rating nhất thiết giảm.

## 14. Kế hoạch khắc phục chất lượng dữ liệu

Khi phát hiện nhiều lỗi, không nên sửa tất cả cùng lúc theo một thứ tự tùy ý. Cần ưu tiên dựa trên mức ảnh hưởng đến quyết định và độ trọng yếu của rủi ro.

### 14.1. Phân loại lỗi

- **Critical:** thiếu owner hoặc rating ở risk trọng yếu; quyết định acceptance không có phê duyệt; dữ liệu sai có thể làm báo cáo sai lệch nghiêm trọng.
- **High:** risk statement không đủ rõ; thiếu bằng chứng; tham chiếu tài sản hoặc control bị hỏng; ngày rà soát đã quá hạn.
- **Medium:** taxonomy chưa nhất quán, mô tả chưa chuẩn hóa hoặc trường ít quan trọng thiếu thông tin.
- **Low:** lỗi định dạng, cách viết hoặc trường không ảnh hưởng trực tiếp đến quyết định.

Mức độ lỗi cần được định nghĩa theo tác động thực tế và phê duyệt trong quy trình quản trị dữ liệu.

### 14.2. Quy trình remediation

1. Phát hiện và ghi nhận lỗi dữ liệu, bản ghi và quy tắc bị vi phạm.
2. Đánh giá ảnh hưởng đến báo cáo, quyết định, nghĩa vụ và risk rating.
3. Chỉ định data owner hoặc risk owner chịu trách nhiệm sửa.
4. Xác định nguồn chuẩn và bằng chứng cần dùng.
5. Sửa dữ liệu và lưu lịch sử thay đổi.
6. Kiểm tra lại quy tắc và xác nhận với owner liên quan.
7. Phân tích nguyên nhân gốc để tránh lỗi lặp lại.
8. Cập nhật quy tắc, hướng dẫn, công cụ hoặc đào tạo nếu cần.

Không nên tự động điền dữ liệu suy đoán chỉ để đóng lỗi. Nếu chưa xác định được giá trị chính xác, hãy ghi rõ chưa biết, nêu owner và thời hạn xác minh. Thông tin trung thực về bất định tốt hơn một giá trị có vẻ hoàn chỉnh nhưng sai.

## 15. Những sai lầm thường gặp

- **Đánh giá chất lượng chỉ bằng số trường đã điền:** bỏ qua tính chính xác, ngữ nghĩa và bằng chứng.
- **Dùng cùng tiêu chí completeness cho mọi trạng thái:** khiến bản nháp bị đánh giá như bản ghi đã phê duyệt.
- **Cho phép nhập tự do mọi danh mục:** tạo nhiều cách gọi cho cùng khái niệm và làm báo cáo thiếu nhất quán.
- **Không định nghĩa nguồn chuẩn:** các hệ thống khác nhau có thể ghi owner, tài sản hoặc trạng thái khác nhau.
- **Dùng rating không có rationale:** không thể giải thích vì sao risk được xếp mức đó.
- **Nhầm risk với issue hoặc control gap:** tạo bản ghi không mô tả sự kiện và hậu quả.
- **Đếm trùng cùng một kịch bản:** làm phóng đại số lượng và mức phơi nhiễm.
- **Hợp nhất quá mức:** che mất khác biệt về nguyên nhân, owner hoặc treatment.
- **Sửa dữ liệu không có audit trail:** mất khả năng truy vết và giải trình.
- **Đóng lỗi khi chỉ sửa giá trị:** không xử lý nguyên nhân khiến lỗi tái diễn.
- **Tạo KPI khuyến khích làm đẹp dữ liệu:** người dùng điền placeholder thay vì xác minh.
- **Không bảo vệ risk register:** lộ thông tin về điểm yếu, tài sản và quyết định quản trị.

## 16. Tự kiểm tra chất lượng risk register

Khi rà soát một bản ghi hoặc toàn bộ sổ đăng ký, hãy tự hỏi:

- Mỗi risk có ID duy nhất, tiêu đề và risk statement rõ ràng không?
- Kịch bản có mô tả nguyên nhân, sự kiện và hậu quả đối với mục tiêu không?
- Tài sản, dịch vụ, taxonomy và nguồn nhận diện có tham chiếu hợp lệ không?
- Likelihood, impact và rating có theo cùng phương pháp và có rationale không?
- Inherent, current và residual risk có được phân biệt theo định nghĩa thống nhất không?
- Control có owner, phạm vi, trạng thái và bằng chứng phù hợp không?
- Risk owner, action owner và người phê duyệt có được xác định đúng không?
- Treatment plan có hành động, mốc thời gian và tiêu chí hoàn thành không?
- Trạng thái có phù hợp với các trường liên quan và tiến độ thực tế không?
- Bản ghi có được rà soát đúng hạn và khi có sự kiện kích hoạt không?
- Có bản ghi trùng, liên kết hỏng hoặc dữ liệu không nhất quán không?
- Thay đổi trọng yếu có lý do, người sửa và lịch sử phê duyệt không?
- Báo cáo chất lượng có phản ánh lỗi ảnh hưởng đến quyết định và cách khắc phục không?
- Risk register có được bảo vệ theo mức độ nhạy cảm của nội dung không?

## 17. Bài tập áp dụng

Một đơn vị có ba bản ghi sau:

| Risk ID | Tiêu đề | Mô tả | Rating | Owner |
|---|---|---|---|---|
| R-101 | Rò rỉ dữ liệu | Nhân viên có thể gửi nhầm tệp khách hàng cho người nhận ngoài tổ chức | High | Trưởng bộ phận chăm sóc khách hàng |
| R-208 | Data leakage | Tệp chứa dữ liệu khách hàng có thể bị gửi nhầm ra ngoài qua email | Medium | Trưởng bộ phận chăm sóc khách hàng |
| R-315 | Email security | Email giả mạo có thể chiếm tài khoản nhân viên và truy cập CRM | High | Trống |

Hãy thực hiện:

1. Xác định những bản ghi nào có thể trùng lặp và thông tin nào cần so sánh trước khi hợp nhất.
2. Nêu lỗi chất lượng dữ liệu trong từng bản ghi theo completeness, accuracy, consistency, validity và traceability.
3. Viết lại risk statement cho R-315 theo cấu trúc nguyên nhân, sự kiện và hậu quả.
4. Đề xuất các trường bắt buộc và quy tắc validation cho trạng thái “Assessed”.
5. Xác định nguồn bằng chứng để xác minh rating và owner.
6. Đề xuất chỉ số theo dõi chất lượng của ba bản ghi và cách tránh tạo động cơ điền placeholder.
7. Mô tả cách lưu lịch sử nếu R-101 và R-208 được hợp nhất thành một risk cấp tổ chức.

Một phương án tốt cần giữ lại nguồn gốc và lịch sử, không hợp nhất chỉ dựa trên tiêu đề giống nhau, và không tự ý thay rating khi chưa có đánh giá theo phương pháp.

Chất lượng dữ liệu risk register là nền tảng của quyết định quản trị rủi ro đáng tin cậy. Khi dữ liệu đầy đủ theo trạng thái, chính xác, hợp lệ, nhất quán, cập nhật, không trùng lặp và có thể truy vết, tổ chức có thể nhìn thấy đúng các kịch bản, trách nhiệm, kiểm soát và rủi ro còn lại. Việc duy trì chất lượng cần kết hợp quy tắc hệ thống, xác nhận của owner, hiệu chuẩn chuyên môn, kiểm tra bằng chứng và cải tiến liên tục; một bản ghi chỉ thực sự có giá trị khi người ra quyết định hiểu được nó và có thể giải thích căn cứ của mình.
