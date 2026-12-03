# Quy nạp để chứng minh tính đúng của thuật toán đệ quy

Thuật toán đệ quy giải một bài toán bằng cách gọi lại chính nó trên một hoặc nhiều bài toán con. Cách thiết kế này thường làm chương trình ngắn gọn, nhưng cũng đặt ra một câu hỏi quan trọng: vì sao kết quả của các lời gọi đệ quy kết hợp lại luôn là đáp án đúng cho bài toán ban đầu?

**Quy nạp toán học** cung cấp một cách chứng minh tự nhiên cho câu hỏi đó. Ta chứng minh các trường hợp nhỏ nhất là đúng, sau đó chứng minh rằng nếu thuật toán đúng với những bài toán con nhỏ hơn thì bước xử lý hiện tại cũng tạo ra kết quả đúng. Khi mọi lời gọi đệ quy đều đi đến các trường hợp cơ sở, lập luận này bao phủ toàn bộ miền đầu vào hợp lệ.

Trong module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, kỹ thuật này nối đặc tả và tính đúng với cách thuật toán phân rã đầu vào. Nó cũng giúp phân biệt chứng minh tính đúng với phân tích thời gian: cả hai đều xét cấu trúc đệ quy, nhưng trả lời hai câu hỏi khác nhau.

## 1. Vì sao quy nạp phù hợp với thuật toán đệ quy?

Giả sử thuật toán giải bài toán có kích thước đầu vào là một số nguyên không âm \(n\). Khi xử lý đầu vào kích thước \(n\), thuật toán có thể gọi chính nó trên các đầu vào nhỏ hơn, chẳng hạn kích thước \(n-1\), \(n/2\), hoặc hai phần có kích thước gần \(n/2\).

Ta muốn chứng minh mệnh đề:

\[
P(n): \text{Thuật toán trả về kết quả thỏa mãn đặc tả với mọi đầu vào hợp lệ có kích thước } n.
\]

Quy nạp toán học có hai phần chính:

1. **Cơ sở quy nạp:** chứng minh \(P(n)\) đúng tại một hoặc nhiều kích thước nhỏ nhất mà thuật toán xử lý trực tiếp.
2. **Bước quy nạp:** giả sử mệnh đề đúng cho các kích thước nhỏ hơn thích hợp, rồi chứng minh \(P(n)\) đúng.

Với quy nạp mạnh, ở bước thứ hai ta được giả sử \(P(k)\) đúng với mọi \(k<n\), thay vì chỉ giả sử đúng tại \(n-1\). Đây là dạng thường hữu ích cho thuật toán có thể chia bài toán thành các phần con với kích thước khác nhau.

Điểm quan trọng là mệnh đề \(P(n)\) phải mô tả đúng điều cần chứng minh. Nếu đặc tả yêu cầu thuật toán trả về một dãy đã sắp xếp chứa đúng các phần tử ban đầu, thì chỉ chứng minh dãy đầu ra có thứ tự tăng dần là chưa đủ. Ta còn phải chứng minh không mất, không thêm và không thay đổi phần tử.

## 2. Khung chứng minh cho một thuật toán đệ quy

Có thể tổ chức một chứng minh theo trình tự sau.

### Bước 1: Nêu đặc tả và miền đầu vào

Xác định rõ đầu vào nào được xem là hợp lệ, kết quả cần có tính chất gì và các điều kiện tiên quyết là gì. Một đặc tả thường có:

- **Tiền điều kiện:** điều kiện mà đầu vào phải thỏa mãn trước khi gọi thuật toán.
- **Hậu điều kiện:** tính chất mà đầu ra phải thỏa mãn khi thuật toán kết thúc.

Chẳng hạn, với tìm kiếm nhị phân, tiền điều kiện quan trọng là dãy đầu vào đã được sắp xếp. Nếu bỏ qua điều kiện này, ta không thể sử dụng thứ tự của dãy để loại bỏ một nửa vùng tìm kiếm.

### Bước 2: Chọn đại lượng quy nạp

Chọn một đại lượng nguyên không âm đo kích thước hoặc mức độ tiến triển của bài toán. Đại lượng này thường là:

- Số phần tử của dãy.
- Độ dài đoạn đang xét.
- Số đỉnh hoặc số cạnh còn lại.
- Số chữ số còn phải xử lý.
- Một đại lượng khác giảm nghiêm ngặt sau mỗi lời gọi đệ quy.

Đại lượng được chọn phải phù hợp với cách thuật toán thu nhỏ bài toán. Nếu thuật toán gọi đệ quy trên các đoạn có độ dài khác nhau, quy nạp mạnh thường giúp diễn đạt giả thiết thuận tiện hơn.

### Bước 3: Chứng minh các trường hợp cơ sở

Xét tất cả nhánh mà thuật toán không tiếp tục gọi đệ quy. Chứng minh rằng mỗi nhánh trả về kết quả đúng theo đặc tả.

Không nên chỉ kiểm tra một trường hợp cơ sở nếu mã có nhiều nhánh kết thúc. Ví dụ, một thuật toán xử lý riêng dãy rỗng và dãy chỉ có một phần tử thì cả hai trường hợp đều cần được xét.

### Bước 4: Phát biểu giả thiết quy nạp

Giả sử thuật toán đã được chứng minh đúng với mọi bài toán con có đại lượng quy nạp nhỏ hơn \(n\), trong phạm vi mà lời gọi đệ quy có thể tạo ra.

Giả thiết này phải tương ứng với điều mà thuật toán thực sự gọi. Nếu thuật toán chia bài toán thành hai phần, ta cần áp dụng giả thiết cho cả hai phần. Nếu các phần có kích thước \(a\) và \(b\), phải chỉ ra \(a<n\) và \(b<n\).

Giả thiết quy nạp không có nghĩa là ta được phép giả định kết quả của toàn bộ bài toán kích thước \(n\) đã đúng. Nó chỉ cho phép sử dụng tính đúng của các bài toán nhỏ hơn đã nằm trong phạm vi chứng minh.

### Bước 5: Chứng minh bước kết hợp

Xét một đầu vào hợp lệ có kích thước \(n\). Dựa trên cấu trúc thuật toán:

1. Thuật toán phân rã đầu vào thành một hoặc nhiều bài toán con.
2. Các bài toán con đều nhỏ hơn bài toán hiện tại và vẫn thỏa mãn tiền điều kiện tương ứng.
3. Theo giả thiết quy nạp, mỗi lời gọi đệ quy trả về kết quả đúng cho bài toán con của nó.
4. Bước xử lý hiện tại kết hợp các kết quả con theo cách bảo toàn các tính chất của đặc tả.
5. Kết quả cuối cùng thỏa mãn hậu điều kiện của bài toán kích thước \(n\).

Nếu bước kết hợp sử dụng một hàm phụ, ta phải có căn cứ rằng hàm phụ đáp ứng đặc tả của nó. Có thể chứng minh hàm phụ riêng hoặc sử dụng một bổ đề đã được chứng minh.

### Bước 6: Kết luận cho mọi kích thước

Sau khi cơ sở quy nạp và bước quy nạp đều đúng, nguyên lý quy nạp cho phép kết luận \(P(n)\) đúng với mọi kích thước trong miền đã xác định.

Cần chú ý rằng chứng minh quy nạp về tính đúng và chứng minh thuật toán kết thúc là hai nghĩa vụ có liên hệ nhưng không hoàn toàn giống nhau. Với tính đúng từng phần, ta chứng minh rằng nếu thuật toán kết thúc thì kết quả đáp ứng đặc tả. Để có tính đúng toàn phần, ta còn phải chứng minh thuật toán chắc chắn kết thúc.

## 3. Ví dụ: chứng minh tìm kiếm nhị phân bằng quy nạp

Xét một dãy \(A\) được sắp xếp tăng dần không giảm và một giá trị cần tìm \(x\). Thuật toán tìm kiếm nhị phân trả về chỉ số của một phần tử bằng \(x\), hoặc trả về \(-1\) nếu không tồn tại phần tử như vậy.

Phiên bản đệ quy dưới đây xét đoạn đóng từ chỉ số \(lo\) đến \(hi\). Khi gọi lần đầu, ta truyền \(lo=0\) và \(hi=|A|-1\).

~~~python
def binary_search(a, x, lo, hi):
    if lo > hi:
        return -1

    mid = (lo + hi) // 2

    if a[mid] == x:
        return mid
    if x < a[mid]:
        return binary_search(a, x, lo, mid - 1)
    return binary_search(a, x, mid + 1, hi)


# Lời gọi ban đầu:
# binary_search(a, x, 0, len(a) - 1)
~~~

### Đặc tả

Tiền điều kiện:

- Dãy \(A\) được sắp xếp theo thứ tự không giảm.
- Đoạn đang xét nằm trong dãy; lời gọi ban đầu sử dụng đoạn từ \(0\) đến \(|A|-1\). Đoạn rỗng được biểu diễn bằng \(lo>hi\).

Hậu điều kiện:

- Nếu có chỉ số \(j\) trong đoạn đang xét sao cho \(A[j]=x\), thuật toán trả về một chỉ số hợp lệ có giá trị bằng \(x\).
- Nếu không có phần tử nào bằng \(x\) trong đoạn đang xét, thuật toán trả về \(-1\).

Ta chứng minh mệnh đề \(P(n)\): với mọi dãy đã sắp xếp và mọi giá trị \(x\), lời gọi tìm kiếm trên một đoạn hợp lệ có độ dài \(n\) trả về kết quả thỏa mãn đặc tả trên đoạn đó.

### Cơ sở quy nạp

Khi \(n=0\), đoạn tìm kiếm rỗng, tức \(lo>hi\). Không có phần tử nào trong đoạn bằng \(x\). Thuật toán đi vào nhánh đầu tiên và trả về \(-1\), đúng với hậu điều kiện.

Vì vậy, \(P(0)\) đúng.

### Giả thiết quy nạp

Giả sử \(P(k)\) đúng với mọi \(k<n\). Nói cách khác, thuật toán tìm kiếm trả về kết quả đúng trên mọi đoạn hợp lệ có độ dài nhỏ hơn \(n\).

### Bước quy nạp

Xét đoạn hiện tại có độ dài \(n>0\). Khi đó \(lo\le hi\), nên thuật toán tính được chỉ số giữa:

\[
mid=\left\lfloor\frac{lo+hi}{2}\right\rfloor.
\]

Có ba trường hợp:

**Trường hợp 1: \(A[mid]=x\).**

Thuật toán trả về \(mid\). Vì phần tử tại chỉ số này đúng bằng \(x\), chỉ số trả về hợp lệ và hậu điều kiện được thỏa mãn.

**Trường hợp 2: \(x<A[mid]\).**

Vì dãy được sắp xếp không giảm, mọi phần tử ở vị trí lớn hơn \(mid\) đều có giá trị ít nhất bằng \(A[mid]\), do đó đều lớn hơn \(x\). Không thể có đáp án ở nửa bên phải.

Nếu \(x\) xuất hiện trong đoạn hiện tại thì nó phải xuất hiện trong đoạn bên trái từ \(lo\) đến \(mid-1\). Thuật toán gọi đệ quy trên đoạn này. Độ dài đoạn mới nhỏ hơn \(n\), nên theo giả thiết quy nạp, lời gọi đệ quy trả về đúng một chỉ số chứa \(x\), hoặc \(-1\) nếu không có \(x\) trong đoạn trái. Vì nửa phải đã được loại trừ hợp lệ, kết quả đó cũng đúng cho đoạn ban đầu.

**Trường hợp 3: \(x>A[mid]\).**

Lập luận đối xứng: mọi phần tử ở vị trí nhỏ hơn \(mid\) đều không lớn hơn \(A[mid]\), nên không thể bằng \(x\). Nếu \(x\) xuất hiện thì nó phải nằm trong đoạn từ \(mid+1\) đến \(hi\).

Thuật toán gọi đệ quy trên đoạn phải. Độ dài đoạn mới nhỏ hơn \(n\), nên theo giả thiết quy nạp, lời gọi trả về đúng kết quả cho đoạn đó. Vì nửa trái đã được loại trừ, kết quả cũng đúng cho đoạn ban đầu.

Cả ba trường hợp đều cho thấy \(P(n)\) đúng. Theo nguyên lý quy nạp, thuật toán tìm kiếm nhị phân đáp ứng đặc tả với mọi đoạn đầu vào hợp lệ.

### Vì sao thuật toán kết thúc?

Mỗi lần không trả về ngay, thuật toán loại bỏ phần tử giữa và chỉ gọi đệ quy trên một nửa còn lại. Độ dài đoạn mới là số nguyên không âm và nhỏ hơn nghiêm ngặt độ dài đoạn cũ. Độ dài không thể giảm mãi mà vẫn không âm, nên cuối cùng đoạn sẽ rỗng hoặc thuật toán tìm thấy \(x\).

Lập luận này chứng minh tính kết thúc. Nó cũng giải thích vì sao độ sâu đệ quy là \(O(\log n)\), nhưng kết luận về thời gian chạy cần thêm phân tích số phép toán ở mỗi mức. Chứng minh quy nạp về tính đúng tự nó chưa phải là phân tích đầy đủ hiệu quả.

## 4. Ví dụ: chứng minh Merge Sort bằng quy nạp mạnh

Merge Sort sắp xếp một dãy bằng cách chia dãy thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai nửa đã sắp xếp thành một dãy có thứ tự.

Ta chứng minh mệnh đề \(P(n)\):

> Với mọi dãy đầu vào có \(n\) phần tử, Merge Sort trả về một dãy được sắp xếp không giảm và chứa đúng các phần tử của dãy đầu vào, kể cả số lần xuất hiện của từng phần tử.

Mệnh đề bao gồm cả hai yêu cầu: **thứ tự đúng** và **bảo toàn dữ liệu**.

### Cơ sở quy nạp

Nếu \(n=0\) hoặc \(n=1\), dãy đã ở trạng thái được sắp xếp. Thuật toán trả về dãy đó mà không cần chia tiếp. Dãy đầu ra có thứ tự không giảm và giữ nguyên toàn bộ phần tử, nên \(P(0)\) và \(P(1)\) đúng.

### Giả thiết quy nạp mạnh

Giả sử \(P(k)\) đúng với mọi số nguyên \(k<n\). Nghĩa là Merge Sort sắp xếp đúng và bảo toàn phần tử với mọi dãy có kích thước nhỏ hơn \(n\).

### Bước quy nạp

Xét dãy đầu vào \(A\) có \(n>1\) phần tử. Thuật toán chia \(A\) thành hai dãy con \(L\) và \(R\), sao cho:

\[
|L|+|R|=n,\qquad |L|<n,\qquad |R|<n.
\]

Theo giả thiết quy nạp, lời gọi Merge Sort trên \(L\) trả về dãy \(L'\) đã sắp xếp và chứa đúng các phần tử của \(L\). Tương tự, lời gọi trên \(R\) trả về dãy \(R'\) đã sắp xếp và chứa đúng các phần tử của \(R\).

Tiếp theo, thao tác Merge nhận hai dãy đã sắp xếp và tạo ra một dãy kết quả. Ta cần dùng bổ đề về Merge:

- Dãy kết quả được sắp xếp không giảm.
- Dãy kết quả chứa đúng hợp các phần tử của hai dãy đầu vào, kể cả số lần xuất hiện.

Bổ đề này có thể được chứng minh bằng cách quan sát rằng ở mỗi bước, Merge chọn phần tử nhỏ hơn trong hai phần tử đầu tiên chưa được lấy ra. Do mỗi dãy nguồn đã được sắp xếp, phần tử được chọn là phần tử nhỏ nhất còn lại trong cả hai dãy. Khi một dãy đã hết, các phần tử còn lại của dãy kia được nối tiếp theo đúng thứ tự.

Vì \(L'\) và \(R'\) lần lượt bảo toàn phần tử của \(L\) và \(R\), kết quả Merge bảo toàn phần tử của cả hai dãy, tức toàn bộ phần tử của \(A\). Bổ đề cũng đảm bảo kết quả có thứ tự không giảm. Do đó \(P(n)\) đúng.

Theo quy nạp mạnh, Merge Sort trả về một dãy được sắp xếp và bảo toàn dữ liệu với mọi kích thước đầu vào.

Ví dụ này cho thấy chứng minh tính đúng của thuật toán đệ quy thường cần kết hợp hai thành phần: giả thiết quy nạp cho các lời gọi con và một lập luận riêng cho thao tác kết hợp. Nếu chỉ chứng minh hai nửa đã được sắp xếp mà không chứng minh thao tác Merge bảo toàn phần tử, chứng minh vẫn còn thiếu.

## 5. Chứng minh tính đúng và chứng minh kết thúc

Một chứng minh quy nạp có thể xác lập rằng kết quả của thuật toán là đúng khi các lời gọi đệ quy trả về. Tuy nhiên, để kết luận thuật toán luôn hoàn thành, ta cần chứng minh không có chuỗi lời gọi đệ quy vô hạn.

Một cách thường dùng là chọn **hàm biến thiên** (variant): một đại lượng nguyên không âm gắn với trạng thái hiện tại và giảm nghiêm ngặt sau mỗi lời gọi đệ quy. Vì không có chuỗi giảm nghiêm ngặt vô hạn trong tập số nguyên không âm, thuật toán phải đi đến trường hợp cơ sở.

Ví dụ:

- Với tìm kiếm nhị phân, hàm biến thiên là độ dài đoạn tìm kiếm.
- Với giai thừa đệ quy, hàm biến thiên là \(n\), giảm từ \(n\) xuống \(n-1\).
- Với thuật toán Euclid, có thể chọn số dư hoặc một đại lượng tương ứng giảm qua các lần chia lấy dư.

Cần kiểm tra hai điều: mọi lời gọi đệ quy đều làm giảm hàm biến thiên và mọi trạng thái đạt được đều có thể tiếp tục theo quy tắc đã định cho đến trường hợp cơ sở. Nếu một nhánh gọi lại với cùng kích thước hoặc kích thước lớn hơn, lập luận giảm nghiêm ngặt không áp dụng được.

Trong thực hành chứng minh, có thể trình bày riêng:

1. **Tính đúng từng phần:** nếu thuật toán kết thúc, đầu ra thỏa mãn đặc tả.
2. **Tính kết thúc:** mọi lần thực thi trên đầu vào hợp lệ đều kết thúc.
3. **Tính đúng toàn phần:** kết hợp hai kết quả trên.

Cách tách này giúp tránh bỏ sót trường hợp thuật toán tính đúng khi trả về nhưng có một nhánh không bao giờ trả về.

## 6. Những lỗi thường gặp khi dùng quy nạp

| Lỗi trong chứng minh | Vì sao chưa đủ? | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra vài kích thước đầu vào. | Ví dụ nhỏ không chứng minh được mệnh đề với mọi kích thước. | Nêu cơ sở và chứng minh bước quy nạp tổng quát. |
| Giả thiết quy nạp nói rằng thuật toán đúng với chính đầu vào đang xét. | Đây là giả định vòng tròn, không chứng minh được điều gì mới. | Chỉ giả sử tính đúng ở các bài toán con nhỏ hơn. |
| Chỉ chứng minh một lời gọi con đúng. | Thuật toán có thể có nhiều lời gọi đệ quy, và mỗi kết quả đều ảnh hưởng đến đầu ra. | Xét tất cả lời gọi và chỉ ra kích thước của từng bài toán con nhỏ hơn. |
| Chỉ chứng minh thứ tự đầu ra. | Đầu ra có thể được sắp xếp nhưng thiếu hoặc thừa phần tử. | Bám sát toàn bộ hậu điều kiện, gồm cả bảo toàn dữ liệu nếu đặc tả yêu cầu. |
| Bỏ qua hàm kết hợp. | Kết quả con đúng chưa đảm bảo bước kết hợp tạo ra kết quả đúng. | Phát biểu và chứng minh bổ đề cho thao tác kết hợp. |
| Cho rằng có trường hợp cơ sở là đủ để thuật toán kết thúc. | Một nhánh đệ quy có thể không bao giờ tiến đến trường hợp cơ sở. | Chứng minh một đại lượng nguyên không âm giảm nghiêm ngặt qua mọi lời gọi. |
| Nhầm giả thiết quy nạp với kiểm thử. | Giả thiết quy nạp là một phần của lập luận toán học tổng quát, không phải kết quả chạy thử. | Viết rõ mệnh đề \(P(n)\), miền đúng và cách dùng giả thiết ở bước quy nạp. |

## 7. Liên hệ với phân tích hiệu quả thuật toán

Sau khi chứng minh thuật toán đệ quy đúng và kết thúc, ta có thể phân tích chi phí bằng hệ thức truy hồi. Ví dụ, Merge Sort chia đầu vào thành hai nửa, thực hiện hai lời gọi đệ quy và trộn trong thời gian tuyến tính. Mô hình thời gian thường được viết:

\[
T(n)=2T(n/2)+O(n).
\]

Hệ thức này mô tả cách thời gian chạy tăng theo kích thước đầu vào. Nó không thay thế chứng minh rằng hai nửa được sắp xếp đúng và thao tác trộn tạo ra dãy đúng. Hai phân tích bổ sung cho nhau:

- **Chứng minh tính đúng:** kết quả có thỏa mãn đặc tả không?
- **Chứng minh kết thúc:** mọi lời gọi có đi đến trường hợp cơ sở không?
- **Phân tích hiệu quả:** cần bao nhiêu thời gian và bộ nhớ khi \(n\) tăng?

Một thuật toán có thể đúng nhưng chậm; một hệ thức truy hồi được giải chính xác cũng không thể biến thuật toán sai thành đúng. Vì vậy, hãy hoàn tất lập luận về đặc tả và tính đúng trước khi dùng kết quả phân tích độ phức tạp để đánh giá chất lượng thực hiện.

Khi chứng minh một thuật toán đệ quy, hãy bắt đầu từ mệnh đề đầu ra cần đúng, chọn đại lượng quy nạp phù hợp với cách chia bài toán, kiểm tra từng trường hợp cơ sở, rồi dùng giả thiết quy nạp cho tất cả lời gọi con. Cuối cùng, chứng minh bước kết hợp bảo toàn đặc tả và chứng minh các lời gọi tiến đến trường hợp cơ sở.
