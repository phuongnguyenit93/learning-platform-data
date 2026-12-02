# Lần vết thuật toán bằng tay và tìm trường hợp biên trước khi viết mã

Một thuật toán có thể trông hợp lý khi đọc từ trên xuống nhưng vẫn sai khi danh sách rỗng, khi phần tử nằm cuối danh sách hoặc khi điều kiện lặp chỉ lệch một đơn vị. **Lần vết bằng tay** (manual tracing) là cách mô phỏng từng phép gán, phép so sánh và bước chuyển trạng thái trên dữ liệu nhỏ. **Tìm trường hợp biên** (edge-case analysis) là cách chủ động chọn những đầu vào dễ làm lộ giả định sai trước khi viết chương trình.

Trong phần **Thực hành nền tảng** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, hai kỹ năng này kết nối tư duy thuật toán với cách máy tính thật sự thực thi chương trình: biến giữ trạng thái, biểu thức điều kiện quyết định nhánh chạy, chỉ số xác định vị trí dữ liệu và vòng lặp chỉ dừng khi điều kiện dừng được thỏa mãn. Chúng cũng giúp thiết kế kiểm thử cho mã xử lý tệp, tìm kiếm dữ liệu, truy vấn kết quả đã sắp xếp hoặc tính toán số liệu.

## 1. Mục tiêu và quy ước

Sau bài này, bạn có thể:

- Diễn giải thuật toán thành **đầu vào, điều kiện tiên quyết, trạng thái, quy tắc cập nhật, điều kiện dừng và đầu ra**.
- Lập bảng lần vết chính xác từng vòng lặp, kể cả nhánh không được chạy và lệnh trả kết quả sớm.
- Giải thích một **bất biến vòng lặp** (loop invariant) đơn giản và kiểm tra thuật toán có tiến đến điểm dừng hay không.
- Tự tạo trường hợp biên cho kích thước dữ liệu, vị trí phần tử, giá trị đặc biệt, điều kiện so sánh và giới hạn chỉ số.
- Viết một bộ kiểm thử nhỏ có kết quả mong đợi xác định **từ yêu cầu bài toán**, trước khi chạy mã.

Các ví dụ sử dụng mảng A có độ dài n; chỉ số bắt đầu từ **0**. Nếu n > 0 thì chỉ số hợp lệ là 0, 1, ..., n − 1. Ký hiệu **[lo, hi)** là khoảng chứa lo nhưng **không chứa** hi; độ dài khoảng bằng hi − lo. Phép **//** lấy phần nguyên của phép chia. Các thuật toán trước tiên được mô tả bằng mã giả; ở phần sau có mã Python tương ứng.

## 2. Lập “hợp đồng” cho thuật toán trước khi lần vết

Xét yêu cầu: *Tìm vị trí xuất hiện đầu tiên của x trong mảng A; nếu không có x, trả về −1.*

| Thành phần | Câu trả lời cần xác định |
|---|---|
| Đầu vào | Mảng A và giá trị x cần tìm |
| Điều kiện tiên quyết | Có thể so sánh từng phần tử của A với x; **không yêu cầu** A đã sắp xếp |
| Đầu ra | Chỉ số nhỏ nhất i sao cho A[i] = x, hoặc −1 nếu không tồn tại |
| Trạng thái thay đổi | Chỉ số i của phần tử đang xét |
| Điều kiện kết thúc | Tìm thấy x hoặc đã kiểm tra hết n phần tử |
| Trường hợp đặc biệt | A rỗng trả về −1; có nhiều x phải trả về vị trí **đầu tiên** |

Hợp đồng này quan trọng vì thuật toán trả về một vị trí bất kỳ của x có thể vẫn “tìm thấy x” nhưng **không đáp ứng** yêu cầu vị trí đầu tiên. Tương tự, trả về 0 khi không tìm thấy x là sai vì 0 là một chỉ số hợp lệ.

Để lần vết, thực hiện theo nhịp sau:

1. Ghi **trạng thái ban đầu**: giá trị mọi biến sẽ thay đổi, giá trị đầu vào và phạm vi chỉ số hợp lệ.
2. Đọc đúng **điều kiện** của vòng lặp hoặc nhánh; nếu điều kiện sai, không giả vờ thực hiện thân lặp.
3. Với mỗi vòng, ghi **trạng thái trước**, phép so sánh, nhánh được chọn và **trạng thái sau**. Đặc biệt ghi rõ có lệnh trả kết quả hoặc phát sinh lỗi truy cập hay không.
4. Khi dừng, kiểm tra giá trị trả về có đúng hợp đồng, đồng thời giải thích **vì sao** điều kiện dừng được kích hoạt.
5. Lặp lại với dữ liệu cố ý khác nhau: rỗng, một phần tử, giá trị ở đầu/cuối, không có kết quả, dữ liệu trùng.

Không được âm thầm sửa mã trong lúc lần vết. Nếu phát hiện lỗi, ghi lại vết gây lỗi trước, sau đó mới đề xuất bản sửa; như vậy bạn xác định được chính xác nguyên nhân.

## 3. Ví dụ 1 — Tìm kiếm tuần tự: lệnh trả về sớm

Mã giả:

~~~text
search_first(A, x):
    for i = 0, 1, ..., len(A) - 1:
        if A[i] == x:
            return i
    return -1
~~~

Chọn A = [8, 3, 3, 10], x = 3. Khi vòng lặp bắt đầu, i = 0. Mỗi dòng trong bảng ứng với **một lần xét phần tử**, không phải một dòng mã.

| Bước | i | A[i] | A[i] == 3? | Hành động |
|---|---:|---:|---|---|
| 1 | 0 | 8 | Sai | Chuyển sang i = 1 |
| 2 | 1 | 3 | Đúng | Trả về **1**, kết thúc |

Không có bước i = 2, dù A[2] cũng bằng 3: lệnh **return** kết thúc hàm ngay lập tức. Đây là chi tiết quyết định tính “đầu tiên” của kết quả.

**Bất biến cần giữ:** trước khi xét phần tử ở chỉ số i, tất cả chỉ số nhỏ hơn i đã được kiểm tra và đều không chứa x. Khi gặp A[i] = x, i vì thế là chỉ số khớp nhỏ nhất. Nếu vòng lặp kết thúc mà chưa trả về, không phần tử nào khớp và −1 là đúng.

Tiếp tục lần vết với A = [8, 3, 3, 10], x = 5: bốn phép so sánh đều sai; vòng lặp kết thúc rồi mới chạy lệnh return −1. Với A = [], n = 0 nên thân vòng lặp **không chạy lần nào**, hàm trả về −1 mà không truy cập A[0].

Mỗi phần tử chỉ được xét tối đa một lần nên thời gian trường hợp xấu nhất là **O(n)**, bộ nhớ phụ là **O(1)**. Độ phức tạp này không cho biết có lỗi biên hay không; bảng lần vết giúp kiểm tra hành vi của từng lần thực thi.

## 4. Ví dụ 2 — Tích lũy kết quả qua nhiều vòng lặp

Không phải thuật toán nào cũng dừng ngay khi tìm thấy phần tử. Hãy tính tổng các số nguyên **dương và chẵn** trong A:

~~~text
sum_positive_even(A):
    total = 0
    for value in A:
        if value > 0 AND value % 2 == 0:
            total = total + value
    return total
~~~

Với A = [−2, 0, 4, 7, 6], cả hai điều kiện đều phải đúng. Hãy ghi giá trị total **trước và sau** từng vòng:

| Bước | value | value > 0? | Chẵn? | total trước | total sau |
|---|---:|---|---|---:|---:|
| Khởi tạo | — | — | — | — | 0 |
| 1 | −2 | Sai | Có | 0 | 0 |
| 2 | 0 | Sai | Có | 0 | 0 |
| 3 | 4 | Đúng | Có | 0 | 4 |
| 4 | 7 | Đúng | Không | 4 | 4 |
| 5 | 6 | Đúng | Có | 4 | **10** |

Kết quả là 10. Số 0 là số chẵn nhưng **không dương**, và −2 cũng chẵn nhưng không dương. Nếu đổi điều kiện thành **OR**, kết quả sẽ sai theo hợp đồng.

**Bất biến:** sau khi xử lý k phần tử đầu, total bằng tổng chính xác các số dương chẵn trong A[0:k]. Ban đầu k = 0 và tổng của tập rỗng là 0. Mỗi bước chỉ cộng phần tử khi phần tử thỏa cả hai điều kiện nên bất biến tiếp tục đúng. Khi k = n, bất biến chính là điều cần tính.

Các đầu vào cần thử ngay: A = [] cho 0; A = [0] cho 0; A = [−4, −2] cho 0; A = [2] cho 2; A = [1, 3, 5] cho 0. Những ví dụ này phân biệt rõ “chẵn” với “dương chẵn”, đồng thời kiểm tra việc khởi tạo giá trị tích lũy.

## 5. Ví dụ 3 — Tìm kiếm nhị phân: khoảng nửa mở và trùng lặp

Giả sử A **đã được sắp xếp tăng dần** và có thể chứa các giá trị bằng nhau. Ta vẫn muốn tìm **vị trí đầu tiên** có giá trị x. Để xử lý phần tử trùng nhau, dùng cách tìm vị trí đầu tiên có giá trị **lớn hơn hoặc bằng x**, rồi kiểm tra có thực sự bằng x không.

~~~text
first_index_sorted(A, x):
    lo = 0
    hi = len(A)                # hi không thuộc khoảng đang xét

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(A) AND A[lo] == x:
        return lo
    return -1
~~~

Lưu ý rằng **hi bắt đầu bằng n**, không phải n − 1. Trong khi chạy, chỉ truy cập A[mid] với lo ≤ mid < hi ≤ n; không truy cập A[hi]. Cách tính trung điểm lo + (hi − lo) // 2 còn tránh phép cộng lo + hi quá lớn trong ngôn ngữ dùng số nguyên có giới hạn cố định.

Lần vết A = [1, 3, 3, 6, 9, 12], x = 3. Giá trị lo, hi ở hai cột đầu là **trước khi cập nhật**; hai cột cuối là **sau khi cập nhật**.

| Vòng | lo | hi | mid | A[mid] | So với x = 3 | lo mới | hi mới |
|---|---:|---:|---:|---:|---|---:|---:|
| 1 | 0 | 6 | 3 | 6 | 6 ≥ 3 ⇒ hi = mid | 0 | 3 |
| 2 | 0 | 3 | 1 | 3 | 3 ≥ 3 ⇒ hi = mid | 0 | 1 |
| 3 | 0 | 1 | 0 | 1 | 1 < 3 ⇒ lo = mid + 1 | 1 | 1 |

Lúc này lo = hi = 1 nên vòng lặp dừng. Vì A[1] = 3, hàm trả về **1**. Nếu chỉ dừng khi thấy A[mid] = x ở vòng 2 thì tình cờ tìm được 1 ở ví dụ này; với mảng trùng lặp dài hơn, cách dừng đó không bảo đảm tìm được **vị trí đầu tiên**. Nhánh hi = mid giữ lại chính mid để tiếp tục tìm ở phía trái.

Có thể diễn đạt bất biến như sau: **mọi vị trí trước lo chứa giá trị nhỏ hơn x, và mọi vị trí từ hi trở đi chứa giá trị lớn hơn hoặc bằng x**. Khoảng [lo, hi) vẫn chứa những vị trí chưa được phân loại. Ban đầu chưa loại vị trí nào. Vì A tăng dần, một lần so sánh A[mid] đủ để loại cả nửa khoảng tương ứng mà không bỏ sót vị trí đầu tiên có thể đạt A[i] ≥ x.

**Vì sao chắc chắn dừng?** Khi lo < hi, mid luôn nằm trong [lo, hi). Nếu A[mid] < x thì lo tăng ít nhất 1; ngược lại hi giảm ít nhất 1. Độ dài hi − lo vì vậy **giảm nghiêm ngặt** sau mỗi vòng và không thể âm. Khi hai biên gặp nhau, lo chính là vị trí đầu tiên có A[i] ≥ x, hoặc bằng n nếu mọi giá trị đều nhỏ hơn x.

Bước kiểm tra cuối **lo < len(A)** không được bỏ: nếu x lớn hơn mọi phần tử, lo sẽ bằng n, mà A[n] nằm ngoài mảng. Nếu A rỗng, lo = hi = 0, vòng lặp không chạy và kết quả là −1.

| A | x | Kết quả mong đợi | Lý do kiểm tra |
|---|---:|---:|---|
| [] | 3 | −1 | Mảng rỗng |
| [3] | 3 | 0 | Một phần tử, tìm thấy |
| [3] | 2 | −1 | Một phần tử, không tìm thấy |
| [1, 3, 3, 6, 9, 12] | 3 | 1 | Giá trị xuất hiện nhiều lần |
| [1, 3, 3, 6, 9, 12] | 4 | −1 | Giá trị nằm giữa hai phần tử nhưng không tồn tại |
| [1, 3, 3, 6, 9, 12] | 12 | 5 | Giá trị ở cuối mảng |
| [1, 3, 3, 6, 9, 12] | 100 | −1 | lo cuối cùng bằng n |

Tìm kiếm nhị phân chạy **O(log n)** thời gian và dùng **O(1)** bộ nhớ phụ. **Điều kiện tiên quyết A tăng dần là bắt buộc**: nếu A chưa sắp xếp, việc loại nửa khoảng là không hợp lệ. Đầu vào chưa sắp xếp cần được xử lý theo yêu cầu hệ thống (ví dụ từ chối, sắp xếp bản sao hoặc chuyển sang tìm kiếm tuần tự), chứ không thể coi là một kết quả kiểm thử bình thường của thuật toán nhị phân trên dữ liệu hợp lệ.

## 6. Bắt lỗi sai một đơn vị bằng đầu vào nhỏ nhất

Một bài toán khác: *Có hai phần tử kề nhau bằng nhau trong A hay không?* Mã giả sau có lỗi:

~~~text
has_adjacent_equal_bug(A):
    for i = 0, 1, ..., len(A) - 1:
        if A[i] == A[i + 1]:
            return true
    return false
~~~

Hãy lần vết với A = [5]. Vì n = 1, vòng đầu có i = 0; biểu thức cần A[0] và **A[1]**. Nhưng chỉ số hợp lệ duy nhất là 0. Thuật toán **lỗi truy cập ngoài phạm vi** trước khi kịp trả về false. Với A = [2, 3], vòng đầu so sánh hai phần tử khác nhau; đến vòng i = 1, thuật toán lại truy cập A[2] và lỗi.

Cặp kề nhau cuối cùng trong một mảng n phần tử có chỉ số **n − 2 và n − 1**. Vì vậy chỉ số bắt đầu cặp phải thỏa i + 1 < n, tương đương i < n − 1:

~~~text
has_adjacent_equal(A):
    for i = 0, 1, ..., len(A) - 2:
        if A[i] == A[i + 1]:
            return true
    return false
~~~

Nếu n < 2 thì dãy chỉ số lặp là rỗng, kết quả false. Với [2, 3], chỉ có i = 0 và kết quả false; với [2, 2], phép so sánh đầu tiên trả về true. Trong Python, vòng tương đương là **for i in range(len(A) - 1)**: cận trên của range không được lấy.

Bài học ở đây là một **trường hợp biên tốt phải kích hoạt biểu thức đáng ngờ**. Mảng nhiều phần tử có cặp trùng ở đầu có thể trả về true sớm, che mất lỗi A[i + 1]. Mảng một phần tử hoặc hai phần tử khác nhau phơi bày lỗi ngay lập tức.

## 7. Tìm trường hợp biên có hệ thống

Không cần nghĩ ra những mảng ngẫu nhiên thật dài. Trước tiên hãy nhìn **điều kiện rẽ nhánh, cận vòng lặp, phép gán và điều kiện tiên quyết**, rồi chọn một đầu vào ở mỗi phía của ranh giới.

| Ranh giới cần kiểm tra | Dữ liệu đại diện | Câu hỏi phải trả lời |
|---|---|---|
| Kích thước | n = 0, 1, 2, nhiều phần tử | Có đọc phần tử đầu/cuối khi mảng rỗng không? Vòng lặp có ít nhất một bước không? |
| Vị trí kết quả | Đầu, giữa, cuối, không tồn tại | Có bỏ sót phần tử đầu/cuối? Có trả về sai giá trị mặc định? |
| Tính duy nhất | Không có, một, nhiều giá trị khớp; toàn giá trị giống nhau | Cần phần tử đầu tiên, cuối cùng hay bất kỳ? |
| Giá trị so sánh | Nhỏ hơn, bằng, lớn hơn ngưỡng | Có nhầm < với ≤, > với ≥ hay AND với OR? |
| Giá trị đặc biệt | 0, âm, dương; min/max nếu miền dữ liệu có giới hạn | Khởi tạo biến tích lũy có làm sai kết quả? Có chia cho 0? |
| Trạng thái vòng lặp | Không chạy vòng nào, chạy đúng một vòng, nhiều vòng | Điều kiện dừng có bảo đảm tiến triển? |
| Ràng buộc đầu vào | Hợp lệ sát ranh giới, không hợp lệ | Thuật toán dựa vào giả định nào: mảng đã sắp xếp, chỉ toàn số nguyên, dữ liệu không rỗng...? |
| Giới hạn biểu diễn | Chỉ số lớn, tổng lớn trong kiểu số nguyên cố định | Có tràn số hoặc mất chính xác theo ngôn ngữ đang dùng không? |

**Phân biệt ba loại đầu vào:**

- **Trường hợp thông thường hợp lệ:** ví dụ tìm 3 trong [1, 3, 6].
- **Trường hợp biên vẫn hợp lệ:** ví dụ tìm 3 trong [], [3], hoặc [3, 3] khi hợp đồng cho phép mảng rỗng và phần tử trùng.
- **Đầu vào vi phạm điều kiện tiên quyết:** ví dụ dùng tìm kiếm nhị phân trên [6, 1, 3]. Cần xác định chính sách xử lý riêng; không được âm thầm kỳ vọng thuật toán bảo đảm kết quả đúng.

Một cách chọn nhanh các ca thử là **phân lớp tương đương**: đầu vào trong cùng một lớp dự kiến có hành vi giống nhau, còn giá trị sát ranh giới giữa các lớp dễ bộc lộ lỗi. Với điều kiện value > 0, hãy thử −1, 0, 1. Với chỉ số i + 1 < n, hãy thử n = 0, 1, 2. Với điều kiện A[mid] < x, hãy thử A[mid] nhỏ hơn, bằng và lớn hơn x.

Khi chọn trường hợp biên, ghi **kết quả mong đợi trước khi chạy mã**. Nếu kết quả mong đợi chỉ được chép lại từ chương trình đang kiểm thử thì một lỗi trong chương trình có thể trở thành “đáp án đúng” giả.

## 8. Quy trình thực hành trước khi viết mã

Một quy trình ngắn có thể áp dụng cho bài luyện tập, bài phỏng vấn hoặc tính năng thật:

1. **Đặc tả:** ghi rõ đầu vào, đầu ra, chỉ số, định dạng, dữ liệu hợp lệ và ý nghĩa của trường hợp “không tìm thấy”.
2. **Chọn dữ liệu nhỏ:** ít phần tử nhưng đủ để mọi nhánh quan trọng xảy ra; viết đáp án mong đợi từ đặc tả.
3. **Lần vết:** lập bảng trạng thái trước/sau mỗi vòng, ghi rõ phép so sánh, nhánh, giá trị trả về hoặc lỗi.
4. **Kiểm tra bất biến và điều kiện dừng:** sau mỗi bước, thông tin nào vẫn đúng? Có đại lượng nào giảm hoặc tăng về phía điểm dừng?
5. **Tạo ma trận trường hợp biên:** rỗng, một phần tử, hai phần tử, trùng, không tìm thấy, đầu/cuối, ngưỡng bằng nhau; bổ sung ca theo điều kiện tiên quyết cụ thể.
6. **Viết mã và kiểm thử:** hiện thực đúng mã giả đã phân tích; đối chiếu đầu ra thực tế với đáp án dự kiến. Nếu khác nhau, tái hiện trường hợp bằng bảng lần vết để tìm bước đầu tiên lệch.

Để minh họa phần cuối, đây là phiên bản Python của tìm kiếm nhị phân ở mục 5, kèm một bộ kiểm thử đơn giản:

~~~python
def first_index_sorted(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(a) and a[lo] == x:
        return lo
    return -1


cases = [
    ([], 3, -1),
    ([3], 3, 0),
    ([3], 2, -1),
    ([1, 3, 3, 6, 9, 12], 3, 1),
    ([1, 3, 3, 6, 9, 12], 4, -1),
    ([1, 3, 3, 6, 9, 12], 12, 5),
    ([1, 3, 3, 6, 9, 12], 100, -1),
]

for a, x, expected in cases:
    actual = first_index_sorted(a, x)
    assert actual == expected, (a, x, expected, actual)
~~~

Chạy hết các khẳng định mà không có lỗi là bằng chứng tốt cho **những ca đã thử**, nhưng chưa phải chứng minh đúng cho mọi mảng. Lập luận bất biến, điều kiện tiên quyết và tính giảm của hi − lo giải thích vì sao thuật toán có thể tổng quát hóa vượt ra ngoài vài ví dụ.

Trong hệ thống thật, lỗi biên có thể xuất hiện ở lớp khác: dữ liệu từ cơ sở dữ liệu không có thứ tự như giả định, dữ liệu đầu vào dùng số thực thay cho số nguyên, hoặc kiểu số nguyên cố định không chứa nổi kết quả cộng. Đặc tả và kiểm thử cần nhất quán với cách dữ liệu được biểu diễn, kiểm tra và truyền giữa các thành phần của chương trình.

## 9. Bài tập tự luyện

**Bài 1 — Theo dõi bộ đếm.** Cho mã giả đếm số lần dãy giảm giữa hai phần tử kề nhau:

~~~text
count_drops(A):
    count = 0
    for i = 1, 2, ..., len(A) - 1:
        if A[i] < A[i - 1]:
            count = count + 1
    return count
~~~

Hãy lập bảng i, A[i − 1], A[i], điều kiện và count sau vòng, với A = [5, 4, 4, 1]. Dự đoán kết quả cho A = [] và A = [7]. Vì sao vòng lặp bắt đầu từ i = 1?

**Bài 2 — Phân biệt kết quả cuối và kết quả đầu.** Xét mã giả:

~~~text
find_index(A, x):
    result = -1
    for i = 0, 1, ..., len(A) - 1:
        if A[i] == x:
            result = i
    return result
~~~

Với A = [4, 2, 4, 4] và x = 4, hãy ghi result sau từng vòng. Thuật toán có thỏa yêu cầu “vị trí đầu tiên” hay không? Đề xuất thay đổi nhỏ nhất để thỏa yêu cầu.

**Bài 3 — Lần vết giá trị không tồn tại.** Với A = [1, 3, 3, 6, 9, 12], x = 4, hãy lần vết từng cặp (lo, hi) của first_index_sorted và giải thích tại sao không được trả về lo dù vị trí đó là vị trí chèn hợp lệ.

**Bài 4 — Sửa lỗi khởi tạo.** Đặc tả: trả về phần tử lớn nhất của A; nếu A rỗng, trả về None. Mã giả lỗi:

~~~text
maximum_bug(A):
    best = 0
    for value in A:
        if value > best:
            best = value
    return best
~~~

Chọn đầu vào nhỏ nhất làm lộ lỗi. Sửa mã giả để đúng cả với mảng rỗng và mảng chỉ có số âm. Nêu một bất biến của bản sửa.

### Gợi ý đáp án và cách kiểm chứng

**Bài 1:** Bảng lần vết là:

| i | A[i − 1] | A[i] | A[i] < A[i − 1]? | count sau vòng |
|---|---:|---:|---|---:|
| Khởi tạo | — | — | — | 0 |
| 1 | 5 | 4 | Đúng | 1 |
| 2 | 4 | 4 | Sai | 1 |
| 3 | 4 | 1 | Đúng | **2** |

Kết quả là 2. Hai mảng [] và [7] đều trả về 0 vì không tồn tại cặp kề nhau. Bắt đầu từ i = 1 bảo đảm A[i − 1] là phần tử có chỉ số hợp lệ.

**Bài 2:** result lần lượt là 0, 0, 2, 3; kết quả cuối là **3**, tức vị trí **cuối cùng**, trái với yêu cầu vị trí đầu tiên là 0. Sửa bằng cách **return i ngay khi A[i] == x** và giữ return −1 sau vòng lặp; không cần biến result. Trường hợp A = [] hoặc không có x vẫn trả −1.

**Bài 3:** Các trạng thái sau cập nhật là (0, 3), (2, 3), (3, 3). Khi dừng, lo = 3 nhưng A[3] = 6 ≠ 4; phải trả về **−1**. Giá trị 3 chỉ là vị trí có thể chèn 4 để giữ thứ tự tăng dần.

**Bài 4:** A = [−1] đã làm lộ lỗi vì mã trả 0 trong khi phần tử lớn nhất là −1; A = [] cũng sai vì theo đặc tả phải trả None. Một bản sửa:

~~~text
maximum(A):
    if len(A) == 0:
        return None
    best = A[0]
    for i = 1, 2, ..., len(A) - 1:
        if A[i] > best:
            best = A[i]
    return best
~~~

Bất biến: sau khi duyệt xong k phần tử đầu (k ≥ 1), best là giá trị lớn nhất trong đúng k phần tử đó. Thử thêm [−5, −2, −8] cho kết quả −2 và [7] cho kết quả 7.

## 10. Bảng tự kiểm trước khi chuyển từ giấy sang mã

| Câu hỏi | Dấu hiệu đã kiểm tra |
|---|---|
| Đặc tả đã rõ chưa? | Biết đúng giá trị trả về cho dữ liệu rỗng, có trùng, không tìm thấy |
| Bắt đầu đúng chưa? | Biến tích lũy và hai cận được khởi tạo theo hợp đồng |
| Truy cập an toàn chưa? | Mọi A[i], A[i + 1], A[mid] đều có chỉ số hợp lệ tại lúc thực hiện |
| Cập nhật trạng thái đúng chưa? | Bảng ghi rõ nhánh và giá trị sau từng phép gán |
| Vòng lặp chắc chắn dừng chưa? | Có điều kiện dừng và trạng thái tiến đến điều kiện ấy |
| Trả về đúng lúc chưa? | Không bỏ qua phần tử cần tìm; không tiếp tục sau lệnh return |
| Đã thử biên chưa? | Có n = 0, 1, 2 và các ranh giới do điều kiện của bài tạo ra |
| Kết quả kỳ vọng độc lập chưa? | Đáp án được suy từ yêu cầu, trước khi chạy chương trình |

**Thói quen nên giữ:** mỗi khi gặp vòng lặp mới, hãy chọn một đầu vào nhỏ, ghi từng trạng thái và đặt câu hỏi “trường hợp nào làm điều kiện này vừa đúng hoặc vừa sai?”. Một bảng vài dòng thường tìm ra lỗi chỉ số, lỗi khởi tạo và sai điều kiện dừng sớm hơn nhiều so với việc thử hàng loạt đầu vào không có chủ đích.
