# Support, confidence, lift và giới hạn diễn giải

Một siêu thị muốn hiểu khách hàng thường mua những mặt hàng nào cùng nhau. Nếu nhiều giỏ hàng có cả cà phê và sữa, cửa hàng có thể cân nhắc đặt chúng gần nhau, tạo gợi ý mua kèm hoặc thiết kế một thử nghiệm khuyến mãi. Nhưng một con số “40% khách mua cà phê cũng mua sữa” chưa đủ để biết mối liên hệ đó mạnh đến đâu. Nếu 90% khách hàng vốn đã mua sữa, tỷ lệ 40% thậm chí còn thấp hơn mức nền.

**Association rule mining (khai phá luật kết hợp)** tìm các quan hệ đồng xuất hiện trong dữ liệu giao dịch. Ba chỉ số cơ bản là:

- **Support:** mức độ phổ biến của một tập mặt hàng hoặc một luật trong toàn bộ giao dịch.
- **Confidence:** tỷ lệ giao dịch có vế trái cũng có vế phải.
- **Lift:** mức độ đồng xuất hiện của hai vế so với mức kỳ vọng nếu chúng độc lập.

Mỗi chỉ số trả lời một câu hỏi khác nhau. Support giúp tránh các luật quá hiếm; confidence đo xác suất có điều kiện theo hướng luật; lift so sánh confidence với tỷ lệ nền của vế phải. Không chỉ số nào tự chứng minh quan hệ nhân quả.

Bài học thuộc chương **Luật kết hợp** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Luật kết hợp là một cách khám phá cấu trúc đồng xuất hiện để hỗ trợ phân tích và hình thành giả thuyết từ dữ liệu.

Sau bài học, bạn có thể:

- Biểu diễn dữ liệu giao dịch bằng transaction và itemset.
- Đọc một luật dạng tiền đề ⇒ hệ quả.
- Tính support, confidence và lift bằng tay.
- Phân biệt confidence với xác suất nền của consequent.
- Giải thích lift lớn hơn, bằng hoặc nhỏ hơn 1.
- Hiểu vì sao support và lift đối xứng nhưng confidence phụ thuộc hướng luật.
- Dùng Apriori hoặc FP-Growth để tìm frequent itemsets rồi sinh luật.
- Chọn ngưỡng support/confidence phù hợp với quy mô và mục tiêu.
- Nhận biết các giới hạn như luật hiếm, nhiễu, biến gây nhiễu, nhiều phép thử và ngộ nhận nhân quả.

## 1. Dữ liệu giao dịch và luật kết hợp

Một **transaction (giao dịch)** là một tập các mặt hàng hoặc sự kiện xuất hiện cùng nhau trong một đơn vị quan sát. Trong bài toán giỏ hàng, mỗi hóa đơn là một transaction.

Ví dụ:

| Mã giao dịch | Các mặt hàng |
| --- | --- |
| T1 | bánh mì, sữa |
| T2 | bánh mì, bơ, sữa |
| T3 | cà phê, sữa |
| T4 | bánh mì, bơ |
| T5 | cà phê, trà |

Một **itemset** là một tập gồm một hoặc nhiều mặt hàng. Ví dụ `{bánh mì}`, `{sữa}`, `{bánh mì, sữa}`.

Một **association rule (luật kết hợp)** có dạng:

$$
A\Rightarrow B,
$$

trong đó A là antecedent (vế trái/tiền đề), B là consequent (vế phải/hệ quả), và A, B là hai tập mặt hàng không giao nhau. Luật nói rằng các transaction chứa A có xu hướng đồng thời chứa B ở một mức độ nào đó.

Ví dụ:

$$
\{\text{bánh mì}\}\Rightarrow\{\text{sữa}\}.
$$

Luật không có nghĩa bánh mì làm khách hàng mua sữa. Nó chỉ mô tả một mẫu đồng xuất hiện trong dữ liệu đã quan sát.

### 1.1. Transaction matrix

Để khai phá luật, dữ liệu thường được chuyển thành ma trận nhị phân:

- 1 nếu mặt hàng xuất hiện trong transaction.
- 0 nếu mặt hàng không xuất hiện.

Ví dụ:

| Transaction | bánh mì | sữa | bơ | cà phê |
| --- | ---: | ---: | ---: | ---: |
| T1 | 1 | 1 | 0 | 0 |
| T2 | 1 | 1 | 1 | 0 |
| T3 | 0 | 1 | 0 | 1 |
| T4 | 1 | 0 | 1 | 0 |

Mỗi dòng là một transaction; mỗi cột là một item. Trong dữ liệu thực, ma trận thường rất thưa vì một hóa đơn chỉ chứa một phần nhỏ tổng số mặt hàng.

### 1.2. Ký hiệu xác suất

Gọi:

- N là tổng số transaction.
- \(supp(A)\) là tỷ lệ transaction chứa tất cả các item trong A.
- \(supp(A\cup B)\) là tỷ lệ transaction chứa đồng thời A và B.

Ta có thể xem support thực nghiệm như xác suất của sự kiện một transaction ngẫu nhiên chứa itemset:

$$
supp(A)\approx P(A).
$$

Các công thức tiếp theo dùng support thực nghiệm để ước lượng những xác suất này.

## 2. Support: luật xuất hiện phổ biến đến đâu?

Support của một itemset A là tỷ lệ transaction chứa toàn bộ các item trong A:

$$
supp(A)=
\frac{\#\{t:A\subseteq t\}}{N}.
$$

Với luật \(A\Rightarrow B\), support của luật là support của hợp hai vế:

$$
\boxed{
support(A\Rightarrow B)=supp(A\cup B)
}
$$

Nếu 8 trong 100 hóa đơn có cả cà phê và sữa:

$$
supp(\{\text{cà phê},\text{sữa}\})
=\frac{8}{100}=0,08=8\%.
$$

Có thể báo support count là 8 giao dịch hoặc relative support là 8%. Khi so sánh các tập dữ liệu có kích thước khác nhau, cần phân biệt hai cách biểu diễn này.

### 2.1. Support cho biết điều gì?

- Support cao: mẫu đồng xuất hiện xuất hiện thường xuyên trong tập giao dịch.
- Support thấp: mẫu hiếm, dù có thể thú vị hoặc quan trọng với một nhóm nhỏ.
- Support bằng 0: không có transaction nào chứa toàn bộ itemset.

Support giúp lọc các itemset quá hiếm để tránh tạo hàng triệu luật từ những sự kiện gần như không xuất hiện.

### 2.2. Giới hạn của support

Support thấp không đồng nghĩa luật vô ích. Ví dụ một mặt hàng y tế chuyên dụng có thể hiếm nhưng quan trọng. Ngược lại, support cao có thể chỉ phản ánh các mặt hàng phổ biến, không phải mối liên hệ đặc biệt.

Ngưỡng minimum support cần dựa trên:

- Quy mô dữ liệu.
- Tần suất xuất hiện có ý nghĩa nghiệp vụ.
- Khả năng xử lý số lượng itemsets.
- Mức độ quan trọng của các mặt hàng hiếm.

Không chọn ngưỡng chỉ vì một con số quen thuộc như 1% hoặc 5%.

## 3. Confidence: khi có A thì B xuất hiện bao nhiêu lần?

Confidence của luật \(A\Rightarrow B\) là tỷ lệ transaction chứa A đồng thời chứa B trong số các transaction có A:

$$
\boxed{
conf(A\Rightarrow B)
=\frac{supp(A\cup B)}{supp(A)}
}
$$

Theo xác suất có điều kiện:

$$
conf(A\Rightarrow B)\approx P(B\mid A).
$$

Ví dụ có 100 giao dịch:

- 20 giao dịch có cà phê.
- 10 giao dịch có sữa.
- 8 giao dịch có cả cà phê và sữa.

Khi đó:

$$
conf(\text{cà phê}\Rightarrow\text{sữa})
=\frac{8}{20}=0,4=40\%.
$$

Diễn giải: trong các giao dịch có cà phê, 40% cũng có sữa.

### 3.1. Confidence không phải support

Support của cặp cà phê và sữa là 8% trên toàn bộ giao dịch. Confidence của luật cà phê ⇒ sữa là 40% trong nhóm giao dịch có cà phê.

Hai mẫu số khác nhau:

- Support chia cho tổng số transaction N.
- Confidence chia cho số transaction chứa antecedent A.

Không thể nói “luật có confidence 40% nghĩa là 40% tất cả khách hàng mua cà phê và sữa”.

### 3.2. Confidence cao có thể gây hiểu nhầm

Giả sử 90% giao dịch đều có nước lọc. Một luật:

$$
\text{bánh mì}\Rightarrow\text{nước lọc}
$$

có confidence 92% nghe có vẻ rất mạnh. Nhưng tỷ lệ nền của nước lọc đã là 90%; việc có bánh mì chỉ làm xác suất tăng thêm một ít.

Confidence không tự điều chỉnh theo mức phổ biến của consequent. Đây là lý do cần thêm lift.

## 4. Lift: liên hệ mạnh hơn mức nền bao nhiêu?

Lift so sánh confidence của luật với support của consequent:

$$
\boxed{
lift(A\Rightarrow B)
=\frac{conf(A\Rightarrow B)}{supp(B)}
}
$$

Thay công thức confidence:

$$
lift(A\Rightarrow B)
=\frac{supp(A\cup B)}
{supp(A)supp(B)}.
$$

Theo xác suất:

$$
lift(A\Rightarrow B)
\approx\frac{P(B\mid A)}{P(B)}.
$$

Lift cho biết xác suất thấy B khi có A cao gấp bao nhiêu lần xác suất nền của B trong toàn bộ transaction.

### 4.1. Diễn giải lift

| Lift | Diễn giải thống kê |
| ---: | --- |
| \(>1\) | A và B đồng xuất hiện nhiều hơn mức kỳ vọng nếu độc lập |
| \(=1\) | Tần suất đồng xuất hiện phù hợp với độc lập theo ước lượng thực nghiệm |
| \(<1\) | A và B đồng xuất hiện ít hơn mức kỳ vọng nếu độc lập |

Lift lớn hơn 1 thể hiện liên hệ dương theo định nghĩa này; lift nhỏ hơn 1 thể hiện liên hệ âm. Lift bằng 1 không chứng minh hai biến độc lập trong mọi bối cảnh, đặc biệt khi chỉ quan sát một mẫu hữu hạn hoặc có các nhóm con khác nhau.

### 4.2. Ví dụ

Nếu:

- \(supp(\text{sữa})=0,10\).
- \(conf(\text{cà phê}\Rightarrow\text{sữa})=0,40\).

Thì:

$$
lift=\frac{0,40}{0,10}=4.
$$

Giao dịch có cà phê có xác suất chứa sữa gấp 4 lần tỷ lệ nền của sữa. Đây là liên hệ đồng xuất hiện mạnh hơn mức nền, nhưng chưa nói cà phê gây ra việc mua sữa.

### 4.3. Lift không phải phần trăm tăng

Lift bằng 4 nghĩa là tỷ số bằng 4 lần, không phải confidence tăng 4 điểm phần trăm hoặc 400 điểm phần trăm. Trong ví dụ, confidence là 40%, còn tỷ lệ nền là 10%; chênh lệch tuyệt đối là 30 điểm phần trăm.

## 5. Ví dụ tổng hợp: tính cả ba chỉ số

Xét 100 giao dịch:

| Sự kiện | Số giao dịch | Support |
| --- | ---: | ---: |
| Có cà phê (A) | 20 | 0,20 |
| Có sữa (B) | 10 | 0,10 |
| Có cả cà phê và sữa (A∩B) | 8 | 0,08 |
| Tổng số giao dịch | 100 | 1,00 |

### 5.1. Support của luật

$$
support(A\Rightarrow B)
=supp(A\cup B)=\frac{8}{100}=0,08.
$$

Luật xuất hiện trong 8% tất cả giao dịch.

### 5.2. Confidence của luật

$$
conf(A\Rightarrow B)
=\frac{0,08}{0,20}=0,40.
$$

Trong các giao dịch có cà phê, 40% có sữa.

### 5.3. Lift của luật

$$
lift(A\Rightarrow B)
=\frac{0,40}{0,10}=4.
$$

Xác suất có sữa trong nhóm mua cà phê cao gấp 4 lần tỷ lệ nền của sữa.

### 5.4. So với giả định độc lập

Nếu A và B độc lập, support kỳ vọng của cặp là:

$$
supp(A)supp(B)=0,20\times0,10=0,02.
$$

Tức chỉ 2% giao dịch được kỳ vọng chứa cả hai nếu độc lập. Quan sát thực tế là 8%, cao gấp 4 lần.

Đây cũng là cách nhìn trực tiếp của lift:

$$
lift=\frac{0,08}{0,02}=4.
$$

## 6. Hướng luật làm thay đổi confidence

Từ cùng một itemset `{cà phê, sữa}`, có thể tạo hai luật:

$$
A\Rightarrow B
\qquad\text{và}\qquad
B\Rightarrow A.
$$

Support của hai luật giống nhau vì cả hai cùng yêu cầu giao dịch chứa A và B:

$$
supp(A\cup B)=0,08.
$$

Lift cũng đối xứng:

$$
lift(A\Rightarrow B)
=\frac{supp(A\cup B)}{supp(A)supp(B)}
=lift(B\Rightarrow A).
$$

Nhưng confidence khác nhau:

$$
conf(A\Rightarrow B)=\frac{0,08}{0,20}=0,40,
$$

$$
conf(B\Rightarrow A)=\frac{0,08}{0,10}=0,80.
$$

Diễn giải:

- Trong giao dịch có cà phê, 40% có sữa.
- Trong giao dịch có sữa, 80% có cà phê.

Hai câu đều đúng với dữ liệu nhưng không thể đổi chỗ tùy ý. Confidence phụ thuộc antecedent; support và lift không phụ thuộc hướng khi chỉ đảo hai vế.

### 6.1. Hướng luật không phải hướng nhân quả

Việc viết A ⇒ B không có nghĩa A xảy ra trước B, cũng không có nghĩa A gây ra B. Hướng luật chỉ xác định mẫu nào đang được dùng làm điều kiện và mẫu nào là kết quả quan sát trong công thức confidence.

Muốn biết trình tự thời gian cần dữ liệu sự kiện có timestamp và phương pháp phân tích chuỗi. Muốn biết tác động nhân quả cần thiết kế nghiên cứu phù hợp, thường là thử nghiệm có kiểm soát hoặc phương pháp nhân quả với giả định được nêu rõ.

## 7. Một số chỉ số bổ sung

Support, confidence và lift là bộ ba cơ bản, nhưng khi cần xếp hạng luật có thể xem thêm:

### 7.1. Leverage

Leverage đo chênh lệch giữa support quan sát được và support kỳ vọng nếu hai vế độc lập:

$$
leverage(A\Rightarrow B)
=supp(A\cup B)-supp(A)supp(B).
$$

Trong ví dụ:

$$
leverage=0,08-(0,20\times0,10)=0,06.
$$

Nghĩa là tỷ lệ giao dịch chứa cả A và B cao hơn mức độc lập 6 điểm phần trăm.

Với hai biến nhị phân, leverage nằm trong khoảng \([-0,25;0,25]\). Giá trị dương biểu thị đồng xuất hiện nhiều hơn mức độc lập, âm biểu thị ít hơn; giá trị gần 0 có thể xuất hiện khi gần độc lập hoặc do các tỷ lệ biên rất nhỏ.

### 7.2. Conviction

Conviction đánh giá mức độ consequent vắng mặt trong những transaction có antecedent so với kỳ vọng:

$$
conviction(A\Rightarrow B)
=\frac{1-supp(B)}{1-conf(A\Rightarrow B)}.
$$

Trong ví dụ:

$$
conviction=\frac{1-0,10}{1-0,40}
=\frac{0,90}{0,60}=1,5.
$$

Conviction bằng 1 trong trường hợp confidence bằng support của consequent theo quan hệ độc lập; giá trị lớn hơn 1 có thể biểu thị luật có ít trường hợp A xuất hiện mà không có B hơn mức nền. Khi confidence bằng 1, mẫu số bằng 0 và conviction được xem là vô hạn.

### 7.3. Không nên xếp hạng bằng một chỉ số duy nhất

- Support ưu tiên mẫu phổ biến.
- Confidence ưu tiên xác suất consequent trong nhóm antecedent.
- Lift ưu tiên mức tăng tương đối so với tỷ lệ nền.
- Leverage ưu tiên chênh lệch tuyệt đối so với độc lập.
- Conviction nhấn mạnh mức độ tránh các trường hợp antecedent xuất hiện mà consequent vắng mặt.

Một luật có lift cao có thể có support cực thấp; một luật có confidence cao có thể chỉ vì consequent phổ biến. Hãy dùng nhiều chỉ số và ngữ cảnh nghiệp vụ để sàng lọc.

## 8. Tìm frequent itemsets trước khi sinh luật

Nếu có M mặt hàng, số tập con không rỗng có thể lên tới:

$$
2^M-1.
$$

Khi M lớn, việc tính support cho mọi itemset là không khả thi. Thuật toán khai phá frequent itemsets tận dụng cấu trúc của support để loại bỏ nhiều ứng viên.

### 8.1. Minimum support

Một itemset được gọi là frequent nếu support của nó không nhỏ hơn ngưỡng minimum support đã chọn:

$$
supp(X)\ge min\_support.
$$

Ngưỡng có thể được biểu diễn dưới dạng tỷ lệ hoặc số đếm tùy thư viện. Cần đọc rõ API đang yêu cầu relative support hay absolute count.

### 8.2. Apriori và tính chất downward closure

Apriori dựa trên tính chất:

> Nếu một itemset là frequent, mọi tập con không rỗng của nó cũng phải frequent.

Tương đương, nếu một itemset không đạt minimum support thì mọi superset chứa nó cũng không thể đạt ngưỡng đó.

Ví dụ, nếu `{cà phê, sữa}` không frequent thì `{cà phê, sữa, bánh mì}` cũng không thể frequent. Thuật toán dùng tính chất này để cắt tỉa ứng viên trước khi đếm support.

### 8.3. FP-Growth

FP-Growth nén dữ liệu giao dịch vào cấu trúc FP-tree và khai phá các mẫu phổ biến bằng cách chia bài toán theo các item suffix. Thuật toán tránh sinh nhiều ứng viên tường minh như Apriori và có thể hiệu quả hơn trên một số dữ liệu.

Apriori dễ hiểu và phù hợp để học nguyên lý; FP-Growth là lựa chọn đáng cân nhắc khi số ứng viên của Apriori tăng mạnh. Hiệu năng thực tế phụ thuộc số item, mật độ giao dịch và cấu trúc dữ liệu.

## 9. Sinh luật và chọn ngưỡng

Sau khi tìm frequent itemsets, ta tách mỗi itemset X đủ lớn thành antecedent và consequent không rỗng. Với một itemset X, có thể sinh luật:

$$
A\Rightarrow X\setminus A,
\qquad \varnothing\ne A\subset X.
$$

Sau đó tính confidence, lift và các chỉ số khác cho từng luật.

### 9.1. Minimum confidence

Minimum confidence lọc luật:

$$
conf(A\Rightarrow B)\ge min\_confidence.
$$

Ngưỡng này giúp bỏ các luật có tỷ lệ consequent trong nhóm antecedent quá thấp. Tuy nhiên, confidence cao không bảo đảm lift cao hoặc luật phổ biến.

### 9.2. Kết hợp nhiều ngưỡng

Một quy trình sàng lọc có thể:

1. Dùng minimum support để tìm itemsets đủ phổ biến.
2. Sinh luật và lọc minimum confidence.
3. Xem lift/leverage để so với mức nền.
4. Kiểm tra số lượng transaction hỗ trợ luật.
5. Xếp hạng theo mục tiêu nghiệp vụ và kiểm tra ổn định.

Không nên chọn ngưỡng bằng cách nhìn kết quả test nhiều lần. Nếu luật được dùng cho dự đoán hoặc chiến dịch tương lai, hãy đánh giá trên giai đoạn thời gian giữ riêng.

### 9.3. Độ dài luật

Luật có nhiều item ở antecedent có thể cụ thể và dễ hành động, nhưng thường có support thấp và khó giải thích. Luật quá ngắn có thể phổ biến nhưng chung chung. Nên giới hạn số item hoặc độ dài luật theo khả năng hành động, không chỉ theo metric.

## 10. Giới hạn diễn giải: association không phải causation

Đây là giới hạn quan trọng nhất của luật kết hợp. Support, confidence và lift mô tả đồng xuất hiện trong dữ liệu quan sát. Chúng không chứng minh một item làm phát sinh item khác.

### 10.1. Biến gây nhiễu

Giả sử khách hàng mua cà phê và sữa nhiều vào buổi sáng. Có thể thời điểm mua là biến gây nhiễu:

- Buổi sáng làm tăng khả năng mua cà phê.
- Buổi sáng cũng làm tăng khả năng mua sữa.
- Hai mặt hàng đồng xuất hiện dù không có quan hệ nhân quả trực tiếp giữa chúng.

Nếu không phân tầng hoặc kiểm soát yếu tố thời gian, luật có thể gán một liên hệ mạnh cho hai mặt hàng.

### 10.2. Đảo chiều Simpson

Một mối liên hệ tổng thể có thể thay đổi hoặc đảo chiều khi chia dữ liệu theo nhóm. Ví dụ, hai mặt hàng có lift lớn trong toàn bộ dữ liệu vì chúng phổ biến ở nhóm khách hàng mua sắm thường xuyên; trong từng nhóm khách hàng ít/nhiều mua, lift có thể gần 1 hoặc nhỏ hơn 1.

Khi luật có vẻ mạnh, hãy kiểm tra theo:

- Nhóm khách hàng.
- Cửa hàng/khu vực.
- Thời điểm hoặc mùa vụ.
- Kênh bán hàng.
- Loại đơn hàng hoặc chiến dịch.

Không gộp các nhóm khác nhau rồi mặc định một luật chung áp dụng cho tất cả.

### 10.3. Dữ liệu ghi nhận không đầy đủ

Một mặt hàng không xuất hiện trong hóa đơn có thể vì:

- Khách hàng không mua.
- Mặt hàng hết hàng.
- Giao dịch diễn ra ở kênh không ghi nhận.
- Dữ liệu bị thiếu hoặc hệ thống chỉ lưu một phần mặt hàng.

Support và confidence chỉ đúng theo cách dữ liệu được ghi nhận. Cần hiểu quy trình thu thập trước khi diễn giải.

## 11. Luật hiếm, lift cao và độ bất định

Lift có thể rất cao khi consequent rất hiếm. Ví dụ, trong 10.000 giao dịch, B xuất hiện 2 lần, A xuất hiện 100 lần và chỉ có 1 giao dịch chứa cả A lẫn B. Khi đó support(A)=0,01, support(B)=0,0002 và support(A∪B)=0,0001; lift bằng \(0,0001/(0,01\times0,0002)=50\), dù chỉ có một giao dịch hỗ trợ luật.

Một vài transaction có thể làm confidence và lift thay đổi mạnh. Với luật hiếm:

- Báo support count bên cạnh support tỷ lệ.
- Kiểm tra luật trên giai đoạn hoặc mẫu dữ liệu khác.
- Dùng bootstrap/resampling để xem độ ổn định của chỉ số.
- Cân nhắc khoảng tin cậy cho xác suất có điều kiện.
- Không đưa ra quyết định lớn chỉ từ lift cao.

Ngược lại, luật có support lớn có thể rất ổn định nhưng không nhất thiết mang lại giá trị mới nếu hai item vốn đều phổ biến.

## 12. Nhiều luật được thử và nguy cơ phát hiện ngẫu nhiên

Khi khai phá hàng nghìn hoặc hàng triệu luật, một số luật sẽ có support/confidence/lift cao chỉ do ngẫu nhiên. Đây là vấn đề nhiều phép thử (multiple comparisons).

Các biện pháp thực tế:

- Đặt ngưỡng support tối thiểu phù hợp để giảm luật quá hiếm.
- Giới hạn độ dài luật và số item theo nghiệp vụ.
- Kiểm tra các luật nổi bật trên dữ liệu độc lập hoặc giai đoạn thời gian khác.
- Dùng resampling để đánh giá độ ổn định.
- Nếu thực hiện kiểm định thống kê cho nhiều luật, xem xét điều chỉnh multiple testing như false discovery rate.
- Báo số luật đã thử và cách chọn luật cuối.

Một luật xuất hiện ở nhiều lần chạy với dữ liệu gần nhau có thể ổn định hơn, nhưng vẫn không chứng minh quan hệ nhân quả.

## 13. Thực hành Python với mlxtend

Ví dụ sau biến danh sách giao dịch thành ma trận one-hot, tìm frequent itemsets bằng Apriori rồi sinh luật. Cài thư viện nếu môi trường chưa có:

```bash
pip install mlxtend pandas
```

### 13.1. Chuẩn bị dữ liệu

```python
import pandas as pd
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

transactions = [
    ["bread", "milk", "butter"],
    ["bread", "milk"],
    ["bread", "butter"],
    ["milk", "butter"],
    ["bread", "milk", "butter"],
    ["bread", "milk"],
    ["bread", "eggs"],
    ["milk", "eggs"],
    ["bread", "milk", "eggs"],
    ["bread", "butter"],
    ["milk", "butter"],
    ["bread", "milk", "butter"],
]

encoder = TransactionEncoder()
encoded = encoder.fit(transactions).transform(transactions)
basket = pd.DataFrame(encoded, columns=encoder.columns_)

print(basket.head())
```

Mỗi dòng của `basket` là một giao dịch; mỗi cột là một mặt hàng với giá trị True/False. Dữ liệu cần được làm sạch trước, ví dụ chuẩn hóa tên mặt hàng, loại giao dịch rỗng hoặc trùng do lỗi ghi nhận theo quy tắc nghiệp vụ.

### 13.2. Tìm frequent itemsets

```python
frequent_itemsets = apriori(
    basket,
    min_support=0.15,
    use_colnames=True,
    max_len=3,
)

frequent_itemsets = frequent_itemsets.sort_values(
    "support",
    ascending=False,
)

print(frequent_itemsets)
```

`min_support=0.15` nghĩa là itemset phải xuất hiện trong ít nhất 15% transaction. `max_len=3` giới hạn itemset tối đa ba mặt hàng trong ví dụ để số luật dễ quan sát; dữ liệu thật cần chọn giới hạn theo mục tiêu.

### 13.3. Sinh luật kết hợp

```python
rules = association_rules(
    frequent_itemsets,
    num_itemsets=len(basket),
    metric="confidence",
    min_threshold=0.3,
)

columns = [
    "antecedents",
    "consequents",
    "support",
    "confidence",
    "lift",
    "leverage",
    "conviction",
]

rules = rules[columns].sort_values(
    ["lift", "confidence", "support"],
    ascending=[False, False, False],
)

print(rules.head(20))
```

Hàm `association_rules` tạo các hướng luật có thể từ frequent itemsets. Trong ví dụ, ta lọc theo confidence; sau đó sắp xếp để xem lift, confidence và support cùng lúc. Tham số `num_itemsets` là số transaction trong dữ liệu gốc, cần thiết ở các phiên bản mlxtend mới hỗ trợ xử lý giá trị thiếu.

### 13.4. Lọc luật theo nhiều điều kiện

```python
selected_rules = rules[
    (rules["support"] >= 0.15)
    & (rules["confidence"] >= 0.4)
    & (rules["lift"] > 1.2)
].copy()

print(selected_rules)
```

Các ngưỡng trên chỉ minh họa cách lọc. Chúng không phải tiêu chuẩn chung cho mọi ngành hoặc mọi kích thước dữ liệu. Hãy xem số giao dịch hỗ trợ luật và kiểm tra luật trên dữ liệu độc lập trước khi hành động.

### 13.5. Tính lại một luật cụ thể để kiểm tra

```python
antecedent = {"bread"}
consequent = {"milk"}

support_a = basket[list(antecedent)].all(axis=1).mean()
support_b = basket[list(consequent)].all(axis=1).mean()
support_ab = basket[list(antecedent | consequent)].all(axis=1).mean()

confidence = support_ab / support_a
lift = confidence / support_b

print({
    "support": support_ab,
    "confidence": confidence,
    "lift": lift,
})
```

Đoạn mã giả định antecedent và consequent không giao nhau. Với itemset nhiều phần tử, `.all(axis=1)` kiểm tra một transaction có chứa toàn bộ các item trong tập đó hay không.

## 14. Quy trình sử dụng luật kết hợp có trách nhiệm

1. **Xác định đơn vị giao dịch:** hóa đơn, phiên truy cập, đơn hàng hay một khoảng thời gian.
2. **Làm sạch item:** thống nhất mã, tên, đơn vị và cách xử lý giao dịch trả hàng/hủy.
3. **Tạo transaction matrix:** mỗi hàng là một transaction, mỗi cột là một item.
4. **Chọn minimum support:** cân bằng độ phổ biến, mặt hàng hiếm và số lượng itemsets.
5. **Khai phá frequent itemsets:** dùng Apriori hoặc FP-Growth.
6. **Sinh luật:** tách itemset thành antecedent và consequent không giao nhau.
7. **Sàng lọc nhiều chỉ số:** support, confidence, lift; có thể xem leverage và conviction.
8. **Kiểm tra độ ổn định:** so sánh giữa các giai đoạn, nhóm và mẫu resampling.
9. **Đánh giá giá trị thực tế:** xem luật có mới, có thể hành động và có phù hợp chi phí không.
10. **Thử nghiệm trước khi triển khai:** nếu muốn khẳng định tác động của gợi ý hoặc khuyến mãi, thiết kế thử nghiệm phù hợp.

### 14.1. Checklist trước khi chia sẻ một luật

- Support count và support tỷ lệ là bao nhiêu?
- Confidence được tính theo đúng hướng luật chưa?
- Lift được so với support của consequent chưa?
- Consequent có phổ biến sẵn không?
- Luật có dựa trên quá ít giao dịch không?
- Kết quả có thay đổi mạnh theo thời gian hoặc nhóm không?
- Có biến gây nhiễu hoặc thiên lệch thu thập dữ liệu không?
- Luật đã được kiểm tra trên dữ liệu độc lập chưa?
- Cách diễn giải có tránh ngôn ngữ nhân quả khi chưa có bằng chứng không?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Support.** Có 500 giao dịch, trong đó 35 giao dịch chứa cả trà và bánh. Tính support của itemset `{trà, bánh}`.

**Bài 2 — Confidence.** Có 80 giao dịch chứa cà phê; 28 trong số đó cũng chứa sữa. Tính confidence của luật cà phê ⇒ sữa.

**Bài 3 — Lift.** Confidence của luật bánh mì ⇒ bơ là 0,45; support của bơ là 0,15. Tính lift và diễn giải.

**Bài 4 — Độc lập.** Nếu support(A)=0,2, support(B)=0,3 và support(A∪B)=0,06, lift bằng bao nhiêu? Hai item có đồng xuất hiện nhiều hơn mức kỳ vọng độc lập không?

**Bài 5 — Đổi hướng.** Có 100 giao dịch; A xuất hiện trong 25, B xuất hiện trong 20, cả hai xuất hiện trong 10. Tính confidence A ⇒ B và B ⇒ A. Lift của hai hướng có khác nhau không?

**Bài 6 — Confidence cao nhưng lift thấp.** Consequent xuất hiện trong 95% giao dịch; một luật có confidence 96%. Tính lift. Confidence cao có đủ để kết luận liên hệ mạnh không?

**Bài 7 — Leverage.** Support(A)=0,4, support(B)=0,25 và support(A∪B)=0,14. Tính leverage và diễn giải dấu của nó.

**Bài 8 — Apriori.** Nếu `{A,B}` không đạt minimum support, itemset `{A,B,C}` có thể đạt không? Giải thích bằng downward closure.

**Bài 9 — Nhân quả.** Một luật cho thấy người mua cà phê thường mua sữa. Nêu hai lý do vì sao chưa thể kết luận cà phê làm tăng việc mua sữa và một cách kiểm tra tiếp theo.

### Tự đối chiếu đáp án

1. \(support=35/500=0,07=7\%\).
2. \(confidence=28/80=0,35=35\%\).
3. \(lift=0,45/0,15=3\). Trong nhóm có bánh mì, xác suất có bơ gấp 3 lần tỷ lệ nền của bơ; đây là liên hệ đồng xuất hiện, không phải nhân quả.
4. \(lift=0,06/(0,2\times0,3)=1\). Support cặp đúng bằng tích support biên, phù hợp với độc lập theo ước lượng thực nghiệm.
5. \(conf(A⇒B)=10/25=0,4\); \(conf(B⇒A)=10/20=0,5\). Lift cả hai hướng bằng \(0,10/(0,25\times0,20)=2\), không đổi khi đảo hướng.
6. \(lift=0,96/0,95\approx1,011\). Confidence cao chủ yếu vì B vốn rất phổ biến; lift chỉ nhỉnh hơn 1 nên liên hệ tăng tương đối rất nhỏ.
7. \(leverage=0,14-(0,4\times0,25)=0,04\). Dấu dương cho thấy cặp xuất hiện nhiều hơn mức kỳ vọng độc lập 4 điểm phần trăm.
8. Không. Nếu `{A,B}` không frequent thì mọi superset chứa nó, gồm `{A,B,C}`, cũng không thể frequent vì support của superset không thể lớn hơn support của subset.
9. Có thể có biến gây nhiễu như thời điểm mua hoặc loại cửa hàng; dữ liệu có thể phản ánh nhóm khách hàng khác nhau hoặc thiên lệch ghi nhận. Có thể phân tầng/kiểm tra theo nhóm và thời gian, sau đó chạy thử nghiệm có kiểm soát nếu muốn đo tác động của gợi ý/khuyến mãi.

## Ghi nhớ

Support đo tỷ lệ transaction chứa toàn bộ itemset; confidence của A ⇒ B là support(A∪B) chia support(A), tương ứng xác suất có B khi đã có A; lift chia confidence cho support(B) để so với mức nền. Lift lớn hơn 1 biểu thị đồng xuất hiện dương so với giả định độc lập, bằng 1 phù hợp mức độc lập theo ước lượng và nhỏ hơn 1 biểu thị đồng xuất hiện thấp hơn mức nền. Support và lift không đổi khi đảo hai vế, nhưng confidence thay đổi theo hướng. Apriori và FP-Growth tìm frequent itemsets trước khi sinh luật. Luật kết hợp chỉ mô tả association trong dữ liệu quan sát; cần kiểm tra số giao dịch hỗ trợ, độ ổn định, biến gây nhiễu và dữ liệu độc lập, không diễn giải thành quan hệ nhân quả.
