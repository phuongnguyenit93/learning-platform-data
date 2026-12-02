# Mục tiêu chất lượng dịch vụ và đánh đổi giữa độ tin cậy với chi phí

Một hệ thống có thể chạy đúng thuật toán nhưng vẫn không phục vụ người dùng đúng lúc: đăng nhập thất bại khi máy chủ quá tải, trang tiến độ học tập phản hồi chậm, hoặc dữ liệu vừa lưu không xuất hiện sau sự cố. Xây dựng phần mềm đáng tin cậy vì thế cần nhiều hơn việc “làm cho chương trình ít lỗi”: phải **định nghĩa mức chất lượng người dùng thực sự cần, đo lường mức đó và chọn cách đầu tư phù hợp với chi phí, rủi ro**.

Trong khoa học máy tính, bài toán này kết nối độ phức tạp thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng, cơ sở dữ liệu và hệ phân tán. Thuật toán có thể làm tăng thời gian xử lý khi dữ liệu lớn; tiến trình có thể phải chờ CPU hoặc I/O; mạng có thể mất kết nối; cơ sở dữ liệu có thể chịu tranh chấp khóa; và các thành phần phụ thuộc khiến một lỗi cục bộ lan thành gián đoạn diện rộng. Quyết định tăng số máy, thêm cache hay triển khai dự phòng cần dựa trên **mục tiêu chất lượng dịch vụ** và tác động thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **độ tin cậy**, **tính sẵn sàng**, **tính bền vững dữ liệu**, **tính đúng đắn** và **hiệu năng**.
2. Giải thích vai trò của **SLI (Service Level Indicator)**, **SLO (Service Level Objective)** và **SLA (Service Level Agreement)**.
3. Viết một SLI có tử số, mẫu số, ranh giới đo, điều kiện hợp lệ và thời gian quan sát rõ ràng.
4. Tính tỷ lệ đạt mục tiêu, **error budget** và tốc độ tiêu thụ ngân sách lỗi (**burn rate**) với các giả định phù hợp.
5. Phân tích tác động của phụ thuộc, dự phòng, sao lưu, phục hồi và hàng đợi đến mức độ tin cậy.
6. Đánh giá đánh đổi giữa **chi phí hạ tầng, công vận hành, hiệu năng, độ phức tạp và rủi ro sự cố**.
7. Lập kế hoạch cải thiện chất lượng dịch vụ dựa trên trải nghiệm người dùng và bằng chứng đo lường.

## 2. Hiểu đúng “độ tin cậy” và “chất lượng dịch vụ”

**Độ tin cậy (reliability)** mô tả khả năng hệ thống thực hiện đúng chức năng dự kiến trong những điều kiện và khoảng thời gian đã xác định. Nó thường liên quan đến nhiều thuộc tính:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Tính sẵn sàng (availability)** | Người dùng có thể sử dụng chức năng lúc cần không? | Có thể mở bài học và gửi bài ngay lúc truy cập? |
| **Tính đúng đắn (correctness)** | Kết quả và trạng thái có đáp ứng đặc tả không? | Bài nộp được ghi cho đúng tài khoản, tính điểm đúng quy tắc? |
| **Độ trễ (latency)** | Một yêu cầu mất bao lâu? | Tải tiến độ trong dưới 500 ms? |
| **Thông lượng (throughput)** | Hệ thống hoàn thành bao nhiêu công việc theo thời gian? | Xử lý được bao nhiêu yêu cầu lưu tiến độ mỗi giây? |
| **Tính bền vững dữ liệu (durability)** | Dữ liệu đã xác nhận lưu có còn sau sự cố không? | Bài nộp đã được xác nhận không mất sau khi một máy hỏng? |
| **Khả năng phục hồi (recoverability)** | Sau lỗi, mất bao lâu để phục vụ lại và có thể mất bao nhiêu dữ liệu? | Khôi phục dịch vụ trong mục tiêu 30 phút, mất dữ liệu trong ngưỡng cho phép? |

Những thuộc tính này liên quan nhưng không đồng nhất. Một API trả mã HTTP `200` rất nhanh vẫn có thể **sai** nếu trả tiến độ của tài khoản khác. Một cơ sở dữ liệu sao chép nhiều nơi có thể tăng khả năng sẵn sàng nhưng không mặc định tránh mất dữ liệu do người dùng xóa nhầm hoặc lỗi logic ghi đè.

**Chất lượng dịch vụ** trong bài này nói về mức độ hệ thống đáp ứng những đặc tính đã cam kết cho người dùng. Trong mạng máy tính, “QoS” đôi khi còn chỉ kỹ thuật ưu tiên lưu lượng/định tuyến; hai ngữ cảnh liên quan nhưng không nên đánh đồng.

### 2.1. Khả dụng đối với ai và đối với chức năng nào?

Câu “hệ thống có uptime 99,9%” chưa đủ rõ. Hãy hỏi:

- Đó là trang chủ, đăng nhập, đọc bài học hay nộp bài?
- Có tính người dùng ở mọi vùng mạng, trên mọi thiết bị không?
- Thời gian trễ lớn có được xem là không khả dụng không?
- Hệ thống hoạt động nhưng trả dữ liệu sai có được tính là thành công không?
- Đo từ phía máy chủ, từ vị trí của người dùng hay bằng kiểm tra chủ động?

Ví dụ, có thể cho phép chức năng xem báo cáo thống kê cập nhật trễ vài phút, nhưng chức năng **xác nhận nộp bài** cần ghi dữ liệu đúng, phân quyền và bền vững trước khi thông báo thành công. Mỗi hành trình quan trọng có thể cần **mục tiêu khác nhau**.

## 3. SLI, SLO và SLA: đo gì, muốn đạt bao nhiêu, cam kết với ai?

Ba khái niệm thường được dùng cùng nhau nhưng đảm nhận vai trò khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **SLI — Service Level Indicator** | Chỉ số đo mức chất lượng quan sát được | Tỷ lệ yêu cầu nộp bài hợp lệ thành công trong dưới 500 ms |
| **SLO — Service Level Objective** | Mục tiêu đặt ra cho một SLI trong thời gian xác định | Ít nhất 99,9% yêu cầu hợp lệ đạt điều kiện trên trong cửa sổ 28 ngày |
| **SLA — Service Level Agreement** | Thỏa thuận chính thức với bên sử dụng; có thể quy định phạm vi, loại trừ, hậu quả khi không đạt | Hợp đồng mô tả mức khả dụng và khoản bồi hoàn tín dụng dịch vụ nếu vi phạm |

**SLI là số đo; SLO là ngưỡng mong muốn; SLA là thỏa thuận có điều khoản.** Một tổ chức có thể có SLO nội bộ dù không có SLA bên ngoài. Không nên suy ra một mức bồi hoàn hay nghĩa vụ hợp đồng chỉ từ việc ai đó đặt SLO 99,9%.

### 3.1. SLI đo tỷ lệ yêu cầu tốt

Giả sử chức năng `POST /api/submissions` phục vụ người học nộp bài. Ta có thể định nghĩa:

- **Tập yêu cầu hợp lệ:** những yêu cầu nằm trong phạm vi dịch vụ được đo, có thể cần tách lỗi do người dùng nhập sai khỏi lỗi máy chủ. Quy tắc loại trừ phải viết trước, nhất quán và kiểm tra được.
- **Yêu cầu tốt:** một yêu cầu thuộc tập hợp trên được xử lý đúng, dữ liệu được xác nhận lưu theo hợp đồng, và phản hồi đầu cuối dưới **500 ms**.
- **Cửa sổ đo:** 28 ngày, theo múi giờ hoặc cửa sổ trượt đã chỉ định.
- **SLI:** tỷ lệ yêu cầu tốt trên tổng yêu cầu hợp lệ.

\[
\mathrm{SLI}=\frac{\text{số yêu cầu tốt}}{\text{tổng yêu cầu hợp lệ}}\times 100\%.
\]

Yêu cầu mất 3 giây dù cuối cùng thành công **không phải yêu cầu tốt** nếu ngưỡng là 500 ms. Yêu cầu nhanh nhưng thất bại cũng không phải yêu cầu tốt.

Định nghĩa SLI phải nói rõ những câu hỏi khó: lỗi timeout phía client có được ghi lại không; yêu cầu bị gateway từ chối do quá tải thuộc mẫu số nào; mã HTTP `4xx` nào do người dùng gửi sai; làm gì nếu hệ thống không nhận được bản ghi đo; retry có được đếm thành yêu cầu khác hay không. Nếu loại trừ toàn bộ lỗi bằng một bộ lọc thiếu cẩn thận, chỉ số đẹp nhưng người dùng vẫn gặp sự cố.

### 3.2. Ví dụ tính SLI và xác định đạt SLO

Trong 28 ngày giả định, có **500.000 yêu cầu hợp lệ**. Trong số đó:

- 280 yêu cầu không hoàn thành đúng theo hợp đồng;
- 150 yêu cầu hoàn thành đúng nhưng vượt ngưỡng 500 ms;
- hai nhóm không giao nhau trong ví dụ này.

Số yêu cầu không tốt là `280 + 150 = 430`. Số yêu cầu tốt là `499.570`:

\[
\mathrm{SLI}=\frac{499\,570}{500\,000}\times100\%
           =99{,}914\%.
\]

Nếu SLO đặt **≥ 99,9% yêu cầu tốt**, ví dụ này **đạt SLO trong cửa sổ đó**. Tuy nhiên, đạt SLO trong quá khứ không bảo đảm sẽ đạt trong tương lai; còn cần quan sát xu hướng, phân vùng người dùng bị ảnh hưởng và rủi ro hạ tầng.

### 3.3. SLI của thành phần và SLI theo hành trình người dùng

Sức khỏe CPU, số pod còn chạy hoặc trạng thái kết nối CSDL là các **chỉ số chẩn đoán** hữu ích. Nhưng chúng thường không trực tiếp cho biết người học có thực hiện được tác vụ hay không.

Ví dụ: server ghi “thành công” nhưng ứng dụng di động nhận timeout do mạng; nếu chỉ đo tại server, ta có thể bỏ qua trải nghiệm thực tế. SLI lý tưởng gắn với **hành trình người dùng**, được hỗ trợ bởi metric trong từng thành phần để điều tra nguyên nhân. Kiểm tra tổng hợp (*synthetic monitoring*) có thể giúp đo các hành trình ít xảy ra, nhưng cần nêu rõ nó mô phỏng người dùng trong điều kiện nào.

## 4. Chọn mức SLO có ý nghĩa thay vì chọn số nhiều số 9

Các mức 99%, 99,9% hay 99,99% có vẻ gần nhau về con số, nhưng chênh lệch về ngân sách lỗi rất lớn. Việc tăng từ 99,9% lên 99,99% có nghĩa là **giảm tỷ lệ lỗi cho phép xuống một phần mười**.

### 4.1. Quy đổi mục tiêu theo thời gian gián đoạn

Nếu SLO được định nghĩa theo **tỷ lệ thời gian hoạt động** và dùng tháng giả định 30 ngày = 43.200 phút, thời gian không khả dụng tối đa tương ứng là:

\[
T_{\mathrm{gián\ đoạn\ cho\ phép}}
=(1-\text{mục tiêu khả dụng})\times T_{\mathrm{cửa\ sổ}}.
\]

| Mục tiêu khả dụng theo thời gian | Tỷ lệ thời gian gián đoạn | Tương đương trong 30 ngày |
| --- | ---: | ---: |
| 99% | 1% | 432 phút = 7 giờ 12 phút |
| 99,9% | 0,1% | 43,2 phút |
| 99,95% | 0,05% | 21,6 phút |
| 99,99% | 0,01% | 4,32 phút |

Bảng chỉ minh họa **SLO theo thời gian**, không áp dụng trực tiếp cho SLO dựa trên tỷ lệ yêu cầu. Một sự cố lúc không có truy cập có thể ảnh hưởng ít yêu cầu; một sự cố ngắn đúng thời điểm cao điểm có thể làm hỏng rất nhiều yêu cầu. Vì vậy cần giữ nguyên **đơn vị và định nghĩa của SLI** khi tính.

Tháng thực tế có 28–31 ngày. Với cửa sổ trượt 28 ngày, ngân sách thời gian phải tính theo 28 ngày, không dùng bảng 30 ngày nếu cần số chính xác.

### 4.2. Các câu hỏi để chọn SLO

1. **Người dùng chịu hậu quả gì?** Nộp bài bị mất khác với bảng thống kê xuất hiện chậm.
2. **Thời điểm sử dụng quan trọng đến đâu?** Một giờ ngừng dịch vụ trong kỳ thi trực tuyến có thể gây hậu quả lớn hơn lúc ít truy cập.
3. **Mức đo hiện tại là gì?** Có dữ liệu đủ dài để đặt mục tiêu khả thi và phát hiện bất thường chưa?
4. **Có ràng buộc pháp lý hoặc sản phẩm không?** Những ràng buộc này cần được xác định trước khi tối ưu chi phí.
5. **Đạt thêm một “số 9” cần đầu tư gì?** Máy dự phòng, vùng triển khai độc lập, sao chép dữ liệu, kiểm thử phục hồi, trực vận hành và chi phí phát triển?
6. **Một mục tiêu chung có che khuất nhóm người dùng yếu thế không?** Có thể cần SLI/SLO theo khu vực hoặc hành trình để phát hiện vùng mạng gặp lỗi kéo dài.

SLO nên **đủ cao để bảo vệ trải nghiệm thiết yếu**, nhưng không mặc định đặt tuyệt đối 100% cho mọi chức năng. Một SLO 100% theo tỷ lệ yêu cầu cho phép ngân sách lỗi bằng 0; nếu không có điều kiện ngoại lệ và năng lực chứng minh phù hợp, nó dễ dẫn đến quyết định vận hành thiếu thực tế.

## 5. Error budget: ngân sách sai sót có kiểm soát

Với một SLO tính theo tỷ lệ yêu cầu tốt, **error budget** là lượng yêu cầu không tốt tối đa được phép trong cửa sổ mà vẫn đạt SLO.

Với mục tiêu `99,9%`, tỷ lệ không tốt cho phép là:

\[
1-0{,}999=0{,}001=0{,}1\%.
\]

Với 500.000 yêu cầu hợp lệ:

\[
B_{\mathrm{cho\ phép}}
=500\,000\times0{,}001=500\ \text{yêu cầu không tốt}.
\]

Trong ví dụ phần 3, đã có 430 yêu cầu không tốt, nên:

\[
B_{\mathrm{còn\ lại}}=500-430=70;
\qquad
\text{tỷ lệ đã tiêu}=430/500=86\%.
\]

Nếu tập yêu cầu và tổng số mẫu cố định tại thời điểm tính, ngân sách còn 70 yêu cầu. Với **cửa sổ trượt** hoặc lưu lượng tiếp tục tăng, mẫu số và lượng yêu cầu trong cửa sổ thay đổi; ngân sách phải được tính lại liên tục. Không thể “tích trữ” phần ngân sách chưa dùng của tháng cũ sang tháng khác nếu chính sách không quy định như vậy.

### 5.1. Ngân sách lỗi không phải quyền cố ý gây hỏng

Mục tiêu của ngân sách lỗi là **thảo luận giữa tốc độ thay đổi và mức rủi ro đang chấp nhận**, không phải “được phép làm hỏng 500 yêu cầu”.

Khi ngân sách còn dồi dào, nhóm có thể triển khai tính năng và thực hiện thay đổi đã được kiểm soát. Khi lỗi tăng nhanh hoặc ngân sách sắp hết, nhóm có thể giảm tốc phát hành, tạm dừng những thay đổi rủi ro và ưu tiên kiểm thử phục hồi, xử lý điểm nghẽn hoặc sửa nguyên nhân lỗi.

Chính sách ứng phó cần xét **mức độ nghiêm trọng của sự cố**, không chỉ đếm số yêu cầu lỗi. Một sự cố rò rỉ dữ liệu hoặc xác nhận sai kết quả học tập cần xử lý như ràng buộc bảo mật/đúng đắn nghiêm trọng, dù chỉ ảnh hưởng một số ít yêu cầu và chưa làm cạn ngân sách.

### 5.2. Tốc độ tiêu thụ ngân sách lỗi — burn rate

**Burn rate** đo tốc độ sử dụng ngân sách so với nhịp tiêu đều trên một cửa sổ mục tiêu. Với SLO theo tỷ lệ yêu cầu:

\[
\text{burn rate}
=\frac{\text{tỷ lệ yêu cầu không tốt quan sát được}}
       {1-\text{SLO dưới dạng tỷ lệ}}.
\]

Nếu SLO 99,9% thì tỷ lệ không tốt cho phép là 0,1%. Trong một khoảng ngắn, tỷ lệ không tốt quan sát được 0,5%:

\[
\text{burn rate}=\frac{0{,}5\%}{0{,}1\%}=5.
\]

**Burn rate = 5** nghĩa là ở khoảng quan sát này ngân sách đang được tiêu nhanh gấp 5 lần nhịp phân bổ đều theo lưu lượng. Nếu tốc độ và điều kiện tương tự giữ nguyên trong suốt cửa sổ, ngân sách tương đương toàn cửa sổ có thể tiêu hết nhanh hơn nhiều. Đó là **ước lượng theo giả định**, không phải dự báo chắc chắn khi lưu lượng và phân bố yêu cầu thay đổi.

### 5.3. Cảnh báo theo nhiều cửa sổ

Một đợt lỗi lớn trong 5 phút có thể tiêu thụ ngân sách rất nhanh; một suy giảm nhẹ trong nhiều ngày có thể làm cạn ngân sách mà cảnh báo sự cố tức thời không nhận ra. Vì vậy, có thể giám sát burn rate với cả **cửa sổ ngắn và dài**, dùng ngưỡng phù hợp với SLO và lưu lượng thực tế. Không nên áp dụng một cặp ngưỡng số chung cho mọi hệ thống nếu chưa xác minh số liệu và tỷ lệ cảnh báo nhiễu.

Khi thiết kế cảnh báo, xác định: cửa sổ đo, quy tắc lấy mẫu, mức mẫu tối thiểu, ai được gọi, phản ứng dự kiến và cách tránh hàng loạt cảnh báo trùng. Cảnh báo tốt phải dẫn tới một hành động có ích, thay vì chỉ thông báo “CPU cao” không gắn với người dùng.

## 6. Tính sẵn sàng của nhiều thành phần và giới hạn của dự phòng

Một hành trình người dùng có thể đi qua nhiều thành phần: giao diện, API, dịch vụ xác thực, CSDL và hệ thống tệp. Khi **tất cả** các thành phần đều bắt buộc hoạt động để yêu cầu thành công, một lỗi tại bất kỳ thành phần nào cũng có thể khiến hành trình thất bại.

### 6.1. Hệ thống phụ thuộc nối tiếp

Với mô hình đơn giản gồm ba thành phần có tính sẵn sàng `A_1, A_2, A_3` và **giả định sự cố độc lập**, khả năng tất cả cùng hoạt động là:

\[
A_{\mathrm{chuỗi}}=A_1A_2A_3.
\]

Nếu mỗi thành phần có khả năng sẵn sàng 99,9%:

\[
A_{\mathrm{chuỗi}}=0{,}999^3\approx 99{,}7003\%.
\]

Ví dụ này cho thấy thêm phụ thuộc bắt buộc có thể làm giảm khả năng phục vụ trọn vẹn. **Trong hệ thống thật, lỗi thường tương quan**: cùng nguồn điện, cùng vùng mạng, cùng một thay đổi triển khai hoặc cùng cấu hình sai. Khi các giả định độc lập không đúng, phép nhân trên không cho kết quả tin cậy. Hơn nữa, cơ chế cache, fallback hoặc xử lý giảm chức năng có thể khiến một thành phần hỏng mà hành trình chính vẫn hoàn thành.

### 6.2. Dự phòng song song

Nếu hai bản sao có mức khả dụng 99%, cùng có thể xử lý yêu cầu và chuyển đổi dự phòng **thành công**, trong mô hình hai lỗi độc lập:

\[
A_{\mathrm{song\ song}}
=1-(1-0{,}99)^2
=99{,}99\%.
\]

Đây là **mô hình lý tưởng**. Trên thực tế, hai bản sao cùng vùng mạng có thể cùng mất điện; bộ cân bằng tải có thể lỗi; dữ liệu sao chép trễ; failover có thể mất thời gian hoặc làm gián đoạn phiên người dùng. Không thể lấy công thức làm cam kết “dùng hai máy sẽ đạt 99,99%”.

### 6.3. Dự phòng nhiều mức có chi phí gì?

| Biện pháp | Có thể cải thiện | Chi phí và rủi ro đi kèm |
| --- | --- | --- |
| Nhiều instance ứng dụng | Chịu lỗi một tiến trình/máy và chia tải | Thêm hạ tầng, cấu hình, cân bằng tải và triển khai đồng bộ |
| Nhiều vùng sẵn sàng | Chịu lỗi một vùng hạ tầng nhất định | Truyền dữ liệu liên vùng, kiểm soát nhất quán, kết nối và chi phí |
| Sao chép CSDL | Tăng khả năng đọc, phục hồi hoặc chuyển vai trò | Độ trễ sao chép, chọn leader, quản lý failover và nguy cơ đọc dữ liệu cũ |
| Hàng đợi bền vững | Hấp thụ tăng tải, tách xử lý không đồng bộ | Chi phí vận hành, backlog, retry, trùng lặp, dữ liệu đến muộn |
| Cache | Giảm tải phụ thuộc và độ trễ đọc | Mất hiệu lực cache, dữ liệu cũ, chi phí RAM và tác động tính nhất quán |
| Circuit breaker và giới hạn tải | Hạn chế lan truyền quá tải, thất bại nhanh có kiểm soát | Một số yêu cầu bị từ chối hoặc trả kết quả suy giảm |
| Sao lưu và kiểm tra khôi phục | Phục hồi dữ liệu khi hỏng/xóa nhầm | Lưu trữ, thời gian khôi phục, kiểm tra tính toàn vẹn và quyền truy cập |

**Sao chép dữ liệu không thay thế sao lưu.** Nếu thao tác xóa sai được sao chép đến mọi bản sao, tất cả bản sao đều có thể mất cùng bản ghi. Sao lưu tách biệt, có chính sách giữ dữ liệu và được diễn tập khôi phục giúp xử lý nhóm sự cố khác với sao chép trực tuyến.

## 7. RTO, RPO và độ tin cậy của dữ liệu

**RTO (Recovery Time Objective)** là mục tiêu về khoảng thời gian có thể chấp nhận để phục hồi dịch vụ sau sự cố. **RPO (Recovery Point Objective)** là mục tiêu về mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian tính từ điểm khôi phục dữ liệu gần nhất.

Ví dụ, với một hệ thống bài nộp có:

- **RTO = 60 phút:** cần có khả năng khôi phục chức năng trong khoảng mục tiêu một giờ theo kịch bản sự cố đã xác định.
- **RPO = 5 phút:** mục tiêu mất dữ liệu không quá lượng cập nhật phát sinh trong 5 phút trước sự cố, theo định nghĩa khôi phục áp dụng.

RTO 60 phút **không nói rằng dữ liệu sẽ được giữ đủ**; RPO 5 phút **không nói rằng khôi phục sẽ nhanh**. Sao lưu một lần mỗi ngày thông thường không thể tự bảo đảm RPO 5 phút. Để đạt RPO thấp hơn, nhóm có thể cần cơ chế ghi log liên tục, replication phù hợp và khả năng phục hồi được thử nghiệm; nhưng phải xét nguy cơ lỗi lan sang bản sao và tính bền vững xác nhận ghi.

### 7.1. RTO và RPO phải được kiểm chứng

Một kế hoạch phục hồi chưa từng thử có thể thiếu quyền truy cập, tài liệu, khóa mã hóa, dung lượng mạng hoặc thao tác đưa dịch vụ trở lại trạng thái nhất quán. Hãy mô phỏng ít nhất những kịch bản thiết yếu:

1. Một instance ứng dụng mất kết nối.
2. CSDL chính không khả dụng.
3. Dữ liệu quan trọng bị xóa hoặc ghi sai.
4. Cấu hình triển khai mới gây lỗi diện rộng.
5. Hết tài nguyên lưu trữ hoặc hết kết nối tới phụ thuộc thiết yếu.

Với mỗi kịch bản, đo **thời gian khôi phục thực tế** và **lượng dữ liệu bị mất/không thể đọc**; so với RTO/RPO, ghi nguyên nhân chậm và cải thiện quy trình. Đối với dữ liệu cá nhân, phải tuân thủ quyền truy cập và các ràng buộc bảo vệ dữ liệu trong suốt khôi phục.

## 8. Đánh đổi độ tin cậy với chi phí: không chỉ là hóa đơn máy chủ

Chi phí để đạt mức tin cậy cao hơn thường tăng ở nhiều phần:

- **Chi phí tài nguyên:** máy chủ, lưu trữ, băng thông, tài nguyên dự phòng, vùng hạ tầng và dịch vụ giám sát.
- **Chi phí phát triển:** thiết kế xử lý lỗi, chuyển đổi dữ liệu, kiểm thử hợp đồng, tương thích ngược và tự động hóa.
- **Chi phí vận hành:** giám sát, trực sự cố, diễn tập khôi phục, bảo trì cấu hình và điều tra sự cố.
- **Chi phí độ phức tạp:** nhiều thành phần hơn có thể tạo thêm lỗi triển khai, tương quan thất bại hoặc khó tìm nguyên nhân.
- **Chi phí cơ hội:** nguồn lực dành cho tin cậy không thể đồng thời dành cho tính năng khác.

Ngược lại, **không đầu tư đủ** cũng có chi phí: mất giao dịch, mất thời gian học, đội hỗ trợ quá tải, người dùng rời bỏ, sai dữ liệu, gián đoạn kỳ thi và nguy cơ pháp lý. Cần so sánh **tổng chi phí vòng đời và tổn thất dự kiến**, không chỉ số tiền thuê thêm một máy.

### 8.1. Mô hình chi phí – rủi ro đơn giản

Một khung tư duy:

\[
C_{\mathrm{tổng\ kỳ\ vọng}}
=C_{\mathrm{phòng\ ngừa}}
+C_{\mathrm{vận\ hành}}
+\mathbb{E}[C_{\mathrm{sự\ cố}}].
\]

Trong đó `\mathbb{E}[C_{\mathrm{sự\ cố}}]` là tổn thất **kỳ vọng** do sự cố trong khoảng thời gian đánh giá. Mô hình không thay thế đánh giá rủi ro nghiêm trọng: sự cố mất dữ liệu hoặc lộ thông tin có thể có hậu quả khó định giá và các ràng buộc bắt buộc không thể “mua” bằng việc chấp nhận một mức chi phí thấp hơn.

Ví dụ minh họa theo năm:

| Giả định | Hiện tại | Phương án thêm dự phòng |
| --- | ---: | ---: |
| Chi phí hạ tầng và vận hành liên quan | 120 triệu đồng | 180 triệu đồng |
| Gián đoạn kỳ vọng theo kịch bản | 100 phút/năm | 40 phút/năm |
| Tổn thất ước tính mỗi phút gián đoạn | 1 triệu đồng | 1 triệu đồng |
| Tổng chi phí mô hình | 220 triệu đồng | 220 triệu đồng |

Theo những **giả định đặt ra**, hai phương án có tổng chi phí bằng nhau. Kết quả chưa đủ để kết luận nên hay không nên thêm dự phòng: thời gian gián đoạn kỳ vọng có độ bất định, ảnh hưởng đến kỳ thi hoặc dữ liệu có thể khác nhau, và việc triển khai dự phòng có thể tạo rủi ro mới. Cần xét kịch bản xấu, mức độ chấp nhận rủi ro và các nghĩa vụ bắt buộc.

### 8.2. Hiệu quả biên và điểm dừng hợp lý

Câu hỏi có ích không phải “có thể đạt 100% không?”, mà là **“đầu tư tiếp cải thiện bao nhiêu trải nghiệm thiết yếu và loại bỏ rủi ro nào?”**.

Một khoản đầu tư đầu tiên như thêm kiểm thử khôi phục, sửa retry vô hạn hoặc đặt chỉ mục đúng có thể cải thiện tin cậy với chi phí thấp. Những bước sau như kiến trúc nhiều vùng hoạt động đồng thời có thể đắt hơn rất nhiều và đòi hỏi xử lý nhất quán phức tạp. Hiệu quả biên thường giảm dần, nhưng không có đường cong chung cho mọi hệ thống; cần đo và so sánh từng phương án.

Các yếu tố cần xét trước khi tăng mức SLO gồm:

1. **Tác động đến người dùng:** số người bị ảnh hưởng, hành trình quan trọng và thời điểm sự cố.
2. **Bằng chứng thực tế:** sự cố lịch sử, nguyên nhân thường gặp, đo thời gian khôi phục và dữ liệu tải.
3. **Chi phí thay đổi:** tài nguyên, công sức, tích hợp, vận hành, kiểm thử và đào tạo.
4. **Rủi ro phát sinh:** phương án mới có tạo điểm lỗi chung hoặc làm phức tạp dữ liệu không?
5. **Khả năng đảo ngược:** có thể triển khai từng bước, quan sát và quay về không?
6. **Điều kiện để xem xét lại:** ngưỡng tải, số sự cố, mức sử dụng error budget hoặc thay đổi yêu cầu sản phẩm.

## 9. Ca thực tế: thiết kế SLO cho chức năng nộp bài học

Giả sử một nền tảng học tập cần bảo vệ thao tác **nộp bài và nhận xác nhận đã lưu**. Việc báo thành công khi chưa lưu bền vững là lỗi chức năng; không thể coi là thành công chỉ vì phản hồi nhanh.

### 9.1. Đặc tả chất lượng minh họa

Đây là **tình huống giả định phục vụ học tập**, không phải số liệu vận hành của một dịch vụ có thật.

| Thành phần mục tiêu | Quy định minh họa |
| --- | --- |
| Hành trình | Người học đã xác thực gửi bài nộp hợp lệ |
| Điều kiện “tốt” | Bài nộp được lưu bền vững theo hợp đồng, trả xác nhận đúng và phản hồi trong ≤ 500 ms |
| Mẫu số | Tất cả yêu cầu nộp bài hợp lệ đủ điều kiện đo theo quy tắc công bố |
| Cửa sổ | 28 ngày trượt |
| SLO | Ít nhất 99,9% yêu cầu “tốt” |
| Chỉ số bổ sung | Lỗi máy chủ, timeout, p50/p95/p99, số yêu cầu tới, số lưu thành công, tình trạng CSDL |
| Ràng buộc đúng đắn | Không trả thành công cho bài nộp chưa được commit; không ghi bài nộp vào tài khoản khác |

Đặt mục tiêu này không đồng nghĩa mọi thao tác đều phải có cùng SLO. Chức năng gợi ý bài học có thể chấp nhận trả dữ liệu đã lưu trong cache hoặc tạm thời bỏ qua; lưu bài nộp thì không thể tùy tiện đánh đổi đúng đắn lấy độ trễ.

### 9.2. Tính ngân sách lỗi và quyết định ưu tiên

Với 500.000 yêu cầu hợp lệ trong cửa sổ và mục tiêu 99,9%, ngân sách là **500 yêu cầu không tốt**. Nếu đã có 430 yêu cầu không tốt, **86% ngân sách đã tiêu**. Nhóm có thể xem xét:

- Đóng băng những đợt phát hành có nguy cơ lớn trong khi điều tra lỗi lưu bài.
- Đối chiếu những yêu cầu chậm với CPU, thời gian chờ connection pool, truy vấn CSDL và mạng.
- Ưu tiên sửa nguyên nhân thường gặp như timeout quá ngắn, truy vấn tốn kém, retry không giới hạn.
- Tập trung kiểm thử xác nhận bài nộp đúng một lần trong trường hợp mạng mất kết nối giữa thao tác commit và nhận phản hồi.
- Đặt cảnh báo burn rate cho giai đoạn cao điểm như lịch nộp bài hoặc kỳ thi.

Các hành động là gợi ý quản lý rủi ro, không phải quy tắc bắt buộc chỉ vì đã tiêu 86%. Quyết định cuối cần dựa trên độ nghiêm trọng, thời gian còn lại của cửa sổ và chính sách vận hành của nhóm.

### 9.3. So sánh ba phương án cải thiện

Giả sử phần lớn lỗi có liên quan đến quá tải CSDL khi nhiều người nộp cùng lúc.

| Phương án | Có thể cải thiện | Đánh đổi và điều kiện |
| --- | --- | --- |
| **A. Tối ưu truy vấn, chỉ mục và connection pool** | Giảm thời gian phục vụ, lỗi chờ tài nguyên; ít thành phần mới | Cần đo đúng nguyên nhân, kiểm thử với dữ liệu lớn; chỉ mục tăng chi phí ghi |
| **B. Thêm instance ứng dụng và giới hạn tải** | Phân phối xử lý, tránh một tiến trình quá tải; từ chối sớm khi vượt khả năng | Không giải quyết nghẽn CSDL nếu DB là giới hạn chính; cần giao diện báo retry phù hợp |
| **C. Hàng đợi bền vững và xử lý sau** | Hấp thụ đỉnh tải, tách xử lý phía sau khỏi request | Phải đổi ngữ nghĩa xác nhận thành “đã tiếp nhận” khi dữ liệu chưa commit; thêm backlog, retry, idempotency và quan sát |

Nếu sản phẩm yêu cầu **xác nhận đã lưu bền vững trong ≤ 500 ms**, C không tự động đáp ứng mục tiêu chỉ bằng cách trả lời sau khi hàng đợi nhận sự kiện. Có thể thiết kế trải nghiệm hai trạng thái “đã tiếp nhận” và “đã hoàn tất”, nhưng việc thay đổi hợp đồng API phải được thống nhất và SLI/SLO cần định nghĩa lại.

Không nên thêm nhiều máy khi đang có một truy vấn xấu gây khóa kéo dài. Hãy xác nhận cổ chai rồi thử thay đổi nhỏ, đo trước/sau với tải và dữ liệu tương đương, so sánh cả tỷ lệ thành công lẫn đuôi độ trễ.

### 9.4. Sơ đồ ra quyết định

```mermaid
flowchart TD
    A[Chọn hành trình quan trọng] --> B[Định nghĩa SLI có ranh giới rõ]
    B --> C[Đặt SLO từ nhu cầu và dữ liệu thực tế]
    C --> D[Đo chất lượng và ngân sách lỗi]
    D --> E{SLO có nguy cơ vi phạm?}
    E -- Chưa --> F[Phát triển có kiểm soát và giám sát]
    E -- Có --> G[Điều tra sự cố và thành phần gây ảnh hưởng]
    G --> H[So sánh phương án theo lợi ích, chi phí, rủi ro]
    H --> I[Thử thay đổi nhỏ và kiểm chứng]
    I --> D
    F --> D
```

Điểm then chốt là vòng phản hồi: **đặc tả → đo → hiểu nguyên nhân → cải thiện → đo lại**. Một dashboard chỉ đẹp khi đã qua nhiều lần kiểm chứng; không thay thế việc người dùng có hoàn thành thao tác thiết yếu hay không.

## 10. Theo dõi và kiểm chứng SLO trong thực tế

### 10.1. Số liệu cần thu thập

Một bảng quan sát hữu ích cho `POST /api/submissions` có thể gồm:

- Tổng yêu cầu **hợp lệ** trong cửa sổ và tổng yêu cầu bị loại trừ theo quy tắc đã công bố.
- Số yêu cầu tốt, số thất bại, số thành công nhưng vượt ngưỡng độ trễ.
- SLI hiện tại, SLO mục tiêu, ngân sách lỗi đã dùng/còn lại, burn rate theo cửa sổ ngắn/dài.
- Tốc độ yêu cầu đến, thông lượng hoàn thành và tỷ lệ lỗi.
- p50/p95/p99 độ trễ, thời gian chờ trong CSDL và các phụ thuộc.
- Thời gian/độ lớn của sự cố, số người dùng bị ảnh hưởng và thời gian khôi phục.

**Không lấy trung bình các p95 của nhiều instance** để ước lượng p95 chung. Nếu cần tổng hợp độ trễ giữa nhiều máy, dùng phân bố/histogram hoặc cơ chế tổng hợp phù hợp, rồi tính phân vị trên dữ liệu đã gộp. SLI theo tỷ lệ yêu cầu có thể tổng hợp chính xác hơn bằng **cộng tử số và mẫu số** trên các nhóm không trùng lặp, sau đó lấy tỷ lệ.

### 10.2. Ví dụ tính error budget bằng Python

Đoạn mã sau tính kết quả **trên một tập yêu cầu đã cố định**, với SLO và mẫu số giả định đã được thống nhất:

```python
from decimal import Decimal, ROUND_FLOOR

def slo_report(total, bad, target="0.999"):
    if not isinstance(total, int) or not isinstance(bad, int):
        raise TypeError("total and bad must be integers")
    if total <= 0 or not (0 <= bad <= total):
        raise ValueError("invalid request counts")

    goal = Decimal(target)
    if not Decimal("0") < goal < Decimal("1"):
        raise ValueError("target must be strictly between 0 and 1")

    total_d = Decimal(total)
    good = total - bad
    actual = Decimal(good) / total_d
    allowance = Decimal("1") - goal
    budget = int(
        (total_d * allowance).to_integral_value(rounding=ROUND_FLOOR)
    )
    remaining = budget - bad
    used = Decimal(bad) / Decimal(budget) if budget else None

    return {
        "sli_percent": actual * 100,
        "meets_slo": actual >= goal,
        "allowed_bad_requests": budget,
        "remaining_requests": remaining,
        "budget_fraction_used": used,
    }

report = slo_report(total=500_000, bad=430, target="0.999")
print(report)

# sli_percent: 99.91400...
# meets_slo: True
# allowed_bad_requests: 500
# remaining_requests: 70
# budget_fraction_used: 0.86
```

Dùng `Decimal` tránh một số sai số biểu diễn thập phân nhị phân khi tính ngân sách. Với mẫu số quá nhỏ, ngân sách lỗi cho phép có thể dưới một yêu cầu và bị làm tròn xuống 0; khi đó giá trị `budget_fraction_used` là `None` theo mã trên. Điều này không có nghĩa SLI không thể đo được, mà là số lần không tốt cho phép trong tập mẫu nhỏ bằng 0. Với cửa sổ trượt, cần cập nhật tập mẫu và ngân sách liên tục.

### 10.3. Kiểm tra SLO bằng kịch bản thực

Trước khi tin một chỉ số:

1. Gửi một yêu cầu hợp lệ thành công và nhanh, xác minh được tính vào tử số và mẫu số.
2. Tạo một yêu cầu hợp lệ trả lỗi máy chủ, xác minh được tính vào mẫu số nhưng không tính vào tử số.
3. Tạo một yêu cầu hợp lệ thành công nhưng chậm hơn ngưỡng, xác minh là “không tốt”.
4. Gửi yêu cầu không hợp lệ và kiểm tra quy tắc loại trừ có nhất quán với đặc tả.
5. Thử timeout, yêu cầu bị hủy và trường hợp không ghi được log, xác định cách đếm tránh che giấu sự cố.
6. Tạo sự cố nhỏ trong môi trường kiểm thử, xác nhận cảnh báo, runbook và quy trình phục hồi có hoạt động.

Các kịch bản được thực hiện trên môi trường kiểm thử hoặc trong quy trình kiểm soát phù hợp, không phát tán dữ liệu riêng tư hay tạo gián đoạn ngoài dự kiến.

## 11. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Đặt một SLO 99,99% cho mọi chức năng | Tốn nhiều chi phí ở các đường ít quan trọng, nhưng có thể bỏ sót hành trình thiết yếu | Phân loại hành trình và tác động người dùng |
| Đo uptime của máy thay cho trải nghiệm | Máy chạy nhưng API có thể timeout hoặc trả dữ liệu sai | Định nghĩa SLI gần thao tác người dùng |
| Lấy 200 OK làm mọi yêu cầu tốt | Có thể trả sai, chậm hoặc xác nhận trước khi lưu | Đo tính đúng đắn và thời hạn phản hồi theo hợp đồng |
| Quên mẫu số và phạm vi đo | Loại trừ tùy ý làm SLI đẹp giả tạo | Công bố điều kiện đo, ranh giới, cửa sổ và cách đếm |
| Đổi SLO nhưng không ghi lịch sử | Không thể so sánh xu hướng hoặc giải thích quyết định | Phiên bản hóa định nghĩa SLI/SLO, ghi ngày hiệu lực |
| Dùng bảng downtime cho SLO theo yêu cầu | Trộn lẫn hai đơn vị đo khác nhau | Tính ngân sách theo đúng định nghĩa |
| Cho rằng có bản sao là có backup | Lỗi ghi sai hoặc xóa nhầm có thể lan sang bản sao | Sao lưu độc lập và thử khôi phục |
| Coi các lỗi hạ tầng luôn độc lập | Đánh giá quá cao lợi ích dự phòng | Xét vùng lỗi chung, triển khai, quyền và mạng |
| Chỉ đầu tư thêm máy | Có thể vẫn nghẽn ở CSDL hoặc lỗi nghiệp vụ | Tracing và phân tích nguyên nhân trước khi tối ưu |
| Xem error budget là quyền cố ý gây sự cố | Có thể bỏ qua lỗi nghiêm trọng và rủi ro đạo đức | Xét đúng đắn, bảo mật và tác động, không chỉ tỷ lệ |
| Báo cáo chi phí mà quên công vận hành | Tổng chi phí thấp giả tạo | Tính hạ tầng, con người, vận hành và rủi ro |
| Chưa bao giờ diễn tập phục hồi | RTO/RPO chỉ là lời hứa | Thử khôi phục và đo kết quả thật |
| Tăng SLO theo phong trào | Có thể thêm độ phức tạp mà người dùng không hưởng lợi | Dùng dữ liệu, nhu cầu và lợi ích biên để quyết định |

## 12. Bài tập thực hành

### Bài 1 — Tính SLI, error budget và burn rate

Một API có mục tiêu **SLO 99,95% yêu cầu tốt trong 28 ngày**. Trong cửa sổ, có 800.000 yêu cầu hợp lệ; 120 lỗi xử lý và 180 thành công nhưng vượt ngưỡng độ trễ, không trùng nhau.

1. Tính số yêu cầu tốt, SLI và số yêu cầu không tốt tối đa được phép.
2. Xác định SLO có đạt hay không, ngân sách còn lại và phần trăm ngân sách đã dùng.
3. Nếu trong một giờ tỷ lệ không tốt là 0,2%, burn rate so với mục tiêu 99,95% là bao nhiêu?
4. Vì sao không thể kết luận từ một giờ đó rằng SLO 28 ngày chắc chắn sẽ thất bại?

**Đáp án tham khảo:** số không tốt là `120 + 180 = 300`, số tốt `799.700`, SLI `799700/800000 × 100% = 99,9625%`. Ngân sách lỗi `800000 × 0,0005 = 400`, còn `100`, đã dùng `75%`. Burn rate trong giờ đo là `0,2% / 0,05% = 4`. Kết quả cả cửa sổ còn phụ thuộc lưu lượng, lỗi các thời điểm khác và cách cửa sổ thay đổi.

### Bài 2 — So sánh mục tiêu theo thời gian

Một dịch vụ được đánh giá theo **tỷ lệ thời gian sẵn sàng**, cửa sổ 30 ngày.

1. Quy đổi mục tiêu 99,9% và 99,99% thành phút gián đoạn cho phép.
2. Nếu một sự cố kéo dài 20 phút, mục tiêu nào vẫn có thể đạt trong giả định không có gián đoạn khác?
3. Nếu chức năng bị ngừng 10 phút lúc gần như không có yêu cầu, có thể tự chuyển con số đó thành tỷ lệ yêu cầu lỗi hay không? Vì sao?

**Đáp án tham khảo:** 99,9% cho phép 43,2 phút/30 ngày; 99,99% cho phép 4,32 phút/30 ngày. Một sự cố 20 phút vẫn nằm trong ngân sách 99,9% nhưng vượt ngân sách 99,99%. Không thể suy ra tỷ lệ yêu cầu lỗi chỉ từ số phút khi chưa biết lưu lượng và cách đo.

### Bài 3 — Đầu tư thêm độ tin cậy

Một nền tảng học tập hiện vận hành tại một vùng hạ tầng. Nhóm đề xuất triển khai vùng thứ hai.

1. Liệt kê ít nhất ba loại sự cố vùng thứ hai có thể giúp giảm và ba loại sự cố **không chắc** giảm.
2. Giải thích vì sao hai vùng vẫn có thể cùng thất bại do một đợt triển khai hoặc cấu hình sai.
3. Nêu chi phí hạ tầng, truyền dữ liệu, nhất quán, nhân sự trực và diễn tập phát sinh.
4. Viết một kế hoạch kiểm chứng failover và RTO/RPO có số liệu đầu vào, điều kiện thành công và cách xử lý dữ liệu bị lệch.
5. Đề xuất khi nào lựa chọn này đáng đầu tư dựa trên tác động đến hành trình nộp bài, thay vì chỉ dựa vào danh sách công nghệ.

### Bài 4 — Thiết kế SLO cho hai chức năng khác nhau

Nền tảng có hai chức năng: **ghi kết quả thi** và **gợi ý bài học tiếp theo**.

1. Đề xuất SLI/SLO riêng cho mỗi chức năng, ghi rõ thành công nghĩa là gì.
2. Nêu các ràng buộc đúng đắn/bảo mật không thể hy sinh để lấy độ trễ đẹp.
3. Giải thích chức năng nào có thể dùng cache hoặc kết quả suy giảm mà vẫn có ích cho người dùng.
4. Thiết kế dashboard tối thiểu gồm tỷ lệ thành công, phân vị độ trễ, ngân sách lỗi và tình trạng dữ liệu.
5. Ghi một quyết định ngắn: bối cảnh, lựa chọn, chi phí, rủi ro và điều kiện xem xét lại.

## 13. Checklist trước khi chốt mục tiêu và phương án đầu tư

- [ ] Đã chọn hành trình người dùng cần bảo vệ và xác định mức độ quan trọng.
- [ ] Đã định nghĩa SLI bằng sự kiện đo, tử số, mẫu số, cửa sổ, đơn vị và phạm vi.
- [ ] Đã phân biệt tính đúng đắn, độ trễ, khả dụng, bền vững dữ liệu và khả năng phục hồi.
- [ ] Đã đặt SLO có căn cứ từ nhu cầu, dữ liệu hiện tại và rủi ro được chấp nhận.
- [ ] Đã phân biệt SLO nội bộ với SLA hợp đồng nếu có.
- [ ] Đã tính error budget đúng loại SLI và có chính sách phản ứng khi lỗi tăng.
- [ ] Đã xem xét phân vùng lỗi chung, phụ thuộc nối tiếp và giới hạn của dự phòng.
- [ ] Đã xác định RTO/RPO khi dữ liệu và dịch vụ yêu cầu phục hồi.
- [ ] Đã thử nghiệm khôi phục, không chỉ lưu bản backup hoặc viết runbook.
- [ ] Đã so sánh tổng chi phí gồm hạ tầng, phát triển, vận hành và tổn thất sự cố.
- [ ] Đã có cách đo trước/sau, phát hành từng bước và tín hiệu xem xét lại quyết định.
- [ ] Đã giữ các ràng buộc bảo mật và tính đúng đắn như những điều kiện bắt buộc.

**Ghi nhớ:** Mục tiêu chất lượng dịch vụ chỉ có ích khi gắn với hành trình người dùng, có cách đo kiểm chứng và được xem xét cùng chi phí. **SLI** cho biết trạng thái đo được, **SLO** đặt mức mong muốn, **error budget** giúp cân bằng tốc độ đổi mới với rủi ro, còn **SLA** quy định cam kết chính thức nếu có. Độ tin cậy tốt không đồng nghĩa nhiều máy chủ nhất; đó là mức bảo đảm phù hợp, với các giới hạn và đánh đổi được hiểu rõ, đo được và quản lý chủ động.
