# Phân biệt bộ lọc xác suất với tập hợp lưu khóa chính xác

**Bộ lọc xác suất** (*probabilistic membership filter*) và **tập hợp lưu khóa chính xác** (*exact set*) đều có thể trả lời câu hỏi “khóa này có trong tập dữ liệu không?”, nhưng chúng đưa ra hai loại bảo đảm khác nhau. Bộ lọc xác suất tiết kiệm bộ nhớ bằng cách không lưu từng khóa; kết quả dương tính chỉ có nghĩa là khóa *có thể* tồn tại. Tập hợp chính xác lưu khóa hoặc thông tin đủ để xác nhận khóa bằng phép so sánh, nên trả lời membership chính xác. Trong hệ thống lớn, hai cấu trúc thường được kết hợp: bộ lọc loại nhanh trường hợp chắc chắn không có, còn kho chính xác xác nhận mọi trường hợp có thể có.

Bài thuộc chương **Cấu trúc xác suất** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ phân biệt hợp đồng của hai cấu trúc, giải thích false positive/false negative, so sánh Bloom Filter, Cuckoo Filter và XOR Filter với hash set, cài đặt ví dụ Python, rồi phân tích cách đặt bộ lọc trước cơ sở dữ liệu mà không làm sai kết quả. Trọng tâm là nhớ rằng **bộ lọc xác suất là lớp tăng tốc; tập hợp chính xác mới là nguồn xác nhận membership** khi ứng dụng cần kết quả tuyệt đối.

## 1. Cùng một câu hỏi, hai loại câu trả lời

Giả sử một dịch vụ nhận khóa người dùng, mã sản phẩm hoặc URL và cần biết khóa đó đã tồn tại hay chưa.

Một exact set có thể trả lời:

- Có: khóa thực sự nằm trong tập.
- Không: khóa thực sự không nằm trong tập.

Bộ lọc xác suất thường trả lời:

- **Definitely not present:** chắc chắn không có, theo các giả định của cấu trúc.
- **Possibly present:** có thể có; cần kiểm tra thêm nếu cần độ chính xác.

Khác biệt quan trọng nằm ở câu trả lời dương tính. Exact set xác nhận khóa đã tồn tại. Bộ lọc chỉ nói rằng dấu vết của khóa phù hợp với trạng thái hiện tại của bộ lọc; một khóa khác có thể tạo ra dấu vết giống như vậy.

## 2. Ví dụ: kiểm tra URL đã được crawl

Một crawler đã xử lý hàng chục triệu URL và muốn tránh tải lại URL đã gặp.

- Hash set lưu từng URL đã xử lý. Kiểm tra chính xác nhưng cần lưu nhiều chuỗi hoặc khóa đã chuẩn hóa.
- Bloom filter lưu một mảng bit nhỏ hơn nhiều. Nếu trả về “chắc chắn chưa thấy”, crawler có thể bỏ qua bước tra cứu kho dữ liệu. Nếu trả về “có thể đã thấy”, crawler kiểm tra kho chính xác trước khi quyết định bỏ URL.

Nếu crawler chỉ dùng Bloom filter và bỏ qua mọi URL có kết quả dương tính, false positive có thể khiến URL mới bị bỏ qua. Nếu URL mới là nội dung quan trọng, đó là lỗi nghiệp vụ.

## 3. Bộ lọc xác suất là approximate membership structure

Bộ lọc xác suất thường không lưu khóa gốc. Nó ánh xạ khóa vào một lượng trạng thái nhỏ hơn bằng hàm băm, fingerprint hoặc các bit đánh dấu.

Các ví dụ phổ biến:

- **Bloom Filter:** bật nhiều bit cho mỗi khóa.
- **Counting Bloom Filter:** dùng bộ đếm thay cho bit để hỗ trợ xóa phần tử đã biết.
- **Cuckoo Filter:** lưu fingerprint trong các bucket và hỗ trợ xóa fingerprint đã chèn.
- **XOR Filter:** lưu fingerprint theo cấu trúc XOR, thường được xây dựng cho một tập tĩnh.

Những cấu trúc này đánh đổi độ chính xác tuyệt đối để giảm bộ nhớ hoặc tăng tốc kiểm tra. Chúng phù hợp để lọc ứng viên, không thay thế tự động một kho khóa chính xác.

## 4. Exact set lưu khóa và xác nhận bằng equality

Một hash set lưu khóa hoặc tham chiếu tới khóa. Khi kiểm tra, cấu trúc tính hash để tìm bucket/vị trí ứng viên, sau đó dùng phép so sánh bằng để xác nhận khóa.

Ví dụ:

~~~python
known_users = {
    b"alice",
    b"bob",
    b"carol",
}

assert b"alice" in known_users
assert b"dave" not in known_users

known_users.add(b"dave")
assert b"dave" in known_users

known_users.discard(b"bob")
assert b"bob" not in known_users
~~~

Một hash set có thể gặp **hash collision**: hai khóa khác nhau tạo cùng giá trị hash. Điều này không tự tạo false positive, vì cấu trúc tiếp tục so sánh khóa để phân biệt chúng. Va chạm có thể làm hiệu năng giảm, nhưng phép equality giữ cho kết quả membership chính xác.

## 5. False positive và false negative

Với bộ lọc membership xác suất:

| Kết quả thực | Bộ lọc trả về | Tên | Ý nghĩa |
| --- | --- | --- | --- |
| Có trong tập | Có thể có | True positive | Phù hợp |
| Không trong tập | Chắc chắn không | True negative | Phù hợp |
| Không trong tập | Có thể có | False positive | Khóa mới bị xem là ứng viên có thể tồn tại |
| Có trong tập | Chắc chắn không | False negative | Khóa đã thêm bị bỏ sót |

Bloom Filter chuẩn chỉ thêm có tính chất **one-sided error**: có thể false positive, nhưng không false negative nếu mọi lần thêm và truy vấn dùng cùng quy tắc hash, bit không bị xóa sai và filter không bị thiếu cập nhật.

Exact set không có hai loại lỗi xác suất này nếu khóa được chuẩn hóa nhất quán và phép hash/equality được cài đặt đúng. Nó vẫn có thể gặp lỗi chương trình, lỗi đồng bộ hoặc dữ liệu sai; đó không phải false positive do thiết kế xác suất.

## 6. Hash collision khác fingerprint collision

Hai khái niệm dễ bị nhầm:

- Trong hash set, hash collision chỉ đưa nhiều khóa vào cùng vùng ứng viên. Phép equality kiểm tra khóa gốc để xác nhận, nên hai khóa khác nhau vẫn phân biệt được.
- Trong Bloom/Cuckoo/XOR filter, cấu trúc không giữ khóa gốc để xác nhận. Nếu khóa chưa có tạo ra cùng các bit/fingerprint với khóa đã có, bộ lọc có thể trả “có thể có”. Đây là false positive.

Vì vậy không thể kết luận “hash set cũng xác suất vì hash có va chạm”. Hash set dùng hash để tìm nhanh, nhưng dùng equality để quyết định membership.

## 7. Bloom Filter: bit thay cho danh sách khóa

Bloom Filter có m bit và k vị trí hash cho mỗi khóa. Khi thêm khóa x, filter bật các bit:

\[
bit[h_i(x)]\leftarrow 1,\quad i=1,\ldots,k.
\]

Khi kiểm tra:

- Có bit nào bằng 0: chắc chắn khóa chưa được thêm.
- Tất cả bit đều bằng 1: khóa có thể đã được thêm.

~~~text
Mảng bit:
index:  0 1 2 3 4 5 6 7 8 9
bits:   0 1 1 0 1 0 0 1 1 0

Khóa A dùng [1, 4, 7]
Khóa B dùng [2, 4, 8]

A và B cùng bật bit 4.
Một khóa C khác cũng có thể tình cờ dùng đúng các bit đang bật.
~~~

Filter không thể khôi phục khóa A hoặc liệt kê các khóa đã thêm. Nó chỉ giữ dấu vết membership.

## 8. Xác suất false positive và cách chọn kích thước

Gọi:

- m: số bit.
- n: số lần thêm khóa (thường dùng số phần tử dự kiến để thiết kế).
- k: số vị trí hash mỗi khóa.

Xác suất false positive gần đúng:

\[
p\approx\left(1-e^{-kn/m}\right)^k.
\]

Với m và n cố định, số hash tối ưu gần:

\[
k^*=\frac{m}{n}\ln 2.
\]

Nếu biết false-positive target p và số khóa dự kiến n, số bit cần thiết gần:

\[
m=-\frac{n\ln p}{(\ln 2)^2}.
\]

Ví dụ với 100.000 khóa và mục tiêu false positive 1%, cần khoảng 958.506 bit và 7 vị trí hash mỗi khóa. Đây là ước lượng theo mô hình hash phân bố đều, độc lập; hệ thống cần đo tỷ lệ thực tế và theo dõi khi số khóa vượt capacity.

## 9. Cuckoo Filter và XOR Filter

**Cuckoo Filter** lưu fingerprint ngắn của khóa trong một trong hai bucket có thể chọn. Nó hỗ trợ kiểm tra và xóa fingerprint đã chèn. Vì chỉ lưu fingerprint, hai khóa có thể va chạm fingerprint và gây false positive. Nếu xóa khóa không thực sự tồn tại, fingerprint trùng của khóa khác có thể bị xóa; cần xác nhận membership hoặc tuân thủ hợp đồng API.

**XOR Filter** lưu fingerprint được tổ chức sao cho phép XOR các fingerprint trong một cấu trúc cho phép kiểm tra membership nhanh. Nó thường phù hợp với tập dữ liệu tĩnh hoặc ít thay đổi: xây filter từ tập khóa rồi dùng để kiểm tra. Khi tập thay đổi, thường cần xây lại hoặc dùng biến thể hỗ trợ cập nhật.

| Bộ lọc | Dấu vết lưu trữ | False positive | Xóa/cập nhật |
| --- | --- | --- | --- |
| Bloom | Bit array | Có | Bản chuẩn không xóa an toàn |
| Counting Bloom | Counter array | Có | Có thể xóa nếu xác nhận phần tử đã thêm |
| Cuckoo | Fingerprint trong bucket | Có | Hỗ trợ xóa fingerprint đã chèn; chèn có thể thất bại khi đầy |
| XOR | Fingerprint trong cấu trúc XOR | Có | Thường xây cho tập tĩnh, cập nhật thường cần rebuild |

Không bộ lọc nào ở trên lưu đầy đủ khóa gốc để xác nhận chính xác như exact set.

## 10. So sánh với tập hợp lưu khóa chính xác

| Tiêu chí | Bộ lọc xác suất | Exact set |
| --- | --- | --- |
| Lưu khóa gốc | Không | Có hoặc giữ tham chiếu tới khóa |
| Membership | Gần đúng | Chính xác |
| False positive | Có thể có | Không do hash collision nếu equality đúng |
| False negative | Phụ thuộc loại filter và cách cập nhật; Bloom chỉ thêm thì không | Không do thiết kế xác suất |
| Liệt kê khóa | Không | Có |
| Lấy dữ liệu theo khóa | Không thể chỉ từ filter | Có thể nếu lưu key-value/index |
| Xóa một khóa | Tùy biến thể; Bloom chuẩn không hỗ trợ | Có |
| Bộ nhớ | Thường thấp hơn nhiều | Thường tăng theo số khóa |
| Cấu hình | Cần chọn capacity/FPR | Không cần chọn FPR |
| Kết quả | Có thể cần xác minh thêm | Dùng làm nguồn xác nhận |

Hash set thường có O(1) kỳ vọng cho thêm, tìm và xóa; trường hợp xấu do va chạm có thể chậm hơn. Bộ lọc Bloom có O(k) cho thêm/kiểm tra và dùng m bit. So sánh bộ nhớ cần tính cả overhead thực tế của ngôn ngữ và kiểu khóa.

## 11. Khi nào dùng bộ lọc, khi nào dùng exact set?

Chọn bộ lọc xác suất khi:

- Tập rất lớn và bộ nhớ là giới hạn quan trọng.
- Chỉ cần loại nhanh trường hợp chắc chắn không có.
- Có thể chấp nhận false positive.
- Có kho dữ liệu chính xác để xác minh kết quả dương tính, hoặc nghiệp vụ chấp nhận quyết định gần đúng.
- Tập dữ liệu ít thay đổi hoặc filter có biến thể cập nhật phù hợp.

Chọn exact set khi:

- Cần membership chính xác.
- Cần thêm, xóa, liệt kê hoặc lấy lại khóa.
- False positive có thể làm mất dữ liệu, bỏ giao dịch hoặc từ chối người dùng hợp lệ.
- Số lượng khóa đủ nhỏ để lưu chính xác.

Trong nhiều hệ thống, lựa chọn tốt nhất là dùng cả hai thay vì buộc một cấu trúc làm mọi việc.

## 12. Mẫu kết hợp an toàn: filter trước, exact store sau

Một kiến trúc phổ biến:

~~~text
                 Kiểm tra key
                      |
                      v
                Bloom Filter
                 /       \
       Definitely absent  Possibly present
              |                  |
              v                  v
        Trả về không       Tra exact store
                                  |
                            +-----+-----+
                            |           |
                           Có          Không
                            |           |
                            v           v
                         Trả có      Trả không
~~~

Quy tắc:

1. Nếu filter trả về chắc chắn không có, có thể bỏ qua exact store **chỉ khi filter chắc chắn đã nhận mọi khóa đang có trong exact store**.
2. Nếu filter trả về có thể có, tra exact store để xác nhận.
3. Không được coi kết quả dương tính của filter là bằng chứng khóa tồn tại.

Khi các giả định đồng bộ được giữ, kết quả cuối cùng vẫn chính xác; Bloom Filter chỉ giảm số lần đọc exact store.

## 13. Điều kiện đồng bộ: filter phải là superset của exact store

Gọi E là tập khóa trong kho chính xác và F là tập khóa mà Bloom Filter đã nhận. Để dùng kết quả âm tính làm lý do bỏ qua kho chính xác, cần:

\[
E\subseteq F.
\]

Nghĩa là mọi khóa đang có trong exact store đều đã được thêm vào filter. Filter có thể chứa thêm khóa đã bị xóa khỏi exact store; điều đó chỉ tạo false positive, rồi exact store sẽ trả lời không.

Nguy hiểm nhất là một khóa đã commit vào exact store nhưng chưa được thêm vào filter. Filter có thể trả “chắc chắn không”, khiến hệ thống bỏ qua exact store và trả sai.

Các cách giữ điều kiện này:

- Thêm khóa vào filter trước khi công bố/commit khóa trong exact store; nếu bước sau thất bại, filter chỉ có dấu vết thừa, tạo false positive.
- Dùng transaction/outbox để cập nhật filter bền vững và xử lý retry.
- Theo dõi watermark/version; nếu filter chưa theo kịp nguồn dữ liệu, bỏ qua filter và tra exact store trực tiếp.
- Khi khởi động hoặc phục hồi, rebuild filter từ snapshot chính xác trước khi cho phép dùng kết quả âm tính.

## 14. Cài đặt Bloom Filter đơn giản bằng Python

Ví dụ nhận khóa kiểu bytes. Mỗi vị trí dùng BLAKE2b với tiền tố chỉ số hash. Lớp này chỉ có add và might_contain; không có remove.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate):
        if expected_items <= 0:
            raise ValueError("expected_items phải > 0")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate phải trong (0, 1)")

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

    def _positions(self, key):
        if not isinstance(key, bytes):
            raise TypeError("key phải là bytes")

        for i in range(self.k):
            digest = hashlib.blake2b(
                i.to_bytes(4, "big") + key,
                digest_size=8,
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, key):
        for position in self._positions(key):
            byte_index, bit_index = divmod(position, 8)
            self.bits[byte_index] |= 1 << bit_index

    def might_contain(self, key):
        for position in self._positions(key):
            byte_index, bit_index = divmod(position, 8)
            if not (self.bits[byte_index] & (1 << bit_index)):
                return False
        return True


bloom = BloomFilter(100_000, 0.01)
bloom.add(b"user:100")
bloom.add(b"user:200")

assert bloom.might_contain(b"user:100")
assert bloom.might_contain(b"user:200")

# Kết quả có thể True hoặc False; True chưa xác nhận khóa tồn tại.
candidate = bloom.might_contain(b"user:300")
~~~

Trong ví dụ, BLAKE2b được gọi k lần cho dễ đọc. Một triển khai tối ưu có thể dùng double hashing để tạo nhiều vị trí từ hai hash nền. Dù dùng cách nào, add và query phải dùng cùng một quy tắc.

## 15. Exact set và pipeline xác minh

Exact set giữ khóa thật và dùng equality để xác nhận:

~~~python
class ExactKeySet:
    def __init__(self):
        self._keys = set()

    def add(self, key):
        self._keys.add(key)

    def contains(self, key):
        return key in self._keys

    def remove(self, key):
        self._keys.remove(key)


exact = ExactKeySet()
exact.add(b"user:100")
exact.add(b"user:200")

assert exact.contains(b"user:100")
assert not exact.contains(b"user:300")
exact.remove(b"user:200")
assert not exact.contains(b"user:200")
~~~

Kết hợp bộ lọc với exact set:

~~~python
def contains_exact(key, bloom, exact_store):
    # Chỉ được tin kết quả âm khi Bloom là superset của exact_store.
    if not bloom.might_contain(key):
        return False

    # Dương tính chỉ là ứng viên; exact store quyết định kết quả.
    return exact_store.contains(key)


exact = ExactKeySet()
bloom = BloomFilter(1000, 0.01)

def add_key(key):
    # Đưa dấu vết vào filter trước. Nếu exact add thất bại,
    # filter thừa bit chỉ làm tăng false positive.
    bloom.add(key)
    exact.add(key)


add_key(b"account:42")
assert contains_exact(b"account:42", bloom, exact)
assert not contains_exact(b"account:99", bloom, exact)
~~~

Đây là mô hình đơn giản trong một tiến trình. Hệ thống phân tán cần bảo đảm thứ tự ghi, tính bền vững, retry và phục hồi filter; nếu không xác nhận được filter đã theo kịp exact store, hãy tra exact store trực tiếp.

## 16. Chuẩn hóa khóa phải giống nhau ở cả hai cấu trúc

Giả sử ứng dụng coi email không phân biệt chữ hoa/chữ thường. Khi đó hai dạng Alice@example.com và alice@example.com có thể được xem là cùng một khóa. Bộ lọc và exact set phải dùng cùng quy tắc canonicalization trước khi hash hoặc so sánh.

Ví dụ:

~~~python
def canonical_email(value):
    return value.strip().casefold().encode("utf-8")


key = canonical_email(" Alice@Example.com ")
bloom.add(key)
exact.add(key)
~~~

Không áp dụng casefold hoặc trim nếu nghiệp vụ coi các chuỗi đó khác nhau. Với dữ liệu Unicode, cần quy định thêm chuẩn hóa Unicode (ví dụ NFC) nếu các biểu diễn code point khác nhau phải được coi là cùng một khóa.

Nếu Bloom nhận byte thô còn exact set nhận chuỗi đã chuẩn hóa, một khóa đã tồn tại có thể tạo hash khác và filter trả âm tính. Đây là lỗi tích hợp, không phải xác suất false negative vốn có của Bloom Filter.

## 17. Hash set chính xác vẫn có giới hạn hiệu năng

Exact set chính xác về kết quả, nhưng không có nghĩa mọi thao tác luôn O(1):

- Hash set thường có O(1) kỳ vọng cho thêm, tìm và xóa.
- Va chạm hash nhiều có thể làm thao tác chậm hơn.
- Bộ nhớ lưu khóa và metadata có thể lớn hơn dữ liệu bit của Bloom nhiều lần.
- Nếu cần thứ tự sắp xếp, range query hoặc prefix lookup, có thể cần ordered set, B-tree hoặc trie thay vì hash set.

Độ chính xác là thuộc tính ngữ nghĩa; Big-O là thuộc tính hiệu năng. Không nên đánh đồng “chính xác” với “luôn nhanh” hoặc “xác suất” với “luôn chậm”.

## 18. Bảng quyết định theo workload

| Workload | Lựa chọn phù hợp |
| --- | --- |
| Tập nhỏ, cần membership chính xác và xóa thường xuyên | Exact hash set |
| Tập rất lớn, chủ yếu thêm và cần lọc âm tính nhanh | Bloom Filter |
| Tập lớn, cần xóa phần tử đã biết và chấp nhận fingerprint | Cuckoo Filter hoặc Counting Bloom Filter |
| Tập tĩnh, kiểm tra membership nhiều, muốn fingerprint gọn | XOR Filter |
| Cần liệt kê khóa hoặc lấy value theo key | Exact set/map hoặc database |
| False positive có thể chấp nhận nhưng false negative không thể chấp nhận | Bloom Filter chỉ thêm, đồng bộ đầy đủ |
| Dương tính phải được xác nhận trước hành động quan trọng | Filter + exact store |

Ví dụ: bộ lọc trước SSTable giúp tránh đọc file khi chắc chắn khóa không có; khi filter trả dương tính, hệ thống vẫn đọc index/block thật để xác nhận. Trong hệ thống thanh toán hoặc quyền truy cập, không dùng một kết quả dương tính xác suất làm bằng chứng duy nhất để cấp quyền hoặc ghi nhận giao dịch.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Coi “possibly present” là “definitely present” | False positive thành lỗi nghiệp vụ | Xác minh bằng exact store |
| Nghĩ hash collision trong hash set tạo false positive | Hiểu sai semantics của hash set | Nhớ rằng equality phân biệt khóa |
| Tin kết quả âm khi filter bị thiếu cập nhật | Bỏ sót khóa có trong kho chính xác | Duy trì E là tập con của F hoặc bypass filter |
| Dùng cách chuẩn hóa khác nhau | Cùng khóa có hash khác giữa filter và exact set | Dùng một hàm canonicalization chung |
| Dùng Bloom chuẩn rồi clear bit để xóa | Tạo false negative cho khóa khác | Rebuild hoặc chọn filter hỗ trợ xóa |
| Vượt capacity dự kiến | False-positive rate tăng | Theo dõi tải và mở rộng/rebuild |
| Dùng filter để liệt kê khóa | Không thể khôi phục khóa gốc | Dùng exact store |
| Cho rằng exact set luôn O(1) worst case | Ước lượng hiệu năng sai | Phân biệt expected và worst case |
| Coi Counting/Cuckoo Filter là chính xác | Va chạm counter/fingerprint vẫn có thể gây sai | Xác nhận thao tác xóa và kết quả dương tính |
| Không kiểm tra độ trễ đồng bộ | Filter có thể trả âm cho khóa mới | Dùng watermark, outbox hoặc fallback |

Các kiểm thử quan trọng:

- Mọi khóa trong exact store đều phải cho filter kết quả dương tính.
- Khóa không có có thể cho false positive; pipeline vẫn phải trả kết quả chính xác sau bước xác minh.
- Xóa khóa khỏi exact store nhưng để dấu vết trong Bloom chỉ được tạo thêm false positive, không được làm hỏng khóa khác.
- Mô phỏng lỗi cập nhật filter và xác nhận read path chuyển sang exact lookup.
- Kiểm tra cùng một khóa qua mọi đường canonicalization.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Trước khi chọn cấu trúc membership:

1. **Xác định hợp đồng kết quả:** cần chính xác tuyệt đối hay chấp nhận false positive?
2. **Xác định loại lỗi được phép:** false positive có thể xử lý bằng lookup bổ sung không; false negative có được phép không?
3. **Xác định thao tác:** chỉ add/query hay cần delete, enumerate và retrieve value?
4. **Ước lượng quy mô:** số khóa, kích thước khóa, bộ nhớ và false-positive target.
5. **Chọn bộ lọc:** Bloom cho add/query; Cuckoo hoặc Counting Bloom nếu cần xóa; XOR cho tập tĩnh phù hợp.
6. **Chọn exact store:** hash set, ordered set, trie hoặc database theo nhu cầu truy xuất.
7. **Thiết kế đường đọc:** filter âm chỉ được bỏ qua exact lookup khi filter là superset của dữ liệu chính xác; filter dương phải xác minh nếu cần kết quả exact.
8. **Thiết kế đường ghi:** bảo đảm cập nhật filter không bị tụt sau exact store; dùng transaction/outbox, watermark hoặc fallback.
9. **Chuẩn hóa khóa:** cùng encoding và canonicalization ở mọi đường thêm/tra cứu.
10. **Đo thực tế:** theo dõi false-positive rate, số lần exact lookup được tránh, bộ nhớ và độ trễ.

### Câu hỏi tự kiểm tra

1. Bộ lọc xác suất trả về hai loại kết quả nào?
2. Vì sao kết quả dương tính của Bloom Filter chưa chứng minh khóa tồn tại?
3. Exact hash set dùng equality để xử lý hash collision như thế nào?
4. False positive và false negative khác nhau ra sao?
5. Vì sao Bloom Filter chỉ thêm không có false negative nếu cập nhật đúng?
6. Cuckoo Filter lưu fingerprint ở đâu và hỗ trợ xóa bằng cách nào?
7. XOR Filter thường phù hợp với tập dữ liệu nào?
8. Vì sao bộ lọc xác suất không thể liệt kê các khóa gốc?
9. Khi nào một hash set là lựa chọn đơn giản và đúng đắn hơn Bloom Filter?
10. Điều kiện E là tập con của F có ý nghĩa gì trong pipeline filter + exact store?
11. Vì sao filter bị thiếu cập nhật nguy hiểm hơn filter có dấu vết thừa?
12. Làm thế nào false positive chỉ làm tăng số lần đọc exact store mà không làm sai kết quả cuối?
13. Vì sao hai cấu trúc phải dùng cùng quy tắc canonicalization?
14. Khi nào nên bypass filter và tra exact store trực tiếp?
15. Nếu cần vừa tiết kiệm bộ nhớ vừa trả membership chính xác, có thể kết hợp những cấu trúc nào?

**Ghi nhớ:** bộ lọc xác suất lưu dấu vết nhỏ của khóa và có thể trả false positive; exact set lưu khóa và xác nhận bằng equality. Hash collision trong hash set không làm kết quả sai vì khóa gốc vẫn được so sánh. Một pipeline an toàn dùng filter để bỏ qua những khóa chắc chắn không có, rồi xác minh mọi kết quả có thể có bằng exact store. Điều kiện quan trọng là mọi khóa trong exact store phải đã được đưa vào filter; khi không chắc điều đó, hãy bỏ qua filter và tra nguồn chính xác.
