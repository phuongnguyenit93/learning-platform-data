# Bất đẳng thức Markov cho biến ngẫu nhiên không âm

Bất đẳng thức Markov (Markov's inequality) biến một thông tin về kỳ vọng thành một cận trên cho xác suất một biến ngẫu nhiên nhận giá trị lớn. Nếu \(X\) không âm và \(a>0\), thì:

\[
\boxed{\Pr(X\geq a)\leq\frac{\mathbb{E}[X]}{a}}
\]

Kết quả này chỉ cần biết kỳ vọng của \(X\), không cần biết đầy đủ phân phối xác suất. Trong phân tích thuật toán, nó có thể chuyển một cận về thời gian chạy kỳ vọng, số phép so sánh hoặc số va chạm thành một cận xác suất cho việc chi phí vượt ngưỡng.

Markov là một cận tổng quát và đôi khi khá lỏng. Nó không nói xác suất thực sự bằng tỷ số ở vế phải; nó chỉ bảo đảm xác suất không vượt quá tỷ số đó. Điều kiện không âm và ngưỡng dương là thiết yếu.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Cận xác suất**. Nội dung trình bày phát biểu, chứng minh, cách áp dụng, ví dụ về chi phí thuật toán, mối liên hệ với Chebyshev và những giới hạn cần lưu ý.

## 1. Phát biểu của bất đẳng thức Markov

Cho \(X\) là biến ngẫu nhiên không âm:

\[
X\geq0
\]

và có kỳ vọng hữu hạn. Với mọi ngưỡng \(a>0\):

\[
\Pr(X\geq a)\leq\frac{\mathbb{E}[X]}{a}
\]

Có thể viết cận xác suất trong khoảng hợp lệ:

\[
\Pr(X\geq a)
\leq
\min\left(1,\frac{\mathbb{E}[X]}{a}\right)
\]

Vế phải không thể vượt 1 vì xác suất luôn nằm trong \([0,1]\). Nếu \(\mathbb{E}[X]/a\geq1\), cận Markov vẫn đúng nhưng không cung cấp thông tin tốt hơn cận hiển nhiên là 1.

Ý nghĩa trực quan: nếu trung bình một đại lượng không âm nhỏ, thì xác suất đại lượng đó đạt đến một ngưỡng rất lớn phải bị giới hạn. Một lượng nhỏ giá trị trung bình không thể thường xuyên đi kèm với các giá trị vượt ngưỡng rất cao.

### Ví dụ nhanh

Giả sử số phép so sánh \(C\) của một thuật toán ngẫu nhiên không âm và:

\[
\mathbb{E}[C]\leq 40
\]

Khi chọn ngưỡng \(a=200\):

\[
\Pr(C\geq200)
\leq
\frac{40}{200}
=0{,}2
\]

Vì vậy xác suất thực hiện ít nhất 200 phép so sánh không vượt quá 20%. Đây là một bảo đảm, không phải dự đoán rằng xác suất đúng bằng 20%.

## 2. Chứng minh bằng biến chỉ thị

Đặt sự kiện:

\[
A=\{X\geq a\}
\]

Gọi \(I_A\) là biến chỉ thị của sự kiện \(A\):

\[
I_A=
\begin{cases}
1 & \text{nếu }X\geq a\\
0 & \text{nếu }X<a
\end{cases}
\]

Vì \(X\geq0\), ta có bất đẳng thức điểm một:

\[
X\geq a I_A
\]

Thật vậy:

- Nếu \(X\geq a\), thì \(I_A=1\) và \(X\geq a\).
- Nếu \(X<a\), thì \(I_A=0\) và \(X\geq0=aI_A\).

Lấy kỳ vọng hai vế:

\[
\mathbb{E}[X]\geq a\mathbb{E}[I_A]
\]

Kỳ vọng của biến chỉ thị bằng xác suất sự kiện:

\[
\mathbb{E}[I_A]=\Pr(A)=\Pr(X\geq a)
\]

Do đó:

\[
\mathbb{E}[X]\geq a\Pr(X\geq a)
\]

Chia hai vế cho \(a>0\):

\[
\boxed{\Pr(X\geq a)\leq\frac{\mathbb{E}[X]}{a}}
\]

Chứng minh không cần giả sử \(X\) có phân phối rời rạc, liên tục hay có dạng cụ thể nào. Chỉ cần \(X\) không âm và kỳ vọng tồn tại hữu hạn.

## 3. Chứng minh bằng cách tách kỳ vọng theo sự kiện

Có thể nhìn cùng lập luận dưới dạng phân rã kỳ vọng:

\[
\mathbb{E}[X]
=
\mathbb{E}[X\mid A]\Pr(A)
+
\mathbb{E}[X\mid \overline A]\Pr(\overline A)
\]

Trên sự kiện \(A=\{X\geq a\}\), giá trị \(X\) ít nhất bằng \(a\). Trên sự kiện đối lập, \(X\) vẫn không âm. Vì vậy:

\[
\mathbb{E}[X]
\geq a\Pr(A)+0\cdot\Pr(\overline A)
\]

Suy ra:

\[
\Pr(A)\leq\frac{\mathbb{E}[X]}{a}
\]

Cách chứng minh này nhấn mạnh hai phần của điều kiện: giá trị trên sự kiện vượt ngưỡng ít nhất bằng ngưỡng, còn ngoài sự kiện thì biến không thể đóng góp giá trị âm để triệt tiêu phần đó.

## 4. Vì sao điều kiện không âm là bắt buộc?

Nếu \(X\) có thể nhận giá trị âm, lập luận \(X\geq aI_A\) có thể sai ngoài sự kiện \(A\). Giá trị âm có thể làm giảm kỳ vọng, dù biến vẫn có xác suất đáng kể vượt ngưỡng.

Ví dụ, xét biến ngẫu nhiên:

\[
X=
\begin{cases}
1 & \text{với xác suất }1/2\\
-1 & \text{với xác suất }1/2
\end{cases}
\]

Ta có \(\mathbb{E}[X]=0\), nhưng:

\[
\Pr(X\geq1)=\frac12
\]

Nếu áp dụng sai công thức Markov, ta sẽ nhận được:

\[
\frac12\leq\frac01=0
\]

điều này vô lý. Biến có giá trị âm nên không thỏa giả thiết của bất đẳng thức.

Nếu cần áp dụng một cận kiểu Markov cho biến có dấu, có thể biến đổi sang một đại lượng không âm, chẳng hạn \(|X|\) hoặc \((X-\mathbb{E}[X])^2\). Cách thứ hai dẫn đến bất đẳng thức Chebyshev.

## 5. Chọn ngưỡng để đạt xác suất mong muốn

Từ:

\[
\Pr(X\geq a)\leq\frac{\mathbb{E}[X]}{a}
\]

ta có thể chọn ngưỡng theo mục tiêu xác suất.

Muốn xác suất vượt ngưỡng không quá \(\delta\), với \(0<\delta<1\), chỉ cần chọn:

\[
a\geq\frac{\mathbb{E}[X]}{\delta}
\]

Khi đó:

\[
\Pr\left(
X\geq\frac{\mathbb{E}[X]}{\delta}
\right)
\leq\delta
\]

Ví dụ, nếu thời gian chạy \(T\) có kỳ vọng không vượt quá 30 mili giây, chọn \(\delta=0{,}05\):

\[
\Pr(T\geq600\text{ ms})\leq0{,}05
\]

Kết quả cho biết xác suất thời gian chạy đạt ít nhất 600 ms không vượt quá 5% theo mô hình đã dùng để tính kỳ vọng.

Đây là một cách chuyển cận kỳ vọng thành cận đuôi (tail bound). Cận thường trở nên hữu ích khi ngưỡng lớn hơn kỳ vọng nhiều lần.

## 6. Ví dụ 1: thời gian chạy của thuật toán ngẫu nhiên

Giả sử \(T\) là thời gian chạy của một thuật toán ngẫu nhiên, đo bằng mili giây. Thời gian không âm và nhóm phân tích đã chứng minh:

\[
\mathbb{E}[T]\leq12
\]

Muốn giới hạn xác suất thuật toán mất ít nhất 100 ms:

\[
\Pr(T\geq100)
\leq
\frac{\mathbb{E}[T]}{100}
\leq
\frac{12}{100}
=0{,}12
\]

Do đó:

\[
\Pr(T\geq100\text{ ms})\leq12\%
\]

Kết luận không khẳng định thuật toán luôn chạy dưới 100 ms. Nó cho phép có các lần chạy chậm hơn, nhưng xác suất của chúng bị chặn trên bởi 12%.

Nếu thay ngưỡng bằng 24 ms:

\[
\Pr(T\geq24)\leq\frac{12}{24}=0{,}5
\]

Cận này yếu hơn về ý nghĩa vận hành vì ngưỡng chỉ gấp đôi kỳ vọng. Markov thường cần ngưỡng lớn hơn đáng kể so với kỳ vọng để tạo ra một xác suất nhỏ.

## 7. Ví dụ 2: số va chạm trong bảng băm

Gọi \(C\) là số cặp khóa va chạm trong một bảng băm. Đây là biến không âm. Giả sử đã tính được:

\[
\mathbb{E}[C]\leq3{,}5
\]

Muốn giới hạn xác suất có ít nhất 14 cặp va chạm:

\[
\Pr(C\geq14)
\leq
\frac{3{,}5}{14}
=0{,}25
\]

Vậy xác suất có từ 14 cặp va chạm trở lên không vượt quá 25%.

Nếu mục tiêu là cận xác suất 5%, chọn ngưỡng:

\[
a=\frac{3{,}5}{0{,}05}=70
\]

và suy ra:

\[
\Pr(C\geq70)\leq0{,}05
\]

Trong bài toán thực tế, số cặp va chạm là số nguyên. Có thể điều chỉnh ngưỡng nguyên theo sự kiện cần giới hạn, nhưng phải giữ đúng cách viết \(C\geq a\) hoặc \(C>a\).

## 8. Ví dụ 3: số phép so sánh và biến chỉ thị

Giả sử \(C\) là số phép so sánh của một thuật toán và có thể biểu diễn:

\[
C=\sum_{i=1}^{n}I_i
\]

Trong đó \(I_i=1\) nếu phép so sánh thứ \(i\) xảy ra, ngược lại bằng 0.

Nhờ tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[C]
=
\sum_{i=1}^{n}\Pr(I_i=1)
\]

Giả sử phép tính này cho:

\[
\mathbb{E}[C]\leq2n
\]

Áp dụng Markov với ngưỡng \(a=10n\):

\[
\Pr(C\geq10n)
\leq
\frac{2n}{10n}
=0{,}2
\]

Vì vậy, xác suất thuật toán thực hiện ít nhất \(10n\) phép so sánh không vượt quá 20%.

Lập luận gồm hai bước độc lập về vai trò:

1. Dùng biến chỉ thị và tính tuyến tính để tìm kỳ vọng số phép so sánh.
2. Dùng Markov để chuyển cận kỳ vọng đó thành cận xác suất vượt ngưỡng.

Không cần các biến chỉ thị \(I_i\) độc lập để tính kỳ vọng tổng. Điều kiện không âm được thỏa vì số phép so sánh luôn không âm.

## 9. Markov có thể đạt dấu bằng

Bất đẳng thức Markov là cận tổng quát và có thể chặt trong một số phân phối.

Cho biến ngẫu nhiên:

\[
X=
\begin{cases}
a & \text{với xác suất }p\\
0 & \text{với xác suất }1-p
\end{cases}
\]

với \(a>0\) và \(0\leq p\leq1\).

Khi đó:

\[
\mathbb{E}[X]=ap
\]

và:

\[
\Pr(X\geq a)=p
\]

Vế phải của Markov:

\[
\frac{\mathbb{E}[X]}{a}
=\frac{ap}{a}=p
\]

Do đó:

\[
\Pr(X\geq a)
=
\frac{\mathbb{E}[X]}{a}
\]

Dấu bằng xảy ra. Điều này cho thấy nếu chỉ biết \(X\geq0\) và kỳ vọng của nó, không thể mong đợi một cận tổng quát tốt hơn trong mọi trường hợp.

## 10. Cận Markov thường lỏng vì sao?

Markov chỉ sử dụng một thông tin về phân phối: kỳ vọng. Nó không biết biến ngẫu nhiên tập trung quanh trung bình hay có đuôi rất dài.

Hai biến có cùng kỳ vọng có thể có phân phối rất khác nhau:

- Một biến gần như luôn nhận giá trị quanh kỳ vọng.
- Một biến thường bằng 0 nhưng thỉnh thoảng nhận giá trị rất lớn.

Với cùng một ngưỡng, xác suất vượt ngưỡng của hai biến có thể khác nhau đáng kể. Markov phải đưa ra một cận đúng cho cả hai nên đôi khi không chặt.

Ví dụ, nếu \(\mathbb{E}[T]=10\) và ngưỡng là 20, Markov chỉ cho:

\[
\Pr(T\geq20)\leq\frac12
\]

Một phân tích chi tiết hơn có thể chứng minh xác suất thực tế chỉ là 1% hoặc nhỏ hơn. Nhưng để đạt cận tốt hơn, ta cần thêm thông tin như phương sai, tính độc lập, moment cao hơn hoặc cấu trúc của phân phối.

Không nên diễn giải cận Markov là xác suất dự kiến. Nếu cận là 50%, xác suất thực tế có thể là 0%, 0,1% hoặc 50%.

## 11. Từ Markov đến Chebyshev

Bất đẳng thức Chebyshev có thể được chứng minh bằng cách áp dụng Markov cho bình phương độ lệch.

Giả sử \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn:

\[
\operatorname{Var}(X)
=
\mathbb{E}[(X-\mu)^2]
\]

Đặt:

\[
Y=(X-\mu)^2
\]

Ta có \(Y\geq0\). Với \(r>0\):

\[
\Pr(|X-\mu|\geq r)
=
\Pr((X-\mu)^2\geq r^2)
\]

Áp dụng Markov cho \(Y\) với ngưỡng \(r^2\):

\[
\Pr(|X-\mu|\geq r)
\leq
\frac{\mathbb{E}[(X-\mu)^2]}{r^2}
\]

Suy ra:

\[
\boxed{
\Pr(|X-\mu|\geq r)
\leq
\frac{\operatorname{Var}(X)}{r^2}
}
\]

Markov chỉ cần kỳ vọng của biến không âm. Chebyshev dùng thêm thông tin về phương sai để giới hạn độ lệch quanh trung bình. Vì vậy, Chebyshev thường cho cận tốt hơn khi phương sai nhỏ.

## 12. So sánh Markov với một số cận khác

| Cận | Đại lượng cần biết | Điều kiện chính | Dạng cận |
|---|---|---|---|
| Markov | \(\mathbb{E}[X]\) | \(X\geq0,\ a>0\) | \(\Pr(X\geq a)\leq\mathbb{E}[X]/a\) |
| Chebyshev | Kỳ vọng và phương sai | Phương sai hữu hạn | \(\Pr(|X-\mu|\geq r)\leq\operatorname{Var}(X)/r^2\) |
| Chernoff | Moment sinh hoặc cấu trúc độc lập phù hợp | Thường cần biến chỉ thị độc lập hoặc điều kiện phân phối cụ thể | Có thể cho cận đuôi giảm theo hàm mũ |

Markov có giả thiết ít nhất và áp dụng rộng. Chebyshev khai thác thêm phương sai. Chernoff có thể mạnh hơn đáng kể nhưng yêu cầu thông tin cấu trúc nhiều hơn.

Không nên chọn cận chỉ dựa vào tên gọi. Hãy kiểm tra dữ liệu nào thực sự có sẵn trong bài toán và giả thiết nào đã được chứng minh.

## 13. Cách áp dụng Markov trong phân tích thuật toán

Một quy trình thực hành:

1. **Định nghĩa biến ngẫu nhiên:** ví dụ \(T\) là thời gian chạy hoặc \(C\) là số phép so sánh.
2. **Kiểm tra miền giá trị:** xác nhận biến luôn không âm.
3. **Tính hoặc chặn kỳ vọng:** dùng phân tích thuật toán, biến chỉ thị hoặc tính tuyến tính.
4. **Chọn ngưỡng \(a>0\):** ngưỡng phải khớp với sự kiện cần giới hạn.
5. **Thay vào Markov:** \(\Pr(X\geq a)\leq\mathbb{E}[X]/a\).
6. **Giới hạn xác suất:** nếu vế phải lớn hơn 1, thay bằng cận hiển nhiên 1.
7. **Diễn giải:** nêu đây là cận trên, không phải xác suất chính xác.
8. **Kiểm tra giả thiết:** không dùng công thức cho biến có thể âm hoặc kỳ vọng chưa được xác định.

Khi kỳ vọng chỉ có cận trên \(\mathbb{E}[X]\leq\mu\), ta vẫn có:

\[
\Pr(X\geq a)\leq\frac{\mu}{a}
\]

vì thay kỳ vọng bằng một cận trên chỉ làm vế phải lớn hơn hoặc bằng cận ban đầu.

## 14. Những nhầm lẫn thường gặp

- **Áp dụng Markov cho biến có thể âm:** điều kiện \(X\geq0\) phải đúng gần như chắc chắn.
- **Dùng ngưỡng \(a=0\):** công thức cần \(a>0\).
- **Nhầm cận trên với xác suất chính xác:** Markov chỉ bảo đảm xác suất không vượt vế phải.
- **Quên cận xác suất tối đa là 1:** có thể viết \(\min(1,\mathbb{E}[X]/a)\).
- **Cho rằng kỳ vọng nhỏ đồng nghĩa mọi lần chạy đều nhỏ:** vẫn có thể xuất hiện trường hợp rất lớn với xác suất thấp.
- **Dùng kỳ vọng chưa được chứng minh:** trước khi áp dụng Markov phải có một cận hợp lệ cho \(\mathbb{E}[X]\).
- **Nhầm sự kiện \(\{X\geq a\}\) với \(\{X>a\}\):** phải giữ nhất quán dấu bất đẳng thức với ngưỡng.
- **Cho rằng Markov cần độc lập:** Markov áp dụng cho một biến không âm, không yêu cầu các thành phần tạo nên biến phải độc lập.
- **So sánh Markov với Chebyshev mà quên giả thiết:** Chebyshev cần phương sai hữu hạn; Markov chỉ cần kỳ vọng của biến không âm.
- **Dùng cận đuôi để kết luận worst case:** xác suất nhỏ không loại bỏ khả năng xảy ra trường hợp vượt ngưỡng.

## 15. Tự kiểm tra

**Câu 1.** Bất đẳng thức Markov phát biểu như thế nào?

Đáp án:

\[
\Pr(X\geq a)\leq\frac{\mathbb{E}[X]}{a}
\]

với \(X\geq0\) và \(a>0\).

**Câu 2.** Vì sao cần biến ngẫu nhiên không âm?

Đáp án: để có bất đẳng thức điểm một \(X\geq aI_{\{X\geq a\}}\), từ đó lấy kỳ vọng và thu được cận.

**Câu 3.** Nếu \(\mathbb{E}[X]\leq 8\) và \(a=40\), xác suất \(\Pr(X\geq40)\) bị chặn bởi bao nhiêu?

Đáp án:

\[
\Pr(X\geq40)\leq\frac8{40}=0{,}2
\]

**Câu 4.** Markov có yêu cầu biến ngẫu nhiên phải rời rạc không?

Đáp án: không. Bất đẳng thức áp dụng cho biến không âm có kỳ vọng hữu hạn, dù biến rời rạc hay liên tục.

**Câu 5.** Khi nào Markov đạt dấu bằng trong ví dụ hai giá trị?

Đáp án: khi \(X=a\) với xác suất \(p\) và bằng 0 với xác suất \(1-p\).

**Câu 6.** Nếu vế phải \(\mathbb{E}[X]/a\) lớn hơn 1 thì nên diễn giải thế nào?

Đáp án: cận Markov không hữu ích trong trường hợp đó; dùng cận xác suất hiển nhiên là 1.

**Câu 7.** Chebyshev liên hệ với Markov như thế nào?

Đáp án: áp dụng Markov cho biến không âm \(Y=(X-\mu)^2\), với ngưỡng \(r^2\).

**Câu 8.** Nếu thời gian chạy có kỳ vọng không vượt 20 ms, cận nào thu được cho xác suất chạy ít nhất 100 ms?

Đáp án:

\[
\Pr(T\geq100\text{ ms})\leq\frac{20}{100}=0{,}2
\]

## 16. Kết nối với phân tích thuật toán

Bất đẳng thức Markov là cầu nối giữa kỳ vọng và xác suất vượt ngưỡng. Trong phân tích thuật toán, ta thường dễ tính kỳ vọng của số phép so sánh, số va chạm hoặc thời gian chạy hơn là mô tả toàn bộ phân phối. Markov cho phép chuyển cận kỳ vọng đó thành một bảo đảm xác suất tổng quát.

Để áp dụng đúng, phải xác định biến không âm, ngưỡng dương và một cận kỳ vọng hợp lệ. Kết quả là cận trên cho xác suất đuôi, không phải mô tả đầy đủ phân phối hoặc bảo đảm worst case. Khi có thêm phương sai hay cấu trúc độc lập, các cận mạnh hơn như Chebyshev hoặc Chernoff có thể khai thác thông tin bổ sung.
