# Hợp đồng của hàm và kết hợp các thành phần đã được kiểm chứng

> **Chương:** Độ đúng chương trình  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Giả sử nhóm A viết hàm **sắp xếp dãy số**, nhóm B viết hàm **tìm kiếm nhị phân**. Cả hai nhóm đều kiểm tra và chứng minh hàm của mình đúng theo một số giả định. Khi ghép lại, hệ thống có chắc chắn đúng không? **Chưa chắc.** Nếu nhóm A trả dãy giảm dần nhưng nhóm B yêu cầu dãy tăng dần, mỗi hàm vẫn có thể đúng theo hợp đồng riêng trong khi tổ hợp thất bại.

Để thiết kế hệ thống đáng tin cậy, ta cần nói rõ mỗi thành phần **đòi hỏi điều gì trước khi chạy**, **bảo đảm điều gì khi hoàn tất**, **được phép thay đổi trạng thái nào** và **xử lý lỗi thế nào**. Các điều kiện này tạo thành **hợp đồng của hàm** (*function contract*). Việc **kết hợp các thành phần đã được kiểm chứng** (*compositional verification*) dựa trên nguyên tắc: bảo đảm của thành phần trước phải đủ để đáp ứng yêu cầu của thành phần sau.

Sau bài này, bạn có thể:

1. Viết hợp đồng của hàm bằng **tiền điều kiện, hậu điều kiện, bất biến và điều kiện hiệu ứng**.
2. Giải thích ký pháp Hoare \(\{P\}\ C\ \{Q\}\) và phân biệt **đúng một phần** với **đúng toàn phần**.
3. Kiểm tra quy tắc ghép hai hàm: **hậu điều kiện của hàm trước kéo theo tiền điều kiện của hàm sau**.
4. Xây dựng một ví dụ mô-đun hoàn chỉnh: **sắp xếp bản sao → tìm vị trí chèn → kiểm tra có phần tử**.
5. Nhận diện hợp đồng bị phá vỡ vì dữ liệu rỗng, kiểu dữ liệu, aliasing, tác dụng phụ hoặc lỗi môi trường.
6. Phân biệt **bằng chứng kiểm chứng** với **kiểm thử**, kiểm tra lúc chạy và niềm tin vào thư viện ngoài.
7. Áp dụng tư duy hợp đồng vào API, hệ điều hành, chương trình đồng thời, mạng và cơ sở dữ liệu.

## 1. Độ đúng chương trình bắt đầu từ một đặc tả rõ ràng

Một hàm tên `search` trả về `2` có đúng không? Muốn biết, ta phải trả lời:

- Đầu vào có phải dãy đã được sắp xếp không?
- Vị trí đánh chỉ số từ 0 hay từ 1?
- Nếu có nhiều phần tử bằng nhau, phải trả vị trí đầu tiên hay bất kỳ vị trí nào?
- Nếu không tìm thấy, phải trả `None`, `-1` hay vị trí chèn?
- Hàm có được thay đổi dãy đầu vào không?

Không có các thông tin ấy, “đúng” chỉ là cảm nhận theo ví dụ, chưa phải một khẳng định có thể kiểm tra hoặc chứng minh.

**Đặc tả** mô tả hành vi mong muốn. **Hợp đồng** xác định phần trách nhiệm tương ứng của **bên gọi** và **bên được gọi**:

| Góc nhìn | Trách nhiệm | Ví dụ |
|---|---|---|
| **Bên gọi** (*caller*) | Chỉ gọi khi tiền điều kiện của hàm được thỏa | Đưa dãy đã sắp xếp không giảm vào tìm kiếm nhị phân |
| **Hàm được gọi** (*callee*) | Khi tiền điều kiện đúng, thực hiện cam kết theo hậu điều kiện | Trả vị trí đầu tiên thỏa `a[i] >= target` |
| **Hai bên** | Thống nhất kiểu dữ liệu, quy tắc lỗi và hiệu ứng phụ | Chỉ số từ 0, không sửa dãy, quy định giá trị khi không tìm thấy |

Một hợp đồng tốt có thể được diễn đạt bằng lời, bảng, kiểm tra kiểu, công thức toán học hoặc ngôn ngữ đặc tả. Không bắt buộc mọi hợp đồng đều phải được viết bằng công cụ chứng minh hình thức.

### 1.1. Ví dụ tối giản: hàm chia hai số

Giả sử hàm `divide(a, b)` làm việc với số thực hữu hạn, \(b\ne0\) và trả \(a/b\). Ta có thể viết:

- **Tiền điều kiện \(P\):** `a`, `b` thuộc miền số thực hữu hạn đã cho phép; \(b\ne0\).
- **Hậu điều kiện \(Q\):** kết quả bằng thương \(a/b\) theo mô hình số học đã chọn.
- **Điều kiện hiệu ứng:** không sửa dữ liệu của bên gọi và không ghi trạng thái bên ngoài.

Nếu dùng số thực dấu phẩy động, câu “kết quả bằng \(a/b\)” cần được diễn giải theo **quy tắc làm tròn của kiểu số và phép chia**, không tùy tiện coi kết quả máy luôn bằng số thực toán học một cách tuyệt đối.

Khi \(b=0\), tiền điều kiện bị vi phạm. Có hai cách thiết kế hợp lệ nhưng **khác hợp đồng**:

1. Bên gọi phải bảo đảm \(b\ne0\); hàm không hứa hành vi nào ngoài miền.
2. Hàm kiểm tra `b == 0` và phát sinh một loại lỗi hoặc trả một kiểu kết quả có thể biểu diễn thất bại.

**Đừng tự suy ra** một hàm bắt buộc báo lỗi cụ thể chỉ vì tiền điều kiện không được thỏa. Cách xử lý lỗi phải được **quy định riêng**.

## 2. Bốn phần quan trọng của hợp đồng hàm

### 2.1. Tiền điều kiện (*precondition*)

Tiền điều kiện \(P\) là phát biểu phải đúng **ngay trước khi gọi hàm** để bảo đảm hành vi đã cam kết được áp dụng.

Ví dụ:

\[
P(a,t):\quad
a\text{ là dãy số nguyên sắp xếp không giảm},\
t\text{ là số nguyên}.
\]

Tiền điều kiện có thể gồm **kiểu**, **miền giá trị**, **quan hệ giữa các tham số**, **trạng thái tài nguyên** và **quyền truy cập**. Một đối tượng có kiểu `list[int]` chưa bảo đảm các phần tử được sắp xếp.

### 2.2. Hậu điều kiện (*postcondition*)

Hậu điều kiện \(Q\) mô tả điều hàm **cam kết khi kết thúc thành công**, miễn là các giả định của hợp đồng được đáp ứng.

Với hàm trả vị trí chèn \(k\):

\[
\begin{aligned}
&0\le k\le |a|,\\
&\forall i<k:\ a_i<t,\\
&\forall i,\ k\le i<|a|:\ a_i\ge t.
\end{aligned}
\]

Đặc tả này mạnh hơn câu “trả một chỉ số hợp lệ”: nó cho phép suy ra vị trí **đầu tiên** có giá trị lớn hơn hoặc bằng `t`, hoặc vị trí cuối mảng nếu không tồn tại.

### 2.3. Bất biến (*invariant*)

**Bất biến vòng lặp** là tính chất được duy trì ở các mốc thực thi nhất định. **Bất biến đối tượng** là tính chất của trạng thái đối tượng ở những ranh giới quan sát hợp lệ; ví dụ `0 <= size <= capacity` của bộ đệm.

Một hậu điều kiện có thể được chứng minh từ bất biến kết hợp với điều kiện dừng. Nhưng **bất biến không phải bản sao của hậu điều kiện**: trong khi tìm kiếm, vị trí trả về chưa xác định, còn khoảng ứng viên và quan hệ của các vùng đã loại vẫn có thể được bảo đảm.

### 2.4. Điều kiện hiệu ứng (*frame condition*) và lỗi

Hợp đồng còn phải nói rõ những gì **được phép** và **không được phép** thay đổi:

- Hàm trả một danh sách **mới** hay sắp xếp **tại chỗ**?
- Có ghi tệp, gửi mạng, thay đổi cơ sở dữ liệu hoặc cập nhật biến dùng chung không?
- Nếu gặp lỗi giữa chừng, dữ liệu của bên gọi còn nguyên hay đã bị sửa một phần?

Trong lập luận về độ đúng chương trình, **frame condition** cho biết phần trạng thái **không bị sửa** hoặc phạm vi hiệu ứng được phép. Nó rất quan trọng khi ghép hai thành phần: kết quả của hàm trước có thể bị phá hủy nếu hàm sau âm thầm thay đổi dữ liệu mà cả hai cùng tham chiếu.

| Phần hợp đồng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tiền điều kiện | Khi nào được gọi? | Dãy không giảm, mục tiêu là số nguyên |
| Hậu điều kiện | Thành công thì nhận được gì? | Chỉ số chèn đầu tiên đúng |
| Bất biến | Trong lúc làm gì phải luôn đúng? | Hai vùng bị loại không chứa vị trí cần tìm |
| Frame condition | Điều gì được phép thay đổi? | Không làm thay đổi dãy đầu vào |
| Hành vi lỗi | Vi phạm/hỏng phụ thuộc thì sao? | Trả lỗi đã định hoặc không có bảo đảm ngoài miền |

## 3. Ký pháp Hoare và quy tắc kết hợp

Trong logic Hoare, ta viết:

\[
\boxed{\{P\}\ C\ \{Q\}}
\]

với \(C\) là đoạn chương trình, \(P\) là tiền điều kiện và \(Q\) là hậu điều kiện.

Theo ngữ nghĩa **đúng một phần** (*partial correctness*), mệnh đề trên nói: nếu \(P\) đúng trước khi thực thi, thì **nếu \(C\) kết thúc bình thường**, \(Q\) phải đúng. Nó **chưa** tự chứng minh rằng \(C\) luôn kết thúc hoặc không phát sinh mọi loại lỗi thực tế.

Muốn khẳng định **đúng toàn phần** (*total correctness*), cần thêm chứng minh tính dừng trong miền tiền điều kiện và làm rõ các kết thúc bất thường nếu chúng thuộc phạm vi.

### 3.1. Quy tắc ghép tuần tự

Nếu:

\[
\{P\}\ C_1\ \{Q\}
\qquad\text{và}\qquad
\{Q\}\ C_2\ \{R\},
\]

thì theo quy tắc ghép tuần tự của logic Hoare:

\[
\boxed{\{P\}\ C_1;C_2\ \{R\}.}
\]

Diễn giải: **thành phần thứ nhất bảo đảm Q; Q chính là điều kiện mà thành phần thứ hai cần; thành phần thứ hai bảo đảm R**.

Trong thực hành, hậu điều kiện \(Q_1\) không cần trùng đúng từng chữ với tiền điều kiện \(P_2\). Điều kiện cần là:

\[
\boxed{Q_1\Longrightarrow P_2.}
\]

Ví dụ, nếu `C1` bảo đảm “mảng được sắp xếp không giảm **và** giữ nguyên số lần xuất hiện của từng giá trị”, còn `C2` chỉ yêu cầu “mảng được sắp xếp không giảm”, thì bảo đảm của `C1` **mạnh hơn** điều `C2` cần. Ghép được.

Ngược lại, nếu `C1` chỉ bảo đảm “mảng chứa số nguyên”, còn `C2` yêu cầu “mảng chứa số nguyên **đã sắp xếp**”, thì ta chưa đủ căn cứ ghép.

### 3.2. Quy tắc hệ quả (*consequence rule*)

Giả sử đã có:

\[
\{P\}\ C\ \{Q\}.
\]

Ta có thể sử dụng nó với tiền điều kiện **mạnh hơn** \(P'\), khi \(P'\Rightarrow P\), và kết luận hậu điều kiện **yếu hơn** \(Q'\), khi \(Q\Rightarrow Q'\):

\[
\frac{P'\Rightarrow P
\qquad \{P\}\ C\ \{Q\}
\qquad Q\Rightarrow Q'}
{\{P'\}\ C\ \{Q'\}}.
\]

Ví dụ: một hàm đúng với **mọi** danh sách số nguyên có thể được gọi trên danh sách số nguyên **không rỗng**, vì trường hợp không rỗng là tập con của miền đã cho. Nếu hàm bảo đảm trả **chỉ số đầu tiên**, bên gọi có thể chỉ cần kết luận yếu hơn rằng kết quả là **một chỉ số hợp lệ**.

**Cần phân biệt hướng suy luận:** bên gọi có thể áp đặt điều kiện đầu vào mạnh hơn, nhưng không thể tự bỏ qua một yêu cầu mà hàm đang cần; bên gọi có thể sử dụng ít thông tin hơn điều hàm bảo đảm, nhưng không tự suy ra cam kết mạnh hơn.

## 4. Thiết kế một luồng gồm ba thành phần

Ta xây dựng chức năng:

> Nhận danh sách số nguyên bất kỳ và một số nguyên `target`. Tạo **bản sao đã sắp xếp không giảm** của danh sách, rồi xác định **vị trí xuất hiện đầu tiên của target trong bản sao**. Nếu không có target, trả vị trí `None`. Không thay đổi danh sách gốc.

Với đầu vào:

~~~text
items  = [8, 3, 1, 3]
target = 3
~~~

kết quả mong muốn:

~~~text
sorted_items = [1, 3, 3, 8]
position     = 1
~~~

**Chú ý:** chỉ số **1** là vị trí trong **bản sao sau sắp xếp**, không phải vị trí đầu tiên trong danh sách gốc (danh sách gốc có giá trị 3 ở vị trí 1 và 3 — ví dụ này tình cờ trùng vị trí đầu). Để tránh hiểu nhầm, ta sẽ luôn trả cả bản sao đã sắp xếp cùng vị trí trong bản sao đó.

### 4.1. Hợp đồng của thành phần A: `sort_copy(items)`

**Tiền điều kiện A:** `items` là một danh sách hữu hạn các số nguyên Python đúng kiểu `int`; cho phép rỗng, số âm, số 0 và phần tử trùng.

**Hậu điều kiện A:** trả một danh sách mới `ordered` thỏa:

1. `ordered` được sắp xếp **không giảm**.
2. `ordered` là **một hoán vị** của `items`, tức giữ đúng số lần xuất hiện của mỗi giá trị.
3. `len(ordered) == len(items)`.

**Frame condition A:** không thay đổi danh sách `items` của bên gọi.

Thành phần này không cần biết `target` và không quyết định kết quả tìm kiếm.

### 4.2. Hợp đồng của thành phần B: `lower_bound_sorted(ordered, target)`

**Tiền điều kiện B:** `ordered` là danh sách số nguyên đã sắp xếp không giảm; `target` là số nguyên.

**Hậu điều kiện B:** trả số nguyên `k` sao cho:

\[
\begin{aligned}
&0\le k\le n,\quad n=|ordered|,\\
&\forall i<k:\ ordered[i]<target,\\
&\forall i,\ k\le i<n:\ ordered[i]\ge target.
\end{aligned}
\]

**Frame condition B:** không thay đổi danh sách `ordered`.

**Quan hệ kết nối:** bảo đảm “đã sắp xếp không giảm” của A đáp ứng đúng tiền điều kiện quan trọng nhất của B. Tính bảo toàn đa tập của A sẽ tiếp tục cần cho kết luận về việc phần tử có tồn tại trong **đầu vào gốc**.

### 4.3. Hợp đồng của thành phần C: xác định có tìm thấy không

Với `k` từ B và `ordered` đã sắp xếp:

~~~text
Nếu k < len(ordered) và ordered[k] == target:
    trả vị trí k
Ngược lại:
    trả None
~~~

Từ hậu điều kiện B, nếu `k<n` thì `ordered[k]` là phần tử đầu tiên **không nhỏ hơn** `target`. Nếu nó bằng `target`, vị trí k là **lần xuất hiện đầu tiên**. Nếu nó lớn hơn, mọi phần tử sau k cũng không nhỏ hơn nó nên không thể bằng `target`; mọi phần tử trước k đều nhỏ hơn `target`. Nếu `k=n`, tất cả phần tử đều nhỏ hơn `target`. Như vậy, kiểm tra tại k đủ để xác định **có tồn tại target** trong bản sao.

Vì A giữ nguyên số lần xuất hiện của từng giá trị, việc target có mặt trong bản sao **tương đương** target có mặt trong danh sách gốc.

### 4.4. Sơ đồ hợp đồng khi kết hợp

~~~text
Đầu vào bất kỳ hợp lệ
  items: list[int], target: int
              |
              v
     A: sort_copy(items)
     Bảo đảm:
     - ordered không giảm
     - ordered bảo toàn đa tập items
     - items không bị sửa
              |
              |  Q_A  =>  P_B
              v
  B: lower_bound_sorted(ordered, target)
     Bảo đảm:
     - 0 <= k <= n
     - trước k: phần tử < target
     - từ k: phần tử >= target
              |
              |  Q_B  =>  điều kiện để kiểm tra tại k
              v
  C: quyết định k hoặc None
              |
              v
  (ordered, vị trí đầu tiên trong ordered hoặc None)
~~~

Luồng này minh họa **kiểm chứng mô-đun**: ta không cần phân tích lại toàn bộ chi tiết sắp xếp ở mỗi dòng của tìm kiếm; thay vào đó, sử dụng hợp đồng đã được chứng minh hoặc được chấp nhận là giả định tin cậy của thành phần A.

## 5. Cài đặt Python: hợp đồng nối với nhau trong mã

Các đoạn Python 3 dưới đây minh họa cách hiện thực và các khẳng định kỳ vọng. Chúng là **mã học tập**, chưa được thực thi trong quy trình biên soạn bài.

### 5.1. Thành phần A: sắp xếp bản sao bằng insertion sort

~~~python
def sort_copy(items: list[int]) -> list[int]:
    """Trả danh sách mới, không giảm, bảo toàn đa tập items.

    items phải là list và mọi phần tử có đúng kiểu int.
    TypeError nếu dữ liệu không thuộc miền đã quy định.
    Không thay đổi danh sách gốc.
    """
    if type(items) is not list:
        raise TypeError("items must be a list")
    if any(type(x) is not int for x in items):
        raise TypeError("all items must be integers")

    ordered = items.copy()
    for i in range(1, len(ordered)):
        key = ordered[i]
        j = i - 1
        while j >= 0 and ordered[j] > key:
            ordered[j + 1] = ordered[j]
            j -= 1
        ordered[j + 1] = key
    return ordered
~~~

Đây là sắp xếp chèn. **Bất biến ngoài** ở đầu lượt `i`: đoạn `ordered[:i]` đã sắp xếp và gồm đúng các phần tử vốn thuộc tiền tố `items[:i]` (tính cả số lần xuất hiện); phần hậu tố chưa xử lý chưa bị sắp xếp lại bởi những lượt trước. Ở mỗi lượt, ta tạm giữ `key`, dịch các phần tử lớn hơn sang phải, rồi chèn `key` vào vị trí đúng.

Đừng đòi “mảng luôn là một hoán vị hoàn chỉnh ở **từng lệnh gán trong vòng trong**”: khi đang dịch phần tử, `key` được giữ ở biến tạm và một số giá trị có thể tạm thời xuất hiện hai lần trong mảng. Bất biến về hoán vị cần xét **ranh giới sau khi hoàn tất một lượt chèn**, hoặc mở rộng trạng thái để tính cả biến `key`.

### 5.2. Thành phần B: tìm vị trí đầu tiên bằng binary search

~~~python
def lower_bound_sorted(ordered: list[int], target: int) -> int:
    """Tiền điều kiện: ordered không giảm, gồm int; target là int.

    Trả k với mọi i < k: ordered[i] < target,
    mọi i >= k trong mảng: ordered[i] >= target.
    Không sửa ordered. Không tự kiểm tra điều kiện sắp xếp.
    """
    left = 0
    right = len(ordered)
    while left < right:
        mid = left + (right - left) // 2
        if ordered[mid] < target:
            left = mid + 1
        else:
            right = mid
    return left
~~~

**Bất biến** khi kiểm tra điều kiện lặp:

\[
\begin{aligned}
&0\le left\le right\le n,\\
&\forall i<left:\ ordered[i]<target,\\
&\forall i,\ right\le i<n:\ ordered[i]\ge target.
\end{aligned}
\]

Nếu `ordered[mid] < target`, tính không giảm cho phép loại toàn bộ phần từ đầu vùng tới `mid` và đặt `left=mid+1`. Ngược lại, `ordered[mid] >= target` cho phép đặt `right=mid`. Ở cả hai nhánh, độ dài `right-left` giảm nghiêm ngặt khi vòng còn chạy. Khi dừng, `left=right=k`, và bất biến cho đúng hậu điều kiện B.

**Lưu ý thiết kế:** hàm B chủ ý **không kiểm tra lại** `ordered` có sắp xếp hay không. Với tiền điều kiện được bên gọi bảo đảm, tìm kiếm nhị phân chỉ cần \(O(\log(n+1))\) phép so sánh trong mô hình thông thường. Nếu B tự quét toàn bộ dãy để kiểm tra sắp xếp ở mỗi lần gọi, chi phí sẽ thành \(O(n)\); đó là một lựa chọn hợp đồng/kiến trúc khác.

### 5.3. Thành phần ghép: trả bản sao và vị trí

~~~python
def find_first_in_sorted_copy(
    items: list[int], target: int
) -> tuple[list[int], int | None]:
    """Trả (bản sao đã sắp xếp, vị trí đầu tiên hoặc None).

    Hợp đồng thành công:
    - items là list các int; target đúng kiểu int.
    - bản sao có cùng đa tập giá trị, sắp xếp không giảm.
    - vị trí (nếu có) là chỉ số đầu tiên bằng target trong bản sao.
    - items gốc không bị sửa.
    """
    if type(target) is not int:
        raise TypeError("target must be an integer")

    ordered = sort_copy(items)
    k = lower_bound_sorted(ordered, target)
    if k < len(ordered) and ordered[k] == target:
        return ordered, k
    return ordered, None


original = [8, 3, 1, 3]
assert find_first_in_sorted_copy(original, 3) == ([1, 3, 3, 8], 1)
assert original == [8, 3, 1, 3]
assert find_first_in_sorted_copy(original, 7) == (
    [1, 3, 3, 8], None
)
assert find_first_in_sorted_copy([], 3) == ([], None)
~~~

Trong Python, `bool` là kiểu con của `int`. Bài này chọn hợp đồng **nghiêm ngặt**: `type(x) is int`, không nhận `True` hoặc `False` làm số nguyên dữ liệu. Việc chỉ định rõ quy tắc này ngăn chênh lệch giữa các thành phần về miền giá trị.

### 5.4. Chứng minh hàm ghép ở mức hợp đồng

Giả sử đầu vào `items` là danh sách số nguyên và `target` là số nguyên:

1. Theo hợp đồng A, `ordered` không giảm và bảo toàn đa tập `items`.
2. Vì thế, tiền điều kiện của B được đáp ứng: `ordered` không giảm và `target` có kiểu đúng.
3. Theo hợp đồng B, `k` nằm trong `[0,n]`, mọi phần tử trước k nhỏ hơn target và mọi phần tử từ k trở đi lớn hơn hoặc bằng target.
4. Nếu `k<n` và `ordered[k]==target`, `k` là chỉ số đầu tiên có giá trị target trong `ordered`.
5. Nếu không, không tồn tại phần tử bằng target trong `ordered`; trả `None` là đúng.
6. A không sửa `items`, B chỉ đọc `ordered`, C chỉ đọc `ordered`, nên danh sách gốc được giữ nguyên.

Kết luận: **hàm ghép đáp ứng hợp đồng đã nêu** nếu các cam kết A/B đúng trong môi trường thực thi và không có thay đổi dữ liệu trái giả định.

Lập luận này **không tự chứng minh** rằng mọi dòng mã thư viện đều không lỗi, rằng phần cứng không hỏng, hoặc rằng chương trình không bị sửa sau kiểm chứng. Nó chỉ ra chính xác **giả định nào cần tin cậy** để nâng bằng chứng cục bộ thành bằng chứng cho chức năng tổng thể.

### 5.5. Chi phí của phép ghép

Giả sử N là độ dài danh sách, phép so sánh và gán số nguyên có chi phí hằng số:

- `sort_copy` dùng insertion sort: trường hợp xấu nhất \(O(N^2)\) thời gian, \(O(N)\) bộ nhớ cho bản sao.
- `lower_bound_sorted` dùng \(O(\log(N+1))\) lượt xét và \(O(1)\) bộ nhớ phụ.
- Hàm ghép có thời gian \(O(N^2+\log(N+1))=O(N^2)\) và \(O(N)\) bộ nhớ phụ.

Với cùng hợp đồng A, nếu sử dụng một thuật toán sắp xếp có bảo đảm \(O(N\log N)\) trong mô hình so sánh phù hợp, ta có thể cải thiện độ phức tạp toàn luồng mà **không cần thay đổi hợp đồng của B**. Đây là giá trị của thiết kế mô-đun: thay thế thành phần theo **hợp đồng và yêu cầu tài nguyên** thay vì phụ thuộc chi tiết bên trong.

## 6. Khi hai thành phần đúng riêng lẻ nhưng ghép lại vẫn sai

### 6.1. Bảo đảm yếu hơn điều kiện được yêu cầu

Giả sử thành phần A chỉ trả một dãy **đã được duyệt qua**, không hứa có thứ tự. Thành phần B là tìm kiếm nhị phân và yêu cầu dãy **không giảm**.

~~~text
Q_A: dãy là list[int]
P_B: dãy là list[int] và không giảm

Q_A không kéo theo P_B
=> Chưa đủ căn cứ để ghép
~~~

Một ca phản ví dụ là `[9, 1, 7]`. Bảo đảm kiểu dữ liệu đúng, nhưng tìm kiếm nhị phân có thể loại nhầm vùng chứa đáp án.

**Cách sửa:** thêm bước sắp xếp đúng hợp đồng, hoặc đổi B sang thuật toán không cần dữ liệu đã sắp xếp, hoặc củng cố đặc tả A nếu bản thân A thực sự sắp xếp.

### 6.2. Phần rỗng được chấp nhận ở A nhưng không hợp lệ ở B

Giả sử A lọc các số dương:

~~~python
def only_positive(values):
    return [x for x in values if x > 0]
~~~

Hàm A có thể trả `[]`. Thành phần B tính giá trị trung bình và **yêu cầu danh sách không rỗng**. Dù A đúng hợp đồng “lọc số dương” và B đúng hợp đồng “tính trung bình cho dãy không rỗng”, cặp A→B **không an toàn** trên đầu vào `[-2,0]`.

Sửa ở điểm nối:

~~~python
filtered = only_positive(values)
if not filtered:
    result = None  # Theo hợp đồng mới: không có trung bình.
else:
    result = sum(filtered) / len(filtered)
~~~

Hợp đồng hàm ghép phải quy định ý nghĩa `None` hoặc xử lý khác khi không có dữ liệu. Đây là **bổ sung điều kiện và nhánh xử lý**, không phải mẹo tránh lỗi chia cho 0 đơn thuần.

### 6.3. Dữ liệu đổi trong lúc ghép

A trả một danh sách đã sắp xếp, nhưng một luồng khác sửa nội dung danh sách trước hoặc trong khi B tìm kiếm. B không còn được bảo đảm nhận một dãy không giảm **trong toàn bộ lần chạy**.

Ở trường hợp này, `Q_A\Rightarrow P_B` tại **một thời điểm** chưa đủ. Cần hợp đồng về:

- Quyền sở hữu hoặc quyền sửa dữ liệu.
- Snapshot hay khóa bảo vệ vùng dữ liệu.
- Thời gian hiệu lực của tiền điều kiện.
- Cách các thao tác đồng thời được quan sát.

**Lập luận tuần tự không tự suy ra an toàn dưới mọi lịch xen kẽ** của chương trình đa luồng.

## 7. Hợp đồng, hiệu ứng phụ và tình trạng tham chiếu dùng chung

Một hàm có thể thay đổi **giá trị ngoài kết quả trả về**. Nếu bỏ qua tác dụng phụ, việc kết hợp mô-đun có thể sai dù mỗi lời gọi riêng lẻ trả con số đúng.

### 7.1. Phân biệt trả bản sao và sửa tại chỗ

~~~python
def sorted_copy(values):
    return sorted(values)  # Trả danh sách mới.


def sort_in_place(values):
    values.sort()           # Thay đổi danh sách truyền vào.
    return None
~~~

Hai hàm đều có thể tạo ra danh sách đã sắp xếp, nhưng **frame condition khác nhau**. Bên gọi trông đợi dữ liệu gốc không đổi sẽ bị phá hợp đồng nếu thay `sorted_copy` bằng `sort_in_place` mà không điều chỉnh cách sử dụng.

### 7.2. Aliasing: hai tên cùng trỏ tới một đối tượng

~~~python
first = [3, 1, 2]
second = first
second.sort()

assert first == [1, 2, 3]
~~~

`first` và `second` là hai tham chiếu tới **cùng đối tượng danh sách**. Việc thay đổi qua `second` làm thay đổi dữ liệu quan sát qua `first`.

Để ghép thành phần đúng, cần biết dữ liệu nào **thuộc sở hữu của ai**, hàm nào có quyền sửa và có thể tồn tại **tham chiếu chia sẻ** hay không.

Trong trường hợp có cấu trúc lồng nhau, sao chép nông (`copy()`) tạo danh sách ngoài mới nhưng **các phần tử bên trong vẫn có thể là đối tượng dùng chung**. Không được suy ra “đã copy là hoàn toàn không chia sẻ trạng thái” nếu phần tử là danh sách hoặc đối tượng thay đổi được.

### 7.3. Hợp đồng đối với trạng thái cập nhật

Giả sử hàm `withdraw(account, amount)` giảm số dư. Tiền điều kiện có thể là số tiền dương và số dư đủ; hậu điều kiện khi thành công:

\[
balance_{\text{after}}
=balance_{\text{before}}-amount.
\]

Frame condition có thể yêu cầu: **không thay đổi những tài khoản khác**. Nếu rút tiền đồng thời, việc kiểm tra số dư và cập nhật phải bảo đảm đúng theo cơ chế đồng bộ hoặc giao dịch; nếu không, hai lần rút riêng lẻ có thể cùng vượt qua kiểm tra nhưng tổng rút vượt số dư.

Một hợp đồng đối với **trạng thái dùng chung** phải mô tả nhiều hơn một hàm toán học \(y=f(x)\).

## 8. Kết hợp mô-đun theo kiểu “giả định và bảo đảm”

Một cách nghĩ thực dụng là **assume–guarantee reasoning**:

- Thành phần A **giả định** \(P_A\), **bảo đảm** \(Q_A\).
- Thành phần B **giả định** \(P_B\), **bảo đảm** \(Q_B\).
- Muốn ghép A→B, cần chứng minh \(Q_A\Rightarrow P_B\), đồng thời bảo đảm những điều kiện về trạng thái, hiệu ứng, thời điểm và lỗi không bị phá vỡ.

| Khía cạnh | A bảo đảm | B yêu cầu | Ghép được? |
|---|---|---|---|
| Kiểu dữ liệu | `list[int]` | `list[int]` | Có về kiểu |
| Thứ tự | Không giảm | Không giảm | Có về thứ tự |
| Phần tử trùng | Giữ nguyên số lần xuất hiện | Cho phép trùng | Có |
| Dữ liệu rỗng | Có thể rỗng | Chấp nhận rỗng | Có |
| Thay đổi dữ liệu | Không sửa bản gốc | Dữ liệu ổn định khi gọi | Có trong mô hình tuần tự |
| Kết quả khi lỗi | A có thể phát sinh `TypeError` | B không xử lý lỗi A | Phải quy định ở hàm ghép |

**Cùng một chữ “đúng” cần gắn với phạm vi:** một chứng minh cho A không ngầm xác nhận B xử lý được mọi giá trị mà A có thể trả. Điểm nối giữa các hợp đồng là một **nghĩa vụ kiểm chứng** riêng.

### 8.1. Từ hai phần tử tới cả chuỗi xử lý

Với \(C_1,C_2,\ldots,C_m\), nguyên tắc khái quát:

\[
Q_1\Rightarrow P_2,\quad
Q_2\Rightarrow P_3,\quad\dots,\quad
Q_{m-1}\Rightarrow P_m.
\]

Ngoài ra, điều kiện ban đầu của hệ thống phải kéo theo \(P_1\), và hậu điều kiện cuối phải đủ cho yêu cầu bên ngoài.

Việc ghép theo từng cặp **hữu ích nhưng chưa đủ nếu có hiệu ứng tác động tới giả định của bước khác**. Ví dụ, bước thứ ba sửa dữ liệu mà bước thứ tư vẫn tưởng không đổi; hoặc một biến toàn cục bị cập nhật giữa bước hai và bước ba.

### 8.2. Đầu ra có thể mang theo bằng chứng hoặc ràng buộc kiểu

Trong một số hệ thống kiểu mạnh, ta có thể mã hóa thông tin như:

~~~text
UnsortedArray
     │ sort
     ▼
SortedArray  ← chỉ tạo bằng hàm bảo đảm đã sắp xếp
     │ lower_bound
     ▼
InsertionIndex
~~~

Đây là sơ đồ ý tưởng, không phải cú pháp của một ngôn ngữ cụ thể. Một kiểu `SortedArray` có thể khiến việc đưa dãy chưa sắp xếp vào tìm kiếm khó xảy ra hơn, nhưng **kiểu chỉ đáng tin khi cách tạo và sửa giá trị bảo vệ được bất biến sắp xếp**.

Đối tượng mang một “nhãn đã kiểm chứng” mà vẫn cho phép sửa thứ tự tùy ý sẽ không tự động an toàn.

## 9. Thay thế thành phần: điều gì được phép thay đổi?

Giả sử có một thư viện cũ và thư viện mới cung cấp cùng giao diện. Để thay mà không phá chương trình đang dùng thư viện cũ, có nguyên tắc:

- Thành phần thay thế **không được yêu cầu tiền điều kiện mạnh hơn** mà bên gọi cũ chưa bảo đảm.
- Thành phần thay thế **không được đưa ra hậu điều kiện yếu hơn** những gì bên gọi cũ đang dựa vào.
- Các bảo đảm về hiệu ứng, lỗi và tài nguyên quan trọng trong hợp đồng cần được duy trì tương thích.

Nếu hợp đồng cũ cho phép **danh sách rỗng**, phiên bản mới yêu cầu **không rỗng**, thì nó đã **tăng đòi hỏi đầu vào** và có thể làm hỏng bên gọi hợp lệ trước đây.

Nếu hợp đồng cũ bảo đảm tìm **vị trí đầu tiên** chứa phần tử, phiên bản mới chỉ trả **vị trí bất kỳ**, thì nó làm **yếu đi kết quả** mà bên gọi có thể cần.

Ngược lại, hàm mới chấp nhận **nhiều đầu vào hơn** và trả kết quả **thỏa ít nhất tất cả các cam kết cũ** thường tương thích hơn về mặt hành vi.

### 9.1. Viết bằng logic

Với hợp đồng cũ \((P_{\text{old}},Q_{\text{old}})\) và hợp đồng mới \((P_{\text{new}},Q_{\text{new}})\), một tiêu chí cần kiểm tra cho các lời gọi cũ là:

\[
P_{\text{old}}\Rightarrow P_{\text{new}}
\]

và trên những lần gọi theo miền cũ, kết quả mới phải thỏa:

\[
Q_{\text{new}}\Rightarrow Q_{\text{old}}.
\]

Đây là tinh thần của **thay thế hành vi** (*behavioral subtyping/contract refinement*). Đối với hệ thống thực, còn cần xem ngoại lệ, thứ tự thực hiện tác dụng phụ, mức độ nguyên tử, timeout và các cam kết phi chức năng.

**Đặc biệt:** thay hàm bằng phiên bản “kiểm tra đầu vào nghiêm hơn” không luôn là nâng cấp tương thích. Nếu phiên bản cũ hợp lệ với đầu vào đó, từ chối ở phiên bản mới là thay đổi hợp đồng.

## 10. Xử lý lỗi cũng là một phần hợp đồng

Hợp đồng chức năng thường diễn đạt điều xảy ra **khi thành công**. Nhưng chương trình thực tế có thể gặp:

- Sai kiểu, vượt miền giá trị, thiếu trường bắt buộc.
- Hết bộ nhớ, lỗi đọc tệp, lỗi mạng, lỗi CSDL.
- Timeout khi phụ thuộc ở xa xử lý lâu.
- Dữ liệu bị thay đổi đồng thời hoặc phiên làm việc hết hạn.

Cần xác định rõ **phân loại lỗi** và **phần trạng thái nào vẫn được bảo đảm**.

### 10.1. “Từ chối đầu vào sai” khác “cam kết khi đầu vào đúng”

Trong ví dụ ở mục 5, `sort_copy` kiểm tra kiểu và phát sinh `TypeError` nếu sai. `lower_bound_sorted` lại yêu cầu bên gọi đã bảo đảm dãy sắp xếp, và **không kiểm tra** tính sắp xếp.

Điều đó không mâu thuẫn: hai hàm có **quyết định hợp đồng khác nhau**.

Khi viết API công khai, nên quy định cho từng trường hợp:

| Tình huống | Một thiết kế hợp đồng có thể chọn |
|---|---|
| Dữ liệu hợp lệ | Trả kết quả đúng và bảo đảm hiệu ứng đã công bố |
| Sai kiểu | Phát sinh `TypeError` hoặc trả mã lỗi có cấu trúc |
| Sai miền giá trị | Phát sinh `ValueError` hoặc trả mã lỗi |
| Không tìm thấy | Trả `None`, `-1`, danh sách rỗng hoặc kết quả kiểu tùy chọn |
| Phụ thuộc không khả dụng | Trả lỗi có thể thử lại hoặc chuyển trạng thái thất bại |

“Không tìm thấy” có thể là **kết quả bình thường**, không phải ngoại lệ. Việc phân biệt này là một phần của đặc tả, không do thuật toán tự quyết.

### 10.2. Hợp đồng về tính nguyên tử khi thất bại

Giả sử chức năng `transfer(A,B,x)` thực hiện:

~~~text
1. Trừ x khỏi A
2. Cộng x vào B
~~~

Nếu chương trình lỗi giữa hai bước, tổng số dư tạm thời bị thay đổi. Hợp đồng cấp giao dịch có thể yêu cầu **hoặc cả hai bước được commit, hoặc không bước nào có hiệu lực vĩnh viễn**. Đây là một yêu cầu **nguyên tử** (*atomicity*).

Kết quả đúng của riêng hai phép cộng/trừ **không bảo đảm** tính nguyên tử. Muốn kết hợp thành giao dịch có độ đúng mong muốn, phải dùng cơ chế quản lý giao dịch, cách ly và khôi phục phù hợp với hệ quản trị và môi trường.

## 11. Kiểm chứng và kiểm thử bổ trợ cho nhau, không thay thế nhau

**Kiểm chứng** (*verification*) là quá trình xác lập hoặc cung cấp bằng chứng rằng một chương trình/thành phần đáp ứng đặc tả. Một bằng chứng có thể là chứng minh hình thức trong một mô hình rõ ràng, phân tích tĩnh có bảo đảm được xác định, hoặc kết hợp các kỹ thuật khác. **Kiểm thử** (*testing*) chạy chương trình trên các đầu vào cụ thể rồi so kết quả quan sát với kỳ vọng.

| Phương pháp | Cung cấp bằng chứng gì? | Giới hạn |
|---|---|---|
| **Chứng minh toán học** | Khẳng định tổng quát theo giả định của mô hình | Có thể bỏ sót sai lệch giữa mô hình và triển khai |
| **Phân tích tĩnh** | Phát hiện/chứng minh một số tính chất mà không phải chạy mọi đầu vào | Phụ thuộc khả năng và giới hạn công cụ |
| **Kiểm thử đơn vị** | Thành phần chạy đúng trên các ca đã thử | Không bao phủ mọi đầu vào |
| **Kiểm thử tích hợp** | Hợp đồng điểm nối hoạt động trên các tổ hợp đã thử | Khó bao quát hết trạng thái và môi trường |
| **Kiểm thử theo tính chất** | Nhiều dữ liệu sinh tự động thỏa các quan hệ kỳ vọng | Kết quả vẫn phụ thuộc bộ sinh, oracle và số ca |
| **Giám sát sản xuất** | Quan sát hành vi thực và phát hiện vi phạm khi vận hành | Không phải bằng chứng mọi trường hợp đều an toàn |

Một thư viện mang nhãn “đã được kiểm chứng” phải nói rõ **tính chất nào đã được kiểm chứng**, bằng **mô hình gì**, trên **phiên bản nào** và những **giả định môi trường** nào. Không có một chứng nhận trừu tượng duy nhất đảm bảo mọi thuộc tính của mọi hệ thống.

### 11.1. Kiểm thử đơn vị và tích hợp cho ví dụ đã ghép

~~~python
import unittest


class TestComposedSearch(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(find_first_in_sorted_copy([], 5), ([], None))

    def test_duplicates(self):
        original = [8, 3, 1, 3]
        result = find_first_in_sorted_copy(original, 3)
        self.assertEqual(result, ([1, 3, 3, 8], 1))
        self.assertEqual(original, [8, 3, 1, 3])

    def test_not_found(self):
        self.assertEqual(
            find_first_in_sorted_copy([5, 1, 9], 4),
            ([1, 5, 9], None),
        )

    def test_boundaries(self):
        self.assertEqual(find_first_in_sorted_copy([1], 1), ([1], 0))
        self.assertEqual(find_first_in_sorted_copy([1], 2), ([1], None))

    def test_reject_invalid_types(self):
        with self.assertRaises(TypeError):
            find_first_in_sorted_copy([1, True], 1)
        with self.assertRaises(TypeError):
            find_first_in_sorted_copy([1, 2], "1")


if __name__ == "__main__":
    unittest.main()
~~~

Các lệnh trên là **mã minh họa có thể chạy cùng ba hàm ở mục 5**, không phải báo cáo đã chạy thành công. Một bộ kiểm thử tích hợp cần kiểm tra cả giá trị trả về, tính **không sửa đầu vào**, ca rỗng, phần tử trùng và kiểu dữ liệu.

### 11.2. Kiểm tra tính chất tổng quát

Với các đầu vào hợp lệ, có thể kiểm tra những **tính chất** sau:

1. `ordered` đã được sắp xếp không giảm.
2. `ordered` và `items` có cùng số lần xuất hiện của từng số.
3. `items` gốc không đổi sau khi gọi hàm.
4. Nếu `pos` là chỉ số, `ordered[pos] == target` và mọi chỉ số nhỏ hơn `pos` chứa giá trị nhỏ hơn `target`.
5. Nếu `pos is None`, không phần tử nào của `ordered` bằng `target`.

Một framework property-based testing có thể sinh nhiều danh sách và mục tiêu để kiểm tra. Tuy nhiên, **kiểm thử nhiều dữ liệu không thay thế chứng minh tổng quát**; nó cũng có thể không phát hiện lỗi cực hiếm hoặc lỗi phụ thuộc trạng thái môi trường.

### 11.3. Hợp đồng lúc chạy và `assert`

Trong Python, `assert` có ích khi phát triển để phát hiện bất biến bị phá trong điều kiện kiểm thử. Nhưng Python có thể **bỏ qua `assert` khi chạy với tùy chọn tối ưu hóa** `-O`. Vì thế:

- Không dùng `assert` như cơ chế duy nhất để kiểm tra đầu vào không tin cậy tại ranh giới API.
- Không nhầm “có một câu `assert`” với “tính chất đã được chứng minh”.
- Xem xét chi phí kiểm tra: một bất biến cần quét toàn bộ mảng ở mỗi vòng có thể làm tăng độ phức tạp của phiên bản debug.

**Design by contract** là cách thiết kế trách nhiệm rõ ràng; **runtime contract checking** chỉ là một phương pháp phát hiện vi phạm hợp đồng khi chạy.

## 12. Hợp đồng cấp hệ thống: thời gian, trạng thái và độ tin cậy

Một chức năng đúng về giá trị trả về vẫn có thể không đáp ứng yêu cầu hệ thống nếu trả kết quả quá muộn, trùng lặp tác động hoặc làm mất dữ liệu.

### 12.1. Ví dụ API qua mạng

Giả sử `create_order(request)` được gọi từ ứng dụng di động. Hợp đồng mức API có thể quy định:

- Yêu cầu hợp lệ về dữ liệu và xác thực.
- Thành công thì tạo **một đơn hàng** và trả mã đơn.
- Với cùng khóa idempotency hợp lệ, yêu cầu được gửi lại **không tạo đơn thứ hai**.
- Nếu kết nối mất sau khi máy chủ đã commit, bên gọi cần có cách truy vấn trạng thái hoặc gửi lại an toàn.

Thuật toán tính tổng đơn hàng có thể đã được kiểm chứng đúng, nhưng hệ thống vẫn không thỏa hợp đồng “một yêu cầu chỉ tạo một đơn” nếu không có cơ chế xử lý gửi trùng. **Hợp đồng của toàn hệ thống** không được suy ra chỉ bằng cách cộng các tính chất số học của từng hàm.

### 12.2. Tiền điều kiện phụ thuộc thời gian

Một hàm đọc bản ghi có thể yêu cầu “giao dịch đang mở” hoặc “token chưa hết hạn”. Những điều kiện này có thể thay đổi **giữa lúc kiểm tra và lúc sử dụng**, tạo vấn đề *time-of-check to time-of-use* (TOCTOU).

Ví dụ:

~~~text
Kiểm tra người dùng còn quyền truy cập
             │
       quyền bị thu hồi
             │
Truy cập tài nguyên dựa vào kết quả kiểm tra cũ
~~~

Muốn giữ hợp đồng bảo mật, cần cơ chế kiểm tra phù hợp tại thời điểm sử dụng, thao tác nguyên tử hoặc phiên/snapshot có ngữ nghĩa quyền hạn được xác định. Bằng chứng đúng trong mô hình **dữ liệu không đổi** không tự bảo đảm đúng trong môi trường mà điều kiện thay đổi.

### 12.3. Bất biến đối tượng và giao dịch

Một đối tượng `Inventory` có thể cam kết:

\[
0\le reserved\le available+reserved.
\]

Nhưng công thức trên chưa đủ diễn đạt mọi quy tắc kho. Ta thường cần các bất biến như **số lượng tồn vật lý không âm**, **số lượng giữ chỗ không vượt tổng có thể cấp** và **mỗi đơn chỉ được giữ hàng một lần**. Cần chọn biến và phương trình phản ánh đúng mô hình nghiệp vụ.

Quan trọng hơn, bất biến phải được bảo vệ tại **ranh giới được phép quan sát** (ví dụ sau commit), và các thao tác đồng thời không được cùng vượt qua kiểm tra dựa trên trạng thái cũ.

### 12.4. Điều kiện tài nguyên cũng có thể là hợp đồng

Một dịch vụ có thể cần đáp ứng thời gian phản hồi dưới một ngưỡng trong một tập điều kiện tải cụ thể. Đây là **hợp đồng phi chức năng**: đầu vào gồm cả kích thước dữ liệu, cấu hình máy, số yêu cầu đồng thời và điều kiện mạng.

Chứng minh một thuật toán có \(O(n\log n)\) phép toán không tự bảo đảm nó đáp ứng **100 ms** trên mọi thiết bị. Để đưa ra cam kết độ trễ cần mô hình tài nguyên, giới hạn vận hành và kiểm tra đo lường phù hợp.

## 13. Đánh giá điểm nối: bảng trách nhiệm trước khi tích hợp

Khi kết hợp hai hàm hoặc hai dịch vụ, hãy lập một bảng ngắn:

| Câu hỏi | Cần xác nhận |
|---|---|
| **Kiểu và miền** | Đầu ra A có đúng kiểu/miền B nhận không? |
| **Quan hệ dữ liệu** | A có bảo đảm thứ tự, tính duy nhất hoặc định dạng mà B yêu cầu không? |
| **Rỗng và không tìm thấy** | B xử lý `[]`, `None` và các mã lỗi theo đúng hợp đồng không? |
| **Hiệu ứng** | B có thể sửa dữ liệu A hoặc trạng thái mà thành phần khác đang dùng không? |
| **Lỗi** | Nếu A thất bại, có dừng đúng luồng và giữ trạng thái nhất quán không? |
| **Thời điểm** | Điều kiện được kiểm tra còn đúng khi B dùng dữ liệu không? |
| **Tài nguyên** | Tổ hợp có đáp ứng giới hạn thời gian/bộ nhớ/I/O không? |
| **Bằng chứng** | Cam kết A, B dựa trên chứng minh, kiểm thử hay giả định thư viện nào? |

### 13.1. Mẫu tài liệu hợp đồng hàm

~~~text
Tên hàm:
Mục đích:

Đầu vào:
  - Tham số, kiểu, đơn vị
  - Miền hợp lệ và quan hệ giữa các tham số

Tiền điều kiện:
  - Những tính chất bên gọi phải bảo đảm

Hậu điều kiện khi thành công:
  - Giá trị hoặc trạng thái trả về
  - Các quan hệ cần đúng

Hiệu ứng / frame condition:
  - Dữ liệu nào được phép sửa
  - Dữ liệu nào phải giữ nguyên

Hành vi lỗi:
  - Loại lỗi, mã lỗi hoặc kiểu kết quả
  - Cam kết trạng thái nếu thất bại

Giới hạn vận hành:
  - Thời gian, bộ nhớ hoặc tài nguyên khi có yêu cầu

Bằng chứng:
  - Bất biến, chứng minh, bộ kiểm thử
  - Phiên bản và giả định chưa được kiểm chứng
~~~

Không phải hàm nhỏ nào cũng cần tài liệu dài như vậy, nhưng khi một thành phần được **tái sử dụng rộng** hoặc nằm ở **ranh giới hệ thống**, một hợp đồng ngắn nhưng chính xác có thể ngăn rất nhiều lỗi tích hợp.

## 14. Những nhầm lẫn phổ biến về hợp đồng và kiểm chứng mô-đun

| Nhầm lẫn | Vì sao không đúng | Cách suy nghĩ đúng |
|---|---|---|
| “Hai hàm đúng riêng thì ghép luôn đúng.” | Hậu điều kiện hàm trước có thể không đáp ứng tiền điều kiện hàm sau | Kiểm tra \(Q_A\Rightarrow P_B\) |
| “Kiểu `list[int]` bảo đảm đã sắp xếp.” | Kiểu phần tử không mang quan hệ thứ tự | Cần ràng buộc bổ sung hoặc kiểu bảo vệ bất biến |
| “Hợp đồng chỉ gồm kiểu tham số.” | Còn miền, quan hệ, kết quả, hiệu ứng và lỗi | Viết cả tiền/hậu điều kiện và frame condition |
| “Bên gọi không cần quan tâm tiền điều kiện.” | Bảo đảm hàm có thể chỉ áp dụng trên miền hợp lệ | Xác định ai xác thực dữ liệu |
| “`assert` trong mã là một chứng minh.” | Nó chỉ kiểm tra ca chạy, có thể bị tắt | Phân biệt kiểm tra lúc chạy và lập luận tổng quát |
| “Sao chép danh sách là không còn aliasing.” | Phần tử lồng nhau vẫn có thể được chia sẻ | Xét sao chép nông/sâu và quyền sở hữu |
| “Đã kiểm chứng toán học thì không cần kiểm thử.” | Triển khai, đầu vào và môi trường có thể khác mô hình | Kết hợp chứng minh, kiểm thử và đo thực tế |
| “Trả `None` nghĩa là lỗi.” | Có thể là kết quả “không tìm thấy” hợp lệ | Ghi rõ các nhánh kết quả trong đặc tả |
| “Hàm mới nhận ít đầu vào hơn vẫn thay được hàm cũ.” | Bên gọi cũ có thể đưa đầu vào trước đây hợp lệ | Không tăng tiền điều kiện khi thay thế |
| “Hợp đồng thành công bao phủ cả lỗi mạng.” | Chức năng đúng không bảo đảm hạ tầng luôn sẵn sàng | Thiết kế riêng hành vi lỗi và phục hồi |

## 15. Bài tập vận dụng

**Bài 1 — Viết hợp đồng.** Hàm `sqrt_nonnegative(x)` trả căn bậc hai không âm của x. Hãy xác định tiền điều kiện, hậu điều kiện và hành vi khi x âm cần được làm rõ.

**Bài 2 — Ghép được hay chưa?** A trả một danh sách số nguyên bất kỳ; B chỉ chạy đúng khi danh sách đã sắp xếp không giảm. Hai hàm có thể ghép trực tiếp mà vẫn bảo đảm đúng cho mọi đầu vào không? Nêu cách sửa.

**Bài 3 — Điều kiện mạnh/yếu.** Hàm A bảo đảm kết quả là số nguyên **dương**; B chỉ yêu cầu số nguyên **không âm**. Hậu điều kiện A có đủ cho tiền điều kiện B không? Nếu đảo ngược hai điều kiện thì sao?

**Bài 4 — Kết quả tìm kiếm.** Với `items=[4,2,4,1]`, `target=4`, hàm `find_first_in_sorted_copy` phải trả gì? Vị trí này thuộc dãy nào?

**Bài 5 — Phần tử trùng.** Vì sao chỉ bảo đảm “dãy đã sắp xếp” chưa đủ nếu hợp đồng của hàm ghép yêu cầu kết luận target có tồn tại trong danh sách gốc? Còn cần bảo đảm nào?

**Bài 6 — Danh sách rỗng.** Hàm A lọc số dương từ `[-3,0]`, B tính trung bình và yêu cầu danh sách không rỗng. Phát biểu điều kiện nối bị thiếu; đề xuất một hợp đồng cho hàm ghép xử lý ca này.

**Bài 7 — Aliasing.** Vì sao `second=first; second.sort()` có thể làm bên gọi quan sát `first` thay đổi? Cần điều kiện hiệu ứng nào nếu yêu cầu không sửa đầu vào?

**Bài 8 — Phản ví dụ khi thay thư viện.** Phiên bản cũ của hàm tìm kiếm cho phép dãy rỗng; phiên bản mới phát sinh lỗi khi dãy rỗng. Có phải thay thế tương thích hoàn toàn không?

**Bài 9 — Hoare và tính dừng.** Từ \(\{P\}\ C\ \{Q\}\) theo đúng một phần, có thể kết luận C chắc chắn dừng không? Cần bổ sung bằng chứng nào?

**Bài 10 — Kiểm thử hợp đồng.** Thiết kế ít nhất năm ca cho `find_first_in_sorted_copy` bao phủ rỗng, trùng lặp, không tìm thấy, dữ liệu đã được sắp xếp và sai kiểu.

**Bài 11 — API và gửi trùng.** API tạo đơn hàng tính đúng tổng tiền nhưng có thể tạo hai đơn khi khách gửi lại sau timeout. Hợp đồng toàn hệ thống thiếu điều gì?

**Bài 12 — Chứng minh nối ba thành phần.** Cho A bảo đảm `ordered` là hoán vị đã sắp xếp của `items`, B trả lower bound `k`, C trả `k` khi `ordered[k]==target` hoặc `None` nếu không. Hãy tóm tắt vì sao A→B→C trả chỉ số đầu tiên trong bản sao và đúng quyết định có/không tồn tại phần tử trong đầu vào gốc.

**Bài 13 — Bảo toàn trạng thái.** Một giao dịch chuyển tiền đã trừ số dư bên gửi nhưng chưa cộng cho bên nhận thì hệ thống mất kết nối. Tại sao hai phép tính số học đúng không đủ để bảo đảm giao dịch đúng?

**Bài 14 — Tài nguyên và hợp đồng.** Một thuật toán đúng với mọi dữ liệu hợp lệ nhưng mất 30 giây cho một đầu vào trong khi SLA của API yêu cầu trả lời trong 2 giây theo điều kiện tải đã công bố. Bạn phải đánh giá thêm điều gì?

### Gợi ý đáp án

1. Tiền điều kiện: \(x\ge0\) và thuộc miền số cho phép. Hậu điều kiện: kết quả \(y\ge0\), \(y^2=x\) trong số học thực; nếu cài đặt số thực máy cần thêm quy tắc sai số/làm tròn. Với x âm, phải quy định rõ **từ chối**, dùng số phức hay cách xử lý khác.
2. **Chưa.** B cần “đã sắp xếp” nhưng A chưa bảo đảm. Sửa bằng bước sắp xếp, thay B bằng tìm tuyến tính hoặc thay hợp đồng A nếu nó thực sự trả dãy có thứ tự.
3. **Có:** số dương luôn không âm. Nếu A chỉ bảo đảm không âm nhưng B yêu cầu dương, giá trị **0** là phản ví dụ.
4. Bản sao là **[1,2,4,4]**, vị trí đầu tiên của 4 là **2**, nên kết quả `([1,2,4,4],2)`. Chỉ số 2 thuộc **bản sao**, không phải danh sách gốc.
5. Sắp xếp đơn thuần có thể thay đổi/bỏ phần tử nếu không bảo đảm dữ liệu được bảo toàn. Cần cam kết **giữ nguyên đa tập phần tử**, hoặc một cam kết tương đương về sự tồn tại của từng giá trị.
6. A có thể trả **[]**, còn B yêu cầu dãy không rỗng, nên \(Q_A\not\Rightarrow P_B\). Hàm ghép có thể trả `None` khi dãy lọc rỗng; trường hợp còn phần tử thì tính trung bình theo hợp đồng đã định.
7. `second` và `first` cùng tham chiếu một đối tượng. `sort()` sửa ngay đối tượng đó. Cần bảo đảm **không sửa đầu vào**, ví dụ trả bản sao mới.
8. **Không**, vì phiên bản mới **tăng tiền điều kiện**; một lời gọi hợp lệ theo hợp đồng cũ có thể bị từ chối.
9. **Không**. Hoare triple theo đúng một phần chỉ nói về kết quả **nếu chương trình kết thúc bình thường**. Cần thêm lập luận về **tính dừng**, chẳng hạn đại lượng nguyên không âm giảm nghiêm ngặt qua vòng lặp.
10. Ví dụ: `([],3)`, `([3,1,3],3)`, `([5,1],4)`, `([1,2,3],1)`, `([1,2], "2")`; kiểm tra giá trị, chỉ số, `None`, loại lỗi và việc giữ nguyên danh sách đầu vào.
11. Thiếu chính sách và cơ chế **idempotency**, kiểm soát giao dịch, truy vấn trạng thái và xử lý timeout/gửi lại để tránh tác động trùng khi yêu cầu được lặp.
12. A làm B hợp lệ vì dãy không giảm; B bảo đảm các phần tử trước k nhỏ hơn target và phần từ k trở đi không nhỏ hơn; kiểm tra `ordered[k]` quyết định đúng có phần tử bằng target hay không, với k là lần xuất hiện đầu nếu có. Tính bảo toàn đa tập của A nối kết luận ấy với **đầu vào gốc**.
13. Bất biến tổng số dư có thể bị phá ở ranh giới quan sát. Cần bảo đảm **nguyên tử, cách ly và khôi phục/rollback phù hợp** để hai thao tác cùng có hiệu lực hoặc cùng không có hiệu lực theo hợp đồng.
14. Cần xem **hợp đồng phi chức năng** và điều kiện đo: độ phức tạp thuật toán, phần cứng, kích thước dữ liệu, I/O, tải đồng thời, timeout và tối ưu kiến trúc; đúng về đầu ra không tự bảo đảm đạt thời hạn.

## 16. Checklist trước khi kết luận một hệ thống ghép từ các hàm đúng

- [ ] Tôi đã ghi rõ **kiểu, miền, tiền điều kiện và hậu điều kiện** của từng thành phần.
- [ ] Tôi hiểu các **bất biến** và giả định tính dừng quan trọng trong mỗi hàm.
- [ ] Tôi kiểm tra được \(Q_A\Rightarrow P_B\) tại mỗi điểm nối.
- [ ] Tôi phân biệt **giá trị trả về** với **hiệu ứng sửa trạng thái**.
- [ ] Tôi đã kiểm tra trường hợp **rỗng**, sai kiểu, không tìm thấy và các trạng thái bất khả thi.
- [ ] Tôi biết hàm nào **kiểm tra dữ liệu** và hàm nào **tin bên gọi bảo đảm tiền điều kiện**.
- [ ] Tôi xác định rõ hành vi khi **thất bại giữa chừng**, nhất là giao dịch và I/O.
- [ ] Tôi đã xét **aliasing, dữ liệu dùng chung, thời điểm kiểm tra và thao tác đồng thời**.
- [ ] Tôi không khẳng định “đã kiểm chứng” mà thiếu **phạm vi, mô hình và giả định** của bằng chứng.
- [ ] Tôi sử dụng kiểm thử đơn vị, tích hợp và kiểm tra theo tính chất để **bổ sung**, không thay thế chứng minh.
- [ ] Nếu thay thành phần, tôi bảo đảm không làm bên gọi cũ mất những cam kết đang dựa vào.
- [ ] Tôi đã xác định chi phí **toàn luồng**, không chỉ độ phức tạp của một hàm đơn lẻ.

**Điểm cốt lõi:** hợp đồng hàm biến câu “hàm này đúng” thành lời cam kết **có điều kiện và có thể kiểm tra**. Việc kết hợp các thành phần đáng tin cậy cần chứng minh **bảo đảm của bước trước đáp ứng yêu cầu của bước sau**, đồng thời giữ các ràng buộc về hiệu ứng, trạng thái, lỗi và môi trường. Đó là nền tảng của tư duy kiểm chứng mô-đun: đi từ tính đúng đắn của các thuật toán nhỏ đến độ tin cậy của chương trình có cấu trúc, dịch vụ qua mạng và hệ thống xử lý dữ liệu thực tế.
