# Đếm thông tin và giới hạn của một phép truy vấn

Một thuật toán đôi khi không nhìn thấy toàn bộ dữ liệu cùng lúc. Nó phải đặt câu hỏi, đọc một ô nhớ, so sánh hai khóa hoặc gửi truy vấn đến một bộ phận cung cấp thông tin. Mỗi truy vấn chỉ có thể trả về một số hữu hạn kết quả trong mô hình đã cho. Vì vậy, số lần truy vấn cần thiết bị giới hạn bởi lượng thông tin mà các câu trả lời có thể cung cấp.

Phương pháp đếm thông tin biến trực giác này thành cận dưới toán học. Ta đếm số trường hợp mà thuật toán phải phân biệt, mô hình hóa các truy vấn thành một cây quyết định, rồi so sánh số lá cần có với số lá tối đa mà một cây có độ sâu cho trước có thể tạo ra.

Cận dưới thu được phụ thuộc vào mô hình truy vấn. Một câu hỏi có hai câu trả lời có thể phân biệt tối đa hai nhánh; một phép so sánh ba chiều có thể có ba kết quả; một truy vấn trả về một giá trị lớn có thể tiết lộ nhiều thông tin hơn. Đếm thông tin cũng chỉ cho biết một lượng truy vấn tối thiểu. Nó không tự động chứng minh một thuật toán đạt được cận đó, và đôi khi cần thêm lập luận đối thủ hoặc chứng chỉ để có cận mạnh hơn.

Bài học này trình bày cách đếm các trường hợp cần phân biệt, chứng minh cận dưới theo số nhánh của truy vấn, liên hệ với entropy và số truy vấn kỳ vọng, rồi áp dụng vào tìm kiếm, sắp xếp và tìm phần tử lớn nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các trường hợp đầu vào mà thuật toán phải phân biệt.
- Mô hình hóa một thuật toán truy vấn bằng cây quyết định.
- Giải thích vì sao một truy vấn có tối đa \(b\) kết quả chỉ tạo được tối đa \(b\) nhánh.
- Suy ra cận dưới \(\lceil\log_b N\rceil\) khi cần phân biệt \(N\) trường hợp.
- Phân biệt số kết quả có thể có với lượng thông tin thực tế của một câu trả lời.
- Áp dụng cận đếm thông tin cho tìm kiếm và sắp xếp bằng phép so sánh.
- Nhận biết khi cận thông tin còn yếu và cần lập luận đối thủ hoặc chứng chỉ.
- Dùng entropy để lập cận dưới cho số truy vấn kỳ vọng.
- Nêu rõ giả định và giới hạn của mô hình truy vấn.
- Phân biệt số truy vấn với tổng thời gian và bộ nhớ của thuật toán.

## 2. Bài toán truy vấn và lượng thông tin

### 2.1. Trạng thái chưa biết

Giả sử có một trạng thái chưa biết \(x\) thuộc tập hữu hạn:

\[
\mathcal X=\{x_1,x_2,\ldots,x_N\}.
\]

Thuật toán cần xác định trạng thái đó hoặc tìm một kết quả đủ để giải bài toán.

Ví dụ:

- Một khóa bí mật nằm ở một trong \(N\) vị trí.
- Một phần tử trong mảng có thứ hạng cần tìm.
- Thứ tự đúng của \(n\) khóa phân biệt là một trong \(n!\) hoán vị.
- Một đối tượng có thuộc tính đúng hoặc sai.
- Một đỉnh là đỉnh đặc biệt trong một đồ thị.

Nếu mọi trạng thái trong \(\mathcal X\) có thể dẫn đến câu trả lời cuối khác nhau, thuật toán phải phân biệt đủ \(N\) khả năng.

Nếu nhiều trạng thái cho cùng một đầu ra hợp lệ, ta chỉ cần phân biệt các lớp tương đương theo đầu ra. Khi đó số trường hợp cần phân biệt có thể nhỏ hơn \(N\).

### 2.2. Truy vấn là một phép đo thông tin

Một truy vấn \(q\) là một câu hỏi được đặt cho dữ liệu hoặc một bộ cung cấp thông tin. Câu trả lời có thể nằm trong tập:

\[
R(q)=\{r_1,r_2,\ldots,r_b\}.
\]

Nếu truy vấn có tối đa \(b\) câu trả lời có thể xảy ra, kết quả của nó chọn tối đa một trong \(b\) nhánh.

Ví dụ:

| Truy vấn | Các câu trả lời có thể |
|---|---|
| “Điều kiện \(P\) có đúng không?” | Đúng, sai |
| So sánh hai khóa phân biệt | Nhỏ hơn, lớn hơn |
| So sánh hai khóa có thể bằng nhau | Nhỏ hơn, bằng, lớn hơn |
| Đọc một ô chứa bit | 0, 1 |
| Đọc một ô chứa số nguyên trong miền \(0\) đến \(M-1\) | Tối đa \(M\) giá trị |
| Hỏi một đối tượng có thuộc một nhóm được chỉ định không | Có, không |

Một truy vấn có \(b\) kết quả phân biệt có thể truyền tối đa:

\[
\log_2 b
\]

bit thông tin trong trường hợp các kết quả được xem như những lựa chọn đồng khả năng. Đây là giới hạn về số khả năng được phân biệt, không phải lời khẳng định rằng mọi truy vấn thực tế đều cung cấp đúng \(\log_2 b\) bit.

### 2.3. Câu trả lời có thể không cân bằng

Giả sử trạng thái chưa biết được chọn đều trong 100 khả năng. Một truy vấn chia tập khả năng thành hai nhóm có kích thước 50 và 50 có thể cung cấp gần một bit thông tin.

Một truy vấn khác chỉ tách một trường hợp ra khỏi 99 trường hợp còn lại có hai kết quả, nhưng thường cung cấp ít thông tin hơn khi câu trả lời được xem theo phân phối đều.

Vì vậy cần phân biệt:

- **Số nhánh tối đa:** số câu trả lời khác nhau mà truy vấn có thể trả về.
- **Thông tin thực tế:** mức độ câu trả lời làm giảm sự bất định dưới phân phối hiện tại.

Cận đếm nhánh dùng số kết quả tối đa để lập cận dưới cho trường hợp xấu nhất. Phân tích entropy dùng xác suất của các kết quả để lập cận kỳ vọng.

## 3. Cây quyết định của thuật toán truy vấn

Một thuật toán có thể chọn truy vấn tiếp theo dựa trên các câu trả lời trước đó. Cây quyết định mô tả chính xác quá trình này.

### 3.1. Nút, nhánh và lá

- Mỗi nút trong biểu diễn một truy vấn.
- Mỗi nhánh tương ứng với một câu trả lời có thể.
- Mỗi lá biểu diễn lúc thuật toán dừng và đưa ra kết quả.

Ví dụ, thuật toán đoán một số bí mật từ 1 đến 8 bằng câu hỏi đúng/sai có thể hỏi:

1. Số bí mật có nhỏ hơn hoặc bằng 4 không?
2. Tùy câu trả lời, hỏi tiếp trong đoạn 1–4 hoặc 5–8.
3. Tiếp tục chia đôi cho đến khi chỉ còn một khả năng.

Một cây nhị phân có thể minh họa:

    Bắt đầu: {1,2,3,4,5,6,7,8}
                    |
             x <= 4 ?
              /      \
            Có        Không
           /            \
        x <= 2 ?       x <= 6 ?
         /   \          /   \
        Có   Không     Có   Không
        ...    ...     ...    ...

Mỗi đường từ gốc đến lá là một chuỗi câu trả lời. Nếu thuật toán phải xác định chính xác trạng thái, mỗi trạng thái cần dẫn đến một lá có đầu ra đúng cho trạng thái đó.

### 3.2. Vì sao hai trạng thái không thể cùng một lá?

Giả sử hai trạng thái \(x_i\) và \(x_j\) dẫn đến cùng một chuỗi câu trả lời. Thuật toán đã quan sát cùng một lịch sử, nên nó thực hiện cùng các quyết định tiếp theo và cuối cùng đưa ra cùng đầu ra.

Nếu hai trạng thái yêu cầu hai đầu ra khác nhau, đầu ra chung đó không thể đúng cho cả hai. Vì vậy, một thuật toán đúng phải tạo ra các đường trả lời khác nhau cho các trạng thái cần phân biệt.

Điều này dẫn đến nguyên tắc:

> Số lá cần có trong cây quyết định ít nhất bằng số trường hợp đầu vào cần phân biệt.

Nếu bài toán chỉ yêu cầu một thuộc tính chung thay vì xác định toàn bộ trạng thái, mỗi lá có thể đại diện cho nhiều trạng thái cùng có một đầu ra hợp lệ.

### 3.3. Truy vấn thích nghi vẫn bị giới hạn bởi cây

Việc chọn truy vấn sau khi thấy câu trả lời trước làm thuật toán thích nghi. Tuy nhiên, sự thích nghi không loại bỏ cận đếm nhánh.

Mọi lựa chọn truy vấn theo lịch sử đều có thể được biểu diễn bằng một cây quyết định. Cận dưới xét toàn bộ cây, nên đã bao gồm khả năng đặt câu hỏi khác nhau trên các nhánh khác nhau.

## 4. Cận dưới theo số nhánh

Giả sử:

- Có \(N\) trường hợp cần phân biệt.
- Mỗi truy vấn có tối đa \(b\) câu trả lời.
- Thuật toán luôn xác định đúng trường hợp.
- Mỗi truy vấn được tính là một đơn vị.

Nếu cây quyết định có độ sâu tối đa \(q\), số lá tối đa là:

\[
b^q.
\]

Để có ít nhất \(N\) lá:

\[
b^q\ge N.
\]

Lấy logarit cơ số \(b\):

\[
q\ge\log_b N.
\]

Vì số truy vấn là số nguyên:

\[
\boxed{
q\ge\left\lceil\log_b N\right\rceil.
}
\]

Đây là cận dưới đếm thông tin cơ bản.

### 4.1. Trường hợp truy vấn đúng/sai

Nếu mỗi truy vấn chỉ có hai câu trả lời, \(b=2\). Do đó:

\[
\boxed{
q\ge\lceil\log_2 N\rceil.
}
\]

Ví dụ, muốn xác định một số trong 1.024 khả năng bằng các câu hỏi đúng/sai, cần ít nhất:

\[
\log_2 1024=10
\]

truy vấn trong trường hợp xấu nhất.

Một chiến lược chia đôi cân bằng có thể đạt đúng 10 câu hỏi cho 1.024 khả năng, vì:

\[
1024=2^{10}.
\]

### 4.2. Trường hợp truy vấn có ba kết quả

Nếu mỗi truy vấn có tối đa ba câu trả lời, cận dưới là:

\[
q\ge\lceil\log_3 N\rceil.
\]

Với \(N=81\):

\[
81=3^4,
\]

nên cần ít nhất 4 truy vấn trong trường hợp xấu nhất.

Nếu một phép so sánh trả về nhỏ hơn, bằng hoặc lớn hơn, ta có tối đa ba nhánh. Nếu các khóa được giả định phân biệt, nhánh bằng có thể không xuất hiện, và số nhánh hiệu dụng giảm còn hai.

### 4.3. Số nhánh thay đổi theo độ sâu

Nếu ở độ sâu thứ \(i\), mọi nút có tối đa \(b_i\) nhánh, số lá tối đa sau \(q\) mức không vượt:

\[
\prod_{i=1}^{q}b_i.
\]

Vì vậy, nếu cần phân biệt \(N\) trường hợp:

\[
\prod_{i=1}^{q}b_i\ge N.
\]

Lấy logarit:

\[
\sum_{i=1}^{q}\log_2 b_i\ge\log_2 N.
\]

Công thức này hữu ích khi các truy vấn có số kết quả khác nhau ở các giai đoạn khác nhau.

### 4.4. Cây không nhất thiết đầy đủ

Một thuật toán có thể dừng sớm trên một số nhánh. Cây quyết định khi đó không đầy ở mọi mức.

Cận \(b^q\) vẫn đúng vì đó là số lá tối đa của bất kỳ cây có độ sâu không vượt \(q\) và số nhánh tối đa \(b\). Cây thưa chỉ có thể có ít lá hơn.

## 5. Ví dụ 1: Đoán một số bằng truy vấn đúng/sai

Một số bí mật \(x\) nằm trong tập:

\[
\{1,2,\ldots,N\}.
\]

Ta được phép hỏi câu hỏi dạng:

\[
\text{“Có phải }x\le k\text{ không?”}
\]

Mỗi câu trả lời là đúng hoặc sai.

### 5.1. Cận dưới

Có \(N\) khả năng cần phân biệt. Mỗi câu hỏi có hai kết quả. Nếu cần tối đa \(q\) câu hỏi:

\[
2^q\ge N.
\]

Do đó:

\[
q\ge\lceil\log_2N\rceil.
\]

### 5.2. Thuật toán chia đôi

Chọn \(k\) gần giữa đoạn khả năng hiện tại.

- Nếu \(x\le k\), giữ nửa trái.
- Nếu \(x>k\), giữ nửa phải.

Mỗi câu hỏi giảm số khả năng còn lại xuống xấp xỉ một nửa. Sau tối đa:

\[
\lceil\log_2N\rceil
\]

câu hỏi, chỉ còn một giá trị.

Vì thuật toán đạt cận dưới, số truy vấn tối ưu trong trường hợp xấu nhất là:

\[
\boxed{\Theta(\log N).}
\]

### 5.3. Giới hạn của loại câu hỏi

Nếu chỉ được hỏi:

\[
\text{“Có phải }x=k\text{ không?”}
\]

thì mỗi câu trả lời “không” chỉ loại được một giá trị. Trong trường hợp xấu nhất, có thể cần \(N-1\) câu hỏi.

Cận thông tin \(\lceil\log_2N\rceil\) vẫn là cận dưới, nhưng không khẳng định rằng mọi tập truy vấn đều có thể đạt cận đó. Muốn đạt gần cận, ta cần loại câu hỏi có khả năng chia tập khả năng thành các nhóm cân bằng.

Đây là điểm quan trọng: số kết quả của một truy vấn giới hạn lượng thông tin tối đa, còn cấu trúc các câu hỏi được phép quyết định thuật toán có thể khai thác lượng thông tin đó hiệu quả đến đâu.

## 6. Ví dụ 2: Tìm kiếm trong mảng đã sắp xếp

Giả sử mảng có \(n\) khóa phân biệt và đã được sắp xếp tăng dần. Ta cần xác định vị trí của khóa cần tìm hoặc kết luận khóa không có trong mảng.

Có \(n+1\) kết quả cần phân biệt:

- Khóa ở vị trí 1.
- Khóa ở vị trí 2.
- ...
- Khóa ở vị trí \(n\).
- Khóa không xuất hiện.

Một phép so sánh giữa khóa cần tìm và một phần tử mảng có tối đa ba kết quả:

- Nhỏ hơn.
- Bằng.
- Lớn hơn.

Vì vậy, cây quyết định có độ sâu \(q\) phải thỏa:

\[
3^q\ge n+1.
\]

Suy ra:

\[
q\ge\lceil\log_3(n+1)\rceil.
\]

Cận này cho thấy cần ít nhất \(\Omega(\log n)\) phép so sánh. Tìm kiếm nhị phân dùng \(O(\log n)\) phép so sánh, nên có độ phức tạp tối ưu về bậc:

\[
\boxed{\Theta(\log n).}
\]

Cận \(\log_3(n+1)\) không khẳng định tìm kiếm nhị phân tối ưu về hằng số. Nó chỉ chứng minh bậc tiệm cận không thể thấp hơn \(\log n\).

### 6.1. Nếu khóa chắc chắn tồn tại

Nếu đề bài bảo đảm khóa cần tìm nằm trong mảng, chỉ có \(n\) kết quả cần phân biệt:

\[
3^q\ge n.
\]

Do đó:

\[
q\ge\lceil\log_3n\rceil.
\]

Sự thay đổi giữa \(n\) và \(n+1\) không làm thay đổi bậc tiệm cận, nhưng phản ánh đúng tập kết quả của bài toán.

### 6.2. Vì sao phải nêu giả định mảng đã sắp xếp?

Nếu mảng không được sắp xếp và thuật toán chỉ có thể đọc từng ô, một truy vấn đọc một ô có thể cho biết giá trị tại ô đó nhưng không suy ra các ô khác.

Để kết luận một khóa không xuất hiện, thuật toán có thể phải kiểm tra toàn bộ \(n\) ô trong trường hợp xấu nhất. Nếu còn một ô chưa đọc, đối thủ có thể đặt khóa cần tìm tại ô đó.

Do đó, cùng một mục tiêu tìm kiếm nhưng mô hình dữ liệu khác nhau có thể dẫn đến cận dưới khác nhau:

- Mảng đã sắp xếp, truy vấn so sánh: \(\Theta(\log n)\).
- Mảng không sắp xếp, truy vấn đọc ô: \(\Theta(n)\) trong trường hợp xấu nhất.

Cận dưới luôn gắn với thông tin mà mô hình cho phép thuật toán quan sát.

## 7. Ví dụ 3: Cận dưới cho sắp xếp bằng phép so sánh

Có \(n\) khóa phân biệt. Một thuật toán sắp xếp chỉ được phép tìm hiểu thứ tự giữa các khóa thông qua phép so sánh.

Có:

\[
n!
\]

hoán vị đầu vào có thể có. Vì các khóa phân biệt, mỗi hoán vị yêu cầu một thứ tự đầu ra khác nhau. Thuật toán phải phân biệt tất cả \(n!\) trường hợp.

Một phép so sánh có tối đa ba kết quả:

- Khóa thứ nhất nhỏ hơn khóa thứ hai.
- Hai khóa bằng nhau.
- Khóa thứ nhất lớn hơn khóa thứ hai.

Với khóa phân biệt, kết quả bằng không xảy ra, nên mỗi phép so sánh thực tế có tối đa hai nhánh. Dùng cận hai nhánh:

\[
2^q\ge n!.
\]

Suy ra:

\[
q\ge\log_2(n!).
\]

Dùng xấp xỉ Stirling:

\[
\log_2(n!)
=
n\log_2 n-\Theta(n).
\]

Do đó:

\[
\boxed{q=\Omega(n\log n).}
\]

Mergesort và heapsort có số phép so sánh \(O(n\log n)\), nên đạt cận dưới về bậc trong mô hình sắp xếp bằng so sánh.

### 7.1. Vì sao không dùng \(3^q\) cho khóa phân biệt?

Nếu khóa phân biệt, phép so sánh không thể trả về “bằng”. Cây quyết định chỉ cần tối đa hai nhánh ở mỗi nút.

Nếu khóa có thể trùng, kết quả bằng có thể xuất hiện. Tuy nhiên, bài toán sắp xếp khi có khóa trùng có thể có ít thứ tự phân biệt hơn \(n!\), tùy số lần lặp. Cận cần được tính theo số trường hợp đầu vào có đầu ra cần phân biệt.

### 7.2. Vì sao cận này chỉ áp dụng cho sắp xếp bằng so sánh?

Nếu khóa là số nguyên trong miền nhỏ hoặc có cấu trúc đặc biệt, thuật toán có thể khai thác giá trị trực tiếp thay vì chỉ hỏi quan hệ thứ tự giữa hai khóa.

Counting sort, radix sort và bucket sort sử dụng các giả định khác về miền khóa hoặc biểu diễn dữ liệu. Chúng không mâu thuẫn với cận \(\Omega(n\log n)\), vì cận đó dành cho mô hình chỉ dùng phép so sánh.

## 8. Ví dụ 4: Tìm phần tử lớn nhất và giới hạn của đếm thông tin

Cho \(n\) phần tử phân biệt. Ta cần xác định phần tử lớn nhất bằng phép so sánh.

Có \(n\) khả năng về danh tính phần tử lớn nhất. Mỗi phép so sánh có hai kết quả khi các phần tử phân biệt. Cận đếm thông tin chỉ cho:

\[
q\ge\lceil\log_2n\rceil.
\]

Nhưng cận này yếu. Trên thực tế, cần ít nhất \(n-1\) phép so sánh.

### 8.1. Lập luận đối thủ

Trong một phép so sánh giữa hai phần tử, phần tử thua chắc chắn không thể là lớn nhất. Phần tử thắng vẫn có thể là lớn nhất.

Ban đầu, cả \(n\) phần tử đều có thể là lớn nhất. Sau mỗi phép so sánh, nhiều nhất một ứng viên bị loại khỏi khả năng là lớn nhất.

Để chỉ còn một ứng viên, phải loại ít nhất \(n-1\) phần tử:

\[
\boxed{q\ge n-1.}
\]

Thuật toán quét tuyến tính so sánh phần tử hiện tại với phần tử lớn nhất tạm thời, dùng đúng \(n-1\) phép so sánh. Vì vậy cận là chặt.

### 8.2. Bài học

Đếm thông tin hỏi có bao nhiêu khả năng cần phân biệt. Lập luận đối thủ hỏi mỗi truy vấn có thể loại bỏ bao nhiêu ứng viên hoặc tạo ra bao nhiêu chứng cứ.

Cận thông tin có thể rất hữu ích nhưng không phải lúc nào cũng mạnh nhất. Khi một truy vấn chỉ loại bỏ một số ít khả năng hoặc khi kết quả cần có một chứng chỉ cụ thể, lập luận đối thủ có thể cho cận tốt hơn.

## 9. Entropy và số truy vấn kỳ vọng

Cận đếm nhánh thường xét số truy vấn tối đa trong trường hợp xấu nhất. Nếu đầu vào có phân phối xác suất, ta có thể lập cận cho số truy vấn kỳ vọng bằng entropy.

### 9.1. Entropy của trạng thái chưa biết

Giả sử trạng thái \(X\) có các khả năng \(x_1,\ldots,x_N\) với xác suất:

\[
P(X=x_i)=p_i.
\]

Entropy của \(X\), tính bằng bit, là:

\[
H(X)=-\sum_{i=1}^{N}p_i\log_2p_i.
\]

Nếu mọi trạng thái đồng khả năng:

\[
p_i=\frac1N,
\]

thì:

\[
H(X)=\log_2N.
\]

Nếu một trạng thái có xác suất rất cao, entropy có thể nhỏ hơn \(\log_2N\), vì sự bất định trung bình thấp hơn.

### 9.2. Cận dưới cho truy vấn nhị phân kỳ vọng

Giả sử mỗi truy vấn có hai câu trả lời và thuật toán phải xác định chính xác trạng thái.

Chuỗi câu trả lời kết thúc tại mỗi lá tạo thành một mã tiền tố: không có chuỗi câu trả lời của lá này là tiền tố của chuỗi ở lá khác, vì thuật toán đã dừng tại lá.

Theo bất đẳng thức mã hóa, độ dài trung bình của mã tiền tố không thể nhỏ hơn entropy của trạng thái:

\[
\boxed{E[Q]\ge H(X).}
\]

Nếu \(X\) đồng khả năng trong \(N\) trạng thái:

\[
E[Q]\ge\log_2N.
\]

Cận này áp dụng cho số truy vấn kỳ vọng dưới phân phối đã nêu, với yêu cầu xác định đúng và các giả định mã hóa phù hợp.

### 9.3. Truy vấn có tối đa \(b\) kết quả

Nếu mỗi truy vấn có tối đa \(b\) câu trả lời, mỗi câu trả lời mang tối đa \(\log_2b\) bit. Vì vậy:

\[
\boxed{
E[Q]\ge\frac{H(X)}{\log_2b}.
}
\]

Khi \(b=2\), ta trở lại:

\[
E[Q]\ge H(X).
\]

Cận này nói rằng tổng thông tin cần thu thập ít nhất bằng entropy của trạng thái, còn mỗi truy vấn chỉ có thể cung cấp một lượng thông tin hữu hạn.

### 9.4. Truy vấn không cân bằng có thể tốn nhiều hơn

Nếu một truy vấn chia các khả năng thành nhóm rất không cân bằng, câu trả lời thường gặp có thể không giảm nhiều sự bất định.

Ví dụ, với 8 trạng thái đồng khả năng:

- Truy vấn chia 4 và 4 có thể cung cấp 1 bit.
- Truy vấn chia 1 và 7 có entropy câu trả lời thấp hơn 1 bit.

Vì vậy, để giảm số truy vấn kỳ vọng, thuật toán thường muốn chọn câu hỏi cân bằng theo phân phối xác suất hiện tại.

## 10. Phân tích entropy bằng quy tắc dây chuyền

Gọi \(T\) là toàn bộ chuỗi câu trả lời mà thuật toán nhận được. Nếu thuật toán xác định chính xác \(X\), thì \(T\) phải chứa đủ thông tin để xác định \(X\). Với cây quyết định xác định và đầu ra chính xác:

\[
H(X\mid T)=0.
\]

Do đó:

\[
H(X)=I(X;T)=H(T).
\]

Có thể phân rã entropy của chuỗi câu trả lời theo quy tắc dây chuyền:

\[
H(T)
=
\sum_{t\ge1}
P(Q\ge t)\,
H(Y_t\mid Y_1,\ldots,Y_{t-1},Q\ge t),
\]

trong đó \(Y_t\) là câu trả lời thứ \(t\).

Mỗi truy vấn có tối đa \(b\) kết quả, nên entropy có điều kiện của câu trả lời không vượt:

\[
\log_2b.
\]

Suy ra:

\[
H(X)
\le
\log_2b\sum_{t\ge1}P(Q\ge t).
\]

Mà:

\[
E[Q]=\sum_{t\ge1}P(Q\ge t),
\]

nên:

\[
H(X)\le E[Q]\log_2b.
\]

Do đó:

\[
E[Q]\ge\frac{H(X)}{\log_2b}.
\]

Lập luận này cho thấy rõ vì sao cận entropy áp dụng cho truy vấn thích nghi: câu hỏi thứ \(t\) có thể phụ thuộc vào các câu trả lời trước, nhưng mỗi câu trả lời vẫn có entropy không vượt \(\log_2b\).

## 11. Cận xấu nhất và cận kỳ vọng

Hai dạng cận trả lời hai câu hỏi khác nhau.

| Dạng cận | Đại lượng | Giả định chính |
|---|---|---|
| Đếm lá | Số truy vấn tối đa | Có \(N\) trường hợp cần phân biệt, tối đa \(b\) nhánh mỗi truy vấn |
| Entropy | Số truy vấn kỳ vọng | Đầu vào có phân phối xác suất và thuật toán xác định đúng |
| Đối thủ | Số truy vấn cần để loại ứng viên hoặc tạo chứng chỉ | Đối thủ có thể duy trì các trường hợp chưa bị loại |
| Cận phân phối | Chi phí trung bình dưới phân phối cụ thể | Phân phối đầu vào được xác định rõ |

Với phân phối đồng đều, entropy là \(\log_2N\). Nhưng một thuật toán có thể có số truy vấn trung bình nhỏ hơn cận xấu nhất vì các trạng thái phổ biến được xử lý nhanh, trong khi các trạng thái hiếm cần nhiều truy vấn hơn.

### 11.1. Ví dụ phân phối lệch

Giả sử có 4 trạng thái:

\[
P(X=1)=\frac12,\quad
P(X=2)=P(X=3)=P(X=4)=\frac16.
\]

Entropy là:

\[
H(X)
=
-\frac12\log_2\frac12
-3\cdot\frac16\log_2\frac16.
\]

Suy ra:

\[
H(X)=\frac12+\frac12\log_2 6
\approx1.792\text{ bit}.
\]

Vì vậy, số truy vấn nhị phân kỳ vọng không thể thấp hơn khoảng 1,792. Cận này nhỏ hơn 2 bit, là entropy của 4 trạng thái đồng khả năng.

Trạng thái 1 có xác suất cao nên một cây quyết định tốt có thể đặt nó ở độ sâu nhỏ, còn các trạng thái ít gặp nằm sâu hơn.

## 12. Một truy vấn có thể tiết lộ bao nhiêu thông tin?

Câu hỏi “mỗi truy vấn có bao nhiêu bit?” cần trả lời theo mô hình.

### 12.1. Câu trả lời nhị phân

Một truy vấn đúng/sai có tối đa hai kết quả, nên lượng thông tin tối đa là 1 bit.

Ví dụ: một phép kiểm tra bit, một câu hỏi thành viên hoặc một phép so sánh chỉ có hai kết quả trong mô hình khóa phân biệt.

### 12.2. Câu trả lời nhiều giá trị

Nếu truy vấn trả về một trong \(b\) nhãn, lượng thông tin tối đa là:

\[
\log_2b
\]

bit.

Nếu các nhãn không có xác suất bằng nhau, entropy thực tế của câu trả lời có thể nhỏ hơn.

### 12.3. Truy vấn trả về một giá trị lớn

Một phép đọc ô nhớ có thể trả về số nguyên trong miền có \(M\) giá trị. Trong trường hợp lý tưởng, một câu trả lời có thể phân biệt tối đa \(M\) trường hợp và mang tối đa \(\log_2M\) bit.

Nếu ô nhớ chứa một số thực với độ chính xác hữu hạn \(w\) bit, số giá trị biểu diễn được là hữu hạn và lượng thông tin tối đa bị giới hạn bởi số bit đó.

Nếu mô hình cho phép một truy vấn trả về số thực có độ chính xác vô hạn hoặc một đối tượng chứa lượng dữ liệu tùy ý, số kết quả có thể là vô hạn. Khi đó cận \(\log_bN\) với \(b\) hữu hạn không còn áp dụng trực tiếp. Cần giới hạn độ dài câu trả lời, độ chính xác hoặc chi phí đọc.

### 12.4. Truy vấn có chi phí khác nhau

Nếu truy vấn \(q_i\) có chi phí \(c_i\), đếm số truy vấn có thể không phản ánh tổng tài nguyên.

Ví dụ:

- Một truy vấn mạng có thể mất hàng chục mili giây.
- Một phép đọc RAM có thể rất rẻ.
- Một truy vấn cơ sở dữ liệu có thể trả về nhiều bản ghi.
- Một phép so sánh có thể có chi phí khác nhau tùy kiểu dữ liệu.

Khi chi phí khác nhau, ta cần mô hình hóa tổng chi phí:

\[
C=\sum_{i=1}^{Q}c_i.
\]

Cận số truy vấn vẫn hữu ích, nhưng để lập cận thời gian cần liên hệ chi phí mỗi truy vấn với mô hình máy hoặc hệ thống.

## 13. Truy vấn thích nghi và giới hạn thông tin

Một thuật toán có thể chọn câu hỏi kế tiếp dựa trên câu trả lời trước. Điều đó giúp đặt câu hỏi phù hợp với phần khả năng còn lại.

Tuy nhiên:

- Một truy vấn không thể tạo ra nhiều hơn số nhánh mà mô hình cho phép.
- Một câu trả lời không cân bằng có thể chỉ loại được ít trường hợp.
- Hỏi lại cùng một câu hỏi không cung cấp thông tin mới nếu dữ liệu không thay đổi.
- Một truy vấn phụ thuộc vào lịch sử vẫn nằm trong cây quyết định.
- Việc chọn câu hỏi tốt có thể đạt cận dưới, nhưng không làm cận dưới biến mất.

### 13.1. Ví dụ: tìm kiếm nhị phân

Tìm kiếm nhị phân là chiến lược thích nghi. Mỗi câu trả lời quyết định nửa đoạn tiếp theo cần tìm.

Cây quyết định của nó có chiều cao \(O(\log n)\), khớp với cận dưới \(\Omega(\log n)\) trong mô hình tìm kiếm bằng so sánh trên mảng đã sắp xếp.

### 13.2. Ví dụ: hỏi từng giá trị

Nếu chỉ được hỏi “giá trị có bằng \(k\) không?”, sau mỗi câu trả lời sai ta chỉ loại được một ứng viên. Chiến lược thích nghi không thể biến loại truy vấn yếu này thành truy vấn chia đôi.

Vì thế, thiết kế giao diện truy vấn là một phần quan trọng của độ phức tạp truy vấn.

## 14. Cận dưới cho thuật toán ngẫu nhiên

Thuật toán ngẫu nhiên có thể chọn truy vấn dựa trên các đồng xu nội bộ. Cần nói rõ loại bảo đảm đang xét.

### 14.1. Thuật toán ngẫu nhiên không sai

Nếu thuật toán phải luôn đúng, ta có thể cố định chuỗi ngẫu nhiên của nó. Với mỗi chuỗi ngẫu nhiên cố định, thuật toán trở thành một cây quyết định xác định.

Nếu mọi đầu vào đều phải được giải đúng, mỗi cây như vậy phải có đủ lá để phân biệt các trường hợp cần thiết. Do đó, cận dưới xấu nhất theo số truy vấn vẫn ràng buộc các lần chạy có bảo đảm đúng.

Đối với cận kỳ vọng, có thể lấy kỳ vọng theo đầu vào và ngẫu nhiên, rồi dùng cận entropy nếu thuật toán có thể được xem là xác định đúng dưới từng chuỗi ngẫu nhiên hợp lệ.

### 14.2. Thuật toán có xác suất sai

Nếu thuật toán được phép trả lời sai với xác suất nhỏ, một lá có thể đại diện cho nhiều trạng thái với một mức lỗi nhất định. Lập luận “mỗi trạng thái cần một lá riêng” không còn áp dụng trực tiếp.

Trong trường hợp này, cần công cụ mạnh hơn, chẳng hạn:

- Bất đẳng thức Fano để liên hệ lỗi với lượng thông tin cần thu thập.
- Cận dưới phân phối bằng nguyên lý Yao.
- Lập luận đối thủ hoặc phân biệt hai phân phối.
- Cận dưới riêng cho mô hình truy vấn có lỗi.

Không nên áp dụng cận lá của thuật toán luôn đúng cho một thuật toán có lỗi mà không điều chỉnh lập luận.

## 15. Cận thông tin và cận đối thủ bổ sung cho nhau

Đếm thông tin thường nhanh và tổng quát. Tuy nhiên, nó chỉ nhìn vào số trường hợp cần phân biệt và số kết quả tối đa của mỗi truy vấn.

Lập luận đối thủ có thể khai thác việc một câu trả lời chỉ loại bỏ được ít ứng viên hoặc chưa tạo đủ chứng cứ.

| Bài toán | Cận đếm thông tin | Cận mạnh hơn hoặc phù hợp hơn |
|---|---:|---:|
| Đoán một trong \(N\) giá trị bằng truy vấn chia nhóm nhị phân | \(\Omega(\log N)\) | Có thể đạt \(\Theta(\log N)\) |
| Tìm kiếm mảng đã sắp xếp bằng so sánh | \(\Omega(\log n)\) | Tìm kiếm nhị phân đạt \(\Theta(\log n)\) |
| Sắp xếp \(n\) khóa phân biệt bằng so sánh | \(\Omega(n\log n)\) | Mergesort/heapsort đạt cùng bậc |
| Tìm phần tử lớn nhất trong \(n\) phần tử | Chỉ \(\Omega(\log n)\) | Đối thủ/chứng chỉ cho \(n-1\) |
| Tìm khóa trong mảng không sắp xếp bằng đọc ô | Đếm số kết quả có thể chưa đủ | Đối thủ cho \(\Omega(n)\) lần đọc trong trường hợp xấu nhất |

Một chiến lược chứng minh tốt thường bắt đầu bằng cận thông tin, sau đó kiểm tra liệu nó có đủ mạnh hay không. Nếu cận còn xa thuật toán tốt nhất, hãy tìm một bất biến, một chứng chỉ hoặc một đối thủ có thể duy trì nhiều khả năng sau mỗi truy vấn.

## 16. Các giả định cần kiểm tra trước khi dùng cận đếm

Trước khi viết bất đẳng thức, hãy xác định:

1. Tập trạng thái hoặc đầu vào hợp lệ là gì?
2. Có bao nhiêu trường hợp cần phân biệt?
3. Bài toán yêu cầu xác định toàn bộ trạng thái hay chỉ một thuộc tính?
4. Một truy vấn được phép hỏi điều gì?
5. Một truy vấn có tối đa bao nhiêu câu trả lời phân biệt?
6. Câu trả lời có bị giới hạn độ dài hoặc độ chính xác không?
7. Các truy vấn có chi phí bằng nhau không?
8. Thuật toán phải luôn đúng hay được phép có xác suất sai?
9. Đang xét số truy vấn xấu nhất hay số truy vấn kỳ vọng?
10. Đầu vào có phân phối xác suất nào không?
11. Có giả định về khóa phân biệt, dữ liệu đã sắp xếp hoặc miền giá trị không?
12. Cận đang xét có thể đạt được bởi một chiến lược truy vấn cụ thể không?

Thiếu một giả định có thể làm cận sai hoặc chỉ áp dụng cho một mô hình hẹp hơn dự định.

## 17. Quy trình chứng minh cận dưới bằng đếm thông tin

Có thể dùng quy trình sau:

**Bước 1: Xác định các trường hợp cần phân biệt.**

Đếm số đầu vào hoặc trạng thái có thể yêu cầu các đầu ra khác nhau. Gọi số lượng đó là \(N\).

**Bước 2: Xác định đơn vị truy vấn.**

Nêu rõ một truy vấn là phép so sánh, phép đọc ô, câu hỏi thành viên hay truy vấn đến oracle.

**Bước 3: Đếm số câu trả lời tối đa.**

Gọi số kết quả phân biệt tối đa là \(b\). Nếu số kết quả thay đổi, ghi giới hạn theo từng giai đoạn.

**Bước 4: Mô hình hóa cây quyết định.**

Giải thích vì sao mỗi trường hợp đúng phải kết thúc ở một lá phù hợp và hai trường hợp có đầu ra khác nhau không thể cùng lá.

**Bước 5: Đếm số lá.**

Nếu chiều cao là \(q\), số lá không vượt \(b^q\).

**Bước 6: Lập bất đẳng thức.**

\[
b^q\ge N.
\]

**Bước 7: Giải ra cận dưới.**

\[
q\ge\lceil\log_bN\rceil.
\]

**Bước 8: So sánh với thuật toán.**

Nếu đã có thuật toán dùng \(O(\log_bN)\) truy vấn, ta có thể kết luận bậc truy vấn là tối ưu. Nếu chưa có, cận dưới chỉ cho biết giới hạn tối thiểu.

**Bước 9: Kiểm tra giới hạn mô hình.**

Nêu các giả định như truy vấn hữu hạn kết quả, câu trả lời chính xác và yêu cầu không sai.

## 18. Bài tập tự kiểm tra

### Bài 1: Truy vấn nhị phân

Có 512 trạng thái đồng khả năng. Mỗi truy vấn có hai câu trả lời. Cần ít nhất bao nhiêu truy vấn trong trường hợp xấu nhất?

**Lời giải.**

\[
q\ge\lceil\log_2 512\rceil=9.
\]

### Bài 2: Truy vấn ba kết quả

Một thuật toán phải phân biệt 100 trường hợp. Mỗi truy vấn có tối đa ba kết quả. Cận dưới theo số truy vấn là bao nhiêu?

**Lời giải.**

\[
q\ge\lceil\log_3 100\rceil=5,
\]

vì \(3^4=81<100\) và \(3^5=243\ge100\).

### Bài 3: Sắp xếp bằng so sánh

Vì sao sắp xếp \(n\) khóa phân biệt cần \(\Omega(n\log n)\) phép so sánh?

**Lời giải.** Có \(n!\) thứ tự đầu vào cần phân biệt. Với khóa phân biệt, mỗi phép so sánh có tối đa hai kết quả. Do đó \(2^q\ge n!\), suy ra \(q\ge\log_2(n!)=\Omega(n\log n)\).

### Bài 4: Tìm phần tử lớn nhất

Đếm thông tin cho \(n\) ứng viên chỉ cho cận \(\Omega(\log n)\). Vì sao cận thực tế là \(n-1\)?

**Lời giải.** Mỗi phép so sánh chỉ loại được nhiều nhất một phần tử khỏi khả năng là lớn nhất. Cần loại \(n-1\) ứng viên, nên cần ít nhất \(n-1\) phép so sánh.

### Bài 5: Câu hỏi cân bằng

Với 8 trạng thái đồng khả năng, truy vấn chia 4/4 hay 1/7 cung cấp nhiều thông tin kỳ vọng hơn?

**Lời giải.** Truy vấn chia 4/4 có hai kết quả xác suất \(1/2\), nên entropy câu trả lời là 1 bit. Truy vấn chia 1/7 có entropy thấp hơn 1 bit.

### Bài 6: Tìm kiếm không sắp xếp

Một mảng không sắp xếp có \(n\) phần tử. Thuật toán chỉ được đọc một ô mỗi truy vấn. Vì sao tìm kiếm khóa vắng mặt có cận dưới \(\Omega(n)\)?

**Lời giải.** Nếu còn một ô chưa đọc, đối thủ có thể đặt khóa cần tìm tại ô đó mà không làm thay đổi các câu trả lời đã thấy. Vì vậy muốn kết luận khóa vắng mặt, trường hợp xấu nhất phải đọc hết \(n\) ô.

### Bài 7: Entropy lệch

Một trạng thái có xác suất \(1/2\), ba trạng thái còn lại mỗi trạng thái có xác suất \(1/6\). Entropy là bao nhiêu?

**Lời giải.**

\[
H(X)
=
-\frac12\log_2\frac12
-3\cdot\frac16\log_2\frac16
\approx1.792\text{ bit}.
\]

Do đó số truy vấn nhị phân kỳ vọng ít nhất là khoảng 1,792.

### Bài 8: Truy vấn trả về số nguyên

Một truy vấn trả về một trong 256 giá trị có thể. Lượng thông tin tối đa theo số nhánh là bao nhiêu bit?

**Lời giải.**

\[
\log_2 256=8\text{ bit}.
\]

Đây là giới hạn tối đa; entropy thực tế có thể thấp hơn nếu các kết quả không đồng xác suất.

### Bài 9: Truy vấn có câu trả lời vô hạn

Một mô hình cho phép một truy vấn trả về số thực chính xác với vô hạn chữ số. Có thể áp dụng trực tiếp cận \(b^q\) với \(b\) hữu hạn không?

**Lời giải.** Không. Cần giới hạn độ chính xác, độ dài câu trả lời hoặc chi phí đọc. Nếu không, một câu trả lời có thể mã hóa lượng thông tin không bị chặn trong mô hình trừu tượng.

## 19. Kết luận

Đếm thông tin lập cận dưới bằng cách so sánh số trường hợp cần phân biệt với số nhánh mà mỗi truy vấn có thể tạo ra. Nếu có \(N\) trường hợp và mỗi truy vấn có tối đa \(b\) kết quả, mọi thuật toán luôn đúng cần ít nhất:

\[
\left\lceil\log_bN\right\rceil
\]

truy vấn trong trường hợp xấu nhất.

Cây quyết định mô tả cả các thuật toán thích nghi. Entropy mở rộng lập luận sang số truy vấn kỳ vọng khi đầu vào có phân phối. Các ví dụ tìm kiếm và sắp xếp cho thấy cận thông tin có thể khớp với thuật toán tối ưu, trong khi bài toán tìm phần tử lớn nhất cho thấy cận đếm nhánh đôi khi còn yếu và cần lập luận đối thủ.

Mọi cận đều phụ thuộc mô hình truy vấn: loại câu hỏi được phép, số kết quả, độ chính xác câu trả lời, chi phí và yêu cầu đúng đắn. Một cận dưới về số truy vấn cũng không tự động là cận dưới về tổng thời gian nếu chi phí mỗi truy vấn hoặc lượng xử lý sau truy vấn chưa được mô hình hóa.
