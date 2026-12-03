# Không gian cực đại đang dùng khác với tổng lượng bộ nhớ đã cấp phát

Khi phân tích bộ nhớ của một thuật toán, ta thường hỏi thuật toán cần bao nhiêu không gian để chạy. Câu hỏi này thường hướng đến lượng bộ nhớ phải tồn tại **đồng thời tại một thời điểm**. Tuy nhiên, trong suốt quá trình chạy, thuật toán có thể cấp phát rồi giải phóng nhiều vùng nhớ khác nhau. Tổng số byte từng được yêu cầu cấp phát có thể rất lớn dù lượng bộ nhớ đang được sử dụng cùng lúc luôn nhỏ.

Vì vậy, cần phân biệt **không gian sống cực đại** (peak live space) với **tổng lượng bộ nhớ đã cấp phát** (cumulative allocated bytes). Hai đại lượng trả lời hai câu hỏi khác nhau: một đại lượng cho biết cần bao nhiêu bộ nhớ cùng lúc; đại lượng kia cho biết chương trình đã yêu cầu cấp phát bao nhiêu byte qua toàn bộ vòng đời thực thi.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, sự phân biệt này giúp đánh giá đúng khả năng mở rộng của thuật toán. Một chương trình có thể liên tục tạo và giải phóng bộ đệm nhỏ, nên có không gian cực đại thấp nhưng tổng lượng cấp phát cao. Ngược lại, chương trình giữ lại mọi kết quả trung gian có thể khiến cả hai đại lượng cùng tăng.

## 1. Hai câu hỏi khác nhau về bộ nhớ

Giả sử một chương trình xử lý \(k\) lô dữ liệu. Mỗi lần, chương trình cấp phát một bộ đệm có kích thước \(m\), xử lý xong rồi giải phóng bộ đệm trước khi chuyển sang lô tiếp theo.

Trong suốt quá trình chạy:

- Tại một thời điểm, chỉ cần một bộ đệm kích thước \(m\).
- Qua \(k\) lần xử lý, chương trình đã yêu cầu tổng cộng \(km\) byte cấp phát cho các bộ đệm.

Do đó, nếu chỉ xét các bộ đệm này:

\[
\text{Không gian sống cực đại}=\Theta(m)
\]

\[
\text{Tổng byte được cấp phát}=\Theta(km)
\]

Khi \(k\) tăng, tổng lượng cấp phát tăng theo \(k\), nhưng không gian sống cực đại không tăng nếu chương trình giải phóng bộ đệm trước lần cấp phát tiếp theo.

Nếu chương trình giữ lại cả \(k\) bộ đệm, lượng bộ nhớ sống cực đại sẽ là \(\Theta(km)\). Cách quản lý vòng đời đối tượng vì thế có thể thay đổi đáng kể nhu cầu bộ nhớ đồng thời.

## 2. Định nghĩa các đại lượng bộ nhớ

Để tránh nhập nhằng, hãy xác định thời điểm và phạm vi đo. Giả sử một chương trình thực hiện các sự kiện cấp phát. Mỗi vùng nhớ thứ \(i\) có:

- \(s_i\): số byte payload chương trình yêu cầu.
- \(a_i\): thời điểm cấp phát.
- \(f_i\): thời điểm vùng nhớ được giải phóng hoặc không còn được xem là sống, nếu có.

### Bộ nhớ đang sống tại thời điểm \(t\)

Gọi \(L(t)\) là tổng kích thước các vùng nhớ đã cấp phát và chưa được giải phóng tại thời điểm \(t\):

\[
L(t)=\sum_i s_i\cdot \mathbf{1}[a_i\leq t<f_i]
\]

Trong đó \(\mathbf{1}[\cdot]\) bằng 1 nếu điều kiện đúng và bằng 0 nếu sai. Với đối tượng vẫn còn sống ở cuối chương trình, có thể xem \(f_i=+\infty\) trong khoảng đo.

\(L(t)\) thay đổi theo thời gian. Khi cấp phát thêm vùng nhớ, nó tăng; khi giải phóng một vùng, nó giảm.

### Không gian sống cực đại

Không gian sống cực đại là giá trị lớn nhất của \(L(t)\) trong suốt khoảng chạy:

\[
P=\max_t L(t)
\]

Đây là đại lượng thường gần với ý nghĩa của không gian cực đại mà thuật toán cần cùng lúc. Khi phân tích không gian phụ, ta có thể chỉ tính các vùng nhớ bổ sung do thuật toán tạo ra, không tính dữ liệu đầu vào hoặc đầu ra theo quy ước của bài toán.

### Tổng lượng byte đã cấp phát

Gọi \(A\) là tổng số byte payload của tất cả các yêu cầu cấp phát trong khoảng đo:

\[
A=\sum_i s_i
\]

Mỗi lần cấp phát được tính vào tổng, kể cả khi vùng nhớ đó được giải phóng ngay sau khi sử dụng. Vì vậy \(A\) không giảm khi chương trình giải phóng bộ nhớ.

Nếu một bộ đệm 8 MB được cấp phát và giải phóng 100 lần, tổng lượng cấp phát payload là 800 MB, dù bộ đệm có thể được tái sử dụng ở cùng một địa chỉ.

### Số lần cấp phát

Ngoài byte, có thể đếm số yêu cầu cấp phát:

\[
N_{\mathrm{alloc}}=\text{số sự kiện cấp phát}
\]

Hai chương trình có thể cấp phát cùng tổng số byte nhưng có hành vi khác nhau: một chương trình cấp phát một khối lớn, chương trình kia cấp phát hàng triệu khối nhỏ. Số lần cấp phát ảnh hưởng đến chi phí quản lý allocator và metadata.

### Bảng phân biệt

| Đại lượng | Câu hỏi trả lời | Có giảm khi giải phóng không? |
|---|---|---|
| Bộ nhớ sống hiện tại \(L(t)\) | Hiện có bao nhiêu byte còn sống? | Có |
| Không gian sống cực đại \(P\) | Cần tối đa bao nhiêu byte cùng lúc? | Không; đây là giá trị cực đại đã ghi nhận |
| Tổng byte cấp phát \(A\) | Đã yêu cầu cấp phát tổng cộng bao nhiêu byte? | Không |
| Số lần cấp phát \(N_{\mathrm{alloc}}\) | Đã yêu cầu cấp phát bao nhiêu lần? | Không |
| Bộ nhớ tiến trình cư trú (RSS) | Có bao nhiêu trang bộ nhớ của tiến trình đang nằm trong RAM vật lý? | Có thể giảm, nhưng không nhất thiết giảm ngay khi giải phóng đối tượng |

Các đại lượng này có thể được đo ở những lớp khác nhau. Khi so sánh, cần ghi rõ đang đo payload của ứng dụng, vùng nhớ allocator quản lý hay bộ nhớ cư trú của cả tiến trình.

## 3. Ví dụ cấp phát và giải phóng lặp lại

Xét chương trình C sau:

~~~c
#include <stdlib.h>

void process_batches(int k, size_t m) {
    for (int i = 0; i < k; i++) {
        char *buffer = malloc(m);
        if (buffer == NULL) {
            return;
        }

        process(buffer, m);

        free(buffer);
    }
}
~~~

Giả sử hàm **process** chỉ dùng bộ đệm hiện tại và không giữ lại con trỏ đến nó. Mỗi lượt cấp phát \(m\) byte rồi giải phóng trước khi vòng lặp chuyển sang lượt kế tiếp.

Nếu bỏ qua các vùng nhớ khác của chương trình:

\[
P(k,m)=\Theta(m)
\]

\[
A(k,m)=\Theta(km)
\]

\[
N_{\mathrm{alloc}}(k)=k
\]

Ví dụ với \(k=1.000\) và \(m=1\) MB:

- Không gian sống cực đại của bộ đệm xấp xỉ 1 MB.
- Tổng lượng byte payload đã yêu cầu cấp phát xấp xỉ 1.000 MB.
- Có 1.000 yêu cầu cấp phát và 1.000 yêu cầu giải phóng.

Tổng lượng cấp phát lớn không có nghĩa chương trình cần giữ 1 GB cùng lúc. Bộ đệm được giải phóng sau mỗi lượt nên có thể tái sử dụng.

### Khi giữ lại mọi bộ đệm

Thay đổi chương trình để lưu các con trỏ vào một danh sách:

~~~c
void keep_all_batches(int k, size_t m) {
    char **buffers = calloc((size_t)k, sizeof(char *));
    if (buffers == NULL) {
        return;
    }

    for (int i = 0; i < k; i++) {
        buffers[i] = malloc(m);
        if (buffers[i] == NULL) {
            break;
        }

        process(buffers[i], m);
    }

    /* Xử lý xong mới giải phóng các bộ đệm */
    for (int i = 0; i < k; i++) {
        free(buffers[i]);
    }

    free(buffers);
}
~~~

Nếu tất cả \(k\) lần cấp phát thành công và các bộ đệm được giữ đến cuối vòng lặp, tổng lượng cấp phát payload vẫn là \(\Theta(km)\), nhưng không gian sống cực đại cũng là:

\[
P(k,m)=\Theta(km)
\]

Danh sách con trỏ còn cần thêm \(\Theta(k)\) byte theo số phần tử con trỏ, chưa tính overhead của allocator.

Sự khác biệt nằm ở thời điểm giải phóng. Tổng byte đã cấp phát của hai chiến lược có cùng bậc, nhưng không gian sống cực đại khác nhau.

## 4. Mô tả bằng các khoảng sống của đối tượng

Có thể hình dung mỗi vùng nhớ bằng một khoảng thời gian từ lúc cấp phát đến lúc giải phóng. Không gian sống tại thời điểm \(t\) là tổng kích thước của các khoảng đang phủ lên thời điểm đó.

~~~text
Thời gian  ───────────────────────────────────────────────>

Bộ đệm A   [==========]
Bộ đệm B                [==========]
Bộ đệm C                             [==========]
Bộ đệm D                                          [==========]

Sống cùng lúc: tối đa một bộ đệm
Tổng byte cấp phát: kích thước A + B + C + D
~~~

Nếu các khoảng sống không chồng lấn, không gian cực đại chỉ bằng kích thước của vùng lớn nhất. Nếu tất cả khoảng sống chồng lên nhau, không gian cực đại bằng tổng kích thước các vùng.

Với các vùng có kích thước thay đổi \(m_1,m_2,\ldots,m_k\):

- Nếu cấp phát, xử lý và giải phóng tuần tự, \(P=\Theta(\max_i m_i)\).
- Nếu giữ lại tất cả đến khi xử lý xong, \(P=\Theta(\sum_i m_i)\).
- Trong trường hợp các khoảng sống chồng lấn một phần, \(P\) là tổng kích thước lớn nhất của những vùng cùng sống tại một thời điểm.

Cách nhìn theo khoảng sống đặc biệt hữu ích khi phân tích pipeline, xử lý theo lô, hệ thống streaming và thuật toán tạo nhiều cấu trúc trung gian.

## 5. Không gian cực đại và độ phức tạp không gian

Trong phân tích thuật toán, độ phức tạp không gian thường mô tả lượng bộ nhớ cần dùng đồng thời theo kích thước đầu vào. Một cách định nghĩa tổng quát là:

\[
S(n)=\max_{\text{đầu vào có kích thước }n}\max_t L_{\mathrm{counted}}(t)
\]

Trong đó \(L_{\mathrm{counted}}(t)\) chỉ tính những vùng nhớ thuộc phạm vi báo cáo. Phạm vi đó cần được xác định rõ.

Hai quy ước phổ biến:

- **Tổng không gian:** tính cả vùng nhớ chứa đầu vào, đầu ra và bộ nhớ phụ.
- **Không gian phụ:** chỉ tính phần bộ nhớ bổ sung thuật toán cần ngoài vùng đầu vào, theo quy ước cụ thể của bài toán.

Không gian phụ có thể bao gồm mảng tạm, hàng đợi, bảng băm, cấu trúc dữ liệu trung gian và ngăn xếp đệ quy. Nếu thuật toán giải phóng một vùng trước khi cấp phát vùng tiếp theo, vùng đã giải phóng không còn được tính vào không gian sống của thuật toán, dù nó vẫn được tính vào tổng byte đã cấp phát trong suốt quá trình chạy.

### Ví dụ xử lý từng phần tử

Giả sử một tệp có \(n\) bản ghi, nhưng mỗi lần chương trình chỉ đọc một bản ghi và tạo một bộ đệm tạm kích thước \(b\). Nếu không giữ lại các bản ghi đã xử lý, không gian phụ có thể là \(O(b)\), thay vì \(O(nb)\).

Nếu chương trình lưu mọi bản ghi đã xử lý vào một danh sách kết quả, không gian đầu ra tăng theo số bản ghi. Khi báo cáo, cần nói rõ phần đầu ra đó có được tính hay không.

### Ngăn xếp lời gọi hàm cũng là bộ nhớ sống

Một thuật toán đệ quy có thể cấp phát ít vùng heap nhưng vẫn dùng nhiều bộ nhớ ngăn xếp. Ví dụ, đệ quy tuyến tính sâu \(n\) có thể giữ \(O(n)\) khung lời gọi cùng lúc. Dù mỗi khung nhỏ, chúng đều còn sống cho đến khi lời gọi con trả về.

Do đó, khi tính không gian cực đại, cần tính cả heap, stack và các vùng tạm khác trong phạm vi phân tích.

## 6. Tổng byte cấp phát phản ánh điều gì?

Tổng byte cấp phát hữu ích khi cần hiểu lượng công việc mà chương trình yêu cầu allocator thực hiện trong suốt thời gian chạy.

Nó có thể phản ánh:

- Tổng dung lượng payload đã yêu cầu qua mọi lần cấp phát.
- Áp lực tạo và hủy đối tượng trong một vòng xử lý.
- Khối lượng dữ liệu tạm được tạo ra, kể cả khi chỉ tồn tại ngắn.
- Tần suất cấp phát và giải phóng khi kết hợp với số lần cấp phát.
- Áp lực lên bộ thu gom rác (garbage collector) trong các môi trường quản lý bộ nhớ tự động.

Tổng byte cấp phát không trực tiếp cho biết chương trình cần bao nhiêu RAM tại một thời điểm. Nó cũng không nhất thiết bằng lượng dữ liệu allocator phải xin thêm từ hệ điều hành. Allocator có thể giữ các khối đã giải phóng để tái sử dụng cho yêu cầu sau.

### Cùng tổng byte, khác số lần cấp phát

Giả sử hai chương trình đều yêu cầu tổng cộng 100 MB payload:

- Chương trình A cấp phát một khối 100 MB.
- Chương trình B cấp phát 100.000 khối, mỗi khối 1 KB.

Tổng byte payload gần bằng nhau, nhưng chương trình B tạo nhiều sự kiện cấp phát hơn. Metadata, căn chỉnh, quản lý danh sách khối và chi phí lời gọi allocator có thể làm B tốn thêm thời gian và bộ nhớ thực tế.

Vì vậy, khi cần phân tích hiệu năng cấp phát, nên ghi ít nhất cả tổng byte và số lần cấp phát; nếu cần, ghi thêm phân bố kích thước khối.

## 7. Bộ nhớ sống của ứng dụng khác với bộ nhớ allocator giữ lại

Lệnh giải phóng bộ nhớ thường làm vùng nhớ không còn thuộc về đối tượng đang dùng ở cấp ứng dụng. Tuy nhiên, điều đó không bảo đảm hệ điều hành nhận lại ngay các trang RAM.

Một allocator có thể:

- Giữ khối đã giải phóng trong pool để cấp phát lại nhanh hơn.
- Giữ các trang hoặc arena để phục vụ yêu cầu trong tương lai.
- Chia nhỏ hoặc gộp khối theo kích thước và chính sách riêng.
- Giữ lại các trang trống do phân mảnh hoặc vì chưa đủ điều kiện trả lại hệ điều hành.

Vì vậy có thể xảy ra tình huống:

1. Ứng dụng giải phóng nhiều đối tượng.
2. Bộ nhớ sống ở cấp ứng dụng giảm.
3. Allocator vẫn giữ các trang đã xin để tái sử dụng.
4. RSS của tiến trình không giảm tương ứng.

Đây không nhất thiết là rò rỉ bộ nhớ. Rò rỉ xảy ra khi chương trình không còn cần một vùng nhớ nhưng vẫn giữ tham chiếu hoặc không giải phóng nó theo cách quản lý thủ công, khiến vùng nhớ không thể được tái sử dụng đúng lúc. Bộ nhớ allocator giữ để tái sử dụng là một hiện tượng khác.

### Phân mảnh bộ nhớ

Phân mảnh có thể khiến tổng dung lượng vùng trống lớn nhưng không có khối liên tục đủ lớn cho một yêu cầu. Với allocator quản lý các khối khác kích thước, phần overhead và khoảng trống giữa các khối làm bộ nhớ thực tế cao hơn tổng payload đang sống.

Do đó:

\[
\text{Bộ nhớ allocator giữ}
\neq
\text{Payload đang sống}
\]

và:

\[
\text{RSS}
\neq
\text{Tổng byte cấp phát}
\]

Các đại lượng này không nhất thiết bằng nhau, ngay cả khi tất cả đều được đo bằng byte.

## 8. Bộ thu gom rác và thời điểm thu hồi

Trong ngôn ngữ có bộ thu gom rác, chương trình thường không gọi hàm giải phóng cho từng đối tượng. Khi một đối tượng không còn reachable từ các gốc tham chiếu, nó trở thành đối tượng có thể thu hồi. Nhưng bộ thu gom rác có thể chỉ thu hồi nó ở một chu kỳ sau.

Cần phân biệt:

- **Đối tượng còn reachable:** chương trình vẫn có thể truy cập đối tượng qua một đường tham chiếu.
- **Đối tượng không còn reachable:** về mặt logic, chương trình không còn cần đối tượng; nó có thể được thu gom.
- **Đối tượng đã được thu hồi:** bộ thu gom đã thực sự tái sử dụng vùng nhớ của đối tượng.
- **Trang đã trả lại hệ điều hành:** bộ quản lý bộ nhớ của runtime có thể trả một phần vùng nhớ về hệ điều hành, nhưng việc này không nhất thiết xảy ra ngay.

Trong môi trường có GC, khoảng cách giữa thời điểm đối tượng không còn reachable và thời điểm bộ nhớ được tái sử dụng có thể làm lượng heap quan sát được cao hơn lượng đối tượng sống thực tế. Vì vậy, khi đo peak memory, cần phân biệt live heap với heap đã cấp phát hoặc heap được runtime giữ lại.

Ví dụ, nếu mỗi vòng lặp tạo một triệu đối tượng tạm rồi bỏ tham chiếu, tổng lượng cấp phát có thể rất lớn. Đối tượng không còn reachable sau mỗi vòng, nhưng GC có thể chưa chạy sau từng vòng. Heap có thể tăng trong một khoảng thời gian trước khi được thu hồi.

## 9. Đo lường trong thực tế: chọn đúng chỉ số

Không có một chỉ số bộ nhớ duy nhất phù hợp cho mọi câu hỏi. Hãy chọn chỉ số theo mục tiêu.

| Mục tiêu | Chỉ số nên theo dõi | Ý nghĩa |
|---|---|---|
| Đánh giá độ phức tạp không gian | Peak live space hoặc peak auxiliary space | Lượng bộ nhớ sống cực đại trong phạm vi phân tích |
| Đánh giá áp lực cấp phát | Tổng byte cấp phát và số lần cấp phát | Khối lượng và tần suất yêu cầu allocator |
| Đánh giá heap của runtime | Live heap, allocated heap, heap after GC | Đối tượng còn sống và dung lượng runtime quản lý |
| Đánh giá bộ nhớ tiến trình | RSS và peak RSS | Trang bộ nhớ tiến trình đang cư trú hoặc mức cao nhất quan sát được |
| Tìm rò rỉ | Bộ nhớ sống sau các chu kỳ công việc lặp lại | Kiểm tra lượng bộ nhớ còn giữ có tăng không |
| Tìm chi phí cấp phát nhỏ lặp lại | Số lần cấp phát, kích thước khối và thời gian allocator | Xác định overhead do nhiều khối nhỏ |

### RSS không phải là không gian thuật toán

RSS (Resident Set Size) đo lượng trang bộ nhớ của tiến trình hiện đang cư trú trong RAM vật lý. RSS có thể bao gồm heap, stack, mã chương trình, thư viện dùng chung và các vùng ánh xạ. Nó có thể không giảm ngay sau khi giải phóng, và có thể thay đổi do hệ điều hành, allocator hoặc hoạt động của runtime.

Peak RSS là giá trị RSS cao nhất được ghi nhận. Đây là chỉ số hữu ích để biết tiến trình từng chiếm bao nhiêu RAM vật lý, nhưng không đồng nghĩa với peak live space của thuật toán.

### Đo tổng byte cấp phát

Để đo tổng byte cấp phát ở cấp ứng dụng, có thể instrument các điểm gọi allocator như malloc, new, hoặc API cấp phát của runtime. Mỗi sự kiện cần ghi kích thước yêu cầu và cộng dồn vào bộ đếm.

Với chương trình đa luồng, bộ đếm phải an toàn khi cập nhật đồng thời. Việc instrument cũng tạo overhead, nên cần cân nhắc khi đo hiệu năng.

### Đo không gian sống cực đại

Có thể duy trì ba bộ đếm:

- \`live_bytes\`: tăng khi cấp phát, giảm khi giải phóng.
- \`peak_live_bytes\`: cập nhật bằng giá trị lớn nhất từng thấy của \`live_bytes\`.
- \`total_allocated_bytes\`: tăng theo mỗi lần cấp phát và không giảm khi giải phóng.

Ví dụ minh họa:

~~~python
live_bytes = 0
peak_live_bytes = 0
total_allocated_bytes = 0

def record_allocate(size):
    global live_bytes, peak_live_bytes, total_allocated_bytes

    live_bytes += size
    total_allocated_bytes += size
    peak_live_bytes = max(peak_live_bytes, live_bytes)

def record_release(size):
    global live_bytes
    live_bytes -= size
~~~

Đây là bộ đếm minh họa cho các sự kiện cấp phát và giải phóng do chương trình quản lý. Trong ứng dụng thực tế, cần xử lý cấp phát thất bại, giải phóng đúng một lần, tái cấp phát, overhead allocator và đồng bộ giữa các luồng.

## 10. Tái sử dụng bộ đệm để giảm áp lực cấp phát

Nếu một vòng lặp liên tục tạo bộ đệm có cùng kích thước, có thể cấp phát một lần rồi tái sử dụng.

Cách cấp phát mới mỗi lượt:

~~~python
def process_many_batches(batches, buffer_size):
    for batch in batches:
        buffer = bytearray(buffer_size)
        process_into(buffer, batch)
        del buffer
~~~

Trong Python, \`del\` xóa tên tham chiếu trong phạm vi hiện tại; thời điểm bộ nhớ được thu hồi còn phụ thuộc runtime. Ví dụ này minh họa vòng đời logic của bộ đệm. Với phép đo tổng cấp phát, mỗi lần tạo đối tượng vẫn được tính vào tổng.

Cách tái sử dụng một bộ đệm:

~~~python
def process_many_batches_reuse(batches, buffer_size):
    buffer = bytearray(buffer_size)

    for batch in batches:
        process_into(buffer, batch)
~~~

Giả sử kích thước bộ đệm cố định và hàm xử lý không giữ tham chiếu đến dữ liệu tạm:

| Đại lượng | Cấp phát mỗi lượt | Tái sử dụng |
|---|---:|---:|
| Peak live space của bộ đệm | \(\Theta(m)\) | \(\Theta(m)\) |
| Tổng byte yêu cầu cấp phát | \(\Theta(km)\) | \(\Theta(m)\) |
| Số lần cấp phát bộ đệm | \(\Theta(k)\) | \(\Theta(1)\) |

Cả hai chiến lược có thể có cùng bậc không gian cực đại. Tái sử dụng giảm tổng lượng cấp phát và số lần gọi allocator, từ đó có thể giảm overhead và áp lực GC. Tuy nhiên, cần kiểm tra bộ đệm có được phép tái sử dụng an toàn không, đặc biệt khi xử lý song song hoặc khi kết quả cần được giữ lại.

### Giới hạn của tái sử dụng

- Nếu các tác vụ chạy đồng thời, mỗi tác vụ có thể cần một bộ đệm riêng.
- Nếu kích thước yêu cầu thay đổi, bộ đệm phải đủ lớn hoặc cần chiến lược mở rộng.
- Nếu API giữ tham chiếu đến bộ đệm sau khi hàm trả về, tái sử dụng có thể làm dữ liệu cũ bị ghi đè.
- Nếu bộ đệm quá lớn so với nhu cầu thông thường, tái sử dụng có thể giữ bộ nhớ không cần thiết trong thời gian dài.

Tối ưu cấp phát cần dựa trên vòng đời dữ liệu và tính đúng đắn, không chỉ dựa trên tổng byte.

## 11. Phân tích khi xử lý song song và pipeline

Trong chương trình song song, nhiều bộ đệm có thể sống đồng thời. Nếu một luồng xử lý một lô tại một thời điểm, peak live space có thể là \(O(m)\). Nếu có \(p\) luồng và mỗi luồng giữ một bộ đệm kích thước \(m\), không gian bộ đệm có thể tăng thành:

\[
P(p,m)=\Theta(pm)
\]

Nếu mỗi luồng xử lý các lô có kích thước khác nhau \(m_i\), lượng bộ nhớ sống đồng thời là tổng kích thước các bộ đệm của những luồng đang hoạt động.

Với pipeline có nhiều giai đoạn, một lô dữ liệu có thể tồn tại đồng thời ở nhiều giai đoạn. Nếu mỗi giai đoạn giữ một bản sao kích thước \(m\) và có \(r\) giai đoạn, phần bộ đệm có thể cần \(O(rm)\). Nếu pipeline cho phép nhiều lô đang bay đồng thời, cần nhân thêm số lô đang được giữ.

Tổng byte cấp phát lại phụ thuộc số lô đã xử lý trong toàn bộ thời gian chạy. Vì vậy, một pipeline chạy lâu có thể có tổng lượng cấp phát tăng không giới hạn theo thời gian, trong khi peak live space được chặn bởi số luồng, số giai đoạn và kích thước bộ đệm đồng thời.

## 12. Phân tích với nhiều kích thước đầu vào

Không gian cực đại và tổng lượng cấp phát có thể phụ thuộc các tham số khác nhau.

Giả sử:

- \(k\): số lô cần xử lý.
- \(m\): kích thước bộ đệm cho mỗi lô.
- \(p\): số lô được xử lý đồng thời.

Nếu mỗi lô được xử lý tuần tự, cấp phát rồi giải phóng:

\[
P(k,m)=\Theta(m),\qquad A(k,m)=\Theta(km)
\]

Nếu xử lý tối đa \(p\) lô đồng thời:

\[
P(p,m)=O(pm),\qquad A(k,m)=\Theta(km)
\]

với giả định mỗi lô vẫn được cấp phát một bộ đệm \(m\) byte và tất cả \(k\) lô cuối cùng đều được xử lý.

Nếu lưu lại mọi kết quả kích thước \(m\), peak live space có thể tăng thành \(\Theta(km)\). Nếu kết quả được ghi ra tệp hoặc chuyển sang nơi lưu trữ ngoài bộ nhớ rồi giải phóng, bộ nhớ sống có thể được giữ gần \(\Theta(pm)\), tùy số lô đồng thời.

Những công thức này giúp tách biệt ảnh hưởng của số lô đã xử lý và số lô đang hoạt động cùng lúc.

## 13. Cách xác định đại lượng phù hợp cho một bài phân tích

Trước khi kết luận về bộ nhớ, hãy trả lời các câu hỏi sau:

1. **Đối tượng nào được cấp phát?** Mảng, nút cây, đối tượng, bộ đệm, vùng stack hay cấu trúc dữ liệu?
2. **Khi nào đối tượng được tạo?** Mỗi vòng lặp, mỗi truy vấn, mỗi đệ quy hay một lần duy nhất?
3. **Khi nào đối tượng hết vòng đời?** Ngay sau khi xử lý, cuối hàm, cuối tác vụ hay cuối chương trình?
4. **Có giữ tham chiếu hoặc kết quả không?** Nếu có, đối tượng có thể tiếp tục sống dù công việc đã hoàn tất.
5. **Có bao nhiêu đối tượng sống đồng thời?** Đếm các khoảng sống chồng lấn.
6. **Đang cần chỉ số nào?** Peak live space, tổng byte cấp phát, số lần cấp phát, heap hay RSS?
7. **Có tính đầu vào và đầu ra không?** Nêu rõ phạm vi của độ phức tạp không gian.
8. **Có xử lý song song không?** Tính số bộ đệm và đối tượng có thể tồn tại đồng thời.
9. **Runtime có GC hoặc pool không?** Phân biệt đối tượng không còn được dùng với vùng nhớ đã được tái sử dụng hoặc trả về hệ điều hành.

Một báo cáo có thể trình bày như sau:

> Thuật toán xử lý \(k\) lô, mỗi lô cần một bộ đệm \(m\) byte. Chương trình chỉ giữ một bộ đệm tại một thời điểm và giải phóng nó trước khi xử lý lô kế tiếp. Vì vậy, không gian phụ cực đại là \(\Theta(m)\), trong khi tổng byte payload được yêu cầu cấp phát là \(\Theta(km)\) và số lần cấp phát là \(\Theta(k)\). Kết luận về peak space không bao gồm phần bộ nhớ allocator giữ lại sau khi giải phóng.

## 14. Những nhầm lẫn thường gặp

- **Đồng nhất tổng byte cấp phát với bộ nhớ cần cùng lúc:** một chương trình có thể cấp phát và giải phóng cùng một bộ đệm nhiều lần.
- **Cho rằng giải phóng luôn làm RSS giảm ngay:** allocator có thể giữ khối để tái sử dụng hoặc chưa trả trang về hệ điều hành.
- **Coi đối tượng không còn tham chiếu là đã được thu hồi ngay:** trong runtime có GC, việc thu hồi có thể diễn ra ở chu kỳ sau.
- **Bỏ qua số lần cấp phát:** hai chương trình có cùng tổng byte nhưng số khối và overhead quản lý khác nhau.
- **Chỉ đếm heap:** ngăn xếp đệ quy, bộ đệm, đầu ra và vùng nhớ phụ cũng có thể đóng góp vào peak space.
- **Không nói rõ phạm vi đầu vào/đầu ra:** hai kết quả không gian có thể khác nhau vì quy ước đếm khác nhau.
- **Nhầm peak live space với peak RSS:** RSS còn bao gồm các vùng của tiến trình và chịu ảnh hưởng của allocator, runtime và hệ điều hành.
- **Cho rằng tái sử dụng bộ đệm luôn an toàn:** nếu tác vụ khác vẫn giữ tham chiếu, ghi đè bộ đệm có thể làm sai kết quả.
- **Bỏ qua tính đồng thời:** nhiều luồng hoặc nhiều giai đoạn pipeline làm các vùng nhớ sống chồng lấn.

## 15. Tự kiểm tra

**Câu 1.** Một chương trình cấp phát bộ đệm 4 MB, xử lý rồi giải phóng, lặp lại 50 lần. Peak live space của bộ đệm và tổng byte cấp phát là bao nhiêu?

Đáp án: peak live space xấp xỉ 4 MB; tổng byte payload cấp phát là 200 MB.

**Câu 2.** Nếu chương trình giữ lại cả 50 bộ đệm 4 MB đến cuối, peak live space là bao nhiêu?

Đáp án: xấp xỉ 200 MB, chưa tính overhead và các vùng nhớ khác.

**Câu 3.** Hai chương trình cùng cấp phát tổng cộng 1 GB payload. Một chương trình cấp phát 10 khối lớn, chương trình kia cấp phát một triệu khối nhỏ. Có thể kết luận chi phí cấp phát của chúng giống nhau không?

Đáp án: không. Tổng byte giống nhau nhưng số lần cấp phát, metadata, căn chỉnh và chi phí allocator có thể khác.

**Câu 4.** Sau khi giải phóng một vùng nhớ, RSS của tiến trình không giảm. Điều đó có nhất thiết là rò rỉ bộ nhớ không?

Đáp án: không. Allocator có thể giữ vùng nhớ để tái sử dụng. Cần kiểm tra bộ nhớ sống và vòng đời đối tượng trước khi kết luận có rò rỉ.

**Câu 5.** Một chương trình xử lý \(k\) lô tuần tự, mỗi lô cần bộ đệm \(m\) byte. Nếu tái sử dụng cùng một bộ đệm, peak space và tổng byte cấp phát là bao nhiêu?

Đáp án: peak space là \(\Theta(m)\); nếu chỉ cấp phát bộ đệm một lần, tổng byte yêu cầu cấp phát cho bộ đệm là \(\Theta(m)\).

**Câu 6.** Có \(p\) luồng, mỗi luồng giữ một bộ đệm \(m\) byte. Peak space của các bộ đệm có bậc nào?

Đáp án: \(\Theta(pm)\), nếu tất cả \(p\) luồng cùng giữ bộ đệm và không có vùng dùng chung.

**Câu 7.** Chỉ số nào phù hợp hơn để đánh giá độ phức tạp không gian của thuật toán: tổng byte cấp phát hay peak live space?

Đáp án: peak live space thường phù hợp hơn với độ phức tạp không gian vì nó đo lượng bộ nhớ cần tồn tại đồng thời. Tổng byte cấp phát hữu ích để đánh giá áp lực cấp phát và chi phí quản lý đối tượng.

## 16. Kết nối vòng đời cấp phát với mục tiêu phân tích thuật toán

Không gian cực đại đang dùng và tổng lượng bộ nhớ đã cấp phát là hai đại lượng bổ sung cho nhau. Peak live space mô tả lượng bộ nhớ cần cùng lúc và thường là trọng tâm khi phân tích độ phức tạp không gian. Tổng byte cấp phát mô tả khối lượng yêu cầu cấp phát qua thời gian, giúp nhận diện áp lực allocator, GC và chi phí tạo đối tượng.

Khi phân tích một thuật toán, hãy theo dõi vòng đời của từng vùng nhớ: thời điểm tạo, thời điểm hết sử dụng, khả năng tái sử dụng và số vùng sống đồng thời. Sau đó mới chọn chỉ số cần báo cáo. Cách làm này giúp phân biệt thuật toán giữ nhiều dữ liệu cùng lúc với thuật toán tạo nhiều dữ liệu tạm nhưng giải phóng đều đặn, từ đó đánh giá đúng khả năng mở rộng theo kích thước đầu vào và thời gian chạy.

