# Thiết kế chiến lược khai thác thông tin sau mỗi phản hồi

## 1. Mục tiêu của một chiến lược tương tác

Trong bài tương tác, chương trình không được xem toàn bộ dữ liệu ngay từ đầu. Nó gửi một truy vấn hợp lệ, nhận phản hồi từ bộ tương tác, rồi chọn bước tiếp theo dựa trên những gì vừa biết. Vì vậy, một lời giải phải giải quyết đồng thời ba câu hỏi:

1. Sau các phản hồi đã nhận, điều gì vẫn có thể đúng?
2. Truy vấn tiếp theo sẽ phân biệt những khả năng đó như thế nào?
3. Với số lượt còn lại, có chắc chắn tìm được đáp án trong trường hợp xấu nhất không?

Bài học này tập trung vào việc biến từng phản hồi thành thông tin có thể dùng để chọn truy vấn tiếp theo. Việc tuân thủ định dạng, gửi dữ liệu ra khỏi bộ đệm và xử lý tín hiệu lỗi vẫn bắt buộc, nhưng không thay thế được một chiến lược đủ tốt về số truy vấn.

Sau bài học, bạn có thể mô hình hóa trạng thái chưa biết, thiết kế quy tắc cập nhật, chứng minh giới hạn truy vấn và phát hiện những bài toán không thể giải với loại thông tin đang được phép hỏi.

## 2. Đọc giao thức trước khi tối ưu truy vấn

Không phải câu hỏi nào có ích về mặt toán học cũng được bộ tương tác cho phép. Trước khi thiết kế chiến lược, hãy lập một bản hợp đồng ngắn:

| Thành phần | Cần xác định |
|---|---|
| Trạng thái ẩn | Số nguyên, hoán vị, đồ thị, mảng hay một đối tượng khác? |
| Mục tiêu | Tìm toàn bộ trạng thái, một vị trí, giá trị nhỏ nhất hay chỉ một tính chất? |
| Truy vấn hợp lệ | Được hỏi giá trị, so sánh, tổng đoạn, quan hệ giữa hai phần tử hay thuộc một tập? |
| Phản hồi | Những giá trị nào có thể xuất hiện và ý nghĩa chính xác của chúng? |
| Ngân sách | Tối đa bao nhiêu truy vấn, tính riêng từng ca hay cộng chung? |
| Chi phí khác | Thời gian tính truy vấn, bộ nhớ và kích thước nội dung mỗi truy vấn? |
| Cơ chế bộ chấm | Dữ liệu cố định hay có thể được chọn thích nghi nhưng vẫn nhất quán? |
| Kết thúc | Khi nào gửi đáp án cuối, khi nào phải dừng ngay? |

Ví dụ, truy vấn “phần tử ẩn có thuộc nửa tập ứng viên này không?” có thể chia đôi rất đẹp. Tuy nhiên, nếu đề chỉ cho hỏi tổng của một đoạn liên tiếp, bạn không thể dùng truy vấn tập con tùy ý.

Cũng cần phân biệt hai mục tiêu: biết đủ để trả lời và biết toàn bộ dữ liệu. Nếu đề chỉ yêu cầu tìm vị trí nhỏ nhất, việc khôi phục mọi giá trị có thể tốn nhiều lượt không cần thiết.

## 3. Tập ứng viên: mô hình hóa điều còn có thể đúng

Gọi trạng thái ẩn là \(s\), tập các trạng thái có thể có ban đầu là \(C_0\). Sau \(t\) truy vấn, giữ tập ứng viên \(C_t\): tất cả trạng thái vẫn phù hợp với toàn bộ phản hồi đã nhận.

Giả sử truy vấn \(q\) có phản hồi xác định bởi hàm \(R(s,q)\). Nếu phản hồi thực tế là \(r\), ta cập nhật:

\[
C_{t+1}=\{s\in C_t\mid R(s,q)=r\}.
\]

Đây là phép **lọc theo bằng chứng**, không phải đoán trạng thái “có vẻ hợp lý nhất”. Trong một bài không cho phép sai số, không được loại ứng viên chỉ vì nó ít có khả năng xuất hiện.

### Ba điều cần giữ sau mỗi phản hồi

- **Nhất quán:** mọi ứng viên còn lại đều khớp với lịch sử hỏi đáp.
- **Không làm mất nghiệm:** trạng thái thật vẫn nằm trong tập ứng viên, nếu bộ tương tác tuân thủ mô hình đã cho.
- **Đủ để ra quyết định:** cách biểu diễn trạng thái giúp chọn truy vấn tiếp theo và nhận biết lúc có thể kết thúc.

Nếu tính ra \(C_{t+1}=\varnothing\), không nên tiếp tục “đoán cho xong”. Hãy kiểm tra điều kiện cập nhật, quy ước chỉ số, cách đọc phản hồi và tín hiệu lỗi. Một phản hồi hợp lệ từ bộ tương tác đúng không thể làm mất mọi trạng thái hợp lệ.

### Không nhất thiết lưu tập ứng viên tường minh

Với một số nguyên trong đoạn liên tiếp, chỉ cần giữ hai biên \([L,R]\). Với bài quan hệ chẵn lẻ, có thể giữ các ràng buộc XOR. Với bài hoán vị, có thể giữ các vị trí đã xác định và những lựa chọn chưa bị loại.

Ý nghĩa của trạng thái quan trọng hơn cấu trúc lưu trữ. Hai biến \(L,R\) là một cách biểu diễn gọn của cả tập \(\{L,L+1,\ldots,R\}\).

## 4. Đánh giá một truy vấn bằng cách nó chia tập ứng viên

Một truy vấn \(q\) tạo ra các nhánh phản hồi:

\[
C_{q,r}=\{s\in C_t\mid R(s,q)=r\}.
\]

Với mô hình phản hồi xác định, các nhánh không rỗng phân hoạch \(C_t\): mỗi trạng thái thuộc đúng một nhánh. Khi nhận phản hồi, ta biết trạng thái thật nằm trong nhánh tương ứng.

### Trường hợp xấu nhất quan trọng hơn nhánh đẹp nhất

Nếu cần bảo đảm số lượt, một tiêu chí hữu ích là chọn truy vấn làm nhỏ nhánh lớn nhất:

\[
\min_{q\text{ hợp lệ}}\;\max_{r:\,C_{q,r}\ne\varnothing}|C_{q,r}|.
\]

Ví dụ, đang có 12 ứng viên và hai truy vấn hợp lệ:

| Truy vấn | Số ứng viên theo các nhánh | Nhánh xấu nhất |
|---|---|---:|
| A | 10, 1, 1 | 10 |
| B | 4, 4, 4 | 4 |

A rất hấp dẫn nếu tình cờ nhận một trong hai phản hồi hiếm. Nhưng B có bảo đảm tốt hơn sau đúng một lượt: bất kể phản hồi nào, số ứng viên còn lại không quá 4.

Đây mới là tiêu chí **tham lam cho bước hiện tại**. Nó không tự chứng minh toàn bộ lời giải tối ưu. Hai nhánh có cùng số ứng viên vẫn có thể khó khác nhau nếu những truy vấn hợp lệ tiếp theo bị hạn chế. Khi cần chứng minh chặt, hãy xét cấu trúc của các nhánh và số lượt để giải tiếp, không chỉ kích thước của chúng.

### Không chia theo độ lớn giá trị một cách máy móc

Giả sử số ẩn thuộc tập:

\[
C=\{3,5,9,17,33,65,129,257\},
\]

và chỉ được hỏi “\(x\le m\) hay không?”. Trung điểm số học của hai biên là 130. Hỏi ở 130 chia tập thành 7 ứng viên và 1 ứng viên. Hỏi ở 17 chia thành 4 và 4.

Khi ứng viên nằm thưa, hãy chọn ngưỡng theo **thứ hạng ứng viên**, không theo khoảng cách số học. Trung điểm của hai biên chỉ chia đều số lượng khi tập ứng viên là một đoạn số nguyên đầy đủ, hoặc khi bạn có một lý do riêng bảo đảm cân bằng.

### Một phản hồi hợp lệ chưa chắc có thông tin mới

Nếu mọi trạng thái còn lại đều cho cùng một phản hồi, truy vấn không phân biệt được gì. Ví dụ, hỏi “\(x\le257\)?” trên tập ở trên luôn nhận “có”. Tương tự, hỏi lại đúng một câu xác định đã biết đáp án không làm tập ứng viên nhỏ hơn.

Trong bài có nhiễu hoặc phản hồi ngẫu nhiên, hỏi lặp có thể có mục đích khác. Không được tự áp dụng giả định đó cho bộ tương tác xác định và không nhiễu.

## 5. Cây quyết định và giới hạn thông tin

Có thể xem một chiến lược như cây quyết định:

- Mỗi nút là lịch sử hỏi đáp, hoặc trạng thái kiến thức tương đương.
- Mỗi cạnh là một phản hồi hợp lệ.
- Mỗi lá là lúc chương trình đã đủ thông tin để đưa ra đáp án.
- Độ sâu lớn nhất là số truy vấn trong trường hợp xấu nhất.

Nếu mỗi truy vấn có tối đa \(b\ge2\) phản hồi, cây sâu không quá \(Q\) có tối đa \(b^Q\) lá. Muốn phân biệt chính xác \(M\) trạng thái cần:

\[
b^Q\ge M,\qquad Q\ge\lceil\log_b M\rceil.
\]

Ví dụ, tìm một số bất kỳ trong 100 khả năng bằng phản hồi có/không cần ít nhất 7 lượt trong trường hợp xấu nhất. Sáu lượt chỉ tạo được tối đa \(2^6=64\) kết quả phân biệt.

Đây là **cận dưới**, không phải công thức tạo lời giải. Dù đủ số lá về lý thuyết, loại truy vấn được phép có thể không tạo được những phép chia cần thiết.

Nếu chỉ cần trả lời \(f(s)\), các trạng thái có cùng đáp án không nhất thiết phải được phân biệt. Một lá hợp lệ có thể chứa nhiều trạng thái, miễn là tất cả cho cùng \(f(s)\). Vì vậy, đừng dùng số trạng thái ẩn để khẳng định phải khôi phục toàn bộ chúng khi mục tiêu thực tế nhỏ hơn.

### Ba loại phản hồi không tự động cho tốc độ chia ba

Trong truy vấn so sánh với \(m\), phản hồi có thể là nhỏ hơn, bằng hoặc lớn hơn. Nhánh “bằng” chỉ chứa một giá trị, còn hai nhánh kia có thể rất lớn. Không thể chỉ đếm ba nhãn rồi kết luận mỗi lượt giảm số ứng viên còn một phần ba.

Điều quyết định là kích thước và khả năng xử lý tiếp của các nhánh, không phải số ký hiệu trong giao thức.

### Nếu đề cho phân phối xác suất

Khi có phân phối đã biết và mục tiêu là tối ưu số lượt kỳ vọng, có thể đánh giá truy vấn bằng độ giảm entropy hoặc chi phí kỳ vọng. Khi đó, nhánh có nhiều ứng viên nhưng xác suất thấp có thể được đối xử khác.

Trong phần lớn bài có giới hạn truy vấn cứng, không có phân phối bảo đảm, hãy thiết kế theo trường hợp xấu nhất. “Chạy nhanh trên dữ liệu ngẫu nhiên” không chứng minh rằng luôn đáp ứng ngân sách.

## 6. Ví dụ đầy đủ: tìm số ẩn bằng câu hỏi ngưỡng

### Đề bài minh họa

Có số nguyên cố định \(x\) thỏa mãn \(1\le x\le N\), với \(1\le N\le10^{18}\). Chương trình biết \(N\) và ngân sách \(Q\).

Giao thức minh họa được quy định như sau:

- Dòng đầu vào ban đầu chứa `N Q`.
- Gửi `? m`, với \(1\le m\le N\), để hỏi “\(x\le m\)?”
- Bộ tương tác trả `1` nếu đúng, `0` nếu sai.
- `-1` là tín hiệu phải kết thúc ngay.
- Gửi `! x` khi đã xác định được số ẩn. Dòng đáp án cuối không tính là truy vấn và không có phản hồi cần đọc tiếp.

Ta cần chiến lược sử dụng không quá \(\lceil\log_2 N\rceil\) truy vấn. Đây là giao thức riêng của ví dụ, không phải cú pháp chung của mọi hệ thống chấm.

### Trạng thái và truy vấn

Ban đầu \([L,R]=[1,N]\). Nếu \(L<R\), chọn:

\[
m=L+\left\lfloor\frac{R-L}{2}\right\rfloor.
\]

- Nhận `1`: biết \(x\le m\), cập nhật \(R=m\).
- Nhận `0`: biết \(x>m\), cập nhật \(L=m+1\).
- Khi \(L=R\): gửi giá trị đó.

Cần cập nhật `m + 1` ở nhánh thứ hai, không phải `m`, vì chính \(m\) đã bị loại. Đây cũng là điều giúp đoạn giảm nghiêm ngặt ngay cả khi chỉ còn hai ứng viên.

### Theo dõi một lượt chạy

Với \(N=100\), số ẩn \(x=73\):

| Lượt | Đoạn trước khi hỏi | m | Phản hồi | Đoạn sau khi cập nhật |
|---:|---|---:|---:|---|
| 1 | [1, 100] | 50 | 0 | [51, 100] |
| 2 | [51, 100] | 75 | 1 | [51, 75] |
| 3 | [51, 75] | 63 | 0 | [64, 75] |
| 4 | [64, 75] | 69 | 0 | [70, 75] |
| 5 | [70, 75] | 72 | 0 | [73, 75] |
| 6 | [73, 75] | 74 | 1 | [73, 74] |
| 7 | [73, 74] | 73 | 1 | [73, 73] |

Mỗi phản hồi được dùng ngay để thay đổi câu hỏi sau. Không có nhu cầu hỏi thêm ở 74 sau khi đã kết luận \(x=73\).

### Chứng minh đúng

**Bất biến:** trước mỗi truy vấn, \(L\le x\le R\).

Ban đầu đúng vì miền giá trị của \(x\). Nếu phản hồi là `1`, giao của miền hiện tại với điều kiện \(x\le m\) là \([L,m]\). Nếu phản hồi là `0`, giao với \(x>m\) là \([m+1,R]\). Vì vậy, cập nhật luôn giữ lại số thật.

Khi kết thúc, \(L=R\), bất biến cho biết giá trị duy nhất có thể là \(x=L\).

### Chứng minh ngân sách

Gọi \(k=R-L+1\). Sau một truy vấn, số ứng viên còn lại không quá \(\lceil k/2\rceil\). Sau \(t\) lượt, số ứng viên không quá \(\lceil N/2^t\rceil\). Khi \(t=\lceil\log_2 N\rceil\), chỉ còn tối đa một ứng viên.

Với \(N=1\), không cần truy vấn. Với \(N\le10^{18}\), nhiều nhất 60 truy vấn là đủ. Lời giải chỉ được bảo đảm hoàn thành nếu \(Q\ge\lceil\log_2 N\rceil\). Nếu đề chỉ cho ít hơn mức cận dưới này mà vẫn yêu cầu phân biệt mọi \(x\), không có chiến lược luôn đúng trong mô hình trên.

### Cài đặt C++17

```cpp
#include <bits/stdc++.h>
using namespace std;

int ask(long long m, int& used, int Q) {
    if (used >= Q) exit(0); // Không vi phạm ngân sách.
    ++used;
    cout << "? " << m << '\n' << flush;

    int reply;
    if (!(cin >> reply)) exit(0); // EOF hoặc lỗi đọc.
    if (reply == -1) exit(0);
    if (reply != 0 && reply != 1) exit(0);
    return reply;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long N;
    int Q;
    if (!(cin >> N >> Q)) return 0;
    if (N < 1 || N > 1000000000000000000LL || Q < 0)
        return 0;

    // Tính ceil(log2(N)) bằng số nguyên, tránh sai số log thực.
    int need = 0;
    for (long long k = N; k > 1; k = k / 2 + k % 2)
        ++need;
    if (Q < need) return 0; // Thiếu điều kiện bảo đảm của lời giải.

    long long L = 1, R = N;
    int used = 0;
    while (L < R) {
        long long m = L + (R - L) / 2;
        int reply = ask(m, used, Q);
        if (reply == 1) R = m;
        else L = m + 1;
    }

    cout << "! " << L << '\n' << flush;
    return 0;
}
```

Ở đây, các biên dương không quá \(10^{18}\), nên phép tính trung điểm và `m + 1` đều nằm trong `long long`. Việc `cin.tie(nullptr)` bỏ cơ chế tự đẩy đầu ra trước khi đọc khiến `flush` tường minh đặc biệt quan trọng.

Mã dùng \(O(\log N)\) truy vấn, \(O(\log N)\) phép xử lý cục bộ và \(O(1)\) bộ nhớ. Nhánh kiểm tra thiếu ngân sách chỉ ngăn việc gửi truy vấn vượt hạn mức; nó không tạo ra lời giải cho một ngân sách bất khả thi. Khi làm bài thật, điều kiện ngân sách phải được chứng minh từ ràng buộc đề.

## 7. Không phải phản hồi nào cũng loại ứng viên ngay theo một đoạn

Trong những bài phức tạp, phản hồi có thể bổ sung một quan hệ thay vì xác định ngay một phần tử.

Xét mảng bit ẩn \(a_1,\ldots,a_n\). Bạn chỉ được hỏi:

\[
?\ i\ j\quad\longrightarrow\quad a_i\oplus a_j.
\]

Nếu hỏi các cặp \((1,2),(1,3),\ldots,(1,n)\), sau \(n-1\) lượt sẽ biết mọi bit so với \(a_1\). Nhưng vẫn có hai mảng phù hợp: chọn \(a_1=0\) hoặc \(a_1=1\).

Ví dụ, với \(n=4\), ba phản hồi lần lượt là \(1,0,1\). Hai mảng sau đều phù hợp:

```text
a1 = 0:  0 1 0 1
 a1 = 1: 1 0 1 0
```

Đổi đồng thời mọi bit không làm thay đổi XOR của bất kỳ cặp nào. Vì vậy, nếu chỉ có loại truy vấn này và không có thông tin phụ, **không thể** khôi phục duy nhất toàn bộ mảng, dù hỏi thêm tất cả các cặp.

Có hai cách bài toán có thể trở nên giải được:

- Đề cung cấp một bit mốc, hoặc cho phép một truy vấn đọc trực tiếp một bit.
- Mục tiêu chỉ yêu cầu một đại lượng không đổi khi đảo toàn bộ bit, chẳng hạn quan hệ XOR giữa các vị trí.

Bài học ở đây không phải “cần hỏi nhiều hơn”, mà là “cần loại thông tin khác”. Trước khi tối ưu số lượt, hãy tìm xem có hai trạng thái cho cùng mọi phản hồi nhưng cần hai đáp án khác nhau không. Nếu có, chiến lược hiện tại không thể giải mục tiêu đó.

## 8. Phản hồi phải quyết định cả cách phân bổ ngân sách

Một chiến lược thích nghi không chỉ thay đổi nội dung câu hỏi. Nó còn có thể thay đổi số lượt dành cho từng phần của bài toán.

Ví dụ, mảng nhị phân ẩn có truy vấn trả tổng đoạn. Khi hỏi đoạn dài \(k\):

- Tổng bằng 0: biết toàn bộ đoạn là 0, không cần chia tiếp.
- Tổng bằng \(k\): biết toàn bộ đoạn là 1, không cần chia tiếp.
- Tổng nằm giữa 0 và \(k\): đoạn vẫn chứa cả hai loại bit, có thể cần truy vấn chi tiết hơn.

Nếu đã biết tổng cả đoạn và hỏi tổng nửa trái, tổng nửa phải được suy ra bằng phép trừ. Hỏi cả hai nửa là thừa trong mô hình tổng chính xác này.

Tuy nhiên, khả năng dừng sớm trên đoạn đồng nhất không đủ chứng minh truy vấn ít trong trường hợp xấu nhất. Một mảng xen kẽ có thể khiến nhiều đoạn cần tách. Khi đề có giới hạn cứng, phải phân tích toàn bộ cây chia đoạn hoặc dùng một thế năng phù hợp để đếm tổng truy vấn.

Quy trình hữu ích sau mỗi phản hồi:

1. Cập nhật các điều đã biết và suy ra hệ quả miễn phí.
2. Đánh dấu phần nào đã đủ thông tin để không hỏi nữa.
3. Tính lại phần việc còn lại và ngân sách dự phòng.
4. Chọn truy vấn xử lý nút thắt hiện tại, không lặp theo một danh sách cố định nếu dữ kiện đã thay đổi.

## 9. Bộ tương tác cố định và bộ tương tác thích nghi

Với dữ liệu cố định, có một trạng thái thật được chọn từ trước; các phản hồi chỉ lần lượt tiết lộ thông tin về trạng thái đó.

Một số đề cho phép bộ tương tác thích nghi: nó có thể chọn phản hồi để làm khó chương trình, miễn là toàn bộ lịch sử vẫn phù hợp với ít nhất một trạng thái hợp lệ. Khi ấy, không nên hình dung rằng “số thật chắc đã được chọn và có lẽ nằm ở giữa”. Hãy thiết kế để thắng với mọi nhánh còn hợp lệ.

Mô hình tập ứng viên vẫn dùng được: bộ tương tác chọn một nhánh không rỗng, chương trình phải tiếp tục giải nhánh ấy trong ngân sách còn lại. Chiến lược chia đôi số ẩn vẫn đúng, vì mọi phản hồi hợp lệ đều giữ được một đoạn không rỗng và giảm số ứng viên theo bảo đảm đã chứng minh.

Không tự giả định bộ chấm thích nghi hoặc không thích nghi. Đọc đúng mô tả của đề. Nếu phản hồi có nhiễu, sai lệch hoặc phụ thuộc thời gian theo quy tắc riêng, cần mô hình lại quan hệ giữa trạng thái, truy vấn và phản hồi trước khi dùng cách lọc xác định ở trên.

## 10. Tự kiểm thử chiến lược trước khi nộp

### Tách chiến lược khỏi kênh hỏi đáp

Nên cô lập thao tác gửi truy vấn trong hàm `ask`. Khi kiểm thử cục bộ, thay hàm này bằng bộ mô phỏng có cùng hợp đồng:

```text
ask(q):
    kiểm tra q hợp lệ
    tăng bộ đếm truy vấn, kiểm tra không vượt Q
    tính phản hồi từ trạng thái ẩn đang mô phỏng
    trả phản hồi
```

Phần chọn truy vấn và cập nhật trạng thái không nên đổi giữa bản mô phỏng và bản tương tác. Nhờ đó, một lỗi được phát hiện cục bộ phản ánh đúng chiến lược dự định nộp.

### Với miền nhỏ, vét cạn mọi trạng thái

Đối với ví dụ tìm số, có thể thử mọi \(N\) từ 1 đến một ngưỡng nhỏ, rồi thử mọi \(x\in[1,N]\). Với mỗi lượt chạy, xác nhận:

- Mọi truy vấn nằm trong miền hợp lệ.
- Sau cập nhật vẫn có \(L\le x\le R\).
- Kích thước đoạn giảm khi \(L<R\).
- Đáp án cuối đúng bằng \(x\).
- Tổng số truy vấn không vượt \(\lceil\log_2 N\rceil\).

Nên có các ca \(N=1\), \(N=2\), \(N=2^k-1\), \(N=2^k\), \(N=2^k+1\), cùng số ẩn ở hai biên. Đây là nơi thường lộ lỗi cập nhật và đếm số lượt.

### Kiểm thử các nhánh phản hồi, không chỉ dữ liệu ngẫu nhiên

Với miền ứng viên nhỏ, có thể duyệt cây quyết định: tại mỗi truy vấn, thử mọi phản hồi có nhánh không rỗng. Mỗi nhánh phải hoặc đã xác định được đáp án, hoặc còn đủ lượt cho lời giải tiếp theo.

Một bộ mô phỏng luôn chọn nhánh đông ứng viên nhất rất hữu ích để tìm lỗi. Nhưng nó không phải kiểm chứng đầy đủ cho chiến lược tổng quát: một nhánh ít ứng viên hơn có thể khó xử lý hơn do hạn chế truy vấn. Vét cạn các nhánh hợp lệ mới kiểm tra được tất cả tình huống trong mô hình nhỏ đó.

### Ghi lại điều đủ để tái hiện lỗi

Khi sai, lưu lịch sử dạng:

```text
số lượt đã dùng
trạng thái kiến thức trước truy vấn
truy vấn đã gửi
phản hồi nhận được
trạng thái sau cập nhật
```

Trong lời giải tương tác thật, thông tin gỡ lỗi chỉ được ghi ra luồng phù hợp theo quy định của đề, thường là `stderr`, không chen vào `stdout` dành cho giao thức. Nhật ký giúp phân biệt ba lỗi rất khác nhau: ý tưởng không đủ ngân sách, cập nhật trạng thái sai, hoặc giao tiếp sai định dạng.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao thất bại | Cách sửa |
|---|---|---|
| Chỉ nghĩ đến phản hồi mình mong muốn | Nhánh khác có thể giữ gần như toàn bộ ứng viên | Liệt kê mọi phản hồi hợp lệ và bảo đảm cho nhánh xấu nhất |
| Dùng số nhãn phản hồi làm hệ số giảm | Các nhánh có thể rất lệch | Đếm ứng viên hoặc đo độ khó thực sự của từng nhánh |
| Luôn chọn trung điểm giá trị | Không cân bằng khi tập ứng viên thưa | Chọn theo thứ hạng hoặc cấu trúc tập ứng viên |
| Hỏi thông tin đã suy ra được | Tiêu tốn ngân sách mà không giảm bất định | Lan truyền hệ quả của phản hồi trước khi hỏi tiếp |
| Loại trạng thái “ít khả năng” | Có thể loại mất nghiệm thật | Chỉ loại bằng ràng buộc chắc chắn của đề |
| Khôi phục nhiều hơn đầu ra yêu cầu | Làm tăng số lượt không cần thiết | Dừng khi mọi ứng viên còn lại cùng cho một đáp án |
| Không kiểm tra tính phân biệt được | Có thể không tồn tại lời giải với loại truy vấn ấy | Tìm cặp trạng thái không thể phân biệt và thông tin mốc còn thiếu |
| Đánh giá bằng số lượt trung bình | Có thể vượt giới hạn trên một ca đối kháng | Chứng minh cận trên cho mọi nhánh hợp lệ |
| Đọc tiếp sau tín hiệu dừng | Có thể treo hoặc vi phạm giao thức | Kết thúc ngay theo hợp đồng của đề |

## 12. Bài tập tự kiểm tra

### Câu hỏi

1. Có 1.000 khả năng cho một số ẩn. Mỗi truy vấn chỉ trả có/không. Chín lượt có đủ để luôn xác định chính xác không?
2. Tập ứng viên là \(\{1,2,3,100,101,102\}\). Với truy vấn “\(x\le m\)?”, hãy chọn ngưỡng chia cân bằng và giải thích vì sao ngưỡng 51 kém hơn về mặt nào, nếu có.
3. Biết tổng một đoạn nhị phân dài 8 bằng 3. Hỏi nửa trái dài 4 nhận tổng 0. Bạn biết gì về từng nửa và nên tránh câu hỏi thừa nào?
4. Chỉ được hỏi XOR từng cặp của một mảng bit. Vì sao không thể biết chắc bit đầu tiên nếu không có thông tin phụ?
5. Sau một truy vấn, còn ba trạng thái nhưng cả ba đều cho cùng đáp án mà đề yêu cầu. Có cần hỏi để chọn đúng một trạng thái không?

### Tự đối chiếu

1. Không. Chín lượt có nhiều nhất \(2^9=512\) lá; cần ít nhất 10 lượt. Cận dưới này chưa bảo đảm một loại truy vấn cụ thể đạt được 10 lượt.
2. Chọn \(m=3\) cho hai nhánh 3 và 3. Ngưỡng 51 cũng tạo đúng hai nhánh ấy, nên không kém về số lượng ứng viên. Điều quan trọng là phép chia tạo ra, không phải ngưỡng có trùng một ứng viên hay không.
3. Nửa trái toàn 0; nửa phải có tổng 3. Không cần hỏi tổng nửa phải vì đã suy ra được. Chưa biết chính xác ba vị trí 1 trong nửa phải, nên có thể cần truy vấn phân biệt chúng nếu mục tiêu là khôi phục mảng.
4. Một mảng và mảng đảo mọi bit có cùng XOR cho mọi cặp. Mọi lịch sử hỏi đáp đều tương thích với hai giá trị khác nhau của bit đầu.
5. Không, nếu mục tiêu và giao thức không yêu cầu thêm. Có thể gửi đáp án chung của cả ba trạng thái.

## 13. Checklist trước khi cài lời giải

- Tôi đã viết rõ trạng thái ẩn, mục tiêu và truy vấn hợp lệ chưa?
- Sau mỗi phản hồi, tôi giữ bất biến gì và loại ứng viên bằng lập luận nào?
- Có suy luận miễn phí nào phải thực hiện trước truy vấn tiếp theo không?
- Mọi nhánh hợp lệ có tiến triển và còn đủ ngân sách không?
- Tôi đang tối ưu trường hợp xấu nhất hay kỳ vọng, và đề yêu cầu loại nào?
- Có hai trạng thái không phân biệt được nhưng cần đáp án khác nhau không?
- Điều kiện dừng là xác định trạng thái hay chỉ xác định đầu ra?
- Bộ mô phỏng đã kiểm tra ca biên, số lượt và tín hiệu dừng chưa?

Một phản hồi chỉ có giá trị khi nó thay đổi cách ta hiểu phần chưa biết hoặc giúp xác nhận rằng đã đủ thông tin để kết thúc. Chiến lược tốt là chuỗi suy luận có bảo đảm: hỏi đúng điều còn thiếu, cập nhật chính xác, và dành đủ ngân sách cho mọi tình huống hợp lệ.

