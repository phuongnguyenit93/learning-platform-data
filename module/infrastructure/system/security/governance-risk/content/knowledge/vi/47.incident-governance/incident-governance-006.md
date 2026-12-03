# Truyền thông với lãnh đạo trong sự cố an toàn thông tin (Executive Communication)

Khi xảy ra sự cố an toàn thông tin, đội kỹ thuật thường phải xử lý nhiều luồng công việc cùng lúc: xác minh tín hiệu, giới hạn ảnh hưởng, khôi phục dịch vụ, bảo toàn bằng chứng và phối hợp với các bên liên quan. Trong khi đó, lãnh đạo cần biết sự cố ảnh hưởng đến mục tiêu kinh doanh ra sao, tổ chức đang làm gì, rủi ro nào còn tồn tại và quyết định nào cần được đưa ra. Nếu thông tin gửi lên chỉ là log, mã lỗi hoặc thuật ngữ kỹ thuật, người điều hành khó đánh giá tác động. Nếu báo cáo quá chắc chắn khi dữ liệu còn thiếu, tổ chức có thể đưa ra quyết định sai hoặc tạo cam kết không thể thực hiện.

**Executive communication trong sự cố** là hoạt động cung cấp thông tin có cấu trúc, đúng thời điểm và phù hợp với thẩm quyền cho lãnh đạo và các bên ra quyết định trong suốt vòng đời sự cố. Nội dung phải giúp người nhận hiểu tình trạng đã xác minh, tác động đến kinh doanh, mức độ bất định, hành động ứng phó, lựa chọn cần quyết định và thời điểm cập nhật tiếp theo.

Trong module **SECURITY_GOVERNANCE_RISK**, truyền thông điều hành kết nối incident response với quản trị rủi ro, tính liên tục kinh doanh, nghĩa vụ pháp lý/hợp đồng, quản trị nhà cung cấp và trách nhiệm giải trình. Một bản cập nhật tốt không chỉ mô tả điều gì đã xảy ra; nó giúp lãnh đạo quyết định ưu tiên nguồn lực, chấp nhận hoặc giảm rủi ro, kích hoạt phương án dự phòng, phê duyệt thông báo và điều phối phản ứng liên chức năng. Nội dung cần trung thực, có thể truy vết và được cập nhật khi bằng chứng thay đổi.

## 1. Executive communication là gì?

Executive communication là dòng thông tin được quản lý giữa nhóm ứng phó sự cố, ban điều hành, hội đồng quản trị hoặc ủy ban được ủy quyền. Nó chuyển kết quả kỹ thuật và vận hành thành thông tin phục vụ quyết định quản trị. Truyền thông có thể diễn ra qua bản cập nhật bằng văn bản, cuộc họp tình hình, dashboard, cuộc gọi khẩn cấp hoặc báo cáo sau sự cố.

Truyền thông điều hành cần trả lời các câu hỏi:

- Điều gì đã xảy ra và tổ chức biết chắc điều gì?
- Sự cố đang ở trạng thái nào: mới phát hiện, đang điều tra, đã giới hạn, đang khôi phục hay đã đóng?
- Dịch vụ, khách hàng, dữ liệu, nhân viên và hoạt động nào bị ảnh hưởng?
- Tác động đã xác nhận là gì và phần nào mới là ước tính?
- Nhóm ứng phó đang làm gì, kết quả ra sao và bước tiếp theo là gì?
- Rủi ro nào còn tồn tại, có thể thay đổi như thế nào?
- Lãnh đạo cần đưa ra quyết định hoặc cung cấp nguồn lực nào?
- Có nghĩa vụ thông báo, phê duyệt hoặc chuyển cấp nào cần xem xét không?
- Khi nào và qua kênh nào sẽ có bản cập nhật tiếp theo?

Mục tiêu là tạo ra một bức tranh tình hình đủ rõ để điều hành. Không phải mọi chi tiết kỹ thuật đều cần gửi cho mọi lãnh đạo; nội dung phải tương ứng với vai trò, mức độ nhạy cảm và quyết định người nhận cần đưa ra.

## 2. Vì sao cần truyền thông điều hành có cấu trúc?

Trong sự cố, dữ liệu thường không đầy đủ và thay đổi nhanh. Các nhóm có thể dùng thuật ngữ khác nhau, đưa ra ước tính không đồng nhất hoặc tập trung vào phần việc của mình. Một cơ chế truyền thông có cấu trúc giúp:

- **Rút ngắn thời gian ra quyết định:** lãnh đạo nhìn thấy tác động, lựa chọn và thời hạn cần quyết định.
- **Duy trì một bức tranh tình hình thống nhất:** các đơn vị dùng cùng mốc thời gian, trạng thái và định nghĩa.
- **Ưu tiên theo tác động kinh doanh:** nguồn lực tập trung vào dịch vụ, dữ liệu và khách hàng trọng yếu.
- **Quản lý bất định:** phân biệt dữ kiện đã xác minh, giả thuyết và thông tin còn thiếu.
- **Điều phối liên chức năng:** kết nối an toàn thông tin, CNTT, vận hành, pháp lý, quyền riêng tư, nhân sự, truyền thông và kinh doanh.
- **Bảo đảm trách nhiệm giải trình:** ghi lại quyết định, người phê duyệt, căn cứ và hành động tiếp theo.
- **Giảm thông tin mâu thuẫn:** hạn chế việc nhiều người tự phát gửi thông điệp khác nhau ra bên ngoài.
- **Hỗ trợ nghĩa vụ và quan hệ bên liên quan:** cung cấp dữ kiện cần thiết cho khách hàng, đối tác, cơ quan quản lý hoặc các bên khác theo quy trình áp dụng.
- **Bảo vệ uy tín và niềm tin:** phản hồi kịp thời, chính xác và có trách nhiệm.

Truyền thông điều hành là một kiểm soát trong quản trị sự cố. Nó không thay thế điều tra kỹ thuật, ứng phó, khôi phục hay đánh giá pháp lý; nó giúp các hoạt động đó được điều phối và giám sát đúng thẩm quyền.

## 3. Nguyên tắc truyền thông trong sự cố

### Chính xác và trung thực

Chỉ trình bày điều đã có căn cứ. Nếu chưa xác định được nguyên nhân, phạm vi dữ liệu hoặc thời điểm bắt đầu, cần nói rõ là đang điều tra. Không biến giả thuyết thành sự thật hoặc hạ mức độ sự cố chỉ để làm giảm lo ngại.

### Kịp thời và có nhịp cập nhật

Thông tin ban đầu có thể chưa đầy đủ nhưng vẫn cần được cung cấp khi sự cố vượt ngưỡng chuyển cấp. Bản cập nhật phải nêu rõ thời điểm chốt dữ liệu và lịch cập nhật tiếp theo. Không nên đợi có toàn bộ kết quả điều tra mới thông báo cho lãnh đạo về một sự cố trọng yếu.

### Phù hợp người nhận

Lãnh đạo cần tác động, lựa chọn và quyết định. Nhóm kỹ thuật cần dấu hiệu, hệ thống, trạng thái điều tra và công việc cụ thể. Pháp lý cần nghĩa vụ, mốc thời gian và dữ kiện có thể xác minh. Truyền thông cần thông điệp đã được phê duyệt và giới hạn được phép công bố.

### Phân biệt dữ kiện, đánh giá và giả thuyết

Mỗi thông tin quan trọng nên được gắn trạng thái như đã xác minh, đang xác minh, ước tính hoặc chưa biết. Nếu đánh giá thay đổi, cần nêu điều gì đã thay đổi và bằng chứng nào dẫn đến cập nhật.

### Tập trung vào quyết định và hành động

Không chỉ liệt kê sự kiện. Cần nêu việc đang làm, người chịu trách nhiệm, thời hạn, rủi ro nếu trì hoãn và lựa chọn cần lãnh đạo phê duyệt.

### Bảo mật và nguyên tắc cần biết

Chia sẻ thông tin theo vai trò và nhu cầu công việc. Tránh gửi thông tin xác thực, dữ liệu cá nhân không cần thiết, chi tiết có thể giúp kẻ tấn công tái sử dụng lỗ hổng hoặc thông tin điều tra nhạy cảm qua kênh không được phê duyệt.

### Nhất quán nhưng có thể hiệu chỉnh

Nên có một nguồn thông tin tình hình được kiểm soát (single source of truth). Khi có dữ kiện mới, cập nhật phiên bản và lưu lịch sử; không xóa dấu vết của kết luận trước đó.

## 4. Xác định đối tượng nhận thông tin

Một sự cố có thể ảnh hưởng nhiều nhóm, nhưng mỗi nhóm có mục tiêu và thẩm quyền khác nhau. Cần lập danh sách người nhận theo loại sự cố, mức độ và cấu trúc quản trị.

| Đối tượng | Điều họ cần biết | Quyết định hoặc hành động thường gặp |
|---|---|---|
| CEO/Tổng giám đốc | Tác động tổng thể, dịch vụ trọng yếu, khách hàng, uy tín, lựa chọn điều hành | Ưu tiên nguồn lực, kích hoạt cơ chế khủng hoảng, quyết định kinh doanh trong thẩm quyền |
| CIO/CTO | Hệ thống, kiến trúc, khôi phục, năng lực kỹ thuật và phụ thuộc | Điều phối CNTT, phê duyệt thay đổi khẩn cấp, phân bổ nhân sự/kỹ thuật |
| CISO/Head of Security | Mức độ sự cố, phạm vi, rủi ro, containment, điều tra và biện pháp bảo vệ | Chỉ đạo ứng phó an toàn thông tin, chuyển cấp và đề xuất xử lý rủi ro |
| COO/Business operations | Dịch vụ, quy trình, năng lực vận hành và phương án thay thế | Kích hoạt BCP/DR, điều chỉnh hoạt động và phân bổ nguồn lực vận hành |
| CFO | Tác động tài chính, chi phí ứng phó, tổn thất và bảo hiểm | Phê duyệt nguồn lực, phối hợp bảo hiểm và đánh giá tác động tài chính |
| General Counsel/Pháp lý | Nghĩa vụ pháp lý/hợp đồng, bảo toàn hồ sơ, rủi ro tranh chấp và thông báo | Tư vấn nghĩa vụ, rà soát thông điệp và điều phối phản hồi pháp lý |
| DPO/Privacy lead | Dữ liệu cá nhân, chủ thể bị ảnh hưởng, vai trò xử lý dữ liệu và nghĩa vụ liên quan | Đánh giá tác động quyền riêng tư và đề xuất quy trình thông báo |
| HR | Nhân viên, tài khoản nội bộ, an toàn nhân sự và quy trình lao động | Phối hợp thông báo nội bộ, hỗ trợ nhân viên và xử lý vấn đề nhân sự |
| Communications/PR | Thông điệp, kênh công bố, phản hồi truyền thông và câu hỏi bên ngoài | Chuẩn bị holding statement, Q&A và điều phối người phát ngôn |
| Hội đồng quản trị/Ủy ban rủi ro hoặc kiểm toán | Mức độ trọng yếu, khả năng giám sát, quyết định đã đưa ra và rủi ro còn lại | Giám sát điều hành, yêu cầu báo cáo và thực hiện quyền theo điều lệ/quy chế |
| Chủ sở hữu BU/dịch vụ | Quy trình bị ảnh hưởng, khách hàng, ưu tiên và biện pháp thay thế | Kích hoạt phương án nghiệp vụ, xác nhận tác động và điều phối đơn vị |
| Khách hàng/đối tác/cơ quan quản lý | Thông tin cần thiết theo hợp đồng, pháp luật hoặc cam kết | Thực hiện hành động bảo vệ, phối hợp ứng phó hoặc giám sát theo thẩm quyền |

Không phải mọi sự cố đều cần thông báo toàn bộ nhóm trên. Incident commander và đầu mối governance cần xác định người nhận theo tiêu chí chuyển cấp và danh sách liên hệ đã được phê duyệt.

## 5. Phân biệt các lớp truyền thông

Truyền thông điều hành thường là một phần của cơ chế truyền thông sự cố rộng hơn. Cần phân biệt các lớp để tránh đưa thông tin nội bộ nhạy cảm vào thông điệp công khai hoặc gửi quá nhiều chi tiết cho người không cần.

| Lớp truyền thông | Mục tiêu | Nội dung điển hình | Chủ trì phù hợp |
|---|---|---|---|
| Kỹ thuật/ứng phó | Điều tra và xử lý sự cố | IOC, log, hệ thống, phạm vi, trạng thái containment, task kỹ thuật | Incident commander/SOC/IR lead |
| Điều hành nội bộ | Ra quyết định và điều phối kinh doanh | Tác động, mức độ, lựa chọn, nguồn lực, quyết định và rủi ro còn lại | Incident commander phối hợp executive sponsor |
| Nội bộ nhân viên | Hướng dẫn hành vi và duy trì hoạt động | Dịch vụ bị ảnh hưởng, kênh hỗ trợ, việc cần/không nên làm | HR/Communications/Business operations |
| Khách hàng/đối tác | Cung cấp thông tin và hướng dẫn liên quan | Dịch vụ, dữ liệu hoặc tích hợp bị ảnh hưởng, hành động bảo vệ và cập nhật | Account owner/Legal/Communications |
| Cơ quan quản lý | Đáp ứng nghĩa vụ báo cáo theo thẩm quyền | Dữ kiện, phạm vi, biện pháp, thời điểm và nội dung bắt buộc | Legal/Compliance/DPO theo phân công |
| Công chúng/truyền thông | Thông tin đã được phê duyệt và bảo vệ niềm tin | Tuyên bố ngắn, tình trạng dịch vụ, hành động và kênh cập nhật | Người phát ngôn/Communications với Legal |

Một bản executive update không phải bản sao của báo cáo kỹ thuật hay thông cáo báo chí. Nó cần đủ thông tin để ra quyết định nội bộ và được phân loại bảo mật phù hợp.

## 6. Ai chịu trách nhiệm truyền thông?

Truyền thông hiệu quả cần một đầu mối điều phối, người xác nhận dữ kiện và người có quyền phê duyệt thông điệp. Vai trò cụ thể phụ thuộc mô hình incident management của tổ chức.

### Incident commander

Điều phối ứng phó, duy trì bức tranh tình hình, xác định mức độ, phân công nhiệm vụ và chuyển cấp theo ngưỡng. Incident commander thường bảo đảm bản cập nhật được tổng hợp từ các workstream và chỉ rõ quyết định cần thiết.

### Communications lead

Quản lý lịch cập nhật, cấu trúc bản tin, danh sách người nhận, biên bản cuộc họp và phiên bản thông điệp. Vai trò này phối hợp với người phát ngôn và các chức năng phê duyệt khi cần thông báo ra ngoài.

### Technical lead/Security lead

Xác nhận tình trạng kỹ thuật, bằng chứng, phạm vi, biện pháp containment, khôi phục và giới hạn điều tra. Cần giải thích các thuật ngữ kỹ thuật theo ngôn ngữ dễ hiểu.

### Business owner/Service owner

Xác nhận dịch vụ, khách hàng, quy trình và tác động nghiệp vụ; đề xuất phương án thay thế, ưu tiên phục hồi và đánh giá hậu quả vận hành.

### Legal, Privacy và Compliance

Đánh giá nghĩa vụ pháp lý, hợp đồng, quyền riêng tư, bảo toàn hồ sơ và điều kiện thông báo. Họ tư vấn nội dung và thời điểm theo yêu cầu áp dụng; không nên suy đoán thời hạn chung cho mọi loại sự cố.

### Executive sponsor

Đưa ra hoặc điều phối quyết định vượt thẩm quyền nhóm ứng phó, như dừng dịch vụ, ưu tiên nguồn lực, chấp nhận rủi ro hoặc kích hoạt cơ chế khủng hoảng theo quy chế.

### Người phát ngôn

Chỉ người được ủy quyền mới phát ngôn chính thức với truyền thông hoặc công chúng. Các thành viên khác chuyển yêu cầu đến đầu mối đã xác định, tránh tự đưa ra kết luận hoặc cam kết.

## 7. Mô hình trách nhiệm và phê duyệt

Tổ chức nên định nghĩa RACI hoặc ma trận trách nhiệm tương đương trước khi xảy ra sự cố. Một mô hình tham khảo:

| Hoạt động | Incident commander | Security/Technical lead | Business owner | Legal/Privacy | Communications | Executive sponsor |
|---|---|---|---|---|---|---|
| Xác nhận tình trạng kỹ thuật | A | R | C | I | I | I |
| Xác định tác động kinh doanh | A | C | R | C | I | I |
| Tổng hợp executive update | A | C | C | C | R | I |
| Đánh giá nghĩa vụ thông báo | C | C | C | A/R | C | I |
| Phê duyệt thông điệp công khai | C | C | C | C | R | A* |
| Quyết định dừng dịch vụ trọng yếu | C | C | R | C | I | A* |
| Phê duyệt nguồn lực khẩn cấp | C | C | C | I | I | A* |
| Ghi nhận và theo dõi quyết định | A | R | C | C | R | I |

`R` = Responsible (thực hiện), `A` = Accountable (chịu trách nhiệm cuối cùng), `C` = Consulted (tham vấn), `I` = Informed (được thông tin). `A*` phụ thuộc phân cấp và quy chế phê duyệt thực tế; không mặc định mọi quyết định đều thuộc CEO.

Ma trận cần nêu người thay thế khi vai trò chính vắng mặt, kênh liên lạc khẩn cấp và cơ chế phê duyệt ngoài giờ. Không nên để việc tìm người phê duyệt làm chậm hành động bảo vệ đang được quy trình ứng phó cho phép.

## 8. Cấu trúc một bản cập nhật điều hành

Một executive update nên ngắn gọn, nhất quán và có thể đọc nhanh. Cấu trúc dưới đây phù hợp cho báo cáo bằng văn bản hoặc slide tình hình.

### 1. Tóm tắt điều hành

Một hoặc hai câu nêu loại sự cố, trạng thái hiện tại và mức tác động tổng thể. Tránh mở đầu bằng chi tiết log hoặc tên công cụ.

### 2. Thời gian và trạng thái

Nêu thời điểm phát hiện, thời điểm xác nhận, thời điểm chốt bản tin, trạng thái ứng phó và thời điểm cập nhật tiếp theo. Phân biệt thời điểm sự kiện có thể đã bắt đầu với thời điểm tổ chức phát hiện.

### 3. Tác động kinh doanh

Nêu dịch vụ, quy trình, khu vực, nhóm khách hàng, dữ liệu và hoạt động bị ảnh hưởng. Nếu chưa xác định được quy mô, nêu phạm vi đang kiểm tra và mức độ bất định.

### 4. Điều đã xác minh và điều chưa biết

Tách dữ kiện đã xác nhận, ước tính và giả thuyết. Ghi nguồn hoặc nhóm chịu trách nhiệm xác minh nếu cần.

### 5. Hành động ứng phó

Tóm tắt containment, điều tra, khôi phục, biện pháp bảo vệ khách hàng và phối hợp bên thứ ba. Nêu kết quả đã đạt, công việc đang diễn ra và phụ thuộc.

### 6. Rủi ro còn lại

Nêu nguy cơ vẫn tồn tại, điều kiện làm rủi ro tăng, biện pháp giảm thiểu và tiêu chí để chuyển sang trạng thái ổn định.

### 7. Quyết định cần lãnh đạo

Mỗi quyết định cần nêu lựa chọn, khuyến nghị, tác động, thời hạn, người chịu trách nhiệm và hậu quả nếu không quyết định đúng hạn.

### 8. Nghĩa vụ và bên liên quan

Nêu việc cần pháp lý, quyền riêng tư, tuân thủ hoặc quản lý hợp đồng xác minh; tránh tự kết luận nghĩa vụ khi chưa đủ dữ kiện.

### 9. Lịch cập nhật

Nêu thời điểm và kênh của bản tin tiếp theo, cùng điều kiện khiến tổ chức phải chuyển cấp sớm hơn.

## 9. Phân biệt dữ kiện, ước tính và điều chưa biết

Trong sự cố, chất lượng báo cáo phụ thuộc vào cách mô tả mức độ chắc chắn. Nên dùng nhãn nhất quán.

| Nhãn | Ý nghĩa | Cách viết |
|---|---|---|
| Confirmed | Có bằng chứng đủ để xác nhận trong phạm vi hiện tại | “Đã xác nhận dịch vụ X không truy cập được từ 09:20.” |
| Assessed/Estimated | Ước tính dựa trên dữ liệu hiện có và có thể thay đổi | “Ước tính khoảng 12% yêu cầu bị lỗi; đang đối chiếu log.” |
| Suspected | Có dấu hiệu nhưng chưa xác minh | “Có dấu hiệu tài khoản bị sử dụng bất thường; điều tra đang tiếp tục.” |
| Unknown | Chưa có đủ thông tin | “Chưa xác định được số hồ sơ dữ liệu bị truy cập.” |
| Ruled out | Đã kiểm tra và không thấy bằng chứng trong phạm vi xác định | “Chưa thấy truy cập trái phép trong log của hệ thống A từ thời điểm X đến Y.” |

Khi dùng nhãn ruled out, phải nêu phạm vi và giới hạn. “Không thấy bằng chứng” không đồng nghĩa “chắc chắn không xảy ra”, đặc biệt khi log thiếu hoặc thời gian lưu không đủ.

### Cập nhật khi đánh giá thay đổi

Nếu số khách hàng ảnh hưởng, phạm vi dữ liệu hoặc nguyên nhân thay đổi, bản cập nhật mới cần nêu:

- Kết luận trước đó và thời điểm được đưa ra.
- Thông tin mới dẫn đến thay đổi.
- Ảnh hưởng đến mức độ, quyết định và thông báo đã thực hiện.
- Hành động cần điều chỉnh và người chịu trách nhiệm.

Không nên âm thầm sửa báo cáo cũ. Giữ lịch sử phiên bản giúp người điều hành hiểu quá trình nhận thức thay đổi như thế nào.

## 10. Mô tả tác động theo ngôn ngữ kinh doanh

Lãnh đạo cần hiểu hậu quả đối với mục tiêu và dịch vụ, không chỉ số lượng máy chủ hoặc cảnh báo. Tác động có thể được mô tả theo các chiều:

- **Tính sẵn sàng:** dịch vụ nào gián đoạn, mức suy giảm, thời gian phục hồi dự kiến và phương án thay thế.
- **Tính bí mật:** loại dữ liệu nào có thể bị truy cập hoặc tiết lộ, đối tượng liên quan và mức độ xác minh.
- **Tính toàn vẹn:** dữ liệu hoặc giao dịch có thể bị sửa đổi, xóa hoặc xử lý sai không.
- **Khách hàng:** số lượng/nhóm khách hàng, trải nghiệm, khả năng giao dịch và hành động cần thực hiện.
- **Hoạt động:** quy trình nào bị dừng, công suất giảm, backlog và phụ thuộc.
- **Tài chính:** chi phí ứng phó, tổn thất trực tiếp/gián tiếp và giả định ước tính.
- **Pháp lý/hợp đồng:** nghĩa vụ có thể được kích hoạt, thời hạn cần xác minh và bên cần tham vấn.
- **Uy tín:** mức độ quan tâm của khách hàng, đối tác, truyền thông và nguy cơ mất niềm tin.
- **An toàn con người:** ảnh hưởng đến nhân viên, người dùng hoặc dịch vụ có liên quan đến an toàn.

Không nên quy đổi mọi tác động thành một con số tài chính khi dữ liệu chưa đủ. Có thể dùng khoảng ước tính, nêu giả định và thời điểm đánh giá lại.

## 11. Xác định mức độ sự cố và ngưỡng chuyển cấp

Mức độ sự cố giúp quyết định ai cần được thông báo, tần suất cập nhật và nguồn lực cần huy động. Tổ chức cần có tiêu chí định nghĩa trước, không tạo ngưỡng tùy tiện trong lúc xảy ra sự cố.

Các yếu tố thường xem xét:

- Mức trọng yếu của dịch vụ và tài sản.
- Mức độ ảnh hưởng đến confidentiality, integrity và availability.
- Số lượng khách hàng, nhân viên, đối tác hoặc hồ sơ dữ liệu liên quan.
- Khả năng lan rộng, lây nhiễm hoặc tiếp tục truy cập trái phép.
- Dữ liệu nhạy cảm và quyền đặc biệt có liên quan.
- Thời gian gián đoạn và khả năng phục hồi.
- Nghĩa vụ pháp lý, hợp đồng và yêu cầu của cơ quan quản lý.
- Mức độ không chắc chắn và khả năng tình hình xấu đi.
- Khả năng ảnh hưởng đến nhiều BU hoặc nhà cung cấp trọng yếu.

### Ma trận mức độ tham khảo

| Mức | Dấu hiệu tham khảo | Truyền thông điều hành |
|---|---|---|
| Critical | Ảnh hưởng rộng đến dịch vụ thiết yếu, dữ liệu rất nhạy cảm, sự cố đang lan rộng hoặc cần quyết định khẩn cấp | Kích hoạt nhóm điều hành khủng hoảng theo quy chế; cập nhật ngay và theo nhịp ngắn đã định |
| High | Ảnh hưởng đáng kể đến dịch vụ/khách hàng, có nguy cơ pháp lý hoặc cần nguồn lực liên chức năng | Thông báo lãnh đạo chức năng và executive sponsor; cập nhật định kỳ ngắn |
| Medium | Phạm vi hạn chế, có thể kiểm soát trong đơn vị nhưng cần giám sát và phối hợp | Báo cáo quản lý đơn vị và đầu mối an toàn thông tin; chuyển cấp nếu vượt ngưỡng |
| Low | Tác động nhỏ, được kiểm soát và không có dấu hiệu lan rộng | Ghi nhận theo quy trình, báo cáo theo lịch và chuyển cấp khi điều kiện thay đổi |

Đây là ví dụ phân tầng, không phải ngưỡng bắt buộc. Tổ chức cần xác định tiêu chí, người có quyền nâng/hạ mức và cơ chế đánh giá lại. Nếu thông tin chưa đủ nhưng có khả năng tác động nghiêm trọng, nên áp dụng cách tiếp cận thận trọng và chuyển cấp để đánh giá.

## 12. Nhịp cập nhật và quản lý cuộc họp tình hình

Tần suất truyền thông phụ thuộc mức độ, tốc độ thay đổi và nhu cầu quyết định. Một sự cố trọng yếu có thể cần cập nhật liên tục theo mốc ngắn; sự cố ổn định có thể chuyển sang báo cáo theo ca hoặc theo ngày.

### Nguyên tắc đặt cadence

- Cập nhật ngay khi có sự kiện vượt ngưỡng hoặc cần quyết định khẩn cấp.
- Đặt lịch tiếp theo ngay cả khi chưa có thay đổi lớn để người nhận biết khi nào có thông tin mới.
- Cập nhật sớm hơn nếu mức độ tăng, phạm vi mở rộng, dữ liệu mới làm thay đổi đánh giá hoặc nghĩa vụ sắp đến hạn.
- Không gửi quá nhiều bản tin nhỏ không có thay đổi; có thể dùng kênh tác nghiệp riêng và giữ executive update theo nhịp đã định.
- Mỗi bản tin phải có timestamp, version và người tổng hợp.

### Cấu trúc cuộc họp tình hình

1. Incident commander xác nhận mục tiêu cuộc họp và trạng thái hiện tại.
2. Technical/Security lead báo cáo dữ kiện, phạm vi và hành động kỹ thuật.
3. Business owner báo cáo dịch vụ, khách hàng và phương án duy trì hoạt động.
4. Legal/Privacy/Compliance nêu nghĩa vụ cần xác minh và mốc thời gian.
5. Communications nêu tình trạng thông điệp và yêu cầu bên ngoài.
6. Incident commander trình bày rủi ro, lựa chọn và quyết định cần đưa ra.
7. Người có thẩm quyền quyết định; thư ký ghi owner và deadline.
8. Chốt thời điểm cập nhật tiếp theo và điều kiện chuyển cấp.

Cuộc họp cần có người điều phối và người ghi quyết định. Không nên dành phần lớn thời gian đọc lại log hoặc tranh luận nguyên nhân khi chưa có dữ kiện; các nội dung kỹ thuật chi tiết nên xử lý trong workstream chuyên môn.

## 13. Truyền đạt quyết định và yêu cầu hỗ trợ

Một yêu cầu quyết định tốt giúp lãnh đạo hiểu lựa chọn và hậu quả. Nên dùng cấu trúc:

- **Vấn đề:** điều gì cần quyết định và vì sao cần ngay.
- **Lựa chọn:** các phương án khả thi, bao gồm không hành động nếu phù hợp.
- **Khuyến nghị:** phương án nhóm ứng phó đề xuất và căn cứ.
- **Tác động:** ảnh hưởng đến dịch vụ, khách hàng, dữ liệu, chi phí và rủi ro.
- **Thời hạn:** thời điểm cần quyết định và lý do.
- **Người thực hiện:** owner, nguồn lực và phụ thuộc sau khi phê duyệt.
- **Nếu trì hoãn:** hậu quả có thể xảy ra hoặc lựa chọn sẽ mất đi.

Ví dụ: “Cần quyết định trong 30 phút có chuyển dịch vụ thanh toán sang chế độ chỉ đọc hay không. Phương án này giảm nguy cơ ghi nhận giao dịch sai trong khi đối soát, nhưng làm khách hàng không thể hoàn tất thanh toán mới. Nhóm ứng phó khuyến nghị chuyển chế độ chỉ đọc cho đến khi xác minh tính toàn vẹn hàng đợi giao dịch. COO quyết định theo quy chế; nhóm vận hành triển khai và cập nhật kết quả sau 15 phút.”

Thời hạn trong ví dụ là tình huống minh họa, không phải SLA chung. Thời hạn thực tế phải dựa trên tốc độ diễn biến, tác động và quyền quyết định.

## 14. Thông điệp ban đầu (initial/holding update)

Trong giai đoạn đầu, thông tin có thể rất hạn chế. Tổ chức vẫn cần gửi một thông điệp ban đầu cho người nhận cần biết khi sự cố đạt ngưỡng, với nội dung thận trọng và rõ phần chưa xác định.

Một holding update nội bộ có thể gồm:

- Sự cố hoặc dấu hiệu đang được xác minh.
- Hệ thống/dịch vụ có khả năng liên quan.
- Thời điểm phát hiện và trạng thái hiện tại.
- Hành động kiểm soát tức thời đã thực hiện.
- Điều chưa biết và nhóm đang xác minh.
- Hành động cần lãnh đạo hoặc đơn vị hỗ trợ.
- Thời điểm cập nhật tiếp theo.

Không nên khẳng định dữ liệu đã bị đánh cắp, tác nhân đã được xác định hoặc toàn bộ dịch vụ đã an toàn nếu chưa có bằng chứng. Cũng không nên dùng câu “không có ảnh hưởng” chỉ vì chưa thấy báo cáo từ khách hàng.

### Mẫu holding update nội bộ

```text
Tiêu đề: INITIAL INCIDENT UPDATE – [Mã sự cố] – [Mức độ tạm thời]
Thời điểm chốt: [YYYY-MM-DD HH:MM, múi giờ]
Người tổng hợp: [Incident commander/Communications lead]

Tình trạng:
- Đã phát hiện: [mô tả ngắn và thời điểm]
- Đang ảnh hưởng/đang xác minh: [dịch vụ hoặc phạm vi]
- Hành động tức thời: [containment/continuity action]

Điều đã xác minh:
- [Dữ kiện 1]

Điều chưa xác định:
- [Phạm vi/nguồn gốc/tác động còn điều tra]

Yêu cầu điều hành:
- [Quyết định hoặc nguồn lực cần thiết, nếu có]

Cập nhật tiếp theo: [thời điểm và kênh]
```

## 15. Cập nhật trong giai đoạn ứng phó và khôi phục

Khi điều tra tiến triển, executive update cần thể hiện thay đổi so với bản trước, không lặp lại toàn bộ thông tin.

Các nội dung cần cập nhật:

- Mức độ sự cố và lý do có thay đổi.
- Phạm vi hệ thống, dữ liệu, khách hàng hoặc đơn vị đã xác minh thêm.
- Hiệu quả containment và nguy cơ còn tồn tại.
- Tình trạng khôi phục, kiểm tra tính toàn vẹn và tiêu chí đưa dịch vụ trở lại.
- Tác động đến SLA, quy trình kinh doanh và backlog.
- Nghĩa vụ thông báo hoặc phối hợp bên thứ ba đang được xử lý.
- Quyết định đã đưa ra, quyết định còn chờ và thời hạn.
- Nguồn lực hoặc hỗ trợ cần bổ sung.

### Báo cáo khôi phục

Không nên chỉ báo “dịch vụ đã online”. Cần xác định:

- Dịch vụ đã khôi phục toàn phần hay một phần?
- Các chức năng quan trọng có hoạt động đúng không?
- Dữ liệu có được xác minh về tính toàn vẹn và nhất quán không?
- Biện pháp giám sát tăng cường nào đang áp dụng?
- Có nguy cơ tái xâm nhập hoặc tái phát không?
- Những giới hạn nào còn tồn tại và khi nào dự kiến gỡ bỏ?
- Ai phê duyệt đưa dịch vụ về hoạt động bình thường?

## 16. Truyền thông về dữ liệu cá nhân và nghĩa vụ thông báo

Khi sự cố có thể liên quan đến dữ liệu cá nhân hoặc thông tin được bảo vệ, truyền thông điều hành cần phối hợp chặt chẽ với pháp lý, quyền riêng tư và tuân thủ.

Thông tin cần làm rõ:

- Tổ chức đang đóng vai trò gì trong hoạt động xử lý dữ liệu liên quan?
- Loại dữ liệu và nhóm chủ thể nào có thể bị ảnh hưởng?
- Có bằng chứng về truy cập, tiết lộ, thay đổi hoặc mất dữ liệu không?
- Phạm vi đã xác minh và phần còn chưa biết là gì?
- Nghĩa vụ nào có thể được kích hoạt theo luật, hợp đồng hoặc chính sách?
- Ai có quyền phê duyệt và gửi thông báo?
- Cần thông báo cho cơ quan quản lý, khách hàng, đối tác hay chủ thể dữ liệu theo điều kiện nào?
- Có yêu cầu bảo toàn hồ sơ, hạn chế phát ngôn hoặc phối hợp điều tra nào không?

Không áp dụng một thời hạn thông báo chung cho mọi sự cố. Thời hạn, ngưỡng và nội dung phụ thuộc quy định hiện hành, loại dữ liệu, vai trò của tổ chức, hợp đồng và hoàn cảnh. Executive update nên ghi “Legal/Privacy đang xác minh nghĩa vụ và thời hạn áp dụng” khi chưa có kết luận; không tự đưa ra cam kết pháp lý.

## 17. Truyền thông với khách hàng, đối tác và công chúng

Thông điệp ra bên ngoài có thể ảnh hưởng quyền lợi người nhận, nghĩa vụ pháp lý, điều tra và uy tín. Cần có quy trình phê duyệt, người phát ngôn và kênh cập nhật.

### Nguyên tắc thông điệp bên ngoài

- Chỉ nêu thông tin đã được xác minh hoặc được phép công bố.
- Không suy đoán tác nhân, động cơ, phạm vi hoặc nguyên nhân.
- Nêu rõ dịch vụ hoặc nhóm người có thể bị ảnh hưởng khi đã xác định.
- Cung cấp hướng dẫn cụ thể mà người nhận có thể thực hiện.
- Không tiết lộ chi tiết kỹ thuật có thể tạo thêm rủi ro.
- Không hứa thời điểm khôi phục hoặc kết quả điều tra khi chưa có căn cứ.
- Đồng bộ với nghĩa vụ hợp đồng, pháp lý và thông tin từ đối tác.
- Cập nhật khi có thay đổi đáng kể và lưu phiên bản đã gửi.

### Mẫu holding statement bên ngoài

```text
Chúng tôi đang điều tra một sự cố ảnh hưởng đến [dịch vụ/phạm vi đã xác minh].
Đội ngũ liên quan đã triển khai các biện pháp để bảo vệ hệ thống và duy trì
hoạt động trong phạm vi có thể. Hiện chúng tôi đang xác minh thêm phạm vi và
tác động. Những khách hàng cần thực hiện hành động cụ thể sẽ được liên hệ qua
[kênh chính thức]. Chúng tôi sẽ cung cấp bản cập nhật tiếp theo tại [kênh]
vào [thời điểm hoặc điều kiện cập nhật].
```

Mẫu này chỉ là cấu trúc tham khảo. Nội dung thực tế cần được Legal, Privacy và Communications rà soát theo sự kiện và nghĩa vụ áp dụng. Không gửi thông điệp mẫu nếu chưa xác minh dịch vụ/phạm vi và thẩm quyền phát ngôn.

## 18. Bảo mật thông tin và quản lý kênh liên lạc

Sự cố có thể khiến tổ chức phải chia sẻ thông tin nhạy cảm qua nhiều kênh. Kênh liên lạc cũng có thể bị giám sát hoặc xâm phạm trong chính sự cố.

### Phân loại thông tin

- **Thông tin điều hành:** mức độ, tác động, lựa chọn, quyết định và lịch cập nhật.
- **Thông tin kỹ thuật nhạy cảm:** IOC, lỗ hổng chưa vá, cấu hình, địa chỉ hệ thống, sơ đồ mạng và chi tiết điều tra.
- **Thông tin cá nhân/khách hàng:** định danh, hồ sơ, dữ liệu giao dịch và thông tin liên hệ.
- **Thông tin pháp lý:** tư vấn, đánh giá nghĩa vụ, hồ sơ tranh chấp và tài liệu được bảo vệ theo quy định áp dụng.
- **Thông tin công khai:** nội dung đã được phê duyệt để gửi ra ngoài.

Không mặc định mọi tài liệu sự cố đều có cùng mức phân loại. Cần tuân thủ chính sách dữ liệu, quyền truy cập và hướng dẫn pháp lý áp dụng.

### Kênh và kiểm soát

- Dùng kênh liên lạc khẩn cấp đã được phê duyệt và có phương án dự phòng.
- Xác minh người nhận trước khi gửi báo cáo có dữ liệu nhạy cảm.
- Giới hạn quyền truy cập theo vai trò và nhu cầu cần biết.
- Dùng kho hồ sơ có kiểm soát để lưu báo cáo, log quyết định và phiên bản.
- Tránh gửi mật khẩu, token, khóa bí mật hoặc dữ liệu khách hàng không cần thiết qua email/chat thông thường.
- Khi kênh chính bị ảnh hưởng, chuyển sang phương án dự phòng đã diễn tập.
- Ghi nhận thời điểm, người gửi, người nhận và phiên bản thông điệp quan trọng.

### Khi nghi ngờ kênh liên lạc bị xâm phạm

Incident commander phối hợp với nhóm kỹ thuật để xác minh và chuyển sang kênh dự phòng. Cần đánh giá liệu thông tin đã gửi có thể bị lộ hoặc bị sửa đổi không; thay đổi thông tin xác thực và danh sách liên hệ theo quy trình. Không dùng chính kênh đang bị nghi ngờ để trao đổi chi tiết nhạy cảm về cách khắc phục kênh đó.

## 19. Quản lý thông tin mâu thuẫn và tin đồn

Trong sự cố lớn, các nhóm có thể báo cáo số liệu khác nhau do nguồn dữ liệu, thời điểm hoặc định nghĩa khác nhau. Cần xử lý bằng cơ chế xác minh thay vì chọn con số thuận lợi.

Khi phát hiện mâu thuẫn:

1. Ghi rõ hai thông tin, nguồn và thời điểm thu thập.
2. Xác định khác biệt do phạm vi, cách đếm, múi giờ hay chất lượng dữ liệu.
3. Chỉ định owner xác minh và thời hạn.
4. Dùng giá trị tạm thời có nhãn ước tính nếu cần quyết định trước khi xác minh xong.
5. Cập nhật kết quả và giải thích thay đổi trong bản tin kế tiếp.

Tin đồn hoặc thông tin không chính thức cần được ghi nhận và xác minh nếu có thể ảnh hưởng khách hàng, nhân viên hoặc quyết định. Không khuếch đại tin chưa kiểm chứng bằng cách đưa nó vào thông điệp công khai.

## 20. Decision log và action log

Truyền thông điều hành cần đi kèm hồ sơ quyết định để bảo đảm các lựa chọn được thực hiện và có thể giải trình.

### Decision log

Mỗi quyết định nên ghi:

- Mã và thời điểm quyết định.
- Vấn đề cần quyết định.
- Dữ kiện và giả định được dùng.
- Các lựa chọn đã xem xét.
- Quyết định, người phê duyệt và căn cứ thẩm quyền.
- Rủi ro chấp nhận và điều kiện kèm theo.
- Người thực hiện, thời hạn và điều kiện đánh giá lại.
- Liên kết đến bản cập nhật hoặc bằng chứng liên quan.

### Action log

Mỗi hành động nên ghi:

- Mô tả công việc và kết quả mong đợi.
- Owner và nhóm phối hợp.
- Mức ưu tiên, thời hạn và phụ thuộc.
- Trạng thái, trở ngại và yêu cầu hỗ trợ.
- Bằng chứng hoàn thành và người xác minh.

Decision log ghi quyết định đã đưa ra; action log ghi công việc để thực hiện quyết định. Không nên gộp chúng thành một danh sách không rõ ai chịu trách nhiệm.

## 21. Mẫu executive update đầy đủ

Mẫu sau có thể dùng cho bản cập nhật nội bộ. Các trường cần được điều chỉnh theo quy trình và mức độ sự cố.

```text
EXECUTIVE INCIDENT UPDATE

Incident ID: [INC-YYYY-NNN]
Classification: [Critical/High/Medium/Low – theo tiêu chí nội bộ]
Status: [Investigating/Contained/Eradicating/Recovering/Monitoring/Closed]
As of: [Ngày giờ, múi giờ]
Prepared by: [Incident commander/Communications lead]
Distribution: [Danh sách/nhóm người nhận]

1. Executive summary
[Tóm tắt 2–4 câu: sự cố, tình trạng, tác động chính]

2. Business impact
- Services/processes affected: [...]
- Customers/users/locations affected: [confirmed / estimate / unknown]
- Data confidentiality/integrity/availability: [...]
- Operational/financial impact: [...]

3. Confirmed facts
- [Fact, source, timestamp]

4. Estimates and unknowns
- [Estimate/unknown, confidence, owner investigating]

5. Response actions
- Completed: [...]
- In progress: [action, owner, ETA/next checkpoint]
- Recovery/continuity: [...]

6. Residual risk and constraints
- [Risk, likelihood/impact view, mitigation, trigger for escalation]

7. Decisions required
- Decision: [...]
- Options/recommendation: [...]
- Decision owner and deadline: [...]
- Consequence of delay: [...]

8. Legal/contract/privacy and external communications
- [Obligation under review, owner, next checkpoint; no unsupported conclusion]

9. Next update
- [Time, channel, conditions for earlier escalation]
```

## 22. Ví dụ thực hành: sự cố ransomware làm gián đoạn dịch vụ

Một tổ chức phát hiện một số máy chủ nghiệp vụ không thể truy cập và nhóm ứng phó nghi ngờ có hoạt động mã hóa trái phép. Dịch vụ xử lý đơn hàng bị gián đoạn; phạm vi hệ thống và tình trạng dữ liệu đang được xác minh.

### Bản cập nhật ban đầu

Incident commander gửi executive update nêu dịch vụ bị gián đoạn, thời điểm phát hiện, hành động cô lập các hệ thống nghi ngờ và việc kích hoạt phương án vận hành thay thế. Báo cáo nói rõ chưa xác định được phạm vi dữ liệu và nguyên nhân ban đầu; nhóm điều tra đang xác minh. COO cần quyết định phương án xử lý đơn hàng tạm thời; CIO điều phối khôi phục; Legal/Privacy đánh giá nghĩa vụ có thể phát sinh.

### Bản cập nhật tiếp theo

Sau khi đối chiếu log và dữ liệu từ các nhóm, tổ chức xác nhận một số máy chủ bị ảnh hưởng, dịch vụ dự phòng đang hoạt động với công suất giảm và chưa có đủ bằng chứng kết luận về việc dữ liệu bị lấy ra. Bản tin cập nhật số dịch vụ, mức công suất, backlog, thời gian dự kiến cho checkpoint tiếp theo và rủi ro còn tồn tại. Ước tính nào cũng có nguồn, thời điểm và mức tin cậy.

### Quyết định điều hành

Nhóm ứng phó đề xuất duy trì chế độ vận hành giới hạn cho đến khi xác minh tính toàn vẹn dữ liệu và độ an toàn của môi trường khôi phục. Lãnh đạo xem xét tác động đến khách hàng, chi phí và backlog, sau đó phê duyệt ưu tiên phục hồi theo quy trình. Quyết định, điều kiện và người chịu trách nhiệm được ghi vào decision log.

### Bài học truyền thông

Báo cáo điều hành không cần chứa chỉ báo kỹ thuật chi tiết hoặc cách thức xâm nhập. Nó cần làm rõ dịch vụ nào bị ảnh hưởng, phương án duy trì hoạt động, mức độ chắc chắn của đánh giá dữ liệu, lựa chọn cần phê duyệt và điều kiện đưa dịch vụ trở lại bình thường.

## 23. Ví dụ thực hành: nghi ngờ truy cập trái phép dữ liệu khách hàng

Một hệ thống CRM ghi nhận hoạt động truy vấn bất thường từ một tài khoản có quyền cao. Nhóm an toàn thông tin chưa xác định được đây là hành vi quản trị hợp lệ hay truy cập trái phép.

### Thông tin điều hành ban đầu

Bản tin mô tả dấu hiệu bất thường, tài khoản và hệ thống liên quan ở mức cần biết, hành động giới hạn phiên và bảo toàn log, đồng thời ghi rõ chưa xác nhận việc dữ liệu bị xem hoặc xuất. Business owner xác định chức năng CRM và nhóm khách hàng có thể liên quan; Legal/Privacy xác minh nghĩa vụ theo vai trò và dữ kiện.

### Khi có thêm bằng chứng

Nếu điều tra xác nhận tài khoản đã truy cập các hồ sơ ngoài nhu cầu công việc, báo cáo cần nêu loại dữ liệu, phạm vi đã xác minh, thời gian, biện pháp chặn và điều chưa biết. Nếu chưa xác định được dữ liệu đã bị xuất, không nên diễn đạt rằng dữ liệu chắc chắn đã bị tiết lộ. Nghĩa vụ thông báo được đánh giá riêng theo tiêu chí áp dụng.

### Thông điệp và quyết định

Lãnh đạo có thể cần phê duyệt tạm dừng một tích hợp, tăng cường giám sát, phân bổ nhóm điều tra hoặc kích hoạt quy trình liên lạc với khách hàng. Mỗi lựa chọn cần nêu ảnh hưởng đến dịch vụ và rủi ro nếu trì hoãn.

## 24. Sai lầm thường gặp trong executive communication

- **Báo cáo quá kỹ thuật:** người điều hành không thấy tác động và quyết định cần thiết.
- **Chỉ báo cáo khi đã biết toàn bộ sự thật:** làm chậm chuyển cấp và phân bổ nguồn lực.
- **Trình bày giả thuyết như kết luận:** tạo nhận định sai và làm suy giảm niềm tin khi phải đính chính.
- **Không nêu thời điểm chốt dữ liệu:** người đọc không biết thông tin còn mới hay đã lỗi thời.
- **Không phân biệt dữ kiện và ước tính:** làm con số có vẻ chính xác hơn bằng chứng thực tế.
- **Dùng cùng một bản tin cho mọi đối tượng:** tiết lộ quá mức hoặc thiếu thông tin cần thiết.
- **Không có quyết định cụ thể:** lãnh đạo biết sự cố nhưng không biết cần làm gì.
- **Không ghi người chịu trách nhiệm và deadline:** quyết định không được chuyển thành hành động.
- **Cam kết thời gian khôi phục quá sớm:** tạo kỳ vọng không dựa trên dữ kiện.
- **Tự ý phát ngôn ra bên ngoài:** gây thông tin mâu thuẫn hoặc vi phạm quy trình phê duyệt.
- **Bỏ qua Legal/Privacy/Compliance:** có thể bỏ lỡ nghĩa vụ thông báo và bảo toàn hồ sơ.
- **Không quản lý phiên bản:** các bên dùng những con số và kết luận khác nhau.
- **Gửi thông tin nhạy cảm qua kênh không phù hợp:** làm tăng rủi ro trong chính quá trình ứng phó.
- **Dừng cập nhật khi dịch vụ đã khôi phục:** bỏ qua điều tra, rủi ro còn lại và hành động sau sự cố.

## 25. Đo lường chất lượng truyền thông điều hành

Chỉ số nên đánh giá khả năng cung cấp thông tin và hỗ trợ quyết định, không chỉ số lượng email hoặc cuộc họp.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian từ khi đạt ngưỡng đến executive notification | Tính kịp thời của chuyển cấp | Định nghĩa mốc bắt đầu và nhóm sự cố thuộc phạm vi |
| Tỷ lệ bản cập nhật đúng cadence | Kỷ luật truyền thông | Phân biệt cập nhật đúng lịch với thông báo khẩn cấp |
| Tỷ lệ bản tin có timestamp và trạng thái xác minh | Chất lượng dữ kiện | Kiểm tra nhãn confirmed/estimated/unknown |
| Tỷ lệ quyết định có owner và deadline | Khả năng chuyển thông tin thành hành động | Theo dõi quyết định quá hạn |
| Thời gian chờ quyết định trọng yếu | Hiệu quả điều phối | Phân tích theo cấp thẩm quyền và loại quyết định |
| Tỷ lệ action hoàn tất đúng hạn | Mức độ thực thi quyết định | Xác minh bằng bằng chứng, không chỉ tự báo cáo |
| Số lần phải đính chính do thông tin sai | Độ tin cậy của báo cáo | Phân tích nguồn sai lệch và biện pháp phòng ngừa |
| Tỷ lệ người nhận phù hợp | Chất lượng phân phối | Kiểm tra cả thiếu người nhận và chia sẻ quá rộng |
| Tỷ lệ thông điệp bên ngoài được phê duyệt đúng quy trình | Kỷ luật phát ngôn | Theo dõi ngoại lệ và nguyên nhân |
| Kết quả phản hồi sau sự cố | Mức độ hữu ích của thông tin | Thu thập phản hồi từ người ra quyết định và nhóm ứng phó |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, owner, tần suất và ngưỡng hành động. Số lần đính chính tăng có thể do chất lượng dữ liệu giảm hoặc do tổ chức minh bạch hơn khi cập nhật thông tin mới; cần phân tích bối cảnh trước khi kết luận.

## 26. Đóng sự cố và truyền thông sau sự cố

Khi sự cố chuyển sang trạng thái ổn định hoặc đóng, cần thông báo rõ điều kiện đóng và phần việc còn mở. Đóng incident không đồng nghĩa mọi rủi ro, hành động hoặc nghĩa vụ đã hoàn tất.

Thông tin kết thúc nên nêu:

- Trạng thái cuối và thời điểm xác nhận.
- Dịch vụ đã khôi phục ở mức nào và có giới hạn gì.
- Tác động đã xác minh và phần chưa thể kết luận.
- Biện pháp containment, eradication và recovery đã thực hiện.
- Rủi ro còn lại, biện pháp giám sát và điều kiện mở lại.
- Nghĩa vụ thông báo hoặc cam kết với bên liên quan đã hoàn thành hay còn theo dõi.
- Hành động sau sự cố, owner, deadline và cơ chế giám sát.
- Thời điểm dự kiến review sau sự cố và báo cáo cuối.

### Post-incident review

Đánh giá sau sự cố nên xem xét cả chất lượng truyền thông:

- Người có thẩm quyền có được thông tin đúng lúc không?
- Bản tin có đủ thông tin để ra quyết định không?
- Các số liệu và định nghĩa có nhất quán không?
- Có thông tin nào bị gửi sai đối tượng hoặc qua kênh không phù hợp không?
- Quyết định có được ghi lại và chuyển thành hành động không?
- Có điểm nghẽn do danh sách liên lạc, thẩm quyền hoặc quy trình phê duyệt không?
- Mẫu báo cáo, cadence hoặc ngưỡng chuyển cấp cần thay đổi gì?

Kết quả cần được chuyển thành hành động cải tiến có owner và thời hạn, không dừng ở việc ghi nhận bài học.

## 27. Cách triển khai chương trình executive communication

Để chuẩn bị trước khi có sự cố, tổ chức có thể thực hiện theo trình tự:

1. **Xác định đối tượng và thẩm quyền:** lập danh sách người nhận, người thay thế và quyết định họ có thể đưa ra.
2. **Thiết lập tiêu chí chuyển cấp:** liên kết mức độ sự cố, tác động và nghĩa vụ với nhóm cần thông báo.
3. **Phân công vai trò:** chỉ định incident commander, communications lead, technical lead, business owner và approver.
4. **Chuẩn hóa mẫu:** chuẩn bị initial update, situation report, decision request, external holding statement và closure report.
5. **Định nghĩa cadence:** quy định nhịp cập nhật theo mức độ và điều kiện cập nhật sớm.
6. **Chuẩn bị kênh dự phòng:** kiểm tra khả năng liên lạc khi hệ thống email/chat chính bị ảnh hưởng.
7. **Thiết lập decision/action log:** xác định nơi lưu, quyền truy cập và cách truy vết.
8. **Phối hợp Legal/Privacy/Communications:** thống nhất cách đánh giá nghĩa vụ và phê duyệt thông điệp bên ngoài.
9. **Diễn tập:** kiểm tra khả năng tổng hợp thông tin, ra quyết định, chuyển cấp và cập nhật trong tình huống giả định.
10. **Cải tiến:** dùng kết quả diễn tập và sự cố thật để điều chỉnh danh sách, mẫu, cadence và tiêu chí.

### Danh sách tự kiểm tra

- [ ] Có tiêu chí rõ để xác định khi nào cần thông báo lãnh đạo.
- [ ] Danh sách liên hệ và người thay thế được cập nhật.
- [ ] Incident commander và communications lead được chỉ định.
- [ ] Bản tin phân biệt confirmed, estimated, suspected và unknown.
- [ ] Tác động được mô tả theo dịch vụ, khách hàng, dữ liệu và hoạt động.
- [ ] Rủi ro còn lại và hành động ứng phó được nêu rõ.
- [ ] Quyết định cần lãnh đạo có lựa chọn, khuyến nghị và deadline.
- [ ] Nghĩa vụ pháp lý/hợp đồng được Legal/Privacy xác minh.
- [ ] Thông điệp bên ngoài có người phê duyệt và người phát ngôn.
- [ ] Kênh liên lạc dự phòng đã được kiểm tra.
- [ ] Decision log và action log có owner, thời gian và bằng chứng.
- [ ] Bản cập nhật có timestamp, version và lịch tiếp theo.
- [ ] Quy trình đóng sự cố và post-incident review có đánh giá truyền thông.

Executive communication giúp lãnh đạo điều hành sự cố dựa trên thông tin đúng thời điểm, hiểu rõ mức độ chắc chắn và biết quyết định nào cần đưa ra. Khi thông điệp được phân theo người nhận, bám vào tác động kinh doanh, nêu rõ rủi ro còn lại, có owner và deadline, đồng thời được bảo vệ qua kênh phù hợp, tổ chức có thể phối hợp ứng phó tốt hơn và giải trình nhất quán trong suốt vòng đời sự cố.
