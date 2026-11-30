# Biểu diễn cùng một thuật toán bằng nhiều ngôn ngữ hoặc mô hình

Một thuật toán không phải là một đoạn mã nguồn được viết bằng ngôn ngữ cụ thể. Nó là **phương pháp giải một lớp bài toán**, gồm các bước có quy tắc, điều kiện áp dụng và kết quả phải tạo ra. Cùng một phương pháp có thể được diễn đạt bằng lời, giả mã, lưu đồ, phương trình truy hồi, hệ chuyển trạng thái hoặc chương trình Python, JavaScript và C++. Cách biểu diễn thay đổi nhưng những thuộc tính cốt lõi của thuật toán cần được giữ nguyên.

Trong chương **Nền tảng thuật toán**, ta sẽ dùng một bài toán tìm kiếm trên dãy đã sắp xếp làm ví dụ xuyên suốt, sau đó dùng thuật toán Euclid để so sánh mô hình lặp và đệ quy. Mục đích không chỉ là “dịch cú pháp”, mà là biết mô tả rõ **đầu vào, đầu ra, bất biến, tính dừng, điều kiện biên và chi phí tính toán**. Đây là kỹ năng kết nối logic toán học, cấu trúc dữ liệu và độ phức tạp với việc viết chương trình chạy trên những runtime, hệ điều hành và môi trường khác nhau.

## 1. Phân biệt bài toán, thuật toán, biểu diễn và chương trình

Bốn khái niệm thường được dùng lẫn nhau nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Bài toán** | Cần tính điều gì, trong miền đầu vào nào? | Tìm vị trí đầu tiên có giá trị không nhỏ hơn mục tiêu trong dãy đã sắp xếp |
| **Thuật toán** | Dùng quy trình nào để giải? | Tìm kiếm nhị phân bằng cách thu hẹp khoảng ứng viên |
| **Biểu diễn thuật toán** | Mô tả quy trình ấy theo ký pháp nào? | Giả mã, lưu đồ, phương trình, trạng thái chuyển |
| **Chương trình hiện thực** | Quy trình được chạy trên nền tảng nào và xử lý dữ liệu cụ thể ra sao? | Hàm Python, JavaScript, C++ dùng mảng và các phép gán |

Một **đặc tả** phải nói chính xác kết quả cần có. Từ đặc tả, ta có thể chọn nhiều thuật toán đúng. Từ một thuật toán, ta có thể viết nhiều bản hiện thực. Và một bản hiện thực có thể có những chi tiết kỹ thuật không xuất hiện trong thuật toán trừu tượng: kiểm tra kiểu, bộ nhớ, ngoại lệ, mã hóa, phạm vi số nguyên hoặc cách đọc dữ liệu.

Ví dụ, cả quét tuyến tính và tìm kiếm nhị phân đều có thể trả cùng chỉ số cần tìm. Chúng **giải cùng bài toán**, nhưng không phải là “cùng một thuật toán” theo nghĩa cùng phương pháp: số phần tử được kiểm tra và cấu trúc các bước khác nhau. Trong khi đó, hai hàm tìm kiếm nhị phân có cùng quy tắc cập nhật khoảng tìm kiếm, chỉ khác cách viết vòng lặp, có thể xem là hai hiện thực của cùng một thuật toán.

### 1.1. Có nhiều mức độ “giống nhau”

Khi nói hai chương trình tương đương, phải làm rõ tiêu chí:

1. **Tương đương kết quả:** Với mọi đầu vào hợp lệ, chúng cho cùng đầu ra theo đặc tả.
2. **Tương đương hành vi quan sát được:** Ngoài đầu ra, chúng có cùng hành vi quan trọng như ngoại lệ, cập nhật dữ liệu, tác dụng phụ, thứ tự trả kết quả hoặc giao thức tương tác.
3. **Tương đương cách tính ở mức trừu tượng:** Chúng thực hiện cùng ý tưởng thuật toán, dù chia bước khác nhau.
4. **Tương đương chi phí:** Chúng có cùng độ phức tạp theo mô hình đã chọn; điều này **không bắt buộc** từ ba điều trên.

Hai chương trình cùng trả 42 trên một ví dụ chưa chứng minh chúng tương đương cho mọi đầu vào. Hai chương trình cùng độ phức tạp \(O(\log n)\) cũng chưa chứng minh chúng tính cùng hàm. Và hai hiện thực cùng một thuật toán có thể khác mức dùng RAM, chi phí gọi hàm, tối ưu compiler hoặc độ trễ trên máy thực.

### 1.2. Thứ cần giữ khi đổi ngôn ngữ biểu diễn

Một bản chuyển thể đáng tin cậy phải thống nhất:

- **Miền đầu vào và tiền điều kiện:** Dữ liệu thuộc kiểu nào, có được rỗng, có cần sắp xếp hay không?
- **Đầu ra và hậu điều kiện:** Kết quả là giá trị, chỉ số, tập kết quả hay lỗi? Chỉ số bắt đầu từ 0 hay 1?
- **Quy tắc quyết định:** Nhánh điều kiện nào dẫn tới bước nào?
- **Trạng thái và cập nhật:** Biến nào đại diện cho thông tin gì; khi nào thay đổi?
- **Tính dừng:** Trong những điều kiện nào vòng lặp/đệ quy chấm dứt?
- **Bất biến:** Điều gì phải được bảo toàn qua mọi bước?
- **Giới hạn thực thi:** Số nguyên, bộ nhớ, stack, cách so sánh, xử lý lỗi và thư viện nền tảng.

Nếu đổi ngôn ngữ mà làm thay đổi một yếu tố trên, bản mới có thể không còn tương đương.

## 2. Bài toán xuyên suốt: tìm vị trí đầu tiên không nhỏ hơn mục tiêu

Cho dãy số nguyên \(A=[a_0,a_1,\ldots,a_{n-1}]\) được sắp xếp **không giảm**:

\[
a_0\leq a_1\leq\cdots\leq a_{n-1}.
\]

Cho số nguyên mục tiêu \(x\). Hãy tìm chỉ số nhỏ nhất \(i\) sao cho \(a_i\geq x\). Nếu không có phần tử thỏa, trả về \(n\). Phần tử được đánh số từ 0.

Có thể viết ngắn gọn:

\[
\operatorname{lowerBound}(A,x)
=\min\bigl(\{i\mid 0\leq i<n,\ a_i\geq x\}\cup\{n\}\bigr).
\]

Đây là quy ước quen thuộc của **lower bound**. Nó khác câu hỏi “x xuất hiện ở đâu?”: lower bound trả về vị trí **có thể chèn x vào trước** mà vẫn giữ thứ tự không giảm, ngay cả khi x không có trong dãy.

### 2.1. Các trường hợp cần phân biệt

| Dãy A | x | Kết quả | Giải thích |
| --- | ---: | ---: | --- |
| [] | 4 | 0 | Dãy rỗng, \(n=0\) |
| [2, 4, 4, 7] | 4 | 1 | Lấy vị trí đầu tiên trong hai số 4 |
| [2, 4, 4, 7] | 5 | 3 | Vị trí số 7, phần tử đầu tiên \(\geq5\) |
| [2, 4, 4, 7] | 1 | 0 | Mọi phần tử đều \(\geq1\) |
| [2, 4, 4, 7] | 9 | 4 | Không có phần tử \(\geq9\), trả \(n=4\) |
| [3, 3, 3] | 3 | 0 | Luôn lấy chỉ số nhỏ nhất |
| [3, 3, 3] | 4 | 3 | Tất cả đều nhỏ hơn mục tiêu |

**Tiền điều kiện:** A là dãy chỉ số được từ 0 đến \(n-1\), mỗi phần tử so sánh được với x theo cùng quan hệ thứ tự toàn phần, dãy không giảm và không bị sửa trong quá trình tìm kiếm. Trong ví dụ ta giới hạn là số nguyên, tránh những trường hợp như NaN hoặc các đối tượng có bộ so sánh không nhất quán.

**Hậu điều kiện:** Trả một chỉ số \(i\) thỏa \(0\leq i\leq n\), với:

\[
\left(\forall j<i,\ a_j<x\right)
\land
\left(\forall j,\ i\leq j<n\Rightarrow a_j\geq x\right).
\]

Các lượng từ trên khoảng rỗng được coi là đúng. Vì vậy đặc tả cũng bao phủ \(i=0\) và \(i=n\) mà không cần xử lý ngoại lệ toán học.

### 2.2. Vì sao chọn tìm kiếm nhị phân?

Ta có thể quét từ đầu, gặp giá trị đầu tiên \(\geq x\) thì trả chỉ số. Đó là một thuật toán đơn giản có thời gian \(O(n)\) trong trường hợp xấu.

Vì A đã được sắp xếp, có thể làm ít bước hơn: chọn phần tử giữa và bỏ **một nửa khoảng ứng viên** sau mỗi lần so sánh. Đây là ý tưởng tìm kiếm nhị phân, có thời gian \(O(\log(n+1))\), bộ nhớ phụ \(O(1)\) với bản vòng lặp. Điều quan trọng là thuật toán khai thác **tiền điều kiện dãy đã sắp xếp**. Nếu A không được sắp xếp, việc loại nửa khoảng không còn căn cứ.

## 3. Biểu diễn bằng lời và giả mã

### 3.1. Diễn đạt bằng ngôn ngữ tự nhiên

Khởi tạo hai biên: biên trái bằng 0, biên phải bằng số phần tử. Khoảng chỉ số còn có thể là kết quả được biểu diễn bằng đoạn nửa mở \([lo,hi)\), nhưng biên phải \(hi\) cũng được phép nhận giá trị \(n\), đại diện vị trí chèn cuối.

Khi biên trái nhỏ hơn biên phải, lấy chỉ số ở giữa khoảng. Nếu phần tử tại chỉ số giữa **nhỏ hơn** mục tiêu, mọi chỉ số từ biên trái đến chỉ số giữa đều quá nhỏ; dời biên trái sang sau chỉ số giữa. Ngược lại, phần tử giữa đã đủ lớn, nên giữ nó và các vị trí bên trái làm ứng viên; dời biên phải về chỉ số giữa. Khi hai biên gặp nhau, trả biên trái.

Diễn đạt bằng lời giúp hiểu ý tưởng, nhưng có thể mơ hồ ở những cụm như “lấy giữa”, “bỏ nửa phải” hoặc “giữ phần tử giữa”. **Giả mã** giúp chốt điều kiện và quy tắc gán mà không bị ràng buộc cú pháp của một ngôn ngữ cụ thể.

### 3.2. Giả mã thống nhất

~~~text
THUẬT TOÁN LOWER_BOUND(A, x)
    # Tiền điều kiện: A có n phần tử và sắp xếp không giảm.
    n <- LENGTH(A)
    lo <- 0
    hi <- n

    WHILE lo < hi DO
        mid <- lo + FLOOR((hi - lo) / 2)

        IF A[mid] < x THEN
            lo <- mid + 1
        ELSE
            hi <- mid
        END IF
    END WHILE

    RETURN lo
~~~

Một số lựa chọn **có chủ đích**:

- Khoảng tìm kiếm dùng hai biên \(lo,hi\), với biên phải **loại trừ** (half-open interval).
- Điều kiện vòng lặp là \(lo<hi\), không phải \(lo\leq hi\).
- Nếu \(A[mid]=x\), ta chọn nhánh **hi = mid**, không trả mid ngay. Vì có thể còn bản sao x ở bên trái.
- Mid là \(lo+\lfloor(hi-lo)/2\rfloor\); cách này giảm rủi ro tràn cộng hai chỉ số trong các ngôn ngữ có số nguyên cố định.
- Trả \(lo\), có thể bằng \(n\); không giả định luôn tìm được phần tử.

Các chi tiết đó thuộc **thuật toán**, không chỉ cách trình bày.

## 4. Biểu diễn bằng lưu đồ quyết định

Cùng các bước có thể được chuyển thành lưu đồ để làm rõ vòng lặp và nhánh rẽ. Một sơ đồ tóm lược:

~~~text
              +---------------------+
              | Bắt đầu, lo=0, hi=n |
              +----------+----------+
                         |
                         v
                  +-------------+
                  | lo < hi ?   |
                  +------+------+ 
                   có     | không
                    |     +-----------------> Trả lo và kết thúc
                    v
             mid = lo + floor((hi-lo)/2)
                    |
                    v
             +--------------+
             | A[mid] < x ? |
             +------+-------+
               có   | không
                |   |
                v   v
         lo=mid+1   hi=mid
                |   |
                +---+
                  |
                  +--------------------> Kiểm tra lo < hi
~~~

Lưu đồ nhấn mạnh các điều kiện và sự quay lại vòng lặp; giả mã tiện hơn để đọc cấu trúc dữ liệu, công thức và các bước thực thi chi tiết. Nếu lưu đồ bỏ mất nhánh bằng nhau hoặc ghi \(hi=mid-1\), nó có thể đã **biểu diễn thuật toán khác** và trả sai khi dãy có phần tử trùng.

### 4.1. Kiểm tra sơ đồ bằng ví dụ

Lấy \(A=[2,4,4,7]\), \(x=4\).

| Lượt | lo | hi | mid | A[mid] | Nhánh và khoảng mới |
| --- | ---: | ---: | ---: | ---: | --- |
| Bắt đầu | 0 | 4 | — | — | \([0,4)\) |
| 1 | 0 | 4 | 2 | 4 | hi = 2, \([0,2)\) |
| 2 | 0 | 2 | 1 | 4 | hi = 1, \([0,1)\) |
| 3 | 0 | 1 | 0 | 2 | lo = 1, \([1,1)\) |

Sau lượt 3, \(lo=hi=1\); trả 1. Nếu thay bằng tìm kiếm nhị phân “thấy 4 là trả ngay”, ta có thể trả 2, trái đặc tả “vị trí đầu tiên”.

Vết thực thi giúp đối chiếu **giả mã, lưu đồ và chương trình** ở cùng những điểm ra quyết định.

## 5. Biểu diễn bằng chương trình Python

Python gần với giả mã, thuận tiện cho việc học bước chuyển. Dưới đây là bản vòng lặp bám sát từng biến của thuật toán:

~~~python
from collections.abc import Sequence


def lower_bound(a: Sequence[int], x: int) -> int:
    """Chỉ số đầu tiên i có a[i] >= x, hoặc len(a)."""
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 4) == 0
assert lower_bound([2, 4, 4, 7], 4) == 1
assert lower_bound([2, 4, 4, 7], 5) == 3
assert lower_bound([2, 4, 4, 7], 9) == 4
assert lower_bound([3, 3, 3], 3) == 0
~~~

Dữ liệu đầu vào được **giả định đã sắp xếp**; hàm không tự kiểm tra tiền điều kiện đó. Kiểu chú thích Sequence[int] diễn đạt ý định về loại dữ liệu, không tự ép Python kiểm tra tính sắp xếp hoặc kiểu từng phần tử khi chạy.

Một phần tử tại chỉ số mid chỉ được đọc khi \(lo<hi\). Với \(0\leq lo<hi\leq n\), ta có \(lo\leq mid<hi\leq n\), nên mid là chỉ số hợp lệ, kể cả khi hi bằng n. Dãy rỗng có lo=hi=0 nên không vào vòng lặp và không truy cập phần tử.

**Thư viện chuẩn tương đương:** Python cung cấp bisect_left cho dãy đã sắp xếp:

~~~python
from bisect import bisect_left

a = [2, 4, 4, 7]
assert bisect_left(a, 4) == lower_bound(a, 4) == 1
~~~

Hàm thư viện không tự làm cho một danh sách chưa sắp xếp trở thành hợp lệ, và không nên dùng trên một dãy bị sửa đồng thời khi đang tìm. Khi giải bài toán thực tế, dùng thư viện đã được kiểm thử thường là lựa chọn tốt, nhưng hiểu thuật toán vẫn quan trọng để xác định đúng tiền điều kiện, vị trí chèn và trường hợp trùng lặp.

## 6. Biểu diễn bằng JavaScript: cùng quy tắc, khác ngữ nghĩa số

Một hiện thực tương ứng trong JavaScript:

~~~javascript
function lowerBound(a, x) {
  let lo = 0;
  let hi = a.length;

  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);

    if (a[mid] < x) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }

  return lo;
}

console.assert(lowerBound([], 4) === 0);
console.assert(lowerBound([2, 4, 4, 7], 4) === 1);
console.assert(lowerBound([2, 4, 4, 7], 5) === 3);
console.assert(lowerBound([2, 4, 4, 7], 9) === 4);
console.assert(lowerBound([3, 3, 3], 3) === 0);
~~~

Có thể lập bảng đối chiếu trực tiếp:

| Vai trò thuật toán | Giả mã | Python | JavaScript |
| --- | --- | --- | --- |
| Độ dài dãy | LENGTH(A) | len(a) | a.length |
| Khởi tạo | lo = 0, hi = n | lo = 0; hi = len(a) | let lo = 0; let hi = a.length |
| Điều kiện lặp | lo < hi | while lo < hi: | while (lo < hi) |
| Làm tròn xuống | FLOOR(...) | // 2 | Math.floor(... / 2) |
| So sánh | A[mid] < x | a[mid] < x | a[mid] < x |
| Thu hẹp trái | lo = mid + 1 | lo = mid + 1 | lo = mid + 1 |
| Thu hẹp phải | hi = mid | hi = mid | hi = mid |
| Đầu ra | RETURN lo | return lo | return lo |

Đây là các **thay đổi cú pháp và phép toán thư viện**; cách cập nhật khoảng ứng viên giữ nguyên.

### 6.1. Khác biệt quan trọng về số

Python có số nguyên chính xác tùy ý trong phạm vi bộ nhớ cho phép. JavaScript dùng kiểu Number theo số thực dấu phẩy động nhị phân 64 bit; các giá trị nguyên được biểu diễn chính xác trong khoảng số nguyên an toàn từ \(-(2^{53}-1)\) tới \(2^{53}-1\). Nếu ứng dụng cần so sánh các mã số nguyên vượt miền này, Number có thể làm mất độ chính xác. JavaScript còn có BigInt, nhưng không thể trộn BigInt với Number trong nhiều phép toán số học.

Đoạn code trên giữ ý định của thuật toán trong **miền đầu vào thích hợp**: mảng không đổi trong lúc tìm; các giá trị là số nguyên hữu hạn, so sánh nhất quán, không chứa NaN; chỉ số mảng nằm trong phạm vi Number biểu diễn chính xác. Không nên nói “cùng cú pháp so sánh là chắc chắn cùng kết quả” trên mọi giá trị của mọi kiểu.

**Không dùng phép dịch bit để tính mid một cách máy móc.** Trong JavaScript, các phép toán bit trên Number thường chuyển toán hạng sang số nguyên 32 bit; biểu thức như dịch phải có thể gây lỗi đối với chỉ số lớn. Math.floor trên phép chia thể hiện đúng phép lấy phần nguyên trong miền chỉ số đang xét.

### 6.2. Giữ nguyên hợp đồng lỗi

Bản Python và JavaScript ở trên đều **không tự xác thực đầu vào**, để tập trung vào thuật toán. Nếu một API thực tế yêu cầu từ chối mảng chưa sắp xếp, giá trị null, NaN hoặc phần tử không phải số, cần thiết kế tầng kiểm tra rõ ràng. Python có thể ném TypeError khi so sánh kiểu không tương thích; JavaScript có thể ép kiểu ngầm. Vì vậy, “cùng thuật toán” không đủ để tuyên bố “cùng hành vi lỗi” nếu không bổ sung một hợp đồng đầu vào chung và kiểm thử.

## 7. Biểu diễn bằng C++: chỉ số, kiểu và biên bộ nhớ

C++ cũng diễn đạt cùng quy tắc nhưng yêu cầu quan tâm rõ hơn tới kiểu chỉ số và giới hạn vùng nhớ:

~~~cpp
#include <cstddef>
#include <vector>

std::size_t lower_bound_index(
    const std::vector<long long>& a,
    long long x
) {
    std::size_t lo = 0;
    std::size_t hi = a.size();

    while (lo < hi) {
        std::size_t mid = lo + (hi - lo) / 2;

        if (a[mid] < x) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }

    return lo;
}
~~~

Trong mã này:

- std::size_t là kiểu số nguyên không dấu phù hợp để chứa kích thước đối tượng.
- Vector được truyền qua tham chiếu const, ngăn hàm chỉnh sửa nội dung qua tham chiếu đó (không tự giải quyết việc luồng khác sửa dữ liệu đồng thời).
- Dùng lo + (hi - lo) / 2 tránh phép cộng lo + hi có thể tràn.
- Vì \(0\leq lo\leq hi\), phép trừ trên kiểu không dấu không bị âm trong trạng thái hợp lệ.
- Trả a.size() biểu thị “không có vị trí đáp ứng”, khác với quy ước trả -1 của một số API tìm kiếm.

Thư viện C++ có std::lower_bound:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <vector>

std::vector<long long> a{2, 4, 4, 7};
auto it = std::lower_bound(a.begin(), a.end(), 4LL);
std::size_t index = static_cast<std::size_t>(it - a.begin());
// index bằng 1
~~~

Thư viện trả một **iterator** chứ không trực tiếp trả số chỉ mục; phép trừ iterator chỉ dùng được với loại iterator thích hợp như iterator của vector. Với container khác, cách lấy khoảng cách và chi phí thao tác có thể thay đổi. Không được suy rằng mọi iterator cho truy cập ngẫu nhiên hoặc mọi phép trừ iterator đều là \(O(1)\).

Đối chiếu C++ với Python/JavaScript cần đặc biệt lưu ý:

- **Kiểu số:** long long có miền hữu hạn, còn int của Python không có một ngưỡng cố định như vậy.
- **Chỉ số:** size_t không dấu; phép biến đổi hi - 1 khi hi = 0 sẽ tạo kết quả ngoài ý định.
- **Tiền điều kiện:** std::lower_bound cũng yêu cầu dãy được phân hoạch phù hợp với điều kiện so sánh đối với giá trị đang tìm; dãy tăng dần là tiền điều kiện đơn giản, an toàn trong bài học.
- **Trạng thái thay đổi:** Khi có đa luồng, việc đọc và ghi vector không đồng bộ có thể gây data race và các hậu quả nghiêm trọng, không chỉ “đôi lúc tìm sai”.

### 7.1. Bảng các phiên bản

| Đặc điểm | Python | JavaScript | C++ |
| --- | --- | --- | --- |
| Biến lo, hi | int | Number | std::size_t |
| Chia lấy phần nguyên của hiệu không âm | // | Math.floor(... / 2) | / trên số nguyên |
| Truy cập phần tử | a[mid] | a[mid] | a[mid] |
| Không sửa dãy | Theo hợp đồng của hàm | Theo hợp đồng của hàm | const reference bảo vệ qua tham chiếu |
| Hàm thư viện liên quan | bisect_left | Không có một hàm mảng chuẩn trực tiếp tương đương trong mọi runtime JS | std::lower_bound |
| Điểm cần kiểm tra | Kiểu dữ liệu thực tế, tính sắp xếp | Number, NaN, ép kiểu, giới hạn số nguyên | Tràn số, chỉ số không dấu, iterator, lifetime |
| Độ phức tạp của bản vòng lặp | \(O(\log(n+1))\), \(O(1)\) phụ | \(O(\log(n+1))\), \(O(1)\) phụ | \(O(\log(n+1))\), \(O(1)\) phụ |

Các độ phức tạp trên xét **mô hình mỗi lần truy cập và so sánh có chi phí hằng số**, với dãy hỗ trợ truy cập ngẫu nhiên. Một kiểu so sánh rất đắt hoặc dữ liệu được lưu trên đĩa/mạng có thể làm thời gian thực tế khác đáng kể.

## 8. Diễn đạt cùng thuật toán bằng hệ chuyển trạng thái

Giả mã và code mô tả “làm thế nào”, còn **hệ chuyển trạng thái** cho phép viết các bước như quan hệ toán học. Với A và x cố định, trạng thái có thể là:

\[
s=(lo,hi),
\quad 0\leq lo\leq hi\leq n.
\]

Trạng thái đầu \(s_0=(0,n)\). Đặt:

\[
m=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor.
\]

Quy tắc chuyển trong khi \(lo<hi\):

\[
(lo,hi)\longrightarrow
\begin{cases}
(m+1,hi),&\text{nếu }a_m<x,\\
(lo,m),&\text{nếu }a_m\geq x.
\end{cases}
\]

Nếu \(lo=hi\), trạng thái kết thúc và kết quả là \(lo\). Với tập đầu vào thỏa tiền điều kiện, mỗi trạng thái đang lặp có **đúng một** trạng thái tiếp theo. Hệ này là một mô hình **tất định** ở mức trừu tượng đang xét.

### 8.1. Giữ nguyên các bước cốt lõi, bỏ bớt cú pháp

Mô hình chuyển trạng thái không nhắc đến dấu hai chấm của Python, dấu ngoặc nhọn của JavaScript/C++, kích thước biến hoặc cách thực thi while. Nó chỉ giữ:

1. Hai biên ứng viên.
2. Chỉ số giữa được tính theo quy tắc xác định.
3. Một phép so sánh.
4. Một cập nhật biên.
5. Điều kiện dừng.

Một chương trình chạy trên máy thật có rất nhiều bước nhỏ hơn: đọc phần tử, nạp thanh ghi, thực hiện phép trừ, so sánh, nhảy điều kiện. **Một bước chuyển trừu tượng không mặc nhiên là một lệnh CPU.** Mục tiêu của mô hình này là phân tích bất biến và độ phức tạp theo bước lặp, không phải mô phỏng toàn bộ bộ xử lý.

### 8.2. Vết thực thi và nhiều mức hạt

Với \(A=[2,4,4,7]\), \(x=4\), vết theo biên là:

\[
(0,4)\to(0,2)\to(0,1)\to(1,1).
\]

Ta có thể “phóng to” mỗi bước thành các trạng thái có bộ đếm chương trình:

~~~text
(CHECK, 0,4) -> (MID,0,4)
(MID,0,4)   -> (COMPARE,0,4,2)
(COMPARE,0,4,2) -> (UPDATE_HI,0,4,2)
(UPDATE_HI,0,4,2) -> (CHECK,0,2)
...
~~~

Hai cách biểu diễn có số bước khác nhau nhưng có thể mô tả cùng quy trình ở hai mức trừu tượng. Khi so sánh vết, nên so sánh tại **điểm quan sát tương ứng**, ví dụ sau mỗi lượt vòng lặp, chứ không yêu cầu số lệnh máy bằng nhau.

## 9. Chứng minh tính đúng không phụ thuộc cú pháp lập trình

Nếu cả ba chương trình được xây từ cùng giả mã, ta có cơ sở tin rằng chúng tương đương. Nhưng một cách chặt chẽ hơn là **chứng minh trên thuật toán trừu tượng**, rồi đối chiếu từng bản hiện thực với các quy tắc ấy.

### 9.1. Bất biến của tìm kiếm nhị phân

Ở đầu mỗi lượt, ta dùng ba mệnh đề:

\[
0\leq lo\leq hi\leq n,
\]

\[
\forall j<lo,\quad a_j<x,
\]

\[
\forall j\geq hi\ \text{với }j<n,\quad a_j\geq x.
\]

Điều thứ hai nói rằng **mọi chỉ số bên trái lo đều bị loại vì quá nhỏ**. Điều thứ ba nói rằng **mọi chỉ số từ hi về cuối đã được xác nhận đủ lớn**. Vị trí kết quả luôn thuộc khoảng đóng các vị trí chèn từ lo đến hi.

**Khởi tạo:** Với lo=0 và hi=n, hai miền “trái lo” và “từ hi đến n-1” đều rỗng. Các mệnh đề đúng; \(0\leq0\leq n\leq n\).

**Bảo toàn ở nhánh a[mid] < x:** Do A không giảm, với mọi \(j\leq mid\), ta có \(a_j\leq a_{mid}<x\). Vì vậy đặt lo=mid+1 vẫn giữ mọi phần tử trước lo nhỏ hơn x. Hi không đổi, nên điều kiện bên phải giữ nguyên. Mid nằm trong \([lo,hi)\), do đó biên không vượt nhau.

**Bảo toàn ở nhánh a[mid] >= x:** Do A không giảm, với mọi \(j\geq mid\), ta có \(a_j\geq a_{mid}\geq x\). Vì vậy đặt hi=mid bảo toàn điều kiện bên phải. Lo không đổi, nên điều kiện bên trái vẫn đúng.

**Kết thúc:** Vòng lặp dừng khi lo=hi=k. Từ bất biến:

\[
\forall j<k,\ a_j<x
\quad\text{và}\quad
\forall j\geq k,\ a_j\geq x
\]

trong phạm vi chỉ số hợp lệ. Do đó \(k\) đúng là chỉ số đầu tiên có giá trị không nhỏ hơn x, hoặc bằng n nếu không có chỉ số nào thỏa.

Bằng chứng này không nhắc Python, JavaScript hoặc C++; nó dựa trên **đặc tả, quan hệ thứ tự của A và quy tắc cập nhật**. Bất cứ bản hiện thực nào tuân thủ các bước ấy trong miền đầu vào hợp lệ đều thừa hưởng lập luận đúng đắn.

### 9.2. Chứng minh dừng bằng hàm biến thiên

Đặt \(V=hi-lo\). Khi đang lặp, \(V\) là số nguyên dương.

- Nếu a[mid] < x, cập nhật lo'=mid+1. Vì \(mid\geq lo\), nên \(hi-lo'<hi-lo\).
- Nếu a[mid] >= x, cập nhật hi'=mid. Vì \(mid<hi\), nên \(hi'-lo<hi-lo\).

Vì \(V\) không âm và giảm nghiêm ngặt sau mỗi lượt, vòng lặp **phải dừng**. Nếu bỏ dấu cộng 1 ở nhánh cập nhật lo, với khoảng chỉ còn một phần tử và mid=lo, V có thể không giảm: đó là nguồn phổ biến của vòng lặp vô hạn.

### 9.3. Phân tích số lượt lặp

Với \(L=hi-lo>0\), sau một bước chiều dài khoảng mới không quá \(\lceil L/2\rceil\) trong một số cách đếm, và có thể chặn mạnh hơn bằng phép đếm chính xác theo nhánh. Điều cốt lõi là khoảng ứng viên giảm theo tỉ lệ gần một nửa. Sau \(k\) bước, chiều dài giảm theo cấp số nhân, nên số bước tệ nhất có bậc:

\[
T(n)=O(\log(n+1)).
\]

Mỗi bước dùng một lần truy cập A[mid], một so sánh và vài phép toán số nguyên. Với **mảng có truy cập ngẫu nhiên chi phí hằng số** và các giá trị so sánh chi phí hằng số, thời gian \(O(\log(n+1))\), bộ nhớ phụ \(O(1)\).

Điều kiện về cấu trúc dữ liệu quan trọng: nếu A là một danh sách liên kết chỉ có truy cập tuần tự, việc đến phần tử thứ mid có thể tốn \(O(n)\) thao tác di chuyển. Khi đó code giả lập truy cập chỉ số sẽ không đạt hiệu năng mong muốn dù số lượt so sánh chỉ là \(O(\log n)\).

### 9.4. Phản ví dụ nếu dịch sai một dòng

| Thay đổi sai | Đầu vào phản ví dụ | Kết quả hoặc nguy cơ |
| --- | --- | --- |
| Gặp a[mid] == x thì trả mid | [2,4,4,7], x=4 | Có thể trả 2 thay vì 1 |
| Nhánh a[mid] < x lại gán lo=mid | [2], x=3 | Có thể lặp vô hạn |
| Nhánh a[mid] >= x gán hi=mid-1 | [2,4,7], x=4 | Bỏ mất chỉ số 1, trả sai |
| Chỉ lặp khi lo+1 < hi nhưng không điều chỉnh cách trả | [2], x=3 | Có thể trả 0 thay vì 1 |
| Trả -1 khi không tìm thấy a[mid] == x | [2,4,7], x=5 | Sai hợp đồng lower bound: phải trả 2 |
| Quên tiền điều kiện sắp xếp | [7,2,4], x=5 | Không thể loại nửa khoảng một cách hợp lệ |

Đây là khác biệt giữa **dịch cú pháp** và **bảo toàn thuật toán**: chỉ một dấu bằng hoặc một phép cập nhật cũng có thể làm sai đặc tả.

## 10. Vòng lặp, đệ quy và cách viết hàm: cùng quy tắc nhưng khác bộ nhớ

Ta có thể biểu diễn lower bound bằng đệ quy trên khoảng \([lo,hi)\):

~~~python
from collections.abc import Sequence


def lower_bound_recursive(a: Sequence[int], x: int) -> int:
    def search(lo: int, hi: int) -> int:
        if lo == hi:
            return lo

        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(a))


assert lower_bound_recursive([2, 4, 4, 7], 4) == 1
assert lower_bound_recursive([], 5) == 0
~~~

Về mặt thuật toán trừu tượng, mỗi lần gọi search ứng với **một bước thu hẹp khoảng** của bản vòng lặp. Bất biến và chứng minh đúng vẫn như cũ.

Tuy nhiên, bản đệ quy giữ các lời gọi trong **ngăn xếp thực thi (call stack)**, nên thường cần \(O(\log(n+1))\) khung ngăn xếp trong mô hình thông thường, thay vì \(O(1)\) biến phụ ở bản vòng lặp. Một số ngôn ngữ hoặc trình biên dịch có thể tối ưu lời gọi đuôi, nhưng không được giả định khả năng tối ưu ấy tồn tại trên mọi runtime. Bản Python không bảo đảm loại bỏ lời gọi đuôi.

### 10.1. Cách viết “hàm thuần” và trạng thái

Với cùng đầu vào A, x, một hàm chỉ đọc A và trả chỉ số có thể được thiết kế không tạo tác dụng phụ. Vòng lặp với biến lo, hi là **thay đổi trạng thái nội bộ** nhưng vẫn có thể được xem là “hàm thuần” ở mức hành vi quan sát được nếu nó không sửa dữ liệu ngoài, không dùng trạng thái ẩn và luôn trả kết quả như nhau cho cùng đầu vào.

Một bản đệ quy không đồng nghĩa tự động là hàm thuần: nếu nó sửa biến toàn cục, ghi tệp hoặc gọi dịch vụ ngoài, vẫn có tác dụng phụ. Điều quyết định là **giao diện và hành vi**, không phải có dùng từ khóa while hay return.

### 10.2. Viết dưới dạng truy hồi trên trạng thái

Có thể định nghĩa hàm kết quả \(B(lo,hi)\) bằng phương trình:

\[
B(lo,hi)=
\begin{cases}
lo,&lo=hi,\\
B(mid+1,hi),&lo<hi\land a_{mid}<x,\\
B(lo,mid),&lo<hi\land a_{mid}\geq x,
\end{cases}
\]

với \(mid=lo+\lfloor(hi-lo)/2\rfloor\).

Biểu diễn này ngắn gọn và gần với đệ quy, đồng thời mô tả cùng cách thu hẹp khoảng. Vết chuyển trạng thái diễn đạt từng bước của quy tắc, còn phương trình truy hồi diễn đạt giá trị trả về bằng các lời gọi con.

## 11. Một ví dụ thứ hai: thuật toán Euclid dưới nhiều hình thức

Lower bound tận dụng tính có thứ tự của một dãy. Để thấy tính độc lập của thuật toán với ngôn ngữ rõ hơn, xét một quy trình số học cổ điển: **tìm ước chung lớn nhất (ƯCLN)** bằng phép chia lấy dư.

Với hai số nguyên **không âm** \(a,b\), không đồng thời bằng 0, cần tìm số nguyên dương lớn nhất chia hết cả a lẫn b. Ta chọn miền \(a,b\geq0\), \(a+b>0\) để tránh tranh cãi về cách định nghĩa \(\gcd(0,0)\) trong một số ngữ cảnh.

Tính chất trọng tâm:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\qquad (b>0).
\]

Khi \(b=0\), kết quả là \(a>0\). Từ đây sinh ra nhiều bản biểu diễn của **cùng thuật toán Euclid**.

### 11.1. Bằng lời

Lặp lại khi số thứ hai chưa bằng 0: tính phần dư khi chia số thứ nhất cho số thứ hai; chuyển số thứ hai thành số thứ nhất mới và phần dư thành số thứ hai mới. Khi số thứ hai bằng 0, trả số thứ nhất.

### 11.2. Giả mã

~~~text
THUẬT TOÁN GCD(a, b)
    # a, b là số nguyên không âm và a+b>0.
    WHILE b != 0 DO
        r <- a MOD b
        a <- b
        b <- r
    END WHILE
    RETURN a
~~~

Lưu ý hai phép gán cuối cần sử dụng phần dư đã tính từ **giá trị cũ** của a,b. Nếu viết theo một cách làm thay đổi a trước khi tính phần dư mà không dùng biến tạm, ta có thể tính một biểu thức khác với thuật toán gốc.

### 11.3. Python: vòng lặp và đệ quy

~~~python
def gcd_iterative(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Yêu cầu a,b >= 0 và a+b > 0")
    while b:
        a, b = b, a % b
    return a


def gcd_recursive(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Yêu cầu a,b >= 0 và a+b > 0")
    if b == 0:
        return a
    return gcd_recursive(b, a % b)


assert gcd_iterative(48, 18) == 6
assert gcd_recursive(48, 18) == 6
assert gcd_iterative(0, 7) == 7
~~~

Phép gán đồng thời a,b = b,a%b của Python đánh giá các biểu thức vế phải trước khi cập nhật các biến; đó là lý do nó giữ đúng quy tắc đổi cặp \((a,b)\to(b,a\bmod b)\).

### 11.4. JavaScript: cùng quy tắc chuyển

~~~javascript
function gcd(a, b) {
  if (!Number.isSafeInteger(a) || !Number.isSafeInteger(b)
      || a < 0 || b < 0 || (a === 0 && b === 0)) {
    throw new RangeError("Yêu cầu hai số nguyên an toàn, không âm và không cùng 0");
  }

  while (b !== 0) {
    const r = a % b;
    a = b;
    b = r;
  }
  return a;
}

console.assert(gcd(48, 18) === 6);
console.assert(gcd(0, 7) === 7);
~~~

Bản JavaScript dùng Number.isSafeInteger để tránh nhận các số đã mất tính chính xác do vượt miền số nguyên an toàn. Nếu cần tính ƯCLN cho số nguyên rất lớn, có thể dùng BigInt với các quy tắc nhất quán, nhưng **không trộn Number và BigInt**. Còn bản Python sử dụng số nguyên có độ dài tùy ý, chịu giới hạn tài nguyên của chương trình.

### 11.5. Hệ chuyển trạng thái và vết

Cấu hình tối giản là cặp \((a,b)\). Với \(b>0\), định nghĩa:

\[
(a,b)\longrightarrow(b,a\bmod b).
\]

Trạng thái kết thúc là mọi cặp \((a,0)\) hợp lệ; kết quả là a. Với \((48,18)\):

\[
(48,18)\to(18,12)\to(12,6)\to(6,0).
\]

**Bất biến:** Giá trị \(\gcd(a,b)\) không đổi qua mỗi chuyển, vì mọi ước chung của a,b cũng là ước chung của b và phần dư, và ngược lại. **Tính dừng:** Khi b>0, phần dư r thỏa \(0\leq r<b\). Thành phần thứ hai giảm nghiêm ngặt theo các số nguyên không âm, nên không thể chuyển vô hạn. Ở trạng thái \((g,0)\), bất biến cho \(\gcd(a_{\mathrm{ban\ đầu}},b_{\mathrm{ban\ đầu}})=g\).

Bằng chứng này xác lập thuật toán ở cấp toán học trước khi chọn cấu trúc ngôn ngữ. Nếu một bản code cập nhật \((a,b)\) thành \((a,a\bmod b)\) thay vì \((b,a\bmod b)\), nó **không còn là thuật toán Euclid này**, dù trông gần giống.

### 11.6. Không mở rộng miền đầu vào mà quên ngữ nghĩa modulo

Trong các ngôn ngữ, toán tử % với số âm có thể tuân theo quy ước **phần dư theo dấu số bị chia** hoặc các quy tắc khác. Python và JavaScript không luôn cho cùng kết quả của % với các toán hạng âm. Ở đây ta tránh mơ hồ bằng tiền điều kiện **không âm** và bảo đảm b>0 khi tính phần dư. Nếu muốn hỗ trợ số âm, phải chuẩn hóa và xử lý miền biên cẩn thận; ví dụ trong một số ngôn ngữ số nguyên cố định, lấy giá trị tuyệt đối của số nguyên âm nhỏ nhất có thể gây tràn.

Một bài học về nhiều ngôn ngữ không chỉ là viết cú pháp tương ứng; nó còn đòi hỏi so sánh **ngữ nghĩa phép toán** tại các trường hợp biên.

## 12. Khi biểu diễn bằng truy vấn khai báo, có còn “cùng thuật toán” không?

Trong lập trình mệnh lệnh, ta viết **các bước thực hiện**. Trong một số mô hình như SQL, ta mô tả **kết quả muốn lấy**, còn hệ thống chọn kế hoạch thực thi. Hai cách có thể giải cùng bài toán nhưng không nhất thiết là một thuật toán.

Giả sử cơ sở dữ liệu có bảng dữ liệu gồm các cặp \((position,value)\). Trường position lưu chỉ số nguyên liên tiếp từ 0 tới \(n-1\), các giá trị được sắp xếp không giảm theo position. Khi ấy có thể viết ý định lower bound bằng SQL:

~~~sql
SELECT COALESCE(MIN(position), :n) AS lower_bound
FROM sorted_items
WHERE value >= :target;
~~~

Trong câu truy vấn mẫu, :n và :target là tham số được truyền qua API truy vấn có hỗ trợ tham số; cần bảo đảm :n đúng bằng số hàng của tập dữ liệu tương ứng và position thực sự liên tục, duy nhất, bắt đầu từ 0. Nếu không có hàng nào thỏa, MIN trả NULL và COALESCE trả n. Với các hàng thỏa, MIN(position) lấy chỉ số nhỏ nhất.

**Điều đặc biệt quan trọng:** SQL không cam kết thứ tự vật lý của các hàng nếu không yêu cầu sắp xếp phù hợp. Không được coi “hàng thứ mấy được DB đọc ra” là một chỉ số ổn định. Trường position ở đây là dữ liệu **được lưu và ràng buộc bởi hệ thống**, không phải vị trí ngầm của bản ghi trên ổ đĩa.

Truy vấn trên trả **cùng kết quả toán học** với lower bound khi thỏa điều kiện mô hình, nhưng bộ tối ưu DB có thể chọn quét bảng, đọc chỉ mục hoặc kế hoạch khác. Không có cơ sở để kết luận DB thực sự dùng thuật toán tìm kiếm nhị phân đúng như giả mã của mục 3. Tốc độ còn phụ thuộc dữ liệu, chỉ mục, thống kê, giao dịch, độ trễ I/O và cấu hình máy chủ.

### 12.1. Cùng kết quả không đồng nghĩa cùng độ phức tạp

| Phương án | Đặc điểm | Chi phí điển hình theo mô hình đơn giản |
| --- | --- | --- |
| Quét mảng đã sắp xếp từ trái sang phải | Xem lần lượt các phần tử | \(O(n)\) thời gian, \(O(1)\) bộ nhớ phụ |
| Tìm kiếm nhị phân trên mảng | Chọn giữa, bỏ nửa khoảng | \(O(\log(n+1))\) thời gian, \(O(1)\) bộ nhớ phụ |
| Tìm kiếm nhị phân đệ quy | Cùng cách bỏ nửa khoảng | \(O(\log(n+1))\) thời gian, \(O(\log(n+1))\) stack |
| Truy vấn SQL lấy MIN(position) đủ điều kiện | Khai báo kết quả cần tính | Không có một chi phí cố định; phụ thuộc kế hoạch |
| Chỉ mục B-tree trong DB | Tổ chức truy cập theo cấu trúc cây | Thường giảm số bước truy cập cho tra cứu, nhưng chi phí cụ thể phụ thuộc hệ thống |

Các đánh giá này giả định phép so sánh và truy cập mảng có chi phí hằng số. Khi dữ liệu ở ổ đĩa, truy cập ngẫu nhiên có thể đắt hơn đọc tuần tự. Một thuật toán có ít phép so sánh hơn chưa chắc có độ trễ thực tế thấp hơn trên mọi môi trường.

### 12.2. Biểu diễn bằng mô hình dữ liệu cũng là một quyết định thiết kế

Một mảng giữ trật tự rõ qua chỉ số; một tập hợp không có thứ tự phần tử; một bảng băm phù hợp để kiểm tra khóa tồn tại trung bình rất nhanh nhưng không hỗ trợ trực tiếp khái niệm “chỉ số đầu tiên” theo thứ tự; cây tìm kiếm cân bằng có thể tìm phần tử nhỏ nhất lớn hơn hoặc bằng mục tiêu mà không có một mảng liên tiếp.

Nếu thay cấu trúc dữ liệu, ta có thể cần thay cả thuật toán hoặc **thay đặc tả giao diện**. Ví dụ cây tìm kiếm trả **nút hoặc giá trị** thay vì chỉ số 0-based; đó là cùng ý tưởng truy tìm ngưỡng theo thứ tự, nhưng không tự nhiên tương đương với hàm trả vị trí chèn của mảng.

## 13. Kiểm chứng các bản biểu diễn có đồng nhất không?

Một phép thử đơn lẻ chỉ kiểm tra được một trường hợp. Để tăng độ tin cậy, cần kết hợp **chứng minh bất biến**, **kiểm thử biên**, **kiểm thử dựa trên thuộc tính** và **đối chiếu nhiều bản hiện thực**.

### 13.1. Xây dựng bộ dữ liệu kiểm thử chung

Một bộ ca kiểm thử đơn giản có thể được lưu về mặt khái niệm dưới dạng các cặp dữ liệu và kết quả mong đợi:

~~~json
[
  {"a": [],              "x": 4, "expected": 0},
  {"a": [2, 4, 4, 7],    "x": 4, "expected": 1},
  {"a": [2, 4, 4, 7],    "x": 5, "expected": 3},
  {"a": [2, 4, 4, 7],    "x": 9, "expected": 4},
  {"a": [2, 4, 4, 7],    "x": 1, "expected": 0},
  {"a": [3, 3, 3],       "x": 3, "expected": 0},
  {"a": [-5, -1, 2, 2],  "x": -2, "expected": 1}
]
~~~

Có thể cho Python, JavaScript, C++ chạy với **cùng các dữ liệu và kết quả mong đợi**. Khi truyền dữ liệu qua JSON, phải lưu ý giới hạn Number của JavaScript với các số nguyên lớn. Nếu dùng một tập dữ liệu thử chứa những số vượt \(2^{53}-1\), phải xác định quy ước chuỗi số, BigInt hoặc một định dạng có độ chính xác phù hợp; nếu không, sự sai khác có thể đến từ bước trao đổi dữ liệu chứ không phải thuật toán.

### 13.2. Kiểm thử đối chiếu với một chuẩn độc lập dễ hiểu

Một bản tham chiếu dùng tìm kiếm tuyến tính có logic đơn giản:

~~~python
def reference_lower_bound(a: list[int], x: int) -> int:
    for index, value in enumerate(a):
        if value >= x:
            return index
    return len(a)


def test_lower_bound() -> None:
    samples = [
        [],
        [2],
        [2, 2, 2],
        [-5, -1, 2, 2, 8],
        [0, 1, 1, 1, 9, 11],
    ]

    for a in samples:
        for x in range(-7, 14):
            actual = lower_bound(a, x)
            expected = reference_lower_bound(a, x)
            assert actual == expected, (a, x, actual, expected)


test_lower_bound()
~~~

Ở đây hàm lower_bound là bản Python đã định nghĩa ở mục 5. Bộ thử kiểm tra nhiều mục tiêu và mẫu trùng lặp. Dùng thuật toán quét làm tham chiếu tốt hơn việc chỉ so sánh hai bản tìm kiếm nhị phân cùng có nguy cơ lặp lại **một lỗi logic**.

Dù vậy, kiểm thử hữu hạn không chứng minh đúng cho mọi số nguyên và mọi dãy. Chứng minh bất biến và tính dừng ở mục 9 là bằng chứng tổng quát hơn theo tiền điều kiện đã nêu.

### 13.3. Kiểm thử thuộc tính

Ngoài so sánh với một kết quả cho sẵn, có thể kiểm tra các **thuộc tính bắt buộc**:

1. Kết quả i nằm trong khoảng \(0\leq i\leq n\).
2. Mọi phần tử trước i đều nhỏ hơn x.
3. Mọi phần tử từ i đến cuối đều không nhỏ hơn x.
4. Khi tăng x mà giữ nguyên A, lower bound **không thể dịch sang trái**.
5. Khi A không thay đổi, lặp lại phép tìm trả cùng kết quả.
6. Với mọi phần tử bằng x, kết quả phải là vị trí **đầu tiên** trong dãy.

Ví dụ kiểm tra hai điều kiện chính bằng Python:

~~~python
def check_lower_bound_properties(a: list[int], x: int) -> None:
    i = lower_bound(a, x)
    assert 0 <= i <= len(a)
    assert all(value < x for value in a[:i])
    assert all(value >= x for value in a[i:])


check_lower_bound_properties([1, 2, 2, 2, 5], 2)
check_lower_bound_properties([1, 2, 2, 2, 5], 4)
check_lower_bound_properties([], 4)
~~~

Trong kiểm thử sinh dữ liệu tự động, cần **sinh dãy đã sắp xếp**, không phát sinh dãy tùy ý rồi coi kết quả tìm kiếm nhị phân là một lỗi khi nó không đúng. Nếu muốn kiểm tra hành vi của đầu vào sai tiền điều kiện, phải định nghĩa chính sách riêng (từ chối, kiểm tra rồi sắp xếp, hoặc không bảo đảm kết quả).

### 13.4. Dùng vết để tìm nguyên nhân sai lệch

Khi hai bản hiện thực cho kết quả khác nhau, ghi lần lượt các bộ:

~~~text
(iteration, lo_before, hi_before, mid, a_mid,
 branch, lo_after, hi_after)
~~~

Đối chiếu tại **cùng mỗi lần lặp**, thay vì so sánh từng lệnh máy. Nếu một bản đi nhánh khác ở lần lặp thứ hai, cần kiểm tra cách tính mid, phép so sánh và quy tắc cập nhật. Nếu bản hiện thực đúng với số nhỏ nhưng sai ở dữ liệu lớn, cần xem xét tràn số, ép kiểu, chỉ số và cấu trúc dữ liệu.

Trên hệ thống sản xuất, nên tránh ghi dữ liệu nhạy cảm trực tiếp vào log. Có thể sử dụng định danh truy vết, giá trị thống kê hoặc dữ liệu đã được bảo vệ theo chính sách ứng dụng.

## 14. Quy trình chuyển thuật toán từ mô hình này sang mô hình khác

Quá trình chuyển thể nên thực hiện theo thứ tự, thay vì bắt đầu bằng việc đổi từng từ khóa:

**Bước 1 — Chốt đặc tả độc lập với ngôn ngữ.** Viết miền đầu vào, đầu ra, điều kiện biên, quy tắc khi không có kết quả và yêu cầu tác dụng phụ. Ví dụ lower bound trả chỉ số từ 0 đến n, không trả -1.

**Bước 2 — Viết giả mã ngắn gọn.** Xác định các biến trạng thái, điều kiện dừng và từng nhánh. Nếu biểu thức “giữ nửa bên trái” còn mơ hồ, làm rõ bằng chỉ số và khoảng mở/đóng.

**Bước 3 — Chọn biểu diễn khác phù hợp mục đích.** Lưu đồ giúp trao đổi luồng điều khiển; hệ chuyển trạng thái phù hợp phân tích bước; phương trình truy hồi thuận tiện cho đệ quy; code là nơi xem xét runtime.

**Bước 4 — Chứng minh trên mô hình trừu tượng.** Đặt bất biến, chứng minh khởi tạo–bảo toàn–kết thúc và hàm giảm. Với những bài toán có nhiều bước đúng khác nhau, xác định rõ tính phi tất định và yêu cầu cho mọi vết.

**Bước 5 — Chọn kiểu dữ liệu có đủ miền giá trị.** Kiểm tra số nguyên âm, phép chia nguyên, modulo, NaN, overflow, độ dài mảng và kiểu so sánh. Không giả định mọi ngôn ngữ thực hiện một toán tử theo cùng quy ước.

**Bước 6 — Ánh xạ từng thao tác quan trọng.** Lo, hi, mid, phép so sánh và hai phép cập nhật trong code phải tương ứng với giả mã. Có thể thêm kiểm tra đầu vào mà không đổi kết quả với đầu vào hợp lệ, nhưng phải ghi rõ hợp đồng API mới.

**Bước 7 — Kiểm thử chung và phản ví dụ.** Dùng ca rỗng, một phần tử, tất cả trùng nhau, trước/sau miền, số âm, và dữ liệu lớn. So sánh cả kết quả và vết khi cần.

**Bước 8 — Đánh giá lại tài nguyên trong môi trường mới.** Đệ quy có stack; C++ có kiểu số cố định; JavaScript có Number; dữ liệu trên DB có chi phí I/O; quá trình biên dịch và chạy trên hệ điều hành cũng ảnh hưởng hiệu năng.

**Bước 9 — Ghi lại điều gì được bảo toàn.** Tách ba kết luận: cùng kết quả với đầu vào hợp lệ; cùng quy trình ở mức trừu tượng; hiệu năng đã đo trong điều kiện nêu rõ. Không suy ra kết luận thứ ba từ hai kết luận đầu.

## 15. Các hiểu nhầm và lỗi dịch thuật toán thường gặp

| Hiểu nhầm | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| Cùng tên hàm là cùng thuật toán | Tên không quyết định điều kiện và kết quả | Đọc đặc tả, bất biến và quy tắc |
| Cùng kết quả ở một ví dụ là tương đương | Bỏ sót đầu vào biên và nhánh khác | Dùng kiểm thử đa dạng và chứng minh |
| Dịch phép chia nguyên bằng toán tử / ở mọi ngôn ngữ | Nhiều ngôn ngữ cho kết quả dấu phẩy động | Dùng phép lấy phần nguyên đúng quy ước |
| Thấy phần tử bằng mục tiêu thì trả ngay | Không trả vị trí đầu tiên khi có phần tử trùng | Giữ nhánh hi=mid với lower bound |
| Chuyển while sang đệ quy không đổi chi phí bộ nhớ | Đệ quy giữ lời gọi trong call stack | Tính thêm không gian stack |
| Big-O giống nhau nghĩa là tốc độ thực tế như nhau | Khác hằng số, cache, runtime, I/O, biểu diễn | Đo hiệu năng trong môi trường mục tiêu |
| Chạy được trên một máy nghĩa là đúng ở mọi nền tảng | Khác kiểu số, compiler, thư viện và quyền | Ghi rõ và kiểm tra môi trường |
| Đầu vào không hợp lệ là “lỗi thuật toán” | Có thể vi phạm tiền điều kiện đã công bố | Phân biệt lỗi gọi API, lỗi dữ liệu và lỗi thuật toán |
| SQL có MIN nên chắc chắn chạy tìm kiếm nhị phân | SQL khai báo kết quả, DB tự chọn kế hoạch | Xem kế hoạch thực thi và chỉ mục thực tế |
| Nhiều bản code cùng sai một chỗ là bằng chứng đúng | Kiểm thử chéo có thể chia sẻ cùng giả định sai | Dùng oracle độc lập và bất biến toán học |

## 16. Bài tập tự luyện có gợi ý

### Bài tập 1 — Đọc một bản hiện thực khác

Cho đoạn mã:

~~~python
def search(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid
    return lo
~~~

**Câu hỏi:** Nó có phải lower bound ở bài này không? Nếu không, hãy nêu đặc tả mà nó thực hiện và đưa một ví dụ phân biệt.

**Gợi ý:** Đây là **upper bound** trong điều kiện dãy được sắp xếp không giảm: chỉ số đầu tiên có phần tử **lớn hơn** x, hoặc n. Với A=[2,4,4,7], x=4, lower bound là 1 còn đoạn mã này trả 3. Việc đổi từ dấu < sang <= đã thay hậu điều kiện của thuật toán.

### Bài tập 2 — Chứng minh dừng

Một người viết bản lặp với hai nhánh: nếu a[mid] < x thì lo=mid, ngược lại hi=mid. Hãy tìm ví dụ khiến nó không kết thúc.

**Gợi ý:** A=[2], x=3, ban đầu lo=0,hi=1,mid=0. Vì 2<3, lo vẫn bằng 0, không có tiến triển. Hàm biến thiên hi-lo không giảm. Phải đổi thành lo=mid+1.

### Bài tập 3 — So sánh ba bản Python

Có ba cách: quét tuyến tính, tìm kiếm nhị phân lặp và tìm kiếm nhị phân đệ quy. Hãy điền độ phức tạp thời gian/bộ nhớ phụ trên mảng truy cập ngẫu nhiên và cho biết trường hợp nào có lợi thế trong thực tế.

**Gợi ý:** Quét tuyến tính \(O(n)\)/\(O(1)\); nhị phân lặp \(O(\log(n+1))\)/\(O(1)\); nhị phân đệ quy \(O(\log(n+1))\)/\(O(\log(n+1))\) stack. Với dữ liệu nhỏ, quét có thể đơn giản và đủ nhanh; dữ liệu lớn đã sắp xếp và nhiều truy vấn thường có lợi từ tìm kiếm nhị phân. Không đoán thời gian thực tế chỉ từ Big-O.

### Bài tập 4 — Tính một vết chuyển

Với A=[1,3,3,6,9] và x=4, hãy liệt kê các cặp (lo,hi) sau mỗi bước trong mô hình mục 8.

**Đáp án:** Bắt đầu (0,5), mid=2, a[2]=3<4 nên (3,5); mid=4, a[4]=9>=4 nên (3,4); mid=3, a[3]=6>=4 nên (3,3). Trả 3.

### Bài tập 5 — ƯCLN và điều kiện biên

Viết bản đệ quy của thuật toán Euclid trên hai số nguyên không âm, không đồng thời bằng 0. Liệt kê vết của (1071,462) và giải thích vì sao thuật toán dừng.

**Đáp án:** (1071,462) → (462,147) → (147,21) → (21,0), trả 21. Mỗi phần dư mới nhỏ hơn số chia dương trước đó; thành phần thứ hai là số nguyên không âm giảm nghiêm ngặt.

### Bài tập 6 — Lựa chọn biểu diễn

Một nhóm phát triển cần: (a) giải thích ý tưởng cho người mới học, (b) chứng minh vòng lặp không vượt chỉ số mảng, (c) kiểm thử sự khác nhau giữa Python và JavaScript, (d) truy vấn vị trí theo thứ tự trên bảng dữ liệu.

**Gợi ý:** (a) dùng lời và lưu đồ; (b) dùng giả mã, bất biến, hệ chuyển; (c) dùng bộ kiểm thử chung và các giới hạn kiểu số; (d) dùng SQL hoặc thuật toán qua chỉ mục thích hợp. Mỗi công cụ giúp giải một câu hỏi khác nhau, không nhất thiết là các hiện thực có cùng phương pháp tính toán.

## 17. Tổng kết

**Thuật toán là ý tưởng và quy tắc giải bài toán; ngôn ngữ lập trình chỉ là một cách diễn đạt và hiện thực các quy tắc ấy.** Muốn chuyển cùng một thuật toán qua giả mã, lưu đồ, ngôn ngữ lập trình và hệ chuyển trạng thái, phải thống nhất tiền điều kiện, hậu điều kiện, trạng thái, nhánh rẽ, trường hợp biên và tính dừng.

Tìm kiếm nhị phân lower bound cho thấy chỉ một dấu so sánh có thể biến thuật toán tìm vị trí đầu tiên \(\geq x\) thành thuật toán tìm vị trí đầu tiên \(>x\). Thuật toán Euclid cho thấy một quy tắc biến đổi cặp số có thể viết bằng vòng lặp, đệ quy hay hệ chuyển mà vẫn giữ bất biến toán học. Còn cách biểu diễn bằng SQL minh họa một giới hạn quan trọng: **cùng kết quả không đồng nghĩa cùng thuật toán thực thi**.

Trong thực tế, phép kiểm tra đúng đắn phải đi cùng đánh giá mô hình dữ liệu, kiểu số, bộ nhớ, runtime, hệ điều hành và chi phí truy cập dữ liệu. Tư duy này giúp người học đọc thuật toán vượt ra ngoài một ngôn ngữ cụ thể, phân biệt sự đúng đắn với hiệu năng và chuyển thiết kế từ mô hình trừu tượng sang chương trình có thể kiểm chứng.