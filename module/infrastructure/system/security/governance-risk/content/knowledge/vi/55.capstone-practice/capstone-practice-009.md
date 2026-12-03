# Capstone thực hành: xây dashboard quản trị rủi ro an toàn thông tin

Dashboard quản trị giúp lãnh đạo và các chủ sở hữu rủi ro nhìn thấy tình trạng rủi ro, mức độ vượt khẩu vị, tiến độ xử lý, hiệu lực kiểm soát và những quyết định cần đưa ra. Một dashboard tốt không chỉ tập hợp nhiều biểu đồ. Nó phải chuyển dữ liệu từ risk register, kế hoạch xử lý, kiểm soát, KRI và hồ sơ ngoại lệ thành thông tin nhất quán, có thể truy vết và dẫn đến hành động.

Trong chương trình SECURITY_GOVERNANCE_RISK, dashboard là một công cụ hỗ trợ toàn bộ chu trình: nhận diện tài sản và rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó, theo dõi rủi ro còn lại, báo cáo trách nhiệm và lưu bằng chứng phục vụ quyết định hoặc kiểm toán. Bài capstone này hướng dẫn xây dựng một dashboard quản trị từ yêu cầu nghiệp vụ đến mô hình dữ liệu, chỉ số, bố cục, kiểm thử và vận hành.

Tình huống, tổ chức, số liệu, ngưỡng và mã trong bài là dữ liệu giả định để thực hành. Khi triển khai thật, cần thay bằng dữ liệu đã được chủ sở hữu xác nhận, định nghĩa chỉ số và khẩu vị rủi ro đã được phê duyệt.

## 1. Mục tiêu capstone và sản phẩm bàn giao

Bạn đóng vai trò thành viên nhóm quản trị rủi ro của Công ty Minh Hải, một doanh nghiệp cung cấp nền tảng quản lý đơn hàng và chăm sóc khách hàng. Ban điều hành muốn có dashboard thống nhất để theo dõi rủi ro công nghệ, dữ liệu, nhà cung cấp và tuân thủ.

Sau bài thực hành, bạn cần tạo được:

1. Tài liệu yêu cầu dashboard, xác định người dùng và quyết định cần hỗ trợ.
2. Danh mục nguồn dữ liệu và mô hình dữ liệu có mã định danh, chủ sở hữu, thời điểm cập nhật.
3. Bộ định nghĩa KPI, KRI và quy tắc tính toán.
4. Thiết kế bố cục dashboard theo từng nhóm người dùng.
5. Bản dashboard mẫu hoặc bản mô phỏng có bộ lọc và drill-down.
6. Quy tắc kiểm tra chất lượng dữ liệu, phân quyền và bảo vệ thông tin.
7. Kịch bản kiểm thử, quy trình vận hành và mẫu báo cáo.
8. Danh sách quyết định, giả định, giới hạn và công việc còn tồn đọng.

Dashboard được xem là hoàn thành khi người dùng có thể trả lời câu hỏi quản trị bằng dữ liệu có nguồn, hiểu được giới hạn của dữ liệu và biết hành động tiếp theo thuộc về ai.

## 2. Tình huống doanh nghiệp Minh Hải

Minh Hải có khoảng 300 nhân viên, cung cấp nền tảng xử lý đơn hàng cho khách hàng doanh nghiệp. Dịch vụ chạy trên hạ tầng đám mây, tích hợp với hệ thống thanh toán, CRM và một số nhà cung cấp hỗ trợ vận hành. Công ty có các đơn vị sản phẩm, kỹ thuật, vận hành, an toàn thông tin, pháp chế, tuân thủ và chăm sóc khách hàng.

Các dữ liệu quản trị hiện nằm ở nhiều nơi:

- Risk register do bộ phận quản trị rủi ro duy trì.
- Kế hoạch xử lý rủi ro nằm trong công cụ quản lý dự án.
- Kết quả rà soát kiểm soát nằm trong thư mục của từng đơn vị.
- KRI được tổng hợp từ hệ thống giám sát, IAM, quản lý lỗ hổng và vận hành.
- Ngoại lệ bảo mật được phê duyệt qua quy trình riêng.
- Sự cố được theo dõi trong hệ thống quản lý sự cố.

Ban điều hành nhận báo cáo dạng bảng tính mỗi tháng. Các đơn vị dùng cách đặt tên và thời điểm chốt số liệu khác nhau. Có trường hợp rủi ro đã được đóng trong risk register nhưng hành động khắc phục vẫn mở; có ngoại lệ hết hạn nhưng chưa được đưa vào báo cáo; có chỉ số KRI được cập nhật chậm mà không hiển thị trạng thái dữ liệu.

Ban điều hành yêu cầu dashboard trả lời năm câu hỏi:

1. Những rủi ro nào đang đe dọa mục tiêu kinh doanh hoặc vượt khẩu vị rủi ro?
2. Mức rủi ro và xu hướng đã thay đổi ra sao so với kỳ trước?
3. Các hành động xử lý và kiểm soát trọng yếu có đang hoàn thành đúng hạn không?
4. Ngoại lệ nào sắp hết hạn hoặc cần quyết định lại?
5. Ai chịu trách nhiệm và quyết định nào cần được đưa ra?

## 3. Xác định người dùng và quyết định

Trước khi chọn biểu đồ, xác định ai sẽ sử dụng dashboard và hành động họ cần thực hiện.

| Nhóm người dùng | Câu hỏi chính | Thông tin cần thấy | Hành động |
|---|---|---|---|
| Hội đồng quản trị/ủy ban rủi ro | Rủi ro trọng yếu có nằm trong appetite không? Xu hướng nào cần chú ý? | Top risks, rủi ro vượt ngưỡng, xu hướng, tác động và quyết định đang chờ. | Giám sát, yêu cầu giải trình hoặc phê duyệt theo thẩm quyền. |
| Ban điều hành | Cần ưu tiên nguồn lực hoặc tháo gỡ vấn đề nào? | Rủi ro theo đơn vị, hành động quá hạn, phụ thuộc và ngân sách. | Phân bổ nguồn lực, điều chỉnh ưu tiên, chỉ đạo liên đơn vị. |
| Risk owner | Rủi ro của tôi thay đổi thế nào? Kế hoạch có đạt mục tiêu không? | Kịch bản, current risk, target residual risk, hành động, KRI và hạn xử lý. | Cập nhật đánh giá, thực hiện hoặc đề xuất thay đổi xử lý. |
| Control owner | Kiểm soát nào cần vận hành hoặc cung cấp bằng chứng? | Lịch kiểm soát, trạng thái thực hiện, lỗi, ngoại lệ và bằng chứng còn thiếu. | Thực hiện kiểm soát, khắc phục và cập nhật bằng chứng. |
| An toàn thông tin/vận hành | Phát hiện và kiểm soát kỹ thuật nào cần xử lý? | Tài sản, lỗ hổng, tài khoản, cảnh báo, sự cố và trạng thái kỹ thuật. | Điều tra, khắc phục, giám sát và xác minh. |
| Tuân thủ/pháp chế | Nghĩa vụ nào có khoảng trống hoặc thời hạn cần chú ý? | Nghĩa vụ, kiểm soát liên quan, trạng thái, bằng chứng và hạn. | Xác minh nghĩa vụ, tư vấn và theo dõi khắc phục. |
| Kiểm toán/assurance | Kết luận được hỗ trợ bởi bằng chứng nào? | Tiêu chí, phạm vi, nguồn, kỳ dữ liệu, lịch sử thay đổi và hồ sơ gốc. | Kiểm tra độc lập và ghi nhận phát hiện. |

Không nên dùng một trang duy nhất cho mọi vai trò. Có thể xây một mô hình dữ liệu chung và nhiều trang xem phù hợp quyền hạn, mức chi tiết và nhiệm vụ của từng nhóm.

## 4. Xác định phạm vi và nguyên tắc thiết kế

### 4.1. Phạm vi dữ liệu

Phiên bản đầu tiên của dashboard bao gồm:

- Rủi ro đang mở và rủi ro đã đóng trong kỳ báo cáo.
- Mức inherent risk, current risk và target residual risk.
- Tình trạng so với appetite và tolerance.
- Hành động xử lý, người phụ trách, hạn và tiến độ.
- Kiểm soát trọng yếu, trạng thái vận hành và kết quả kiểm tra.
- KRI, ngưỡng, giá trị hiện tại và xu hướng.
- Ngoại lệ, thời hạn và quyết định chấp nhận rủi ro.
- Sự cố trọng yếu có liên quan đến rủi ro trong phạm vi.

Các dữ liệu chi tiết như log thô, thông tin xác thực, nội dung điều tra hạn chế hoặc dữ liệu cá nhân không cần thiết không nên được đưa trực tiếp lên trang tổng quan. Dashboard có thể liên kết đến kho bằng chứng được kiểm soát quyền truy cập.

### 4.2. Nguyên tắc thiết kế

- **Một định nghĩa cho một chỉ số:** công thức, đơn vị, kỳ và nguồn phải thống nhất.
- **Hiển thị trạng thái cùng bối cảnh:** điểm số phải đi cùng mức ảnh hưởng, xu hướng và appetite.
- **Tách dữ liệu thực tế và dự kiến:** current risk không được thay bằng target residual risk chưa đạt.
- **Có khả năng truy vết:** từ số liệu tổng hợp có thể đi đến bản ghi nguồn và bằng chứng.
- **Cập nhật có trách nhiệm:** chỉ số có người sở hữu và thời điểm cập nhật rõ ràng.
- **Tối thiểu hóa dữ liệu:** chỉ hiển thị thông tin cần cho quyết định.
- **Thiết kế theo hành động:** mỗi cảnh báo cần có chủ sở hữu, ngưỡng và hướng xử lý.
- **Không tạo độ chính xác giả:** điểm định tính không được trình bày như xác suất hoặc tổn thất tiền tệ chính xác.

## 5. Lập danh mục nguồn dữ liệu

Dashboard chỉ đáng tin khi người dùng biết dữ liệu đến từ đâu, ai chịu trách nhiệm và dữ liệu mới đến mức nào.

| Nguồn | Trường dữ liệu chính | Chủ sở hữu nguồn | Nhịp cập nhật dự kiến |
|---|---|---|---|
| Risk register | Risk ID, mô tả, owner, likelihood, impact, mức rủi ro, trạng thái, ngày đánh giá. | Risk management lead | Khi có thay đổi và rà soát định kỳ. |
| Treatment plan | Action ID, Risk ID, hành động, owner, due date, trạng thái, bằng chứng hoàn thành. | Chủ sở hữu hành động/project manager | Hằng tuần hoặc khi trạng thái đổi. |
| Control register | Control ID, mục tiêu, phạm vi, owner, tần suất, kết quả vận hành và kiểm tra. | Control owner | Theo lịch kiểm soát. |
| KRI repository | KRI ID, định nghĩa, giá trị, ngưỡng, kỳ, trạng thái và nguồn. | KRI owner | Theo tần suất từng chỉ số. |
| Exception register | Exception ID, phạm vi, lý do, approver, ngày hết hạn, biện pháp bù trừ. | Security governance | Khi tạo, thay đổi và rà soát. |
| Incident system | Incident ID, loại, mức độ, thời điểm, dịch vụ và trạng thái. | Incident manager | Theo sự kiện. |
| Asset inventory | Asset ID, hệ thống, môi trường, chủ sở hữu, mức quan trọng và phân loại dữ liệu. | Asset owner/IT operations | Khi thay đổi và kiểm kê định kỳ. |

### 5.1. Ghi nhận metadata nguồn

Với mỗi nguồn, cần lưu:

- Tên hệ thống và đơn vị quản lý.
- Người liên hệ và chủ sở hữu dữ liệu.
- Cách trích xuất hoặc tích hợp.
- Định nghĩa trường và quy tắc chuyển đổi.
- Thời điểm dữ liệu được tạo, cập nhật và nạp vào dashboard.
- Tần suất dự kiến và thời gian tối đa được phép chậm.
- Quy tắc xử lý bản ghi trùng, thiếu hoặc không hợp lệ.
- Phân loại dữ liệu và quyền truy cập.

Nếu nguồn chưa có API hoặc cơ chế tích hợp, có thể bắt đầu bằng tệp chuẩn hóa được kiểm soát phiên bản. Cần xác định người tải lên, người xác nhận, kỳ dữ liệu và cách xử lý tệp sai định dạng.

## 6. Thiết kế mô hình dữ liệu

Không nên gom mọi thông tin vào một bảng phẳng nếu một rủi ro có nhiều hành động, nhiều kiểm soát và nhiều KRI. Việc nối trực tiếp các bảng quan hệ một-nhiều có thể nhân bản bản ghi và làm sai tổng số.

### 6.1. Các thực thể chính

| Thực thể | Khóa chính | Trường quan trọng |
|---|---|---|
| Risk | Risk ID | Tên, kịch bản, category, owner, likelihood, impact, score, appetite status, residual risk, status, review date. |
| Treatment Action | Action ID | Risk ID, action, owner, due date, status, completion date, evidence reference. |
| Control | Control ID | Mục tiêu, owner, phạm vi, tần suất, trạng thái, kết quả kiểm tra, evidence reference. |
| Risk-Control Link | Risk ID + Control ID | Vai trò kiểm soát, mức độ hỗ trợ và ghi chú liên quan. |
| KRI | KRI ID | Định nghĩa, đơn vị, ngưỡng, owner, tần suất, hướng tốt/xấu. |
| KRI Observation | Observation ID | KRI ID, giá trị, kỳ đo, thời điểm ghi nhận, nguồn, trạng thái chất lượng. |
| Exception | Exception ID | Risk ID hoặc Control ID, lý do, approver, start date, expiry date, compensating control. |
| Incident | Incident ID | Thời điểm, loại, mức độ, dịch vụ, trạng thái, liên kết rủi ro. |
| Asset | Asset ID | Tên, owner, hệ thống, mức quan trọng, loại dữ liệu, môi trường. |
| Snapshot | Snapshot ID | Reporting date, source timestamp, refresh timestamp, data quality status. |

### 6.2. Quan hệ dữ liệu

Một rủi ro có thể có nhiều hành động xử lý và nhiều kiểm soát. Một kiểm soát có thể hỗ trợ nhiều rủi ro. Một KRI có thể đo một điều kiện liên quan đến nhiều rủi ro. Vì vậy, cần bảng liên kết hoặc mô hình quan hệ rõ ràng thay vì nhân bản toàn bộ trường rủi ro ở mỗi dòng hành động.

~~~mermaid
erDiagram
    RISK ||--o{ TREATMENT_ACTION : has
    RISK ||--o{ RISK_CONTROL_LINK : mitigated_by
    CONTROL ||--o{ RISK_CONTROL_LINK : supports
    RISK ||--o{ EXCEPTION : may_have
    RISK ||--o{ INCIDENT_LINK : related_to
    INCIDENT ||--o{ INCIDENT_LINK : linked_to
    KRI ||--o{ KRI_OBSERVATION : measured_by
    ASSET ||--o{ RISK_ASSET_LINK : exposed_by
    RISK ||--o{ RISK_ASSET_LINK : affects
~~~

### 6.3. Trường dữ liệu bắt buộc

Một bản ghi rủi ro tối thiểu cần có:

- Risk ID duy nhất, không thay đổi khi đổi tên.
- Mô tả kịch bản có nguyên nhân, sự kiện và hậu quả.
- Risk owner và đơn vị chịu trách nhiệm.
- Category, tài sản hoặc dịch vụ liên quan.
- Likelihood, impact, phương pháp và kỳ đánh giá.
- Inherent risk và current residual risk.
- Appetite/tolerance status.
- Treatment strategy và các action liên quan.
- Ngày đánh giá gần nhất, ngày rà soát tiếp theo.
- Trạng thái, ngày đóng nếu đã đóng và lý do.

Nếu thiếu owner, ngày đánh giá hoặc mô tả kịch bản, bản ghi cần được gắn cờ chất lượng dữ liệu thay vì âm thầm loại bỏ khỏi dashboard.

## 7. Chuẩn hóa thang đo và khẩu vị rủi ro

Dashboard cần sử dụng cùng phương pháp đánh giá đã được tổ chức phê duyệt. Ví dụ dưới đây dùng thang định tính 1–5 để thực hành.

### 7.1. Likelihood

| Điểm | Mô tả minh họa |
|---|---|
| 1 – Hiếm | Khó xảy ra trong kỳ đánh giá; chưa có dấu hiệu đáng kể và điều kiện tiếp cận hạn chế. |
| 2 – Ít khả năng | Có thể xảy ra nhưng cần nhiều điều kiện; đã có kiểm soát hỗ trợ. |
| 3 – Có thể | Có kịch bản thực tế; một số điều kiện thuận lợi hoặc đã có sự kiện tương tự. |
| 4 – Có khả năng cao | Nhiều điều kiện đã tồn tại; sự kiện tương tự hoặc dấu hiệu đã được ghi nhận. |
| 5 – Gần như chắc chắn | Sự kiện đang diễn ra hoặc có khả năng rất cao trong kỳ theo tiêu chí nội bộ. |

### 7.2. Impact

| Điểm | Mô tả minh họa |
|---|---|
| 1 – Không đáng kể | Ảnh hưởng nhỏ, xử lý trong nhóm, không tác động đáng kể đến khách hàng hoặc dịch vụ. |
| 2 – Thấp | Gián đoạn hoặc sai lệch hạn chế, có phương án xử lý thông thường. |
| 3 – Trung bình | Ảnh hưởng một quy trình hoặc nhóm khách hàng; cần phối hợp nhiều đơn vị. |
| 4 – Cao | Ảnh hưởng đáng kể đến dịch vụ, dữ liệu, tài chính hoặc nghĩa vụ. |
| 5 – Rất cao | Có thể gây hậu quả nghiêm trọng đến dịch vụ thiết yếu, nhiều cá nhân, tổ chức hoặc nghĩa vụ trọng yếu. |

### 7.3. Tính điểm và phân mức

Với phương pháp minh họa:

Risk score = Likelihood × Impact

| Điểm | Mức minh họa |
|---|---|
| 1–4 | Thấp |
| 5–9 | Trung bình |
| 10–14 | Cao |
| 15–25 | Nghiêm trọng |

Điểm số là quy ước phân loại theo thang đã chọn, không phải xác suất xảy ra hoặc giá trị tổn thất tiền tệ. Không nên so sánh điểm giữa hai tổ chức nếu định nghĩa likelihood, impact và ngưỡng khác nhau.

### 7.4. Trạng thái so với appetite

Minh Hải giả định khẩu vị rủi ro quy định:

- Rủi ro nghiêm trọng luôn vượt ngưỡng và cần escalation.
- Rủi ro cao liên quan dữ liệu khách hàng hoặc dịch vụ trọng yếu phải được xem xét bởi ủy ban rủi ro.
- Rủi ro trung bình chỉ được duy trì khi có owner, kiểm soát và lịch rà soát.
- Rủi ro thấp vẫn cần theo dõi nếu có thay đổi đáng kể.

Đây là quy tắc minh họa, không phải chuẩn chung. Dashboard nên có trường appetite status được xác định theo chính sách, thay vì tự suy diễn chỉ từ màu sắc hoặc điểm tổng.

### 7.5. Phân biệt inherent và residual risk

- Inherent risk là mức rủi ro trước khi tính đến kiểm soát.
- Current residual risk là mức rủi ro hiện tại sau khi xem xét kiểm soát đang vận hành và có bằng chứng.
- Target residual risk là mức dự kiến sau khi hoàn tất kế hoạch xử lý.

Dashboard cần hiển thị riêng ba giá trị. Nếu hành động mới ở trạng thái “đang thực hiện”, không được giảm current residual risk chỉ vì kế hoạch đặt mục tiêu thấp hơn.

## 8. Xây dựng bộ KPI và KRI

Mỗi chỉ số phải có định nghĩa, công thức, đơn vị, phạm vi, nguồn, owner, tần suất, ngưỡng và hành động khi vượt ngưỡng. Chỉ số không có chủ sở hữu hoặc định nghĩa thống nhất không nên được dùng để đưa ra kết luận quản trị.

### 8.1. Chỉ số tổng quan rủi ro

| Chỉ số | Công thức minh họa | Ý nghĩa |
|---|---|---|
| Tổng rủi ro đang mở | Đếm Risk ID có status thuộc nhóm open. | Quy mô danh mục rủi ro hiện tại. |
| Rủi ro cao/nghiêm trọng | Đếm rủi ro đang mở có mức high hoặc critical theo ngưỡng đã duyệt. | Mức tập trung của rủi ro ưu tiên. |
| Rủi ro vượt appetite | Đếm rủi ro đang mở có appetite status = outside tolerance. | Số trường hợp cần escalation hoặc quyết định. |
| Rủi ro chưa được rà soát đúng hạn | Đếm rủi ro có next review date trước ngày báo cáo và chưa được cập nhật. | Chất lượng theo dõi và nguy cơ đánh giá lỗi thời. |
| Rủi ro mới trong kỳ | Đếm rủi ro được tạo trong kỳ báo cáo. | Biến động danh mục. |
| Rủi ro đóng trong kỳ | Đếm rủi ro có close date trong kỳ và đủ điều kiện đóng. | Tiến độ xử lý; cần kiểm tra điều kiện đóng. |

### 8.2. Chỉ số hành động xử lý

| Chỉ số | Công thức minh họa | Ý nghĩa |
|---|---|---|
| Tỷ lệ hành động hoàn thành | Số action hoàn thành / tổng action đến hạn hoặc thuộc phạm vi kỳ. | Tiến độ thực hiện. |
| Hành động quá hạn | Đếm action chưa hoàn thành có due date trước ngày báo cáo. | Công việc cần can thiệp. |
| Hành động không có owner | Đếm action đang mở không có người phụ trách hợp lệ. | Khoảng trống trách nhiệm. |
| Thời gian xử lý trung vị | Trung vị ngày từ ngày mở đến ngày xác nhận hoàn thành. | Tốc độ khắc phục; nên phân tích theo mức độ. |
| Tỷ lệ action được xác minh | Action hoàn thành đã có bằng chứng và được xác nhận / action được đánh dấu hoàn thành. | Chất lượng đóng công việc. |

### 8.3. Chỉ số kiểm soát

| Chỉ số | Công thức minh họa | Ý nghĩa |
|---|---|---|
| Tỷ lệ kiểm soát được kiểm tra | Kiểm soát đã kiểm tra trong kỳ / kiểm soát cần kiểm tra trong kỳ. | Độ bao phủ assurance. |
| Tỷ lệ kiểm soát hiệu quả | Kiểm soát đạt / kiểm soát đã kiểm tra hợp lệ. | Kết quả kiểm tra trong phạm vi mẫu. |
| Kiểm soát trọng yếu không đạt | Đếm kiểm soát trọng yếu có kết quả fail. | Khoảng trống cần ưu tiên. |
| Bằng chứng quá hạn | Đếm kiểm soát đến kỳ cần bằng chứng nhưng chưa có hồ sơ hợp lệ. | Nguy cơ thiếu khả năng chứng minh. |

Không nên lấy số kiểm soát đạt chia cho toàn bộ kiểm soát nếu nhiều kiểm soát chưa được kiểm tra rồi gọi kết quả đó là tỷ lệ hiệu quả. Cần báo cáo riêng độ bao phủ kiểm tra và tỷ lệ đạt trong số đã kiểm tra.

### 8.4. Chỉ số KRI

KRI theo dõi điều kiện có thể báo hiệu rủi ro tăng hoặc giảm. Ví dụ:

| KRI | Giá trị đo | Ngưỡng minh họa | Hành động khi vượt |
|---|---|---|---|
| Tài khoản đặc quyền chưa rà soát | Số tài khoản chưa được owner xác nhận | Trên 5 tài khoản | Yêu cầu rà soát, khóa tài khoản không xác định được nhu cầu theo quy trình. |
| Lỗ hổng nghiêm trọng quá hạn | Số lỗ hổng quá hạn khắc phục | Trên 0 | Escalate, đánh giá exposure và biện pháp bù trừ. |
| Tỷ lệ sao lưu thất bại | Số tác vụ thất bại / tổng tác vụ dự kiến | Trên 2% trong kỳ | Điều tra nguyên nhân và xác minh khả năng khôi phục. |
| Ngoại lệ sắp hết hạn | Số ngoại lệ hết hạn trong 30 ngày | Trên 3 | Yêu cầu quyết định gia hạn, khắc phục hoặc chấm dứt trước hạn. |
| Nhà cung cấp trọng yếu thiếu đánh giá | Số nhà cung cấp quá hạn rà soát | Trên 0 | Escalate cho vendor owner và cập nhật kế hoạch đánh giá. |

Ngưỡng phải dựa trên appetite, dữ liệu lịch sử, yêu cầu nghiệp vụ và quyết định của người có thẩm quyền. Mỗi KRI cần xác định hướng tốt/xấu; ví dụ, tỷ lệ sao lưu thành công càng cao càng tốt, còn số ngoại lệ hết hạn càng thấp càng tốt.

## 9. Ví dụ bộ dữ liệu đầu kỳ

Minh Hải chốt dữ liệu giả định tại ngày 30/11. Tổng quan danh mục:

| Chỉ số | Giá trị giả định |
|---|---:|
| Rủi ro đang mở | 24 |
| Rủi ro cao/nghiêm trọng | 6 |
| Rủi ro vượt appetite | 3 |
| Hành động xử lý đang theo dõi | 40 |
| Hành động hoàn thành | 31 |
| Hành động đang thực hiện | 6 |
| Hành động chưa bắt đầu | 3 |
| Hành động quá hạn trong 9 action chưa hoàn thành | 3 |
| Kiểm soát cần kiểm tra trong kỳ | 80 |
| Kiểm soát đã kiểm tra | 72 |
| Kiểm soát đạt trong số đã kiểm tra | 61 |
| KRI vượt ngưỡng | 2 trên 10 |
| Ngoại lệ hết hạn trong 30 ngày tới | 4 |
| Tỷ lệ bản ghi bắt buộc có đủ trường | 94% |

Từ dữ liệu trên:

- Tỷ lệ hành động hoàn thành = 31 / 40 = 77,5%.
- Tỷ lệ bao phủ kiểm tra kiểm soát = 72 / 80 = 90%.
- Tỷ lệ kiểm soát đạt trong số đã kiểm tra = 61 / 72 ≈ 84,7%.
- Tỷ lệ KRI vượt ngưỡng = 2 / 10 = 20%.

Ba tỷ lệ đầu có mẫu số khác nhau và đo các khía cạnh khác nhau. Không nên cộng hoặc lấy trung bình chúng thành một “điểm tuân thủ tổng thể” nếu chưa có phương pháp được phê duyệt.

### 9.1. Mẫu rủi ro minh họa

| Risk ID | Kịch bản tóm tắt | Likelihood | Impact | Score | Appetite status | Owner |
|---|---|---:|---:|---:|---|---|
| R-01 | Quyền truy cập kho dữ liệu khách hàng rộng hơn nhu cầu | 4 | 5 | 20 | Vượt ngưỡng | Cloud platform lead |
| R-02 | Tài khoản đặc quyền chưa được rà soát đầy đủ | 4 | 4 | 16 | Vượt ngưỡng | IAM lead |
| R-03 | Khôi phục dịch vụ trọng yếu chưa được diễn tập | 3 | 5 | 15 | Vượt ngưỡng | Service owner |
| R-04 | Đầu mối thông báo sự cố của nhà cung cấp chưa cập nhật | 3 | 3 | 9 | Trong ngưỡng có điều kiện | Vendor manager |
| R-05 | Thời hạn lưu giữ dữ liệu chưa được tự động hóa | 3 | 4 | 12 | Cần theo dõi | Data owner |
| R-06 | Phụ thuộc một nhà cung cấp cho dịch vụ tích hợp | 2 | 4 | 8 | Trong ngưỡng | Product owner |

Bảng chỉ là mẫu con gồm sáu rủi ro. Dashboard tổng thể có 24 rủi ro đang mở; không được suy ra rằng sáu dòng mẫu là toàn bộ danh mục.

## 10. Tính toán và kiểm tra chỉ số

### 10.1. Tỷ lệ hành động hoàn thành

Tỷ lệ hoàn thành cần được xác định rõ theo kỳ. Với ví dụ 40 action đang theo dõi, 31 action được xác nhận hoàn thành:

31 / 40 × 100 = 77,5%

Nếu dashboard chỉ muốn đo hành động đến hạn trong kỳ, phải lọc theo due date và nêu rõ mẫu số. Không thay đổi mẫu số giữa các tháng mà không ghi chú.

### 10.2. Hành động quá hạn

Một action được xem là quá hạn khi:

- Trạng thái chưa hoàn thành hoặc chưa được xác minh hoàn thành.
- Due date nhỏ hơn ngày chốt báo cáo.
- Không có quyết định gia hạn hợp lệ còn hiệu lực.

Không đánh dấu action hoàn thành chỉ vì người phụ trách nhập ngày hoàn thành. Cần có tiêu chí hoàn tất và bằng chứng theo yêu cầu kiểm soát.

### 10.3. Độ bao phủ và hiệu lực kiểm soát

Độ bao phủ kiểm tra = số kiểm soát đã kiểm tra / số kiểm soát cần kiểm tra trong kỳ.

Tỷ lệ đạt = số kiểm soát đạt / số kiểm soát đã kiểm tra hợp lệ.

Với ví dụ:

- Độ bao phủ = 72 / 80 = 90%.
- Tỷ lệ đạt = 61 / 72 ≈ 84,7%.

Tám kiểm soát chưa kiểm tra và mười một kiểm soát không đạt cần được trình bày riêng. Tỷ lệ đạt trong mẫu không chứng minh tất cả kiểm soát của tổ chức đều hiệu quả.

### 10.4. Trạng thái KRI

KRI nên được phân loại theo ngưỡng và hướng đo. Với chỉ số “số lỗ hổng nghiêm trọng quá hạn”, giá trị lớn hơn ngưỡng là xấu. Với “tỷ lệ sao lưu thành công”, giá trị thấp hơn ngưỡng là xấu. Không dùng chung một phép so sánh cho tất cả KRI.

Một bản ghi KRI cần có:

- Giá trị hiện tại và đơn vị.
- Ngưỡng xanh, vàng, đỏ hoặc quy tắc cảnh báo tương ứng.
- Hướng đo: tăng là tốt hay xấu.
- Kỳ đo và thời điểm cập nhật.
- Owner, nguồn và trạng thái chất lượng dữ liệu.
- Hành động được kích hoạt khi vượt ngưỡng.

## 11. Thiết kế bố cục dashboard

Dashboard có thể chia thành bốn lớp: tổng quan điều hành, danh mục rủi ro, hiệu lực xử lý/kiểm soát và chất lượng dữ liệu. Cách chia này giúp người dùng đi từ câu hỏi tổng thể đến bản ghi cần hành động.

### 11.1. Trang tổng quan điều hành

Phần đầu trang nên có các thẻ chỉ số:

- Tổng rủi ro đang mở.
- Rủi ro cao/nghiêm trọng.
- Rủi ro vượt appetite.
- Hành động quá hạn.
- KRI vượt ngưỡng.
- Ngoại lệ sắp hết hạn.

Ngay dưới thẻ chỉ số, hiển thị:

- Xu hướng rủi ro theo kỳ.
- Phân bố rủi ro theo mức độ.
- Top risks cần quyết định.
- Hành động hoặc ngoại lệ cần escalation.
- Ngày chốt dữ liệu và trạng thái cập nhật.

Không nên đưa quá nhiều thẻ lên đầu trang. Chỉ giữ các chỉ số có thể dẫn đến quyết định hoặc hành động rõ ràng.

### 11.2. Trang danh mục rủi ro

Nội dung đề xuất:

- Ma trận likelihood × impact.
- Danh sách top risks theo mức độ và appetite status.
- Phân bố theo category, đơn vị, dịch vụ và owner.
- Xu hướng rủi ro mới, tăng, giảm và đóng.
- Bộ lọc theo kỳ, đơn vị, owner, category, mức độ và trạng thái.

Khi người dùng chọn một ô trong ma trận, dashboard nên mở danh sách rủi ro tương ứng. Màu sắc cần có nhãn chữ để không phụ thuộc vào khả năng phân biệt màu.

### 11.3. Trang xử lý và kiểm soát

Nội dung đề xuất:

- Tỷ lệ hành động hoàn thành và xu hướng.
- Danh sách hành động quá hạn theo owner.
- Kiểm soát trọng yếu chưa đạt hoặc chưa được kiểm tra.
- Bằng chứng thiếu hoặc quá hạn.
- Rủi ro có target residual risk nhưng chưa có bằng chứng đạt.

### 11.4. Trang KRI và ngoại lệ

Nội dung đề xuất:

- Giá trị KRI hiện tại so với ngưỡng.
- Xu hướng KRI theo thời gian.
- KRI vượt ngưỡng và hành động đã kích hoạt.
- Ngoại lệ sắp hết hạn, đã hết hạn và cần quyết định.
- Risk owner, approver và ngày rà soát tiếp theo.

### 11.5. Trang chất lượng dữ liệu

Nội dung đề xuất:

- Tỷ lệ bản ghi có đủ trường bắt buộc.
- Số bản ghi không có owner hoặc thiếu ngày đánh giá.
- Bản ghi trùng mã hoặc liên kết gãy.
- Nguồn dữ liệu cập nhật chậm.
- Lỗi nạp dữ liệu và thời điểm refresh gần nhất.

Trang này rất quan trọng. Nếu dữ liệu chưa đủ hoặc cũ, dashboard cần hiển thị cảnh báo để người dùng không coi kết quả là đầy đủ.

## 12. Bộ lọc và khả năng drill-down

Các bộ lọc nên dùng cùng định nghĩa trên các trang liên quan:

- Kỳ báo cáo hoặc ngày chốt.
- Đơn vị nghiệp vụ.
- Risk owner.
- Risk category.
- Mức rủi ro.
- Appetite status.
- Trạng thái xử lý.
- Dịch vụ hoặc tài sản.
- Nhà cung cấp.

Drill-down nên hỗ trợ chuỗi:

1. Từ thẻ tổng quan đến nhóm rủi ro tương ứng.
2. Từ nhóm rủi ro đến danh sách Risk ID.
3. Từ Risk ID đến kịch bản, đánh giá, owner và lịch sử.
4. Từ rủi ro đến action, control, KRI, exception và incident liên quan.
5. Từ bản ghi đến bằng chứng gốc theo quyền được cấp.

Bộ lọc phải được áp dụng nhất quán. Ví dụ, khi chọn một đơn vị, tổng số rủi ro, hành động, KRI và ngoại lệ cần phản ánh cùng phạm vi hoặc giải thích rõ nếu một chỉ số có phạm vi khác.

## 13. Mẫu wireframe cho trang tổng quan

Sơ đồ dưới đây mô tả bố cục logic, không phải giao diện cố định:

~~~text
+------------------------------------------------------------------+
| DASHBOARD QUẢN TRỊ RỦI RO                         Kỳ: Tháng 11    |
| Data refreshed: 30/11 18:00 | Data quality: 94% | Scope: Prod    |
+---------------+---------------+---------------+------------------+
| Open risks    | High/Critical | Outside       | Overdue actions  |
| 24            | 6             | appetite: 3   | 3                |
+---------------+---------------+---------------+------------------+
| KRI breach: 2/10              | Exceptions due in 30 days: 4     |
+----------------------------------+-------------------------------+
| Risk trend by month              | Risk distribution             |
| [Line chart]                     | [Heat map / stacked bar]      |
+----------------------------------+-------------------------------+
| Top risks requiring attention                                    |
| Risk ID | Scenario | Owner | Current risk | Appetite | Due        |
+------------------------------------------------------------------+
| Treatment progress               | Control effectiveness         |
| [Progress chart]                 | [Coverage and pass rate]      |
+----------------------------------+-------------------------------+
| Decisions / escalations due                                      |
| Decision | Accountable | Required by | Status                    |
+------------------------------------------------------------------+
~~~

### 13.1. Quy tắc trình bày

- Tiêu đề biểu đồ phải cho biết chỉ số, đơn vị và kỳ.
- Mỗi thẻ KPI phải có định nghĩa hoặc liên kết đến định nghĩa.
- Số liệu cần có dấu thời gian cập nhật.
- Trạng thái vượt ngưỡng cần nhãn và hành động tương ứng.
- Danh sách top risks phải cho biết lý do được ưu tiên.
- Không hiển thị tên cá nhân hoặc chi tiết nhạy cảm nếu người xem không cần.
- Không dùng màu sắc làm tín hiệu duy nhất.

## 14. Xây dựng dashboard theo từng bước

### Bước 1: Thu thập yêu cầu

Phỏng vấn đại diện lãnh đạo, risk owner, control owner, vận hành, tuân thủ và kiểm toán. Ghi câu hỏi họ cần trả lời, quyết định họ có quyền đưa ra, nhịp sử dụng và mức chi tiết.

Đầu ra: danh sách người dùng, câu hỏi quản trị, yêu cầu chức năng và yêu cầu bảo mật.

### Bước 2: Kiểm kê nguồn và đánh giá chất lượng

Lập danh mục nguồn, trường dữ liệu, chủ sở hữu, tần suất, cách truy cập và hạn chế. Kiểm tra dữ liệu mẫu để phát hiện thiếu owner, mã trùng, trạng thái không chuẩn và ngày cập nhật không hợp lệ.

Đầu ra: data inventory, data dictionary và báo cáo chất lượng ban đầu.

### Bước 3: Chuẩn hóa mô hình và định nghĩa

Thống nhất mã rủi ro, trạng thái, category, thang likelihood/impact, appetite status, quy tắc action overdue và cách tính KPI/KRI. Thiết kế quan hệ để tránh nhân bản bản ghi.

Đầu ra: mô hình dữ liệu logic, từ điển dữ liệu và metric catalog.

### Bước 4: Thiết kế giao diện và luồng xem

Phác thảo trang tổng quan, trang rủi ro, trang hành động/kiểm soát, trang KRI/ngoại lệ và trang chất lượng dữ liệu. Xác định bộ lọc, drill-down, phân quyền và nơi liên kết bằng chứng.

Đầu ra: wireframe, user story và quyền truy cập dự kiến.

### Bước 5: Tạo pipeline dữ liệu

Nạp dữ liệu từ nguồn, chuẩn hóa, kiểm tra, ghi thời điểm cập nhật và lưu lỗi. Tạo snapshot theo kỳ để có thể so sánh xu hướng và tái lập báo cáo đã phát hành.

Đầu ra: luồng nạp dữ liệu, log lỗi, lịch refresh và snapshot.

### Bước 6: Xây chỉ số và biểu đồ

Tính toán KPI/KRI từ dữ liệu đã chuẩn hóa. Kiểm tra từng chỉ số bằng các bản ghi mẫu và phép tính độc lập. Chỉ sau khi số liệu được đối chiếu mới đưa lên dashboard chính thức.

Đầu ra: metric layer, biểu đồ, bộ lọc và drill-down.

### Bước 7: Kiểm thử với người dùng

Đưa dashboard cho người dùng đại diện thực hiện các nhiệm vụ thật: tìm rủi ro vượt appetite, xác định action quá hạn, xem KRI vượt ngưỡng, kiểm tra bằng chứng và chuẩn bị quyết định.

Đầu ra: kết quả kiểm thử người dùng, vấn đề và thay đổi cần xử lý.

### Bước 8: Phê duyệt và vận hành

Chủ sở hữu dữ liệu xác nhận nguồn; chủ sở hữu chỉ số xác nhận định nghĩa; người quản lý phê duyệt quyền; lãnh đạo xác nhận dashboard đáp ứng nhu cầu quản trị. Sau khi phát hành, theo dõi chất lượng và phản hồi.

Đầu ra: biên bản phê duyệt, runbook, lịch vận hành và người hỗ trợ.

## 15. Quản lý chất lượng dữ liệu

Dashboard có thể hiển thị đẹp nhưng vẫn dẫn đến quyết định sai nếu dữ liệu sai, cũ hoặc thiếu. Chất lượng dữ liệu phải là một phần của thiết kế.

### 15.1. Các chiều chất lượng

| Chiều | Câu hỏi kiểm tra | Ví dụ lỗi |
|---|---|---|
| Đầy đủ | Trường bắt buộc có giá trị không? | Risk chưa có owner hoặc review date. |
| Chính xác | Giá trị có phản ánh nguồn và thực tế không? | Score không khớp likelihood × impact theo phương pháp đã duyệt. |
| Nhất quán | Các hệ thống có dùng cùng định nghĩa không? | Hai nguồn dùng trạng thái “closed” với ý nghĩa khác nhau. |
| Hợp lệ | Giá trị có thuộc miền cho phép không? | Likelihood bằng 7 trong thang 1–5. |
| Duy nhất | Có bản ghi trùng không? | Hai Risk ID khác nhau mô tả cùng một kịch bản nhưng chưa được phân biệt. |
| Kịp thời | Dữ liệu có được cập nhật đúng nhịp không? | KRI tháng hiện tại vẫn hiển thị giá trị tháng trước. |
| Có thể truy vết | Có biết nguồn và lịch sử thay đổi không? | Số liệu đã sửa nhưng không có người và thời điểm cập nhật. |

### 15.2. Quy tắc kiểm tra tự động

Một số kiểm tra có thể thực hiện trước khi dữ liệu được công bố:

- Risk ID, Action ID, Control ID và KRI ID không rỗng và không trùng.
- Likelihood và impact nằm trong thang được phép.
- Risk owner, action owner và control owner tồn tại trong danh mục người dùng hợp lệ.
- Action hoàn thành phải có completion date và bằng chứng nếu quy trình yêu cầu.
- Risk đóng phải có close date và lý do đóng.
- Exception đang hiệu lực phải có approver và expiry date.
- KRI observation phải có kỳ đo, đơn vị và source timestamp.
- Ngày refresh không vượt quá ngưỡng stale data được quy định.
- Các liên kết Risk–Action–Control phải trỏ đến bản ghi tồn tại.

### 15.3. Hiển thị dữ liệu thiếu hoặc cũ

Không thay giá trị thiếu bằng 0 nếu 0 có ý nghĩa nghiệp vụ. Ví dụ, không có KRI observation không có nghĩa KRI bằng 0; có thể là chưa đo hoặc lỗi nạp dữ liệu.

Dashboard cần phân biệt:

- Không có dữ liệu.
- Chưa đến kỳ đo.
- Nguồn cập nhật trễ.
- Lỗi nạp hoặc kiểm tra dữ liệu.
- Không áp dụng cho phạm vi.

Nếu dữ liệu trọng yếu quá cũ, cần hiển thị cảnh báo và giới hạn việc sử dụng chỉ số trong quyết định cho đến khi được xác minh.

## 16. Phân quyền và bảo vệ dashboard

Dashboard tập trung thông tin rủi ro, điểm yếu, sự cố và phụ thuộc của tổ chức. Vì vậy, quyền xem cần được thiết kế theo vai trò và nhu cầu công việc.

### 16.1. Nguyên tắc phân quyền

- Người dùng chỉ xem dữ liệu cần cho nhiệm vụ.
- Chủ sở hữu rủi ro có thể cập nhật bản ghi thuộc phạm vi được giao.
- Chủ sở hữu kiểm soát có thể cập nhật kết quả kiểm soát và bằng chứng liên quan.
- Lãnh đạo xem dữ liệu tổng hợp theo phạm vi được ủy quyền.
- Kiểm toán có quyền đọc bằng chứng theo kế hoạch và phạm vi được phê duyệt.
- Quản trị dashboard không mặc nhiên có quyền quyết định rủi ro hoặc sửa dữ liệu nghiệp vụ.

### 16.2. Bảo vệ dữ liệu và lịch sử

Dashboard nên:

- Dùng xác thực và phân quyền theo cơ chế của tổ chức.
- Ghi log truy cập, xuất dữ liệu, thay đổi cấu hình và thao tác cập nhật.
- Bảo vệ dữ liệu truyền và lưu theo yêu cầu nội bộ.
- Hạn chế tải xuống tệp chứa chi tiết nhạy cảm.
- Ẩn hoặc tổng hợp dữ liệu cá nhân khi không cần định danh.
- Có thời hạn lưu cho snapshot và log.
- Có quy trình thu hồi quyền khi nhân viên chuyển vai trò hoặc nghỉ việc.

Nếu người dùng có thể xuất báo cáo, cần áp dụng cùng quy tắc phân quyền cho tệp xuất. Việc tải một bảng tổng hợp ra ngoài dashboard không được làm mất kiểm soát bảo mật.

## 17. Kiểm thử dashboard

Kiểm thử cần xác nhận cả phép tính, dữ liệu, quyền và khả năng sử dụng. Không chỉ kiểm tra dashboard mở được hoặc biểu đồ hiển thị.

### 17.1. Kiểm thử tính đúng của chỉ số

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T-01 | Risk có likelihood 4, impact 5. | Score = 20 theo quy tắc minh họa. |
| T-02 | Action chưa hoàn thành có due date trước ngày báo cáo. | Action được tính vào overdue. |
| T-03 | Action đã hoàn thành và có bằng chứng hợp lệ. | Không được tính vào overdue; được tính hoàn thành theo định nghĩa. |
| T-04 | Control chưa được kiểm tra trong kỳ. | Không được tính là pass hoặc fail; hiển thị chưa kiểm tra. |
| T-05 | KRI có hướng đo “càng thấp càng tốt” và vượt ngưỡng trên. | Trạng thái cảnh báo được xác định đúng theo hướng đo. |
| T-06 | Exception hết hạn trước ngày báo cáo. | Hiển thị hết hạn, trừ khi có quyết định gia hạn hợp lệ. |
| T-07 | Risk thiếu owner. | Bản ghi xuất hiện trong cảnh báo chất lượng dữ liệu. |
| T-08 | Nguồn KRI không cập nhật đúng hạn. | Hiển thị stale data hoặc trạng thái không sẵn sàng. |

### 17.2. Kiểm thử đối soát

Chọn một kỳ báo cáo và đối chiếu:

1. Tổng số Risk ID trên dashboard với risk register sau khi áp dụng cùng bộ lọc.
2. Tổng action với treatment plan, kiểm tra không bị nhân bản do quan hệ một-nhiều.
3. Số kiểm soát đã kiểm tra với báo cáo assurance.
4. Giá trị KRI với nguồn đo và công thức.
5. Số exception sắp hết hạn với exception register.
6. Ngày refresh với thời điểm nguồn được cập nhật.

Mọi chênh lệch cần có giải thích, ví dụ khác thời điểm chốt, khác phạm vi hoặc bản ghi bị loại theo quy tắc. Không sửa số liệu nguồn chỉ để làm cho dashboard khớp.

### 17.3. Kiểm thử quyền

- Người dùng không thuộc đơn vị không xem được dữ liệu hạn chế của đơn vị đó.
- Risk owner chỉ cập nhật được rủi ro được giao.
- Control owner không thể tự phê duyệt ngoại lệ vượt thẩm quyền.
- Người chỉ có quyền xem không thể sửa dữ liệu.
- Tệp xuất không chứa dữ liệu ngoài phạm vi quyền.
- Người đã bị thu hồi quyền không còn truy cập được.

### 17.4. Kiểm thử khả năng sử dụng

Yêu cầu người dùng thực hiện các tác vụ:

- Xác định ba rủi ro vượt appetite.
- Tìm hành động quá hạn theo owner.
- Xác định KRI cần escalation.
- Xem ngoại lệ sẽ hết hạn trong 30 ngày.
- Truy đến bằng chứng của một kiểm soát.
- Xác định dữ liệu nào chưa cập nhật.

Ghi nhận thời gian, lỗi thao tác, câu hỏi người dùng không trả lời được và nội dung cần cải thiện. Một dashboard có nhiều thông tin nhưng người dùng không tìm được hành động cần thiết thì chưa đạt mục tiêu.

## 18. Quy trình vận hành và cập nhật dashboard

Sau khi phát hành, cần có quy trình để dashboard duy trì độ tin cậy.

### 18.1. Chu kỳ vận hành minh họa

| Tần suất | Hoạt động | Người chịu trách nhiệm |
|---|---|---|
| Hằng ngày | Kiểm tra lỗi nạp dữ liệu và cảnh báo nguồn trọng yếu bị gián đoạn. | Data/dashboard operator |
| Hằng tuần | Rà soát action quá hạn, KRI vượt ngưỡng và ngoại lệ gần hết hạn. | Risk coordinator |
| Hằng tháng | Chốt snapshot, đối soát chỉ số và phát hành báo cáo quản trị. | Compliance/risk lead |
| Hằng quý | Rà soát định nghĩa, owner, ngưỡng và nhu cầu người dùng. | Risk committee và metric owners |
| Theo sự kiện | Cập nhật khi có sự cố trọng yếu, thay đổi hệ thống hoặc thay đổi appetite. | Owner liên quan |

### 18.2. Quy trình chốt báo cáo

1. Công bố ngày và giờ chốt dữ liệu.
2. Xác nhận nguồn đã cập nhật hoặc ghi nhận nguồn trễ.
3. Chạy kiểm tra chất lượng và xử lý lỗi.
4. Chủ sở hữu chỉ số xác nhận các giá trị trọng yếu.
5. Tạo snapshot có reporting date và source timestamp.
6. Rà soát top risks, KRI breach, action overdue và exception expiry.
7. Phê duyệt báo cáo theo thẩm quyền.
8. Phát hành cho đúng nhóm người nhận và lưu phiên bản.
9. Theo dõi quyết định và hành động phát sinh từ báo cáo.

### 18.3. Xử lý lỗi dữ liệu

Khi nguồn không cập nhật hoặc số liệu bất thường:

- Gắn cờ dữ liệu và xác định phạm vi bị ảnh hưởng.
- Thông báo owner nguồn và dashboard operator.
- Không tự điền giá trị giả định để biểu đồ trông đầy đủ.
- Nếu cần báo cáo khẩn, nêu rõ giới hạn dữ liệu và kỳ bị ảnh hưởng.
- Khôi phục từ nguồn hoặc snapshot hợp lệ theo quy trình.
- Lưu lỗi, nguyên nhân, cách xử lý và xác nhận sau khắc phục.

## 19. Kế hoạch triển khai theo giai đoạn

Một dashboard quản trị không cần xây toàn bộ chức năng trong lần đầu. Minh Hải chia triển khai thành ba giai đoạn.

| Giai đoạn | Phạm vi | Đầu ra |
|---|---|---|
| MVP | Risk register, appetite status, action overdue, KRI cơ bản, snapshot và trang tổng quan. | Dashboard đầu tiên có số liệu đối soát và quyền xem. |
| Mở rộng | Control effectiveness, exception, incident link, drill-down và trang chất lượng dữ liệu. | Dashboard hỗ trợ quản trị sâu và assurance. |
| Tối ưu | Tự động hóa nguồn, xu hướng dài hạn, cảnh báo, phân tích theo đơn vị và tích hợp workflow. | Giảm thao tác thủ công, tăng khả năng phát hiện và theo dõi. |

Mỗi giai đoạn cần có tiêu chí chấp nhận. Không nên đưa thêm nguồn dữ liệu mới trước khi đã xác định chủ sở hữu, định nghĩa và cách kiểm tra chất lượng.

### 19.1. Điều kiện nghiệm thu MVP

- Tất cả chỉ số trọng yếu có định nghĩa, nguồn và owner.
- Tổng số rủi ro và hành động đối soát với nguồn trong sai số được giải thích.
- Không có bản ghi bị nhân đôi do mô hình quan hệ.
- Rủi ro vượt appetite và action overdue hiển thị đúng.
- Dữ liệu thiếu hoặc cũ được gắn cờ.
- Quyền xem và xuất dữ liệu được kiểm thử.
- Người dùng đại diện hoàn thành các tác vụ chính.
- Có runbook, người hỗ trợ và lịch cập nhật.

## 20. Các lỗi thiết kế dashboard thường gặp

**Quá nhiều biểu đồ nhưng không có quyết định.** Người dùng thấy nhiều số liệu nhưng không biết cần làm gì. Hãy gắn mỗi chỉ số trọng yếu với ngưỡng và hành động.

**Dùng một điểm tổng hợp cho mọi rủi ro.** Điểm ordinal không phải phép đo tiền tệ. Tổng hoặc trung bình điểm có thể che khuất một rủi ro tác động rất cao.

**Gộp inherent và residual risk.** Người đọc không biết kiểm soát đã giảm rủi ro hay chưa. Cần hiển thị rõ từng trạng thái.

**Tính tỷ lệ trên mẫu số không ổn định.** Tỷ lệ có thể thay đổi do phạm vi hoặc kỳ dữ liệu, không phải do kiểm soát tốt hơn. Luôn nêu mẫu số và quy tắc lọc.

**Coi dữ liệu thiếu là bằng không.** Không có bản ghi KRI không có nghĩa không có rủi ro. Cần trạng thái riêng cho missing, stale và not applicable.

**Đếm trùng do nối bảng.** Một risk có nhiều action và control có thể làm số risk bị nhân bản. Cần mô hình quan hệ và phép đếm theo ID duy nhất.

**Không có chủ sở hữu dữ liệu.** Khi số liệu sai, không ai chịu trách nhiệm sửa. Mỗi nguồn và chỉ số cần owner.

**Không kiểm soát dữ liệu xuất.** Người dùng có thể tải tệp vượt quyền hoặc chia sẻ ra ngoài. Áp dụng quyền và phân loại cho cả bản xuất.

**Không lưu snapshot.** Khi chỉ số thay đổi, không thể tái lập báo cáo kỳ trước. Cần lưu thời điểm chốt và phiên bản.

**Không kiểm tra hành vi người dùng.** Dashboard có thể đúng về kỹ thuật nhưng không hỗ trợ được tác vụ thực tế. Cần kiểm thử với người dùng đại diện.

## 21. Bộ hồ sơ capstone cần nộp

Học viên hoàn thành bài thực hành cần chuẩn bị bộ hồ sơ sau:

| Mã | Sản phẩm | Nội dung tối thiểu |
|---|---|---|
| D-01 | Dashboard requirements | Nhóm người dùng, câu hỏi, quyết định, phạm vi và yêu cầu bảo mật. |
| D-02 | Data inventory | Nguồn, trường, owner, tần suất, timestamp và giới hạn. |
| D-03 | Data dictionary | Định nghĩa trường, kiểu dữ liệu, giá trị hợp lệ và quan hệ. |
| D-04 | Metric catalog | KPI/KRI, công thức, mẫu số, ngưỡng, owner và hành động. |
| D-05 | Data model | Thực thể, khóa, quan hệ và quy tắc chống nhân bản. |
| D-06 | Wireframe | Trang tổng quan, rủi ro, xử lý/kiểm soát, KRI/ngoại lệ và chất lượng dữ liệu. |
| D-07 | Dashboard prototype | Biểu đồ, bộ lọc, drill-down và trạng thái dữ liệu. |
| D-08 | Test evidence | Kết quả tính toán, đối soát, phân quyền và usability test. |
| D-09 | Operating runbook | Lịch refresh, chốt dữ liệu, xử lý lỗi và người hỗ trợ. |
| D-10 | Management note | Tóm tắt phát hiện, giới hạn, xu hướng và quyết định cần có. |

Nếu chưa có công cụ BI, có thể nộp wireframe và bảng tính mẫu với công thức được ghi rõ. Tuy nhiên, cần mô tả cách triển khai phân quyền, refresh và drill-down trong phiên bản vận hành.

## 22. Thang đánh giá capstone

| Tiêu chí | Trọng số | Mức đạt |
|---|---:|---|
| Hiểu người dùng và quyết định | 10% | Dashboard phản ánh nhu cầu từng nhóm và hành động cần hỗ trợ. |
| Phạm vi và nguồn dữ liệu | 10% | Nguồn, owner, timestamp và giới hạn được xác định. |
| Mô hình dữ liệu | 15% | Khóa và quan hệ đúng, không nhân bản số liệu. |
| Định nghĩa KPI/KRI | 15% | Công thức, mẫu số, ngưỡng, hướng đo và owner rõ ràng. |
| Thiết kế dashboard | 15% | Bố cục dễ hiểu, có lọc, drill-down và thứ tự ưu tiên. |
| Chất lượng và truy vết | 10% | Có kiểm tra dữ liệu, snapshot, lineage và xử lý lỗi. |
| Phân quyền và bảo vệ | 10% | Quyền phù hợp, log và bảo vệ dữ liệu xuất. |
| Kiểm thử và vận hành | 10% | Có test case, đối soát, runbook và lịch cập nhật. |
| Trình bày quyết định | 5% | Có thông điệp quản trị nêu tác động và quyết định cụ thể. |
| **Tổng** | **100%** | |

Gợi ý mức đánh giá:

- 90–100%: sẵn sàng trình bày cho hội đồng, chỉ còn cải tiến nhỏ.
- 75–89%: đáp ứng phần lớn yêu cầu, còn một số khoảng trống cần khắc phục.
- 60–74%: có mô hình cơ bản nhưng cần cải thiện dữ liệu, chỉ số hoặc kiểm thử.
- Dưới 60%: cần làm lại các phần nền tảng trước khi nghiệm thu.

Người đánh giá cần nêu bằng chứng cho điểm số. Không chấm cao chỉ vì giao diện đẹp nếu công thức hoặc dữ liệu chưa đáng tin cậy.

## 23. Bài tập mở rộng

Sau khi hoàn thành MVP, hãy thực hiện các bài tập sau:

1. Thêm trang theo dõi rủi ro nhà cung cấp và liên kết với hợp đồng, kỳ đánh giá, sự cố.
2. Thêm chỉ số về quyền riêng tư, chẳng hạn yêu cầu cá nhân quá hạn hoặc hoạt động xử lý chưa có owner.
3. Thiết kế cảnh báo khi KRI vượt ngưỡng liên tiếp hai kỳ.
4. Thêm lịch sử thay đổi likelihood, impact và appetite status.
5. Thiết kế chế độ xem riêng cho kiểm toán với bằng chứng và lịch sử xác nhận.
6. Thử mô phỏng nguồn KRI ngừng cập nhật và mô tả cách dashboard cảnh báo.
7. Xây quy tắc phát hiện rủi ro đóng nhưng action hoặc exception liên quan vẫn mở.
8. So sánh báo cáo theo đơn vị nhưng bảo đảm cùng định nghĩa và kỳ dữ liệu.

## 24. Câu hỏi thảo luận và tự đánh giá

1. Vì sao dashboard cần bắt đầu từ quyết định của người dùng thay vì từ biểu đồ?
2. Nếu một Risk có năm Action và ba Control, mô hình dữ liệu cần làm gì để không đếm Risk tám lần?
3. Vì sao current residual risk không được giảm ngay khi action chuyển sang “đang thực hiện”?
4. Tỷ lệ kiểm soát đạt 84,7% có ý nghĩa gì khi độ bao phủ kiểm tra chỉ là 90%?
5. Một KRI không có observation trong kỳ nên hiển thị giá trị 0 hay trạng thái dữ liệu thiếu? Vì sao?
6. Làm thế nào để người đọc biết số liệu đã cũ và không nên dùng để ra quyết định?
7. Vì sao dashboard cho hội đồng quản trị và nhóm kỹ thuật cần mức chi tiết khác nhau?
8. Những trường nào cần có để truy vết một số liệu tổng hợp về Risk ID và bằng chứng?
9. Khi nào nên lưu snapshot và vì sao cần giữ reporting date cùng source timestamp?
10. Nếu dashboard cho thấy action hoàn thành nhưng kiểm soát vẫn fail, cần kiểm tra những gì?

## 25. Kết luận

Dashboard quản trị rủi ro có giá trị khi dữ liệu phản ánh đúng thực trạng, chỉ số có định nghĩa nhất quán, người dùng nhìn thấy vấn đề thuộc trách nhiệm của mình và quyết định có thể truy vết. Việc xây dashboard cần kết hợp quản trị dữ liệu, phương pháp đánh giá rủi ro, thiết kế kiểm soát, phân quyền, kiểm thử và vận hành.

Capstone đã đi qua chuỗi công việc từ xác định người dùng, nguồn dữ liệu và mô hình quan hệ đến KPI/KRI, bố cục, drill-down, chất lượng dữ liệu, bảo mật, kiểm thử và runbook. Khi triển khai trong tổ chức, hãy bắt đầu bằng phạm vi vừa đủ, xác nhận số liệu với chủ sở hữu, công bố giới hạn và mở rộng theo nhu cầu đã được chứng minh. Dashboard khi đó trở thành công cụ hỗ trợ quyết định và trách nhiệm giải trình trong chương trình quản trị rủi ro an toàn thông tin.
