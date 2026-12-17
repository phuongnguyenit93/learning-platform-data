# Mô hình hóa chuỗi, đoạn con, tiền tố, hậu tố và chu kỳ

Trong bài thuật toán chuỗi, nhiều lỗi bắt đầu từ việc mô tả đối tượng chưa chính xác: một đoạn có liên tiếp không, cận phải có được lấy không, tiền tố có được bằng cả chuỗi không, hay một chu kỳ có bắt buộc chia hết độ dài?

Trước khi chọn một thuật toán nhanh, cần chuyển câu hỏi thành các vị trí và điều kiện so sánh rõ ràng. Một mô hình đúng giúp viết được lời giải trực tiếp, tạo phản ví dụ nhỏ và biết chính xác phần nào cần tối ưu khi ràng buộc lớn hơn.

Bài học dùng chuỗi đánh chỉ số từ 0 và đoạn nửa mở [l,r). Từ đó xây dựng các khái niệm tiền tố, hậu tố, biên và chu kỳ. Phần cài đặt liệt kê các độ dài biên, suy ra mọi chu kỳ và tìm khối ngắn nhất lặp nguyên lần để tạo thành chuỗi.

## 1. Chuỗi là một dãy có thứ tự

Một chuỗi s độ dài n là dãy:

\[
s[0],s[1],\ldots,s[n-1].
\]

Mỗi s[i] là một phần tử của bảng chữ cái mà bài quy định. Bảng chữ cái có thể là các chữ thường, chữ số, kí hiệu hoặc một tập giá trị khác đã mã hóa.

Ví dụ:

```text
s = ababa

chỉ số:  0 1 2 3 4
phần tử: a b a b a
```

Độ dài n=5. Chỉ số phần tử hợp lệ nằm từ 0 tới 4. Số 5 có thể là một **ranh giới sau chuỗi**, nhưng không phải chỉ số một kí tự của mô hình này.

### Thứ tự và số lần xuất hiện đều có ý nghĩa

Các chuỗi `ab`, `ba` và `aab` khác nhau. Biết tập kí tự xuất hiện là {a,b} chưa phân biệt được chúng. Ngay cả bảng tần suất cũng không phân biệt `ab` và `ba`.

Nếu bài hỏi cấu trúc đoạn, tiền tố hay chu kỳ, thường cần giữ vị trí tương đối của các kí tự. Không thay chuỗi bằng một set hoặc tự sắp xếp kí tự nếu chưa chứng minh phép biến đổi bảo toàn câu hỏi.

### Chuỗi rỗng

Chuỗi rỗng có độ dài 0, kí hiệu là epsilon hoặc `""`. Nó không có kí tự đầu, kí tự cuối hay một vị trí có thể đọc s[i].

Một số khái niệm như tiền tố rỗng vẫn có nghĩa. Một số bài chu kỳ chỉ định nghĩa cho chuỗi không rỗng. Cần nêu quy ước hoặc dựa vào bảo đảm đầu vào, không cố dùng `s[n-1]` khi n=0.

Bài hoàn chỉnh bên dưới bảo đảm n>=1. Những phần nói về đoạn rỗng giúp hiểu cận chỉ số, không mở rộng đầu vào của mã sang chuỗi rỗng qua một cách đọc vốn không nhận được nó.

## 2. Hai quy ước đoạn và cách chuyển đổi

Đoạn nửa mở:

\[
s[l,r)=s[l]s[l+1]\cdots s[r-1],
\qquad 0\le l\le r\le n.
\]

Độ dài là r-l. Cận trái được lấy, cận phải không được lấy.

| Đoạn trên s=`ababa` | Nội dung | Độ dài |
|---|---|---:|
| [0,5) | `ababa` | 5 |
| [0,3) | `aba` | 3 |
| [1,4) | `bab` | 3 |
| [3,5) | `ba` | 2 |
| [2,2) | Chuỗi rỗng | 0 |
| [5,5) | Chuỗi rỗng ở cuối | 0 |

Không dùng r như một chỉ số kí tự được đọc trong vòng `for (i=l; i<r; ++i)`. Với r=n, vòng vẫn an toàn vì chỉ đọc tới n-1.

### Đoạn đóng

Một số đề dùng [L,R], lấy cả hai đầu. Độ dài là R-L+1. Nếu chỉ số cũng bắt đầu từ 0, đoạn đóng [L,R] tương ứng đoạn nửa mở [L,R+1).

Nếu đề dùng **chỉ số từ 1 và hai đầu đều được lấy**, đoạn [L,R] tương ứng trong mã 0-based với:

\[
[L-1,R).
\]

Ví dụ vị trí từ 2 tới 4 của `ababa` là `bab`. Trong mã, đó là [1,4), không phải [1,3) và không phải [2,4).

Đổi quy ước một lần ở biên đọc dữ liệu thường dễ theo dõi hơn việc trừ 1 ở những chỗ khác nhau trong công thức.

### Vị trí và độ dài là hai đại lượng

Đoạn bắt đầu ở l, có độ dài len tương ứng:

\[
[l,l+\operatorname{len}).
\]

Cần có 0<=l<=n và 0<=len<=n-l. Nếu đã biết [l,r), độ dài là r-l.

Đừng truyền cận phải vào một hàm nhận độ dài. Trong C++, `s.substr(l, len)` nhận vị trí bắt đầu và số kí tự cần lấy, không nhận hai cận l,r.

Ví dụ `s.substr(1,3)` lấy [1,4), cho `bab`. Muốn lấy [1,3), tham số độ dài phải là 2.

## 3. Đoạn con, dãy con và tập kí tự

Một đoạn con, thường gọi là substring, gồm các vị trí **liên tiếp**. Một dãy con, thường gọi là subsequence, giữ thứ tự nhưng có thể bỏ qua các vị trí giữa.

Với s=`abcde`:

| Đối tượng | Ví dụ | Quan hệ với s |
|---|---|---|
| Đoạn con | `bcd` | Các vị trí 1,2,3 liên tiếp |
| Dãy con không liên tiếp | `ace` | Các vị trí 0,2,4 giữ thứ tự |
| Không phải dãy con | `ca` | Không thể lấy c rồi quay lại a phía trước |
| Tập kí tự | {a,c,e} | Không mang thứ tự của một dãy |

Mọi đoạn con là một dãy con, nhưng chiều ngược lại không đúng. Đề tìm chuỗi con chung dài nhất có thể đang nói tới đoạn liên tiếp hoặc dãy không liên tiếp tùy cách diễn đạt; phải đọc định nghĩa thay vì chỉ dựa vào tên tiếng Việt.

### Một giá trị đoạn có thể xuất hiện ở nhiều vị trí

Trong `ababa`, nội dung `aba` xuất hiện ở [0,3) và [2,5). Hai lần xuất hiện khác vị trí nhưng có cùng giá trị chuỗi.

Khi đề hỏi số lần xuất hiện, hai vị trí đó có thể được tính hai lần, kể cả chúng chồng lấn. Khi đề hỏi số đoạn con **phân biệt theo nội dung**, `aba` chỉ là một giá trị.

Một thuật toán lưu set các nội dung đoạn giải một đối tượng đếm khác thuật toán đếm các cặp cận. Không thêm hoặc bỏ việc loại trùng nếu đề chưa yêu cầu.

### Có bao nhiêu vị trí đoạn con?

Chuỗi độ dài n có:

\[
\frac{n(n+1)}2
\]

đoạn không rỗng theo vị trí. Với độ dài k từ 1 tới n, có n-k+1 vị trí bắt đầu.

Số nội dung khác nhau có thể nhỏ hơn: `aaaa` có 10 đoạn không rỗng theo vị trí nhưng chỉ 4 nội dung `a`,`aa`,`aaa`,`aaaa`.

Nếu liệt kê cả nội dung của mọi đoạn bằng cách sao chép, số kí tự phải tạo có thể tới:

\[
\sum_{k=1}^{n}k(n-k+1)
=\frac{n(n+1)(n+2)}6=O(n^3).
\]

Có O(n^2) đoạn không có nghĩa việc sao chép toàn bộ chúng cũng chỉ O(n^2). Cách biểu diễn một đoạn bằng hai cận có thể tiết kiệm nhiều dữ liệu.

## 4. So sánh hai đoạn phải kiểm tra cả độ dài

Hai đoạn x=s[l1,r1) và y=s[l2,r2) bằng nhau khi:

1. R1-l1 bằng r2-l2.
2. Với mọi offset từ 0 tới độ dài trừ 1, s[l1+offset]=s[l2+offset].

Một tiền tố chung không đủ để kết luận hai đoạn bằng nhau. `ab` và `aba` cùng hai kí tự đầu nhưng khác độ dài.

Nếu hai đoạn rỗng, chúng bằng nhau về nội dung dù ở hai ranh giới khác nhau. Vòng so sánh có 0 lượt và kết quả đúng là bằng nhau.

### Hàm trực tiếp không sao chép đoạn

```cpp
bool equalSegments(const string& s, int first, int second, int length) {
    for (int offset = 0; offset < length; ++offset) {
        if (s[first + offset] != s[second + offset]) {
            return false;
        }
    }
    return true;
}
```

Hàm giả định hai đoạn có cùng độ dài length và đều nằm trong chuỗi. Nó không tự kiểm tra cận hay so hai độ dài khác nhau. Thời gian xấu nhất O(length), bộ nhớ phụ O(1).

Hai đoạn có thể chồng lấn. Hàm chỉ đọc nên việc cùng một vị trí tham gia cả hai vế không có vấn đề. Không cần tạo hai bản sao chỉ vì chúng giao nhau.

Nếu muốn so các đoạn của hai chuỗi khác nhau, có thể truyền hai chuỗi và các cận tương ứng. Ý nghĩa so sánh kí tự vẫn giữ nguyên, còn độ dài và phạm vi phải được kiểm tra theo từng chuỗi.

## 5. Tiền tố và hậu tố là những đoạn có đầu cố định

Với độ dài k, 0<=k<=n:

\[
\operatorname{prefix}_k(s)=s[0,k),
\]

\[
\operatorname{suffix}_k(s)=s[n-k,n).
\]

Tiền tố bắt đầu ở đầu chuỗi; hậu tố kết thúc ở cuối chuỗi. Một đoạn ở giữa không tự là tiền tố hoặc hậu tố dù nội dung có thể bằng một đoạn đầu hoặc cuối.

Với s=`ababa`:

| K | Tiền tố dài k | Hậu tố dài k |
|---:|---|---|
| 0 | Rỗng | Rỗng |
| 1 | `a` | `a` |
| 2 | `ab` | `ba` |
| 3 | `aba` | `aba` |
| 4 | `abab` | `baba` |
| 5 | `ababa` | `ababa` |

Cả chuỗi là một tiền tố và một hậu tố theo định nghĩa bao hàm. Chuỗi rỗng cũng là một tiền tố và hậu tố.

### Tiền tố thực sự và hậu tố thực sự

Từ proper thường loại cả chuỗi, tức k<n. Có tài liệu còn đặt thêm điều kiện không rỗng, có tài liệu cho phép k=0. Vì vậy khi bài cần liệt kê, hãy nói rõ miền k thay vì chỉ dùng từ “thực sự”.

Bài hoàn chỉnh sẽ liệt kê các độ dài **không rỗng và nhỏ hơn n**, tức 1<=k<n, vừa là tiền tố vừa là hậu tố. Độ dài 0 chỉ dùng nội bộ để làm công thức chu kỳ thống nhất, không được in trong danh sách biên được yêu cầu.

### Vị trí đầu của hậu tố

Hậu tố dài k bắt đầu ở n-k. Không dùng k làm vị trí đầu trừ khi hai số tình cờ bằng nhau.

Với n=7,k=2, hậu tố là [5,7), không phải [2,7). Nếu lấy một chỉ số bắt đầu r rồi muốn độ dài hậu tố, đó lại là n-r.

## 6. Biên: tiền tố bằng hậu tố

Một độ dài b là độ dài biên, thường gọi là border, khi:

\[
s[0,b)=s[n-b,n).
\]

Trong bài, khi nói biên cần liệt kê, ta yêu cầu 1<=b<n. Nội dung biên là chuỗi chung của hai đoạn ấy.

Ví dụ `ababa` có hai biên không rỗng thực sự:

```text
b=1: a
b=3: aba
```

B=5 làm hai đoạn bằng cả chuỗi nhưng bị loại vì yêu cầu b<n. B=0 cho hai đoạn rỗng bằng nhau và hữu ích như một trường hợp quy ước trong công thức, nhưng không nằm trong đầu ra.

### Tiền tố và hậu tố của một biên được phép chồng lấn

Với s=`aaaaa`, b=4 là một biên: [0,4) và [1,5) bằng nhau, dù giao nhau ở ba vị trí.

Không thêm điều kiện 2b<=n nếu đề chỉ hỏi biên. Điều kiện đó sẽ biến bài thành tìm hai đoạn đầu–cuối không giao nhau và bỏ mất những biên đúng dài hơn n/2.

Biên chỉ nói hai đoạn bằng nhau. Nó không bắt buộc phần giữa rỗng, không bắt buộc hai đoạn tách biệt và không tự nói toàn chuỗi được ghép bởi nguyên số bản sao của biên.
## 7. Chu kỳ là điều kiện bằng nhau sau một độ dịch

Với chuỗi không rỗng độ dài n, trong bài này một số p thuộc đoạn 1 tới n là chu kỳ nếu:

\[
s[i]=s[i-p]\quad\text{với mọi }p\le i<n.
\]

Có thể viết tương đương:

\[
s[i]=s[i+p]\quad\text{với mọi }0\le i<n-p.
\]

Chỉ so những vị trí còn nằm trong chuỗi. Không lấy chỉ số theo modulo n và không tự quay về đầu khi i+p>=n.

Ví dụ s=`ababa`, p=2:

```text
vị trí i:       2 3 4
s[i]:           a b a
s[i-2]:         a b a
```

Mọi phép so đều bằng nhau nên 2 là chu kỳ, dù độ dài 5 không chia hết cho 2.

### Ý nghĩa khối cơ sở và phần cuối có thể ngắn

Nếu p là chu kỳ, mỗi vị trí i có cùng kí tự với vị trí i modulo p trong p kí tự đầu. Có thể chứng minh bằng cách liên tục trừ p cho tới khi chỉ số nằm trong [0,p).

Vì thế s là một tiền tố của chuỗi vô hạn tạo bởi việc lặp khối s[0,p):

```text
khối:      ab
lặp:       ab ab ab ab ...
lấy 5 kí tự: ababa
```

Khối cuối có thể chỉ được lấy một phần. Điều kiện chu kỳ không yêu cầu chuỗi kết thúc đúng ở biên khối.

Đây là điểm cần phân biệt với một bài nói “chuỗi bằng k bản sao của một chuỗi ngắn hơn”. Bài đó còn có điều kiện chia hết độ dài.

### P=n luôn là một chu kỳ theo định nghĩa này

Khi p=n, miền chỉ số cần so là rỗng. Không có cặp vị trí nào vi phạm, nên điều kiện đúng.

Đây là chu kỳ tầm thường, không nói chuỗi có một cấu trúc lặp ngắn. Nếu đề chỉ hỏi chu kỳ thực sự nhỏ hơn độ dài, phải loại p=n ở đầu ra.

Trong bài này chỉ xét 1<=p<=n. Không liệt kê p>n dù điều kiện so chỉ số cũng rỗng, và không lấy p=0 vì nó chỉ so mỗi vị trí với chính nó, không thể hiện một độ dịch dương.

### Chu kỳ nhỏ nhất

Chu kỳ nhỏ nhất là số p dương nhỏ nhất thỏa điều kiện. Nó tồn tại với mọi chuỗi không rỗng do p=n luôn hợp lệ.

- `aaaa`: chu kỳ nhỏ nhất 1.
- `ababab`: chu kỳ nhỏ nhất 2.
- `ababa`: chu kỳ nhỏ nhất 2.
- `abcde`: chu kỳ nhỏ nhất 5.

Không kết luận chu kỳ nhỏ nhất là số kí tự phân biệt. `aabb` có hai kí tự khác nhau nhưng không có chu kỳ 2: vị trí 2 là b khác vị trí 0 là a.

## 8. Liên hệ chính xác giữa biên và chu kỳ

Điều kiện p là chu kỳ tương đương hai đoạn dài n-p bằng nhau:

\[
s[0,n-p)=s[p,n).
\]

Đoạn bên trái là tiền tố dài n-p, đoạn bên phải là hậu tố cùng độ dài. Vì vậy:

\[
p\text{ là chu kỳ}
\iff n-p\text{ là độ dài biên},
\]

trong đó cho phép độ dài biên 0 để bao phủ p=n.

### Chứng minh bằng chỉ số

Đặt b=n-p. Nếu có biên dài b, với mọi offset 0<=i<b:

\[
s[i]=s[n-b+i]=s[p+i].
\]

Đó là đúng các phép so của chu kỳ p. Chiều ngược lại dùng cùng các đẳng thức để có tiền tố và hậu tố dài b bằng nhau.

Không phải p là độ dài của chính biên. Nó là **phần bù** n-b. Ví dụ `abcabc` có biên dài 3 và chu kỳ 3, hai số tình cờ bằng nhau; `ababa` có biên dài 3 nhưng chu kỳ tương ứng là 2.

### Liệt kê trên ví dụ

Với s=`ababa`, n=5:

| Độ dài biên b, có thêm b=0 | Chu kỳ p=n-b | Hai đoạn bằng nhau |
|---:|---:|---|
| 3 | 2 | `aba` ở [0,3) và [2,5) |
| 1 | 4 | `a` ở [0,1) và [4,5) |
| 0 | 5 | Hai đoạn rỗng |

Mọi chu kỳ trong miền 1 tới 5 là 2,4,5. Nếu chỉ duyệt biên tăng dần rồi lấy n-b, kết quả chu kỳ sẽ giảm dần. Muốn xuất tăng dần, có thể duyệt trực tiếp p từ 1 tới n và tra cờ biên[n-p].

### Chu kỳ nhỏ nhất và biên dài nhất

Vì p=n-b, p càng nhỏ thì b càng lớn. Với b là biên thực sự dài nhất, cho phép b=0 khi không có biên không rỗng:

\[
p_{\min}=n-b_{\max}.
\]

Không lấy b=n cho công thức này, vì nó sẽ cho p=0 ngoài định nghĩa. Phải giữ điều kiện biên nhỏ hơn cả chuỗi.

Nếu không có biên không rỗng, b_max=0 và chu kỳ nhỏ nhất bằng n. Nếu có biên dài n-1, chu kỳ nhỏ nhất bằng 1 và mọi kí tự đều giống nhau.

### Không phải mọi chu kỳ đều là bội của chu kỳ nhỏ nhất

Chuỗi `abacaba` có biên dài 1 và 3. Các chu kỳ là 4,6,7. Chu kỳ nhỏ nhất 4 không chia hết chu kỳ 6.

Một chu kỳ lớn chỉ yêu cầu so một vùng chồng lấn ngắn. Nó có thể thỏa mà không tuân theo một giả định bội số đơn giản của chu kỳ nhỏ nhất.

Không sinh toàn bộ đáp án bằng cách lấy các bội của p_min mà bỏ qua định nghĩa hoặc một định lý có điều kiện cụ thể. Bản cài bên dưới kiểm tra đúng quan hệ biên cho từng p.

## 9. Lặp nguyên khối cần thêm điều kiện chia hết

Muốn viết:

\[
s=t^k
\]

với t có độ dài p>=1 và k là số nguyên dương, cần và đủ:

1. P là một chu kỳ của s.
2. N chia hết cho p.

Khi đó t=s[0,p) và k=n/p.

Chiều thuận: các bản sao cùng nội dung cho các vị trí lệch p bằng nhau, và độ dài tổng bằng k*p. Chiều ngược: từ tính chu kỳ, s[i]=s[i modulo p]; nếu không có khối cuối bị cắt, toàn bộ s đúng bằng n/p khối đầu.

### Một chu kỳ đúng nhưng không cho lặp nguyên lần

S=`ababa`, n=5,p=2 là chu kỳ, nhưng n%p=1. Không tồn tại k nguyên với s=`ab` lặp k lần vì sẽ có độ dài chẵn.

Những chu kỳ khác 4,5 cũng cho thấy chỉ p=5 chia hết 5. Khối nguyên lần ngắn nhất là cả chuỗi, có một bản sao. Bài yêu cầu ít nhất hai bản sao sẽ kết luận không có cách lặp nguyên khối ngắn hơn.

### Ví dụ lặp nguyên khối

S=`abcabcabc`, n=9, có p=3 là chu kỳ và 9%3=0. Khối `abc` lặp 3 lần tạo toàn bộ chuỗi.

P=6 cũng là chu kỳ vì [0,3)=`abc` bằng [6,9). Tuy nhiên 9%6 khác 0, nên khối dài 6 chỉ lặp một phần ở cuối và không là một cách phân thành các bản sao nguyên lần.

Nếu đề hỏi mọi độ dài khối lặp nguyên, không giữ tất cả chu kỳ không lọc. Nếu đề hỏi mọi chu kỳ theo định nghĩa dịch chỉ số, không chỉ duyệt các ước của n.

### Chu kỳ khác phép xoay vòng

Phép xoay trái p vị trí của s đưa s[p,n) lên trước s[0,p). Ví dụ xoay `ababa` trái 2 cho `abaab`, khác chuỗi ban đầu, dù 2 là một chu kỳ tuyến tính của `ababa`.

Kiểm tra xoay giữ nguyên đòi quan hệ trên các chỉ số vòng tròn, bao gồm những vị trí đi qua cuối chuỗi. Kiểm tra chu kỳ ở phần 7 chỉ so vùng còn nằm trong [0,n).

Không thêm phép modulo n vào mã kiểm tra chu kỳ khi đề chưa yêu cầu vòng tròn. Cách sửa có vẻ tránh vượt chỉ số nhưng đã đổi bài toán.

## 10. Bài toán hoàn chỉnh: biên, chu kỳ và khối lặp

Cho chuỗi s không rỗng, chỉ chứa chữ cái thường tiếng Anh từ a tới z. Cần in:

1. Mọi độ dài b với 1<=b<n mà tiền tố dài b bằng hậu tố dài b.
2. Mọi chu kỳ p thuộc đoạn 1 tới n theo điều kiện s[i]=s[i-p] với p<=i<n.
3. Độ dài p nhỏ nhất sao cho s bằng một số nguyên lần lặp của tiền tố dài p, cùng số lần lặp k=n/p.

Cho phép k=1, nên câu hỏi thứ ba luôn có đáp án p=n nếu không có khối ngắn hơn. Các biên và chu kỳ xuất theo thứ tự tăng dần.

Ràng buộc:

\[
1\le n=|s|\le5000.
\]

Đề chọn giới hạn này cho lời giải so trực tiếp O(n^2). Nếu n lớn tới hàng trăm nghìn hoặc hàng triệu, cần tối ưu phần tìm biên thay vì giữ nguyên hai vòng so kí tự.

### Dữ liệu vào

Một dòng chứa s, không có khoảng trắng. Không có số n riêng; mã lấy độ dài của chính chuỗi đọc được.

### Dữ liệu ra

In năm dòng:

1. Số độ dài biên cần liệt kê.
2. Các độ dài biên tăng dần; dòng rỗng nếu không có.
3. Số chu kỳ trong miền 1 tới n.
4. Các chu kỳ tăng dần.
5. Hai số p,k cho khối lặp nguyên ngắn nhất.

Không in nội dung của mọi biên hoặc khối lặp. Đầu ra chỉ cần các độ dài và số lần lặp.

### Ví dụ

Dữ liệu vào:

```text
ababa
```

Kết quả:

```text
2
1 3
3
2 4 5
5 1
```

Chu kỳ nhỏ nhất là 2, nhưng khối nguyên lần ngắn nhất dài 5. Dòng cuối không được tự lấy chu kỳ nhỏ nhất rồi chia nguyên 5/2 thành số bản sao, vì phép chia bỏ dư không tạo một cách ghép hợp lệ.

### Ví dụ toàn kí tự giống nhau

Dữ liệu vào:

```text
aaaa
```

Kết quả:

```text
3
1 2 3
4
1 2 3 4
1 4
```

Mọi độ dịch dương không vượt độ dài đều là chu kỳ. Nhưng nếu hỏi mọi độ dài khối lặp nguyên của `aaaa`, chỉ 1,2,4 thỏa thêm điều kiện chia hết; 3 không nằm trong danh sách riêng ấy.

## 11. Cài đặt C++17 theo đúng các định nghĩa

```cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

// Hop dong: hai doan cung length, nam tron trong s.
bool equalSegments(const string& s, int first, int second, int length) {
    for (int offset = 0; offset < length; ++offset) {
        if (s[first + offset] != s[second + offset]) {
            return false;
        }
    }
    return true;
}

void printList(const vector<int>& values) {
    for (int i = 0; i < static_cast<int>(values.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << values[i];
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    cin >> s;
    int n = static_cast<int>(s.size());

    vector<char> isBorder(n + 1, false);
    vector<int> borders;

    // Bien rong chi dung noi bo cho chu ky p=n.
    isBorder[0] = true;
    for (int length = 1; length < n; ++length) {
        int suffixStart = n - length;
        if (equalSegments(s, 0, suffixStart, length)) {
            isBorder[length] = true;
            borders.push_back(length);
        }
    }

    vector<int> periods;
    int blockLength = n;
    bool foundBlock = false;
    for (int p = 1; p <= n; ++p) {
        if (!isBorder[n - p]) {
            continue;
        }
        periods.push_back(p);
        if (!foundBlock && n % p == 0) {
            blockLength = p;
            foundBlock = true;
        }
    }

    cout << borders.size() << '\n';
    printList(borders);
    cout << periods.size() << '\n';
    printList(periods);
    cout << blockLength << ' ' << n / blockLength << '\n';
    return 0;
}
```

### Cờ biên rỗng khác danh sách được xuất

IsBorder[0]=true thể hiện tiền tố và hậu tố rỗng bằng nhau. Vòng liệt kê chỉ nhận length từ 1 tới n-1, nên 0 không bị in như một biên không rỗng.

IsBorder[n] không được đặt true trong ý nghĩa đang dùng. Nếu chuyển một biên dài n thành chu kỳ n-n=0, kết quả sẽ sai miền chu kỳ dương.

Với n=1, không có lần so biên không rỗng nào. IsBorder[0] vẫn cho chu kỳ 1 và khối dài 1, nên không cần một nhánh xử lý riêng làm thay định dạng đầu ra.

### Không cần tạo substring để so

EqualSegments đọc hai vùng của cùng s bằng vị trí. Mỗi lần so có thể dừng ngay khi khác, không cấp phát một chuỗi mới.

Dùng `s.substr(0,length)==s.substr(n-length,length)` cũng diễn tả đúng nội dung nếu cận hợp lệ, nhưng tạo các chuỗi tạm có độ dài theo length. Cách biểu diễn bằng cận làm số lần so và bộ nhớ phụ dễ phân tích hơn.

### Mọi chu kỳ được tra từ bảng biên đã hoàn tất

Không vừa kiểm tra một length nhỏ rồi mặc định những length chưa xét là không có biên để xuất chu kỳ. Toàn bộ bảng biên được tính trước, sau đó vòng p mới dùng quan hệ n-p.

Vòng p tăng từ 1 tới n làm periods tăng sẵn, không cần sort. Khối lặp được nhận ở p đầu tiên vừa là chu kỳ vừa chia hết n. Cờ foundBlock giữ lựa chọn nhỏ nhất, tránh ghi đè nó bằng p lớn hơn ở cuối vòng.
## 12. Vì sao lời giải đúng?

### EqualSegments kiểm tra đúng hai vùng cùng độ dài

Mỗi offset tương ứng đúng một cặp vị trí cần bằng nhau. Nếu phát hiện một cặp khác, hai đoạn không thể bằng. Nếu đi hết length cặp mà không khác, mọi kí tự cùng vị trí trong hai đoạn bằng nhau, nên nội dung bằng nhau.

Với lần gọi so biên dài b, vùng đầu là [0,b), vùng sau là [n-b,n). Các chỉ số đều hợp lệ vì 1<=b<n. Hai vùng giao nhau không làm thay đổi phép kiểm tra theo offset.

### Bảng biên không nhận thừa hoặc bỏ sót

Vòng b thử đúng mọi độ dài cần liệt kê từ 1 tới n-1. Một b được nhận khi và chỉ khi hai đoạn theo định nghĩa biên bằng nhau. IsBorder và danh sách vì thế mô tả đúng các độ dài ấy.

Độ dài 0 được đặt riêng theo quy ước hai đoạn rỗng bằng nhau. Nó không sinh thêm một biên ngoài yêu cầu in, nhưng dùng được cho phần chứng minh chu kỳ tầm thường.

### Danh sách chu kỳ chính xác

Với mỗi p từ 1 tới n, b=n-p nằm từ 0 tới n-1. Phần 8 đã chứng minh p là chu kỳ khi và chỉ khi b là biên theo quy ước cho phép b=0.

Do bảng isBorder đã đúng trên toàn miền này, vòng p nhận đúng mọi chu kỳ và không có chu kỳ ngoài miền. Mỗi p được xét một lần, danh sách không trùng và tăng dần.

### Khối lặp nguyên ngắn nhất được chọn đúng

Một p cho phép viết s thành các bản sao nguyên lần của tiền tố dài p khi và chỉ khi p là chu kỳ và n%p=0. Mã chỉ nhận blockLength từ những ứng viên thỏa cả hai.

Vòng p tăng dần và chỉ đặt blockLength ở ứng viên đầu tiên, nên không có ứng viên nhỏ hơn bị bỏ. P=n luôn hợp lệ và chia hết n, nên foundBlock chắc chắn thành true khi kết thúc.

Số lần lặp n/blockLength là số nguyên dương. Không có phép chia cho 0 và không mất một khối cuối bị cắt vì điều kiện chia hết đã được kiểm tra trước.

## 13. Thời gian, bộ nhớ và chi phí ẩn của thao tác chuỗi

Khi so biên dài b, EqualSegments đọc tối đa b cặp kí tự. Tổng số cặp cần so theo cận xấu nhất là:

\[
\sum_{b=1}^{n-1}b=\frac{n(n-1)}2.
\]

Chuỗi toàn một kí tự đạt cận so này vì không lần nào dừng sớm. Những dữ liệu khác nhau ngay từ đầu có thể chạy nhanh hơn, nhưng không thay cận xấu nhất.

Vòng suy chu kỳ và khối lặp O(n). Bộ nhớ isBorder cùng các danh sách kết quả O(n), ngoài chuỗi đầu vào O(n). Tổng thời gian O(n^2), bộ nhớ O(n).

Với n=5000, phần so biên có tối đa 12497500 cặp kí tự, là một lượng cụ thể để đối chiếu giới hạn bài. Không suy một thời gian chạy chính xác từ con số đó trên mọi máy hoặc mọi cách cài.

### Chỉ số và kích thước

N không vượt 5000 nên dùng int cho length,p,offset và các cận là phù hợp. Số lượng biên tối đa n-1, số lượng chu kỳ tối đa n.

Các công thức đếm mọi đoạn hoặc tổng độ dài đoạn có thể lớn hơn nhiều so với n nếu bài mở rộng. Khi cần tính n(n+1)/2 ở giới hạn lớn, phải chuyển kiểu trước phép nhân, chẳng hạn `1LL * n * (n + 1) / 2` nếu long long đủ theo cận mới.

Không dùng kích thước kiểu không dấu rồi trừ một số lớn hơn mà không kiểm tra. Trong C++, s.size() thường trả size_t; biểu thức `s.size()-k` có thể vòng thành một số rất lớn nếu k vượt độ dài. Mã chuyển sang int sau khi có bảo đảm n nhỏ và chỉ dùng các k nằm trong miền hợp lệ.

### So sánh hai chuỗi không phải luôn O(1)

Dù đã có hai đối tượng string, kiểm tra bằng nhau có thể phải đọc toàn bộ nội dung khi chúng có cùng độ dài và giống nhau. Với đoạn dài k, cận theo nội dung là O(k).

Đặt phép so sánh vào hai vòng lặp không làm phần bên trong thành hằng số chỉ vì nó được viết bằng một toán tử `==`. Phải tính số kí tự có thể được đọc hoặc sao chép, đặc biệt trên dữ liệu nhiều kí tự lặp.

### Substr tạo một chuỗi mới

Trong cách dùng string thông thường, `substr` tạo một đối tượng sở hữu nội dung đoạn. Lấy một đoạn dài k có chi phí theo k và cần nơi lưu các kí tự đó.

Nếu trong mỗi lần thử b lại tạo hai substring dài b, cận tổng vẫn O(n^2), nhưng có thêm sao chép và cấp phát so với đọc trực tiếp. Nếu giữ lại mọi bản sao, bộ nhớ cũng có thể tăng theo tổng các độ dài được lưu.

Bài chỉ cần độ dài đáp án, nên biểu diễn bằng cận và đọc trực tiếp tránh lưu những nội dung không cần xuất. Nếu đề yêu cầu thật sự in mọi biên, tổng kích thước đầu ra có thể O(n^2) trên chuỗi toàn một kí tự; khi đó không thể bỏ qua chi phí xuất nội dung.

### Khi n lớn hơn

Lời giải trực tiếp làm rõ định nghĩa và thích hợp với giới hạn bài. Với n rất lớn, cần một cách tìm cấu trúc tiền tố, hậu tố hoặc biên hiệu quả hơn, chẳng hạn các hàm tiền tố hoặc Z trong những bài tương ứng.

Trước khi thay phần tính biên bằng một thuật toán nhanh hơn, giữ nguyên hợp đồng của isBorder: có tính độ dài 0 không, có loại n không và kết quả có đúng theo nội dung chuỗi không. Nếu ý nghĩa bảng đổi, quan hệ suy chu kỳ và bước lọc chia hết cũng phải được đối chiếu lại.

Không cần dùng một kỹ thuật xác suất chỉ để kiểm tra các biên trên giới hạn nhỏ đã phù hợp với phép so chính xác. Nếu về sau dùng hash cho những truy vấn lớn, phải phân biệt việc bằng hash với bằng nội dung và cơ chế kiểm soát va chạm của lời giải đó.

## 14. Phần tử của chuỗi và cách đọc đầu vào

### Bài chữ thường một byte

Trong bài hoàn chỉnh, mỗi phần tử là một chữ a tới z. Với dữ liệu này, độ dài s.size() và chỉ số của std::string khớp số kí tự mà mô hình cần xử lý.

Bảng chữ cái của một bài có thể khác. Không suy dữ liệu chỉ có 26 chữ thường nếu đề cho chữ hoa,chữ số hoặc kí hiệu khác. Hai kí tự A và a khác nhau khi phép so sánh giữ nguyên chữ hoa,chữ thường như thông thường.

Không tự đưa toàn bộ chuỗi về chữ thường, bỏ dấu hoặc bỏ khoảng trắng nếu đề không quy định. Các thao tác ấy có thể làm hai chuỗi vốn khác nhau trở thành bằng nhau hoặc đổi độ dài và vị trí đoạn.

### Văn bản UTF-8

Một std::string lưu các byte. Trong UTF-8, một kí tự như chữ tiếng Việt có dấu có thể chiếm nhiều byte. Chỉ số theo byte không tự là chỉ số theo kí tự người đọc nhìn thấy.

Nếu đề hỏi theo mã Unicode, cần giải mã và chọn một dãy phần tử phù hợp trước khi áp dụng mô hình. Nếu đề hỏi kí tự hiển thị, còn phải xác định cách xử lý những thành phần kết hợp. Một đoạn cắt giữa các byte không tương đương đoạn nguyên kí tự.

Bài này không giải bài tách văn bản tự nhiên. Nó công bố bảng chữ cái a-z để mọi chỉ số trong mã có cùng ý nghĩa với định nghĩa toán học.

### Đọc một từ khác đọc cả dòng

`cin >> s` đọc một token tới khoảng trắng, phù hợp đầu vào không chứa khoảng trắng của bài chính. Nó không đọc một câu có dấu cách thành một chuỗi duy nhất.

Nếu đề cho cả dòng, có thể cần getline và phải xử lý đúng kí tự xuống dòng còn lại sau những lần đọc trước. Không bỏ mọi khoảng trắng tùy tiện bằng một thao tác đọc nếu khoảng trắng là một phần dữ liệu cần so.

Chuỗi rỗng không thể được đưa vào như một token không có kí tự bằng cách đọc `>>` rồi trông chờ độ dài 0 từ một dòng trống. Một bài cho phép rỗng cần định dạng và cách đọc tương ứng.

### Truy cập tại ranh giới

Trong mô hình, các vị trí [0,n) là kí tự dữ liệu. N là ranh giới hợp lệ của đoạn nửa mở, không phải kí tự cần được đưa vào một phép so nội dung.

Không dựa vào kí tự kết thúc nội bộ hay đặc tính riêng của một phép truy cập thư viện để giải thích s[n] như kí tự cuối của chuỗi. Kí tự cuối, khi n>0, là s[n-1]. Các vòng trong mã đều dừng trước cận phải.

Nếu dùng string_view để biểu diễn một vùng không sao chép trong một bài khác, nó còn phụ thuộc thời gian sống và sự ổn định của vùng nhớ nguồn. Một biểu diễn đoạn không sở hữu không tự giữ một bản sao khi chuỗi gốc bị sửa, cấp phát lại hoặc hủy. Cặp cận trong bài cũng chỉ có nghĩa với đúng chuỗi đang được tham chiếu.

## 15. Một quy trình mô hình hóa truy vấn đoạn

Khi gặp một đề mới, có thể viết cụ thể:

1. Dữ liệu là dãy phần tử nào: byte,chữ thường,số nguyên hay đơn vị văn bản khác?
2. Đoạn có liên tiếp không, chỉ số từ 0 hay 1, hai cận đóng hay nửa mở?
3. Đầu ra phân biệt vị trí xuất hiện hay chỉ nội dung khác nhau?
4. Có cho đoạn rỗng,cả chuỗi hoặc hai đoạn chồng lấn không?
5. Cần kiểm tra bằng nhau, cùng tiền tố, lặp tuyến tính hay giữ nguyên sau xoay vòng?
6. Nếu hỏi lặp khối, có bắt buộc chia hết độ dài và có chấp nhận một bản sao không?
7. Có bao nhiêu lần so, mỗi lần có thể đọc bao nhiêu kí tự và có tạo bản sao không?

Sau đó viết một điều kiện chỉ số trực tiếp trước khi tối ưu. Ví dụ kiểm tra p là chu kỳ có thể viết độc lập:

```cpp
bool isPeriod(const string& s, int p) {
    int n = static_cast<int>(s.size());
    if (p < 1 || p > n) {
        return false;
    }
    for (int i = p; i < n; ++i) {
        if (s[i] != s[i - p]) {
            return false;
        }
    }
    return true;
}
```

Hàm này dùng làm một diễn đạt trực tiếp của định nghĩa, không cần biết trước bảng biên. Với p=n, vòng không chạy và trả true đúng quy ước.

Nếu kiểm tra mọi p theo hàm này, tổng thời gian vẫn O(n^2). Trong mã chính, quan hệ với biên tránh việc thực hiện lại một tập phép so tương đương sau khi bảng biên đã có.

### Chuỗi thay đổi thì kết quả nào còn đúng?

Một lần sửa kí tự có thể làm đổi nhiều tiền tố,hậu tố,biên và chu kỳ. Danh sách đã tính thuộc đúng nội dung s ở thời điểm đó.

Đổi riêng s[i] rồi dùng lại isBorder cũ không tự duy trì kết quả. Một bài cập nhật chuỗi cần cách xây lại hoặc một cấu trúc được thiết kế cho loại cập nhật và truy vấn cụ thể.

Ngược lại, chỉ đổi cách đánh số từ 1 sang 0 không đổi nội dung hay các độ dài, nếu chuyển mọi vị trí nhất quán. Độ dài biên và độ dịch chu kỳ không phải chỉ số vị trí để cũng trừ 1 theo cùng cách.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi mọi dãy giữ thứ tự là đoạn con | Chấp nhận vị trí không liên tiếp | Phân biệt substring với subsequence |
| Dùng r-l+1 cho [l,r) | Lệch một phần tử | Độ dài khoảng nửa mở là r-l |
| Đổi [L,R] 1-based thành [L-1,R-1) | Bỏ kí tự cuối | Cận nửa mở 0-based là [L-1,R) |
| Truyền cận phải làm tham số thứ hai của substr | Lấy sai số kí tự | Truyền độ dài r-l |
| Hậu tố dài k bắt đầu ở k | Chọn sai vùng cuối | Bắt đầu ở n-k |
| Chỉ so phần chung rồi kết luận hai đoạn bằng nhau | Một đoạn có thể dài hơn | Kiểm tra bằng độ dài trước |
| Loại hai đoạn chồng lấn khỏi bài biên | Mất các biên dài đúng | Biên không có điều kiện không giao nhau trừ khi đề nói |
| In cả b=n khi đề cần biên thực sự | Thêm đáp án tầm thường ngoài yêu cầu | Giới hạn b<n |
| Bỏ biên rỗng trong công thức nhưng quên p=n | Mất chu kỳ tầm thường | Giữ b=0 nội bộ hoặc xử lý p=n riêng |
| Gọi b là chu kỳ thay vì n-b | Sai khi hai số không tình cờ bằng nhau | Dùng đẳng thức hai đoạn với độ dịch p |
| Chỉ thử p chia hết n cho mọi bài chu kỳ | Bỏ chu kỳ tuyến tính có khối cuối ngắn | Phân biệt chu kỳ với lặp nguyên khối |
| Có chu kỳ p thì in n/p bản sao dù có dư | Không tạo đúng chuỗi | Kiểm tra n%p=0 nếu cần khối nguyên lần |
| Chỉ sinh bội của chu kỳ nhỏ nhất | Có thể bỏ những chu kỳ lớn khác | Kiểm tra định nghĩa hoặc tra bảng biên |
| Dùng chỉ số modulo n khi kiểm tra chu kỳ tuyến tính | Đổi sang điều kiện vòng tròn | Chỉ so khi hai vị trí còn trong chuỗi |
| Đánh đồng số đoạn với số nội dung phân biệt | Đếm trùng hoặc loại trùng sai | Xác định đối tượng của đầu ra |
| Coi substr hoặc so == luôn hằng số | Đánh giá thiếu thời gian | Tính số kí tự đọc và sao chép |
| Giữ mọi nội dung đoạn dù chỉ cần độ dài | Có thể tăng bộ nhớ và công việc lớn | Lưu cận hoặc độ dài khi đủ dùng |
| Dùng size_t trừ k chưa hợp lệ | Có thể tạo chỉ số rất lớn | Kiểm tra miền trước phép trừ |
| Cin >> được dùng cho dòng có dấu cách | Chỉ đọc một phần dữ liệu | Chọn cách đọc khớp định dạng |
| Coi một byte UTF-8 là một kí tự hiển thị | Cắt sai vị trí văn bản | Xác định đơn vị phần tử trước khi đánh chỉ số |
| Sửa s nhưng giữ kết quả biên cũ | Trả dữ liệu của nội dung trước | Xây lại hoặc dùng phương pháp cập nhật phù hợp |

Một ca như `ababab` có biên dài 3 không đúng: tiền tố dài 3 là `aba`, hậu tố dài 3 là `bab`. Chính ví dụ này cho thấy không nên đoán biên từ một khối quen thuộc. Các biên không rỗng thực sự của nó dài 2 và 4; chu kỳ tương ứng dài 4 và 2, cùng chu kỳ tầm thường 6.

Khi gỡ lỗi, hãy viết rõ hai đoạn đang so và các vị trí của chúng. Một phép so cài hoàn toàn đúng vẫn có thể trả lời sai câu hỏi nếu cận hoặc độ dài đưa vào đã sai.
## 17. Bộ ca tự kiểm thử

Các chuỗi trong bảng độc lập và không rỗng. Danh sách biên chỉ gồm độ dài 1 tới n-1; danh sách chu kỳ gồm cả n.

| S | Biên | Chu kỳ | Khối nguyên ngắn nhất: p,k |
|---|---|---|---|
| `a` | Không có | 1 | 1,1 |
| `ab` | Không có | 2 | 2,1 |
| `aa` | 1 | 1,2 | 1,2 |
| `abcde` | Không có | 5 | 5,1 |
| `aaaaa` | 1,2,3,4 | 1,2,3,4,5 | 1,5 |
| `ababa` | 1,3 | 2,4,5 | 5,1 |
| `ababab` | 2,4 | 2,4,6 | 2,3 |
| `abcabc` | 3 | 3,6 | 3,2 |
| `abcab` | 2 | 3,5 | 5,1 |
| `aabaa` | 1,2 | 3,4,5 | 5,1 |
| `abacaba` | 1,3 | 4,6,7 | 7,1 |

Mỗi dòng kiểm tra một điểm khác nhau. `aaaaa` có những biên chồng lấn dài. `ababa` có chu kỳ ngắn nhưng không lặp nguyên khối ngắn hơn cả chuỗi. `abacaba` bác bỏ quy tắc sinh mọi chu kỳ bằng bội của chu kỳ nhỏ nhất.

### Ca một kí tự và dòng danh sách rỗng

Dữ liệu vào:

```text
a
```

Kết quả đúng năm dòng:

```text
0

1
1
1 1
```

Dòng thứ hai rỗng nhưng không bị bỏ khỏi định dạng. Một kí tự không có biên không rỗng thực sự; nó vẫn có chu kỳ 1 và là một bản sao nguyên lần của chính nó.

Nếu mã đọc phần tử đầu của danh sách biên để tính mọi thứ, ca này sẽ làm lộ giả thiết danh sách không rỗng. Mã bài dùng bảng isBorder và p=n nên không cần giả thiết đó.

### Ca lặp nguyên khối và nhiều chu kỳ

Dữ liệu vào:

```text
ababab
```

Kết quả:

```text
2
2 4
3
2 4 6
2 3
```

P=4 là một chu kỳ nhưng không chia hết n=6. Nó phải có mặt ở dòng chu kỳ, nhưng không làm dòng cuối trở thành khối dài 4.

Biên dài 4 và chu kỳ 2 so vùng [0,4) với [2,6), hai đoạn chồng lấn. Cấm chồng lấn sẽ mất đáp án này và có thể tính sai chu kỳ nhỏ nhất.

### Đối chiếu chu kỳ trực tiếp, không suy từ bảng biên

Trên chuỗi nhỏ, thử mọi p từ 1 tới n bằng vòng so s[i] với s[i-p] ở phần 15. So danh sách nhận được với periods của lời giải chính.

Cách tham chiếu này đọc trực tiếp định nghĩa chu kỳ, không dùng isBorder[n-p]. Nó có thể phát hiện việc lấy nhầm b=p, lệch một chỉ số hậu tố hoặc bỏ trường hợp p=n.

Với mỗi p bị loại, có thể ghi một vị trí i mà s[i]!=s[i-p] làm bằng chứng phản ví dụ. Với p được nhận, kiểm tra toàn bộ các cặp cần so, không chỉ một hoặc hai vị trí đầu.

Không thêm điều kiện n%p==0 vào tham chiếu chu kỳ. Điều kiện đó thuộc câu hỏi lặp nguyên khối, nếu thêm nhầm thì hai phía đang so hai đối tượng khác nhau.

### Đối chiếu biên bằng nội dung trên dữ liệu nhỏ

Với từng b từ 1 tới n-1, tạo hoặc liệt kê trực tiếp b kí tự đầu và b kí tự cuối, rồi so nội dung. Trên dữ liệu nhỏ có thể dùng substr để cách kiểm tra dễ đọc dù có sao chép.

Trước hết đối chiếu cận hậu tố n-b và độ dài b. Nếu mã tham chiếu chép lại cùng một công thức sai của lời giải chính, việc hai kết quả bằng nhau không xác nhận được mô hình.

Có thể vẽ bảng chỉ số cho một ca ngắn như `aabaa` để kiểm tra bằng tay:

```text
chỉ số: 0 1 2 3 4
chuỗi:  a a b a a

b=2: [0,2) = aa, [3,5) = aa
b=3: [0,3) = aab, [2,5) = baa
```

B=2 đúng, b=3 sai. Không suy biên dài hơn từ việc biên ngắn hơn đã đúng.

### Đối chiếu khối lặp bằng cách ghép lại

Trên chuỗi nhỏ, với mỗi p chia hết n:

1. Lấy t là p kí tự đầu.
2. Ghép n/p bản sao t để tạo một chuỗi tham chiếu.
3. So chuỗi đó với s.
4. Lấy p nhỏ nhất tạo đúng s.

Cách này trực tiếp theo định nghĩa lặp nguyên lần, không chỉ dựa vào tên gọi period. Nó có thể tốn nhiều sao chép nhưng phù hợp một đối chiếu nhỏ.

Với kết quả p,k được mã xuất, cần có p>=1,k>=1,p*k=n và mọi vị trí i thỏa s[i]=s[i%p]. Ngoài xác nhận kết quả hợp lệ, thử mọi p nhỏ hơn phù hợp để xác nhận tính nhỏ nhất.

Nếu đề sửa thành ít nhất hai bản sao, phải kiểm tra k>=2 và chấp nhận trường hợp không có đáp án. Không giữ quy tắc luôn có p=n của bài cho phép k=1 rồi báo một lần lặp là cấu trúc lặp thật sự theo đề mới.

### Kiểm thử nhiều chuỗi nhỏ

Có thể liệt kê mọi chuỗi trên bảng chữ cái nhỏ như {a,b} tới một độ dài nhỏ, rồi so ba loại kết quả với các định nghĩa trực tiếp. Bảng chữ cái nhỏ tạo nhiều lần lặp, nhiều biên chồng lấn và các khối cuối bị cắt.

Cũng cần các chuỗi có nhiều kí tự khác nhau để đi qua nhánh dừng sớm trong so sánh. Chỉ thử chuỗi toàn a có thể không làm lộ việc đọc sai vùng mà tình cờ các kí tự đều giống nhau.

Một dữ liệu ngẫu nhiên dài thường có ít biên. Nó không thay được các ca có cấu trúc như `ababa`,`ababab` hoặc chuỗi toàn cùng kí tự, vốn làm lộ các lỗi chia hết và cận phức tạp nhất.

### Các bất biến của kết quả

Với n>=1:

- Mọi biên được in nằm trong đoạn 1 tới n-1, không trùng và tăng dần.
- Mọi chu kỳ được in nằm trong đoạn 1 tới n, không trùng và tăng dần.
- P=n luôn có trong danh sách chu kỳ.
- Số chu kỳ bằng số biên không rỗng thực sự cộng 1.
- Mỗi biên b được in tương ứng một chu kỳ n-b, và mỗi chu kỳ p<n tương ứng một biên n-p.
- Chu kỳ nhỏ nhất bằng n trừ biên lớn nhất, dùng biên 0 khi danh sách biên không rỗng không tồn tại.
- BlockLength có trong periods và chia hết n.

Với n>1, p=1 là chu kỳ khi và chỉ khi mọi kí tự giống nhau. Với mọi n>=1, khối lặp ngắn nhất dài 1 cũng tương đương toàn chuỗi là cùng một kí tự.

Những bất biến giúp tìm lỗi nhưng không đủ riêng lẻ chứng minh mọi phép so đúng. Một bảng biên sai vẫn có thể sinh một danh sách chu kỳ giữ đầy đủ quan hệ số lượng theo cùng bảng ấy. Cần một đối chiếu trực tiếp không dùng lại bảng sai.

### Các phép biến đổi giữ cấu trúc

Một ánh xạ một–một từ những kí tự đang xuất hiện sang những nhãn mới giữ mọi quan hệ bằng nhau theo vị trí. Vì vậy các độ dài biên,chu kỳ và khối lặp ngắn nhất giữ nguyên.

Đảo ngược toàn chuỗi cũng giữ tập độ dài biên và tập chu kỳ: các phép bằng nhau giữa đầu,cuối hoặc giữa hai vị trí cách p chỉ đổi chiều chỉ số. Kết quả p,k của khối nguyên ngắn nhất vì thế giữ nguyên, dù nội dung khối được phản chiếu tương ứng.

Ngược lại, hoán vị tùy ý các kí tự theo vị trí có thể thay mọi cấu trúc đó. Đổi `abab` thành `aabb` giữ tần suất nhưng mất chu kỳ 2. Không dùng bảng tần suất như một đại diện đầy đủ cho bài.

Cũng không coi nối thêm kí tự sẽ giữ mọi chu kỳ cũ. P chỉ là chu kỳ của một tiền tố nếu những phép so trong vùng đó đúng; kí tự mới có thể tạo một cặp vi phạm chưa từng được xét.

### Kiểm tra giới hạn lớn trong phạm vi bài

Chuỗi 5000 kí tự giống nhau kiểm tra trường hợp mọi phép so biên đi tới cuối và danh sách có kích thước lớn. Một chuỗi lặp khối ngắn rồi cắt dở ở cuối kiểm tra khác biệt giữa chu kỳ và lặp nguyên lần.

Một chuỗi khác nhau sớm ở phần đầu–cuối có thể chạy rất nhanh nhờ dừng sớm, nhưng không dùng thời gian của riêng ca đó để gọi lời giải O(n). Cận xấu nhất vẫn là tổng b phép so theo mọi độ dài b.

Nếu tăng n tới mức không còn đáp ứng, phần cần thay là cách tính thông tin chuỗi, không phải chỉ reserve một vector hoặc tắt đồng bộ nhập xuất. Những thay đổi hệ số không loại được số lần so cỡ n^2.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Đoạn [l,r) dài bao nhiêu và có lấy s[r] không?

Dài r-l và không lấy s[r]. Với r=n, n là ranh giới sau kí tự cuối, còn chỉ số kí tự cuối là n-1 khi chuỗi không rỗng.

### Câu 2. Đoạn [L,R] theo chỉ số từ 1 chuyển sang mã ra sao?

Thành [L-1,R) theo chỉ số từ 0. Chỉ giảm cận trái khi chuyển sang khoảng nửa mở; độ dài giữ R-L+1.

### Câu 3. `ace` trong `abcde` là đoạn con hay dãy con?

Là dãy con vì giữ thứ tự nhưng bỏ qua b,d. Nó không là đoạn liên tiếp. Mọi đoạn là dãy con, nhưng một dãy con chưa chắc là đoạn.

### Câu 4. Hai lần `aba` trong `ababa` có được chồng lấn không?

Có theo cách đếm lần xuất hiện đoạn thông thường nếu đề không cấm chồng lấn. Chúng ở [0,3) và [2,5), cùng nội dung nhưng khác vị trí.

### Câu 5. Hậu tố dài k bắt đầu ở đâu?

Ở n-k, kết thúc tại ranh giới n. K là độ dài, không phải vị trí bắt đầu.

### Câu 6. Tiền tố và hậu tố tạo biên có bắt buộc không giao nhau không?

Không. Chỉ cần bằng nhau và thỏa miền độ dài của đề. Biên dài n-1 trong chuỗi toàn cùng kí tự là một ví dụ giao nhau rất lớn.

### Câu 7. P=2 có phải chu kỳ của `ababa` không dù 2 không chia hết 5?

Có theo định nghĩa chu kỳ tuyến tính. Các vị trí cách 2 trong chuỗi bằng nhau. Điều kiện chia hết chỉ thêm khi muốn ghép toàn chuỗi từ các khối nguyên lần.

### Câu 8. Biên dài b cho chu kỳ dài bao nhiêu?

Bằng n-b, vì tiền tố dài b bằng hậu tố bắt đầu ở n-b. Bản thân b không phải luôn là chu kỳ tương ứng.

### Câu 9. Vì sao n luôn là chu kỳ của chuỗi không rỗng?

Không có vị trí i nào thỏa n<=i<n, nên không có cặp so sánh vi phạm. Nó là chu kỳ tầm thường và được giữ hoặc loại tùy yêu cầu đầu ra.

### Câu 10. Có chu kỳ p đã đủ để viết s thành n/p bản sao không?

Chưa. Cần n%p=0; nếu còn dư, chuỗi chỉ có thể kết thúc ở một phần của khối tiếp theo. Phép chia nguyên không biến phần dư thành một bản sao đầy đủ.

### Câu 11. Tại sao không coi so hai substring là O(1)?

Tạo substring có thể sao chép theo độ dài, và kiểm tra bằng nhau có thể phải đọc toàn bộ hai vùng. Phải tính số kí tự được xử lý, không chỉ số toán tử viết trong mã.

### Câu 12. Std::string có luôn đánh chỉ số theo kí tự người đọc nhìn thấy không?

Không. Nó lưu byte; văn bản UTF-8 có thể dùng nhiều byte cho một kí tự và còn có cách kết hợp dấu. Bài a-z tránh khác biệt đó bằng bảng chữ cái đã công bố.

Mô hình hóa chuỗi bắt đầu từ đơn vị phần tử, cận đoạn và quan hệ bằng nhau theo vị trí. Tiền tố,hậu tố và biên là những đoạn có vị trí đầu–cuối xác định; chu kỳ là một điều kiện dịch chỉ số; lặp nguyên khối thêm ràng buộc chia hết. Giữ những định nghĩa đó nhất quán giúp lời giải trực tiếp, dữ liệu kiểm thử và những thuật toán nhanh hơn về sau trả lời cùng một câu hỏi.