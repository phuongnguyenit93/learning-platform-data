# Lựa chọn ngưỡng để kiểm soát số lượng luật

## 1. Vì sao cần kiểm soát số lượng luật kết hợp?

Trong phân tích giỏ hàng, một luật kết hợp có dạng:

\[
A\Rightarrow B
\]

Trong đó \(A\) là tập mặt hàng xuất hiện ở vế trái (*antecedent*), còn \(B\) là tập mặt hàng ở vế phải (*consequent*), và hai tập không giao nhau. Luật mô tả một mối liên hệ thường gặp trong dữ liệu giao dịch: khi \(A\) xuất hiện, \(B\) cũng có xu hướng xuất hiện.

Ví dụ:

\[
\{\text{bánh mì}\}\Rightarrow\{\text{sữa}\}.
\]

Nếu khai thác một cửa hàng có hàng nghìn mặt hàng, số tập mặt hàng có thể xét tăng rất nhanh. Từ mỗi tập phổ biến, ta có thể tạo nhiều luật bằng cách chia tập đó thành antecedent và consequent. Nếu giữ mọi luật được sinh ra, người phân tích có thể nhận hàng nghìn hoặc hàng triệu luật, trong đó nhiều luật trùng lặp, yếu hoặc không có giá trị hành động.

Vì vậy, khai thác luật kết hợp luôn cần chọn ngưỡng và ràng buộc để kiểm soát số lượng luật. Mục tiêu không đơn giản là giữ càng ít luật càng tốt. Ta cần một tập luật đủ nhỏ để đọc và triển khai, nhưng vẫn giữ được các quan hệ có ý nghĩa, kể cả quan hệ hiếm nếu chúng quan trọng với bài toán.

Trong mô-đun **AI_MACHINE_LEARNING**, việc này là một phần của quy trình chuyển bài toán thực tế thành bài toán học máy: chuẩn bị dữ liệu giao dịch, xây dựng biểu diễn mặt hàng, lựa chọn thuật toán, so sánh kết quả và phân tích khả năng khái quát hóa.

Sau bài học, bạn có thể:

- Giải thích support, confidence, lift và cách chúng ảnh hưởng đến số lượng luật.
- Phân biệt ngưỡng khai thác tập phổ biến với ngưỡng lọc luật.
- Tính ngưỡng support từ số giao dịch tối thiểu cần quan sát.
- Hiểu vì sao tập phổ biến dài tạo ra nhiều luật hơn.
- Sử dụng min_support, min_confidence, min_threshold và max_len.
- Kết hợp ngưỡng thống kê với ràng buộc nghiệp vụ và top-k.
- Đánh giá luật trên dữ liệu validation hoặc giai đoạn thời gian khác.
- Tránh nhầm lẫn giữa tương quan trong luật kết hợp và quan hệ nhân quả.

## 2. Ba độ đo cơ bản của luật kết hợp

Giả sử dữ liệu gồm \(N\) giao dịch. Mỗi giao dịch là một tập mặt hàng, không quan tâm thứ tự mua trong giao dịch.

Ký hiệu:

- \(A\): tập mặt hàng ở vế trái.
- \(B\): tập mặt hàng ở vế phải.
- \(A\cup B\): tập mặt hàng xuất hiện đồng thời.
- \(\operatorname{count}(A)\): số giao dịch chứa toàn bộ mặt hàng trong \(A\).

### 2.1. Support

Support của một tập mặt hàng \(X\) là tỷ lệ giao dịch chứa tất cả mặt hàng trong \(X\):

\[
\operatorname{support}(X)=
\frac{\operatorname{count}(X)}{N}.
\]

Support của luật \(A\Rightarrow B\) chính là support của \(A\cup B\):

\[
\boxed{
\operatorname{support}(A\Rightarrow B)
=\operatorname{support}(A\cup B)
}
\]

Ví dụ, cửa hàng có 10.000 giao dịch; 600 giao dịch có cả bánh mì và sữa:

\[
\operatorname{support}(\text{bánh mì}\Rightarrow\text{sữa})
=\frac{600}{10.000}=0,06.
\]

Luật có support 6%.

Support cho biết luật xuất hiện thường xuyên đến đâu trong toàn bộ dữ liệu. Nó không cho biết khi mua A thì khả năng mua B là bao nhiêu.

### 2.2. Confidence

Confidence đo tỷ lệ giao dịch chứa \(A\) đồng thời chứa \(B\):

\[
\boxed{
\operatorname{confidence}(A\Rightarrow B)
=
\frac{\operatorname{support}(A\cup B)}
{\operatorname{support}(A)}
}
\]

Tương đương:

\[
\operatorname{confidence}(A\Rightarrow B)
=
P(B\mid A)
\]

theo tần suất thực nghiệm trong dữ liệu.

Nếu có 1.000 giao dịch chứa bánh mì, trong đó 600 giao dịch cũng chứa sữa:

\[
\operatorname{confidence}(\text{bánh mì}\Rightarrow\text{sữa})
=\frac{600}{1.000}=0,60.
\]

Confidence bằng 60%.

Confidence phụ thuộc vào chiều của luật. Nói chung:

\[
\operatorname{confidence}(A\Rightarrow B)
\neq
\operatorname{confidence}(B\Rightarrow A).
\]

Luật bánh mì \(\Rightarrow\) sữa và luật sữa \(\Rightarrow\) bánh mì là hai luật khác nhau.

### 2.3. Lift

Confidence có thể cao chỉ vì mặt hàng ở consequent vốn đã rất phổ biến. Lift so sánh confidence với support của consequent:

\[
\boxed{
\operatorname{lift}(A\Rightarrow B)
=
\frac{\operatorname{confidence}(A\Rightarrow B)}
{\operatorname{support}(B)}
}
\]

Diễn giải:

- Lift lớn hơn 1: B xuất hiện cùng A thường xuyên hơn mức kỳ vọng nếu A và B độc lập.
- Lift bằng 1: tần suất đồng xuất hiện phù hợp với độc lập theo độ đo này.
- Lift nhỏ hơn 1: A và B xuất hiện cùng nhau ít hơn mức kỳ vọng dưới giả định độc lập.

Ví dụ, confidence của luật là 0,60 và support của sữa là 0,40:

\[
\operatorname{lift}=\frac{0,60}{0,40}=1,5.
\]

Khi bánh mì xuất hiện, sữa xuất hiện thường xuyên gấp 1,5 lần mức nền của sữa.

Lift không phải xác suất và cũng không chứng minh A gây ra B. Nó chỉ đo mức liên kết so với tần suất nền.

### 2.4. Leverage và conviction

Hai độ đo bổ sung thường hữu ích:

**Leverage:**

\[
\operatorname{leverage}(A\Rightarrow B)
=
\operatorname{support}(A\cup B)
-\operatorname{support}(A)\operatorname{support}(B).
\]

Leverage đo chênh lệch tuyệt đối giữa tần suất đồng xuất hiện quan sát được và tần suất kỳ vọng nếu độc lập. Giá trị gần 0 biểu thị chênh lệch nhỏ.

**Conviction:**

\[
\operatorname{conviction}(A\Rightarrow B)
=
\frac{1-\operatorname{support}(B)}
{1-\operatorname{confidence}(A\Rightarrow B)}.
\]

Conviction lớn hơn 1 thường biểu thị antecedent gắn với việc consequent không xuất hiện ít hơn mức kỳ vọng dưới độc lập. Khi confidence bằng 1, conviction có thể tiến tới vô hạn theo quy ước tính toán.

Không có một độ đo duy nhất đủ để xếp hạng mọi luật. Cần xem đồng thời tần suất, độ tin cậy, mức liên kết và ý nghĩa nghiệp vụ.

## 3. Vì sao số lượng luật tăng rất nhanh?

### 3.1. Số tập mặt hàng có thể có

Nếu có \(m\) mặt hàng khác nhau, số tập con không rỗng về mặt lý thuyết là:

\[
2^m-1.
\]

Ví dụ:

| Số mặt hàng \(m\) | Số tập con không rỗng |
| ---: | ---: |
| 5 | 31 |
| 10 | 1.023 |
| 15 | 32.767 |
| 20 | 1.048.575 |
| 30 | Hơn 1 tỷ |

Không phải tất cả tập con đều xuất hiện trong giao dịch, nhưng con số cho thấy không thể thử mọi tập một cách ngây thơ khi danh mục lớn.

### 3.2. Một tập phổ biến có thể sinh ra bao nhiêu luật?

Giả sử một tập phổ biến có \(k\) mặt hàng. Mỗi mặt hàng có thể được đặt ở antecedent hoặc consequent, nhưng hai vế phải khác rỗng và không giao nhau.

Số cách chia có hướng là:

\[
\boxed{2^k-2}
\]

Ví dụ:

| Kích thước tập phổ biến \(k\) | Số luật có hướng tối đa |
| ---: | ---: |
| 2 | 2 |
| 3 | 6 |
| 4 | 14 |
| 5 | 30 |
| 6 | 62 |
| 8 | 254 |
| 10 | 1.022 |

Một tập 8 mặt hàng có thể sinh 254 luật có hướng. Nếu nhiều tập phổ biến dài cùng tồn tại, số luật sẽ tăng rất nhanh.

### 3.3. Luật khác nhau nhưng có thể dư thừa

Ví dụ, dữ liệu có các luật:

- Bánh mì \(\Rightarrow\) sữa.
- Bánh mì và bơ \(\Rightarrow\) sữa.
- Bánh mì và mứt \(\Rightarrow\) sữa.
- Bánh mì và bơ và mứt \(\Rightarrow\) sữa.

Các luật này không giống hệt nhau, nhưng có thể phản ánh cùng một quan hệ nền. Một số luật dài hơn chỉ thêm điều kiện mà không làm tăng nhiều khả năng giải thích hoặc hành động.

Do đó, kiểm soát số lượng luật cần kết hợp:

- Ngưỡng support và confidence.
- Độ đo liên kết như lift hoặc leverage.
- Giới hạn độ dài tập mặt hàng.
- Ràng buộc antecedent/consequent theo nghiệp vụ.
- Loại bỏ luật dư thừa hoặc xếp hạng top-k.

## 4. Ngưỡng support: kiểm soát tập phổ biến

### 4.1. min_support là gì?

**min_support** là ngưỡng support tối thiểu để một tập mặt hàng được giữ lại trong quá trình khai thác tập phổ biến.

Nếu:

\[
\operatorname{support}(X)\geq \text{min\_support}
\]

thì tập \(X\) được xem là phổ biến theo ngưỡng đã chọn.

Ví dụ:

- min_support = 0,05: giữ tập xuất hiện trong ít nhất 5% giao dịch.
- min_support = 0,01: giữ tập xuất hiện trong ít nhất 1% giao dịch.
- min_support = 0,001: giữ tập xuất hiện trong ít nhất 0,1% giao dịch.

Giảm min_support thường làm tăng số tập phổ biến và số luật có thể sinh ra. Tăng min_support thường giảm số ứng viên và luật, nhưng có nguy cơ loại bỏ quan hệ hiếm.

### 4.2. Chuyển support thành số giao dịch tối thiểu

Support là tỷ lệ, nhưng cần nghĩ theo số lần quan sát thực tế.

Nếu có \(N\) giao dịch và muốn một tập xuất hiện ít nhất \(c_{\min}\) lần, có thể chọn:

\[
\boxed{
\text{min\_support}=\frac{c_{\min}}{N}
}
\]

Ví dụ:

- Có 50.000 giao dịch.
- Muốn giữ tập xuất hiện ít nhất 100 lần.

Khi đó:

\[
\text{min\_support}=\frac{100}{50.000}=0,002.
\]

Ngưỡng 0,002 tương đương 0,2% giao dịch.

Cách chọn theo số đếm giúp ngưỡng có ý nghĩa thực tế hơn khi quy mô dữ liệu thay đổi.

### 4.3. Support thấp có thể giữ quan hệ hiếm nhưng quan trọng

Một luật liên quan đến sản phẩm đắt tiền hoặc rủi ro cao có thể xuất hiện ít nhưng có giá trị nghiệp vụ. Nếu min_support quá cao, luật đó bị loại ngay từ bước khai thác tập phổ biến và không thể được khôi phục bằng cách tăng confidence hay lift về sau.

Vì vậy, cần xác định liệu mục tiêu là:

- Tìm hành vi mua phổ biến để bố trí hàng hóa.
- Tìm nhóm sản phẩm hiếm nhưng có giá trị lớn.
- Tìm tổ hợp liên quan đến gian lận hoặc sự cố.
- Tạo gợi ý sản phẩm có đủ lượt xuất hiện để triển khai.

Mỗi mục tiêu có thể cần mức support tối thiểu khác nhau.

### 4.4. Tính chất Apriori giúp cắt tỉa

Support có tính chất phản đơn điệu (*anti-monotonicity*):

Nếu một tập mặt hàng không đạt min_support, mọi tập cha chứa nó cũng không thể đạt min_support.

Ví dụ, nếu tập {bánh mì, sữa} không phổ biến, thì tập {bánh mì, sữa, bơ} cũng không thể có support cao hơn.

Tính chất này cho phép Apriori cắt tỉa nhiều ứng viên mà không cần đếm support của tất cả tổ hợp. Đây là lý do ngưỡng support ảnh hưởng trực tiếp đến cả số tập phổ biến lẫn chi phí khai thác.

## 5. Ngưỡng confidence: lọc luật được sinh ra

### 5.1. min_confidence

Sau khi có tập phổ biến, thuật toán sinh các luật rồi giữ luật có confidence đạt ngưỡng:

\[
\operatorname{confidence}(A\Rightarrow B)
\geq \text{min\_confidence}.
\]

Ví dụ:

- min_confidence = 0,5: giữ luật có confidence từ 50% trở lên.
- min_confidence = 0,7: giữ luật có confidence từ 70% trở lên.
- min_confidence = 0,9: chỉ giữ luật có confidence từ 90% trở lên.

Tăng min_confidence thường làm giảm số luật. Nhưng confidence cao không tự động có nghĩa là liên kết mạnh.

### 5.2. Confidence cao do consequent phổ biến

Giả sử sữa xuất hiện trong 90% giao dịch. Một luật có confidence 90%:

\[
A\Rightarrow \text{sữa}
\]

có thể chỉ phản ánh việc sữa vốn rất phổ biến. Nếu support của sữa là 90%, lift bằng:

\[
\operatorname{lift}=\frac{0,90}{0,90}=1.
\]

Luật không cho thấy liên kết mạnh hơn mức nền.

Vì vậy, nếu mục tiêu là tìm liên kết khác với tần suất nền, cần xem lift hoặc leverage bên cạnh confidence.

### 5.3. Confidence có thể không ổn định khi antecedent hiếm

Một luật có thể đạt confidence 100% chỉ vì có 2 giao dịch chứa antecedent và cả 2 đều chứa consequent.

Luật khác có confidence 85% dựa trên 1.000 giao dịch chứa antecedent có thể đáng tin cậy hơn về mặt thống kê.

Cần xem:

- Support của luật.
- Support của antecedent.
- Số giao dịch chứa antecedent.
- Độ ổn định trên validation hoặc giai đoạn khác.
- Khoảng bất định của confidence nếu cần quyết định quan trọng.

Không nên chỉ sắp xếp theo confidence rồi lấy những luật đầu tiên.

## 6. Ngưỡng lift và các độ đo bổ sung

### 6.1. min_lift

Sau khi lọc theo support và confidence, có thể tiếp tục giữ luật có:

\[
\operatorname{lift}(A\Rightarrow B)\geq \text{min\_lift}.
\]

Ví dụ, min_lift = 1,2 yêu cầu consequent xuất hiện thường xuyên hơn ít nhất 20% so với mức nền khi antecedent xuất hiện, theo định nghĩa lift.

Lift cao có thể làm nổi bật quan hệ hiếm, nhưng luật có support cực thấp vẫn có thể không ổn định. Vì vậy, nên kết hợp min_lift với số lần xuất hiện tối thiểu.

### 6.2. Lift rất cao chưa chắc hữu ích

Giả sử:

- Support(A) = 0,02.
- Support(B) = 0,01.
- Support(A và B) = 0,008.

Khi đó:

\[
\operatorname{confidence}(A\Rightarrow B)
=\frac{0,008}{0,02}=0,4
\]

và:

\[
\operatorname{lift}(A\Rightarrow B)
=\frac{0,4}{0,01}=40.
\]

Lift bằng 40 là rất lớn, nhưng luật chỉ xuất hiện trong 0,8% giao dịch. Nếu chỉ có vài nghìn giao dịch, số quan sát có thể quá ít để triển khai đáng tin cậy.

Cần kết hợp độ mạnh tương đối với số lần quan sát tuyệt đối.

### 6.3. Leverage giúp nhìn mức tăng tuyệt đối

Hai luật có lift giống nhau nhưng support rất khác có thể mang ý nghĩa vận hành khác nhau. Leverage giúp đo mức tăng tuyệt đối so với độc lập:

\[
\operatorname{leverage}
=
\operatorname{support}(A\cup B)
-\operatorname{support}(A)\operatorname{support}(B).
\]

Nếu mục tiêu là tăng số giao dịch kết hợp, leverage có thể hữu ích hơn việc chỉ xem lift.

### 6.4. Kết hợp nhiều điều kiện

Một bộ lọc có thể yêu cầu đồng thời:

- support đủ lớn để có số quan sát tối thiểu.
- confidence đủ cao để consequent thường xuất hiện khi antecedent có mặt.
- lift lớn hơn 1 để quan hệ vượt mức nền.
- antecedent có số mặt hàng không quá dài.
- consequent thuộc nhóm sản phẩm có thể hành động.

Không có bộ ngưỡng cố định cho mọi ngành. Các điều kiện cần được chọn theo mục tiêu và xác nhận trên dữ liệu chưa dùng để khai thác luật.

## 7. Giới hạn độ dài luật và ràng buộc nghiệp vụ

### 7.1. max_len

**max_len** giới hạn kích thước tối đa của tập phổ biến được khai thác.

Ví dụ:

- max_len = 2: chỉ tìm tập đơn và cặp mặt hàng.
- max_len = 3: tìm tối đa bộ ba mặt hàng.
- max_len = 4: cho phép tổ hợp dài hơn.

Vì tập có \(k\) phần tử có thể sinh \(2^k-2\) luật có hướng, giới hạn độ dài là cách trực tiếp để kiểm soát sự bùng nổ số luật.

Luật dài không mặc nhiên tốt hơn luật ngắn. Tổ hợp dài có thể khó giải thích, khó bố trí sản phẩm và có support thấp.

### 7.2. Giới hạn số mặt hàng ở antecedent và consequent

Có thể đặt ràng buộc:

- Antecedent có tối đa 2 mặt hàng.
- Consequent chỉ có 1 mặt hàng.
- Không cho phép một số mặt hàng ở vế trái.
- Consequent phải thuộc nhóm sản phẩm cần quảng bá.
- Chỉ giữ luật có ít nhất một mặt hàng trong danh mục mục tiêu.

Ví dụ, cửa hàng muốn gợi ý một sản phẩm bổ sung. Luật:

\[
\{\text{máy pha cà phê}\}\Rightarrow\{\text{cà phê hạt}\}
\]

có thể dễ triển khai hơn luật có 5 mặt hàng ở vế trái và 3 mặt hàng ở vế phải.

### 7.3. Ràng buộc theo nghiệp vụ

Một số ví dụ:

- Không tạo luật giữa hai biến thể màu sắc của cùng một sản phẩm nếu mục tiêu là bán chéo.
- Không tạo luật có consequent là mặt hàng đã ngừng kinh doanh.
- Chỉ xét luật trong cùng nhóm thời gian hoặc cùng loại cửa hàng.
- Chỉ giữ luật mà cửa hàng có thể đặt sản phẩm ở gần nhau.
- Loại luật có antecedent chứa thông tin chỉ phát sinh sau consequent nếu mục tiêu là gợi ý trước mua.

Ràng buộc nghiệp vụ nên được áp dụng có chủ đích. Nếu lọc quá sớm, có thể loại bỏ một quan hệ mới mà người phân tích chưa nghĩ tới.

### 7.4. Top-k luật

Khi vẫn còn nhiều luật đạt ngưỡng, có thể giữ top-k theo tiêu chí:

- Lift cao nhất.
- Leverage lớn nhất.
- Support cao nhất trong nhóm có lift vượt ngưỡng.
- Confidence cao nhất với số đếm antecedent đủ lớn.
- Điểm kết hợp do nghiệp vụ định nghĩa.

Top-k giúp giới hạn danh sách trình bày, nhưng không thay thế bước đánh giá chất lượng. Cần ghi rõ tiêu chí xếp hạng vì top-k theo lift có thể khác hoàn toàn top-k theo leverage.

## 8. Ngưỡng ảnh hưởng đến thuật toán như thế nào?

### 8.1. Apriori

Apriori sinh ứng viên theo từng mức kích thước và dùng tính chất support phản đơn điệu để loại ứng viên không thể phổ biến.

- min_support càng thấp, càng nhiều tập có thể vượt ngưỡng.
- Số ứng viên và số lần đếm support thường tăng.
- max_len giới hạn mức kích thước tối đa cần khai thác.
- Số luật sinh ra phụ thuộc số tập phổ biến có ít nhất hai phần tử.

### 8.2. FP-Growth

FP-Growth nén dữ liệu giao dịch vào cấu trúc FP-tree rồi khai thác các mẫu phổ biến mà không sinh toàn bộ ứng viên theo cách Apriori.

FP-Growth thường hiệu quả hơn Apriori trên dữ liệu dày hoặc có nhiều mẫu lặp, nhưng min_support thấp vẫn có thể tạo ra rất nhiều tập phổ biến và luật. Thuật toán nhanh hơn không làm biến mất vấn đề số luật quá lớn.

### 8.3. Ngưỡng khai thác và ngưỡng lọc là hai giai đoạn

Cần phân biệt:

1. **Giai đoạn khai thác tập phổ biến:** min_support và max_len kiểm soát các tập được sinh.
2. **Giai đoạn sinh và lọc luật:** min_confidence, min_lift hoặc các metric khác kiểm soát luật được giữ.

Nếu min_support đặt quá cao, một luật hiếm bị loại từ đầu. Giảm min_confidence sau đó không thể khôi phục luật đó vì tập hợp mặt hàng cần thiết đã không được khai thác.

## 9. Quy trình chọn ngưỡng có hệ thống

### Bước 1 — Xác định số giao dịch và mục tiêu

Ghi lại số giao dịch \(N\), số mặt hàng khác nhau, khoảng thời gian dữ liệu và mục tiêu sử dụng luật.

Ví dụ:

- Bố trí sản phẩm: ưu tiên support đủ lớn và luật dễ hành động.
- Gợi ý sản phẩm hiếm: có thể cần support thấp hơn nhưng kiểm tra số đếm và độ ổn định.
- Phát hiện tổ hợp rủi ro: cần xem cả luật hiếm và chi phí bỏ sót.

### Bước 2 — Chọn số đếm tối thiểu

Xác định một luật phải xuất hiện ít nhất bao nhiêu lần để có thể xem xét. Chuyển số đếm thành support:

\[
\text{min\_support}=\frac{c_{\min}}{N}.
\]

Có thể thử vài ngưỡng quanh giá trị ban đầu để quan sát số tập phổ biến.

### Bước 3 — Giới hạn độ dài

Bắt đầu với max_len = 2 hoặc 3 nếu chưa có lý do cần tổ hợp dài. Sau đó mở rộng nếu luật dài có ý nghĩa nghiệp vụ và đủ support.

### Bước 4 — Quan sát số luật theo confidence

Với cùng tập phổ biến, thử nhiều min_confidence. Ghi số luật còn lại ở từng ngưỡng để thấy độ nhạy.

Không nên chọn confidence chỉ để đạt một con số luật mong muốn. Cần kiểm tra chất lượng và tính ổn định của các luật được giữ.

### Bước 5 — Lọc theo lift hoặc leverage

Loại các luật có confidence cao chỉ do consequent phổ biến. Xem lift và leverage để phân biệt liên kết tương đối với mức tăng tuyệt đối.

### Bước 6 — Áp dụng ràng buộc nghiệp vụ

Giới hạn consequent, độ dài antecedent, danh mục mặt hàng và khả năng hành động. Ghi lại lý do của từng điều kiện để người khác có thể tái lập.

### Bước 7 — Xếp hạng và loại luật dư thừa

Có thể xếp hạng theo tiêu chí kết hợp. Kiểm tra những luật gần giống nhau, luật dài chỉ thêm một mặt hàng không làm thay đổi metric đáng kể và luật trùng ý nghĩa.

### Bước 8 — Đánh giá ngoài mẫu

Khai thác luật trên tập train. Sau đó tính lại support, confidence hoặc tỷ lệ đồng xuất hiện trên validation/test hoặc giai đoạn thời gian sau.

Nếu luật chỉ xuất hiện trong một giai đoạn, nó có thể phản ánh chiến dịch ngắn hạn hoặc biến động mùa vụ chứ không phải quan hệ ổn định.

### Bước 9 — Chốt danh sách theo chi phí triển khai

Một danh sách 20 luật có thể hữu ích hơn 2.000 luật nếu mỗi luật được hiểu rõ, có đủ số quan sát và dẫn đến hành động cụ thể. Tuy nhiên, không nên đặt giới hạn top-k quá thấp nếu mục tiêu là khám phá những nhóm hiếm.

## 10. Ví dụ Python với mlxtend

Ví dụ sau tạo dữ liệu giỏ hàng nhỏ, mã hóa giao dịch thành ma trận one-hot, khai thác tập phổ biến bằng Apriori rồi quan sát số luật khi thay đổi min_confidence.

Cài đặt thư viện nếu môi trường chưa có:

~~~bash
pip install mlxtend pandas
~~~

### 10.1. Chuẩn bị giao dịch và khai thác tập phổ biến

~~~python
import pandas as pd

from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

transactions = [
    ["bread", "milk", "butter"],
    ["bread", "milk"],
    ["bread", "butter"],
    ["milk", "butter"],
    ["bread", "milk", "eggs"],
    ["bread", "milk", "butter"],
    ["milk", "eggs"],
    ["bread", "eggs"],
    ["bread", "milk"],
    ["bread", "butter", "eggs"],
    ["milk", "butter", "eggs"],
    ["bread", "milk", "eggs"],
    ["bread", "milk", "butter"],
    ["bread", "eggs"],
    ["milk", "eggs"],
    ["bread", "milk"],
    ["bread", "butter"],
    ["milk", "butter"],
    ["bread", "milk", "eggs"],
    ["bread", "milk", "butter"],
]

encoder = TransactionEncoder()
encoded = encoder.fit(transactions).transform(transactions)

basket = pd.DataFrame(
    encoded,
    columns=encoder.columns_,
)

frequent_itemsets = apriori(
    basket,
    min_support=0.15,
    use_colnames=True,
    max_len=3,
)

print("Number of frequent itemsets:", len(frequent_itemsets))
print(frequent_itemsets.sort_values("support", ascending=False))
~~~

Trong ví dụ, min_support = 0,15 nghĩa là một tập phải xuất hiện trong ít nhất 15% giao dịch để được giữ. max_len = 3 giới hạn tập phổ biến tối đa ba mặt hàng.

### 10.2. Quan sát số luật theo min_confidence

~~~python
confidence_thresholds = [0.4, 0.5, 0.6, 0.7, 0.8]

for threshold in confidence_thresholds:
    rules_at_threshold = association_rules(
        frequent_itemsets,
        num_itemsets=len(basket),
        metric="confidence",
        min_threshold=threshold,
    )

    print(
        f"min_confidence={threshold:.1f}: "
        f"{len(rules_at_threshold)} rules"
    )
~~~

Giữ nguyên frequent_itemsets giúp so sánh riêng tác động của ngưỡng confidence. Khi ngưỡng tăng, số luật thỏa điều kiện thường giảm hoặc giữ nguyên.

### 10.3. Kết hợp confidence và lift

~~~python
rules = association_rules(
    frequent_itemsets,
    num_itemsets=len(basket),
    metric="confidence",
    min_threshold=0.5,
)

selected_rules = rules[
    (rules["confidence"] >= 0.6)
    & (rules["lift"] >= 1.1)
    & (rules["support"] >= 0.15)
].copy()

selected_rules = selected_rules.sort_values(
    ["lift", "confidence", "support"],
    ascending=[False, False, False],
)

columns_to_show = [
    "antecedents",
    "consequents",
    "support",
    "confidence",
    "lift",
    "leverage",
]

print(selected_rules[columns_to_show].head(20))
~~~

Ở đây:

- min_support được áp dụng khi khai thác tập phổ biến.
- min_confidence được áp dụng khi sinh luật.
- lift và support được dùng để lọc bổ sung.
- head(20) giới hạn số luật hiển thị, không có nghĩa chỉ 20 luật tồn tại.

### 10.4. So sánh số tập và số luật theo min_support

~~~python
support_thresholds = [0.10, 0.15, 0.20, 0.25]

for threshold in support_thresholds:
    itemsets = apriori(
        basket,
        min_support=threshold,
        use_colnames=True,
        max_len=3,
    )

    if not itemsets.empty and itemsets["itemsets"].map(len).max() >= 2:
        candidate_rules = association_rules(
            itemsets,
            num_itemsets=len(basket),
            metric="confidence",
            min_threshold=0.5,
        )
        rule_count = len(candidate_rules)
    else:
        rule_count = 0

    print(
        f"min_support={threshold:.2f}: "
        f"{len(itemsets)} itemsets, {rule_count} rules"
    )
~~~

Đoạn mã này chạy lại bước khai thác cho từng ngưỡng support. Thường khi min_support tăng, số tập phổ biến và số luật giảm. Tuy nhiên, số lượng thực tế còn phụ thuộc cấu trúc giao dịch và ngưỡng confidence.

### 10.5. Dùng FP-Growth

Nếu muốn so sánh với FP-Growth, có thể thay hàm khai thác:

~~~python
from mlxtend.frequent_patterns import fpgrowth

frequent_itemsets_fp = fpgrowth(
    basket,
    min_support=0.15,
    use_colnames=True,
    max_len=3,
)

rules_fp = association_rules(
    frequent_itemsets_fp,
    num_itemsets=len(basket),
    metric="confidence",
    min_threshold=0.6,
)
~~~

Apriori và FP-Growth có thể tìm cùng tập phổ biến nếu dùng cùng dữ liệu và ngưỡng. Khác biệt chủ yếu nằm ở cách khai thác và chi phí tính toán, không phải định nghĩa support hay confidence.

## 11. Đánh giá luật sau khi khai thác

### 11.1. Đánh giá theo dữ liệu giữ lại

Không nên khai thác luật trên toàn bộ dữ liệu rồi dùng chính dữ liệu đó để kết luận luật ổn định.

Quy trình có thể là:

1. Chia giao dịch theo thời gian hoặc theo nhóm phù hợp.
2. Khai thác tập phổ biến và sinh luật trên train.
3. Giữ cố định danh sách luật.
4. Tính support, confidence và lift của các luật đó trên validation.
5. So sánh với test hoặc giai đoạn tương lai sau khi chốt quy trình.

Nếu dùng chia ngẫu nhiên, cần bảo đảm các giao dịch độc lập phù hợp với giả định. Với dữ liệu theo ngày, tuần hoặc mùa vụ, chia theo thời gian thường phản ánh triển khai tốt hơn.

### 11.2. Theo dõi số đếm và độ ổn định

Với mỗi luật, nên lưu:

- Số giao dịch chứa antecedent.
- Số giao dịch chứa consequent.
- Số giao dịch chứa đồng thời hai vế.
- Support, confidence, lift.
- Khoảng thời gian dữ liệu.
- Số cửa hàng hoặc nhóm khách hàng có luật.
- Độ biến động metric qua các giai đoạn.

Confidence cao từ một antecedent chỉ xuất hiện vài lần có thể không ổn định. Luật cần được kiểm tra trên đủ số quan sát và trong bối cảnh thời gian phù hợp.

### 11.3. Nhiều phép thử và phát hiện ngẫu nhiên

Khi thử hàng triệu luật, một số luật có lift cao có thể xuất hiện ngẫu nhiên. Việc chọn luật tốt nhất từ rất nhiều ứng viên tạo ra rủi ro lựa chọn quá mức (*selection bias*).

Có thể giảm rủi ro bằng cách:

- Dùng validation/test độc lập.
- Kiểm tra luật qua nhiều giai đoạn thời gian.
- Yêu cầu số đếm tối thiểu.
- Dùng kiểm định thống kê và điều chỉnh multiple testing khi phù hợp.
- Ưu tiên luật có giải thích nghiệp vụ và khả năng lặp lại.

Không nên diễn giải một luật có lift lớn là một phát hiện chắc chắn chỉ dựa trên một lần khai thác.

### 11.4. Luật kết hợp không chứng minh quan hệ nhân quả

Nếu khách mua bánh mì thường mua sữa, điều đó không có nghĩa mua bánh mì gây ra việc mua sữa. Hai mặt hàng có thể cùng tăng vì:

- Khách hàng đi mua bữa sáng.
- Một chương trình khuyến mãi chung.
- Cửa hàng đặt hai mặt hàng cạnh nhau.
- Mùa vụ hoặc thời điểm trong ngày.

Luật kết hợp mô tả đồng xuất hiện. Muốn kết luận tác động của một hành động, cần thiết kế hoặc phương pháp suy luận nhân quả riêng.

## 12. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ tăng min_confidence để giảm luật | Có thể loại luật hữu ích nhưng không giải quyết tập ứng viên lớn | Kết hợp min_support, max_len và ràng buộc |
| Đặt min_support quá cao | Bỏ mất quan hệ hiếm có ý nghĩa | Chọn từ số giao dịch tối thiểu và mục tiêu |
| Đặt min_support quá thấp | Sinh nhiều tập và luật yếu, tốn tài nguyên | Theo dõi số tập, số đếm và chi phí |
| Chỉ xếp hạng theo confidence | Consequent phổ biến có thể làm confidence cao | Xem lift, leverage và support |
| Chỉ xếp hạng theo lift | Luật rất hiếm có thể có lift cực cao nhưng không ổn định | Kết hợp support và số đếm antecedent |
| Bỏ qua chiều của luật | Confidence A⇒B và B⇒A có thể khác nhau | Xác định chiều theo mục tiêu nghiệp vụ |
| Cho phép tập quá dài | Tạo luật khó giải thích và khó hành động | Giới hạn max_len và số phần tử mỗi vế |
| Lấy top-k mà không ghi tiêu chí | Danh sách không tái lập và có thể thiên lệch | Ghi rõ metric, ngưỡng và cách xếp hạng |
| Đánh giá trên dữ liệu đã khai thác | Metric có thể lạc quan do lựa chọn trên cùng dữ liệu | Dùng validation/test hoặc chia theo thời gian |
| Coi luật là quan hệ nhân quả | Đồng xuất hiện không chứng minh nguyên nhân | Dùng thiết kế nhân quả nếu cần đo tác động |
| Bỏ qua số lần xuất hiện | Confidence từ vài giao dịch rất bất ổn | Báo cáo count và kiểm tra độ ổn định |

## 13. Quy trình thực hành đề xuất

1. **Xác định mục tiêu:** khám phá giỏ hàng, bán chéo, gợi ý sản phẩm hay tìm tổ hợp rủi ro.
2. **Chuẩn hóa giao dịch:** xác định một giao dịch là gì, xử lý sản phẩm trả lại, mã hàng trùng và dữ liệu thiếu.
3. **Thống kê dữ liệu:** số giao dịch, số mặt hàng, phân phối kích thước giỏ hàng và tần suất từng mặt hàng.
4. **Chọn min_support ban đầu:** chuyển số giao dịch tối thiểu thành tỷ lệ.
5. **Giới hạn max_len:** bắt đầu từ 2 hoặc 3 nếu chưa cần luật dài.
6. **Chạy Apriori hoặc FP-Growth:** ghi số tập phổ biến, thời gian và bộ nhớ.
7. **Chọn min_confidence:** quan sát số luật còn lại qua nhiều ngưỡng.
8. **Lọc theo lift/leverage:** loại luật không vượt mức nền hoặc không có mức tăng tuyệt đối đáng kể.
9. **Áp dụng ràng buộc:** chọn consequent, độ dài antecedent và danh mục có thể hành động.
10. **Xếp hạng:** dùng metric được xác định trước và kiểm tra luật dư thừa.
11. **Đánh giá ngoài mẫu:** tính lại metric trên validation hoặc giai đoạn tương lai.
12. **Xác nhận nghiệp vụ:** xem số giao dịch, chi phí, tính khả thi và rủi ro.
13. **Giám sát:** theo dõi support, confidence và lift khi dữ liệu thay đổi.

## 14. Bài tập tự luyện

### Bài 1 — Tính support, confidence và lift

Một cửa hàng có 5.000 giao dịch:

- 1.000 giao dịch chứa bánh mì.
- 800 giao dịch chứa sữa.
- 500 giao dịch chứa cả bánh mì và sữa.

Tính:

1. Support của luật bánh mì ⇒ sữa.
2. Confidence của luật.
3. Lift của luật.
4. Diễn giải lift.

### Bài 2 — Chọn min_support từ số đếm

Một hệ thống có 40.000 giao dịch. Nhóm phân tích muốn chỉ giữ các tập xuất hiện ít nhất 80 lần.

1. Tính min_support.
2. Nếu min_support tăng gấp đôi, số giao dịch tối thiểu thay đổi ra sao?
3. Vì sao không nên chọn support chỉ theo một con số mặc định?

### Bài 3 — Số luật từ một tập phổ biến

Một tập phổ biến có 5 mặt hàng.

1. Có tối đa bao nhiêu luật có hướng được sinh từ tập này?
2. Nếu max_len giảm từ 5 xuống 3, những tập nào không còn được khai thác?
3. Giới hạn độ dài có thể ảnh hưởng thế nào đến khả năng phát hiện luật?

### Bài 4 — Confidence cao nhưng lift thấp

Một consequent xuất hiện trong 90% giao dịch. Luật A ⇒ B có confidence 90%.

1. Tính lift.
2. Luật có cho thấy liên kết mạnh hơn mức nền không?
3. Vì sao cần xem support hoặc leverage?

### Bài 5 — Chọn bộ ngưỡng

Một cửa hàng có dữ liệu giao dịch lớn và muốn tìm luật bán chéo có thể hành động. Đề xuất:

1. Cách chọn min_support.
2. Cách chọn max_len ban đầu.
3. Cách thử min_confidence.
4. Cách dùng lift và số đếm để lọc.
5. Cách đánh giá luật trên giai đoạn tương lai.

### Đáp án tự đối chiếu

**Bài 1:**

\[
\operatorname{support}(A\Rightarrow B)
=\frac{500}{5.000}=0,10.
\]

\[
\operatorname{confidence}(A\Rightarrow B)
=\frac{500}{1.000}=0,50.
\]

\[
\operatorname{support}(B)=\frac{800}{5.000}=0,16.
\]

\[
\operatorname{lift}=\frac{0,50}{0,16}=3,125.
\]

Luật xuất hiện trong 10% giao dịch. Trong các giao dịch có bánh mì, 50% có sữa; tỷ lệ này gấp 3,125 lần mức nền của sữa.

**Bài 2:**

\[
\text{min\_support}=\frac{80}{40.000}=0,002.
\]

Nếu support tăng gấp đôi lên 0,004, số giao dịch tối thiểu tăng từ 80 lên 160. Ngưỡng phải phản ánh mục tiêu, số đếm đủ tin cậy và quan hệ hiếm cần tìm.

**Bài 3:**

\[
2^5-2=30
\]

luật có hướng. Nếu max_len = 3, các tập có 4 hoặc 5 mặt hàng không được khai thác. Điều này giảm số luật nhưng có thể bỏ các quan hệ chỉ xuất hiện khi nhiều mặt hàng cùng có mặt.

**Bài 4:**

\[
\operatorname{lift}=\frac{0,90}{0,90}=1.
\]

Luật không thể hiện liên kết vượt mức nền theo lift. Support và leverage giúp đánh giá luật xuất hiện thường xuyên đến đâu và mức tăng tuyệt đối so với độc lập.

**Bài 5:** Chuyển số giao dịch tối thiểu thành min_support; bắt đầu max_len bằng 2 hoặc 3 rồi tăng nếu cần; thử nhiều mức confidence và ghi số luật; yêu cầu lift vượt 1 cùng số đếm antecedent/joint đủ lớn; khai thác trên train và kiểm tra lại support, confidence, lift trên giai đoạn tương lai trước khi triển khai.

## 15. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Support** | Tỷ lệ giao dịch chứa toàn bộ tập mặt hàng hoặc cả hai vế của luật. |
| **Confidence** | Tỷ lệ giao dịch chứa consequent trong số giao dịch chứa antecedent. |
| **Lift** | Confidence chia cho support của consequent; đo liên kết so với mức nền. |
| **Leverage** | Chênh lệch support quan sát được và support kỳ vọng nếu độc lập. |
| **Conviction** | Độ đo liên quan đến mức vi phạm của luật so với kỳ vọng độc lập. |
| **min_support** | Ngưỡng tối thiểu để giữ tập phổ biến. |
| **min_confidence** | Ngưỡng confidence để giữ luật. |
| **min_threshold** | Ngưỡng áp dụng cho metric được chọn khi sinh luật trong mlxtend. |
| **max_len** | Giới hạn số mặt hàng trong tập phổ biến được khai thác. |
| **Apriori** | Khai thác tập phổ biến bằng sinh ứng viên và cắt tỉa theo support. |
| **FP-Growth** | Khai thác mẫu phổ biến dựa trên cấu trúc FP-tree. |
| **Top-k** | Giữ k luật đứng đầu theo tiêu chí xếp hạng đã định nghĩa. |
| **Anti-monotonicity** | Tập không phổ biến thì mọi tập cha của nó cũng không phổ biến. |
| **Validation** | Dữ liệu giữ lại để kiểm tra độ ổn định của luật sau khai thác. |

**Kết luận:** Kiểm soát số lượng luật kết hợp cần phối hợp ngưỡng support, confidence, lift, giới hạn độ dài và ràng buộc nghiệp vụ. Support quyết định tập nào đủ thường xuyên để được khai thác; confidence lọc luật theo xác suất đồng xuất hiện có điều kiện; lift và leverage giúp so sánh với mức nền. Ngưỡng quá cao có thể bỏ mất quan hệ hiếm nhưng quan trọng, còn ngưỡng quá thấp làm số tập và luật bùng nổ. Hãy chuyển support thành số giao dịch tối thiểu, giới hạn max_len, theo dõi số luật qua nhiều ngưỡng, kiểm tra số đếm và xác nhận độ ổn định trên dữ liệu ngoài mẫu trước khi triển khai.
