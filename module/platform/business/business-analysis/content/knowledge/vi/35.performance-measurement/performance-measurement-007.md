# Thiết kế dữ liệu cần thu thập trong giải pháp mới

Một giải pháp có thể hỗ trợ người dùng làm việc nhưng chưa cung cấp đủ dữ liệu để đánh giá kết quả. Nếu chỉ lưu cấp duyệt hiện tại, nhóm không biết phiếu từng đi sai cấp. Nếu chỉ có ngày tạo và ngày cập nhật, nhóm không biết lúc nào phiếu vào hàng đợi hoặc người duyệt thực sự bắt đầu xem xét. Đến khi cần đo hiệu quả sau thay đổi, những thông tin chưa từng được ghi có thể không khôi phục được đáng tin cậy.

Thiết kế dữ liệu đo lường cần bắt đầu cùng lúc với yêu cầu và thiết kế giải pháp. BA làm rõ **câu hỏi cần trả lời, sự kiện cần nhận biết, trường cần lưu, nguồn có thẩm quyền và bằng chứng về chất lượng**. Nhóm kỹ thuật lựa chọn cách thu thập/lưu/truy xuất phù hợp; việc có nhiều log không tự chứng minh đã có đúng dữ liệu nghiệp vụ.

Bài học thuộc chương **Chỉ số và đo lường** của BUSINESS_ANALYSIS, nối mục tiêu kinh doanh, quy trình, quy tắc, đặc tả và đối soát với đánh giá sau thay đổi. Các mã, mô hình dữ liệu, sự kiện, vai trò và bộ quan sát bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có dữ liệu thật được thu thập, một kiến trúc được triển khai hoặc một báo cáo vận hành thực tế được xác nhận trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chuyển câu hỏi kết quả kinh doanh thành nhu cầu dữ liệu có nguồn và cách kiểm chứng.
- Phân biệt dữ liệu tác nghiệp, dữ liệu lịch sử, sự kiện đo lường và log kỹ thuật.
- Định nghĩa một sự kiện đủ rõ về điều kiện phát sinh, thời điểm, đối tượng và ý nghĩa nghiệp vụ.
- Chọn trường tối thiểu cần cho phép đo, phân đoạn, truy vết và kiểm tra chất lượng.
- Bảo toàn mốc/phân công ban đầu, phiên bản quy tắc và lịch sử sửa.
- Thiết kế cách nhận biết chưa xảy ra, chưa thu được, bị trùng, đến muộn hoặc đã được hiệu chỉnh.
- Giao trách nhiệm dữ liệu và tiêu chí kiểm chứng trước khi dùng số liệu để quyết định.

## 2. Bắt đầu từ câu hỏi, không từ danh sách mọi thứ có thể ghi

Một kế hoạch “lưu tất cả thao tác để phân tích sau” có thể tạo nhiều dữ liệu nhưng vẫn thiếu nghĩa. Sự kiện mở trang không cho biết người duyệt bắt đầu xem xét; một dòng lỗi không có mã phiếu không nối được với công việc; số tiền hiện tại không giải thích được cấp đã chọn trước khi tiền thay đổi.

Với mỗi câu hỏi, làm rõ năm điểm:

1. Kết quả hoặc quyết định nào cần được đánh giá?
2. Đối tượng nào được đếm và điều kiện để thuộc nhóm là gì?
3. Điều gì phải được quan sát tại thời điểm nó xảy ra?
4. Nguồn nào có quyền xác nhận dữ kiện đó?
5. Làm sao phát hiện dữ liệu chưa đủ hoặc không đúng nghĩa?

Ví dụ, câu hỏi “sai cấp có giảm không?” cần cấp kỳ vọng theo dữ kiện/quy tắc và cấp thực ở lần phân công đầu. Một báo cáo chỉ có cấp hiện tại sau sửa không thể trả lời đúng, dù dữ liệu hiện tại được lưu rất đầy đủ.

Không phải mọi câu hỏi phải dẫn đến một trường mới. Có thể dùng dữ liệu tác nghiệp/lịch sử đã đáng tin cậy hoặc một quan hệ ánh xạ có quản lý. Cần chứng minh dữ liệu đó có đúng nghĩa, đúng mốc và đủ phạm vi, thay vì mặc định tên trường giống nhu cầu là dùng được.

## 3. Tình huống xuyên suốt và điều bắt buộc

### 3.1. Quy tắc nghiệp vụ

Quy trình duyệt phiếu dùng đồng Việt Nam:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để biến thành hợp lệ.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không phải quyết định đã duyệt. Đúng cấp chưa chứng minh một cá nhân có quyền với phiếu; phạm vi đơn vị, danh tính và ủy quyền cần nguồn/quy tắc riêng nếu nằm trong phạm vi triển khai. Không tự suy chính sách quyền chi tiết từ ngưỡng tiền.

Ví dụ, 0, số âm và 1,5 đồng không qua kiểm tra tiền. Tiền 19.999.999 đồng thiếu chứng từ vẫn cần bổ sung trước chọn cấp. Tiền 20.000.000 đồng đủ chứng từ chọn giám đốc. Dấu chấm tách hàng nghìn, 1,5 biểu diễn số thập phân; cách chuẩn hóa chuỗi nhập cần được đặc tả theo kênh thực tế.

### 3.2. Mục đích đo trong mô hình học tập

Giả định nhóm muốn trả lời:

- **Q1:** phiếu đủ điều kiện phải chờ bao lâu từ lúc vào hàng đợi đến khi thực sự được xem xét?
- **Q2:** có bao nhiêu phiếu đủ điều kiện bị chọn sai cấp ở lần đầu, dù sau đó đã sửa?
- **Q3:** có phiếu không đủ điều kiện vẫn được chọn cấp hoặc phân công không?
- **Q4:** còn bao nhiêu phiếu chưa bắt đầu, phiếu nào chờ lâu và dữ liệu nào chưa đủ để tính?
- **Q5:** có thể giải thích khác biệt theo đơn vị/cấp và truy lại nguồn khi có nghi ngờ số liệu không?

Đây là các câu hỏi được làm rõ cho bài, chưa là một quyết định dự án thật. Không có ngưỡng chờ hoặc dữ liệu trước thay đổi để kết luận một kết quả đã cải thiện hay đạt mục tiêu định lượng.

### 3.3. Phạm vi và giả định dữ liệu

Bài dùng mã phiếu duy nhất trong một hệ thống nguồn giả lập PH-APP. Mã sự kiện duy nhất trong namespace PH-APP và ổn định nếu cùng sự kiện được gửi lại sang hệ thống báo cáo. Một lần truyền có thể có mã riêng, nhưng không tạo thêm sự kiện nghiệp vụ.

Trong bộ mẫu, mỗi phiếu có giá trị tiền và trạng thái chứng từ xác định ở lần phân công đầu; không có thay đổi các giá trị đó trong cửa sổ quan sát. Thiết kế thật vẫn cần xử lý thay đổi đầu vào, phiên bản và các trường hợp ngoại lệ.

Các ca hoàn tiền, Fit-Gap CRM, lựa chọn nhà cung cấp và sự kiện giao hàng là các tình huống độc lập. Khi dùng ví dụ ở mục riêng, không ghép chúng vào phiếu, mẫu số hoặc quy tắc cấp duyệt của ca này.

## 4. Nối câu hỏi với chỉ số và bằng chứng dữ liệu

| Câu hỏi | Định nghĩa kết quả cần giữ | Dữ liệu tối thiểu cần có |
|---|---|---|
| Q1 — chờ bắt đầu | Mốc thực bắt đầu xem xét trừ mốc phân công ban đầu vào hàng đợi | Khóa phiếu, phân công đầu, mốc đầu, sự kiện bắt đầu thực và chất lượng mốc |
| Q2 — sai cấp ban đầu | Số phiếu đủ điều kiện chọn sai cấp lần đầu / số phiếu đủ điều kiện đã phân công lần đầu | Điều kiện đầu vào ở lần đầu, cấp kỳ vọng/quy tắc, cấp thực ban đầu, lịch sử sửa |
| Q3 — lỗi kiểm soát đầu vào | Số phiếu chưa đủ điều kiện vẫn bị chọn/tạo cấp hoặc phân công | Kết quả kiểm tra tiền, chứng từ, thứ tự và tác động chọn cấp/phân công |
| Q4 — nhóm còn chờ/thiếu dữ liệu | Tách chưa bắt đầu, đã bắt đầu đủ mốc, đã bắt đầu thiếu mốc và trạng thái chưa xác định khi có | Nguồn trạng thái, thời điểm chốt, mốc đầu, cờ chất lượng có căn cứ |
| Q5 — phân đoạn/truy vết | Tính lại theo nhóm có nghĩa và quay về nguồn từng đối tượng | Đơn vị tại mốc đã chốt, cấp kỳ vọng, phiên bản, khóa nối và dữ liệu hiệu chỉnh |

### Định nghĩa cần được xác nhận cùng dữ liệu

    Chờ = mốc thực sự bắt đầu xem xét − mốc phân công ban đầu

    Sai cấp ban đầu = số mã phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số mã phiếu đủ điều kiện đã phân công lần đầu

Đếm theo mã phiếu duy nhất trong cùng nhóm/cửa sổ. Sửa cấp không xóa lỗi hoặc đặt lại mốc chờ. Phiếu tiền không hợp lệ hoặc thiếu chứng từ vẫn bị phân công được báo riêng, không làm loãng mẫu số sai cấp.

Chưa bắt đầu tại mốc chốt: báo số lượng và tuổi chờ tính đến mốc đó. Đã bắt đầu nhưng thiếu mốc: báo thiếu dữ liệu, không biến thành chưa bắt đầu hoặc không phút. Không dùng thời điểm hoàn tất thay bắt đầu. Mẫu số bằng không là chưa xác định.

Nếu cần đo toàn hành trình từ lúc người lập yêu cầu, phải ghi riêng mốc tạo/gửi, các đoạn sửa/bổ sung và kết thúc phù hợp. Thời gian bổ sung trước đủ điều kiện không được âm thầm gộp vào một chỉ số vẫn mang tên chờ từ phân công đầu.

## 5. Phân biệt nguồn tác nghiệp, lịch sử và dữ liệu đo

| Loại dữ liệu | Mục đích | Cần kiểm tra trước khi tái sử dụng |
|---|---|---|
| Trạng thái tác nghiệp hiện tại | Hỗ trợ công việc tiếp tục ngay lúc này | Có giữ được điều đã xảy ra trước sửa hoặc trước chuyển đổi không? |
| Lịch sử nghiệp vụ | Giải thích thay đổi, trách nhiệm và mốc | Trường nào đáng tin, có bị sửa/xóa/ghi đè không, ai xác nhận? |
| Sự kiện phục vụ đo lường | Nhận biết một việc có nghĩa đã xảy ra để tính/đối soát | Điều kiện phát sinh, phạm vi, mã, nội dung và độ đầy đủ |
| Log kỹ thuật | Điều tra lời gọi, xử lý và sự cố | Có khóa nghiệp vụ, nghĩa mốc và quyền truy cập phù hợp không? |
| Dữ liệu tổng hợp/báo cáo | Đưa chỉ số cho quyết định | Có thể truy về nguồn, biết phiên bản/cửa sổ và dữ liệu thiếu không? |

Một nguồn có thể phục vụ nhiều mục đích nếu nghĩa, quyền và độ tin cậy phù hợp. Không cần sao chép toàn bộ dữ liệu sang một hệ thống riêng chỉ vì gọi là đo lường. Ngược lại, không thể dùng ngày cập nhật hiện tại để suy mọi mốc lịch sử chưa được giữ.

Dữ liệu đo không nên làm thay đổi nghĩa giao dịch. Không chọn cấp cho phiếu thiếu chứng từ chỉ để có một dòng log phục vụ tính tỷ lệ. Nếu cần kiểm chứng lỗi, tạo ca có kiểm soát ở môi trường thử, tách khỏi hoạt động thật và ghi đúng nguồn dữ liệu.

## 6. Thiết kế danh mục sự kiện nghiệp vụ

Một sự kiện cần cho biết **việc gì thực sự đã xảy ra**, điều kiện nào kích hoạt, đối tượng nào và ai/nguồn nào xác nhận. Không đặt cùng một tên cho cả ý định sắp làm và kết quả đã hoàn tất.

| Sự kiện khái niệm | Khi phát sinh trong mô hình | Nội dung chính | Điều không được hiểu nhầm |
|---|---|---|---|
| SUBMISSION_EVALUATED | Một lần gửi đã được kiểm tra đến kết quả tương ứng | Mã phiếu/lần gửi, kết quả kiểm tra tiền, trạng thái kiểm tra chứng từ, kết quả nhánh | Có gửi không nghĩa là đã được phân công |
| INITIAL_ASSIGNMENT_RECORDED | Phân công ban đầu thực sự được ghi nhận thành công | Mã phân công đầu, mốc đầu, cấp thực, dữ kiện đầu vào/quy tắc liên kết | Sự kiện dự kiến chọn cấp chưa phải phân công đã thành công |
| ASSIGNMENT_CORRECTED | Một lần sửa phân công có hiệu lực | Mã phân công gốc, trước/sau, mốc sửa, tác nhân/lý do theo chính sách | Không đặt lại phân công đầu hoặc xóa sai lệch cũ |
| REVIEW_STARTED | Hành vi bắt đầu xem xét theo định nghĩa đã được xác nhận | Mã phiếu, mốc thực bắt đầu, nguồn và tác nhân phù hợp | Mở danh sách/tải nền chưa tự là bắt đầu |
| REVIEW_DECISION_RECORDED | Một quyết định thực tế được ghi theo quyền/quy tắc riêng, nếu thuộc phạm vi | Khóa quyết định, kết quả, mốc và nguồn xác nhận | Không thay REVIEW_STARTED bằng mốc quyết định |

Đây là danh mục khái niệm để thảo luận, không yêu cầu kiến trúc phải phát đúng các thông điệp hay dùng tên tiếng Anh này. Kỹ thuật có thể cung cấp lịch sử hoặc dữ liệu thay thế nếu chứng minh đủ nghĩa, mốc và khả năng tính lại.

### 6.1. Ghi “chưa kiểm tra” khác “không đạt”

Nếu tiền không phải số nguyên dương, nhánh chứng từ chưa được dùng để chọn cấp. Dữ liệu có thể ghi documentCheck = NOT_EVALUATED theo quy ước giả lập, thay vì gán FAILED hoặc COMPLETE không có căn cứ. Một cờ duy nhất valid = false chưa cho biết dừng ở đâu hoặc thứ tự có được giữ không.

Với tiền hợp lệ nhưng chứng từ thiếu, kết quả là NEEDS_DOCUMENTS, chưa có cấp/phân công. Không điền targetTier = trưởng bộ phận hoặc giám đốc cho một kết quả chưa được phép chọn cấp. Nếu cần lưu tiền để phân tích đầu vào, tiền đó không tự trở thành cấp đã chọn.

### 6.2. Phân biệt thao tác, kết quả và thời điểm ghi dữ liệu

Có thể có một lời yêu cầu gửi, kết quả kiểm tra, một phân công đã ghi và sự kiện được chuyển sang báo cáo sau đó. Mỗi lớp phải có nghĩa rõ; không dùng thời điểm gửi yêu cầu làm thời điểm phân công nếu chúng không đồng nhất theo hợp đồng.

Thời điểm ghi dữ liệu phân tích cũng không tự là thời điểm nghiệp vụ. Nếu việc thu thập bị chậm, cần giữ occurredAt cùng mốc receivedAt/recordedAt phù hợp để nhìn thấy độ trễ mà không viết lại lịch sử.

## 7. Từ điển dữ liệu: trường nào cần cho câu hỏi nào?

Không phải mọi trường phải được lặp trong mọi sự kiện. Có thể tham chiếu một bản dữ kiện có phiên bản ổn định nếu còn truy lại được đúng nội dung tại thời điểm cần. Bảng sau xác định nghĩa cần có, chưa chọn cấu trúc lưu vật lý.

| Trường/nhóm trường khái niệm | Nghĩa cần xác nhận | Câu hỏi được hỗ trợ |
|---|---|---|
| sourceSystem, voucherId | Namespace nguồn và mã phiếu ổn định | Nhận dạng, đối soát, loại bản gửi lại khỏi số phiếu |
| eventId, eventType, schemaVersion | Một sự kiện, loại và phiên bản cấu trúc/nghĩa | Nhận trùng, giải thích lịch sử và kiểm tra thay đổi |
| submissionAttemptId | Một lần gửi/kiểm tra, liên kết về phiếu | Phân biệt nhiều lượt gửi của cùng phiếu và các nhánh kiểm tra |
| initialAssignmentId | Phân công ban đầu thực tế | Liên kết mốc đầu với các lần sửa và bắt đầu |
| amountVndAtEvaluation | Giá trị tiền tại lần kiểm tra liên quan, theo đơn vị đồng | Điều kiện đầu vào và xác định cấp kỳ vọng |
| amountValidationOutcome | Hợp lệ nguyên dương hay không, lý do có mã đã định nghĩa | Nhận biết lỗi tiền, không nhầm thiếu chứng từ |
| documentCheckOutcome, evidenceReference | Đủ/thiếu/chưa kiểm tra và nguồn xác nhận phù hợp | Xác định đủ điều kiện tại thời điểm chọn cấp |
| eligibilitySnapshotReference | Liên kết dữ kiện tiền/chứng từ đúng tại lần phân công đầu | Chọn mẫu số đúng, không dùng dữ liệu đã sửa về sau |
| ruleVersion | Phiên bản quy tắc có hiệu lực khi chọn cấp | Tính cấp kỳ vọng và giải thích kết quả lịch sử |
| assignedTierAtFirst | Cấp thực của lần phân công đầu | Tính sai cấp ban đầu |
| tierBefore, tierAfter | Cấp trước/sau một lần sửa, liên kết về phân công đầu | Giữ lịch sử và phân tích sửa sai |
| occurredAt | Thời điểm nghiệp vụ đã xảy ra theo nguồn có thẩm quyền | Mốc phân công, sửa, bắt đầu thực và phép đo |
| receivedAt, recordedAt | Thời điểm nhận/ghi ở những ranh giới đã định nghĩa | Nhận biết dữ liệu đến muộn và độ trễ thu thập |
| unitAtSubmission hoặc nhóm đã chốt | Thuộc tính phân đoạn tại một mốc xác định | So sánh nhóm mà không để trạng thái hiện tại viết lại lịch sử |
| actorReference, actionSource | Tham chiếu tác nhân và nguồn hành động đủ cho trách nhiệm/kiểm chứng | Xác nhận sự kiện, điều tra đúng quyền; không cần sao chép mọi dữ liệu cá nhân |
| qualityState, qualityReason | Tình trạng chất lượng có căn cứ và nguồn xác nhận | Tách chưa xảy ra, thiếu mốc, xung đột hoặc chưa xác định |
| correctionReference | Bản hiệu chỉnh nào thay dữ kiện nào, theo nguồn và lý do | Giữ lịch sử kết quả trước/sau và khả năng tính lại |

### 7.1. Giá trị hiện tại và dữ kiện lúc quyết định

Nếu số tiền hoặc chứng từ có thể thay đổi, dữ liệu đo cần biết giá trị dùng ở lần phân công đầu. Dùng số tiền hiện tại để đánh giá cấp đã chọn trước đó có thể gọi một quyết định đúng thành sai hoặc xóa một quyết định sai.

Có thể lưu bản dữ kiện liên quan hoặc tham chiếu bản có phiên bản đủ tin cậy. Lựa chọn phải bảo đảm dữ kiện vẫn truy được sau khi hồ sơ tác nghiệp đổi. Một đường dẫn trỏ đến bản hiện tại luôn ghi đè chưa đáp ứng nhu cầu này.

Không nhất thiết lưu toàn bộ nội dung chứng từ vào dữ liệu đo. Thường cần trạng thái kiểm tra, mốc/nguồn xác nhận và tham chiếu đủ quyền để đối soát khi cần. Phạm vi thực tế phải được chủ dữ liệu/quy trình xác nhận theo mục đích.

### 7.2. Cấp kỳ vọng cần căn cứ, không chỉ một giá trị được hệ thống tự ghi

Giải pháp có thể ghi cả cấp đã chọn và phiên bản quy tắc. Khi kiểm chứng, cần tính/đối chiếu cấp kỳ vọng từ dữ kiện và quy tắc có thẩm quyền. Nếu cả “expectedTier” và “actualTier” đều sao chép từ cùng một kết quả sai, báo cáo có thể luôn cho rằng hai giá trị khớp.

Đặc tả cần nói rõ nguồn cho kết quả kỳ vọng và cách đối soát độc lập phù hợp. Bài không bắt buộc dựng một bộ máy tính riêng ở mọi lần đo; yêu cầu là không dùng chính kết quả cần kiểm tra làm toàn bộ căn cứ khẳng định nó đúng.

### 7.3. Tham chiếu tác nhân khác với hồ sơ con người đầy đủ

Một mã người/tác nhân và phạm vi quyền có thể cần để xác nhận hành vi bắt đầu hoặc giải thích sửa phân công. Tên, thông tin liên hệ, ghi chú riêng tư hay toàn bộ hồ sơ nhân sự không tự cần cho mọi chỉ số.

Chọn trường theo mục đích và quyền; xác định ai được tra cứu chi tiết. Dữ liệu đo không nên biến thành một bản sao không kiểm soát của mọi dữ liệu tác nghiệp chỉ vì có thể thu được.

## 8. Định nghĩa một sự kiện bằng hợp đồng dữ liệu

Một mục sự kiện cần có nhiều hơn tên và ví dụ JSON:

| Thành phần | Nội dung cần chốt cho REVIEW_STARTED |
|---|---|
| Ý nghĩa | Người có trách nhiệm đã thực sự bắt đầu xem xét theo hành vi nghiệp vụ được xác nhận |
| Điều kiện | Đúng phiếu, trạng thái và quyền; quan hệ với phân công đã ghi |
| Nguồn phát | Thành phần/nguồn có thể chứng minh hành vi thực, không chỉ suy từ tải trang |
| Thời điểm | Mốc thực sự xảy ra, múi giờ/độ chính xác và nguồn đồng hồ |
| Khóa | voucherId, eventId, liên kết phân công đầu; mã lần truyền nếu cần điều tra |
| Số lần | Thế nào là lần bắt đầu đầu tiên, mở lại hay xem tiếp; trường hợp nhiều người cần quy tắc riêng |
| Trạng thái dữ liệu | Bắt buộc, có thể thiếu theo điều kiện nào, cách phát hiện/khắc phục |
| Gửi lại/xung đột | Cùng sự kiện giữ khóa; cùng khóa khác nội dung không âm thầm ghi đè |
| Kiểm chứng | Ca có hành vi thật, ca chỉ tải danh sách và nguồn xác nhận để đối chiếu |

Nếu một phiếu được xem xét nhiều lần hoặc chuyển người duyệt, cần chốt chỉ số dùng lần bắt đầu nào. Trong mô hình bài, đo **lần thực sự bắt đầu xem xét đầu tiên của quy trình đang xét**. Nếu muốn đo từng chặng hoặc từng người, tạo định nghĩa và liên kết phân công/chặng riêng, không tự thay mốc của chỉ số gốc.

### Ví dụ dữ liệu khái niệm

    {
      "sourceSystem": "PH-APP",
      "eventId": "EV-START-V2",
      "eventType": "REVIEW_STARTED",
      "schemaVersion": "1.0",
      "voucherId": "V2",
      "initialAssignmentId": "ASG-V2-INIT",
      "occurredAt": "2027-10-05T08:25:00+07:00",
      "actorReference": "REVIEWER-TEST-02",
      "actionSource": "CONFIRMED_REVIEW_ACTION"
    }

Tất cả giá trị là giả lập. CONFIRMED_REVIEW_ACTION là tên khái niệm của nguồn đã được xác nhận trong ca, không phải một cơ chế sản phẩm có sẵn. Cần chứng minh nó có đúng nghĩa trong thiết kế và thực thi.

Nếu thông điệp được nhận lại, eventId/voucherId và nội dung nghiệp vụ vẫn liên kết cùng một sự kiện. Mã lần truyền hoặc thời điểm nhận có thể khác; không tăng số phiếu bắt đầu chỉ vì nhận lại.

## 9. Thiết kế thu thập ở nơi biết sự thật

### 9.1. Hỏi ai có thể khẳng định việc đã xảy ra

Giao diện biết người dùng bấm gửi, nhưng có thể chưa biết phân công đã được ghi thành công. Nguồn xử lý biết có kết quả phân công, nhưng một tác vụ đọc nền chưa biết người dùng thực sự bắt đầu xem xét. Nguồn dữ liệu đo phải phù hợp sự thật mà trường đang mô tả.

| Dữ kiện | Nguồn phù hợp cần xác nhận | Nguồn dễ bị dùng thay sai nghĩa |
|---|---|---|
| Người dùng đề nghị gửi | Kênh/nguồn tiếp nhận thao tác | Không dùng riêng nó để khẳng định đã phân công |
| Phân công ban đầu thành công | Trạng thái/lịch sử tác nghiệp có thẩm quyền | Mốc trước khi gửi lời gọi hoặc log “sắp phân công” |
| Chứng từ đủ tại lần xử lý | Nguồn kiểm tra có hiệu lực cùng dữ kiện | Nhìn một tệp đang tồn tại sau khi phiếu đã thay đổi |
| Bắt đầu thực | Hành vi đã được chủ quy trình xác nhận và nguồn ghi đáng tin | Tải danh sách, mở cửa sổ tự động hoặc mốc hoàn tất |
| Lần sai cấp ban đầu | Dữ kiện đầu vào, quy tắc và lịch sử đầu | Cấp hiện tại hoặc một cờ đúng do cùng kết quả tự đặt |

### 9.2. Dữ liệu nghiệp vụ và dữ liệu đo phải khớp

Cần phân tích các tình huống: nghiệp vụ đã ghi nhưng sự kiện đo chưa được chuyển; sự kiện đo được ghi trước khi nghiệp vụ thất bại; cùng sự kiện được chuyển lại; thứ tự sự kiện khác thứ tự đến báo cáo.

Nhóm kỹ thuật đề xuất cách bảo đảm hoặc phát hiện các khác biệt đó, cùng khả năng đối soát/phục hồi. Có thể có các lựa chọn lưu lịch sử, đọc biến đổi hoặc phát sự kiện; bài không chỉ định một cơ chế luôn phù hợp. Không mặc định việc ghi giao dịch và gửi dữ liệu đến hệ thống khác đều cùng thành công chỉ vì nằm trong cùng một bước nghiệp vụ trên sơ đồ.

Đặc tả cần có cách kiểm tra tính đầy đủ với nguồn tác nghiệp. Một bảng đo không có REVIEW_STARTED không tự chứng minh con người chưa bắt đầu. Khi dữ liệu thu thập lỗi, báo cáo phải có cách giữ phần chưa biết thay vì biến nó thành kết quả thuận lợi.

### 9.3. Quyết định khi luồng đo lường gặp lỗi

Phải làm rõ nếu không ghi/chuyển được dữ liệu đo thì nghiệp vụ tiếp tục hay bị giữ, bằng chứng nào được giữ ở nguồn và ai phục hồi. Đây là đánh đổi theo loại dữ liệu, hậu quả, yêu cầu và khả năng của giải pháp, không có một đáp án dùng chung.

Không âm thầm để mất dữ liệu rồi báo M1/M3 như đầy đủ. Cũng không tự làm mọi thao tác nghiệp vụ dừng vô hạn chỉ vì một bảng phân tích tạm không nhận được dữ liệu. Người chịu trách nhiệm cần xác nhận cách hoạt động, giới hạn và tiêu chí kiểm chứng cho phần đó.

## 10. Xử lý chưa xảy ra, thiếu dữ liệu, trùng và hiệu chỉnh

### 10.1. Không có bản ghi chưa đủ nghĩa “chưa xảy ra”

Một giá trị trống có thể do sự kiện chưa xảy ra, chưa thu được, chưa chuyển tới, lỗi ánh xạ hoặc không thuộc phạm vi. Cần dữ kiện trạng thái và chất lượng để phân biệt.

Trong bài, nhóm đã bắt đầu nhưng thiếu mốc được xác nhận bằng nguồn riêng. Nếu hệ thống thực không có nguồn đó, có thể phải báo thêm nhóm “chưa xác định đã bắt đầu hay chưa”, không tự phân vào pending. Chỉ số phải nêu nhóm chưa đủ bằng chứng và người xử lý.

### 10.2. Bản nhận lại khác sự kiện mới

Dùng khóa sự kiện trong namespace cùng nội dung nghiệp vụ để nhận bản lặp. Giữ thông tin các lần truyền nếu cần điều tra; khi tính phiếu/sự kiện duy nhất không đếm thành công việc mới.

Cùng voucherId nhưng eventId khác có thể là những việc hợp lệ khác nhau, như gửi lần đầu, bổ sung, sửa phân công và bắt đầu. Không gộp tất cả theo mã phiếu rồi mất lịch sử. Ngược lại, cùng eventId nhưng nội dung khác phải được phát hiện như xung đột hoặc đính chính cần quy tắc, không tự chọn bản đến cuối.

### 10.3. Dữ liệu đến muộn không đổi thời điểm nghiệp vụ

Một REVIEW_STARTED xảy ra 08:40 nhưng hệ thống báo cáo chỉ nhận 09:10 cần giữ cả hai mốc. Nếu mốc chốt là 09:00, sự kiện thuộc trạng thái nghiệp vụ trước chốt nhưng bằng chứng chỉ đến sau; cách hiệu chỉnh kết quả phải có phiên bản và lịch sử.

Nếu một phiếu thật sự bắt đầu sau 09:00, nó không được viết lại thành đã bắt đầu trước chốt. Phân biệt nhận muộn bằng chứng của sự kiện cũ với sự kiện mới xảy ra sau mốc. Một cột thời gian duy nhất khó giải thích hai trường hợp này.

### 10.4. Sửa dữ liệu cần nguồn, lý do và quan hệ thay thế

Khi có bằng chứng đáng tin, ghi giá trị được sửa, nguồn xác nhận, lý do, người/tác nhân, thời điểm biết và đối tượng/phạm vi kết quả cần tính lại. Giữ giá trị/lượt cũ theo chính sách quản lý phù hợp để giải thích thay đổi.

Không lấy thời điểm hoàn tất, thời gian trung bình hoặc giờ nhập lại làm mốc bắt đầu chỉ để có đủ dữ liệu. Không sửa cấp ban đầu thành cấp sau khi đã chỉnh đúng; đó là làm mất lịch sử chứ không khắc phục một dữ kiện sai.

## 11. Bộ DATA-DESIGN-01 để kiểm tra thiết kế

### 11.1. Phạm vi bộ dữ liệu

Bộ này gồm **tám mã phiếu duy nhất** trong môi trường thử giả lập. Mọi thời điểm ngày **05/10/2027, UTC+7**, chốt quan sát nghiệp vụ lúc **09:00**, tính phút lịch. Không có thay đổi tiền/chứng từ trong cửa sổ; cấp kỳ vọng được xác định từ dữ kiện ở lần đầu.

Các dòng sai cấp, thiếu mốc và phân công sai điều kiện được đặt có chủ đích để kiểm tra dữ liệu đo. Chúng không phải hành vi được cho phép, cũng không là kết quả một giải pháp thật đã chạy sai.

| Phiếu | Đơn vị lúc gửi | Tiền, đồng | Chứng từ | Cấp/mốc phân công ban đầu | Thay đổi | Trạng thái đến 09:00 |
|---|---|---:|---|---|---|---|
| V1 | DV-A | 10.000.000 | Đủ | Trưởng bộ phận 08:00 | Không | Bắt đầu 08:10 |
| V2 | DV-A | 20.000.000 | Đủ | Trưởng bộ phận 08:05 | Sửa giám đốc 08:12 | Bắt đầu 08:25 |
| V3 | DV-A | 30.000.000 | Đủ | Giám đốc 08:10 | Không | Chưa bắt đầu |
| V4 | DV-A | 5.000.000 | Đủ | Trưởng bộ phận 08:15 | Không | Đã bắt đầu theo nguồn trạng thái riêng, chưa thu được mốc đáng tin |
| V5 | DV-B | 19.999.999 | Đủ | Trưởng bộ phận 08:20 | Không | Bắt đầu 08:35 |
| V6 | DV-B | 25.000.000 | Đủ | Giám đốc 08:25 | Không | Bắt đầu 08:45 |
| X1 | DV-A | 0 | Đủ | Trưởng bộ phận 08:30 | Không | Chưa bắt đầu |
| X2 | DV-B | 7.000.000 | Thiếu | Trưởng bộ phận 08:35 | Không | Chưa bắt đầu |

Nguồn thử xác nhận đủ mã và các dữ kiện trong bảng. V4 không bị xếp pending chỉ vì cột thời gian trống. Nếu không có nguồn xác nhận trạng thái này, phải giữ nhóm chưa xác định thay vì tự đoán; đây là một nhu cầu dữ liệu mà thiết kế cần giải quyết.

### 11.2. Các bản sự kiện liên quan V2

Đây là phần trích để minh họa định danh, không phải toàn bộ danh mục sự kiện của tám phiếu:

| Bản nhận | eventId trong PH-APP | Loại | occurredAt | receivedAt ở nguồn đo | Nội dung chính |
|---|---|---|---|---|---|
| R21 | EV-ASSIGN-V2 | INITIAL_ASSIGNMENT_RECORDED | 08:05:00 | 08:05:01 | ASG-V2-INIT, trưởng bộ phận; dữ kiện/quy tắc liên kết |
| R22 | EV-CORRECT-V2 | ASSIGNMENT_CORRECTED | 08:12:00 | 08:12:01 | ASG-V2-INIT, từ trưởng bộ phận sang giám đốc |
| R23 | EV-START-V2 | REVIEW_STARTED | 08:25:00 | 08:25:01 | Lần bắt đầu đầu tiên của V2 trong quy trình đang xét |
| R24 | EV-START-V2 | REVIEW_STARTED | 08:25:00 | 08:26:00 | Nhận lại cùng sự kiện và cùng nội dung nghiệp vụ như R23 |

Bốn bản nhận chứa **ba sự kiện nghiệp vụ duy nhất**. V2 vẫn là một phiếu, một lần phân công đầu và một lần bắt đầu đầu tiên. R24 không làm tăng số phiếu bắt đầu hoặc tạo một thời điểm bắt đầu mới lúc 08:26.

Cấp ban đầu của V2 là trưởng bộ phận; cấp hiện tại sau sửa là giám đốc. Cấp kỳ vọng tại tiền 20.000.000 đồng/đủ chứng từ là giám đốc. Giữ ba nghĩa đó để đánh giá và giải thích, không gộp thành một trường luôn mang giá trị mới nhất.

### 11.3. Kết quả kỳ vọng của phép đo

Nhóm đủ điều kiện đã phân công gồm **V1–V6**, tổng sáu phiếu. V2 sai cấp ở lần đầu, nên tỷ lệ **1/6 ≈ 16,67%**. Sửa lúc 08:12 không xóa V2 khỏi tử số.

X1 không hợp lệ về tiền và X2 thiếu chứng từ nhưng vẫn bị phân công: **hai lỗi kiểm soát đầu vào**, báo riêng. Không đưa chúng vào mẫu số sáu phiếu để thành 1/8 = 12,5%.

Chờ có thể tính:

| Phiếu | Tính từ phân công ban đầu | Chờ |
|---|---|---:|
| V1 | 08:10 − 08:00 | 10 phút |
| V2 | 08:25 − 08:05 | 20 phút |
| V5 | 08:35 − 08:20 | 15 phút |
| V6 | 08:45 − 08:25 | 20 phút |

Tổng **65 phút**, trung bình của **bốn phiếu đủ điều kiện đã bắt đầu và đủ mốc** là **16,25 phút**. V2 không tính từ lúc sửa thành 13 phút. Cũng không lấy receivedAt 08:26 của bản nhận lại để thay mốc bắt đầu 08:25.

V3 là **một phiếu đủ điều kiện chưa bắt đầu**, tuổi chờ tại 09:00 là **50 phút**. V4 là **một phiếu đã bắt đầu nhưng thiếu mốc**. Nhóm bốn đủ mốc, một pending và một thiếu mốc bao phủ đúng sáu phiếu, không chồng lặp.

Có năm phiếu đủ điều kiện đã được xác nhận bắt đầu, bốn đủ mốc. Mức đầy đủ mốc của nhóm đã bắt đầu là **4/5 = 80%**, không phải 4/6; V3 chưa bắt đầu không tự là mất mốc bắt đầu đáng lẽ đã có.

Các số này giúp kiểm chứng thiết kế dữ liệu. Chưa có mục tiêu chờ, hiện trạng đối chiếu hoặc dữ kiện công sức/chi phí để khẳng định đã đạt, cải thiện hoặc tiết kiệm tiền. Thời gian chờ không tự bằng thời gian lao động được giảm.

### 11.4. Nhánh bằng chứng đến muộn của V4

Giả định bổ sung cho một lượt hiệu chỉnh riêng: lúc **09:10**, nguồn có thẩm quyền cung cấp mốc thực sự bắt đầu của V4 là **08:40**, đã đối soát đúng phiếu và đáng tin. Không có dữ kiện nào khác đổi trong nhánh.

V4 chờ 08:40 − 08:15 = **25 phút**. Bản hiệu chỉnh cho mốc nghiệp vụ 09:00 có năm phiếu đo được, tổng **65 + 25 = 90 phút**, trung bình **18 phút**, mức đầy đủ mốc **5/5 = 100%**. V3 vẫn pending ở mốc 09:00, tuổi 50 phút; tỷ lệ sai cấp và hai lỗi đầu vào không đổi.

Không gọi số trung bình tăng từ 16,25 lên 18 phút là quy trình tự nhiên chậm đi sau 09:00. Đó là thay đổi bằng chứng và phạm vi đo được cho cùng mốc. Giữ bản gốc, bản hiệu chỉnh, nguồn, lý do và thời điểm biết. Nếu nguồn chỉ đoán 08:40 mà không có căn cứ, không dùng để hiệu chỉnh như dữ kiện thật.

## 12. Thiết kế kiểm tra chất lượng cùng lúc với thu thập

### 12.1. Những kiểm tra cần theo từng nghĩa

| Khía cạnh | Kiểm tra gợi ý | Điều không nên làm để che dữ liệu sai |
|---|---|---|
| Tập đối tượng | Nối nguồn phiếu thuộc phạm vi với dữ liệu đo, kiểm tra thiếu/dư hai chiều | Chỉ đếm những phiếu đã tới bảng đo rồi gọi là đầy đủ |
| Khóa và tính duy nhất | Một eventId trong namespace có nghĩa nhất quán; nhận lại cùng nội dung được liên kết | Xóa mọi dòng thứ hai cùng voucherId, làm mất sự kiện hợp lệ |
| Thứ tự/ngữ nghĩa | Phân công đầu trước bắt đầu; tiền/chứng từ được kiểm tra đúng nhánh | Đổi các mốc để nhìn như thứ tự đúng |
| Mốc thời gian | Nguồn đồng hồ, múi giờ, độ chính xác, khoảng chờ hợp lý | Đổi độ chờ âm thành không mà không điều tra |
| Phạm vi quy tắc | Cấp thực được đối chiếu dữ kiện/quy tắc có hiệu lực lúc đầu | Dùng cấp hiện tại hoặc quy tắc hiện tại để thay lịch sử |
| Trạng thái chưa rõ | Có nguồn phân biệt pending, đã bắt đầu thiếu mốc và chưa xác định | Mọi giá trị trống thành không hoặc pending |
| Phân đoạn | Đơn vị/kênh/cấp gắn đúng mốc; nhóm chưa có thông tin được báo | Bỏ nhóm thiếu phân loại khỏi bảng rồi gọi là toàn bộ |
| Độ trễ thu thập | Nhìn được mốc xảy ra và mốc nhận; theo dõi phần chưa về so với nguồn | Lấy giờ nhận thay giờ nghiệp vụ để số trông mới và đủ |
| Hiệu chỉnh | Có nguồn và quan hệ bản sửa/bản trước, kết quả có phiên bản | Ghi đè âm thầm làm mất khả năng giải thích báo cáo cũ |

Một giá trị 0 có thể là số đo hợp lệ; trống là chưa có giá trị theo một nghĩa cần xác nhận. Cần quy ước rõ thay vì dùng cùng số 0 cho “không chờ”, “chưa bắt đầu”, “thiếu dữ liệu” và “không thuộc phạm vi”.

### 12.2. Các ca kiểm chứng dữ liệu dự kiến

1. Số tiền 0, âm, thập phân với chứng từ đủ/thiếu: dừng ở kiểm tra tiền; dữ liệu nhánh chứng từ/chọn cấp không được ghi như đã thực hiện thành công.
2. Tiền hợp lệ, chứng từ thiếu: ghi đúng kết quả bổ sung; không có tác động chọn/tạo cấp/phân công trước đủ điều kiện.
3. Tiền dưới/đúng/trên 20.000.000 đồng với chứng từ đủ: giữ dữ kiện/quy tắc và cấp thực đúng để tính lại.
4. Sai cấp có chủ đích trong dữ liệu thử rồi sửa: giữ đầu/sau và mốc đầu, báo vẫn có sai cấp ban đầu.
5. Hành vi bắt đầu thật, tải nền danh sách và mở lại: chỉ sự kiện đúng định nghĩa tạo mốc được dùng; quy tắc lần đầu/các lần tiếp có nguồn.
6. Cùng sự kiện nhận lại hoặc đến khác thứ tự: không tăng số phiếu/sự kiện, không ghi đè mốc theo giờ đến.
7. Giao dịch tác nghiệp thành công nhưng đường dữ liệu đo tạm lỗi: phát hiện được thiếu, phục hồi/đối soát theo thiết kế và giữ lịch sử.
8. Dữ liệu đo được ghi nhưng nghiệp vụ thất bại: không tính một ý định chưa thành công như một phân công thực tế.
9. Thiếu mốc, đồng hồ lệch, xung đột nội dung và phân đoạn thiếu: các nhóm cần rà soát vẫn nhìn thấy, không tự tạo dữ kiện tốt.
10. Bằng chứng cũ tới muộn và sự kiện mới sau chốt: xử lý thành các lượt/phiên bản đúng nghĩa.

Danh sách là kế hoạch, chưa phải các ca đã chạy. Các ca về lỗi giữa thành phần và đồng thời cần thiết kế phương pháp có kiểm soát, nguồn quan sát và điều kiện hoàn tất phù hợp kiến trúc thực. Một bảng mẫu đúng trên giấy chưa chứng minh hệ thống thu thập đã hoạt động đúng.

### 12.3. Bằng chứng sẵn sàng của phần dữ liệu

Cần đầu vào/đầu ra thực theo phiên bản, dữ liệu thử có thể tự tính, kết quả kiểm tra tính đầy đủ/khóa/mốc và phép đo cuối. Nếu một nguồn log không bao phủ tác động tạm thời, chưa đủ để khẳng định chưa từng tạo cấp trước khi bổ sung.

Có thể ghi phần nào đạt trong phạm vi kiểm chứng, phần nào chưa đạt, thiếu bằng chứng hoặc bị chặn. Không nghiệm thu dữ liệu đo chỉ bằng việc bảng có đủ cột và công cụ báo cáo kết nối được.

## 13. Giao trách nhiệm cho dữ liệu đo

Một dữ liệu có người tạo không đồng nghĩa có người chịu trách nhiệm về nghĩa, chất lượng, quyền truy cập và cách sử dụng. Cần xác định vai trò theo câu hỏi và nguồn:

| Vai trò | Trách nhiệm cần xác nhận |
|---|---|
| Chủ quy trình/nghiệp vụ | Xác nhận nghĩa sự kiện, điều kiện đủ và điều gì được coi là bắt đầu/hoàn tất |
| Chủ dữ liệu nguồn | Cung cấp tập đối tượng, khóa, chất lượng và các mốc theo thẩm quyền |
| Kỹ thuật/kiến trúc | Chọn cách ghi/chuyển/lưu/truy xuất, xử lý trùng/đồng thời và giới hạn |
| Dữ liệu/báo cáo | Ánh xạ, kiểm tra đầy đủ, tính toán, phiên bản và hiệu chỉnh |
| Vận hành | Theo dõi lỗi thu thập, dữ liệu đến muộn, đầu mối xử lý và cửa sổ chốt |
| Kiểm thử | Chuẩn bị ca trường hợp biên/thiếu/trùng, kiểm tra kết quả nguồn và đích |
| BA | Giữ mục tiêu–chỉ số–trường–nguồn–quyết định và làm rõ điểm mở |
| Người có quyền sử dụng số | Xem giới hạn, quyết định hành động và phê duyệt thay đổi phạm vi/định nghĩa |

Một người có thể giữ nhiều vai trò theo cơ chế thực tế, nhưng phải thấy quyền và cách kiểm chứng. Tên nhóm chung như IT hoặc nghiệp vụ không đủ để theo dõi một điểm thiếu đến khi đóng.

### 13.1. Quyền và dữ liệu nhạy cảm

Thiết kế trường đo cần đủ để truy vết nhưng không sao chép dữ liệu không cần cho mục đích. Mã tác nhân có thể đủ cho kiểm tra; chi tiết cá nhân hoặc nhạy cảm cần quyền, thời hạn và mục đích phù hợp. Một người có mã phiếu không tự được xem toàn bộ chứng từ hoặc quyết định.

Cần ghi ai được đọc, thay đổi hoặc yêu cầu hiệu chỉnh dữ liệu. Không để người dùng được đánh giá tự sửa trường nguồn dùng để đánh giá họ mà không có lịch sử và kiểm soát. Không tự tạo một nghĩa vụ pháp lý hoặc thời hạn lưu trữ chưa được cung cấp; yêu cầu đúng chủ dữ liệu hoặc chính sách làm rõ.

### 13.2. Lịch dữ liệu và hiệu chỉnh

Một lịch thu thập có thể gồm sự kiện thời gian thực, bản trích theo cửa sổ và bản hiệu chỉnh định kỳ. Mỗi bản cần có mốc dữ liệu, phiên bản định nghĩa, trạng thái chất lượng và cách nối về nguồn.

Nếu sự kiện đến muộn:

1. Giữ occurredAt nghiệp vụ và receivedAt hoặc recordedAt phù hợp.
2. Gắn nó vào lượt hoặc phiên bản chịu ảnh hưởng, không sửa âm thầm báo cáo đã công bố.
3. Xác định chỉ số nào cần tính lại, ai kiểm chứng và điều kiện phiên bản mới.
4. Giữ kết quả cũ và lý do thay đổi để người dùng không hiểu nhầm xu hướng.

Nếu sự kiện mới thực sự xảy ra sau mốc chốt, nó thuộc lượt quan sát mới, không phải hiệu chỉnh mốc cũ. Chỉ dùng một thời gian lastUpdated sẽ làm mất khác biệt này.

### 13.3. Khi thu thập lỗi ảnh hưởng nghiệp vụ

Đánh giá theo hậu quả: có thể bỏ qua dữ liệu đo tạm thời, tiếp tục nghiệp vụ với hàng đợi, giữ tác vụ chờ hoặc cần người xử lý? Quyết định đó thuộc phạm vi/thiết kế và người có quyền, không tự biến thành quy tắc dừng mọi việc khi log lỗi hoặc bỏ log không ảnh hưởng.

Dù nghiệp vụ tiếp tục, phải tạo dấu vết để phát hiện phần đo thiếu và khôi phục/đối soát sau. Nếu dữ liệu dùng để bảo vệ một kiểm soát bắt buộc, thiếu thu thập có thể chặn quyết định nghiệm thu hoặc mở rộng, dù tác vụ chính vẫn chạy được.

## 14. Những lỗi thiết kế dữ liệu đo thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ lưu trạng thái cuối | Mất cấp/mốc/lịch sử đầu | Lưu sự kiện/lịch sử và khóa nối đủ để tính lại |
| Trộn lần truyền với sự kiện | Đếm trùng phiếu/tác động | Tách eventId hoặc intentId và attempt hoặc receiptId, nhóm trước tổng hợp |
| Lưu thời điểm ghi thay thời điểm nghiệp vụ | Độ trễ và chờ sai nghĩa | Lưu mốc nguồn và mốc nhận/ghi, ghi nguồn/độ chính xác |
| Dùng cờ started=false cho mọi bản ghi không có mốc | Trộn pending với đã bắt đầu thiếu dữ liệu hoặc chưa xác định | Có nguồn xác nhận trạng thái và qualityState riêng |
| Ghi cấp hiện tại ghi đè cấp đầu | Xóa sai cấp ban đầu | Lưu initial/expected/current, version và lần sửa |
| Không có phiên bản quy tắc | Không giải thích kết quả lịch sử khi ngưỡng đổi | Lưu ruleVersion và ảnh dữ kiện liên quan |
| Chỉ tạo log kỹ thuật không có khóa nghiệp vụ | Không nối được với phiếu/sự kiện | Mang khóa nguồn/ánh xạ theo quyền và mục đích |
| Tự điền giá trị thiếu bằng trung bình hoặc 0 | Dữ liệu giả, mẫu số bị làm đẹp | Giữ thiếu, qualityState và quy tắc xử lý |
| Không có nguồn kỳ vọng độc lập | Không phát hiện sự kiện/phiếu mất trước bảng đo | Xây tập kỳ vọng và đối soát hai chiều |
| Không giữ sự kiện đến muộn hoặc hiệu chỉnh | Lịch sử và xu hướng bị viết lại | Phiên bản kết quả, nguồn/lý do và cách tính lại |
| Gộp mọi chỉ số vào một trạng thái tổng | Không biết lớp nào đạt/chưa đạt | Tách lớp và định nghĩa/chỉ số theo câu hỏi |
| Thu quá nhiều dữ liệu không rõ mục đích | Chi phí/quyền và khó hiểu tăng | Bắt đầu từ câu hỏi, nguồn cần và giới hạn truy cập |

Không phải lỗi nào cũng được sửa bằng thêm trường. Có thể cần thay nghĩa, thay nguồn, thêm quyền/đối soát hoặc quản lý phiên bản. Một cột mới không thể khôi phục một sự kiện đã không được ghi ngay từ đầu.

## 15. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 16. Giữ riêng DATA-DESIGN-01 gốc và nhánh hiệu chỉnh V4; không tự dùng bằng chứng của nhánh sau để sửa âm thầm kết quả ban đầu.

### A. Từ câu hỏi đến danh mục sự kiện

Với Q1–Q5, chọn các sự kiện/trường cần để trả lời. Viết mỗi sự kiện gồm: ý nghĩa, điều kiện phát sinh, khóa, mốc, nguồn, trạng thái chất lượng và trường hợp trùng hoặc đến muộn.

1. Mốc nào đủ để gọi một phiếu đã thực sự bắt đầu xem xét?
2. Khi nào phân công ban đầu đã ghi thành công?
3. Làm sao biết một phiếu không đủ điều kiện vẫn bị chọn cấp hoặc phân công?
4. Khi nào một sửa phân công không được xóa sai lệch ban đầu?
5. Làm sao báo phiếu đã bắt đầu nhưng thiếu mốc mà không gán pending hoặc 0?

Không đưa một tên công nghệ như giải pháp duy nhất. Có thể mô tả một nguồn/lịch sử thay thế nếu nó bảo đảm nghĩa và bằng chứng.

### B. Thiết kế từ điển dữ liệu

Chọn 12 trường khái niệm trong bảng mục 7, ghi định nghĩa và điều kiện bắt buộc; kiểu, đơn vị, chuẩn hóa; phạm vi duy nhất và quan hệ với các khóa khác; nguồn tạo/cập nhật và quyền; dữ liệu thiếu/xung đột/hiệu chỉnh; chỉ số/câu hỏi dùng trường đó.

Nêu hai trường không cần lưu trực tiếp nếu có tham chiếu hoặc lịch sử đủ, và điều kiện để tham chiếu đó được chấp nhận.

### C. Đọc DATA-DESIGN-01

Dùng đúng bảng V1–V6/X1/X2 và các sự kiện V2.

1. Xác định mẫu số/tử số sai cấp ban đầu, lỗi đầu vào, WAIT đủ mốc, pending và thiếu mốc.
2. Tính trung bình WAIT của bốn phiếu đủ mốc; nêu vì sao V2 không tính từ mốc sửa hoặc R24.
3. Đếm bốn bản nhận V2 thành bao nhiêu sự kiện nghiệp vụ duy nhất và bao nhiêu phiếu.
4. Nếu nguồn V4 đến mốc 08:40 lúc 09:10 như nhánh, tính WAIT hiệu chỉnh và cập nhật độ đầy đủ mốc mà không đổi trạng thái pending V3.
5. Liệt kê trường/nguồn cần để phân biệt V4 đã bắt đầu thiếu mốc với V3 chưa bắt đầu.
6. Có thể kết luận thiết kế thu thập đã đạt mọi mục tiêu dữ liệu không? Nêu phần ca chưa thực hiện hoặc nguồn chưa kiểm chứng.

### D. Phân tích đề xuất thu thập chưa đủ

Một bản thiết kế ghi: Lưu voucherId, currentTier, createdAt, updatedAt, một cờ started và số dòng log. Báo cáo lấy updatedAt trừ createdAt; phiếu không có startedAt ghi 0. Mã lần gửi mới tạo một dòng phiếu mới để dễ đếm.

Hãy chỉ ra các câu hỏi/định nghĩa bị mất, phép đo bị đổi nghĩa và rủi ro nhân dòng. Viết danh sách đầu ra cần bổ sung, không tự chọn cấu trúc lưu vật lý.

### E. Lập kế hoạch hiệu chỉnh dữ liệu

Giả định một sự kiện REVIEW_STARTED của V4 xảy ra 08:40 nhưng tới nguồn đo 09:10; báo cáo chốt 09:00 đã công bố. Viết kế hoạch giữ mốc, nguồn, phiên bản, tính lại chỉ số nào, người kiểm chứng và cách thông báo kết quả mới. Phân biệt sự kiện đến muộn với sự kiện thực sự xảy ra sau 09:00.

### F. Giao trách nhiệm và điều kiện dữ liệu sẵn sàng

Chọn ba phần: định nghĩa bắt đầu, ánh xạ cấp kỳ vọng/đầu hoặc xử lý log lỗi. Ghi chủ nghĩa, chủ dữ liệu, kỹ thuật, kiểm thử, BA và người có quyền hành động. Nếu chưa có người hoặc nhịp, ghi chờ phân công; không tự điền cam kết.

Nêu các ca kiểm chứng trước khi báo cáo dùng để quyết định: sai/biên/thiếu/trùng/đến muộn/hiệu chỉnh và nguồn kỳ vọng. Chưa chạy thì không ghi dữ liệu đo đã sẵn sàng.

## 16. Gợi ý tự đối chiếu

### A. Sự kiện nên trả lời câu hỏi nào

Q1 cần REVIEW_STARTED với định nghĩa hành vi thực, voucherId, initialAssignmentId, occurredAt và nguồn/tác nhân phù hợp; mốc tải danh sách không đủ. Q2 cần INITIAL_ASSIGNMENT_RECORDED, dữ kiện đầu vào/quy tắc, cấp thực và mốc đầu. Q3 cần SUBMISSION_EVALUATED hoặc kiểm tra điều kiện, tác động chọn cấp/phân công và trạng thái nguồn.

Q4 cần ASSIGNMENT_CORRECTED nối về phân công đầu, trước/sau, mốc sửa và tác nhân/lý do theo chính sách. Q5 cần nguồn phân biệt đã bắt đầu nhưng thiếu mốc với chưa bắt đầu, qualityState/reason và mốc chốt. Cùng eventId/cùng nội dung nhận lại không tạo phiếu/sự kiện mới; sự kiện khác mã vẫn cần đọc nghĩa/phụ thuộc.

Không cần tên công nghệ cụ thể nếu có dữ liệu/lịch sử/ánh xạ đủ nghĩa, khóa, mốc, phiên bản và khả năng kiểm chứng. Nếu nguồn không thể chứng minh sự kiện, ghi điểm mở/thiếu bằng chứng thay vì gán một giá trị.

### B. Từ điển phải gắn nguồn và vòng đời

12 trường có thể chọn gồm sourceSystem/voucherId, eventId/eventType/schemaVersion, submissionAttemptId, initialAssignmentId, amountVndAtEvaluation, amountValidationOutcome, documentCheckOutcome/evidenceReference, eligibilitySnapshotReference, ruleVersion, assignedTierAtFirst, tierBefore/tierAfter, occurredAt, receivedAt/recordedAt, unitAtSubmission, actorReference/actionSource, qualityState/qualityReason và correctionReference. Mỗi trường cần nghĩa/kiểu/chuẩn hóa/phạm vi duy nhất/nguồn/quyền/thiếu/xung đột và chỉ số dùng.

Một số nội dung có thể tham chiếu tài liệu hoặc ảnh dữ kiện có phiên bản thay vì sao chép toàn bộ, nếu tham chiếu ổn định, đủ quyền, giữ được mốc/phiên bản và có cách kiểm tra không bị sửa âm thầm. Không tham chiếu một bảng hiện tại luôn ghi đè khi cần lịch sử.

### C. DATA-DESIGN-01

V1–V6 là sáu phiếu đủ điều kiện đã phân công; V2 sai cấp ban đầu 1/6, khoảng 16,67%. X1/X2 là hai lỗi đầu vào riêng. WAIT tính được: V1 10, V2 20, V5 15, V6 20; tổng 65, trung bình 16,25 phút. V3 pending tuổi 50 phút tại 09:00; V4 đã bắt đầu thiếu mốc.

R21–R24 có bốn bản nhận nhưng ba sự kiện nghiệp vụ duy nhất (INITIAL, CORRECTED, STARTED) và một phiếu V2. R24 là bản nhận lại EV-START-V2, không phải bắt đầu mới lúc 08:26. V2 giữ cấp đầu trưởng bộ phận, cấp hiện tại giám đốc, cấp kỳ vọng giám đốc; chỉ số sai ban đầu vẫn có một phiếu.

Nhánh V4 biết mốc 08:40: WAIT 25 phút, nhóm đủ mốc tăng từ 4/5 lên 5/5. Trong DATA-DESIGN-01, nhóm đã bắt đầu gồm V1, V2, V4, V5, V6 = năm; ban đầu đủ mốc V1/V2/V5/V6 là 4/5. Sau hiệu chỉnh V4, đủ mốc 5/5 = 100% và tổng WAIT từ 65 lên 90 phút, trung bình nhóm năm 18 phút. V3 pending không đổi vì chưa bắt đầu đến 09:00. Không đổi tỷ lệ sai cấp ban đầu hoặc số lỗi kiểm soát đầu vào.

Cần qualityState/qualityReason, nguồn xác nhận trạng thái đã bắt đầu của V4, eventId/occurredAt/receivedAt và mã phiếu. V3 cần trạng thái chưa bắt đầu, mốc phân công đầu và tuổi chờ tại mốc; không thể dùng trường trống để phân biệt.

Chưa có đủ căn cứ nói thiết kế thu thập đạt mọi mục tiêu dữ liệu: còn các ca đồng thời, lỗi truyền, quyền, dữ liệu tới muộn, xung đột, hiệu chỉnh, nguồn kỳ vọng hai chiều và điều kiện triển khai thật. Bảng tự tính đúng chỉ chứng minh mô hình/ca mẫu, không chứng minh hệ thống thực đã ghi đúng.

### D. Bản thiết kế rút gọn làm mất nghĩa

Chỉ lưu currentTier mất cấp đầu/được kỳ vọng và lịch sử; createdAt/updatedAt không thay phân công/bắt đầu; một cờ started không phân biệt chưa bắt đầu, đã bắt đầu thiếu mốc hoặc chưa xác định; ghi 0 cho thiếu tạo dữ liệu giả; mã lần gửi tạo phiếu mới làm nhân số phiếu và che bản trùng.

Báo cáo updatedAt trừ createdAt đo một khoảng khác, có thể trộn sửa, bổ sung và hoàn tất với chờ. Cần bổ sung khóa/namespace, eventId/attempt, dữ kiện đầu vào/quy tắc phiên bản, phân công đầu, sửa, bắt đầu thực, mốc nguồn/nhận/ghi, qualityState, nguồn/trách nhiệm, đối soát tập và hiệu chỉnh. Chưa cần chọn một cấu trúc bảng cụ thể trong hồ sơ yêu cầu.

### E. Hiệu chỉnh V4 đến muộn

Giữ occurredAt 08:40, receivedAt hoặc recordedAt 09:10, nguồn xác nhận, mã V4/eventId, phiên bản báo cáo chốt 09:00 và lý do cập nhật. Tạo bản hiệu chỉnh cho thời gian chờ và độ đầy đủ mốc của nhóm bị ảnh hưởng: V4 chờ 25; tổng/trung bình nhóm đủ mốc thay đổi theo dữ liệu mới; giữ bản 09:00 và thông báo phạm vi/lý do. PENDING V3 vẫn là trạng thái chưa bắt đầu tại 09:00.

Nếu mốc thực sự là 09:10, đó là sự kiện mới sau chốt, không hiệu chỉnh V4 cũ; đưa vào lượt sau. Không lấy thời điểm nguồn đo biết để thay thời điểm nghiệp vụ. Người cung cấp nguồn/chủ dữ liệu xác nhận, dữ liệu/báo cáo tính lại, kiểm thử kiểm tra và chủ quy trình/người có quyền xem quyết định sử dụng bản hiệu chỉnh.

### F. Phân vai dữ liệu

Định nghĩa bắt đầu cần chủ quy trình/người duyệt xác nhận nghĩa, chủ dữ liệu/nguồn cung cấp sự kiện, kỹ thuật chứng minh cách thu và kiểm thử các ca tải/mở danh sách/đồng thời/thiếu mốc. BA giữ liên kết và điểm mở; người có quyền quyết định cách dùng/chấp nhận giới hạn.

Ánh xạ cấp kỳ vọng/đầu cần chủ quy tắc xác nhận, dữ liệu cung cấp snapshot/quy tắc, kỹ thuật giữ ruleVersion/lịch sử, kiểm thử ca đúng biên/sai rồi sửa, BA truy vết, người dùng/kiểm soát kiểm tra khả năng giải thích. Log lỗi cần vận hành/chủ hệ thống và kiểm thử xác định dữ kiện thiếu, quyền và cách phục hồi.

Ca kiểm chứng phải gồm tiền/chứng từ không hợp lệ, biên, pending/thiếu, bản gửi lại, dữ liệu đến muộn, xung đột/hiệu chỉnh và đối soát nguồn–đích. Chưa có người/nhịp/bằng chứng thì ghi chờ phân công/điểm mở, không gắn dữ liệu đo đã sẵn sàng.

## 17. Mẫu kế hoạch dữ liệu đo trong giải pháp mới

| Trường | Nội dung cần ghi |
|---|---|
| Câu hỏi/đối tượng | Quyết định cần hỗ trợ, phiếu/sự kiện/ý định và cấp hạt |
| Danh mục sự kiện | Ý nghĩa, điều kiện phát sinh, khóa, mốc, nguồn và phiên bản |
| Từ điển dữ liệu | Trường, kiểu/đơn vị, chuẩn hóa, phạm vi duy nhất, quyền và vòng đời |
| Dữ kiện đầu | Snapshot điều kiện tiền/chứng từ/quy tắc/đơn vị tại lần quyết định |
| Lịch sử | Phân công đầu, sửa, bắt đầu/thành công, lỗi, quyết định và tác nhân |
| Dữ liệu chất lượng | Chưa xảy ra, thiếu, trùng, xung đột, đến muộn, hiệu chỉnh và lý do |
| Nguồn/ánh xạ | Nơi phát sinh/nhận/ghi, khóa nối và kiểm tra đầy đủ hai chiều |
| Cửa sổ/lịch | Chọn nhóm, mốc chốt, cập nhật/công bố, hiệu chỉnh và múi giờ |
| Phép tính | Công thức, mẫu số, trọng số/phân vị, nhóm rỗng và ngoại lệ |
| Bảo vệ | Không lặp tác động, không mất lịch sử, không đưa chưa đủ điều kiện đi tiếp |
| Kiểm chứng | Ca biên/thiếu/trùng/đến muộn, nguồn đầu/đích, kết quả và giới hạn |
| Trách nhiệm | Người xác nhận nghĩa, cung cấp, thực hiện, kiểm chứng và hành động |
| Phiên bản/thay đổi | Hiệu lực, hiệu chỉnh, cách tính lại lịch sử và quyết định thay thế |
| Kết luận | Phần có thể dùng, phần chưa đủ, điều bị chặn và không được suy ra |

Thiết kế dữ liệu đo tốt giúp giải pháp mới lưu được điều người dùng và người quyết định cần biết, với mốc, khóa và nguồn đủ để giải thích. Nó không đòi thu mọi thứ; nó đòi thu đúng nghĩa, bảo vệ lịch sử và làm lộ phần chưa có bằng chứng trước khi chỉ số được dùng để đánh giá công việc hoặc giá trị.
