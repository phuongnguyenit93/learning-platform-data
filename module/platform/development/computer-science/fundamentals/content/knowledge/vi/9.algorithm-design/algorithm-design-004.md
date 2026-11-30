# Tham lam và điều kiện để lựa chọn cục bộ dẫn đến kết quả đúng

## 1. Lựa chọn tốt ngay lúc này có luôn tạo kết quả tốt nhất?

Hãy tưởng tượng một hệ thống học tập cần chọn nhiều buổi thực hành nhất có thể trong một phòng học, với điều kiện hai buổi không được trùng thời gian. Mỗi lần chỉ cần chọn **buổi kết thúc sớm nhất trong những buổi còn phù hợp**, rồi tiếp tục. Cách làm rất đơn giản nhưng lại cho số buổi tối đa.

Tuy nhiên, nếu hệ thống đổi mục tiêu thành **tổng điểm ưu tiên của các buổi được chọn lớn nhất**, quy tắc vừa nêu có thể sai. Tương tự, chiến lược “luôn chọn đồng xu mệnh giá lớn nhất” không phải lúc nào cũng dùng ít đồng xu nhất.

Hai nhận xét dẫn đến câu hỏi cốt lõi của thiết kế thuật toán:

> **Khi nào một quyết định tốt ở thời điểm hiện tại có thể được thực hiện vĩnh viễn mà không làm mất khả năng tìm được nghiệm tối ưu toàn cục?**

**Thuật toán tham lam (greedy algorithm)** xây dựng nghiệm từng bước, tại mỗi bước đưa ra một lựa chọn cục bộ theo một tiêu chí, và thông thường **không quay lui** để thay đổi các lựa chọn trước đó. Tiêu chí có thể là kết thúc sớm nhất, chi phí nhỏ nhất, tỉ lệ lợi ích cao nhất hoặc một cạnh có trọng số nhỏ nhất thỏa điều kiện.

Đây là một **chiến lược thiết kế**, không phải một thuật toán cụ thể. Thuật toán tham lam chỉ đúng nếu **cấu trúc của bài toán bảo đảm lựa chọn cục bộ không phá hỏng tối ưu toàn cục**.

Sau bài này, người học có thể:

1. Mô hình hóa bài toán tối ưu bằng nghiệm hợp lệ, hàm mục tiêu và ràng buộc.
2. Nhận biết **tính chất lựa chọn tham lam** và **cấu trúc con tối ưu**; hiểu vì sao không thể chỉ dựa vào trực giác.
3. Sử dụng chứng minh **hoán đổi (exchange argument)**, **đi trước (stays ahead)**, bất biến và tính chất **nhát cắt**.
4. Cài đặt và lý giải các ví dụ: chọn khoảng thời gian, ba lô phân số, cây khung nhỏ nhất, đường đi ngắn nhất và mã Huffman.
5. Phát hiện những trường hợp tham lam thất bại như đổi tiền tùy ý, ba lô 0/1, lập lịch có trọng số.
6. Biết lúc nào cần quy hoạch động, vét cạn có cắt nhánh, thuật toán xấp xỉ hoặc cách tiếp cận khác.

## 2. Đặt bài toán tối ưu trước khi chọn chiến lược

Một bài toán tối ưu có ba thành phần:

- **Dữ liệu đầu vào:** những đối tượng có thể chọn và đặc tính của chúng.
- **Tập nghiệm hợp lệ** `F`: những phương án đáp ứng **toàn bộ ràng buộc**.
- **Hàm mục tiêu** `f(S)`: giá trị cần tối thiểu hóa hoặc tối đa hóa.

Ví dụ lập lịch không trùng:

- Đầu vào là tập các khoảng thời gian `[s_i,f_i)`, với `s_i<f_i`.
- Nghiệm hợp lệ là một tập buổi có các khoảng đôi một không chồng lấn.
- Mục tiêu là **tối đa số buổi**: `f(S)=|S|`.

Ký hiệu khoảng nửa mở `[s_i,f_i)` cho phép một buổi bắt đầu **đúng lúc** buổi trước kết thúc. Hai khoảng được chọn theo thứ tự tương thích khi `s_{sau}≥f_{trước}`.

Nếu thay mục tiêu thành **tổng trọng số** `f(S)=∑_{i∈S}w_i`, ta đã tạo ra một bài toán khác, dù tập nghiệm hợp lệ không đổi.

### 2.1. Bốn câu hỏi trước khi viết mã tham lam

1. **Lựa chọn tại một bước là gì?** Chọn một công việc, một cạnh, một ký tự, một phần hàng hay một bước di chuyển?
2. **Điều kiện hợp lệ sau lựa chọn là gì?** Các lựa chọn đã thực hiện có còn thỏa mọi ràng buộc không?
3. **Tiêu chí cục bộ là gì?** “Nhỏ nhất”, “lớn nhất”, “kết thúc sớm nhất” hay “giá trị/đơn vị tài nguyên cao nhất”?
4. **Vì sao lựa chọn đó an toàn?** Có thể chứng minh rằng một nghiệm tối ưu **tồn tại** với lựa chọn ấy hoặc có thể biến một nghiệm tối ưu thành nghiệm chứa nó mà không làm kém kết quả?

Điểm thứ tư là ranh giới giữa **thuật toán tham lam có chứng minh** và **heuristic dựa trên cảm giác**.

### 2.2. Cấu trúc tổng quát

~~~text
nghiệm = trạng_thái_ban_đầu
tập_ứng_viên = dữ_liệu_đầu_vào

while còn ứng viên và chưa hoàn tất:
    chọn ứng viên tốt nhất theo tiêu chí cục bộ
    nếu có thể đưa vào nghiệm mà vẫn hợp lệ:
        chấp nhận ứng viên
        cập nhật trạng thái
    loại/đánh dấu ứng viên đã xét

trả về nghiệm
~~~

Không phải mọi thuật toán tham lam đều có vòng lặp giống hệt mẫu trên. Ví dụ thuật toán Dijkstra có thể cập nhật **nhãn khoảng cách tạm thời** nhiều lần, nhưng khi chọn một đỉnh có khoảng cách nhỏ nhất để *chốt*, nó không rút lại quyết định chốt đó.

## 3. Hai tính chất thường dùng để chứng minh tham lam đúng

### 3.1. Tính chất lựa chọn tham lam (greedy-choice property)

Bài toán có tính chất lựa chọn tham lam đối với một quy tắc nếu có thể thực hiện lựa chọn theo quy tắc ấy mà **vẫn tồn tại một nghiệm tối ưu hoàn chỉnh tương thích với lựa chọn đã chọn**.

Đối với bài toán chọn nhiều khoảng không trùng nhất, có thể chọn một khoảng **kết thúc sớm nhất** rồi vẫn còn một nghiệm tối ưu bắt đầu bằng khoảng ấy. Đây là điều sẽ được chứng minh bằng hoán đổi.

Nói cẩn thận:

- Không cần mọi nghiệm tối ưu đều chứa lựa chọn tham lam.
- Chỉ cần **ít nhất một** nghiệm tối ưu có thể được điều chỉnh để chứa lựa chọn đó.
- Sau khi chấp nhận, phần còn lại phải được giải đúng trên bài toán con thích hợp.

Với các bài toán có lựa chọn bằng nhau, cần xem quy tắc phá hòa có giữ được tính chất an toàn không.

### 3.2. Cấu trúc con tối ưu (optimal substructure)

Một bài toán có **cấu trúc con tối ưu** nếu nghiệm tối ưu có thể được xây từ nghiệm tối ưu của những bài toán con sau khi cố định một phần quyết định phù hợp.

Ví dụ, sau khi chọn một khoảng `g`, ta chỉ còn được chọn các khoảng bắt đầu không trước lúc `g` kết thúc. Nếu lựa chọn `g` là an toàn, phần lịch còn lại cũng phải có số khoảng tối đa trên tập ứng viên tương thích.

**Cấu trúc con tối ưu chưa đủ để dùng tham lam.** Ba lô 0/1 cũng có cấu trúc con tối ưu nên giải được bằng quy hoạch động trong một số mô hình, nhưng việc luôn chọn món có tỉ lệ giá trị/trọng lượng lớn nhất có thể sai.

Tóm lại:

\[
\text{Cấu trúc con tối ưu}
\ \not\Rightarrow\
\text{mọi lựa chọn tham lam đều đúng}.
\]

Phải xác định **lựa chọn cụ thể nào an toàn** và chứng minh khả năng hoàn tất tối ưu.

### 3.3. Duy trì tính hợp lệ và tối ưu là hai nghĩa vụ khác nhau

Một giải thuật có thể bảo đảm mọi lựa chọn đều **hợp lệ**, nhưng nghiệm cuối vẫn **không tối ưu**.

Ví dụ, chọn những buổi không trùng nhau bằng quy tắc “luôn chọn buổi bắt đầu sớm nhất” vẫn tạo lịch hợp lệ; chỉ có điều lịch đó có thể chứa ít buổi hơn lịch tối ưu.

Vì vậy chứng minh thuật toán thường gồm:

1. **Tính hợp lệ:** mọi bước giữ các ràng buộc.
2. **Tính tối ưu:** lựa chọn không làm mất khả năng đạt giá trị tốt nhất.
3. **Tính kết thúc:** số bước hữu hạn, hoặc có đại lượng tiến triển giảm.

## 4. Ba kiểu lập luận để chứng minh một lựa chọn cục bộ là an toàn

### 4.1. Chứng minh hoán đổi (exchange argument)

Giả sử `G` là lựa chọn tham lam đầu tiên, còn `O` là một nghiệm tối ưu bất kỳ.

Ta tìm cách **thay** một phần trong `O` bằng `G` sao cho:

- Nghiệm mới vẫn **hợp lệ**.
- Giá trị mục tiêu **không xấu hơn**.
- Nghiệm mới chứa lựa chọn tham lam `G`.

Như vậy tồn tại nghiệm tối ưu tương thích với `G`. Sau đó lập luận tương tự trên bài toán còn lại.

**Sai lầm cần tránh:** nói “đổi sang lựa chọn tốt hơn thì chắc chắn tốt hơn” mà không chỉ ra **vì sao những lựa chọn khác vẫn tương thích**. Phần kiểm tra hợp lệ sau hoán đổi thường là nội dung quan trọng nhất của chứng minh.

### 4.2. Chứng minh “luôn đi trước” (stays ahead)

So sánh tiến độ của thuật toán tham lam với **một lời giải tối ưu** ở cùng số bước. Tìm một đại lượng mà tham lam không bao giờ kém: kết thúc không muộn hơn, đã phủ được nhiều hơn, hoặc có chi phí không lớn hơn dưới điều kiện phù hợp.

Đối với chọn khoảng thời gian theo thời điểm kết thúc, sau khi chọn `k` buổi, thời điểm kết thúc buổi thứ `k` của tham lam **không muộn hơn** buổi thứ `k` trong bất kỳ lịch tương thích được sắp theo thứ tự kết thúc.

Nếu lịch tối ưu chọn được `m` buổi thì tham lam cũng có thể chọn ít nhất `m` buổi: nếu nó dừng sau `k<m` buổi, luôn còn ít nhất một buổi trong lịch tối ưu bắt đầu sau thời điểm tham lam đã kết thúc `k` buổi, mâu thuẫn với điều kiện tham lam không còn ứng viên tương thích.

Cần phát biểu đại lượng “đi trước” đủ chặt; chỉ nói “trông có vẻ tiến nhanh hơn” không phải chứng minh.

### 4.3. Bất biến về nghiệm tối ưu còn tương thích

Một bất biến hữu ích là:

> Sau mỗi quyết định đã chốt, **vẫn tồn tại ít nhất một nghiệm tối ưu của bài toán gốc chứa toàn bộ các quyết định tham lam đã chốt**.

Nếu bất biến đúng từ đầu, một bước lựa chọn duy trì nó, và khi thuật toán kết thúc nghiệm đã xây là hoàn chỉnh, ta có cơ sở chứng minh tính tối ưu.

Trong Kruskal, bất biến được phát biểu dưới dạng tập cạnh đã chọn còn là **tập con của một cây khung nhỏ nhất nào đó**. Chứng minh tính chất nhát cắt cho thấy một cạnh nhẹ nhất phù hợp có thể được thêm vào mà vẫn giữ bất biến.

## 5. Bài toán lập lịch khoảng thời gian: một ví dụ tham lam đúng

### 5.1. Đề bài

Có `n` hoạt động, hoạt động `i` chạy trong khoảng `[s_i,f_i)`, với `s_i<f_i`. Chọn **nhiều hoạt động nhất** sao cho không có hai hoạt động nào cùng sử dụng một tài nguyên tại thời gian giao nhau.

Không xét độ quan trọng riêng của hoạt động; **mỗi hoạt động được tính một đơn vị**.

Ví dụ:

| Hoạt động | Bắt đầu | Kết thúc |
| --- | ---: | ---: |
| A | 1 | 4 |
| B | 3 | 5 |
| C | 0 | 6 |
| D | 5 | 7 |
| E | 3 | 9 |
| F | 5 | 9 |
| G | 6 | 10 |
| H | 8 | 11 |
| I | 8 | 12 |
| J | 2 | 14 |
| K | 12 | 16 |

### 5.2. Vì sao chọn kết thúc sớm nhất?

**Quy tắc tham lam đúng:**

1. Sắp hoạt động theo **thời điểm kết thúc tăng dần**.
2. Chọn hoạt động kết thúc sớm nhất.
3. Lần lượt chọn hoạt động kế tiếp có thời điểm bắt đầu **không sớm hơn** lúc hoạt động cuối đã chọn kết thúc.

Trong bảng trên, một nghiệm được chọn là:

~~~text
A [1,4) --> D [5,7) --> H [8,11) --> K [12,16)
~~~

Tổng **4 hoạt động**.

Chọn hoạt động **bắt đầu sớm nhất** không nhất thiết đúng. Ví dụ:

~~~text
A [0,10)
B [1,2)
C [2,3)
D [3,4)
~~~

Nếu chọn A trước, ta chỉ chọn được **1** hoạt động. Nếu chọn B, C, D, ta chọn được **3** hoạt động. **Bắt đầu sớm** không bảo đảm để lại nhiều cơ hội tương thích; **kết thúc sớm** mới là tiêu chí có chứng minh cho mục tiêu tối đa số khoảng.

### 5.3. Cài đặt Python

~~~python
def chon_nhieu_hoat_dong_nhat(activities):
    """
    activities: iterable các bộ (start, finish, name)
    Trả về danh sách hoạt động được chọn theo thứ tự thời gian.
    """
    ds = list(activities)
    for start, finish, _ in ds:
        if start >= finish:
            raise ValueError("Moi hoat dong can start < finish")

    ds.sort(key=lambda x: (x[1], x[0]))
    chosen = []
    last_finish = float("-inf")

    for start, finish, name in ds:
        if start >= last_finish:
            chosen.append((start, finish, name))
            last_finish = finish

    return chosen


activities = [
    (1, 4, "A"), (3, 5, "B"), (0, 6, "C"),
    (5, 7, "D"), (3, 9, "E"), (5, 9, "F"),
    (6, 10, "G"), (8, 11, "H"), (8, 12, "I"),
    (2, 14, "J"), (12, 16, "K"),
]
print([x[2] for x in chon_nhieu_hoat_dong_nhat(activities)])
# ['A', 'D', 'H', 'K']
~~~

Quy tắc sắp khi bằng thời điểm kết thúc có thể chọn thứ tự phá hòa theo thời điểm bắt đầu; **không ảnh hưởng số lượng tối ưu**, vì hai khoảng có cùng thời điểm kết thúc có thể thay nhau theo chứng minh.

### 5.4. Chứng minh bằng hoán đổi

Gọi `g` là hoạt động có thời điểm kết thúc **nhỏ nhất** trong toàn bộ hoạt động còn xét. Gọi `O` là một lịch tối ưu với ít nhất một hoạt động và `o` là hoạt động **đầu tiên** theo thứ tự thời gian của `O`.

Do `g` kết thúc sớm nhất:

\[
f_g\le f_o.
\]

Hãy **thay `o` bằng `g`** trong `O`. Các hoạt động sau `o` của `O` đều bắt đầu tại hoặc sau `f_o`; do `f_g≤f_o`, chúng cũng bắt đầu tại hoặc sau `f_g`. Vậy lịch mới:

- Vẫn có **cùng số hoạt động**.
- Vẫn **không chồng lấn**.
- Có hoạt động đầu tiên là `g`.

Tức là **tồn tại một lịch tối ưu bắt đầu bằng lựa chọn tham lam `g`**.

Sau khi chọn `g`, mọi hoạt động còn có thể được chọn phải thỏa `s_i≥f_g`. Phần tiếp theo lại là **một bài toán cùng loại**. Áp dụng lập luận hoán đổi lặp lại trên bài toán con để thấy toàn bộ lịch tham lam có số hoạt động tối đa.

Với tập hoạt động rỗng, nghiệm rỗng là tối ưu; không cần chọn `g`.

### 5.5. Bất biến, tính dừng và độ phức tạp

Ở đầu mỗi vòng duyệt sau khi đã sắp xếp:

- Danh sách `chosen` chứa các khoảng **không chồng lấn**.
- `last_finish` là thời điểm kết thúc khoảng cuối đã chọn (hoặc âm vô cùng khi chưa chọn).
- Vẫn có một lịch tối ưu tương thích với những khoảng đã chốt, theo lập luận hoán đổi.

Vòng lặp duyệt đúng `n` hoạt động nên kết thúc. Sắp xếp tốn `O(n log n)`, vòng duyệt tốn `O(n)`, tổng thời gian **`O(n log n)`**, không tính chi phí đọc dữ liệu đặc biệt. Bản sao danh sách và kết quả chiếm `O(n)` bộ nhớ ngoài dữ liệu đầu vào; nếu dữ liệu đầu vào đã sắp xếp, bước lựa chọn chỉ cần `O(n)` thời gian.

### 5.6. Những thay đổi làm quy tắc không còn áp dụng

- Nếu mỗi hoạt động có **trọng số**, chọn kết thúc sớm nhất có thể làm mất một hoạt động giá trị cao.
- Nếu cần phân cho **nhiều phòng**, mục tiêu và ràng buộc thay đổi.
- Nếu cần thời gian nghỉ giữa hai hoạt động, điều kiện tương thích phải đổi thành `s_{sau}≥f_{trước}+gap`.
- Nếu cho phép hoặc không cho phép hai khoảng **chạm nhau ở biên**, phải thống nhất định nghĩa khoảng; code và chứng minh phải dùng đúng điều kiện.

Ví dụ trọng số:

| Hoạt động | Khoảng | Trọng số |
| --- | --- | ---: |
| A | [1,3) | 4 |
| B | [3,5) | 4 |
| C | [1,5) | 9 |

Chọn theo kết thúc sớm có thể lấy A và B, tổng trọng số 8. Nhưng chọn C cho tổng trọng số 9. **Bài toán lịch có trọng số** cần kỹ thuật khác, thường là quy hoạch động.

## 6. Tham lam đúng với ba lô phân số, nhưng sai với ba lô 0/1

### 6.1. Hai biến thể có khác biệt quyết định

Có các món hàng, mỗi món `i` có **trọng lượng `w_i>0`** và **giá trị `v_i≥0`**; ba lô có sức chứa `W≥0`.

- **Ba lô phân số (fractional knapsack):** có thể lấy bất kỳ **phần thực** của một món, từ 0 đến toàn bộ; giá trị nhận được **tỉ lệ thuận** với phần đã lấy.
- **Ba lô 0/1:** mỗi món chỉ được lấy **nguyên món hoặc không lấy**.

Cả hai đều tối đa hóa giá trị dưới ràng buộc tổng trọng lượng không vượt `W`. Nhưng chúng có **tập nghiệm hợp lệ khác nhau**.

### 6.2. Quy tắc tham lam cho ba lô phân số

Tính **mật độ giá trị**:

\[
r_i=\frac{v_i}{w_i}.
\]

Sắp các món theo `r_i` giảm dần. Lần lượt lấy hết món có mật độ cao nhất còn chỗ, và nếu không đủ chỗ cho toàn món thì chỉ lấy đúng **phần còn lại**.

Với `W=50`:

| Món | Trọng lượng | Giá trị | Giá trị/đơn vị |
| --- | ---: | ---: | ---: |
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Tham lam lấy toàn bộ A và B (trọng lượng 30, giá trị 160), sau đó lấy `20/30` món C (giá trị 80). Tổng:

\[
60+100+\frac{20}{30}\cdot120=240.
\]

### 6.3. Chứng minh bằng hoán đổi tỷ lệ

Giả sử có một phương án khả thi mà còn lấy **một lượng dương** món `j` có mật độ thấp hơn, trong khi món `i` có mật độ cao hơn **vẫn chưa được lấy hết**.

Ta có thể chuyển một lượng trọng lượng nhỏ `\delta>0` từ `j` sang `i` (không vượt lượng đang dùng ở `j` và sức chứa còn có thể lấy của `i`). Tổng trọng lượng **không đổi**, còn tổng giá trị tăng:

\[
\Delta V=\delta\left(\frac{v_i}{w_i}-\frac{v_j}{w_j}\right)>0.
\]

Vậy một nghiệm tối ưu không cần ưu tiên món mật độ thấp trước khi lấy hết món mật độ cao, trừ những món có mật độ bằng nhau có thể hoán đổi ngang giá. Lập luận lặp lại cho thấy sắp mật độ giảm dần và lấy theo thứ tự là tối ưu trong mô hình **cho phép chia liên tục**.

**Giả định không thể bỏ:** giá trị phải tuyến tính theo phần lấy, món chia được và không có ràng buộc phụ thuộc giữa các món. Với chi phí mở gói, lượng tối thiểu, số món tối đa hoặc hàng chỉ bán nguyên chiếc, chứng minh không còn áp dụng.

### 6.4. Ba lô 0/1: phản ví dụ chính xác

Vẫn ba món và sức chứa `W=50`. Quy tắc mật độ giảm dần sẽ chọn A rồi B, tổng:

\[
w=10+20=30,\qquad v=60+100=160.
\]

Món C trọng lượng 30 không còn vừa. Nhưng chọn **B và C** có:

\[
w=20+30=50,\qquad v=100+120=220.
\]

Vì không thể thay **một phần nhỏ** món B hoặc C, thao tác hoán đổi theo `\delta` trong chứng minh trước **không hợp lệ**. Phương án tham lam kém nghiệm tối ưu.

**Bài học:** cùng một tiêu chí cục bộ có thể đúng ở một biến thể và sai ở biến thể khác vì **tập quyết định hợp lệ** thay đổi.

## 7. Đổi tiền: chọn mệnh giá lớn nhất không luôn tối ưu

Bài toán: cho các mệnh giá tiền nguyên dương và số tiền `T`, cần dùng **ít đồng xu nhất** để tạo đúng `T`, giả sử có đủ số lượng mỗi mệnh giá và có thể tạo được `T`.

Một cách tham lam phổ biến là chọn **mệnh giá lớn nhất không vượt số còn thiếu**, lặp lại cho đến khi đủ.

Với các mệnh giá:

\[
\{1,3,4\}
\]

và `T=6`:

- Tham lam: `4+1+1` → **3 đồng**.
- Tối ưu: `3+3` → **2 đồng**.

Điều này **bác bỏ tính đúng tổng quát** của chiến lược mệnh giá lớn nhất.

### 7.1. Tại sao trực giác “chọn lớn nhất” không đủ?

Mệnh giá 4 có vẻ tiết kiệm hơn 3 ở bước đầu; nhưng dùng 4 khiến phần còn lại 2 chỉ có thể ghép bằng hai đồng 1. Chọn 3 trước vẫn để lại đúng một đồng 3. Lựa chọn đầu có ảnh hưởng đến cấu trúc của bài toán còn lại.

Một số hệ mệnh giá có **tính chất đặc biệt** khiến quy tắc tham lam luôn tối ưu (đôi khi gọi là hệ mệnh giá *canonical*). Không được suy từ việc tham lam đúng với vài số tiền nhỏ rằng nó đúng với **mọi** số tiền.

### 7.2. Quy hoạch động cho mệnh giá bất kỳ

Một cách chính xác khác là đặt `dp[t]` bằng **số đồng ít nhất** để tạo tổng `t`, với `dp[0]=0`. Với `t>0`:

\[
dp[t]=1+\min_{c\in C,\ c\le t}dp[t-c].
\]

Nếu không thể tạo tổng `t`, đặt `dp[t]=+\infty`.

~~~python
def doi_tien_it_dong_nhat(coins: list[int], target: int) -> int | None:
    if target < 0 or any(c <= 0 for c in coins):
        raise ValueError("Target phai khong am va menh gia phai duong")

    inf = target + 1
    dp = [inf] * (target + 1)
    dp[0] = 0

    for amount in range(1, target + 1):
        for coin in coins:
            if coin <= amount and dp[amount - coin] != inf:
                dp[amount] = min(dp[amount], dp[amount - coin] + 1)

    return None if dp[target] == inf else dp[target]


print(doi_tien_it_dong_nhat([1, 3, 4], 6))  # 2
~~~

Giả định **có thể dùng không giới hạn mỗi mệnh giá**. Thuật toán tốn `O(|C|T)` lần cập nhật và `O(T)` bộ nhớ, là **giả đa thức** nếu `T` được mã hóa nhị phân.

Quy hoạch động cân nhắc nhiều khả năng cho phần còn lại; nó không buộc quyết định ngay lập tức theo một tiêu chí đơn lẻ.

## 8. Chọn lịch có trọng số: khi tối ưu cục bộ khác tối ưu toàn cục

Cho các hoạt động `i` với `[s_i,f_i)` và giá trị `w_i≥0`. Cần chọn các khoảng không chồng lấn sao cho **tổng trọng số tối đa**.

Dù bài toán gần giống chọn nhiều buổi nhất, quy tắc “kết thúc sớm nhất” không còn được chứng minh tối ưu cho mục tiêu trọng số.

### 8.1. Chuyển sang quy hoạch động

Sắp hoạt động theo thời điểm kết thúc:

\[
f_1\le f_2\le\cdots\le f_n.
\]

Gọi `p(i)` là chỉ số lớn nhất `j<i` sao cho `f_j≤s_i`; nếu không có, đặt `p(i)=0`. Đặt `OPT(i)` là tổng trọng số lớn nhất sử dụng **chỉ `i` hoạt động đầu**; `OPT(0)=0`.

Mọi nghiệm tối ưu cho `i` hoạt động đầu thuộc một trong hai trường hợp:

- **Không chọn hoạt động `i`:** tối ưu bằng `OPT(i−1)`.
- **Chọn hoạt động `i`:** tối ưu bằng `w_i+OPT(p(i))`.

Suy ra:

\[
OPT(i)=\max\{OPT(i-1),\ w_i+OPT(p(i))\}.
\]

Thuật toán không nhất thiết chọn hoạt động có thời điểm kết thúc sớm nhất. Nó **so sánh hai nhánh** tại mỗi trạng thái, lưu kết quả để tránh tính lại.

### 8.2. Ví dụ mã Python

~~~python
from bisect import bisect_right

def lich_trong_so(activities):
    """
    activities: các bộ (start, finish, weight)
    Trả tổng trọng số lớn nhất, không chồng lấn.
    """
    jobs = sorted(activities, key=lambda x: x[1])
    for start, finish, weight in jobs:
        if not start < finish or weight < 0:
            raise ValueError("Can start < finish va weight >= 0")

    n = len(jobs)
    finishes = [job[1] for job in jobs]
    dp = [0] * (n + 1)

    for i, (start, finish, weight) in enumerate(jobs, start=1):
        # Chỉ tìm trong các công việc đứng trước i.
        j = bisect_right(finishes, start, 0, i - 1)
        dp[i] = max(dp[i - 1], weight + dp[j])

    return dp[n]


print(lich_trong_so([(1, 3, 4), (3, 5, 4), (1, 5, 9)]))
# 9
~~~

Ở đây `bisect_right` trả về **số hoạt động trước `i` có thời điểm kết thúc không vượt `start`** (vì `finishes` đã sắp xếp); đó chính là chỉ số `p(i)` khi chuyển về cách đánh chỉ số 1-based của công thức. Sắp xếp `O(n log n)`, tìm nhị phân `n` lần `O(n log n)`, bộ nhớ `O(n)`.

**Kết luận:** thuật toán tham lam không phải “cách làm đơn giản hơn luôn đúng”. Nó là một lựa chọn cần chứng minh cho **đúng mục tiêu**; khi cấu trúc lựa chọn không an toàn, quy hoạch động có thể là hướng thay thế chính xác.

## 9. Cây khung nhỏ nhất: tham lam dựa trên tính chất nhát cắt

### 9.1. Bài toán cây khung nhỏ nhất

Cho đồ thị **vô hướng, liên thông, hữu hạn** `G=(V,E)`, mỗi cạnh `e` có trọng số thực hữu hạn `w(e)`. Một **cây khung (spanning tree)** là tập cạnh:

- Kết nối được tất cả đỉnh.
- Không tạo chu trình.
- Có đúng `|V|−1` cạnh nếu `|V|≥1`.

**Cây khung nhỏ nhất (Minimum Spanning Tree — MST)** tối thiểu hóa tổng trọng số:

\[
w(T)=\sum_{e\in T}w(e).
\]

Ví dụ: kết nối các máy trong một mạng nội bộ với tổng chi phí dây thấp nhất theo một mô hình đơn giản, nơi mỗi cạnh khả dĩ mang chi phí thiết lập.

MST **không phải** bài toán tìm đường đi ngắn nhất từ một đỉnh đến các đỉnh còn lại. Một cây có tổng trọng số các cạnh thấp nhất có thể không tối thiểu hóa khoảng cách đường đi từ một máy chủ gốc đến từng máy.

### 9.2. Tính chất nhát cắt (cut property)

Một **nhát cắt** chia tập đỉnh thành hai phần không rỗng `S` và `V\S`. Một cạnh **băng qua nhát cắt** nếu hai đầu mút nằm ở hai phía khác nhau.

Giả sử đã có một tập cạnh `A` là tập con của **một MST nào đó**, và không cạnh nào trong `A` băng qua một nhát cắt cụ thể. Một cạnh `e` có trọng số **nhỏ nhất trong các cạnh băng qua nhát cắt ấy** là một lựa chọn **an toàn**: có một MST chứa `A∪{e}`.

Điều này chính là cấu trúc chứng minh cho các thuật toán tham lam xây MST.

### 9.3. Vì sao cạnh nhẹ nhất qua nhát cắt là an toàn?

Lấy một MST `T` có chứa `A`. Nếu `T` đã chứa cạnh `e`, xong.

Nếu `T` chưa chứa `e`:

1. Thêm `e` vào `T` sẽ tạo **một chu trình duy nhất**.
2. Chu trình đi từ một phía nhát cắt sang phía kia qua `e` nên phải có **ít nhất một cạnh khác `f` cũng băng qua nhát cắt** để quay về.
3. Vì không cạnh nào thuộc `A` băng qua nhát cắt, `f` không thuộc `A`.
4. Do `e` nhẹ nhất qua nhát cắt, `w(e)≤w(f)`.
5. Thay `f` bằng `e`: `T' = T − {f} + {e}` vẫn là cây khung, vẫn chứa `A` và có tổng trọng số **không lớn hơn** `T`.

Bởi `T` đã tối ưu, `T'` cũng tối ưu. Như vậy ta đã **hoán đổi** để đưa cạnh tham lam `e` vào một MST mà không mất tính tối ưu.

Đây là một chứng minh hoán đổi hoàn chỉnh: vừa giữ được **kết nối**, **không chu trình**, vừa giữ **trọng số tối ưu**.

### 9.4. Thuật toán Kruskal

**Kruskal** duyệt các cạnh theo trọng số tăng dần. Một cạnh được chọn nếu hai đầu mút của nó hiện ở **hai thành phần liên thông khác nhau** trong rừng cạnh đã chọn; nếu hai đầu mút đã kết nối, thêm cạnh sẽ tạo chu trình nên bỏ qua.

~~~text
Sắp các cạnh theo trọng số tăng dần.
A := tập cạnh rỗng.

Với mỗi cạnh (u, v, w) theo thứ tự:
    nếu u và v đang thuộc hai thành phần khác nhau:
        thêm cạnh vào A
        hợp nhất hai thành phần

Khi A có V-1 cạnh, trả về A.
~~~

Đối với một cạnh nối hai thành phần `C_1` và `C_2` được chọn bởi Kruskal, có thể xét nhát cắt `(C_1, V\C_1)`. Không có cạnh đã chọn nào băng qua nhát cắt này. Vì tất cả cạnh có trọng số nhỏ hơn đã được xét và nếu nối hai thành phần hiện tại thì đã được thêm, cạnh đang được chọn là cạnh nhẹ nhất băng qua nhát cắt phù hợp (các trường hợp bằng trọng số vẫn an toàn). Vì vậy tính chất nhát cắt bảo đảm bước chọn đúng.

### 9.5. Cài đặt Kruskal bằng Disjoint Set Union

~~~python
def kruskal(n: int, edges: list[tuple[int, int, int]]):
    """Đỉnh được đánh số 0..n-1; edges gồm (u, v, weight)."""
    if n < 0:
        raise ValueError("n phai khong am")

    parent = list(range(n))
    size = [1] * n

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> bool:
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        if size[ra] < size[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        size[ra] += size[rb]
        return True

    for u, v, _ in edges:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError("Dinh nam ngoai khoang 0..n-1")

    chosen = []
    total = 0

    for u, v, weight in sorted(edges, key=lambda e: e[2]):
        if union(u, v):
            chosen.append((u, v, weight))
            total += weight
            if len(chosen) == max(0, n - 1):
                break

    if n > 0 and len(chosen) != n - 1:
        raise ValueError("Do thi khong lien thong: khong co MST")

    return total, chosen


edges = [
    (0, 1, 1), (1, 2, 2), (0, 2, 3),
    (2, 3, 4), (1, 3, 5),
]
print(kruskal(4, edges)[0])  # 7
~~~

**Bất biến:** các cạnh trong `chosen` không tạo chu trình và vẫn có thể được mở rộng thành một MST. Khi đủ `n−1` cạnh trong đồ thị liên thông, ta có một cây khung tối ưu.

Với đồ thị **không liên thông**, Kruskal vẫn có thể tạo **rừng khung nhỏ nhất (minimum spanning forest)** cho từng thành phần, nhưng không có cây khung nối tất cả đỉnh. Mã trên chủ động báo lỗi trong trường hợp đó. Thuật toán có thể xử lý cạnh **trọng số âm**, vì chứng minh nhát cắt không đòi trọng số không âm. Để có thứ tự sắp xác định, trọng số phải so sánh được; các giá trị `NaN` không phù hợp với giả định thứ tự thông thường.

Thời gian sắp cạnh `O(E log E)`, cộng các thao tác DSU gần hằng số trung bình suy rộng `O(E α(V))` trong cấu trúc nén đường đi và hợp nhất theo kích thước; bộ nhớ phụ `O(V+E)` khi cần giữ bản sao thứ tự cạnh.

### 9.6. Prim và sự khác biệt với “chọn cạnh nhỏ nhất bất kỳ”

**Prim** bắt đầu từ một đỉnh, lần lượt chọn cạnh nhẹ nhất băng qua nhát cắt giữa **tập đỉnh đã có trong cây** và phần còn lại. Nó cũng dựa vào tính chất nhát cắt.

Không nên nhầm hai thuật toán với chiến lược đơn giản “luôn lấy cạnh có trọng số nhỏ nhất, không cần quan tâm cấu trúc”. Chọn cạnh nhỏ nhất mà **không kiểm tra chu trình** có thể tạo một tam giác thay vì cây khung.

Kruskal dùng DSU để bảo đảm **không chu trình**; Prim duy trì một cây đang mở rộng và chọn cạnh nối từ cây sang ngoài, nên mỗi lần thêm đúng một đỉnh mới.

## 10. Dijkstra: chốt đỉnh gần nhất chỉ an toàn với trọng số không âm

### 10.1. Bài toán đường đi ngắn nhất

Cho đồ thị có hướng hoặc vô hướng với trọng số cạnh **không âm**, điểm xuất phát `s`. Cần tìm độ dài đường đi ngắn nhất từ `s` đến từng đỉnh.

Gọi `δ(s,v)` là khoảng cách ngắn nhất thực sự từ `s` đến `v` (hoặc `+∞` nếu không thể đến). Thuật toán Dijkstra duy trì `dist[v]`, là độ dài đường đi **tốt nhất đã biết** tới `v`, và chọn đỉnh chưa chốt có `dist` **nhỏ nhất** để chốt.

Một thao tác **relax (nới lỏng cạnh)** cho cạnh `u→v` trọng số `w`:

\[
dist[v]\leftarrow\min(dist[v],\ dist[u]+w).
\]

Thuật toán có thể cập nhật `dist[v]` nhiều lần trước khi chốt `v`, nhưng khi đã chốt thì không thay đổi nữa trong cách diễn giải chuẩn của Dijkstra.

### 10.2. Lý do “chốt gần nhất” là an toàn

Giả sử `u` là đỉnh **chưa chốt** có khoảng cách tạm thời nhỏ nhất. Muốn chứng minh `dist[u]=δ(s,u)`, xét một đường đi thực sự ngắn nhất `P` từ `s` đến `u` và giả sử tồn tại đường đi ngắn hơn `dist[u]`.

Trên `P`, lấy `y` là đỉnh **đầu tiên chưa chốt**, và `x` là đỉnh trước `y` đã chốt (ngoại trừ trường hợp chính `s` là đầu tiên; khi đó khoảng cách 0 đã được biết). Theo bất biến các đỉnh đã chốt có khoảng cách đúng, khi `x` được xử lý, cạnh `x→y` đã được nới lỏng. Vì vậy `dist[y]` không lớn hơn độ dài tiền tố của `P` tới `y`.

Do các cạnh đều **không âm**, độ dài tiền tố không lớn hơn độ dài cả `P`. Suy ra:

\[
dist[y]\le\operatorname{length}(P)\;<\;dist[u].
\]

Nhưng `u` được chọn có `dist` nhỏ nhất trong các đỉnh chưa chốt, nên không thể tồn tại `y` chưa chốt với `dist[y]<dist[u]`. Mâu thuẫn.

Vậy việc chốt `u` là an toàn. Sau khi chốt, các cạnh đi ra `u` được nới lỏng để cập nhật những đường đi khả dĩ cho các đỉnh còn lại.

**Chỗ dùng giả định không âm** là đoạn “độ dài tiền tố không lớn hơn độ dài toàn đường”. Nếu có cạnh âm, lập luận này có thể sai.

### 10.3. Ví dụ cạnh âm khiến quyết định chốt không an toàn

Xét đồ thị có hướng:

~~~text
s --(2)--> a
 \
  --(5)--> b --(-4)--> a
~~~

Khoảng cách theo cạnh trực tiếp là `dist[a]=2` và `dist[b]=5`. Dijkstra kiểu **chốt mỗi đỉnh một lần** sẽ chốt `a` trước `b` với khoảng cách 2. Nhưng đường `s→b→a` có tổng chi phí:

\[
5+(-4)=1.
\]

Vậy khoảng cách đúng đến `a` là 1. Quy tắc chốt không còn an toàn nếu cho phép cạnh âm.

Điều này **không** có nghĩa mọi đồ thị chứa cạnh âm đều không có thuật toán đường đi ngắn nhất. Với đồ thị có hướng có cạnh âm nhưng **không có chu trình âm đạt được từ nguồn làm khoảng cách đến đích không có giá trị hữu hạn**, có thể dùng những thuật toán như **Bellman–Ford** để tính khoảng cách và phát hiện chu trình âm đạt được.

### 10.4. Cài đặt Dijkstra với hàng đợi ưu tiên

~~~python
import heapq

def dijkstra(n: int, edges: list[tuple[int, int, int]], source: int):
    """Đồ thị có hướng, các cạnh (u, v, w), w >= 0."""
    if n <= 0 or not (0 <= source < n):
        raise ValueError("So dinh va dinh nguon khong hop le")

    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        if not (0 <= u < n and 0 <= v < n) or w < 0:
            raise ValueError("Dinh ngoai mien hoac trong so am")
        adj[u].append((v, w))

    dist = [float("inf")] * n
    dist[source] = 0
    queue = [(0, source)]

    while queue:
        du, u = heapq.heappop(queue)
        if du != dist[u]:  # phần tử cũ, đã có đường tốt hơn
            continue
        for v, w in adj[u]:
            candidate = du + w
            if candidate < dist[v]:
                dist[v] = candidate
                heapq.heappush(queue, (candidate, v))

    return dist


print(dijkstra(4, [(0, 1, 2), (0, 2, 7),
                   (1, 2, 1), (2, 3, 4)], 0))
# [0, 2, 3, 7]
~~~

Với `V` đỉnh, `E` cạnh, dùng danh sách kề và heap nhị phân, thời gian thường được ghi `O((V+E)\log V)` trên đồ thị đơn thích hợp; khi cài đặt heap cho phép nhiều bản ghi cũ, cách biểu diễn tổng quát chính xác hơn là `O((V+E)\log(V+E))` với `O(V+E)` bộ nhớ trong trường hợp xấu nhất, vì có thể đẩy nhiều bản ghi vào heap. Không được bỏ qua chi phí kiểm tra dữ liệu hoặc xử lý trọng số kiểu lớn trong những mô hình chi tiết.

Cài đặt trên sử dụng phép so sánh bình thường của Python và chỉ minh họa trọng số số học hữu hạn thông thường; nếu cho phép `NaN`, phép toán so sánh có thể phá giả định của thuật toán.

### 10.5. Phân biệt Dijkstra với Prim

Cả hai đều dùng hàng đợi ưu tiên và một kiểu chọn “nhỏ nhất”, nhưng **đại lượng được tối ưu khác nhau**:

- **Dijkstra:** chọn đỉnh có **tổng độ dài đường đi từ nguồn** tạm thời nhỏ nhất.
- **Prim:** chọn **cạnh nhẹ nhất nối cây đang xây với phần đỉnh còn lại**.
- **Kruskal:** chọn **cạnh nhẹ nhất toàn cục còn phù hợp với điều kiện không chu trình**.

Các quy tắc trông tương tự, nhưng không thể hoán đổi chúng vì **bất biến và chứng minh an toàn khác nhau**.

## 11. Huffman: ghép hai tần suất nhỏ nhất để mã hóa tối ưu

### 11.1. Bài toán mã tiền tố

Một bảng chữ cái hữu hạn có các ký hiệu với tần suất xuất hiện `f_i≥0`. Ta muốn gán cho mỗi ký hiệu một chuỗi bit sao cho:

- Không mã của ký hiệu nào là **tiền tố** của mã ký hiệu khác (*prefix-free code*).
- Có thể giải mã luồng bit theo ranh giới mã mà không cần dấu phân tách từng ký hiệu.
- Tổng độ dài có trọng số nhỏ nhất:

\[
L=\sum_i f_i\ell_i,
\]

trong đó `\ell_i` là số bit của mã ký hiệu `i`.

Mô hình mã nhị phân có thể biểu diễn bằng một **cây nhị phân**, mỗi ký hiệu ở một lá; độ sâu của lá tương ứng với độ dài mã.

### 11.2. Lựa chọn tham lam của Huffman

**Huffman** lặp lại:

1. Lấy **hai nút có trọng số nhỏ nhất**.
2. Ghép thành nút cha có trọng số bằng tổng của chúng.
3. Đưa nút cha trở lại hàng đợi ưu tiên.
4. Tiếp tục cho đến khi còn một gốc.

Ví dụ tần suất:

| Ký hiệu | Tần suất |
| --- | ---: |
| A | 5 |
| B | 9 |
| C | 12 |
| D | 13 |
| E | 16 |
| F | 45 |

Quá trình ghép:

~~~text
5 + 9   -> 14
12 + 13 -> 25
14 + 16 -> 30
25 + 30 -> 55
45 + 55 -> 100
~~~

Tổng số bit cho các ký hiệu xuất hiện đúng số lần như bảng là:

\[
L=14+25+30+55+100=224\ \text{bit}.
\]

Đây là tổng trọng số các lần ghép, bằng tổng tần suất nhân độ sâu lá trong cây kết quả. Nó **chưa bao gồm** chi phí lưu bảng mã/cây mã, header, căn chỉnh byte hay metadata của định dạng tệp thực tế.

### 11.3. Vì sao hai tần suất nhỏ nhất có thể ghép trước?

Trong một cây mã tiền tố nhị phân tối ưu với ít nhất hai ký hiệu có tần suất dương:

1. Ta có thể chọn một cây tối ưu mà **hai lá sâu nhất** là anh em.
2. Các tần suất nhỏ nhất có thể được gán cho những lá sâu nhất mà **không làm tăng tổng** `∑f_i\ell_i`: nếu một ký hiệu tần suất nhỏ ở lá nông hơn và ký hiệu tần suất lớn ở lá sâu hơn, đổi chỗ chúng không tăng chi phí.
3. Vì vậy tồn tại cây tối ưu trong đó **hai ký hiệu có tần suất nhỏ nhất là hai lá anh em sâu nhất**.
4. Gộp hai lá đó thành một ký hiệu giả có tần suất `f_a+f_b`. Phần cây còn lại phải là một cây mã tối ưu cho bài toán nhỏ hơn; nếu không, có thể thay bằng cây tốt hơn và cải thiện nghiệm ban đầu.
5. Lặp lập luận này cho bài toán nhỏ hơn.

Đây là **chứng minh lựa chọn tham lam** kết hợp với **cấu trúc con tối ưu**. Tính đúng không đến từ việc “hai số nhỏ nhất trông hợp lý”, mà từ khả năng **tồn tại một cây tối ưu có thể đưa chúng về cùng một nhánh**.

### 11.4. Mã Huffman không phải mọi phương pháp nén

Huffman tối ưu tổng độ dài mã trong **lớp mã tiền tố nhị phân theo ký hiệu** với tần suất đã cho và các giả định thường dùng. Nó không nhất thiết tạo tệp nhỏ nhất trong mọi mô hình nén:

- Nén theo cặp ký hiệu, từ điển hoặc mô hình ngữ cảnh có thể khai thác cấu trúc phức tạp hơn.
- Mã nhị phân phải lưu và truyền đủ thông tin để giải mã, trong đó có mô tả bảng mã nếu phía nhận chưa biết.
- Mã tối ưu không nhất thiết duy nhất khi có tần suất bằng nhau.
- Với **chỉ một ký hiệu**, độ dài mã bằng 0 có thể được chấp nhận trong mô hình toán học nếu độ dài thông điệp đã biết; một định dạng thực tế thường chọn mã ít nhất một bit cho mỗi ký hiệu hoặc có quy tắc riêng.

### 11.5. Tính chi phí ghép bằng heap

~~~python
from heapq import heapify, heappop, heappush

def huffman_weighted_bits(freq: list[int]) -> int:
    if any(x <= 0 for x in freq):
        raise ValueError("Can tan suat nguyen duong")
    if not freq:
        return 0
    if len(freq) == 1:
        return freq[0]  # quy ước thực tế: mã một ký hiệu dài 1 bit

    heap = list(freq)
    heapify(heap)
    total = 0

    while len(heap) > 1:
        a = heappop(heap)
        b = heappop(heap)
        merged = a + b
        total += merged
        heappush(heap, merged)

    return total


print(huffman_weighted_bits([5, 9, 12, 13, 16, 45]))  # 224
~~~

Với `m` ký hiệu có tần suất dương, heap cho thời gian `O(m log m)` và bộ nhớ `O(m)` trong mô hình các phép cộng/so sánh thông thường. Hàm chỉ tính **tổng độ dài mã** theo quy ước, chưa xây chuỗi bit cụ thể cho từng ký hiệu.

## 12. Khi nào một quy tắc tham lam áp dụng được cho mọi trọng số? Matroid

Các ví dụ có vẻ khác nhau nhưng cùng dựa trên cấu trúc **tập nghiệm hợp lệ**. Một trong những lý thuyết tổng quát hóa chiến lược tham lam là **matroid**.

Một matroid là cặp `(E,\mathcal I)`, trong đó `E` là tập phần tử hữu hạn, còn `\mathcal I` là họ những tập con được gọi là **độc lập**, thỏa:

1. **Không rỗng:** `∅∈\mathcal I`.
2. **Di truyền:** nếu `A∈\mathcal I` và `B⊆A` thì `B∈\mathcal I`.
3. **Tiên đề trao đổi:** nếu `A,B∈\mathcal I` và `|A|<|B|`, tồn tại một `e∈B\A` sao cho `A∪{e}∈\mathcal I`.

Tiên đề trao đổi là chìa khóa: tập độc lập nhỏ hơn có thể được **mở rộng bằng một phần tử** từ tập độc lập lớn hơn mà vẫn giữ tính độc lập.

### 12.1. Ví dụ: matroid đồ thị

Cho đồ thị vô hướng `G=(V,E)`, xét `\mathcal I` là họ các **tập cạnh không tạo chu trình**. Họ này là matroid đồ thị (*graphic matroid*). Các tập độc lập cực đại khi đồ thị liên thông chính là **cây khung**.

Vì có cấu trúc trao đổi, việc chọn cạnh theo **trọng số tăng dần** và bỏ cạnh tạo chu trình (Kruskal) tìm ra một cơ sở có tổng trọng số nhỏ nhất. Lựa chọn cạnh được hỗ trợ bằng lập luận hoán đổi về cây và nhát cắt.

Đối với một matroid hữu hạn, thuật toán duyệt phần tử theo **trọng số giảm dần** và chỉ thêm khi còn độc lập tìm một **cơ sở trọng số lớn nhất**. Nếu mục tiêu thay thành tập độc lập trọng số lớn nhất cho phép bỏ phần tử, cần chú ý xử lý trọng số âm; với trọng số không âm, mở rộng thành cơ sở không làm giảm mục tiêu.

### 12.2. Vì sao chọn khoảng không trùng không phải matroid tổng quát?

Lấy ba khoảng:

~~~text
I = [0, 3)
J = [0, 1)
K = [1, 3)
~~~

Xét họ các tập khoảng **đôi một không chồng lấn**.

- `A={I}` hợp lệ.
- `B={J,K}` cũng hợp lệ.
- `|A|=1<2=|B|`.
- Nhưng không thể thêm `J` hoặc `K` vào `A` vì cả hai đều chồng lấn `I`.

Vậy **tiên đề trao đổi thất bại**, nên họ tập khoảng không chồng lấn nói chung không phải một matroid.

Điều này giải thích một điểm tinh tế: **tham lam kết thúc sớm nhất vẫn tối ưu cho số khoảng**, nhưng **không** có bảo đảm rằng bất cứ quy tắc sắp theo trọng số nào cũng tối ưu. Cấu trúc để tham lam đúng ở bài toán khoảng thời gian **khác** cấu trúc matroid cho mọi trọng số.

### 12.3. Không biến matroid thành “điều kiện cần” cho mọi tham lam

Matroid là một **điều kiện cấu trúc mạnh**, đủ cho thuật toán tham lam tối ưu theo trọng số ở lớp bài toán tương ứng. Nhưng tham lam còn đúng trong nhiều trường hợp **không phải matroid**, như:

- Lập lịch nhiều khoảng nhất theo kết thúc sớm.
- Ba lô phân số theo mật độ giá trị.
- Dijkstra với trọng số cạnh không âm.
- Huffman cho mã tiền tố có tần suất xác định.

Bởi vậy không thể kết luận “không phải matroid thì không thể dùng tham lam”. Cần tìm **định lý cấu trúc phù hợp với từng bài toán**.

## 13. Tham lam đôi khi chỉ cho nghiệm xấp xỉ: bài toán Set Cover

### 13.1. Phát biểu bài toán

Cho tập các phần tử cần phủ `U` và một họ tập con `S_1,\ldots,S_m`. Cần chọn **ít tập con nhất** sao cho hợp của chúng chứa toàn bộ `U`.

Ví dụ một nền tảng kiểm thử có tập yêu cầu cần bao phủ và mỗi bộ kiểm thử thỏa một số yêu cầu; ta muốn chọn ít bộ kiểm thử nhất để phủ đủ yêu cầu.

Một thuật toán tham lam tự nhiên:

1. Bắt đầu với các phần tử chưa được phủ là toàn bộ `U`.
2. Mỗi bước chọn tập con phủ được **nhiều phần tử chưa được phủ nhất**.
3. Đánh dấu các phần tử mới được phủ.
4. Lặp cho tới khi đã phủ hết hoặc không còn tập nào phủ được phần tử thiếu.

### 13.2. Tham lam có thể không tối ưu

Cho:

\[
U=\{1,2,3,4,5,6\}.
\]

Các tập:

\[
A=\{1,2,3,4\},\quad
B=\{1,2,5\},\quad
C=\{3,4,6\}.
\]

Bước đầu, A phủ 4 phần tử; B và C chỉ phủ 3, nên tham lam chọn A. Sau đó cần cả B để phủ phần tử 5 và C để phủ phần tử 6, tổng **3 tập**.

Nhưng chọn **B và C** đã phủ toàn bộ `U`, chỉ cần **2 tập**. Lựa chọn cục bộ “phủ nhiều nhất lúc này” không tạo nghiệm tối ưu trong trường hợp này.

### 13.3. Vẫn có bảo đảm xấp xỉ

Với **Set Cover không trọng số** và giả định họ các tập con có thể phủ toàn bộ `U`, thuật toán tham lam nói trên có **hệ số xấp xỉ không vượt số điều hòa**:

\[
H_{|U|}=\sum_{i=1}^{|U|}\frac1i
\le 1+\ln|U|.
\]

Nghĩa là số tập tham lam chọn không vượt `H_|U|` lần số tập của một nghiệm tối ưu. Nó có thể **không đạt tối ưu**, nhưng chất lượng có **cận lý thuyết**.

Trong Set Cover có **chi phí cho mỗi tập**, một biến thể chọn tập theo **chi phí trên mỗi phần tử mới được phủ**; với các giả định thông dụng cũng có bảo đảm xấp xỉ kiểu điều hòa.

**Bài học:** “tham lam đúng” có nhiều cấp độ:

- **Tối ưu tuyệt đối** trong bài toán và giả định đã chứng minh.
- **Xấp xỉ có bảo đảm** nhưng không chắc tối ưu.
- **Heuristic** không có cận chất lượng đã chứng minh trong mô hình đang xét.

Không nên gắn nhãn cả ba là “thuật toán tham lam luôn đúng” theo cùng một nghĩa.

## 14. Tham lam trực tuyến khác tham lam ngoại tuyến

Các chứng minh ở trên thường ngầm giả định thuật toán **biết toàn bộ đầu vào trước khi bắt đầu lựa chọn** (*offline*).

Ví dụ, muốn chọn khoảng **kết thúc sớm nhất**, thuật toán phải biết những khoảng nào tồn tại để so sánh.

Trong bài toán **trực tuyến (online)**, các hoạt động xuất hiện theo thời gian và thuật toán có thể phải quyết định chấp nhận hay từ chối **ngay khi chúng đến**, không được biết các hoạt động trong tương lai.

Ví dụ:

- Ban đầu xuất hiện một buổi `[0,10)`; thuật toán trực tuyến có thể chấp nhận.
- Sau đó mới xuất hiện các buổi `[1,2)`, `[2,3)`, `[3,4)`, `[4,5)`.

Người biết toàn bộ danh sách từ đầu có thể chọn bốn buổi ngắn; người đã chấp nhận buổi dài và không được hủy quyết định chỉ chọn được một. Đây không phải phản ví dụ bác bỏ chứng minh **tham lam kết thúc sớm nhất ngoại tuyến**, vì **mô hình thông tin và khả năng thay đổi quyết định** đã khác.

Trong thuật toán online, chất lượng thường được phân tích bằng **tỉ lệ cạnh tranh (competitive ratio)** so với một thuật toán biết trước toàn bộ đầu vào. Tỉ lệ này còn phụ thuộc đối thủ có thể điều chỉnh dữ liệu, thứ tự đến, quyền trì hoãn quyết định và tính ngẫu nhiên của thuật toán.

### 14.1. Một trường hợp quyết định không thể chờ

Một hệ thống quảng cáo phải phân bổ suất hiển thị ngay lúc yêu cầu tới; một hệ thống lưu lượng phải đưa ra quyết định định tuyến ngay thời điểm có gói tin. Quy tắc tham lam hữu ích vì **nhanh**, nhưng tính tối ưu offline không tự đảm bảo hiệu quả online.

Khi lập luận về một giải thuật, hãy hỏi: **thuật toán biết trước toàn bộ tập ứng viên hay chỉ nhìn thấy từng phần?** Đây là một **điều kiện của bài toán**, không phải chi tiết triển khai không đáng kể.

## 15. Quy tắc phá hòa, dữ liệu đặc biệt và số học

### 15.1. Lựa chọn bằng nhau có thể có nhiều nghiệm tối ưu

Trong Kruskal, nếu nhiều cạnh có trọng số bằng nhau, có thể tồn tại **nhiều cây khung nhỏ nhất khác nhau**. Chọn một cạnh nhẹ nhất trong nhát cắt phù hợp vẫn an toàn, nhưng tập cạnh cuối có thể khác giữa các lần chạy.

Trong Huffman, các ký hiệu cùng tần suất có thể sinh **nhiều cây mã tối ưu** và nhiều bộ mã nhị phân khác nhau có cùng tổng độ dài.

Trong lịch không chồng lấn, hai khoảng có **cùng thời điểm kết thúc** có thể thay nhau nếu cả hai là ứng viên đang hợp lệ, vì thay thế vẫn để lại cùng thời điểm bắt đầu cho phần còn lại.

Tuy nhiên, **không phải mọi thuật toán tham lam đều cho phép phá hòa tùy ý**. Nếu chứng minh yêu cầu một quy tắc thứ cấp để tránh vi phạm điều kiện, code cũng phải thực thi quy tắc đó.

### 15.2. Biên và đầu vào rỗng

- Lịch hoạt động rỗng: lịch tối ưu rỗng, giá trị bằng 0.
- Tập đỉnh chỉ có một đỉnh: MST có 0 cạnh và tổng trọng số 0.
- Đồ thị không liên thông: không tồn tại MST nối tất cả đỉnh; cần báo lỗi hoặc tính rừng khung.
- Đỉnh không thể tới từ nguồn Dijkstra: khoảng cách vẫn là `+∞`.
- Ba lô phân số sức chứa 0: không lấy món nào.
- Đổi tiền với mục tiêu 0: số đồng tối thiểu là 0.
- Trường hợp khoảng chỉ chạm tại ranh giới: tính tương thích phụ thuộc cách định nghĩa khoảng.

Những trường hợp này có thể không làm thay đổi định lý, nhưng dễ bộc lộ lỗi lập trình.

### 15.3. Số thực và trọng số âm

Các thuật toán không có chung giả định về trọng số:

| Thuật toán | Điều kiện về trọng số cần chú ý |
| --- | --- |
| Kruskal / Prim cho MST | Có thể có **trọng số âm**; cần so sánh được một cách nhất quán |
| Dijkstra | Yêu cầu **mọi trọng số cạnh không âm** trong bảo đảm chuẩn |
| Ba lô phân số | Với chứng minh theo mật độ giá trị, cần trọng lượng dương và giá trị tuyến tính; giá trị âm không nên tự động lấy vào |
| Huffman | Tần suất không âm; nếu bằng 0 có thể xử lý tách biệt, tùy định dạng mã |
| Lập lịch tối đa số khoảng | Không cần trọng số; yêu cầu khoảng có điểm đầu, điểm cuối hợp lệ |
| Lập lịch trọng số dùng DP | Trọng số có thể định nghĩa rộng hơn nếu cho phép bỏ tất cả, nhưng phải nhất quán với đặc tả |

Nếu dữ liệu dùng số thực dấu phẩy động, những phép so sánh rất gần nhau có thể bị ảnh hưởng bởi **sai số biểu diễn**. Nếu có giá trị `NaN`, thứ tự “nhỏ hơn/lớn hơn” không còn đáp ứng tính chất sắp xếp thông thường. Với các ứng dụng tài chính, khoảng cách hoặc thời gian, nên cân nhắc kiểu số và quy ước làm tròn phù hợp.

## 16. Kiểm chứng một giải thuật tham lam bằng phản ví dụ và kiểm thử

**Một chứng minh toán học** khẳng định tính đúng của quy tắc trên **mọi đầu vào hợp lệ** trong mô hình. Kiểm thử giúp phát hiện lỗi cài đặt và phản ví dụ cho giả thuyết sai, nhưng không thể thay thế chứng minh tổng quát nếu miền đầu vào rất lớn hoặc vô hạn.

Một quy trình thực tế:

1. Viết rõ **quy tắc tham lam**, không mô tả mơ hồ “chọn tốt nhất”.
2. Liệt kê **mọi giả định** về dữ liệu và ràng buộc.
3. Tạo các trường hợp **cực nhỏ** để xem có phản ví dụ không.
4. Xây dựng một **bộ giải vét cạn chính xác** cho đầu vào nhỏ.
5. So sánh kết quả của tham lam với vét cạn trên nhiều đầu vào nhỏ, bao gồm trường hợp biên.
6. Nếu có phản ví dụ, ghi lại **vì sao bước cục bộ gây mất tối ưu**.
7. Nếu chưa có phản ví dụ, vẫn phải hoàn thiện **chứng minh hoán đổi hoặc bất biến** nếu muốn kết luận tổng quát.

### 16.1. Vét cạn để đối chiếu bài toán lập lịch

~~~python
from itertools import combinations

def brute_force_interval_count(intervals):
    """
    intervals: danh sách các bộ (start, finish).
    Chỉ dùng cho đầu vào nhỏ vì số tập con tăng theo 2^n.
    """
    n = len(intervals)
    best = 0

    for k in range(n + 1):
        for chosen in combinations(intervals, k):
            by_start = sorted(chosen, key=lambda x: x[0])
            valid = all(
                by_start[j][1] <= by_start[j + 1][0]
                for j in range(len(by_start) - 1)
            )
            if valid:
                best = max(best, k)

    return best


def greedy_interval_count(intervals):
    by_finish = sorted(intervals, key=lambda x: x[1])
    last = float("-inf")
    count = 0

    for start, finish in by_finish:
        if start >= last:
            count += 1
            last = finish

    return count


sample = [(1, 4), (3, 5), (0, 6), (5, 7),
          (3, 9), (5, 9), (6, 10), (8, 11),
          (8, 12), (2, 14), (12, 16)]
assert greedy_interval_count(sample) == brute_force_interval_count(sample)
print(greedy_interval_count(sample))  # 4
~~~

Với `n` hoạt động, vét cạn duyệt `2^n` tập con; nếu sắp xếp từng tập con, chi phí có thể lên `O(n\log n\cdot2^n)` trong trường hợp xấu nhất. Mã này chỉ dành cho các tập nhỏ để kiểm tra cài đặt.

**Lưu ý:** hàm kiểm tra trên giả sử tất cả khoảng hợp lệ `start<finish`. Nếu đầu vào có khoảng rỗng, thời gian không xác định hoặc số `NaN`, phải có bước xác minh đầu vào riêng.

### 16.2. Phản ví dụ là bằng chứng mạnh để bác bỏ một quy tắc

Chỉ cần một ví dụ:

~~~text
Mệnh giá:       1, 3, 4
Số tiền:        6
Tham lam:       4 + 1 + 1 = 3 đồng
Tối ưu:         3 + 3     = 2 đồng
~~~

là đủ bác bỏ mệnh đề “với **mọi** hệ mệnh giá, chọn đồng lớn nhất luôn cho số đồng ít nhất”. Ngược lại, thử hàng triệu số tiền của một hệ mệnh giá vẫn chưa đủ để chứng minh tính đúng với **mọi** số tiền nếu không có lập luận bổ sung.

### 16.3. Kiểm tra bất biến tại mỗi bước

Một số bất biến có thể đưa vào test:

- Sau mỗi bước chọn lịch, các khoảng đã chọn không chồng lấn.
- Sau mỗi lần thêm cạnh của Kruskal, tập cạnh đã chọn không có chu trình.
- Với Dijkstra, các khoảng cách đã chốt khớp với khoảng cách chính xác trong mô hình trọng số không âm.
- Với Huffman, hàng đợi ưu tiên chỉ chứa các trọng số nút hiện tại, tổng tần suất toàn bộ rừng không đổi qua mỗi lần gộp.
- Với ba lô phân số, tổng trọng lượng đã lấy không vượt sức chứa và không lấy vượt số lượng của món.

Kiểm tra bất biến bằng chương trình không tự chứng minh **tối ưu**, nhưng có thể chỉ ra lỗi triển khai trước khi phải gỡ lỗi ở kết quả cuối.

## 17. Chọn tham lam, quy hoạch động hay phương pháp khác?

| Tình huống | Câu hỏi cấu trúc | Hướng thường dùng |
| --- | --- | --- |
| Có lựa chọn cục bộ an toàn đã chứng minh | Có thể hoán đổi đưa lựa chọn vào nghiệm tối ưu? | **Tham lam** |
| Nghiệm tối ưu phụ thuộc nhiều nhánh cạnh tranh | Có bài toán con lặp và trạng thái hữu hạn phù hợp? | **Quy hoạch động** |
| Cần xét tổ hợp dưới nhiều ràng buộc khó | Có thể cắt bỏ nhánh chắc chắn không tối ưu? | **Quay lui / nhánh cận** |
| Đầu vào lớn, bài toán tối ưu khó | Có thể chấp nhận nghiệm gần tối ưu? | **Xấp xỉ / heuristic** |
| Có một cấu trúc đồ thị đặc biệt | Có nhát cắt, cây, đường đi, thứ tự topo? | Thuật toán chuyên biệt |
| Các quyết định phải đưa ra khi dữ liệu đến | Có được biết tương lai hoặc hủy quyết định không? | **Thuật toán online** |

### 17.1. Quy hoạch động không “tốt hơn” tham lam theo mọi nghĩa

Khi cả hai đều đúng, thuật toán tham lam thường đơn giản, dùng ít trạng thái và dễ tối ưu hóa hơn. Nhưng quy hoạch động hữu ích khi một quyết định hiện tại cần so sánh nhiều khả năng về sau.

Ví dụ chọn khoảng **không trọng số** có tham lam `O(n log n)`; chọn khoảng **có trọng số** có quy hoạch động `O(n log n)` với tiền xử lý và tìm nhị phân. Trong trường hợp này hai phương pháp có cùng bậc thời gian tiệm cận, nhưng cấu trúc chứng minh và giá trị tối ưu cần tính khác nhau.

### 17.2. Khả năng áp dụng quan trọng hơn tên thuật toán

Một đoạn code dùng sắp xếp rồi chọn phần tử đầu chưa đủ để kết luận “đang dùng tham lam đúng”. Nếu chứng minh chỉ đúng với trọng số không âm, không được dùng vô điều kiện cho dữ liệu có cạnh âm. Nếu mục tiêu là **tối đa tổng điểm**, không thể viện dẫn chứng minh cho **tối đa số lượng**.

Khi thay đổi đặc tả, hãy xem lại lựa chọn cục bộ thay vì tái sử dụng một công thức cũ theo tên gọi.

## 18. Bài tập vận dụng kèm gợi ý và lời giải

### Bài 1. Chọn lịch

**Đề:** Có các khoảng `A=[0,4)`, `B=[1,2)`, `C=[2,3)`, `D=[3,5)`, `E=[5,6)`. Chọn số hoạt động không chồng lấn lớn nhất.

**Lời giải:** Sắp theo thời điểm kết thúc: B, C, A, D, E. Tham lam chọn **B [1,2)**, **C [2,3)**, **D [3,5)**, **E [5,6)**, được **4 hoạt động**. A bị bỏ vì giao với lựa chọn trước. Dù A bắt đầu sớm hơn, chọn A chỉ có thể thêm E, cho 2 hoạt động.

### Bài 2. Chứng minh lựa chọn đầu tiên

**Đề:** Trong bài toán chọn tối đa số khoảng, gọi `g` là khoảng kết thúc sớm nhất và `o` là khoảng đầu tiên của một lịch tối ưu. Vì sao đổi `o` thành `g` không làm lịch mất tính hợp lệ?

**Lời giải:** Vì `f_g≤f_o`, mọi khoảng khác trong lịch tối ưu bắt đầu không trước `f_o` nên cũng bắt đầu không trước `f_g`. Do đó lịch vẫn không giao nhau và vẫn có cùng số khoảng. Đây là bước hoán đổi cốt lõi.

### Bài 3. Ba lô phân số

**Đề:** Có hai món `(w,v)=(4,20)` và `(6,24)`, ba lô sức chứa 7. Cho phép lấy phần món. Tham lam lấy bao nhiêu và được giá trị bao nhiêu?

**Lời giải:** Mật độ món đầu 5, món sau 4. Lấy toàn bộ món đầu: trọng lượng 4, giá trị 20. Còn sức chứa 3, lấy một nửa món thứ hai: giá trị 12. Tổng **32**, trọng lượng 7.

### Bài 4. Ba lô 0/1

**Đề:** Với chính hai món ở bài 3, nếu không được chia món thì tham lam theo mật độ giá trị có luôn đúng không?

**Lời giải:** Trong ví dụ riêng này, chọn món đầu giá trị 20, còn món sau không vừa; chọn món thứ hai cho giá trị 24, **tốt hơn**. Vậy quy tắc mật độ giảm dần **sai ngay ở ví dụ này** với sức chứa 7.

### Bài 5. Đổi tiền

**Đề:** Mệnh giá `{1,3,4}`, số tiền `6`. Giải thích vì sao không thể chứng minh quy tắc “lấy mệnh giá lớn nhất” bằng câu “mệnh giá lớn nhất giảm số tiền còn thiếu nhanh nhất”.

**Lời giải:** Giảm số tiền còn thiếu **không đồng nghĩa** giảm **số đồng cuối cùng**. Sau khi lấy 4, phần 2 cần hai đồng 1; lấy 3 khiến phần 3 cần một đồng 3. Mục tiêu tính số đồng phải xét sự kết hợp còn lại.

### Bài 6. Cạnh âm và MST

**Đề:** Đồ thị vô hướng liên thông có vài cạnh trọng số âm. Kruskal còn có thể áp dụng không? Có cần bỏ cạnh âm?

**Lời giải:** Kruskal vẫn đúng với trọng số âm vì tính chất nhát cắt và chứng minh hoán đổi chỉ sử dụng **quan hệ so sánh trọng số**, không yêu cầu không âm. Không được tự bỏ cạnh âm, vì chúng có thể nằm trong MST tối ưu.

### Bài 7. Cạnh âm và Dijkstra

**Đề:** Trong đồ thị có hướng với `s→a` trọng số 2, `s→b` trọng số 5 và `b→a` trọng số −4, vì sao Dijkstra kiểu chốt mỗi đỉnh một lần không đúng?

**Lời giải:** `a` có nhãn 2 nên bị chốt trước `b` có nhãn 5, nhưng đường đi `s→b→a` có tổng 1. Chốt sớm làm mất khả năng sửa nhãn `a` khi xử lý `b`. Điều kiện cạnh không âm là thiết yếu cho chứng minh an toàn.

### Bài 8. Huffman

**Đề:** Với tần suất `{2,3,7}`, hãy tính tổng độ dài có trọng số theo Huffman.

**Lời giải:** Ghép 2 và 3 thành 5, sau đó ghép 5 và 7 thành 12. Tổng chi phí ghép `5+12=17` bit. Cây mã có thể gán ký hiệu tần suất 7 mã dài 1 bit, hai ký hiệu kia dài 2 bit: `7×1+2×2+3×2=17`.

### Bài 9. Set Cover

**Đề:** Với `U={1,2,3,4,5,6}`, `A={1,2,3,4}`, `B={1,2,5}`, `C={3,4,6}`, tham lam chọn nhiều phần tử chưa phủ nhất tốn bao nhiêu tập so với tối ưu?

**Lời giải:** Chọn A trước (phủ 4), sau đó phải chọn B và C để phủ 5,6: **3 tập**. Chọn B và C đã phủ đủ toàn bộ `U`: **2 tập**. Tham lam không tối ưu, dù có bảo đảm xấp xỉ ở bài toán tổng quát.

### Bài 10. Bất biến có đủ để chứng minh tối ưu?

**Đề:** Một thuật toán chọn các khoảng và luôn giữ “những khoảng đã chọn không chồng lấn”. Đã đủ để kết luận nghiệm cuối có số khoảng lớn nhất chưa?

**Lời giải:** Chưa. Bất biến này chỉ chứng minh **tính hợp lệ**. Còn cần chứng minh tiêu chí lựa chọn an toàn, chẳng hạn dùng lập luận hoán đổi cho quy tắc **kết thúc sớm nhất**.

### Bài 11. Chứng minh phản ví dụ bằng vét cạn

**Đề:** Một người đề xuất chọn khoảng có thời lượng ngắn nhất trước, rồi bỏ mọi khoảng giao nhau. Đó có luôn là lời giải tối đa số khoảng không?

**Gợi ý:** Hãy tìm một khoảng rất ngắn nằm giữa hai khoảng **không giao nhau**, nhưng khoảng ngắn ấy giao với cả hai.

**Lời giải:** Lấy `A=[0,2)`, `B=[2,4)` và `C=[1.5,2.5)`. C có thời lượng 1, ngắn hơn A và B (mỗi khoảng dài 2). Tham lam chọn C trước, loại cả A lẫn B, chỉ được 1; nhưng chọn A và B được 2. Vậy “ngắn nhất” không phải tiêu chí cục bộ an toàn cho bài toán này.

### Bài 12. Thay đổi mục tiêu

**Đề:** Trong bài toán lịch, nếu mỗi hoạt động có trọng số riêng, có thể dùng lại chứng minh “kết thúc sớm nhất” không?

**Lời giải:** Không, vì phép hoán đổi có thể **giảm tổng trọng số** dù giữ nguyên số hoạt động. Ví dụ chọn A [1,3) trọng số 4 và B [3,5) trọng số 4 cho tổng 8, trong khi C [1,5) trọng số 9 cho tổng 9. Có thể dùng quy hoạch động với `OPT(i)=max(OPT(i−1),w_i+OPT(p(i)))`.

## 19. Checklist chứng minh tham lam trước khi triển khai

1. **Bài toán tối ưu đã rõ chưa?** Mục tiêu đếm số phần tử, tổng giá trị, tổng chi phí hay khoảng cách?
2. **Tập nghiệm hợp lệ được mô tả chính xác chưa?** Cho phép lặp, chia phần, chồng lấn, chu trình, cạnh âm hoặc ràng buộc khác không?
3. **Một lựa chọn tham lam được xác định duy nhất bằng tiêu chí nào?** Nếu đồng hạng thì quy tắc xử lý ra sao?
4. **Sau lựa chọn, nghiệm còn hợp lệ không?** Có điều kiện nào có thể bị vi phạm?
5. **Có thể chứng minh lựa chọn an toàn bằng hoán đổi không?** Nghiệm tối ưu thay đổi thế nào, và giá trị mục tiêu có bị xấu đi không?
6. **Có một đại lượng “luôn đi trước” để chứng minh không?** Đại lượng đó so sánh đúng đối tượng, cùng số bước không?
7. **Có bài toán con tối ưu sau bước chọn không?** Việc rút gọn có bảo toàn mục tiêu và ràng buộc?
8. **Bất biến nào mô tả phần đã chốt?** Nó có đúng ban đầu, được duy trì và đủ mạnh để suy ra tối ưu không?
9. **Vì sao thuật toán kết thúc?** Số ứng viên có giảm hoặc bước tiến triển có giới hạn hữu hạn không?
10. **Đã tìm phản ví dụ nhỏ cho các tiêu chí khác chưa?** Bắt đầu sớm nhất, ngắn nhất, lớn nhất hay tỉ lệ cao nhất không tương đương.
11. **Đã kiểm tra dữ liệu biên chưa?** Rỗng, một phần tử, giá trị bằng nhau, âm, không liên thông, không đến được, mục tiêu 0?
12. **Bảo đảm là tối ưu, xấp xỉ hay heuristic?** Có điều kiện nào bị bỏ qua khi dùng giải thuật trên dữ liệu thật không?
13. **Độ phức tạp thực tế đến từ đâu?** Thường là sắp xếp, heap, DSU hoặc kiểm tra điều kiện — không chỉ từ số dòng của vòng lặp.
14. **Đầu vào có biết hết từ trước không?** Bài toán online có thể đòi một lập luận hoàn toàn khác.
15. **Đã đối chiếu bằng bộ giải chính xác trên trường hợp nhỏ chưa?** Dùng để phát hiện lỗi, không thay cho chứng minh tổng quát.

## 20. Kết nối với tư duy tính toán và thiết kế hệ thống

Các thuật toán tham lam minh họa trực tiếp những tư tưởng rộng hơn của khoa học máy tính:

- **Tư duy phân rã:** tách bài toán thành quyết định hiện tại và phần còn lại.
- **Logic và chứng minh:** dùng lượng từ “với mọi đầu vào hợp lệ” thay cho việc thử vài ví dụ; dùng hoán đổi, phản chứng và bất biến.
- **Cấu trúc dữ liệu:** sắp xếp giúp chọn kết thúc sớm nhất; heap giúp lấy phần tử có trọng số nhỏ nhất; DSU giúp phát hiện chu trình trong Kruskal.
- **Độ phức tạp:** nhiều thuật toán tham lam hiệu quả nhờ `O(n log n)` hoặc `O((V+E)\log V)` thay vì liệt kê tất cả phương án.
- **Biểu diễn thông tin:** tần suất ký hiệu trong Huffman quyết định độ dài mã tiền tố và kích thước dữ liệu nén.
- **Hệ điều hành và mạng:** lập lịch và định tuyến có thể cần quyết định nhanh, nhưng phải phân biệt tối ưu offline với ràng buộc thời gian và thông tin online.
- **Cơ sở dữ liệu:** lựa chọn cục bộ để sắp lịch truy vấn, cấp tài nguyên hoặc lựa chỉ mục có thể có ích nhưng cần đo đạc và kiểm tra ràng buộc, không tự động tối ưu toàn cục.

**Kết luận quan trọng nhất:** tham lam không có nghĩa “cứ chọn cái trông tốt nhất rồi hy vọng”. Một thiết kế tham lam đáng tin cậy phải chỉ ra **điều kiện làm lựa chọn cục bộ an toàn**, có **chứng minh về sự tồn tại của nghiệm tối ưu tương thích**, bảo toàn **tính hợp lệ** và xử lý đúng **bài toán còn lại**. Khi không thể chứng minh, hãy tìm phản ví dụ và cân nhắc quy hoạch động, xấp xỉ hoặc cách tiếp cận khác phù hợp với mục tiêu của hệ thống.
