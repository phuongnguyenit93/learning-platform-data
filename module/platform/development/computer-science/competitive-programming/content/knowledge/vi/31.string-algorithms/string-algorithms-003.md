# Sử dụng Z function cho so khớp và phân tích tiền tố

Một phép so tiền tố của chuỗi với đoạn bắt đầu tại i có thể mất thời gian theo độ dài đoạn. Lặp phép so từ đầu cho mọi i dẫn tới O(n^2) trên dữ liệu nhiều kí tự giống nhau. Z function chia sẻ những thông tin đã biết để tính mọi độ dài khớp tiền tố trong O(n).

Với chuỗi s độ dài n, Z[i] cho biết có bao nhiêu kí tự liên tiếp bắt đầu tại i bằng các kí tự đầu của s. Từ một mảng như vậy có thể:

- Tìm mọi vị trí xuất hiện của một mẫu, kể cả những lần chồng lấn.
- Đếm số lần xuất hiện của từng tiền tố.
- Kiểm tra một hậu tố có đồng thời là tiền tố hay không.
- Suy ra các chu kỳ theo điều kiện dịch chỉ số.

Bài học thống nhất đoạn nửa mở [l,r), giải thích cách sao chép thông tin khớp và mở rộng biên phải, rồi xây dựng lời giải C++17 đếm các tiền tố của mẫu trong văn bản. Mã so kí tự chính xác, không dùng hash và không có rủi ro va chạm của biểu diễn băm.

## 1. Định nghĩa Z theo vị trí bắt đầu

Đánh chỉ số s từ 0 tới n-1. Với i>=1:

\[
Z[i]=\max\{k:0\le k\le n-i,
                 \ s[0,k)=s[i,i+k)\}.
\]

Hai đoạn đều dài k. Z[i]=0 khi kí tự s[i] khác s[0]. Nếu Z[i]>0, nó mô tả một đoạn **liên tiếp**, không phải một dãy con được bỏ qua kí tự.

Nếu i+Z[i]<n, kí tự ngay sau đoạn khớp phải khác:

\[
s[Z[i]]\ne s[i+Z[i]].
\]

Nếu i+Z[i]=n, đoạn khớp đã chạm cuối chuỗi và không có kí tự tiếp theo để so. Không đọc quá cuối chỉ để tìm một cặp khác nhau.

### Quy ước tại vị trí 0

Tiền tố so với cả chuỗi bắt đầu tại 0 có độ khớp n. Tuy nhiên nhiều cài đặt đặt Z[0]=0 để dành mọi thao tác của thuật toán cho i>=1.

Bài này dùng:

\[
Z[0]=0.
\]

Khi đếm lần xuất hiện tiền tố trong chính s, phải tính riêng lần bắt đầu tại 0. Không dùng Z[0]=0 để kết luận tiền tố không xuất hiện ở đầu chuỗi.

Một cách cài dùng Z[0]=n cũng hợp lệ nếu mọi công thức phía sau được viết cho quy ước đó. Không trộn hai cách rồi cộng lần xuất hiện ở đầu chuỗi hai lần hoặc không cộng lần nào.

### Ví dụ ngắn

Với s=`abacaba`:

| I | S[i] | Z[i] theo quy ước bài | Giải thích |
|---:|---|---:|---|
| 0 | a | 0 | Vị trí riêng theo quy ước |
| 1 | b | 0 | B khác kí tự đầu a |
| 2 | a | 1 | Khớp a, sau đó c khác b |
| 3 | c | 0 | C khác a |
| 4 | a | 3 | Khớp aba và chạm cuối |
| 5 | b | 0 | B khác a |
| 6 | a | 1 | Khớp một kí tự cuối |

Z[4]=3 nói đoạn s[4,7) bằng s[0,3). Nó không phải độ dài một biên của đoạn s[0,5) và không phải một vị trí để nhảy tới.

## 2. Lời giải trực tiếp và phần thông tin bị lặp

Có thể tính từng Z[i] bằng cách bắt đầu k=0 rồi tăng trong khi hai kí tự bằng nhau:

```cpp
for (int i = 1; i < n; ++i) {
    while (i + z[i] < n && s[z[i]] == s[i + z[i]]) {
        ++z[i];
    }
}
```

Nếu s gồm n kí tự a, các giá trị là n-1,n-2,...,1. Tổng số lần tăng gần n(n-1)/2, tức O(n^2).

Những lần so này có nhiều phần trùng nhau. Khi đã biết một đoạn dài của s bằng tiền tố, những vị trí nằm trong đoạn ấy có thể dùng thông tin tương ứng đã tính ở vùng đầu chuỗi.

Z tuyến tính không bỏ phép so cần thiết. Nó xác định phần nào đã chắc chắn bằng nhau để bắt đầu phép so mới từ ranh giới chưa biết, thay vì từ 0 ở mọi vị trí.

## 3. Đoạn khớp [l,r) và bất biến

Sau khi xử lý các vị trí trước i, duy trì một đoạn:

\[
s[l,r)=s[0,r-l).
\]

R là cận phải **không được lấy**. Trong những đoạn khớp đã xét, chọn một đoạn có r xa nhất về bên phải; khi chưa có thông tin, khởi tạo l=r=0.

Đoạn này thường gọi là một Z-box. Nó không phải một cấu trúc dữ liệu riêng: chỉ cần hai số l,r và mảng Z đã tính.

Bất biến trước mỗi i:

- Các Z ở chỉ số nhỏ hơn i đã đúng.
- Đoạn [l,r) đang giữ bằng một tiền tố như công thức trên.
- R không giảm qua các lần xử lý.

Không yêu cầu l là vị trí nhỏ nhất có đoạn khớp, cũng không yêu cầu r luôn là n. Điều hữu ích là phần khớp đã biết kéo dài tới đâu.

### I nằm ngoài đoạn: i>=r

Không có thông tin của box hiện tại bao phủ s[i]. Khởi tạo Z[i]=0 rồi so trực tiếp để mở rộng.

Trường hợp i=r cũng là ngoài vì [l,r) không chứa cận phải. Với quy ước đoạn đóng, điều kiện sẽ khác; không trộn công thức hai kiểu.

### I nằm trong đoạn: i<r

Đặt k=i-l. Vị trí i trong box tương ứng vị trí k ở tiền tố:

```text
box trên chuỗi:   l ........ i ........ r
vùng tiền tố:     0 ........ k ...... r-l
```

Vì hai vùng bằng nhau, phần khớp tiền tố bắt đầu ở k cung cấp thông tin cho phần bắt đầu ở i, nhưng chỉ trong vùng còn được box bảo đảm.

Khởi tạo:

\[
Z[i]=\min(Z[i-l],r-i).
\]

Chỉ số i-l đã được tính khi cần dùng: một box bao phủ i trong quá trình này có l>=1 và l<i hoặc l<=i với chỉ số tham chiếu nhỏ hơn i. Không lấy thông tin của một Z ở tương lai chưa xử lý.

### Vì sao phải lấy min với r-i?

Box chỉ nói đúng các kí tự tới r-1. Z[k] có thể dài hơn phần còn lại trong box, nhưng không có quyền sao chép thông tin ấy sang vùng sau r của s.

Với s=`aaaaa`, sau i=1 có [l,r)=[1,5), Z[1]=4. Tại i=2, k=1 và Z[k]=4, trong khi chỉ còn r-i=3 kí tự trong chuỗi. Gán nguyên 4 sẽ vượt cận hợp lệ n-i=3.

Lấy min là giới hạn **phần biết chắc**, không phải thao tác tùy chọn để tránh lỗi chỉ số sau khi thuật toán đã tính xong.

## 4. Khi nào cần so thêm sau phần sao chép?

Sau bước khởi tạo, luôn có thể chạy cùng một vòng while:

```cpp
while (i + z[i] < n && s[z[i]] == s[i + z[i]]) {
    ++z[i];
}
```

Có hai tình huống trong box giúp hiểu vì sao vòng này nhanh.

### Z[k] nhỏ hơn r-i

Vị trí khác nhau ngay sau đoạn Z[k] vẫn nằm trong hai vùng đã biết bằng nhau. Cặp khác nhau tương ứng tại i cũng đã được xác định. Vì thế Z[i] đúng bằng Z[k], không thể kéo dài.

Một cài đặt dùng vòng while chung sẽ kiểm tra một cặp khác và dừng. Không có hàng loạt phép so thành công mới bên trong box.

### Z[k] ít nhất bằng r-i

Ta chỉ biết chắc khớp tới r. Phần ngoài box chưa được bảo đảm, nên phải thử so thêm. Z[i] có thể kết thúc ngay hoặc tiếp tục làm biên phải đi xa hơn.

Không kết luận Z[i]=r-i là kết quả cuối chỉ vì đã bị min cắt. Dấu bằng ở r có thể là ranh giới tri thức cũ, không phải ranh giới khớp thật của vị trí i.

### Ví dụ mở rộng sau khi chạm biên

Với s=`aabcaabxaaaz`, các vị trí 8,9,10,11 lần lượt là a,a,a,z. Tại i=8, đoạn khớp là `aa`, nên có box [8,10).

Ở i=9, k=1, Z[1]=1 và r-i=1. Khởi tạo Z[9]=1. Nhưng kí tự tiếp theo là s[10]=a, bằng s[1]=a, nên khớp tăng lên 2. Sau đó s[11]=z khác s[2]=b.

Kết quả Z[9]=2 và box mới [9,11). Chỉ sao chép phần min mà không chạy mở rộng sẽ trả sai 1.

### Cập nhật box sau khi tính đúng Z[i]

Nếu i+Z[i]>r, đặt:

```cpp
l = i;
r = i + z[i];
```

Nếu không vượt r cũ, giữ box hiện tại. Nó vẫn là một đoạn khớp đúng và còn kéo xa nhất.

Không viết r=i+Z[i]-1 trong cùng mã đang dùng đoạn nửa mở. Điều kiện trong box, chiều dài còn lại và cận mới phải cùng một quy ước.

## 5. Hàm Z C++17

```cpp
#include <algorithm>
#include <string>
#include <vector>
using namespace std;

vector<int> zFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> z(n, 0);
    int left = 0;
    int right = 0;

    for (int i = 1; i < n; ++i) {
        if (i < right) {
            z[i] = min(right - i, z[i - left]);
        }

        while (i + z[i] < n && s[z[i]] == s[i + z[i]]) {
            ++z[i];
        }

        if (i + z[i] > right) {
            left = i;
            right = i + z[i];
        }
    }
    return z;
}
```

Hàm trả Z[0]=0 khi chuỗi không rỗng. Với chuỗi rỗng, vector kết quả rỗng và không có phép đọc kí tự. Tuy nhiên bài so khớp hoàn chỉnh phía sau sẽ yêu cầu mẫu không rỗng, vì vị trí xuất hiện của mẫu rỗng cần một quy ước riêng.

Hàm nhận string có các phần tử so sánh trực tiếp. Với đầu vào chữ thường a-z, mỗi chỉ số tương ứng một kí tự của bài. Nó không tự giải mã văn bản UTF-8 thành kí tự hiển thị.

### Không cần tạo các substring bên trong vòng

Các phép so dùng s[z[i]] và s[i+z[i]] trên chuỗi gốc. Bước gán min dùng dữ liệu đã có, không sao chép một tiền tố dài.

Một phiên bản tạo substring tại mọi i rồi gọi một phép so tuyến tính có thể quay lại O(n^2) tổng công việc. Đặt tên hàm là Z không tạo ra cận tuyến tính nếu các thao tác bên trong đã thay đổi.
## 6. Chứng minh tính đúng và cận tuyến tính

### Phần sao chép không nhận nhầm kí tự

Với i trong [l,r), các kí tự của đoạn bắt đầu ở i, trước r, trùng với các kí tự bắt đầu ở k=i-l trong vùng tiền tố. Z[k] đã đúng nên min(Z[k],r-i) là một độ dài chắc chắn khớp tại i.

Không vượt phần này bằng suy đoán. Vòng while tiếp tục từ đúng vị trí chưa được xác nhận, dừng ở một cặp khác hoặc cuối chuỗi. Vì vậy Z[i] cuối cùng là độ khớp lớn nhất, không chỉ một cận dưới.

Nếu i ở ngoài box, bắt đầu từ 0 rồi cùng vòng so trực tiếp cũng cho định nghĩa Z[i]. Sau khi có kết quả đúng, một box mới được lấy từ chính đoạn khớp ấy nên bất biến tiếp tục giữ.

Quy nạp theo i cho toàn bộ mảng Z đúng. Vị trí 0 dùng quy ước đã công bố và không tham gia phép quy nạp tìm các vị trí khác.

### Một vòng while lồng trong for chưa nói lên O(n^2)

Phải đếm tổng số lần so thành công và thất bại qua mọi i, thay vì nhân hai cận độ dài tối đa một cách không xét bất biến.

- Nếu thông tin sao chép kết thúc hẳn bên trong box, vòng while gặp cặp khác ngay và không có lần tăng mới.
- Nếu phần sao chép chạm biên r, mỗi lần tăng thành công khám phá một kí tự ở r cũ hoặc xa hơn.
- Nếu i>=r, các lần tăng cũng ở ngoài biên r cũ.

Biên phải sau xử lý chỉ đi về phải và không vượt n. Những lần tăng thành công ngoài phần đã sao chép có tổng O(n). Những vị trí nhảy qua một khoảng không khớp chỉ làm r tăng thêm, không cho phép dùng lại ngân sách mở rộng cũ.

Mỗi i có tối đa một phép so kí tự thất bại làm vòng while dừng. Tổng thất bại O(n). Nếu vòng dừng vì đã chạm n thì không có phép đọc kí tự vượt cận.

Vì vậy tổng thời gian O(n), bộ nhớ mảng Z O(n), còn left,right và các biến vòng dùng O(1) ngoài mảng kết quả.

### Không đặt lại box về vị trí hiện tại mọi lúc

Nếu một vị trí chỉ khớp ngắn bên trong box, đặt lại r=i+Z[i] có thể làm r lùi. Lúc ấy những kí tự đã khám phá bị mất khỏi vùng thông tin được dùng, phá phân tích biên phải tăng đơn điệu.

Mã chỉ đổi box khi i+Z[i]>r. Một vòng while giống mẫu nhưng cập nhật box khác có thể không còn giữ tính đúng hoặc cận thời gian của mẫu.

## 7. Tìm mẫu bằng chuỗi ghép P#T

Cho mẫu P độ dài m>=1 và văn bản T độ dài n. Tạo:

\[
S=P+\# +T,
\]

trong đó dấu # không xuất hiện ở P hoặc T. Với dữ liệu chỉ có a-z, kí tự # là một dấu phân cách hợp lệ.

Phần văn bản bắt đầu tại chỉ số m+1 trong S. Vị trí t trong T tương ứng:

\[
i=m+1+t
\]

trong chuỗi ghép. Khi đó P xuất hiện ở T từ t nếu và chỉ nếu:

\[
Z_S[i]\ge m.
\]

### Vì sao tiền tố của chuỗi ghép là đúng mẫu cần so?

M Kí tự đầu của S chính là P. Z[i] so vùng bắt đầu ở i với những kí tự đầu này. Khớp ít nhất m kí tự tương đương T[t,t+m)=P.

Nếu văn bản còn ít hơn m kí tự từ t tới cuối, Z[i] bị chặn bởi chiều dài suffix và không thể đạt m. Không cần tạo một đoạn vượt cận rồi so sau.

Dấu phân cách không thuộc văn bản ngăn một lần khớp từ phía T đi vượt quá mẫu ở bên tiền tố: kí tự ngay sau P là #, không bằng một kí tự a-z của T. Vì vậy ở một vị trí văn bản, thực tế Z[i]<=m trong mô hình này.

Điều kiện >=m vẫn diễn đạt trực tiếp mục tiêu “đã khớp hết mẫu”. Khi dùng Z như độ dài khớp tiền tố mẫu, có thể lấy min(Z[i],m) để công bố rõ cận của thông tin cần dùng.

### Chỉ xét các vị trí thuộc T

Không lấy những Z ở bên trong P làm lần xuất hiện trong T. Chúng mô tả sự lặp của mẫu trong chính phần mẫu.

Không lấy vị trí dấu # hoặc quên trừ m+1 khi xuất. Nếu đề cần chỉ số từ 1 của văn bản, xuất t+1; nếu cần chỉ số từ 0, xuất t. Chuyển chỉ số nguồn và độ dài mẫu là hai việc khác nhau.

### Những lần xuất hiện chồng lấn vẫn được giữ

P=`aba`, T=`ababa` có lần xuất hiện ở t=0 và t=2. Hai vùng giao nhau ở một kí tự nhưng đều là những vị trí bắt đầu hợp lệ.

Vòng quét đi qua mọi t, không nhảy t thêm m khi đã tìm thấy mẫu. Nhảy như vậy sẽ đổi bài thành chọn những lần không chồng lấn theo một quy tắc riêng.

### Vì sao cần dấu phân cách không xuất hiện trong dữ liệu?

Nó làm ranh giới mẫu rõ ràng và giữ ý nghĩa Z ở phía văn bản không bị nối sang phần sau mẫu trong tiền tố chuỗi ghép.

Nếu bảng kí tự không có một kí tự dư dễ chọn, có thể mã hóa dữ liệu thành dãy số nguyên và dùng một giá trị phân cách nằm ngoài miền mã. Thuật toán Z chỉ cần phép bằng nhau giữa các phần tử, không phụ thuộc bản thân chúng là chữ cái.

Không đặt # rồi áp dụng nguyên giả thiết “# không có trong dữ liệu” cho một đề cho phép mọi byte. Phải chứng minh tính hợp lệ của dấu tách hoặc dùng một biểu diễn khác được xây dựng rõ ràng.

## 8. Đếm số lần từng tiền tố mẫu xuất hiện trong T

Ở mỗi vị trí t của T, gọi:

\[
L_t=\min(Z_S[m+1+t],m).
\]

Đây là độ dài lớn nhất không vượt m mà tiền tố của P khớp từ t trong T. Vị trí ấy tạo một lần xuất hiện cho **mọi** tiền tố có độ dài:

\[
1,2,\ldots,L_t.
\]

Nếu Lt=0, nó không đóng góp cho tiền tố không rỗng nào.

### Không tăng từng độ dài tại mỗi vị trí

Nếu ở mỗi t chạy một vòng k=1 tới Lt rồi tăng count[k], tổng có thể O(nm) trên P,T toàn a.

Thay vào đó, ghi histogram theo độ dài khớp lớn nhất:

```text
histogram[L_t] tăng 1 khi L_t>0
```

Sau khi quét văn bản, cộng dồn từ độ dài lớn xuống nhỏ:

```cpp
for (int length = m - 1; length >= 1; --length) {
    histogram[length] += histogram[length + 1];
}
```

Giá trị cuối tại k bằng số t có Lt>=k. Đó chính là số lần xuất hiện của tiền tố P[0,k) trong T.

Không đếm riêng một lần ở đầu P cho bài này: miền vị trí đang xét chỉ là văn bản T. Lần bắt đầu t=0 của T, nếu khớp, đã được quét như các t khác.

### Ví dụ có tiền tố ngắn xuất hiện thêm ở cuối

P=`aba`, T=`ababa`. Các Lt theo t=0 tới 4:

```text
3 0 3 0 1
```

Histogram ban đầu có hai vị trí tại độ dài 3, một vị trí tại độ dài 1. Sau cộng dồn:

| Độ dài k | Tiền tố | Số lần trong T |
|---:|---|---:|
| 1 | a | 3 |
| 2 | ab | 2 |
| 3 | aba | 2 |

Kí tự a cuối văn bản tạo một lần cho tiền tố dài 1 nhưng không cho tiền tố dài 2 hoặc 3. Một phép cộng thêm “lần tại nguồn” không kiểm soát sẽ làm sai những con số này.

## 9. Bài toán hoàn chỉnh

Cho hai chuỗi không rỗng P và T, chỉ chứa các chữ thường a-z. Hãy:

1. In mọi vị trí bắt đầu xuất hiện P trong T, chỉ số từ 0, cho phép chồng lấn.
2. Với mỗi k từ 1 tới |P|, in số lần tiền tố P[0,k) xuất hiện trong T.

Ràng buộc:

\[
1\le |P|,|T|\le10^6.
\]

Mẫu có thể dài hơn văn bản. Khi ấy không có lần khớp toàn mẫu, nhưng một số tiền tố ngắn vẫn có thể xuất hiện. Không trả mọi kết quả bằng 0 chỉ vì |P|>|T|.

### Dữ liệu vào

Dòng đầu chứa P. Dòng thứ hai chứa T. Không có khoảng trắng bên trong hai chuỗi.

### Dữ liệu ra

In ba dòng:

1. Số lần toàn mẫu xuất hiện.
2. Các vị trí bắt đầu tăng dần, dòng rỗng nếu không có.
3. M số đếm ứng với tiền tố dài 1,2,...,m.

Số đếm phân biệt vị trí, không loại trùng nội dung. Nhiều lần xuất hiện cùng mẫu chính là những vị trí khác nhau phải được tính.

### Ví dụ

Dữ liệu vào:

```text
aba
ababa
```

Kết quả:

```text
2
0 2
3 2 2
```

### Ví dụ mẫu dài hơn văn bản

Dữ liệu vào:

```text
aaaaa
aaa
```

Kết quả:

```text
0

3 2 1 0 0
```

Không có toàn mẫu dài 5 trong văn bản dài 3. Nhưng tiền tố a xuất hiện ba lần, aa hai lần và aaa một lần.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

vector<int> zFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> z(n, 0);
    int left = 0;
    int right = 0;

    for (int i = 1; i < n; ++i) {
        if (i < right) {
            z[i] = min(right - i, z[i - left]);
        }
        while (i + z[i] < n && s[z[i]] == s[i + z[i]]) {
            ++z[i];
        }
        if (i + z[i] > right) {
            left = i;
            right = i + z[i];
        }
    }
    return z;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string pattern, text;
    cin >> pattern >> text;
    int m = static_cast<int>(pattern.size());
    int n = static_cast<int>(text.size());

    string joined;
    joined.reserve(pattern.size() + 1 + text.size());
    joined += pattern;
    joined += '#';
    joined += text;

    vector<int> z = zFunction(joined);
    vector<int> positions;
    vector<int> prefixOccurrences(m + 2, 0);

    for (int start = 0; start < n; ++start) {
        int indexInJoined = m + 1 + start;
        int matched = min(z[indexInJoined], m);
        if (matched > 0) {
            ++prefixOccurrences[matched];
        }
        if (matched == m) {
            positions.push_back(start);
        }
    }

    for (int length = m - 1; length >= 1; --length) {
        prefixOccurrences[length] += prefixOccurrences[length + 1];
    }

    cout << positions.size() << '\n';
    for (int i = 0; i < static_cast<int>(positions.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << positions[i];
    }
    cout << '\n';

    for (int length = 1; length <= m; ++length) {
        if (length > 1) {
            cout << ' ';
        }
        cout << prefixOccurrences[length];
    }
    cout << '\n';
    return 0;
}
```

### Đếm lần khớp toàn mẫu và đếm tiền tố cùng dùng một Lt

Nếu matched=m, vị trí start được ghi vào positions. Khi đó nó đồng thời đóng góp một lần cho mọi độ dài tiền tố từ 1 tới m thông qua histogram và lượt cộng dồn.

Không tăng riêng prefixOccurrences[m] lần nữa trong nhánh toàn mẫu. Nó đã được tăng ở nhánh matched>0. Đếm hai lần sẽ làm cả các tiền tố ngắn hơn sai sau cộng dồn.

Kết thúc phải có prefixOccurrences[m] bằng positions.size(). Đây là quan hệ kiểm tra cùng một đối tượng qua hai cách lấy kết quả.

### Không cộng dồn sai chiều

Histogram lưu số vị trí có độ khớp **đúng bằng** k. Cần đếm số vị trí có độ khớp **ít nhất** k, nên cộng từ k lớn về k nhỏ.

Cộng từ trái qua phải sẽ tính số Lt không vượt k, một đại lượng khác. Trên ví dụ Lt=[3,0,3,0,1], nó không cho 3,2,2 như yêu cầu.

### Thời gian và bộ nhớ

Độ dài chuỗi ghép N=m+1+n. Tạo chuỗi O(N), tính Z O(N), quét văn bản O(n), cộng dồn và xuất số tiền tố O(m). Danh sách lần xuất hiện có không quá n vị trí.

Tổng thời gian O(n+m), bộ nhớ O(n+m), gồm cả chuỗi ghép,mảng Z,histogram và các vị trí đầu ra.

N tối đa 2000001, chỉ số và mỗi Z đều vừa int. Mỗi prefixOccurrences[k] không vượt n, nên cũng vừa int theo giới hạn bài.

Nếu tính **tổng** các số lần trên mọi độ dài, nó có thể lên tới cỡ nm, lớn hơn int. Đại lượng mới cần kiểu rộng dù từng phần tử mảng vẫn vừa int. Không suy an toàn của một tổng từ an toàn của từng số đếm riêng.

### Đọc chuỗi đúng phạm vi

Cin >> phù hợp P,T không chứa khoảng trắng và không rỗng. Một bài cho phép mẫu rỗng hoặc văn bản có dấu cách cần định dạng,cách đọc và quy tắc vị trí tương ứng.

Với UTF-8, std::string đánh chỉ số theo byte. Bài a-z bảo đảm mỗi phần tử cần so tương ứng một byte. Z function không tự đổi một đoạn byte thành một đoạn theo kí tự người đọc nhìn thấy.
## 11. Phân tích tiền tố trong chính một chuỗi

Khi không có mẫu P và văn bản T riêng biệt, mảng Z của một chuỗi s vẫn mô tả nhiều quan hệ giữa tiền tố và các đoạn khác. Cần xác định miền vị trí đang đếm trước khi dùng lại công thức.

### Tìm các border không rỗng và thực sự ngắn hơn chuỗi

Một border của s là một chuỗi vừa là tiền tố, vừa là hậu tố. Ở đây xét border không rỗng, có độ dài nhỏ hơn n; hai phần được phép chồng lấn.

Hậu tố bắt đầu tại i có độ dài n-i. Với 1<=i<n, hậu tố ấy là border khi và chỉ khi:

\[
Z[i]=n-i,
\]

hay tương đương i+Z[i]=n. Nó phải khớp toàn bộ hậu tố, không chỉ một phần ở đầu hậu tố.

Ví dụ s=`abacaba` có:

- i=4, Z[4]=3: hậu tố `aba` bằng tiền tố dài 3.
- i=6, Z[6]=1: hậu tố `a` bằng tiền tố dài 1.

Các độ dài border là 1 và 3. Vị trí i=2 có Z[2]=1 nhưng 2+1<7; chữ a ở đó là một lần xuất hiện tiền tố bên trong chuỗi, không phải một hậu tố bằng tiền tố.

Có thể thu thập độ dài như sau, với n>0 và z đã tính:

```cpp
vector<int> borderLengths;
for (int start = n - 1; start >= 1; --start) {
    if (start + z[start] == n) {
        borderLengths.push_back(n - start);
    }
}
```

Quét start giảm dần làm độ dài n-start tăng dần. Nếu đề tính cả toàn chuỗi là một border, thêm n riêng. Z[0]=0 theo quy ước bài nên không thể dùng điều kiện 0+Z[0]=n để phát hiện trường hợp đó.

### Đếm mỗi tiền tố xuất hiện bao nhiêu lần trong s

Với một độ dài k>=1, mỗi i>=1 có Z[i]>=k đóng góp một lần xuất hiện tiền tố dài k. Ngoài các vị trí ấy, luôn có đúng một lần bắt đầu tại 0.

Do đó:

\[
\operatorname{occ}[k]
=1+\#\{i:1\le i<n,\ Z[i]\ge k\}.
\]

Tương tự bài mẫu-văn bản, dùng histogram rồi cộng dồn từ lớn xuống nhỏ. Sau đó mới thêm lần tại gốc:

```cpp
vector<int> occurrences(n + 1, 0);
for (int i = 1; i < n; ++i) {
    if (z[i] > 0) {
        ++occurrences[z[i]];
    }
}
for (int length = n - 1; length >= 1; --length) {
    occurrences[length] += occurrences[length + 1];
}
for (int length = 1; length <= n; ++length) {
    ++occurrences[length];
}
```

Với s=`aaaa`, Z=[0,3,2,1]. Histogram từ các vị trí 1,2,3 tạo số đếm 3,2,1,0 sau cộng dồn. Thêm lần bắt đầu tại 0 cho mỗi độ dài cho kết quả:

```text
độ dài:  1 2 3 4
số lần:  4 3 2 1
```

Đây là nơi cần cộng 1 vì đã cố ý bỏ vị trí 0 của chính s. Trong bài P xuất hiện trong T, mọi vị trí của T, kể cả t=0, đã được quét; không thêm một lần của P vào số đếm trong T.

Thuật toán trên vẫn O(n) thời gian và O(n) bộ nhớ. Nếu cần số lần xuất hiện của các border, lấy occurrences[k] tại những độ dài k thỏa điều kiện border, thay vì thực hiện một lượt tìm kiếm riêng cho từng border.

## 12. Kiểm tra chu kỳ và sự lặp nguyên khối

Với s không rỗng, gọi p là một chu kỳ khi 1<=p<=n và:

\[
s[j]=s[j-p]\quad\text{với mọi }p\le j<n.
\]

Điều kiện so phần còn lại sau khi dịch p vị trí với tiền tố cùng độ dài. Với p<n, nó tương đương:

\[
s[p,n)=s[0,n-p)
\iff Z[p]=n-p.
\]

Độ dài n-p cũng là một border. Cùng một quan hệ bằng nhau được nhìn từ độ dài phần trùng nhau hoặc từ khoảng dịch p.

### Chu kỳ không bắt buộc chia hết độ dài chuỗi

Chuỗi `ababa` dài 5 có các chu kỳ 2,4,5:

| P | Phần cần khớp khi dịch | Kết luận |
|---:|---|---|
| 2 | `aba` ở vị trí 2 bằng tiền tố `aba` | Z[2]=3=5-2 |
| 4 | `a` ở vị trí 4 bằng tiền tố `a` | Z[4]=1=5-4 |
| 5 | Không còn cặp kí tự nào phải so | Luôn là chu kỳ |

Chu kỳ nhỏ nhất là 2 dù 5 không chia hết cho 2. Chuỗi có thể kết thúc giữa một lần lặp của khối `ab`.

Nếu đề yêu cầu s bằng việc lặp **nguyên một khối** độ dài p, cần thêm điều kiện n%p==0. Khi ấy s gồm n/p bản sao của s[0,p).

Vì vậy `ababa` không gồm các bản sao nguyên vẹn của `ab`; khối ngắn nhất lặp nguyên vẹn để tạo s là cả chuỗi dài 5. Với `ababab`, khối `ab` dài 2 lặp đúng ba lần.

### Xử lý p=n riêng và tránh đọc Z[n]

Chu kỳ n luôn đúng theo định nghĩa vì không có j trong [n,n). Mảng Z chỉ có chỉ số 0 tới n-1, nên không kiểm tra nó bằng z[n].

Một đoạn mã tìm độ dài khối lặp nguyên vẹn ngắn nhất có thể viết:

```cpp
int shortestBlock = n;  // Yêu cầu n >= 1.
for (int p = 1; p < n; ++p) {
    if (n % p == 0 && z[p] == n - p) {
        shortestBlock = p;
        break;
    }
}
```

Nếu không tìm thấy p<n, kết quả n nghĩa là chỉ dùng một bản sao của cả chuỗi. Nếu đề yêu cầu ít nhất hai bản sao, còn phải kiểm tra shortestBlock<n.

Quét các p mất O(n) sau khi đã tính Z. Không cần tạo chuỗi lặp tạm để kiểm tra từng p. Cũng không được bỏ điều kiện chia hết chỉ vì đã tìm được một chu kỳ hợp lệ.

## 13. Phạm vi thông tin của mảng Z

Mỗi Z[i] trả lời một câu hỏi có cùng điểm gốc: đoạn bắt đầu tại i khớp tiền tố của **toàn chuỗi đang xét** dài bao nhiêu. Đó là lý do ghép P#T biến một bài so mẫu thành bài so với tiền tố.

Mảng Z không tự cung cấp độ dài tiền tố chung của mọi cặp hậu tố tùy ý. Chẳng hạn Z[i] và Z[j] chỉ mô tả quan hệ của hai đoạn với s bắt đầu tại 0; chúng không đủ để suy ra mọi phần khớp tiếp theo giữa s[i..] và s[j..] sau khi cả hai đã khác tiền tố gốc.

Trước một truy vấn so hai đoạn tùy ý, cần chọn cấu trúc phù hợp với bài hoặc xây dựng thêm thông tin và chứng minh cách dùng. Không thay câu hỏi ấy bằng min(Z[i],Z[j]) rồi coi đó là toàn bộ độ dài khớp của hai đoạn.

### Z và prefix function có ý nghĩa chỉ số khác nhau

| Đại lượng | Câu hỏi tại chỉ số i |
|---|---|
| Z[i] | Có bao nhiêu kí tự từ vị trí bắt đầu i khớp tiền tố của toàn s? |
| Prefix function pi[i] | Border thực sự dài nhất của đoạn s[0,i+1) có độ dài bao nhiêu? |

Một bên cố định vị trí bắt đầu của đoạn cần so; bên kia xét tiền tố kết thúc tại i. Không lấy công thức nhảy pi[i-1] đặt vào thuật toán Z hoặc xem Z[i] là border dài nhất của s[0,i+1).

Cả hai có thể dùng trong những bài so khớp và phân tích tiền tố. Lựa chọn phụ thuộc thông tin cần lấy và cách biểu diễn lời giải. Bài này dùng trực tiếp các độ dài khớp theo vị trí bắt đầu nên Z là một biểu diễn thuận tiện.

### Dữ liệu được xem là tĩnh

Mảng Z được xây dựng cho một chuỗi cố định. Sửa một kí tự có thể thay đổi nhiều giá trị, kể cả các đoạn bắt đầu xa vị trí sửa vì chúng cùng tham chiếu tiền tố.

Không suy ra cập nhật O(1) bằng cách chỉ tính lại Z tại chỉ số vừa sửa. Nếu đề có nhiều thao tác cập nhật, cần phân tích lại mô hình và ràng buộc; cận O(n) ở đây là cho một lần xây dựng trên dữ liệu tĩnh.

### Hợp đồng đầu vào thuộc về lời giải

Dấu tách # hợp lệ do bài mẫu chỉ nhận a-z. Khi bảng kí tự đổi, phải chọn dấu tách hoặc mã hóa dãy thích hợp. Nếu dữ liệu được xem là dãy số nguyên, phần tử dấu tách cũng phải khác mọi giá trị dữ liệu.

Mẫu rỗng là một hợp đồng khác: có bài tính nó xuất hiện tại n+1 ranh giới giữa kí tự, có bài không cho phép mẫu rỗng. Hàm Z có thể nhận một chuỗi rỗng không có nghĩa chương trình so khớp đã tự giải quyết quy ước này.

Các độ dài trong bài đều là số phần tử liên tiếp. Z không giải bài tìm dãy con không liên tiếp, không bỏ kí tự giữa hai vùng so và không tự chuyển đơn vị chỉ số từ byte sang kí tự Unicode.

## 14. Những lỗi cần nhận ra khi cài đặt

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Dùng i<=right cho box [left,right) | Coi cận phải là một vị trí thuộc box; giữ điều kiện i<right |
| Gán z[i]=z[i-left] mà không lấy min | Sao chép vượt vùng được bảo đảm; chặn bởi right-i |
| Dừng ngay sau khi sao chép min | Bỏ phần có thể khớp thêm ở ngoài right; tiếp tục vòng mở rộng |
| Gán right=i+z[i] ở mọi i | Có thể làm right lùi; chỉ cập nhật khi vượt biên phải cũ |
| Dùng right=i+z[i]-1 trong mã đoạn nửa mở | Trộn hai quy ước, sai chiều dài box và điều kiện nằm trong |
| Đọc s[i+z[i]] trước khi kiểm tra cận | Có thể truy cập ngoài chuỗi; đặt kiểm tra i+z[i]<n trước phép so |
| Quét cả phía P của P#T để đếm trong T | Tính thêm các vị trí thuộc mẫu; chỉ quét m+1+t với 0<=t<n |
| Xuất chỉ số của chuỗi ghép | Kết quả lệch m+1; chuyển về t rồi mới đổi sang chỉ số từ 1 nếu đề yêu cầu |
| Nhảy qua m kí tự sau một lần khớp | Bỏ các lần chồng lấn; xét mọi vị trí bắt đầu |
| Tăng riêng histogram[m] trong nhánh tìm thấy mẫu | Đếm cùng một vị trí hai lần; histogram chỉ nhận một lần theo Lt |
| Cộng histogram từ ngắn tới dài | Không tính số Lt>=k; cần cộng từ dài xuống ngắn |
| Cộng 1 cho mỗi tiền tố trong bài P,T | Thêm một lần không thuộc T; chỉ cộng gốc khi đếm trong chính s và đã bỏ i=0 |
| Với mỗi i, tăng từng k<=Z[i] | Có thể làm bước đếm thành O(n^2) dù bước Z tuyến tính |
| Xem một chu kỳ là một khối lặp nguyên vẹn | Thiếu điều kiện n%p==0 |
| Dùng giá trị Z[0] mà không chốt quy ước | Dễ thiếu hoặc trùng lần tại vị trí 0 |

Khi đọc kết quả sai, tìm xem lỗi nằm ở mảng Z, phép ánh xạ chỉ số sang T hay bước cộng dồn. Ba giai đoạn có những đại lượng đầu ra khác nhau; một Z đúng chưa bảo đảm danh sách vị trí và số đếm đã đúng.

## 15. Tự tạo ca kiểm thử và đối chiếu khi luyện bài

Các tình huống sau là gợi ý để người học kiểm tra cài đặt. Chúng chưa thay cho việc chạy mã và đọc kết quả trên hệ thống chấm.

### Những ca nhỏ có thể tính bằng tay

| P | T | Vị trí toàn mẫu từ 0 | Số lần các tiền tố theo độ dài |
|---|---|---|---|
| `a` | `a` | 0 | 1 |
| `a` | `bbbb` | Không có | 0 |
| `aa` | `aaaa` | 0,1,2 | 4,3 |
| `abc` | `zzabc` | 2 | 1,1,1 |
| `abc` | `ab` | Không có | 1,1,0 |
| `aba` | `ababa` | 0,2 | 3,2,2 |

Ca `abc` trong `zzabc` buộc lời giải giữ lần xuất hiện ở vị trí hợp lệ cuối cùng n-m. Ca `abc` trong `ab` kiểm tra việc mẫu dài hơn văn bản nhưng tiền tố ngắn vẫn xuất hiện.

Đối với hàm Z riêng, nên có chuỗi một kí tự, chuỗi mọi kí tự khác kí tự đầu, toàn a, chuỗi xen kẽ và ví dụ `aabcaabxaaaz` đã dùng để kiểm tra mở rộng từ ranh giới box.

### Lời giải tham chiếu đơn giản cho dữ liệu nhỏ

Một cách kiểm tra độc lập là viết hàm Z chậm: với mỗi i>=1, bắt đầu độ khớp bằng 0 rồi so từng kí tự theo đúng định nghĩa. Nó có thể O(n^2), nhưng phù hợp với chuỗi nhỏ để đối chiếu từng phần tử với bản tuyến tính.

Với bài P,T, có thể dùng hai phép đối chiếu trực tiếp:

1. Với mọi t có đủ m kí tự, so lần lượt T[t+j] với P[j] để thu các lần toàn mẫu.
2. Với từng k=1..m, thử mọi t có đủ k kí tự và so tiền tố P[0,k) với T[t,t+k).

Cách thứ hai cố ý chậm, dùng cho dữ liệu nhỏ. Nó kiểm tra đúng số lần từng tiền tố thay vì chỉ kiểm tra danh sách toàn mẫu, vì hai phần đầu ra có thể sai độc lập.

Khi tự sinh dữ liệu nhỏ, dùng bảng kí tự ít phần tử giúp xuất hiện nhiều đoạn lặp và chồng lấn. Nếu gặp sai khác, giữ nguyên một ca cụ thể cùng hai kết quả để lần theo i,left,right, giá trị sao chép và phần mở rộng.

### Các quan hệ để kiểm tra kết quả

Với n là độ dài chuỗi truyền vào hàm Z:

- Z[0]=0 theo quy ước của bài.
- Với i>=1, 0<=Z[i]<=n-i.
- Hai đoạn s[0,Z[i]) và s[i,i+Z[i]) phải bằng nhau.
- Nếu i+Z[i]<n, hai kí tự ngay sau đoạn khớp phải khác nhau.

Với bài P,T, gọi count[k] là số lần tiền tố dài k trong T:

\[
0\le \operatorname{count}[m]\le\cdots\le
\operatorname{count}[2]\le\operatorname{count}[1]\le n.
\]

Mỗi lần xuất hiện tiền tố dài k+1 cũng là một lần xuất hiện tiền tố dài k tại cùng vị trí. Ngoài ra count[m] phải bằng số phần tử của positions. Khi k>n, count[k] phải bằng 0 vì văn bản không có đủ kí tự cho một lần xuất hiện.

Những quan hệ này giúp phát hiện lỗi nhưng chưa đủ chứng minh kết quả. Chẳng hạn một dãy toàn 0 có thể đơn điệu và vẫn bỏ sót toàn bộ lần khớp; cần đối chiếu nội dung hoặc lời giải tham chiếu.

### Đổi tên kí tự và kiểm tra quy mô lớn

Nếu thay mọi kí tự bằng một ánh xạ một-một, quan hệ bằng nhau giữa các vị trí được giữ nên mảng Z không đổi. Với bài P,T, phải dùng cùng ánh xạ cho cả hai; danh sách vị trí và các số đếm cũng không đổi.

Đổi thứ tự các kí tự trong chuỗi không có tính chất này: thứ tự quyết định các đoạn liên tiếp. Chỉ việc giữ nguyên số lượng mỗi chữ không bảo toàn mảng Z.

Sau khi các ca nhỏ đúng, những chuỗi dài toàn a và các chuỗi xen kẽ giúp kiểm tra cài đặt có thực sự tận dụng box và có tránh vòng tăng từng tiền tố trong bước đếm hay không. Đối chiếu thời gian, bộ nhớ với giới hạn đề; nếu hệ thống chấm báo sai, quá thời gian hoặc lỗi thực thi, dùng loại phản hồi để khoanh vùng rồi quay về một ca có thể giải thích được.

## 16. Câu hỏi tự kiểm tra

1. **Vì sao phải chặn Z[i-left] bởi right-i?** Vì box chỉ bảo đảm vùng trước right; phần sau đó cần so thêm trên vị trí hiện tại.
2. **Khi giá trị sao chép chạm right, Z[i] đã chắc chắn kết thúc chưa?** Chưa. Đó là hết thông tin cũ, không nhất thiết là gặp một cặp kí tự khác nhau.
3. **Tại sao vòng while không làm thuật toán thành O(n^2)?** Các lần tăng mới mở rộng biên phải chỉ đi tới n; mỗi vị trí i có nhiều nhất một lần so kí tự thất bại.
4. **Vị trí t trong T nằm ở đâu trong P#T?** Ở m+1+t. Khi xuất kết quả phải quay về hệ chỉ số của T.
5. **Một Lt=4 đóng góp cho những tiền tố nào?** Các độ dài 1,2,3,4, mỗi độ dài một lần tại vị trí đó; histogram và cộng dồn thực hiện nhóm đóng góp này.
6. **Khi nào cộng thêm lần tại vị trí 0?** Khi đếm tiền tố trong chính s bằng các Z[i] với i>=1 và dùng Z[0]=0. Không cộng thêm vào bài đã quét mọi vị trí của T.
7. **Điều kiện một hậu tố không rỗng ở i là border?** i+Z[i]=n, với 1<=i<n nếu chỉ lấy border thực sự ngắn hơn chuỗi.
8. **Một chu kỳ p có phải luôn chia hết n?** Không. Chia hết là điều kiện bổ sung khi yêu cầu lặp nguyên một khối.

Khi trình bày lời giải trong một cuộc thi, cần nêu rõ định nghĩa Z, bất biến của box, cách chuyển chỉ số trong chuỗi ghép và phép đếm số Lt đạt từng độ dài. Các phần đó nối thuật toán tuyến tính với đúng đại lượng đầu ra mà đề yêu cầu.