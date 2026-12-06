# Chi phí duy trì bản tóm tắt dữ liệu trong mô hình dòng

Trong mô hình dòng dữ liệu (*data stream*), dữ liệu đến liên tục và có thể lớn hơn rất nhiều so với bộ nhớ sẵn có. Một thuật toán thường không thể lưu toàn bộ lịch sử. Thay vào đó, nó giữ một **bản tóm tắt** (*summary*) nhỏ, cập nhật bản tóm tắt khi từng phần tử đến, rồi trả lời câu hỏi gần đúng từ trạng thái đã giữ.

Bản tóm tắt nhỏ không có nghĩa là miễn phí. Mỗi phần tử mới có thể yêu cầu tìm kiếm, cập nhật bộ đếm, thay thế mẫu, nén cấu trúc hoặc gộp các khối dữ liệu. Chi phí cần được đánh giá theo nhiều mặt: thời gian cập nhật mỗi phần tử, tổng thời gian xử lý cả dòng, thời gian truy vấn, bộ nhớ tính bằng bit, chi phí gộp bản tóm tắt và sai số của câu trả lời.

Trong môn **Computer Science Algorithm Analysis**, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo kích thước đầu vào. Với thuật toán dòng, kích thước đầu vào có thể rất lớn hoặc không biết trước; vì thế, trạng thái mà thuật toán giữ lại và chi phí duy trì trạng thái trở thành trọng tâm. Bài học này trình bày mô hình chi phí, các loại sai số, ví dụ về Misra–Gries và lấy mẫu hồ chứa, cùng các đánh đổi giữa bộ nhớ, tốc độ cập nhật và chất lượng xấp xỉ.

Sau bài học, bạn có thể:

- Mô tả thuật toán dòng bằng trạng thái tóm tắt và phép cập nhật từng phần tử.
- Phân biệt chi phí cập nhật, chi phí truy vấn, tổng chi phí và chi phí gộp.
- Ước lượng bộ nhớ của bản tóm tắt theo số bit, không chỉ theo số biến.
- Phân biệt sai số cộng, sai số tương đối, sai số hạng và sai số xác suất.
- Giải thích ảnh hưởng của tham số chính xác \(\varepsilon\) và xác suất lỗi \(\delta\).
- Phân tích chi phí xấu nhất, kỳ vọng và khấu hao của thao tác cập nhật.
- Mô tả thuật toán Misra–Gries để tìm ứng viên phần tử xuất hiện nhiều.
- Mô tả lấy mẫu hồ chứa và bảo đảm mẫu đều trên tiền tố dòng.
- Đánh giá khả năng gộp các bản tóm tắt từ nhiều luồng hoặc phân vùng.
- Nhận diện khó khăn khi xử lý cửa sổ trượt và dữ liệu hết hạn.
- Chọn mô hình chi phí phù hợp với tốc độ đến dữ liệu và giới hạn bộ nhớ.

## 1. Mô hình dòng dữ liệu

Một dòng dữ liệu là dãy phần tử đến theo thứ tự:

\[
x_1,x_2,\ldots,x_t,\ldots
\]

Thuật toán xử lý từng phần tử khi nó xuất hiện. Ở thời điểm \(t\), thuật toán đã nhìn thấy tiền tố:

\[
X_t=(x_1,x_2,\ldots,x_t).
\]

Trong mô hình một lượt (*one-pass*), thuật toán không được quay lại đọc các phần tử cũ từ nguồn. Nó phải giữ thông tin cần thiết trong trạng thái bộ nhớ hiện tại.

### Trạng thái tóm tắt

Ký hiệu \(S_t\) là trạng thái sau khi xử lý \(t\) phần tử. Thuật toán có hai thao tác khái niệm:

\[
S_t=\operatorname{Update}(S_{t-1},x_t)
\]

và:

\[
\widehat{q}_t=\operatorname{Query}(S_t).
\]

Trong đó:

- Update nhận trạng thái cũ và phần tử mới, trả về trạng thái mới.
- Query đọc trạng thái để ước lượng một đại lượng cần quan tâm.
- \(\widehat q_t\) là câu trả lời ước lượng; nó có thể là một số, một tập ứng viên hoặc một cấu trúc nhỏ.

Bản tóm tắt có thể chứa bộ đếm, khóa đại diện, mẫu ngẫu nhiên, bộ lọc, các mức nén, hoặc một cấu trúc xác suất.

### Ví dụ câu hỏi trên dòng

Một hệ thống giám sát mạng có thể cần trả lời:

- Có khoảng bao nhiêu địa chỉ IP khác nhau đã xuất hiện?
- Những khóa nào chiếm tỷ lệ lớn trong tổng số yêu cầu?
- Phân vị 95 của độ trễ gần bằng bao nhiêu?
- Tổng lưu lượng hoặc trung bình của một chỉ số là bao nhiêu?
- Một mẫu nhỏ có đại diện cho toàn bộ lưu lượng hay không?

Lưu mọi sự kiện để trả lời chính xác có thể vượt giới hạn bộ nhớ. Thuật toán tóm tắt giữ một trạng thái nhỏ, chấp nhận sai số được kiểm soát.

## 2. Những thành phần của chi phí duy trì

Không nên gộp mọi chi phí vào một con số duy nhất. Một bản tóm tắt được duy trì trong suốt vòng đời có thể phát sinh các loại chi phí sau.

### Chi phí cập nhật

Gọi \(u_t\) là thời gian xử lý phần tử thứ \(t\). Tổng thời gian cập nhật sau \(n\) phần tử là:

\[
U(n)=\sum_{t=1}^{n}u_t.
\]

Nếu mỗi lần cập nhật có chi phí tối đa \(O(1)\) theo mô hình từ máy, thì tổng chi phí cập nhật là \(O(n)\). Nhưng nếu có thao tác nén hoặc tái cấu trúc thỉnh thoảng tốn \(O(k)\), cần phân tích thêm xấu nhất hoặc khấu hao.

### Chi phí truy vấn

Gọi \(q_j\) là chi phí của lần truy vấn thứ \(j\). Với \(r\) truy vấn:

\[
Q(r)=\sum_{j=1}^{r}q_j.
\]

Một bản tóm tắt có thể cập nhật rất nhanh nhưng truy vấn phải duyệt toàn bộ cấu trúc. Ngược lại, một cấu trúc tốn nhiều công khi cập nhật có thể trả lời truy vấn gần như tức thời.

### Chi phí bộ nhớ

Gọi \(M_t\) là số bit bộ nhớ cần dùng sau khi xử lý \(t\) phần tử. Bộ nhớ cực đại là:

\[
M_{\max}(n)=\max_{0\le t\le n}M_t.
\]

Cần tính cả khóa, bộ đếm, con trỏ, metadata, bộ đệm và trạng thái ngẫu nhiên. Đếm số mục trong cấu trúc mà không nhân với số bit mỗi mục có thể đánh giá thấp bộ nhớ đáng kể.

### Chi phí gộp và truyền trạng thái

Trong hệ thống phân tán, mỗi máy có thể duy trì một bản tóm tắt cục bộ. Sau đó, hệ thống cần gộp các bản tóm tắt hoặc truyền chúng về bộ tổng hợp.

Gọi \(G(k)\) là chi phí gộp các trạng thái có tổng kích thước \(k\), và \(B\) là số bit truyền qua mạng. Chi phí mạng và gộp có thể lớn hơn chi phí cập nhật cục bộ nếu bản tóm tắt không được thiết kế để gộp hiệu quả.

### Tổng chi phí vòng đời

Một cách ghi sổ đơn giản là:

\[
T_{\mathrm{total}}
=
T_{\mathrm{init}}+U(n)+Q(r)+T_{\mathrm{merge}}+T_{\mathrm{output}}.
\]

Tùy ứng dụng, một số thành phần có thể không xuất hiện. Hãy nêu rõ những chi phí nào đã được tính và chi phí nào được bỏ qua.

## 3. Độ phức tạp cập nhật theo từng phần tử

Một thuật toán dòng thường được đánh giá bằng chi phí xử lý mỗi phần tử, nhưng phải nói rõ đó là loại cận nào.

### Cận xấu nhất

Nếu mỗi lần cập nhật tốn không quá \(O(k)\), thì bất kể dữ liệu đến như thế nào, không có một cập nhật riêng lẻ nào vượt cận đó trong mô hình đang xét.

Cận xấu nhất quan trọng khi hệ thống có giới hạn thời gian phản hồi nghiêm ngặt cho từng sự kiện.

### Cận kỳ vọng

Nếu cập nhật sử dụng băm ngẫu nhiên hoặc chọn ngẫu nhiên, chi phí có thể được kỳ vọng \(O(1)\) dưới các giả định về hàm băm hoặc nguồn ngẫu nhiên.

Khi báo cáo cận kỳ vọng, phải nói rõ kỳ vọng lấy theo nguồn ngẫu nhiên nào và liệu đầu vào có thể được chọn thích nghi để khai thác cấu trúc băm hay không.

### Cận khấu hao

Một thao tác riêng lẻ có thể tốn nhiều hơn \(O(1)\), nhưng các thao tác đắt xảy ra hiếm. Nếu tổng chi phí của \(n\) lần cập nhật là \(O(n)\), chi phí khấu hao trung bình là:

\[
\frac{O(n)}{n}=O(1)
\]

trên mỗi phần tử.

Cận khấu hao hữu ích khi cấu trúc định kỳ nén, gộp hoặc loại bỏ nhiều mục cùng lúc. Nó không khẳng định từng sự kiện đều được xử lý trong thời gian hằng số.

### Phân biệt ba loại cận

| Loại cận | Câu hỏi được trả lời |
|---|---|
| Xấu nhất | Một cập nhật đắt nhất có thể tốn bao nhiêu? |
| Kỳ vọng | Chi phí trung bình theo ngẫu nhiên là bao nhiêu? |
| Khấu hao | Tổng chi phí của một chuỗi cập nhật được chặn thế nào? |

Một hệ thống thời gian thực có thể cần cận xấu nhất cho độ trễ từng sự kiện, ngay cả khi tổng chi phí khấu hao rất tốt.

## 4. Sai số của bản tóm tắt

Bản tóm tắt thường không lưu đủ thông tin để trả lời chính xác mọi truy vấn. Ta cần mô tả loại sai số mà thuật toán cho phép.

### Sai số cộng

Một ước lượng \(\widehat q\) có sai số cộng tối đa \(\varepsilon N\) nếu:

\[
|\widehat q-q|\le\varepsilon N,
\]

trong đó \(q\) là giá trị thật, \(N\) thường là số phần tử đã xử lý và \(\varepsilon>0\) là tham số chính xác.

Ví dụ, nếu \(N=1\,000\,000\) và \(\varepsilon=0.01\), sai số cộng tối đa theo định nghĩa này là 10.000.

### Sai số tương đối

Sai số tương đối \(\varepsilon\) thường được viết:

\[
|\widehat q-q|\le\varepsilon |q|.
\]

Nó có ý nghĩa khi \(q\) khác 0 và không quá nhỏ. Nếu \(q=0\), hoặc rất gần 0, sai số tương đối có thể không hữu ích hoặc không xác định.

### Sai số kết hợp

Một số bảo đảm kết hợp sai số cộng và tương đối:

\[
|\widehat q-q|
\le
\varepsilon |q|+\eta N,
\]

với \(\eta\ge0\). Thành phần cộng bảo vệ trường hợp giá trị thật nhỏ; thành phần tương đối kiểm soát sai lệch khi giá trị thật lớn.

### Sai số hạng hoặc sai số thứ hạng

Với truy vấn phân vị, câu trả lời có thể không gần giá trị số học thật nhưng vẫn có thứ hạng gần đúng. Nếu truy vấn phân vị \(p\) trên \(N\) phần tử, bảo đảm hạng \(\varepsilon N\) cho phép trả về một phần tử có hạng nằm trong khoảng:

\[
[pN-\varepsilon N,\;pN+\varepsilon N]
\]

sau khi làm rõ quy ước hạng và làm tròn chỉ số.

Đây là một loại bảo đảm khác với sai số giá trị. Nếu dữ liệu có khoảng cách rất lớn giữa hai giá trị kề nhau, sai số hạng nhỏ không đồng nghĩa sai số số học nhỏ.

## 5. Sai số xác suất và độ tin cậy

Một bản tóm tắt ngẫu nhiên có thể đúng trong một khoảng sai số với xác suất cao, thay vì đúng với mọi lần chạy.

Một dạng bảo đảm phổ biến là:

\[
\Pr\left[
|\widehat q-q|\le\varepsilon N
\right]\ge1-\delta.
\]

Trong đó:

- \(\varepsilon\) điều khiển độ chính xác.
- \(\delta\) là xác suất thất bại.
- \(1-\delta\) là mức tin cậy của bảo đảm.

Giảm \(\varepsilon\) thường đòi hỏi nhiều bộ nhớ hoặc nhiều phép tính hơn. Giảm \(\delta\) thường đòi hỏi thêm mẫu, thêm hàm băm độc lập hoặc thêm bản sao thống kê.

### Sai số và xác suất là hai tham số riêng

Không nên nói “độ chính xác 99%” mà không giải thích:

- 99% là xác suất đạt bảo đảm hay phần trăm giá trị đúng?
- Sai số tối đa là sai số cộng, tương đối hay thứ hạng?
- Bảo đảm áp dụng cho một truy vấn hay đồng thời cho mọi truy vấn?
- Có điều kiện gì về phân phối đầu vào hoặc tính độc lập?

### Nhiều truy vấn

Nếu mỗi truy vấn có xác suất thất bại không quá \(\delta'\), và có \(r\) truy vấn, dùng bất đẳng thức hợp cho ta cận xác suất ít nhất một truy vấn thất bại không quá \(r\delta'\), không cần giả định độc lập.

Muốn xác suất thất bại tổng không quá \(\delta\), một lựa chọn đơn giản là đặt:

\[
\delta'=\frac{\delta}{r}.
\]

Điều này có thể làm tăng bộ nhớ hoặc chi phí của mỗi truy vấn. Nếu số truy vấn không biết trước hoặc rất lớn, cần một bảo đảm đồng thời hoặc một thiết kế phù hợp hơn.

## 6. Đánh đổi giữa bộ nhớ và độ chính xác

Bản tóm tắt nhỏ hơn thường phải bỏ đi nhiều chi tiết. Việc giảm bộ nhớ có thể làm tăng sai số, tăng thời gian cập nhật hoặc làm truy vấn chậm hơn.

Gọi \(m\) là lượng bộ nhớ của bản tóm tắt, \(\varepsilon\) là mức sai số và \(t_u\) là chi phí cập nhật. Một thuật toán có thể tạo ra quan hệ dạng:

\[
m=m(\varepsilon,\delta),\qquad
t_u=t_u(\varepsilon,\delta).
\]

Không có một quan hệ chung áp dụng cho mọi bài toán. Ví dụ:

- Lấy mẫu thường cần số mẫu tăng khi muốn giảm sai số.
- Bộ đếm ứng viên cần nhiều vị trí hơn khi muốn hạ ngưỡng tần suất.
- Sketch xác suất có thể cần nhiều bộ đếm hoặc nhiều hàng băm hơn khi muốn giảm sai số và xác suất thất bại.

### Chọn tham số theo yêu cầu dịch vụ

Giả sử ứng dụng yêu cầu:

- Sai số cộng không quá \(\varepsilon N\).
- Xác suất thất bại không quá \(\delta\).
- Bộ nhớ không vượt \(M\) byte.
- Mỗi phần tử phải được xử lý trong thời gian tối đa \(L\).

Thiết kế phải tìm được tham số sao cho đồng thời thỏa các ràng buộc. Nếu không có cấu hình nào thỏa, cần thay đổi yêu cầu, phần cứng, thuật toán hoặc cách phân vùng dữ liệu.

Không nên chọn \(\varepsilon\) chỉ vì nó là một số nhỏ đẹp. Hãy chuyển yêu cầu nghiệp vụ thành mức sai số có thể chấp nhận, sau đó tính bộ nhớ và chi phí tương ứng.

## 7. Ví dụ: Misra–Gries cho phần tử xuất hiện nhiều

Bài toán tìm phần tử xuất hiện thường xuyên (*frequent items*) là một ví dụ điển hình của bản tóm tắt dòng.

Cho dòng gồm \(N\) phần tử thuộc một miền khóa \(U\). Tần suất thật của khóa \(x\) là:

\[
f_x=\left|\{i:x_i=x\}\right|.
\]

Ta muốn tìm các khóa có tần suất lớn hơn một ngưỡng tỷ lệ của \(N\), nhưng không lưu toàn bộ bảng tần suất.

### Ý tưởng Misra–Gries

Chọn \(k\) bộ đếm. Mỗi bộ đếm giữ một khóa và giá trị đếm dương.

Khi phần tử \(x\) đến:

1. Nếu \(x\) đã có bộ đếm, tăng bộ đếm đó.
2. Nếu \(x\) chưa có và còn vị trí trống, thêm \(x\) với bộ đếm 1.
3. Nếu \(x\) chưa có và mọi vị trí đều bận, giảm tất cả \(k\) bộ đếm đi 1, rồi xóa các bộ đếm bằng 0.

Pseudocode:

~~~text
MISRA-GRIES(stream, k):
    counters = empty map with capacity k

    for each item x in stream:
        if x is in counters:
            counters[x] = counters[x] + 1

        else if counters has fewer than k keys:
            counters[x] = 1

        else:
            for each key y in counters:
                counters[y] = counters[y] - 1
                if counters[y] == 0:
                    remove y

    return counters
~~~

Bản tóm tắt chứa tối đa \(k\) khóa và bộ đếm, bất kể dòng có bao nhiêu phần tử.

### Bảo đảm sai số

Mỗi lần thuật toán giảm toàn bộ \(k\) bộ đếm có thể được xem như loại bỏ một nhóm gồm \(k+1\) lần xuất hiện: một lần xuất hiện mới của khóa chưa được giữ và một đơn vị của mỗi khóa đang được giữ.

Gọi \(D\) là số lần giảm toàn bộ. Các nhóm bị loại bỏ không dùng chung lần xuất hiện, nên:

\[
D\le\frac{N}{k+1}.
\]

Với mọi khóa \(x\), nếu bộ đếm cuối cùng của nó là \(c_x\) (đặt \(c_x=0\) nếu không còn được giữ), ta có:

\[
0\le f_x-c_x\le D\le\frac{N}{k+1}.
\]

Do đó:

- Bộ đếm không vượt tần suất thật.
- Sai số tuyệt đối của mỗi bộ đếm không quá \(N/(k+1)\).
- Mọi khóa có \(f_x>N/(k+1)\) phải còn trong tập ứng viên cuối cùng.

Thuật toán trả về tập ứng viên, không nhất thiết xác định chính xác tần suất của mọi khóa. Nếu cần tần suất chính xác cho các ứng viên, có thể dùng lượt thứ hai hoặc một nguồn dữ liệu bổ sung để đếm lại; trong mô hình một lượt nghiêm ngặt, lượt xác minh đó không được giả định miễn phí.

### Chi phí cập nhật

Nếu tra cứu khóa trong bảng băm có thời gian kỳ vọng \(O(1)\), các trường hợp tăng hoặc thêm bộ đếm có chi phí kỳ vọng \(O(1)\).

Trường hợp phải giảm tất cả bộ đếm tốn \(O(k)\). Tuy nhiên, số lần giảm toàn bộ không quá \(N/(k+1)\), nên tổng chi phí của các lần giảm là:

\[
O(kD)=O\left(\frac{kN}{k+1}\right)=O(N).
\]

Vì vậy, phần chi phí giảm toàn bộ có chi phí khấu hao \(O(1)\) trên mỗi phần tử. Cộng với thao tác bảng băm, cập nhật có chi phí kỳ vọng khấu hao \(O(1)\) theo giả định băm nêu trên.

Cận xấu nhất của một cập nhật riêng lẻ vẫn là \(O(k)\), vì một lần giảm phải duyệt các bộ đếm đang có.

### Bộ nhớ

Mỗi khóa cần khoảng \(\lceil\log_2|U|\rceil\) bit nếu miền khóa có \(|U|\) giá trị và có thể mã hóa trực tiếp. Mỗi bộ đếm không vượt \(N\), nên cần \(O(\log(N+1))\) bit.

Bỏ qua overhead của bảng băm, tổng bộ nhớ là:

\[
O\left(k(\log|U|+\log(N+1))\right)
\]

bit.

Đây là cách biểu diễn rõ hơn so với chỉ nói “\(O(k)\) bộ đếm”, vì mỗi bộ đếm có cả khóa và giá trị.

### Chọn k theo ngưỡng

Nếu cần bảo đảm không bỏ sót khóa có tần suất lớn hơn \(\phi N\), chọn \(k\) sao cho:

\[
\frac{1}{k+1}\le\phi.
\]

Tương đương:

\[
k\ge\frac1\phi-1.
\]

Ví dụ, muốn giữ lại mọi khóa có tần suất lớn hơn 5% tổng dòng, chọn \(k\) đủ lớn để \(1/(k+1)\le0.05\). Cấu trúc này tạo danh sách ứng viên nhỏ hơn nhiều so với việc lưu tần suất của toàn bộ miền khóa.

## 8. Ví dụ: lấy mẫu hồ chứa

Một hệ thống có thể cần một mẫu gồm \(s\) phần tử đại diện cho toàn bộ dòng, trong khi không biết trước tổng số phần tử.

Lấy mẫu hồ chứa (*reservoir sampling*) duy trì một mảng chứa tối đa \(s\) phần tử.

### Thuật toán

- Với \(s\) phần tử đầu tiên, đưa tất cả vào hồ chứa.
- Khi phần tử thứ \(t>s\) đến, chọn ngẫu nhiên một số nguyên \(j\) đều trong \(\{1,\ldots,t\}\).
- Nếu \(j\le s\), thay phần tử thứ \(j\) trong hồ chứa bằng phần tử mới.
- Nếu \(j>s\), bỏ qua phần tử mới.

Pseudocode:

~~~text
RESERVOIR-SAMPLE(stream, s):
    reservoir = empty array
    t = 0

    for each item x in stream:
        t = t + 1

        if t <= s:
            append x to reservoir
        else:
            j = uniform_integer(1, t)
            if j <= s:
                reservoir[j] = x

    return reservoir
~~~

### Bảo đảm mẫu đều

Sau khi xử lý \(t\) phần tử, mỗi phần tử trong \(t\) phần tử đã thấy có xác suất \(s/t\) được nằm trong hồ chứa.

Với một phần tử cũ đã có trong hồ chứa ở thời điểm \(t-1\), xác suất nó không bị thay thế khi phần tử mới đến là:

\[
1-\frac1t.
\]

Nếu xác suất nó có mặt trước đó là \(s/(t-1)\), xác suất nó còn ở lại là:

\[
\frac{s}{t-1}\left(1-\frac1t\right)
=\frac{s}{t}.
\]

Phần tử mới được chọn với xác suất \(s/t\), vì có \(s\) giá trị \(j\) dẫn đến thay thế. Do đó, bất biến được duy trì. Quy tắc xử lý đối xứng theo nhãn phần tử; thuật toán tạo một mẫu không hoàn lại, trong đó mọi tập con gồm \(s\) phần tử của tiền tố hiện tại có xác suất như nhau.

### Chi phí

- Bộ nhớ lưu \(s\) phần tử, khoảng \(O(s)\) mục hoặc \(O(s\log|U|)\) bit nếu mỗi phần tử là một khóa có độ dài cố định theo miền.
- Mỗi phần tử mới cần một phép sinh số ngẫu nhiên và tối đa một lần ghi thay thế.
- Với giả định số ngẫu nhiên trong miền cần thiết được sinh trong thời gian hằng số theo mô hình từ máy, chi phí cập nhật là \(O(1)\) cho mỗi phần tử.
- Xuất mẫu tốn \(O(s)\) thời gian.

Nếu phần tử có độ dài biến thiên, bộ nhớ phải tính theo tổng số bit của các phần tử được giữ, không chỉ theo số lượng phần tử.

### Giới hạn của mẫu

Mẫu đều hữu ích cho ước lượng nhiều thống kê, nhưng sai số của từng thống kê còn phụ thuộc phân phối dữ liệu và số mẫu \(s\). Việc mẫu đều không tự động bảo đảm mọi truy vấn có sai số nhỏ. Cần phân tích riêng phương sai, khoảng tin cậy hoặc cận tập trung cho thống kê cụ thể.

## 9. Bản tóm tắt có thể gộp hay không?

Trong hệ thống phân tán, dữ liệu thường được chia thành nhiều phân vùng. Mỗi phân vùng tạo một bản tóm tắt, sau đó bộ tổng hợp cần kết hợp chúng.

Một bản tóm tắt là **gộp được** (*mergeable*) nếu có phép kết hợp hai trạng thái nhỏ để thu được trạng thái đại diện cho hợp dữ liệu, với bảo đảm cần thiết được giữ lại.

### Ví dụ gộp chính xác

Với phép đếm tổng số phần tử, mỗi phân vùng giữ một bộ đếm. Gộp hai trạng thái bằng phép cộng:

\[
count(A\cup B)=count(A)+count(B)
\]

nếu \(A,B\) là hai phân vùng rời nhau.

Với tổng và số lượng, có thể giữ cặp \((sum,count)\), rồi cộng từng thành phần. Trung bình được tính sau khi gộp:

\[
mean=\frac{sum}{count}.
\]

Không nên lấy trung bình của các trung bình cục bộ nếu kích thước phân vùng khác nhau mà không dùng trọng số.

### Gộp bản tóm tắt gần đúng

Với sketch hoặc cấu trúc ứng viên, phép gộp phải được thiết kế và chứng minh. Không thể giả định rằng nối hai mảng tóm tắt sẽ cho cùng bảo đảm như xử lý toàn bộ dòng một lần.

Một phép gộp có thể:

- Cộng các bộ đếm tương ứng.
- Hợp nhất các ứng viên rồi nén lại.
- Kết hợp các mẫu với trọng số theo kích thước phân vùng.
- Kết hợp các thanh ghi hoặc bucket theo quy tắc riêng của sketch.

### Chi phí gộp

Nếu mỗi bản tóm tắt có \(k\) mục, phép gộp có thể tốn \(O(k)\), \(O(k\log k)\) hoặc chi phí khác tùy cấu trúc. Nếu có \(r\) phân vùng, cần tính cả tổng chi phí truyền và số lần gộp.

Một cây gộp cân bằng có thể giảm độ sâu kết hợp xuống \(O(\log r)\), nhưng tổng công việc gộp vẫn phải được tính. Nếu trạng thái trung gian được truyền qua mạng, số byte truyền cũng là một thành phần chi phí.

## 10. Chi phí duy trì theo kiến trúc triển khai

Cùng một thuật toán tóm tắt có thể có chi phí khác nhau tùy cách triển khai.

### Một luồng xử lý

Một bộ xử lý nhận từng phần tử, cập nhật một trạng thái. Mô hình cơ bản thường tập trung vào:

- Thời gian cập nhật.
- Bộ nhớ cực đại.
- Thời gian truy vấn.
- Chi phí khởi tạo và xuất kết quả.

### Nhiều luồng trên một máy

Có thể chia dòng thành các phần và duy trì trạng thái cục bộ. Nếu mỗi luồng cập nhật chung một cấu trúc, khóa hoặc thao tác nguyên tử có thể gây tranh chấp.

Nếu dùng bản tóm tắt cục bộ, phải trả chi phí gộp sau đó. Việc tăng số luồng không tự động giảm thời gian nếu chi phí đồng bộ và gộp chi phối.

### Nhiều máy

Mỗi máy xử lý một phân vùng. Tổng chi phí gồm:

\[
T_{\mathrm{system}}
=
T_{\mathrm{local}}
+
T_{\mathrm{network}}
+
T_{\mathrm{merge}}
+
T_{\mathrm{query}}.
\]

Bản tóm tắt nhỏ giúp giảm dữ liệu truyền, nhưng nếu kích thước bản tóm tắt tăng theo \(1/\varepsilon\) hoặc \(1/\varepsilon^2\), lựa chọn độ chính xác ảnh hưởng trực tiếp đến băng thông.

### Nút thắt tốc độ dòng

Gọi \(\lambda\) là tốc độ đến, tính bằng phần tử mỗi giây. Nếu một bộ xử lý có thể cập nhật trung bình \(\mu\) phần tử mỗi giây, hệ thống đơn giản cần:

\[
\mu>\lambda
\]

để tránh hàng đợi tăng không giới hạn trong điều kiện ổn định. Nếu \(\mu\) gần \(\lambda\), các đợt cập nhật đắt có thể gây trễ. Khi đó, cận khấu hao tốt chưa chắc đáp ứng độ trễ đuôi hoặc yêu cầu thời gian thực.

## 11. Cửa sổ trượt và phần tử hết hạn

Một số ứng dụng chỉ quan tâm đến dữ liệu gần đây, chẳng hạn 10 phút vừa qua hoặc 1 triệu sự kiện mới nhất. Đây là mô hình cửa sổ trượt (*sliding window*).

Trong dòng chỉ thêm (*insertion-only*), trạng thái thường chỉ cần cập nhật khi có phần tử mới. Trong cửa sổ trượt, dữ liệu cũ hết hạn và phải bị loại khỏi thống kê.

### Vì sao việc hết hạn khó?

Một bản tóm tắt có thể đã nén nhiều phần tử cũ vào một giá trị. Khi một phần tử cụ thể hết hạn, thuật toán không còn biết nó đóng góp bao nhiêu vào trạng thái tổng hợp.

Ví dụ, nếu chỉ giữ tổng của 1 triệu phần tử gần nhất, khi phần tử đầu tiên rời cửa sổ ta cần biết giá trị của nó để trừ khỏi tổng. Nếu không lưu giá trị đó hoặc một thông tin tương đương, không thể cập nhật chính xác.

### Cách xử lý thường gặp

- Chia thời gian thành các bucket và giữ bản tóm tắt theo bucket.
- Lưu thêm hàng đợi các phần tử hoặc metadata cần hết hạn.
- Dùng cấu trúc tóm tắt chuyên biệt cho cửa sổ trượt.
- Chấp nhận sai số ở ranh giới bucket để giảm bộ nhớ và chi phí cập nhật.

### Chi phí cần bổ sung

Với cửa sổ trượt, phân tích phải tính:

- Chi phí thêm phần tử mới.
- Chi phí loại bỏ hoặc hết hạn.
- Chi phí hợp nhất hoặc chia tách bucket.
- Bộ nhớ của metadata thời gian.
- Sai số do làm tròn ranh giới cửa sổ.

Không được dùng nguyên cận của thuật toán insertion-only nếu thuật toán không hỗ trợ xóa hoặc hết hạn.

## 12. Bộ nhớ theo bit và miền khóa

Giả sử bản tóm tắt giữ \(k\) mục. Mỗi mục gồm một khóa và một bộ đếm.

Nếu miền khóa có \(|U|\) giá trị, khóa cần tối thiểu khoảng:

\[
\lceil\log_2|U|\rceil
\]

bit trong một mã hóa cố định. Nếu bộ đếm có thể đạt \(N\), nó cần:

\[
\lceil\log_2(N+1)\rceil
\]

bit.

Vì vậy, phần dữ liệu cốt lõi cần:

\[
O\left(k(\log|U|+\log(N+1))\right)
\]

bit, chưa tính cấu trúc phụ của bảng băm, căn chỉnh bộ nhớ và con trỏ.

### Miền khóa không cố định

Nếu khóa là chuỗi có độ dài thay đổi, chi phí khóa phụ thuộc tổng độ dài ký tự hoặc byte được giữ. Khi đó, biểu thức \(O(k\log|U|)\) có thể không phản ánh đúng dung lượng thực tế.

### Bộ đếm tràn

Nếu bộ đếm có kiểu số cố định nhưng dòng có thể dài hơn giới hạn biểu diễn, bộ đếm có thể tràn. Cần dùng kiểu đủ rộng, bộ đếm bão hòa có chứng minh sai số, hoặc một biểu diễn mở rộng.

Bộ nhớ nhỏ phải đi cùng tính đúng đắn số học. Một thuật toán tóm tắt có cận lý thuyết tốt nhưng bộ đếm tràn trong triển khai sẽ không giữ được bảo đảm.

## 13. Cách đánh giá một thiết kế tóm tắt

Khi so sánh hai cấu trúc, không nên chỉ nhìn vào số byte. Hãy lập bảng gồm các tiêu chí sau:

| Tiêu chí | Câu hỏi |
|---|---|
| Update worst-case | Một phần tử riêng lẻ có thể gây thao tác đắt đến mức nào? |
| Update amortized | Tổng chi phí trên \(N\) phần tử được chặn ra sao? |
| Update expected | Có giả định ngẫu nhiên hoặc băm nào? |
| Query | Trả lời một truy vấn cần bao nhiêu thời gian? |
| Space | Số bit tăng theo \(N,\varepsilon,\delta,|U|\) thế nào? |
| Error | Sai số cộng, tương đối hay thứ hạng? |
| Confidence | Bảo đảm xác suất thất bại là bao nhiêu? |
| Merge | Có gộp được không và tốn bao nhiêu? |
| Window | Có xử lý được phần tử hết hạn không? |
| Throughput | Có đáp ứng tốc độ đến \(\lambda\) không? |

Một cấu trúc phù hợp cho phân tích ngoại tuyến có thể không phù hợp cho hệ thống cần cập nhật trong vài micro giây. Ngược lại, cấu trúc cập nhật rất nhanh có thể trả lời truy vấn chậm hoặc có sai số lớn.

## 14. Ví dụ ngân sách bộ nhớ và lựa chọn tham số

Giả sử một hệ thống theo dõi khóa thường xuyên trong dòng có tối đa \(N=10^9\) phần tử. Miền khóa có tối đa \(2^{32}\) giá trị. Ứng dụng muốn giữ các khóa xuất hiện trên 1% tổng số phần tử.

Dùng Misra–Gries, cần:

\[
\frac{1}{k+1}\le0.01.
\]

Suy ra:

\[
k+1\ge100,\qquad k\ge99.
\]

Chọn \(k=99\) là đủ cho bảo đảm ứng viên: mọi khóa có tần suất lớn hơn 1% phải xuất hiện trong tập ứng viên.

Mỗi khóa cần tối đa 32 bit. Bộ đếm tới \(10^9\) cần khoảng 30 bit vì \(2^{29}<10^9<2^{30}\). Phần dữ liệu cốt lõi có cận xấp xỉ:

\[
99(32+30)=6138\text{ bit}.
\]

Con số này chưa tính metadata, cấu trúc bảng băm, căn chỉnh và overhead triển khai. Nếu khóa thực tế là chuỗi, dung lượng có thể lớn hơn.

### Điều hệ thống nhận được

- Tập ứng viên có tối đa 99 khóa.
- Không bỏ sót khóa có tần suất lớn hơn 1% theo bảo đảm của thuật toán.
- Bộ đếm ứng viên có sai số cộng tối đa \(N/100\).
- Cập nhật có chi phí kỳ vọng khấu hao hằng số dưới giả định bảng băm phù hợp.
- Một cập nhật riêng lẻ có thể cần giảm toàn bộ bộ đếm, tốn \(O(k)\).

### Điều hệ thống chưa nhận được

- Không có danh sách đầy đủ mọi khóa.
- Bộ đếm không phải tần suất chính xác.
- Các khóa gần ngưỡng 1% có thể xuất hiện hoặc không xuất hiện trong tập ứng viên.
- Không có bảo đảm cho cửa sổ trượt nếu chưa bổ sung cơ chế hết hạn.
- Không có bảo đảm độ trễ xấu nhất hằng số cho từng cập nhật.

Ví dụ cho thấy phải diễn đạt kết quả bằng cả khả năng, giới hạn và giả định.

## 15. Tối ưu hóa chi phí duy trì

Một số kỹ thuật có thể giảm chi phí nhưng thường đi kèm đánh đổi.

### Cập nhật theo lô

Thay vì xử lý từng phần tử bằng một lần gọi hàm, gom một lô rồi cập nhật nhiều phần tử liên tiếp. Điều này có thể giảm overhead gọi hàm, cải thiện locality và tận dụng vectorization.

Tuy nhiên, độ trễ cập nhật tăng vì phải chờ đủ lô. Bộ nhớ cần thêm buffer và bản tóm tắt chỉ phản ánh dữ liệu đến sau khi lô được xử lý.

### Nén định kỳ

Có thể giữ nhiều phần nhỏ rồi nén chúng theo đợt. Một lần nén tốn \(O(k)\) hoặc hơn, nhưng nếu số lần nén ít thì tổng chi phí có thể được khấu hao tốt.

Cần chứng minh rằng nén không làm sai lệch vượt mức cho phép và xác định độ trễ của lần nén.

### Dùng cấu trúc dữ liệu phù hợp

Bảng băm thuận tiện cho tra cứu khóa; mảng cố định có thể nhanh hơn khi miền khóa nhỏ; heap phù hợp cho truy vấn cực trị nhưng cập nhật có chi phí logarit. Không có cấu trúc nào tốt nhất cho mọi truy vấn.

### Tách đường nhanh và đường chậm

Phần lớn phần tử có thể được cập nhật bằng một số thao tác hằng số. Trường hợp hiếm nhưng đắt được xử lý ở đường chậm. Cách này có thể cải thiện throughput trung bình, nhưng cần đo riêng độ trễ đuôi và cận xấu nhất.

### Đo trên dữ liệu đại diện

Benchmark cần bao gồm:

- Dòng có phân phối đều và phân phối lệch.
- Khóa lặp lại nhiều và khóa gần như duy nhất.
- Đợt dữ liệu tăng đột biến.
- Kích thước dòng dài và trường hợp gần giới hạn bộ đếm.
- Truy vấn thường xuyên và truy vấn theo lô.

Kết quả đo không thay thế chứng minh sai số hoặc cận độ phức tạp, nhưng giúp phát hiện overhead triển khai và nút thắt thực tế.

## 16. Quy trình phân tích chi phí của một bản tóm tắt

Có thể dùng quy trình sau cho một cấu trúc bất kỳ:

1. **Định nghĩa dòng:** nêu thứ tự phần tử, số lượt đọc và liệu dữ liệu có hết hạn không.
2. **Định nghĩa truy vấn:** xác định đại lượng cần ước lượng và thời điểm truy vấn.
3. **Mô tả trạng thái:** liệt kê khóa, bộ đếm, mẫu, bucket và metadata được giữ.
4. **Viết phép cập nhật:** xác định thao tác cho mỗi loại phần tử.
5. **Tính update cost:** ghi cận xấu nhất, kỳ vọng hoặc khấu hao.
6. **Tính query cost:** xác định truy vấn phải đọc bao nhiêu phần trạng thái.
7. **Tính space in bits:** nhân số mục với số bit mỗi trường và cộng overhead.
8. **Nêu error guarantee:** chọn sai số cộng, tương đối, thứ hạng hoặc loại khác.
9. **Nêu confidence:** ghi xác suất thất bại và phạm vi các truy vấn được bảo vệ.
10. **Xem mergeability:** kiểm tra phép gộp và chi phí truyền.
11. **Xem window semantics:** xác định cách xử lý phần tử hết hạn.
12. **So với tải thực:** kiểm tra throughput, độ trễ và giới hạn bộ nhớ.

### Mẫu báo cáo

“Thuật toán đọc một lượt dòng gồm \(N\) khóa từ miền \(U\). Trạng thái giữ tối đa \(k\) cặp khóa/bộ đếm, dùng \(O(k(\log|U|+\log N))\) bit ngoài overhead bảng băm. Mỗi cập nhật có cận xấu nhất \(O(k)\), nhưng tổng chi phí giảm bộ đếm là \(O(N)\), nên phần giảm có chi phí khấu hao \(O(1)\) mỗi phần tử. Mọi khóa có tần suất lớn hơn \(N/(k+1)\) được giữ trong tập ứng viên; sai số bộ đếm không vượt \(N/(k+1)\).”

Mẫu này làm rõ mô hình, chi phí và bảo đảm thay vì chỉ ghi “bộ nhớ \(O(k)\), cập nhật nhanh”.

## 17. Những lỗi thường gặp

**Chỉ báo cáo bộ nhớ theo số mục.** Cần tính số bit của khóa, bộ đếm và metadata.

**Đồng nhất cập nhật khấu hao với cập nhật xấu nhất.** Một số sự kiện vẫn có thể đắt dù tổng chi phí tuyến tính.

**Bỏ qua chi phí truy vấn.** Bản tóm tắt có thể cập nhật nhanh nhưng truy vấn phải quét toàn bộ trạng thái.

**Nhầm sai số cộng với sai số tương đối.** Hai loại có ý nghĩa khác nhau khi giá trị thật nhỏ hoặc lớn.

**Nói có độ tin cậy mà không nêu \(\delta\).** Xác suất thất bại cần được định lượng và gắn với loại truy vấn.

**Giả định mọi truy vấn cùng được bảo vệ bởi một bảo đảm đơn lẻ.** Nhiều truy vấn có thể cần điều chỉnh xác suất thất bại tổng.

**Coi ứng viên là kết quả chính xác.** Misra–Gries giữ các ứng viên có thể phổ biến; bộ đếm của nó là ước lượng dưới ngưỡng sai số đã nêu.

**Gộp bản tóm tắt bằng cách nối dữ liệu.** Phép gộp phải được định nghĩa và chứng minh giữ bảo đảm.

**Dùng thuật toán insertion-only cho cửa sổ trượt.** Hết hạn phần tử có thể cần thông tin mà bản tóm tắt đã loại bỏ.

**Bỏ qua tốc độ đến của dòng.** Cận tổng tuyến tính không bảo đảm hệ thống theo kịp tải nếu throughput thấp hơn tốc độ đầu vào.

**Đánh giá thời gian chỉ bằng benchmark.** Benchmark không thay thế cận xấu nhất, bảo đảm kỳ vọng hoặc chứng minh sai số.

**Quên chi phí sinh ngẫu nhiên và truyền dữ liệu.** Các thao tác này có thể ảnh hưởng đáng kể đến hệ thống triển khai.

## 18. Bài tập tự kiểm tra

### Bài 1 — Mô hình trạng thái

Sau khi xử lý \(t\) phần tử, thuật toán dòng giữ trạng thái nào và cập nhật ra sao?

**Đáp án:** Giữ \(S_t\), rồi tính \(S_t=\operatorname{Update}(S_{t-1},x_t)\). Truy vấn đọc trạng thái qua \(\operatorname{Query}(S_t)\).

### Bài 2 — Tổng chi phí

Nếu mỗi lần cập nhật tốn \(O(1)\) và có \(N\) phần tử, tổng chi phí cập nhật là bao nhiêu?

**Đáp án:** \(O(N)\), nếu cận áp dụng cho mọi lần cập nhật trong mô hình đã chọn.

### Bài 3 — Cập nhật khấu hao

Một cập nhật riêng lẻ tốn \(O(k)\), nhưng tổng chi phí của \(N\) cập nhật là \(O(N)\). Chi phí khấu hao mỗi phần tử là bao nhiêu?

**Đáp án:** \(O(1)\). Điều này không có nghĩa từng cập nhật đều tốn \(O(1)\).

### Bài 4 — Sai số cộng

Với \(N=500\,000\) và \(\varepsilon=0.02\), sai số cộng \(\varepsilon N\) là bao nhiêu?

**Đáp án:** \(10\,000\).

### Bài 5 — Sai số tương đối

Nếu giá trị thật \(q=0\), bảo đảm sai số tương đối \(|\widehat q-q|\le\varepsilon|q|\) có hữu ích không?

**Đáp án:** Không; vế phải bằng 0 nên chỉ chấp nhận kết quả chính xác tuyệt đối. Cần một bảo đảm cộng hoặc kết hợp nếu muốn xử lý trường hợp giá trị nhỏ.

### Bài 6 — Misra–Gries

Với \(k=9\) bộ đếm, mọi khóa có tần suất lớn hơn tỷ lệ nào chắc chắn còn trong tập ứng viên?

**Đáp án:** Lớn hơn \(1/(k+1)=1/10=10\%\) tổng số phần tử.

### Bài 7 — Misra–Gries và chi phí

Vì sao cập nhật có thể có cận xấu nhất \(O(k)\) nhưng phần giảm bộ đếm có chi phí khấu hao \(O(1)\)?

**Đáp án:** Một lần giảm duyệt tối đa \(k\) bộ đếm, nhưng số lần giảm không quá \(N/(k+1)\), nên tổng chi phí giảm là \(O(N)\).

### Bài 8 — Lấy mẫu hồ chứa

Sau khi xử lý \(t\) phần tử, xác suất một phần tử bất kỳ nằm trong hồ chứa kích thước \(s\) là bao nhiêu?

**Đáp án:** \(s/t\), theo bất biến của thuật toán lấy mẫu hồ chứa.

### Bài 9 — Gộp trạng thái

Có thể nối hai mảng tóm tắt bất kỳ để tạo tóm tắt của hợp hai luồng không?

**Đáp án:** Không. Phải có phép gộp được định nghĩa và chứng minh bảo toàn bảo đảm của cấu trúc.

### Bài 10 — Cửa sổ trượt

Vì sao bản tóm tắt chỉ lưu tổng có thể không đủ để xử lý phần tử hết hạn?

**Đáp án:** Khi phần tử cũ rời cửa sổ, thuật toán cần biết giá trị đóng góp của phần tử đó để trừ đi. Tổng đã nén không chứa thông tin này.

## 19. Tiêu chí hoàn thành bài học

Bạn đã nắm được chi phí duy trì bản tóm tắt dữ liệu khi có thể:

- Mô hình hóa dòng dữ liệu và trạng thái sau mỗi lần cập nhật.
- Tách chi phí cập nhật, truy vấn, bộ nhớ, gộp và xuất kết quả.
- Phân biệt cận cập nhật xấu nhất, kỳ vọng và khấu hao.
- Tính bộ nhớ theo bit của khóa, bộ đếm và metadata.
- Diễn đạt đúng sai số cộng, sai số tương đối và sai số thứ hạng.
- Nêu riêng tham số chính xác \(\varepsilon\) và xác suất thất bại \(\delta\).
- Giải thích bảo đảm ứng viên và sai số của Misra–Gries.
- Phân tích chi phí khấu hao của thao tác giảm bộ đếm.
- Giải thích bất biến xác suất của lấy mẫu hồ chứa.
- Đánh giá chi phí gộp và truyền trạng thái trong hệ thống phân tán.
- Nhận diện chi phí bổ sung khi dữ liệu hết hạn trong cửa sổ trượt.
- Đối chiếu độ phức tạp lý thuyết với throughput và độ trễ của hệ thống.

Một bản tóm tắt tốt phải đồng thời đáp ứng ngân sách bộ nhớ, tốc độ cập nhật và chất lượng câu trả lời. Khi phân tích, hãy nêu rõ trạng thái được giữ, chi phí của từng thao tác, sai số được bảo đảm và xác suất thất bại. Sau đó mới đánh giá liệu cấu trúc đó có thể theo kịp tốc độ dòng và đáp ứng truy vấn trong môi trường triển khai hay không.
