# Tolerance for disruption

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích disruption tolerance và vai trò của nó trong quản trị khả năng chống chịu của tổ chức.
- Phân biệt ngưỡng chịu đựng gián đoạn với RTO, RPO, MTPD và mức hoạt động tối thiểu.
- Xác định giới hạn gián đoạn theo thời gian, dữ liệu, năng lực phục vụ, phạm vi khách hàng và nghĩa vụ.
- Sử dụng phân tích tác động kinh doanh để thiết lập ngưỡng chịu đựng có căn cứ.
- Phân tích phụ thuộc và kịch bản gián đoạn để xác định điểm vượt ngưỡng.
- Chuyển ngưỡng chịu đựng thành mục tiêu phục hồi, cảnh báo, phương án duy trì và tiêu chí chuyển cấp.
- Kiểm thử khả năng duy trì hoạt động trong giới hạn đã đặt ra và quản lý rủi ro còn lại.

## 1. Tolerance for disruption là gì?

**Tolerance for disruption** (ngưỡng chịu đựng gián đoạn) là mức độ gián đoạn tối đa mà tổ chức có thể chấp nhận đối với một dịch vụ, quy trình, hoạt động hoặc mục tiêu trong những điều kiện đã xác định, trước khi hậu quả trở nên không thể chấp nhận. Ngưỡng này giúp tổ chức biết cần duy trì hoạt động ở mức nào, trong bao lâu, với mức mất dữ liệu hoặc suy giảm dịch vụ ra sao và khi nào phải kích hoạt biện pháp phục hồi hoặc chuyển cấp.

Gián đoạn có thể do mất điện, lỗi hạ tầng, tấn công mạng, sự cố nhà cung cấp, lỗi phần mềm, thiên tai, thiếu nhân lực, sự cố cơ sở vật chất hoặc thay đổi không thành công. Tổ chức cần xác định không chỉ thời gian hệ thống ngừng hoạt động, mà cả khả năng phục vụ khách hàng, xử lý giao dịch, truy cập dữ liệu, duy trì an toàn và đáp ứng nghĩa vụ trong thời gian suy giảm.

Ví dụ, một dịch vụ tiếp nhận đơn hàng trực tuyến có thể chịu được việc xử lý chậm trong một khoảng thời gian ngắn nếu khách hàng vẫn có thể gửi yêu cầu và dữ liệu được lưu an toàn. Nhưng nếu đơn hàng bị mất, giao dịch thanh toán không thể đối soát hoặc khách hàng không thể nhận thông tin xác nhận trong thời gian dài, tác động có thể vượt giới hạn chấp nhận. Vì vậy, ngưỡng chịu đựng cần mô tả cả thời gian, dữ liệu và mức dịch vụ.

Ngưỡng chịu đựng là một quyết định quản trị dựa trên tác động và khả năng thực tế. Nó không đơn giản là con số kỹ thuật do nhóm CNTT tự đặt. Chủ sở hữu dịch vụ, nghiệp vụ, công nghệ, rủi ro và lãnh đạo cần phối hợp để xác định mức tổ chức có thể chịu được và nguồn lực cần thiết để duy trì mức đó.

## 2. Vì sao cần xác định ngưỡng chịu đựng gián đoạn?

Không có dịch vụ nào có thể bảo đảm hoạt động liên tục trong mọi tình huống. Tổ chức cần lựa chọn mức phục hồi và mức dự phòng phù hợp với tác động nếu dịch vụ bị gián đoạn. Nếu không xác định ngưỡng, các nhóm có thể đặt mục tiêu phục hồi tùy ý, đầu tư thiếu hoặc quá mức, và không biết khi nào tình trạng gián đoạn đã trở nên nghiêm trọng.

Ngưỡng chịu đựng giúp:

- **Ưu tiên dịch vụ:** nhận diện hoạt động nào cần phục hồi trước và hoạt động nào có thể tạm thời suy giảm.
- **Thiết lập mục tiêu phục hồi:** làm căn cứ xác định RTO, RPO và mức hoạt động tối thiểu.
- **Phân bổ nguồn lực:** quyết định đầu tư dự phòng, nhân lực, năng lực xử lý và hợp đồng hỗ trợ.
- **Điều phối ứng phó:** xác định thời điểm kích hoạt kế hoạch liên tục, phương án thay thế hoặc chuyển cấp.
- **Quản lý nhà cung cấp:** chuyển yêu cầu liên tục thành điều khoản dịch vụ, bằng chứng và kiểm thử.
- **Bảo vệ khách hàng và dữ liệu:** giới hạn mức gián đoạn, mất dữ liệu và suy giảm chất lượng có thể chấp nhận.
- **Đánh giá rủi ro:** so sánh kịch bản gián đoạn với giới hạn đã phê duyệt.
- **Kiểm tra khả năng chống chịu:** đo xem tổ chức có thể duy trì hoạt động trong tình huống căng thẳng hay không.
- **Hỗ trợ quyết định lãnh đạo:** minh bạch đánh đổi giữa chi phí, khả năng phục hồi và mức rủi ro còn lại.

Nếu ngưỡng chỉ được ghi trong tài liệu nhưng không liên kết với năng lực kỹ thuật, nhân sự, nhà cung cấp và quy trình vận hành, tổ chức có thể tin rằng mình phục hồi trong giới hạn trong khi chưa từng chứng minh được điều đó.

## 3. Các khái niệm liên quan

Ngưỡng chịu đựng gián đoạn thường được xác định cùng với các mục tiêu liên tục kinh doanh và phục hồi công nghệ. Các khái niệm liên quan có quan hệ nhưng không thể thay thế lẫn nhau.

| Khái niệm | Ý nghĩa | Câu hỏi chính |
|---|---|---|
| Disruption tolerance | Giới hạn gián đoạn có thể chấp nhận theo các chiều đã xác định | Tổ chức có thể chịu mức suy giảm nào trước khi hậu quả không thể chấp nhận? |
| MTPD / MAO | Thời gian gián đoạn tối đa có thể chịu đựng hoặc thời gian hoạt động có thể vắng mặt trước khi tác động không thể chấp nhận | Hoạt động có thể ngừng tối đa bao lâu? |
| RTO | Mục tiêu thời gian khôi phục dịch vụ hoặc quy trình về mức hoạt động đã xác định | Cần khôi phục trong bao lâu? |
| RPO | Điểm khôi phục dữ liệu theo khoảng thời gian dữ liệu có thể mất | Có thể chấp nhận mất dữ liệu của khoảng thời gian nào? |
| MBCO | Mức hoạt động tối thiểu cần duy trì hoặc khôi phục trong thời gian gián đoạn | Cần cung cấp tối thiểu những chức năng nào? |
| SLA | Cam kết mức dịch vụ giữa các bên | Nhà cung cấp cam kết cung cấp dịch vụ ở mức nào? |
| BIA | Phân tích tác động kinh doanh khi hoạt động bị gián đoạn theo thời gian | Hậu quả tăng như thế nào khi gián đoạn kéo dài? |
| Business continuity | Khả năng duy trì hoạt động ở mức đã xác định trong khi có gián đoạn | Làm thế nào tiếp tục cung cấp sản phẩm hoặc dịch vụ? |
| Resilience | Khả năng dự đoán, chịu đựng, thích ứng, phục hồi và học hỏi từ gián đoạn | Tổ chức có thể tiếp tục và thích nghi khi điều kiện thay đổi không? |

### 3.1. Disruption tolerance và MTPD/MAO

MTPD (Maximum Tolerable Period of Disruption) thường được dùng để mô tả khoảng thời gian tối đa mà hoạt động có thể bị gián đoạn trước khi hậu quả trở nên không thể chấp nhận. MAO (Maximum Acceptable Outage) cũng được dùng trong một số phương pháp với ý nghĩa gần tương tự. Cách dùng thuật ngữ có thể khác giữa các tổ chức và tiêu chuẩn; chính sách nội bộ cần định nghĩa rõ.

Disruption tolerance có thể rộng hơn một giới hạn thời gian. Nó có thể gồm thời gian ngừng dịch vụ, mức suy giảm năng lực, lượng dữ liệu mất, số khách hàng bị ảnh hưởng, mức backlog, phạm vi địa lý và điều kiện an toàn hoặc tuân thủ. MTPD là một thành phần thời gian quan trọng trong bức tranh đó.

### 3.2. Disruption tolerance và RTO

RTO là mục tiêu phục hồi mà tổ chức đặt ra để đưa hoạt động trở lại trong thời gian xác định. RTO cần ngắn hơn giới hạn thời gian chịu đựng, tạo khoảng đệm cho việc xác minh, ổn định và xử lý tồn đọng. Nếu RTO bằng hoặc dài hơn MTPD, kế hoạch có thể không kịp phục hồi trước khi tác động vượt giới hạn.

Ví dụ, nếu một dịch vụ có thể chịu gián đoạn tối đa 8 giờ, tổ chức có thể đặt RTO 4 giờ để còn thời gian kiểm tra tính toàn vẹn và khôi phục quy trình. Con số cụ thể phải dựa trên BIA và năng lực thực tế, không lấy ví dụ làm chuẩn chung.

### 3.3. Disruption tolerance và RPO

RPO xác định mức dữ liệu có thể mất khi khôi phục. Một dịch vụ có thể được khởi động lại trong 2 giờ nhưng nếu chỉ khôi phục được dữ liệu của ngày hôm trước, tổ chức vẫn có thể vượt ngưỡng chịu đựng do mất giao dịch hoặc hồ sơ. Vì vậy, thời gian phục hồi và khả năng phục hồi dữ liệu phải được xem xét cùng nhau.

### 3.4. Disruption tolerance và MBCO

MBCO (Minimum Business Continuity Objective) mô tả mức hoạt động tối thiểu cần duy trì hoặc khôi phục trong thời gian gián đoạn. Ví dụ, tổng đài có thể không xử lý được mọi yêu cầu nhưng vẫn cần tiếp nhận yêu cầu khẩn cấp và cung cấp thông tin thiết yếu. MBCO giúp xác định “dịch vụ tối thiểu” có ý nghĩa gì trong thực tế.

### 3.5. Disruption tolerance và SLA

SLA là cam kết giữa khách hàng và nhà cung cấp, có thể quy định tính sẵn sàng, thời gian phản hồi hoặc hỗ trợ. SLA không tự động bằng ngưỡng chịu đựng của tổ chức. Một SLA cho phép gián đoạn lâu hơn mức nghiệp vụ có thể chịu được sẽ tạo khoảng trống rủi ro; ngược lại, SLA nghiêm ngặt hơn nhiều so với nhu cầu có thể làm tăng chi phí mà không tạo lợi ích tương xứng.

## 4. Ngưỡng chịu đựng có nhiều chiều

Một tổ chức không nên mô tả khả năng chịu đựng chỉ bằng câu “dịch vụ có thể ngừng tối đa X giờ”. Một số dịch vụ có thể tiếp tục hoạt động ở chế độ suy giảm, nhưng không thể chịu mất dữ liệu hoặc vi phạm giới hạn an toàn.

### 4.1. Thời gian gián đoạn

Xác định thời gian dịch vụ có thể ngừng hoàn toàn hoặc không thể thực hiện chức năng thiết yếu. Cần làm rõ mốc bắt đầu tính thời gian: từ khi sự cố xảy ra, từ khi phát hiện, từ khi dịch vụ không còn đáp ứng hay từ khi kích hoạt kế hoạch. Nên quy định cách đo thống nhất.

### 4.2. Mức năng lực phục vụ

Xác định tỷ lệ năng lực tối thiểu cần duy trì, chẳng hạn phần trăm giao dịch, số yêu cầu mỗi giờ, số người dùng đồng thời hoặc số địa điểm có thể hoạt động. Năng lực tối thiểu phải gắn với nhu cầu thực tế trong thời gian gián đoạn.

### 4.3. Phạm vi khách hàng hoặc người dùng

Xác định nhóm khách hàng, nhân viên, đối tác hoặc địa điểm nào có thể bị ảnh hưởng. Một gián đoạn cục bộ có thể chấp nhận được trong khi gián đoạn đồng thời trên toàn bộ khách hàng hoặc toàn bộ vùng hoạt động có thể vượt ngưỡng.

### 4.4. Mức mất dữ liệu

Xác định lượng dữ liệu hoặc khoảng thời gian dữ liệu có thể mất, dữ liệu nào cần bảo toàn tuyệt đối và cách xử lý giao dịch đang chờ. Cần phân biệt mất dữ liệu vĩnh viễn với dữ liệu tạm thời chưa thể truy cập.

### 4.5. Tính toàn vẹn và độ chính xác

Một dịch vụ vẫn có thể hoạt động nhưng tạo dữ liệu sai, xử lý trùng giao dịch hoặc cập nhật không nhất quán. Ngưỡng cần xác định tỷ lệ lỗi, sai lệch đối soát hoặc số bản ghi không toàn vẹn có thể chấp nhận trước khi phải dừng xử lý.

### 4.6. Backlog và thời gian xử lý tồn đọng

Khi hệ thống bị gián đoạn, yêu cầu có thể tích lũy. Tổ chức cần xác định backlog tối đa, tốc độ xử lý sau phục hồi và thời gian để trở lại trạng thái bình thường. Khôi phục hệ thống nhưng không xử lý hết tồn đọng có thể khiến tác động tiếp tục kéo dài.

### 4.7. An toàn, pháp lý và nghĩa vụ

Một số hoạt động không được phép tiếp tục ở chế độ suy giảm nếu điều kiện an toàn, kiểm soát hoặc nghĩa vụ không còn được đáp ứng. Ví dụ, nếu không thể xác minh danh tính hoặc tính toàn vẹn giao dịch, tổ chức có thể phải tạm dừng một chức năng dù khách hàng đang cần dịch vụ.

### 4.8. Tác động tích lũy

Các gián đoạn ngắn lặp đi lặp lại có thể gây hậu quả lớn hơn một lần gián đoạn đơn lẻ. Cần xem xét tổng thời gian gián đoạn trong kỳ, số lần gián đoạn, thời gian phục hồi giữa các lần và tác động tích lũy đến khách hàng, nhân viên hoặc nghĩa vụ.

### 4.9. Ví dụ bảng ngưỡng đa chiều

| Chiều | Câu hỏi | Ví dụ cách biểu đạt ngưỡng |
|---|---|---|
| Thời gian | Dịch vụ có thể ngừng tối đa bao lâu? | Không vượt quá giới hạn thời gian đã được phê duyệt |
| Năng lực | Cần duy trì bao nhiêu năng lực? | Duy trì ít nhất mức xử lý tối thiểu của quy trình |
| Dữ liệu | Có thể mất dữ liệu trong khoảng nào? | Không vượt quá RPO được phê duyệt |
| Toàn vẹn | Sai lệch nào không thể chấp nhận? | Không tiếp tục giao dịch nếu không thể đối soát |
| Khách hàng | Phạm vi ảnh hưởng tối đa là bao nhiêu? | Ưu tiên duy trì nhóm khách hàng/dịch vụ thiết yếu |
| Backlog | Tồn đọng có thể tích lũy đến mức nào? | Phải xử lý backlog trong thời hạn đã xác định |
| Tuân thủ | Có điều kiện nào bắt buộc phải duy trì? | Không vận hành nếu không đáp ứng kiểm soát bắt buộc |
| An toàn | Có rủi ro nào khiến hoạt động phải dừng? | Dừng chức năng khi không thể bảo đảm điều kiện an toàn |

Các ngưỡng trong bảng cần được cụ thể hóa cho từng dịch vụ. Không nên áp dụng cùng một con số cho mọi hoạt động.

## 5. Cơ sở xác định ngưỡng chịu đựng

Ngưỡng phải phản ánh hậu quả thực tế và giới hạn mà tổ chức sẵn sàng chấp nhận. Cần kết hợp BIA, khẩu vị rủi ro, nghĩa vụ, nhu cầu khách hàng và năng lực vận hành.

### 5.1. Phân tích tác động kinh doanh (BIA)

BIA xem xét hậu quả khi một hoạt động hoặc dịch vụ bị gián đoạn theo thời gian. Tác động có thể tăng dần: ban đầu chỉ gây bất tiện, sau đó tạo backlog, mất doanh thu, vi phạm cam kết, ảnh hưởng khách hàng hoặc gây hậu quả pháp lý.

BIA cần xác định:

- Dịch vụ và hoạt động được phân tích.
- Chủ sở hữu và nhóm phụ thuộc.
- Khách hàng, đối tác và đối tượng bị ảnh hưởng.
- Tác động tài chính, vận hành, pháp lý, tuân thủ và uy tín.
- Thời điểm tác động bắt đầu trở nên đáng kể.
- Thời điểm tác động trở nên không thể chấp nhận.
- Nguồn lực, dữ liệu và nhà cung cấp cần thiết để phục hồi.
- Mức hoạt động tối thiểu có thể duy trì.

### 5.2. Khẩu vị và khả năng chịu rủi ro

Khẩu vị rủi ro thể hiện loại và mức rủi ro tổ chức sẵn sàng chấp nhận để đạt mục tiêu. Khả năng chịu đựng gián đoạn cần nằm trong giới hạn khẩu vị và khả năng chịu đựng tổng thể. Một đơn vị không nên tự đặt ngưỡng cho phép gián đoạn vượt quá mức lãnh đạo đã chấp nhận đối với dịch vụ trọng yếu.

### 5.3. Nghĩa vụ pháp lý và hợp đồng

Yêu cầu pháp luật, quy định ngành, hợp đồng và cam kết khách hàng có thể tạo giới hạn cứng. Ví dụ, một số dữ liệu hoặc giao dịch cần được xử lý, lưu giữ hoặc thông báo theo điều kiện cụ thể. Chủ sở hữu cần xác định nghĩa vụ áp dụng cùng pháp chế và tuân thủ; không nên tự suy ra một ngưỡng chung cho mọi tổ chức.

### 5.4. Kỳ vọng khách hàng và thị trường

Khách hàng có thể chấp nhận một mức gián đoạn đối với dịch vụ không thiết yếu nhưng không chấp nhận cùng mức đối với dịch vụ ảnh hưởng đến giao dịch, sức khỏe, an toàn hoặc sinh kế. Cần xem xét cam kết đã công bố, điều khoản hợp đồng và kỳ vọng hợp lý của người sử dụng.

### 5.5. Khả năng thực tế

Ngưỡng chịu đựng cần khả thi về công nghệ, nhân lực, quy trình và tài chính. Nếu BIA cho thấy tổ chức chỉ có thể chịu gián đoạn 2 giờ nhưng kiến trúc hiện tại cần 12 giờ để phục hồi, đây là khoảng trống cần được xử lý hoặc chuyển cấp, không phải lý do để tự động sửa ngưỡng lên 12 giờ.

### 5.6. Kịch bản căng thẳng

Không chỉ đánh giá sự cố đơn giản như lỗi một máy chủ. Cần xem xét các tình huống phức tạp như mất toàn bộ vùng hạ tầng, ransomware, sự cố nhà cung cấp, mất kết nối diện rộng, thiếu nhân sự chủ chốt hoặc nhiều sự cố đồng thời. Kịch bản giúp xác định ngưỡng có còn phù hợp trong điều kiện bất lợi hay không.

## 6. Quy trình thiết lập ngưỡng chịu đựng gián đoạn

### Bước 1: Xác định dịch vụ và phạm vi

Xác định dịch vụ hoặc hoạt động cần thiết lập ngưỡng, chủ sở hữu, khách hàng, địa điểm, dữ liệu và các đơn vị tham gia. Phân tích ở cấp dịch vụ đầu cuối khi có thể, thay vì chỉ xem một hệ thống công nghệ.

### Bước 2: Mô tả hoạt động bình thường

Ghi nhận giờ hoạt động, khối lượng, mức dịch vụ, số giao dịch, nhóm người dùng, thời gian cao điểm, các chỉ số chất lượng và phụ thuộc chính. Đây là cơ sở để hiểu mức suy giảm trong sự cố.

### Bước 3: Xác định tác động theo thời gian

Mô tả tác động sau các mốc gián đoạn phù hợp, ví dụ sau 30 phút, 2 giờ, 8 giờ, 1 ngày hoặc theo chu kỳ nghiệp vụ. Các mốc cần phản ánh đặc thù dịch vụ; không dùng một chuỗi thời gian cố định cho tất cả.

### Bước 4: Xác định mức không thể chấp nhận

Chủ sở hữu nghiệp vụ và các bên liên quan xác định khi nào tác động vượt giới hạn. Xem xét cả thời gian, dữ liệu, năng lực, khách hàng, backlog, an toàn và nghĩa vụ.

### Bước 5: Thiết lập MTPD/MAO và các ngưỡng khác

Ghi nhận thời gian gián đoạn tối đa, mức mất dữ liệu, mức hoạt động tối thiểu, giới hạn backlog và điều kiện buộc phải dừng. Mỗi ngưỡng cần có định nghĩa và phương pháp đo.

### Bước 6: Xác định RTO, RPO và MBCO

Đặt mục tiêu phục hồi đủ sớm để có khoảng đệm trước khi chạm ngưỡng. Xác định mức hoạt động tối thiểu cần duy trì và khả năng phục hồi dữ liệu phù hợp.

### Bước 7: Phân tích phụ thuộc

Xác định ứng dụng, hạ tầng, nhà cung cấp, dữ liệu, nhân lực, cơ sở vật chất và dịch vụ hỗ trợ cần thiết. Tính đến phụ thuộc gián tiếp và điểm lỗi đơn.

### Bước 8: Đánh giá năng lực hiện tại

So sánh ngưỡng với kiến trúc, năng lực dự phòng, thời gian phục hồi, nhân lực và phương án thủ công hiện có. Xác định khoảng trống.

### Bước 9: Phê duyệt và chuyển thành yêu cầu

Trình chủ sở hữu và cấp có thẩm quyền phê duyệt. Chuyển ngưỡng thành yêu cầu cho kế hoạch liên tục, DR, hợp đồng nhà cung cấp, giám sát, cảnh báo và kiểm thử.

### Bước 10: Kiểm thử và rà soát

Thực hiện diễn tập hoặc kiểm thử phục hồi để chứng minh khả năng đạt mục tiêu. Rà soát khi dịch vụ, công nghệ, dữ liệu, nhà cung cấp, nghĩa vụ hoặc mức độ trọng yếu thay đổi.

~~~mermaid
flowchart TD
    A[Xác định dịch vụ và chủ sở hữu] --> B[Mô tả hoạt động bình thường]
    B --> C[Phân tích tác động theo thời gian]
    C --> D[Xác định điểm vượt giới hạn]
    D --> E[Thiết lập MTPD và ngưỡng đa chiều]
    E --> F[Xác định RTO, RPO và MBCO]
    F --> G[Phân tích phụ thuộc và năng lực]
    G --> H[Đánh giá khoảng trống]
    H --> I[Phê duyệt và chuyển thành yêu cầu]
    I --> J[Kiểm thử, đo lường và rà soát]
    J --> C
~~~

## 7. Phân tích tác động theo thời gian

Tác động thường tăng khi gián đoạn kéo dài. Phân tích theo mốc thời gian giúp xác định thời điểm tổ chức cần chuyển từ xử lý thông thường sang phương án liên tục hoặc khủng hoảng.

### 7.1. Mô tả đường cong tác động

Với mỗi dịch vụ, có thể lập bảng tác động theo các khoảng thời gian:

| Thời gian gián đoạn | Tác động có thể xuất hiện | Câu hỏi quản trị |
|---|---|---|
| Giai đoạn đầu | Chậm xử lý, hàng đợi tăng, nhân viên chuyển sang cách làm tạm thời | Có thể duy trì hoạt động tối thiểu không? |
| Gián đoạn kéo dài | Backlog tăng, khách hàng không nhận được phản hồi, chi phí hỗ trợ tăng | Cần kích hoạt phương án thay thế nào? |
| Gần ngưỡng chịu đựng | Cam kết dịch vụ có nguy cơ bị vi phạm, giao dịch tồn đọng lớn, tác động tài chính tăng | Ai phải quyết định ưu tiên hoặc phân bổ nguồn lực? |
| Vượt ngưỡng | Tác động không thể chấp nhận, có thể ảnh hưởng nghĩa vụ, an toàn hoặc hoạt động cốt lõi | Cần chuyển cấp, thông báo hoặc thay đổi mô hình hoạt động ra sao? |

### 7.2. Không phải tác động tăng tuyến tính

Một số dịch vụ có tác động tăng chậm rồi tăng nhanh khi gần đến mốc quan trọng. Ví dụ, hệ thống thanh toán có thể chịu được một khoảng gián đoạn ngắn, nhưng nếu gián đoạn kéo dài qua thời điểm đối soát hoặc kỳ thanh toán, hậu quả có thể tăng mạnh.

Một số hoạt động có ngưỡng cứng. Dịch vụ giám sát an toàn có thể cần duy trì liên tục vì khoảng trống giám sát trong thời gian ngắn cũng có thể tạo cơ hội cho sự cố khác. Một số hoạt động khác có thể trì hoãn vài ngày mà không gây hậu quả nghiêm trọng.

### 7.3. Phân biệt thời gian phát hiện và thời gian phục hồi

Tổng thời gian tác động không chỉ gồm thời gian sửa lỗi. Cần tính cả thời gian phát hiện, xác minh, quyết định, kích hoạt kế hoạch, khôi phục, kiểm tra và xử lý backlog. Nếu tổ chức chỉ đo thời gian từ lúc bắt đầu khôi phục đến lúc hệ thống hoạt động, có thể đánh giá thấp thời gian gián đoạn thực tế.

### 7.4. Ví dụ đường cong tác động

~~~text
Mức tác động
  ^
  |                               ______ Vượt ngưỡng
  |                         _____/
  |                   _____/
  |             _____/
  |___________/
  +------------------------------------> Thời gian gián đoạn
        T1       T2       T3

T1: tác động bắt đầu đáng kể
T2: cần chuyển sang phương án duy trì
T3: chạm giới hạn chịu đựng
~~~

Đây là hình minh họa khái niệm, không phải mô hình định lượng. Đường cong thực tế cần được xây dựng từ dữ liệu vận hành, BIA và ý kiến chủ sở hữu.

## 8. Liên kết ngưỡng với RTO, RPO và MBCO

Các mục tiêu cần được thiết kế đồng bộ. Nếu RTO, RPO và MBCO không đáp ứng ngưỡng chịu đựng, kế hoạch liên tục có thể không bảo vệ được hoạt động.

### 8.1. RTO phải có khoảng đệm

Nếu MTPD là thời gian tối đa trước khi tác động không thể chấp nhận, RTO cần ngắn hơn MTPD. Khoảng đệm dành cho xác minh tính toàn vẹn, ổn định dịch vụ, xử lý tồn đọng và điều chỉnh quy trình. Không nên đặt RTO sát ngưỡng mà không tính các bước sau khi hệ thống khởi động.

### 8.2. RPO phải phù hợp với mức mất dữ liệu

RPO cần được xác định theo hậu quả của việc mất dữ liệu và khả năng tái tạo. Với dữ liệu giao dịch quan trọng, RPO có thể rất thấp; với dữ liệu tham khảo có thể tái tạo, mức chấp nhận có thể khác. Cần xác định dữ liệu nào thuộc phạm vi và cách kiểm tra bản sao có thể khôi phục.

### 8.3. MBCO cần mô tả chức năng tối thiểu

MBCO không nên chỉ ghi “duy trì dịch vụ ở mức tối thiểu”. Cần mô tả chức năng nào phải còn hoạt động, nhóm khách hàng nào được ưu tiên, năng lực tối thiểu, quy trình thay thế và thời gian có thể duy trì chế độ đó.

### 8.4. Ví dụ liên kết mục tiêu

Giả sử một dịch vụ tiếp nhận yêu cầu hỗ trợ có ngưỡng chịu đựng gián đoạn tối đa 10 giờ. BIA cho thấy sau 6 giờ, lượng yêu cầu tồn đọng và ảnh hưởng khách hàng bắt đầu tăng mạnh. Tổ chức có thể đặt RTO 4 giờ, RPO 30 phút và MBCO là tiếp nhận yêu cầu khẩn cấp qua kênh thay thế trong thời gian hệ thống chính gián đoạn. Các con số này chỉ minh họa cách liên kết mục tiêu; giá trị thực tế cần được chủ sở hữu phê duyệt và kiểm thử.

### 8.5. Kiểm tra tính nhất quán

Khi rà soát, cần hỏi:

- RTO có ngắn hơn giới hạn thời gian chịu đựng và có khoảng đệm không?
- RPO có đáp ứng mức mất dữ liệu chấp nhận được không?
- MBCO có thực sự duy trì được mục tiêu thiết yếu không?
- Năng lực dự phòng có đáp ứng RTO và MBCO trong tình huống thực tế không?
- Các mục tiêu có tính đến phụ thuộc nhà cung cấp và nhân lực không?
- Kết quả kiểm thử có chứng minh được mục tiêu hay chỉ là ước tính?

## 9. Ngưỡng chịu đựng ở cấp dịch vụ đầu cuối

Một dịch vụ nghiệp vụ thường dựa vào nhiều thành phần: ứng dụng, mạng, định danh, dữ liệu, nhà cung cấp, nhân lực và cơ sở vật chất. Thiết lập ngưỡng riêng cho từng máy chủ không đủ để chứng minh dịch vụ đầu cuối có thể tiếp tục.

### 9.1. Xác định dịch vụ đầu cuối

Mô tả dịch vụ từ góc nhìn người dùng hoặc khách hàng: họ cần làm gì, qua kênh nào, trong thời gian nào và kết quả nào phải được bảo đảm. Sau đó liên kết dịch vụ với các thành phần kỹ thuật và quy trình hỗ trợ.

### 9.2. Phân tích phụ thuộc

Xem xét:

- Ứng dụng và nền tảng công nghệ.
- Mạng, DNS, định danh và xác thực.
- Dữ liệu chính, bản sao lưu và khóa.
- Nhà cung cấp trực tiếp và subprocessor.
- Nhân sự chủ chốt và kỹ năng cần thiết.
- Cơ sở vật chất, điện, kết nối và thiết bị.
- Quy trình hỗ trợ, phê duyệt và đối soát.
- Các dịch vụ khác cần hoạt động đồng thời.

### 9.3. Phụ thuộc chung và sự cố tương quan

Hai thành phần được cho là dự phòng có thể cùng phụ thuộc một miền lỗi, tài khoản quản trị, nhà cung cấp mạng hoặc khu vực địa lý. Cần đánh giá nguyên nhân chung có thể làm mất cả thành phần chính và dự phòng. Không nên cộng các mức sẵn sàng thành một kết luận nếu các thành phần không độc lập.

### 9.4. Ngưỡng phải phản ánh toàn bộ chuỗi

Nếu ứng dụng được phục hồi trong 2 giờ nhưng dịch vụ định danh cần 5 giờ, dịch vụ đầu cuối có thể không phục hồi trong 2 giờ. Ngưỡng và mục tiêu cần tính đến thành phần chậm nhất hoặc phương án thay thế cho phụ thuộc đó.

## 10. Duy trì hoạt động trong chế độ suy giảm

Một tổ chức có thể duy trì một phần hoạt động khi hệ thống chính không khả dụng. Đây là cách giảm tác động trong khi chờ phục hồi, nhưng cần được thiết kế và kiểm soát trước.

### 10.1. Xác định hoạt động tối thiểu

Với mỗi dịch vụ, xác định:

- Chức năng nào phải tiếp tục.
- Chức năng nào có thể tạm dừng.
- Nhóm khách hàng hoặc giao dịch nào được ưu tiên.
- Năng lực tối thiểu và giới hạn tải.
- Dữ liệu cần có để thực hiện công việc.
- Ai có quyền kích hoạt và kết thúc chế độ suy giảm.
- Thời gian tối đa có thể duy trì chế độ này.

### 10.2. Quy trình thủ công

Phương án thủ công có thể dùng biểu mẫu, điện thoại, danh sách ngoại tuyến hoặc kênh dự phòng. Cần xác định cách kiểm tra danh tính, phê duyệt, ghi nhận giao dịch, đối soát và nhập lại dữ liệu sau khi hệ thống phục hồi.

Nếu quy trình thủ công không có kiểm soát, tổ chức có thể thay một rủi ro công nghệ bằng rủi ro gian lận, sai sót hoặc mất dữ liệu. Cần có biểu mẫu được quản lý, quyền truy cập, đánh số giao dịch, người kiểm tra và quy trình đối soát.

### 10.3. Giới hạn chế độ suy giảm

Chế độ suy giảm không nên kéo dài vô thời hạn. Cần đặt ngưỡng về thời gian, số giao dịch, backlog, năng lực nhân sự và điều kiện an toàn. Khi gần chạm ngưỡng, IC hoặc người phụ trách liên tục cần chuyển cấp để quyết định giảm tải, tạm dừng hoặc thay đổi ưu tiên.

### 10.4. Chuyển về hoạt động bình thường

Khi hệ thống chính phục hồi, cần đối soát dữ liệu đã xử lý thủ công, loại bỏ giao dịch trùng, kiểm tra tính toàn vẹn và thông báo cho người dùng. Không nên kết thúc phương án thay thế chỉ vì hệ thống đã trực tuyến.

## 11. Thiết lập cảnh báo và điểm chuyển cấp

Ngưỡng chịu đựng cần được chuyển thành tín hiệu vận hành để tổ chức hành động trước khi chạm giới hạn.

### 11.1. Các mức cảnh báo

Có thể thiết kế ba vùng:

- **Bình thường:** dịch vụ nằm trong giới hạn vận hành và có đủ khoảng đệm.
- **Cảnh báo:** một hoặc nhiều chỉ số tiến gần ngưỡng; cần kích hoạt biện pháp dự phòng, tăng giám sát hoặc chuẩn bị chuyển chế độ.
- **Vượt ngưỡng:** giới hạn đã bị chạm hoặc có nguy cơ chắc chắn bị vượt; cần chuyển cấp và thực hiện quyết định theo thẩm quyền.

Tên và số vùng cảnh báo tùy chính sách. Điều quan trọng là mỗi vùng phải gắn với chỉ số, chủ sở hữu, hành động và thời hạn.

### 11.2. Chỉ số kích hoạt

- Thời gian dịch vụ không đáp ứng chức năng thiết yếu.
- Tỷ lệ giao dịch thành công hoặc năng lực xử lý.
- Số lượng và tuổi của backlog.
- Mức dữ liệu chưa được sao lưu hoặc đồng bộ.
- Tỷ lệ lỗi và sai lệch đối soát.
- Số khách hàng hoặc địa điểm bị ảnh hưởng.
- Thời gian nhà cung cấp phản hồi hoặc khôi phục.
- Khả năng truy cập nhân lực, địa điểm và tài nguyên dự phòng.

### 11.3. Chuyển cấp theo thời gian còn lại

Không nên đợi đến khi vượt ngưỡng mới báo cáo. Có thể đặt mốc chuyển cấp dựa trên thời gian còn lại trước MTPD. Ví dụ, khi thời gian gián đoạn đạt một tỷ lệ nhất định của ngưỡng, cần thông báo cho chủ sở hữu và kích hoạt phương án tiếp theo. Tỷ lệ cụ thể cần dựa trên tốc độ phục hồi và thời gian cần để ra quyết định.

### 11.4. Cảnh báo dựa trên xu hướng

Một chỉ số vẫn nằm trong giới hạn nhưng đang xấu đi nhanh có thể báo hiệu sắp vượt ngưỡng. Cần theo dõi xu hướng, tốc độ tăng backlog, tỷ lệ lỗi và thời gian phản hồi của nhà cung cấp, thay vì chỉ kiểm tra giá trị tức thời.

## 12. Ví dụ thực tế: ngưỡng gián đoạn của dịch vụ xử lý đơn hàng

Một doanh nghiệp bán lẻ cung cấp dịch vụ đặt hàng trực tuyến. Dịch vụ phụ thuộc vào ứng dụng, cơ sở dữ liệu đơn hàng, cổng thanh toán, dịch vụ định danh và nền tảng gửi thông báo. Chủ sở hữu nghiệp vụ xác định khách hàng cần có khả năng tạo đơn, nhận xác nhận và tra cứu trạng thái.

### 12.1. Tác động theo thời gian

| Thời gian gián đoạn | Tác động minh họa |
|---|---|
| Giai đoạn đầu | Khách hàng không tạo được đơn; nhân viên tiếp nhận yêu cầu tăng |
| Sau một khoảng thời gian ngắn | Đơn hàng bị bỏ dở, khách hàng liên hệ hỗ trợ, backlog tăng |
| Gián đoạn kéo dài | Có nguy cơ mất doanh thu, quá tải tổng đài và vi phạm cam kết giao hàng |
| Gần giới hạn | Đơn hàng, thanh toán và tồn kho khó đối soát; ảnh hưởng khách hàng tăng mạnh |

### 12.2. Xác định ngưỡng đa chiều

Tổ chức có thể đặt các tiêu chí minh họa như:

- Thời gian không thể tiếp nhận đơn mới không vượt giới hạn được phê duyệt.
- Giao dịch thanh toán chưa xác định trạng thái phải được giữ để đối soát, không tự động tạo đơn trùng.
- Dữ liệu đơn hàng không được mất vượt RPO.
- Trong chế độ suy giảm, vẫn có thể tiếp nhận đơn qua kênh thay thế với phạm vi giới hạn.
- Backlog phải được xử lý trong thời hạn sau khi dịch vụ phục hồi.
- Nếu không thể xác minh tính toàn vẹn giao dịch, chức năng thanh toán phải tạm dừng.

### 12.3. Mục tiêu phục hồi

Sau BIA, tổ chức xác định MTPD, RTO, RPO và MBCO cho dịch vụ. RTO cần ngắn hơn MTPD; RPO phải đáp ứng yêu cầu bảo toàn đơn hàng; MBCO mô tả chức năng tối thiểu như tiếp nhận yêu cầu hoặc tra cứu thông tin thiết yếu. Các mục tiêu cần được kiểm thử cùng cổng thanh toán và dịch vụ định danh vì chúng là phụ thuộc đầu cuối.

### 12.4. Phương án duy trì

- Chuyển sang trang thông báo và biểu mẫu tiếp nhận yêu cầu có kiểm soát.
- Tạm dừng bước thanh toán nếu không thể xác minh trạng thái giao dịch.
- Ghi mã tham chiếu duy nhất để tránh tạo đơn trùng.
- Tăng nhân sự hỗ trợ và ưu tiên yêu cầu khẩn cấp.
- Đối soát giao dịch và đơn hàng trước khi mở lại chức năng tự động.

### 12.5. Tiêu chí phục hồi

Không chỉ kiểm tra trang web truy cập được. Cần xác minh đơn hàng được lưu đúng, thanh toán khớp, tồn kho nhất quán, thông báo được gửi, quyền truy cập hoạt động và backlog được xử lý theo mục tiêu. Chủ sở hữu nghiệp vụ xác nhận dịch vụ đã trở lại mức hoạt động chấp nhận được.

## 13. Quản lý ngưỡng đối với nhà cung cấp và dịch vụ thuê ngoài

Nếu dịch vụ trọng yếu phụ thuộc nhà cung cấp, ngưỡng chịu đựng của tổ chức phải được chuyển thành yêu cầu và được kiểm tra trong quan hệ hợp đồng.

### 13.1. Xác định phụ thuộc

Ghi nhận nhà cung cấp trực tiếp, subprocessor, hạ tầng, vị trí xử lý, hỗ trợ, dữ liệu và các thành phần cần thiết để duy trì dịch vụ. Xem xét cả phụ thuộc chung giữa nhiều dịch vụ.

### 13.2. Chuyển ngưỡng thành yêu cầu hợp đồng

Điều khoản có thể đề cập:

- Mức dịch vụ và phương pháp đo.
- Thời gian thông báo và phản hồi sự cố.
- Mục tiêu khôi phục và bằng chứng kiểm thử.
- Quyền truy cập dữ liệu, xuất dữ liệu và hỗ trợ chuyển đổi.
- Nghĩa vụ thông báo thay đổi hạ tầng hoặc subprocessor.
- Kế hoạch liên tục kinh doanh và phục hồi thảm họa.
- Cơ chế phối hợp, đầu mối và diễn tập.
- Nghĩa vụ bảo toàn bằng chứng và hỗ trợ điều tra.

### 13.3. Đánh giá SLA so với ngưỡng

So sánh SLA với MTPD, RTO, RPO và MBCO của tổ chức. Nếu SLA cho phép thời gian gián đoạn dài hơn giới hạn nội bộ, cần có phương án dự phòng hoặc chấp nhận rủi ro đúng thẩm quyền. Không nên cho rằng cam kết SLA đồng nghĩa nhà cung cấp chắc chắn đáp ứng mục tiêu trong tình huống khủng hoảng.

### 13.4. Kiểm thử phụ thuộc bên ngoài

Diễn tập cần bao gồm tình huống nhà cung cấp không thể hỗ trợ đúng hạn, mất kết nối, mất vùng hạ tầng hoặc subprocessor gặp sự cố. Kiểm tra khả năng chuyển sang phương án thay thế và quyền truy cập dữ liệu khi nhà cung cấp chính không khả dụng.

## 14. Đánh giá khả năng đạt ngưỡng và khoảng trống

Sau khi thiết lập ngưỡng, tổ chức cần đánh giá năng lực hiện tại để xác định liệu có thể duy trì hoạt động trong giới hạn đó không.

### 14.1. Năng lực công nghệ

- Dự phòng ứng dụng, dữ liệu và mạng.
- Khả năng chuyển đổi vùng hoặc nền tảng.
- Tần suất sao lưu và khả năng khôi phục.
- Dung lượng, hiệu năng và khả năng mở rộng.
- Giám sát và phát hiện lỗi.
- Khả năng vận hành độc lập khi một thành phần chung bị mất.

### 14.2. Năng lực con người và quy trình

- Nhân sự có kỹ năng và người thay thế.
- Quy trình vận hành thủ công.
- Quyền truy cập khẩn cấp và người phê duyệt.
- Tài liệu vận hành và thông tin liên hệ.
- Năng lực hỗ trợ ngoài giờ.
- Khả năng điều phối và truyền thông.

### 14.3. Năng lực nhà cung cấp

- Mức dịch vụ và năng lực hỗ trợ.
- Vị trí và phụ thuộc chuỗi cung ứng.
- Kết quả kiểm thử liên tục.
- Khả năng xuất dữ liệu và chuyển đổi.
- Tính minh bạch và tốc độ thông báo sự cố.

### 14.4. Phân tích khoảng trống

| Ngưỡng/mục tiêu | Năng lực hiện tại | Khoảng trống | Hành động |
|---|---|---|---|
| RTO của dịch vụ | Thời gian phục hồi kiểm thử | Thời gian phục hồi vượt mục tiêu | Tăng tự động hóa, dự phòng hoặc thay đổi kiến trúc |
| RPO dữ liệu | Tần suất sao lưu và đồng bộ | Mất dữ liệu tiềm tàng vượt giới hạn | Tăng tần suất, replication hoặc journal |
| MBCO | Quy trình thủ công hiện có | Chưa đủ nhân lực hoặc dữ liệu | Xây playbook, đào tạo và diễn tập |
| Khả năng thay thế nhà cung cấp | Phương án xuất dữ liệu | Chưa kiểm thử được chuyển đổi | Kiểm thử exit plan và bổ sung điều khoản |
| Backlog | Công suất xử lý sau phục hồi | Không thể xử lý trong thời hạn | Tăng công suất hoặc ưu tiên giao dịch |

### 14.5. Xử lý khi năng lực không đáp ứng

Tổ chức có thể giảm khoảng trống bằng đầu tư, thay đổi quy trình, đa dạng hóa nhà cung cấp, tăng năng lực nội bộ hoặc thiết kế lại dịch vụ. Nếu chưa thể đáp ứng, cần ghi nhận rủi ro, điều kiện vận hành, biện pháp bù đắp, thời hạn và người có thẩm quyền chấp nhận.

## 15. Kiểm thử ngưỡng chịu đựng

Một ngưỡng chỉ có ý nghĩa khi có thể kiểm tra. Kiểm thử cần chứng minh tổ chức duy trì được dịch vụ ở mức yêu cầu và phục hồi trước khi chạm giới hạn.

### 15.1. Các hình thức kiểm thử

- **Tabletop:** thảo luận kịch bản, vai trò, quyết định và ngưỡng chuyển cấp.
- **Functional exercise:** thực hiện quy trình thay thế, gọi nhân sự, phối hợp nhà cung cấp.
- **Failover test:** chuyển sang hệ thống hoặc vùng dự phòng.
- **Restore test:** khôi phục dữ liệu và xác minh tính toàn vẹn.
- **Workaround test:** vận hành quy trình thủ công trong thời gian xác định.
- **Supplier exercise:** kiểm tra khả năng phối hợp và hỗ trợ của nhà cung cấp.
- **End-to-end recovery test:** kiểm thử toàn bộ chuỗi dịch vụ, bao gồm phụ thuộc bên ngoài.
- **Stress/scenario test:** mô phỏng nhiều thành phần hoặc nguồn lực cùng bị ảnh hưởng.

### 15.2. Chỉ số trong kiểm thử

- Thời gian phát hiện và kích hoạt.
- Thời gian chuyển sang phương án thay thế.
- Thời gian phục hồi thực tế.
- Mức dữ liệu bị mất hoặc cần đối soát.
- Năng lực phục vụ đạt được trong chế độ suy giảm.
- Backlog tích lũy và thời gian xử lý.
- Tỷ lệ giao dịch lỗi hoặc sai lệch.
- Thời gian nhà cung cấp phản hồi.
- Số bước thủ công và lỗi do con người.
- Mức độ hoàn thành tiêu chí kết thúc.

### 15.3. Kiểm thử phải có tiêu chí thành công

Không nên ghi “diễn tập thành công” chỉ vì các nhóm đã tham gia. Tiêu chí cần đo được và đối chiếu với ngưỡng đã phê duyệt. Nếu RTO không đạt, RPO vượt giới hạn hoặc MBCO không duy trì được, cần ghi nhận là khoảng trống và lập kế hoạch xử lý.

### 15.4. An toàn khi kiểm thử

Kiểm thử chuyển đổi hoặc phục hồi có thể ảnh hưởng hệ thống sản xuất. Cần xác định phạm vi, cửa sổ, người phê duyệt, dữ liệu thử nghiệm, phương án quay lui và điều kiện dừng. Không tạo ra sự cố thật để chứng minh khả năng chống chịu nếu chưa có biện pháp kiểm soát phù hợp.

## 16. Quản trị thay đổi và rà soát ngưỡng

Ngưỡng chịu đựng không phải con số cố định vĩnh viễn. Nó cần được rà soát khi bối cảnh nghiệp vụ, công nghệ hoặc nghĩa vụ thay đổi.

Các sự kiện kích hoạt rà soát:

- Dịch vụ mới hoặc chức năng mới được đưa vào vận hành.
- Khối lượng giao dịch hoặc số khách hàng tăng đáng kể.
- Thay đổi kiến trúc, vùng hạ tầng hoặc nhà cung cấp.
- Hợp nhất hoặc chia tách hệ thống.
- Thay đổi dữ liệu, mục đích xử lý hoặc nghĩa vụ.
- Thay đổi giờ hoạt động hoặc mô hình cung cấp dịch vụ.
- Sự cố thực tế cho thấy tác động vượt giả định.
- Kiểm thử không đạt RTO, RPO hoặc MBCO.
- Thay đổi khẩu vị rủi ro hoặc chiến lược kinh doanh.
- Phát hiện phụ thuộc chung hoặc điểm lỗi đơn mới.

Mọi thay đổi ngưỡng cần có lý do, phân tích tác động, người phê duyệt, phiên bản và ngày hiệu lực. Không nên nới ngưỡng chỉ để phản ánh năng lực hiện tại kém hơn; thay đổi cần dựa trên tác động và quyết định quản trị có căn cứ.

## 17. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Ban lãnh đạo/ủy ban rủi ro | Phê duyệt khẩu vị và ngưỡng đối với dịch vụ trọng yếu; chấp nhận rủi ro vượt thẩm quyền đơn vị |
| Chủ sở hữu dịch vụ | Xác định tác động, MBCO, giới hạn và thứ tự ưu tiên |
| Chủ sở hữu quy trình | Cung cấp khối lượng, thời gian nghiệp vụ, khách hàng và phương án thủ công |
| Quản lý liên tục kinh doanh | Điều phối BIA, kế hoạch liên tục và diễn tập |
| CNTT/kiến trúc | Đánh giá phụ thuộc, khả năng phục hồi, RTO/RPO và năng lực kỹ thuật |
| An toàn thông tin | Đánh giá kịch bản an ninh, dữ liệu, kiểm soát và điều kiện phục hồi an toàn |
| Quản lý nhà cung cấp | Chuyển ngưỡng thành yêu cầu hợp đồng và theo dõi cam kết |
| Pháp chế/tuân thủ/quyền riêng tư | Xác định nghĩa vụ và giới hạn phải đáp ứng |
| Quản lý rủi ro | Chuẩn hóa phương pháp, tổng hợp khoảng trống và theo dõi rủi ro còn lại |
| Vận hành | Duy trì giám sát, thực hiện phương án và cung cấp bằng chứng kiểm thử |
| Kiểm toán nội bộ | Đánh giá độc lập cách thiết lập, phê duyệt và kiểm thử ngưỡng |

Ngưỡng có thể liên quan nhiều đơn vị. Cần có một chủ sở hữu dịch vụ đầu cuối chịu trách nhiệm tổng hợp; các nhóm thành phần chịu trách nhiệm về năng lực và phụ thuộc trong phạm vi của mình.

## 18. Hồ sơ và bằng chứng cần lưu

Để chứng minh ngưỡng chịu đựng được xác định và quản lý, tổ chức nên lưu:

- Danh mục dịch vụ và chủ sở hữu.
- BIA và đường cong tác động theo thời gian.
- Các ngưỡng thời gian, dữ liệu, năng lực, backlog và điều kiện an toàn.
- MTPD/MAO, RTO, RPO và MBCO đã phê duyệt.
- Căn cứ pháp lý, hợp đồng và kỳ vọng khách hàng.
- Bản đồ phụ thuộc, nhà cung cấp và miền lỗi.
- Đánh giá năng lực hiện tại và phân tích khoảng trống.
- Kế hoạch liên tục, DR, vận hành suy giảm và exit plan.
- SLA và bằng chứng nhà cung cấp đáp ứng yêu cầu.
- Kịch bản, kế hoạch và kết quả kiểm thử.
- Quyết định chấp nhận rủi ro và biện pháp bù đắp.
- Chỉ số vận hành, cảnh báo và lịch sử vượt ngưỡng.
- Lịch sử rà soát, thay đổi và phê duyệt.
- Kế hoạch hành động, chủ sở hữu và bằng chứng đóng.

Hồ sơ cần ghi rõ nguồn dữ liệu, thời điểm, giả định, người xác nhận và phiên bản. Các con số cần có định nghĩa để người khác có thể tính lại hoặc kiểm chứng.

## 19. Chỉ số theo dõi ngưỡng chịu đựng

Chỉ số giúp phát hiện xu hướng tiến gần ngưỡng và đánh giá khả năng phục hồi thực tế.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian gián đoạn thực tế | So sánh với MTPD và RTO | Đo từ thời điểm dịch vụ không còn đáp ứng chức năng thiết yếu |
| Tỷ lệ đạt RTO | Mức độ phục hồi đúng mục tiêu | Phân tích theo dịch vụ và loại kịch bản |
| Tỷ lệ đạt RPO | Mức dữ liệu mất trong giới hạn | Cần xác minh dữ liệu có thể khôi phục và đối soát |
| Mức MBCO đạt được | Khả năng duy trì chức năng tối thiểu | Đo năng lực thực tế, không chỉ trạng thái hệ thống |
| Thời gian xử lý backlog | Khả năng trở lại hoạt động bình thường | Theo dõi sau khi dịch vụ trực tuyến |
| Số lần chạm hoặc vượt ngưỡng | Tần suất rủi ro vượt giới hạn | Phân tích nguyên nhân và tác động tích lũy |
| Tỷ lệ phụ thuộc trọng yếu có phương án đã kiểm thử | Mức sẵn sàng của chuỗi dịch vụ | Bao gồm nhà cung cấp và miền lỗi chung |
| Thời gian kích hoạt phương án liên tục | Tốc độ chuyển sang chế độ duy trì | Đo từ lúc đạt tiêu chí kích hoạt |
| Tỷ lệ kiểm thử đạt tiêu chí | Hiệu lực kế hoạch và năng lực | Không chỉ tính số cuộc diễn tập |
| Số hành động khắc phục quá hạn | Khoảng trống còn tồn tại | Liên kết với chủ sở hữu và mức rủi ro |

Mỗi chỉ số cần định nghĩa, nguồn dữ liệu, kỳ đo, người chịu trách nhiệm và ngưỡng cảnh báo. Không nên dùng tỷ lệ đạt RTO làm chỉ số duy nhất vì dịch vụ có thể phục hồi đúng thời gian nhưng không đạt MBCO hoặc vượt RPO.

## 20. Những sai lầm thường gặp

- **Chỉ đặt một ngưỡng thời gian:** bỏ qua dữ liệu, năng lực, khách hàng và điều kiện an toàn.
- **Đồng nhất RTO với MTPD:** không tạo khoảng đệm để xác minh và ổn định sau phục hồi.
- **Đặt RPO theo năng lực sao lưu sẵn có:** không dựa trên tác động nếu mất dữ liệu.
- **MBCO quá mơ hồ:** không xác định chức năng, năng lực và nhóm khách hàng tối thiểu.
- **Chỉ đánh giá hệ thống:** bỏ qua dịch vụ đầu cuối và phụ thuộc nghiệp vụ.
- **Bỏ qua nhà cung cấp:** mục tiêu nội bộ không tính thời gian hỗ trợ hoặc phục hồi của bên ngoài.
- **Giả định dự phòng độc lập:** thành phần chính và dự phòng cùng phụ thuộc một miền lỗi.
- **Dùng SLA thay cho ngưỡng nội bộ:** cam kết nhà cung cấp không phản ánh đầy đủ tác động của tổ chức.
- **Không kiểm thử:** mục tiêu chỉ tồn tại trên tài liệu và chưa được chứng minh.
- **Không tính backlog:** hệ thống trực tuyến nhưng hoạt động vẫn không trở lại bình thường.
- **Nới ngưỡng để hợp thức hóa năng lực yếu:** làm giảm tính bảo vệ của quyết định quản trị.
- **Không xác định chủ sở hữu:** không ai chịu trách nhiệm khi ngưỡng bị chạm.
- **Không có điểm chuyển cấp:** tổ chức chỉ hành động sau khi đã vượt giới hạn.
- **Không rà soát khi bối cảnh đổi:** mục tiêu cũ không còn phù hợp với dịch vụ hiện tại.
- **Chỉ kiểm thử một thành phần:** không chứng minh được khả năng phục hồi dịch vụ đầu cuối.

## 21. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức cung cấp dịch vụ tiếp nhận và xử lý yêu cầu hỗ trợ khách hàng. Hệ thống chính chạy trên nền tảng đám mây; dịch vụ xác thực và gửi thông báo do các nhà cung cấp khác cung cấp. Khi nền tảng chính gặp sự cố, nhân viên có thể tiếp nhận yêu cầu qua điện thoại và ghi vào biểu mẫu ngoại tuyến. Tuy nhiên, dữ liệu ngoại tuyến chưa có mã tham chiếu thống nhất, nhân sự trực ngoài giờ hạn chế và chưa từng diễn tập nhập lại dữ liệu sau khi hệ thống phục hồi. BIA hiện tại chỉ ghi RTO 8 giờ, chưa xác định MTPD, RPO hoặc MBCO.

Hãy thực hiện các yêu cầu sau:

1. Xác định các chiều gián đoạn cần thiết lập ngưỡng ngoài thời gian.
2. Đề xuất cách phân tích tác động theo thời gian để xác định MTPD.
3. Phân biệt RTO, RPO và MBCO trong tình huống này; nêu thông tin cần thu thập trước khi đặt con số.
4. Phân tích các phụ thuộc nhà cung cấp và điểm lỗi chung có thể ảnh hưởng dịch vụ đầu cuối.
5. Thiết kế quy trình vận hành suy giảm qua điện thoại và biểu mẫu ngoại tuyến, gồm kiểm soát dữ liệu và đối soát.
6. Xác định các cảnh báo và điểm chuyển cấp trước khi chạm ngưỡng.
7. Đề xuất kịch bản kiểm thử để chứng minh khả năng duy trì và phục hồi trong giới hạn.
8. Liệt kê bằng chứng cần lưu và người chịu trách nhiệm phê duyệt ngưỡng.

Một phương án phù hợp cần nhận diện thời gian, năng lực tiếp nhận, backlog, dữ liệu, khả năng xác thực khách hàng, thông báo và thời gian xử lý tồn đọng. RTO 8 giờ chưa đủ để kết luận khả năng chống chịu vì chưa biết MTPD, RPO và MBCO. Quy trình ngoại tuyến cần mã tham chiếu duy nhất, giới hạn quyền truy cập, biểu mẫu được kiểm soát, người kiểm tra và cách nhập/đối soát sau phục hồi. Kiểm thử phải bao gồm việc mất nền tảng chính, không có dịch vụ xác thực hoặc thông báo, nhân lực ngoài giờ và khôi phục dữ liệu đầu cuối. Chủ sở hữu dịch vụ cần phối hợp với công nghệ, liên tục kinh doanh, an toàn thông tin và các bên liên quan để đề xuất; cấp có thẩm quyền phê duyệt ngưỡng và rủi ro còn lại.

## Kết luận

Tolerance for disruption xác định giới hạn gián đoạn mà tổ chức có thể chấp nhận đối với dịch vụ và hoạt động, xét theo thời gian, dữ liệu, năng lực, khách hàng, backlog và các điều kiện bắt buộc. Ngưỡng cần được thiết lập từ BIA, khẩu vị rủi ro, nghĩa vụ và khả năng thực tế; sau đó chuyển thành MTPD, RTO, RPO, MBCO, cảnh báo và phương án duy trì. Việc đánh giá phải bao gồm dịch vụ đầu cuối, phụ thuộc nhà cung cấp và nguyên nhân sự cố chung. Chỉ khi các mục tiêu được kiểm thử, đo lường, phê duyệt và rà soát khi bối cảnh thay đổi, tổ chức mới có thể chứng minh khả năng duy trì hoạt động trong giới hạn đã cam kết.
