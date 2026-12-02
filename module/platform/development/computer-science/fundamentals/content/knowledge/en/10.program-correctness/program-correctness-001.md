# Độ đúng so với đặc tả và sự khác nhau giữa đúng với có vẻ hợp lý

Một hàm tìm kiếm nhận dãy `[2, 2, 5]`, tìm số `2` và trả về chỉ số `1`. Kết quả này **trông hợp lý** vì `a[1] == 2`. Nhưng nếu yêu cầu là “trả về **vị trí xuất hiện đầu tiên**”, đáp án bắt buộc phải là `0`. Chương trình không gặp lỗi chạy, kiểu dữ liệu đúng và kết quả có vẻ liên quan, song vẫn **sai so với đặc tả**.

Đây là ranh giới cần phân biệt khi học khoa học máy tính: **độ đúng không được xác định bởi cảm giác kết quả có vẻ ổn, mà bởi việc hành vi chương trình có đáp ứng yêu cầu đã được phát biểu chính xác hay không**. Nhiều lỗi nghiêm trọng trong phần mềm xuất phát từ một nhánh xử lý “hợp lý” ở ví dụ thường gặp nhưng không thỏa điều kiện biên, trường hợp trùng lặp, dữ liệu rỗng hoặc trạng thái thay đổi đồng thời.

Bài học thuộc chương **Độ đúng chương trình** trong học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung đặt nền cho tư duy tính toán, biểu diễn thông tin, logic, đặc tả, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời liên hệ các khái niệm với hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **đúng so với đặc tả** là gì và vì sao kết quả trông hợp lý không đủ.
2. Phân biệt **yêu cầu**, **đặc tả**, **cài đặt**, **bằng chứng kiểm thử** và **chứng minh**.
3. Viết tiền điều kiện, hậu điều kiện và quy tắc xử lý lỗi cho một hàm nhỏ.
4. Tìm **phản ví dụ** bác bỏ một khẳng định “đúng với mọi đầu vào hợp lệ”.
5. Phân biệt **tính đúng bộ phận**, **tính đúng toàn phần**, **tính kết thúc** và các yêu cầu hiệu năng.
6. Dùng bất biến vòng lặp, lập luận quy nạp và kiểm thử thuộc tính để kiểm chứng thuật toán.
7. Nhận ra sai lầm do giả định ngầm, so sánh số thực, thay đổi dữ liệu, ràng buộc nghiệp vụ và đồng thời.
8. Biết chọn loại bằng chứng phù hợp: thử nghiệm, kiểm thử tích hợp, phân tích tĩnh, kiểm chứng hợp đồng hay chứng minh hình thức.

## 2. Độ đúng là quan hệ giữa chương trình và đặc tả

### 2.1. Ba thành phần phải phân biệt

- **Yêu cầu** (*requirement*): điều người dùng hoặc hệ thống cần, thường được diễn đạt bằng ngôn ngữ tự nhiên. Ví dụ: “Tìm bản ghi của người dùng trong thời gian ngắn”.
- **Đặc tả** (*specification*): mô tả chính xác hơn **đầu vào hợp lệ**, **đầu ra/biến đổi trạng thái đúng**, **lỗi** và các điều kiện liên quan. Ví dụ: “Với danh sách bản ghi, trả chỉ số nhỏ nhất có `user_id` bằng khóa yêu cầu; nếu không có trả `-1`; không sửa danh sách”.
- **Cài đặt** (*implementation*): thuật toán và chương trình thực sự làm gì.

Một chương trình có thể **đúng theo một đặc tả nhưng vẫn không đáp ứng nhu cầu thực** nếu đặc tả được viết sai hoặc thiếu. Vì vậy ta cần hai hướng kiểm tra bổ sung:

| Câu hỏi | Trọng tâm |
|---|---|
| Ta đã đặc tả **đúng điều cần xây dựng** chưa? | Xác nhận yêu cầu, nhu cầu và ngữ cảnh sử dụng (*validation*) |
| Ta đã xây dựng **đúng theo đặc tả** chưa? | Kiểm chứng cài đặt, tính đúng và các cam kết (*verification*) |

Trong thực tế, hai khái niệm có thể được dùng với sắc thái khác nhau giữa các chuẩn và tổ chức, nhưng phân biệt về **đúng mục tiêu** và **đúng hợp đồng** luôn hữu ích.

### 2.2. Đúng với những đầu vào nào?

Giả sử \(D\) là tập giá trị chương trình có thể tiếp nhận, \(P(x)\) là điều kiện đầu vào hợp lệ, \(C\) là chương trình và \(Q(x,y)\) là quan hệ đúng giữa đầu vào \(x\) và kết quả \(y\).

Với chương trình tính toán thuần túy, một cam kết độ đúng điển hình là:

\[
\forall x\in D,\quad
P(x)\Rightarrow\bigl(C(x)\text{ kết thúc và }Q(x,C(x))\bigr).
\]

Đây là cam kết **tính đúng toàn phần** cho tất cả đầu vào hợp lệ trong mô hình thực thi được xét. Nếu chỉ yêu cầu “nếu kết thúc thì kết quả đúng”, đó là **tính đúng bộ phận**, yếu hơn.

Chú ý hai giới hạn:

1. **Miền hợp lệ phải rõ:** “hàm tìm kiếm nhị phân đúng” không có nghĩa hàm đúng trên một dãy bất kỳ; thường cần tiền điều kiện dãy **đã sắp xếp**.
2. **Quan hệ \(Q\) phải đầy đủ:** “trả một số nguyên” chỉ kiểm tra hình dạng kết quả, không chứng minh đó là đáp án bài toán.

### 2.3. Đặc tả cho trạng thái thay đổi

Không phải chương trình nào cũng chỉ nhận đầu vào và trả giá trị. Một giao dịch ngân hàng, bộ lập lịch hay thao tác với tệp còn thay đổi trạng thái.

Ta có thể mô tả:

\[
(x,s_{\text{trước}})\longrightarrow(y,s_{\text{sau}}),
\]

trong đó \(x\) là yêu cầu, \(s\) là trạng thái hệ thống, \(y\) là phản hồi.

Độ đúng phải xét **cả kết quả và tác dụng phụ**. Ví dụ chuyển 100 đơn vị từ A sang B phải thỏa quy tắc về số dư và bảo toàn tổng tiền trong phạm vi giao dịch, không chỉ trả thông báo “thành công”.

Một hàm trả tổng đúng nhưng âm thầm xóa dữ liệu đầu vào vẫn sai nếu đặc tả yêu cầu không thay đổi dữ liệu.

## 3. Vì sao “có vẻ hợp lý” chưa đủ?

### 3.1. Kết quả đúng kiểu nhưng sai ý nghĩa

Xét yêu cầu: “Tìm vị trí **đầu tiên** của `x` trong dãy số nguyên; nếu không có trả `-1`”.

Đoạn mã sau trông tự nhiên:

~~~python
def tim_vi_tri_bat_ky(a: list[int], x: int) -> int:
    result = -1
    for i, value in enumerate(a):
        if value == x:
            result = i
    return result
~~~

Thử trên `[4, 1, 7]` với `x=1`, chương trình trả `1` và **có vẻ đúng**. Nhưng với `[2, 2, 5]` và `x=2`, chương trình trả `1` thay vì `0`: nó lấy **lần cuối**, không phải lần đầu.

Vấn đề không nằm ở cú pháp mà ở **hành vi chương trình khác đặc tả**. Một bản sửa đơn giản:

~~~python
def tim_vi_tri_dau_tien(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1


assert tim_vi_tri_dau_tien([2, 2, 5], 2) == 0
assert tim_vi_tri_dau_tien([], 2) == -1
assert tim_vi_tri_dau_tien([4, 1, 7], 1) == 1
~~~

Câu lệnh `return` ngay khi gặp khớp bảo đảm không xét tiếp các vị trí lớn hơn. Nhưng để kết luận đúng cho **mọi dãy hữu hạn** hợp lệ, ta còn cần giải thích tại sao chỉ số đầu tiên được chọn và tại sao thuật toán kết thúc; sẽ làm ở phần sau.

### 3.2. Kết quả đúng trên một số ví dụ không chứng minh đúng tổng quát

Một lập trình viên có thể chạy 1.000 bộ dữ liệu và không thấy lỗi. Điều này mang lại **bằng chứng thực nghiệm**, nhưng không có nghĩa:

\[
\forall x\in I,\quad Correct(x).
\]

Chỉ cần **một đầu vào hợp lệ** làm chương trình sai là đủ bác bỏ mệnh đề phổ quát. Với ví dụ ở trên, dãy chứa hai lần xuất hiện mục tiêu là phản ví dụ.

Cần lưu ý các bài toán có **nhiều đáp án hợp lệ**: đôi khi không thể so sánh trực tiếp kết quả với một hằng số cố định. Ví dụ tìm một đường đi ngắn nhất có thể có nhiều đường đi cùng độ dài; một thuật toán trả đường khác với ví dụ tham chiếu vẫn đúng nếu đáp ứng hậu điều kiện.

### 3.3. Hình thức đúng không thay thế nội dung đúng

Một chương trình có thể:

- Được biên dịch thành công.
- Không ném ngoại lệ trong các ca đã thử.
- Tuân thủ quy tắc định dạng mã.
- Trả dữ liệu đúng kiểu.
- Chạy nhanh.
- Vượt qua một bộ kiểm thử thiếu trường hợp biên.

Tất cả những điều trên **có giá trị riêng**, nhưng không đủ để chứng minh hành vi đáp ứng đặc tả. Ngược lại, một chương trình có thể **đúng về kết quả** nhưng quá chậm hoặc dùng quá nhiều bộ nhớ để đáp ứng yêu cầu vận hành. Nếu hiệu năng là một phần của đặc tả, nó cũng phải được kiểm tra.

## 4. Từ câu tự nhiên đến hợp đồng có thể kiểm chứng

Một đặc tả tốt không chỉ ghi tên hàm, kiểu dữ liệu và ví dụ. Nó cần trả lời:

| Thành phần | Câu hỏi | Ví dụ tìm kiếm lần đầu |
|---|---|---|
| Đầu vào | Có những giá trị gì? | Dãy hữu hạn số nguyên và mục tiêu nguyên |
| Điều kiện hợp lệ | Dữ liệu phải thỏa gì? | Có thể rỗng, trùng, không cần sắp xếp |
| Đầu ra | Trả dạng nào? | Chỉ số không âm hoặc `-1` |
| Hậu điều kiện | Điều gì làm kết quả đúng? | Chỉ số nhỏ nhất có giá trị bằng mục tiêu |
| Trường hợp đặc biệt | Không có kết quả thì sao? | Trả `-1` |
| Tác dụng phụ | Dữ liệu có thể thay đổi không? | Không sửa danh sách |
| Lỗi | Đầu vào không hợp lệ xử lý thế nào? | Lỗi kiểu dữ liệu theo hợp đồng API |
| Tài nguyên | Có giới hạn gì? | Ví dụ tối đa `n` phép so sánh; bộ nhớ phụ hằng số |

Ta có thể phát biểu hậu điều kiện cụ thể cho kết quả \(y\), dãy \(a\), mục tiêu \(x\):

\[
y=-1 \iff \forall i\in\{0,\ldots,n-1\},\, a_i\ne x,
\]

hoặc nếu \(0\le y<n\):

\[
a_y=x\ \land\ 
\forall j<y,\ a_j\ne x.
\]

Các công thức này **phân biệt được** đáp án `0` với đáp án `1` trên dãy `[2,2,5]`. Mệnh đề đơn giản “`a[y] == x`” thì không làm được điều đó.

### 4.1. Tiền điều kiện và hậu điều kiện

**Tiền điều kiện** (*precondition*) là điều được bảo đảm trước khi lời gọi được thực hiện theo hợp đồng; **hậu điều kiện** (*postcondition*) là điều cài đặt phải bảo đảm nếu tiền điều kiện được đáp ứng và thực hiện kết thúc theo mô hình áp dụng.

Ví dụ với phép chia nguyên có dư:

~~~text
DIVMOD(a, b)

REQUIRES:
    a là số nguyên không âm
    b là số nguyên dương

ENSURES:
    trả (q, r) nguyên sao cho:
        a = b*q + r
        0 <= r < b

SIDE EFFECTS:
    không thay đổi a, b
~~~

Chỉ nói “trả thương và dư” thiếu ràng buộc đủ quan trọng để phân biệt các cặp sai. Với `a=17`, `b=5`, kết quả `(2,7)` thỏa phương trình `17=5*2+7` nhưng **vi phạm** `0<=r<5`. Kết quả đúng là `(3,2)` theo hợp đồng này.

### 4.2. Ghi rõ giả định thay vì âm thầm thêm

Ví dụ thuật toán tìm kiếm nhị phân cần dãy được sắp xếp. Nếu người sử dụng cung cấp dãy chưa sắp xếp, có ba thiết kế khác nhau:

1. **Tiền điều kiện rõ ràng:** hàm lõi được phép giả định dãy sắp xếp; người gọi chịu trách nhiệm.
2. **Xác thực và từ chối:** hàm kiểm tra dãy, báo lỗi nếu sai thứ tự.
3. **Biến đổi đầu vào:** hàm tự sắp xếp hoặc tạo bản sao đã sắp xếp, nhưng phải thay đổi đặc tả về **ý nghĩa chỉ số**, tính ổn định, bộ nhớ và chi phí.

Không được coi ba phương án tương đương. Nếu kết quả là vị trí **trong dãy gốc**, tự sắp xếp làm mất ý nghĩa chỉ số nếu không giữ ánh xạ ngược.

### 4.3. Không có một đặc tả duy nhất cho mọi ngữ cảnh

Cùng bài toán tìm kiếm, “trả **bất kỳ vị trí nào**”, “trả vị trí **đầu tiên**” hoặc “trả **tất cả vị trí**” đều là đặc tả hợp lệ về mặt thiết kế. Độ đúng chỉ có ý nghĩa **sau khi chọn hợp đồng cụ thể**. Muốn giải quyết nhu cầu thực, hợp đồng phải phản ánh ý định của người dùng và các bên liên quan, không phải lựa chọn tùy tiện cho dễ viết mã.

## 5. Tính đúng bộ phận, tính đúng toàn phần và điều kiện dừng

Một chương trình có thể trả đáp án đúng **nếu dừng**, nhưng không bao giờ dừng trên một số đầu vào. Khi đó, theo hợp đồng yêu cầu hoàn tất, chương trình chưa đạt độ đúng toàn phần.

### 5.1. Bộ ba Hoare

Một cách mô tả lập luận về chương trình là **bộ ba Hoare**:

\[
\{P\}\ C\ \{Q\}.
\]

- \(P\): tiền điều kiện.
- \(C\): chương trình hoặc đoạn lệnh.
- \(Q\): hậu điều kiện.

Theo cách diễn giải phổ biến trong logic Hoare, bộ ba này thường thể hiện **tính đúng bộ phận**: nếu trạng thái trước thỏa \(P\) và chương trình \(C\) kết thúc bình thường thì trạng thái sau thỏa \(Q\).

Để có **tính đúng toàn phần**, cần thêm chứng minh \(C\) **kết thúc** trên mọi trạng thái thỏa \(P\), hoặc đặc tả rõ những loại kết thúc/lỗi được chấp nhận.

### 5.2. Ví dụ vòng lặp không dừng

~~~python
def dua_ve_khong(n: int) -> int:
    while n != 0:
        n -= 1
    return n
~~~

Nếu `n=3`, hàm trả `0`. Nhưng với `n=-1` trong mô hình số nguyên không giới hạn, chuỗi biến là `-1, -2, -3, ...` và không bao giờ bằng 0.

Mệnh đề “**nếu hàm kết thúc thì kết quả bằng 0**” có thể đúng, nhưng mệnh đề “**hàm trả 0 với mọi số nguyên**” sai.

Hai phương án sửa phải xuất phát từ đặc tả:

- Nếu đầu vào hợp lệ chỉ là số nguyên **không âm**, hãy khai báo/kiểm tra điều kiện đó, và chứng minh đại lượng `n` giảm về 0.
- Nếu mọi số nguyên đều hợp lệ, cần xác định mong muốn với số âm và sửa thuật toán, chẳng hạn tăng số âm dần về 0.

**Không nên ngầm sửa bài toán bằng cách từ chối dữ liệu mà đặc tả ban đầu cho phép.** Điều kiện hợp lệ phải được xác nhận như một phần hợp đồng.

### 5.3. Chương trình chạy nhanh vẫn có thể sai

Hàm:

~~~python
def tim_kiem_rat_nhanh(a: list[int], x: int) -> int:
    return 0
~~~

luôn dừng sau một bước, dùng bộ nhớ hằng số, nhưng sai với hầu hết đầu vào. **Độ phức tạp thấp không chứng minh tính đúng**. Ngược lại, một hàm tìm kiếm tuyến tính đúng có thể chưa đạt mục tiêu hiệu năng nếu đặc tả đòi độ trễ nghiêm ngặt trên cơ sở dữ liệu cực lớn.

Đúng về **giá trị đầu ra**, đúng về **trạng thái hệ thống**, đúng về **điều kiện dừng** và đáp ứng **giới hạn tài nguyên** là các cam kết cần được xem xét riêng, rồi kết hợp theo yêu cầu.

## 6. Chứng minh tính đúng của thuật toán tìm vị trí đầu tiên

Để thấy sự khác biệt giữa “chạy vài ví dụ thấy đúng” và “có lập luận đúng cho cả miền”, hãy chứng minh thuật toán tìm kiếm tuyến tính ở phần 3.

### 6.1. Bất biến vòng lặp

Bất biến (*loop invariant*) khi sắp xét vị trí \(i\) là:

\[
I(i):\quad
0\le i\le n
\quad\land\quad
\forall j\in\{0,\ldots,i-1\},\ a_j\ne x.
\]

Diễn đạt: “Trong toàn bộ phần dãy đã duyệt **trước \(i\)**, chưa có phần tử nào bằng \(x\).”

**Khởi tạo:** Trước lượt đầu, \(i=0\); chưa có vị trí nào được xét, nên điều kiện về các phần tử trước \(i\) đúng.

**Bảo toàn:** Nếu \(a_i=x\), thuật toán trả ngay. Nếu không khớp, ta biết thêm \(a_i\ne x\); do đó trước lần xét \(i+1\), tất cả phần tử ở các vị trí nhỏ hơn \(i+1\) đều khác \(x\).

**Kết thúc qua nhánh tìm thấy:** Nếu trả \(i\), ta có \(a_i=x\) và bất biến nói không phần tử nào trước \(i\) bằng \(x\). Vì vậy \(i\) là **vị trí đầu tiên**.

**Kết thúc khi hết dãy:** Nếu đã duyệt mọi chỉ số \(0\) đến \(n-1\) mà không khớp, bất biến cho biết không có \(x\) trong dãy; kết quả \(-1\) là đúng.

### 6.2. Chứng minh kết thúc

Khi dùng dạng vòng `while`, có thể đặt đại lượng giảm:

\[
V=n-i.
\]

Khi vòng lặp còn tiếp tục, \(i<n\), nên \(V\) là số nguyên dương. Sau một lượt không trả kết quả, \(i\) tăng 1, nên \(V\) giảm 1. Không tồn tại dãy vô hạn các số nguyên không âm giảm nghiêm ngặt. Thuật toán vì vậy kết thúc sau nhiều nhất \(n\) lượt xét phần tử.

Kết hợp **bất biến + hậu điều kiện + kết thúc**, ta có lập luận về tính đúng toàn phần trên miền dãy hữu hạn với phép truy cập và so sánh được giả định kết thúc.

### 6.3. Một ví dụ tìm kiếm nhị phân: đúng khi nào?

Cho dãy số nguyên **đã sắp xếp không giảm**. Hàm tìm vị trí đầu tiên có giá trị bằng \(x\):

~~~python
def lower_bound_first(a: list[int], x: int) -> int:
    # Tiền điều kiện: a được sắp xếp không giảm.
    left, right = 0, len(a)

    while left < right:
        mid = (left + right) // 2
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid

    if left < len(a) and a[left] == x:
        return left
    return -1
~~~

**Bất biến để tìm cận dưới:** mọi vị trí nhỏ hơn `left` đều chứa giá trị nhỏ hơn `x`; mọi vị trí từ `right` đến cuối dãy đều có giá trị không nhỏ hơn `x`. Vị trí cận dưới còn nằm giữa hai biên.

**Đại lượng giảm:** `right-left` không âm và giảm nghiêm ngặt khi còn lặp, bởi `mid` nằm trong đoạn `[left,right)`; nhánh trái đặt `left=mid+1`, nhánh phải đặt `right=mid`.

**Hậu điều kiện:** khi `left==right`, đó là vị trí đầu tiên có phần tử không nhỏ hơn `x`, hoặc vị trí `n`. Nếu vị trí ấy thật sự chứa `x`, trả về; nếu không có `x`, trả `-1`.

Cách này có thời gian lõi `O(log(n+1))`, nhưng **độ đúng phụ thuộc tiền điều kiện sắp xếp**. Trên dãy `[2, 1]` với `x=2`, thuật toán có thể trả `-1` dù số 2 tồn tại. Do đó không thể chứng minh đúng trên mọi dãy chưa sắp xếp.

## 7. Ví dụ thứ hai: sắp xếp đúng không chỉ là “trông có thứ tự”

Đặc tả của hàm sắp xếp không chỉ yêu cầu đầu ra tăng dần. Với đầu vào là dãy \(a\), kết quả \(b\) cần thỏa **ít nhất hai thuộc tính độc lập**:

1. **Thứ tự:** \(b_i\le b_{i+1}\) với mọi vị trí liền kề hợp lệ.
2. **Bảo toàn đa tập phần tử:** Với mọi giá trị \(v\), số lần \(v\) xuất hiện trong \(b\) bằng số lần \(v\) xuất hiện trong \(a\).

Ngoài ra có thể cần **tính ổn định** (các phần tử có khóa bằng nhau giữ thứ tự tương đối), không sửa đầu vào, hoặc đáp ứng giới hạn bộ nhớ.

### 7.1. Một “thuật toán” trả dãy tăng dần nhưng sai

~~~python
def sap_xep_gia(a: list[int]) -> list[int]:
    return list(range(len(a)))
~~~

Với `a=[8,3,5]`, hàm trả `[0,1,2]`, nhìn qua **đã được sắp xếp**, nhưng không giữ các giá trị gốc. Nó chỉ thỏa thuộc tính thứ tự; sai thuộc tính bảo toàn đa tập.

Một ví dụ tinh vi hơn:

~~~python
def sap_xep_mat_trung(a: list[int]) -> list[int]:
    return sorted(set(a))


print(sap_xep_mat_trung([3, 1, 3]))  # [1, 3]
~~~

Kết quả tăng dần, nhưng làm **mất một số 3**. Nếu nghiệp vụ cần tập giá trị phân biệt thì hàm có thể phù hợp; nếu nghiệp vụ yêu cầu sắp xếp **danh sách giữ nguyên số lần xuất hiện**, hàm sai.

### 7.2. Thuộc tính kiểm chứng một phép sắp xếp

Một cách viết phép kiểm tra, cho dữ liệu nguyên có thể so sánh được:

~~~python
from collections import Counter


def ket_qua_sap_xep_hop_le(a: list[int], b: list[int]) -> bool:
    sorted_ok = all(b[i] <= b[i + 1] for i in range(len(b) - 1))
    same_multiset = Counter(a) == Counter(b)
    return sorted_ok and same_multiset


assert ket_qua_sap_xep_hop_le([3, 1, 3], [1, 3, 3])
assert not ket_qua_sap_xep_hop_le([3, 1, 3], [1, 3])
assert not ket_qua_sap_xep_hop_le([3, 1, 3], [1, 3, 4])
~~~

Đây là một **bộ kiểm tra thuộc tính** cho kiểu dữ liệu và đặc tả đã nêu, không phải bản chứng minh mọi thuật toán sắp xếp đều đúng. Nó cũng không kiểm tra tính ổn định, thay đổi đầu vào hay cách xử lý đối tượng không so sánh được.

### 7.3. Đặc tả thiếu một thuộc tính có thể hợp thức hóa lỗi

Nếu tài liệu chỉ ghi “trả về một dãy tăng dần”, hàm trả `[0,1,2]` có thể thỏa **văn bản thiếu chặt chẽ** nhưng không đáp ứng ý định của người dùng. Do vậy cần kiểm tra cả **độ đúng của đặc tả so với nhu cầu thực**, không chỉ tính đúng của chương trình so với vài điều kiện đã viết.

Đặc tả thường thiếu những từ quan trọng như “đầu tiên”, “giữ nguyên”, “duy nhất”, “với mọi”, “không vượt quá”, “ổn định” hoặc “ngay cả khi đầu vào rỗng”. Những từ ấy có thể làm thay đổi hoàn toàn phép kiểm tra đúng/sai.

## 8. Phản ví dụ: công cụ nhanh nhất để bác bỏ tính đúng tổng quát

Một tuyên bố như:

\[
\forall x\in I,\quad Correct(C,x)
\]

sẽ sai nếu tìm được **một** \(x\in I\) mà `Correct(C,x)` không đúng. Đầu vào này gọi là **phản ví dụ** (*counterexample*).

### 8.1. Chọn phản ví dụ từ đâu?

Đừng chỉ thử dữ liệu thuận lợi. Hãy khai thác những đặc tính thường bị bỏ qua:

| Nhóm đầu vào | Ví dụ | Lỗi thường lộ ra |
|---|---|---|
| Rỗng | `[]` | Truy cập sai chỉ số, quên đầu ra rỗng |
| Một phần tử | `[7]` | Sai điều kiện biên hoặc khởi tạo |
| Trùng lặp | `[2,2,5]` | Nhầm lần đầu/lần cuối, đếm thiếu |
| Không có đáp án | Tìm `9` trong `[1,4]` | Trả chỉ số mặc định không hợp lệ |
| Giá trị âm/0 | `[-3,0,5]` | Giả định ngầm rằng số dương |
| Cận số lớn | Giá trị sát giới hạn kiểu nguyên | Tràn số hoặc sai so sánh |
| Thứ tự đặc biệt | Dãy tăng, giảm, toàn phần tử bằng nhau | Giả định thứ tự, vòng lặp không tiến triển |
| Nhiều nghiệm hợp lệ | Hai đường ngắn nhất bằng nhau | Bộ kiểm thử chỉ chấp nhận một đáp án |
| Dữ liệu đồng thời thay đổi | Một bản ghi bị sửa giữa kiểm tra và ghi | Lỗi tranh chấp, mất cập nhật |
| Giá trị đặc biệt | `NaN`, `NULL`, múi giờ khác nhau | So sánh có ngữ nghĩa bất ngờ |

Một phản ví dụ **phải thuộc miền mà lời cam kết bao phủ**. Nếu đặc tả yêu cầu dãy đã sắp xếp, đưa một dãy chưa sắp xếp chỉ cho thấy dữ liệu vi phạm tiền điều kiện; nó không bác bỏ tính đúng của thuật toán trên miền hợp lệ. Tuy nhiên, nó có thể bác bỏ **một cam kết khác** nếu API cũng hứa sẽ tự xử lý dữ liệu sai thứ tự.

### 8.2. Thu nhỏ phản ví dụ

Giả sử kiểm thử phát hiện lỗi trên dãy 10.000 phần tử có mục tiêu xuất hiện nhiều lần. Có thể thu nhỏ dần thành `[2,2]`, mục tiêu `2`; hàm sai trả `1` thay vì `0`.

Một phản ví dụ nhỏ thường:

- Dễ đọc, dễ kiểm tra bằng tay.
- Làm rõ giả định bị vi phạm.
- Giúp tạo kiểm thử hồi quy (*regression test*).
- Tách lỗi thuật toán khỏi những chi tiết dữ liệu không liên quan.

**Không đánh giá phản ví dụ bằng việc “nó hiếm gặp”.** Nếu trường hợp ấy thuộc miền đầu vào và làm sai cam kết, thuật toán chưa đúng toàn phần trên miền đó. Nếu hệ thống có yêu cầu thống kê, xác suất xuất hiện có thể ảnh hưởng ưu tiên sửa lỗi, nhưng không biến kết quả sai thành đúng.

## 9. Kiểm thử phải dựa trên đặc tả, không dựa trên cảm giác

Kiểm thử là cách cung cấp **bằng chứng** rằng chương trình hành xử đúng trong các trường hợp đã xét. Muốn có giá trị, mỗi ca kiểm thử phải có **tiêu chuẩn đánh giá** (*test oracle*) cho biết kết quả nào được chấp nhận.

Ví dụ:

~~~python
result = tim_vi_tri_dau_tien([2, 2, 5], 2)

# Kiểm tra yếu: đúng kiểu và trỏ tới một phần tử khớp.
assert isinstance(result, int)
assert result >= 0
assert [2, 2, 5][result] == 2

# Kiểm tra theo đặc tả "lần đầu": mạnh hơn và phát hiện sai khác.
assert result == 0
~~~

Ba kiểm tra đầu đều chấp nhận kết quả `1`, dù sai yêu cầu “đầu tiên”. Một bộ kiểm thử có thể **vượt qua tất cả ca đã viết nhưng vẫn bỏ lọt lỗi** khi phép kiểm tra quá yếu.

### 9.1. Kiểm thử ví dụ và kiểm thử thuộc tính

- **Kiểm thử ví dụ** (*example-based tests*): chọn đầu vào cụ thể, xác định kết quả hoặc điều kiện đầu ra cụ thể.
- **Kiểm thử thuộc tính** (*property-based testing*): tạo nhiều đầu vào hợp lệ và kiểm tra **một quan hệ tổng quát** phải đúng với mọi kết quả.
- **Kiểm thử hồi quy** (*regression testing*): giữ lại ca đã phát hiện lỗi để ngăn lỗi tái diễn sau khi sửa hoặc mở rộng mã.

Ví dụ thuộc tính của hàm tìm kiếm lần đầu:

~~~python
def dung_dac_ta_tim_dau_tien(a: list[int], x: int, y: int) -> bool:
    if y == -1:
        return all(value != x for value in a)
    return (
        0 <= y < len(a)
        and a[y] == x
        and all(value != x for value in a[:y])
    )


def kiem_thu_mot_mau(a: list[int], x: int) -> None:
    ban_dau = a.copy()
    y = tim_vi_tri_dau_tien(a, x)
    assert dung_dac_ta_tim_dau_tien(a, x, y)
    assert a == ban_dau


kiem_thu_mot_mau([], 1)
kiem_thu_mot_mau([2, 2, 5], 2)
kiem_thu_mot_mau([-1, 0, 3], 9)
~~~

Ở đây, **bộ kiểm tra thuộc tính** cũng là mã có thể chứa lỗi. Muốn tăng mức tin cậy, cần diễn đạt thuộc tính độc lập với thuật toán được thử và kiểm tra những trường hợp biên trong chính bộ kiểm tra.

### 9.2. Kiểm thử biến hình khi khó biết đáp án chính xác

Với các phép tính phức tạp, đôi khi không dễ biết ngay kết quả đúng cho một đầu vào lớn. Có thể dùng **quan hệ biến hình** (*metamorphic relations*) giữa nhiều lượt chạy.

Ví dụ với hàm đếm tần suất của danh sách:

- Hoán vị thứ tự đầu vào **không được** làm thay đổi số lần xuất hiện của mỗi giá trị.
- Ghép thêm một phần tử `x` phải làm số đếm của `x` tăng đúng 1, các giá trị khác giữ nguyên.
- Tần suất của mọi khóa cộng lại bằng độ dài danh sách đầu vào.

Với thuật toán tìm đường đi ngắn nhất trên đồ thị không trọng số, khi **thêm một cạnh**, độ dài đường đi ngắn nhất giữa hai đỉnh đã kết nối **không thể tăng**, miễn là biểu diễn đồ thị và ý nghĩa cạnh không đổi.

Các quan hệ biến hình rất hữu ích khi chưa có bộ đáp án mẫu lớn, nhưng **không tự chứng minh toàn bộ cài đặt đúng**: hai kết quả đều sai vẫn có thể vô tình thỏa một quan hệ.

### 9.3. Phân lớp tương đương và giá trị biên

Nếu đầu vào hợp lệ của một hàm là số lượng từ 1 đến 100, các lớp cần xét gồm: hợp lệ ở giữa, đúng cận dưới, đúng cận trên, ngay ngoài cận, sai kiểu, giá trị thiếu. Với dãy, thêm các lớp: rỗng, một phần tử, trùng lặp, chưa sắp xếp, nhiều đáp án.

**Một điều kiện biên thay đổi có thể làm đổi đáp án đúng:** `n < 10` và `n <= 10` khác nhau tại đúng `n=10`. Do đó dùng các ca sát biên thường hiệu quả hơn chỉ chọn giá trị điển hình.

### 9.4. Kiểm thử đơn vị, tích hợp và từ đầu đến cuối

Một hàm có thể đúng khi chạy độc lập nhưng sai khi kết nối với hệ thống:

| Mức kiểm thử | Ví dụ câu hỏi |
|---|---|
| Đơn vị (*unit*) | Hàm tìm kiếm trả đúng chỉ số theo đặc tả chưa? |
| Tích hợp (*integration*) | Dữ liệu từ API có được giải mã thành đúng kiểu và thứ tự không? |
| Từ đầu đến cuối (*end-to-end*) | Người dùng nhận đúng bản ghi, đúng quyền truy cập, đúng trạng thái không? |
| Tính chất phi chức năng | Hệ thống đáp ứng độ trễ, tính toàn vẹn, giới hạn bộ nhớ theo yêu cầu không? |
| Kiểm thử chịu tải, lỗi | Khi timeout, mất mạng hoặc tranh chấp, có phá vỡ hợp đồng không? |

Kiểm thử tốt cần bao phủ nhiều lớp vì lỗi có thể nằm trong **giả định giao tiếp giữa các thành phần**, không chỉ trong thuật toán lõi.

## 10. Phân tích tĩnh, chứng minh và giới hạn của bằng chứng

### 10.1. Các loại bằng chứng trả lời những câu hỏi khác nhau

| Phương pháp | Cho biết điều gì? | Giới hạn cần hiểu |
|---|---|---|
| Chạy ví dụ và so kết quả | Chương trình đúng ở những ca đã thử theo phép kiểm tra | Không bao phủ mọi đầu vào |
| Kiểm thử thuộc tính, fuzzing | Khám phá nhiều dữ liệu và phản ví dụ | Có thể bỏ sót trường hợp; phụ thuộc cách sinh và oracle |
| Kiểm thử tích hợp | Các thành phần phối hợp đúng ở các tình huống đã chạy | Môi trường thử có thể khác môi trường thật |
| Phân tích tĩnh, kiểm tra kiểu | Phát hiện một số lớp lỗi mà không cần chạy | Không chứng minh đầy đủ mọi hành vi |
| Bất biến, quy nạp, bộ ba Hoare | Giải thích vì sao thuộc tính đúng cho cả lớp đầu vào trong mô hình | Cần giả định và lập luận chính xác |
| Kiểm chứng mô hình (*model checking*) | Xét hữu hạn hoặc biểu diễn trạng thái theo mô hình và tìm phản ví dụ | Độ đúng chỉ được bảo đảm trong mô hình và phạm vi đã xét |
| Chứng minh hình thức | Chứng minh thuộc tính được hình thức hóa từ tiên đề và quy tắc | Không tự bảo đảm đặc tả đã phản ánh đúng ý định |

**Không có phương pháp nào thay được việc đặc tả đúng vấn đề.** Một chương trình được chứng minh đáp ứng một hợp đồng thiếu điều kiện bảo mật vẫn có thể vi phạm yêu cầu bảo mật thực tế.

### 10.2. Đọc một chứng minh phải kiểm tra giả định

Một lời chứng minh tìm kiếm nhị phân có thể dùng câu:

> Vì dãy đã sắp xếp, nếu `a[mid] < x` thì mọi vị trí phía trái cũng nhỏ hơn `x`.

Lập luận này **đúng khi tiền điều kiện sắp xếp được bảo đảm**. Nó không đúng với dãy bất kỳ. Chứng minh không “làm phép thuật”; nó áp dụng quy tắc logic cho các giả định đã nêu.

Khi đọc hoặc viết chứng minh, hãy tự hỏi:

1. **Mô hình dữ liệu** là gì? Số nguyên toán học hay số nguyên cố định có thể tràn?
2. **Tiền điều kiện** được bảo đảm bởi ai?
3. **Lời gọi phụ** có kết thúc và tuân thủ hợp đồng không?
4. **Môi trường** có ổn định trong lúc tính không?
5. Thuộc tính được chứng minh là **đúng bộ phận** hay đã gồm tính kết thúc?
6. Có xét **ngoại lệ**, giá trị không hợp lệ và tác dụng phụ theo đúng yêu cầu không?

### 10.3. Khi đặc tả không thể quyết định tự động

Với chương trình tùy ý, không tồn tại một công cụ tổng quát luôn quyết định đúng việc chương trình có dừng trên mọi đầu vào hay không — đây là nội dung của **bài toán dừng** (*halting problem*). Vì vậy, kiểm chứng chương trình thực tế thường chọn **phạm vi, kiểu dữ liệu, cấu trúc chương trình và thuộc tính cụ thể** có thể phân tích được.

Không nên suy từ giới hạn này rằng “không thể chứng minh thuật toán nào đúng”. Rất nhiều thuật toán cụ thể có bất biến, quy nạp, đại lượng giảm hoặc chứng minh theo cấu trúc dữ liệu đủ rõ để đạt kết luận chặt chẽ trong miền đã định nghĩa.

## 11. Ví dụ nghiệp vụ: kết quả tiền trông hợp lý nhưng sai quy tắc làm tròn

Một dịch vụ tính chiết khấu có thể trả ra con số rất gần với kỳ vọng của người dùng, nhưng đúng/sai phụ thuộc **công thức và quy tắc làm tròn được quy định**.

Giả sử đặc tả minh họa:

- `subtotal_vnd` là số nguyên không âm (đơn vị VND).
- `discount_percent` là số nguyên từ 0 đến 100.
- Tiền giảm bằng phần nguyên của tích `subtotal_vnd * discount_percent / 100`.
- Tiền phải trả bằng tổng trừ tiền giảm; không có tác dụng phụ.

Viết toán học:

\[
D=\left\lfloor\frac{S p}{100}\right\rfloor,
\qquad T=S-D,
\]

với \(S\) là tổng trước giảm, \(p\) là phần trăm giảm.

~~~python
def tong_tien_sau_giam(subtotal_vnd: int, discount_percent: int) -> int:
    if type(subtotal_vnd) is not int or subtotal_vnd < 0:
        raise ValueError("subtotal_vnd phải là số nguyên không âm")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent phải là số nguyên từ 0 đến 100")

    discount_vnd = subtotal_vnd * discount_percent // 100
    return subtotal_vnd - discount_vnd


assert tong_tien_sau_giam(105, 10) == 95
assert tong_tien_sau_giam(100, 0) == 100
assert tong_tien_sau_giam(100, 100) == 0
~~~

Một cách cài đặt khác:

~~~python
def tinh_kieu_khac(subtotal_vnd: int, discount_percent: int) -> int:
    return subtotal_vnd * (100 - discount_percent) // 100


print(tinh_kieu_khac(105, 10))  # 94
~~~

Hàm thứ hai **có vẻ hợp lý**, vì lấy 90% của 105, nhưng theo hợp đồng đã chọn nó sai: phải **làm tròn tiền giảm trước**, không làm tròn trực tiếp tổng sau giảm.

**Bài học:** “94 hay 95 đều gần đúng” không phải cách chấp nhận được khi kết quả nghiệp vụ cần **đúng đến đơn vị tiền** và quy tắc làm tròn đã được định nghĩa. Nếu doanh nghiệp chọn quy tắc khác, đặc tả và ca kiểm thử sẽ thay đổi; không thể phán quyết đúng sai khi chưa biết quy tắc.

### 11.1. Tại sao cần chú ý biểu diễn số?

Với phép tính tiền đòi tính chính xác theo đơn vị nhỏ nhất, số nguyên hoặc kiểu thập phân có quy tắc làm tròn rõ ràng thường phù hợp hơn số thực nhị phân tùy tiện. Ví dụ `0.1+0.2 == 0.3` có thể là `False` trong binary64 vì sai số biểu diễn.

Một bộ kiểm thử dùng `==` trên kết quả của các phép tính số thực xấp xỉ có thể **bác bỏ nhầm** kết quả đủ chính xác, nhưng việc thay mọi phép so sánh bằng dung sai cũng có thể **chấp nhận nhầm** sai lệch nghiệp vụ. Chọn cách so sánh theo miền, đơn vị, mục tiêu chính xác và giới hạn sai số trong đặc tả.

### 11.2. Trường hợp điều kiện đúng trong mã nhưng sai ở hệ thống

Trong hệ thống bán hàng thật, giá có thể được lấy từ cơ sở dữ liệu. Nếu API tính tiền dựa vào trường `unit_price` do trình duyệt gửi và không kiểm tra với nguồn giá có thẩm quyền, phép nhân có thể **đúng về toán học** nhưng **sai về nghiệp vụ và bảo mật**.

Vì vậy, độ đúng cần xét **dữ liệu đầu vào có đáng tin không** và **nguồn nào chịu trách nhiệm xác nhận**, không chỉ những phép toán trên giá trị đã nhận.

## 12. Khi chương trình tương tác với hệ thống: đúng đầu ra chưa đủ

Trong hệ điều hành, mạng và cơ sở dữ liệu, cùng một lời gọi có thể chịu ảnh hưởng của trạng thái bên ngoài, lỗi kết nối, quyền truy cập và việc nhiều tác vụ thực hiện đồng thời. Vì vậy, đặc tả cần làm rõ **đúng trong hoàn cảnh nào, quan sát những gì và bảo đảm đến mức nào**.

### 12.1. Cơ sở dữ liệu: kiểm tra rồi ghi không luôn đúng

Giả sử bảng tồn kho có `stock=1`. Hai yêu cầu mua hàng đến gần nhau:

~~~text
Yêu cầu A                 Yêu cầu B
----------------------    ----------------------
Đọc stock = 1             Đọc stock = 1
Kiểm tra "stock >= 1"     Kiểm tra "stock >= 1"
Đồng ý bán                Đồng ý bán
Ghi stock = 0             Ghi stock = 0
Báo thành công            Báo thành công
~~~

Mỗi luồng riêng lẻ có thể *trông hợp lý*: kiểm tra có hàng rồi bán. Nhưng sau hai giao dịch thành công, hệ thống đã bán **hai đơn vị hàng** khi chỉ có một đơn vị. Nếu quy tắc nghiệp vụ là “không bán vượt tồn kho”, hệ thống **sai về tính toàn vẹn**.

Một cách thể hiện điều kiện ở nơi cập nhật là thao tác có điều kiện, ví dụ về ý tưởng SQL:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = :product_id
  AND stock >= 1;
~~~

Ứng dụng phải kiểm tra **số dòng được cập nhật** trong một giao dịch phù hợp. Nếu không cập nhật dòng nào, không được báo đã mua thành công. Thiết kế đầy đủ còn phải tính đến ràng buộc cơ sở dữ liệu, ghi đơn hàng, rollback, mức cô lập và quy tắc retry. Lệnh mẫu trên **không tự động giải quyết mọi vấn đề giao dịch**.

**Bất biến nghiệp vụ** có thể là:

\[
stock\ge0
\]

và với mỗi đơn hàng đã xác nhận thành công, thay đổi tồn kho tương ứng phải được ghi nhận **đúng một lần** theo hợp đồng.

Một hàm tính số lượng còn lại đúng về số học vẫn có thể làm sai toàn hệ thống nếu các thao tác đọc–ghi không được thực hiện với tính nguyên tử cần thiết.

### 12.2. Mạng: báo thành công không đồng nghĩa thực hiện đúng một lần

Giả sử một dịch vụ nhận yêu cầu “tạo thanh toán”. Máy chủ đã xử lý thành công nhưng gói phản hồi bị mất. Máy khách chờ quá lâu và gửi lại yêu cầu.

Nếu máy chủ thực hiện yêu cầu thêm lần nữa, người dùng có thể bị ghi nhận **hai giao dịch**. Từ góc nhìn mã xử lý một yêu cầu riêng lẻ, mỗi lần xử lý có thể hợp lệ; từ góc nhìn **đặc tả nghiệp vụ**, việc tạo thanh toán hai lần là sai.

Một thiết kế thường dùng **khóa chống lặp** (*idempotency key*) do khách gửi, với quy tắc:

- Cùng khóa và cùng nội dung yêu cầu chỉ được thực hiện tác dụng nghiệp vụ tương ứng theo chính sách đã định.
- Kết quả đã xử lý được lưu hoặc truy xuất để trả nhất quán cho các lần gửi lại.
- Khóa cần có phạm vi, thời hạn, quy tắc xử lý khác nội dung, lỗi và tính nhất quán lưu trữ rõ ràng.

**Không nên kết luận có xử lý “đúng một lần” chỉ vì đã thêm một tham số tên `idempotency_key`.** Đó là thuộc tính đầu–cuối cần có cơ chế lưu và kiểm soát cạnh tranh đúng.

### 12.3. Hệ điều hành: kết quả đúng nhưng rò rỉ tài nguyên

Một thao tác đọc tệp có thể trả nội dung chính xác nhưng không đóng tệp hay giải phóng khóa trong một số nhánh lỗi. Nếu đặc tả bao gồm “không để rò rỉ tài nguyên” hoặc “giải phóng tài nguyên khi thất bại”, chương trình vẫn chưa đúng.

Một cấu trúc quản lý tài nguyên trong Python:

~~~python
def doc_noi_dung(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
~~~

Khối `with` giúp đóng tệp khi rời phạm vi trong nhiều trường hợp, kể cả khi phát sinh ngoại lệ khi đọc. Tuy nhiên độ đúng của hàm vẫn phụ thuộc các điều kiện ngoài mã: quyền truy cập, tệp tồn tại, dữ liệu có thể giải mã UTF-8, tài nguyên còn đủ và hợp đồng về kích thước dữ liệu.

**Phép chứng minh ở mức thuật toán không phủ nhận khả năng môi trường thất bại.** Nó phải nêu các giả định hoặc quy định đường xử lý lỗi.

### 12.4. Quyền truy cập cũng thuộc độ đúng

Một API trả đúng thông tin người dùng yêu cầu, nhưng trả cho **sai người** vì thiếu kiểm tra phân quyền, là sai nếu đặc tả bao gồm bảo mật. Tính đúng không đơn giản là “dữ liệu trả về trùng với bản ghi có ID đã gửi”; nó còn bao gồm **người gọi có quyền xem bản ghi đó** hay không.

Một tiền điều kiện hoặc quy tắc kiểm tra có thể là:

\[
Authorized(user,resource,action).
\]

Nếu điều kiện này không được đáp ứng, kết quả đúng thường là một nhánh từ chối phù hợp, không phải tiếp tục tính và trả nội dung bí mật.

## 13. Có vẻ hợp lý khi chạy, nhưng sai khi bị thay đổi đầu vào hoặc môi trường

### 13.1. Không thể suy ý nghĩa từ tên biến hoặc ví dụ mẫu

Một hàm có tên `is_valid` không được mặc định là “đã xác thực mọi điều kiện”. Nó có thể mới kiểm tra một số trường. Một bảng dữ liệu có cột `status="PAID"` không tự chứng minh mọi tác dụng phụ của thanh toán đã hoàn tất.

Cần dựa vào **hợp đồng có thể kiểm tra**:

- Giá trị được chọn từ nguồn nào?
- Kiểu, miền và thời điểm quan sát là gì?
- Kết quả thành công đi kèm thay đổi trạng thái nào?
- Với dữ liệu thiếu hoặc không nhất quán, hệ thống trả gì?
- Những phần nào do thành phần khác bảo đảm?

### 13.2. Dữ liệu đầu vào ngoài giả định

Một thuật toán tính trung bình:

~~~python
def trung_binh(scores: list[float]) -> float:
    return sum(scores) / len(scores)
~~~

trả đúng với nhiều danh sách không rỗng. Nhưng với `[]`, nó phát sinh lỗi chia cho 0. Đây có phải bug không?

- **Nếu đặc tả cho phép danh sách rỗng** và yêu cầu trả `None`, đây là lỗi.
- **Nếu đặc tả yêu cầu danh sách không rỗng** và người gọi phải bảo đảm điều đó, ví dụ rỗng nằm ngoài miền hợp lệ; cần xem hợp đồng nói gì về vi phạm tiền điều kiện.
- **Nếu API công khai hứa từ chối đầu vào rỗng bằng lỗi rõ ràng**, việc phát sinh ngoại lệ không được xử lý có thể không đáp ứng yêu cầu giao diện.

Không đủ thông tin để kết luận đúng/sai chỉ từ tên hàm hay một lần chạy. Ta cần **miền hợp lệ và quy tắc lỗi**.

### 13.3. Giá trị đặc biệt làm phá các giả định so sánh

Một thuật toán xếp hạng số thực có thể dựa vào luật “hoặc \(x<y\), hoặc \(x=y\), hoặc \(x>y\)”. Luật ấy đúng với các số thực toán học trong thứ tự toàn phần, nhưng không mặc nhiên đúng với `NaN` của số dấu phẩy động IEEE 754: ba phép so sánh này đều có thể trả sai khi có `NaN`.

Do đó một thuật toán sắp xếp được chứng minh đúng theo **thứ tự toàn phần** không tự đúng trên dãy chứa mọi giá trị `float` có thể biểu diễn. Cần quy định rõ miền loại `NaN`, hoặc định nghĩa một phép so sánh có thứ tự toàn phần nhất quán với mục tiêu ứng dụng.

### 13.4. Tràn số nguyên làm đổi ý nghĩa phép toán

Ví dụ tính trung điểm:

~~~text
mid = (left + right) // 2
~~~

Trong toán học với số nguyên không giới hạn, phép tính hợp lệ khi `left<=right`. Nhưng ở ngôn ngữ dùng kiểu nguyên cố định, `left+right` có thể tràn số. Một biến thể thường được sử dụng khi hai biên nguyên không âm là:

~~~text
mid = left + (right - left) // 2
~~~

Biến thể này tránh cộng trực tiếp hai biên lớn, nhưng vẫn cần kiểm tra phép trừ và các phép toán khác phù hợp giới hạn kiểu số. **Chứng minh trên số nguyên toán học** cần được liên hệ với **mô hình biểu diễn thực tế** để bảo đảm cài đặt đúng.

## 14. Quy trình thực hành: đi từ đặc tả tới bằng chứng

Một quy trình kiểm chứng khả thi cho một hàm hoặc mô-đun nhỏ:

1. **Viết mục tiêu chính xác.** “Tìm kiếm” chưa đủ; cần chỉ rõ lần đầu, lần cuối hay bất kỳ vị trí, có được sửa dữ liệu không.
2. **Chọn miền hợp lệ.** Loại dữ liệu, cận, điều kiện thứ tự, trường hợp rỗng, dữ liệu trùng, tính khả dụng của môi trường.
3. **Viết hậu điều kiện và lỗi.** Kết quả nào được phép, khi nào trả không tìm thấy và khi nào phải từ chối.
4. **Liệt kê những giả định không được thay đổi.** Ví dụ dãy phải sắp xếp, không có `NaN`, thao tác cập nhật phải nguyên tử.
5. **Chọn thuật toán và lập luận bất biến.** Mô tả điều luôn đúng sau mỗi bước, tại sao đúng khi bắt đầu và được bảo toàn.
6. **Chứng minh tiến triển/kết thúc.** Dùng đại lượng giảm hoặc một lập luận hữu hạn khác, và xét các lời gọi phụ có thể chờ.
7. **Viết ca kiểm thử từ đặc tả.** Bao gồm bình thường, rỗng, trùng, sát biên, không có kết quả, lỗi kiểu và lỗi trạng thái.
8. **Chủ động tìm phản ví dụ.** Dùng dữ liệu nhỏ dễ kiểm tra, kiểm thử thuộc tính, fuzzing và thu nhỏ đầu vào gây lỗi.
9. **Kiểm tra các ranh giới tích hợp.** Dữ liệu có được truyền đúng kiểu/đơn vị không, lỗi được xử lý đúng chưa, có nguy cơ cạnh tranh không.
10. **Đánh giá tài nguyên và bảo đảm phi chức năng.** Bao gồm bộ nhớ, độ trễ, độ chính xác số, phân quyền, tính nhất quán.
11. **Ghi lại điều được và chưa được chứng minh.** Ví dụ: “đúng cho mọi dãy số nguyên hữu hạn đã sắp xếp”, không viết quá thành “đúng cho mọi dữ liệu”.

Có thể hình dung:

~~~text
Yêu cầu thực tế
      |
      v
Đặc tả: đầu vào / đầu ra / trạng thái / lỗi
      |
      v
Thuật toán + bất biến + điều kiện dừng
      |
      v
Cài đặt cụ thể
      |
      +--> Kiểm thử ví dụ và trường hợp biên
      |
      +--> Thuộc tính, fuzzing, kiểm thử biến hình
      |
      +--> Lập luận hoặc chứng minh hình thức theo phạm vi
      |
      +--> Kiểm thử tích hợp, môi trường, tài nguyên
      |
      v
Đối chiếu kết quả với đặc tả và nhu cầu
      |
      +--> Nếu có phản ví dụ: sửa đặc tả hoặc cài đặt rồi kiểm tra lại
~~~

**Không xem kết quả “PASS” của một lần chạy là chứng minh vĩnh viễn.** Thay đổi phiên bản thư viện, cấu trúc dữ liệu, môi trường, đầu vào hoặc hợp đồng nghiệp vụ có thể làm một suy luận từng đúng không còn áp dụng.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao nguy hiểm | Cách đánh giá đúng |
|---|---|---|
| Chạy được nghĩa là đúng | Chạy được chỉ xác nhận một số điều kiện thực thi | So với hậu điều kiện và trạng thái được cam kết |
| Không lỗi ở 1.000 ca nghĩa là đúng mọi đầu vào | Tập ca hữu hạn không phủ toàn miền nói chung | Tìm phản ví dụ, phân tích bất biến và giả định |
| Đầu ra đúng kiểu là đủ | Có thể đúng kiểu nhưng sai giá trị hoặc ý nghĩa | Kiểm tra quan hệ giữa đầu vào và đầu ra |
| Trả dãy tăng dần là đã sắp xếp đúng | Có thể mất phần tử hoặc đổi số lần xuất hiện | Kiểm tra thứ tự **và** bảo toàn đa tập |
| Một đường đi khác đáp án mẫu là sai | Có thể có nhiều đường đi tối ưu | Kiểm tra tiêu chí tối ưu, không chỉ chuỗi đáp án |
| Hàm nhanh nhất chắc chắn tốt nhất | Có thể sai hoặc không thỏa giới hạn khác | Tính đúng trước, rồi tối ưu có cơ sở |
| Chứng minh “nếu dừng thì đúng” là đủ | Có thể lặp vô hạn | Bổ sung chứng minh kết thúc khi cần |
| Có lời chứng minh thì không cần kiểm thử | Chứng minh có thể dùng giả định sai hoặc mô hình thiếu | Kiểm thử triển khai thực và trường hợp tích hợp |
| Kiểm thử thành công chứng minh đặc tả hợp nhu cầu | Đặc tả có thể thiếu yêu cầu thực | Xác nhận với người dùng, kiểm tra ngữ cảnh nghiệp vụ |
| Timeout nghĩa là thuật toán đã giải xong | Timeout có thể chỉ chấm dứt chờ | Phân biệt thành công, lỗi và hủy |
| Chỉ cần đúng phép tính | Tác dụng phụ và quyền truy cập có thể sai | Kiểm tra toàn bộ hợp đồng trạng thái và bảo mật |
| Lỗi rất hiếm thì chương trình vẫn đúng tổng quát | Một phản ví dụ hợp lệ là đủ bác bỏ ∀ | Tách tính đúng khỏi mức độ ưu tiên sửa lỗi |

## 16. Bài luyện tập có lời giải định hướng

Hãy đọc yêu cầu thật kỹ trước khi xem lời giải. Với mỗi bài, cố gắng xác định **miền đầu vào hợp lệ**, **kết quả đúng phải thỏa gì**, một **phản ví dụ** và hướng sửa.

### Bài 1 — Đúng phần tử hay đúng vị trí đầu tiên?

Đặc tả: Cho dãy `a` và mục tiêu `x`, trả chỉ số nhỏ nhất `i` có `a[i]==x`; nếu không có trả `-1`.

~~~python
def search(a, x):
    answer = -1
    for i in range(len(a)):
        if a[i] == x:
            answer = i
    return answer
~~~

**Yêu cầu:** Cho phản ví dụ nhỏ nhất có ý nghĩa và sửa mã.

**Lời giải định hướng:** `a=[1,1]`, `x=1` làm hàm trả `1` nhưng đáp án đúng là `0`. Hàm đang lưu lần xuất hiện cuối. Sửa bằng cách `return i` ngay khi phát hiện khớp. Bất biến là các vị trí trước `i` không chứa `x`; nó giúp chứng minh vị trí trả là nhỏ nhất.

### Bài 2 — Kết quả sắp xếp có giữ nguyên dữ liệu?

Đặc tả: Trả dãy tăng dần nhưng giữ nguyên toàn bộ giá trị và số lần xuất hiện.

~~~python
def sort_values(a):
    return sorted(set(a))
~~~

**Yêu cầu:** Chỉ ra thuộc tính được thỏa, thuộc tính bị vi phạm và phản ví dụ.

**Lời giải định hướng:** Với `a=[3,1,3]`, hàm trả `[1,3]`. Thứ tự tăng được thỏa, nhưng thiếu một số 3; thuộc tính **đa tập phần tử** sai. Nếu đặc tả yêu cầu giữ trùng lặp, dùng `sorted(a)` hoặc thuật toán khác chứng minh vừa sắp thứ tự vừa giữ số lần xuất hiện.

### Bài 3 — Phép chia có dư

Đặc tả nhận `a>=0`, `b>0` và trả `(q,r)` sao cho `a=b*q+r`, `0<=r<b`.

Một chương trình trả `(2,7)` cho đầu vào `(17,5)`.

**Yêu cầu:** Tại sao kết quả nhìn có vẻ liên quan nhưng sai?

**Lời giải định hướng:** Phương trình `17=5*2+7` đúng, nhưng `r=7` vi phạm `0<=r<5`. Hậu điều kiện là **hội của nhiều điều kiện**; thỏa một phần chưa đủ. Cặp đúng là `(3,2)`.

### Bài 4 — Chương trình đúng bộ phận nhưng không đúng toàn phần

Cho:

~~~python
def to_zero(n):
    while n != 0:
        n -= 1
    return n
~~~

**Yêu cầu:** Phát biểu “nếu dừng thì trả 0” có đúng không? Phát biểu “dừng và trả 0 với mọi số nguyên” có đúng không?

**Lời giải định hướng:** Phát biểu thứ nhất đúng trong mô hình số nguyên toán học và giả định thao tác tính hoàn tất. Phát biểu thứ hai sai vì `n=-1` dẫn đến giảm vô hạn. Muốn chứng minh tính đúng toàn phần, phải giới hạn miền `n>=0` hoặc thiết kế thuật toán xử lý cả số âm theo yêu cầu.

### Bài 5 — Dãy chưa được sắp xếp

Một hàm tìm kiếm nhị phân được đặc tả chỉ nhận dãy không giảm. Người dùng gọi với `a=[2,1]`, `x=2`; hàm trả `-1`.

**Yêu cầu:** Có đủ cơ sở kết luận thuật toán sai trên miền được đặc tả không? Nếu API hứa xử lý mọi dãy nguyên thì sao?

**Lời giải định hướng:** Không đủ để bác bỏ độ đúng **trên miền đã sắp xếp**, vì dãy đưa vào vi phạm tiền điều kiện. Nếu API lại cam kết xử lý **mọi dãy**, đây là lỗi hợp đồng ở tầng API: cần tìm kiếm tuyến tính, xác thực và báo lỗi theo quy tắc, hoặc chọn cách khác giữ đúng ý nghĩa chỉ số.

### Bài 6 — Đặc tả sắp xếp quá yếu

Một tài liệu yêu cầu duy nhất “trả một dãy không giảm có độ dài `n`”. Hàm sau đáp ứng điều kiện đó với `n=3`:

~~~python
def strange_sort(a):
    return [0] * len(a)
~~~

**Yêu cầu:** Phát biểu hàm “đúng đặc tả” có thể đúng không? Vì sao vẫn là một thiết kế sai về nhu cầu?

**Lời giải định hướng:** Nếu chỉ có hai điều kiện **không giảm** và **độ dài giữ nguyên**, hàm này có thể thỏa đúng văn bản thiếu chặt chẽ. Nhưng nó không sắp xếp các giá trị đầu vào. Cần bổ sung điều kiện **đa tập kết quả bằng đa tập đầu vào**, đồng thời làm rõ độ ổn định và tác dụng phụ nếu cần. Bài tập nhắc rằng phải kiểm tra **chất lượng đặc tả**, không chỉ chương trình.

### Bài 7 — Trung bình của danh sách rỗng

Đặc tả A: nhận **dãy không rỗng** và trả trung bình cộng. Đặc tả B: nhận dãy **có thể rỗng**; nếu rỗng trả `None`.

~~~python
def average(a):
    return sum(a) / len(a)
~~~

**Yêu cầu:** Đánh giá lời gọi `average([])` dưới hai đặc tả.

**Lời giải định hướng:** Với A, đầu vào nằm **ngoài tiền điều kiện**; phải xem giao diện có quy định lỗi hay không, chứ không được dùng nó làm phản ví dụ cho cam kết trên dãy không rỗng. Với B, `[]` là đầu vào hợp lệ và chương trình sai vì không trả `None`. Khi viết API công khai nên quy định phản hồi cho đầu vào không hợp lệ, thay vì bỏ ngỏ.

### Bài 8 — Tính tiền và thời điểm làm tròn

Đặc tả: từ tổng `S=105` VND, giảm `p=10%`; tiền giảm là `floor(S*p/100)`, số tiền phải trả là `S - tiền_giảm`.

Hai hàm trả 94 VND và 95 VND.

**Yêu cầu:** Giá trị nào đúng? Cách kiểm tra “cả hai gần bằng 94,5” có hợp lệ không?

**Lời giải định hướng:** Tiền giảm phải làm tròn xuống từ `10.5` thành `10`; phải trả `95`. Trong hợp đồng yêu cầu chính xác từng VND, không thể chấp nhận kết quả 94 chỉ vì gần 95. Nếu đặc tả quy định làm tròn khác, phải đổi đáp án tham chiếu; không đoán theo cảm giác.

### Bài 9 — Kiểm thử thuộc tính của hàm tìm kiếm

Một bộ kiểm thử chỉ kiểm tra:

~~~python
i = search(a, x)
assert i == -1 or a[i] == x
~~~

**Yêu cầu:** Tìm ít nhất hai lỗi có thể lọt qua bộ kiểm thử.

**Lời giải định hướng:** Hàm có thể luôn trả `-1` dù `x` tồn tại; mệnh đề vẫn đúng vì nhánh đầu. Hàm cũng có thể trả vị trí **cuối cùng** thay vì vị trí đầu tiên; nhánh `a[i]==x` vẫn đúng. Cần thêm điều kiện “trả `-1` **khi và chỉ khi** không có mục tiêu” và “nếu trả chỉ số thì mọi phần tử trước đó khác mục tiêu”. Đồng thời cần kiểm tra `0<=i<len(a)` trước khi truy cập, bởi chỉ số âm ngoài `-1` hay chỉ số vượt độ dài có thể làm phép kiểm tra phát sinh ngoại lệ hoặc nhận nhầm phần tử trong Python.

### Bài 10 — Kiểm thử và chứng minh

Một nhóm chạy một triệu ca tìm kiếm nhị phân với kết quả khớp đáp án tham chiếu. Nhóm khác cung cấp bất biến và chứng minh độ dài khoảng tìm kiếm giảm.

**Yêu cầu:** Hai loại bằng chứng có giá trị gì và thiếu điều gì?

**Lời giải định hướng:** Kiểm thử cho bằng chứng thực nghiệm trên các ca đã xét, có thể tìm lỗi thực thi, sai kiểu hay sai giả định tích hợp. Chứng minh dựa trên bất biến và đại lượng giảm có thể bao phủ mọi đầu vào **trong miền, mô hình và giả định được chứng minh**. Bằng chứng chứng minh vẫn cần kết nối với **mã được biên dịch/chạy thật** và yêu cầu người dùng; kiểm thử cũng cần oracle đáng tin. Hai phương pháp bổ trợ nhau, không loại trừ nhau.

### Bài 11 — Cập nhật tồn kho đồng thời

Một sản phẩm còn 1 đơn vị; hai yêu cầu mua đồng thời đều đọc 1, đều báo thành công.

**Yêu cầu:** Mỗi yêu cầu có thể trông đúng nhưng hệ thống sai ở đâu? Đề xuất bất biến.

**Lời giải định hướng:** Tổng số hàng đã xác nhận bán có thể vượt số tồn thực tế. Bất biến ít nhất là `stock>=0` và “mỗi đơn thành công được ghi giảm tồn chính xác theo số lượng đặt”. Phải thực thi kiểm tra/cập nhật với giao dịch hoặc thao tác nguyên tử phù hợp, đồng thời xử lý kết quả không có hàng, cạnh tranh và rollback. Kiểm tra rồi ghi tách rời không đủ.

### Bài 12 — Retry thanh toán

Máy chủ đã tạo thanh toán nhưng phản hồi bị mất. Máy khách gửi lại cùng một yêu cầu.

**Yêu cầu:** Vì sao “mỗi lần gọi hàm create_payment đều chạy thành công” không đủ để kết luận hệ thống đúng?

**Lời giải định hướng:** Yêu cầu nghiệp vụ thường muốn một tác dụng thanh toán cho một hành động xác nhận; xử lý hai lần tạo giao dịch trùng là sai về **tác dụng phụ**. Cần hợp đồng về yêu cầu lặp, khóa chống lặp, lưu kết quả đã xử lý và kiểm soát cập nhật đồng thời. Độ đúng phải xét chuỗi tương tác, không chỉ từng lời gọi độc lập.

### Bài 13 — Số thực và dung sai

Một hàm tính tổng hai số dấu phẩy động trả `0.30000000000000004` cho `0.1+0.2`. Bộ kiểm thử mong `0.3` và dùng `==`.

**Yêu cầu:** Có thể kết luận hàm cộng sai không? Khi nào nên dùng dung sai, khi nào không?

**Lời giải định hướng:** Chưa thể kết luận: kết quả có thể là phép cộng đúng theo biểu diễn binary64 và quy tắc làm tròn. Nếu đặc tả cho phép sai số, kiểm tra bằng dung sai tuyệt đối/tương đối được chọn theo bài toán. Nếu đặc tả yêu cầu **đơn vị tiền chính xác**, cần dùng biểu diễn phù hợp và quy tắc làm tròn rõ, không tự cho phép sai số chỉ vì dùng `float`.

### Bài 14 — Độ đúng khi có nhiều nghiệm

Đồ thị không trọng số có hai đường đi từ A đến D, mỗi đường dài 2 cạnh. Thuật toán trả đường thứ hai thay vì đường thứ nhất trong đáp án mẫu.

**Yêu cầu:** Thuật toán có sai không?

**Lời giải định hướng:** Nếu đặc tả chỉ yêu cầu **một đường đi ngắn nhất**, cả hai đều đúng nếu chúng hợp lệ, nối đúng đầu–cuối và có độ dài tối thiểu. Nếu đặc tả yêu cầu đường đi theo quy tắc phá hòa (ví dụ đường có thứ tự từ điển nhỏ nhất), chỉ một đường có thể đúng. Bộ kiểm thử phải kiểm tra **thuộc tính của nghiệm**, không ép kết quả trùng chính xác với một đường tham chiếu khi không cần thiết.

## 17. Checklist cuối bài: bằng chứng đúng mạnh hơn cảm giác hợp lý

Khi kiểm tra một chương trình hoặc thuật toán, hãy tự trả lời:

- [ ] **Đúng cái gì?** Đặc tả đã nêu đầy đủ giá trị, trạng thái, lỗi và tác dụng phụ chưa?
- [ ] **Đúng với ai và khi nào?** Đầu vào thuộc miền nào, môi trường và trạng thái nào được bảo đảm?
- [ ] **Có thiếu điều kiện không?** “Đầu tiên”, “duy nhất”, “không sửa”, “với mọi”, “không quá”, “đúng một lần” đã được làm rõ?
- [ ] **Một kết quả nhìn hợp lý có thể sai chỗ nào?** Có trường hợp trùng, rỗng, nhiều nghiệm, giá trị biên hoặc số thực đặc biệt không?
- [ ] **Có phản ví dụ chưa?** Nếu tìm được một đầu vào hợp lệ làm sai hậu điều kiện, còn cần giả định nào để hiểu đúng lỗi?
- [ ] **Có lập luận tính đúng?** Bất biến và hậu điều kiện đã được nối với nhau chặt chẽ chưa?
- [ ] **Có bảo đảm dừng?** Lời gọi phụ, vòng lặp, đệ quy, timeout và môi trường có thể làm chương trình chờ vô hạn không?
- [ ] **Kiểm thử có oracle đúng?** Nó kiểm tra ý nghĩa kết quả hay chỉ kiểm tra đúng kiểu/có dữ liệu?
- [ ] **Bằng chứng bao phủ tới đâu?** Các ca đã thử, mô hình được chứng minh, hay toàn bộ miền theo giả định?
- [ ] **Có trạng thái và cạnh tranh?** Đọc rồi ghi, retry, quyền truy cập, tài nguyên có phá vỡ hợp đồng không?
- [ ] **Có yêu cầu phi chức năng?** Độ trễ, bộ nhớ, giới hạn sai số, an toàn và tính nhất quán có thuộc tiêu chí đúng không?
- [ ] **Đặc tả có đúng nhu cầu thực?** Nếu mọi kiểm tra đều PASS nhưng sản phẩm vẫn không giải quyết đúng vấn đề, cần quay lại xác nhận yêu cầu.

**Kết luận:** “Có vẻ hợp lý” là một **ấn tượng**, còn “đúng so với đặc tả” là một **khẳng định cần điều kiện và bằng chứng**. Kết quả đúng kiểu, chạy nhanh hoặc đúng trong vài ví dụ không đủ để kết luận chương trình đúng tổng quát. Hãy xác định rõ miền và hậu điều kiện, tìm phản ví dụ, dùng bất biến/chứng minh nơi thích hợp, kiểm thử trên các ranh giới và xác thực lại nhu cầu thực. Đó là nền tảng để xây dựng thuật toán và hệ thống đáng tin cậy.
