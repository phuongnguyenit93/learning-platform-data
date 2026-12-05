# Chọn phần tử bằng median-of-medians và truy hồi chia không đều

Bài toán chọn phần tử (selection) yêu cầu tìm phần tử có thứ hạng xác định trong một tập dữ liệu, chẳng hạn phần tử nhỏ thứ \(k\), trung vị hoặc phần tử lớn thứ \(k\). Không nhất thiết phải sắp xếp toàn bộ dữ liệu mới trả lời được câu hỏi này. Thuật toán **median-of-medians** chọn một chốt (pivot) bằng cách lấy trung vị của các nhóm nhỏ rồi chọn trung vị của các trung vị. Cách chọn chốt này tạo ra bảo đảm về số phần tử bị loại sau mỗi lần phân hoạch, nhờ đó thuật toán có thời gian tuyến tính trong trường hợp xấu nhất.

Điểm đáng chú ý là truy hồi của thuật toán có hai bài toán con với kích thước khác nhau: một bài toán chọn trung vị trong tập các trung vị, và một bài toán chọn tiếp trong một phía của mảng đã phân hoạch. Vì kích thước hai bài toán con không bằng nhau, không thể áp dụng máy móc dạng cơ bản của định lý Master. Ta cần dùng cận kích thước của pivot và giải truy hồi chia không đều bằng phép thế hoặc một định lý tổng quát hơn.

Bài học này thuộc chương **Tìm kiếm và sắp xếp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào thuật toán chọn xác định, bảo đảm của nhóm năm, truy hồi không cân bằng, chứng minh thời gian xấu nhất \(\Theta(n)\) và sự khác nhau giữa median-of-medians với Quickselect ngẫu nhiên.

## 1. Bài toán chọn phần tử

Cho một mảng gồm \(n\) phần tử và một số nguyên \(k\), với \(1\leq k\leq n\). Ta cần tìm phần tử đứng ở vị trí thứ \(k\) nếu sắp xếp mảng theo thứ tự không giảm.

Phần tử cần tìm được gọi là **phần tử nhỏ thứ \(k\)**. Một số trường hợp đặc biệt:

- \(k=1\): phần tử nhỏ nhất.
- \(k=n\): phần tử lớn nhất.
- \(k=\lceil n/2\rceil\): một quy ước thường dùng cho trung vị dưới.
- Với \(n\) chẵn, trung vị có thể được định nghĩa là trung vị dưới, trung vị trên hoặc trung bình của hai phần tử giữa; thuật toán chọn trả về một phần tử theo thứ hạng, nên cần nêu rõ quy ước.

Ví dụ:

~~~text
A = [12, 4, 7, 3, 18, 9, 2]
~~~

Sau khi sắp xếp:

~~~text
[2, 3, 4, 7, 9, 12, 18]
~~~

Phần tử nhỏ thứ 4 là \(7\). Thuật toán selection chỉ cần tìm phần tử có thứ hạng đó; nó không bắt buộc phải sắp xếp các phần tử còn lại theo thứ tự đầy đủ.

## 2. Các cách giải và chi phí

Một cách trực tiếp là sắp xếp toàn bộ mảng rồi lấy phần tử ở vị trí \(k\). Với thuật toán sắp xếp so sánh hiệu quả:

\[
T_{\mathrm{sort}}(n)=O(n\log n).
\]

Selection có thể làm tốt hơn vì chỉ cần xác định một thứ hạng:

- Tìm min hoặc max bằng quét tuyến tính: \(\Theta(n)\).
- Quickselect với pivot ngẫu nhiên: kỳ vọng \(\Theta(n)\), nhưng trường hợp xấu nhất \(\Theta(n^2)\).
- Median-of-medians: \(\Theta(n)\) trong trường hợp xấu nhất.

Mục tiêu của median-of-medians là tạo một pivot đủ tốt theo một bảo đảm toán học, không phụ thuộc dữ liệu đầu vào có thuận lợi hay không. Đổi lại, thao tác chọn pivot phức tạp hơn và hằng số thời gian thường lớn hơn Quickselect ngẫu nhiên.

## 3. Ý tưởng phân hoạch quanh pivot

Giả sử đã chọn một pivot \(p\). Ta phân hoạch mảng thành ba vùng:

- \(L\): các phần tử nhỏ hơn \(p\).
- \(E\): các phần tử bằng \(p\).
- \(G\): các phần tử lớn hơn \(p\).

Ký hiệu kích thước lần lượt là \(|L|\), \(|E|\), \(|G|\). Ta có:

\[
|L|+|E|+|G|=n.
\]

Thứ hạng của pivot nằm trong đoạn:

\[
[|L|+1,\ |L|+|E|]
\]

theo cách đánh số thứ hạng từ 1.

Vì vậy:

1. Nếu \(k\leq |L|\), phần tử nhỏ thứ \(k\) nằm trong \(L\).
2. Nếu \(|L|<k\leq |L|+|E|\), đáp án bằng \(p\).
3. Nếu \(k>|L|+|E|\), đáp án nằm trong \(G\), với thứ hạng mới \(k-|L|-|E|\).

Phân hoạch ba vùng xử lý khóa trùng rõ ràng và tránh việc thuật toán tiếp tục đệ quy vào một vùng gồm nhiều phần tử bằng pivot.

## 4. Vì sao chọn pivot ngẫu nhiên chưa đủ cho cận xấu nhất?

Quickselect thường chọn một phần tử làm pivot, phân hoạch mảng rồi chỉ đệ quy vào phía chứa thứ hạng cần tìm. Nếu pivot chia mảng tương đối cân bằng, bài toán giảm nhanh. Nhưng nếu pivot liên tục là phần tử nhỏ nhất hoặc lớn nhất, kích thước phần đệ quy có thể chỉ giảm một phần tử.

Khi đó, truy hồi trường hợp xấu nhất có dạng:

\[
T(n)=T(n-1)+cn,
\]

với \(cn\) là chi phí phân hoạch. Khai triển:

\[
T(n)=c(n+(n-1)+\cdots+1)=\Theta(n^2).
\]

Chọn pivot ngẫu nhiên làm trường hợp xấu nhất có xác suất thấp và cho thời gian kỳ vọng tuyến tính, nhưng không loại bỏ khả năng xấu nhất. Median-of-medians xây pivot từ chính dữ liệu để bảo đảm mỗi lần phân hoạch loại bỏ một phần đủ lớn.

## 5. Xây median-of-medians bằng các nhóm năm

Thuật toán chia mảng thành các nhóm có tối đa năm phần tử. Với mỗi nhóm:

1. Sắp xếp nhóm nhỏ; vì có tối đa năm phần tử nên chi phí là hằng số.
2. Lấy phần tử giữa của nhóm làm trung vị nhóm.
3. Thu thập các trung vị nhóm vào mảng \(M\).
4. Chọn trung vị của \(M\) bằng chính thuật toán selection.
5. Dùng trung vị đó làm pivot để phân hoạch mảng ban đầu.

Với nhóm đầy đủ gồm năm phần tử:

~~~text
[a1, a2, a3, a4, a5]  ->  sắp xếp  ->  [b1, b2, b3, b4, b5]
                                      trung vị = b3
~~~

Trong mỗi nhóm đầy đủ:

- Có ít nhất ba phần tử không lớn hơn trung vị nhóm.
- Có ít nhất ba phần tử không nhỏ hơn trung vị nhóm.

Chính tính chất ba phần tử ở mỗi phía tạo ra bảo đảm cho pivot cuối cùng.

Nhóm cuối có thể có ít hơn năm phần tử. Ta vẫn sắp xếp nhóm đó và lấy phần tử giữa theo quy ước cố định. Vì chỉ có tối đa bốn phần tử thuộc nhóm không đầy đủ, ảnh hưởng của nhóm này được hấp thụ vào hằng số trong cận.

## 6. Mã giả của median-of-medians

Ta dùng thứ hạng \(k\) bắt đầu từ 1. Hàm phân hoạch trả về hai ranh giới \(lt\) và \(gt\), sao cho:

- Các phần tử trước \(lt\) nhỏ hơn pivot.
- Các phần tử từ \(lt\) đến \(gt\) bằng pivot.
- Các phần tử sau \(gt\) lớn hơn pivot.

Mã giả:

~~~text
SELECT(A, k):
    n = length(A)

    if n <= 5:
        sort A
        return A[k - 1]

    M = empty list

    divide A into groups of at most 5
    for each group:
        sort group
        append its middle element to M

    pivot_rank = ceil(length(M) / 2)
    pivot = SELECT(M, pivot_rank)

    (lt, gt) = PARTITION-THREE-WAY(A, pivot)

    left_size = lt
    equal_size = gt - lt + 1

    if k <= left_size:
        return SELECT(A[0 .. lt - 1], k)

    if k <= left_size + equal_size:
        return pivot

    return SELECT(
        A[gt + 1 .. n - 1],
        k - left_size - equal_size
    )
~~~

Trong mã giả, \(A\) có thể được thay đổi tại chỗ bởi bước phân hoạch. Nếu cần giữ nguyên mảng ban đầu, phải tạo bản sao hoặc dùng một cách phân hoạch không phá hủy; chi phí bộ nhớ và thời gian sao chép cần được tính thêm.

Với mảng rất nhỏ, ta dừng đệ quy và sắp xếp trực tiếp. Ngưỡng 5 chỉ minh họa; cài đặt thực tế có thể chọn ngưỡng khác để giảm chi phí gọi hàm.

## 7. Vì sao dùng trung vị của các trung vị?

Chọn trung vị của \(M\) có nghĩa pivot được đặt ở giữa các trung vị nhóm theo thứ tự. Do đó, xấp xỉ một nửa trung vị nhóm không lớn hơn pivot và một nửa không nhỏ hơn pivot.

Xét các nhóm đầy đủ có trung vị không nhỏ hơn pivot. Mỗi nhóm như vậy có ít nhất ba phần tử không nhỏ hơn trung vị nhóm, nên cũng không nhỏ hơn pivot.

Tương tự, mỗi nhóm đầy đủ có trung vị không lớn hơn pivot đóng góp ít nhất ba phần tử không lớn hơn pivot.

Ta không cần biết chính xác các phần tử nằm ở đâu trong mảng ban đầu. Chỉ cần biết có đủ nhiều phần tử ở hai phía để giới hạn kích thước vùng đệ quy sau phân hoạch.

## 8. Bảo đảm số phần tử ở hai phía

Gọi:

\[
g=\left\lceil\frac n5\right\rceil
\]

là số nhóm. Chọn pivot là một trung vị của \(g\) trung vị nhóm. Bỏ qua một số nhóm biên và nhóm chứa pivot, có ít nhất:

\[
\left\lfloor\frac g2\right\rfloor-2
\]

nhóm đầy đủ ở mỗi phía của pivot theo thứ tự trung vị nhóm.

Mỗi nhóm đầy đủ đóng góp ít nhất ba phần tử ở phía tương ứng. Do đó, số phần tử không nhỏ hơn pivot và số phần tử không lớn hơn pivot đều ít nhất:

\[
3\left(\left\lfloor\frac g2\right\rfloor-1\right).
\]

Vì \(g=\lceil n/5\rceil\), biểu thức này có dạng:

\[
\frac{3n}{10}-O(1).
\]

Nói cách khác, có ít nhất khoảng \(3n/10\) phần tử không nhỏ hơn pivot và ít nhất khoảng \(3n/10\) phần tử không lớn hơn pivot, sai khác một hằng số do làm tròn, nhóm không đầy đủ và nhóm chứa pivot.

Sau phân hoạch ba vùng:

- Vùng nhỏ hơn pivot có kích thước không vượt \(7n/10+O(1)\).
- Vùng lớn hơn pivot có kích thước không vượt \(7n/10+O(1)\).

Nếu thứ hạng cần tìm nằm trong một trong hai vùng nghiêm ngặt, thuật toán chỉ đệ quy vào vùng đó. Nếu nằm trong vùng bằng pivot, thuật toán kết thúc ngay.

Đây là bảo đảm then chốt: kích thước bài toán đệ quy sau phân hoạch không vượt khoảng 70% kích thước ban đầu, cộng một hằng số.

## 9. Xử lý phần tử trùng lặp

Nếu dữ liệu có nhiều phần tử bằng pivot, phân hoạch hai vùng đơn giản (nhỏ hơn và lớn hơn hoặc bằng) có thể để một vùng chứa rất nhiều phần tử bằng pivot. Thuật toán có nguy cơ không giảm đủ kích thước.

Phân hoạch ba vùng giải quyết vấn đề:

\[
A=L\cup E\cup G.
\]

Nếu \(k\) nằm trong đoạn thứ hạng của \(E\), ta trả về pivot. Không cần đệ quy vào vùng bằng pivot.

Nếu \(k\) nhỏ hơn đoạn thứ hạng của \(E\), ta chỉ xét \(L\). Vùng \(G\) và \(E\) đã bị loại bỏ. Nếu \(k\) lớn hơn đoạn đó, ta chỉ xét \(G\), đồng thời điều chỉnh thứ hạng.

Khi tất cả phần tử bằng nhau, \(L\) và \(G\) rỗng, còn \(E\) có kích thước \(n\). Thuật toán kết thúc sau một lần phân hoạch thay vì tiếp tục đệ quy.

## 10. Truy hồi chia không đều

Một lần gọi SELECT trên \(n\) phần tử thực hiện các công việc:

1. Chia thành nhóm và sắp xếp các nhóm nhỏ: tổng \(O(n)\).
2. Chọn trung vị của khoảng \(n/5\) trung vị nhóm: \(T(\lceil n/5\rceil)\).
3. Phân hoạch mảng quanh pivot: \(O(n)\).
4. Chọn tiếp trong tối đa một phía có kích thước \(7n/10+O(1)\): tối đa \(T(7n/10+O(1))\).

Vì vậy, truy hồi trường hợp xấu nhất có dạng:

\[
\boxed{
T(n)\leq
T\left(\left\lceil\frac n5\right\rceil\right)
+T\left(\frac{7n}{10}+O(1)\right)
+cn
}
\]

với \(c>0\) là hằng số.

Hai lời gọi đệ quy không có cùng kích thước. Một lời gọi xử lý tập trung vị nhóm, xấp xỉ \(n/5\); lời gọi còn lại xử lý một phía của phân hoạch, có kích thước tối đa xấp xỉ \(7n/10\).

Tổng hai tỷ lệ kích thước chính là:

\[
\frac15+\frac7{10}=\frac9{10}<1.
\]

Đây là lý do truy hồi vẫn có nghiệm tuyến tính dù có hai lời gọi đệ quy.

## 11. Vì sao định lý Master cơ bản không áp dụng trực tiếp?

Dạng cơ bản thường gặp của định lý Master là:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó có \(a\) bài toán con cùng kích thước \(n/b\). Median-of-medians có hai bài toán con với hệ số co khác nhau:

\[
T(n/5)+T(7n/10)+O(n).
\]

Không tồn tại một cặp hằng số \(a,b\) trong dạng cơ bản để mô tả chính xác cả hai kích thước con như nhau.

Có thể dùng định lý Akra-Bazzi, một mở rộng xử lý truy hồi có nhiều kích thước con khác nhau. Tuy nhiên, với truy hồi này, phép thế trực tiếp đủ để chứng minh cận tuyến tính và giúp nhìn rõ vai trò của tổng tỷ lệ kích thước.

Không nên gán tùy tiện \(a=2\), \(b=2\) rồi kết luận theo Master. Làm vậy sẽ thay đổi cấu trúc bài toán và có thể đưa ra cận sai.

## 12. Giải truy hồi bằng phép thế

Xét dạng đơn giản hóa:

\[
T(n)\leq T(n/5)+T(7n/10)+cn.
\]

Ta muốn chứng minh:

\[
T(n)=O(n).
\]

Giả sử với mọi kích thước nhỏ hơn \(n\), ta có giả thuyết quy nạp:

\[
T(m)\leq am
\]

với một hằng số \(a>0\) đủ lớn.

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&\leq a\frac n5+a\frac{7n}{10}+cn\\
&=a\left(\frac15+\frac7{10}\right)n+cn\\
&=\frac9{10}an+cn.
\end{aligned}
\]

Chọn \(a\) sao cho:

\[
\frac9{10}a+c\leq a.
\]

Điều này tương đương:

\[
c\leq\frac a{10},
\]

nên chỉ cần chọn \(a\geq10c\).

Khi đó:

\[
T(n)\leq an.
\]

Giả thuyết quy nạp được duy trì và suy ra \(T(n)=O(n)\).

Trong truy hồi chính xác có phép làm tròn và số hạng hằng:

\[
T(n)\leq T(\lceil n/5\rceil)
+T(7n/10+d)+cn
\]

với \(d\) là hằng số. Các phần cộng thêm \(O(1)\) được hấp thụ bằng cách chọn ngưỡng cơ sở đủ lớn và tăng hằng số \(a\). Hệ số tổng \(0.9\) để lại khoảng trống tuyến tính, nên các sai khác hằng số không làm đổi kết luận.

## 13. Cận dưới để có kết quả chặt \(\Theta(n)\)

Chứng minh phép thế cho ta cận trên:

\[
T(n)=O(n).
\]

Trong mô hình selection tổng quát, thuật toán phải xem xét thông tin từ các phần tử đầu vào. Nếu một phần tử hoàn toàn không được xét, ta có thể thay đổi giá trị của nó để làm thay đổi thứ hạng cần tìm mà không làm thay đổi các quan sát trước đó. Do đó, trong trường hợp xấu nhất cần ít nhất tuyến tính số lần đọc hoặc so sánh để xác định chính xác phần tử theo thứ hạng.

Vì vậy có cận dưới:

\[
T(n)=\Omega(n).
\]

Kết hợp hai cận:

\[
\boxed{T(n)=\Theta(n).}
\]

Đây là thời gian xấu nhất của median-of-medians trong mô hình so sánh với chi phí thao tác trên phần tử là hằng số.

## 14. Trực giác cây đệ quy

Ở mỗi nút của cây đệ quy, công việc không đệ quy là \(O(s)\), với \(s\) là kích thước bài toán tại nút. Hai bài toán con có tổng kích thước xấp xỉ không quá \(0.9s\).

Nếu bỏ qua các số hạng làm tròn ở mức tiệm cận, tổng kích thước bài toán ở độ sâu \(j\) bị chặn bởi:

\[
n\left(\frac9{10}\right)^j.
\]

Vì vậy tổng công việc ở các mức có dạng:

\[
cn+c(0.9n)+c(0.9^2n)+\cdots.
\]

Đây là chuỗi hình học hội tụ:

\[
\sum_{j\geq0}cn(0.9)^j
=\frac{cn}{1-0.9}
=10cn.
\]

Trực giác này giải thích tại sao tổng công việc là tuyến tính. Khi xử lý chứng minh chính thức, phép thế ở phần trước xử lý trực tiếp truy hồi và các hằng số biên.

Không phải cây đệ quy nào có hai nhánh cũng tuyến tính. Điều quan trọng là tổng kích thước các bài toán con giảm theo một tỷ lệ nhỏ hơn 1, trong khi công việc tại mỗi nút tuyến tính theo kích thước nút.

## 15. Ví dụ ước lượng với \(n=1000\)

Giả sử có 1000 phần tử:

- Chia thành khoảng 200 nhóm, mỗi nhóm tối đa 5 phần tử.
- Sắp xếp từng nhóm và lấy khoảng 200 trung vị.
- Chọn trung vị của 200 trung vị để làm pivot.
- Phân hoạch 1000 phần tử thành ba vùng.

Bảo đảm lý thuyết cho biết có xấp xỉ ít nhất 300 phần tử ở mỗi phía không nhỏ hơn và không lớn hơn pivot, sai khác một số hằng số do nhóm biên và làm tròn.

Do đó, nếu phải tiếp tục đệ quy ở vùng nhỏ hơn hoặc lớn hơn pivot, vùng đó có kích thước không vượt xấp xỉ 700 phần tử cộng một hằng số nhỏ.

Truy hồi minh họa:

\[
T(1000)\leq T(200)+T(700+O(1))+O(1000).
\]

Hai bài toán con có tổng kích thước khoảng 900, nhỏ hơn 1000. Ở các mức tiếp theo, tổng kích thước tiếp tục giảm theo cùng cơ chế. Ta không cần pivot chia chính xác thành hai nửa; chỉ cần bảo đảm đủ phần tử bị loại.

## 16. So sánh với Quickselect

Quickselect cũng phân hoạch quanh pivot và chỉ đệ quy vào một phía. Điểm khác biệt chính là cách chọn pivot:

| Thuộc tính | Quickselect ngẫu nhiên | Median-of-medians |
|---|---|---|
| Cách chọn pivot | Chọn ngẫu nhiên | Chọn từ trung vị các nhóm |
| Thời gian kỳ vọng | \(O(n)\) | \(O(n)\) |
| Thời gian xấu nhất | \(O(n^2)\) | \(O(n)\) |
| Bảo đảm kích thước phía đệ quy | Theo xác suất | Có cận xác định \(7n/10+O(1)\) |
| Hằng số thực tế | Thường nhỏ | Thường lớn hơn |
| Tính xác định | Phụ thuộc nguồn ngẫu nhiên | Xác định nếu quy tắc phá hòa cố định |

Quickselect ngẫu nhiên thường được chọn trong thực tế khi hiệu năng trung bình tốt và rủi ro xấu nhất chấp nhận được. Median-of-medians phù hợp khi cần bảo đảm thời gian xấu nhất tuyến tính, chẳng hạn trong hệ thống có giới hạn thời gian nghiêm ngặt.

## 17. Nhóm có kích thước khác năm

Nhóm năm là lựa chọn kinh điển vì tạo ra hệ số co đủ tốt với chi phí xử lý nhóm nhỏ thấp.

Với nhóm có kích thước lẻ \(s\), trung vị nhóm có ít nhất \((s+1)/2\) phần tử ở mỗi phía tính cả trung vị. Xấp xỉ một nửa trung vị nhóm nằm ở mỗi phía của trung vị các trung vị. Bỏ qua nhóm biên, số phần tử bị loại ở mỗi phía có tỷ lệ xấp xỉ:

\[
\frac{s+1}{4s}n.
\]

Do đó, một phía còn lại có kích thước xấp xỉ:

\[
\left(1-\frac{s+1}{4s}\right)n
=\frac{3s-1}{4s}n.
\]

Truy hồi có dạng:

\[
T(n)\leq T(n/s)
+T\left(\frac{3s-1}{4s}n\right)
+O(n).
\]

Tổng hệ số kích thước hai bài toán con xấp xỉ:

\[
\frac1s+\frac{3s-1}{4s}
=\frac34+\frac{3}{4s}.
\]

Với \(s=5\), tổng bằng \(0.9\), nhỏ hơn 1. Với \(s=3\), tổng bằng 1, nên lập luận phép thế đơn giản không còn tạo khoảng trống tuyến tính; truy hồi chuẩn cho nhóm ba không cho cùng bảo đảm tuyến tính bằng cách phân tích này.

Nhóm lớn hơn có thể cải thiện hệ số co lý thuyết, nhưng việc sắp xếp từng nhóm và các hằng số cài đặt tăng lên. Vì vậy nhóm năm thường là lựa chọn cân bằng giữa chứng minh và hiệu năng.

## 18. Phân hoạch ba vùng tại chỗ

Một phân hoạch ba vùng có thể thực hiện bằng ba chỉ số:

~~~text
PARTITION-THREE-WAY(A, pivot):
    lt = 0
    i = 0
    gt = length(A) - 1

    while i <= gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            swap(A[i], A[gt])
            gt = gt - 1
        else:
            i = i + 1

    return (lt, gt)
~~~

Bất biến trong vòng lặp:

- \(A[0..lt-1]\) nhỏ hơn pivot.
- \(A[lt..i-1]\) bằng pivot.
- \(A[i..gt]\) chưa được phân loại.
- \(A[gt+1..n-1]\) lớn hơn pivot.

Mỗi vòng xử lý ít nhất một phần tử chưa phân loại hoặc giảm biên phải. Do đó vòng lặp kết thúc sau \(O(n)\) bước.

Khi nhánh lớn hơn pivot hoán đổi với \(A[gt]\), không tăng \(i\), vì phần tử vừa chuyển từ cuối về vị trí \(i\) chưa được phân loại. Đây là chi tiết quan trọng để không bỏ sót phần tử.

## 19. Bộ nhớ và cách triển khai

Nếu phân hoạch tại chỗ, phần lớn dữ liệu được sắp lại ngay trong mảng đầu vào. Mảng trung vị nhóm có kích thước khoảng \(n/5\), nên cần \(O(n)\) bộ nhớ nếu lưu toàn bộ trung vị.

Độ sâu đệ quy có thể được phân tích theo hai nhánh:

- Nhánh chọn trung vị nhóm giảm kích thước theo hệ số \(1/5\).
- Nhánh chọn trong một phía giảm theo hệ số tối đa khoảng \(7/10\).

Đường đệ quy dài nhất giảm ít nhất theo một hệ số không đổi nhỏ hơn 1 ở mỗi bước đủ lớn, nên độ sâu là \(O(\log n)\). Nếu các mảng con được tạo bằng sao chép thay vì phân hoạch chỉ số tại chỗ, tổng bộ nhớ phụ có thể tăng và cần được tính riêng.

Một cài đặt có thể dùng khoảng chỉ số thay cho tạo mảng con:

~~~text
SELECT(A, left, right, k):
    # k là thứ hạng tương đối trong A[left .. right]
    # phân hoạch và gọi đệ quy với các khoảng chỉ số mới
~~~

Cách này tránh cấp phát và sao chép mảng con ở mỗi lần gọi. Tuy nhiên, cần điều chỉnh \(k\) chính xác khi chuyển sang vùng bên phải.

## 20. Cài đặt theo chỉ số và thứ hạng

Có hai quy ước thường gặp:

- Thứ hạng \(k\) bắt đầu từ 1: phần tử nhỏ nhất có thứ hạng 1.
- Chỉ số \(k\) bắt đầu từ 0: phần tử nhỏ nhất có chỉ số 0.

Nếu hàm dùng thứ hạng 1 nhưng mảng dùng chỉ số 0, ở trường hợp cơ sở phải trả về phần tử đã sắp xếp tại chỉ số \(k-1\).

Khi chuyển sang vùng phải, nếu vùng trái có \(l\) phần tử và vùng bằng pivot có \(e\) phần tử, thứ hạng mới là:

\[
k'=k-l-e.
\]

Khi chuyển sang vùng trái, thứ hạng không thay đổi vì các phần tử bị loại đều lớn hơn hoặc bằng pivot và nằm sau mọi phần tử trong vùng trái.

Sai lệch một đơn vị trong quy ước thứ hạng là lỗi phổ biến. Nên ghi rõ bất biến của \(k\) trong từng lời gọi: \(k\) luôn là thứ hạng của đáp án trong chính vùng đang xét.

## 21. Chứng minh tính đúng đắn của selection

Ta chứng minh thuật toán trả về phần tử nhỏ thứ \(k\) bằng quy nạp theo kích thước vùng.

**Cơ sở:** nếu vùng có tối đa năm phần tử, thuật toán sắp xếp toàn bộ vùng và trả về phần tử ở vị trí \(k-1\). Kết quả đúng theo định nghĩa thứ hạng.

**Bước quy nạp:** giả sử các lời gọi đệ quy trên vùng nhỏ hơn đều trả về đúng phần tử theo thứ hạng yêu cầu.

Sau phân hoạch quanh pivot \(p\), ba vùng \(L,E,G\) có thứ tự:

\[
\text{mọi phần tử của }L
\leq p
\leq\text{mọi phần tử của }G,
\]

và các phần tử trong \(E\) bằng \(p\). Cụ thể, mọi phần tử của \(L\) nhỏ hơn \(p\), còn mọi phần tử của \(G\) lớn hơn \(p\).

- Nếu \(k\leq|L|\), đáp án là phần tử nhỏ thứ \(k\) trong \(L\). Theo giả thuyết quy nạp, lời gọi đệ quy trả về đúng phần tử đó.
- Nếu \(|L|<k\leq|L|+|E|\), đáp án nằm trong vùng bằng pivot, nên trả về \(p\) là đúng.
- Nếu \(k>|L|+|E|\), đáp án là phần tử nhỏ thứ \(k-|L|-|E|\) trong \(G\). Theo giả thuyết quy nạp, lời gọi đệ quy trả về đúng phần tử.

Ba trường hợp phủ hết các giá trị hợp lệ của \(k\), nên thuật toán đúng.

## 22. Phân tích số phép so sánh

Trong mỗi lời gọi kích thước \(n\):

- Sắp xếp các nhóm có tối đa năm phần tử: mỗi nhóm tốn số phép so sánh hằng số, có \(O(n)\) nhóm, nên tổng \(O(n)\).
- Gọi selection đệ quy trên khoảng \(n/5\) trung vị.
- Phân hoạch ba vùng: mỗi phần tử được phân loại một số lần hằng số, nên \(O(n)\) phép so sánh.
- Gọi selection đệ quy trên tối đa một vùng \(7n/10+O(1)\).

Do đó:

\[
T(n)\leq T(n/5)+T(7n/10+O(1))+cn.
\]

Phép thế ở phần trước cho cận \(O(n)\). Cận dưới tuyến tính của selection cho kết quả:

\[
T(n)=\Theta(n).
\]

Đây là cận trường hợp xấu nhất. Nếu so sánh khóa có chi phí \(C\) thay vì hằng số, tổng thời gian so sánh có thể được biểu diễn là \(O(nC)\) trong mô hình đơn giản với chi phí so sánh đồng nhất.

## 23. Cận dưới của bài toán selection

Tìm phần tử nhỏ nhất đã cần ít nhất \(n-1\) phép so sánh: mỗi phần tử ngoài phần tử nhỏ nhất phải bị chứng minh thua một phần tử khác trong chuỗi so sánh.

Tìm phần tử theo một thứ hạng tổng quát cũng có cận dưới tuyến tính trong mô hình so sánh. Trực giác là mọi phần tử có thể ảnh hưởng đến thứ hạng; thuật toán không thể bỏ qua tùy ý một phần tử chưa được phân biệt với các phần tử khác.

Do đó, một thuật toán selection có thời gian \(O(n)\) trong trường hợp xấu nhất đạt tối ưu theo bậc tiệm cận:

\[
\Theta(n).
\]

Điều này không có nghĩa mọi bài toán chọn cụ thể cần cùng số phép so sánh. Chọn min, max, median và thứ hạng gần biên có thể có hằng số và cận chính xác khác nhau; kết luận ở đây là bậc tăng trưởng tổng quát.

## 24. Khi nào nên chọn median-of-medians?

Median-of-medians phù hợp khi:

- Cần bảo đảm thời gian xấu nhất tuyến tính.
- Dữ liệu đầu vào có thể do bên ngoài kiểm soát và có thứ tự bất lợi.
- Một trường hợp chạy rất lâu có thể vi phạm giới hạn thời gian hoặc dịch vụ.
- Thuật toán phía trên cần một pivot có bảo đảm xác định.

Quickselect ngẫu nhiên thường phù hợp khi:

- Thời gian kỳ vọng là tiêu chí chính.
- Hằng số nhỏ và tốc độ thực tế quan trọng.
- Xác suất gặp trường hợp xấu nhất có thể chấp nhận.
- Có cơ chế giới hạn thời gian hoặc chuyển sang thuật toán dự phòng.

Có thể dùng chiến lược lai: chạy Quickselect trong phần lớn trường hợp, theo dõi tiến triển phân hoạch, rồi chuyển sang median-of-medians nếu các phân hoạch liên tiếp quá lệch. Khi phân tích, cần chứng minh điều kiện chuyển đổi bảo đảm tổng thời gian xấu nhất của chiến lược lai.

## 25. Các biến thể và yêu cầu đầu ra

Thuật toán selection có thể trả về:

- Giá trị của phần tử nhỏ thứ \(k\).
- Chỉ số của một phần tử có giá trị đó.
- Cả phần tử và chỉ số ban đầu.
- Mảng đã phân hoạch sao cho phần tử nhỏ thứ \(k\) ở đúng vị trí, các phần tử hai phía chỉ cần thỏa quan hệ thứ tự.

Nếu có phần tử trùng nhau và cần trả về chỉ số ban đầu, cần định nghĩa quy tắc chọn một trong các bản sao. Có thể xem khóa thực tế là cặp \((value,index)\) để tạo thứ tự toàn phần ổn định theo chỉ số.

Median-of-medians không bảo đảm mảng được sắp xếp hoàn toàn. Sau khi hoàn tất, các phần tử bên trái vị trí thứ \(k\) không lớn hơn phần tử được chọn và các phần tử bên phải không nhỏ hơn nó, nhưng thứ tự bên trong từng phía có thể tùy ý.

Nếu ứng dụng cần danh sách đầy đủ theo thứ tự, vẫn phải sắp xếp thêm. Không được xem kết quả selection là kết quả sorting.

## 26. Chi phí bộ nhớ và I/O

Với cách triển khai tại chỗ:

- Mảng đầu vào được phân hoạch tại chỗ.
- Mảng trung vị nhóm có kích thước \(O(n/5)=O(n)\).
- Ngăn xếp đệ quy có độ sâu \(O(\log n)\).

Nếu tạo bản sao cho các vùng con ở mỗi lần đệ quy, dữ liệu có thể bị sao chép nhiều lần. Cần cộng chi phí sao chép và bộ nhớ tạm vào phân tích.

Khi dữ liệu lớn hơn RAM, việc đọc các nhóm năm và phân hoạch có thể gây I/O ngẫu nhiên. Cận \(O(n)\) trong mô hình RAM đếm số phép toán trên phần tử, không tự động đồng nghĩa với \(O(n/B)\) lần đọc khối tối ưu. Nếu chi phí I/O quan trọng, cần xem xét thuật toán chọn ngoài bộ nhớ và cách bố trí dữ liệu theo khối.

Trong một số ứng dụng, khóa là bản ghi lớn. Có thể phân hoạch bằng cách di chuyển chỉ số hoặc con trỏ đến bản ghi để giảm sao chép dữ liệu; khi đó cần tính chi phí truy cập và so sánh khóa riêng.

## 27. Đo thực nghiệm và hệ số hằng

Mặc dù median-of-medians có cận xấu nhất tuyến tính, nó thường thực hiện nhiều công việc phụ:

- Chia nhóm.
- Sắp xếp từng nhóm nhỏ.
- Tạo mảng trung vị.
- Gọi đệ quy để chọn pivot.
- Phân hoạch ba vùng.

Quickselect ngẫu nhiên thường có đường đi ngắn hơn trong dữ liệu thông thường. Vì vậy, để lựa chọn triển khai, nên đo:

- Tổng số phép so sánh.
- Số lần hoán đổi hoặc di chuyển phần tử.
- Số lần phân hoạch.
- Kích thước các vùng đệ quy.
- Thời gian trung bình và thời gian lớn nhất trên tập kiểm thử.
- Bộ nhớ phụ và số lần cấp phát.

Thử dữ liệu ngẫu nhiên, đã sắp xếp tăng, giảm, nhiều phần tử trùng, và các dãy được thiết kế để làm Quickselect phân hoạch lệch. Dùng cùng quy tắc so sánh và cùng yêu cầu đầu ra khi so sánh hai thuật toán.

Đo thực nghiệm giúp chọn ngưỡng dừng, cách sắp xếp nhóm nhỏ và chiến lược lai. Nó không thay thế chứng minh rằng kích thước phía đệ quy bị chặn bởi \(7n/10+O(1)\).

## 28. Quy trình giải một bài toán selection

Khi thiết kế thuật toán chọn phần tử:

1. **Xác định thứ hạng:** dùng chỉ số từ 0 hay thứ hạng từ 1; xác định quy ước trung vị khi \(n\) chẵn.
2. **Xử lý dữ liệu trùng:** quyết định trả về giá trị, chỉ số hay một bản sao theo quy tắc cụ thể.
3. **Chọn thuật toán:** Quickselect nếu chấp nhận kỳ vọng; median-of-medians nếu cần cận xấu nhất tuyến tính.
4. **Chia nhóm:** với median-of-medians chuẩn, dùng các nhóm tối đa năm phần tử.
5. **Chọn pivot:** đệ quy chọn trung vị của các trung vị nhóm.
6. **Phân hoạch ba vùng:** tạo vùng nhỏ hơn, bằng và lớn hơn pivot.
7. **Điều chỉnh thứ hạng:** khi đi sang vùng phải, trừ kích thước hai vùng đã loại.
8. **Chặn kích thước đệ quy:** chứng minh mỗi phía có tối đa \(7n/10+O(1)\) phần tử.
9. **Lập truy hồi:** \(T(n)\leq T(n/5)+T(7n/10+O(1))+O(n)\).
10. **Giải truy hồi:** dùng phép thế để chứng minh \(O(n)\), rồi kết hợp cận dưới \(\Omega(n)\).
11. **Tính bộ nhớ:** phân biệt mảng trung vị, vùng tạm, ngăn xếp và bản sao dữ liệu.
12. **Đo thực nghiệm:** so sánh hằng số với Quickselect và kiểm tra dữ liệu bất lợi.

## 29. Những lỗi thường gặp

- **Nghĩ rằng median-of-medians sắp xếp toàn bộ mảng:** thuật toán chỉ xác định phần tử theo thứ hạng và phân hoạch các vùng.
- **Chọn trung vị nhóm nhưng không chọn trung vị của các trung vị:** pivot khi đó không có bảo đảm loại bỏ phần tử cần thiết.
- **Bỏ qua nhóm không đầy đủ:** nhóm cuối có ít hơn năm phần tử, cần xử lý và đưa ảnh hưởng vào hằng số.
- **Không dùng phân hoạch ba vùng khi có khóa trùng:** vùng bằng pivot có thể khiến đệ quy không giảm đủ.
- **Khẳng định mỗi phía còn đúng một nửa:** pivot không nhất thiết là trung vị thật của toàn bộ mảng; bảo đảm là mỗi phía còn tối đa khoảng \(7n/10\), cộng hằng số.
- **Viết truy hồi thành hai bài toán con bằng nhau:** kích thước thực tế là khoảng \(n/5\) và \(7n/10\).
- **Áp dụng Master cơ bản trực tiếp:** hai bài toán con không cùng kích thước; cần phép thế hoặc Akra-Bazzi.
- **Chỉ chứng minh cận trên:** muốn kết luận \(\Theta(n)\) còn cần cận dưới tuyến tính.
- **Nhầm cận kỳ vọng của Quickselect với cận xấu nhất:** pivot ngẫu nhiên không loại bỏ trường hợp \(\Theta(n^2)\).
- **Quên điều chỉnh thứ hạng khi đi sang phải:** phải trừ số phần tử nhỏ hơn và bằng pivot đã loại.
- **Đếm thiếu chi phí tạo bản sao:** phân hoạch tại chỗ và sao chép vùng con có mô hình bộ nhớ khác nhau.
- **Dùng kết quả selection như mảng đã sắp xếp:** hai phía của vị trí được chọn không được sắp xếp nội bộ.

## 30. Tự kiểm tra

**Câu 1.** Bài toán selection yêu cầu tìm gì?

**Đáp án:** Phần tử có thứ hạng xác định trong dãy, chẳng hạn phần tử nhỏ thứ \(k\), mà không cần sắp xếp toàn bộ dãy.

**Câu 2.** Vì sao median-of-medians thường chia dữ liệu thành nhóm năm?

**Đáp án:** Trung vị của nhóm năm bảo đảm có ít nhất ba phần tử không lớn hơn và ba phần tử không nhỏ hơn trung vị nhóm. Kết hợp trung vị của các trung vị tạo ra cận loại bỏ đủ mạnh để truy hồi tuyến tính.

**Câu 3.** Vì sao cần chọn trung vị của các trung vị nhóm?

**Đáp án:** Nó bảo đảm xấp xỉ một nửa trung vị nhóm nằm ở mỗi phía, từ đó ít nhất khoảng \(3n/10\) phần tử của mảng nằm ở mỗi phía tương ứng của pivot.

**Câu 4.** Kích thước lớn nhất của phía được chọn đệ quy sau phân hoạch là bao nhiêu?

**Đáp án:** Không vượt quá \(7n/10+O(1)\) với nhóm năm, do có ít nhất khoảng \(3n/10\) phần tử không nhỏ hơn và không lớn hơn pivot.

**Câu 5.** Truy hồi trường hợp xấu nhất của median-of-medians có dạng nào?

**Đáp án:** \(T(n)\leq T(n/5)+T(7n/10+O(1))+O(n)\).

**Câu 6.** Vì sao truy hồi này có nghiệm \(O(n)\)?

**Đáp án:** Tổng tỷ lệ kích thước hai bài toán con là \(1/5+7/10=9/10<1\). Phép thế cho \(T(n)\leq an\) đóng được khi chọn hằng số \(a\) đủ lớn.

**Câu 7.** Tại sao không áp dụng trực tiếp Master cơ bản?

**Đáp án:** Master cơ bản mô tả các bài toán con cùng kích thước \(n/b\), còn truy hồi này có hai kích thước khác nhau. Có thể dùng phép thế hoặc định lý Akra-Bazzi.

**Câu 8.** Median-of-medians khác Quickselect ngẫu nhiên ở bảo đảm nào?

**Đáp án:** Median-of-medians bảo đảm thời gian xấu nhất \(\Theta(n)\); Quickselect ngẫu nhiên có thời gian kỳ vọng \(\Theta(n)\) nhưng trường hợp xấu nhất có thể là \(\Theta(n^2)\).

## Kết luận

Median-of-medians giải bài toán chọn phần tử bằng cách chia dữ liệu thành các nhóm năm, lấy trung vị từng nhóm rồi chọn trung vị của các trung vị làm pivot. Bảo đảm nhóm cho biết mỗi phía của pivot có ít nhất khoảng \(3n/10\) phần tử, nên phía được chọn đệ quy có kích thước tối đa \(7n/10+O(1)\). Truy hồi thu được là \(T(n)\leq T(n/5)+T(7n/10+O(1))+O(n)\). Tổng tỷ lệ kích thước hai bài toán con bằng \(0.9<1\), vì vậy phép thế chứng minh cận trên \(O(n)\); cận dưới selection là \(\Omega(n)\), cho kết quả \(\Theta(n)\) trong trường hợp xấu nhất. Cần phân biệt bảo đảm này với thời gian kỳ vọng của Quickselect, xử lý khóa trùng bằng phân hoạch ba vùng và tính riêng chi phí bộ nhớ, sao chép và I/O của cách triển khai.
