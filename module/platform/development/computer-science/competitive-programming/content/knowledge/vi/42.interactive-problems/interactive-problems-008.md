# Phân tích đối thủ thích nghi và giả định về dữ liệu ẩn

## Mục tiêu

Trong bài tương tác, chương trình không chỉ tính đáp án từ một tệp đầu vào đã biết. Nó đặt truy vấn, nhận phản hồi rồi quyết định bước tiếp theo. Muốn chọn thuật toán đúng trong giới hạn số truy vấn, thời gian và bộ nhớ, trước hết phải biết **bên chấm được quyền chọn phản hồi như thế nào**.

Sau bài này, bạn có thể:

- Phân biệt dữ liệu ẩn cố định, đối thủ thích nghi nhưng nhất quán và dữ liệu thật sự thay đổi theo lượt.
- Dùng tập ứng viên để kiểm tra phản hồi hợp lệ, chứng minh chiến lược và xác định lúc được phép kết luận.
- Phân tích cận dưới số truy vấn bằng một đối thủ giữ lại nhiều khả năng nhất.
- Nhận ra khi nào một lập luận xác suất chỉ đúng với dữ liệu được chọn trước.
- Thiết kế bộ chấm giả để tìm lỗi giả định, không chỉ lỗi giao thức.

## 1. Đọc hợp đồng tương tác trước khi nghĩ thuật toán

Giả sử đề nói có một số bí mật, một hoán vị hoặc một đồ thị mà bạn phải tìm hiểu qua truy vấn. Cụm từ “ẩn” tự nó chưa xác định mô hình. Những hợp đồng dưới đây khác nhau đáng kể.

| Mô hình | Bên chấm được làm gì? | Nghĩa vụ của lời giải |
|---|---|---|
| Dữ liệu cố định | Chọn một đối tượng hợp lệ trước quá trình tương tác; mọi phản hồi được tính từ đối tượng đó | Đúng với mọi đối tượng được phép, hoặc đạt xác suất thành công được yêu cầu |
| Thích nghi nhưng nhất quán | Chọn phản hồi dựa trên các truy vấn đã thấy, miễn toàn bộ lịch sử vẫn khớp ít nhất một đối tượng hợp lệ | Không suy ra thông tin mạnh hơn những gì mọi đối tượng còn lại đều xác nhận |
| Trạng thái thay đổi theo luật | Đối tượng có thể thay đổi giữa các lượt theo một quy tắc được đề nêu rõ | Theo dõi các trạng thái và chuyển trạng thái hợp lệ, không dùng bất biến của dữ liệu bất biến |

“Không thích nghi” không có nghĩa dữ liệu được chọn ngẫu nhiên hay dễ. Một bộ dữ liệu cố định vẫn có thể là trường hợp xấu nhất của thuật toán. Ngược lại, “thích nghi” không mặc nhiên cho phép bên chấm nói dối tùy ý.

Trước khi giải, hãy xác định:

1. Đối tượng ẩn thỏa những ràng buộc nào? Có đúng một đáp án hay có nhiều đáp án được chấp nhận?
2. Trả lời lại cùng một truy vấn có bắt buộc giống lần trước không?
3. Mỗi phản hồi mô tả một dữ liệu bất biến hay trạng thái tại thời điểm hiện tại?
4. Đối thủ quan sát được những gì: truy vấn, lịch sử phản hồi, hay cả thông tin khác được đề cho phép?
5. Ngân sách truy vấn tính riêng từng ca hay cộng dồn? Có giới hạn xác suất thất bại không?
6. Kết quả cuối được kiểm tra theo tiêu chí nào?

Nếu đề cho phép trạng thái thay đổi, phải viết đúng luật chuyển trạng thái vào mô hình. Không tự bổ sung giả định “giá trị chắc không đổi” chỉ vì ví dụ mẫu chưa thể hiện sự thay đổi.

## 2. Tập ứng viên: mô tả chính xác điều bạn thực sự biết

Xét trước mô hình một đối tượng bất biến, có thể được chọn cố định hoặc bởi đối thủ thích nghi nhất quán.

Gọi:

- \(H\): tập mọi đối tượng ẩn thỏa ràng buộc ban đầu.
- \(q_i\): truy vấn thứ \(i\).
- \(r_i\): phản hồi nhận được.
- \(F(h,q)\): phản hồi mà đối tượng \(h\) tạo ra cho truy vấn \(q\), trong bài có phản hồi xác định.
- \(C_i\): tập đối tượng vẫn có thể là dữ liệu thật sau \(i\) lượt.

Khởi đầu \(C_0=H\). Sau mỗi lượt:

\[
C_i=\{h\in C_{i-1}:F(h,q_i)=r_i\}.
\]

Một đối thủ thích nghi nhất quán chỉ được chọn phản hồi làm cho \(C_i\ne\varnothing\). Nó không cần công khai một đối tượng cụ thể còn lại, nhưng không được xóa sạch mọi khả năng.

Nếu phản hồi không phải hàm xác định, thay điều kiện \(F(h,q_i)=r_i\) bằng quan hệ “\(r_i\) được phép với \(h,q_i\)” đúng như đề bài. Nếu dữ liệu thay đổi, đối tượng cần theo dõi có thể là cả lịch sử trạng thái hợp lệ, thay vì một \(h\) bất biến.

### Ví dụ về tính nhất quán

Có số nguyên ẩn \(x\in[1,10]\). Truy vấn \(m\) hỏi “\(x\le m\) có đúng không?”.

- Sau câu trả lời “đúng” tại \(m=5\), ta có \(C_1=\{1,2,3,4,5\}\).
- Hỏi tiếp tại \(m=8\): câu “sai” sẽ yêu cầu \(x>8\), khiến tập ứng viên rỗng.
- Vì vậy, câu “sai” ở lượt hai là bất hợp lệ trong mô hình nhất quán, dù riêng câu đó có thể đúng với một số trong miền ban đầu.

Tính hợp lệ phải xét **toàn bộ lịch sử**, không chỉ truy vấn hiện tại.

### Không nhất thiết phải lưu mọi ứng viên

Tập \(C_i\) là công cụ chứng minh; cài đặt có thể dùng biểu diễn gọn:

- Một đoạn \([L,R]\) cho tìm kiếm ngưỡng.
- Một tập vị trí chưa bị loại cho truy vấn bằng/khác.
- Các cạnh còn khả dĩ, các ràng buộc thứ tự hoặc một hệ phương trình.

Biểu diễn phải bảo toàn những điều lời giải sẽ sử dụng. Nếu chỉ lưu một đáp án “đang có vẻ hợp lý” nhưng bỏ qua các đáp án khác vẫn hợp lệ, chương trình có thể kết luận quá sớm.

## 3. Khi nào được phép kết luận?

Giả sử đáp án cần xuất là một hàm \(g(h)\) của đối tượng ẩn. Trong mô hình đối thủ còn quyền chọn bất kỳ \(h\in C_i\), muốn bảo đảm đúng khi xuất \(a\), cần chứng minh:

\[
\forall h\in C_i,\quad g(h)=a.
\]

Chứng minh “tồn tại một dữ liệu khớp lịch sử và cho đáp án \(a\)” là chưa đủ. Đối thủ có thể giữ lại một dữ liệu khác, vẫn khớp lịch sử nhưng có đáp án khác.

Không phải lúc nào cũng cần \(|C_i|=1\):

- Nếu phải tìm chính xác số ẩn thì các số ứng viên khác nhau cho các đáp án khác nhau, nên cần xác định duy nhất.
- Nếu chỉ phải xác định chẵn/lẻ, tập \(\{2,4,8\}\) đã đủ để trả lời “chẵn”, dù chưa biết số cụ thể.
- Nếu mỗi dữ liệu \(h\) có một tập đáp án chấp nhận được \(A(h)\), cần tìm \(a\in\bigcap_{h\in C_i}A(h)\), trừ khi đề quy định cơ chế chấp nhận khác.

### Một liên hệ quan trọng với dữ liệu cố định

Với một thuật toán **tất định**, một lịch sử hữu hạn do đối thủ nhất quán tạo ra luôn tương thích với ít nhất một dữ liệu cố định \(h\) ở cuối lịch sử. Chạy thuật toán với \(h\) đó sẽ tạo lại cùng đường đi: truy vấn tiếp theo chỉ phụ thuộc các phản hồi trước đó.

Do đó, nếu đã chứng minh một thuật toán tất định đúng và không vượt ngân sách với **mọi** dữ liệu cố định hợp lệ trong cùng hợp đồng truy vấn, các đường đi thích nghi nhất quán cũng đã được bao phủ. Đối thủ thích nghi thường là cách rất tiện để tìm trường hợp xấu và chứng minh cận dưới; nó không tự động phá được mọi lời giải cho dữ liệu cố định.

Tuy nhiên, không được đổi thứ tự các lượng từ khi dùng ngẫu nhiên:

- “Với mỗi dữ liệu cố định, xác suất thất bại nhỏ” cho phép tập hạt giống thất bại khác nhau tùy dữ liệu.
- Đối thủ thích nghi có thể chọn phản hồi sau khi thấy truy vấn do các lựa chọn ngẫu nhiên trước đó tạo ra.

Phần 6 sẽ cho một ví dụ mà khác biệt này quyết định toàn bộ lời giải.

## 4. Ví dụ hoàn chỉnh: tìm số ẩn bằng truy vấn ngưỡng

### 4.1. Hợp đồng minh họa

Đây là giao thức tự định nghĩa để phân tích, không phải cú pháp dùng chung cho mọi hệ thống chấm:

- Đầu vào ban đầu là \(N\), với \(1\le N\le10^9\).
- Có số nguyên ẩn \(x\in[1,N]\).
- In `? m`, trong đó \(1\le m\le N\). Nhận `1` nếu \(x\le m\), nhận `0` nếu \(x>m\).
- Bên chấm có thể thích nghi, nhưng mọi phản hồi phải nhất quán với ít nhất một \(x\) xuyên suốt lịch sử.
- Có tối đa 30 truy vấn. In `! x` để kết thúc; dòng kết luận không tính vào số truy vấn.
- Phản hồi `-1` báo lỗi và yêu cầu chương trình dừng.

Mục tiêu là chắc chắn tìm được số ẩn, không chỉ đoán đúng với xác suất cao.

### 4.2. Bất biến và chiến lược

Duy trì đoạn ứng viên \([L,R]\), ban đầu là \([1,N]\). Khi \(L<R\), hỏi:

\[
m=L+\left\lfloor\frac{R-L}{2}\right\rfloor.
\]

- Nếu nhận `1`, gán \(R=m\).
- Nếu nhận `0`, gán \(L=m+1\).

**Bất biến:** sau mỗi phản hồi hợp lệ, đoạn \([L,R]\) chứa chính xác mọi số còn phù hợp với lịch sử, và đoạn không rỗng.

Ở thời điểm hỏi, \(L\le m<R\), nên cả hai nhánh đều có thể xảy ra và đều làm đoạn ngắn hơn. Khi \(L=R\), chỉ còn một số phù hợp; xuất \(L\).

Bảng sau là một đường đi xấu với \(N=10\). Đối thủ luôn giữ nhánh lớn hơn; nếu hai nhánh bằng nhau thì giữ nhánh `0`.

| Lượt | Đoạn trước hỏi | \(m\) | Phản hồi | Đoạn còn lại |
|---|---|---:|---:|---|
| 1 | \([1,10]\) | 5 | 0 | \([6,10]\) |
| 2 | \([6,10]\) | 8 | 1 | \([6,8]\) |
| 3 | \([6,8]\) | 7 | 1 | \([6,7]\) |
| 4 | \([6,7]\) | 6 | 0 | \([7,7]\) |

Không cần giả định đối thủ đã chọn số 7 trước lượt đầu. Dù chọn phản hồi theo lịch sử, nó đã tự ràng buộc đến mức cuối cùng chỉ còn số 7.

### 4.3. Chứng minh số truy vấn

Nếu đoạn đang có \(s\) số, nhánh lớn hơn sau truy vấn giữa có không quá \(\lceil s/2\rceil\) số. Sau \(k\) lượt:

\[
|C_k|\le\left\lceil\frac{N}{2^k}\right\rceil.
\]

Vì vậy, tối đa \(\lceil\log_2N\rceil\) truy vấn là đủ. Với \(N\le10^9\), giới hạn này không quá 30. Khi \(N=1\), không cần hỏi lượt nào.

Có thể lập luận ngược bằng đối thủ: mỗi truy vấn chia tập hiện tại thành hai phần. Ít nhất một phần có kích thước không nhỏ hơn \(\lceil|C|/2\rceil\). Đối thủ luôn giữ phần đó. Nếu \(2^k<N\), sau \(k\) lượt vẫn có thể còn nhiều hơn một số, nên chưa thể bảo đảm trả lời chính xác.

Đây là cận dưới trường hợp xấu. Nó cho thấy tìm kiếm nhị phân đạt số truy vấn tối ưu trong mô hình này, không chỉ là một cách “có vẻ nhanh”.

### 4.4. Cài đặt C++17 cho đúng giao thức minh họa

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long N;
    if (!(cin >> N)) return 0;
    if (N < 1 || N > 1000000000LL) return 0;

    long long L = 1, R = N;
    int used = 0;
    const int LIMIT = 30;

    while (L < R) {
        if (used == LIMIT) return 0; // Khong phat truy van vuot han muc.
        long long m = L + (R - L) / 2;

        cout << "? " << m << endl; // endl xuong dong va flush.
        ++used;

        int reply;
        if (!(cin >> reply)) return 0;
        if (reply == -1) return 0;
        if (reply == 1) {
            R = m;
        } else if (reply == 0) {
            L = m + 1;
        } else {
            return 0; // Phan hoi ngoai giao thuc.
        }
    }

    cout << "! " << L << endl;
    return 0;
}
```

Phần tính toán tốn \(O(\log N)\) thời gian và \(O(1)\) bộ nhớ, không tính thời gian chờ giao tiếp. Đối thủ có thể đổi nhánh, nhưng không thể làm hỏng chứng minh vì chương trình chỉ sử dụng bất biến về đoạn ứng viên.

Khi chuyển sang đề thật, phải sửa cú pháp, cách đọc dữ liệu, tín hiệu lỗi và cách kết thúc theo đề. Không in log phân tích lên `stdout`; dùng `stderr` nếu môi trường cho phép.

## 5. Chọn truy vấn tốt và chứng minh không thể hỏi ít hơn

### 5.1. Tư duy minimax một bước

Với một truy vấn \(q\), mỗi phản hồi hợp lệ \(r\) tạo một nhánh:

\[
C(q,r)=\{h\in C:F(h,q)=r\}.
\]

Một đối thủ thích nghi có thể chọn nhánh bất lợi nhất. Khi mọi ứng viên cần được phân biệt riêng, thước đo đơn giản là kích thước nhánh lớn nhất:

\[
\max_{r:C(q,r)\ne\varnothing}|C(q,r)|.
\]

Truy vấn chia cân bằng thường giảm tốt thước đo này. Nhưng **tham lam giảm số ứng viên không phải định lý tối ưu cho mọi bài**. Chi phí các truy vấn có thể khác nhau; cấu trúc tập còn lại có thể quan trọng hơn kích thước; hoặc nhiều ứng viên đã có cùng đáp án cuối.

Trong ví dụ tìm ngưỡng, mọi tập ứng viên đều là một đoạn và mọi đoạn cùng độ dài có cấu trúc tương đương, nên phép chia giữa có chứng minh đầy đủ. Với đồ thị hay hoán vị, cần chứng minh riêng chứ không chỉ đếm phần tử.

### 5.2. Đổi kiểu truy vấn có thể đổi hẳn độ khó

Vẫn có \(x\in[1,N]\), nhưng giờ mỗi truy vấn chỉ hỏi “\(x=m\) phải không?”. Một câu “không” loại đúng một ứng viên. Đối thủ có thể trả lời “không” ở mọi số được hỏi khác nhau cho đến khi chỉ còn một số chưa hỏi.

Vì thế, cần đến \(N-1\) truy vấn trong trường hợp xấu để suy ra số cuối cùng; không cần hỏi xác nhận số còn lại nếu hợp đồng bảo đảm có đúng một \(x\). Cùng \(N\) khả năng và cùng hai loại phản hồi, nhưng không có chiến lược \(O(\log N)\) vì không thể chia tập ứng viên gần cân bằng.

Đừng suy luận “mỗi câu trả lời là một bit, nên chắc chắn tìm được bằng \(\log_2N\) lượt”. Đếm thông tin chỉ cung cấp cận dưới, không tự xây được những truy vấn đạt cận đó.

### 5.3. Cây quyết định

Với thuật toán tất định và tối đa \(q\) lượt:

- Mỗi nút là một lịch sử tương tác.
- Mỗi cạnh là một phản hồi hợp lệ.
- Mỗi lá là một kết luận.

Nếu mỗi truy vấn có nhiều nhất \(b\) phản hồi và phải phân biệt \(M\) đáp án khác nhau, cây sâu không quá \(q\) có nhiều nhất \(b^q\) lá, nên điều kiện cần là:

\[
b^q\ge M.
\]

Phải đếm các đáp án thực sự cần phân biệt, không nhất thiết đếm mọi đối tượng ẩn. Các ràng buộc cấu trúc có thể khiến cần nhiều lượt hơn cận này, như truy vấn bằng/khác ở trên. Nếu phản hồi có miền rất lớn hoặc ngân sách tính theo tổng chi phí khác nhau, cần mô hình hóa lại thay vì áp dụng máy móc công thức.

## 6. Ngẫu nhiên có giúp trước đối thủ thích nghi không?

Ngẫu nhiên không vô dụng, nhưng bảo đảm của nó phụ thuộc vào đối thủ. Câu “đối thủ không biết hạt giống” thường chưa đủ: đối thủ vẫn nhìn thấy những truy vấn đã được tạo từ hạt giống đó.

### 6.1. Một ví dụ phân biệt rõ hai mô hình

Có 100 vị trí, đúng 10 vị trí xấu và 90 vị trí tốt. Truy vấn một vị trí trả về “tốt” hoặc “xấu”. Cùng một vị trí phải luôn giữ nguyên loại. Nhiệm vụ là **tìm được một vị trí đã được phản hồi là tốt** trong tối đa 3 truy vấn.

Chiến lược: chọn ngẫu nhiên đều 3 vị trí khác nhau, dừng ngay khi gặp vị trí tốt.

**Nếu tập 10 vị trí xấu được cố định trước, độc lập với lựa chọn ngẫu nhiên của chương trình**, xác suất cả ba truy vấn đều xấu là:

\[
\frac{10}{100}\cdot\frac{9}{99}\cdot\frac{8}{98}
=\frac{720}{970200}\approx0{,}0007421.
\]

Đó là khoảng \(0{,}0742\%\) thất bại, tức khoảng \(99{,}9258\%\) thành công. Việc lấy mẫu không hoàn lại khiến công thức chính xác khác với \((10/100)^3\).

**Nếu đối thủ được thích nghi nhất quán**, nó có thể trả lời “xấu” cho cả 3 vị trí khác nhau được hỏi. Sau đó vẫn còn một tập hợp lệ gồm đúng 10 vị trí xấu: ba vị trí đã hỏi và bảy vị trí bất kỳ chưa hỏi. Tất cả phản hồi đều nhất quán.

Chiến lược này thất bại chắc chắn trước đối thủ đó. Đối thủ không cần biết trước truy vấn tiếp theo, chỉ cần phản ứng sau mỗi truy vấn hiện tại. Giữ kín hạt giống không sửa được vấn đề.

Đây cũng không phải lời khẳng định bài toán hoàn toàn vô nghiệm: với tối đa 10 vị trí xấu, hỏi 11 vị trí khác nhau luôn tìm được một vị trí tốt. Vấn đề là ngân sách 3 lượt không cho phép bảo đảm ấy trong mô hình thích nghi.

### 6.2. Cách viết một lập luận xác suất an toàn

Trước khi dùng random, ghi rõ:

1. Đối tượng hoặc tập “xấu” đã cố định trước các lựa chọn ngẫu nhiên chưa?
2. Mỗi phép chọn có thật sự đều không? Các lượt có độc lập hay lấy mẫu không hoàn lại?
3. Xác suất được tính trên nguồn ngẫu nhiên nào?
4. Sau lịch sử đã quan sát, có còn cận xác suất điều kiện cần dùng không?
5. Mức thất bại cuối cùng đã tính cho toàn bộ số ca và số bước chưa?

Nếu đề cho phép đối thủ thích nghi, phải chứng minh cận xác suất vẫn đúng sau khi điều kiện hóa theo lịch sử, hoặc dùng một lập luận khác phù hợp với mô hình đó. Không thay một chứng minh thiếu bằng câu “nhiều lần chạy đều qua”.

Trong kiểm thử, lưu hạt giống để tái hiện lỗi. Đây là công cụ gỡ lỗi, không phải bằng chứng đối thủ không thể khai thác lựa chọn ngẫu nhiên.

## 7. Xây bộ chấm giả theo đúng quyền của đối thủ

Một bộ chấm giả chỉ chứa một vài dữ liệu cố định thường bỏ sót lỗi giả định. Nên có cả hai dạng kiểm thử:

- **Chấm cố định:** chọn đối tượng từ đầu, trả lời từ đúng đối tượng đó.
- **Chấm thích nghi:** giữ trạng thái tập ứng viên và chọn phản hồi hợp lệ nhằm gây khó.

Với bài tìm ngưỡng, đối thủ tham lam giữ nhánh lớn hơn có thể viết như sau. `low, high` là trạng thái riêng của bộ chấm, không lấy trực tiếp từ biến của lời giải.

```text
Khoi tao:
    low = 1, high = N
    used = 0

Khi nhan truy van ? m:
    Neu m ngoai [1, N] hoac used da bang LIMIT: bao loi
    used = used + 1

    count1 = max(0, min(high, m) - low + 1)
    count0 = (high - low + 1) - count1

    Neu count1 > count0:
        high = min(high, m)
        tra 1
    Nguoc lai:
        low = max(low, m + 1)
        tra 0

Khi nhan ket luan ! a:
    Chap nhan khi low = high va a = low
```

Công thức `count1` ở trên dùng miền truy vấn \(1\le m\le N\); nếu \(m<low\), giá trị được chặn về 0. Nhánh được chọn luôn có ít nhất một ứng viên vì đoạn hiện tại không rỗng. Quy tắc hòa chọn `0` giúp tái hiện cùng một đường chạy.

Tiêu chí kết luận của bộ chấm giả này phản ánh yêu cầu bảo đảm đúng trước mọi số còn lại. Nếu kết luận khi đoạn còn nhiều số, nó có thể chọn một số khác với số bạn đoán, vẫn không mâu thuẫn lịch sử.

### 7.1. Không nhầm một đối thủ tham lam với chứng minh tổng quát

Bộ chấm giữ nhánh lớn nhất rất phù hợp với ví dụ ngưỡng. Trong bài khác, nhánh ít ứng viên hơn có thể khó hơn do cấu trúc. Vì vậy:

- Dùng đối thủ tham lam để tìm lỗi nhanh.
- Với miền nhỏ, thử mọi dữ liệu cố định hoặc duyệt mọi nhánh phản hồi còn hợp lệ.
- Với thuật toán ngẫu nhiên, thử nhiều hạt giống, đồng thời giữ lại lịch sử truy vấn khi thất bại.
- Kiểm tra từng phản hồi của bộ chấm giả có giữ tập ứng viên không rỗng không.

Khi duyệt nhánh, cần khôi phục đầy đủ trạng thái lời giải lẫn bộ chấm cho mỗi nhánh. Chỉ thay phản hồi trong cùng một lần chạy mà giữ các biến cũ sẽ tạo một phép thử sai.

### 7.2. Những ca kiểm thử có giá trị

Đối với ví dụ ngưỡng:

- \(N=1\): phải kết luận ngay, không phát truy vấn.
- \(N\) là lũy thừa của 2 và ngay sát lũy thừa của 2: kiểm tra số lượt làm tròn lên.
- Dữ liệu cố định \(x=1\) và \(x=N\): kiểm tra biên cập nhật.
- Đối thủ giữ nhánh lớn hơn, đổi cách phá hòa: kiểm tra cả hai hướng.
- \(N=10^9\): kiểm tra hạn mức 30 và cách tính trung điểm.
- Phản hồi `-1` hoặc kết thúc luồng: chương trình phải dừng, không tiếp tục hỏi.

Một log hữu ích gồm số lượt, truy vấn, phản hồi, trạng thái ứng viên trước/sau và hạt giống nếu có. Đọc log theo câu hỏi “bất biến hỏng lần đầu ở đâu?”, không chỉ nhìn dòng kết luận sai.

## 8. Các lỗi suy luận thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
|---|---|---|
| “Có một dữ liệu khớp với đáp án mình đoán” | Có thể tồn tại dữ liệu khác cũng khớp nhưng cho đáp án khác | Chứng minh đáp án hợp lệ với mọi ứng viên còn lại |
| Cho phép đối thủ trả lời tùy ý mỗi lượt | Có thể vô tình kiểm thử một mô hình mạnh hơn đề, tạo lịch sử không có dữ liệu nào khớp | Kiểm tra tính nhất quán với toàn bộ lịch sử |
| Nhớ lần trả lời trước như một sự thật vĩnh viễn trong bài có cập nhật | Đề có thể cho phép trạng thái thay đổi hợp lệ | Theo dõi luật chuyển trạng thái và thời điểm truy vấn |
| Lấy xác suất trên dữ liệu cố định rồi áp cho đối thủ thích nghi | Đối thủ có thể chọn nhánh sau khi quan sát truy vấn ngẫu nhiên | Nêu mô hình và chứng minh xác suất điều kiện phù hợp |
| Cứ có hai phản hồi là kết luận đủ \(\log_2N\) lượt | Không phải kiểu truy vấn nào cũng chia cân bằng được | Chứng minh cận trên bằng chiến lược cụ thể |
| Bộ chấm giả cố ý mâu thuẫn để làm chương trình thua | Kết quả thất bại không nói được gì về hợp đồng thật | Tách kiểm tra giao thức lỗi khỏi kiểm tra thuật toán hợp lệ |
| Đã thử một đối thủ tham lam nên cho rằng đã bao phủ mọi đường đi | Khó nhất có thể không phải nhánh nhiều phần tử nhất | Kết hợp chứng minh, duyệt nhỏ và nhiều chiến lược đối thủ |

## 9. Bài tập tự kiểm tra

### Đề bài

1. Với truy vấn ngưỡng ở phần 4 và \(N=12\), cần bao nhiêu lượt trong trường hợp xấu? Có thể bảo đảm hoàn thành bằng 3 lượt không?
2. Sau một lịch sử, tập ứng viên của số ẩn là \(\{2,4,8\}\). Khi nào có thể dừng: nếu phải tìm số chính xác, hay nếu chỉ phải tìm chẵn/lẻ?
3. Trong bài 100 vị trí có đúng 10 vị trí xấu, một chương trình hỏi đi hỏi lại cùng vị trí. Đối thủ nhất quán có được trả “xấu”, rồi “tốt” cho vị trí ấy không?
4. Một đối thủ cho bài tìm số trong \([1,10]\) trả `1` ở truy vấn \(m=5\), rồi `0` ở truy vấn \(m=8\). Đây là ca khó hợp lệ hay lỗi bộ chấm giả?
5. Vì sao việc thử nhiều hạt giống thành công với một tập dữ liệu cố định chưa chứng minh chiến lược random đúng trước đối thủ thích nghi?

### Tự đối chiếu

1. Cần 4 lượt trong trường hợp xấu. Ba lượt chỉ có tối đa \(2^3=8\) lá trong cây quyết định, không đủ phân biệt 12 số; tìm kiếm nhị phân đạt 4 lượt.
2. Chưa thể tìm chính xác, nhưng có thể trả lời “chẵn”. Tiêu chí dừng phụ thuộc đáp án cần xuất, không chỉ số ứng viên.
3. Không, vì loại vị trí bất biến. Việc cho phép chọn tập xấu muộn không cho phép đổi loại đã được xác nhận.
4. Lỗi bộ chấm giả trong mô hình nhất quán: phản hồi đầu yêu cầu \(x\le5\), phản hồi sau yêu cầu \(x>8\), không có số nào thỏa cả hai.
5. Các hạt giống đó chỉ kiểm tra một số đường đi khi dữ liệu không phản ứng. Đối thủ thích nghi có thể chọn nhánh dựa trên chính truy vấn đã lộ ra; phải phân tích quyền thích nghi thay vì chỉ tăng số lần thử.

## 10. Checklist trước khi nộp

- [ ] Đã ghi rõ dữ liệu cố định, thích nghi nhất quán hay thay đổi theo luật.
- [ ] Mỗi cập nhật trạng thái giữ đúng toàn bộ ứng viên hợp lệ, hoặc ít nhất một biểu diễn đủ cho chứng minh.
- [ ] Điều kiện dừng chứng minh được đáp án đúng, không chỉ là một phỏng đoán tương thích.
- [ ] Cận số truy vấn đúng trong trường hợp xấu, kể cả làm tròn, biên và mọi ca kiểm thử.
- [ ] Nếu dùng random, mô hình đối thủ và nguồn xác suất đã được chỉ ra rõ ràng.
- [ ] Bộ chấm giả không tự tạo phản hồi mâu thuẫn với hợp đồng.
- [ ] Cú pháp truy vấn, flush, tín hiệu lỗi và lệnh kết thúc khớp đề thật.

Điểm mấu chốt: **đừng giải một bài tương tác bằng giả định mạnh hơn điều đề hứa**. Hãy mô tả điều còn có thể đúng sau mỗi phản hồi, rồi thiết kế truy vấn sao cho mọi lựa chọn hợp lệ của đối thủ đều dẫn tới một kết luận có căn cứ trong ngân sách cho phép.

