# Tính LCP và hiểu quan hệ giữa các hậu tố kề nhau

Suffix array sắp các hậu tố theo thứ tự từ điển, nhưng chỉ biết thứ tự chưa cho biết chúng giống nhau bao nhiêu kí tự ở đầu. Mảng LCP bổ sung độ dài tiền tố chung của các hậu tố đứng cạnh nhau. Từ n-1 quan hệ kề nhau, có thể suy ra độ khớp của bất kỳ hai hậu tố bằng một phép lấy nhỏ nhất trên đoạn hạng.

Nếu tính từng LCP bằng so kí tự lại từ đầu, dữ liệu nhiều lặp có thể làm tổng thời gian tăng tới O(n^2). Thuật toán Kasai dùng quan hệ giữa hậu tố tại vị trí i và i+1 để tính toàn bộ LCP trong O(n), sau khi đã có suffix array.

Bài học thống nhất quy ước LCP với hậu tố **đứng trước**, giải thích tính liên tiếp của các nhóm hậu tố chung tiền tố, rồi xây lời giải C++17 tính LCP, số đoạn con phân biệt và độ dài đoạn con lặp dài nhất. Chi phí xây suffix array được tách khỏi chi phí Kasai để đánh giá đúng toàn bộ lời giải theo ràng buộc.

## 1. LCP là độ dài tiền tố chung

Với hai chuỗi x,y, LCP(x,y) là số kí tự liên tiếp bằng nhau kể từ đầu hai chuỗi, dừng ở kí tự khác nhau đầu tiên hoặc khi hết một chuỗi.

Ví dụ:

```text
LCP("anana", "ana") = 3
LCP("banana", "band") = 3
LCP("abc", "xbc") = 0
LCP("aa", "aa") = 2
```

Độ dài này không phải độ dài đoạn con chung dài nhất ở vị trí bất kỳ và cũng không phải số kí tự giống nhau nếu được bỏ qua các kí tự giữa chừng.

Cho chuỗi s độ dài n. Hậu tố bắt đầu tại i là s[i,n). Gọi SA là suffix array của s, tức hoán vị các vị trí 0 tới n-1 theo thứ tự hậu tố tăng dần.

### Quy ước trong bài

Mảng LCP có đúng n phần tử:

\[
LCP[0]=0,
\]

và với 1<=r<n:

\[
LCP[r]=\operatorname{LCP}\bigl(s[SA[r-1],n),\ s[SA[r],n)\bigr).
\]

R ở đây là **hạng trong suffix array**, không phải vị trí bắt đầu của một hậu tố trong chuỗi gốc.

LCP[0]=0 là ô đệm vì hậu tố đứng đầu không có hậu tố đứng trước. Nó không nói rằng hậu tố đó không khớp với chính nó; LCP của một hậu tố với chính nó bằng toàn bộ độ dài hậu tố.

### Một quy ước khác cũng thường gặp

Có tài liệu đặt LCPnext[r] giữa SA[r] và SA[r+1], với n-1 phần tử. Khi ấy:

\[
LCPnext[r]=LCP[r+1].
\]

Hai cách lưu đều hợp lệ nhưng làm lệch chỉ số của công thức truy vấn và vòng lặp. Bài này dùng nhất quán mảng n phần tử với hậu tố đứng trước. Khi chuyển mã từ một nguồn khác, cần xác định ô LCP đang nối **cặp hạng nào**.

## 2. Ví dụ đầy đủ với `banana`

Chuỗi s=`banana` có n=6. Suffix array là:

```text
SA = [5, 3, 1, 0, 4, 2]
```

| Hạng r | SA[r] | Hậu tố | Hậu tố ngay trước | LCP[r] |
|---:|---:|---|---|---:|
| 0 | 5 | a | Không có | 0 |
| 1 | 3 | ana | a | 1 |
| 2 | 1 | anana | ana | 3 |
| 3 | 0 | banana | anana | 0 |
| 4 | 4 | na | banana | 0 |
| 5 | 2 | nana | na | 2 |

Vì vậy:

```text
LCP = [0, 1, 3, 0, 0, 2]
```

LCP[2]=3 mô tả hai hậu tố bắt đầu ở các vị trí 3 và 1. Nó không phải LCP của hậu tố bắt đầu ở 1 và 2 chỉ vì hai số 1,2 xuất hiện trong công thức r-1,r.

### Mảng hạng nghịch đảo

Tạo rank theo:

\[
rank[SA[r]]=r.
\]

Với ví dụ trên:

```text
vị trí i:  0 1 2 3 4 5
rank[i]:   3 2 5 1 4 0
```

SA đi từ hạng tới vị trí. Rank đi từ vị trí tới hạng. Thuật toán Kasai cần cả hai vì nó duyệt vị trí chuỗi theo i=0,1,...,n-1, nhưng tìm láng giềng bằng hạng từ điển.

## 3. Vì sao các hậu tố kề nhau mang đủ thông tin?

### Các chuỗi chung một tiền tố nằm liên tiếp khi sắp

Xét một chuỗi p. Trong một tập chuỗi được sắp theo thứ tự từ điển, những chuỗi bắt đầu bằng p tạo thành một khoảng liên tiếp.

Giả sử hai chuỗi x,z đều bắt đầu bằng p và x<y<z. Nếu y khác p trước khi đọc hết p, kí tự khác đầu tiên sẽ làm y nhỏ hơn cả x,z hoặc lớn hơn cả x,z. Nếu y kết thúc trước khi đọc hết p, y là một tiền tố thực sự của p và cũng đứng trước cả hai.

Do đó y phải bắt đầu bằng p. Suy ra mọi hậu tố nằm giữa hai hậu tố chung tiền tố p cũng có tiền tố đó.

Đây là tính chất về **thứ tự từ điển**. Các vị trí bắt đầu của các hậu tố trong văn bản không nhất thiết gần nhau.

### LCP của hai hậu tố bằng giá trị nhỏ nhất giữa chúng

Lấy hai hạng a<b. Khi ấy:

\[
\operatorname{LCP}\bigl(s[SA[a],n),s[SA[b],n)\bigr)
=\min_{r=a+1}^{b}LCP[r].
\]

Hai đầu đều được lấy trong phép min. LCP[0] không tham gia vì ô đó không nối hai hậu tố thật.

**Chiều thứ nhất:** gọi h là LCP của hai hậu tố ngoài cùng. Mọi hậu tố trong khoảng hạng [a,b] cùng bắt đầu bằng tiền tố dài h, nên mọi cặp kề nhau có LCP ít nhất h. Vì vậy giá trị min không nhỏ hơn h.

**Chiều thứ hai:** gọi m là giá trị min. Mỗi cặp hậu tố kề nhau cùng có m kí tự đầu bằng nhau. Theo chuỗi các cặp từ a tới b, hai hậu tố ngoài cùng cũng có cùng m kí tự đầu. Vì vậy h không nhỏ hơn m.

Hai chiều cho h=m. Công thức không lấy min của chỉ hai ô đầu–cuối mà lấy mọi ô nối các cặp kề nhau trong khoảng.

### Ví dụ truy vấn khoảng hạng

Trong `banana`, các hậu tố hạng 0,1,2 là `a`, `ana`, `anana`. LCP của `a` với `anana` là:

\[
\min(LCP[1],LCP[2])=\min(1,3)=1.
\]

Dù `ana` và `anana` khớp 3 kí tự, toàn nhóm chỉ có tiền tố chung dài 1. Giá trị nhỏ nhất đóng vai trò nút thắt của cả khoảng.

Với hai vị trí nguồn i,j khác nhau, lấy a=min(rank[i],rank[j]), b=max(rank[i],rank[j]) rồi truy vấn đoạn LCP[a+1..b]. Nếu i=j, trả n-i riêng; khi đó không có cặp kề nào để lấy min trên một khoảng rỗng.

## 4. Tính từng cặp trực tiếp có thể tốn bậc hai

Khi đã có SA, một cách dễ hiểu là với mỗi r>=1:

1. Lấy i=SA[r],j=SA[r-1].
2. Đặt h=0.
3. Tăng h trong khi còn kí tự ở cả hai hậu tố và s[i+h]=s[j+h].
4. Ghi LCP[r]=h.

Một lần so có thể mất O(n). Trên chuỗi toàn a dài n, các hậu tố từ ngắn tới dài có LCP:

```text
0, 1, 2, ..., n-1
```

Tổng số lần so thành công là n(n-1)/2, nên bước tính LCP trực tiếp mất O(n^2).

Cấu trúc thứ tự SA không tự làm các phép so dài thành O(1). Muốn tuyến tính, cần dùng lại một phần kết quả giữa các cặp, thay vì đặt h=0 ở mọi lần.

## 5. Ý tưởng Kasai: bỏ kí tự đầu thì còn khớp ít nhất h-1

Giả sử hậu tố s[i,n) có hậu tố đứng trước là s[j,n), và hai hậu tố khớp h kí tự đầu.

Nếu h>=2, bỏ kí tự đầu ở cả hai cho:

\[
\operatorname{LCP}\bigl(s[i+1,n),s[j+1,n)\bigr)\ge h-1.
\]

Hai hậu tố mới còn ít nhất h-1 kí tự khớp. Nếu h=0 hoặc h=1, một cận dưới 0 luôn hợp lệ nên không cần giữ kí tự nào.

Tuy nhiên, thuật toán ở vị trí i+1 sẽ so với **hậu tố đứng trước của i+1**, không chắc là j+1. Cần giải thích vì sao cận h-1 vẫn dùng được với láng giềng mới.

### Hậu tố đứng trước mới cũng có phần khớp đó

Khi h>=2, s[i,n) và s[j,n) có cùng kí tự đầu. Bỏ kí tự giống nhau giữ thứ tự từ điển của hai hậu tố còn lại, nên:

\[
s[j+1,n)<s[i+1,n).
\]

Gọi s[k,n) là hậu tố ngay trước s[i+1,n). Nó nằm giữa s[j+1,n) và s[i+1,n), hoặc chính là s[j+1,n).

Hai đầu cùng có tiền tố dài h-1, nên tính liên tiếp của nhóm chung tiền tố cho thấy s[k,n) cũng có tiền tố dài h-1 đó. Vậy:

\[
\operatorname{LCP}\bigl(s[i+1,n),s[k,n)\bigr)\ge h-1.
\]

Đây là cận dưới cho đúng cặp mà Kasai sẽ tính ở vòng kế tiếp. Không cần j+1 và i+1 phải đứng kề nhau trong suffix array.

Trường hợp hậu tố mới ở hạng 0 không có láng giềng trước thì xử lý riêng. Khi một cận dương như trên tồn tại, đã có một hậu tố nhỏ hơn nó, nên nó không thể ở hạng 0.

### Phần giữ lại là cận dưới, chưa phải kết quả cuối

Kasai khởi đầu phép so tại h=max(h_cũ-1,0), bỏ qua những kí tự đã biết chắc bằng nhau. Nó vẫn so thêm tới khi khác hoặc chạm cuối một hậu tố.

Không ghi luôn giá trị h cũ trừ 1 làm LCP mới. Cặp láng giềng mới có thể khớp dài hơn cận đó.

Cũng không giảm chỉ số i hay quay lại vị trí trước trong văn bản. Thuật toán đi i tăng dần và dùng mảng rank để chọn đúng đối tác cần so.

## 6. Các bước của thuật toán Kasai

Đầu vào là s và một suffix array đúng của s, đã bỏ sentinel nếu cách xây có dùng sentinel.

1. Tạo rank[SA[r]]=r trong O(n).
2. Đặt h=0.
3. Với i từ 0 tới n-1:
   - Lấy r=rank[i]. Nếu r=0, không có hậu tố trước: đặt h=0 rồi sang i tiếp theo.
   - Lấy j=SA[r-1].
   - Từ h hiện tại, so thêm trong khi i+h<n, j+h<n và hai kí tự bằng nhau.
   - Ghi LCP[r]=h.
   - Nếu h>0, giảm h một đơn vị để giữ cận dưới cho i+1.

Mảng LCP được khởi tạo toàn 0 nên LCP[0] giữ đúng quy ước. Mỗi cặp kề được xử lý đúng một lần, khi i là vị trí của hậu tố có hạng r>=1.

### Hàm C++17

```cpp
#include <string>
#include <vector>
using namespace std;

// suffixArray la SA dung, gom cac vi tri 0..n-1, khong co sentinel.
vector<int> buildLCP(const string& s, const vector<int>& suffixArray) {
    int n = static_cast<int>(s.size());
    vector<int> rank(n);
    vector<int> lcp(n, 0);

    for (int r = 0; r < n; ++r) {
        rank[suffixArray[r]] = r;
    }

    int h = 0;
    for (int i = 0; i < n; ++i) {
        int r = rank[i];
        if (r == 0) {
            h = 0;
            continue;
        }

        int j = suffixArray[r - 1];
        while (i + h < n && j + h < n && s[i + h] == s[j + h]) {
            ++h;
        }
        lcp[r] = h;
        if (h > 0) {
            --h;
        }
    }
    return lcp;
}
```

Hàm cũng trả mảng rỗng khi s và SA đều rỗng. Nhưng hợp đồng quan trọng là SA phải đúng kích thước, đúng miền chỉ số và đúng thứ tự hậu tố. Hàm không kiểm chứng lại đầu vào SA.

Một hoán vị bất kỳ của 0 tới n-1 chưa đủ: cận giữ lại h-1 dựa vào tính kề nhau trong thứ tự từ điển. Nếu truyền một thứ tự sai, hàm có thể bỏ qua các kí tự chưa chắc bằng nhau và trả số sai, dù không vượt cận mảng.
## 7. Theo dõi Kasai trên `banana`

Vẫn dùng SA=[5,3,1,0,4,2]. Thuật toán không duyệt SA từ trái sang phải để so lại mỗi cặp, mà duyệt vị trí i của chuỗi gốc.

| I | Rank[i] | J là hậu tố trước | H lúc bắt đầu so thêm | LCP tìm được | H giữ cho vòng sau |
|---:|---:|---:|---:|---:|---:|
| 0 | 3 | 1 | 0 | 0 | 0 |
| 1 | 2 | 3 | 0 | 3 | 2 |
| 2 | 5 | 4 | 2 | 2 | 1 |
| 3 | 1 | 5 | 1 | 1 | 0 |
| 4 | 4 | 0 | 0 | 0 | 0 |
| 5 | 0 | Không có | 0 | Ô đệm 0 | 0 |

Ở i=1, `anana` và `ana` khớp 3 kí tự, nên ghi LCP[2]=3 và giữ h=2.

Ở i=2, cặp mới là `nana` và `na`. Hai kí tự đầu đã được bảo đảm, không cần đọc lại; hậu tố `na` hết ngay sau phần đó. Ghi LCP[5]=2 rồi giữ h=1.

Ở i=3, cặp mới là `ana` và `a`. Một kí tự được giữ lại đủ để chạm cuối hậu tố ngắn, nên ghi LCP[1]=1.

Kết quả được điền vào các ô theo hạng r, theo thứ tự 3,2,5,1,4, chứ không theo thứ tự i. Sau vòng lặp, mảng vẫn là:

```text
0 1 3 0 0 2
```

Không đặt LCP[i]=h trong vòng duyệt i nếu định nghĩa LCP đang theo hạng. Điều đó sẽ tạo một mảng khác hợp đồng đã chọn, dù các độ dài khớp được tính có thể đúng cho từng cặp.

## 8. Tính đúng và thời gian tuyến tính của Kasai

### Cận dưới được duy trì đúng

Ban đầu h=0 là một cận dưới hợp lệ. Nếu hậu tố đang xét đứng đầu, không có cặp cần xử lý và thuật toán đặt h=0.

Ở những vòng khác, lập luận dịch bỏ kí tự đầu cùng tính liên tiếp của nhóm hậu tố chung tiền tố cho thấy phần h được giữ từ vòng trước chắc chắn khớp với hậu tố ngay trước hiện tại.

Vòng while chỉ bắt đầu ở kí tự sau phần đã biết. Nó tăng h tới lúc gặp một cặp khác hoặc hết một hậu tố. Vì vậy h cuối là độ dài lớn nhất khớp từ đầu hai hậu tố, đúng định nghĩa LCP[r].

Sau đó giảm h một đơn vị nếu có để lập lại cận dưới cho vòng sau. Quy nạp theo i cho mọi giá trị được ghi đều đúng.

### Vì sao vòng while lồng không tạo O(n^2)?

Hãy đếm số lần h tăng trên toàn bộ thuật toán:

- Mỗi phép so kí tự thành công tăng h thêm 1.
- Cuối một vòng thông thường, h chỉ giảm tối đa 1.
- Nhánh rank[i]=0 đặt h về 0, nhưng nhánh này xuất hiện đúng một lần vì chỉ có một hậu tố đứng đầu.
- H luôn nằm trong [0,n].

Có nhiều nhất n lần giảm từng đơn vị; một lần đặt lại h về 0 cũng chỉ có thể bỏ đi tối đa n đơn vị. Kết hợp với giá trị cuối không vượt n, tổng số lần tăng h bị chặn bởi O(n).

Mỗi vòng i có tối đa một phép so kí tự thất bại trước khi while dừng. Nếu dừng do một hậu tố đã hết, điều kiện cận ngăn đọc kí tự ngoài chuỗi. Tổng số kiểm tra và thao tác ngoài while cũng O(n).

Vì vậy bước xây rank và toàn bộ Kasai mất O(n) thời gian, O(n) bộ nhớ cho rank và kết quả. Không cần giả định các kí tự phân bố ngẫu nhiên hay các LCP thường ngắn.

### Tách chi phí SA khỏi chi phí LCP

Nếu đã có SA, Kasai là O(n). Nếu lời giải cần tự xây SA bằng doubling O(n log n), rồi mới tính LCP, tổng tiền xử lý là O(n log n), không phải O(n).

Tương tự, dùng một cách xây SA O(n log^2 n) không trở thành tuyến tính chỉ vì phần Kasai phía sau là tuyến tính. Mỗi giai đoạn cần được cộng đúng vào phân tích cuối.

## 9. Ứng dụng 1: số đoạn con không rỗng phân biệt

Mỗi hậu tố s[SA[r],n) có n-SA[r] tiền tố không rỗng. Mỗi tiền tố như vậy là một đoạn con của s bắt đầu tại SA[r].

Duyệt hậu tố theo thứ tự SA. Ở hậu tố hiện tại, những tiền tố đã xuất hiện trong một hậu tố trước đó không được tính lại.

### Vì sao chỉ nhìn hậu tố ngay trước là đủ?

Gọi h=LCP[r] với r>=1. Các tiền tố dài 1 tới h của hậu tố hiện tại đều có ở hậu tố ngay trước, nên là nội dung cũ.

Giả sử một tiền tố dài k>h có xuất hiện trong một hậu tố còn sớm hơn. Hai hậu tố ngoài cùng đó cùng bắt đầu bằng tiền tố dài k, nên mọi hậu tố nằm giữa, kể cả hậu tố ngay trước hiện tại, cũng phải có tiền tố dài k. Điều này mâu thuẫn h<k.

Vì thế chính hậu tố ngay trước có độ khớp lớn nhất cần biết để xác định các tiền tố cũ. Với hậu tố đứng đầu, LCP[0]=0 diễn đạt đúng việc chưa có nội dung nào được tính trước.

Hậu tố hạng r đóng góp:

\[
n-SA[r]-LCP[r]
\]

nội dung mới. Cộng trên mọi r:

\[
D=\sum_{r=0}^{n-1}\bigl(n-SA[r]-LCP[r]\bigr)
 =\frac{n(n+1)}2-\sum_{r=0}^{n-1}LCP[r].
\]

D là số **nội dung** khác nhau, không phải tổng số đoạn theo vị trí.

### Ví dụ `banana`

Tổng số đoạn theo cặp đầu–cuối là 6*7/2=21. Tổng LCP là 1+3+2=6 nên số nội dung khác nhau là 15.

Riêng hậu tố `anana` có 5 tiền tố không rỗng. So với hậu tố ngay trước `ana`, ba tiền tố `a`,`an`,`ana` đã có. Nó thêm hai nội dung `anan`,`anana`.

Với s=`aaaa`, các đoạn khác nhau chỉ là `a`,`aa`,`aaa`,`aaaa`, tổng 4. Công thức cho 10-(1+2+3)=4, dù tổng số lần xuất hiện theo mọi cặp vị trí là 10.

### Kiểu số

D có thể lớn tới n(n+1)/2. Với n=10^6, cận này là 500000500000, vượt int 32 bit.

Dùng long long và chuyển sang kiểu rộng trước phép nhân:

```cpp
long long distinct = 1LL * n * (n + 1) / 2;
```

Từng LCP và chỉ số vẫn không vượt n, nên int đủ cho chúng theo ràng buộc. Một tổng của nhiều giá trị nhỏ không nhất thiết còn nhỏ.

## 10. Ứng dụng 2: đoạn con lặp dài nhất

Một đoạn con lặp ít nhất hai lần là tiền tố chung của hai hậu tố có vị trí bắt đầu khác nhau. Các lần có thể chồng lấn nếu đề không cấm.

Độ dài lớn nhất là:

\[
R=\max_{1\le r<n}LCP[r].
\]

Với n=1 hoặc khi mọi LCP đều bằng 0, R=0, nghĩa là không có đoạn con không rỗng lặp lại.

### Vì sao cặp kề là đủ?

Nếu một đoạn p xuất hiện ở hai vị trí, hai hậu tố tương ứng cùng có p làm tiền tố. Tất cả các hậu tố giữa chúng trong SA cũng có tiền tố p, nên có một cặp kề với LCP ít nhất |p|.

Ngược lại, một LCP[r]=h chứng minh tiền tố dài h của hai hậu tố kề xuất hiện ở hai vị trí khác nhau. Vì vậy giá trị lớn nhất trong mảng vừa là cận trên vừa đạt được cho đoạn lặp dài nhất.

Trong `banana`, R=3 cho `ana`, xuất hiện ở các vị trí 1 và 3. Trong `ababa`, R=3 cho `aba` ở 0 và 2.

Hai ví dụ đều có thể chồng lấn. Nếu đề yêu cầu hai lần không chồng lấn, ngoài độ khớp h còn cần khoảng cách giữa các vị trí bắt đầu. Max LCP đơn thuần không giải quyết điều kiện ấy.

### Lấy một nội dung hoặc hai vị trí chứng minh

Nếu r là nơi đạt giá trị lớn nhất h>0, có thể lấy:

```text
nội dung = s[SA[r], SA[r]+h)
hai vị trí bắt đầu = SA[r-1], SA[r]
```

Tạo một substring ở bước dựng đầu ra sau cùng là phù hợp nếu cần xuất nội dung. Điều cần tránh trong bước xây LCP là tạo nhiều substring dài lặp đi lặp lại thay cho so chỉ số.

Nếu nhiều nội dung có cùng độ dài tốt nhất, yêu cầu chọn cái nào cần theo đề. Công thức max chỉ xác định độ dài; nó không tự thêm quy tắc về vị trí sớm nhất hay thứ tự từ điển của đầu ra.

## 11. Bài toán hoàn chỉnh

Cho chuỗi s không rỗng chỉ gồm chữ thường a-z và suffix array SA đúng của nó, gồm n=|s| số theo chỉ số từ 0. Hãy in:

1. Mảng LCP n phần tử theo quy ước với hậu tố đứng trước, LCP[0]=0.
2. Số đoạn con không rỗng phân biệt của s.
3. Độ dài lớn nhất của một đoạn con xuất hiện ít nhất hai lần, cho phép chồng lấn.

Ràng buộc:

\[
1\le n\le10^6.
\]

Dữ liệu bảo đảm SA là một hoán vị đúng thứ tự hậu tố. Ngân sách bộ nhớ minh họa là 128 MiB. Bài này cung cấp SA để tập trung vào phần tính và dùng LCP; chương trình không xây hoặc kiểm tra lại SA.

### Dữ liệu vào và ra

Dòng đầu chứa s. Dòng thứ hai chứa n số của SA.

In ba dòng theo thứ tự ba yêu cầu trên. Dòng LCP có đúng n số cách nhau bởi dấu cách, kể cả ô 0 ở đầu.

Ví dụ vào:

```text
banana
5 3 1 0 4 2
```

Ví dụ ra:

```text
0 1 3 0 0 2
15
3
```

Ví dụ vào khác:

```text
aaaa
3 2 1 0
```

Ví dụ ra:

```text
0 1 2 3
4
3
```

Đoạn `aaa` trong ví dụ thứ hai có hai lần bắt đầu tại 0 và 1. Hai lần giao nhau nhưng vẫn được tính theo yêu cầu bài.

## 12. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

vector<int> buildLCP(const string& s, const vector<int>& suffixArray) {
    int n = static_cast<int>(s.size());
    vector<int> rank(n);
    vector<int> lcp(n, 0);

    for (int r = 0; r < n; ++r) {
        rank[suffixArray[r]] = r;
    }

    int h = 0;
    for (int i = 0; i < n; ++i) {
        int r = rank[i];
        if (r == 0) {
            h = 0;
            continue;
        }
        int j = suffixArray[r - 1];
        while (i + h < n && j + h < n && s[i + h] == s[j + h]) {
            ++h;
        }
        lcp[r] = h;
        if (h > 0) {
            --h;
        }
    }
    return lcp;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    if (!(cin >> s)) {
        return 0;
    }
    int n = static_cast<int>(s.size());
    vector<int> suffixArray(n);
    for (int& position : suffixArray) {
        cin >> position;
    }

    vector<int> lcp = buildLCP(s, suffixArray);
    long long distinct = 1LL * n * (n + 1) / 2;
    int longestRepeated = 0;

    for (int value : lcp) {
        distinct -= value;
        longestRepeated = max(longestRepeated, value);
    }

    for (int r = 0; r < n; ++r) {
        if (r > 0) {
            cout << ' ';
        }
        cout << lcp[r];
    }
    cout << '\n';
    cout << distinct << '\n';
    cout << longestRepeated << '\n';
    return 0;
}
```

### Mức bảo đảm và chi phí của chương trình

Dữ liệu SA đúng là tiền điều kiện được đề bảo đảm. Với tiền điều kiện đó, chứng minh Kasai cho mảng LCP đúng; công thức đóng góp tiền tố mới cho distinct đúng; lập luận cặp hậu tố kề cho longestRepeated đúng.

Chương trình đọc, tính và xuất O(n) dữ liệu, mất O(n) thời gian. Trong lúc buildLCP có ba mảng int kích thước n cùng tồn tại: suffixArray,rank,lcp. Với int 4 byte và n=10^6, ba vùng số nguyên chiếm khoảng 12 MB; chuỗi nguồn và vùng phụ trợ được tính thêm.

Rank là mảng tạm được giải phóng khi hàm trả về. Tổng bộ nhớ vẫn O(n). Nếu tích hợp với một hàm xây SA, phải cộng các vùng của hàm đó ở thời điểm chúng cùng tồn tại hoặc thiết kế vòng đời dữ liệu để dùng lại bộ nhớ.

Chương trình không tạo mọi hậu tố và không lưu mọi đoạn con. Việc đếm nội dung phân biệt dựa vào LCP thay cho việc đưa từng nội dung vào một tập tường minh.
## 13. Dùng RMQ để trả lời LCP của hai hậu tố bất kỳ

Từ công thức khoảng hạng, truy vấn hai vị trí i,j khác nhau trở thành:

1. Tính a=min(rank[i],rank[j]),b=max(rank[i],rank[j]).
2. Lấy nhỏ nhất trên LCP[a+1..b], hai đầu đều được lấy.

Đây là một truy vấn RMQ, tức lấy giá trị nhỏ nhất trên một đoạn của mảng tĩnh. Chọn cấu trúc theo số truy vấn và ngân sách bộ nhớ:

| Cách lấy min | Tiền xử lý bổ sung | Một truy vấn | Bộ nhớ bổ sung |
|---|---|---|---|
| Quét đoạn trực tiếp | Không cần | O(b-a) | O(1) |
| Segment tree | O(n) | O(log n) | O(n) |
| Sparse table thông dụng | O(n log n) | O(1) | O(n log n) |

Các cận trên dành cho phần RMQ, chưa cộng việc dựng SA và tính LCP. Với rất ít truy vấn, một lượt quét có thể đủ. Với nhiều truy vấn, tiền xử lý đổi lấy thời gian trả lời nhanh hơn.

Sparse table cho min có thể ghép hai khối lũy thừa của 2 chồng nhau vì lấy min có tính lũy đẳng: một phần tử được xét hai lần không thay đổi kết quả. Không áp dụng nguyên cách ghép chồng khối đó cho phép cộng tổng.

### Chốt quy ước đoạn của hàm RMQ

Nếu một hàm RMQ nhận đoạn nửa mở [left,right), công thức của bài phải gọi:

```text
RMQ(a+1, b+1)
```

Nếu hàm nhận hai đầu đóng, gọi RMQ(a+1,b). Chênh một đơn vị ở đây có thể đưa thêm LCP[a] hoặc bỏ LCP[b], tức lấy quan hệ với sai cặp hậu tố.

Trường hợp i=j phải trả n-i trực tiếp. Không đưa một đoạn rỗng cho RMQ rồi dùng một giá trị mặc định như 0 làm LCP của hậu tố với chính nó.

### So hai đoạn con có cùng độ dài

Giả sử hai đoạn [i,i+d),[j,j+d) đều hợp lệ trong s và d>=0. Nếu d=0, hai đoạn đều rỗng nên bằng nhau theo hợp đồng này. Nếu d>0, chúng bằng nhau khi và chỉ khi LCP của hai hậu tố tại i,j ít nhất d.

Có thể dùng LCP+RMQ làm phép so đoạn chính xác sau tiền xử lý. Cần kiểm tra i+d<=n,j+d<=n trước khi diễn giải phép so, vì LCP không làm một đoạn ngoài miền trở thành truy vấn hợp lệ.

Đây là một ứng dụng của thông tin thứ tự hậu tố, khác với việc chỉ so hai giá trị rolling hash. Mức bảo đảm đúng đến từ cấu trúc SA,LCP và RMQ đã xây chính xác, không dựa vào xác suất tránh va chạm.

## 14. Những nhóm hậu tố chung tiền tố

### Nhóm có ít nhất K lần xuất hiện

Một đoạn p xuất hiện ít nhất K lần khi có ít nhất K hậu tố bắt đầu bằng p. Các hậu tố đó tạo thành một khoảng liên tiếp trong SA.

Với một cửa sổ đúng K hậu tố có hạng a,a+1,...,a+K-1 và K>=2, độ dài tiền tố chung của toàn bộ cửa sổ là:

\[
\min_{r=a+1}^{a+K-1}LCP[r].
\]

Do đó độ dài đoạn con dài nhất xuất hiện ít nhất K lần, cho phép chồng lấn, bằng giá trị lớn nhất của các minimum trên mọi cửa sổ K hậu tố.

Một nhóm có hơn K hậu tố vẫn chứa một cửa sổ K hậu tố, nên không bị bỏ sót khi chỉ thử cửa sổ có đúng kích thước này.

Các trường hợp biên phải xử lý riêng:

- K=1: cả chuỗi dài n là đáp án.
- K>n: không có đoạn con không rỗng nào có K vị trí bắt đầu.
- 2<=K<=n: mỗi cửa sổ dùng K-1 ô LCP nối các hậu tố bên trong.

Sau khi đã có SA và LCP, có thể tính các minimum cửa sổ bằng deque đơn điệu trong O(n), hoặc dùng một cấu trúc RMQ thích hợp. Không quét lại K-1 ô cho mỗi cửa sổ rồi ghi O(n) cho bước đó.

Đây là cách nhìn nhóm chung tiền tố. Nó chưa xử lý yêu cầu các lần xuất hiện không giao nhau; vị trí bắt đầu của các hậu tố trong cửa sổ có thể rất gần nhau.

### Nhóm theo một độ dài cố định d

Nếu chỉ quan tâm các nội dung dài d>=1, những hậu tố có độ dài ít nhất d và cùng d kí tự đầu thuộc một nhóm liên tiếp. Hai hậu tố kề nằm trong cùng nhóm khi LCP giữa chúng ít nhất d.

Các ô LCP nhỏ hơn d ngắt quan hệ cùng tiền tố dài d. Vì vậy ngưỡng d biến mảng kề nhau thành các khối, mỗi khối hợp lệ tương ứng một nội dung đoạn con dài d.

Không đếm một hậu tố ngắn hơn d làm một nhóm nội dung dài d. Nó không có đủ kí tự cho mẫu độ dài đó.

### Đếm số nội dung khác nhau theo từng độ dài

Ở cách cộng đóng góp tiền tố mới, hậu tố hạng r thêm đúng một nội dung ở mỗi độ dài:

\[
LCP[r]+1,\ LCP[r]+2,\ldots,\ n-SA[r].
\]

Muốn biết số nội dung khác nhau cho mọi độ dài d, có thể cộng 1 vào khoảng độ dài này bằng mảng hiệu rồi lấy tổng tiền tố.

```text
left = LCP[r] + 1
right = n - SA[r]
nếu left <= right:
    difference[left] tăng 1
    difference[right+1] giảm 1
```

Cần mảng có ít nhất n+2 ô để ghi right+1. Sau khi xử lý mọi hậu tố, prefix sum tại d cho số đoạn con **phân biệt** dài d, không phải số lần xuất hiện của chúng.

Toàn bộ bước tổng hợp mọi độ dài mất O(n), tránh vòng tăng từng độ dài cho từng hậu tố có thể thành O(n^2). Tổng các số đếm theo độ dài phải bằng D đã tính từ công thức trừ tổng LCP.

## 15. Mở rộng sang hai chuỗi và các ranh giới dữ liệu

Để tìm đoạn con chung dài nhất của hai chuỗi A,B, một hướng dùng suffix array là ghép:

\[
S=A+\#+B,
\]

trong đó # không xuất hiện trong A hoặc B. Mỗi hậu tố bắt đầu trong A hoặc B được gắn nhãn nguồn; hậu tố bắt đầu ở # không thuộc một nguồn dữ liệu thật.

Một đoạn chung p tạo ra các hậu tố cùng tiền tố p ở cả hai nguồn. Trong khoảng các hậu tố chung tiền tố đó, phải có hai hậu tố kề nhau mang hai nhãn khác nhau. Vì vậy có thể xét LCP của các cặp kề khác nguồn để tìm độ dài chung lớn nhất.

Dấu phân cách riêng ngăn một phần khớp tiếp tục qua cuối A rồi nhận các kí tự của B như thể chúng thuộc cùng A. Không nối thẳng A+B mà quên ranh giới dữ liệu.

Nếu hàm xây SA tự thêm một sentinel nội bộ, sentinel đó phục vụ thứ tự hậu tố; dấu # phục vụ ranh giới giữa hai nguồn. Cần hiểu hai vai trò, chọn biểu diễn không xung đột và chỉ gắn nhãn cho các vị trí dữ liệu thật.

Với nhiều chuỗi hoặc nhiều ranh giới, phải thiết kế dấu tách và cách giới hạn độ dài phù hợp. Dùng lại cùng một dấu ở mọi ranh giới có thể cho các hậu tố khớp qua những dấu tách giống nhau nếu phép kiểm tra không chặn; không tự chuyển kết luận của hai chuỗi sang mọi biến thể.

Bài hoàn chỉnh phía trên chỉ có một chuỗi và không chứa dấu tách. Mã LCP của nó so các phần tử bằng nhau trong chuỗi đã cho; việc dữ liệu ghép có biểu diễn đúng bài toán hay không thuộc trách nhiệm của phần xây dựng đầu vào.

## 16. Những lỗi dễ gặp khi tính và dùng LCP

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Dùng LCP với hậu tố trước nhưng truy vấn theo công thức hậu tố sau | Đoạn RMQ lệch một ô; chốt cặp hạng mà mỗi ô đại diện |
| Trong Kasai ghi lcp[i]=h | Trộn vị trí nguồn với hạng; phải ghi lcp[rank[i]] |
| Đọc SA[r-1] khi r=0 | Truy cập chỉ số -1; xử lý hậu tố đứng đầu riêng |
| Không giảm h trước vòng i tiếp theo | Có thể bỏ qua kí tự chưa chắc bằng nhau và nhận độ khớp quá lớn |
| Giảm h ngay cả khi đang bằng 0 | Tạo giá trị âm và sai chỉ số; chỉ giảm khi h>0 |
| Đặt h=0 ở mọi vòng rồi so lại | Có thể vẫn đúng về giá trị nhưng mất cận thời gian tuyến tính |
| Chỉ kiểm tra một cận i+h<n | Hậu tố còn lại có thể hết trước; phải chặn cả hai |
| Tạo substring để tính từng LCP | Có thể sao chép và so lại tổng lượng dữ liệu bậc hai |
| Truyền một hoán vị bất kỳ vào Kasai | Tính tuyến tính dùng tính thứ tự từ điển; hoán vị đúng miền chưa đủ |
| Truyền SA còn chứa vị trí sentinel vào hàm làm việc trên s gốc | Kích thước và miền chỉ số không còn khớp hợp đồng |
| Lấy min LCP[a..b] cho hạng a<b theo quy ước của bài | Thêm quan hệ với hậu tố ngoài khoảng; đúng là a+1 tới b |
| Lấy min trên khoảng rỗng khi so một hậu tố với chính nó | Không ra độ dài n-i; xử lý riêng i=j |
| Ghi tổng n(n+1)/2 bằng phép nhân int | Có thể tràn trước khi gán long long; chuyển kiểu trước phép nhân |
| Dùng max LCP cho bài cấm chồng lấn | Chưa xét khoảng cách giữa các vị trí bắt đầu |
| Coi hạng gần nhau nghĩa là vị trí văn bản gần nhau | Hạng là thứ tự từ điển, không mô tả khoảng cách chỉ số nguồn |

### Hai loại cặp kề khác nhau

Trong vòng Kasai, i và i+1 là hai **vị trí bắt đầu kế tiếp trong chuỗi**. Đối tác của mỗi vị trí là hậu tố ngay trước nó theo **thứ tự SA**. Các đối tác đó không nhất thiết có vị trí nguồn liên tiếp.

Lập luận giữ h-1 nối hai vòng theo vị trí nguồn, còn mảng kết quả mô tả cặp kề theo thứ tự từ điển. Nhầm hai quan hệ này là nguyên nhân thường gặp khi đọc thuật toán quá nhanh.

### Độ dài khớp không phải vị trí kết thúc

Nếu LCP của hậu tố tại i,j bằng h, các đoạn khớp là [i,i+h) và [j,j+h). Giá trị h là số kí tự, không phải chỉ số cuối của một đoạn.

Khi muốn lấy nội dung từ s bằng substr, tham số độ dài là h. Không dùng i+h làm độ dài. Khi muốn mô tả chỉ số cuối được lấy, đó là i+h-1 nếu h>0; trường hợp h=0 không có kí tự nào được lấy.

### Dữ liệu UTF-8 và thứ tự phần tử

Hàm Kasai so trực tiếp các phần tử string và dùng chỉ số byte. Với a-z, mỗi kí tự là một byte nên khớp đơn vị bài toán.

Nếu nguồn dữ liệu khác, suffix array và LCP phải làm việc trên cùng một dãy phần tử và cùng một quy tắc thứ tự. Một SA theo kí tự Unicode không thể dùng nguyên với vòng so byte mà vẫn coi độ dài trả về là số kí tự hiển thị.

## 17. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý này phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted.

### Những ca nhỏ tính được bằng tay

| S | SA đúng | LCP theo quy ước bài | D | Độ dài lặp lớn nhất |
|---|---|---|---:|---:|
| `a` | 0 | 0 | 1 | 0 |
| `abcd` | 0,1,2,3 | 0,0,0,0 | 10 | 0 |
| `aaaa` | 3,2,1,0 | 0,1,2,3 | 4 | 3 |
| `abab` | 2,0,3,1 | 0,2,0,1 | 7 | 2 |
| `ababa` | 4,2,0,3,1 | 0,1,3,0,2 | 9 | 3 |
| `banana` | 5,3,1,0,4,2 | 0,1,3,0,0,2 | 15 | 3 |

Các ca này lần lượt kiểm tra kích thước nhỏ nhất, không có tiền tố chung, khớp dài nhiều lần, chu kỳ và các nhóm hậu tố khác nhau.

Nên thử cả trường hợp hậu tố đứng đầu SA không bắt đầu tại vị trí n-1. Ví dụ `abcd` có hậu tố hạng 0 tại vị trí 0, trong khi `banana` có hậu tố hạng 0 tại vị trí 5. Nhánh đặc biệt phải theo rank chứ không theo một vị trí nguồn được giả định trước.

### Lời giải tham chiếu độc lập cho từng cặp

Trên chuỗi nhỏ, có thể xây SA bằng sắp trực tiếp các hậu tố để không phụ thuộc vào mã doubling đang kiểm tra. Sau đó tính mỗi LCP[r] bằng so kí tự từ h=0 cho đúng cặp SA[r-1],SA[r].

Cách tham chiếu có thể chậm O(n^2) cho LCP và còn có chi phí sắp SA, nhưng phù hợp dữ liệu nhỏ. So toàn bộ mảng LCP với Kasai, không chỉ so tổng hoặc giá trị lớn nhất.

Hai mảng khác nhau có thể tình cờ cùng tổng và cùng max, nên hai ứng dụng cuối đúng trên một ca chưa chứng minh từng cặp đã được tính đúng.

Nếu cần kiểm tra D độc lập, liệt kê mọi đoạn con trên chuỗi nhỏ và đưa **nội dung chuỗi thật** vào một tập để lấy số phần tử khác nhau. Với độ dài đoạn lặp lớn nhất, có thể liệt kê các nội dung và tần suất hoặc so mọi cặp vị trí trực tiếp.

### Kiểm tra từng ô LCP

Với r>=1, đặt i=SA[r],j=SA[r-1],h=LCP[r]. Cần có:

\[
0\le h\le\min(n-i,n-j).
\]

Hai đoạn s[i,i+h),s[j,j+h) phải bằng nhau. Nếu cả i+h<n và j+h<n, hai kí tự ngay sau đoạn khớp phải khác nhau.

Điều kiện cuối xác nhận h là độ dài khớp **lớn nhất**, không chỉ một cận dưới. Nếu một hậu tố đã hết, không đọc kí tự tiếp theo ngoài chuỗi chỉ để tìm một cặp khác nhau.

Ngoài ra LCP[0] phải bằng 0 đúng quy ước. SA phải là hoán vị đúng thứ tự hậu tố; một LCP có các giá trị nằm trong cận chưa đủ để chứng minh đầu vào SA đúng.

### Kiểm tra công thức khoảng hạng

Với chuỗi nhỏ, thử mọi cặp vị trí i,j:

1. Tính LCP trực tiếp của hai hậu tố từ độ khớp 0.
2. Nếu i=j, so với n-i.
3. Nếu i khác j, lấy min trên LCP[a+1..b] theo rank và đối chiếu.

Khi đã thêm RMQ, còn đối chiếu min của cấu trúc với một vòng quét thường trên cùng đoạn. Tách bước này giúp phân biệt lỗi LCP với lỗi dựng hoặc gọi RMQ.

Thử cặp kề nhau, cặp có một hậu tố ở hạng 0, hai hạng rất xa nhau và cặp tự so. Với quy ước dùng hậu tố trước, đoạn min cho hai hạng kề chỉ có đúng một ô LCP.

### Các quan hệ kiểm tra tổng hợp

Với chuỗi không rỗng dài n:

\[
n\le D\le\frac{n(n+1)}2,
\]

\[
0\le \max LCP\le n-1,
\]

và:

\[
0\le\sum LCP\le\frac{n(n-1)}2.
\]

Có ít nhất n nội dung khác nhau vì riêng các tiền tố dài 1 tới n đã khác độ dài. Cặp hậu tố khác vị trí không thể có LCP dài n vì ít nhất một hậu tố ngắn hơn n.

Nếu đã tính số nội dung phân biệt theo từng độ dài bằng mảng hiệu, tổng trên các độ dài phải bằng D. Nếu s toàn cùng một kí tự, D=n, LCP là 0,1,...,n-1 theo thứ tự SA và độ dài lặp lớn nhất là n-1 khi n>=2.

Những cận này giúp phát hiện sai nhưng không thay thế phép đối chiếu từng ô trên dữ liệu nhỏ. Một mảng sai vẫn có thể nằm trong mọi cận tổng quát.

### Các biến đổi và dữ liệu quy mô lớn

Đổi tên các kí tự bằng một ánh xạ một-một **giữ thứ tự** sẽ giữ cả SA và LCP. Nếu ánh xạ đảo thứ tự chữ, SA có thể đổi; không yêu cầu mảng LCP giữ nguyên thứ tự trong tình huống đó. Tuy nhiên, số nội dung phân biệt và độ dài lặp lớn nhất vẫn giữ vì quan hệ bằng nhau và độ dài không đổi.

Đảo ngược toàn chuỗi giữ D và độ dài đoạn lặp lớn nhất, nhưng không nhất thiết giữ các ô LCP hoặc SA. Đây là phép kiểm tra cho các đại lượng cuối, không phải phép so từng ô với mảng cũ.

Chuỗi dài toàn a và chuỗi xen kẽ buộc cách tính từng cặp từ 0 đọc lại nhiều kí tự. Kasai vẫn phải giữ tổng O(n). Chuỗi có kí tự đầu đa dạng kiểm tra nhiều cặp LCP=0 và những lần bắt đầu so mới.

Nếu bị Time Limit Exceeded, xem có đang đặt h=0 ở mọi vòng, dựng substring hoặc tính lại LCP cho từng truy vấn hay không. Nếu bị Wrong Answer, kiểm tra quy ước kề trước–kề sau, chiều ánh xạ rank và việc giảm h trước khi thay công thức ứng dụng. Nếu bị lỗi thực thi, kiểm tra nhánh rank=0, hai cận hậu tố, miền chỉ số SA và sentinel còn sót.

Nếu bị Memory Limit Exceeded sau khi thêm RMQ, tính riêng chi phí sparse table nhiều tầng thay vì chỉ nhìn bộ nhớ tuyến tính của Kasai. Phần dùng LCP có thể quyết định bộ nhớ toàn bài dù việc tính mảng ban đầu đã gọn.

## 18. Câu hỏi tự kiểm tra

1. **LCP[r] trong bài nối hai hậu tố nào?** Hậu tố có hạng r-1 và r trong suffix array; LCP[0]=0 là ô đệm.
2. **Vì sao cần rank khi đã có SA?** Kasai duyệt vị trí nguồn i rồi cần biết nó đứng hạng nào để tìm hậu tố trước bằng SA.
3. **Khi dịch từ i sang i+1, có giữ nguyên đối tác j+1 không?** Không nhất thiết. Tính liên tiếp của nhóm chung tiền tố bảo đảm đối tác mới vẫn khớp ít nhất h-1.
4. **Vì sao phải so thêm sau phần h-1?** Nó chỉ là cận dưới, cặp mới có thể khớp dài hơn.
5. **Kasai có thời gian gì sau khi đã có SA?** O(n) thời gian, O(n) bộ nhớ kể cả kết quả.
6. **LCP hai hậu tố có hạng a<b lấy trên đoạn nào?** Min LCP[a+1..b], với hai đầu được lấy theo quy ước của bài.
7. **Một hậu tố so với chính nó trả gì?** Toàn bộ độ dài hậu tố n-i, xử lý riêng ngoài RMQ.
8. **Vì sao hậu tố ngay trước đủ để đếm nội dung mới?** Nếu một tiền tố đã có ở hậu tố trước xa hơn, mọi hậu tố giữa cũng có tiền tố đó, gồm cả hậu tố kề trước.
9. **Công thức số đoạn con phân biệt là gì?** n(n+1)/2 trừ tổng LCP, dùng kiểu số rộng cho tổng.
10. **Max LCP cho biết điều gì?** Độ dài đoạn con xuất hiện ít nhất hai lần khi cho phép chồng lấn.
11. **K hậu tố liên tiếp chung tiền tố dài bao nhiêu?** Min của K-1 ô LCP nối chúng, với K>=2.
12. **SA và LCP có tự cho truy vấn cấm chồng lấn không?** Chưa. Cần xét thêm vị trí và khoảng cách giữa các lần xuất hiện.

Khi dùng LCP trong một lời giải, hãy chốt quy ước chỉ số, chứng minh phần thông tin được dùng lại và xác định phép tổng hợp trên các cặp kề nhau. Những điểm đó nối việc sắp hậu tố với phép đếm, truy vấn và giới hạn thời gian, bộ nhớ của toàn bộ bài toán.