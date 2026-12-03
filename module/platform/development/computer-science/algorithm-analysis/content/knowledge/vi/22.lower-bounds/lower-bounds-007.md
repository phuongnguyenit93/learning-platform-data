# Cận cho tìm phần tử lớn nhất bằng các phép so sánh

Cho một dãy gồm \(n\) phần tử chưa được sắp xếp. Bài toán là tìm một phần tử có giá trị lớn nhất bằng cách chỉ sử dụng phép so sánh giữa hai phần tử. Câu hỏi không chỉ là tìm một thuật toán chạy nhanh, mà còn là xác định số phép so sánh ít nhất mà bất kỳ thuật toán đúng nào cũng phải thực hiện trong trường hợp xấu nhất.

Trong mô hình so sánh với các khóa phân biệt, cần ít nhất \(n-1\) phép so sánh. Một lượt quét tuyến tính đạt đúng \(n-1\) phép so sánh. Vì vậy, cận dưới là chặt và số phép so sánh tối ưu chính xác bằng \(n-1\), tức:

\[
\boxed{C_{\min}(n)=n-1=\Theta(n).}
\]

Bài học này xây dựng cận dưới bằng lập luận ứng viên chưa từng thua, đối chiếu với thuật toán đạt cận, rồi phân biệt số phép so sánh tuần tự với công việc và thời gian khi có thể so sánh song song.

## 1. Phát biểu bài toán

Cho dãy:

\[
A=(a_1,a_2,\ldots,a_n)
\]

gồm \(n\ge1\) phần tử thuộc một tập có thứ tự toàn phần. Cần trả về một chỉ số \(k\) sao cho:

\[
a_k\ge a_i
\quad\text{với mọi }i\in\{1,\ldots,n\}.
\]

Nếu các giá trị phân biệt, phần tử lớn nhất là duy nhất. Nếu có giá trị trùng nhau, thuật toán có thể trả về bất kỳ chỉ số nào chứa giá trị cực đại, trừ khi đặc tả yêu cầu một quy tắc phá hòa cụ thể.

Ta đếm số phép so sánh giữa hai khóa. Một phép so sánh cho biết quan hệ thứ tự giữa hai phần tử, chẳng hạn \(a_i<a_j\), \(a_i=a_j\) hoặc \(a_i>a_j\). Mô hình không cho phép thuật toán đọc biểu diễn số và dùng phép toán số học khác để suy ra thứ tự mà không tính chi phí; thông tin thứ tự chỉ đến từ phép so sánh.

Với \(n=1\), phần tử duy nhất đương nhiên là lớn nhất và cần 0 phép so sánh. Các công thức dưới đây cũng cho \(n-1=0\).

## 2. Mô hình so sánh và ý nghĩa của cận dưới

Một **cận dưới** cho biết mọi thuật toán giải đúng bài toán trong mô hình đã nêu đều phải trả ít nhất một lượng công việc nào đó trên một trường hợp hoặc một lớp đầu vào.

Ở đây, cận dưới được phát biểu cho trường hợp xấu nhất:

\[
C_{\mathrm{worst}}(n)
=
\min_{\text{thuật toán đúng }A}
\max_{\text{đầu vào kích thước }n}
C_A(\text{đầu vào}).
\]

Nghĩa là mỗi thuật toán đúng có một đầu vào khiến nó dùng ít nhất số phép so sánh đã nêu; ta lấy giá trị nhỏ nhất có thể đạt được trong số các thuật toán.

Cận dưới phụ thuộc mô hình. Kết quả \(n-1\) áp dụng cho việc tìm cực đại của dãy chưa sắp xếp bằng phép so sánh. Nếu đầu vào đã được sắp xếp, có thông tin phụ về vị trí cực đại, hoặc mô hình cho phép truy cập trực tiếp một biểu diễn đặc biệt, bài toán có thể khác.

## 3. Ý tưởng chứng minh: mỗi phần tử không cực đại phải thua ít nhất một lần

Giả sử các khóa phân biệt. Trong một phép so sánh giữa hai phần tử \(x\) và \(y\), phần tử nhỏ hơn chắc chắn không thể là cực đại của toàn bộ dãy. Ta có thể loại phần tử thua khỏi tập ứng viên có khả năng là lớn nhất.

Ngược lại, phần tử thắng vẫn có thể là cực đại. Một phần tử chỉ được chứng minh là không cực đại khi nó thua một phép so sánh với phần tử lớn hơn.

Vì có đúng một phần tử lớn nhất, \(n-1\) phần tử còn lại đều phải được chứng minh là không thể là cực đại. Mỗi phép so sánh giữa hai phần tử phân biệt có thể loại nhiều nhất một ứng viên khỏi khả năng trở thành cực đại.

Do đó, cần ít nhất \(n-1\) phép so sánh:

\[
\boxed{C_{\mathrm{worst}}(n)\ge n-1.}
\]

Phần tiếp theo làm rõ vì sao không thể kết thúc sớm khi vẫn còn hai ứng viên chưa từng thua.

## 4. Chứng minh bằng ứng viên chưa từng thua

Gọi một phần tử là **ứng viên chưa từng thua** nếu nó chưa thua bất kỳ phép so sánh nào đã thực hiện.

Ban đầu, cả \(n\) phần tử đều là ứng viên chưa từng thua. Mỗi phép so sánh giữa hai phần tử chưa từng thua sẽ làm một trong hai phần tử thua và bị loại khỏi tập ứng viên. Một phép so sánh với phần tử đã thua trước đó không thể loại thêm một ứng viên chưa từng thua mới.

Vì vậy, sau \(c\) phép so sánh, số ứng viên chưa từng thua giảm nhiều nhất \(c\) đơn vị:

\[
|\mathcal{U}_c|\ge n-c,
\]

trong đó \(\mathcal{U}_c\) là tập ứng viên chưa từng thua sau \(c\) phép so sánh.

Nếu \(c<n-1\), ta có:

\[
|\mathcal{U}_c|\ge n-c\ge2.
\]

Khi còn ít nhất hai ứng viên chưa từng thua, thuật toán chưa thể biết chắc phần tử nào lớn nhất. Với mọi kết quả so sánh đã quan sát, có thể chọn một thứ tự toàn phần phù hợp trong đó một ứng viên chưa từng thua là lớn nhất; cũng có thể chọn thứ tự phù hợp trong đó ứng viên kia lớn hơn. Không có kết quả so sánh nào đã loại trừ một trong hai khả năng.

Vì thuật toán phải trả lời đúng trên mọi đầu vào phù hợp với các kết quả quan sát, nó không thể dừng khi còn hai ứng viên. Nó phải tiếp tục cho đến khi chỉ còn một ứng viên chưa từng thua.

Để giảm từ \(n\) ứng viên xuống 1, cần ít nhất \(n-1\) lần loại một ứng viên:

\[
\boxed{c\ge n-1.}
\]

Đây là chứng minh cận dưới trong mô hình so sánh.

## 5. Cách nhìn đối kháng (adversary argument)

Có thể diễn đạt cùng chứng minh bằng một đối thủ tưởng tượng trả lời các phép so sánh của thuật toán.

Ban đầu, đối thủ xem mọi phần tử đều có khả năng là lớn nhất. Mỗi khi thuật toán so sánh hai ứng viên chưa từng thua, đối thủ cho một phần tử thắng và phần tử còn lại thua. Đối thủ luôn giữ phần tử thắng làm ứng viên; phần tử thua bị loại.

Sau \(c\) phép so sánh, đối thủ có thể bảo đảm còn ít nhất \(n-c\) ứng viên chưa từng thua. Nếu \(c<n-1\), còn ít nhất hai ứng viên. Đối thủ có thể hoàn thiện các quan hệ đã trả lời thành một thứ tự đầu vào mà một trong hai ứng viên là lớn nhất. Do đó thuật toán không thể xác định duy nhất đáp án.

Lập luận đối kháng không yêu cầu thuật toán phải thực hiện một chuỗi so sánh cố định. Nó cho thấy bất kể thuật toán chọn cặp nào để so sánh, mỗi phép so sánh chỉ có thể loại nhiều nhất một ứng viên mới.

## 6. Ví dụ với năm phần tử

Xét năm phần tử \(a,b,c,d,e\), tất cả có giá trị phân biệt. Ban đầu có năm ứng viên chưa từng thua.

Một chuỗi so sánh có thể là:

| Bước | Phép so sánh | Phần tử bị loại | Ứng viên còn lại |
|---:|---|---|---|
| 1 | \(a\) với \(b\) | \(a\) | \(b,c,d,e\) |
| 2 | \(c\) với \(d\) | \(c\) | \(b,d,e\) |
| 3 | \(b\) với \(d\) | \(b\) | \(d,e\) |
| 4 | \(d\) với \(e\) | \(e\) | \(d\) |

Sau bốn phép so sánh, chỉ còn \(d\) chưa từng thua. Phần tử này là cực đại trong mọi thứ tự phù hợp với kết quả các phép so sánh trên.

Với \(n=5\), cận dưới là:

\[
n-1=4.
\]

Ví dụ đạt đúng bốn phép so sánh, phù hợp với cận dưới. Nếu thuật toán dừng sau ba phép so sánh, vẫn còn ít nhất hai ứng viên chưa từng thua và chưa thể xác định chắc chắn cực đại.

## 7. Thuật toán quét tuyến tính đạt cận

Cận dưới chỉ nói không thuật toán nào có thể dùng ít hơn \(n-1\) phép so sánh trong trường hợp xấu nhất. Để chứng minh cận chặt, cần đưa ra một thuật toán đúng dùng không quá \(n-1\) phép so sánh.

Thuật toán quét từ trái sang phải:

1. Xem phần tử đầu tiên là cực đại tạm thời.
2. Với mỗi phần tử tiếp theo, so sánh nó với cực đại tạm thời.
3. Nếu phần tử mới lớn hơn, cập nhật cực đại tạm thời.
4. Sau khi duyệt hết dãy, trả về cực đại tạm thời.

Mã Python:

~~~python
def find_maximum(values):
    if not values:
        raise ValueError("Dãy phải có ít nhất một phần tử")

    best_index = 0
    comparisons = 0

    for i in range(1, len(values)):
        comparisons += 1
        if values[i] > values[best_index]:
            best_index = i

    return values[best_index], best_index, comparisons
~~~

Vòng lặp bắt đầu ở chỉ số 1 và kết thúc ở \(n-1\), nên thực hiện đúng \(n-1\) lần so sánh khi \(n\ge2\). Với \(n=1\), vòng lặp không chạy và số phép so sánh bằng 0.

## 8. Chứng minh tính đúng của thuật toán quét

Dùng bất biến vòng lặp:

**Sau khi xử lý đến vị trí \(i\), chỉ số best_index trỏ đến một phần tử lớn nhất trong đoạn đã xử lý \(A[0..i]\).**

- **Khởi tạo:** trước vòng lặp, chỉ có \(A[0]\) được xử lý. Nó hiển nhiên là phần tử lớn nhất của đoạn chỉ gồm một phần tử.
- **Duy trì:** giả sử bất biến đúng sau vị trí \(i-1\). Khi xét \(A[i]\), thuật toán so sánh nó với phần tử lớn nhất hiện tại. Nếu \(A[i]\) lớn hơn, cập nhật best_index sang \(i\); nếu không, phần tử lớn nhất cũ vẫn lớn nhất. Bất biến tiếp tục đúng cho đoạn \(A[0..i]\).
- **Kết thúc:** khi vòng lặp xử lý hết \(A[0..n-1]\), bất biến cho biết best_index trỏ đến phần tử lớn nhất toàn dãy.

Thuật toán đúng và thực hiện đúng \(n-1\) phép so sánh.

## 9. Kết hợp cận dưới và thuật toán đạt cận

Ta đã có hai kết quả:

- Mọi thuật toán đúng trong mô hình so sánh cần ít nhất \(n-1\) phép so sánh ở trường hợp xấu nhất.
- Thuật toán quét tuyến tính tìm được cực đại với đúng \(n-1\) phép so sánh.

Vì cận dưới và cận trên trùng nhau:

\[
n-1
\le
C_{\mathrm{optimal}}(n)
\le
n-1.
\]

Suy ra:

\[
\boxed{
C_{\mathrm{optimal}}(n)=n-1.
}
\]

Đây là số phép so sánh tối ưu chính xác, mạnh hơn chỉ phát biểu bậc tiệm cận:

\[
C_{\mathrm{optimal}}(n)=\Theta(n).
\]

Kết quả cũng cho biết thuật toán quét không chỉ tối ưu về bậc tăng trưởng mà còn đạt số phép so sánh nhỏ nhất có thể cho mọi \(n\).

## 10. Cây đấu loại (tournament) cũng dùng \(n-1\) phép so sánh

Một cách khác để tìm cực đại là tổ chức các phần tử thành một giải đấu:

1. Ghép các phần tử thành từng cặp.
2. So sánh mỗi cặp và giữ người thắng ở vòng tiếp theo.
3. Lặp lại cho đến khi chỉ còn một phần tử thắng cuối cùng.

Mỗi phép so sánh loại đúng một ứng viên. Bắt đầu với \(n\) ứng viên và kết thúc với một ứng viên, vì vậy cần đúng \(n-1\) phép so sánh nếu mọi trận đấu đều so sánh hai ứng viên còn sống.

Với \(n\) không phải lũy thừa của 2, một số phần tử có thể được miễn đấu ở một vòng. Chúng được chuyển sang vòng tiếp theo mà không cần thêm phép so sánh. Tổng số trận đấu vẫn là \(n-1\).

Tournament đạt cùng số phép so sánh tối ưu như quét tuyến tính. Điểm khác biệt nằm ở cấu trúc và khả năng tổ chức so sánh theo nhiều vòng song song.

## 11. Tổng số phép so sánh khác với thời gian song song

Cận dưới \(n-1\) ở trên là cận dưới cho **tổng số phép so sánh** (comparison work). Nó không có nghĩa thuật toán phải thực hiện tuần tự \(n-1\) phép so sánh.

Trong một mô hình song song, các cặp phần tử rời nhau có thể được so sánh cùng một vòng. Tournament cân bằng có:

- Tổng số phép so sánh: \(n-1\).
- Số vòng so sánh: \(O(\log n)\).
- Số bộ xử lý đồng thời cần thiết ở vòng đầu: tối đa khoảng \(n/2\), giảm dần qua các vòng.

Ví dụ với \(n=8\):

| Vòng | Số phép so sánh trong vòng | Số ứng viên còn lại |
|---:|---:|---:|
| 1 | 4 | 4 |
| 2 | 2 | 2 |
| 3 | 1 | 1 |
| **Tổng** | **7** | **1** |

Tổng số phép so sánh là \(4+2+1=7=n-1\), nhưng thời gian song song chỉ có ba vòng.

Trong tournament phân tầng, mỗi ứng viên chỉ tham gia tối đa một trận ở mỗi vòng. Mỗi vòng ghép các nhóm có kích thước tối đa tăng gấp đôi; sau \(r\) vòng, một người thắng có thể đại diện cho tối đa \(2^r\) phần tử ban đầu. Vì vậy, tournament cân bằng cần \(\lceil\log_2 n\rceil\) vòng để gom tất cả phần tử vào một nhóm.

Đây là độ sâu của cách tổ chức tournament theo cặp. Không nên xem nó là cận dưới thời gian song song cho mọi mô hình có thể: nếu mô hình cho phép một giá trị được phát tới nhiều phép so sánh đồng thời, độ sâu còn phụ thuộc giới hạn bộ xử lý, khả năng phát dữ liệu và quy tắc sử dụng kết quả. Cận dưới \(n-1\) cho tổng work vẫn giữ nguyên trong mô hình so sánh chính xác.

Cần luôn ghi rõ đang phân tích **work** (tổng công việc) hay **span/depth** (độ sâu phụ thuộc tuần tự). Hai đại lượng có thể có bậc khác nhau.

## 12. Tại sao cận dưới tìm cực đại nhỏ hơn cận dưới sắp xếp?

Tìm cực đại chỉ cần xác định một phần tử không nhỏ hơn tất cả phần tử còn lại. Mỗi phép so sánh có thể loại một ứng viên khỏi vị trí cực đại. Vì vậy, \(n-1\) phép so sánh là đủ và cũng là cần thiết.

Sắp xếp toàn bộ dãy phải xác định thứ tự tương đối của mọi cặp phần tử, dẫn đến số thứ tự có thể có là \(n!\). Trong mô hình cây quyết định so sánh, điều đó tạo cận dưới \(\Omega(n\log n)\) cho sắp xếp bằng so sánh.

Không thể áp dụng trực tiếp cận dưới sắp xếp cho bài toán tìm cực đại. Bài toán tìm cực đại yêu cầu ít thông tin hơn nhiều: chỉ cần biết phần tử thắng cuối cùng, không cần biết thứ tự của các phần tử còn lại.

## 13. Trường hợp có giá trị trùng nhau

Nếu dãy có phần tử trùng nhau, có thể tồn tại nhiều vị trí cùng chứa giá trị cực đại. Thuật toán quét với điều kiện so sánh nghiêm ngặt sẽ trả về vị trí xuất hiện đầu tiên trong số các phần tử cực đại; nếu dùng so sánh không nghiêm ngặt, nó trả về vị trí xuất hiện cuối cùng.

Cận dưới \(n-1\) cho trường hợp xấu nhất vẫn đúng vì đầu vào có thể gồm \(n\) giá trị phân biệt. Một thuật toán phải đúng cho mọi đầu vào trong miền cho phép, bao gồm trường hợp tất cả giá trị phân biệt.

Nếu bài toán được giới hạn đặc biệt, chẳng hạn mọi phần tử đều bằng nhau hoặc miền đầu vào tiết lộ sẵn cực đại, số phép so sánh có thể khác. Đó là một bài toán với giả định đầu vào mạnh hơn, không phủ định cận dưới trong mô hình tổng quát.

Nếu yêu cầu tìm **tất cả vị trí** chứa cực đại, thuật toán phải xác định mọi phần tử bằng giá trị cực đại. Sau khi tìm giá trị lớn nhất, có thể cần một lượt quét nữa để thu thập các vị trí bằng nó. Cần phân biệt yêu cầu trả về một vị trí cực đại với yêu cầu trả về toàn bộ các vị trí cực đại.

## 14. Cận dưới cho thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên không sai (Las Vegas), mỗi lần chạy phải trả về cực đại đúng. Trên đầu vào có các khóa phân biệt, lập luận ứng viên chưa từng thua vẫn áp dụng cho từng kết quả ngẫu nhiên: trước khi chỉ còn một ứng viên, thuật toán chưa có đủ thông tin để xác định cực đại.

Do đó, trong mô hình so sánh chính xác, mỗi lần chạy của thuật toán Las Vegas cũng cần ít nhất \(n-1\) phép so sánh ở trường hợp đầu vào phân biệt. Ngẫu nhiên hóa không thể giảm cận dưới này.

Thuật toán Monte Carlo có thể cho phép xác suất sai khác 0. Khi đó, điều kiện “phải luôn xác định đúng” không còn đúng cho mọi đường chạy, nên chứng minh cận dưới chính xác như trên không tự động áp dụng. Muốn chặn số phép so sánh cho thuật toán có lỗi xác suất, cần nêu rõ xác suất lỗi cho phép, phân phối đầu vào và mô hình truy vấn.

## 15. Giả định nào có thể làm thay đổi cận?

Kết quả \(n-1\) dựa trên các giả định:

- Dãy có \(n\) phần tử chưa sắp xếp.
- Các giá trị thuộc một tập có thứ tự toàn phần.
- Thuật toán chỉ nhận thông tin thứ tự qua phép so sánh hai phần tử.
- Thuật toán phải trả về một phần tử cực đại chính xác.
- Cận được xét trong trường hợp xấu nhất.

Nếu thay đổi giả định, cần đánh giá lại:

| Giả định thay đổi | Tác động có thể có |
|---|---|
| Đầu vào đã được sắp xếp tăng dần | Phần tử cuối có thể là cực đại mà không cần so sánh |
| Có metadata chỉ rõ phần tử cực đại | Có thể trả lời trực tiếp nếu metadata đáng tin cậy |
| Miền giá trị nhỏ và cho phép đếm/tính trực tiếp | Mô hình không còn chỉ dựa trên so sánh |
| Chỉ cần kết quả với xác suất đúng nhỏ hơn 1 | Cần một chứng minh xác suất riêng |
| Có nhiều bộ xử lý | Tổng work vẫn cần ít nhất \(n-1\), nhưng span có thể \(O(\log n)\) |
| Chỉ cần tìm cực đại trong một tập con đã biết | Kích thước bài toán giảm theo số ứng viên |

Cận dưới luôn phải đi kèm mô hình và đặc tả. Không có một con số cận dưới tách rời khỏi các giả định của bài toán.

## 16. Quy trình xây dựng chứng minh cận dưới

Với bài toán tìm cực đại bằng phép so sánh, có thể xây dựng lời giải theo trình tự:

1. **Nêu mô hình:** \(n\) phần tử chưa sắp xếp, chỉ dùng so sánh cặp.
2. **Xác định thông tin cần biết:** phải loại trừ \(n-1\) phần tử khỏi khả năng là cực đại.
3. **Đếm tác động của một phép so sánh:** một phép so sánh loại nhiều nhất một ứng viên mới.
4. **Suy ra cận dưới:** cần ít nhất \(n-1\) phép so sánh.
5. **Đưa thuật toán đạt cận:** quét tuyến tính hoặc tournament dùng \(n-1\) phép so sánh.
6. **Kết luận cận chặt:** số phép so sánh tối ưu bằng \(n-1\), do đó \(\Theta(n)\).
7. **Nêu phạm vi:** phân biệt work tuần tự với span song song, và nói rõ giả định về khóa, đầu vào, độ chính xác.

Một chứng minh cận dưới tốt cần giải thích vì sao mọi thuật toán đều phải trả chi phí đó, không chỉ đếm số phép toán của một thuật toán cụ thể.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Tìm cực đại cần \(\Theta(n\log n)\) vì phải sắp xếp. | Chỉ cần \(n-1\) phép so sánh; không cần sắp xếp phần còn lại. |
| Mỗi phép so sánh loại hai phần tử khỏi khả năng cực đại. | Với hai giá trị phân biệt, chỉ phần tử thua bị loại; phần tử thắng vẫn có thể là cực đại. |
| Có thể dừng khi đã thấy một phần tử thắng nhiều lần. | Vẫn phải loại tất cả ứng viên khác; số lần thắng không tự chứng minh phần tử đó lớn hơn mọi phần tử chưa so sánh. |
| Cận dưới \(n-1\) là thời gian song song tối thiểu. | Đây là cận cho tổng số phép so sánh; tournament có thể thực hiện trong \(O(\log n)\) vòng song song. |
| Tìm cực đại và sắp xếp có cùng cận dưới. | Sắp xếp cần xác định toàn bộ thứ tự; tìm cực đại chỉ cần xác định một ứng viên thắng cuối cùng. |
| Một thuật toán nhanh hơn trên vài đầu vào phủ định cận dưới. | Cận dưới trường hợp xấu nhất xét mọi đầu vào hợp lệ và mọi thuật toán đúng trong mô hình. |
| Cận dưới áp dụng bất kể mô hình tính toán. | Cận \(n-1\) dựa trên mô hình so sánh; thông tin phụ hoặc phép toán khác có thể thay đổi bài toán. |
| Thuật toán ngẫu nhiên luôn giảm số phép so sánh. | Với thuật toán ngẫu nhiên không sai, mỗi lần chạy vẫn phải loại đủ ứng viên trong trường hợp đầu vào phân biệt. |

Trong mô hình so sánh, mỗi phép so sánh giữa hai phần tử phân biệt chỉ chứng minh được phần tử thua không thể là cực đại. Vì phải loại \(n-1\) ứng viên, mọi thuật toán đúng cần ít nhất \(n-1\) phép so sánh. Quét tuyến tính và tournament đều đạt đúng con số đó, nên cận tối ưu chính xác là \(n-1=\Theta(n)\). Khi trình bày kết quả, hãy phân biệt tổng số phép so sánh với số vòng song song và nêu rõ giả định của mô hình.
