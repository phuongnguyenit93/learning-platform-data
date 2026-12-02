# Chi phí thời gian và chi phí bộ nhớ

Hai chương trình cùng cho ra đáp án đúng chưa chắc phù hợp như nhau. Một chương trình tìm kiếm có thể trả kết quả gần như ngay lập tức nhưng giữ thêm hàng triệu bản ghi trong RAM; chương trình khác chỉ dùng vài biến đếm nhưng phải đọc lại toàn bộ dữ liệu cho từng truy vấn. Khi số lượng dữ liệu tăng, những khác biệt ấy trở thành yếu tố quyết định về tốc độ, chi phí vận hành và khả năng đáp ứng của hệ thống.

**Phân tích chi phí thuật toán** giúp trả lời hai câu hỏi: thuật toán cần bao nhiêu **công việc tính toán** và bao nhiêu **không gian lưu trữ** khi kích thước đầu vào thay đổi? Đây là kiến thức nền tảng để lựa chọn thuật toán, cấu trúc dữ liệu và phương án triển khai trong khoa học máy tính — từ tìm kiếm, sắp xếp và xử lý chuỗi đến đồ thị, hệ điều hành, mạng và cơ sở dữ liệu.

Bài học tập trung vào **chi phí thời gian** (*time complexity*) và **chi phí bộ nhớ** (*space complexity*), cách diễn đạt bằng ký hiệu tiệm cận, các trường hợp tốt/xấu/trung bình và những đánh đổi thực tế. Phân tích không thay thế đo hiệu năng, nhưng giúp dự đoán điều gì xảy ra khi bài toán lớn lên.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **kích thước đầu vào** phù hợp, bao gồm bài toán có nhiều tham số như \(n\), \(m\), \(V\), \(E\).
2. Ước lượng số thao tác qua vòng lặp, nhánh rẽ, phép gọi hàm và đệ quy.
3. Đọc đúng các ký hiệu **O lớn**, **Θ** và **Ω**; không nhầm chặn trên với thời gian thực tế.
4. Phân biệt **bộ nhớ đầu vào**, **bộ nhớ đầu ra**, **bộ nhớ phụ** và **ngăn xếp lời gọi**.
5. So sánh bài toán tìm kiếm, đếm, sắp xếp, tra cứu bảng băm và duyệt đồ thị về thời gian lẫn bộ nhớ.
6. Nhận ra các đánh đổi: lưu chỉ mục để tra cứu nhanh, dùng bộ nhớ đệm để tránh tính lại, hoặc xử lý luồng để giảm RAM.
7. Phân tích trường hợp tốt nhất, xấu nhất, trung bình và chi phí khấu hao; biết khi nào cần đo thực nghiệm.

## 1. Chi phí của một thuật toán là gì?

**Thuật toán** là một quy trình hữu hạn, xác định, biến đầu vào thành đầu ra theo đặc tả. Để so sánh hai thuật toán, ta cần xét không chỉ **kết quả** mà còn **tài nguyên cần dùng**.

| Loại tài nguyên | Câu hỏi | Đại lượng lý thuyết thường dùng |
| --- | --- | --- |
| **Thời gian tính toán** | Cần thực hiện bao nhiêu bước? | Hàm \(T(n)\), số thao tác theo kích thước đầu vào |
| **Không gian lưu trữ** | Cần bao nhiêu dữ liệu tồn tại đồng thời? | Hàm \(S(n)\), lượng bộ nhớ theo đầu vào |
| **I/O** | Cần đọc/ghi đĩa hoặc trao đổi bao nhiêu bản ghi? | Số lần I/O, số byte hoặc số khối dữ liệu |
| **Mạng** | Cần bao nhiêu thông điệp và lượt trao đổi? | Số yêu cầu, byte truyền, lượt khứ hồi |

Phân tích thuật toán cơ bản chủ yếu tập trung vào **thời gian** và **bộ nhớ**. Khi hệ thống liên quan mạng hoặc cơ sở dữ liệu, chỉ hai đại lượng đó có thể chưa đủ để giải thích độ trễ thực tế.

### 1.1. Thời gian chạy và độ phức tạp thời gian không giống nhau

- **Thời gian chạy đo được**: ví dụ 12 ms trên một máy, với một bộ dữ liệu, phiên bản phần mềm và tải hệ thống cụ thể.
- **Độ phức tạp thời gian**: mô tả số thao tác tăng thế nào theo kích thước đầu vào, chẳng hạn \(T(n)=3n+7\) hoặc \(T(n)=\Theta(n)\).

Hai chương trình đều \(\Theta(n)\) vẫn có thể chênh lệch đáng kể về mili giây do kiểu dữ liệu, bộ nhớ đệm CPU, trình biên dịch, I/O và hằng số ẩn. Ngược lại, chương trình nhanh hơn trên đầu vào nhỏ chưa chắc có xu hướng tốt hơn khi dữ liệu lớn.

### 1.2. Mô hình chi phí

Ta thường dùng **mô hình RAM trừu tượng**: mỗi phép toán nguyên thủy trên dữ liệu có kích thước máy cố định (so sánh, gán, cộng số nhỏ, truy cập một phần tử mảng) được tính là O(1).

Đây là **giả định phân tích**, không phải chân lý cho mọi phép toán. Cộng hai số nguyên lớn hàng nghìn bit, so sánh hai chuỗi rất dài hoặc đọc một bản ghi qua mạng **không** có chi phí hằng số theo kích thước dữ liệu liên quan. Khi chi phí đó quan trọng, phải tính thêm độ dài số, độ dài chuỗi, số byte hoặc số lần truy cập.

## 2. Chọn đúng kích thước đầu vào

Trước khi tính O lớn, hãy hỏi: **đầu vào tăng lên theo chiều nào?**

| Bài toán | Tham số kích thước hợp lý |
| --- | --- |
| Tìm một số trong danh sách | \(n\): số phần tử |
| So sánh hai danh sách | \(n\), \(m\): số phần tử của từng danh sách |
| Duyệt đồ thị | \(V\): số đỉnh; \(E\): số cạnh |
| Xử lý bảng dữ liệu | \(n\): số hàng; có thể thêm \(c\): số cột cần xét |
| Tìm một mẫu trong văn bản | \(n\): độ dài văn bản; \(m\): độ dài mẫu |
| Phép toán trên số nguyên rất lớn | \(b\): số bit biểu diễn số |

**Không phải lúc nào cũng nên gộp mọi tham số thành một n.** Nếu thuật toán duyệt hai danh sách độc lập, mỗi danh sách đúng một lần, thời gian thường là \(\Theta(n+m)\), **không phải** \(\Theta(nm)\).

### 2.1. Ví dụ hai đầu vào

~~~python
def total_of_two_lists(a: list[int], b: list[int]) -> int:
    total = 0
    for x in a:
        total += x
    for y in b:
        total += y
    return total
~~~

Với mô hình phép cộng trên số nguyên kích thước cố định:

\[
T(n,m)=a n+b m+c=\Theta(n+m),
\]

trong đó \(n=\operatorname{len}(a)\), \(m=\operatorname{len}(b)\). Hai vòng lặp **nối tiếp** nhau nên cộng chi phí. Đổi thành \(O(n^2)\) chỉ vì thấy hai vòng `for` là sai.

### 2.2. Kích thước biểu diễn đầu vào

Giả sử bài toán nhận một số nguyên N được viết bằng nhị phân. Số bit của N dương xấp xỉ \(\lfloor\log_2 N\rfloor+1\). Thuật toán chạy N bước là tuyến tính theo **giá trị N**, nhưng có thể là **hàm mũ theo số bit đầu vào**.

Ví dụ khi thuật toán chạy `for i in range(N)`, không nên tự tuyên bố “đa thức theo kích thước đầu vào” nếu N là số viết bằng nhị phân và không có thêm ràng buộc. Phân biệt **giá trị số** và **độ dài biểu diễn** đặc biệt quan trọng trong bài toán tối ưu, mật mã và lý thuyết độ phức tạp.

## 3. Đếm thao tác thay vì bấm đồng hồ

Để ước lượng độ phức tạp, có thể dùng quy trình:

1. Xác định n hoặc các tham số đầu vào.
2. Chọn thao tác đáng kể, chẳng hạn so sánh, truy cập phần tử hoặc cập nhật kết quả.
3. Xác định thao tác ấy được thực hiện bao nhiêu lần trong các nhánh và vòng lặp.
4. Lập biểu thức \(T(n)\).
5. Rút gọn theo bậc tăng trưởng và nêu rõ trường hợp đang phân tích.

### 3.1. Một vòng lặp tuyến tính

~~~python
def sum_numbers(numbers: list[int]) -> int:
    total = 0
    for value in numbers:
        total += value
    return total
~~~

Với n phần tử, phép cộng vào `total` diễn ra **n lần**. Nếu tính thêm khởi tạo và trả kết quả, số thao tác có dạng:

\[
T(n)=an+b
\]

với các hằng số dương \(a,b\) trong mô hình đã chọn. Vì vậy \(T(n)=\Theta(n)\).

Hàm chỉ giữ biến `total` và `value` cùng trạng thái lặp kích thước hằng số; nếu **không tính danh sách đầu vào**, bộ nhớ phụ là \(\Theta(1)\).

### 3.2. Hai vòng lặp lồng nhau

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

Vòng trong với \(i=0\) chạy \(n-1\) lần, với \(i=1\) chạy \(n-2\) lần, ..., với \(i=n-1\) chạy 0 lần. Tổng số phép so sánh là:

\[
(n-1)+(n-2)+\dots+1+0=\frac{n(n-1)}{2}.
\]

Do đó thời gian \(\Theta(n^2)\), **không phải** n² phép so sánh chính xác. Đếm cặp bằng hai chỉ số không làm thay đổi kết luận bậc hai, dù ta tránh xét mỗi cặp hai lần.

Biến `count`, `n`, `i`, `j` chiếm bộ nhớ phụ \(\Theta(1)\) trong mô hình RAM. Chi phí thời gian cao **không đồng nghĩa** phải dùng nhiều bộ nhớ.

### 3.3. Vòng lặp chia đôi

~~~python
def divisions_until_one(n: int) -> int:
    if n < 1:
        raise ValueError("n phải >= 1")
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps
~~~

Sau k bước, n đã bị chia khoảng \(2^k\) lần. Điều kiện dừng xảy ra khi \(2^k\) đủ lớn so với giá trị ban đầu; số bước là \(\lfloor\log_2 n\rfloor\) với n nguyên dương. Vì vậy:

\[
T(n)=\Theta(\log n).
\]

**Lưu ý:** trong ví dụ này n được dùng làm **giá trị số ban đầu**. Nếu xét độ dài bit \(b=\Theta(\log n)\), số lượt lặp là \(\Theta(b)\), không phải \(\Theta(\log b)\).

## 4. Các bậc tăng trưởng thường gặp

| Bậc | Tên thường gọi | Ví dụ quen thuộc |
| --- | --- | --- |
| \(\Theta(1)\) | Hằng số | Truy cập phần tử mảng theo chỉ số hợp lệ |
| \(\Theta(\log n)\) | Logarit | Tìm kiếm nhị phân trên mảng đã sắp xếp |
| \(\Theta(n)\) | Tuyến tính | Duyệt một danh sách |
| \(\Theta(n\log n)\) | Tuyến tính nhân logarit | Một số thuật toán sắp xếp so sánh tốt |
| \(\Theta(n^2)\) | Bậc hai | So sánh mọi cặp trong danh sách |
| \(\Theta(n^3)\) | Bậc ba | Ba vòng lặp độc lập trên n phần tử |
| \(\Theta(2^n)\) | Hàm mũ | Duyệt mọi tập con của n phần tử |
| \(\Theta(n!)\) | Giai thừa | Duyệt mọi hoán vị của n phần tử |

Đây là **những bậc thường gặp**, không phải bảng gắn nhãn cố định cho mọi thuật toán cùng tên. Chẳng hạn sắp xếp nhanh (*quicksort*) có thời gian kỳ vọng tốt với chiến lược thích hợp nhưng vẫn có trường hợp xấu nhất bậc hai ở một số cách triển khai.

**Số phép toán minh họa** (bỏ hằng số và bỏ khác biệt về thao tác):

| n | \(\log_2 n\) | n | \(n\log_2 n\) | \(n^2\) | \(2^n\) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 3 | 8 | 24 | 64 | 256 |
| 16 | 4 | 16 | 64 | 256 | 65.536 |
| 32 | 5 | 32 | 160 | 1.024 | 4.294.967.296 |

Khi n tăng, mức chênh lệch giữa bậc tăng trưởng có thể rất lớn. Tuy nhiên các giá trị trong bảng **không phải dự báo thời gian thực tế**; chúng chỉ minh họa hình dạng tăng trưởng khi các thao tác được xem là cùng chi phí.

### 4.1. Biểu thức phức tạp rút gọn thế nào?

Với các hằng số \(a,b,c>0\):

- \(T(n)=7n+15\) có bậc \(\Theta(n)\).
- \(T(n)=3n^2+100n+8\) có bậc \(\Theta(n^2)\).
- \(T(n)=5n\log n+2n\) có bậc \(\Theta(n\log n)\) khi n đủ lớn.
- \(T(n,m)=4n+3m+9\) có bậc \(\Theta(n+m)\).

Khi bỏ hằng số và hạng bậc thấp, ta đang mô tả hành vi **khi kích thước tăng lớn**, không xóa bỏ mọi ảnh hưởng của chúng trong thực tế.

## 5. O lớn, Ω và Θ: ba loại phát biểu khác nhau

Các ký hiệu tiệm cận nói về cách một hàm chi phí bị **chặn** khi đầu vào đủ lớn.

### 5.1. Big-O: chặn trên

Ta viết \(T(n)=O(g(n))\) nếu tồn tại hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le T(n)\le c\,g(n)\qquad\text{với mọi }n\ge n_0.
\]

Diễn giải: khi n đủ lớn, T không tăng nhanh hơn một hằng số nhân g.

### 5.2. Big-Omega: chặn dưới

Ta viết \(T(n)=\Omega(g(n))\) nếu tồn tại \(c>0,n_0\) sao cho:

\[
T(n)\ge c\,g(n)\qquad\text{với mọi }n\ge n_0.
\]

### 5.3. Big-Theta: chặn chặt

Ta viết \(T(n)=\Theta(g(n))\) khi **đồng thời** \(T(n)=O(g(n))\) và \(T(n)=\Omega(g(n))\). Nghĩa là g mô tả đúng bậc tăng trưởng từ cả hai phía, bỏ qua hằng số nhân.

Ví dụ \(T(n)=3n+7\) là:

- \(O(n)\).
- \(\Omega(n)\).
- \(\Theta(n)\).
- Đồng thời cũng là \(O(n^2)\), nhưng **O(n²) là chặn trên lỏng**, không thể hiện chính xác bậc tốt nhất đã biết.

**Không đồng nhất** “Big-O luôn là trường hợp xấu nhất” hoặc “Omega luôn là trường hợp tốt nhất”. O/Ω/Θ là **loại chặn của một hàm**. Ta có thể phân tích **hàm thời gian xấu nhất**, **hàm thời gian trung bình**, hoặc **hàm thời gian tốt nhất**, rồi dùng một trong ba ký hiệu cho từng hàm ấy.

## 6. Trường hợp tốt nhất, xấu nhất và trung bình

Xét **tìm kiếm tuyến tính** một giá trị trong danh sách n phần tử:

~~~python
def find_first(values: list[int], target: int) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None
~~~

| Tình huống | Số phần tử cần kiểm tra | Thời gian |
| --- | --- | --- |
| Target ở phần tử đầu tiên | 1 | \(\Theta(1)\) tốt nhất, với \(n\ge1\) |
| Target ở cuối hoặc không có | n | \(\Theta(n)\) xấu nhất |
| Target phân bố đều ở các vị trí, **biết chắc có tồn tại** | Trung bình \((n+1)/2\) | \(\Theta(n)\) trung bình theo giả định này |

Trường hợp trung bình chỉ có nghĩa khi xác định **phân phối đầu vào**. Nếu dữ liệu thường đặt giá trị cần tìm ở đầu, kết quả trung bình có thể khác với giả định vị trí đều nhau. Không được nói “trung bình là n/2” mà không nêu điều kiện.

### 6.1. Phân tích xấu nhất có hữu ích không?

Có, vì nó cho một mức bảo đảm về số bước trong trường hợp khó nhất thuộc phạm vi đầu vào. Với yêu cầu hệ thống thời gian thực, dự báo xấu nhất đôi khi quan trọng hơn mức trung bình.

Tuy vậy, chặn xấu nhất chưa mô tả phân phối các lần chạy hàng ngày. Một hệ thống có thể cần xem xét **độ trễ p95/p99**, lưu lượng truy cập, bộ nhớ cực đại và hành vi khi tải tăng, bên cạnh phân tích thuật toán.

### 6.2. Chi phí khấu hao (*amortized analysis*)

Một số thao tác có thể thỉnh thoảng rất tốn kém nhưng **trung bình theo cả chuỗi thao tác** vẫn rẻ trong trường hợp xấu nhất đối với **chuỗi** ấy.

Ví dụ **mảng động** tăng gấp đôi sức chứa khi đầy:

- Phần lớn lần `append`: đặt một phần tử vào ô còn trống.
- Khi đầy: cấp vùng mới và sao chép các phần tử cũ trước khi thêm.

Một lần tăng dung lượng có thể cần \(O(n)\) thời gian, nhưng tổng số phần tử bị sao chép trong n lần thêm là \(O(n)\) do các dung lượng tăng theo cấp số nhân. Do vậy **chi phí khấu hao mỗi lần thêm là O(1)**.

**Khấu hao không phải giá trị trung bình theo xác suất**: kết luận không đòi dữ liệu ngẫu nhiên, mà phân bổ chi phí của lần thao tác đắt lên một chuỗi thao tác.

## 7. Chi phí bộ nhớ: phải nói rõ đang đếm phần nào

Thuật ngữ **space complexity** dễ gây hiểu nhầm nếu không nói rõ phạm vi:

- **Bộ nhớ đầu vào (input storage):** nơi lưu dữ liệu đã được cung cấp, chẳng hạn danh sách n phần tử.
- **Bộ nhớ phụ (auxiliary space):** bộ nhớ **thuật toán tạo ra/thêm vào** khi xử lý, không tính vùng đầu vào đã có và thường tách riêng vùng đầu ra.
- **Bộ nhớ đầu ra (output space):** nơi lưu kết quả nếu kết quả là một danh sách, đồ thị hay chuỗi.
- **Tổng bộ nhớ đang dùng:** còn có biểu diễn đầu vào, đầu ra, cấu trúc nội bộ, stack và overhead của môi trường chạy.

Ví dụ hàm `sum_numbers` ở phần 3 có bộ nhớ phụ \(\Theta(1)\). Nhưng nếu đầu vào là một danh sách n số **đã nằm trong RAM**, tổng bộ nhớ bao gồm dữ liệu ấy là \(\Theta(n)\) theo mô hình mỗi số có kích thước hằng số.

**Nói rõ loại bộ nhớ:** “O(1) bộ nhớ phụ” và “O(1) tổng RAM” là hai khẳng định khác nhau.

### 7.1. So sánh ba kết quả từ một danh sách

~~~python
def count_positive(values: list[int]) -> int:
    count = 0
    for x in values:
        if x > 0:
            count += 1
    return count


def select_positive(values: list[int]) -> list[int]:
    result = []
    for x in values:
        if x > 0:
            result.append(x)
    return result


def has_positive(values: list[int]) -> bool:
    for x in values:
        if x > 0:
            return True
    return False
~~~

Với n phần tử, k phần tử dương:

| Hàm | Thời gian xấu nhất | Bộ nhớ phụ ngoài đầu ra | Bộ nhớ đầu ra | Có dừng sớm? |
| --- | --- | --- | --- | :---: |
| `count_positive` | O(n) | O(1) | O(1) | Không, nếu đếm chính xác |
| `select_positive` | O(n) | O(1) nếu không tính danh sách kết quả | O(k) | Không |
| `has_positive` | O(n) | O(1) | O(1) | Có |

Trong ngôn ngữ/triển khai cụ thể, một danh sách động có thể cấp phát thêm dung lượng dự trữ; điều này không làm thay đổi cận tiệm cận O(k) của bộ nhớ kết quả.

### 7.2. Kết quả lớn buộc phải tốn bộ nhớ?

Nếu API **bắt buộc trả một danh sách chứa k phần tử trong RAM**, cần ít nhất không gian tỷ lệ với k tham chiếu/giá trị đầu ra (dưới giả định mỗi phần tử có kích thước hằng số).

Nhưng nếu bài toán cho phép **phát kết quả từng phần** vào tệp hoặc qua luồng, thuật toán có thể không cần giữ đồng thời cả k phần tử trong RAM. Khi đó, chi phí chuyển sang **I/O**, bộ đệm truyền và phía nhận kết quả.

## 8. Ngăn xếp đệ quy cũng là bộ nhớ

Một hàm đệ quy cần lưu trạng thái cho những lời gọi chưa kết thúc. **Độ sâu đệ quy** ảnh hưởng trực tiếp đến bộ nhớ ngăn xếp.

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

Độ sâu lời gọi tối đa là \(\Theta(n)\), do đó **bộ nhớ ngăn xếp phụ** là \(\Theta(n)\) trong mô hình mỗi frame có kích thước hằng số. Hàm cũng thực hiện \(\Theta(n)\) phép nhân nếu coi mỗi phép nhân là O(1).

**Nhưng:** số nguyên \(n!\) có số bit tăng theo n, và nhân số nguyên lớn không thực sự là O(1). Phân tích \(\Theta(n)\) ở trên là mô hình đơn giản để hiểu **số lời gọi và số phép nhân**, không phải giới hạn bit-complexity chính xác của việc tính giai thừa lớn.

### 8.1. Phiên bản vòng lặp

~~~python
def factorial_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
~~~

Phiên bản lặp cũng cần \(\Theta(n)\) phép nhân, nhưng chỉ có số biến điều khiển hằng số, nên **O(1) bộ nhớ phụ** trong mô hình số nguyên kích thước cố định.

Đối với số lớn, **bản thân biến result tăng số bit theo đầu ra**, nên không được hiểu O(1) là tổng số byte vật lý không đổi. Mục đích so sánh ở đây là **overhead điều khiển đệ quy** so với vòng lặp.

### 8.2. Không nên giả định tối ưu đệ quy đuôi

Một số ngôn ngữ hoặc trình biên dịch có **tối ưu lời gọi đuôi**, nhưng không thể mặc định mọi môi trường đều làm như vậy. Python thông dụng **không bảo đảm loại bỏ stack của đệ quy đuôi**; đệ quy sâu có thể gặp giới hạn độ sâu lời gọi. Khi phân tích bộ nhớ, hãy dựa vào **ngữ nghĩa và triển khai thực tế**, không chỉ kiểu viết hàm.

## 9. Đệ quy và công thức truy hồi chi phí

Với thuật toán đệ quy, ta thường lập **phương trình truy hồi** (*recurrence*) cho thời gian.

### 9.1. Chia để trị: tìm kiếm nhị phân

Nếu mỗi bước giảm miền tìm kiếm còn một nửa và tốn O(1) công việc ngoài lời gọi tiếp:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1).
\]

Số lần chia đôi là \(\Theta(\log n)\); vì vậy \(T(n)=\Theta(\log n)\).

Nếu viết bằng **vòng lặp**, bộ nhớ phụ có thể O(1). Nếu viết **đệ quy**, bộ nhớ ngăn xếp thường O(log n).

### 9.2. Chia thành hai nửa rồi gộp

Một thuật toán kiểu merge sort chia n phần tử thành hai nửa, giải từng nửa và dùng \(\Theta(n)\) công việc để gộp:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Với n là lũy thừa của 2 để đơn giản hóa, cây đệ quy có \(\log_2 n\) tầng chia đáng kể; mỗi tầng tổng cộng O(n) công việc, nên:

\[
T(n)=\Theta(n\log n).
\]

Một phiên bản merge sort trên mảng thường dùng **O(n) bộ nhớ phụ** để gộp, cộng ngăn xếp đệ quy O(log n). Nếu chọn một kỹ thuật gộp tại chỗ khác, chi phí có thể thay đổi; không thể gắn một kết luận bộ nhớ cho mọi biến thể merge sort.

### 9.3. Tránh phân tích đệ quy chỉ bằng cách đếm hàm

Với Fibonacci đệ quy ngây thơ:

~~~python
def fib_naive(n: int) -> int:
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)
~~~

Hai lời gọi con làm số nút trong cây đệ quy tăng theo cấp số nhân. Thời gian là \(\Theta(\varphi^n)\) trong mô hình phép cộng hằng số, với \(\varphi=(1+\sqrt5)/2\), tức **hàm mũ**. Nhưng độ sâu của một nhánh chỉ là O(n), nên **bộ nhớ stack O(n)**, không phải O(2ⁿ).

Đây là ví dụ quan trọng: **số lời gọi được thực hiện toàn bộ** khác **số lời gọi cùng tồn tại trên stack**.

## 10. Đổi bộ nhớ lấy thời gian: lưu kết quả đã tính

Thuật toán Fibonacci ngây thơ tính lại nhiều giá trị như `fib(5)`, `fib(4)` trên các nhánh khác nhau. Nếu **ghi nhớ** (*memoization*) những kết quả đã tính, ta có thể tránh lặp công việc.

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fib_memo(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)
~~~

Với lời gọi đơn `fib_memo(n)` từ cache trống và mô hình phép cộng/tra cứu hằng số:

- Có **n+1 bài toán con phân biệt** từ 0 đến n.
- Mỗi giá trị được tính tối đa một lần; thời gian **O(n)** theo số bài toán con.
- Cache giữ O(n) giá trị; ngăn xếp lời gọi cũng sâu O(n); bộ nhớ phụ **O(n)**.

**Chú ý triển khai:** với n rất lớn, Python có thể vượt giới hạn đệ quy và số Fibonacci có nhiều bit, làm tăng chi phí số học và lưu trữ. Bậc O(n) ở đây không phải dự đoán chính xác số byte cần cho toàn bộ các số lớn.

### 10.1. Lập trình động dùng hai biến

Nếu chỉ cần giá trị Fibonacci thứ n và không cần lưu toàn bộ bảng:

~~~python
def fib_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
~~~

Trong mô hình số học chi phí hằng số, phiên bản lặp cần O(n) bước và **O(1) biến phụ**. Như ở phần 8, kích thước bit của các số `a`, `b` vẫn tăng theo n. Ví dụ minh họa một chiến lược giảm **số trạng thái phải giữ**, không tuyên bố RAM vật lý luôn không đổi.

### 10.2. Bảng so sánh chiến lược

| Cách tính Fibonacci | Thời gian theo số phép cộng, tra cứu | Không gian phụ dạng trạng thái |
| --- | --- | --- |
| Đệ quy ngây thơ | Hàm mũ | O(n) stack |
| Đệ quy có memo | O(n) theo số bài toán con | O(n) cache + stack |
| Lặp hai biến | O(n) | O(1) biến |

Các đánh giá này nêu rõ mô hình, chưa tính chi phí phép cộng số nguyên lớn. Một lời giải tối ưu theo một thước đo có thể không tối ưu theo thước đo khác.

## 11. Tra cứu nhiều lần: dùng chỉ mục hoặc bảng băm

Giả sử có **n mã học viên** và phải trả lời **m truy vấn** “mã X có tồn tại không?”. Có hai chiến lược cơ bản.

### 11.1. Duyệt tuần tự mỗi lần

~~~python
def contains_linear(ids: list[str], target: str) -> bool:
    for item in ids:
        if item == target:
            return True
    return False
~~~

Mỗi truy vấn cần **O(n)** phép so sánh ở trường hợp xấu nhất. Tổng m truy vấn có chi phí **O(mn)**; bộ nhớ phụ mỗi truy vấn là O(1) ngoài đầu vào.

### 11.2. Xây một tập băm trước khi truy vấn

~~~python
def answer_membership_queries(
    ids: list[str], queries: list[str]
) -> list[bool]:
    id_set = set(ids)
    return [query in id_set for query in queries]
~~~

Với giả định các thao tác băm và so sánh khóa có chi phí hằng số trung bình:

- Xây `set` từ n mục: **O(n) thời gian kỳ vọng**.
- Mỗi lần hỏi `query in id_set`: **O(1) trung bình/kỳ vọng**.
- m truy vấn: tổng **O(n+m)** theo mô hình kỳ vọng.
- `id_set` cần **O(u)** bộ nhớ phụ, với u là số mã phân biệt (\(u\le n\)); danh sách đầu ra chiếm O(m).

**Giới hạn:** kết quả O(1) không phải bảo đảm xấu nhất tuyệt đối cho mọi cách băm và mọi đầu vào. Va chạm băm, độ dài khóa hoặc tác nhân cố tình tạo dữ liệu bất lợi có thể làm chi phí tăng; các runtime có cơ chế giảm thiểu khác nhau. Đặc biệt, so sánh/băm **chuỗi dài** còn phụ thuộc kích thước chuỗi.

### 11.3. Có nên xây chỉ mục không?

Nếu chỉ có **một truy vấn** trên một danh sách nhỏ, việc duyệt trực tiếp có thể đơn giản và ít RAM hơn việc xây `set`. Nếu có **hàng nghìn truy vấn lặp lại**, khoản đầu tư O(n) để tạo cấu trúc tra cứu thường có ích.

**Đánh đổi:** thêm bộ nhớ và công đoạn chuẩn bị để giảm chi phí truy vấn. Nếu danh sách nguồn thay đổi, còn phải tính **chi phí cập nhật chỉ mục** và bảo đảm chỉ mục phản ánh dữ liệu mới.

## 12. Tìm kiếm nhị phân: O(log n) nhưng có điều kiện

Nếu dữ liệu **đã sắp xếp** theo khóa cần tìm và cho phép truy cập theo chỉ số hiệu quả, có thể dùng tìm kiếm nhị phân.

~~~python
def binary_search(values: list[int], target: int) -> int | None:
    """values phải được sắp xếp không giảm."""
    left, right = 0, len(values) - 1

    while left <= right:
        middle = left + (right - left) // 2
        if values[middle] == target:
            return middle
        if values[middle] < target:
            left = middle + 1
        else:
            right = middle - 1

    return None
~~~

Mỗi lượt loại bỏ khoảng một nửa phạm vi đang xét, nên:

- **Thời gian trường hợp xấu nhất:** O(log n) phép so sánh khóa.
- **Bộ nhớ phụ:** O(1) vì chỉ dùng `left`, `right`, `middle`.
- **Tiền điều kiện:** danh sách đã sắp xếp phù hợp với phép so sánh.

Nếu danh sách **chưa sắp xếp**, phải tính cả chi phí sắp xếp, thường O(n log n) với thuật toán so sánh phù hợp. Nếu chỉ hỏi một lần, duyệt tuyến tính O(n) có thể tốt hơn tổng chi phí “sắp xếp + tìm kiếm”. Nếu phải tra cứu lặp lại nhiều lần trên dữ liệu ít thay đổi, khoản chuẩn bị có thể được bù lại.

### 12.1. Lỗi thường gặp khi ước lượng bộ nhớ

Nếu mỗi lần tìm kiếm tạo các **lát cắt mới** của danh sách (ví dụ slicing trong Python), bộ nhớ không còn O(1) phụ như cách dùng hai chỉ số. Một đoạn mã “trông giống binary search” có thể tạo nhiều bản sao tạm; cần phân tích **cách hiện thực**, không chỉ tên thuật toán.

### 12.2. Bảo đảm về phần tử trùng

Hàm trên trả **một** vị trí có giá trị target, không bảo đảm là vị trí đầu tiên hoặc cuối cùng nếu dữ liệu có phần tử trùng. Muốn tìm **cận dưới** (*lower bound*) hay **cận trên** (*upper bound*), phải thay quy tắc cập nhật khoảng tìm kiếm.

## 13. Duyệt đồ thị: thời gian O(V + E), bộ nhớ O(V)

**BFS** và **DFS** là những ví dụ cho thấy không thể luôn biểu diễn kích thước đầu vào bằng một n duy nhất.

Giả sử đồ thị được lưu bằng **danh sách kề**, với V đỉnh và E cạnh:

- Mỗi đỉnh được đưa vào trạng thái đã phát hiện/đã thăm tối đa một lần, nếu thiết kế đúng.
- Tổng số mục kề được xét là O(E) đối với đồ thị có hướng và O(2E) đối với đồ thị vô hướng được lưu hai chiều, tức vẫn O(E).
- Tổng thời gian **O(V + E)**.
- Tập đã thăm và bảng cha có thể dùng **O(V)** bộ nhớ phụ.
- Hàng đợi BFS có nhiều nhất O(V) đỉnh nếu đánh dấu khi thêm; DFS đệ quy thường dùng O(V) stack trong trường hợp xấu nhất.

**Dữ liệu đồ thị đầu vào** đã chứa O(V + E) mục, không nên cộng lẫn bộ nhớ biểu diễn đồ thị với bộ nhớ phụ của thuật toán khi đang so sánh.

### 13.1. Biểu diễn thay đổi chi phí

Nếu dùng **ma trận kề V × V**, BFS hoặc DFS tìm hàng xóm bằng cách quét toàn bộ một hàng có thể tốn O(V) cho mỗi đỉnh, dẫn đến **O(V²)** thời gian trên toàn bộ đồ thị.

| Cách lưu đồ thị | Bộ nhớ biểu diễn | Chi phí BFS điển hình |
| --- | --- | --- |
| Danh sách kề | O(V + E) | O(V + E) |
| Ma trận kề | O(V²) | O(V²) |

Đồ thị thưa với E gần V thường hưởng lợi đáng kể từ danh sách kề. Đồ thị dày có E gần V² làm hai biểu diễn có cùng bậc bộ nhớ, nhưng khác chi tiết truy cập.

### 13.2. Chi phí thời gian/bộ nhớ còn phụ thuộc yêu cầu đầu ra

Tìm **có đường từ s tới t không** có thể dừng sớm khi đến t. Tìm **một đường** còn cần bảng cha O(V). Tìm **mọi đường đơn** có thể tạo số lượng kết quả rất lớn; không thể đánh giá chi phí chỉ bằng cách nhìn BFS/DFS cơ bản.

## 14. Dữ liệu luồng, tổng hợp và chi phí đầu ra

Giả sử một ứng dụng học tập nhận n lượt tương tác từ API. Nó cần đếm số lượt đạt điểm từ 80 trở lên:

~~~python
def count_passing(score_stream) -> int:
    count = 0
    for score in score_stream:
        if score >= 80:
            count += 1
    return count
~~~

Nếu `score_stream` cung cấp n điểm trong một khoảng xử lý hữu hạn:

- Thời gian là O(n) thao tác xử lý điểm, **chưa tính** chi phí chờ API hoặc I/O.
- Bộ nhớ phụ của hàm là O(1).
- Không nhất thiết phải tải toàn bộ điểm vào một danh sách trong RAM.

Đây là **xử lý theo luồng** (*streaming*). Nếu luồng không có điểm kết thúc, phải đặt bài toán theo **cửa sổ thời gian**, **n phần tử đầu** hoặc một mốc chốt rõ ràng; nếu không hàm sẽ không thể trả về tổng kết cuối cùng.

### 14.1. Lọc và lưu lại mọi phần tử

Nếu yêu cầu trả danh sách k lượt tương tác đạt điều kiện, bộ nhớ đầu ra cần O(k) trong mô hình lưu đồng thời. Nếu chỉ muốn **đếm**, lưu cả danh sách là không cần thiết.

**Chi phí đầu ra là một giới hạn thực:** nếu phải thực sự ghi ra k bản ghi, bản thân việc xuất kết quả cũng tốn ít nhất \(\Omega(k)\) thao tác ghi theo mô hình mỗi bản ghi có kích thước hằng số.

### 14.2. Tránh sao chép không cần thiết

Các thao tác như `values[:]`, `list(values)`, `sorted(values)` hoặc tạo nhiều danh sách trung gian có thể cấp phát O(n) bộ nhớ. Những lời gọi đó không “miễn phí” chỉ vì nằm trên một dòng mã.

Ngược lại, iterator hoặc generator có thể giúp giảm số phần tử tồn tại đồng thời, nhưng phải tính chi phí giữ trạng thái generator, dữ liệu tham chiếu, bộ đệm và quyền truy cập lại dữ liệu nếu cần xử lý nhiều lượt.

## 15. Cơ sở dữ liệu, mạng và bộ nhớ đệm làm thay đổi bài toán chi phí

Phân tích độ phức tạp trong RAM rất hữu ích nhưng **không đủ** để dự báo toàn bộ độ trễ một dịch vụ.

### 15.1. Một truy vấn cơ sở dữ liệu

Giả sử bảng `users` có n hàng và hệ thống tìm người dùng theo `user_id`:

~~~sql
SELECT user_id, display_name
FROM users
WHERE user_id = 12345;
~~~

Không có chỉ mục thích hợp, hệ quản trị có thể cần quét nhiều hoặc toàn bộ hàng để xác định kết quả. Với **chỉ mục** phù hợp, nó có thể tìm kiếm hiệu quả hơn (ví dụ cấu trúc B-tree, hash index tùy hệ quản trị và truy vấn).

Tuy nhiên, không được áp một công thức như “có index là O(1)” cho mọi cơ sở dữ liệu. Chi phí phụ thuộc **loại chỉ mục**, số hàng, số trang đĩa, phân bố khóa, dữ liệu trong cache, kế hoạch thực thi và tính chọn lọc của điều kiện. Chỉ mục cũng tốn bộ nhớ/lưu trữ và chi phí cập nhật khi ghi dữ liệu.

### 15.2. Chi phí mạng

Một thuật toán trong ứng dụng có thể chỉ thực hiện một phép tra cứu O(1) nhưng phải **gọi API qua mạng**:

- Tốn thời gian thiết lập hoặc tái sử dụng kết nối.
- Có độ trễ lượt đi-về (*round-trip time*).
- Phải truyền và giải mã dữ liệu.
- Có thể phải thử lại khi mất gói hoặc dịch vụ lỗi.

Ví dụ 100 yêu cầu API tuần tự có thể chậm hơn rất nhiều so với một yêu cầu trả kết quả theo lô, dù mỗi yêu cầu xử lý nội bộ O(1). Khi phân tích hệ thống phân tán, cần đếm cả **số lượt gọi và lượng dữ liệu truyền**, không chỉ số phép cộng.

### 15.3. Bộ nhớ đệm (*cache*)

Cache lưu kết quả đã tính hoặc dữ liệu hay truy cập để giảm công việc lặp lại:

| Lợi ích | Chi phí và rủi ro |
| --- | --- |
| Truy vấn lặp lại nhanh hơn khi cache hit | Tốn RAM hoặc vùng lưu trữ |
| Giảm yêu cầu tới cơ sở dữ liệu, dịch vụ ngoài | Cần chính sách hết hạn và loại bỏ dữ liệu |
| Giảm độ trễ trung bình | Có thể trả dữ liệu cũ nếu không nhất quán |
| Giảm tính toán lặp lại | Cần đồng bộ khi nhiều tiến trình cập nhật |

Một thuật toán \(\Theta(n)\) với dữ liệu nằm trong cache CPU có thể chạy nhanh hơn thuật toán có ít thao tác toán học hơn nhưng truy cập bộ nhớ ngẫu nhiên nhiều lần. Đó là lý do **mô hình chi phí** và **đo thực nghiệm** nên bổ sung cho nhau.

## 16. Chi phí tăng trưởng so với giới hạn tài nguyên thật

Trong ứng dụng thật, ta thường phải đáp ứng hai loại yêu cầu:

1. **Thuật toán có thể mở rộng:** thời gian và bộ nhớ tăng với dữ liệu theo cách có thể chấp nhận.
2. **Giới hạn vận hành:** chạy trong thời gian, RAM và ngân sách hạ tầng xác định.

Một thuật toán O(n log n) có thể sử dụng quá nhiều bộ nhớ trên một máy có RAM thấp; một thuật toán O(n²) có thể đủ nhanh nếu n luôn nhỏ theo đặc tả.

### 16.1. Ví dụ chọn phương án

Hệ thống cần kiểm tra số ID trùng trong danh sách n phần tử:

- **Đôi vòng lặp:** kiểm tra mọi cặp, thời gian O(n²), bộ nhớ phụ O(1).
- **Dùng `set`:** duyệt một lần, trung bình thời gian O(n), bộ nhớ phụ O(n) theo số ID phân biệt, với giả định tra cứu băm trung bình O(1).
- **Sắp xếp rồi quét:** có thể sắp xếp O(n log n), sau đó so cặp liền kề O(n). Bộ nhớ phụ phụ thuộc cách sắp xếp và yêu cầu **giữ nguyên đầu vào**.

Ví dụ mã:

~~~python
def has_duplicate_with_set(ids: list[str]) -> bool:
    seen = set()
    for item in ids:
        if item in seen:
            return True
        seen.add(item)
    return False


def has_duplicate_without_extra_index(ids: list[str]) -> bool:
    n = len(ids)
    for i in range(n):
        for j in range(i + 1, n):
            if ids[i] == ids[j]:
                return True
    return False
~~~

Cả hai có thể **dừng sớm** nếu gặp trùng. Nhưng trong trường hợp xấu nhất, cách dùng set đánh đổi bộ nhớ lớn hơn để giảm thời gian kỳ vọng. Với ID dạng chuỗi rất dài, chi phí băm và so sánh cũng cần tính theo độ dài khóa.

### 16.2. Đo lường không thay thế phân tích

Muốn đo thực nghiệm có ý nghĩa, nên:

- Chọn nhiều kích thước đầu vào, không chỉ một bộ dữ liệu.
- Giữ điều kiện máy, runtime và loại dữ liệu càng nhất quán càng tốt.
- Phân biệt thời gian **xử lý thuật toán** với thời gian **tải dữ liệu, mạng và ghi kết quả**.
- Lặp phép đo và báo độ biến thiên, không chỉ một kết quả ngẫu nhiên.
- Đo **đỉnh bộ nhớ** nếu mục tiêu là giới hạn RAM; đo bộ nhớ cuối chương trình có thể bỏ sót cấp phát tạm rất lớn.
- So sánh cả **tính đúng** và phạm vi đầu vào; một thuật toán nhanh nhưng trả sai không phải cải tiến.

Khi n tăng, so sánh số liệu với mô hình O(n), O(n log n) hay O(n²) để kiểm tra xu hướng, nhưng nhớ rằng hiệu năng thật có thể xuất hiện ngưỡng chuyển từ cache sang RAM hoặc từ RAM sang đĩa.

## 17. Kiểm thử và tự đối chiếu các khẳng định chi phí

Có thể kiểm tra **tính đúng chức năng** của các đoạn mã minh họa trước khi đo tốc độ:

~~~python
assert sum_numbers([12, 7, 19, 7, 10]) == 55
assert sum_numbers([]) == 0

assert count_equal_pairs([4, 7, 4, 9]) == 1
assert count_equal_pairs([4, 4, 4]) == 3
assert count_equal_pairs([]) == 0

assert find_first([4, 7, 4], 4) == 0
assert find_first([4, 7, 4], 9) is None

assert count_positive([-2, 0, 3, 5]) == 2
assert select_positive([-2, 0, 3, 5]) == [3, 5]
assert has_positive([-2, 0, 3, 5]) is True
assert has_positive([]) is False

assert binary_search([1, 3, 7, 9], 7) == 2
assert binary_search([1, 3, 7, 9], 8) is None

assert factorial_iterative(5) == 120
assert fib_iterative(10) == 55
assert has_duplicate_with_set(["A", "B", "A"]) is True
assert has_duplicate_without_extra_index(["A", "B"]) is False
~~~

**Các kiểm thử này là ví dụ để người học chạy**, không phải báo cáo kết quả kiểm thử đã thực thi trên một hệ thống cụ thể.

**Tính đúng chức năng và độ phức tạp là hai việc khác nhau:** các câu `assert` giúp tìm lỗi kết quả nhưng **không chứng minh** O(n) hay O(n²). Muốn khẳng định bậc tăng trưởng, cần lập luận dựa vào số bước, quan hệ truy hồi hoặc giới hạn cấu trúc dữ liệu.

### 17.1. Bảng phân tích nhanh

| Đoạn mã | Số lượt thao tác chính | Thời gian | Bộ nhớ phụ |
| --- | --- | --- | --- |
| Một vòng `for` qua n số, tính tổng | n | \(\Theta(n)\) | \(\Theta(1)\) |
| Hai vòng độc lập lần lượt qua n và m | n + m | \(\Theta(n+m)\) | \(\Theta(1)\) |
| Duyệt mọi cặp chỉ số i < j | n(n−1)/2 | \(\Theta(n^2)\) | \(\Theta(1)\) |
| Mỗi lượt chia n cho 2 đến khi ≤ 1 | \(\lfloor\log_2n\rfloor\) với n≥1 | \(\Theta(\log n)\) theo giá trị n | \(\Theta(1)\) |
| Đệ quy tuyến tính sâu n | O(n) lời gọi | O(n) trong mô hình bước đơn giản | O(n) stack |
| Lọc k phần tử từ n phần tử | n lần kiểm tra | \(\Theta(n)\) | O(k) nếu tính danh sách đầu ra |

Trong bảng, mỗi dòng dùng **giả định thao tác cơ bản có chi phí hằng số**; khi dữ liệu là chuỗi lớn hoặc số nguyên dài nhiều bit, cần phân tích chi tiết hơn.

## 18. Những lỗi phân tích chi phí thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Thấy hai vòng `for` là mặc định O(n²) | Phân tích sai hai vòng nối tiếp | Đếm tổng lượt chạy thực sự |
| Lấy thời gian mili giây của một lần chạy làm Big-O | Không dự đoán được khi đầu vào tăng | Lập hàm số thao tác theo kích thước |
| Nói Big-O luôn là thời gian xấu nhất | Nhầm ký hiệu chặn với loại trường hợp | Tách hàm best/worst/average trước |
| Gắn O(1) cho phép đọc API hoặc so sánh chuỗi dài | Bỏ qua kích thước dữ liệu và I/O | Nêu rõ mô hình chi phí |
| Xem thao tác `list(values)` không tốn gì | Bỏ qua O(n) sao chép và bộ nhớ | Tính cả dữ liệu trung gian |
| Gọi đệ quy là O(1) bộ nhớ vì chỉ có vài biến mỗi hàm | Bỏ qua stack sâu | Tính số frame tồn tại đồng thời |
| Nhầm bộ nhớ phụ với tổng RAM | So sánh không cùng chuẩn | Công bố rõ input/output/auxiliary |
| Cho rằng O(log n) tốt hơn O(n) trong mọi lần chạy | Bỏ qua chi phí chuẩn bị và hằng số | Xét điều kiện đầu vào và số truy vấn |
| Dùng O(1) worst-case cho hash table | Bỏ qua va chạm và chi phí băm khóa | Ghi “trung bình/kỳ vọng” khi thích hợp |
| Nhầm tổng số lời gọi đệ quy với độ sâu stack | Đánh giá sai bộ nhớ | Phân biệt số nút cây gọi và số frame đang mở |
| Dùng thời gian xử lý CPU để suy độ trễ hệ thống | Bỏ qua mạng, đĩa, khóa DB và hàng đợi | Xác định chỉ số cần tối ưu |
| Chọn thuật toán không tính tính đúng và cập nhật dữ liệu | Nhanh nhưng sai hoặc dùng chỉ mục cũ | Kiểm tra đặc tả và tính nhất quán |

## 19. Bài tập vận dụng

### Bài 1 — Phân tích vòng lặp

Cho:

~~~python
def mystery_a(n):
    count = 0
    for i in range(n):
        count += 1
    for j in range(n):
        count += 1
    return count
~~~

Hỏi: với n không âm, có bao nhiêu phép cộng vào `count`? Thời gian và bộ nhớ phụ là bậc nào?

*Đáp án đối chiếu:* đúng 2n lần; thời gian \(\Theta(n)\), bộ nhớ phụ \(\Theta(1)\) trong mô hình đang dùng.

### Bài 2 — Vòng lặp tam giác

Với đoạn `count_equal_pairs`, giả sử n = 5. Hãy liệt kê số lượt vòng trong khi i = 0, 1, 2, 3, 4; tính tổng và đối chiếu công thức \(n(n-1)/2\).

*Đáp án đối chiếu:* 4 + 3 + 2 + 1 + 0 = 10 phép so sánh cặp.

### Bài 3 — Tính bộ nhớ

Một hàm nhận danh sách 1.000.000 số, tính tổng bằng một biến và trả một số. Nếu danh sách đã tồn tại sẵn trong RAM, tại sao nói “O(1) bộ nhớ phụ” vẫn đúng nhưng nói “toàn chương trình dùng O(1) RAM” là sai?

### Bài 4 — Lọc so với đếm

Viết hai hàm: một hàm đếm số học viên đạt điểm ít nhất 80, một hàm trả **danh sách** các học viên ấy. Với n học viên và k người đạt ngưỡng, phân tích thời gian, bộ nhớ phụ và bộ nhớ đầu ra.

### Bài 5 — Tìm kiếm tuyến tính và nhị phân

Một danh sách 100.000 mã số chưa sắp xếp, chỉ có **một** truy vấn tra cứu. Có nên sắp xếp toàn bộ trước không? Nếu có 100.000 truy vấn và dữ liệu ít đổi thì sao? Hãy so sánh chi phí chuẩn bị, thời gian truy vấn và bộ nhớ.

### Bài 6 — Hai tham số n, m

Một hàm duyệt n người dùng; với mỗi người, duyệt toàn bộ m quyền truy cập để kiểm tra quan hệ. Phân tích bậc thời gian theo cả n và m. Nếu thay bằng hai lượt độc lập, một qua người dùng và một qua quyền, bậc mới là gì?

*Đáp án đối chiếu:* vòng lặp lồng nhau O(nm), hai lượt nối tiếp O(n+m), giả định thao tác mỗi cặp O(1).

### Bài 7 — Khấu hao

Giải thích tại sao một lần mở rộng mảng động có thể sao chép O(n) phần tử nhưng một chuỗi n lần thêm vẫn có chi phí tổng O(n) khi sức chứa được nhân đôi lúc đầy.

### Bài 8 — Đệ quy

So sánh `fib_naive(20)` và `fib_memo(20)` về số bài toán con lặp lại. Vì sao memoization thường dùng thêm O(n) bộ nhớ nhưng giúp giảm số phép tính? Nếu chỉ cần kết quả cuối, tại sao phiên bản hai biến lại tiết kiệm trạng thái?

### Bài 9 — Đồ thị

Đồ thị có V = 10.000 đỉnh và E = 20.000 cạnh. So sánh bộ nhớ biểu diễn bằng danh sách kề và ma trận kề ở mức bậc tăng trưởng. BFS có thời gian bậc nào trên từng biểu diễn?

### Bài 10 — Truy vấn cơ sở dữ liệu

Một bảng có hàng triệu bản ghi. Hãy nêu vì sao thuật toán tra cứu trong ứng dụng bằng `set` và tra cứu bằng chỉ mục DB có thể có các đánh đổi khác nhau về bộ nhớ, dữ liệu mới cập nhật, số lượt mạng và tính nhất quán.

### Bài 11 — Chi phí bit

Một thuật toán chạy N lần với N được đọc từ một số nguyên nhị phân dài b bit. Hãy diễn đạt chi phí theo N và theo b. Vì sao “O(N) thời gian” không tự động là “đa thức theo số bit đầu vào”?

### Bài 12 — Đánh giá dữ liệu thực nghiệm

Giả sử một chương trình chạy mất 2 ms với n = 1.000, 4 ms với n = 2.000 và 8 ms với n = 4.000. Có thể kết luận chắc chắn thuật toán là \(\Theta(n)\) không? Hãy nêu các yếu tố và phép thử bổ sung cần thiết.

*Gợi ý:* Dữ liệu tương thích với xu hướng tuyến tính trong ba điểm đo, nhưng không chứng minh được bậc tiệm cận của thuật toán với mọi đầu vào.

## 20. Checklist khi phân tích chi phí thuật toán

1. **Đầu vào có kích thước gì?** Một n hay nhiều tham số n, m, V, E?
2. **Đang đo tài nguyên nào?** Thao tác CPU, byte RAM, I/O, số yêu cầu mạng hay độ trễ?
3. **Mô hình chi phí đã nói rõ chưa?** Phép toán trên số nguyên lớn hoặc chuỗi dài có thực sự hằng số không?
4. **Vòng lặp nối tiếp hay lồng nhau?** Số lượt chạy cụ thể là bao nhiêu?
5. **Có dừng sớm, nhánh điều kiện hoặc dữ liệu đặc biệt?** Đang xét best/worst/average?
6. **Đệ quy có bao nhiêu bài toán con và sâu bao nhiêu frame?**
7. **Chi phí đầu vào, đầu ra và bộ nhớ phụ được tách rõ chưa?** Có sao chép trung gian không?
8. **Ký hiệu O, Ω, Θ có dùng đúng?** Chặn trên có quá lỏng so với điều đã biết không?
9. **Có chi phí chuẩn bị hay cập nhật chỉ mục/cache?** Lợi ích có cần nhiều truy vấn mới bù được không?
10. **Cấu trúc dữ liệu có thay đổi chi phí không?** Mảng, danh sách liên kết, bảng băm hay đồ thị?
11. **Đo thực nghiệm có tách CPU, I/O, mạng và độ trễ ngoài chưa?**
12. **Thuật toán có đúng đặc tả và giới hạn hệ thống thực tế không?** Hiệu năng không thể thay thế tính đúng.

## Ghi nhớ

- **Chi phí thời gian** mô tả lượng công việc theo kích thước đầu vào; **chi phí bộ nhớ** mô tả lượng lưu trữ cần thiết. Cần xác định rõ mô hình và đơn vị đang đo.
- **O** là chặn trên, **Ω** là chặn dưới, **Θ** là chặn chặt. Các ký hiệu không tự đồng nghĩa với trường hợp tốt nhất, xấu nhất hay trung bình.
- Vòng lặp **nối tiếp** thường cộng chi phí; vòng lặp **lồng nhau** thường nhân số lượt nhưng phải xem giới hạn thực tế; chia đôi phạm vi thường tạo bậc logarit.
- **Bộ nhớ phụ** không đồng nhất **tổng RAM**. Đừng quên đầu vào, đầu ra, danh sách tạm và **stack đệ quy**.
- Có thể đổi **bộ nhớ lấy thời gian** bằng cache, memoization, set hoặc chỉ mục; cũng có thể giảm RAM bằng vòng lặp, xử lý luồng hoặc không giữ đầu ra trung gian.
- Độ phức tạp giúp so sánh **xu hướng tăng trưởng**, còn tốc độ ứng dụng thật phụ thuộc hằng số, truy cập bộ nhớ, I/O, mạng, cơ sở dữ liệu và môi trường chạy.
- Đánh giá thuật toán tốt cần cả **chứng minh/giải thích tính đúng**, **phân tích chi phí** và **kiểm thử/đo đạc trên những dữ liệu đại diện**.

**Câu hỏi tự kiểm tra:** Nếu một hàm có thời gian O(n) và bộ nhớ phụ O(1), bạn có thể kết luận nó luôn nhanh, luôn ít RAM và luôn tốt hơn một hàm O(log n) nhưng dùng thêm O(n) bộ nhớ hay không? Hãy nêu những giả định, phạm vi đầu vào và mục tiêu hệ thống cần làm rõ trước khi chọn.
