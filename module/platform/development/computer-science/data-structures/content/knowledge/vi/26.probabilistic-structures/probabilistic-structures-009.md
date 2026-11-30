# HyperLogLog cho ước lượng số phần tử phân biệt

## 1. Bài toán đếm số phần tử phân biệt

Một dịch vụ có thể nhận hàng tỷ sự kiện mỗi ngày và cần biết có bao nhiêu người dùng khác nhau, bao nhiêu địa chỉ IP đã truy cập hoặc bao nhiêu sản phẩm được xem. Đây là bài toán **đếm cardinality**: đếm số phần tử phân biệt trong một luồng hoặc một tập dữ liệu.

Cách trực tiếp là đưa mọi khóa vào một set:

~~~python
unique_users = set()
for event in events:
    unique_users.add(event.user_id)

count = len(unique_users)
~~~

Kết quả chính xác, nhưng bộ nhớ tăng theo số ID phân biệt. Nếu cardinality lên tới hàng trăm triệu hoặc hàng tỷ, tập hợp có thể chiếm nhiều RAM hơn ngân sách của dịch vụ.

**HyperLogLog (HLL)** là cấu trúc dữ liệu xác suất dùng một số lượng nhỏ register để ước lượng cardinality. Nó không giữ danh sách ID; thay vào đó, HLL quan sát các mẫu bit của giá trị băm và tổng hợp thông tin thành một ước lượng.

Đánh đổi chính:

- Bộ nhớ tăng theo số register m, không tăng tuyến tính theo số phần tử đã thấy.
- Sai số chuẩn tương đối giảm xấp xỉ theo \(1/\sqrt{m}\).
- HLL hỗ trợ hợp nhất các bản tóm tắt để đếm hợp của nhiều luồng.
- Kết quả là ước lượng thống kê, không phải số đếm chính xác.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Cấu trúc xác suất** này tập trung vào HyperLogLog và cách dùng nó để ước lượng số phần tử phân biệt với bộ nhớ nhỏ.

Sau bài học, bạn có thể:

1. Giải thích vì sao số bit 0 đứng đầu của hash cung cấp thông tin về cardinality.
2. Mô tả cách chia hash thành register index và phần rank.
3. Cập nhật register bằng phép lấy maximum.
4. Giải thích harmonic estimator và hiệu chỉnh cardinality nhỏ.
5. Ước lượng sai số chuẩn từ số register.
6. Cài đặt HLL có add, estimate và merge.
7. Nêu các giả định về hash, giới hạn xóa và cách kiểm thử với tập chính xác.

## 2. Vì sao hash cho biết quy mô của tập?

Giả sử hàm băm phân bố đều trên chuỗi bit. Khi đó:

- Xác suất bit đầu tiên bằng 0 xấp xỉ 1/2.
- Xác suất hai bit đầu đều bằng 0 xấp xỉ 1/4.
- Xác suất ba bit đầu đều bằng 0 xấp xỉ 1/8.
- Xác suất có r bit 0 liên tiếp ở đầu xấp xỉ \(2^{-r}\).

Một hash có nhiều bit 0 đứng đầu là sự kiện hiếm. Nếu quan sát được một chuỗi có r bit 0 đứng đầu, ta có trực giác rằng đã thử đủ nhiều phần tử để gặp một mẫu hiếm như vậy.

Với n phần tử phân biệt được băm độc lập, số bit 0 đứng đầu lớn nhất quan sát được thường có quy mô gần \(\log_2 n\). HLL cải thiện ước lượng thô này bằng cách chia hash vào nhiều nhóm và kết hợp nhiều quan sát.

### 2.1. Ví dụ trực giác

Giả sử phần hash được quan sát có các chuỗi:

~~~text
1010...
0011...
0001...
1001...
0000...
~~~

Số bit 0 đứng đầu lần lượt là 0, 2, 3, 0, 4. Giá trị lớn nhất là 4. Một nhóm có nhiều quan sát hơn thường có cơ hội gặp chuỗi hiếm với nhiều số 0 đầu hơn.

Không nên dùng duy nhất giá trị lớn nhất của toàn bộ hash để ước lượng chính xác; một ngoại lệ hiếm có thể làm kết quả dao động mạnh. HLL chia dữ liệu thành nhiều register để lấy nhiều ước lượng cục bộ rồi kết hợp chúng.

## 3. Chia hash thành register index và rank

HLL dùng một hash có b chiều rộng bit. Trong ví dụ này, b = 64.

Chọn precision p, với:

\[
m=2^p
\]

register.

Mỗi hash được chia thành hai phần:

1. p bit đầu dùng làm chỉ số register.
2. b − p bit còn lại dùng để đo rank, tức số bit 0 đứng đầu cộng 1.

Với hash h:

\[
index(h)=\text{giá trị nguyên của p bit đầu}
\]

\[
rank(h)=\text{số bit 0 đầu của phần còn lại}+1.
\]

Nếu phần còn lại toàn bit 0, rank bằng b − p + 1.

### 3.1. Ví dụ với hash 8 bit

Để dễ nhìn, giả sử b = 8 và p = 2:

~~~text
Hash:          10 000101
               ^^ ^^^^^^
               |     |
               |     +-- suffix dùng tính rank
               +-------- index register

index = binary(10) = 2
suffix = 000101
rank = 3 + 1 = 4
~~~

Ta cập nhật register số 2 bằng maximum giữa giá trị cũ và rank mới.

### 3.2. Vì sao cần nhiều register?

Hai phần tử có thể rơi vào cùng một register. Mỗi register giữ rank lớn nhất đã thấy trong nhóm đó. Nhiều register cung cấp nhiều quan sát độc lập hơn, giảm phương sai của ước lượng.

Nếu chỉ có một register, một hash bất thường có thể chi phối toàn bộ kết quả. Khi có m register, ta kết hợp thông tin của nhiều nhóm.

## 4. Bất biến của HyperLogLog

Với m register \(M[0],M[1],\ldots,M[m-1]\), HLL chuẩn giữ các bất biến:

1. Số register luôn bằng \(m=2^p\).
2. Register chỉ tăng hoặc giữ nguyên khi thêm phần tử.
3. \(M[j]\) là rank lớn nhất của các hash đã được gán vào register j.
4. Mỗi phần tử được chuẩn hóa và băm bằng cùng một quy tắc.
5. Các bản HLL muốn merge phải có cùng precision và cấu hình hash.
6. Register có miền giá trị hợp lệ theo số bit suffix.

Thao tác thêm phần tử chỉ thay đổi một register:

\[
M[index]\leftarrow\max(M[index],rank).
\]

HLL không lưu phần tử gốc, nên không thể tìm lại ID hoặc xóa riêng một ID từ các register.

## 5. Cập nhật register bằng maximum

Với mỗi phần tử x:

1. Tính hash ổn định h(x).
2. Lấy p bit đầu để tìm register j.
3. Tính rank của phần suffix.
4. Cập nhật \(M[j]=\max(M[j],rank)\).

Ví dụ:

~~~text
Register 2 hiện tại = 3
Phần tử A cho index=2, rank=4
Register 2 mới = max(3, 4) = 4

Phần tử B cho index=2, rank=2
Register 2 vẫn = max(4, 2) = 4
~~~

Phép maximum khiến trạng thái chỉ tăng. Thêm lại cùng một phần tử không làm register giảm hoặc thay đổi kết quả đã ghi nhận; HLL có tính chất idempotent theo phép thêm trùng.

## 6. Ước lượng cardinality từ các register

Một register có rank lớn cho thấy nhóm của nó có thể đã nhận nhiều phần tử. Ta chuyển rank thành giá trị \(2^{-M[j]}\), rồi lấy trung bình điều hòa (harmonic mean) của các register.

Đặt:

\[
Z=\sum_{j=0}^{m-1}2^{-M[j]}.
\]

Ước lượng thô:

\[
E=\alpha_m\frac{m^2}{Z}.
\]

Trong đó \(\alpha_m\) là hằng số hiệu chỉnh phụ thuộc số register:

| m | \(\alpha_m\) |
| ---: | ---: |
| 16 | 0.673 |
| 32 | 0.697 |
| 64 | 0.709 |
| từ 128 trở lên | \(0.7213/(1+1.079/m)\) |

### 6.1. Vì sao dùng trung bình điều hòa?

Trung bình điều hòa làm các giá trị nhỏ có ảnh hưởng lớn hơn so với trung bình cộng thông thường. Đây là lựa chọn phù hợp với đại lượng \(2^{-rank}\), vốn giảm rất nhanh khi rank tăng.

Nếu dùng trung bình cộng trực tiếp trên rank, một số register có giá trị lớn có thể chi phối quá mạnh. HLL dùng estimator đã hiệu chỉnh để kết hợp thông tin ổn định hơn.

### 6.2. Ví dụ tính Z

Giả sử có bốn register:

~~~text
M = [1, 2, 2, 3]

Z = 2^-1 + 2^-2 + 2^-2 + 2^-3
  = 0.5 + 0.25 + 0.25 + 0.125
  = 1.125
~~~

Với m = 4, ví dụ chỉ minh họa phép tính Z; công thức alpha tiêu chuẩn được hiệu chỉnh cho các số register hợp lệ lớn hơn, không nên dùng m = 4 như cấu hình HLL chuẩn.

## 7. Cardinality nhỏ và Linear Counting

Khi số phần tử nhỏ so với số register, nhiều register vẫn bằng 0. Ước lượng thô có thể có bias đáng kể.

Gọi V là số register vẫn bằng 0. Linear counting ước lượng cardinality bằng:

\[
E_{LC}=m\ln\frac{m}{V}.
\]

Trực giác: nếu hash phân bố đều, một phần tử mới có xác suất 1/m rơi vào một register. Khi số phần tử còn nhỏ, tỷ lệ register trống cung cấp ước lượng tốt cho số phần tử đã thấy.

HLL cổ điển thường dùng linear counting trong vùng cardinality nhỏ, ví dụ khi ước lượng thô không vượt quá \(2.5m\) và còn register trống. Các biến thể HLL++ dùng hiệu chỉnh bias và ngưỡng thực nghiệm tinh vi hơn.

### 7.1. Ví dụ

Giả sử m = 1.024 register và còn V = 1.000 register bằng 0:

\[
E_{LC}=1024\ln(1024/1000)\approx24.3.
\]

Ước lượng cho thấy cardinality vào khoảng 24, phù hợp với việc phần lớn register vẫn trống.

### 7.2. Khi không còn register trống

Nếu V = 0, công thức linear counting không xác định. Khi đó dùng estimator chính hoặc hiệu chỉnh khác. Không được chia cho 0 hoặc áp dụng log cho V = 0.

## 8. Sai số tương đối và số register

Với HLL cổ điển và hash đủ tốt, sai số chuẩn tương đối (relative standard error, RSE) xấp xỉ:

\[
RSE\approx\frac{1.04}{\sqrt{m}}.
\]

Vì \(m=2^p\):

\[
RSE\approx\frac{1.04}{2^{p/2}}.
\]

Bảng tham khảo:

| Precision p | Register m | RSE xấp xỉ |
| ---: | ---: | ---: |
| 8 | 256 | 6.5% |
| 10 | 1.024 | 3.25% |
| 12 | 4.096 | 1.625% |
| 14 | 16.384 | 0.8125% |
| 16 | 65.536 | 0.40625% |

Muốn giảm RSE khoảng một nửa, cần tăng số register lên khoảng bốn lần. Vì m là lũy thừa của hai, tăng p thêm 2 sẽ tăng m gấp bốn.

### 8.1. RSE không phải giới hạn tuyệt đối

RSE mô tả độ lệch chuẩn tương đối của estimator trong mô hình thống kê. Nó không có nghĩa mọi kết quả đều nằm trong khoảng ±RSE quanh cardinality thật.

Nếu giả sử phân phối gần chuẩn ở vùng hoạt động phù hợp, khoảng ±1.96 RSE thường được dùng như khoảng tham khảo xấp xỉ 95%. Đây không phải bảo đảm tuyệt đối cho mọi đầu vào hoặc mọi cấu hình.

### 8.2. Chọn precision theo ngân sách

Nếu muốn RSE mục tiêu r:

\[
m\gtrsim\left(\frac{1.04}{r}\right)^2.
\]

Sau đó chọn m là lũy thừa của hai gần nhất nhưng không nhỏ hơn giá trị cần thiết; precision là \(p=\log_2 m\).

Ví dụ muốn RSE khoảng 2%:

\[
m\gtrsim(1.04/0.02)^2=2704.
\]

Chọn m = 4.096, tức p = 12, cho RSE xấp xỉ 1.625%.

## 9. Cardinality rất lớn và hiệu chỉnh miền hash

Hash b bit chỉ có \(2^b\) giá trị khác nhau. Khi cardinality tiến gần miền hash, va chạm hash trở nên đáng kể và estimator cần hiệu chỉnh.

Với hash b bit, một hiệu chỉnh miền lớn thường được viết:

\[
E_{large}=-2^b\ln\left(1-\frac{E}{2^b}\right).
\]

Hiệu chỉnh này chỉ có nghĩa khi \(0\le E<2^b\). Nếu estimator thô đạt hoặc vượt miền hash, cấu trúc đã tiến tới giới hạn biểu diễn và không thể cung cấp cardinality lớn hơn một cách đáng tin cậy từ hash b bit đó.

Với hash 64 bit, vùng hiệu chỉnh lớn thường được xét khi estimator thô vượt khoảng \(2^{64}/30\). Hệ thống production nên dùng thư viện HLL đã được kiểm chứng để xử lý bias và giới hạn miền chính xác theo phiên bản thuật toán.

## 10. Hợp nhất nhiều HyperLogLog

Một ưu điểm quan trọng của HLL là có thể merge hai sketch cùng cấu hình bằng phép maximum theo từng register:

\[
M_{A\cup B}[j]=\max(M_A[j],M_B[j]).
\]

Sketch sau merge ước lượng cardinality của hợp hai tập A ∪ B, kể cả khi A và B có phần tử trùng nhau.

### 10.1. Ví dụ

~~~text
HLL A registers = [1, 4, 2, 3]
HLL B registers = [2, 2, 5, 3]

Merged registers = [2, 4, 5, 3]
~~~

Không cần biết hai tập có bao nhiêu phần tử trùng nhau. Register max giữ lại quan sát mạnh nhất từ cả hai luồng.

### 10.2. Tính chất merge

Phép merge theo maximum có ba tính chất:

- Giao hoán: merge(A, B) = merge(B, A).
- Kết hợp: merge(merge(A, B), C) = merge(A, merge(B, C)).
- Lũy đẳng: merge(A, A) = A.

Nhờ đó, hệ thống phân tán có thể gộp các HLL theo cây hoặc theo batch mà không phụ thuộc thứ tự gộp.

### 10.3. Điều kiện merge

Chỉ merge trực tiếp khi các sketch có cùng:

- Precision p và số register.
- Độ rộng hash.
- Hàm băm, phiên bản và quy tắc chuẩn hóa đầu vào.
- Cách tách bit index/rank.

Nếu khác precision hoặc hash configuration, register không còn cùng ý nghĩa. Cần chuyển đổi có quy tắc hoặc xây lại từ dữ liệu gốc; không chỉ ghép hai mảng register bất kỳ.

## 11. Những thao tác HLL hỗ trợ và không hỗ trợ

| Thao tác | HLL chuẩn |
| --- | --- |
| Thêm phần tử | Có |
| Ước lượng cardinality | Có |
| Merge để ước lượng hợp | Có, cùng cấu hình |
| Kiểm tra một ID cụ thể có trong tập không | Không |
| Liệt kê các ID đã thêm | Không |
| Xóa riêng một ID | Không |
| Lấy giao chính xác của hai tập | Không |
| Ước lượng giao từ các cardinality | Có thể dùng inclusion-exclusion, nhưng sai số có thể lớn |

HLL là bộ đếm cardinality, không phải set, membership filter hay cơ sở dữ liệu.

### 11.1. Vì sao không thể xóa?

Một register chỉ giữ rank lớn nhất đã quan sát. Nếu phần tử tạo rank lớn nhất bị xóa, HLL không biết rank lớn thứ hai trước đó là bao nhiêu vì thông tin đó đã bị bỏ.

Do đó, không thể giảm một register khi xóa một ID. Cách thực tế là giữ HLL theo bucket thời gian rồi bỏ bucket hết hạn, hoặc rebuild từ dữ liệu còn hiệu lực.

### 11.2. Ước lượng giao và sai số

Có thể dùng:

\[
|A\cap B|=|A|+|B|-|A\cup B|.
\]

Nếu có HLL cho A, B và A ∪ B, ta thay các cardinality bằng ước lượng. Tuy nhiên, sai số từ ba ước lượng cộng/trừ có thể khuếch đại, đặc biệt khi giao nhỏ so với hai tập. Không nên xem kết quả này là chính xác hoặc ổn định khi hai tập gần rời nhau.

## 12. Cài đặt HyperLogLog bằng Python

Ta dùng hash BLAKE2b 64 bit có domain tag cố định. Đầu vào hỗ trợ str, bytes và số nguyên; mỗi kiểu được thêm prefix để tránh việc cùng một chuỗi byte vô tình đại diện cho hai kiểu dữ liệu khác nhau.

Các register được lưu bằng bytearray. Đây là cách gọn hơn list số nguyên Python, dù thư viện tối ưu hơn có thể pack nhiều register vào ít bit hơn.

~~~python
import hashlib
import math


class HyperLogLog:
    HASH_BITS = 64
    HASH_ID = "blake2b-64-hll-v1"

    def __init__(self, precision=12):
        if type(precision) is not int or not 4 <= precision <= 16:
            raise ValueError("precision phải là số nguyên từ 4 đến 16")

        self.precision = precision
        self.register_count = 1 << precision
        self.suffix_bits = self.HASH_BITS - precision
        self.registers = bytearray(self.register_count)

    @staticmethod
    def _encode(value):
        if isinstance(value, str):
            return b"str:" + value.encode("utf-8")
        if isinstance(value, bytes):
            return b"bytes:" + value
        if isinstance(value, int) and not isinstance(value, bool):
            return b"int:" + str(value).encode("ascii")
        raise TypeError("item phải là str, bytes hoặc int")

    @classmethod
    def _hash64(cls, value):
        digest = hashlib.blake2b(
            cls._encode(value),
            digest_size=8,
            person=b"hll-v1",
        ).digest()
        return int.from_bytes(digest, "big")

    def add(self, item):
        value = self._hash64(item)

        index = value >> self.suffix_bits
        suffix = value & ((1 << self.suffix_bits) - 1)

        if suffix == 0:
            rank = self.suffix_bits + 1
        else:
            rank = self.suffix_bits - suffix.bit_length() + 1

        if rank > self.registers[index]:
            self.registers[index] = rank

    def estimate(self):
        m = self.register_count
        if m == 16:
            alpha = 0.673
        elif m == 32:
            alpha = 0.697
        elif m == 64:
            alpha = 0.709
        else:
            alpha = 0.7213 / (1 + 1.079 / m)

        harmonic_sum = sum(
            2.0 ** (-register)
            for register in self.registers
        )
        raw = alpha * m * m / harmonic_sum

        zero_count = self.registers.count(0)
        if raw <= 2.5 * m and zero_count > 0:
            estimate = m * math.log(m / zero_count)
        else:
            estimate = raw

        hash_space = 1 << self.HASH_BITS
        if estimate > hash_space / 30:
            if estimate >= hash_space:
                return math.inf
            estimate = -hash_space * math.log1p(-estimate / hash_space)

        return estimate

    def merge(self, other):
        if not isinstance(other, HyperLogLog):
            raise TypeError("other phải là HyperLogLog")
        if self.precision != other.precision:
            raise ValueError("không thể merge HLL khác precision")
        if self.HASH_ID != other.HASH_ID:
            raise ValueError("không thể merge HLL khác hash configuration")

        for index, value in enumerate(other.registers):
            if value > self.registers[index]:
                self.registers[index] = value
        return self

    def copy(self):
        duplicate = HyperLogLog(self.precision)
        duplicate.registers[:] = self.registers
        return duplicate

    def validate(self):
        if len(self.registers) != self.register_count:
            raise AssertionError("số register không khớp precision")
        if any(
            value > self.suffix_bits + 1
            for value in self.registers
        ):
            raise AssertionError("register rank vượt miền hợp lệ")
        return True
~~~

### 12.1. Cách tính rank

Với suffix dài q bit:

- Nếu suffix bằng 0, có q bit 0 đầu nên rank = q + 1.
- Nếu suffix khác 0 và có bit 1 cao nhất ở vị trí tương ứng với bit_length L, số bit 0 đầu là q − L.
- Vì rank cộng 1, ta có q - suffix.bit_length() + 1.

Đây là lý do code dùng bit_length() thay vì chuyển suffix thành chuỗi nhị phân.

### 12.2. Vì sao hash phải ổn định?

HLL phân chia bit hash thành index và rank. Nếu hai máy dùng hash khác nhau, cùng một ID có thể cập nhật các register khác nhau; merge khi đó không còn biểu diễn hợp của hai tập theo cùng một phép ánh xạ.

Không dùng hash() mặc định của Python làm hash bền vững giữa các tiến trình vì hash của chuỗi có thể được random hóa. Dùng cùng thuật toán, domain tag và quy tắc encode khi tạo mọi sketch cần merge.

## 13. Ví dụ sử dụng và kiểm tra

~~~python
users = HyperLogLog(precision=12)
for user_id in ["u1", "u2", "u3", "u1", "u2", "u4"]:
    users.add(user_id)

estimate = users.estimate()
assert estimate > 0
assert users.validate()

# Thêm trùng không làm thay đổi register.
before = users.copy()
users.add("u1")
assert users.registers == before.registers

# Merge hai luồng; kết quả biểu diễn hợp của hai tập.
region_a = HyperLogLog(precision=12)
region_b = HyperLogLog(precision=12)

for user_id in ["u1", "u2", "u3"]:
    region_a.add(user_id)
for user_id in ["u3", "u4", "u5"]:
    region_b.add(user_id)

region_a.merge(region_b)
assert region_a.validate()
assert region_a.estimate() > 0
~~~

Không kiểm tra estimate == 5, vì HLL là estimator. Trong test chức năng, kiểm tra bất biến register và tính chất merge; trong test thống kê, so sánh sai số trên nhiều tập dữ liệu và nhiều quy mô.

## 14. Đối chiếu với set chính xác

Khi kiểm thử, giữ một set chính xác song song làm oracle:

~~~python
exact = set()
sketch = HyperLogLog(precision=12)

for user_id in incoming_user_ids:
    exact.add(user_id)
    sketch.add(user_id)

true_cardinality = len(exact)
estimated_cardinality = sketch.estimate()

if true_cardinality:
    relative_error = (
        abs(estimated_cardinality - true_cardinality)
        / true_cardinality
    )
else:
    relative_error = 0.0
~~~

Set chính xác chỉ dùng để kiểm thử hoặc khi quy mô đủ nhỏ. Không nên giữ set song song trong production nếu mục tiêu của HLL là tiết kiệm bộ nhớ.

### 14.1. Bộ dữ liệu kiểm thử

Nên thử nhiều quy mô và kiểu dữ liệu:

- Không có phần tử.
- Một phần tử.
- Nhiều phần tử trùng lặp.
- Chuỗi, bytes và số nguyên.
- Cardinality nhỏ so với m.
- Cardinality quanh m và lớn hơn m nhiều lần.
- Hai luồng rời nhau.
- Hai luồng trùng một phần hoặc trùng hoàn toàn.
- Hash có cùng cấu hình và trường hợp cố ý thử merge sai precision.

Sai số của một lần chạy không đủ để đánh giá chất lượng. Lặp qua nhiều bộ dữ liệu/seed hoặc nhiều tập khóa độc lập và xem phân phối sai số.

## 15. HLL trong hệ thống phân tán

Một mô hình phổ biến:

~~~text
          Event stream
               |
       +-------+-------+
       |       |       |
       v       v       v
      HLL A   HLL B   HLL C
       |       |       |
       +-------+-------+
               |
        register-wise max
               |
               v
        HLL for A union B union C
               |
               v
       cardinality estimate
~~~

Mỗi worker xử lý một phần dữ liệu và cập nhật HLL cục bộ. Coordinator lấy maximum theo từng register để tạo sketch của hợp.

### 15.1. Không cần dữ liệu phân vùng rời nhau

Nếu cùng một user xuất hiện ở nhiều worker, register max vẫn xử lý đúng cho cardinality của hợp. HLL không cộng số đếm từng worker nên không đếm trùng ID chỉ vì chúng xuất hiện ở nhiều nơi.

### 15.2. Merge lặp lại an toàn

Do merge lũy đẳng, nhận lại cùng một sketch hai lần không làm register tăng thêm sau lần đầu. Tính chất này hữu ích cho xử lý message có thể gửi lại, miễn là sketch có cùng cấu hình.

## 16. Cửa sổ thời gian và dữ liệu hết hạn

HLL hỗ trợ thêm và merge, nhưng không hỗ trợ xóa một phần tử riêng lẻ. Nếu cần cardinality trong 24 giờ gần nhất:

1. Chia thời gian thành các bucket, ví dụ mỗi giờ một HLL.
2. Mỗi bucket chỉ nhận sự kiện thuộc khoảng giờ đó.
3. Khi truy vấn, merge các HLL thuộc cửa sổ 24 giờ.
4. Khi bucket cũ hết hạn, bỏ toàn bộ sketch của bucket đó.

Không thể lấy HLL tổng trừ HLL của giờ cũ để khôi phục các register còn lại. Phép max không có phép trừ đảo ngược.

Độ phân giải cửa sổ phụ thuộc kích thước bucket. Bucket nhỏ cho biên thời gian chính xác hơn nhưng cần lưu nhiều sketch hơn.

## 17. Bộ nhớ và hiệu năng

Với m register:

- Cập nhật một phần tử: O(1) phép hash và một lần cập nhật register.
- Ước lượng cardinality: O(m).
- Merge hai HLL: O(m).
- Bộ nhớ register: O(m), không phụ thuộc trực tiếp cardinality n.

Nếu mỗi register cần r bit, payload lý thuyết khoảng:

\[
Memory\approx m\cdot r\text{ bit}.
\]

Với hash 64 bit và precision p trong khoảng thông dụng, rank tối đa có thể biểu diễn bằng một số bit nhỏ; nhiều thư viện dùng register packed để tiết kiệm RAM.

Ví dụ Python dùng bytearray nên dùng xấp xỉ m byte cho register, chưa tính object overhead. Một triển khai C/C++ có thể pack register thành ít bit hơn.

### 17.1. Chi phí hash

Big-O cập nhật là O(1) khi số bit hash cố định, nhưng thời gian thực tế phụ thuộc:

- Độ dài khóa cần hash.
- Thuật toán hash.
- Cách chuẩn hóa dữ liệu đầu vào.
- Chi phí gọi hàm và truy cập register.

Nếu khóa là chuỗi rất dài, chi phí hash tăng theo độ dài chuỗi. Không nên diễn giải O(1) là thời gian không phụ thuộc kích thước payload.

## 18. HLL cổ điển, HLL++ và sparse representation

HLL cổ điển dùng register cố định ngay từ đầu. Điều này đơn giản và dễ merge, nhưng khi cardinality rất nhỏ, phần lớn register bằng 0.

Các triển khai HLL++ thường bổ sung:

- Sparse representation cho cardinality nhỏ, lưu các quan sát thưa thay vì cấp phát trạng thái dense ngay.
- Bias correction được hiệu chỉnh thực nghiệm.
- Linear counting hoặc ngưỡng chuyển đổi thích hợp.
- Cách encode register và serialize tối ưu.

Sparse representation giúp giảm bộ nhớ lúc dữ liệu còn ít. Khi số phần tử tăng, sketch có thể chuyển sang dense registers.

Không nên giả định mọi thư viện gọi là HyperLogLog đều dùng cùng một estimator hoặc serialize tương thích. Hãy kiểm tra tài liệu thư viện, precision, hash function và version trước khi merge dữ liệu giữa hệ thống.

## 19. So sánh HyperLogLog với các lựa chọn khác

| Cấu trúc | Đếm distinct | Lưu phần tử | Xóa riêng phần tử | Merge |
| --- | --- | --- | --- | --- |
| Set/hash set | Chính xác | Có | Có | Hợp set chính xác |
| Sort + unique | Chính xác | Cần lưu/đọc dữ liệu | Theo batch | Có thể gộp dữ liệu rồi unique |
| Linear Counting | Xấp xỉ | Không | Không | Có biến thể |
| HyperLogLog | Xấp xỉ | Không | Không | Register-wise max |
| Bloom Filter | Không trả cardinality trực tiếp | Không | Không ở bản chuẩn | OR bit array nếu cùng cấu hình |

Nếu dữ liệu nhỏ hoặc cần kết quả chính xác, set thường đơn giản hơn. HLL hữu ích khi cardinality lớn, bộ nhớ bị giới hạn và sai số thống kê có thể chấp nhận.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ HLL lưu danh sách ID | Không thể truy xuất phần tử gốc | Giữ kho dữ liệu riêng nếu cần liệt kê |
| Dùng hash không ổn định giữa worker | Merge không còn cùng không gian hash | Cố định hash algorithm và encoding |
| Đảo phần index và suffix | Register/rank sai | Quy định rõ p bit đầu làm index |
| Tính rank sai khi suffix bằng 0 | Rank vượt hoặc thiếu một đơn vị | Xử lý suffix 0 riêng |
| Cộng rank vào register | Ước lượng tăng theo số lần lặp | Dùng maximum |
| Dùng trung bình cộng thay estimator | Sai phân phối ước lượng | Dùng estimator HLL phù hợp |
| Bỏ linear counting ở cardinality nhỏ | Bias lớn khi nhiều register trống | Dùng hiệu chỉnh small-range |
| Chia cho số register trống khi V = 0 | Lỗi số học | Chỉ dùng linear counting khi V > 0 |
| Merge HLL khác precision | Register không cùng ý nghĩa | Kiểm tra precision trước merge |
| Merge khác hash function | Hợp sketch không hợp lệ | Kiểm tra hash/version/encoding |
| Coi RSE là giới hạn tuyệt đối | Cam kết sai độ chính xác | Nêu rõ sai số chuẩn và xác suất |
| Xóa một ID bằng cách giảm register | Có thể làm mất quan sát của ID khác | Rebuild hoặc dùng bucket thời gian |
| Trừ HLL để tạo cửa sổ trượt | Không thể đảo phép max | Merge bucket còn hiệu lực |
| Dùng HLL để đếm giao nhỏ | Sai số bị khuếch đại khi trừ | Dùng phương pháp phù hợp và báo độ bất định |
| Bỏ qua hash collision | Ước lượng cardinality lớn bị sai | Chọn hash đủ rộng và hiểu miền hash |

## 21. Mini project: đếm người dùng phân biệt theo ngày

**Bối cảnh:** Một nền tảng nhận sự kiện từ nhiều worker và cần hiển thị số người dùng phân biệt theo ngày. Mỗi worker tạo HLL riêng; hệ thống tổng hợp theo ngày và giữ lịch sử nhiều tuần.

### 21.1. Yêu cầu

- Chuẩn hóa user ID thành kiểu và encoding thống nhất.
- Mỗi worker duy trì một HLL cho bucket ngày hiện tại.
- Các worker dùng cùng precision và hash version.
- Coordinator merge các HLL trong ngày.
- Dashboard hiển thị estimated cardinality và precision/RSE.
- Giữ bucket theo ngày để hỗ trợ truy vấn lịch sử và cửa sổ thời gian.

### 21.2. Bất biến

- Mọi sketch dùng cùng precision và hash configuration.
- Register chỉ tăng trong một bucket.
- Merge dùng maximum theo từng register.
- Mỗi bucket chỉ nhận sự kiện trong khoảng thời gian đã định.
- Không xóa register riêng khi user rời hệ thống.
- Dashboard đánh dấu kết quả là estimate.

### 21.3. Ví dụ

~~~python
worker_a = HyperLogLog(precision=12)
worker_b = HyperLogLog(precision=12)

for user_id in ["u1", "u2", "u3", "u4"]:
    worker_a.add(user_id)

for user_id in ["u3", "u4", "u5", "u6"]:
    worker_b.add(user_id)

daily = worker_a.copy()
daily.merge(worker_b)

assert daily.validate()
daily_unique_users_estimate = daily.estimate()
assert daily_unique_users_estimate > 0
~~~

Hợp của hai worker có sáu ID phân biệt trong ví dụ. Kết quả HLL chỉ là ước lượng quanh sáu; không viết assertion bằng chính xác sáu.

### 21.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi:

- Mỗi worker tạo sketch cùng cấu hình.
- Coordinator merge đúng bằng register-wise maximum.
- ID xuất hiện ở nhiều worker không bị cộng trùng như tổng counter.
- Có bucket theo ngày để xử lý dữ liệu hết hạn.
- Dashboard công bố precision và sai số chuẩn dự kiến.
- Có kiểm thử so sánh với set chính xác trên nhiều cardinality.

## 22. Bài tập tự luyện và gợi ý

### Bài 1 — Cardinality

Một luồng có các ID a, b, a, c, b, d. Cardinality chính xác là bao nhiêu?

**Gợi ý:** 4.

### Bài 2 — Hash prefix

Vì sao HLL cần hàm băm phân bố gần đều?

**Gợi ý:** Các xác suất bit 0 đầu phải gần \(2^{-r}\) để rank phản ánh quy mô.

### Bài 3 — Số register

Precision p = 10 tạo ra bao nhiêu register?

**Gợi ý:** \(2^{10}=1024\).

### Bài 4 — Chia hash

Với hash 64 bit và p = 12, suffix còn bao nhiêu bit?

**Gợi ý:** 64 − 12 = 52 bit.

### Bài 5 — Rank

Suffix 8 bit là 00010110. Rank bằng bao nhiêu?

**Gợi ý:** Có 3 bit 0 đầu, nên rank = 4.

### Bài 6 — Suffix toàn 0

Suffix dài q bit và bằng 0 thì rank là bao nhiêu?

**Gợi ý:** q + 1.

### Bài 7 — Register update

Register hiện bằng 5, phần tử mới cho rank 3. Giá trị mới là gì?

**Gợi ý:** max(5,3) = 5.

### Bài 8 — Estimator

HLL dùng tổng nào để tính estimator harmonic?

**Gợi ý:** \(Z=\sum_j2^{-M[j]}\).

### Bài 9 — Linear counting

m = 1024 và V = 1000. Công thức ước lượng nhỏ là gì?

**Gợi ý:** \(m\ln(m/V)\).

### Bài 10 — Register trống

V = 0 có thể dùng linear counting không?

**Gợi ý:** Không; log(m/0) không xác định.

### Bài 11 — Sai số chuẩn

Nếu m tăng gấp bốn, RSE thay đổi thế nào?

**Gợi ý:** Giảm khoảng một nửa.

### Bài 12 — Precision

Muốn m = 4096, precision p bằng bao nhiêu?

**Gợi ý:** 12.

### Bài 13 — Merge

Hai register có giá trị 3 và 7. Sau merge là bao nhiêu?

**Gợi ý:** 7.

### Bài 14 — Merge trùng

Một ID xuất hiện ở cả hai worker. Merge có đếm nó hai lần không?

**Gợi ý:** Không; merge register bằng maximum, ước lượng cardinality của hợp.

### Bài 15 — Idempotence

Merge cùng một HLL hai lần có làm register tăng sau lần đầu không?

**Gợi ý:** Không; max(M,M) = M.

### Bài 16 — Xóa

Vì sao không thể giảm một register khi xóa một ID?

**Gợi ý:** HLL không lưu rank lớn thứ hai hoặc danh sách phần tử đã tạo register đó.

### Bài 17 — Hash configuration

Hai HLL cùng precision nhưng khác hash function có merge trực tiếp được không?

**Gợi ý:** Không; các register không đại diện cùng ánh xạ.

### Bài 18 — Sliding window

Muốn đếm distinct 24 giờ gần nhất, có thể làm gì?

**Gợi ý:** Dùng HLL theo bucket thời gian, merge bucket còn trong cửa sổ.

### Bài 19 — RSE

RSE có phải bảo đảm mọi lần chạy sai không quá 1.04/sqrt(m) không?

**Gợi ý:** Không; đó là sai số chuẩn tương đối xấp xỉ.

### Bài 20 — Chọn cấu trúc

Nếu cần liệt kê tất cả user ID phân biệt, HLL có đáp ứng không?

**Gợi ý:** Không; cần set hoặc kho dữ liệu chính xác.

## 23. Checklist và tổng kết

Trước khi triển khai HyperLogLog, hãy kiểm:

1. **Cardinality:** có thật sự chỉ cần số phần tử phân biệt?
2. **Precision:** m = 2^p có phù hợp ngân sách RAM và RSE?
3. **Hash:** hàm băm có ổn định, đủ rộng và phân bố tốt?
4. **Encoding:** cùng một ID có cùng byte representation trên mọi worker?
5. **Index:** p bit đầu được dùng thống nhất làm register index?
6. **Rank:** suffix 0 có được xử lý thành q + 1?
7. **Update:** register dùng maximum, không cộng dồn?
8. **Estimator:** có xử lý cardinality nhỏ và miền hash lớn?
9. **Merge:** precision/hash/version có khớp?
10. **Delete:** có chiến lược bucket/rebuild thay vì giảm register?
11. **Window:** bucket thời gian có đúng biên và vòng đời?
12. **Error:** dashboard có phân biệt estimate với exact count?
13. **Test:** đã đối chiếu với set chính xác trên nhiều cardinality?
14. **Memory:** đã tính overhead triển khai thật?
15. **Serialization:** version và cấu hình có được lưu cùng sketch?

### Những điểm cần nhớ

- HyperLogLog ước lượng số phần tử phân biệt bằng cách quan sát rank của hash.
- p bit đầu chọn một trong \(m=2^p\) register; suffix còn lại quyết định rank.
- Mỗi register giữ rank lớn nhất bằng phép maximum.
- Estimator HLL dùng tổng \(Z=\sum 2^{-M[j]}\) và hệ số \(\alpha_m\).
- Linear counting cải thiện vùng cardinality nhỏ khi còn register trống.
- Sai số chuẩn tương đối xấp xỉ \(1.04/\sqrt m\).
- Merge dùng maximum theo từng register và ước lượng cardinality của hợp.
- HLL không liệt kê, kiểm tra membership hoặc xóa riêng ID.
- Hash, precision và encoding phải nhất quán giữa các worker.
- HLL phù hợp khi cần cardinality lớn với bộ nhớ nhỏ và chấp nhận sai số thống kê.

**Kết luận:** HyperLogLog biến các mẫu bit hiếm của hash thành một ước lượng cardinality gọn. Nó chia hash vào nhiều register, giữ rank lớn nhất ở mỗi register và kết hợp chúng bằng estimator đã hiệu chỉnh. Tăng số register làm sai số chuẩn giảm theo \(1/\sqrt m\), đổi lại bộ nhớ tăng tuyến tính theo m. Khả năng merge bằng phép maximum giúp HLL phù hợp với luồng phân tán, nhưng cấu trúc không thể liệt kê hoặc xóa riêng phần tử. Hãy chọn precision theo ngân sách sai số, giữ hash configuration nhất quán và dùng dữ liệu chính xác làm oracle khi kiểm thử.
