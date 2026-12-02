# Vì sao tăng dung lượng theo cấp số nhân cho chi phí khấu hao hằng số

Mảng động (*dynamic array*) cho phép thêm phần tử mà không cần biết trước số lượng phần tử tối đa. Khi hết chỗ, mảng cấp phát vùng lưu trữ lớn hơn rồi chuyển dữ liệu cũ sang. Một lần mở rộng như vậy có thể mất **O(n)** thời gian, nhưng khi sức chứa tăng theo **cấp số nhân** (ví dụ gấp đôi), ta vẫn có thể bảo đảm **O(1) thời gian khấu hao cho mỗi lần thêm ở cuối**.

Nghe có vẻ mâu thuẫn: nếu đôi khi một lệnh `append` phải sao chép cả mảng, tại sao lại nói chi phí hằng số? Câu trả lời nằm ở **tổng công việc trên một chuỗi thao tác**: những lần sao chép đắt tiền xảy ra ngày càng thưa khi dung lượng tăng theo hệ số lớn hơn 1.

Đây là trọng tâm chương **Mảng động** của học phần cấu trúc dữ liệu. Hiểu cơ chế mở rộng còn giúp giải thích chi phí của stack dùng mảng, hàng đợi vòng, heap và bảng băm, đồng thời đánh giá sự đánh đổi giữa **thời gian, bộ nhớ và bất biến biểu diễn**.

Sau bài học, bạn có thể:

- Phân biệt số phần tử đang có (*size*) với sức chứa đã cấp phát (*capacity*).
- Chỉ ra khi nào `append` mất O(1), khi nào có thể mất O(n) và vì sao O(1) **khấu hao** vẫn đúng.
- Chứng minh cận trên bằng **tổng cấp số nhân**, **phương pháp kế toán** và **thế năng**.
- So sánh cách tăng sức chứa theo cấp số nhân với tăng mỗi lần một lượng cố định.
- Phân tích phần bộ nhớ chưa dùng, đỉnh bộ nhớ khi cấp phát lại và các giới hạn của bảo đảm khấu hao.
- Phân biệt chi phí thêm cuối với chèn giữa, xóa đầu và các thao tác duy trì bất biến của cấu trúc khác.

## 1. Size và capacity là hai đại lượng khác nhau

Một mảng động có hai thông số quan trọng:

- **Size** \(n\): số phần tử logic hiện có.
- **Capacity** \(c\): số ô mà vùng lưu trữ nền hiện có thể chứa trước lần mở rộng tiếp theo.

Bất biến cần duy trì là \(0 \le n \le c\). Các phần tử hợp lệ chiếm các ô có chỉ số từ \(0\) đến \(n-1\). Những ô từ \(n\) đến \(c-1\) chỉ là phần **dự trữ** và không được đọc như phần tử hợp lệ.

```text
size = 5, capacity = 8

Chỉ số:    0    1    2    3    4    5    6    7
           +----+----+----+----+----+----+----+----+
           | A  | B  | C  | D  | E  |    |    |    |
           +----+----+----+----+----+----+----+----+
           <--------- 5 ô dùng --------><- 3 ô trống ->
```

Một mảng tĩnh kích thước cố định không tự tăng `capacity`. Mảng động bổ sung logic **đổi vùng lưu trữ khi cần**. Ở các triển khai thông dụng như `std::vector` của C++ hoặc `list` của CPython, vùng chứa các phần tử hoặc tham chiếu phần tử được quản lý để hỗ trợ truy cập theo chỉ số O(1).

**Bất biến về thứ tự:** Thêm cuối không làm đổi thứ tự \(n\) phần tử đã có. Sau `append(x)`, phần tử mới trở thành phần tử ở chỉ số \(n\) cũ và size tăng thành \(n+1\).

### Hai trường hợp của append

Nếu **\(n < c\)**, vẫn còn ô trống:

1. Ghi `x` vào ô chỉ số `n`.
2. Tăng `n` thêm 1.

Chi phí thao tác là **O(1)** theo mô hình một lần ghi và cập nhật số đếm là hằng số.

Nếu **\(n = c\)**, mảng đầy:

1. Chọn một capacity mới \(c' > c\).
2. Cấp phát vùng chứa với \(c'\) ô.
3. Chuyển \(n\) phần tử hoặc tham chiếu hiện có sang vùng mới.
4. Thêm `x` ở cuối, cập nhật size và dùng vùng mới thay vùng cũ.

Vì phải đi qua \(n\) phần tử đã có, một lần `append` cần mở rộng có thể tốn **Θ(n)**. Điều này không phủ nhận O(1) khấu hao.

```text
Trước:   [A][B][C][D]                   size=4, capacity=4

Mở rộng: [A][B][C][D][ ][ ][ ][ ]       capacity=8
                       ^
             sao chép 4 phần tử cũ

Sau thêm E:
          [A][B][C][D][E][ ][ ][ ]       size=5, capacity=8
```

Ở đây “sao chép” có thể chỉ là **sao chép các tham chiếu** trong mảng chứa đối tượng, hoặc di chuyển/copy các giá trị phần tử tùy kiểu dữ liệu và ngôn ngữ. Không được tự đồng nhất việc tăng capacity với việc **deep copy** toàn bộ đồ thị đối tượng bên trong.

## 2. Chiến lược tăng theo cấp số nhân

Một chiến lược đơn giản là:

\[
c'=\max(1,2c).
\]

Nghĩa là, khi đầy thì **nhân đôi sức chứa**. Từ capacity ban đầu bằng 1, các mức sức chứa lần lượt là:

\[
1,\ 2,\ 4,\ 8,\ 16,\ 32,\ 64,\ldots
\]

Khi capacity tăng từ \(c\) lên \(2c\), ta sao chép \(c\) phần tử hiện có. Nhưng sau đó có **khoảng \(c\) lần thêm mới** trước khi cần mở rộng tiếp. Các lần thêm mới này không phải sao chép các phần tử cũ.

| Lần mở rộng | Capacity trước | Capacity sau | Số phần tử cũ phải chép | Số lần thêm tiếp theo có thể thực hiện trước lần mở rộng kế |
|---|---:|---:|---:|---:|
| 1 | 1 | 2 | 1 | 1 |
| 2 | 2 | 4 | 2 | 2 |
| 3 | 4 | 8 | 4 | 4 |
| 4 | 8 | 16 | 8 | 8 |
| 5 | 16 | 32 | 16 | 16 |

Ở cột cuối, đếm cả lần thêm kích hoạt mở rộng hiện tại hay không phải được nói rõ. **Sau một lần mở rộng do thêm một phần tử**, size là \(c+1\), capacity mới là \(2c\), nên còn đúng \(c-1\) ô trống và cần **\(c\) lệnh append tiếp theo** mới kích hoạt lần mở rộng kế tiếp. Số lần thêm giữa các lần mở rộng vì vậy tăng cùng bậc với capacity.

Cần phân biệt:

- **Chi phí một lần thêm:** lúc không đầy O(1), lúc đầy có thể Θ(n).
- **Chi phí khấu hao của một lần thêm:** O(1) trên một chuỗi thao tác, với chính sách mở rộng theo hệ số cố định lớn hơn 1.
- **Tổng chi phí của \(m\) lần thêm từ mảng rỗng:** Θ(m) trong mô hình một lần ghi/chuyển phần tử có chi phí hằng số.

Để chứng minh nhận định thứ ba, ta cần **đếm cả công việc của những lần mở rộng**.

## 3. Chứng minh bằng cách cộng cấp số nhân

Giả sử bắt đầu từ mảng rỗng có capacity 1, và thực hiện \(m \ge 1\) lần `append`. Mỗi lần thêm có một phép ghi phần tử mới. Ngoài ra, khi đầy phải sao chép tất cả phần tử cũ.

Đặt \(q\) là số mũ của capacity **trước lần mở rộng cuối**, nếu đã xảy ra mở rộng. Các lần mở rộng lần lượt sao chép:

\[
1,\ 2,\ 4,\ \ldots,\ 2^q
\]

phần tử. Tổng số lần sao chép là

\[
C(m)=1+2+4+\cdots+2^q=2^{q+1}-1.
\]

Lần mở rộng cuối từ \(2^q\) lên \(2^{q+1}\) chỉ xảy ra khi đã có \(2^q\) phần tử và đang thêm phần tử tiếp theo. Vì vậy \(m > 2^q\), suy ra

\[
C(m)=2^{q+1}-1 < 2m.
\]

Nếu chưa có lần mở rộng nào thì \(C(m)=0\), cũng thỏa cận trên. Số lần ghi phần tử mới là \(m\). Do đó tổng số thao tác ghi và sao chép bị chặn bởi:

\[
T(m) \le m+C(m) < 3m = O(m).
\]

Mặt khác, \(m\) lần thêm bắt buộc phải xử lý ít nhất \(m\) giá trị đầu vào, nên trong mô hình này \(T(m)=\Omega(m)\). Kết hợp hai chiều:

\[
\boxed{T(m)=\Theta(m)}.
\]

Chia tổng cho \(m\):

\[
\boxed{\text{Chi phí khấu hao mỗi append} = \Theta(1).}
\]

Đó là lời giải thích toán học cho việc **một vài lần thêm rất đắt vẫn có trung bình khấu hao hằng số**. Ta không dùng giả thiết “append rơi vào lần mở rộng với xác suất thấp”; chứng minh đúng cho **mọi chuỗi gồm \(m\) thao tác append** với chiến lược nhân đôi đã mô tả.

### Ví dụ cụ thể: thêm 16 phần tử

Bắt đầu capacity 1, thêm lần lượt các giá trị từ 0 đến 15.

- Số phép ghi phần tử mới: **16**.
- Các lần mở rộng sao chép lần lượt **1 + 2 + 4 + 8 = 15** phần tử.
- Tổng chi phí theo mô hình ghi/chuyển một ô: **16 + 15 = 31**, thấp hơn \(2 \times 16\).

Ngay cả khi lần thêm thứ 9 phải chép 8 phần tử, phần lớn các lần còn lại không cần chép cả mảng. Nếu tiếp tục thêm nhiều phần tử hơn, tổng số bản sao vẫn bị chặn bởi một hằng số nhân với số lần thêm.

### Vì sao không thể cộng \(n\) cho mọi lần append?

Phân tích sai thường viết:

> “Mỗi lần thêm **có thể** phải chép \(n\) phần tử, có \(n\) lần thêm, vậy tổng O(\(n^2\)).”

Đây vẫn là **một giới hạn trên lỏng** nếu chỉ lấy trường hợp xấu nhất của từng thao tác. Sai lầm là giả định thao tác đắt nhất có thể xảy ra **liên tục**. Với nhân đôi capacity, sau lần chép \(c\) phần tử, phải có thêm Θ(\(c\)) lần append trước lần chép lớn kế tiếp. Phân tích khấu hao tính đến ràng buộc **phụ thuộc giữa các thao tác**.

## 4. Phương pháp kế toán: trả trước để dành cho lần mở rộng

Ngoài cách cộng tổng, có thể hình dung mỗi lần `append` trả **3 đơn vị chi phí**:

- Một đơn vị để ghi chính phần tử mới.
- Hai đơn vị được **để dành** để chi cho các lần chuyển phần tử khi mở rộng về sau.

Vì tổng phí thật của \(m\) lần append nhỏ hơn \(3m\), mức phí khấu hao hằng số này đủ chi trả cho cả chuỗi. Mô hình kế toán chặt chẽ hơn cần quản lý tín dụng không âm trên các phần tử hoặc trên cấu trúc; điểm cốt lõi là **mỗi lần thêm bình thường tích lũy một ít ngân sách, còn lần mở rộng dùng khoản tích lũy ấy**.

Không được hiểu đây là tiền hoặc CPU thực tế được dành sẵn. **Phí khấu hao** chỉ là kỹ thuật phân tích tổng số thao tác.

### Kiểm chứng bằng phương pháp thế năng

Ta có thể viết một chứng minh độc lập, chặt chẽ hơn. Với chiến lược nhân đôi, **chỉ xét chuỗi append**, đặt:

\[
\Phi(n,c)=\max(0,\,2n-c).
\]

Trong đó \(\Phi\) là **thế năng**, \(n\) là size và \(c\) là capacity hiện tại. Thế năng không âm và bằng 0 khi \(n=0,c=1\). Định nghĩa chi phí khấu hao của một thao tác là:

\[
\hat{t}=t_{\text{thực}}+\Phi_{\text{sau}}-\Phi_{\text{trước}}.
\]

**Trường hợp còn ô trống:** chi phí thật là 1. Vì \(n\) tăng 1 còn \(c\) giữ nguyên, \(\Phi\) tăng tối đa 2. Do đó:

\[
\hat{t}\le 1+2=3.
\]

**Trường hợp mảng đầy \(n=c\ge1\):** chi phí thật bằng \(c+1\): chuyển \(c\) phần tử cũ và ghi một phần tử mới. Trước thao tác \(\Phi=c\). Sau thao tác \(n'=c+1\), \(c'=2c\), nên \(\Phi'=2\). Do đó:

\[
\hat{t}=(c+1)+(2-c)=3.
\]

Vậy **mọi thao tác append có chi phí khấu hao không quá 3** theo mô hình đã chọn. Khi cộng các thao tác, phần thế năng triệt tiêu theo dạng telescoping:

\[
\sum_{i=1}^{m} t_i
=\sum_{i=1}^{m} \hat{t}_i+\Phi_0-\Phi_m
\le 3m,
\]

vì \(\Phi_0=0\), \(\Phi_m\ge0\). Đây cũng là cận O(\(m\)).

**Giới hạn của chứng minh:** công thức thế năng và phép tính trên áp dụng cho chiến lược **nhân đôi và chuỗi chỉ gồm append**. Nếu bổ sung `pop`, thu hẹp capacity hoặc thao tác khác, phải kiểm tra lại thế năng và chính sách cấp phát; không thể bê nguyên chứng minh mà bỏ qua các thao tác mới.

## 5. Không nhất thiết phải nhân đôi: mọi hệ số cố định lớn hơn 1 đều được

Giả sử mỗi khi đầy, capacity tăng gần theo hệ số \(r>1\), chẳng hạn:

\[
c'=\lceil rc\rceil
\]

với capacity tối thiểu đủ cho phần tử mới. Với \(r\) **cố định**, số lần sao chép khi mở rộng tuân theo cấp số nhân có công bội xấp xỉ \(r\):

\[
1+r+r^2+\cdots+r^k
=\frac{r^{k+1}-1}{r-1}.
\]

Nếu số phần tử cuối cùng là \(m\), mức capacity lớn nhất đạt tới là O(\(m\)) khi \(r\) cố định, và tổng số ô phải sao chép là O(\(m\)). Do đó:

\[
T(m)=O(m),\qquad
\text{append khấu hao}=O(1).
\]

Khi tính cả việc mỗi append phải ghi phần tử mới, tổng còn có cận dưới Ω(\(m\)), tức **Θ(\(m\))**. Kết quả có thể áp dụng với hệ số khoảng 1,5; 2; 3;… miễn hệ số **lớn hơn 1 và không thay đổi theo \(m\)**. Với hệ số không nguyên, phép làm tròn chỉ ảnh hưởng hằng số hoặc vài dung lượng đầu; không làm đổi bậc tổng.

### Đánh đổi khi chọn hệ số r

| Hệ số tăng trưởng | Xu hướng số lần mở rộng | Tổng lượng sao chép | Ô dự trữ sau mở rộng |
|---|---|---|---|
| \(r\) gần 1 nhưng lớn hơn 1 | Mở rộng thường xuyên hơn | Hệ số hằng của chi phí sao chép lớn hơn | Thường ít ô trống hơn |
| \(r=2\) | Mở rộng thưa dần theo lũy thừa 2 | O(m) | Ngay sau mở rộng có thể gần một nửa ô chưa dùng |
| \(r\) lớn, ví dụ 3 | Mở rộng hiếm hơn | Vẫn O(m) | Có thể giữ nhiều ô trống hơn |

Với sức chứa trước khi mở rộng là \(c\), sau mở rộng capacity khoảng \(rc\) còn size chỉ khoảng \(c+1\). Số ô dư có thể xấp xỉ \((r-1)c\), tức **Θ(n)** trong trường hợp xấu nhất, dù lượng bộ nhớ tổng vẫn là O(n) cho hệ số \(r\) cố định.

Vì vậy, tăng theo cấp số nhân đổi lại **dung lượng dự phòng tuyến tính theo số phần tử** để bảo đảm chi phí khấu hao hằng số. Chính sách chọn \(r\) thực tế cần cân nhắc RAM, hệ số cấp phát, chi phí di chuyển dữ liệu, cache và đặc điểm bộ cấp phát.

### Chi phí bộ nhớ trong lúc cấp phát lại

Tại thời điểm mở rộng, hệ thống có thể cần giữ cả vùng cũ \(c\) ô lẫn vùng mới \(rc\) ô trong một khoảng ngắn. Đỉnh bộ nhớ cho vùng chứa có thể đạt khoảng \((1+r)c\) ô, vẫn thuộc **O(n)** nhưng lớn hơn lượng bộ nhớ khi ổn định. Có trình cấp phát mở rộng tại chỗ, có trình cấp phát phải cấp khối mới rồi chuyển dữ liệu; không nên hứa một mức bộ nhớ đỉnh cố định cho mọi runtime.

Chi phí **mỗi lần ghi hoặc chuyển một phần tử** được xem là O(1) trong phân tích này. Với phần tử rất lớn hoặc có phép copy phức tạp, phải cộng chi phí di chuyển/copy tương ứng. Ví dụ, Python list trong CPython thường chứa **tham chiếu** tới đối tượng; di chuyển tham chiếu không tự tạo deep copy đối tượng.

## 6. Vì sao tăng dung lượng một lượng cố định không đủ?

Giả sử thay vì nhân đôi, mỗi lần mảng đầy ta chỉ tăng capacity thêm **\(b\) ô**, với \(b\ge1\) là một hằng số.

Các mức capacity là:

\[
b,\ 2b,\ 3b,\ 4b,\ldots
\]

Để thêm \(m\) phần tử, sẽ có khoảng \(q=\Theta(m/b)\) lần phải mở rộng. Những lần mở rộng có thể sao chép lần lượt khoảng:

\[
b,\ 2b,\ 3b,\ldots,\ qb.
\]

Tổng số bản sao xấp xỉ:

\[
b(1+2+\cdots+q)
=\frac{bq(q+1)}2
=\Theta\!\left(\frac{m^2}{b}\right).
\]

Nếu \(b\) cố định, tổng trở thành **Θ(\(m^2\))**, tức chi phí khấu hao **Θ(\(m\)) cho mỗi append**; không còn O(1).

Xét ví dụ tăng đúng **1 ô mỗi khi đầy**:

| Muốn thêm đến size | Capacity trước | Phần tử phải sao chép |
|---|---:|---:|
| 2 | 1 | 1 |
| 3 | 2 | 2 |
| 4 | 3 | 3 |
| 5 | 4 | 4 |
| ... | ... | ... |
| \(m\) | \(m-1\) | \(m-1\) |

Tổng số bản sao sau \(m\) lần thêm:

\[
1+2+\cdots+(m-1)=\frac{m(m-1)}2=\Theta(m^2).
\]

Trong khi đó, nhân đôi capacity có tổng số bản sao **nhỏ hơn \(2m\)**. Cả hai cách đều lưu được đúng \(m\) phần tử, nhưng chi phí mở rộng tăng tuyến tính hoặc tăng theo cấp số nhân dẫn đến hai bậc thời gian rất khác nhau.

**Điều cần nhớ:** “Tăng capacity khi đầy” chưa đủ để kết luận O(1) khấu hao. Cần biết **tốc độ tăng capacity** và chứng minh rằng các lần sao chép đắt được phân tán đủ thưa trong chuỗi thao tác.

## 7. Mô phỏng một mảng động bằng Python

Python có sẵn `list.append`, nhưng không công khai capacity dưới dạng một API ổn định cho mọi triển khai. Để quan sát rõ cơ chế nhân đôi và đếm số lần sao chép, ta tự xây một **mô hình mảng động lưu số nguyên** bằng một danh sách nền cố định kích thước logic.

```python
class DynamicIntArray:
    def __init__(self) -> None:
        self._size = 0
        self._buffer: list[int | None] = [None]  # capacity ban đầu = 1
        self.total_copied = 0                     # chỉ để đo trong ví dụ

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._buffer)

    def append(self, value: int) -> None:
        if self._size == self.capacity:
            new_capacity = self.capacity * 2
            new_buffer: list[int | None] = [None] * new_capacity

            # Sao chép đúng _size ô đang có dữ liệu hợp lệ.
            for i in range(self._size):
                new_buffer[i] = self._buffer[i]
                self.total_copied += 1

            self._buffer = new_buffer

        self._buffer[self._size] = value
        self._size += 1

    def get(self, index: int) -> int:
        if not 0 <= index < self._size:
            raise IndexError("index out of range")
        value = self._buffer[index]
        assert value is not None
        return value


a = DynamicIntArray()
for x in range(16):
    a.append(x)

assert len(a) == 16
assert a.capacity == 16
assert a.total_copied == 15  # 1 + 2 + 4 + 8
assert [a.get(i) for i in range(len(a))] == list(range(16))

a.append(16)               # Trước đó đầy: phải nhân đôi lên 32.
assert len(a) == 17
assert a.capacity == 32
assert a.total_copied == 31  # Cộng thêm 16 ô vừa chép.
```

Đây là **mã minh họa chính sách**, không tái tạo chính xác bộ cấp phát thực tế. `[None] * new_capacity` tự tạo một danh sách nền của Python và có chi phí cấp phát/khởi tạo; ví dụ cố ý chỉ đếm những **phần tử logic cũ** được chuyển bằng vòng `for`. Cách tiếp cận này giúp kiểm tra bất biến `0 ≤ _size ≤ capacity` và tổng số lần sao chép mà không phải dựa vào kích thước nội bộ của `list` Python.

Nếu viết hàm chèn vào **giữa** của mô hình này, ngoài khả năng mở rộng còn phải dời `n-k` phần tử sang phải. Do đó, **O(1) khấu hao chỉ áp dụng cho thêm cuối** trong phân tích trên; nó không tự động biến `insert(0, x)` thành O(1). Tương tự, `pop(0)` của mảng cần giữ thứ tự sẽ phải dịch phần tử sang trái.

### Quan sát tổng chi phí

| Sau tổng số lần append | Capacity cuối | Tổng số ô cũ đã sao chép | Số lần ghi phần tử mới | Tổng bước ghi/chuyển |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 1 |
| 2 | 2 | 1 | 2 | 3 |
| 4 | 4 | 3 | 4 | 7 |
| 8 | 8 | 7 | 8 | 15 |
| 16 | 16 | 15 | 16 | 31 |
| 17 | 32 | 31 | 17 | 48 |
| 32 | 32 | 31 | 32 | 63 |

Một lệnh riêng lẻ ở mốc `17` đắt hơn đáng kể vì phải chép 16 ô. Tuy nhiên, số lần thêm giữa các lần mở rộng tiếp tục tăng. Tỉ lệ **tổng số bước / số lần thêm** vẫn được chặn bởi một hằng số.

## 8. Các thao tác khác có còn O(1) khấu hao?

**Không thể tự động suy luận như vậy.** Chi phí khấu hao phụ thuộc **thao tác**, **cách tổ chức dữ liệu** và **chính sách thay đổi capacity**.

| Thao tác | Độ phức tạp thời gian điển hình | Nguyên nhân |
|---|---|---|
| `append(x)` cuối mảng động nhân đôi | **O(1) khấu hao** | Lâu lâu mới phải chuyển toàn bộ dữ liệu. |
| Truy cập `a[i]` | **O(1)** | Tính vị trí trực tiếp từ chỉ số. |
| `insert(k,x)` giữ thứ tự | **O(n)** trường hợp xấu nhất | Dịch các phần tử từ `k` về sau. |
| `pop()` cuối, không thu hẹp capacity | **O(1)** | Chỉ giảm size và bỏ liên kết tới phần tử cuối. |
| `pop(0)` giữ thứ tự | **O(n)** | Dịch gần như toàn bộ mảng sang trái. |
| `reserve(c')` cấp phát trước, nếu có trong API | **O(n)** khi thật sự chuyển vùng lưu trữ | Chủ động trả chi phí cấp phát ngay tại lệnh reserve. |

### Nếu vừa thêm vừa xóa, thu nhỏ capacity thế nào?

Với một mảng động **không thu nhỏ khi pop**, việc xóa cuối thường O(1), nhưng capacity có thể giữ ở mức lớn sau khi xóa nhiều phần tử, gây lãng phí bộ nhớ.

Nếu muốn thu nhỏ, cách ngây thơ là **giảm một nửa capacity ngay khi size giảm xuống một nửa**. Điều đó có thể gây hiện tượng **dao động**:

1. Capacity là 8, size là 5.
2. Xóa một phần tử làm size còn 4; thu nhỏ capacity xuống 4, cần sao chép 4 phần tử.
3. Thêm một phần tử nữa khi mảng đầy; mở rộng từ 4 lên 8, lại chép 4 phần tử.
4. Lặp lại hai thao tác gần ngưỡng: mỗi lần có thể chép Θ(n) phần tử.

Một chính sách phổ biến để **tránh dao động** là nhân đôi khi đầy nhưng chỉ thu nhỏ (ví dụ chia đôi capacity) khi size giảm xuống **không quá một phần tư** capacity, kèm capacity tối thiểu. Khoảng cách giữa ngưỡng **mở rộng** và ngưỡng **thu nhỏ** tạo độ trễ an toàn (*hysteresis*), đủ nhiều thao tác rẻ giữa những lần tái cấp phát lớn. Khi đó có thể thiết lập một phân tích khấu hao riêng cho cả `append` và `pop`.

**Không mặc định rằng Python list hoặc mọi thư viện đều dùng đúng quy tắc một phần tư.** Hệ số tăng, điều kiện thu nhỏ và bảo đảm độ phức tạp là chi tiết cần xem theo hợp đồng của môi trường cụ thể.

## 9. Liên hệ với stack, queue, heap và bảng băm

Cơ chế tăng dung lượng theo hệ số xuất hiện trong nhiều cấu trúc dữ liệu, nhưng **không thay thế các bất biến và chi phí khác**.

### Stack dùng mảng động

Đặt đỉnh stack ở **cuối mảng**:

- `push` tương đương `append` → O(1) khấu hao nếu capacity tăng theo cấp số nhân.
- `pop` ở cuối → O(1) khi không thu hẹp.
- `peek` đọc cuối → O(1).

Bất biến **LIFO** được giữ nguyên. Nếu đặt đỉnh ở đầu mảng rồi chèn/xóa đầu, chi phí dịch chuyển có thể trở thành O(n).

### Queue dùng mảng vòng

Với **circular buffer**, thay vì dịch phần tử sau mỗi lần lấy đầu, ta tăng chỉ số `front` theo modulo capacity. `enqueue` và `dequeue` khi còn chỗ đều O(1). Nếu mảng vòng đầy, có thể cấp phát một buffer lớn hơn theo cấp số nhân rồi chép các phần tử theo **thứ tự logic FIFO**. Tổng chi phí mở rộng của chuỗi `enqueue` được phân tích tương tự mảng động, song phải xét thêm chính sách dequeue/thu nhỏ nếu có.

### Binary heap dùng mảng động

Heap dùng mảng để lưu cây nhị phân gần hoàn chỉnh. Tăng capacity theo cấp số nhân làm **chi phí cấp phát phụ trợ của chuỗi insert** là O(1) khấu hao mỗi lệnh. Nhưng một lệnh insert vẫn có thể cần **sàng lên** để giữ bất biến heap, mất O(log n) trong trường hợp xấu nhất. Vì vậy, chi phí chèn heap nói chung là **O(log n)**, không trở thành O(1) chỉ nhờ tối ưu cấp phát.

### Bảng băm

Bảng băm thường cần tăng số bucket khi **hệ số tải** đạt ngưỡng; quá trình mở rộng có thể phải **phân phối lại** nhiều mục vào bảng mới. Nếu số bucket tăng theo hệ số cố định, tổng chi phí phân phối lại qua nhiều lần thêm có thể được khấu hao. Tuy nhiên, độ phức tạp thao tác thêm/tra cứu của bảng băm còn phụ thuộc chất lượng hàm băm, xử lý va chạm và cách bảo đảm hệ số tải. **O(1) kỳ vọng khi tra cứu** và **O(1) khấu hao do mở rộng** là hai nhận định khác nhau.

Khi thiết kế API, cần nói rõ **những thao tác nào được bảo đảm khấu hao**, những thao tác nào có cận xấu nhất cao hơn và có thể gặp đột biến độ trễ.

## 10. Khi nào cần quan tâm tới độ trễ xấu nhất?

Phân tích khấu hao là bảo đảm tổng chi phí trên chuỗi thao tác, nhưng **không cam kết từng lệnh append hoàn tất trong thời gian hằng số**. Điều này có ý nghĩa thực tế:

- **Ứng dụng tương tác:** một lần tăng capacity có thể tạo ra độ trễ đáng chú ý khi mảng rất lớn.
- **Hệ thống giới hạn RAM:** cùng lúc giữ buffer cũ và mới có thể làm thiếu bộ nhớ, dù dung lượng sau mở rộng vẫn chỉ O(n).
- **Hệ thống thời gian thực có thời hạn nghiêm ngặt:** O(1) khấu hao có thể chưa đủ; cần xét cận xấu nhất hoặc một thiết kế phân bổ công việc tăng trưởng theo từng bước.
- **Biết trước quy mô gần đúng:** có thể `reserve`/cấp capacity dự kiến từ đầu để giảm số lần mở rộng, đổi lại giữ ô trống sớm hơn.

Một phương án như **mảng phân đoạn (*segmented array*)** hoặc cấu trúc có tăng trưởng từng khối có thể giảm chi phí di chuyển một buffer lớn, nhưng sẽ có đánh đổi về truy cập, metadata và tính liên tục bộ nhớ. Không có một cấu trúc tối ưu cho mọi thao tác.

**Điều phải xem xét:** chi phí cấp phát vùng lưu trữ, kích thước đối tượng, khả năng di chuyển dữ liệu, việc mất hiệu lực con trỏ/view/iterator khi buffer đổi chỗ và bất biến của cấu trúc chứa bên trên.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Append O(1) nên không bao giờ phải đi qua n phần tử.” | Một lần append đầy buffer có thể Θ(n); **khấu hao** mới là O(1). |
| “Lấy chi phí xấu nhất O(n) rồi nhân m lần là chứng minh tổng Θ(m²).” | Đó chỉ là cận trên rất lỏng. Các lần mở rộng cách nhau ngày càng xa. |
| “Tăng 1 ô hay nhân đôi thì hiệu năng như nhau.” | Tăng 1 ô thường cho Θ(m²) tổng sao chép; nhân đôi cho O(m). |
| “Khấu hao là trung bình ngẫu nhiên.” | Không. Đó là phân tích **mọi chuỗi thao tác** theo mô hình đã định, không cần xác suất. |
| “Tăng theo cấp số nhân khiến bộ nhớ phụ thêm chỉ O(1).” | Số ô dự trữ có thể Θ(n); capacity vẫn O(n) với hệ số cố định. |
| “Hệ số tăng càng lớn luôn càng tốt.” | Ít lần cấp phát hơn nhưng có thể giữ nhiều bộ nhớ trống hơn và tăng đỉnh RAM. |
| “Dịch mảng tức sao chép sâu đối tượng.” | Nhiều mảng lưu tham chiếu hoặc giá trị di chuyển được; cần xét kiểu phần tử. |
| “Append O(1) khấu hao thì insert giữa cũng O(1).” | Chèn giữa giữ thứ tự vẫn có thể dịch Θ(n) phần tử. |
| “Có thể thu nhỏ ngay khi n giảm một nửa mà không ảnh hưởng phân tích.” | Có thể gây mở rộng/thu nhỏ liên tục quanh ngưỡng; cần chính sách tránh dao động. |
| “Tăng buffer theo cấp số nhân đủ làm heap insert O(1).” | Heap còn phải sàng để giữ thứ tự ưu tiên, thường O(log n). |

## 12. Bài tập tự kiểm tra

**Câu 1.** Mảng rỗng có capacity ban đầu bằng 1 và nhân đôi khi đầy. Khi thêm 20 phần tử, những lần mở rộng nào xảy ra? Tổng số phần tử cũ phải sao chép là bao nhiêu?

**Câu 2.** Giải thích sự khác nhau giữa “chi phí xấu nhất một lần append là O(n)” và “chi phí khấu hao mỗi append là O(1)”. Hai khẳng định có mâu thuẫn không?

**Câu 3.** Nếu mỗi lần đầy chỉ tăng capacity thêm một ô, hãy tính tổng số lần sao chép khi thêm \(m\) phần tử từ capacity 1. Nêu chi phí khấu hao mỗi lần thêm.

**Câu 4.** Với chiến lược nhân đôi, nếu capacity trước khi mở rộng là 64, sau `append` kích hoạt mở rộng thì size, capacity và số ô trống bằng bao nhiêu?

**Câu 5.** Một lập trình viên dùng mảng động để làm queue FIFO và lấy đầu bằng thao tác dịch trái toàn bộ phần tử. Việc nhân đôi capacity có giúp `dequeue` trở thành O(1) khấu hao không? Hãy đề xuất cải tiến.

**Câu 6.** Vì sao thu nhỏ ngay tại ngưỡng một nửa có thể tạo chuỗi thao tác gây chép dữ liệu tốn kém? Nêu nguyên tắc chọn ngưỡng thu nhỏ để tránh dao động.

**Câu 7.** Một heap nhị phân dùng mảng động nhân đôi capacity. Phân tích hai khoản chi phí khi thêm một giá trị: **tăng buffer** và **khôi phục bất biến heap**. Kết luận độ phức tạp chèn trong trường hợp xấu nhất.

**Câu 8.** Hãy dùng hàm thế năng \(\Phi(n,c)=\max(0,2n-c)\) để tính chi phí khấu hao khi mảng đang đầy với \(n=c=8\) và cần append một phần tử.

### Gợi ý đáp án

1. Các lần mở rộng xảy ra tại capacity 1→2, 2→4, 4→8, 8→16 và 16→32. Tổng số ô cũ chép là \(1+2+4+8+16=31\); sau 20 lần thêm, size = 20 và capacity = 32.
2. Một lần đầy buffer phải chép nhiều phần tử nên có thể tốn Θ(n). Nhưng qua \(m\) lần append, tổng số lần chép nhỏ hơn \(2m\), nên tổng công việc O(m) và chi phí khấu hao O(1). Không có mâu thuẫn vì đo **hai đại lượng khác nhau**.
3. Tổng sao chép là \(1+2+\cdots+(m-1)=m(m-1)/2=\Theta(m^2)\); thêm mới \(m\) lần vẫn Θ(m²) tổng thời gian, tương ứng Θ(m) khấu hao cho mỗi lần.
4. Trước thao tác size = capacity = 64. Sau mở rộng và thêm phần tử: **size = 65**, **capacity = 128**, còn **63 ô trống**.
5. Không. `dequeue` vẫn phải dịch nhiều phần tử nếu giữ thứ tự. Dùng **circular buffer** với chỉ số đầu/cuối hoặc cấu trúc hàng đợi phù hợp.
6. Xóa một phần tử có thể kích hoạt thu nhỏ, thêm trở lại có thể kích hoạt mở rộng ngay; lặp lại gây nhiều lần chép Θ(n). Dùng hai ngưỡng cách xa nhau, chẳng hạn mở rộng khi đầy và thu nhỏ khi size ≤ một phần tư capacity.
7. Mở rộng buffer có chi phí O(1) khấu hao mỗi insert; việc sàng lên mất O(log n) trong trường hợp xấu nhất. Tổng chi phí insert heap là O(log n) **khấu hao**, còn một insert đúng lúc mở rộng có thể tốn O(n) thời gian thực.
8. Chi phí thật \(8+1=9\); trước thao tác \(\Phi=2(8)-8=8\); sau thao tác size = 9, capacity = 16 nên \(\Phi'=18-16=2\). Chi phí khấu hao \(9+(2-8)=3\).

## Ghi nhớ

**Tăng capacity theo cấp số nhân** làm cho các lần sao chép lớn ngày càng thưa: qua \(m\) lần append, tổng số phần tử phải sao chép là **O(m)**, vì đó là tổng của một **cấp số nhân**. Cộng chi phí ghi mới cho mỗi phần tử vẫn được Θ(m), tương đương **Θ(1) khấu hao cho mỗi lần thêm cuối**.

Bảo đảm này đi kèm **bộ nhớ dự trữ có thể Θ(n)** và **một lần thêm vẫn có thể Θ(n)**. Khi chọn mảng động để cài đặt stack, queue, heap hay bảng băm, hãy xét riêng **bất biến, thao tác chủ đạo, chính sách cấp phát và yêu cầu độ trễ/bộ nhớ**.
