# Dùng chỉ mục phụ để tăng tốc rank và select

## Vì sao cần rank và select?

Trong biểu diễn gọn, ta thường lưu một tập hợp hoặc cấu trúc bằng một dãy bit để giảm bộ nhớ. Chẳng hạn, một bit có thể cho biết vị trí có thuộc tập hợp hay không, một nút trong cây có phải là nút nội bộ hay không, hoặc một phần tử có thuộc một nhóm hay không. Dãy bit tiết kiệm không gian, nhưng nếu mỗi truy vấn phải quét từ đầu dãy thì thời gian có thể tăng theo kích thước dữ liệu.

Hai phép toán thường dùng để khắc phục vấn đề này là **rank** và **select**:

- `rank₁(i)` trả về số bit `1` trong đoạn `B[0..i)`, tức là từ vị trí `0` đến trước vị trí `i`.
- `select₁(k)` trả về vị trí (đánh số từ `0`) của bit `1` thứ `k`, trong đó `k` bắt đầu từ `1`.

Quy ước đoạn nửa mở `[0, i)` giúp xử lý thống nhất cả hai biên: `rank₁(0) = 0`, còn `rank₁(n)` là tổng số bit `1` trong dãy có độ dài `n`. Tương tự, `select₁(1)` là vị trí của bit `1` đầu tiên. Nếu cần thao tác trên bit `0`, ta có:

\[
rank_0(i) = i - rank_1(i)
\]

và `select₀(k)` được định nghĩa tương tự như `select₁(k)`, nhưng tìm bit `0` thứ `k`.

## Ví dụ về rank và select

Xét dãy bit:

~~~
Vị trí:  0 1 2 3 4 5 6 7 8 9
B:       1 0 1 1 0 0 1 0 1 1
~~~

Bảng dưới cho biết số bit `1` nằm trước mỗi vị trí `i`:

| `i` | Đoạn được đếm `B[0..i)` | `rank₁(i)` |
|---:|---|---:|
| 0 | rỗng | 0 |
| 1 | `1` | 1 |
| 2 | `10` | 1 |
| 3 | `101` | 2 |
| 4 | `1011` | 3 |
| 5 | `10110` | 3 |
| 6 | `101100` | 3 |
| 7 | `1011001` | 4 |
| 8 | `10110010` | 4 |
| 9 | `101100101` | 5 |
| 10 | `1011001011` | 6 |

Các vị trí chứa bit `1` lần lượt là `0, 2, 3, 6, 8, 9`. Vì vậy:

~~~
select₁(1) = 0
select₁(2) = 2
select₁(3) = 3
select₁(4) = 6
select₁(5) = 8
select₁(6) = 9
~~~

Hai phép toán có quan hệ kiểm tra lẫn nhau. Với mọi `k` hợp lệ:

\[
rank_1(select_1(k)) = k - 1
\]

\[
rank_1(select_1(k) + 1) = k
\]

Quan hệ thứ hai nói rằng sau khi tính đến hết vị trí chứa bit `1` thứ `k`, ta đã gặp đúng `k` bit `1`.

## Từ quét tuần tự đến chỉ mục phụ

Nếu không có chỉ mục, `rank₁(i)` phải đọc các bit từ đầu đến `i - 1`, nên tốn `O(i)` thời gian và tối đa `O(n)` trong trường hợp xấu nhất. `select₁(k)` cũng có thể phải quét gần hết dãy. Ta có thể lưu thêm thông tin để tránh lặp lại phần đếm đã thực hiện.

Có ba mức thiết kế phổ biến:

1. **Lưu số đếm tại mọi vị trí:** tạo mảng `prefix`, trong đó `prefix[i] = rank₁(i)`. Mỗi truy vấn rank chỉ cần đọc một ô, đạt `O(1)` thời gian. Đổi lại, mỗi phần tử của mảng cần khoảng `log₂(n + 1)` bit, nên phần chỉ mục có thể tốn `O(n log n)` bit.
2. **Lưu số đếm theo khối:** chia dãy thành các khối và chỉ lưu tổng số bit `1` trước mỗi khối. Khi truy vấn, lấy số đếm đã lưu rồi đếm phần còn lại trong khối. Chỉ mục nhỏ hơn nhiều, trong khi phần quét cục bộ được giới hạn.
3. **Dùng nhiều cấp chỉ mục:** gom các khối nhỏ thành khối lớn. Cấp lớn lưu số bit `1` trước mỗi vùng lớn; cấp nhỏ lưu số bit `1` từ đầu vùng lớn đến đầu khối nhỏ. Truy vấn chỉ cần cộng hai số đã lưu với số bit `1` trong phần đuôi ngắn.

Thiết kế nhiều cấp là cách phổ biến để cân bằng tốc độ và bộ nhớ trong các bitvector tĩnh.

## Tăng tốc rank bằng chỉ mục hai cấp

Giả sử dãy có `n` bit. Chia dãy thành các **siêu khối** có `S` bit; mỗi siêu khối tiếp tục được chia thành các **khối nhỏ** có `b` bit. Chọn `S` là bội số của `b` để việc xác định khối đơn giản.

Ta lưu hai mảng:

- `superRank[s]`: tổng số bit `1` nằm trước siêu khối `s`.
- `blockRank[q]`: số bit `1` nằm từ đầu siêu khối chứa khối nhỏ `q` đến đầu khối nhỏ `q`.

Khi cần tính `rank₁(i)`, xác định siêu khối và khối nhỏ chứa vị trí `i`. Sau đó cộng ba phần:

\[
rank_1(i) = superRank[s] + blockRank[q] + popcount(B[a..i))
\]

Trong đó `a` là vị trí bắt đầu khối nhỏ `q`, còn `popcount` đếm số bit `1` trong đoạn còn lại của khối. Nếu khối nhỏ vừa một từ máy, phép đếm cuối có thể dùng lệnh đếm bit `1` của CPU hoặc một bảng tra cứu nhỏ.

Ví dụ với dãy `1011001011`, chọn khối nhỏ có độ dài `4`:

| Khối | Các bit | Số bit `1` trong khối | Số bit `1` trước khối |
|---:|---|---:|---:|
| 0 | `1011` | 3 | 0 |
| 1 | `0010` | 1 | 3 |
| 2 | `11` | 2 | 4 |

Muốn tính `rank₁(7)`, ta bắt đầu từ khối `1`. Chỉ mục cho biết có `3` bit `1` trước khối đó. Phần từ vị trí `4` đến trước vị trí `7` là `001`, có thêm `1` bit `1`. Do đó:

\[
rank_1(7) = 3 + 1 = 4
\]

Ta chỉ đếm phần nhỏ trong khối hiện tại thay vì quét lại toàn bộ tiền tố.

### Chi phí bộ nhớ và thời gian

Với `n` bit, số siêu khối xấp xỉ `n/S`, số khối nhỏ xấp xỉ `n/b`. Mỗi số đếm ở cấp siêu khối cần khoảng `log₂(n + 1)` bit; mỗi số đếm tương đối ở cấp khối nhỏ cần khoảng `log₂(S + 1)` bit. Vì vậy, lượng bộ nhớ phụ xấp xỉ:

\[
\frac{n}{S}\log_2(n+1) + \frac{n}{b}\log_2(S+1)\text{ bit}
\]

Với kích thước khối phù hợp với độ rộng từ máy, phần đếm cục bộ có thể thực hiện trong `O(1)` thao tác từ máy. Khi đó `rank` có thời gian `O(1)` trên mô hình máy từ có hỗ trợ `popcount` hoặc bảng tra cứu tương ứng.

Trong triển khai thực tế, có thể chọn khối nhỏ vừa một từ máy, chẳng hạn `64` bit trên máy có từ `64` bit, và siêu khối gồm nhiều khối nhỏ. Đây là lựa chọn dễ cài đặt. Trong phân tích cấu trúc dữ liệu gọn, kích thước khối thường được chọn theo `n` để phần bộ nhớ phụ là `o(n)` bit, nghĩa là tăng chậm hơn tuyến tính so với dãy bit gốc. Một lựa chọn lý thuyết thường dùng là `b = Θ(log n)` và `S = Θ(log² n)`; phần còn lại của truy vấn vẫn nằm trong một khối có kích thước không vượt quá một từ máy.

Pseudocode cho truy vấn rank, giả sử `b` chia hết `S` và các mảng chỉ mục đã được xây dựng:

~~~
rank1(i):
    yêu cầu 0 <= i <= n
    nếu i == n:
        trả về totalOnes

    s = floor(i / S)
    q = floor(i / b)
    a = q * b

    trả về superRank[s]
         + blockRank[q]
         + popcount(B[a..i))
~~~

Trường hợp `i == n` được xử lý riêng để tránh truy cập vào chỉ mục của một khối nằm sau cuối dãy. Khi cài đặt bằng bitwise operation, cần thống nhất quy ước bit thấp/cao trong mỗi từ máy để mặt nạ lấy đoạn `B[a..i)` đếm đúng các vị trí.

## Tăng tốc select

`select₁(k)` là bài toán tìm vị trí có thứ hạng `k` trong các bit `1`. Vì `rank₁(i)` không giảm khi `i` tăng, ta có thể tìm kiếm nhị phân vị trí đầu tiên mà tiền tố đã chứa ít nhất `k` bit `1`:

\[
select_1(k) = \min\{i \mid rank_1(i+1) \ge k\}
\]

Pseudocode:

~~~
select1(k):
    yêu cầu 1 <= k <= totalOnes
    left = 0
    right = n - 1

    trong khi left < right:
        mid = floor((left + right) / 2)
        nếu rank1(mid + 1) >= k:
            right = mid
        ngược lại:
            left = mid + 1

    trả về left
~~~

Nếu `rank` chạy trong `O(1)`, cách này tìm `select` trong `O(log n)` thời gian và chỉ cần thêm `O(1)` bộ nhớ ngoài chỉ mục rank. Đây là lựa chọn đơn giản, dễ kiểm chứng và phù hợp khi `select` không phải thao tác quá thường xuyên.

Khi `select` xuất hiện dày đặc, có thể xây dựng chỉ mục chuyên dụng. Một ý tưởng là lưu vị trí của mỗi bit `1` thứ `t`, rồi tìm trong vùng tương ứng. Tuy nhiên, chỉ lưu mẫu như vậy **chưa bảo đảm** thời gian hằng số: nếu giữa hai bit `1` có rất nhiều bit `0`, việc quét từ mẫu kế tiếp có thể đi qua một đoạn rất dài. Các cấu trúc `select` gọn đạt `O(1)` thường bổ sung nhiều cấp lấy mẫu, xử lý riêng các khoảng thưa/dài và dùng bảng tra cứu hoặc thao tác trên từ máy để giải quyết phần còn lại.

Một phương án khác là lưu trực tiếp danh sách vị trí các bit `1`. Khi đó `select₁(k)` chỉ là đọc phần tử thứ `k` của danh sách, đạt `O(1)`, nhưng cần khoảng `m log₂(n)` bit cho `m` bit `1`. Cách này có thể hợp lý khi số bit `1` rất ít và cần truy vấn select nhanh; nó không còn là lựa chọn gọn khi dãy có nhiều bit `1`.

Với bit `0`, có thể áp dụng cùng nguyên tắc bằng cách dùng `rank₀` và một chỉ mục select riêng cho các bit `0`, hoặc chuyển đổi vai trò `0` và `1` trong cấu trúc chỉ mục.

## So sánh các lựa chọn

| Cách tổ chức | Thời gian `rank` | Thời gian `select` | Bộ nhớ phụ và đánh đổi |
|---|---:|---:|---|
| Quét trực tiếp | `O(n)` xấu nhất | `O(n)` xấu nhất | Gần như không cần chỉ mục; phù hợp dữ liệu nhỏ hoặc ít truy vấn |
| Lưu tiền tố tại mọi vị trí | `O(1)` | `O(log n)` nếu tìm nhị phân trên rank | Khoảng `O(n log n)` bit; nhanh nhưng tốn bộ nhớ |
| Rank theo khối và siêu khối | `O(1)` với phần đếm cục bộ trên từ máy | `O(log n)` bằng tìm nhị phân trên rank | Ít bộ nhớ hơn tiền tố đầy đủ; cần xây dựng và giữ chỉ mục đồng bộ |
| Danh sách vị trí bit `1` | Không thay thế trực tiếp rank | `O(1)` | Khoảng `O(m log n)` bit; hữu ích khi số bit `1` thưa |
| Chỉ mục select gọn chuyên dụng | `O(1)` nếu có cả chỉ mục rank | `O(1)` trên mô hình máy từ với thiết kế nhiều cấp | Có thể đạt phần dư bộ nhớ `o(n)` bit, nhưng cấu trúc và cài đặt phức tạp hơn |

Các độ phức tạp hằng số ở trên giả định dãy bit tĩnh, chỉ mục đã được xây dựng, và thao tác trên một từ máy có chi phí hằng số. Thời gian xây dựng chỉ mục và bộ nhớ phụ cần được tính khi so sánh các phương án.

## Khi dữ liệu thay đổi

Chỉ mục tiền tố hoặc chỉ mục theo khối được xây dựng từ nội dung hiện tại của dãy. Nếu đổi một bit từ `0` thành `1` hoặc ngược lại, các số đếm liên quan phải được cập nhật; nếu chèn hoặc xóa bit, các vị trí phía sau còn có thể dịch chuyển. Dùng chỉ mục tĩnh mà quên cập nhật sẽ làm kết quả rank/select sai.

Với dãy có cập nhật điểm nhưng chia khối cố định, có thể lưu số bit `1` của từng khối trong một cây Fenwick. Khi đổi một bit, cập nhật số đếm của khối và cập nhật cây Fenwick trong `O(log M)`, với `M` là số khối. Để tính rank, lấy tổng các khối đứng trước bằng Fenwick rồi đếm phần đầu của khối hiện tại. Để tìm select, dùng phép tìm kiếm trên tổng tiền tố của Fenwick để xác định khối chứa bit `1` thứ `k`, sau đó tìm vị trí trong khối. Cách này thường cho thời gian `O(log M + b)` nếu quét tối đa `b` bit trong khối; dùng `popcount` và tìm kiếm cục bộ có thể giảm phần xử lý trong khối.

Nếu cần chèn/xóa thường xuyên làm thay đổi độ dài dãy, cần một cấu trúc động phù hợp hơn, chẳng hạn cây cân bằng lưu tổng số bit `1` ở mỗi nút. Đổi lại, cấu trúc động phức tạp và có chi phí bộ nhớ lớn hơn bitvector tĩnh.

## Kiểm tra tính đúng đắn

Khi cài đặt chỉ mục, nên đối chiếu kết quả với phiên bản quét trực tiếp trên các dãy nhỏ. Các trường hợp sau dễ làm lộ lỗi lệch chỉ số:

- Dãy rỗng; dãy toàn `0`; dãy toàn `1`.
- `rank₁(0)` và `rank₁(n)`.
- Vị trí ngay trước, đúng tại và ngay sau ranh giới khối hoặc siêu khối.
- Khối cuối không đủ `b` bit.
- `select₁(1)`, `select₁(totalOnes)` và trường hợp không có bit `1`.
- Giá trị `i` ngoài `[0, n]` hoặc `k` ngoài `[1, totalOnes]`.

Với mọi `i` hợp lệ, kết quả rank có thể kiểm tra bằng cách đếm trực tiếp `B[0..i)`. Với mọi `k` hợp lệ, kết quả select phải thỏa cả ba điều kiện: `B[select₁(k)] = 1`, `rank₁(select₁(k)) = k - 1`, và `rank₁(select₁(k) + 1) = k`.

## Chọn cấu trúc phù hợp với bài toán

Trong các hệ thống dùng biểu diễn gọn, rank và select thường là thao tác nền cho những cấu trúc lớn hơn. Chẳng hạn, cây wavelet dùng rank để đếm số phần tử đi vào một nhánh; các chỉ mục văn bản nén dùng rank trên bitvector trong quá trình tìm kiếm; biểu diễn cây gọn dùng rank/select để ánh xạ giữa vị trí trong dãy bit và nút tương ứng.

Khi chọn chỉ mục, hãy cân nhắc tần suất truy vấn, kích thước dãy, mật độ bit `1`, yêu cầu bộ nhớ và việc dữ liệu có thay đổi hay không. Nếu chỉ cần rank nhanh trên dữ liệu tĩnh, chỉ mục hai cấp thường là điểm khởi đầu tốt. Nếu select cũng là thao tác trọng yếu, hãy cân nhắc chỉ mục select chuyên dụng hoặc chấp nhận `O(log n)` bằng tìm kiếm nhị phân trên rank. Nếu dữ liệu nhỏ hoặc truy vấn hiếm, quét trực tiếp có thể đơn giản và tiết kiệm tổng chi phí hơn.

Điểm cốt lõi là chỉ mục phụ lưu lại những kết quả đếm trung gian có thể tái sử dụng. Thiết kế tốt giới hạn phần phải xử lý tại chỗ, đồng thời giữ lượng metadata đủ nhỏ để lợi ích về bộ nhớ của biểu diễn gọn vẫn còn nguyên giá trị.
