# Kết hợp LCP với RMQ để so sánh các đoạn chuỗi

## 1. Từ so từng ký tự đến truy vấn phần đầu chung

Cho chuỗi S cố định và nhiều truy vấn chọn hai đoạn của S. Cần biết:

- Hai đoạn có bằng nhau không?
- Đoạn nào nhỏ hơn theo thứ tự từ điển?
- Hai đoạn có bao nhiêu ký tự đầu giống nhau?

Ví dụ:

~~~text
S = banana
~~~

Hai đoạn \([1,4)\) và \([3,6)\) đều là `ana`. So trực tiếp mất ba phép so ký tự. Với các đoạn dài và rất nhiều truy vấn, việc đọc lại phần đầu giống nhau có thể chiếm phần lớn thời gian.

Một quan sát đơn giản:

> Khi biết độ dài phần đầu chung, chỉ còn phải xét độ dài hai đoạn hoặc một cặp ký tự khác nhau đầu tiên.

Suffix array sắp xếp các hậu tố. Mảng LCP ghi phần đầu chung của những hậu tố kề nhau. RMQ lấy giá trị nhỏ nhất trên một khoảng LCP, từ đó suy ra phần đầu chung của hai hậu tố bất kỳ.

Kết hợp ba cấu trúc cho phép trả lời truy vấn so đoạn trong \(O(1)\) sau tiền xử lý thích hợp. Cách này so nội dung chính xác, không có va chạm hash.

Bài tập trung vào mối nối giữa các cấu trúc: định nghĩa LCP, chọn đúng khoảng RMQ, giới hạn theo độ dài đoạn và xử lý các biên rỗng.

## 2. Quy ước chuỗi, đoạn và thứ tự từ điển

Trong bài:

- S có n phần tử.
- Chỉ số bắt đầu từ 0.
- Đoạn \([l,r)\) chứa các vị trí l đến r-1.
- Điều kiện hợp lệ: \(0\le l\le r\le n\).
- Độ dài đoạn là r-l.
- Đoạn \([l,l)\) là chuỗi rỗng.
- Chương trình minh họa dùng byte ASCII in được, kể cả dấu cách.

Hai chuỗi được so theo thứ tự từ điển:

1. Tìm vị trí khác nhau đầu tiên.
2. Chuỗi có phần tử nhỏ hơn tại đó là chuỗi nhỏ hơn.
3. Nếu một chuỗi là tiền tố của chuỗi còn lại, chuỗi ngắn hơn nhỏ hơn.
4. Hai chuỗi bằng nhau khi cùng độ dài và mọi phần tử bằng nhau.

Trong chương trình, thứ tự ký tự là thứ tự mã byte không dấu. Với ASCII, đó là thứ tự mã ASCII. Không tự chuyển hoa/thường hoặc bỏ dấu cách.

### 2.1. Byte và ký tự hiển thị

`std::string` lưu các phần tử char. Nếu dùng dữ liệu UTF-8, chỉ số trong cách cài này là chỉ số byte, không tự là chỉ số mã Unicode hoặc ký tự hiển thị.

Nếu đề cho dãy số hoặc các ký hiệu khác, có thể xây suffix array trên dãy đã mã hóa, với điều kiện phép mã hóa giữ đúng phép bằng và thứ tự mà đề yêu cầu.

Phép nén ký hiệu theo thứ tự gặp đầu tiên chỉ giữ bằng nhau, chưa chắc giữ thứ tự từ điển.

### 2.2. Một quy ước nội bộ duy nhất

Nếu đề cho đoạn đóng 1-based \([L,R]\), chuyển thành:

\[
[L-1,R)_{\text{0-based}}.
\]

Sau đó giữ quy ước nửa mở trong mọi hàm. Không vừa dùng r-l vừa dùng r-l+1 cho cùng loại đoạn.

Các công thức RMQ ở bài này cũng dùng khoảng nửa mở. Việc ghi rõ đầu nào được lấy giúp tránh lỗi bỏ hoặc thêm một LCP ở biên.

## 3. Suffix array và mảng hạng ngược

Hậu tố bắt đầu tại i là:

\[
S[i,n).
\]

Suffix array SA chứa các vị trí 0 đến n-1, sao cho:

\[
S[SA[0],n)
<
S[SA[1],n)
<
\cdots
<
S[SA[n-1],n).
\]

Đây là n hậu tố **không rỗng**. Hậu tố rỗng tại n không được đưa vào SA trong bài.

Mảng hạng ngược rank thỏa:

\[
\operatorname{rank}[SA[k]]=k.
\]

Do đó:

- SA đổi từ thứ tự từ điển sang vị trí trong chuỗi.
- rank đổi từ vị trí trong chuỗi sang thứ tự từ điển.

### 3.1. Ví dụ banana

~~~text
S = banana
~~~

| Hạng k | SA[k] | Hậu tố |
|---|---:|---|
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

Vì thế:

\[
SA=[5,3,1,0,4,2],
\]

\[
\operatorname{rank}=[3,2,5,1,4,0].
\]

Hai vị trí i, j trong chuỗi phải được đổi qua rank trước khi chọn khoảng LCP. Không lấy trực tiếp khoảng chỉ số i đến j trong mảng LCP.

## 4. Định nghĩa mảng LCP được dùng

Đặt:

\[
LCP[0]=0.
\]

Với \(1\le k<n\):

\[
\boxed{
LCP[k]
=
\operatorname{lcp}
\left(
S[SA[k-1],n),
S[SA[k],n)
\right)
}.
\]

LCP[k] nối hậu tố hạng k-1 với hậu tố hạng k.

Với banana:

| k | Hậu tố trước | Hậu tố hiện tại | LCP[k] |
|---|---|---|---:|
| 0 | Không có | a | 0 |
| 1 | a | ana | 1 |
| 2 | ana | anana | 3 |
| 3 | anana | banana | 0 |
| 4 | banana | na | 0 |
| 5 | na | nana | 2 |

Mảng:

\[
LCP=[0,1,3,0,0,2].
\]

### 4.1. Có một quy ước LCP khác thường gặp

Một tài liệu có thể đặt:

\[
LCP'[k]=\operatorname{lcp}(SA[k],SA[k+1])
\]

và dùng mảng dài n-1.

Quy ước đó cũng đúng, nhưng khoảng RMQ bị dịch một vị trí so với bài này.

Trước khi dùng công thức, hãy kiểm tra LCP[k] nối cặp nào. Không chép định nghĩa từ một cách cài rồi lấy khoảng truy vấn của cách còn lại.

### 4.2. Cận giá trị

Mỗi LCP nằm trong:

\[
0\le LCP[k]
\le
\min(n-SA[k-1],n-SA[k]).
\]

Hai hậu tố kề nhau không thể có phần đầu chung dài hơn hậu tố ngắn hơn.

LCP giữa một hậu tố với chính nó không có một ô riêng trong mảng: giá trị đó bằng độ dài hậu tố và được xử lý riêng trong hàm truy vấn.

## 5. Vì sao LCP bất kỳ bằng min trên một khoảng?

Cho hai hạng:

\[
a<b.
\]

Khi đó:

\[
\boxed{
\operatorname{lcp}
\left(
S[SA[a],n),
S[SA[b],n)
\right)
=
\min_{k=a+1}^{b}LCP[k]
}.
\]

Với quy ước khoảng nửa mở, RMQ là:

\[
\boxed{\operatorname{RMQ}(a+1,b+1)}.
\]

Không lấy LCP[a], vì ô đó nối hậu tố hạng a với hậu tố đứng **trước** đoạn đang xét.

### 5.1. Chiều thứ nhất: mọi cặp kề cùng phần đầu thì hai đầu cũng vậy

Gọi d là giá trị nhỏ nhất của các LCP trong khoảng.

Mỗi cặp hậu tố kề nhau từ hạng a tới b có ít nhất d ký tự đầu giống nhau. Theo chuỗi các cặp kề, tất cả hậu tố trong khoảng có cùng d ký tự đầu.

Vì thế hai hậu tố đầu/cuối có LCP ít nhất d.

### 5.2. Chiều thứ hai: hậu tố chung tiền tố tạo một khoảng liên tiếp

Gọi h là LCP thật của hai hậu tố ở hai đầu.

Mọi chuỗi nằm giữa chúng theo thứ tự từ điển cũng phải bắt đầu bằng cùng tiền tố dài h. Nếu khác trước h, nó sẽ nằm hẳn trước cả hai hoặc sau cả hai.

Do đó mọi cặp kề trong khoảng có LCP ít nhất h. Giá trị nhỏ nhất d cũng ít nhất h.

Kết hợp hai chiều:

\[
h=d.
\]

Đây là tính chất của thứ tự từ điển, không phải một xấp xỉ thống kê.

### 5.3. Ví dụ truy vấn

Với banana, tìm LCP của hậu tố ở vị trí 1 và 3:

~~~text
anana
ana
~~~

Hạng tương ứng là 2 và 1. Lấy:

\[
\min LCP[2,3)=LCP[2]=3.
\]

Với vị trí 1 và 5:

~~~text
anana
a
~~~

Hạng là 2 và 0. Lấy:

\[
\min LCP[1,3)=\min(1,3)=1.
\]

Nếu lấy nhầm LCP[0] vào khoảng, kết quả bị hạ thành 0 dù hai hậu tố thật sự cùng bắt đầu bằng a.


## 6. Xây LCP bằng Kasai

Sau khi đã có SA và rank, có thể tính mọi LCP trong \(O(n)\) bằng Kasai.

Duyệt vị trí i trong thứ tự văn bản, không theo thứ tự SA:

1. Gọi r = rank[i].
2. Nếu r = 0, không có hậu tố đứng trước; đặt độ dài mang theo về 0.
3. Nếu r > 0, đặt j = SA[r-1].
4. Bắt đầu so tại độ dài h đang giữ, mở rộng khi S[i+h] = S[j+h].
5. Ghi LCP[r] = h.
6. Nếu h > 0, giảm h một để dùng cho i+1.

~~~cpp
vector<int> buildLcp(
    const string& s,
    const vector<int>& suffixArray,
    const vector<int>& rank
) {
    int n = static_cast<int>(s.size());
    vector<int> lcp(n, 0);
    int h = 0;

    for (int i = 0; i < n; ++i) {
        int r = rank[i];

        if (r == 0) {
            h = 0;
            continue;
        }

        int j = suffixArray[r - 1];

        while (
            i + h < n
            && j + h < n
            && s[i + h] == s[j + h]
        ) {
            ++h;
        }

        lcp[r] = h;

        if (h > 0) {
            --h;
        }
    }

    return lcp;
}
~~~

Các tên chuẩn trong đoạn này cần các header và namespace phù hợp như chương trình đầy đủ ở mục 11.

### 6.1. Vì sao có thể giữ h-1?

Nếu hai hậu tố bắt đầu tại i và j có chung h ký tự đầu, bỏ ký tự đầu của mỗi bên thì hai hậu tố tại i+1 và j+1 còn chung ít nhất h-1 ký tự.

j+1 chưa chắc là hậu tố đứng ngay trước i+1 trong SA. Nhưng khi h > 0, hai hậu tố cũ bắt đầu bằng cùng ký tự và giữ nguyên thứ tự sau khi bỏ ký tự đó. Các hậu tố nằm giữa chúng cũng có tiền tố chung dài h-1.

Vì vậy, hậu tố đứng ngay trước i+1 có thể bắt đầu so từ độ dài h-1, thay vì từ 0.

Khi h = 0, không có phần khớp nào để giữ lại.

### 6.2. Vì sao không thành O(n²)?

Mặc dù có vòng while trong vòng for, phần khớp h được mang sang lần tiếp theo sau khi giảm nhiều nhất một ký tự ở các bước thông thường.

Số lần mở rộng thành công được chặn tuyến tính theo n; bước đặt lại h ở hậu tố hạng 0 chỉ xuất hiện một lần. Mỗi lần kiểm tra thất bại hoặc chạm biên cũng chỉ thêm chi phí hằng số cho một vị trí i.

Do đó Kasai chạy \(O(n)\), sau khi SA và rank đã có.

Không giảm h ở mọi lần so ký tự; chỉ giảm một sau khi đã ghi LCP của vị trí hiện tại.

## 7. RMQ bằng sparse table

RMQ ở đây là:

\[
\operatorname{RMQ}(l,r)
=
\min\{LCP[l],\ldots,LCP[r-1]\}
\]

với:

\[
0\le l<r\le n.
\]

Không định nghĩa truy vấn min trên khoảng rỗng trong giao diện này.

LCP không thay đổi sau khi tiền xử lý, nên sparse table phù hợp:

- Xây \(O(n\log n)\).
- Bộ nhớ \(O(n\log n)\).
- Trả lời \(O(1)\).

### 7.1. Bảng theo lũy thừa hai

Đặt:

\[
ST[k][i]
=
\min LCP[i,i+2^k).
\]

Cơ sở:

\[
ST[0][i]=LCP[i].
\]

Chuyển:

\[
ST[k][i]
=
\min(
ST[k-1][i],
ST[k-1][i+2^{k-1}]
).
\]

Chỉ dựng các ô có:

\[
i+2^k\le n.
\]

### 7.2. Hai khối có thể chồng nhau

Với độ dài d = r-l, đặt:

\[
k=\lfloor\log_2 d\rfloor.
\]

Hai khối:

\[
[l,l+2^k)
\]

và:

\[
[r-2^k,r)
\]

phủ toàn bộ \([l,r)\). Chúng có thể chồng nhau.

Kết quả:

\[
\boxed{
\operatorname{RMQ}(l,r)
=
\min(ST[k][l],ST[k][r-2^k])
}.
\]

Min có tính lũy đẳng:

\[
\min(x,x)=x.
\]

Vì vậy việc một phần tử bị xét hai lần trong vùng chồng không làm đổi đáp án.

Không áp nguyên công thức hai khối chồng nhau cho phép cộng tổng; các phần tử vùng chồng sẽ bị đếm hai lần.

### 7.3. Tính log bằng số nguyên

Có thể tiền xử lý:

\[
\operatorname{lg}[1]=0,
\]

\[
\operatorname{lg}[d]=\operatorname{lg}[\lfloor d/2\rfloor]+1
\quad(d\ge2).
\]

Sau đó lấy k = lg[r-l].

Không cần dùng log2 số thực và ép kiểu trong mỗi truy vấn. Bảng số nguyên tránh sai số ở gần một lũy thừa của hai và giữ truy vấn đơn giản.

## 8. Hàm LCE cho hai vị trí bắt đầu

LCE, viết tắt của longest common extension, ở đây là độ dài phần đầu chung của hai hậu tố:

\[
\operatorname{LCE}(i,j)
=
\operatorname{lcp}(S[i,n),S[j,n)).
\]

Với \(0\le i,j\le n\), xử lý:

1. Nếu i = j, trả n-i.
2. Nếu một vị trí bằng n còn vị trí kia khác n, trả 0.
3. Nếu i, j khác nhau và đều nhỏ hơn n:
   - Đổi qua hạng a = rank[i], b = rank[j].
   - Đổi chỗ nếu a > b.
   - Trả RMQ(a+1,b+1).

Hai nhánh đầu không truy cập rank[n]. Hậu tố rỗng được hỗ trợ bởi giao diện LCE dù không nằm trong SA.

### 8.1. Cùng vị trí không được gọi RMQ rỗng

Nếu i = j thì hai hạng bằng nhau, khoảng giữa chúng không chứa LCP nào.

Đáp án phải là độ dài hậu tố n-i, không phải 0 và cũng không phải một “min rỗng” tùy ý.

Nhánh riêng này còn giúp so hai đoạn có cùng điểm bắt đầu mà độ dài khác nhau.

### 8.2. Cận của LCE

Luôn có:

\[
0\le\operatorname{LCE}(i,j)\le n-\max(i,j).
\]

Nếu i hoặc j là n, cận trên bằng 0 trừ trường hợp i = j = n cũng vẫn bằng 0.

Đây là một kiểm tra đơn giản trên dữ liệu nhỏ, nhưng không thay thế việc so trực tiếp hai hậu tố để kiểm chứng công thức RMQ.

## 9. LCP của hai đoạn hữu hạn

Cho:

\[
A=S[l_1,r_1),\qquad
B=S[l_2,r_2).
\]

Đặt:

\[
m_1=r_1-l_1,\qquad
m_2=r_2-l_2.
\]

Hai hậu tố có thể còn khớp sau điểm kết thúc A hoặc B, nhưng các đoạn đã kết thúc thì không được dùng phần sau.

Do đó:

\[
\boxed{
\operatorname{lcp}(A,B)
=
\min(
\operatorname{LCE}(l_1,l_2),
m_1,m_2
)
}.
\]

### 9.1. Ví dụ phải cắt theo độ dài

Với banana:

\[
A=S[1,3)=\text{an},
\]

\[
B=S[3,6)=\text{ana}.
\]

LCE(1,3) = 3, nhưng A chỉ dài 2:

\[
\operatorname{lcp}(A,B)=\min(3,2,3)=2.
\]

Nếu trả thẳng 3, kết quả vượt độ dài của A.

Hai đoạn có cùng điểm đầu cũng cần cắt:

\[
A=S[1,2)=\text{a},
\]

\[
B=S[1,5)=\text{anan}.
\]

LCE(1,1) = 5, nhưng LCP hai đoạn chỉ bằng 1.

### 9.2. Đoạn rỗng

Nếu một độ dài bằng 0, LCP đoạn bằng 0, không cần truy vấn RMQ.

Hai đoạn rỗng ở hai ranh giới khác nhau vẫn có nội dung bằng nhau. Vị trí của chúng không làm chuỗi rỗng thay đổi.

## 10. Từ LCP đoạn tới bằng nhau và thứ tự từ điển

Gọi:

\[
h=\operatorname{lcp}(A,B),
\qquad
d=\min(m_1,m_2).
\]

### 10.1. Bằng nhau

Hai đoạn bằng nhau khi và chỉ khi:

\[
m_1=m_2
\]

và:

\[
h=m_1.
\]

Độ dài phải được kiểm tra. Hai chuỗi an và ana có LCP bằng độ dài của an nhưng không bằng nhau.

### 10.2. Một đoạn là tiền tố của đoạn kia

Nếu h = d:

- \(m_1<m_2\): A nhỏ hơn B.
- \(m_1>m_2\): A lớn hơn B.
- \(m_1=m_2\): A bằng B.

Quy tắc này xử lý luôn đoạn rỗng.

Không truy cập ký tự tại vị trí l+h khi h đã bằng độ dài của đoạn đó. Ký tự ấy nằm ngoài nội dung đoạn, dù có thể vẫn là một phần tử khác trong S.

### 10.3. Có ký tự khác nhau

Nếu h < d, cả hai đoạn đều còn ký tự ở offset h. So:

\[
S[l_1+h]
\quad\text{với}\quad
S[l_2+h].
\]

Đây là cặp khác nhau đầu tiên, nên nó quyết định thứ tự.

Không dùng rank[l1] và rank[l2] làm thứ tự hai đoạn một cách trực tiếp. Rank so **toàn hậu tố**, có thể dựa trên các ký tự nằm sau điểm kết thúc đoạn.

Ví dụ hai đoạn cùng nội dung a nhưng ở hai vị trí khác nhau có thể có hạng hậu tố khác nhau; dùng hạng để nói chúng khác nhau là sai.

### 10.4. Các trường hợp trên bao phủ mọi truy vấn

Một cặp đoạn hoặc khớp hết đoạn ngắn hơn, hoặc gặp khác biệt trước khi đoạn ngắn hơn kết thúc.

Hai nhánh này loại trừ nhau và đủ mọi trường hợp. Sau khi có h, chỉ cần số phép so hằng số để kết luận.

Với sparse table, toàn bộ truy vấn LCP đoạn, bằng nhau và so thứ tự đều là \(O(1)\).


## 11. Chương trình C++17 hoàn chỉnh

### 11.1. Đề bài minh họa

Đọc:

1. Dòng đầu là S, có thể rỗng và có dấu cách.
2. Dòng tiếp theo chứa Q.
3. Q dòng truy vấn, mỗi dòng gồm \(l_1,r_1,l_2,r_2\).

Điều kiện:

\[
0\le l_i\le r_i\le n.
\]

Giới hạn:

\[
0\le n\le100\,000,\qquad
0\le Q\le200\,000.
\]

Chuỗi gồm các byte ASCII in được từ 32 đến 126. LF hoặc CRLF kết thúc bản ghi; CR không thuộc dữ liệu.

Với mỗi truy vấn, in:

~~~text
common relation
~~~

trong đó:

- common là LCP của hai đoạn.
- relation là LESS, EQUAL hoặc GREATER theo thứ tự mã byte.

Các lần truy vấn độc lập trên S không đổi.

### 11.2. Cách xây suffix array trong chương trình

Để chương trình tự chứa, phần SA dùng thuật toán nhân đôi:

- Ban đầu mỗi ký tự có hạng theo mã byte.
- Khi đã biết hạng các khối dài k, sắp hậu tố theo cặp:

\[
(\operatorname{rank}[i],
\operatorname{rank}[i+k]).
\]

- Hạng ngoài chuỗi được coi là -1.
- Gán hạng mới cho các cặp.
- Nhân k lên 2 cho tới khi đủ hoặc mọi hậu tố có hạng khác nhau.

Mỗi vòng dùng std::sort \(O(n\log n)\), có \(O(\log n)\) vòng. Do đó phần xây SA này là:

\[
O(n\log^2 n),
\]

không phải \(O(n\log n)\).

Có thể thay riêng phần xây SA bằng nhân đôi với radix/counting sort hoặc một thuật toán khác. Công thức LCP–RMQ và cách so đoạn không thay đổi.

### 11.3. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <numeric>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using namespace std;

vector<int> buildSuffixArray(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> suffixArray(n);
    iota(suffixArray.begin(), suffixArray.end(), 0);

    if (n == 0) {
        return suffixArray;
    }

    vector<int> currentRank(n);
    vector<int> nextRank(n);

    for (int i = 0; i < n; ++i) {
        currentRank[i] =
            static_cast<unsigned char>(s[i]);
    }

    for (int length = 1; length < n; length *= 2) {
        auto lessSuffix = [&](int left, int right) {
            if (currentRank[left] != currentRank[right]) {
                return currentRank[left] < currentRank[right];
            }

            int leftSecond = left + length < n
                ? currentRank[left + length]
                : -1;

            int rightSecond = right + length < n
                ? currentRank[right + length]
                : -1;

            return leftSecond < rightSecond;
        };

        sort(
            suffixArray.begin(),
            suffixArray.end(),
            lessSuffix
        );

        nextRank[suffixArray[0]] = 0;

        for (int index = 1; index < n; ++index) {
            int previous = suffixArray[index - 1];
            int current = suffixArray[index];

            nextRank[current] = nextRank[previous]
                + (lessSuffix(previous, current) ? 1 : 0);
        }

        currentRank.swap(nextRank);

        if (currentRank[suffixArray.back()] == n - 1) {
            break;
        }
    }

    return suffixArray;
}

vector<int> buildLcp(
    const string& s,
    const vector<int>& suffixArray,
    const vector<int>& rank
) {
    int n = static_cast<int>(s.size());
    vector<int> lcp(n, 0);
    int h = 0;

    for (int i = 0; i < n; ++i) {
        int r = rank[i];

        if (r == 0) {
            h = 0;
            continue;
        }

        int j = suffixArray[r - 1];

        while (
            i + h < n
            && j + h < n
            && s[i + h] == s[j + h]
        ) {
            ++h;
        }

        lcp[r] = h;

        if (h > 0) {
            --h;
        }
    }

    return lcp;
}

class MinSparseTable {
public:
    void build(const vector<int>& values) {
        int n = static_cast<int>(values.size());
        logarithm_.assign(n + 1, 0);
        table_.clear();

        for (int length = 2; length <= n; ++length) {
            logarithm_[length] =
                logarithm_[length / 2] + 1;
        }

        if (n == 0) {
            return;
        }

        int levels = logarithm_[n] + 1;
        table_.assign(levels, vector<int>(n, 0));
        table_[0] = values;

        for (int level = 1; level < levels; ++level) {
            int block = 1 << level;
            int half = block / 2;

            for (int left = 0; left + block <= n; ++left) {
                table_[level][left] = min(
                    table_[level - 1][left],
                    table_[level - 1][left + half]
                );
            }
        }
    }

    int minimum(int left, int right) const {
        assert(
            0 <= left
            && left < right
            && right < static_cast<int>(logarithm_.size())
        );

        int length = right - left;
        int level = logarithm_[length];
        int block = 1 << level;

        return min(
            table_[level][left],
            table_[level][right - block]
        );
    }

private:
    vector<int> logarithm_;
    vector<vector<int>> table_;
};

struct Comparison {
    int common;
    int order; // -1: nhỏ hơn, 0: bằng, 1: lớn hơn.
};

class SubstringIndex {
public:
    explicit SubstringIndex(string text)
        : text_(move(text)),
          n_(static_cast<int>(text_.size())) {
        suffixArray_ = buildSuffixArray(text_);

        rank_.resize(n_);

        for (int r = 0; r < n_; ++r) {
            rank_[suffixArray_[r]] = r;
        }

        lcp_ = buildLcp(text_, suffixArray_, rank_);
        rmq_.build(lcp_);
    }

    int lce(int first, int second) const {
        assert(0 <= first && first <= n_);
        assert(0 <= second && second <= n_);

        if (first == second) {
            return n_ - first;
        }

        if (first == n_ || second == n_) {
            return 0;
        }

        int a = rank_[first];
        int b = rank_[second];

        if (a > b) {
            swap(a, b);
        }

        return rmq_.minimum(a + 1, b + 1);
    }

    Comparison compare(
        int left1, int right1,
        int left2, int right2
    ) const {
        assert(0 <= left1 && left1 <= right1 && right1 <= n_);
        assert(0 <= left2 && left2 <= right2 && right2 <= n_);

        int length1 = right1 - left1;
        int length2 = right2 - left2;
        int shorter = min(length1, length2);
        int common = 0;

        if (shorter > 0) {
            common = min(shorter, lce(left1, left2));
        }

        if (common == shorter) {
            int order = 0;

            if (length1 < length2) {
                order = -1;
            } else if (length1 > length2) {
                order = 1;
            }

            return {common, order};
        }

        unsigned char first =
            static_cast<unsigned char>(text_[left1 + common]);

        unsigned char second =
            static_cast<unsigned char>(text_[left2 + common]);

        return {common, first < second ? -1 : 1};
    }

private:
    string text_;
    int n_;
    vector<int> suffixArray_;
    vector<int> rank_;
    vector<int> lcp_;
    MinSparseTable rmq_;
};

bool readLineRecord(istream& input, string& line) {
    if (!getline(input, line)) {
        return false;
    }

    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }

    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string text;
    if (!readLineRecord(cin, text)) {
        return 0;
    }

    string header;
    if (!readLineRecord(cin, header)) {
        return 0;
    }

    istringstream parser(header);
    int queryCount;

    if (!(parser >> queryCount)) {
        return 0;
    }

    SubstringIndex index(move(text));

    for (int query = 0; query < queryCount; ++query) {
        int left1, right1, left2, right2;
        cin >> left1 >> right1 >> left2 >> right2;

        Comparison result =
            index.compare(left1, right1, left2, right2);

        const char* relation = result.order < 0
            ? "LESS"
            : (result.order > 0 ? "GREATER" : "EQUAL");

        cout << result.common << ' ' << relation << '\n';
    }

    return 0;
}
~~~

### 11.4. Ví dụ đầu vào

~~~text
banana
6
1 4 3 6
1 5 3 6
0 3 2 5
2 4 4 6
6 6 0 1
1 3 3 6
~~~

Đầu ra:

~~~text
3 EQUAL
3 GREATER
0 LESS
2 EQUAL
0 LESS
2 LESS
~~~

Giải thích:

| A | B | LCP | Quan hệ |
|---|---|---:|---|
| ana | ana | 3 | Bằng |
| anan | ana | 3 | A dài hơn sau khi khớp hết B |
| ban | nan | 0 | b nhỏ hơn n |
| na | na | 2 | Bằng |
| Rỗng | b | 0 | Rỗng nhỏ hơn chuỗi không rỗng |
| an | ana | 2 | A là tiền tố ngắn hơn |

### 11.5. S rỗng và S dài một

Nếu S rỗng:

- SA, rank, LCP đều rỗng.
- Sparse table không có tầng.
- Truy vấn hợp lệ chỉ gồm các đoạn [0,0).
- compare trả common = 0, order = 0 trước khi gọi RMQ.

Nếu S dài một:

- SA = [0].
- LCP = [0].
- Hai vị trí hậu tố khác nhau trong miền 0 đến n có một vị trí là n, nên LCE trả 0 qua nhánh rỗng.
- Với cùng vị trí 0, LCE trả 1.

Cả hai trường hợp không cần một giá trị giả cho min trên khoảng rỗng.

### 11.6. Các giới hạn kỹ thuật của cách cài

Các chỉ số dùng int vì n và Q trong hợp đồng đều vừa miền đó. Phép nhân đôi length không tràn với n không quá 100 000.

Nếu mở rộng tới kích thước gần giới hạn int, cần kiểm tra lại:

- length *= 2.
- left + length.
- Các phép dịch 1 << level.
- Kích thước vector và phép ép từ size_t.

Không mang các bảo đảm số học của ràng buộc hiện tại sang một bộ ràng buộc khác mà không đánh giá lại.

## 12. Chi phí toàn bộ lời giải

Chương trình dùng:

| Bước | Thời gian | Bộ nhớ chính |
|---|---|---|
| SA nhân đôi với std::sort | \(O(n\log^2 n)\) | \(O(n)\) |
| Rank và Kasai | \(O(n)\) | \(O(n)\) |
| Sparse table min | \(O(n\log n)\) | \(O(n\log n)\) |
| Một truy vấn đoạn | \(O(1)\) | \(O(1)\) |

Với Q truy vấn:

\[
\boxed{
O(n\log^2 n+Q)
}
\]

thời gian và:

\[
\boxed{
O(n\log n)
}
\]

bộ nhớ.

Cận thời gian có thừa số \(\log^2 n\) do phần xây SA đã chọn, không do truy vấn LCP–RMQ.

Với n = 100 000, sparse table có 17 tầng trong cách cấp phát đủ n ô mỗi tầng. Nếu int là 4 byte, riêng bảng dùng khoảng:

\[
17\cdot100\,000\cdot4=6\,800\,000
\]

byte. Cần cộng SA, rank, LCP, bảng log, các mảng tạm và chuỗi.

Các mảng tạm xây SA đã hết thời gian sống trước khi tạo sparse table trong chương trình, nhưng vẫn nên tính giới hạn bộ nhớ theo giai đoạn có mức dùng lớn nhất, không chỉ theo một cấu trúc riêng lẻ.

Nếu đổi sang SA \(O(n\log n)\), tổng tiền xử lý cùng sparse table có thể là \(O(n\log n)\). Muốn công bố cận đó phải thật sự dùng cách xây SA tương ứng.


## 13. Chọn RMQ theo giới hạn

Sparse table không phải lựa chọn duy nhất. Điều kiện quan trọng ở đây là LCP **tĩnh**.

| Cách RMQ | Tiền xử lý | Một truy vấn | Bộ nhớ |
|---|---|---|---|
| Quét đoạn trực tiếp | \(O(n)\) để có LCP | \(O(r-l)\) | \(O(n)\) |
| Cây phân đoạn min | \(O(n)\) | \(O(\log n)\) | \(O(n)\) |
| Sparse table min | \(O(n\log n)\) | \(O(1)\) | \(O(n\log n)\) |

Các cận trong bảng chỉ tính RMQ, chưa gồm SA và Kasai.

### 13.1. Nhiều truy vấn, bộ nhớ đủ

Sparse table làm mỗi LCE và so đoạn là \(O(1)\), phù hợp khi Q lớn và n đủ nhỏ để giữ bảng.

Khi thay đổi kích thước bài, cần tính số tầng và số byte thật. Ký hiệu \(O(n\log n)\) không tự cho biết có vừa một giới hạn bộ nhớ cụ thể hay không.

### 13.2. Bộ nhớ chặt

Cây phân đoạn giữ RMQ tuyến tính bộ nhớ, đổi mỗi truy vấn LCE thành \(O(\log n)\).

Khi đó, so hai đoạn vẫn theo cùng công thức; chỉ chi phí lấy min thay đổi.

Nếu dùng so đoạn làm comparator cho một thuật toán sắp xếp, hệ số \(\log n\) của mỗi lần so còn được nhân với số lần comparator được gọi. Cần tính chi phí toàn thuật toán.

### 13.3. Cây phân đoạn không làm S trở thành động

Cây phân đoạn có thể hỗ trợ thay một ô LCP, nhưng khi thay một ký tự trong S:

- Thứ tự các hậu tố có thể đổi.
- Rank có thể đổi.
- Nhiều giá trị LCP có thể đổi.

Không thể sửa một ký tự bằng cách cập nhật một ô min rồi giữ nguyên SA.

Bài toán chuỗi động cần một mô hình khác. Trong bài này, mọi truy vấn đều trên cùng S cố định.

### 13.4. Khi so trực tiếp đã đủ

Nếu số truy vấn nhỏ hoặc tổng số ký tự cần so trực tiếp được chặn thấp, tiền xử lý nặng có thể không cần thiết.

Ước lượng:

\[
\sum_{\text{truy vấn}}
\min(|A|,|B|)
\]

là một cận đơn giản của tổng phần so trực tiếp.

Không dùng cấu trúc hậu tố chỉ vì câu hỏi có “so chuỗi”. Lợi ích xuất hiện khi cần tái sử dụng thông tin phần đầu chung qua nhiều truy vấn.

## 14. Sắp xếp nhiều đoạn theo nội dung

Giả sử có K đoạn của cùng S và cần sắp theo thứ tự từ điển.

Nếu comparator so từng ký tự, cùng một tiền tố dài có thể được đọc lại nhiều lần trong quá trình sắp xếp.

Dùng chỉ số LCP–RMQ:

- Mỗi comparator gọi compare của hai đoạn.
- Comparator trả true khi order < 0.
- Không tạo substring.
- Không đọc lại toàn bộ tiền tố chung.

Với sparse table:

\[
O(K\log K)
\]

lần làm việc hằng số cho phần so, ngoài tiền xử lý và chi phí xuất nội dung nếu có.

### 14.1. Hai đoạn có nội dung bằng nhau

Một comparator strict weak ordering phải trả false cho cả hai hướng khi nội dung bằng nhau, nếu chỉ đang sắp theo nội dung.

Không viết:

~~~cpp
return compare(a, b).order <= 0;
~~~

vì a so với chính nó sẽ có thể trả true, làm comparator không hợp lệ.

Nếu muốn thứ tự phụ theo vị trí, có thể:

1. So nội dung.
2. Nếu bằng, so cặp biên hoặc ID theo một thứ tự cố định.

Điều đó tạo một thứ tự phụ rõ ràng. Nó không biến hai nội dung bằng nhau thành hai nội dung khác nhau khi đếm số chuỗi phân biệt.

### 14.2. Không chỉ sắp bằng rank của điểm đầu

Hai đoạn có cùng điểm đầu nhưng độ dài khác nhau sẽ có cùng rank điểm đầu. Tuy nhiên, đoạn ngắn hơn phải đứng trước nếu là tiền tố.

Hai đoạn khác điểm đầu nhưng nội dung bằng nhau có thể có rank khác nhau.

Vì thế, rank là công cụ chọn khoảng LCP của hậu tố; nó chưa thay thế comparator của đoạn hữu hạn.

### 14.3. Lưu biên thay vì lưu nội dung

Một đoạn được lưu bằng cặp \((l,r)\) chỉ cần không gian hằng số. Nếu tạo một string mới cho mỗi đoạn, tổng bộ nhớ có thể tỷ lệ với tổng độ dài mọi đoạn.

Khi chỉ sắp xếp, phân nhóm hoặc trả ID đoạn, cặp biên cùng cấu trúc so thường đủ. Chỉ xuất nội dung khi đầu ra thật sự yêu cầu, và tính lượng đầu ra vào chi phí.

## 15. Phần cuối chung của hai đoạn

LCP so phần đầu. Muốn so phần cuối, xây một chỉ số tương tự trên chuỗi đảo R của S.

Với đoạn S[l,r), đoạn đảo tương ứng là:

\[
R[n-r,n-l).
\]

Do đó, với hai đoạn có độ dài m1, m2:

\[
\boxed{
\operatorname{lcs}(A,B)
=
\min(
\operatorname{LCE}_R(n-r_1,n-r_2),
m_1,m_2
)
}.
\]

LCS trong mục này nghĩa là **longest common suffix**, phần cuối chung dài nhất, không phải bài longest common subsequence.

### 15.1. Ví dụ

Cho:

~~~text
S = banana
A = S[0,4) = bana
B = S[3,6) = ana
~~~

Phần cuối chung là ana, dài 3.

R = `ananab`. Các điểm bắt đầu tương ứng:

\[
n-r_1=6-4=2,
\]

\[
n-r_2=6-6=0.
\]

Hậu tố của R tại 2 là anab, tại 0 là ananab. Chúng chung ba ký tự ana; giới hạn đoạn cho kết quả 3.

Nếu một đoạn rỗng, kết quả bằng 0.

### 15.2. Chi phí hai chỉ số

Xây cả S và R thường gần gấp đôi phần lưu cấu trúc. Không gọi chi phí đó là miễn phí vì hai chuỗi có cùng độ dài.

Nếu bài chỉ cần LCP, không cần xây chỉ số đảo. Nếu đầu vào là UTF-8 nhưng đơn vị yêu cầu là ký tự đã giải mã, phải đảo dãy phần tử đúng đơn vị; đảo byte tùy tiện có thể phá mã hóa.

## 16. Dùng LCE để bỏ qua các đoạn khớp giữa vài lỗi khác ký tự

Giả sử hai đoạn có cùng độ dài m. Cần kiểm tra khoảng cách Hamming không vượt k, tức có nhiều nhất k vị trí mà hai ký tự khác nhau.

Có thể:

1. Giữ offset p = 0 và số lỗi = 0.
2. Dùng LCE tại hai điểm đầu cộng p, cắt theo m-p.
3. Bỏ qua trọn phần khớp đó.
4. Nếu đã tới m, xong.
5. Nếu chưa, ký tự tiếp theo là một lỗi khác nhau; tăng số lỗi và tăng p một.
6. Dừng thất bại nếu số lỗi vượt k.

Mỗi lần LCE hoặc đi tới cuối đoạn, hoặc giúp tìm một lỗi tiếp theo. Vì vậy chỉ cần \(O(k+1)\) truy vấn LCE trước khi kết luận, với k không âm.

Với sparse table, phần kiểm tra có chi phí \(O(k+1)\), không phụ thuộc trực tiếp vào độ dài của các đoạn khớp dài.

### 16.1. Phải cắt tại biên hai đoạn

LCE có thể đi quá m-p vì hậu tố vẫn giống nhau phía sau đoạn đang xét.

Mỗi lần bỏ qua cần:

\[
h=\min(\operatorname{LCE}(\cdot,\cdot),m-p).
\]

Nếu bỏ giới hạn, p có thể vượt m và các bước sau không còn mô tả hai đoạn của truy vấn.

### 16.2. Đây chỉ là lỗi thay ký tự

Khoảng cách Hamming so các vị trí tương ứng của hai chuỗi cùng độ dài.

Nó không cho phép chèn hoặc xóa ký tự. Nếu đề dùng khoảng cách chỉnh sửa, một phép bỏ qua dựa trên offset chung không tự là lời giải đúng.

Hai đoạn rỗng có khoảng cách Hamming 0. Hai đoạn khác độ dài cần xử lý theo định nghĩa riêng của đề, không đưa ngay vào phép kiểm tra cùng offset này.

## 17. Tiền tố chung của nhiều hậu tố

Cho một tập hậu tố không rỗng của cùng S. Đặt:

\[
a=\min\operatorname{rank}[i],
\qquad
b=\max\operatorname{rank}[i]
\]

trên các vị trí được chọn.

Nếu a < b, tiền tố chung của **mọi** hậu tố được chọn có độ dài:

\[
\operatorname{RMQ}(a+1,b+1).
\]

Chỉ cần hai hậu tố cực trị trong thứ tự từ điển, vì mọi hậu tố ở giữa chúng đều có cùng phần đầu chung của hai đầu.

Nếu mọi vị trí giống nhau, trả độ dài hậu tố đó thay vì gọi RMQ rỗng.

### 17.1. Nhiều đoạn hữu hạn

Nếu mỗi đối tượng là một đoạn có thể ngắn hơn hậu tố của nó, kết quả còn phải cắt bởi độ dài nhỏ nhất của các đoạn:

\[
\operatorname{commonAll}
=
\min(
\operatorname{commonSuffixes},
\min_t |A_t|
).
\]

Một đoạn rỗng làm kết quả bằng 0 ngay.

### 17.2. Bài toán cần có ít nhất một đối tượng

Tiền tố chung của một tập rỗng không có một câu trả lời hữu hạn duy nhất theo định nghĩa thông thường đang dùng.

Nếu đề có truy vấn chọn 0 đoạn, cần quy ước riêng. Không lấy một giá trị min khởi tạo vô cùng rồi in như độ dài chuỗi.

## 18. Mối liên hệ với các ứng dụng LCP khác

### 18.1. Chuỗi con lặp dài nhất

Với n > 0, giá trị:

\[
\max_k LCP[k]
\]

là độ dài lớn nhất của chuỗi con xuất hiện ít nhất hai lần, cho phép chồng lấn.

Nếu một nội dung xuất hiện trong hai hậu tố, mọi hậu tố cùng tiền tố đó tạo một khoảng; trong khoảng có cặp kề đạt ít nhất độ dài ấy.

Ngược lại, một LCP dương của cặp kề biểu diễn một chuỗi xuất hiện ở hai vị trí.

Điều kiện không chồng lấn cần thêm thông tin khoảng cách vị trí; chỉ lấy max LCP chưa đủ.

### 18.2. Đếm chuỗi con khác nhau

Khi duyệt các hậu tố theo SA, hậu tố tại SA[k] mang n-SA[k] tiền tố không rỗng. Trong đó LCP[k] tiền tố đã có ở các hậu tố đứng trước.

Vì vậy:

\[
D(S)
=
\sum_{k=0}^{n-1}(n-SA[k]-LCP[k])
=
\frac{n(n+1)}2-\sum_kLCP[k].
\]

Công thức này không cần RMQ nếu chỉ hỏi một tổng, nhưng dùng chung SA và LCP đã có.

Hai ứng dụng trên cho thấy LCP mã hóa phần trùng giữa các hậu tố. Trong bài so đoạn, RMQ mở rộng thông tin của cặp kề sang cặp bất kỳ.

### 18.3. Tính chính xác so với hashing

LCP–RMQ dùng so ký tự xác định khi dựng cấu trúc và tính min chính xác. Kết quả bằng nhau không phụ thuộc một giả thiết không xảy ra va chạm.

Rolling hash có thể tiền xử lý gọn hơn và trả hash đoạn nhanh, nhưng phép nhận bằng nhau có rủi ro va chạm nếu không có xác minh nội dung hoặc một bảo đảm khác.

Sự lựa chọn cần dựa vào:

- Loại truy vấn.
- Chuỗi tĩnh hay động.
- Thời gian tiền xử lý.
- Bộ nhớ.
- Yêu cầu bảo đảm của đề.

Không gọi một lời giải dùng hash là “giống hệt về bảo đảm” với LCP–RMQ chỉ vì cả hai đều trả mỗi truy vấn trong thời gian hằng số.


## 19. Những lỗi thường gặp

### 19.1. Lấy khoảng LCP sai một vị trí

Với định nghĩa LCP[k] nối hạng k-1 và k, hai hạng a < b cần:

\[
LCP[a+1,b+1).
\]

- Thêm LCP[a] có thể đưa một cặp ngoài khoảng vào min.
- Bỏ LCP[b] làm thiếu cặp nối tới hậu tố cuối.
- Trộn khoảng đóng và nửa mở làm sai một đầu.

Viết một ví dụ chỉ có hai hạng kề nhau: khoảng phải chứa đúng một ô LCP[b]. Đây là cách phát hiện lỗi dịch chỉ số nhanh.

### 19.2. Dùng vị trí chuỗi làm vị trí trong LCP

LCP được đánh theo hạng SA, không theo thứ tự văn bản.

Phải đổi i, j sang rank[i], rank[j]. Một cặp i < j trong văn bản có thể có rank[i] > rank[j].

Sau khi đổi qua hạng, cần đổi chỗ để a < b trước khi chọn RMQ.

### 19.3. Gọi RMQ rỗng cho cùng một hậu tố

Hai vị trí giống nhau có LCE = n-i.

Nếu gọi RMQ(a+1,a+1), sẽ có độ dài 0. Bảng log và sparse table không có giao diện min rỗng trong bài.

Xử lý cùng vị trí trước bước đổi hạng và truy vấn.

### 19.4. Quên giới hạn độ dài đoạn

LCE trả phần đầu chung của hậu tố, có thể dài hơn cả đoạn truy vấn.

Phải lấy min với hai độ dài. Không dùng ký tự sau biên đoạn để quyết định kết quả của đoạn đã kết thúc.

### 19.5. So toàn hậu tố thay cho đoạn hữu hạn

S = `azab`:

\[
A=S[0,1)=\text{a},
\]

\[
B=S[2,4)=\text{ab}.
\]

A nhỏ hơn B vì A là tiền tố ngắn hơn. Nhưng hậu tố `azab` lớn hơn hậu tố `ab` do z lớn hơn b.

Dùng trực tiếp rank[0] < rank[2] để so A và B sẽ cho kết luận sai.

### 19.6. Truy cập tại ký tự ngay sau đoạn

Nếu h = min(m1,m2), ít nhất một đoạn đã hết.

Đừng đọc S[l1+h] hoặc S[l2+h] để so tiếp. Một chỉ số còn nằm trong S vẫn có thể nằm **ngoài đoạn** mà truy vấn định nghĩa.

Nếu đoạn kết thúc tại n, lỗi này còn có thể vượt phần dữ liệu chuỗi.

### 19.7. Dùng công thức sparse table cho một phép gộp không phù hợp

Min cho phép hai khối chồng nhau vì lặp phần tử không làm đổi kết quả.

Cộng tổng không có tính chất đó. Nếu thay min bằng cộng mà vẫn lấy hai khối như trên, vùng chồng bị tính hai lần.

Việc RMQ này dùng min là một phần của chứng minh truy vấn, không chỉ là tên một hàm.

### 19.8. Tạo substring trong comparator

Trong build SA, comparator của chương trình chỉ so hai cặp hạng, chi phí hằng số.

Nếu thay bằng:

~~~cpp
return s.substr(left) < s.substr(right);
~~~

mỗi lần so có thể tạo/copy chuỗi dài và so nhiều ký tự. Cận \(O(n\log^2 n)\) của cách nhân đôi không còn mô tả cách cài đó.

Trong so đoạn, tạo string mới cũng làm mất lợi ích truy vấn \(O(1)\).

### 19.9. Giả định rank ban đầu đã là hạng suffix array

Ban đầu currentRank trong nhân đôi chỉ mã hóa ký tự hoặc khối ngắn. Nó chưa là thứ tự toàn hậu tố.

Chương trình tạo mảng rank cuối bằng cách đảo SA:

\[
\operatorname{rank}[SA[k]]=k.
\]

Cách này còn xử lý n = 1 rõ ràng, dù currentRank ban đầu là một mã ASCII chứ không phải số 0.

### 19.10. Xử lý khoảng trắng ngoài hợp đồng

Chuỗi có dấu cách cần getline. Đọc bằng >> sẽ chỉ lấy token đầu.

Nếu bỏ CR cuối theo CRLF, phải có điều kiện CR không thuộc nội dung. Không trim mọi dấu cách đầu/cuối, vì chúng có thể làm đổi cả nội dung lẫn vị trí.

Các bước đọc và mã hóa cần dùng cùng đơn vị với đầu ra.

### 19.11. Cho comparator bằng nhau trả true

Khi dùng so đoạn để sắp xếp, comparator phải trả true chỉ khi A nhỏ hơn B thật sự.

Trả order <= 0 khiến A < A theo comparator, vi phạm điều kiện của std::sort và có thể tạo hành vi không hợp lệ.

Dùng order < 0, hoặc thêm một thứ tự phụ nhất quán nếu cần phá hòa.

### 19.12. Công bố cận xây SA khác mã đang dùng

Nhân đôi kết hợp std::sort là \(O(n\log^2 n)\). Radix sort phù hợp có thể đưa phần đó về \(O(n\log n)\).

Không gọi mọi cách “nhân đôi” là cùng một cận mà bỏ chi phí sắp xếp từng vòng.

RMQ \(O(1)\) cũng không làm tiền xử lý suffix array tự trở thành tuyến tính.

## 20. Bộ ca kiểm thử tập trung

### 20.1. Chuỗi rỗng

S rỗng, truy vấn:

~~~text
0 0 0 0
~~~

Kết quả:

~~~text
0 EQUAL
~~~

Không có truy cập SA[0], rank[0] hoặc log của một khoảng RMQ.

### 20.2. Một ký tự

Với S = `a`:

| A | B | LCP | Quan hệ |
|---|---|---:|---|
| [0,1) | [0,1) | 1 | EQUAL |
| [0,0) | [0,1) | 0 | LESS |
| [0,1) | [1,1) | 0 | GREATER |
| [0,0) | [1,1) | 0 | EQUAL |

Các đoạn rỗng có thể nằm ở hai ranh giới khác nhau mà vẫn bằng nhau.

### 20.3. Mọi ký tự giống nhau

Với S = aaaa:

\[
SA=[3,2,1,0],
\]

\[
LCP=[0,1,2,3].
\]

Với hai vị trí bất kỳ trong miền 0 đến n:

\[
\operatorname{LCE}(i,j)=n-\max(i,j).
\]

Ca này tạo phần đầu chung dài, kiểm tra Kasai và việc cắt LCE theo độ dài đoạn.

Ví dụ:

- [0,2) và [2,4): common = 2, EQUAL.
- [0,3) và [2,4): common = 2, GREATER.
- [1,2) và [1,4): common = 1, LESS.

### 20.4. Mọi ký tự khác nhau

Với S = abcd:

\[
SA=[0,1,2,3],
\]

\[
LCP=[0,0,0,0].
\]

Hai hậu tố có điểm đầu khác nhau có LCE bằng 0. Hai đoạn cùng điểm đầu vẫn khớp tới độ dài đoạn ngắn hơn.

Ca này phân biệt nhánh cùng vị trí với truy vấn hai hạng khác nhau.

### 20.5. Cặp hạng kề và cặp xa

Với banana:

- LCE(1,3) = 3: hai hạng kề 1 và 2.
- LCE(1,5) = 1: khoảng min có hai ô.
- LCE(2,4) = 2.
- LCE(0,1) = 0.
- LCE(2,2) = 4.
- LCE(6,2) = 0.

Đặc biệt, không để LCP[0] = 0 lọt vào các RMQ của những hậu tố bắt đầu bằng a.

### 20.6. Nội dung bằng nhau nhưng hậu tố khác nhau

S = `abxaby`:

\[
S[0,2)=\text{ab},
\]

\[
S[3,5)=\text{ab}.
\]

Kết quả common = 2, EQUAL.

Các ký tự x và y ở sau biên hai đoạn không được làm quan hệ thành LESS hoặc GREATER.

### 20.7. Một đoạn là tiền tố

Dùng S = azab:

- [0,1) là a.
- [2,4) là ab.

Kết quả common = 1, LESS dù hai hậu tố có thứ tự ngược.

Ca này trực tiếp phát hiện việc dùng rank để so đoạn mà không xét độ dài.

### 20.8. Dấu cách và bảng thứ tự

Với S = `a A` có ba phần tử a, dấu cách, A:

- Đoạn một dấu cách nhỏ hơn đoạn A theo mã ASCII.
- A nhỏ hơn a.
- Không bỏ dấu cách khi đọc hoặc khi tính vị trí.

Nếu đề dùng thứ tự chữ cái riêng, đáp án có thể khác; khi đó cách mã hóa và comparator phải thay theo hợp đồng ấy.

### 20.9. Gần giới hạn

Thử:

- Chuỗi dài toàn một ký tự.
- Chuỗi dài có các khối lặp.
- Chuỗi nhiều ký tự khác nhau trong bảng ASCII cho phép.
- Nhiều truy vấn giống nhau.
- Nhiều truy vấn cùng điểm đầu.
- Đoạn kết thúc đúng tại n.
- Các khoảng RMQ có độ dài là lũy thừa hai và sát hai phía lũy thừa hai.

Các ca này kiểm tra số tầng sparse table, hai khối truy vấn và cận thời gian thực tế.

## 21. Đối chứng với so trực tiếp trên dữ liệu nhỏ

Một hàm tham chiếu không cần SA hoặc RMQ:

1. Đặt h = 0.
2. Khi h nhỏ hơn cả hai độ dài và hai ký tự tại offset h bằng nhau, tăng h.
3. Nếu h đạt độ dài đoạn ngắn hơn, so độ dài.
4. Nếu chưa, so cặp ký tự tại offset h.

Nó có thời gian \(O(\min(m1,m2)+1)\) và trả cùng cặp common, order như chương trình chính.

Dùng cùng quy tắc byte không dấu trong hai cách để phép đối chiếu không bị khác bảng thứ tự.

### 21.1. Duyệt mọi cặp đoạn trên chuỗi ngắn

Với n nhỏ, liệt kê mọi cặp biên:

\[
0\le l\le r\le n.
\]

Có:

\[
\frac{(n+1)(n+2)}2
\]

đoạn nếu tính các đoạn rỗng ở từng ranh giới như các đối tượng truy vấn riêng.

Sau đó thử mọi cặp đoạn và so kết quả của cấu trúc với hàm trực tiếp.

Chi phí tăng nhanh theo n, nên chỉ dùng chuỗi rất ngắn. Ví dụ n không quá 8 hoặc 10 thường đã có nhiều ca để phát hiện sai biên, tùy số lượng chuỗi thử.

Việc có nhiều đoạn rỗng cùng nội dung là hữu ích: nó kiểm tra rằng vị trí ranh giới không làm nội dung rỗng khác nhau.

### 21.2. Kiểm từng lớp dữ liệu

Nếu có sai khác, tách việc kiểm chứng:

1. SA có phải hoán vị 0 đến n-1 không?
2. Các hậu tố theo SA có thật sự tăng từ điển không?
3. rank[SA[k]] có bằng k không?
4. LCP từng cặp kề có khớp cách so trực tiếp không?
5. RMQ từng khoảng không rỗng có khớp quét min không?
6. LCE từng cặp vị trí có khớp so hai hậu tố không?
7. Compare đoạn có cắt đúng hai độ dài không?

Lỗi ở một lớp thấp có thể làm mọi truy vấn phía trên sai. Không sửa công thức so đoạn để bù cho một mảng LCP đã sai.

### 21.3. Các bất biến cho truy vấn

Với mọi đoạn A, B:

\[
0\le\operatorname{lcp}(A,B)\le\min(|A|,|B|),
\]

\[
\operatorname{lcp}(A,B)=\operatorname{lcp}(B,A).
\]

Về quan hệ so:

- compare(A,A) có order = 0.
- Đổi A, B làm đổi dấu order.
- order = 0 khi và chỉ khi cùng độ dài và common bằng độ dài đó.
- Nếu A < B và B < C thì A < C.

Tính bắc cầu quan trọng khi dùng comparator với std::sort. Một hàm trả đúng vài cặp riêng lẻ nhưng vi phạm quan hệ thứ tự vẫn không phải comparator hợp lệ.

### 21.4. Sinh chuỗi có cấu trúc lặp

Dùng bảng chữ cái nhỏ như a,b,c để sinh nhiều chuỗi ngắn. Nó dễ tạo phần đầu chung dài và các đoạn bằng nhau ở nhiều vị trí.

Kết hợp với chuỗi có dấu cách và các byte ASCII khác để kiểm tra thứ tự/mã hóa.

Khi tìm được phản ví dụ, giữ:

- Chuỗi S.
- Hai cặp biên.
- Kết quả trực tiếp.
- Kết quả cấu trúc.
- SA, rank và khoảng LCP được chọn.

Một ví dụ vài ký tự như azab thường giúp tìm lỗi nhanh hơn một ca ngẫu nhiên rất dài.

## 22. Đọc phản hồi của hệ thống chấm

### 22.1. Wrong Answer

Nếu LCP bị thấp hơn thật, kiểm tra khoảng RMQ có thêm ô ngoài khoảng không.

Nếu LCP bị cao hơn thật, kiểm tra có bỏ một ô LCP ở biên hoặc chưa cắt theo độ dài đoạn không.

Nếu common đúng nhưng quan hệ sai, kiểm tra:

- Nhánh một đoạn là tiền tố.
- So độ dài trước khi đọc ký tự ngoài đoạn.
- Thứ tự byte không dấu.
- Quy ước LESS/GREATER có bị đảo không.

Nếu chỉ sai khi cùng điểm đầu hoặc đoạn rỗng, kiểm tra các nhánh tránh RMQ rỗng.

### 22.2. Runtime Error

Các nguyên nhân thường gặp:

- log[0] được dùng như độ dài truy vấn hợp lệ.
- SA[0] hoặc SA.back() khi n = 0.
- rank[n] cho hậu tố rỗng.
- Truy cập ký tự tại n khi một đoạn đã hết.
- Sparse table không đủ tầng.
- Tính right - block sai do trộn đoạn đóng/nửa mở.

assert hỗ trợ phát hiện điều kiện sai trong kiểm tra cục bộ. Nó không làm một khoảng truy vấn ngoài hợp đồng trở nên đúng.

### 22.3. Time Limit Exceeded

Kiểm tra:

- Comparator xây SA có đang so/copy toàn hậu tố không?
- Có xây lại cấu trúc cho mỗi truy vấn không?
- Có tính min bằng vòng lặp thay vì RMQ không?
- Có dùng lũy thừa/log số thực lặp nhiều lần không cần thiết không?
- Có tạo substring trong comparator sắp xếp các đoạn không?

Nếu cận xây SA \(O(n\log^2 n)\) vượt giới hạn thật, thay phần xây SA bằng một phương pháp nhanh hơn; việc dùng sparse table không loại chi phí này.

### 22.4. Memory Limit Exceeded

Sparse table thường là phần bộ nhớ lớn nhất.

Có thể cân nhắc:

- Cây phân đoạn min để giữ bộ nhớ tuyến tính.
- Chỉ cấp ô hợp lệ ở mỗi tầng nếu cách tổ chức giúp ích đủ.
- Không lưu bản sao của S hoặc mọi substring.
- Không giữ toàn bộ truy vấn khi có thể xử lý từng dòng.

Mọi thay đổi cấu trúc RMQ phải giữ đúng giao diện min trên \([l,r)\) và cập nhật lại cận truy vấn.


## 23. Bài tập tự thực hành

### 23.1. Đề bài

**Bài 1 — Khoảng RMQ của hậu tố.**

Cho S = banana và:

\[
SA=[5,3,1,0,4,2],
\]

\[
LCP=[0,1,3,0,0,2].
\]

Với mỗi cặp vị trí, ghi hai hạng, khoảng LCP cần lấy và kết quả LCE:

1. (1,3).
2. (1,5).
3. (2,4).
4. (0,2).
5. (3,3).
6. (6,1).

**Bài 2 — Từ hậu tố sang đoạn hữu hạn.**

Vẫn với banana, tìm common và quan hệ:

1. A = [1,3), B = [3,6).
2. A = [1,5), B = [3,6).
3. A = [2,4), B = [4,6).
4. A = [0,0), B = [6,6).
5. A = [1,2), B = [1,6).

Giải thích trường hợp nào cần cắt LCE theo độ dài đoạn.

**Bài 3 — Hai khối sparse table.**

Cho mảng:

~~~text
X = 5 2 7 1 3 4 6
~~~

Với RMQ min trên [1,6):

1. Độ dài khoảng bằng bao nhiêu?
2. k bằng bao nhiêu?
3. Hai khối lũy thừa hai nào được dùng?
4. Vùng chồng là gì?
5. Kết quả min là bao nhiêu?
6. Nếu thay min bằng tổng và vẫn cộng hai khối đó, vì sao sai?

**Bài 4 — Thứ tự hậu tố không thay thứ tự đoạn.**

Cho S = azab.

1. So toàn hậu tố tại 0 và 2.
2. So các đoạn A = [0,1), B = [2,4).
3. Tại sao kết luận hai câu khác nhau?
4. LCE(0,2) và LCP(A,B) bằng bao nhiêu?

**Bài 5 — Phần cuối chung.**

Cho chuỗi dài n = 10. Hai đoạn là:

\[
A=[2,7),\qquad B=[5,9).
\]

1. Các đoạn tương ứng trên chuỗi đảo là gì?
2. Hai điểm bắt đầu để gọi LCE trên chuỗi đảo là gì?
3. Cần cắt kết quả bởi những độ dài nào?
4. Chỉ biết n và các biên có đủ xác định LCS thật không?

**Bài 6 — Bỏ qua phần khớp giữa lỗi khác ký tự.**

Cho S = abxabc. So A = [0,3) và B = [3,6).

1. LCP bằng bao nhiêu?
2. Cặp ký tự khác nhau là gì?
3. Khoảng cách Hamming bằng bao nhiêu?
4. Kiểm tra “không quá một lỗi” cần mấy lần LCE theo quy trình ở mục 16?
5. Kiểm tra “không có lỗi” trả gì?

**Bài 7 — Giải thích hoặc bác bỏ.**

1. LCP của hai hậu tố bất kỳ bằng max trên khoảng LCP giữa hai hạng.
2. Nếu hai đoạn có cùng độ dài và LCE của hai điểm đầu không nhỏ hơn độ dài đó, chúng bằng nhau.
3. Hai đoạn có hạng điểm đầu khác nhau thì nội dung khác nhau.
4. Min sparse table cho hai khối chồng nhau vẫn đúng.
5. Đổi một ký tự S có thể giữ nguyên SA và chỉ sửa một ô RMQ.
6. Với cùng vị trí i, LCE(i,i) = n-i.
7. Mọi truy vấn so đoạn trong chương trình là \(O(1)\), nhưng toàn bộ tiền xử lý không phải \(O(n)\).

### 23.2. Gợi ý

- Bài 1: rank là phép đảo SA; cùng vị trí và hậu tố rỗng không gọi RMQ.
- Bài 2: common không thể vượt độ dài đoạn ngắn hơn.
- Bài 3: độ dài 5 dùng hai khối dài 4.
- Bài 4: ký tự z nằm ngoài đoạn A.
- Bài 5: [l,r) đảo thành [n-r,n-l).
- Bài 6: sau khi bỏ phần khớp, xử lý đúng một cặp khác rồi đã tới cuối.
- Bài 7: phân biệt nội dung đoạn với phần còn lại của hậu tố.

### 23.3. Lời giải đối chiếu

**Bài 1.**

Mảng hạng:

\[
\operatorname{rank}=[3,2,5,1,4,0].
\]

| Cặp vị trí | Hạng sau khi lấy min/max | Khoảng LCP | LCE |
|---|---|---|---:|
| (1,3) | 1,2 | [2,3) | 3 |
| (1,5) | 0,2 | [1,3) | 1 |
| (2,4) | 4,5 | [5,6) | 2 |
| (0,2) | 3,5 | [4,6) | 0 |
| (3,3) | Cùng hạng | Không gọi | 3 |
| (6,1) | Có hậu tố rỗng | Không gọi | 0 |

Với (1,5), lấy max của 1 và 3 sẽ ra 3 dù hậu tố tại 5 chỉ dài 1. Giá trị đúng là min = 1.

**Bài 2.**

| A | B | LCE điểm đầu | common đoạn | Quan hệ |
|---|---|---:|---:|---|
| an | ana | 3 | 2 | LESS |
| anan | ana | 3 | 3 | GREATER |
| na | na | 2 | 2 | EQUAL |
| Rỗng | Rỗng | Không cần | 0 | EQUAL |
| a | anana | 5 | 1 | LESS |

Câu 1 và 5 có LCE vượt độ dài đoạn ngắn hơn, nên cần cắt.

Câu 2 khớp hết B trước, vì vậy A lớn hơn do dài hơn. Không cần đọc thêm một ký tự ngoài B.

**Bài 3.**

Khoảng [1,6) có độ dài:

\[
d=5.
\]

\[
k=\lfloor\log_2 5\rfloor=2,\qquad2^k=4.
\]

Hai khối:

\[
[1,5),\qquad[2,6).
\]

Vùng chồng:

\[
[2,5).
\]

Min của cả hai khối đều là 1, nên RMQ = 1.

Nếu dùng tổng, các phần tử ở chỉ số 2, 3, 4 bị cộng hai lần. Min không bị ảnh hưởng bởi sự lặp, còn tổng thì có.

**Bài 4.**

Hai hậu tố:

~~~text
azab
ab
~~~

cùng ký tự a đầu tiên, sau đó z lớn hơn b. Hậu tố tại 0 lớn hơn hậu tố tại 2.

Hai đoạn:

~~~text
a
ab
~~~

lại có A nhỏ hơn B vì A hết trước và là tiền tố của B.

\[
\operatorname{LCE}(0,2)=1,
\]

\[
\operatorname{lcp}(A,B)=1.
\]

Thông tin LCP giống nhau trong hai câu, nhưng giới hạn độ dài quyết định có được xét z hay không.

**Bài 5.**

Đoạn đảo của A:

\[
[10-7,10-2)=[3,8).
\]

Đoạn đảo của B:

\[
[10-9,10-5)=[1,5).
\]

Gọi LCE trên chuỗi đảo tại 3 và 1, rồi cắt bởi độ dài 5 và 4:

\[
\operatorname{lcs}(A,B)
=
\min(\operatorname{LCE}_R(3,1),5,4).
\]

Chỉ biết độ dài và biên chưa đủ để biết phần cuối chung thật; còn phụ thuộc nội dung S.

**Bài 6.**

A = abx, B = abc.

Hai ký tự đầu ab giống nhau, nên common = 2. Cặp khác nhau là x và c.

Khoảng cách Hamming bằng 1.

Quy trình gọi LCE một lần, bỏ qua 2 ký tự, ghi nhận một lỗi ở offset 2 rồi đi tới cuối. Kiểm tra không quá một lỗi trả true; kiểm tra không có lỗi trả false.

Đây là so cùng độ dài với một lỗi thay ký tự, không phải một phép chèn hoặc xóa.

**Bài 7.**

1. **Sai.** Dùng min. Cặp hậu tố anana và a trong banana là phản ví dụ cho max.
2. **Đúng.** Mọi ký tự trong hai đoạn đều thuộc phần đầu chung.
3. **Sai.** Hậu tố có thể khác ở ngoài đoạn, còn hai đoạn vẫn cùng nội dung.
4. **Đúng.** Min có tính lũy đẳng.
5. **Sai.** Sửa ký tự có thể đổi thứ tự hậu tố, rank và nhiều LCP.
6. **Đúng.** Một hậu tố bằng chính nó tới cuối chuỗi.
7. **Đúng.** Truy vấn sparse table hằng số, nhưng phần xây SA của mã là \(O(n\log^2 n)\), còn sparse table cần \(O(n\log n)\).

## 24. Quy trình triển khai trong bài thi

1. Chốt bảng ký tự, thứ tự so và cách đọc S.
2. Dùng một quy ước đoạn nhất quán.
3. Xây SA rồi đảo nó để có rank.
4. Ghi rõ LCP[k] nối cặp hạng nào.
5. Xây RMQ min theo đúng giao diện khoảng.
6. Tách nhánh cùng vị trí và hậu tố rỗng trong LCE.
7. Với đoạn hữu hạn, cắt LCE bởi cả hai độ dài.
8. Nếu khớp hết đoạn ngắn hơn, so độ dài; nếu chưa, so ký tự khác đầu tiên.
9. Tính cả tiền xử lý SA và bộ nhớ RMQ, không chỉ chi phí truy vấn.
10. Đối chiếu mọi cặp đoạn trên chuỗi ngắn.

Chuỗi công thức cốt lõi là:

\[
\boxed{
\operatorname{LCE}(i,j)
=
\min LCP[a+1,b+1)
\quad
(a<b,\ a,b\text{ là hạng})
}
\]

và:

\[
\boxed{
\operatorname{lcp}(S[l_1,r_1),S[l_2,r_2))
=
\min(
\operatorname{LCE}(l_1,l_2),
r_1-l_1,
r_2-l_2
)
}.
\]

SA đặt các hậu tố vào thứ tự. LCP ghi phần trùng của cặp kề. RMQ lấy phần trùng giữ được trên toàn khoảng hạng. Bước giới hạn theo độ dài biến kết quả của hậu tố thành một phép so đúng cho hai đoạn mà đề hỏi.
