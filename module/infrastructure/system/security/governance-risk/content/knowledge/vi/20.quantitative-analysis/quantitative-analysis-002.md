# Frequency và magnitude: đo tần suất sự kiện và quy mô tổn thất

Phân tích rủi ro định lượng chuyển các kịch bản rủi ro thành những ước lượng có thể biểu diễn bằng số. Hai thành phần quan trọng là **frequency** và **magnitude**. Frequency cho biết một sự kiện rủi ro có thể xảy ra bao nhiêu lần trong một khoảng thời gian hoặc trên một số cơ hội nhất định. Magnitude cho biết tổn thất có thể lớn đến đâu mỗi khi sự kiện xảy ra.

Kết hợp hai thành phần này giúp tổ chức ước lượng tổn thất kỳ vọng, so sánh kịch bản, xem xét hiệu quả biện pháp kiểm soát và giải thích nhu cầu ngân sách. Trong quản trị rủi ro an toàn thông tin, cách tiếp cận này hỗ trợ quyết định về bảo vệ dữ liệu, duy trì dịch vụ, quản lý nhà cung cấp và phân bổ nguồn lực. Kết quả vẫn là ước lượng dựa trên dữ liệu và giả định; con số không loại bỏ được bất định của sự kiện tương lai.

## 1. Frequency và magnitude là gì?

### Frequency – tần suất xảy ra

Frequency mô tả số lần một sự kiện được kỳ vọng xảy ra trong một khoảng thời gian hoặc trong một số cơ hội xác định. Có thể biểu diễn dưới dạng:

- Số sự kiện trong một năm, chẳng hạn trung bình 2 lần gián đoạn dịch vụ mỗi năm.
- Số sự kiện trên một đơn vị hoạt động, chẳng hạn 3 lần gửi nhầm trên 100.000 giao dịch.
- Xác suất có ít nhất một sự kiện trong một kỳ, chẳng hạn xác suất xảy ra ít nhất một lần trong 12 tháng; đây là đại lượng liên quan thường được báo cáo cùng frequency, không phải frequency.

Ba cách biểu diễn này có liên hệ nhưng không giống nhau. “2 sự kiện mỗi năm” là tần suất trung bình; “xác suất có ít nhất một sự kiện trong năm” là một xác suất, không phải tần suất. Khi tính toán, cần ghi rõ đang dùng số lần kỳ vọng, tỷ lệ trên cơ hội hay xác suất.

### Magnitude – quy mô tổn thất

Magnitude mô tả mức tổn thất khi một sự kiện xảy ra. Tùy kịch bản, tổn thất có thể bao gồm chi phí ứng phó, điều tra, khôi phục, gián đoạn hoạt động, thay thế tài sản, nghĩa vụ hợp đồng, chi phí pháp lý, thông báo khách hàng và tổn thất doanh thu.

Magnitude thường được biểu diễn bằng tiền, thời gian gián đoạn, số lượng hồ sơ bị ảnh hưởng hoặc một chỉ tiêu định lượng phù hợp. Với phân tích tài chính, tổ chức có thể quy đổi các hậu quả có thể ước lượng thành tiền, nhưng cần ghi rõ giả định và tránh cộng trùng cùng một khoản tổn thất.

Frequency và magnitude trả lời hai câu hỏi khác nhau. Một sự kiện có thể xảy ra thường xuyên nhưng gây tổn thất nhỏ; một sự kiện khác có thể rất hiếm nhưng gây thiệt hại lớn. Chỉ nhìn vào một thành phần sẽ làm bức tranh rủi ro thiếu cân đối.

## 2. Xác định chính xác sự kiện trước khi đếm

Mọi phép tính đều phụ thuộc vào định nghĩa sự kiện. Nếu nhóm đếm những việc khác nhau dưới cùng một tên, tần suất sẽ không còn ý nghĩa.

Ví dụ, “sự cố email” có thể gồm thư gửi chậm vài phút, thư bị gửi sai người nhận, dịch vụ email ngừng hoạt động hoặc tài khoản bị chiếm đoạt. Những sự kiện này có nguyên nhân, mức độ và hậu quả khác nhau. Nên xác định từng sự kiện theo cách có thể nhận biết và ghi nhận nhất quán.

Một mô tả sự kiện nên nêu:

- Hành động hoặc trạng thái được tính là một lần xảy ra.
- Tài sản, quy trình, dịch vụ hoặc nhóm người dùng liên quan.
- Điều kiện bắt đầu và kết thúc sự kiện.
- Ngưỡng để phân biệt sự kiện đáng ghi nhận với cảnh báo hoặc hoạt động nền.
- Quy tắc xử lý các sự kiện kéo dài, lặp lại hoặc có nhiều cảnh báo liên quan.

Ví dụ: “Một lần gián đoạn được tính khi dịch vụ xác thực không thể xử lý yêu cầu đăng nhập của người dùng hợp lệ liên tục từ 15 phút trở lên và ảnh hưởng đến môi trường sản xuất.” Với định nghĩa này, nhiều cảnh báo trong cùng một đợt gián đoạn có thể được tính là một sự kiện, thay vì đếm từng cảnh báo thành nhiều lần.

Việc đếm sự kiện cần nhất quán giữa các kỳ. Nếu tổ chức thay đổi ngưỡng ghi nhận hoặc cách gom nhóm sự cố, phải ghi lại thay đổi đó trước khi so sánh số liệu lịch sử.

## 3. Đo frequency bằng dữ liệu

### Tần suất quan sát được

Một cách đơn giản là đếm số sự kiện trong khoảng thời gian đã biết:

\[
\text{Frequency} = \frac{\text{Số sự kiện quan sát được}}{\text{Thời gian quan sát}}
\]

Giả sử tổ chức ghi nhận 6 lần gián đoạn dịch vụ xác thực trong 3 năm. Tần suất quan sát trung bình là:

\[
\frac{6}{3} = 2\text{ sự kiện/năm}
\]

Con số 2 sự kiện/năm là trung bình lịch sử trong giai đoạn quan sát. Nó không bảo đảm năm tới sẽ có đúng 2 lần. Một năm có thể không có sự kiện nào, năm khác có thể có nhiều sự kiện.

### Tỷ lệ trên số cơ hội

Với hoạt động lặp lại, nên xem xét số sự kiện so với số cơ hội phát sinh. Ví dụ, nếu có 12 lần gửi nhầm trong 400.000 lượt gửi dữ liệu, tỷ lệ quan sát là:

\[
\frac{12}{400.000} = 0{,}00003 = 0{,}003\%
\]

Tỷ lệ trên cơ hội giúp so sánh các giai đoạn có quy mô hoạt động khác nhau. Nếu năm sau số lượt gửi tăng gấp đôi, số sự kiện có thể tăng dù tỷ lệ không đổi. Vì vậy, khi báo cáo cần giữ cả tử số và mẫu số.

### Annualized Rate of Occurrence (ARO)

Trong một số phương pháp phân tích rủi ro, **ARO** là số lần xảy ra ước tính trong một năm. ARO là tần suất năm hóa, không phải xác suất. Nếu dữ liệu cho thấy trung bình 1,5 sự kiện mỗi năm, ARO có thể được ước lượng là 1,5.

Với dữ liệu theo cơ hội, có thể ước lượng số lần trong năm bằng cách kết hợp tỷ lệ sự kiện trên cơ hội với số cơ hội dự kiến trong năm. Ví dụ, nếu tỷ lệ gửi nhầm là 0,003% và dự kiến có 500.000 lượt gửi trong năm, số sự kiện kỳ vọng là:

\[
0{,}00003 \times 500.000 = 15\text{ sự kiện/năm}
\]

Phép tính này giả định tỷ lệ trong tương lai tương tự tỷ lệ quan sát và số lượt gửi dự kiến hợp lý. Nếu quy trình, công cụ, người dùng hoặc kiểm soát thay đổi, cần điều chỉnh giả định.

## 4. Frequency không đồng nghĩa với xác suất

Frequency và xác suất thường bị dùng thay thế cho nhau, dẫn đến sai lệch khi diễn giải. Frequency là số lần trung bình trong một đơn vị thời gian hoặc tỷ lệ trên cơ hội; xác suất mô tả khả năng một sự kiện xảy ra trong một kỳ.

Trong một mô hình Poisson đơn giản, nếu sự kiện xuất hiện độc lập với tốc độ trung bình ổn định \(\lambda\) lần mỗi năm, xác suất có ít nhất một sự kiện trong một năm là:

\[
P(N \geq 1) = 1 - e^{-\lambda}
\]

Nếu \(\lambda = 2\) sự kiện/năm, xác suất có ít nhất một sự kiện trong năm là:

\[
1 - e^{-2} \approx 86{,}5\%
\]

Điều này không có nghĩa frequency bằng 86,5%. Frequency vẫn là 2 sự kiện/năm; 86,5% là xác suất có ít nhất một sự kiện theo các giả định của mô hình Poisson.

Mô hình Poisson có thể hữu ích khi sự kiện xảy ra tương đối độc lập và tốc độ trung bình không đổi trong kỳ. Nếu sự kiện tập trung thành đợt, phụ thuộc vào chiến dịch tấn công, thay đổi theo mùa hoặc có nguyên nhân chung, giả định này có thể không phù hợp. Khi đó, cần mô hình khác hoặc dùng phân tích kịch bản có giải thích rõ.

## 5. Ước lượng magnitude cho mỗi sự kiện

Magnitude cần phản ánh hậu quả có thể đo lường của một lần xảy ra. Trước khi tính, hãy xác định góc nhìn tổn thất: tổn thất gộp của tổ chức, tổn thất ròng sau thu hồi, hay chi phí trực tiếp của một bộ phận. Không nên trộn các góc nhìn trong cùng một phép tính.

Các nhóm tổn thất thường được xem xét gồm:

| Nhóm tổn thất | Ví dụ trong an toàn thông tin |
|---|---|
| Ứng phó và điều tra | Nhân sự xử lý sự cố, chuyên gia pháp chứng, tư vấn và thu thập bằng chứng. |
| Khôi phục và thay thế | Khôi phục dữ liệu, cài đặt lại hệ thống, thay thiết bị, tái cấu hình và kiểm thử. |
| Gián đoạn hoạt động | Doanh thu bị mất, năng suất giảm, đơn hàng chậm hoặc chi phí vận hành thay thế. |
| Pháp lý và tuân thủ | Tư vấn pháp lý, thông báo theo nghĩa vụ, xử lý khiếu nại hoặc chi phí giải quyết tranh chấp. |
| Khách hàng và đối tác | Hỗ trợ khách hàng, cấp lại thông tin xác thực, xử lý giao dịch và thực hiện cam kết dịch vụ. |
| Gian lận hoặc thất thoát tài sản | Giao dịch trái phép, chuyển tiền sai, mất thiết bị hoặc tài sản thông tin. |
| Tác động dài hạn | Khách hàng rời bỏ, chi phí thu hút khách hàng thay thế hoặc giảm doanh thu trong tương lai. |

Không phải mọi nhóm tổn thất đều áp dụng cho mọi kịch bản. Ví dụ, một sự cố gián đoạn ngắn có thể tạo chi phí làm thêm giờ và doanh thu mất đi, nhưng không nhất thiết gây chi phí thông báo dữ liệu cá nhân. Chỉ đưa vào phép tính những khoản có mối liên hệ hợp lý với kịch bản.

### Tổn thất trực tiếp và gián tiếp

Tổn thất trực tiếp phát sinh gần với thời điểm sự kiện, chẳng hạn chi phí thuê chuyên gia ứng phó hoặc thay thế thiết bị. Tổn thất gián tiếp có thể xuất hiện sau đó, như giảm doanh thu, khách hàng rời bỏ hoặc chi phí khắc phục kéo dài.

Tổn thất gián tiếp thường khó ước lượng hơn. Cần ghi rõ phương pháp, khoảng thời gian và giả định. Ví dụ, doanh thu bị mất trong thời gian gián đoạn không đồng nghĩa với toàn bộ doanh thu lẽ ra phát sinh; một phần giao dịch có thể được thực hiện bù sau khi dịch vụ khôi phục.

### Tổn thất gộp và tổn thất ròng

Tổn thất gộp (gross loss) là tổng tổn thất trước khi tính khoản thu hồi hoặc bồi hoàn. Tổn thất ròng (net loss) là phần còn lại sau các khoản thu hồi được xác nhận và có thể thực hiện, chẳng hạn bồi thường bảo hiểm hoặc khoản bồi hoàn theo hợp đồng.

Không nên trừ một khoản bảo hiểm hoặc bồi hoàn chỉ vì hợp đồng có điều khoản đó. Cần xem phạm vi bảo hiểm, mức khấu trừ, giới hạn, điều kiện loại trừ, thời gian giải quyết và khả năng thu hồi thực tế. Nên báo cáo riêng tổn thất gộp và khoản thu hồi dự kiến hoặc đã xác nhận để người ra quyết định hiểu mức phụ thuộc vào bên thứ ba.

## 6. Ước lượng Single Loss Expectancy (SLE)

**SLE (Single Loss Expectancy)** là tổn thất ước tính cho một lần xảy ra của sự kiện. Trong mô hình đơn giản, SLE có thể là mức tổn thất trung bình mỗi lần hoặc một giá trị đại diện đã được tổ chức lựa chọn.

Ví dụ, một lần gián đoạn hệ thống xử lý giao dịch có thể tạo ra các khoản:

| Khoản tổn thất | Ước lượng |
|---|---:|
| Ứng phó và điều tra | 25 triệu đồng |
| Làm thêm giờ và vận hành thủ công | 15 triệu đồng |
| Giao dịch bị trì hoãn hoặc mất | 90 triệu đồng |
| Hỗ trợ khách hàng và khắc phục | 30 triệu đồng |
| **Tổng tổn thất gộp** | **160 triệu đồng** |

Nếu ước lượng 20 triệu đồng có thể được thu hồi qua bồi hoàn hợp đồng, tổn thất ròng dự kiến là 140 triệu đồng. Khi sử dụng số liệu, cần ghi rõ đây là ước lượng, căn cứ và điều kiện thu hồi. Trong ví dụ tiếp theo, giả sử tổ chức dùng SLE gộp 160 triệu đồng để tính mức tổn thất trước thu hồi.

SLE có thể được ước lượng từ hóa đơn và chi phí sự cố đã xảy ra, báo cáo thời gian gián đoạn, dữ liệu giao dịch, chi phí nhân sự, mức phạt hợp đồng, khảo sát chuyên gia hoặc mô hình tác động nghiệp vụ. Với dữ liệu ít, nên ghi một khoảng thấp – cơ sở – cao thay vì chỉ đưa một con số có vẻ chính xác.

## 7. Kết hợp frequency và magnitude để tính tổn thất kỳ vọng

Một cách ước lượng phổ biến là **ALE (Annualized Loss Expectancy)** – tổn thất kỳ vọng hằng năm. Công thức đơn giản:

\[
\text{ALE} = \text{ARO} \times \text{SLE}
\]

Trong đó:

- **ARO (Annualized Rate of Occurrence):** số lần xảy ra ước tính trong một năm.
- **SLE (Single Loss Expectancy):** tổn thất ước tính cho một lần xảy ra.
- **ALE (Annualized Loss Expectancy):** tổn thất kỳ vọng trong một năm theo các giả định đã chọn.

Giả sử một dịch vụ xác thực có ARO bằng 2 sự kiện gián đoạn mỗi năm và SLE trung bình là 160 triệu đồng mỗi sự kiện. Khi đó:

\[
\text{ALE} = 2 \times 160.000.000 = 320.000.000\text{ đồng/năm}
\]

ALE 320 triệu đồng/năm là mức tổn thất kỳ vọng theo mô hình. Nó không có nghĩa tổ chức chắc chắn mất đúng 320 triệu đồng trong năm tới. Tổ chức có thể không gặp sự kiện, gặp một sự kiện hoặc gặp nhiều sự kiện; magnitude của từng sự kiện cũng có thể khác nhau.

Nếu tổ chức muốn dùng tổn thất ròng, phải dùng nhất quán SLE ròng và làm rõ giả định về thu hồi. Không được nhân ARO với SLE gộp rồi trừ một khoản thu hồi không liên quan hoặc chưa được xác minh ở bước sau mà không giải thích.

## 8. Frequency và magnitude thường là phân bố

Trong thực tế, tần suất và quy mô tổn thất hiếm khi cố định. Một năm có thể có nhiều sự kiện hơn trung bình; một sự cố có thể gây thiệt hại nhỏ, trong khi một sự cố khác cùng loại gây tổn thất lớn hơn nhiều.

### Phân bố frequency

Thay vì chỉ dùng một con số trung bình, tổ chức có thể xem xét các khả năng về số sự kiện trong năm:

| Số sự kiện trong năm | Khả năng minh họa |
|---:|---|
| 0 | 25% |
| 1 | 35% |
| 2 | 25% |
| 3 | 10% |
| 4 hoặc nhiều hơn | 5% |

Bảng này là ví dụ giả định. Nó cho thấy số sự kiện trong năm có thể dao động và có một xác suất nhỏ xảy ra nhiều lần. Khi xây dựng phân bố thực tế, cần dùng dữ liệu lịch sử phù hợp hoặc mô hình có giả định được giải thích.

### Phân bố magnitude

Magnitude cũng có thể được mô tả bằng nhiều mức tổn thất. Ví dụ, với một lần gián đoạn dịch vụ:

| Mức tổn thất | Diễn giải minh họa |
|---:|---|
| 40 triệu đồng | Gián đoạn ngắn, khôi phục nhanh và ít giao dịch bị ảnh hưởng. |
| 160 triệu đồng | Gián đoạn ở mức thông thường, cần vận hành thủ công và hỗ trợ khách hàng. |
| 600 triệu đồng | Gián đoạn kéo dài, ảnh hưởng nhiều đơn vị và phát sinh nghĩa vụ hợp đồng. |
| 2 tỷ đồng | Sự cố nghiêm trọng, kéo dài, gây mất giao dịch lớn và chi phí khôi phục cao. |

Đây là các mức kịch bản để minh họa độ phân tán của tổn thất. Nếu chỉ dùng mức trung bình, có thể bỏ qua các tình huống hiếm nhưng rất tốn kém. Với rủi ro có đuôi tổn thất lớn, nên phân tích riêng kịch bản nghiêm trọng và khả năng tổ chức chịu được mức tổn thất đó.

### Khi nào dùng giá trị trung bình?

Giá trị trung bình phù hợp để ước lượng tổn thất kỳ vọng khi dữ liệu và giả định tương đối phù hợp. Tuy nhiên, trung bình không mô tả đầy đủ mức biến động, giá trị cực đoan hoặc xác suất vượt ngưỡng tổn thất. Hai kịch bản có cùng ALE vẫn có thể khác xa nhau về mức tổn thất tối đa có thể xảy ra.

## 9. Thu thập và chuẩn bị dữ liệu

Phân tích định lượng chỉ tốt khi dữ liệu được định nghĩa và kiểm tra cẩn thận. Các nguồn dữ liệu có thể gồm:

- Hồ sơ sự cố nội bộ, hệ thống quản lý dịch vụ và nhật ký vận hành.
- Chi phí ứng phó, hóa đơn nhà cung cấp, chi phí nhân sự và báo cáo khôi phục.
- Dữ liệu giao dịch, thời gian ngừng dịch vụ và số lượng khách hàng bị ảnh hưởng.
- Kết quả kiểm thử, kiểm toán, giám sát và báo cáo sự cố suýt xảy ra.
- Dữ liệu ngành, báo cáo tổn thất hoặc thông tin từ nhà cung cấp bảo hiểm và dịch vụ chuyên môn.
- Ước lượng của chuyên gia nghiệp vụ, kỹ thuật, tài chính và pháp chế.

Trước khi dùng dữ liệu, cần kiểm tra:

1. **Tính đầy đủ:** sự kiện nhỏ có được ghi nhận hay chỉ có sự cố nghiêm trọng?
2. **Tính nhất quán:** định nghĩa sự kiện có thay đổi giữa các năm không?
3. **Tính phù hợp:** dữ liệu có thuộc cùng công nghệ, quy mô và điều kiện vận hành không?
4. **Tính cập nhật:** kiến trúc, mối đe dọa và kiểm soát có thay đổi đáng kể kể từ khi dữ liệu được thu thập không?
5. **Khả năng truy vết:** có thể lần từ con số về hồ sơ, hóa đơn, báo cáo hoặc người cung cấp ước lượng không?
6. **Tránh đếm trùng:** một sự cố có xuất hiện trong nhiều hệ thống hoặc báo cáo khác nhau không?

### Dữ liệu nội bộ và dữ liệu bên ngoài

Dữ liệu nội bộ phản ánh môi trường cụ thể của tổ chức, nhưng có thể ít vì tổ chức chưa gặp nhiều sự cố hoặc chưa ghi nhận đầy đủ. Dữ liệu bên ngoài giúp bổ sung thông tin về những sự kiện hiếm, nhưng cần điều chỉnh theo quy mô, ngành, kiến trúc, khu vực và mức độ kiểm soát.

Không nên lấy số liệu ngành rồi áp dụng trực tiếp như thể đó là tần suất của tổ chức. Cần ghi nguồn, thời kỳ, định nghĩa sự kiện và lý do cho rằng dữ liệu có thể áp dụng. Nếu không thể điều chỉnh hợp lý, hãy dùng dữ liệu bên ngoài làm khoảng tham khảo hoặc đầu vào cho kịch bản, không coi đó là số đo chính xác.

### Xử lý dữ liệu ít hoặc không đầy đủ

Với sự kiện hiếm, một vài năm không có sự cố không đủ chứng minh frequency bằng không. Có thể dùng phân tích kịch bản, phỏng vấn chuyên gia, dữ liệu ngành hoặc mô hình xác suất để xây dựng khoảng ước lượng. Cần ghi rõ mức độ tin cậy và tránh trình bày một con số duy nhất như kết quả chắc chắn.

## 10. Ví dụ tổng hợp: gián đoạn dịch vụ xác thực

Một doanh nghiệp phụ thuộc vào dịch vụ xác thực tập trung để nhân viên truy cập hệ thống xử lý đơn hàng. Khi dịch vụ ngừng hoạt động, nhân viên không thể đăng nhập và một phần hoạt động phải chuyển sang xử lý thủ công.

### Bước 1: Định nghĩa sự kiện

Một sự kiện được tính khi dịch vụ xác thực trong môi trường sản xuất không xử lý được đăng nhập hợp lệ liên tục từ 15 phút trở lên và ảnh hưởng đến người dùng nghiệp vụ. Nhiều cảnh báo trong cùng một đợt gián đoạn được gom thành một sự kiện.

### Bước 2: Ước lượng frequency

Hồ sơ vận hành ghi nhận 8 sự kiện đủ điều kiện trong 4 năm. Tần suất lịch sử trung bình là:

\[
\text{ARO} = \frac{8}{4} = 2\text{ sự kiện/năm}
\]

Nhóm xác nhận hệ thống và phạm vi ghi nhận tương đối ổn định trong giai đoạn đó. Tuy nhiên, năm tới dự kiến có thêm người dùng và một vùng triển khai mới. Nhóm cần xem xét liệu thay đổi này làm tăng số cơ hội phát sinh sự kiện hay tạo ra điểm lỗi mới.

### Bước 3: Ước lượng magnitude

Nhóm phân tích một lần gián đoạn điển hình và ước lượng:

| Khoản tổn thất | Giá trị |
|---|---:|
| Điều tra và khôi phục dịch vụ | 25 triệu đồng |
| Làm thêm giờ, hỗ trợ và vận hành thủ công | 15 triệu đồng |
| Giao dịch chậm hoặc mất | 90 triệu đồng |
| Hỗ trợ khách hàng và xử lý tồn đọng | 30 triệu đồng |
| **SLE gộp** | **160 triệu đồng** |

### Bước 4: Tính tổn thất kỳ vọng

\[
\text{ALE} = 2 \times 160.000.000 = 320.000.000\text{ đồng/năm}
\]

Nhóm ghi nhận ALE gộp 320 triệu đồng/năm theo giả định hiện tại. Đây là cơ sở để thảo luận, không phải dự báo chính xác số tiền chắc chắn mất trong năm.

### Bước 5: Xem xét biện pháp kiểm soát

Doanh nghiệp xem xét triển khai vùng xác thực dự phòng, giám sát sức khỏe dịch vụ và diễn tập chuyển đổi. Giả sử sau khi kiểm thử, nhóm ước lượng ARO có thể giảm từ 2 xuống 0,7 sự kiện/năm, còn SLE trung bình giảm từ 160 xuống 100 triệu đồng nhờ thời gian gián đoạn ngắn hơn và quy trình khôi phục tốt hơn. ALE mục tiêu theo các giả định này là:

\[
0{,}7 \times 100.000.000 = 70.000.000\text{ đồng/năm}
\]

Mức giảm tổn thất kỳ vọng là 250 triệu đồng/năm. Khi so sánh với chi phí kiểm soát, cần xét chi phí triển khai, vận hành, kiểm thử và các lợi ích khác như duy trì dịch vụ thiết yếu, đáp ứng cam kết khách hàng và giảm rủi ro vượt ngưỡng chịu đựng. Chỉ cập nhật ARO và SLE hiện tại sau khi biện pháp được triển khai và có bằng chứng vận hành.

## 11. Phân tích độ bất định và kịch bản

Các ước lượng frequency và magnitude thường có sai số. Một mô hình có thể đưa ra ALE 320 triệu đồng/năm, nhưng kết quả có thể thay đổi nếu số sự kiện, thời gian gián đoạn hoặc chi phí khôi phục cao hơn giả định.

Một cách đơn giản để thể hiện bất định là xây dựng ba kịch bản:

| Kịch bản | ARO | SLE | ALE |
|---|---:|---:|---:|
| Thấp | 1 sự kiện/năm | 80 triệu đồng | 80 triệu đồng/năm |
| Cơ sở | 2 sự kiện/năm | 160 triệu đồng | 320 triệu đồng/năm |
| Cao | 3 sự kiện/năm | 600 triệu đồng | 1,8 tỷ đồng/năm |

Các giá trị trên là giả định minh họa. Kịch bản thấp, cơ sở và cao cần có căn cứ rõ, chẳng hạn dữ liệu lịch sử, mức tải, thời gian khôi phục và hậu quả đối với hoạt động. Không nên chọn kịch bản cao bằng cách nhân tùy ý mọi yếu tố; cần mô tả điều kiện khiến tần suất và magnitude cùng tăng.

### Phân tích độ nhạy

Phân tích độ nhạy xem kết quả thay đổi ra sao khi một giả định thay đổi. Với ALE = ARO × SLE, có thể lần lượt thay đổi ARO hoặc SLE để xác định yếu tố ảnh hưởng nhiều nhất.

Ví dụ, nếu ARO tăng từ 2 lên 3 trong khi SLE giữ nguyên 160 triệu đồng, ALE tăng từ 320 lên 480 triệu đồng/năm. Nếu SLE tăng từ 160 lên 300 triệu đồng trong khi ARO giữ nguyên 2, ALE tăng lên 600 triệu đồng/năm. Kết quả cho thấy nhóm có thể cần đầu tư thêm vào kiểm soát giảm tần suất, giảm thời gian gián đoạn hoặc hạn chế hậu quả.

### Rủi ro đuôi và tổn thất cực đoan

Tổn thất trung bình có thể che khuất một sự kiện hiếm nhưng gây thiệt hại rất lớn. Ví dụ, nhiều lần gián đoạn ngắn có thể tạo chi phí nhỏ, trong khi một sự cố kéo dài nhiều ngày làm dừng hoạt động toàn bộ và gây tổn thất lớn hơn nhiều. Vì vậy, cần đánh giá riêng kịch bản cực đoan hợp lý, khả năng phục hồi và mức tổ chức có thể chịu đựng.

Khi dữ liệu đủ, tổ chức có thể dùng mô phỏng để kết hợp phân bố frequency và magnitude, tạo ra phân bố tổng tổn thất theo năm. Mô phỏng Monte Carlo là một phương pháp thường gặp: máy tính lấy mẫu số sự kiện và tổn thất từng sự kiện theo các phân bố giả định, lặp lại nhiều lần để ước lượng các mức tổn thất năm. Kết quả phụ thuộc mạnh vào chất lượng phân bố đầu vào, sự phụ thuộc giữa các biến và giả định mô hình; số lần mô phỏng lớn không làm dữ liệu đầu vào thiếu tin cậy trở nên chính xác.

## 12. Những giả định và quan hệ cần kiểm tra

Phép tính ALE đơn giản dựa trên các giả định nhất định. Trước khi dùng kết quả, cần xem xét:

- **Mức ổn định:** frequency lịch sử có còn đại diện cho kỳ tương lai không?
- **Tính độc lập:** một sự kiện có làm tăng khả năng xảy ra sự kiện tiếp theo không? Ví dụ, một chiến dịch tấn công có thể tạo ra nhiều sự cố liên quan.
- **Quan hệ giữa frequency và magnitude:** các năm có nhiều sự kiện có thể đồng thời có mức tổn thất mỗi sự kiện lớn hơn do cùng một nguyên nhân.
- **Phạm vi ghi nhận:** dữ liệu có bỏ sót sự cố nhỏ hoặc đếm trùng cùng một sự cố không?
- **Thay đổi kiểm soát:** kiểm soát mới đã hoạt động đủ lâu để dùng dữ liệu sau triển khai chưa?
- **Tương quan giữa các hệ thống:** một sự cố nhà cung cấp có thể ảnh hưởng đồng thời nhiều dịch vụ, làm tổn thất tổng lớn hơn tổng các ước lượng độc lập.

Nếu frequency và magnitude phụ thuộc nhau, việc nhân một ARO trung bình với một SLE trung bình có thể không phản ánh đúng tổn thất kỳ vọng. Khi đó, nên phân nhóm theo loại sự kiện hoặc xây dựng kịch bản có điều kiện, ví dụ tần suất sự cố nhỏ và tần suất sự cố nghiêm trọng riêng biệt.

## 13. Ghi nhận kết quả trong hồ sơ rủi ro

Một bản ghi định lượng cần cho phép người khác tái tạo hoặc rà soát phép tính. Có thể ghi các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và mô tả kịch bản | Sự kiện cụ thể, tài sản, quy trình và hậu quả. |
| Định nghĩa sự kiện | Điều kiện tính là một lần xảy ra; cách gom nhóm và ngưỡng ghi nhận. |
| Kỳ và phạm vi dữ liệu | Thời gian quan sát, hệ thống, số cơ hội và đơn vị hoạt động. |
| Frequency / ARO | Số sự kiện, cách tính và tần suất năm hóa. |
| Magnitude / SLE | Các khoản tổn thất, giá trị đại diện, tổn thất gộp hoặc ròng. |
| ALE | Công thức, kết quả, đơn vị tiền tệ và kỳ thời gian. |
| Nguồn và bằng chứng | Hồ sơ sự cố, hóa đơn, dữ liệu giao dịch, báo cáo hoặc ý kiến chuyên gia. |
| Giả định và độ tin cậy | Giả định mô hình, khoảng ước lượng, giới hạn dữ liệu và mức tin cậy. |
| Kiểm soát và trạng thái | Inherent, current hoặc target; bằng chứng về hiệu lực kiểm soát. |
| Người đánh giá và ngày cập nhật | Người chịu trách nhiệm và thời điểm tính toán. |

Nếu dùng bảng tính, nên tách dữ liệu đầu vào, giả định, công thức và kết quả để người rà soát có thể kiểm tra. Ghi phiên bản dữ liệu, ngày trích xuất và người xác nhận để bảo đảm khả năng truy vết.

## 14. Sai lầm thường gặp

**Đếm cảnh báo thay cho sự kiện.** Nhiều cảnh báo có thể thuộc cùng một sự cố. Cần định nghĩa điều kiện bắt đầu, kết thúc và cách gom nhóm trước khi tính frequency.

**Dùng số sự kiện mà không có mẫu số.** Khi quy mô hoạt động thay đổi, số lượng thô không cho biết rủi ro trên mỗi cơ hội. Ghi số giao dịch, số tài khoản, số ngày hoạt động hoặc mẫu số phù hợp.

**Nhầm frequency với xác suất.** ARO bằng 2 sự kiện/năm không phải xác suất 200%. Nếu cần xác suất có ít nhất một sự kiện, phải dùng phương pháp phù hợp và nêu giả định.

**Chỉ tính chi phí trực tiếp.** Bỏ qua gián đoạn, hỗ trợ khách hàng hoặc nghĩa vụ hợp đồng có thể làm magnitude thấp hơn thực tế. Cần xem tác động theo phạm vi kịch bản.

**Cộng trùng tổn thất.** Một khoản doanh thu mất đi có thể đã được tính trong chi phí gián đoạn hoặc ước lượng thiệt hại giao dịch. Cần xác định ranh giới từng khoản.

**Coi SLE là cố định.** Tổn thất mỗi sự kiện có thể thay đổi theo thời lượng, số khách hàng, loại dữ liệu hoặc phạm vi hệ thống bị ảnh hưởng. Nên dùng khoảng hoặc phân bố khi phù hợp.

**Dùng dữ liệu không tương đồng.** Số liệu của ngành hoặc nhà cung cấp có thể không phù hợp với quy mô, kiến trúc và kiểm soát của tổ chức. Cần giải thích điều chỉnh và giới hạn.

**Chỉ báo cáo ALE trung bình.** ALE không cho biết đầy đủ khả năng xảy ra tổn thất cực đoan. Bổ sung kịch bản cao, phân tích độ nhạy và khả năng chịu đựng tổn thất.

**Tính lợi ích kiểm soát từ target chưa được kiểm chứng.** Mức giảm ARO hoặc SLE dự kiến chỉ là mục tiêu cho đến khi biện pháp được triển khai, kiểm thử và vận hành.

## 15. Checklist trước khi sử dụng kết quả định lượng

- [ ] Sự kiện được định nghĩa rõ và cách đếm nhất quán.
- [ ] Kỳ quan sát và kỳ dự báo được ghi rõ.
- [ ] Frequency có đơn vị, mẫu số và cách tính phù hợp.
- [ ] Magnitude gồm các khoản tổn thất liên quan và không bị cộng trùng.
- [ ] Đã phân biệt tổn thất gộp, thu hồi và tổn thất ròng.
- [ ] Nguồn dữ liệu có thể truy vết và phù hợp với phạm vi.
- [ ] ARO, SLE và ALE được tính đúng đơn vị.
- [ ] Giả định về tính ổn định, độc lập và tương quan đã được xem xét.
- [ ] Độ bất định, kịch bản cao và tổn thất cực đoan được xem xét khi cần.
- [ ] Current và target được phân biệt; kiểm soát chưa triển khai không được tính như kết quả hiện tại.
- [ ] Người đánh giá, ngày cập nhật và bằng chứng được lưu lại.

Frequency và magnitude tạo nền tảng cho việc lượng hóa rủi ro bằng cách kết hợp số lần sự kiện có thể xảy ra với tổn thất của mỗi lần. Khi định nghĩa sự kiện rõ ràng, dữ liệu có thể truy vết, giả định được công khai và bất định được thể hiện phù hợp, các ước lượng như ARO, SLE và ALE sẽ hỗ trợ tốt hơn cho quyết định quản trị rủi ro an toàn thông tin.
