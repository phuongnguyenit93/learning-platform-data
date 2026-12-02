# Vì sao Bloom filter chuẩn không hỗ trợ xóa tùy ý

**Bloom filter** là cấu trúc dữ liệu xác suất dùng để kiểm tra nhanh một phần tử có thể đã xuất hiện trong tập hợp hay chắc chắn chưa xuất hiện. Nó rất tiết kiệm bộ nhớ và không lưu lại các phần tử gốc. Đổi lại, Bloom filter chuẩn chỉ bật các bit khi thêm phần tử; nhiều phần tử có thể cùng dùng một bit. Nếu xóa một phần tử bằng cách tắt các bit của nó, ta có thể vô tình tắt bit mà một phần tử khác vẫn cần, tạo ra **false negative**. Vì vậy Bloom filter chuẩn hỗ trợ thêm và kiểm tra, nhưng không hỗ trợ xóa một phần tử tùy ý một cách an toàn.

Bài thuộc chương **Cấu trúc xác suất** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng Bloom filter từ mảng bit và các hàm băm, theo dõi một va chạm cụ thể để thấy vì sao phép xóa sai, phân tích false positive và cách chọn số bit/số hash, cài đặt Bloom filter chuẩn bằng Python, rồi so sánh với Counting Bloom Filter và Cuckoo Filter — các cấu trúc có cơ chế xóa. Trọng tâm là phân biệt hai điều: Bloom filter chuẩn không có false negative nếu chỉ thêm và truy vấn đúng cách; nhưng xóa bằng cách xóa bit có thể phá vỡ bảo đảm đó.

## 1. Bài toán kiểm tra thành viên với bộ nhớ nhỏ

Một dịch vụ có thể cần kiểm tra xem một URL, email, mã sản phẩm hoặc khóa đã từng được nhìn thấy hay chưa. Lưu toàn bộ tập hợp bằng hash set cho kết quả chính xác, nhưng bộ nhớ có thể lớn khi số phần tử lên tới hàng trăm triệu.

Bloom filter cung cấp câu trả lời gần đúng:

- Nếu filter trả về **không có khả năng tồn tại**, phần tử chắc chắn chưa được thêm (giả sử không có xóa sai và không có lỗi triển khai).
- Nếu filter trả về **có thể tồn tại**, phần tử có thể đã được thêm hoặc đây là false positive.

Bloom filter chấp nhận false positive để tiết kiệm bộ nhớ. Nó không chấp nhận false negative trong chế độ chỉ thêm: một phần tử đã thêm phải luôn được nhận diện là “có thể tồn tại”.

## 2. Cấu trúc cơ bản: mảng bit và nhiều hàm băm

Bloom filter có:

- Mảng gồm m bit, ban đầu đều bằng 0.
- k hàm băm độc lập hoặc được mô phỏng bằng kỹ thuật double hashing.
- Tập phần tử được thêm, nhưng không lưu phần tử gốc trong filter.

Với mỗi phần tử x, các hàm băm tạo ra k vị trí:

\[
h_1(x),h_2(x),\ldots,h_k(x)\in\{0,\ldots,m-1\}.
\]

Khi thêm x, ta bật các bit ở những vị trí đó. Khi kiểm tra x, ta đọc lại k bit:

- Nếu có ít nhất một bit bằng 0, x chắc chắn chưa được thêm.
- Nếu tất cả bit đều bằng 1, x có thể đã được thêm.

~~~text
Mảng bit ban đầu:
index:  0 1 2 3 4 5 6 7 8 9
bits:   0 0 0 0 0 0 0 0 0 0

Thêm phần tử A với các vị trí [1, 4, 7]:
bits:   0 1 0 0 1 0 0 1 0 0

Thêm phần tử B với các vị trí [2, 4, 8]:
bits:   0 1 1 0 1 0 0 1 1 0
~~~

Bit 4 được cả A và B sử dụng. Filter chỉ lưu bit 4 đang bật; nó không lưu số phần tử đang phụ thuộc vào bit này.

## 3. Vì sao không thể xóa bằng cách tắt các bit?

Giả sử A có các vị trí hash [1, 4, 7], còn B có [2, 4, 8]. Sau khi thêm cả hai:

~~~text
index:  0 1 2 3 4 5 6 7 8 9
bits:   0 1 1 0 1 0 0 1 1 0
                  ^
             A và B cùng dùng bit 4
~~~

Nếu muốn xóa A, cách làm có vẻ tự nhiên là tắt các bit 1, 4 và 7:

~~~text
Sau khi clear các bit của A:

index:  0 1 2 3 4 5 6 7 8 9
bits:   0 0 1 0 0 0 0 0 1 0
~~~

Nhưng B vẫn cần bit 4 để được nhận diện là phần tử có thể tồn tại. Vì bit 4 đã bị tắt, kiểm tra B thấy một bit bằng 0 và kết luận B chắc chắn chưa có. Đây là false negative: B đã được thêm nhưng filter trả lời “không”.

Nguyên nhân không phải do hàm băm kém. Nguyên nhân là **bit được chia sẻ giữa nhiều phần tử, nhưng Bloom filter chuẩn không lưu quyền sở hữu hoặc số lượng phần tử đang sử dụng từng bit**.

## 4. False positive và false negative

Hai loại sai khác nhau:

| Kết quả | Ý nghĩa | Bloom filter chuẩn chỉ thêm |
| --- | --- | --- |
| True positive | Phần tử đã thêm, filter trả “có thể có” | Có thể xảy ra |
| False positive | Phần tử chưa thêm, filter trả “có thể có” | Có thể xảy ra |
| True negative | Phần tử chưa thêm, filter trả “chắc chắn không” | Có thể xảy ra |
| False negative | Phần tử đã thêm, filter trả “chắc chắn không” | Không xảy ra nếu chỉ thêm và không có lỗi |

False positive là đánh đổi được thiết kế trước. False negative phá vỡ hợp đồng cơ bản của Bloom filter và thường nguy hiểm hơn, vì hệ thống có thể bỏ qua dữ liệu thực sự tồn tại.

Ví dụ, nếu Bloom filter được dùng để quyết định có cần truy vấn cơ sở dữ liệu hay không:

- False positive: hệ thống truy vấn DB thêm một lần, chậm hơn nhưng vẫn đúng.
- False negative: hệ thống bỏ qua DB và trả lời sai rằng bản ghi không tồn tại.

## 5. Thông tin nào bị mất khi chỉ lưu bit?

Khi thêm phần tử, Bloom filter chuẩn thực hiện phép OR:

\[
bits[h_i(x)]\leftarrow 1.
\]

Phép OR chỉ ghi nhận “có ít nhất một lần bật bit”. Nó không lưu:

- Phần tử nào đã bật bit.
- Có bao nhiêu phần tử cùng bật bit.
- Một bit đang được dùng bởi một hay nhiều phần tử.
- Một bit có thể tắt an toàn sau khi xóa phần tử nào.

Do đó, từ trạng thái bit hiện tại không thể suy ra liệu một bit có còn cần thiết hay không. Hai tập phần tử khác nhau có thể tạo ra cùng một mảng bit.

Đây là mất thông tin có chủ đích để tiết kiệm bộ nhớ, đồng thời là lý do xóa tùy ý không thể thực hiện an toàn trên Bloom filter chuẩn.

## 6. Một phản ví dụ nhỏ có thể tự tính

Giả sử filter có 5 bit và mỗi phần tử dùng 2 vị trí:

- A dùng bit 0 và 2.
- B dùng bit 2 và 4.

Sau khi thêm A và B:

~~~text
bit index: 0 1 2 3 4
bit value: 1 0 1 0 1
~~~

Xóa A bằng cách đặt bit 0 và 2 về 0:

~~~text
bit index: 0 1 2 3 4
bit value: 0 0 0 0 1
~~~

Kiểm tra B cần bit 2 và bit 4. Bit 2 bằng 0, vì vậy B bị báo không tồn tại dù B chưa từng bị xóa.

Một bit có thể đại diện cho nhiều phần tử; thao tác clear không thể biết bit nào còn được phần tử khác cần.

## 7. Vì sao không thể sửa bằng cách kiểm tra trước khi xóa?

Ta có thể nghĩ rằng trước khi xóa A, hãy gọi might_contain(A). Nếu kết quả là true, tắt các bit của A.

Cách này không giải quyết vấn đề:

1. might_contain(A) chỉ xác nhận tất cả bit của A đang bật.
2. Nó không cho biết bit nào được A sử dụng độc quyền.
3. Nó không cho biết một phần tử khác có dùng chung các bit đó không.
4. Tắt một bit vẫn có thể làm hỏng B.

Ngoài ra, Bloom filter có false positive. Một phần tử chưa từng được thêm vẫn có thể trả về true. Vì vậy không thể dùng kết quả might_contain làm bằng chứng chính xác rằng phần tử tồn tại để cho phép xóa.

## 8. Xác suất false positive phụ thuộc vào m, n và k

Gọi:

- m: số bit trong filter.
- n: số lần thêm phần tử (xấp xỉ số phần tử phân biệt nếu không thêm lặp).
- k: số vị trí hash cho mỗi phần tử.

Sau khi thêm n phần tử, một bit cụ thể vẫn bằng 0 với xác suất xấp xỉ:

\[
\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Do đó xác suất một bit bằng 1 xấp xỉ:

\[
1-e^{-kn/m}.
\]

Một phần tử chưa có bị false positive nếu cả k bit kiểm tra đều bằng 1. Xấp xỉ:

\[
p\approx\left(1-e^{-kn/m}\right)^k.
\]

Công thức giả định các vị trí hash phân bố gần độc lập và đều trên m bit. Đây là mô hình gần đúng để thiết kế kích thước, không phải bảo đảm chính xác cho mọi bộ dữ liệu và mọi hàm băm.

## 9. Chọn số hàm băm tối ưu

Với m và n cố định, số hàm băm tối ưu xấp xỉ:

\[
k^*=\frac{m}{n}\ln 2.
\]

Tại điểm này, khoảng một nửa số bit được bật, giúp cân bằng xác suất va chạm và số lần kiểm tra.

Nếu k quá nhỏ:

- Mỗi phần tử chỉ bật ít bit.
- Nhiều phần tử chưa có có thể trùng các vị trí đó.
- False positive tăng.

Nếu k quá lớn:

- Mỗi lần thêm bật nhiều bit.
- Mảng bit nhanh bão hòa.
- Kiểm tra tốn thêm hash và false positive cũng có thể tăng.

Không phải càng nhiều hàm băm càng tốt; cần chọn k theo m/n.

## 10. Chọn số bit theo false-positive target

Nếu muốn xác suất false positive mục tiêu p với n phần tử dự kiến, số bit tối thiểu gần đúng:

\[
m=-\frac{n\ln p}{(\ln 2)^2}.
\]

Sau đó chọn:

\[
k=\operatorname{round}\left(\frac{m}{n}\ln 2\right).
\]

Ví dụ với n = 100.000 và p = 0,01:

- m xấp xỉ 958.506 bit.
- k xấp xỉ 7 hàm băm.
- Bộ nhớ bit thô khoảng 120 KB (chưa tính overhead đối tượng).

Nếu số phần tử thực tế vượt xa n dự kiến, tỷ lệ bit bật tăng và false positive sẽ cao hơn mục tiêu ban đầu. Bloom filter chuẩn không tự mở rộng; có thể dùng Scalable Bloom Filter hoặc tạo filter mới khi gần đạt capacity.

## 11. Cài đặt Bloom filter chuẩn bằng Python

Ví dụ sau nhận phần tử kiểu bytes. Mỗi vị trí dùng một lần băm BLAKE2b có tiền tố chỉ số hash khác nhau. Đây là cách minh họa đơn giản, không phải lựa chọn duy nhất; hệ thống hiệu năng cao thường dùng double hashing để giảm số lần gọi hàm băm.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate):
        if expected_items <= 0:
            raise ValueError("expected_items phải > 0")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate phải nằm trong (0, 1)")

        self.expected_items = expected_items
        self.target_rate = false_positive_rate
        self.m = max(
            1,
            math.ceil(
                -expected_items * math.log(false_positive_rate)
                / (math.log(2) ** 2)
            ),
        )
        self.k = max(
            1,
            round((self.m / expected_items) * math.log(2)),
        )
        self.bits = bytearray((self.m + 7) // 8)
        self.insertions = 0

    def _positions(self, item):
        if not isinstance(item, bytes):
            raise TypeError("BloomFilter nhận item kiểu bytes")

        for i in range(self.k):
            payload = i.to_bytes(4, "big") + item
            digest = hashlib.blake2b(
                payload,
                digest_size=8,
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, item):
        for position in self._positions(item):
            byte_index, bit_index = divmod(position, 8)
            self.bits[byte_index] |= 1 << bit_index
        self.insertions += 1

    def might_contain(self, item):
        for position in self._positions(item):
            byte_index, bit_index = divmod(position, 8)
            if not (self.bits[byte_index] & (1 << bit_index)):
                return False
        return True

    def estimated_false_positive_rate(self):
        n = self.insertions
        return (1 - math.exp(-self.k * n / self.m)) ** self.k


bloom = BloomFilter(
    expected_items=100_000,
    false_positive_rate=0.01,
)
bloom.add(b"alice@example.com")
bloom.add(b"bob@example.com")

assert bloom.might_contain(b"alice@example.com")
assert bloom.might_contain(b"bob@example.com")

# Có thể là False: nếu True thì chỉ có nghĩa là "có thể đã tồn tại".
maybe_present = bloom.might_contain(b"carol@example.com")
~~~

Lớp này cố ý không có phương thức remove hoặc delete. Đó là một phần của hợp đồng dữ liệu: chỉ thêm bit không đủ thông tin để xóa một phần tử riêng lẻ an toàn.

## 12. Counting Bloom Filter: thêm bộ đếm thay cho bit

**Counting Bloom Filter** thay mỗi bit bằng một bộ đếm nhỏ:

- Thêm x: tăng các bộ đếm tại vị trí hash của x.
- Xóa x: giảm các bộ đếm tương ứng.
- Kiểm tra x: nếu có bộ đếm bằng 0 thì chắc chắn không có; nếu tất cả dương thì có thể có.

~~~text
Bloom filter chuẩn:
index:     0 1 2 3 4 5
bits:      0 1 0 1 1 0

Counting Bloom Filter:
index:     0 1 2 3 4 5
counters:  0 2 0 1 3 0
~~~

Nếu A và B cùng dùng vị trí 4, bộ đếm ở vị trí đó tăng lên 2. Khi xóa A, bộ đếm giảm còn 1, nên B vẫn được nhận diện.

Counting Bloom Filter hỗ trợ xóa phần tử đã biết là đang có trong tập. Tuy nhiên, nó dùng nhiều bộ nhớ hơn vì mỗi vị trí cần một bộ đếm thay vì một bit.

## 13. Cài đặt Counting Bloom Filter có kiểm soát xóa

Counting Bloom Filter vẫn có false positive. Nếu gọi xóa với một phần tử chưa từng thêm, các vị trí hash của phần tử đó có thể đều đang có bộ đếm dương do va chạm với phần tử khác. Giảm các bộ đếm khi đó có thể gây false negative.

Ví dụ dưới đây giữ thêm known_counts để xác nhận chính xác phần tử và số lần thêm trước khi giảm bộ đếm. Bản đồ này là sổ theo dõi chính xác, làm tăng bộ nhớ; trong hệ thống thực tế, nguồn dữ liệu có thẩm quyền bên ngoài có thể đảm nhiệm việc xác nhận đó.

~~~python
import hashlib
import math
from collections import Counter


class CountingBloomFilter:
    def __init__(self, expected_items, false_positive_rate):
        if expected_items <= 0:
            raise ValueError("expected_items phải > 0")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate phải nằm trong (0, 1)")

        self.m = max(
            1,
            math.ceil(
                -expected_items * math.log(false_positive_rate)
                / (math.log(2) ** 2)
            ),
        )
        self.k = max(
            1,
            round((self.m / expected_items) * math.log(2)),
        )
        self.counters = [0] * self.m
        self.known_counts = Counter()

    def _positions(self, item):
        if not isinstance(item, bytes):
            raise TypeError("CountingBloomFilter nhận bytes")

        for i in range(self.k):
            payload = i.to_bytes(4, "big") + item
            digest = hashlib.blake2b(
                payload,
                digest_size=8,
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, item):
        positions = list(self._positions(item))
        for position in positions:
            self.counters[position] += 1
        self.known_counts[item] += 1

    def might_contain(self, item):
        return all(
            self.counters[position] > 0
            for position in self._positions(item)
        )

    def remove(self, item):
        # Chỉ xóa khi sổ theo dõi xác nhận đã thêm phần tử này.
        if self.known_counts[item] == 0:
            return False

        for position in self._positions(item):
            if self.counters[position] <= 0:
                raise RuntimeError("Counter invariant bị phá")

        for position in self._positions(item):
            self.counters[position] -= 1

        self.known_counts[item] -= 1
        if self.known_counts[item] == 0:
            del self.known_counts[item]
        return True


counting = CountingBloomFilter(1000, 0.01)
counting.add(b"A")
counting.add(b"B")
assert counting.might_contain(b"A")
assert counting.remove(b"A")
assert counting.might_contain(b"B")
assert not counting.remove(b"A")
~~~

Lưu ý: nếu cùng một phần tử được thêm hai lần, phải xóa hai lần để loại hết đóng góp của nó. known_counts đảm bảo ví dụ không giảm counter cho một phần tử chưa được thêm. Nếu bỏ sổ này, API xóa phải yêu cầu caller chỉ gọi với phần tử chắc chắn đang tồn tại; chỉ kiểm tra tất cả counter dương là chưa đủ.

## 14. Rủi ro của bộ đếm

Counting Bloom Filter giải quyết vấn đề chia sẻ bit bằng cách lưu số lượng, nhưng phát sinh các giới hạn:

- **Counter overflow:** bộ đếm có giới hạn nếu dùng 4-bit hoặc 8-bit. Một vị trí bị tăng quá nhiều có thể tràn.
- **Counter underflow:** xóa quá nhiều lần có thể làm bộ đếm âm hoặc wrap-around.
- **False positive khi xóa:** một phần tử chưa thêm có thể có mọi counter dương do va chạm; xóa nó có thể làm hỏng phần tử khác.
- **Duplicate insert:** phải giữ đúng số lần thêm nếu muốn xóa từng lần.
- **Bộ nhớ:** mỗi counter cần nhiều bit hơn một bit Bloom chuẩn.
- **Đồng thời:** cập nhật counter cần atomicity hoặc khóa phù hợp để tránh mất lần tăng/giảm.

Trong code minh họa, Python integer không tràn số theo kiểu số nguyên cố định, nhưng vẫn cần sổ theo dõi chính xác. Trong hệ thống dùng counter nhỏ, phải chọn độ rộng và chính sách xử lý overflow rõ ràng.

## 15. Cuckoo Filter: lưu fingerprint để hỗ trợ xóa

**Cuckoo Filter** lưu fingerprint ngắn của phần tử trong một trong hai bucket có thể chọn. Khi xóa, nó tìm fingerprint tương ứng trong các bucket và loại một bản ghi fingerprint.

Ưu điểm:

- Hỗ trợ kiểm tra gần đúng và xóa phần tử đã chèn.
- Có thể tiết kiệm bộ nhớ ở một số mức false-positive target.
- Hỗ trợ insert/delete động thuận tiện hơn Bloom filter chuẩn.

Giới hạn:

- Chèn có thể thất bại khi bucket đầy và quá trình đẩy fingerprint không tìm được chỗ trống.
- Fingerprint ngắn có thể va chạm, nên vẫn có false positive.
- Xóa một phần tử chưa tồn tại có thể vô tình xóa fingerprint trùng của phần tử khác; caller vẫn phải biết phần tử thực sự thuộc tập.
- Xử lý phần tử trùng lặp cần quy ước rõ về số bản sao.

Counting Bloom Filter và Cuckoo Filter đều hỗ trợ xóa theo cách riêng, nhưng không biến phép kiểm tra xác suất thành phép kiểm tra chính xác.

## 16. So sánh các lựa chọn

| Cấu trúc | Thêm | Kiểm tra | Xóa tùy ý phần tử đã biết | Bộ nhớ tương đối |
| --- | --- | --- | --- | --- |
| Bloom filter chuẩn | Có | Có, false positive | Không an toàn | Thấp nhất |
| Counting Bloom Filter | Có | Có, false positive | Có, cần xác nhận phần tử tồn tại | Cao hơn |
| Cuckoo Filter | Có, có thể thất bại khi đầy | Có, false positive | Có, cần đúng fingerprint/phần tử | Thường thấp đến vừa |
| Hash set | Có | Chính xác | Có | Cao hơn đáng kể trong nhiều trường hợp |

Với k hàm băm và m vị trí:

| Cấu trúc | Thêm | Kiểm tra | Xóa | Bộ nhớ chính |
| --- | --- | --- | --- | --- |
| Bloom filter chuẩn | O(k) | O(k) | Không hỗ trợ an toàn | m bit |
| Counting Bloom Filter | O(k) | O(k) | O(k), nếu biết chắc phần tử tồn tại | m counter |
| Cuckoo Filter | Kỳ vọng O(1) bucket, có thể có chuỗi đẩy | O(1) bucket | O(1) bucket | Fingerprint trong các bucket |
| Hash set | O(1) kỳ vọng | O(1) kỳ vọng | O(1) kỳ vọng | O(n) phần tử và overhead |

Nếu Counting Bloom Filter dùng thêm sổ known_counts để bảo vệ thao tác xóa, bộ nhớ thực tế còn có O(n) mục theo dõi chính xác. Bảng trên chỉ mô tả bộ đếm của cấu trúc xác suất; chi phí của nguồn xác nhận phải được tính riêng.

Chọn cấu trúc theo yêu cầu:

- Chỉ cần kiểm tra nhanh và tập gần như chỉ tăng: Bloom filter chuẩn.
- Cần xóa, chấp nhận bộ đếm và có nguồn xác nhận phần tử: Counting Bloom Filter.
- Cần cấu trúc xác suất có xóa và fingerprint: Cuckoo Filter.
- Cần kết quả membership chính xác tuyệt đối: hash set hoặc cơ sở dữ liệu phù hợp.

## 17. Ứng dụng Bloom filter chuẩn

Bloom filter phù hợp với các tình huống dữ liệu gần như chỉ được thêm:

- **Cache admission:** kiểm tra một khóa có thể đã xuất hiện trước khi truy vấn nguồn dữ liệu đắt tiền.
- **Crawl URL:** lọc URL đã gặp để tránh tải lặp; nếu cần xóa URL, phải dùng cấu trúc khác hoặc chấp nhận rebuild.
- **Database/SSTable:** kiểm tra nhanh một khóa có thể nằm trong file dữ liệu bất biến.
- **Deduplication sơ bộ:** lọc ứng viên trùng trước khi kiểm tra chính xác bằng kho dữ liệu.
- **Phân phối dữ liệu:** giảm truy vấn mạng tới shard chắc chắn không chứa khóa.

Nếu tập có vòng đời thêm/xóa liên tục, Bloom filter chuẩn có thể không phù hợp. Một cách vận hành là tạo filter mới theo cửa sổ thời gian rồi thay thế toàn bộ filter cũ khi cửa sổ hết hạn; đó là xóa theo lô/rebuild, không phải xóa một phần tử tùy ý.

## 18. Rebuild, partition và các biến thể khác

Khi cần loại bỏ phần tử khỏi Bloom filter chuẩn, một lựa chọn an toàn là dựng lại filter từ tập phần tử hiện còn:

1. Lấy snapshot của tập nguồn chính xác.
2. Tạo Bloom filter mới rỗng.
3. Thêm lại mọi phần tử còn tồn tại.
4. Hoán đổi sang filter mới khi dựng xong.

Chi phí dựng lại là O(nk) lần cập nhật bit, nhưng không làm hỏng phần tử khác. Với dữ liệu lớn, có thể partition filter theo thời gian hoặc shard để bỏ toàn bộ một partition khi hết hạn.

**Scalable Bloom Filter** thêm các filter con khi số phần tử tăng, giúp mở rộng capacity và kiểm soát false-positive rate tổng thể. Nó giải quyết vấn đề vượt capacity, không tự cung cấp xóa tùy ý.

**Stable Bloom Filter** liên tục làm giảm một số counter để quên dữ liệu cũ, phù hợp luồng dữ liệu khi muốn ưu tiên phần tử gần đây. Việc quên là xác suất, nên phần tử cũ có thể biến mất; đây không phải cơ chế xóa chính xác theo key.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Tắt bit khi xóa một phần tử | Tạo false negative cho phần tử dùng chung bit | Không cung cấp delete trên Bloom chuẩn |
| Nghĩ might_contain là bằng chứng phần tử đã thêm | False positive có thể dẫn tới xóa sai | Xác nhận bằng nguồn dữ liệu chính xác |
| Dùng Bloom filter như hash set | Không lấy lại được phần tử gốc hoặc xác nhận chính xác | Chỉ dùng cho membership gần đúng |
| Chọn m quá nhỏ | Bit bão hòa, false positive cao | Tính m từ n và p dự kiến |
| Chọn k quá lớn | Tăng chi phí và làm bit bão hòa nhanh | Dùng k gần (m/n) ln 2 |
| Vượt số phần tử dự kiến | False positive vượt mục tiêu | Theo dõi tải và mở rộng/rebuild |
| Xóa Counting Bloom Filter mà không xác nhận membership | Counter của phần tử khác bị giảm | Dùng nguồn chính xác hoặc sổ theo dõi |
| Không xử lý duplicate insert | Xóa một lần có thể loại quá nhiều đóng góp nếu đếm sai | Theo dõi multiplicity |
| Counter nhỏ bị tràn | Bộ lọc trả kết quả sai | Chọn counter đủ rộng và xử lý overflow |
| Cho rằng Cuckoo Filter không có false positive | Có thể xóa nhầm fingerprint trùng | Chỉ xóa phần tử đã biết tồn tại |
| Nhầm Stable Bloom Filter với delete chính xác | Dữ liệu bị quên theo xác suất | Chọn theo semantics của ứng dụng |

Các kiểm thử nên có:

- Thêm một phần tử rồi xác nhận filter không trả false.
- Thêm hai phần tử dùng chung ít nhất một bit, mô phỏng việc clear bit và quan sát false negative.
- Kiểm tra false positive bằng nhiều phần tử chưa thêm.
- Counting Bloom Filter: thêm A/B dùng chung counter, xóa A và kiểm tra B vẫn có thể tồn tại.
- Xóa lặp hoặc xóa phần tử chưa từng thêm phải bị từ chối bởi lớp có sổ theo dõi.
- Thêm vượt capacity dự kiến và theo dõi false-positive rate ước lượng.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Trước khi chọn Bloom filter:

1. **Xác định semantics:** cần “chắc chắn không có” hay cần membership chính xác?
2. **Xác định vòng đời dữ liệu:** chỉ thêm, xóa theo lô hay thêm/xóa từng phần tử?
3. **Ước lượng tải:** số phần tử n, false-positive target p và tốc độ tăng.
4. **Tính cấu hình:** chọn m theo công thức, sau đó chọn k gần tối ưu.
5. **Bảo vệ invariant:** chỉ bật bit khi thêm; không clear bit riêng lẻ trên Bloom chuẩn.
6. **Nếu cần xóa:** dùng Counting Bloom Filter với nguồn xác nhận, Cuckoo Filter hoặc cấu trúc chính xác.
7. **Kiểm tra duplicate:** xác định một phần tử có thể được thêm nhiều lần và cần xóa theo số lần hay không.
8. **Theo dõi false positive:** đo thực tế và mở rộng/rebuild khi tải vượt dự kiến.
9. **Đánh giá bộ nhớ và đồng thời:** tính chi phí counter, atomic updates và nguồn dữ liệu xác thực.

### Câu hỏi tự kiểm tra

1. Bloom filter chuẩn lưu những thông tin nào?
2. Vì sao nhiều phần tử có thể cùng bật một bit?
3. Điều gì xảy ra nếu xóa A bằng cách tắt mọi bit mà A đã bật?
4. Vì sao Bloom filter chuẩn không có false negative khi chỉ thêm?
5. False positive khác false negative ở điểm nào?
6. Vì sao kiểm tra A trước khi xóa không giúp xác định bit nào thuộc riêng A?
7. Xác suất false positive phụ thuộc vào m, n và k như thế nào?
8. Công thức chọn số bit m theo n và p là gì?
9. Vì sao số hash tối ưu xấp xỉ (m/n) ln 2?
10. Counting Bloom Filter lưu thêm thông tin gì so với Bloom chuẩn?
11. Vì sao Counting Bloom Filter vẫn cần xác nhận phần tử trước khi xóa?
12. Duplicate insert ảnh hưởng phép xóa của Counting Bloom Filter ra sao?
13. Cuckoo Filter lưu fingerprint ở đâu và hỗ trợ xóa thế nào?
14. Khi nào rebuild filter an toàn hơn xóa từng phần tử?
15. Scalable Bloom Filter và Stable Bloom Filter giải quyết những vấn đề nào?

**Ghi nhớ:** Bloom filter chuẩn chỉ lưu bit đã bật, không lưu phần tử nào đang cần bit đó. Vì nhiều phần tử chia sẻ bit, clear bit khi xóa một phần tử có thể làm phần tử khác bị báo không tồn tại — tạo false negative. Vì vậy cấu trúc chuẩn hỗ trợ **add** và **might_contain**, không hỗ trợ **delete** an toàn. Nếu cần xóa, hãy dùng Counting Bloom Filter với xác nhận membership, Cuckoo Filter hoặc một cấu trúc chính xác; luôn tính cả false positive, duplicate insert và chi phí bộ nhớ.
