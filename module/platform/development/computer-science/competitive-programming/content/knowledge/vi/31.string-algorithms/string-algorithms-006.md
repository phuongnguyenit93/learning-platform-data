# Phân tích va chạm và cách kiểm chứng kết quả dùng hashing

Hashing biểu diễn một chuỗi hoặc một đoạn chuỗi bằng một giá trị ngắn để so sánh nhanh. Sau khi tiền xử lý, rolling hash có thể lấy hash của một đoạn trong O(1), nên thường xuất hiện trong các bài so đoạn, tìm mẫu, tìm đoạn chung hoặc đếm chuỗi khác nhau.

Lợi ích về tốc độ đi kèm một giới hạn: **hai chuỗi khác nhau có thể có cùng hash**. So hash bằng nhau chưa phải là một chứng minh hai chuỗi bằng nhau. Trong lập trình thi đấu, cần hiểu giả định xác suất, số lần so sánh và cách xác nhận ứng viên để biết lời giải đang bảo đảm điều gì dưới giới hạn thời gian và bộ nhớ.

Bài học xây dựng hash đa thức cho đoạn nửa mở [l,r), phân tích single hash và double hash, rồi cài đặt bộ lọc tìm mẫu có bước so sánh chính xác. Tính đúng của ví dụ hoàn chỉnh không phụ thuộc việc có xảy ra va chạm hay không; đổi lại, bước xác nhận có thể làm thời gian xấu nhất tăng lên.

## 1. Hash bằng nhau có ý nghĩa gì?

Gọi H(s) là hash của chuỗi s, với cùng cách mã hóa kí tự và cùng bộ tham số.

Nếu x=y thì chắc chắn H(x)=H(y). Chiều suy ngược không luôn đúng:

\[
H(x)=H(y)\quad\not\Rightarrow\quad x=y.
\]

Một **va chạm** xảy ra khi x khác y nhưng H(x)=H(y). Hai bản sao của cùng chuỗi có cùng hash là hành vi đúng, không phải va chạm.

Với các đoạn đã có cùng độ dài, có thể đọc phép so hash như sau:

| Kết quả so hash | Kết luận hợp lệ |
|---|---|
| Khác nhau | Hai đoạn chắc chắn khác nhau, nếu phép tính hash được cài đúng và dùng cùng tham số |
| Bằng nhau | Hai đoạn là ứng viên bằng nhau; có thể thật sự bằng hoặc có va chạm |

Nếu dùng bộ khóa gồm cả độ dài, hai chuỗi có độ dài khác nhau được phân biệt ngay trước khi so nội dung. Độ dài là một phần thông tin hữu ích nhưng không loại bỏ va chạm giữa các chuỗi cùng độ dài.

### Vì sao không thể loại hết va chạm bằng một số có kích thước cố định?

Hash modulo M chỉ có M giá trị từ 0 tới M-1. Trong khi đó, với bảng kí tự có ít nhất hai kí tự, số chuỗi có thể xét tăng theo cấp số nhân của độ dài.

Khi số chuỗi trong miền đầu vào lớn hơn số giá trị hash, nguyên lý ngăn kéo bảo đảm phải có ít nhất hai chuỗi khác nhau vào cùng một giá trị. Dùng cặp hash mở rộng số khóa có thể có, nhưng vẫn là một miền hữu hạn.

Vì vậy cần phân biệt hai mục tiêu:

- Làm khả năng va chạm đủ nhỏ trong một mô hình ngẫu nhiên đã nêu.
- Xác nhận kết quả bằng dữ liệu thật để đúng kể cả khi có va chạm.

Double hashing phục vụ mục tiêu thứ nhất. Bước so sánh chính xác hoặc một thuật toán xác định có thể phục vụ mục tiêu thứ hai.

## 2. Hash đa thức và cách lấy hash một đoạn

Cho chuỗi s độ dài n, đánh chỉ số từ 0. Mã hóa mỗi kí tự thành số c[i], chọn cơ số B và modulo M. Đặt:

\[
P[0]=1,\qquad P[k+1]=P[k]B\bmod M,
\]

\[
F[0]=0,\qquad F[i+1]=(F[i]B+c[i])\bmod M.
\]

Khi ấy F[r] là hash của tiền tố s[0,r), trong đó kí tự đầu mang lũy thừa lớn nhất.

Hash đã chuẩn hóa của đoạn [l,r) là:

\[
H(l,r)=\bigl(F[r]-F[l]P[r-l]\bigr)\bmod M.
\]

Sau khi đưa kết quả về [0,M), biểu thức này bằng:

\[
c[l]B^{r-l-1}+c[l+1]B^{r-l-2}+\cdots+c[r-1]
\pmod M.
\]

Hai đoạn cùng nội dung và cùng độ dài có cùng biểu thức, dù bắt đầu ở hai vị trí khác nhau. Không phải nhân thêm theo chỉ số bắt đầu khi dùng đúng công thức trên.

### Những quy ước cần chốt

- Đoạn [l,r) có độ dài r-l, với 0<=l<=r<=n.
- Cùng một kí tự phải có cùng mã trong mọi chuỗi được so.
- Hai hash chỉ được so trực tiếp nếu dùng cùng B và M.
- Với phép kiểm tra bằng nhau, so độ dài trước hoặc đưa độ dài vào khóa.
- Nếu có hai thành phần hash, từng thành phần phải giữ đúng bộ tham số tương ứng.

Ví dụ mã hóa byte bằng giá trị unsigned char cộng 1 cho các mã từ 1 tới 256. Với modulo lớn hơn 256, các mã kí tự khác nhau vẫn là những phần tử khác nhau modulo M. Phép cộng 1 tránh dùng 0 làm mã kí tự, nhưng không biến hash thành một mã hóa không va chạm.

### Phép trừ modulo và kiểu số

Nếu mọi toán hạng đã nằm trong [0,M), có thể tính:

```cpp
value = (prefix[r] + MOD
         - prefix[l] * power[r - l] % MOD) % MOD;
```

Phải bảo đảm phép nhân và cả tổng trung gian vừa kiểu số trước khi lấy modulo. Việc giá trị cuối nhỏ hơn M không có nghĩa tích trung gian nhỏ.

Với M xấp xỉ 10^9 và các thừa số đều nhỏ hơn M, dùng uint64_t cho phép nhân là đủ vì tích nhỏ hơn khoảng 10^18. Nếu đổi sang modulo lớn hơn, cần tính lại cận; không sao chép kết luận về kiểu số sang bộ tham số khác.

Không dùng số nguyên có dấu 32 bit để nhân hai số gần 10^9. Tràn số trong phép nhân không phải là một va chạm của mô hình hash đã chọn; nó là lỗi cài đặt khiến chương trình tính một đại lượng khác.

## 3. Va chạm khác lỗi cài đặt như thế nào?

Một lời giải có thể sai ngay cả khi bộ hash đang dùng chưa tạo va chạm trên ca kiểm thử. Các lỗi chỉ số và biểu diễn thường dễ gặp hơn việc quan sát trực tiếp một va chạm hiếm.

| Tình huống | Bản chất |
|---|---|
| Hai đoạn khác nhau nhưng hash đúng theo công thức lại bằng nhau | Va chạm |
| Hai đoạn bằng nhau nhưng hash khác do dùng hai cơ số khác nhau | Tham số không nhất quán |
| Lấy power[r-l+1] cho đoạn [l,r) | Sai độ dài hoặc trộn đoạn đóng với đoạn nửa mở |
| Phép nhân bị tràn trước khi lấy modulo | Sai số học trong cài đặt |
| Kết quả phép trừ còn âm rồi bị so với giá trị đã chuẩn hóa | Sai chuẩn hóa modulo |
| Một phía đánh chỉ số byte, phía kia đánh chỉ số kí tự hiển thị | Hai bên đang so các đơn vị khác nhau |
| So hai độ dài khác nhau chỉ qua một số hash | Thiếu điều kiện bằng độ dài |

Khi gặp Wrong Answer, không nên lập tức đổi modulo rồi coi như đã tìm được nguyên nhân. Trước hết cần biết chương trình có đang tính đúng hash định nghĩa hay không và có chuyển đúng chỉ số đoạn hay không.

Một dấu hiệu hữu ích: nếu hai đoạn bằng nhau mà chương trình cho hash khác nhau, đó không phải loại va chạm đang được phân tích. Hash xác định với cùng tham số phải cho cùng kết quả trên cùng nội dung.

## 4. Phải nêu mô hình trước khi nói xác suất

Một hàm hash với B,M cố định là một hàm xác định. Với một cặp chuỗi đã cố định, nó hoặc va chạm hoặc không; bản thân phép tính không thực hiện một lần thử xác suất.

Câu nói “xác suất va chạm khoảng 1/M” thường dựa trên một mô hình coi các giá trị hash là gần đều và độc lập. Đây có thể là ước lượng thực hành, nhưng không tự động là định lý cho mọi cặp chuỗi và mọi cơ số cố định.

Một cách phân tích khác là cố định đầu vào rồi chọn ngẫu nhiên cơ số. Khi ấy nguồn ngẫu nhiên nằm ở tham số, còn cặp chuỗi được xét độc lập với lựa chọn đó.

### Cận cho một cơ số ngẫu nhiên trên trường hữu hạn

Giả sử:

- M là số nguyên tố.
- x,y là hai chuỗi khác nhau, cùng độ dài L>=1.
- Mã các kí tự nằm trong miền không gây đồng nhất hai kí tự khác nhau modulo M.
- B được chọn đều từ một tập S gồm các phần tử khác nhau modulo M.
- Cặp x,y không được chọn dựa trên giá trị B vừa lấy.

Hiệu hai hash là một đa thức khác không theo B:

\[
D(B)=H_B(x)-H_B(y)\pmod M.
\]

Bậc của D không vượt L-1. Trên trường modulo số nguyên tố, một đa thức khác không bậc d có nhiều nhất d nghiệm. Vì thế:

\[
\Pr[H_B(x)=H_B(y)]
\le \min\left(1,\frac{L-1}{|S|}\right).
\]

Đây là một cận trên theo bậc, có thể khá lỏng. Nó không khẳng định xác suất luôn đúng bằng 1/M và cũng không khẳng định mọi cặp đều đạt cận đó.

Ví dụ L=10^5 và |S| xấp xỉ 10^9 cho cận cỡ 10^-4 cho một cặp theo lập luận này. Con số lớn hơn nhiều so với 10^-9; đó là hai cách đánh giá dựa trên giả định khác nhau, không được thay thế tùy tiện.

### Vì sao các điều kiện quan trọng?

Nếu hai kí tự khác nhau đã có mã bằng nhau modulo M, đa thức hiệu có thể trở thành đa thức không ngay từ cách mã hóa. Khi đó không dùng được lập luận “đa thức khác không có ít nghiệm”.

Nếu dùng phép tràn uint64_t, số học tương đương modulo 2^64. Miền này không phải trường, nên không thể bê nguyên định lý số nghiệm trên trường vào để chứng minh cùng một cận.

Nếu dữ liệu phụ thuộc vào cơ số đã công bố, cặp chuỗi không còn được cố định độc lập trước lựa chọn ngẫu nhiên. Cần tránh phát biểu một cận cho đầu vào cố định rồi dùng nó như một bảo đảm cho mọi cách chọn dữ liệu thích nghi.

Trong cài đặt có thể lấy cơ số ngẫu nhiên một lần, dùng chung cho mọi chuỗi thuộc cùng phép so và giữ nguyên trong suốt lần chạy. Lấy một cơ số mới cho mỗi chuỗi sẽ phá tính tương thích của hash, không tạo ra một phép so an toàn hơn.

## 5. Nhiều phép so sánh làm rủi ro tích lũy

Một chương trình có thể thực hiện hàng triệu phép so. Đánh giá một phép so riêng lẻ chưa phản ánh rủi ro của toàn bộ lời giải.

### Q phép so đã xác định

Nếu phép so thứ j có xác suất va chạm không quá epsilon[j], bất đẳng thức hợp cho:

\[
\Pr[\text{có ít nhất một va chạm trong các phép so}]
\le \min\left(1,\sum_{j=1}^{Q}\varepsilon[j]\right).
\]

Không cần các sự kiện độc lập để dùng cận hợp này. Nhưng từng epsilon[j] vẫn phải có cơ sở áp dụng cho cặp được xét.

Nếu dùng mô hình lý tưởng mỗi phép so có xác suất 1/M, cận trở thành Q/M, chặn trên bởi 1. Nếu dùng cận đa thức theo độ dài, phải cộng các cận phụ thuộc độ dài tương ứng.

Một chuỗi bị so lặp lại với chính cùng một chuỗi khác không tạo ra các lần thử độc lập mới: với tham số không đổi, kết quả hash vẫn như cũ. Cận hợp có thể đếm dư trong tình huống này; không biến nó thành khẳng định xác suất chính xác.

### Hiệu ứng sinh nhật khi gom K đối tượng

Nếu đưa K chuỗi phân biệt vào một tập hash và coi mọi hash là các giá trị độc lập, phân bố đều trên M khóa, có:

\[
\binom K2=\frac{K(K-1)}2
\]

cặp có khả năng trùng. Số cặp, không chỉ K, quyết định mức rủi ro có ít nhất một va chạm.

Trong mô hình lý tưởng, khi K chưa quá lớn so với M, xác suất có va chạm thường được xấp xỉ bởi:

\[
1-\exp\left(-\frac{K(K-1)}{2M}\right).
\]

Với K=50000 và M xấp xỉ 10^9, số cặp chia M xấp xỉ 1.25; công thức cho xác suất khoảng 71%. Con số này minh họa hiệu ứng sinh nhật dưới mô hình đã nêu, không phải một lời khẳng định rằng mọi tập 50000 chuỗi với polynomial hash cố định có xác suất đó.

Các đoạn con trong cùng một chuỗi có quan hệ với nhau và cùng dùng cơ số, nên không mặc nhiên là các hash độc lập. Không áp dụng công thức sinh nhật như một định lý chính xác chỉ vì đã đếm được K đoạn.

Tuy vậy, bài học thực hành vẫn rõ: một modulo cỡ 10^9 không tạo cùng mức tin cậy cho một phép so và cho một tác vụ gom rất nhiều khóa. Khi đếm các đoạn khác nhau, số đối tượng có thể lên tới n(n+1)/2; cần phân tích quy mô thực sự của lời giải.
## 6. Double hashing cải thiện điều gì?

Double hashing lưu một cặp:

\[
\mathcal H(s)=(H_1(s),H_2(s)).
\]

Hai chuỗi chỉ được coi là ứng viên bằng nhau khi cả hai thành phần bằng nhau. Một va chạm của thành phần thứ nhất có thể bị thành phần thứ hai loại bỏ.

Nếu hai giá trị thực sự độc lập và đều trên các miền có M1,M2 phần tử, xác suất trùng cặp của hai đối tượng phân biệt theo mô hình đó là 1/(M1*M2). Tuy nhiên, không phải cứ viết hai phép modulo là mọi điều kiện độc lập đã được chứng minh.

### Cận theo hai cơ số chọn độc lập

Với hai modulo nguyên tố và các giả thiết mã hóa như phần trước, giả sử B1,B2 được chọn độc lập, đều từ S1,S2. Với một cặp chuỗi khác nhau đã cố định, mỗi sự kiện va chạm phụ thuộc vào cơ số tương ứng.

Khi đó có thể nhân hai cận:

\[
\Pr[H_1(x)=H_1(y)\ \text{và}\ H_2(x)=H_2(y)]
\le
\min\left(1,\frac{L-1}{|S_1|}\right)
\min\left(1,\frac{L-1}{|S_2|}\right).
\]

Nếu dùng cùng một B cho hai modulo, hai sự kiện cùng phụ thuộc một lựa chọn. Không được tự động dùng phép nhân xác suất bằng lập luận độc lập ở trên. Cách dùng ấy vẫn có thể là một lựa chọn thực hành, nhưng cần phân biệt nó với điều đã chứng minh.

Bộ sinh số giả ngẫu nhiên và cách lấy mẫu trong chương trình là một cách hiện thực mô hình, không tự mang lại tính ngẫu nhiên lý tưởng. Khi diễn giải một bảo đảm, cần nói rõ nó dựa trên lựa chọn ngẫu nhiên nào.

### Những cách không tạo thêm độ tin cậy

- Tính cùng một hash hai lần rồi lưu thành một cặp giống nhau không bổ sung thông tin.
- Dùng hai tên biến cho cùng modulo và cơ số vẫn là cùng một hàm.
- Chọn hai bộ tham số nhưng dùng nhầm mảng lũy thừa của thành phần thứ nhất cho cả hai làm hỏng công thức.
- Chạy lại với đúng tham số cũ và đúng đầu vào không tạo một thử nghiệm độc lập mới.
- Chỉ kiểm tra một thành phần trong toán tử so sánh sẽ bỏ tác dụng của thành phần còn lại.

Double hashing giảm rủi ro theo mô hình phù hợp, nhưng vẫn có va chạm về mặt nguyên lý. Nếu đầu ra bắt buộc được xác nhận chính xác, vẫn cần bước xác nhận hoặc một phương pháp xác định phù hợp.

## 7. Dùng hash làm bộ lọc rồi xác nhận bằng nội dung

Xét bài tìm mọi vị trí xuất hiện của mẫu P dài m trong văn bản T dài n, với m>=1. Với mỗi vị trí hợp lệ t, 0<=t<=n-m:

1. So cặp hash của P với cặp hash của T[t,t+m).
2. Nếu khác, loại vị trí t.
3. Nếu bằng, so từng kí tự của hai chuỗi thật.
4. Chỉ ghi t khi phép so nội dung cũng cho bằng nhau.

Không cần tạo một substring mới để xác nhận. Có thể dùng một vòng so kí tự hoặc hàm string::compare với vị trí và độ dài của đoạn.

### Vì sao cách này đúng kể cả khi có va chạm?

Nếu P thật sự xuất hiện tại t, hai đoạn có cùng nội dung, cùng độ dài và cùng tham số hash, nên hash phải bằng. Vị trí t đi qua bộ lọc và được phép so chính xác chấp nhận. Không bỏ sót một lần xuất hiện thật.

Nếu chương trình ghi t, nó đã so nội dung chính xác và thấy bằng nhau. Một va chạm chỉ có thể tạo thêm một ứng viên phải kiểm tra; nó không tạo thêm một vị trí sai trong đầu ra.

Lập luận này dựa vào việc đã xét mọi vị trí hợp lệ, cài đúng hash và luôn xác nhận trước khi chấp nhận. Nếu chỉ xác nhận một vài ứng viên hoặc dừng sau ứng viên đầu bị va chạm, tính đầy đủ có thể mất.

### Thời gian phụ thuộc số ứng viên

Gọi C là số vị trí qua bộ lọc hash. Tiền xử lý mất O(n+m), có O(n) phép lọc O(1), còn xác nhận một ứng viên có thể mất O(m).

Tổng thời gian được chặn bởi:

\[
O(n+m+Cm).
\]

Trong trường hợp xấu nhất, C có thể là n-m+1. Vì vậy cận xấu nhất là O(nm), không phải O(n+m).

Điểm đáng chú ý là C lớn không nhất thiết do va chạm. Nếu P và T đều toàn chữ a, mọi vị trí hợp lệ là một lần xuất hiện thật. Mỗi phép xác nhận vẫn phải đọc m kí tự nếu so từ đầu, dẫn tới khoảng (n-m+1)m phép so.

Vì thế “va chạm hiếm” không đủ để chứng minh phần xác nhận luôn nhanh. Phải đếm cả những lần khớp thật và phần nội dung bị đọc lại.

Nếu n,m lớn và cần tìm tất cả lần xuất hiện chính xác trong thời gian tuyến tính, có thể chọn KMP hoặc Z function. Hash kèm xác nhận là một cách kiểm chứng đúng, nhưng không thay cho việc chứng minh cận thời gian của bài đang giải.

## 8. Ví dụ hoàn chỉnh: tìm mẫu với xác nhận chính xác

Cho hai chuỗi không rỗng P,T chỉ chứa chữ thường a-z. Hãy in các vị trí từ 0 mà P xuất hiện trong T, cho phép các lần chồng lấn.

Để tập trung vào bước kiểm chứng, dùng giới hạn minh họa:

\[
1\le |P|,|T|\le5000.
\]

Với giới hạn này, một cách xác nhận trực tiếp có cận số phép so kí tự không quá O(nm). Khi áp dụng cho đề khác, vẫn phải đối chiếu với giới hạn thực tế của đề và hệ thống chấm; không suy từ ví dụ này rằng mọi kích thước đều phù hợp.

### Dữ liệu vào và ra

Dòng đầu chứa P, dòng thứ hai chứa T. Hai chuỗi không có khoảng trắng.

In hai dòng:

1. Số lần xuất hiện.
2. Các vị trí bắt đầu tăng dần, dòng rỗng nếu không có.

Ví dụ vào:

```text
ana
bananana
```

Ví dụ ra:

```text
3
1 3 5
```

Các lần xuất hiện ở 1,3,5 có chồng lấn. Nếu mẫu dài hơn văn bản, không có vị trí hợp lệ và dòng thứ hai rỗng.

### Cài đặt C++17

Hai bộ tham số dưới đây được cố định để mã ngắn và tái hiện được. Bài không gán một xác suất bảo đảm cho riêng lựa chọn cố định này. Kết quả chính xác đến từ bước text.compare, không đến từ việc tuyên bố cặp hash không thể va chạm.

```cpp
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

struct HashValue {
    uint64_t first;
    uint64_t second;

    bool operator==(const HashValue& other) const {
        return first == other.first && second == other.second;
    }
};

class DoubleHash {
private:
    static constexpr uint64_t MOD1 = 1000000007ULL;
    static constexpr uint64_t MOD2 = 1000000009ULL;
    static constexpr uint64_t BASE1 = 911382323ULL;
    static constexpr uint64_t BASE2 = 972663749ULL;

    vector<uint64_t> prefix1, prefix2;
    vector<uint64_t> power1, power2;

public:
    explicit DoubleHash(const string& s) {
        int n = static_cast<int>(s.size());
        prefix1.assign(n + 1, 0);
        prefix2.assign(n + 1, 0);
        power1.assign(n + 1, 1);
        power2.assign(n + 1, 1);

        for (int i = 0; i < n; ++i) {
            uint64_t code =
                static_cast<uint64_t>(static_cast<unsigned char>(s[i])) + 1;

            power1[i + 1] = power1[i] * BASE1 % MOD1;
            power2[i + 1] = power2[i] * BASE2 % MOD2;
            prefix1[i + 1] = (prefix1[i] * BASE1 + code) % MOD1;
            prefix2[i + 1] = (prefix2[i] * BASE2 + code) % MOD2;
        }
    }

    // Hash cua doan nua mo [left, right).
    // Dieu kien: 0 <= left <= right <= do dai chuoi.
    HashValue get(int left, int right) const {
        int length = right - left;
        uint64_t value1 =
            (prefix1[right] + MOD1
             - prefix1[left] * power1[length] % MOD1) % MOD1;
        uint64_t value2 =
            (prefix2[right] + MOD2
             - prefix2[left] * power2[length] % MOD2) % MOD2;
        return {value1, value2};
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string pattern, text;
    if (!(cin >> pattern >> text)) {
        return 0;
    }

    int m = static_cast<int>(pattern.size());
    int n = static_cast<int>(text.size());
    if (m > n) {
        cout << 0 << '\n' << '\n';
        return 0;
    }

    DoubleHash patternHash(pattern);
    DoubleHash textHash(text);
    HashValue target = patternHash.get(0, m);
    vector<int> positions;

    for (int start = 0; start <= n - m; ++start) {
        if (!(textHash.get(start, start + m) == target)) {
            continue;
        }

        // Chi chap nhan sau khi so noi dung that.
        if (text.compare(static_cast<size_t>(start),
                         static_cast<size_t>(m), pattern) == 0) {
            positions.push_back(start);
        }
    }

    cout << positions.size() << '\n';
    for (int i = 0; i < static_cast<int>(positions.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << positions[i];
    }
    cout << '\n';
    return 0;
}
```

### Những chi tiết giữ phép tính đúng

Các phần tử prefix và power luôn nhỏ hơn modulo tương ứng. Tích hai giá trị như vậy nhỏ hơn khoảng 10^18, vừa uint64_t. Phần cộng code trong lúc xây prefix cũng không vượt giới hạn kiểu này.

Trong phép lấy đoạn, prefix[right]+MOD không nhỏ hơn phần bị trừ, vì phần bị trừ đã lấy modulo và nhỏ hơn MOD. Do đó biểu thức unsigned không bị trừ xuống dưới 0 trước khi lấy modulo cuối.

Hai đối tượng patternHash và textHash dùng cùng các hằng số. Hash của mọi đoạn được chuẩn hóa về cùng vị trí lũy thừa, nên có thể so trực tiếp khi độ dài đều là m.

Vòng for dùng start<=n-m để giữ cả vị trí hợp lệ cuối cùng. Nhánh m>n được xử lý trước, và đầu vào bảo đảm m>=1. Không cần giải thích một mẫu rỗng xuất hiện ở những ranh giới nào trong ví dụ này.

### Độ phức tạp và mức bảo đảm

Mỗi đối tượng hash có bốn mảng độ dài tương ứng cộng 1. Cùng với hai chuỗi và danh sách vị trí, bộ nhớ O(n+m).

Thời gian O(n+m+Cm), xấu nhất O(nm). Việc dùng hai modulo chỉ giúp lọc bớt ứng viên giả trong nhiều dữ liệu; nó không đổi cận xấu nhất do các lần xuất hiện thật.

Nếu bỏ text.compare và ghi ngay mọi vị trí có cặp hash bằng nhau, phần tìm kiếm sau tiền xử lý trở thành O(n), nhưng mức bảo đảm đầu ra đã thay đổi: va chạm có thể làm xuất hiện vị trí sai. Cần mô tả đúng phiên bản mà mình thực sự cài đặt.
## 9. Xác nhận ở đâu để không bỏ mất đáp án?

Một bộ lọc tìm mẫu duyệt đủ mọi vị trí có cấu trúc đơn giản: hash chỉ loại những đoạn chắc chắn khác và phép so thật quyết định việc ghi kết quả. Những bài dùng hash để điều khiển một quá trình tìm kiếm cần xem xét nhiều hơn.

### Không chỉ giữ một đại diện tùy ý cho mỗi hash

Giả sử đang đếm số chuỗi khác nhau. Hai chuỗi x,y khác nhau có cùng hash, và chương trình chỉ lưu x làm đại diện cho khóa đó.

Khi y xuất hiện, so chính xác với x cho kết quả khác. Nếu chương trình bỏ y vì “khóa đã có”, nó đã mất một chuỗi phân biệt. Khi một bản sao của y xuất hiện về sau, đại diện x cũng không đủ để nhận ra bản sao này.

Để xử lý chính xác, một bucket hash có thể cần chứa nhiều nhóm nội dung khác nhau. Mỗi chuỗi mới phải được đối chiếu với các đại diện thích hợp trong bucket; nếu không bằng đại diện nào thì tạo một nhóm mới.

Hash lúc này chỉ chọn một tập ứng viên nhỏ hơn để so, còn quan hệ bằng nhau vẫn do nội dung quyết định. Nếu nhiều chuỗi rơi vào cùng bucket, chi phí tìm và so trong bucket có thể lớn. Không thể kết luận O(1) cho cả thao tác chỉ từ việc tính khóa O(1).

### Hash của bảng băm và hash dùng làm định danh không giống nhau

Một unordered_set<string> dùng hàm băm để chọn bucket, nhưng vẫn dùng phép so bằng nhau của string để phân biệt các khóa thật. Các khóa có cùng hash không tự bị coi là cùng chuỗi.

Ngược lại, nếu tự chuyển mỗi chuỗi thành một số rolling hash rồi lưu vào unordered_set<uint64_t>, khóa thật của cấu trúc dữ liệu đã là số đó. Hai chuỗi khác nhau cùng số sẽ bị gộp vì hai khóa số đúng là bằng nhau. Bảng băm không còn giữ nội dung chuỗi để giúp phân biệt.

Do đó cần tách hai loại vấn đề:

- Va chạm trong một bảng băm được xử lý đúng về ngữ nghĩa nhưng có thể làm hiệu năng xấu đi.
- Va chạm của khóa đại diện cho nội dung có thể làm đáp án sai nếu đã bỏ nội dung và coi khóa là định danh duy nhất.

Dùng unordered_set không tự sửa quyết định mô hình hóa khóa của người viết lời giải.

### Tìm kiếm nhị phân trên độ dài khớp

Với hai đoạn, mệnh đề “hai tiền tố dài k bằng nhau” có tính đơn điệu: khi sai ở một k, nó sai ở mọi độ dài lớn hơn còn hợp lệ. Tìm kiếm nhị phân độ dài tiền tố chung dựa vào tính chất này.

Nếu thay phép bằng nhau bằng “hash bằng nhau”, một va chạm có thể trả về đúng ở độ dài thực tế đã khác. Mệnh đề hash cũng không được bảo đảm đơn điệu trên các độ dài vì có thể trùng ở độ dài này rồi khác ở độ dài kế tiếp.

Một lần rẽ nhánh sai có thể loại bỏ khoảng chứa độ dài tiền tố chung thật. Đến cuối mới so lại độ dài được trả về và thấy khác chỉ chứng minh ứng viên cuối sai; nó chưa chỉ ra đáp án đúng trong phần đã bỏ.

Muốn giữ tính đúng xác định, có thể dùng phép kiểm tra chính xác tại mỗi quyết định cần thiết, hoặc có một bước tính lại chính xác toàn bộ kết quả liên quan khi kiểm tra thất bại. Cả hai cách đều cần phân tích lại tổng chi phí. Việc thử giảm đáp án từng kí tự sau một kết quả hash sai không tự có cận thời gian tốt.

### Bài tìm đoạn chung và việc giữ ứng viên

Trong bài tìm một đoạn chung dài k của hai chuỗi, có thể gom các đoạn của chuỗi thứ nhất theo hash rồi quét chuỗi thứ hai. Nếu một bucket chứa nhiều nội dung, chỉ so đoạn đang xét với một đại diện có thể bỏ lỡ một đại diện khác thật sự bằng nó.

Muốn phép kiểm tra tồn tại đoạn chung dài k là chính xác, phải xử lý đủ những ứng viên cần thiết trong bucket hoặc dùng một cấu trúc có phép bằng nhau thật. Nếu phép kiểm tra này phục vụ tìm kiếm nhị phân, một kết quả sai còn có thể dẫn tới đáp án độ dài sai.

Một nguyên tắc hữu ích là vẽ lại những quyết định mà hash chi phối: bỏ đoạn nào, gộp đối tượng nào, giữ đại diện nào, đi nhánh nào. Bước xác nhận phải bao phủ được ảnh hưởng của các quyết định ấy, thay vì chỉ kiểm tra một dòng kết quả cuối.

## 10. Va chạm nhỏ để nhìn rõ bước xác nhận

Để học cách kiểm chứng, có thể cố ý dùng bộ tham số yếu trên dữ liệu nhỏ. Đây là một cách quan sát tình huống va chạm, không phải lựa chọn khuyến nghị cho lời giải cần lọc hiệu quả.

Mã hóa a=1,b=2,...,z=26, lấy B=3 và M=101. Với chuỗi hai kí tự:

\[
H(c_0c_1)=(c_0B+c_1)\bmod M.
\]

Khi đó:

\[
H(\text{ad})=1\cdot3+4=7,
\]

\[
H(\text{ba})=2\cdot3+1=7.
\]

Hai chuỗi khác nhau, cùng độ dài, nhưng có cùng hash. Nếu tìm mẫu P=`ad` trong T=`ba`, bộ lọc hash đánh dấu vị trí 0 là ứng viên; phép so thật phải loại nó và kết quả cuối không có lần xuất hiện.

Ví dụ còn cho thấy việc chỉ thêm một modulo khác không nhất thiết sửa mọi cấu trúc yếu. Hai biểu thức trên đã bằng nhau như số nguyên, nên vẫn bằng nhau nếu lấy cả modulo 101 và 103 với cùng B=3. Một cặp modulo chỉ hữu ích tương ứng với thông tin thực sự khác mà nó cung cấp.

Đây là cơ số nhỏ hơn miền mã, làm các cách biểu diễn đa thức có thể trùng ngay trước khi lấy modulo. Chọn cơ số lớn hơn miền mã có thể tránh loại ví dụ nguyên đơn giản này, nhưng phép lấy modulo vẫn cho phép các va chạm khác khi miền chuỗi đủ lớn.

Nếu cần tìm thêm ca va chạm để kiểm tra chương trình, có thể liệt kê các chuỗi ngắn trên một bảng chữ nhỏ, nhóm theo hash yếu và giữ hai chuỗi khác nội dung cùng khóa. Việc liệt kê chỉ là công cụ tạo dữ liệu kiểm thử; nó không chứng minh bộ tham số lớn hơn không va chạm khi chưa tìm thấy ví dụ.

Trong ví dụ C++ hoàn chỉnh, hai bộ tham số mạnh hơn không làm bước text.compare trở nên thừa về mặt bảo đảm. Vai trò của chúng là giảm ứng viên giả; tính đúng vẫn do điều kiện so nội dung quyết định.

## 11. Chọn cách bảo đảm theo bài toán và ràng buộc

| Cách dùng | Điều bảo đảm | Chi phí hoặc giới hạn cần xét |
|---|---|---|
| Một hash, chấp nhận trực tiếp khi bằng | Có thể sai vì va chạm | Rủi ro phụ thuộc mô hình, tham số và số phép so |
| Hai hash, chấp nhận trực tiếp khi cả hai bằng | Vẫn có thể sai; rủi ro thường được giảm trong mô hình phù hợp | Tốn thêm bộ nhớ, phép toán; không tự có tính độc lập |
| Hash lọc rồi so nội dung cho mọi ứng viên cần xét | Có thể cho kết quả xác định chính xác | Tổng chi phí so thật có thể lớn |
| Thuật toán xác định cho đúng loại bài | Đúng dựa trên bất biến và chứng minh của thuật toán | Cần chọn phương pháp phù hợp với phép truy vấn |

Với tìm mẫu đơn, Z function hoặc KMP cho phép xử lý chính xác trong thời gian tuyến tính theo tổng độ dài. Với nhiều truy vấn so đoạn tùy ý, cấu trúc hậu tố và thông tin LCP là một hướng có thể cân nhắc tùy yêu cầu và giới hạn. Không có một lựa chọn tốt nhất chỉ từ câu “bài về chuỗi”; phải nhìn vào loại truy vấn, số lượng và tính chất dữ liệu.

Nếu cho phép lời giải xác suất, nên nêu rõ rằng kết quả dựa vào xác suất tránh va chạm, cách chọn tham số và số phép kiểm tra dự kiến. Một lời giải được chấp nhận trên bộ test không chuyển thành một chứng minh rằng hash là đơn ánh.

Nếu cần kết quả chính xác và dùng hash kèm xác nhận, phải tính tổng độ dài thực sự được so lại. Có thể đạt hiệu quả tốt trên nhiều dữ liệu nhưng vẫn không phù hợp khi giới hạn xấu nhất quá lớn.

### Khi thử lại với tham số mới

Có thể thiết kế quy trình lấy hash bằng tham số ngẫu nhiên mới khi một kiểm tra chính xác phát hiện ứng viên sai. Tuy nhiên:

- Phải có cách kiểm tra thất bại đáng tin cậy.
- Không được xuất một kết quả chưa xác nhận chỉ vì đã thử lại vài lần.
- Thử lại cần xây dựng lại những cấu trúc phụ thuộc tham số.
- Số lần thử và thời gian kỳ vọng cần phân tích theo mô hình đã chọn.
- Các lần khớp thật gây tốn xác nhận sẽ không biến mất khi đổi tham số.

Với thuật toán luôn xác nhận trước khi trả kết quả đúng nhưng có thời gian chạy phụ thuộc lựa chọn ngẫu nhiên, tính ngẫu nhiên nằm ở chi phí. Với thuật toán bỏ xác nhận và có thể trả sai do va chạm, tính ngẫu nhiên ảnh hưởng kết quả. Hai hợp đồng này cần được trình bày riêng khi giải thích lời giải.

## 12. Tự tạo ca kiểm thử cho hash và bước xác nhận

Các gợi ý dưới đây dành cho người học kiểm tra lời giải. Chúng không phải tuyên bố mã trong bài đã được biên dịch, đã chạy hay đã nhận Accepted.

### Kiểm tra hash đoạn trước khi kiểm tra cả bài

Trên một chuỗi nhỏ, liệt kê các đoạn [l,r). Tính hash của từng đoạn theo hai cách:

1. Lấy từ mảng prefix và power.
2. Duyệt trực tiếp các kí tự trong đoạn, bắt đầu hash từ 0 và lặp phép nhân cơ số rồi cộng mã.

Hai giá trị phải bằng nhau với cùng tham số. Phép đối chiếu này phát hiện sai chỉ số, sai lũy thừa và sai chuẩn hóa; nó chưa chứng minh không có va chạm giữa các nội dung khác nhau.

Cần có các đoạn:

- Rỗng [l,l), nếu lớp hash cho phép truy vấn này; giá trị theo công thức là 0.
- Một kí tự, cả ở đầu và cuối chuỗi.
- Toàn bộ chuỗi [0,n).
- Hai đoạn bằng nhau nhưng nằm ở các vị trí khác nhau.
- Hai đoạn cùng độ dài, chỉ khác kí tự đầu hoặc kí tự cuối.

Khi so bằng nhau, kiểm tra theo thứ tự “độ dài bằng nhau, sau đó hash bằng nhau”. Đoạn rỗng hợp lệ trong lớp hash không có nghĩa hợp đồng bài tìm mẫu đã cho phép mẫu rỗng.

### Kiểm tra kết quả tìm mẫu bằng cách trực tiếp

Với chuỗi nhỏ, dùng lời giải tham chiếu xét mọi vị trí start hợp lệ rồi so từng kí tự. Đối chiếu toàn bộ danh sách vị trí, không chỉ số lượng.

| P | T | Vị trí đúng từ 0 | Mục đích |
|---|---|---|---|
| `a` | `a` | 0 | Kích thước nhỏ nhất |
| `a` | `bbbb` | Không có | Bộ lọc không được tự tạo đáp án |
| `ab` | `ab` | 0 | Mẫu bằng toàn văn bản |
| `ab` | `zzab` | 2 | Lần khớp ở vị trí hợp lệ cuối |
| `aaa` | `aaaaa` | 0,1,2 | Giữ chồng lấn và nhiều lần khớp thật |
| `abcd` | `abc` | Không có | Mẫu dài hơn văn bản |
| `abc` | `abxabc` | 3 | Một đoạn gần giống đứng trước lần khớp thật |

Ngoài các ca này, dùng hash yếu đã phân tích với P=`ad`, T=`ba` để chủ động đi qua nhánh “hash bằng nhưng nội dung khác”. Kết quả cuối vẫn phải không có vị trí nào.

Nếu thay bộ tham số của một lời giải có xác nhận đầy đủ, danh sách đầu ra phải giữ nguyên. Số ứng viên hash và thời gian xác nhận có thể thay đổi; đáp án chính xác thì không.

### Dữ liệu để quan sát thời gian và bộ nhớ

Chuỗi P,T toàn a khiến mọi cửa sổ hợp lệ là ứng viên thật. Nó kiểm tra xem phân tích có tính đến chi phí xác nhận những lần đúng hay chỉ tính va chạm.

Các chuỗi có tiền tố dài giống nhau rồi khác ở gần cuối tạo các phép so thật dài khi ứng viên qua bộ lọc. Với bộ hash yếu, có thể tạo thêm nhiều ứng viên giả để quan sát đường xử lý bị va chạm.

Chuỗi ngẫu nhiên trên bảng chữ nhỏ thường có nhiều lặp hơn so với bảng chữ lớn. Dùng nhiều kiểu dữ liệu giúp phát hiện các dạng lỗi khác nhau, nhưng thời gian tốt trên một tập ngẫu nhiên không chứng minh cận xấu nhất.

Kiểm tra bộ nhớ gồm cả các mảng prefix, power của từng thành phần hash, chuỗi gốc, danh sách ứng viên và dữ liệu trong các bucket. Double hashing không chỉ làm tăng số phép so mà còn tăng lượng lưu trữ tiền xử lý.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer, lưu lại ca sai nhỏ nhất có thể giải thích. Kiểm tra theo thứ tự:

1. Miền chỉ số và độ dài đoạn có đúng không?
2. Hash trực tiếp có bằng hash lấy từ prefix không?
3. Các chuỗi có dùng chung tham số và mã hóa không?
4. Có bỏ nội dung hoặc gộp nhóm chỉ dựa trên khóa hash không?
5. Có bước so nội dung nào được bỏ qua hoặc một nhánh tìm kiếm bị quyết định sai không?

Nếu bị Time Limit Exceeded, đếm số lần so nội dung và tổng độ dài đã đọc lại, không chỉ số truy vấn hash. Nếu bị lỗi thực thi, kiểm tra cận mảng và các điều kiện m>n, đoạn rỗng, chỉ số cuối trước khi nghi ngờ va chạm.

Thay tham số có thể làm một ca sai do va chạm biến mất, nhưng không giải thích được các lỗi công thức hay chỉ số. Cần giữ lời giải tham chiếu và nguyên nhân cụ thể để tránh sửa theo phản hồi một cách mù quáng.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Modulo là số nguyên tố nên không có va chạm | Số nguyên tố hỗ trợ phép phân tích đại số; miền hash vẫn hữu hạn |
| Hash bằng nhau là hai chuỗi bằng nhau | Chỉ là ứng viên bằng nếu chưa có xác nhận |
| Double hashing bảo đảm tuyệt đối | Cặp hash vẫn có thể va chạm |
| Mỗi phép so có rủi ro nhỏ nên toàn chương trình cũng vậy | Cần xét số phép so hoặc số cặp trong tập đối tượng |
| Hai modulo luôn cho hai sự kiện độc lập | Tính độc lập phụ thuộc cách chọn tham số và mô hình |
| Chạy hai lần với cùng tham số tăng độ tin cậy | Cùng dữ liệu và hàm xác định cho lại cùng kết quả |
| Không tìm được va chạm trong test nghĩa là không tồn tại | Test hữu hạn không chứng minh tính đơn ánh trên toàn miền |
| So lại ứng viên làm thời gian luôn tuyến tính | Nhiều ứng viên thật cũng có thể gây O(nm) |
| Kiểm tra kết quả cuối là đủ cho mọi thuật toán dùng hash | Những quyết định gộp nhóm hoặc rẽ nhánh trước đó có thể đã bỏ đáp án |
| uint64_t tự giải quyết mọi phép nhân modulo | Chỉ an toàn nếu tích trung gian vừa kiểu hoặc có phép nhân modulo phù hợp |
| Dùng unordered_set là tự xử lý mọi va chạm nội dung | Còn phụ thuộc khóa lưu là chuỗi thật hay chỉ số hash |

## 14. Câu hỏi tự kiểm tra

1. **Hai đoạn cùng độ dài có hash khác nhau có thể bằng nội dung không?** Không, nếu hash được tính đúng với cùng tham số và cách mã hóa. Nếu quan sát điều đó thì cần tìm lỗi cài đặt hoặc khác hợp đồng biểu diễn.
2. **Vì sao cần xét độ dài ngoài hash?** Nội dung bằng nhau đòi hỏi độ dài bằng nhau; một giá trị hash không tự mã hóa độ dài một cách không va chạm.
3. **Vì sao không gọi 1/M là cận phổ quát của polynomial hash?** Nó cần một mô hình phân bố phù hợp. Với cơ số ngẫu nhiên trên trường, một cận có thể chứng minh cho cặp cố định phụ thuộc bậc đa thức và miền chọn cơ số.
4. **Cận hợp có yêu cầu các phép so độc lập không?** Không. Nhưng xác suất cho mỗi sự kiện phải được thiết lập đúng theo mô hình đang dùng.
5. **Một triệu hash có chỉ một triệu cặp có thể va chạm không?** Không. Nếu quan tâm bất kỳ hai đối tượng nào, số cặp là K(K-1)/2.
6. **Bước xác nhận trong ví dụ tìm mẫu bảo đảm điều gì?** Chỉ ghi một vị trí khi nội dung thật bằng nhau; va chạm chỉ tăng số ứng viên phải xét.
7. **Vì sao toàn chữ a vẫn có thể chậm dù không có ứng viên giả?** Có nhiều lần khớp thật và mỗi lần được xác nhận bằng việc đọc lại m kí tự.
8. **Đổi hash có sửa mọi lỗi Wrong Answer không?** Không. Lỗi chỉ số, tràn số, gộp sai bucket và quyết định sai trong tìm kiếm vẫn cần sửa theo nguyên nhân.

Khi trình bày một lời giải dùng hashing, hãy nêu cụ thể dữ liệu được hash, bộ tham số, cách lấy đoạn, số phép kiểm tra, mức bảo đảm của phép so và chi phí xác nhận nếu có. Một phân tích đầy đủ phải nối được việc tính hash nhanh với tính đúng và thời gian của toàn bộ thuật toán.