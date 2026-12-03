# Risk exposure: mức độ phơi nhiễm rủi ro

Trong quản trị rủi ro an toàn thông tin, câu hỏi “risk là gì?” giúp tổ chức nhận diện một sự kiện không chắc chắn có thể ảnh hưởng đến mục tiêu. **Risk exposure** đi thêm một bước: tổ chức đang phải đối mặt với rủi ro đó ở mức độ nào, trong bối cảnh và khoảng thời gian nào? Khái niệm này hỗ trợ so sánh các tình huống, xác định việc nào cần ưu tiên và đánh giá biện pháp kiểm soát có làm giảm rủi ro hay không.

Risk exposure có thể hiểu là **mức độ rủi ro mà tổ chức đang gánh chịu hoặc có khả năng phải gánh chịu từ một kịch bản rủi ro cụ thể**. Mức độ này phụ thuộc vào khả năng kịch bản xảy ra, hậu quả nếu xảy ra, các biện pháp kiểm soát đang vận hành, điều kiện khiến tài sản dễ bị tác động và những yếu tố bất định liên quan. Exposure là kết quả của một hoạt động ước lượng có căn cứ; nó không phải một thuộc tính có thể đo trực tiếp và cũng không phải một con số luôn chính xác tuyệt đối.

## 1. Risk exposure gắn với một kịch bản cụ thể

Không thể đánh giá exposure có ý nghĩa nếu chỉ ghi “hệ thống có nguy cơ bị tấn công” hoặc “dữ liệu quan trọng”. Một đánh giá hữu ích cần mô tả được nguyên nhân, sự kiện và hậu quả. Có thể dùng cấu trúc sau:

> Do **[mối đe dọa hoặc nguyên nhân]** khai thác **[điểm yếu hoặc điều kiện phơi nhiễm]**, **[sự kiện rủi ro]** có thể xảy ra với **[tài sản hoặc quy trình]**, dẫn đến **[tác động đến mục tiêu]** trong **[khoảng thời gian đánh giá]**.

Ví dụ: “Do kho lưu trữ đám mây cấu hình quyền đọc công khai, người không có thẩm quyền có thể truy cập hồ sơ khách hàng, làm lộ dữ liệu cá nhân và gây gián đoạn hoạt động xử lý yêu cầu của khách hàng trong 12 tháng tới.” Kịch bản này cho biết tài sản nào bị ảnh hưởng, sự kiện nào có thể xảy ra và hậu quả cần đánh giá.

Một tài sản có thể gắn với nhiều kịch bản khác nhau. Máy chủ ứng dụng có thể đối mặt với nguy cơ rò rỉ dữ liệu, gián đoạn dịch vụ hoặc bị chiếm quyền để tấn công hệ thống khác. Mỗi kịch bản có nguyên nhân, khả năng xảy ra và hậu quả riêng, vì vậy cần đánh giá exposure riêng trước khi xem xét tổng thể.

## 2. Các thành phần quyết định mức độ phơi nhiễm

### Khả năng xảy ra (likelihood)

Likelihood mô tả mức độ có khả năng kịch bản xảy ra trong một khoảng thời gian xác định. Tùy dữ liệu sẵn có, tổ chức có thể biểu diễn bằng xác suất, tần suất hoặc thang định tính như hiếm, ít khả năng, có thể, nhiều khả năng và gần như chắc chắn.

Khi ước lượng likelihood, cần xem xét các yếu tố như:

- Mức độ phổ biến và năng lực của tác nhân đe dọa; động cơ và cơ hội của họ.
- Mức độ dễ khai thác của điểm yếu, khả năng tiếp cận tài sản và mức độ phơi lộ trên mạng.
- Lịch sử sự cố, cảnh báo, kết quả kiểm thử và dữ liệu tình báo mối đe dọa có liên quan.
- Hiệu lực thực tế của kiểm soát phòng ngừa, phát hiện và ứng phó.
- Thay đổi sắp diễn ra, chẳng hạn mở dịch vụ ra Internet, triển khai tính năng mới hoặc thay đổi nhà cung cấp.

Không nên suy ra likelihood chỉ từ mức độ nghiêm trọng của một lỗ hổng. Một lỗ hổng có điểm kỹ thuật cao vẫn cần được đặt trong bối cảnh tài sản có thể bị tiếp cận hay không, có đường khai thác khả thi hay không và kiểm soát hiện tại có ngăn chặn được kịch bản hay không.

### Mức độ tác động (impact)

Impact mô tả hậu quả đối với tổ chức nếu kịch bản xảy ra. Trong an toàn thông tin, tác động thường được xem xét trên nhiều chiều:

| Chiều tác động | Câu hỏi đánh giá |
|---|---|
| Bí mật (confidentiality) | Dữ liệu nào có thể bị xem, sao chép hoặc tiết lộ trái phép? |
| Toàn vẹn (integrity) | Dữ liệu, cấu hình hoặc giao dịch nào có thể bị sửa đổi sai lệch? |
| Sẵn sàng (availability) | Dịch vụ hoặc quy trình nào có thể ngừng hoạt động, và trong bao lâu? |
| Pháp lý và tuân thủ | Tổ chức có thể vi phạm nghĩa vụ hợp đồng, quy định hoặc yêu cầu thông báo nào? |
| Tài chính và vận hành | Có thể phát sinh tổn thất, chi phí khôi phục, xử lý sự cố hoặc gián đoạn nào? |
| Khách hàng và uy tín | Niềm tin, quan hệ khách hàng hoặc khả năng cung cấp dịch vụ có thể bị ảnh hưởng ra sao? |

Mức tác động nên được đánh giá theo hậu quả đối với mục tiêu của tổ chức, không chỉ theo số lượng bản ghi hay mức độ kỹ thuật của hệ thống. Một sự cố ảnh hưởng đến ít dữ liệu nhưng làm gián đoạn quy trình thiết yếu vẫn có thể có tác động rất cao.

### Kiểm soát và điều kiện phơi nhiễm

Kiểm soát hiện có có thể làm giảm likelihood, giảm impact hoặc rút ngắn thời gian tổ chức phải chịu hậu quả. Ví dụ, xác thực đa yếu tố có thể giảm khả năng tài khoản bị chiếm đoạt; sao lưu đã kiểm thử có thể giảm tác động của mã độc tống tiền; mã hóa có thể hạn chế hậu quả khi dữ liệu bị lấy cắp nếu khóa được bảo vệ đúng cách.

Khi đánh giá, cần kiểm tra cả thiết kế lẫn vận hành của kiểm soát. Một chính sách yêu cầu bật xác thực đa yếu tố không chứng minh rằng mọi tài khoản đều đã bật. Một bản sao lưu được tạo tự động không chứng minh rằng dữ liệu có thể khôi phục trong thời gian yêu cầu. Chỉ ghi nhận mức giảm exposure khi có bằng chứng phù hợp về phạm vi áp dụng, cấu hình, hoạt động và hiệu quả.

Các điều kiện phơi nhiễm cũng cần được ghi nhận rõ: dịch vụ có truy cập từ Internet hay không, dữ liệu có được chia sẻ với bên thứ ba không, tài khoản đặc quyền có được sử dụng thường xuyên không, hệ thống có phụ thuộc vào một nhà cung cấp duy nhất không. Đây là những yếu tố làm thay đổi khả năng hoặc hậu quả của kịch bản.

## 3. Ước lượng exposure bằng phương pháp định tính

Khi dữ liệu xác suất và tổn thất chưa đủ tin cậy, tổ chức có thể dùng thang điểm định tính. Một cách phổ biến là chấm likelihood và impact theo thang từ 1 đến 5, sau đó nhân hai điểm:

\[
\text{Risk score} = \text{Likelihood} \times \text{Impact}
\]

Ví dụ về thang likelihood:

| Điểm | Mức | Diễn giải minh họa |
|---:|---|---|
| 1 | Hiếm | Chỉ có thể xảy ra trong điều kiện đặc biệt; chưa có dấu hiệu đáng kể. |
| 2 | Ít khả năng | Có thể xảy ra nhưng cần nhiều điều kiện thuận lợi. |
| 3 | Có thể | Có con đường xảy ra hợp lý hoặc đã có dấu hiệu tương tự. |
| 4 | Nhiều khả năng | Điều kiện xảy ra khá thuận lợi hoặc đã xuất hiện nhiều lần. |
| 5 | Gần như chắc chắn | Đang diễn ra, lặp lại thường xuyên hoặc rất dễ xảy ra trong kỳ đánh giá. |

Ví dụ về thang impact:

| Điểm | Mức | Diễn giải minh họa |
|---:|---|---|
| 1 | Không đáng kể | Ảnh hưởng nhỏ, xử lý bằng hoạt động thường ngày. |
| 2 | Thấp | Gián đoạn hoặc tổn thất giới hạn trong một nhóm nhỏ. |
| 3 | Trung bình | Ảnh hưởng rõ đến một quy trình hoặc một nhóm khách hàng; cần phối hợp xử lý. |
| 4 | Cao | Ảnh hưởng đáng kể đến dịch vụ, nghĩa vụ hoặc nhiều đơn vị. |
| 5 | Rất cao | Đe dọa mục tiêu thiết yếu, gây tổn thất lớn hoặc hậu quả pháp lý nghiêm trọng. |

Nếu likelihood được chấm 3 và impact được chấm 5, risk score là 15. Tổ chức có thể ánh xạ điểm sang các mức thấp, trung bình, cao và nghiêm trọng theo ma trận đã phê duyệt. Ví dụ minh họa: 1–4 là thấp, 5–9 là trung bình, 10–16 là cao và 17–25 là nghiêm trọng. Các ngưỡng này không phải chuẩn áp dụng cho mọi tổ chức; phương pháp, mô tả từng mức và ngưỡng phân loại phải được thống nhất trong chính sách quản trị rủi ro.

Điểm nhân giúp sắp xếp và trao đổi nhất quán, nhưng có giới hạn. Hai kịch bản có thể cùng điểm 10 dù một kịch bản có likelihood 2 và impact 5, còn kịch bản kia có likelihood 5 và impact 2. Cách xử lý hai tình huống có thể khác nhau. Vì vậy, cần giữ lại điểm thành phần, mô tả kịch bản và lý do chấm điểm. Tổ chức cũng có thể đặt quy tắc ưu tiên riêng, chẳng hạn mọi kịch bản có impact mức 5 đều phải được cấp có thẩm quyền xem xét dù tổng điểm chưa vượt ngưỡng cao.

## 4. Ước lượng exposure bằng phương pháp định lượng

Khi có dữ liệu đủ tốt, tổ chức có thể ước lượng exposure bằng xác suất và giá trị tổn thất. Với một kịch bản trong một kỳ đánh giá:

\[
\text{Expected loss} = P(\text{event trong kỳ}) \times \text{Impact tài chính nếu xảy ra}
\]

Giả sử tổ chức ước lượng xác suất xảy ra sự cố trong một năm là 20%, và tổn thất tài chính nếu sự cố xảy ra là 2 tỷ đồng. Tổn thất kỳ vọng trong năm là:

\[
0{,}20 \times 2.000.000.000 = 400.000.000\text{ đồng}
\]

Con số 400 triệu đồng là giá trị kỳ vọng theo các giả định đã chọn. Nó không có nghĩa tổ chức chắc chắn mất 400 triệu đồng, cũng không phải mức tổn thất tối đa. Trong thực tế, tổn thất có thể bằng không nếu sự kiện không xảy ra hoặc lên đến 2 tỷ đồng hay cao hơn nếu sự kiện xảy ra và có hậu quả lớn hơn dự kiến.

Trong phân tích tổn thất thường niên, có thể dùng công thức:

\[
\text{ALE} = \text{ARO} \times \text{SLE}
\]

Trong đó:

- **ALE (Annualized Loss Expectancy)** là tổn thất kỳ vọng hằng năm.
- **ARO (Annualized Rate of Occurrence)** là số lần xảy ra ước tính trong một năm.
- **SLE (Single Loss Expectancy)** là tổn thất ước tính cho một lần xảy ra.

Ví dụ, nếu một sự cố dự kiến xảy ra trung bình 0,2 lần mỗi năm và tổn thất mỗi lần là 2 tỷ đồng, ALE là 400 triệu đồng mỗi năm. Cần bảo đảm cách ước lượng ARO phù hợp với dữ liệu và kỳ quan sát; không nên dùng số lần sự cố trong quá khứ một cách máy móc khi môi trường đã thay đổi.

Phân tích định lượng hữu ích khi so sánh chi phí kiểm soát với tổn thất có thể tránh được, lập ngân sách hoặc giải thích tác động tài chính. Tuy nhiên, dữ liệu an toàn thông tin thường thiếu, các sự cố hiếm có thể gây hậu quả rất lớn, và tác động như uy tín hoặc niềm tin khách hàng khó quy đổi thành tiền. Khi có khả năng xảy ra tổn thất cực lớn, cần xem thêm kịch bản xấu, khoảng ước lượng và mức độ bất định thay vì chỉ dựa vào giá trị trung bình.

## 5. Phân biệt inherent, current và residual exposure

Các mức exposure cần được gắn với trạng thái kiểm soát để người đọc hiểu con số đang mô tả điều gì.

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Inherent exposure | Mức phơi nhiễm ước lượng trước khi tính đến các kiểm soát đang áp dụng. | Nếu chưa có các kiểm soát liên quan, kịch bản có thể gây rủi ro ở mức nào? |
| Current hoặc residual exposure | Mức phơi nhiễm còn lại sau khi xem xét các kiểm soát hiện có và hiệu quả thực tế của chúng. | Với những gì đang vận hành hôm nay, tổ chức còn phải đối mặt với mức rủi ro nào? |
| Target residual exposure | Mức phơi nhiễm còn lại mà tổ chức dự kiến đạt được sau khi hoàn thành biện pháp xử lý đã chọn. | Sau khi thực hiện kế hoạch, rủi ro dự kiến còn ở mức nào? |

Inherent exposure giúp nhìn thấy quy mô rủi ro nền của kịch bản. Current exposure phản ánh tình trạng hiện tại và thường là căn cứ quan trọng để quyết định có cần xử lý ngay hay không. Target residual exposure là mục tiêu dự kiến, không được ghi nhận như kết quả đã đạt trước khi biện pháp được triển khai và kiểm chứng.

Không nên mặc định mọi kiểm soát đều làm giảm đồng thời likelihood và impact. Một biện pháp phát hiện sớm có thể giảm thời gian tồn tại của sự cố và hạn chế impact, nhưng không ngăn sự kiện bắt đầu. Một biện pháp phân quyền có thể giảm likelihood truy cập trái phép nhưng không thay đổi mức độ nhạy cảm vốn có của dữ liệu. Khi cập nhật điểm, cần nêu rõ kiểm soát tác động đến thành phần nào và bằng chứng nào hỗ trợ mức giảm đó.

## 6. Ví dụ: đánh giá exposure của kho dữ liệu khách hàng trên đám mây

Một doanh nghiệp lưu hồ sơ khách hàng trong kho lưu trữ đám mây. Một cấu hình sai có thể cho phép đọc dữ liệu từ Internet. Kịch bản được mô tả như sau:

> Do quyền truy cập công khai được cấu hình nhầm, người ngoài có thể đọc hồ sơ khách hàng trong kho lưu trữ, dẫn đến lộ dữ liệu cá nhân, chi phí ứng phó sự cố và ảnh hưởng đến niềm tin khách hàng trong 12 tháng tới.

Nhóm đánh giá xác định dữ liệu có độ nhạy cảm cao và hậu quả có thể ảnh hưởng đến nghĩa vụ pháp lý cũng như hoạt động chăm sóc khách hàng. Nhóm dùng thang 1–5 và ghi nhận các giả định sau:

| Thành phần | Đánh giá | Căn cứ minh họa |
|---|---|---|
| Likelihood hiện tại | 3 – Có thể | Kho lưu trữ có thể truy cập từ Internet nếu cấu hình sai; chưa có rào chắn ngăn công khai ở cấp tổ chức. |
| Impact | 5 – Rất cao | Dữ liệu cá nhân nhạy cảm có thể bị truy cập; việc thông báo, điều tra và khắc phục có thể tốn kém. |
| Current risk score | 15 – Cao | 3 × 5; theo ngưỡng minh họa, cần có kế hoạch xử lý và theo dõi. |

Doanh nghiệp đề xuất các biện pháp: áp dụng chính sách chặn truy cập công khai ở cấp tổ chức, kiểm tra cấu hình liên tục, cảnh báo khi quyền truy cập thay đổi, giới hạn dữ liệu được lưu và kiểm thử quy trình ứng phó. Sau khi triển khai, nhóm phải kiểm tra phạm vi áp dụng và kết quả vận hành. Nếu bằng chứng cho thấy likelihood giảm từ 3 xuống 1, còn impact vẫn ở mức 5, exposure mục tiêu là 1 × 5 = 5.

Điểm mục tiêu giảm từ 15 xuống 5 chủ yếu vì khả năng xảy ra được giảm. Mức impact vẫn cao vì nếu một kho dữ liệu nhạy cảm khác bị lộ, hậu quả có thể vẫn nghiêm trọng. Do đó, doanh nghiệp cần kiểm tra ngưỡng chấp nhận của mình và có thể tiếp tục yêu cầu biện pháp giảm thiểu, giám sát hoặc phê duyệt chấp nhận rủi ro ở cấp phù hợp. Chỉ sau khi biện pháp đã hoạt động và được kiểm chứng, tổ chức mới cập nhật current residual exposure theo kết quả thực tế.

Ví dụ cũng cho thấy mã hóa dữ liệu không tự động giải quyết mọi trường hợp truy cập công khai. Nếu ứng dụng hoặc người dùng có quyền giải mã dữ liệu, kẻ tấn công có thể vẫn đọc được nội dung sau khi truy cập thành công. Kiểm soát cần được chọn theo đúng đường đi của kịch bản rủi ro.

## 7. Dùng exposure để ra quyết định theo khẩu vị rủi ro

**Risk appetite** là mức và loại rủi ro mà tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. **Risk tolerance** cụ thể hóa giới hạn chấp nhận trong một phạm vi hoặc chỉ tiêu. **Risk exposure** là mức phơi nhiễm được ước lượng cho một kịch bản tại một thời điểm. Ba khái niệm liên quan nhưng không thay thế cho nhau: appetite và tolerance tạo tiêu chí ra quyết định; exposure cung cấp thông tin để so sánh với tiêu chí đó.

Ví dụ, tổ chức có thể chấp nhận một mức gián đoạn ngắn của hệ thống nội bộ nhưng không chấp nhận nguy cơ tiết lộ dữ liệu khách hàng vượt ngưỡng đã phê duyệt. Vì vậy, hai kịch bản có cùng risk score vẫn có thể cần quyết định khác nhau do loại tác động, nghĩa vụ pháp lý hoặc ưu tiên chiến lược khác nhau.

Khi current exposure vượt appetite hoặc tolerance, risk owner cần đề xuất cách ứng phó và thời hạn thực hiện. Các lựa chọn thường gồm:

- **Tránh (avoid):** dừng hoặc thay đổi hoạt động tạo ra rủi ro, chẳng hạn ngừng một tích hợp không còn cần thiết.
- **Giảm (reduce/mitigate):** bổ sung hoặc cải thiện kiểm soát để giảm likelihood, impact hoặc cả hai.
- **Chia sẻ hoặc chuyển giao (share/transfer):** phân bổ một phần hậu quả qua hợp đồng, dịch vụ hoặc bảo hiểm phù hợp. Trách nhiệm quản trị và giám sát của tổ chức vẫn còn.
- **Chấp nhận (accept):** giữ lại exposure sau khi đánh giá và được người có thẩm quyền phê duyệt theo chính sách.

Quyết định chấp nhận cần ghi rõ kịch bản, mức exposure còn lại, lý do, người phê duyệt, thời hạn hiệu lực, điều kiện xem xét lại và biện pháp giám sát. Việc chấp nhận không nên trở thành trạng thái vô thời hạn; exposure có thể thay đổi khi hệ thống, mối đe dọa, nhà cung cấp hoặc mục tiêu kinh doanh thay đổi.

## 8. Theo dõi thay đổi của exposure

Exposure cần được xem xét lại theo chu kỳ và khi xuất hiện thay đổi đáng kể. Những tín hiệu có thể kích hoạt đánh giá lại gồm:

- Có lỗ hổng nghiêm trọng mới, khai thác đang diễn ra hoặc cảnh báo đáng tin cậy liên quan đến hệ thống.
- Tài sản được đưa lên Internet, thay đổi quyền truy cập, mở rộng dữ liệu thu thập hoặc kết nối với hệ thống mới.
- Kiểm soát bị vô hiệu hóa, hết hạn, lỗi cấu hình hoặc không đạt kết quả kiểm thử.
- Xảy ra sự cố, suýt xảy ra sự cố hoặc phát hiện hành vi bất thường.
- Thay đổi nhà cung cấp, hợp đồng, yêu cầu pháp lý, quy trình nghiệp vụ hoặc mức độ quan trọng của dịch vụ.

Tổ chức có thể dùng **chỉ số rủi ro chính (KRI)** để theo dõi các yếu tố làm exposure tăng hoặc giảm. Ví dụ: tỷ lệ kho lưu trữ có quyền truy cập công khai, số lỗ hổng nghiêm trọng quá hạn xử lý, tỷ lệ tài khoản đặc quyền bật xác thực đa yếu tố, thời gian trung bình để vá lỗ hổng hoặc số lần cảnh báo truy cập bất thường. KRI là tín hiệu hỗ trợ đánh giá; một chỉ số riêng lẻ không thể đại diện đầy đủ cho exposure của kịch bản.

Khi chỉ số vượt ngưỡng cảnh báo, người phụ trách cần kiểm tra xem giả định likelihood, impact hoặc hiệu lực kiểm soát có còn đúng hay không. Kết quả cập nhật nên được lưu trong hồ sơ rủi ro để có thể truy vết lý do thay đổi điểm, người đánh giá, thời điểm và bằng chứng sử dụng.

## 9. Hồ sơ đánh giá exposure cần có gì?

Một mục trong risk register hoặc hồ sơ đánh giá nên có tối thiểu các thông tin sau:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã và tên rủi ro | Định danh duy nhất và mô tả ngắn kịch bản. |
| Tài sản, quy trình và chủ sở hữu | Đối tượng chịu ảnh hưởng, đơn vị phụ thuộc và risk owner. |
| Nguyên nhân, sự kiện, hậu quả | Chuỗi diễn biến có thể dẫn đến ảnh hưởng mục tiêu. |
| Kỳ đánh giá và phạm vi | Khoảng thời gian, hệ thống, địa điểm hoặc đơn vị được xem xét. |
| Kiểm soát hiện có | Kiểm soát liên quan, phạm vi áp dụng và bằng chứng hiệu quả. |
| Likelihood và impact | Điểm hoặc khoảng ước lượng, kèm lý do và giả định. |
| Exposure hiện tại | Điểm, mức phân loại hoặc giá trị tổn thất kỳ vọng theo phương pháp đã chọn. |
| Khẩu vị và quyết định | Mức chấp nhận, phương án ứng phó, người phê duyệt và thời hạn. |
| Exposure mục tiêu và theo dõi | Mức dự kiến sau xử lý, KRI, ngưỡng cảnh báo và ngày đánh giá lại. |

Hồ sơ cần cho biết dữ liệu nào đã được xác minh và phần nào là ước lượng của chuyên gia. Nếu thông tin chưa đầy đủ, hãy ghi rõ mức độ tin cậy, giả định và kế hoạch thu thập thêm bằng chứng. Cách ghi này giúp người ra quyết định hiểu giới hạn của con số và biết khi nào cần đánh giá lại.

## 10. Những sai lầm thường gặp

**Chấm điểm mà không mô tả kịch bản.** Khi không nêu rõ sự kiện và hậu quả, điểm likelihood và impact trở nên chủ quan, khó so sánh và khó giao trách nhiệm.

**Đồng nhất exposure với điểm yếu kỹ thuật.** Lỗ hổng là một điều kiện có thể góp phần tạo ra kịch bản. Exposure còn phụ thuộc khả năng tiếp cận, tác nhân, kiểm soát, tài sản và hậu quả.

**Coi kiểm soát tồn tại trên giấy là kiểm soát hiệu quả.** Cần bằng chứng về cấu hình, phạm vi, vận hành và kiểm thử trước khi ghi nhận mức giảm rủi ro.

**Chỉ nhìn vào một con số tổng.** Điểm tổng có thể che khuất khác biệt giữa likelihood và impact. Luôn giữ lại thành phần, giải thích và các quy tắc ưu tiên đặc biệt.

**So sánh điểm từ các phương pháp khác nhau.** Điểm 12 trong hai ma trận không nhất thiết có cùng ý nghĩa nếu thang đo, kỳ đánh giá hoặc ngưỡng phân loại khác nhau.

**Không cập nhật sau thay đổi.** Một đánh giá cũ có thể không còn phản ánh môi trường hiện tại khi tài sản, mối đe dọa, nhà cung cấp hoặc kiểm soát đã thay đổi.

## 11. Quy trình thực hành

Khi đánh giá một risk exposure, có thể thực hiện theo trình tự sau:

1. Xác định mục tiêu, tài sản, phạm vi và kỳ đánh giá.
2. Viết kịch bản theo chuỗi nguyên nhân – sự kiện – hậu quả.
3. Thu thập thông tin về mối đe dọa, điểm yếu, điều kiện phơi nhiễm và kiểm soát hiện có.
4. Ước lượng likelihood và impact, nêu căn cứ, giả định và độ tin cậy.
5. Dùng phương pháp định tính hoặc định lượng đã được tổ chức thống nhất để xác định exposure.
6. So sánh exposure với appetite và tolerance; xác định người cần quyết định.
7. Chọn phương án ứng phó, đặt chủ sở hữu, thời hạn và exposure mục tiêu.
8. Theo dõi KRI, kiểm chứng kiểm soát và đánh giá lại khi đến kỳ hoặc có thay đổi.

Trước khi kết thúc một lần đánh giá, người thực hiện nên tự kiểm tra: kịch bản đã đủ cụ thể chưa; likelihood và impact có căn cứ không; kiểm soát đã được kiểm chứng chưa; điểm số có thể giải thích được không; người có thẩm quyền đã quyết định chưa; và thời điểm xem xét lại đã được xác định chưa. Những câu hỏi này giúp exposure trở thành cơ sở hành động và bằng chứng quản trị, thay vì chỉ là một con số trong bảng tính.
