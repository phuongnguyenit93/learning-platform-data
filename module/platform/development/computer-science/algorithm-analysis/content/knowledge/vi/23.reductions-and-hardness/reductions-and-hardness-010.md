# Phân biệt chưa biết thuật toán nhanh với đã chứng minh không tồn tại

Khi một bài toán hiện chưa có thuật toán chạy nhanh, ta cần phân biệt hai phát biểu rất khác nhau:

- **Chưa biết thuật toán nhanh:** cộng đồng chưa tìm được thuật toán đáp ứng giới hạn thời gian mong muốn. Một thuật toán tốt hơn vẫn có thể được phát hiện trong tương lai.
- **Đã chứng minh có cận dưới hoặc tính bất khả:** có một chứng minh cho thấy mọi thuật toán trong một mô hình xác định đều cần ít nhất một lượng tài nguyên nào đó, hoặc không có thuật toán nào giải được bài toán theo yêu cầu đã nêu.

Việc chưa tìm ra lời giải nhanh không tự động chứng minh rằng lời giải nhanh không tồn tại. Ngược lại, một cận dưới phải nêu rõ phạm vi: mọi thuật toán nào, trong mô hình tính toán nào, với loại đầu vào và thước đo chi phí nào.

Bài học này phân biệt thuật toán chưa biết, cận dưới đã chứng minh, cận dưới có điều kiện, bài toán NP-hard và bài toán không quyết định được. Ta cũng xem cách dùng quy dẫn để truyền độ khó và cách diễn đạt kết luận mà không biến một phỏng đoán thành định lý.

## 1. Hai phát biểu không tương đương

Giả sử ta đang nghiên cứu một bài toán có kích thước đầu vào \(n\).

Phát biểu:

> Hiện chưa biết thuật toán có thời gian đa thức cho bài toán này.

chỉ mô tả tình trạng tri thức hiện tại. Nó không khẳng định rằng mọi thuật toán có thể có đều thất bại.

Phát biểu:

> Không tồn tại thuật toán thời gian đa thức cho bài toán này.

là một mệnh đề toán học mạnh hơn. Muốn kết luận như vậy, cần chứng minh rằng mọi thuật toán trong mô hình được xét đều không thể đạt thời gian đa thức.

Một thuật toán chạy chậm nhất thời không chứng minh cận dưới. Việc thử nhiều thuật toán, chạy benchmark trên nhiều bộ dữ liệu hoặc không tìm thấy cải tiến cũng không thay thế được chứng minh.

### Ví dụ về trạng thái tri thức

Nếu một bài toán có thuật toán tốt nhất hiện biết chạy \(O(2^n)\), ta có thể nói:

- Có một thuật toán giải được bài toán trong \(O(2^n)\).
- Chưa biết thuật toán đa thức, nếu đúng với tình trạng nghiên cứu hiện tại.
- Chưa thể kết luận không có thuật toán đa thức, trừ khi có một định lý cận dưới tương ứng.

Cần phân biệt **cận trên đã biết** với **cận dưới đã chứng minh**. Khoảng cách giữa chúng có thể còn rất lớn.

## 2. Cận trên và cận dưới nói về điều gì?

Một cận trên cho biết tồn tại một thuật toán có chi phí không vượt quá một hàm tiệm cận.

Nếu thuật toán \(A\) chạy trong \(O(n^2)\), ta có một cận trên bậc hai cho bài toán:

\[
T_A(n)=O(n^2)
\]

Một cận dưới cho biết mọi thuật toán trong mô hình đang xét đều cần ít nhất một lượng tài nguyên nhất định:

\[
T_{\text{any}}(n)=\Omega(f(n))
\]

Cụm “mọi thuật toán” luôn phải được hiểu trong một phạm vi cụ thể. Ví dụ:

- Mọi thuật toán sắp xếp bằng so sánh.
- Mọi cây quyết định có mỗi truy vấn trả lời hai giá trị.
- Mọi thuật toán trong mô hình RAM với một số phép toán được coi là hằng số.
- Mọi thuật toán trong mô hình truy vấn hoặc cell-probe đã định nghĩa.

Nếu có thuật toán đạt cận trên \(O(f(n))\) và cận dưới \(\Omega(f(n))\) trong cùng mô hình, ta có:

\[
\boxed{T^*(n)=\Theta(f(n))}
\]

và nói thuật toán đạt tối ưu tiệm cận trong mô hình đó.

Nếu cận trên là \(O(n^2)\) nhưng cận dưới chỉ là \(\Omega(n)\), ta chưa biết chi phí tối ưu nằm ở đâu giữa hai mức này.

## 3. Ví dụ cận dưới đã chứng minh: sắp xếp bằng so sánh

Xét việc sắp xếp \(n\) khóa phân biệt bằng cách chỉ so sánh hai khóa tại một thời điểm.

Có \(n!\) thứ tự đầu vào khác nhau. Mỗi phép so sánh giữa hai khóa phân biệt có hai kết quả: khóa thứ nhất nhỏ hơn hoặc lớn hơn khóa thứ hai.

Mô hình hóa thuật toán bằng cây quyết định nhị phân. Nếu thuật toán dùng tối đa \(q\) phép so sánh trong trường hợp xấu nhất, cây có không quá \(2^q\) lá. Để phân biệt mọi hoán vị, cần ít nhất \(n!\) lá:

\[
2^q\geq n!
\]

Suy ra:

\[
q\geq\log_2(n!)
\]

Theo công thức Stirling:

\[
\log_2(n!)=\Theta(n\log n)
\]

Vì vậy, mọi thuật toán sắp xếp dựa trên so sánh cần:

\[
\boxed{\Omega(n\log n)}
\]

phép so sánh trong trường hợp xấu nhất.

Merge Sort và Heap Sort đạt \(O(n\log n)\), nên chúng tối ưu tiệm cận trong mô hình so sánh.

### Cận dưới có giới hạn mô hình

Kết quả trên không chứng minh rằng mọi cách sắp xếp đều cần \(n\log n\) thời gian. Counting Sort và Radix Sort khai thác cấu trúc của miền khóa hoặc biểu diễn khóa. Chúng không thuộc mô hình chỉ so sánh hai khóa theo cách đã giả định.

Do đó, câu đúng là:

> Không có thuật toán sắp xếp bằng so sánh nào dùng ít hơn \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.

Câu “không thể sắp xếp trong thời gian tuyến tính” là quá rộng nếu không giới hạn mô hình và miền dữ liệu.

## 4. Ví dụ cận dưới từ kích thước đầu vào

Một số cận dưới đến trực tiếp từ lượng dữ liệu thuật toán bắt buộc phải đọc hoặc xuất.

Nếu đầu vào có \(n\) phần tử và mỗi phần tử có thể ảnh hưởng đến kết quả, thuật toán chính xác trong trường hợp xấu nhất phải kiểm tra đủ dữ liệu. Khi mỗi lần đọc một phần tử tốn \(O(1)\), ta có cận:

\[
T(n)=\Omega(n)
\]

Ví dụ, tìm phần tử lớn nhất trong một mảng chưa sắp xếp cần ít nhất \(n-1\) phép so sánh. Mỗi phần tử trừ phần tử lớn nhất phải bị chứng minh là không thể lớn nhất; một phép so sánh chỉ có thể loại ít nhất một ứng viên.

Nếu thuật toán phải xuất \(n\) phần tử, riêng chi phí ghi kết quả đã là \(\Omega(n)\) trong mô hình mỗi phần tử đầu ra cần một thao tác.

Cận từ đọc/ghi dữ liệu thường dễ chứng minh, nhưng chỉ áp dụng khi yêu cầu bài toán thực sự bắt buộc xử lý hoặc xuất toàn bộ dữ liệu.

## 5. Cận dưới có điều kiện

Một số kết quả không chứng minh trực tiếp rằng thuật toán nhanh không tồn tại. Chúng chứng minh rằng nếu một giả thuyết độ phức tạp được chấp nhận, thì một thuật toán nhanh sẽ kéo theo hệ quả được cho là khó xảy ra.

Đây là **cận dưới có điều kiện** (*conditional lower bound*).

Ví dụ, nếu giả sử \(P\ne NP\), thì không có thuật toán thời gian đa thức cho bất kỳ bài toán NP-complete nào. Nhưng \(P\ne NP\) vẫn là một bài toán mở; do đó không được trình bày kết luận này như một định lý vô điều kiện đã được chứng minh.

Một số giả thuyết mạnh hơn được dùng để chứng minh cận dưới thời gian cụ thể:

- **ETH (Exponential Time Hypothesis):** giả thuyết rằng 3-SAT không có thuật toán thời gian \(2^{o(n)}\) theo số biến, trong dạng phát biểu chuẩn.
- **SETH (Strong Exponential Time Hypothesis):** một giả thuyết mạnh hơn liên quan đến thời gian giải \(k\)-SAT khi \(k\) tăng.

Từ các giả thuyết này, nhà nghiên cứu có thể chứng minh một thuật toán cho bài toán khác khó có thể nhanh hơn một mức nhất định, nếu không sẽ mâu thuẫn với giả thuyết.

Khi báo cáo kết quả, phải ghi rõ giả định. Ví dụ:

> Dưới giả thuyết ETH, bài toán này không có thuật toán \(2^{o(n)}\) trong mô hình và cách quy dẫn đã nêu.

Đây không phải cùng loại phát biểu với một cận dưới vô điều kiện.

## 6. NP-hard và NP-complete không đồng nghĩa với “đã chứng minh không có thuật toán nhanh”

Để hiểu giới hạn của các kết quả về độ khó, cần phân biệt một số lớp bài toán.

- **P:** các bài toán quyết định có thể giải bằng thuật toán tất định trong thời gian đa thức.
- **NP:** các bài toán quyết định mà một chứng cứ cho câu trả lời YES có thể được kiểm tra trong thời gian đa thức.
- **NP-hard:** bài toán mà mọi bài toán trong NP có thể quy dẫn về nó bằng phép quy dẫn đa thức thích hợp.
- **NP-complete:** bài toán vừa thuộc NP vừa NP-hard.

Ta biết:

\[
P\subseteq NP
\]

Nhưng hiện chưa biết:

\[
P=NP\quad\text{hay}\quad P\ne NP
\]

Nếu một bài toán NP-complete có thuật toán đa thức, thì mọi bài toán trong NP đều có thuật toán đa thức và suy ra \(P=NP\). Ngược lại, nếu chứng minh được \(P\ne NP\), thì không bài toán NP-complete nào có thuật toán đa thức.

Vì câu hỏi \(P\) so với \(NP\) chưa được giải quyết, việc một bài toán là NP-complete **không phải** bằng chứng vô điều kiện rằng nó không có thuật toán đa thức.

### Cách diễn đạt chính xác

| Phát biểu | Ý nghĩa |
|---|---|
| Bài toán thuộc NP-complete | Đã chứng minh mức độ khó theo quy dẫn từ mọi bài toán NP |
| Chưa biết thuật toán đa thức | Trạng thái tri thức hiện tại |
| Nếu \(P\ne NP\), bài toán không có thuật toán đa thức | Kết luận có điều kiện |
| Đã chứng minh bài toán không có thuật toán đa thức | Cần một chứng minh vô điều kiện; hiện chưa có cho các bài toán NP-complete thông dụng |

NP-hard cũng không có nghĩa là “không giải được”. Ta vẫn có thể có thuật toán vét cạn, thuật toán xấp xỉ, heuristic, thuật toán tham số hóa hoặc thuật toán chính xác hiệu quả trên các trường hợp đặc biệt.

## 7. Quy dẫn truyền độ khó như thế nào?

Quy dẫn (*reduction*) biến một thể hiện của bài toán \(A\) thành một thể hiện của bài toán \(B\), sao cho lời giải cho \(B\) có thể được dùng để giải \(A\).

Ký hiệu:

\[
A\leq_p B
\]

nghĩa là có một phép quy dẫn many-one tính được trong thời gian đa thức từ \(A\) sang \(B\), bảo toàn câu trả lời YES/NO.

Hướng quy dẫn rất quan trọng:

- Nếu \(A\leq_p B\), thì \(B\) ít nhất khó bằng \(A\) theo mô hình quy dẫn đó.
- Nếu \(B\) có thuật toán đa thức, ta có thể dùng nó để giải \(A\) trong thời gian đa thức.
- Nếu \(A\) đã biết là NP-hard và \(A\leq_p B\), thì \(B\) cũng NP-hard.

Không được đảo chiều quy dẫn khi kết luận độ khó.

### Ví dụ suy luận

Giả sử đã biết bài toán \(A\) là NP-hard và xây dựng được quy dẫn đa thức \(A\leq_p B\).

Nếu tìm được thuật toán đa thức cho \(B\), ta có thể:

1. Chuyển đầu vào \(A\) thành đầu vào \(B\) trong thời gian đa thức.
2. Chạy thuật toán đa thức cho \(B\).
3. Chuyển câu trả lời trở lại cho \(A\).

Như vậy \(A\) có thuật toán đa thức. Vì \(A\) NP-hard, điều này kéo theo \(P=NP\).

Kết luận chính xác là:

> Một thuật toán đa thức cho \(B\) sẽ kéo theo \(P=NP\).

Không nên kết luận “\(B\) chắc chắn không có thuật toán đa thức” nếu chưa chứng minh \(P\ne NP\).

## 8. Không quyết định được khác với rất khó tính

Có một loại giới hạn mạnh hơn cận thời gian: **tính không quyết định được** (*undecidability*).

Một bài toán quyết định được nếu tồn tại thuật toán luôn dừng và trả lời đúng YES hoặc NO cho mọi đầu vào hợp lệ. Bài toán không quyết định được nếu không tồn tại thuật toán như vậy.

Bài toán dừng (*Halting Problem*) hỏi:

> Cho chương trình \(P\) và đầu vào \(x\), liệu \(P(x)\) có dừng hay chạy mãi?

Alan Turing đã chứng minh không tồn tại thuật toán tổng quát luôn trả lời đúng câu hỏi này cho mọi cặp chương trình và đầu vào.

Đây không phải phát biểu rằng thuật toán cần thời gian rất lớn. Kết quả nói rằng không có thuật toán giải quyết chính xác mọi trường hợp trong mô hình tính toán tổng quát đã xét, bất kể cho phép thời gian đa thức hay thời gian lớn tùy ý.

### So sánh ba loại giới hạn

| Loại giới hạn | Điều đã được chứng minh |
|---|---|
| Cận dưới thời gian | Mọi thuật toán trong mô hình cần ít nhất \(f(n)\) tài nguyên |
| Cận dưới có điều kiện | Nếu giả thuyết \(H\) đúng, thuật toán không thể nhanh hơn mức nêu |
| Không quyết định được | Không tồn tại thuật toán luôn dừng và trả lời đúng cho mọi đầu vào |

Không được dùng “không quyết định được” để mô tả một bài toán chỉ mới có thuật toán chậm hoặc chưa có thuật toán nhanh.

## 9. Thuật toán chậm vẫn có thể hữu ích

Ngay cả khi chưa biết thuật toán đa thức hoặc có bằng chứng bài toán khó trong một mô hình, vẫn có nhiều cách giải quyết thực tế.

### Thuật toán chính xác vét cạn

Thử mọi khả năng có thể mất thời gian hàm mũ, nhưng vẫn hữu ích với đầu vào nhỏ hoặc khi cần bảo đảm nghiệm tối ưu.

### Thuật toán xấp xỉ

Trả về nghiệm gần tối ưu với một bảo đảm chất lượng, chẳng hạn giá trị nghiệm không quá một hệ số xác định so với tối ưu.

### Heuristic

Dùng quy tắc thực nghiệm để tìm nghiệm tốt trong thời gian thực tế, nhưng không có bảo đảm tổng quát về tối ưu hoặc thời gian.

### Thuật toán tham số hóa

Nếu độ khó phụ thuộc mạnh vào một tham số \(k\), có thể tìm thuật toán dạng:

\[
T(n,k)=f(k)\cdot n^{O(1)}
\]

Nếu \(k\) nhỏ, thuật toán có thể chạy tốt dù phụ thuộc hàm mũ vào \(k\). Đây là một cách khai thác cấu trúc đầu vào mà không phủ nhận độ khó tổng quát.

### Trường hợp đặc biệt

Một bài toán khó trên mọi đầu vào có thể có thuật toán nhanh cho đồ thị thưa, cây, dữ liệu có thứ tự, miền giá trị nhỏ hoặc các trường hợp có cấu trúc khác.

Do đó, cần phân biệt độ khó của bài toán tổng quát với độ khó trên một lớp đầu vào cụ thể.

## 10. Cận dưới phụ thuộc mô hình tính toán

Một cận dưới luôn được chứng minh trong một mô hình. Mô hình xác định thuật toán được phép làm gì và mỗi thao tác có giá bao nhiêu.

Ví dụ:

- **Mô hình so sánh:** thuật toán chỉ được học quan hệ giữa khóa qua phép so sánh.
- **Mô hình RAM:** một số phép toán trên từ máy được tính là thời gian hằng số.
- **Mô hình bit:** chi phí phụ thuộc số bit của toán hạng và kết quả.
- **Mô hình truy vấn:** thuật toán chỉ được nhận thông tin qua các câu hỏi đã quy định.
- **Mô hình cell-probe:** chi phí chủ yếu là số lần truy cập ô nhớ.

Một cận dưới trong mô hình so sánh không tự động là cận dưới trong mô hình RAM có phép toán số học mạnh hơn. Một cận trong mô hình RAM từ máy cố định cũng cần xem kích thước từ có đủ chứa dữ liệu hay không.

Khi đọc một kết quả cận dưới, hãy tìm các thông tin:

1. Đầu vào được mã hóa như thế nào?
2. Thuật toán được phép thực hiện những thao tác nào?
3. Thao tác nào được tính vào thời gian?
4. Cận áp dụng cho worst-case, average-case hay expected-case?
5. Cận có vô điều kiện hay dựa trên giả thuyết?

Nếu thiếu các giả định này, câu “không thể nhanh hơn” có thể gây hiểu nhầm.

## 11. Cận dưới, cận trên và tính tối ưu

Để nói một thuật toán tối ưu tiệm cận, cần hai phía:

- Một thuật toán đạt cận trên \(O(f(n))\).
- Một chứng minh cho thấy mọi thuật toán trong mô hình cần \(\Omega(f(n))\).

Khi cả hai cùng áp dụng cho một bài toán và cùng mô hình:

\[
T^*(n)=\Theta(f(n))
\]

Ví dụ, trong mô hình so sánh:

- Cận dưới sắp xếp: \(\Omega(n\log n)\).
- Merge Sort: \(O(n\log n)\).

Kết hợp lại, chi phí tối ưu là \(\Theta(n\log n)\).

Nếu cận dưới là \(\Omega(n)\) và thuật toán hiện biết là \(O(n^2)\), chưa thể gọi thuật toán đó tối ưu. Ta chỉ biết khoảng cách giữa cận dưới và cận trên vẫn còn.

### Tối ưu trong mô hình không đồng nghĩa tối ưu tuyệt đối

Một thuật toán có thể tối ưu trong mô hình so sánh nhưng không tối ưu trong mô hình khác. Kết luận cần giữ nguyên giới hạn mô hình khi chuyển sang báo cáo kỹ thuật.

## 12. Cách kiểm tra một tuyên bố “không thể nhanh hơn”

Khi gặp một tuyên bố về bất khả thi hoặc độ khó, hãy kiểm tra theo thứ tự:

1. **Đối tượng:** bài toán cụ thể hay một lớp bài toán?
2. **Phát biểu:** “chưa biết”, “khó theo giả thuyết”, “có cận dưới vô điều kiện” hay “không quyết định được”?
3. **Mô hình:** cận áp dụng cho thuật toán nào và các phép toán nào?
4. **Thước đo:** thời gian, bộ nhớ, số truy vấn, số phép so sánh hay số bit?
5. **Trường hợp:** worst-case, average-case hay expected-case?
6. **Giả định:** có dùng \(P\ne NP\), ETH, SETH hoặc giả thuyết khác không?
7. **Quy dẫn:** hướng quy dẫn có đúng để truyền độ khó không?
8. **Cận trên:** có thuật toán đạt cùng bậc để chứng minh tối ưu không?
9. **Phạm vi đầu vào:** có lớp trường hợp đặc biệt nào giải được nhanh không?
10. **Kết luận:** viết đúng mức mạnh mà chứng minh cho phép.

### Mẫu diễn đạt

| Bằng chứng | Cách diễn đạt phù hợp |
|---|---|
| Chưa có thuật toán nhanh | “Hiện chưa biết thuật toán đa thức cho bài toán tổng quát.” |
| Cận dưới trong mô hình | “Mọi thuật toán trong mô hình so sánh cần \(\Omega(n\log n)\) phép so sánh.” |
| Cận dưới có điều kiện | “Nếu ETH đúng, bài toán không có thuật toán \(2^{o(n)}\) trong mô hình đã nêu.” |
| NP-complete | “Nếu bài toán có thuật toán đa thức thì \(P=NP\).” |
| Không quyết định được | “Không tồn tại thuật toán tổng quát luôn dừng và trả lời đúng cho mọi đầu vào.” |

## 13. Những lỗi thường gặp

**Đồng nhất chưa biết với không tồn tại.** Chưa tìm được thuật toán nhanh là trạng thái tri thức, không phải chứng minh bất khả.

**Gọi bài toán NP-complete là không thể giải.** NP-complete vẫn có thuật toán chính xác; điều chưa biết là có thuật toán đa thức hay không.

**Quên điều kiện \(P\ne NP\).** Kết luận không có thuật toán đa thức cho NP-complete cần giả thuyết này hoặc một chứng minh tương đương.

**Đảo hướng quy dẫn.** Nếu \(A\leq_p B\), thuật toán cho \(B\) giúp giải \(A\); không thể tùy ý đảo chiều để kết luận độ khó.

**Bỏ qua mô hình.** Cận \(\Omega(n\log n)\) cho sắp xếp bằng so sánh không loại trừ Counting Sort hoặc Radix Sort.

**Nhầm cận dưới với thuật toán hiện biết.** Thuật toán hiện biết chậm không chứng minh rằng mọi thuật toán đều chậm như vậy.

**Gọi bài toán khó là không quyết định được.** Một bài toán có thể quyết định được nhưng cần tài nguyên rất lớn.

**Bỏ qua cận có điều kiện.** Kết quả dựa trên ETH hoặc SETH phải nêu rõ giả thuyết.

**Tổng quát hóa từ trường hợp xấu nhất sang mọi đầu vào.** Cận worst-case không nói mọi đầu vào đều cần cùng lượng thời gian.

**Bỏ qua lớp đầu vào đặc biệt.** Bài toán tổng quát có thể khó trong khi cây, đồ thị thưa hoặc dữ liệu có cấu trúc có thể giải nhanh.

## 14. Tự kiểm tra

**Câu 1.** “Chưa biết thuật toán đa thức” có đồng nghĩa “đã chứng minh không tồn tại thuật toán đa thức” không?

**Gợi ý:** Không. Câu đầu mô tả tri thức hiện tại; câu sau cần một chứng minh cho mọi thuật toán trong mô hình.

**Câu 2.** Cận dưới \(\Omega(n\log n)\) của sắp xếp bằng so sánh có áp dụng nguyên trạng cho Counting Sort không?

**Gợi ý:** Không. Counting Sort không thuộc mô hình chỉ so sánh khóa; nó khai thác miền khóa.

**Câu 3.** Nếu một bài toán NP-complete có thuật toán đa thức, hệ quả là gì?

**Gợi ý:** Mọi bài toán trong NP có thuật toán đa thức, do đó \(P=NP\).

**Câu 4.** Vì sao không thể nói NP-complete đã được chứng minh là không có thuật toán đa thức?

**Gợi ý:** Vì \(P\ne NP\) chưa được chứng minh; đây vẫn là một câu hỏi mở.

**Câu 5.** Nếu \(A\leq_p B\), bài toán nào ít nhất khó bằng bài toán nào?

**Gợi ý:** \(B\) ít nhất khó bằng \(A\), vì bộ giải cho \(B\) có thể được dùng để giải \(A\).

**Câu 6.** Bài toán dừng khác bài toán có độ phức tạp rất cao như thế nào?

**Gợi ý:** Bài toán dừng không có thuật toán tổng quát luôn kết thúc và trả lời đúng; bài toán khó vẫn có thể có thuật toán, dù tốn nhiều tài nguyên.

**Câu 7.** Cận dưới có điều kiện khác cận dưới vô điều kiện ở điểm nào?

**Gợi ý:** Cận có điều kiện dựa trên một giả thuyết như ETH hoặc SETH; cận vô điều kiện được chứng minh mà không cần giả thuyết đó.

**Câu 8.** Muốn tuyên bố một thuật toán tối ưu tiệm cận, cần những gì?

**Gợi ý:** Cần thuật toán đạt cận trên và chứng minh cận dưới cùng bậc trong cùng mô hình tính toán.

