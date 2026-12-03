# Tìm kiếm tuyến tính và phân bố vị trí cần tìm

Tìm kiếm tuyến tính (linear search) kiểm tra lần lượt các phần tử cho đến khi gặp giá trị cần tìm hoặc đi hết dữ liệu. Thuật toán đơn giản, không yêu cầu mảng đã sắp xếp và có thể dừng sớm nếu mục tiêu nằm gần đầu danh sách. Vì vậy, ngoài kích thước đầu vào, thời gian chạy còn phụ thuộc vào vị trí xuất hiện của mục tiêu và xác suất mục tiêu nằm ở từng vị trí.

Một kết luận như “tìm kiếm tuyến tính có thời gian trung bình \(O(n)\)” chưa mô tả hết hành vi của thuật toán. Nếu mục tiêu thường nằm ở đầu danh sách, số phép so sánh kỳ vọng có thể nhỏ hơn nhiều so với trường hợp mục tiêu phân bố đều. Nếu mục tiêu thường không xuất hiện, thuật toán phải quét hết danh sách. Bài học này xây dựng mô hình chi phí theo vị trí, tính kỳ vọng với phân phối tổng quát và giải thích vì sao cần nêu rõ giả định về dữ liệu khi phân tích average-case.

## 1. Bài toán tìm kiếm tuyến tính

Cho một dãy gồm \(n\) phần tử:

\[
A=(a_1,a_2,\ldots,a_n)
\]

Với giá trị cần tìm \(x\), thuật toán kiểm tra các phần tử từ trái sang phải. Nếu gặp phần tử bằng \(x\), thuật toán trả về vị trí đầu tiên tìm thấy. Nếu duyệt hết dãy mà không có phần tử phù hợp, thuật toán trả về một kết quả báo không tìm thấy.

Mã giả:

    function linear_search(A, x):
        for i = 1 to length(A):
            if A[i] == x:
                return i
        return NOT_FOUND

Thuật toán không cần dữ liệu được sắp xếp. Nó chỉ cần khả năng truy cập lần lượt từng phần tử và so sánh phần tử đó với mục tiêu.

Trong bài học này, chi phí chính được đo bằng số lần so sánh khóa \(A[i]=x\). Ta giả sử mỗi phép so sánh và mỗi lần tăng chỉ số có chi phí hằng số. Nếu phép so sánh đối tượng có chi phí lớn, hoặc truy cập phần tử cần I/O, cần bổ sung chi phí đó vào mô hình.

## 2. Số phép so sánh phụ thuộc vào vị trí mục tiêu

Đánh số vị trí từ 1 đến \(n\). Nếu lần xuất hiện đầu tiên của \(x\) nằm ở vị trí \(i\), thuật toán thực hiện đúng \(i\) phép so sánh rồi dừng.

\[
C(i)=i
\]

Nếu \(x\) không xuất hiện trong dãy, thuật toán phải kiểm tra toàn bộ \(n\) phần tử:

\[
C(\text{không tìm thấy})=n
\]

Do đó, chi phí của một lần tìm kiếm có thể nằm từ 1 đến \(n\) phép so sánh nếu mục tiêu xuất hiện, hoặc đúng \(n\) phép so sánh nếu mục tiêu vắng mặt.

Điều này cho thấy thời gian không chỉ phụ thuộc \(n\). Hai lần tìm trên cùng một dãy có thể có chi phí rất khác nhau nếu mục tiêu nằm ở các vị trí khác nhau.

## 3. Trường hợp tốt nhất, xấu nhất và cận theo từng đầu vào

**Trường hợp tốt nhất:** mục tiêu nằm ở vị trí đầu tiên. Chỉ cần một phép so sánh:

\[
C_{\mathrm{best}}(n)=1=\Theta(1)
\]

**Trường hợp xấu nhất:** mục tiêu nằm ở vị trí cuối cùng hoặc không xuất hiện. Thuật toán thực hiện \(n\) phép so sánh:

\[
C_{\mathrm{worst}}(n)=n=\Theta(n)
\]

**Cận cho một lần chạy cụ thể:** nếu lần xuất hiện đầu tiên ở vị trí \(i\), chi phí là \(\Theta(i)\); nếu không xuất hiện, chi phí là \(\Theta(n)\).

Vì tồn tại đầu vào khiến thuật toán kiểm tra tất cả phần tử, độ phức tạp worst-case theo kích thước dãy là \(\Theta(n)\), dù một số lần chạy có thể chỉ tốn hằng số.

## 4. Kỳ vọng khi vị trí mục tiêu có phân phối xác suất

Giả sử mục tiêu chắc chắn xuất hiện đúng một lần. Gọi \(p_i\) là xác suất mục tiêu nằm ở vị trí \(i\), với:

\[
p_i\geq0,\qquad \sum_{i=1}^{n}p_i=1
\]

Số phép so sánh kỳ vọng là:

\[
\boxed{\mathbb{E}[C]=\sum_{i=1}^{n}i\,p_i}
\]

Mỗi vị trí được nhân với xác suất tương ứng. Vị trí có xác suất lớn đóng góp nhiều hơn vào kỳ vọng; vị trí ít khi xuất hiện đóng góp ít hơn.

Đây là công thức average-case theo phân phối vị trí mục tiêu. Nếu thay đổi các xác suất \(p_i\), kỳ vọng có thể thay đổi dù thuật toán và kích thước dãy không đổi.

### Ví dụ phân phối không đều

Giả sử dãy có 5 phần tử và mục tiêu chắc chắn xuất hiện. Xác suất vị trí đầu tiên được tìm thấy là:

| Vị trí \(i\) | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Xác suất \(p_i\) | 0,50 | 0,25 | 0,15 | 0,07 | 0,03 |
| Số so sánh nếu ở vị trí \(i\) | 1 | 2 | 3 | 4 | 5 |

Kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C]
&=1(0{,}50)+2(0{,}25)+3(0{,}15)\\
&\quad+4(0{,}07)+5(0{,}03)\\
&=1{,}88
\end{aligned}
\]

Số phép so sánh kỳ vọng chỉ là 1,88, nhỏ hơn nhiều so với \(n=5\). Nguyên nhân là xác suất mục tiêu nằm gần đầu dãy cao.

## 5. Trường hợp vị trí mục tiêu phân bố đều

Nếu mục tiêu chắc chắn xuất hiện và mỗi vị trí có xác suất như nhau:

\[
p_i=\frac1n
\]

Khi đó:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{i=1}^{n}i\frac1n\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Vì vậy:

\[
\mathbb{E}[C]=\Theta(n)
\]

Kết quả này thường được gọi là số phép so sánh trung bình khi phần tử cần tìm có khả năng như nhau ở mọi vị trí và chắc chắn tồn tại.

Không nên áp dụng công thức \((n+1)/2\) nếu phân phối không đều hoặc nếu mục tiêu có thể vắng mặt mà chưa đưa trường hợp đó vào mô hình.

## 6. Khi mục tiêu có thể không xuất hiện

Trong thực tế, tìm kiếm có thể thất bại. Gọi:

- \(q\) là xác suất mục tiêu không xuất hiện.
- \(p_i\) là xác suất mục tiêu xuất hiện lần đầu ở vị trí \(i\).

Khi đó:

\[
q+\sum_{i=1}^{n}p_i=1
\]

Số phép so sánh kỳ vọng là:

\[
\boxed{\mathbb{E}[C]=qn+\sum_{i=1}^{n}i\,p_i}
\]

Có thể viết tương đương bằng xác suất xuất hiện \(1-q\) và kỳ vọng có điều kiện khi tìm thấy:

\[
\mathbb{E}[C]
=qn+(1-q)\mathbb{E}[C\mid\text{tìm thấy}]
\]

Trong trường hợp mục tiêu xuất hiện, nếu vị trí phân bố đều:

\[
\mathbb{E}[C\mid\text{tìm thấy}]=\frac{n+1}{2}
\]

Do đó:

\[
\mathbb{E}[C]
=qn+(1-q)\frac{n+1}{2}
\]

Nếu \(q\) là một hằng số dương không phụ thuộc \(n\), thành phần \(qn\) đã đủ để kỳ vọng là \(\Theta(n)\). Ngay cả khi các lần tìm thấy thường dừng sớm, xác suất thất bại cố định vẫn khiến chi phí kỳ vọng tăng tuyến tính.

Nếu \(q=0\), không có trường hợp thất bại và kết quả phụ thuộc vào phân phối vị trí thành công. Nếu \(q\) giảm theo \(n\), cần thay giá trị cụ thể của \(q(n)\) vào công thức thay vì mặc định kỳ vọng là tuyến tính.

## 7. Ví dụ: phân phối nghiêng về đầu dãy có thể cho kỳ vọng hằng số

Xét trường hợp mục tiêu chắc chắn xuất hiện và xác suất vị trí giảm theo cấp số nhân:

\[
p_i=
\begin{cases}
2^{-i}, & 1\leq i<n\\
2^{-(n-1)}, & i=n
\end{cases}
\]

Các xác suất cộng lại bằng 1. Số phép so sánh kỳ vọng:

\[
\mathbb{E}[C]
=\sum_{i=1}^{n-1}\frac{i}{2^i}
+\frac{n}{2^{n-1}}
\]

Dùng công thức tổng:

\[
\sum_{i=1}^{m}\frac{i}{2^i}
=2-\frac{m+2}{2^m}
\]

với \(m=n-1\), ta được:

\[
\mathbb{E}[C]=2-\frac{1}{2^{n-1}}<2
\]

Vì thế:

\[
\mathbb{E}[C]=\Theta(1)
\]

trong khi worst-case vẫn là \(\Theta(n)\).

Hai kết luận này không mâu thuẫn. Cận worst-case xét vị trí bất lợi nhất; kỳ vọng xét tần suất của mọi vị trí theo một phân phối cụ thể. Phân phối trong ví dụ đặt phần lớn xác suất ở những vị trí đầu, nên số so sánh trung bình bị chặn bởi một hằng số.

Nếu bổ sung xác suất thất bại \(q>0\) cố định, kỳ vọng sẽ có thêm \(qn\), và không còn là hằng số:

\[
\mathbb{E}[C]=qn+(1-q)\Theta(1)=\Theta(n)
\]

Đây là lý do phải nói rõ liệu mục tiêu có chắc chắn xuất hiện hay không.

## 8. Dãy có phần tử trùng lặp

Nếu giá trị \(x\) xuất hiện nhiều lần, mã giả ở phần đầu trả về lần xuất hiện đầu tiên. Gọi \(J\) là vị trí nhỏ nhất thỏa \(A[J]=x\). Khi tìm thấy, số phép so sánh là:

\[
C=J
\]

Phân phối cần dùng trong công thức kỳ vọng là phân phối của **vị trí xuất hiện đầu tiên**, không phải phân phối của một lần xuất hiện bất kỳ.

Ví dụ, nếu \(x\) xuất hiện tại các vị trí 2, 5 và 8, thuật toán trả về vị trí 2 và chỉ thực hiện 2 phép so sánh. Hai vị trí sau không ảnh hưởng đến số phép so sánh của cách cài đặt dừng ngay khi gặp kết quả đầu tiên.

Nếu bài toán yêu cầu tìm tất cả vị trí xuất hiện, thuật toán phải quét hết dãy và chi phí so sánh luôn là \(n\), bất kể phần tử đầu tiên xuất hiện ở đâu. Nếu chỉ yêu cầu tìm một vị trí bất kỳ nhưng thuật toán vẫn duyệt từ trái sang phải, vị trí được trả về vẫn là lần xuất hiện đầu tiên.

## 9. Xác suất mục tiêu ở mỗi vị trí được hình thành như thế nào?

Phân phối vị trí mục tiêu phụ thuộc cách dữ liệu được tạo và cách truy vấn được chọn.

Một số mô hình có thể gặp:

- **Chọn vị trí đều:** một vị trí trong dãy được chọn ngẫu nhiên với xác suất \(1/n\).
- **Truy vấn theo mức độ phổ biến:** một số giá trị được tìm thường xuyên hơn những giá trị khác.
- **Dữ liệu có thứ tự thời gian:** phần tử mới thêm thường được truy vấn nhiều hơn phần tử cũ.
- **Dữ liệu phân nhóm:** các giá trị thuộc nhóm phổ biến thường xuất hiện ở những vị trí cụ thể.
- **Truy vấn có thể thất bại:** một phần truy vấn yêu cầu giá trị không có trong dãy.

Không có một phân phối “trung bình” mặc định đúng cho mọi ứng dụng. Nếu dữ liệu đến từ nhật ký truy cập hoặc hệ thống thực tế, có thể ước lượng \(p_i\) từ mẫu truy vấn, nhưng cần lưu ý mẫu có đại diện cho tải tương lai hay không.

## 10. Sắp xếp phần tử theo tần suất truy vấn

Nếu danh sách chứa các mục cố định và truy vấn có xác suất khác nhau, thứ tự lưu trữ ảnh hưởng đến số so sánh kỳ vọng.

Giả sử mục \(j\) được truy vấn với xác suất \(r_j\), và mỗi mục xuất hiện đúng một lần. Nếu đặt mục \(j\) ở vị trí \(i_j\), số phép so sánh kỳ vọng là:

\[
\mathbb{E}[C]=\sum_j r_j i_j
\]

Với chi phí so sánh bằng nhau và chỉ xét truy vấn thành công, việc đặt các mục có xác suất truy vấn lớn hơn ở vị trí nhỏ hơn sẽ không làm tăng kỳ vọng. Ta có thể chứng minh bằng cách xét hai mục kề nhau.

Giả sử \(r_a\geq r_b\), nhưng \(a\) ở vị trí \(i+1\) và \(b\) ở vị trí \(i\). Chi phí của thứ tự hiện tại cho hai mục là:

\[
r_a(i+1)+r_bi
\]

Đổi chỗ hai mục cho chi phí:

\[
r_ai+r_b(i+1)
\]

Phần thay đổi bằng:

\[
\left[r_a(i+1)+r_bi\right]
-\left[r_ai+r_b(i+1)\right]
=r_a-r_b\geq0
\]

Do đó đổi chỗ không làm chi phí tăng. Lặp lại lập luận này cho thấy thứ tự xác suất giảm dần là tối ưu trong mô hình đơn giản nói trên.

Tuy nhiên, việc sắp xếp lại có thể tốn chi phí, làm thay đổi chỉ số mà ứng dụng đang sử dụng hoặc không phù hợp khi danh sách được cập nhật liên tục. Cần tính cả chi phí duy trì thứ tự và yêu cầu nghiệp vụ.

## 11. Tìm kiếm tuyến tính so với tìm kiếm nhị phân

Tìm kiếm nhị phân yêu cầu dữ liệu được sắp xếp và giảm vùng tìm kiếm còn một nửa sau mỗi bước. Nó có thời gian \(O(\log n)\) cho một truy vấn.

Tìm kiếm tuyến tính không cần sắp xếp và có thời gian worst-case \(O(n)\). So sánh cần tính cả chi phí chuẩn bị dữ liệu:

| Tiêu chí | Tìm kiếm tuyến tính | Tìm kiếm nhị phân |
|---|---|---|
| Yêu cầu dữ liệu | Không cần sắp xếp | Cần sắp xếp |
| Trường hợp tốt nhất | \(O(1)\) | \(O(1)\) |
| Trường hợp xấu nhất | \(O(n)\) | \(O(\log n)\) |
| Phân tích trung bình | Phụ thuộc phân phối vị trí | Phụ thuộc phân phối và mô hình truy vấn, thường \(O(\log n)\) |
| Phù hợp | Dữ liệu nhỏ, không sắp xếp, truy vấn ít hoặc mục tiêu hay ở đầu | Dữ liệu đã sắp xếp, nhiều truy vấn, cần cận logarithm |

Nếu danh sách chưa sắp xếp và chỉ tìm một lần, sắp xếp để dùng tìm kiếm nhị phân có thể tốn \(O(n\log n)\), cao hơn một lượt tuyến tính. Nếu thực hiện nhiều truy vấn trên cùng dữ liệu và dữ liệu ít thay đổi, chi phí sắp xếp có thể được phân bổ cho nhiều lần tìm kiếm.

Một phân tích đơn giản: nếu cần \(m\) truy vấn, tìm tuyến tính có worst-case \(O(mn)\); sắp xếp một lần rồi tìm nhị phân có chi phí \(O(n\log n+m\log n)\), chưa tính chi phí cập nhật. Lựa chọn phụ thuộc số truy vấn, cấu trúc dữ liệu và phân phối truy vấn.

## 12. Phân tích số phép so sánh và thời gian thực tế

Số phép so sánh là mô hình chi phí chính, nhưng thời gian thực tế còn phụ thuộc:

- Chi phí đọc phần tử và truy cập bộ nhớ.
- Chi phí so sánh hai khóa, đặc biệt nếu khóa là chuỗi hoặc đối tượng phức tạp.
- Vị trí dữ liệu trong cache CPU.
- Chi phí gọi hàm, kiểm tra điều kiện và xử lý kết quả.
- Chi phí đồng bộ hoặc I/O nếu dữ liệu nằm ngoài bộ nhớ chính.

Với mảng liên tục trong bộ nhớ, truy cập tuần tự thường có tính cục bộ tốt. Với danh sách liên kết hoặc dữ liệu nằm trên đĩa, mỗi bước tiến có thể đắt hơn nhiều. Công thức kỳ vọng số phép so sánh vẫn hữu ích, nhưng muốn dự đoán thời gian cần gán chi phí phù hợp cho mỗi lần truy cập.

Nếu chi phí truy cập vị trí \(i\) là \(d_i\), chi phí kỳ vọng tổng quát có thể viết:

\[
\mathbb{E}[C_{\mathrm{cost}}]
=\sum_{i=1}^{n}p_i\left(\sum_{j=1}^{i}d_j\right)
+q\left(\sum_{j=1}^{n}d_j\right)
\]

Trong đó \(p_i\) là xác suất lần xuất hiện đầu tiên ở vị trí \(i\), còn \(q\) là xác suất không tìm thấy. Khi mọi \(d_i=1\), công thức trở về số phép so sánh kỳ vọng.

## 13. Giới hạn của kết luận average-case

Một báo cáo như “tìm kiếm tuyến tính có trung bình 3 phép so sánh” chỉ có ý nghĩa khi biết phân phối dùng để tính hoặc đo.

Không thể từ con số đó tự suy ra:

- Mọi lần tìm đều cần tối đa 3 phép so sánh.
- Trường hợp xấu nhất là hằng số.
- 99% truy vấn cần không quá 3 phép so sánh.
- Mục tiêu luôn xuất hiện.
- Phân phối vị trí trong tương lai giống phân phối đã đo.

Nếu xác suất mục tiêu ở vị trí cuối hoặc không xuất hiện tăng lên, kỳ vọng có thể tăng. Nếu dữ liệu thay đổi thứ tự, phân phối truy vấn thay đổi hoặc có thêm truy vấn thất bại, mô hình cũ cần được tính lại.

Vì vậy, một kết luận average-case nên nêu rõ:

1. Dãy có bao nhiêu phần tử.
2. Mục tiêu có chắc chắn xuất hiện không.
3. Nếu có, phân phối của vị trí xuất hiện đầu tiên.
4. Nếu không, xác suất không xuất hiện.
5. Đang đếm phép so sánh hay thời gian thực tế.
6. Phân phối là giả định toán học hay ước lượng từ dữ liệu quan sát.

## 14. Quy trình phân tích tìm kiếm tuyến tính

Khi phân tích một bài toán tìm kiếm tuyến tính, hãy thực hiện:

1. **Xác định cách trả kết quả:** trả về lần xuất hiện đầu tiên, bất kỳ lần xuất hiện nào hay tất cả vị trí?
2. **Xác định chi phí:** số phép so sánh, số lần truy cập hay thời gian chạy?
3. **Mô tả từng trường hợp:** vị trí đầu tiên, vị trí cuối cùng và không tìm thấy.
4. **Lập phân phối:** xác định \(p_i\) cho từng vị trí và \(q\) cho trường hợp vắng mặt.
5. **Tính kỳ vọng:** dùng \(\mathbb{E}[C]=qn+\sum_i i p_i\).
6. **Xét mô hình đặc biệt:** phân phối đều, phân phối nghiêng về đầu hoặc phân phối từ dữ liệu thực tế.
7. **Tách worst-case và average-case:** không dùng kỳ vọng thay cho cận mọi đầu vào.
8. **So sánh phương án:** tính chi phí sắp xếp, số truy vấn và chi phí cập nhật nếu cân nhắc tìm kiếm nhị phân.
9. **Kiểm tra giả định:** dãy có trùng phần tử không, dữ liệu có thay đổi không và truy vấn thất bại chiếm tỷ lệ bao nhiêu?

## 15. Những lỗi thường gặp

**Mặc định mục tiêu phân bố đều.** Công thức \((n+1)/2\) chỉ đúng khi mục tiêu chắc chắn xuất hiện và mỗi vị trí có xác suất \(1/n\).

**Bỏ qua truy vấn thất bại.** Nếu mục tiêu không xuất hiện, thuật toán phải kiểm tra đủ \(n\) phần tử. Xác suất thất bại cần có trong công thức kỳ vọng.

**Dùng vị trí của một lần xuất hiện bất kỳ khi thuật toán trả lần đầu tiên.** Với phần tử trùng, phải dùng phân phối của vị trí xuất hiện đầu tiên.

**Dùng kỳ vọng để khẳng định worst-case.** Kỳ vọng nhỏ không loại bỏ trường hợp phải quét toàn bộ dãy.

**Gọi trung bình mẫu là phân phối thật.** Số liệu quan sát chỉ ước lượng phân phối; cần nêu cách lấy mẫu và độ tin cậy nếu đưa ra kết luận thống kê.

**Bỏ qua chi phí chuẩn bị dữ liệu.** Sắp xếp để dùng tìm kiếm nhị phân có thể không đáng nếu chỉ có một truy vấn.

**Đồng nhất số phép so sánh với thời gian thực tế.** Khóa phức tạp, truy cập ngoài bộ nhớ và I/O có thể làm chi phí mỗi bước khác nhau.

## 16. Bài tập tự kiểm tra

**Bài 1.** Dãy có \(n\) phần tử và mục tiêu chắc chắn ở vị trí được chọn đều. Số phép so sánh kỳ vọng là bao nhiêu?

Đáp án:

\[
\mathbb{E}[C]=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
\]

**Bài 2.** Mục tiêu không xuất hiện. Thuật toán thực hiện bao nhiêu phép so sánh?

Đáp án: \(n\) phép so sánh, vì phải kiểm tra hết dãy.

**Bài 3.** Xác suất mục tiêu không xuất hiện là \(q\), còn khi xuất hiện thì vị trí phân bố đều. Kỳ vọng số phép so sánh là gì?

Đáp án:

\[
\mathbb{E}[C]=qn+(1-q)\frac{n+1}{2}
\]

**Bài 4.** Một lần tìm kiếm có mục tiêu ở vị trí đầu tiên với xác suất 0,8 và ở vị trí cuối cùng với xác suất 0,2. Kỳ vọng số phép so sánh là bao nhiêu?

Đáp án:

\[
\mathbb{E}[C]=0{,}8\cdot1+0{,}2\cdot n
=0{,}8+0{,}2n
\]

Với \(n\) tăng, kỳ vọng vẫn là \(\Theta(n)\) vì xác suất cố định 0,2 đặt ở vị trí cuối.

**Bài 5.** Nếu mục tiêu chắc chắn xuất hiện và có phân phối vị trí nghiêng mạnh về đầu dãy, kỳ vọng có thể là \(O(1)\) trong khi worst-case là \(O(n)\) không?

Đáp án: Có. Ví dụ phân phối giảm theo cấp số nhân có thể cho kỳ vọng bị chặn bởi hằng số, dù vẫn tồn tại đầu vào khiến thuật toán quét đến phần tử cuối.

## 17. Kết luận

Tìm kiếm tuyến tính có chi phí đúng bằng vị trí xuất hiện đầu tiên của mục tiêu; nếu mục tiêu không xuất hiện, chi phí là \(n\) phép so sánh. Vì thế, worst-case là \(\Theta(n)\), còn best-case là \(\Theta(1)\). Kỳ vọng phụ thuộc phân phối vị trí:

\[
\mathbb{E}[C]=qn+\sum_{i=1}^{n}i\,p_i
\]

Khi mục tiêu chắc chắn xuất hiện đều ở mọi vị trí, kỳ vọng là \((n+1)/2=\Theta(n)\). Khi xác suất tập trung ở đầu dãy, kỳ vọng có thể nhỏ hơn nhiều, thậm chí \(\Theta(1)\), nhưng điều đó không thay đổi worst-case. Phân tích đúng cần nêu rõ phân phối, xác suất thất bại, cách xử lý phần tử trùng và đại lượng chi phí đang đo.
