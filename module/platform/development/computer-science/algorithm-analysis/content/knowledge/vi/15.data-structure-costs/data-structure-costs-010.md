# Cây đoạn và Fenwick theo số mức cấu trúc

Cây đoạn (segment tree) và cây Fenwick (Fenwick tree, còn gọi là Binary Indexed Tree) đều hỗ trợ truy vấn và cập nhật trên một dãy phần tử trong thời gian logarithm. Lý do cốt lõi là mỗi thao tác chỉ cần đi qua một số mức tỷ lệ với chiều cao của cấu trúc, thay vì duyệt toàn bộ dãy.

Tuy cùng có cận \(O(\log n)\), hai cấu trúc tổ chức thông tin theo cách khác nhau. Cây đoạn chia dãy thành các đoạn lồng nhau và lưu kết quả tổng hợp ở từng nút. Fenwick chia các tiền tố thành những khối có kích thước liên quan đến bit thấp nhất đang bật của chỉ số. Hiểu số mức và số nút được chạm ở mỗi mức giúp ta chứng minh chi phí, so sánh bộ nhớ và chọn cấu trúc phù hợp với loại truy vấn.

Sau bài học, người học có thể:

- Liên hệ chiều cao cây đoạn với số phần tử \(n\).
- Giải thích vì sao cập nhật điểm và truy vấn đoạn trên cây đoạn tốn \(O(\log n)\).
- Dùng phép toán bit để giải thích số bước của truy vấn tiền tố và cập nhật trên Fenwick.
- So sánh thời gian xây dựng, thời gian thao tác và bộ nhớ của hai cấu trúc.
- Chọn cấu trúc dựa trên phép toán cần hỗ trợ và các ràng buộc của bài toán.

## 1. Số mức cấu trúc và quy mô đầu vào

Với một dãy có \(n\) phần tử, duyệt tuần tự thường cần \(n\) thao tác. Một cấu trúc phân cấp có thể giảm số phần tử phải xem xét bằng cách lưu thông tin tổng hợp ở các nhóm hoặc đoạn.

Nếu mỗi mức chia một nhóm thành hai nhóm con, sau \(h\) mức ta có tối đa \(2^h\) nhóm. Để phân biệt được \(n\) vị trí, cần số mức xấp xỉ:

\[
H=\lceil\log_2 n\rceil.
\]

Ta dùng \(H\) để chỉ chiều cao tính theo số cạnh từ gốc đến lá; một đường đi tính cả nút gốc và nút lá có \(H+1\) nút. Với \(n=1\), chiều cao là 0 và một đường đi chỉ có một nút.

Một thao tác chạm số nút hằng số trên mỗi mức sẽ có chi phí \(O(H)=O(\log n)\). Cần phân biệt hai đại lượng:

- **Số mức** quyết định số bước trên một đường đi hoặc số vòng lặp theo chỉ số bit.
- **Tổng số nút** quyết định lượng bộ nhớ cần cấp phát; một cây nhị phân đầy đủ có thể có số nút tỷ lệ với \(n\), dù chiều cao chỉ là \(O(\log n)\).

## 2. Cây đoạn lưu thông tin theo các đoạn

Cây đoạn biểu diễn dãy bằng một cây nhị phân. Mỗi nút quản lý một đoạn liên tiếp \([l,r]\). Nút lá đại diện cho một phần tử; nút trong đại diện cho hợp của hai đoạn con. Giá trị ở nút thường là kết quả gộp giá trị của hai con, chẳng hạn tổng, giá trị nhỏ nhất, lớn nhất hoặc ước chung lớn nhất.

Với một đoạn \([l,r]\), điểm giữa được chọn là:

\[
m=\left\lfloor\frac{l+r}{2}\right\rfloor.
\]

Hai con quản lý \([l,m]\) và \([m+1,r]\). Việc chia đôi tiếp tục cho đến khi mỗi đoạn chỉ còn một phần tử.

Ví dụ cấu trúc với 8 phần tử, các nút lá tương ứng từng vị trí:

    [1,8]
    ├── [1,4]
    │   ├── [1,2]
    │   │   ├── [1,1]
    │   │   └── [2,2]
    │   └── [3,4]
    │       ├── [3,3]
    │       └── [4,4]
    └── [5,8]
        ├── [5,6]
        │   ├── [5,5]
        │   └── [6,6]
        └── [7,8]
            ├── [7,7]
            └── [8,8]

Nếu số phần tử không phải lũy thừa của hai, cây vẫn có chiều cao \(\lceil\log_2 n\rceil\). Cách cài đặt đệ quy thường cấp mảng khoảng \(4n\) nút để đơn giản hóa chỉ số. Cách cài đặt lặp có thể làm đầy lá đến lũy thừa hai tiếp theo \(P=2^{\lceil\log_2 n\rceil}\), khi đó có \(2P\) vị trí mảng cho cách đánh số gốc tại 1. Vì \(n\le P<2n\) khi \(n>1\), cả hai cách đều dùng \(O(n)\) bộ nhớ.

## 3. Vì sao thao tác trên cây đoạn có chi phí logarithm?

### Cập nhật một phần tử

Khi thay đổi giá trị tại vị trí \(p\), chỉ những nút quản lý các đoạn chứa \(p\) cần được tính lại. Từ gốc, mỗi mức chọn đúng một con có chứa \(p\), cho đến lá \(p\).

Nếu chiều cao là \(H\), đường đi có \(H+1\) nút. Mỗi nút chỉ cần kết hợp kết quả của hai con trong thời gian hằng số, nên:

\[
T_{\mathrm{update}}(n)=O(H)=O(\log n).
\]

Ví dụ, với \(n=13\), cây có chiều cao \(\lceil\log_2 13\rceil=4\). Một cập nhật điểm đi qua tối đa 5 nút nếu tính cả gốc và lá.

### Truy vấn một đoạn

Để truy vấn đoạn \([L,R]\), ta đi từ gốc và xét quan hệ giữa đoạn nút \([l,r]\) với đoạn cần hỏi:

- Nếu hai đoạn không giao nhau, bỏ qua nút.
- Nếu \([l,r]\) nằm hoàn toàn trong \([L,R]\), dùng trực tiếp giá trị đã lưu ở nút.
- Nếu chỉ giao một phần, tiếp tục xét hai con.

Chỉ các nút gần hai biên \(L\) và \(R\) cần tiếp tục chia. Ở mỗi mức, số đoạn biên cần mở rộng bị chặn bởi một hằng số; các đoạn nằm trọn trong vùng truy vấn được lấy nguyên nút và không cần đi sâu hơn. Do đó số nút được thăm là \(O(H)\), và:

\[
T_{\mathrm{query}}(n)=O(\log n).
\]

Đây là điểm quan trọng của cây đoạn: truy vấn một đoạn liên tiếp được phân rã thành \(O(\log n)\) đoạn chuẩn đã lưu trong cây. Không cần ghé mọi lá thuộc đoạn truy vấn.

### Xây dựng cây

Ta có thể xây cây bằng cách đặt dữ liệu ở lá rồi tính các nút cha từ dưới lên. Mỗi nút được tính một lần, và tổng số nút là \(O(n)\). Vì thế:

\[
T_{\mathrm{build}}(n)=O(n),\qquad S(n)=O(n).
\]

Nếu xây bằng cách gọi cập nhật điểm \(n\) lần, chi phí có thể là \(O(n\log n)\). Cách xây từ dưới lên tận dụng việc mọi lá và quan hệ cha-con đã biết, nên chỉ cần một lượt qua số nút tuyến tính.

## 4. Cây Fenwick gom tiền tố thành các khối

Fenwick tree lưu một phần tổng hợp của dãy trong mảng một chiều. Với cách đánh số từ 1, phần tử bit[i] quản lý một khối kết thúc tại vị trí \(i\), có độ dài bằng giá trị của bit 1 thấp nhất trong biểu diễn nhị phân của \(i\).

Định nghĩa:

\[
\operatorname{lowbit}(i)=i\ \&\ (-i).
\]

Trong đó & là phép AND trên biểu diễn nhị phân. Phép trừ hai bù làm cho phép AND giữ lại bit 1 thấp nhất của \(i\).

Ví dụ:

| \(i\) | Nhị phân | \(\operatorname{lowbit}(i)\) | Đoạn được quản lý |
|---:|---:|---:|---|
| 1 | 0001 | 1 | [1,1] |
| 2 | 0010 | 2 | [1,2] |
| 3 | 0011 | 1 | [3,3] |
| 4 | 0100 | 4 | [1,4] |
| 5 | 0101 | 1 | [5,5] |
| 6 | 0110 | 2 | [5,6] |
| 7 | 0111 | 1 | [7,7] |
| 8 | 1000 | 8 | [1,8] |

Với chỉ số \(i\), khối của bit[i] là:

\[
[i-\operatorname{lowbit}(i)+1,\ i].
\]

Các khối này được bố trí sao cho có thể ghép thành tiền tố \([1,r]\) bằng cách liên tiếp lấy khối kết thúc tại chỉ số hiện tại rồi lùi về đầu khối vừa lấy.

## 5. Truy vấn tiền tố Fenwick: số bước theo bit 1

Để tính tổng tiền tố \(P(r)=a_1+a_2+\cdots+a_r\), ta đọc bit[r], sau đó lùi chỉ số:

\[
r\leftarrow r-\operatorname{lowbit}(r).
\]

Lặp đến khi chỉ số bằng 0. Mỗi lần lùi loại bỏ bit 1 thấp nhất đang bật trong biểu diễn nhị phân của chỉ số. Vì vậy, số lần lặp đúng bằng số bit 1 của \(r\), tức \(\operatorname{popcount}(r)\).

Số bit của một số nguyên dương \(r\) không vượt quá \(\lfloor\log_2 r\rfloor+1\), nên:

\[
T_{\mathrm{prefix}}(n)=O(\log n).
\]

Ví dụ, \(r=13\) có biểu diễn nhị phân \(1101_2\):

    r = 13  (1101)  -> đọc bit[13], lùi 1
    r = 12  (1100)  -> đọc bit[12], lùi 4
    r =  8  (1000)  -> đọc bit[8],  lùi 8
    r =  0           -> dừng

Chỉ có 3 khối được đọc, tương ứng với 3 bit 1 của 13. Tổng tiền tố được tính bằng tổng của ba khối rời nhau, không cần duyệt 13 phần tử.

## 6. Cập nhật điểm Fenwick: nhảy qua các khối chứa vị trí

Khi cộng thêm \(\Delta\) vào phần tử \(a_p\), mọi khối Fenwick chứa vị trí \(p\) phải được cập nhật. Bắt đầu từ \(i=p\), ta cập nhật bit[i] rồi nhảy:

\[
i\leftarrow i+\operatorname{lowbit}(i).
\]

Chỉ số mới là đầu mối của khối cha kế tiếp bao phủ vị trí \(p\). Các chỉ số tăng dần; mỗi bước chuyển sang một khối lớn hơn trong phân cấp nhị phân. Số bước bị chặn bởi số bit của \(n\), do đó:

\[
T_{\mathrm{update}}(n)=O(\log n).
\]

Ví dụ, với \(p=5\), các chỉ số được cập nhật khi \(n=13\) là:

    5 -> 6 -> 8 -> 16 (vượt n, dừng)

Ta chỉ chạm bit[5], bit[6] và bit[8]. Một lần cập nhật không quét lại toàn bộ dãy.

Với phép cộng, cập nhật điểm được thực hiện bằng cách cộng \(\Delta\) vào các khối liên quan. Nếu cần gán \(a_p\) thành giá trị mới, trước tiên tính \(\Delta=a_p^{\mathrm{new}}-a_p^{\mathrm{old}}\), rồi thực hiện cập nhật cộng này.

## 7. Truy vấn đoạn và xây dựng Fenwick

### Tổng trên đoạn

Fenwick trực tiếp tính tổng tiền tố. Với phép cộng, tổng trên đoạn \([L,R]\) được tính bằng hiệu hai tiền tố:

\[
\operatorname{sum}(L,R)=P(R)-P(L-1).
\]

Mỗi tiền tố cần \(O(\log n)\) bước, nên truy vấn đoạn cần tối đa hai lần duyệt:

\[
T_{\mathrm{range}}(n)=O(\log n)+O(\log n)=O(\log n).
\]

### Xây dựng tuyến tính

Có thể xây Fenwick trong \(O(n)\) bằng cách khởi tạo mỗi ô với giá trị phần tử tương ứng rồi truyền phần tổng hợp sang nút cha:

    for i = 1 .. n:
        bit[i] += a[i]
        parent = i + lowbit(i)
        if parent <= n:
            bit[parent] += bit[i]

Khi đến lượt \(i\), bit[i] đã nhận đóng góp từ các khối con được xử lý trước đó. Ta truyền toàn bộ phần tổng hợp này lên cha một lần. Mỗi chỉ số được xử lý một lần và mỗi chỉ số thực hiện tối đa một lần truyền, vì vậy tổng thời gian là \(O(n)\).

Nếu xây Fenwick bằng cách gọi cập nhật cho từng phần tử, cận đơn giản là \(O(n\log n)\). Xây dựng tuyến tính giảm chi phí khởi tạo khi cần nạp toàn bộ dãy ban đầu.

Fenwick dùng mảng \(n+1\) phần tử theo quy ước đánh số từ 1, nên bộ nhớ là \(O(n)\).

## 8. So sánh chi phí theo số mức

Giả sử các phép gộp hoặc phép cộng có chi phí hằng số và chỉ xét thao tác điểm, tổng đoạn:

| Thao tác | Cây đoạn | Fenwick |
|---|---:|---:|
| Xây dựng từ dãy | \(O(n)\) | \(O(n)\) với cách xây tuyến tính |
| Cập nhật một điểm | \(O(\log n)\) | \(O(\log n)\) |
| Truy vấn tổng đoạn | \(O(\log n)\) | \(O(\log n)\), bằng hai tổng tiền tố |
| Truy vấn một đoạn điểm | \(O(\log n)\) theo đường đi chuẩn | Không cần cấu trúc cho một phần tử nếu đọc trực tiếp mảng gốc |
| Bộ nhớ | \(O(n)\), thường cấp khoảng \(4n\) hoặc \(2P\) ô | \(O(n)\), thường \(n+1\) ô |

Hai cấu trúc có cùng bậc tiệm cận cho các thao tác phổ biến, nhưng số phép toán, số ô nhớ, cách cài đặt và loại phép gộp hỗ trợ khác nhau. Bậc \(O(\log n)\) không cho biết thời gian chạy chính xác; hằng số, truy cập bộ nhớ và chi phí lời gọi hàm vẫn có thể ảnh hưởng đến hiệu năng thực tế.

## 9. Chọn cấu trúc theo phép toán cần hỗ trợ

### Khi cây đoạn phù hợp

Cây đoạn là lựa chọn linh hoạt khi cần truy vấn một phép gộp trên đoạn bất kỳ, với phép gộp có tính kết hợp. Ví dụ:

- Tổng, min, max hoặc gcd trên đoạn.
- Cập nhật một điểm rồi truy vấn một đoạn.
- Cập nhật cả đoạn bằng lazy propagation, chẳng hạn cộng một giá trị vào mọi phần tử của đoạn và truy vấn tổng.
- Các bài toán cần lưu thêm thông tin ở nút, miễn là có thể kết hợp thông tin hai con trong thời gian phù hợp.

Phép gộp kết hợp nghĩa là:

\[
(x\circ y)\circ z=x\circ(y\circ z).
\]

Tính kết hợp cho phép chia một đoạn thành các đoạn con rồi gộp kết quả mà không phụ thuộc cách đặt ngoặc. Với lazy propagation, cập nhật đoạn có thể được áp dụng cho nút đại diện cả đoạn và đẩy thông tin xuống con khi cần; nhiều thao tác đoạn chuẩn vẫn có chi phí \(O(\log n)\), nhưng phải thiết kế đúng quy tắc cập nhật và giá trị lười.

### Khi Fenwick phù hợp

Fenwick thường gọn và đơn giản hơn khi bài toán chủ yếu cần:

- Cộng một lượng vào một phần tử.
- Tính tổng tiền tố.
- Tính tổng đoạn bằng hiệu hai tiền tố.
- Đếm số phần tử thỏa điều kiện trong một tiền tố hoặc tìm vị trí theo tổng tích lũy khi các giá trị không âm và có điều kiện phù hợp.

Với tổng, phép trừ hai tiền tố cho phép khôi phục tổng đoạn. Cách này dựa vào khả năng lấy hiệu của phép cộng. Fenwick cũng có thể được mở rộng cho một số phép toán khác, nhưng không phải mọi phép gộp của cây đoạn đều có thể chuyển trực tiếp thành hiệu hai tiền tố. Chẳng hạn, với min trên đoạn tùy ý, không thể lấy hiệu hai giá trị min tiền tố để thu được min đoạn.

## 10. Mở rộng Fenwick cho cập nhật đoạn

Fenwick cơ bản hỗ trợ cập nhật điểm và truy vấn tổng tiền tố. Một kỹ thuật biến đổi dùng mảng hiệu cho phép cập nhật đoạn và truy vấn điểm:

- Muốn cộng \(v\) cho mọi phần tử trong \([L,R]\), cộng \(v\) vào vị trí \(L\) của mảng hiệu và cộng \(-v\) vào vị trí \(R+1\).
- Giá trị tại vị trí \(p\) bằng tổng tiền tố của mảng hiệu đến \(p\).

Mỗi thay đổi ở hai đầu mút cần hai cập nhật Fenwick, còn truy vấn điểm cần một tổng tiền tố; tất cả đều là \(O(\log n)\).

Để vừa cập nhật cộng trên đoạn vừa truy vấn tổng trên đoạn, có thể dùng hai cây Fenwick. Nếu \(D\) là mảng hiệu, tổng tiền tố của dãy gốc được viết thành tổ hợp của hai tổng tiền tố có trọng số:

\[
P(x)=x\sum_{i=1}^{x}D_i-\sum_{i=1}^{x}(i-1)D_i.
\]

Ta duy trì hai cấu trúc để tính hai tổng ở vế phải. Mỗi cập nhật đoạn thực hiện số cập nhật hằng lần trên hai cây, và mỗi truy vấn đoạn dùng hiệu hai giá trị tiền tố. Vì mỗi thao tác cơ sở là \(O(\log n)\), các thao tác mở rộng vẫn có chi phí \(O(\log n)\), với hằng số lớn hơn Fenwick đơn.

Đây là một ví dụ cho thấy số mức vẫn quyết định bậc tiệm cận, nhưng số cấu trúc và số lần truy cập trong mỗi mức ảnh hưởng đến hằng số thực tế.

## 11. Ví dụ tổng hợp: dãy 13 phần tử

Giả sử cần duy trì một dãy \(a_1,\ldots,a_{13}\), hỗ trợ cộng \(5\) vào phần tử thứ 5 và truy vấn tổng đoạn \([4,13]\).

**Với Fenwick:**

1. Cập nhật vị trí 5: các ô được chạm là 5, 6 và 8 vì đường nhảy là \(5\rightarrow6\rightarrow8\rightarrow16\), dừng khi chỉ số vượt 13.
2. Tính \(P(13)\): đọc các ô 13, 12 và 8 vì chuỗi lùi là \(13\rightarrow12\rightarrow8\rightarrow0\).
3. Tính \(P(3)\): đọc các ô 3 và 2 vì chuỗi lùi là \(3\rightarrow2\rightarrow0\).
4. Lấy \(P(13)-P(3)\) để có tổng đoạn \([4,13]\).

**Với cây đoạn:**

1. Cập nhật lá thứ 5 rồi tính lại các nút cha trên đường từ lá lên gốc. Chiều cao là \(\lceil\log_2 13\rceil=4\).
2. Truy vấn \([4,13]\): cây phân rã đoạn này thành một số đoạn chuẩn rời nhau, mỗi đoạn lấy trực tiếp giá trị đã lưu tại nút tương ứng. Các đường biên chỉ đi qua số mức logarithm.

Trong cả hai trường hợp, thao tác không phụ thuộc tuyến tính vào 13 phần tử; khi \(n\) tăng, số bước tăng theo \(\log n\). Ví dụ này cũng cho thấy Fenwick thao tác bằng các chỉ số bit, còn cây đoạn thao tác bằng quan hệ cha-con của các đoạn.

## 12. Những nhầm lẫn thường gặp

**Nhầm số mức với tổng số nút.** Cây có chiều cao \(O(\log n)\) vẫn có thể cần \(O(n)\) bộ nhớ. Mỗi mức có thể chứa nhiều nút.

**Cho rằng một thao tác cây đoạn chỉ chạm một nút.** Cập nhật điểm phải tính lại các nút cha trên đường lên gốc; truy vấn đoạn có thể chạm nhiều nút chuẩn. Số nút là \(O(\log n)\), không phải \(O(1)\).

**Đếm truy vấn Fenwick bằng chỉ số tiền tố.** Truy vấn \(P(r)\) không đọc mọi vị trí từ 1 đến \(r\). Nó đọc các khối theo chuỗi \(r\leftarrow r-\operatorname{lowbit}(r)\), tối đa \(O(\log n)\) khối.

**Quên rằng Fenwick đánh số từ 1.** Với chỉ số 0, công thức lowbit(0) bằng 0 và vòng cập nhật có thể không tiến triển. Cần chuyển vị trí dữ liệu sang chỉ số 1 hoặc điều chỉnh cài đặt một cách nhất quán.

**Khẳng định mọi phép toán đều dùng được với Fenwick.** Fenwick rất thuận tiện cho tổng và một số phép toán có tính chất phù hợp. Truy vấn min/max đoạn tùy ý hoặc thông tin phức tạp thường cần cây đoạn.

**Xây dựng bằng cập nhật nhưng báo \(O(n)\).** Gọi cập nhật \(n\) lần cho cận \(O(n\log n)\). Muốn đạt \(O(n)\), cần dùng thuật toán xây dựng tuyến tính hoặc cách xây từ dưới lên.

**Coi \(O(\log n)\) có nghĩa thời gian thực thi bằng nhau.** Cây đoạn có thể dùng nhiều ô nhớ hơn và phải kết hợp nút; Fenwick thường truy cập mảng gọn hơn. Bậc tiệm cận giống nhau không bảo đảm hằng số và hiệu năng thực nghiệm giống nhau.

## 13. Quy trình phân tích chi phí theo mức

Khi phân tích một cấu trúc dữ liệu phân cấp, hãy trả lời lần lượt:

1. Một mức chia hoặc gom dữ liệu như thế nào?
2. Sau bao nhiêu mức thì một phần tử hoặc một khối nhỏ nhất được xác định?
3. Một thao tác đi theo một đường, nhiều đường biên hay một chuỗi chỉ số bit?
4. Mỗi mức có bao nhiêu nút hoặc ô được thăm?
5. Công việc tại mỗi nút có chi phí hằng số hay phụ thuộc kích thước đoạn?
6. Tổng số nút hoặc ô cần lưu là bao nhiêu?
7. Phép gộp có đáp ứng yêu cầu của truy vấn và cập nhật hay không?
8. Cách xây dựng là xử lý từng phần tử bằng thao tác cập nhật hay xây toàn bộ từ dưới lên?

Sau đó lập biểu thức:

\[
T(n)=\text{số mức}\times
\text{số thao tác mỗi mức}\times
\text{chi phí mỗi thao tác}.
\]

Đây là cách nhìn khái quát. Với Fenwick, số bước được chứng minh từ chuỗi lowbit; với cây đoạn, số bước được chứng minh từ chiều cao và số nút biên ở mỗi mức.

## 14. Bài tập tự kiểm tra

### Bài 1. Chiều cao cây đoạn

Một dãy có \(n=1000\) phần tử. Cây đoạn chia đôi các đoạn cho đến khi mỗi lá chứa một phần tử. Hãy tính chiều cao tối đa theo số cạnh và số nút tối đa trên một đường đi từ gốc đến lá.

**Gợi ý:** Dùng \(H=\lceil\log_2 n\rceil\). Đường đi tính cả gốc và lá có \(H+1\) nút.

### Bài 2. Đếm bước truy vấn Fenwick

Một truy vấn tổng tiền tố bắt đầu tại \(r=13\). Hãy viết chuỗi chỉ số được đọc và giải thích vì sao số bước bằng số bit 1 trong biểu diễn nhị phân của 13.

**Gợi ý:** Lặp phép trừ lowbit(r) cho đến khi chỉ số bằng 0.

### Bài 3. Đếm bước cập nhật Fenwick

Với \(n=13\), cập nhật điểm tại \(p=5\). Những ô Fenwick nào được cập nhật? Nếu \(n\) tăng lên rất lớn, vì sao số ô được chạm chỉ tăng theo logarithm?

**Gợi ý:** Bắt đầu từ 5 và lặp phép cộng lowbit(i) cho đến khi vượt n.

### Bài 4. So sánh xây dựng

Một chương trình xây Fenwick bằng cách gọi cập nhật điểm cho từng phần tử. Hãy nêu cận thời gian đơn giản. Vì sao thuật toán xây dựng tuyến tính có thể giảm cận xuống \(O(n)\)?

**Gợi ý:** So sánh \(n\) lần cập nhật, mỗi lần \(O(\log n)\), với cách truyền kết quả lên cha đúng một lần cho mỗi chỉ số.

### Bài 5. Chọn cấu trúc

Một hệ thống cần cập nhật một phần tử và truy vấn giá trị nhỏ nhất trên đoạn bất kỳ. Cây Fenwick tổng tiền tố có đủ để giải quyết trực tiếp không? Nên chọn cấu trúc nào và vì sao?

**Gợi ý:** Hiệu hai tổng tiền tố cho phép lấy tổng đoạn, nhưng không có phép trừ tương tự để lấy min đoạn. Cây đoạn hỗ trợ phép gộp min trên các đoạn chuẩn.

## 15. Kết luận

Cây đoạn và Fenwick đạt thời gian logarithm vì thao tác được tổ chức theo số mức. Cây đoạn có chiều cao \(\lceil\log_2 n\rceil\), và cập nhật điểm hoặc truy vấn đoạn chỉ cần xử lý một số nút tỷ lệ với chiều cao. Fenwick dùng lowbit để chia tiền tố thành các khối; truy vấn lùi theo bit 1 và cập nhật nhảy qua các khối cha, nên mỗi thao tác chạm \(O(\log n)\) ô.

Cả hai cấu trúc dùng \(O(n)\) bộ nhớ và có thể được xây dựng trong \(O(n)\). Fenwick thường gọn cho tổng tiền tố và cập nhật điểm; cây đoạn linh hoạt hơn với nhiều phép gộp và truy vấn đoạn. Khi chọn cấu trúc, hãy xét cả số mức, số ô được chạm, phép toán cần hỗ trợ và cách xây dựng, thay vì chỉ nhìn một ký hiệu \(O(\log n)\).
