# Hàm chi phí trên từng đầu vào và trên một kích thước cố định

Thời gian chạy của một thuật toán không phải lúc nào cũng chỉ phụ thuộc vào số phần tử của đầu vào. Hai đầu vào có cùng kích thước vẫn có thể khiến thuật toán thực hiện số phép toán khác nhau vì giá trị, thứ tự hoặc cấu trúc dữ liệu của chúng khác nhau. Để mô tả điều này chính xác, ta phân biệt **chi phí trên từng đầu vào cụ thể** với **chi phí được tổng hợp trên tất cả đầu vào có cùng kích thước**.

Sự phân biệt này là cơ sở để định nghĩa các loại bảo đảm thường dùng trong phân tích thuật toán: tốt nhất, xấu nhất và trung bình. Mỗi loại trả lời một câu hỏi khác nhau. Khi đọc một kết quả như \(O(n)\), cần biết đó là cận cho mọi đầu vào, cho đầu vào thuận lợi nhất hay là giá trị trung bình theo một phân bố xác suất.

## 1. Chi phí trên một đầu vào cụ thể

Gọi \(A\) là một thuật toán và \(x\) là một đầu vào hợp lệ. Ta ký hiệu:

\[
C_A(x)
\]

là chi phí mà thuật toán \(A\) phải trả khi xử lý chính đầu vào \(x\). Chi phí có thể là số phép toán cơ bản, số lần so sánh, số lần truy cập bộ nhớ, dung lượng bộ nhớ phụ hoặc thời gian chạy đo được. Khi phân tích lý thuyết, ta thường chọn một mô hình chi phí rõ ràng, chẳng hạn đếm số phép toán cơ bản.

Hàm \(C_A(x)\) giữ lại thông tin về nội dung và cấu trúc của đầu vào. Nó có thể khác nhau giữa hai đầu vào có cùng số phần tử:

- Một dãy đã được sắp xếp có thể khiến thuật toán dừng sớm.
- Một dãy có nhiều phần tử trùng nhau có thể tạo ra số lần so sánh khác.
- Hai đồ thị có cùng số đỉnh và số cạnh nhưng cấu trúc cạnh khác nhau có thể tạo ra lượng công việc khác.
- Một số nguyên có cùng độ dài bit với số khác vẫn có thể làm các nhánh điều kiện được thực hiện khác nhau.

Kích thước đầu vào là một hàm riêng, ký hiệu \(|x|\) hoặc \(n(x)\). Nó phải được xác định theo cách biểu diễn và mô hình của bài toán: số phần tử trong mảng, số đỉnh và cạnh của đồ thị, số ký tự của chuỗi, hoặc số bit của một số nguyên lớn. Không nên đồng nhất chi phí \(C_A(x)\) với kích thước \(n(x)\): kích thước cho biết đầu vào lớn đến đâu, còn chi phí cho biết thuật toán làm bao nhiêu việc trên đầu vào đó.

## 2. Nhóm các đầu vào có cùng kích thước

Với mỗi số nguyên không âm \(n\), gọi:

\[
X_n=\{x\mid x\text{ hợp lệ và }n(x)=n\}
\]

là tập tất cả đầu vào hợp lệ có kích thước đúng bằng \(n\). Trong một bài toán xử lý mảng, \(X_n\) có thể là tập mọi mảng hợp lệ gồm \(n\) phần tử. Trong bài toán xử lý chuỗi, đó có thể là tập mọi chuỗi hợp lệ dài \(n\) ký tự.

Khi xét riêng một kích thước \(n\), chi phí \(C_A(x)\) vẫn có thể thay đổi theo từng \(x\in X_n\). Ta cần một quy tắc tổng hợp các giá trị này thành hàm chỉ phụ thuộc vào \(n\). Có ba cách tổng hợp thường gặp:

- Lấy chi phí nhỏ nhất trên \(X_n\): bảo đảm tốt nhất.
- Lấy chi phí lớn nhất trên \(X_n\): bảo đảm xấu nhất.
- Lấy kỳ vọng theo một phân bố xác suất trên \(X_n\): chi phí trung bình.

Nếu \(X_n\) hữu hạn và khác rỗng, có thể dùng min và max. Với không gian đầu vào vô hạn hoặc khi cực trị không đạt được, dùng infimum và supremum thay cho min và max.

## 3. Bảo đảm xấu nhất

**Chi phí xấu nhất** (*worst-case cost*) ở kích thước \(n\) là chi phí lớn nhất trong tất cả đầu vào hợp lệ có kích thước đó:

\[
W_A(n)=\max_{x\in X_n}C_A(x)
\]

Nó trả lời câu hỏi: trong số mọi đầu vào dài hoặc lớn đúng \(n\), trường hợp nào làm thuật toán tốn nhiều tài nguyên nhất?

Nếu chứng minh được:

\[
W_A(n)\le c\,g(n)
\]

với một hằng số \(c>0\) và mọi \(n\) đủ lớn, ta có bảo đảm thời gian xấu nhất \(O(g(n))\). Điều này đồng nghĩa mọi đầu vào hợp lệ kích thước \(n\) đều được xử lý trong không quá \(O(g(n))\) chi phí theo mô hình đã chọn.

Đây là loại bảo đảm phổ biến vì nó không cần giả định xác suất về dữ liệu. Nó đặc biệt hữu ích khi cần giới hạn trên chắc chắn, ví dụ giới hạn thời gian phản hồi, tài nguyên tối đa hoặc dung lượng bộ nhớ có thể sử dụng.

## 4. Bảo đảm tốt nhất

**Chi phí tốt nhất** (*best-case cost*) ở kích thước \(n\) là chi phí nhỏ nhất trong tất cả đầu vào hợp lệ có kích thước đó:

\[
B_A(n)=\min_{x\in X_n}C_A(x)
\]

Nó trả lời câu hỏi: có đầu vào nào kích thước \(n\) giúp thuật toán hoàn thành với ít công việc nhất?

Chi phí tốt nhất mô tả hành vi thuận lợi nhất, nhưng thường không bảo đảm rằng đầu vào thực tế sẽ có cấu trúc thuận lợi đó. Vì thế, chỉ biết \(B_A(n)\) thường chưa đủ để đánh giá mức tài nguyên cần chuẩn bị cho mọi trường hợp.

Ví dụ, một thuật toán tìm kiếm tuyến tính có thể tìm thấy phần tử ngay ở vị trí đầu tiên và chỉ cần một phép so sánh. Đây là trường hợp tốt nhất với đầu vào không rỗng. Nhưng nếu phần tử nằm cuối dãy hoặc không có trong dãy, thuật toán phải kiểm tra toàn bộ phần tử.

## 5. Bảo đảm trung bình

**Chi phí trung bình** (*average-case cost*) không phải là một giá trị duy nhất nếu chưa xác định cách các đầu vào có cùng kích thước được phân bố. Ta cần một phân bố xác suất \(D_n\) trên tập \(X_n\). Chi phí trung bình được định nghĩa là kỳ vọng:

\[
A_{A,D}(n)=\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

Nếu \(X_n\) hữu hạn và mỗi đầu vào \(x\) có xác suất \(p_x\), công thức là:

\[
A_{A,D}(n)=\sum_{x\in X_n}p_xC_A(x),
\qquad
\sum_{x\in X_n}p_x=1
\]

Nếu giả sử mọi đầu vào trong \(X_n\) có xác suất bằng nhau, ta có phân bố đều và:

\[
A_{A,\mathrm{uniform}}(n)
=\frac{1}{|X_n|}\sum_{x\in X_n}C_A(x)
\]

Giả thiết phân bố đều không tự động đúng với dữ liệu thực tế. Ví dụ, tên người dùng, chuỗi truy vấn, đồ thị mạng hoặc mảng được tạo từ một quy trình nghiệp vụ thường có cấu trúc và tần suất xuất hiện khác nhau. Kết quả trung bình chỉ có ý nghĩa khi mô hình xác suất phù hợp với nguồn dữ liệu hoặc được nêu rõ như một giả định lý thuyết.

Vì chi phí trung bình phụ thuộc vào phân bố, cùng một thuật toán có thể có các hàm chi phí trung bình khác nhau dưới các mô hình dữ liệu khác nhau. Nếu không nói rõ \(D_n\), phát biểu “thời gian trung bình là \(O(g(n))\)” có thể thiếu thông tin quan trọng.

## 6. Ví dụ: tìm kiếm tuyến tính

Xét thuật toán tìm giá trị target trong mảng \(A\) gồm \(n\) phần tử. Thuật toán duyệt từ trái sang phải, trả về vị trí đầu tiên nếu tìm thấy, và trả về \(-1\) nếu không có:

    def linear_search(A, target):
        for i in range(len(A)):
            if A[i] == target:
                return i
        return -1

Gọi \(x=(A,\text{target})\) là một đầu vào cụ thể. Nếu target xuất hiện lần đầu tại vị trí \(j\), đánh số từ 1, số phép so sánh là:

\[
C_A(x)=j
\]

Nếu target không xuất hiện, thuật toán phải kiểm tra đủ \(n\) phần tử:

\[
C_A(x)=n
\]

Như vậy, hai mảng cùng có \(n\) phần tử có thể tạo ra chi phí khác nhau. Vị trí xuất hiện đầu tiên của target, hoặc việc giá trị đó có xuất hiện hay không, quyết định số phép so sánh.

### Tốt nhất và xấu nhất

Với \(n>0\):

- Tốt nhất: target nằm ở phần tử đầu tiên, nên \(B_A(n)=1\).
- Xấu nhất: target nằm ở cuối hoặc không xuất hiện, nên \(W_A(n)=n\).

Do đó:

\[
B_A(n)\in\Theta(1),
\qquad
W_A(n)\in\Theta(n)
\]

Trường hợp \(n=0\) không có phần tử để so sánh và thuật toán trả về ngay; các công thức tiệm cận thường xét \(n\) đủ lớn.

### Trung bình dưới một phân bố cụ thể

Giả sử target chắc chắn xuất hiện và vị trí đầu tiên của nó có xác suất bằng nhau ở từng vị trí từ 1 đến \(n\). Khi đó:

\[
A_{A,\mathrm{uniform}}(n)=\frac{1}{n}\sum_{j=1}^{n}j
=\frac{n+1}{2}
\]

Chi phí trung bình là \(\Theta(n)\), dù trường hợp tốt nhất chỉ cần một phép so sánh.

Nếu target có thể không xuất hiện, gọi \(p_j\) là xác suất lần xuất hiện đầu tiên nằm ở vị trí \(j\), và \(p_{\varnothing}\) là xác suất không xuất hiện. Khi đó:

\[
\mathbb{E}[C_A]
=\sum_{j=1}^{n}j\,p_j+n\,p_{\varnothing}
\]

với:

\[
\sum_{j=1}^{n}p_j+p_{\varnothing}=1
\]

Thay đổi xác suất phần tử xuất hiện ở đầu, cuối hoặc không xuất hiện sẽ thay đổi chi phí trung bình. Vì vậy, không thể suy ra chi phí trung bình chỉ từ kích thước \(n\) mà bỏ qua phân bố đầu vào.

## 7. Cùng kích thước nhưng cấu trúc khác nhau: sắp xếp chèn

Sắp xếp chèn (*insertion sort*) là một ví dụ khác cho thấy thứ tự phần tử ảnh hưởng chi phí. Với một dãy \(S\) đã tăng dần, mỗi phần tử mới thường chỉ cần một lần kiểm tra để xác nhận nó đã ở đúng vị trí. Với dãy giảm dần, mỗi phần tử phải dịch qua gần như toàn bộ phần tử đã xử lý.

Một đại lượng mô tả cấu trúc dãy là số nghịch thế:

\[
\operatorname{Inv}(S)
=|\{(i,j)\mid i<j\text{ và }S[i]>S[j]\}|
\]

Với cách cài đặt sắp xếp chèn chuẩn, số lần dịch phần tử tỉ lệ với số nghịch thế; tổng chi phí có bậc:

\[
C_A(S)\in\Theta(n+\operatorname{Inv}(S))
\]

Khi dãy đã sắp xếp, \(\operatorname{Inv}(S)=0\), nên chi phí là \(\Theta(n)\). Khi dãy giảm dần gồm các phần tử phân biệt, số nghịch thế là \(n(n-1)/2\), nên chi phí là \(\Theta(n^2)\). Cả hai đầu vào đều có \(n\) phần tử, nhưng chi phí khác nhau theo cấu trúc.

Ví dụ này cũng cho thấy hàm chi phí theo từng đầu vào có thể cung cấp thông tin chi tiết hơn hàm chỉ phụ thuộc vào kích thước. Khi gom mọi đầu vào cùng kích thước thành một trường hợp xấu nhất, ta có thể mất thông tin về những đầu vào có cấu trúc thuận lợi.

## 8. So sánh ba loại bảo đảm

| Loại bảo đảm | Cách tính ở kích thước \(n\) | Câu hỏi được trả lời | Phụ thuộc phân bố? |
|---|---|---|---|
| Tốt nhất | \(\min_{x\in X_n}C_A(x)\) | Trường hợp thuận lợi nhất tốn bao nhiêu? | Không |
| Xấu nhất | \(\max_{x\in X_n}C_A(x)\) | Trường hợp tốn kém nhất tốn bao nhiêu? | Không |
| Trung bình | \(\mathbb{E}_{x\sim D_n}[C_A(x)]\) | Chi phí kỳ vọng theo mô hình đầu vào là bao nhiêu? | Có |

Ba hàm này mô tả ba khía cạnh khác nhau của cùng một thuật toán. Không nên thay thế tên loại bảo đảm cho nhau. Chẳng hạn, một thuật toán có trường hợp tốt nhất \(\Theta(1)\) và trường hợp xấu nhất \(\Theta(n)\) vẫn có thể có chi phí trung bình \(\Theta(n)\) dưới một phân bố hợp lý.

Nếu một tài liệu chỉ ghi \(T(n)\), cần đọc định nghĩa trước đó để biết \(T(n)\) là chi phí xấu nhất, tốt nhất, trung bình hay một cận cho từng đầu vào. Ký hiệu \(n\) một mình không xác định loại bảo đảm.

## 9. Viết bảo đảm bằng lượng từ

Các loại bảo đảm có thể được hiểu rõ hơn qua cách phát biểu logic. Giả sử \(g(n)\) là một hàm không âm, còn \(c>0\) và \(n_0\) là các hằng số:

- Cận trên xấu nhất yêu cầu có hằng số \(c>0\) và \(n_0\) sao cho với mọi \(n\ge n_0\) và mọi \(x\in X_n\), \(C_A(x)\le c\,g(n)\).
- Cận dưới xấu nhất yêu cầu với mỗi \(n\ge n_0\) tồn tại ít nhất một \(x\in X_n\) có \(C_A(x)\ge c\,g(n)\); đó là một đầu vào thực sự đạt mức chi phí lớn.
- Cận dưới cho chi phí tốt nhất yêu cầu với mọi \(n\ge n_0\) và mọi \(x\in X_n\), \(C_A(x)\ge c\,g(n)\). Điều này bảo đảm ngay cả đầu vào thuận lợi nhất cũng cần ít nhất mức chi phí đó. Ngược lại, để chứng minh cận trên cho chi phí tốt nhất, chỉ cần với mỗi \(n\) có ít nhất một \(x\in X_n\) thỏa \(C_A(x)\le c\,g(n)\).
- Cận trung bình được phát biểu trên kỳ vọng theo \(D_n\), chẳng hạn \(\mathbb{E}_{x\sim D_n}[C_A(x)]\le c\,g(n)\).

Điểm khác nhau quan trọng nằm ở lượng từ và tập đang xét: “với mọi đầu vào”, “tồn tại đầu vào” hay “kỳ vọng theo phân bố”. Một cận \(O(n)\) cho trường hợp xấu nhất mạnh hơn một cận \(O(n)\) chỉ cho trường hợp trung bình, vì nó giới hạn chi phí trên từng đầu vào hợp lệ. Ngược lại, chi phí trung bình có thể thấp hơn nhiều so với xấu nhất nếu các đầu vào gây tốn kém xuất hiện hiếm.

## 10. Thuật toán ngẫu nhiên và hai nguồn ngẫu nhiên

Với thuật toán ngẫu nhiên, chi phí còn phụ thuộc vào các lựa chọn ngẫu nhiên bên trong thuật toán. Có thể ký hiệu \(R\) là biến ngẫu nhiên mô tả các lựa chọn đó và viết:

\[
C_A(x,R)
\]

Trên một đầu vào cố định \(x\), kỳ vọng theo ngẫu nhiên nội bộ là:

\[
\mathbb{E}_{R}[C_A(x,R)]
\]

Đây là thời gian kỳ vọng của thuật toán trên đầu vào cụ thể. Nó khác với chi phí trung bình theo đầu vào:

\[
\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

Nếu cả đầu vào và lựa chọn ngẫu nhiên đều thay đổi, có thể xét kỳ vọng kép:

\[
\mathbb{E}_{x\sim D_n,\,R}[C_A(x,R)]
\]

Khi trình bày bảo đảm của thuật toán ngẫu nhiên, cần nêu rõ đang lấy kỳ vọng theo lựa chọn ngẫu nhiên, theo phân bố đầu vào, hay theo cả hai. Một phát biểu “thời gian kỳ vọng” mà không nói rõ nguồn ngẫu nhiên có thể gây hiểu nhầm.

## 11. Phân biệt trung bình với khấu hao

Chi phí trung bình theo đầu vào sử dụng một phân bố xác suất để tính kỳ vọng. **Phân tích khấu hao** (*amortized analysis*) lại xét tổng chi phí của một chuỗi thao tác và phân bổ chi phí đó lên mỗi thao tác, không cần giả định xác suất.

Ví dụ, thao tác thêm phần tử vào mảng động thường có chi phí hằng số, nhưng khi mảng đầy, việc cấp phát mảng lớn hơn và sao chép phần tử có thể tốn \(O(n)\). Phân tích khấu hao chứng minh rằng tổng chi phí của một chuỗi \(m\) lần thêm vẫn là \(O(m)\) dưới chiến lược tăng dung lượng phù hợp, nên chi phí khấu hao mỗi lần thêm là \(O(1)\).

Đây không phải là giá trị trung bình theo một phân bố ngẫu nhiên của đầu vào. Bảo đảm khấu hao thường áp dụng cho mọi chuỗi thao tác hợp lệ và giới hạn tổng chi phí của chuỗi. Vì vậy, cần phân biệt:

- Trung bình: kỳ vọng theo một phân bố xác suất đã nêu.
- Khấu hao: giới hạn tổng chi phí theo chuỗi thao tác, không dựa vào xác suất.

## 12. Cách chọn và trình bày loại bảo đảm

Khi phân tích một thuật toán, có thể thực hiện theo trình tự:

1. Xác định đầu vào \(x\), điều kiện hợp lệ và kích thước \(n(x)\).
2. Chọn mô hình chi phí: phép so sánh, phép gán, thao tác bit, truy cập bộ nhớ hay thời gian đo.
3. Mô tả \(C_A(x)\) trên đầu vào cụ thể, đặc biệt là những đặc điểm của \(x\) ảnh hưởng số thao tác.
4. Tạo tập \(X_n\) gồm các đầu vào hợp lệ cùng kích thước.
5. Chọn loại bảo đảm phù hợp: min cho tốt nhất, max cho xấu nhất, hoặc kỳ vọng theo phân bố \(D_n\) cho trung bình.
6. Nếu dùng xác suất, mô tả rõ phân bố và lý do phân bố đó phù hợp với bài toán.
7. Nêu kết quả tiệm cận cùng loại bảo đảm, ví dụ “thời gian xấu nhất là \(\Theta(n^2)\)” hoặc “thời gian trung bình dưới phân bố đều là \(\Theta(n)\)”.

Khi đo thực nghiệm, nên lưu lại cả kích thước lẫn đặc điểm dữ liệu. Chỉ báo cáo một thời gian chạy trung bình mà không mô tả cách tạo dữ liệu, số lần chạy và cách tổng hợp có thể che khuất những trường hợp đầu vào làm thuật toán chậm đáng kể.

## 13. Những lỗi thường gặp

- **Cho rằng mọi đầu vào cùng kích thước có cùng chi phí:** thứ tự, giá trị và cấu trúc đầu vào có thể làm thay đổi đường chạy.
- **Gọi chi phí tốt nhất là bảo đảm cho mọi trường hợp:** min chỉ mô tả đầu vào thuận lợi nhất trong \(X_n\).
- **Nêu chi phí trung bình mà không nói phân bố:** kỳ vọng không xác định nếu chưa có mô hình xác suất.
- **Đồng nhất trung bình với xấu nhất:** trung bình thấp không loại trừ một số đầu vào có chi phí rất cao.
- **Nhầm chi phí trên đầu vào với chi phí theo kích thước:** \(C_A(x)\) phụ thuộc đầu vào cụ thể, còn \(W_A(n)\), \(B_A(n)\) và \(A_{A,D}(n)\) tổng hợp trên các đầu vào kích thước \(n\).
- **Nhầm trung bình với khấu hao:** khấu hao giới hạn tổng chi phí của chuỗi thao tác mà không cần phân bố xác suất.
- **Không nói rõ mô hình chi phí:** số phép toán, số lần truy cập bộ nhớ và thời gian thực tế là những đại lượng khác nhau.

Phân biệt chi phí trên từng đầu vào với chi phí trên một kích thước cố định giúp phát biểu bảo đảm chính xác. Khi nêu kết quả, hãy cho biết đang xét đầu vào nào, nhóm kích thước nào, loại bảo đảm nào và — nếu là trung bình — phân bố xác suất nào.
