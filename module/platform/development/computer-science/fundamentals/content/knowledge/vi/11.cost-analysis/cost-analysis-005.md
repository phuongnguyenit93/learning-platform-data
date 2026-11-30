# Tăng trưởng hằng số, logarit, tuyến tính, đa thức và hàm mũ

Một chương trình xử lý 100 bản ghi rất nhanh chưa chắc xử lý được 10 triệu bản ghi. Nếu tăng số bản ghi gấp 10 khiến số thao tác tăng khoảng 10 lần, chương trình có hành vi khác căn bản với thuật toán khiến số thao tác tăng 100 lần. Đối với một thuật toán duyệt mọi tập con, chỉ thêm một phần tử còn có thể làm số trường hợp cần thử **tăng gấp đôi**.

**Phân tích tăng trưởng của hàm chi phí** cho phép dự đoán khả năng mở rộng của một cách giải. Ta nghiên cứu các lớp **hằng số, logarit, tuyến tính, đa thức, hàm mũ**, và các mức rất phổ biến ở giữa như **n log n**.

Bài thuộc chương **Phân tích chi phí** của **COMPUTER_SCIENCE_FUNDAMENTALS**, xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp. Các ví dụ kết nối với cách chương trình thực sự chạy trên hệ điều hành, truy vấn cơ sở dữ liệu và trao đổi qua mạng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **kích thước đầu vào** và phân biệt nó với **giá trị số của tham số** hoặc thời gian đo.
2. Giải thích chính xác ký hiệu **O lớn, Ω lớn và Θ lớn**.
3. Nhận diện tăng trưởng **O(1), O(log n), O(n), O(n log n), O(n²), O(n³), O(n^k), O(c^n)** khi các giả định phù hợp.
4. Đếm chi phí của các vòng lặp liên tiếp, lồng nhau, tăng theo cấp số nhân và lời gọi đệ quy.
5. Phân biệt trường hợp **tốt nhất, trung bình, xấu nhất**, chi phí **khấu hao** và chi phí **kỳ vọng**.
6. Ước lượng cả **thời gian** và **bộ nhớ phụ**, bao gồm chi phí sao chép hoặc ngăn xếp lời gọi.
7. Hiểu vì sao thuật toán theo trị số W có thể là **giả đa thức** theo số bit biểu diễn W.
8. Đánh giá thuật toán theo số truy vấn, tài nguyên RAM, I/O, bộ nhớ cache và độ trễ mạng.
9. Lập luận lựa chọn giải pháp khi quy mô dữ liệu thay đổi, kiểm thử và đo thực tế để đối chiếu lý thuyết.

## 2. Chi phí T(n) biểu diễn điều gì?

### 2.1. Kích thước đầu vào

Giả sử thuật toán nhận dãy n phần tử. Ta viết:

\[
T(n)=\text{số đơn vị công việc cần thực hiện trên đầu vào kích thước }n.
\]

Tùy mô hình, một đơn vị có thể là phép so sánh hai số có kích thước bị chặn, phép cộng, hoặc truy cập một phần tử mảng. T(n) **không nhất thiết là số giây** và không có nghĩa mọi phép toán trên máy thật tốn cùng một khoảng thời gian.

Không phải mọi bài toán chỉ có một n:

| Bài toán | Biến kích thước tự nhiên |
| --- | --- |
| Duyệt mảng | n phần tử |
| Duyệt ma trận | r hàng, c cột |
| Đồ thị | V đỉnh, E cạnh |
| Xử lý n truy vấn trên bảng m dòng | n và m |
| Balo 0/1 | n món, sức chứa nguyên W |
| Cấu trúc cây | N nút và độ sâu d |
| Xử lý số nguyên lớn | b bit biểu diễn |

Nếu thay đổi định nghĩa n, biểu thức độ phức tạp có thể thay đổi. Do đó **phải nói n đại diện cho cái gì**.

### 2.2. Hai loại chi phí cần phân biệt

- **Thời gian (time complexity):** Số đơn vị công việc khi đầu vào tăng.
- **Không gian (space complexity):** Dung lượng lưu trữ cần thiết khi đầu vào tăng.

Ví dụ, một cách giải có thể dùng **O(n)** thời gian và **O(n)** bộ nhớ phụ vì tạo một tập tra cứu. Một cách khác dùng **O(n²)** thời gian nhưng **O(1)** bộ nhớ phụ vì thử các cặp bằng hai chỉ số.

Không được gọi cách thứ nhất là “nhanh hơn trong mọi điều kiện” nếu hệ thống không đủ RAM.

### 2.3. Mô hình và máy tính thật

Trong mô hình RAM cơ bản, truy cập một vị trí mảng hợp lệ và cộng hai số vừa một từ máy thường được xem là O(1). Nhưng trong thực tế:

- Truy cập dữ liệu rải rác có thể gây **cache miss**.
- Phép cộng số nguyên có hàng triệu bit cần nhiều thao tác.
- Đọc tệp và gọi HTTP có độ trễ không giống phép toán CPU.
- Hệ điều hành có thể tạm dừng tiến trình hoặc chuyển lịch luồng.
- Cơ sở dữ liệu có thể dùng chỉ mục hoặc phải quét toàn bảng.

Ký hiệu tăng trưởng giúp nắm **xu hướng khi quy mô tăng**; đo thực tế giúp đánh giá **hằng số và điều kiện triển khai**.

## 3. Ký hiệu tiệm cận: O, Ω và Θ

### 3.1. O lớn — chặn trên

Ta nói \(T(n)\in O(g(n))\) nếu tồn tại \(c>0,n_0\) sao cho:

\[
0\le T(n)\le c\,g(n)\quad\text{với mọi }n\ge n_0.
\]

Nghĩa là khi n đủ lớn, T(n) **không tăng nhanh hơn một bội số hằng** của g(n).

Ví dụ:

\[
T(n)=3n^2+8n+5.
\]

Với n≥1, ta có \(n\le n^2\) và \(1\le n^2\), nên:

\[
3n^2+8n+5\le16n^2.
\]

Vì thế T(n) thuộc O(n²).

**O không tự có nghĩa “đúng bằng” hoặc “tăng sát bằng”.** T(n)=n cũng thuộc O(n²), nhưng mô tả O(n²) không phải bậc chặt nhất cho T(n)=n.

### 3.2. Ω lớn — chặn dưới

Ta nói \(T(n)\in\Omega(g(n))\) nếu tồn tại \(c>0,n_0\) sao cho:

\[
T(n)\ge c\,g(n)\quad(n\ge n_0).
\]

Với T(n) ở trên, \(T(n)\ge3n^2\), nên T(n) thuộc Ω(n²).

Chặn dưới cho biết chi phí **ít nhất tăng đến mức nào** đối với hàm T đang xét, theo điều kiện đã xác định.

### 3.3. Θ lớn — chặn chặt

Ta nói \(T(n)\in\Theta(g(n))\) khi tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
c_1g(n)\le T(n)\le c_2g(n)\quad(n\ge n_0).
\]

Hay nói cách khác, T(n) vừa thuộc O(g(n)) vừa thuộc Ω(g(n)).

Ví dụ:

\[
3n^2\le3n^2+8n+5\le16n^2\quad(n\ge1).
\]

Do đó:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

Trong giao tiếp lập trình, đôi khi người ta dùng “O(n²)” để nói ngắn gọn về bậc tăng trưởng. Khi cần phát biểu toán học **chặt**, hãy dùng Θ nếu đã chứng minh cả hai phía.

### 3.4. O không đồng nghĩa worst-case

O là ký hiệu chặn trên của **một hàm chi phí**; hàm ấy có thể mô tả trường hợp tốt nhất, trung bình, xấu nhất hoặc một loại chi phí khác.

Chẳng hạn một thuật toán tìm kiếm có:

- Trường hợp tốt nhất: Θ(1).
- Trường hợp xấu nhất: Θ(n).
- Trường hợp trung bình: Θ(n) **với mô hình phân bố phù hợp**.

Khi nói “tìm kiếm tuyến tính là O(n)”, thường ngầm hiểu **chặn thời gian trường hợp xấu**, nhưng phải nói rõ khi sự khác biệt quan trọng.

## 4. Thứ bậc tăng trưởng

Với các hằng số k>0, c>1 cố định:

\[
1\ll\log n\ll n\ll n\log n\ll n^2\ll n^3\ll c^n.
\]

Quan hệ trên là sơ đồ cho những hàm đại diện, không phải nói **mọi đa thức** đều nằm đúng giữa n³ và cⁿ. Tổng quát hơn:

\[
(\log n)^a=o(n^\varepsilon)
\quad\text{và}\quad
n^k=o(c^n)
\]

với mọi hằng số dương a, ε, k và c>1. Ký hiệu \(o\) nghĩa là tỷ số hai hàm tiến về 0 khi n tăng vô hạn.

### 4.1. Bảng định lượng

Các giá trị dưới đây là **số thao tác lý tưởng**, không phải thời gian chạy thực tế. Logarit lấy cơ số 2.

| n | Hằng số 1 | \(\log_2 n\) | n | \(n\log_2n\) | \(n^2\) | \(n^3\) | \(2^n\) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 1 | ≈3,32 | 10 | ≈33,2 | 100 | 1.000 | 1.024 |
| 20 | 1 | ≈4,32 | 20 | ≈86,4 | 400 | 8.000 | 1.048.576 |
| 40 | 1 | ≈5,32 | 40 | ≈212,9 | 1.600 | 64.000 | 1.099.511.627.776 |

Khi tăng n từ 20 lên 40:

- n tăng 2 lần.
- n² tăng 4 lần.
- n³ tăng 8 lần.
- \(2^n\) tăng \(2^{20}=1.048.576\) lần.

Mức tăng rất nhanh của hàm mũ là nguyên nhân khiến một chương trình vét cạn hợp lý với n=20 có thể gần như không thể chạy với n=40.

### 4.2. Sơ đồ ghi nhớ

~~~mermaid
flowchart TD
    C["Hằng số: O(1)"] --> L["Logarit: O(log n)"]
    L --> N["Tuyến tính: O(n)"]
    N --> NL["Gần tuyến tính: O(n log n)"]
    NL --> P["Đa thức: O(n²), O(n³), O(n^k)"]
    P --> E["Hàm mũ: O(c^n), c > 1"]
~~~

Sơ đồ là một cách **so sánh xu hướng** của các ví dụ điển hình, không phải một thứ tự bắt buộc của các thuật toán hoặc khẳng định mọi O(n^k) đều có cùng một mức tăng.

## 5. Tăng trưởng hằng số — O(1)

Một đoạn chương trình O(1) theo n có số bước bị chặn khi n tăng, trong mô hình chi phí đã chọn.

~~~python
def phan_tu_thu_ba(a):
    if len(a) < 3:
        return None
    return a[2]
~~~

Với danh sách có truy cập ngẫu nhiên, lấy phần tử a[2] không cần duyệt tất cả n phần tử: thời gian O(1) theo **độ dài danh sách**.

### 5.1. Điều gì được coi là hằng số?

- Đọc một giá trị tại vị trí chỉ số hợp lệ của mảng.
- So sánh hai số có kích thước biểu diễn bị chặn.
- Gán biến và thực hiện một số lượng phép toán cố định.
- Một số thao tác stack trên cách hiện thực phù hợp; **append vào mảng động** có thể O(1) **khấu hao**, không phải mọi lần đều O(1).

### 5.2. O(1) không có nghĩa “một bước”

Đoạn tính gồm 100 phép toán cố định vẫn là O(1). O(1) không bảo đảm thời gian ít hơn mọi O(log n) hay O(n) với đầu vào nhỏ; hằng số ẩn có thể rất lớn.

Ngoài ra, nếu “một phép toán” thực ra gọi dịch vụ mạng hoặc xử lý số nguyên khổng lồ, giả định nó O(1) có thể không phù hợp. **Phải nêu rõ đơn vị chi phí.**

## 6. Tăng trưởng logarit — O(log n)

Logarit xuất hiện khi mỗi bước **thu hẹp không gian tìm kiếm theo một tỷ lệ**, ví dụ chia đôi, hoặc khi một biến **tăng theo một hệ số**.

### 6.1. Chia đôi cho đến 1

~~~python
def so_buoc_chia_doi(n):
    if type(n) is not int or n < 1:
        raise ValueError("n phai la so nguyen duong")

    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps


print(so_buoc_chia_doi(1))     # 0
print(so_buoc_chia_doi(8))     # 3
print(so_buoc_chia_doi(1000))  # 9
~~~

Với n≥1, vòng lặp chạy \(\lfloor\log_2 n\rfloor\) lần. Trong mô hình word-RAM với phép chia số máy O(1), thời gian O(log n), bộ nhớ phụ O(1).

### 6.2. Nhân đôi đến khi đạt ngưỡng

~~~python
def so_lan_nhan_doi(n):
    if type(n) is not int or n < 1:
        raise ValueError("n phai la so nguyen duong")

    x = 1
    steps = 0
    while x < n:
        x *= 2
        steps += 1
    return steps


print(so_lan_nhan_doi(16))  # 4
print(so_lan_nhan_doi(17))  # 5
~~~

Sau k bước, x=2ᵏ, nên cần \(\lceil\log_2 n\rceil\) bước để đạt hoặc vượt n.

### 6.3. Tìm kiếm nhị phân

Trong một mảng **đã sắp xếp**, so sánh với phần tử giữa cho phép loại khoảng một nửa số ứng viên sau mỗi bước.

~~~python
def binary_search(a, target):
    left, right = 0, len(a) - 1

    while left <= right:
        mid = left + (right - left) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return None


print(binary_search([2, 4, 8, 16, 32], 16))  # 3
~~~

Với dữ liệu có thứ tự và truy cập a[mid] trong O(1), thuật toán dùng O(log n) thời gian, O(1) bộ nhớ phụ.

Nếu **phải sắp trước**, tổng chi phí gồm cả tiền xử lý sắp xếp; không được chỉ báo O(log n) cho toàn bộ công việc.

### 6.4. Cơ số của logarit

Đổi cơ số:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Với a,b>1 cố định, \(1/\log_b a\) là hằng số. Vì vậy:

\[
O(\log_2 n)=O(\log_{10}n)=O(\ln n).
\]

Khi tính chính xác số bước, cơ số vẫn quan trọng. Nhưng về **lớp tăng trưởng tiệm cận**, các cơ số cố định lớn hơn 1 tương đương nhau.

## 7. Tăng trưởng tuyến tính — O(n)

Thuật toán tuyến tính thường thực hiện số bước tỷ lệ với số phần tử đầu vào.

### 7.1. Duyệt một lượt

~~~python
def find_max(a):
    if not a:
        raise ValueError("Mang rong")

    best = a[0]
    for i in range(1, len(a)):
        if a[i] > best:
            best = a[i]
    return best
~~~

Với n≥1, chương trình thực hiện n−1 phép so sánh. Theo mô hình so sánh số có kích thước bị chặn, thời gian Θ(n), bộ nhớ phụ O(1).

### 7.2. Hai vòng lặp liên tiếp

~~~python
def thong_ke(a):
    total = 0
    for x in a:
        total += x

    positives = 0
    for x in a:
        if x > 0:
            positives += 1

    return total, positives
~~~

Có hai vòng, mỗi vòng duyệt n phần tử. Tổng số lượt khoảng \(2n\):

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

**Hai vòng lặp không tự động là O(n²)**. Phải xem chúng nối tiếp hay lồng nhau và số lượt thực tế.

### 7.3. Chi phí đầu ra

Nếu một tác vụ phải **ghi ra đủ n phần tử** có kích thước bị chặn, lượng công việc xuất dữ liệu có chặn dưới Ω(n). Nhưng không phải thuật toán nào cũng phải đọc toàn bộ n phần tử; một phép truy cập theo chỉ số có thể chỉ cần O(1).

## 8. Gần tuyến tính — O(n log n)

Độ phức tạp O(n log n) thường gặp trong sắp xếp và một số thuật toán chia để trị.

### 8.1. Merge sort

Merge sort:

1. Chia dãy thành hai nửa.
2. Sắp xếp từng nửa.
3. Gộp hai dãy đã sắp bằng một lượt duyệt.

Truy hồi:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Có khoảng \(\log_2n\) mức chia, mỗi mức tổng công việc Θ(n), nên:

\[
T(n)=\Theta(n\log n).
\]

Với mảng, các phiên bản merge sort phổ biến còn cần O(n) bộ nhớ phụ.

### 8.2. Cận dưới sắp xếp bằng so sánh

Với n phần tử phân biệt, có n! hoán vị. Nếu thuật toán chỉ dùng kết quả so sánh để phân biệt thứ tự, một cây quyết định có độ sâu h nhận tối đa \(2^h\) tình huống, nên:

\[
2^h\ge n!
\quad\Rightarrow\quad
h\ge\log_2(n!)=\Theta(n\log n).
\]

Đây là cận dưới **trường hợp xấu** của mô hình sắp xếp tổng quát chỉ dựa trên so sánh.

Cận dưới này không cấm counting sort trên khóa nguyên trong một miền nhỏ đạt O(n+K): thuật toán đó **khai thác thêm cấu trúc biểu diễn khóa** ngoài phép so sánh tổng quát.

### 8.3. Chia đôi chưa đủ để kết luận O(n log n)

Nếu chia làm hai nhưng phải thực hiện O(n²) công việc tại mỗi tầng, tổng không còn O(n log n). Cần biết:

- Số bài toán con mỗi mức.
- Kích thước của chúng.
- Chi phí của bước kết hợp.

Chỉ từ câu “chia để trị” không suy ra một công thức tăng trưởng duy nhất.

## 9. Tăng trưởng đa thức — O(n^k)

Một thuật toán bị chặn bởi \(O(n^k)\) với k **cố định** thuộc lớp thời gian đa thức theo n. Các mức tiêu biểu: n², n³, n⁴.

Điều đó không có nghĩa mọi thuật toán đa thức đều thực tế: n¹⁰ có thể quá lớn. Ngược lại, một bài toán hàm mũ với n chỉ bằng 12 có thể giải rất nhanh.

### 9.1. Hai vòng lặp độc lập lồng nhau

~~~python
def dem_cap_co_thu_tu(a):
    count = 0
    for i in range(len(a)):
        for j in range(len(a)):
            count += 1
    return count
~~~

Với mỗi i, vòng j chạy n lần: đúng n² lần tăng count, thời gian Θ(n²).

### 9.2. Vòng trong phụ thuộc vòng ngoài

~~~python
def dem_cap_khac_chi_so(a):
    count = 0
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            count += 1
    return count
~~~

Tổng lượt:

\[
(n-1)+(n-2)+\cdots+1+0
=\frac{n(n-1)}{2}.
\]

Do đó cũng là Θ(n²), dù vòng trong không chạy đủ n lần ở mọi lượt vòng ngoài.

### 9.3. Ba vòng lặp

~~~python
def dem_bo_ba(n):
    count = 0
    for i in range(n):
        for j in range(n):
            for k in range(n):
                count += 1
    return count
~~~

Đúng n³ lần tăng count: Θ(n³). Với n=1.000, con số là một tỷ lần, có thể rất tốn thời gian tùy môi trường.

### 9.4. Lồng nhau chưa chắc n²

~~~python
def hai_con_tro(a):
    n = len(a)
    left = 0
    right = 0

    while left < n:
        while right < n and right < left + 3:
            right += 1
        left += 1
~~~

Cả left và right **chỉ tăng**, mỗi biến tối đa n lần trên toàn hàm. Vì thế tổng số lần lặp O(n), mặc dù có while trong while.

Phải **đếm tổng thao tác**, không nhân n² theo hình dạng cú pháp.

### 9.5. Nhiều chiều

Với ma trận r × c, duyệt mỗi ô một lần thường mất Θ(rc), **không phải tự động Θ(n²)** nếu chưa quy định r và c bằng hoặc tỉ lệ với n.

Với đồ thị, BFS dùng danh sách kề có thời gian O(V+E), chứ không chỉ O(V) hay O(E) một cách tùy tiện.

## 10. Tăng trưởng hàm mũ — O(c^n)

Hàm mũ xuất hiện khi **số trường hợp nhân lên theo mỗi phần tử**. Với c>1 cố định, \(c^n\) tăng nhanh hơn mọi \(n^k\) có k cố định khi n đủ lớn.

### 10.1. Duyệt tất cả tập con

Với n phần tử, mỗi phần tử có hai lựa chọn **chọn hoặc bỏ**, nên tổng số tập con là:

\[
2^n.
\]

Với tập {A,B,C}, có 8 tập con:

~~~text
{}
{A}
{B}
{C}
{A,B}
{A,C}
{B,C}
{A,B,C}
~~~

Nếu phải thử từng tập con để kiểm tra một điều kiện, số ứng viên là \(2^n\).

### 10.2. Cây đệ quy nhị phân

~~~python
def dem_tap_con_bang_de_quy(n):
    if type(n) is not int or n < 0:
        raise ValueError("n phai la so nguyen khong am")

    def dfs(i):
        if i == n:
            return 1
        return dfs(i + 1) + dfs(i + 1)

    return dfs(0)


print(dem_tap_con_bang_de_quy(3))   # 8
print(dem_tap_con_bang_de_quy(10))  # 1024
~~~

Cây lời gọi có hai nhánh trên mỗi trong n tầng: Θ(2ⁿ) thời gian, O(n) độ sâu ngăn xếp.

Đoạn mã **cố ý mô phỏng việc liệt kê nhánh**. Nếu mục tiêu chỉ là trả số tập con, tính \(2^n\) trực tiếp tốt hơn nhiều. Phải phân biệt **chi phí của thuật toán được viết** và **yêu cầu thực sự của bài toán**.

Nếu bắt buộc **xuất mỗi tập con thành một danh sách phần tử**, tổng kích thước đầu ra là Θ(n2ⁿ), vì mỗi phần tử xuất hiện trong đúng \(2^{n-1}\) tập con.

### 10.3. Fibonacci đệ quy ngây thơ

~~~python
def fibonacci_naive(n):
    if n <= 1:
        return n
    return fibonacci_naive(n - 1) + fibonacci_naive(n - 2)
~~~

Hàm này tính lại nhiều trạng thái, nên thời gian tăng theo hàm mũ. Có chặn trên O(2ⁿ); phân tích chặt trong mô hình phép cộng O(1) cho thời gian Θ(\(\varphi^n\)), với \(\varphi=(1+\sqrt5)/2\). Bộ nhớ ngăn xếp O(n).

### 10.4. Memoization có thể giảm hàm mũ

~~~python
from functools import lru_cache

@lru_cache(maxsize=None)
def fibonacci_memo(n):
    if n <= 1:
        return n
    return fibonacci_memo(n - 1) + fibonacci_memo(n - 2)
~~~

Mỗi trạng thái từ 0 đến n được tính một lần: O(n) thời gian và O(n) bộ nhớ cache/call stack **nếu giả định phép cộng số là O(1)**. Với các số Fibonacci lớn có nhiều bit, tổng chi phí bit-level cao hơn; Python cũng có giới hạn độ sâu đệ quy.

Nếu cần n lớn, một phiên bản lặp hoặc thuật toán chuyên biệt có thể phù hợp hơn.

### 10.5. Giai thừa là mức tăng khác

Duyệt mọi hoán vị n phần tử có **n!** khả năng.

| n | \(2^n\) | \(n!\) |
| ---: | ---: | ---: |
| 5 | 32 | 120 |
| 10 | 1.024 | 3.628.800 |
| 15 | 32.768 | 1.307.674.368.000 |

Giai thừa tăng nhanh hơn \(c^n\) với mọi c>1 cố định khi n đủ lớn. Không nên gộp “duyệt mọi tập con” và “duyệt mọi hoán vị” thành cùng một ước lượng 2ⁿ.

## 11. Nhìn vòng lặp để suy ra tăng trưởng

### 11.1. Liên tiếp là cộng

~~~python
for i in range(n):
    thao_tac_a(i)

for j in range(n):
    thao_tac_b(j)
~~~

Nếu mỗi thao tác O(1), tổng Θ(n)+Θ(n)=Θ(n).

### 11.2. Lồng độc lập là nhân

~~~python
for i in range(n):
    for j in range(n):
        thao_tac(i, j)
~~~

Nếu thao_tac O(1), tổng Θ(n²).

### 11.3. Mỗi lượt trong chia đôi

~~~python
for i in range(n):
    j = 1
    while j < n:
        thao_tac(i, j)
        j *= 2
~~~

Vòng ngoài n lần; mỗi lượt có khoảng log₂n bước; tổng Θ(n log n).

### 11.4. Cấp số nhân nhưng tổng tuyến tính

~~~python
i = 1
while i < n:
    for j in range(i):
        thao_tac(i, j)
    i *= 2
~~~

Số lượt thao tác là:

\[
1+2+4+\cdots+2^k<2n.
\]

Vì vậy thời gian Θ(n) khi n đủ lớn, **không phải** Θ(n log n). Vòng ngoài có log n lượt, nhưng tổng công việc bên trong không phải n tại mọi lượt.

### 11.5. Đếm bằng tổng

Nguyên tắc chung:

\[
T(n)=\sum_{\text{mọi lượt }i}\text{chi phí ở lượt }i.
\]

Nên viết số lần lặp thực sự trước khi kết luận. Nếu con trỏ không được đặt lại trong mỗi vòng ngoài, tổng số lần di chuyển của nó có thể chỉ O(n).

## 12. Đệ quy và phương trình truy hồi

Đệ quy có thể tuyến tính, logarit, n log n hoặc hàm mũ. Độ phức tạp phụ thuộc vào **số lời gọi con, kích thước mỗi lời gọi và công việc ngoài lời gọi**.

| Phương trình truy hồi | Trực giác | Tăng trưởng thường gặp |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | Một nhánh, giảm một nửa | Θ(log n) |
| \(T(n)=T(n-1)+\Theta(1)\) | Một nhánh, giảm 1 | Θ(n) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Hai nửa, gộp tuyến tính | Θ(n log n) |
| \(T(n)=2T(n-1)+\Theta(1)\) | Hai nhánh, mỗi nhánh giảm 1 | Θ(2ⁿ) |

Các kết luận giả định điều kiện cơ sở có chi phí bị chặn và cách tính phù hợp; không tự áp dụng nếu mỗi lời gọi còn tạo bản sao mảng lớn hoặc làm I/O.

### 12.1. Phương pháp cây đệ quy

Với \(T(n)=2T(n/2)+\Theta(n)\):

- Tầng 0: tổng công việc Θ(n).
- Tầng 1: hai bài toán n/2, tổng Θ(n).
- Tầng 2: bốn bài toán n/4, tổng Θ(n).
- Có khoảng log₂n tầng.

Cộng lại Θ(n log n).

Với \(T(n)=2T(n-1)+\Theta(1)\), số nút ở các tầng lần lượt 1,2,4,...,2ⁿ, tạo tổng Θ(2ⁿ).

**Hai lời gọi đệ quy không tự động có cùng tốc độ tăng**.

## 13. Trường hợp tốt nhất, trung bình, xấu nhất

Xét tìm kiếm tuần tự:

~~~python
def linear_search(a, target):
    for i, x in enumerate(a):
        if x == target:
            return i
    return None
~~~

- **Tốt nhất:** mục tiêu ở vị trí đầu → Θ(1).
- **Xấu nhất:** không có hoặc ở cuối → Θ(n).
- **Trung bình:** nếu mục tiêu chắc chắn tồn tại và mỗi trong n vị trí có xác suất như nhau, số lần so sánh kỳ vọng \((n+1)/2\), nên Θ(n).

**Phân tích trung bình phải có giả định về phân bố.** Nếu 90% truy vấn tìm ngay phần tử đầu, kết quả vận hành khác mô hình phân bố đều.

### 13.1. Kỳ vọng của thuật toán ngẫu nhiên

Một thuật toán ngẫu nhiên có thể có thời gian kỳ vọng tốt nhưng không bảo đảm mọi lần chạy đều nhanh. Ví dụ, quicksort với pivot ngẫu nhiên có kỳ vọng O(n log n) theo mô hình chuẩn, nhưng vẫn có thể gặp chuỗi phân hoạch bất lợi.

Không được nhầm:

- **Worst-case**: đầu vào/diễn biến bất lợi nhất trong phạm vi xét.
- **Average-case**: kỳ vọng theo phân bố đầu vào đã chọn.
- **Expected complexity**: có thể lấy kỳ vọng theo ngẫu nhiên nội bộ của thuật toán.
- **Amortized complexity**: tổng chi phí chuỗi thao tác, không nhất thiết dựa trên xác suất.

## 14. Phân tích khấu hao: append thường O(1) nhưng có lúc O(n)

Một mảng động có thể phải cấp phát vùng nhớ mới và sao chép toàn bộ n phần tử khi hết dung lượng. **Một lần append đơn lẻ** lúc đó có thể tốn Θ(n).

Nếu dung lượng tăng **gấp đôi** mỗi khi đầy, tổng lượng sao chép qua n lượt thêm có thể bị chặn bởi:

\[
1+2+4+\cdots+2^k<2n.
\]

Tổng chi phí của n lượt append là O(n), nên **chi phí khấu hao mỗi append** là O(1).

Đây là ví dụ cho thấy một thao tác có thể:

- Worst-case một lần: O(n).
- Amortized trong một chuỗi thao tác: O(1).

Chi phí khấu hao **không đồng nghĩa** chi phí trung bình theo phân bố đầu vào. Nó dựa vào tổng chi phí của cả chuỗi thao tác.

## 15. Thời gian và bộ nhớ có thể đánh đổi

Một ví dụ phổ biến: tìm hai chỉ số khác nhau sao cho A[i]+A[j]=S.

| Phương pháp | Thời gian | Bộ nhớ phụ | Giới hạn |
| --- | --- | --- | --- |
| Thử mọi cặp | O(n²) | O(1) | Có thể chậm khi n lớn |
| Hash map lưu giá trị đã gặp | O(n) trung bình | O(n) | Tốn RAM, phụ thuộc kiểu khóa |
| Hai con trỏ trên mảng đã sắp | O(n) | O(1) | Cần thứ tự dữ liệu |
| Sắp rồi hai con trỏ | Thường O(n log n) | Tùy thuật toán sắp | Phải tính tiền xử lý và chỉ số gốc |

Chọn thuật toán cần xem **n, RAM, dữ liệu đã sắp hay chưa, có được sửa đầu vào không và cần trả chỉ số nào**.

### 15.1. Bộ nhớ đệ quy

Một thuật toán đệ quy có thời gian O(n) vẫn có thể dùng O(n) **khung lời gọi**, nếu n lời gọi đang chờ nhau. Phiên bản lặp có thể giảm bộ nhớ xuống O(1) trong những bài toán cho phép lưu trạng thái bằng vài biến.

### 15.2. Bộ nhớ phụ và bản sao

~~~python
def max_sau_khi_copy(a):
    b = a[:]
    return max(b)
~~~

Mặc dù hàm **max** có thể tìm giá trị lớn nhất với một biến tích lũy, lệnh **a[:]** tạo bản sao n phần tử. Toàn hàm có thời gian Θ(n) và bộ nhớ phụ Θ(n) đối với danh sách n giá trị kích thước bị chặn.

Nếu dùng **max(a)** trực tiếp thì không cần bản sao. Đây là lý do phải đánh giá **mã thực tế**, không chỉ tên thuật toán lõi.

## 16. Giá trị số và số bit: độ phức tạp giả đa thức

Giả sử đầu vào là **một số nguyên W** biểu diễn dưới dạng nhị phân. Số bit cần thiết với W≥1 là:

\[
b=\lfloor\log_2W\rfloor+1.
\]

Nếu thuật toán chạy O(W) bước, thì chi phí có thể là **hàm mũ theo b**, vì \(2^{b-1}\le W<2^b\).

### 16.1. Quy hoạch động theo sức chứa

Bài toán balo 0/1 với n món và sức chứa nguyên W có cách giải DP thường dùng:

\[
T(n,W)=O(nW),\qquad S(n,W)=O(W)
\]

cho phiên bản nén một chiều.

Đây là **đa thức theo trị số W**, nhưng không nhất thiết đa thức theo **số bit biểu diễn W**. Nó được gọi là thuật toán **giả đa thức (pseudo-polynomial)**.

Nếu W = \(10^{12}\), mảng O(W) ô gần như không khả thi trên RAM thông thường dù bản thân W chỉ cần khoảng 40 bit để biểu diễn.

### 16.2. Phép toán trên số nguyên lớn

Phép cộng hai số nguyên **dài b bit** có thể cần Θ(b) thao tác bit. Mô hình word-RAM thường coi phép cộng của các số vừa một từ máy là O(1), nhưng giả định ấy không đúng khi xử lý số tùy ý có độ dài tăng cùng đầu vào.

Phân tích thuật toán số lớn cần xác định rõ **mô hình bit** thay vì tính mọi phép cộng như một thao tác miễn phí.

## 17. Nhiều truy vấn: tính tổng cả tiền xử lý

Giả sử có n mã học viên; cần kiểm tra sự tồn tại của mã trong **q truy vấn**.

### 17.1. Quét mảng

Mỗi truy vấn có worst-case O(n):

\[
T_A(n,q)=O(nq).
\]

### 17.2. Sắp rồi tìm kiếm nhị phân

Tiền xử lý O(n log n), mỗi truy vấn O(log n):

\[
T_B(n,q)=O(n\log n+q\log n).
\]

Nếu chỉ có một truy vấn, tiền xử lý thường không đáng so với quét O(n). Nếu có rất nhiều truy vấn và dữ liệu không đổi, cấu trúc đã sắp có thể hữu ích.

### 17.3. Tạo hash set

Tạo set từ n khóa thường O(n) trung bình, mỗi truy vấn O(1) trung bình:

\[
T_C(n,q)=O(n+q)\quad\text{trung bình}.
\]

Đổi lại cần O(n) bộ nhớ phụ, cùng cách xử lý va chạm và kiểu khóa.

**Không được so chỉ O(log n) của một truy vấn nhị phân với O(n) của quét rồi bỏ qua việc sắp trước.** Tổng chi phí tùy n, q và cách dữ liệu cập nhật.

### 17.4. Cập nhật dữ liệu

Nếu dữ liệu đổi thường xuyên, phải tính thêm chi phí duy trì chỉ mục, cập nhật cấu trúc, đồng bộ giữa các bản sao và tính nhất quán truy vấn. Một giải pháp nhanh cho dữ liệu tĩnh có thể không tối ưu cho dữ liệu liên tục biến đổi.

## 18. Độ phức tạp trong đồ thị, cơ sở dữ liệu và mạng

### 18.1. Đồ thị: O(V+E)

BFS hoặc DFS với **danh sách kề** duyệt các đỉnh và cạnh số lần bị chặn:

\[
T(V,E)=O(V+E).
\]

Trong đồ thị thưa, E có thể cùng bậc V. Trong đồ thị dày, E có thể đạt bậc V². Vì vậy cùng một công thức O(V+E) có thể biểu hiện gần tuyến tính hoặc gần bình phương theo V tùy dữ liệu.

Nếu biểu diễn đồ thị bằng **ma trận kề**, quét các ô ma trận có thể tốn O(V²) dù đồ thị ít cạnh. **Cấu trúc dữ liệu làm đổi chi phí thuật toán.**

### 18.2. Cơ sở dữ liệu: không mặc định truy vấn là O(1)

Một truy vấn theo khóa có thể dùng chỉ mục B-tree hoặc hash index, nhưng cũng có thể quét toàn bảng nếu không có chỉ mục thích hợp. Kế hoạch truy vấn còn bị ảnh hưởng bởi join, sort, thống kê dữ liệu, cache, số dòng trả về và I/O.

Nếu truy vấn trả về n dòng, riêng việc truyền đủ n dòng có kích thước bị chặn đã cần lượng công việc tương ứng Ω(n). Một chỉ mục giúp tìm vùng dữ liệu nhanh **không xóa chi phí xuất dữ liệu**.

### 18.3. Mạng: O(n) vẫn có thể rất chậm

Giả sử mỗi trong n bản ghi tạo **một HTTP request tuần tự**, và mỗi request mất trung bình khoảng 50 ms trong điều kiện đo. Với n=1.000, riêng thời gian chờ tuần tự có thể vào khoảng **50 giây**, chưa kể tính toán.

Số request là O(n), nhưng hệ số 50 ms rất lớn so với phép toán RAM.

Các cách cải thiện có thể gồm:

- **Batching**: gom dữ liệu trong một số yêu cầu ít hơn.
- **Concurrency có giới hạn**: gửi song song một số yêu cầu khi API và hệ thống cho phép.
- **Caching**: tránh truy vấn lặp nếu dữ liệu và chính sách nhất quán cho phép.
- **Điều chỉnh hợp đồng API**: phân trang, trả trường cần thiết, hỗ trợ truy vấn hàng loạt.

Phải tính thêm rate limit, retry, timeout, độ lớn phản hồi và tài nguyên phía máy chủ.

### 18.4. Hệ điều hành, bộ nhớ đệm và đĩa

Hai thuật toán cùng O(n log n) vẫn có thể chênh lệch thời gian lớn do:

- Truy cập bộ nhớ liên tiếp hay rải rác.
- Số lần cấp phát và giải phóng.
- Cache CPU và phân trang.
- Số lượt đọc/ghi đĩa.
- Tranh chấp giữa các luồng và tiến trình.

Khi dữ liệu lớn hơn RAM, có thể cần **external sorting** hoặc thuật toán streaming. Big-O trên mô hình RAM vẫn hữu ích nhưng không mô tả toàn bộ I/O.

## 19. Tối ưu từ tốc độ tăng hay từ hằng số?

Có hai hướng khác nhau:

**Thay đổi bậc tăng trưởng:** Ví dụ tìm hai số bằng xét mọi cặp O(n²) chuyển sang hash map O(n) trung bình, đổi lại dùng O(n) bộ nhớ.

**Giảm hằng số nhưng giữ Big-O:** Ví dụ cùng O(n) nhưng dùng bộ đệm, đọc dữ liệu theo lô, giảm cấp phát, cải thiện cache locality.

Với n lớn, cải thiện bậc tăng trưởng thường mang lợi ích lớn. Với n nhỏ hoặc yêu cầu độ trễ rất thấp, tối ưu hằng số cũng có thể quyết định kết quả.

### 19.1. Chọn chiến lược theo mục tiêu

| Tình huống | Hướng cải thiện | Điều kiện/đánh đổi |
| --- | --- | --- |
| Đệ quy tính trùng bài toán con | Memoization, DP | Tăng RAM cho cache |
| Nhiều truy vấn trên dữ liệu ít đổi | Tiền xử lý, chỉ mục | Chi phí xây và bảo trì |
| Chỉ cần top-k | Heap kích thước k | Cần xử lý đồng hạng, cập nhật |
| Nhiều kiểm tra tồn tại | Hash set | RAM và tình huống va chạm |
| Dữ liệu lớn hơn RAM | Streaming hoặc thuật toán ngoài bộ nhớ | Chi phí I/O |
| Nhiều lượt gọi API tuần tự | Batch, concurrency có giới hạn | Rate limit, timeout, tải hệ thống |
| Thuật toán hàm mũ | Khai thác cấu trúc, cắt nhánh, DP khi phù hợp | Cần chứng minh đúng hoặc bảo đảm gần đúng |
| Vòng lặp O(n) chậm do cấp phát | Tối ưu dữ liệu trung gian | Big-O có thể không đổi |

**Không thể** áp dụng DP chỉ vì nhìn thấy hàm mũ: phải chứng minh có trạng thái con chồng lặp và chuyển tiếp đủ thông tin. Tương tự, heuristic tìm nghiệm tốt không thể tự được gọi là thuật toán tối ưu nếu chưa có bảo đảm phù hợp.

## 20. Quy trình phân tích một đoạn mã

~~~mermaid
flowchart TD
    A["Xác định input và các biến kích thước"] --> B["Chọn mô hình chi phí"]
    B --> C["Đếm thao tác, tổng vòng lặp hoặc truy hồi"]
    C --> D["Rút gọn T(n), S(n)"]
    D --> E["Phân loại O, Ω, Θ và trường hợp"]
    E --> F["Kiểm tra chi phí ẩn: sao chép, I/O, đệ quy"]
    F --> G["Đối chiếu quy mô, RAM và giới hạn"]
    G --> H["Kiểm thử và benchmark"]
~~~

**Bước 1:** Định nghĩa n (hoặc V, E, q, W). Không trộn giá trị số với số bit biểu diễn.

**Bước 2:** Chọn phép toán được tính là cơ bản và giả định kích thước của mỗi phép toán.

**Bước 3:** Đếm số lượt. Vòng liên tiếp cộng; vòng lồng có thể nhân hoặc tính tổng; đệ quy cần truy hồi.

**Bước 4:** Chứng minh chặn trên và chặn dưới khi có thể; dùng Θ nếu có chặn chặt.

**Bước 5:** Kiểm tra bộ nhớ tạm, bản sao, bảng băm, ngăn xếp lời gọi, chi phí xuất kết quả.

**Bước 6:** Đối chiếu môi trường: dữ liệu có sắp không, phân bố thế nào, phải đọc qua mạng hay đĩa không?

**Bước 7:** Đo trên nhiều kích thước và trường hợp, với cùng phương pháp và môi trường có thể kiểm soát.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “O(n²) là đúng n² phép toán” | O chỉ là chặn trên tiệm cận | Dùng Θ khi đã có chặn chặt |
| “O luôn là worst-case” | O không xác định trường hợp đầu vào | Ghi rõ best/average/worst/expected |
| “O(1) nghĩa là ngay lập tức” | Có thể có hằng số rất lớn | Đo thời gian thật, xác định phép cơ bản |
| “Hai vòng lặp là n²” | Hai vòng nối tiếp chỉ cộng chi phí | Đếm số lượt cụ thể |
| “Đệ quy luôn hàm mũ” | Một nhánh giảm n/2 là log n | Lập truy hồi |
| “Chia đôi luôn log n” | Merge sort xử lý cả hai nửa | Xét số nhánh và công việc mỗi tầng |
| “Mỗi phép cộng O(1)” | Số nguyên dài b bit cần nhiều thao tác | Xác định mô hình bit |
| “O(nW) là đa thức theo độ dài đầu vào” | W có thể rất lớn dù biểu diễn ít bit | Nhận diện giả đa thức |
| “Không dùng bộ nhớ phụ” | Mã có slice/copy hoặc cache | Tính toàn bộ cấp phát bổ sung |
| “Hash luôn O(1)” | Phụ thuộc trung bình/khấu hao và khóa | Nêu rõ điều kiện |
| “O(n) nên API phải nhanh” | n lượt mạng có độ trễ cao | Xét I/O, batch và song song |
| “Đo một n là đủ” | Không thấy xu hướng tăng trưởng | Đo nhiều n, nhiều phân bố |
| “Đầu ra không ảnh hưởng thời gian” | Xuất 2ⁿ tập con đã cần rất nhiều byte | Tính kích thước đầu ra |

## 22. Bài tập vận dụng

### Bài 1 — Nhận diện lớp tăng trưởng

Với n lớn, hãy phân loại Θ của các hàm:

\[
f_1(n)=7,\quad f_2(n)=5\log_2n+3,\quad
f_3(n)=4n+9,
\]

\[
f_4(n)=2n^2+100n,\quad f_5(n)=3\cdot2^n.
\]

### Bài 2 — Vòng lặp nhân đôi

~~~python
i = 1
while i < n:
    i *= 2
~~~

Với n≥1, số lần lặp là bao nhiêu? Thời gian và bộ nhớ phụ thuộc n theo lớp nào?

### Bài 3 — Tổng tam giác

~~~python
count = 0
for i in range(n):
    for j in range(i):
        count += 1
~~~

Hãy tính đúng số lần tăng count theo n và suy ra lớp Θ.

### Bài 4 — Hai vòng lặp có tổng tuyến tính

~~~python
i = 1
while i < n:
    for j in range(i):
        do_constant_work()
    i *= 2
~~~

Giải thích vì sao thời gian không phải Θ(n log n).

### Bài 5 — Đệ quy

Phân tích các truy hồi với điều kiện cơ sở Θ(1) và công việc ngoài lời gọi được ghi chính xác là Θ:

1. \(T(n)=T(n/2)+\Theta(1)\).
2. \(T(n)=2T(n/2)+\Theta(n)\).
3. \(T(n)=T(n-1)+\Theta(1)\).
4. \(T(n)=2T(n-1)+\Theta(1)\).

### Bài 6 — Tìm kiếm nhiều lần

Có n=1.000.000 khóa và q=100.000 truy vấn tồn tại. So sánh chi phí quét, sắp rồi tìm nhị phân, tạo hash set rồi tra cứu. Nêu đánh đổi về RAM và cập nhật.

### Bài 7 — Tập con

Một tập có n phần tử, mỗi phần tử được chọn hoặc bỏ. Có bao nhiêu tập con? Nếu phải xuất **đầy đủ danh sách phần tử của từng tập con**, tổng kích thước đầu ra là bao nhiêu?

### Bài 8 — Bộ nhớ của Python

~~~python
def max_value(a):
    b = a[:]
    return max(b)
~~~

Với n phần tử có kích thước bị chặn, phân tích thời gian và bộ nhớ phụ của **toàn hàm**.

### Bài 9 — O và Θ

Nếu \(T(n)=n\), phát biểu “T(n) thuộc O(n²)” đúng hay sai? Có phải mô tả chặt nhất không?

### Bài 10 — Số bit

Thuật toán có thời gian O(W) theo số nguyên W. Nếu W có b bit, tại sao chi phí có thể là hàm mũ theo b?

### Bài 11 — Mảng động

Một mảng động tăng dung lượng gấp đôi khi đầy. Một lần append có thể O(n); vì sao chi phí khấu hao cho mỗi append vẫn O(1)?

### Bài 12 — Dịch vụ mạng

Một dịch vụ gọi n API tuần tự, mỗi API trung bình 50 ms. Vì sao câu “O(n) nên nhanh” không đủ? Đề xuất hai hướng thay đổi thiết kế và những rủi ro cần xét.

### Bài 13 — Đồ thị

BFS/DFS trên danh sách kề có V đỉnh và E cạnh có chi phí nào? Nếu đồ thị vô hướng đơn có E cùng bậc V², thời gian theo V ra sao?

### Bài 14 — Đa thức và hàm mũ

Hai cách giải thực hiện lần lượt \(100n^2\) và \(2^n\) thao tác mô hình. Có thể kết luận cách thứ hai luôn chậm hơn không? Xét n=10 và n=30.

## 23. Gợi ý lời giải

**Bài 1.** \(f_1\in\Theta(1)\); \(f_2\in\Theta(\log n)\); \(f_3\in\Theta(n)\); \(f_4\in\Theta(n^2)\); \(f_5\in\Theta(2^n)\).

**Bài 2.** \(\lceil\log_2n\rceil\) vòng với n≥1; n=1 chạy 0 vòng. Thời gian O(log n), bộ nhớ O(1) trong mô hình số máy có kích thước bị chặn.

**Bài 3.** \(\sum_{i=0}^{n-1}i=n(n-1)/2\), nên Θ(n²).

**Bài 4.** i lần lượt 1,2,4,... dưới n. Tổng thao tác \(1+2+4+\cdots<2n\), nên Θ(n) với n đủ lớn.

**Bài 5.** (1) Θ(log n); (2) Θ(n log n); (3) Θ(n); (4) Θ(2ⁿ), theo các giả định đã nêu.

**Bài 6.** Quét: O(nq), RAM phụ O(1). Sắp: O(n log n + q log n), RAM tùy thuật toán và dữ liệu. Hash set: O(n+q) trung bình, RAM O(n). Với dữ liệu thay đổi, phải tính chi phí duy trì cấu trúc và tính nhất quán.

**Bài 7.** Có \(2^n\) tập con. Mỗi phần tử có mặt trong \(2^{n-1}\) tập con, tổng số lần ghi phần tử là \(n2^{n-1}\); lượng đầu ra Θ(n2ⁿ) nếu ghi dạng danh sách đầy đủ.

**Bài 8.** Sao chép Θ(n) thời gian, Θ(n) bộ nhớ phụ; max duyệt Θ(n). Toàn hàm Θ(n) thời gian, Θ(n) bộ nhớ phụ.

**Bài 9.** Đúng: n≤n² khi n≥1. Nhưng Θ(n) là mô tả bậc tăng trưởng chặt hơn.

**Bài 10.** Với W có b bit: \(2^{b-1}\le W<2^b\). Một thời gian tỷ lệ W sẽ tăng theo hàm mũ của b, dù tuyến tính theo trị số W.

**Bài 11.** Khi dung lượng nhân đôi, tổng số phần tử sao chép qua n lượt append bị chặn bởi một cấp số nhân có tổng O(n). Chia cho n lượt được O(1) khấu hao.

**Bài 12.** Big-O không nói đến 50 ms mỗi lần, số lượt mạng, timeout, dữ liệu trả về hoặc giới hạn API. Với 1.000 lượt tuần tự, chỉ độ trễ trung bình đã tương ứng khoảng 50 giây trong mô hình đơn giản. Có thể dùng batch API hoặc concurrency có giới hạn, nhưng phải xét rate limit, retry và tính nhất quán.

**Bài 13.** O(V+E) thời gian, O(V) bộ nhớ phụ theo mô hình BFS/DFS chuẩn. Với E=Θ(V²), thời gian có thể là Θ(V²) khi phải duyệt đầy đủ các cạnh.

**Bài 14.** Không. Với n=10, \(100n^2=10.000\) còn \(2^{10}=1.024\). Với n=30, \(100n^2=90.000\) còn \(2^{30}=1.073.741.824\). Hàm mũ tăng nhanh hơn đa thức khi n lớn, nhưng hằng số và điểm giao nhau vẫn quyết định trường hợp cụ thể.

## 24. Danh sách tự kiểm tra

Trước khi kết luận độ phức tạp:

- [ ] Đã xác định n, V, E, W, q hoặc các biến kích thước khác?
- [ ] Đã phân biệt **số phần tử, trị số của một tham số và số bit biểu diễn**?
- [ ] Đã xác định đang phân tích **thời gian** hay **bộ nhớ**?
- [ ] Đã nêu rõ **best-case, average-case, worst-case, expected hoặc amortized**?
- [ ] Đã chọn mô hình chi phí và phép toán cơ bản?
- [ ] Vòng nối tiếp đã được **cộng**, vòng lồng được **đếm theo số lượt thật**?
- [ ] Với đệ quy, đã xác định số lời gọi con, kích thước và công việc mỗi nút?
- [ ] Có bỏ sót sao chép mảng, cấp phát, hàm con hoặc I/O?
- [ ] Có phân biệt chặn trên O với chặn chặt Θ?
- [ ] Có đánh giá tiền xử lý và số truy vấn?
- [ ] Có tính kích thước của kết quả phải xuất?
- [ ] Có xem xét RAM, stack, cache, đĩa, mạng và thời gian chờ?
- [ ] Đã thử đầu vào nhỏ, lớn, biên và trường hợp xấu?
- [ ] Đã đo thực tế bằng một phương pháp có thể đối chiếu?

## 25. Tổng kết

**Tăng trưởng hằng số** mô tả công việc không tăng theo kích thước đầu vào đang xét. **Logarit** xuất hiện khi không gian xử lý bị thu hẹp theo một tỷ lệ hoặc biến tiến trình nhân theo hệ số cố định. **Tuyến tính** thường gắn với việc duyệt dữ liệu. **Đa thức** có mức tăng theo lũy thừa cố định của kích thước; **n log n** rất phổ biến trong sắp xếp. **Hàm mũ** xuất hiện khi số khả năng hoặc số nhánh nhân lên theo từng phần tử, như duyệt tập con hay đệ quy không lưu kết quả.

Các ký hiệu **O, Ω và Θ** giúp diễn tả chặn trên, chặn dưới và chặn chặt của hàm chi phí. Chúng là công cụ dự đoán khả năng mở rộng, **không thay thế phép đo** về thời gian chạy, RAM, I/O, độ trễ mạng và những giới hạn của hệ thống thực.

Khi phân tích thuật toán, câu hỏi quan trọng nhất không phải chỉ là **“Big-O bằng bao nhiêu?”**, mà là **“Chi phí đang được đo theo kích thước nào, vì sao có tốc độ tăng đó, và đánh giá này còn đúng khi thuật toán được triển khai trên dữ liệu thật hay không?”**

