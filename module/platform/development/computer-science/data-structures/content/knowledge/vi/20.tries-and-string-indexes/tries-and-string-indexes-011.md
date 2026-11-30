# Mảng hậu tố và mảng tiền tố chung dài nhất

Khi cần tìm một mẫu trong văn bản nhiều lần, liệt kê các chuỗi con lặp lại, hoặc tìm đoạn văn bản chung dài nhất giữa hai chuỗi, việc quét lại toàn bộ văn bản cho từng truy vấn sẽ tốn kém. **Mảng hậu tố (suffix array)** sắp xếp tất cả hậu tố của một chuỗi theo thứ tự từ điển. **Mảng tiền tố chung dài nhất (LCP array)** lưu độ dài tiền tố chung giữa những hậu tố đứng cạnh nhau trong thứ tự đó. Hai cấu trúc kết hợp tạo nên một chỉ mục chuỗi gọn, hỗ trợ nhiều truy vấn hiệu quả.

Bài này dùng thuật ngữ LCP array cho mảng lưu *Longest Common Prefix* giữa các hậu tố kề nhau trong suffix array. Cần phân biệt nó với **prefix-function** của KMP hoặc Z-array: các cấu trúc đó cũng liên quan tới tiền tố, nhưng lưu thông tin khác và phục vụ những thuật toán khác. Để tránh nhầm chỉ số, bài chọn quy ước: nếu **SA[r]** là vị trí bắt đầu của hậu tố đứng thứ r, thì **LCP[r]** là độ dài tiền tố chung của **SA[r−1]** và **SA[r]**; riêng **LCP[0] = 0**.

Bài thuộc chương **Trie và chỉ mục chuỗi** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này trình bày cách sắp xếp hậu tố, xây dựng suffix array bằng prefix doubling, tính LCP bằng Kasai, tìm kiếm mẫu và khai thác hai mảng cho các bài toán chuỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa hậu tố của chuỗi và giải thích thứ tự từ điển giữa các hậu tố.
2. Xây dựng suffix array và mảng rank nghịch đảo.
3. Phân biệt suffix array với LCP array, prefix-function KMP và Z-array.
4. Phát biểu rõ quy ước chỉ số LCP[r] = lcp(SA[r−1], SA[r]).
5. Mô tả thuật toán prefix doubling để xây dựng suffix array.
6. Giải thích thuật toán Kasai tính toàn bộ LCP trong O(n).
7. Tìm tất cả vị trí xuất hiện của một mẫu bằng hai lần tìm kiếm nhị phân trên suffix array.
8. Tìm chuỗi con lặp dài nhất và đếm số chuỗi con phân biệt.
9. Kết hợp suffix array với LCP để tìm chuỗi con chung dài nhất giữa hai chuỗi.
10. Phân tích thời gian, bộ nhớ và những giới hạn khi dùng chỉ mục này.
11. Chọn suffix array, trie hoặc KMP theo kiểu truy vấn chuỗi.

## 2. Hậu tố và thứ tự từ điển

### 2.1. Hậu tố là gì?

Với chuỗi S có độ dài n, một hậu tố bắt đầu tại vị trí i là phần chuỗi từ i đến cuối:

\[
S[i..n).
\]

Chuỗi có n hậu tố không rỗng, tương ứng các vị trí bắt đầu từ 0 tới n−1.

Ví dụ với chuỗi **banana**:

| Vị trí i | Hậu tố S[i..n) |
| ---: | --- |
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

Mỗi hậu tố giữ nguyên thứ tự ký tự từ vị trí bắt đầu tới cuối chuỗi. Hậu tố ngắn hơn có thể là tiền tố của hậu tố dài hơn.

### 2.2. So sánh từ điển

Thứ tự từ điển so sánh từng ký tự từ trái sang phải:

- Tại vị trí đầu tiên khác nhau, chuỗi có ký tự nhỏ hơn đứng trước.
- Nếu một chuỗi là tiền tố của chuỗi kia, chuỗi ngắn hơn đứng trước.
- Hai chuỗi bằng nhau nếu mọi ký tự và độ dài đều bằng nhau.

Với các hậu tố của **banana**, thứ tự tăng dần là:

~~~text
a
ana
anana
banana
na
nana
~~~

Do đó, dãy vị trí bắt đầu tương ứng là:

~~~text
SA = [5, 3, 1, 0, 4, 2]
~~~

### 2.3. Suffix array lưu gì?

Suffix array là một hoán vị của các vị trí bắt đầu hậu tố:

\[
SA[0],SA[1],\ldots,SA[n-1].
\]

Tính chất:

- Mỗi số từ 0 tới n−1 xuất hiện đúng một lần.
- Hậu tố bắt đầu tại **SA[0]** là hậu tố nhỏ nhất theo thứ tự từ điển.
- Hậu tố bắt đầu tại **SA[n−1]** là hậu tố lớn nhất.
- Các hậu tố theo thứ tự SA tăng dần nếu vị trí bắt đầu khác nhau và chuỗi được so sánh theo thứ tự toàn phần.

Suffix array **không lưu bản sao của tất cả hậu tố**. Nó chỉ lưu n chỉ số nguyên. Khi cần so sánh hoặc đọc một hậu tố, ta dùng chỉ số đó để truy cập chuỗi gốc.

### 2.4. Vì sao không lưu trực tiếp danh sách hậu tố?

Cách đơn giản là tạo n chuỗi con rồi sắp xếp:

~~~python
suffixes = [(text[i:], i) for i in range(len(text))]
suffixes.sort()
sa = [start for suffix, start in suffixes]
~~~

Cách này dễ hiểu nhưng tạo nhiều bản sao ký tự. Tổng số ký tự trong các hậu tố là:

\[
n+(n-1)+\cdots+1=O(n^2).
\]

Chi phí so sánh chuỗi cũng có thể phụ thuộc độ dài tiền tố chung. Với văn bản lớn, ta muốn xây suffix array bằng các chỉ số và rank thay vì sao chép toàn bộ hậu tố.

## 3. Xây dựng suffix array bằng prefix doubling

### 3.1. Ý tưởng: xếp hạng các đoạn dài gấp đôi

Ban đầu, mỗi hậu tố được xếp hạng theo ký tự đầu tiên. Sau đó, ta tăng độ dài tiền tố được dùng để so sánh:

- Vòng đầu: xét 1 ký tự.
- Vòng tiếp theo: xét 2 ký tự.
- Tiếp theo: 4 ký tự.
- Rồi 8, 16, ... cho tới khi phân biệt được tất cả hậu tố.

Ở mỗi vòng với độ dài **step**, hậu tố bắt đầu tại i được biểu diễn bằng cặp rank:

\[
(rank[i], rank[i+step]).
\]

Nếu i+step vượt cuối chuỗi, thành phần thứ hai dùng giá trị sentinel nhỏ hơn mọi rank hợp lệ, chẳng hạn −1. Cặp rank này mô tả thứ tự của đoạn dài tối đa 2 × step bắt đầu tại i.

Sắp xếp các vị trí theo cặp rank, rồi gán rank mới theo thứ tự cặp. Khi tất cả hậu tố có rank riêng, ta đã có suffix array.

### 3.2. Ví dụ với chuỗi banana

Các ký tự đầu tiên tạo rank theo thứ tự chữ cái:

~~~text
Hậu tố   Ký tự đầu
banana      b
anana       a
nana        n
ana         a
na          n
a           a
~~~

Ở vòng đầu, các hậu tố bắt đầu bằng a có cùng rank; tương tự những hậu tố bắt đầu bằng n. Khi xét 2 ký tự, các cặp rank phân biệt thêm:

- a và ana có hai ký tự đầu lần lượt là a và an.
- ana và anana có cùng tiền tố an, nên cần vòng tiếp theo để phân biệt.
- Những hậu tố bắt đầu bằng n cũng được sắp theo các ký tự kế tiếp.

Các vòng tiếp tục cho tới khi thứ tự của mọi hậu tố được xác định.

### 3.3. Mã Python

~~~python
def suffix_array(text):
    n = len(text)

    if n == 0:
        return []

    sa = list(range(n))
    rank = [ord(char) for char in text]
    step = 1

    while step < n:
        def sort_key(i):
            second = rank[i + step] if i + step < n else -1
            return (rank[i], second)

        sa.sort(key=sort_key)

        new_rank = [0] * n

        for order in range(1, n):
            previous = sa[order - 1]
            current = sa[order]

            previous_key = (
                rank[previous],
                rank[previous + step]
                if previous + step < n else -1,
            )
            current_key = (
                rank[current],
                rank[current + step]
                if current + step < n else -1,
            )

            new_rank[current] = (
                new_rank[previous]
                + (previous_key != current_key)
            )

        rank = new_rank

        # Mọi hậu tố đã có một rank riêng.
        if rank[sa[-1]] == n - 1:
            break

        step *= 2

    return sa
~~~

Hàm dùng rank ký tự Unicode theo thứ tự code point của Python. Giá trị −1 đại diện phần hậu tố đã đi qua cuối chuỗi và nhỏ hơn mọi rank thật.

### 3.4. Vì sao doubling kết thúc?

Ở mỗi vòng, độ dài đoạn được phân biệt tăng gấp đôi. Khi độ dài xét đạt ít nhất n, hai hậu tố khác vị trí không thể có cùng toàn bộ nội dung vì chúng có độ dài khác nhau hoặc kết thúc ở vị trí khác nhau. Thuật toán cũng có thể dừng sớm khi mọi rank đã khác nhau.

Vì mỗi vòng sort n chỉ số theo khóa cặp và có O(log n) vòng:

- Một vòng sort: O(n log n) phép so sánh theo cách cài đặt Python này.
- Số vòng: O(log n).
- Tổng thời gian: O(n log² n).
- Bộ nhớ phụ: O(n), ngoài chuỗi đầu vào.

Có các triển khai dùng counting sort/radix sort cho các cặp rank để đạt O(n log n). Bài này dùng sort của Python để mã ngắn, dễ đọc và dễ kiểm chứng hơn.

## 4. Mảng rank nghịch đảo

Suffix array cho biết hậu tố nào đứng ở thứ hạng r. Nhiều thuật toán cần câu trả lời ngược lại: hậu tố bắt đầu tại i đứng ở thứ hạng nào?

Ta tạo mảng **rank**:

\[
rank[SA[r]]=r.
\]

Ví dụ:

~~~text
SA = [5, 3, 1, 0, 4, 2]

rank[0] = 3
rank[1] = 2
rank[2] = 5
rank[3] = 1
rank[4] = 4
rank[5] = 0

rank = [3, 2, 5, 1, 4, 0]
~~~

Hai mảng là nghịch đảo của nhau:

- **SA[r]** trả vị trí bắt đầu của hậu tố đứng thứ r.
- **rank[i]** trả thứ hạng của hậu tố bắt đầu tại i.

Ta cần rank trong thuật toán Kasai để biết hậu tố kế cận của mỗi hậu tố trong thứ tự suffix array.

## 5. Mảng LCP: tiền tố chung dài nhất giữa các hậu tố kề nhau

### 5.1. Định nghĩa LCP

LCP (Longest Common Prefix) của hai chuỗi là độ dài tiền tố chung dài nhất của chúng.

Ví dụ:

- LCP(banana, band) = 3, vì cùng bắt đầu bằng ban.
- LCP(ana, anana) = 3, vì cùng bắt đầu bằng ana.
- LCP(abc, xyz) = 0.

Trong suffix array, ta chỉ cần tính LCP giữa các hậu tố **đứng cạnh nhau** theo thứ tự từ điển.

### 5.2. Quy ước chỉ số trong bài

Để thống nhất, bài dùng:

\[
LCP[0]=0
\]

và với r > 0:

\[
LCP[r]=lcp(S[SA[r-1]..],S[SA[r]..]).
\]

Nói cách khác, **LCP[r]** so sánh hậu tố ở hạng r với hậu tố đứng ngay trước nó ở hạng r−1.

Một số tài liệu dùng quy ước ngược: LCP[r] so sánh SA[r] với SA[r+1] và đặt phần tử cuối bằng 0. Cả hai đều hợp lệ; chỉ số trong công thức và code phải nhất quán.

### 5.3. Ví dụ banana

Suffix array:

~~~text
SA = [5, 3, 1, 0, 4, 2]
~~~

Bảng hậu tố kề nhau:

| r | SA[r] | Hậu tố hiện tại | Hậu tố trước | LCP[r] |
| ---: | ---: | --- | --- | ---: |
| 0 | 5 | a | Không có | 0 |
| 1 | 3 | ana | a | 1 |
| 2 | 1 | anana | ana | 3 |
| 3 | 0 | banana | anana | 0 |
| 4 | 4 | na | banana | 0 |
| 5 | 2 | nana | na | 2 |

Kết quả:

~~~text
LCP = [0, 1, 3, 0, 0, 2]
~~~

Ví dụ **LCP[2] = 3** vì hậu tố anana và ana cùng bắt đầu bằng ana.

### 5.4. LCP lưu thông tin gì và không lưu gì?

LCP array lưu độ dài tiền tố chung giữa những hậu tố kề nhau trong suffix array. Nó không lưu chuỗi con chung trực tiếp; muốn lấy chuỗi, ta dùng một vị trí bắt đầu trong SA và độ dài LCP để cắt từ văn bản gốc.

LCP array cũng không phải:

- Prefix-function của KMP, vốn đo tiền tố dài nhất đồng thời là hậu tố của từng tiền tố chuỗi.
- Z-array, vốn đo LCP giữa chuỗi gốc và hậu tố bắt đầu tại từng vị trí.
- Mảng lưu LCP giữa mọi cặp hậu tố; lưu mọi cặp sẽ cần O(n²) giá trị.

Điểm mạnh của LCP array là n−1 so sánh kề nhau đủ để suy ra nhiều truy vấn về chuỗi con lặp và các đoạn có tiền tố chung.

## 6. Tính LCP bằng thuật toán Kasai

### 6.1. Cách tính trực tiếp quá tốn kém

Có thể tính LCP của từng cặp hậu tố kề nhau bằng cách so sánh ký tự từ đầu cho tới khi khác nhau. Một cặp có thể cần O(n) thời gian; có n−1 cặp nên tổng thời gian worst-case O(n²).

Ví dụ chuỗi gồm toàn ký tự a, các hậu tố kề nhau có LCP rất dài:

~~~text
aaaaaa
aaaaa
aaaa
aaa
aa
a
~~~

Tính lại từ đầu cho từng cặp sẽ lặp đi lặp lại nhiều phép so sánh.

### 6.2. Ý tưởng Kasai: tái sử dụng phần đã biết

Kasai tận dụng tính chất:

> Nếu LCP giữa hậu tố bắt đầu tại i và hậu tố đứng trước nó là h, thì khi chuyển sang hậu tố bắt đầu tại i+1, ta có thể bắt đầu so sánh từ ít nhất h−1 ký tự đầu (nếu vẫn còn hậu tố đứng trước).

Khi bỏ ký tự đầu ở cả hai chuỗi, một tiền tố chung dài h giảm còn ít nhất h−1. Ta không cần kiểm tra lại các ký tự đã biết khớp.

Thuật toán:

1. Tạo mảng rank nghịch đảo từ suffix array.
2. Duyệt vị trí i trong chuỗi gốc.
3. Lấy r = rank[i].
4. Nếu r = 0, hậu tố i là hậu tố nhỏ nhất; không có hậu tố đứng trước, đặt h = 0.
5. Nếu r > 0, lấy j = SA[r−1].
6. Bắt đầu so sánh từ độ dài h đã giữ lại; tăng h khi ký tự bằng nhau.
7. Ghi LCP[r] = h.
8. Giảm h đi một trước khi chuyển sang i tiếp theo.

### 6.3. Mã Python

~~~python
def lcp_array(text, sa):
    n = len(text)

    if len(sa) != n or set(sa) != set(range(n)):
        raise ValueError("sa phải là hoán vị các vị trí 0..n-1")

    rank = [0] * n
    for order, start in enumerate(sa):
        rank[start] = order

    lcp = [0] * n
    common = 0

    for start in range(n):
        order = rank[start]

        if order == 0:
            common = 0
            continue

        previous_start = sa[order - 1]

        while (
            start + common < n
            and previous_start + common < n
            and text[start + common] == text[previous_start + common]
        ):
            common += 1

        lcp[order] = common

        if common > 0:
            common -= 1

    return lcp
~~~

### 6.4. Dùng thử

~~~python
text = "banana"

sa = suffix_array(text)
lcp = lcp_array(text, sa)

assert sa == [5, 3, 1, 0, 4, 2]
assert lcp == [0, 1, 3, 0, 0, 2]
~~~

### 6.5. Vì sao Kasai là O(n)?

Trong vòng lặp, biến **common** được giữ lại thay vì đặt lại về 0 sau mỗi vị trí. Khi thứ hạng lớn hơn 0, ta giảm common tối đa một trước khi chuyển sang vị trí kế tiếp. Nếu gặp hậu tố có rank bằng 0, không có hậu tố đứng trước nên ta đặt common về 0; trường hợp này chỉ xảy ra tại một vị trí bắt đầu duy nhất.

Tổng số lần tăng của **common** bị chặn bởi O(n): mỗi lần tăng cần so sánh thêm một ký tự; các lần chuyển vị trí chỉ làm common giảm tối đa một, ngoài một lần reset về 0 tại hậu tố nhỏ nhất. Vì common không vượt n, tổng số phép so sánh ký tự trong toàn thuật toán là O(n), sau khi đã có suffix array và rank.

- Thời gian: O(n).
- Bộ nhớ phụ: O(n) cho rank và LCP.

Tổng chi phí xây dựng cả hai mảng bằng prefix doubling và Kasai trong bài là O(n log² n), vì bước xây suffix array chi phối.

## 7. Tìm kiếm mẫu bằng suffix array

### 7.1. Tại sao có thể tìm bằng binary search?

Các hậu tố đã được sắp xếp theo thứ tự từ điển. Nếu mẫu P là tiền tố của một hậu tố, những hậu tố bắt đầu bằng P nằm cạnh nhau trong suffix array.

Ví dụ tìm mẫu **ana** trong **banana**:

~~~text
SA:       [5, 3, 1, 0, 4, 2]
Hậu tố:   a, ana, anana, banana, na, nana

Nhóm khớp:
           [ana, anana]
Vị trí:      3,   1
~~~

Ta dùng hai lần binary search để tìm đoạn chỉ số [left, right) chứa tất cả hậu tố bắt đầu bằng mẫu:

- **left**: vị trí đầu tiên có hậu tố không nhỏ hơn mẫu theo phép so sánh prefix-aware.
- **right**: vị trí đầu tiên có hậu tố lớn hơn vùng khớp.
- Số lần xuất hiện là **right − left**.

### 7.2. So sánh hậu tố với mẫu

Khi so hậu tố S[i..] với mẫu P:

- Nếu gặp ký tự khác nhau, so sánh hai ký tự đó.
- Nếu toàn bộ P khớp, coi hậu tố bằng P trong phép so sánh này, kể cả hậu tố còn ký tự phía sau.
- Nếu hậu tố hết trước khi P khớp hết, hậu tố nhỏ hơn P.

Quy tắc “coi bằng khi mẫu là tiền tố” giúp mọi hậu tố khớp P tạo thành một đoạn liên tục.

### 7.3. Mã Python tìm mọi vị trí

~~~python
def compare_suffix_to_pattern(text, start, pattern):
    for offset, char in enumerate(pattern):
        position = start + offset

        if position >= len(text):
            return -1

        if text[position] < char:
            return -1

        if text[position] > char:
            return 1

    # Mẫu đã khớp hết: hậu tố bắt đầu bằng pattern.
    return 0


def find_pattern(text, sa, pattern):
    n = len(sa)

    # Quy ước riêng: chuỗi rỗng khớp tại mọi ranh giới.
    if pattern == "":
        return list(range(len(text) + 1))

    # Lower bound: phần tử đầu tiên có compare >= 0.
    left = 0
    right = n

    while left < right:
        mid = (left + right) // 2
        comparison = compare_suffix_to_pattern(
            text, sa[mid], pattern
        )

        if comparison < 0:
            left = mid + 1
        else:
            right = mid

    first = left

    # Upper bound: phần tử đầu tiên có compare > 0.
    left = first
    right = n

    while left < right:
        mid = (left + right) // 2
        comparison = compare_suffix_to_pattern(
            text, sa[mid], pattern
        )

        if comparison <= 0:
            left = mid + 1
        else:
            right = mid

    return sa[first:left]
~~~

Hàm trả vị trí theo **thứ tự suffix array**, không phải thứ tự tăng dần của vị trí trong văn bản. Nếu caller cần vị trí theo thứ tự xuất hiện trong văn bản, có thể sắp xếp kết quả thêm.

### 7.4. Ví dụ

~~~python
text = "banana"
sa = suffix_array(text)

assert find_pattern(text, sa, "ana") == [3, 1]
assert find_pattern(text, sa, "ban") == [0]
assert find_pattern(text, sa, "xyz") == []
assert find_pattern(text, sa, "") == [0, 1, 2, 3, 4, 5, 6]
~~~

### 7.5. Độ phức tạp tìm kiếm

Mỗi phép so sánh hậu tố với mẫu tốn tối đa O(m), với m là độ dài mẫu. Binary search thực hiện O(log n) lần so sánh; sau đó trả k vị trí:

\[
O(m\log n+k).
\]

Nếu cần sắp xếp k vị trí theo thứ tự văn bản, cộng thêm O(k log k).

Có những thuật toán tìm kiếm trên suffix array dùng LCP-aware binary search để giảm việc so sánh lại tiền tố, nhưng bản cơ bản trên dễ hiểu và phù hợp để học cơ chế định vị đoạn khớp.

## 8. Tìm chuỗi con lặp dài nhất

### 8.1. Quan sát từ LCP

Nếu hai hậu tố có LCP bằng h, thì có một chuỗi con độ dài h xuất hiện ở ít nhất hai vị trí.

Để tìm chuỗi con lặp dài nhất giữa mọi cặp vị trí, chỉ cần lấy LCP lớn nhất giữa hai hậu tố kề nhau trong suffix array:

\[
L=\max_{1\le r<n} LCP[r].
\]

Lý do: nếu một chuỗi con P xuất hiện ở nhiều hậu tố, các hậu tố có tiền tố P tạo thành một đoạn liên tục trong thứ tự từ điển. Trong đoạn đó phải có ít nhất một cặp kề nhau cùng chia sẻ tiền tố P.

### 8.2. Ví dụ banana

~~~text
SA  = [5, 3, 1, 0, 4, 2]
LCP = [0, 1, 3, 0, 0, 2]
~~~

Giá trị lớn nhất là 3, tại **LCP[2]**. Hai hậu tố tương ứng là:

- **SA[1] = 3**: ana
- **SA[2] = 1**: anana

Chuỗi con chung dài nhất là **ana**, xuất hiện tại vị trí 1 và 3.

### 8.3. Mã Python

~~~python
def longest_repeated_substring(text, sa, lcp):
    if len(text) < 2:
        return ""

    best_order = max(range(1, len(sa)), key=lambda r: lcp[r])
    best_length = lcp[best_order]

    if best_length == 0:
        return ""

    start = sa[best_order]
    return text[start:start + best_length]
~~~

### 8.4. Nhiều lần xuất hiện

Nếu cần chuỗi con xuất hiện ít nhất k lần, ta cần xét một cửa sổ gồm k hậu tố liên tiếp trong suffix array. Độ dài tiền tố chung của cả cửa sổ bằng giá trị nhỏ nhất trong các LCP nằm giữa những hậu tố đó.

Bài toán khi đó trở thành tìm cửa sổ k−1 phần tử có minimum lớn nhất trong LCP array; có thể dùng deque đơn điệu để giải trong O(n) sau khi đã có SA và LCP.

## 9. Đếm số chuỗi con phân biệt

Một chuỗi dài n có tổng số chuỗi con không rỗng theo vị trí là:

\[
\frac{n(n+1)}{2}.
\]

Nhưng nhiều chuỗi con có nội dung giống nhau. Suffix array và LCP giúp đếm số nội dung phân biệt.

### 9.1. Đóng góp của từng hậu tố

Hậu tố bắt đầu tại vị trí i có độ dài n−i, do đó có n−i tiền tố không rỗng. Mỗi tiền tố tương ứng một chuỗi con bắt đầu tại i.

Khi xét hậu tố **SA[r]**, những tiền tố có độ dài không vượt **LCP[r]** đã xuất hiện như tiền tố của hậu tố đứng ngay trước nó. Chúng không tạo chuỗi con mới.

Vì vậy, hậu tố ở hạng r đóng góp:

\[
(n-SA[r])-LCP[r]
\]

chuỗi con mới.

### 9.2. Công thức tổng

Cộng đóng góp của mọi hậu tố:

\[
DistinctSubstrings
=
\frac{n(n+1)}{2}
-
\sum_{r=0}^{n-1}LCP[r].
\]

Theo quy ước bài này, LCP[0] = 0 nên có thể cộng toàn bộ mảng.

### 9.3. Ví dụ banana

Với n = 6:

\[
\frac{6\cdot7}{2}=21.
\]

Tổng LCP:

\[
0+1+3+0+0+2=6.
\]

Số chuỗi con phân biệt:

\[
21-6=15.
\]

### 9.4. Mã Python

~~~python
def count_distinct_substrings(text, sa, lcp):
    n = len(text)
    return n * (n + 1) // 2 - sum(lcp)
~~~

Độ phức tạp sau khi đã có SA và LCP là O(n) thời gian và O(1) bộ nhớ phụ cho phép tính tổng.

## 10. Chuỗi con chung dài nhất giữa hai văn bản

### 10.1. Ghép hai chuỗi bằng ký tự phân cách

Cho hai chuỗi A và B. Ta muốn tìm chuỗi con liên tiếp dài nhất xuất hiện trong cả hai.

Có thể tạo chuỗi kết hợp:

\[
T=A+\#+B
\]

trong đó # là ký tự phân cách không xuất hiện trong A hoặc B.

Sau đó xây suffix array và LCP của T. Mỗi hậu tố bắt đầu:

- Trước vị trí separator thuộc A.
- Sau separator thuộc B.
- Đúng tại separator không thuộc chuỗi nào và được bỏ qua.

### 10.2. Tại sao xét hai hậu tố kề nhau khác nguồn?

Trong suffix array của chuỗi kết hợp, những hậu tố từ A và B được sắp chung. Tiền tố chung dài nhất giữa một hậu tố thuộc A và một hậu tố thuộc B sẽ được thể hiện ở một cặp kề nhau khác nguồn có LCP ít nhất bằng độ dài đó.

Vì vậy, chỉ cần quét các cặp kề nhau mà một hậu tố bắt đầu trong A và hậu tố kia bắt đầu trong B, lấy LCP lớn nhất.

### 10.3. Mã Python

Hàm dưới đây dùng ký tự NUL làm separator và yêu cầu ký tự này không xuất hiện trong hai đầu vào.

~~~python
def longest_common_substring(a, b):
    if not a or not b:
        return ""

    separator = "\0"

    if separator in a or separator in b:
        raise ValueError("đầu vào chứa ký tự separator NUL")

    combined = a + separator + b
    sa = suffix_array(combined)
    lcp = lcp_array(combined, sa)

    split = len(a)
    best_length = 0
    best_start_a = 0

    for order in range(1, len(sa)):
        left_start = sa[order - 1]
        right_start = sa[order]

        left_in_a = left_start < split
        right_in_a = right_start < split
        left_in_b = left_start > split
        right_in_b = right_start > split

        if left_in_a and right_in_b:
            start_a = left_start
            start_b = right_start
        elif right_in_a and left_in_b:
            start_a = right_start
            start_b = left_start
        else:
            continue

        length = min(
            lcp[order],
            split - start_a,
            len(combined) - start_b,
        )

        if length > best_length:
            best_length = length
            best_start_a = start_a

    return a[best_start_a:best_start_a + best_length]
~~~

Ví dụ:

~~~python
assert longest_common_substring("banana", "ananas") == "anana"
assert longest_common_substring("abcd", "xyz") == ""
assert longest_common_substring("", "anything") == ""
~~~

Ký tự phân cách phải không xuất hiện trong đầu vào; nếu dữ liệu cho phép mọi ký tự, hãy chuyển chuỗi thành dãy số nguyên và chọn một sentinel ngoài miền ký tự, hoặc dùng thuật toán suffix array tổng quát trên alphabet đã mã hóa.

## 11. So sánh suffix array với trie và KMP

Các cấu trúc chỉ mục chuỗi giải quyết những kiểu truy vấn khác nhau.

| Cấu trúc | Thông tin lưu | Truy vấn phù hợp | Đặc điểm |
| --- | --- | --- | --- |
| Trie | Các tiền tố chung của tập từ | Prefix lookup, autocomplete | Tìm theo ký tự; bộ nhớ phụ thuộc số nút và alphabet |
| KMP prefix-function | Độ dài border của từng prefix | Tìm một mẫu trong văn bản | Tìm một mẫu trong O(n+m), không cần index nhiều mẫu |
| Suffix array | Thứ tự tất cả hậu tố | Tìm nhiều mẫu, lặp chuỗi, so sánh hậu tố | Mảng chỉ số gọn, thường cần O(n log² n) để xây bằng cách doubling ở trên |
| LCP array | LCP của các hậu tố kề nhau trong SA | Chuỗi con lặp, distinct substrings, LCS | Bổ sung cấu trúc thông tin cho suffix array |

### 11.1. Khi nào chọn trie?

Nếu tập dữ liệu là nhiều từ và truy vấn thường hỏi “có từ nào bắt đầu bằng prefix P không?”, trie thường tự nhiên hơn. Trie chia sẻ các tiền tố chung của nhiều từ.

### 11.2. Khi nào chọn KMP?

Nếu chỉ cần tìm một mẫu trong một văn bản một lần, KMP có thể đơn giản và tiết kiệm bộ nhớ hơn việc xây suffix array. KMP tiền xử lý mẫu trong O(m), rồi quét văn bản trong O(n).

### 11.3. Khi nào chọn suffix array?

Suffix array phù hợp khi:

- Có nhiều truy vấn tìm mẫu trên cùng một văn bản.
- Cần sắp xếp và so sánh các hậu tố.
- Cần tìm chuỗi con lặp dài nhất hoặc đếm chuỗi con phân biệt.
- Cần giải bài toán chuỗi con chung bằng chỉ mục chung.
- Muốn một biểu diễn gọn hơn suffix tree trong nhiều ứng dụng.

## 12. Độ phức tạp tổng hợp

Gọi n là độ dài văn bản, m là độ dài mẫu, k là số vị trí khớp.

| Thao tác | Độ phức tạp trong cách cài đặt bài |
| --- | --- |
| Xây suffix array bằng prefix doubling + sort | O(n log² n) |
| Xây mảng rank từ SA | O(n) |
| Xây LCP bằng Kasai | O(n) |
| Tìm mẫu bằng hai binary search | O(m log n + k) |
| Lấy LCP lớn nhất | O(n) |
| Chuỗi con lặp dài nhất sau SA/LCP | O(n) để tìm max, O(1) để cắt kết quả |
| Đếm chuỗi con phân biệt sau SA/LCP | O(n) |
| Bộ nhớ SA, rank, LCP | O(n) |
| Bộ nhớ chuỗi gốc | O(n) |

Với cài đặt prefix doubling dùng comparison sort trong Python, xây suffix array là O(n log² n). Các biến thể radix/counting sort có thể đạt O(n log n); không nên gán cận O(n log n) cho đoạn code dùng sort ở mục 3.

Nếu tìm nhiều mẫu trên cùng văn bản, chi phí xây chỉ mục được trả một lần; mỗi truy vấn sau đó dùng suffix array. Nếu chỉ tìm một mẫu duy nhất, thuật toán KMP có thể phù hợp hơn.

## 13. Những lỗi thường gặp

**Lỗi 1 — Nhầm suffix array với danh sách các chuỗi hậu tố đã sao chép.** SA chỉ lưu chỉ số bắt đầu, giúp tránh O(n²) bộ nhớ ký tự.

**Lỗi 2 — So sánh hậu tố như các chuỗi không có điểm kết thúc.** Khi một hậu tố là tiền tố của hậu tố khác, hậu tố ngắn hơn đứng trước.

**Lỗi 3 — Quên sentinel nhỏ hơn mọi rank ở cuối chuỗi.** Trong prefix doubling, phần thứ hai của cặp rank ngoài phạm vi phải có giá trị nhỏ nhất.

**Lỗi 4 — Gán rank mới không theo thứ tự cặp.** Rank phải tăng khi cặp rank thay đổi; nếu không, vòng doubling tiếp theo không phản ánh thứ tự đúng.

**Lỗi 5 — Nhầm rank và SA.** SA ánh xạ hạng sang vị trí; rank ánh xạ vị trí sang hạng.

**Lỗi 6 — Định nghĩa LCP không nhất quán.** Bài này dùng LCP[r] giữa SA[r−1] và SA[r], đặt LCP[0]=0. Nếu dùng convention bên phải, công thức và code phải đổi cùng nhau.

**Lỗi 7 — Tính từng LCP từ đầu.** Có thể tốn O(n²); Kasai tái sử dụng độ dài chung đã biết để đạt O(n).

**Lỗi 8 — Không reset biến common khi hậu tố là nhỏ nhất.** Với convention so predecessor, khi rank[i]=0 phải đặt common=0 trước khi chuyển tiếp.

**Lỗi 9 — Nghĩ LCP là prefix-function KMP.** LCP array trong bài so sánh hai hậu tố kề nhau trong SA; prefix-function so tiền tố với hậu tố của từng prefix.

**Lỗi 10 — Dùng binary search thông thường nhưng xử lý sai prefix.** Nếu mẫu đã khớp hết, hậu tố phải được xem là khớp ngay cả khi còn ký tự phía sau.

**Lỗi 11 — Chỉ tìm một vị trí khớp.** Tất cả hậu tố bắt đầu bằng mẫu tạo thành một đoạn liên tục; cần hai biên lower/upper bound.

**Lỗi 12 — Quên quy ước kết quả của mẫu rỗng.** Trong code bài này, mẫu rỗng khớp tại n+1 ranh giới chuỗi; đây là lựa chọn API cần ghi rõ.

**Lỗi 13 — Dùng LCP lớn nhất nhưng cắt từ sai vị trí.** LCP[r] so sánh SA[r−1] và SA[r]; có thể cắt từ một trong hai vị trí đó.

**Lỗi 14 — Đếm chuỗi con phân biệt bằng tổng độ dài hậu tố.** Phải trừ đi tổng LCP để loại các tiền tố đã xuất hiện.

**Lỗi 15 — Ghép hai chuỗi mà separator xuất hiện trong dữ liệu.** Separator phải là ký tự ngoài alphabet đầu vào, nếu không LCP có thể vượt qua ranh giới ghép.

**Lỗi 16 — Giả định thứ tự code point là thứ tự từ điển ngôn ngữ.** Unicode normalization và collation có thể thay đổi cách so sánh; chỉ mục phải dùng cùng quy tắc với truy vấn.

## 14. Bài tập vận dụng có đáp án

Dùng chuỗi **banana** với chỉ số bắt đầu từ 0.

~~~text
SA  = [5, 3, 1, 0, 4, 2]
LCP = [0, 1, 3, 0, 0, 2]
~~~

### Bài 1 — Hậu tố tại vị trí 3

Hậu tố bắt đầu ở vị trí 3 là gì?

**Đáp án:** ana.

### Bài 2 — Hậu tố nhỏ nhất

Hậu tố nhỏ nhất theo thứ tự từ điển bắt đầu ở vị trí nào?

**Đáp án:** Vị trí 5, hậu tố a.

### Bài 3 — Rank của vị trí 1

Hậu tố anana đứng ở hạng nào trong SA?

**Đáp án:** rank[1] = 2.

### Bài 4 — LCP giữa hai hậu tố kề nhau

LCP[2] bằng bao nhiêu và so sánh hai hậu tố nào?

**Đáp án:** 3; so hậu tố bắt đầu ở SA[1]=3 (ana) với SA[2]=1 (anana).

### Bài 5 — Mẫu ana

Tìm mẫu ana trả về những vị trí nào theo thứ tự suffix array?

**Đáp án:** [3, 1].

### Bài 6 — Chuỗi con lặp dài nhất

Chuỗi con lặp dài nhất của banana là gì?

**Đáp án:** ana, độ dài 3.

### Bài 7 — Số chuỗi con phân biệt

banana có bao nhiêu chuỗi con không rỗng phân biệt?

**Đáp án:** 15, vì 21 chuỗi con theo vị trí trừ tổng LCP bằng 6.

### Bài 8 — Chuỗi không có ký tự lặp

Chuỗi abc có LCP giữa các hậu tố kề nhau bằng bao nhiêu?

**Đáp án:** Mọi giá trị LCP đều bằng 0; số chuỗi con phân biệt là 6.

### Bài 9 — Chuỗi lặp toàn ký tự

Với chuỗi aaaa, suffix array theo thứ tự là gì?

**Đáp án:** [3, 2, 1, 0], vì a đứng trước aa, rồi aaa, aaaa.

### Bài 10 — Kasai

Tại sao Kasai giảm biến common đi một sau mỗi vị trí?

**Đáp án:** Khi dịch cả hai hậu tố sang phải một ký tự, tiền tố chung đã biết giảm ít nhất một ký tự; có thể bắt đầu so sánh tiếp từ common−1.

### Bài 11 — Convention LCP

Nếu tài liệu khác định nghĩa LCP[r] là LCP giữa SA[r] và SA[r+1], phần tử 0 nên đặt ở đâu?

**Đáp án:** Theo convention đó thường đặt phần tử cuối cùng bằng 0; phải dùng nhất quán với code và công thức.

### Bài 12 — Tìm kiếm mẫu

Vì sao cần hai lần binary search khi tìm mẫu?

**Đáp án:** Một lần tìm đầu đoạn hậu tố bắt đầu bằng mẫu, một lần tìm cuối đoạn; nhờ đó lấy được tất cả vị trí xuất hiện.

### Bài 13 — Chuỗi con chung

Khi ghép hai chuỗi để tìm longest common substring, vì sao cần separator duy nhất?

**Đáp án:** Để tiền tố chung không vượt qua ranh giới ghép và nhầm ký tự kết thúc chuỗi thứ nhất với dữ liệu thật.

### Bài 14 — Chọn chỉ mục

Nếu chỉ cần tìm một mẫu trong một văn bản một lần, có nhất thiết xây suffix array không?

**Đáp án:** Không. KMP có thể tìm trong O(n+m) mà không cần xây chỉ mục hậu tố; suffix array phù hợp hơn khi có nhiều truy vấn hoặc các bài toán hậu tố/LCP.

## 15. Quy trình chọn và sử dụng suffix array

Khi giải bài toán chuỗi, hãy xác định:

1. **Dữ liệu:** một văn bản hay nhiều văn bản; ký tự được so theo byte, code point hay collation nào?
2. **Truy vấn:** tìm mẫu, tìm prefix, tìm chuỗi lặp, đếm substring hay tìm chuỗi con chung?
3. **Chỉ mục:** có nhiều truy vấn trên cùng văn bản để đáng xây suffix array không?
4. **Quy ước:** SA lưu vị trí bắt đầu; rank là mảng nghịch đảo; xác định rõ LCP so predecessor hay successor.
5. **Xây dựng:** dùng prefix doubling; nếu cần hiệu năng cao hơn, cân nhắc radix/counting sort.
6. **LCP:** dùng Kasai để tính O(n), tránh so sánh lại từng cặp từ đầu.
7. **Tìm mẫu:** dùng lower bound và upper bound với phép so sánh prefix-aware.
8. **Chuỗi lặp:** lấy max LCP; với ít nhất k lần xuất hiện, xét minimum LCP trên cửa sổ k hậu tố.
9. **Nhiều văn bản:** ghép bằng separator không xuất hiện trong dữ liệu và phân loại nguồn hậu tố.
10. **Kiểm thử:** dùng chuỗi rỗng, một ký tự, mọi ký tự giống nhau, ký tự không lặp, mẫu dài hơn văn bản và mẫu xuất hiện ở cuối chuỗi.
11. **Độ phức tạp:** phân biệt cận của code prefix doubling dùng sort với các thuật toán xây SA tuyến tính hoặc O(n log n).
12. **Lựa chọn thay thế:** trie cho prefix của nhiều từ; KMP cho một mẫu; suffix array cho nhiều truy vấn và phân tích hậu tố.

## 16. Tổng kết

**Suffix array** sắp xếp tất cả hậu tố của một chuỗi bằng cách lưu vị trí bắt đầu của chúng. Với prefix doubling, ta tăng gấp đôi độ dài đoạn được xếp hạng qua mỗi vòng và xây SA trong O(n log² n) bằng comparison sort trong phiên bản Python của bài.

**LCP array** lưu độ dài tiền tố chung giữa các hậu tố kề nhau trong suffix array. Bài dùng quy ước LCP[r] so sánh SA[r−1] với SA[r], LCP[0]=0. Thuật toán **Kasai** tận dụng tiền tố chung của vị trí trước để tính toàn bộ LCP trong O(n).

Kết hợp SA và LCP giúp:

- Tìm mẫu bằng hai binary search trong O(m log n + k).
- Tìm chuỗi con lặp dài nhất bằng giá trị LCP lớn nhất.
- Đếm số chuỗi con phân biệt bằng tổng số tiền tố của hậu tố trừ tổng LCP.
- Tìm chuỗi con chung dài nhất giữa hai văn bản bằng cách ghép chúng với separator duy nhất và xét cặp hậu tố kề nhau khác nguồn.

Hãy giữ nhất quán ba mảng/khái niệm: **SA ánh xạ hạng sang vị trí, rank ánh xạ vị trí sang hạng, LCP đo tiền tố chung của hậu tố kề nhau**. Khi quy ước chỉ số rõ ràng, các thuật toán tìm kiếm và phân tích chuỗi dựa trên chúng sẽ dễ triển khai và kiểm chứng hơn.
