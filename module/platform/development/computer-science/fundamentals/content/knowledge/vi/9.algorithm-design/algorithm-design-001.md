# Vét cạn và sử dụng lời giải đơn giản làm mốc đối chiếu

> **Chương:** Thiết kế thuật toán  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu đến phân tích độ phức tạp; liên hệ với chương trình thực thi trên hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế.

Khi gặp một bài toán mới, nhiều người tìm ngay thuật toán nhanh nhất. Nhưng nếu chưa hiểu thế nào là đáp án đúng, việc tối ưu sớm rất dễ tạo ra một chương trình **chạy nhanh nhưng trả kết quả sai**. Một chiến lược thiết kế đáng tin cậy là viết trước **lời giải đơn giản, dễ kiểm tra**; với bài toán thích hợp, lời giải đó là **vét cạn (brute force)**: liệt kê tất cả phương án có thể có, kiểm tra từng phương án và chọn đáp án thỏa yêu cầu.

Vét cạn có thể chậm, song nó làm rõ phạm vi tìm kiếm, điều kiện đúng và những tình huống biên. Một triển khai đơn giản được kiểm chứng có thể làm **mốc đối chiếu (baseline/reference implementation)** để thử nghiệm thuật toán tối ưu hơn. Tuy nhiên, **vét cạn không đồng nghĩa với mọi baseline**; và **đơn giản không tự động đồng nghĩa với đúng**. Điều cần học là cách tạo mốc đáng tin, chứng minh giới hạn của nó và sử dụng đúng phạm vi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đặc tả bài toán thành **đầu vào**, **đầu ra**, **ràng buộc**, **tiêu chí đúng** và **tiêu chí tối ưu** trước khi chọn thuật toán.
2. Phân biệt **vét cạn**, **tìm kiếm có cắt tỉa**, **heuristic**, **baseline** và **oracle kiểm thử**.
3. Xây dựng thuật toán vét cạn bằng vòng lặp, đệ quy hoặc biểu diễn bitmask; giải thích tính đầy đủ và tính đúng của phép liệt kê.
4. Phân tích các quy mô không gian tìm kiếm như \(n^2\), \(2^n\), \(n!\), và \(\binom{n}{k}\), cùng chi phí kiểm tra mỗi ứng viên.
5. Viết một lời giải đơn giản làm chuẩn cho thuật toán nhanh hơn; so sánh **ngữ nghĩa đầu ra**, không chỉ so chuỗi in ra hoặc thời gian.
6. Tạo kiểm thử đối chiếu (differential testing), kiểm thử biên, kiểm thử thuộc tính và phản ví dụ cho những tối ưu không an toàn.
7. Thiết kế phép đo hiệu năng công bằng, có thể tái lập và biết khi nào baseline không còn chạy được trên dữ liệu lớn.

## 2. Bắt đầu từ đặc tả, không bắt đầu từ vòng lặp

### 2.1. Ba dạng bài toán thường gặp

Một thuật toán chỉ có ý nghĩa khi đầu ra được xác định rõ. Ba dạng phổ biến:

| Dạng bài toán | Yêu cầu | Ví dụ | Điều kiện cần chứng minh |
| --- | --- | --- | --- |
| **Quyết định** | Trả **có/không** | Có tập con nào có tổng bằng T? | Có khi và chỉ khi tồn tại lời giải hợp lệ |
| **Tìm kiếm** | Trả một **nhân chứng** hợp lệ | Trả cặp chỉ số có tổng bằng T | Nhân chứng thỏa ràng buộc; nếu báo không có thì thật sự không có |
| **Tối ưu hóa** | Trả lời giải tốt nhất | Chọn ít thiết bị nhất để phủ tất cả khu vực | Nghiệm khả thi và không có nghiệm khả thi tốt hơn |

Phải phân biệt **tính khả thi** với **tính tối ưu**. Ví dụ trong bài toán đường đi ngắn nhất, một đường nối đỉnh đầu và cuối có thể hợp lệ nhưng chưa phải ngắn nhất. Thuật toán vét cạn tìm nghiệm tối ưu chỉ khi nó **bao phủ mọi ứng viên cần xét** và **so sánh theo đúng hàm mục tiêu**.

### 2.2. Mẫu đặc tả trước khi thiết kế

Ví dụ bài toán **Two Sum**:

> Cho danh sách số nguyên `a` dài n và số nguyên `target`. Tìm hai **chỉ số khác nhau** \(i,j\) với \(0\le i<j<n\) sao cho \(a_i+a_j=\text{target}\). Nếu có nhiều cặp, trả cặp có thứ tự từ điển nhỏ nhất: ưu tiên i nhỏ hơn, rồi j nhỏ hơn. Nếu không có cặp nào, trả `None`.

Với đặc tả ấy:

- Đầu vào là **số nguyên**; không tự suy mở rộng sang float vì so sánh dấu phẩy động có các tình huống riêng.
- Hai chỉ số **phải khác nhau**, nhưng **hai giá trị có thể giống nhau** nếu chúng nằm ở hai vị trí.
- Kết quả có kiểu `tuple[int, int] | None` theo Python 3.10+.
- Nếu không có đáp án thì `None` mang ý nghĩa rõ ràng, không phải cặp rỗng hoặc `(-1, -1)`.
- Quy định **cặp nhỏ nhất theo thứ tự từ điển** tránh tranh cãi khi so sánh hai thuật toán đều tìm được cặp hợp lệ nhưng trả hai cặp khác nhau.

Nếu yêu cầu thực tế chỉ là “trả **bất kỳ** một cặp hợp lệ”, việc so sánh hai đầu ra cần kiểm tra **tính hợp lệ** và **có nghiệm hay không**, chứ không bắt buộc hai cặp phải bằng nhau. **Mốc đối chiếu tốt phải khớp hợp đồng đầu ra**, không áp đặt thêm quy tắc mà bài toán chưa có.

### 2.3. Quy trình thiết kế tổng quát

~~~mermaid
flowchart TD
    A["Đặc tả đầu vào, đầu ra, điều kiện đúng"] --> B["Xác định không gian ứng viên"]
    B --> C["Chọn cách liệt kê đầy đủ"]
    C --> D["Viết bộ kiểm tra ứng viên"]
    D --> E["Chọn đáp án theo tiêu chí"]
    E --> F["Chứng minh và thử nghiệm baseline"]
    F --> G["Xây thuật toán nhanh hơn"]
    G --> H["Đối chiếu kết quả trên dữ liệu nhỏ"]
    H --> I["Đo hiệu năng và kiểm tra đầu vào lớn"]
~~~

Trong quy trình này, baseline là **điểm khởi đầu để suy luận và kiểm chứng**, không phải mục tiêu cuối cùng hay tiêu chuẩn tuyệt đối trong mọi môi trường.

## 3. Vét cạn là gì và khi nào trả lời chính xác?

**Vét cạn (exhaustive search / brute force)** là chiến lược kiểm tra một tập các ứng viên sao cho mọi lời giải cần xét đều nằm trong tập ấy. Với bài toán hữu hạn, một mẫu thông dụng:

~~~text
best = chưa có nghiệm
for mỗi ứng viên c trong không gian ứng viên:
    if c thỏa tất cả ràng buộc:
        if chưa có best hoặc c tốt hơn best:
            best = c
return best
~~~

Khi đầu ra chỉ cần một nhân chứng, có thể **dừng ở ứng viên hợp lệ đầu tiên** nếu quy định đầu ra cho phép. Khi tìm tối ưu, không thể tùy tiện dừng ở nghiệm khả thi đầu tiên; cần kiểm tra hoặc loại trừ hợp lệ tất cả ứng viên có khả năng tốt hơn.

### 3.1. Ba điều kiện để vét cạn đáng tin

1. **Đầy đủ (completeness):** mọi ứng viên có thể là lời giải đều được sinh ra, hoặc mọi lời giải đều có đại diện không bị bỏ sót.
2. **Kiểm tra đúng (correctness of predicate):** bộ kiểm tra phân biệt chính xác ứng viên hợp lệ và không hợp lệ, kể cả trường hợp biên.
3. **Quy tắc lựa chọn đúng:** nếu cần tối ưu hoặc ưu tiên thứ tự, thuật toán cập nhật kết quả đúng theo tiêu chí ấy.

Ba điều kiện này độc lập. Một bộ sinh đúng nhưng bộ kiểm tra sai sẽ cho đáp án sai; một bộ kiểm tra đúng nhưng bộ sinh bỏ sót ứng viên cũng vậy. Một thuật toán tìm được nghiệm hợp lệ nhưng **không so sánh hết phương án tốt hơn** thì chưa chứng minh được tính tối ưu.

### 3.2. Tính đúng của mẫu vét cạn

Giả sử tập ứng viên hữu hạn là \(C\); hàm \(\operatorname{valid}(c)\) kiểm tra chính xác ràng buộc; hàm \(\operatorname{cost}(c)\) trả chi phí phải **tối thiểu hóa**.

Sau khi xử lý k ứng viên đầu tiên, có thể dùng bất biến:

> `best` là ứng viên hợp lệ có chi phí nhỏ nhất trong k ứng viên đã xét, hoặc “chưa có nghiệm” nếu chưa ứng viên nào hợp lệ.

Bất biến đúng ban đầu khi chưa xét gì. Ở bước tiếp theo, ứng viên mới hoặc không hợp lệ, hoặc hợp lệ và được so với `best`, nên bất biến vẫn giữ. Khi duyệt **toàn bộ C**, `best` tối ưu trên C. Nếu C chứa **mọi phương án hợp lệ của bài toán** thì `best` tối ưu cho cả bài toán.

Nếu hai nghiệm có cùng chi phí, quy tắc **phá hòa (tie-break)** phải được đặc tả riêng nếu cần kết quả ổn định.

### 3.3. Vét cạn không luôn là “thử ngẫu nhiên”

Vét cạn cổ điển thường **xem xét có hệ thống** không gian ứng viên; nó có thể sinh theo thứ tự tăng, theo bitmask, theo hoán vị hoặc theo cây đệ quy. **Random search** chọn mẫu ngẫu nhiên có thể hữu ích cho heuristic, nhưng nếu chỉ thử vài phương án thì không thể kết luận đã kiểm tra hết. Chỉ khi quy tắc liệt kê bảo đảm phủ toàn bộ mới được gọi là kiểm tra vét cạn đầy đủ.

### 3.4. Baseline rộng hơn vét cạn

**Baseline** là một cách giải rõ ràng dùng làm mốc so sánh **tính đúng hoặc hiệu năng**. Baseline có thể là:

- Một thuật toán vét cạn chính xác cho đầu vào nhỏ.
- Một thuật toán đơn giản nhưng chính xác và có độ phức tạp đa thức, chẳng hạn tìm tuyến tính thay cho dùng chỉ mục.
- Một heuristic đơn giản nếu mục tiêu là đo **chất lượng của các heuristic**, nhưng khi đó nó **không phải oracle chính xác**.
- Một phiên bản hiện đang triển khai (production baseline) để so độ trễ hoặc tài nguyên giữa các bản phát hành.

Vì vậy cần ghi rõ **baseline nào**, **cam kết nào** và **dữ liệu nào** được phép dùng để đối chiếu.

## 4. Ví dụ 1 — Two Sum bằng vét cạn hai vòng lặp

### 4.1. Thuật toán rõ ràng nhất

Theo đặc tả mục 2, duyệt các cặp \((i,j)\) với \(i<j\) theo thứ tự i tăng, rồi j tăng. Cặp hợp lệ đầu tiên chính là cặp nhỏ nhất theo thứ tự từ điển.

~~~python
def two_sum_brute(a: list[int], target: int) -> tuple[int, int] | None:
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] + a[j] == target:
                return (i, j)
    return None


assert two_sum_brute([2, 7, 11, 15], 9) == (0, 1)
assert two_sum_brute([3, 3], 6) == (0, 1)
assert two_sum_brute([1, 4, 2, 5], 6) == (0, 3)
assert two_sum_brute([1], 2) is None
assert two_sum_brute([], 0) is None
~~~

Điểm hay của cách làm này không phải nhanh, mà là **dễ suy luận**: ta không bỏ qua cặp có thể hợp lệ và không dùng lại một chỉ số. Số lượng cặp được xét khi không có đáp án hoặc đáp án đến sau cùng là:

\[
\binom{n}{2}=\frac{n(n-1)}{2}.
\]

Vì mỗi lần kiểm tra chỉ dùng phép truy cập, cộng và so sánh trên số nguyên có kích thước được xem là chặn bởi một hằng số trong mô hình chi phí, thời gian trường hợp xấu nhất là **\(\Theta(n^2)\)** và bộ nhớ phụ là **\(O(1)\)**. Với số nguyên độ dài bit tùy ý, phải tính thêm chi phí phép toán theo số bit; cách phát biểu \(\Theta(n^2)\) là theo mô hình thao tác số nguyên thông thường.

Nếu có đáp án rất sớm, thuật toán có thể chạy ít bước hơn, nhưng **tối ưu trên một vài đầu vào dễ không xóa được cận trường hợp xấu nhất**.

### 4.2. Một giải pháp nhanh hơn vẫn giữ đúng quy tắc chọn cặp

Để cải thiện thời gian, ta dùng một **bảng băm (dictionary)**. Bài toán khó hơn phiên bản “trả bất kỳ cặp nào”, vì cần giữ **cặp nhỏ nhất theo thứ tự từ điển**. Một cách phù hợp là duyệt chỉ số **từ phải sang trái**, lưu với mỗi giá trị chỉ số nhỏ nhất đã gặp **ở bên phải**:

~~~python
def two_sum_hash(a: list[int], target: int) -> tuple[int, int] | None:
    first_right: dict[int, int] = {}
    answer: tuple[int, int] | None = None

    for i in range(len(a) - 1, -1, -1):
        j = first_right.get(target - a[i])
        if j is not None:
            answer = (i, j)

        # Sau bước i, vị trí i là chỉ số nhỏ nhất đã thấy
        # của giá trị a[i] trong phần hậu tố từ i trở đi.
        first_right[a[i]] = i

    return answer


assert two_sum_hash([2, 7, 11, 15], 9) == (0, 1)
assert two_sum_hash([3, 3], 6) == (0, 1)
assert two_sum_hash([1, 4, 2, 5], 6) == (0, 3)
assert two_sum_hash([1], 2) is None
~~~

**Vì sao đúng?** Trước khi xử lý i, `first_right` chứa chỉ số nhỏ nhất của từng giá trị xuất hiện ở **các vị trí j > i**. Nếu tồn tại `j` sao cho \(a_i+a_j=\text{target}\), phép tra cứu trả **j nhỏ nhất** trong các vị trí hợp lệ cho i. Khi duyệt i giảm dần, mỗi lần tìm được cặp hợp lệ sẽ cập nhật `answer`; ở cuối, `answer` tương ứng **i nhỏ nhất** có cặp, và với i đó là **j nhỏ nhất**. Như vậy kết quả khớp baseline về cả **tính hợp lệ** lẫn **thứ tự ưu tiên**.

Trong mô hình bảng băm có tra cứu/chèn trung bình \(O(1)\), thời gian trung bình hoặc kỳ vọng thường được mô hình hóa **\(O(n)\)** và bộ nhớ **\(O(n)\)**. Đây không phải cận chắc chắn cho mọi triển khai hash table và mọi chuỗi đầu vào đối kháng: va chạm băm, chi phí hash, cấp phát và mô hình máy có thể ảnh hưởng trường hợp xấu.

### 4.3. Cách tối ưu dễ viết nhưng có thể thay đổi đáp án

Một giải pháp bảng băm thông dụng là duyệt từ trái sang phải, kiểm tra phần bù rồi trả cặp đầu tiên tìm thấy. Nó đúng nếu yêu cầu chỉ cần **một cặp hợp lệ**, nhưng có thể **khác baseline** nếu bài toán yêu cầu cặp \((i,j)\) nhỏ nhất theo thứ tự từ điển. Với `[1,4,2,5]` và mục tiêu 6, thứ tự duyệt có thể tìm `(1,2)` trước `(0,3)`.

**Bài học:** trước khi so sánh hai thuật toán, phải xác định “cùng đúng” nghĩa là **cùng giá trị cụ thể** hay chỉ **cùng thỏa quan hệ đặc tả**.

## 5. Ví dụ 2 — Vét cạn tập con bằng bitmask

### 5.1. Bài toán Subset Sum

Cho danh sách số nguyên `nums` dài n, có thể chứa **số âm, số dương và số 0**; tìm một tập **chỉ số khác nhau** sao cho tổng giá trị ở các chỉ số ấy bằng `target`. Cho phép tập rỗng: tổng của tập rỗng là 0. Nếu không có tập hợp lệ, trả `None`.

Với n phần tử, mỗi phần tử có hai lựa chọn: **lấy** hoặc **không lấy**. Tất cả các lựa chọn tạo thành \(2^n\) tập con theo chỉ số. Ta có thể dùng **n bit** để biểu diễn một tập:

~~~text
nums    = [ 3, -2,  7,  1]
index   =   0   1   2   3
mask    =   1   1   0   0   (hiển thị theo thứ tự index)
selected=  {0, 1}
sum     =   3 + (-2) = 1
~~~

Mỗi bit \(i\) bằng 1 nếu chọn phần tử ở chỉ số i, bằng 0 nếu bỏ qua. Ta đánh giá mọi `mask` trong đoạn từ 0 đến \(2^n-1\).

### 5.2. Lời giải vét cạn đơn giản

~~~python
def subset_sum_bruteforce(
    nums: list[int], target: int
) -> list[int] | None:
    n = len(nums)

    for mask in range(1 << n):
        indices = [
            i for i in range(n)
            if (mask >> i) & 1
        ]
        if sum(nums[i] for i in indices) == target:
            return indices

    return None


assert subset_sum_bruteforce([6, -5, 3], 1) == [0, 1]
assert subset_sum_bruteforce([2, 4], 1) is None
assert subset_sum_bruteforce([], 0) == []
assert subset_sum_bruteforce([], 2) is None
assert subset_sum_bruteforce([5, 5], 10) == [0, 1]
~~~

**Lưu ý:** khi `target == 0`, nghiệm rỗng `[]` là hợp lệ. Không kiểm tra “có nghiệm” bằng `if result:`, vì `[]` là falsy trong Python. Dùng `result is not None` để phân biệt **có nghiệm rỗng** với **không có nghiệm**.

### 5.3. Chứng minh đúng và độ phức tạp

Mỗi tập con chỉ số của \(\{0,\ldots,n-1\}\) ứng với đúng một bitmask có n bit; duyệt toàn bộ \(\text{mask}\in[0,2^n-1]\) sẽ **không bỏ sót tập con nào**. Với một mask, code lấy đúng các chỉ số có bit 1 rồi tính đúng tổng của chúng. Do đó:

- Nếu hàm trả một tập chỉ số, tổng của tập ấy bằng `target` nên tập hợp lệ.
- Nếu hàm trả `None`, mọi mask đã được kiểm tra mà đều không thỏa, nên **không tồn tại** tập con hợp lệ.

Với phép toán số nguyên được xem là chi phí hằng số, có \(2^n\) mask và tối đa n phần tử cần xét cho mỗi mask:

\[
T(n)=O(n\,2^n),\qquad S(n)=O(n)
\]

cho cách hiện thực trên, không tính dữ liệu đầu vào. Chi phí khởi tạo và duyệt bitmask còn phụ thuộc chiều dài bit của số nguyên máy nếu xét mô hình bit-complexity; với mục tiêu nhập môn, đây là cận theo các thao tác cơ bản.

**Thứ tự liệt kê** giúp thuật toán cho đáp án ổn định: nó trả tập có **giá trị mask nhỏ nhất** trong những tập hợp lệ, không nhất thiết tập dùng ít phần tử nhất. Nếu muốn **ít phần tử nhất**, phải đổi tiêu chí và thuật toán chọn; không được suy rằng “đầu tiên trong các mask tăng” cũng tối ưu theo số lượng phần tử.

### 5.4. Không cắt tỉa sai khi có số âm

Một ý tưởng tưởng hợp lý: “nếu tổng hiện tại đã lớn hơn target, không cần xét thêm phần tử”. Với **mọi số đều không âm**, và ta chỉ còn **thêm phần tử** nên tổng không thể giảm, quy tắc này có thể được dùng an toàn trong tìm kiếm theo thứ tự thích hợp. Nhưng với số âm, nó **sai**.

Phản ví dụ:

~~~text
nums = [6, -5]
target = 1

Sau khi chọn 6: tổng tạm thời 6 > target 1
Nếu cắt nhánh ngay: bỏ lỡ tập {6, -5} có tổng 1
~~~

Cắt tỉa chỉ hợp lệ khi có **chứng minh rằng không lời giải nào trong nhánh bị loại còn đáp ứng yêu cầu**. Với số âm, muốn loại nhánh cần dùng cận chặt hơn, xét các phần tử chưa chọn và phạm vi tổng có thể đạt được.

### 5.5. Hướng phát triển từ baseline

Với Subset Sum, có thể cân nhắc:

- **Đệ quy chọn/bỏ:** cùng \(2^n\) khả năng nhưng diễn tả quyết định theo cây.
- **Backtracking có cắt tỉa:** bỏ nhánh khi chứng minh không thể đạt mục tiêu; đòi hỏi tiền điều kiện.
- **Quy hoạch động:** lưu các tổng có thể đạt; với **số nguyên không âm** và target không âm, một dạng DP có thời gian \(O(n\cdot (\text{target}+1))\) và bộ nhớ phụ thuộc target.
- **Meet-in-the-middle:** chia dãy làm hai nửa, liệt kê tổng của mỗi nửa rồi ghép; có thể giảm mũ từ \(2^n\) xuống mức liên quan \(2^{n/2}\) đổi lấy bộ nhớ đáng kể.

Cận \(O(n\cdot\text{target})\) của DP là **giả đa thức (pseudo-polynomial)**: nếu target được mã hóa nhị phân thì số bit của target chỉ cỡ \(\log_2(\text{target})\); tuyến tính theo **giá trị target** không đồng nghĩa đa thức theo **độ dài mã hóa đầu vào**.

## 6. Ví dụ 3 — Thử hoán vị cho một bài toán tối ưu

### 6.1. Bài toán người du lịch (TSP) cỡ nhỏ

Có n thành phố; xuất phát ở thành phố 0, thăm **mỗi thành phố còn lại đúng một lần**, rồi quay lại 0; hãy tìm chu trình có tổng chi phí thấp nhất. Xét biến thể đơn giản với **đồ thị đầy đủ, vô hướng**, chi phí cạnh là số nguyên không âm, ma trận chi phí đối xứng và đường chéo bằng 0; giả sử \(n\ge2\).

Nếu cố định thành phố 0 là điểm đầu và cuối, ta còn **(n−1)! hoán vị** của những thành phố còn lại. Mỗi hoán vị là một lộ trình hợp lệ theo mô hình đồ thị đầy đủ.

~~~python
from itertools import permutations


def tsp_bruteforce(
    costs: list[list[int]],
) -> tuple[int, tuple[int, ...]]:
    """Yêu cầu: n >= 2; ma trận n×n, đối xứng, đường chéo 0,
    chi phí nguyên không âm, mọi cặp thành phố có cạnh.
    """
    n = len(costs)
    if n < 2:
        raise ValueError("Ví dụ này yêu cầu ít nhất 2 thành phố")

    best_cost: int | None = None
    best_tour: tuple[int, ...] | None = None

    for order in permutations(range(1, n)):
        tour = (0, *order, 0)
        total = sum(
            costs[tour[k]][tour[k + 1]]
            for k in range(n)
        )
        if best_cost is None or total < best_cost:
            best_cost = total
            best_tour = tour

    assert best_cost is not None and best_tour is not None
    return best_cost, best_tour


matrix = [
    [0, 10, 15, 20],
    [10, 0, 35, 25],
    [15, 35, 0, 30],
    [20, 25, 30, 0],
]

cost, route = tsp_bruteforce(matrix)
assert cost == 80
assert route[0] == route[-1] == 0
assert set(route[:-1]) == {0, 1, 2, 3}
~~~

**Tại sao tối ưu?** Mỗi chu trình hợp lệ có thể biểu diễn bằng cách cố định điểm đầu 0 và sắp thứ tự các thành phố còn lại; tất cả thứ tự đều được duyệt. Bộ chọn giữ chi phí nhỏ nhất đã nhìn thấy. Vì đã xét hết mọi chu trình hợp lệ theo mô hình, kết quả tối ưu.

Chi phí tính tổng một tour là \(O(n)\). Có \((n-1)!\) tour nên cận trên là **\(O(n(n-1)!)\)** phép toán cơ bản, bộ nhớ phụ khoảng **\(O(n)\)** không tính ma trận. Tăng n lên vài đơn vị có thể làm số ứng viên nhân lên rất nhanh. Đây là mốc xác minh tốt cho **n nhỏ**, không phải cách triển khai thích hợp cho dịch vụ định tuyến hàng nghìn điểm.

Với ma trận đối xứng, tour thuận và tour ngược có cùng chi phí; có thể giảm phần lặp bằng quy tắc đối xứng nếu chứng minh cách giảm không bỏ nghiệm. Nếu đổi sang TSP không đối xứng hoặc có cạnh bị cấm, phải điều chỉnh ứng viên và bộ kiểm tra; không thể giữ nguyên mọi lập luận.

### 6.2. Vì sao cần oracle dù giải tối ưu bằng thuật toán khác?

Các phương pháp TSP tốt hơn có thể dùng **quy hoạch động trên tập con**, **nhánh-cận**, **heuristic đổi cạnh** hoặc thuật toán xấp xỉ trong những biến thể có điều kiện. Với n nhỏ, nghiệm vét cạn có thể làm mốc để:

- Xác minh thuật toán khác **không báo chi phí nhỏ hơn tối ưu đã xác định** nếu bài toán giống hệt nhau.
- Phát hiện thuật toán mới trả một route **thiếu đỉnh**, **lặp đỉnh** hoặc **không quay về điểm xuất phát**.
- Đo **khoảng cách tới tối ưu** cho heuristic, ví dụ \((\text{cost heuristic} - \text{OPT})/\text{OPT}\) khi OPT > 0.
- Tạo dữ liệu tham chiếu cho kiểm thử hồi quy khi thay đổi cấu trúc dữ liệu hoặc cách tính chi phí.

Nhưng nếu baseline và thuật toán mới **khác mô hình chi phí**, chẳng hạn một bên dùng khoảng cách đường chim bay còn bên kia dùng thời gian thực tế có tắc đường, thì **không thể so như cùng một bài toán tối ưu**.

## 7. Hình dạng không gian tìm kiếm và chi phí vét cạn

### 7.1. Đếm ứng viên trước khi code

Không gian tìm kiếm quyết định mức độ khả thi ban đầu:

| Cấu trúc ứng viên | Số lượng thường gặp | Ví dụ |
| --- | --- | --- |
| Một phần tử trong n phần tử | \(n\) | Tìm phần tử thỏa vị từ |
| Một cặp **khác chỉ số, không xét thứ tự** | \(\binom n2 = n(n-1)/2\) | Two Sum, chọn hai vị trí |
| Mỗi phần tử chọn hoặc bỏ | \(2^n\) | Subset Sum, chọn tính năng |
| Chọn đúng k phần tử không xét thứ tự | \(\binom nk\) | Chọn k cảm biến trong n vị trí |
| Sắp xếp n phần tử phân biệt | \(n!\) | Liệt kê thứ tự công việc |
| Chuỗi độ dài n trên bảng chữ cái có b ký hiệu | \(b^n\) | Sinh toàn bộ mã dài n |
| Chọn một trong b nhánh ở mỗi độ sâu d | \(b^d\) | Cây tìm kiếm không có cắt tỉa |

Tổng thời gian không đơn giản là số ứng viên: nếu có \(N\) ứng viên, mỗi ứng viên phải tạo và kiểm tra mất \(C(n)\), tổng chi phí có thể là **\(O(N\cdot C(n))\)**. Đối với vòng lặp sinh lười (generator), bộ nhớ có thể nhỏ hơn nhiều so với việc **lưu tất cả N ứng viên**.

### 7.2. Cảm nhận tốc độ tăng

| n | \(n(n-1)/2\) | \(2^n\) | \(n!\) |
| ---: | ---: | ---: | ---: |
| 5 | 10 | 32 | 120 |
| 10 | 45 | 1.024 | 3.628.800 |
| 20 | 190 | 1.048.576 | 2.432.902.008.176.640.000 |
| 30 | 435 | 1.073.741.824 | ≈ 2,65 × 10^32 |

Các số trên là **đếm ứng viên**, chưa phải giây hoặc dung lượng thực tế. Mỗi ứng viên còn có chi phí kiểm tra; Python có chi phí khởi tạo đối tượng và gọi hàm khác C++; việc đọc đĩa, gọi mạng hay truy vấn cơ sở dữ liệu còn có độ trễ lớn hơn nhiều.

### 7.3. Vì sao một phép đo ngắn không chứng minh Big-O?

Nếu code mất 2 ms với n = 10 và 4 ms với n = 20, chưa đủ để kết luận nó tuyến tính: kích thước quá nhỏ, thời gian khởi động, cache, bộ lập lịch và dữ liệu đầu vào có thể chi phối kết quả. **Độ phức tạp tiệm cận** là một lập luận về số bước khi n tăng dưới mô hình tính toán; **benchmark** đo hệ quả vận hành trên máy và dữ liệu cụ thể.

Hai loại bằng chứng bổ sung cho nhau: **chứng minh** giúp dự đoán giới hạn tăng trưởng; **đo đạc** giúp biết chương trình thực tế có đạt yêu cầu độ trễ/bộ nhớ trong môi trường sử dụng không.

## 8. Từ vét cạn đến backtracking, branch-and-bound và quy hoạch động

### 8.1. Cây quyết định thay cho danh sách ứng viên

Một lời giải vét cạn có thể sinh ứng viên bằng cách đi qua một **cây lựa chọn**. Với Subset Sum, ở độ sâu i ta quyết định **lấy** hoặc **không lấy** phần tử i:

~~~mermaid
flowchart TD
    A["Bắt đầu: chưa xét phần tử"] --> B["Lấy phần tử 0"]
    A --> C["Bỏ phần tử 0"]
    B --> D["Lấy phần tử 1"]
    B --> E["Bỏ phần tử 1"]
    C --> F["Lấy phần tử 1"]
    C --> G["Bỏ phần tử 1"]
    D --> H["... tiếp tục tới lá"]
    E --> H
    F --> H
    G --> H
~~~

Nếu đi hết cây mà không loại nhánh, ta vẫn xét mọi lựa chọn, tương đương liệt kê \(2^n\) tập con. Tuy nhiên, biểu diễn dạng cây cho phép dừng sớm một nhánh nếu có **chứng minh về các lời giải còn lại trong nhánh ấy**.

### 8.2. Cắt tỉa không làm mất lời giải

Ví dụ với **toàn bộ phần tử không âm** và `target >= 0`, nếu tổng đã chọn vượt target thì thêm phần tử không thể làm tổng giảm. Ta có thể cắt nhánh:

~~~python
def subset_sum_nonnegative(
    nums: list[int], target: int
) -> list[int] | None:
    if target < 0 or any(x < 0 for x in nums):
        raise ValueError("Chỉ nhận số nguyên không âm và target >= 0")

    selected: list[int] = []

    def dfs(i: int, total: int) -> list[int] | None:
        if total == target:
            return selected.copy()
        if i == len(nums) or total > target:
            return None

        # Nhánh chọn nums[i].
        selected.append(i)
        result = dfs(i + 1, total + nums[i])
        selected.pop()
        if result is not None:
            return result

        # Nhánh bỏ nums[i].
        return dfs(i + 1, total)

    return dfs(0, 0)


assert subset_sum_nonnegative([4, 6, 9], 10) == [0, 1]
assert subset_sum_nonnegative([4, 6, 9], 7) is None
assert subset_sum_nonnegative([], 0) == []
~~~

Điều kiện `total > target` là **cắt tỉa hợp lệ nhờ miền số không âm**. Nếu bỏ kiểm tra tiền điều kiện và dùng cùng mã với số âm, lời giải có thể bị bỏ sót. Với một số đầu vào, pruning làm giảm rất nhiều nhánh; nhưng trường hợp xấu nhất vẫn có thể tăng theo hàm mũ.

Hàm trả về một nhân chứng hợp lệ, không cam kết trùng tập chỉ số với baseline theo thứ tự bitmask. Khi đối chiếu hai hàm, cần so **có nghiệm hay không** và **kiểm tra tổng của nhân chứng**, chứ không nhất thiết so trực tiếp danh sách chỉ số.

### 8.3. Nhánh-cận cho bài toán tối ưu

Trong **branch-and-bound**, ta giữ chi phí của nghiệm khả thi tốt nhất đã tìm được (*incumbent*), rồi tính **cận dưới** cho chi phí nhỏ nhất mà một nhánh có thể đạt. Với bài toán **cực tiểu**, nếu:

\[
\operatorname{lowerBound}(\text{nhánh})
\ge \operatorname{cost}(\text{best}),
\]

thì nhánh **không thể tạo nghiệm có chi phí nhỏ hơn** best, nên có thể bỏ nếu chỉ cần **giá trị tối ưu và một nghiệm bất kỳ**. Nếu bài toán còn yêu cầu **phá hòa theo quy tắc thứ tự**, việc bỏ nhánh có khả năng cho nghiệm **bằng chi phí nhưng ưu tiên cao hơn** phải được xét riêng.

Ví dụ TSP với **trọng số cạnh không âm**: chi phí của các cạnh đã đi là một cận dưới đơn giản cho chi phí cuối cùng, vì những cạnh chưa đi không thể làm chi phí giảm. Một cận dưới mạnh hơn có thể tính thêm chi phí tối thiểu bắt buộc của các đoạn chưa đi, miễn được chứng minh không lớn hơn chi phí hoàn tất khả thi tốt nhất từ nhánh.

**Không dùng một giá trị dự đoán tùy ý làm cận toán học.** Nếu “cận dưới” thực ra có thể **lớn hơn** chi phí hoàn tất tốt nhất, thuật toán sẽ cắt mất nghiệm tối ưu.

### 8.4. Quy hoạch động: không tính lại cùng trạng thái

Vét cạn theo cây có thể giải đi giải lại **những bài toán con tương đương**. Ví dụ trong Subset Sum, trạng thái \((i,\text{remaining})\) biểu diễn “từ phần tử thứ i trở đi, còn cần đạt tổng bao nhiêu?”. Nếu nhiều đường đi tới cùng trạng thái, có thể **ghi nhớ (memoization)** kết quả thay vì tính lại.

Quy hoạch động cần xác định đúng **thông tin trạng thái đủ**: hai đường đi chỉ có thể dùng chung kết quả nếu chúng có cùng bài toán tiếp diễn theo đặc tả. Bỏ sót một biến có ảnh hưởng đến tương lai có thể khiến bảng ghi nhớ trả kết quả sai, dù chương trình rất nhanh.

### 8.5. Không nhầm các chiến lược

| Chiến lược | Khác biệt chính | Có giữ tính tối ưu/đầy đủ không? |
| --- | --- | --- |
| Vét cạn đầy đủ | Duyệt hết ứng viên cần xét | Có, nếu bộ sinh và phép kiểm tra đúng |
| Backtracking | Tạo ứng viên theo nhánh, quay lui | Có thể có, nếu không loại nhánh hợp lệ |
| Branch-and-bound | Cắt nhánh dựa trên cận chứng minh được | Có thể giữ tối ưu nếu cận đúng |
| Quy hoạch động | Gộp các trạng thái con trùng nhau | Có nếu trạng thái và truy hồi đúng |
| Greedy | Chọn quyết định cục bộ theo quy tắc | Chỉ tối ưu trong những bài toán có chứng minh thích hợp |
| Heuristic | Tìm phương án tốt trong ngân sách | Không mặc nhiên có bảo đảm tối ưu |
| Random search | Thử các phương án ngẫu nhiên | Không đầy đủ nếu không kiểm tra hết không gian |

Điểm chung của quá trình cải tiến là **loại bớt phép thử không cần thiết**. Mỗi phép loại bỏ cần có lý do: dùng cận, dùng cấu trúc dữ liệu, ghi nhớ trạng thái hoặc khai thác tính chất toán học; nếu không có lý do, việc “tối ưu” có thể đánh đổi âm thầm tính đúng.

## 9. Baseline, reference implementation và oracle kiểm thử

### 9.1. Ba vai trò không hoàn toàn trùng nhau

**Baseline hiệu năng** là phương pháp làm mốc về thời gian, bộ nhớ hoặc chất lượng. **Reference implementation** là hiện thực được xem là tuân thủ đặc tả và thường ưu tiên tính rõ ràng. **Test oracle** là cơ chế quyết định **kết quả mong đợi/điều kiện đúng** cho một ca kiểm thử.

Một thuật toán vét cạn đã được kiểm chứng có thể vừa là baseline vừa là oracle trên đầu vào nhỏ. Nhưng ba khái niệm không luôn đồng nhất:

| Đối tượng | Mục đích | Ví dụ |
| --- | --- | --- |
| Baseline hiệu năng | Đo một phiên bản mới có nhanh hơn không | Tìm tuyến tính so với tra cứu băm |
| Baseline chất lượng | Đo cải thiện theo thước đo chất lượng | Greedy ban đầu so với heuristic mới |
| Reference chính xác | Giữ cách giải dễ hiểu theo đặc tả | Two Sum hai vòng lặp |
| Oracle độc lập | Kiểm tra đáp án của một ca thử | Kết quả tính tay, chứng minh, nghiệm vét cạn cỡ nhỏ |
| Bộ kiểm tra nhân chứng | Xác nhận **đầu ra hợp lệ** | Kiểm tra tập chỉ số và tổng bằng target |

Một bộ kiểm tra nhân chứng chỉ có thể nói **đáp án trả về đúng loại/hợp lệ**, không chứng minh rằng **không còn đáp án tốt hơn** hoặc **không tồn tại đáp án** nếu thuật toán báo `None`. Đó là lý do nghiệm vét cạn chính xác hữu ích trên dữ liệu nhỏ.

### 9.2. Baseline cũng phải được kiểm tra

Chỉ vì code ngắn không có nghĩa nó không lỗi. Các nguồn sai điển hình:

- Quên xét tập rỗng, phần tử đầu/cuối, hoặc trường hợp một phần tử.
- Nhầm `i != j` với `a[i] != a[j]`.
- Không kiểm tra tất cả cạnh/điều kiện cứng khi đánh giá ứng viên.
- Khởi tạo `best = 0` sai khi chi phí có thể âm hoặc chưa có nghiệm.
- Gộp hai nghiệm có thứ tự khác nhau theo một quy tắc không hợp lệ.
- Dùng `if result:` và đánh đồng `[]` với không có nghiệm.
- Tính sai hàm mục tiêu, đặc biệt khi có điểm quay về trong tour.
- Tạo ứng viên từ dữ liệu bị biến đổi trong quá trình duyệt mà không có chủ ý.

Một mốc tham chiếu mạnh cần có **đặc tả độc lập**, **bằng chứng tính đúng** và **kiểm thử biên**. Nếu baseline và thuật toán mới dùng cùng một hàm tính chi phí bị lỗi, so sánh khớp nhau vẫn có thể là **cùng sai**.

### 9.3. Khác biệt giữa đúng ngữ nghĩa và bằng nhau từng byte

Nếu bài toán chỉ yêu cầu **bất kỳ** đường đi ngắn nhất nào, hai đáp án có thể đi qua các đỉnh khác nhau nhưng có cùng tổng chi phí tối ưu. So sánh hai mảng đỉnh bằng phép `==` sẽ báo khác dù cả hai đúng.

Với bài toán có nhiều nghiệm, nên kiểm tra:

1. Nghiệm có **đúng miền giá trị và cấu trúc** không?
2. Các **ràng buộc khả thi** có được thỏa không?
3. Chi phí có bằng **OPT của oracle** không, nếu yêu cầu tối ưu?
4. Nếu có quy tắc ưu tiên giữa các nghiệm cùng tốt, nó có được tuân thủ không?

Với Two Sum mục 4, vì hợp đồng quy định cặp nhỏ nhất theo thứ tự từ điển, có thể so trực tiếp hai tuple. Nhưng khi đổi hợp đồng thành “bất kỳ cặp nào”, phép so trực tiếp không còn là tiêu chí thích hợp.

## 10. Differential testing: dùng baseline kiểm tra thuật toán nhanh

### 10.1. Kiểm thử đối chiếu là gì?

**Differential testing** chạy nhiều hiện thực của **cùng đặc tả** trên cùng đầu vào và tìm sự khác biệt trong kết quả hoặc hành vi. Giả định là một hiện thực đơn giản đã được kiểm tra kỹ và được dùng làm **mốc**; khác biệt là dấu hiệu cần phân tích.

Với Two Sum đã đặc tả kết quả duy nhất theo thứ tự từ điển:

~~~python
from itertools import product

for n in range(6):  # Độ dài từ 0 đến 5.
    for values in product(range(-2, 3), repeat=n):
        data = list(values)
        for target in range(-4, 5):
            expected = two_sum_brute(data, target)
            actual = two_sum_hash(data, target)
            assert actual == expected, (data, target, expected, actual)
~~~

Đoạn trên kiểm tra **toàn bộ** danh sách có độ dài 0–5 trên miền giá trị \(-2,-1,0,1,2\), cùng các target trong \([-4,4]\). Số danh sách là:

\[
\sum_{n=0}^{5}5^n = 3906,
\]

và số trường hợp có tính target là \(3906\times 9=35\,154\). Đây là **kiểm thử toàn bộ một miền hữu hạn nhỏ**, không phải chứng minh bằng thực nghiệm cho mọi danh sách số nguyên có độ dài bất kỳ.

### 10.2. Kiểm tra thêm điều kiện độc lập

Nếu chỉ đối chiếu hai hàm có cùng lỗi, kiểm thử vẫn có thể PASS. Nên bổ sung một **bộ kiểm tra nhân chứng** không dựa vào cách cài đặt của hai thuật toán:

~~~python
def valid_two_sum_answer(
    a: list[int], target: int, answer: tuple[int, int] | None
) -> bool:
    if answer is None:
        return True  # Chỉ kiểm tra cú pháp; chưa chứng minh không có cặp.

    if not isinstance(answer, tuple) or len(answer) != 2:
        return False
    i, j = answer
    return (
        isinstance(i, int)
        and not isinstance(i, bool)
        and isinstance(j, int)
        and not isinstance(j, bool)
        and 0 <= i < j < len(a)
        and a[i] + a[j] == target
    )


sample = [1, 4, 2, 5]
answer = two_sum_hash(sample, 6)
assert valid_two_sum_answer(sample, 6, answer)
assert answer == two_sum_brute(sample, 6)
~~~

Hàm `valid_two_sum_answer` **cố ý không** kết luận `None` là đúng: khi không có nhân chứng, chỉ việc vét cạn hoặc một chứng minh không tồn tại nghiệm mới đủ xác nhận. Nó cũng không kiểm tra quy tắc **cặp nhỏ nhất**; điều ấy đang được so với reference. Đừng đưa một chức năng vượt khả năng vào tên hoặc mô tả của oracle.

### 10.3. Khi kết quả khác nhau thì làm gì?

Một sự khác nhau có thể do:

1. **Hai thuật toán có lỗi** ở một trong các nhánh.
2. **Đặc tả chưa rõ**: một hàm trả nghiệm đầu tiên, một hàm trả nghiệm ít phần tử nhất.
3. **Đầu vào không hợp lệ** hoặc chưa được chuẩn hóa kiểu/giá trị.
4. **Khác cách xử lý ngoại lệ**, `None`, overflow, Unicode hoặc số dấu phẩy động.
5. **Cùng ngữ nghĩa nhưng khác biểu diễn**: thứ tự phần tử, chuỗi JSON hoặc tên đỉnh có thể khác.

Hãy lưu **đầu vào nhỏ nhất gây khác biệt** cùng phiên bản code, rồi kiểm tra bằng lập luận độc lập. Không nên “sửa để hai hàm in cùng chuỗi” trước khi xác định biểu thức nào thực sự đúng.

## 11. Kiểm thử thuộc tính và kiểm thử biến hình khi oracle đắt

### 11.1. Tính chất của đầu ra có thể kiểm tra rẻ hơn tìm đầu ra

Với một nhân chứng Subset Sum `indices`, có thể kiểm tra:

~~~python
def valid_subset_witness(
    nums: list[int], target: int, indices: list[int]
) -> bool:
    if any(type(i) is not int for i in indices):
        return False
    if len(set(indices)) != len(indices):
        return False
    if not all(0 <= i < len(nums) for i in indices):
        return False
    return sum(nums[i] for i in indices) == target


nums = [6, -5, 3]
result = subset_sum_bruteforce(nums, 1)
assert result is not None
assert valid_subset_witness(nums, 1, result)
~~~

Kiểm tra **nghiệm đã cho** thường rẻ hơn **tìm một nghiệm**. Tuy nhiên:

- Nếu hàm trả `None`, kiểm tra nhân chứng không chứng minh được “không có nghiệm”.
- Với bài toán tối ưu, kiểm tra “nghiệm hợp lệ” chưa chứng minh “nghiệm tối ưu”.
- Có những bài toán khó cả việc xác minh hoặc tính mục tiêu; không nên mặc định mọi bài toán đều có một oracle rẻ.

Vì vậy cần phân tầng: **kiểm tra định dạng → kiểm tra ràng buộc → kiểm tra chất lượng → kiểm tra tính tối ưu** nếu có cơ sở.

### 11.2. Metamorphic testing: biến đổi đầu vào mà vẫn biết quan hệ kết quả

Khi không có oracle để biết đáp án cụ thể, ta có thể biết một số **quan hệ giữa các lần chạy**. Đây là kiểm thử **biến hình (metamorphic testing)**.

Với Two Sum trên các số nguyên và quy tắc trả cặp chỉ số nhỏ nhất:

- Nếu cộng cùng hằng số c vào **mọi phần tử** và cộng **2c** vào target, các cặp chỉ số hợp lệ không thay đổi.
- Nếu đổi dấu mọi phần tử và target, các cặp chỉ số hợp lệ không thay đổi.
- Nếu chỉ hoán vị phần tử, tính **tồn tại nghiệm** được giữ, nhưng **cặp chỉ số trả về có thể đổi** do vị trí thay đổi.

~~~python
a = [-3, 1, 7, 5, 9]
target = 6
original = two_sum_brute(a, target)

for c in (-5, 0, 10):
    translated = [x + c for x in a]
    assert two_sum_brute(translated, target + 2 * c) == original
    assert two_sum_hash(translated, target + 2 * c) == original

negated = [-x for x in a]
assert two_sum_brute(negated, -target) == original
~~~

Những quan hệ này có **cơ sở toán học**: \((a_i+c)+(a_j+c)=a_i+a_j+2c\), nên cặp thỏa target cũ khi và chỉ khi nó thỏa target mới đã dịch. Do đó toàn bộ tập cặp hợp lệ giữ nguyên, bao gồm cặp nhỏ nhất.

Không nên tự nghĩ ra một quan hệ biến hình chỉ vì trông hợp lý. Chẳng hạn **thêm một phần tử mới** có thể tạo cặp hợp lệ với chỉ số i sớm hơn cặp cũ; khi có quy tắc thứ tự từ điển, kết quả có thể đổi.

### 11.3. Dữ liệu kiểm thử ngẫu nhiên và giới hạn của nó

Sau khi đã vét cạn được miền nhỏ, có thể sinh nhiều đầu vào có seed cố định để mở rộng phạm vi, ví dụ:

~~~python
import random

rng = random.Random(2026)
for _ in range(1000):
    n = rng.randrange(0, 25)
    data = [rng.randint(-100, 100) for _ in range(n)]
    target = rng.randint(-200, 200)

    assert two_sum_hash(data, target) == two_sum_brute(data, target)
~~~

**Seed giúp tái lập**, không biến 1.000 lần thử thành chứng minh cho mọi n và mọi giá trị. Cũng cần chủ động thử:

- n = 0, 1, 2.
- Dữ liệu có nhiều phần tử trùng nhau.
- Không có lời giải, có đúng một lời giải, có nhiều lời giải.
- Số âm, 0, số dương, giá trị rất lớn trong miền cho phép.
- Đầu vào đã sắp xếp, đảo thứ tự, toàn một giá trị, hoặc đối kháng với giả định tối ưu.

Nếu phát hiện lỗi, hãy **rút gọn phản ví dụ**: bỏ phần tử không cần thiết, giảm độ lớn số, giảm n hoặc giữ lại điều kiện kích hoạt lỗi. Một phản ví dụ ngắn như `[3,3]` thường giải thích bug dùng trùng chỉ số tốt hơn một danh sách 10.000 phần tử.

### 11.4. Vì sao tính độc lập của oracle quan trọng?

Hai thuật toán có thể dùng **cùng bộ lọc ứng viên sai**. Nếu cả hai bỏ qua tập rỗng hoặc đều hiểu nhầm “phải chọn ít nhất hai chỉ số”, kết quả có thể khớp hoàn toàn nhưng trái đặc tả.

Để giảm nguy cơ “cùng sai”, nên phối hợp:

1. Chứng minh bằng các bất biến/phân tích tổ hợp.
2. Ca kiểm thử tính tay có đáp án biết trước.
3. Bộ kiểm tra nhân chứng viết từ định nghĩa bài toán.
4. Baseline có cấu trúc triển khai khác thuật toán tối ưu.
5. Kiểm thử biến hình có quan hệ toán học độc lập.
6. Kiểm thử tích hợp tại ranh giới kiểu dữ liệu, I/O và trạng thái.

Không có một hình thức kiểm thử đơn lẻ nào thay thế hoàn toàn phần còn lại.

## 12. Benchmark công bằng: so nhanh/chậm như thế nào?

### 12.1. Phân biệt correctness test và performance test

**Correctness test** hỏi thuật toán có trả kết quả đúng trong điều kiện đã định hay không. **Performance test** hỏi mất bao lâu, bao nhiêu bộ nhớ, I/O, hoặc CPU trên một máy và dữ liệu cụ thể. Chạy nhanh không làm một thuật toán sai trở thành đúng.

Để benchmark hợp lệ:

- Cùng **ngữ nghĩa bài toán** và đầu vào, chỉ so những giải pháp đã có căn cứ đúng.
- Tách **thời gian tạo dữ liệu**, **thời gian giải** và **thời gian in kết quả** nếu mục tiêu là đo thuật toán.
- Dùng nhiều n và nhiều dạng dữ liệu; với vét cạn có dừng sớm, cần có cả trường hợp **dễ**, **xấu** và **đại diện**.
- Lặp lại nhiều lần, xem **trung vị**, phân bố và sai lệch; không chỉ chọn một số đẹp nhất.
- Ghi phiên bản môi trường, cấu hình, kích thước dữ liệu, seed và cách chạy.
- Đo **bộ nhớ đỉnh** khi có cấu trúc băm, bảng DP hoặc lưu nhiều ứng viên; không chỉ so thời gian.

Một ví dụ dùng `time.perf_counter` và `statistics.median` trong Python:

~~~python
from statistics import median
from time import perf_counter


def median_seconds(operation, repeats: int = 7) -> float:
    if repeats < 1:
        raise ValueError("repeats phải dương")
    times: list[float] = []

    # Warm-up ở cùng ngữ cảnh kiểm thử.
    operation()
    for _ in range(repeats):
        start = perf_counter()
        operation()
        times.append(perf_counter() - start)
    return median(times)


for n in (20, 100, 500, 2000):
    values = list(range(n))
    target = -1  # Không có cặp: vét cạn phải kiểm tra hết.

    assert two_sum_brute(values, target) is None
    assert two_sum_hash(values, target) is None

    brute_time = median_seconds(
        lambda: two_sum_brute(values, target)
    )
    hash_time = median_seconds(
        lambda: two_sum_hash(values, target)
    )
    print(n, brute_time, hash_time)
~~~

Đây là **đo thử minh họa**, không có số kết quả giả định trước. Đo bằng Python còn chịu ảnh hưởng của trình thông dịch, GC, cache, lập lịch và thời gian hệ thống; cần nhiều đợt chạy và môi trường ổn định hơn nếu dùng làm căn cứ hiệu năng sản phẩm.

### 12.2. Không ép baseline giải dữ liệu quá lớn

Nếu một thuật toán vét cạn có \(2^{50}\) ứng viên, chạy nó chỉ để “lấy số benchmark đầy đủ” có thể vượt giới hạn CPU, bộ nhớ hoặc thời gian. Có thể:

1. Giới hạn baseline ở các kích thước mà nó hoàn tất và báo **phạm vi áp dụng**.
2. Kiểm tra correctness bằng baseline trong **miền nhỏ**, rồi đánh giá thuật toán mới trên miền lớn bằng các **bất biến/thuộc tính** bổ sung.
3. Đo tốc độ tăng và so với phân tích độ phức tạp, nhưng **không bịa kết quả** cho đầu vào chưa chạy.
4. Ghi **timeout/resource limit** như một trạng thái riêng, không đổi thành “đáp án không tồn tại”.

Đặt ngân sách cho test và benchmark là trách nhiệm vận hành. Một oracle chậm không nên trở thành nguyên nhân khiến pipeline kiểm thử liên tục chạy vô hạn.

### 12.3. Đơn vị so sánh và giao dịch I/O

Trong bài toán thuần CPU, có thể so phép so sánh, phép cộng hoặc số bước. Trong cơ sở dữ liệu, chi phí thường bị chi phối bởi **số truy vấn, I/O và khóa**. Trong mạng, **độ trễ mỗi yêu cầu** có thể quan trọng hơn số thao tác xử lý cục bộ.

Không nên so “100 ms” với “10 ms” nếu một thuật toán đã đưa dữ liệu vào cache còn thuật toán kia phải tải dữ liệu từ đĩa, hoặc một phiên bản tính thêm xác thực/kiểm tra còn phiên bản kia bỏ qua. Phải thống nhất **khối lượng công việc và những bước được tính**.

### 12.4. Các chỉ số nên ghi trong báo cáo

| Nhóm | Chỉ số hữu ích | Điều cần công bố |
| --- | --- | --- |
| Đúng | Số ca đúng/sai, phản ví dụ, loại lỗi | Phạm vi dữ liệu và oracle |
| Thời gian | Median, phân vị, trường hợp xấu | Thiết bị, phiên bản, đầu vào |
| Bộ nhớ | Bộ nhớ phụ, bộ nhớ đỉnh | Đo bằng gì; có tính đầu vào không |
| Chất lượng nghiệm | Chi phí, khoảng cách tới OPT | Hàm mục tiêu và miền áp dụng |
| Mở rộng | Thời gian theo n và theo dạng dữ liệu | Mô hình n, phân phối ca thử |
| Ổn định | Sai lệch giữa lần chạy | Số lần lặp, seed, cache, tải hệ thống |

Không nên dùng một thước đo như “x lần nhanh hơn” mà không nói **đo trên bộ dữ liệu nào**. Với thuật toán có dừng sớm, một mốc đối chiếu tốt cần có ca thử **không tìm thấy nghiệm**, ca thử **nghiệm xuất hiện đầu tiên**, và ca thử **nhiều nghiệm**.

## 13. Liên hệ với hệ thống thực tế

### 13.1. Cơ sở dữ liệu: quét tuyến tính so với dùng chỉ mục

Giả sử cần tìm bản ghi người dùng theo mã định danh duy nhất. Một baseline đơn giản là **đọc từng bản ghi** và so mã; một triển khai tối ưu hơn có thể dựa trên **chỉ mục B-tree hoặc hash** do hệ quản trị cung cấp.

Nếu hai cách truy vấn có cùng điều kiện lọc, cùng snapshot dữ liệu, cùng ngữ nghĩa so sánh và cùng xử lý `NULL`, chúng cần trả **cùng tập bản ghi**. Nhưng hiệu năng có thể rất khác vì chỉ mục giảm số trang phải đọc, còn quét tuần tự có thể phù hợp khi phần lớn bản ghi đều được dùng.

Khi kiểm thử đối chiếu, cần kiểm soát:

- Tập dữ liệu/snapshot giống nhau; nếu có giao dịch đồng thời, hai lần truy vấn có thể nhìn thấy dữ liệu khác nhau.
- Điều kiện `WHERE`, `NULL`, collation và kiểu dữ liệu giống nhau.
- Không áp dụng `ORDER BY` mà lại đòi thứ tự hàng cố định: SQL thường **không cam kết thứ tự kết quả** nếu không yêu cầu sắp xếp.
- Phân biệt **tính đúng của kết quả SQL** với **chất lượng kế hoạch thực thi**.

Đây là ví dụ baseline **không cần vét cạn mọi cấu hình có thể**: quét tuyến tính có thể là lời giải đơn giản và chính xác mà chi phí chỉ tuyến tính theo số bản ghi.

### 13.2. Lập lịch và phân bổ tài nguyên

Khi số tác vụ ít, ta có thể vét cạn các **hoán vị thứ tự thực hiện**, đánh giá thời gian chờ trung bình hoặc thời gian hoàn tất và tìm thứ tự tốt nhất. Với hàng trăm tác vụ, n! thường không khả thi; cần quy tắc ưu tiên, lập lịch heuristic, tối ưu tổ hợp có cắt tỉa hoặc mô hình khác.

Baseline vét cạn cỡ nhỏ vẫn có ích để kiểm tra:

- Một heuristic có tôn trọng **thứ tự phụ thuộc công việc** hay không.
- Thuật toán có sử dụng **số tài nguyên hợp lệ** hay không.
- Một cải tiến có thật sự giảm chi phí so với nghiệm tối ưu đã biết hay chỉ tăng tốc bằng cách **bỏ qua ràng buộc**.

Tính hợp lệ của lịch trình không đồng nhất với tính tối ưu. Lập lịch hệ điều hành còn cần xét quyền ưu tiên, tiến trình tương tác, công bằng và điều kiện thời gian thực — không thể suy mọi mục tiêu từ một hàm chi phí đơn lẻ.

### 13.3. Mạng: cách làm đơn giản và cách làm tối ưu

Ví dụ cần gửi dữ liệu đến nhiều điểm nhận. Baseline có thể gửi lần lượt từng điểm và chờ xác nhận; phiên bản mới có thể gửi **song song** hoặc **gộp yêu cầu**. Cùng nhận được dữ liệu chưa đủ để nói hai cách có cùng hành vi: phải xét **thứ tự**, **timeout**, **trùng lặp**, **idempotency** và **mức bảo đảm giao nhận**.

Ở bài toán mạng, một thuật toán **nhanh hơn** về thông lượng có thể tạo nhiều yêu cầu đồng thời, làm tăng tải hoặc làm lộ lỗi cạnh tranh. Các baseline đo latency thường cần mô phỏng lỗi mất gói, độ trễ, retry và khả năng quá tải, không chỉ đo vòng lặp thuần trong bộ nhớ.

### 13.4. Xử lý dữ liệu: chuẩn giản đơn để phát hiện lỗi

Một pipeline dữ liệu có thể bắt đầu từ cách dễ hiểu: đọc các bản ghi, chuẩn hóa theo quy tắc đã công bố, lọc và tính tổng bằng một vòng lặp. Phiên bản tối ưu có thể dùng **vectorization**, xử lý song song hoặc cơ chế phân tán.

Cần đối chiếu **kiểu dữ liệu, quy tắc thiếu giá trị, thứ tự phép toán, làm tròn và khả năng trùng bản ghi**. Hai tổng tính bằng dấu phẩy động theo thứ tự khác nhau có thể không giống hệt từng bit do **tính không kết hợp tuyệt đối của phép cộng dấu phẩy động**; khi ấy phải xác định có chấp nhận dung sai hay yêu cầu số học chính xác.

**Bài học chung:** khi đi từ thuật toán nhỏ trong RAM tới ứng dụng có CPU, đĩa, mạng và cơ sở dữ liệu, mốc đối chiếu vẫn cần, nhưng đặc tả phải bao gồm cả những hành vi ngoài giá trị trả về của một hàm.

## 14. Quy trình thực hành: xây baseline và tối ưu mà không đánh mất tính đúng

### Bước 1 — Khóa đặc tả

Viết đầu vào, đầu ra, các trường hợp không có nghiệm, tiêu chí so sánh và giới hạn tài nguyên. Cần ghi rõ:

- Miền giá trị có **số âm**, số 0, giá trị trùng, dữ liệu thiếu hay không.
- Nghiệm phải **duy nhất**, **bất kỳ nghiệm hợp lệ**, hay **tối ưu**; có **tie-break** không.
- Số lượng dữ liệu có thể lớn tới đâu; n đo bằng **số phần tử**, **độ dài bit**, **số đỉnh/cạnh** hay một đại lượng khác.
- Sai sót được phép chấp nhận hay không; nếu cho phép xấp xỉ, chất lượng được đo bằng gì.

Không thể chứng minh một thuật toán đã đúng nếu đề bài vẫn thay đổi âm thầm giữa các phiên bản.

### Bước 2 — Xác định ứng viên và kiểm tra một ứng viên

Trước khi duyệt, hãy viết một hàm hoặc một mô tả **kiểm tra tính khả thi**. Với lịch trình, phải kiểm tra việc không trùng tài nguyên; với tập con, kiểm tra tổng; với tour, kiểm tra đi đủ đỉnh và đóng chu trình; với cặp chỉ số, kiểm tra `i < j` và tổng.

Nếu không kiểm tra được ứng viên theo cách rõ ràng, đó thường là dấu hiệu **đặc tả chưa đủ cụ thể**.

### Bước 3 — Xây baseline đơn giản nhất có thể chứng minh

Chọn một cách sinh ứng viên **đầy đủ**: hai vòng lặp cho cặp, bitmask cho tập con, permutations cho thứ tự, DFS cho đường đi hoặc cây trạng thái. Chưa cần cắt tỉa tinh vi. Tách rõ:

~~~text
generate_candidates()
is_feasible(candidate)
evaluate(candidate)
select_best(candidate, best)
~~~

Đây là sơ đồ trách nhiệm chứ không nhất thiết là tên bốn hàm trong mọi chương trình. Với tìm kiếm một nhân chứng, có thể trả về sớm; với tối ưu, phải giữ quy tắc so sánh nhất quán.

### Bước 4 — Chứng minh tính đúng

Kiểm tra:

1. **Không bỏ sót:** mọi lời giải tiềm năng có xuất hiện hay được đại diện hợp lệ?
2. **Không chọn sai:** có thể trả ứng viên trái ràng buộc không?
3. **Không bỏ qua nghiệm tốt hơn:** quy tắc cập nhật đã xét hết cơ hội cải thiện chưa?
4. **Kết thúc:** không gian ứng viên có hữu hạn và vòng lặp có thực sự đi tới kết thúc không?
5. **Trường hợp biên:** đầu vào rỗng, kích thước 1, không có nghiệm, nhiều nghiệm, giá trị lặp?

Nếu bỏ ứng viên đối xứng, phải chứng minh mỗi lớp tương đương còn ít nhất một đại diện và tiêu chí mục tiêu giữ nguyên dưới phép biến đổi.

### Bước 5 — Xây các ca thử nhỏ đáng tin

Tạo các ví dụ có thể tính tay; xét hết miền hữu hạn nhỏ khi chi phí cho phép. Với bài toán tối ưu, cần những ví dụ mà **greedy rõ ràng chọn sai** để xác nhận baseline không vô tình kiểm tra một trường hợp quá dễ.

Lưu đầu vào và kỳ vọng dưới dạng test có thể tái lập. Tránh tạo đáp án kỳ vọng bằng **chính** thuật toán đang kiểm tra.

### Bước 6 — Tối ưu có căn cứ

Tìm nút thắt trong phân tích hoặc phép đo:

- Lặp lại so sánh nhiều cặp? → Cân nhắc bảng băm hoặc sắp xếp.
- Lặp lại cùng trạng thái con? → Ghi nhớ/quy hoạch động.
- Kiểm tra nhiều nhánh không thể cải thiện? → Cắt tỉa/nhánh-cận với chứng minh.
- Tạo nhiều đối tượng trung gian? → Dùng generator hoặc tái sử dụng bộ đệm.
- Truy cập đĩa/mạng nhiều lần? → Cân nhắc gom yêu cầu và chỉ mục, với kiểm tra ngữ nghĩa.

Ở bước này, mỗi thay đổi phải có một **lý do về tính đúng** và một **giả thuyết về chi phí**.

### Bước 7 — Đối chiếu và đo lường

Chạy cả hai trên miền nhỏ giống nhau, đối chiếu ngữ nghĩa đầu ra và kiểm tra nhân chứng; sau khi PASS mới đo hiệu năng trên những tập dữ liệu đại diện. Đo cả bộ nhớ phụ, hành vi lỗi, độ ổn định và trường hợp không có đáp án.

Khi baseline không đủ nhanh cho dữ liệu lớn, giữ baseline như **oracle cỡ nhỏ**, kết hợp các tính chất độc lập cho dữ liệu lớn thay vì cố chạy vét cạn vô giới hạn.

### Bước 8 — Ghi lại giới hạn và điều kiện áp dụng

Một bản mô tả thuật toán tốt nên nói rõ: yêu cầu đầu vào, quy tắc khi không có nghiệm, tính đúng đã chứng minh ở đâu, cận độ phức tạp, bộ nhớ phụ, những phép đo đã làm, và trường hợp bản tối ưu vẫn có thể không phù hợp. Đây là cách đưa kiến thức thiết kế thuật toán vào kỹ nghệ phần mềm có trách nhiệm.

## 15. Những lỗi phổ biến khi dùng vét cạn làm mốc

| Lỗi | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Cho rằng “vét cạn luôn đúng” | Có thể sinh thiếu ứng viên hoặc kiểm tra sai | Chứng minh **đầy đủ + hợp lệ + quy tắc chọn** |
| Quên `i < j` trong Two Sum | Dùng một phần tử hai lần, hoặc tạo cặp không hợp lệ | Duyệt j từ i + 1 |
| Đánh đồng hai giá trị trùng với cùng một chỉ số | Bỏ sót cặp `[3, 3]` cho target 6 | Phân biệt **chỉ số** và **giá trị** |
| Dùng `if answer:` để kiểm tra nghiệm tập con | Nghiệm rỗng `[]` bị coi như không tồn tại | Dùng `is not None` |
| Trả nghiệm khả thi đầu tiên cho bài toán tối ưu | Nghiệm đầu chưa chắc có chi phí nhỏ nhất | Giữ best và xét mọi cơ hội cải thiện |
| Đánh giá nhầm hàm mục tiêu | Tìm tối ưu của **bài toán sai** | Viết bộ kiểm tra chi phí độc lập |
| Cắt nhánh khi `sum > target` dù có số âm | Bỏ mất nghiệm cần số âm bù vào | Ghi tiền điều kiện, chứng minh cắt tỉa |
| Cắt nhánh bằng “ước lượng” không phải cận đúng | Có thể loại mất nghiệm tối ưu | Dùng lower/upper bound được chứng minh |
| So nguyên mảng đáp án khi cho phép nhiều nghiệm | Báo sai giữa hai nghiệm đều đúng | So tính khả thi và mục tiêu theo đặc tả |
| Dùng cùng helper lỗi trong baseline và bản mới | Cả hai cùng sai nhưng vẫn khớp | Ca kiểm thử tính tay và kiểm tra độc lập |
| Đo một lần trên n nhỏ rồi kết luận Big-O | Nhiễu và hằng số có thể che tốc độ tăng | Phân tích lý thuyết, thử nhiều n và dạng dữ liệu |
| Chạy vét cạn không giới hạn trong pipeline | Có thể làm hết thời gian/CPU/RAM | Giới hạn kích thước, deadline và báo timeout |
| So trên dữ liệu đã thay đổi bởi một trong hai hàm | Kết quả không còn độc lập | Dùng dữ liệu bất biến hoặc bản sao được kiểm soát |
| Đổi đầu vào float và kỳ vọng so bằng tuyệt đối | Làm tròn, NaN có thể phá giả định | Định nghĩa miền số và tiêu chí so sánh |
| Dùng kết quả cache/DB tại hai thời điểm làm oracle | Trạng thái khác nhau gây sai khác không phải do thuật toán | Cố định snapshot và điều kiện đo |

## 16. Bài tập thực hành có gợi ý

### Bài 1. Kiểm tra Two Sum theo tất cả trường hợp biên

**Đề:** Xét hàm vét cạn và hàm bảng băm mục 4. Viết kiểm thử cho danh sách rỗng; một phần tử; hai giá trị trùng; không có nghiệm; nhiều nghiệm; số âm và 0.

**Gợi ý:**

~~~python
cases = [
    ([], 0, None),
    ([5], 10, None),
    ([5, 5], 10, (0, 1)),
    ([1, 2], 10, None),
    ([1, 4, 2, 5], 6, (0, 3)),
    ([-3, 1, -2, 4], 1, (0, 3)),
    ([0, 0, 0], 0, (0, 1)),
]

for a, target, expected in cases:
    assert two_sum_brute(a, target) == expected
    assert two_sum_hash(a, target) == expected
~~~

**Câu hỏi:** nếu bỏ yêu cầu cặp nhỏ nhất theo thứ tự từ điển, cần đổi cách kiểm thử như thế nào? **Đáp án định hướng:** cần kiểm tra nghiệm có đúng và tồn tại nghiệm, không bắt buộc cùng tuple khi có nhiều cặp.

### Bài 2. Thêm cắt tỉa cho Subset Sum

**Đề:** Hãy sửa hàm vét cạn của Subset Sum để chỉ nhận số nguyên không âm và áp dụng backtracking cắt nhánh khi tổng đã vượt target.

**Gợi ý:** dùng `subset_sum_nonnegative` ở mục 8 làm tham khảo. Kiểm tra trường hợp `target == 0`, dữ liệu rỗng và số 0. Hãy tự đưa ra phản ví dụ khi bỏ tiền điều kiện không âm (ví dụ `[6,-5]`, target 1). Cần giải thích vì sao cắt nhánh là đúng **nhờ giả định miền dữ liệu**.

### Bài 3. Tối ưu tìm cặp sau khi sắp xếp

**Đề:** Thiết kế lời giải Two Sum bằng **sắp xếp các cặp (giá trị, chỉ số)** và dùng hai con trỏ. Nêu cận độ phức tạp.

**Gợi ý:** sắp xếp mất \(O(n\log n)\), quét hai con trỏ mất \(O(n)\). Đừng quên **chỉ số gốc** và quy tắc **tie-break**. Một cách hai con trỏ đơn giản có thể trả cặp hợp lệ nhưng chưa phải cặp từ điển nhỏ nhất; nếu bài toán yêu cầu kết quả ấy, phải thiết kế thêm logic lựa chọn.

### Bài 4. Đếm số tour thay vì thử bằng tay

**Đề:** Với TSP cố định điểm xuất phát 0, có bao nhiêu thứ tự thành phố nếu n = 5, 8 và 11?

**Đáp án:** số hoán vị cần xét lần lượt là \((5-1)! = 24\), \((8-1)! = 5.040\), \((11-1)! = 3.628.800\). Mỗi tour còn có chi phí cộng cạnh. Hãy giải thích vì sao n tăng tuyến tính nhưng số tour tăng cực nhanh.

### Bài 5. Xác minh một thuật toán trả nghiệm khác oracle

**Đề:** Một bài toán chỉ yêu cầu tìm **bất kỳ** tập con có tổng bằng target. Baseline trả `[0,2]`, thuật toán mới trả `[1,3]`; cả hai đều có tổng đúng. Có phải thuật toán mới sai không?

**Gợi ý:** không kết luận từ việc hai danh sách khác nhau. Kiểm tra cả hai có chỉ số hợp lệ/khác nhau và tổng bằng target, xem đặc tả có yêu cầu tối ưu hoặc thứ tự ưu tiên nào không. Nếu chỉ cần nhân chứng, cả hai có thể đều đúng.

### Bài 6. Thiết kế cận cho một nhánh tối ưu

**Đề:** Trong TSP với mọi cạnh có chi phí không âm, đang xét một nhánh có chi phí đã đi bằng 120; nghiệm hoàn chỉnh tốt nhất đã biết có chi phí 100. Có thể cắt nhánh không?

**Gợi ý:** có, nếu chỉ cần tối ưu chi phí và các cạnh còn lại không thể làm tổng giảm. Chi phí hoàn tất của nhánh ít nhất 120 nên không thể cải thiện best = 100. Nếu có cạnh âm, lập luận này không còn tự đúng.

### Bài 7. Thiết kế benchmark có thể tái lập

**Đề:** Đề xuất bảng benchmark cho Two Sum theo n = 50, 200, 1000, 5000 với ba dạng dữ liệu:

1. Có nghiệm ngay cặp `(0,1)`.
2. Không có nghiệm.
3. Có nhiều nghiệm phân bố trong danh sách.

**Gợi ý:** ghi seed, phiên bản Python, cấu hình máy, số lần đo, thời gian trung vị, bộ nhớ và đúng/sai. Tránh dùng cùng một kết quả từ một lần chạy duy nhất để tuyên bố “nhanh hơn mọi trường hợp”.

### Bài 8. Nhận diện baseline không phải oracle chính xác

**Đề:** Một heuristic chọn tác vụ ngắn nhất trước trả lịch trình có tổng thời gian chờ nhỏ trong dữ liệu thử. Có nên dùng heuristic ấy làm **oracle tối ưu** cho mọi bộ dữ liệu không?

**Gợi ý:** không. Một quy tắc greedy có thể tối ưu dưới các giả định cụ thể, nhưng với ràng buộc ưu tiên, hạn chót, nhiều máy và phụ thuộc tác vụ, phải phân tích lại. Nếu chưa có chứng minh, chỉ nên dùng nó làm **baseline chất lượng/hiệu năng**, không làm thước đo “đúng tối ưu” cho mọi đầu vào.

## 17. Tự đánh giá: câu hỏi và đáp án

**1. Vét cạn và baseline có phải một khái niệm?**  
Không. Vét cạn là phương pháp duyệt ứng viên; baseline là mốc so sánh. Baseline có thể là vét cạn, thuật toán chính xác đơn giản khác hoặc heuristic tùy mục tiêu so sánh.

**2. Điều kiện nào làm thuật toán vét cạn cho nghiệm tối ưu?**  
Không bỏ sót mọi ứng viên có thể tối ưu, kiểm tra khả thi đúng, tính hàm mục tiêu đúng và chọn ứng viên tốt nhất theo quy tắc đã định.

**3. Với n phần tử, có bao nhiêu tập con chỉ số?**  
\(2^n\). Các phần tử có cùng **giá trị** vẫn được xem là các **vị trí** khác nhau nếu bài toán chọn theo chỉ số.

**4. Vì sao `if result:` là sai khi kiểm tra Subset Sum có lời giải?**  
Vì tập rỗng `[]` có thể là nghiệm hợp lệ với target 0 nhưng là falsy; phải phân biệt với `None`.

**5. Vì sao thuật toán bảng băm Two Sum có thể trả cặp khác lời giải hai vòng lặp?**  
Vì thứ tự tìm kiếm khác nhau; nếu quy tắc ưu tiên yêu cầu cặp từ điển nhỏ nhất thì cần bảo toàn đúng quy tắc ấy.

**6. Khi nào được cắt nhánh nếu tổng hiện tại vượt target?**  
Khi có chứng minh rằng những lựa chọn còn lại **không thể giảm tổng đủ để về target**, chẳng hạn tất cả giá trị chưa xét không âm trong mô hình chỉ cộng thêm.

**7. Một nghiệm hợp lệ có chứng minh là tối ưu không?**  
Không. Tính tối ưu cần so với mọi khả năng hợp lệ hoặc dùng một cận/chứng minh tương đương.

**8. Differential testing có thay được chứng minh tính đúng không?**  
Không. Nó kiểm tra trên tập đầu vào đã thử; hai triển khai vẫn có thể cùng sai hoặc bỏ sót các trường hợp chưa kiểm tra.

**9. Khi baseline timeout, có kết luận “không có nghiệm” được không?**  
Không. Timeout là **hết ngân sách tính toán**, khác với kết quả toán học “không tồn tại nghiệm”.

**10. Tại sao phải thống nhất đặc tả trước khi so thời gian?**  
Vì nếu một thuật toán bỏ qua kiểm tra hợp lệ hoặc giải bài toán khác, việc nó nhanh hơn không chứng minh bất kỳ cải tiến hữu ích nào.

## 18. Kết luận: giải pháp đơn giản là công cụ tư duy và kiểm chứng

**Vét cạn** cung cấp phương pháp có hệ thống để tìm lời giải bằng cách duyệt tất cả ứng viên và kiểm tra theo đặc tả. Nó đặc biệt hữu ích với **đầu vào nhỏ**, khi cần hiểu bản chất bài toán, tìm phản ví dụ, kiểm tra tính tối ưu hoặc xây một reference implementation đơn giản.

**Baseline** giúp chuyển việc tối ưu thuật toán thành một quy trình có thể kiểm chứng: bắt đầu bằng lời giải đáng tin, xác định chi phí, đưa ra cải tiến, đối chiếu đầu ra và đo lại hiệu năng. Nhưng baseline **không tự động chính xác**: nó vẫn cần lập luận về tính đầy đủ, tính khả thi, hàm mục tiêu và các trường hợp biên. Mốc đối chiếu cũng không phải chân lý nếu hai phiên bản cùng dùng một giả định sai.

Khi kích thước đầu vào tăng, hãy dùng bảng băm, chia để trị, backtracking có cắt tỉa đúng, quy hoạch động, nhánh-cận hoặc heuristic/xấp xỉ theo đúng yêu cầu. **Không đánh đổi tính đúng một cách âm thầm để lấy tốc độ.** Với thuật toán mới, hãy duy trì kiểm thử đối chiếu trên miền nhỏ, kiểm tra thuộc tính trên miền lớn và phân biệt rõ **chứng minh độ phức tạp** với **số đo trên máy thật**.

Những nguyên tắc ấy kết nối thiết kế thuật toán với toàn bộ nền tảng khoa học máy tính: logic giúp phát biểu điều kiện đúng; biểu diễn thông tin quyết định dữ liệu đầu vào; cấu trúc dữ liệu làm thay đổi chi phí truy cập; độ phức tạp dự đoán tốc độ tăng; còn hệ điều hành, mạng và cơ sở dữ liệu quyết định chi phí cũng như rủi ro khi chương trình hoạt động trong môi trường thực tế.
