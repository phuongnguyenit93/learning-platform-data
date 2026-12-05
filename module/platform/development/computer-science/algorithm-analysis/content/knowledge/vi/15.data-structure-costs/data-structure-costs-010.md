# Cây đoạn và Fenwick theo số mức cấu trúc

Cây đoạn (segment tree) và cây Fenwick (Fenwick tree, còn gọi là Binary Indexed Tree) đều hỗ trợ truy vấn tổng hợp trên một dãy mà không phải duyệt lại toàn bộ phần tử. Điểm chung là chúng khai thác cấu trúc phân cấp hoặc phân rã nhị phân để giới hạn số vùng dữ liệu cần xem xét. Khi dãy có \(n\) phần tử, số mức cấu trúc thường tỷ lệ với \(\log_2 n\), vì mỗi lần đi xuống hoặc nhảy chỉ số đều thu hẹp phạm vi theo một quy luật nhị phân.

Tuy vậy, hai cấu trúc không có cùng cách tổ chức. Cây đoạn phân chia miền chỉ số thành các đoạn con và lưu thông tin tổng hợp ở từng nút. Cây Fenwick dùng các bit của chỉ số để xác định những đoạn tiền tố được gom vào từng ô của một mảng. Số mức giải thích vì sao các thao tác phổ biến có chi phí \(O(\log n)\), nhưng số nút, số lần kết hợp, cách cập nhật và loại phép tổng hợp được hỗ trợ lại khác nhau.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích chi phí cấu trúc dữ liệu cần chỉ rõ số phần tử, số mức, số nút hoặc số bước lặp, chi phí tại mỗi nút và bộ nhớ lưu trữ. Bài học này đi từ cấu trúc phân cấp của cây đoạn và phép phân rã nhị phân của Fenwick, rồi suy ra chi phí xây dựng, truy vấn, cập nhật, bộ nhớ và các biến thể. Các công thức giả định phép kết hợp giá trị có chi phí \(O(1)\); nếu mỗi giá trị là một đối tượng lớn hoặc phép kết hợp tốn thời gian phụ thuộc kích thước, cần cộng chi phí đó vào phân tích.

## 1. Vì sao số mức cấu trúc quan trọng?

Một thuật toán duyệt toàn bộ dãy có thể cần \(O(n)\) bước. Nếu mỗi lần chia miền thành hai phần gần bằng nhau và chỉ tiếp tục xử lý một số ít phần, số mức cần thiết là:

\[
H=\lceil\log_2 n\rceil.
\]

Thật vậy, sau \(h\) lần chia đôi, kích thước một đoạn không vượt quá:

\[
\left\lceil\frac{n}{2^h}\right\rceil.
\]

Để đoạn còn không quá một phần tử, cần \(2^h\ge n\), tương đương \(h\ge\log_2 n\).

Nếu mỗi mức chỉ xử lý một số hằng nút hoặc thực hiện một số hằng phép toán, tổng chi phí là \(O(\log n)\). Nếu một mức xử lý \(\Theta(n)\) phần tử, tổng chi phí có thể vẫn là \(O(n\log n)\) hoặc một bậc khác. Vì vậy, không thể chỉ nói “có logarit mức” rồi kết luận mọi thao tác đều \(O(\log n)\); cần đếm số công việc ở từng mức.

Hai cấu trúc trong bài học đều khai thác số mức:

- Cây đoạn có chiều cao \(O(\log n)\); cập nhật một điểm đi theo một đường từ gốc đến lá.
- Fenwick lặp qua các chỉ số được tạo bằng phép cộng hoặc trừ giá trị bit thấp nhất; mỗi vòng thay đổi ít nhất một bit có ý nghĩa và số vòng bị chặn bởi \(O(\log n)\).

## 2. Bài toán tổng trên đoạn

Xét dãy:

\[
A[1],A[2],\ldots,A[n].
\]

Ta cần hỗ trợ hai thao tác:

1. Cập nhật giá trị tại một vị trí \(i\).
2. Tính tổng trên đoạn chỉ số \([l,r]\):

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r}A[i].
\]

Nếu mỗi truy vấn duyệt trực tiếp từ \(l\) đến \(r\), thời gian là \(O(r-l+1)\), xấu nhất \(O(n)\). Nếu có nhiều truy vấn, tổng thời gian có thể rất lớn.

Một mảng tổng tiền tố cho phép trả lời truy vấn tổng đoạn trong \(O(1)\), nhưng khi một phần tử thay đổi, nhiều tổng tiền tố phía sau phải được cập nhật, tốn \(O(n)\). Cây đoạn và Fenwick cân bằng hai loại thao tác: chúng thường hỗ trợ cập nhật điểm và truy vấn tổng trong \(O(\log n)\).

Ta sẽ dùng tổng làm ví dụ vì phép cộng dễ hiểu. Nhiều ý tưởng có thể mở rộng sang phép kết hợp khác, nhưng Fenwick có những giới hạn đại số cần lưu ý.

## 3. Cây đoạn biểu diễn các đoạn lồng nhau

Cây đoạn là một cây nhị phân mà mỗi nút đại diện cho một đoạn liên tiếp của dãy. Nút gốc đại diện cho toàn bộ đoạn \([1,n]\). Nếu nút đại diện cho \([L,R]\) với \(L<R\), ta chia tại:

\[
M=\left\lfloor\frac{L+R}{2}\right\rfloor
\]

thành hai đoạn con:

\[
[L,M]\quad\text{và}\quad[M+1,R].
\]

Quá trình tiếp tục cho đến khi mỗi lá đại diện cho đúng một phần tử. Mỗi nút lưu giá trị tổng hợp của đoạn mà nó đại diện. Với bài toán tổng:

\[
tree[v]=\sum_{i=L}^{R}A[i].
\]

Hai nút con có các đoạn rời nhau và hợp lại đúng bằng đoạn của nút cha. Do đó tổng ở nút cha là tổng của hai nút con.

~~~mermaid
flowchart TD
    A["[1,8]"] --> B["[1,4]"]
    A --> C["[5,8]"]
    B --> D["[1,2]"]
    B --> E["[3,4]"]
    C --> F["[5,6]"]
    C --> G["[7,8]"]
    D --> H["[1,1]"]
    D --> I["[2,2]"]
    E --> J["[3,3]"]
    E --> K["[4,4]"]
    F --> L["[5,5]"]
    F --> M["[6,6]"]
    G --> N["[7,7]"]
    G --> O["[8,8]"]
~~~

Sơ đồ dùng \(n=8\) để minh họa cây cân bằng hoàn chỉnh. Với \(n\) bất kỳ, một số lá có thể nằm ở độ sâu khác nhau một mức, nhưng chiều cao vẫn \(O(\log n)\).

## 4. Số mức và số nút của cây đoạn

Nếu \(n=2^h\), cây phân chia hoàn toàn cân bằng có:

- \(h+1\) mức nếu tính cả gốc ở mức 0 và lá ở mức \(h\).
- \(2^d\) nút ở mức \(d\).
- \(2^h=n\) lá.
- Tổng số nút:

\[
1+2+4+\cdots+2^h=2^{h+1}-1=2n-1.
\]

Vì \(h=\log_2 n\), chiều cao là \(\Theta(\log n)\), còn tổng số nút là \(\Theta(n)\).

Với \(n\) không phải lũy thừa của 2, cây chia theo trung điểm có chiều cao \(O(\log n)\). Số nút của cây nhị phân đầy đủ có \(n\) lá và mọi nút trong có đúng hai con là \(2n-1\). Một số cách cài đặt mảng cấp phát \(4n\) ô để đơn giản hóa chỉ số; đó là giới hạn dung lượng an toàn, không có nghĩa cây thực sự có \(4n\) nút hữu ích.

Trong cách cài đặt lặp, người ta thường chọn \(S=2^h\) là lũy thừa của 2 nhỏ nhất không nhỏ hơn \(n\), đặt lá ở tầng dưới và dùng khoảng \(2S\) ô. Vì \(S<2n\) với \(n>1\), bộ nhớ vẫn là \(O(n)\).

## 5. Xây dựng cây đoạn

Với cây tổng, mỗi lá lưu một phần tử và mỗi nút trong lưu tổng hai con.

~~~text
build(v, L, R):
    if L == R:
        tree[v] = A[L]
        return

    M = floor((L + R) / 2)
    build(2 * v, L, M)
    build(2 * v + 1, M + 1, R)
    tree[v] = tree[2 * v] + tree[2 * v + 1]
~~~

Mỗi nút được tạo và tính đúng một lần. Cây có \(O(n)\) nút, mỗi nút thực hiện \(O(1)\) công việc, nên:

\[
T_{\mathrm{build}}(n)=O(n).
\]

Có thể viết truy hồi:

\[
B(n)=B(\lfloor n/2\rfloor)+B(\lceil n/2\rceil)+O(1),
\]

với \(B(1)=O(1)\). Cây có \(n\) lá và \(O(n)\) nút trong, nên tổng công việc là \(O(n)\).

Một cách xây dựng khác là bắt đầu từ các lá rồi gộp từ dưới lên. Nếu cây được lưu trong mảng có kích thước \(2S\), ta đi qua các nút trong theo thứ tự giảm dần để tính nút cha sau khi hai con đã sẵn sàng.

## 6. Cập nhật một điểm trong cây đoạn

Khi thay \(A[i]\) bằng giá trị mới, chỉ những nút đại diện cho đoạn chứa \(i\) mới bị ảnh hưởng. Từ gốc, ta đi xuống nhánh có chứa \(i\) cho đến lá, cập nhật lá rồi tính lại các nút cha trên đường quay lên.

~~~text
update(v, L, R, i, x):
    if L == R:
        tree[v] = x
        return

    M = floor((L + R) / 2)
    if i <= M:
        update(2 * v, L, M, i, x)
    else:
        update(2 * v + 1, M + 1, R, i, x)

    tree[v] = tree[2 * v] + tree[2 * v + 1]
~~~

Mỗi mức chỉ đi vào một trong hai nhánh. Độ dài đường từ gốc đến lá là \(O(\log n)\); mỗi mức thực hiện \(O(1)\) phép so sánh và kết hợp. Do đó:

\[
T_{\mathrm{update}}(n)=O(\log n).
\]

Điểm quan trọng là cập nhật không duyệt mọi lá. Nó chỉ cập nhật một đường đi qua cây, có tối đa một nút ở mỗi mức.

Nếu cập nhật là cộng thêm \(\Delta\) thay vì gán giá trị mới, ta có thể cộng \(\Delta\) vào lá và vào mọi nút trên đường đi. Chi phí vẫn \(O(\log n)\).

## 7. Truy vấn một đoạn trong cây đoạn

Muốn tính tổng \([l,r]\), hàm truy vấn nhận nút đang đại diện cho \([L,R]\). Có ba trường hợp:

1. **Không giao:** nếu \([L,R]\) không giao với \([l,r]\), trả về phần tử đơn vị của phép kết hợp, với phép cộng là 0.
2. **Nằm trọn trong truy vấn:** nếu \([L,R]\subseteq[l,r]\), trả về giá trị đã lưu tại nút.
3. **Giao một phần:** truy vấn hai con rồi cộng kết quả.

~~~text
query(v, L, R, l, r):
    if R < l or r < L:
        return 0

    if l <= L and R <= r:
        return tree[v]

    M = floor((L + R) / 2)
    leftSum = query(2 * v, L, M, l, r)
    rightSum = query(2 * v + 1, M + 1, R, l, r)
    return leftSum + rightSum
~~~

Tại mỗi mức, chỉ có tối đa hai đoạn biên bị cắt một phần: đoạn chứa \(l\) và đoạn chứa \(r\). Các đoạn nằm hoàn toàn trong truy vấn được chấp nhận tại nút hiện tại, không cần đi sâu tiếp. Vì vậy số nút được thăm là \(O(\log n)\), và:

\[
T_{\mathrm{query}}(n)=O(\log n).
\]

Với truy vấn toàn bộ \([1,n]\), nút gốc trả lời ngay trong \(O(1)\). Với truy vấn một đoạn bất kỳ, cận xấu nhất là \(O(\log n)\).

## 8. Vì sao truy vấn đoạn chỉ cần số nút theo logarit?

Một đoạn liên tiếp \([l,r]\) có thể được biểu diễn thành hợp của một số đoạn nút không giao nhau trong cây. Các đoạn này được gọi là các đoạn chuẩn (canonical segments).

Ở mỗi mức, chỉ các nhánh nằm sát hai biên \(l\) và \(r\) có thể tiếp tục bị chia cắt. Các nhánh nằm hoàn toàn trong đoạn truy vấn được lấy trọn; các nhánh nằm ngoài bị bỏ qua. Vì có tối đa hai biên và chiều cao \(O(\log n)\), số đoạn chuẩn là \(O(\log n)\).

Ví dụ với cây trên 8 phần tử, truy vấn \([2,7]\) có thể được phân rã thành:

\[
[2,2]\cup[3,4]\cup[5,6]\cup[7,7].
\]

Ta cộng bốn giá trị nút tương ứng. Với một đoạn khác, số nút chuẩn thay đổi nhưng vẫn bị chặn bởi một hằng số nhân chiều cao.

Lập luận này giải thích cận \(O(\log n)\) mà không cần giả định truy vấn luôn có độ dài nhỏ.

## 9. Cây đoạn với phép kết hợp tổng quát

Cây đoạn không chỉ lưu tổng. Mỗi nút có thể lưu giá trị tổng hợp từ hai đoạn con bằng một phép kết hợp \(\oplus\):

\[
value(parent)=value(left)\oplus value(right).
\]

Để truy vấn đoạn bằng cách kết hợp các nút theo thứ tự phù hợp, phép toán thường cần tính kết hợp:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Nếu có phần tử đơn vị \(e\) thỏa:

\[
e\oplus x=x\oplus e=x,
\]

ta có thể dùng \(e\) làm kết quả của đoạn không giao.

Ví dụ:

| Thông tin lưu tại nút | Phép kết hợp | Phần tử đơn vị |
|---|---|---|
| Tổng | Cộng | 0 |
| Tích | Nhân | 1 |
| Giá trị nhỏ nhất | min | \(+\infty\) |
| Giá trị lớn nhất | max | \(-\infty\) |
| Ước chung lớn nhất | gcd | 0 |
| Tổng và số phần tử | Cộng theo từng thành phần | \((0,0)\) |

Nếu phép kết hợp không giao hoán, thứ tự kết hợp các nút truy vấn phải được giữ đúng thứ tự trái sang phải. Cây đoạn vẫn có thể xử lý nhiều phép toán kết hợp, nhưng cách gộp kết quả không được đảo thứ tự tùy ý.

## 10. Cập nhật đoạn với lazy propagation

Nếu cần cộng một giá trị vào mọi phần tử trong đoạn \([l,r]\), cập nhật từng phần tử sẽ tốn \(O(n)\) trong trường hợp xấu nhất. Cây đoạn có thể mở rộng bằng **lazy propagation**: lưu một cập nhật đang chờ áp dụng cho toàn bộ đoạn con, chỉ đẩy thông tin xuống khi cần đi sâu.

Với truy vấn tổng và phép cộng đoạn, mỗi nút lưu:

- Giá trị tổng của đoạn.
- Lượng cộng chưa truyền xuống hai con.

Nếu đoạn nút \([L,R]\) được cộng \(\Delta\), tổng tăng:

\[
tree[v]\leftarrow tree[v]+\Delta(R-L+1).
\]

Đồng thời ghi nhận \(\Delta\) là cập nhật đang chờ. Khi cần xử lý con, ta đẩy lượng cộng xuống hai nút con, cập nhật tổng của chúng theo độ dài đoạn rồi xóa nhãn chờ ở nút cha.

Một cập nhật đoạn hoặc truy vấn đoạn chỉ đi qua \(O(\log n)\) nút biên và một số hằng nút chuẩn ở mỗi mức. Với phép cập nhật lazy phù hợp với đại lượng lưu, thời gian thường là \(O(\log n)\).

Không phải mọi phép cập nhật đều có thể lazy một cách đơn giản. Cần xác định phép cập nhật có thể được biểu diễn và kết hợp tại nút bằng một lượng thông tin hằng số hay không. Nếu phép cập nhật làm thay đổi cấu trúc giá trị theo cách không thể tổng hợp từ thông tin nút, lazy propagation có thể cần trạng thái phức tạp hơn hoặc không phù hợp.

## 11. Fenwick tree lưu các đoạn tiền tố có độ dài theo bit thấp nhất

Cây Fenwick thường được cài đặt bằng mảng có chỉ số từ 1 đến \(n\). Mỗi ô tại chỉ số \(i\) lưu tổng của một đoạn kết thúc tại \(i\):

\[
bit[i]=\sum_{j=i-\operatorname{lowbit}(i)+1}^{i}A[j].
\]

Ở đây:

\[
\operatorname{lowbit}(i)=i\ \&\ (-i)
\]

là giá trị của bit 1 thấp nhất trong biểu diễn nhị phân của số nguyên dương \(i\).

Ví dụ:

| \(i\) | Nhị phân | lowbit(i) | Đoạn được lưu |
|---:|---:|---:|---|
| 1 | 0001 | 1 | [1,1] |
| 2 | 0010 | 2 | [1,2] |
| 3 | 0011 | 1 | [3,3] |
| 4 | 0100 | 4 | [1,4] |
| 5 | 0101 | 1 | [5,5] |
| 6 | 0110 | 2 | [5,6] |
| 7 | 0111 | 1 | [7,7] |
| 8 | 1000 | 8 | [1,8] |

Fenwick không nhất thiết là cây con trỏ có các nút trái và phải như cây đoạn. Nó là một mảng mà quan hệ cha-con được mã hóa bằng phép toán trên bit của chỉ số. Tên “cây” mô tả quan hệ phân cấp giữa các ô.

## 12. Truy vấn tổng tiền tố trong Fenwick

Đặt:

\[
prefix(i)=\sum_{j=1}^{i}A[j].
\]

Để tính tổng tiền tố, ta cộng các đoạn được lưu tại từng ô, sau đó chuyển đến chỉ số:

\[
i\leftarrow i-\operatorname{lowbit}(i).
\]

Mã giả:

~~~text
prefixSum(i):
    result = 0
    while i > 0:
        result += bit[i]
        i -= i & -i
    return result
~~~

Các đoạn được lấy không giao nhau và hợp lại đúng thành \([1,i]\). Mỗi bước xóa bit 1 thấp nhất khỏi chỉ số, nên số bước không vượt quá số bit 1 của \(i\), tối đa \(\lfloor\log_2 n\rfloor+1\).

Vì vậy:

\[
T_{\mathrm{prefix}}(n)=O(\log n).
\]

Trường hợp \(i=0\) trả về 0 ngay.

## 13. Truy vấn tổng đoạn bằng hai tổng tiền tố

Với tổng, ta có:

\[
\operatorname{sum}(l,r)=prefix(r)-prefix(l-1).
\]

Mã giả:

~~~text
rangeSum(l, r):
    return prefixSum(r) - prefixSum(l - 1)
~~~

Hai truy vấn tiền tố, mỗi truy vấn \(O(\log n)\), nên:

\[
T_{\mathrm{rangeSum}}(n)=O(\log n).
\]

Đây là ưu điểm của phép cộng: có phép trừ để loại bỏ phần tiền tố \([1,l-1]\). Công thức này tổng quát cho các phép toán có nghịch đảo thích hợp, nhưng không áp dụng trực tiếp cho mọi phép kết hợp như min hoặc max.

## 14. Cập nhật một điểm trong Fenwick

Khi cộng thêm \(\Delta\) vào \(A[i]\), ta phải cập nhật mọi ô Fenwick có đoạn lưu chứa vị trí \(i\). Chỉ số kế tiếp được tính bằng:

\[
i\leftarrow i+\operatorname{lowbit}(i).
\]

Mã giả:

~~~text
add(i, delta):
    while i <= n:
        bit[i] += delta
        i += i & -i
~~~

Mỗi bước bật hoặc chuyển sang một bit có trọng số lớn hơn trong chỉ số tiếp theo. Số bước bị chặn bởi \(O(\log n)\), nên:

\[
T_{\mathrm{update}}(n)=O(\log n).
\]

Nếu cần gán \(A[i]=x\) thay vì cộng thêm, phải biết giá trị cũ để tính:

\[
\Delta=x-A[i].
\]

Sau đó gọi thao tác cập nhật với \(\Delta\) và cập nhật bản sao của \(A[i]\) nếu chương trình cần giữ nó.

## 15. Vì sao các vòng lặp Fenwick có tối đa logarit bước?

Trong truy vấn tiền tố, phép:

\[
i\leftarrow i-\operatorname{lowbit}(i)
\]

loại bỏ bit 1 thấp nhất của \(i\). Một số nguyên dương không vượt \(n\) có tối đa \(\lfloor\log_2 n\rfloor+1\) bit, nên vòng lặp có tối đa \(O(\log n)\) lần.

Trong cập nhật, phép:

\[
i\leftarrow i+\operatorname{lowbit}(i)
\]

đưa chỉ số đến một ô có đoạn lớn hơn và kết thúc khi \(i>n\). Có thể phân tích qua các khối nhị phân: mỗi lần chuyển làm thay đổi phần hậu tố bit và tiến lên một mức phân cấp. Số bước cũng bị chặn bởi \(O(\log n)\).

Ví dụ với \(n=8\), cập nhật tại \(i=3\) đi qua:

\[
3\rightarrow4\rightarrow8
\]

rồi dừng sau khi bước tiếp theo vượt 8. Truy vấn tiền tố tại \(i=7\) đi qua:

\[
7\rightarrow6\rightarrow4\rightarrow0.
\]

Số vòng nhỏ hơn hoặc bằng số bit liên quan trong chỉ số, không phụ thuộc trực tiếp độ dài đoạn được hỏi.

## 16. Xây dựng Fenwick: từng cập nhật và xây dựng tuyến tính

Cách đơn giản nhất để xây dựng Fenwick là bắt đầu từ mảng 0 rồi gọi thao tác cập nhật cho từng phần tử. Mỗi lần cập nhật \(O(\log n)\), nên tổng thời gian:

\[
O(n\log n).
\]

Có thể xây dựng nhanh hơn trong \(O(n)\) bằng cách khởi tạo mỗi ô bằng giá trị phần tử rồi truyền tổng của nút lên nút cha Fenwick:

~~~text
for i = 1 to n:
    bit[i] += A[i]
    parent = i + (i & -i)
    if parent <= n:
        bit[parent] += bit[i]
~~~

Sau khi xử lý \(i\), giá trị tại ô đó đã chứa tổng đoạn tương ứng. Ta cộng nó vào chỉ số cha, nơi có đoạn lớn hơn bao trùm đoạn hiện tại. Duyệt tăng dần bảo đảm các đóng góp từ các đoạn con đã được chuyển trước khi cha được xử lý.

Mỗi chỉ số thực hiện một số phép toán hằng số, nên xây dựng tuyến tính:

\[
T_{\mathrm{build}}(n)=O(n).
\]

Hai cách xây dựng đều đúng; cách gọi lặp cập nhật dễ viết và dễ kiểm tra hơn, còn cách truyền lên cha giảm thời gian xây dựng khi \(n\) lớn.

## 17. So sánh cây đoạn và Fenwick theo số mức

| Tiêu chí | Cây đoạn | Fenwick |
|---|---|---|
| Cấu trúc | Cây nhị phân phân chia các đoạn | Mảng với quan hệ phân cấp theo bit |
| Chiều cao/số bước | \(O(\log n)\) | \(O(\log n)\) vòng lặp |
| Xây dựng tổng quát | \(O(n)\) | \(O(n)\) tuyến tính hoặc \(O(n\log n)\) bằng cập nhật lặp |
| Cập nhật điểm | \(O(\log n)\) | \(O(\log n)\) |
| Tổng đoạn | \(O(\log n)\) | \(O(\log n)\) qua hai tiền tố |
| Bộ nhớ | \(O(n)\), thường cấp phát cỡ \(4n\) hoặc \(2S\) | \(O(n)\), một mảng cỡ \(n+1\) |
| Phép tổng hợp | Nhiều phép kết hợp kết hợp được | Tự nhiên nhất với tổng tiền tố và phép cập nhật phù hợp |
| Lazy range update | Có thể hỗ trợ nhiều dạng nếu thiết kế được thông tin lazy | Cần biến thể riêng, không phải Fenwick cơ bản |
| Truy vấn đoạn tùy ý | Hỗ trợ trực tiếp qua phân rã đoạn | Thường dựa vào hiệu hai tiền tố với phép toán có nghịch đảo |

Cả hai có thời gian logarit cho cập nhật điểm và truy vấn tổng, nhưng Fenwick thường gọn hơn về bộ nhớ và hằng số cho tổng tiền tố. Cây đoạn linh hoạt hơn khi phép kết hợp là min, max, gcd, hoặc một cấu trúc tổng hợp phức tạp.

## 18. Cùng một mức logarit nhưng số thao tác thực tế khác nhau

Ký pháp \(O(\log n)\) bỏ qua hệ số hằng số. Trong cây đoạn, một truy vấn có thể thăm một số nút ở cả hai nhánh biên, thực hiện kiểm tra giao đoạn, kiểm tra bao phủ và kết hợp kết quả. Cập nhật điểm đi qua một đường từ gốc đến lá rồi tính lại các nút cha.

Trong Fenwick, truy vấn tiền tố thường thực hiện một phép cộng và một phép trừ giá trị bit thấp nhất cho mỗi vòng. Cập nhật thực hiện một phép cộng vào ô và một phép cộng giá trị bit thấp nhất vào chỉ số. Cấu trúc mảng liên tiếp cũng giúp truy cập bộ nhớ khá gọn.

Vì vậy, với bài toán tổng đơn giản, Fenwick thường có hằng số nhỏ hơn. Nhưng điều này không phải bảo đảm cho mọi ngôn ngữ hoặc workload; cách bố trí bộ nhớ, kiểu dữ liệu, số phép kết hợp và cài đặt cụ thể có thể thay đổi kết quả.

Không nên kết luận hai cấu trúc có hiệu năng bằng nhau chỉ vì cùng \(O(\log n)\). Cũng không nên kết luận Fenwick luôn nhanh hơn cây đoạn mà không xét phép toán và yêu cầu cập nhật.

## 19. Fenwick phù hợp với phép toán nào?

Fenwick cơ bản được thiết kế tự nhiên cho tổng tiền tố với cập nhật điểm cộng thêm. Phép cộng có các tính chất thuận tiện:

- Kết hợp: nhóm các phần tử theo đoạn không làm đổi tổng.
- Có phần tử đơn vị 0.
- Có phép nghịch đảo trừ để lấy tổng đoạn từ hai tổng tiền tố.

Với các phép toán khác:

- **Tổng:** hỗ trợ tốt cập nhật điểm cộng thêm và truy vấn tổng đoạn.
- **XOR:** có tính nghịch đảo chính nó, nên có thể dùng Fenwick cho cập nhật XOR điểm và truy vấn XOR đoạn theo cách tương tự.
- **Min/max:** truy vấn tiền tố có thể hỗ trợ trong một số mô hình cập nhật đơn điệu, nhưng không thể lấy min đoạn tùy ý bằng cách trừ hai giá trị tiền tố. Cập nhật làm tăng hoặc giảm tùy ý cũng không được Fenwick cơ bản xử lý đơn giản như tổng.
- **GCD:** có thể hỗ trợ một số dạng truy vấn tiền tố hoặc cấu trúc đặc biệt, nhưng không có phép nghịch đảo tương ứng để lấy gcd đoạn từ hai gcd tiền tố.

Nếu cần truy vấn min/max trên đoạn bất kỳ với cập nhật điểm tùy ý, cây đoạn thường là lựa chọn trực tiếp hơn.

## 20. Cây đoạn hỗ trợ phép kết hợp linh hoạt hơn

Với cây đoạn, mỗi nút lưu một giá trị tổng hợp của đoạn. Chỉ cần có phép kết hợp phù hợp và chi phí kết hợp được kiểm soát, ta có thể thay phép cộng bằng:

- min hoặc max.
- GCD hoặc LCM nếu miền giá trị và tràn số được xử lý.
- Cặp \((sum,count)\).
- Ma trận hoặc hàm biến đổi có phép nhân kết hợp.
- Thông tin tiền tố, hậu tố và tổng đoạn lớn nhất cho bài toán dãy con.

Ví dụ, để truy vấn giá trị nhỏ nhất trên đoạn:

\[
tree[v]=\min(tree[left],tree[right]).
\]

Phần tử đơn vị cho đoạn không giao là \(+\infty\). Truy vấn đoạn dùng cùng cấu trúc đệ quy như bài toán tổng, chỉ thay phép cộng bằng min.

Nếu mỗi nút lưu một ma trận kích thước \(d\times d\), phép kết hợp có thể tốn \(O(d^3)\) với nhân ma trận thông thường. Khi đó truy vấn không chỉ là \(O(\log n)\) phép toán hằng số; chi phí thời gian là \(O(d^3\log n)\). Số mức vẫn logarit, nhưng chi phí mỗi mức không còn hằng số theo \(d\).

## 21. Biến thể Fenwick cho cập nhật đoạn và truy vấn điểm

Một Fenwick có thể xử lý cập nhật cộng trên đoạn \([l,r]\) và truy vấn giá trị tại một điểm bằng cách dùng mảng hiệu:

\[
D[1]=A[1],\qquad D[i]=A[i]-A[i-1].
\]

Khi cộng \(\Delta\) vào mọi \(A[i]\) với \(l\le i\le r\), chỉ cần:

\[
D[l]\mathrel{+}=\Delta,\qquad D[r+1]\mathrel{-}=\Delta
\]

nếu \(r+1\le n\).

Giá trị tại điểm \(i\) là tổng tiền tố:

\[
A[i]=\sum_{j=1}^{i}D[j].
\]

Do đó có thể dùng một Fenwick trên mảng hiệu:

- Cập nhật đoạn: hai lần cập nhật điểm, \(O(\log n)\).
- Truy vấn điểm: một truy vấn tiền tố, \(O(\log n)\).

Để hỗ trợ cả cập nhật đoạn và truy vấn tổng đoạn, có thể dùng hai cây Fenwick với công thức tổng tiền tố có trọng số. Đây là một biến thể nâng cao; cần suy ra từ mảng hiệu và không nhầm với Fenwick cơ bản chỉ có một mảng.

## 22. Biến thể cây đoạn: cây lặp và cây đệ quy

Cây đoạn có thể được cài đặt bằng đệ quy với tham số nút và đoạn, hoặc bằng một mảng lặp:

- Cách đệ quy biểu diễn trực tiếp các đoạn và dễ mở rộng lazy propagation.
- Cách lặp đặt lá ở tầng dưới và nút cha tại chỉ số bằng một nửa chỉ số con, thường dùng mảng kích thước \(2S\).

Với cây lặp, cập nhật lá rồi đi lên:

~~~text
update(i, x):
    p = size + i
    tree[p] = x
    while p > 1:
        p = floor(p / 2)
        tree[p] = tree[2 * p] + tree[2 * p + 1]
~~~

Truy vấn đoạn có thể dùng hai con trỏ trái và phải, mỗi vòng dịch chúng lên cha và lấy các nút nằm ngoài phần giao. Số vòng là \(O(\log n)\).

Hai cách cài đặt có cùng bậc thời gian và bộ nhớ. Cách lặp tránh ngăn xếp đệ quy; cách đệ quy thường dễ đọc hơn khi có các đoạn không đều hoặc lazy propagation.

## 23. Xử lý chỉ số và các lỗi biên

Fenwick truyền thống dùng chỉ số từ 1. Nếu dùng chỉ số 0, phép lấy bit thấp nhất tại 0 cho kết quả 0, khiến vòng lặp cập nhật không tiến triển. Vì vậy:

- Chuyển vị trí mảng 0-based \(p\) thành chỉ số Fenwick \(p+1\).
- Khi truy vấn tiền tố gồm \(p\) phần tử đầu trong mảng 0-based, ánh xạ sang chỉ số tương ứng.
- Kiểm tra \(l\le r\), \(1\le l\le n\) và xử lý đoạn rỗng theo quy ước.

Với cây đoạn, cần nhất quán giữa đoạn đóng \([L,R]\) và đoạn nửa mở \([L,R)\). Cả hai quy ước đều dùng được, nhưng công thức chia và điều kiện giao đoạn khác nhau.

Các lỗi thường gặp gồm:

- Dùng nhầm chỉ số 0-based và 1-based.
- Gọi cập nhật Fenwick tại chỉ số 0.
- Quên trừ tổng tiền tố tại \(l-1\) khi truy vấn tổng đoạn.
- Tính sai giá trị bit thấp nhất của chỉ số.
- Dùng phần tử đơn vị sai cho đoạn không giao trong cây đoạn.
- Không cập nhật lại các nút cha sau khi thay lá.
- Chia đoạn sai khiến bỏ sót hoặc đếm hai lần một phần tử.
- Dùng phép nghịch đảo không tồn tại để lấy kết quả đoạn từ hai tiền tố.

## 24. Phân tích bộ nhớ theo cấu trúc

Cây đoạn lưu một giá trị tổng hợp cho mỗi nút. Với \(n\) lá và cây nhị phân đầy đủ, số nút hữu ích là \(2n-1\); cài đặt mảng thường cấp phát tối đa khoảng \(4n\) hoặc \(2S\). Vì vậy bộ nhớ là \(O(n)\).

Fenwick lưu \(n+1\) ô nếu dùng chỉ số từ 1 và dành ô 0 không sử dụng. Bộ nhớ cũng là \(O(n)\), với hệ số thường nhỏ hơn cây đoạn cho bài toán tổng đơn giản.

Nếu mỗi nút lưu nhiều trường, ví dụ tổng, min, max và nhãn lazy, bộ nhớ thực tế tăng theo kích thước bản ghi. Nếu giá trị lưu là số nguyên lớn, chuỗi hoặc ma trận, cần tính dung lượng của từng giá trị chứ không chỉ đếm số nút.

Ngoài mảng dữ liệu và cấu trúc cây, cài đặt đệ quy cây đoạn dùng ngăn xếp có độ sâu \(O(\log n)\). Fenwick thường dùng vòng lặp nên không cần ngăn xếp đệ quy.

## 25. Chọn cây đoạn hay Fenwick?

Có thể dùng các câu hỏi sau:

| Nhu cầu | Cấu trúc thường phù hợp |
|---|---|
| Cập nhật điểm cộng thêm và truy vấn tổng tiền tố | Fenwick |
| Cập nhật điểm và truy vấn tổng đoạn | Fenwick hoặc cây đoạn |
| Truy vấn min/max đoạn tùy ý và cập nhật điểm tùy ý | Cây đoạn |
| Phép kết hợp là một monoid tổng quát | Cây đoạn |
| Cập nhật đoạn với lazy propagation | Cây đoạn |
| Muốn mảng lưu trữ gọn và thao tác tổng đơn giản | Fenwick |
| Cần lưu nhiều thông tin tổng hợp tại mỗi đoạn | Cây đoạn |
| Cần truy vấn đoạn theo phép toán không có nghịch đảo | Thường là cây đoạn |

Đây là hướng lựa chọn ban đầu. Một số biến thể Fenwick có thể xử lý thêm dạng cập nhật hoặc truy vấn; một số cây đoạn chuyên biệt có thể giảm chi phí hoặc bộ nhớ. Hãy bắt đầu từ chính xác các thao tác cần hỗ trợ.

## 26. Quy trình suy ra độ phức tạp từ số mức

Khi gặp một cấu trúc phân cấp hoặc một vòng lặp nhảy chỉ số, hãy làm theo quy trình:

1. **Xác định kích thước đầu vào** \(n\) và miền chỉ số.
2. **Xác định mức cấu trúc.** Mỗi mức biểu diễn đoạn nhỏ hơn, khối lớn hơn hay một phần của biểu diễn nhị phân?
3. **Tìm quy luật giảm hoặc tăng.** Ví dụ đoạn giảm một nửa, hoặc chỉ số thay đổi theo giá trị bit thấp nhất.
4. **Tính số mức tối đa.** Chứng minh nó là \(O(\log n)\) hay một hàm khác.
5. **Đếm số nút/vòng lặp mỗi mức.** Một đường đi có một nút mỗi mức; truy vấn đoạn có một số hằng nút biên mỗi mức.
6. **Tính chi phí cục bộ.** So sánh, cộng, min, cấp phát hoặc kết hợp dữ liệu tốn bao nhiêu?
7. **Cộng qua các mức.** Nếu mỗi mức \(O(1)\) công việc thì tổng \(O(\log n)\); nếu mỗi mức \(O(n)\), kết quả khác.
8. **Đếm tổng số nút lưu trữ.** Chiều cao logarit không đồng nghĩa tổng số nút logarit.
9. **Phân tích riêng từng thao tác.** Xây dựng, cập nhật điểm, cập nhật đoạn và truy vấn có thể có cận khác nhau.
10. **Nêu giả định và trường hợp xấu nhất.** Phân biệt worst-case, expected và amortized khi cấu trúc có thao tác mở rộng hoặc ngẫu nhiên.

## 27. Những lỗi thường gặp

- **Nhầm chiều cao với tổng số nút.** Cây đoạn có chiều cao \(O(\log n)\) nhưng lưu \(O(n)\) nút.
- **Cho rằng mọi thao tác trên cây đoạn đều \(O(\log n)\).** Xây dựng toàn bộ cây là \(O(n)\); một số thao tác mở rộng có thể có chi phí khác.
- **Không đếm số nút được thăm mỗi mức.** Truy vấn đoạn cần lập luận về hai biên và các đoạn chuẩn.
- **Coi Fenwick là cây nhị phân có hai con tường minh.** Quan hệ của nó được mã hóa qua chỉ số và bit thấp nhất.
- **Nghĩ mọi phép toán đều dùng được với Fenwick cơ bản.** Min/max đoạn tùy ý không thể lấy bằng hiệu hai tiền tố như tổng.
- **Nhầm số vòng Fenwick với kích thước đoạn.** Số vòng phụ thuộc số bit của chỉ số, không phải số phần tử trong đoạn.
- **Xây Fenwick bằng \(n\) lần cập nhật nhưng ghi độ phức tạp \(O(n)\).** Cách đó tốn \(O(n\log n)\); cần dùng thuật toán truyền lên cha để đạt \(O(n)\).
- **Bỏ qua chi phí phép kết hợp.** Nếu mỗi nút lưu ma trận hoặc cấu trúc lớn, chi phí một mức không còn \(O(1)\).
- **Dùng chỉ số Fenwick bằng 0.** Giá trị bit thấp nhất tại 0 bằng 0, vòng cập nhật có thể không tiến triển.
- **Quên tính bộ nhớ.** Cả hai cấu trúc dùng \(O(n)\), nhưng hệ số và số trường lưu ở mỗi nút khác nhau.
- **Kết luận Fenwick luôn nhanh hơn.** Hằng số thực tế phụ thuộc thao tác, phép tổng hợp, cài đặt và đặc tính dữ liệu.

## 28. Tự kiểm tra

**Câu 1.** Vì sao cập nhật một điểm trong cây đoạn có thời gian \(O(\log n)\)?

**Đáp án:** Chỉ các nút trên đường từ gốc đến lá chứa điểm đó cần thay đổi. Đường này có chiều dài bằng chiều cao cây, \(O(\log n)\), và mỗi nút cần công việc hằng số.

**Câu 2.** Vì sao truy vấn tổng đoạn trong cây đoạn chỉ thăm \(O(\log n)\) nút?

**Đáp án:** Ở mỗi mức chỉ có tối đa hai đoạn biên bị chia tiếp; các đoạn nằm trọn trong truy vấn được lấy ngay, còn đoạn ngoài bị bỏ qua. Số nút chuẩn và nút biên do đó tỷ lệ với chiều cao.

**Câu 3.** Giá trị bit thấp nhất của chỉ số 12 là bao nhiêu và vì sao?

**Đáp án:** \(12\) có nhị phân \(1100_2\); bit 1 thấp nhất có trọng số 4, nên giá trị bit thấp nhất là 4.

**Câu 4.** Truy vấn tổng đoạn \([l,r]\) bằng Fenwick được tính thế nào?

**Đáp án:** Lấy tổng tiền tố tại \(r\) trừ tổng tiền tố tại \(l-1\), vì tổng tiền tố thứ nhất chứa cả đoạn cần tìm và phần tiền tố trước \(l\).

**Câu 5.** Vì sao Fenwick cơ bản không thể lấy min đoạn tùy ý bằng hiệu hai min tiền tố?

**Đáp án:** Phép min không có phép nghịch đảo để loại bỏ phần tiền tố chung. Cây đoạn có thể kết hợp min trên các đoạn chuẩn nên phù hợp hơn.

**Câu 6.** Xây Fenwick bằng cách gọi cập nhật cho từng phần tử tốn bao nhiêu thời gian?

**Đáp án:** Mỗi cập nhật \(O(\log n)\), gọi \(n\) lần tốn \(O(n\log n)\). Có thể xây dựng tuyến tính \(O(n)\) bằng cách truyền tổng mỗi ô lên chỉ số cha Fenwick.

---

Cây đoạn và Fenwick cùng khai thác cấu trúc theo mức để tránh duyệt toàn bộ dãy trong mỗi thao tác. Cây đoạn phân chia miền thành các đoạn lồng nhau, còn Fenwick gom các đoạn tiền tố theo bit thấp nhất của chỉ số. Cả hai thường có cập nhật điểm và truy vấn tổng trong \(O(\log n)\), nhưng khác nhau về số nút, cách truy vấn, phép toán hỗ trợ và khả năng cập nhật đoạn. Khi phân tích, hãy chứng minh số mức, đếm công việc ở mỗi mức, cộng chi phí phép kết hợp và tính riêng bộ nhớ; từ đó chọn cấu trúc phù hợp với đúng tập thao tác cần thực hiện.
