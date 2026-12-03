# Security metric

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích security metric (chỉ số an toàn thông tin) và vai trò của chỉ số trong quản trị rủi ro.
- Phân biệt KPI, KRI, KCI, chỉ số đầu vào, chỉ số dẫn dắt và chỉ số kết quả.
- Chuyển mục tiêu quản trị, khẩu vị rủi ro và yêu cầu kiểm soát thành chỉ số có định nghĩa rõ ràng.
- Thiết kế công thức, nguồn dữ liệu, phạm vi, tần suất, chủ sở hữu, đường cơ sở và ngưỡng cảnh báo.
- Đánh giá chất lượng dữ liệu, xu hướng, giới hạn và khả năng diễn giải của chỉ số.
- Xây dựng báo cáo phù hợp với lãnh đạo, chủ sở hữu rủi ro và người vận hành.
- Dùng kết quả đo để ưu tiên hành động, theo dõi rủi ro còn lại và cung cấp bằng chứng quản trị.

## 1. Security metric là gì?

**Security metric (chỉ số an toàn thông tin) là phép đo hoặc chỉ báo được xác định có chủ đích để mô tả một khía cạnh của trạng thái bảo mật, mức rủi ro, hiệu lực kiểm soát hoặc kết quả của hoạt động quản trị an toàn thông tin.** Chỉ số biến dữ liệu vận hành và bằng chứng thành thông tin có thể theo dõi, so sánh và sử dụng để ra quyết định.

Trong quản trị rủi ro an toàn thông tin, tổ chức cần biết rủi ro nào đang tăng, kiểm soát nào hoạt động, hành động khắc phục nào bị chậm, nghĩa vụ nào chưa được đáp ứng và nguồn lực nào cần ưu tiên. Một nhận định như “quy trình quản lý truy cập đang tốt hơn” khó đánh giá nếu không có tiêu chí đo. Chỉ số có thể cho biết tỷ lệ tài khoản đặc quyền được rà soát đúng hạn, số quyền xung đột còn mở và thời gian thu hồi quyền sau khi nhân viên nghỉ việc.

Ví dụ, chỉ số “tỷ lệ lỗ hổng nghiêm trọng được xử lý đúng hạn” có thể hỗ trợ đánh giá năng lực quản lý lỗ hổng. Nhưng để diễn giải đúng, cần biết lỗ hổng nào thuộc phạm vi, mức độ nghiêm trọng được xác định theo tiêu chí nào, thời hạn bắt đầu từ khi nào, hệ thống nào bị loại trừ và nguồn dữ liệu nào xác nhận việc khắc phục. Nếu thiếu định nghĩa, hai đơn vị có thể báo cáo cùng tên chỉ số nhưng đo những điều khác nhau.

Chỉ số không tự động làm giảm rủi ro. Giá trị của nó nằm ở việc giúp phát hiện thay đổi, kiểm tra giả định, xác định hành động và theo dõi kết quả. Một dashboard có nhiều biểu đồ nhưng không dẫn đến quyết định hoặc hành động cụ thể chưa chắc giúp quản trị tốt hơn.

## 2. Phân biệt metric, measure, indicator và target

Các thuật ngữ có thể được dùng khác nhau giữa tổ chức. Điều quan trọng là quy định cách hiểu thống nhất.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Measure (phép đo) | Giá trị thu thập trực tiếp từ một sự kiện hoặc đối tượng. | Số tài khoản đặc quyền đang hoạt động. |
| Metric (chỉ số) | Phép đo được định nghĩa và xử lý theo quy tắc để trả lời một câu hỏi. | Tỷ lệ tài khoản đặc quyền được rà soát trong kỳ. |
| Indicator (chỉ báo) | Thông tin dùng để nhận biết trạng thái, xu hướng hoặc khả năng vượt ngưỡng. | Số rủi ro cao có xu hướng tăng trong hai quý. |
| Target (mục tiêu) | Mức kết quả tổ chức muốn đạt trong một thời hạn. | 95% yêu cầu thu hồi quyền được hoàn tất trong SLA nội bộ. |
| Threshold (ngưỡng) | Mức kích hoạt cảnh báo, điều tra hoặc chuyển cấp. | Có bất kỳ tài khoản quản trị không rõ chủ sở hữu nào thì chuyển cấp. |
| Baseline (đường cơ sở) | Giá trị hoặc trạng thái tham chiếu để so sánh. | Tỷ lệ rà soát quyền của quý trước. |

Target và threshold không nhất thiết giống nhau. Target mô tả kết quả mong muốn; threshold xác định khi nào cần hành động. Một chỉ số có thể đạt target tổng thể nhưng vẫn chạm một threshold nghiêm trọng ở một hệ thống cụ thể.

## 3. Các nhóm chỉ số thường gặp

### KPI – Key Performance Indicator

KPI (chỉ số hiệu suất chính) đo mức độ hoàn thành một mục tiêu hoặc hoạt động. Trong an toàn thông tin, KPI có thể theo dõi tiến độ rà soát quyền, thời gian xử lý yêu cầu, tỷ lệ hoàn thành đào tạo hoặc tỷ lệ hành động khắc phục đúng hạn.

KPI cần gắn với mục tiêu và kết quả mong muốn. Chỉ đếm số cuộc họp, số tài liệu hoặc số ticket đã đóng có thể phản ánh khối lượng công việc nhưng chưa chắc cho biết kiểm soát có hiệu quả.

### KRI – Key Risk Indicator

KRI (chỉ số rủi ro chính) cung cấp tín hiệu về mức độ hoặc xu hướng rủi ro có thể ảnh hưởng đến mục tiêu. Ví dụ: số rủi ro cao quá hạn, tỷ lệ hệ thống trọng yếu có lỗ hổng nghiêm trọng chưa xử lý, số nhà cung cấp trọng yếu có phát hiện chưa khắc phục hoặc tỷ lệ tài khoản đặc quyền không có chủ sở hữu.

KRI thường được so sánh với khẩu vị rủi ro, ngưỡng cảnh báo hoặc giới hạn đã được phê duyệt. Khi vượt ngưỡng, cần có hành động, người chịu trách nhiệm và thời hạn xem xét.

### KCI – Key Control Indicator

KCI (chỉ số kiểm soát chính) theo dõi việc thiết kế, triển khai hoặc vận hành một kiểm soát. Ví dụ: tỷ lệ thay đổi sản xuất có phê duyệt độc lập; tỷ lệ bản sao lưu được kiểm thử khôi phục; tỷ lệ rà soát quyền hoàn thành đúng kỳ.

KCI giúp đánh giá kiểm soát có đang thực hiện theo yêu cầu hay không. Tuy nhiên, một KCI tốt không tự chứng minh rủi ro đã được giảm xuống mức chấp nhận; cần xem kiểm soát có xử lý đúng nguyên nhân và phạm vi rủi ro không.

### Chỉ số đầu vào, quá trình và kết quả

| Nhóm | Đo lường | Ví dụ |
|---|---|---|
| Input (đầu vào) | Nguồn lực được cung cấp. | Số giờ đào tạo, ngân sách kiểm thử, số nhân sự trực SOC. |
| Process (quá trình) | Hoạt động được thực hiện như thế nào. | Tỷ lệ đánh giá nhà cung cấp hoàn thành trước khi ký hợp đồng. |
| Output (đầu ra) | Sản phẩm trực tiếp của hoạt động. | Số hệ thống đã được rà soát cấu hình. |
| Outcome (kết quả) | Thay đổi về trạng thái hoặc rủi ro. | Giảm số quyền truy cập không cần thiết còn hiệu lực. |

Đo đầu vào và đầu ra hữu ích cho quản lý năng lực, nhưng tổ chức cần theo dõi cả kết quả để biết hoạt động có cải thiện tình trạng rủi ro hay không.

### Leading và lagging indicator

- **Leading indicator (chỉ báo dẫn dắt):** cho tín hiệu sớm về điều kiện có thể làm rủi ro tăng hoặc giảm. Ví dụ: số hệ thống chưa vá lỗ hổng có thể bị khai thác, số quyền đặc quyền chưa được rà soát.
- **Lagging indicator (chỉ báo kết quả):** phản ánh sự kiện hoặc hậu quả đã xảy ra. Ví dụ: số sự cố xác nhận, thời gian gián đoạn, số hồ sơ bị ảnh hưởng hoặc tổn thất thực tế.

Leading indicator hỗ trợ phòng ngừa nhưng không phải lúc nào cũng dự báo chính xác. Lagging indicator hữu ích để đánh giá kết quả nhưng thường chỉ cho biết vấn đề sau khi đã xảy ra. Một hệ thống đo lường tốt kết hợp cả hai.

## 4. Bắt đầu từ mục tiêu quản trị và câu hỏi cần trả lời

Không nên bắt đầu bằng việc chọn dữ liệu nào đang dễ lấy. Trước tiên, xác định quyết định hoặc câu hỏi mà chỉ số cần hỗ trợ.

Ví dụ:

| Mục tiêu quản trị | Câu hỏi cần trả lời | Chỉ số có thể dùng |
|---|---|---|
| Giảm rủi ro truy cập trái phép | Quyền nhạy cảm có được cấp đúng và rà soát không? | Tỷ lệ quyền nhạy cảm được phê duyệt/rà soát; số quyền không có chủ sở hữu. |
| Cải thiện xử lý lỗ hổng | Lỗ hổng có được xử lý theo mức rủi ro và thời hạn không? | Tỷ lệ lỗ hổng nghiêm trọng quá SLA; tuổi trung vị của lỗ hổng mở. |
| Nâng hiệu lực ứng phó sự cố | Tổ chức phát hiện, phân loại và xử lý đủ nhanh không? | Thời gian phát hiện, thời gian phân loại, thời gian cô lập và tỷ lệ hành động sau sự cố đúng hạn. |
| Giảm rủi ro nhà cung cấp | Nhà cung cấp trọng yếu có được thẩm định và giám sát không? | Tỷ lệ nhà cung cấp trọng yếu được đánh giá; số phát hiện cao quá hạn. |
| Duy trì liên tục kinh doanh | Khả năng khôi phục có đáp ứng mục tiêu không? | Tỷ lệ kiểm thử đạt RTO/RPO; số khoảng cách khôi phục còn mở. |
| Cải thiện quản trị rủi ro | Rủi ro vượt khẩu vị có được xử lý và chuyển cấp không? | Số rủi ro vượt ngưỡng chưa có quyết định; tỷ lệ kế hoạch xử lý quá hạn. |

Một chỉ số nên có người sử dụng cụ thể. Lãnh đạo có thể cần xu hướng và mức vượt khẩu vị; chủ sở hữu kiểm soát cần danh sách ngoại lệ; người vận hành cần dữ liệu chi tiết để xử lý ticket. Một báo cáo duy nhất khó đáp ứng tốt mọi mục đích.

## 5. Thiết kế một chỉ số có thể sử dụng

Một chỉ số tốt cần có định nghĩa rõ, dữ liệu có thể kiểm chứng và mối liên hệ với quyết định. Có thể thiết kế theo các bước sau.

### Bước 1: Xác định mục tiêu và phạm vi

Viết rõ chỉ số dùng để theo dõi điều gì, áp dụng cho đơn vị, hệ thống, loại dữ liệu hoặc nhóm nhà cung cấp nào. Xác định cả phần nằm ngoài phạm vi và lý do loại trừ.

### Bước 2: Định nghĩa đối tượng được đếm

Xác định thế nào là một tài khoản, lỗ hổng, sự cố, yêu cầu, rủi ro, kiểm soát hoặc nhà cung cấp thuộc mẫu số. Tránh các từ không rõ như “đã xử lý”, “đúng hạn”, “trọng yếu” nếu chưa có định nghĩa.

### Bước 3: Chọn công thức

Với tỷ lệ, xác định tử số, mẫu số, điều kiện tính, thời điểm chốt dữ liệu và cách xử lý bản ghi trùng, bị hủy hoặc chưa xác minh. Với thời gian, xác định điểm bắt đầu, điểm kết thúc, đơn vị đo và cách xử lý thời gian chờ.

### Bước 4: Xác định nguồn dữ liệu

Ghi hệ thống nguồn, trường dữ liệu, người cung cấp, cách trích xuất, quyền truy cập và cách xác minh. Ưu tiên nguồn có thể truy vết như IAM, ticket, CMDB, SIEM, scanner, hệ thống backup hoặc sổ đăng ký rủi ro.

### Bước 5: Thiết lập đường cơ sở và mục tiêu

Đo hiện trạng trước khi đặt target. Xem xét lịch sử, xu hướng, năng lực, khẩu vị rủi ro, yêu cầu nội bộ và bối cảnh. Không lấy một con số tùy ý hoặc sao chép mục tiêu của tổ chức khác.

### Bước 6: Đặt ngưỡng và hành động

Xác định mức bình thường, cảnh báo và chuyển cấp. Mỗi ngưỡng cần nêu ai nhận cảnh báo, ai điều tra, quyết định nào cần đưa ra và trong thời hạn nào.

### Bước 7: Phân công chủ sở hữu và rà soát

Chỉ định metric owner chịu trách nhiệm định nghĩa, chất lượng và giải thích; data owner chịu trách nhiệm nguồn dữ liệu; người nhận báo cáo chịu trách nhiệm quyết định/hành động.

### Bước 8: Kiểm tra trước khi đưa vào báo cáo

Thử tính trên một số kỳ dữ liệu, đối chiếu với nguồn, kiểm tra các trường hợp biên và xác nhận người dùng hiểu đúng ý nghĩa. Nếu chỉ số không ổn định hoặc không thể hành động dựa trên nó, cần sửa định nghĩa.

## 6. Metric definition sheet

Nên duy trì một danh mục định nghĩa chỉ số (metric catalog) để tránh mỗi nhóm tính theo một cách.

| Trường | Nội dung |
|---|---|
| Metric ID/name | Mã và tên duy nhất. |
| Objective | Mục tiêu quản trị mà chỉ số hỗ trợ. |
| Type | KPI, KRI, KCI, leading hoặc lagging. |
| Definition | Mô tả chính xác điều được đo. |
| Scope/population | Hệ thống, đơn vị, người dùng, dữ liệu và kỳ thuộc phạm vi. |
| Numerator | Tử số và điều kiện được tính. |
| Denominator | Mẫu số và điều kiện được tính. |
| Formula/unit | Công thức, đơn vị và cách làm tròn. |
| Data source | Hệ thống nguồn, bảng/trường dữ liệu và phương pháp trích xuất. |
| Frequency | Tần suất thu thập, tính toán và báo cáo. |
| Owner | Người sở hữu chỉ số và người sở hữu dữ liệu. |
| Baseline | Giá trị tham chiếu và kỳ đo. |
| Target | Mục tiêu và thời hạn đạt. |
| Thresholds | Ngưỡng cảnh báo, chuyển cấp và hành động. |
| Limitations | Giới hạn, giả định, ngoại lệ và độ tin cậy. |
| Evidence | Báo cáo nguồn, truy vấn, log hoặc hồ sơ kiểm chứng. |
| Version/review date | Phiên bản định nghĩa, người phê duyệt và ngày rà soát. |

Metric definition sheet cần được quản lý phiên bản. Nếu thay đổi công thức hoặc phạm vi, phải ghi ngày hiệu lực và xem xét khả năng so sánh với dữ liệu lịch sử.

## 7. Công thức và cách tính

### Tỷ lệ phần trăm

Một công thức thường gặp:

\[
\text{Tỷ lệ} = \frac{\text{Số trường hợp đáp ứng điều kiện}}{\text{Tổng số trường hợp thuộc phạm vi}} \times 100\%
\]

Ví dụ, trong kỳ có 180 yêu cầu rà soát quyền thuộc phạm vi; 162 yêu cầu được hoàn tất đúng hạn và có bằng chứng. Tỷ lệ hoàn tất đúng hạn là:

\[
\frac{162}{180}\times 100\% = 90\%
\]

Con số 90% chỉ có ý nghĩa nếu “yêu cầu thuộc phạm vi”, “hoàn tất”, “đúng hạn” và “có bằng chứng” đã được định nghĩa.

### Thời gian xử lý

\[
\text{Thời gian xử lý} = \text{Thời điểm kết thúc} - \text{Thời điểm bắt đầu}
\]

Có thể dùng trung bình, trung vị hoặc phân vị cao (ví dụ P90). Trung vị ít bị ảnh hưởng bởi một số trường hợp cực dài; P90 cho thấy trải nghiệm của nhóm yêu cầu chậm hơn. Cần công bố phương pháp, múi giờ, thời gian làm việc và cách tính thời gian chờ bên ngoài.

### Số lượng và tỷ lệ tồn đọng

Số lượng tuyệt đối hữu ích khi phạm vi ổn định. Khi quy mô thay đổi, cần chuẩn hóa theo mẫu số phù hợp, chẳng hạn số lỗ hổng nghiêm trọng trên 100 tài sản được quét hoặc số sự cố trên 1.000 thiết bị đang quản lý. Chuẩn hóa không thay thế việc báo cáo số tuyệt đối khi mỗi trường hợp đều có ý nghĩa.

### Xu hướng và thay đổi

\[
\text{Mức thay đổi} = \text{Giá trị kỳ này} - \text{Giá trị kỳ trước}
\]

\[
\text{Tỷ lệ thay đổi} = \frac{\text{Giá trị kỳ này} - \text{Giá trị kỳ trước}}{\text{Giá trị kỳ trước}} \times 100\%
\]

Nếu kỳ trước bằng 0, tỷ lệ thay đổi không xác định theo công thức này; cần báo cáo giá trị tuyệt đối hoặc dùng cách diễn giải phù hợp, không tự thay mẫu số bằng một số tùy ý.

### Tránh công thức gây hiểu nhầm

- Không cộng các chỉ số có đơn vị hoặc ý nghĩa khác nhau thành một điểm tổng hợp nếu không có mô hình và trọng số được phê duyệt.
- Không tính tỷ lệ khi mẫu số bằng 0; hiển thị “không có dữ liệu/không áp dụng” theo định nghĩa.
- Không loại các trường hợp quá hạn hoặc thất bại khỏi mẫu số chỉ để cải thiện kết quả.
- Không gộp hệ thống có mức rủi ro rất khác nhau mà không phân tầng.
- Không làm tròn quá sớm khiến thay đổi nhỏ hoặc vi phạm ngưỡng bị che khuất.

## 8. Đường cơ sở, mục tiêu và ngưỡng cảnh báo

### Đường cơ sở

Baseline cho biết trạng thái ban đầu hoặc mức tham chiếu. Có thể dùng một kỳ trước, trung bình nhiều kỳ hoặc giá trị đã được xác minh. Cần xem tính mùa vụ, thay đổi phạm vi và sự kiện bất thường. Một kỳ có sự cố lớn không nhất thiết đại diện cho mức thông thường, nhưng không nên xóa khỏi lịch sử; cần ghi chú bối cảnh.

### Mục tiêu

Target cần gắn với mục tiêu quản trị và khả năng thực tế. Ví dụ, tổ chức có thể đặt mục tiêu giảm số rủi ro cao quá hạn qua từng quý. Mục tiêu nên có thời hạn, người chịu trách nhiệm và kế hoạch đạt được.

### Ngưỡng

Ngưỡng có thể được thiết kế theo nhiều vùng:

| Vùng | Ý nghĩa | Phản ứng |
|---|---|---|
| Bình thường | Kết quả nằm trong mức kỳ vọng. | Tiếp tục giám sát và rà soát theo lịch. |
| Cảnh báo | Xu hướng hoặc giá trị cho thấy rủi ro có thể vượt khẩu vị. | Điều tra nguyên nhân, lập hành động và theo dõi sát hơn. |
| Vượt ngưỡng | Giới hạn đã phê duyệt bị vượt hoặc có điều kiện chuyển cấp. | Thông báo cấp có thẩm quyền, đánh giá rủi ro và quyết định xử lý. |

Không phải chỉ số nào cũng phù hợp với ba vùng màu. Một sự kiện hiếm nhưng nghiêm trọng có thể cần ngưỡng “bất kỳ trường hợp nào” thay vì đợi tỷ lệ vượt một mức. Ví dụ, một tài khoản đặc quyền không rõ chủ sở hữu có thể cần xử lý ngay.

### Liên kết với khẩu vị rủi ro

KRI nên phản ánh ngưỡng rủi ro mà tổ chức đã phê duyệt. Nếu khẩu vị rủi ro cho phép một số ngoại lệ có kiểm soát, chỉ số cần phân biệt ngoại lệ được phê duyệt còn hiệu lực với ngoại lệ quá hạn hoặc không có người chịu trách nhiệm.

Khi vượt ngưỡng, báo cáo phải cho biết rủi ro nào bị ảnh hưởng, tác động tiềm tàng, biện pháp hiện tại, rủi ro còn lại, người quyết định và ngày cần xem xét lại. Không nên coi màu đỏ trên dashboard là một quyết định chấp nhận hoặc từ chối rủi ro.

## 9. Chất lượng dữ liệu và độ tin cậy của chỉ số

Một chỉ số chỉ đáng tin khi dữ liệu đầu vào đủ chất lượng và cách tính nhất quán.

### Các chiều chất lượng dữ liệu

- **Accuracy (độ chính xác):** giá trị phản ánh đúng sự kiện hoặc trạng thái.
- **Completeness (độ đầy đủ):** không bỏ sót đối tượng thuộc phạm vi.
- **Timeliness (tính kịp thời):** dữ liệu được cập nhật đủ nhanh để hỗ trợ quyết định.
- **Consistency (tính nhất quán):** định nghĩa và cách tính giống nhau giữa hệ thống/kỳ báo cáo.
- **Validity (tính hợp lệ):** dữ liệu tuân theo định dạng, miền giá trị và quy tắc đã định.
- **Traceability (khả năng truy vết):** có thể lần từ con số đến bản ghi nguồn và phương pháp tính.

### Kiểm tra chất lượng

Có thể thực hiện:

1. Đối chiếu tổng số với hệ thống nguồn và báo cáo độc lập.
2. Kiểm tra bản ghi trùng, thiếu, sai định dạng và thời gian bất thường.
3. Lấy mẫu để xác minh điều kiện được tính vào tử số/mẫu số.
4. Kiểm tra quyền truy cập và thay đổi đối với truy vấn hoặc bảng dữ liệu.
5. Ghi nhận thời điểm trích xuất, bộ lọc, phiên bản truy vấn và người thực hiện.
6. So sánh kết quả với kỳ trước và điều tra biến động bất thường.
7. Ghi độ trễ dữ liệu và các nguồn chưa được tích hợp.

Nếu dữ liệu chưa đầy đủ, cần công bố giới hạn. Ví dụ, tỷ lệ vá lỗi chỉ bao phủ máy chủ được scanner nhìn thấy; các tài sản không kết nối hoặc không được quét không thể tự động coi là không có lỗ hổng.

### Data lineage và bằng chứng

Data lineage mô tả luồng từ nguồn dữ liệu, bước xử lý, phép tính đến báo cáo. Lưu truy vấn, tham số, bộ lọc, thời gian chạy và phiên bản định nghĩa giúp tái tạo kết quả. Với chỉ số quan trọng, cần có người khác có thể kiểm tra độc lập cách tính.

## 10. Danh mục security metric theo miền quản trị

Không cần triển khai tất cả chỉ số cùng lúc. Tổ chức nên chọn một tập nhỏ liên quan trực tiếp đến mục tiêu, rủi ro trọng yếu và khả năng thu thập dữ liệu.

### Quản trị và rủi ro

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Rủi ro cao quá hạn | Số rủi ro cao có ngày xử lý đã qua nhưng chưa có quyết định hợp lệ. | Rủi ro nào cần chuyển cấp? |
| Rủi ro vượt khẩu vị chưa có quyết định | Số rủi ro vượt ngưỡng chưa có phê duyệt xử lý/chấp nhận theo thẩm quyền. | Ai cần quyết định và khi nào? |
| Tỷ lệ kế hoạch xử lý đúng hạn | Hành động hoàn tất đúng hạn và được xác minh / tổng hành động đến hạn trong kỳ. | Kế hoạch giảm rủi ro có tiến triển không? |
| Tỷ lệ rủi ro có chủ sở hữu | Rủi ro đang mở có owner / tổng rủi ro đang mở. | Có ai chịu trách nhiệm cho từng rủi ro? |

### Quản lý kiểm soát

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Tỷ lệ kiểm soát trọng yếu được kiểm tra | Kiểm soát đã kiểm tra theo kế hoạch / kiểm soát trọng yếu đến hạn. | Có bằng chứng kiểm tra hiệu lực không? |
| Tỷ lệ kiểm soát thất bại | Mẫu kiểm tra không đạt / tổng mẫu hợp lệ đã kiểm tra. | Kiểm soát nào cần cải thiện? |
| Tỷ lệ phát hiện lặp lại | Phát hiện lặp lại cùng nguyên nhân / tổng phát hiện được xem xét. | Hành động trước đó có xử lý nguyên nhân không? |
| Ngoại lệ kiểm soát quá hạn | Số ngoại lệ vượt ngày hết hạn hoặc chưa được tái phê duyệt. | Có ngoại lệ nào đang tồn tại ngoài thẩm quyền? |

### Quản lý truy cập và IAM

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Rà soát quyền đúng hạn | Đợt rà soát hoàn tất đúng hạn và có quyết định / đợt rà soát đến hạn. | Quyền còn phù hợp với nhiệm vụ không? |
| Tài khoản đặc quyền không có owner | Số tài khoản đặc quyền không có chủ sở hữu xác nhận. | Có quyền quản trị không rõ trách nhiệm không? |
| Thu hồi quyền đúng SLA | Yêu cầu thu hồi hoàn tất trong SLA / tổng yêu cầu thu hồi đủ điều kiện. | Quyền không còn cần thiết được gỡ nhanh không? |
| Xung đột SoD chưa xử lý | Số xung đột đang tồn tại chưa có biện pháp/ngoại lệ hợp lệ. | Có tổ hợp quyền nguy hiểm nào còn mở? |

### Quản lý lỗ hổng và cấu hình

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Lỗ hổng nghiêm trọng quá SLA | Số lỗ hổng nghiêm trọng quá thời hạn khắc phục đã định. | Tài sản nào đang phơi lộ rủi ro cao? |
| Tuổi lỗ hổng mở | Trung vị/P90 số ngày từ phát hiện đến hiện tại của lỗ hổng chưa đóng. | Lỗ hổng tồn tại bao lâu? |
| Tài sản chưa được quét | Số tài sản thuộc phạm vi chưa có kết quả quét trong chu kỳ. | Có điểm mù về tài sản không? |
| Sai lệch cấu hình trọng yếu | Số cấu hình không phù hợp baseline đã phê duyệt. | Hệ thống nào lệch chuẩn? |

### Sự cố và ứng phó

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Thời gian phát hiện (MTTD) | Thời gian từ điểm bắt đầu sự cố theo định nghĩa đến khi được phát hiện. | Tổ chức phát hiện sự cố nhanh đến đâu? |
| Thời gian phản ứng (MTTR/response time) | Thời gian từ phát hiện/tiếp nhận đến hành động phản ứng được định nghĩa. | Hành động đầu tiên có được thực hiện kịp thời? |
| Thời gian cô lập | Thời gian từ phát hiện đến khi phạm vi bị ảnh hưởng được cô lập theo tiêu chí. | Khả năng hạn chế lan rộng ra sao? |
| Hành động sau sự cố quá hạn | Số hành động khắc phục sau sự cố quá hạn. | Nguyên nhân có được xử lý đến cùng? |

MTTR có thể được dùng với các định nghĩa khác nhau, chẳng hạn mean time to respond, repair hoặc recover. Cần ghi rõ cách dùng, điểm bắt đầu và điểm kết thúc; không chỉ ghi “MTTR” mà không giải thích.

### Nhà cung cấp và bên thứ ba

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Nhà cung cấp trọng yếu được thẩm định | Nhà cung cấp trọng yếu có đánh giá hợp lệ / tổng nhà cung cấp trọng yếu thuộc phạm vi. | Phụ thuộc quan trọng đã được đánh giá chưa? |
| Phát hiện cao của nhà cung cấp quá hạn | Số phát hiện mức cao chưa khắc phục sau hạn cam kết. | Rủi ro bên thứ ba nào cần xử lý? |
| Thông báo sự cố đúng hạn | Thông báo thuộc phạm vi nhận đúng hạn / tổng thông báo thuộc phạm vi. | Nhà cung cấp có thực hiện nghĩa vụ thông báo? |
| Thay đổi nhà thầu phụ được đánh giá | Thay đổi đã đánh giá trước/đúng thời điểm / tổng thay đổi cần đánh giá. | Rủi ro chuỗi cung ứng có được kiểm soát? |

### Liên tục kinh doanh và phục hồi

| Chỉ số | Công thức/định nghĩa tham khảo | Câu hỏi quản trị |
|---|---|---|
| Kiểm thử đạt RTO | Lần kiểm thử đạt RTO / tổng lần kiểm thử hợp lệ. | Dịch vụ có phục hồi trong mục tiêu? |
| Kiểm thử đạt RPO | Lần kiểm thử đạt RPO / tổng lần kiểm thử hợp lệ. | Mức mất dữ liệu có nằm trong giới hạn? |
| Backup restore thành công | Lần khôi phục đạt tiêu chí dữ liệu và ứng dụng / tổng lần thử. | Backup có thể sử dụng khi cần? |
| Khoảng cách phục hồi còn mở | Số hệ thống/hoạt động có năng lực thực tế không đáp ứng mục tiêu. | Cần đầu tư hoặc xử lý phụ thuộc nào? |

## 11. Chọn bộ chỉ số phù hợp, tránh đo quá nhiều

Một chương trình đo lường nên bắt đầu với một số ít chỉ số có ý nghĩa và mở rộng theo nhu cầu. Có thể dùng các tiêu chí lựa chọn:

- Gắn trực tiếp với mục tiêu, rủi ro trọng yếu hoặc nghĩa vụ.
- Có thể tác động đến quyết định hoặc hành động.
- Có nguồn dữ liệu đủ tin cậy và tần suất phù hợp.
- Có định nghĩa ổn định và người chịu trách nhiệm.
- Có thể phân tầng theo hệ thống, dữ liệu, đơn vị hoặc nhà cung cấp.
- Không tạo động cơ che giấu sự cố hoặc tối ưu số liệu thay vì giảm rủi ro.
- Chi phí thu thập và duy trì tương xứng với giá trị thông tin.

Không nên chọn chỉ số chỉ vì công cụ có sẵn biểu đồ. Nếu một chỉ số không trả lời câu hỏi quản trị nào và không có người sử dụng, cần xem xét bỏ hoặc thay thế.

### Bộ chỉ số tối thiểu theo mục tiêu

Ví dụ, để theo dõi rủi ro truy cập, một bộ chỉ số ban đầu có thể gồm:

1. Tỷ lệ rà soát quyền nhạy cảm hoàn tất đúng hạn.
2. Số tài khoản đặc quyền không có owner.
3. Tỷ lệ thu hồi quyền đúng SLA.
4. Số xung đột SoD chưa được xử lý.
5. Số ngoại lệ quyền quá hạn.

Năm chỉ số này cung cấp các góc nhìn bổ sung: mức độ rà soát, quyền không rõ trách nhiệm, tốc độ thu hồi, xung đột và ngoại lệ. Chúng không thay thế việc kiểm tra mẫu quyền thực tế.

## 12. Phân tích, diễn giải và đặt câu hỏi với dữ liệu

Một con số không tự giải thích nguyên nhân. Người báo cáo cần xem xu hướng, phân nhóm, bối cảnh và dữ liệu hỗ trợ.

### So sánh theo thời gian

Theo dõi nhiều kỳ giúp nhận biết xu hướng. Cần chú thích thay đổi về phạm vi, công cụ, cách tính hoặc chính sách. Nếu số lượng tài sản được đưa vào hệ thống tăng mạnh, số lỗ hổng phát hiện có thể tăng dù mức bảo mật không xấu đi.

### Phân tầng dữ liệu

Có thể phân tích theo:

- Mức độ quan trọng của hệ thống.
- Loại dữ liệu và mức phân loại.
- Đơn vị kinh doanh hoặc khu vực.
- Mức độ rủi ro và trạng thái xử lý.
- Nhà cung cấp, dịch vụ và nhà thầu phụ.
- Loại sự cố, nguyên nhân và kênh phát hiện.
- Quyền thông thường, quyền nhạy cảm và quyền đặc quyền.

Phân tầng giúp tránh việc một kết quả tốt ở nhóm lớn che khuất nhóm nhỏ nhưng trọng yếu.

### Kết hợp định lượng và định tính

Khi số liệu không phản ánh đầy đủ bối cảnh, cần bổ sung nhận định có căn cứ. Ví dụ, số sự cố giảm nhưng các sự cố còn lại tập trung vào một hệ thống trọng yếu; hoặc số lỗ hổng quá hạn giảm do tài sản bị loại khỏi scanner. Báo cáo cần giải thích những thay đổi như vậy.

### Tìm nguyên nhân thay vì chỉ mô tả biến động

Khi chỉ số vượt ngưỡng, cần xác định nguyên nhân: thiếu nhân lực, phụ thuộc nhà cung cấp, lỗi quy trình, công cụ không bao phủ, quyền phê duyệt chậm hay hành động khắc phục không hiệu lực. Mỗi nguyên nhân cần dẫn đến hành động có owner và thời hạn.

## 13. Dashboard và báo cáo theo đối tượng

Dashboard nên giúp người xem nhanh chóng hiểu trạng thái, xu hướng, ngoại lệ và quyết định cần đưa ra. Không nên nhồi quá nhiều chỉ số vào một màn hình.

### Báo cáo cho lãnh đạo

Lãnh đạo thường cần:

- Rủi ro trọng yếu và thay đổi so với kỳ trước.
- Chỉ số vượt khẩu vị hoặc ngưỡng đã phê duyệt.
- Các sự cố lớn và ảnh hưởng đến mục tiêu kinh doanh.
- Khoảng cách kiểm soát và hành động khắc phục quá hạn.
- Rủi ro bên thứ ba, khả năng phục hồi và nghĩa vụ cần quyết định.
- Nguồn lực, đầu tư hoặc quyết định cần phê duyệt.

Nên trình bày xu hướng, mức độ, tác động và hành động đề xuất. Lãnh đạo không cần xem mọi ticket kỹ thuật, nhưng cần truy cập được chi tiết khi cần.

### Báo cáo cho chủ sở hữu rủi ro/control

Nhóm này cần danh sách rủi ro, kiểm soát, phát hiện, owner, hạn xử lý, ngoại lệ, bằng chứng và xu hướng theo phạm vi chịu trách nhiệm. Báo cáo cần giúp xác định việc nào cần làm ngay.

### Báo cáo vận hành

Người vận hành cần dữ liệu chi tiết, bộ lọc, ticket, hệ thống nguồn, thời gian, trạng thái và hướng dẫn chuyển cấp. Chỉ số tổng hợp cần có khả năng drill-down đến bản ghi liên quan.

### Cấu trúc báo cáo định kỳ

Một báo cáo có thể gồm:

1. Kỳ báo cáo, phạm vi và chất lượng dữ liệu.
2. Tóm tắt trạng thái và thay đổi chính.
3. Chỉ số trọng yếu so với baseline, target và threshold.
4. Rủi ro vượt ngưỡng, sự cố và phát hiện đáng chú ý.
5. Hành động đã hoàn tất, quá hạn và phụ thuộc.
6. Rủi ro còn lại và ngoại lệ cần xem xét.
7. Quyết định cần lãnh đạo hoặc chủ sở hữu đưa ra.
8. Phụ lục định nghĩa và liên kết bằng chứng.

## 14. Trách nhiệm và quản trị chỉ số

Chỉ số cần được quản lý như một tài sản thông tin có định nghĩa, nguồn và chủ sở hữu.

| Vai trò | Trách nhiệm |
|---|---|
| Metric owner | Định nghĩa chỉ số, phạm vi, công thức, mục tiêu, ngưỡng và diễn giải. |
| Data owner | Bảo đảm dữ liệu nguồn có chủ sở hữu, quyền truy cập và chất lượng phù hợp. |
| Data producer/system owner | Thu thập, lưu và cung cấp dữ liệu theo quy trình. |
| Analyst/reporting owner | Tính toán, kiểm tra, phân tích và tạo báo cáo. |
| Control/risk owner | Giải thích biến động, xác nhận phát hiện và thực hiện hành động. |
| Risk/compliance function | Kiểm tra sự liên kết với khẩu vị rủi ro, nghĩa vụ và phương pháp quản trị. |
| Internal audit/assurance | Đánh giá độc lập phương pháp, nguồn dữ liệu và bằng chứng khi thuộc phạm vi. |
| Lãnh đạo có thẩm quyền | Phê duyệt mục tiêu/ngưỡng quan trọng, xem xét vượt ngưỡng và quyết định nguồn lực. |

### Chu kỳ quản trị

- Phê duyệt định nghĩa trước khi sử dụng chính thức.
- Rà soát dữ liệu và kết quả theo tần suất phù hợp.
- Kiểm tra độc lập các chỉ số trọng yếu hoặc có ảnh hưởng đến quyết định lớn.
- Quản lý thay đổi công thức, nguồn, phạm vi và ngưỡng bằng phiên bản.
- Lưu lịch sử báo cáo và bằng chứng tính toán.
- Đánh giá định kỳ xem chỉ số còn phù hợp và có tạo ra hành vi không mong muốn không.

Nếu một chỉ số được dùng để đánh giá hiệu suất cá nhân hoặc đơn vị, cần đặc biệt chú ý nguy cơ thao túng dữ liệu, chọn mẫu có lợi hoặc trì hoãn ghi nhận sự cố.

## 15. Liên kết metric với risk register và control register

Chỉ số nên liên kết với hồ sơ rủi ro và kiểm soát để kết quả đo có thể dẫn đến hành động.

Ví dụ, KRI “số lỗ hổng nghiêm trọng quá SLA” cần liên kết đến:

- Tài sản và dịch vụ bị ảnh hưởng.
- Rủi ro có thể phát sinh và chủ sở hữu rủi ro.
- Control quản lý lỗ hổng và người vận hành.
- Mức độ phơi lộ, biện pháp bù trừ và rủi ro còn lại.
- Hành động khắc phục, người phụ trách và thời hạn.
- Quyết định chấp nhận hoặc chuyển cấp nếu chưa thể xử lý.

Khi chỉ số vượt ngưỡng, không chỉ đổi màu dashboard. Cần cập nhật hồ sơ liên quan, đánh giá tác động, ghi quyết định và theo dõi hành động. Khi hành động hoàn tất, cần kiểm tra chỉ số có cải thiện và rủi ro có thực sự giảm hay không.

Một chỉ số có thể hỗ trợ nhiều rủi ro, và một rủi ro có thể cần nhiều chỉ số. Không nên ép quan hệ một-một nếu bản chất rủi ro cần nhiều góc nhìn.

## 16. Ví dụ tổng hợp: theo dõi rủi ro truy cập đặc quyền

Một tổ chức có nhiều hệ thống chứa dữ liệu khách hàng. Sau một đợt rà soát, nhóm IAM nhận thấy một số tài khoản đặc quyền không có chủ sở hữu rõ ràng, một số tài khoản chưa được rà soát đúng kỳ và một số quyền của nhân viên đã chuyển vai trò chưa được thu hồi.

### Xác định mục tiêu

Mục tiêu quản trị là giảm nguy cơ truy cập không phù hợp vào hệ thống và dữ liệu nhạy cảm, đồng thời bảo đảm mọi quyền đặc quyền có chủ sở hữu và được rà soát.

### Chọn chỉ số

| Metric | Định nghĩa minh họa | Loại |
|---|---|---|
| Tài khoản đặc quyền không có owner | Số tài khoản đặc quyền đang hoạt động nhưng không có chủ sở hữu xác nhận. | KRI |
| Tỷ lệ rà soát đúng hạn | Đợt rà soát hoàn tất đúng hạn và có bằng chứng / tổng đợt rà soát đến hạn. | KCI/KPI |
| Tỷ lệ thu hồi đúng SLA | Yêu cầu thu hồi hoàn tất trong SLA / tổng yêu cầu thu hồi đủ điều kiện. | KPI/KCI |
| Xung đột SoD chưa xử lý | Số tổ hợp quyền xung đột chưa được loại bỏ hoặc có ngoại lệ hợp lệ. | KRI |

### Định nghĩa một chỉ số cụ thể

Metric: Tỷ lệ rà soát quyền đặc quyền đúng hạn.

- Tử số: số đợt rà soát quyền đặc quyền hoàn tất trước hoặc vào hạn, có xác nhận của chủ sở hữu và có quyết định giữ/giảm/thu hồi.
- Mẫu số: tổng đợt rà soát quyền đặc quyền đến hạn trong kỳ.
- Công thức: tử số chia mẫu số nhân 100%.
- Nguồn: hệ thống IAM, hồ sơ chứng nhận quyền và ticket xử lý phát hiện.
- Tần suất: tổng hợp hằng tháng; rà soát chi tiết theo chu kỳ nội bộ.
- Owner: IAM governance; data owner xác nhận danh sách tài khoản và quyền.
- Giới hạn: tài khoản không được đồng bộ từ hệ thống cũ có thể chưa xuất hiện trong nguồn IAM; cần đối chiếu danh mục hệ thống.

### Đọc kết quả và hành động

Giả sử trong kỳ có 120 đợt rà soát đến hạn, 108 đợt hoàn tất đúng hạn và đủ bằng chứng. Tỷ lệ là 90%. Con số này chưa cho biết 12 đợt còn lại thuộc hệ thống nào. Nhóm cần phân tầng theo mức quan trọng, xác định quyền nào có rủi ro cao, giao owner và đặt thời hạn xử lý.

Nếu một trong 12 đợt quá hạn liên quan đến hệ thống xử lý dữ liệu nhạy cảm, tổ chức cần xem xét chuyển cấp ngay theo ngưỡng, dù tỷ lệ tổng thể vẫn gần target. Sau khi xử lý, cần kiểm tra quyền thực tế đã được rà soát và thu hồi đúng chưa, không chỉ đóng ticket.

### Báo cáo cho lãnh đạo

Báo cáo nên nêu xu hướng qua các kỳ, số tài khoản đặc quyền không owner, hệ thống trọng yếu có rà soát quá hạn, hành động cần nguồn lực và rủi ro còn lại. Phụ lục cung cấp danh sách chi tiết và bằng chứng cho người chịu trách nhiệm.

## 17. Chống hành vi tối ưu số liệu sai lệch

Khi chỉ số gắn với đánh giá hiệu suất, người thực hiện có thể tập trung cải thiện con số thay vì trạng thái bảo mật. Đây là rủi ro cần tính đến khi thiết kế.

Ví dụ hành vi không mong muốn:

- Đóng ticket lỗ hổng trước khi khắc phục thực tế để đạt SLA.
- Loại hệ thống khó quản lý khỏi phạm vi đo mà không có phê duyệt.
- Chia một sự cố thành nhiều bản ghi hoặc gộp nhiều sự cố để thay đổi thống kê.
- Không ghi nhận sự cố nhỏ để làm giảm số lượng sự cố.
- Tăng tỷ lệ đào tạo bằng cách tính người chỉ mở khóa học nhưng chưa hoàn thành.
- Đánh dấu kiểm soát “đã kiểm tra” dù chỉ xem tài liệu mà không kiểm tra vận hành.
- Đặt mẫu số nhỏ hoặc thay đổi định nghĩa giữa kỳ để kết quả có vẻ tốt hơn.

Biện pháp hạn chế:

- Định nghĩa rõ điều kiện hoàn thành và nguồn dữ liệu độc lập.
- Giữ lịch sử thay đổi phạm vi, công thức và bản ghi.
- Kết hợp chỉ số định lượng với lấy mẫu và đánh giá chất lượng.
- Theo dõi chỉ số đối trọng (counter-metric) để phát hiện tác dụng phụ.
- Không dùng một chỉ số duy nhất làm căn cứ đánh giá toàn bộ hiệu quả.
- Rà soát bất thường và yêu cầu giải thích khi số liệu thay đổi đột ngột.

Ví dụ, nếu thời gian đóng ticket giảm mạnh nhưng số phát hiện tái diễn tăng, có thể nhóm đang đóng ticket nhanh mà chưa xử lý nguyên nhân. Hai chỉ số cần được đọc cùng nhau.

## 18. Lỗi thường gặp khi xây dựng security metric

- **Đo cái dễ lấy thay vì cái cần biết:** dữ liệu có sẵn không nhất thiết liên quan đến rủi ro trọng yếu.
- **Không có câu hỏi quản trị:** chỉ số không phục vụ quyết định cụ thể.
- **Định nghĩa mơ hồ:** tử số, mẫu số, phạm vi và thời hạn không thống nhất.
- **Không có baseline:** không biết kết quả hiện tại tốt hơn hay xấu đi.
- **Target không có căn cứ:** đặt số đẹp hoặc sao chép từ tổ chức khác.
- **Thiếu threshold và hành động:** vượt ngưỡng nhưng không ai chịu trách nhiệm.
- **Dùng trung bình che khuất ngoại lệ:** kết quả tổng thể tốt nhưng hệ thống trọng yếu vẫn có rủi ro cao.
- **Dữ liệu thiếu hoặc trễ:** dashboard trình bày số liệu cũ như trạng thái hiện tại.
- **Thay đổi công thức không ghi nhận:** mất khả năng so sánh giữa các kỳ.
- **Nhầm KPI với hiệu quả kiểm soát:** hoạt động hoàn thành nhiều không có nghĩa rủi ro đã giảm.
- **Chỉ dùng lagging indicator:** chỉ biết vấn đề sau khi thiệt hại xảy ra.
- **Chỉ dùng leading indicator:** giả định tín hiệu sớm luôn dự báo đúng và bỏ qua kết quả thực tế.
- **Quá nhiều chỉ số:** tăng chi phí báo cáo và làm loãng sự chú ý.
- **Không kiểm tra nguồn:** số liệu không thể tái tạo hoặc kiểm toán.
- **Tạo động cơ thao túng:** người được đo có thể làm đẹp chỉ số bằng cách thay đổi cách ghi nhận.

## 19. Bài tập áp dụng

Một tổ chức cung cấp dịch vụ xử lý dữ liệu khách hàng đang xây dựng báo cáo an toàn thông tin hằng tháng. Lãnh đạo muốn theo dõi ba mục tiêu: giảm rủi ro truy cập không phù hợp, cải thiện xử lý lỗ hổng và bảo đảm nhà cung cấp trọng yếu đáp ứng nghĩa vụ. Hiện tại các nhóm có dữ liệu từ IAM, công cụ quét lỗ hổng, hệ thống ticket và danh mục nhà cung cấp nhưng định nghĩa chưa thống nhất.

**Yêu cầu:**

1. Xác định ít nhất hai câu hỏi quản trị cho mỗi mục tiêu.
2. Thiết kế tối thiểu sáu chỉ số, trong đó có KPI, KRI và KCI; chỉ rõ leading/lagging nếu phù hợp.
3. Với mỗi chỉ số, định nghĩa phạm vi, tử số, mẫu số, công thức, nguồn, tần suất và owner.
4. Đề xuất baseline, target và threshold; nêu căn cứ và giả định, không dùng ngưỡng tùy tiện.
5. Xác định cách kiểm tra chất lượng dữ liệu và bằng chứng có thể tái tạo kết quả.
6. Thiết kế bố cục báo cáo cho lãnh đạo và báo cáo chi tiết cho owner vận hành.
7. Đề xuất hành động khi chỉ số vượt ngưỡng và cách liên kết với risk register/control register.
8. Xác định ít nhất ba hành vi có thể làm sai lệch chỉ số và biện pháp ngăn ngừa.

**Gợi ý phân tích:**

- Với truy cập, có thể đo rà soát quyền đặc quyền, tài khoản không owner và thu hồi quyền đúng SLA.
- Với lỗ hổng, cần phân tầng theo mức nghiêm trọng, độ quan trọng tài sản và thời gian tồn tại; kiểm tra cả tài sản chưa được quét.
- Với nhà cung cấp, đo tỷ lệ thẩm định đúng hạn và phát hiện cao quá hạn, đồng thời xem xét phạm vi dịch vụ và nhà thầu phụ.
- Mỗi chỉ số phải có định nghĩa rõ và liên kết với một hành động; dữ liệu từ các công cụ cần được đối chiếu với nguồn có thẩm quyền.
- Báo cáo lãnh đạo tập trung vào xu hướng, vượt khẩu vị, rủi ro còn lại và quyết định cần đưa ra; báo cáo vận hành chứa chi tiết để xử lý.

## Ghi nhớ

- Security metric biến dữ liệu và bằng chứng thành thông tin phục vụ theo dõi, đánh giá và quyết định quản trị.
- KPI đo hiệu suất, KRI theo dõi rủi ro, KCI theo dõi kiểm soát; leading và lagging cung cấp góc nhìn bổ sung.
- Bắt đầu từ mục tiêu và câu hỏi quản trị, sau đó mới chọn phép đo và nguồn dữ liệu.
- Mỗi chỉ số cần định nghĩa, phạm vi, công thức, nguồn, tần suất, owner, baseline, target, threshold và giới hạn.
- Chất lượng dữ liệu, khả năng truy vết và phiên bản công thức quyết định độ tin cậy của báo cáo.
- Ngưỡng cần gắn với hành động, người chịu trách nhiệm và thời hạn chuyển cấp.
- Dashboard phải phù hợp người sử dụng và liên kết với risk register, control register và kế hoạch khắc phục.
- Kết hợp số liệu với bối cảnh, lấy mẫu và đánh giá định tính; tránh để chỉ số tạo động cơ làm đẹp số liệu.

Security metric có giá trị khi đo đúng điều tổ chức cần quản trị, dựa trên dữ liệu có thể kiểm chứng và dẫn đến hành động cụ thể. Một hệ thống chỉ số được định nghĩa nhất quán, gắn với khẩu vị rủi ro và được rà soát thường xuyên giúp lãnh đạo hiểu trạng thái an toàn thông tin, ưu tiên nguồn lực và chứng minh trách nhiệm giải trình.
