# Single Loss Expectancy (SLE) – Ước tính tổn thất cho một sự kiện

Khi đánh giá rủi ro an toàn thông tin, một tổ chức không chỉ cần biết kịch bản có thể xảy ra ở mức nào mà còn cần hiểu hậu quả tài chính nếu sự kiện xảy ra. Một sự cố lộ dữ liệu khách hàng có thể làm phát sinh chi phí điều tra, khôi phục, tư vấn pháp lý, thông báo, hỗ trợ khách hàng và gián đoạn hoạt động. Nếu chỉ mô tả tác động là “cao”, lãnh đạo sẽ khó so sánh phương án kiểm soát hoặc cân nhắc ngân sách.

**Single Loss Expectancy (SLE) – mức tổn thất kỳ vọng cho một lần xảy ra sự kiện** là ước tính giá trị tổn thất tài chính gắn với một lần xảy ra của một kịch bản rủi ro. Trong mô hình định lượng cổ điển, SLE được tính bằng giá trị tài sản nhân với tỷ lệ tổn thất của tài sản trong một sự kiện. SLE giúp chuyển tác động thành đơn vị tiền tệ để hỗ trợ so sánh, lập kế hoạch và phân tích chi phí – lợi ích.

Trong quản trị rủi ro an toàn thông tin, SLE là một thành phần của phân tích tổn thất. Cần xác định rõ kịch bản, tài sản, phạm vi tổn thất, giả định và nguồn dữ liệu trước khi tính. SLE không cho biết sự kiện xảy ra thường xuyên đến đâu; tần suất được xem xét riêng khi tính Annualized Loss Expectancy (ALE) hoặc khi xây dựng mô hình tổn thất theo thời gian.

## 1. SLE là gì?

**SLE (Single Loss Expectancy)** là số tiền tổ chức ước tính có thể mất khi một kịch bản rủi ro xảy ra một lần. Đây là ước tính cho một sự kiện cụ thể, chẳng hạn một lần gián đoạn dịch vụ, một vụ lộ dữ liệu hoặc một lần mất thiết bị chứa thông tin nhạy cảm.

SLE cần được gắn với kịch bản và phạm vi rõ ràng. Cùng một tài sản có thể có nhiều SLE khác nhau vì các sự kiện có thể gây ra những loại và mức tổn thất khác nhau. Ví dụ, sự cố làm gián đoạn máy chủ trong hai giờ có thể gây tổn thất khác với sự cố phá hủy dữ liệu hoặc làm lộ hồ sơ khách hàng.

SLE là giá trị tiền tệ ước tính, không phải:

- Xác suất xảy ra sự kiện.
- Số lần sự kiện dự kiến xảy ra trong một năm.
- Tổng tổn thất của mọi sự cố trong một năm.
- Chi phí chắc chắn sẽ phát sinh hoặc số tiền tổ chức chắc chắn phải chi.
- Mức độ rủi ro tổng thể nếu chưa xét khả năng xảy ra và các yếu tố liên quan.

## 2. Công thức SLE

Trong mô hình định lượng cổ điển:

\[
\boxed{SLE = AV \times EF}
\]

Trong đó:

- **AV (Asset Value) – giá trị tài sản:** giá trị tiền tệ được xác định cho tài sản hoặc hoạt động chịu ảnh hưởng trong kịch bản.
- **EF (Exposure Factor) – tỷ lệ phơi nhiễm/tổn thất:** tỷ lệ phần trăm giá trị tài sản bị mất hoặc bị ảnh hưởng trong một lần xảy ra sự kiện.
- **SLE:** số tiền tổn thất ước tính cho một lần xảy ra sự kiện.

Nếu AV được đo bằng đồng Việt Nam và EF được biểu diễn dưới dạng số thập phân, SLE cũng có đơn vị đồng Việt Nam.

Ví dụ, một tài sản có giá trị được xác định là 2.000.000.000 đồng. Nhóm đánh giá ước tính một sự kiện làm mất 25% giá trị tài sản. Khi đó:

\[
SLE = 2.000.000.000 \times 0,25 = 500.000.000\text{ đồng}
\]

SLE của kịch bản là 500 triệu đồng cho một lần xảy ra. Kết quả này chưa nói sự kiện xảy ra một lần mỗi năm hay một lần trong mười năm.

### Ý nghĩa của Asset Value

AV không nhất thiết là giá mua thiết bị hoặc giá trị ghi sổ kế toán. Tùy kịch bản, giá trị tài sản có thể phản ánh:

- Chi phí thay thế hoặc tái tạo thiết bị, phần mềm và dữ liệu.
- Giá trị hoạt động mà tài sản hỗ trợ, chẳng hạn khả năng cung cấp dịch vụ hoặc xử lý giao dịch.
- Giá trị dữ liệu, tri thức, sở hữu trí tuệ hoặc thông tin khách hàng.
- Chi phí và tác động kinh doanh nếu tài sản không còn khả dụng hoặc toàn vẹn.
- Giá trị được tổ chức quy đổi theo phương pháp định giá nội bộ.

Tổ chức cần chọn cách định giá phù hợp với mục tiêu và kịch bản. Không nên cộng nhiều đại lượng có phần trùng nhau, ví dụ vừa tính toàn bộ doanh thu bị ảnh hưởng vừa tính toàn bộ lợi nhuận mất đi từ chính doanh thu đó.

### Ý nghĩa của Exposure Factor

EF mô tả tỷ lệ tổn thất so với AV trong một lần xảy ra. Nếu ước tính sự kiện làm mất 40% giá trị tài sản thì EF = 0,40 hoặc 40%.

EF phụ thuộc vào kịch bản, phạm vi bị ảnh hưởng, thời gian gián đoạn, mức độ hư hại, khả năng phục hồi và các điều kiện đã xác định trong mô hình. Không nên sử dụng một EF chung cho mọi loại sự cố của cùng một tài sản.

Trong cách dùng cổ điển, EF thường được biểu diễn từ 0% đến 100% giá trị tài sản bị tổn thất. Nếu mô hình cần tính cả chi phí gián tiếp hoặc tổn thất thứ cấp có thể vượt giá trị tài sản, cần mô tả và tính riêng các thành phần đó hoặc xây dựng mô hình loss magnitude mở rộng. Không nên ép mọi tổn thất vào EF bằng cách tùy tiện tăng AV hoặc bỏ qua các khoản chi phí thực tế.

## 3. Phân biệt SLE với ALE và các đại lượng khác

SLE là một lần tổn thất. Để ước tính tổn thất trong một khoảng thời gian, thường là một năm, cần kết hợp SLE với tần suất xảy ra.

| Đại lượng | Công thức hoặc ý nghĩa | Trả lời câu hỏi |
|---|---|---|
| AV | Giá trị tài sản theo phương pháp định giá | Tài sản hoặc hoạt động được định giá bao nhiêu? |
| EF | Tỷ lệ tổn thất trong một sự kiện | Một sự kiện làm mất bao nhiêu phần giá trị tài sản? |
| SLE | AV × EF | Một lần xảy ra sự kiện gây tổn thất ước tính bao nhiêu? |
| ARO (Annualized Rate of Occurrence) | Số lần xảy ra ước tính trong một năm | Sự kiện dự kiến xảy ra bao nhiêu lần mỗi năm? |
| ALE (Annualized Loss Expectancy) | SLE × ARO trong mô hình đơn giản | Tổn thất kỳ vọng quy đổi theo một năm là bao nhiêu? |

\[
ALE = SLE \times ARO
\]

Ví dụ, nếu SLE là 500 triệu đồng và ARO là 0,4 lần/năm thì:

\[
ALE = 500.000.000 \times 0,4 = 200.000.000\text{ đồng/năm}
\]

ARO = 0,4 không có nghĩa là sự kiện xảy ra đúng một lần sau mỗi 2,5 năm. Đây là tần suất trung bình kỳ vọng trong mô hình. Sự kiện thực tế có thể không xảy ra trong một năm hoặc xảy ra nhiều lần.

SLE và ALE cũng khác với mức tổn thất tối đa có thể xảy ra (maximum loss) hoặc mức tổn thất trong một phân vị xác suất cụ thể. Nếu tổ chức cần phân tích xác suất tổn thất vượt một ngưỡng, cần dùng phân phối tổn thất hoặc mô hình định lượng phù hợp thay vì chỉ dựa vào một giá trị SLE trung bình.

## 4. Xác định phạm vi và kịch bản trước khi tính SLE

Một con số SLE chỉ có ý nghĩa khi gắn với một kịch bản cụ thể. Trước khi tính, cần làm rõ:

1. **Tài sản hoặc dịch vụ:** hệ thống, dữ liệu, quy trình hay hoạt động nào chịu ảnh hưởng?
2. **Sự kiện:** điều gì xảy ra, chẳng hạn mất dữ liệu, truy cập trái phép, gián đoạn hoặc sai lệch giao dịch?
3. **Phạm vi:** bao nhiêu hệ thống, bản ghi, khách hàng, địa điểm hoặc quy trình bị ảnh hưởng?
4. **Thời lượng:** sự cố kéo dài bao lâu và ảnh hưởng trong khoảng thời gian nào?
5. **Điều kiện giả định:** có bản sao lưu, hệ thống thay thế, nhà cung cấp hỗ trợ hoặc khả năng vận hành thủ công nào được tính đến không?
6. **Loại tổn thất:** chi phí trực tiếp, gián đoạn hoạt động, nghĩa vụ pháp lý, hỗ trợ khách hàng hoặc tổn thất khác nào nằm trong phạm vi?
7. **Đơn vị tiền tệ và thời điểm định giá:** dùng VND hay ngoại tệ, giá trị tại thời điểm nào và có điều chỉnh lạm phát hoặc tỷ giá không?

Ví dụ, “mất dữ liệu” là mô tả quá rộng. Một kịch bản có thể cụ thể hơn: “Một lỗi triển khai làm hỏng cơ sở dữ liệu giao dịch của một dịch vụ trong 12 giờ, ảnh hưởng đến một nhóm giao dịch và yêu cầu khôi phục từ bản sao lưu”. Kịch bản khác là “kẻ tấn công trích xuất dữ liệu định danh của khách hàng”. Hai sự kiện có thể liên quan cùng một cơ sở dữ liệu nhưng có thành phần tổn thất và EF khác nhau.

## 5. Xác định giá trị tài sản (AV)

Định giá tài sản cần dựa trên mục đích đánh giá và tác động của kịch bản. Có thể sử dụng một hoặc nhiều cách tiếp cận, nhưng cần tránh cộng trùng.

### Các cách tiếp cận định giá

| Cách tiếp cận | Nội dung | Ví dụ |
|---|---|---|
| Chi phí thay thế | Chi phí mua, xây dựng, cấu hình hoặc khôi phục tài sản tương đương | Chi phí tái tạo máy chủ và cài đặt hệ thống |
| Giá trị dữ liệu/tài sản vô hình | Chi phí tái tạo dữ liệu, giá trị sở hữu trí tuệ hoặc thông tin quan trọng | Chi phí khôi phục dữ liệu khách hàng và xác minh tính toàn vẹn |
| Giá trị hoạt động | Giá trị mà tài sản tạo ra hoặc hỗ trợ cho hoạt động | Giá trị dịch vụ thanh toán trong thời gian vận hành |
| Tác động tài chính | Tổn thất doanh thu, chi phí phát sinh hoặc ảnh hưởng dòng tiền do tài sản không hoạt động | Lợi nhuận đóng góp bị mất trong thời gian gián đoạn |
| Giá trị theo phương pháp nội bộ | Mức định giá được tổ chức phê duyệt để so sánh và quản trị | Điểm quy đổi tài sản sang thang giá trị tiền tệ |

### Chọn AV phù hợp

Không phải lúc nào cũng có một giá trị AV duy nhất. Với dữ liệu khách hàng, giá trị mua sắm của máy chủ không phản ánh đầy đủ hậu quả nếu dữ liệu bị lộ. Với sự cố gián đoạn dịch vụ, giá trị hoạt động trong thời gian ngừng có thể quan trọng hơn giá mua phần cứng.

Một số câu hỏi giúp chọn AV:

- Tổn thất được đo là mất giá trị tài sản, chi phí khôi phục hay tổng tác động tài chính của sự kiện?
- Tài sản có thể thay thế hay tái tạo được không? Mất bao lâu và tốn bao nhiêu?
- Có phụ thuộc hoặc tài sản liên kết nào làm tác động lan rộng không?
- Giá trị đang dùng đã bao gồm chi phí gián đoạn hoặc nghĩa vụ thứ cấp chưa?
- Dữ liệu có đủ tin cậy và được cập nhật gần đây không?

Nếu AV được định nghĩa là giá trị của tài sản vật lý, các khoản chi phí pháp lý, thông báo và gián đoạn có thể cần được mô hình hóa riêng. Nếu AV đã là giá trị kinh tế tổng hợp của hoạt động, phải kiểm tra để không cộng lại các khoản đã nằm trong giá trị đó.

## 6. Ước tính Exposure Factor (EF)

EF thường được biểu diễn dưới dạng tỷ lệ phần trăm của AV bị mất trong một sự kiện. Có thể ước tính bằng cách xem xét mức hư hại hoặc phạm vi ảnh hưởng của kịch bản.

\[
EF = \frac{SLE}{AV}
\]

Nếu AV là 1 tỷ đồng và tổn thất ước tính cho một lần xảy ra là 300 triệu đồng thì EF = 30%.

### Yếu tố ảnh hưởng đến EF

- Tỷ lệ tài sản hoặc dữ liệu bị ảnh hưởng.
- Mức độ hư hại, mất mát hoặc sai lệch.
- Khả năng phục hồi và mức độ đầy đủ của bản sao lưu.
- Thời gian gián đoạn và khả năng vận hành thay thế.
- Số lượng khách hàng, giao dịch hoặc đơn vị chịu ảnh hưởng.
- Mức độ lan truyền từ hệ thống ban đầu sang hệ thống phụ thuộc.
- Chi phí khôi phục và thay thế trong phạm vi định nghĩa AV.

### Nguồn dữ liệu để ước tính EF

| Nguồn | Cách sử dụng | Lưu ý |
|---|---|---|
| Sự cố lịch sử | So sánh phạm vi và tỷ lệ thiệt hại của sự kiện tương tự | Cần điều chỉnh nếu quy mô, công nghệ hoặc bối cảnh khác |
| Kết quả diễn tập/kiểm thử | Ước tính thời gian khôi phục và phần tài sản có thể bị ảnh hưởng | Kết quả thử nghiệm có thể không phản ánh mọi tình huống thực tế |
| Ý kiến chuyên gia | Ước tính phạm vi và hậu quả khi thiếu dữ liệu lịch sử | Ghi rõ giả định, người tham gia và mức độ bất định |
| Dữ liệu ngành/nhà cung cấp | Tham khảo mức tổn thất hoặc thời gian gián đoạn của tình huống tương tự | Không áp dụng máy móc cho tổ chức có quy mô khác |
| Phân tích kịch bản | Xây dựng trường hợp thấp, cơ sở và cao | Nêu điều kiện khiến mỗi trường hợp xảy ra |

Không nên chọn EF chỉ vì muốn SLE khớp với ngân sách hoặc khẩu vị rủi ro. EF phải phản ánh phạm vi và hậu quả hợp lý của kịch bản, với căn cứ có thể kiểm tra.

## 7. Các thành phần tổn thất có thể đưa vào mô hình

Trong thực tế, tổn thất một sự kiện có thể gồm nhiều khoản. Tổ chức nên xác định khoản nào nằm trong định nghĩa SLE và cách tính để tránh bỏ sót hoặc đếm hai lần.

| Thành phần | Ví dụ | Cách xem xét |
|---|---|---|
| Ứng phó sự cố | Điều tra, phân tích pháp chứng, thuê chuyên gia và cô lập hệ thống | Tính chi phí trực tiếp của nhân sự hoặc nhà cung cấp |
| Khôi phục công nghệ | Khôi phục dữ liệu, cài đặt lại, thay thế thiết bị và kiểm thử | Xác định phạm vi và chi phí thực tế cần thiết |
| Gián đoạn hoạt động | Mất lợi nhuận đóng góp, năng suất giảm hoặc xử lý thủ công | Dùng thời lượng gián đoạn và giá trị hoạt động bị ảnh hưởng; tránh cộng trùng doanh thu với lợi nhuận |
| Pháp lý và tuân thủ | Tư vấn pháp lý, điều tra, nghĩa vụ thông báo và chi phí xử lý yêu cầu | Chỉ đưa khoản có căn cứ và phù hợp nghĩa vụ áp dụng |
| Hỗ trợ khách hàng | Tổng đài, thông báo, giám sát gian lận, cấp lại thông tin xác thực | Ước tính theo số lượng người bị ảnh hưởng và chi phí đơn vị |
| Hợp đồng và bên thứ ba | Bồi thường, vi phạm SLA hoặc chi phí nhà cung cấp | Xem điều khoản, giới hạn trách nhiệm và khả năng thu hồi |
| Tổn thất dữ liệu/tài sản | Tái tạo dữ liệu, thay thế tài sản hoặc phục hồi nội dung | Phân biệt chi phí tái tạo với giá trị hoạt động đã tính ở khoản khác |
| Uy tín và khách hàng | Mất khách hàng, giảm giao dịch hoặc chi phí khôi phục niềm tin | Chỉ lượng hóa khi có mô hình và dữ liệu; tránh gán số tùy ý |

Một số khoản như thiệt hại uy tín hoặc mất cơ hội kinh doanh khó lượng hóa chính xác. Có thể trình bày thành khoảng ước tính, phân tích riêng hoặc ghi nhận định tính thay vì tạo ra con số có vẻ chính xác nhưng không có căn cứ.

## 8. Quy trình tính SLE

Có thể sử dụng quy trình bảy bước sau:

### Bước 1: Chọn kịch bản và phạm vi

Xác định tài sản, sự kiện, đối tượng bị ảnh hưởng, thời lượng và điều kiện giả định. Bảo đảm kịch bản đủ cụ thể để có thể ước tính tổn thất.

### Bước 2: Xác định phương pháp định giá AV

Chọn giá trị thay thế, giá trị hoạt động, giá trị dữ liệu hoặc phương pháp nội bộ. Ghi rõ đơn vị tiền tệ, thời điểm định giá và các thành phần đã bao gồm.

### Bước 3: Ước tính EF

Ước tính tỷ lệ tổn thất cho một sự kiện dựa trên phạm vi ảnh hưởng, mức hư hại, dữ liệu lịch sử, diễn tập hoặc ý kiến chuyên gia. Nêu căn cứ và giả định.

### Bước 4: Tính SLE

Nhân AV với EF theo công thức đã chọn. Kiểm tra đơn vị, tỷ lệ phần trăm và phép tính.

### Bước 5: Kiểm tra các khoản tổn thất

Đối chiếu với chi phí ứng phó, khôi phục, gián đoạn, pháp lý và các khoản khác trong phạm vi. Kiểm tra xem có khoản bị bỏ sót hoặc tính trùng không.

### Bước 6: Phân tích bất định

Xác định khoảng thấp/cơ sở/cao hoặc phân phối phù hợp. Kiểm tra yếu tố nào làm SLE thay đổi nhiều nhất và dữ liệu nào cần cải thiện.

### Bước 7: Lưu kết quả và sử dụng trong quyết định

Ghi AV, EF, SLE, nguồn dữ liệu, giả định, người xác nhận và ngày đánh giá. Dùng SLE cùng ARO, khẩu vị rủi ro và chi phí kiểm soát khi phân tích phương án xử lý.

## 9. Ví dụ tính SLE: sự cố lộ dữ liệu khách hàng

Một doanh nghiệp cung cấp dịch vụ trực tuyến lưu dữ liệu khách hàng trong một nền tảng nghiệp vụ. Nhóm đánh giá chọn kịch bản một lần truy cập trái phép làm lộ một phần dữ liệu khách hàng. Để minh họa, tổ chức xác định giá trị tài sản và hoạt động chịu ảnh hưởng là 5 tỷ đồng. Nhóm ước tính một sự kiện trong kịch bản này gây mất 20% giá trị đó.

\[
AV = 5.000.000.000\text{ đồng}
\]

\[
EF = 20\% = 0,20
\]

\[
SLE = 5.000.000.000 \times 0,20 = 1.000.000.000\text{ đồng}
\]

**Kết quả minh họa:** SLE được ước tính là **1 tỷ đồng cho một lần xảy ra** theo các giả định đã nêu.

Để kiểm tra tính hợp lý, nhóm có thể phân tích các thành phần tổn thất tương ứng:

| Thành phần | Ước tính minh họa |
|---|---:|
| Điều tra và ứng phó sự cố | 150.000.000 đồng |
| Khôi phục hệ thống và xác minh dữ liệu | 200.000.000 đồng |
| Gián đoạn hoạt động và xử lý thủ công | 250.000.000 đồng |
| Tư vấn pháp lý, thông báo và hỗ trợ khách hàng | 180.000.000 đồng |
| Chi phí hợp đồng và xử lý phát sinh khác | 220.000.000 đồng |
| **Tổng** | **1.000.000.000 đồng** |

Bảng chi phí là cách kiểm tra chéo cho mô hình minh họa. Trong một mô hình thực tế, cần xác nhận các khoản này có nằm trong định nghĩa AV/EF hay không để không cộng trùng. Các con số không phải mức chuẩn cho mọi vụ lộ dữ liệu.

## 10. Phân tích kịch bản thấp, cơ sở và cao

Một giá trị SLE duy nhất có thể che giấu bất định. Khi dữ liệu chưa đầy đủ hoặc phạm vi sự kiện thay đổi đáng kể, nên xây dựng nhiều kịch bản.

Giả sử AV được định giá là 5 tỷ đồng:

| Kịch bản | EF giả định | SLE | Điều kiện minh họa |
|---|---:|---:|---|
| Thấp | 5% | 250.000.000 đồng | Phạm vi dữ liệu nhỏ, phát hiện sớm và khôi phục nhanh trong phạm vi giả định |
| Cơ sở | 20% | 1.000.000.000 đồng | Một phần dữ liệu và hoạt động bị ảnh hưởng, cần điều tra và hỗ trợ khách hàng |
| Cao | 40% | 2.000.000.000 đồng | Phạm vi lớn hơn, thời gian xử lý kéo dài và có thêm chi phí phát sinh |

Các kịch bản cần có điều kiện rõ ràng, không chỉ thay đổi phần trăm để tạo ba con số. Nếu tổ chức có đủ dữ liệu, có thể gán xác suất cho từng kịch bản và tính giá trị tổn thất kỳ vọng theo phân phối. Nếu chưa có căn cứ xác suất, nên trình bày khoảng ước tính và nêu giới hạn.

## 11. Dùng SLE để hỗ trợ quyết định kiểm soát

SLE có thể giúp so sánh phương án kiểm soát, nhưng không đủ để quyết định đầu tư nếu đứng riêng. Tổ chức cần kết hợp tần suất xảy ra, hiệu lực kiểm soát, chi phí triển khai, chi phí duy trì và mức rủi ro còn lại.

Ví dụ, SLE của một kịch bản là 1 tỷ đồng. Tổ chức ước tính ARO là 0,3 lần/năm, nên ALE trong mô hình đơn giản là:

\[
ALE = 1.000.000.000 \times 0,3 = 300.000.000\text{ đồng/năm}
\]

Một biện pháp kiểm soát dự kiến giảm mức tổn thất hoặc tần suất, nhưng cần làm rõ nó tác động đến yếu tố nào:

- Nếu biện pháp giảm phạm vi thiệt hại trong mỗi sự kiện, EF và SLE có thể giảm.
- Nếu biện pháp chủ yếu ngăn sự kiện xảy ra, ARO có thể giảm.
- Nếu biện pháp giúp phát hiện sớm, nó có thể làm giảm EF, ARO hoặc cả hai tùy kịch bản và bằng chứng.

Không nên tự động giảm SLE chỉ vì đã mua hoặc triển khai một công cụ. Cần có cơ sở cho thấy kiểm soát thực sự thay đổi phạm vi tổn thất của sự kiện.

### So sánh lợi ích và chi phí

Một cách phân tích đơn giản là ước tính phần tổn thất kỳ vọng được giảm trong một năm rồi so sánh với chi phí kiểm soát hằng năm. Chỉ số Return on Security Investment (ROSI) có thể được sử dụng như một góc nhìn:

\[
ROSI = \frac{\text{Tổn thất kỳ vọng giảm được} - \text{Chi phí kiểm soát}}{\text{Chi phí kiểm soát}} \times 100\%
\]

Ví dụ minh họa: nếu biện pháp được ước tính làm giảm ALE 120 triệu đồng/năm và có tổng chi phí 80 triệu đồng/năm thì:

\[
ROSI = \frac{120 - 80}{80} \times 100\% = 50\%
\]

Đây chỉ là mô hình hỗ trợ quyết định. Cần tính chi phí vòng đời, chi phí triển khai ban đầu, tác động đến vận hành, bất định của ước tính và các nghĩa vụ bắt buộc. Một kiểm soát có ROSI tài chính thấp vẫn có thể cần thiết để đáp ứng yêu cầu pháp lý, hợp đồng hoặc khẩu vị rủi ro.

## 12. Các giới hạn và sai lệch thường gặp

- **Nhầm SLE với ALE:** SLE là tổn thất một lần; ALE cần thêm tần suất xảy ra trong năm.
- **Định giá AV theo giá mua duy nhất:** bỏ qua giá trị hoạt động, dữ liệu, chi phí tái tạo hoặc tác động đến khách hàng.
- **Dùng EF chung cho mọi sự cố:** mỗi kịch bản có phạm vi và hậu quả khác nhau.
- **Không định nghĩa phạm vi tổn thất:** người đánh giá không rõ có tính gián đoạn, pháp lý, hỗ trợ khách hàng hoặc tổn thất thứ cấp hay không.
- **Đếm trùng chi phí:** cộng cả doanh thu và lợi nhuận mất đi từ cùng một hoạt động hoặc tính lại khoản đã nằm trong AV.
- **Dùng số liệu không có nguồn:** chọn tỷ lệ phần trăm theo cảm tính hoặc sao chép số liệu của tổ chức khác.
- **Tạo độ chính xác giả:** trình bày SLE đến từng đồng dù AV và EF chỉ là ước tính rộng.
- **Bỏ qua bất định:** không xem xét kịch bản thấp/cơ sở/cao hoặc yếu tố nhạy cảm.
- **Coi bảo hiểm là loại bỏ toàn bộ tổn thất:** khoản bồi thường có thể có điều kiện, giới hạn, mức khấu trừ và thời gian chi trả; cần phân biệt tổn thất gộp với tổn thất ròng sau thu hồi.
- **Cho rằng kiểm soát đã triển khai chắc chắn làm giảm SLE:** cần bằng chứng về phạm vi và hiệu lực thực tế.
- **Dùng SLE một mình để ưu tiên:** cần kết hợp likelihood/frequency, tác động phi tài chính, nghĩa vụ và khẩu vị rủi ro.

## 13. Bằng chứng và hồ sơ cần lưu

Để SLE có thể được kiểm tra và cập nhật, hồ sơ nên lưu:

- Mã và mô tả kịch bản rủi ro, tài sản và phạm vi đánh giá.
- Định nghĩa AV, phương pháp định giá, đơn vị tiền tệ và thời điểm định giá.
- EF, căn cứ ước tính, nguồn dữ liệu và điều kiện của từng kịch bản.
- Công thức, phép tính và kết quả SLE.
- Các khoản tổn thất thành phần và cách tránh tính trùng.
- Các giả định, giới hạn, mức độ tin cậy và phân tích độ nhạy.
- Người lập, người rà soát, chủ sở hữu rủi ro và ngày phê duyệt.
- Liên kết đến dữ liệu sự cố, báo cáo tài chính, kết quả diễn tập hoặc tài liệu nhà cung cấp có liên quan.
- Lịch sử cập nhật khi tài sản, quy mô hoạt động hoặc bối cảnh rủi ro thay đổi.

Thông tin tài chính, dữ liệu khách hàng và chi tiết sự cố cần được phân loại và bảo vệ theo chính sách của tổ chức. Chỉ chia sẻ cho người có nhu cầu hợp lệ và lưu theo thời hạn áp dụng.

## 14. Rà soát và cập nhật SLE

SLE cần được xem xét lại khi có thay đổi đáng kể, chẳng hạn:

- Giá trị tài sản hoặc quy mô dịch vụ thay đổi.
- Số lượng khách hàng, giao dịch hoặc dữ liệu tăng đáng kể.
- Kiến trúc, nhà cung cấp hoặc phạm vi tích hợp thay đổi.
- Có sự cố mới cung cấp dữ liệu thực tế về chi phí và phạm vi tổn thất.
- Khả năng phục hồi, thời gian gián đoạn hoặc phương án thay thế thay đổi.
- Nghĩa vụ pháp lý, hợp đồng hoặc phương pháp định giá được cập nhật.
- Phát hiện trước đây đã bỏ sót hoặc tính trùng các khoản tổn thất.

Khi cập nhật, cần lưu phiên bản cũ, lý do thay đổi và ảnh hưởng đến kết quả. Nếu chỉ ARO thay đổi mà AV và EF của kịch bản không đổi, ALE có thể thay đổi trong khi SLE giữ nguyên. Nếu phạm vi hoặc hậu quả của một sự kiện thay đổi, cần đánh giá lại EF và SLE.

## 15. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong ước tính SLE |
|---|---|
| Chủ sở hữu tài sản/dịch vụ | Cung cấp bối cảnh, giá trị hoạt động, phạm vi và hậu quả nghiệp vụ |
| Chủ sở hữu rủi ro | Xác nhận kịch bản, giả định, kết quả và kế hoạch xử lý trong phạm vi trách nhiệm |
| Tài chính/kế toán | Hỗ trợ định giá, kiểm tra khoản chi phí, doanh thu, lợi nhuận và nguy cơ tính trùng |
| Công nghệ/vận hành | Cung cấp dữ liệu về kiến trúc, khôi phục, gián đoạn, thay thế và chi phí kỹ thuật |
| An toàn thông tin/ứng phó sự cố | Cung cấp thông tin về phạm vi sự cố, điều tra, khắc phục và tác động an ninh |
| Risk/GRC | Duy trì phương pháp, kiểm tra tính nhất quán, giả định và khả năng so sánh |
| Pháp chế/tuân thủ | Tư vấn nghĩa vụ, chi phí pháp lý và yêu cầu thông báo liên quan |
| Ban điều hành/người có thẩm quyền | Xem xét mức rủi ro, khẩu vị, phương án và nguồn lực cần thiết |

Việc ước tính thường cần phối hợp liên chức năng. Không nên để một nhóm kỹ thuật tự quyết định toàn bộ giá trị kinh tế nếu không có dữ liệu nghiệp vụ và tài chính. Tương tự, bộ phận tài chính không nên ước tính phạm vi sự cố kỹ thuật khi thiếu đầu vào từ nhóm chuyên môn.

## 16. Liên hệ với các khung và phương pháp

SLE là một kỹ thuật định lượng thường được sử dụng trong các phương pháp phân tích rủi ro, nhưng không phải công thức bắt buộc duy nhất trong mọi tiêu chuẩn.

- **Phân tích rủi ro định lượng kiểu cổ điển:** dùng AV, EF, SLE, ARO và ALE để mô hình hóa tổn thất tài chính theo kịch bản.
- **ISO/IEC 27005:** cung cấp hướng dẫn quản lý rủi ro an toàn thông tin. Tổ chức có thể dùng ước tính SLE như một đầu vào định lượng cho phân tích tác động và quyết định xử lý khi phù hợp.
- **NIST SP 800-30:** hướng dẫn đánh giá rủi ro dựa trên mối đe dọa, điểm yếu, khả năng xảy ra và tác động. SLE có thể bổ sung góc nhìn tài chính cho phần tác động.
- **NIST Cybersecurity Framework 2.0:** hỗ trợ quản trị và ưu tiên rủi ro theo mục tiêu, bối cảnh và hồ sơ rủi ro; kết quả định lượng có thể hỗ trợ quyết định nguồn lực.
- **FAIR (Factor Analysis of Information Risk):** là phương pháp phân tích rủi ro thông tin định lượng với cấu trúc và thuật ngữ riêng về tần suất sự kiện và độ lớn tổn thất. Khi sử dụng FAIR, không nên đồng nhất máy móc mọi đại lượng của FAIR với AV, EF hoặc SLE trong mô hình cổ điển.

Tổ chức cần ghi rõ phương pháp đang dùng, định nghĩa các biến và cách chuyển đổi giữa mô hình. Điều này giúp tránh so sánh những con số có cùng tên nhưng được tính từ phạm vi hoặc giả định khác nhau.

## Kết luận

Single Loss Expectancy là ước tính tổn thất tài chính cho một lần xảy ra của một kịch bản. Trong mô hình cổ điển, SLE được tính bằng Asset Value nhân Exposure Factor. Chất lượng kết quả phụ thuộc vào cách xác định tài sản, phạm vi sự kiện, phương pháp định giá, tỷ lệ tổn thất và các khoản chi phí được đưa vào mô hình.

SLE cần được phân biệt với ARO và ALE: SLE mô tả tổn thất một lần, còn ALE kết hợp SLE với tần suất xảy ra để ước tính tổn thất theo năm. Khi sử dụng trong quyết định governance, tổ chức cần ghi rõ giả định, nguồn dữ liệu, bất định, trách nhiệm và bằng chứng; đồng thời kết hợp SLE với khẩu vị rủi ro, nghĩa vụ và chi phí kiểm soát thay vì dùng một con số đơn lẻ làm căn cứ duy nhất.
