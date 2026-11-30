# Chọn chiến lược dựa trên cấu trúc bài toán và ràng buộc đầu vào

Một vấn đề có thể được giải bằng nhiều thuật toán, nhưng **không phải cách giải nào cũng đúng hoặc phù hợp với dữ liệu và môi trường thực thi**. Ví dụ, muốn tìm hai số có tổng bằng một giá trị cho trước, ta có thể thử mọi cặp, dùng bảng băm hoặc sắp xếp rồi dùng hai con trỏ. Muốn chọn nhiều cuộc họp không trùng thời gian nhất, thuật toán tham lam theo thời điểm kết thúc có thể tối ưu; nhưng nếu đổi mục tiêu thành tối đa **tổng giá trị** của cuộc họp, phương pháp đó không còn được bảo đảm đúng.

Thiết kế thuật toán không chỉ là ghi nhớ tên những kỹ thuật. Đó là quá trình **đọc đặc tả → nhận diện cấu trúc bài toán → kiểm tra giả định → chọn chiến lược → chứng minh tính đúng → đánh giá tài nguyên → kiểm thử**.

Bài thuộc chương **Thiết kế thuật toán** của **COMPUTER_SCIENCE_FUNDAMENTALS**, kết nối tư duy tính toán, logic, biểu diễn dữ liệu, cấu trúc dữ liệu và độ phức tạp với chương trình thực tế, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Tách yêu cầu bài toán thành **đầu vào, đầu ra, điều kiện hợp lệ, mục tiêu tối ưu và giới hạn tài nguyên**.
2. Nhận diện các đặc điểm gợi ý **vét cạn, tham lam, quy hoạch động, chia để trị, tìm kiếm nhị phân, hai con trỏ, cửa sổ trượt, bảng băm** hoặc thuật toán đồ thị.
3. Giải thích vì sao một lựa chọn tham lam đúng trong bài toán này nhưng sai ở bài toán khác.
4. Xác định trạng thái và chuyển tiếp của quy hoạch động, cũng như chi phí thời gian/bộ nhớ của thuật toán.
5. Kiểm tra những giả định bắt buộc như dãy đã sắp, phần tử không âm, trọng số cạnh không âm hoặc đồ thị không có chu trình.
6. Chọn thuật toán theo kích thước và loại thao tác thực tế, kể cả số lần truy vấn và cập nhật.
7. Viết lập luận tính đúng bằng bất biến, quy nạp, trao đổi lựa chọn hoặc phản ví dụ.
8. Thiết kế kiểm thử và đo hiệu năng để đánh giá một lựa chọn trong hệ thống thật.

## 2. Viết đúng bài toán trước khi chọn kỹ thuật

Một yêu cầu như “tìm cặp số có tổng bằng S” vẫn còn nhiều thông tin chưa xác định:

- **Chọn hai phần tử ở hai chỉ số khác nhau**, hay có thể dùng một phần tử hai lần?
- Trả **một cặp**, **tất cả các cặp**, hay **số lượng cặp**?
- Các giá trị có thể âm và trùng lặp không?
- Mảng đã sắp xếp chưa? Có được thay đổi thứ tự gốc không?
- Cần trả về giá trị hay chỉ số của phần tử?
- Đầu vào có bao nhiêu phần tử và có bao nhiêu truy vấn S?
- RAM, thời gian xử lý và chi phí đọc dữ liệu có giới hạn gì?

Một thuật toán đúng để tìm **một cặp chỉ số khác nhau** không nhất thiết giải đúng yêu cầu **đếm mọi cặp có thể trùng giá trị**.

### 2.1. Đặc tả mẫu

> **Đầu vào:** Mảng A gồm n số nguyên, có thể âm hoặc trùng; số nguyên mục tiêu S.  
> **Đầu ra:** Một cặp chỉ số \((i,j)\) với \(0\le i<j<n\) và \(A[i]+A[j]=S\), hoặc kết quả không tồn tại.  
> **Ràng buộc:** Không sửa A; chỉ cần một cặp; không dùng một chỉ số hai lần.  
> **Giới hạn:** n có thể lớn, phải cân nhắc bộ nhớ phụ.  
> **Tiêu chí đúng:** Cặp trả về phải hợp lệ; nếu báo không tồn tại thì không có cặp thỏa yêu cầu.

Đặc tả này đã đủ để so sánh một số chiến lược phổ biến. Nếu yêu cầu thay đổi thành “trả mọi cặp”, chi phí tạo **đầu ra** có thể đạt \(\Theta(n^2)\) trong trường hợp có rất nhiều cặp hợp lệ, bất kể thời gian phát hiện một cặp nhanh đến đâu.

### 2.2. Cấu trúc và ràng buộc là hai nhóm thông tin khác nhau

**Cấu trúc bài toán** cho biết một phép biến đổi có an toàn không: thứ tự đơn điệu, bài toán con chồng lặp, lựa chọn cục bộ có thể trao đổi, đồ thị không trọng số, hoặc dữ liệu nằm trong miền hữu hạn.

**Ràng buộc thực thi** cho biết giải pháp có chạy được không: n, số cạnh E, sức chứa W, số truy vấn q, dung lượng RAM, thời gian đáp ứng, chi phí I/O và cách dữ liệu được cập nhật.

Ví dụ, binary search đúng trên dãy đã sắp, nhưng sắp O(n log n) chỉ để tìm một lần thường không đáng nếu quét tuyến tính O(n) đủ tốt. Nếu phải tìm hàng triệu lần trên cùng dãy, khoản tiền xử lý sắp xếp lại có thể đáng giá.

## 3. Đánh giá kích thước và độ phức tạp

Không nên mặc định một chữ n mô tả mọi chi phí. Ta có thể cần:

| Biến | Nghĩa điển hình |
| --- | --- |
| **n** | Số phần tử mảng hoặc số công việc |
| **V, E** | Số đỉnh và cạnh của đồ thị |
| **W** | Sức chứa nguyên của bài toán balo |
| **K** | Số giá trị khóa khác nhau hoặc kích thước miền khóa |
| **q** | Số truy vấn |
| **d** | Độ sâu cấu trúc lồng nhau |
| **m** | Kích thước kết quả trung gian hoặc tập đích |

### 3.1. Bậc tăng trưởng

| Độ phức tạp | Ý nghĩa trực giác | Ví dụ |
| --- | --- | --- |
| O(1) | Chi phí bị chặn khi kích thước đầu vào tăng | Truy cập một vị trí mảng hợp lệ |
| O(log n) | Mỗi bước giảm miền tìm kiếm theo một tỷ lệ | Binary search |
| O(n) | Duyệt tất cả phần tử một lần | Tìm phần tử lớn nhất |
| O(n log n) | Chia/gộp hoặc sắp bằng so sánh hiệu quả | Merge sort |
| O(n²) | Xét nhiều cặp phần tử | Two-sum vét cạn |
| O(n³) | Xét nhiều bộ ba hoặc cập nhật ba chiều | Một số thuật toán ma trận/đồ thị |
| O(2ⁿ) | Xem xét mọi tập con | Vét cạn chọn/bỏ n mục |
| O(n!) | Xem xét mọi hoán vị | Thử mọi thứ tự các công việc |

Khi n tăng từ 1.000 lên 100.000, số thao tác có bậc n² tăng xấp xỉ **10.000 lần**, trong khi O(n log n) tăng chậm hơn nhiều. Tuy nhiên, Big-O chỉ mô tả xu hướng tăng trưởng: nó **không trực tiếp cho số mili giây**, không phản ánh hết truy cập bộ nhớ, cấp phát, đĩa hay mạng.

### 3.2. Thời gian chưa đủ: phải xét bộ nhớ

Một bảng băm lưu n khóa thường dùng O(n) bộ nhớ. Một bảng DP hai chiều n × W có thể dùng O(nW) bộ nhớ. Một thuật toán đệ quy sâu có thể tiêu thụ nhiều khung lời gọi. Một bộ xử lý stream không thể giữ toàn bộ dữ liệu vô hạn trong RAM.

Nếu một kỹ thuật đúng nhưng vượt bộ nhớ, cần tìm cách nén trạng thái, xử lý theo luồng, chia dữ liệu ra đĩa hoặc chọn chiến lược khác. **Tính khả thi là một phần của thiết kế**, không phải bước xử lý sau cùng.

## 4. Bản đồ lựa chọn chiến lược

| Chiến lược | Dấu hiệu gợi ý | Lợi ích chính | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Vét cạn** | Miền đáp án nhỏ; cần lời giải tham chiếu | Đơn giản, dễ kiểm tra | Có liệt kê đủ các phương án và kịp thời gian không? |
| **Tham lam** | Có lựa chọn cục bộ an toàn và cấu trúc tối ưu phù hợp | Thường nhanh, ít trạng thái | Có chứng minh lựa chọn cục bộ dẫn tới tối ưu toàn cục? |
| **Chia để trị** | Chia thành phần nhỏ rồi kết hợp được | Khai thác cấu trúc đệ quy | Các phần có cân bằng, chi phí kết hợp bao nhiêu? |
| **Quy hoạch động** | Bài toán con chồng lặp; trạng thái đủ nhỏ | Tránh tính lại, tìm kết quả tối ưu | Trạng thái và chuyển tiếp có đầy đủ không? |
| **Tìm kiếm nhị phân** | Dữ liệu đã sắp hoặc tính khả thi đơn điệu | Thu hẹp miền tìm kiếm nhanh | Điều kiện đơn điệu có thực sự đúng? |
| **Hai con trỏ** | Dãy có thứ tự cho phép loại ứng viên | Một lượt sau tiền xử lý | Vì sao dịch con trỏ không bỏ sót đáp án? |
| **Cửa sổ trượt** | Đoạn liên tiếp và có cách cập nhật trạng thái | Tránh tính tổng đoạn lặp lại | Điều kiện thu/mở cửa sổ có giữ đúng không? |
| **Tổng tiền tố** | Nhiều truy vấn tổng đoạn trên dữ liệu ít đổi | O(1) mỗi truy vấn sau tiền xử lý | Có cập nhật xen kẽ hay vấn đề chỉ số không? |
| **Bảng băm** | Tra cứu tồn tại, tần suất, ánh xạ khóa | O(1) trung bình mỗi thao tác | RAM, trùng khóa, chi phí hàm băm? |
| **Đồ thị** | Đỉnh–cạnh, đường đi, quan hệ phụ thuộc | Khai thác kết nối và cấu trúc | Có hướng, trọng số, chu trình, âm/dương? |

**Không có chiến lược “tốt nhất mọi lúc”.** Một bài toán cũng có thể kết hợp nhiều kỹ thuật, như sắp xếp + binary search + DP, hoặc hash map + heap + cửa sổ thời gian.

## 5. Vét cạn: điểm xuất phát và công cụ kiểm chứng

Với two-sum, một lời giải đơn giản là xét từng cặp chỉ số:

~~~python
def two_sum_brute_force(a, target):
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            if a[i] + a[j] == target:
                return (i, j)
    return None

print(two_sum_brute_force([4, 1, 7, 2], 9))  # (2, 3)
~~~

Số cặp cần xem trong trường hợp xấu:

\[
\binom{n}{2}=\frac{n(n-1)}{2}.
\]

Thời gian là O(n²), bộ nhớ phụ O(1). Phương pháp này có thể hoàn toàn phù hợp khi n nhỏ, khi cần mã dễ chứng minh hoặc để **làm đáp án tham chiếu** kiểm tra thuật toán nhanh hơn bằng dữ liệu ngẫu nhiên nhỏ.

Một phương pháp có Big-O xấu hơn vẫn có thể nhanh hơn trong một khoảng dữ liệu nhỏ nhờ chi phí hằng số thấp. Đừng bỏ qua thông tin về **quy mô thực tế**.

## 6. Tham lam: chọn tốt nhất hiện tại cần có chứng minh

**Greedy** xây dựng lời giải theo nhiều bước bằng cách chọn phương án tốt nhất cục bộ theo một tiêu chí, thường không quay lại sửa các bước trước.

Greedy đúng nếu tồn tại một lời giải tối ưu chứa lựa chọn mà greedy thực hiện đầu tiên và sau lựa chọn đó phần còn lại tiếp tục có cấu trúc phù hợp. Tính chất ấy phải được **chứng minh**, không được suy ra từ cảm giác rằng lựa chọn cục bộ “hợp lý”.

### 6.1. Ví dụ: chọn nhiều khoảng thời gian không chồng nhau nhất

Cho các công việc \([start,end)\): bao gồm thời điểm bắt đầu nhưng không bao gồm thời điểm kết thúc. Hai công việc tương thích khi công việc sau bắt đầu không trước lúc công việc trước kết thúc.

| Mã | Bắt đầu | Kết thúc |
| --- | ---: | ---: |
| A | 1 | 3 |
| B | 2 | 5 |
| C | 3 | 4 |
| D | 4 | 7 |
| E | 5 | 6 |
| F | 6 | 8 |

Mục tiêu: chọn **nhiều công việc nhất**, mọi công việc đều có giá trị ngang nhau.

Chiến lược đúng là **chọn công việc kết thúc sớm nhất**, rồi tiếp tục chọn công việc kết thúc sớm nhất trong số những công việc có thể bắt đầu sau khi công việc trước kết thúc.

~~~python
def chon_lich_khong_trung(cong_viec):
    # Mỗi phần tử là (mã, bắt đầu, kết thúc).
    for ma, bat_dau, ket_thuc in cong_viec:
        if bat_dau >= ket_thuc:
            raise ValueError(f"Khoang khong hop le: {ma}")

    da_sap = sorted(cong_viec, key=lambda x: (x[2], x[1], x[0]))
    ket_qua = []
    ket_thuc_gan_nhat = None

    for ma, bat_dau, ket_thuc in da_sap:
        if ket_thuc_gan_nhat is None or bat_dau >= ket_thuc_gan_nhat:
            ket_qua.append((ma, bat_dau, ket_thuc))
            ket_thuc_gan_nhat = ket_thuc

    return ket_qua


lich = [
    ("A", 1, 3), ("B", 2, 5), ("C", 3, 4),
    ("D", 4, 7), ("E", 5, 6), ("F", 6, 8),
]
print([x[0] for x in chon_lich_khong_trung(lich)])
# ['A', 'C', 'E', 'F']
~~~

### 6.2. Chứng minh bằng lập luận trao đổi

Gọi a là công việc kết thúc sớm nhất. Trong một lời giải tối ưu bất kỳ có ít nhất một công việc, gọi b là công việc đầu tiên.

1. Vì a kết thúc không muộn hơn b, thay b bằng a không tạo xung đột với những công việc phía sau b.
2. Vậy luôn tồn tại một lời giải tối ưu **chứa a làm công việc đầu**.
3. Sau khi chọn a, phần còn lại là một bài toán cùng dạng trên các công việc bắt đầu từ lúc a kết thúc.
4. Lặp lại lập luận cho phần còn lại.

Đây là lý do greedy tối ưu cho **số lượng công việc**, không phải một mẹo chọn lựa ngẫu nhiên.

Sắp xếp mất O(n log n), duyệt mất O(n). Bộ nhớ bổ sung của mã gồm danh sách được sắp và kết quả, có thể O(n).

### 6.3. Đổi mục tiêu có thể làm greedy sai

Nếu các cuộc họp có **giá trị khác nhau**, mục tiêu trở thành tối đa tổng giá trị của những cuộc họp tương thích. Một công việc dài có giá trị 100 có thể tốt hơn hai công việc ngắn mỗi công việc giá trị 1.

Greedy theo thời gian kết thúc sớm nhất **không có bảo đảm tối ưu** cho biến thể có trọng số. Khi đó có thể dùng **weighted interval scheduling** bằng DP kết hợp sắp xếp và tìm công việc tương thích.

## 7. Phản ví dụ: greedy đổi tiền

Bài toán: có các mệnh giá \(\{1,3,4\}\), được dùng mỗi mệnh giá không giới hạn; cần đổi tổng **6** bằng **ít đồng nhất**.

Greedy “luôn lấy đồng lớn nhất không vượt tổng còn lại” cho:

~~~text
Còn 6 -> lấy 4 -> còn 2
Còn 2 -> lấy 1 -> còn 1
Còn 1 -> lấy 1 -> còn 0
Kết quả: 4 + 1 + 1 = 6, dùng 3 đồng.
~~~

Nhưng phương án \(3+3=6\) chỉ dùng **2 đồng**. Vì vậy greedy vừa nêu **không đúng cho mọi hệ tiền**.

Điều này không có nghĩa greedy luôn sai. Nó cho thấy cần xem **hệ mệnh giá và giả định** trước khi áp dụng, và cần chứng minh đúng nếu mục tiêu là tối ưu chắc chắn.

### 7.1. Quy hoạch động cho bài toán đổi tiền

Đặt \(dp[x]\) là số đồng ít nhất để tạo tổng x, hoặc vô cực nếu không thể tạo.

\[
dp[0]=0,
\]

\[
dp[x]=1+\min_{\substack{c\in D\\c\le x}}dp[x-c].
\]

Với mọi lời giải tạo tổng x, tồn tại một đồng cuối cùng có mệnh giá c. Nếu phần trước đồng cuối không tối ưu cho x−c, ta có thể thay nó bằng lời giải tốt hơn, mâu thuẫn với tối ưu toàn cục.

~~~python
def min_coins(coins, amount):
    if type(amount) is not int or amount < 0:
        raise ValueError("amount phai la so nguyen khong am")
    if not coins or any(type(c) is not int or c <= 0 for c in coins):
        raise ValueError("coins phai gom cac so nguyen duong")

    inf = amount + 1
    dp = [inf] * (amount + 1)
    dp[0] = 0

    for x in range(1, amount + 1):
        for c in coins:
            if c <= x and dp[x - c] != inf:
                dp[x] = min(dp[x], dp[x - c] + 1)

    return None if dp[amount] == inf else dp[amount]


print(min_coins([1, 3, 4], 6))  # 2
print(min_coins([4, 6], 7))     # None
~~~

Giá trị **amount + 1** là lính canh đủ lớn: với các mệnh giá nguyên dương, mọi cách tạo tổng amount đều dùng không quá amount đồng, vì mỗi đồng góp ít nhất một đơn vị.

Độ phức tạp: **O(amount × số mệnh giá)** thời gian, **O(amount)** bộ nhớ.

**Cảnh báo:** Đây là độ phức tạp **giả đa thức (pseudo-polynomial)**. Nếu amount là \(10^{12}\), việc xây hơn một nghìn tỷ trạng thái không khả thi trên RAM thông thường dù số bit biểu diễn amount nhỏ.

## 8. Quy hoạch động: chọn khi bài toán con chồng lặp

**Dynamic programming (DP)** hữu ích khi có:

1. **Cấu trúc tối ưu con:** lời giải tối ưu có thể xây từ lời giải tối ưu của các trạng thái nhỏ hơn thích hợp.
2. **Bài toán con chồng lặp:** nhiều nhánh tính đến cùng một trạng thái.
3. **Trạng thái đủ thông tin:** có thể diễn tả mọi yếu tố ảnh hưởng các quyết định tiếp theo.
4. **Thứ tự tính hợp lệ:** các trạng thái cần thiết đã sẵn sàng trước khi tính trạng thái phụ thuộc.

DP có thể triển khai bằng **memoization** (đệ quy lưu kết quả) hoặc **tabulation** (tính bảng theo thứ tự).

### 8.1. Ví dụ: balo 0/1

Có n món; món i có trọng lượng \(w_i>0\), giá trị \(v_i\); sức chứa nguyên W; **mỗi món tối đa một lần**. Mục tiêu tối đa tổng giá trị, không vượt trọng lượng W.

Đặt \(dp[i][c]\) là giá trị lớn nhất khi xét i món đầu với sức chứa c:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c],&w_i>c,\\
\max(dp[i-1][c],\,dp[i-1][c-w_i]+v_i),&w_i\le c.
\end{cases}
\]

Mỗi món có hai lựa chọn: **không lấy** hoặc **lấy**. Quan trọng: cả hai nhánh đều dựa trên i−1 món trước, không dùng món hiện tại nhiều lần.

### 8.2. Nén bảng xuống một chiều

~~~python
def knapsack_01(items, capacity):
    if type(capacity) is not int or capacity < 0:
        raise ValueError("capacity phai la so nguyen khong am")

    dp = [0] * (capacity + 1)

    for weight, value in items:
        if type(weight) is not int or weight <= 0:
            raise ValueError("weight phai la so nguyen duong")

        # Duyệt giảm dần để mỗi món chỉ được dùng một lần.
        for cap in range(capacity, weight - 1, -1):
            dp[cap] = max(dp[cap], dp[cap - weight] + value)

    return dp[capacity]


print(knapsack_01([(2, 3), (3, 4), (4, 5)], 5))
# 7: chọn món có trọng lượng 2 và 3.
~~~

Nếu duyệt sức chứa **tăng dần**, một trạng thái vừa được cập nhật bằng món hiện tại có thể lại được dùng để tính trạng thái lớn hơn, dẫn tới **dùng lặp món**. Đó không phải điều bài toán 0/1 cho phép.

Chi phí của phiên bản trên là **O(nW)** thời gian, **O(W)** bộ nhớ. Việc nén bộ nhớ không làm mất tính đúng vì ta đã chọn thứ tự cập nhật thích hợp.

### 8.3. Trạng thái thiếu thông tin là lỗi thuật toán

Nếu chỉ lưu “đã xét tới món nào” mà bỏ “sức chứa còn lại”, ta không phân biệt được hai tình huống có cùng i nhưng không gian lựa chọn khác nhau. Trạng thái phải **đủ thông tin để quyết định tương lai**, không phải chỉ là một chỉ số tiện cho việc cài đặt.

Nếu W rất lớn, một DP O(nW) có thể không phù hợp. Khi đó có thể cân nhắc cấu trúc giá trị nhỏ, meet-in-the-middle nếu n vừa phải, hoặc một giải pháp gần đúng có bảo đảm khi yêu cầu cho phép. Việc chọn phụ thuộc **các giới hạn cụ thể**, không có công thức chung cho mọi biến thể balo.

## 9. Chia để trị: tách thành phần nhỏ rồi kết hợp

**Divide and conquer** thường có ba bước:

1. Chia bài toán thành các bài toán con.
2. Giải các bài toán con.
3. Kết hợp kết quả thành lời giải toàn phần.

Ví dụ **merge sort** chia dãy thành hai nửa, sắp mỗi nửa rồi gộp trong O(n). Phương trình truy hồi:

\[
T(n)=2T(n/2)+O(n)=O(n\log n).
\]

### 9.1. Khác với DP ở đâu?

Chia để trị thường hiệu quả khi các bài toán con **không trùng nhiều**. DP đặc biệt hữu ích khi cùng một bài toán con bị tính lại ở nhiều nhánh.

Ví dụ tính Fibonacci bằng đệ quy thuần tính lặp nhiều giá trị \(F(k)\); memoization có thể giảm số trạng thái được tính xuống O(n).

Tuy nhiên, không được mặc định “có đệ quy nghĩa là O(n log n)”. Nếu phân chia mất cân bằng hoặc bước kết hợp tốn kém, độ phức tạp có thể khác. Quicksort với cách chọn pivot không phù hợp có thể có trường hợp xấu O(n²).

## 10. Binary search: cần thứ tự hoặc tính đơn điệu

**Tìm kiếm nhị phân** loại một phần không gian tìm kiếm sau mỗi bước dựa trên thông tin thứ tự.

Với A = [1, 2, 2, 2, 5, 7] đã sắp không giảm, tìm vị trí đầu tiên có giá trị **≥ target**:

~~~python
def lower_bound(a, target):
    left, right = 0, len(a)  # Khoảng nửa mở [left, right).

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


a = [1, 2, 2, 2, 5, 7]
print(lower_bound(a, 2))  # 1
print(lower_bound(a, 6))  # 5
print(lower_bound(a, 9))  # 6 (vị trí chèn cuối)
~~~

### 10.1. Bất biến

- Mọi vị trí trước left có giá trị nhỏ hơn target.
- Mọi vị trí từ right trở đi có giá trị lớn hơn hoặc bằng target.
- Miền có thể chứa **vị trí chuyển đổi** tiếp tục được thu hẹp.

Khi left = right, ta tìm được vị trí đầu tiên không nhỏ hơn target. Nếu vị trí bằng n, **không có phần tử hợp lệ** tại đó; phải kiểm tra trước khi truy cập A[n].

Với mảng hỗ trợ truy cập ngẫu nhiên O(1), thời gian O(log n), bộ nhớ O(1).

### 10.2. Tìm kiếm nhị phân trên đáp án

Một dạng mở rộng là có phép kiểm tra \(P(x)\): “có phương án đáp ứng ngưỡng x hay không?”. Nếu trên miền ứng viên đã có thứ tự, P chuyển một chiều:

~~~text
False False False True True True
~~~

ta có thể tìm ngưỡng True đầu tiên bằng binary search.

Nếu P dao động False–True–False, chiến lược này không được bảo đảm đúng. Do đó phải **chứng minh tính đơn điệu** trước.

Tổng chi phí thường là:

\[
O(C(n)\log R),
\]

với C(n) là chi phí kiểm tra một ngưỡng, R là số ứng viên trong miền tìm kiếm rời rạc. Không được bỏ qua C(n) khi đánh giá tốc độ.

## 11. Hai con trỏ: khai thác dữ liệu đã sắp

Với dãy số tăng dần, ta có thể tìm một cặp tổng S bằng con trỏ trái ở đầu và con trỏ phải ở cuối.

~~~python
def two_sum_sorted(a, target):
    left, right = 0, len(a) - 1

    while left < right:
        total = a[left] + a[right]

        if total == target:
            return (left, right)
        if total < target:
            left += 1
        else:
            right -= 1

    return None


print(two_sum_sorted([-4, 1, 2, 7, 10], 9))
# (2, 3), vì 2 + 7 = 9.
~~~

### 11.1. Tại sao không bỏ sót đáp án?

Nếu \(a[left]+a[right]<S\), vì dãy tăng dần nên mọi phần tử nằm trước right đều không lớn hơn a[right]. Không phần tử nào còn lại có thể ghép với a[left] để tạo S. Do đó **loại left là an toàn**.

Nếu tổng > S, lập luận đối xứng cho phép giảm right.

Hai con trỏ tiến vào trong, mỗi con tối đa n bước; thời gian O(n), bộ nhớ O(1) **khi dãy đã sắp**.

Nếu cần sắp dữ liệu đầu tiên, chi phí tổng thường O(n log n). Nếu phải trả chỉ số **ban đầu**, cần giữ thêm ánh xạ giữa giá trị và vị trí gốc.

## 12. Cửa sổ trượt: cần tính chất để dịch biên an toàn

Giả sử một mảng chỉ chứa **số nguyên không âm** và cần tìm đoạn liên tiếp ngắn nhất có tổng **ít nhất S**, với \(S>0\).

~~~python
def min_len_subarray_nonnegative(a, target):
    if target <= 0 or any(x < 0 for x in a):
        raise ValueError("Can target > 0 va moi phan tu >= 0")

    left = 0
    current = 0
    best = len(a) + 1

    for right, x in enumerate(a):
        current += x

        while current >= target:
            best = min(best, right - left + 1)
            current -= a[left]
            left += 1

    return None if best == len(a) + 1 else best


print(min_len_subarray_nonnegative([2, 3, 1, 2, 4, 3], 7))
# 2, ứng với [4, 3].
~~~

Đầu vào **không âm** là giả định chủ chốt:

- Mở rộng cửa sổ không làm tổng giảm.
- Thu hẹp cửa sổ không làm tổng tăng.

Mỗi vị trí được con trỏ phải và trái đi qua không quá một lần, nên thời gian O(n), bộ nhớ phụ O(1).

**Nếu có số âm**, tổng có thể tăng khi bỏ phần tử bên trái; bất biến vừa dùng không còn đúng. Bài toán tương tự với số âm có thể cần **prefix sum và deque đơn điệu**, tức một chiến lược khác. Không được áp dụng mẫu cửa sổ trượt một cách máy móc chỉ vì yêu cầu nhắc tới “đoạn con”.

## 13. Prefix sum: trả lời nhiều truy vấn đoạn

Với dãy \(A=[a_0,\dots,a_{n-1}]\), định nghĩa:

\[
P[0]=0,\qquad P[i+1]=P[i]+a_i.
\]

Tổng đoạn nửa mở \([l,r)\):

\[
\operatorname{sum}(l,r)=P[r]-P[l].
\]

~~~python
def prefix_sums(a):
    p = [0]
    for x in a:
        p.append(p[-1] + x)
    return p

a = [3, -1, 5, 2]
p = prefix_sums(a)
print(p)            # [0, 3, 2, 7, 9]
print(p[4] - p[1])  # 6
~~~

Tiền xử lý O(n) thời gian và bộ nhớ; một truy vấn có thể xử lý O(1). Với q truy vấn, tổng là **O(n + q)**, so với tối đa O(nq) khi quét từng đoạn.

### 13.1. Khi có cập nhật thì sao?

Nếu một phần tử thay đổi, nhiều giá trị tổng tiền tố phía sau có thể phải cập nhật. Khi có **nhiều cập nhật xen kẽ truy vấn**, cân nhắc:

- **Fenwick tree (Binary Indexed Tree)**.
- **Segment tree**.

Đây là các cấu trúc dữ liệu hỗ trợ những tổ hợp cập nhật/truy vấn thường gặp trong O(log n), với bộ nhớ phụ và độ phức tạp triển khai cao hơn prefix sum.

Bài toán chỉ đọc và bài toán thường xuyên cập nhật **nên được nhìn nhận khác nhau**, dù cùng hỏi tổng một đoạn.

## 14. Hash map: thêm bộ nhớ để giảm chi phí tra cứu

Với mảng chưa sắp, bài toán two-sum có thể dùng bảng băm lưu giá trị đã gặp và chỉ số của nó.

~~~python
def two_sum_hash(a, target):
    seen = {}  # value -> index

    for i, value in enumerate(a):
        need = target - value
        if need in seen:
            return (seen[need], i)

        # Kiểm tra trước khi lưu để không dùng cùng chỉ số hai lần.
        if value not in seen:
            seen[value] = i

    return None


print(two_sum_hash([4, 1, 7, 2], 9))  # (2, 3)
print(two_sum_hash([3, 3], 6))        # (0, 1)
print(two_sum_hash([3], 6))           # None
~~~

Với giả định tra cứu/chèn bảng băm có chi phí trung bình O(1), thời gian O(n) trung bình, bộ nhớ phụ O(n).

**Ưu điểm:** Không cần sắp, giữ được chỉ số gốc, xử lý được giá trị âm và trùng.

**Giới hạn:** Tốn bộ nhớ. Trường hợp va chạm băm hoặc tính hash đắt có thể khiến thời gian khác với kỳ vọng trung bình. Hành vi thực tế phụ thuộc ngôn ngữ, kiểu khóa và cách hiện thực bảng băm.

### 14.1. Chọn giữa three two-sum strategies

| Chiến lược | Thời gian | Bộ nhớ phụ | Điều kiện phù hợp |
| --- | --- | --- | --- |
| Vét cạn | O(n²) | O(1) | n nhỏ, cần lời giải tham chiếu |
| Hash map | O(n) trung bình | O(n) | n lớn, chưa sắp, cần chỉ số gốc |
| Hai con trỏ | O(n) khi đã sắp | O(1) khi đã sắp | Dữ liệu đã có thứ tự, hạn chế RAM |
| Sắp rồi hai con trỏ | Thường O(n log n) | Tùy cách sắp và giữ chỉ số | Cho phép tiền xử lý hoặc cần trả nhiều truy vấn |

Không có lựa chọn đúng tuyệt đối. Ví dụ, nếu phải xử lý nhiều S khác nhau trên cùng dữ liệu, tiền xử lý có thể giúp, nhưng không được cộng/trừ chi phí sai khi so sánh.

## 15. Đồ thị: cấu trúc cạnh quyết định thuật toán

Trong đồ thị, các **đỉnh** biểu diễn đối tượng, còn **cạnh** biểu diễn quan hệ. Những bài toán điển hình:

- Tìm đường từ máy chủ A đến B qua mạng.
- Kiểm tra hai người có kết nối không.
- Xếp thứ tự xây dựng mô-đun phụ thuộc.
- Tìm chi phí đường đi thấp nhất.
- Tìm thành phần liên thông sau nhiều thao tác thêm cạnh.

### 15.1. Bảng chọn cho đường đi ngắn nhất

| Trọng số hoặc cấu trúc đồ thị | Cách thường phù hợp | Điều kiện |
| --- | --- | --- |
| Không trọng số hoặc mọi cạnh cùng trọng số dương | **BFS** | Tối thiểu số cạnh tương ứng tối thiểu chi phí |
| Trọng số không âm | **Dijkstra** | Không có cạnh âm |
| Có cạnh trọng số âm | **Bellman–Ford** | Xử lý và phát hiện chu trình âm tới được |
| Đồ thị có hướng không chu trình (DAG) | **DP theo thứ tự topo** | Không có chu trình, cho phép cả cạnh âm |
| Cần đường đi giữa mọi cặp, V không quá lớn | **Floyd–Warshall** | Thời gian O(V³), bộ nhớ O(V²) |

**Không dùng Dijkstra một cách máy móc khi có trọng số âm.** Giả định trọng số không âm là cơ sở để kết luận một khoảng cách tạm thời nhỏ nhất đã được chốt không cần cải thiện về sau.

Nếu có **chu trình âm** tới được từ nguồn và có thể đi từ chu trình đó đến đích, chi phí đường đi tới đích có thể bị giảm không giới hạn bằng cách lặp chu trình; không tồn tại đường đi ngắn nhất hữu hạn theo cách hiểu cho phép đi qua các đỉnh nhiều lần.

### 15.2. BFS trên đồ thị không trọng số

~~~python
from collections import deque

def bfs_distances(graph, start):
    distance = {start: 0}
    queue = deque([start])

    while queue:
        u = queue.popleft()
        for v in graph.get(u, []):
            if v not in distance:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": [],
    "E": [],
}
print(bfs_distances(graph, "A"))
# {'A': 0, 'B': 1, 'C': 1, 'D': 2, 'E': 2}
~~~

BFS duyệt theo **tầng khoảng cách số cạnh**. Mỗi đỉnh được gán khoảng cách khi lần đầu được phát hiện, do mọi đỉnh ở tầng k được xử lý trước khi khám phá tầng k+1.

Với danh sách kề: **O(V + E)** thời gian, **O(V)** bộ nhớ bổ sung trong phạm vi đồ thị được duyệt. Với ma trận kề, chi phí quét hàng xóm có thể khác.

### 15.3. Bài toán phụ thuộc: sắp xếp topo

Nếu mô-đun A phải hoàn tất trước B, và B trước C, ta có cạnh A → B → C. Với **DAG**, sắp xếp topo cho thứ tự mà mọi điều kiện tiên quyết đứng trước phần phụ thuộc.

Nếu đồ thị có chu trình, không tồn tại một thứ tự topo đáp ứng mọi cạnh. Khi đó cần xử lý vòng phụ thuộc hoặc thay đổi đặc tả, chứ không chỉ đổi thuật toán sắp xếp.

### 15.4. Nhiều câu hỏi liên thông

Nếu đồ thị vô hướng được cập nhật **bằng thêm cạnh**, và liên tục hỏi hai đỉnh có ở cùng thành phần liên thông không, **Disjoint Set Union (Union-Find)** thường thích hợp. Cấu trúc này khác BFS/Dijkstra vì bài toán hỏi **quan hệ kết nối** chứ không hỏi đường đi ngắn nhất.

## 16. Khi chiến lược chính xác không khả thi

Một số bài toán tối ưu tổ hợp có không gian nghiệm tăng rất nhanh. Tùy bài toán và ràng buộc, cách giải chính xác tổng quát có thể đòi hỏi thời gian vượt giới hạn.

Có thể cân nhắc:

- **Khai thác cấu trúc đặc biệt:** đồ thị dạng cây, miền khóa nhỏ, W nhỏ, số nhóm ít.
- **Cắt nhánh (branch and bound):** loại nhánh không thể cải thiện phương án tốt nhất, nhưng vẫn có thể rất chậm trong trường hợp xấu.
- **Meet-in-the-middle:** chia tập lựa chọn để giảm độ phức tạp trong một số bài toán với n vừa phải.
- **Xấp xỉ có bảo đảm:** chấp nhận sai lệch nhưng có chứng minh giới hạn cho một lớp bài toán.
- **Heuristic:** tìm phương án tốt nhanh, nhưng không được tuyên bố tối ưu nếu chưa có chứng minh.
- **Điều chỉnh yêu cầu:** giới hạn n, chỉ cần top-k, cho phép trả kết quả tốt nhất trong thời gian cố định.

Phải ghi rõ **chính xác hay gần đúng**, **tiêu chí chất lượng**, **thời gian xử lý**, và **phạm vi bảo đảm**. Một heuristic có kết quả đẹp trong vài bộ thử không tự động chứng minh nó luôn tốt.

## 17. Dữ liệu luồng, ngoài RAM và giới hạn hệ thống

### 17.1. Luồng dữ liệu liên tục

Nếu dữ liệu đến không ngừng, “đọc hết rồi sắp” không khả thi. Ta có thể cần:

- **Cửa sổ thời gian** hữu hạn.
- **Thống kê cập nhật** theo dòng.
- **Heap** duy trì top-k.
- **Hash map** đếm hoặc quản lý trạng thái theo khóa.
- **Cấu trúc xấp xỉ** khi RAM không đủ, với sai số được quy định.

**Event time** (lúc sự kiện xảy ra) khác **processing time** (lúc hệ thống nhận/xử lý). Dữ liệu đến muộn có thể thay đổi kết quả một cửa sổ; cần quy định có cập nhật kết quả đã xuất, chờ thêm hay bỏ dữ liệu trễ.

### 17.2. Dữ liệu vượt RAM

Nếu có hàng tỷ bản ghi và RAM không đủ:

- Dùng **external merge sort** để sắp từng khối rồi gộp.
- Xử lý **streaming** nếu mục tiêu cho phép.
- Lưu trạng thái gọn, phân vùng dữ liệu hoặc xử lý theo lô.
- Đánh giá chi phí **đọc/ghi đĩa** và **truyền mạng**, không chỉ số phép so sánh.

Trong hệ thống phân tán, còn có tính nhất quán, lỗi một phần, retry và thứ tự xử lý giữa các máy.

### 17.3. Dữ liệu không tin cậy

Đối với API công khai, cần xét dữ liệu quá lớn, sai kiểu, giá trị cực biên, số âm ngoài dự kiến, chu trình trong cấu trúc, va chạm hash, lặp lại quá nhiều và trường hợp xấu có chủ ý.

Một thuật toán O(n) trung bình vẫn có thể gặp rủi ro vận hành nếu bộ nhớ tỷ lệ n vượt RAM hoặc cách xử lý đầu vào xấu quá tốn thời gian.

## 18. Ví dụ hệ thống: lựa chọn theo dạng tác vụ

### 18.1. Xếp hạng người học

Yêu cầu: hiển thị 100 người có điểm cao nhất trong một danh sách nhiều triệu bản ghi.

Nếu chỉ cần top-100 trong **một lần quét**, có thể dùng **min-heap kích thước k = 100**, giữ các ứng viên tốt nhất và loại ứng viên kém nhất khi có bản ghi tốt hơn. Chi phí có thể khoảng **O(n log k)** và **O(k)** bộ nhớ.

Nhưng cần làm rõ **đồng hạng**: trả đúng 100 theo ID phá hòa hay trả tất cả người bằng điểm ở hạng 100? Nếu bắt buộc trả toàn bộ đồng hạng, kích thước đầu ra có thể lớn hơn k và cần chính sách dữ liệu khác.

### 18.2. Truy vấn sự kiện

Yêu cầu: hàng trăm nghìn lần truy vấn tổng lượt truy cập theo đoạn thời gian trên dữ liệu ít thay đổi.

Có thể dùng **prefix sum** sau khi gộp dữ liệu theo mốc phù hợp; nếu cập nhật liên tục, dùng Fenwick/segment tree hoặc một cơ chế lưu trữ dữ liệu thời gian phù hợp.

Nếu dữ liệu được đọc từ cơ sở dữ liệu, phải cân nhắc **index, nhóm theo thời gian, tính nhất quán của snapshot** và số lần truyền dữ liệu. Không nên tải toàn bộ bảng về ứng dụng chỉ vì biết một thuật toán trong RAM.

### 18.3. Lập lịch triển khai mô-đun

Các mô-đun có quan hệ phụ thuộc tạo thành **đồ thị có hướng**. Nếu không có chu trình, sắp topo giúp tìm thứ tự build hợp lệ. Nếu cần tối thiểu **tổng thời gian triển khai với tài nguyên song song hữu hạn**, chỉ có thứ tự topo chưa giải quyết hết bài toán; cần thêm ràng buộc lịch và tài nguyên.

**Cùng một cấu trúc đồ thị có thể dẫn tới các bài toán khác nhau tùy đầu ra yêu cầu.**

## 19. Chứng minh tính đúng: bốn công cụ quan trọng

### 19.1. Bất biến vòng lặp

Dùng cho binary search, two pointers và nhiều thuật toán duyệt. Một chứng minh có ba phần:

1. Bất biến đúng ban đầu.
2. Mỗi bước giữ bất biến và có tiến triển.
3. Khi dừng, bất biến bảo đảm kết quả đúng.

### 19.2. Lập luận trao đổi

Dùng cho greedy khi có thể chứng minh một lời giải tối ưu luôn có thể được sửa để chứa lựa chọn cục bộ mà không giảm chất lượng. Ví dụ chọn công việc kết thúc sớm nhất.

### 19.3. Quy nạp trên trạng thái

Dùng cho DP: chứng minh các trạng thái cơ sở đúng; giả sử trạng thái nhỏ hơn đúng, chuyển tiếp xem xét đầy đủ các lựa chọn và cho giá trị đúng của trạng thái hiện tại.

### 19.4. Phản ví dụ

Muốn bác bỏ “greedy lớn nhất luôn tốt nhất”, chỉ cần một ví dụ đổi 6 bằng các đồng \(\{1,3,4\}\) cho kết quả kém phương án \(3+3\).

Phản ví dụ cũng giúp thử những giả định về số âm, dữ liệu chưa sắp, trạng thái trùng lặp và hành vi khi thiếu dữ liệu.

## 20. Kiểm thử và đo hiệu năng

Một thuật toán đúng trên vài ví dụ chưa chắc đúng mọi đầu vào.

### 20.1. Danh sách ca kiểm thử

| Loại | Ví dụ |
| --- | --- |
| Rỗng / nhỏ nhất | Mảng rỗng, một phần tử, đồ thị một đỉnh |
| Điểm biên | W = 0, ngưỡng bằng 0, đoạn dài 1 |
| Không có nghiệm | Không có cặp tổng S, không tồn tại đường đi |
| Nhiều nghiệm | Nhiều cặp cùng tổng, nhiều lịch có cùng số cuộc họp |
| Trùng lặp | Các giá trị bằng nhau, ID lặp, cạnh trùng |
| Dấu và miền | Số âm, số 0, cạnh trọng số âm |
| Phá giả định | Mảng chưa sắp cho binary search, số âm cho cửa sổ trượt cơ bản |
| Trường hợp xấu | Số phần tử lớn, cấu trúc sâu, trạng thái DP lớn |
| Hệ thống | Timeout, dữ liệu cập nhật, retry và giới hạn RAM |

### 20.2. Differential testing

Với n nhỏ:

1. Viết lời giải vét cạn dễ xác minh.
2. Sinh nhiều bộ đầu vào hợp lệ.
3. Chạy cả lời giải vét cạn và thuật toán tối ưu.
4. So sánh **giá trị bài toán hoặc tính hợp lệ**, không nhất thiết so cặp kết quả giống hệt nhau nếu có nhiều đáp án đúng.

Ví dụ two-sum chỉ cần cùng kết luận **có/không có cặp hợp lệ**, hoặc bảo đảm cặp thuật toán trả về thỏa điều kiện. Với bài toán tối ưu, so sánh **giá trị tối ưu**.

### 20.3. Benchmark đúng ngữ cảnh

Đo thời gian thực tế cần ghi:

- n và phân bố dữ liệu.
- Chi phí tiền xử lý: sắp xếp, xây chỉ mục, xây bảng.
- Số truy vấn hoặc số lần lặp.
- Bộ nhớ tiêu thụ và chi phí cấp phát.
- Môi trường CPU, bộ nhớ đệm, hệ điều hành, tải nền.
- Đọc/ghi đĩa, truyền mạng và thời gian chờ.
- Phân vị độ trễ, điều kiện warm-up và cách tổng hợp mẫu.

**Big-O trả lời cách chi phí tăng theo quy mô; benchmark trả lời chi phí trong một môi trường cụ thể.** Cả hai bổ sung cho nhau.

## 21. Những lỗi lựa chọn chiến lược hay gặp

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Chọn theo tên bài | “Bài tối ưu nên dùng greedy” dù không có chứng minh | Phân tích cấu trúc tối ưu |
| Bỏ qua tiền điều kiện | Binary search trên dãy chưa sắp | Kiểm tra thứ tự hoặc chọn quét |
| Bỏ qua số âm | Cửa sổ trượt tổng đoạn sai | Xét lại tính đơn điệu |
| Bỏ qua trọng số âm | Dijkstra có thể trả sai | Dùng thuật toán phù hợp cấu trúc đồ thị |
| Chỉ nhìn n | DP O(nW) với W khổng lồ | Đánh giá đầy đủ mọi biến kích thước |
| Không tính tiền xử lý | Sắp mảng chỉ để tìm một lần | So sánh tổng chi phí |
| Nhầm chi phí của mã | Tạo bản sao nhưng báo O(1) RAM | Tính bộ nhớ thực tế |
| Giả định hash luôn O(1) | Bỏ qua trường hợp xấu và kiểu khóa | Phân biệt trung bình và bảo đảm |
| Tối ưu trước khi có đặc tả | Thay đổi ngữ nghĩa đầu ra | Xác minh hợp đồng dữ liệu trước |
| Không xét tác dụng phụ | Đọc dữ liệu rồi ghi khi trạng thái đã đổi | Dùng cơ chế đồng bộ/giao dịch phù hợp |
| Nhầm gần đúng với tối ưu | Hứa kết quả tốt nhất dù chỉ dùng heuristic | Ghi giới hạn chất lượng chính xác |
| Chỉ chạy test bình thường | Bỏ qua trùng, biên, lỗi và dữ liệu lớn | Kiểm thử có hệ thống và đối chiếu |

## 22. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Đặc tả: đầu vào, đầu ra và ràng buộc"] --> B["Kích thước, số truy vấn, RAM, I/O"]
    B --> C{"Cấu trúc nổi bật?"}
    C -->|Đã sắp / đơn điệu| D["Binary search hoặc two pointers"]
    C -->|Bài toán con chồng lặp| E["Quy hoạch động"]
    C -->|Có lựa chọn cục bộ an toàn| F["Greedy + chứng minh"]
    C -->|Đỉnh, cạnh, quan hệ phụ thuộc| G["Thuật toán đồ thị"]
    C -->|Chưa rõ| H["Vét cạn / lời giải tham chiếu"]
    D --> I["Bất biến và chứng minh đúng"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Thời gian, bộ nhớ, I/O, lỗi"]
    J --> K{"Đáp ứng ràng buộc?"}
    K -->|Có| L["Triển khai, kiểm thử và benchmark"]
    K -->|Không| M["Khai thác cấu trúc khác hoặc xem lại yêu cầu"]
    M --> C
~~~

Sơ đồ là công cụ **đặt câu hỏi**, không phải một trình tự cố định. Một giải pháp có thể đồng thời dùng sắp xếp, DP và tìm kiếm nhị phân.

## 23. Bài tập vận dụng

### Bài 1 — Two-sum trên mảng lớn

Có n = 500.000 số nguyên chưa sắp; cần một cặp chỉ số khác nhau có tổng S; có đủ RAM cho O(n) khóa. So sánh vét cạn, hash map và sắp + hai con trỏ. Đề xuất lựa chọn và nêu một trường hợp có thể đổi lựa chọn.

### Bài 2 — Greedy và phản ví dụ

Đổi tổng 6 bằng mệnh giá \(\{1,3,4\}\). Greedy lấy đồng lớn nhất dùng bao nhiêu đồng? Tối ưu là gì? Phản ví dụ này chứng minh điều gì và không chứng minh điều gì?

### Bài 3 — Lịch không trùng

Có các khoảng nửa mở A=[1,3), B=[2,5), C=[3,4), D=[4,7), E=[5,6), F=[6,8). Chọn nhiều công việc nhất; nêu chiến lược và một lựa chọn tối ưu. Điều gì thay đổi nếu mỗi công việc có giá trị khác nhau?

### Bài 4 — DP 0/1 knapsack

Ba món (trọng lượng, giá trị) là (2,3), (3,4), (4,5), với W=5. Tìm giá trị tối ưu. Vì sao khi nén DP xuống một chiều phải duyệt sức chứa giảm dần? Độ phức tạp phụ thuộc vào những biến nào?

### Bài 5 — Binary search

Với A=[1,2,2,2,5,7], tìm lower_bound của 2, 6 và 9. Vì sao phải kiểm tra kết quả bằng n trước khi truy cập? Điều gì xảy ra nếu A chưa sắp?

### Bài 6 — Cửa sổ trượt

Tìm đoạn liên tiếp ngắn nhất có tổng ≥7 trong [2,3,1,2,4,3]. Nêu đáp án, điều kiện đầu vào quan trọng và lý do không áp dụng máy móc khi có số âm.

### Bài 7 — Nhiều truy vấn tổng đoạn

Có n=1.000.000 phần tử, q=100.000 truy vấn tổng đoạn, dữ liệu không thay đổi. Chọn quét từng đoạn hay prefix sum? Nếu có nhiều cập nhật xen kẽ, xét cấu trúc gì?

### Bài 8 — Đồ thị

Chọn thuật toán thích hợp: (a) ít cạnh nhất trong đồ thị không trọng số; (b) đường đi ngắn nhất với trọng số không âm; (c) đường đi ngắn nhất có cạnh âm và cần phát hiện chu trình âm tới được; (d) thứ tự build mô-đun có quan hệ phụ thuộc; (e) nhiều truy vấn liên thông khi thêm cạnh trong đồ thị vô hướng.

### Bài 9 — Phân tích tiền xử lý

Cách A tìm kiếm tuyến tính O(n) cho mỗi truy vấn. Cách B sắp O(n log n) rồi tìm nhị phân O(log n) mỗi lần. Với q truy vấn, tổng chi phí hai cách là gì? Khi nào B có thể tốt hơn?

### Bài 10 — Luồng sự kiện

Một API cần trả **100 sự kiện có độ trễ cao nhất trong 10 phút gần đây**, dữ liệu tới từ nhiều máy chủ. Hãy nêu ít nhất sáu thông tin cần hỏi trước khi chọn thuật toán. Vì sao một heap chỉ giữ đúng top-100 nhưng không lưu ứng viên khác **không tự đủ** để xử lý sự kiện top-100 hết hạn khỏi cửa sổ?

## 24. Gợi ý lời giải

**Bài 1.** Vét cạn O(n²) không phù hợp quy mô lớn. Hash map O(n) trung bình và O(n) RAM giúp giữ chỉ số gốc nên thường phù hợp. Nếu RAM rất hạn chế, có thể lưu cặp (giá trị, chỉ số gốc), sắp rồi dùng hai con trỏ; chi phí và RAM phụ thuộc cách sắp.

**Bài 2.** Greedy: \(4+1+1\), ba đồng. Tối ưu: \(3+3\), hai đồng. Phản ví dụ bác bỏ quy tắc “lấy đồng lớn nhất luôn tối ưu” trên mọi hệ mệnh giá, không bác bỏ mọi greedy có chứng minh phù hợp.

**Bài 3.** Có thể chọn **4** công việc A, C, E, F. Sắp theo thời điểm kết thúc sớm nhất, chọn việc tương thích. Với giá trị khác nhau cần xét weighted interval scheduling, thường bằng DP.

**Bài 4.** Tối ưu là **7** từ hai món trọng lượng 2 và 3. Duyệt giảm dần để không dùng lại món hiện tại. Thời gian O(nW), bộ nhớ O(W).

**Bài 5.** lower_bound(2)=1, lower_bound(6)=5, lower_bound(9)=6. Chỉ số 6 bằng n nên không phải phần tử hợp lệ. Nếu chưa sắp, bất biến binary search không bảo đảm.

**Bài 6.** Độ dài ngắn nhất **2**, đoạn [4,3]. Tính không âm giúp mở rộng không giảm tổng và thu nhỏ không tăng tổng; số âm phá tính đơn điệu này.

**Bài 7.** Prefix sum dùng O(n+q) thời gian, O(n) RAM. Với nhiều cập nhật, cân nhắc Fenwick tree hoặc segment tree; phải thống nhất đoạn \([l,r)\) hay \([l,r]\).

**Bài 8.** (a) BFS; (b) Dijkstra; (c) Bellman–Ford; (d) sắp topo nếu không có chu trình, đồng thời phát hiện chu trình; (e) DSU/Union-Find.

**Bài 9.** A: O(nq). B: O(n log n + q log n), chưa tính chi phí dữ liệu/hệ thống cụ thể. Với q lớn và dữ liệu ít đổi, B thường đáng cân nhắc; nếu q rất nhỏ, tiền xử lý sắp có thể không có lợi.

**Bài 10.** Cần xác định event time hay processing time; cửa sổ cập nhật theo bước nào; độ trễ sự kiện được chấp nhận; có cần đúng 100 hay thêm đồng hạng; tie-breaker và ID; kích thước luồng, RAM, SLA; sự kiện có sửa/hủy không; dữ liệu đến trễ xử lý thế nào; có cần kết quả chính xác hay xấp xỉ. Một heap chỉ lưu top-100 có thể làm mất các ứng viên vốn xếp dưới 100; khi phần tử top hết hạn, cần biết phần tử dự bị tiếp theo. Vì vậy phải dùng thêm dữ liệu/chiến lược duy trì ứng viên hoặc tính lại hợp lý.

## 25. Danh sách tự kiểm tra

Trước khi chốt thuật toán:

- [ ] Đã xác định **đầu vào, đầu ra, bất biến và trường hợp không có nghiệm**?
- [ ] Có bao nhiêu bản ghi, truy vấn, cạnh, trạng thái hoặc giá trị sức chứa?
- [ ] Đã biết dữ liệu có **thứ tự, tính đơn điệu, không âm, DAG** hoặc điều kiện đặc biệt nào?
- [ ] Chiến lược đang dùng **tính chất nào** để loại phương án?
- [ ] Nếu dùng greedy, có chứng minh lựa chọn cục bộ an toàn?
- [ ] Nếu dùng DP, trạng thái và chuyển tiếp có đủ thông tin, đúng thứ tự cập nhật?
- [ ] Nếu dùng binary search, miền đầu vào có thứ tự hoặc vị từ đơn điệu?
- [ ] Nếu dùng cửa sổ trượt, có điều kiện để dịch biên mà không bỏ nghiệm?
- [ ] Nếu dùng bảng băm, có đủ RAM và chính sách xử lý trùng?
- [ ] Nếu dùng đồ thị, có biết hướng, trọng số và chu trình?
- [ ] Đã tính chi phí **tiền xử lý, dữ liệu trung gian, I/O và mạng**?
- [ ] Nếu cần top-k hoặc dữ liệu luồng, có tránh sắp toàn bộ không cần thiết?
- [ ] Đã kiểm tra đầu vào ngoài miền, số âm, số lớn và dữ liệu lỗi?
- [ ] Có lời giải tham chiếu hoặc bất biến để kiểm tra tính đúng?
- [ ] Đã thử dữ liệu gần giới hạn thời gian và RAM trong môi trường phù hợp?

## 26. Tổng kết

Chọn chiến lược thuật toán là quá trình **suy luận dựa trên cấu trúc và ràng buộc**, không phải tìm một tên thuật toán quen thuộc rồi áp dụng. Một dãy đã sắp cho phép binary search hoặc hai con trỏ; bài toán con chồng lặp có thể phù hợp DP; một lựa chọn tham lam phải có lập luận tối ưu; đồ thị có trọng số và chu trình đòi hỏi những thuật toán khác nhau.

Lời giải tốt phải **đúng theo đặc tả**, có **lập luận chứng minh**, có **chi phí phù hợp** và vận hành được trong **môi trường thực tế**. Kiến thức về cấu trúc dữ liệu, logic, hệ điều hành, mạng, cơ sở dữ liệu và độ phức tạp giúp nhận diện chi phí ẩn và giả định dễ bị bỏ qua.

Câu hỏi quan trọng nhất không phải “thuật toán nào nổi tiếng nhất?”, mà là **“bài toán có cấu trúc nào, đầu vào có giới hạn gì, vì sao lựa chọn của mình đúng và có chạy được trong những giới hạn đó không?”**

