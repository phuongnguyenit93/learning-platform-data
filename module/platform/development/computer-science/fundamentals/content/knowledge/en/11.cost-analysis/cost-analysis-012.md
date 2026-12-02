# Vì sao số đo thời gian chạy không thay thế được phân tích độ phức tạp

Một nhóm lập trình thử hai cách tìm dữ liệu. Với 1.000 phần tử, cách A mất 2 mili giây, còn cách B mất 5 mili giây. Họ kết luận “A hiệu quả hơn B, không cần phân tích thêm”. Một tuần sau, khi dữ liệu tăng lên một triệu phần tử, A trở nên rất chậm còn B vẫn đáp ứng được yêu cầu. Điều gì đã xảy ra?

**Thời gian chạy đo được** và **độ phức tạp thuật toán** trả lời **hai câu hỏi khác nhau**. Thời gian đo cho biết chương trình đã chạy mất bao lâu **trong điều kiện thử nghiệm cụ thể**. Phân tích độ phức tạp mô tả **mức tài nguyên tăng theo kích thước đầu vào**, dựa trên cấu trúc thuật toán và một mô hình chi phí được nêu rõ. Không thể thay thế lập luận tổng quát bằng một vài số đo, cũng không thể dùng Big-O một mình để dự đoán chính xác số mili giây trong hệ thống thật.

Bài học thuộc phần **Phân tích chi phí** của nền tảng khoa học máy tính. Nó kết nối cách mô hình hóa bài toán, logic chứng minh, thuật toán, cấu trúc dữ liệu và độ phức tạp với việc chương trình vận hành trên CPU, bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thời gian thực nghiệm**, **hàm chi phí** và **bậc tăng trưởng tiệm cận**.
2. Giải thích vì sao một vài lần đo không chứng minh được Big-O, Θ hoặc trường hợp xấu nhất.
3. Xác định đúng **kích thước đầu vào**, **thao tác cơ bản**, **mô hình chi phí** và **loại trường hợp** đang xét.
4. Phân tích vòng lặp, các vòng lặp lồng nhau và tìm kiếm để suy ra giới hạn tăng trưởng.
5. Thiết kế phép đo có kiểm soát, phát hiện các tác động từ dữ liệu mẫu, cache, JIT, bộ gom rác, hệ điều hành và I/O.
6. Phân biệt thời gian xử lý thuật toán với độ trễ đầu-cuối của ứng dụng.
7. Kết hợp chứng minh độ phức tạp, đo thời gian, đo bộ nhớ và đánh giá yêu cầu nghiệp vụ để chọn phương án thực tế.

## 1. Hai loại câu hỏi: “chạy bao lâu?” và “tăng như thế nào?”

Giả sử một hàm tính tổng danh sách `numbers`. Ta có thể hỏi:

**Câu hỏi thực nghiệm:** “Với 100.000 phần tử, trên máy X, lúc Y, chạy phiên bản Python Z thì mất bao nhiêu mili giây?”

**Câu hỏi phân tích:** “Với n phần tử, thuật toán thực hiện bao nhiêu phép cộng và dùng bao nhiêu bộ nhớ phụ khi n tăng?”

| Tiêu chí | Đo thời gian chạy (*benchmark*) | Phân tích độ phức tạp |
| --- | --- | --- |
| Đối tượng | Một triển khai chạy trong một môi trường | Thuật toán theo một mô hình tính toán |
| Đầu vào | Bộ dữ liệu, kích thước và phân bố đã chọn | Một lớp đầu vào với tham số kích thước |
| Kết quả | Thời gian thực đo, phân bố độ trễ, mức sử dụng tài nguyên | Hàm chi phí hoặc chặn như O(n), Θ(n log n) |
| Phụ thuộc phần cứng | Rất lớn | Được trừu tượng hóa theo mô hình |
| Khẳng định về mọi đầu vào | Không suy ra chỉ từ số lần đo hữu hạn | Có thể chứng minh theo giả thiết |
| Giá trị thực tế | Biết đáp ứng mục tiêu vận hành hay không | Dự đoán khả năng mở rộng và giới hạn tăng trưởng |

Hai phương pháp **bổ sung** chứ không loại trừ nhau. Một thiết kế tốt thường bắt đầu bằng **định nghĩa vấn đề và phân tích**, sau đó **đo** để kiểm tra hằng số, hành vi phần cứng, độ trễ và giới hạn vận hành.

### 1.1. Ví dụ một vòng duyệt

~~~python
def sum_values(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
~~~

Với danh sách n phần tử, vòng lặp chạy n lần và thực hiện n phép cộng vào `total`. Theo mô hình mỗi phép cộng số nguyên cố định có chi phí hằng số:

\[
T(n)=a n+b,\qquad a,b>0.
\]

Vì vậy **thời gian theo số thao tác là Θ(n)**. Nhưng không thể suy ra từ đây rằng chạy n = 100.000 phần tử sẽ mất **chính xác 1 ms, 10 ms hay 100 ms**.

Trong Python, số nguyên có thể có số bit tùy ý; nếu các phần tử chứa những số cực lớn, bản thân phép cộng cũng không còn là thao tác có chi phí hằng số theo độ dài bit. Đó là lý do mọi phát biểu độ phức tạp cần gắn với một **mô hình chi phí**.

## 2. Tại sao một số đo duy nhất không đủ?

Một lần đo chịu tác động của nhiều yếu tố không thuộc thuật toán:

- CPU có thể chạy ở xung nhịp khác nhau vì tiết kiệm năng lượng hoặc nhiệt độ.
- Hệ điều hành có thể tạm ngừng tiến trình để chạy tác vụ khác.
- Dữ liệu có thể ở cache CPU, RAM, hoặc cần được đọc từ đĩa.
- Runtime có thể nạp thư viện, biên dịch JIT, cấp phát bộ nhớ hoặc gom rác.
- Trình thông dịch, trình biên dịch và mức tối ưu có thể khác giữa các phiên bản.
- Dữ liệu mẫu có thể vô tình đi vào **nhánh nhanh nhất**, không đại diện trường hợp xấu nhất.
- Đầu vào quá nhỏ khiến chi phí gọi hàm hoặc đồng hồ đo lớn hơn phần cần đánh giá.

Giả sử đo một hàm ba lần được 2,1 ms, 4,8 ms và 2,0 ms. Nếu chỉ lấy lần đầu, ta có thể kết luận khác với lấy lần thứ hai; nhưng cả ba chưa mô tả **cơ chế tăng trưởng theo n**.

**Kết luận đúng từ một phép đo:** “Trong lần chạy đã quan sát, với đầu vào và cấu hình này, thời gian là x.”

**Kết luận chưa được chứng minh:** “Thuật toán này có độ phức tạp O(n)” hoặc “luôn nhanh hơn thuật toán khác trên mọi dữ liệu”.

### 2.1. Thời gian đo được không có tính tổng quát tự động

Khi nói một thuật toán có thời gian **O(n²) trong trường hợp xấu nhất**, ta khẳng định một **giới hạn toán học** cho cả một họ đầu vào đủ lớn trong mô hình đã chọn. Muốn chứng minh, phải xem xét cấu trúc thuật toán hoặc đưa ra một lập luận tương đương, không chỉ chạy thử vài bộ dữ liệu.

Benchmark là quan sát **hữu hạn**. Một đầu vào chưa thử vẫn có thể kích hoạt một nhánh tốn kém, xảy ra va chạm băm bất lợi hoặc khiến thuật toán quay lại bước tìm kiếm nhiều lần.

## 3. Phân tích tiệm cận: điều gì thực sự được khẳng định?

Gọi \(T(n)\) là số thao tác (hoặc một đại lượng chi phí) của thuật toán với đầu vào kích thước n theo loại trường hợp đang xét.

### 3.1. Big-O là chặn trên

\[
T(n)=O(g(n))
\]

nếu có hằng số \(c>0\) và \(n_0\) sao cho, với mọi \(n\ge n_0\):

\[
0\le T(n)\le c\,g(n).
\]

Tức là từ một kích thước đủ lớn trở đi, T không tăng nhanh hơn một hằng số nhân g.

### 3.2. Big-Omega là chặn dưới

\[
T(n)=\Omega(g(n))
\]

nếu tồn tại \(c>0,n_0\) sao cho \(T(n)\ge c\,g(n)\) với mọi \(n\ge n_0\).

### 3.3. Big-Theta là chặn chặt

\[
T(n)=\Theta(g(n))
\]

khi **đồng thời** có chặn trên O(g) và chặn dưới Ω(g). Với \(T(n)=3n+7\):

- \(\Theta(n)\) diễn tả đúng bậc tăng trưởng.
- \(O(n)\) là một chặn trên đúng.
- \(O(n^2)\) cũng là chặn trên đúng nhưng **lỏng hơn**.
- Không thể lấy một con số mili giây để suy ra các chặn này.

**Big-O không có nghĩa mặc định “trường hợp xấu nhất”.** Ta có thể lấy hàm thời gian xấu nhất, trung bình hoặc tốt nhất rồi nói hàm ấy thuộc O, Θ hay Ω. Cần nêu rõ cả **loại trường hợp** lẫn **loại chặn**.

### 3.4. Tại sao hằng số bị bỏ qua?

Trong phân tích tiệm cận, \(100n+5\) và \(n+5\) đều thuộc Θ(n), dù hàm thứ nhất có thể làm nhiều công việc hơn rất nhiều cho cùng n.

Việc bỏ hằng số nhằm so sánh **mức tăng trưởng** khi n lớn, chứ không tuyên bố hằng số vô nghĩa khi chạy thật. Trong một sản phẩm có n bị giới hạn ở vài trăm, hằng số có thể quyết định phương án nên chọn.

## 4. Một thuật toán bậc tốt hơn vẫn có thể chậm hơn ở đầu vào nhỏ

Giả sử hai phương án có chi phí minh họa:

\[
T_A(n)=100n,\qquad T_B(n)=n^2.
\]

Phương án A có bậc Θ(n), phương án B có bậc Θ(n²). Nhưng:

| n | A: 100n | B: n² | Phương án ít thao tác hơn |
| ---: | ---: | ---: | --- |
| 10 | 1.000 | 100 | B |
| 50 | 5.000 | 2.500 | B |
| 100 | 10.000 | 10.000 | Bằng nhau |
| 200 | 20.000 | 40.000 | A |
| 1.000 | 100.000 | 1.000.000 | A |
| 10.000 | 1.000.000 | 100.000.000 | A |

**Điểm giao** trong mô hình này là \(n=100\): khi n nhỏ, thuật toán bậc hai có hằng số thấp hơn có thể làm ít việc hơn; khi n lớn, thuật toán tuyến tính vượt trội.

Các số trên chỉ là **hàm chi phí giả định**, không phải benchmark của chương trình thật. Chúng minh họa vì sao hai kết luận sau có thể **đồng thời đúng**:

1. B nhanh hơn A với các đầu vào nhỏ đang được thử.
2. A có bậc tăng trưởng tốt hơn và sẽ ít thao tác hơn B khi n đủ lớn.

### 4.1. Đồ thị so sánh cách tăng

~~~mermaid
flowchart LR
    A["Chọn thuật toán"] --> B["Phân tích bậc tăng trưởng"]
    A --> C["Đo chi phí thực tế theo n"]
    B --> D["Biết xu hướng khi n tăng"]
    C --> E["Biết hằng số, ngưỡng, tác động phần cứng"]
    D --> F["Quyết định theo yêu cầu đầu vào và tài nguyên"]
    E --> F
~~~

**Không nên chọn thuật toán chỉ theo ký hiệu Big-O**, nhưng cũng **không được bỏ qua Big-O** chỉ vì vài benchmark đầu cho kết quả đẹp.

## 5. Kích thước đầu vào phải được định nghĩa đúng

Ký hiệu n không tự giải thích nó đại diện cho điều gì. Ví dụ:

| Bài toán | Kích thước đầu vào phù hợp |
| --- | --- |
| Tìm trong danh sách | \(n\): số phần tử |
| So sánh hai danh sách độc lập | \(n,m\): số phần tử của mỗi danh sách |
| Duyệt đồ thị | \(V\): số đỉnh; \(E\): số cạnh |
| Tìm mẫu trong văn bản | \(n\): độ dài văn bản; \(m\): độ dài mẫu |
| Xử lý số nguyên lớn | \(b\): số bit của số nguyên |
| Truy vấn cơ sở dữ liệu | \(n\): số hàng; còn có chỉ mục và số khối cần đọc |

Nếu một chương trình gồm hai vòng `for` nối tiếp, lần lượt duyệt n và m phần tử, số thao tác có dạng \(\Theta(n+m)\). Nếu vòng duyệt m nằm **bên trong** vòng duyệt n, tổng có thể là \(\Theta(nm)\) với thao tác mỗi lượt hằng số.

### 5.1. Một số nguyên N không đồng nghĩa với đầu vào dài N

Giả sử chương trình nhận số nguyên N viết dưới dạng nhị phân:

~~~python
def count_to_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    count = 0
    for _ in range(n):
        count += 1
    return count
~~~

Số vòng là Θ(N) theo **giá trị N**. Nhưng cách biểu diễn N dương chỉ cần \(b=\lfloor\log_2N\rfloor+1\) bit. Khi \(N\) có thể tới gần \(2^b\), số bước là **hàm mũ theo b**.

Không thể khẳng định “thuật toán đa thức theo kích thước đầu vào” chỉ vì có biểu thức O(N), khi kích thước thực tế của biểu diễn chỉ khoảng \(\log_2 N\).

### 5.2. Mô hình phép toán phải nhất quán

Phép so sánh hai chuỗi dài m ký tự có thể cần O(m) thao tác ký tự trong trường hợp xấu nhất, chứ không hẳn O(1). Nếu một thuật toán so sánh n cặp chuỗi độ dài tối đa m, chi phí có thể lên tới O(nm) theo mô hình duyệt ký tự.

Đo thời gian trên các chuỗi ngắn sẽ khó bộc lộ phụ thuộc vào m. Vì thế muốn đánh giá khả năng mở rộng, cần thay đổi **cả những chiều dữ liệu có thể làm chi phí tăng**, không chỉ tổng số bản ghi.

## 6. Đếm phép toán để suy ra bậc tăng trưởng

Với đoạn mã đã biết, hãy làm ba bước:

1. **Chọn thao tác cốt lõi** và xác định chi phí theo mô hình.
2. **Đếm số lần thực hiện** theo kích thước đầu vào.
3. **Lập hàm và rút gọn tiệm cận**; sau đó mới đo thực nghiệm để đánh giá triển khai.

### 6.1. Một vòng lặp: tuyến tính

~~~python
def count_positive(values: list[int]) -> int:
    count = 0
    for x in values:
        if x > 0:
            count += 1
    return count
~~~

Với n phần tử, phép kiểm tra `x > 0` thực hiện **n lần**. Số lần tăng biến `count` tùy dữ liệu, từ 0 tới n, nhưng tổng công việc vẫn có chặn trên O(n) và chặn dưới Ω(n) vì cần kiểm tra mọi phần tử để đếm chính xác.

Trong mô hình mỗi kiểm tra hằng số, **trường hợp xấu nhất và cả trường hợp tốt nhất theo số lần kiểm tra đều Θ(n)**. Thời gian thực nghiệm có thể khác giữa các bộ dữ liệu vì việc tăng biến, nhánh CPU và bộ nhớ đệm, dù bậc không đổi.

### 6.2. Hai vòng lặp lồng nhau: bậc hai

~~~python
def count_equal_pairs(values: list[int]) -> int:
    count = 0
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                count += 1
    return count
~~~

Vòng trong chạy lần lượt \(n-1,n-2,\ldots,1,0\) lượt. Tổng số phép so sánh cặp bằng:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Đây là lập luận có thể áp dụng cho **mọi danh sách n phần tử** dưới mô hình so sánh hằng số, không cần đo 10.000 danh sách để suy ra bậc.

### 6.3. Hai vòng lặp nối tiếp: cộng, không nhân

~~~python
def total_two_lists(a: list[int], b: list[int]) -> int:
    result = 0
    for x in a:
        result += x
    for y in b:
        result += y
    return result
~~~

Nếu a có n phần tử và b có m phần tử, số lượt cập nhật bằng n + m, nên \(\Theta(n+m)\), không phải \(\Theta(nm)\).

**Quy tắc tổng quát:** đếm thao tác theo cấu trúc thật. Không suy ra độ phức tạp chỉ bằng cách nhìn thấy bao nhiêu dòng mã hoặc bao nhiêu từ khóa `for`.

## 7. Trường hợp tốt nhất, xấu nhất và trung bình không giống nhau

Xét tìm kiếm tuyến tính:

~~~python
def contains_linear(values: list[int], target: int) -> bool:
    for value in values:
        if value == target:
            return True
    return False
~~~

| Cấu hình dữ liệu | Số phép so sánh | Bậc chi phí |
| --- | ---: | --- |
| Target ở phần tử đầu tiên | 1 | Θ(1) tốt nhất, khi n ≥ 1 |
| Target ở phần tử cuối | n | Θ(n) |
| Target không xuất hiện | n | Θ(n) xấu nhất |
| Target chắc chắn xuất hiện, vị trí phân bố đều | Trung bình \((n+1)/2\) | Θ(n) theo phân phối đó |

Nếu đo với target **luôn ở đầu danh sách**, thời gian có thể gần như hằng số khi n tăng. Không thể từ đó kết luận **trường hợp xấu nhất O(1)**; một phần tử cần tìm ở cuối vẫn buộc thuật toán kiểm tra cả n giá trị.

### 7.1. Trường hợp trung bình phải có phân phối

Để nói “thời gian trung bình”, cần xác định:

- Các đầu vào có được chọn ngẫu nhiên không?
- Target có luôn tồn tại không?
- Nếu tồn tại, vị trí có được phân bố đều không?
- Mức trùng lặp, thứ tự sắp xếp và độ dài khóa như thế nào?

Hai tập dữ liệu cùng kích thước n vẫn có thể tạo thời gian khác đáng kể. **Trung bình theo bộ dữ liệu thử** không nhất thiết là trung bình theo phân phối dữ liệu của sản phẩm.

### 7.2. Khấu hao cũng không phải trung bình thực nghiệm

**Phân tích khấu hao** (*amortized analysis*) xét chi phí của một **chuỗi thao tác**, không cần giả định các thao tác được chọn ngẫu nhiên.

Ví dụ mảng động tăng gấp đôi sức chứa khi đầy. Một lần thêm phần tử có thể tốn O(n) do phải sao chép mảng, nhưng trong n lần thêm, tổng số phần tử phải sao chép bị chặn bởi một cấp số nhân có tổng O(n), nên **chi phí khấu hao mỗi lần thêm là O(1)**.

Nếu benchmark chỉ lần thêm phần tử ở thời điểm mảng **vừa đầy**, kết quả có thể chậm khác thường. Nếu chỉ đo những lần chưa cần mở rộng, kết quả lại quá lạc quan. **Lý thuyết khấu hao** giải thích cả hai hiện tượng mà không cần giả định một phép đo đơn lẻ đại diện mọi lần thêm.

## 8. Vì sao nhân đôi kích thước không chứng minh được Big-O?

Một phép thử phổ biến là chạy với n rồi với 2n và xét tỷ số:

\[
R(n)=\frac{T(2n)}{T(n)}.
\]

Với những hàm chi phí lý tưởng và n đủ lớn:

| Hàm chi phí giả định | Tỷ số \(T(2n)/T(n)\) |
| --- | --- |
| \(T(n)=c\), c > 0 | 1 |
| \(T(n)=n\) | 2 |
| \(T(n)=n\log_2 n\) | \(2(\log_2 n+1)/\log_2 n\), tiến dần đến 2 |
| \(T(n)=n^2\) | 4 |
| \(T(n)=n^3\) | 8 |
| \(T(n)=2^n\) | \(2^n\), tăng mạnh theo n |

Tỷ số có thể gợi ý **xu hướng**, nhưng chưa phải chứng minh. Tại n nhỏ, hằng số, việc khởi động runtime và cấp phát có thể chi phối. Tại n lớn, chương trình có thể vượt cache hoặc dùng bộ nhớ ảo, khiến tỷ số thay đổi đột ngột.

### 8.1. Các hàm khác bậc vẫn có tỷ số gần nhau

Đối với \(T(n)=n\log_2 n\), khi n lớn, tỷ số tiến dần tới 2. Vì vậy một thuật toán \(\Theta(n\log n)\) có thể trông gần tuyến tính trên khoảng n được đo.

Ngược lại, \(T(n)=n^2+10^9\) có thể có tỷ số gần 1 ở kích thước nhỏ vì hằng số quá lớn, dù về tiệm cận vẫn là Θ(n²).

### 8.2. Hữu hạn mẫu không xác định được quy luật trên vô hạn n

Giả sử đã đo chính xác chi phí tại n = 100, 200, 400, 800. Có vô số hàm khác nhau trùng nhau ở **bốn điểm ấy** nhưng phân kỳ rất khác khi n lớn. Các phép đo không thể tự bảo đảm một chặn tiệm cận cho **mọi n ≥ n0**.

Muốn chứng minh độ phức tạp, phải đưa vào **cấu trúc thuật toán**, giả định về phép toán và lập luận toán học. Đo thực nghiệm chỉ bổ sung bằng chứng trên miền giá trị đã thử.

## 9. Vì sao hai triển khai cùng Big-O vẫn có thời gian khác nhau?

Hai thuật toán đều Θ(n) không có nghĩa chúng chạy cùng tốc độ.

Ví dụ, khi cộng n số, một chương trình có thể:

- Duyệt một mảng số liên tục trong RAM.
- Duyệt danh sách liên kết với nhiều phép truy cập con trỏ.
- Đọc từng giá trị qua API mạng.
- Chuyển đổi chuỗi văn bản thành số trước khi cộng.

Trong mô hình trừu tượng, mỗi phần tử có thể được “xử lý một lần”. Nhưng ở hệ thống thật:

1. **Tính cục bộ bộ nhớ (*locality*)**: truy cập liên tiếp thường hưởng lợi từ cache CPU.
2. **Cấp phát và thu gom**: đối tượng tạo mới gây chi phí allocator và garbage collector.
3. **Cách biểu diễn dữ liệu**: số nguyên, chuỗi, object và cấu trúc nén có chi phí khác.
4. **Tối ưu trình biên dịch**: vectorization, bỏ mã thừa, nội tuyến hàm hoặc JIT ảnh hưởng tốc độ.
5. **Chi phí lời gọi**: một triệu lần gọi hàm có thể tốn hơn một vòng lặp tối ưu.
6. **Hệ điều hành**: chuyển ngữ cảnh, phân trang bộ nhớ và tác vụ khác có thể làm chậm.

### 9.1. Ví dụ minh họa, không phải số đo thật

Giả sử có hai vòng duyệt đều Θ(n):

\[
T_A(n)=5n,\qquad T_B(n)=50n.
\]

B nhanh hơn hay chậm hơn trong triển khai thực tế **không thể xác định** chỉ từ ký hiệu Θ(n). Hai hằng số này là **số thao tác giả định theo một mô hình**, còn thời gian thực tế của mỗi thao tác có thể không giống nhau.

Mục tiêu của Big-O là nói về **tăng trưởng**, còn benchmark giúp đánh giá **hằng số và chi phí nền tảng** trong môi trường đích.

## 10. Cấu trúc dữ liệu và hành vi đầu vào có thể làm đổi bậc

Không chỉ phần cứng, **lựa chọn cấu trúc dữ liệu** cũng ảnh hưởng số thao tác.

### 10.1. Tìm mã định danh: duyệt danh sách hay dùng tập băm?

~~~python
def contains_by_scan(ids: list[str], target: str) -> bool:
    for item in ids:
        if item == target:
            return True
    return False


def contains_with_index(id_set: set[str], target: str) -> bool:
    return target in id_set
~~~

Với n mã định danh độ dài giới hạn:

- Quét danh sách có **O(n)** lần so sánh ở trường hợp xấu nhất.
- Tra cứu trong `set` thường có thời gian **O(1) kỳ vọng/trung bình** trong mô hình băm phù hợp, nhưng **không bảo đảm O(1) xấu nhất trong mọi tình huống**.
- Xây `set(ids)` trước khi tra cứu cần thời gian **O(n) kỳ vọng** và bộ nhớ phụ **O(n)** theo số mã phân biệt.

Nếu benchmark **chỉ** đo biểu thức `target in id_set` nhưng lại so với **toàn bộ** thời gian xây danh sách rồi quét, đó là so sánh hai phạm vi khác nhau.

Nếu cần **một** truy vấn trên dữ liệu nhỏ, quét danh sách có thể hợp lý. Nếu cần **hàng chục nghìn** truy vấn trên dữ liệu ít thay đổi, chi phí xây chỉ mục có thể được bù đắp.

### 10.2. Va chạm băm và dữ liệu bất lợi

Thời gian trung bình của bảng băm phụ thuộc cách băm, phân bố khóa, tỷ lệ tải và cách xử lý va chạm. Nếu các khóa gây nhiều va chạm, thao tác có thể tốn hơn dự đoán trung bình.

Một benchmark dùng khóa ngẫu nhiên đẹp không chứng minh hiệu năng của bảng băm trên mọi khóa, đặc biệt khi đầu vào có thể do bên ngoài cung cấp.

### 10.3. Sắp xếp có tính thích nghi

Một số thuật toán sắp xếp tận dụng cấu trúc có sẵn trong dữ liệu, chẳng hạn đoạn đã có thứ tự. Đo trên dữ liệu **gần như sắp xếp** có thể cho kết quả khác xa đo trên dữ liệu đảo ngược hoặc phân bố trùng lặp cao.

Không nên gán một bậc duy nhất cho “mọi thuật toán sắp xếp” hoặc suy trường hợp xấu nhất từ dữ liệu có cấu trúc thuận lợi.

## 11. Thời gian không phải tài nguyên duy nhất

Một thuật toán chạy nhanh có thể trả giá bằng **RAM**, **I/O**, lượng dữ liệu truyền hoặc chi phí chuẩn bị.

| Phương án | Thời gian dự kiến theo mô hình | Bộ nhớ phụ hoặc đầu ra | Đánh đổi |
| --- | --- | --- | --- |
| Đếm số phần tử thỏa điều kiện | O(n) | O(1) | Không lưu danh sách kết quả |
| Lọc và trả toàn bộ k phần tử | O(n) | O(k) nếu tính danh sách đầu ra | Cần giữ k kết quả |
| Kiểm tra trùng bằng hai vòng lặp | O(n²) xấu nhất | O(1) | Chậm khi n lớn |
| Kiểm tra trùng bằng `set` | O(n) kỳ vọng | O(n) | Tốn RAM để tra cứu nhanh |
| Duyệt đồ thị BFS bằng danh sách kề | O(V + E) | O(V) ngoài đồ thị | Queue và visited |
| Merge sort trên mảng phổ biến | O(n log n) | O(n) trong triển khai dùng mảng phụ | Đổi bộ nhớ lấy cách gộp hiệu quả |

### 11.1. Bộ nhớ phụ không phải tổng RAM

**Bộ nhớ phụ (auxiliary space)** thường không bao gồm đầu vào đã được cung cấp và có thể được báo tách khỏi bộ nhớ đầu ra.

Ví dụ:

~~~python
def count_passed(scores):
    count = 0
    for score in scores:
        if score >= 80:
            count += 1
    return count
~~~

Hàm chỉ dùng một bộ đếm, nên **O(1) bộ nhớ phụ** theo mô hình thao tác trên số có kích thước cố định. Nhưng nếu `scores` là danh sách n số đang nằm trong RAM, tổng bộ nhớ của cả chương trình vẫn phụ thuộc n.

Nói “O(1) bộ nhớ” mà không chỉ rõ **bộ nhớ nào** có thể gây hiểu nhầm, đặc biệt khi đánh giá ứng dụng có giới hạn RAM.

### 11.2. Đệ quy cũng có chi phí stack

~~~python
def recursive_sum(values, index=0):
    if index == len(values):
        return 0
    return values[index] + recursive_sum(values, index + 1)
~~~

Với n phần tử, phiên bản này tạo độ sâu lời gọi O(n) nên cần **O(n) bộ nhớ ngăn xếp** theo mô hình mỗi frame có kích thước hằng số. Trong khi đó, một vòng `for` dùng biến tích lũy có thể chỉ dùng O(1) bộ nhớ phụ.

Nếu thử với n rất nhỏ, chênh lệch RAM có thể chưa rõ. Với n lớn, phiên bản đệ quy Python còn có thể **vượt giới hạn đệ quy** trước khi hoàn tất. Không thể dùng thời gian đo trên n = 10 để kết luận triển khai sẽ ổn ở n = 1.000.000.

## 12. Cùng đầu vào n nhưng khác phân bố dữ liệu

Kích thước n là cần thiết nhưng không luôn đủ để đặc tả hành vi chi phí. Một hàm có thể phụ thuộc thêm vào:

- Số phần tử trùng nhau.
- Vị trí phần tử cần tìm.
- Mức độ dữ liệu đã sắp xếp.
- Độ dài trung bình/tối đa của chuỗi.
- Số cạnh trong đồ thị.
- Tỷ lệ bản ghi được lọc.
- Tỷ lệ cache hit hoặc số lần cần truy cập I/O.

### 12.1. Ví dụ tìm phần tử trùng

~~~python
def has_duplicate_quadratic(values: list[int]) -> bool:
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                return True
    return False
~~~

Nếu hai phần tử đầu tiên bằng nhau, hàm kết thúc sau một phép so sánh cặp. Nếu tất cả phần tử khác nhau, nó xét đúng \(n(n-1)/2\) cặp.

Một benchmark chỉ dùng danh sách dạng `[1,1,2,3,...]` có thể khiến thuật toán bậc hai **trông như O(1)**. Nhưng trường hợp xấu nhất vẫn **Θ(n²)**.

### 12.2. Phân phối đầu vào của sản phẩm

Trong hệ thống học tập, đa số bài nộp có thể ngắn, nhưng vẫn tồn tại bài rất dài; trong hệ thống mạng, phần lớn gói nhỏ nhưng một số yêu cầu tạo payload lớn. Cần phân tích **miền dữ liệu được chấp nhận**, không chỉ những ví dụ thường gặp.

Nếu có thể **chứng minh** n luôn dưới một ngưỡng nhỏ do quy tắc nghiệp vụ, thuật toán bậc cao có thể vẫn đáp ứng. Nếu ngưỡng chưa được bảo đảm, quyết định dựa trên benchmark nhỏ là rủi ro.

## 13. Đo thời gian thế nào để có ý nghĩa?

Đo đúng không biến benchmark thành chứng minh độ phức tạp; nó giúp kết quả **đáng tin và có khả năng tái hiện hơn**.

### 13.1. Xác định phạm vi cần đo trước

Cần quyết định:

- Đo **riêng thuật toán**, hay đo toàn bộ quá trình đọc dữ liệu → tính → ghi kết quả?
- Có tính chi phí **xây chỉ mục**, **sắp xếp**, **tải tệp** hoặc **khởi tạo kết nối** không?
- Mục tiêu là **throughput** (số yêu cầu mỗi giây), **latency** của một yêu cầu, hay **thời gian xử lý một lô**?
- Có cần đo **thời gian CPU**, **thời gian trôi qua theo đồng hồ** hay cả hai?
- Dữ liệu có được cấp phát và tạo mới trong phần đo không?

Nếu hai phương án thực hiện các công đoạn khác nhau, phải so sánh **cùng một hợp đồng đầu vào–đầu ra** và **cùng phạm vi chi phí**.

### 13.2. Phương pháp đo có kiểm soát

Một quy trình thực nghiệm tối thiểu:

1. Cố định phiên bản chương trình và cấu hình máy thử.
2. Tạo dữ liệu kiểm thử có tính đại diện; lưu seed nếu dùng sinh giả ngẫu nhiên.
3. Kiểm tra hai hàm cho **kết quả tương đương** trước khi so tốc độ.
4. Làm nóng (*warm-up*) nếu môi trường có JIT, cache hoặc cấp phát lần đầu đáng kể.
5. Đo nhiều lần ở **nhiều kích thước đầu vào**.
6. Lưu **trung vị**, khoảng phân tán, số lần đo và điều kiện máy; tránh chỉ báo một lần nhanh nhất.
7. Lặp cho **những kiểu dữ liệu khác nhau**: thuận lợi, bất lợi, ngẫu nhiên hoặc theo phân bố vận hành.
8. Đo thêm bộ nhớ cực đại/I/O nếu đó là ràng buộc quan trọng.

### 13.3. Ví dụ Python với `timeit`

Đoạn mã dưới đây minh họa cách tổ chức benchmark; các kết quả chỉ được biết khi người học **thực sự chạy** trên máy của mình.

~~~python
from statistics import median
from timeit import repeat


def contains_linear(values, target):
    for value in values:
        if value == target:
            return True
    return False


def measure_one_call(fn, calls_per_sample=100, repetitions=7):
    samples = repeat(
        fn,
        number=calls_per_sample,
        repeat=repetitions,
    )
    # timeit.repeat trả thời gian cho toàn bộ calls_per_sample lần gọi.
    return median(samples) / calls_per_sample


for n in [1_000, 2_000, 4_000, 8_000]:
    values = list(range(n))
    target = -1  # không tồn tại: phải duyệt hết n phần tử

    assert contains_linear(values, target) is False
    seconds = measure_one_call(
        lambda: contains_linear(values, target)
    )
    print(f"n={n:5d} median={seconds * 1000:.4f} ms")
~~~

Các lần đo ở đây **không tính chi phí tạo `values`**, vì `values` được chuẩn bị bên ngoài hàm được bấm giờ. Đây là lựa chọn hợp lệ **nếu mục tiêu là đo riêng chi phí tìm kiếm**, nhưng không phù hợp nếu yêu cầu hệ thống thực tế bao gồm cả việc tải và tạo danh sách.

Trong Python, `timeit` có cơ chế đo và xử lý môi trường riêng, bao gồm việc **tạm tắt garbage collector mặc định trong quá trình đo**. Điều này giúp giảm một loại nhiễu nhưng có thể làm phép đo khác với tình huống ứng dụng có nhiều cấp phát và gom rác thật. Người đo phải nêu rõ cách thiết lập.

**Không chạy benchmark trong lúc đọc bài:** mã chỉ là ví dụ để tự thực hành và điều chỉnh trên môi trường được phép.

### 13.4. Vì sao dùng trung vị?

Thời gian thực nghiệm thường có vài lần chậm đột biến do tác vụ nền hoặc I/O. **Trung vị** ít bị những giá trị ngoại lai này kéo lệch hơn trung bình cộng.

Tuy nhiên, với dịch vụ có yêu cầu độ trễ p99, **lần chạy chậm là quan trọng**, không phải nhiễu có thể bỏ qua. Hãy chọn chỉ số thống kê theo mục tiêu: trung vị để mô tả xu hướng trung tâm, p95/p99 để phân tích đuôi phân phối, thông lượng khi xử lý tải, và độ lệch chuẩn/khoảng tin cậy khi cần đánh giá tính ổn định.

## 14. Những nguồn sai lệch phổ biến trong benchmark

| Nguồn sai lệch | Điều gì có thể xảy ra? | Cách giảm/ghi nhận |
| --- | --- | --- |
| CPU thay đổi xung nhịp | Lần đầu hoặc lần cuối chạy nhanh/chậm khác | Lặp đo, ghi cấu hình và điều kiện tải |
| Tác vụ hệ điều hành | Tiến trình bị gián đoạn | Đo nhiều lần, xem độ phân tán |
| Cache nóng/lạnh | Lần đầu đọc dữ liệu chậm hơn lần sau | Xác định đang đo cache hit hay cache miss |
| Garbage collection | Một số lần chạy bị chậm đột biến | Xem chính sách GC và phân bố độ trễ |
| JIT, khởi động runtime | Lần đầu rất khác những lần sau | Warm-up theo đúng môi trường |
| Đầu vào thiên lệch | Toàn bộ ca thử rơi vào nhánh nhanh | Dùng nhiều nhóm dữ liệu |
| Tạo dữ liệu bên trong phép đo | Chi phí tạo đầu vào che thời gian thuật toán | Tách chi phí hoặc tính cả hai theo mục tiêu |
| Compiler tối ưu bỏ công việc | Phép đo gần như rỗng | Bảo đảm kết quả được sử dụng và logic không bị loại bỏ |
| Bộ đo quá thô | Thời gian nhỏ hơn độ phân giải hữu ích | Lặp nhiều lần rồi chia trung bình thời gian lô |
| Thử trên máy khác cấu hình | So sánh không cùng điều kiện | Ghi rõ CPU, RAM, runtime, OS và cấu hình |
| Bộ nhớ không đủ | Phân trang hoặc swap làm thời gian tăng đột biến | Theo dõi đỉnh bộ nhớ và page fault |
| Ứng dụng có I/O hoặc mạng | Thời gian chờ chi phối | Đo riêng CPU/I/O hoặc đo đầu-cuối theo mục tiêu |

**Lưu ý:** cố gắng loại bỏ nhiễu không có nghĩa cố tình làm môi trường “quá sạch” nếu sản phẩm thật thường chạy với nhiều tác vụ cạnh tranh. Tốt nhất nên có **benchmark kiểm soát** để so thuật toán và **kiểm thử hệ thống thực tế** để xác nhận trải nghiệm người dùng.

## 15. Độ trễ đầu-cuối có thể không phản ánh riêng thuật toán

Một API trả dữ liệu từ cơ sở dữ liệu có thể có các giai đoạn:

~~~mermaid
flowchart LR
    A["Yêu cầu từ client"] --> B["Truyền qua mạng"]
    B --> C["Hàng đợi / gateway"]
    C --> D["Xác thực và logic ứng dụng"]
    D --> E["Truy vấn cơ sở dữ liệu"]
    E --> F["Xử lý kết quả"]
    F --> G["Mã hóa và trả phản hồi"]
~~~

Độ trễ tổng có thể được mô tả khái niệm:

\[
L_{\text{total}}
=L_{\text{network}}
+L_{\text{queue}}
+L_{\text{app}}
+L_{\text{database}}
+L_{\text{serialization}}.
\]

Đây là một cách **phân rã minh họa** khi các giai đoạn nối tiếp; hệ thống thực có thể song song hoặc chồng lấp công việc, nên không phải mọi kiến trúc đều cộng đơn giản được như vậy.

Giả sử xử lý thuật toán chiếm 5 ms trong tổng 200 ms, còn 195 ms là I/O, mạng và chờ. Tối ưu thuật toán xuống 1 ms có thể chỉ giảm độ trễ tổng xuống khoảng 196 ms **nếu các thành phần còn lại không đổi**.

### 15.1. Định luật Amdahl

Nếu một phần có tỷ lệ thời gian \(p\) được tăng tốc \(s\) lần, trong khi phần còn lại không đổi, hệ số tăng tốc tổng là:

\[
\operatorname{speedup}
=\frac{1}{(1-p)+p/s}.
\]

Ví dụ phần thuật toán chiếm 10% thời gian (\(p=0{,}1\)) và được làm nhanh hơn 10 lần (\(s=10\)):

\[
\operatorname{speedup}
=\frac{1}{0{,}9+0{,}01}
=\frac{1}{0{,}91}
\approx1{,}099.
\]

Tổng hệ thống chỉ nhanh lên khoảng **9,9% theo hệ số tốc độ**, không phải 10 lần. Đây là lý do phải xác định **nút thắt thực tế** trước khi dành công sức tối ưu một hàm.

### 15.2. Cơ sở dữ liệu và cấu trúc chỉ mục

Một truy vấn SQL có `WHERE user_id = ?` có thể dùng chỉ mục hoặc quét bảng, tùy cấu trúc dữ liệu và kế hoạch thực thi.

~~~sql
SELECT user_id, display_name
FROM users
WHERE user_id = 12345;
~~~

Benchmark truy vấn này tại n = 100 hàng **không** đảm bảo hiệu năng tại n = 100 triệu hàng. Cần xem chỉ mục, phân bố dữ liệu, bộ nhớ đệm, I/O và kế hoạch truy vấn.

Phân tích độ phức tạp của cấu trúc tra cứu giúp hiểu khả năng mở rộng, còn **EXPLAIN**, số khối đọc, thời gian đo và thông tin thực thi mới cho thấy hệ quản trị đang làm gì trong hệ thống cụ thể. Không suy ra “truy vấn O(1)” chỉ vì câu lệnh SQL ngắn.

### 15.3. Mạng và số lượt khứ hồi

Nếu một chương trình gọi 1.000 API liên tiếp, mỗi lần đợi mạng, độ trễ có thể chủ yếu nằm ở **1.000 lượt khứ hồi**, ngay cả khi phép tính nội bộ mỗi lần chỉ O(1).

Khi thiết kế hệ phân tán, phải đếm **số yêu cầu**, **kích thước dữ liệu truyền**, **mức song song**, **tỷ lệ lỗi và retry**, chứ không chỉ vòng lặp CPU.

## 16. Một trường hợp thực tế: kiểm tra mã học viên trùng

Giả sử hệ thống nhận danh sách n mã học viên và cần biết có mã nào xuất hiện hơn một lần không.

### 16.1. Phương án A: so sánh mọi cặp

~~~python
def has_duplicate_pairs(ids: list[str]) -> bool:
    n = len(ids)
    for i in range(n):
        for j in range(i + 1, n):
            if ids[i] == ids[j]:
                return True
    return False
~~~

Đặc điểm:

- Trường hợp **không có mã trùng**, cần \(n(n-1)/2\) phép so sánh.
- Thời gian xấu nhất **Θ(n²)** theo mô hình so sánh mã hằng số.
- Bộ nhớ phụ O(1).
- Nếu hai mã đầu tiên trùng, có thể trả `True` gần như ngay.

### 16.2. Phương án B: tập băm

~~~python
def has_duplicate_hash(ids: list[str]) -> bool:
    seen = set()
    for student_id in ids:
        if student_id in seen:
            return True
        seen.add(student_id)
    return False
~~~

Đặc điểm:

- Mỗi mã được kiểm tra một lần; tra cứu/thêm tập băm có chi phí trung bình/kỳ vọng O(1) dưới giả định băm phù hợp.
- Thời gian trung bình/kỳ vọng **O(n)** theo mô hình đó.
- Bộ nhớ phụ O(n) trong trường hợp tất cả mã khác nhau.
- Vẫn có thể dừng sớm khi phát hiện mã trùng.

### 16.3. Những bài benchmark dễ đánh lừa

| Bộ dữ liệu thử | A: mọi cặp | B: tập băm | Khả năng suy luận |
| --- | --- | --- | --- |
| Hai phần tử đầu giống nhau | Dừng sau phép so sánh đầu | Dừng sau khi gặp phần tử thứ hai | Không phản ánh trường hợp xấu nhất của A |
| Không có phần tử trùng | Phải so sánh mọi cặp | Phải xây gần hết tập | Bộc lộ chênh lệch tăng trưởng |
| Mã rất dài | Mỗi lần so sánh có thể tốn nhiều ký tự | Băm mã cũng có chi phí theo độ dài | Cần thêm tham số độ dài mã |
| n rất nhỏ | A có thể thắng do ít cấp phát | B tốn chi phí tạo set | Cần xem miền n thực tế |
| n rất lớn, RAM bị giới hạn | A chậm nhưng dùng ít bộ nhớ phụ | B có thể vượt RAM | Phải xét cả bộ nhớ và tài nguyên |

**Điều không thể thay bằng đo:** để kết luận A có trường hợp xấu nhất Θ(n²), ta cần lập luận về số cặp; để kết luận B có thời gian kỳ vọng tuyến tính, ta cần giả định về thao tác băm. Benchmark giúp đo hệ số thực tế và tìm điểm giao, không tự tạo ra hai bằng chứng đó.

### 16.4. Lựa chọn nào đúng?

Không có đáp án duy nhất:

- Với n luôn dưới một ngưỡng rất nhỏ và bộ nhớ hạn chế, A có thể phù hợp.
- Với n lớn và đủ RAM, B thường đáng cân nhắc.
- Nếu dữ liệu đã sắp xếp hoặc có thể sắp xếp hiệu quả, việc so **hai phần tử kề nhau sau sắp xếp** là phương án khác, có chi phí phụ thuộc thuật toán sắp xếp và yêu cầu giữ nguyên đầu vào.
- Nếu dữ liệu nằm trong cơ sở dữ liệu, ràng buộc **UNIQUE** hoặc truy vấn tổng hợp thích hợp có thể giải quyết bài toán gần nguồn, thay vì tải mọi mã qua mạng.

**Chọn thuật toán là tối ưu theo ràng buộc**, không phải cuộc thi xem một con số mili giây nào nhỏ nhất trong một lần chạy.

## 17. Kết hợp phân tích và phép đo thành một quy trình

Một quy trình đánh giá có thể đi theo các bước:

~~~mermaid
flowchart TD
    A["Định nghĩa bài toán và đầu ra đúng"] --> B["Xác định tham số đầu vào, miền n"]
    B --> C["Phân tích độ phức tạp và bộ nhớ"]
    C --> D["Chọn vài phương án có triển vọng"]
    D --> E["Kiểm tra tính đúng trên dữ liệu chung"]
    E --> F["Benchmark đa kích thước, đa kiểu dữ liệu"]
    F --> G["Đo RAM, I/O và độ trễ đầu-cuối"]
    G --> H{"Đáp ứng ràng buộc thực tế?"}
    H -- "Có" --> I["Chọn và giám sát khi vận hành"]
    H -- "Chưa" --> J["Xác định nút thắt, thay thuật toán hoặc kiến trúc"]
    J --> C
~~~

### Bước 1 — Đặc tả kết quả

Hai thuật toán phải giải **cùng một bài toán**: cùng quy tắc xử lý dữ liệu rỗng, trùng, thiếu, cùng định nghĩa “đúng” và cùng phạm vi đầu vào. Nếu một hàm bỏ qua bản ghi lỗi còn hàm khác báo lỗi, thời gian chạy không thể so trực tiếp như hai lời giải tương đương.

### Bước 2 — Xác định quy mô đầu vào

Cần biết n tối thiểu, phổ biến và tối đa theo yêu cầu; nếu có nhiều tham số, phải xác định cả phân bố và ràng buộc của chúng. Mức n hiện tại không đủ nếu sản phẩm dự kiến mở rộng gấp hàng trăm lần.

### Bước 3 — Phân tích lý thuyết

Lập **chặn chi phí** về thời gian và bộ nhớ; ghi rõ trường hợp xấu nhất/trung bình, số thao tác được giả định hằng số, cấu trúc dữ liệu và chi phí chuẩn bị.

### Bước 4 — Kiểm chứng chức năng

Kiểm thử các đầu vào đại diện, đầu vào biên và phản ví dụ. Không tối ưu một hàm trả sai. Kiểm thử không tự chứng minh độ phức tạp, nhưng bảo đảm kết quả đo tốc độ thuộc về một triển khai có ý nghĩa.

### Bước 5 — Đo thực nghiệm

Chạy trên nhiều n, nhiều kiểu dữ liệu, lặp nhiều lần, ghi lại điều kiện thử. Theo dõi cả **độ biến thiên** và các ngưỡng đổi hành vi.

### Bước 6 — Đo hệ thống thật

Xem độ trễ đầu-cuối, I/O, RAM, CPU, bộ nhớ đệm và ảnh hưởng tải đồng thời. Một tối ưu thuật toán chỉ đáng giá nếu nó cải thiện **mục tiêu** của dịch vụ.

### Bước 7 — Ra quyết định có lý do

Kết luận nên có dạng:

> “Phương án B được chọn vì có chi phí kỳ vọng O(n) cho số lượng mã lớn và đáp ứng giới hạn RAM trong thử nghiệm trên các dữ liệu đại diện. Phương án A vẫn hợp lệ cho danh sách nhỏ nhưng có thời gian xấu nhất Θ(n²). Kết quả benchmark chỉ đúng cho cấu hình, quy mô và dữ liệu đã thử.”

Đây là ví dụ **cấu trúc lập luận**, không phải báo cáo rằng đã chạy thử hai phương án trên một hệ thống cụ thể.

## 18. Đọc và viết kết luận hiệu năng sao cho chính xác

So sánh các phát biểu:

| Phát biểu | Đánh giá |
| --- | --- |
| “Với dữ liệu mẫu 10.000 phần tử, phương án A mất 4 ms” | Hợp lệ nếu thực sự có số đo và ghi rõ điều kiện |
| “Phương án A có thời gian O(n) vì ba điểm đo tạo đường gần thẳng” | **Không đủ bằng chứng** |
| “Đoạn mã duyệt đúng n phần tử, mỗi lượt làm O(1) việc, nên Θ(n)” | Hợp lệ theo các giả định nêu |
| “Bậc O(n) luôn nhanh hơn O(n log n)” | Sai: hằng số, miền n và triển khai quan trọng |
| “Thuật toán có O(1) bộ nhớ phụ nên tổng RAM O(1)” | Sai nếu đầu vào/đầu ra tăng theo n |
| “Độ trễ 200 ms chứng minh thuật toán tính toán chậm” | Sai nếu chưa tách mạng, I/O, hàng đợi |
| “Timeout chứng minh thuật toán không kết thúc” | Sai: có thể chỉ vượt ngưỡng thời gian |
| “Tìm kiếm tuyến tính có worst-case Θ(n)” | Đúng với truy cập/so sánh hằng số và đầu vào n phần tử |
| “Bảng băm tra cứu O(1) trong mọi trường hợp” | Không chính xác nếu không nói đến mô hình và loại bảo đảm |
| “Một benchmark tốt chứng minh đúng mọi đầu vào” | Sai: cần chứng minh hoặc các bảo đảm độc lập |

### 18.1. Không nhầm thời gian thực hiện và kết quả thuật toán

Một phần mềm có thể **chạy nhanh nhưng trả sai**; một phần mềm có thể **chạy chậm do dữ liệu bất thường** nhưng có thuật toán đúng. Đánh giá chất lượng cần tách:

1. **Tính đúng chức năng** (*correctness*).
2. **Độ phức tạp thời gian và bộ nhớ**.
3. **Hiệu năng đo được trên môi trường đích**.
4. **Khả năng vận hành và giới hạn dịch vụ**.

Không một trục đánh giá nào tự thay thế ba trục còn lại.

## 19. Bài tập vận dụng

### Bài 1 — Phân tích thay vì đoán từ thời gian

Một chương trình mất 1 ms với n = 100, 2 ms với n = 200 và 4 ms với n = 400. Có đủ bằng chứng để kết luận Θ(n) cho mọi n không? Hãy viết một kết luận **hợp lệ** chỉ dựa vào các số đo ấy và nêu cần thêm thông tin nào để phân tích bậc.

*Gợi ý:* Cần mã hoặc cấu trúc thuật toán, mô hình thao tác, loại trường hợp và miền đầu vào.

### Bài 2 — Hằng số và điểm giao

Cho \(T_A(n)=100n\), \(T_B(n)=n^2\). Tính n tại đó hai hàm bằng nhau; chọn phương án ít thao tác hơn với n = 20 và n = 1.000. Tại sao A có bậc tăng trưởng tốt hơn nhưng không thắng ở mọi n?

*Đáp án:* Bằng nhau ở n = 100 (và n = 0 nếu mở rộng miền). Với n = 20, B ít thao tác hơn; với n = 1.000, A ít hơn.

### Bài 3 — Best-case và worst-case

Với `contains_linear`, hãy nêu số phép so sánh khi target là phần tử đầu, phần tử cuối hoặc không tồn tại. Nếu chỉ đo trường hợp target đầu danh sách, có thể kết luận worst-case O(1) không?

### Bài 4 — Vòng lặp nối tiếp và lồng nhau

Phân tích hai hàm sau trong mô hình mỗi thao tác là O(1):

~~~python
def a(n):
    for i in range(n):
        pass
    for j in range(n):
        pass


def b(n):
    for i in range(n):
        for j in range(n):
            pass
~~~

Với n không âm, số lần chạy thân vòng lặp của a và b là bao nhiêu? Bậc Θ tương ứng là gì?

*Đáp án:* a thực hiện 2n lượt, Θ(n); b thực hiện n² lượt, Θ(n²).

### Bài 5 — Nhiều tham số

Một chương trình nhận n học viên và m quyền truy cập. Nếu với mỗi học viên nó so với toàn bộ m quyền, chi phí là gì? Nếu nó duyệt hai tập **riêng biệt** mỗi tập một lần thì sao?

*Đáp án:* Lồng nhau O(nm); nối tiếp O(n+m), với chi phí thao tác cơ bản hằng số.

### Bài 6 — Bộ nhớ phụ và bộ nhớ đầu ra

Một hàm lọc n đơn hàng, giữ k đơn hợp lệ trong danh sách kết quả. Hãy phân biệt bộ nhớ đầu vào, bộ nhớ phụ và bộ nhớ đầu ra. Vì sao không được nói “hàm chỉ cần O(1) tổng RAM” nếu nó trả về k bản ghi?

### Bài 7 — Benchmark công bằng

Bạn muốn so sánh `has_duplicate_pairs` và `has_duplicate_hash`. Hãy thiết kế tối thiểu ba nhóm dữ liệu: trùng ở đầu, không trùng, nhiều mã dài. Cần đo những gì? Tại sao phải kiểm tra hai hàm cho cùng kết quả trước khi so tốc độ?

### Bài 8 — Giả định bảng băm

Giải thích vì sao “tra cứu trong set là O(1) trung bình” khác “một phép tra cứu set luôn O(1)”. Nếu mã định danh là chuỗi dài m ký tự, còn cần tính chi phí nào ngoài số lượng mã n?

### Bài 9 — Đệ quy

So sánh chi phí stack của `recursive_sum` với phiên bản vòng lặp tính tổng. Nếu hai phiên bản cho cùng kết quả và có số phép cộng Θ(n), tại sao mức sử dụng bộ nhớ và tính ổn định khi n rất lớn có thể khác nhau?

### Bài 10 — API và định luật Amdahl

Một dịch vụ mất 100 ms để trả phản hồi, trong đó xử lý thuật toán chiếm 20 ms. Nếu tối ưu xử lý thuật toán nhanh gấp 4 lần và các thành phần khác giữ nguyên, độ trễ mới là bao nhiêu?

*Đáp án:* 80 + 20/4 = 85 ms; hệ số tăng tốc tổng là \(100/85\approx1{,}176\), không phải 4 lần.

### Bài 11 — Tỷ số nhân đôi

Một phép đo cho tỷ số \(T(2n)/T(n)\) xấp xỉ 2 ở vài kích thước. Hãy nêu **hai hàm tăng trưởng khác nhau** có thể tạo tỷ số gần 2 khi n lớn. Tại sao không thể dựa vào đó để phân biệt chắc chắn O(n) với O(n log n)?

### Bài 12 — Đánh giá báo cáo kỹ thuật

Một báo cáo viết: “Thuật toán X đã được đo 100 lần và nhanh nhất trong mọi ca, vì vậy X có độ phức tạp tối ưu và sẽ luôn thắng thuật toán Y.” Hãy chỉ ra ít nhất **năm thiếu sót** của kết luận, liên quan phạm vi đầu vào, quy mô, trường hợp xấu nhất, bộ nhớ, phần cứng và cách báo độ biến thiên.

## 20. Checklist khi đánh giá một khẳng định về tốc độ

1. **Đang nói tới thời gian thực đo hay độ phức tạp tiệm cận?**
2. **Kích thước đầu vào được định nghĩa bằng n, m, V, E hay số bit?**
3. **Mô hình thao tác cơ bản có rõ không?** So sánh chuỗi dài, số nguyên lớn, I/O có được tính đúng?
4. **Hàm chi phí thuộc best-case, worst-case hay average-case?** Phân phối đầu vào nào?
5. **O, Ω, Θ có dùng đúng nghĩa chặn trên, chặn dưới, chặn chặt?**
6. **Có lập luận từ vòng lặp, đệ quy hoặc cấu trúc dữ liệu để hỗ trợ bậc tăng trưởng không?**
7. **Benchmark gồm nhiều n và nhiều kiểu dữ liệu chưa?** Đã thử trường hợp bất lợi chưa?
8. **Đo lặp, ghi độ phân tán, môi trường máy và phiên bản phần mềm chưa?**
9. **Hai phương án có cùng đầu ra và cùng phạm vi chi phí không?** Chi phí chuẩn bị/chỉ mục đã tính chưa?
10. **Bộ nhớ phụ, bộ nhớ đầu ra, stack và đỉnh RAM đã được xét chưa?**
11. **Độ trễ đầu-cuối gồm CPU, queue, mạng và DB đã được tách hoặc đo thích hợp chưa?**
12. **Kết luận có vượt quá dữ liệu đã đo không?** Có đang biến xu hướng thực nghiệm thành bảo đảm cho mọi n?
13. **Quy mô và phân bố đầu vào thật có tương ứng với thử nghiệm không?**
14. **Thuật toán có đúng, an toàn và ổn định trong điều kiện vận hành không?**

## Ghi nhớ

- **Thời gian chạy đo được** là quan sát trong một môi trường cụ thể; **độ phức tạp** mô tả mức tăng tài nguyên của thuật toán theo đầu vào trong một mô hình chi phí.
- **Một vài số đo không thể chứng minh Big-O hoặc Θ** cho mọi kích thước; muốn có bảo đảm tổng quát phải phân tích số thao tác, cấu trúc điều khiển, đệ quy và giả định.
- **Bậc tăng trưởng tốt hơn không bảo đảm nhanh hơn ở đầu vào nhỏ**. Hằng số, chi phí chuẩn bị, cách biểu diễn dữ liệu và phạm vi n đều quan trọng.
- **Đầu vào cùng n có thể tạo thời gian khác** do vị trí tìm kiếm, sắp xếp, trùng lặp hoặc độ dài dữ liệu. Phân biệt rõ tốt nhất, xấu nhất, trung bình và khấu hao.
- **O là chặn trên, Ω là chặn dưới, Θ là chặn chặt**; ký hiệu không tự đồng nghĩa với thời gian thực đo hay riêng trường hợp xấu nhất.
- **Bộ nhớ, I/O và mạng** là những chi phí thực tế. Một thuật toán ít thao tác CPU chưa chắc làm API phản hồi nhanh hơn nếu nút thắt nằm ở cơ sở dữ liệu hoặc truyền dữ liệu.
- **Phương pháp tốt nhất là kết hợp:** chứng minh/giải thích độ phức tạp, kiểm thử tính đúng, benchmark có kiểm soát, đo tài nguyên và quyết định theo yêu cầu hệ thống.

**Câu hỏi tự kiểm tra:** Khi một thuật toán chậm hơn đối thủ trên bộ dữ liệu n = 100 nhưng có bậc tăng trưởng tốt hơn, bạn cần biết thêm điều gì về **miền n**, **độ dài dữ liệu**, **chi phí chuẩn bị**, **môi trường chạy**, **bộ nhớ** và **độ trễ hệ thống** trước khi kết luận thuật toán nào đáng dùng lâu dài?
