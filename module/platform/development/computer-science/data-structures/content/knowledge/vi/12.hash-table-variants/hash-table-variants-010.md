# Phân biệt băm phục vụ tra cứu với băm mật mã

Khi dùng một dictionary, chương trình có thể tìm một giá trị theo khóa rất nhanh nhờ **hàm băm phục vụ tra cứu (hash for lookup)**. Khi tải một tệp, ta lại thường thấy chuỗi dài như **SHA-256 digest** để đối chiếu nội dung. Cả hai cùng được gọi là “hash”, cùng biến dữ liệu thành một biểu diễn có kích thước hữu hạn, nhưng **chúng giải quyết hai bài toán khác nhau và không thể thay thế tùy tiện**.

Hàm băm cho bảng băm chủ yếu giúp phân tán khóa vào các vị trí lưu trữ để tra cứu hiệu quả; **va chạm được cho phép** và cấu trúc phải xử lý chúng. Hàm băm mật mã được thiết kế để một số kiểu tấn công nhằm tìm tiền ảnh hoặc tạo va chạm trở nên khó về mặt tính toán. Tuy vậy, **digest không phải mã hóa, không tự chứng minh người gửi và không thể bảo đảm tuyệt đối không va chạm**.

Bài thuộc chương **Biến thể bảng băm** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng cấu trúc dữ liệu qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Chủ đề ở đây là làm rõ **mục tiêu, bảo đảm, chi phí và giới hạn sử dụng** của hai họ kỹ thuật băm, đồng thời liên hệ với hash map, hash set và các tình huống về tính toàn vẹn dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hash value**, **bucket/slot**, **khóa**, **digest** và **phép so sánh bằng nhau**.
2. Giải thích vì sao hash table có thể tra cứu O(1) kỳ vọng nhưng vẫn phải xử lý **collision**, **load factor**, **rehash** và **chi phí băm khóa dài**.
3. Nêu ba mục tiêu thường dùng khi đánh giá băm mật mã: **kháng tiền ảnh**, **kháng tiền ảnh thứ hai** và **kháng va chạm**.
4. Biết ý nghĩa và giới hạn của **SHA-256**, **HMAC**, **chữ ký số** và **hàm dẫn xuất khóa mật khẩu**; không dùng một kỹ thuật thay cho tất cả.
5. Phân tích vì sao một digest ổn định có ích cho so sánh nội dung, còn `hash()` của Python không phải ID bền vững để ghi vào cơ sở dữ liệu.
6. Phân biệt **một digest có giá trị giống nhau** với **hai thông điệp chắc chắn giống nhau**, cũng như giữa **phát hiện thay đổi ngẫu nhiên** và **chống giả mạo có chủ đích**.
7. Đánh giá chi phí tính hash theo độ dài dữ liệu và chi phí của bảng băm theo số khóa, hệ số tải và mức độ va chạm.
8. Chọn được công cụ phù hợp cho dictionary, set, cache, checksum, truyền thông có xác thực và lưu mật khẩu.

## 2. “Hash” là từ chung cho nhiều mục tiêu

Về mặt khái niệm, một hàm băm biến đầu vào từ một miền dữ liệu rất lớn thành một giá trị có số khả năng hữu hạn:

\[
h:X\rightarrow H.
\]

Nếu \(|X|>|H|\), **nguyên lý Dirichlet (pigeonhole principle)** cho biết phải có ít nhất hai đầu vào khác nhau cùng giá trị băm. Vì thế, **không có hàm băm độ dài đầu ra cố định nào bảo đảm phân biệt mọi chuỗi có độ dài bất kỳ**.

Các ứng dụng thường gặp:

| Nơi dùng | Đầu vào | Kết quả | Mục tiêu chính |
| --- | --- | --- | --- |
| Hash table / hash map | Khóa | Số hash hoặc bit dùng trong thuật toán tìm slot | Tra đúng khóa và giảm số lần so sánh |
| Hash set | Phần tử | Hash phục vụ tìm vị trí | Kiểm tra thành viên hiệu quả |
| Checksum/CRC | Byte dữ liệu | Mã kiểm tra ngắn | Phát hiện lỗi truyền/lưu trữ không có đối thủ chủ động |
| Cryptographic hash | Dữ liệu byte | Digest cố định, ví dụ 256 bit | Khó tạo tiền ảnh/va chạm theo mục tiêu bảo mật |
| HMAC | Khóa bí mật + thông điệp | Mã xác thực (tag) | Phát hiện sửa đổi và xác thực bên biết khóa |
| KDF mật khẩu | Mật khẩu + salt + tham số | Giá trị xác minh/khóa dẫn xuất | Làm đoán mật khẩu tốn tài nguyên hơn |
| Chữ ký số | Khóa ký bí mật + thông điệp (thường băm bên trong) | Chữ ký | Xác minh bằng khóa công khai theo thuật toán chữ ký |

Cùng là “hàm băm” nhưng **mã kiểm tra lỗi, hash phục vụ indexing, hash mật mã và MAC không cùng đặc tả an toàn**. Việc chọn sai loại có thể khiến chương trình vẫn chạy và cho kết quả dễ nhìn, nhưng không đáp ứng được yêu cầu về tính đúng đắn hoặc bảo mật.

## 3. Băm phục vụ tra cứu: mục tiêu và bất biến

### 3.1. Hash table phải lưu được hai khóa có hash trùng

Giả sử dictionary lưu:

~~~text
"An"    -> 8
"Bình"  -> 9
"Chi"   -> 7
~~~

Khi tra `"Bình"`, một hash table có thể thực hiện:

1. Tính `h = hash("Bình")`.
2. Từ hash và kích thước/cấu trúc bảng, xác định một ô hoặc chuỗi ô cần kiểm tra.
3. Nếu gặp khóa ứng viên, so sánh **khóa thực** để xác định có đúng `"Bình"` không.
4. Nếu bằng nhau, trả 9; nếu không, tiếp tục phương án xử lý va chạm hoặc kết luận không tìm thấy.

~~~text
khóa ──hash──> h ──chọn vị trí/dò ô──> (khóa ứng viên, giá trị)
                                       |
                                       +── kiểm tra equality
                                       |
                                       +── khớp? trả giá trị
~~~

**Bất biến của map:** với mỗi khóa logic đang tồn tại, có đúng một giá trị được gắn với nó theo quan hệ bằng nhau của khóa. Hai khóa khác nhau **có thể** cùng hash và vẫn phải được phân biệt đúng.

### 3.2. Ví dụ va chạm trong hàm băm đồ chơi

Hàm sau cộng mã ký tự và lấy modulo 8. Nó đủ để minh họa va chạm nhưng **không dùng cho dữ liệu sản xuất hoặc mục đích bảo mật**:

~~~python
def toy_hash(text):
    return sum(ord(ch) for ch in text) % 8


assert toy_hash("ab") == toy_hash("ba")
assert "ab" != "ba"
~~~

Hai chuỗi khác nhau có tổng mã ký tự như nhau. Nếu một lập trình viên chỉ lưu:

~~~python
# Sai: dùng hash value làm khóa duy nhất, mất khả năng phân biệt!
bad_table = {}
bad_table[toy_hash("ab")] = "first"
bad_table[toy_hash("ba")] = "second"

assert len(bad_table) == 1
assert bad_table[toy_hash("ab")] == "second"
~~~

thì dữ liệu `"first"` bị ghi đè. **Đây là lỗi thiết kế cấu trúc**, không phải “trường hợp hiếm có thể bỏ qua”.

Một hash table đúng phải giữ khóa thực và có cách giải quyết va chạm như:

- **Separate chaining:** mỗi bucket chứa các mục ứng viên có thể cùng hash/slot.
- **Open addressing:** khi một slot đang dùng, dò các slot theo quy tắc được thiết kế.
- **Biến thể khác:** robin-hood hashing, cuckoo hashing, hoặc cơ chế kết hợp/điều chỉnh bảng.

Mọi phương án cần giữ **đúng đắn của ánh xạ** ngay khi có collision. Cách Python `dict` chọn vị trí nội bộ không được mô tả chính xác bằng hàm `hash(key) % capacity` đơn giản.

### 3.3. Hợp đồng hash/equality

Nếu hai khóa được coi là bằng nhau, hash phải nhất quán:

\[
a=b\;\Longrightarrow\; h(a)=h(b).
\]

Chiều ngược lại **không đúng**. Không được lấy `h(a)==h(b)` làm kết luận hai khóa bằng nhau.

Trong Python, một đối tượng dùng làm khóa `dict` hoặc phần tử `set` phải **hashable**. Các thuộc tính tham gia `__hash__` và `__eq__` phải ổn định trong suốt thời gian đối tượng nằm trong bảng. Với khóa phức tạp hoặc mutable, thay đổi nội dung tham gia hash sau khi chèn có thể làm phép tra cứu không còn hoạt động đúng.

~~~python
# Tuple các giá trị hashable là khóa hợp lệ.
grades = {("DS-101", "vi", 3): 95}

assert grades[("DS-101", "vi", 3)] == 95

# List mutable không hashable:
# wrong = {["DS-101", "vi"]: 95}  # TypeError
~~~

Trong hash table, tính đúng đắn đến từ **hash nhất quán + equality đúng + cơ chế xử lý collision**, không đến từ yêu cầu “mỗi khóa phải có một hash duy nhất”.

## 4. Tốc độ của hash table và những giả định đi kèm

### 4.1. O(1) kỳ vọng không có nghĩa mọi thứ đều O(1)

Với N khóa, một hash table thường đạt:

- Tra khóa: **O(1) kỳ vọng** nếu hash phân bố tốt, hệ số tải hợp lý và chi phí hash/equality được coi là nhỏ.
- Chèn: **O(1) kỳ vọng hoặc khấu hao** trong điều kiện tương tự; khi mở rộng bảng có thể tốn O(N) cho một đợt.
- Trường hợp xấu nhất: có thể phải kiểm tra rất nhiều khóa do va chạm hoặc điều kiện triển khai đặc biệt, **O(N)** bước dò/so sánh.

Gọi m là độ dài khóa chuỗi. Nếu cần tính hash từ đầu trên cả m đơn vị, chi phí băm riêng phần ấy có thể **O(m)**. Khi đó:

\[
T_{\text{lookup}} =
T_{\text{hash-key}} +
T_{\text{probe}} +
T_{\text{equality}}.
\]

Với bảng phân bố tốt nhưng khóa chuỗi **mới, dài m**, tổng tra cứu thường cần ít nhất công việc đọc khóa tương ứng, không thể mặc nhiên gọi là O(1) theo m.

### 4.2. Load factor và tái băm

Nếu bảng có N phần tử trên M ô lưu trữ hữu hiệu, **load factor** thường được ký hiệu:

\[
\alpha = \frac{N}{M}.
\]

Khi bảng quá đầy, các thuật toán probing dễ phải thử nhiều vị trí hơn. Nhiều triển khai tăng dung lượng và **phân phối lại các mục** khi vượt ngưỡng phù hợp. Một lần mở rộng có thể O(N), nhưng trên một chuỗi thao tác, chính sách tăng dung lượng theo tỷ lệ thường hỗ trợ phân tích **khấu hao**.

Ở đây có hai chiều chi phí riêng:

1. **Tính hash của khóa và so sánh khóa**: phụ thuộc kích thước/loại khóa, có thể có hash cache.
2. **Bố trí, dò, collision và resize của bảng**: phụ thuộc N, M, phân bố hash và thuật toán cài đặt.

Không đánh đồng chi phí của một thuật toán băm mật mã với chi phí của toàn bộ hash table.

### 4.3. Băm phục vụ tra cứu có thể ưu tiên những điều gì?

Hàm băm cho hash table thường được chọn theo các tiêu chí:

- **Nhất quán với equality**.
- **Phân bố khóa tốt** trên tập đầu vào dự kiến.
- **Tốc độ và chi phí CPU** phù hợp với loại khóa.
- **Khả năng chống đầu vào đối kháng**, nếu khóa do người dùng bên ngoài kiểm soát.
- Phù hợp với thuật toán xử lý collision và chính sách quản lý bộ nhớ.

Một hash nhanh với phân bố kém có thể làm bảng chậm; một hash mật mã rất mạnh nhưng quá tốn CPU cũng chưa chắc là lựa chọn hợp lý cho mọi lần tra.

## 5. Băm mật mã: những tính chất bảo mật mong muốn

Một **cryptographic hash function** như SHA-256 nhận dữ liệu đầu vào và tạo digest có độ dài xác định. Với SHA-256, đầu ra dài **256 bit = 32 byte**.

Các tính chất thường được phân tích:

### 5.1. Kháng tiền ảnh (preimage resistance)

Với một digest y đã cho, khó tìm một thông điệp x bất kỳ sao cho:

\[
H(x)=y.
\]

Đây là bài toán “biết hash, tìm một đầu vào phù hợp”. Với một hàm băm lý tưởng có đầu ra b bit, tấn công thử ngẫu nhiên cần khoảng **2^b lần thử** ở mức độ lớn để tìm tiền ảnh, trong những giả định thích hợp. Không nên xem đây là lời hứa tuyệt đối cho mọi thông điệp thực tế: mật khẩu yếu có miền đầu vào rất nhỏ và có thể bị đoán theo từ điển.

### 5.2. Kháng tiền ảnh thứ hai (second-preimage resistance)

Cho **một thông điệp x đã biết**, khó tìm một thông điệp khác `x' != x` sao cho:

\[
H(x')=H(x).
\]

Điều này khác với tìm *bất kỳ hai thông điệp nào* va chạm. Trong lý tưởng, mức công việc tổng quát cho đầu ra b bit thường có cỡ **2^b**, nhưng mức an toàn thực tế phụ thuộc cấu trúc thuật toán, độ dài thông điệp và mô hình tấn công.

### 5.3. Kháng va chạm (collision resistance)

Khó tìm **bất kỳ cặp thông điệp khác nhau** `x != y` sao cho:

\[
H(x)=H(y).
\]

Với một hàm băm lý tưởng b bit, tìm **một cặp va chạm bất kỳ** bằng birthday attack thường cần khoảng **2^(b/2) lần thử**.

Cần phân biệt rõ ba nhiệm vụ:

| Nhiệm vụ | Đầu vào cho sẵn | Kẻ tấn công cần tìm |
| --- | --- | --- |
| Preimage | Một digest y | Bất kỳ x thỏa `H(x)=y` |
| Second preimage | Một thông điệp x | `x'` khác x nhưng cùng digest |
| Collision | Không buộc thông điệp cố định | Bất kỳ x và y khác nhau cùng digest |

Một hàm băm có đầu ra cố định **chắc chắn có va chạm** trên miền thông điệp đủ lớn. “Collision resistant” có nghĩa **khó tìm va chạm khả thi về tính toán**, không phải **không tồn tại va chạm**.

### 5.4. Hiệu ứng thác đổ (avalanche effect)

Một tính chất thiết kế và phép thử hay gặp là thay đổi nhỏ ở đầu vào thường làm nhiều bit ở đầu ra thay đổi. Đây là **hiệu ứng thác đổ**; nó hữu ích, nhưng **chỉ quan sát hai digest trông rất khác nhau không đủ chứng minh hàm băm an toàn về mật mã**.

Một hàm băm đồ chơi có thể dễ tạo ra kết quả khác hẳn cho vài đầu vào, nhưng vẫn lộ cấu trúc tuyến tính hoặc cho phép tạo collision theo cách có chủ đích.

## 6. Minh họa SHA-256 trong Python

Python cung cấp thư viện chuẩn `hashlib` để tính một số hàm băm mật mã:

~~~python
import hashlib

message = "Bài học về bảng băm".encode("utf-8")

digest_bytes = hashlib.sha256(message).digest()
digest_hex = hashlib.sha256(message).hexdigest()

assert len(digest_bytes) == 32       # 256 bit.
assert len(digest_hex) == 64         # 64 ký tự hex.
assert digest_bytes.hex() == digest_hex
~~~

Phân biệt:

- `digest()` trả **32 byte nhị phân**.
- `hexdigest()` trả **64 ký tự hex** biểu diễn cùng 32 byte đó.
- 64 ký tự hex **không** có nghĩa digest mạnh 512 bit.
- SHA-256 nhận **byte**, vì vậy chuỗi Unicode cần mã hóa theo quy ước như UTF-8.

### 6.1. Tính xác định

~~~python
import hashlib

data = b"course:DS-101"
a = hashlib.sha256(data).digest()
b = hashlib.sha256(data).digest()

assert a == b
~~~

Với cùng dãy byte và cùng thuật toán, SHA-256 cho cùng digest. Đây là điểm khác với việc dùng trực tiếp `hash("...")` của Python như một ID bền vững: một số hash nội bộ Python được **randomize giữa các tiến trình**.

### 6.2. Sửa một byte và quan sát kết quả

~~~python
import hashlib

original = hashlib.sha256(b"lesson-100").digest()
modified = hashlib.sha256(b"lesson-101").digest()

assert original != modified
~~~

Đây là một quan sát trên hai đầu vào cụ thể; nó **không chứng minh** mọi cặp đầu vào khác nhau cho digest khác nhau. Một hàm băm đầu ra hữu hạn không thể có tính chất đó trên miền thông điệp vô hạn.

### 6.3. Hash theo từng đoạn, không cần giữ toàn bộ tệp trong RAM

~~~python
import hashlib

payload = b"ABCDEF"

one_shot = hashlib.sha256(payload).digest()

hasher = hashlib.sha256()
hasher.update(b"AB")
hasher.update(b"CD")
hasher.update(b"EF")
streamed = hasher.digest()

assert one_shot == streamed
~~~

Các lời gọi `update` nối **dữ liệu đầu vào theo thứ tự** vào trạng thái băm. Đây không phải thao tác `hash(digest_of_part_1 + digest_of_part_2)`; kết hợp digest riêng lẻ không tương đương tự động với băm của toàn bộ byte nối lại.

Với tệp lớn, có thể đọc từng khối byte rồi gọi `update(chunk)`; bộ nhớ dùng để đọc có thể được giới hạn theo kích thước khối. Tổng công việc băm vẫn tỷ lệ với tổng số byte dữ liệu đã xử lý.

## 7. So sánh trực diện hai họ băm

| Tiêu chí | Hash phục vụ bảng tra cứu | Hash mật mã (ví dụ SHA-256) |
| --- | --- | --- |
| Mục tiêu chính | Phân phối khóa để tra/chèn/xóa hiệu quả | Tạo digest với tính chất kháng tấn công đã định nghĩa |
| Đầu vào | Khóa kiểu số, chuỗi, tuple, đối tượng hashable... | Dữ liệu byte, có thể mã hóa từ văn bản |
| Đầu ra | Hash value dùng cho cơ chế chọn vị trí | Digest có độ dài thuật toán xác định |
| Collision có thể xảy ra? | **Có**, và bảng phải xử lý | **Có về mặt toán học**, thiết kế để khó tìm cặp va chạm |
| Cần kiểm tra equality của khóa? | **Có** để phân biệt khóa có hash trùng | Khi dùng digest để suy ra dữ liệu giống nhau, có thể phải so nội dung nếu cần chắc chắn tuyệt đối |
| Kháng tiền ảnh/va chạm có chủ đích? | Không phải yêu cầu chung cho mọi hash table hash | Là mục tiêu thiết kế quan trọng |
| Có cần khóa bí mật? | Không nhất thiết; một số hash table dùng hàm có khóa để chống collision DoS | SHA-256 thường **không cần khóa**; HMAC là cấu trúc khác có khóa bí mật |
| Ổn định qua tiến trình? | Không nên giả định với `hash(str)` của Python | SHA-256 trên cùng byte có kết quả xác định |
| Hiệu năng | Có thể tối ưu rất mạnh cho khóa nhỏ/cố định | Thường phải đọc toàn bộ dữ liệu; có chi phí an toàn riêng |
| Dùng như ID lâu dài? | **Không** nên dùng `hash()` của runtime làm ID | Digest ổn định có thể dùng trong thiết kế nhận dạng nội dung, nhưng phải chấp nhận/xử lý rủi ro va chạm |
| Chứng minh ai tạo thông điệp? | Không | **SHA-256 đơn thuần cũng không**; cần HMAC hoặc chữ ký số |

Đặc biệt, **hash mật mã không tự tạo ra một hash table**. SHA-256 sinh digest; muốn tra cứu vẫn phải có cấu trúc ánh xạ từ khóa/digest đến giá trị, cơ chế collision, lưu trữ và tra equality thích hợp.

## 8. Hash table có nên dùng SHA-256 để băm mọi khóa?

Câu trả lời thông thường: **không tự động cần**. Sử dụng SHA-256 trong một hash table không làm mọi thao tác O(1) tuyệt đối hoặc loại bỏ va chạm.

Giả sử một bảng có 8 bucket và ta chọn vị trí bằng:

\[
\mathrm{bucket}(x) =
\mathrm{int}(\mathrm{SHA256}(x)) \bmod 8.
\]

Bất kể SHA-256 có 256 bit đầu ra, **chỉ còn 8 khả năng bucket**. Chỉ cần hơn 8 khóa khác nhau, một số khóa chắc chắn rơi chung bucket. Hash table vẫn phải so sánh khóa thực và xử lý collision.

Ví dụ minh họa cách rút bucket từ digest:

~~~python
import hashlib


def demo_bucket(data, capacity):
    if capacity <= 0:
        raise ValueError("capacity phải dương")

    digest = hashlib.sha256(data).digest()
    number = int.from_bytes(digest, "big")
    return number % capacity


for key in [b"An", b"Binh", b"Chi"]:
    slot = demo_bucket(key, 8)
    assert 0 <= slot < 8
~~~

Đoạn này chỉ mô tả **một cách phân bucket**, không phải hướng dẫn tự xây hash table sản xuất. Các vấn đề cần cân nhắc:

- Băm mật mã đầy đủ có thể tốn nhiều CPU hơn một hash được thiết kế tối ưu cho bảng.
- Nếu khóa dài m byte, SHA-256 phải xử lý m byte, nên chi phí theo m vẫn hiện diện.
- Bảng có M slot **vẫn có collision**, vì digest cuối cùng bị ánh xạ xuống M vị trí.
- Không phải mọi input cần mức chống tấn công của SHA-256; tiêu chí lựa chọn nên căn cứ vào mô hình đe dọa.
- Một số hash table dùng **hàm có khóa (keyed hashing)** để kẻ tấn công khó tạo hàng loạt khóa va chạm, không nhất thiết cần SHA-256 của toàn bộ dữ liệu.

Việc ghép một thuật toán băm rất mạnh với một bảng được thiết kế kém cũng không tự sửa được lỗi về equality, load factor, resize, bộ nhớ hay xử lý khóa dài.

## 9. Va chạm của bảng và va chạm mật mã khác nhau thế nào?

### 9.1. Collision trong hash table là vấn đề thiết kế bình thường

Nếu có 100 khóa nhưng chỉ 16 bucket, nhiều khóa **phải** cùng bucket. Bảng được thiết kế để tìm đúng khóa **bất chấp** tình huống ấy.

~~~text
bucket 0:  ("An", 8) -> ("Chi", 7)
bucket 1:  ("Bình", 9)
bucket 2:  ...
...
~~~

Trong chaining, một bucket có thể có nhiều mục; trong open addressing, các khóa có thể được đặt vào các slot khác theo chuỗi dò. Chất lượng phân bố hash ảnh hưởng số lần kiểm tra và thời gian, nhưng collision **không đồng nghĩa dữ liệu bị làm giả**.

### 9.2. Collision của digest có ý nghĩa bảo mật

Trong một hệ thống tin vào `H(file)` để xác nhận nội dung, nếu kẻ tấn công tìm được **hai tệp khác nhau cùng digest**, họ có thể cố lợi dụng cơ chế so sánh digest. Vì vậy, **kháng va chạm mật mã** là mục tiêu quan trọng với hệ thống có đối thủ chủ động.

Tuy nhiên, để chống thay thế **một tệp cụ thể đã được cố định**, khả năng **kháng tiền ảnh thứ hai** cũng liên quan. Cần phân tích đúng kịch bản: ai chọn tệp ban đầu, ai chọn tệp thay thế, và digest nào được tin cậy.

### 9.3. Birthday bound và số bit digest

Với một hàm lý tưởng có b bit đầu ra, nếu lấy q thông điệp độc lập tương đối ngẫu nhiên và q còn nhỏ so với số giá trị hash khả dĩ, xác suất ít nhất một collision xấp xỉ:

\[
P_{\mathrm{collision}}\approx
1-\exp\left(-\frac{q(q-1)}{2^{b+1}}\right).
\]

Mốc xác suất collision trở nên đáng kể có bậc:

\[
q\approx 2^{b/2}.
\]

Ví dụ ở cấp độ lý tưởng:

- Digest **64 bit**: mốc birthday vào cỡ \(2^{32}\) mẫu, không phải \(2^{64}\).
- Digest **256 bit**: mốc birthday vào cỡ \(2^{128}\) mẫu; mức công việc khổng lồ trong mô hình tổng quát hiện đại.
- Việc **cắt ngắn** SHA-256 xuống 64 bit làm mức kháng collision tổng quát của phần digest 64-bit chỉ còn quanh \(2^{32}\) thử, dù thuật toán gốc có 256 bit đầu ra.

Các con số là **ước lượng lý thuyết** cho phân bố gần đều, không phải cam kết tuyệt đối cho mọi hệ thống và không tính các điểm yếu thuật toán có thể được phát hiện. Không nên chọn độ dài digest chỉ dựa trên việc “tệp chưa nhiều” mà bỏ qua tuổi thọ hệ thống và mô hình đối thủ.

## 10. Hash SHA-256 không phải mã hóa

Hash và encryption khác nhau ở mục tiêu và giao diện:

- **Hash:** từ dữ liệu tạo digest; không có thao tác giải mã chuẩn để lấy lại thông điệp gốc từ digest. Nhưng với đầu vào dễ đoán, kẻ tấn công có thể **thử các ứng viên** rồi băm để dò ra thông điệp.
- **Mã hóa:** biến plaintext thành ciphertext dưới một khóa; người có khóa giải mã thích hợp có thể khôi phục plaintext.
- **MAC/HMAC:** dùng khóa bí mật để xác thực thông điệp và phát hiện sửa đổi bởi bên không biết khóa.
- **Chữ ký số:** sử dụng khóa bí mật để ký và khóa công khai để kiểm tra chữ ký.

Một chuỗi hash dài trông “bí hiểm” **không phải bằng chứng rằng nội dung đã được giữ bí mật**. Băm `"123456"` bằng SHA-256 vẫn cho phép kẻ tấn công đoán chuỗi yếu ấy bằng thử từ điển.

Vì thế, một hệ thống cần **bảo mật nội dung có thể khôi phục** phải sử dụng phương án mã hóa phù hợp, không thay bằng digest. Một hệ thống cần **xác thực người gửi** phải dùng MAC hoặc chữ ký số phù hợp, không chỉ so SHA-256 do người gửi tự cung cấp.

## 11. Kiểm tra toàn vẹn: digest có đáng tin không?

### 11.1. Đối chiếu nội dung với digest đã được tin cậy

Giả sử một nhà phát hành công bố digest SHA-256 qua **kênh đáng tin cậy**. Sau khi tải tệp, người nhận có thể băm byte tệp và so với digest chuẩn. Nếu khác nhau, dữ liệu không khớp. Nếu giống nhau, xác suất thay đổi ngẫu nhiên không bị phát hiện có thể rất nhỏ, và khả năng chống giả mạo phụ thuộc vào tính an toàn của thuật toán và độ tin cậy của digest gốc.

Minh họa bằng byte trong bộ nhớ:

~~~python
import hashlib
import hmac

trusted_data = b"report-version-1"
trusted_digest = hashlib.sha256(trusted_data).digest()

downloaded = b"report-version-1"
actual_digest = hashlib.sha256(downloaded).digest()

assert hmac.compare_digest(actual_digest, trusted_digest)
~~~

`hmac.compare_digest` giúp so sánh byte theo cách giảm rò rỉ thời gian trong những điều kiện thích hợp. Nó **không khiến một digest không đáng tin trở thành đáng tin**; nguồn của `trusted_digest` mới là yếu tố then chốt.

### 11.2. Khi người gửi kiểm soát cả dữ liệu và digest

Nếu một kẻ tấn công thay được cả tệp lẫn dòng `sha256=...` đặt cạnh tệp, họ chỉ cần:

1. Thay tệp bằng nội dung giả.
2. Tính SHA-256 của nội dung giả.
3. Thay digest đi kèm bằng giá trị mới.

Bên nhận kiểm tra sẽ thấy digest khớp, nhưng **không có bằng chứng về nguồn gốc**. Băm mật mã đơn thuần giải quyết **đối chiếu tính nhất quán với một digest tham chiếu tin cậy**, không tự giải quyết **xác thực**.

Một checksum hoặc CRC cũng có thể phát hiện lỗi truyền ngẫu nhiên, nhưng thường không chống được việc kẻ tấn công cố ý thay dữ liệu rồi tính lại mã kiểm tra.

## 12. HMAC: khi cần kiểm tra tính toàn vẹn có khóa bí mật

**HMAC (Hash-based Message Authentication Code)** kết hợp một hàm băm mật mã với một **khóa bí mật chung**. Bên gửi và bên nhận biết cùng khóa, còn người không có khóa không dễ tạo tag hợp lệ cho một thông điệp tùy ý.

### 12.1. Ví dụ Python

~~~python
import hashlib
import hmac

# Chỉ là khóa demo trong bài học; ứng dụng thật phải quản lý secret an toàn.
demo_secret = b"demo-secret-do-not-use-in-production"
message = b"amount=100&currency=VND"

tag = hmac.new(demo_secret, message, hashlib.sha256).digest()

def verify(message_bytes, supplied_tag):
    expected = hmac.new(
        demo_secret, message_bytes, hashlib.sha256
    ).digest()
    return hmac.compare_digest(expected, supplied_tag)


assert verify(message, tag)
assert not verify(b"amount=900&currency=VND", tag)
~~~

**Điều kiện bảo mật:** khóa bí mật phải đủ mạnh, không bị lộ và được phân phối/quản lý an toàn. Ví dụ cố ý dùng một secret cố định trong bài học **không được sao chép thành secret của ứng dụng sản xuất**.

### 12.2. Vì sao không dùng H(key + message) một cách tùy tiện?

Một số cấu trúc hash phổ biến có đặc tính như **length extension** đối với cách sử dụng không đúng. Việc tự thiết kế MAC bằng `SHA256(secret + message)` có thể tạo ra lỗ hổng. HMAC là cấu trúc đã được thiết kế và phân tích để dùng hàm băm bên trong với một khóa bí mật, thay vì tự ghép chuỗi rồi hash.

Cũng cần mã hóa **các trường của thông điệp** không nhập nhằng. Ví dụ, nếu ký nhiều trường bằng cách nối `field1 + field2` không có ranh giới, hai bộ trường khác nhau có thể thành cùng một chuỗi byte **trước khi băm**, dù hàm SHA-256 không bị phá.

### 12.3. HMAC không giống chữ ký số

HMAC sử dụng **khóa chung**. Bất kỳ bên nào giữ khóa đều có khả năng tạo tag hợp lệ. Vì thế, HMAC phù hợp cho hai dịch vụ có secret chung hoặc một hệ thống tự xác thực dữ liệu, nhưng **không cho phép bên thứ ba xác minh công khai mà không có khả năng tạo tag**.

**Chữ ký số** dùng một khóa bí mật để ký và khóa công khai tương ứng để kiểm tra. Trong hệ thống phân phối phần mềm, tài liệu công khai hoặc giao thức nhiều bên, chữ ký số có thể phù hợp hơn HMAC khi cần người kiểm tra không nắm khóa ký.

## 13. Mật khẩu: vì sao SHA-256 đơn thuần chưa đủ?

Lưu `SHA256(password)` thay cho mật khẩu rõ **không phải thiết kế mật khẩu hiện đại phù hợp**. Các mật khẩu do con người chọn thường có **entropy thấp** và dễ đoán. Một hàm băm chung như SHA-256 được thiết kế rất nhanh; kẻ tấn công có cơ sở dữ liệu digest bị lộ có thể thử nhiều ứng viên mật khẩu với tốc độ cao.

Cách tiếp cận phù hợp hơn là **password hashing / password-based key derivation** với:

- **Salt ngẫu nhiên, riêng cho mỗi mật khẩu:** hạn chế tác dụng của bảng băm dựng sẵn và giảm khả năng nhận ra những người dùng có cùng mật khẩu.
- **Thuật toán chuyên dụng** như **Argon2id**, **scrypt** hoặc **bcrypt** theo yêu cầu hệ thống, cùng bộ tham số được đánh giá và cập nhật.
- **Chi phí tính toán/bộ nhớ có chủ đích:** làm thử mật khẩu hàng loạt khó khăn hơn.
- **Lưu metadata** gồm thuật toán, tham số, salt và giá trị xác minh để kiểm tra/di trú về sau.
- **Giới hạn thử đăng nhập và bảo vệ cơ sở dữ liệu**, không chỉ dựa vào hàm dẫn xuất khóa.

### 13.1. Ví dụ minh họa scrypt bằng thư viện chuẩn Python

~~~python
import hashlib
import hmac
import secrets

password = b"correct-horse-battery-staple"
salt = secrets.token_bytes(16)

# Các tham số chỉ để minh họa API; triển khai thật cần
# cân đối thời gian/bộ nhớ, chính sách hệ thống và định dạng lưu.
derived = hashlib.scrypt(
    password,
    salt=salt,
    n=2**14,
    r=8,
    p=1,
    dklen=32,
)

candidate = b"correct-horse-battery-staple"
candidate_derived = hashlib.scrypt(
    candidate,
    salt=salt,
    n=2**14,
    r=8,
    p=1,
    dklen=32,
)

assert hmac.compare_digest(derived, candidate_derived)
~~~

**Không lưu `password` rõ** trong ứng dụng. Cần lưu **salt, thuật toán, tham số và derived value**, sử dụng thư viện có cách mã hóa/versioning phù hợp. Ở ví dụ, mật khẩu được viết trực tiếp chỉ để minh họa phép tính, không phải mẫu quản lý thông tin nhạy cảm trong sản xuất.

Argon2id thường được khuyến nghị trong các thiết kế mật khẩu mới khi môi trường có thư viện duy trì tốt và cấu hình phù hợp. Không có một bộ tham số cố định lý tưởng cho mọi máy hoặc mọi mức rủi ro; ứng dụng cần đánh giá chi phí, tài nguyên, giới hạn tấn công và khả năng nâng cấp.

### 13.2. Salt khác khóa bí mật

**Salt không cần bí mật**; chức năng chính là tạo khác biệt giữa các lần băm cùng mật khẩu và chống tiền tính toán dùng chung. **Pepper** (nếu dùng) là một giá trị bí mật bổ sung được quản lý riêng; nó **không thay thế salt** hoặc thuật toán password hashing phù hợp.

Một hash mật mã nhanh **không biến mật khẩu yếu thành mạnh**. Bảo vệ mật khẩu cần cả thuật toán, salt, tham số, chính sách xác thực, giới hạn tốc độ và quản lý dữ liệu bí mật.

## 14. Khóa ngẫu nhiên trong hash table và tấn công gây va chạm

Có một vùng giao thoa thú vị: **hash phục vụ tra cứu vẫn có thể cần tính chất chống tấn công** khi khóa là dữ liệu không đáng tin từ bên ngoài.

Nếu server nhận hàng nghìn trường form hoặc key JSON do người dùng gửi, một kẻ tấn công biết chính xác hàm hash yếu có thể chọn nhiều khóa cùng bucket, khiến hash table phải kiểm tra rất nhiều ứng viên. Điều đó gây **hash-flooding/collision denial of service (DoS)**.

Các runtime có thể áp dụng:

- **Randomized hashing / hash seeding:** giá trị hash của một số kiểu khóa thay đổi giữa các tiến trình, khiến đối thủ khó dự đoán trước các nhóm va chạm.
- **Keyed hashing:** dùng khóa bí mật nội bộ của tiến trình cho thuật toán băm thiết kế phù hợp.
- **Giới hạn kích thước và số lượng khóa**, hệ số tải được kiểm soát, giới hạn thời gian và tài nguyên.
- **Cơ chế dự phòng/biến thể cấu trúc** khi các bucket quá bất thường.

Trong một số runtime, các hàm như **SipHash** được dùng như **hàm băm có khóa** với đặc tính chống dự đoán va chạm phù hợp cho hash table. Điều đó **không có nghĩa** giá trị `hash(s)` sinh ra nên được dùng làm **chữ ký, HMAC hoặc mã xác thực**. Giao diện, số bit đầu ra, khóa, mô hình đe dọa và bảo đảm API khác nhau.

Trong Python, hash của chuỗi/byte ở những bản triển khai thông dụng có **randomization giữa tiến trình**; không nên dùng `hash("message")` làm bằng chứng toàn vẹn hoặc định danh bền vững.

## 15. Hiệu năng: cả hai họ hash đều phải đọc dữ liệu

### 15.1. Đầu ra cố định không biến thời gian thành O(1)

Một digest SHA-256 luôn dài 32 byte dù dữ liệu là 1 KB hay 1 GB. Nhưng để digest phản ánh toàn bộ dữ liệu đầu vào, thuật toán phải xử lý **các khối byte** của thông điệp:

\[
T_{\mathrm{SHA256}}(m)=O(m)
\]

với m là số byte thông điệp, trong mô hình tính theo kích thước đầu vào và giả định số phép xử lý mỗi khối cố định.

Một hash cho chuỗi trong bảng cũng có thể tốn O(m) nếu chưa có hash cache, ngay cả khi giá trị trả ra chỉ là một số nguyên máy. Kết quả có kích thước cố định **khác** với chi phí đọc nội dung.

### 15.2. Chi phí tra hash table phụ thuộc N và khóa

Gọi:

- N: số mục đang lưu trong bảng.
- m: độ dài khóa đang băm.
- P: số ứng viên cần kiểm tra vì dò/collision.
- `C_eq`: chi phí so sánh một khóa ứng viên.

Một mô hình đơn giản:

\[
T_{\text{lookup}}=O(m + P\cdot C_{eq}).
\]

Nếu hash đã được cache theo đối tượng hoặc khóa cố định nhỏ, phần O(m) có thể giảm trong một số triển khai; nếu P tăng nhiều do collision, phần so sánh có thể chi phối. Nếu equality so sánh chuỗi dài gần giống nhau, `C_eq` cũng có thể phụ thuộc m.

**Không đồng nhất** một trong các phát biểu:

- O(1) **kỳ vọng của số lượt dò** trong hash table phân bố tốt.
- O(1) **khấu hao của chèn** qua các lần resize.
- O(m) **tính hash trên m byte chưa xử lý**.
- O(N) **trường hợp xấu nhất khi va chạm/tra nhiều khóa**.

### 15.3. Hash mật mã không miễn phí tính toán

Hash mật mã có các vòng biến đổi và các tính chất bảo mật mà hash đơn giản không cần; mức dùng CPU thực tế phụ thuộc thuật toán, kích thước dữ liệu, thư viện và phần cứng. Không nên dùng **tên thuật toán** để suy ra con số tốc độ cố định.

Có trường hợp SHA-256 được tối ưu phần cứng rất tốt, còn một hàm hash tự viết bằng Python chậm dù đơn giản về lý thuyết. Do đó, nếu hiệu năng là yếu tố quyết định, hãy dùng API chuẩn và **đo trên loại dữ liệu, runtime, phần cứng và tải thực tế**.

### 15.4. Giữ dữ liệu trong RAM hay xử lý luồng?

Một hasher mật mã có thể nhận dữ liệu theo từng phần bằng `update`, dùng trạng thái nội bộ kích thước giới hạn, không nhất thiết tải toàn bộ tệp vào RAM. Nhưng nếu ứng dụng còn cần **lưu trữ, truyền hoặc tra cứu byte gốc**, digest **không thay thế được nội dung**: mất tệp gốc rồi chỉ còn digest thì không thể khôi phục tệp.

Tương tự, một map từ `digest -> file_path` chỉ là một **chỉ mục**. Muốn xử lý đúng collision hoặc xác minh dữ liệu khi yêu cầu chắc chắn, chương trình có thể cần so byte gốc hoặc dùng chính sách kiểm chứng độc lập.

## 16. Biểu diễn dữ liệu chuẩn trước khi hash

Dù dùng hash cho tra cứu hay cho kiểm tra nội dung, các bên phải thống nhất **chính xác byte/khóa nào được băm**.

### 16.1. Unicode và encoding

Một ký tự nhìn giống nhau có thể có cách biểu diễn Unicode khác nhau:

~~~python
import hashlib
import unicodedata

a = "\u00e9"      # Một code point é.
b = "e\u0301"     # e + dấu kết hợp.

assert a != b
assert hashlib.sha256(a.encode("utf-8")).digest() != (
    hashlib.sha256(b.encode("utf-8")).digest()
)

normalized_a = unicodedata.normalize("NFC", a)
normalized_b = unicodedata.normalize("NFC", b)

assert normalized_a == normalized_b
assert hashlib.sha256(normalized_a.encode("utf-8")).digest() == (
    hashlib.sha256(normalized_b.encode("utf-8")).digest()
)
~~~

Đây là kết quả với hai thông điệp cụ thể và một quy tắc chuẩn hóa cụ thể. Không phải mọi hệ thống đều nên tự động NFC: nếu phải kiểm tra **byte chính xác của tệp**, việc chuẩn hóa thay đổi nội dung và làm digest khác. Cần xác định rõ yêu cầu là **so byte nguyên gốc** hay **so văn bản sau chuẩn hóa**.

### 16.2. Khóa tổ hợp và ranh giới trường

Khi tạo khóa từ hai trường, phép nối chuỗi không kèm ranh giới dễ nhập nhằng:

~~~python
assert "ab" + "c" == "a" + "bc"
assert ("ab", "c") != ("a", "bc")
~~~

Nếu ta dùng SHA-256 của hai chuỗi đã ghép sai để định danh cặp, cả hai sẽ có **chính xác cùng byte đầu vào**, nên sẽ có cùng digest mà **không cần tìm collision mật mã**. Đây là lỗi **serialization**, không phải điểm yếu của SHA-256.

Một cách minh họa mã hóa độ dài từng trường để tránh nhập nhằng:

~~~python
def encode_pair(left, right):
    a = left.encode("utf-8")
    b = right.encode("utf-8")

    return (
        len(a).to_bytes(8, "big")
        + a
        + len(b).to_bytes(8, "big")
        + b
    )


assert encode_pair("ab", "c") != encode_pair("a", "bc")
~~~

Đoạn mã giả định độ dài mỗi trường nằm trong phạm vi 8 byte không dấu, tức nhỏ hơn \(2^{64}\); trong thực tế cần kiểm tra giới hạn, định dạng version, kiểu trường và mọi quy tắc liên quan trước khi dùng để trao đổi dữ liệu.

### 16.3. JSON, thứ tự khóa và tính chuẩn tắc

Hai object có cùng dữ liệu logic có thể được serialize thành các dãy byte khác nhau nếu khác **thứ tự trường**, khoảng trắng, định dạng số hoặc quy tắc Unicode. Tính SHA-256 trên byte đầu ra sẽ cho digest khác khi byte khác.

Muốn hash dữ liệu có cấu trúc theo ý nghĩa logic, có thể cần **canonical serialization** được đặc tả đầy đủ. Ví dụ `json.dumps(..., sort_keys=True)` giúp nhất quán một số yếu tố trong Python, nhưng **không tự là chuẩn canonical JSON tổng quát** đáp ứng mọi ngôn ngữ, kiểu số và quy tắc ký số. Hệ thống ký/xác thực dữ liệu đa nền tảng cần dùng quy ước serialization được cả hai phía tuân thủ.

## 17. Tình huống áp dụng và lựa chọn công cụ

### 17.1. Tra điểm học viên theo mã

Yêu cầu: tìm nhanh điểm của học viên theo ID.

~~~python
scores = {"HV-001": 8, "HV-002": 9}

assert scores["HV-002"] == 9
~~~

**Chọn:** hash map/dictionary với hash phục vụ tra cứu, giữ nguyên khóa để equality hoạt động. Không cần SHA-256 thủ công của mọi ID chỉ để gọi `dict.get`; `dict` đã tự quản lý hash và collision.

### 17.2. Tìm ID đã xuất hiện

Yêu cầu: trong một thuật toán duyệt đồ thị, đánh dấu đỉnh đã gặp.

~~~python
visited = set()

visited.add(("A", 2))
assert ("A", 2) in visited
assert ("A", 3) not in visited
~~~

**Chọn:** hash set của các khóa hashable. Hash giúp tra membership; tuple chứa dữ liệu nhỏ và bất biến là đại diện phù hợp. Cấu trúc BFS/DFS vẫn cần queue/stack riêng để kiểm soát thứ tự khám phá.

### 17.3. Kiểm tra tệp sau khi tải

Yêu cầu: kiểm tra byte tệp có khớp digest chuẩn được cung cấp qua kênh tin cậy.

**Chọn:** SHA-256 hoặc thuật toán được hệ thống quy định, đọc byte tệp theo luồng và so với digest chuẩn. Nếu digest nằm cạnh một tệp có thể bị kẻ tấn công sửa đồng thời, cần một kênh tin cậy hoặc chữ ký xác thực digest/manifest.

### 17.4. Xác thực một thông điệp giữa hai dịch vụ

Yêu cầu: máy nhận xác minh thông điệp do bên biết khóa chung gửi, không bị bên ngoài sửa.

**Chọn:** HMAC với khóa bí mật đủ mạnh, encoding thông điệp nhất quán, kiểm tra tag bằng so sánh an toàn và thiết kế chống phát lại nếu có yêu cầu (timestamp, nonce, sequence number). HMAC **không tự chống replay**; một thông điệp hợp lệ cũ có thể được gửi lại nếu giao thức không kiểm soát thời gian và số lần sử dụng.

### 17.5. Phát hành bản cập nhật phần mềm công khai

Yêu cầu: nhiều người có thể xác minh gói cập nhật từ nhà phát hành mà không giữ khóa bí mật của nhà phát hành.

**Chọn:** cơ chế **chữ ký số** trên manifest/nội dung được canonicalize phù hợp; SHA-256 có thể là thành phần của cơ chế băm trước khi ký. Chỉ công bố SHA-256 của gói mà không bảo vệ nguồn gốc digest **không thay thế chữ ký số**.

### 17.6. Lưu mật khẩu

Yêu cầu: kiểm tra thông tin đăng nhập mà không lưu plaintext.

**Chọn:** password hashing chuyên dụng có salt ngẫu nhiên và tham số phù hợp; không tự lưu `hash(password)` hoặc `SHA256(password)` như thiết kế duy nhất.

## 18. Các nhầm lẫn thường gặp

**Nhầm 1 — “Hash của dictionary là hash mật mã.”** Hash table cần phân bố và hiệu năng; không thể tự suy ra kháng tiền ảnh/va chạm mật mã.

**Nhầm 2 — “SHA-256 không bao giờ va chạm.”** Đầu ra hữu hạn nên collision tồn tại về mặt toán học; SHA-256 được thiết kế để việc tìm collision khó trong mô hình phù hợp.

**Nhầm 3 — “Hai chuỗi cùng hash là một khóa.”** Sai. Hash table phải phân biệt bằng equality; va chạm hash không đồng nghĩa bằng nhau.

**Nhầm 4 — “SHA-256 có đầu ra 256 bit nên việc băm dữ liệu rất lớn là O(1).”** Muốn xử lý m byte vẫn cần công việc theo m, thường O(m).

**Nhầm 5 — “Hash table tra cứu luôn O(1), kể cả khóa chuỗi dài và dữ liệu đối kháng.”** O(1) kỳ vọng thường dựa trên hash/eq rẻ và phân bố tốt; cần cộng chi phí tính hash và các lần dò/so sánh.

**Nhầm 6 — “Cứ dùng SHA-256 để chọn bucket là hết collision.”** Dù digest dài 256 bit, ánh xạ vào số bucket hữu hạn vẫn tạo collision. Bảng vẫn cần chiến lược xử lý.

**Nhầm 7 — “Digest chính là chữ ký số hoặc bằng chứng người gửi.”** Không. Digest không có khóa bí mật; ai cũng có thể băm nội dung họ chọn.

**Nhầm 8 — “HMAC chỉ là SHA256(secret + message).”** HMAC có cấu trúc chuẩn hóa; ghép chuỗi tùy tiện có thể tạo lỗ hổng, bao gồm một số biến thể length extension.

**Nhầm 9 — “Lưu SHA-256 của mật khẩu là đủ.”** Hàm băm nhanh không phù hợp với mật khẩu ít entropy; cần password hashing/KDF chuyên dụng và salt.

**Nhầm 10 — “hash() của Python là ID bền vững cho file hoặc record.”** Hash của một số kiểu được randomize giữa tiến trình và không có hợp đồng định danh lâu dài.

**Nhầm 11 — “Hash là encryption.”** Hash không có giải mã tiêu chuẩn, nhưng thông điệp yếu vẫn có thể bị đoán bằng thử ứng viên; hash không bảo mật nội dung.

**Nhầm 12 — “CRC/checksum chống được người sửa dữ liệu có chủ đích.”** Checksum thích hợp phát hiện lỗi ngẫu nhiên; người sửa dữ liệu có thể tính lại checksum.

**Nhầm 13 — “So digest giống nhau là chứng minh hai tệp giống nhau tuyệt đối.”** Khi cần bảo đảm đúng tuyệt đối hoặc phải xử lý collision, vẫn có thể cần so byte gốc; digest cung cấp một dấu nhận dạng có rủi ro collision theo mô hình.

**Nhầm 14 — “Hash của cặp dữ liệu không cần serialize rõ ràng vì SHA-256 sẽ phân biệt.”** Hai bộ trường khác nhau có thể tạo cùng byte đầu vào nếu ghép sai; đây là lỗi serialization xảy ra trước hàm hash.

**Nhầm 15 — “HMAC tự chống phát lại thông điệp.”** HMAC xác thực tag cho thông điệp; muốn chống replay cần thiết kế thêm nonce/timestamp/sequence và trạng thái kiểm tra.

**Nhầm 16 — “Randomized hash table và cryptographic hash hoàn toàn không liên quan.”** Một số bảng dùng keyed hash để chống collision DoS; nhưng mục đích và giao diện vẫn khác HMAC hay chữ ký số.

## 19. Bài tập vận dụng và lời giải

### Bài 1. Đúng loại hash

Hệ thống cần lưu `course_id -> title` và tra cứu thường xuyên theo `course_id`. Chọn hash table thông thường hay SHA-256 của mỗi title làm khóa?

**Đáp án:** dùng hash map trực tiếp theo `course_id`. Hash table đã xử lý việc băm ID và collision. SHA-256 của title không giúp tra cứu theo course_id và còn có thể không ổn định khi title thay đổi.

### Bài 2. Hai chuỗi có cùng toy hash

Cho `h(s)=sum(ord(c) for c in s) % 8`. Vì sao `h("ab")==h("ba")` không có nghĩa hai khóa ấy là một?

**Đáp án:** tổng mã ký tự giống nhau nên hash trùng, nhưng chuỗi khác thứ tự ký tự nên `"ab"!="ba"`. Hash table đúng phải lưu và so equality của khóa.

### Bài 3. Một tệp, một digest

Nếu một tệp có digest SHA-256 256 bit, có thể khẳng định không tồn tại tệp khác cùng digest không?

**Đáp án:** không. Có vô số đầu vào byte nhưng chỉ \(2^{256}\) digest. Tính kháng collision nói rằng tìm cặp khác nhau cùng digest **khó về tính toán**, không phải bất khả về toán học.

### Bài 4. Preimage và collision

Cho trước digest y của một thông điệp bí mật, cần tìm x bất kỳ thỏa H(x)=y. Đây là tấn công gì? Nếu không cho trước y mà chỉ muốn tìm hai thông điệp khác nhau cùng digest thì sao?

**Đáp án:** trường hợp đầu là **preimage attack**. Trường hợp sau là **collision attack**. Hai bài toán có mức công việc tổng quát khác nhau đối với hàm băm lý tưởng.

### Bài 5. O(m) nằm ở đâu?

Bảng có N=30 mục, mỗi truy vấn tạo một khóa chuỗi dài m=500.000 byte rồi tra. Vì sao kết luận “tra chắc chắn O(1)” chưa đầy đủ?

**Đáp án:** cần tính hoặc lấy hash khóa trước khi dò. Nếu chuỗi mới phải băm từ đầu, riêng công việc đọc m byte có thể O(m), dù dò bảng là O(1) kỳ vọng khi phân bố tốt.

### Bài 6. SHA-256 modulo capacity

Một bảng có 16 bucket và dùng `int(SHA256(key)) % 16`. Nếu có 100 khóa khác nhau, có thể tất cả rơi vào bucket riêng không? SHA-256 có xóa được va chạm ở mức bucket không?

**Đáp án:** không. Chỉ có 16 bucket cho 100 khóa, nên chắc chắn có khóa chung bucket. Digest 256 bit khi đưa về modulo 16 vẫn chỉ có 16 kết quả bucket.

### Bài 7. Digest có tin cậy?

Người dùng tải `file.zip` và `sha256.txt` từ cùng một nguồn bị kẻ tấn công kiểm soát. Hash tệp khớp `sha256.txt` có chứng minh tệp do nhà phát hành thật cung cấp không?

**Đáp án:** không. Kẻ tấn công có thể thay cả tệp và digest. Cần digest tham chiếu qua kênh tin cậy hoặc cơ chế chữ ký số/xác thực tương đương.

### Bài 8. HMAC hay chữ ký số?

Hai dịch vụ nội bộ chia sẻ khóa bí mật và cần xác minh dữ liệu giữa chúng. Một kho phần mềm công khai lại cần bất kỳ người dùng nào cũng xác minh gói phát hành mà không giữ khóa bí mật ký. Chọn gì?

**Đáp án:** với hai dịch vụ giữ cùng secret, dùng **HMAC** nếu giao thức phù hợp. Với phát hành cần xác minh công khai, dùng **chữ ký số**.

### Bài 9. Mật khẩu và salt

Vì sao `SHA256(password)` không phải cách lưu mật khẩu phù hợp, dù SHA-256 kháng tiền ảnh trên các thông điệp ngẫu nhiên khó đoán?

**Đáp án:** mật khẩu do con người chọn thường có miền tìm kiếm nhỏ; SHA-256 nhanh nên kẻ tấn công thử từ điển được nhiều. Dùng password KDF như Argon2id hoặc scrypt, salt ngẫu nhiên riêng và tham số chi phí phù hợp.

### Bài 10. Mốc birthday

Với một digest lý tưởng có b=64 bit, tìm một cặp va chạm bất kỳ bằng thử ngẫu nhiên thường cần khoảng bao nhiêu mẫu ở cấp độ lớn?

**Đáp án:** khoảng \(2^{64/2}=2^{32}\) mẫu (mốc bậc lớn cho xác suất đáng kể), không phải \(2^{64}\). Đây là **collision** giữa bất kỳ hai thông điệp; **preimage** là bài toán khác.

### Bài 11. Hash nội bộ làm ID xuyên tiến trình

Một chương trình ghi `hash("DS-101")` vào database để chương trình ngày mai dùng lại. Vì sao thiết kế này thiếu bảo đảm?

**Đáp án:** hash của chuỗi Python có thể thay đổi giữa tiến trình vì randomization và không có đặc tả ID bền vững. Dùng ID nghiệp vụ hoặc digest ổn định trên biểu diễn byte chuẩn nếu bài toán thực sự cần content-derived identifier.

### Bài 12. Serialization nhập nhằng

Hai bản ghi có trường `("ab","c")` và `("a","bc")`. Nếu tính SHA-256 của `left+right`, hai digest có thể thế nào và lỗi nằm ở đâu?

**Đáp án:** cả hai cho cùng chuỗi byte `"abc"` trước khi hash nên digest **giống nhau chính xác**. Đây là lỗi tạo dữ liệu đầu vào không phân biệt ranh giới, không phải một collision SHA-256 trên hai thông điệp byte khác nhau. Dùng tuple nội bộ hoặc serialization có đánh dấu độ dài/tên trường.

### Bài 13. So sánh với CRC

Nếu chỉ muốn phát hiện lỗi bit do truyền qua kênh không có đối thủ chủ động, CRC có thể phù hợp không? Nếu người gửi có thể bị giả mạo thì sao?

**Đáp án:** CRC có thể phù hợp cho **phát hiện lỗi ngẫu nhiên** theo thiết kế giao thức, với đặc tả đa thức và độ dài phù hợp. Khi cần chống sửa đổi có chủ đích hoặc xác thực người gửi, cần MAC/chữ ký số hoặc cơ chế xác thực tương đương; CRC không có tính chất ấy.

### Bài 14. Tấn công phát lại

Một thông điệp có HMAC hợp lệ bị kẻ tấn công ghi lại rồi gửi lại nguyên vẹn vào ngày hôm sau. Tag còn đúng không? Làm sao chống replay?

**Đáp án:** tag có thể vẫn hợp lệ vì thông điệp và khóa không đổi. Giao thức phải thêm timestamp/nonce/sequence number và **thực sự kiểm tra** tính mới cùng trạng thái đã sử dụng; bản thân HMAC không tự chống phát lại.

## 20. Quy trình chọn công cụ theo yêu cầu

Khi gặp một bài toán chứa từ “hash”, hãy xác định mục tiêu bằng những câu hỏi sau:

1. **Cần tra cứu giá trị theo khóa?** Dùng hash map hoặc hash set; định nghĩa equality/hashable và kiểm soát load factor/độ va chạm.
2. **Cần so sánh nội dung có trùng không?** Có thể dùng digest mật mã làm bộ lọc hoặc ID nội dung với quy tắc serialization ổn định; nếu yêu cầu tuyệt đối, dùng cơ chế kiểm chứng/so byte khi cần.
3. **Cần phát hiện lỗi truyền ngẫu nhiên?** Checksum/CRC có thể phù hợp, tùy giao thức và yêu cầu phát hiện.
4. **Cần đảm bảo dữ liệu không bị sửa bởi người không có khóa?** Dùng MAC/HMAC theo giao thức có khóa bí mật và quản lý khóa.
5. **Cần xác minh công khai bên phát hành?** Dùng chữ ký số với hệ thống phân phối khóa công khai tin cậy.
6. **Cần xác minh mật khẩu?** Dùng password hashing/KDF chuyên dụng, salt riêng và tham số chi phí.
7. **Đầu vào do đối thủ chọn được?** Cần xét giới hạn kích thước/số lượng, hash-flooding, khả năng làm cạn tài nguyên và xác thực nguồn dữ liệu.
8. **Dữ liệu cần băm là byte nào?** Xác định UTF-8, Unicode normalization, thứ tự trường, serialization, version và ranh giới không nhập nhằng.
9. **Chi phí được tính theo đại lượng nào?** Phân biệt độ dài byte m với số phần tử bảng N; đo thêm CPU, RAM, mức truy cập đồng thời và I/O.
10. **Digest có được tin cậy hay không?** Một digest không có nguồn gốc tin cậy không thể tự bảo vệ dữ liệu khỏi thay đổi có chủ đích.

Không có một “hash tốt nhất” độc lập với nhu cầu. Cùng một hệ thống có thể dùng **dictionary** để lập chỉ mục theo ID, **SHA-256** để đối chiếu byte gói phát hành, **HMAC** cho API nội bộ và **password KDF** cho xác minh tài khoản. Sự phối hợp đó là đúng vì **mỗi công cụ giải quyết một hợp đồng khác nhau**.

## 21. Tổng kết

**Băm phục vụ tra cứu** và **băm mật mã** cùng tạo giá trị ngắn từ dữ liệu, nhưng khác biệt ở **mục tiêu chính và mức bảo đảm**:

- Hash cho **bảng băm** giúp phân bố khóa và giảm số phép so sánh. Va chạm là tình huống bình thường; bảng cần kiểm tra **equality** để trả dữ liệu đúng. O(1) kỳ vọng chỉ áp dụng trong các giả định phù hợp về phân bố, hệ số tải và chi phí của khóa.
- **Cryptographic hash** như SHA-256 tạo digest xác định và được thiết kế chống các kiểu tấn công **preimage, second preimage và collision**. Digest đầu ra cố định không bảo đảm độc nhất tuyệt đối và không làm chi phí băm m byte thành O(1).
- **SHA-256 đơn thuần** không mã hóa, không tự xác thực người gửi và không thay thế **HMAC, chữ ký số hoặc password KDF**.
- **Hash có khóa cho hash table** có thể giảm rủi ro collision DoS, nhưng vẫn không biến `hash()` của runtime thành MAC, chữ ký số hoặc định danh lưu lâu dài.
- **Thiết kế đúng phải xét cả biểu diễn dữ liệu**: Unicode/encoding, ranh giới trường, chuỗi byte chuẩn, tính ổn định của khóa và nguồn gốc tin cậy của digest.

Trước khi chọn một thuật toán băm, hãy hỏi **đang tối ưu thao tác tra cứu hay đang chứng minh tính toàn vẹn/xác thực**, **dữ liệu có thể bị đối thủ thay đổi không**, **có khóa bí mật không**, **đơn vị đo thời gian là số khóa hay số byte**, và **có cần kết quả ổn định giữa nhiều hệ thống không**. Trả lời đúng những câu hỏi này quan trọng hơn việc chỉ nhìn vào tên một hàm băm.
